"""Courbes d'activité (§1, §6 niveau 3, jalon M4) : reproduire les patrons publiés.

Validation sans étiquettes : le détecteur, appliqué à un jeu d'enregistrements, doit retrouver
les patrons publiés de sa cible, s'il y en a (`activity.reference` du détecteur, facultative et
partielle : heures de pic, mois forts et mois creux). A. blanci (jeu 2023) : Courtois et al.
2025 — pics 7–9 h et 15–17 h, activité forte de janvier à avril, quasi nulle de juillet à
octobre, Kaw_B faible. Un désaccord signale un problème de généralisation (autre année, autres
capteurs) ou un artefact (§11, risque 6). Sans référence, les courbes sont tracées et rien
n'est jugé.

Indices, par site ou par micro, à partir des décisions par enregistrement (`kit … score`) :
- indice horaire : part des enregistrements détectés à chaque heure locale ; l'effort
  (nombre d'enregistrements de l'heure) est le dénominateur, un créneau peu enregistré ne
  pèse donc pas moins ;
- probabilité journalière, par mois : part des jours avec au moins un enregistrement
  détecté, parmi les jours enregistrés ;
- intervalles de Wilson à 95 % sur chaque proportion.

Un enregistrement « suspect » (détection isolée, §1) ne compte pas comme détecté, sauf
demande contraire : l'indice se lit alors comme une borne haute.

Unité : l'enregistrement, daté à son début. Un enregistrement plus long que `activity.split_s`
(1 h ; hydrophone, AudioMoth en continu) est découpé en tranches de cette durée, chacune datée
à son propre début et détectée si une de ses fenêtres dépasse le seuil (`hourly_detections`,
S88 de l'audit de portabilité) : sans quoi un fichier de 24 h commencé à minuit mettait tout à
0 h. Blanci (2 min) : inchangé.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from kit.core.heures import in_hours, local_datetimes, row_offsets
from kit.evaluation.evaluate import wilson_interval

DETECTED = ("positive", "verified_positive")
DEFAULT_HEAD = "logistic"  # comme `service.DEFAULT_HEAD` : la tête aux noms d'avant le registre
# Décisions datées en dessous desquelles les courbes ne sont pas tracées (`activity.min_dated`).
MIN_DATED = 20


class ActivityUnavailable(ValueError):
    """Trop peu de décisions datées pour des courbes d'activité (clips sans heure de début) :
    rien n'est écrit, et le message dit combien de décisions n'ont pas d'heure."""


def activity_stem(
    encoder_id: str,
    head_version: str,
    target: str | None = None,
    dataset: str | None = None,
    method: str = DEFAULT_HEAD,
    several_targets: bool = False,
    fusion: bool = False,
) -> str:
    """Nom des sorties d'activité : `activite_<enc>_<v>[_<cible>][_<jeu>]` pour la logistique
    (noms d'avant le registre des têtes, inchangés), `activite_<enc>_<méthode>_<v>…` pour une
    autre tête, comme `points_<enc>_<méthode>_<v>` : deux têtes d'une version ne s'écrasent
    pas ; `activite_<enc>_fusion_<v>…` pour les décisions de la fusion (S109 de l'audit de
    portabilité). La cible n'entre dans le nom que si le détecteur en a plusieurs."""
    which = f"_{target}" if several_targets else ""
    head = "_fusion" if fusion else "" if method == DEFAULT_HEAD else f"_{method}"
    return f"activite_{encoder_id}{head}_{head_version}{which}" + (f"_{dataset}" if dataset else "")


def detections_table(
    con: sqlite3.Connection,
    encoder_id: str,
    head_version: str,
    threshold_id: str,
    utc_offset_h: float,
    dataset: str | None = None,
    include_suspect: bool = False,
    dataset_offsets: dict[str, float] | None = None,
    keep_undated: bool = False,
) -> pd.DataFrame:
    """Une ligne par enregistrement décidé : site, micro, heure et jour locaux, détecté.

    Heure locale : décalage du site du jeu de l'enregistrement (`dataset_offsets`,
    `recorder.dataset_utc_offset_h`), sinon `utc_offset_h`. Un enregistrement sans heure de
    début (`start_utc` vide) n'a ni heure ni jour : écarté, sauf `keep_undated` (heure, jour et
    mois vides), pour être compté (`activity_curves`)."""
    df = pd.read_sql_query(
        """SELECT d.recording_id, d.status, r.dataset, r.site, r.mic_id, r.start_utc
           FROM decisions d JOIN recordings r USING (recording_id)
           WHERE d.encoder_id = ? AND d.head_version = ? AND d.threshold_id = ?
             AND (? IS NULL OR r.dataset = ?)""",
        con,
        params=(encoder_id, head_version, threshold_id, dataset, dataset),
    )
    if df.empty:
        raise ValueError(
            f"aucune décision pour {encoder_id} {head_version} ({threshold_id})"
            + (f" sur le jeu {dataset}" if dataset else "")
            + " : lancer `kit <détecteur> score`"
        )
    detected = DETECTED + (("suspect",) if include_suspect else ())
    local = local_datetimes(df["start_utc"], row_offsets(df["dataset"], utc_offset_h,
                                                          dataset_offsets))  # fmt: skip
    out = df.assign(
        detected=df["status"].isin(detected),
        hour=local.dt.hour,
        day=local.dt.strftime("%Y-%m-%d"),
        month=local.dt.strftime("%Y-%m"),
    )
    return out if keep_undated else out[local.notna().to_numpy()]  # sans date, ni heure ni jour


# Durée au-delà de laquelle un enregistrement est découpé en tranches (`activity.split_s`).
SPLIT_S = 3600.0


def hourly_detections(
    con: sqlite3.Connection,
    detections: pd.DataFrame,
    model_id: str,
    threshold: float,
    utc_offset_h: float,
    dataset_offsets: dict[str, float] | None = None,
    split_s: float = SPLIT_S,
) -> tuple[pd.DataFrame, int]:
    """Décisions (`detections_table`) où chaque enregistrement daté plus long que `split_s`
    est remplacé par ses tranches de `split_s` : une ligne par tranche, datée à son début
    (`start_utc` + k × `split_s`, heure, jour et mois locaux), détectée si une fenêtre de la
    tranche a un score (`scores` de `model_id`, la tête ou la fusion) au-dessus de `threshold`
    (une fenêtre suffit : la règle de l'enregistrement, `aggregate`, ne s'applique pas à une
    tranche). Un enregistrement sans score rangé reste entier. Rend aussi le nombre
    d'enregistrements découpés (S88)."""
    if not split_s or detections.empty:
        return detections, 0
    ids = list(detections["recording_id"])
    durations = pd.read_sql_query(
        f"SELECT recording_id, duration_s FROM recordings WHERE recording_id IN "
        f"({','.join('?' * len(ids))})",
        con,
        params=ids,
    ).set_index("recording_id")["duration_s"]
    long = detections["recording_id"].map(durations).astype(float) > split_s
    long &= detections["start_utc"].fillna("").astype(str).str.len().gt(0)
    if not long.any():
        return detections, 0
    wanted = list(detections.loc[long, "recording_id"])
    windows = pd.read_sql_query(
        f"""SELECT w.recording_id, w.offset_s, s.score FROM windows w
            JOIN scores s ON s.window_id = w.window_id AND s.model_id = ?
            WHERE w.recording_id IN ({','.join('?' * len(wanted))})""",
        con,
        params=[model_id, *wanted],
    )
    if windows.empty:
        return detections, 0
    windows["part"] = (windows["offset_s"].astype(float) // split_s).astype(int)
    hit = (windows["score"] >= threshold).groupby([windows["recording_id"], windows["part"]]).any()
    scored = set(windows["recording_id"])
    rows = []
    for row in detections[long & detections["recording_id"].isin(scored)].itertuples(index=False):
        parts = int(np.ceil(float(durations[row.recording_id]) / split_s))
        start = pd.Timestamp(row.start_utc)
        start = start.tz_localize("UTC") if start.tzinfo is None else start
        for k in range(parts):
            rows.append(
                {
                    **row._asdict(),
                    "start_utc": (start + pd.Timedelta(seconds=k * split_s)).isoformat(),
                    "detected": bool(hit.get((row.recording_id, k), False)),
                }
            )
    if not rows:
        return detections, 0
    parts = pd.DataFrame(rows)
    local = local_datetimes(
        parts["start_utc"], row_offsets(parts["dataset"], utc_offset_h, dataset_offsets)
    )
    parts = parts.assign(
        hour=local.dt.hour, day=local.dt.strftime("%Y-%m-%d"), month=local.dt.strftime("%Y-%m")
    )
    kept = detections[~(long & detections["recording_id"].isin(scored))]
    out = pd.concat([kept, parts[detections.columns]], ignore_index=True)
    return out, int(parts["recording_id"].nunique())


def _with_wilson(frame: pd.DataFrame, k: str, n: str, value: str) -> pd.DataFrame:
    bounds = [wilson_interval(int(a), int(b)) for a, b in zip(frame[k], frame[n], strict=True)]
    return frame.assign(
        **{value: frame[k] / frame[n]},
        lo=[b[0] for b in bounds],
        hi=[b[1] for b in bounds],
    )


def diel_index(detections: pd.DataFrame, by: str = "site") -> pd.DataFrame:
    """Indice horaire : by, hour, n (enregistrements), detected, index, lo, hi."""
    table = detections.groupby([by, "hour"])["detected"].agg(n="size", detected="sum").reset_index()
    return _with_wilson(table, "detected", "n", "index")


def daily_probability(detections: pd.DataFrame, by: str = "site") -> pd.DataFrame:
    """Probabilité journalière par mois : by, month, days, days_detected, probability, lo, hi.

    Un jour compte pour un groupe (site ou micro) s'il y a au moins un enregistrement ; il est
    détecté si au moins un de ses enregistrements l'est.
    """
    days = detections.groupby([by, "month", "day"])["detected"].any().reset_index()
    table = (
        days.groupby([by, "month"])["detected"].agg(days="size", days_detected="sum").reset_index()
    )
    return _with_wilson(table, "days_detected", "days", "probability")


def _hours(ranges: list[list[float]]) -> set[int]:
    """Heures entières dont le début tombe dans les plages (`core.heures.in_hours` : une plage
    `[19, 5]` passe minuit, bornes décimales permises)."""
    return {h for h in range(24) if in_hours([h], ranges)[0]}


def _pooled(frame: pd.DataFrame, mask: pd.Series, k: str, n: str) -> tuple[float, float, float]:
    """Proportion regroupée (somme des k / somme des n) et son intervalle de Wilson."""
    hits, total = int(frame.loc[mask, k].sum()), int(frame.loc[mask, n].sum())
    lo, hi = wilson_interval(hits, total)
    return (hits / total if total else np.nan), lo, hi


def _ratio(a: float, b: float) -> float:
    return a / b if b > 0 else np.inf if a > 0 else np.nan


def reference_parts(reference: dict[str, Any] | None) -> tuple[bool, bool]:
    """(heures de pic jugées, saison jugée) selon ce que `activity.reference` donne : les pics
    demandent `peak_hours` non vide ; la saison, `high_months` et `low_months` non vides tous
    les deux (le contraste est mois forts contre mois creux, jamais contre « le reste »)."""
    reference = reference or {}
    peaks = bool(reference.get("peak_hours"))
    season = bool(reference.get("high_months")) and bool(reference.get("low_months"))
    return peaks, season


def reference_notes(reference: dict[str, Any] | None) -> list[str]:
    """Ce que `reference_checks` ne juge pas, et pourquoi (une phrase par patron) ; vide pour
    une référence complète."""
    reference = reference or {}
    peaks, season = reference_parts(reference)
    notes = []
    if not peaks:
        notes.append("heures de pic non jugées : pas de `activity.reference.peak_hours`")
    if not season:
        missing = [k for k in ("high_months", "low_months") if not reference.get(k)]
        notes.append(
            "saison non jugée : `activity.reference` demande high_months et low_months "
            f"(absent : {', '.join(missing)})"
        )
    return notes


def reference_checks(
    diel: pd.DataFrame,
    seasonal: pd.DataFrame,
    reference: dict[str, Any] | None,
    by: str = "site",
) -> pd.DataFrame:
    """Confronte chaque courbe aux patrons publiés (config `activity.reference`).

    - pics : part des enregistrements détectés aux heures de pic contre aux autres heures ;
    - saison : part des jours avec détection les mois forts contre les mois creux.
    Un patron est retrouvé quand les deux intervalles de Wilson sont disjoints, dans le bon
    sens : un simple rapport > 1 se lèverait au hasard sur une activité plate.

    Référence facultative et partielle (`reference_parts`) : un patron qu'elle ne donne pas
    n'est pas jugé (ses colonnes valent NaN, son verdict None, `reference_notes` le dit) ;
    sans référence, seuls le groupe et le nombre d'enregistrements sont remplis.
    """
    reference = reference or {}
    judge_peaks, judge_season = reference_parts(reference)
    peaks = _hours(reference.get("peak_hours") or [])
    high = set(reference.get("high_months") or [])
    low = set(reference.get("low_months") or [])
    rows = []
    for group in sorted(set(diel[by]) | set(seasonal[by])):
        d = diel[diel[by] == group]
        s = seasonal[seasonal[by] == group]
        row: dict[str, Any] = {by: group, "recordings": int(d["n"].sum())}
        if judge_peaks:
            in_peak = d["hour"].isin(peaks)
            peak, peak_lo, _ = _pooled(d, in_peak, "detected", "n")
            off, _, off_hi = _pooled(d, ~in_peak, "detected", "n")
            row |= {
                "index_peak_hours": peak,
                "index_other_hours": off,
                "peak_ratio": _ratio(peak, off),
                "peaks_found": bool(peak_lo > off_hi),
            }
        else:
            row |= dict.fromkeys(("index_peak_hours", "index_other_hours", "peak_ratio"), np.nan)
            row["peaks_found"] = None
        if judge_season:
            months = s["month"].str[5:].astype(int)
            strong, strong_lo, _ = _pooled(s, months.isin(high), "days_detected", "days")
            weak, _, weak_hi = _pooled(s, months.isin(low), "days_detected", "days")
            row |= {
                "prob_high_months": strong,
                "prob_low_months": weak,
                "season_ratio": _ratio(strong, weak),
                "season_found": bool(strong_lo > weak_hi),
            }
        else:
            row |= dict.fromkeys(("prob_high_months", "prob_low_months", "season_ratio"), np.nan)
            row["season_found"] = None
        rows.append(row)
    return pd.DataFrame(rows)


def pattern_verdict(row: dict[str, Any]) -> str:
    """Verdict d'une ligne de `reference_checks` : « patrons retrouvés » ou « À EXAMINER »
    sur les patrons jugés (« (heures seules) », « (saison seule) » si la référence est
    partielle), « non jugé (pas de référence) » sans référence, « non jugé (aucune décision
    datée) » pour un groupe que `service.activity_curves` garde sans décision datée
    (`recordings` à 0 : seulement des clips sans heure de début)."""
    if row.get("recordings") == 0:
        return "non jugé (aucune décision datée)"
    judged = [bool(row[k]) for k in ("peaks_found", "season_found") if not pd.isna(row[k])]
    if not judged:
        return "non jugé (pas de référence)"
    text = "patrons retrouvés" if all(judged) else "À EXAMINER"
    if len(judged) == 2:
        return text
    return text + (" (saison seule)" if pd.isna(row["peaks_found"]) else " (heures seules)")


def curve_correlation(
    ours: pd.DataFrame, reference: pd.DataFrame, key: str, value: str, by: str = "site"
) -> pd.DataFrame:
    """Corrélation de Pearson entre notre courbe et une courbe de référence numérisée.

    `reference` : colonnes `key` (hour ou month) et `value`, plus `by` (site) si la courbe
    est donnée par site ; sans colonne `by`, elle vaut pour tous. Mois : numéro 1–12 ou
    « AAAA-MM ».
    """
    ref = reference.copy()
    if key == "month":
        ref["_k"] = ref["month"].astype(str).str[-2:].astype(int)
        ours = ours.assign(_k=ours["month"].str[5:].astype(int))
    else:
        ref["_k"] = ref[key].astype(int)
        ours = ours.assign(_k=ours[key].astype(int))
    rows = []
    for group, part in ours.groupby(by):
        this = ref[ref[by] == group] if by in ref else ref
        mean = part.groupby("_k")[value].mean()  # un mois peut revenir deux années
        merged = pd.concat([mean.rename("ours"), this.groupby("_k")["value"].mean()], axis=1)
        merged = merged.dropna()
        r = merged["ours"].corr(merged["value"]) if len(merged) >= 3 else np.nan
        rows.append({by: group, "curve": key, "points": len(merged), "pearson_r": r})
    return pd.DataFrame(rows)


def plot_activity(diel: pd.DataFrame, seasonal: pd.DataFrame, path: Path, by: str = "site"):
    """Deux panneaux : indice horaire, probabilité journalière par mois (bandes de Wilson)."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, (left, right) = plt.subplots(1, 2, figsize=(13, 4.5))
    for group, part in diel.groupby(by):
        line = left.plot(part["hour"], part["index"], marker="o", label=str(group))[0]
        left.fill_between(part["hour"], part["lo"], part["hi"], alpha=0.15, color=line.get_color())
    left.set(xlabel="heure locale", ylabel="part des enregistrements détectés", ylim=(0, 1))
    left.set_title("Indice horaire")
    months = sorted(seasonal["month"].unique())
    position = {m: i for i, m in enumerate(months)}
    for group, part in seasonal.groupby(by):
        x = part["month"].map(position)
        line = right.plot(x, part["probability"], marker="o", label=str(group))[0]
        right.fill_between(x, part["lo"], part["hi"], alpha=0.15, color=line.get_color())
    right.set_xticks(range(len(months)), months, rotation=60, ha="right")
    right.set(ylabel="part des jours avec détection", ylim=(0, 1))
    right.set_title("Probabilité journalière, par mois")
    right.legend(fontsize=8, ncol=2)
    fig.tight_layout()
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=120)
    plt.close(fig)
    return path


def _cell(value: float, verdict: bool | None) -> str:
    """Valeur d'un patron jugé (deux décimales), « — » pour un patron non jugé."""
    return "—" if pd.isna(verdict) else f"{value:.2f}"


def _found(verdict: bool | None) -> str:
    return "non jugé" if pd.isna(verdict) else "oui" if verdict else "NON"


def write_activity_report(
    directory: Path,
    stem: str,
    diel: pd.DataFrame,
    seasonal: pd.DataFrame,
    checks: pd.DataFrame,
    correlations: pd.DataFrame | None,
    min_correlation: float,
    description: str,
    notes: list[str] | None = None,
) -> list[Path]:
    """CSV des courbes et des contrôles, figure, résumé Markdown. `notes` : ce qui n'est pas
    jugé faute de référence (`reference_notes`), écrit sous le titre."""
    directory.mkdir(parents=True, exist_ok=True)
    paths = []
    for name, frame in (("horaire", diel), ("mensuel", seasonal), ("controles", checks)):
        path = directory / f"{stem}_{name}.csv"
        frame.to_csv(path, index=False)
        paths.append(path)
    try:
        paths.append(plot_activity(diel, seasonal, directory / f"{stem}.png"))
    except ImportError:  # matplotlib : groupe `app`
        pass
    lines = [f"# Courbes d'activité — {description}", ""]
    if notes:
        lines += [f"- {n}" for n in notes] + [""]
    if not checks.empty:
        lines += ["| groupe | enregistrements | pics / autres heures | mois forts / creux | "
                  "mois creux | pics | saison |", "|---|---|---|---|---|---|---|"]  # fmt: skip
        key = checks.columns[0]
        for r in checks.itertuples(index=False):
            row = r._asdict()
            peaks, season = row["peaks_found"], row["season_found"]
            found = (_found(peaks), _found(season))
            if row["recordings"] == 0:  # que des clips sans heure (`pattern_verdict`)
                found = ("non jugé (aucune décision datée)",) * 2
            lines.append(
                f"| {row[key]} | {row['recordings']} | {_cell(row['peak_ratio'], peaks)} | "
                f"{_cell(row['season_ratio'], season)} | "
                f"{_cell(row['prob_low_months'], season)} | "
                f"{found[0]} | {found[1]} |"
            )
    if correlations is not None and not correlations.empty:
        path = directory / f"{stem}_correlations.csv"
        correlations.to_csv(path, index=False)
        paths.append(path)
        lines += ["", f"Corrélation avec la référence (alerte sous {min_correlation}) :", ""]
        lines += [
            f"- {r.iloc[0]} ({r['curve']}) : r = {r['pearson_r']:.2f} sur {r['points']} points"
            + (" **ALERTE**" if r["pearson_r"] < min_correlation else "")
            for _, r in correlations.iterrows()
        ]
    report = directory / f"{stem}.md"
    report.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return [report, *paths]
