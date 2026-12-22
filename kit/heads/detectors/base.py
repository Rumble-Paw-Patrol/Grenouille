"""Contrat des détecteurs (DECISIONS n° 97) : audio → score, sans encodeur de fondation.

Un détecteur reçoit des fenêtres de son brut et rend un score par fenêtre (plus haut = plus
probablement A. blanci). C'est la forme du modèle de distillation et du modèle fait maison
(§3) : un petit réseau qui tourne seul sur l'i5, sans encodeur ni tête.

- `Detector` : `score(fenêtres, f_e)` ;
- `TrainableDetector` : en plus `fit(fenêtres, f_e, labels)`, qui rend un détecteur appris. Le
  banc d'essai l'entraîne fold par fold (folds communs, `dataset.folds_for`) : ses scores sont
  hors-fold, comparables à ceux des encodeurs, des baselines et des ensembles.

`evaluate_detector` juge un détecteur sur les fenêtres des baselines (annotations de 3 s,
audio lu à la demande, jamais écrit) et range ses scores hors-fold dans le
stock commun (`detector/<nom>`), d'où le benchmark complet et les ensembles le reprennent.
"""

from __future__ import annotations

import sqlite3
from typing import Any, Protocol, runtime_checkable

import numpy as np
import pandas as pd


@runtime_checkable
class Detector(Protocol):
    name: str
    version: str

    def score(self, windows: list[np.ndarray], sr: int) -> np.ndarray:  # (n,)
        ...


@runtime_checkable
class TrainableDetector(Detector, Protocol):
    def fit(self, windows: list[np.ndarray], sr: int, y: np.ndarray) -> Detector: ...


def read_evaluation_audio(
    con: sqlite3.Connection, cfg: dict
) -> tuple[pd.DataFrame, list[np.ndarray], int]:
    """(fenêtres des baselines, forme d'onde de chacune sur la piste de son enregistrement, f_e).

    Piste : celle de l'encodage (`channels.recording_tracks`, règles et piste écoutée comprises),
    lue comme l'encodeur la lit (`audio.pick_channel` : « mean » = moyenne de toutes les pistes ;
    F60 et S60 de l'audit de portabilité).

    Toutes les fenêtres doivent avoir la même f_e (Song Meter à 48 kHz) : sinon on rééchantillonne
    vers la plus fréquente."""
    from kit.core.audio import resample
    from kit.core.config import config_path
    from kit.core.locate import inventory_audio
    from kit.heads.baselines import TRACK, evaluation_windows, read_windows, with_tracks

    windows = with_tracks(con, cfg, evaluation_windows(con, cfg).reset_index(drop=True))
    waves: list[np.ndarray | None] = [None] * len(windows)
    rates = np.zeros(len(windows), dtype=int)
    raw, renamed = config_path(cfg, "raw"), cfg["audio"].get("renamed")
    for i, parts, sr in read_windows(windows, raw, (TRACK,), renamed, inventory_audio(con)):
        waves[i] = np.asarray(parts[TRACK], dtype=np.float32)
        rates[i] = sr
    target = int(pd.Series(rates).mode().iloc[0]) if len(rates) else 0
    waves = [
        w if r == target else resample(w, int(r), target) for w, r in zip(waves, rates, strict=True)
    ]
    return windows, waves, target


def evaluate_detector(
    con: sqlite3.Connection,
    cfg: dict,
    detector: Detector,
    audio: tuple[pd.DataFrame, list[np.ndarray], int] | None = None,
    target: str | None = None,
) -> dict[str, Any]:
    """AP et rappel du détecteur pour une cible (`target`, facultative s'il n'y en a qu'une :
    ses positifs, un contre les autres), hors-fold s'il apprend ; scores rangés sous
    `detector/<nom>` (suivi de `:<cible>` s'il y a plusieurs cibles). `audio` : fenêtres déjà
    lues (tests, plusieurs détecteurs). Intervalles par tirage avec remise des micros
    (`point`, n° 139) ; un détecteur qui apprend a son seuil choisi sur les autres folds
    (`recall_source` « folds »), un détecteur fixe sur ses propres scores (« oracle ») : X9 du
    troisième tour de l'audit de portabilité (avant : enregistrements, et oracle pour tous)."""
    from kit.evaluation.evaluate import evaluate, grouped_folds, likelihood_ratio_of, listened_of
    from kit.evaluation.oof import labels_fingerprint, oof_frame, save_oof
    from kit.inputs.dataset import folds_for, target_mask, target_y
    from kit.inputs.labels import resolve_target, target_part

    cible = resolve_target(target)
    windows, waves, sr = audio or read_evaluation_audio(con, cfg)
    keep = target_mask(windows, cible)  # fenêtres qui jugent la cible (S37, S41)
    windows = windows[keep].reset_index(drop=True).assign(y=target_y(windows, cible)[keep])
    waves = [w for w, k in zip(waves, keep, strict=True) if k]
    y = windows["y"].to_numpy(dtype=int)
    groups = windows["point"].to_numpy()
    assignment = folds_for(con, cfg)
    scores = np.full(len(windows), np.nan)
    folds = None  # détecteur fixe : seuil choisi sur ses scores (oracle, `recall_source`)
    if isinstance(detector, TrainableDetector):
        folds = np.full(len(windows), -1)
        for f, (train, test) in enumerate(grouped_folds(y, groups, assignment=assignment)):
            fitted = detector.fit([waves[i] for i in train], sr, y[train])
            scores[test] = fitted.score([waves[i] for i in test], sr)
            folds[test] = f
    else:
        scores = np.asarray(detector.score(waves, sr), dtype=float)
    source = f"detector/{detector.name}{target_part(cible)}"
    save_oof(
        cfg,
        oof_frame(source, "detector", windows, scores, assignment, labels_fingerprint(con, cfg)),
    )
    bench, seed = cfg["benchmark"], cfg["head"]["seed"]
    rows = [
        {
            "detector": detector.name,
            **evaluate(
                scores,
                y,
                windows["recording_id"].to_numpy(),
                level,
                tuple(bench["precisions"]),
                bench["n_boot"],
                seed,
                folds=folds,  # X9 : seuil choisi sur les autres folds (n° 140)
                clusters=groups,  # X9 : micros entiers tirés avec remise (n° 139)
                listened=listened_of(windows),
                min_likelihood_ratio=likelihood_ratio_of(cfg),  # S2
            ),
        }
        for level in ("window", "recording")
    ]
    return {"source": source, "table": pd.DataFrame(rows), "scores": scores}
