"""Les réglages comparés et les essais de diagnostic (PROTOCOLE.md), sans lecture de fichier.

Les têtes viennent de scripts/tete_partant_de_perch/tete_perch_modele.py : la logistique L2 de
scikit-learn, avec ou sans une colonne libre qui porte le logit de Perch.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

import numpy as np
import tete_perch_modele as M
from scipy.linalg import cho_factor, cho_solve
from scipy.special import expit
from scipy.stats import rankdata

C_FIXE, N_REFERENCE = 1e-3, 100  # le réglage actuel, et l'effectif où les deux C se valent
C_PRESQUE_NUL = 1e-6
GRILLE = (*M.GRILLE, 10.0)
PAQUETS = 5


def c_par_effectif(n: int) -> float:
    return C_FIXE * N_REFERENCE / n


@dataclass
class Ecoutes:
    """Les fenêtres des extraits écoutés ; `extrait` et `point` sont donnés par fenêtre."""

    X: np.ndarray
    z: np.ndarray  # logit de Perch
    y: np.ndarray
    extrait: np.ndarray
    point: np.ndarray

    def prendre(self, extraits: np.ndarray) -> Ecoutes:
        i = np.flatnonzero(np.isin(self.extrait, extraits))
        return Ecoutes(self.X[i], self.z[i], self.y[i], self.extrait[i], self.point[i])


@dataclass
class Lineaire:
    """Tête ramenée dans l'espace de départ : `X @ w + a * z + b`."""

    w: np.ndarray
    a: float
    b: float


def resoudre(
    K: np.ndarray, y: np.ndarray, poids: np.ndarray, C: tuple, libre: np.ndarray | None = None
) -> dict[float, tuple[np.ndarray, float, float]]:
    """Même problème que `tete_perch_modele.ajuster`, par la méthode de Newton sur les produits
    scalaires K = Z·Zᵀ : {C : (alpha, a, b)}, avec w = Zᵀ·alpha. Chaque C part de la solution du
    précédent, ce qui rend toute la grille trois fois plus rapide qu'un calcul par C."""
    t, n = 2.0 * np.asarray(y) - 1.0, len(y)
    U = np.ones((n, 1)) if libre is None else np.column_stack([np.ones(n), libre])
    L = np.diag([0.0, M.PRIOR_A**-2][: U.shape[1]])
    alpha, beta, sortie = np.zeros(n), np.zeros(U.shape[1]), {}

    def perte(al, be, c):
        Ka = K @ al
        return float(poids @ np.logaddexp(0, -t * (Ka + U @ be)) + al @ Ka / (2 * c)
                     + be @ L @ be / 2)  # fmt: skip

    for c in sorted(C):
        avant = perte(alpha, beta, c)
        for _ in range(100):
            f = K @ alpha + U @ beta
            p = expit(-t * f)
            H = np.maximum(poids * p * (1 - p), 1e-10)
            cible = f + poids * t * p / H
            facteur = cho_factor(K + np.diag(1 / (c * H)), lower=True, check_finite=False)
            AU, Ac = np.split(cho_solve(facteur, np.column_stack([U, cible]), check_finite=False),
                              [U.shape[1]], axis=1)  # fmt: skip
            be = np.linalg.solve(U.T @ AU + c * L, U.T @ Ac[:, 0])
            al = Ac[:, 0] - AU @ be
            pas = 1.0
            while True:
                essai = alpha + pas * (al - alpha), beta + pas * (be - beta)
                apres = perte(*essai, c)
                if apres <= avant + 1e-12 * abs(avant) or pas < 1e-6:
                    break
                pas /= 2
            (alpha, beta), gain, avant = essai, avant - apres, apres
            if gain <= 1e-8 * avant:
                break
        sortie[c] = (alpha, float(beta[1]) if libre is not None else 0.0, float(beta[0]))
    # `a` ne peut pas être négatif : le problème est convexe, la borne est alors atteinte
    nuls = [c for c, (_, a, _) in sortie.items() if a < 0]
    return sortie | (resoudre(K, y, poids, tuple(nuls)) if nuls else {})


class Ajusteur:
    """Ajuste des têtes sur les mêmes écoutes : centrage et produits scalaires faits une fois."""

    def __init__(self, e: Ecoutes, poids: np.ndarray | None = None):
        self.e = e
        self.poids = M.poids_classes(e.y) if poids is None else poids
        self.moyenne, self.echelle = M.moments(e.X)
        self.Z = (e.X - self.moyenne) / self.echelle
        self.K = (self.Z @ self.Z.T).astype(np.float64)
        m, s = M.moments(e.z[:, None], self.poids)
        self.mz, self.ez = float(m[0]), float(s[0])
        self.u = (e.z - self.mz) / self.ez

    def __call__(self, C: tuple, perch: bool) -> dict[float, Lineaire]:
        sortie = {}
        for c, (alpha, a, b) in resoudre(self.K, self.e.y, self.poids, C,
                                         self.u if perch else None).items():  # fmt: skip
            w = (alpha.astype(np.float32) @ self.Z) / self.echelle
            a /= self.ez
            sortie[c] = Lineaire(w, a, b - float(self.moyenne @ w) - a * self.mz)
        return sortie

    def choisir(self, perch: bool, ap: Callable, rng: np.random.Generator) -> float:
        """C qui donne la meilleure AP par extrait quand des points d'écoute entiers sont écartés.
        Tous les paquets sont notés ensemble ; à égalité, le plus petit C."""
        e = self.e
        paquet = paquets(e.y, e.point, rng)
        if paquet is None:
            return C_FIXE
        _, rang, extrait = np.unique(e.extrait, return_index=True, return_inverse=True)
        s = {C: np.empty(len(e.y)) for C in GRILLE}
        for k in np.unique(paquet):
            a, v = np.flatnonzero(paquet != k), np.flatnonzero(paquet == k)
            for C, (alpha, pente, b) in resoudre(
                self.K[np.ix_(a, a)], e.y[a], M.poids_classes(e.y[a]), GRILLE,
                self.u[a] if perch else None,
            ).items():  # fmt: skip
                s[C][v] = self.K[np.ix_(v, a)] @ alpha + pente * self.u[v] + b
        notes = {}
        for C in GRILLE:
            haut = np.full(len(rang), -np.inf)
            np.maximum.at(haut, extrait, s[C])
            notes[C] = ap(e.y[rang], haut)
        sommet = max(notes.values())
        return min(C for C, v in notes.items() if v >= sommet - 1e-9)


def paquets(y: np.ndarray, point: np.ndarray, rng) -> np.ndarray | None:
    """Paquet de chaque ligne : des points d'écoute entiers, ceux qui portent la cible répartis
    d'abord. None si l'apprentissage n'aurait pas toujours les deux classes."""
    noms = rng.permutation(np.unique(point.astype(str)))
    avec = np.isin(noms, np.unique(point[y == 1].astype(str)))
    k = min(PAQUETS, int(avec.sum()))
    if k < 2:
        return None
    ordre = np.concatenate([noms[avec], noms[~avec]])
    numero = {p: i % k for i, p in enumerate(ordre)}
    paquet = np.array([numero[p] for p in point.astype(str)])
    if any(len(np.unique(y[paquet != j])) < 2 for j in range(k)):
        return None
    return paquet


def moyenne_des_rangs(jeu: np.ndarray, *notes: np.ndarray) -> np.ndarray:
    """Dans chaque jeu, moyenne des rangs donnés par chaque note (ex æquo : rang moyen)."""
    r = np.zeros(len(jeu))
    for j in np.unique(jeu):
        i = np.flatnonzero(jeu == j)
        r[i] = np.mean([rankdata(n[i]) for n in notes], axis=0)
    return r


# --- Diagnostics ----------------------------------------------------------------------------------


def eloignes(X: np.ndarray, k: int, rng) -> np.ndarray:
    """`k` lignes les plus éloignées les unes des autres, en cosinus : chaque nouvelle ligne est la
    plus loin de celles déjà prises (Gonzalez 1985)."""
    V = X / np.linalg.norm(X, axis=1, keepdims=True)
    pris = [int(rng.integers(len(V)))]
    proche = V @ V[pris[0]]
    while len(pris) < k:
        proche[pris] = np.inf
        pris.append(int(np.argmin(proche)))
        proche = np.maximum(proche, V @ V[pris[-1]])
    return np.array(pris)


def tirer(pos: np.ndarray, neg: np.ndarray, n: int, part: float, rng) -> np.ndarray:
    """`n` extraits dont une part `part` de positifs, au moins un et au plus ce qui existe."""
    k = int(np.clip(round(n * part), 1, min(len(pos), n - 1)))
    return np.concatenate([rng.choice(pos, k, replace=False),
                           rng.choice(neg, n - k, replace=False)])  # fmt: skip


def essais(
    cent: np.ndarray, tous: np.ndarray, y: np.ndarray, X: np.ndarray, rng, tirages: int = 3
) -> dict[str, list[np.ndarray]]:
    """Extraits appris dans chaque essai. `cent` : les cent premières écoutes, contenues ou non
    dans `tous` ; `y` et `X` : étiquette et embedding moyen de tout le terrain. `points_egaux`
    garde `tous` : il ne change que les poids."""
    pos, neg = tous[y[tous] == 1], tous[y[tous] == 0]
    pos1, neg1 = cent[y[cent] == 1], cent[y[cent] == 0]
    terrain = np.flatnonzero(y == 0)
    fois, moitie = range(tirages), len(neg) // 2
    return {
        "complet": [tous],
        "sous100": [tirer(pos, neg, len(cent), y[tous].mean(), rng) for _ in fois],
        "sous100_part": [tirer(pos, neg, len(cent), y[cent].mean(), rng) for _ in fois],
        "points_egaux": [tous],
        "neg_moitie": [np.r_[pos, rng.choice(neg, moitie, replace=False)] for _ in fois],
        "neg_varies": [np.r_[pos, neg[eloignes(X[neg], moitie, rng)]] for _ in fois],
        "neg_hasard": [np.r_[pos, rng.choice(terrain, len(neg), replace=False)] for _ in fois],
        "pos100_neg400": [np.r_[pos1, neg]],
        "pos400_neg100": [np.r_[pos, neg1]],
    }


def echanges(
    cent: np.ndarray,
    tous: np.ndarray,
    y: np.ndarray,
    X: np.ndarray,
    point: np.ndarray,
    rng,
    tirages: int = 3,
) -> dict[str, list[np.ndarray]]:
    """Second contrôle après coup (fin de PROTOCOLE.md). Les essais en `cent_` gardent les nombres
    de positifs et de négatifs des cent premières écoutes et n'échangent qu'une classe, ou les deux.
    Les essais en `tous_` partent de toutes les écoutes et ne changent que les négatifs."""
    pos, neg = tous[y[tous] == 1], tous[y[tous] == 0]
    pos1, neg1 = cent[y[cent] == 1], cent[y[cent] == 0]
    terrain = np.flatnonzero(y == 0)
    fois, moitie = range(tirages), len(neg) // 2

    def parmi(lot, n):
        return rng.choice(lot, n, replace=False)

    def memes_points():
        """Autant de négatifs au hasard que `neg` en a, point d'écoute par point d'écoute."""
        noms, k = np.unique(point[neg], return_counts=True)
        return np.concatenate([parmi(terrain[point[terrain] == q], n)
                               for q, n in zip(noms, k, strict=True)])  # fmt: skip

    V = X / np.linalg.norm(X, axis=1, keepdims=True)
    loin = neg[np.argsort(V[neg] @ V[pos].mean(0), kind="stable")[:moitie]]
    return {
        "cent": [cent],
        "cent_pos400": [np.r_[parmi(pos, len(pos1)), neg1] for _ in fois],
        "cent_neg400": [np.r_[pos1, parmi(neg, len(neg1))] for _ in fois],
        "cent_deux400": [np.r_[parmi(pos, len(pos1)), parmi(neg, len(neg1))] for _ in fois],
        "cent_neg_hasard": [np.r_[pos1, parmi(terrain, len(neg1))] for _ in fois],
        "cent_pos400_neg_hasard": [np.r_[parmi(pos, len(pos1)), parmi(terrain, len(neg1))]
                                   for _ in fois],
        "tous": [tous],
        "tous_neg_moitie": [np.r_[pos, parmi(neg, moitie)] for _ in fois],
        "tous_neg_loin": [np.r_[pos, loin]],
        "tous_neg_hasard_points": [np.r_[pos, memes_points()] for _ in fois],
    }  # fmt: skip


def au_hasard(
    cent: np.ndarray, n: int, y: np.ndarray, rng, tirages: int = 3
) -> dict[str, list[np.ndarray]]:
    """Troisième contrôle après coup : aucun score. `cent_classes_hasard` garde les nombres de
    positifs et de négatifs des cent premières écoutes ; `tous_positifs` prend tous les positifs du
    terrain (la moitié des `n` écoutes au plus) et complète par des négatifs."""
    avec, sans = np.flatnonzero(y == 1), np.flatnonzero(y == 0)
    k, tout = int(y[cent].sum()), min(len(avec), n // 2)

    def lot(pos, taille):
        return np.r_[rng.choice(avec, pos, replace=False),
                     rng.choice(sans, taille - pos, replace=False)]  # fmt: skip

    return {
        "cent": [cent],
        "cent_classes_hasard": [lot(k, len(cent)) for _ in range(tirages)],
        "tous_positifs": [lot(tout, n) for _ in range(tirages)],
    }


def ressemblance(X: np.ndarray) -> float:
    """Cosinus moyen entre deux lignes différentes."""
    V = X / np.linalg.norm(X, axis=1, keepdims=True)
    n = len(V)
    return float((np.sum(V.sum(0) ** 2) - n) / (n * (n - 1))) if n > 1 else float("nan")


def points_effectifs(point: np.ndarray) -> float:
    """Nombre de points d'écoute de même poids qui donneraient la même concentration (inverse de
    la somme des carrés des parts, Simpson 1949)."""
    if not len(point):
        return 0.0
    p = np.unique(point, return_counts=True)[1] / len(point)
    return float(1 / np.sum(p**2))
