"""Ensemble de modèles (DECISIONS n° 96) : combiner deux modèles ou plus.

Trois façons, du plus simple au plus riche :

1. **Combinaison tardive, par enregistrement** (`run_ensemble`) : n'importe quelles sources du
   stock de scores hors-fold (`kit/evaluation/oof.py`) — encodeur × tête, baseline, fusion,
   détecteur — ramenées au score maximal par enregistrement, sur les enregistrements évalués
   par toutes.
   Méthodes de `fusion.FUSION_METHODS` (moyenne, rangs, OU, ET, poids appris ou cherchés),
   apprises fold par fold sur les folds communs. Les grilles différentes (3 s, 5 s) ne gênent pas :
   tout le monde voit les mêmes enregistrements.
2. **Combinaison par fenêtre** : c'est la fusion à N entrées (`kit/combination/stacking.py`,
   `fusion.sources: [head:<encodeur>]`) — la tête d'un autre encodeur est ramenée sur la grille
   de l'encodeur principal, et la fusion décide fenêtre par fenêtre (production possible).
3. **Concaténation des embeddings** (`concat_benchmark`) : un vecteur par fenêtre, bout à bout
   (chaque bloc normalisé), pour des encodeurs de même grille (même fenêtre, même pas). Coûte
   les deux encodages ; la tête voit tout à la fois.

Un ensemble n'est jugé que contre sa meilleure source seule, par tirage avec remise apparié
(§6) : un ensemble qui n'y gagne pas ne vaut pas le double calcul.
"""

from __future__ import annotations

import sqlite3
import warnings
from typing import Any

import numpy as np
import pandas as pd

from kit.combination.fusion import FUSION_METHODS, fusion_model_oof
from kit.core.config import config_path
from kit.core.db import encoder_params
from kit.embedding.index import l2_normalize
from kit.embedding.store import EmbeddingStore
from kit.evaluation.evaluate import (
    evaluate,
    likelihood_ratio_of,
    listened_of,
    paired_bootstrap,
    recall_columns,
)
from kit.evaluation.oof import (
    labels_fingerprint,
    load_oof,
    oof_frame,
    recording_scores,
    same_target,
    save_oof,
)
from kit.heads.signal_processing import GATED_SCORE
from kit.inputs.frozen import reserved_message, reserved_sources


def recording_table(cfg: dict, sources: list[str], allow_mixed: bool = False) -> pd.DataFrame:
    """Une ligne par enregistrement évalué par **toutes** les sources : recording_id, point,
    fold, y, puis une colonne de score par source (maximum de ses fenêtres). Plusieurs cibles :
    des sources d'une même cible seulement (`oof.same_target`, S34 de l'audit de portabilité :
    `y` = maximum des sources jugeait tir et scie sur « tir ou scie ») ; `attrs["target"]`."""
    if len(sources) < 2:
        raise ValueError("un ensemble demande au moins deux sources")
    table = load_oof(cfg, sources)
    if used := reserved_sources(cfg, table):  # garde du jeu de test
        raise ValueError(f"ensemble refusé, sources {reserved_message(used)}")
    target = same_target(table)
    fingerprints = table.groupby("source")["fingerprint"].first()
    if fingerprints.nunique() > 1 and not allow_mixed:
        raise ValueError(
            "sources calculées sur des labels différents (empreintes "
            f"{dict(fingerprints)}) : relancer leurs benchmarks, ou allow_mixed"
        )
    folds = table.groupby("recording_id")["fold"].max()
    scores = recording_scores(table.dropna(subset=["score"]))
    wide = scores.pivot_table(index="recording_id", columns="source", values="score")
    wide = wide[sources].dropna()
    labels = scores.groupby("recording_id").agg(y=("y", "max"), point=("point", "first"))
    out = labels.join(wide, how="inner").join(folds.rename("fold")).reset_index()
    out.attrs["target"] = target
    return out


def ensemble_stem(target: str | None, sources: list[str]) -> str:
    """Nom des sorties d'un ensemble (`kit … ensemble`) : `ensemble[_<cible>]_<empreinte>`,
    l'empreinte (8 caractères) tirée des sources, sans ordre, la cible par `target_part` (aucune
    à une seule cible : Blanci, `ensemble_<empreinte>`). F23 de l'audit de portabilité : deux
    ensembles (par cible, ou deux jeux de sources) écrivaient le même `ensemble.md`."""
    import hashlib

    from kit.inputs.labels import target_part

    key = hashlib.sha1("\n".join(sorted(sources)).encode("utf-8")).hexdigest()[:8]
    return f"ensemble{target_part(target, '_') if target else ''}_{key}"


def _gated_to_lowest(X: np.ndarray) -> np.ndarray:
    """Copie des scores (enregistrements × sources) où un enregistrement entièrement arrêté par
    les portes d'une source (`GATED_SCORE`, −1e6) prend le plus bas de ses scores non arrêtés :
    toujours dernier, mais à l'échelle de la source, que −1e6 écraserait à la standardisation.
    Une source entièrement arrêtée devient constante (0) : elle ne classe rien."""
    out = np.asarray(X, dtype=float).copy()
    for j in range(out.shape[1]):
        stopped = out[:, j] <= GATED_SCORE
        if stopped.any():
            out[stopped, j] = 0.0 if stopped.all() else out[~stopped, j].min()
    return out


def run_ensemble(
    con: sqlite3.Connection,
    cfg: dict,
    sources: list[str],
    methods: list[str] | None = None,
    allow_mixed: bool = False,
) -> dict[str, Any]:
    """Chaque méthode de combinaison, hors-fold, contre la meilleure source seule. Les méthodes
    lisent les scores de `_gated_to_lowest` ; les sources seules gardent leurs scores bruts."""
    methods = methods or ["mean", "rank_mean", "max", "logistic", "weight_grid"]
    from kit.heads.regularization import fusion_variant

    unknown = sorted(m for m in methods if m not in FUSION_METHODS and fusion_variant(m) is None)
    if unknown:
        raise ValueError(f"méthodes inconnues : {unknown} (connues : {FUSION_METHODS})")
    table = recording_table(cfg, sources, allow_mixed)
    if table["y"].nunique() < 2:
        raise ValueError("une seule classe sur les enregistrements communs aux sources")
    y = table["y"].to_numpy(dtype=int)
    units = table["recording_id"].to_numpy()
    groups = table["point"].astype(str).to_numpy()
    assignment = dict(zip(groups, table["fold"].astype(int), strict=True))
    X = table[sources].to_numpy(dtype=float)
    inputs = _gated_to_lowest(X)
    bench, seed = cfg["benchmark"], cfg["head"]["seed"]

    def metrics(values: np.ndarray) -> dict[str, float]:
        m = evaluate(
            values, y, units, "recording", tuple(bench["precisions"]), bench["n_boot"], seed,
            min_likelihood_ratio=likelihood_ratio_of(cfg),  # S2
        )
        kept = ["n_pos", "n_neg", "ap", "ap_lo", "ap_hi", "n_units", "recall_source"]
        return {k: m[k] for k in kept + recall_columns(cfg)}  # précisions de la config (B31)

    rows = [{"model": s, "kind": "source", **metrics(X[:, j])} for j, s in enumerate(sources)]
    best = max(rows, key=lambda r: r["ap"])
    best_values = X[:, sources.index(best["model"])]
    comparisons, combined = [], {}
    fingerprint = labels_fingerprint(con, cfg)
    for method in methods:
        options = {"weights": dict.fromkeys(sources, 1 / len(sources))}
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            values = fusion_model_oof(
                method, inputs, y, groups, list(sources), assignment=assignment, seed=seed,
                **options,
            ).values  # fmt: skip
        name = f"ensemble:{method}({'+'.join(sources)})"
        combined[name] = values
        rows.append({"model": name, "kind": "ensemble", **metrics(values)})
        comparisons.append(
            {
                "ensemble": name,
                "best_source": best["model"],
                **paired_bootstrap(
                    y, values, best_values, units, n_boot=bench["n_boot"], seed=seed
                ),
            }
        )
        rec = table.assign(window_id=table["recording_id"] + ":enregistrement", offset_s=0.0)
        frame = oof_frame(
            name, "ensemble", rec, values, assignment, fingerprint, np.nan, table.attrs["target"]
        )
        save_oof(cfg, frame)
    return {
        "table": pd.DataFrame(rows).sort_values("ap", ascending=False).reset_index(drop=True),
        "comparisons": pd.DataFrame(comparisons),
        "n_recordings": len(table),
        "target": table.attrs["target"],
    }


# --- Concaténation des embeddings ---------------------------------------------------------------


def concat_training_set(
    con: sqlite3.Connection, cfg: dict, encoder_ids: list[str], target: str | None = None
) -> tuple[pd.DataFrame, np.ndarray]:
    """Fenêtres évaluées du premier encodeur, embeddings de tous bout à bout (chaque bloc
    normalisé L2 : aucun encodeur ne pèse par sa seule échelle). Même grille exigée. `target` :
    la cible jugée (`head_benchmark.benchmark_data`), facultative s'il n'y en a qu'une."""
    from kit.evaluation.head_benchmark import benchmark_data

    if len(encoder_ids) < 2:
        raise ValueError("une concaténation demande au moins deux encodeurs")
    grids = {
        eid: (encoder_params(con, eid)["window_s"], encoder_params(con, eid)["hop_s"])
        for eid in encoder_ids
    }
    if len(set(grids.values())) > 1:
        raise ValueError(
            f"grilles différentes {grids} : concaténer demande la même fenêtre et le même pas ; "
            "combiner plutôt par enregistrement (run_ensemble) ou par fenêtre (fusion.sources)"
        )
    data, X, _ = benchmark_data(con, cfg, encoder_ids[0], target=target)
    blocks = [l2_normalize(X)]
    wanted = data["window_id"].tolist()
    for eid in encoder_ids[1:]:
        meta, emb = EmbeddingStore(config_path(cfg, "embeddings"), eid).load()
        index = pd.Series(np.arange(len(meta)), index=meta["window_id"])
        index = index[~index.index.duplicated()]
        missing = [w for w in wanted if w not in index.index]
        if missing:
            raise ValueError(f"{eid} n'a pas encodé {len(missing)} fenêtres de {encoder_ids[0]}")
        blocks.append(l2_normalize(emb[index.loc[wanted].to_numpy()].astype(np.float32)))
    return data, np.concatenate(blocks, axis=1)


def concat_benchmark(
    con: sqlite3.Connection,
    cfg: dict,
    encoder_ids: list[str],
    methods: list[str] | None = None,
    target: str | None = None,
) -> pd.DataFrame:
    """Têtes sur les embeddings concaténés, mêmes folds que tous les autres modèles ; scores
    hors-fold enregistrés sous `<a>+<b>/<tête>` (suivi de `:<cible>` s'il y a plusieurs
    cibles). `target` : la cible jugée, un contre les autres (S36 de l'audit de portabilité :
    la réunion des cibles mêlait une cible fréquente et une rare), facultative s'il n'y en a
    qu'une (`labels.resolve_target`)."""
    from kit.heads.head import oof_scores
    from kit.inputs.dataset import folds_for
    from kit.inputs.labels import TARGET_CODES, resolve_target, target_part

    methods = methods or ["logistic", "prototype"]
    target = resolve_target(target)
    data, X = concat_training_set(con, cfg, encoder_ids, target)
    head_cfg, bench = cfg["head"], cfg["benchmark"]
    y, groups = data["y"].to_numpy(), data["point"].to_numpy()
    recordings = data["recording_id"].to_numpy()
    assignment = folds_for(con, cfg)
    fingerprint = labels_fingerprint(con, cfg)
    name = "+".join(encoder_ids)
    rows = []
    for method in methods:
        oof = oof_scores(
            X,
            y,
            groups,
            n_splits=head_cfg["n_splits"],
            method=method,
            C_grid=head_cfg["C_grid"],
            seed=head_cfg["seed"],
            gated=data["gated"].to_numpy(),
            assignment=assignment,
        )
        save_oof(
            cfg,
            oof_frame(
                f"{name}/{method}{target_part(target)}", "encoder_head", data, oof.values,
                assignment, fingerprint, target=target,
            ),  # fmt: skip
        )
        for level in ("window", "recording"):
            rows.append(
                {
                    "encoders": name,
                    "head": method,
                    **({"target": target} if len(TARGET_CODES) > 1 else {}),
                    **evaluate(
                        oof.values,
                        y,
                        recordings,
                        level,
                        tuple(bench["precisions"]),
                        bench["n_boot"],
                        head_cfg["seed"],
                        listened=listened_of(data),
                        min_likelihood_ratio=likelihood_ratio_of(cfg),  # S2
                    ),
                }
            )
    return pd.DataFrame(rows)
