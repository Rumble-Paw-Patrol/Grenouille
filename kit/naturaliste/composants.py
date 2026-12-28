"""Les éléments communs à l'écran. Un écran ne pose pas de style lui-même : il prend ici, ou ajoute
ici. Tout texte passe par `textes.typo`, et tout ce qui vient d'un projet par `html.escape`."""

from __future__ import annotations

import functools
import json
import re
from collections.abc import Callable, Iterable, Sequence
from contextlib import AbstractContextManager
from html import escape
from typing import Any
from urllib.parse import parse_qsl

import pandas as pd
import streamlit as st

from kit.naturaliste import contexte, style, textes
from kit.naturaliste.erreurs import ErreurClaire


def _html(corps: str) -> None:
    st.html(corps)


def _texte(texte: str) -> str:
    return escape(textes.typo(texte), quote=False)


def titre(texte: str, sous: str | None = None, niveau: int = 1) -> None:
    """Un titre, et la phrase grise qui le suit."""
    suite = f'<p class="nat-second" style="margin-top:8px">{_texte(sous)}</p>' if sous else ""
    _html(f"<h{niveau}>{_texte(texte)}</h{niveau}>{suite}")


def texte(contenu: str, genre: str = "texte") -> None:
    """Un paragraphe. `genre` : `texte`, `second` (gris), `petit` (gris, 13 px), `erreur`."""
    _html(f'<p class="nat-{genre}">{_texte(contenu)}</p>')


def filet() -> None:
    _html('<hr class="nat-filet">')


def etat(ligne: Any, phrase: str | None = None) -> None:
    """La phrase d'état d'un point, avec son signe."""
    signe = style.svg(textes.signe(ligne), int(ligne["teinte"]))
    _html(f'<p class="nat-etat">{signe}<span>'
          f"{_texte(phrase or textes.phrase_etat(ligne))}</span></p>")  # fmt: skip


def _classe(cle: str) -> str:
    """La classe que Streamlit donne à un élément de cette clé."""
    return "st-key-" + re.sub(r"[^a-zA-Z0-9_-]", "-", cle)


def signes(cles: dict[str, Any]) -> None:
    """Met le signe de l'état devant le texte de boutons : Streamlit n'accepte pas d'image dans
    leur libellé. `cles` : clé du bouton → ligne de `Vue.points`."""
    regles = "".join(
        f".{_classe(cle)} button p {{padding-left:28px;background:url("
        + style.image(textes.signe(p), int(p["teinte"]))
        + ") no-repeat 0 1px/20px}" for cle, p in cles.items()
    )  # fmt: skip
    _html(f"<style>{regles}</style>")


def legende(points: Any) -> None:
    """Signe, nom et nombre de points de chaque état. Un état vide ne s'affiche pas, sauf la
    présence confirmée : zéro est alors une réponse."""
    lignes, comptes = [], textes.libelles(points).value_counts()
    for nom, code in textes.NOMS.items():
        n = int(comptes.get(nom, 0))
        if not n and code != "confirmee":
            continue
        lignes.append(f"<div>{style.svg(code)}{_texte(nom)}<b>{textes.nombre(n)}</b></div>")
        if nom == textes.LIBELLES["aucune"] and points["teinte"].max() >= 0:
            cases = "".join(f'<i style="background:{t}"></i>' for t in style.TEINTES)
            lignes.append(
                f'<div class="nat-echelle"><section>{_texte("Score le plus haut")}<br>{cases}'
                f"<p><span>faible</span><span>{_texte('proche de 5')}</span></p></section></div>"
            )
    _html(f'<div class="nat-legende">{"".join(lignes)}</div>')


def nombres(valeurs: Iterable[tuple[str, str]]) -> None:
    """Une rangée de grands nombres : (« 1 240 », « enregistrements analysés »)."""
    cases = "".join(f"<div><strong>{_texte(v)}</strong>{_texte(mot)}</div>" for v, mot in valeurs)
    _html(f'<div class="nat-nombres">{cases}</div>')


def remonter(cle: str) -> None:
    """Remet la page en haut quand `cle` change : sous une même adresse, Streamlit garde le
    défilement d'avant."""
    script(f"/* {json.dumps(cle)} */"
           "document.querySelector('[data-testid=\"stMain\"]')?.scrollTo(0, 0)")  # fmt: skip


def script(code: str, cle: str = "haut") -> None:
    """Un script de la page. Son conteneur vide ne prend pas de place : il décalait les titres.
    Entre accolades : rejoué, il redéclarerait ses constantes."""
    with st.container(key=f"nat_script_{cle}"):
        st.html(f"<script>{{{code}\n}}</script>", unsafe_allow_javascript=True)


BOUTON_VERT = '[data-testid="stMain"] button[kind="primary"]:not(:disabled)'


def donner_la_main(cle: str, vers: str = BOUTON_VERT) -> None:
    """Le bouton vert de la page prend la main : après une réponse au clavier, Entrée continue.
    `vers` : un autre élément, un champ à remplir par exemple. Une seule fois par `cle`."""
    script(f"/* {json.dumps(cle)} */ const donner = k => {{ const b = document.querySelector("
           f"{json.dumps(vers)});"
           " if (b) b.focus({preventScroll: true});"
           " else if (k) setTimeout(() => donner(k - 1), 60);"
           " }; setTimeout(() => donner(20), 60);", "main")  # fmt: skip


RETOUR = """
export default function ({ setTriggerValue }) {
  // Quand la page qu'on quitte a fini de céder la place, et seulement alors.
  const dire = () => {
    const app = document.querySelector('[data-testid="stApp"]');
    if (app?.getAttribute("data-test-script-state") !== "notRunning") return setTimeout(dire, 60);
    setTriggerValue("adresse", location.search);
  };
  const retour = () => setTimeout(dire, 200);
  addEventListener("popstate", retour);
  if (!window.natHistorique) {
    window.natHistorique = true;
    const ajouter = history.pushState.bind(history), remplacer = history.replaceState.bind(history);
    let fausse = -1000;
    history.pushState = (etat, titre, adresse) => {
      const vers = new URL(adresse, location);
      if (vers.href === location.href) return;
      const ici = vers.pathname === location.pathname;
      (!ici && performance.now() - fausse < 300 ? remplacer : ajouter)(etat, titre, adresse);
      fausse = ici ? performance.now() : -1000;
    };
  }
  return () => removeEventListener("popstate", retour);
}
"""


@st.cache_resource(show_spinner=False)
def _composant_retour() -> Any:
    return st.components.v2.component("nat_retour", html="<i></i>", js=RETOUR)


def retour_du_navigateur() -> None:
    """Le bouton Retour du navigateur, là où Streamlit s'arrête en chemin. Il refait la page avec
    les paramètres d'avant (`?modele=`, `?point=`) : on lui rend ceux de l'adresse. Et pour ouvrir
    un autre écran il ajoute deux étapes à l'historique, dont une fausse (l'ancien écran, les
    nouveaux paramètres) : la seconde prend la place de la première."""
    with st.container(key="nat_script_retour"):
        rendu = _composant_retour()(key="nat_retour_adresse", on_adresse_change=lambda: None)
    if (adresse := rendu.get("adresse")) is not None:
        st.query_params.from_dict(dict(parse_qsl(adresse.removeprefix("?"))))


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


def clavier_des_tables() -> None:
    """Dans une table, Tab changeait de case, donc ouvrait une ligne. Tab en sort désormais, les
    flèches haut et bas choisissent la ligne depuis la marge, et Entrée l'ouvre."""
    script(
        "if (!window.natTables) { window.natTables = true;"
        "document.addEventListener('keydown', e => {"
        " if (!e.isTrusted || !e.target.closest?.('[data-testid=\"stDataFrame\"]')) return;"
        " if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); e.stopPropagation();"
        "  e.target.dispatchEvent(new KeyboardEvent('keydown', {key: 'ArrowRight',"
        "  code: 'ArrowRight', keyCode: 39, bubbles: true, cancelable: true})); }"
        " else if (['ArrowRight', 'ArrowLeft', 'End'].includes(e.key)) {"
        "  e.preventDefault(); e.stopPropagation(); }"
        " else if (e.key === 'Tab') e.stopPropagation();"
        "}, true); }", "clavier",
    )  # fmt: skip


def proposer_noms(noms: Sequence[str], *cles: str) -> None:
    """Ces noms se proposent pendant la frappe dans les champs de clé `cles`, par la liste du
    navigateur : celle de Streamlit écrirait « Add: » devant un nom nouveau."""
    if not noms:
        return
    champs = ",".join(f".{_classe(c)} input" for c in cles)
    script(
        f"const noms = {json.dumps(list(noms), ensure_ascii=False).replace('<', chr(92) + 'u003c')}"
        ", id = 'nat-noms';"
        "let l = document.getElementById(id);"
        "if (!l) { l = document.createElement('datalist'); l.id = id; document.body.append(l); }"
        "l.replaceChildren(...noms.map(n => { const o = document.createElement('option');"
        " o.value = n; return o; }));"
        f"const poser = k => {{ const x = document.querySelectorAll({json.dumps(champs)});"
        " x.forEach(i => { i.setAttribute('list', id); i.setAttribute('autocomplete', 'off'); });"
        f" if (x.length < {len(cles)} && k) setTimeout(() => poser(k - 1), 100); }}; poser(30);",
        "noms",
    )


def ecoutes(p: Any) -> str:
    """Ce qu'on a déjà écouté d'un point analysé, en une phrase ; vide si la phrase d'état l'a
    dit."""
    if p["etat"] in ("aucune", "non_analysee", "inutilisable"):
        return ""
    dits = [f"{textes.nombre(int(p[c]))} {'écouté' if p[c] < 2 else 'écoutés'} {comment}"
            for c, comment in (("n_ecoutes", "en entier"), ("n_ecoutes_partiel", "en partie"))
            if p[c]]  # fmt: skip
    return f"{', '.join(dits)}." if dits else "Rien n'a encore été écouté."


def colonne() -> AbstractContextManager:
    """La colonne centrée de 640 px (Analyser, messages)."""
    return st.container(key="nat_centre", gap="medium")


def page_large() -> AbstractContextManager:
    """La page centrée de 1 100 px (fiche d'un point, Modèles)."""
    return st.container(key="nat_large", gap="medium")


def retour(vers: str, libelle: str, **parametres: str | None) -> None:
    """« ‹ Carte », en haut à gauche d'un écran de second niveau."""
    cle = f"nat_retour_{vers}"
    if st.button(libelle, icon=":material/chevron_left:", type="tertiary", key=cle):
        contexte.aller(vers, **parametres)


def choix_cible() -> None:
    """Le sélecteur de cible, seulement si le projet en a plusieurs : boutons accolés jusqu'à
    trois, liste au-delà."""
    cibles = contexte.projet().cibles
    if len(cibles) < 2:
        return
    noms = {c.code: textes.typo(textes.majuscule(c.nom)) for c in cibles}
    codes = list(noms)
    reglages: dict[str, Any] = {
        "label": "Cible", "options": codes, "format_func": noms.get, "key": "nat_choix_cible",
        "label_visibility": "collapsed",
    }  # fmt: skip
    actuelle = contexte.cible()
    if len(codes) <= 3:
        choisie = st.segmented_control(**reglages, default=actuelle, required=True)
    else:
        choisie = st.selectbox(**reglages, index=codes.index(actuelle), width=360)
    if choisie and choisie != actuelle:
        st.session_state["nat_cible"] = choisie
        st.rerun()


def bandeau_lecture_seule() -> None:
    if contexte.projet().lecture_seule:
        _html(f'<p class="nat-second nat-ligne">{_texte(textes.LECTURE_SEULE)}</p>')


def erreur(e: ErreurClaire) -> None:
    """Ce qui s'est passé, quoi faire, et le détail replié, à copier."""
    texte(e.quoi)
    if e.que_faire:
        texte(e.que_faire, "second")
    if e.detail:
        with st.expander(textes.typo("Détail à transmettre")):
            st.code(e.detail, language=None, wrap_lines=True)


def _claire(e: Exception) -> ErreurClaire:
    """Une erreur prévue telle quelle ; une erreur imprévue, avec sa trace à transmettre."""
    import traceback

    if isinstance(e, ErreurClaire):
        return e
    return ErreurClaire(
        "Cette page n'a pas pu s'afficher.", "Vos écoutes sont enregistrées.",
        "".join(traceback.format_exception(e)[-6:]),
    )  # fmt: skip


def morceau(run_every: float) -> Callable[[Callable[..., None]], Callable[..., None]]:
    """`st.fragment` pour un écran : relancé seul, il n'est plus sous `protegee`, et son erreur
    s'afficherait en trace Python. Elle se dit à sa place, jusqu'au prochain passage."""

    def entourer(fonction: Callable[..., None]) -> Callable[..., None]:
        @functools.wraps(fonction)
        def corps(*args: Any, **kwargs: Any) -> None:
            try:
                fonction(*args, **kwargs)
            except Exception as e:
                erreur(_claire(e))

        return st.fragment(corps, run_every=run_every)

    return entourer


def protegee(afficher: Callable[[], None]) -> Callable[[], None]:
    """L'écran, entouré : une erreur prévue se dit, une erreur imprévue aussi, sans trace Python."""

    def page() -> None:
        avant, st.session_state["nat_page"] = st.session_state.get("nat_page"), page.__name__
        st.session_state["nat_arrivee"] = avant != page.__name__
        try:
            bandeau_lecture_seule()
            afficher()
        except Exception as e:
            # Pas `colonne()` : l'écran l'a peut-être ouverte, et sa clé ne sert qu'une fois.
            with st.container(key="nat_erreur", gap="medium"):
                erreur(_claire(e))
                st.button("Réessayer", key="nat_reessayer")

    page.__name__ = afficher.__module__.rsplit(".", 1)[-1]
    return page


# --- Tables où l'on clique une ligne --------------------------------------------------------------

# Une colonne vide, en tête. Au premier clic sur un titre (pour trier) et à l'arrivée du clavier, la
# grille choisit d'elle-même la case en haut à gauche : sans cette marge, trier ouvrait une ligne.
MARGE = {"marge": st.column_config.TextColumn("", width=20)}


def avec_marge(table: pd.DataFrame) -> pd.DataFrame:
    """Une table qui a déjà sa colonne `marge`, le signe de l'état par exemple, la garde."""
    return table if "marge" in table else table.assign(marge="")


def ligne_choisie(cases: Sequence[tuple[int, str]]) -> int | None:
    """Le rang de la ligne cliquée ; None pour la marge. On lit une case plutôt qu'une ligne : la
    sélection de lignes ajouterait des cases à cocher."""
    return next((int(rang) for rang, colonne in cases if colonne not in MARGE), None)
