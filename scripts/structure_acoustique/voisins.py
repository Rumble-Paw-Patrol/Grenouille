"""Plus proches voisins des fenêtres, en cosinus dans l'espace d'origine (point 2 de l'étude).

- `categories` : ce qu'une fenêtre partage avec une autre, du plus proche au plus lointain
  (même enregistrement, même jour au même point, même point, même campagne, même site, autre
  site). Une paire n'est que dans une catégorie, la plus étroite.
- `neighbour_shares` : pour chaque fenêtre, part de ses k plus proches voisines dans chaque
  catégorie, et part de cette catégorie parmi toutes les candidates (ce que donnerait le hasard).
  Les candidates trop proches peuvent être écartées (`skip`) : on retire ainsi le même
  enregistrement, puis le même point, pour voir quel niveau attire encore.
- `point_means` et `weighted_interval` : moyenne par point d'écoute, puis moyenne où chaque
  campagne pèse autant et chaque point autant dans sa campagne ; intervalle par tirage avec
  remise des points dans chaque campagne.
- `rain_contest` : le cas d'école de la pluie.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

CATEGORIES = ("enregistrement", "jour", "point", "campagne", "site", "autre_site")


def unit(X: np.ndarray) -> np.ndarray:
    X = np.asarray(X, dtype=np.float32)
    return X / np.maximum(np.linalg.norm(X, axis=1, keepdims=True), 1e-12)


def _codes(values) -> np.ndarray:
    return pd.factorize(pd.Series(np.asarray(values).astype(str)))[0]


def keys_of(frame: pd.DataFrame) -> np.ndarray:
    """(fenêtres, 5) : codes de l'enregistrement, du jour au point, du point, de la campagne et
    du site, dans l'ordre de `CATEGORIES`."""
    day = frame["point"].astype(str) + "|" + frame["jour"].astype(str)
    columns = (frame["recording_id"], day, frame["point"], frame["campagne"], frame["site"])
    return np.stack([_codes(c) for c in columns], axis=1)


def categories(query: np.ndarray, base: np.ndarray) -> np.ndarray:
    """(requêtes, candidates) : indice dans `CATEGORIES` du niveau le plus étroit partagé."""
    out = np.full((len(query), len(base)), len(CATEGORIES) - 1, dtype=np.int8)
    for level in reversed(range(query.shape[1])):  # du site à l'enregistrement : l'étroit gagne
        out[query[:, level][:, None] == base[:, level][None, :]] = level
    return out


def neighbour_shares(
    X: np.ndarray, keys: np.ndarray, ks: tuple[int, ...], skip: int = 0, batch: int = 1000
) -> dict[str, np.ndarray]:
    """Parts des catégories parmi les k plus proches voisines de chaque fenêtre.

    `skip` : nombre de catégories écartées des candidates, en partant de la plus étroite (1 : le
    même enregistrement ; 3 : tout le même point). La fenêtre elle-même n'est jamais candidate.
    Renvoie `k<k>` (fenêtres, catégories) pour chaque k, et `hasard` (fenêtres, catégories) :
    la part de chaque catégorie parmi les candidates.
    """
    X = unit(X)
    n, c = len(X), len(CATEGORIES)
    top = max(ks)
    out = {f"k{k}": np.zeros((n, c), dtype=np.float32) for k in ks}
    out["hasard"] = np.zeros((n, c), dtype=np.float32)
    for start in range(0, n, batch):
        rows = np.arange(start, min(start + batch, n))
        sim = X[rows] @ X.T
        cat = categories(keys[rows], keys)
        banned = cat < skip
        banned[np.arange(len(rows)), rows] = True
        sim[banned] = -np.inf
        near = np.argpartition(-sim, top - 1, axis=1)[:, :top]
        order = np.argsort(-np.take_along_axis(sim, near, axis=1), axis=1, kind="stable")
        near_cat = np.take_along_axis(cat, np.take_along_axis(near, order, axis=1), axis=1)
        allowed = (~banned).sum(axis=1)
        for j in range(c):
            out["hasard"][rows, j] = ((cat == j) & ~banned).sum(axis=1) / allowed
            for k in ks:
                out[f"k{k}"][rows, j] = (near_cat[:, :k] == j).mean(axis=1)
    return out


def point_means(values: np.ndarray, point: np.ndarray, campaign: np.ndarray) -> pd.DataFrame:
    """Moyenne des colonnes de `values` par point d'écoute, avec sa campagne."""
    frame = pd.DataFrame(np.asarray(values, dtype=np.float64))
    frame["campagne"], frame["point"] = np.asarray(campaign), np.asarray(point)
    return frame.groupby(["campagne", "point"], sort=True).mean()


def weighted_interval(
    means: pd.DataFrame, n_draws: int = 1000, seed: int = 0, level: float = 0.95
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Estimation, bas, haut et tirages : chaque campagne pèse autant, chaque point autant dans
    la sienne ; tirage avec remise des points dans chaque campagne (campagnes fixes)."""
    V = means.to_numpy()
    campaign = means.index.get_level_values("campagne").to_numpy()
    groups = [np.flatnonzero(campaign == c) for c in np.unique(campaign)]
    estimate = np.mean([V[g].mean(axis=0) for g in groups], axis=0)
    rng = np.random.default_rng(seed)
    draws = np.empty((n_draws, V.shape[1]))
    for i in range(n_draws):
        draws[i] = np.mean([V[rng.choice(g, len(g))].mean(axis=0) for g in groups], axis=0)
    lo, hi = np.quantile(draws, [(1 - level) / 2, (1 + level) / 2], axis=0)
    return estimate, lo, hi, draws


def rain_contest(
    X: np.ndarray,
    rows_of: dict[str, np.ndarray],
    pairs: pd.DataFrame,
    pool: pd.DataFrame,
    same_tranche: bool = False,
) -> pd.DataFrame:
    """Un enregistrement `q` ressemble-t-il plus à `a` (même point) qu'à ceux de `pool` pris sur
    un autre site ?

    La ressemblance de deux enregistrements est le cosinus moyen de leurs fenêtres (4 × 4
    paires) ; `a` et chaque concurrent ont donc le même nombre d'essais. `pairs` : q, a, site,
    tranche. `pool` : recording_id, site, tranche. `same_tranche` : concurrents de la même
    tranche horaire seulement. Chaque autre site pèse autant.
    Renvoie par paire `cos_point` (q, a), `cos_ailleurs` (moyenne des concurrents) et `gagne`
    (probabilité que `a` soit plus proche qu'un concurrent pris au hasard ; égalité = ½).
    """
    X = unit(X)
    pool = pool.reset_index(drop=True)
    centre = np.stack([X[rows_of[r]].mean(axis=0) for r in pool["recording_id"]])
    site, tranche = pool["site"].to_numpy(), pool["tranche"].to_numpy()
    rows = []
    for p in pairs.itertuples():
        q = X[rows_of[p.q]].mean(axis=0)  # produit des moyennes = moyenne des 16 cosinus
        here = float(q @ X[rows_of[p.a]].mean(axis=0))
        keep = site != p.site
        if same_tranche:
            keep &= tranche == p.tranche
        if not keep.any():
            rows.append((here, np.nan, np.nan))
            continue
        there = centre[keep] @ q
        win = (here > there) + 0.5 * (here == there)
        by_site = pd.DataFrame({"s": site[keep], "cos": there, "win": win}).groupby("s").mean()
        rows.append((here, float(by_site["cos"].mean()), float(by_site["win"].mean())))
    return pd.DataFrame(rows, columns=["cos_point", "cos_ailleurs", "gagne"], index=pairs.index)
