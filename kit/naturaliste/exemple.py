"""La page qui prépare les projets d'exemple, la première fois. Le travail est celui de `demo.py`,
dans un processus à part ; cette page ne fait qu'en lire l'avancement. Aucun import de cible."""

from __future__ import annotations

import subprocess
import sys
from collections.abc import Callable
from html import escape
from pathlib import Path

import streamlit as st

from kit.core import detecteurs
from kit.naturaliste import demo, preferences, textes
from kit.naturaliste.fichiers import ecrire_json, lire_json, modifier_json
from kit.naturaliste.morceaux import morceau

_lance: subprocess.Popen | None = None  # le module n'est importé qu'une fois par serveur


def _tourne() -> bool:
    """Une fabrication est-elle en cours, lancée ici ou par un serveur précédent ?"""
    if _lance is not None:
        return _lance.poll() is None
    pid = lire_json(preferences.dossier_demo() / demo.AVANCEMENT).get("pid")
    if not isinstance(pid, int):
        return False
    import psutil

    try:
        return "kit.naturaliste.demo" in psutil.Process(pid).cmdline()
    except (psutil.Error, OSError):
        return False


def _lancer() -> None:
    global _lance
    if _tourne():
        return
    dossier = preferences.dossier_demo()
    dossier.mkdir(parents=True, exist_ok=True)
    ecrire_json(dossier / demo.AVANCEMENT, {"gardes": demo.gardes(dossier)})
    _lance = subprocess.Popen(
        [sys.executable, "-X", "utf8", "-m", "kit.naturaliste.demo", str(dossier)],
        cwd=detecteurs.PROJECT_ROOT, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )  # fmt: skip


def demander() -> None:
    """« Essayer avec un exemple » : la page suivante prépare les exemples, puis en ouvre un."""
    st.session_state["nat_exemple_voulu"] = True


def a_montrer() -> bool:
    """Faut-il montrer cette page plutôt que le choix d'un projet ?"""
    if st.session_state.get("nat_exemple_voulu"):
        return True
    if not preferences.en_demo():
        return False
    dossier = preferences.dossier_demo()
    return bool(demo.gardes(dossier)) or not demo.tout_pret(dossier)


def afficher(ouvrir: Callable[[Path], None]) -> None:
    dossier = preferences.dossier_demo()
    if demo.tout_pret(dossier):
        if _dire_les_gardes(dossier):
            if not st.button("Ouvrir l'exemple", type="primary", key="nat_exemple_ouvrir"):
                return
            modifier_json(dossier / demo.AVANCEMENT, lambda etat: {**etat, "gardes": []})
        st.session_state.pop("nat_exemple_voulu", None)
        ouvrir(dossier / demo.EXEMPLES[0].nom)
        return
    st.html(f"<h1>{textes.typo('Préparation des exemples')}</h1>")
    if not _tourne() and not st.session_state.get("nat_exemple_lance"):
        _lancer()
        st.session_state["nat_exemple_lance"] = True
    st.html('<p class="nat-second">' + textes.typo(
        "Des sons, des lieux et des écoutes inventés, fabriqués une seule fois sur cet "
        "ordinateur. Comptez jusqu'à un quart d'heure.") + "</p>")  # fmt: skip
    _suivre(dossier)


def _dire_les_gardes(dossier: Path) -> bool:
    """Un ancien exemple où quelqu'un a travaillé n'est pas effacé : où le retrouver."""
    gardes = demo.gardes(dossier)
    if gardes:
        noms = ", ".join(f"« {nom} »" for nom in gardes)
        st.html(
            '<p class="nat-texte">'
            + textes.typo(
                escape(f"Les exemples ont été refaits. Votre travail est gardé dans {noms}.")
            )
            + "</p>"
        )
    return bool(gardes)


@morceau(run_every=1.0)
def _suivre(dossier: Path) -> None:
    etat = lire_json(dossier / demo.AVANCEMENT)
    if demo.tout_pret(dossier):
        st.rerun()
    if not _tourne():
        st.html('<p class="nat-texte">' + textes.typo(
            "La préparation s'est arrêtée avant la fin.") + "</p>")  # fmt: skip
        if etat.get("erreur"):
            with st.expander("Détail à transmettre"):
                st.code(etat["erreur"], language=None, wrap_lines=True)
        if st.button("Réessayer", key="nat_exemple_reessayer"):
            _lancer()
            st.rerun(scope="fragment")
        return
    st.progress(min(1.0, (etat.get("fait") or 0) / (etat.get("total") or 1)))
    mots = ", ".join(filter(None, [etat.get("etape"), etat.get("projet")]))
    st.html(f'<p class="nat-petit">{textes.typo(mots)}</p>')
