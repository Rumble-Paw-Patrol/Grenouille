"""Les dessins : la carte sans réseau (Plotly), la carte sur le plan en ligne (pydeck), les courbes
d'un point. Aucune de ces figures n'appelle le réseau, sauf `en_ligne`, que l'écran ne construit
qu'après un choix de l'utilisateur.

**Points superposés.** Un endroit porte souvent plusieurs périodes, et les enregistreurs d'un site
sont proches : à l'échelle d'un territoire, leurs signes se couvrent, et un clic se trompe de point.
Les points à moins de `PROCHES` pixels les uns des autres forment donc un seul signe, celui de
l'état le plus fort, avec leur nombre à côté. Le regroupement dépend de l'étendue montrée :
agrandir un endroit les sépare.
"""

from __future__ import annotations

import base64
import json
import math
from dataclasses import dataclass
from html import escape
from typing import Any
from urllib.parse import quote

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from kit.naturaliste import style, textes
from kit.naturaliste.points import ETATS
from kit.naturaliste.positions import INVENTEE

LARGEUR, HAUTEUR = 900, 500  # taille supposée de la carte, en pixels, pour regrouper
PLUS_ETROITE = 1.2  # largeur sur hauteur de la carte, dans la fenêtre la moins large
PROCHES = 16
CHOISI = 27  # diamètre du signe choisi
KM_PAR_DEGRE = 111.32
SITES_NOMMES = 25  # au-delà, les noms de sites se lisent au survol
POLICE = {"family": style.POLICE, "color": style.TEXTE}
EFFORT = "#C7C7CC"
MARGE = "#A9A9AF"
MOIS_COURTS = ("janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.",
               "nov.", "déc.")  # fmt: skip

# Plan IGN, sans clé d'accès, sous Licence Ouverte. Le seul réglage à changer pour un autre fond.
TUILES = (
    "https://data.geopf.fr/wmts?SERVICE=WMTS&REQUEST=GetTile&VERSION=1.0.0"
    "&LAYER=GEOGRAPHICALGRIDSYSTEMS.PLANIGNV2&STYLE=normal&TILEMATRIXSET=PM&FORMAT=image/png"
    "&TILEMATRIX={z}&TILEROW={y}&TILECOL={x}"
)
TUILES_SOURCE = "Plan IGN, © IGN Géoplateforme"


@dataclass(frozen=True)
class Etendue:
    """Le rectangle montré, en degrés, marges comprises."""

    ouest: float
    est: float
    sud: float
    nord: float

    @property
    def cosinus(self) -> float:
        return max(0.05, math.cos(math.radians((self.sud + self.nord) / 2)))

    @property
    def degres_par_pixel(self) -> float:
        """Degrés de latitude pour un pixel, sur la carte supposée."""
        return max(
            (self.est - self.ouest) * self.cosinus / LARGEUR, (self.nord - self.sud) / HAUTEUR
        )


def etendue(points: pd.DataFrame, marge: float = 0.12) -> Etendue:
    """Le rectangle qui contient `points`, jamais plus étroit que 400 m."""
    lat, lon = points["latitude"], points["longitude"]
    cos = max(0.05, math.cos(math.radians(float(lat.mean()))))
    demi_y = max((lat.max() - lat.min()) * (0.5 + marge), 0.2 / KM_PAR_DEGRE)
    demi_x = max((lon.max() - lon.min()) * (0.5 + marge), 0.2 / KM_PAR_DEGRE / cos)
    x, y = (lon.max() + lon.min()) / 2, (lat.max() + lat.min()) / 2
    return Etendue(float(x - demi_x), float(x + demi_x), float(y - demi_y), float(y + demi_y))


def grouper(points: pd.DataFrame, vue: Etendue) -> pd.DataFrame:
    """Un signe par endroit : `ids` (tuple), `n`, `latitude`, `longitude`, et, ceux du point le plus
    fort, `etat`, `signe` (de `style.SIGNES`) et `teinte`. `points` suit l'ordre de `Vue.points`, le
    plus fort d'abord."""
    pixel, cos = vue.degres_par_pixel, vue.cosinus
    ancres: list[dict[str, Any]] = []
    for p in points.itertuples(index=False):
        for a in ancres:
            ecart = math.hypot((p.longitude - a["longitude"]) * cos, p.latitude - a["latitude"])
            if ecart < PROCHES * pixel:
                a["ids"] += (p.id,)
                break
        else:
            ancres.append({"ids": (p.id,), "latitude": p.latitude, "longitude": p.longitude,
                           "etat": p.etat, "signe": textes.signe(p._asdict()),
                           "teinte": int(p.teinte)})  # fmt: skip
    return pd.DataFrame(
        ancres, columns=["ids", "latitude", "longitude", "etat", "signe", "teinte"]
    ).assign(n=lambda t: t["ids"].map(len))  # fmt: skip


def survol(point: pd.Series) -> str:
    """Ce que dit un signe quand on passe dessus, lignes séparées par `<br>`, noms échappés."""
    lignes = [f"<b>{escape(textes.nom_point(point))}</b>",
              textes.majuscule(textes.periode(point["debut"], point["fin"])),
              textes.libelle(point)]  # fmt: skip
    if not pd.isna(point["score_max"]) and point["n_analyses"]:
        lignes.append(f"Score le plus haut : {textes.note(point['score_max'])} sur 10")
    if point["n_analyses"]:
        n = int(point["n_analyses"])
        lignes.append(textes.compte(n, "enregistrement analysé", "enregistrements analysés"))
    if ecartes := textes.ecartes_a_l_ecoute(point):
        lignes.append(ecartes)
    if point["peu_de_donnees"]:
        lignes.append("Peu de données")
    if point["position"] == INVENTEE:
        lignes.append("Position inventée")
    return textes.typo("<br>".join(lignes))


def _survol_groupe(ids: tuple[str, ...], par_id: pd.DataFrame) -> str:
    if len(ids) == 1:
        return survol(par_id.loc[ids[0]])
    noms = [
        f"{escape(textes.nom_point(p))}, {textes.periode(p['debut'], p['fin'])} : "
        f"{textes.libelle(p).lower()}"
        for _, p in par_id.loc[list(ids[:6])].iterrows()
    ]
    reste = [f"et {len(ids) - 6} autres"] if len(ids) > 6 else []
    return textes.typo("<br>".join([f"<b>{textes.points(len(ids))} ici</b>", *noms, *reste]))


def _echelle(vue: Etendue) -> tuple[float, str]:
    """Longueur de la barre d'échelle : (degrés de longitude, « 5 km »)."""
    km = (vue.est - vue.ouest) * vue.cosinus * KM_PAR_DEGRE
    km = max(km, (vue.nord - vue.sud) * KM_PAR_DEGRE)
    puissance = 10 ** math.floor(math.log10(km / 5))
    longueur = max(f * puissance for f in (1, 2, 5) if f * puissance <= km / 5)
    texte = f"{textes.nombre(longueur)} km" if longueur >= 1 else f"{round(longueur * 1000)} m"
    return longueur / KM_PAR_DEGRE / vue.cosinus, texte


def _noms_de_sites(points: pd.DataFrame, groupes: pd.DataFrame, vue: Etendue) -> list[dict]:
    """Le nom de chaque site au-dessus de son point le plus au nord ; dessous ou à côté s'il y
    couvre un signe ou un autre nom ; nulle part s'il n'y a de place pour lui autour. Un signe qui
    réunit plusieurs sites dit leur nombre. `dx`, `dy` : décalage en pixels, vers le haut."""
    if points["site"].nunique() > SITES_NOMMES:
        return []
    pixel, cos = vue.degres_par_pixel, vue.cosinus
    pris = [(g.longitude * cos / pixel, g.latitude / pixel, 14, 12) for g in
            groupes.itertuples(index=False)]  # fmt: skip
    pris += [(g.longitude * cos / pixel + 22, g.latitude / pixel, 8, 9) for g in
             groupes[groupes["n"] > 1].itertuples(index=False)]  # leur nombre  # fmt: skip
    sortie = []
    a_nommer = []
    ensemble: set[str] = set()  # points sous un signe qui réunit plusieurs sites
    par_id = points.set_index("id")
    for g in groupes.itertuples(index=False):
        n = par_id.loc[list(g.ids), "site"].nunique()
        if n > 1:
            ensemble.update(g.ids)
            a_nommer.append((f"{n} sites", {"longitude": g.longitude, "latitude": g.latitude}))
    for site, siens in points.groupby("site", sort=True):
        haut = siens.loc[siens["latitude"].idxmax()]
        if haut["id"] not in ensemble:
            a_nommer.append((str(site), haut))
    for site, haut in a_nommer:
        demi = 3.7 * len(site)
        for dx, dy in ((0, 24), (0, -24), (demi + 18, 0), (-demi - 18, 0)):
            x, y = haut["longitude"] * cos / pixel + dx, haut["latitude"] / pixel + dy
            if all(abs(x - a) > demi + large or abs(y - b) > 9 + haute
                   for a, b, large, haute in pris):  # fmt: skip
                pris.append((x, y, demi, 9))
                sortie.append({"x": haut["longitude"], "y": haut["latitude"], "texte": site,
                               "dx": round(dx), "dy": dy})  # fmt: skip
                break
    return sortie


def _infobulle() -> dict[str, Any]:
    return {"bgcolor": style.BLANC, "bordercolor": style.FILET, "align": "left",
            "font": {**POLICE, "size": 14}}  # fmt: skip


def carte(points: pd.DataFrame, vue: Etendue, depuis: tuple[str, ...] = ()) -> go.Figure:
    """La carte sans réseau. `points` : lignes de `Vue.points` qui ont une position. `depuis` :
    points choisis ailleurs que sur ce dessin, à entourer. `customdata` : identifiants du signe,
    séparés par des virgules."""
    groupes = grouper(points, vue)
    par_id = points.set_index("id", drop=False)
    figure = go.Figure()
    choisi = groupes[[bool(set(ids) & set(depuis)) for ids in groupes["ids"]]]
    if len(choisi):
        figure.add_scatter(
            x=choisi["longitude"], y=choisi["latitude"], mode="markers", hoverinfo="skip",
            marker={"symbol": "circle", "size": 36, "color": "rgba(31,107,69,.14)",
                    "line": {"color": style.ACCENT, "width": 1.5}},
        )  # fmt: skip
    # Un seul tracé pour tous les signes : avec un tracé par état, Plotly garde agrandi le signe
    # choisi juste avant. Le plus fort est dessiné en dernier, donc au-dessus.
    rang = groupes["etat"].map({e: i for i, e in enumerate(ETATS)})
    dessines = groupes.loc[rang.sort_values(ascending=False, kind="stable").index]
    signes = [style.SIGNES[s] for s in dessines["signe"]]
    figure.add_scatter(
        x=dessines["longitude"], y=dessines["latitude"], mode="markers+text",
        customdata=[",".join(ids) for ids in dessines["ids"]],
        text=["✓" if e == "confirmee" else "" for e in dessines["etat"]],
        textfont={"color": style.BLANC, "size": 12},
        marker={
            "symbol": [s.forme for s in signes], "size": [s.taille for s in signes], "opacity": 1,
            "color": [style.fond(s, t) for s, t in
                      zip(dessines["signe"], dessines["teinte"], strict=True)],
            "line": {"color": [s.contour for s in signes], "width": [s.trait for s in signes]},
        },
        selected={"marker": {"opacity": 1, "size": CHOISI}, "textfont": {"color": style.BLANC}},
        unselected={"marker": {"opacity": 1}, "textfont": {"color": style.BLANC}},
        hovertext=[_survol_groupe(ids, par_id) for ids in dessines["ids"]], hoverinfo="text",
    )  # fmt: skip
    for g in groupes[groupes["n"] > 1].itertuples(index=False):
        figure.add_annotation(
            x=g.longitude, y=g.latitude, text=f"<b>{g.n}</b>", showarrow=False, xshift=22,
            font={**POLICE, "size": 13},
        )  # fmt: skip
    for nom in _noms_de_sites(points, groupes, vue):
        figure.add_annotation(
            x=nom["x"], y=nom["y"], text=escape(nom["texte"]), showarrow=False,
            xshift=nom["dx"], yshift=nom["dy"],
            font={**POLICE, "size": 13, "color": style.TEXTE_SECOND},
        )  # fmt: skip
    if (points["position"] == INVENTEE).any():  # dans l'image, pour qu'une copie d'écran le porte
        figure.add_annotation(
            xref="paper", yref="paper", x=0, y=1, xanchor="left", yanchor="top", xshift=12,
            yshift=-10, showarrow=False, text=textes.typo(textes.positions_inventees(points)),
            bgcolor=style.BLANC, bordercolor=style.FILET, borderpad=6, font={**POLICE, "size": 14},
        )  # fmt: skip
    # Pour garder les distances, Plotly élargit un des deux axes à chaque changement de taille, et
    # ne revient jamais en arrière : le cadrage dépendait des tailles traversées à l'ouverture. On
    # fixe donc ce qui se voit en hauteur, l'autre axe, donné très étroit, prend la place qu'il y
    # a ; et le premier dessin est plus haut que toute fenêtre, pour ne faire ensuite que réduire.
    marge = 0.05 * (vue.nord - vue.sud)  # sous la barre d'échelle
    haut = max(vue.nord - vue.sud + marge, (vue.est - vue.ouest) * vue.cosinus / PLUS_ETROITE)
    x, y = (vue.ouest + vue.est) / 2, (vue.nord + vue.sud - marge) / 2
    figure.update_layout(
        margin={"l": 0, "r": 0, "t": 0, "b": 0}, plot_bgcolor=style.FOND_DOUX, height=3000,
        paper_bgcolor=style.FOND_DOUX, dragmode="pan", clickmode="event+select", font=POLICE,
        uirevision="carte",
        hoverlabel=_infobulle(), hoverdistance=24, showlegend=False,
        xaxis={"visible": False, "range": [x - haut / 100, x + haut / 100]},
        yaxis={"visible": False, "scaleanchor": "x", "scaleratio": 1 / vue.cosinus,
               "range": [y - haut / 2, y + haut / 2]},
    )  # fmt: skip
    return figure


# --- Plan en ligne --------------------------------------------------------------------------------


def _image(signe: str, teinte: int, n: int) -> str:
    """Le signe et, à sa droite, le nombre de points de l'endroit."""
    contenu = f'<image href="{style.image(signe, teinte)}" x="10" y="0" width="28" height="28"/>'
    if n > 1:
        contenu += (f'<text x="41" y="19" font-family="Segoe UI,Arial" font-size="13" '
                    f'font-weight="700" fill="{style.TEXTE}" stroke="#fff" stroke-width="3" '
                    f'paint-order="stroke">{n}</text>')  # fmt: skip
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="120" height="56" viewBox="0 0 60 28">'
           f"{contenu}</svg>")  # fmt: skip
    return "data:image/svg+xml;base64," + base64.b64encode(svg.encode()).decode()


def en_ligne(points: pd.DataFrame, vue: Etendue, choisis: tuple[str, ...] = ()) -> Any:
    """La même carte sur le plan en ligne. Le style voyage dans une adresse `data:` : laissé à
    `None`, pydeck appellerait un autre fournisseur, sans le dire."""
    import pydeck as pdk

    par_id = points.set_index("id", drop=False)
    groupes = grouper(points, vue)
    signes = [
        {"ids": ",".join(g.ids), "lon": float(g.longitude), "lat": float(g.latitude),
         "texte": _survol_groupe(g.ids, par_id), "choisi": bool(set(g.ids) & set(choisis)),
         "signe": {"url": _image(g.signe, g.teinte, g.n), "width": 120, "height": 56,
                   "anchorX": 48, "anchorY": 28}}
        for g in groupes.iloc[::-1].itertuples(index=False)
    ]  # fmt: skip
    anneau = pdk.Layer(
        "ScatterplotLayer", [s for s in signes if s["choisi"]], id="anneau",
        get_position="[lon, lat]", get_radius=18, radius_units="'pixels'", stroked=True,
        get_fill_color=[255, 255, 255, 150], get_line_color=[31, 107, 69],
        line_width_units="'pixels'", get_line_width=2,
    )  # fmt: skip
    couche = pdk.Layer(
        "IconLayer", signes, id="points", get_position="[lon, lat]", get_icon="signe",
        get_size=28, pickable=True,
    )  # fmt: skip
    barre, longueur = _echelle(vue)
    gauche = vue.ouest + 0.02 * (vue.est - vue.ouest)
    mots = [{"lon": n["x"], "lat": n["y"], "mot": n["texte"], "decale": [n["dx"], -n["dy"]],
             "ancre": "middle"} for n in _noms_de_sites(points, groupes, vue)]  # fmt: skip
    mots.append({"lon": gauche, "lat": vue.sud, "mot": longueur, "decale": [0, -10],
                 "ancre": "start"})  # fmt: skip
    noms = pdk.Layer(
        "TextLayer", mots, id="noms", get_position="[lon, lat]", get_text="mot", get_size=13,
        get_color=[29, 29, 31], get_pixel_offset="decale", get_text_anchor="ancre",
        font_family=pdk.types.String("Segoe UI, Arial, sans-serif"), background=True,
        get_background_color=[255, 255, 255, 190], background_padding=[4, 1],
        character_set=pdk.types.String("auto"),
    )  # fmt: skip
    echelle = pdk.Layer(
        "LineLayer", [{"de": [gauche, vue.sud], "a": [gauche + barre, vue.sud]}], id="echelle",
        get_source_position="de", get_target_position="a", get_color=[85, 85, 90], get_width=2,
        width_units="'pixels'",
    )  # fmt: skip
    tour = 360 * LARGEUR / 512
    zoom = min(
        math.log2(tour / max(vue.est - vue.ouest, 1e-6)),
        math.log2(360 * HAUTEUR / 512 * vue.cosinus / max(vue.nord - vue.sud, 1e-6)),
    )
    deck = pdk.Deck(
        [anneau, couche, echelle, noms],
        initial_view_state=pdk.ViewState(
            longitude=(vue.ouest + vue.est) / 2, latitude=(vue.sud + vue.nord) / 2,
            zoom=min(zoom, 17),
        ),
        map_provider="carto", map_style="light",
        tooltip={"html": "{texte}", "style": {
            "backgroundColor": style.BLANC, "color": style.TEXTE, "fontSize": "14px",
            "border": f"1px solid {style.FILET}", "borderRadius": "6px"}},
    )  # fmt: skip
    fond = {
        "version": 8,
        "sources": {"plan": {"type": "raster", "tileSize": 256, "tiles": [TUILES], "maxzoom": 18}},
        "layers": [
            {"id": "fond", "type": "background", "paint": {"background-color": style.FOND_DOUX}},
            {"id": "plan", "type": "raster", "source": "plan"},
        ],
    }
    deck.map_style = "data:application/json," + quote(json.dumps(fond))
    return deck


# --- Courbes --------------------------------------------------------------------------------------


def pourcent(part: float) -> str:
    """« 12 % », « moins de 1 % » : un arrondi à zéro ne dit pas zéro."""
    if 0 < part < 0.005:
        return "moins de 1 %"
    return f"{round(100 * part)} %"


def au_plus(part: float) -> str:
    """« 7 % » : une borne haute s'arrondit vers le haut, comme dans « Modèles » (`qualite`)."""
    return f"{math.ceil(100 * part - 1e-9)} %"


def _bulles(serie: pd.DataFrame, noms: list[str], unite: tuple[str, str]) -> list[str]:
    sortie = []
    for nom, s in zip(noms, serie.itertuples(index=False), strict=True):
        if not s.n:
            sortie.append(textes.typo(f"<b>{nom}</b><br>Aucun enregistrement analysé"))
            continue
        lignes = [f"<b>{nom}</b>", f"{pourcent(s.part)} : {textes.nombre(s.k)} sur "
                  f"{textes.compte(int(s.n), *unite)}"]  # fmt: skip
        if s.bas == s.bas:
            lignes.append(f"Marge d'incertitude : de {pourcent(s.bas)} à {pourcent(s.haut)}")
        sortie.append(textes.typo("<br>".join(lignes)))
    return sortie


def sommet(serie: pd.DataFrame, niveau: float | None = None) -> float:
    """Le haut de l'axe : le palier au-dessus de tout ce qui se dessine."""
    haut = max(0.1, float(np.nanmax([*serie["part"], *serie["haut"], niveau or 0])))
    pas = _pas(haut)
    return min(1.0, math.ceil(haut / pas) * pas)


def _pas(haut: float) -> float:
    return next(p for p in (0.05, 0.1, 0.2, 0.25, 0.5) if haut / p <= 4)


def courbe(
    serie: pd.DataFrame,
    noms: list[str],
    reperes: dict[int, str],
    unite: tuple[str, str],
    effort: str,
    niveau: float | None = None,
    haut: float | None = None,
    hauteur: int = 320,
) -> go.Figure:
    """La part avec détection (point, marge d'incertitude) et, dessous, l'effort en barres grises :
    deux graphiques alignés, jamais deux échelles sur un seul. `serie` : `k, n, jours, part, bas,
    haut`, une ligne par position ; `reperes` : position → texte de l'axe ; `haut` : le haut de
    l'axe, commun à deux courbes de la même grandeur."""
    x = np.arange(len(serie))
    # Une ligne ne traverse pas un blanc.
    figure = make_subplots(rows=2, cols=1, shared_xaxes=True, row_heights=[0.72, 0.28],
                           vertical_spacing=0.13)  # fmt: skip
    bulles = _bulles(serie, noms, unite)
    creux = serie["bas"].isna() & serie["part"].notna()
    # La marge est un trait fin et gris, avec ou sans détection : plus appuyée que le point, elle
    # passait pour le résultat.
    dits = []
    if serie["bas"].notna().any():
        dits.append(f'<span style="color:{MARGE}"><b>│</b></span> marge d\'incertitude')
    if niveau is not None:
        dits.append("- - fausses alertes attendues, au plus")
    if dits:
        figure.add_annotation(
            xref="paper", yref="y domain", x=1, y=1, yshift=6, xanchor="right", yanchor="bottom",
            showarrow=False, text=textes.typo("     ".join(dits)),
            font={**POLICE, "size": 13, "color": style.TEXTE_SECOND},
        )  # fmt: skip
    figure.add_scatter(
        x=x, y=serie["part"], mode="lines+markers", connectgaps=False, hovertext=bulles,
        hoverinfo="text", line={"color": style.PRESENCE, "width": 2},
        error_y={"type": "data", "symmetric": False, "array": serie["haut"] - serie["part"],
                 "arrayminus": serie["part"] - serie["bas"], "color": MARGE, "thickness": 2,
                 "width": 0},
        marker={"size": 8, "color": [style.BLANC if c else style.PRESENCE for c in creux],
                "line": {"color": style.PRESENCE, "width": 1.5}}, cliponaxis=False, row=1, col=1,
    )  # fmt: skip
    if niveau is not None:  # après la courbe : Plotly n'ajoute rien à un cadre encore vide
        figure.add_hline(y=niveau, row=1, col=1, line={
            "color": style.TEXTE_SECOND, "width": 1.5, "dash": "6px,4px"})  # fmt: skip
    figure.add_bar(x=x, y=serie["n"], width=0.7, marker={"color": EFFORT}, hovertext=bulles,
                   hoverinfo="text", row=2, col=1)  # fmt: skip
    haut = haut or sommet(serie, niveau)
    paliers = np.arange(0, haut + 1e-9, _pas(haut))
    axe = {"color": style.TEXTE_SECOND, "tickfont": {**POLICE, "size": 13,
           "color": style.TEXTE_SECOND}, "zeroline": False, "fixedrange": True}  # fmt: skip
    figure.update_xaxes(**axe, showgrid=False, range=[-0.6, len(serie) - 0.4],
                        tickvals=list(reperes), ticktext=list(reperes.values()))  # fmt: skip
    figure.update_xaxes(showline=True, linecolor=style.FILET, row=1, col=1)
    figure.update_yaxes(**axe, gridcolor="#E9E9EC", range=[0, haut * 1.03],
                        tickvals=paliers, ticktext=[pourcent(p) for p in paliers],
                        row=1, col=1)  # fmt: skip
    plus = int(serie["n"].max())
    figure.update_yaxes(**axe, showgrid=False, range=[0, plus * 1.05], tickvals=[plus],
                        ticktext=[textes.nombre(plus)], row=2, col=1)  # fmt: skip
    figure.add_annotation(
        xref="paper", yref="y2 domain", x=0, y=1, yshift=4, xanchor="left", yanchor="bottom",
        showarrow=False, text=textes.typo(effort),
        font={**POLICE, "size": 13, "color": style.TEXTE_SECOND},
    )  # fmt: skip
    figure.update_layout(
        height=hauteur, margin={"l": 48, "r": 8, "t": 30, "b": 40}, plot_bgcolor=style.BLANC,
        paper_bgcolor=style.BLANC, showlegend=False, font=POLICE, hoverlabel=_infobulle(),
        hovermode="x", hoverdistance=40, dragmode=False, bargap=0,
    )  # fmt: skip
    return figure


def ordre_des_heures(heures: tuple[tuple[float, float], ...] | None) -> list[int]:
    """De midi à midi si les heures favorables de la cible passent minuit, de 0 h à 24 h sinon."""
    nuit = bool(heures) and (any(a > b for a, b in heures) or (
        any(b >= 24 for _, b in heures) and any(a <= 0 for a, _ in heures)))  # fmt: skip
    return [*range(12, 24), *range(12)] if nuit else list(range(24))


def selon_l_heure(
    serie: pd.DataFrame, heures: Any, niveau: float | None = None, haut: float | None = None,
    decoupes: bool = False,
) -> go.Figure:  # fmt: skip
    """`decoupes` : de longs fichiers comptent à chacune de leurs heures (`courbes.decoupes`)."""
    ordre = ordre_des_heures(heures)
    s = serie.set_index("heure").loc[ordre].reset_index()
    noms = [f"De {h} h à {(h + 1) % 24} h" for h in ordre]
    reperes = {i: f"{h} h" for i, h in enumerate(ordre) if h % 6 == 0}
    unite, effort = (
        (("heure d'enregistrement", "heures d'enregistrement"), "Heures d'enregistrement analysées")
        if decoupes else (("enregistrement", "enregistrements"), "Enregistrements analysés")
    )  # fmt: skip
    return courbe(s, noms, reperes, unite, effort, niveau, haut)


def selon_le_mois(serie: pd.DataFrame, niveau: float | None = None) -> go.Figure:
    mois = [pd.Timestamp(m) for m in serie["mois"]]
    noms = [textes.majuscule(f"{textes.MOIS[m.month - 1]} {m.year}") for m in mois]
    pas = math.ceil(len(mois) / 8)
    reperes = {
        i: MOIS_COURTS[m.month - 1] + (f"<br>{m.year}" if i == 0 or m.month == 1 else "")
        for i, m in enumerate(mois) if i % pas == 0
    }  # fmt: skip
    return courbe(serie, noms, reperes, ("jour", "jours"), "Jours analysés", niveau)


def selon_le_jour(serie: pd.DataFrame, haut: float | None = None) -> go.Figure:
    jours = [pd.Timestamp(j) for j in serie["jour"]]
    noms = [textes.majuscule(textes.jour(j)) for j in jours]
    pas = math.ceil(len(jours) / 7)
    reperes = {i: f"{j.day}/{j.month:02d}" for i, j in enumerate(jours) if i % pas == 0}
    return courbe(serie, noms, reperes, ("enregistrement", "enregistrements"),
                  "Enregistrements analysés", haut=haut)  # fmt: skip
