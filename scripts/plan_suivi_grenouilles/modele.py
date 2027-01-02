"""Chance d'enregistrer puis de remarquer une espèce présente, et ce que vaut un silence.

Calculs seuls, sans fichier : les hypothèses et leurs sources sont dans HYPOTHESES.md.
"""

from __future__ import annotations

from dataclasses import dataclass, replace

import numpy as np
from scipy.optimize import brentq
from scipy.special import betaln, gammaln
from scipy.stats import binom

CENTRES = {"espedeus": 2.75, "dewynteri": 3.52, "degranvillei": 3.61, "surinamensis": 4.89}  # kHz
PERTE_FORET = 0.018  # dB par kHz et par mètre (Haupert et al. 2023, sonomètre, Guyane)
EAU = {"calme": 35.0, "vive": 50.0, "chute": 65.0}  # dB à 1 m, dans la bande du chant (supposé)
BERGE_M = 2.0  # distance des mâles à l'eau
PLUIE = {1: .75, 2: .75, 3: .75, 4: .75, 5: .75, 6: .75, 7: .5, 8: .35, 9: .35, 10: .35, 11: .5,
         12: .75}  # part des jours avec pluie dans les 24 h (supposé)
SAISON = {1: 1, 2: 1, 3: 1, 4: 1, 5: .5, 6: .5, 7: .1, 8: .1, 9: .1, 10: .1, 11: .5, 12: .5}
FORTES = {"deux pics": (6, 7, 8, 15, 16), "milieu de journée": (11, 12, 13),
          "régulier": tuple(range(5, 19))}  # fmt: skip


@dataclass(frozen=True)
class Scenario:
    """Un jeu d'hypothèses pour les *Anomaloglossus*."""

    niveau_db: float  # niveau du chant à 1 m
    males_100m: float  # mâles chanteurs par 100 m de crique occupée
    jour_pluie: float  # chance qu'un jour de pluie, en saison forte, soit un jour de chant
    activite: float  # part du temps chantée aux heures fortes, un jour de chant
    correlation: float = 0.3  # entre les jours d'une même pose
    creux: float = 1 / 3  # activité hors des heures fortes, relative
    seance_min: float = 5.0
    lecteur: float = 0.9
    panne: float = 0.05


SCENARIOS = {
    "défavorable": Scenario(60, 1.0, 0.3, 0.10),
    "central": Scenario(70, 3.0, 0.6, 0.25),
    "favorable": Scenario(80, 10.0, 0.9, 0.50),
}


def scenario(espece: str, nom: str) -> Scenario:
    """Scénario d'une espèce : les deux espèces « en danger critique » sont deux fois plus rares."""
    s = SCENARIOS[nom]
    return s if espece == "surinamensis" else replace(s, males_100m=s.males_100m / 2)


# --- distance ------------------------------------------------------------------------------


def niveau_recu(niveau_1m: float, r: float, khz: float, perte: float = PERTE_FORET) -> float:
    return niveau_1m - 20 * np.log10(r) - perte * khz * (r - 1)


def bruit_total(foret_db: float, eau_db: float, distance_eau: float) -> float:
    """Forêt et ruisseau ajoutés en puissance ; le ruisseau, ligne de bruit, perd 3 dB par
    doublement de la distance."""
    eau = eau_db - 10 * np.log10(max(distance_eau, 1.0))
    return float(10 * np.log10(10 ** (foret_db / 10) + 10 ** (eau / 10)))


def portee(niveau_1m: float, bruit_db: float, khz: float, ecart_db: float = 0.0) -> float:
    """Distance (m) où le chant passe sous bruit + écart ; 0 s'il y est déjà à 1 m."""
    def marge(r):
        return niveau_recu(niveau_1m, r, khz) - bruit_db - ecart_db

    return 0.0 if marge(1.0) <= 0 else float(brentq(marge, 1.0, 5000.0))


def portee_corrigee(portee_son_m: float, niveau_son_db: float = 70.0,
                    niveau_chant_db: float = 60.0) -> float:
    """Portée du chant déduite de celle d'un son pur émis plus fort que lui.

    La distance est divisée par 10^(écart/20), soit 3,2 pour 10 dB. C'est prudent : sur le trajet
    plus court, la forêt absorbe aussi moins. Un chant plus fort que le son ne rallonge rien.
    """
    return portee_son_m / 10 ** (max(niveau_son_db - niveau_chant_db, 0.0) / 20)


def berge_entendue(portee_m: float, distance_eau: float) -> float:
    """Longueur de berge (m) à portée d'un micro posé du même côté que les mâles."""
    ecart = abs(distance_eau - BERGE_M)
    return 2 * float(np.sqrt(max(portee_m**2 - ecart**2, 0.0)))


def chance_male_a_portee(males_100m: float, longueur_m: float) -> float:
    return 1 - float(np.exp(-males_100m * longueur_m / 100))


# --- une journée ---------------------------------------------------------------------------


def activite(heure: int, horaire: str, s: Scenario) -> float:
    if not 5 <= heure < 19:
        return 0.0
    return s.activite * (1.0 if heure in FORTES[horaire] else s.creux)


def silence_du_jour(debuts_min, duree_min: float, horaire: str, s: Scenario) -> float:
    """Chance qu'aucun fichier n'attrape un chant remarqué, un jour de chant, mâle à portée.

    Le mâle alterne séances de chant et silences (durées exponentielles). `debuts_min` : minutes
    depuis minuit, croissantes. On suit la chance jointe « rien remarqué jusqu'ici et il chante /
    se tait ». Un fichier sur une séance est remarqué avec la chance `lecteur`.
    """
    chante, tait, fin = 0.0, 1.0, None
    for d in debuts_min:
        a = activite(int(d // 60) % 24, horaire, s)
        if a <= 0:
            continue
        vers_chant = a / ((1 - a) * s.seance_min)  # par minute
        vers_silence = 1 / s.seance_min
        total = chante + tait
        if fin is None:
            chante, tait = a * total, (1 - a) * total
        else:
            oubli = np.exp(-(vers_chant + vers_silence) * (d - fin))
            chante = a * total + (chante - a * total) * oubli
            tait = total - chante
        muet = tait * np.exp(-vers_chant * duree_min)  # se tait du début à la fin du fichier
        manque = (1 - s.lecteur) * (chante + tait - muet)
        # un fichier manqué laisse le mâle dans un état proche de l'équilibre
        chante, tait = a * manque, muet + (1 - a) * manque
        fin = d + duree_min
    return float(chante + tait)


def debuts(plages, duree_min: float, toutes_les_min: float) -> np.ndarray:
    """Débuts des fichiers, en minutes, pour des plages (heure de début, heure de fin)."""
    if toutes_les_min < duree_min:
        raise ValueError("la période est plus courte que le fichier")
    return np.concatenate([np.arange(a * 60, b * 60 - duree_min + 1e-9, toutes_les_min)
                           for a, b in plages])  # fmt: skip


def chance_jour_de_chant(mois: int, s: Scenario, pluie: bool | None = None) -> float:
    p = PLUIE[mois] if pluie is None else float(pluie)
    return SAISON[mois] * s.jour_pluie * (p + (1 - p) / 2)


# --- une pose ------------------------------------------------------------------------------


def _moment_beta(q: float, rho: float, k: np.ndarray, n: int) -> np.ndarray:
    """E[C(n,k) Q^k (1-Q)^(n-k)], Q de moyenne q et de corrélation rho."""
    if q <= 0:
        return (k == 0).astype(float)
    if q >= 1 or rho <= 0:
        return binom.pmf(k, n, min(q, 1.0))
    t = 1 / rho - 1
    a, b = q * t, (1 - q) * t

    c = gammaln(n + 1) - gammaln(k + 1) - gammaln(n - k + 1)
    return np.exp(c + betaln(a + k, b + n - k) - betaln(a, b))


def chance_de_manquer(points: int, jours: int, p_portee: float, silence: float, q: float,
                      s: Scenario, poses: int = 1) -> float:
    """Chance de ne rien entendre alors que l'espèce est là.

    Les points couvrent des bouts de berge différents (mâles indépendants), fixes pour toutes les
    poses ; les jours de chant sont communs à tous les points ; deux poses éloignées de plusieurs
    semaines ont des jours de chant indépendants.
    """
    j = np.arange(points + 1)
    p_j = binom.pmf(j, points, p_portee * (1 - s.panne))
    k = np.arange(jours + 1)
    p_k = _moment_beta(q, s.correlation, k, jours)
    rate = ((silence ** np.outer(j, k)) * p_k).sum(axis=1) ** poses
    return float((p_j * rate).sum())


def presence_apres_silence(avant: float, manque: float) -> float:
    """Règle de Bayes : chance que l'espèce soit là quand on n'a rien entendu."""
    return avant * manque / (avant * manque + 1 - avant)


# --- P. espedeus, d'après Courtois et al. 2016 -----------------------------------------------

P_SOIR, P_MATIN = 0.882, 0.711
MINUTES_LUES = 40 * 20 / 60  # 40 extraits de 20 s par passage de 2 h


def manque_espedeus(points: int, jours: int, soir=True, matin=True, rarete: float = 1.0,
                    correlation: float = 0.1, saison: float = 1.0, poses: int = 1,
                    jours_communs: bool = True) -> float:
    """`rarete` : nombre de mâles rapporté à celui de l'étude (0,1 = dix fois moins). `saison` :
    part des jours qui sont des jours de chant.

    `jours_communs` : une bonne ou une mauvaise période vaut pour tous les points à la fois, comme
    pour les *Anomaloglossus* (prudent). Sinon chaque point tire ses jours à part (optimiste). Les
    deux poses, éloignées, sont indépendantes. Un point sans aucun mâle n'est pas traité à part.
    """
    m = 1.0
    if soir:
        m *= (1 - P_SOIR) ** rarete
    if matin:
        m *= (1 - P_MATIN) ** rarete
    k = np.arange(jours + 1)  # jours de chant de la pose
    p_k = _moment_beta(saison, correlation, k, jours)
    ensemble = points if jours_communs else 1
    rien = [_moment_beta(1 - m, correlation, np.array([0]), int(i) * ensemble)[0] for i in k]
    return float(p_k @ np.array(rien)) ** (poses * points // ensemble)


# --- matériel ------------------------------------------------------------------------------

MINI2_MW = {24000: (74, 56), 32000: (85, 63), 48000: (84, 74)}  # qualité max., économe (notice)
MINI2_WH = {"8 piles AA alcalines": 530 * 0.056, "6 accus lithium-ion": 1330 * 0.056}  # notice
MINI2_VEILLE_MW = 2.0
AUDIOMOTH_H = {16000: 224, 32000: 189, 48000: 161}  # 3 AA alcalines, 21 °C (Lapp et al. 2023)
AUDIOMOTH_WH = 9.0  # énergie supposée de 3 piles AA, pour compter la veille
AUDIOMOTH_VEILLE_MW = 1.0  # supposé, prudent : aucune valeur lue
MARGE = 0.8  # on ne compte que 80 % des piles (chaleur, humidité, carte gourmande)


def autonomie_jours(heures_par_jour: float, sr: int = 48000) -> dict[str, float]:
    """Jours d'autonomie, marge comprise, pour chaque appareil."""
    h = heures_par_jour
    out = {}
    for piles, wh in MINI2_WH.items():
        jour = h * MINI2_MW[sr][0] + (24 - h) * MINI2_VEILLE_MW
        out[f"Song Meter Mini 2, {piles}"] = MARGE * wh * 1000 / jour
    jour = h / AUDIOMOTH_H[sr] + (24 - h) * AUDIOMOTH_VEILLE_MW / 1000 / AUDIOMOTH_WH
    out["AudioMoth, 3 piles AA alcalines"] = MARGE / jour
    return out


def go_par_jour(heures_par_jour: float, sr: int = 48000, canaux: int = 1) -> float:
    """WAV 16 bits non compressé."""
    return heures_par_jour * 3600 * sr * 2 * canaux / 1e9
