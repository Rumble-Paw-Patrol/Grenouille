"""Cris entendus par des enregistreurs dans des domaines de kwata simulés, et détecteur.

Les hypothèses et leurs sources sont dans PROTOCOLE.md. Longueurs en mètres, durées en heures.
"""

from dataclasses import dataclass

import numpy as np
from scipy.stats import norm

COTE = float(np.sqrt(255e4))  # lieu carré de 255 ha
EXTRAITS_PAR_HEURE = 1200  # extraits de 3 s
FAUSSES_PUBLIEES = 52248 / 35805  # fausses alarmes par heure, Lawson et al. 2023


@dataclass(frozen=True)
class Scenario:
    """Un jeu d'hypothèses ; les valeurs par défaut sont le scénario central."""

    portee: float = 100.0
    rythme: float = 1.0  # hennissements par animal et par heure
    groupe: int = 20
    sous_groupe: float = 2.5
    serie: float = 3.0  # cris par série, en moyenne (loi géométrique)
    trajet: float = 2000.0  # par jour
    part_domaine: float = 1.0  # part de la surface fréquentée
    debut: float = 6.0
    heures: float = 12.0  # heures enregistrées par jour, à partir du début
    pause: tuple[float, float] = (0.0, 0.0)  # plage non enregistrée, entre debut et la fin
    d: float = 3.703  # écart des scores du détecteur « publié »
    sosies: float = 0.0  # part des fausses alarmes notées comme de vrais cris


def ecart_detecteur(rappel: float, fausses_par_heure: float) -> float:
    """Écart entre les scores d'un cri et du fond, réglé sur des résultats publiés."""
    return float(norm.isf(fausses_par_heure / EXTRAITS_PAR_HEURE) + norm.ppf(rappel))


def seuil(fausses_par_heure: float) -> float:
    return float(norm.isf(fausses_par_heure / EXTRAITS_PAR_HEURE))


def cris_entendus(sc: Scenario, groupe, dx, dy, jours: int, rng, pas_h: float = 0.5):
    """Nombre de cris entendus, par paire (groupe, point) et par jour.

    `groupe` donne le numéro du groupe de chaque paire ; `dx`, `dy` la place du point depuis le coin
    du lieu de ce groupe (elle peut tomber dehors). Une même série est entendue par tous les points
    à portée : deux points proches partagent donc leurs cris.
    """
    groupe, dx, dy = (np.asarray(a) for a in (groupe, dx, dy))
    n_groupes = int(groupe.max()) + 1 if len(groupe) else 0
    n_sous = max(1, round(sc.groupe / sc.sous_groupe))
    total = np.zeros((len(groupe), jours), np.int32)
    if not n_groupes:
        return total
    # Zone fréquentée : carré placé au hasard dans le lieu, commun à tout le groupe.
    cote = COTE * np.sqrt(sc.part_domaine)
    coin = rng.uniform(0, COTE - cote, (n_groupes, 2)) if cote < COTE else np.zeros((n_groupes, 2))
    px, py = (dx - coin[groupe, 0])[:, None], (dy - coin[groupe, 1])[:, None]
    x, y = rng.uniform(0, cote, (2, n_groupes, n_sous))
    cap = rng.uniform(0, 2 * np.pi, (n_groupes, n_sous))
    n_pas = round(12 / pas_h)  # les animaux bougent de 6 h à 18 h
    longueur = sc.trajet / n_pas
    series_par_pas = sc.groupe / n_sous * sc.rythme * pas_h / sc.serie
    r2 = sc.portee**2
    for t in range(jours * n_pas):
        cap += rng.normal(0, 0.7, cap.shape)
        x += longueur * np.cos(cap)
        y += longueur * np.sin(cap)
        for v, demi_tour in ((x, lambda c: np.pi - c), (y, lambda c: -c)):
            dehors = (v < 0) | (v > cote)
            np.abs(v, out=v)
            v[v > cote] = 2 * cote - v[v > cote]
            cap[dehors] = demi_tour(cap[dehors])
        heure = 6 + (t % n_pas) * pas_h
        if not sc.debut <= heure < sc.debut + sc.heures or sc.pause[0] <= heure < sc.pause[1]:
            continue
        series = rng.poisson(series_par_pas, x.shape)
        cris = np.where(
            series > 0,
            series + rng.negative_binomial(np.maximum(series, 1), 1 / sc.serie),
            0,
        )
        a_portee = (x[groupe] - px) ** 2 + (y[groupe] - py) ** 2 <= r2
        total[:, t // n_pas] += (cris[groupe] * a_portee).sum(1, dtype=np.int32)
    return total


def points_du_lieu(n_lieux: int, rng):
    """Neuf points par lieu, un par case d'une grille de 3 sur 3, dans un ordre tiré au hasard.

    Les m premiers points forment un plan à m points étalés dans le lieu.
    """
    cases = rng.permuted(np.tile(np.arange(9), (n_lieux, 1)), axis=1)
    bruit = rng.uniform(0, 1, (2, n_lieux, 9))
    return (cases % 3 + bruit[0]) * COTE / 3, (cases // 3 + bruit[1]) * COTE / 3


def bibliotheque(sc: Scenario, n_lieux: int, jours: int, rng):
    """Cris entendus dans des lieux occupés : tableau (lieux, 9 points, jours)."""
    x, y = points_du_lieu(n_lieux, rng)
    g = np.repeat(np.arange(n_lieux), 9)
    return cris_entendus(sc, g, x.ravel(), y.ravel(), jours, rng).reshape(n_lieux, 9, jours)


def meilleur_score(cris, d: float, rng):
    """Plus haut score parmi n cris indépendants ; moins l'infini s'il n'y en a pas."""
    u = rng.uniform(size=np.shape(cris))
    with np.errstate(divide="ignore"):
        # log(1 - u^(1/n)) reste précis quand n est grand
        q = -np.expm1(np.log(u) / np.maximum(cris, 1))
    return np.where(np.asarray(cris) > 0, norm.isf(q) + d, -np.inf)


def rang_premier_cri(cris, heures, d: float, rng, sosies=0.0):
    """Rang du premier vrai cri quand on écoute du plus haut score au plus bas (1 = tout premier).

    `sosies` : part des fausses alarmes dues à des sons qui reçoivent les mêmes scores que les vrais
    cris (un autre animal, par exemple) ; le reste vient de la queue de la loi du fond. Les deux
    parts sont réglées pour donner le même nombre de fausses alarmes au seuil publié.
    """
    s = meilleur_score(cris, d, rng)
    repere = seuil(FAUSSES_PUBLIEES)
    fond = EXTRAITS_PAR_HEURE * norm.sf(s)
    semblables = FAUSSES_PUBLIEES * norm.sf(s - d) / norm.sf(repere - d)
    devant = rng.poisson(heures * ((1 - sosies) * fond + sosies * semblables))
    return np.where(np.asarray(cris) > 0, devant + 1, np.iinfo(np.int64).max)


def part_traversee(part: float, cote: float) -> float:
    """Part des carrés de `cote` mètres posés au hasard que recoupe au moins un domaine occupé.

    Un carré plus petit qu'un domaine en recoupe 1, 2 ou 4, chacun occupé avec la chance `part`.
    """
    f, vide = cote / COTE, 1 - part
    return float(1 - (1 - f) ** 2 * vide - 2 * f * (1 - f) * vide**2 - f**2 * vide**4)


def part_cris_communs(ecart: float, portee: float) -> float:
    """Part des cris entendus par un point que son voisin entend aussi (disques communs)."""
    u = ecart / (2 * portee)
    if u >= 1:
        return 0.0
    return float(2 / np.pi * (np.arccos(u) - u * np.sqrt(1 - u * u)))
