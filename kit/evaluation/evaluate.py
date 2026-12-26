"""Évaluation (§6) : folds groupés, AP, rappel à précision fixée, bootstrap, Wilson.

Règle (§13.7) : toute évaluation passe par ici avec des groupes explicites ; un découpage
aléatoire est une erreur. Métriques rejetées : exactitude, F1 au seuil 0,5, kappa.
"""

from __future__ import annotations

import re
import warnings
from collections.abc import Callable
from typing import Any, Literal

import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score, precision_recall_curve
from sklearn.model_selection import StratifiedGroupKFold

Metric = Callable[[np.ndarray, np.ndarray], float]


def single_group_error(groups: np.ndarray) -> str:
    """Message d'une validation groupée sur un seul groupe, qui le nomme : « <point> » pour un
    détecteur à plusieurs points, « <point>#<enregistrement> » pour un détecteur jugé par
    enregistrement (`dataset.fold_groups`), que `pipeline.explain` distingue."""
    unique = np.unique(np.asarray(groups).astype(str))
    which = f" (un seul : {unique[0]})" if len(unique) == 1 else ""
    return f"au moins deux groupes sont nécessaires pour une validation groupée{which}"


def grouped_folds(
    y: np.ndarray,
    groups: np.ndarray,
    n_splits: int | str = 5,
    seed: int = 0,
    assignment: dict[str, int] | None = None,
) -> list[tuple[np.ndarray, np.ndarray]]:
    """Folds groupés (par micro ou par site) et stratifiés ; jamais deux folds pour un même groupe.

    Avec `assignment` ({groupe: fold}, `fold_assignment`), les folds sont ceux-là, quels que soient
    les exemples : tous les modèles d'un benchmark sont alors jugés sur exactement les mêmes folds
    (DECISIONS n° 91). Sans, ils dépendent des exemples (StratifiedGroupKFold). `n_splits`
    = "lomo" : un fold par micro positif (R77, `lomo_assignment`).
    """
    if groups is None or len(groups) != len(y):
        raise ValueError("groupes explicites obligatoires, un par exemple")
    y, groups = np.asarray(y), np.asarray(groups)
    n_groups = len(np.unique(groups))
    if n_groups < 2:
        raise ValueError(single_group_error(groups))
    if assignment is None and n_splits == LOMO:
        assignment = lomo_assignment(groups, y, seed)
    if assignment is not None:
        fold_of = np.array([assignment.get(str(g), -1) for g in groups])
        if (fold_of < 0).any():
            missing = sorted({str(g) for g in groups[fold_of < 0]})
            raise ValueError(f"groupes sans fold dans l'affectation : {missing[:5]}")
        return [
            (np.flatnonzero(fold_of != f), np.flatnonzero(fold_of == f))
            for f in sorted(set(fold_of.tolist()))
        ]
    cv = StratifiedGroupKFold(n_splits=min(n_splits, n_groups), shuffle=True, random_state=seed)
    return list(cv.split(np.zeros(len(y)), y, groups))


LOMO = "lomo"  # R77 : un fold par micro (leave-one-micro-out), `head.n_splits: lomo`


def lomo_assignment(groups: np.ndarray, y: np.ndarray, seed: int = 0) -> dict[str, int]:
    """R77 : un fold par groupe (micro) qui a des positifs ; les groupes sans positif sont
    répartis entre ces folds au hasard (graine fixe), à parts égales. Chaque micro positif est
    ainsi jugé seul, par un modèle appris sur tous les autres."""
    groups = np.asarray(groups).astype(str)
    y = np.asarray(y).astype(int)
    positive = sorted(set(groups[y == 1].tolist()))
    others = sorted(set(groups.tolist()) - set(positive))
    if len(positive) < 2:
        raise ValueError("leave-one-micro-out : il faut au moins deux micros avec des positifs")
    out = {g: i for i, g in enumerate(positive)}
    order = np.random.default_rng(seed).permutation(len(others))
    for rank, i in enumerate(order):
        out[others[i]] = rank % len(positive)
    return out


def fold_assignment(
    groups: np.ndarray, has_positive: np.ndarray, n_splits: int | str = 5, seed: int = 0
) -> dict[str, int]:
    """Fold de chaque groupe (micro), calculé une fois sur les **enregistrements** annotés :
    une ligne par enregistrement, `has_positive` = il contient A. blanci (0 ou 1), ou, pour un
    détecteur à plusieurs cibles, la signature de ses cibles (entier > 0 propre à chaque
    ensemble de cibles entendues, `dataset.benchmark_folds`) : la stratification répartit alors
    aussi les positifs d'une cible rare entre les folds (B15 de l'audit de portabilité).

    Indépendant de la grille de chaque encodeur : tous les modèles
    partagent ces folds (DECISIONS n° 91). Stratifié sur les enregistrements positifs.
    Refus (ValueError) si tous les positifs viennent d'un seul point : le fold qui le teste
    n'aurait aucun positif à apprendre, et la tête s'arrêterait sur une erreur de scikit-learn
    (premiers positifs d'un seul enregistreur, un hydrophone, un AudioMoth en zoo).
    """
    groups = np.asarray(groups).astype(str)
    y = np.asarray(has_positive).astype(int)
    unique = np.unique(groups)
    if len(unique) < 2:
        raise ValueError(single_group_error(groups))
    positive = np.unique(groups[y > 0])
    if len(positive) == 1:
        raise ValueError(
            f"positifs sur un seul point ({positive[0]}, parmi {len(unique)} points) : la "
            "validation croisée par point tient ce point à l'écart dans un fold, qui n'aurait "
            "alors aucun positif à apprendre"
        )
    if n_splits == LOMO:
        return lomo_assignment(groups, (y > 0).astype(int), seed)
    # Pas plus de folds que d'exemples de la classe la plus nombreuse (scikit-learn refuse
    # sinon) : petit détecteur, ou un seul point jugé par enregistrement (B22).
    k = min(n_splits, len(unique), int(np.unique(y, return_counts=True)[1].max()))
    cv = StratifiedGroupKFold(n_splits=k, shuffle=True, random_state=seed)
    out: dict[str, int] = {}
    with warnings.catch_warnings():  # classe rare : moins de positifs que de folds
        warnings.simplefilter("ignore", UserWarning)
        for fold, (_, test) in enumerate(cv.split(np.zeros(len(y)), y, groups)):
            out.update(dict.fromkeys(np.unique(groups[test]).tolist(), fold))
    return out


def average_precision(y: np.ndarray, scores: np.ndarray) -> float:
    y = np.asarray(y)
    if y.sum() == 0 or y.sum() == len(y):
        return float("nan")
    return float(average_precision_score(y, scores))


def fold_mean_ap(y: np.ndarray, scores: np.ndarray, folds: np.ndarray) -> tuple[float, int]:
    """(AP moyenne des folds, nombre de folds comptés) : l'AP de chaque fold, ses scores entre eux,
    puis la moyenne sur les folds qui ont les deux classes (DECISIONS n° 133, 135).

    L'AP « poolée » met bout à bout les scores de modèles différents, un par fold : si les folds
    retiennent des réglages différents (C, σ, époques), leurs scores ne sont pas sur la même
    échelle et le classement commun se dégrade, sans que le classement dans chaque fold change.
    L'AP par fold ne compare jamais deux modèles : elle ne voit que le classement. Plus bruitée
    (chaque fold a peu de positifs), elle se lit à côté de l'AP poolée, pas à sa place."""
    y, scores, folds = np.asarray(y).astype(int), np.asarray(scores), np.asarray(folds)
    values = [
        average_precision(y[folds == f], scores[folds == f]) for f in np.unique(folds[folds >= 0])
    ]
    values = [v for v in values if np.isfinite(v)]
    return (float(np.mean(values)) if values else float("nan")), len(values)


def recall_at_precision(
    y: np.ndarray, scores: np.ndarray, min_precision: float
) -> tuple[float, float]:
    """(rappel, seuil) : rappel maximal parmi les seuils gardant la précision ≥ min_precision.

    À rappel égal, le seuil le plus élevé (§6) : même rappel, moins de candidats dans la file
    de vérification. Rappel 0 et seuil +inf si aucun seuil n'atteint la précision plancher.
    """
    y = np.asarray(y)
    if y.sum() == 0:
        return float("nan"), float("nan")
    precision, recall, thresholds = precision_recall_curve(y, scores)
    ok = precision[:-1] >= min_precision  # le dernier point (rappel 0) n'a pas de seuil
    if not ok.any():
        return 0.0, float("inf")
    candidates = np.flatnonzero(ok)
    best_recall = recall[:-1][candidates].max()
    best = candidates[recall[:-1][candidates] == best_recall][-1]  # dernier = seuil le plus haut
    return float(recall[best]), float(thresholds[best])


def cross_fitted_recall(
    y: np.ndarray, scores: np.ndarray, folds: np.ndarray, min_precision: float
) -> dict[str, Any]:
    """Rappel à précision plancher, le seuil de chaque fold choisi sur les scores hors-fold des
    **autres** folds puis appliqué à ce fold (R74, DECISIONS n° 140). Le seuil choisi et jugé sur
    les mêmes scores (`recall_at_precision`) est un oracle : il connaît les labels qu'il
    mesure, son rappel est optimiste. Les fenêtres sans fold (`folds` < 0) sont ignorées.

    Renvoie `recall`, `k` (positifs retrouvés), `n_pos`, `precision` obtenue, `thresholds`
    ({fold: seuil}) et `decided` (chaque exemple au-dessus du seuil de son fold)."""
    y, scores = np.asarray(y).astype(int), np.asarray(scores, dtype=float)
    folds = np.asarray(folds)
    known = folds >= 0
    decided = np.zeros(len(y), dtype=bool)
    thresholds: dict[int, float] = {}
    for f in np.unique(folds[known]):
        other, this = known & (folds != f), folds == f
        _, t = recall_at_precision(y[other], scores[other], min_precision)
        thresholds[int(f)] = float(t)
        if np.isfinite(t):  # NaN : aucun positif ailleurs ; +inf : plancher jamais atteint
            decided[this] = scores[this] >= t
    n_pos = int((y[known] == 1).sum())
    k = int((decided & (y == 1)).sum())
    return {
        "recall": k / n_pos if n_pos else float("nan"),
        "k": k,
        "n_pos": n_pos,
        "precision": k / int(decided.sum()) if decided.any() else float("nan"),
        "thresholds": thresholds,
        "decided": decided,
    }


def wilson_interval(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """Intervalle de Wilson d'une proportion k/n (rappel compté en enregistrements)."""
    if n == 0:
        return float("nan"), float("nan")
    p = k / n
    denom = 1 + z**2 / n
    center = (p + z**2 / (2 * n)) / denom
    half = z * np.sqrt(p * (1 - p) / n + z**2 / (4 * n**2)) / denom
    return float(center - half), float(center + half)


def _unit_index(units: np.ndarray) -> list[np.ndarray]:
    codes, uniques = pd.factorize(np.asarray(units))
    order = np.argsort(codes, kind="stable")
    bounds = np.searchsorted(codes[order], np.arange(len(uniques) + 1))
    return [order[bounds[i] : bounds[i + 1]] for i in range(len(uniques))]


# Unités tirées en dessous desquelles un intervalle par tirage avec remise ne s'interprète pas :
# avec 2 points, la borne basse vaut l'AP observée ; avec 1, l'intervalle est nul (audit de
# portabilité du 09/12, S101). Avec 5 unités, 5⁵ = 3 125 tirages distincts seulement.
MIN_UNITS = 5

# Unités tirées en dessous desquelles un écart apparié n'est pas jugé (ni p, ni « significatif ») :
# le tirage avec remise de quelques micros tombe entre le plus petit et le plus grand de leurs
# écarts, donc exclut zéro dès qu'ils ont le même signe (sans écart réel, « significatif » dans
# 50 % des cas à 2 micros, 20 % à 3). À 6, le test de permutation des signes peut descendre sous
# 5 % (2/2^6 = 0,031) : même minimum que `heads-curve` (relecture du lot N-bancs, X9).
MIN_PAIRED_UNITS = 6


def bootstrap_interval(
    y: np.ndarray,
    scores: np.ndarray,
    units: np.ndarray,
    metric: Metric = average_precision,
    n_boot: int = 1000,
    seed: int = 0,
    alpha: float = 0.05,
) -> dict[str, Any]:
    """Intervalle percentile par tirage avec remise d'unités entières (enregistrements, ou
    micros quand ils sont connus : `evaluate(clusters=…)`, DECISIONS n° 139), avec ce qu'il
    faut pour le lire : `n_units` (unités tirées) et `n_valid` (tirages gardés ; un tirage où
    la métrique n'est pas définie, sans positif par exemple, est écarté)."""
    y, scores = np.asarray(y), np.asarray(scores)
    blocks = _unit_index(units)
    rng = np.random.default_rng(seed)
    values = []
    for _ in range(n_boot):
        idx = np.concatenate([blocks[i] for i in rng.integers(0, len(blocks), len(blocks))])
        values.append(metric(y[idx], scores[idx]))
    values = np.asarray(values, dtype=float)
    values = values[~np.isnan(values)]
    out = {"lo": float("nan"), "hi": float("nan"), "n_units": len(blocks), "n_valid": len(values)}
    if len(values):
        out["lo"] = float(np.quantile(values, alpha / 2))
        out["hi"] = float(np.quantile(values, 1 - alpha / 2))
    return out


def bootstrap_ci(
    y: np.ndarray,
    scores: np.ndarray,
    units: np.ndarray,
    metric: Metric = average_precision,
    n_boot: int = 1000,
    seed: int = 0,
    alpha: float = 0.05,
) -> tuple[float, float]:
    """(borne basse, borne haute) de `bootstrap_interval`."""
    out = bootstrap_interval(y, scores, units, metric, n_boot, seed, alpha)
    return out["lo"], out["hi"]


def interval_note(n_units: int, n_valid: int, n_boot: int, unit: str = "points") -> str:
    """Ce qu'il faut dire avec un intervalle (S101) : unités tirées, tirages écartés, et
    « non interprétable » sous `MIN_UNITS` unités."""
    text = f"tirage avec remise de {n_units} {unit}"
    if n_boot and n_valid < n_boot:
        text += f", {n_boot - n_valid} tirages sur {n_boot} écartés (métrique non définie)"
    if n_units < MIN_UNITS:
        text += f" : intervalle non interprétable sous {MIN_UNITS} {unit}"
    return text


def paired_bootstrap(
    y: np.ndarray,
    scores_a: np.ndarray,
    scores_b: np.ndarray,
    units: np.ndarray,
    metric: Metric = average_precision,
    n_boot: int = 1000,
    seed: int = 0,
    alpha: float = 0.05,
) -> dict[str, float]:
    """Différence metric(A) − metric(B) sur les mêmes rééchantillonnages.

    « A meilleur que B » seulement si l'intervalle exclut zéro (§6). `units` : l'unité tirée,
    enregistrement ou micro (DECISIONS n° 139). `p` : p-valeur bilatérale du bootstrap,
    2 × (min(k(Δ ≤ 0), k(Δ ≥ 0)) + 1) / (n + 1) (Davison & Hinkley), à corriger par `with_holm`
    quand un tableau aligne plusieurs comparaisons (n° 139). Jamais nulle : la plus petite p
    atteignable est 2/(n + 1), n tirages valides, donc avec Holm sur M comparaisons il faut au
    strict minimum n_boot ≳ 2M/α pour qu'une différence puisse rester significative ; à ce
    minimum, un seul tirage contraire ou indéfini (métrique NaN, écarté) suffit à la perdre.
    `n_valid` : nombre de tirages valides (≤ n_boot), pour juger la p-valeur sur pièce.
    `n_units` : unités tirées. Sous `MIN_PAIRED_UNITS` (6), l'intervalle reste, descriptif, mais
    ni p ni « significatif » (X9 ; avant, sous 2 seulement, S101) : `few_units_note` le dit.
    """
    y, a, b = np.asarray(y), np.asarray(scores_a), np.asarray(scores_b)
    blocks = _unit_index(units)
    rng = np.random.default_rng(seed)
    diffs = []
    for _ in range(n_boot):
        idx = np.concatenate([blocks[i] for i in rng.integers(0, len(blocks), len(blocks))])
        diffs.append(metric(y[idx], a[idx]) - metric(y[idx], b[idx]))
    diffs = np.asarray(diffs, dtype=float)
    diffs = diffs[~np.isnan(diffs)]
    if not len(diffs):  # métrique indéfinie partout (une seule classe) : pas de comparaison
        return {
            "diff": float("nan"),
            "lo": float("nan"),
            "hi": float("nan"),
            "significant": False,
            "p": float("nan"),
            "n_valid": 0,
            "n_units": len(blocks),
        }
    lo, hi = np.quantile(diffs, [alpha / 2, 1 - alpha / 2])
    judged = len(blocks) >= MIN_PAIRED_UNITS
    return {
        "diff": metric(y, a) - metric(y, b),
        "lo": float(lo),
        "hi": float(hi),
        "significant": bool(judged and (lo > 0 or hi < 0)),
        "p": bootstrap_p(diffs) if judged else float("nan"),
        "n_valid": int(len(diffs)),
        "n_units": len(blocks),
    }


def bootstrap_p(diffs: np.ndarray) -> float:
    """p-valeur bilatérale d'un bootstrap : min(1, 2 × (min(k(Δ ≤ 0), k(Δ ≥ 0)) + 1) / (n + 1)),
    n tirages valides. Jamais nulle (plus petite valeur : 2/(n + 1))."""
    d = np.asarray(diffs, dtype=float)
    d = d[~np.isnan(d)]
    return min(1.0, 2 * (min(int((d <= 0).sum()), int((d >= 0).sum())) + 1) / (len(d) + 1))


def holm(p_values: np.ndarray) -> np.ndarray:
    """p-valeurs ajustées de Holm (risque de se tromper au moins une fois sur la famille) ;
    les NaN restent NaN et ne comptent pas dans la famille."""
    p = np.asarray(p_values, dtype=float)
    out = np.full(len(p), np.nan)
    ok = np.flatnonzero(np.isfinite(p))
    order = ok[np.argsort(p[ok], kind="stable")]
    running = 0.0
    for rank, i in enumerate(order):
        running = max(running, min(1.0, (len(order) - rank) * p[i]))
        out[i] = running
    return out


def with_holm(comparisons: pd.DataFrame, alpha: float = 0.05) -> pd.DataFrame:
    """Ajoute `p_holm` et `significant_holm` à un tableau de comparaisons appariées (colonne
    `p`) : vingt têtes comparées à 5 % donnent une « victoire » par hasard (DECISIONS n° 139).
    `significant` (l'intervalle de chaque comparaison, prise seule) reste pour mémoire."""
    if comparisons.empty or "p" not in comparisons:
        return comparisons
    adjusted = holm(comparisons["p"].to_numpy())
    return comparisons.assign(p_holm=adjusted, significant_holm=adjusted < alpha)


def few_units_note(comparisons: pd.DataFrame) -> str | None:
    """Phrase des rapports quand aucun écart apparié d'un tableau n'est jugé, faute d'unités
    (`MIN_PAIRED_UNITS`) : « non significatif » n'y dit rien des modèles. None sinon."""
    if comparisons.empty or "n_units" not in comparisons:
        return None
    most = int(comparisons["n_units"].max())
    if most >= MIN_PAIRED_UNITS:
        return None
    return (
        f"Écarts appariés non jugés : {most} unités tirées (micros ou enregistrements), il en "
        f"faut au moins {MIN_PAIRED_UNITS} ; ni p ni « significatif », l'intervalle est descriptif."
    )


def holm_reach(
    comparisons: pd.DataFrame, n_boot: int, alpha: float = 0.05
) -> tuple[str, bool] | None:
    """(phrase, atteignable) : une comparaison d'un tableau corrigé de Holm peut-elle être
    significative avec ces tirages ? La plus petite p d'un tirage avec remise est 2/(n + 1),
    n tirages valides ; la correction de Holm la multiplie par M, le nombre de comparaisons :
    il faut 2/(n + 1) < α/M, soit n_boot ≥ 2M/α au strict minimum (viser dix fois plus). Sous
    ce seuil, « aucune différence » ne dit rien des têtes (S1 de l'audit de portabilité : banc
    AnuraSet, M = 39, 1 000 tirages). « Aucune » se juge sur la comparaison qui a le plus de tirages
    valides ; celles qui en ont trop peu pour passer sont comptées à part. Avec une colonne `level`
    (têtes AnuraSet), Holm est corrigé niveau par niveau : la portée aussi, chaque niveau est nommé,
    même sans aucune p chiffrée, et `atteignable` est vrai si un niveau l'est. Trop peu d'unités
    pour juger : `few_units_note`. None sans comparaison chiffrée."""
    if comparisons.empty or "p" not in comparisons:
        return None
    finite = comparisons[np.isfinite(comparisons["p"].to_numpy(dtype=float))]
    if finite.empty:
        few = few_units_note(comparisons)
        return (few, False) if few else None
    if "level" not in comparisons or comparisons["level"].nunique(dropna=False) < 2:
        return _holm_reach_family(finite, n_boot, alpha)
    parts = []
    for level, part in comparisons.groupby("level", sort=False, dropna=False):
        judged = part[np.isfinite(part["p"].to_numpy(dtype=float))]
        if judged.empty:
            unjudged = f"aucune p chiffrée sur {len(part)} comparaisons, rien n'y est jugé."
            parts.append((level, few_units_note(part) or unjudged, False))
        else:
            parts.append((level, *_holm_reach_family(judged, n_boot, alpha)))
    text = " ".join(f"Niveau {level} : {phrase}" for level, phrase, _ in parts)
    return text, any(reachable for *_, reachable in parts)


def _holm_reach_family(finite: pd.DataFrame, n_boot: int, alpha: float) -> tuple[str, bool]:
    """`holm_reach` pour une famille de comparaisons corrigées ensemble, toutes chiffrées."""
    m = len(finite)
    valid = finite["n_valid"].to_numpy(dtype=float) if "n_valid" in finite else np.full(m, n_boot)
    # Le cas le plus favorable, chaque p à son minimum : Holm ne peut pas descendre plus bas.
    best = holm(2 / (valid + 1))
    blocked = int((best >= alpha).sum())
    head = (
        f"Holm sur {m} comparaisons, {n_boot} tirages ({int(valid.min())} valides au moins) : plus "
        f"petite p atteignable {2 / (valid.max() + 1):.4f}, seuil α/M = {alpha / m:.4f}"
    )
    if not blocked:
        return head + ".", True
    if blocked < m:
        return (
            f"{head} ; {blocked} d'entre elles ont trop peu de tirages valides (métrique indéfinie "
            "sur les autres) pour pouvoir être significatives.",
            True,
        )
    needed = int(np.ceil(2 * m / alpha))
    return (
        head + " : aucune comparaison ne peut être significative. Il faut benchmark.n_boot ≥ "
        f"{needed} au strict minimum, ≈ {10 * needed} pour de la marge.",
        False,
    )


def cluster_units(
    units: np.ndarray, recordings: np.ndarray, clusters: np.ndarray | None
) -> np.ndarray:
    """Unités du bootstrap : le groupe (micro) de chaque enregistrement de `units` quand
    `clusters` (un par fenêtre, aligné sur `recordings`) est donné, sinon `units` tel quel."""
    if clusters is None:
        return np.asarray(units)
    cluster_of = pd.Series(np.asarray(clusters), index=np.asarray(recordings))
    cluster_of = cluster_of.groupby(level=0).first()
    return cluster_of.loc[np.asarray(units)].to_numpy()


# Part écoutée en dessous de laquelle un enregistrement négatif n'est pas jugé au niveau
# enregistrement (S4 de l'audit de portabilité) ; 5 % de marge pour les bords.
MIN_LISTENED = 0.95


def partial_negatives(
    labels: np.ndarray, recordings: np.ndarray, listened: np.ndarray | None
) -> set:
    """Enregistrements négatifs écoutés à moins de `MIN_LISTENED` (`listened` : part écoutée
    de l'enregistrement de chaque fenêtre, `dataset.training_set`) ; aucun sans `listened`.
    Une part inconnue (NaN) garde l'enregistrement."""
    if listened is None or not len(labels):
        return set()
    df = pd.DataFrame(
        {"r": recordings, "y": np.asarray(labels), "part": np.asarray(listened, dtype=float)}
    )
    per = df.groupby("r").agg(y=("y", "max"), part=("part", "min"))
    return set(per.index[(per["y"] == 0) & (per["part"] < MIN_LISTENED)])


def listened_of(data: pd.DataFrame) -> np.ndarray | None:
    """Colonne `listened` (part écoutée de l'enregistrement de chaque fenêtre) d'un jeu de
    `dataset.training_set` ou d'un tableau de scores hors-fold, None s'il n'en a pas."""
    return data["listened"].to_numpy(dtype=float) if "listened" in data else None


def to_recordings(
    scores: np.ndarray,
    labels: np.ndarray,
    recordings: np.ndarray,
    how: str = "max",
    listened: np.ndarray | None = None,
) -> pd.DataFrame:
    """Score par enregistrement (max ou moyenne des 3 meilleures fenêtres) ; label = max.

    `listened` (part écoutée de l'enregistrement de chaque fenêtre) : les négatifs écoutés à
    moins de `MIN_LISTENED` sont retirés (`partial_negatives`, S4 de l'audit de
    portabilité). Leur score serait le maximum des seules fenêtres écoutées (30 s sur 2 min
    pour la strate aléatoire de Blanci), quand le détecteur en service prend le maximum de
    tout l'enregistrement : quatre fois plus de chances d'un score haut (bruit, sosie, chant
    dans la partie jamais écoutée). Ces négatifs paraîtraient trop calmes : AP 0,94 au lieu
    de 0,57 dans l'essai de l'audit. Les positifs restent tous : leur étiquette est sûre, et
    leur score, lu sur la seule partie écoutée, ne peut qu'être plus bas qu'en service."""
    df = pd.DataFrame({"recording_id": recordings, "score": scores, "y": labels})
    if how == "max":
        score = df.groupby("recording_id")["score"].max()
    elif how == "top3":
        score = df.groupby("recording_id")["score"].apply(lambda s: s.nlargest(3).mean())
    else:
        raise ValueError(f"agrégation inconnue : {how}")
    out = pd.DataFrame({"score": score, "y": df.groupby("recording_id")["y"].max()})
    out = out.reset_index()
    dropped = partial_negatives(labels, recordings, listened)
    if dropped:
        out = out[~out["recording_id"].isin(dropped)].reset_index(drop=True)
    return out


_RECALL_COLUMN = re.compile(r"recall@p([0-9.]+)")


def recall_columns(source: Any) -> list[str]:
    """Colonnes de rapport du rappel à chaque précision, chacune suivie de son plancher
    effectif (`floor@p…`, relevé par la part de positifs, S2). `source` : une config
    (`benchmark.precisions`), la liste des précisions, ou un tableau de métriques (ses
    colonnes `recall@p…`, par précision croissante). Jamais écrites en dur : un détecteur
    déployé à 0,8 règle `precisions: [0.5, 0.8]` (B31 de l'audit de portabilité)."""
    if isinstance(source, pd.DataFrame):
        found = [m.group(1) for c in source.columns if (m := _RECALL_COLUMN.fullmatch(str(c)))]
        precisions = sorted(found, key=float)
    elif isinstance(source, dict):
        precisions = source["benchmark"]["precisions"]
    else:
        precisions = source
    return [c for p in precisions for c in (f"recall@p{p}", f"floor@p{p}")]


def effective_floor(
    min_precision: float, prevalence: float, min_likelihood_ratio: float = 2.0
) -> float:
    """Plancher de précision où lire un rappel, relevé s'il ne trie rien à cette part de
    positifs : `decision.floor_at_prevalence` (n° 229), appliqué aux benchmarks (S2). Rain
    (66 % de fenêtres positives) : signaler toutes les fenêtres tient déjà une précision de
    0,66, et le rappel à 0,1 comme à 0,5 vaudrait 1 pour un score au hasard ; le plancher
    passe à 0,79. Inchangé hors de 0 < π < 1 ou de 0 < p < 1."""
    from kit.heads.regularization.decision import floor_at_prevalence

    p, pi = float(min_precision), float(prevalence)
    if not (0.0 < p < 1.0 and 0.0 < pi < 1.0):
        return p
    return float(floor_at_prevalence(p, pi, min_likelihood_ratio)["floor"])


def likelihood_ratio_of(cfg: dict) -> float:
    """Rapport de vraisemblance minimal du plancher relevé (`effective_floor`) : celui du seuil
    déployé, `decision.min_likelihood_ratio` du détecteur (2 par défaut). Lu par tous les
    rapports qui écrivent `floor@p…` (reste de S2, lot 10 de l'audit de portabilité : il y
    était fixé à 2)."""
    from kit.heads.regularization.decision import MIN_LIKELIHOOD_RATIO

    ratio = (cfg.get("decision") or {}).get("min_likelihood_ratio")
    return float(MIN_LIKELIHOOD_RATIO if ratio is None else ratio)


def evaluate(
    scores: np.ndarray,
    labels: np.ndarray,
    groups: np.ndarray,
    level: Literal["window", "recording"],
    precisions: tuple[float, ...] = (0.1, 0.5),
    n_boot: int = 1000,
    seed: int = 0,
    how: str = "max",
    folds: np.ndarray | None = None,
    clusters: np.ndarray | None = None,
    choose_on: tuple[np.ndarray, ...] | None = None,
    min_likelihood_ratio: float = 2.0,
    listened: np.ndarray | None = None,
) -> dict[str, Any]:
    """Métriques sur des scores hors-fold. `groups` = identifiant d'enregistrement de chaque
    fenêtre : unité d'agrégation au niveau « recording », et unité du tirage avec remise sans
    `clusters`. `clusters` (micro de chaque fenêtre) : unité du tirage ; les enregistrements
    d'un même micro partagent fond et faune, les tirer un à un rend l'intervalle trop étroit
    (DECISIONS n° 139). `n_units` et `n_boot_valid` : unités tirées et tirages gardés, à
    écrire avec l'intervalle (`interval_note`, S101).

    Rappel à précision plancher : le plancher p est d'abord relevé par la part de positifs du
    niveau jugé (`effective_floor`, `floor@p…`, S2), puis le seuil est choisi
    - avec `folds` (fold de test de chaque fenêtre, `regularization.fold_ids`) : sur les autres
      folds (`cross_fitted_recall`, n° 140) ; ajoute aussi `ap_fold_mean`, l'AP moyenne par
      fold (`fold_mean_ap`), et `n_folds_ap` ;
    - avec `choose_on` = (scores, labels, groupes) d'un autre jeu, les scores hors-fold de
      l'entraînement d'une évaluation sur sites tenus à l'écart : sur eux, agrégés au même
      niveau, puis appliqué ici (S3) ;
    - sans l'un ni l'autre : sur les scores jugés eux-mêmes, un oracle qui connaît les labels
      qu'il mesure, d'où un rappel optimiste.
    `recall_source` le dit (« folds », « training », « oracle ») ; hors oracle, le rappel de
    l'oracle reste en `recall@p…_oracle` et `precision@p…` donne la précision obtenue.
    `threshold@p…` : le seuil qu'on déploierait (choisi sur tous les scores, ou sur
    `choose_on`).

    `listened` (part écoutée de l'enregistrement de chaque fenêtre, colonne `listened` de
    `dataset.training_set`) : au niveau enregistrement, les négatifs écoutés à moins de
    `MIN_LISTENED` ne sont pas jugés (`to_recordings`, S4) et `n_neg_partial` les compte ;
    `choose_on` peut porter la sienne en quatrième élément. Le niveau fenêtre ne change pas :
    une fenêtre écoutée a une étiquette sûre.

    Valeurs flottantes, sauf `level`, `recall_source` (str) et `n_pos`, `n_neg`,
    `n_neg_partial`, `n_units`, `n_boot_valid`, `n_folds_ap` (int).
    """
    scores, labels, groups = np.asarray(scores), np.asarray(labels), np.asarray(groups)
    if folds is not None:  # un enregistrement est d'un seul micro, donc d'un seul fold
        fold_of = pd.Series(np.asarray(folds), index=groups).groupby(level=0).first()
    units = groups if clusters is None else np.asarray(clusters)
    if choose_on is not None:
        ref_scores, ref_labels, ref_groups = (np.asarray(v) for v in choose_on[:3])
        ref_listened = choose_on[3] if len(choose_on) > 3 else None
    n_partial = 0
    if level == "recording":
        windows_recordings = groups
        n_partial = len(partial_negatives(labels, groups, listened))
        rec = to_recordings(scores, labels, groups, how, listened)
        scores, labels, groups = (
            rec["score"].to_numpy(),
            rec["y"].to_numpy(),
            rec["recording_id"].to_numpy(),
        )
        if folds is not None:
            folds = fold_of.loc[groups].to_numpy()
        units = cluster_units(groups, windows_recordings, clusters)
        if choose_on is not None:
            ref = to_recordings(ref_scores, ref_labels, ref_groups, how, ref_listened)
            ref_scores, ref_labels = ref["score"].to_numpy(), ref["y"].to_numpy()
    ap = average_precision(labels, scores)
    interval = bootstrap_interval(labels, scores, units, average_precision, n_boot, seed)
    n_pos_all = int(labels.sum())
    out = {
        "level": level,
        "n_pos": n_pos_all,
        "n_neg": int(len(labels) - n_pos_all),
        "n_neg_partial": n_partial,
        "ap": ap,
        "ap_lo": interval["lo"],
        "ap_hi": interval["hi"],
        "n_units": interval["n_units"],
        "n_boot_valid": interval["n_valid"],
        "recall_source": (
            "folds" if folds is not None else "training" if choose_on is not None else "oracle"
        ),
    }
    if folds is not None:
        out["ap_fold_mean"], out["n_folds_ap"] = fold_mean_ap(labels, scores, folds)
    prevalence = n_pos_all / len(labels) if len(labels) else float("nan")
    for p in precisions:
        floor = effective_floor(p, prevalence, min_likelihood_ratio)
        recall, threshold = recall_at_precision(labels, scores, floor)
        precision = float("nan")
        if folds is not None:
            crossed = cross_fitted_recall(labels, scores, folds, floor)
            out[f"recall@p{p}_oracle"] = recall
            recall, k, n_pos = crossed["recall"], crossed["k"], crossed["n_pos"]
            precision = crossed["precision"]
        elif choose_on is not None:
            out[f"recall@p{p}_oracle"] = recall
            threshold = recall_at_precision(ref_labels, ref_scores, floor)[1]
            decided = scores >= threshold if np.isfinite(threshold) else np.zeros(len(labels), bool)
            k, n_pos = int((decided & (labels == 1)).sum()), n_pos_all
            recall = k / n_pos if n_pos else float("nan")
            precision = k / int(decided.sum()) if decided.any() else float("nan")
        else:
            k = int(((scores >= threshold) & (labels == 1)).sum()) if np.isfinite(threshold) else 0
            n_pos = n_pos_all
        w_lo, w_hi = wilson_interval(k, n_pos)
        out |= {
            f"recall@p{p}": recall,
            f"recall@p{p}_lo": w_lo,
            f"recall@p{p}_hi": w_hi,
            f"floor@p{p}": floor,
            f"threshold@p{p}": threshold,
        }
        if folds is not None or choose_on is not None:
            out[f"precision@p{p}"] = precision
    return out


# --- Rappel par strate et fausses alarmes (§6) ------------------------------------------------


def recall_by_group(
    scores: np.ndarray,
    labels: np.ndarray,
    strata: np.ndarray,
    threshold: float | np.ndarray,
) -> pd.DataFrame:
    """Rappel au seuil de décision, positif par positif, dans chaque strate (qualité A/B/C,
    tranche de RSB, site…), avec intervalle de Wilson. Les négatifs sont ignorés : la strate
    décrit un chant. Une strate manquante (qualité non renseignée) apparaît comme « ? ».
    `threshold` : un seuil, ou un par exemple (le seuil de son fold, choisi sur les autres :
    `cross_fitted_recall`) ; NaN ou +inf ne signalent rien."""
    scores, labels = np.asarray(scores, dtype=float), np.asarray(labels).astype(int)
    strata = pd.Series(strata).fillna("?").astype(str).to_numpy()
    rows = []
    for stratum in sorted(set(strata[labels == 1])):
        hit = (scores >= threshold)[(labels == 1) & (strata == stratum)]
        lo, hi = wilson_interval(int(hit.sum()), len(hit))
        rows.append(
            {
                "stratum": stratum,
                "n_pos": len(hit),
                "recall": float(hit.mean()),
                "recall_lo": lo,
                "recall_hi": hi,
            }
        )
    return pd.DataFrame(rows, columns=["stratum", "n_pos", "recall", "recall_lo", "recall_hi"])


def false_alarms_per_hour(
    scores: np.ndarray, labels: np.ndarray, threshold: float, audio_hours: float
) -> float:
    """Négatifs au-dessus du seuil par heure d'audio examinée (§6).

    N'a de sens que sur un ensemble **exhaustif** (enregistrements écoutés en entier, audit,
    jeu gelé) : sur des négatifs tirés, le dénominateur ne représente pas l'audio réel.
    """
    if audio_hours <= 0:
        return float("nan")
    scores, labels = np.asarray(scores, dtype=float), np.asarray(labels).astype(int)
    return float(((scores >= threshold) & (labels == 0)).sum() / audio_hours)
