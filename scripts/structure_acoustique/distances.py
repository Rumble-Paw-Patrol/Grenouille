"""Distance à l'entraînement (point 7 de l'étude) : calculs, sans lecture de la base.

La distance d'une fenêtre à un ensemble est 1 − cosinus avec sa plus proche voisine de cet ensemble
(k = 1), ou la moyenne sur ses k plus proches. 0 : la même ambiance ; plus c'est grand, plus la
fenêtre est étrangère à ce que l'ensemble contient.
"""

from __future__ import annotations

import numpy as np
import pandas as pd


def unitaires(X: np.ndarray) -> np.ndarray:
    X = np.asarray(X, dtype=np.float32)
    return X / np.maximum(np.linalg.norm(X, axis=1, keepdims=True), 1e-12)


def distances(
    requetes: np.ndarray,
    reference: np.ndarray,
    k: int = 1,
    groupe_requetes: np.ndarray | None = None,
    groupe_reference: np.ndarray | None = None,
    lot: int = 2048,
) -> np.ndarray:
    """1 − cosinus moyen avec les `k` plus proches voisines dans `reference` (lignes de norme 1).

    Avec des groupes (le point d'écoute), les voisines du même groupe que la requête sont écartées.
    NaN si moins de `k` voisines restent."""
    out = np.empty(len(requetes))
    for i in range(0, len(requetes), lot):
        sim = requetes[i : i + lot] @ reference.T
        if groupe_requetes is not None:
            sim[groupe_requetes[i : i + lot, None] == groupe_reference[None, :]] = -np.inf
        haut = np.partition(sim, sim.shape[1] - k, axis=1)[:, -k:]
        m = haut.mean(axis=1)
        out[i : i + lot] = np.where(np.isfinite(m), 1 - m, np.nan)
    return out


def quantile_pondere(x: np.ndarray, q, w: np.ndarray) -> np.ndarray:
    """Quantiles d'une distribution pondérée (inverse de la fonction de répartition)."""
    ordre = np.argsort(x, kind="stable")
    cumul = np.cumsum(np.asarray(w, dtype=float)[ordre])
    rang = np.searchsorted(cumul, np.atleast_1d(q) * cumul[-1], side="left")
    return np.asarray(x)[ordre][np.minimum(rang, len(x) - 1)]


def plus_loin(a: np.ndarray, wa: np.ndarray, b: np.ndarray, wb: np.ndarray) -> float:
    """Probabilité qu'un tirage pondéré de `a` soit plus grand qu'un tirage pondéré de `b` (une
    égalité compte pour moitié). 0,5 : les deux ensembles sont aussi loin l'un que l'autre."""
    ordre = np.argsort(b, kind="stable")
    tri, cumul = np.asarray(b)[ordre], np.concatenate([[0.0], np.cumsum(np.asarray(wb)[ordre])])
    sous = cumul[np.searchsorted(tri, a, side="left")]
    egal = cumul[np.searchsorted(tri, a, side="right")] - sous
    return float(np.average((sous + egal / 2) / cumul[-1], weights=wa))


def poids_corpus(echantillon: pd.DataFrame, corpus: pd.DataFrame, cles: list[str]) -> pd.Series:
    """Poids de chaque enregistrement de l'échantillon : combien d'enregistrements du corpus il
    représente. Une cellule est une combinaison de `cles` (point, mois, tranche) ; ses
    enregistrements tirés se partagent son effectif. Une cellule du corpus sans aucun tirage est
    perdue : sa part est donnée par `poids_perdu` (attribut de la série)."""
    n_corpus = corpus.groupby(cles).size()
    n_tires = echantillon.groupby(cles).size()
    ratio = (n_corpus / n_tires.reindex(n_corpus.index)).dropna()
    cle = pd.MultiIndex.from_frame(echantillon[cles]) if len(cles) > 1 else echantillon[cles[0]]
    poids = pd.Series(ratio.reindex(cle).to_numpy(), index=echantillon.index)
    poids.attrs["poids_perdu"] = float(1 - n_corpus[ratio.index].sum() / n_corpus.sum())
    return poids


def tirages_par_point(points: np.ndarray, n: int, rng: np.random.Generator):
    """`n` tirages avec remise des points : pour chacun, le nombre de fois où chaque ligne compte
    (0 si son point n'est pas tiré). Multiplier les poids par ce nombre refait la mesure."""
    noms, codes = np.unique(np.asarray(points).astype(str), return_inverse=True)
    for _ in range(n):
        yield np.bincount(rng.integers(0, len(noms), len(noms)), minlength=len(noms))[codes]
