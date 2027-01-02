"""« Nouveau projet » : un nom, les sons cherchés et leur hauteur, l'heure du lieu. Le dossier est
celui de `kit <nom> nouveau` (`kit.nouveau.create`), marqué comme créé par l'application, donc
ouvert en écriture. « Réglages du projet » corrige ensuite les mêmes réponses (`corriger`).

Aucun import de cible : la page sans projet s'en sert aussi."""

from __future__ import annotations

import re
import shutil
import unicodedata
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from html import escape
from pathlib import Path
from typing import TYPE_CHECKING, Any

import streamlit as st

from kit.naturaliste import machine, positions, preferences, textes
from kit.naturaliste.erreurs import ErreurClaire
from kit.naturaliste.fichiers import ecrire, ecrire_json
from kit.naturaliste.morceaux import script

if TYPE_CHECKING:
    from kit.naturaliste.projet import Projet

SONS_MAX = 6
LARGE_HZ = (100, 10_000)  # proposé tant que la hauteur du son n'est pas connue
HAUTEUR = "Du plus grave au plus aigu. Dans le doute, gardez large."
HEURE = "Heure du lieu, par rapport à l'heure universelle (UTC)"


@dataclass(frozen=True)
class SonCherche:
    nom: str
    bas_hz: float
    haut_hz: float


def nom_de_dossier(nom: str) -> str:
    """Le nom donné, sans accent, avec un tiret bas entre les mots : c'est aussi un dossier."""
    plat = unicodedata.normalize("NFKD", nom).encode("ascii", "ignore").decode()
    return re.sub(r"[^A-Za-z0-9-]+", "_", plat).strip("_-")


# --- Créer ----------------------------------------------------------------------------------------


def _verifier_bande(son: SonCherche) -> None:
    if not 0 <= son.bas_hz < son.haut_hz:
        raise ErreurClaire(
            f"« {son.nom.strip()} » : la fréquence basse doit être plus petite que la haute."
        )


def _verifier_heure(decalage_h: float) -> None:
    from kit.application.projets import OFFSET_BOUNDS, offset_in_bounds

    if not offset_in_bounds(decalage_h):
        bas, haut = OFFSET_BOUNDS
        raise ErreurClaire(f"Le décalage horaire va de {bas:g} à {haut:g}.")


def _cibles(sons: Sequence[SonCherche]) -> list[dict[str, Any]]:
    """Les cibles à écrire. Un son laissé sans nom ne compte pas, s'il y en a un autre. Le nom se
    montre partout tel qu'il a été écrit."""
    from kit import nouveau

    cibles: list[dict[str, Any]] = []
    pris: set[str] = set()
    for son in sons:
        nom = " ".join(son.nom.split())
        if not nom:
            continue
        _verifier_bande(son)
        try:
            code = nouveau.code_from(nom)
        except ValueError as e:
            raise ErreurClaire("Le nom du son cherché doit commencer par une lettre.") from e
        if code in pris:
            raise ErreurClaire(f"« {nom} » est écrit deux fois.")
        pris.add(code)
        cibles.append({
            "espece": nom, "code": code, "nom_court": nom,
            "signal": {"band_hz": [float(son.bas_hz), float(son.haut_hz)]},
        })  # fmt: skip
    if not cibles:
        raise ErreurClaire("Il manque le nom du son cherché.")
    return cibles


def creer(
    nom: str, sons: Sequence[SonCherche], decalage_h: float, parent: Path | None = None
) -> Path:
    """Crée le projet et rend son dossier ; `ErreurClaire` si une réponse ne convient pas, et rien
    n'est alors laissé. `parent` : `detecteurs/` par défaut."""
    from kit import nouveau
    from kit.application.projets import OFFSET_KEY, written_offset
    from kit.core import detecteurs
    from kit.core.config import config_path, load_config
    from kit.core.reglages import write_settings

    nom = " ".join(nom.split())
    parent = Path(parent or detecteurs.DETECTORS_DIR)
    dossier = nom_de_dossier(nom)
    if not nom:
        raise ErreurClaire("Donnez un nom au projet.")
    if not dossier or not dossier[0].isalpha():
        raise ErreurClaire("Le nom du projet doit commencer par une lettre.")
    if dossier.lower() in detecteurs.COMMANDS:
        raise ErreurClaire(f"« {nom} » est un mot réservé.", "Choisissez un autre nom.")
    pris = [p for p in parent.iterdir() if p.name.lower() == dossier.lower()] \
        if parent.is_dir() else []  # fmt: skip
    _nom_libre(nom, [preferences.nom_affiche(p) for p in pris])
    _verifier_heure(decalage_h)
    cibles = _cibles(sons)
    try:
        try:
            projet = nouveau.create(dossier, cibles, parent=parent)
        except ValueError:
            # Le kit se réserve des codes (« negative », « rain ») et refuse deux codes voisins. Le
            # code ne se voit pas : un numéro devant le rend libre. S'il fallait autre chose, ce
            # second essai échoue de même.
            voisins = [{**c, "code": f"son{i}_{c['code']}"} for i, c in enumerate(cibles, 1)]
            projet = nouveau.create(dossier, voisins, parent=parent)
    except (OSError, ValueError) as e:
        raise ErreurClaire("Le projet n'a pas pu être créé.", "Essayez un autre nom, pour le "
                           "projet ou pour le son.", str(e)) from e  # fmt: skip
    try:
        write_settings(projet / detecteurs.CONFIG_NAME, {OFFSET_KEY: written_offset(decalage_h)},
                       "décalage horaire du lieu, donné à la création")  # fmt: skip
        write_settings(
            projet / detecteurs.CONFIG_NAME,
            {f"decision.{k}": v for k, v in preferences.DECISION.items()},
            "fausses alertes tolérées, sur 100 enregistrements sans la cible",
        )
        ecrire_json(projet / preferences.FICHE, {"nom": nom})
        cfg = load_config(detecteur=projet)
        base = config_path(cfg, "db")
        a_cote = base.with_name(f"{base.stem}_naturaliste")
        ecrire_json(a_cote / "preferences.json", {"cree_par_application": True})
        if (poids := _poids(cfg)) is not None:
            write_settings(detecteurs.local_file(projet), {"paths.weights": poids.as_posix()},
                           "trouvé à la création, déjà installé pour un autre projet")  # fmt: skip
    except (OSError, ValueError) as e:
        shutil.rmtree(projet, ignore_errors=True)  # il vient d'être créé, il est vide
        raise ErreurClaire("Le projet n'a pas pu être créé.", "Réessayez.", str(e)) from e
    return projet


def _nom_libre(nom: str, pris: Sequence[str] = ()) -> None:
    """Deux lignes du menu ne portent pas le même nom, à la casse et aux accents près. `pris` : des
    noms dont le dossier, lui, serait le même."""
    voulu = positions.sans_accent(nom)
    deja = [*pris, *(p.nom for p in preferences.projets() if positions.sans_accent(p.nom) == voulu)]
    if deja:
        raise ErreurClaire(f"Un projet s'appelle déjà « {deja[0]} ».", "Choisissez un autre nom.")


def _poids(cfg: dict[str, Any]) -> Path | None:
    """Le dossier où un autre projet de cet ordinateur range ses encodeurs, s'il en a plus que le
    projet neuf n'en trouve avec ses propres réglages (`cfg`). Seuls des réglages sont lus."""
    from kit.core.config import load_config, weights_dir

    noms = cfg["pipeline"]["encoders"]  # ceux du kit : le projet neuf n'en dit rien

    def installes(reglages: dict[str, Any]) -> int:
        return sum(machine.encodeur_installe(reglages, n) for n in noms)

    mieux, dossier = installes(cfg), None
    vus = {weights_dir(cfg)}
    for connu in preferences.projets():
        if mieux == len(noms):
            break
        if connu.probleme:
            continue
        try:
            autre = weights_dir(load_config(detecteur=connu.dossier))
        except (OSError, ValueError, KeyError):  # réglages à reprendre : un autre projet aidera
            continue
        if autre in vus or not autre.is_dir():
            continue
        vus.add(autre)
        n = installes({**cfg, "paths": {**cfg["paths"], "weights": str(autre)}})
        if n > mieux:
            mieux, dossier = n, autre
    return dossier


def decalage_d_ici() -> float:
    ecart = datetime.now().astimezone().utcoffset()
    return ecart.total_seconds() / 3600 if ecart else 0.0


# --- Corriger -------------------------------------------------------------------------------------


def corriger(
    projet: Projet, nom: str, sons: Sequence[SonCherche], decalage_h: float | None = None
) -> None:
    """Change ce qui a été répondu à la création : le nom affiché, celui et la hauteur de chaque son
    (`sons`, dans l'ordre des cibles). Ni le dossier, ni le code des cibles ne bougent : les écoutes
    en dépendent. `decalage_h` : l'heure du lieu, refusée dès qu'il y a des enregistrements, car
    ils ont été datés avec elle. Le serveur est à relancer ensuite."""
    import yaml

    from kit.application.projets import OFFSET_KEY, written_offset
    from kit.core import detecteurs
    from kit.core.config import read_yaml
    from kit.core.reglages import write_settings
    from kit.naturaliste import entrainement, suivi

    projet.interdire_ecriture()
    if not projet.cree_ici:
        raise ErreurClaire("Ce projet n'a pas été créé par l'application.",
                           "Demandez à la personne qui le gère.")  # fmt: skip
    if any(c is not None and c.en_cours for c in (suivi.lire(projet),
                                                  entrainement.travail(projet))):  # fmt: skip
        raise ErreurClaire("Un calcul est en cours dans ce projet.", "Attendez qu'il finisse.")
    nom = " ".join(nom.split())
    if not nom:
        raise ErreurClaire("Donnez un nom au projet.")
    if positions.sans_accent(nom) != positions.sans_accent(projet.nom):
        _nom_libre(nom)
    noms = [" ".join(s.nom.split()) for s in sons]
    if not all(noms):
        raise ErreurClaire("Il manque le nom d'un son cherché.")
    if len({n.casefold() for n in noms}) < len(noms):
        raise ErreurClaire("Deux sons portent le même nom.")
    for son in sons:
        _verifier_bande(son)
    if decalage_h is not None:
        _verifier_heure(decalage_h)
        if _dates(projet):
            raise ErreurClaire("L'heure du lieu ne se change plus.",
                               "Les enregistrements ont été datés avec elle.")  # fmt: skip
    fichier = projet.dossier / detecteurs.TARGETS_NAME
    contenu = read_yaml(fichier)
    for cible, court, son in zip(contenu["cibles"], noms, sons, strict=True):
        cible["nom_court"] = court
        cible["signal"] = {**(cible.get("signal") or {}),
                           "band_hz": [float(son.bas_hz), float(son.haut_hz)]}  # fmt: skip
    entete = "".join(ligne for ligne in fichier.read_text(encoding="utf-8").splitlines(True)
                     if ligne.startswith("#"))  # fmt: skip
    corps = yaml.safe_dump(contenu, allow_unicode=True, sort_keys=False)
    if decalage_h is not None:
        write_settings(projet.dossier / detecteurs.CONFIG_NAME,
                       {OFFSET_KEY: written_offset(decalage_h)},
                       "décalage horaire du lieu, corrigé dans l'application")  # fmt: skip
    ecrire(fichier, (entete + corps).encode("utf-8"))
    ecrire_json(projet.dossier / preferences.FICHE, {"nom": nom})


def _dates(projet: Projet) -> int:
    """Combien d'enregistrements ont déjà une date."""
    with projet.lire() as con:
        return 0 if con is None else con.execute(
            "SELECT COUNT(*) FROM recordings WHERE start_utc IS NOT NULL"
        ).fetchone()[0]  # fmt: skip


# --- Les deux fenêtres ----------------------------------------------------------------------------


def _petit(texte: str) -> None:
    st.html(f'<p class="nat-petit">{textes.typo(texte)}</p>')


def _dire(place: Any, e: ErreurClaire) -> None:
    """L'erreur, dans la place gardée au-dessus du bouton : dessous, elle sortait de l'écran."""
    place.html(f'<p class="nat-texte nat-erreur">{escape(textes.typo(e.quoi))}'
               f" {escape(textes.typo(e.que_faire or ''))}</p>")  # fmt: skip


def _demander_son(mots: str, cle: str, defaut: SonCherche, exemple: str = "") -> SonCherche:
    nom = st.text_input(textes.typo(mots), defaut.nom, key=f"{cle}_nom", max_chars=60,
                        placeholder=textes.typo(exemple))  # fmt: skip
    with st.expander(textes.typo("Préciser la hauteur du son")):
        _petit(HAUTEUR)
        bas, haut = (
            place.number_input(mot, 0.0, 200.0, defaut_hz / 1000, 0.1, format="%g",
                               key=f"{cle}_{borne}")
            for place, mot, defaut_hz, borne in zip(
                st.columns(2), ("De (kHz)", "À (kHz)"), (defaut.bas_hz, defaut.haut_hz),
                ("bas", "haut"), strict=True)
        )  # fmt: skip
    return SonCherche(nom, round(bas * 1000, 3), round(haut * 1000, 3))


def _demander_heure(cle: str, defaut: float) -> float:
    """L'heure qu'il est là-bas, que chacun sait vérifier ; le décalage ne se voit que pour le
    changer."""
    from kit.application.projets import OFFSET_BOUNDS

    decalage, change = defaut, st.session_state.get(f"{cle}_change")
    if change:
        decalage = st.number_input(textes.typo(HEURE), *OFFSET_BOUNDS, defaut, 0.5, format="%g",
                                   key=cle)  # fmt: skip
    la_bas = datetime.now(UTC) + timedelta(hours=decalage)
    ici = ", comme sur cet ordinateur" if decalage == decalage_d_ici() else ""
    with st.container(horizontal=True, vertical_alignment="center", gap="small"):
        st.html(f'<p class="nat-texte">{textes.typo("Heure du lieu :")} {la_bas:%H:%M}{ici}.</p>',
                width="content")  # fmt: skip
        if not change and st.button("Changer", key=f"{cle}_changer", type="tertiary"):
            st.session_state[f"{cle}_change"] = True
            st.rerun(scope="fragment")
    return decalage


def _main_au_champ(cle: str) -> None:
    """La fenêtre s'ouvre prête à écrire dans ce champ. Une seule fois par champ et par ouverture :
    Streamlit rejoue ce script quand la fenêtre change, et la main reprise au milieu d'un mot en
    écrivait la fin dans un autre champ."""
    st.html(f"<script>{{ const champ = k => {{ const c = document.querySelector('.st-key-{cle} "
            "input'); if (!c) return k && setTimeout(() => champ(k - 1), 60); "
            "const f = c.closest('[role=\"dialog\"]') || c, deja = f.natMains ??= new Set(); "
            f"if (!deja.has('{cle}')) {{ deja.add('{cle}'); c.focus(); }} }}; "
            "setTimeout(() => champ(20), 120); }</script>",
            unsafe_allow_javascript=True)  # fmt: skip


def _fermer_le_menu() -> None:
    """La fenêtre remplace le menu des projets, au lieu de s'ouvrir à côté. Ce script est dans la
    fenêtre, pas dans le menu : il y restait une fois la fenêtre fermée, et refermait le menu à
    chaque ouverture. Fenêtre fermée, la main revient au menu : plus rien de la page ne l'avait, et
    qui travaille au clavier repartait du début."""
    script(
        """const menu = () => document.querySelector(
    '.st-key-nat_menu_projets button[aria-expanded]');
  if (menu()?.getAttribute('aria-expanded') === 'true') menu().click();
  const f = document.querySelector('.st-key-nat_script_menu')?.closest('[role="dialog"]');
  if (f && !f.natRetour) {
    f.natRetour = true;
    const suivi = new MutationObserver(() => {
      if (f.isConnected) return;
      suivi.disconnect();
      setTimeout(() => { if (document.activeElement === document.body) menu()?.focus(); }, 100);
    });
    suivi.observe(document.body, { childList: true, subtree: true });
  }""",
        "menu",
    )


def proposer(ouvrir: Callable[[Path], None]) -> None:
    """Ouvre la fenêtre « Nouveau projet », avec un seul son à décrire."""
    for cle in ("nat_projet_sons", "nat_projet_heure_change"):
        st.session_state.pop(cle, None)
    demander(ouvrir)


@st.dialog("Nouveau projet")
def demander(ouvrir: Callable[[Path], None]) -> None:
    _fermer_le_menu()
    n = st.session_state.setdefault("nat_projet_sons", 1)
    nom = st.text_input("Nom du projet", key="nat_projet_nom", max_chars=40)
    sons = [
        _demander_son("Son cherché" if n == 1 else f"Son cherché {i + 1}", f"nat_projet_{i}",
                      SonCherche("", *LARGE_HZ), "Coup de feu, pluie, nom d'un animal…")
        for i in range(n)
    ]  # fmt: skip
    if n < SONS_MAX and st.button("Chercher un autre son", key="nat_projet_plus", type="tertiary",
                                  icon=":material/add:"):  # fmt: skip
        st.session_state["nat_projet_sons"] = n + 1
        st.rerun(scope="fragment")
    decalage = _demander_heure("nat_projet_heure", decalage_d_ici())
    _petit("Elle ne se change plus une fois des enregistrements ajoutés.")
    place = st.empty()
    if st.button("Créer le projet", key="nat_projet_creer", type="primary"):
        try:
            with place, st.spinner("Création du projet…"):
                projet = creer(nom, sons, decalage)
        except ErreurClaire as e:
            _dire(place, e)
        else:
            ouvrir(projet)
    _main_au_champ("nat_projet_nom" if n == 1 else f"nat_projet_{n - 1}_nom")


@st.dialog("Réglages du projet")
def regler(projet: Projet, ouvrir: Callable[[Path], None]) -> None:
    from kit.application.donnees import site_offset

    _fermer_le_menu()
    nom = st.text_input("Nom du projet", projet.nom, key="nat_regler_nom", max_chars=40)
    seul = len(projet.cibles) == 1
    sons = [
        _demander_son("Son cherché" if seul else f"Son cherché {i + 1}", f"nat_regler_{i}",
                      SonCherche(c.nom, *c.bande_hz))
        for i, c in enumerate(projet.cibles)
    ]  # fmt: skip
    ici = float(site_offset(projet.cfg)[0] or 0.0)
    if _dates(projet):
        decalage = None
        dit = f"{abs(ici):g}".replace(".", ",")
        _petit(f"Heure du lieu : UTC{'−' if ici < 0 else '+'}{dit}. Elle ne se change plus : vos "
               "enregistrements ont été datés avec elle.")  # fmt: skip
    else:
        decalage = _demander_heure("nat_regler_heure", ici)
    _main_au_champ("nat_regler_nom")  # sans elle, Échap ne fermait pas la fenêtre
    place = st.empty()
    if st.button("Enregistrer", key="nat_regler_ok", type="primary"):
        try:
            corriger(projet, nom, sons, decalage)
        except ErreurClaire as e:
            _dire(place, e)
            return
        ouvrir(projet.dossier)  # les cibles sont lues au démarrage du serveur
