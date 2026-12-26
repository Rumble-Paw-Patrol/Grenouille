"""Test d'élusion : combien de chants le modèle a-t-il écartés sur une nouvelle campagne ?

Écouter ce que le modèle signale mesure ses fausses alertes, jamais ses oublis. Pour les oublis, on
tire au hasard des unités parmi celles qu'il écarte et on les écoute. Le nom vient du tri de
documents (Oard et Webber 2013, *Foundations and Trends in Information Retrieval* 7), le tirage
parmi les écartés aussi (Webber 2013, *ACM Transactions on Information Systems* 31) ; l'intervalle
est différent du sien, qui est approché.

Deux échelles, donc deux tirages : l'enregistrement, ou le **point d'écoute-jour** (un point
d'écoute pendant un jour local ; écarté si aucun de ses enregistrements n'est signalé, et tiré en
entier). Chacune en deux temps :

1. `draw_elusion`, `write_elusion` (`kit <détecteur> elusion-tirage`) : trois strates de score parmi
   ce qui est écarté, un tirage au hasard sans remise dans chacune (graine fixe), une file pour le
   poste d'annotation, et la règle de décision, écrite avant d'écouter ;
2. `read_elusion`, `estimate_elusion` (`kit <détecteur> elusion-bilan`) : nombre d'unités manquées,
   rappel, intervalle à 95 %, verdict.

Estimation : Horvitz et Thompson (1952), chaque unité tirée compte 1 / π fois, π étant sa
probabilité de tirage. Intervalle (`strata_limits`) : sur le nombre total d'oublis trouvés, par une
inégalité de Hoeffding (1956) qui tient où que soient les oublis. Chaque borne a au plus 2,5 % de
risque, par construction, même avec un ou deux oublis trouvés ; rien trouvé laisse une borne haute
non nulle, là où une variance estimée serait nulle.

Les unités d'un même point d'écoute se ressemblent, mais cela ne fausse pas l'intervalle : il porte
sur cette campagne, toutes ses unités sont connues et c'est le hasard du tirage qui fait la
probabilité. Il ne dit rien d'une autre campagne.

Autres estimateurs du dépôt : `exploration.inventaire.weighted_prevalence` (tirage avec remise) rend
un intervalle nul sans positif trouvé, le cas courant ici. `scripts/jeux_v2/estimateur.py` (Korn et
Graubard par strates) couvre aussi bien dans la simulation, mais rend une proportion, pas un total
ni un rappel, et le paquet n'importe pas les scripts ; la simulation
(`tests/evaluation/simulation_elusion.py`) compare les trois.
"""

from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

LEVEL = 0.95
# Unités écartées, rangées par score décroissant : (part de la population, part du tirage).
# Parts égales des deux côtés : écouter surtout les scores hauts, où se concentrent les oublis,
# donne un intervalle plus large (simulation du 24/12/2026, documentation/seuil-de-decision.md),
# car la garantie quand on ne trouve rien vaut 3 / π de la strate la moins tirée.
STRATA = {"haut": (0.1, 0.1), "moyen": (0.3, 0.3), "bas": (0.6, 0.6)}
FLAGGED, KNOWN = "signale", "deja_connu"
UNITS = {"enregistrement": "enregistrements", "jour": "points d'écoute-jours"}
EXTRACT_S = 30.0
FILES = ("tirage.csv", "cadre.csv", "regle.json")


# --- Règle de décision ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Rule:
    """Critère d'acceptation, fixé avant l'écoute : l'un des deux.

    `min_recall` : le rappel est au moins de tant (borne basse au-dessus : accepté).
    `max_missed` : au plus cette part des unités écartées cache l'espèce (borne haute dessous)."""

    min_recall: float | None = None
    max_missed: float | None = None

    def __post_init__(self) -> None:
        if (self.min_recall is None) == (self.max_missed is None):
            raise ValueError(
                "règle de décision : un critère et un seul, rappel minimal ou part maximale "
                "d'unités écartées qui cachent l'espèce"
            )
        value = self.min_recall if self.max_missed is None else self.max_missed
        if not 0 < value < 1:
            raise ValueError(f"règle de décision : {value} n'est pas entre 0 et 1")

    def text(self, unit: str) -> str:
        what = UNITS[unit]
        if self.min_recall is not None:
            return (
                f"on se repose sur le modèle si la borne basse du rappel (en {what}, intervalle à "
                f"95 %) atteint {self.min_recall:g} ; on ne s'y repose pas si la borne haute est "
                "dessous ; entre les deux, le test ne tranche pas"
            )
        return (
            f"on se repose sur le modèle si, parmi les {what} écartés, la part qui cache l'espèce "
            f"a sa borne haute (intervalle à 95 %) à {self.max_missed:g} au plus ; on ne s'y "
            "repose pas si sa borne basse est au-dessus ; entre les deux, le test ne tranche pas"
        )


# --- Tirage --------------------------------------------------------------------------------------


def _quotas(n: int, sizes: dict[str, int], shares: dict[str, float]) -> dict[str, int]:
    """Effectifs tirés par strate (`plan._largest_remainder` : total exact, jamais plus que la
    strate), puis au moins 2 par strate."""
    from kit.annotation.plan import _largest_remainder

    caps = pd.Series(sizes)
    quotas = _largest_remainder(pd.Series(shares)[caps.index], min(n, int(caps.sum())), caps)
    return {k: max(int(quotas[k]), min(2, size)) for k, size in sizes.items()}


def draw_elusion(
    units: pd.DataFrame,
    n: int,
    n_flagged: int = 0,
    seed: int = 0,
    strata: dict[str, tuple[float, float]] = STRATA,
) -> pd.DataFrame:
    """Tirage stratifié par score parmi les unités écartées.

    `units` : `unit` (identifiant), `score` (meilleure fenêtre), `flagged` (signalée par le modèle),
    `present` (1 ou 0 si l'écoute l'a déjà dit, NaN sinon). `n` : unités écartées à tirer (deux au
    moins par strate). `n_flagged` : unités signalées à tirer aussi, quand on ne les écoutera pas
    toutes ; 0 : elles seront toutes écoutées.

    Renvoie `units` avec `stratum`, `drawn` et `prob` (probabilité de tirage). Une unité déjà connue
    n'est pas tirée et compte pour elle-même (probabilité 1), qu'on l'ait choisie ou non : sa vérité
    est acquise. L'ordre des lignes reçues ne change pas le tirage."""
    if n < 1:
        raise ValueError(f"tirage de {n} unités : au moins 1")
    out = units.sort_values("unit").reset_index(drop=True)
    if out["unit"].duplicated().any():
        raise ValueError("identifiants d'unités en double")
    if out["score"].isna().any():
        raise ValueError("unité sans score : la retirer du cadre et le dire")
    flagged, known = out["flagged"].astype(bool), out["present"].notna()
    out["stratum"] = np.where(flagged, FLAGGED, "")
    pool = out[~flagged & ~known].sort_values(["score", "unit"], ascending=[False, True])
    if pool.empty:
        raise ValueError("aucune unité écartée à écouter : le modèle signale tout, ou tout est su")
    edges = np.cumsum([part for part, _ in strata.values()]) * len(pool)
    rank = np.searchsorted(edges, np.arange(len(pool)) + 0.5).clip(max=len(strata) - 1)
    out.loc[pool.index, "stratum"] = np.array(list(strata))[rank]
    out.loc[known, "stratum"] = KNOWN
    sizes = out.loc[~out["stratum"].isin([FLAGGED, KNOWN]), "stratum"].value_counts().to_dict()
    quotas = _quotas(n, sizes, {k: share for k, (_, share) in strata.items()})
    n_open = int((out["stratum"] == FLAGGED).sum())
    if n_flagged and n_open:
        quotas[FLAGGED] = min(max(n_flagged, 2), n_open)
    rng = np.random.default_rng(seed)
    out["order"] = rng.random(len(out))
    place = out.groupby("stratum")["order"].rank(method="first")
    wanted = out["stratum"].map(quotas)
    out["drawn"] = (place <= wanted.fillna(0)).to_numpy()
    size = out.groupby("stratum")["unit"].transform("size")
    out["prob"] = (wanted / size).fillna(1.0)
    return out.drop(columns="order")


def zero_bound(drawn: pd.DataFrame) -> int:
    """Unités manquées au plus (borne haute de l'intervalle à 95 %) si l'écoute ne trouve rien :
    ce que le tirage peut garantir de mieux, à savoir avant d'écouter. Les manqués déjà connus au
    tirage (`known_missed`) y sont, comme dans le bilan."""
    test = drawn[drawn["drawn"] & (drawn["stratum"] != FLAGGED)]
    sizes = drawn["stratum"].value_counts()
    parts = [(0, len(g), int(sizes[k])) for k, g in test.groupby("stratum")]
    return known_missed(drawn) + int(np.floor(stratified_total(parts)[2]))


def known_missed(drawn: pd.DataFrame) -> int:
    """Unités écartées par le modèle où l'espèce avait déjà été entendue avant le tirage."""
    known = (drawn["stratum"] == KNOWN) & ~drawn["flagged"].astype(bool)
    return int((drawn.loc[known, "present"] == 1).sum())


def confirmed_needed(missed: float, min_recall: float) -> int:
    """Unités signalées et confirmées qu'il faut pour que `missed` oublis possibles laissent le
    rappel à `min_recall` au moins : manqués × r / (1 − r)."""
    return int(np.ceil(missed * min_recall / (1 - min_recall) - 1e-9))


# --- Estimation ----------------------------------------------------------------------------------


def _last(possible, first: int, end: int) -> int:
    """Dernier m de [first, end] où `possible(m)`, vrai puis faux (dichotomie) ; vrai en first."""
    while first < end:
        middle = (first + end + 1) // 2
        first, end = (middle, end) if possible(middle) else (first, middle - 1)
    return first


@lru_cache(maxsize=4096)
def hypergeometric_limits(x: int, n: int, size: int, level: float = LEVEL) -> tuple[int, int]:
    """Bornes exactes du nombre de positifs d'une population de `size` unités quand un tirage sans
    remise de `n` en contient `x` (inversion des deux tests unilatéraux à (1 − level) / 2)."""
    from scipy.stats import hypergeom

    if not 0 <= x <= n <= size:
        raise ValueError(f"effectifs impossibles : {x} positifs sur {n} tirés parmi {size}")
    if n == 0:
        return 0, size
    alpha = (1 - level) / 2
    most = size - (n - x)
    high = _last(lambda m: hypergeom.cdf(x, size, m, n) > alpha, x, most)
    # Borne basse : le premier m où trouver x ou plus reste possible.
    if not x or hypergeom.sf(x - 1, size, x, n) > alpha:
        return x, high
    return _last(lambda m: hypergeom.sf(x - 1, size, m, n) <= alpha, x, most) + 1, high


@lru_cache(maxsize=4096)
def strata_limits(
    parts: tuple[tuple[int, int, int], ...], level: float = LEVEL
) -> tuple[int, int]:
    """Bornes du total de positifs de plusieurs strates tirées en partie, garanties quelle que soit
    la strate où ils se trouvent. `parts` : (positifs trouvés, unités écoutées, taille).

    On ne regarde que le nombre total de positifs trouvés. Le nombre trouvé dans une strate a la loi
    d'une somme de tirages oui ou non indépendants (Vatutin et Mikhailov 1982), donc le total aussi.
    À moyenne égale, une telle somme ne s'écarte jamais plus que la loi binomiale (Hoeffding 1956,
    théorème 4, valable à une unité au moins de la moyenne). Pour m positifs dans la population, on
    prend la moyenne la plus défavorable, tous dans la strate la plus tirée pour la borne basse et
    la moins tirée pour la borne haute, et on écarte m si trouver ce qu'on a trouvé, ou plus
    extrême, a une chance d'au plus (1 − level) / 2."""
    from scipy.stats import binom

    alpha = (1 - level) / 2
    found, heard = sum(p[0] for p in parts), sum(p[1] for p in parts)
    most = sum(size - (n - x) for x, n, size in parts)
    rates = sorted((n / size, size) for _, n, size in parts)

    def expected(m: int, order: list[tuple[float, int]]) -> float:
        total = 0.0
        for rate, size in order:
            total, m = total + rate * min(m, size), m - min(m, size)
        return total

    def too_few(m: int) -> bool:
        mean, trials = expected(m, rates[::-1]), min(m, heard)
        return mean <= found - 1 and binom.sf(found - 1, trials, min(mean / trials, 1)) <= alpha

    def too_many(m: int) -> bool:
        mean, trials = expected(m, rates), max(min(m, heard), 1)
        if found and mean < found + 1:
            return False
        return binom.cdf(found, trials, min(mean / trials, 1)) <= alpha

    low = _last(too_few, found, most) + 1 if found and too_few(found) else found
    return low, _last(lambda m: not too_many(m), found, most)


def stratified_total(
    parts: list[tuple[int, int, int]], level: float = LEVEL
) -> tuple[float, float, float]:
    """(total estimé, borne basse, borne haute) des positifs d'une population en strates.

    `parts` : (positifs trouvés, unités écoutées, taille) de chaque strate. Estimation de Horvitz et
    Thompson, Σ taille × trouvés / écoutées. Une strate écoutée en entier est connue exactement ;
    une seule strate tirée en partie : bornes hypergéométriques ; plusieurs : `strata_limits`.
    Additionner en carré l'écart de chaque strate à sa borne (MOVER, première version) donnait une
    borne basse trop haute quand quelques oubliés étaient répartis entre les strates."""
    est = float(sum(size * x / n for x, n, size in parts if n))
    known = sum(x for x, n, size in parts if n == size)
    partial = tuple((x, n, size) for x, n, size in parts if n < size)
    if not partial:
        return est, float(known), float(known)
    one = len(partial) == 1
    low, high = (
        hypergeometric_limits(*partial[0], level) if one else strata_limits(partial, level)
    )
    return est, float(min(known + low, est)), float(max(known + high, est))


def recall_limits(
    found: tuple[float, float, float], missed: tuple[float, float, float]
) -> tuple[float, float, float]:
    """(rappel, borne basse, borne haute) = trouvés / (trouvés + manqués), chacun donné avec ses
    bornes : au plus bas, le moins de trouvés et le plus de manqués ; au plus haut, l'inverse.
    Trouvés connus exactement : même risque que les bornes des manqués. Les deux incertains : les
    risques s'ajoutent (`estimate_elusion` les partage). NaN et [0 ; 1] sans rien de trouvé ni de
    manqué."""
    t, t_lo, t_hi = found
    m, m_lo, m_hi = missed
    if t + m <= 0:
        return float("nan"), 0.0, 1.0
    lo = t_lo / (t_lo + m_hi) if t_lo + m_hi > 0 else 1.0
    hi = t_hi / (t_hi + m_lo) if t_hi + m_lo > 0 else 1.0
    return float(t / (t + m)), float(lo), float(hi)


@dataclass
class Elusion:
    """Résultat du test ; les triplets sont (estimation, borne basse, borne haute)."""

    unit: str
    rule: Rule
    n_discarded: int  # unités écartées par le modèle
    n_heard: int  # dont tirées et écoutées
    n_found: int  # dont l'espèce y chante (tirage seul)
    missed: tuple[float, float, float]
    missed_share: tuple[float, float, float]
    flagged_present: tuple[float, float, float] | None  # None : signalées pas toutes écoutées
    recall: tuple[float, float, float] | None
    rule_of_three: int | None  # si le tirage ne trouve rien
    verdict: str  # accepte, refuse, indecis
    strata: pd.DataFrame
    notes: list[str] = field(default_factory=list)

    def lines(self) -> list[str]:
        what = UNITS[self.unit]
        m, lo, hi = self.missed
        share = self.missed_share
        out = [
            f"{self.n_discarded} {what} écartés par le modèle ; {self.n_heard} tirés au hasard et "
            f"écoutés, l'espèce chante dans {self.n_found}",
            f"{what} manqués (estimation) : {m:.0f} [{np.ceil(lo - 1e-9):.0f} ; "
            f"{np.floor(hi + 1e-9):.0f}], soit {share[0]:.1%} [{share[1]:.1%} ; {share[2]:.1%}] de "
            "ce qui est écarté",
        ]
        if self.rule_of_three is not None:
            unheard = int(_unheard_strata(self.strata)["unites"].sum())
            whole = f", plus les {unheard} des strates jamais entendues" if unheard else ""
            out.append(
                f"rien trouvé dans le tirage ne veut pas dire rien manqué : règle de trois, au "
                f"plus {self.rule_of_three} {what} manqués avec 95 % de confiance (3 divisé par la "
                f"plus petite probabilité de tirage{whole} ; borne d'un seul côté, "
                "donc un peu plus basse que celle de l'intervalle)"
            )
        if self.recall is not None:
            t = self.flagged_present
            exact = t[1] == t[2]
            confirmed = f"{t[0]:.0f}" + ("" if exact else f" [{t[1]:.0f} ; {t[2]:.0f}]")
            out.append(f"{what} signalés où l'espèce chante : {confirmed}")
            value = "non calculable" if np.isnan(self.recall[0]) else f"{self.recall[0]:.2f}"
            out.append(
                f"rappel en {what} : {value} [{self.recall[1]:.2f} ; {self.recall[2]:.2f}]"
            )
        out.append(f"règle écrite avant l'écoute : {self.rule.text(self.unit)}")
        out.append(
            "verdict : "
            + {
                "accepte": "critère tenu, on peut se reposer sur le modèle pour cette campagne",
                "refuse": "critère manqué, baisser le seuil ou écouter davantage",
                "indecis": "le test ne tranche pas, il faut écouter davantage",
            }[self.verdict]
        )
        return out + [f"· {note}" for note in self.notes]


def _unheard_strata(strata: pd.DataFrame) -> pd.DataFrame:
    """Strates écartées par le modèle dont aucune unité n'a été écoutée (sons tous inutilisables) :
    rien ne dit combien d'oublis elles cachent."""
    return strata[~strata["signale"] & (strata["ecoutees"] == 0)]


def _verdict(rule: Rule, recall: tuple | None, share: tuple) -> str:
    if rule.min_recall is not None:
        if recall is None or np.isnan(recall[0]):
            return "indecis"
        ok, bad = recall[1] >= rule.min_recall, recall[2] < rule.min_recall
    else:
        ok, bad = share[2] <= rule.max_missed, share[1] > rule.max_missed
    return "accepte" if ok else "refuse" if bad else "indecis"


def counted(drawn: pd.DataFrame) -> pd.Series:
    """Unités dont l'écoute entre dans l'estimation : les tirées, celles déjà connues au tirage, et
    toutes les signalées quand aucune n'a été tirée au sort (on les écoute alors toutes)."""
    flagged = drawn["stratum"] == FLAGGED
    census = flagged & (not drawn.loc[flagged, "drawn"].any())
    return (drawn["drawn"] | (drawn["stratum"] == KNOWN) | census) & drawn["present"].notna()


def estimate_elusion(
    drawn: pd.DataFrame, rule: Rule, unit: str = "enregistrement", level: float = LEVEL
) -> Elusion:
    """Unités manquées, rappel et verdict, à partir du tirage (`draw_elusion`) dont la colonne
    `present` a été remplie par l'écoute.

    Seules comptent les unités tirées et les unités déjà connues au tirage : une unité écartée
    écoutée depuis pour une autre raison a été choisie, pas tirée. Une unité tirée sans réponse est
    une erreur, sauf `unusable` (son inutilisable) : elle sort du tirage de sa strate, comme si les
    inutilisables ressemblaient aux autres."""
    d = drawn.copy()
    d["unusable"] = d["unusable"].astype(bool) if "unusable" in d else False
    waiting = d["drawn"] & d["present"].isna() & ~d["unusable"]
    if waiting.any():
        raise ValueError(
            f"{int(waiting.sum())} unités tirées pas encore écoutées en entier, dont "
            f"{', '.join(d.loc[waiting, 'unit'].astype(str).head(3))} : finir la file avant "
            "l'estimation (celles qu'on saute ne sont pas prises au hasard)"
        )
    notes: list[str] = []
    lost = int((d["drawn"] & d["unusable"] & d["present"].isna()).sum())
    if lost:
        notes.append(f"{lost} unités tirées au son inutilisable, retirées du tirage")
    flagged = d["flagged"].astype(bool)
    rows, parts, flagged_parts, census = [], [], [], False
    counts = counted(d)
    for name, g in d.groupby("stratum", sort=False):
        for is_flagged, h in g.groupby(flagged.loc[g.index]):
            known = name == KNOWN
            census = name == FLAGGED and not h["drawn"].any()
            heard = h[counts[h.index]]
            part = (int(heard["present"].sum()), len(heard), len(h))
            if census:
                # Signalées toutes à écouter : les inutilisables sont mises de côté.
                part = (part[0], part[1], int((~h["unusable"] | h["present"].notna()).sum()))
            (flagged_parts if is_flagged else parts).append((part, census))
            rows.append(
                {"strate": name, "signale": bool(is_flagged), "unites": part[2],
                 "ecoutees": part[1], "avec_espece": part[0],
                 "probabilite": 1.0 if known or census else part[1] / max(part[2], 1)}
            )  # fmt: skip
    # Manqués et trouvés incertains tous les deux : chacun prend la moitié du risque du rappel.
    unsure = [any(p[1] < p[2] for p, _ in side) for side in (parts, flagged_parts)]
    shared = (1 + level) / 2 if all(unsure) else level
    missed = stratified_total([p for p, _ in parts], level)
    n_discarded = sum(p[2] for p, _ in parts)
    share = tuple(v / n_discarded for v in missed)
    todo = sum(p[2] - p[1] for p, census in flagged_parts if census)
    if todo:
        present = recall = None
        notes.append(
            f"{todo} unités signalées pas encore écoutées : pas de rappel sans elles. Les écouter, "
            "ou les tirer aussi au sort au prochain test"
        )
    else:
        present = stratified_total([p for p, _ in flagged_parts], level)
        recall = recall_limits(
            stratified_total([p for p, _ in flagged_parts], shared),
            stratified_total([p for p, _ in parts], shared),
        )
    strata = pd.DataFrame(rows)
    unheard = _unheard_strata(strata)
    for name, size in zip(unheard["strate"], unheard["unites"], strict=True):
        notes.append(
            f"strate « {name} » : aucune unité écoutée (sons inutilisables), ses {size} unités "
            "comptent toutes comme manquées possibles ; en tirer d'autres pour resserrer la borne"
        )
    test = d[d["drawn"] & ~flagged & d["present"].notna()]
    found = int(test["present"].sum())
    three = None
    if not found and len(test):
        smallest = min(p[1] / p[2] for p, _ in parts if p[1])
        already = sum(p[0] for p, _ in parts)  # manqués déjà connus avant le tirage
        rest = sum(p[2] - p[1] for p, _ in parts if p[1])
        # Strate sans aucune écoute : probabilité de tirage nulle, tout peut s'y cacher.
        three = already + int(unheard["unites"].sum()) + int(min(3 / smallest, rest))
    return Elusion(
        unit, rule, n_discarded, len(test), found, missed, share, present, recall, three,
        _verdict(rule, recall, share), strata, notes,
    )  # fmt: skip


# --- La campagne : unités et vérité lues en base --------------------------------------------------


def campaign_recordings(
    con: sqlite3.Connection,
    cfg: dict,
    encoder_id: str,
    version: str = "default",
    datasets: list[str] | None = None,
    sites: list[str] | None = None,
    start: str | None = None,
    end: str | None = None,
    target: str | None = None,
    method: str = "logistic",
    peak_hours: bool = False,
    suspects: bool = True,
) -> tuple[pd.DataFrame, dict[str, Any], list[str]]:
    """(enregistrements de la campagne décidés par la tête, réglages lus, remarques).

    `flagged` : statut « positive » de `kit <détecteur> score`, ou « suspect » si `suspects`.
    `start`, `end` : jours locaux compris (AAAA-MM-JJ). `peak_hours` : seulement les heures
    `peak_hours_local`, celles de la cible si elle a les siennes (`config_for`) ; le test ne vaut
    alors que pour elles. Écartés et dits : sans heure (avec `peak_hours`), jamais décidés,
    drapeau d'exclusion, son inutilisable."""
    from kit.core.heures import in_hours, utc_offsets, whole_day
    from kit.inputs.dataset import local_days, local_minutes, point_of, recordings_table
    from kit.inputs.frozen import frozen_recordings
    from kit.inputs.labels import config_for
    from kit.inputs.qc import excluding_flags, is_excluded
    from kit.service import head_id, load_head

    _, params = load_head(con, encoder_id, version, target, method, cfg=cfg)
    version, target = params["version"], params["target"]
    model_id, tid = head_id(encoder_id, version, target, method), params["threshold_id"]
    rec = recordings_table(con)
    offset = utc_offsets(cfg, rec["dataset"])
    rec["day"] = local_days(rec["start_utc"], offset)
    minutes = local_minutes(rec["start_utc"], offset)
    rec["point"] = point_of(rec)
    keep = np.ones(len(rec), dtype=bool)
    for column, wanted in (("dataset", datasets), ("site", sites)):
        if wanted:
            unknown = sorted(set(wanted) - set(rec[column].dropna().astype(str)))
            if unknown:
                raise ValueError(f"inconnu dans la base ({column}) : {', '.join(unknown)}")
            keep &= rec[column].astype(str).isin(wanted).to_numpy()
    for bound in (start, end):
        if bound:
            pd.Timestamp(bound)  # une date illisible lève ici, avant de comparer du texte
    if start or end:
        day = rec["day"]
        keep &= (day.notna() & (day >= (start or "")) & (day <= (end or "9999"))).to_numpy()
    notes = []
    slots = (config_for(cfg, target).get("peak_hours_local") if peak_hours else None) or [[0, 24]]
    if not whole_day(slots):  # 24 h sur 24 : rien à filtrer, pas même une heure inconnue
        hourless = int((keep & minutes.isna().to_numpy()).sum())
        if hourless:
            notes.append(
                f"{hourless} enregistrements sans heure écartés : on ne sait pas s'ils sont aux "
                "heures de pic"
            )
        keep &= in_hours(minutes / 60, slots)
    rec = rec[keep]
    if rec.empty:
        why = "".join(f" ; {note}" for note in notes)
        raise ValueError(
            f"aucun enregistrement dans cette campagne (jeu, site, dates, heures){why}"
        )
    flags = excluding_flags(cfg)
    excluded = rec["qc_flags"].map(lambda q: is_excluded(q, flags)).astype(bool)
    if excluded.any():
        notes.append(f"{int(excluded.sum())} enregistrements écartés par le contrôle qualité")
        rec = rec[~excluded]
    held = rec["recording_id"].isin(frozen_recordings(cfg))
    if held.any():  # garde du jeu de test : un bilan d'élusion est une mesure du modèle
        notes.append(
            f"{int(held.sum())} enregistrements réservés au test (gelés, ou sur un point d'écoute "
            "de test du plan), hors de l'élusion : les écouter ici jugerait le modèle dessus"
        )
        rec = rec[~held]
    if rec.empty:
        raise ValueError(f"rien à tirer dans cette campagne : {' ; '.join(notes)}")
    status = pd.read_sql_query(
        "SELECT recording_id, status FROM decisions WHERE encoder_id = ? AND head_version = ? "
        "AND threshold_id = ?", con, params=(encoder_id, version, tid),
    )  # fmt: skip
    best = pd.read_sql_query(
        "SELECT w.recording_id, MAX(s.score) AS score FROM scores s JOIN windows w "
        "USING (window_id) WHERE s.model_id = ? GROUP BY w.recording_id", con, params=(model_id,),
    )  # fmt: skip
    total = len(rec)
    rec = rec.merge(status, on="recording_id").merge(best, on="recording_id")
    if rec.empty:
        raise ValueError(
            f"aucune décision de {tid} dans cette campagne : lancer d'abord "
            f"`kit <détecteur> score --encoder {encoder_id}`"
        )
    if len(rec) < total:
        notes.append(
            f"{total - len(rec)} enregistrements sans décision de cette tête (pas encodés ou pas "
            "scorés) : hors du test, il ne dit rien d'eux"
        )
    called = {"positive", "suspect"} if suspects else {"positive"}
    rec["flagged"] = rec["status"].isin(called)
    trained_at = params.get("trained_at")
    if trained_at:
        learned = {
            r[0]
            for r in con.execute(
                "SELECT recording_id FROM spans WHERE created_at <= ? UNION SELECT w.recording_id "
                "FROM labels l JOIN windows w USING (window_id) WHERE l.created_at <= ?",
                (trained_at, trained_at),
            )
        }
        k = int(rec["recording_id"].isin(learned).sum())
        if k:
            notes.append(
                f"{k} enregistrements étaient déjà écoutés quand la tête a été entraînée : elle a "
                "pu les apprendre, et le rappel est alors flatteur ; le test est fait pour une "
                "campagne nouvelle"
            )
    settings = {
        "encodeur": encoder_id, "tete": version, "methode": method, "cible": target,
        "threshold_id": tid, "seuil": params["threshold"], "jeux": datasets, "sites": sites,
        "du": start, "au": end, "heures_de_pic": peak_hours, "suspects_signales": suspects,
    }  # fmt: skip
    columns = ["recording_id", "dataset", "site", "mic_id", "point", "day", "duration_s", "score",
               "flagged"]  # fmt: skip
    return rec[columns].reset_index(drop=True), settings, notes


def recording_truth(con: sqlite3.Connection, ids: pd.Series, target: str) -> pd.DataFrame:
    """Ce que l'écoute a dit de chaque enregistrement (index `recording_id`) : `present` (la cible,
    sûre, dans la dernière version : `dataset.heard_recordings`), `heard` (écouté en entier),
    `doubt` (écouté en entier, présence soupçonnée mais pas sûre, ou son étouffé), `unusable`."""
    from kit.evaluation.evaluate import MIN_LISTENED
    from kit.inputs.dataset import (
        _union_by_recording,
        heard_recordings,
        load_spans,
        recording_durations,
        silent_recordings,
    )
    from kit.inputs.qc import DISCARD_FLAG

    out = pd.DataFrame(index=pd.Index(ids, name="recording_id"))
    out["present"] = out.index.isin(heard_recordings(con, target))
    silent = out.index.isin(silent_recordings(con, target))
    spans, _ = load_spans(con)
    if "searched" in spans:  # plusieurs cibles : un extrait où on ne la cherchait pas
        known = spans["searched"].map(lambda s: not s or s != s or target in str(s).split("|"))
        spans = spans[known.astype(bool)]
    joined = _union_by_recording(spans[["recording_id", "start_s", "end_s"]])
    length = joined["recording_id"].map(recording_durations(con))
    seconds = (np.minimum(joined["end_s"], length) - joined["start_s"]).clip(lower=0)
    share = seconds.groupby(joined["recording_id"]).sum(min_count=1)
    share = share / length.groupby(joined["recording_id"]).first()
    whole = out.index.isin(share.index[share >= MIN_LISTENED])
    out["heard"] = silent | whole
    out["doubt"] = whole & ~silent & ~out["present"]
    marked = {
        r[0]
        for r in con.execute(
            "SELECT recording_id FROM recordings WHERE json_extract(qc_flags, ?) IS NOT NULL "
            "AND json_extract(qc_flags, ?) NOT IN (0, 'false')",
            (f"$.{DISCARD_FLAG}",) * 2,
        )
    }
    out["unusable"] = out.index.isin(marked)
    return out


def campaign_units(recordings: pd.DataFrame, truth: pd.DataFrame, unit: str) -> pd.DataFrame:
    """Une ligne par unité, pour `draw_elusion` : `unit`, `score`, `flagged`, `present`, `doubt`,
    `unusable`, `n_recordings`.

    Présence d'une unité : oui dès qu'un de ses enregistrements a la cible, même si le reste n'est
    pas écouté ; non si tous ceux qui sont utilisables ont été écoutés en entier. Un point
    d'écoute-jour signalé dont toutes les détections ont été écoutées et démenties compte pour
    « non » sans écouter le reste du jour : l'espèce n'y a pas été trouvée. S'il la cachait
    ailleurs dans la journée, le rappel serait un peu surestimé (dit dans le document)."""
    if unit not in UNITS:
        raise ValueError(f"unité inconnue : {unit!r} ({', '.join(UNITS)})")
    r = recordings.join(truth, on="recording_id")
    r["unit"] = r["recording_id"] if unit == "enregistrement" else r["point"] + "|" + r["day"]
    r["open"] = ~r["heard"] & ~r["present"] & ~r["unusable"]
    r["open_flagged"] = r["open"] & r["flagged"]
    out = r.groupby("unit", as_index=False).agg(
        score=("score", "max"), flagged=("flagged", "max"), some=("present", "max"),
        doubt=("doubt", "max"), open=("open", "max"), open_flagged=("open_flagged", "max"),
        unusable=("unusable", "min"), n_recordings=("recording_id", "size"),
    )  # fmt: skip
    done = np.where(out["flagged"], ~out["open_flagged"], ~out["open"]) & ~out["unusable"]
    out["present"] = np.where(out["some"], 1.0, np.where(done, 0.0, np.nan))
    out["doubt"] = out["doubt"] & (out["present"] != 1)
    return out.drop(columns=["some", "open", "open_flagged"])


# --- File d'écoute et bilan ----------------------------------------------------------------------


def make_elusion(
    con: sqlite3.Connection,
    cfg: dict,
    recordings: pd.DataFrame,
    settings: dict[str, Any],
    rule: Rule,
    n: int,
    unit: str = "enregistrement",
    n_flagged: int = 0,
    seed: int = 0,
    name: str = "elusion",
) -> tuple[Path, pd.DataFrame, list[str]]:
    """Tire, puis écrit la file `<files>/<name>/` : `candidats.csv` et `LISEZMOI.md` (poste
    d'annotation), `tirage.csv` (une ligne par unité : strate et probabilité), `cadre.csv` (les
    enregistrements de la campagne) et `regle.json` (règle de décision, réglages, graine). Un
    dossier déjà là n'est jamais réécrit : on l'écoute peut-être déjà.

    La file ne contient ni score ni strate : savoir qu'un score est haut influence l'oreille.
    Renvoie (dossier, tirage, remarques)."""
    from datetime import datetime

    from kit.annotation.plan import split_extracts
    from kit.annotation.selection import queue_dir, write_queue
    from kit.annotation.workbench import CANDIDATE_COLUMNS

    folder = queue_dir(cfg) / name
    if not name or Path(name).name != name:
        raise ValueError(f"nom de file {name!r} : un nom de dossier simple")
    if folder.exists():
        raise ValueError(f"la file {name} existe déjà ({folder}) : rien n'est réécrit, choisir un "
                         "autre nom")  # fmt: skip
    notes = []
    if unit == "jour" and recordings["day"].isna().any():
        k = int(recordings["day"].isna().sum())
        notes.append(f"{k} enregistrements sans date : hors du test par jour")
        recordings = recordings[recordings["day"].notna()]
    truth = recording_truth(con, recordings["recording_id"], settings["cible"])
    lost = truth["unusable"] & ~truth["present"]
    if lost.any():  # connus d'avance : hors du cadre
        notes.append(f"{int(lost.sum())} enregistrements au son inutilisable : hors du test")
        recordings = recordings[~recordings["recording_id"].isin(truth.index[lost])]
    units = campaign_units(recordings, truth, unit)
    drawn = draw_elusion(units, n, n_flagged, seed)
    frame = recordings.copy()
    frame["unit"] = (
        frame["recording_id"] if unit == "enregistrement" else frame["point"] + "|" + frame["day"]
    )
    taken = frame.merge(drawn.loc[drawn["drawn"], ["unit", "stratum"]], on="unit")
    # Unité signalée tirée : seules ses détections sont à vérifier (`campaign_units`).
    taken = taken[(taken["stratum"] != FLAGGED) | taken["flagged"]]
    taken = taken[~taken["recording_id"].isin(truth.index[truth["heard"]])]
    info = pd.read_sql_query("SELECT recording_id, path, start_utc FROM recordings", con)
    queue = taken.merge(info, on="recording_id").sort_values("recording_id")
    queue = queue.sample(frac=1.0, random_state=seed)
    queue = queue.assign(offset_s=0.0, dur_s=queue["duration_s"].astype(float).round(2),
                         score=np.nan, reason="elusion", source="plan")  # fmt: skip
    queue = split_extracts(queue.reindex(columns=CANDIDATE_COLUMNS), EXTRACT_S)
    zero = zero_bound(drawn)
    hours = queue["dur_s"].sum() / 3600
    about = {
        "méthode": "elusion : unités écartées par le modèle, tirées au hasard par strate de score",
        "unité": UNITS[unit],
        "graine": seed,
        "consigne": "écouter chaque enregistrement en entier (tous ses extraits), jusqu'au bout de "
        "la file ; un enregistrement sauté fausse le calcul. Ne pas ouvrir tirage.csv ni cadre.csv "
        "avant la fin : les scores influencent l'oreille",
        "règle de décision, écrite avant l'écoute": rule.text(unit),
        "bilan": f"kit <détecteur> elusion-bilan {name}",
    }
    if unit == "jour":
        about["raccourci"] = (
            "un point d'écoute-jour est réglé dès que l'espèce y est entendue : ses autres "
            "enregistrements peuvent alors rester sans écoute"
        )
    write_queue(cfg, queue, name, about)
    drawn.to_csv(folder / "tirage.csv", index=False)
    frame.to_csv(folder / "cadre.csv", index=False)
    record = settings | {
        "unite": unit, "n": n, "n_signales": n_flagged, "graine": seed,
        "regle": {"rappel_min": rule.min_recall, "manques_max": rule.max_missed},
        "strates": {k: list(v) for k, v in STRATA.items()}, "niveau": LEVEL,
        "manques_au_plus_si_rien_trouve": zero,
        "tire_le": datetime.now().isoformat(timespec="seconds"),
    }  # fmt: skip
    (folder / "regle.json").write_text(
        json.dumps(record, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    test = drawn[drawn["drawn"]]
    what = UNITS[unit]
    notes.append(
        f"{int((test['stratum'] != FLAGGED).sum())} {what} écartés tirés"
        + (f", {int((test['stratum'] == FLAGGED).sum())} signalés" if n_flagged else "")
        + f" ; {queue['recording_id'].nunique()} enregistrements, {hours:.1f} h de son"
    )
    line = f"même si l'écoute n'y trouve rien, jusqu'à {zero} {what} manqués resteront possibles"
    if already := known_missed(drawn):
        line += f" (dont {already} déjà connus)"
    if rule.min_recall is not None:
        line += (
            f" ; pour garantir un rappel de {rule.min_recall:g}, il faudra au moins "
            f"{confirmed_needed(zero, rule.min_recall)} {what} signalés et confirmés"
        )
    else:
        share = zero / max(int((~drawn["flagged"].astype(bool)).sum()), 1)
        line += f" ({share:.1%} de ce qui est écarté ; critère : {rule.max_missed:.1%})"
        if share > rule.max_missed:
            line += " : critère hors d'atteinte avec cet effectif, tirer davantage"
    return folder, drawn, [*notes, line]


def read_elusion(
    con: sqlite3.Connection, folder: Path
) -> tuple[pd.DataFrame, Rule, dict[str, Any]]:
    """(tirage avec ce que l'écoute a dit depuis, règle, réglages). Score, strate et décision du
    modèle sont ceux du jour du tirage ; seule la vérité est relue en base."""
    missing = [f for f in FILES if not (folder / f).exists()]
    if missing:
        raise ValueError(f"{folder} n'est pas une file d'élusion : {', '.join(missing)} absent")
    settings = json.loads((folder / "regle.json").read_text(encoding="utf-8"))
    rule = Rule(settings["regle"]["rappel_min"], settings["regle"]["manques_max"])
    text = {"unit": str, "recording_id": str, "point": str, "day": str}
    drawn = pd.read_csv(folder / "tirage.csv", dtype=text)
    frame = pd.read_csv(folder / "cadre.csv", dtype=text)
    truth = recording_truth(con, frame["recording_id"], settings["cible"])
    now = campaign_units(frame.drop(columns="unit"), truth, settings["unite"]).set_index("unit")
    old = drawn["present"]
    for column in ("present", "doubt", "unusable"):
        drawn[column] = drawn["unit"].map(now[column])
    # Connue au tirage : elle le reste, même si une correction rouvre la question.
    known = drawn["stratum"] == KNOWN
    drawn.loc[known, "present"] = drawn.loc[known, "present"].fillna(old[known])
    return drawn, rule, settings


def elusion_report(con: sqlite3.Connection, folder: Path) -> tuple[Elusion, dict[str, Any]]:
    """Bilan d'une file d'élusion écoutée (`kit <détecteur> elusion-bilan`). Une présence douteuse
    compte pour absente ; la remarque donne le résultat si elle comptait pour présente, qu'elle soit
    parmi les écartées (le rappel baisse) ou parmi les signalées (il monte)."""
    drawn, rule, settings = read_elusion(con, folder)
    result = estimate_elusion(drawn, rule, settings["unite"])
    doubt = drawn["doubt"].astype(bool) & (drawn["present"] == 0) & counted(drawn)
    if doubt.any():
        flagged = int((doubt & drawn["flagged"].astype(bool)).sum())
        other = drawn.copy()
        other.loc[doubt, "present"] = 1.0
        alt = estimate_elusion(other, rule, settings["unite"])
        text = f"manqués {alt.missed[0]:.0f} [{alt.missed[1]:.0f} ; {alt.missed[2]:.0f}]"
        if alt.recall is not None:
            text += f", rappel {alt.recall[0]:.2f} [{alt.recall[1]:.2f} ; {alt.recall[2]:.2f}]"
        result.notes.append(
            f"{int(doubt.sum())} unités où l'écoute hésite ({int(doubt.sum()) - flagged} écartées "
            f"par le modèle, {flagged} signalées), comptées sans l'espèce. Comptées avec : {text}"
            f" ; verdict « {alt.verdict} »"
        )
    return result, settings
