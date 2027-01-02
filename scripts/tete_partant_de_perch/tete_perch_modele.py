"""La logistique de cette étude : pénalité sur les poids de l'embedding seulement, et une colonne
libre (le logit de Perch, ou sa direction) dont le coefficient ne peut pas être négatif.

    minimise  Σ sᵢ·log(1 + exp(−tᵢ·fᵢ)) + ‖w‖² / (2C) + a² / (2·PRIOR_A²),  f = Z·w + a·libre + b

Sans colonne libre : la logistique L2 de scikit-learn, même sens de C. C = 0 : w nul. L'espace est
tourné sur ses axes principaux, où la courbure est presque diagonale : toute la grille de C se
calcule alors en quelques dizaines d'itérations.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy.optimize import minimize
from scipy.special import expit

GRILLE = (1e-7, 1e-6, 1e-5, 1e-4, 1e-3, 1e-2, 1e-1, 1.0)
PRIOR_A = 10.0  # écart-type a priori de `a`, la colonne libre étant réduite


def poids_egaux(jeu: np.ndarray, y: np.ndarray) -> np.ndarray:
    """Chaque jeu pèse autant dans sa classe, et les deux classes autant ; somme = effectif."""
    y = np.asarray(y).astype(int)
    _, cellule = np.unique([f"{c}|{j}" for c, j in zip(y, jeu, strict=True)], return_inverse=True)
    s = 1.0 / np.bincount(cellule)[cellule]
    return _equilibrer(s, y)


def poids_classes(y: np.ndarray) -> np.ndarray:
    """`class_weight="balanced"` de scikit-learn."""
    return _equilibrer(np.ones(len(y)), np.asarray(y).astype(int))


def _equilibrer(s: np.ndarray, y: np.ndarray) -> np.ndarray:
    total = np.bincount(y, weights=s, minlength=2)
    if (total == 0).any():
        raise ValueError("les deux classes sont nécessaires pour apprendre")
    return s / total[y] * len(y) / 2.0


def moments(X: np.ndarray, poids: np.ndarray | None = None) -> tuple[np.ndarray, np.ndarray]:
    """(moyenne, écart-type) par colonne ; une colonne constante garde un écart-type de 1."""
    X = np.asarray(X, dtype=np.float32)
    p = np.ones(len(X)) if poids is None else np.asarray(poids, dtype=np.float64)
    p = (p / p.sum()).astype(np.float32)
    m = p @ X
    e = np.sqrt(np.maximum(p @ (X - m) ** 2, 0.0))
    return m, np.where(e > 1e-12, e, 1.0).astype(np.float32)


@dataclass
class Repere:
    """Centrage, réduction et rotation de l'embedding."""

    moyenne: np.ndarray
    echelle: np.ndarray
    axes: np.ndarray  # (d, r), colonnes orthonormées

    def __call__(self, X: np.ndarray) -> np.ndarray:
        return ((np.asarray(X, dtype=np.float32) - self.moyenne) / self.echelle) @ self.axes


def repere(
    X: np.ndarray, moyenne: np.ndarray, echelle: np.ndarray, axes: np.ndarray | None = None
) -> Repere:
    """Axes principaux de `X` réduit. Moins de lignes que de colonnes : l'espace des lignes suffit
    (w optimal y est toujours). `axes` : rotation complète déjà calculée (`rotation`) ; la pénalité
    ne change pas par rotation, le résultat non plus."""
    Z = (np.asarray(X, dtype=np.float32) - moyenne) / echelle
    if axes is None and Z.shape[0] < Z.shape[1]:
        val, U = np.linalg.eigh((Z @ Z.T).astype(np.float64))
        garde = val > val[-1] * 1e-10
        axes = Z.T @ (U[:, garde] / np.sqrt(val[garde])).astype(np.float32)
    elif axes is None:
        axes = np.linalg.eigh(Z.T @ Z)[1]
    return Repere(moyenne, echelle, axes)


def rotation(X: np.ndarray) -> np.ndarray:
    """Rotation complète (d, d) sur les axes principaux de `X` réduit, en 32 bits. Elle ne sert
    qu'à la vitesse : calculée une fois par projet, sans étiquette, elle ne change aucun score."""
    m, e = moments(X)
    S = np.zeros((X.shape[1],) * 2, dtype=np.float32)
    for a in range(0, len(X), 4000):
        Z = (X[a : a + 4000] - m) / e
        S += Z.T @ Z
    return np.linalg.eigh(S)[1]


@dataclass
class Tete:
    w: np.ndarray  # dans le repère
    a: float
    b: float

    def score(self, R: np.ndarray, libre: np.ndarray | None = None) -> np.ndarray:
        s = R @ self.w.astype(np.float32) + self.b
        return s.astype(np.float64) + (0.0 if libre is None else self.a * libre)


def ajuster(
    R: np.ndarray, y: np.ndarray, poids: np.ndarray, C: float, libre: np.ndarray | None = None
) -> Tete:
    """`R` : embedding dans le repère ; `libre` : colonne non pénalisée, déjà réduite. Les poids se
    somment à l'effectif, comme dans scikit-learn."""
    y = np.asarray(y).astype(int)
    t, n = 2.0 * y - 1.0, len(y)
    u = np.zeros(n) if libre is None else np.asarray(libre, dtype=np.float64)
    R = np.asarray(R, dtype=np.float32)
    r = R.shape[1] if C > 0 else 0
    # courbure par axe : préconditionnement diagonal
    D = np.sqrt(1.0 / C + 0.2 * (poids.astype(np.float32) @ R**2)) if r else np.zeros(0)
    da, db = np.sqrt(PRIOR_A**-2 + 0.2 * float(poids @ u**2)), np.sqrt(0.2 * poids.sum())

    def objectif(p: np.ndarray) -> tuple[float, np.ndarray]:
        w, a, b = p[:r] / D, p[r] / da, p[r + 1] / db
        f = a * u + b
        if r:
            f = f + R @ w.astype(np.float32)
        marge = t * f
        g = -poids * t * expit(-marge)
        perte = float(poids @ np.logaddexp(0.0, -marge)) + 0.5 * (a / PRIOR_A) ** 2
        ga = (float(g @ u) + a / PRIOR_A**2) / da if libre is not None else 0.0
        if not r:
            return perte, np.array([ga, g.sum() / db])
        gw = (g.astype(np.float32) @ R + w / C) / D
        return perte + 0.5 * float(w @ w) / C, np.concatenate([gw, [ga, g.sum() / db]])

    bornes = [(None, None)] * r + [(0.0, None if libre is not None else 0.0), (None, None)]
    res = minimize(objectif, np.zeros(r + 2), jac=True, method="L-BFGS-B", bounds=bornes,
                   options={"maxiter": 500, "ftol": 1e-10, "gtol": 1e-4})  # fmt: skip
    w = res.x[:r] / D if r else np.zeros(R.shape[1])
    return Tete(w, float(res.x[r] / da), float(res.x[r + 1] / db))


def perte_logistique(y: np.ndarray, logit: np.ndarray) -> float:
    """Perte logistique moyenne, les deux classes pesant autant (0,69 : aucune information)."""
    y = np.asarray(y).astype(int)
    p = poids_classes(y)
    return float(p @ np.logaddexp(0.0, -(2.0 * y - 1.0) * logit) / p.sum())
