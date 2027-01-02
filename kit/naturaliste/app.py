"""La page servie par Streamlit : bandeau, trois onglets, choix du projet. Lancée par
`python -m kit.naturaliste` (`__main__.py`), qui pose le projet et le thème avant tout import."""

from __future__ import annotations

import contextlib
import os
import sys
from html import escape
from pathlib import Path

import streamlit as st

from kit.application import calculs
from kit.application.etapes import RELOAD_WHEN_BACK
from kit.core import detecteurs
from kit.naturaliste import creation, machine, preferences, style, textes
from kit.naturaliste.erreurs import ErreurClaire
from kit.naturaliste.morceaux import morceau

st.set_page_config(page_title="Points d'écoute", layout="wide", initial_sidebar_state="collapsed")
st.html(style.CSS)
with st.container(key="nat_script_langue"):  # Streamlit déclare la page en anglais
    st.html("<script>document.documentElement.lang = 'fr'</script>", unsafe_allow_javascript=True)

# L'onglet se reconnecte seul au serveur relancé, mais garde l'ancienne page : ce script attend que
# le serveur revienne, puis va à la carte, sans point ni écoute de l'ancien projet dans l'adresse.
# Le navigateur refuse à un cadre de Streamlit de changer d'adresse, mais pas de recharger.
RECHARGER = RELOAD_WHEN_BACK.replace(
    "w.location.reload()", '(w.history.replaceState(null, "", "/"), w.location.reload())'
)


SUIVI = "nat_suivi"  # le calcul de l'onglet Modèles vu en cours, dont la fin reste à dire
A_JOUR = "Carte à jour : actualiser"
CHOIX, SAISIE, REFUS = "nat_autre_choix", "nat_autre_saisie", "nat_autre_refus"
# Le serveur s'arrête puis revient : Streamlit ouvre entre-temps une boîte d'erreur en anglais.
SANS_BOITE = """<style>[data-testid="stDialog"], [role="dialog"], [data-baseweb="modal"]
  {display:none!important}</style>"""


def attente(texte: str) -> None:
    st.html(f'<p class="nat-attente">{escape(textes.typo(texte))}</p>')


def ouverture(dossier: Path) -> None:
    attente(f"Ouverture du projet « {preferences.nom_affiche(dossier)} »…")


def ouvrir_projet(dossier: Path) -> None:
    """Remplace la page par « Ouverture de … », puis relance le serveur sur ce projet."""
    st.session_state["nat_ouverture"] = str(dossier)
    st.rerun()


def lignes_projets(ouvert: Path | None) -> None:
    """Le menu des projets, une ligne cliquable chacun : nom, cible en gris, coche sur celui qui est
    ouvert, en tête ; les exemples à la fin. Sans projet ouvert, une flèche."""
    lignes = list(enumerate(preferences.projets()))
    exemple = lambda p: p.dossier.parent == preferences.dossier_demo()  # noqa: E731
    lignes.sort(key=lambda x: (x[1].dossier != ouvert, exemple(x[1])))
    melange = len({exemple(p) for _, p in lignes}) == 2
    titre = False
    with st.container(gap=None, key="nat_lignes_projets"):
        for i, p in lignes:
            ici = p.dossier == ouvert
            if melange and exemple(p) and not ici and not titre:
                _petit("Exemples", "nat-exemples")
                titre = True
            detail = textes.majuscule(p.probleme or ", ".join(p.cibles))
            icone = ":material/check:" if ici else ":material/chevron_right:" if ouvert is None \
                else None  # fmt: skip
            if st.button(
                f"{textes.litteral(p.nom)} :small[{textes.litteral(detail)}]",
                key=f"nat_ouvrir_{i}", type="tertiary", width="stretch",
                disabled=bool(p.probleme), icon=icone, icon_position="right",
            ) and not ici:  # fmt: skip
                ouvrir_projet(p.dossier)
            if p.absent and not ici and st.button(
                "Retirer de la liste", key=f"nat_retirer_{i}", type="tertiary"
            ):  # fmt: skip
                preferences.oublier(p.dossier)
                st.rerun()


def _petit(texte: str, genre: str = "") -> None:
    st.html(f'<p class="nat-petit {genre}">{textes.typo(texte)}</p>')


def autre_dossier() -> None:
    """Ouvrir un projet rangé hors de `detecteurs/`, par la fenêtre du système ; son chemin s'écrit
    à la main si elle ne peut pas s'ouvrir."""
    etat = st.session_state
    choix = etat.get(CHOIX)
    if choix is not None and choix.etat == machine.ATTEND:
        _petit("La fenêtre de choix est ouverte, peut-être derrière le navigateur.")
        if st.button("Annuler", key="nat_autre_annuler"):
            etat.pop(CHOIX).annuler()
            st.rerun()
        _attendre_fenetre()
        return
    if choix is not None:
        etat.pop(CHOIX)
        etat[SAISIE] = choix.etat == machine.ECHEC
        if choix.etat == machine.CHOISI:
            _essayer(choix.dossier)
    if refus := etat.get(REFUS):
        _petit(refus, "nat-erreur")
    if st.button("Choisir le dossier", key="nat_autre_choisir"):
        etat.pop(REFUS, None)
        etat[CHOIX] = machine.choisir_dossier("Choisir le dossier du projet")
        st.rerun()
    if etat.get(SAISIE):
        chemin = st.text_input(textes.typo("La fenêtre n'a pas pu s'ouvrir. Chemin du dossier"),
                               key="nat_autre")  # fmt: skip
        if st.button("Ouvrir", key="nat_autre_ouvrir") and chemin.strip():
            _essayer(Path(chemin.strip().strip('"')))
            st.rerun()


def _essayer(dossier: Path) -> None:
    if preferences.est_projet(dossier):
        st.session_state.pop(REFUS, None)
        ouvrir_projet(dossier)
    st.session_state[REFUS] = ("Ce dossier n'est pas un projet de l'application. Choisissez celui "
                               "qui porte le nom du projet.")  # fmt: skip


@morceau(run_every=0.5)
def _attendre_fenetre() -> None:
    choix = st.session_state.get(CHOIX)
    if choix is None or choix.etat != machine.ATTEND:
        st.rerun()


def sans_projet() -> None:
    """Premier lancement, ou dernier projet disparu."""
    from kit.naturaliste import exemple

    connus = preferences.projets()
    with st.container(key="nat_centre", gap="medium"):
        if exemple.a_montrer():
            exemple.afficher(ouvrir_projet)
            return
        st.html(f"<h1>{textes.typo('Quel projet ouvrir ?')}</h1>" if connus else
                f"<h1>{textes.typo('Aucun projet sur cet ordinateur')}</h1>")  # fmt: skip
        lignes_projets(None)
        if not preferences.en_demo() and st.button(
            "Nouveau projet", key="nat_nouveau", type="secondary" if connus else "primary"
        ):
            creation.proposer(ouvrir_projet)
        with st.expander(textes.typo("Ouvrir un autre dossier de projet")):
            autre_dossier()
        if not preferences.en_demo() and st.button("Essayer avec un exemple", key="nat_exemple",
                                                   type="tertiary"):  # fmt: skip
            exemple.demander()
            st.rerun()


def _mention() -> tuple[str, str] | None:
    """Ce que le bandeau dit d'un calcul, et l'onglet qui en parle. Une analyse finie, arrêtée ou
    coupée se dit jusqu'à ce que l'onglet Analyser l'ait montrée : on a pu fermer la page
    entre-temps."""
    from kit.naturaliste import analyse, contexte, entrainement

    projet = contexte.projet()
    if projet.lecture_seule:
        return None
    calcul = contexte.analyse()
    if calcul is not None and calcul.en_cours:
        part, lancee = calcul.pourcent, analyse.a_montrer(projet)
        mot = "Analyse" if lancee is None else lancee.mot
        return f"{mot} en cours" + (f", {part} %" if part is not None else ""), "analyser"
    travail = entrainement.travail(projet)
    if travail is not None and travail.en_cours:
        st.session_state[SUIVI] = travail.genre
        return f"{entrainement.MOTS[travail.genre]} en cours", "modeles"
    if (suivi := st.session_state.get(SUIVI)) and travail is not None:
        if travail.erreur is not None:
            return f"{entrainement.MOTS[suivi]} à reprendre", "modeles"
        if travail.etat == calculs.DONE:
            return (A_JOUR, "carte") if suivi == entrainement.PASSER else ("Modèle prêt", "modeles")
    derniere = analyse.a_montrer(projet)
    if derniere is None or analyse.montree(derniere):
        return None
    finie = derniere.etat == analyse.FINIE
    return f"{derniere.mot} {'terminée' if finie else 'à reprendre'}", "analyser"


def _bandeau_calcul(page: str) -> None:
    """Relu seul : la carte et l'écoute ne bougent pas sous la souris. Un calcul qui finit pendant
    qu'on regarde se dit ici, et la carte se refait quand on le demande."""
    from kit.naturaliste import contexte

    mention = _mention()
    if mention is None:
        return
    if mention[1] == page and "en cours" not in mention[0] and mention[0] != A_JOUR:
        return
    if st.button(textes.typo(mention[0]), key="nat_bandeau_analyse", type="tertiary"):
        if mention[0] == A_JOUR and page in ("carte", "point"):
            st.rerun()  # toute la page : elle relit les données
        contexte.aller(mention[1])


def choix_projet(page: str) -> None:
    from kit.naturaliste import composants, contexte

    projet = contexte.projet()
    if not contexte.carte_en_retard():
        # La page entière se redessine : une carte y est déjà à jour, et « Modèles » dit le reste.
        suivi = st.session_state.get(SUIVI)
        if suivi == "passer" and page != "ecoute" or suivi and page == "modeles":
            st.session_state.pop(SUIVI)
    with st.container(key="nat_projet", horizontal=True, vertical_alignment="center"):
        if not projet.lecture_seule:
            morceau(run_every=5)(_bandeau_calcul)(page)
        with st.popover(textes.litteral(projet.nom), type="tertiary", key="nat_menu_projets"):
            lignes_projets(projet.dossier)
            if not preferences.en_demo():
                regler = projet.cree_ici and not projet.lecture_seule and st.button(
                    "Réglages du projet", key="nat_menu_regler", type="tertiary",
                    icon=":material/tune:")  # fmt: skip
                creer = st.button("Nouveau projet", key="nat_menu_nouveau", type="tertiary",
                                  icon=":material/add:")  # fmt: skip
                with st.expander(textes.typo("Ouvrir un autre dossier de projet")):
                    autre_dossier()
                if regler or creer:  # la fenêtre remplace le menu, au lieu de s'ouvrir à côté
                    composants.script("document.querySelector('.st-key-nat_menu_projets "
                                      "button[aria-expanded=true]')?.click()", "menu")  # fmt: skip
                if regler:
                    creation.regler(projet, ouvrir_projet)
                if creer:
                    creation.proposer(ouvrir_projet)


def premier_chargement() -> None:
    """Les bibliothèques et la première lecture du projet prennent quelques secondes : on le dit
    au lieu d'une page blanche. Une erreur sera montrée par la page elle-même. La place de ce
    message reste ensuite, vide : sans elle, tout remontait d'un rang au premier clic, et la table
    de la carte restait affichée au-dessus de la fiche qu'elle venait d'ouvrir."""
    place = st.empty()
    if "kit.naturaliste.ecrans.carte" in sys.modules:
        return
    with place:
        ouverture(Path(os.environ[detecteurs.ENV_VAR]))
    with contextlib.suppress(Exception):
        from kit.naturaliste import contexte
        from kit.naturaliste.ecrans import analyser, carte, ecoute, modeles, point  # noqa: F401

        contexte.vue()
    place.empty()


def avec_projet() -> None:
    premier_chargement()
    from kit.naturaliste import contexte
    from kit.naturaliste.composants import (
        acces,
        clavier_des_tables,
        erreur,
        protegee,
        retour_du_navigateur,
    )
    from kit.naturaliste.ecrans import analyser, carte, ecoute, modeles, point

    try:
        projet = contexte.projet()
    except ErreurClaire as e:
        with st.container(key="nat_centre", gap="medium"):
            erreur(e)
            st.button("Réessayer", key="nat_reessayer")
            lignes_projets(Path(os.environ[detecteurs.ENV_VAR]))
        return
    preferences.retenir(projet.dossier)
    contexte.PAGES.update(
        carte=st.Page(protegee(carte.afficher), title="Carte", url_path="carte", default=True),
        analyser=st.Page(protegee(analyser.afficher), title="Analyser", url_path="analyser"),
        modeles=st.Page(protegee(modeles.afficher), title="Modèles", url_path="modeles"),
        point=st.Page(protegee(point.afficher), title="Point d'écoute", url_path="point",
                      visibility="hidden"),
        ecoute=st.Page(protegee(ecoute.afficher), title="Écoute", url_path="ecoute",
                       visibility="hidden"),
    )  # fmt: skip
    page = st.navigation(list(contexte.PAGES.values()), position="top")
    ici = next(nom for nom, p in contexte.PAGES.items() if p is page)
    # Sans onglet à elles : celui d'où l'on vient reste marqué. Avant la page : après elle, l'onglet
    # s'éteignait puis se rallumait à chaque clic.
    with st.container(key="nat_script_onglet"):  # sans place : il décalait la page
        st.html(style.onglet(ici, st.session_state.get("nat_origine")))
    choix_projet(ici)
    retour_du_navigateur()  # avant la page, qui lit l'adresse
    page.run()
    clavier_des_tables()
    acces()


if choisi := st.session_state.pop("nat_ouverture", None):
    dossier = Path(choisi)
    st.html(SANS_BOITE)
    ouverture(dossier)
    if preferences.supervise():
        st.iframe(RECHARGER, height=1)
        preferences.demander_ouverture(dossier)
    else:
        attente("Fermez l'application et rouvrez-la pour changer de projet.")
        preferences.retenir(dossier)
    st.stop()
elif os.environ.get(detecteurs.ENV_VAR):
    avec_projet()
else:
    sans_projet()
