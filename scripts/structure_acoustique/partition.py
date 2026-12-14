"""Partition emboîtée de la variance des embeddings (point 1 de l'étude).

Trois mesures, toutes sur des embeddings ramenés à la norme 1, comme `kit.heads.cluster.
variance_partition` :

- `nested_sums_of_squares` : la décomposition exacte des sommes de carrés de
  `variance_partition`, étendue à un nombre quelconque de niveaux emboîtés. Elle surestime les
  niveaux fins : la moyenne d'un groupe de n fenêtres garde 1/n de la variance d'en dessous.
- `point_statistics` puis `components` : les composantes de variance, estimées par les écarts
  entre paires de fenêtres. La moitié de l'écart quadratique moyen entre deux fenêtres qui
  partagent le niveau k sans partager le niveau k + 1 vaut la somme des composantes des niveaux
  plus fins que k ; les différences de proche en proche donnent une composante par niveau, sans
  biais de taille de groupe (estimateur des moments d'un modèle emboîté à effets aléatoires,
  Searle, Casella et McCulloch, 1992, chap. 4). Chaque campagne pèse autant, et chaque point
  autant dans sa campagne.
- `factor_share` : part de la variance expliquée par un facteur croisé (heure, pluie), sur les
  embeddings tels quels puis après centrage par point.

`bootstrap` et `leave_one_campaign_out` rejouent `components` et `factor_share` à partir des
seules statistiques par point : tirage avec remise des points dans chaque campagne.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

LEVELS = ("campagne", "point", "jour", "enregistrement", "fenetre")


def l2_normalize(X: np.ndarray) -> np.ndarray:
    X = np.asarray(X, dtype=np.float64)
    return X / np.maximum(np.linalg.norm(X, axis=1, keepdims=True), 1e-12)


def _codes(*keys: np.ndarray) -> np.ndarray:
    """Un entier par combinaison distincte des clés (groupe emboîté)."""
    frame = pd.DataFrame({i: np.asarray(k).astype(str) for i, k in enumerate(keys)})
    return frame.groupby(list(frame.columns), sort=True).ngroup().to_numpy()


def _sums(X: np.ndarray, codes: np.ndarray, n: int) -> tuple[np.ndarray, np.ndarray]:
    """Effectif et somme des lignes de X par groupe."""
    counts = np.bincount(codes, minlength=n).astype(np.float64)
    S = np.zeros((n, X.shape[1]))
    np.add.at(S, codes, X)
    return counts, S


def nested_sums_of_squares(
    X: np.ndarray, levels: dict[str, np.ndarray], normalize: bool = True
) -> dict[str, float]:
    """Parts de la somme des carrés totale entre les groupes de chaque niveau, dans leur parent.

    `levels` : du plus grossier au plus fin (ex. campagne, point, jour, enregistrement) ; le
    reste est la part « dans le dernier niveau ». Les parts font 1. Avec site et micro, ce sont
    exactement `share_site`, `share_mic` et `share_within` de `variance_partition`.
    `normalize=False` : embeddings pris tels quels (tests sur des données simulées).
    """
    X = l2_normalize(X) if normalize else np.asarray(X, dtype=np.float64)
    total = float(((X - X.mean(axis=0)) ** 2).sum())
    q = float((X**2).sum())
    out, within_parent, keys = {}, total, []
    for name, values in levels.items():
        keys.append(values)
        codes = _codes(*keys)
        counts, S = _sums(X, codes, codes.max() + 1)
        within = q - float(((S**2).sum(axis=1) / counts).sum())
        out[f"part_{name}"] = (within_parent - within) / total
        within_parent = within
    out["part_reste"] = within_parent / total
    return out


@dataclass
class PointStats:
    """Ce que `components` et `factor_share` lisent, une ligne par point d'écoute.

    Poids d'une fenêtre dans son point : 1 / (fenêtres du point). `mean` (points, dim) et `q`
    (moyenne des normes au carré) ; `pair` et `mass` (points, 3) : demi-somme pondérée des
    écarts quadratiques entre paires, et somme des carrés des poids, des groupes jour,
    enregistrement et fenêtre du point ; `factor_w` (points, modalités) et `factor_s`
    (points, modalités, dim) : poids et somme pondérée par modalité de chaque facteur.
    """

    points: np.ndarray
    campaigns: np.ndarray
    n: np.ndarray
    mean: np.ndarray
    q: np.ndarray
    pair: np.ndarray
    mass: np.ndarray
    factors: dict[str, tuple[np.ndarray, np.ndarray, np.ndarray]]


def point_statistics(
    X: np.ndarray,
    campaign: np.ndarray,
    point: np.ndarray,
    day: np.ndarray,
    recording: np.ndarray,
    factors: dict[str, np.ndarray] | None = None,
    normalize: bool = True,
) -> PointStats:
    """Statistiques par point d'écoute des embeddings normés (voir `PointStats`)."""
    X = l2_normalize(X) if normalize else np.asarray(X, dtype=np.float64)
    point = np.asarray(point).astype(str)
    names, p = np.unique(point, return_inverse=True)
    n_points = len(names)
    n, S = _sums(X, p, n_points)
    w = 1.0 / n[p]  # poids d'une fenêtre : chaque point pèse 1
    sq = (X**2).sum(axis=1)
    pair = np.zeros((n_points, 3))
    mass = np.zeros((n_points, 3))
    for j, keys in enumerate(((point, day), (point, day, recording))):
        codes = _codes(*keys)
        k = codes.max() + 1
        W = np.bincount(codes, weights=w, minlength=k)
        Sg = np.zeros((k, X.shape[1]))
        np.add.at(Sg, codes, X * w[:, None])
        Q = np.bincount(codes, weights=w * sq, minlength=k)
        owner = np.zeros(k, dtype=int)
        owner[codes] = p
        pair[:, j] = np.bincount(owner, weights=W * Q - (Sg**2).sum(axis=1), minlength=n_points)
        mass[:, j] = np.bincount(owner, weights=W**2, minlength=n_points)
    mass[:, 2] = np.bincount(p, weights=w**2, minlength=n_points)  # fenêtre : pair = 0
    first = pd.Series(np.asarray(campaign).astype(str)).groupby(p).first()
    out_factors = {}
    for name, values in (factors or {}).items():
        levels, f = np.unique(np.asarray(values).astype(str), return_inverse=True)
        cell = p * len(levels) + f
        fw = np.bincount(cell, weights=w, minlength=n_points * len(levels))
        fs = np.zeros((n_points * len(levels), X.shape[1]))
        np.add.at(fs, cell, X * w[:, None])
        out_factors[name] = (
            levels,
            fw.reshape(n_points, len(levels)),
            fs.reshape(n_points, len(levels), X.shape[1]),
        )
    return PointStats(
        points=names,
        campaigns=first.to_numpy(),
        n=n,
        mean=S / n[:, None],
        q=np.bincount(p, weights=w * sq, minlength=n_points),
        pair=pair,
        mass=mass,
        factors=out_factors,
    )


def _point_weights(stats: PointStats, multiplicity: np.ndarray | None) -> np.ndarray:
    """Poids u de chaque point : chaque campagne pèse 1, partagé entre ses points tirés."""
    m = np.ones(len(stats.points)) if multiplicity is None else np.asarray(multiplicity, float)
    total = pd.Series(m).groupby(stats.campaigns).transform("sum").to_numpy()
    return np.divide(m, total, out=np.zeros_like(m), where=total > 0)


def components(stats: PointStats, multiplicity: np.ndarray | None = None) -> dict[str, float]:
    """Composantes de variance par niveau et leurs parts (`part_<niveau>`, somme 1).

    `multiplicity` : nombre de fois que chaque point est tiré (tirage avec remise) ; un point
    tiré deux fois pèse double et n'est jamais comparé à lui-même.
    Renvoie aussi `total` (variance entre deux fenêtres de campagnes différentes) et
    `ecart_<niveau>` : la moitié de l'écart quadratique moyen entre deux fenêtres qui partagent
    ce niveau sans partager le suivant.
    """
    u = _point_weights(stats, multiplicity)
    # Demi-somme des écarts entre paires (P) et somme des carrés des poids (M), par niveau.
    camp, c = np.unique(stats.campaigns, return_inverse=True)
    W_c = np.bincount(c, weights=u, minlength=len(camp))
    S_c = np.zeros((len(camp), stats.mean.shape[1]))
    np.add.at(S_c, c, stats.mean * u[:, None])
    Q_c = np.bincount(c, weights=u * stats.q, minlength=len(camp))
    P = {
        "tout": W_c.sum() * Q_c.sum() - float((S_c.sum(axis=0) ** 2).sum()),
        "campagne": float((W_c * Q_c - (S_c**2).sum(axis=1)).sum()),
        "point": float((u**2 * (stats.q - (stats.mean**2).sum(axis=1))).sum()),
        "jour": float((u**2 * stats.pair[:, 0]).sum()),
        "enregistrement": float((u**2 * stats.pair[:, 1]).sum()),
        "fenetre": 0.0,
    }
    M = {
        "tout": W_c.sum() ** 2,
        "campagne": float((W_c**2).sum()),
        "point": float((u**2).sum()),
        "jour": float((u**2 * stats.mass[:, 0]).sum()),
        "enregistrement": float((u**2 * stats.mass[:, 1]).sum()),
        "fenetre": float((u**2 * stats.mass[:, 2]).sum()),
    }
    order = ("tout", *LEVELS)
    gap = {}  # niveau partagé -> demi-écart quadratique moyen des paires qui s'y séparent
    for shared, split in zip(order[:-1], order[1:], strict=True):
        den = M[shared] - M[split]
        gap[split] = (P[shared] - P[split]) / den if den > 0 else float("nan")
    out = {"total": gap["campagne"]}
    finer = 0.0
    for level in reversed(LEVELS):
        out[f"composante_{level}"] = gap[level] - finer
        finer = gap[level]
    for level in LEVELS:
        out[f"part_{level}"] = out[f"composante_{level}"] / out["total"]
        out[f"ecart_{level}"] = gap[level]
    return out


def factor_share(
    stats: PointStats, factor: str, multiplicity: np.ndarray | None = None
) -> dict[str, float]:
    """Part de la variance expliquée par un facteur croisé avec les points (η²).

    `brute` : somme des carrés entre modalités / somme des carrés totale. `dans_point` : la même
    après centrage de chaque point sur sa moyenne (ce que le facteur explique à point égal).
    Chaque campagne pèse autant, chaque point autant dans sa campagne.
    """
    u = _point_weights(stats, multiplicity)
    _levels, fw, fs = stats.factors[factor]
    grand = (u[:, None] * stats.mean).sum(axis=0) / u.sum()
    total = float((u * stats.q).sum() - u.sum() * (grand**2).sum())
    W_f = (u[:, None] * fw).sum(axis=0)
    S_f = (u[:, None, None] * fs).sum(axis=0)
    seen = W_f > 0
    between = float(((S_f[seen] ** 2).sum(axis=1) / W_f[seen]).sum() - u.sum() * (grand**2).sum())
    centred = fs - fw[:, :, None] * stats.mean[:, None, :]  # sommes après centrage par point
    C_f = (u[:, None, None] * centred).sum(axis=0)
    total_in = float((u * (stats.q - (stats.mean**2).sum(axis=1))).sum())
    between_in = float(((C_f[seen] ** 2).sum(axis=1) / W_f[seen]).sum())
    return {"brute": between / total, "dans_point": between_in / total_in}


def bootstrap(
    stats: PointStats, n_draws: int = 1000, seed: int = 0, factors: tuple[str, ...] = ()
) -> pd.DataFrame:
    """Tirage avec remise des points dans chaque campagne : une ligne par tirage, les colonnes
    de `components` et, par facteur, `<facteur>_brute` et `<facteur>_dans_point`."""
    rng = np.random.default_rng(seed)
    groups = [np.flatnonzero(stats.campaigns == c) for c in np.unique(stats.campaigns)]
    rows = []
    for _ in range(n_draws):
        m = np.zeros(len(stats.points))
        for members in groups:
            np.add.at(m, rng.choice(members, len(members), replace=True), 1)
        row = components(stats, m)
        for f in factors:
            row |= {f"{f}_{k}": v for k, v in factor_share(stats, f, m).items()}
        rows.append(row)
    return pd.DataFrame(rows)


def leave_one_campaign_out(stats: PointStats) -> pd.DataFrame:
    """`components` sans chaque campagne à tour de rôle : ce que les parts doivent à une seule."""
    rows = []
    for c in np.unique(stats.campaigns):
        rows.append({"sans": c, **components(stats, (stats.campaigns != c).astype(float))})
    return pd.DataFrame(rows)


def interval(draws: pd.Series, level: float = 0.95) -> tuple[float, float]:
    """Intervalle par quantiles des tirages."""
    lo, hi = np.nanquantile(draws.to_numpy(), [(1 - level) / 2, (1 + level) / 2])
    return float(lo), float(hi)
