"""Les autres vues de la carte : `liste`, `arborescence`, `tableau`. Chacune reçoit la vue et les
points à montrer (ceux que les filtres laissent), et rend l'identifiant du point qu'on vient de
choisir, ou None : l'écran « Carte » en fait ce qu'il fait d'un clic sur la carte. Un clic sur un
enregistrement, lui, ouvre l'écoute.

`afficher` les réunit avec leur sélecteur, pour les montrer sans la carte."""

from __future__ import annotations

import hashlib
from collections.abc import Iterable
from html import escape

import pandas as pd
import streamlit as st

from kit.naturaliste import (
    composants,
    contexte,
    courbes,
    donnees,
    exploration,
    figures,
    positions,
    style,
    textes,
)

VUES = ("Liste", "Arborescence", "Tableau")
OUVERTS, CLIC = "nat_ouverts", "nat_clic"
# Ce qui entoure la table dans la page : elle s'arrête avant le bas de la fenêtre.
AUTOUR = 392
LIGNES_D_UN_JOUR = 24
POINTS_D_UN_SITE = 100  # lignes montrées d'un coup : neuf cents prenaient cinq secondes par clic


def afficher() -> None:
    vue = contexte.vue()
    gauche, droite = st.columns([3, 1], vertical_alignment="center")
    with gauche:
        composants.titre(textes.phrase_presence(vue.points))
    with droite:
        composants.choix_cible()
    choisie = st.segmented_control("Vue", VUES, default=VUES[0], key="nat_vue_autre",
                                   label_visibility="collapsed", required=True)  # fmt: skip
    if point := {"Liste": liste, "Arborescence": arborescence, "Tableau": tableau}[choisie](vue):
        contexte.aller("point", point=point)


def _points(vue: donnees.Vue, points: pd.DataFrame | None) -> pd.DataFrame:
    return vue.points if points is None else points


def _choix(
    table: pd.DataFrame, cle: str, colonnes: dict, hauteur: int | str, lignes: Iterable[str]
) -> int | None:  # fmt: skip
    """Une table où l'on clique une ligne ; rend son rang. La clé change après chaque choix : sinon
    la ligne resterait choisie au retour, et l'on repartirait aussitôt. Elle change aussi avec ce
    que la table montre : une autre cible ou un filtre gardait la ligne, et un autre point
    s'ouvrait."""
    tour = st.session_state.get(CLIC, 0)
    montre = hashlib.sha256("|".join([contexte.cible(), *map(str, lignes)]).encode())
    cle = f"{cle}_{montre.hexdigest()[:12]}"
    rendu = st.dataframe(
        composants.avec_marge(table), key=f"{cle}_{tour}", hide_index=True, on_select="rerun",
        height=hauteur, selection_mode="single-cell", row_height=38, placeholder="",
        column_config=composants.MARGE | colonnes,
        column_order=["marge", *(c for c in table.columns if c in colonnes and c != "marge")],
    )  # fmt: skip
    rang = composants.ligne_choisie(rendu.selection.cells)
    if rang is None or rang >= len(table):
        return None
    st.session_state[CLIC] = tour + 1
    return rang


# --- Liste ----------------------------------------------------------------------------------------


def liste(
    vue: donnees.Vue, points: pd.DataFrame | None = None, etroite: bool = False
) -> str | None:
    """Tous les points, triables par colonne. C'est aussi la voie du clavier. `etroite` : à côté du
    panneau de la carte, sans ce que le panneau dit déjà."""
    points = _points(vue, points)
    if points.empty:
        composants.texte("Aucun point d'écoute à montrer.", "second")
        return None
    c = st.column_config
    table = exploration.liste(points).rename(columns={"signe": "marge"})
    colonnes = {
        "marge": c.ImageColumn("", width=44),
        "etat": c.TextColumn("État", width=230),
        "site": c.TextColumn("Site"),
        "enregistreur": c.TextColumn("Enregistreur", width=110),
        "debut": c.DateColumn("Début", format="DD/MM/YYYY", width=100),
        "enregistrements": c.NumberColumn("Enregistrements", width=130),
        "analyses": c.NumberColumn("Analysés", width=85),
        "detections": c.NumberColumn("À écouter", width=90,
                                     help="Détections et signaux isolés du modèle, pas encore "
                                          "écoutés."),
        "ecoutes": c.NumberColumn("Écoutés", width=85, help="En entier ou en partie."),
        "entendus": c.NumberColumn("Entendus", width=85,
                                   help="Enregistrements où une présence a été entendue."),
        "dementis": c.NumberColumn("Écartés", width=80,
                                   help="Détections du modèle, et signaux isolés, écartés à "
                                        "l’écoute."),
        "score": c.TextColumn("Score le plus haut", width=140,
                              help=textes.typo(textes.explication_score(vue))),
    }  # fmt: skip
    for nom in ("enregistrements", "analyses", "detections", "ecoutes", "entendus", "dementis"):
        colonnes[nom] |= {"alignment": "left"}  # sous son titre, qui ne se place qu'à gauche
    # Sans analyse, le nombre d'enregistrements est tout ce qu'on sait d'un point.
    del colonnes["enregistrements" if points["n_analyses"].any() else "analyses"]
    if not vue.conclut:
        del colonnes["detections"]
    if not table["dementis"].any():
        del colonnes["dementis"]
    if points["score_max"].isna().all():
        del colonnes["score"]
    if (points["enregistreur"] == points["site"]).all():
        del colonnes["enregistreur"]
    if etroite:
        # Le début reste : un même enregistreur posé deux fois fait deux points d'écoute.
        for nom in ("ecoutes", "entendus", "dementis"):
            colonnes.pop(nom, None)
        if "score" in colonnes:  # sous son titre entier, la colonne sortait du cadre
            colonnes["score"] |= {"label": "Score", "width": 80}
    haut = 40 + 38 * len(table)
    composants.texte("Cliquez sur une ligne pour ouvrir le point, sur un titre de colonne pour "
                     "trier.", "petit")  # fmt: skip
    # Une table plus longue que la page est coupée au milieu d'une ligne (40 px de titres, puis des
    # lignes de 38), pour qu'on voie qu'il y a une suite.
    place = f"max(320px,calc(100vh - {AUTOUR}px - var(--nat-avis) - var(--nat-lecture)))"
    coupe = f"(round(down,{place} - 59px,38px) + 59px)"
    st.html(
        f"<style>.st-key-nat_table {{flex:none!important;height:min({haut}px,{place})!important;"
        f"height:min({haut}px,calc({coupe} + clamp(0px,({place} - {haut - 1}px)*999,19px)))"
        "!important}</style>"
    )
    with st.container(key="nat_table", height="stretch"):
        rang = _choix(table, "nat_liste", colonnes, "stretch", points["id"])
    return None if rang is None else str(points["id"].iloc[rang])


# --- Arborescence ---------------------------------------------------------------------------------


def _ligne(cle: str, texte: str, suite: str, niveau: int) -> bool:
    """Une ligne qui se déplie d'un clic, n'importe où ; rend vrai si elle est ouverte."""
    ouverts: set[str] = st.session_state.setdefault(OUVERTS, set())
    ouvert = cle in ouverts
    with st.container(horizontal=True, gap=None):
        if niveau:
            st.space(28 * niveau)
        chevron = ":material/expand_more:" if ouvert else ":material/chevron_right:"
        if st.button(
            f"**{textes.litteral(texte)}** :small[{textes.litteral(suite)}]",
            key=f"nat_arbre_{cle}",
            type="tertiary",
            icon=chevron,
            width="stretch",
        ):
            ouverts.symmetric_difference_update({cle})
            st.rerun()
    return ouvert


def arborescence(vue: donnees.Vue, points: pd.DataFrame | None = None) -> str | None:
    """Site, point, jour, enregistrement. Rien n'est lu ni dessiné sous une ligne fermée."""
    points = _points(vue, points)
    if points.empty:
        composants.texte("Aucun point d'écoute à montrer.", "second")
        return None
    choisi = None
    composants.signes({f"nat_arbre_p|{p['id']}": p for _, p in points.iterrows()})
    with st.container(gap=None, key="nat_arbre"):
        ranges = points.sort_values(
            ["site", "enregistreur", "debut"],
            key=lambda c: c if c.name == "debut" else c.map(positions.sans_accent),
        )
        for site, siens in ranges.groupby("site", sort=False):
            # Les mêmes états que la légende, chacun son compte.
            suite, etats = textes.points(len(siens)), siens["etat"].value_counts()
            for etat, mots in (("confirmee", "présence confirmée sur {}"),
                               ("probable", "détection probable sur {}"),
                               ("a_verifier", "{} à vérifier")):  # fmt: skip
                if n := int(etats.get(etat, 0)):
                    suite += f", {mots.format(textes.nombre(n))}"
            if gris := int(etats.get("non_analysee", 0)):
                suite += (f", {textes.nombre(gris)} pas encore "
                          f"{'analysé' if gris < 2 else 'analysés'}")  # fmt: skip
            if _ligne(f"s|{site}", site, suite, 0):
                cle = f"nat_arbre_suite|{site}"
                montres = st.session_state.get(cle, POINTS_D_UN_SITE)
                for _, p in siens.iloc[:montres].iterrows():
                    choisi = _point(vue, p) or choisi
                if (reste := len(siens) - montres) > 0:
                    _suite_du_site(cle, montres, reste)
    return choisi


def _suite_du_site(cle: str, montres: int, reste: int) -> None:
    n = min(reste, POINTS_D_UN_SITE)
    combien = f"Voir {textes.nombre(n)} points de plus" if n > 1 else "Voir un point de plus"
    with st.container(horizontal=True, gap=None):
        st.space(36)
        if st.button(f"{combien} sur les {textes.nombre(reste)} qui restent" if reste > n else
                     combien, key=f"{cle}|suite", type="tertiary"):  # fmt: skip
            st.session_state[cle] = montres + n
            st.rerun()


def _point(vue: donnees.Vue, p: pd.Series) -> str | None:
    suite = f"{textes.periode(p['debut'], p['fin'])}, {textes.libelle(p).lower()}"
    if not _ligne(f"p|{p['id']}", str(p["enregistreur"]), suite, 1):
        return None
    with st.container(horizontal=True, gap="small"):
        st.space(80)
        fiche = st.button("Voir la fiche du point", key=f"nat_fiche_{p['id']}", type="tertiary")
    rec = vue.du_point(p["id"])
    for j in exploration.jours(rec).itertuples(index=False):
        texte = "Sans date" if j.jour == exploration.SANS_DATE else textes.jour(j.jour)
        suite = textes.enregistrements(j.n)
        if j.analyses and j.analyses < j.n:
            suite += f", {textes.nombre(j.analyses)} {'analysé' if j.analyses < 2 else 'analysés'}"
        if j.analyses and vue.conclut:
            suite += f", {textes.nombre(j.detections)} avec détection"
        if j.reserves:
            combien = "" if j.reserves == j.n else f"{textes.nombre(j.reserves)} "
            mot = "réservé" if j.reserves < 2 else "réservés"
            suite += f", {combien}{mot} à l'évaluation"
        if _ligne(f"j|{p['id']}|{j.jour}", texte, suite, 2):
            _enregistrements(vue, rec, p["id"], j.jour)
    return p["id"] if fiche else None


def _enregistrements(vue: donnees.Vue, rec: pd.DataFrame, point: str, jour: str) -> None:
    table = exploration.du_jour(rec, jour, vue.conclut)
    titre, table["duree"] = textes.durees(table["duree_s"])
    sans_date = jour == exploration.SANS_DATE  # c'est alors le nom du fichier qui se lit
    c = st.column_config
    colonnes = {
        "heure": c.TextColumn("Fichier" if sans_date else "Heure", width=200 if sans_date else 80),
        "duree": c.TextColumn(titre, width=120), "score": c.TextColumn("Score", width=80),
        "etat": c.TextColumn("Modèle", width=220), "ecoute": c.TextColumn("Écoute", width=120),
    }  # fmt: skip
    with st.container(horizontal=True, gap=None):
        st.space(84)
        with st.container(width=800 if sans_date else 680, gap="xsmall"):
            composants.texte("Cliquez sur une ligne pour l'écouter.", "petit")
            # Un jour à raison d'un fichier par heure tient sans défiler ; au-delà, la coupe tombe
            # au milieu d'une ligne, pour qu'on voie qu'il y a une suite.
            n = len(table)
            haut = 40 + 38 * n if n <= LIGNES_D_UN_JOUR else 40 + 38 * 12 + 19
            rang = _choix(table, f"nat_jour_{point}_{jour}", colonnes, haut, table["id"])
    if rang is None:
        return
    choisi = table["id"].iloc[rang]
    if donnees.ecoutable(vue, choisi):
        contexte.aller("ecoute", point=point, enregistrement=choisi)
    composants.texte("Cet enregistrement sert à évaluer le modèle : il ne s'écoute pas ici.",
                     "second")  # fmt: skip


# --- Tableau croisé -------------------------------------------------------------------------------


def _colonne(valeur: object, colonnes: str) -> str:
    if colonnes == "heures":
        return f"{int(valeur)} h"
    annee, mois = str(valeur).split("-")
    return f"{figures.MOIS_COURTS[int(mois) - 1]}<br><small>{annee}</small>"


def tableau(vue: donnees.Vue, points: pd.DataFrame | None = None) -> str | None:
    """Sites en lignes, mois ou heures en colonnes. Le nom d'un site ouvre la liste de ses points :
    rend None, et range le site voulu dans `SITE_VOULU`."""
    points = _points(vue, points)
    if vue.modele is not None and not vue.conclut:
        composants.texte("Pas de tableau : ce modèle ne permet pas de conclure.", "second")
        return None
    colonnes = st.segmented_control(
        "Colonnes", exploration.COLONNES_CROISEES, default="mois", key="nat_croise", required=True,
        format_func={"mois": "Par mois", "heures": "Par heure"}.get, label_visibility="collapsed",
    )  # fmt: skip
    # Découper de longs fichiers relit leurs scores : pas à chaque clic.
    demande = (tuple(points["id"]), colonnes)
    garde = st.session_state.get("nat_croise_lu")
    if garde is None or garde[0] is not vue or garde[1] != demande:
        garde = st.session_state["nat_croise_lu"] = (
            vue, demande, exploration.croiser(vue, points, colonnes))  # fmt: skip
    t = garde[2]
    if t.empty:
        composants.texte("Aucun enregistrement daté à montrer.", "second")
    else:
        unite = "Enregistrements avec détection, sur enregistrements analysés."
        if colonnes == "heures" and any(courbes.decoupes(vue, i) for i in points["id"]):
            unite += " Un long fichier compte à chacune de ses heures."
        composants.texte(f"{unite} {textes.AVEC_DETECTION} Une case vide : aucun enregistrement."
                         + ("" if t["analyses"].all() else " Un tiret : pas encore analysé."),
                         "second")  # fmt: skip
        rendu = _composant_tableau()(key="nat_croise_table", data=_table(t, colonnes),
                                     on_site_change=lambda: None)  # fmt: skip
        if site := rendu.get("site"):
            st.session_state[SITE_VOULU] = site
            return None
        parts = ("0", "moins de 10 %", "10 à 50 %", "50 % et plus")
        fonds = (style.BLANC, *style.PARTS)
        cases = "".join(f'<span><i style="background:{fond}"></i>{textes.typo(mot)}</span>'
                        for fond, mot in zip(fonds, parts, strict=True))  # fmt: skip
        st.html(f'<style>{_CSS}</style><p class="nat-petit nat-parts">Part avec détection : {cases}'
                "</p>")  # fmt: skip
    hors = exploration.hors_tableau(vue, points)
    mots = [f"{textes.nombre(hors[k])} {nom if hors[k] < 2 else noms}" for k, nom, noms in (
        ("reserves", "réservé à l'évaluation", "réservés à l'évaluation"),
        ("ecartes", "inutilisable", "inutilisables"),
        ("sans_date", "sans date", "sans date"),
        ("a_analyser", "pas encore analysé", "pas encore analysés"),
    ) if hors[k]]  # fmt: skip
    if mots:
        composants.texte(f"Non comptés : {', '.join(mots)}.", "petit")
    return None


SITE_VOULU = "nat_site_voulu"  # cliqué dans le tableau ; la carte ouvre la liste de ses points


@st.cache_resource(show_spinner=False)
def _composant_tableau():
    return st.components.v2.component(
        "nat_tableau", html='<div class="place"></div>', css=_CSS,
        js="""export default function ({ data, parentElement, setTriggerValue }) {
          const table = parentElement.querySelector(".place");
          if (table.dataset.lu !== data) { table.dataset.lu = data; table.innerHTML = data; }
          table.onclick = e => {
            const nom = e.target.closest("button[data-site]")?.dataset.site;
            if (nom) setTriggerValue("site", nom);
          };
        }""",
    )  # fmt: skip


_CSS = f"""
.nat-croise {{overflow-x:auto}}
.nat-croise table {{border-collapse:separate;border-spacing:2px;font-size:14px;
  font-variant-numeric:tabular-nums}}
.nat-croise th {{font-weight:400;color:{style.TEXTE_SECOND};padding:4px 8px;line-height:1.25;
  text-align:center;border:0}}
.nat-croise th small {{font-size:12px}}
.nat-croise tbody th {{text-align:left;color:{style.TEXTE};white-space:nowrap;position:sticky;
  left:0;background:{style.BLANC};padding-right:16px}}
.nat-croise td {{min-width:64px;height:38px;padding:0 8px;text-align:center;white-space:nowrap;
  border:0;border-radius:4px}}
.nat-croise td.vue {{box-shadow:inset 0 0 0 1px {style.FILET}}}
.nat-croise td span {{color:{style.TEXTE_SECOND}}}
.nat-croise td.fort, .nat-croise td.fort span {{color:{style.BLANC}}}
.nat-croise td.moyen span {{color:{style.TEXTE}}}
.nat-croise button {{font:inherit;color:{style.ACCENT};background:none;border:0;padding:4px 0;
  cursor:pointer;border-radius:4px}}
.nat-croise button:hover {{text-decoration:underline}}
.nat-croise button:focus-visible {{outline:2px solid {style.ACCENT};outline-offset:2px}}
.nat-croise {{font-family:{style.POLICE};color:{style.TEXTE}}}
/* Vingt-quatre colonnes tiennent sans défiler : le total passe sous le compte. */
.nat-croise.heures th {{padding:4px 0}}
.nat-croise.heures tbody th {{padding-right:12px}}
.nat-croise.heures td {{min-width:42px;height:44px;padding:0 2px;line-height:1.25}}
.nat-croise.heures td span {{display:block;font-size:12px}}
.nat-parts span {{margin-left:12px}}
.nat-parts i {{display:inline-block;width:14px;height:14px;border-radius:3px;margin-right:6px;
  vertical-align:-2px;box-shadow:inset 0 0 0 1px {style.GRIS_CONTOUR}}}
"""


def _table(t: pd.DataFrame, colonnes: str) -> str:
    tetes = range(24) if colonnes == "heures" else sorted(t["colonne"].unique())
    cases = {(r.site, r.colonne): r for r in t.itertuples(index=False)}
    lignes = []
    for site in sorted(t["site"].unique(), key=positions.sans_accent):
        nom = escape(str(site), quote=True)
        ligne = (f'<th scope="row"><button type="button" title="Voir les points de ce site" '
                 f'data-site="{nom}">{nom}</button></th>')  # fmt: skip
        for c in tetes:
            r = cases.get((site, c))
            if r is None:
                ligne += "<td></td>"
            elif not r.analyses:
                ligne += '<td class="vue" title="Pas encore analysé"><span>–</span></td>'
            else:
                fond = exploration.teinte_de(r.detections / r.analyses)
                fort = {style.PARTS[-1]: " fort", style.PARTS[1]: " moyen"}.get(fond, "")
                ligne += (f'<td class="vue{fort}" style="background:{fond}">'
                          f"{textes.nombre(r.detections)}"
                          f"<span> / {textes.nombre(r.analyses)}</span></td>")  # fmt: skip
        lignes.append(f"<tr>{ligne}</tr>")
    entetes = "".join(f'<th scope="col">{_colonne(c, colonnes)}</th>' for c in tetes)
    return (f'<div class="nat-croise {colonnes}"><table><thead><tr><th></th>{entetes}</tr></thead>'
            f"<tbody>{''.join(lignes)}</tbody></table></div>")  # fmt: skip
