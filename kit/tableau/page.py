"""Page Streamlit du tableau de bord des encodeurs et des têtes d'un détecteur.

`render(cfg)` dessine la page dans l'application qui l'appelle : `app.py` (lancée seule par
`kit <détecteur> tableau` et le lanceur 5_visualiser) ou l'application Streamlit du projet, qui
l'inclut comme une de ses pages. `render` ne pose ni `st.set_page_config` ni `st.navigation`,
n'écrit rien dans la barre latérale (elle porte la navigation de l'application) et préfixe ses
clés de widgets par `tenc-` (la séance est partagée avec les autres pages) ; avec
`habiller=False`, elle laisse l'habillage du poste à l'application, qui le pose une fois.

Six onglets, calculés seulement quand on les ouvre (`st.tabs(on_change="rerun")`, `.open`) :
vue d'ensemble, encodeurs comparés (comparaison appariée par tirage avec remise, recalculée,
≈ 40 s sur Blanci la première fois), têtes par encodeur, coût et stocks, licences, logits.
Chaque calcul est gardé en mémoire tant que ses fichiers ne changent pas (`st.cache_data`, clé :
dates de modification). Tout est lu en lecture seule (`donnees.py`) : la page n'écrit
rien, nulle part.
"""

from __future__ import annotations

import html
from pathlib import Path
from typing import Any

import pandas as pd
import streamlit as st

from kit.core import detecteurs
from kit.core.heures import utc_offsets
from kit.inputs.frozen import reserved_message
from kit.inputs.labels import TARGET_CODES
from kit.tableau import donnees as d
from kit.tableau import graphiques as g

# Où faire ce qui manque : la page est dans l'application (page Visualiser) et seule (lanceur
# 5_visualiser), le texte vaut pour les deux.
HEADS_PLACE = "page Têtes de l'application, ou lanceur 2_encodage_tetes"
ENCODING_PLACE = "page Encodage de l'application, ou lanceur 2_encodage_tetes"
TABS = (
    "Vue d'ensemble",
    "Encodeurs comparés",
    "Têtes par encodeur",
    "Coût et stocks",
    "Licences",
    "Logits",
)
PAGE_TITLE = "Encodeurs et têtes"
# Aucune AP à dessiner (`pipeline.no_measure_text` dit lequel des deux manque).
NO_AP = (
    "Aucune AP n'a pu être calculée à ce niveau, il n'y a donc rien à dessiner. Il faut des "
    "écoutes avec la cible et d'autres sans elle ; un enregistrement ne compte comme « sans » que "
    "s'il a été écouté en entier. Écouter ce qui manque au poste d'annotation, puis relancer la "
    "comparaison des têtes."
)
# Enregistrements datés sous lesquels l'onglet Logits ne trace pas la lecture par heure, quand
# des enregistrements sans heure de début s'y mêlent (`donnees.logit_hours_shown`).
LOGIT_MIN_DATED = 20

# Tuiles, jauges et légendes de la page, aux variables de l'habillage du poste (`--surface`,
# `--line`, `--muted`, `--accent` : `annotation/habillage.py`).
CSS = """<style>
.gt-eyebrow { font: 500 .72rem/1.2 'JetBrains Mono', ui-monospace, monospace;
  letter-spacing: .08em; text-transform: uppercase; color: var(--muted); }
.gt-sources { font: .78rem/1.5 'JetBrains Mono', ui-monospace, monospace; color: var(--muted);
  margin: -.4rem 0 .8rem; overflow-wrap: anywhere; }
.gt-kpis { display: grid; grid-template-columns: repeat(auto-fit, minmax(170px, 1fr));
  gap: .6rem; margin: .4rem 0 1rem; }
.gt-kpi { background: var(--surface); border: 1px solid var(--line); border-radius: 12px;
  padding: .7rem .9rem; }
.gt-kpi .gt-label { font-size: .78rem; color: var(--muted); }
.gt-kpi .gt-value { font: 500 1.6rem/1.2 'Hanken Grotesk', system-ui, sans-serif;
  color: var(--ink); font-variant-numeric: tabular-nums; }
.gt-kpi .gt-note { font-size: .72rem; color: var(--muted); }
.gt-meters { display: grid; grid-template-columns: minmax(120px, auto) 1fr auto;
  gap: .45rem .8rem; align-items: center; margin: .3rem 0 1rem; }
.gt-meters .gt-name { font: .82rem 'JetBrains Mono', ui-monospace, monospace; color: var(--ink); }
.gt-track { height: 8px; border-radius: 4px; background: var(--line); overflow: hidden; }
.gt-fill { height: 8px; border-radius: 4px; background: var(--accent); }
.gt-meters .gt-figure { font-size: .82rem; color: var(--muted);
  font-variant-numeric: tabular-nums; white-space: nowrap; }
</style>"""


# --- Petits morceaux ---------------------------------------------------------------------------


def _theme() -> str | None:
    """Thème choisi par Streamlit (clair ou sombre), pour les couleurs des graphiques."""
    try:
        return st.context.theme.type
    except AttributeError:  # Streamlit trop ancien : le sombre du poste
        return None


def _chart(chart: Any) -> None:
    st.altair_chart(chart, theme=None, width="stretch")


def _kpis(tiles: list[tuple[str, str, str]]) -> None:
    """Rangée de tuiles (libellé, valeur, note)."""
    cells = "".join(
        f'<div class="gt-kpi"><div class="gt-label">{html.escape(label)}</div>'
        f'<div class="gt-value">{html.escape(value)}</div>'
        f'<div class="gt-note">{html.escape(note)}</div></div>'
        for label, value, note in tiles
    )
    st.markdown(f'<div class="gt-kpis">{cells}</div>', unsafe_allow_html=True)


def _meters(rows: list[tuple[str, float | None, str]]) -> None:
    """Liste de jauges : nom, part remplie (0 à 1, None = inconnue), chiffre à droite."""
    cells = []
    for name, share, figure in rows:
        width = 0.0 if share is None else max(0.0, min(1.0, share)) * 100
        cells.append(
            f'<div class="gt-name">{html.escape(name)}</div>'
            f'<div class="gt-track"><div class="gt-fill" style="width:{width:.1f}%"></div></div>'
            f'<div class="gt-figure">{html.escape(figure)}</div>'
        )
    st.markdown(f'<div class="gt-meters">{"".join(cells)}</div>', unsafe_allow_html=True)


def _num(value: Any, fmt: str = "{:.3f}") -> str:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return "—"
    return fmt.format(value).replace(".", ",")


def _int(value: Any) -> str:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return "—"
    return f"{int(value):,}".replace(",", " ")


def _verdicts(frame: pd.DataFrame) -> pd.DataFrame:
    """Colonnes booléennes de significativité écrites en toutes lettres (jamais la couleur ou la
    case seule)."""
    out = frame.copy()
    for column in ("significant", "significant_holm"):
        if column in out:
            out[column] = out[column].map(lambda v: "✓ oui" if bool(v) else "✗ non")
    return out


# Colonnes des rapports et de la base (noms des fichiers, en anglais ou sans accent), telles que
# l'écran les nomme ; les données gardent leur nom, l'infobulle de l'en-tête le rappelle.
COLUMN_TEXTS = {
    "encoder_id": "stock",
    "encoder": "encodeur",
    "head": "tête",
    "level": "niveau",
    "reference": "référence",
    "role": "rôle",
    "ap": "AP",
    "ap_lo": "AP, borne basse",
    "ap_hi": "AP, borne haute",
    "ap_raw": "AP avant recalibration",
    "ap_fold_mean": "AP moyenne par fold",
    "n_folds_ap": "folds comptés",
    "n_pos": "positifs",
    "n_neg": "négatifs",
    "n_neg_partial": "négatifs écoutés en partie, écartés",
    "n_recordings": "enregistrements",
    "n_units": "unités du tirage",
    "n_boot_valid": "tirages valides",
    "n_valid": "tirages valides",
    "recall_source": "seuil du rappel choisi sur",
    "diff": "écart",
    "lo": "écart, borne basse",
    "hi": "écart, borne haute",
    "p": "p",
    "p_holm": "p (Holm)",
    "significant": "significatif sans correction",
    "significant_holm": "significatif (Holm)",
    "windows_per_s": "fenêtres/s",
    "realtime_factor": "× temps réel",
    "min_per_audio_hour": "minutes par heure d'audio",
    "campaign_h": "heures pour la campagne",
    "window_s": "fenêtre (s)",
    "hop_s": "pas (s)",
    "dim": "dimension",
    "fenetres": "fenêtres",
    "enregistrements_cumul": "enregistrements passés",
    "fenetres_cumul": "fenêtres passées",
    "heures_calcul": "heures de calcul",
    "fenetres_disque": "fenêtres sur disque",
    "go": "Go",
    "encodables_annotes": "encodables annotés",
    "fenetres_corpus": "fenêtres attendues, corpus",
    "fenetres_annotes": "fenêtres attendues, annotés",
    "fenetres_attendues": "fenêtres attendues",
    "fenetres_par_s": "fenêtres/s",
    "temps_reel": "× temps réel",
    "au_dessus": "au-dessus du seuil",
    "part": "part",
    "part_lo": "part, borne basse",
    "part_hi": "part, borne haute",
    "min": "minimum",
    "max": "maximum",
}
# `recall@p0.1_lo` : (début du nom, texte) ; la fin du nom suit (`_AT_ENDS`).
_AT_TEXTS = {
    "recall": "rappel à la précision",
    "floor": "précision plancher appliquée pour",
    "threshold": "seuil pour la précision",
    "precision": "précision obtenue pour",
}
_AT_ENDS = {"_oracle": " (oracle)", "_lo": ", borne basse", "_hi": ", borne haute"}


def column_text(name: str) -> str:
    """Nom d'une colonne à l'écran ; une colonne inconnue garde le sien."""
    if name in COLUMN_TEXTS:
        return COLUMN_TEXTS[name]
    if name.startswith("part_sup_"):
        return f"part au-dessus de {name.removeprefix('part_sup_')}"
    kind, _, floor = name.partition("@p")
    if kind not in _AT_TEXTS or not floor:
        return name
    end = next((e for e in _AT_ENDS if floor.endswith(e)), "")
    return f"{_AT_TEXTS[kind]} {floor.removesuffix(end)}{_AT_ENDS.get(end, '')}"


def _columns(frame: pd.DataFrame, fmt: str = "%.3f", **formats: str) -> dict[str, Any]:
    """`column_config` d'un tableau : en-têtes de `column_text`, le nom dans les fichiers en
    infobulle, et `fmt` pour les décimaux (`formats` : colonne → autre format)."""
    out = {}
    for name in map(str, frame.columns):
        text = column_text(name)
        tip = f"Dans les fichiers : {name}" if text != name else None
        if pd.api.types.is_float_dtype(frame[name]):
            out[name] = st.column_config.NumberColumn(text, help=tip, format=formats.get(name, fmt))
        else:
            out[name] = st.column_config.Column(text, help=tip)
    return out


def _oof_stamp(reports: Path) -> float:
    folder = reports / "oof"
    return max((d.modified(p) for p in folder.glob("*.parquet")), default=0.0)


def _key(cfg: dict[str, Any]) -> str:
    """Clé de cache d'un détecteur : son dossier et ses chemins (base, rapports, stocks,
    logits). Deux détecteurs, ou le même avec une autre `--config`, n'ont jamais le même
    cache ; la config elle-même n'est pas hachée (`_cfg`)."""
    return f"{(cfg.get('detecteur') or {}).get('dossier', '')}|{d.places(cfg)!r}"


# --- Calculs gardés en mémoire -----------------------------------------------------------------


@st.cache_data(show_spinner=False, max_entries=16)
def _head_report(reports: str, stock: str, stamp: float) -> d.HeadReport:
    return d.head_report(Path(reports), stock)


@st.cache_data(show_spinner=False, max_entries=4)
def _comparison(
    key: str, stamp: tuple[float, float], target: str | None, _cfg: dict[str, Any]
) -> dict | None:
    con = d.open_database(_cfg)
    if con is None:
        return None
    try:
        return d.compare_encoders(con, _cfg, target)
    finally:
        con.close()


@st.cache_data(show_spinner=False, max_entries=4)
def _oof_sources(key: str, stamp: float, _cfg: dict[str, Any]) -> pd.DataFrame:
    return d.oof_sources(_cfg)


@st.cache_data(show_spinner=False, max_entries=4)
def _stocks(key: str, stamp: float, disk: bool, _cfg: dict[str, Any]) -> pd.DataFrame:
    con = d.open_database(_cfg)
    try:
        durations = annotated = None
        if con is not None and disk:
            durations = d.encodable_durations(con, _cfg)
            if d.encode_mode(_cfg) == "annotated":  # F70 : la jauge choisit, stock par stock
                annotated = d.encodable_durations(con, _cfg, annotated=True)
        return d.stocks(con, _cfg, disk=disk, durations=durations, annotated=annotated)
    finally:
        if con is not None:
            con.close()


@st.cache_data(show_spinner=False, max_entries=8)
def _stock_count(key: str, stock: str, stamp: float, _cfg: dict[str, Any]) -> int:
    return d.stock_recording_count(_cfg, stock)


@st.cache_data(show_spinner=False, max_entries=4)
def _logits(stock: str, classes: tuple[str, ...], stamp: float) -> pd.DataFrame:
    return d.read_logits(Path(stock), list(classes))


@st.cache_data(show_spinner=False, max_entries=4)
def _context(key: str, stamp: float, _cfg: dict[str, Any]) -> pd.DataFrame:
    con = d.open_database(_cfg)
    try:
        return d.recording_context(con)
    finally:
        if con is not None:
            con.close()


@st.cache_data(show_spinner=False, max_entries=4)
def _classifiers(key: str, stamp: float, _cfg: dict[str, Any]) -> pd.DataFrame:
    con = d.open_database(_cfg)
    try:
        return d.classifier_logits(con)
    finally:
        if con is not None:
            con.close()


# --- Page --------------------------------------------------------------------------------------


def render(cfg: dict[str, Any], habiller: bool = True) -> None:
    """Dessine le tableau de bord du détecteur `cfg` dans la page Streamlit en cours. `habiller`
    : pose aussi l'habillage du poste (`annotation.style.css`, thème braise) ; False quand
    l'application hôte l'a déjà posé. La feuille propre à la page (tuiles, jauges, classes
    `gt-…`) est toujours posée."""
    from kit.annotation.style import css

    sheet = (css(None, "braise") if habiller else "") + CSS
    st.markdown(sheet, unsafe_allow_html=True)
    theme = _theme()
    where = d.places(cfg)
    name = (cfg.get("detecteur") or {}).get("nom", "détecteur")
    typed = detecteurs.cli_name((cfg.get("detecteur") or {}).get("dossier", name))
    st.markdown(
        f'<div class="gt-eyebrow">kit {html.escape(typed)} tableau · 5_visualiser</div>',
        unsafe_allow_html=True,
    )
    st.title(f"{PAGE_TITLE} · {name}")
    st.markdown(
        f'<div class="gt-sources">rapports : {html.escape(str(where.reports))}<br>'
        f"base : {html.escape(str(where.db))} (lecture seule)<br>"
        f"stocks : {html.escape(str(where.embeddings))}</div>",
        unsafe_allow_html=True,
    )
    tabs = st.tabs(list(TABS), on_change="rerun", key="tenc-tableau_onglet")
    sections = (_overview, _encoders, _heads, _cost, _licences, _logit_tab)
    for tab, section in zip(tabs, sections, strict=True):
        if tab.open:
            with tab:
                section(cfg, where, theme)


# --- Onglets -----------------------------------------------------------------------------------


def _overview(cfg: dict[str, Any], where: d.Places, theme: str | None) -> None:
    reports = str(where.reports)
    stocks_db = _stocks(_key(cfg), d.modified(where.db), False, cfg)
    used = d.used_encoders(cfg, list(stocks_db["encodeur"].dropna()))
    report_stocks = d.head_report_stocks(where.reports)
    sources = _oof_sources(_key(cfg), _oof_stamp(where.reports), cfg)
    licences = d.licence_table(cfg, stock_names=list(stocks_db["encodeur"].dropna()))
    free = licences[licences["detecteur"] & (licences["usage_commercial"] == "oui")]
    _kpis(
        [
            ("encodeurs du détecteur", str(len(used)), "pipeline.encoders et stocks en base"),
            ("rapports de têtes", str(len(report_stocks)), "tetes_<stock>.csv"),
            ("sources hors fold", str(len(sources)), "scores des têtes, mêmes folds"),
            ("libres d'usage commercial", f"{len(free)} / {len(used)}", "licences.yaml"),
        ]
    )
    if not report_stocks:
        st.info(
            f"Aucun rapport de têtes sous {where.reports} : comparer d'abord les têtes "
            f"({HEADS_PLACE})."
        )
        return
    level = st.radio(
        "Niveau", list(d.LEVELS), format_func=d.LEVELS.get, horizontal=True, key="tenc-vue_niveau"
    )
    reference = (cfg.get("head") or {}).get("reference", "logistic")
    rows = []
    for stock in report_stocks:
        report = _head_report(reports, stock, d.modified(where.reports / f"tetes_{stock}.csv"))
        part = report.table[report.table["level"] == level]
        if part.empty:
            continue
        best = part.iloc[0]
        ref = part[part["head"] == reference]
        for row, role in ((best, "meilleure, après coup"), *((r, "référence") for _, r in
                                                             ref.iterrows())):  # fmt: skip
            label = f"{d.report_label(stock)} · {row['head']}"
            if any(r["ligne"] == label for r in rows):
                rows[-1]["role"] = "meilleure et référence"
                rows[-1]["reference"] = True
                continue
            rows.append(
                {
                    "ligne": label,
                    "role": role,
                    "reference": role != "meilleure, après coup",
                    "ap": float(row["ap"]),
                    "ap_lo": float(row["ap_lo"]),
                    "ap_hi": float(row["ap_hi"]),
                    "n_pos": int(row["n_pos"]),
                    "n_neg": int(row["n_neg"]),
                }
            )
    frame = pd.DataFrame(rows)
    st.subheader("AP de chaque encodeur, meilleure tête et tête de référence")
    st.caption(
        "IC 95 % par tirage avec remise des micros, lu dans les rapports de têtes. En couleur : "
        "la tête de "
        f"référence (`head.reference` = {reference}), fixée d'avance ; en gris : la meilleure, "
        "choisie après coup (biais du gagnant). Chaque encodeur sur ses propres "
        "enregistrements : pour un écart apparié, onglet « Encodeurs comparés »."
    )
    if frame["ap"].isna().all():
        st.warning(NO_AP)
    else:
        _chart(
            g.forest(
                frame,
                "ligne",
                "ap",
                "ap_lo",
                "ap_hi",
                emphasis="reference",
                tooltip=["ligne", "role", "ap", "ap_lo", "ap_hi", "n_pos", "n_neg"],
                theme=theme,
            )  # fmt: skip
        )
    st.dataframe(
        frame.drop(columns="reference"),
        hide_index=True,
        column_config={
            "ligne": "stock · tête",
            "role": "rôle",
            "ap": st.column_config.NumberColumn("AP", format="%.3f"),
            "ap_lo": st.column_config.NumberColumn("IC bas", format="%.3f"),
            "ap_hi": st.column_config.NumberColumn("IC haut", format="%.3f"),
            "n_pos": "positifs",
            "n_neg": "négatifs",
        },
    )


def _encoders(cfg: dict[str, Any], where: d.Places, theme: str | None) -> None:
    stamp = (_oof_stamp(where.reports), d.modified(where.db))
    target = None
    if len(TARGET_CODES) > 1:  # S39 : une cible à la fois, jamais leur mélange
        target = st.selectbox("Cible du détecteur", TARGET_CODES, key="tenc-encodeurs_cible")
    with st.spinner("Comparaison sur les mêmes tirages avec remise (≈ 40 s la première fois)…"):
        try:
            out = _comparison(_key(cfg), stamp, target, cfg)
        except ValueError as error:  # aucun enregistrement commun, référence inconnue
            st.warning(f"Comparaison impossible : {error}")
            return
    if out is None:
        st.info(
            "Il faut au moins deux stocks avec des scores hors fold de la tête de référence "
            f"(`{(cfg.get('head') or {}).get('reference', 'logistic')}`)"
            f"{f' pour la cible {target}' if target else ''} sous "
            f"{where.reports / 'oof'} : comparer les têtes sur chaque encodeur "
            f"({HEADS_PLACE})."
        )
        return
    table, comparisons = out["table"], out["comparisons"]
    names = out["names"]
    reference = out["reference"]
    _kpis(
        [
            ("enregistrements communs", _int(out["n_common_recordings"]), "jugés par tous"),
            ("positifs", _int(table["n_pos"].iloc[0]), "enregistrements"),
            ("référence", names.get(reference, reference),
             "choisie après coup" if out["reference_post_hoc"] else "fixée par la config"),
            ("tirages avec remise", _int(out["n_boot"]),
             f"au moins {_int(out['n_boot_holm'])} pour {out['n_comparisons']} comparaison(s)"),
        ]
    )  # fmt: skip
    if out["reserved"]:
        st.warning(f"Encodeurs non comparés, sources {reserved_message(out['reserved'])}")
    if out["reference_post_hoc"]:
        st.warning(
            "Aucune référence fixée d'avance (`benchmark.reference`, `pipeline.encoders`) : la "
            "meilleure AP sert de référence ; elle doit une part de sa place à la chance."
        )
    if out["n_boot"] < out["n_boot_holm"]:
        st.warning(
            f"{out['n_boot']} tirages avec remise, trop peu pour {out['n_comparisons']} "
            "comparaisons : aucun écart ne peut être dit significatif. La plus petite p "
            f"atteignable, {_num(out['p_floor'])}, reste au-dessus du seuil de la correction de "
            "Holm, plus sévère quand on compare plusieurs fois. Monter `benchmark.n_boot` à "
            f"{_int(out['n_boot_holm'])} au moins, dans detecteur.yaml."
        )
    stale = table[~table["up_to_date"].astype(bool)]
    if len(stale):
        st.warning(
            f"{len(stale)} source(s) calculée(s) sur d'autres labels qu'aujourd'hui (empreinte "
            f"changée depuis) : comparaison des têtes à relancer ({HEADS_PLACE}). Sources : "
            + ", ".join(stale["source"])
        )
    shown = table.assign(
        encodeur=table["source"].map(lambda s: names.get(s, s)),
        reference=table["source"] == reference,
    )
    st.subheader(f"AP par enregistrement, tête « {out['head']} »")
    st.caption(
        "Mêmes enregistrements pour tous (score = maximum des fenêtres) ; IC 95 % par tirage avec "
        "remise des micros. En couleur : l'encodeur de référence."
    )
    _chart(
        g.forest(
            shown,
            "encodeur",
            "ap",
            "ap_lo",
            "ap_hi",
            emphasis="reference",
            tooltip=["encodeur", "source", "ap", "ap_lo", "ap_hi", "n_recordings", "n_pos"],
            theme=theme,
        )  # fmt: skip
    )
    if not comparisons.empty:
        diffs = comparisons.assign(encodeur=comparisons["source"].map(lambda s: names.get(s, s)))
        st.subheader(f"Écart apparié à {names.get(reference, reference)}")
        st.caption(
            "AP(encodeur) − AP(référence) sur les mêmes tirages avec remise ; IC 95 % ; correction "
            "de Holm (seuil plus sévère quand on compare plusieurs fois) sur toutes les "
            "comparaisons affichées. En couleur : significatif après correction."
        )
        _chart(g.difference(diffs, "encodeur", theme=theme))
        st.dataframe(
            _verdicts(diffs)[
                [
                    "encodeur",
                    "n_recordings",
                    "diff",
                    "lo",
                    "hi",
                    "p",
                    "p_holm",
                    "significant_holm",
                    "n_valid",
                ]
            ],  # fmt: skip
            hide_index=True,
            column_config=_columns(diffs, "%+.3f", p="%.4f", p_holm="%.4f"),
        )
    precisions = cfg["benchmark"]["precisions"]
    recall = [c for p in precisions for c in (f"recall@p{p}", f"recall@p{p}_lo", f"recall@p{p}_hi")]
    st.subheader("Rappel aux précisions plancher")
    st.caption(
        "Seuil choisi sur les autres folds (l'oracle à part), IC de Wilson ; "
        f"précisions de `benchmark.precisions` : {', '.join(str(p) for p in precisions)}."
    )
    columns = ["encodeur", "n_recordings", "n_pos", "ap", "ap_lo", "ap_hi", "ap_fold_mean", *recall]
    st.dataframe(
        shown[[c for c in columns if c in shown]],
        hide_index=True,
        column_config=_columns(shown),
    )
    if isinstance(out["by_site"], pd.DataFrame) and not out["by_site"].empty:
        st.caption(f"Rappel par site, à la précision {min(precisions)} :")
        by_site = out["by_site"].rename(index=lambda s: names.get(s, s))
        st.dataframe(by_site.style.format("{:.2f}"))


def _heads(cfg: dict[str, Any], where: d.Places, theme: str | None) -> None:
    reports = str(where.reports)
    report_stocks = d.head_report_stocks(where.reports)
    if not report_stocks:
        st.info(f"Aucun rapport `tetes_<stock>.csv` sous {where.reports}.")
        return
    left, right = st.columns([2, 1])
    stock = left.selectbox(
        "Stock", report_stocks, format_func=d.report_label, key="tenc-tetes_stock"
    )
    level = right.radio(
        "Niveau", list(d.LEVELS), format_func=d.LEVELS.get, horizontal=True, key="tenc-tetes_niveau"
    )
    report = _head_report(reports, stock, d.modified(where.reports / f"tetes_{stock}.csv"))
    part = report.table[report.table["level"] == level].copy()
    reference = (cfg.get("head") or {}).get("reference", "logistic")
    if part.empty:
        st.info(f"Pas de niveau {d.LEVELS[level]} dans ce rapport.")
        return
    first = part.iloc[0]
    _kpis(
        [
            ("têtes comparées", str(part["head"].nunique()), f"niveau {d.LEVELS[level]}"),
            ("positifs", _int(first["n_pos"]), f"{d.LEVELS[level]}s"),
            ("négatifs", _int(first["n_neg"]), "annotés"),
            ("rapport écrit le", f"{report.written:%d/%m/%Y}", f"{report.written:%H:%M}"),
        ]
    )
    part["reference"] = part["head"] == reference
    st.subheader("AP de chaque tête")
    st.caption(
        "IC 95 % par tirage avec remise des micros. En couleur : la tête de référence "
        f"({reference}). Classées par AP : la première est choisie après coup."
    )
    tips = ["head", "ap", "ap_lo", "ap_hi", "ap_fold_mean", "n_pos", "n_neg"]
    if part["ap"].isna().all():
        st.warning(NO_AP)
    else:
        _chart(g.forest(part, "head", "ap", "ap_lo", "ap_hi", emphasis="reference",
                        tooltip=[t for t in tips if t in part], theme=theme))  # fmt: skip
    if report.selection:
        st.info(f"Sélection honnête : {report.selection}")
    if not report.comparisons.empty:
        st.subheader(f"Écart à {reference} (enregistrements)")
        st.caption("Écarts appariés du rapport, IC 95 %, correction de Holm sur toutes les têtes "
                   "du rapport.")  # fmt: skip
        if report.comparisons["diff"].notna().any():
            _chart(g.difference(report.comparisons, "head", theme=theme))
        else:
            st.caption("Aucun écart n'a pu être calculé : les AP manquent.")
        st.dataframe(
            _verdicts(report.comparisons),
            hide_index=True,
            column_config=_columns(report.comparisons, "%.4f"),
        )
    st.subheader("Tableau du rapport")
    st.dataframe(
        part.drop(columns="reference"),
        hide_index=True,
        column_config=_columns(part.drop(columns="reference")),
    )


def _cost(cfg: dict[str, Any], where: d.Places, theme: str | None) -> None:
    table, machine = d.throughput(where.reports)
    stocks_db = _stocks(_key(cfg), d.modified(where.db), False, cfg)
    used = d.used_encoders(cfg, list(stocks_db["encodeur"].dropna()))
    st.subheader("Débit mesuré")
    if table.empty:
        st.info(f"Pas de mesure de débit ({where.reports / d.THROUGHPUT_FILE}) : "
                "elle se fait hors de l'application, au terminal "
                "(`kit <détecteur> throughput`).")  # fmt: skip
    else:
        st.caption(
            (machine or "Machine non dite.")
            + " En couleur : les encodeurs du détecteur. Une mesure par encodeur, sans "
            "répétition : pas d'intervalle."
        )
        shown = table.assign(detecteur=table["encoder"].isin(used))
        _chart(
            g.ranked_bars(
                shown,
                "encoder",
                "windows_per_s",
                emphasis="detecteur",
                title="fenêtres par seconde (CPU seul)",
                tooltip=[
                    "encoder",
                    "windows_per_s",
                    "realtime_factor",
                    "min_per_audio_hour",
                    "campaign_h",
                ],
                theme=theme,
            )  # fmt: skip
        )
        st.dataframe(
            table,
            hide_index=True,
            column_config=_columns(table, "%.1f"),
        )
    st.subheader("Stocks encodés")
    if stocks_db.empty:
        st.info("Aucun stock d'encodeur en base (table `models`) : encoder d'abord "
                f"({ENCODING_PLACE}).")  # fmt: skip
        return
    with st.spinner("Lecture des partitions des stocks (métadonnées seulement)…"):
        full = _stocks(_key(cfg), d.modified(where.db), True, cfg)
    encodables = full["encodables"].iloc[0]
    # F70, repris le 21/12 : en `pipeline.encode: annotated`, chaque stock se rapporte aux
    # annotés (clic 2) ou au corpus (clic 3, scripts), le plus proche (`d.gauge_reference`).
    annotated = d.encode_mode(cfg) == "annotated"
    heard = full["encodables_annotes"].iloc[0]
    which = f"encodables (dont {_int(heard)} annotés)" if annotated else "encodables"
    st.caption(
        f"Jauge : fenêtres sur disque (métadonnées des partitions, sous {where.embeddings}) sur "
        f"les fenêtres attendues, à la grille du stock, pour les {_int(encodables)} "
        f"enregistrements {which} (inventaire moins les drapeaux qui écartent, comme "
        "`kit … embed`"
        + (
            ") ; `pipeline.encode: annotated` : l'étape Encodage n'encode que les annotés, l'étape "
            "Scores tout le corpus pour les encodeurs qui scorent. Chaque stock se rapporte aux "
            "annotés ou au corpus, celui dont il est le plus proche en rapport (au corpus dès que "
            "ses fenêtres dépassent la moyenne géométrique des deux attendus), et le chiffre dit "
            "lequel"
            if annotated
            else " ; `pipeline.encode: all` : tout le corpus)"
        )
        + ". Un stock peut garder des fenêtres d'enregistrements écartés depuis : la part peut "
        "dépasser 100 % (jauge arrêtée à 100 %). Le cumul des passages (table `models`) ne "
        "compte que les encodages faits par `kit … embed`, pas ceux des scripts."
    )
    meters = []
    for row in full.itertuples():
        expected = row.fenetres_attendues
        known = not (pd.isna(expected) or not expected or pd.isna(row.fenetres_disque))
        share = float(row.fenetres_disque) / float(expected) if known else None
        figure = f"{_int(row.fenetres_disque)} / {_int(expected)} fenêtres"
        if annotated and isinstance(row.reference, str):
            figure += " du corpus" if row.reference == "corpus" else " des annotés"
        if share is not None:
            figure += f" · {share:.0%}".replace(".", ",")
        meters.append((row.stock, share, figure))
    _meters(meters)
    st.dataframe(
        full,
        hide_index=True,
        column_config=_columns(full, "%.1f", go="%.2f", window_s="%g", hop_s="%g"),
    )
    with st.expander("Compter les enregistrements distincts d'un stock (lent)"):
        stock = st.selectbox("Stock", list(full["stock"]), key="tenc-stocks_compte")
        if st.button("Compter", key="tenc-stocks_compter"):
            with st.spinner("Lecture de la colonne recording_id de toutes les partitions…"):
                n = _stock_count(_key(cfg), stock, d.modified(where.embeddings / stock), cfg)
            st.write(f"{stock} : {_int(n)} enregistrements distincts sur {_int(encodables)} "
                     f"{which}.")  # fmt: skip


def _licences(cfg: dict[str, Any], where: d.Places, theme: str | None) -> None:
    stocks_db = _stocks(_key(cfg), d.modified(where.db), False, cfg)
    table = d.licence_table(cfg, stock_names=list(stocks_db["encodeur"].dropna()))
    st.caption(
        "Règle du projet : libre = poids publics et licence qui permet "
        "l'usage par l'ONF (EPIC) ; clause non commerciale ou licence absente = non libre. "
        "Registre : kit/tableau/licences.yaml (source et date de chaque relevé) ; rien n'y est "
        "vérifié à nouveau."
    )
    only = st.toggle("Seulement les encodeurs du détecteur", value=True, key="tenc-licences_seuls")
    shown = table[table["detecteur"]] if only else table
    counts = shown["usage"].value_counts()
    _kpis([(label, str(int(counts.get(label, 0))), "encodeurs")
           for label in d.COMMERCIAL_USES.values()])  # fmt: skip
    st.dataframe(
        shown[["encodeur", "detecteur", "licence", "usage", "conditions", "source", "releve"]],
        hide_index=True,
        column_config={
            "detecteur": st.column_config.CheckboxColumn("du détecteur"),
            "usage": "usage commercial",
            "releve": "relevé le",
        },
    )


def _logit_tab(cfg: dict[str, Any], where: d.Places, theme: str | None) -> None:
    stocks = d.logit_stocks(cfg)
    if stocks:
        _logit_stock(cfg, where, stocks, theme)
    else:
        st.info(
            "Pas de stock de logits pour ce détecteur (`<data>/logits/<stock>/`, "
            "scripts/encodage/logits_perch_v2.py)."
        )
    st.subheader("Classifieurs d'origine gardés à l'encodage")
    st.caption(
        "Table `scores`, `<stock>:logit:<classe>` (`encoders.models.<nom>.logit_classes`). "
        "La table n'a pas d'index sur `model_id` : la lecture la parcourt en entier, une fois "
        "par version de la base."
    )
    if not st.toggle("Lire les classifieurs d'origine", value=False, key="tenc-lg_classifieurs"):
        return
    with st.spinner("Parcours de la table scores…"):
        classifiers = _classifiers(_key(cfg), d.modified(where.db), cfg)
    if classifiers.empty:
        st.info("Aucun classifieur d'origine gardé à l'encodage dans la base.")
    else:
        st.dataframe(classifiers, hide_index=True, column_config=_columns(classifiers))


def _logit_stock(
    cfg: dict[str, Any], where: d.Places, stocks: list[Path], theme: str | None
) -> None:
    left, right = st.columns([1, 2])
    stock = left.selectbox(
        "Stock de logits", stocks, format_func=lambda p: p.name, key="tenc-lg_stock"
    )
    classes = d.logit_classes(stock)
    chosen = right.multiselect(
        "Classes", classes, default=d.default_logit_classes(stock, classes), max_selections=3,
        placeholder="choisir une classe",
        key="tenc-lg_classes",  # F71 : la classe de la cible (cibles.yaml), sinon la première
        help="Trois au plus : chaque classe lue ajoute de l'ordre d'une minute sur un disque "
        "externe (colonnes seules).",
    )  # fmt: skip
    lots = d.logit_lots(stock)
    st.caption(
        f"{len(lots)} lots sous {stock}. Un logit n'est pas une probabilité : un quantile dit où "
        "une fenêtre se range dans le stock, pas si la classe y est."
    )
    if not chosen:
        return
    stamp = max((d.modified(p) for p in lots), default=0.0)
    with st.spinner("Lecture des logits (colonnes demandées seulement)…"):
        frame = _logits(str(stock), tuple(chosen), stamp)
    summary = d.logit_summary(frame, chosen)
    first = summary.iloc[0]
    _kpis(
        [
            ("fenêtres", _int(first["fenetres"]), "dans le stock de logits"),
            ("enregistrements", _int(first["enregistrements"]), "distincts dans le stock"),
            ("classes lues", f"{len(chosen)} / {len(classes)}", stock.name),
        ]
    )
    st.subheader("Distribution des logits")
    st.dataframe(
        summary,
        hide_index=True,
        column_config=_columns(summary),
    )
    target = st.selectbox("Classe détaillée", chosen, key="tenc-lg_detail")
    quantile = st.select_slider(
        "Quantile du seuil", options=[0.99, 0.999, 0.9999], value=0.999, key="tenc-lg_quantile",
        format_func=lambda q: f"q{q * 100:g}",
    )  # fmt: skip
    context = _context(_key(cfg), d.modified(where.db), cfg)
    context = context.assign(utc_offset_h=utc_offsets(cfg, context["dataset"]))
    offset = float((cfg.get("recorder") or {}).get("filename_utc_offset_h") or 0.0)
    coverage = d.logit_hours_coverage(frame, context)
    if not coverage["en_base"]:
        st.info("Enregistrements des logits introuvables dans la base : ni heure, ni site.")
        return
    hours = d.logit_share_by(frame, target, context, "heure", quantile, offset)
    sites = d.logit_share_by(frame, target, context, "site", quantile, offset)
    threshold = _num(sites["seuil"].iloc[0]) if not sites.empty else "—"
    st.subheader(
        f"{target} : enregistrements au-dessus de q{quantile * 100:g} (logit ≥ {threshold})"
    )
    zone = d.logit_zone(frame, context, offset)
    st.caption(
        f"{coverage['dates']} enregistrements sur {coverage['en_base']} ont une heure de début"
        + (f" ({coverage['enregistrements'] - coverage['en_base']} absents de la base)"
           if coverage["enregistrements"] > coverage["en_base"] else "")
        + "."
    )  # fmt: skip
    if not d.logit_hours_shown(coverage, LOGIT_MIN_DATED) or hours.empty:
        undated = coverage["en_base"] - coverage["dates"]
        st.info(
            f"Lecture par heure non tracée : {coverage['dates']} enregistrements datés"
            + (f", moins de {LOGIT_MIN_DATED}, et {undated} sans heure de début (clips)"
               if undated else "")
            + ". Lecture par site ci-dessous."
        )  # fmt: skip
        hours = hours.iloc[:0]  # ni courbe ni lignes horaires tirées de quelques datés
    else:
        st.caption(
            "Part des enregistrements dont au moins une fenêtre dépasse le seuil, par heure "
            f"locale ({zone}) ; bande : IC de Wilson à 95 %. L'enregistrement est l'unité, pas "
            "la fenêtre (les fenêtres d'un enregistrement ne sont pas indépendantes)."
        )
        _chart(g.share_by_hour(hours, theme=theme))
    if sites.empty:
        return
    st.caption("Par site, même seuil :")
    _chart(
        g.forest(
            sites,
            "site",
            "part",
            "part_lo",
            "part_hi",
            domain=None,
            title="part des enregistrements",
            tooltip=["site", "enregistrements", "au_dessus", "part", "part_lo", "part_hi"],
            fmt=(".1%", ".2%"),
            theme=theme,
        )  # fmt: skip
    )
    both = pd.concat([f for f in (hours, sites) if not f.empty], ignore_index=True)
    st.dataframe(both, hide_index=True, column_config=_columns(both, "%.4f"))
