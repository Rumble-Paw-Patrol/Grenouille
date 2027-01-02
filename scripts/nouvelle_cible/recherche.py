"""Recherche par l'exemple : classer des fenêtres de son d'après quelques exemples, et en tirer
une file d'écoute variée.

Calcul pur, sans base ni fichier : `chercher.py` s'en sert sur un projet du kit, `rejouer.py`
pour le juger sur des jeux dont on connaît les réponses (PROTOCOLE.md). Un vecteur par fenêtre
(embedding) ; un « fichier » réunit les fenêtres d'un enregistrement, et son score est le plus
haut des leurs.
"""

from __future__ import annotations

import math

import numpy as np
import pandas as pd

METHODES = ("proche", "tour", "moyenne", "proche_c", "tour_c", "moyenne_c", "logistique")
N_FONDS = 500  # fenêtres du corpus tirées au hasard, supposées sans la cible
PART_POINT = 0.3  # part d'une file qu'un même point d'écoute peut remplir
C_LOGISTIQUE = 1.0  # imposé : trop peu d'exemples pour le choisir


def normer(X: np.ndarray) -> np.ndarray:
    """Chaque ligne ramenée à la longueur 1 (une ligne nulle le reste)."""
    X = np.atleast_2d(np.asarray(X, dtype=np.float32))
    return X / np.maximum(np.linalg.norm(X, axis=1, keepdims=True), 1e-9)


def par_fichier(scores: np.ndarray, fichier: np.ndarray, n: int) -> np.ndarray:
    """Plus haut score des fenêtres de chaque fichier (`fichier` : numéros de 0 à n - 1)."""
    out = np.full((n, *scores.shape[1:]), -np.inf, dtype=np.float32)
    np.maximum.at(out, fichier, scores)
    return out


def rangs_a_tour_de_role(S: np.ndarray) -> np.ndarray:
    """Ordre des lignes de `S` (ligne × exemple) quand chaque exemple propose sa ligne la plus
    ressemblante, puis chacun sa deuxième, etc. Une ligne proposée par deux exemples garde le
    meilleur de ses rangs ; à rang égal, la plus ressemblante passe d'abord."""
    ordre = np.argsort(-S, axis=0, kind="stable")
    rang = np.empty_like(ordre)
    np.put_along_axis(rang, ordre, np.arange(len(S))[:, None], axis=0)
    return np.lexsort((-S.max(axis=1), rang.min(axis=1)))


def apprendre(positifs: np.ndarray, fonds: np.ndarray) -> tuple[np.ndarray, float]:
    """(direction, constante) de la logistique des exemples contre les fonds, classes
    équilibrées, C imposé."""
    from sklearn.linear_model import LogisticRegression

    if not len(fonds):
        raise ValueError("aucune fenêtre de fond : la logistique demande un corpus")
    A = np.vstack([positifs, fonds])
    y = np.r_[np.ones(len(positifs), int), np.zeros(len(fonds), int)]
    modele = LogisticRegression(C=C_LOGISTIQUE, class_weight="balanced", max_iter=2000).fit(A, y)
    return modele.coef_[0].astype(np.float32), float(modele.intercept_[0])


def scores_logistique(
    X: np.ndarray, moitie: np.ndarray, positifs: np.ndarray, rng: np.random.Generator,
    negatifs: np.ndarray | None = None, n_fonds: int = N_FONDS, fonds_ok: np.ndarray | None = None,
) -> np.ndarray:  # fmt: skip
    """Score de chaque fenêtre de `X` (normée) : `positifs` contre des fonds tirés au hasard.

    `moitie` (0 ou 1, la même pour toutes les fenêtres d'un fichier) : chaque moitié est notée par
    le modèle dont les fonds viennent de l'autre. `negatifs` : fenêtres écoutées sans la cible,
    ajoutées aux fonds. `fonds_ok` : fenêtres qui peuvent servir de fond (défaut : toutes)."""
    out = np.zeros(len(X), dtype=np.float32)
    ok = np.ones(len(X), dtype=bool) if fonds_ok is None else fonds_ok
    for m in (0, 1):
        reserve = np.flatnonzero((moitie != m) & ok)
        if not len(reserve):  # un seul fichier, ou presque : tout le corpus sert
            reserve = np.flatnonzero(ok)
        fonds = X[np.sort(rng.choice(reserve, min(n_fonds, len(reserve)), replace=False))]
        if negatifs is not None and len(negatifs):
            fonds = np.vstack([fonds, negatifs])
        direction, constante = apprendre(positifs, fonds)
        notes = moitie == m
        out[notes] = (X @ direction)[notes] + constante
    return out


def requetes(exemples: np.ndarray, methode: str, fond: np.ndarray | None = None) -> np.ndarray:
    """Vecteurs normés auxquels comparer le corpus : chaque exemple, ou leur moyenne seule
    (« moyenne »). `fond` (moyenne du corpus) est d'abord retiré des exemples."""
    Q = exemples if fond is None else normer(exemples - fond)
    return normer(Q.mean(axis=0)) if methode == "moyenne" else Q


def cosinus(X: np.ndarray, Q: np.ndarray, fond: np.ndarray | None = None) -> np.ndarray:
    """Cosinus de chaque fenêtre de `X` (normée) avec chaque requête de `Q` (normée) ; avec `fond`,
    celui de `X - fond`, calculé sans copier `X` (un corpus tient à peine en mémoire)."""
    S = X @ Q.T
    if fond is None:
        return S
    longueur = np.sqrt(np.maximum(1 - 2 * (X @ fond) + float(fond @ fond), 1e-12))
    return (S - (Q @ fond)[None, :]) / longueur[:, None]


def scores_ressemblance(
    X: np.ndarray, exemples: np.ndarray, methode: str, fond: np.ndarray | None = None
) -> np.ndarray:
    """Ressemblance de chaque fenêtre de `X` (normée) aux `exemples` (normés). Une colonne pour
    « proche » et « moyenne », une par exemple pour « tour ». Avec `fond` (moyenne du corpus), elle
    est retirée des deux côtés d'abord."""
    S = cosinus(X, requetes(exemples, methode, fond), fond)
    return S if methode == "tour" else S.max(axis=1)


def quota_par_point(n: int) -> int:
    """Extraits au plus d'un même point d'écoute dans une file de `n` : trois sur dix. Mesuré sur
    trois jeux (PROTOCOLE.md, changements) : deux fois moins coûte déjà 37 % des sons trouvés."""
    return max(1, math.ceil(PART_POINT * n))


def varier(
    candidats: pd.DataFrame, n: int, quota: int | None = None, quota_jour: int | None = None
) -> pd.DataFrame:
    """Les `n` premiers de `candidats` (déjà classés, un par fichier), en variant les lieux.

    Colonnes lues : `point`, et si elles y sont `jour` et `heure`. Trois passages, du plus strict
    au plus large, chacun dans l'ordre du classement :
    1. au plus `quota` par point, `quota_jour` par point et jour, un par point, jour et heure ;
    2. au plus `quota` par point ;
    3. sans limite.
    La colonne `passage` dit auquel chaque ligne a été prise. Un jour ou une heure inconnus ne
    comptent pas comme un même moment."""
    c = candidats.reset_index(drop=True)
    quota = quota_par_point(n) if quota is None else quota
    quota_jour = max(1, quota // 2) if quota_jour is None else quota_jour
    jour = c["jour"] if "jour" in c else pd.Series([None] * len(c))
    heure = c["heure"] if "heure" in c else pd.Series([None] * len(c))
    passage = np.zeros(len(c), dtype=int)
    points: dict = {}
    jours: dict = {}
    heures: set = set()
    pris = 0
    for tour in (1, 2, 3):
        for i in range(len(c)):
            if pris >= n:
                break
            if passage[i]:
                continue
            p, j, h = c["point"].iat[i], jour.iat[i], heure.iat[i]
            connu, date = pd.notna(j) and pd.notna(h), pd.notna(j)
            if tour < 3 and points.get(p, 0) >= quota:
                continue
            if tour == 1 and (
                (date and jours.get((p, j), 0) >= quota_jour) or (connu and (p, j, h) in heures)
            ):
                continue
            passage[i] = tour
            pris += 1
            points[p] = points.get(p, 0) + 1
            if date:
                jours[(p, j)] = jours.get((p, j), 0) + 1
            if connu:
                heures.add((p, j, h))
    return c.assign(passage=passage)[passage > 0].reset_index(drop=True)


def intervalle_exact(positifs: int, n: int, niveau: float = 0.95) -> tuple[float, float]:
    """Intervalle exact (Clopper-Pearson) d'une proportion. Zéro positif : la borne basse vaut 0
    et la borne haute est celle d'un seul côté (règle de trois : environ 3 / n)."""
    from scipy.stats import beta

    if not 0 <= positifs <= n or n < 1:
        raise ValueError(f"{positifs} positifs sur {n} : impossible")
    a = 1 - niveau
    if positifs == 0:
        return 0.0, float(1 - a ** (1 / n))
    if positifs == n:
        return float(a ** (1 / n)), 1.0
    bas = beta.ppf(a / 2, positifs, n - positifs + 1)
    return float(bas), float(beta.ppf(1 - a / 2, positifs + 1, n - positifs))
