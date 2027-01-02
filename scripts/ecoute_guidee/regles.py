"""Les onze façons de choisir les premiers extraits à écouter, et ce qu'on sait de la fréquence de
la cible après chacune (PROTOCOLE.md).

Une règle reçoit un `Terrain` et le nombre `n` d'écoutes, et rend un `Tirage` : les lignes choisies
et le poids de chacune (l'inverse de sa chance d'être tirée, à un facteur près), ou aucun poids
quand le tirage ne permet pas d'estimer une fréquence. Aucune ne lit une étiquette : celles qui
apprennent passent par `noter`, à qui l'on ne donne que des extraits déjà écoutés.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass, field

import numpy as np
import pandas as pd
from scipy.stats import beta

QUOTA = 2  # extraits au plus par point d'écoute et par tour
DEPART, LOT = 25, 50  # règles qui apprennent : première écoute, puis une tête tous les 50
CENT = 100  # la recette du rapport, avant la suite
TRANCHES = ((0.02, 0.50), (0.10, 0.25), (1.0, 0.25))  # (part du terrain cumulée, part des écoutes)
# Les tranches des files déjà prêtes (documentation/tirs-pluie-kwata/protocole.md), sans leurs
# enregistrements entiers : 50, 40, 30 et 30 fenêtres pour les tirs et le kwata, 30 par tranche pour
# la pluie.
TRANCHES_TIRS = ((0.001, 50 / 150), (0.01, 40 / 150), (0.10, 30 / 150), (1.0, 30 / 150))
TRANCHES_PLUIE = ((0.01, 0.2), (0.10, 0.2), (0.30, 0.2), (0.70, 0.2), (1.0, 0.2))
COMPOSANTES = 30  # de l'analyse en composantes principales, pour les groupes d'embeddings


@dataclass
class Terrain:
    perch: np.ndarray  # note de Perch de chaque extrait
    point: np.ndarray  # point d'écoute de chaque extrait
    reduit: np.ndarray | None  # embeddings résumés, pour `varie`
    ordre: np.ndarray  # ordre au hasard, le même pour toutes les règles d'une répétition
    # lignes écoutées -> note de la tête pour tout le terrain, ou None sans les deux classes
    noter: Callable[[np.ndarray], np.ndarray | None] | None = None
    classes: np.ndarray = field(init=False)

    def __post_init__(self) -> None:
        self.classes = np.argsort(-self.perch, kind="stable")

    def __len__(self) -> int:
        return len(self.perch)


@dataclass
class Tirage:
    pris: np.ndarray
    poids: np.ndarray | None = None
    choisis: int = 0  # les premiers de `pris`, choisis par un score : ils ne comptent que pour eux
    # file en plusieurs lots : poids où seule la part au hasard du dernier lot représente le reste,
    # comme un tirage simple, puis selon la chance de chaque point d'écoute
    poids_lot: np.ndarray | None = None
    poids_point: np.ndarray | None = None


def _reste(ordre: np.ndarray, pris: np.ndarray) -> np.ndarray:
    """`ordre` sans les lignes `pris`."""
    libre = np.ones(len(ordre), dtype=bool)
    libre[pris] = False
    return ordre[libre[ordre]]


def _moitie(haut: np.ndarray, t: Terrain, n: int) -> Tirage:
    """Les extraits `haut`, puis `n - len(haut)` au hasard dans le reste du terrain."""
    bas = _reste(t.ordre, haut)[: n - len(haut)]
    w = np.ones(n)
    w[len(haut) :] = (len(t) - len(haut)) / max(len(bas), 1)
    return Tirage(np.concatenate([haut, bas]), w, len(haut))


def par_quota(t: Terrain, quota: int = QUOTA) -> np.ndarray:
    """Le terrain du mieux au moins bien noté, `quota` par point d'écoute à chaque tour."""
    rang = pd.Series(t.point[t.classes]).groupby(t.point[t.classes]).cumcount().to_numpy()
    return t.classes[np.argsort(rang // quota, kind="stable")]


def hasard(t: Terrain, n: int, rng) -> Tirage:
    return Tirage(t.ordre[:n], np.full(n, len(t) / n))


def perch(t: Terrain, n: int, rng) -> Tirage:
    return Tirage(t.classes[:n], None, n)


def perch_quota(t: Terrain, n: int, rng) -> Tirage:
    return Tirage(par_quota(t)[:n], None, n)


def melange(t: Terrain, n: int, rng) -> Tirage:
    return _moitie(t.classes[: (n + 1) // 2], t, n)


def recette(t: Terrain, n: int, rng) -> Tirage:
    return _moitie(par_quota(t)[: (n + 1) // 2], t, n)


def _attendus(taille: np.ndarray, n: int) -> np.ndarray:
    """Nombre attendu d'extraits par point d'écoute quand `n` extraits se tirent tour après tour, un
    par point, le dernier tour tirant ses points au sort."""
    profondeur, fait = 0, 0
    while fait + (taille > profondeur).sum() <= n and (taille > profondeur).any():
        fait += int((taille > profondeur).sum())
        profondeur += 1
    attendu = np.minimum(taille, profondeur).astype(float)
    ouverts = taille > profondeur
    if ouverts.any():
        attendu[ouverts] += (n - fait) / ouverts.sum()
    return attendu


def etale(t: Terrain, n: int, rng) -> Tirage:
    """Tour après tour, un extrait au hasard par point d'écoute ; le dernier tour, incomplet, tire
    ses points au sort. Chance d'un extrait : nombre attendu d'écoutes de son point / sa taille."""
    _, code, taille = np.unique(t.point, return_inverse=True, return_counts=True)
    ordre = rng.permutation(len(t))
    rang = np.empty(len(t), dtype=int)
    rang[ordre] = pd.Series(code[ordre]).groupby(code[ordre]).cumcount().to_numpy()
    tour = np.lexsort((rng.random(len(taille))[code], rang))
    pris = tour[:n]
    return Tirage(pris, (taille / _attendus(taille, n))[code[pris]])


def _par_strates(strate: np.ndarray, places: np.ndarray, rng) -> Tirage:
    """`places[h]` extraits au hasard dans chaque strate `h`."""
    lignes, poids = [], []
    for h, n_h in enumerate(places):
        dedans = np.flatnonzero(strate == h)
        if n_h:
            lignes.append(rng.choice(dedans, n_h, replace=False))
            poids.append(np.full(n_h, len(dedans) / n_h))
    return Tirage(np.concatenate(lignes), np.concatenate(poids))


def varie(t: Terrain, n: int, rng) -> Tirage:
    from sklearn.cluster import KMeans

    groupe = KMeans(n, n_init=1, max_iter=20, init="random",
                    random_state=int(rng.integers(2**31))).fit_predict(t.reduit)  # fmt: skip
    _, groupe, taille = np.unique(groupe, return_inverse=True, return_counts=True)
    places = np.ones(len(taille), dtype=int)
    while places.sum() < n:  # moins de groupes que d'écoutes : une de plus dans le moins couvert
        places[np.argmax(np.where(places < taille, taille / places, -1))] += 1
    return _par_strates(groupe, places, rng)


def strates(t: Terrain, n: int, rng, tranches=TRANCHES) -> Tirage:
    bornes = np.round(np.array([c for c, _ in tranches]) * len(t)).astype(int)
    strate = np.empty(len(t), dtype=int)
    strate[t.classes] = np.searchsorted(bornes, np.arange(len(t)), side="right")
    taille = np.bincount(strate, minlength=len(tranches))
    places = np.round(np.array([p for _, p in tranches]) * n).astype(int)
    places[-1] = n - places[:-1].sum()
    for h in range(len(places) - 1):  # tranche plus petite que ses places : le surplus descend
        trop = max(places[h] - taille[h], 0)
        places[h] -= trop
        places[h + 1] += trop
    return _par_strates(strate, places, rng)


def plan_tirs(t: Terrain, n: int, rng) -> Tirage:
    return strates(t, n, rng, TRANCHES_TIRS)


def plan_pluie(t: Terrain, n: int, rng) -> Tirage:
    return strates(t, n, rng, TRANCHES_PLUIE)


def suite_hasard(t: Terrain, n: int, rng) -> Tirage:
    """Les cent premières écoutes de `melange`, puis seulement du hasard dans le reste."""
    if n < CENT:
        raise ValueError(f"cette suite commence après {CENT} écoutes")
    return _moitie(t.classes[: CENT // 2], t, n)


STATIQUES: dict[str, Callable[[Terrain, int, np.random.Generator], Tirage]] = {
    "hasard": hasard, "perch": perch, "perch_quota": perch_quota, "melange": melange,
    "recette": recette, "etale": etale, "varie": varie, "strates": strates,
}  # fmt: skip
ITERATIVES = ("incertains", "tete", "file_kit")
PAR_POINT = ("perch_quota", "recette", "etale", "file_kit")  # lisent le point d'écoute
REGLES = (*STATIQUES, *ITERATIVES)
PLANS = {"plan_tirs": plan_tirs, "plan_pluie": plan_pluie}  # contrôle ajouté après coup
SUITES = ("suite_kit", "suite_hasard")  # après les cent premières ; contrôle ajouté après coup
NOMS = {
    "hasard": "Au hasard",
    "perch": "Mieux notés par Perch",
    "perch_quota": "Mieux notés, 2 par point d'écoute",
    "melange": "Moitié mieux notés, moitié hasard",
    "recette": "Moitié-moitié, 2 par point d'écoute",
    "etale": "Étalé sur les points d'écoute",
    "varie": "Sons variés (groupes)",
    "strates": "Par tranches de note",
    "incertains": "Là où la tête hésite",
    "tete": "Mieux notés par la tête",
    "file_kit": "File 60-20-20 du kit",
    "plan_tirs": "Plan des files des tirs et du kwata",
    "plan_pluie": "Plan de la file de la pluie",
    "suite_kit": "Recette, puis file du kit après 100",
    "suite_hasard": "Recette, puis hasard après 100",
}


def suivants(
    regle: str, t: Terrain, pris: np.ndarray, n: int, rng
) -> tuple[np.ndarray, np.ndarray, bool]:
    """(lignes ajoutées, au hasard ou non, hasard étalé sur les points d'écoute ou non) du lot
    suivant d'une règle qui apprend. `file_simple` : la file du kit, avec une part au hasard tirée
    sans regarder les points d'écoute."""
    notes = t.noter(pris)
    if notes is None:  # pas encore les deux classes : la note de Perch, comme au départ
        haut = _reste(t.classes, pris)[: (n + 1) // 2]
        bas = _reste(t.ordre, np.concatenate([pris, haut]))[: n - len(haut)]
        return np.concatenate([haut, bas]), np.arange(n) >= len(haut), False
    libres = _reste(np.arange(len(t)), pris)
    if regle == "tete":
        return libres[np.argsort(-notes[libres], kind="stable")][:n], np.zeros(n, bool), False
    if regle == "incertains":
        hesite = np.argsort(np.abs(notes[libres]), kind="stable")[:n]
        return libres[hesite], np.zeros(n, bool), False
    from kit.annotation.selection import build_queue

    table = pd.DataFrame({"recording_id": libres, "score": notes[libres],
                          "mic_id": t.point[libres], "hour": 0})  # fmt: skip
    vide = pd.DataFrame({"recording_id": np.array([], dtype=int)})
    file = build_queue(table, vide, n, seed=int(rng.integers(2**31)))
    lignes, auhasard = file["recording_id"].to_numpy(int), (file["reason"] == "random").to_numpy()
    if regle == "file_simple":
        dehors = np.setdiff1d(libres, lignes[~auhasard])
        lignes[auhasard] = rng.choice(dehors, int(auhasard.sum()), replace=False)
    return lignes, auhasard, regle == "file_kit"


def _poids_du_lot(
    t: Terrain, pris: np.ndarray, auhasard: np.ndarray, avant: int, etales: bool
) -> tuple[np.ndarray, np.ndarray]:
    """Poids justes d'une file en plusieurs lots. Tout ce qui est écouté compte pour soi, sauf la
    part au hasard du dernier lot, la seule tirée dans ce qui reste à la fin : elle représente ce
    reste. Les hasards d'avant ont été tirés quand le reste contenait encore des extraits que la
    tête a choisis depuis : leur donner aussi le poids du reste compterait ces extraits deux fois.
    Rend les poids d'un tirage simple, puis ceux d'un tirage étalé sur les points d'écoute."""
    dernier = auhasard & (np.arange(len(pris)) >= avant)
    vivier = np.ones(len(t), dtype=bool)
    vivier[pris[~dernier]] = False
    m = int(dernier.sum())
    simple = np.where(dernier, vivier.sum() / max(m, 1), 1.0)
    if not etales:
        return simple, simple
    _, code = np.unique(t.point, return_inverse=True)
    taille = np.bincount(code[vivier], minlength=code.max() + 1)
    attendu = _attendus(taille, m)
    point = np.ones(len(pris))
    point[dernier] = (taille / np.maximum(attendu, 1e-12))[code[pris[dernier]]]
    return simple, point


def derouler(regle: str, t: Terrain, paliers: Iterable[int], rng) -> dict[int, Tirage]:
    """Les écoutes d'une règle à chaque palier. Les règles sans apprentissage tirent chaque palier
    à part (le nombre d'écoutes se décide avant) ; les autres prolongent leur file. `suite_kit` est
    la file du kit commencée après les cent écoutes de `melange`, et non après 25."""
    paliers = sorted(paliers)
    statique = {**STATIQUES, **PLANS, "suite_hasard": suite_hasard}.get(regle)
    if statique:
        return {n: statique(t, n, rng) for n in paliers}
    debut, regle = (CENT, "file_kit") if regle == "suite_kit" else (DEPART, regle)
    if paliers[0] < debut:
        raise ValueError(f"cette file commence après {debut} écoutes")
    depart = melange(t, debut, rng)
    pris, auhasard = depart.pris, np.arange(debut) >= depart.choisis
    avant, etales = 0, False  # écoutes d'avant le dernier lot ; sa part au hasard est-elle étalée ?
    sortie = {}
    for n in paliers:
        while len(pris) < n:
            # lots qui s'arrêtent à 50, 100, 150… : chaque palier est une fin de lot
            lot = min(LOT - len(pris) % LOT, n - len(pris))
            avant = len(pris)
            nouveaux, h, etales = suivants(regle, t, pris, lot, rng)
            pris, auhasard = np.concatenate([pris, nouveaux]), np.concatenate([auhasard, h])
        if regle not in ("file_kit", "file_simple"):
            sortie[n] = Tirage(pris, None, n)
            continue
        o = np.argsort(auhasard, kind="stable")
        k = int((~auhasard).sum())
        sortie[n] = Tirage(pris[o], np.where(np.arange(n) < k, 1.0, (len(t) - k) / (n - k)), k,
                           *(p[o] for p in _poids_du_lot(t, pris, auhasard, avant, etales)))
    return sortie


# --- Fréquence de la cible ------------------------------------------------------------------------


def frequence(tirage: Tirage, y: np.ndarray) -> float:
    """Part d'extraits avec la cible, corrigée du tirage ; NaN si rien ne le permet."""
    if tirage.poids is None:
        return float("nan")
    return float(tirage.poids @ y[tirage.pris] / tirage.poids.sum())


def frequence_lots(tirage: Tirage, y: np.ndarray, grand_n: int) -> tuple[float, float]:
    """Fréquence tirée d'une file en plusieurs lots avec `poids_lot`, puis avec `poids_point`.
    Somme des poids des positifs sur la taille connue du terrain (Horvitz et Thompson 1952)."""
    v = y[tirage.pris]
    return float(tirage.poids_lot @ v / grand_n), float(tirage.poids_point @ v / grand_n)


def intervalle(tirage: Tirage, y: np.ndarray, grand_n: int, alpha: float = 0.05):
    """Bornes de Clopper et Pearson sur la part au hasard ; les extraits choisis par un score sont
    connus un à un. Ne vaut que si la part au hasard est un tirage simple (`hasard`, `melange`,
    `recette`)."""
    k = tirage.choisis
    connus, v = y[tirage.pris[:k]].sum(), y[tirage.pris[k:]]
    x, n = int(v.sum()), len(v)
    bas = beta.ppf(alpha / 2, x, n - x + 1) if x else 0.0
    haut = beta.ppf(1 - alpha / 2, x + 1, n - x) if x < n else 1.0
    return (connus + bas * (grand_n - k)) / grand_n, (connus + haut * (grand_n - k)) / grand_n
