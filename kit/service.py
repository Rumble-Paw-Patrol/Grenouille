"""Couche de service (§4) : le seul point d'entrée de la CLI et de la future GUI.

Les écrans de l'outil (Analyser, Vérifier, Résultats, Modèle) appellent ces fonctions, jamais
les modules de calcul directement : le jour où la GUI remplace la CLI, rien d'autre ne bouge.

Toute décision est estampillée (`encoder_id`, `head_version`, `threshold_id`) : on doit pouvoir
dire de quel modèle vient un « à vérifier » remonté six mois plus tôt (§4).
"""

from __future__ import annotations

import dataclasses
import hashlib
import io
import json
import math
import re
import sqlite3
import tempfile
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path, PureWindowsPath
from typing import Any

import numpy as np
import pandas as pd

from kit.combination.fusion import FusionWeights
from kit.core.config import config_path
from kit.core.db import (
    RECORDING_ID_MODES,
    encoder_params,
    model_params,
    next_version,
    recording_id_for,
    recording_key,
    register_model,
    utc_now,
)
from kit.core.heures import dataset_offsets, utc_offsets
from kit.core.locate import RecordingFinder, check_present, inventory_audio
from kit.embedding.channels import recording_tracks, track_value
from kit.embedding.index import search
from kit.embedding.store import EmbeddingStore, gated_mask
from kit.evaluation.evaluate import (
    cluster_units,
    cross_fitted_recall,
    effective_floor,
    evaluate,
    false_alarms_per_hour,
    likelihood_ratio_of,
    listened_of,
    paired_bootstrap,
    recall_at_precision,
    recall_by_group,
    to_recordings,
    wilson_interval,
)
from kit.evaluation.seuil import (
    EXTRACT_S,
    UNITS,
    choose_unit_threshold,
    decision_units,
    open_questions,
    threshold_table,
    unit_rule,
    unit_threshold_lines,
    write_unit_curve,
)
from kit.heads.head import oof_scores, train_head
from kit.heads.regularization import (
    MIN_LIKELIHOOD_RATIO,
    MIN_POSITIVES,
    choose_threshold,
    fold_ids,
    operating_curve,
    platt,
    precision_at_prevalence,
    prevalence_for,
)
from kit.heads.signal_processing import (
    GATED_SCORE,
    apply_gate,
    load_onsets,
    onset_counts,
    onset_gates,
    recording_persistence,
)
from kit.inputs.dataset import (
    EXCLUDED_LABELS,
    add_versions,
    annotated_spans,
    current_labels,
    embedded_training_set,
    folds_for,
    gap_radius_of,
    intra_point_note,
    local_minutes,
    reannotations,
    recording_durations,
    recordings_table,
    select_target,
    single_class_error,
    target_y,
    training_set,
    unsearched_notes,
)
from kit.inputs.frozen import (
    frozen_recordings,
    frozen_versions,
    guard_tag,
    latest_frozen,
    reserved_recordings,
)
from kit.inputs.ingest import _retired, spare_id
from kit.inputs.labels import (
    LABELS,
    POSITIVE_LABELS,
    QUALITIES,
    SOURCES,
    TARGET_CODES,
    TARGET_INTERVAL_LABELS,
    comment_fields,
    config_for,
    resolve_target,
    signal_of,
)
from kit.inputs.qc import DISCARD_FLAG, apply_annotation_flags, excluding_flags, is_excluded
from kit.results.activity import (
    MIN_DATED,
    SPLIT_S,
    ActivityUnavailable,
    activity_stem,
    curve_correlation,
    daily_probability,
    detections_table,
    diel_index,
    hourly_detections,
    reference_checks,
    reference_notes,
)
from kit.results.aggregate import aggregate_recording, aggregate_rule, rank_points


# Une tête par cible du détecteur, toutes sous la même version (`train_and_register`). Une
# seule cible : les identifiants d'avant, sans cible ; plusieurs : « :<cible> » au bout.
def _target_part(target: str | None, sep: str = ":") -> str:
    return "" if len(TARGET_CODES) == 1 else f"{sep}{resolve_target(target)}"


# Tête d'une autre méthode que la logistique (registre des têtes, `kit … train --methods`) :
# « head-<méthode> » dans l'identifiant, « <méthode>- » dans le dossier ; la logistique garde
# exactement les identifiants et dossiers d'avant (lignes `models`, scores, files d'écoute).
DEFAULT_HEAD = "logistic"


def _method_part(method: str, sep: str) -> str:
    return "" if method == DEFAULT_HEAD else f"{sep}{method}"


def head_id(
    encoder_id: str, version: str, target: str | None = None, method: str = DEFAULT_HEAD
) -> str:
    """`<enc>:head:<v>[:<cible>]` (logistique) ou `<enc>:head-<méthode>:<v>[:<cible>]`."""
    return f"{encoder_id}:head{_method_part(method, '-')}:{version}{_target_part(target)}"


def threshold_id(
    encoder_id: str,
    version: str,
    min_precision: float,
    target: str | None = None,
    method: str = DEFAULT_HEAD,
) -> str:
    return f"{head_id(encoder_id, version, target, method)}:p{min_precision}"


def head_directory(
    cfg: dict,
    encoder_id: str,
    version: str,
    target: str | None = None,
    method: str = DEFAULT_HEAD,
) -> Path:
    """`models/head/<enc>-<v>[-<cible>]` (logistique) ou `<enc>-<méthode>-<v>[-<cible>]`."""
    name = f"{encoder_id}{_method_part(method, '-')}-{version}{_target_part(target, '-')}"
    return config_path(cfg, "models") / "head" / name


def store_for(cfg: dict, encoder_id: str) -> EmbeddingStore:
    return EmbeddingStore(config_path(cfg, "embeddings"), encoder_id)


# --- Entraînement -----------------------------------------------------------------------------


def decision_settings(
    cfg: dict, encoder_id: str, min_precision: float | None = None, target: str | None = None
) -> dict[str, Any]:
    """Réglages du seuil de décision d'un stock (section `decision`, n° 229) : précision
    plancher (`min_precision` donné, sinon `decision.min_precision`), prévalence du stock pour
    cet encodeur et cette cible (`prevalence_for` : None si elle n'est pas connue ; `target`
    facultative s'il n'y a qu'une cible, S40), rapport de vraisemblance minimal du seuil et
    enregistrements positifs en dessous desquels il est provisoire."""
    decision = cfg.get("decision") or {}
    if min_precision is None:
        min_precision = decision.get("min_precision", cfg["benchmark"]["precisions"][0])
    ratio = decision.get("min_likelihood_ratio")
    positives = decision.get("min_positives")
    return {
        "min_precision": float(min_precision),
        "prevalence": prevalence_for(decision, encoder_id, target),
        "min_likelihood_ratio": float(MIN_LIKELIHOOD_RATIO if ratio is None else ratio),
        "min_positives": int(MIN_POSITIVES if positives is None else positives),
    }


_STATUS = {"ok": "fiable", "provisional": "PROVISOIRE", "unreachable": "INATTEIGNABLE"}


def threshold_lines(decision: dict[str, Any]) -> list[str]:
    """Le seuil de décision en clair (`choose_threshold`) : seuil, rappel et précision attendue
    au plancher effectif, à quelle prévalence ; ce qu'il fera sur des micros qu'il n'a pas vus,
    avec intervalles ; effectif ; statut et ses raisons."""
    if not decision:
        return []
    if decision.get("decision_unit"):  # choisi par enregistrement ou par extrait
        return unit_threshold_lines(decision, _STATUS[decision["status"]])
    source = "stock" if decision["prevalence_source"] == "stock" else "jeu annoté"
    lines = [
        f"seuil {decision['threshold']:.3f} : rappel {decision['recall']:.3f}, précision attendue "
        f"{decision['precision']:.3f} (plancher {decision['floor']:.3f} ; prévalence "
        f"{decision['prevalence']:.4f}, {source})"
    ]
    intra = decision.get("unit") == RECORDING_UNIT  # B22 : un seul point, jugé par enregistrement
    if math.isfinite(decision.get("crossfit_recall", float("nan"))):
        judged = "l'enregistrement jugé" if intra else "le micro jugé"
        lines.append(
            f"seuil choisi sans {judged} : rappel {decision['crossfit_recall']:.3f} "
            f"[{decision['crossfit_recall_lo']:.3f} ; {decision['crossfit_recall_hi']:.3f}], "
            f"précision {decision['crossfit_precision']:.3f} "
            f"[{decision['crossfit_precision_lo']:.3f} ; {decision['crossfit_precision_hi']:.3f}]"
        )
    where = "un seul micro" if intra else f"{decision['n_pos_units']} micros"
    lines.append(
        f"seuil {_STATUS.get(decision['status'], decision['status'])} : "
        f"{decision['n_pos_recordings']} enregistrements positifs ({decision['n_pos_windows']} "
        f"fenêtres) sur {where}, {decision['n_neg_windows']} fenêtres négatives"
    )
    lines += [f"· {note}" for note in decision["notes"]]
    return lines


def _timed(con: sqlite3.Connection, data: pd.DataFrame, window_s: float) -> pd.DataFrame:
    """`data` avec la durée des fenêtres et celle des enregistrements, pour `decision_units`."""
    durations = data["recording_id"].map(recording_durations(con))
    return data.assign(dur_s=window_s, duration_s=durations)


def _unit_decision(
    con: sqlite3.Connection,
    cfg: dict,
    encoder_id: str,
    data: pd.DataFrame,
    y: np.ndarray,
    scores: np.ndarray,
    folds: np.ndarray,
    groups: np.ndarray,
    min_positives: int,
    target: str | None = None,
) -> tuple[dict[str, Any], pd.DataFrame] | None:
    """(seuil choisi par enregistrement ou par extrait, ses unités) si le détecteur règle
    `decision.unit` (`evaluation/seuil.py`), None sinon : le seuil par fenêtre, inchangé."""
    rule = unit_rule(cfg)
    if rule is None:
        return None
    timed = _timed(con, data, encoder_params(con, encoder_id)["window_s"])
    doubts = open_questions(con, resolve_target(target))
    units = decision_units(timed, y, scores, rule.unit, rule.extract_s, folds, groups, doubts)
    decision = choose_unit_threshold(
        units,
        rule,
        min_positives=min_positives,
        n_boot=cfg["benchmark"]["n_boot"],
        seed=cfg["head"]["seed"],
    )
    return decision, units


def unit_thresholds(
    con: sqlite3.Connection,
    cfg: dict,
    encoder_id: str,
    units: tuple[str, ...] = ("recording", "extract"),
    target: str | None = None,
    method: str = DEFAULT_HEAD,
) -> pd.DataFrame:
    """Compromis rappel / faux positifs par enregistrement et par extrait (`seuil.threshold_table`)
    sur les scores hors-fold du jeu annoté, jeux gelés exclus (`kit <détecteur> seuil`). N'écrit
    rien. Les scores sont ceux que `train` calculerait aujourd'hui, pas ceux d'une tête déjà
    enregistrée si on a annoté depuis. Une unité sans positif ou sans négatif écouté en entier est
    sautée et dite dans `attrs["notes"]` ; si aucune ne se calcule, `ValueError`."""
    target = resolve_target(target)
    window_s = encoder_params(con, encoder_id)["window_s"]
    data, X = embedded_training_set(
        con,
        store_for(cfg, encoder_id),
        window_s,
        exclude_recordings=frozen_recordings(cfg),
        gap_radius_s=gap_radius_of(cfg),
    )
    problem = _untrainable(con, cfg, encoder_id, data, target)
    if problem is not None:
        raise problem
    data, X = select_target(data, target, X)
    y, groups, head_cfg = target_y(data, target), data["point"].to_numpy(), cfg["head"]
    oof = oof_scores(
        X, y, groups, n_splits=head_cfg["n_splits"], method=method, C_grid=head_cfg["C_grid"],
        seed=head_cfg["seed"], gated=data["gated"].to_numpy(), assignment=folds_for(con, cfg),
    )  # fmt: skip
    extract_s = float((cfg.get("decision") or {}).get("extract_s") or EXTRACT_S)
    folds, data = fold_ids(len(y), oof.folds), _timed(con, data, window_s)
    doubts = open_questions(con, target)
    tables, notes = [], []
    for unit in units:
        judged = decision_units(data, y, oof.values, unit, extract_s, folds, groups, doubts)
        if judged["y"].nunique() < 2 and len(units) > 1:
            notes.append(
                f"pas de seuil par {UNITS[unit]} : {int(judged['y'].sum())} avec la cible et "
                f"{int((judged['y'] == 0).sum())} sans elle écoutés en entier, il faut des deux"
            )
            continue
        tables.append(
            threshold_table(
                judged, unit, extract_s, n_boot=cfg["benchmark"]["n_boot"], seed=head_cfg["seed"]
            )
        )
    if not tables:
        raise ValueError(" ; ".join(notes))
    out = pd.concat(tables, ignore_index=True)
    out.attrs["notes"] = notes
    return out


RECORDING_UNIT = "enregistrement"


def _name_units(con: sqlite3.Connection, decision: dict[str, Any]) -> None:
    """`decision["unit"] = RECORDING_UNIT` pour un détecteur à un seul point, jugé par
    enregistrement (`intra_point_note`) : `threshold_lines` dit alors « l'enregistrement jugé »
    et « sur un seul micro », pas des enregistrements comptés comme des micros (relecture du
    lot 9 de l'audit de portabilité, B22)."""
    if intra_point_note(con):
        decision["unit"] = RECORDING_UNIT
        held_out = "hors des micros d'entraînement", "hors des enregistrements d'entraînement"
        decision["notes"] = [note.replace(*held_out) for note in decision.get("notes") or []]


@dataclass
class TrainResult:
    """Tête d'une cible ; `others` : celles des autres cibles, entraînées sous la même version
    (détecteur à plusieurs cibles)."""

    encoder_id: str
    version: str
    model_id: str
    threshold: float
    threshold_id: str
    min_precision: float
    recall_at_threshold: float
    directory: Path
    metrics: dict[str, Any] = field(default_factory=dict)
    target: str = ""
    others: list[TrainResult] = field(default_factory=list)
    method: str = DEFAULT_HEAD
    decision: dict[str, Any] = field(default_factory=dict)  # `choose_threshold` (n° 229)
    # Cibles non entraînées (B15, B16 de l'audit de portabilité) : {cible : raison}.
    skipped: dict[str, str] = field(default_factory=dict)
    # À dire avec la tête : réglage choisi faute d'AP interne (B23) ; dits une fois pour la
    # version, sur la première tête : évaluation intra-point (B22), cible peut-être ajoutée
    # après des écoutes qui comptent comme ses négatifs (`dataset.unsearched_notes`, S37).
    notes: tuple[str, ...] = ()

    def summary(self) -> str:
        lines = [r._one() for r in [self, *self.others]]
        lines += [f"cible {t} : non entraînée, {reason}" for t, reason in self.skipped.items()]
        return "\n".join(lines)

    def _one(self) -> str:
        which = f" (cible {self.target})" if len(TARGET_CODES) > 1 else ""
        kind = "" if self.method == DEFAULT_HEAD else f" {self.method}"
        text = (
            f"tête{kind} {self.encoder_id} {self.version}{which} : "
            f"{self.metrics.get('n_pos', 0)} positifs, {self.metrics.get('n_neg', 0)} négatifs, "
            f"AP {self.metrics.get('ap', float('nan')):.3f} (enregistrements)"
        )
        lines = threshold_lines(self.decision) or [
            f"seuil {self.threshold:.3f} à précision ≥ {self.min_precision} "
            f"(rappel {self.recall_at_threshold:.3f})"
        ]
        lines += [f"attention : {note}" for note in self.notes]
        return "\n".join([text, *(f"  {line}" for line in lines)])


def train_and_register(
    con: sqlite3.Connection,
    encoder_id: str,
    cfg: dict,
    filters: dict | None = None,
    min_precision: float | None = None,
    methods: tuple[str, ...] | list[str] = (DEFAULT_HEAD,),
    target: str | None = None,
) -> TrainResult:
    """Entraîne une tête par cible du détecteur (son `cibles.yaml`, un contre les autres), ou
    pour `target` seule, et par méthode de `methods` (têtes déployables du registre,
    `registre.deployable_methods` ; défaut : la logistique seule, comme avant) sur tous les
    labels, calibre le seuil de chacune, enregistre le tout sous une même version. Renvoie la
    première tête (première méthode, première cible), les autres dans `others`.

    Chaque cible est vérifiée avant tout enregistrement (`_untrainable`) : deux classes, et
    des positifs et des négatifs à apprendre hors de chaque fold commun. Sans `target`, une
    cible qui ne passe pas est sautée et dite (`skipped`, B15 et B16 de l'audit de
    portabilité : une cible pas encore annotée ou trop rare ne bloque plus les autres) ; si
    aucune ne passe, ou si c'est la cible demandée, l'erreur est levée, rien n'est enregistré.

    Le seuil est calculé sur les scores **hors-fold** de la même méthode : un seuil calibré sur
    des scores en-fold serait optimiste, la tête ayant vu chacun de ses exemples (§6).
    Une méthode inconnue, non déployable (dann, têtes à jetons…) ou dont torch manque est
    refusée avant tout calcul, avec la liste des têtes possibles.
    """
    from kit.heads.registre import check_deployable

    if isinstance(methods, str):  # « random_forest » seul, pas découpé lettre par lettre
        methods = (methods,)
    methods = list(dict.fromkeys(methods or (DEFAULT_HEAD,)))
    for method in methods:
        check_deployable(method)
    params = encoder_params(con, encoder_id)
    for code in [resolve_target(target)] if target is not None else TARGET_CODES:
        decision_settings(cfg, encoder_id, min_precision, code)  # réglages faux : refusés avant
    if unit_rule(cfg) is not None and min_precision is not None:
        raise ValueError(
            "précision plancher demandée (--min-precision) alors que decision.unit est réglé : "
            "ce seuil se choisit par unité, sans précision plancher ; retirer l'un des deux"
        )

    data, X = embedded_training_set(
        con,
        store_for(cfg, encoder_id),
        params["window_s"],
        filters=filters,
        exclude_recordings=frozen_recordings(cfg),
        gap_radius_s=gap_radius_of(cfg),
    )
    targets = [resolve_target(target)] if target is not None else list(TARGET_CODES)
    problems = {t: _untrainable(con, cfg, encoder_id, data, t) for t in targets}
    trainable = [t for t in targets if problems[t] is None]
    if not trainable:
        raise next(p for p in problems.values() if p is not None)
    skipped = {t: str(p) for t, p in problems.items() if p is not None}
    version = next_version(con, "head", encoder_id)
    results = [
        _train_target(con, cfg, encoder_id, version, t, data, X, min_precision, method)
        for method in methods
        for t in trainable
    ]
    intra = intra_point_note(con)  # B22 : un seul point, folds par enregistrement
    notes = ([intra] if intra else []) + unsearched_notes(con, targets)  # S37 : cible ajoutée
    if notes:
        results[0] = dataclasses.replace(results[0], notes=(*results[0].notes, *notes))
    return dataclasses.replace(results[0], others=results[1:], skipped=skipped)


def _untrainable(
    con: sqlite3.Connection, cfg: dict, encoder_id: str, data: pd.DataFrame, target: str
) -> ValueError | None:
    """Pourquoi la tête de `target` ne peut pas être apprise sur `data` (`train_and_register`),
    ou None : une seule classe (`single_class_error`), ou un fold commun (`folds_for`) dont
    l'entraînement n'a aucun positif (ou aucun négatif) de la cible : tous ses positifs sont
    sur des points de ce fold, et la logistique s'arrêterait sur une erreur de scikit-learn
    après l'enregistrement des têtes des autres cibles (B15 de l'audit de portabilité)."""
    which = f" (cible {target})" if len(TARGET_CODES) > 1 else ""
    data = select_target(data, target)[0]  # S37, S41 : fenêtres qui jugent la cible
    y = target_y(data, target)
    if len(np.unique(y)) < 2:
        return single_class_error(encoder_id, y, which)
    assignment = folds_for(con, cfg)
    groups = data["point"].astype(str).to_numpy()
    fold_of = np.array([assignment.get(g, -1) for g in groups])
    usable = ~data["gated"].to_numpy(dtype=bool) if "gated" in data else np.ones(len(y), bool)
    for fold in sorted(set(fold_of.tolist()) - {-1}):
        train = usable & (fold_of != fold)
        if len(np.unique(y[train])) == 2:
            continue
        missing = "positif" if not y[train].any() else "négatif"
        points = sorted(set(groups[(y == 1) if missing == "positif" else (y == 0)]))
        return ValueError(
            f"{encoder_id}{which} : hors du fold {fold}, aucun {missing} à apprendre (les "
            f"{missing}s sont sur {len(points)} point(s), tous dans ce fold : "
            f"{', '.join(points[:5])}) ; annoter la cible sur d'autres points (micros)"
        )
    return None


def _train_target(
    con: sqlite3.Connection,
    cfg: dict,
    encoder_id: str,
    version: str,
    target: str,
    data: pd.DataFrame,
    X: np.ndarray,
    min_precision: float | None,
    method: str = DEFAULT_HEAD,
) -> TrainResult:
    """Tête `method` d'une cible (`train_and_register`) : scores hors-fold de cette méthode,
    seuil (`choose_threshold`, réglages `decision_settings`), tête finale, enregistrement. La
    logistique passe par `head.train_head`, inchangée (5 folds internes pour C :
    `head.n_splits` n'y est pas transmis) ; une autre méthode par
    `registre.fit_deployable`, réglage choisi sur `head.n_splits` folds internes groupés."""
    bench, head_cfg = cfg["benchmark"], cfg["head"]
    data, X = select_target(data, target, X)  # S37, S41 : fenêtres qui jugent la cible
    y = target_y(data, target)
    groups = data["point"].to_numpy()
    recordings = data["recording_id"].to_numpy()

    gated = data["gated"].to_numpy()
    oof = oof_scores(
        X,
        y,
        groups,
        n_splits=head_cfg["n_splits"],
        method=method,
        C_grid=head_cfg["C_grid"],
        seed=head_cfg["seed"],
        gated=gated,
        assignment=folds_for(con, cfg),
    )
    # n° 229 : plancher du détecteur, relevé s'il ne trie rien à la prévalence (celle du stock si
    # elle est connue pour cet encodeur, R73, sinon celle du jeu annoté) ; R74 : le même seuil
    # choisi fold par fold sur les autres folds, ce qu'il fera sur des micros qu'il n'a pas vus.
    settings = decision_settings(cfg, encoder_id, min_precision, target)
    min_precision = settings["min_precision"]
    rule = {k: settings[k] for k in ("min_precision", "min_likelihood_ratio")}
    decision = choose_threshold(
        y,
        oof.values,
        prevalence=settings["prevalence"],
        folds=fold_ids(len(y), oof.folds),
        units=groups,
        recordings=recordings,
        min_positives=settings["min_positives"],
        n_boot=bench["n_boot"],
        seed=head_cfg["seed"],
        **rule,
    )
    by_unit = _unit_decision(
        con, cfg, encoder_id, data, y, oof.values, fold_ids(len(y), oof.folds), groups,
        settings["min_positives"], target,
    )  # fmt: skip
    if by_unit is not None:  # seuil par enregistrement ou par extrait (decision.unit)
        decision = by_unit[0]
    _name_units(con, decision)
    recall, threshold = decision["recall"], decision["threshold"]
    # R73 : le seuil qu'aurait donné la part de positifs du jeu annoté, pour comparer.
    benchmark_threshold = (
        threshold
        if settings["prevalence"] is None and by_unit is None
        else choose_threshold(y, oof.values, **rule)["threshold"]
    )
    metrics = evaluate(
        oof.values,
        y,
        recordings,
        level="recording",
        precisions=tuple(bench["precisions"]),
        min_likelihood_ratio=likelihood_ratio_of(cfg),  # S2
        n_boot=bench["n_boot"],
        seed=head_cfg["seed"],
        listened=listened_of(data),
    )

    if method == DEFAULT_HEAD:
        head = train_head(X, y, groups, head_cfg["C_grid"], seed=head_cfg["seed"], gated=gated)
    else:
        from kit.heads.registre import fit_deployable

        keep = ~np.asarray(gated, dtype=bool)  # fenêtres arrêtées par une porte : écartées
        head = fit_deployable(
            method,
            X[keep],
            y[keep],
            groups[keep],
            C_grid=head_cfg["C_grid"],
            n_splits=head_cfg["n_splits"],
            seed=head_cfg["seed"],
        )
    tid = threshold_id(encoder_id, version, min_precision, target, method)
    model_id = head_id(encoder_id, version, target, method)
    if by_unit is not None:
        tid = f"{model_id}:{unit_rule(cfg).tag}"
    notes = undefined_tuning_notes(head.meta)  # B23 : aucune AP interne finie
    head.meta |= {
        "encoder_id": encoder_id,
        "version": version,
        "target": target,
        "threshold": threshold,
        "threshold_id": tid,
        "min_precision": min_precision,
        "floor": decision["floor"],  # plancher effectif (n° 229)
        "threshold_status": decision["status"],
        "recall_at_threshold": recall,
        "crossfit_recall": decision["crossfit_recall"],
        "crossfit_precision": decision["crossfit_precision"],
        # R73 : seuil à la part de positifs du jeu annoté, cette part, prévalence du stock
        # retenue (decision.prevalence, None si inconnue), précision attendue à la prévalence
        # lue (stock, sinon jeu annoté) et calibration de Platt.
        "threshold_benchmark": benchmark_threshold,
        "benchmark_prevalence": decision["annotated_prevalence"],
        "prevalence": settings["prevalence"],
        "expected_precision": decision["precision"],
        "decision": decision,
        "platt": list(platt(oof.values[np.isfinite(oof.values)], y[np.isfinite(oof.values)])),
        "trained_at": utc_now(),
        # Jeux gelés exclus à l'entraînement : seuls eux peuvent juger cette tête (§6).
        "frozen_excluded": sorted(frozen_versions(cfg)),
        # Garde du jeu de test à l'entraînement (None : le test a pu être appris).
        "test_points_excluded": guard_tag(cfg),
        # B23 : « AP interne indéfinie : C par défaut » gardée avec la tête (ligne `models`,
        # méta du dossier), pas seulement à l'écran (relecture du lot 9).
        "notes": list(notes),
    }
    directory = head_directory(cfg, encoder_id, version, target, method)
    head.save(directory)

    register_model(
        con,
        model_id,
        "head",
        encoder_id,
        version,
        {"path": str(directory), "metrics": metrics, **head.meta},
    )
    register_model(
        con,
        tid,
        "threshold",
        encoder_id,
        version,
        {
            "head_model_id": model_id,
            "target": target,
            "threshold": threshold,
            "min_precision": min_precision,
            "floor": decision["floor"],
            "status": decision["status"],
            "recall_at_threshold": recall,
            **({} if method == DEFAULT_HEAD else {"method": method}),
        },
    )
    stem = f"{encoder_id}{_method_part(method, '_')}_{version}{_target_part(target, '_')}"
    if head.meta.get("cv_ap"):  # têtes à réglage choisi par validation groupée
        write_regularization_path(cfg, head, f"chemin_{head.meta.get('param', 'C')}_{stem}")
    if by_unit is None:
        write_operating_curve(cfg, y, oof.values, head.meta, f"seuils_{stem}")
    else:
        write_unit_curve(by_unit[1], config_path(cfg, "reports") / f"seuils_unites_{stem}.csv")
    return TrainResult(
        encoder_id,
        version,
        model_id,
        threshold,
        tid,
        min_precision,
        recall,
        directory,
        metrics
        | {
            "crossfit_recall": decision["crossfit_recall"],
            "crossfit_precision": decision["crossfit_precision"],
        },
        target,
        method=method,
        decision=decision,
        notes=notes,
    )


def undefined_tuning_notes(meta: dict) -> tuple[str, ...]:
    """(« AP interne indéfinie : C par défaut … »,) quand le réglage d'une tête (C, alpha…) a
    été choisi sans aucune AP interne finie (chaque fold interne n'a qu'une classe : chaque
    point n'a que des positifs ou que du fond), sinon () : le réglage retenu est alors le
    premier de la grille, pas un choix (B23 de l'audit de portabilité)."""
    path = meta.get("cv_ap") or {}
    if not path or any(np.isfinite(float(v)) for v in path.values()):
        return ()
    param = meta.get("param", "C")
    return (
        f"AP interne indéfinie : {param} par défaut ({meta.get(param)}), aucun fold interne "
        "n'a les deux classes (chaque point n'a que des positifs ou que du fond) ; annoter "
        "du fond sur les points à positifs",
    )


def write_operating_curve(
    cfg: dict, y: np.ndarray, scores: np.ndarray, meta: dict, stem: str
) -> Path:
    """R73 : pour chaque seuil, rappel, précision dans le benchmark, rapport de vraisemblance
    TPR/FPR (n° 229) et précision attendue dans le stock (si `decision.prevalence` est
    renseignée), part des fenêtres signalées ; CSV, et PNG si matplotlib est là, avec le plancher
    effectif. De quoi choisir un seuil en connaissance de cause plutôt qu'un point."""
    reports = config_path(cfg, "reports")
    reports.mkdir(parents=True, exist_ok=True)
    curve = operating_curve(y, scores)
    frame = pd.DataFrame(
        {
            "threshold": curve["threshold"],
            "recall": curve["tpr"],
            "precision_benchmark": curve["precision"],
            "false_alarm_rate": curve["fpr"],
            "likelihood_ratio": np.divide(
                curve["tpr"],
                curve["fpr"],
                out=np.full(len(curve["tpr"]), np.inf),
                where=curve["fpr"] > 0,
            ),
        }
    )
    prevalence = meta.get("prevalence")
    if prevalence:
        frame["precision_stock"] = precision_at_prevalence(curve["tpr"], curve["fpr"], prevalence)
        frame["flagged_share_stock"] = prevalence * curve["tpr"] + (1 - prevalence) * curve["fpr"]
    csv = reports / f"{stem}.csv"
    frame.to_csv(csv, index=False)
    try:
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:  # pragma: no cover - groupe app ou notebook absent
        return csv
    fig, ax = plt.subplots(figsize=(6, 4))
    ax.plot(frame["recall"], frame["precision_benchmark"], label="benchmark")
    if prevalence:
        label = f"stock (prévalence {prevalence:g})"
        ax.plot(frame["recall"], frame["precision_stock"], label=label)
    floor = meta.get("floor", meta.get("min_precision", 0.1))
    ax.axhline(floor, color="grey", linestyle=":", label="plancher")
    ax.set_xlabel("rappel")
    ax.set_ylabel("précision")
    ax.set_ylim(0, 1.02)
    ax.legend(frameon=False)
    fig.tight_layout()
    fig.savefig(reports / f"{stem}.png", dpi=120)
    plt.close(fig)
    return csv


# Sources tirées au hasard par le kit (strate aléatoire de la file, audit) : celles de la
# prévalence par défaut. `kit … prevalence --sources` en ajoute (F19 de l'audit de portabilité :
# campagne tirée au hasard et annotée ailleurs, `external`), avec un avertissement.
RANDOM_SOURCES = ("random", "audit")


def estimate_prevalence(
    con: sqlite3.Connection,
    sources=RANDOM_SOURCES,
    window_s: float = 3.0,
    hop_s: float = 1.5,
    target: str | None = None,
    exclude_recordings=(),
) -> dict[str, Any]:
    """R73 : part des fenêtres positives parmi celles écoutées **sans que le détecteur les ait
    choisies** (strate aléatoire de la file, audit d'enregistrements entiers), avec
    l'intervalle de Wilson. Jamais sur les autres sources : elles sont choisies parce qu'elles
    ont l'air positives. Fenêtres annotées une à une, et fenêtres de la grille (`window_s`,
    `hop_s` : celle de w3 par défaut) couvertes par un extrait annoté par intervalles (n° 182) :
    un enregistrement d'audit écouté en entier compte toutes ses fenêtres.
    Plusieurs cibles (S40 de l'audit de portabilité) : les clés du haut comptent la réunion des
    cibles ; `targets` donne la même chose par cible ({code : n_windows, n_positive,
    prevalence, lo, hi}), sur les fenêtres qui la jugent (`dataset.select_target`) ; `target` :
    cette cible seulement. C'est elle qui va dans `decision.prevalence` ({code : …}).
    `exclude_recordings` : enregistrements non comptés (les points d'écoute de test du plan,
    car cette valeur sert à choisir le seuil)."""
    from kit.annotation.workbench import annotation_status  # workbench importe ce module
    from kit.embedding.grid import window_grid

    labels = current_labels(con)
    frames = [labels.loc[labels["source"].isin(sources), ["recording_id", "offset_s", "dur_s"]]]
    marks = ",".join("?" * len(sources))
    spans = con.execute(
        "SELECT s.recording_id, s.start_s, s.end_s, r.duration_s FROM spans s "
        f"JOIN recordings r USING (recording_id) WHERE s.source IN ({marks})",
        tuple(sources),
    ).fetchall()
    for rid, start, end, duration in spans:
        # Clip plus court que la fenêtre, écouté jusqu'au bout (au centième, comme les extraits) :
        # sa seule fenêtre compte, comme à l'apprentissage (`dataset.interval_labels`, S83).
        short = duration is not None and duration < window_s and end >= duration - 0.011
        offsets = [
            offset
            for offset, _ in window_grid(duration or end, window_s, hop_s)
            if offset >= start - 1e-6 and (offset + window_s <= end + 1e-6 or short)
        ]
        frames.append(pd.DataFrame({"recording_id": rid, "offset_s": offsets, "dur_s": window_s}))
    heard = pd.concat(frames, ignore_index=True)
    heard = heard[~heard["recording_id"].isin(list(exclude_recordings))]
    status = annotation_status(con, heard).drop_duplicates("window_id")
    status = status[status["heard"] & ~status["label"].isin(EXCLUDED_LABELS)]

    def share(k: int, n: int) -> dict[str, Any]:
        lo, hi = wilson_interval(k, n)
        return {
            "n_windows": n,
            "n_positive": k,
            "prevalence": k / n if n else float("nan"),
            "lo": lo,
            "hi": hi,
        }

    out = share(int(status["positive"].sum()), int(len(status))) | {"sources": list(sources)}
    if len(TARGET_CODES) > 1:
        frame = status.assign(y=status["positive"].astype(int))
        out["targets"] = {}
        for code in [resolve_target(target)] if target is not None else TARGET_CODES:
            mine = select_target(frame, code)[0]
            out["targets"][code] = share(int(mine["y"].sum()), int(len(mine)))
    return out


def write_regularization_path(cfg: dict, head: Any, stem: str) -> Path:
    """R76 : chemin de régularisation de la tête (AP moyenne ± erreur type selon C, C retenu)
    en CSV, et en PNG si matplotlib est là : un optimum plat dit que le choix de C importe peu.
    Têtes classiques : le réglage nommé par `meta["param"]` (alpha, max_depth…) au lieu de C.
    Aucune AP interne finie : le CSV seul (B23 de l'audit de portabilité : l'axe log levait
    après l'enregistrement de la tête, et chaque relance ajoutait une version)."""
    reports = config_path(cfg, "reports")
    reports.mkdir(parents=True, exist_ok=True)
    param = head.meta.get("param", "C")
    path = pd.DataFrame(
        {
            param: [float(c) for c in head.meta["cv_ap"]],
            "ap": list(head.meta["cv_ap"].values()),
            "se": [head.meta.get("cv_se", {}).get(c, float("nan")) for c in head.meta["cv_ap"]],
        }
    ).sort_values(param)
    path["chosen"] = np.isclose(path[param], float(head.meta[param]))
    csv = reports / f"{stem}.csv"
    path.to_csv(csv, index=False)
    if not np.isfinite(path["ap"].to_numpy(dtype=float)).any():  # B23 : rien à tracer
        return csv
    try:
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:  # pragma: no cover - groupe app ou notebook absent
        return csv
    fig, ax = plt.subplots(figsize=(6, 3.5))
    ax.errorbar(path[param], path["ap"], yerr=path["se"], marker="o", capsize=3)
    chosen = path[path["chosen"]]
    ax.scatter(
        chosen[param],
        chosen["ap"],
        s=120,
        facecolors="none",
        edgecolors="black",
        label=f"{param} retenu ({cfg['head'].get('selection_rule', 'one_se')})",
    )
    ax.set_xscale("log")
    ax.set_xlabel("C (plus petit = plus régularisé)" if param == "C" else param)
    ax.set_ylabel("AP moyenne des folds internes")
    ax.legend(frameon=False)
    fig.tight_layout()
    fig.savefig(reports / f"{stem}.png", dpi=120)
    plt.close(fig)
    return csv


def load_head(
    con: sqlite3.Connection,
    encoder_id: str,
    version: str,
    target: str | None = None,
    method: str = DEFAULT_HEAD,
    *,
    cfg: dict | None = None,
) -> tuple[Any, dict]:
    """Tête sauvegardée + sa ligne de registre. `version` : v1, v2…, « latest » (la plus
    récente), « adopted » (celle qu'a retenue `kit … retrain`), « default » (l'adoptée s'il
    y en a une, sinon la plus récente). `target` : la cible dont on veut la tête
    (`labels.resolve_target` : facultative s'il n'y en a qu'une). `method` : la tête du
    registre (`registre.deployable_methods`), la logistique par défaut ; « latest » est alors la
    plus récente de cette méthode, et « default » l'adoptée si cette version a une tête de
    cette méthode, sinon la plus récente (l'adoption, `kit … retrain`, juge la logistique).
    Adoptée et plus récente s'entendent pour la cible (F27 de l'audit de portabilité) : une
    cible ajoutée depuis la dernière adoption, ou sautée par un entraînement, a sa propre
    version. Une version sans tête pour la cible : ValueError qui dit quoi faire (B13).
    Une autre méthode que la logistique a sa propre adoption (`retrain --methods`, F21) ; sans
    elle, la règle d'avant, et `never_judged` vrai dans les paramètres rendus. Une tête apprise
    pour une autre cible que `target` (cible remplacée dans `cibles.yaml`) : ValueError (S10).
    La tête rendue a une méthode `decision(X)` (`registre.load_saved_head`). Son dossier est
    cherché sous `paths.models` de `cfg` (à passer : sans lui, le chemin rangé seul) avant le chemin
    absolu rangé en base (`head_path`, B30 de l'audit de portabilité)."""
    from kit.heads.registre import load_saved_head

    target = resolve_target(target)
    which = f" (cible {target})" if len(TARGET_CODES) > 1 else ""
    unjudged = False  # F21 : tête d'une autre méthode jamais adoptée pour elle-même
    if version in ("adopted", "default") and method != DEFAULT_HEAD:
        own = adopted_version(con, encoder_id, target, method)
        if own is not None:
            version = own
        else:
            unjudged = version == "default"
    if version in ("adopted", "default"):
        adopted = adopted_version(con, encoder_id, target)
        if adopted is None and version == "adopted":
            raise ValueError(
                f"aucune tête adoptée pour {encoder_id}{which} (lancer `kit <détecteur> retrain`)"
            )

        if (
            method != DEFAULT_HEAD
            and version == "default"
            and adopted is not None
            and not _has_head(con, head_id(encoder_id, adopted, target, method))
        ):
            adopted = None
        version = adopted or "latest"
    if version == "latest":
        version = _latest_head_version(con, encoder_id, method, target)
    model_id = head_id(encoder_id, version, target, method)
    if not _has_head(con, model_id):
        raise ValueError(
            f"pas de tête {version}{which} pour {encoder_id} ({model_id} : version inconnue, "
            "ou cible ajoutée ou sautée à l'entraînement depuis) ; annoter la cible puis "
            f"`kit <détecteur> train` ou `retrain`{_renamed_hint(con, encoder_id, target, method)}"
        )
    params = model_params(con, model_id, kind="head")
    stored = params.get("target")
    if stored is not None and stored != target:  # S10 : cible remplacée depuis l'entraînement
        raise ValueError(
            f"la tête {model_id} a été apprise pour la cible {stored}, pas pour {target} "
            "(cible remplacée dans cibles.yaml depuis l'entraînement) : relancer "
            "`kit <détecteur> train`"
        )
    head = load_saved_head(head_path(params, cfg))
    if method == DEFAULT_HEAD:
        return head, {"target": target, **params}
    return head, {"target": target, "method": method, **params, "never_judged": unjudged}


def head_path(params: dict, cfg: dict | None = None) -> Path:
    """Dossier d'une tête enregistrée. La base range un chemin absolu (`params["path"]`), faux
    dès que le détecteur est copié, renommé ou change de lettre de disque (B30 de l'audit de
    portabilité) : le dossier est cherché d'abord sous `paths.models` du détecteur
    (`config_path(cfg, "models") / "head" / <nom>`), puis au chemin rangé s'il existe encore
    (repli). `cfg` absent : le chemin rangé seul, comme avant. Aucun des deux :
    FileNotFoundError qui nomme les chemins essayés. Le nom du dossier est lu quel que soit le
    système qui a rangé le chemin (`PureWindowsPath` coupe aux antislashs comme aux « / ») : une
    tête entraînée sous Windows se retrouve sur un Mac ou sous Linux."""
    stored = Path(str(params["path"]))
    name = PureWindowsPath(str(params["path"])).name
    tried: list[Path] = []
    if cfg is not None and (cfg.get("paths") or {}).get("models"):
        own = config_path(cfg, "models") / "head" / name
        if own.is_dir():
            return own
        tried.append(own)
    if stored.exists():
        return stored
    tried.append(stored)
    raise FileNotFoundError(
        f"tête {name} introuvable ({' ; '.join(str(p) for p in tried)}) : dossier des "
        "têtes (paths.models) déplacé ou effacé ? le remettre, ou relancer "
        "`kit <détecteur> train`"
    )


def _renamed_heads(
    con: sqlite3.Connection, encoder_id: str, target: str, method: str = DEFAULT_HEAD
) -> list[tuple[str, dict]]:
    """[(version, paramètres)] des têtes de `target` rangées sous un identifiant qui n'est plus
    le sien, de la plus récente à la plus ancienne : le détecteur est passé d'une cible à
    plusieurs (identifiants sans cible, `_target_part`) ou l'inverse (reste de B13 et B16 de
    l'audit de portabilité). Elles ne scorent plus ; `retrain` compare la nouvelle à celle qui
    était adoptée (`_renamed_adopted`). Une tête qui ne dit pas sa cible n'en est pas."""
    prefix = f"{encoder_id}:head{_method_part(method, '-')}:"
    found = []
    for model_id, version, text in con.execute(
        "SELECT model_id, version, params_json FROM models WHERE kind = 'head' AND name = ? "
        "ORDER BY created_at DESC, model_id DESC",
        (encoder_id,),
    ):
        if not model_id.startswith(prefix) or model_id == head_id(
            encoder_id, version, target, method
        ):
            continue
        params = json.loads(text or "{}")
        if params.get("target") == target:
            found.append((version, params))
    return found


def _earlier_head(
    con: sqlite3.Connection,
    encoder_id: str,
    target: str,
    new_version: str,
    method: str = DEFAULT_HEAD,
) -> str | None:
    """Version la plus récente, autre que `new_version`, d'une tête de `target` sous son
    identifiant d'aujourd'hui, ou None : `retrain` ne dit pas « nouvelle cible » d'une cible dont
    la tête n'a jamais été adoptée (B13, B16)."""
    for model_id, version in con.execute(
        "SELECT model_id, version FROM models WHERE kind = 'head' AND name = ? "
        "ORDER BY created_at DESC, model_id DESC",
        (encoder_id,),
    ):
        if version != new_version and model_id == head_id(encoder_id, version, target, method):
            return version
    return None


def _renamed_hint(
    con: sqlite3.Connection, encoder_id: str, target: str, method: str = DEFAULT_HEAD
) -> str:
    """« ; sa tête v1 date d'avant… » pour les messages « pas de tête », vide sans une telle
    tête (`_renamed_heads`)."""
    found = _renamed_heads(con, encoder_id, target, method)
    if not found:
        return ""
    return (
        f" ; sa tête {found[0][0]} date d'avant le changement du nombre de cibles du détecteur "
        "(identifiant avec ou sans la cible) et ne peut plus scorer : relancer `train`, puis "
        "`score`"
    )


def _renamed_adopted(
    con: sqlite3.Connection, encoder_id: str, target: str, method: str = DEFAULT_HEAD
) -> tuple[str, dict] | None:
    """(version, paramètres) de la tête de `target` adoptée en dernier avant que le détecteur
    change de nombre de cibles (`_renamed_heads`), ou None."""
    heads = dict(_renamed_heads(con, encoder_id, target, method))
    return next(
        (
            (version, heads[version])
            for version, params in _adoptions(con, encoder_id, method)
            if version in heads and params.get("target") in (None, target)
        ),
        None,
    )


def _unserved(
    con: sqlite3.Connection, encoder_id: str, target: str, method: str, version: str
) -> str:
    """Suite du verdict de `retrain` quand la nouvelle tête n'est pas adoptée et que l'adoptée,
    `version`, date d'avant un changement du nombre de cibles : elle ne reste pas en service,
    `score` prend la plus récente de la cible, s'il y en a une."""
    text = f" ; {version}, d'avant le changement du nombre de cibles, ne peut plus scorer : "
    try:
        latest = _latest_head_version(con, encoder_id, method, target)
    except ValueError:
        return text + "`score` n'a plus de tête pour cette cible"
    return text + f"`score` prend la plus récente ({latest}) faute d'adoption"


def _has_head(con: sqlite3.Connection, model_id: str) -> bool:
    return _has_model(con, model_id, "head")


def _has_model(con: sqlite3.Connection, model_id: str, kind: str) -> bool:
    row = con.execute(
        "SELECT 1 FROM models WHERE model_id = ? AND kind = ?", (model_id, kind)
    ).fetchone()
    return row is not None


def _latest_head_version(
    con: sqlite3.Connection, encoder_id: str, method: str, target: str | None = None
) -> str:
    """Version de la tête `method` la plus récente de cet encodeur, et de la cible `target` si
    elle est donnée (une version peut ne pas avoir toutes les cibles : cible ajoutée depuis, ou
    sautée à l'entraînement, B16). Les identifiants `<enc>:head:` (logistique) et
    `<enc>:head-<méthode>:` partagent les versions (une version = un entraînement) : on ne
    garde que ceux de la méthode demandée."""
    prefix = f"{encoder_id}:head{_method_part(method, '-')}:"
    for row in con.execute(
        "SELECT model_id, version FROM models WHERE kind = 'head' AND name = ? "
        "ORDER BY created_at DESC, model_id DESC",
        (encoder_id,),
    ):
        model_id = str(row["model_id"])
        if target is None and model_id.startswith(prefix):
            return row["version"]
        if target is not None and model_id == head_id(encoder_id, row["version"], target, method):
            return row["version"]
    which = "" if method == DEFAULT_HEAD else f" {method}"
    hint = "" if method == DEFAULT_HEAD else f" --methods {method}"
    for_target = f" (cible {target})" if target is not None and len(TARGET_CODES) > 1 else ""
    renamed = "" if target is None else _renamed_hint(con, encoder_id, target, method)
    raise ValueError(
        f"aucune tête{which} entraînée pour {encoder_id}{for_target} (lancer `kit <détecteur> "
        f"train{hint}`){renamed}"
    )


# --- Score et décisions -----------------------------------------------------------------------


@dataclass
class ScoreResult:
    """Décisions d'une cible ; `others` : celles des autres cibles (même version de tête)."""

    encoder_id: str
    version: str
    threshold: float
    windows: int
    decisions: pd.DataFrame
    threshold_id: str = ""
    target: str = ""
    others: list[ScoreResult] = field(default_factory=list)
    # Cibles non scorées (B13, F25 de l'audit de portabilité) : {cible : raison}.
    skipped: dict[str, str] = field(default_factory=dict)
    # Audit de portabilité : enregistrements décidés qui sont annotés, donc appris par la tête
    # hors jeu gelé (S108), et avertissements du score (S9 : fusion sans débuts de notes).
    n_learned: int = 0
    notes: list[str] = field(default_factory=list)

    def summary(self) -> str:
        lines = [r._one() for r in [self, *self.others]]
        lines += [f"cible {t} : non scorée, {reason}" for t, reason in self.skipped.items()]
        return "\n".join(lines)

    def _one(self) -> str:
        counts = self.decisions["status"].value_counts().to_dict()
        detail = ", ".join(f"{k} {v}" for k, v in sorted(counts.items()))
        which = f"cible {self.target} : " if len(TARGET_CODES) > 1 else ""
        lines = [
            f"{which}{self.windows} fenêtres scorées, {len(self.decisions)} enregistrements : "
            f"{detail}"
        ]
        if self.n_learned:
            lines.append(
                f"  dont {self.n_learned} sur {len(self.decisions)} annotés, appris par la tête : "
                "leurs décisions redisent l'annotation (colonne n_annotated des points, "
                "`activity --sans-annotes`)"
            )
        return "\n".join([*lines, *(f"  attention : {n}" for n in self.notes)])


def score_and_decide(
    con: sqlite3.Connection,
    encoder_id: str,
    cfg: dict,
    version: str = "default",
    filters: dict | None = None,
    fusion: bool = False,
    target: str | None = None,
    method: str = DEFAULT_HEAD,
) -> ScoreResult:
    """Score toutes les fenêtres du stock, puis décide par enregistrement (§1), pour chaque
    cible du détecteur (un score et des décisions par cible), ou pour `target` seule. Renvoie
    les décisions de la première, les autres dans `others`. `method` : la tête du registre qui
    score (`kit … train --methods`), la logistique par défaut ; ses scores sont rangés sous
    `<enc>:head-<méthode>:<v>[:<cible>]` et ses décisions sous son propre seuil.

    Avec `fusion`, le score de décision est celui de la fusion enregistrée pour cette tête
    (`kit … fusion`) : tête + rythme + persistance, à son propre seuil.
    Les décisions du même triplet (encodeur, tête, seuil) sont remplacées pour les
    enregistrements scorés ici, et pour eux seuls (un `filters` sur un site laisse les autres
    sites en place) : elles sont reproductibles, contrairement aux labels qui ne s'écrasent
    jamais (§13.7).

    Sans `target`, une cible sans tête (cible ajoutée depuis le dernier entraînement, ou
    sautée par lui) ou, avec `fusion`, sans fusion enregistrée est sautée et dite (`skipped`) :
    les autres sont scorées (B13, F25 de l'audit de portabilité). Tout est vérifié avant le
    premier score écrit ; si aucune cible ne reste, ou si c'est la cible demandée, l'erreur
    est levée. Avec `fusion`, un stock à pistes périmées est refusé (`_refuse_stale_tracks`) :
    tout le stock est contrôlé, même quand `filters` n'en score qu'une partie.
    """
    if fusion and method != DEFAULT_HEAD:
        raise ValueError(
            f"--fusion : la fusion est enregistrée pour la logistique seulement, pas pour {method}"
        )
    targets = [resolve_target(target)] if target is not None else list(TARGET_CODES)
    heads: dict[str, tuple[Any, dict]] = {}
    problems: dict[str, ValueError] = {}
    for t in targets:
        try:
            heads[t] = load_head(con, encoder_id, version, t, method, cfg=cfg)
        except ValueError as error:
            problems[t] = error
            continue
        fid = fusion_id(encoder_id, heads[t][1]["version"], t)
        if fusion and not _has_model(con, fid, "fusion"):
            problems[t] = ValueError(
                f"aucune fusion {fid} (lancer `kit <détecteur> fusion --encoder {encoder_id}"
                + (f" --cible {t}`)" if len(TARGET_CODES) > 1 else "`)")
            )
            del heads[t]
    if not heads:
        raise next(iter(problems.values()))
    skipped = {t: str(error) for t, error in problems.items()}
    if fusion:
        sources: list[str] = []
        for t, (_, params) in heads.items():
            fid = fusion_id(encoder_id, params["version"], t)
            sources += model_params(con, fid, kind="fusion").get("sources") or []
        _refuse_stale_tracks(con, cfg, encoder_id, sources)
    store = store_for(cfg, encoder_id)
    frames: dict[str, list] = {t: [] for t in targets}
    total = 0
    for path in store.fragments(filters):
        meta, emb = store.read(path)
        for t, (head, params) in heads.items():
            scores = apply_gate(head.decision(emb), ~gated_mask(meta))
            model_id = head_id(encoder_id, params["version"], t, method)
            con.executemany(
                "INSERT INTO scores (window_id, model_id, score) VALUES (?, ?, ?) "
                "ON CONFLICT(window_id, model_id) DO UPDATE SET score = excluded.score",
                [(w, model_id, float(s)) for w, s in zip(meta["window_id"], scores, strict=True)],
            )
            frames[t].append(meta.assign(score=scores))
        total += len(meta)
    con.commit()
    if not total:
        raise ValueError(f"aucun embedding pour {encoder_id} (filtres : {filters})")
    results = [
        _decide(con, cfg, encoder_id, t, heads[t][1], pd.concat(frames[t], ignore_index=True),
                fusion, total)
        for t in heads
    ]  # fmt: skip
    return dataclasses.replace(results[0], others=results[1:], skipped=skipped)


def _decide(
    con: sqlite3.Connection,
    cfg: dict,
    encoder_id: str,
    target: str,
    params: dict,
    scored: pd.DataFrame,
    fusion: bool,
    total: int,
) -> ScoreResult:
    """Décisions d'une cible (`score_and_decide`) à partir des scores de sa tête, ou de sa
    fusion."""
    version = params["version"]
    threshold, tid = params["threshold"], params["threshold_id"]
    agg = aggregate_rule(cfg["aggregate"], params.get("decision"))
    notes: list[str] = []
    if params.get("never_judged"):  # F21
        notes.append(
            f"tête {params['method']} {version} jamais adoptée pour elle-même (jamais jugée sur "
            f"un jeu gelé) : `kit <détecteur> retrain --methods {params['method']}`"
        )
    if fusion:
        fid = fusion_id(encoder_id, version, target)
        fusion_params = model_params(con, fid, kind="fusion")
        window_s = encoder_params(con, encoder_id)["window_s"]
        scored["score"] = fused_scores(
            con, cfg, fusion_params, scored, window_s, notes, encoder_id
        )
        threshold, tid = fusion_params["threshold"], fusion_params["threshold_id"]
        agg = aggregate_rule(cfg["aggregate"], fusion_params.get("decision"))
        con.executemany(
            "INSERT INTO scores (window_id, model_id, score) VALUES (?, ?, ?) "
            "ON CONFLICT(window_id, model_id) DO UPDATE SET score = excluded.score",
            [(w, fid, float(s)) for w, s in zip(scored["window_id"], scored["score"], strict=True)],
        )
    rows = []
    for recording_id, group in scored.groupby("recording_id"):
        group = group.sort_values("offset_s")
        fraction, status = aggregate_recording(
            group["score"].to_numpy(),
            threshold,
            group["offset_s"].to_numpy(),
            **agg,
        )
        rows.append({"recording_id": recording_id, "fraction": fraction, "status": status})
    decisions = pd.DataFrame(rows)

    # Seuls les enregistrements décidés ici sont remplacés : `score --site B` ne doit pas
    # effacer les décisions du site A (même triplet encodeur, tête, seuil).
    con.execute("CREATE TEMP TABLE IF NOT EXISTS decided (recording_id TEXT PRIMARY KEY)")
    con.execute("DELETE FROM decided")
    con.executemany(
        "INSERT OR IGNORE INTO decided (recording_id) VALUES (?)",
        [(r,) for r in decisions["recording_id"]],
    )
    con.execute(
        "DELETE FROM decisions WHERE encoder_id = ? AND head_version = ? AND threshold_id = ? "
        "AND recording_id IN (SELECT recording_id FROM decided)",
        (encoder_id, version, tid),
    )
    con.executemany(
        "INSERT INTO decisions (recording_id, encoder_id, head_version, threshold_id, "
        "fraction, status, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
        [
            (r.recording_id, encoder_id, version, tid, r.fraction, r.status, utc_now())
            for r in decisions.itertuples()
        ],
    )
    con.commit()
    learned = learned_recordings(con, cfg, [tid])  # S108
    return ScoreResult(
        encoder_id, version, threshold, total, decisions, tid, target,
        n_learned=int(decisions["recording_id"].isin(learned).sum()), notes=notes,
    )  # fmt: skip


def _models_of(con: sqlite3.Connection, threshold_id: str) -> list[dict]:
    """Paramètres du modèle d'une décision (`threshold_id`, unique par modèle, méthode et version
    compris), suivis de ceux de sa tête pour une fusion ; [{}] s'il n'est plus en base."""
    row = con.execute(
        "SELECT params_json FROM models WHERE json_extract(params_json, '$.threshold_id') = ?",
        (threshold_id,),
    ).fetchone()
    params = json.loads(row["params_json"]) if row else {}
    if not params.get("head_model_id"):
        return [params]
    return [params, model_params(con, params["head_model_id"], kind="head")]


def _trained_under_guard(con: sqlite3.Connection, cfg: dict, threshold_ids) -> bool:
    """Vrai si les têtes et fusions de ces décisions (`_models_of`) ont toutes été entraînées sans
    les points d'écoute de test d'aujourd'hui (`test_points_excluded`). Dans le doute, faux : la
    tête a pu apprendre le test. Une fusion est apprise sur les scores de sa tête : les deux
    doivent l'être."""
    tag = guard_tag(cfg)
    if tag is None:  # pas de garde : la question ne se pose pas
        return False
    return all(
        params.get("test_points_excluded") == tag
        for tid in threshold_ids
        for params in _models_of(con, tid)
    )


def learned_recordings(con: sqlite3.Connection, cfg: dict, threshold_ids) -> set[str]:
    """Enregistrements annotés (`dataset.benchmark_recordings`) que ces têtes ont pu apprendre.
    Leurs décisions, leurs points et leur activité redisent l'annotation (S108 de l'audit de
    portabilité) : le score les compte, les points les comptent (`n_annotated`), `activity
    --sans-annotes` les écarte. `threshold_ids` : ceux des décisions lues. Un jeu gelé n'est « non
    appris » que si leurs têtes l'ont écarté (`frozen_excluded`) : un gel fait après l'entraînement
    ne change pas ce qu'elles ont appris. De même, les points d'écoute de test ne le sont que si
    elles ont été entraînées sous la garde du jeu de test (`_trained_under_guard`)."""
    from kit.inputs.dataset import benchmark_recordings

    learned = set(benchmark_recordings(con)["recording_id"])
    excluded = [
        params.get("frozen_excluded") or []
        for tid in threshold_ids
        for params in _models_of(con, tid)
    ]
    for version, frozen in frozen_versions(cfg).items():
        if all(version in names for names in excluded):
            learned -= set(frozen["recording_id"])
    if _trained_under_guard(con, cfg, threshold_ids):
        learned -= reserved_recordings(cfg)
    return learned


def ranked_points(
    con: sqlite3.Connection,
    encoder_id: str,
    version: str = "latest",
    threshold_id: str | None = None,
    cfg: dict | None = None,
    target: str | None = None,
) -> pd.DataFrame:
    """Classement des points à partir des décisions enregistrées (§1).

    `threshold_id` sépare les décisions de la tête seule de celles de la fusion. `cfg` : jours
    locaux au décalage du site de chaque jeu (`core.heures.utc_offsets`) ; sans lui, jours UTC.

    Audit de portabilité : un enregistrement où l'écoute a entendu la cible (`target`,
    facultative s'il n'y en a qu'une ; `dataset.heard_recordings`) passe « verified_positive »,
    et son point « présence confirmée » (S107 ; un enregistrement écouté sans elle garde sa
    décision : une écoute partielle ne prouve pas l'absence). Avec `points.verified_negative`
    (coupé par défaut), un enregistrement écouté en entier sans elle
    (`dataset.silent_recordings`) passe « verified_negative » : un faux positif vérifié ne laisse
    plus son point « à vérifier ». Avec `cfg`, `n_annotated` compte
    les enregistrements annotés hors jeu gelé, appris par la tête (`learned_recordings`, S108).
    """
    from kit.inputs.dataset import heard_recordings, silent_recordings

    if version == "latest":
        row = con.execute(
            "SELECT head_version FROM decisions WHERE encoder_id = ? "
            "ORDER BY created_at DESC LIMIT 1",
            (encoder_id,),
        ).fetchone()
        if row is None:
            raise ValueError(f"aucune décision pour {encoder_id} (lancer `kit <détecteur> score`)")
        version = row["head_version"]
    decisions = pd.read_sql_query(
        "SELECT d.recording_id, d.fraction, d.status, d.threshold_id, r.dataset, r.site, "
        "r.mic_id, r.start_utc "
        "FROM decisions d JOIN recordings r USING (recording_id) "
        "WHERE d.encoder_id = ? AND d.head_version = ? AND (? IS NULL OR d.threshold_id = ?)",
        con,
        params=(encoder_id, version, threshold_id, threshold_id),
    )
    if decisions.empty:
        raise ValueError(f"aucune décision pour {encoder_id} {version}")
    silent = bool(((cfg or {}).get("points") or {}).get("verified_negative", False))
    if target is not None or len(TARGET_CODES) == 1:  # S107 (plusieurs cibles : `target` dite)
        if silent:
            quiet = decisions["recording_id"].isin(silent_recordings(con, resolve_target(target)))
            decisions.loc[quiet, "status"] = "verified_negative"
        heard = decisions["recording_id"].isin(heard_recordings(con, resolve_target(target)))
        decisions.loc[heard, "status"] = "verified_positive"
    if cfg is not None:  # S108
        learned = learned_recordings(con, cfg, decisions["threshold_id"].unique())
        decisions["annotated"] = decisions["recording_id"].isin(learned)
    offsets = utc_offsets(cfg, decisions["dataset"]) if cfg else 0.0
    return rank_points(decisions, offsets, count_verified_negative=silent)


# --- File de vérification ---------------------------------------------------------------------


def make_queue(
    con: sqlite3.Connection,
    encoder_id: str,
    cfg: dict,
    n: int | None = None,
    version: str = "default",
    mix: tuple[float, float, float] | None = None,
    target: str | None = None,
    quota_point: int | None = None,
) -> pd.DataFrame:
    """File d'apprentissage actif : 60 % incertains, 20 % meilleurs, 20 % aléatoire (§5), sur
    les scores d'une cible (`target`, facultative s'il n'y en a qu'une).

    Unité : l'enregistrement. Son score est le maximum de ses fenêtres, comme pour l'AP.
    Les enregistrements des points d'écoute de test du plan (`frozen.reserved_recordings`) sont
    retirés avant le choix, et la file garde sa taille : les écouter ici userait le test sans
    servir à l'entraînement, qui les écarte. `plan.hold_out_test: false` lève la garde.
    `quota_point` (défaut : aucun) : enregistrements au plus par point d'écoute parmi ceux qu'un
    score choisit (`selection.build_queue`) ; `attrs["quota_short"]` si la file en est plus courte.
    """
    # `selection` importe ce module.
    from kit.annotation.selection import build_queue, listening_points

    head, params = load_head(con, encoder_id, version, target, cfg=cfg)
    model_id = head_id(encoder_id, params["version"], params["target"])
    n = n or cfg["active"]["batch_recordings"]
    mix = tuple(mix or cfg["active"]["mix"])

    scores = pd.read_sql_query(
        "SELECT w.recording_id, MAX(s.score) AS score FROM scores s "
        "JOIN windows w USING (window_id) WHERE s.model_id = ? GROUP BY w.recording_id",
        con,
        params=(model_id,),
    )
    if scores.empty:
        raise ValueError(f"aucun score pour {model_id} (lancer `kit <détecteur> score`)")
    scores = scores[~scores["recording_id"].isin(reserved_recordings(cfg))]
    if scores.empty:
        raise ValueError(
            f"tous les enregistrements scorés par {model_id} sont sur des points d'écoute "
            "réservés au test : aucun à proposer à l'écoute"
        )

    recordings = recordings_table(con)
    scores = scores.merge(
        recordings[["recording_id", "dataset", "mic_id", "start_utc"]], on="recording_id",
        how="left",
    )  # fmt: skip
    if quota_point is not None:
        points = listening_points(recordings, cfg).set_axis(recordings["recording_id"])
        scores["point"] = scores["recording_id"].map(points)
    offsets = utc_offsets(cfg, scores["dataset"])  # décalage du site de chaque jeu
    scores["hour"] = (local_minutes(scores["start_utc"], offsets) // 60).astype("Int64")

    from kit.annotation.workbench import annotated_recordings

    heard, _ = annotated_recordings(con)  # labels de fenêtre et extraits (n° 182)
    labelled = pd.DataFrame({"recording_id": sorted(heard)})
    queue = build_queue(
        scores,
        labelled,
        n=n,
        mix=mix,
        threshold=params["threshold"],
        seed=cfg["head"]["seed"],
        quota_point=quota_point,
    )
    out = queue.merge(recordings[["recording_id", "path", "site"]], on="recording_id", how="left")
    out.attrs |= queue.attrs  # `merge` ne les garde pas toujours
    return out


# --- Annotation -------------------------------------------------------------------------------


def _check_quality(quality: str | None) -> None:
    """Qualité d'un label ou d'un intervalle : A, B, C, ou une qualité ajoutée dans le poste
    (`annotation/etiquettes.py` : 1 à 8 lettres ou chiffres, D, A+…)."""
    if quality is None or quality in QUALITIES:
        return
    if not re.fullmatch(r"[A-Za-z0-9+\-]{1,8}", str(quality)):
        raise ValueError(
            f"qualité inconnue : {quality!r} (attendues : {', '.join(QUALITIES)}, "
            "ou 1 à 8 lettres ou chiffres)"
        )


def _in_chunks(con: sqlite3.Connection, sql: str, ids: list[str], size: int = 500) -> list:
    """`sql` avec « IN ({}) » exécutée par paquets (limite de paramètres de SQLite)."""
    rows = []
    for start in range(0, len(ids), size):
        chunk = ids[start : start + size]
        rows += con.execute(sql.format(",".join("?" * len(chunk))), chunk).fetchall()
    return rows


# « false_friend » : un son qui ressemble à A. blanci (négatif dur localisé, DECISIONS n° 186).
INTERVAL_LABELS = (*TARGET_INTERVAL_LABELS, "false_friend")
# Étiquettes d'intervalle ajoutées à la main (`annotation/etiquettes.py`) : stockées telles
# quelles dans `intervals.label`, hors du schéma des labels de fenêtres.
CUSTOM_PREFIX = "custom_"


def interval_label_allowed(label: str) -> bool:
    """Étiquette d'intervalle rangeable : du schéma (cibles, faux ami), ajoutée
    (`custom_…`), reçue inconnue (`inconnu_…`, écartée : S99), ou hors cibles du schéma
    (`background`, `bird`…) visée par une correspondance de table reçue (F34 de l'audit de
    portabilité)."""
    from kit.inputs.labels import OTHER_LABELS, UNKNOWN_PREFIX

    text = str(label)
    return (
        text in INTERVAL_LABELS
        or text in OTHER_LABELS
        or text.startswith((CUSTOM_PREFIX, UNKNOWN_PREFIX))
    )


INTERVAL_COLUMNS = (
    "span_id, start_s, end_s, label, quality, channel, f_min_hz, f_max_hz, fme_hz, comment"
)


def _band(f_min: Any, f_max: Any) -> tuple[float | None, float | None]:
    """Bande (Hz) d'une fenêtre temps-fréquence, bornes rangées ; (None, None) pour une
    fenêtre en temps seulement. Une seule borne donnée, ou une bande vide : refusée."""
    given = [f is not None and not (isinstance(f, float) and math.isnan(f)) for f in (f_min, f_max)]
    if not any(given):
        return None, None
    if not all(given):
        raise ValueError(f"bande de fenêtre incomplète : {f_min}–{f_max} Hz")
    lo, hi = sorted((float(f_min), float(f_max)))
    if lo < 0 or hi - lo < 1:
        raise ValueError(f"bande de fenêtre vide ou négative : {lo}–{hi} Hz")
    return round(lo, 1), round(hi, 1)


def append_span(
    con: sqlite3.Connection,
    recording_id: str,
    start_s: float,
    end_s: float,
    intervals: list[tuple],
    other_label: str,
    source: str,
    classes: list[str] | None = None,
    quality: str | None = None,
    species: str | None = None,
    conditions: dict | None = None,
    annotator: str | None = None,
) -> int:
    """Ajoute un extrait écouté [start_s, end_s] et ses intervalles d'A. blanci (début, fin,
    label, puis, facultatifs : qualité, piste écoutée, fréquences basse et haute de la fenêtre,
    FME, commentaire) ; renvoie span_id. `other_label` : label des fenêtres de l'extrait qui ne
    touchent aucun intervalle. `quality` : qualité de l'extrait, celle des intervalles qui
    n'ont pas la leur. Piste d'un intervalle : 0, 1, 2… (une piste du fichier,
    `recordings.channels` ; B28, S63), celle qu'on écoutait en le plaçant ;
    None : celle de l'envoi (`conditions.channel_listened`). Bande (Hz) : None pour une fenêtre
    en temps seulement (toute la hauteur du spectrogramme). Ajout seul : une correction est un
    nouveau span (§13.7)."""
    if not end_s > start_s:
        raise ValueError(f"extrait vide : {start_s}–{end_s} s")
    if other_label not in LABELS or other_label in POSITIVE_LABELS:
        raise ValueError(f"label hors intervalles impossible : {other_label!r}")
    for label in classes or ():
        if label not in LABELS and not label.startswith(CUSTOM_PREFIX):
            raise ValueError(f"classe inconnue : {label!r}")
    _check_quality(quality)
    if source not in SOURCES:
        raise ValueError(f"source inconnue : {source!r} (attendues : {', '.join(SOURCES)})")
    cleaned = []
    for i0, i1, label, *rest in intervals:
        rest = [*rest, *[None] * (6 - len(rest))]
        interval_quality, channel, f_min, f_max, fme, note = rest[:6]
        if not interval_label_allowed(label):
            raise ValueError(f"label d'intervalle inconnu : {label!r}")
        _check_quality(interval_quality)
        if channel is not None and (
            isinstance(channel, bool) or not float(channel).is_integer() or channel < 0
        ):
            raise ValueError(f"piste d'intervalle inconnue : {channel!r} (attendue : entier ≥ 0)")
        i0, i1 = max(float(i0), start_s), min(float(i1), end_s)
        if i1 <= i0:
            raise ValueError(f"intervalle vide ou hors de l'extrait : {i0}–{i1} s")
        channel = None if channel is None else int(channel)
        f_min, f_max = _band(f_min, f_max)
        fme = None if fme is None or not math.isfinite(float(fme)) else round(float(fme), 1)
        note = (str(note).strip() or None) if note is not None else None
        cleaned.append(
            (round(i0, 2), round(i1, 2), label, interval_quality, channel, f_min, f_max, fme, note)
        )
    found = con.execute(
        "SELECT channels FROM recordings WHERE recording_id = ?", (recording_id,)
    ).fetchone()
    if found is None:
        raise ValueError(f"enregistrement inconnu : {recording_id}")
    width = _channel(found[0])
    for interval in cleaned:
        if _channel(interval[4], width) is None and interval[4] is not None:
            raise ValueError(
                f"piste d'intervalle inconnue : {interval[4]} (le fichier a {width} pistes : "
                f"0 à {max(width, 2) - 1})"
            )
    # mono : la piste 1 (« micro 2 » fantôme d'un paquet d'avant) est rangée en 0 (F51)
    cleaned = [
        (*iv[:4], None if iv[4] is None else _channel(iv[4], width), *iv[5:]) for iv in cleaned
    ]
    cursor = con.execute(
        "INSERT INTO spans (recording_id, start_s, end_s, other_label, classes, quality, "
        "species, conditions, annotator, source, created_at) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (
            recording_id,
            round(float(start_s), 2),
            round(float(end_s), 2),
            other_label,
            json.dumps(list(classes), ensure_ascii=False) if classes else None,
            quality,
            species,
            json.dumps(conditions, ensure_ascii=False) if conditions else None,
            annotator,
            source,
            utc_now(),
        ),
    )
    span_id = int(cursor.lastrowid)
    con.executemany(
        f"INSERT INTO intervals ({INTERVAL_COLUMNS}) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        [(span_id, *interval) for interval in cleaned],
    )
    con.commit()
    apply_annotation_flags(con, [recording_id])  # son étouffé, pluie : drapeaux de l'écoute
    return span_id


def append_labels_bulk(
    con: sqlite3.Connection,
    window_ids: list[str],
    label: str,
    source: str,
    conditions: dict | None = None,
    annotator: str | None = None,
) -> int:
    """Même label sur beaucoup de fenêtres existantes, en une transaction (étiquetage en bloc
    d'un groupe homogène, DECISIONS n° 99). Ajout seul, comme `append_label`. Une étiquette
    ajoutée (`custom_…`) est acceptée, comme dans `append_span` (F32 de l'audit de
    portabilité : un groupe entendu `custom_sosie` était proposé, puis refusé)."""
    if label not in LABELS and not str(label).startswith(CUSTOM_PREFIX):
        raise ValueError(f"label inconnu : {label!r} (attendus : {', '.join(LABELS)}, custom_…)")
    if source not in SOURCES:
        raise ValueError(f"source inconnue : {source!r} (attendues : {', '.join(SOURCES)})")
    window_ids = list(dict.fromkeys(window_ids))
    found = _in_chunks(
        con, "SELECT window_id, recording_id FROM windows WHERE window_id IN ({})", window_ids
    )
    known = {w for w, _ in found}
    missing = [w for w in window_ids if w not in known]
    if missing:
        raise ValueError(f"{len(missing)} fenêtres inconnues, dont {missing[0]}")
    text = json.dumps(conditions, ensure_ascii=False) if conditions else None
    now = utc_now()
    con.executemany(
        "INSERT INTO labels (window_id, label, quality, species, conditions, annotator, "
        "source, created_at) VALUES (?, ?, NULL, NULL, ?, ?, ?, ?)",
        [(w, label, text, annotator, source, now) for w in window_ids],
    )
    con.commit()
    apply_annotation_flags(con, sorted({r for _, r in found}))
    return len(window_ids)


def _text(value: Any) -> str | None:
    """Cellule d'un CSV relu par pandas : None pour une case vide."""
    if value is None or (isinstance(value, float) and np.isnan(value)):
        return None
    return str(value).strip() or None


def _finite_s(value: Any) -> float | None:
    """Durée (s) lue dans la base ; None pour une valeur vide, nulle ou illisible."""
    try:
        value = float(value)
    except (TypeError, ValueError):
        return None
    return value if math.isfinite(value) and value > 0 else None


def _hz(value: Any) -> float | None:
    """Fréquence (Hz) lue dans un CSV ; None pour une case vide ou illisible."""
    text = _text(value)
    try:
        hz = float(text) if text is not None else None
    except ValueError:
        return None
    return hz if hz is not None and math.isfinite(hz) else None


def _channel(value: Any, width: Any = None) -> int | None:
    """Piste écoutée lue dans un CSV (« 0 », « 1 », 2.0…, base 0 comme le poste) ; None pour une
    case vide ou autre, ou une piste que le fichier n'a pas (`width` : nombre de pistes, inconnu
    = toute piste ≥ 0). Un mono rend 0 pour 0 et 1 : la piste 1 d'un mono est le « micro 2 »
    fantôme d'un paquet d'avant, la même piste (F51 de l'audit de portabilité)."""
    text = _text(value)
    try:
        channel = int(float(text)) if text is not None else None
    except ValueError:
        return None
    if channel is None or channel < 0:
        return None
    try:
        n = int(float(_text(width) or "nan"))
    except ValueError:
        return channel
    if n == 1:
        return 0 if channel <= 1 else None
    return channel if channel < n else None


EXPORT_FILES = ("extraits_annotes.csv", "intervalles_annotes.csv")
# Écrit avec les deux autres mais jamais relu à l'import : un relevé des extraits réécoutés.
REANNOTATIONS_FILE = "reannotations.csv"


def annotation_tables(
    con: sqlite3.Connection, names: list[str]
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Annotations de `names` (casse ignorée ; le premier nom sert dans les tables), rien
    d'importé ni d'un autre annotateur : (extraits, fenêtres, réécoutes), les tables
    qu'`export_annotations` écrit (même description). Sans nom, des tables vides."""
    mine = {n.casefold() for n in names}
    extracts, intervals = annotated_spans(con)
    extracts = extracts[extracts["annotator"].fillna("").str.casefold().isin(mine)]
    extracts = add_versions(extracts.assign(annotator=names[0] if names else ""))
    intervals = intervals.merge(extracts[["span_id", "annotator"]], on="span_id", how="inner")
    again = reannotations(extracts)
    extracts = extracts.drop(columns=["version", "n_versions"])
    extracts = extracts[[*extracts.columns.drop("recording_id"), "recording_id"]]
    return extracts, intervals, again


# Un seul fichier par annotateur : les deux CSV relus par `import_annotations`, comme le
# « <nom>_reponses.json » du poste empaqueté (`annotation/web/poste.html`). Format écrit :
# `ANSWERS_FORMAT` ; relus aussi, ceux d'avant le template (D22 de l'audit de portabilité).
ANSWERS_FORMAT = "kit-reponses-1"
ANSWERS_FORMATS = (ANSWERS_FORMAT, "blanci-reponses-1")
ANSWERS_FILE = "reponses.json"


def answers_json(con: sqlite3.Connection, names: list[str]) -> str:
    """Les annotations de `names` en un seul fichier JSON (`ANSWERS_FORMAT`) : extraits,
    fenêtres et réécoutes en CSV, relus par `kit … import-labels` (sauf les réécoutes)."""
    extracts, intervals, again = annotation_tables(con, names)
    return json.dumps(
        {
            "format": ANSWERS_FORMAT,
            "paquet": None,
            "annotateur": names[0],
            "extraits_annotes": extracts.to_csv(index=False),
            "intervalles_annotes": intervals.to_csv(index=False),
            "reannotations": again.to_csv(index=False),
        },
        ensure_ascii=False,
        indent=1,
    )


def write_answers(con: sqlite3.Connection, names: list[str], folder: Path, prefix: str) -> Path:
    """Écrit `answers_json` dans `folder` sous « <prefix>reponses.json » (écriture atomique :
    un fichier relu pendant l'écriture n'est jamais à moitié écrit) ; renvoie son chemin."""
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{prefix}{ANSWERS_FILE}"
    tmp = path.with_name(f".{path.name}.tmp")
    tmp.write_text(answers_json(con, names), encoding="utf-8")
    tmp.replace(path)
    return path


def export_annotations(
    con: sqlite3.Connection, names: list[str], folder: Path, prefix: str = ""
) -> dict[str, int]:
    """Annotations de `names` (sans tenir compte de la casse ; le premier nom sert dans les
    fichiers) en CSV dans `folder`, rien d'importé (vérifications et scores de Biophonia) ni
    d'un autre annotateur. `prefix` devant chaque nom de fichier (« Benoît_ » : les fichiers
    de plusieurs personnes tiennent dans un même dossier). Renvoie le nombre de lignes de
    chaque fichier.

    - extraits_annotes.csv : extraits écoutés dans le poste, une ligne chacun, ses fenêtres
      résumées dans la colonne `intervalles` ;
    - intervalles_annotes.csv : une fenêtre tracée par ligne (bornes en temps, bande de
      fréquences, étiquette, qualité, FME, commentaire), avec l'annotateur de son extrait.

    La base est en ajout seul : un extrait réécouté y figure plusieurs fois. Dans
    extraits_annotes.csv, `remplace_par` donne le `span_id` de sa dernière version (vide pour
    elle-même et pour un extrait jamais réécouté) ; `reannotations.csv` (écrit s'il a des
    lignes ou existe déjà) met en regard la première et la dernière version de chaque extrait
    réécouté. Il n'est pas relu par `import_annotations`.
    """
    extracts, intervals, again = annotation_tables(con, names)
    folder.mkdir(parents=True, exist_ok=True)
    counts = {}
    for name, frame in zip(EXPORT_FILES, (extracts, intervals), strict=True):
        frame.to_csv(folder / f"{prefix}{name}", index=False)
        counts[name] = len(frame)
    path = folder / f"{prefix}{REANNOTATIONS_FILE}"
    if len(again) or path.exists():
        again.to_csv(path, index=False)
    counts[REANNOTATIONS_FILE] = len(again)
    return counts


def _export_sets(folder: Path) -> list[tuple[Path | None, Path | None]]:
    """Jeux de fichiers d'`export_annotations` dans `folder`, un par préfixe (« » pour
    `export-labels`, « Benoît_ » pour l'envoi d'un poste) : (extraits, intervalles), None pour
    un fichier absent."""
    prefixes = sorted(
        {p.name[: -len(n)] for n in EXPORT_FILES for p in folder.glob(f"*{n}") if p.is_file()}
    )
    return [
        tuple(p if (p := folder / f"{prefix}{n}").is_file() else None for n in EXPORT_FILES)
        for prefix in prefixes
    ]


def _unpack_answers(folder: Path, into: Path) -> None:
    """Les « <nom>_reponses.json » d'un poste empaqueté (`annotation/paquet.py`) : un seul
    fichier qui contient les deux CSV. Ils sont réécrits dans `into` sous les noms d'un envoi
    de poste (« <nom>_extraits_annotes.csv »…), que `_export_sets` sait relire."""
    for path in sorted(folder.glob("*reponses.json")):
        data = json.loads(path.read_text(encoding="utf-8-sig"))
        if data.get("format") not in ANSWERS_FORMATS:
            raise ValueError(f"{path.name} : pas un fichier de réponses du poste")
        prefix = path.name[: -len("reponses.json")]
        for name in ("extraits_annotes", "intervalles_annotes"):
            (into / f"{prefix}{name}.csv").write_text(data[name], encoding="utf-8")


def import_annotations(con: sqlite3.Connection, folder: Path) -> dict[str, Any]:
    """Recharge les annotations d'`export_annotations` (extraits_annotes.csv et
    intervalles_annotes.csv dans `folder`, éventuellement précédés du nom de l'annotateur :
    « Benoît_extraits_annotes.csv », reçu par mail) dans une autre base, pour reprendre
    l'écoute sur une autre machine ou voir les réponses d'un autre annotateur. L'identifiant
    d'enregistrement est la colonne `recording_id` ; sans elle (fichier refait à la main) ou
    inconnue ici (dossier renommé puis rattaché ailleurs), la ligne de la base de même chemin
    sous `paths.raw`, sinon l'identifiant tiré du nom (`recording_id_for`, mode `name`) : le mode
    `path` d'un détecteur (F17 de l'audit de portabilité) ne donne pas le même identifiant d'une
    machine à l'autre si les dossiers diffèrent. Les deux ne s'accordent pas : ligne comptée
    (`contradictory`), pas importée ; enregistrement déduit : compté (`deduced`) et dit
    (`_recording_finder`).
    Ajout seul et sans doublon : un extrait déjà présent (même enregistrement, bornes, annotateur,
    date) est sauté, on peut relancer sans risque. Un enregistrement absent de la base (pas encore
    inventorié ici) est compté, pas importé.
    `annotators` : les noms trouvés dans les fichiers."""
    with tempfile.TemporaryDirectory() as unpacked:
        _unpack_answers(folder, Path(unpacked))
        return _import_sources(con, (folder, Path(unpacked)))


def import_answers(con: sqlite3.Connection, folder: Path) -> dict[str, Any]:
    """Comme `import_annotations`, sur ce que le poste envoie et qu'on dépose dans
    `annotations_recues/` (`folder`) : les fichiers de réponses (« <nom>_reponses.json ») et,
    posés à la racine, les exports du poste (« <nom>_extraits_annotes.csv » et
    « <nom>_intervalles_annotes.csv », `export-labels`, S73 de l'audit de portabilité). Les
    autres CSV y sont des tables d'un autre outil (`externes.import_external`)."""
    with tempfile.TemporaryDirectory() as unpacked:
        _unpack_answers(folder, Path(unpacked))
        return _import_sources(con, (folder, Path(unpacked)))


def _import_sources(con: sqlite3.Connection, sources: tuple[Path, ...]) -> dict[str, Any]:
    """Chaque jeu de fichiers d'export de chaque dossier de `sources` (`_export_sets`)."""
    report = _import_report()
    for source in sources:
        for extracts_csv, intervals_csv in _export_sets(source):
            part = _import_set(con, extracts_csv, intervals_csv)
            for key, value in part.items():
                report[key] += value
    report["annotators"] = list(dict.fromkeys(report["annotators"]))
    report["foreign_labels"] = sorted(set(report["foreign_labels"]))
    report["discarded"] = _still_discarded(con, report["discarded"])
    return report


def _still_discarded(con: sqlite3.Connection, recording_ids: list[str]) -> list[str]:
    """Chemins de ceux de ces enregistrements que l'écoute écarte (`discard` sans `keep`), une
    fois tout importé : un autre fichier du même import peut avoir réécouté l'extrait ou y avoir
    entendu une cible."""
    found = []
    for rid in dict.fromkeys(recording_ids):
        path, flags = con.execute(
            "SELECT path, qc_flags FROM recordings WHERE recording_id = ?", (rid,)
        ).fetchone()
        if is_excluded(flags, (DISCARD_FLAG,)):
            found.append(str(path or rid).replace("\\", "/"))
    return sorted(found)


def _later(a: str, b: str) -> bool:
    """La date `a` est-elle postérieure à `b` (formats ISO mêlés) ? Illisible : non."""
    ta = pd.to_datetime(a, utc=True, errors="coerce")
    tb = pd.to_datetime(b, utc=True, errors="coerce")
    return bool(pd.notna(ta) and pd.notna(tb) and ta > tb)


def import_warnings(report: dict[str, Any]) -> list[str]:
    """Ce qu'un import d'annotations du poste (`import_annotations`, `import_answers`) a dû
    corriger ou n'a pas reconnu, en lignes à afficher (vide : rien à dire)."""
    lines = []
    if report.get("contradictory"):  # R6
        lines.append(
            f"{report['contradictory']} lignes sautées : leur identifiant et leur chemin ne "
            "désignent pas à coup sûr le même enregistrement de cette base (dossier renommé, et "
            "ancien nom qui a pu resservir à d'autres sons, ici ou sur l'autre machine) ; rien ne "
            "dit quel son a été écouté. Donner aux dossiers les mêmes noms sur les deux machines, "
            "lancer `rattacher` sur les deux et renvoyer les écoutes ; sinon reprendre la base "
            "entière de l'autre machine (`copier-base`), ou réécouter"
        )
    if report.get("deduced"):
        lines.append(
            f"{report['deduced']} extraits rangés par déduction, leur identifiant n'étant pas dans "
            "cette base (d'après leur chemin, ou d'après l'empreinte du son qui portait cet "
            "identifiant avant `rattacher`) ou y étant rangé sous un autre dossier (d'après "
            "l'identifiant). À VÉRIFIER si un même nom de dossier ne contient pas "
            "les mêmes sons sur les deux machines (noms échangés ou réutilisés) : ces écoutes "
            "seraient alors sur un autre son"
        )
    if report.get("beyond_file"):
        lines.append(
            f"{report['beyond_file']} extraits ou fenêtres au-delà de la fin du fichier : "
            "coupés à sa durée (fenêtres tout au-delà retirées)"
        )
    if report.get("older"):  # S93
        lines.append(
            f"{report['older']} extraits importés ont été écoutés avant une écoute déjà en base "
            "qui les recouvre : rangés comme versions plus anciennes, ils ne la remplacent pas "
            "(ordre des versions : date d'écoute)"
        )
    if report.get("foreign_labels"):
        lines.append(
            "étiquettes inconnues de ce détecteur, rangées en inconnu_… et écartées de "
            "l'apprentissage (ni positives, ni négatives) : " + ", ".join(report["foreign_labels"])
            + " ; réponses d'un paquet d'un autre détecteur ? Un extrait déjà importé n'est pas "
            "relu : pour rattacher une étiquette, réécouter l'extrait au poste (ou, avant "
            "l'import, l'ajouter à annotations.correspondances)"
        )
    if report.get("discarded"):  # S21
        lines.append(
            f"{len(report['discarded'])} enregistrements écartés en entier, un commentaire "
            "importé les dit inutilisables : " + ", ".join(report["discarded"])
            + " ; pour en reprendre un, réécouter l'extrait au poste et l'envoyer avec un autre "
            "commentaire"
        )
    return lines


def _import_report() -> dict[str, Any]:
    """Rapport vide d'un import : extraits et fenêtres importés, déjà en base, sur un
    enregistrement absent ; `contradictory` : lignes dont l'identifiant et le chemin ne désignent
    pas à coup sûr un même enregistrement, pas importées ; `deduced` : extraits importés dont
    l'enregistrement est déduit (`_recording_finder`) ; `beyond_file` : extraits et fenêtres
    coupés ou retirés à la fin du fichier (S22) ; `foreign_labels` : étiquettes telles que
    reçues, inconnues du détecteur, rangées en `inconnu_…` et écartées (S20, S99,
    `_received_labels`) ; `older` : extraits
    écoutés avant une écoute déjà en base qui les recouvre (S93 : ils ne la remplacent pas) ;
    `discarded` : enregistrements qu'un commentaire importé écarte en entier (S21, chemins ;
    identifiants dans le rapport d'un seul jeu, `_import_set`)."""
    return {
        "spans": 0, "intervals": 0, "already": 0, "unknown": 0, "contradictory": 0,
        "deduced": 0, "annotators": [],
        "beyond_file": 0, "foreign_labels": [], "older": 0, "discarded": [],
    }  # fmt: skip


def imported_label_codes(folder: Path) -> set[str]:
    """Étiquettes des fenêtres à importer de `folder` : celles des « *intervalles_annotes.csv »
    et des fichiers de réponses du poste (« *reponses.json »)."""
    frames = [pd.read_csv(p, usecols=["label"]) for p in folder.glob("*intervalles_annotes.csv")]
    for path in sorted(folder.glob("*reponses.json")):
        data = json.loads(path.read_text(encoding="utf-8-sig"))
        if data.get("format") in ANSWERS_FORMATS:
            table = io.StringIO(data["intervalles_annotes"])
            frames.append(pd.read_csv(table, usecols=["label"]))
    return {str(code) for frame in frames for code in frame["label"].dropna()}


def _received_labels(labels: pd.Series) -> dict[str, tuple[str, bool]]:
    """{étiquette reçue : (étiquette rangée, reconnue ?)} des étiquettes d'une réponse que
    `interval_label_allowed` refuse, par le résolveur des tables reçues (`externes.label_resolver`,
    avec les `annotations.correspondances` du détecteur du processus) : une étiquette inconnue
    devient `inconnu_<nom>`, écartée, au lieu d'être rangée telle quelle et comptée négative (S99
    de l'audit de portabilité). Les autres étiquettes n'y sont pas ; une case vide est « »."""
    foreign = {_text(label) or "" for label in labels}
    foreign = {label for label in foreign if not interval_label_allowed(label)}
    if not foreign:
        return {}
    from kit.core.config import default_user_config, load_config
    from kit.inputs.externes import label_resolver

    resolve = label_resolver(load_config(default_user_config()))
    return {label: resolve(label) for label in foreign}


def _recording_finder(
    con: sqlite3.Connection, known: dict[str, str], by_path: dict[str, str]
) -> Callable[[str | None, str], tuple[str | None, str]]:
    """(identifiant écrit, chemin écrit) d'une ligne importée → (enregistrement de cette base,
    verdict) ; `known` : chemin de chaque identifiant de la base. L'identifiant d'abord : un
    paquet d'écoute range l'audio à plat, sans le chemin d'origine. Verdicts, clés
    d'`_import_report` :

    - « » : l'identifiant est connu et le chemin ne le contredit pas, ou il n'est pas écrit ;
    - `deduced` : identifiant inconnu ici, enregistrement trouvé par le chemin (dossier renommé
      puis rattaché ailleurs, `ingest.apply_relink`) ; ou identifiant retiré ici par un
      rattachement et chemin à plat (paquet d'écoute), même son par son empreinte ; ou
      identifiant connu, rangé ici sous un autre dossier (renommé là-bas seulement). L'export
      n'écrit pas l'empreinte du son : rangé, mais dit ;
    - `contradictory` : le chemin désigne un autre enregistrement que l'identifiant, ou rien ne
      dit que l'identifiant désigne encore le même son (identifiant de secours ; dossier renommé
      ici, identifiant de l'ancien nom retiré ou gardé, et ligne écrite avec cet ancien nom, que
      la base ne connaît plus : l'autre machine a pu y mettre d'autres sons, qui y reçoivent le
      même identifiant). L'enregistrement rendu est celui de
      l'identifiant, pour reconnaître une écoute déjà importée ; rien n'y est rangé."""
    retired = _retired(con)
    same_sound: dict[str, list[str]] = {}
    if retired:
        for rid, sha in con.execute("SELECT recording_id, sha256 FROM recordings"):
            same_sound.setdefault(sha, []).append(rid)

    def find(given: str | None, path: str) -> tuple[str | None, str]:
        there = by_path.get(recording_key(path, "path"))
        if given in known:
            if there:
                return given, "" if there == given else "contradictory"
            return given, _renamed(given, path, known[given])
        if given in retired:
            heirs = same_sound.get(retired[given], [])
            heir = heirs[0] if len(heirs) == 1 else None
            if there:
                return heir, "" if there == heir else "contradictory"
            if "/" in path.replace("\\", "/"):
                return heir, "contradictory"
            return heir, "deduced"  # None (son absent, ou en plusieurs copies) : compté absent
        if given and there:
            return (None, "contradictory") if _reused_name(given, path) else (there, "deduced")
        return there or given or recording_id_for(path), ""

    return find


def _renamed(given: str, path: str, stored: str) -> str:
    """Verdict d'une ligne dont l'identifiant est connu et dont la base ne connaît pas le chemin
    `path` ; `stored` : celui de cet identifiant ici. À plat (paquet d'écoute), ou identifiant du
    nom de fichier (mode `name`) : le dossier ne dit rien. Identifiant calculé sur le chemin écrit :
    renommé ici, l'ancien nom a pu resservir là-bas. Sinon : renommé là-bas."""
    if "/" not in path.replace("\\", "/") or not stored:
        return ""
    if given == recording_id_for(path, "path") or _reused_name(given, path):
        return "contradictory"
    return "" if given == recording_id_for(path, "name") else "deduced"


def _reused_name(given: str, path: str) -> bool:
    """`given` est-il l'identifiant de secours d'`ingest._free_id` pour ce chemin ? Sur la machine
    qui l'a écrit, ce nom de dossier avait déjà servi à d'autres sons : ceux que cette base
    trouve au même chemin peuvent être les premiers."""
    keys = {recording_key(path, mode) for mode in RECORDING_ID_MODES}
    return any(given == spare_id(key, n) for key in keys for n in range(2, 12))


def _import_set(
    con: sqlite3.Connection,
    extracts_csv: Path | None,
    intervals_csv: Path | None,
) -> dict[str, Any]:
    """Un jeu de fichiers d'`import_annotations`. Extrait et fenêtres bornés à la durée du
    fichier (`recordings.duration_s`, S22 : l'extrait 0–3 s d'un clip de 2 s) ; une fenêtre
    tout au-delà est retirée ; les deux comptés dans `beyond_file`."""
    rows = con.execute(
        "SELECT recording_id, channels, duration_s, path FROM recordings"
    ).fetchall()
    widths = {rid: width for rid, width, _, _ in rows}
    lengths = {rid: _finite_s(duration) for rid, _, duration, _ in rows}
    # F17 : sans colonne recording_id, l'enregistrement se retrouve par son chemin sous
    # `paths.raw` (identifiant en mode `path` ou `name`, sans extension), sinon par son nom.
    by_path = {recording_key(str(p), "path"): rid for rid, _, _, p in rows if p}
    known = {rid: str(p or "") for rid, _, _, p in rows}
    found = _recording_finder(con, known, by_path)
    report = _import_report()
    touched: set[str] = set()

    if extracts_csv is not None:
        # En texte tels quels : un identifiant en chiffres seuls ou de la forme 1234e5 serait lu
        # comme un nombre, et un annotateur aux initiales « NA » comme une case vide.
        as_text = {"recording_id": str, "annotator": str}
        extracts = pd.read_csv(extracts_csv, converters=as_text)
        extracts = extracts.sort_values(["created_at", "span_id"])
        report["annotators"] += [a for a in map(_text, extracts["annotator"]) if a]
        intervals = pd.read_csv(intervals_csv) if intervals_csv is not None else pd.DataFrame()
        by_span = dict(tuple(intervals.groupby("span_id"))) if len(intervals) else {}
        received = _received_labels(intervals["label"]) if len(intervals) else {}
        for row in extracts.itertuples(index=False):
            path = _text(getattr(row, "path", None)) or ""
            rid, verdict = found(_text(getattr(row, "recording_id", None)), path)
            if rid not in known:
                report["contradictory" if verdict == "contradictory" else "unknown"] += 1
                continue
            start_s, end_s = round(float(row.start_s), 2), round(float(row.end_s), 2)
            sent_end = end_s
            length = lengths.get(rid)
            if length is not None and end_s > length + 0.01:
                end_s = round(min(end_s, length), 2)
            annotator, created_at = _text(row.annotator), str(row.created_at)
            # Déjà importé, coupé à la fin du fichier ou tel qu'envoyé (import d'avant S22) :
            # sans la borne d'origine, un extrait rangé au-delà de la fin revenait en double.
            if con.execute(
                "SELECT 1 FROM spans WHERE recording_id = ? AND ABS(start_s - ?) < 0.006 "
                "AND (ABS(end_s - ?) < 0.006 OR ABS(end_s - ?) < 0.006) "
                "AND annotator IS ? AND created_at = ?",
                (rid, start_s, end_s, sent_end, annotator, created_at),
            ).fetchone():
                report["already"] += 1
                continue
            if verdict:
                report[verdict] += 1
            if verdict == "contradictory":
                continue
            report["beyond_file"] += int(end_s < sent_end)
            newer = con.execute(  # S93 : une écoute plus récente recouvre déjà cet extrait
                "SELECT MAX(created_at) FROM spans WHERE recording_id = ? AND start_s < ? "
                "AND end_s > ?",
                (rid, end_s, start_s),
            ).fetchone()[0]
            if newer is not None and _later(newer, created_at):
                report["older"] += 1
            comment = _text(row.comment)
            conditions: dict[str, Any] = {}
            if comment:
                conditions |= comment_fields(comment) | {"comment": comment}
            if DISCARD_FLAG in conditions.get("tags", ()):
                report["discarded"].append(rid)
            if str(row.multiclass).strip().lower() == "false":
                conditions["multiclass"] = False
            listened = _channel(getattr(row, "channel", None), widths.get(rid))
            if listened is not None:
                conditions["channel_listened"] = listened
            searched = _text(getattr(row, "searched", None))  # S37 : cibles cherchées
            if searched:
                conditions["targets"] = [c.strip() for c in searched.split("|") if c.strip()]
            classes = [c.strip() for c in (_text(row.classes) or "").split(",") if c.strip()]
            cursor = con.execute(
                "INSERT INTO spans (recording_id, start_s, end_s, other_label, classes, "
                "quality, species, conditions, annotator, source, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    rid,
                    start_s,
                    end_s,
                    row.other_label,
                    json.dumps(classes, ensure_ascii=False) if classes else None,
                    _text(row.quality),
                    _text(row.species),
                    json.dumps(conditions, ensure_ascii=False) if conditions else None,
                    annotator,
                    row.source,
                    created_at,
                ),
            )
            span = by_span.get(row.span_id, pd.DataFrame(columns=["start_s", "end_s", "label"]))
            if len(span) and length is not None:
                clipped = span.assign(end_s=span["end_s"].astype(float).clip(upper=length))
                inside = clipped["end_s"] - clipped["start_s"].astype(float) >= 0.01
                report["beyond_file"] += int((clipped["end_s"] < span["end_s"]).sum())
                span = clipped[inside]
            sent = [_text(label) or "" for label in span["label"]]
            stored = [received.get(label, (label, True)) for label in sent]
            report["foreign_labels"] += [
                label or "(vide)" for label, (_, ok) in zip(sent, stored, strict=True) if not ok
            ]
            span = span.assign(label=[label for label, _ in stored])
            con.executemany(
                f"INSERT INTO intervals ({INTERVAL_COLUMNS}) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                [
                    (
                        cursor.lastrowid,
                        float(i.start_s),
                        float(i.end_s),
                        i.label,
                        _text(i.quality),
                        _channel(getattr(i, "channel", None), widths.get(rid)),
                        # fenêtres temps-fréquence, FME et commentaire : absents des exports
                        # d'avant (colonnes manquantes, lues vides)
                        *_band(
                            _hz(getattr(i, "f_min_hz", None)), _hz(getattr(i, "f_max_hz", None))
                        ),
                        _hz(getattr(i, "fme_hz", None)),
                        _text(getattr(i, "comment", None)),
                    )
                    for i in span.sort_values("start_s").itertuples(index=False)
                ],
            )
            report["spans"] += 1
            report["intervals"] += len(span)
            touched.add(rid)

    con.commit()
    if touched:
        apply_annotation_flags(con, sorted(touched))
    return report


# --- Recherche par similarité -----------------------------------------------------------------


def similarity_search(
    con: sqlite3.Connection,
    encoder_id: str,
    cfg: dict,
    k: int = 300,
    filters: dict | None = None,
    use_negatives: bool = True,
    target: str | None = None,
    pad_known: bool = False,
) -> pd.DataFrame:
    """Fenêtres les plus proches des positifs annotés d'une cible (`target`, facultative s'il
    n'y en a qu'une : `resolve_target`) (§5, récolte hors Mataroni). Plusieurs cibles : les
    requêtes sont ses seuls positifs, un contre les autres (`dataset.select_target`, F26 de
    l'audit de portabilité : la réunion faisait dominer la cible la plus annotée).

    Avec `use_negatives`, la similarité aux négatifs annotés (fenêtres écoutées, n° 231) est
    retranchée : c'est le prototype différentiel appliqué à la recherche, il retire le fond
    sonore partagé (§3).

    `pad_known` : k + le nombre de fenêtres annotées du stock (F52 de l'audit de portabilité) :
    les positifs eux-mêmes et leurs voisins écoutés sont les plus proches ; une file qui les
    retire ensuite (`selection._finish`) garde ainsi de quoi en proposer k nouvelles.
    """
    target = resolve_target(target)
    params = encoder_params(con, encoder_id)
    store = store_for(cfg, encoder_id)
    data, X = embedded_training_set(
        con,
        store,
        params["window_s"],
        exclude_recordings=frozen_recordings(cfg),
        gap_radius_s=gap_radius_of(cfg),
    )
    open_rows = ~data["gated"].to_numpy()  # une fenêtre arrêtée n'a pas d'embedding
    known = int(open_rows.sum())
    data, X = select_target(data[open_rows].reset_index(drop=True), target, X[open_rows])
    y = data["y"].to_numpy()
    if not (y == 1).any():
        which = f" de la cible {target}" if len(TARGET_CODES) > 1 else ""
        raise ValueError(
            f"aucun positif annoté{which} : la recherche par similarité a besoin de requêtes"
        )
    negatives = X[y == 0] if use_negatives and (y == 0).any() else None
    k = k + known if pad_known else k
    found = search(X[y == 1], store, k=k, filters=filters, negatives=negatives)
    recordings = recordings_table(con)
    return found.merge(
        recordings[["recording_id", "path", "site", "mic_id", "start_utc"]],
        on="recording_id",
        how="left",
    )


# --- Évaluation sur sites tenus à l'écart -----------------------------------------------------


def evaluate_holdout(
    con: sqlite3.Connection,
    encoder_id: str,
    cfg: dict,
    holdout_sites: list[str] | None = None,
    level: str = "recording",
    target: str | None = None,
) -> dict[str, Any]:
    """Entraîne hors des sites tenus à l'écart, évalue dessus (§6, niveau 2), pour une cible
    (`target`, facultative s'il n'y en a qu'une ; ses positifs contre tout le reste, S43 de
    l'audit de portabilité : `--cible` n'était pas lue, la réunion des cibles était jugée).

    Sans `holdout_sites`, retombe sur la validation groupée par micro (§6, niveau 1).

    Jamais de seuil choisi sur les scores jugés (S3 de l'audit de portabilité) : par micro, le
    seuil de chaque fold est choisi sur les autres folds ; sur sites tenus à l'écart, sur les
    scores hors-fold de l'entraînement (folds par point des sites gardés), puis appliqué aux
    sites jugés. Le rappel par strate suit le même seuil. Intervalle de l'AP : tirage avec
    remise des points (micros), pas des enregistrements (n° 139). `threshold_note` dit ce qui
    a été fait quand le seuil n'a pu être choisi qu'en oracle.
    """
    params = encoder_params(con, encoder_id)
    bench, head_cfg = cfg["benchmark"], cfg["head"]
    target = resolve_target(target)
    data, X = embedded_training_set(
        con,
        store_for(cfg, encoder_id),
        params["window_s"],
        exclude_recordings=frozen_recordings(cfg),
        gap_radius_s=gap_radius_of(cfg),
    )
    data, X = select_target(data, target, X)  # S43 : la cible, un contre les autres
    y = data["y"].to_numpy()
    recordings = data["recording_id"].to_numpy()
    points = data["point"].to_numpy()
    listened = listened_of(data)  # négatifs écoutés en partie : pas jugés (S4)
    gated = data["gated"].to_numpy()

    wanted = {site.lower() for site in holdout_sites or []}
    folds, choose_on, train_oof, note = None, None, None, ""
    if not wanted:
        oof = oof_scores(
            X,
            y,
            points,
            n_splits=head_cfg["n_splits"],
            method="logistic",
            C_grid=head_cfg["C_grid"],
            seed=head_cfg["seed"],
            gated=gated,
            assignment=folds_for(con, cfg),
        )
        scores, mask = oof.values, np.ones(len(y), dtype=bool)
        folds = fold_ids(len(y), oof.folds)
        protocol = "folds groupés par micro"
    else:
        # S81 : « jeu/site » désigne le site d'un seul jeu (deux partenaires aux mêmes noms
        # de dossiers), « site » le site dans tous les jeux.
        site = data["site"].fillna("").astype(str).str.lower()
        datasets = recordings_table(con).drop_duplicates("recording_id").set_index(
            "recording_id"
        )["dataset"]
        both = data["recording_id"].map(datasets).fillna("").astype(str).str.lower() + "/" + site
        mask = (site.isin(wanted) | both.isin(wanted)).to_numpy()
        if not mask.any():
            raise ValueError(f"aucune fenêtre sur les sites tenus à l'écart : {holdout_sites}")
        if len(np.unique(y[~mask])) < 2:
            raise ValueError("une seule classe hors des sites tenus à l'écart : rien à apprendre")
        head = train_head(
            X[~mask],
            y[~mask],
            data.loc[~mask, "point"].to_numpy(),
            head_cfg["C_grid"],
            seed=head_cfg["seed"],
            gated=data.loc[~mask, "gated"].to_numpy(),
        )
        scores = apply_gate(head.decision(X), ~gated)
        protocol = f"entraînement hors {', '.join(sorted(wanted))}"
        try:  # seuil : scores hors-fold de l'entraînement, jamais les sites jugés (S3)
            train_oof = oof_scores(
                X[~mask],
                y[~mask],
                points[~mask],
                n_splits=head_cfg["n_splits"],
                method="logistic",
                C_grid=head_cfg["C_grid"],
                seed=head_cfg["seed"],
                gated=gated[~mask],
            ).values
            choose_on = (train_oof, y[~mask], recordings[~mask])
            if listened is not None:
                choose_on += (listened[~mask],)
        except ValueError as error:  # un seul point, positifs sur un seul point…
            note = f"seuil choisi sur les sites jugés (oracle, optimiste) : {error}"

    if len(np.unique(y[mask])) < 2:
        raise ValueError("une seule classe sur les sites tenus à l'écart : AP indéfinie")
    metrics = evaluate(
        scores[mask],
        y[mask],
        recordings[mask],
        level=level,
        precisions=tuple(bench["precisions"]),
        min_likelihood_ratio=likelihood_ratio_of(cfg),  # S2
        n_boot=bench["n_boot"],
        seed=head_cfg["seed"],
        folds=None if folds is None else folds[mask],
        clusters=points[mask],
        choose_on=choose_on,
        listened=None if listened is None else listened[mask],
    )
    # Rappel par qualité A/B/C et par site, fenêtre par fenêtre, au seuil de précision
    # plancher (§6) : un rappel global cache souvent des chants lointains tous manqués. Le
    # plancher est relevé par la part de positifs des fenêtres jugées (S2), le seuil choisi
    # comme celui du rappel ci-dessus (S3).
    floor = effective_floor(
        min(bench["precisions"]), float(np.mean(y[mask])), likelihood_ratio_of(cfg)
    )
    if folds is not None:
        crossed = cross_fitted_recall(y, scores, folds, floor)["thresholds"]
        threshold = np.array([crossed.get(int(f), np.nan) for f in folds])[mask]
    elif train_oof is not None:
        threshold = recall_at_precision(y[~mask], train_oof, floor)[1]
    else:
        threshold = recall_at_precision(y[mask], scores[mask], floor)[1]
    frame = data.loc[mask]
    strata = {
        "qualité": frame["quality"].to_numpy() if "quality" in frame else np.full(len(frame), None),
        "site": frame["site"].to_numpy(),
    }
    by_stratum = pd.concat(
        [
            recall_by_group(scores[mask], y[mask], values, threshold).assign(by=name)
            for name, values in strata.items()
        ],
        ignore_index=True,
    )
    return {
        "encoder_id": encoder_id,
        "target": target,
        "protocol": protocol,
        "holdout": sorted(wanted),  # normalisés en minuscules, comme la comparaison
        "n_windows": int(mask.sum()),
        **metrics,
        "threshold_note": note,
        "stratum_threshold": threshold,
        "stratum_precision": floor,
        "by_stratum": by_stratum,
    }


# --- Clustering (§5 bis) ----------------------------------------------------------------------


CLUSTER_FLAGS = ("saturation", "rain", "muffled")  # colonne « flagged » des groupes (§5 bis)


def _qc_flagged(qc: Any, keys: tuple[str, ...] = CLUSTER_FLAGS) -> bool:
    return is_excluded(qc, keys)


def cluster_flags(cfg: dict) -> tuple[str, ...]:
    """Drapeaux qui marquent une fenêtre « signalée » dans les groupes (`CLUSTER_FLAGS`), pour ce
    détecteur : sans `muffled` s'il garde les micros étouffés (`qc.exclude` sans lui : cible
    basse fréquence), sans un drapeau que `annotations.correspondances` lit comme une de ses
    cibles (Rain : `rain` → `pluie`), qui serait alors la cible elle-même. Blanci : les trois."""
    kept = set(excluding_flags(cfg))
    meaning = (cfg.get("annotations") or {}).get("correspondances") or {}
    return tuple(
        f
        for f in CLUSTER_FLAGS
        if (f != "muffled" or f in kept) and meaning.get(f) not in TARGET_CODES
    )


def run_clustering(
    con: sqlite3.Connection,
    encoder_id: str,
    cfg: dict,
    mode: str = "c0",
    n: int | None = None,
    target: str | None = None,
) -> tuple[dict[str, Any], pd.DataFrame, pd.DataFrame]:
    """C0 : échantillon global du stock. C1 : positifs d'une cible (`target`, facultative s'il
    n'y en a qu'une ; S36 de l'audit de portabilité : la réunion des cibles mêlait leurs
    groupes) du site de `cluster.c1_site` (vide : de tous les sites) + au plus `n` négatifs
    annotés d'elle (fenêtres écoutées, n° 231) ; le résumé nomme la cible (`target`).

    Renvoie (résumé, tableau par groupe, groupe de chaque fenêtre).
    """
    from kit.heads.cluster import (
        c0_summary,
        c1_verdict,
        cluster_embeddings,
        cluster_table,
        variance_partition,
    )

    ccfg = cfg["cluster"]
    store = store_for(cfg, encoder_id)
    recordings = recordings_table(con).set_index("recording_id")
    if mode == "c0":
        meta, X = store.sample(n or ccfg["c0_sample"], seed=ccfg["seed"])
        open_rows = ~gated_mask(meta)  # fenêtres arrêtées : embedding nul, hors clustering
        meta, X = meta[open_rows].reset_index(drop=True), X[open_rows]
        if not len(meta):
            raise ValueError(f"aucun embedding pour {encoder_id}")
        meta = meta.assign(y=np.nan)
    elif mode == "c1":
        params = encoder_params(con, encoder_id)
        n_neg = n or ccfg["c1_negatives"]
        meta, X = embedded_training_set(
            con,
            store,
            params["window_s"],
            filters={"site": site} if (site := ccfg.get("c1_site")) else None,
            exclude_recordings=frozen_recordings(cfg),
            gap_radius_s=gap_radius_of(cfg),
        )
        open_rows = ~meta["gated"].to_numpy()
        target = resolve_target(target)
        meta, X = select_target(meta[open_rows].reset_index(drop=True), target, X[open_rows])
        # Tous les positifs, au plus n_neg négatifs annotés (fenêtres écoutées, n° 231).
        y = meta["y"].to_numpy()
        negative = np.flatnonzero(y == 0)
        if len(negative) > n_neg:
            rng = np.random.default_rng(ccfg["seed"])
            drawn = rng.choice(negative, n_neg, replace=False)
            kept = np.sort(np.concatenate([np.flatnonzero(y == 1), drawn]))
            meta, X = meta.iloc[kept].reset_index(drop=True), X[kept]
    else:
        raise ValueError(f"mode inconnu : {mode!r} (c0 ou c1)")

    rec = recordings.loc[meta["recording_id"]]
    mics = rec["point"].to_numpy()
    keys = cluster_flags(cfg)
    flagged = rec["qc_flags"].map(lambda qc: _qc_flagged(qc, keys)).to_numpy()
    assignments = cluster_embeddings(
        X,
        n_components=ccfg["pca_components"],
        min_cluster_size=ccfg["min_cluster_size"],
        min_samples=ccfg["min_samples"],
        seed=ccfg["seed"],
    )
    y = meta["y"].to_numpy() if mode == "c1" else None
    table = cluster_table(assignments, mics, y, flagged)
    if mode == "c1":
        summary = c1_verdict(
            assignments,
            y,
            mics,
            ccfg["c1_min_recall"],
            ccfg["c1_min_enrichment"],
            ccfg["c1_max_ami_mic"],
        )
    else:
        sites = rec["site"].astype(str).to_numpy()
        summary = c0_summary(assignments, mics, sites) | variance_partition(X, sites, mics)
    summary = {"encoder_id": encoder_id, "mode": mode} | summary
    if mode == "c1" and len(TARGET_CODES) > 1:
        summary["target"] = target
    windows = meta[["window_id", "recording_id", "offset_s", "y"]].assign(
        point=mics, cluster=assignments
    )
    return summary, table, windows


PCA_MARKS = (16, 32, 64, 128)  # R18 : nombres de composantes à lire sur la courbe
PCA_KEPT = (80, 90, 95, 99)  # parts de variance gardées : combien de composantes pour chacune


def run_pca_curve(
    con: sqlite3.Connection, encoder_id: str, cfg: dict, n: int | None = None
) -> tuple[dict[str, Any], pd.DataFrame]:
    """Courbe « variance perdue selon le nombre de dimensions » (`cluster.pca_information_curve`)
    sur un échantillon du stock de l'encodeur (`cluster.c0_sample` fenêtres par défaut, les
    fenêtres arrêtées par le seuillage en amont exclues). Renvoie (résumé, courbe)."""
    from kit.heads.cluster import components_for, pca_information_curve

    ccfg = cfg["cluster"]
    store = store_for(cfg, encoder_id)
    meta, X = store.sample(n or ccfg["c0_sample"], seed=ccfg["seed"])
    open_rows = ~gated_mask(meta)
    meta, X = meta[open_rows].reset_index(drop=True), X[open_rows]
    if len(meta) < 2:
        raise ValueError(f"pas assez d'embeddings pour {encoder_id}")
    recordings = recordings_table(con).set_index("recording_id")
    mics = recordings.loc[meta["recording_id"], "point"].to_numpy()
    curve = pca_information_curve(X, mics)
    summary: dict[str, Any] = {
        "encoder_id": encoder_id,
        "n_windows": int(len(meta)),
        "dim": int(X.shape[1]),
        "n_mics": int(len(np.unique(mics.astype(str)))),
        "mic_share": curve.attrs.get("mic_share", float("nan")),
    }
    for column in ("lost_raw", "lost_centred"):
        for kept in PCA_KEPT:
            summary[f"{column}_k{kept}"] = components_for(curve, column, kept)
        for k in PCA_MARKS:
            if k <= len(curve):
                summary[f"{column}_at{k}"] = float(curve[column].iloc[k - 1])
    return summary, curve


def write_pca_curve(cfg: dict, summary: dict[str, Any], curve: pd.DataFrame) -> Path:
    """CSV de la courbe, et PNG si matplotlib est là : % de variance perdue (ordonnée) selon le
    nombre de composantes gardées (abscisse logarithmique), repères aux k de R18 et du
    clustering."""
    reports = config_path(cfg, "reports")
    reports.mkdir(parents=True, exist_ok=True)
    stem = f"acp_{summary['encoder_id']}"
    csv = reports / f"{stem}.csv"
    curve.to_csv(csv, index=False)
    try:
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:  # pragma: no cover - groupe app ou notebook absent
        return csv
    fig, ax = plt.subplots(figsize=(7, 4))
    ax.plot(curve["components"], curve["lost_raw"], label="embeddings tels quels (R18)")
    if "lost_centred" in curve:
        ax.plot(curve["components"], curve["lost_centred"], label="centrés par micro (R19 + R18)")
    marks = [
        k for k in sorted({*PCA_MARKS, int(cfg["cluster"]["pca_components"])}) if k <= len(curve)
    ]
    for k in marks:
        ax.axvline(k, color="grey", linestyle=":", linewidth=0.8)
    for level in (10, 5):
        ax.axhline(level, color="grey", linestyle="--", linewidth=0.6)
    ax.set_xscale("log")
    ax.set_xlim(1, len(curve))
    ticks = sorted({1, 2, 4, 8, *marks, len(curve)})
    ax.set_xticks(ticks, [str(k) for k in ticks], fontsize=8)
    ax.minorticks_off()
    ax.set_yticks(range(0, 101, 10))
    ax.grid(axis="y", color="0.92")
    ax.set_ylim(0, 100)
    ax.set_xlabel("composantes gardées (échelle log. ; pointillés : R18, clustering)")
    ax.set_ylabel("variance perdue (%)")
    ax.set_title(
        f"{summary['encoder_id']} : {summary['n_windows']} fenêtres, {summary['n_mics']} micros, "
        f"dimension {summary['dim']}",
        fontsize=9,
    )
    ax.legend(frameon=False)
    fig.tight_layout()
    fig.savefig(reports / f"{stem}.png", dpi=120)
    plt.close(fig)
    return csv


# --- Jeu gelé (§6) --------------------------------------------------------------------------


def evaluate_frozen(
    con: sqlite3.Connection,
    encoder_id: str,
    cfg: dict,
    version: str = "latest",
    frozen_version: str | None = None,
    target: str | None = None,
    method: str = DEFAULT_HEAD,
    stored: dict | None = None,
) -> dict[str, Any]:
    """Juge la tête d'une cible (`target`, facultative s'il n'y en a qu'une) sur un jeu gelé
    qu'elle n'a jamais vu ; `method` : la tête du registre (logistique par défaut ; F21).

    Refuse une tête entraînée avant le gel (le jeu gelé aurait servi à l'entraîner). Le seuil
    est celui de la tête : on mesure l'outil tel qu'il serait livré. Les enregistrements gelés
    sont écoutés en entier : les fausses alarmes par heure y ont un sens. Intervalles : tirage
    avec remise des points (S5) ; les rappels à précision plancher d'`evaluate` y sont des
    oracles (`recall_source`), le rappel au seuil de la tête ne l'est pas. `stored` : paramètres
    d'une tête à juger telle quelle, d'avant un changement du nombre de cibles
    (`_renamed_adopted`), que `load_head` ne trouve plus.
    """
    if stored is None:
        head, params = load_head(con, encoder_id, version, target, method, cfg=cfg)
    else:
        from kit.heads.registre import load_saved_head

        head, params = load_saved_head(head_path(stored, cfg)), stored
    target = params["target"]
    frozen = frozen_versions(cfg)
    if not frozen:
        raise ValueError("aucun jeu gelé (kit <détecteur> freeze)")
    frozen_version = frozen_version or latest_frozen(frozen)
    if frozen_version not in frozen:
        raise ValueError(f"jeu gelé inconnu : {frozen_version} (existants : {sorted(frozen)})")
    if frozen_version not in params.get("frozen_excluded", []):
        raise ValueError(
            f"la tête {params['version']} a été entraînée avant le gel de {frozen_version} : "
            "réentraîner (kit <détecteur> train) avant de l'évaluer dessus"
        )
    ids = set(frozen[frozen_version]["recording_id"])
    store = store_for(cfg, encoder_id)
    meta, emb = store.load()
    keep = meta["recording_id"].isin(ids).to_numpy()
    if not keep.any():
        raise ValueError(
            f"aucun enregistrement du jeu gelé {frozen_version} encodé par {encoder_id}"
        )
    grid = (
        meta[keep].reset_index(drop=True).assign(dur_s=encoder_params(con, encoder_id)["window_s"])
    )
    data = select_target(training_set(con, grid), target)[0]  # S37, S41
    if data.empty or len(np.unique(target_y(data, target))) < 2:
        which = f" pour la cible {target}" if len(TARGET_CODES) > 1 else ""
        raise ValueError(f"jeu gelé {frozen_version} : labels absents ou d'une seule classe{which}")
    rows = data["row"].to_numpy()
    scores = apply_gate(
        head.decision(emb[keep][rows].astype(np.float32)), ~gated_mask(meta[keep])[rows]
    )
    y = target_y(data, target)
    recordings = data["recording_id"].to_numpy()
    bench = cfg["benchmark"]
    out: dict[str, Any] = {
        "encoder_id": encoder_id,
        "target": target,
        "head_version": params["version"],
        "frozen_version": frozen_version,
        "n_recordings": int(len(set(recordings))),
    }
    for level in ("recording", "window"):  # tirage avec remise des points (S5, n° 139)
        out[level] = evaluate(
            scores,
            y,
            recordings,
            level=level,
            precisions=tuple(bench["precisions"]),
            min_likelihood_ratio=likelihood_ratio_of(cfg),  # S2
            n_boot=bench["n_boot"],
            seed=cfg["head"]["seed"],
            clusters=data["point"].to_numpy(),
            listened=listened_of(data),
        )
    threshold = params["threshold"]
    hours = recordings_table(con).set_index("recording_id").loc[list(set(recordings)), "duration_s"]
    out["threshold"] = threshold
    out["recall_at_threshold"] = float((scores[y == 1] >= threshold).mean())
    out["false_alarms_per_hour"] = false_alarms_per_hour(scores, y, threshold, hours.sum() / 3600)
    strata = {
        "qualité": data["quality"].to_numpy() if "quality" in data else np.full(len(data), None),
        "site": data["site"].to_numpy(),
    }
    out["by_stratum"] = pd.concat(
        [recall_by_group(scores, y, v, threshold).assign(by=k) for k, v in strata.items()],
        ignore_index=True,
    )
    return out


# --- Module de traitement du signal et fusion (§3, DECISIONS n° 94–95) ----------------------------

# Frontière de décision de la tête logistique (classes équilibrées) : sert à compter les
# fenêtres « positives » des descripteurs de persistance, à l'entraînement comme au score.
PERSISTENCE_THRESHOLD = 0.0


def fusion_id(encoder_id: str, head_version: str, target: str | None = None) -> str:
    return f"{encoder_id}:fusion:{head_version}{_target_part(target)}"


def _source_heads(
    con: sqlite3.Connection, sources: list[str], target: str | None, cfg: dict | None = None
) -> dict[str, str | None]:
    """{encodeur : tête en service} de chaque autre source de la fusion (`fusion.sources`),
    celle que `fused_scores` chargera au score (« default ») ; None si la source n'en a pas
    encore. Rangé avec la fusion, vérifié au score (S11 de l'audit de portabilité)."""
    from kit.combination.stacking import _source_kind

    out: dict[str, str | None] = {}
    for source in sources:
        eid = _source_kind(source)[1]
        try:
            params = load_head(con, eid, "default", target, cfg=cfg)[1]
        except ValueError:
            out[eid] = None
            continue
        out[eid] = head_id(eid, params["version"], target)
    return out


def _refuse_stale_tracks(
    con: sqlite3.Connection, cfg: dict, encoder_id: str, sources: list[str]
) -> None:
    """ValueError si le stock de la fusion, ou celui d'une de ses autres sources, a des
    enregistrements encodés sur une autre piste que celle à lire (`pipeline.stale_tracks`), comme
    la chaîne : leurs débuts de notes, calculés sur la piste à lire, ne vont pas avec eux.

    Le stock entier est contrôlé, même avec `--site` ou `--dataset`, et quel que soit
    l'emplacement du traitement du signal (`downstream` compris, qui ne lit pas ces débuts),
    comme la chaîne, qui refuse le stock entier (S59)."""
    from kit.combination.stacking import _source_kind
    from kit.pipeline import stale_text, stale_tracks

    for stock in dict.fromkeys([encoder_id, *(_source_kind(s)[1] for s in sources)]):
        if stale := stale_tracks(con, cfg, stock):
            raise ValueError(stale_text("fusion refusée", stock, stale))


def train_fusion(
    con: sqlite3.Connection,
    encoder_id: str,
    cfg: dict,
    version: str = "default",
    target: str | None = None,
) -> dict[str, Any]:
    """Évalue puis enregistre la fusion (stacking, §3) au-dessus d'une tête enregistrée.

    Méthode (`fusion.method`), emplacement du traitement du signal (`signal_processing.position`) et
    autres sources (`fusion.sources`) viennent de la config (`kit/combination/stacking.py`) :

    1. folds communs par micro : dans chaque fold, une tête entraînée sans le micro donne le
       score hors-fold des fenêtres étiquetées **et** de toutes les fenêtres de leurs
       enregistrements (persistance) ; les autres sources sont calculées de même ;
    2. fusion évaluée hors-fold sur les mêmes folds, comparée à la tête seule (tirage avec
       remise apparié des micros, n° 139 ; X9 du troisième tour de l'audit de portabilité) ;
       seuil de la fusion pris sur ses scores hors-fold ;
    3. fusion finale ajustée sur tout le jeu de développement, enregistrée en JSON.

    Un stock à pistes périmées est refusé avant tout calcul (`_refuse_stale_tracks`).
    """
    from kit.combination.stacking import build_level1, final_model, fused_oof, positions_from

    _, params = load_head(con, encoder_id, version, target, cfg=cfg)
    version, target = params["version"], params["target"]
    bench, head_cfg, fcfg = cfg["benchmark"], cfg["head"], cfg["fusion"]
    method = fcfg.get("method", "logistic")
    position = positions_from(
        cfg.get("signal_processing", {}).get("position", ["parallel", "downstream"])
    )
    sources = list(fcfg.get("sources") or [])
    _refuse_stale_tracks(con, cfg, encoder_id, sources)
    level1 = build_level1(
        con,
        cfg,
        encoder_id,
        sources,
        require_onsets=bool(set(position) & {"upstream", "parallel"}),
        target=target,
    )
    fused, columns = fused_oof(level1, method, position, cfg, sources)
    if len(columns) == 1:
        raise ValueError(
            "rien à fusionner : aucun descripteur du signal (signal_processing.position) ni autre "
            "source (fusion.sources) — la tête seule décide déjà"
        )
    y, recordings, head_oof = level1.y, level1.recordings, level1.head.values
    listened = listened_of(level1.data)  # négatifs écoutés en partie : pas jugés (S4)
    # Seuil de la fusion : la règle de la tête (n° 229), sur les scores hors-fold de la fusion.
    settings = decision_settings(cfg, encoder_id, target=target)
    floor = settings["min_precision"]
    decision = choose_threshold(
        y,
        fused,
        min_precision=floor,
        prevalence=settings["prevalence"],
        min_likelihood_ratio=settings["min_likelihood_ratio"],
        folds=fold_ids(len(y), level1.head.folds),
        units=level1.groups,
        recordings=recordings,
        min_positives=settings["min_positives"],
        n_boot=bench["n_boot"],
        seed=head_cfg["seed"],
    )
    by_unit = _unit_decision(
        con, cfg, encoder_id, level1.data, y, fused, fold_ids(len(y), level1.head.folds),
        level1.groups, settings["min_positives"], target,
    )  # fmt: skip
    if by_unit is not None:
        decision = by_unit[0]
    _name_units(con, decision)
    recall, threshold = decision["recall"], decision["threshold"]
    comparison = {}
    for level in ("recording", "window"):
        for name, values in (("head", head_oof), ("fusion", fused)):
            comparison[f"{name}_{level}"] = evaluate(
                values,
                y,
                recordings,
                level=level,
                precisions=tuple(bench["precisions"]),
                min_likelihood_ratio=likelihood_ratio_of(cfg),  # S2
                n_boot=bench["n_boot"],
                seed=head_cfg["seed"],
                listened=listened,
                clusters=level1.groups,  # X9 : micros entiers (n° 139)
            )
    rec_head = to_recordings(head_oof, y, recordings, listened=listened)
    rec_head = rec_head.set_index("recording_id")
    rec_fused = to_recordings(fused, y, recordings, listened=listened)
    paired = paired_bootstrap(
        rec_fused["y"].to_numpy(),
        rec_fused["score"].to_numpy(),
        rec_head.loc[rec_fused["recording_id"], "score"].to_numpy(),
        cluster_units(rec_fused["recording_id"].to_numpy(), recordings, level1.groups),
        n_boot=bench["n_boot"],
        seed=head_cfg["seed"],
    )

    final = final_model(level1, method, position, cfg, sources)
    model_id = fusion_id(encoder_id, version, target)
    register_model(
        con,
        model_id,
        "fusion",
        encoder_id,
        version,
        {
            "model": final.to_dict(),
            "position": position,
            "sources": sources,
            # Tête en service de chaque autre source (S11) : vérifiée au score.
            "source_heads": _source_heads(con, sources, target, cfg),
            # Rayon des trous de la persistance (S7) : le même au score.
            "gap_radius_s": float(gap_radius_of(cfg, target)),
            "gate": dict(zip(("gates", "combine"), onset_gates(cfg), strict=True)),
            "threshold": threshold,
            "threshold_id": f"{model_id}:{unit_rule(cfg).tag if by_unit else f'p{floor}'}",
            "min_precision": floor,
            "floor": decision["floor"],
            "decision": decision,
            "recall_at_threshold": recall,
            "persistence_threshold": PERSISTENCE_THRESHOLD,
            "head_model_id": head_id(encoder_id, version, target),
            "target": target,
            "frozen_excluded": sorted(frozen_versions(cfg)),
            "test_points_excluded": guard_tag(cfg),
            "ap_recording": {
                "head": comparison["head_recording"]["ap"],
                "fusion": comparison["fusion_recording"]["ap"],
            },
            "trained_at": utc_now(),
        },
    )
    coefficients = (
        dict(zip(columns, final.coef.tolist(), strict=True))
        if final.coef is not None
        else final.weights()
    )
    return {
        "model_id": model_id,
        "method": method,
        "position": position,
        "columns": columns,
        "coefficients": coefficients,
        "weights": final.weights(),
        "threshold": threshold,
        "recall_at_threshold": recall,
        "decision": decision,
        "comparison": comparison,
        "paired": paired,
        "n_with_onsets": level1.n_with_onsets,
        "n_windows": len(y),
    }


def fused_scores(
    con: sqlite3.Connection,
    cfg: dict,
    fusion_params: dict,
    scored: pd.DataFrame,
    window_s: float,
    notes: list[str] | None = None,
    encoder_id: str | None = None,
) -> np.ndarray:
    """Scores de fusion de fenêtres déjà scorées par la tête (recording_id, offset_s, score),
    sur les débuts de notes et le rythme de la cible de la fusion (`target` de ses paramètres ;
    une fusion d'avant les cibles au pluriel n'en a pas : la seule cible). `encoder_id` : le
    stock de la fusion ; seuls les débuts de notes de la piste qu'il a encodée sont lus, comme à
    l'apprentissage (`stacking.build_level1`).

    Une fusion enregistrée avant la fusion à N entrées (clé `weights`) est relue telle quelle.
    Audit de portabilité : la persistance compte les trous au rayon rangé par la fusion (S7 ;
    6 s pour une fusion d'avant) ; une fusion d'une cible qui n'est plus celle du détecteur est
    refusée (S10), comme une autre source dont la tête en service a changé depuis (S11 ; une
    fusion d'avant ce contrôle n'a pas rangé ses têtes : `notes` le dit, comme un rayon des trous
    qui n'est plus celui du détecteur quand la fusion lit `n_gaps`) ; une
    fusion qui lit le rythme (parallel, upstream) dit dans `notes` combien d'enregistrements
    scorés n'ont pas de débuts de notes (S9 : leurs descripteurs sont remplacés par la moyenne
    d'entraînement, et la porte amont les laisse passer)."""
    from kit.combination.fusion import FusionModel, project_scores
    from kit.combination.stacking import signal_features, store_rows, without_gated
    from kit.heads.signal_processing import GAP_RADIUS_S, gate_mask

    stored = fusion_params.get("target")
    if stored is not None and stored not in TARGET_CODES:  # S10
        raise ValueError(
            f"fusion apprise pour la cible {stored}, qui n'est plus une cible du détecteur "
            f"({', '.join(TARGET_CODES)}) : relancer `kit <détecteur> train` puis `fusion`"
        )
    target = resolve_target(stored)
    radius = float(fusion_params.get("gap_radius_s", GAP_RADIUS_S))  # S7
    persistence = recording_persistence(scored, fusion_params["persistence_threshold"], radius)
    learned = (fusion_params.get("model") or {}).get("columns") or []
    now = float(gap_radius_of(cfg, target))
    if notes is not None and "n_gaps" in learned and radius != now:
        notes.append(
            f"la fusion compte les trous (n_gaps) à {radius:g} s, le rayon de son apprentissage ; "
            f"signal_processing.gap_radius_s vaut maintenant {now:g} s : relancer "
            "`kit <détecteur> fusion` pour qu'il serve"
        )
    ids = set(scored["recording_id"])
    onsets = load_onsets(con, ids, target, recording_tracks(con, cfg, ids, encoder_id))  # S60
    if notes is not None and set(fusion_params.get("position", [])) & {"upstream", "parallel"}:
        missing = len(ids - set(onsets))  # S9
        if missing:
            notes.append(
                f"{missing} enregistrements scorés sur {len(ids)} sans débuts de notes de la "
                f"cible {target} : la fusion y remplace le rythme par sa moyenne "
                "d'entraînement (porte amont ouverte) ; lancer `kit <détecteur> onsets` puis "
                "relancer `score --fusion`"
            )
    windows = scored.assign(dur_s=window_s)
    features = signal_features(windows, persistence, onsets, cfg, target)
    if "model" not in fusion_params:  # première version : FusionWeights
        weights = FusionWeights.from_dict(fusion_params["weights"])
        return weights.decision(scored["score"].to_numpy(), features)

    model = FusionModel.from_dict(fusion_params["model"])
    stopped = scored["score"].to_numpy(dtype=float) <= GATED_SCORE
    head = without_gated(scored["score"])
    parts = []
    for column in model.columns:
        if column == "head":
            parts.append(head)
        elif column in features:
            parts.append(features[column].to_numpy(dtype=float))
        elif column.startswith("head:"):
            other = column.split(":", 1)[1]
            other_head, other_params = load_head(con, other, "default", target, cfg=cfg)
            recorded = (fusion_params.get("source_heads") or {}).get(other)
            current = head_id(other, other_params["version"], target)
            if "source_heads" in fusion_params and recorded != current:  # S11
                raise ValueError(
                    f"la fusion {fusion_params.get('head_model_id', '')} a appris la source "
                    f"{other} avec {recorded or 'aucune tête'}, la tête en service est "
                    f"maintenant {current} : relancer `kit <détecteur> fusion`"
                )
            if "source_heads" not in fusion_params and notes is not None:
                notes.append(
                    f"la fusion n'a pas rangé la tête de sa source {other} (apprise avant ce "
                    f"contrôle) : {current} sert, sans savoir si c'est celle de son "
                    "apprentissage ; relancer `kit <détecteur> fusion`"
                )
            meta, emb = store_rows(store_for(cfg, other), set(scored["recording_id"]))
            source = meta.assign(
                score=apply_gate(other_head.decision(emb), ~gated_mask(meta)),
                dur_s=encoder_params(con, other)["window_s"],
            )
            parts.append(without_gated(project_scores(windows, source)))
        else:
            raise ValueError(f"entrée de fusion inconnue : {column}")
    out = model.decision(np.column_stack(parts))
    if "upstream" in fusion_params.get("position", []):
        counts = onset_counts(windows, onsets, tuple(signal_of(cfg, target)["ioi_range_s"]))
        gate = fusion_params.get("gate") or {}
        out = apply_gate(out, gate_mask(counts, gate.get("gates", {}), gate.get("combine", "all")))
    return apply_gate(out, ~stopped)


# --- Jetons pour l'attentive probing (§3) --------------------------------------------------------


TOKEN_PART_WINDOWS = 2000  # fenêtres par fichier de jetons (`TokenStore.write`, B6)


def machine_memory_gb() -> float | None:
    """Mémoire vive du poste en Go (psutil), None s'il manque."""
    try:
        import psutil
    except ImportError:
        return None
    return psutil.virtual_memory().total / 1e9


def token_encoders() -> list[str]:
    """Modèles dont `kit … tokens` sait lire les jetons : perch_v2 (jetons spatiaux) et ceux de
    `bacpipe_encoder.TOKEN_FREQ_BANDS` (D16 de l'audit de portabilité), plus les paquets ONNX
    et les encodeurs esp-aves2 qui en exposent."""
    from kit.embedding.encoders.bacpipe_encoder import TOKEN_FREQ_BANDS

    return ["perch_v2", *TOKEN_FREQ_BANDS]


def compute_tokens(
    con: sqlite3.Connection,
    encoder: Any,
    cfg: dict,
    overlap: float = 0.5,
    gates: Any = None,
    echo: Any = None,
) -> dict[str, Any]:
    """Jetons des fenêtres du benchmark (étiquetées, jeu gelé exclu) pour
    un encodeur déjà passé par `embed` : seules ces fenêtres servent à la sonde attentive.

    Relit l'audio des enregistrements concernés (lecture seule) et repasse ces fenêtres dans
    l'encodeur : c'est un encodage. `encoder` est construit comme pour `embed`
    (`get_encoder(nom, cfg, upstream)`) : son stock est celui de l'encodeur aux mêmes réglages,
    transformations en amont comprises (B7 de l'audit de portabilité), et `gates` (portes
    actives du traitement en amont) y ajoute leur suffixe. Les jetons sont écrits par lots de
    `TOKEN_PART_WINDOWS` fenêtres (B6) ; `echo` (une ligne) annonce avant le calcul les
    fenêtres à faire, la taille sur disque (float16) et la mémoire que tiendra une tête à
    jetons de `heads` et `benchmark` (`attentive.tokens_memory_gb`), et la dit au-delà de la
    mémoire du poste."""
    from kit.core.audio import load_audio
    from kit.embedding.embed import encoder_windows
    from kit.embedding.encoders import stock_id
    from kit.heads.attentive import TokenStore, tokens_memory_gb

    if not encoder.has_tokens:
        raise ValueError(
            f"{encoder.name} n'expose pas de jetons ; encodeurs qui en ont : "
            f"{', '.join(token_encoders())} (bacpipe), et les paquets ONNX ou esp-aves2 qui en "
            "rendent"
        )
    eid = stock_id(encoder, overlap)
    if gates is not None and getattr(gates, "gates", None):
        eid = f"{eid}+{gates.gate_tag()}"
    try:
        data, _ = embedded_training_set(
            con,
            store_for(cfg, eid),
            encoder.window_s,
            exclude_recordings=frozen_recordings(cfg),
            gap_radius_s=gap_radius_of(cfg),
        )
    except ValueError as error:  # B7 : le stock attendu, nommé
        raise ValueError(
            f"{error} : stock {eid} attendu (encodeur {encoder.name}, chevauchement {overlap:g}) ; "
            "l'encoder d'abord avec les mêmes réglages (`kit <détecteur> embed --encoder "
            "<entrée>`, même --upstream et --overlap)"
        ) from error
    store = TokenStore(config_path(cfg, "tokens"), eid)
    done = set(store.window_ids())
    todo = data[~data["window_id"].isin(done)]
    paths = recordings_table(con).set_index("recording_id")["path"]
    report: dict[str, Any] = {"windows": 0, "recordings": 0, "skipped": len(data) - len(todo),
                              "stock": eid, "disk_gb": None, "memory_gb": None,
                              "outside_raw": 0}  # fmt: skip
    if todo.empty:
        return report
    probe = encoder.embed_tokens(
        np.zeros((1, round(encoder.window_s * encoder.sample_rate)), np.float32),
        encoder.sample_rate,
    )
    values = int(np.prod(probe.shape[1:])) if probe is not None else 0
    report["disk_gb"] = len(data) * values * 2 / 1e9
    report["memory_gb"] = tokens_memory_gb(len(data), values)
    if echo is not None:
        ram = machine_memory_gb()
        beyond = (
            f", plus que la mémoire de ce poste ({ram:.1f} Go) : les têtes à jetons ne "
            "tiendront pas"
            if ram is not None and report["memory_gb"] > ram
            else ""
        )
        echo(
            f"jetons de {eid} : {len(todo)} fenêtres à calculer ({len(data)} au total, "
            f"{' × '.join(map(str, probe.shape[1:]))} valeurs chacune) : ≈ "
            f"{report['disk_gb']:.2f} Go sur disque (float16) ; une tête à jetons de heads "
            f"ou benchmark tiendra ≈ {report['memory_gb']:.2f} Go en mémoire (fold "
            f"d'apprentissage en float32){beyond}"
        )
    # X50 : cherchés comme `embed` les trouve (`RecordingFinder`) ; tous vérifiés avant le
    # calcul, les têtes à jetons demandant toutes les fenêtres.
    raw, renamed = config_path(cfg, "raw"), cfg["audio"].get("renamed")
    find = RecordingFinder(raw, renamed, inventory_audio(con))
    files = {rid: find(paths[rid]) for rid in todo["recording_id"].unique()}
    check_present(files.values(), raw, "Aucun jeton calculé")
    report["outside_raw"] = find.outside
    mode = model_params(con, eid).get("resample", "window")  # comme les embeddings du stock
    # S60 : la piste que le stock a encodée pour chaque enregistrement
    tracks = recording_tracks(con, cfg, set(todo["recording_id"]), eid)
    ids: list[str] = []
    batch: list[np.ndarray] = []
    for rid, group in todo.groupby("recording_id"):
        wav, sr = load_audio(files[rid], track_value(tracks[rid]))
        windows = [(o, encoder.window_s) for o in group["offset_s"]]
        batch.append(encoder.embed_tokens(*encoder_windows(encoder, wav, sr, windows, mode)))
        ids += group["window_id"].tolist()
        if len(ids) >= TOKEN_PART_WINDOWS:
            store.write(ids, np.concatenate(batch))
            ids, batch = [], []
        report["windows"] += len(group)
        report["recordings"] += 1
    if ids:
        store.write(ids, np.concatenate(batch))
    return report


# --- Réentraînement sans intervention et adoption (§4, jalon M5) --------------------------------

# Tête adoptée = celle que `kit … score` utilise par défaut. Une tête entraînée n'est adoptée
# qu'après avoir été jugée sur le jeu gelé : une tête plus récente n'est pas forcément
# meilleure (labels ajoutés bruités, tour d'annotation déséquilibré). Détecteur à plusieurs
# cibles : une adoption par cible (F27 de l'audit de portabilité), la cible dans la ligne
# d'adoption ; une ligne sans cible (une seule cible, ou d'avant F27) vaut pour toutes les
# cibles dont sa version a une tête.


def _adoptions(
    con: sqlite3.Connection, encoder_id: str, method: str = DEFAULT_HEAD
) -> list[tuple[str, dict]]:
    """[(version, paramètres)] des lignes d'adoption de la méthode, la dernière d'abord ; une
    ligne sans méthode est celle de la logistique (F21)."""
    rows = [
        (version, json.loads(params or "{}"))
        for version, params in con.execute(
            "SELECT version, params_json FROM models WHERE kind = 'adoption' AND name = ? "
            "ORDER BY rowid DESC",
            (encoder_id,),
        )
    ]
    return [(v, p) for v, p in rows if p.get("method", DEFAULT_HEAD) == method]


def adopted_version(
    con: sqlite3.Connection,
    encoder_id: str,
    target: str | None = None,
    method: str = DEFAULT_HEAD,
) -> str | None:
    """Version de la tête adoptée en dernier pour cet encodeur, ou None. Avec `target` : pour
    cette cible, la dernière ligne d'adoption qui la nomme, ou n'en nomme aucune, et dont la
    version a une tête de la cible (une cible ajoutée depuis n'hérite pas de l'adoption des
    autres : B13, S35 ; une tête d'avant un changement du nombre de cibles ne sert plus :
    `_renamed_heads`). `method` : la tête du registre (F21 de l'audit de portabilité)."""
    rows = _adoptions(con, encoder_id, method)
    if target is None:
        return rows[0][0] if rows else None
    target = resolve_target(target)
    for version, params in rows:
        mine = head_id(encoder_id, version, target, method)
        if params.get("target") in (None, target) and _has_head(con, mine):
            return version
    return None


def adopt_head(
    con: sqlite3.Connection,
    encoder_id: str,
    version: str,
    reason: str,
    evidence: dict,
    target: str | None = None,
    method: str = DEFAULT_HEAD,
    cfg: dict | None = None,
) -> str:
    """Inscrit l'adoption d'une version de tête (historique gardé : une ligne par adoption) :
    pour la cible `target` seule (F27), ou, sans `target`, toutes cibles ensemble (la tête de
    chacune doit alors exister). `method` : la tête du registre adoptée (F21), rangée dans la
    ligne hors logistique."""
    if target is None:
        for code in TARGET_CODES:
            load_head(con, encoder_id, version, code, method, cfg=cfg)
    else:
        target = resolve_target(target)
        load_head(con, encoder_id, version, target, method, cfg=cfg)
    n = con.execute(
        "SELECT COUNT(*) FROM models WHERE kind = 'adoption' AND name = ?", (encoder_id,)
    ).fetchone()[0]
    model_id = f"{encoder_id}:adoption:{n + 1}"
    register_model(
        con,
        model_id,
        "adoption",
        encoder_id,
        version,
        {
            "head_version": version,
            "reason": reason,
            "adopted_at": utc_now(),
            **({} if target is None else {"target": target}),
            **({} if method == DEFAULT_HEAD else {"method": method}),
            **evidence,
        },
    )
    return model_id


def _frozen_summary(result: dict[str, Any]) -> dict[str, Any]:
    rec = result["recording"]
    return {
        "head_version": result["head_version"],
        "ap_recording": rec["ap"],
        "ap_lo": rec["ap_lo"],
        "ap_hi": rec["ap_hi"],
        "recall_at_threshold": result["recall_at_threshold"],
        "false_alarms_per_hour": result["false_alarms_per_hour"],
        "n_recordings": result["n_recordings"],
    }


def frozen_judgeable(
    con: sqlite3.Connection, encoder_id: str, cfg: dict, frozen_version: str
) -> dict[str, str | None]:
    """{cible : None si le jeu gelé `frozen_version` peut la juger, sinon pourquoi} : il faut
    des fenêtres encodées par `encoder_id` et, pour la cible, des positifs et des négatifs
    (comme `evaluate_frozen`, sans tête ni embeddings). B14 de l'audit de portabilité : un jeu
    gelé tiré quand une seule cible avait des positifs ne juge pas les autres."""
    frozen = frozen_versions(cfg)
    if frozen_version not in frozen:
        raise ValueError(f"jeu gelé inconnu : {frozen_version} (existants : {sorted(frozen)})")
    ids = set(frozen[frozen_version]["recording_id"])
    _, meta = store_for(cfg, encoder_id).load_meta()
    grid = meta[meta["recording_id"].isin(ids)].reset_index(drop=True)
    if grid.empty:
        reason = f"aucun enregistrement du jeu gelé {frozen_version} encodé par {encoder_id}"
        return dict.fromkeys(TARGET_CODES, reason)
    window_s = encoder_params(con, encoder_id)["window_s"]
    data = training_set(con, grid.assign(dur_s=window_s))
    out: dict[str, str | None] = {}
    for target in TARGET_CODES:
        mine = select_target(data, target)[0] if not data.empty else data  # S37, S41
        y = target_y(mine, target) if not mine.empty else np.zeros(0, dtype=int)
        n_pos, n_neg = int(y.sum()), int(len(y) - y.sum())
        which = f" de la cible {target}" if len(TARGET_CODES) > 1 else ""
        out[target] = (
            None
            if n_pos and n_neg
            else f"jeu gelé {frozen_version} : {n_pos} fenêtres positives et {n_neg} négatives"
            f"{which} (labels absents ou d'une seule classe) ; geler des enregistrements où "
            "elle est annotée (`kit <détecteur> freeze`, nouvelle version) pour la juger"
        )
    return out


def retrain(
    con: sqlite3.Connection,
    encoder_id: str,
    cfg: dict,
    frozen_version: str | None = None,
    tolerance: float | None = None,
    force: bool = False,
    methods: list[str] | None = None,
) -> dict[str, Any]:
    """Réentraîne les têtes et ne les adopte que si elles ne sont pas moins bonnes (ONF, §4) :
    une version de tête, une tête et une adoption par cible et par méthode.

    `methods` : têtes du registre réentraînées, jugées et adoptées chacune pour elle-même
    (défaut : les déployables de `pipeline.score_heads` ; la logistique toujours, en premier ;
    F21 de l'audit de portabilité : une forêt ajoutée à `score_heads` n'était ni réentraînée
    ni jugée, et « default » prenait sa version la plus récente). Les autres que la logistique
    sont rendues dans `methods` = {méthode : {targets, new, previous, adopted}}.

    1. drapeaux posés à l'écoute recalculés (labels ajoutés depuis le dernier passage) ;
    2. jeu gelé vérifié cible par cible (`frozen_judgeable`) : s'il n'en juge aucune, refus
       avant tout entraînement, sauf `force` (B14) ;
    3. nouvelle tête sur tous les labels hors jeu gelé, seuil calibré hors-fold
       (`train_and_register` ; une cible qui ne peut pas être apprise est sautée) ;
    4. pour chaque cible, nouvelle tête et tête adoptée de la cible jugées sur le même jeu
       gelé, à leur seuil ; une cible que le jeu gelé ne juge pas est « non jugée » ;
    5. adoption, cible par cible (F27), si l'AP (niveau enregistrement) et le rappel au seuil
       de la nouvelle tête ne sont pas inférieurs de plus de `tolerance` à ceux de la tête
       adoptée. Sinon la tête adoptée reste en service ; la nouvelle reste en base, jamais
       effacée.

    Sans jeu gelé, ou pour une cible non jugée, rien ne permet de juger : pas d'adoption, sauf
    `force`. Une tête adoptée entraînée avant le gel, ou absente (cible ajoutée depuis : S35),
    ne peut pas être jugée : la nouvelle est alors adoptée, et les autres cibles sont comparées.
    Une tête adoptée avant un changement du nombre de cibles ne peut plus scorer, même quand la
    nouvelle n'est pas adoptée : le verdict dit alors ce que prend `score` (`_unserved`).

    Une seule cible : le résultat d'avant (`new`, `previous` : résumés ; `adopted`, `reason`).
    Plusieurs : `new` et `previous` par cible, `targets` = {cible : {previous_version,
    adopted, reason[, adoption_id]}}, `adopted` vrai si une cible l'est. `notes`, s'il y en a :
    cibles peut-être ajoutées après des écoutes (`dataset.unsearched_notes`).
    """
    tolerance = cfg["retrain"]["tolerance"] if tolerance is None else tolerance
    single = len(TARGET_CODES) == 1
    apply_annotation_flags(con)
    frozen = frozen_versions(cfg)
    judgeable: dict[str, str | None] = {}
    if frozen:
        frozen_version = frozen_version or latest_frozen(frozen)
        judgeable = frozen_judgeable(con, encoder_id, cfg, frozen_version)
        if all(judgeable.values()) and not force:
            raise ValueError(
                "aucune cible jugeable sur le jeu gelé, rien n'est entraîné : "
                + " ; ".join(dict.fromkeys(str(r) for r in judgeable.values()))
            )
    if methods is None:  # F21 : les têtes qui scorent (pipeline.score_heads), logistique en tête
        from kit.pipeline import deployable_heads

        listed = list((cfg.get("pipeline") or {}).get("score_heads") or [DEFAULT_HEAD])
        methods = deployable_heads(listed)[0]
    methods = list(dict.fromkeys([DEFAULT_HEAD, *(methods or [])]))
    previous = {
        t: adopted_version(con, encoder_id, t)
        or (_renamed_adopted(con, encoder_id, t) or (None,))[0]
        for t in TARGET_CODES
    }
    trained = train_and_register(con, encoder_id, cfg, methods=methods)
    new_version = trained.version
    out: dict[str, Any] = {
        "encoder_id": encoder_id,
        "new_version": new_version,
        "previous_version": previous[TARGET_CODES[0]] if single else previous,
        "tolerance": tolerance,
        "train_metrics": trained.metrics,
    }
    if notes := unsearched_notes(con):
        out["notes"] = notes

    def judged(method: str) -> tuple[dict, dict, dict, dict]:
        """(verdicts, nouvelles, adoptées, non jugées) des cibles pour une méthode, adoptions
        inscrites."""
        before = {t: adopted_version(con, encoder_id, t, method) for t in TARGET_CODES}
        # Tête adoptée d'avant un changement du nombre de cibles : elle ne score plus, mais la
        # nouvelle lui est comparée (avant : « nouvelle cible, non comparée », et adoptée).
        renamed = {t: _renamed_adopted(con, encoder_id, t, method) for t in TARGET_CODES
                   if before[t] is None}  # fmt: skip

        def judge(version: str, target: str, stored: dict | None = None) -> dict:
            # La logistique : l'appel d'avant F21, sans `method`.
            extra: dict[str, Any] = {} if method == DEFAULT_HEAD else {"method": method}
            if stored is not None:
                extra["stored"] = stored
            return _frozen_summary(
                evaluate_frozen(con, encoder_id, cfg, version, frozen_version, target, **extra)
            )

        news: dict[str, dict] = {}
        olds: dict[str, dict] = {}
        not_judged: dict[str, str] = {}
        verdicts: dict[str, dict[str, Any]] = {}
        for t in TARGET_CODES:
            version, stored = renamed.get(t) or (before[t], None)
            verdict: dict[str, Any] = {"previous_version": version}
            verdicts[t] = verdict
            if t in trained.skipped:
                verdict |= {"adopted": False, "reason": f"non entraînée ({trained.skipped[t]})"}
                continue
            if not frozen:
                verdict |= {
                    "adopted": force,
                    "reason": "aucun jeu gelé : la nouvelle tête n'a pas pu être jugée",
                    "how": "forcée, sans jeu gelé",
                }
                continue
            if judgeable.get(t):
                verdict |= {
                    "adopted": force,
                    "reason": f"non jugée : {judgeable[t]}"
                    + (" ; adoption forcée" if force else ""),
                }
                continue
            news[t] = judge(new_version, t)
            if version is not None:
                try:  # tête adoptée entraînée avant le gel : pas jugeable dessus
                    olds[t] = judge(version, t, stored)
                except ValueError as exc:
                    not_judged[t] = str(exc)
            if t not in olds:
                # Tête jamais adoptée, d'aujourd'hui ou d'avant un changement du nombre de cibles :
                # la cible n'est pas nouvelle (cas de Blanci : une tête, aucune adoption).
                older = _renamed_heads(con, encoder_id, t, method) if version is None else []
                earlier = (
                    _earlier_head(con, encoder_id, t, new_version, method)
                    if version is None and not single
                    else None
                )
                if earlier:
                    reason = f"non comparée : sa tête {earlier} n'avait pas été adoptée"
                elif older:
                    reason = (
                        f"non comparée : sa tête {older[0][0]}, d'avant le changement du nombre "
                        "de cibles, n'avait pas été adoptée"
                    )
                elif version is None and not single:
                    reason = "nouvelle cible, non comparée : aucune tête adoptée pour elle"
                else:
                    reason = "aucune tête adoptée jugeable sur ce jeu gelé"
                verdict |= {"adopted": True, "reason": reason}
                continue
            worse = [
                key
                for key in ("ap_recording", "recall_at_threshold")
                if news[t][key] < olds[t][key] - tolerance
            ]
            verdict |= {
                "adopted": not worse or force,
                "reason": (
                    f"pas moins bonne que {version} (tolérance {tolerance})"
                    if not worse
                    else f"moins bonne que {version} sur {', '.join(worse)}"
                    + (" ; adoption forcée" if force else "")
                ),
            }
        for t, verdict in verdicts.items():
            if renamed.get(t) and not verdict["adopted"]:
                verdict["reason"] += _unserved(con, encoder_id, t, method, renamed[t][0])
            if verdict["adopted"]:
                evidence = (
                    {"frozen_new": news.get(t), "frozen_previous": olds.get(t)} if frozen else {}
                )
                verdict["adoption_id"] = adopt_head(
                    con,
                    encoder_id,
                    new_version,
                    verdict.pop("how", verdict["reason"]),
                    evidence,
                    target=None if single else t,
                    method=method,
                    cfg=cfg,
                )
            verdict.pop("how", None)
        return verdicts, news, olds, not_judged

    # Les autres têtes d'abord : l'adoption de la logistique décide de leur version par défaut
    # tant qu'elles n'ont pas la leur (`load_head`).
    others = {}
    for method in methods[1:]:  # F21 : chaque tête de score_heads jugée et adoptée à part
        verdicts, news, olds, _ = judged(method)
        others[method] = {
            "targets": verdicts,
            "new": news,
            "previous": olds or None,
            "adopted": any(v["adopted"] for v in verdicts.values()),
        }
    if others:
        out["methods"] = others
    verdicts, news, olds, not_judged = judged(DEFAULT_HEAD)
    if single:
        verdict = verdicts[TARGET_CODES[0]]
        out["new"] = news.get(TARGET_CODES[0])
        out["previous"] = olds.get(TARGET_CODES[0])
        out["adopted"], out["reason"] = verdict["adopted"], verdict["reason"]
        if "adoption_id" in verdict:
            out["adoption_id"] = verdict["adoption_id"]
        if not_judged:
            out["previous_not_judged"] = next(iter(not_judged.values()))
        return out
    out["new"], out["previous"] = news, (olds or None)
    out["targets"] = verdicts
    out["adopted"] = any(v["adopted"] for v in verdicts.values())
    out["reason"] = " ; ".join(
        f"{t} {'adoptée' if v['adopted'] else 'non adoptée'} ({v['reason']})"
        for t, v in verdicts.items()
    )
    if not_judged:
        out["previous_not_judged"] = " ; ".join(f"{t} : {m}" for t, m in not_judged.items())
    return out


# --- Courbes d'activité (§6 niveau 3, jalon M4) ---------------------------------------------------


def activity_curves(
    con: sqlite3.Connection,
    encoder_id: str,
    cfg: dict,
    version: str = "default",
    fusion: bool = False,
    dataset: str | None = None,
    by: str = "site",
    reference: dict[str, pd.DataFrame] | None = None,
    include_suspect: bool = False,
    target: str | None = None,
    method: str = DEFAULT_HEAD,
    exclude_learned: bool = False,
) -> dict[str, Any]:
    """Courbes journalières et saisonnières des décisions de la tête d'une cible (`target`,
    facultative s'il n'y en a qu'une), ou de sa fusion, confrontées aux patrons publiés
    (`activity.reference`, facultative et partielle : seul ce qu'elle donne est jugé, `notes`
    dit le reste) et, si fournies, à des courbes de référence numérisées (`reference` :
    {"hour": ..., "month": ...}). `method` : la tête du registre dont on lit les décisions
    (`kit … score --method`), sous son propre seuil ; la logistique par défaut, seule à avoir
    une fusion. Rend aussi `stem` (nom des sorties, `activity_stem` : la méthode y entre hors
    logistique), `description` et `min_correlation` (seuil d'alerte des corrélations à la
    référence, celui de la cible : bloc `ecologie` de `cibles.yaml`, S44).

    Décisions sans heure de début (clips non datés) : écartées des courbes, comptées dans
    `undated` (et `dated`), dans `notes` et, par groupe, dans la colonne `undated` des contrôles
    (un groupe sans aucune décision datée y garde sa ligne). Aucune décision datée, ou des
    décisions sans heure et moins de `activity.min_dated` datées (20 par défaut) :
    `ActivityUnavailable`, rien n'est tracé ; un corpus tout daté, même petit, l'est comme avant.
    Heure locale : décalage du site de chaque jeu (`core.heures.utc_offsets`).

    Audit de portabilité : les décisions sur des enregistrements annotés, appris par la tête
    (`learned_recordings`), sont comptées dans `notes` et `learned`, et écartées avec
    `exclude_learned` (S108) ; avec `fusion`, `stem` et `description` le disent (S109)."""
    if fusion and method != DEFAULT_HEAD:
        raise ValueError(
            f"--fusion : la fusion est enregistrée pour la logistique seulement, pas pour {method}"
        )
    _, params = load_head(con, encoder_id, version, target, method, cfg=cfg)
    version, target = params["version"], params["target"]
    cfg = config_for(cfg, target)  # activité de référence de la cible (S44)
    tid = params["threshold_id"]
    score_model, threshold = head_id(encoder_id, version, target, method), params.get("threshold")
    if fusion:
        fid = fusion_id(encoder_id, version, target)
        fusion_params = model_params(con, fid, kind="fusion")
        tid = fusion_params["threshold_id"]
        score_model, threshold = fid, fusion_params.get("threshold")
    detections = detections_table(
        con,
        encoder_id,
        version,
        tid,
        cfg["recorder"]["filename_utc_offset_h"],
        dataset=dataset,
        include_suspect=include_suspect,
        dataset_offsets=dataset_offsets(cfg),
        keep_undated=True,
    )
    learned = detections["recording_id"].isin(learned_recordings(con, cfg, [tid]))  # S108
    n_learned, n_decided = int(learned.sum()), len(detections)
    if exclude_learned:
        detections = detections[~learned.to_numpy()]
        if detections.empty:
            raise ActivityUnavailable(
                f"les {n_decided} décisions portent toutes sur des enregistrements annotés, "
                "appris par la tête : rien à tracer sans eux"
            )
    # S88 : un enregistrement plus long que activity.split_s (1 h) compte par tranches datées
    split_s = float((cfg.get("activity") or {}).get("split_s", SPLIT_S) or 0)
    split_s = split_s if threshold is not None else 0.0  # seuil inconnu : pas de tranches
    detections, n_split = hourly_detections(
        con,
        detections,
        score_model,
        threshold,
        cfg["recorder"]["filename_utc_offset_h"],
        dataset_offsets(cfg),
        split_s,
    )
    dated = detections["hour"].notna()
    undated = detections[~dated]
    detections = detections[dated].astype({"hour": int})
    minimum = int((cfg.get("activity") or {}).get("min_dated", MIN_DATED) or 0)
    if detections.empty or (len(undated) and len(detections) < minimum):
        raise ActivityUnavailable(
            f"{len(undated)} décisions sur {len(dated)} sans heure de début (enregistrements non "
            f"datés) : {len(detections)} datées, moins que activity.min_dated ({minimum}) ; "
            "pas de courbes d'activité"
        )
    diel = diel_index(detections, by)
    seasonal = daily_probability(detections, by)
    published = (cfg.get("activity") or {}).get("reference")
    checks = reference_checks(diel, seasonal, published, by)
    per_group = undated.groupby(by).size()
    alone = sorted(set(per_group.index) - set(checks[by]))  # groupes sans décision datée
    if alone:
        checks = pd.concat([checks, pd.DataFrame({by: alone, "recordings": 0})], ignore_index=True)
    checks = checks.assign(undated=checks[by].map(per_group).fillna(0).astype(int))
    notes = reference_notes(published)
    if n_split:
        notes.append(
            f"{n_split} enregistrements de plus de {split_s:g} s découpés en tranches de "
            f"{split_s:g} s (activity.split_s), chacune datée à son début et détectée si une de "
            "ses fenêtres dépasse le seuil : l'unité des courbes est alors la tranche, pas "
            "l'enregistrement"
        )
    if len(undated):
        notes.append(
            f"{len(undated)} décisions sur {len(dated)} sans heure de début (enregistrements non "
            "datés) : écartées des courbes, comptées par groupe dans la colonne `undated` des "
            "contrôles"
        )
    if n_learned:  # S108
        notes.append(
            f"{n_learned} décisions sur {n_decided} portent sur des enregistrements annotés, "
            "appris par la tête : "
            + (
                "écartées des courbes (--sans-annotes)"
                if exclude_learned
                else "les courbes redisent en partie l'annotation (--sans-annotes pour les écarter)"
            )
        )
    correlations = None
    if reference:
        parts = [
            curve_correlation(diel, reference["hour"], "hour", "index", by)
            if "hour" in reference
            else None,
            curve_correlation(seasonal, reference["month"], "month", "probability", by)
            if "month" in reference
            else None,
        ]
        correlations = pd.concat([p for p in parts if p is not None], ignore_index=True)
    head = "fusion" if fusion else "tête" if method == DEFAULT_HEAD else f"tête {method}"  # S109
    if len(TARGET_CODES) > 1:  # F29 : colonne `target` en dernier dans les CSV d'activité
        diel, seasonal, checks = (f.assign(target=target) for f in (diel, seasonal, checks))
    return {
        "encoder_id": encoder_id,
        "target": target,
        "head_version": version,
        "method": method,
        "threshold_id": tid,
        "detections": detections,
        "diel": diel,
        "seasonal": seasonal,
        "checks": checks,
        "correlations": correlations,
        "notes": notes,
        "min_correlation": float((cfg.get("activity") or {}).get("min_correlation", 0.5)),
        "dated": int(len(detections)),
        "undated": int(len(undated)),
        "learned": n_learned,
        "stem": activity_stem(
            encoder_id, version, target, dataset, method, several_targets=len(TARGET_CODES) > 1,
            fusion=fusion,
        ),  # fmt: skip
        "description": f"{encoder_id} {head} {version}"
        + (f", cible {target}" if len(TARGET_CODES) > 1 else "")  # F29
        + (f", jeu {dataset}" if dataset else ""),
    }


# --- Module de traitement du signal en amont : banc d'essai des portes (DECISIONS n° 90, 103) -----


def window_gate_values(
    con: sqlite3.Connection, cfg: dict, windows: pd.DataFrame, target: str | None = None
) -> pd.DataFrame:
    """Valeurs des portes (`signal_processing.GATES`) de chaque fenêtre (window_id, recording_id,
    offset_s, dur_s), selon les réglages du signal d'une cible (`target`, facultative s'il n'y
    en a qu'une) : énergie et contraste calculés sur l'audio (lecture seule), gardés en cache
    dans `paths.reports/upstream/gate_values.parquet` (`gate_values_<cible>.parquet` s'il y a
    plusieurs cibles) ; notes et rythme recomptés sur les débuts de notes rangés de
    l'enregistrement pour cette cible quand ils existent (les mêmes qu'à l'encodage et dans la
    fusion), sinon détectés dans la fenêtre."""
    from kit.heads.baselines import TRACK, read_windows
    from kit.heads.signal_processing import GATES, ONSET_GATES, gate_values

    target = resolve_target(target)
    signal = signal_of(cfg, target)
    cache_name = f"gate_values{_target_part(target, '_')}.parquet"
    cache_path = config_path(cfg, "reports") / "upstream" / cache_name
    cache = pd.read_parquet(cache_path) if cache_path.exists() else pd.DataFrame()
    # S8 : empreinte des réglages du signal de la cible (bande, flancs, durée des notes…) ; une
    # valeur calculée sous d'autres réglages, ou sans empreinte (cache d'avant), est refaite.
    signature = hashlib.sha1(
        json.dumps(signal, sort_keys=True, default=str).encode("utf-8")
    ).hexdigest()[:12]
    if len(cache):
        cache = cache[cache["signal"] == signature] if "signal" in cache else cache.iloc[0:0]
    # S60, F60 : chaque fenêtre lue sur la piste de son enregistrement (`recording_tracks`,
    # lue comme l'encodeur) ; une valeur du cache calculée sur une autre piste est refaite (le
    # cache d'avant, sans piste, valait pour `audio.channel`).
    tracks = recording_tracks(con, cfg, set(windows["recording_id"]))
    if len(cache):
        if TRACK not in cache:
            cache = cache.assign(track=str(cfg["audio"]["channel"]))
        rid_of = windows.drop_duplicates("window_id").set_index("window_id")["recording_id"]
        wanted = cache["window_id"].map(rid_of).map(tracks)
        cache = cache[wanted.isna() | (cache[TRACK].astype(str) == wanted.astype(str))]
    known = set(cache["window_id"]) if len(cache) else set()
    todo = windows[~windows["window_id"].isin(known)].drop_duplicates("window_id")
    if len(todo):
        todo = (
            todo.drop(columns=[c for c in ("path", TRACK) if c in todo])
            .merge(recordings_table(con)[["recording_id", "path"]], on="recording_id", how="left")
            .reset_index(drop=True)
            .assign(track=lambda t: t["recording_id"].map(tracks))
        )
        values = np.full((len(todo), len(GATES)), np.nan)
        raw, renamed = config_path(cfg, "raw"), cfg["audio"].get("renamed")
        audio = read_windows(todo, raw, (TRACK,), renamed, inventory_audio(con))
        for i, wavs, sr in audio:
            values[i] = gate_values(wavs[TRACK][None, :], sr, signal).iloc[0].to_numpy()
        fresh = pd.DataFrame(values, columns=list(GATES)).assign(
            window_id=todo["window_id"], track=todo["track"], signal=signature
        )
        cache = pd.concat([cache, fresh], ignore_index=True) if len(cache) else fresh
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        cache.to_parquet(cache_path, index=False)
    table = cache.drop_duplicates("window_id", keep="last").set_index("window_id")
    values = table.reindex(windows["window_id"])[list(GATES)].set_axis(windows.index)
    onsets = load_onsets(con, set(windows["recording_id"]), target, tracks)
    if onsets:
        counts = onset_counts(windows, onsets, tuple(signal["ioi_range_s"]))
        known = counts["notes"].notna()
        values.loc[known, list(ONSET_GATES)] = counts.loc[known].to_numpy()
    return values


def upstream_bench(
    con: sqlite3.Connection,
    cfg: dict,
    encoder_id: str | None = None,
    upstream: Any = None,
    target: str | None = None,
) -> dict[str, pd.DataFrame]:
    """Banc d'essai des portes du traitement du signal en amont (seuillage spectral et rythme),
    pour une cible du détecteur (`target`, facultative s'il n'y en a qu'une) : ses réglages du
    signal, ses débuts de notes, ses positifs (un contre les autres, `dataset.target_y`).

    - `sweep` : pour chaque porte et chaque seuil de `signal_processing.GATE_GRIDS`, négatifs
      arrêtés (calcul économisé) et positifs perdus (rappel plafond, en enregistrements). Sans
      encodeur, sur les fenêtres des baselines (3 s) ; avec `encoder_id`, sur celles de son
      stock, et l'AP (enregistrements) des scores logistiques hors-fold après la porte
      (approximation : la tête n'est pas réentraînée sans les fenêtres arrêtées) ;
    - `comparison` (avec encodeur et portes actives dans `upstream`) : la combinaison
      configurée, cette fois fidèle (tête réentraînée sans les fenêtres arrêtées, fold par
      fold), contre l'absence de porte, par tirage avec remise apparié des micros (n° 139 ;
      X9 du troisième tour de l'audit de portabilité : des enregistrements avant). La porte y
      est celle du stock : à plusieurs cibles, une fenêtre passe dès qu'elle passe pour une
      des cibles de `upstream.signals`, jugée avec les réglages de chacune, comme à
      l'encodage (`embed`, X8) ; le balayage `sweep`, lui, juge chaque porte avec les seuls
      réglages de `target`.

    `sweep.attrs` porte `note_max_s` et `window_s` : le rapport de `kit … upstream-bench` en
    tire l'hypothèse « note brève » des portes en bande (S6 de l'audit de portabilité).
    """
    from kit.heads.baselines import evaluation_windows
    from kit.heads.signal_processing import gate_mask, gate_sweep

    bench, head_cfg = cfg["benchmark"], cfg["head"]
    X = None
    if encoder_id is None:
        data = evaluation_windows(con, cfg)
    else:
        params = encoder_params(con, encoder_id)
        data, X = embedded_training_set(
            con,
            store_for(cfg, encoder_id),
            params["window_s"],
            exclude_recordings=frozen_recordings(cfg),
            gap_radius_s=gap_radius_of(cfg),
        )
        data = data.assign(dur_s=params["window_s"])
    target = resolve_target(target)
    data, X = select_target(data, target, X)  # S37, S41 : fenêtres qui jugent la cible
    values = window_gate_values(con, cfg, data, target)
    y = target_y(data, target)
    recordings = data["recording_id"].to_numpy()
    listened = listened_of(data)  # négatifs écoutés en partie : pas jugés (S4)
    sweep = gate_sweep(values, y, recordings)
    # Hypothèse « note brève » des portes en bande, écrite dans le rapport (S6, relecture du
    # lot 10 : le même pic contre la médiane de la fenêtre que les baselines).
    sweep.attrs["note_max_s"] = float(signal_of(cfg, target)["note_max_s"])
    sweep.attrs["window_s"] = float(data["dur_s"].median()) if len(data) else None
    out: dict[str, pd.DataFrame] = {"sweep": sweep}
    if X is None:
        return out

    common = {
        "n_splits": head_cfg["n_splits"],
        "method": "logistic",
        "C_grid": head_cfg["C_grid"],
        "seed": head_cfg["seed"],
        "assignment": folds_for(con, cfg),
    }
    groups = data["point"].to_numpy()
    reference = oof_scores(X, y, groups, gated=data["gated"].to_numpy(), **common).values
    ap_ref = evaluate(reference, y, recordings, "recording", n_boot=0, listened=listened)["ap"]
    sweep["ap_recording"] = [
        evaluate(
            apply_gate(reference, gate_mask(values, {row.gate: row.threshold})),
            y,
            recordings,
            "recording",
            n_boot=0,
            listened=listened,
        )["ap"]
        for row in sweep.itertuples()
    ]
    sweep["ap_reference"] = ap_ref
    if upstream is not None and upstream.gates:
        # X8 : la porte du stock, une cible suffit (`embed`), pas celle de la seule cible jugée
        passed = np.zeros(len(data), dtype=bool)
        for code in upstream.signals or [target]:
            judged = values if code == target else window_gate_values(con, cfg, data, code)
            passed |= upstream.passes(judged)
        gated = oof_scores(X, y, groups, gated=data["gated"].to_numpy() | ~passed, **common)
        labels, a, b, units = _recording_pair(gated.values, reference, y, recordings, listened)
        paired = paired_bootstrap(
            labels,
            a,
            b,
            cluster_units(units, recordings, groups),  # X9 : micros entiers (n° 139)
            n_boot=bench["n_boot"],
            seed=head_cfg["seed"],
        )
        out["comparison"] = pd.DataFrame(
            [
                {
                    "gates": upstream.gate_tag(),
                    "neg_stopped": float((~passed[y == 0]).mean()),
                    "pos_windows_lost": int(((y == 1) & ~passed).sum()),
                    "ap_gated": evaluate(
                        gated.values, y, recordings, "recording", n_boot=0, listened=listened
                    )["ap"],
                    "ap_reference": ap_ref,
                    **paired,
                }
            ]
        )
    return out


def _recording_pair(
    a: np.ndarray,
    b: np.ndarray,
    y: np.ndarray,
    recordings: np.ndarray,
    listened: np.ndarray | None = None,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """(labels, scores A, scores B, enregistrements) au niveau enregistrement (maximum), sans
    les négatifs écoutés en partie (`listened`, S4)."""
    rec_a = to_recordings(a, y, recordings, listened=listened)
    rec_b = to_recordings(b, y, recordings, listened=listened).set_index("recording_id")
    return (
        rec_a["y"].to_numpy(),
        rec_a["score"].to_numpy(),
        rec_b.loc[rec_a["recording_id"], "score"].to_numpy(),
        rec_a["recording_id"].to_numpy(),
    )
