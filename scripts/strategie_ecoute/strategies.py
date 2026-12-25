"""Les neuf façons de choisir le lot suivant, à l'échelle de l'extrait de 30 s.

Chacune reçoit le vivier (une ligne par extrait : `point`, `site`, `tranche`), le masque `ecoute`
des extraits déjà écoutés, le nombre `n` à prendre, un générateur, les scores de la tête apprise sur
les écoutes (un par extrait, maximum de ses fenêtres, en logit) et `proche` (voir `Etat`). Elle
rend les lignes choisies. Aucune ne voit une étiquette : elles passent par le score, qui n'en a vu
que parmi les extraits écoutés. `hasard`, `plan` et `diversite` n'ont pas besoin de score.

Le code du kit est repris quand il existe : `selection.build_queue` pour la file 60-20-20
(`select --method active`), `selection._stratified_sample` pour le tirage par strates. `k_centres`
refait, sur le vivier, la règle de `select --method coverage`.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

import commun_strategie as C  # noqa: F401  (chemins du dépôt)
import numpy as np
import pandas as pd

from kit.annotation.selection import _stratified_sample, build_queue

PRESELECTION = 3  # mélange score et diversité : les 3 n meilleurs scores, puis n parmi eux
QUOTA = 2  # extraits au plus par point d'écoute et par tour
PART_PLAN = 0.25  # file proposée : part tirée par plan, sans score


@dataclass
class Etat:
    vivier: pd.DataFrame
    ecoute: np.ndarray
    scores: np.ndarray | None
    proche: np.ndarray  # [fenêtre, extrait] : cosinus le plus fort avec une fenêtre de l'extrait
    extrait: np.ndarray  # extrait de chaque fenêtre

    @property
    def reste(self) -> np.ndarray:
        return np.flatnonzero(~self.ecoute)

    def classes(self) -> np.ndarray:
        """Extraits pas encore écoutés, du meilleur score au moins bon."""
        r = self.reste
        return r[np.argsort(-self.scores[r], kind="stable")]


def plus_proches(X: np.ndarray, extrait: np.ndarray) -> np.ndarray:
    """`Etat.proche` d'un vivier entier : fenêtres en lignes, extraits en colonnes."""
    Z = X / np.linalg.norm(X, axis=1, keepdims=True)
    return np.stack([(Z @ Z[extrait == x].T).max(axis=1) for x in range(extrait.max() + 1)], axis=1)


def hasard(e: Etat, n: int, rng: np.random.Generator) -> np.ndarray:
    return rng.permutation(e.reste)[:n]


def plan(e: Etat, n: int, rng: np.random.Generator) -> np.ndarray:
    """À parts égales entre strates (site, tranche horaire), puis au hasard dans chacune."""
    pool = e.vivier.loc[e.reste, ["site", "tranche"]].set_axis(["mic_id", "hour"], axis=1)
    return _stratified_sample(pool, n, rng).index.to_numpy()


def meilleurs(e: Etat, n: int, rng: np.random.Generator) -> np.ndarray:
    return e.classes()[:n]


def incertains(e: Etat, n: int, rng: np.random.Generator) -> np.ndarray:
    """Scores les plus proches de 0 (en logit), le seuil par défaut de `build_queue`."""
    r = e.reste
    return r[np.argsort(np.abs(e.scores[r]), kind="stable")][:n]


def k_centres(e: Etat, candidats: np.ndarray, n: int) -> np.ndarray:
    """À chaque pas, l'extrait qui a la fenêtre la plus éloignée (cosinus) de tout ce qui est écouté
    ou déjà choisi."""
    libres = np.isin(e.extrait, candidats)
    lignes = np.flatnonzero(libres)
    proche, ext = e.proche[lignes], e.extrait[lignes]
    distance = np.full(len(lignes), 2.0)
    if e.ecoute.any():
        distance = 1.0 - proche[:, e.ecoute].max(axis=1)
    pris: list[int] = []
    for _ in range(min(n, len(candidats))):
        x = int(ext[int(np.argmax(distance))])
        pris.append(x)
        distance = np.minimum(distance, 1.0 - proche[:, x])
        distance[ext == x] = -1.0
    return np.array(pris, dtype=int)


def diversite(e: Etat, n: int, rng: np.random.Generator) -> np.ndarray:
    return k_centres(e, e.reste, n)


def score_diversite(e: Etat, n: int, rng: np.random.Generator) -> np.ndarray:
    return k_centres(e, e.classes()[: PRESELECTION * n], n)


def quota(e: Etat, n: int, rng: np.random.Generator) -> np.ndarray:
    """Meilleurs scores, `QUOTA` au plus par point d'écoute ; s'il manque des points d'écoute, la
    fin du lot vient des meilleurs scores restants."""
    ordre = e.classes()
    points = pd.Series(e.vivier["point"].to_numpy()[ordre])
    dedans = (points.groupby(points).cumcount() < QUOTA).to_numpy()
    return np.concatenate([ordre[dedans], ordre[~dedans]])[:n]


def quota_plan(e: Etat, n: int, rng: np.random.Generator) -> np.ndarray:
    """La file proposée : un quart par plan, le reste aux meilleurs scores avec quota."""
    haut = quota(e, n - round(n * PART_PLAN), rng)
    pris = e.ecoute.copy()
    pris[haut] = True
    bas = plan(Etat(e.vivier, pris, None, e.proche, e.extrait), n - len(haut), rng)
    return np.concatenate([haut, bas])


def file_kit(e: Etat, n: int, rng: np.random.Generator) -> np.ndarray:
    """File 60-20-20 du kit : incertains, meilleurs scores, hasard par point d'écoute et tranche."""
    r = e.reste
    t = pd.DataFrame({
        "recording_id": r, "score": e.scores[r],
        "mic_id": e.vivier["point"].to_numpy()[r], "hour": e.vivier["tranche"].to_numpy()[r],
    })  # fmt: skip
    vide = pd.DataFrame({"recording_id": []}, dtype=int)
    file = build_queue(t, vide, n, seed=int(rng.integers(2**31)))
    return file["recording_id"].to_numpy(dtype=int)


STRATEGIES: dict[str, Callable] = {
    "hasard": hasard,
    "plan": plan,
    "diversite": diversite,
    "incertains": incertains,
    "file_kit": file_kit,
    "meilleurs": meilleurs,
    "score_diversite": score_diversite,
    "quota": quota,
    "quota_plan": quota_plan,
}
SANS_SCORE = ("hasard", "plan", "diversite")
NOMS = {
    "hasard": "Au hasard",
    "plan": "Par plan (site et heure)",
    "diversite": "Diversité des sons",
    "incertains": "Scores incertains",
    "file_kit": "File 60-20-20 du kit",
    "meilleurs": "Meilleurs scores",
    "score_diversite": "Score puis diversité",
    "quota": "Meilleurs scores, 2 par point d'écoute",
    "quota_plan": "Le même, plus un quart par plan",
}
