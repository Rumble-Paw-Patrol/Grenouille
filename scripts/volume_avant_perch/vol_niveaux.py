"""Ramener une fenêtre à un même niveau avant Perch (PROTOCOLE.md). Fonctions pures."""

from __future__ import annotations

import numpy as np

CRETE = 0.25  # crête visée par perch-hoplite, −12 dB sous la pleine échelle
EFFICACE = 10 ** (-26 / 20)
FOND = 10 ** (-40 / 20)
GAIN_MAX = 10.0  # +20 dB
BLOC_S = 0.05
FACONS = ("rien", "crete", "crete_20dB", "efficace", "fond")


def puissances(x: np.ndarray, sr: int) -> np.ndarray:
    """Puissance de chaque bloc de 50 ms qui n'est pas muet."""
    n = round(BLOC_S * sr)
    p = (np.asarray(x[: len(x) // n * n], np.float64).reshape(-1, n) ** 2).mean(1)
    return p[p > 0]


def gains(x: np.ndarray, sr: int) -> dict[str, float]:
    """Gain de chaque façon pour la fenêtre `x`, moyenne déjà retirée ; 1 si elle est muette."""
    crete = float(np.abs(x).max()) if len(x) else 0.0
    p = puissances(x, sr)
    if crete == 0 or not len(p):
        return dict.fromkeys(FACONS, 1.0)
    g = CRETE / crete
    return {"rien": 1.0, "crete": g, "crete_20dB": min(g, GAIN_MAX),
            "efficace": EFFICACE / float(np.sqrt(p.mean())),
            "fond": FOND / float(np.sqrt(np.median(p)))}  # fmt: skip


def centrer(x: np.ndarray) -> np.ndarray:
    """Retire la moyenne des échantillons, sans toucher aux zéros ajoutés après un fichier court
    (les y ajouter créerait une marche au bord du son)."""
    x = np.asarray(x, np.float64)
    vrais = np.flatnonzero(x)
    if not len(vrais):
        return x
    y = x.copy()
    y[vrais[0] : vrais[-1] + 1] -= x[vrais[0] : vrais[-1] + 1].mean()
    return y


def ramener(x: np.ndarray, sr: int, facons=FACONS) -> tuple[np.ndarray, dict[str, float]]:
    """(une fenêtre par façon, gain de chacune). « rien » rend la fenêtre telle quelle."""
    c = centrer(x)
    g = gains(c, sr)
    lot = [x if f == "rien" else c * g[f] for f in facons]
    return np.stack(lot).astype(np.float32), g


def residu_db(a: np.ndarray, b: np.ndarray) -> float:
    """Écart entre deux fenêtres, en dB sous l'énergie de `a` (−inf : identiques)."""
    e = float(np.sum((np.asarray(a, np.float64) - b) ** 2))
    t = float(np.sum(np.asarray(a, np.float64) ** 2))
    return float(10 * np.log10(e / t)) if e > 0 and t > 0 else -np.inf
