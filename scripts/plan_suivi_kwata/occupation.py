"""Estimation de la part des lieux occupés à partir de jours avec et sans détection."""

from functools import cache

import numpy as np
from scipy.special import gammaln
from scipy.stats import chi2

_P = np.linspace(0.0005, 0.9995, 2000)


def mackenzie(lieux_positifs, jours_positifs, lieux: int, jours: int):
    """Maximum de vraisemblance du modèle de MacKenzie et al. (2002), p constante : (part, p).

    Pour chaque lieu au moins une fois positif, le nombre de jours positifs suit une loi binomiale
    privée du zéro ; sa moyenne donne p, puis la part. Si la part dépasse 1, elle est mise à 1.
    """
    n, total = np.asarray(lieux_positifs, float), np.asarray(jours_positifs, float)
    etoile = 1 - (1 - _P) ** jours
    with np.errstate(divide="ignore", invalid="ignore"):
        p = np.interp(total / n, _P * jours / etoile, _P)
        part = n / lieux / (1 - (1 - p) ** jours)
    sature = part > 1
    part = np.where(n == 0, 0.0, np.where(sature, 1.0, part))
    p = np.where(n == 0, np.nan, np.where(sature, total / (lieux * jours), p))
    return part, p


@cache
def intervalle(lieux_positifs: int, jours_positifs: int, lieux: int, jours: int, niveau=0.95):
    """Intervalle de vraisemblance profilée pour la part des lieux occupés."""
    psi = np.linspace(0, 1, 401)[:, None]
    p = np.linspace(0.0025, 0.9975, 400)[None, :]
    n, total = lieux_positifs, jours_positifs
    with np.errstate(divide="ignore", invalid="ignore"):
        lv = (
            (n * np.log(psi) if n else 0)
            + total * np.log(p)
            + (n * jours - total) * np.log1p(-p)
            + ((lieux - n) * np.log(1 - psi + psi * (1 - p) ** jours) if lieux > n else 0)
        )
    profil = np.nan_to_num(lv, nan=-np.inf).max(1)
    dedans = psi[profil >= profil.max() - chi2.ppf(niveau, 1) / 2, 0]
    return float(dedans.min()), float(dedans.max())


def ecart_type_theorique(part: float, p: float, lieux: int, jours: int) -> float:
    """Écart-type à grand effectif, modèle à p constante (MacKenzie et Royle 2005)."""
    etoile = 1 - (1 - p) ** jours
    perte = (1 - etoile) / (etoile - jours * p * (1 - p) ** (jours - 1))
    return float(np.sqrt(part / lieux * (1 - part + perte)))


class RoyleLink:
    """Modèle de Royle et Link (2006) : jours positifs aussi dans les lieux vides, avec p10 < p11.

    Maximum cherché sur une grille, ce qui évite les maxima locaux.
    """

    def __init__(self, jours: int):
        psi = np.linspace(0, 1, 51)
        # Les deux grilles montent jusqu'à presque 1 : plus courte, celle de p10 forçait psi à 1
        # quand tous les jours sont positifs, alors que toutes les parts se valent.
        haut = [0.99, 0.995, 0.999, 0.9999, 0.99999]
        p11 = np.r_[0.01, np.linspace(0.02, 0.98, 49), haut, 0.999999]
        p10 = np.r_[0, 0.002, 0.005, 0.01, np.linspace(0.02, 0.98, 49), haut]
        self.psi = psi
        g = np.array(np.meshgrid(psi, p11, p10, indexing="ij")).reshape(3, -1)
        self.grille = g[:, g[2] < g[1]]
        y = np.arange(jours + 1)
        comb = np.exp(gammaln(jours + 1) - gammaln(y + 1) - gammaln(jours - y + 1))
        psi, p11, p10 = (v[:, None] for v in self.grille)
        melange = psi * p11**y * (1 - p11) ** (jours - y) + (1 - psi) * p10**y * (1 - p10) ** (
            jours - y
        )
        self.log = np.log(np.maximum(comb * melange, 1e-300)).astype(np.float32)

    def part(self, effectifs) -> float:
        """Part des lieux occupés, d'après le nombre de lieux ayant 0, 1, … J jours positifs."""
        return float(self.grille[0, np.argmax(self.log @ np.asarray(effectifs, np.float32))])

    def plage(self, effectifs, niveau=0.95):
        """Intervalle de vraisemblance profilée ; (0, 1) quand les données ne disent rien."""
        lv = self.log @ np.asarray(effectifs, np.float32)
        profil = lv.reshape(len(self.psi), -1).max(1)  # mêmes couples (p11, p10) pour chaque psi
        dedans = self.psi[profil >= profil.max() - chi2.ppf(niveau, 1) / 2]
        return float(dedans.min()), float(dedans.max())
