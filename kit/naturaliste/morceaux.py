"""Dire une erreur à l'écran, et les morceaux de page qui se relisent seuls. À part de
`composants.py` : aucun import de cible, pour que les pages sans projet s'en servent aussi."""

from __future__ import annotations

import functools
import traceback
from collections.abc import Callable
from html import escape
from typing import Any

import streamlit as st

from kit.naturaliste import textes
from kit.naturaliste.erreurs import ErreurClaire


def _phrase(contenu: str, genre: str) -> None:
    st.html(f'<p class="nat-{genre}">{escape(textes.typo(contenu), quote=False)}</p>')


def erreur(e: ErreurClaire) -> None:
    """Ce qui s'est passé, quoi faire, et le détail replié, à copier."""
    _phrase(e.quoi, "texte")
    if e.que_faire:
        _phrase(e.que_faire, "second")
    if e.detail:
        with st.expander(textes.typo("Détail à transmettre")):
            st.code(e.detail, language=None, wrap_lines=True)


def claire(e: Exception) -> ErreurClaire:
    """Une erreur prévue telle quelle ; une erreur imprévue, avec sa trace à transmettre."""
    if isinstance(e, ErreurClaire):
        return e
    return ErreurClaire(
        "Cette page n'a pas pu s'afficher.", "Vos écoutes sont enregistrées.",
        "".join(traceback.format_exception(e)[-6:]),
    )  # fmt: skip


def morceau(run_every: float) -> Callable[[Callable[..., None]], Callable[..., None]]:
    """`st.fragment` pour un écran : relancé seul, il n'est plus sous `composants.protegee`, et son
    erreur s'afficherait en trace Python. Elle se dit à sa place, jusqu'au prochain passage."""

    def entourer(fonction: Callable[..., None]) -> Callable[..., None]:
        @functools.wraps(fonction)
        def corps(*args: Any, **kwargs: Any) -> None:
            try:
                fonction(*args, **kwargs)
            except Exception as e:
                erreur(claire(e))

        return st.fragment(corps, run_every=run_every)

    return entourer
