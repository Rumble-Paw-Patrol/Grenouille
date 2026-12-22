"""Benchmark des têtes (§3, DECISIONS n° 92–93) : toutes les têtes, mêmes fenêtres, mêmes folds.

Têtes comparées sur les embeddings gelés d'un encodeur (`head.METHODS`, `pooling.POOLINGS`) :

| tête | choix de w |
|---|---|
| exemplar_medoid | l'embedding d'une seule fenêtre de référence (recherche par l'exemple) |
| exemplar | le positif d'entraînement le plus proche (recherche par les exemples) |
| knn | plus proche positif − plus proche négatif |
| knn:k=5, exemplar:k=3 | R39 : moyenne des k plus proches ; `:w` = pondérée par 1 / distance |
| simple_prototype | μ₊, moyenne des positifs |
| prototype | μ₊ − μ₋, négatifs annotés (prototype différentiel) |
| logistic | appris (régression logistique) sur l'embedding par défaut |
| logistic_to_prototype | R30 : logistique tirée vers le prototype différentiel |
| lda_shrunk | R31 : LDA à covariance rétrécie (Ledoit-Wolf) |
| gated | R85 : poids de chaque dimension selon la fenêtre (porte de rang faible), torch |
| loss:<nom> | R34, R35 : tête linéaire à une autre perte (`heads/losses.py`) ; `losses` = toutes |
| logistic:<pooling> | appris sur les jetons résumés par `pooling` (max, moyenne + max, gem…) |
| attentive | appris sur les jetons, pondérés par une requête apprise |
| cascade | logistic, puis attentive sur les meilleurs candidats |

Groupes de têtes pour `--methods` : `losses` (logistique + toutes les pertes), `neighbors`
(logistique, prototype et toutes les variantes par similarité, R39), `classiques` (logistique
de référence + les têtes scikit-learn du template : SVM, ridge, forêts, boosting, QDA, LDA,
Bayes naïf, MLP, centroïdes… `kit/heads/classiques.py`), `toutes` (toutes les têtes du
registre qui n'ont pas besoin des jetons ; sans torch, sans celles qui le demandent). Liste et
besoins de chaque tête : `kit/heads/registre.py` (`describe_methods`).

Régularisations (`kit/heads/regularization/`, DECISIONS n° 108) : dans le nom de la tête,
`logistic+R18=16+R19`. Le nom canonique figure dans les tableaux et les scores hors-fold ;
`regularization.variants` ajoute des têtes régularisées à la liste par défaut.

Deux mesures :

1. `run_head_benchmark` : chaque tête en validation croisée groupée par micro, folds communs à
   tous les modèles ; AP et rappel aux précisions plancher, niveaux fenêtre et enregistrement ;
   comparaisons appariées contre la tête de référence (`head.reference`) ; diagnostic du fond
   capté (prototype différentiel contre prototype simple, §3) ; scores hors-fold enregistrés
   (`kit/evaluation/oof.py`).
2. `annotation_curve` : AP sur une unité jugée (point ou site, `head.curve.by`) selon le nombre
   k d'enregistrements positifs de cette unité ajoutés à l'entraînement (k = 0 : transfert
   pur). Hypothèse à tester (notes.md) : le prototype différentiel, qui retire la moyenne du
   site, ferait mieux que le linear probe quand l'unité est peu annotée ; le linear probe
   reprendrait l'avantage avec k. Protocole :
   - pour chaque unité jugée (le point, c'est-à-dire le micro, tant que les positifs viennent
     d'un seul site ; le site quand ils en couvrent plusieurs ; colonne `unit`, jamais une
     cible de `cibles.yaml`), ses enregistrements sont coupés en deux moitiés tirées au hasard
     (positifs et négatifs séparément) : une moitié de test, fixe pour tous les k, et une
     réserve ;
   - l'entraînement = toutes les autres unités + k enregistrements positifs de la réserve, et
     une part proportionnelle de ses négatifs (fenêtres écoutées, n° 231). Les k sont emboîtés
     (k = 2 contient k = 1) ; une unité n'atteint que les k que sa réserve permet ;
   - `repeats` tirages par unité ; C des têtes logistiques choisi une fois par unité, sur les
     autres unités ;
   - écart de chaque tête à la référence, apparié par (unité, tirage) : intervalle par tirage
     avec remise des unités, descriptif ; « significatif » d'après un test de permutation
     des signes des écarts par unité (exact jusqu'à `EXACT_UNITS` unités, tirages au hasard
     au-delà), corrigé de Holm sur toutes les (tête, k), donc jamais sous 6 unités (p minimale
     2/2^n, X7 du troisième tour de l'audit de portabilité) ; l'hypothèse tient si l'écart
     différentiel − logistique est > 0 aux petits k ;
   - AP moyenne par (tête, k) : la figure ne trace que les k atteints par toutes les unités
     jugées, pour que la courbe suive k et non l'unité qui reste (X10) ; le tableau garde les
     autres k avec leur `n_units` (`all_units` faux).
   Plusieurs cibles : la courbe porte sur une cible (`target`, un contre les autres).
"""

from __future__ import annotations

import hashlib
import importlib.util
import sqlite3
from typing import Any

import numpy as np
import pandas as pd

from kit.core.config import config_path
from kit.core.db import encoder_params
from kit.embedding.store import EmbeddingStore
from kit.evaluation.evaluate import (
    MIN_PAIRED_UNITS,
    average_precision,
    cluster_units,
    evaluate,
    likelihood_ratio_of,
    listened_of,
    paired_bootstrap,
    to_recordings,
    with_holm,
)
from kit.evaluation.oof import labels_fingerprint, oof_frame, save_oof
from kit.heads import registre
from kit.heads.attentive import TOKENS_HINT, TokenStore, tokens_note  # noqa: F401
from kit.heads.head import METHODS, calibration_options, choose_C, fit_and_score, oof_scores
from kit.heads.pooling import as_grid, available_poolings, pool
from kit.heads.regularization import (
    Context,
    canonical,
    fold_ids,
    needs_domain,
    needs_pool,
    outside_class,
    parse_head,
    regularizer_for,
    sample_pool,
    selection_estimate,
    store_domain_statistics,
    validate,
    window_classes,
)
from kit.inputs.dataset import (
    embedded_training_set,
    folds_for,
    gap_radius_of,
    intra_point_note,
    recordings_table,
    select_target,
    single_class_error,
)
from kit.inputs.frozen import frozen_recordings
from kit.inputs.labels import TARGET_CODES, resolve_target, target_part

TOKEN_METHODS = registre.TOKEN_METHODS  # attentive, proto_probe, cascade
def is_token_method(spec: str) -> bool:
    """Tête qui demande les jetons : celles de `TOKEN_METHODS` et `logistic:<pooling>`."""
    head = parse_head(spec)[0]
    return head in TOKEN_METHODS or head.startswith("logistic:")


LEVELS = ("window", "recording")
# R39 (DECISIONS n° 115) : k voisins dans la liste par défaut, juste après `knn` ; toutes les
# variantes dans le groupe `neighbors`, pour amorcer un nouveau site avec quelques exemples.
NEIGHBOR_DEFAULTS = ("knn:k=3", "knn:k=5")
NEIGHBORS = (
    "logistic",
    "prototype",
    "exemplar_medoid",
    "exemplar",
    "exemplar:k=3",
    "exemplar:k=5",
    "knn",
    "knn:k=3",
    "knn:k=5",
    "knn:k=10",
    "knn:k=3:w",
    "knn:k=5:w",
    "knn:k=10:w",
)


def head_methods(tokens: np.ndarray | None, variants: list[str] | None = None) -> list[str]:
    """Têtes possibles : celles des embeddings, plus celles des jetons s'il y en a, plus les
    variantes régularisées de la config (`regularization.variants`). Les têtes qui demandent
    torch (`registre.TORCH_METHODS` : gated, dann et les têtes à jetons) sont retirées s'il
    manque ; avant le registre, les têtes à jetons restaient et plantaient à l'entraînement."""
    torch = importlib.util.find_spec("torch") is not None
    base = registre.available([m for m in METHODS if m not in TOKEN_METHODS], torch)
    at = base.index("knn") + 1
    base[at:at] = NEIGHBOR_DEFAULTS
    if tokens is not None:
        base += [f"logistic:{p}" for p in available_poolings(tokens)]
        base += registre.available(TOKEN_METHODS, torch)
    return base + [v for v in variants or [] if v not in base]


def method_groups() -> dict[str, list[str]]:
    """Groupes de têtes de `--methods` (`expand_methods`)."""
    from kit.heads.losses import LOSSES

    return {
        "losses": ["logistic", *(f"loss:{name}" for name in LOSSES)],
        "neighbors": list(NEIGHBORS),
        "classiques": ["logistic", *registre.CLASSIC_METHODS],
        "toutes": registre.available(registre.all_methods(tokens=False)),
    }


def expand_methods(methods: list[str] | None) -> list[str] | None:
    """Groupes de têtes : « losses » → la logistique (référence) et toutes les têtes
    `loss:<nom>` (R34, R35) ; « neighbors » → les têtes par similarité (R39, `NEIGHBORS`) ;
    « classiques » → la logistique (référence) et les têtes scikit-learn du template ;
    « toutes » → toutes les têtes du registre sans jetons (torch : seulement s'il est là).
    Ces groupes ne sont jamais dans la liste par défaut (`head_methods`) : avec Holm sur M
    comparaisons, la plus petite p, 2/(n + 1), doit passer sous α/M, donc `benchmark.n_boot`
    ≥ 2M/α au strict minimum ; à 1 000 tirages et M = 25 (`toutes`), la meilleure tête ne passe
    qu'avec zéro tirage contraire ou indéfini, et plus aucune dès M = 26. Viser ≈ 10 × 2M/α
    (10 000 pour `toutes` : jusqu'à 9 tirages contraires)."""
    if methods is None:
        return None
    groups = method_groups()
    out: list[str] = []
    for spec in methods:
        out += [m for m in groups.get(spec, [spec]) if m not in out]
    return out


def regularization_context(
    con: sqlite3.Connection,
    cfg: dict,
    encoder_id: str,
    data: pd.DataFrame,
    specs: list[str],
    filters: dict | None = None,
) -> Context:
    """Contexte des fenêtres pour les régularisations : groupe, négatifs annotés (R15) et,
    si une tête le demande, statistiques du stock par micro (R19, R20)."""
    by = (cfg.get("regularization", {}) or {}).get("by", "point")
    groups = data[by].astype(str).to_numpy()
    labels = data["label"].to_numpy(dtype=object) if "label" in data else np.full(len(data), None)
    classes = window_classes(labels, data["y"].to_numpy())
    # R15 : négatifs nommés (faux amis, autres espèces…) face au fond écouté (n° 231).
    hard = (data["y"].to_numpy() == 0) & (classes != outside_class("fond"))  # S97
    context = Context(groups, hard, classes=classes)
    store = EmbeddingStore(config_path(cfg, "embeddings"), encoder_id)
    if needs_domain(specs):
        context.domain = store_domain_statistics(con, store, filters, by)
        context.domain_rows = context.domain.rows(groups)
    if needs_pool(specs):  # R81 : réservoir de fenêtres non annotées du stock
        size = int(((cfg.get("regularization", {}) or {}).get("R81") or {}).get("pool", 20000))
        pool, pool_groups = sample_pool(
            con, store, filters, by, set(data["window_id"]), size, cfg["head"]["seed"]
        )
        context.pool, context.pool_groups = pool, pool_groups
        if context.domain is not None:
            context.pool_domain_rows = context.domain.rows(pool_groups)
    return context


def check_head(spec: str, tokens: np.ndarray | None) -> None:
    """Refuse une tête avant tout calcul (X1, X4 du troisième tour de l'audit de portabilité) :
    régularisation sans objet (`validate`, comme `regularizer_for` dans la boucle) ou tête à
    jetons (`is_token_method`, cascade comprise) sans jetons, avec la commande à lancer."""
    head, regs = parse_head(spec)
    validate(head, regs)
    if tokens is None and is_token_method(spec):
        raise ValueError(f"{head} demande les jetons de l'encodeur ({TOKENS_HINT})")


def _inputs(method: str, X: np.ndarray, tokens: np.ndarray | None) -> tuple[str, np.ndarray]:
    """(méthode de `head`, entrée) : `logistic:max` = logistic sur les jetons résumés."""
    if method.startswith("logistic:"):
        if tokens is None:
            raise ValueError(f"{method} demande les jetons de l'encodeur ({TOKENS_HINT})")
        return "logistic", pool(tokens, method.split(":", 1)[1])
    if method in ("attentive", "proto_probe"):
        if tokens is None:
            raise ValueError(f"{method} demande les jetons de l'encodeur ({TOKENS_HINT})")
        return method, tokens
    return method, X


def load_tokens(
    con: sqlite3.Connection, cfg: dict, encoder_id: str, window_ids: list[str]
) -> np.ndarray | None:
    """Jetons des fenêtres, remis en grille temps × fréquence si la config le dit
    (`encoders.models.<nom>.token_grid: {time, freq, order}`)."""
    tokens = TokenStore(config_path(cfg, "tokens"), encoder_id).load(window_ids)
    if tokens is None or tokens.ndim != 3:
        return tokens
    row = con.execute("SELECT name FROM models WHERE model_id = ?", (encoder_id,)).fetchone()
    spec = cfg["encoders"]["models"].get(row[0] if row else "", {}) or {}
    grid = spec.get("token_grid")
    if not grid:
        return tokens
    return as_grid(tokens, int(grid["time"]), int(grid["freq"]), grid.get("order", "time_major"))


def benchmark_data(
    con: sqlite3.Connection,
    cfg: dict,
    encoder_id: str,
    filters: dict | None = None,
    target: str | None = None,
) -> tuple[pd.DataFrame, np.ndarray, np.ndarray | None]:
    """(fenêtres évaluées, embeddings, jetons ou None) : les mêmes que le benchmark des
    encodeurs (labels, jeu gelé exclu). `target` : celles qui jugent cette cible, `y` le sien
    (`dataset.select_target`, S43 de l'audit de portabilité) ; None : toutes, `y` = une cible
    ou non (la réunion à plusieurs cibles)."""
    params = encoder_params(con, encoder_id)
    data, X = embedded_training_set(
        con,
        EmbeddingStore(config_path(cfg, "embeddings"), encoder_id),
        params["window_s"],
        filters=filters,
        exclude_recordings=frozen_recordings(cfg),
        gap_radius_s=gap_radius_of(cfg),
    )
    which = ""
    if target is not None:
        target = resolve_target(target)
        data, X = select_target(data, target, X)
        which = f" (cible {target})" if len(TARGET_CODES) > 1 else ""
    if data["y"].nunique() < 2:
        raise single_class_error(encoder_id, data["y"].to_numpy(), which)
    data = data.assign(dur_s=params["window_s"])
    return data, X, load_tokens(con, cfg, encoder_id, data["window_id"].tolist())


# --- 1. Toutes les têtes en validation croisée ---------------------------------------------------


def run_head_benchmark(
    con: sqlite3.Connection,
    cfg: dict,
    encoder_id: str,
    methods: list[str] | None = None,
    filters: dict | None = None,
    target: str | None = None,
) -> dict[str, Any]:
    """Tableau des têtes, comparaisons à la référence, diagnostic du fond capté, pour une
    cible (`target`, facultative s'il n'y en a qu'une : `labels.resolve_target`) : ses
    positifs contre tout le reste (S43 de l'audit de portabilité : la réunion des cibles
    choisissait la tête sur une autre tâche, portée par la cible fréquente). Plusieurs cibles :
    colonne `target`, scores hors-fold sous `<stock>/<tête>:<cible>`."""
    head_cfg = cfg["head"]
    target = resolve_target(target)
    data, X, tokens = benchmark_data(con, cfg, encoder_id, filters, target)
    variants = (cfg.get("regularization", {}) or {}).get("variants", [])
    methods = expand_methods(methods) or head_methods(tokens, variants)
    for spec in methods:  # X1, X4 : avant la première tête, pas après les autres calculées
        check_head(spec, tokens)
    context = regularization_context(con, cfg, encoder_id, data, methods, filters)
    y = data["y"].to_numpy()
    notes = [hard_negatives_note(context.hard, y)] if any(
        15 in parse_head(m)[1] for m in methods
    ) else []  # fmt: skip
    if intra_point_note(con):  # B22, relecture du lot 9 : le « micro » y est l'enregistrement
        notes.append(intra_point_domain_note(methods))
    if tokens is None:  # F5 : jetons partiels, têtes à jetons retirées sans le dire
        notes.append(tokens_note(cfg, encoder_id, data["window_id"].tolist()))
    groups = data["point"].to_numpy()
    recordings = data["recording_id"].to_numpy()
    listened = listened_of(data)
    gated = data["gated"].to_numpy()
    assignment = folds_for(con, cfg)
    fingerprint = labels_fingerprint(con, cfg)

    rows, scores, folds = [], {}, None
    for spec in methods:
        method, head, regularizer = regularizer_for(spec, cfg, context)
        base, inputs = _inputs(head, X, tokens)
        oof = oof_scores(
            inputs,
            y,
            groups,
            n_splits=head_cfg["n_splits"],
            method=base,
            C_grid=head_cfg["C_grid"],
            seed=head_cfg["seed"],
            gated=gated,
            assignment=assignment,
            tokens=tokens,
            cascade_fraction=head_cfg.get("cascade_fraction", 0.2),
            regularizer=regularizer,
            **calibration_options(cfg),
        )
        scores[method] = oof.values
        folds = oof.folds
        save_oof(
            cfg,
            oof_frame(
                f"{encoder_id}/{method}{target_part(target)}", "encoder_head", data, oof.values,
                assignment, fingerprint, target=target,
            ),  # fmt: skip
        )
        labels = {"encoder_id": encoder_id, "head": method}
        if len(TARGET_CODES) > 1:
            labels["target"] = target
        rows += level_rows(oof, y, recordings, cfg, labels, clusters=groups, listened=listened)
    table = pd.DataFrame(rows).sort_values(["level", "ap"], ascending=[True, False], kind="stable")

    reference = canonical(head_cfg.get("reference", "logistic"))
    comparisons = compare_to_reference(
        scores, reference, y, recordings, cfg, clusters=groups, listened=listened
    )
    # R74, R80 : la variante gagnante doit-elle sa place à la chance ? Choisie fold par fold sur
    # les autres folds, jugée sur le fold.
    selection = (
        selection_estimate(scores, y, fold_ids(len(y), folds), recordings, listened)
        if len(scores) > 1
        else {}
    )
    return {
        "table": table.reset_index(drop=True),
        "comparisons": comparisons,
        "selection": selection,
        "by_positive": by_positive_type(scores, data),
        "background": background_diagnostic(
            scores, y, recordings, cfg, clusters=groups, listened=listened
        ),
        "scores": scores,
        "n_mics": int(len(np.unique(groups))),
        "target": target,
        "notes": [n for n in notes if n],
    }


def hard_negatives_note(hard: np.ndarray, y: np.ndarray) -> str | None:
    """R15 sans effet, dit (S97 de l'audit de portabilité) : tous les négatifs sont nommés
    (Gunshot, Rain, Kwata : que des `custom_…`, aucun fond écouté sans étiquette), ou aucun ;
    le surpoids des négatifs nommés est alors uniforme. None sinon."""
    negative = np.asarray(y).astype(int) == 0
    n, k = int(negative.sum()), int((np.asarray(hard, dtype=bool) & negative).sum())
    if not n or 0 < k < n:
        return None
    which = "tous nommés (aucun fond sans étiquette)" if k == n else "aucun nommé"
    return (
        f"R15 sans effet : des {n} négatifs, {which} ; le surpoids des négatifs nommés est "
        "uniforme (fond : label `background`, `custom_fond` ou aucun)"
    )


DOMAIN_REGULARIZATIONS = (19, 20, 21, 37)  # réglages qui effacent ou modèlent le micro


def intra_point_domain_note(methods: list[str]) -> str | None:
    """R19, R20, R21, R37 sans objet sur un détecteur à un seul point (relecture du lot 9 de
    l'audit de portabilité, B22) : le groupe y est l'enregistrement (`dataset.fold_groups`),
    centrer, normaliser ou retirer ses directions efface l'écart entre enregistrements, qui
    porte alors le signal (sonde : logistic AP 1,0 ; +R19 et +R20 : 0,5). None si aucune
    méthode ne les prend."""
    used = sorted({r for m in methods for r in parse_head(m)[1]} & set(DOMAIN_REGULARIZATIONS))
    if not used:
        return None
    names = ", ".join(f"R{r}" for r in used)
    return (
        f"{names} sans objet ici : détecteur à un seul point, le « micro » de ces réglages est "
        "l'enregistrement ; ils effacent l'écart entre enregistrements, qui porte le signal "
        "(juger les têtes sans eux)"
    )


def level_rows(
    oof,
    y: np.ndarray,
    recordings: np.ndarray,
    cfg: dict,
    labels: dict[str, Any],
    clusters: np.ndarray | None = None,
    listened: np.ndarray | None = None,
) -> list[dict[str, Any]]:
    """Une ligne de métriques par niveau (fenêtres, enregistrements) pour des scores hors-fold :
    AP poolée et son intervalle, rappels, `ap_fold_mean` (AP moyenne par fold, n° 133) et, si
    les folds ont été recalibrés (`benchmark.fold_calibration`), `ap_raw` : l'AP poolée des
    scores d'avant la recalibration (n° 135). `clusters` (micro de chaque fenêtre) : unité du
    bootstrap (n° 139). `listened` : part écoutée de l'enregistrement de chaque fenêtre, les
    négatifs écoutés en partie ne sont pas jugés au niveau enregistrement (S4)."""
    bench, seed = cfg["benchmark"], cfg["head"]["seed"]
    fids = fold_ids(len(y), oof.folds)
    rows = []
    for level in LEVELS:
        metrics = evaluate(
            oof.values,
            y,
            recordings,
            level=level,
            precisions=tuple(bench["precisions"]),
            min_likelihood_ratio=likelihood_ratio_of(cfg),  # S2
            n_boot=bench["n_boot"],
            seed=seed,
            folds=fids,
            clusters=clusters,
            listened=listened,
        )
        if getattr(oof, "raw", None) is not None:
            metrics["ap_raw"] = evaluate(
                oof.raw, y, recordings, level=level, n_boot=0, listened=listened
            )["ap"]
        rows.append(labels | metrics)
    return rows


def by_positive_type(
    scores: dict[str, np.ndarray], data: pd.DataFrame, min_windows: int = 5
) -> pd.DataFrame:
    """AP de chaque tête par type de positif (label `blanci_solo`, `blanci_chorus`, `blanci`) :
    ses positifs de ce type contre tous les négatifs, au niveau fenêtre. Une tête peut classer
    les mâles seuls et mal les chœurs, ou l'inverse (R43 : attention piquée ou diffuse). Les
    types de moins de `min_windows` fenêtres sont omis."""
    if "label" not in data:
        return pd.DataFrame()
    y = data["y"].to_numpy()
    labels = data["label"].to_numpy(dtype=object)
    kinds = pd.Series(labels[y == 1]).value_counts()
    rows = []
    for kind, count in kinds.items():
        if count < min_windows:
            continue
        mask = (y == 0) | (labels == kind)
        for head, values in scores.items():
            rows.append(
                {
                    "head": head,
                    "positive_type": kind,
                    "n_pos": int(count),
                    "ap": average_precision(y[mask], np.asarray(values)[mask]),
                }
            )
    return pd.DataFrame(rows)


# Colonnes du tableau des comparaisons à la référence (`paired_bootstrap`, puis `with_holm`).
COMPARISON_COLUMNS = [
    "head", "reference", "diff", "lo", "hi", "significant", "p", "n_valid", "p_holm",
    "significant_holm",
]  # fmt: skip


def compare_to_reference(
    scores: dict[str, np.ndarray],
    reference: str,
    y: np.ndarray,
    recordings: np.ndarray,
    cfg: dict,
    clusters: np.ndarray | None = None,
    listened: np.ndarray | None = None,
) -> pd.DataFrame:
    """Chaque tête contre la référence, au niveau enregistrement, bootstrap apparié (§6) : on
    tire des micros entiers avec `clusters` (micro de chaque fenêtre), sinon des
    enregistrements ; p-valeurs corrigées de Holm sur toutes les têtes (n° 139). Sans autre
    tête que la référence (benchmark d'une seule tête), ou sans la référence : tableau vide,
    mais avec ses colonnes (`COMPARISON_COLUMNS`), pour que le CSV écrit se relise."""
    if reference not in scores or len(scores) < 2:
        return pd.DataFrame(columns=COMPARISON_COLUMNS)
    rows = []
    for method, values in scores.items():
        if method == reference:
            continue
        labels, a, b, units = _pair(values, scores[reference], y, recordings, listened)
        result = paired_bootstrap(
            labels,
            a,
            b,
            cluster_units(units, recordings, clusters),
            n_boot=cfg["benchmark"]["n_boot"],
            seed=cfg["head"]["seed"],
        )
        rows.append({"head": method, "reference": reference, **result})
    return with_holm(pd.DataFrame(rows))


def background_diagnostic(
    scores: dict[str, np.ndarray],
    y: np.ndarray,
    recordings: np.ndarray,
    cfg: dict,
    clusters: np.ndarray | None = None,
    listened: np.ndarray | None = None,
) -> dict[str, Any]:
    """Le fond sonore pollue-t-il l'embedding ? (§3, notes.md)

    Si prototype simple et différentiel classent pareil, l'ambiance des micros ne pollue pas ;
    si le différentiel fait nettement mieux (intervalle apparié au-dessus de zéro), elle pollue.
    """
    if not {"prototype", "simple_prototype"} <= set(scores):
        return {}
    labels, a, b, units = _pair(
        scores["prototype"], scores["simple_prototype"], y, recordings, listened
    )
    result = paired_bootstrap(
        labels,
        a,
        b,
        cluster_units(units, recordings, clusters),
        n_boot=cfg["benchmark"]["n_boot"],
        seed=cfg["head"]["seed"],
    )
    if 0 < result["n_units"] < MIN_PAIRED_UNITS:  # X9 : pas jugé, donc rien à en dire
        verdict = f"non jugé : {result['n_units']} unités, il en faut au moins {MIN_PAIRED_UNITS}"
    elif result["significant"] and result["diff"] > 0:
        verdict = "le fond sonore pollue l'embedding : retrancher les négatifs annotés aide"
    elif result["significant"]:
        verdict = "le prototype simple fait mieux : le différentiel retire aussi du chant"
    else:
        verdict = "pas d'écart net : le fond sonore ne pollue pas le classement"
    return result | {"verdict": verdict}


def _pair(
    a: np.ndarray,
    b: np.ndarray,
    y: np.ndarray,
    recordings: np.ndarray,
    listened: np.ndarray | None = None,
):
    rec_a = to_recordings(a, y, recordings, listened=listened)
    rec_b = to_recordings(b, y, recordings, listened=listened).set_index("recording_id")
    return (
        rec_a["y"].to_numpy(),
        rec_a["score"].to_numpy(),
        rec_b.loc[rec_a["recording_id"], "score"].to_numpy(),
        rec_a["recording_id"].to_numpy(),
    )


# --- 2. Courbe selon le nombre d'annotations de l'unité jugée (point ou site) ---------------------


CURVE_UNITS = ("point", "site")  # unités jugées par `annotation_curve` (`by`)


def _stable_id(text: str) -> int:
    """Entier stable d'un nom (hash() de Python change à chaque lancement)."""
    return int(hashlib.sha256(text.encode("utf-8")).hexdigest()[:8], 16)


def _half(items: list[str], rng: np.random.Generator) -> tuple[list[str], list[str]]:
    """(test, réserve) : moitié au hasard, le test prend l'élément impair."""
    items = list(items)
    rng.shuffle(items)
    cut = (len(items) + 1) // 2
    return items[:cut], items[cut:]


def annotation_curve(
    con: sqlite3.Connection,
    cfg: dict,
    encoder_id: str,
    methods: list[str] | None = None,
    k_grid: list[int] | None = None,
    repeats: int | None = None,
    by: str | None = None,
    level: str = "recording",
    target: str | None = None,
) -> dict[str, pd.DataFrame]:
    """Courbe d'apprentissage par unité jugée, point ou site (`by`, voir le module). Renvoie
    `runs` (une ligne par tête, unité `unit`, tirage et k), `summary` (moyenne par tête et k,
    `n_units`, `all_units` ; `attrs` : `by`, `k_grid`, `n_units_total`) et `gaps` (écart
    apparié de chaque tête à la référence, par k, intervalle par tirage avec remise, `p`,
    `p_holm`, `significant`). `target` : la cible jugée, facultative s'il n'y en a qu'une
    (D20 et S43 de l'audit de portabilité : « cible » désignait les points, et la courbe la
    réunion des cibles)."""
    head_cfg = cfg["head"]
    curve = head_cfg.get("curve", {}) or {}
    methods = expand_methods(methods) or list(curve.get("methods", ["prototype", "logistic"]))
    k_grid = sorted(k_grid or curve.get("k", [0, 1, 2, 5, 10, 20]))
    repeats = repeats or int(curve.get("repeats", 5))
    by = by or curve.get("by", "point")
    if by not in CURVE_UNITS:  # X11 : « micro » finissait en KeyError
        raise ValueError(
            f"unité jugée « {by} » inconnue : {' ou '.join(CURVE_UNITS)} (le micro est le "
            "point d'écoute : --by point)"
        )
    seed = head_cfg["seed"]

    target = resolve_target(target)
    data, X, tokens = benchmark_data(con, cfg, encoder_id, target=target)
    open_rows = ~data["gated"].to_numpy()
    data, X = data[open_rows].reset_index(drop=True), X[open_rows]
    tokens = tokens[open_rows] if tokens is not None else None
    context = regularization_context(con, cfg, encoder_id, data, methods)
    heads = {spec: regularizer_for(spec, cfg, context) for spec in methods}
    y = data["y"].to_numpy()
    units_of = data[by].astype(str).to_numpy()
    recordings = data["recording_id"].to_numpy()
    if by == "point" and intra_point_note(con):  # X3 : le point, pas le groupe des folds (B22)
        points = recordings_table(con).set_index("recording_id")["point"].astype(str)
        units_of = points.loc[recordings].to_numpy()
    if len(set(units_of)) < 2:  # X3 : avant, « aucune unité n'a deux positifs »
        raise ValueError(
            f"la courbe juge le transfert vers une unité ({by}) non vue : il en faut au moins "
            f"deux, ce détecteur n'en a qu'une ({units_of[0] if len(units_of) else '—'})"
        )
    listened = listened_of(data)  # négatifs écoutés en partie : pas jugés (S4)
    groups = data["point"].to_numpy()

    kind = np.where(y == 1, "pos", "neg")
    rec_kind = (
        pd.DataFrame({"recording_id": recordings, "kind": kind, "unit": units_of})
        .assign(rank=lambda d: d["kind"].map({"pos": 0, "neg": 1}))
        .sort_values("rank")
        .drop_duplicates("recording_id")  # un enregistrement à positif est « pos »
    )
    runs = []
    skipped = {"pos": 0, "others": 0}  # X3 : pourquoi une unité n'est pas jugée
    for unit in sorted(set(units_of)):
        mine = rec_kind[rec_kind["unit"] == unit]
        pos = mine.loc[mine["kind"] == "pos", "recording_id"].tolist()
        if len(pos) < 2:  # il faut au moins un positif en test et un en réserve
            skipped["pos"] += 1
            continue
        others = np.flatnonzero(units_of != unit)
        if len(np.unique(y[others])) < 2:
            skipped["others"] += 1
            continue
        # C de chaque tête, choisi une fois par unité sur les autres unités (régularisations
        # comprises : ACP et INLP ajustées sur ces mêmes fenêtres).
        C_of = {}
        for spec, (_, head, regularizer) in heads.items():
            name, inputs = _inputs(head, X, tokens)
            C_of[spec] = choose_C(
                name,
                inputs,
                y,
                groups,
                others,
                head_cfg["C_grid"],
                head_cfg["n_splits"],
                seed,
                regularizer,
            )
        for r in range(repeats):
            rng = np.random.default_rng([seed, r, _stable_id(unit)])
            test_pos, pool_pos = _half(pos, rng)
            neg = mine.loc[mine["kind"] == "neg", "recording_id"].tolist()
            test_neg, pool_neg = _half(neg, rng)
            test = np.flatnonzero(np.isin(recordings, test_pos + test_neg))
            if len(np.unique(y[test])) < 2:
                continue
            base = others
            for k in k_grid:
                if k > len(pool_pos):
                    break
                n_neg = round(len(pool_neg) * k / len(pool_pos)) if pool_pos else 0
                support = pool_pos[:k] + pool_neg[:n_neg]
                train = np.concatenate([base, np.flatnonzero(np.isin(recordings, support))])
                for spec, (method, head, regularizer) in heads.items():
                    name, inputs = _inputs(head, X, tokens)
                    values = fit_and_score(
                        name,
                        inputs,
                        y,
                        groups,
                        train,
                        test,
                        C=C_of[spec],
                        seed=seed,
                        tokens=tokens,
                        cascade_fraction=head_cfg.get("cascade_fraction", 0.2),
                        regularizer=regularizer,
                    )
                    runs.append(
                        {
                            "head": method,
                            "unit": unit,
                            "repeat": r,
                            "k": k,
                            "ap": _ap(
                                values,
                                y[test],
                                recordings[test],
                                level,
                                None if listened is None else listened[test],
                            ),
                            "n_test_pos_recordings": len(test_pos),
                            "n_support_neg_recordings": n_neg,
                        }
                    )
    runs = pd.DataFrame(runs)
    if runs.empty:
        raise ValueError(f"aucune unité ({by}) jugée : {_curve_skipped(skipped, by)}")
    reference = canonical(head_cfg.get("reference", "logistic"))
    summary = _curve_summary(runs)
    # unité, grille et unités jugées, pour la figure et le rapport (X10, X14)
    summary.attrs.update(by=by, k_grid=list(k_grid), n_units_total=int(runs["unit"].nunique()))
    return {
        "runs": runs,
        "summary": summary,
        "gaps": _curve_gaps(runs, reference, cfg["benchmark"]["n_boot"], seed),
    }


def _curve_skipped(skipped: dict[str, int], by: str) -> str:
    """Raisons des unités sautées par `annotation_curve` (X3 du troisième tour de l'audit de
    portabilité) : moins de deux enregistrements positifs, autres unités sans les deux classes
    pour l'entraînement, ou test sans les deux classes à chaque tirage."""
    parts = []
    if skipped["pos"]:
        parts.append(f"{skipped['pos']} sans deux enregistrements positifs")
    if skipped["others"]:
        parts.append(
            f"{skipped['others']} dont les autres unités ({by}) n'ont pas positifs et négatifs "
            "pour l'entraînement"
        )
    return " ; ".join(parts) or "aucun tirage de test n'a positifs et négatifs"


def _ap(
    scores: np.ndarray,
    y: np.ndarray,
    recordings: np.ndarray,
    level: str,
    listened: np.ndarray | None = None,
) -> float:
    if level == "recording":
        rec = to_recordings(scores, y, recordings, listened=listened)
        return average_precision(rec["y"].to_numpy(), rec["score"].to_numpy())
    return average_precision(y, scores)


def _curve_summary(runs: pd.DataFrame) -> pd.DataFrame:
    """AP moyenne par (tête, k), `n_units` unités ; `all_units` : toutes les unités jugées y
    sont (X10 du troisième tour de l'audit de portabilité : sans quoi la moyenne d'un grand k
    ne porte que sur les unités riches)."""
    total = runs["unit"].nunique()
    out = (
        runs.groupby(["head", "k"])
        .agg(
            ap_mean=("ap", "mean"),
            ap_sd=("ap", "std"),
            n_runs=("ap", "count"),
            n_units=("unit", "nunique"),
        )
        .reset_index()
    )
    return out.assign(all_units=out["n_units"] == total)


def curve_k_note(summary: pd.DataFrame) -> str | None:
    """Phrase du rapport de `heads-curve` sur les k demandés (`summary.attrs["k_grid"]`) qui
    manquent, aucune unité n'ayant assez de positifs en réserve, ou qui ne portent que sur une
    partie des unités jugées : ceux-là ne sont pas tracés, leur moyenne suit l'unité qui reste
    et non k (X10 du troisième tour de l'audit de portabilité). None si tous sont complets."""
    if summary.empty:
        return None
    by = summary.attrs.get("by", "point")
    per_k = summary.groupby("k")["n_units"].max()
    total = int(summary.attrs.get("n_units_total", per_k.max()))
    missing = [k for k in summary.attrs.get("k_grid", []) if k not in per_k.index]
    partial = [f"k={k} ({n} sur {total})" for k, n in per_k.items() if n < total]
    parts = []
    if missing:
        parts.append(
            "k sautés, aucune unité n'ayant assez d'enregistrements positifs en réserve : "
            + ", ".join(str(k) for k in missing)
        )
    if partial:
        parts.append(
            f"k jugés sur une partie des unités ({by}) seulement, gardés dans le tableau mais "
            "pas tracés (leur moyenne suit les unités qui restent) : " + ", ".join(partial)
        )
    return " ; ".join(parts) + "." if parts else None


# Test des signes de `heads-curve` : exact jusqu'à ce nombre d'unités (2^20 signes, 2^19 par
# symétrie), au hasard au-delà.
EXACT_UNITS = 20


def _flip_draws(n_comparisons: int, alpha: float = 0.05) -> int:
    """Tirages du test des signes au-delà de `EXACT_UNITS` unités : 100 × M/α pour M comparaisons
    corrigées de Holm, au moins 10 000. La plus petite p, 1/(tirages + 1), reste ainsi cent fois
    sous le seuil α/M. Sans rapport avec `benchmark.n_boot` : à 1 000 tirages, aucun « * »
    n'était possible dès 51 comparaisons (relecture du lot N-bancs, X7)."""
    return max(10_000, int(np.ceil(100 * n_comparisons / alpha)))


def _flip_p_min(n_units: int, n_comparisons: int, alpha: float = 0.05) -> float:
    """Plus petite p que `_sign_flip_p` peut rendre sur `n_units` unités."""
    exact = 2 / 2**n_units
    if n_units <= EXACT_UNITS:
        return exact
    return max(exact, 1 / (_flip_draws(n_comparisons, alpha) + 1))


def _sign_flip_p(values: np.ndarray, n_draws: int, rng: np.random.Generator) -> float:
    """p-valeur bilatérale du test de permutation des signes de la moyenne de `values` (un
    écart par unité) : exacte jusqu'à `EXACT_UNITS` unités (2^n signes), sinon `n_draws` tirages
    au hasard ((nombre + 1) / (n_draws + 1)). La plus petite p exacte est 2/2^n : 0,5 à 2 unités,
    0,0625 à 5, 0,031 à 6 (X7 du troisième tour de l'audit de portabilité). NaN sous 2 unités."""
    v = np.asarray(values, dtype=float)
    n = len(v)
    if n < 2:
        return float("nan")
    observed = abs(v.sum()) * (1 - 1e-9) - 1e-12  # égalités comptées malgré les arrondis
    if n <= EXACT_UNITS:
        sums = v[:1]  # signe de la première unité fixé : l'autre moitié est symétrique
        for x in v[1:]:
            sums = np.concatenate([sums + x, sums - x])
        return float((np.abs(sums) >= observed).mean())
    sums = np.zeros(n_draws)
    for x in v:  # unité par unité : la mémoire ne suit que le nombre de tirages
        sums += x * (2.0 * rng.integers(0, 2, n_draws, dtype=np.int8) - 1.0)
    hits = int((np.abs(sums) >= observed).sum())
    return (hits + 1) / (n_draws + 1)


def _curve_gaps(runs: pd.DataFrame, reference: str, n_boot: int, seed: int) -> pd.DataFrame:
    """Écart moyen AP(tête) − AP(référence) par k, apparié par (unité jugée, tirage). `lo`,
    `hi` : intervalle par tirage avec remise des unités, descriptif (avec n unités, il tombe
    vers [min ; max]). `p` : test de permutation des signes des écarts par unité
    (`_sign_flip_p`, `_flip_draws` tirages au-delà de `EXACT_UNITS` unités) ; `p_holm` :
    corrigée de Holm sur toutes les (tête, k) du tableau ;
    `significant` : p_holm < 0,05, donc jamais sous 6 unités (X7 du troisième tour de l'audit
    de portabilité ; avant, l'intervalle seul, sans Holm : « significatif » une fois sur deux
    à 2 unités sans écart réel) ; une seule unité, jamais significatif (T10)."""
    if reference not in set(runs["head"]):
        return pd.DataFrame()
    wide = runs.pivot_table(index=["unit", "repeat", "k"], columns="head", values="ap")
    rng = np.random.default_rng(seed)
    signs = np.random.default_rng(seed)  # à part : les intervalles ne bougent pas avec le test
    rows, gaps = [], []
    for method in [m for m in wide.columns if m != reference]:
        diff = (wide[method] - wide[reference]).dropna().rename("gap").reset_index()
        for k, part in diff.groupby("k"):
            per_unit = part.groupby("unit")["gap"].mean().to_numpy()
            if not len(per_unit):
                continue
            boots = [
                rng.choice(per_unit, len(per_unit), replace=True).mean()
                for _ in range(max(1, n_boot))
            ]
            lo, hi = np.quantile(boots, [0.025, 0.975])
            gaps.append(per_unit)
            rows.append(
                {
                    "head": method,
                    "reference": reference,
                    "k": int(k),
                    "gap": float(per_unit.mean()),
                    "lo": float(lo),
                    "hi": float(hi),
                    "n_units": len(per_unit),
                }
            )
    # tirages réglés sur le nombre de comparaisons, connu seulement ici
    draws = _flip_draws(sum(len(g) >= 2 for g in gaps))
    p_values = [_sign_flip_p(g, draws, signs) for g in gaps]
    out = with_holm(pd.DataFrame(rows).assign(p=p_values))
    if out.empty:
        return out
    return out.assign(significant=out["significant_holm"].fillna(False).astype(bool)).drop(
        columns="significant_holm"
    )


def curve_reach_note(gaps: pd.DataFrame, alpha: float = 0.05) -> str | None:
    """Phrase du rapport de `heads-curve` quand aucun écart ne peut être dit significatif, faute
    d'unités pour ce nombre de comparaisons : la plus petite p d'un test des signes sur n unités
    est 2/2^n (`_flip_p_min`, tirages au hasard compris), que Holm multiplie par M (à M = 48, il
    faut 11 unités). « Aucun « * » » n'y dit alors rien des têtes (X7 ; même souci que
    `evaluate.holm_reach`). None sinon."""
    judged = gaps[gaps["p"].notna()] if "p" in gaps else gaps
    if judged.empty:
        return None
    m, n = len(judged), int(judged["n_units"].max())
    if _flip_p_min(n, m, alpha) * m < alpha:
        return None
    needed = next(k for k in range(2, 64) if _flip_p_min(k, m, alpha) * m < alpha)
    return (
        f"Holm sur {m} comparaisons, {n} unités au plus : aucun écart ne peut être dit "
        f"significatif, quel que soit l'écart ; il faut au moins {needed} unités, ou moins de "
        "têtes et de k (`--methods`, `--k`)."
    )


def plot_curve(summary: pd.DataFrame, path) -> bool:
    """Courbe AP moyenne contre k, une ligne par tête (PNG), sur les seuls k atteints par toutes
    les unités jugées (`all_units`, X10) ; l'unité (`summary.attrs["by"]`, point par défaut) et
    leur nombre dans les axes et la légende (X14). Faux si matplotlib manque."""
    try:
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        return False
    by = summary.attrs.get("by", "point")
    shown = summary[summary["all_units"]] if "all_units" in summary else summary
    n_units = int(shown["n_units"].max()) if len(shown) else 0
    fig, ax = plt.subplots(figsize=(7, 4))
    for head, part in shown.groupby("head"):
        ax.errorbar(
            part["k"], part["ap_mean"], yerr=part["ap_sd"], marker="o", capsize=3, label=head
        )
    ax.set_xlabel(f"enregistrements positifs annotés de l'unité jugée ({by}) : k")
    ax.set_ylabel(f"AP moyenne sur {n_units} unités ({by})")
    ax.set_xscale("symlog", linthresh=1)
    ax.legend()
    fig.tight_layout()
    fig.savefig(path, dpi=120)
    plt.close(fig)
    return True
