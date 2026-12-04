"""Détecteurs audio → score (DECISIONS n° 97) : emplacements de la distillation et du modèle
fait maison, et un détecteur de référence déjà branché.

`get_detector(nom, cfg, target)` : `distilled`, `homemade` (emplacements, lèvent
NotImplementedError tant qu'ils ne sont pas écrits), `band_contrast` (contraste de bande, sans
apprentissage, dans la bande d'une cible : il montre que le banc d'essai, le stock hors-fold et
le benchmark complet sont prêts).
"""

from __future__ import annotations

from typing import Any

import numpy as np

from blanci.heads.detectors.base import Detector, TrainableDetector, evaluate_detector

__all__ = ["Detector", "TrainableDetector", "evaluate_detector", "get_detector"]


class BandContrastDetector:
    """Référence sans apprentissage : contraste bande de la note / bandes voisines (§3), selon
    les réglages du signal d'une cible (`target`, facultative s'il n'y en a qu'une)."""

    name = "band_contrast"
    version = "1"

    def __init__(self, cfg: dict[str, Any], target: str | None = None):
        from blanci.heads.baselines import contrast_bands
        from blanci.inputs.labels import signal_of

        self.signal = signal_of(cfg, target)
        # Sans bande voisine (note trop large, ex. la bande générique 500–10 000 Hz d'une cible
        # sans `signal.band_hz`), le contraste vaut NaN partout : erreur claire, comme la porte
        # `band_contrast` (`signal_processing.upstream_from_cfg`), plutôt qu'un banc d'essai
        # qui plante sur des NaN.
        if not contrast_bands(self.signal)[1]:
            raise ValueError(
                f"band_contrast : pas de bande voisine pour la bande de note "
                f"{self.signal['band_hz']} Hz (contrast_bands) ; donner `signal.band_hz` (ou "
                "`signal.flanks_hz`) à la cible dans cibles.yaml"
            )

    def score(self, windows: list[np.ndarray], sr: int) -> np.ndarray:
        from blanci.heads.baselines import window_features

        return np.array(
            [window_features(w, sr, self.signal).fixed["band_contrast"] for w in windows]
        )


def get_detector(name: str, cfg: dict[str, Any], target: str | None = None) -> Detector:
    if name == "distilled":
        from blanci.heads.detectors.distilled import DistilledDetector

        return DistilledDetector(cfg)
    if name == "homemade":
        from blanci.heads.detectors.homemade import HomemadeDetector

        return HomemadeDetector(cfg)
    if name == "band_contrast":
        return BandContrastDetector(cfg, target)
    raise ValueError(f"détecteur inconnu : {name!r} (distilled, homemade, band_contrast)")
