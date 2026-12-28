"""Courbes d'activité (§1, §6 niveau 3, jalon M4) : reproduire les patrons publiés.

Validation sans étiquettes : le détecteur, appliqué à un jeu d'enregistrements, doit retrouver
les patrons publiés de sa cible, s'il y en a (`activity.reference` du détecteur, facultative et
partielle : heures de pic, mois forts et mois creux). A. blanci (jeu 2023) : Courtois et al.
2025 — pics 7–9 h et 15–17 h, activité forte de janvier à avril, quasi nulle de juillet à
octobre, Kaw_B faible. Un désaccord signale un problème de généralisation (autre année, autres
capteurs) ou un artefact (§11, risque 6). Sans référence, les courbes sont tracées et rien
n'est jugé.

Indices, par site ou par point d'écoute (`--by mic_id`, « site/micro »), à partir des
décisions par enregistrement (`kit … score`) :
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
0 h. Reste de fin de fichier et tranche sans fenêtre scorée : `SPLIT_RULE`. Blanci (2 min) :
inchangé.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from kit.core.heures import in_hours, local_datetimes, row_offsets
from kit.evaluation.evaluate import wilson_interval
from kit.inputs.dataset import point_of

DETECTED = ("positive", "verified_positive")
DEFAULT_HEAD = "logistic"  # comme `service.DEFAULT_HEAD` : la tête aux noms d'avant le registre
# Décisions datées en dessous desquelles les courbes ne sont pas tracées (`activity.min_dated`).
MIN_DATED = 20


class ActivityUnavailable(ValueError):
    """Rien n'est écrit, et le message dit pourquoi : trop peu de décisions datées (clips sans
    heure de début), ou courbe de référence qui ne va pas avec nos groupes. La commande
    `activity` affiche ce message et sort en code 1."""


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
    mois vides), pour être compté (`activity_curves`).

    `mic_id` rend le point d'écoute (« site/micro », `dataset.point_of`), pas le seul numéro :
    un enregistreur reposé sur plusieurs sites y mêlait des points différents. Il est calculé
    sur toute la table `recordings`, pour porter le même nom que dans le reste du kit."""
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
    recordings = pd.read_sql_query(
        "SELECT recording_id, dataset, site, mic_id FROM recordings", con
    )
    points = point_of(recordings).set_axis(recordings["recording_id"])
    df["mic_id"] = df["recording_id"].map(points)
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
# Règle des tranches, écrite dans le rapport dès qu'un enregistrement est découpé.
SPLIT_RULE = (
    "règle des tranches : un reste de fin de fichier plus court qu'une demi-tranche compte avec la "
    "tranche précédente (un fichier de moins d'une tranche et demie reste donc entier, avec sa "
    "propre décision) ; une tranche sans aucune fenêtre scorée ne compte pas comme effort"
)
BATCH = 500  # identifiants par requête : SQLite refuse plus de 32 766 paramètres


def _read_batches(con: sqlite3.Connection, query: str, ids: list[str], *before: Any):
    """Résultats de `query` par paquets de `BATCH` identifiants (`{ids}` : leurs « ? »), après
    les paramètres `before`."""
    for i in range(0, len(ids), BATCH):
        batch = ids[i : i + BATCH]
        marks = ",".join("?" * len(batch))
        yield pd.read_sql_query(query.format(ids=marks), con, params=[*before, *batch])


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
    d'enregistrements découpés (S88).

    `SPLIT_RULE` : un dernier reste plus court que la moitié de `split_s` va, avec ses fenêtres,
    à la tranche précédente ; sous 1,5 × `split_s`, il n'y a donc qu'une tranche et
    l'enregistrement reste entier. Une tranche n'existe que si elle porte une fenêtre scorée
    (une fenêtre arrêtée par une porte, rangée à -1e6, en est une)."""
    if not split_s or detections.empty:
        return detections, 0
    durations = pd.concat(
        _read_batches(
            con,
            "SELECT recording_id, duration_s FROM recordings WHERE recording_id IN ({ids})",
            list(detections["recording_id"]),
        )
    ).set_index("recording_id")["duration_s"]
    length = detections["recording_id"].map(durations).astype(float)
    long = length >= 1.5 * split_s
    long &= detections["start_utc"].fillna("").astype(str).str.len().gt(0)
    if not long.any():
        return detections, 0
    whole = length[long] // split_s
    tail = length[long] - whole * split_s >= split_s / 2  # le reste fait sa propre tranche
    last = (whole - 1 + tail).set_axis(detections.loc[long, "recording_id"])
    hits: dict[str, dict[int, bool]] = {}  # enregistrement → {tranche scorée : détectée}
    for windows in _read_batches(
        con,
        """SELECT w.recording_id, w.offset_s, s.score FROM windows w
           JOIN scores s ON s.window_id = w.window_id AND s.model_id = ?
           WHERE w.recording_id IN ({ids})""",
        list(last.index),
        model_id,
    ):
        part = windows["offset_s"].astype(float) // split_s
        part = np.minimum(part, windows["recording_id"].map(last)).astype(int)
        hit = (windows["score"] >= threshold).groupby([windows["recording_id"], part]).any()
        for (rid, k), value in hit.items():
            hits.setdefault(rid, {})[k] = bool(value)
    rows = []
    split = long & detections["recording_id"].isin(hits)
    for row in detections[split].itertuples(index=False):
        start = pd.Timestamp(row.start_utc)
        start = start.tz_localize("UTC") if start.tzinfo is None else start
        for k, detected in hits[row.recording_id].items():
            rows.append(
                {
                    **row._asdict(),
                    "start_utc": (start + pd.Timedelta(seconds=k * split_s)).isoformat(),
                    "detected": detected,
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
    kept = detections[~split]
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
    """Indice horaire : by, hour, n (enregistrements), detected, index, lo, hi.
    `by` : `site`, ou `mic_id`, le point d'écoute que rend `detections_table`."""
    table = detections.groupby([by, "hour"])["detected"].agg(n="size", detected="sum").reset_index()
    return _with_wilson(table, "detected", "n", "index")


def daily_probability(detections: pd.DataFrame, by: str = "site") -> pd.DataFrame:
    """Probabilité journalière par mois : by, month, days, days_detected, probability, lo, hi.

    Un jour compte pour un groupe (site ou point) s'il y a au moins un enregistrement ; il est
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


MIN_POINTS = 3  # points communs en dessous desquels une corrélation n'est pas calculée


def _reference_by_group(ref: pd.DataFrame, groups: list[str], by: str) -> pd.DataFrame:
    """Courbe de référence aux groupes de nos courbes. Par point (`by` = `mic_id`), la colonne
    `mic_id` porte des points « site/micro » ; un numéro seul est traduit si la référence a aussi
    une colonne `site`. `ActivityUnavailable` plutôt qu'une courbe appliquée à d'autres groupes
    que les siens, ou à aucun : numéro seul, point qui demande son jeu, référence donnée par point
    pour des courbes par site (et l'inverse), ou aucun groupe en commun avec nos courbes."""
    if by not in ref:
        other = [c for c in ("site", "mic_id") if c in ref]
        if other:
            raise ActivityUnavailable(
                f"courbe de référence donnée par {other[0]} pour des courbes par {by} : ajouter "
                f"une colonne {by}, ou retirer {other[0]} si la courbe vaut pour tous"
            )
        return ref
    label = ref[by].astype(str)
    if by == "mic_id" and "site" in ref:
        label = label.where(label.str.contains("/"), ref["site"].astype(str) + "/" + label)
    given = list(label.unique())
    unclear = [m for m in given if m not in groups and any(g.endswith("/" + m) for g in groups)]
    if by == "mic_id" and unclear:
        raise ActivityUnavailable(
            f"courbe de référence : mic_id {', '.join(unclear)} ne désigne pas un point d'écoute "
            "(un enregistreur peut servir sur plusieurs sites) ; écrire « site/micro », ou "
            "« jeu/site/micro », comme dans la colonne mic_id de la courbe horaire"
        )
    if groups and not set(given) & set(groups):
        raise ActivityUnavailable(
            f"courbe de référence : aucun {by} en commun avec nos courbes (référence : "
            f"{_some(given)} ; nos courbes : {_some(groups)})"
        )
    return ref.assign(**{by: label})


def _some(names: list[str], limit: int = 5) -> str:
    """Les premiers noms, entre guillemets (une espace en trop se voit), et combien il en reste."""
    more = f" et {len(names) - limit} autres" if len(names) > limit else ""
    return ", ".join(f"« {name} »" for name in names[:limit]) + more


def _no_correlation(merged: pd.DataFrame) -> str:
    """Pourquoi la corrélation de deux courbes (`ours`, `value`) n'est pas calculable, ou « »."""
    if len(merged) < MIN_POINTS:
        return f"moins de {MIN_POINTS} points communs"
    names = {"ours": "notre courbe est plate", "value": "la courbe de référence est plate"}
    flat = [text for c, text in names.items() if np.ptp(merged[c].to_numpy(float)) < 1e-12]
    return " et ".join(flat)


def curve_correlation(
    ours: pd.DataFrame, reference: pd.DataFrame, key: str, value: str, by: str = "site"
) -> pd.DataFrame:
    """Corrélation de Pearson entre notre courbe et une courbe de référence numérisée.

    `reference` : colonnes `key` (hour ou month) et `value`, plus `by` si la courbe est donnée
    par site ou par point (`_reference_by_group`) ; sans colonne de groupe, elle vaut pour tous.
    Mois : numéro 1–12 ou « AAAA-MM ». Colonne `cause` : pourquoi `pearson_r` est vide (groupe
    absent de la référence, moins de `MIN_POINTS` points communs, une des deux courbes plate).
    """
    ref = _reference_by_group(reference.copy(), [str(g) for g in ours[by].unique()], by)
    if key == "month":
        ref["_k"] = ref["month"].astype(str).str[-2:].astype(int)
        ours = ours.assign(_k=ours["month"].str[5:].astype(int))
    else:
        ref["_k"] = ref[key].astype(int)
        ours = ours.assign(_k=ours[key].astype(int))
    rows = []
    for group, part in ours.groupby(by):
        this = ref[ref[by] == str(group)] if by in ref else ref
        mean = part.groupby("_k")[value].mean()  # un mois peut revenir deux années
        merged = pd.concat([mean.rename("ours"), this.groupby("_k")["value"].mean()], axis=1)
        merged = merged.dropna()
        cause = _no_correlation(merged) if len(this) else f"{by} absent de la référence"
        r = np.nan if cause else merged["ours"].corr(merged["value"])
        rows.append(
            {by: group, "curve": key, "points": len(merged), "pearson_r": r, "cause": cause}
        )
    return pd.DataFrame(rows)


def plot_activity(diel: pd.DataFrame, seasonal: pd.DataFrame, path: Path, by: str = "site"):
    """Deux panneaux : indice horaire, probabilité journalière par mois (bandes de Wilson).
    Les deux axes dépassent 0 et 1 : un point à 0 ou à 1 n'est pas coupé par le bord. Dans le
    second, les groupes d'un même mois sont décalés autour de sa graduation : deux groupes de
    même valeur restent visibles."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, (left, right) = plt.subplots(1, 2, figsize=(13, 4.5))
    for group, part in diel.groupby(by):
        line = left.plot(part["hour"], part["index"], marker="o", label=str(group))[0]
        left.fill_between(part["hour"], part["lo"], part["hi"], alpha=0.15, color=line.get_color())
    left.set(xlabel="heure locale", ylabel="part des enregistrements détectés")
    left.set_ylim(-0.04, 1.04)
    left.set_title("Indice horaire")
    months = sorted(seasonal["month"].unique())
    position = {m: i for i, m in enumerate(months)}
    groups = list(seasonal.groupby(by))
    step = min(0.2, 0.6 / max(len(groups) - 1, 1))  # en mois : 0,6 au plus d'un bord à l'autre
    for rank, (group, part) in enumerate(groups):
        x = part["month"].map(position) + step * (rank - (len(groups) - 1) / 2)
        line = right.plot(x, part["probability"], marker="o", label=str(group))[0]
        right.fill_between(x, part["lo"], part["hi"], alpha=0.15, color=line.get_color())
    right.set_xticks(range(len(months)), months, rotation=60, ha="right")
    right.set(ylabel="part des jours avec détection", ylim=(-0.04, 1.04))
    right.set_xlim(-0.5, max(len(months), 1) - 0.5)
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


def _correlation_line(row: dict[str, Any], group: Any, min_correlation: float) -> str:
    """Ligne du rapport pour une corrélation. Non calculable : la cause, et l'alerte dès
    `MIN_POINTS` points (une courbe plate est un désaccord), sans alerte en dessous."""
    r, points = row["pearson_r"], row["points"]
    text = f"r = {r:.2f}" if pd.notna(r) else f"r non calculable ({row['cause']})"
    alert = points >= MIN_POINTS and not r >= min_correlation  # vrai aussi pour NaN
    return f"- {group} ({row['curve']}) : {text} sur {points} points" + (
        " **ALERTE**" if alert else ""
    )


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
    jugé faute de référence (`reference_notes`), écrit sous le titre ; `SPLIT_RULE` s'y ajoute
    quand une note dit que des enregistrements sont découpés (`activity.split_s`)."""
    directory.mkdir(parents=True, exist_ok=True)
    paths = []
    for name, frame in (("horaire", diel), ("mensuel", seasonal), ("controles", checks)):
        path = directory / f"{stem}_{name}.csv"
        frame.to_csv(path, index=False)
        paths.append(path)
    try:
        paths.append(plot_activity(diel, seasonal, directory / f"{stem}.png", diel.columns[0]))
    except ImportError:  # matplotlib : groupe `app`
        pass
    lines = [f"# Courbes d'activité — {description}", ""]
    if any("activity.split_s" in n for n in notes or []):
        notes = [*notes, SPLIT_RULE]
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
            _correlation_line(r.to_dict(), r.iloc[0], min_correlation)
            for _, r in correlations.iterrows()
        ]
    report = directory / f"{stem}.md"
    report.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return [report, *paths]
