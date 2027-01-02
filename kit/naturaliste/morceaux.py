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


def script(code: str, cle: str = "haut") -> None:
    """Un script de la page. Son conteneur vide ne prend pas de place : il décalait les titres.
    Entre accolades : rejoué, il redéclarerait ses constantes."""
    with st.container(key=f"nat_script_{cle}"):
        st.html(f"<script>{{{code}\n}}</script>", unsafe_allow_javascript=True)


def acces() -> None:
    """Ce que Streamlit laisse de côté pour qui n'a pas de souris, ou n'y voit pas. Un menu ouvert
    au clavier donne la main à son premier élément : son contenu est à la fin de la page, et Tab
    n'y menait pas. Une icône est un mot anglais (« chevron_right ») que le lecteur d'écran lisait.
    La croix des fenêtres se nomme « Close », la flèche des listes « Open »."""
    script(
        """if (!window.natAcces) { window.natAcces = true;
  const nommer = () => {
    document.querySelectorAll('[data-testid="stIconMaterial"]:not([aria-hidden])').forEach(
      i => i.setAttribute('aria-hidden', 'true'));
    document.querySelectorAll('[role="dialog"] button[aria-label="Close"]').forEach(
      b => b.setAttribute('aria-label', 'Fermer'));
    document.querySelectorAll('[data-testid="stSelectbox"] button[aria-label="Open"]').forEach(
      b => b.setAttribute('aria-label', 'Ouvrir la liste'));
  };
  new MutationObserver(nommer).observe(document.body, { childList: true, subtree: true });
  nommer();
  const VERS = 'button:not(:disabled), a[href], input:not(:disabled), summary, [tabindex="0"]';
  const entrer = (menu, k) => {
    if (menu.getAttribute('aria-expanded') !== 'true')
      return k && setTimeout(entrer, 50, menu, k - 1);
    const corps = [...document.querySelectorAll('[data-testid="stPopoverBody"]')].find(
      c => !c.closest('[inert]') && c.getBoundingClientRect().height);
    const premier = corps && [...corps.querySelectorAll(VERS)].find(e => e.offsetParent);
    if (premier) premier.focus(); else if (k) setTimeout(entrer, 50, menu, k - 1);
  };
  document.addEventListener('click', e => {  // `detail` nul : Entrée ou Espace, pas la souris
    const menu = e.target.closest?.('[data-testid="stPopover"] button[aria-expanded]');
    if (menu && !e.detail) setTimeout(entrer, 50, menu, 20);
  });
}""",
        "acces",
    )
