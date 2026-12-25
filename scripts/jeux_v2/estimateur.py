"""Mesurer un détecteur sur un test tiré à probabilités inégales, sans se tromper.

L'idée, sans formule : si un enregistrement avait une chance sur dix d'être tiré, il en représente
dix. On compte donc chaque enregistrement écouté 1 / π fois, π étant sa probabilité d'être tiré.
Un positif trouvé dans la strate basse, rarement tirée, pèse lourd : c'est lui qui dit ce que le
détecteur rate. C'est l'estimateur de Horvitz et Thompson (1952, *Journal of the American
Statistical Association* 47, 663-685) ; le rappel et la précision sont des rapports de deux de ces
sommes (estimateur de Hájek, 1971).

Deux intervalles répondent à deux questions :

- `par="strate"` : « et si j'avais tiré d'autres enregistrements sur ces mêmes points
  d'écoute ? ». Variance du sondage stratifié (linéarisation de Taylor, avec correction de
  population finie) ;
- `par="point"` : « et si on avait posé les enregistreurs ailleurs ? ». Les points d'écoute sont
  pris comme des blocs entiers. C'est l'intervalle à annoncer pour une nouvelle campagne.

Forme de l'intervalle d'une proportion : celui de Korn et Graubard (1998, *Survey Methodology* 24,
193-201). On cherche combien d'enregistrements indépendants donneraient la même variance
(l'effectif efficace), puis on prend l'intervalle exact de Clopper et Pearson à cet effectif. Il ne
devient pas nul quand tous les positifs sont trouvés, là où un tirage avec remise donnerait
[1 ; 1].

Deux limites, mesurées par `verifier_estimateur.py` sur 500 mondes fabriqués avec le vrai plan de
tirage. Un total est estimé sans biais ; un rappel, rapport de deux totaux, est en moyenne trop haut
d'environ 3 points avec une vingtaine de positifs. Et l'intervalle `par="strate"` du rappel contient
la vérité 89 fois sur 100 au lieu de 95, parce qu'un positif de la strate basse, rare et lourd,
manque souvent au tirage ; `par="point"` la contient 99 fois sur 100. Annoncer celui par point.

Tout est testé sur des données simulées où la vérité est connue : `tests/jeux_v2/`, et
`verifier_estimateur.py` pour le biais et la couverture sur le vrai plan de tirage.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass

import numpy as np
from scipy import stats

NIVEAU = 0.95


@dataclass(frozen=True)
class Mesure:
    valeur: float  # estimation (NaN si elle ne se calcule pas)
    bas: float
    haut: float
    n: int  # enregistrements qui portent la proportion (les positifs, pour un rappel)
    n_efficace: float
    blocs: int  # strates ou points d'écoute qui portent la mesure

    def dict(self) -> dict:
        return asdict(self)


def _poids(pi: np.ndarray) -> np.ndarray:
    pi = np.asarray(pi, dtype=float)
    if not ((pi > 0) & (pi <= 1)).all():
        raise ValueError("une probabilité de tirage manque ou n'est pas dans ]0, 1]")
    return 1.0 / pi


def total(y: np.ndarray, pi: np.ndarray) -> float:
    """Total estimé d'une quantité dans la population (Horvitz-Thompson) : Σ y / π."""
    return float((np.asarray(y, dtype=float) * _poids(pi)).sum())


def rapport(numerateur: np.ndarray, denominateur: np.ndarray, pi: np.ndarray) -> float:
    """Rapport de deux totaux estimés ; NaN si le dénominateur est nul."""
    bas = total(denominateur, pi)
    return total(numerateur, pi) / bas if bas > 0 else float("nan")


def _variance_strates(z: np.ndarray, strate: np.ndarray, pi: np.ndarray) -> tuple[float, int]:
    """Variance d'un total Σ z (z déjà pondéré), tirage au hasard sans remise par strate.

    Une strate d'un seul enregistrement tiré (et non prise en entier) n'a pas de dispersion à elle :
    ces strates-là sont mises ensemble. Rend aussi les degrés de liberté (tirés − strates)."""
    strate = np.asarray(strate).astype(str)
    noms, codes, n = np.unique(strate, return_inverse=True, return_counts=True)
    entiere = np.array([np.asarray(pi)[codes == i].min() >= 1 - 1e-12 for i in range(len(noms))])
    codes = np.where((n[codes] == 1) & ~entiere[codes], -1, codes)
    var, ddl = 0.0, 0
    for c in np.unique(codes):
        part = codes == c
        m = int(part.sum())
        if m < 2:
            var += float(z[part][0] ** 2) if c == -1 else 0.0
            continue
        fpc = 1.0 - np.asarray(pi)[part]
        ecart = z[part] - z[part].mean()
        var += float((fpc * ecart**2).sum() * m / (m - 1))
        ddl += m - 1
    return var, max(ddl, 1)


def _variance_points(z: np.ndarray, point: np.ndarray) -> tuple[float, int]:
    """Variance d'un total Σ z quand les points d'écoute sont les unités tirées."""
    _, codes = np.unique(np.asarray(point).astype(str), return_inverse=True)
    sommes = np.bincount(codes, weights=z)
    m = len(sommes)
    if m < 2:
        return float("inf"), 1
    return float(((sommes - sommes.mean()) ** 2).sum() * m / (m - 1)), m - 1


def proportion(
    succes: np.ndarray,
    parmi: np.ndarray,
    pi: np.ndarray,
    blocs: np.ndarray,
    par: str = "point",
    niveau: float = NIVEAU,
) -> Mesure:
    """Part pondérée de `succes` dans `parmi` (deux tableaux de 0/1), avec son intervalle.

    Rappel : succes = positif et détecté, parmi = positif. Précision : succes = positif et détecté,
    parmi = détecté. Prévalence : succes = positif, parmi = 1 partout.
    `par` : « point » (blocs = point d'écoute) ou « strate » (blocs = strate de tirage)."""
    if par not in ("point", "strate"):
        raise ValueError("par : « point » ou « strate »")
    parmi = np.asarray(parmi, dtype=bool)
    succes = np.asarray(succes, dtype=bool) & parmi
    pi, blocs = np.asarray(pi, dtype=float), np.asarray(blocs)
    w = _poids(pi)
    n = int(parmi.sum())
    porteurs = int(len(np.unique(blocs[parmi].astype(str)))) if n else 0
    if n == 0:
        return Mesure(float("nan"), 0.0, 1.0, 0, 0.0, 0)
    taille = float((w * parmi).sum())
    p = float((w * succes).sum()) / taille
    z = w * parmi * (succes - p) / taille
    # Plafond : l'effectif efficace dû aux seuls poids inégaux (Kish, 1965).
    kish = taille**2 / float((w[parmi] ** 2).sum())
    if par == "point":
        # Seuls les points qui portent la proportion renseignent sur sa dispersion : les compter
        # tous donnerait des degrés de liberté qui n'existent pas.
        var, ddl = _variance_points(z[parmi], blocs[parmi])
        plafond = min(kish, float(n))
        if porteurs < 2:
            return Mesure(p, 0.0, 1.0, n, 1.0, porteurs)
    else:
        var, ddl = _variance_strates(z, blocs, pi)
        plafond = float(n)
        if var <= 0 and (pi[parmi] >= 1 - 1e-12).all():  # tout écouté : aucune incertitude
            return Mesure(p, p, p, n, float("inf"), porteurs)
    if var <= 0:  # que des succès, ou aucun : la dispersion observée est nulle par accident
        n_eff = min(kish, float(porteurs)) if par == "point" else min(kish, plafond)
    else:
        n_eff = min(p * (1 - p) / var, plafond)
        t = stats.t.ppf(0.5 + niveau / 2, ddl)  # peu de blocs : correction de Korn et Graubard
        n_eff *= (stats.norm.ppf(0.5 + niveau / 2) / t) ** 2
    n_eff = max(n_eff, 1.0)
    alpha = (1 - niveau) / 2
    k = p * n_eff
    bas = float(stats.beta.ppf(alpha, k, n_eff - k + 1)) if k > 0 else 0.0
    haut = float(stats.beta.ppf(1 - alpha, k + 1, n_eff - k)) if k < n_eff else 1.0
    return Mesure(p, bas, haut, n, float(n_eff), porteurs)


def rappel(y, detecte, pi, blocs, par: str = "point") -> Mesure:
    """Part des enregistrements positifs que le détecteur trouve."""
    y = np.asarray(y, dtype=bool)
    return proportion(y & np.asarray(detecte, dtype=bool), y, pi, blocs, par)


def precision(y, detecte, pi, blocs, par: str = "point") -> Mesure:
    """Part des alertes du détecteur qui sont de vrais chants."""
    detecte = np.asarray(detecte, dtype=bool)
    return proportion(np.asarray(y, dtype=bool) & detecte, detecte, pi, blocs, par)


def prevalence(y, pi, blocs, par: str = "point") -> Mesure:
    """Part des enregistrements où l'espèce chante."""
    y = np.asarray(y, dtype=bool)
    return proportion(y, np.ones(len(y), dtype=bool), pi, blocs, par)


def ap_ponderee(y: np.ndarray, score: np.ndarray, pi: np.ndarray) -> float:
    """Précision moyenne (aire sous la courbe précision-rappel) du classement par `score`, chaque
    enregistrement comptant 1 / π fois ; NaN sans positif."""
    from sklearn.metrics import average_precision_score

    y = np.asarray(y, dtype=bool)
    if not y.any():
        return float("nan")
    return float(average_precision_score(y, score, sample_weight=_poids(pi)))


def intervalle_ap(
    y, score, pi, point, tirages: int = 1000, graine: int = 0, niveau: float = NIVEAU
) -> tuple[float, float, float]:
    """(AP pondérée, bas, haut) par tirage avec remise des points d'écoute entiers. Un tirage sans
    aucun positif est écarté : avec moins d'une dizaine de points positifs l'intervalle est donc
    trop étroit, à lire comme un ordre de grandeur."""
    y, score, pi = np.asarray(y, bool), np.asarray(score, float), np.asarray(pi, float)
    _, codes = np.unique(np.asarray(point).astype(str), return_inverse=True)
    lignes = [np.flatnonzero(codes == c) for c in range(codes.max() + 1)]
    rng = np.random.default_rng(graine)
    valeurs = []
    for _ in range(tirages):
        idx = np.concatenate([lignes[c] for c in rng.integers(0, len(lignes), len(lignes))])
        v = ap_ponderee(y[idx], score[idx], pi[idx])
        if np.isfinite(v):
            valeurs.append(v)
    alpha = (1 - niveau) / 2
    bas, haut = np.quantile(valeurs, [alpha, 1 - alpha]) if valeurs else (np.nan, np.nan)
    return ap_ponderee(y, score, pi), float(bas), float(haut)


def probabilite_union(pi_1: np.ndarray, pi_2: np.ndarray) -> np.ndarray:
    """Probabilité qu'un enregistrement soit dans l'un ou l'autre de deux tirages, le second ayant
    pris au hasard (à la probabilité π₂) parmi ce que le premier n'avait pas tiré :
    π = π₁ + (1 − π₁) π₂. Réunir ainsi test_v1 et son complément garde l'estimation sans biais, et
    aucune écoute déjà faite n'est perdue."""
    pi_1, pi_2 = np.asarray(pi_1, float), np.asarray(pi_2, float)
    if ((pi_1 < 0) | (pi_1 > 1) | (pi_2 < 0) | (pi_2 > 1)).any():
        raise ValueError("probabilités attendues dans [0, 1]")
    return pi_1 + (1 - pi_1) * pi_2
