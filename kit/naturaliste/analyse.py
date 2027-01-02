"""L'analyse d'un dossier : `python -m kit.naturaliste.analyse <projet> <dossier de travail>`, lancé
par `lancer` dans un processus détaché (`kit.application.calculs`), qui survit à la page.

Quatre étapes, dites dans `avancement.json` (`suivi.ecrire_avancement`) :

1. `preparation` : les nouveaux enregistrements entrent dans le projet (`dossiers.rattacher`) ;
2. `encodage` : la commande `embed` du kit, dans son propre processus, sur les seuls enregistrements
   à faire. C'est l'étape longue ;
3. `scores` : le ou les modèles en service, et leurs décisions ;
4. `resume` : le compte de ce qui a été trouvé, sans les enregistrements réservés.

**Sans modèle**, les étapes 1 et 2 suffisent : les sons sont préparés par l'encodeur du projet
(`dossiers.encodeur_du_projet`), on peut les écouter, et le premier modèle s'apprend dessus.

**Reprise.** Chaque étape saute ce qui est fait : « Reprendre » relance la même commande sur le même
dossier de travail. Un arrêt net fait perdre les derniers enregistrements, que l'encodage garde en
mémoire avant de les écrire : une vingtaine de minutes de son, ou un seul enregistrement plus long
(`_lot_a_ecrire`).

**Temps restant.** En secondes de son, car les durées varient, à la vitesse des dix dernières
minutes. Avant 20 enregistrements ou 2 minutes, à la vitesse déjà mesurée sur cet ordinateur ; sans
elle, rien n'est annoncé.
"""

from __future__ import annotations

import csv
import io
import json
import sys
import threading
import time
from collections import deque
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd

from kit.application import calculs
from kit.application.donnees import jobs_folder
from kit.core.config import config_path
from kit.naturaliste import donnees, dossiers, modeles, suivi
from kit.naturaliste.dossiers import ANALYSES, DEBITS, DEMANDE, ILLISIBLES, Bilan
from kit.naturaliste.erreurs import ErreurClaire
from kit.naturaliste.fichiers import ecrire, ecrire_json, lire_json, modifier_json
from kit.naturaliste.modeles import Modele
from kit.naturaliste.projet import Projet, lire_garde, ouvrir

RESUME, ERREUR = "resume.json", "erreur.json"
VUE, MONTREE = "vue.json", "montree.json"  # résultat refermé ; affiché au moins une fois
FINIE = "finie"
PAS_S = 2.0
DEMARRAGE_S = 15.0  # le temps laissé à un calcul lancé pour se déclarer
FENETRE_S = 600.0  # la vitesse se mesure sur les dix dernières minutes
ASSEZ, ASSEZ_S = 20, 120.0  # avant, la vitesse de ce calcul ne dit rien de solide
SON_A_REFAIRE_S = 1200.0  # ce qu'un arrêt peut faire perdre, en secondes de son
ENCODER = "encoder"  # `main` : la commande `embed` du kit, à ce rythme d'écriture
GARDE = "Ce qui est fait est gardé, sauf les derniers enregistrements"
# Messages de `embed` qui laissent le reste de l'encodage intact.
PARTIEL = ("mémoire insuffisante pour", "n'ont pas la piste à lire")
PANNE = (
    "L'analyse s'est arrêtée sur une erreur.",
    f"Vous pouvez la reprendre. {GARDE}.",
)
FINIES_VUES = 5  # analyses finies que l'écran rappelle
DISQUE_PLEIN = ("No space left", "disk is full", "Errno 28", "espace insuffisant")


@dataclass(frozen=True)
class Analyse:
    """Une analyse lancée. `etat` : `calculs.RUNNING`, `STOPPED`, `FAILED`, `LOST`, ou `FINIE`."""

    travail: Path
    nom: str  # du dossier de sons
    lancee_le: datetime
    etat: str
    etape: str | None
    fait: int
    total: int
    reste_s: float | None
    resume: dict[str, Any]
    erreur: ErreurClaire | None
    mot: str = "Analyse"  # « Préparation » sans modèle : les sons sont prêts, rien n'est jugé

    @property
    def en_cours(self) -> bool:
        return self.etat == calculs.RUNNING


# --- Côté page ------------------------------------------------------------------------------------


def _lire(travail: Path, calcul: suivi.Suivi | None) -> Analyse:
    demande, resume = lire_json(travail / DEMANDE), lire_json(travail / RESUME)
    etat = calculs.LOST
    if calcul is not None and calcul.dossier == travail:
        etat = calcul.etat
    elif not resume and _demarre(demande) and not (travail / ERREUR).exists():
        etat = calculs.RUNNING  # le calcul est parti, mais ne s'est pas encore déclaré
    if resume and etat != calculs.RUNNING:
        etat = FINIE
    a, erreur = lire_json(travail / suivi.AVANCEMENT), None
    if etat == calculs.LOST and (travail / ERREUR).exists():  # un autre calcul a eu lieu depuis
        etat = calculs.FAILED
    if etat in (calculs.FAILED, calculs.DONE):  # « terminé » sans résumé : une panne aussi
        etat = calculs.FAILED
        e = lire_json(travail / ERREUR)
        erreur = ErreurClaire(
            e.get("quoi") or PANNE[0], e.get("que_faire") or PANNE[1],
            e.get("detail") or (calculs.tail(calcul.journal) if calcul else ""),
        )  # fmt: skip
    return Analyse(
        travail, demande["nom"], datetime.fromisoformat(demande["lancee_le"]), etat,
        a.get("etape"), int(a.get("fait") or 0), int(a.get("total") or demande["total"]),
        a.get("reste_s"), resume, erreur, "Préparation" if demande.get("encodeur") else "Analyse",
    )  # fmt: skip


def _demarre(demande: dict[str, Any]) -> bool:
    """Lancée il y a quelques secondes ? Entre la demande et la déclaration du calcul, un second
    clic lisait une analyse que rien ne faisait avancer, donc « interrompue »."""
    lancee = datetime.fromisoformat(demande.get("reprise_le") or demande["lancee_le"])
    return abs((datetime.now() - lancee).total_seconds()) < DEMARRAGE_S


def _depuis(travail: Path) -> str:
    """Quand cette analyse a été lancée, ou reprise pour la dernière fois."""
    demande = lire_json(travail / DEMANDE)
    return demande.get("reprise_le") or demande["lancee_le"]


def analyses(projet: Projet) -> list[Analyse]:
    """Les analyses lancées dans ce projet, la dernière lancée ou reprise d'abord."""
    racine = projet.donnees_app / ANALYSES
    if not racine.is_dir():
        return []
    calcul = None if projet.lecture_seule else suivi.lire(projet)
    travaux = sorted((d for d in racine.iterdir() if lire_json(d / DEMANDE).get("total")),
                     key=_depuis, reverse=True)  # fmt: skip
    return [_lire(d, calcul) for d in travaux]


def a_rappeler(projet: Projet) -> list[Analyse]:
    """Les analyses inachevées, si anciennes soient-elles, puis les `FINIES_VUES` dernières."""
    toutes = analyses(projet)
    finies = [a for a in toutes if a.etat == FINIE]
    return [a for a in toutes if a.etat != FINIE] + finies[:FINIES_VUES]


def achever(projet: Projet) -> None:
    """Une analyse arrêtée dont une autre a fait le reste est finie : lui écrit son résultat, pour
    qu'on ne propose plus de la reprendre."""
    projet.interdire_ecriture()
    arretees = [a for a in analyses(projet) if a.etat != FINIE]
    if not arretees or any(a.en_cours for a in arretees):
        return
    reste = dossiers.en_retard(projet)
    servis = dossiers.modeles_en_service(projet)
    for a in arretees:
        ids = dossiers.promis(projet, [a.travail])
        # Moins d'enregistrements que prévu : la préparation n'a pas fini de les ajouter.
        if len(ids) >= a.total and not ids & reste and (servis or dossiers.moteurs(projet)):
            rates = ids & set(lire_json(projet.donnees_app / ILLISIBLES))
            _resumer(projet, a.travail, servis, sorted(ids), rates)


def a_montrer(projet: Projet) -> Analyse | None:
    """L'analyse en cours, sinon la dernière, tant que son résultat n'a pas été refermé. Des sons
    préparés pour créer un modèle n'attendent plus rien une fois qu'il est là."""
    toutes = analyses(projet)
    en_cours = next((a for a in toutes if a.en_cours), None)
    if en_cours or not toutes:
        return en_cours
    derniere = toutes[0]
    if (derniere.travail / VUE).exists():
        return None
    prete = derniere.etat == FINIE and derniere.mot == "Préparation"
    return None if prete and dossiers.modeles_en_service(projet) else derniere


def faits(projet: Projet, analyse: Analyse) -> int:
    """Combien d'enregistrements d'une analyse arrêtée sont vraiment gardés : l'avancement compte
    aussi ceux que l'encodage n'avait pas encore écrits. Ne demande pas l'encodeur : ses fichiers
    peuvent manquer, c'est « Reprendre » qui le dira."""
    from kit.pipeline import stock_recordings

    if analyse.etape in ("scores", "resume"):
        return analyse.fait
    demande = lire_json(analyse.travail / DEMANDE)
    try:
        stocks = {_stock(projet, nom)} if (nom := demande.get("encodeur")) else \
            {m.encodeur for m in _modeles(projet, demande)}  # fmt: skip
    except ErreurClaire:  # le modèle de cette analyse n'existe plus
        return analyse.fait
    if len(stocks) > 1:
        return analyse.fait
    siens = dossiers.promis(projet, [analyse.travail])
    return min(analyse.total, len(siens & stock_recordings(projet.cfg, *stocks)))


def laisses(analyse: Analyse) -> list[tuple[str, str]]:
    """(chemin, raison) des fichiers qu'elle n'a pas pu analyser : ceux que la lecture du dossier
    avait écartés, puis ceux que l'encodage n'a pas su lire."""
    lus = lire_json(analyse.travail / dossiers.BILAN).get("illisibles") or []
    rates = analyse.resume.get("illisibles") or []  # une analyse d'avant n'en garde que le nombre
    return [(c, r) for c, r in lus] + [(c, "le son ne se décode pas") for c in rates]


def montre(analyse: Analyse) -> bool:
    """Cette analyse a-t-elle un résultat à voir sur la carte ?"""
    return any(lot.get("points")
               for lot in (analyse.resume, *(analyse.resume.get("cibles") or [])))  # fmt: skip


def points(vue: donnees.Vue, analyse: Analyse) -> list[str]:
    """Les points d'écoute des enregistrements de cette analyse, pour y mener la carte. Relus dans
    `vue` : un lieu corrigé, ou des sons ajoutés, changent l'identifiant d'un point."""
    rec = vue.enregistrements
    siens = rec["id"].isin(dossiers.promis(vue.projet, [analyse.travail]))
    return sorted(rec.loc[siens & ~rec["reserve"] & ~rec["ecarte"], "point"].unique())


def montrer(analyse: Analyse) -> None:
    """Son résultat est à l'écran : le bandeau des autres pages n'a plus à l'annoncer."""
    if not (analyse.travail / MONTREE).exists():
        ecrire_json(analyse.travail / MONTREE, {"montree_le": _maintenant()})


def montree(analyse: Analyse) -> bool:
    return (analyse.travail / MONTREE).exists()


def _maintenant() -> str:
    return f"{datetime.now():%Y-%m-%dT%H:%M:%S}"


def refermer(projet: Projet, analyse: Analyse) -> None:
    """Le résultat a été vu : l'onglet revient au choix d'un dossier."""
    projet.interdire_ecriture()
    ecrire_json(analyse.travail / VUE, {"vue_le": _maintenant()})


def lancer(
    projet: Projet, bilan: Bilan, noms: dict[tuple[str, str], tuple[str, str]] | None = None
) -> None:
    """Lance l'analyse du dossier de `bilan`. `noms` : le lieu et l'enregistreur à écrire pour
    chaque ligne de `Bilan.points` (site et enregistreur lus) ; par défaut, ceux proposés. Un lieu
    sans nom en demande un."""
    projet.interdire_ecriture()
    choisis = []
    for p in bilan.points.itertuples():
        lu = (p.site, p.enregistreur or "")
        siens = (noms or {}).get(lu, (p.lieu, lu[1]))
        choisis.append([*lu, *dossiers.noms_choisis(projet, *siens)])
    garde = lire_garde(projet)
    if garde.scores_masques:
        raise ErreurClaire(garde.raison or "", "", garde.detail)
    servis = dossiers.modeles_en_service(projet)
    encodeur = None if servis else dossiers.encodeur_du_projet(projet)
    if not servis and encodeur is None:
        raise ErreurClaire(*dossiers.SANS_ENCODEUR)
    if octets := dossiers.manque(projet, bilan.octets_necessaires):
        raise ErreurClaire(
            f"Il manque environ {octets / 2**30:.1f} Go sur le disque.".replace(".", ",", 1),
            "Libérez de la place, puis lancez l'analyse.",
        )
    try:  # deux fenêtres au même instant : la seconde s'arrête ici, sans toucher à la première
        (bilan.analyse / DEMANDE).touch(exist_ok=False)
    except FileExistsError:
        return
    demande = {
        "dossier": None if bilan.du_projet else str(bilan.dossier), "nom": bilan.nom,
        "noms": choisis, "total": bilan.a_analyser,
        "modeles": [{"cible": m.cible, "id": m.id} for m in servis], "encodeur": encodeur,
        "lancee_le": _maintenant(),
    }  # fmt: skip
    try:
        ecrire(bilan.analyse / DEMANDE, json.dumps(demande, ensure_ascii=False).encode("utf-8"))
        _demarrer(projet, bilan.analyse)
    except Exception:
        (bilan.analyse / DEMANDE).unlink()  # le bilan reste prêt
        raise


def reprendre(projet: Projet, analyse: Analyse) -> None:
    """Continue une analyse arrêtée, interrompue ou en échec."""
    projet.interdire_ecriture()
    _demarrer(projet, analyse.travail)
    modifier_json(analyse.travail / DEMANDE, lambda d: {**d, "reprise_le": _maintenant()})


def arreter(projet: Projet) -> None:
    projet.interdire_ecriture()
    calculs.stop(jobs_folder(projet.cfg))


def _demarrer(projet: Projet, travail: Path) -> None:
    demande = lire_json(travail / DEMANDE)
    _moteurs(projet, demande)  # manquant : le dire maintenant, pas après la préparation
    _verifier_dossier(demande)
    # Ce que disait la page (la cause d'un échec, l'avancement) revient si le départ est refusé. Il
    # s'efface avant de lancer : ensuite, le calcul y écrit déjà.
    avant = {f: f.read_bytes() for nom in (ERREUR, VUE, MONTREE, suivi.AVANCEMENT)
             if (f := travail / nom).exists()}  # fmt: skip
    fait = int(lire_json(travail / suivi.AVANCEMENT).get("fait") or 0)
    for nom in (ERREUR, VUE, MONTREE):
        (travail / nom).unlink(missing_ok=True)
    suivi.ecrire_avancement(travail, "preparation", fait, demande["total"])
    try:
        calculs.start(
            jobs_folder(projet.cfg),
            [sys.executable, "-X", "utf8", "-m", "kit.naturaliste.analyse", str(projet.dossier),
             str(travail)],
            f"Analyse de {demande['nom']}",
            suivi.ETAPES, extra={"analyse": str(travail)},
        )  # fmt: skip
    except RuntimeError as error:
        for f, contenu in avant.items():
            ecrire(f, contenu)
        raise ErreurClaire(
            "Un calcul est déjà en cours dans ce projet.",
            "Cette analyse pourra commencer quand il sera fini.", str(error),
        ) from error  # fmt: skip


# --- Le calcul (processus à part) -----------------------------------------------------------------


def _modeles(projet: Projet, demande: dict[str, Any]) -> list[Modele]:
    """Les modèles de la demande : ceux en service au lancement, même si l'on en a changé depuis.
    Aucun quand le projet n'en avait pas : on ne fait que préparer les sons."""
    if demande.get("encodeur"):
        return []
    voulus = {(m["cible"], m["id"]) for m in demande["modeles"]}
    trouves = [m for c in projet.cibles for m in modeles.lister(projet, c.code)
               if (m.cible, m.id) in voulus]  # fmt: skip
    if not trouves:
        raise ErreurClaire("Le modèle de cette analyse n'existe plus.",
                           "Choisissez à nouveau le dossier.")  # fmt: skip
    return trouves


def _moteurs(projet: Projet, demande: dict[str, Any]) -> dict[str, str | None]:
    """{nom dans les réglages : stock} des encodeurs de la demande ; un encodeur qui n'a encore
    jamais servi n'a pas de stock."""
    if nom := demande.get("encodeur"):
        return {nom: _stock(projet, nom)}
    return {_nom_encodeur(projet, m): m.encodeur for m in _modeles(projet, demande)}


def moteurs_presents(projet: Projet) -> None:
    """Lève l'`ErreurClaire` de `_nom_encodeur` s'il manque une partie d'un modèle en service : elle
    se dit avant de choisir un dossier, pas après l'avoir lu et avoir nommé chaque lieu."""
    for modele in dossiers.modeles_en_service(projet):
        _nom_encodeur(projet, modele)


def _stock(projet: Projet, nom: str) -> str | None:
    """Le stock d'un encodeur ; None tant qu'il n'a rien encodé."""
    from kit.pipeline import stock_of

    with projet.lire() as con:
        return stock_of(con, projet.cfg, nom)


def _nom_encodeur(projet: Projet, modele: Modele) -> str:
    """Le nom sous lequel les réglages du projet connaissent l'encodeur du modèle. Refuse des poids
    absents : le kit les téléchargerait sans le demander."""
    from kit.embedding.poids import weights_status
    from kit.pipeline import stock_of

    noms = (projet.cfg.get("encoders") or {}).get("models") or {}
    with projet.lire() as con:
        trouve = [n for n in noms if stock_of(con, projet.cfg, n) == modele.encodeur]
        rang = con.execute("SELECT name FROM models WHERE kind = 'encoder' AND model_id = ?",
                           (modele.encodeur,)).fetchone()  # fmt: skip
        if not trouve and rang and stock_of(con, projet.cfg, rang[0]) == modele.encodeur:
            trouve = [rang[0]]  # paquet ONNX sans entrée dans les réglages
    if not trouve:
        raise ErreurClaire(
            "Les réglages du projet ne correspondent plus à ce modèle.",
            "Demandez à la personne qui gère le projet.",
            f"aucun encodeur des réglages ne donne le stock {modele.encodeur}",
        )
    poids = weights_status(projet.cfg, trouve[0])
    if poids["present"] is False:
        raise ErreurClaire(
            "Une partie du modèle n'est pas sur cet ordinateur.",
            "Demandez à la personne qui gère le projet de l'installer.",
            f"poids de l'encodeur {trouve[0]} attendus dans {poids['where']}",
        )
    return trouve[0]


def _verifier_dossier(demande: dict[str, Any]) -> None:
    """Le dossier de sons est-il toujours là ? Une analyse du projet n'en a pas un seul."""
    if demande["dossier"] and not Path(demande["dossier"]).is_dir():
        raise dossiers.dossier_perdu(Path(demande["dossier"]))


def _reglages(projet: Projet, travail: Path, racine: Path) -> Path:
    """Le `--config` de l'encodage : le `local.yaml` du projet, avec une autre racine audio."""
    import yaml

    from kit.core.config import read_yaml
    from kit.core.detecteurs import local_file

    local = local_file(projet.dossier)
    cfg = read_yaml(local) if local.is_file() else {}
    cfg = {**cfg, "paths": {**(cfg.get("paths") or {}), "raw": racine.as_posix()}}
    fichier = travail / "reglages.yaml"
    ecrire(fichier, yaml.safe_dump(cfg, allow_unicode=True, sort_keys=False).encode("utf-8"))
    return fichier


def _a_encoder(projet: Projet, ids: Iterable[str]) -> pd.DataFrame:
    """Les enregistrements `ids` que le contrôle des sons garde, dans l'ordre où `embed` les
    prend : jeu, site, mois, puis chemin."""
    from kit.embedding.embed import month_of, select_recordings
    from kit.inputs.qc import excluding_flags

    with projet.lire() as con:
        rec = select_recordings(con, exclude_flags=excluding_flags(projet.cfg))
    rec = rec[rec["recording_id"].isin(set(ids))]
    rec = rec.assign(mois=rec["start_utc"].map(month_of))
    return rec.sort_values(["dataset", "site", "mois"], kind="stable").reset_index(drop=True)


class Avance(threading.Thread):
    """Suit un encodage par les lignes que `embed` ajoute à `stock_channels`, et tient
    `avancement.json`. L'enregistrement le plus récent dit où l'on en est dans la liste : ceux
    écartés ou illisibles avant lui sont passés aussi. `prevu_s` : le calcul de tout `rec`, à la
    vitesse déjà mesurée ici (`dossiers.duree_mesuree`)."""

    prevu_s: float | None = None

    def __init__(self, projet: Projet, travail: Path, stock: str | None, nom: str,
                 rec: pd.DataFrame, deja: int, total: int, passes: int = 1,
                 rang: int = 0, prevu_s: float | None = None) -> None:  # fmt: skip
        super().__init__(daemon=True)
        self.prevu_s = prevu_s
        self.projet, self.travail, self.stock, self.nom = projet, travail, stock, nom
        self.rang_de = {r: i + 1 for i, r in enumerate(rec["recording_id"])}
        self.cumul = [0.0, *rec["duration_s"].astype(float).fillna(0).cumsum()]
        self.deja, self.total, self.passes, self.passe = deja, total, passes, rang
        self.mesures: deque[tuple[float, int]] = deque()
        self.lance, self.demarrage_s = time.monotonic(), None
        self.fini = threading.Event()
        with projet.lire() as con:
            self.depart = con.execute("SELECT MAX(rowid) FROM stock_channels").fetchone()[0] or 0

    def _rang(self) -> int:
        self.stock = self.stock or _stock(self.projet, self.nom)  # rangé au premier passage
        with self.projet.lire() as con:
            ligne = con.execute(
                "SELECT recording_id FROM stock_channels WHERE encoder_id = ? AND rowid > ? "
                "ORDER BY rowid DESC LIMIT 1", (self.stock, self.depart),
            ).fetchone()  # fmt: skip
        return self.rang_de.get(ligne[0], 0) if ligne else 0

    def reste(self, maintenant: float, n: int) -> float | None:
        """Secondes restantes de cet encodage, ou None tant que rien ne le dit."""
        if not n:
            return None
        if self.demarrage_s is None:
            self.demarrage_s = maintenant - self.lance
        self.mesures.append((maintenant, n))
        while len(self.mesures) > 2 and maintenant - self.mesures[1][0] > FENETRE_S:
            self.mesures.popleft()
        (t0, n0), premier = self.mesures[0], self.lance + self.demarrage_s
        fait = self.cumul[n] - self.cumul[n0]
        a_faire = self.cumul[-1] - self.cumul[n]
        if fait <= 0 or (n < ASSEZ and maintenant - premier < ASSEZ_S):
            return None if self.prevu_s is None else self.prevu_s * a_faire / self.cumul[-1]
        return a_faire * (maintenant - t0) / fait

    def noter(self) -> None:
        n = self._rang()
        reste = self.reste(time.monotonic(), n)
        if self.passe + 1 < self.passes:  # un autre encodage suit, à une vitesse inconnue
            reste = None
        fait = (self.passe * self.total + min(self.total, self.deja + n)) // self.passes
        etape = "encodage" if n else "demarrage"  # l'encodeur se charge
        suivi.ecrire_avancement(self.travail, etape, fait, self.total, reste)

    def run(self) -> None:
        import contextlib
        import sqlite3

        while not self.fini.wait(PAS_S):
            with contextlib.suppress(sqlite3.Error, OSError):  # base occupée : au prochain tour
                self.noter()

    def arreter(self) -> None:
        self.fini.set()
        self.join()


def _verrou_perime(projet: Projet, stock: str) -> None:
    """Après une coupure, le numéro du processus mort peut avoir été repris par un autre programme :
    `embed` croirait qu'un encodage tourne encore, pour toujours. On ne retire que le verrou d'un
    programme qui n'est pas Python."""
    import psutil

    from kit.embedding.store import LOCK_NAME, _holder

    verrou = config_path(projet.cfg, "embeddings") / stock / LOCK_NAME
    tenant = _holder(verrou)
    if tenant is None:
        return
    try:
        if "python" not in psutil.Process(tenant[0]).name().lower():
            verrou.unlink(missing_ok=True)
    except psutil.Error:  # disparu : `embed` reprend le verrou lui-même
        pass


def _cumuls(projet: Projet, stock: str | None) -> dict[str, Any]:
    from kit.core.db import encoder_params

    if stock is None:
        return {}
    with projet.lire() as con:
        return encoder_params(con, stock).get("totals") or {}


def _encoder(projet: Projet, travail: Path, demande: dict[str, Any], stock: str | None,
             nom: str, ids: list[str], passe: int, passes: int) -> list[str]:  # fmt: skip
    """Encode ce qui manque au stock et rend les enregistrements qui n'y sont toujours pas."""
    from kit.pipeline import stock_recordings

    rec = _a_encoder(projet, ids)
    faits = stock_recordings(projet.cfg, stock)
    a_faire = rec[~rec["recording_id"].isin(faits)]
    deja, total = len(ids) - len(a_faire), max(demande["total"], len(ids))
    deja += total - len(ids)
    suivi.ecrire_avancement(travail, "demarrage", (passe * total + deja) // passes, total)
    if a_faire.empty:
        return []
    if stock is not None:
        _verrou_perime(projet, stock)
    for racine, chemins in dossiers.racines(projet, a_faire["path"], travail):
        lot = a_faire[a_faire["path"].isin(chemins)]
        avant = _cumuls(projet, stock)
        durees = lot["duration_s"].astype(float).fillna(0)
        prevu = dossiers.duree_mesuree(projet, stock, durees)
        avance = Avance(projet, travail, stock, nom, lot, deja, total, passes, passe, prevu)
        avance.start()
        try:
            _embed(projet, travail, racine, nom, lot["recording_id"], _lot_a_ecrire(durees))
        finally:
            avance.arreter()
        stock = _stock(projet, nom)
        apres = _cumuls(projet, stock)
        _retenir_vitesse(projet, stock, avant, apres, avance.demarrage_s)
        deja += len(lot)
    return _manquants(projet, demande, stock, list(a_faire["recording_id"]))


def _lot_a_ecrire(durees: pd.Series) -> int:
    """Tous les combien d'enregistrements l'encodage écrit ce qu'il a en mémoire : assez souvent
    pour qu'un arrêt ne fasse perdre que `SON_A_REFAIRE_S`, au plus 50 (le défaut du kit)."""
    return int(max(1, min(50, SON_A_REFAIRE_S // max(1.0, durees.mean()))))


def _commande_embed(argv: list[str]) -> None:
    """`kit <projet> … embed …` (`argv[1:]`), qui écrit tous les `argv[0]` enregistrements : le kit
    a ce réglage (`embed_recordings`), sa commande ne le propose pas."""
    from functools import partial

    from kit import cli, lanceur

    cli.embed_recordings = partial(cli.embed_recordings, flush_every=int(argv[0]))
    lanceur.main(argv[1:])


def _embed(projet: Projet, travail: Path, racine: Path, nom: str, ids: Iterable[str],
           ecrire_tous_les: int) -> None:  # fmt: skip
    from kit.pipeline import run_subprocess

    tampon = io.StringIO()
    ecrivain = csv.writer(tampon)
    ecrivain.writerows([["recording_id"], *([r] for r in ids)])
    liste, journal = travail / "liste.csv", travail / "encodage.log"
    ecrire(liste, tampon.getvalue().encode("utf-8"))
    sortie: deque[str] = deque(maxlen=40)

    def dire(ligne: str) -> None:
        sortie.append(ligne)
        print(ligne, flush=True)

    code = run_subprocess(
        [sys.executable, "-X", "utf8", "-m", "kit.naturaliste.analyse", ENCODER,
         str(ecrire_tous_les), str(projet.dossier), "--config",
         str(_reglages(projet, travail, racine)), "embed", "--encoder", nom,
         "--recordings", str(liste)],
        journal, dire,
    )  # fmt: skip
    texte = "\n".join(sortie)
    if code == 0 or any(p in texte for p in PARTIEL):
        return
    if any(p in texte for p in DISQUE_PLEIN):
        raise ErreurClaire("Le disque est plein.", "Libérez de la place, puis reprenez.", texte)
    if "un encodage est déjà en cours" in texte:
        raise ErreurClaire("Un autre calcul utilise déjà ce modèle.",
                           "Attendez qu'il finisse, puis reprenez.", texte)  # fmt: skip
    demande = lire_json(travail / DEMANDE)
    _verifier_dossier(demande)
    if "n'est plus accessible" in texte or "disque branché" in texte:
        raise dossiers.dossier_perdu(Path(demande["dossier"] or racine))
    raise ErreurClaire(*PANNE, texte)


def _retenir_vitesse(projet: Projet, stock: str, avant: dict, apres: dict,
                     demarrage_s: float | None) -> None:  # fmt: skip
    """Garde la vitesse de cet ordinateur, pour annoncer la durée de la prochaine analyse."""
    fenetres = apres.get("windows", 0) - avant.get("windows", 0)
    secondes = apres.get("wall_s", 0) - avant.get("wall_s", 0)
    if fenetres <= 0 or secondes <= 0:
        return
    fichier = projet.donnees_app / DEBITS
    debits = lire_json(fichier)
    ici = debits.setdefault(dossiers.cle_machine(), {})
    ancien = ici.get(stock)
    if ancien and fenetres < min(500, ancien["fenetres"]):
        return  # un petit passage mesure moins bien qu'un grand
    ici[stock] = {"fenetres": fenetres, "secondes": secondes,
                  "demarrage_s": round(demarrage_s or 0, 1)}  # fmt: skip
    ecrire_json(fichier, debits)


def _manquants(
    projet: Projet, demande: dict[str, Any], stock: str | None, ids: list[str]
) -> list[str]:
    """Ceux que l'encodage n'a pas pu lire. Un fichier présent et illisible est retenu avec sa
    taille : le même fichier ne sera plus proposé, un fichier recopié le sera."""
    from kit.pipeline import stock_recordings

    rec = _a_encoder(projet, ids)  # le contrôle des sons a pu en écarter en route
    rates = rec[~rec["recording_id"].isin(stock_recordings(projet.cfg, stock))]
    fichier = projet.donnees_app / ILLISIBLES
    avant = lire_json(fichier)
    if gueris := (set(rec["recording_id"]) - set(rates["recording_id"])) & set(avant):
        avant = {r: taille for r, taille in avant.items() if r not in gueris}
        ecrire_json(fichier, avant)
    if rates.empty:
        return []
    _verifier_dossier(demande)
    presents = {}
    for r in rates.itertuples():
        son = dossiers.fichier_son(projet, r.path)
        if son is not None:
            presents[r.recording_id] = son.stat().st_size
    if presents:
        ecrire_json(fichier, avant | presents)
    return list(rates["recording_id"])


def _noter(projet: Projet, modele: Modele, ids: list[str]) -> None:
    """Scores et décisions des enregistrements `ids`, par les seules parties du stock qui les
    contiennent."""
    from kit.service import score_and_decide, store_for

    a_noter = set(ids) - donnees.analyses(projet, modele)
    places = store_for(projet.cfg, modele.encodeur).placed_recordings()
    lieux = [places[r] for r in a_noter if r in places]
    if not lieux:
        return
    filtres = {cle: sorted({p[i] for p in lieux}) for i, cle in
               enumerate(("dataset", "site", "month"))}  # fmt: skip
    with projet.ecrire() as con:
        score_and_decide(con, modele.encodeur, projet.cfg, modele.version, filters=filtres,
                         target=modele.cible, method=modele.methode)  # fmt: skip


def _resumer(projet: Projet, travail: Path, servis: list[Modele], ids: list[str],
             rates: set[str]) -> None:  # fmt: skip
    """`resume.json`. Un réservé n'y compte que comme réservé : ni son score, ni sa détection. Sans
    modèle : ce qui est prêt à écouter, et où."""
    from kit.inputs.qc import excluding_flags, is_excluded

    cibles, voulus, illisibles = [], set(ids), []
    n_reserves = n_ecartes = 0
    for modele in servis:
        vue = donnees.charger(projet, modele.cible, modele)
        e = vue.enregistrements[vue.enregistrements["id"].isin(voulus)]
        vus = e[e["analyse"].fillna(False).astype(bool)]
        # Ce que l'écoute a déjà écarté n'est plus à annoncer, ni à vérifier ce qu'elle a confirmé.
        vifs = vus[~vus["dementi"]]
        signales = vifs[vifs["statut"] == "positive"]
        isoles = vifs[(vifs["statut"] == "suspect") & (vifs["ecoute"] != "entendu")]
        n_reserves = int(e["reserve"].sum())
        cibles.append({
            "cible": modele.cible, "modele": modele.id, "conclut": modele.seuil is not None,
            "n_analyses": len(vus), "n_points": int(vus["point"].nunique()),
            "n_detections": len(signales), "n_points_detection": int(signales["point"].nunique()),
            "n_isoles": len(isoles), "n_points_isoles": int(isoles["point"].nunique()),
            "points": sorted(vus["point"].unique()),
        })  # fmt: skip
    prets: dict[str, Any] = {}
    if not servis:
        vue = donnees.charger(projet, projet.cibles[0].code)
        e = vue.enregistrements[vue.enregistrements["id"].isin(voulus - rates)]
        n_reserves = int(e["reserve"].sum())
        e = e[~e["reserve"] & ~e["ecarte"]]
        prets = {"n_prets": len(e), "points": sorted(e["point"].unique())}
    drapeaux = excluding_flags(projet.cfg)
    with projet.lire() as con:
        for rid, qc, chemin in con.execute("SELECT recording_id, qc_flags, path FROM recordings"):
            n_ecartes += rid in voulus and is_excluded(qc, drapeaux)
            illisibles += [chemin] if rid in rates else []
    ecrire_json(travail / RESUME, {
        "fini_le": _maintenant(), "cibles": cibles,
        "n_reserves": n_reserves, "n_ecartes": n_ecartes, "n_illisibles": len(rates),
        "illisibles": illisibles, **prets,
    })  # fmt: skip


def executer(projet: Projet, travail: Path) -> None:
    projet.interdire_ecriture()
    demande = lire_json(travail / DEMANDE)
    servis = _modeles(projet, demande)
    noms = _moteurs(projet, demande)
    choisis = {(s, m): (lieu, micro) for s, m, lieu, micro in demande["noms"]}
    ids = dossiers.rattacher(projet, travail, choisis)
    ids += lire_json(travail / dossiers.BILAN)["connus"]
    rates: set[str] = set()
    for i, (nom, stock) in enumerate(noms.items()):
        siens = [donnees.analyses(projet, m) for m in servis if m.encodeur == stock]
        faits = set.intersection(*siens) if siens else set()
        reste = [r for r in ids if r not in faits]
        rates |= set(_encoder(projet, travail, demande, stock, nom, reste, i, len(noms)))
    total = max(demande["total"], len(ids))
    suivi.ecrire_avancement(travail, "scores", total, total)
    for modele in servis:
        _noter(projet, modele, ids)
    suivi.ecrire_avancement(travail, "resume", total, total)
    _resumer(projet, travail, servis, ids, rates)


def main(argv: list[str]) -> int:
    import traceback

    from kit.pipeline import keep_awake

    if argv[0] == ENCODER:
        _commande_embed(argv[1:])
        return 0
    projet, travail = ouvrir(argv[0]), Path(argv[1])
    projet.interdire_ecriture()
    try:
        with keep_awake():
            executer(projet, travail)
    except Exception as e:
        detail = traceback.format_exc(limit=-6)
        print(detail, flush=True)
        if not isinstance(e, ErreurClaire):
            if any(p in str(e) for p in DISQUE_PLEIN):
                e = ErreurClaire("Le disque est plein.", "Libérez de la place, puis reprenez.",
                                 detail)  # fmt: skip
            else:
                e = ErreurClaire(*PANNE, detail)
        ecrire_json(travail / ERREUR,
                    {"quoi": e.quoi, "que_faire": e.que_faire, "detail": e.detail})  # fmt: skip
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
