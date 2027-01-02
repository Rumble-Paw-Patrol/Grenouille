"""Ce qu'on sait de la qualité d'un modèle : la mesure, son incertitude, et comment la dire.

Deux mesures. La réservée l'emporte, sauf si elle repose sur moins d'enregistrements avec la cible
que l'autre et reste fragile (`retenir`) ; la page nomme celle qu'elle montre, et cite l'autre :

1. **réservée** : sur les enregistrements réservés, que le modèle n'a jamais appris. Elle ne se fait
   que sur demande, par une comparaison (`entrainement.comparer`), jamais en ouvrant une page :
   chaque regard sur ce jeu l'use. Elle se compte toujours par enregistrement ;
2. **croisée** : faite à l'entraînement, sur des points d'écoute que ni le modèle, ni son seuil
   n'avaient vus. L'application la compte par enregistrement
   (`entrainement.mesurer_a_l_entrainement`) ; pour un modèle entraîné sans elle, `croisee` lit
   celle du kit (`decision["crossfit_*"]`), parfois comptée par passage ; ses fausses alertes se
   lisent alors dans la précision rangée (`_alertes_du_kit`). Le rappel des écoutes qui ont choisi
   le seuil (`decision["recall"]`) est flatteur : il n'est jamais lu ici.

Un intervalle est l'union du tirage avec remise des points d'écoute et de l'intervalle de Wilson.
Le premier seul est trop étroit avec peu de points, et nul quand tout est juste (100 % de réussite
ne prouve pas 100 %) ; le second seul ignore que les enregistrements d'un point se ressemblent.
"""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass
from statistics import NormalDist
from typing import Any

import numpy as np
import pandas as pd

from kit.naturaliste import textes
from kit.naturaliste.modeles import Modele

RESERVEE, CROISEE = "reservee", "croisee"
MIN_AVEC, MIN_LIEUX = 30, 10  # sous l'un des deux, la mesure est dite fragile
MIN_GROUPE = 10  # enregistrements avec la cible, pour parler d'un site
UNITES = {"recording": "enregistrements", "extract": "extraits de {}", None: "passages de {}"}


@dataclass(frozen=True)
class Groupe:
    """Un site, ou une qualité de son, où le modèle retrouve nettement plus ou moins qu'ailleurs."""

    genre: str  # site, qualite
    nom: str
    trouves: int
    total: int
    fort: bool


@dataclass(frozen=True)
class Qualite:
    """Parts de 0 à 1. `erreurs` None : pas mesurées (le kit n'a pas rangé de quoi les retrouver, ou
    aucun enregistrement écouté en entier sans la cible)."""

    source: str
    unite: str | None  # recording, extract, None : passage
    duree_s: float | None  # durée d'un extrait ou d'un passage
    trouves: float
    trouves_bas: float
    trouves_haut: float
    erreurs: float | None
    erreurs_haut: float | None
    n_avec: int
    n_sans: int
    enregistrements_avec: int
    lieux_avec: int
    le: str  # date de la mesure, ISO
    jeu: str | None = None
    classement: float | None = None  # précision moyenne, 0 à 1 ; seulement dans le détail
    groupes: tuple[Groupe, ...] | None = None  # None : jamais mesurés
    groupes_juges: int = 0  # sites et qualités de son assez écoutés pour être jugés
    un_seul_lieu: bool = False
    lieux_sans: int | None = None  # None : pas compté (mesure du kit, ou d'avant)
    n_par_modele: int = 0  # présences connues seulement par ce qu'un modèle signalait
    enregistrement_s: float | None = None  # durée médiane des enregistrements de la mesure

    @property
    def fragile(self) -> bool:
        return self.enregistrements_avec < MIN_AVEC or self.lieux_avec < MIN_LIEUX

    @property
    def d_un_seul_point(self) -> bool:
        """Le résultat d'un seul point réservé, qui doit rester caché : la part signalée avec, ou
        sans, ce son ne vient que de lui."""
        return self.source == RESERVEE and min(self.lieux_avec, self.lieux_sans or 2) < 2

    def en_json(self) -> dict[str, Any]:
        return asdict(self)


def depuis_json(valeurs: dict[str, Any]) -> Qualite:
    """Une mesure rangée. D'une réservée, seuls les totaux se lisent, même d'un fichier qui en
    garde plus : le résultat d'un site peut être celui d'un seul point réservé."""
    groupes = valeurs.get("groupes")
    if groupes is None or valeurs["source"] == RESERVEE:
        return Qualite(**{**valeurs, "groupes": None, "groupes_juges": 0})
    return Qualite(**{**valeurs, "groupes": tuple(Groupe(**g) for g in groupes)})


def retenir(reservee: Qualite | None, croisee_: Qualite | None) -> Qualite | None:
    """La mesure à montrer. Le choix ne dépend que des effectifs, jamais des valeurs."""
    if reservee is None or croisee_ is None:
        return reservee or croisee_
    maigre = reservee.fragile and (reservee.enregistrements_avec < croisee_.enregistrements_avec)
    return croisee_ if maigre else reservee


def mesures(
    modele: Modele, parametres: dict[str, Any], rangees: dict[str, Any],
    fenetre_s: float | None = None,
) -> tuple[Qualite | None, Qualite | None]:  # fmt: skip
    """(celle qu'on montre, l'autre). `rangees` : le fichier de mesures du modèle ; à défaut d'une
    mesure faite par l'application, celle du kit."""
    faites = [depuis_json(q) for q in (rangees.get("reservees") or {}).values()]
    faites = [q for q in faites if not q.d_un_seul_point]
    reservee = max(faites, key=lambda q: q.le, default=None)
    if rangees.get("croisee") and modele.seuil is not None:
        a_l_entrainement = depuis_json(rangees["croisee"])
    else:  # modèle entraîné sans l'application
        a_l_entrainement = croisee(modele, parametres, fenetre_s)
    q = retenir(reservee, a_l_entrainement)
    return q, a_l_entrainement if q is reservee else reservee


def borne_alertes(
    q: Qualite | None, autre: Qualite | None
) -> tuple[float, str, float | None] | None:
    """(borne haute des fausses alertes que la page montre, son unité, durée des enregistrements où
    elles ont été comptées) : celles de `q`, sinon celles de l'autre mesure
    (`fausses_alertes_ailleurs`) ; None si aucune ne les compte."""
    for mesure in (q, autre):
        if mesure is not None and mesure.unite and mesure.erreurs_haut is not None:
            return mesure.erreurs_haut, mesure.unite, mesure.enregistrement_s
    return None


# --- Mesurer --------------------------------------------------------------------------------------


def _wilson(k: float, n: float, z: float = 1.96) -> tuple[float, float]:
    from kit.evaluation.evaluate import wilson_interval

    bas, haut = wilson_interval(k, n, z)
    return max(0.0, bas), min(1.0, haut)


def _fini(valeur: Any) -> float | None:
    return float(valeur) if valeur is not None and math.isfinite(float(valeur)) else None


def _connu(valeur: float | None) -> bool:
    return valeur is not None


def _alertes_du_kit(parametres: dict[str, Any]) -> tuple[float | None, float | None]:
    """(part des passages sans la cible signalés à tort, borne haute) d'un seuil choisi passage par
    passage. Le kit range la précision p à la part de positifs π, pas les fausses alertes f ; or
    p = πr / (πr + (1 − π)f), r étant la part des présences signalées : f s'en déduit. Borne haute :
    la précision la plus basse avec la plus grande part de présences, ou l'intervalle de Wilson s'il
    va plus haut, sur les enregistrements sans la cible (`metrics`), à défaut les passages. None si
    une valeur manque."""
    d, compte = parametres.get("decision") or {}, parametres.get("metrics") or {}
    part = _fini(d.get("prevalence"))

    def alertes(presences: str, precision: str) -> float | None:
        r, p = _fini(d.get(presences)), _fini(d.get(precision))
        if r is None or not p or part is None or not 0 < part < 1:
            return None
        return min(1.0, part * r * (1 - p) / (p * (1 - part)))

    erreurs = alertes("crossfit_recall", "crossfit_precision")
    haut = alertes("crossfit_recall_hi", "crossfit_precision_lo")
    if erreurs is None:
        return None, None
    n = compte.get("n_neg") if compte.get("level") == "recording" else None
    n = int(n or d.get("n_neg_windows") or 0)
    bornes = [erreurs, haut, _wilson(erreurs * n, n)[1] if n else None]
    return erreurs, max(filter(_connu, bornes)) if n or haut is not None else None


def croisee(modele: Modele, parametres: dict[str, Any], fenetre_s: float | None) -> Qualite | None:
    """La mesure du kit à l'entraînement ; None s'il n'y en a pas, ou si le modèle ne signale
    jamais rien. `parametres` : ceux rangés avec le modèle."""
    d = parametres.get("decision") or {}
    trouves = _fini(d.get("crossfit_recall"))
    if trouves is None or modele.seuil is None:
        return None
    par_passage = modele.unite is None
    suffixe = "windows" if par_passage else "units_decided"
    avec = int(d.get(f"n_pos_{suffixe}") or 0)
    sans = int(d.get(f"n_neg_{suffixe}") or 0)
    if not avec:
        return None
    # Les passages d'un enregistrement se ressemblent : c'est le nombre d'enregistrements qui
    # borne ce qu'on sait, pas celui des passages.
    n = int(d.get("n_pos_recordings") or avec) if par_passage else avec
    bas, haut = _wilson(trouves * n, n)
    if par_passage:
        erreurs, erreurs_haut = _alertes_du_kit(parametres)
    else:
        erreurs, erreurs_haut = _fini(d.get("crossfit_false_positives")), modele.fausses_alertes
        erreurs = None if erreurs is None else erreurs / 100
    return Qualite(
        CROISEE, modele.unite, fenetre_s if par_passage else modele.extrait_s, trouves,
        min(filter(_connu, (bas, _fini(d.get("crossfit_recall_lo"))))),
        max(filter(_connu, (haut, _fini(d.get("crossfit_recall_hi"))))),
        erreurs, erreurs_haut, avec, sans,
        int(d.get("n_pos_recordings") or avec), int(d.get("n_pos_units") or 0), modele.cree_le,
        un_seul_lieu=d.get("unit") is not None,
    )  # fmt: skip


def mesurer(
    unites: pd.DataFrame, le: str, jeu: str | None, classement: float | None,
    n_tirages: int = 1000, graine: int = 0, source_: str = RESERVEE,
) -> Qualite:  # fmt: skip
    """La mesure d'un modèle sur `unites` : une ligne par enregistrement, `y` (1 avec la cible, il
    en faut), `signale`, `group` (point d'écoute), et ce que lit `reperer`."""
    from kit.heads.regularization.decision import _unit_counts

    y, signale = unites["y"].to_numpy(int), unites["signale"].to_numpy(bool)
    n1, d1, n0, d0 = _unit_counts(y, signale, unites["group"].to_numpy())
    tirages = np.random.default_rng(graine).integers(0, len(n1), size=(n_tirages, len(n1)))
    bornes = []
    for total, vus in ((n1, d1), (n0, d0)):
        if not total.sum():
            bornes.append((None, None, None))
            continue
        with np.errstate(invalid="ignore", divide="ignore"):
            parts = vus[tirages].sum(1) / total[tirages].sum(1)
        parts = parts[np.isfinite(parts)]
        bas, haut = _wilson(vus.sum(), total.sum())
        if len(parts):
            bas = min(bas, float(np.quantile(parts, 0.025)))
            haut = max(haut, float(np.quantile(parts, 0.975)))
        bornes.append((float(vus.sum() / total.sum()), bas, haut))
    (trouves, bas, haut), (erreurs, _, erreurs_haut) = bornes
    return Qualite(
        source_, "recording", None, trouves, bas, haut, erreurs, erreurs_haut, int(n1.sum()),
        int(n0.sum()), int(n1.sum()), int((n1 > 0).sum()), le, jeu, classement,
        *((None, 0) if source_ == RESERVEE else reperer(unites)), lieux_sans=int((n0 > 0).sum()),
        n_par_modele=int(unites.loc[y == 1, "par_modele"].sum()) if "par_modele" in unites else 0,
        enregistrement_s=_fini(unites["duree_s"].median()) if "duree_s" in unites else None,
    )  # fmt: skip


def reperer(unites: pd.DataFrame) -> tuple[tuple[Groupe, ...], int]:
    """(groupes qui se distinguent, nombre de groupes jugés).

    Un groupe est un site ou une qualité de son. Il est jugé s'il a au moins `MIN_GROUPE` unités
    avec la cible, et cité si son intervalle ne contient pas la part retrouvée d'ensemble. Plus on
    en juge, plus l'un s'écarte par hasard : l'intervalle s'élargit avec leur nombre (Bonferroni).
    Les points d'un site se ressemblent : c'est un repère, pas un test."""
    avec = unites[unites["y"] == 1]
    if avec.empty:
        return (), 0
    ensemble = float(avec["signale"].mean())
    comptes = []
    for genre in ("site", "qualite"):
        if genre not in avec:
            continue
        connus = avec[avec[genre].notna() & (avec[genre].astype(str) != "")]
        for nom, siens in connus.groupby(connus[genre].astype(str)):
            if MIN_GROUPE <= len(siens) < len(avec):
                comptes.append((genre, nom, int(siens["signale"].sum()), len(siens)))
    if not comptes:
        return (), 0
    z = NormalDist().inv_cdf(1 - 0.05 / (2 * len(comptes)))
    sortie = []
    for genre, nom, k, n in comptes:
        bas, haut = _wilson(k, n, z)
        if bas > ensemble or haut < ensemble:
            sortie.append(Groupe(genre, nom, k, n, bas > ensemble))
    return tuple(sortie), len(comptes)


# --- Dire -----------------------------------------------------------------------------------------


def _duree(secondes: float) -> str:
    entiere = float(secondes).is_integer()
    return textes.duree(secondes) if entiere else f"{textes.nombre(secondes)} s"


def unites(q: Qualite) -> str:
    """« enregistrements », « extraits de 30 s », « passages de 3 s »."""
    return nom_unites(q.unite, q.duree_s)


def nom_unites(unite: str | None, duree_s: float | None) -> str:
    nom = UNITES.get(unite, "passages de {}")
    return nom.removesuffix(" de {}") if duree_s is None else nom.format(_duree(duree_s))


def sur_cent(part: float) -> str:
    """« 72 sur 100 », sans jamais arrondir à une certitude."""
    n = round(100 * part)
    if n == 100 and part < 1:
        return "plus de 99 sur 100"
    return "moins de 1 sur 100" if n == 0 and part > 0 else f"{n} sur 100"


def _bornes(bas: float, haut: float) -> tuple[int, int]:
    """Un intervalle s'arrondit vers l'extérieur."""
    return math.floor(100 * bas + 1e-9), math.ceil(100 * haut - 1e-9)


def nombres(q: Qualite) -> list[tuple[str, str]]:
    """Les deux nombres d'une fiche, avec leur intervalle : (« 72 sur 100 », ce que c'est)."""
    nom = unites(q)
    bas, haut = _bornes(q.trouves_bas, q.trouves_haut)
    sortie = [
        (textes.majuscule(sur_cent(q.trouves)),
         f"{nom} où ce son est présent sont signalés (entre {bas} et {haut})")
    ]  # fmt: skip
    if q.erreurs is not None:
        sortie.append((textes.majuscule(sur_cent(q.erreurs)),
                       f"{nom} sans ce son sont signalés à tort{_jusqu_a(q)}"))  # fmt: skip
    return sortie


def _jusqu_a(q: Qualite) -> str:
    return "" if q.erreurs_haut is None else f" (jusqu'à {_bornes(0, q.erreurs_haut)[1]})"


def fausses_alertes_ailleurs(q: Qualite, autre: Qualite | None) -> str | None:
    """Ce qu'il faut dire des fausses alertes quand la mesure montrée `q` n'en a pas : celles de
    l'autre mesure, avec leur effectif, sinon qu'elles ne sont pas mesurées. Des présences sans
    fausses alertes feraient croire qu'il n'y en a pas."""
    if q.erreurs is not None:
        return None
    if autre is None or autre.erreurs is None:
        return "Fausses alertes : pas mesurées."
    ou = "enregistrements réservés" if autre.source == RESERVEE else unites(autre)
    return (f"Fausses alertes, mesurées à part sur {textes.nombre(autre.n_sans)} {ou} sans ce "
            f"son : {sur_cent(autre.erreurs)}{_jusqu_a(autre)}.")  # fmt: skip


def source(q: Qualite) -> str:
    """D'où vient la mesure, et sur combien."""
    n = f"{textes.nombre(q.n_avec)} {unites(q)} avec ce son"
    lieux = f"à {textes.emplacements(q.lieux_avec)}"
    sans = f"{textes.nombre(q.n_sans)} sans"
    if q.source == RESERVEE:
        return f"Mesuré sur des enregistrements réservés : {n}, {lieux}, et {sans}."
    ou = "des enregistrements" if q.un_seul_lieu else "des emplacements"
    n = n if q.un_seul_lieu else f"{n}, {lieux}"
    return f"Estimé sur {ou} que le modèle n'avait pas appris : {n}, et {sans}."


def flatteuse(q: Qualite) -> str | None:
    """Des présences trouvées là où un modèle signalait ne disent rien de celles qu'il a manquées.
    Dit dès qu'elles font la moitié du total."""
    if 2 * q.n_par_modele < max(q.n_avec, 1):
        return None
    return (f"{textes.nombre(q.n_par_modele)} des {textes.nombre(q.n_avec)} présences ont été "
            "trouvées en écoutant ce qu'un modèle signalait : il en manque sans doute plus que ce "
            "nombre ne le dit. « Vérifier au hasard » en donne une idée plus juste.")  # fmt: skip


def fragilite(q: Qualite) -> str | None:
    if q.un_seul_lieu:
        return "Tout vient d'un seul emplacement : rien ne dit ce que vaut ce modèle ailleurs."
    if not q.fragile:
        return None
    if q.enregistrements_avec < MIN_AVEC:
        return f"Mesure fragile : moins de {MIN_AVEC} enregistrements avec ce son."
    return f"Mesure fragile : ce son vient de moins de {MIN_LIEUX} emplacements."


def points_forts(q: Qualite) -> tuple[list[str], list[str]] | None:
    """(points forts, points faibles), une phrase chacun, sans cause avancée ; None si personne ne
    les a mesurés. Deux listes vides : mesurés, et rien ne s'écarte nettement."""
    if q.groupes is None:
        return None
    forts, faibles = [], []
    for g in q.groupes:
        ou = f"au site {g.nom}" if g.genre == "site" else f"sur les sons de qualité {g.nom}"
        verbe = "Meilleur" if g.fort else "Moins bon"
        (forts if g.fort else faibles).append(
            f"{verbe} {ou} : {textes.nombre(g.trouves)} {unites(q)} retrouvés sur "
            f"{textes.nombre(g.total)}."
        )
    return forts, faibles
