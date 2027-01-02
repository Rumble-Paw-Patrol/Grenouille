"""Ce que partagent les scripts de l'étude « fenêtres qui se chevauchent » (PROTOCOLE.md).

Positions de la fenêtre, réponse de chaque découpage, alarmes par heure. Mélange, niveaux, cibles et
fonds viennent de `scripts/injection_fond_guyane`, sans changement. Sorties dans
`rapports/swarm-janvier/fenetres-chevauchantes/`, jamais versionné.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("KIT_DETECTEUR", "Blanci")  # lu à l'import de kit ; ne sert qu'aux poids
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "injection_fond_guyane"))

import inj_commun as I  # noqa: E402
import numpy as np  # noqa: E402

SORTIE = I.ROOT / "rapports" / "swarm-janvier" / "fenetres-chevauchantes"
GRAINE = 20270102
GRILLE_S, PAS_S = 5.0, 0.5
DEPARTS = round(GRILLE_S / PAS_S)  # départs possibles de la grille de 5 s
SEGMENT_S, PLACE_S = 13.0, 5.5  # son lu par fond ; place de la cible dans ce son
NIVEAUX = {"tirs": (10, 15, 20, 25), "kwata": (0, 10, 20)}
JEUX = {"tirs": I.JEUX_TIRS, "kwata": I.JEUX_KWATA}
AVANT_S = {"tirs": 0.5, "kwata": 2.5}  # de combien la cible peut précéder la fenêtre
COLONNE = {"tirs": "tir", "kwata": "kwata"}  # score de Perch dans le stock du fond


def positions(quoi: str, decalage: float) -> np.ndarray:
    """Place de la cible dans la fenêtre (s), de 0,5 s en 0,5 s. `decalage` dans [0 ; 0,5[."""
    return np.arange(-AVANT_S[quoi], GRILLE_S - 1e-9, PAS_S) + decalage


def reponses(s: np.ndarray, pas: float) -> np.ndarray:
    """(..., départs) : plus haut score des fenêtres d'une grille de `pas` secondes, selon son
    départ. `s` : (..., positions), de 0,5 s en 0,5 s."""
    k = round(pas / PAS_S)
    par = np.stack([s[..., d::k].max(axis=-1) for d in range(k)], axis=-1)
    return np.tile(par, DEPARTS // k)  # une grille fine a moins de départs différents


def reponses_seconde_passe(s: np.ndarray, relire: float) -> np.ndarray:
    """(..., départs) : grille de 5 s, plus les fenêtres décalées de 2,5 s dont une voisine de la
    grille dépasse `relire`. Une voisine qui ne touche pas la cible est comptée sous `relire`."""
    n, demi = s.shape[-1], DEPARTS // 2
    vide = np.full((*s.shape[:-1], demi), -np.inf)
    large = np.concatenate([vide, s, vide], axis=-1)
    voisine = np.maximum(large[..., :n], large[..., 2 * demi :])  # 2,5 s avant, 2,5 s après
    decalees = np.where(voisine > relire, s, -np.inf)
    return np.stack(
        [
            np.maximum(
                s[..., d::DEPARTS].max(axis=-1),
                decalees[..., (d + demi) % DEPARTS :: DEPARTS].max(axis=-1),
            )
            for d in range(DEPARTS)
        ],
        axis=-1,
    )


def seuils_alarmes(
    score: np.ndarray, avant: np.ndarray, poids: np.ndarray, permis: np.ndarray, plancher: float
) -> np.ndarray:
    """Pour chaque ligne de `poids` (un tirage), plus bas seuil au-dessus duquel il n'y a jamais
    plus de `permis` alarmes. La fenêtre i ouvre une alarme pour tout seuil u tel que
    avant[i] <= u < score[i] (`avant` : plus haut score des 5 s précédentes). Sous `plancher`, tous
    les scores ne sont pas connus : le seuil s'y arrête."""
    ok = (score > avant) & (score > plancher)
    score, avant, poids = score[ok], np.maximum(avant[ok], plancher), np.atleast_2d(poids)[:, ok]
    bornes = np.unique(np.concatenate([score, avant, [plancher]]))[::-1]
    delta = np.zeros((len(poids), len(bornes)))
    entre, sort = np.searchsorted(-bornes, -score), np.searchsorted(-bornes, -avant)
    for j in range(len(score)):  # compte pour u sous score[j], jusqu'à avant[j] compris
        delta[:, entre[j]] += poids[:, j]
        delta[:, sort[j]] -= poids[:, j]
    # compte[k] : alarmes pour un seuil u de [bornes[k + 1] ; bornes[k][
    trop = np.cumsum(delta, axis=1) > np.asarray(permis, float)[:, None] + 1e-9
    k = np.where(trop.any(axis=1), trop.argmax(axis=1), len(bornes) - 1)
    return bornes[k]
