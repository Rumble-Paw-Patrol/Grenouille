"""Benchmark des encodeurs (§2) : mêmes labels, mêmes folds, sondes légères sur embeddings gelés.

Sondes : kNN cosinus, prototype simple, prototype différentiel, régression logistique L2 (§3).
L'écart entre les deux prototypes dit combien l'embedding capte le fond sonore partagé.
Chaque sonde est évaluée en scores hors-fold, groupés par point (site/micro) : un micro ne se
retrouve jamais des deux côtés d'un fold (§6). Chaque encodeur est jugé au niveau fenêtre et au
niveau enregistrement, avec AP (IC bootstrap par micro, DECISIONS n° 139) et rappel aux précisions
plancher, seuil choisi sur les autres folds (IC de Wilson en enregistrements, n° 140).

Les encodeurs se départagent sur les mêmes enregistrements par bootstrap apparié : « A meilleur
que B » seulement si l'intervalle exclut zéro (§6), p-valeurs corrigées de Holm sur tout le
tableau (n° 139). Un écart d'AP < 0,1 est une égalité, que
départagent alors licence, vitesse et prise en main — colonnes renseignées à la main.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd

from kit.core.config import config_path
from kit.core.db import encoder_params
from kit.embedding.index import l2_normalize
from kit.embedding.store import EmbeddingStore
from kit.evaluation.evaluate import (
    average_precision,
    evaluate,
    holm_reach,
    interval_note,
    likelihood_ratio_of,
    listened_of,
    paired_bootstrap,
    recall_columns,
    to_recordings,
    with_holm,
)
from kit.evaluation.oof import labels_fingerprint, oof_frame, save_oof
from kit.heads.attentive import TokenStore, tokens_note
from kit.heads.head import calibration_options, oof_scores
from kit.heads.regularization import fold_ids
from kit.inputs.dataset import (
    embedded_training_set,
    folds_for,
    gap_radius_of,
    recording_groups,
    select_target,
    single_class_error,
)
from kit.inputs.frozen import frozen_recordings
from kit.inputs.labels import TARGET_CODES, resolve_target, target_part

PROBES = ("knn", "simple_prototype", "prototype", "logistic")
LEVELS = ("window", "recording")


def knn_top1(X: np.ndarray, y: np.ndarray, recordings: np.ndarray, chunk_rows: int = 4096) -> float:
    """Part des positifs dont le plus proche voisin cosinus est positif (§2).

    Les fenêtres du même enregistrement sont exclues du voisinage : voisines dans le temps,
    elles partagent le fond sonore et donneraient un score de fuite.
    """
    Xn = l2_normalize(X)
    y = np.asarray(y).astype(int)
    recordings = np.asarray(recordings)
    positives = np.flatnonzero(y == 1)
    if not len(positives):
        return float("nan")
    hits = 0
    for start in range(0, len(positives), chunk_rows):
        rows = positives[start : start + chunk_rows]
        sims = Xn[rows] @ Xn.T
        sims[recordings[rows][:, None] == recordings[None, :]] = -np.inf
        hits += int((y[sims.argmax(axis=1)] == 1).sum())
    return hits / len(positives)


def probe_table(
    X: np.ndarray,
    y: np.ndarray,
    groups: np.ndarray,
    recordings: np.ndarray,
    n_splits: int = 5,
    C_grid: list[float] | None = None,
    precisions: tuple[float, ...] = (0.1, 0.5),
    n_boot: int = 1000,
    seed: int = 0,
    tokens: np.ndarray | None = None,
    gated: np.ndarray | None = None,
    assignment: dict[str, int] | None = None,
    calibration: dict | None = None,
    clusters: np.ndarray | None = None,
    listened: np.ndarray | None = None,
    min_likelihood_ratio: float = 2.0,
) -> tuple[pd.DataFrame, dict[str, np.ndarray]]:
    """Une ligne par (sonde, niveau) ; renvoie aussi les scores hors-fold de chaque sonde.

    Avec `tokens` (fenêtres, jetons, dim), ajoute la sonde « attentive » (§3). Colonnes
    `ap_fold_mean` (AP moyenne par fold) et, avec `calibration` (`head.calibration_options`),
    `ap_raw` (AP poolée avant la recalibration par fold), DECISIONS n° 133, 135. `clusters`
    (micro de chaque fenêtre) : unité du bootstrap à la place de l'enregistrement (n° 139).
    `listened` (part écoutée de l'enregistrement de chaque fenêtre) : au niveau enregistrement,
    les négatifs écoutés en partie ne sont pas jugés (S4).
    """
    rows, scores = [], {}
    probes = [(p, X) for p in PROBES] + ([("attentive", tokens)] if tokens is not None else [])
    for probe, inputs in probes:
        oof = oof_scores(
            inputs,
            y,
            groups,
            n_splits=n_splits,
            method=probe,
            C_grid=C_grid,
            seed=seed,
            gated=gated,
            assignment=assignment,
            **(calibration or {}),
        )
        scores[probe] = oof.values
        for level in LEVELS:
            metrics = evaluate(
                oof.values,
                y,
                recordings,
                level=level,
                precisions=precisions,
                n_boot=n_boot,
                seed=seed,
                folds=fold_ids(len(y), oof.folds),
                clusters=clusters,
                listened=listened,
                min_likelihood_ratio=min_likelihood_ratio,  # S2
            )
            if oof.raw is not None:
                metrics["ap_raw"] = evaluate(
                    oof.raw, y, recordings, level=level, n_boot=0, listened=listened
                )["ap"]
            rows.append({"probe": probe, **metrics})
    return pd.DataFrame(rows), scores


def benchmark_encoder(
    con: sqlite3.Connection,
    encoder_id: str,
    store_root: Path,
    cfg: dict,
    filters: dict | None = None,
    target: str | None = None,
) -> tuple[pd.DataFrame, np.ndarray, np.ndarray, np.ndarray, np.ndarray | None]:
    """Évalue un encodeur pour une cible (`target`, facultative s'il n'y en a qu'une : ses
    positifs contre tout le reste, S43 de l'audit de portabilité ; colonne `target` et sources
    `<stock>/<sonde>:<cible>` s'il y en a plusieurs). Renvoie (tableau, scores logistiques
    hors-fold, labels, enregistrements, part écoutée de l'enregistrement de chaque fenêtre).

    Les quatre derniers servent aux comparaisons appariées entre encodeurs.
    """
    target = resolve_target(target)
    params = encoder_params(con, encoder_id)
    bench, head = cfg["benchmark"], cfg["head"]
    data, X = embedded_training_set(
        con,
        EmbeddingStore(store_root, encoder_id),
        params["window_s"],
        filters=filters,
        exclude_recordings=frozen_recordings(cfg),
        gap_radius_s=gap_radius_of(cfg),
    )
    data, X = select_target(data, target, X)
    if data["y"].nunique() < 2:
        which = f" (cible {target})" if len(TARGET_CODES) > 1 else ""
        raise single_class_error(encoder_id, data["y"].to_numpy(), which)

    y = data["y"].to_numpy()
    groups = data["point"].to_numpy()
    recordings = data["recording_id"].to_numpy()
    listened = listened_of(data)
    assignment = folds_for(con, cfg)
    window_ids = data["window_id"].tolist()
    tokens = TokenStore(config_path(cfg, "tokens"), encoder_id).load(window_ids)
    note = tokens_note(cfg, encoder_id, window_ids) if tokens is None else None
    if note:  # F5 : sonde attentive retirée, dit
        print(f"{encoder_id} : {note}", flush=True)

    table, scores = probe_table(
        X,
        y,
        groups,
        recordings,
        n_splits=head["n_splits"],
        C_grid=head["C_grid"],
        precisions=tuple(bench["precisions"]),
        n_boot=bench["n_boot"],
        seed=head["seed"],
        tokens=tokens,
        gated=data["gated"].to_numpy(),
        assignment=assignment,
        calibration=calibration_options(cfg),
        clusters=groups,
        listened=listened,
        min_likelihood_ratio=likelihood_ratio_of(cfg),  # S2
    )
    fingerprint = labels_fingerprint(con, cfg)
    for probe, values in scores.items():  # scores hors-fold : benchmark complet, ensembles
        frame = oof_frame(
            f"{encoder_id}/{probe}{target_part(target)}",
            "encoder_head",
            data,
            values,
            assignment,
            fingerprint,
            params["window_s"],
            target,
        )
        save_oof(cfg, frame)
    last_run = params.get("last_run", {})
    table.insert(0, "encoder_id", encoder_id)
    if len(TARGET_CODES) > 1:
        table.insert(1, "target", target)
    table["dim"] = params["dim"]
    table["has_tokens"] = params["has_tokens"]
    table["window_s"] = params["window_s"]
    table["knn_top1"] = knn_top1(X, y, recordings)
    table["windows_per_s"] = last_run.get("windows_per_s", float("nan"))
    table["realtime_factor"] = last_run.get("realtime_factor", float("nan"))
    table["n_mics"] = len(np.unique(groups))
    return table, scores["logistic"], y, recordings, listened


def run_benchmark(
    con: sqlite3.Connection,
    encoder_ids: list[str],
    store_root: Path,
    cfg: dict,
    filters: dict | None = None,
    target: str | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Benchmark complet : (tableau par encodeur et sonde, comparaisons appariées), pour une
    cible (`target`, facultative s'il n'y en a qu'une, S43)."""
    tables, per_encoder = [], {}
    for encoder_id in encoder_ids:
        table, *rest = benchmark_encoder(con, encoder_id, store_root, cfg, filters, target)
        tables.append(table)
        per_encoder[encoder_id] = tuple(rest)
    results = pd.concat(tables, ignore_index=True)
    results = results.sort_values(["level", "ap"], ascending=[True, False], kind="stable")
    points = recording_groups(con)  # B22 : groupe des folds, comme `training_set`
    return results.reset_index(drop=True), compare_encoders(per_encoder, cfg, points)


def compare_encoders(
    per_encoder: dict[str, tuple[np.ndarray, ...]],
    cfg: dict,
    clusters: pd.Series | None = None,
) -> pd.DataFrame:
    """Bootstrap apparié entre encodeurs, au niveau enregistrement (sonde logistique).

    Le niveau enregistrement est le seul comparable : deux encodeurs de fenêtres différentes
    n'ont pas la même grille, mais ils voient les mêmes enregistrements. `clusters`
    ({enregistrement: micro}) : on tire des micros entiers (DECISIONS n° 139) ; sans, des
    enregistrements. p-valeurs corrigées de Holm sur toutes les paires. `per_encoder` :
    {encodeur : (scores, labels, enregistrements[, part écoutée])} ; avec la part écoutée, les
    négatifs écoutés en partie sont retirés (S4).
    """
    folded = {}
    for encoder_id, (scores, y, recordings, *rest) in per_encoder.items():
        listened = rest[0] if rest else None
        rec = to_recordings(scores, y, recordings, listened=listened).set_index("recording_id")
        folded[encoder_id] = rec
    names = list(folded)
    rows = []
    for i, a in enumerate(names):
        for b in names[i + 1 :]:
            shared = folded[a].index.intersection(folded[b].index)
            if not len(shared):
                continue
            left, right = folded[a].loc[shared], folded[b].loc[shared]
            units = shared.to_numpy()
            if clusters is not None:
                units = clusters.reindex(shared).fillna(pd.Series(units, index=shared)).to_numpy()
            result = paired_bootstrap(
                left["y"].to_numpy(),
                left["score"].to_numpy(),
                right["score"].to_numpy(),
                units,
                n_boot=cfg["benchmark"]["n_boot"],
                seed=cfg["head"]["seed"],
            )
            rows.append(
                {
                    "a": a,
                    "b": b,
                    "n_recordings": len(shared),
                    "ap_a": average_precision(left["y"].to_numpy(), left["score"].to_numpy()),
                    "ap_b": average_precision(right["y"].to_numpy(), right["score"].to_numpy()),
                    **result,
                }
            )
    return with_holm(pd.DataFrame(rows))


# --- Rapports ---------------------------------------------------------------------------------

RECALLS = "recall@p…"
REPORT_COLUMNS = [
    "encoder_id",
    "probe",
    "level",
    "n_pos",
    "n_neg",
    "n_mics",
    "ap",
    "ap_lo",
    "ap_hi",
    "n_units",
    RECALLS,  # remplacé par les colonnes du tableau (`recall_columns`, B31)
    "knn_top1",
    "dim",
    "has_tokens",
    "window_s",
    "windows_per_s",
    "realtime_factor",
]


def to_markdown(df: pd.DataFrame, floatfmt: str = "{:.3f}") -> str:
    """Tableau markdown sans dépendance supplémentaire (pandas.to_markdown exige tabulate)."""
    if df.empty:
        return "_(vide)_\n"

    def cell(value) -> str:
        if isinstance(value, float | np.floating):
            return "—" if np.isnan(value) else floatfmt.format(value)
        return str(value)

    header = list(df.columns)
    lines = ["| " + " | ".join(header) + " |", "|" + "|".join(["---"] * len(header)) + "|"]
    for _, row in df.iterrows():
        lines.append("| " + " | ".join(cell(row[c]) for c in header) + " |")
    return "\n".join(lines) + "\n"


def report_columns(columns: list[str], table: pd.DataFrame) -> list[str]:
    """Colonnes à montrer de `columns` présentes dans `table` ; `RECALLS` y est remplacé par
    les colonnes de rappel du tableau et leurs planchers (`recall_columns`, B31)."""
    out: list[str] = []
    for c in columns:
        out += recall_columns(table) if c == RECALLS else [c]
    return [c for c in dict.fromkeys(out) if c in table.columns]


def report_notes(
    table: pd.DataFrame, comparisons: pd.DataFrame | None, n_boot: int | None
) -> list[str]:
    """Lignes à écrire sous les tableaux d'un rapport de benchmark : ce que tire l'intervalle
    (S101 : unités tirées, tirages écartés, « non interprétable » sous 5 unités), ce que veut
    dire un rappel (plancher relevé par la part de positifs, S2 ; seuil oracle, S3), les
    négatifs écoutés en partie écartés au niveau enregistrement (S4), et si Holm peut conclure
    avec ces tirages (S1)."""
    lines = []
    if "n_units" in table and len(table):
        fewest = int(table["n_units"].min())
        valid = int(table["n_boot_valid"].min()) if "n_boot_valid" in table else 0
        lines.append(
            "Intervalles de l'AP : "
            + interval_note(fewest, valid, int(n_boot or 0), "unités (points ou enregistrements)")
            + " (au moins, sur les lignes du tableau)."
        )
    floors = [c for c in recall_columns(table) if c.startswith("floor@p") and c in table]
    raised = [c for c in floors if (table[c] > float(c.removeprefix("floor@p")) + 1e-12).any()]
    if floors:
        lines.append(
            "Rappel à précision p : lu au plancher `floor@p…`, relevé quand la part de positifs "
            "rend p trop facile à tenir (rapport de vraisemblance d'au moins 2, n° 229)"
            + (f" ; relevé ici pour {', '.join(raised)}." if raised else " ; jamais relevé ici.")
        )
    if "n_neg_partial" in table and (table["n_neg_partial"].fillna(0) > 0).any():
        lines.append(
            f"Niveau enregistrement : jusqu'à {int(table['n_neg_partial'].max())} négatifs "
            "écoutés à moins de 95 % écartés (`n_neg_partial`) ; leur score ne verrait que la "
            "partie écoutée, quand le détecteur en service lit tout l'enregistrement (S4)."
        )
    if "recall_source" in table and (table["recall_source"] == "oracle").any():
        lines.append(
            "Lignes « oracle » (`recall_source`) : seuil choisi sur les scores jugés eux-mêmes, "
            "rappel optimiste."
        )
    reach = holm_reach(comparisons, int(n_boot or 0)) if comparisons is not None else None
    if reach:
        lines.append(reach[0])
    return [line for text in lines for line in (text, "")]


def write_report(
    results: pd.DataFrame,
    comparisons: pd.DataFrame,
    reports_dir: Path,
    stem: str = "benchmark",
    n_boot: int | None = None,
) -> dict[str, Path]:
    """Écrit le tableau en CSV (complet) et en markdown (colonnes du §2), avec les lignes de
    lecture (`report_notes`) ; `n_boot` : `benchmark.n_boot`."""
    reports_dir = Path(reports_dir)
    reports_dir.mkdir(parents=True, exist_ok=True)
    paths = {
        "csv": reports_dir / f"{stem}.csv",
        "comparisons_csv": reports_dir / f"{stem}_comparaisons.csv",
        "markdown": reports_dir / f"{stem}.md",
    }
    results.to_csv(paths["csv"], index=False)
    comparisons.to_csv(paths["comparisons_csv"], index=False)

    shown = report_columns(REPORT_COLUMNS, results)
    text = ["# Benchmark des encodeurs (§2)", ""]
    for level in LEVELS:
        part = results[results["level"] == level]
        if part.empty:
            continue
        text += [f"## Niveau {level}", "", to_markdown(part[shown]), ""]
    text += [
        "## Comparaisons appariées (sonde logistique, niveau enregistrement)",
        "",
        "« A meilleur que B » seulement si l'intervalle exclut zéro (§6).",
        "",
        to_markdown(comparisons),
        "",
        *report_notes(results, comparisons, n_boot),
        "Colonnes à renseigner à la main : licence, prise en main, projection i5-1145G7.",
    ]
    paths["markdown"].write_text("\n".join(text), encoding="utf-8")
    return paths
