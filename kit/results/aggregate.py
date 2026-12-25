"""Agrégation fenêtre → enregistrement → point (§1, unité de décision).

- Enregistrement : fraction de fenêtres au-dessus du seuil. Positif si assez de fenêtres,
  étalées dans le temps ; sinon « suspect » (à vérifier). Les deux réglages sont ceux du
  détecteur (`aggregate` de sa config, que chaque appelant passe) : une fenêtre suffit par défaut
  (son bref : coup de feu), A. blanci en demande 3 sur 10 s (chant continu, H20).
- Point : classé par force ; « présence confirmée » seulement après validation humaine ;
  sinon « non détecté », jamais « absent ».
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from kit.core.heures import local_datetimes

RECORDING_STATUSES = ("positive", "suspect", "negative", "verified_positive", "verified_negative")
POINT_CONFIRMED, POINT_TO_CHECK, POINT_NOT_DETECTED = (
    "présence confirmée",
    "à vérifier",
    "non détecté",
)


def aggregate_recording(
    window_scores: np.ndarray,
    threshold: float,
    offsets_s: np.ndarray | None = None,
    min_positive_windows: int = 1,
    min_span_s: float = 0.0,
) -> tuple[float, str]:
    """(fraction de fenêtres positives, statut) d'un enregistrement.

    Moins de `min_positive_windows` fenêtres positives, ou des positives étalées sur moins de
    `min_span_s` secondes (avec `offsets_s`) : « suspect ». Défauts : ceux de
    `config/default.yaml` (une fenêtre suffit) ; les appelants passent `cfg["aggregate"]` du
    détecteur (Blanci : 3 et 10,0).

    La règle est plafonnée à ce que l'enregistrement permet (S85 de l'audit de portabilité) :
    au plus son nombre de fenêtres, et une étendue d'au plus celle de sa grille (écart entre
    la première et la dernière fenêtre, `offsets_s`). Sans quoi un clip de 10 s (3 fenêtres de
    Perch) ne pouvait jamais être « positive » sous une règle de 5 fenêtres sur 10 s, même
    toutes positives. Un enregistrement plus long que la règle (Blanci, 120 s) : inchangé."""
    positive = np.asarray(window_scores) >= threshold
    fraction = float(positive.mean()) if len(positive) else 0.0
    n = int(positive.sum())
    if n == 0:
        return fraction, "negative"
    if n < min(min_positive_windows, len(positive)):
        return fraction, "suspect"
    if offsets_s is not None:
        offsets = np.asarray(offsets_s, dtype=float)
        if np.ptp(offsets[positive]) < min(min_span_s, float(np.ptp(offsets))):
            return fraction, "suspect"
    return fraction, "positive"


def rank_points(
    decisions: pd.DataFrame,
    utc_offset_h: float | pd.Series = 0.0,
    count_verified_negative: bool = False,
) -> pd.DataFrame:
    """Classement des points (dataset, site, mic_id) à partir des décisions par enregistrement.

    Colonnes attendues : dataset, site, mic_id, recording_id, start_utc, fraction, status.
    Force = nombre d'enregistrements positifs, puis de jours, puis fraction maximale.
    Jours : jours locaux, au décalage `utc_offset_h` (heure locale du site − UTC : un nombre, ou
    une série alignée sur `decisions`, `core.heures.utc_offsets`) ; 0 = jours UTC.
    `n_days_positive` ne compte que les positifs datés : vide pour un point dont aucun positif
    n'a d'heure de début (clips), plutôt qu'un jour « None ».
    Colonne facultative `annotated` (booléen : enregistrement annoté, appris par la tête) :
    comptée dans `n_annotated` (S108 de l'audit de portabilité).
    Statut « verified_negative » (écouté en entier sans la cible, `points.verified_negative`) :
    ni positif ni à vérifier ; `count_verified_negative` les compte (`n_verified_negative`).
    """
    df = decisions.copy()
    annotated = "annotated" in df
    df["day"] = local_datetimes(df["start_utc"], utc_offset_h).dt.strftime("%Y-%m-%d")
    df["is_pos"] = df["status"].isin(["positive", "verified_positive"])
    df["is_flag"] = df["status"].isin(["positive", "suspect"])
    df["is_verified"] = df["status"] == "verified_positive"
    df["is_silent"] = df["status"] == "verified_negative"
    points = (
        df.groupby(["dataset", "site", "mic_id"])
        .agg(
            n_recordings=("recording_id", "nunique"),
            n_positive=("is_pos", "sum"),
            n_suspect=("status", lambda s: int((s == "suspect").sum())),
            n_verified=("is_verified", "sum"),
            n_to_check=("is_flag", "sum"),
            n_days_positive=("day", lambda d: _positive_days(d, df.loc[d.index, "is_pos"])),
            max_fraction=("fraction", "max"),
            **({"n_annotated": ("annotated", "sum")} if annotated else {}),
            **({"n_verified_negative": ("is_silent", "sum")} if count_verified_negative else {}),
        )
        .reset_index()
    )
    points["n_days_positive"] = points["n_days_positive"].astype("Int64")  # vide : sans date
    points["status"] = np.select(
        [points["n_verified"] > 0, points["n_to_check"] > 0],
        [POINT_CONFIRMED, POINT_TO_CHECK],
        default=POINT_NOT_DETECTED,
    )
    order = {POINT_CONFIRMED: 0, POINT_TO_CHECK: 1, POINT_NOT_DETECTED: 2}
    points["_order"] = points["status"].map(order)
    points = points.sort_values(
        ["_order", "n_positive", "n_days_positive", "max_fraction"],
        ascending=[True, False, False, False],
    )
    return points.drop(columns=["_order", "n_to_check"]).reset_index(drop=True)


def _positive_days(days: pd.Series, positive: pd.Series) -> float:
    """Jours distincts des positifs datés ; NaN si le point a des positifs, tous sans date."""
    mine = days[positive.to_numpy()]
    if len(mine) and mine.isna().all():
        return np.nan
    return float(mine.nunique())


def aggregate_rule(aggregate: dict, decision: dict | None) -> dict:
    """Réglages de `aggregate_recording` pour une tête : `aggregate` du détecteur, sauf si son seuil
    a été choisi par enregistrement ou par extrait (`decision["decision_unit"]`,
    `evaluation/seuil.py`). Ce seuil porte sur la meilleure fenêtre : une seule fenêtre au-dessus
    suffit, sinon la décision ne serait plus celle dont on a compté les faux positifs."""
    if (decision or {}).get("decision_unit"):
        return {"min_positive_windows": 1, "min_span_s": 0.0}
    return {k: aggregate[k] for k in ("min_positive_windows", "min_span_s")}
