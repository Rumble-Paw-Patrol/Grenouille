"""Règles de seuil et ce qu'elles promettent (PROTOCOLE.md). Fonctions pures : des scores et des
étiquettes en entrée, aucun fichier lu.

Notations : R, part des passages avec la cible qui sont signalés (rappel) ; F, part des passages
sans la cible qui sont signalés ; π, part des passages qui ont la cible. Un passage est signalé
quand son score est au seuil ou au-dessus.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from points_savane import en_savane, vrais_points
from scipy.stats import t as student

PASSAGES_PAR_HEURE = 720  # passages de 5 s qui ne se recouvrent pas
PASSAGE_S = 5.0


def par_extrait(enr, debut, scores) -> tuple[np.ndarray, np.ndarray]:
    """(enregistrement, score) de chaque extrait de 5 s : sa meilleure fenêtre. Une fenêtre à
    cheval sur deux extraits va à celui qui contient son milieu, comme `decision_units` du kit.
    Les extraits d'un enregistrement ne se recouvrent pas : 720 par heure, quel que soit le pas des
    fenêtres."""
    milieu = np.asarray(debut, float) + PASSAGE_S / 2
    t = pd.DataFrame({"enr": np.asarray(enr), "score": np.asarray(scores, float),
                      "extrait": np.floor(milieu / PASSAGE_S + 1e-9).astype(int)})  # fmt: skip
    m = t.groupby(["enr", "extrait"], sort=False)["score"].max()
    return m.index.get_level_values(0).to_numpy(), m.to_numpy()


def heures_couvertes(enr, debut) -> float:
    """Heures d'enregistrement couvertes par des fenêtres de 5 s : ce que deux fenêtres ont en
    commun ne compte qu'une fois, un trou entre deux fenêtres ne compte pas."""
    t = pd.DataFrame({"enr": np.asarray(enr), "debut": np.asarray(debut, float)})
    pas = t.sort_values(["enr", "debut"]).groupby("enr")["debut"].diff()
    return float(pas.clip(upper=PASSAGE_S).fillna(PASSAGE_S).sum()) / 3600


def precision(rappel, fausses, pi):
    """Bayes : π·R / (π·R + (1 − π)·F). NaN si rien n'est signalé."""
    juste = np.asarray(pi, float) * np.asarray(rappel, float)
    faux = (1 - np.asarray(pi, float)) * np.asarray(fausses, float)
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.where(juste + faux > 0, juste / (juste + faux), np.nan)


def _poids(poids, n: int) -> np.ndarray:
    """(tirages, passages) ; sans poids, un seul tirage où chacun compte une fois."""
    return np.ones((1, n)) if poids is None else np.atleast_2d(np.asarray(poids, float))


def parts_au_dessus(scores: np.ndarray, seuils: np.ndarray, poids: np.ndarray) -> np.ndarray:
    """Un tirage par ligne de `poids` et un seuil par tirage : part pondérée des scores au seuil
    ou au-dessus ; NaN quand le tirage n'a aucun passage."""
    s, w = np.asarray(scores, float), _poids(poids, len(scores))
    total = w.sum(1)
    dessus = np.einsum("ij,ij->i", w, s[None, :] >= np.asarray(seuils, float)[:, None])
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.where(total > 0, dessus / total, np.nan)


def part_au_dessus(scores: np.ndarray, seuil: float, poids: np.ndarray | None = None) -> float:
    """Part (pondérée) des scores au seuil ou au-dessus ; NaN sans score."""
    return float(parts_au_dessus(scores, np.array([seuil]), _poids(poids, len(scores)))[0])


def courbes(y: np.ndarray, scores: np.ndarray, poids: np.ndarray | None = None):
    """(seuils du plus haut au plus bas, R, F) à chaque score distinct ; R et F ont une ligne
    par tirage."""
    y, s, w = np.asarray(y).astype(int), np.asarray(scores, float), _poids(poids, len(scores))
    ordre = np.argsort(-s, kind="stable")
    s, y, w = s[ordre], y[ordre], w[:, ordre]
    fin = np.append(np.flatnonzero(np.diff(s)), len(s) - 1)  # dernier rang de chaque score
    vp = np.cumsum(w * (y == 1), axis=1)[:, fin]
    fp = np.cumsum(w * (y == 0), axis=1)[:, fin]
    with np.errstate(invalid="ignore", divide="ignore"):
        return s[fin], vp / vp[:, -1:], fp / fp[:, -1:]


def seuils_fausses(negatifs: np.ndarray, part: float, poids=None) -> np.ndarray:
    """Un seuil par tirage : le plus bas qui signale au plus `part` des passages sans la cible.
    Quand aucun score observé ne convient, juste au-dessus du plus haut : rien n'y passe."""
    if not len(negatifs):
        return np.full(len(_poids(poids, 0)), np.nan)
    t, _, f = courbes(np.zeros(len(negatifs)), negatifs, poids)
    combien = (f <= part + 1e-12).sum(1)  # F croît quand le seuil descend
    seuils = np.append(np.nextafter(t[0], np.inf), t)[combien]
    return np.where(np.isfinite(f[:, -1]), seuils, np.nan)


def seuil_fausses(negatifs: np.ndarray, part: float, poids: np.ndarray | None = None) -> float:
    return float(seuils_fausses(negatifs, part, poids)[0])


def seuils_precision(y, scores, visee: float, pi: float | None = None, poids=None,
                     rapport_min: float = 1.0) -> np.ndarray:  # fmt: skip
    """Un seuil par tirage : celui du plus grand rappel dont la précision, à la part π, atteint
    `visee` ; à rappel égal, le plus haut. π absent : la part de positifs du jeu, comme le kit
    sans `decision.prevalence`. `rapport_min` : R/F exigé au moins
    (`decision.min_likelihood_ratio`). +inf si aucun seuil n'y arrive, NaN sans les deux
    classes."""
    y, w = np.asarray(y).astype(int), _poids(poids, len(y))
    if pi is None:
        pi = (w * (y == 1)).sum(1) / w.sum(1)
    pi = np.broadcast_to(np.asarray(pi, float), len(w))[:, None]
    vise = np.maximum(visee, rapport_min * pi / (rapport_min * pi + 1 - pi))
    t, r, f = courbes(y, scores, w)
    ok = np.nan_to_num(precision(r, f, pi)) >= vise - 1e-12
    meilleur = np.argmax(np.where(ok, r, -1.0), axis=1)
    seuils = np.where(ok.any(1), t[meilleur], np.inf)
    return np.where(np.isfinite(r[:, -1]) & np.isfinite(f[:, -1]), seuils, np.nan)


def seuil_precision(y, scores, visee: float, pi: float | None = None, poids=None,
                    rapport_min: float = 1.0) -> float:  # fmt: skip
    return float(seuils_precision(y, scores, visee, pi, poids, rapport_min)[0])


def seuil_budget(scores: np.ndarray, budget: int) -> float:
    """Le plus bas seuil qui signale au plus `budget` passages de ce stock. Des ex æquo au bord
    ne sont pas départagés : ils restent dehors, et moins de `budget` passages sont signalés."""
    s = np.asarray(scores, float)
    if budget < 1 or not len(s):
        return float("inf")
    if budget >= len(s):
        return float(s.min())
    return seuil_fausses(s, budget / len(s))


def poids_tirage(
    points: np.ndarray, fichiers: np.ndarray, classe: np.ndarray, n: int, rng,
    minimum: int = 5,
) -> np.ndarray:  # fmt: skip
    """(n, passages) : combien de fois chaque passage revient dans `n` tirages avec remise des
    points d'écoute. `classe` : groupe tiré à part (jeu et classe). Moins de `minimum` points
    dans un groupe : ses fichiers sont tirés, sauf en savane, dont les vrais points (deux séances
    de tir, trois dates d'orage) sont toujours tirés entiers."""
    entiers = en_savane(points)
    points, fichiers = vrais_points(points), np.asarray(fichiers).astype(str)
    classe = np.asarray(classe).astype(str)
    poids = np.zeros((n, len(points)), dtype=np.float32)
    for c in np.unique(classe):
        ici = np.flatnonzero(classe == c)
        par_point = entiers[ici].all() or len(np.unique(points[ici])) >= minimum
        unites = points[ici] if par_point else fichiers[ici]
        noms, code = np.unique(unites, return_inverse=True)
        fois = rng.multinomial(len(noms), np.full(len(noms), 1 / len(noms)), size=n)
        poids[:, ici] = fois[:, code]
    return poids


def prediction(rapports: np.ndarray, alpha: float = 0.05) -> tuple[float, float, float]:
    """(moyenne géométrique, borne basse, borne haute) du rapport obtenu sur promis dans une
    publication nouvelle. NaN sous trois publications ou si un rapport est nul ou infini."""
    r = np.asarray(rapports, float)
    if len(r) < 3 or not (np.isfinite(r) & (r > 0)).all():
        return float("nan"), float("nan"), float("nan")
    x = np.log(r)
    marge = student.ppf(1 - alpha / 2, len(x) - 1) * x.std(ddof=1) * np.sqrt(1 + 1 / len(x))
    return tuple(float(np.exp(v)) for v in (x.mean(), x.mean() - marge, x.mean() + marge))
