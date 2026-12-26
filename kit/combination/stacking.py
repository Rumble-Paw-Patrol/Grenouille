"""Stacking : entrées de niveau 1, emplacement du traitement du signal, benchmark de la fusion
(DECISIONS n° 94–95).

Entrées de niveau 1 d'une fusion, toutes hors-fold, sur les folds communs (`dataset.folds_for`) :

- `head` : score de la tête logistique de l'encodeur principal ;
- descripteurs du traitement du signal (`fusion.columns`) : rythme dans la fenêtre (débuts de
  notes, calculés sur l'audio) et persistance dans l'enregistrement (calculée sur les scores de
  la tête, fold par fold) ;
- autres sources (`fusion.sources`, ensemble de modèles) :
  - `head:<encodeur>` : tête logistique d'un autre encodeur, apprise fold par fold sur ses propres
    fenêtres, appliquée à toutes les fenêtres des enregistrements testés, ramenée sur la grille
    de l'encodeur principal (`fusion.project_scores`).

Emplacement du traitement du signal (`signal_processing.position`, une liste, vide = pas du tout) :

- `upstream` (amont) : le rythme sert de porte — une fenêtre sans assez de débuts de notes, ou
  d'intervalles dans la plage de la cible, prend le score le plus bas (portes `notes`, `rhythm` de
  `signal_processing.upstream`, les mêmes qu'à l'encodage ; module et seuillage ne font qu'un,
  DECISIONS n° 103). Les portes spectrales agissent à l'encodage (stock `+g-…`) ;
- `parallel` : les descripteurs de rythme (audio, indépendants de l'encodeur) entrent dans la
  fusion à côté du score de la tête ;
- `downstream` (aval) : les descripteurs de persistance, qui n'existent qu'après la tête (ils
  résument ses scores sur l'enregistrement), entrent dans la fusion.

`fusion_benchmark` compare chaque emplacement × chaque méthode de fusion à la tête seule, sur
les mêmes folds (tirage avec remise apparié des micros), et donne la part de chaque entrée.
"""

from __future__ import annotations

import sqlite3
import warnings
from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd

from kit.combination.fusion import (
    FUSION_METHODS,
    FusionModel,
    fit_fusion_model,
    fusion_model_oof,
    project_scores,
)
from kit.core.config import config_path
from kit.core.db import encoder_params
from kit.embedding.channels import recording_tracks
from kit.embedding.store import EmbeddingStore, gated_mask
from kit.evaluation.evaluate import (
    cluster_units,
    evaluate,
    grouped_folds,
    likelihood_ratio_of,
    listened_of,
    paired_bootstrap,
    to_recordings,
)
from kit.evaluation.oof import labels_fingerprint, oof_frame, save_oof
from kit.heads.head import OOFScores, _choose_C, calibration_options, fit_logistic
from kit.heads.signal_processing import (
    GATED_SCORE,
    PERSISTENCE_COLUMNS,
    all_rhythm_columns,
    apply_gate,
    gate_mask,
    load_onsets,
    onset_counts,
    onset_gates,
    recording_persistence,
    window_rhythm,
)
from kit.inputs.dataset import (
    embedded_training_set,
    folds_for,
    gap_radius_of,
    select_target,
    target_y,
)
from kit.inputs.frozen import frozen_recordings
from kit.inputs.labels import resolve_target, signal_of, target_part

SEQ_POSITIONS = ("upstream", "parallel", "downstream")
PERSISTENCE_THRESHOLD = 0.0  # frontière de décision de la tête logistique
DEFAULT_POSITIONS = (
    [],
    ["upstream"],
    ["parallel"],
    ["downstream"],
    ["parallel", "downstream"],
    ["upstream", "parallel", "downstream"],
)


def positions_from(value: Any) -> list[str]:
    """Emplacement : liste, « parallel,downstream », « none » ou vide (pas du tout)."""
    if value is None:
        return []
    if isinstance(value, str):
        value = [] if value.strip() in ("", "none", "aucun") else value.split(",")
    out = [str(v).strip() for v in value if str(v).strip()]
    unknown = sorted(set(out) - set(SEQ_POSITIONS))
    if unknown:
        raise ValueError(f"emplacements inconnus : {unknown} (connus : {SEQ_POSITIONS})")
    return [p for p in SEQ_POSITIONS if p in out]  # ordre canonique


def position_tag(position: list[str]) -> str:
    return "+".join(position) if position else "aucun"


def store_rows(store: EmbeddingStore, recording_ids: set[str]) -> tuple[pd.DataFrame, np.ndarray]:
    """Toutes les fenêtres encodées de ces enregistrements (persistance = tout l'enregistrement)."""
    metas, embs = [], []
    for path in store.fragments():
        meta, emb = store.read(path)
        keep = meta["recording_id"].isin(recording_ids).to_numpy()
        if keep.any():
            metas.append(meta[keep])
            embs.append(emb[keep])
    if not metas:
        return pd.DataFrame(columns=["window_id", "recording_id", "offset_s"]), np.zeros((0, 0))
    return pd.concat(metas, ignore_index=True), np.concatenate(embs).astype(np.float32)


def upstream_pass(counts: pd.DataFrame, cfg: dict) -> np.ndarray:
    """Fenêtres qui passent les portes de rythme du module en amont (`signal_processing.upstream`,
    `onset_gates`) ; valeur manquante : passe."""
    gates, combine = onset_gates(cfg)
    return gate_mask(counts, gates, combine)


def signal_columns(cfg: dict) -> list[str]:
    """Descripteurs du module : `signal_processing.columns` (ou l'ancien `fusion.columns`)."""
    seq = cfg.get("signal_processing", {}) or {}
    return list(seq.get("columns") or cfg.get("fusion", {}).get("columns") or [])


def signal_features(
    windows: pd.DataFrame,
    persistence: pd.DataFrame,
    onsets: dict,
    cfg: dict,
    target: str | None = None,
) -> pd.DataFrame:
    """Rythme dans chaque fenêtre, sur les débuts de notes (`onsets`) et la plage d'intervalles
    d'une cible (`labels.signal_of` ; `target` facultative s'il n'y en a qu'une), + persistance
    de son enregistrement. Colonnes de rythme au nom de la cible (`frac_ioi_<code>`)."""
    ioi_range = tuple(signal_of(cfg, target)["ioi_range_s"])
    rhythm = window_rhythm(windows, onsets, ioi_range, resolve_target(target))
    persist = persistence.reindex(windows["recording_id"]).set_index(windows.index)
    return pd.concat([rhythm, persist], axis=1)


def seq_columns(position: list[str], cfg: dict, available=None) -> list[str]:
    """Descripteurs de `fusion.columns` que l'emplacement fait entrer dans la fusion. Avec
    `available` (les colonnes calculées pour une cible), la `frac_ioi_<code>` d'une autre
    cible du détecteur est laissée de côté : elle n'a pas de sens pour celle-ci."""
    columns = signal_columns(cfg)
    rhythm = set(all_rhythm_columns())
    if available is not None:
        rhythm &= set(available)
    out = []
    if "parallel" in position:
        out += [c for c in columns if c in rhythm]
    if "downstream" in position:
        out += [c for c in columns if c in PERSISTENCE_COLUMNS]
    return out


def _source_kind(source: str) -> tuple[str, str]:
    """« head:<id> » ; un identifiant nu est une tête."""
    kind, _, eid = source.partition(":")
    if not eid:
        return "head", kind
    if kind != "head":
        raise ValueError(f"source inconnue : {source!r} (head:<encodeur>)")
    return kind, eid


# --- Entrées de niveau 1 -----------------------------------------------------------------------


@dataclass
class Level1:
    encoder_id: str
    data: pd.DataFrame  # fenêtres évaluées (avec dur_s)
    y: np.ndarray
    groups: np.ndarray
    recordings: np.ndarray
    assignment: dict[str, int]
    head: OOFScores
    features: pd.DataFrame  # rythme + persistance
    counts: pd.DataFrame  # notes, rhythm (porte amont)
    sources: pd.DataFrame  # une colonne par source supplémentaire
    n_with_onsets: int


def build_level1(
    con: sqlite3.Connection,
    cfg: dict,
    encoder_id: str,
    sources: list[str] | tuple[str, ...] = (),
    require_onsets: bool = False,
    target: str | None = None,
) -> Level1:
    """Entrées de niveau 1 de l'encodeur principal (voir le module), pour une cible du
    détecteur (`target`, facultative s'il n'y en a qu'une : `labels.resolve_target`)."""
    cible = resolve_target(target)
    head_cfg = cfg["head"]
    enc = encoder_params(con, encoder_id)
    data, X = embedded_training_set(
        con,
        EmbeddingStore(config_path(cfg, "embeddings"), encoder_id),
        enc["window_s"],
        exclude_recordings=frozen_recordings(cfg),
        gap_radius_s=gap_radius_of(cfg),
    )
    data, X = select_target(data.assign(dur_s=enc["window_s"]), cible, X)  # S37, S41
    y, groups = target_y(data, cible), data["point"].to_numpy()
    recordings = data["recording_id"].to_numpy()
    # Débuts de notes de la piste encodée (S60, reprise du lot 5) : ceux d'une autre piste sont
    # écartés à l'entraînement comme au score (`service.fused_scores`).
    ids = set(recordings)
    onsets = load_onsets(con, ids, cible, recording_tracks(con, cfg, ids, encoder_id))
    if require_onsets and not onsets:
        raise ValueError(
            f"aucun début de note de la cible {cible} calculé pour ces enregistrements : "
            "ils se calculent avec `kit <détecteur> onsets`"
        )
    meta_all, emb_all = store_rows(
        EmbeddingStore(config_path(cfg, "embeddings"), encoder_id), set(recordings)
    )
    assignment = folds_for(con, cfg)
    folds = grouped_folds(y, groups, head_cfg["n_splits"], head_cfg["seed"], assignment)
    gated = data["gated"].to_numpy()
    head_oof = np.full(len(y), np.nan)
    persistence_parts = []
    for train, test in folds:
        train = train[~gated[train]]  # fenêtres arrêtées : jamais apprises
        C = _choose_C(
            X[train],
            y[train],
            groups[train],
            head_cfg["C_grid"],
            head_cfg["n_splits"],
            head_cfg["seed"],
        )
        fold_head = fit_logistic(X[train], y[train], C, head_cfg["seed"])
        head_oof[test] = apply_gate(fold_head.decision(X[test]), ~gated[test])
        mask = meta_all["recording_id"].isin(set(recordings[test])).to_numpy()
        scored = meta_all[mask].assign(
            score=apply_gate(fold_head.decision(emb_all[mask]), ~gated_mask(meta_all[mask]))
        )
        persistence_parts.append(  # rayon des trous de la cible (S7, S44)
            recording_persistence(scored, PERSISTENCE_THRESHOLD, gap_radius_of(cfg, cible))
        )
    persistence = pd.concat(persistence_parts) if persistence_parts else pd.DataFrame()
    features = signal_features(data, persistence, onsets, cfg, cible)
    counts = onset_counts(data, onsets, tuple(signal_of(cfg, cible)["ioi_range_s"]))
    extra = pd.DataFrame(index=data.index)
    for source in sources:
        _, eid = _source_kind(source)
        extra[f"head:{eid}"] = _secondary_head_oof(con, cfg, eid, data, assignment, cible)
    return Level1(
        encoder_id,
        data,
        y,
        groups,
        recordings,
        assignment,
        OOFScores(head_oof, tuple(folds), "logistic"),
        features,
        counts,
        extra,
        int(pd.Series(recordings).isin(list(onsets)).sum()),
    )


def _secondary_head_oof(
    con: sqlite3.Connection,
    cfg: dict,
    encoder_id: str,
    target: pd.DataFrame,
    assignment: dict[str, int],
    cible: str | None = None,
) -> np.ndarray:
    """Score hors-fold d'un autre encodeur sur les fenêtres cibles : pour chaque fold commun, une
    tête apprise sur ses fenêtres des autres micros score toutes ses fenêtres des
    enregistrements testés, ramenées sur la grille cible."""
    head_cfg = cfg["head"]
    params = encoder_params(con, encoder_id)
    store = EmbeddingStore(config_path(cfg, "embeddings"), encoder_id)
    data, X = embedded_training_set(
        con,
        store,
        params["window_s"],
        exclude_recordings=frozen_recordings(cfg),
        gap_radius_s=gap_radius_of(cfg),
    )
    data, X = select_target(data, resolve_target(cible), X)  # S37, S41
    y, points = target_y(data, resolve_target(cible)), data["point"].astype(str).to_numpy()
    fold_of = np.array([assignment.get(p, -1) for p in points])
    target_fold = target["point"].astype(str).map(assignment).fillna(-1).to_numpy()
    meta_all, emb_all = store_rows(store, set(target["recording_id"]))
    out = np.full(len(target), np.nan)
    open_rows = ~data["gated"].to_numpy()
    for fold in sorted(set(target_fold.tolist()) - {-1}):
        train = np.flatnonzero((fold_of != fold) & open_rows)
        rows = np.flatnonzero(target_fold == fold)
        if len(np.unique(y[train])) < 2 or not len(rows):
            continue
        C = _choose_C(
            X[train],
            y[train],
            points[train],
            head_cfg["C_grid"],
            head_cfg["n_splits"],
            head_cfg["seed"],
        )
        head = fit_logistic(X[train], y[train], C, head_cfg["seed"])
        tested = set(target["recording_id"].iloc[rows])
        mask = meta_all["recording_id"].isin(tested).to_numpy()
        if not mask.any():
            continue
        scored = meta_all[mask].assign(
            score=apply_gate(head.decision(emb_all[mask]), ~gated_mask(meta_all[mask])),
            dur_s=params["window_s"],
        )
        out[rows] = project_scores(target.iloc[rows], scored)
    return out


# --- Matrice de fusion et scores hors-fold --------------------------------------------------------


def without_gated(scores: np.ndarray) -> np.ndarray:
    """Copie de scores où une fenêtre arrêtée par une porte (`GATED_SCORE`, −1e6) vaut NaN : la
    fusion prend alors la moyenne de l'entrée. Gardé, −1e6 fausserait la moyenne et l'écart-type
    qui standardisent l'entrée. La même règle à l'apprentissage (`design_matrix`) et au score
    (`service.fused_scores`), pour la tête comme pour les autres sources."""
    out = np.asarray(scores, dtype=float).copy()
    out[out <= GATED_SCORE] = np.nan
    return out


def design_matrix(
    level1: Level1, position: list[str], cfg: dict, sources: list[str] | tuple[str, ...] = ()
) -> tuple[np.ndarray, list[str]]:
    """(entrées, noms) : la tête, les descripteurs de l'emplacement, les autres sources.

    Une fenêtre arrêtée par le seuillage en amont n'a pas de score de tête : NaN (la fusion
    la remplace par la moyenne), puis la porte est réappliquée à la sortie. De même pour une
    autre source arrêtée sur cette fenêtre, sans réappliquer sa porte à la sortie."""
    head = without_gated(level1.head.values)
    columns = ["head", *seq_columns(position, cfg, level1.features.columns)]
    parts = [head] + [level1.features[c].to_numpy(dtype=float) for c in columns[1:]]
    for source in sources:
        kind, eid = _source_kind(source)
        name = f"{kind}:{eid}"
        columns.append(name)
        parts.append(without_gated(level1.sources[name].to_numpy(dtype=float)))
    return np.column_stack(parts), columns


def fusion_options(cfg: dict, columns: list[str]) -> dict[str, Any]:
    """Réglages de `fit_fusion_model` tirés de la config. Poids fixes (`fusion.weights`) : les
    entrées sans poids se partagent à parts égales ce qui reste jusqu'à 1."""
    fcfg = cfg.get("fusion", {})
    given = {k: float(v) for k, v in (fcfg.get("weights") or {}).items() if k in columns}
    missing = [c for c in columns if c not in given]
    left = max(0.0, 1.0 - sum(given.values()))
    weights = given | {c: left / len(missing) for c in missing} if missing else given
    return {
        "C": float(fcfg.get("C", 1.0)),
        "C_grid": [float(c) for c in fcfg.get("C_grid") or []] or None,  # R50
        "cap": float((fcfg.get("R56") or {}).get("cap", 2.0)),  # R56
        "bins": int((fcfg.get("R54") or {}).get("bins", 5)),  # R54
        "segments": int((fcfg.get("R55") or {}).get("segments", 8)),  # R55
        "smoothness": float((fcfg.get("R55") or {}).get("smoothness", 1.0)),
        "weights": weights,
        "grid_step": float(fcfg.get("grid_step", 0.1)),
    }


def fused_oof(
    level1: Level1,
    method: str,
    position: list[str],
    cfg: dict,
    sources: list[str] | tuple[str, ...] = (),
) -> tuple[np.ndarray, list[str]]:
    """Score hors-fold de la chaîne (emplacement × méthode) ; tête seule s'il n'y a rien à
    fusionner. Portes réappliquées : amont (rythme) et seuillage en amont."""
    values, _, columns = _fused(level1, method, position, cfg, sources)
    return values, columns


def _fused(
    level1: Level1,
    method: str,
    position: list[str],
    cfg: dict,
    sources: list[str] | tuple[str, ...] = (),
) -> tuple[np.ndarray, np.ndarray | None, list[str]]:
    """(scores hors-fold, scores d'avant la recalibration par fold ou None, entrées)."""
    X, columns = design_matrix(level1, position, cfg, sources)
    raw = None
    if len(columns) == 1:
        out = level1.head.values.astype(float).copy()
    else:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            oof = fusion_model_oof(
                method,
                X,
                level1.y,
                level1.groups,
                columns,
                cfg["head"]["n_splits"],
                cfg["head"]["seed"],
                level1.assignment,
                **calibration_options(cfg),
                **fusion_options(cfg, columns),
            )
        out, raw = oof.values, oof.raw
    gates = [~level1.data["gated"].to_numpy()]
    if "upstream" in position:
        gates.insert(0, upstream_pass(level1.counts, cfg))
    for keep in gates:
        out = apply_gate(out, keep)
        raw = None if raw is None else apply_gate(raw, keep)
    return out, raw, columns


def fusion_benchmark(
    con: sqlite3.Connection,
    cfg: dict,
    encoder_id: str,
    methods: list[str] | None = None,
    positions: list[list[str]] | None = None,
    sources: list[str] | None = None,
    target: str | None = None,
) -> dict[str, Any]:
    """Chaque emplacement du traitement du signal × chaque méthode de fusion, contre la tête
    seule : AP (fenêtres, enregistrements), écart apparié, part de chaque entrée. Pour une
    cible du détecteur (`target`, facultative s'il n'y en a qu'une) : son rythme, ses labels ;
    ses scores hors-fold portent son code s'il y a plusieurs cibles.

    Emplacements par défaut (`fusion.benchmark_positions`) sans aucun début de note de la
    cible (détecteur sans rythme : Gunshot, Rain, Kwata) : ceux qui lisent le rythme (upstream,
    parallel) sont sautés et dits dans `notes` (F18 de l'audit de portabilité ; avant : arrêt
    sur « aucun début de note »). Demandés par `positions`, ils l'exigent toujours."""
    fcfg = cfg["fusion"]
    methods = methods or list(fcfg.get("benchmark_methods") or FUSION_METHODS)
    asked = positions is not None
    if positions is None:
        positions = [positions_from(p) for p in fcfg.get("benchmark_positions", DEFAULT_POSITIONS)]
    sources = list(fcfg.get("sources") or []) if sources is None else sources
    rhythmic = {"upstream", "parallel"}
    needs_onsets = any(set(p) & rhythmic for p in positions)
    cible = resolve_target(target)
    level1 = build_level1(
        con, cfg, encoder_id, sources, require_onsets=needs_onsets and asked, target=cible
    )
    notes = []
    if needs_onsets and not asked and not level1.n_with_onsets:  # F18
        skipped = [position_tag(p) for p in positions if set(p) & rhythmic]
        positions = [p for p in positions if not set(p) & rhythmic]
        notes.append(
            f"aucun début de note de la cible {cible} : emplacements {', '.join(skipped)} "
            "sautés (ils lisent le rythme ; `kit <détecteur> onsets` les calcule)"
        )
    bench, seed = cfg["benchmark"], cfg["head"]["seed"]
    fingerprint = labels_fingerprint(con, cfg)
    reference = level1.head.values
    folds = grouped_folds(level1.y, level1.groups, cfg["head"]["n_splits"], seed, level1.assignment)
    fids = np.full(len(level1.y), -1)
    listened = listened_of(level1.data)  # négatifs écoutés en partie : pas jugés (S4)
    for f, (_, test) in enumerate(folds):  # les folds de `fusion_model_oof`
        fids[test] = f
    rows, comparisons, weights = [], [], []
    for position in positions:
        _, columns = design_matrix(level1, position, cfg, sources)
        for method in methods if len(columns) > 1 else ["none"]:
            if method == "weighted" and not fcfg.get("weights"):
                continue  # pas de poids fixés à la main : rien à évaluer
            values, raw, _ = _fused(level1, method, position, cfg, sources)
            name = f"{position_tag(position)}/{method}"
            save_oof(
                cfg,
                oof_frame(
                    f"{encoder_id}/fusion:{name}{target_part(cible)}",
                    "fusion",
                    level1.data,
                    values,
                    level1.assignment,
                    fingerprint,
                ),
            )
            for level in ("window", "recording"):
                metrics = evaluate(
                    values,
                    level1.y,
                    level1.recordings,
                    level=level,
                    precisions=tuple(bench["precisions"]),
                    min_likelihood_ratio=likelihood_ratio_of(cfg),  # S2
                    n_boot=bench["n_boot"],
                    seed=seed,
                    folds=fids,
                    listened=listened,
                    clusters=level1.groups,  # micros entiers (n° 139), comme `kit … fusion`
                )
                if raw is not None:  # recalibration par fold (n° 135) : l'AP poolée d'avant
                    metrics["ap_raw"] = evaluate(
                        raw, level1.y, level1.recordings, level=level, n_boot=0, listened=listened
                    )["ap"]
                rows.append(
                    {
                        "position": position_tag(position),
                        "method": method,
                        "inputs": len(columns),
                        **metrics,
                    }
                )
            rec = to_recordings(values, level1.y, level1.recordings, listened=listened)
            ref = to_recordings(
                reference, level1.y, level1.recordings, listened=listened
            ).set_index("recording_id")
            comparisons.append(
                {
                    "position": position_tag(position),
                    "method": method,
                    **paired_bootstrap(
                        rec["y"].to_numpy(),
                        rec["score"].to_numpy(),
                        ref.loc[rec["recording_id"], "score"].to_numpy(),
                        cluster_units(
                            rec["recording_id"].to_numpy(), level1.recordings, level1.groups
                        ),
                        n_boot=bench["n_boot"],
                        seed=seed,
                    ),
                }
            )
            if len(columns) > 1:
                weights.append(
                    {
                        "position": position_tag(position),
                        "method": method,
                        **final_model(level1, method, position, cfg, sources).weights(),
                    }
                )
    table = pd.DataFrame(rows).sort_values(["level", "ap"], ascending=[True, False], kind="stable")
    return {
        "table": table.reset_index(drop=True),
        "comparisons": pd.DataFrame(comparisons),
        "weights": pd.DataFrame(weights),
        "n_windows": len(level1.y),
        "n_with_onsets": level1.n_with_onsets,
        "notes": notes,
    }


def final_model(
    level1: Level1,
    method: str,
    position: list[str],
    cfg: dict,
    sources: list[str] | tuple[str, ...] = (),
) -> FusionModel:
    """Fusion apprise sur tout le jeu de développement (production, parts des entrées)."""
    X, columns = design_matrix(level1, position, cfg, sources)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        return fit_fusion_model(
            method,
            X,
            level1.y,
            columns,
            seed=cfg["head"]["seed"],
            groups=level1.groups,
            n_splits=cfg["head"]["n_splits"],
            **fusion_options(cfg, columns),
        )
