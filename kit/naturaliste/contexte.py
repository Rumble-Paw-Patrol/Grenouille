"""Ce que les écrans partagent pendant une session : projet, cible, vue des données, navigation.

Un écran commence par `vue = contexte.vue()`. La vue est gardée en mémoire et partagée entre les
écrans et les onglets du navigateur ; elle est refaite quand la base, les positions ou le modèle en
service changent. Pendant une analyse la base change sans cesse : la vue ouverte reste, et
`nouveautes()` dit qu'il y a mieux à montrer. La carte ne bouge pas toute seule sous la souris.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import streamlit as st

from kit.core import detecteurs
from kit.naturaliste import donnees, suivi
from kit.naturaliste.donnees import Vue
from kit.naturaliste.projet import Projet, dates_des_reglages, ouvrir

PAGES: dict[str, Any] = {}  # rempli par app.py : carte, analyser, modeles, point, ecoute


@st.cache_resource(show_spinner=False, max_entries=1)
def _projet(dossier: str, dates: tuple[float, ...]) -> Projet:
    return ouvrir(dossier)


def projet() -> Projet:
    """Le projet de ce serveur."""
    dossier = Path(os.environ[detecteurs.ENV_VAR])
    return _projet(str(dossier), dates_des_reglages(dossier))


def cible() -> str:
    """Le code de la cible choisie, le même d'un écran à l'autre."""
    codes = [c.code for c in projet().cibles]
    choisie = st.session_state.get("nat_cible")
    return choisie if choisie in codes else codes[0]


@st.cache_resource(show_spinner=False, max_entries=3)
def _charger(cle: str, _projet: Projet, cible_: str) -> Vue:
    return donnees.charger(_projet, cible_)


def analyse() -> suivi.Suivi | None:
    """La dernière analyse du projet ; None aussi pour un projet en lecture seule, où l'on ne
    calcule rien (et où lire le verrou d'un calcul l'ouvrirait en écriture)."""
    return None if projet().lecture_seule else suivi.lire(projet())


def vue() -> Vue:
    """Les données de la cible choisie."""
    p, c = projet(), cible()
    cle = donnees.cle(p, c)
    ouverte = st.session_state.get("nat_cle", {}).get(c)
    calcul = analyse()
    if ouverte and ouverte != cle and calcul is not None and calcul.en_cours:
        cle = ouverte
    st.session_state["nat_cle"] = {**st.session_state.get("nat_cle", {}), c: cle}
    return _charger(cle, p, c)


def carte_en_retard() -> bool:
    """Un modèle tout juste mis en service passe-t-il en ce moment sur ce qui est déjà préparé ? Ce
    qui est en gris sur la carte n'attend alors rien de la personne."""
    from kit.naturaliste import entrainement

    travail = entrainement.travail(projet())
    return travail is not None and travail.en_cours and travail.genre == entrainement.PASSER


def nouveautes() -> bool:
    """Des données plus récentes que celles de l'écran existent-elles ? Vrai seulement pendant une
    analyse : le reste du temps, la vue se refait d'elle-même."""
    p, c = projet(), cible()
    return st.session_state.get("nat_cle", {}).get(c) not in (None, donnees.cle(p, c))


def actualiser() -> None:
    """Fait lire les données les plus récentes au prochain affichage."""
    st.session_state.pop("nat_cle", None)


def aller(page: str, **parametres: str | None) -> None:
    """Ouvre un écran (`carte`, `analyser`, `modeles`, `point`, `ecoute`) avec ses paramètres dans
    l'adresse, pour que le bouton Retour du navigateur marche. N'en revient pas."""
    if page == "ecoute":
        st.session_state.pop("nat_ecoute", None)  # une file d'avant ne dit plus ce qui reste
        if (ici := st.session_state.get("nat_page")) != "ecoute":
            st.session_state["nat_origine"] = ici  # l'écoute ramène d'où l'on vient
    st.switch_page(PAGES[page], query_params={k: v for k, v in parametres.items() if v is not None})


def passes() -> list[str]:
    """Les points déjà vus dans la série d'écoutes de cette session, pour cette cible : dix passages
    sans rien ne changent pas l'état d'un point, qui reviendrait sinon sans fin."""
    return st.session_state.setdefault("nat_passes", {}).setdefault(cible(), [])


def parametre(nom: str) -> str | None:
    """Un paramètre de l'adresse. Il peut être faux ou périmé : toujours le vérifier."""
    return st.query_params.get(nom)
