"""Benchmark complet des modèles (DECISIONS n° 98) : toutes les sources, mêmes enregistrements.

Sources : tout ce que le stock de scores hors-fold contient (`kit … sources`) — encodeurs ×
têtes (`benchmark`, `heads`), baselines (`baselines`), fusions (`fusion-bench`), ensembles
(`ensemble`), détecteurs (`detector-bench`).

Tout se compare au niveau enregistrement (score maximal de ses fenêtres) : une fenêtre de 3 s
et une de 5 s ne se comparent pas, deux enregistrements si. Par défaut, sur les seuls
enregistrements évalués par **toutes** les sources retenues (mêmes positifs, mêmes négatifs) ;
chacune sur les siens avec `common=False`.

Colonnes : AP [IC bootstrap par micro], AP moyenne par fold, rappel aux précisions plancher
[Wilson] avec un seuil choisi sur les autres folds (l'oracle en `recall@p…_oracle`), rappel par
site au même seuil, et pour les encodeurs le coût (dimension, fenêtre, débit mesuré à
l'encodage). Comparaison appariée de chaque source à la référence, fixée d'avance
(`benchmark.reference` ou `--reference`) ; à défaut la meilleure AP, signalée comme choisie
après coup (`reference_post_hoc`) : elle doit une part de sa place à la chance. « Meilleur »
seulement si la p-valeur corrigée de Holm sur toutes les comparaisons est sous 5 %
(`significant_holm`, DECISIONS n° 139, 140). Une source dont l'empreinte des labels n'est plus
celle d'aujourd'hui est signalée (`up_to_date`) : à relancer.

Plusieurs cibles (S39 de l'audit de portabilité) : un benchmark par cible. Seules les sources
de cette cible (`oof.source_targets` : colonne `target` du stock, sinon suffixe `:<code>`) sont
comparées, référence et Holm compris ; les autres, et celles jugées sur la réunion des cibles,
sont écartées et dites (`excluded`). Une comparaison dont les `y` diffèrent de ceux de la
référence sur les enregistrements communs n'est pas faite (`not_compared`) : la référence
serait jugée sur la vérité d'une autre tâche.

Garde du jeu de test (`inputs/frozen.py`) : une source dont les scores rangés ont utilisé des
points d'écoute de test est écartée et dite (`reserved`) ; si c'est la référence, erreur.

Licence et prise en main : colonnes à remplir à la main (§2).
"""

from __future__ import annotations

import sqlite3
from typing import Any

import numpy as np
import pandas as pd

from kit.evaluation.evaluate import (
    average_precision,
    bootstrap_interval,
    cross_fitted_recall,
    effective_floor,
    fold_mean_ap,
    likelihood_ratio_of,
    paired_bootstrap,
    recall_at_precision,
    wilson_interval,
    with_holm,
)
from kit.evaluation.oof import (
    labels_fingerprint,
    load_oof,
    recording_scores,
    source_targets,
)
from kit.inputs.frozen import reserved_message, reserved_sources
from kit.inputs.labels import TARGET_CODES, resolve_target, target_part


def _encoder_costs(con: sqlite3.Connection) -> dict[str, dict[str, Any]]:
    """Dimension, fenêtre et débit mesuré de chaque stock d'encodeur (table models)."""
    import json

    out = {}
    for model_id, params in con.execute(
        "SELECT model_id, params_json FROM models WHERE kind = 'encoder'"
    ):
        p = json.loads(params or "{}")
        last = p.get("last_run", {}) or {}
        out[model_id] = {
            "dim": p.get("dim"),
            "window_s": p.get("window_s"),
            "windows_per_s": last.get("windows_per_s"),
            "realtime_factor": last.get("realtime_factor"),
        }
    return out


def run_full_benchmark(
    con: sqlite3.Connection,
    cfg: dict,
    sources: list[str] | None = None,
    reference: str | None = None,
    common: bool = True,
    target: str | None = None,
) -> dict[str, Any]:
    """Tableau de toutes les sources, comparaisons à la référence, rappel par site. Plusieurs
    cibles : celles de `target` seulement (obligatoire, `labels.resolve_target`), les autres
    dans `excluded` ; une seule : `target` facultative, rien d'écarté."""
    table = load_oof(cfg, sources)
    if table.empty:
        raise ValueError("aucun score hors-fold enregistré (benchmark, heads, baselines…)")
    several = len(TARGET_CODES) > 1
    target = resolve_target(target)
    excluded: dict[str, str] = {}
    if several:  # S39 : une cible à la fois, jamais leur mélange
        of = source_targets(table)
        excluded = {s: t or "réunion des cibles" for s, t in of.items() if t != target}
        table = table[table["source"].map(of) == target]
        if table.empty:
            raise ValueError(
                f"aucune source hors-fold de la cible {target} (écartées : "
                f"{', '.join(sorted(excluded)) or 'aucune'})"
            )
    used = reserved_sources(cfg, table)  # garde du jeu de test
    if used:
        table = table[~table["source"].isin(used)]
        if table.empty:
            raise ValueError(f"aucune source à comparer, sources {reserved_message(used)}")
        wanted = reference or cfg["benchmark"].get("reference")
        if wanted in used or f"{wanted}{target_part(target)}" in used:
            raise ValueError(f"référence écartée : {wanted!r} ; sources {reserved_message(used)}")
    table = table.dropna(subset=["score"])
    per_recording = recording_scores(table)
    # négatifs écoutés en partie, retirés du niveau enregistrement (S4)
    every = recording_scores(table, drop_partial=False)
    n_partial = every.groupby("source").size().sub(
        per_recording.groupby("source").size(), fill_value=0
    )
    site_of = table.groupby("recording_id")["site"].first()
    names = sorted(per_recording["source"].unique())
    if common:
        counts = per_recording.groupby("recording_id")["source"].nunique()
        shared = set(counts[counts == len(names)].index)
        if not shared:
            raise ValueError("aucun enregistrement évalué par toutes les sources (common=False ?)")
        per_recording = per_recording[per_recording["recording_id"].isin(shared)]
    current = labels_fingerprint(con, cfg)
    fingerprints = table.groupby("source")["fingerprint"].first()
    kinds = table.groupby("source")["kind"].first()
    costs = _encoder_costs(con)
    bench, seed = cfg["benchmark"], cfg["head"]["seed"]
    floor = min(bench["precisions"])

    rows, by_site = [], []
    for name in names:
        part = per_recording[per_recording["source"] == name]
        y, s = part["y"].to_numpy(), part["score"].to_numpy()
        units = part["point"].fillna(part["recording_id"]).to_numpy()  # micro (n° 139)
        folds = part["fold"].to_numpy()
        interval = bootstrap_interval(y, s, units, n_boot=bench["n_boot"], seed=seed)
        row: dict[str, Any] = {
            "source": name,
            "kind": kinds[name],
            "n_recordings": len(part),
            "n_pos": int(y.sum()),
            "n_neg_partial": int(n_partial.get(name, 0)),
            "ap": average_precision(y, s),
            "ap_lo": interval["lo"],
            "ap_hi": interval["hi"],
            "n_units": interval["n_units"],
            "n_boot_valid": interval["n_valid"],
            "ap_fold_mean": fold_mean_ap(y, s, folds)[0],
            "recall_source": "folds" if (folds >= 0).any() else "oracle",
        }
        prevalence = float(y.mean()) if len(y) else float("nan")
        for p in bench["precisions"]:
            # plancher relevé par la part de positifs, comme `evaluate` (S2)
            p_floor = effective_floor(p, prevalence, likelihood_ratio_of(cfg))
            row[f"floor@p{p}"] = p_floor
            recall, threshold = recall_at_precision(y, s, p_floor)
            row[f"recall@p{p}_oracle"] = recall
            if (folds >= 0).any():  # seuil choisi sur les autres folds (n° 140)
                crossed = cross_fitted_recall(y, s, folds, p_floor)
                recall, k, n_pos = crossed["recall"], crossed["k"], crossed["n_pos"]
                decided = crossed["decided"]
            else:  # source sans folds (externe) : seul l'oracle est calculable
                decided = s >= threshold if np.isfinite(threshold) else np.zeros(len(s), bool)
                k, n_pos = int((decided & (y == 1)).sum()), int(y.sum())
            row[f"recall@p{p}"] = recall
            row[f"recall@p{p}_lo"], row[f"recall@p{p}_hi"] = wilson_interval(k, n_pos)
            if p == floor:
                hits = part.assign(hit=decided, site=part["recording_id"].map(site_of))
                for site, group in hits[hits["y"] == 1].groupby("site"):
                    by_site.append(
                        {
                            "source": name,
                            "site": site,
                            "n_pos": len(group),
                            "recall": float(group["hit"].mean()),
                        }
                    )
        encoder = name.split("/")[0]
        row |= costs.get(encoder, {})
        row["up_to_date"] = fingerprints[name] == current
        rows.append(row)
    result = pd.DataFrame(rows).sort_values("ap", ascending=False, kind="stable")
    reference = reference or bench.get("reference") or None
    post_hoc = reference is None
    reference = reference or str(result.iloc[0]["source"])
    if several and reference not in names and f"{reference}{target_part(target)}" in names:
        reference = f"{reference}{target_part(target)}"  # référence commune, à sa cible
    if reference not in names:
        raise ValueError(f"référence inconnue : {reference!r}")
    comparisons, not_compared = [], []
    ref = per_recording[per_recording["source"] == reference].set_index("recording_id")
    for name in names:
        if name == reference:
            continue
        part = per_recording[per_recording["source"] == name].set_index("recording_id")
        shared = part.index.intersection(ref.index)
        if not len(shared):
            continue
        units = part.loc[shared, "point"].fillna(pd.Series(shared, index=shared)).to_numpy()
        differ = int((part.loc[shared, "y"] != ref.loc[shared, "y"]).sum())
        if several and differ:  # S39 : pas la même vérité, pas de comparaison
            not_compared.append({"source": name, "reference": reference, "n_y_discordant": differ})
            continue
        comparisons.append(
            {
                "source": name,
                "reference": reference,
                "n_recordings": len(shared),
                **paired_bootstrap(
                    part.loc[shared, "y"].to_numpy(),
                    part.loc[shared, "score"].to_numpy(),
                    ref.loc[shared, "score"].to_numpy(),
                    units,
                    n_boot=bench["n_boot"],
                    seed=seed,
                ),
            }
        )
    site_table = pd.DataFrame(by_site)
    if not site_table.empty:
        site_table = site_table.pivot_table(index="source", columns="site", values="recall")
    return {
        "table": result.reset_index(drop=True),
        "comparisons": with_holm(pd.DataFrame(comparisons)),
        "by_site": site_table,
        "reference": reference,
        "reference_post_hoc": post_hoc,
        "n_common_recordings": int(per_recording["recording_id"].nunique()),
        "target": target if several else None,
        "excluded": excluded,
        "reserved": used,
        "not_compared": pd.DataFrame(not_compared),
    }
