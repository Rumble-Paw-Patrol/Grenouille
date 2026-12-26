"""Seuil de décision choisi là où l'on décide : par enregistrement ou par extrait (30 s).

Le seuil par défaut (`regularization/decision.choose_threshold`, n° 229) se règle fenêtre par
fenêtre, sur une précision plancher, alors que la décision se prend par enregistrement. Un
enregistrement de 2 min compte environ 79 fenêtres : une petite part de fenêtres signalées à tort
suffit à le déclarer positif. Ici (proposition du 08/12/2026, retenue par Léonard le 09/12) :

- l'unité est l'enregistrement ou l'extrait ; son score est celui de sa meilleure fenêtre ;
- elle est signalée dès que ce score atteint le seuil, sans règle « 3 fenêtres sur 10 s » ;
- le seuil se choisit selon l'usage du projet, par l'une de deux règles (`decision` de son
  `detecteur.yaml`) : au plus `max_false_positives` unités signalées à tort pour 100 unités
  écoutées sans la cible (phénologie : une fausse présence coûte cher), ou au moins `min_recall`
  des unités où elle chante (prospection : on réécoute tout ce qui est signalé).

Ni l'une ni l'autre ne dépend de la prévalence, inconnue sur le terrain : chacune se compte dans
une seule classe. Sans `decision.unit`, rien de ce module ne sert : le seuil d'avant.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from kit.evaluation.evaluate import MIN_LISTENED, to_recordings

UNITS = {"recording": "enregistrement", "extract": "extrait"}
EXTRACT_S = 30.0
# Compromis montrés par `kit <détecteur> seuil`.
TOLERANCES = (1.0, 2.0, 5.0, 10.0, 20.0)
RECALLS = (0.8, 0.9, 0.95)


@dataclass(frozen=True)
class UnitRule:
    """Règle du seuil par unité : l'une des deux exigences, l'autre à None."""

    unit: str
    max_false_positives: float | None = None  # pour 100 unités sans la cible
    min_recall: float | None = None
    extract_s: float = EXTRACT_S

    def __post_init__(self) -> None:
        if self.unit not in UNITS:
            raise ValueError(
                f"decision.unit {self.unit!r} : recording (enregistrement), extract (extrait) ou "
                "vide (seuil par fenêtre, sur decision.min_precision)"
            )
        if (self.max_false_positives is None) == (self.min_recall is None):
            raise ValueError(
                "decision.unit demande une exigence et une seule : decision.max_false_positives "
                "(unités signalées à tort pour 100 sans la cible) ou decision.min_recall (part "
                "des unités avec la cible à retrouver)"
            )
        fp, recall = self.max_false_positives, self.min_recall
        if fp is not None and not 0 <= fp < 100:
            raise ValueError(f"decision.max_false_positives {fp} : attendu de 0 à 100 exclu")
        if recall is not None and not 0 < recall <= 1:
            raise ValueError(f"decision.min_recall {recall} : attendu entre 0 (exclu) et 1")
        if self.extract_s <= 0:
            raise ValueError(f"decision.extract_s {self.extract_s} : attendu au-dessus de 0")

    @property
    def tag(self) -> str:
        """Fin de l'identifiant du seuil : `enr-fp5`, `ext30-r0.95`."""
        unit = "enr" if self.unit == "recording" else f"ext{self.extract_s:g}"
        if self.min_recall is None:
            return f"{unit}-fp{self.max_false_positives:g}"
        return f"{unit}-r{self.min_recall:g}"


def decision_section(cfg: dict) -> dict[str, Any]:
    """La section `decision` de la configuration, vide si elle manque. `unit:recording`, sans
    espace après le deux-points, n'est pas un réglage pour YAML mais un mot : la section entière
    devient ce mot. Refusé en le disant, au lieu d'un « 'str' object has no attribute 'get' »."""
    decision = cfg.get("decision") or {}
    if isinstance(decision, dict):
        return decision
    found = decision if isinstance(decision, str) else repr(decision)
    raise ValueError(
        f"section decision illisible dans detecteur.yaml : « {found} » n'est pas un réglage. Il "
        "faut un nom, un deux-points, une espace, puis la valeur, un réglage par ligne ; par "
        "exemple « unit: recording », et non « unit:recording »"
    )


def _number(decision: dict[str, Any], key: str) -> float | None:
    """`decision.<key>` en nombre, None s'il est vide ; un texte est refusé en nommant la clé."""
    value = decision.get(key)
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        raise ValueError(
            f"decision.{key} : un nombre est attendu (point pour la virgule), « {value} » "
            "est écrit dans detecteur.yaml"
        ) from None


def unit_rule(cfg: dict) -> UnitRule | None:
    """Règle par unité du détecteur (section `decision`), None si `decision.unit` est vide : le
    seuil par fenêtre d'avant. Une exigence écrite sans unité est refusée : elle serait muette.
    Une section ou un nombre illisible est refusé en le disant (`decision_section`, `_number`)."""
    decision = decision_section(cfg)
    unit = decision.get("unit")
    fp, recall = _number(decision, "max_false_positives"), _number(decision, "min_recall")
    if unit is None:
        if fp is not None or recall is not None:
            raise ValueError(
                "decision.max_false_positives et decision.min_recall demandent decision.unit : "
                "recording (enregistrement) ou extract (extrait)"
            )
        return None
    extract_s = _number(decision, "extract_s")
    return UnitRule(str(unit), fp, recall, EXTRACT_S if extract_s is None else extract_s)


def _reachable(scores: np.ndarray) -> np.ndarray:
    """Scores où −inf veut dire « jamais signalable » : une fenêtre arrêtée par une porte du
    seuillage en amont porte un score fini (`GATED_SCORE`, −1e6), qui passerait pour un seuil
    possible ; NaN (sans score) de même."""
    from kit.heads.signal_processing import GATED_SCORE

    scores = np.asarray(scores, dtype=float)
    return np.where(scores > GATED_SCORE, scores, -np.inf)


def open_questions(con: sqlite3.Connection, target: str) -> pd.DataFrame:
    """Passages (`recording_id`, `start_s`, `end_s`) où l'écoute ne permet pas de dire que la cible
    est absente : la cible, sûre ou douteuse, une étiquette incertaine ou inconnue, un son étouffé.
    Dernière version des écoutes. Mêmes critères que `dataset.silent_recordings`, qui ne dit pas où
    dans l'enregistrement ; il le faut pour juger un extrait."""
    from kit.inputs.dataset import _MUFFLED_LABELS, current_intervals, current_labels, load_spans
    from kit.inputs.labels import is_unknown, target_of

    def is_open(labels: pd.Series) -> pd.Series:
        return (
            (labels.map(target_of) == target)
            | labels.isin(("uncertain", *_MUFFLED_LABELS))
            | labels.map(is_unknown).astype(bool)
        )

    labels = current_labels(con)
    labels = labels.assign(start_s=labels["offset_s"], end_s=labels["offset_s"] + labels["dur_s"])
    spans, intervals = load_spans(con)
    valid = current_intervals(spans, intervals)
    parts = [labels[is_open(labels["label"])], valid[is_open(valid["label"])],
             spans[is_open(spans["other_label"])]]  # fmt: skip
    columns = ["recording_id", "start_s", "end_s"]
    parts = [part[columns] for part in parts if len(part)]
    return pd.concat(parts, ignore_index=True) if parts else pd.DataFrame(columns=columns)


def decision_units(
    data: pd.DataFrame,
    y: np.ndarray,
    scores: np.ndarray,
    unit: str,
    extract_s: float = EXTRACT_S,
    folds: np.ndarray | None = None,
    groups: np.ndarray | None = None,
    doubts: pd.DataFrame | None = None,
) -> pd.DataFrame:
    """Une ligne par unité : `recording_id`, `score` (meilleure fenêtre), `y` (1 si une fenêtre
    est positive), `fold`, `group` (point d'écoute).

    `data` : jeu de `dataset.training_set` (recording_id, offset_s, dur_s, point, listened). Une
    unité négative n'est gardée que si elle a été écoutée en entier (au moins 95 %, S4) : sinon
    son score serait le maximum d'une partie seulement, et elle paraîtrait trop calme. Une unité
    positive est gardée même écoutée en partie : son score ne peut qu'être plus bas qu'en service.
    Une fenêtre à cheval sur deux extraits va à celui qui contient son milieu. Une unité dont
    toutes les fenêtres sont arrêtées par une porte a pour score −inf : jamais signalée, comptée.

    `doubts` (`open_questions`) : une unité négative qui en touche un n'est pas jugée. Ses fenêtres
    douteuses ne sont pas dans `data` : son score serait celui des autres, donc trop calme.

    `duration_s` (facultatif, durée de l'enregistrement) : découpe comme les files d'écoute
    (`plan.split_extracts`), le dernier extrait allant jusqu'au bout. Un clip de 20 s est un extrait
    de 20 s, 45 s en font deux, et 95 % se compte sur cette longueur. Sans durée, tout extrait est
    supposé long de `extract_s`."""
    frame = pd.DataFrame(
        {
            "recording_id": data["recording_id"].to_numpy(),
            "score": _reachable(scores),
            "y": np.asarray(y).astype(int),
            "fold": np.asarray(folds) if folds is not None else -1,
            "group": np.asarray(groups) if groups is not None else data["point"].to_numpy(),
        }
    )
    of_recording = frame.groupby("recording_id")[["fold", "group"]].first()
    if unit == "recording":
        listened = data["listened"].to_numpy(dtype=float) if "listened" in data else None
        out = to_recordings(
            frame["score"].to_numpy(), frame["y"].to_numpy(), frame["recording_id"].to_numpy(),
            listened=listened,
        )  # fmt: skip
        if doubts is not None:
            unsure = out["recording_id"].isin(doubts["recording_id"])
            out = out[(out["y"] == 1) | ~unsure].reset_index(drop=True)
        return out.join(of_recording, on="recording_id")
    if unit != "extract":
        raise ValueError(f"unité inconnue : {unit!r} (recording ou extract)")
    start = data["offset_s"].to_numpy(dtype=float)
    end = start + data["dur_s"].to_numpy(dtype=float)
    extract = np.floor((start + end) / 2 / extract_s + 1e-9)
    lo, hi = extract * extract_s, (extract + 1) * extract_s
    if "duration_s" in data:
        length = data["duration_s"].to_numpy(dtype=float)
        known = np.isfinite(length) & (length > 0)
        last = np.maximum(np.floor(length / extract_s + 0.5), 1) - 1
        extract = np.where(known, np.minimum(extract, last), extract)
        lo = extract * extract_s
        hi = np.where(known & (extract == last), length, lo + extract_s)
    frame["extract"] = extract.astype(int)
    frame["start"], frame["end"] = np.maximum(start, lo), np.minimum(end, hi)
    frame["lo"], frame["length"] = lo, hi - lo
    frame = frame.sort_values(["recording_id", "extract", "start"])
    keys = [frame["recording_id"], frame["extract"]]
    # Temps couvert par la réunion des fenêtres jugées de l'extrait.
    reach = frame.groupby(["recording_id", "extract"])["end"].cummax()
    before = reach.groupby(keys).shift().fillna(-np.inf)
    frame["new"] = (frame["end"] - np.maximum(frame["start"], before)).clip(lower=0)
    out = frame.groupby(["recording_id", "extract"], as_index=False).agg(
        score=("score", "max"), y=("y", "max"), covered=("new", "sum"),
        lo=("lo", "first"), length=("length", "first"),
    )  # fmt: skip
    sure = out["covered"] >= MIN_LISTENED * out["length"] - 1e-6
    if doubts is not None:
        met = out.reset_index().merge(doubts, on="recording_id")
        met = met[(met["start_s"] < met["lo"] + met["length"]) & (met["end_s"] > met["lo"])]
        sure &= ~out.index.isin(met["index"])
    out = out[(out["y"] == 1) | sure]
    out = out.drop(columns=["covered", "lo", "length"]).join(of_recording, on="recording_id")
    return out.reset_index(drop=True)


def pick_threshold(y: np.ndarray, scores: np.ndarray, rule: UnitRule) -> float:
    """Seuil de la règle sur ces unités (signalée : score ≥ seuil).

    Faux positifs : parmi les seuils qui n'en laissent pas plus que la tolérance, celui qui
    retrouve le plus d'unités positives, à égalité le plus haut. Rappel : le plus haut seuil qui
    atteint le rappel demandé. +inf si aucun seuil ne retrouve une unité positive sous la
    tolérance, ou si une porte arrête trop d'unités positives pour atteindre le rappel ; NaN sans
    positif."""
    from kit.heads.regularization.decision import operating_curve

    y, scores = np.asarray(y).astype(int), _reachable(scores)
    usable = np.isfinite(scores)
    if not y.any():
        return float("nan")
    if not (usable & (y == 1)).any():
        return float("inf")
    # Les unités à −inf (fenêtres toutes arrêtées par une porte) ne passent jamais, mais comptent.
    curve = operating_curve(y[usable], scores[usable])
    found = curve["tpr"] * (y[usable] == 1).sum() / (y == 1).sum()
    if rule.min_recall is not None:
        ok = np.flatnonzero(found >= rule.min_recall - 1e-9)
        return float(curve["threshold"][ok[0]]) if len(ok) else float("inf")
    n_neg = int((y == 0).sum())
    wrong = curve["fpr"] * (y[usable] == 0).sum()
    ok = np.flatnonzero(wrong <= rule.max_false_positives / 100 * n_neg + 1e-9)
    if not len(ok) or found[ok].max() <= 0:
        return float("inf")
    return float(curve["threshold"][ok[np.argmax(found[ok])]])


def _shares(y: np.ndarray, flagged: np.ndarray) -> tuple[float, float]:
    """(rappel, faux positifs pour 100 unités sans la cible)."""
    fp = 100 * float(flagged[y == 0].mean()) if (y == 0).any() else float("nan")
    return float(flagged[y == 1].mean()) if (y == 1).any() else float("nan"), fp


def choose_unit_threshold(
    units: pd.DataFrame,
    rule: UnitRule,
    min_positives: int = 30,
    n_boot: int = 1000,
    seed: int = 0,
) -> dict[str, Any]:
    """Seuil d'une règle par unité sur les scores hors-fold (`decision_units`), avec ce qu'il vaut
    sur des points d'écoute qu'il n'a pas vus.

    1. `threshold` : `pick_threshold` sur toutes les unités ; `recall` et `false_positives` y sont
       mesurés sur les unités qui l'ont choisi, donc un peu flatteurs.
    2. `crossfit_*` : pour chaque fold (points d'écoute entiers), seuil choisi sur les autres folds
       puis appliqué à celui-ci (R74) ; intervalle à 95 % par tirage avec remise des points
       d'écoute (n° 139). Il vise de nouveaux points d'écoute semblables à ceux-ci ; il ne contient
       pas la variation due au choix du seuil et suppose les points indépendants.
    3. `status` : « unreachable » (rien ne sera signalé), « provisional » (trop peu d'unités pour
       s'y fier, ou exigence manquée hors-fold même en étant optimiste), « ok ». `notes` : pourquoi.

    Le dictionnaire garde les clés que lisent l'entraînement et l'affichage du seuil par fenêtre ;
    `decision_unit` le distingue."""
    from kit.heads.regularization.decision import _unit_counts

    y, scores = units["y"].to_numpy(int), units["score"].to_numpy(float)
    n_pos, n_neg = int(y.sum()), int((y == 0).sum())
    name = UNITS[rule.unit]
    if not n_pos or not n_neg:
        raise ValueError(
            f"seuil par {name} : {n_pos} {name}s avec la cible et {n_neg} sans elle écoutés en "
            f"entier (à {100 * MIN_LISTENED:g} % au moins, sans doute ni étiquette "
            f"inconnue) ; il faut des deux (en écouter d'autres "
            f"{'avec' if not n_pos else 'sans'} la cible)"
        )
    threshold = pick_threshold(y, scores, rule)
    recall, fp = _shares(y, scores >= threshold)
    positive = units[units["y"] == 1]
    out: dict[str, Any] = {
        "decision_unit": rule.unit,
        "extract_s": rule.extract_s if rule.unit == "extract" else None,
        "max_false_positives": rule.max_false_positives,
        "min_recall": rule.min_recall,
        "threshold": threshold,
        "recall": recall,
        "false_positives": fp,
        "n_pos_units_decided": n_pos,
        "n_neg_units_decided": n_neg,
        "n_pos_recordings": int(positive["recording_id"].nunique()),
        "n_pos_units": int(positive["group"].nunique()),
        "annotated_prevalence": n_pos / len(y),
        # Sans objet pour cette règle : elle ne lit ni précision, ni prévalence.
        "precision": float("nan"),
        "prevalence": None,
        "floor": None,
        "crossfit_precision": float("nan"),
        "crossfit_thresholds": {},
    }
    nan = float("nan")
    for key in ("crossfit_recall", "crossfit_false_positives"):
        out |= {key: nan, f"{key}_lo": nan, f"{key}_hi": nan}
    folds = units["fold"].to_numpy()
    known = folds >= 0
    if known.any():
        decided = np.zeros(len(y), dtype=bool)
        for f in np.unique(folds[known]):
            t = pick_threshold(y[known & (folds != f)], scores[known & (folds != f)], rule)
            out["crossfit_thresholds"][int(f)] = t
            if not np.isnan(t):
                decided[folds == f] = scores[folds == f] >= t
        yk, dk = y[known], decided[known]
        out["crossfit_recall"], out["crossfit_false_positives"] = _shares(yk, dk)
        n1, d1, n0, d0 = _unit_counts(yk, dk, units["group"].to_numpy()[known])
        draw = np.random.default_rng(seed).integers(0, len(n1), size=(n_boot, len(n1)))
        with np.errstate(invalid="ignore", divide="ignore"):
            drawn = {
                "crossfit_recall": d1[draw].sum(1) / n1[draw].sum(1),
                "crossfit_false_positives": 100 * d0[draw].sum(1) / n0[draw].sum(1),
            }
        for key, values in drawn.items():
            values = values[np.isfinite(values)]
            if len(values):
                lo, hi = np.quantile(values, [0.025, 0.975])
                out[f"{key}_lo"], out[f"{key}_hi"] = float(lo), float(hi)

    status, notes = "ok", []
    if not np.isfinite(threshold):
        status = "unreachable"
        stopped = int((_reachable(scores[y == 1]) == -np.inf).sum())
        notes.append(
            f"aucun seuil ne retrouve un {name} avec la cible sans dépasser la tolérance : la "
            "tête ne signalera rien"
            if rule.min_recall is None
            else f"rappel de {rule.min_recall:.0%} hors d'atteinte : le seuillage en amont arrête "
            f"{stopped} {name}s avec la cible sur {n_pos} ; la tête ne signalera rien (baisser "
            "min_recall, ou ouvrir les portes)"
        )
    else:
        if out["n_pos_recordings"] < min_positives:
            status = "provisional"
            notes.append(
                f"{out['n_pos_recordings']} enregistrements positifs (moins de {min_positives}) : "
                "rappel trop incertain, seuil provisoire"
            )
        if rule.min_recall is None and rule.max_false_positives * n_neg < 100:
            status = "provisional"
            needed = (
                f"en écouter au moins {int(np.ceil(100 / rule.max_false_positives))}"
                if rule.max_false_positives
                else "zéro faux positif ici ne prouve pas zéro ailleurs"
            )
            notes.append(
                f"{n_neg} {name}s sans la cible : la tolérance de {rule.max_false_positives:g} "
                f"pour 100 n'en laisse passer aucun, et ne se vérifie pas ; {needed}"
            )
        if rule.min_recall is None and out["crossfit_false_positives_lo"] > (
            rule.max_false_positives
        ):
            status = "provisional"
            notes.append(
                "sur des points d'écoute non vus, plus de faux positifs que la tolérance : seuil "
                "optimiste"
            )
        if rule.min_recall is not None and out["crossfit_recall_hi"] < rule.min_recall:
            status = "provisional"
            notes.append(
                "sur des points d'écoute non vus, rappel sous celui demandé : seuil optimiste"
            )
    out["status"], out["notes"] = status, notes
    return out


def unit_threshold_lines(decision: dict[str, Any], status: str) -> list[str]:
    """Le seuil par unité en clair (`service.threshold_lines` l'appelle) : chaque chiffre avec
    les unités sur lesquelles il est compté."""
    d = decision
    length = f" de {d['extract_s']:g} s" if d["extract_s"] else ""
    name = UNITS[d["decision_unit"]]
    names = f"{name}s{length}"  # « extraits de 30 s » : le s du pluriel suit le mot, pas la durée
    asked = (
        f"au plus {d['max_false_positives']:g} faux positifs pour 100 {names} sans la cible"
        if d["min_recall"] is None
        else f"au moins {d['min_recall']:.0%} des {names} avec la cible"
    )
    n_pos, n_neg = d["n_pos_units_decided"], d["n_neg_units_decided"]
    lines = [
        f"seuil {d['threshold']:.3f}, choisi par {name}{length} (score : meilleure fenêtre) pour "
        f"{asked}",
        f"sur les {names} qui l'ont choisi : {round(d['recall'] * n_pos)} retrouvés sur {n_pos} "
        f"avec la cible, {round(d['false_positives'] / 100 * n_neg)} signalés à tort sur {n_neg} "
        "sans elle",
    ]
    intra = d.get("unit") is not None  # un seul point d'écoute : jugé par enregistrement (B22)
    if np.isfinite(d["crossfit_recall"]):
        judged = "enregistrements" if intra else "points d'écoute"
        lines.append(
            f"sur des {judged} non vus par le seuil : rappel {d['crossfit_recall']:.2f} "
            f"[{d['crossfit_recall_lo']:.2f} ; {d['crossfit_recall_hi']:.2f}], faux positifs "
            f"pour 100 : {d['crossfit_false_positives']:.1f} "
            f"[{d['crossfit_false_positives_lo']:.1f} ; {d['crossfit_false_positives_hi']:.1f}]"
        )
    where = "un seul point d'écoute" if intra else f"{d['n_pos_units']} points d'écoute"
    lines.append(
        f"seuil {status} : {d['n_pos_recordings']} enregistrements positifs sur {where}"
    )
    return lines + [f"· {note}" for note in d["notes"]]


def threshold_table(
    units: pd.DataFrame,
    unit: str,
    extract_s: float = EXTRACT_S,
    tolerances: tuple[float, ...] = TOLERANCES,
    recalls: tuple[float, ...] = RECALLS,
    n_boot: int = 1000,
    seed: int = 0,
) -> pd.DataFrame:
    """Les compromis possibles : une ligne par exigence (`choose_unit_threshold`). Pour choisir
    l'exigence d'après l'usage du projet, avant de l'écrire ; prendre après coup la ligne au plus
    beau chiffre hors-fold rendrait ce chiffre optimiste."""
    rules = [UnitRule(unit, max_false_positives=t, extract_s=extract_s) for t in tolerances]
    rules += [UnitRule(unit, min_recall=r, extract_s=extract_s) for r in recalls]
    rows = []
    for rule in rules:
        d = choose_unit_threshold(units, rule, n_boot=n_boot, seed=seed)
        rows.append(
            {"unite": UNITS[unit], "regle": rule.tag}
            | {
                k: d[k]
                for k in (
                    "threshold", "recall", "false_positives",
                    "crossfit_recall", "crossfit_recall_lo", "crossfit_recall_hi",
                    "crossfit_false_positives", "crossfit_false_positives_lo",
                    "crossfit_false_positives_hi", "n_pos_units_decided", "n_neg_units_decided",
                    "status",
                )
            }
        )  # fmt: skip
    return pd.DataFrame(rows)


def write_unit_curve(units: pd.DataFrame, path: Path) -> Path:
    """CSV de tous les seuils possibles : rappel et faux positifs pour 100, par unité."""
    from kit.heads.regularization.decision import operating_curve

    usable = units[np.isfinite(units["score"])]
    curve = operating_curve(usable["y"].to_numpy(), usable["score"].to_numpy())
    y = units["y"].to_numpy()
    path.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(
        {
            "threshold": curve["threshold"],
            "recall": curve["tpr"] * (usable["y"] == 1).sum() / max((y == 1).sum(), 1),
            "false_positives_per_100": 100 * curve["fpr"] * (usable["y"] == 0).sum()
            / max((y == 0).sum(), 1),
        }
    ).to_csv(path, index=False)  # fmt: skip
    return path
