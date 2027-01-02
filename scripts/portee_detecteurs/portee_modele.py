"""Modèle physique de la perte d'un son entre la source et l'enregistreur (PROTOCOLE.md).

Aucune lecture ni écriture ici. Niveaux en dB SPL (re 20 µPa), distances en mètres, fréquences en
hertz. Références : ISO 9613-1 (air), ISO 9613-2 (feuillage, variante), Haupert, Sèbe et Sueur 2023
(perte de la forêt, proportionnelle à la fréquence et à la distance).
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

A0 = 0.018  # dB/kHz/m, Haupert, Sèbe et Sueur 2023
P0 = 20e-6
BANDES = {"tir": (50.0, 2000.0), "cri": (300.0, 5300.0)}
DUREE_TIR_S = 0.02
# ISO 9613-2, feuillage dense : dB/m par bande d'octave, 200 m de trajet au plus
OCTAVES = np.array([63, 125, 250, 500, 1000, 2000, 4000, 8000.0])
FEUILLAGE = np.array([0.02, 0.03, 0.04, 0.05, 0.06, 0.08, 0.09, 0.12])


@dataclass(frozen=True)
class Hypotheses:
    """Centre du tableau du protocole ; `source_db` est un pic à 1 m pour un tir, un niveau moyen
    sur 500 ms à 1 m pour un cri."""

    source_db: float
    perte_fixe_db: float
    a0: float = A0
    duree_ms: float = 0.5  # phase positive de l'onde, tir seulement
    micro_db: float = 0.0  # décalage du fond en dB SPL
    temperature: float = 27.0
    humidite: float = 85.0
    feuillage_iso: bool = False


def absorption_air(f, temperature: float = 20.0, humidite: float = 70.0, pression_kpa=101.325):
    """Absorption de l'air en dB/m, ISO 9613-1."""
    f, t, t0 = np.asarray(f, float), temperature + 273.15, 293.15
    pr = pression_kpa / 101.325
    h = humidite * 10 ** (-6.8346 * (273.16 / t) ** 1.261 + 4.6151) / pr
    fo = pr * (24 + 4.04e4 * h * (0.02 + h) / (0.391 + h))
    fn = pr * (t / t0) ** -0.5 * (9 + 280 * h * np.exp(-4.170 * ((t / t0) ** (-1 / 3) - 1)))
    o2 = 0.01275 * np.exp(-2239.1 / t) / (fo + f**2 / fo)
    n2 = 0.1068 * np.exp(-3352.0 / t) / (fn + f**2 / fn)
    return 8.686 * f**2 * (1.84e-11 / pr * (t / t0) ** 0.5 + (t / t0) ** -2.5 * (o2 + n2))


def perte_foret(f, d, h: Hypotheses):
    """Perte de la forêt en dB, tableau distances × fréquences."""
    f, d = np.asarray(f, float), np.atleast_1d(np.asarray(d, float))[:, None]
    if h.feuillage_iso:
        return np.interp(np.log2(np.maximum(f, 1)), np.log2(OCTAVES), FEUILLAGE) * np.minimum(
            d, 200
        )
    return h.a0 * f / 1000 * d


def spectre_friedlander(f, duree_ms: float):
    """Densité d'énergie (relative) de l'onde (1 − t/T) exp(−t/T)."""
    w = 2 * np.pi * np.asarray(f, float) * duree_ms / 1000
    return w**2 / (1 + w**2) ** 2


def niveau_tir_1m(pic_db: float, duree_ms: float, bande=BANDES["tir"]) -> float:
    """Niveau moyen sur 20 ms dans la bande, à 1 m. Énergie totale de l'onde : P² T / 4."""
    f = np.arange(5.0, 60_000.0, 10.0)
    s = spectre_friedlander(f, duree_ms)
    part = s[(f >= bande[0]) & (f <= bande[1])].sum() / s.sum()
    return pic_db + 10 * np.log10(duree_ms / 1000 / 4 / DUREE_TIR_S * part)


def niveau_recu(d, h: Hypotheses, genre: str, spectre: tuple | None = None) -> np.ndarray:
    """Niveau reçu (dB SPL) dans la bande à chaque distance. `spectre` : (fréquences, énergie) de
    la source dans la bande, obligatoire pour un cri."""
    d = np.atleast_1d(np.asarray(d, float))
    if genre == "tir":
        f = np.arange(BANDES["tir"][0], BANDES["tir"][1] + 1, 10.0)
        s, source = spectre_friedlander(f, h.duree_ms), niveau_tir_1m(h.source_db, h.duree_ms)
    else:
        (f, s), source = spectre, h.source_db
    air = absorption_air(f, h.temperature, h.humidite) * d[:, None]
    reste = (s * 10 ** (-(air + perte_foret(f, d, h)) / 10)).sum(axis=1) / s.sum()
    return source - 20 * np.log10(d) - h.perte_fixe_db + 10 * np.log10(np.maximum(reste, 1e-300))


def force_filtre(d, h: Hypotheses, genre: str) -> np.ndarray:
    """k (dB/kHz) du filtre droit le plus proche de la perte réelle dans la bande (moindres
    carrés, droite avec ordonnée libre : un décalage égal partout ne change pas le timbre)."""
    f = np.linspace(*BANDES[genre], 60)
    d = np.atleast_1d(np.asarray(d, float))
    a = absorption_air(f, h.temperature, h.humidite) * d[:, None] + perte_foret(f, d, h)
    x = f / 1000 - f.mean() / 1000
    return (a * x).sum(axis=1) / (x**2).sum()


def filtrer(x: np.ndarray, sr: int, k: float) -> np.ndarray:
    """Retire k dB par kHz, sans décaler le son dans le temps."""
    n = len(x) + sr // 10
    g = 10 ** (-k * np.fft.rfftfreq(n, 1 / sr) / 1000 / 20)
    return np.fft.irfft(np.fft.rfft(x, n) * g, n)[: len(x)].astype(np.float32)


def fond_spl(db_fichier, gain_db: float, sensibilite_db: float = 12.0, gain_ref_db: float = 18.0):
    """Puissance moyenne d'un fichier (dB, 0 = carré moyen de 1) -> dB SPL. 0 dB FS est une
    sinusoïde pleine échelle (carré moyen de 1/2) ; 1 Pa vaut 94 dB SPL."""
    return np.asarray(db_fichier) + 3.01 - (sensibilite_db + gain_db - gain_ref_db) + 93.98


def interpoler(table: np.ndarray, ks, niveaux, k, r):
    """Part retrouvée (table k × niveau) interpolée en (k, r), bornée aux bords de la grille."""
    ks, niveaux = np.asarray(ks, float), np.asarray(niveaux, float)
    k, r = np.clip(k, ks[0], ks[-1]), np.clip(r, niveaux[0], niveaux[-1])
    i = np.clip(np.searchsorted(ks, k, "right") - 1, 0, len(ks) - 2)
    j = np.clip(np.searchsorted(niveaux, r, "right") - 1, 0, len(niveaux) - 2)
    u = (k - ks[i]) / (ks[i + 1] - ks[i])
    v = (r - niveaux[j]) / (niveaux[j + 1] - niveaux[j])
    bas = table[i, j] * (1 - v) + table[i, j + 1] * v
    haut = table[i + 1, j] * (1 - v) + table[i + 1, j + 1] * v
    return bas * (1 - u) + haut * u


def distance_pour(d: np.ndarray, part: np.ndarray, cible: float) -> float:
    """Plus grande distance où la part vaut encore `cible` (interpolée en log) ; 0 si elle ne
    l'atteint nulle part, infini si elle l'atteint encore au bout."""
    ok = np.flatnonzero(part >= cible)
    if not len(ok):
        return 0.0
    i = ok[-1]
    if i == len(d) - 1:
        return np.inf
    v = (part[i] - cible) / (part[i] - part[i + 1])
    return float(np.exp(np.log(d[i]) + v * np.log(d[i + 1] / d[i])))


def portee_efficace(d: np.ndarray, part: np.ndarray) -> float:
    """Rayon du cercle où tout serait retrouvé et qui donnerait autant de sons que `part(d)`, pour
    des sources réparties au hasard ; avant la première distance, la part est supposée constante."""
    x, p = np.append(0.0, d), np.append(part[0], part)
    return float(np.sqrt(np.sum((p[1:] * x[1:] + p[:-1] * x[:-1]) * np.diff(x))))
