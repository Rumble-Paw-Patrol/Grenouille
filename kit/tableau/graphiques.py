"""Graphiques du tableau de bord (Altair, rendus par `st.altair_chart(theme=None)`).

Règles du skill dataviz : forme choisie par la tâche, couleur en dernier ; traits de 2 px,
marqueurs de 8 px au moins cerclés de 2 px du fond, barres de 16 px à bout arrondi de 4 px,
grille discrète ; une infobulle sur chaque marque ; jamais deux axes. Couleurs :
- emphase (`accent` contre `context`) : la tête ou l'encodeur de référence, les encodeurs du
  détecteur, les écarts significatifs après Holm ; tout le reste en gris ;
- catégorielle : trois teintes au plus (`series`), validées pour les daltonismes sur les deux
  fonds (`validate_palette.py --pairs all` : écart ΔE ≥ 12,6) ; en clair, contraste sous 3:1
  pour deux d'entre elles, d'où une table sous chaque graphique (règle « relief »).
Le texte reste à l'encre du thème, jamais à la couleur d'une série.
"""

from __future__ import annotations

from typing import Any

import altair as alt
import numpy as np
import pandas as pd

FONT = "Hanken Grotesk, Segoe UI, system-ui, sans-serif"
# Encres et fonds de l'habillage du poste (`annotation/habillage.py`, BRAISE_DARK et
# BRAISE_LIGHT) ; séries : palette de référence du skill dataviz, pas sombres et clairs.
PALETTES: dict[str, dict[str, Any]] = {
    "dark": {
        "surface": "#050B0A",
        "ink": "#E9F2EC",
        "muted": "#93A89D",
        "grid": "#1B2722",
        "axis": "#30433B",
        "accent": "#F5A53A",
        "context": "#93A89D",
        "series": ("#338ced", "#e76624", "#00a888"),
    },
    "light": {
        "surface": "#EDF3EF",
        "ink": "#11201A",
        "muted": "#55675E",
        "grid": "#DCE5E0",
        "axis": "#B4C2BA",
        "accent": "#B9530D",
        "context": "#7D8C84",
        "series": ("#257de0", "#f47230", "#00b894"),
    },
}
ROW_PX = 38  # hauteur d'une ligne de forêt
BAR_PX = 16
MIN_HEIGHT = 110
# Marge droite : la valeur écrite au bout du dernier intervalle ne doit pas être coupée.
PADDING = {"left": 4, "right": 64, "top": 6, "bottom": 4}
# Axe des valeurs : peu de graduations, deux ou trois décimales (pas une graduation par 0,01).
AXIS = {"tickCount": 6, "labelFlush": True}


def _height(rows: int) -> int:
    return max(ROW_PX * rows, MIN_HEIGHT)


def palette(theme: str | None) -> dict[str, Any]:
    """Palette du thème (« dark » par défaut, comme le poste)."""
    return PALETTES["light" if theme == "light" else "dark"]


def _configure(chart: alt.TopLevelMixin, theme: str | None) -> alt.TopLevelMixin:
    p = palette(theme)
    return (
        chart.configure(background="transparent", font=FONT, padding=PADDING)
        .configure_view(stroke=None)
        .configure_axis(
            labelColor=p["muted"],
            titleColor=p["muted"],
            gridColor=p["grid"],
            domainColor=p["axis"],
            tickColor=p["axis"],
            labelFontSize=13,
            titleFontSize=12,
            titleFontWeight="normal",
            labelLimit=320,
        )
        .configure_legend(labelColor=p["muted"], titleColor=p["muted"], orient="top")
    )


# Marge de part et d'autre d'une valeur unique (`_domain`), en AP, en part ou en écart.
FLAT_PAD = 0.05


def _domain(frame: pd.DataFrame, columns: list[str], within: bool = True) -> list[float] | None:
    """Domaine de l'axe quand toutes les valeurs dessinées sont égales, None sinon (Vega le
    choisit alors, comme avant). Sans lui, une AP de 1 à l'intervalle [1 ; 1] donnait un axe de
    longueur nulle : le graphique restait vide. `within` : une valeur de 0 à 1 garde un axe qui
    n'en sort pas (AP, part) ; faux pour un écart, qui peut être négatif."""
    values = frame[columns].to_numpy(dtype=float)
    values = values[np.isfinite(values)]
    if not len(values) or values.max() - values.min() > 1e-9:
        return None
    lo, hi = float(values.min()) - FLAT_PAD, float(values.max()) + FLAT_PAD
    if within and 0 <= values.min() and values.max() <= 1:
        lo, hi = max(lo, 0.0), min(hi, 1.0)
    return [lo, hi]


def forest(
    frame: pd.DataFrame,
    label: str,
    value: str,
    lo: str,
    hi: str,
    *,
    emphasis: str | None = None,
    title: str = "AP",
    domain: tuple[float, float] | None = None,
    tooltip: list[str] | None = None,
    fmt: tuple[str, str] = (".2f", ".3f"),
    theme: str | None = None,
) -> alt.TopLevelMixin:
    """Une ligne par élément : point (valeur) et trait (intervalle), triés par valeur
    décroissante, valeur écrite au bout du trait. `emphasis` : colonne booléenne, vraie pour
    les lignes à mettre en avant (couleur d'accent), les autres en gris. `fmt` : formats d3 de
    l'axe et de la valeur écrite (AP par défaut ; `(".1%", ".2%")` pour une part). Valeurs toutes
    égales (AP de 1 partout) : `_domain`. Sans intervalle, la valeur s'écrit à côté du point."""
    p = palette(theme)
    data = frame.copy()
    order = data.sort_values(value, ascending=False, kind="stable")[label].tolist()
    data["_mise"] = data[emphasis].astype(bool) if emphasis else True
    color = alt.condition(alt.datum._mise, alt.value(p["accent"]), alt.value(p["context"]))
    data["_bout"] = data[hi].fillna(data[value])
    domain = list(domain) if domain else _domain(data, [value, lo, hi])
    scale = alt.Scale(domain=domain, zero=False) if domain else alt.Scale(zero=False)
    y = alt.Y(f"{label}:N", sort=order, title=None)
    tips = tooltip or [label, value, lo, hi]
    base = alt.Chart(data).encode(y=y, tooltip=[_tip(data, c) for c in tips])
    rules = base.mark_rule(strokeWidth=2, strokeCap="round").encode(
        x=alt.X(f"{lo}:Q", scale=scale, title=title, axis=alt.Axis(format=fmt[0], **AXIS)),
        x2=f"{hi}:Q",
        color=color,
    )
    points = base.mark_circle(size=80, opacity=1, stroke=p["surface"], strokeWidth=2).encode(
        x=alt.X(f"{value}:Q", scale=scale), color=color
    )
    labels = base.mark_text(align="left", dx=6, color=p["ink"], fontSize=12).encode(
        x=alt.X("_bout:Q", scale=scale), text=alt.Text(f"{value}:Q", format=fmt[1])
    )
    chart = (rules + points + labels).properties(height=_height(len(data)))
    return _configure(chart, theme)


def difference(
    frame: pd.DataFrame,
    label: str,
    diff: str = "diff",
    lo: str = "lo",
    hi: str = "hi",
    *,
    significant: str = "significant_holm",
    title: str = "écart d'AP à la référence",
    tooltip: list[str] | None = None,
    theme: str | None = None,
) -> alt.TopLevelMixin:
    """Écarts appariés à la référence, avec leur intervalle et la ligne du zéro : en couleur
    d'accent ceux qui restent significatifs après Holm, les autres en gris (le tableau
    sous le graphique dit lesquels, en toutes lettres). Écarts tous nuls : `_domain`."""
    p = palette(theme)
    data = frame.copy()
    data["_mise"] = data[significant].astype(bool)
    data["_bout"] = data[hi].fillna(data[diff])
    flat = _domain(data.assign(_zero=0.0), [diff, lo, hi, "_zero"], within=False)
    scale = alt.Scale(domain=flat) if flat else alt.Undefined
    order = data.sort_values(diff, ascending=False, kind="stable")[label].tolist()
    color = alt.condition(alt.datum._mise, alt.value(p["accent"]), alt.value(p["context"]))
    y = alt.Y(f"{label}:N", sort=order, title=None)
    tips = tooltip or [label, diff, lo, hi, "p", "p_holm"]
    base = alt.Chart(data).encode(y=y, tooltip=[_tip(data, c) for c in tips if c in data])
    zero = (
        alt.Chart(pd.DataFrame({"x": [0.0]}))
        .mark_rule(color=p["axis"], strokeWidth=1, strokeDash=[4, 3])
        .encode(x=alt.X("x:Q", scale=scale))
    )
    rules = base.mark_rule(strokeWidth=2, strokeCap="round").encode(
        x=alt.X(f"{lo}:Q", scale=scale, title=title, axis=alt.Axis(format="+.2f", **AXIS)),
        x2=f"{hi}:Q",
        color=color,
    )
    points = base.mark_circle(size=80, opacity=1, stroke=p["surface"], strokeWidth=2).encode(
        x=alt.X(f"{diff}:Q", scale=scale), color=color
    )
    labels = base.mark_text(align="left", dx=6, color=p["ink"], fontSize=12).encode(
        x=alt.X("_bout:Q", scale=scale), text=alt.Text(f"{diff}:Q", format="+.3f")
    )
    chart = (zero + rules + points + labels).properties(height=_height(len(data)))
    return _configure(chart, theme)


def ranked_bars(
    frame: pd.DataFrame,
    label: str,
    value: str,
    *,
    emphasis: str | None = None,
    title: str = "",
    fmt: str = ".1f",
    tooltip: list[str] | None = None,
    theme: str | None = None,
) -> alt.TopLevelMixin:
    """Barres horizontales classées, une teinte (accent pour `emphasis`, gris sinon), valeur au
    bout de la barre."""
    p = palette(theme)
    data = frame.copy()
    data["_mise"] = data[emphasis].astype(bool) if emphasis else True
    order = data.sort_values(value, ascending=False, kind="stable")[label].tolist()
    color = alt.condition(alt.datum._mise, alt.value(p["accent"]), alt.value(p["context"]))
    tips = tooltip or [label, value]
    base = alt.Chart(data).encode(
        y=alt.Y(f"{label}:N", sort=order, title=None),
        tooltip=[_tip(data, c) for c in tips if c in data],
    )
    bars = base.mark_bar(size=BAR_PX, cornerRadiusEnd=4).encode(
        x=alt.X(f"{value}:Q", title=title, axis=alt.Axis(**AXIS)), color=color
    )
    labels = base.mark_text(align="left", dx=6, color=p["ink"], fontSize=12).encode(
        x=f"{value}:Q", text=alt.Text(f"{value}:Q", format=fmt)
    )
    chart = (bars + labels).properties(height=_height(len(data)))
    return _configure(chart, theme)


def share_by_hour(
    frame: pd.DataFrame,
    *,
    x: str = "heure",
    part: str = "part",
    lo: str = "part_lo",
    hi: str = "part_hi",
    title: str = "part des enregistrements",
    theme: str | None = None,
) -> alt.TopLevelMixin:
    """Une part par heure locale : ligne de 2 px, bande de l'intervalle (10 % d'opacité),
    marqueurs ; une seule série (le titre de la section la nomme)."""
    p = palette(theme)
    color = p["series"][0]
    tips = [_tip(frame, c) for c in (x, "enregistrements", "au_dessus", part, lo, hi)]
    base = alt.Chart(frame).encode(
        x=alt.X(
            f"{x}:Q",
            title="heure locale",
            scale=alt.Scale(domain=[0, 23], nice=False),
            axis=alt.Axis(tickCount=12, grid=False),
        ),  # fmt: skip
        tooltip=tips,
    )
    band = base.mark_area(opacity=0.1, color=color).encode(
        y=alt.Y(f"{lo}:Q", title=title, axis=alt.Axis(format="%")), y2=f"{hi}:Q"
    )
    line = base.mark_line(strokeWidth=2, color=color, strokeCap="round", strokeJoin="round").encode(
        y=f"{part}:Q"
    )
    points = base.mark_circle(size=64, opacity=1, color=color, stroke=p["surface"],
                              strokeWidth=2).encode(y=f"{part}:Q")  # fmt: skip
    return _configure((band + line + points).properties(height=240), theme)


def _tip(frame: pd.DataFrame, column: str) -> alt.Tooltip:
    """Infobulle d'une colonne : nombres à trois décimales, entiers tels quels."""
    if column in frame and pd.api.types.is_float_dtype(frame[column]):
        return alt.Tooltip(f"{column}:Q", format=".3f")
    if column in frame and pd.api.types.is_integer_dtype(frame[column]):
        return alt.Tooltip(f"{column}:Q")
    return alt.Tooltip(f"{column}:N")
