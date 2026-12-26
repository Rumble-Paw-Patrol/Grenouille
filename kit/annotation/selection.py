"""Outil de sélection des candidats à écouter (§5, DECISIONS n° 99) : toutes les méthodes, une
sortie.

Chaque méthode rend une file au format du poste d'annotation (`workbench.CANDIDATE_COLUMNS` :
recording_id, path, site, mic_id, start_utc, offset_s, dur_s, score, reason, source), écrite
en `paths.reports/files/<nom>/candidats.csv` (avec un `LISEZMOI.md`) et ouverte telle quelle
par `kit … annotate`. La colonne `source` suit la fenêtre jusqu'au label : on saura quelle
méthode a trouvé quoi.

- `active` : file 60-20-20 (incertains, meilleurs scores, aléatoire stratifié micro × heure),
  proportions réglables ; baseline, plus d'aléatoire en début d'entraînement ; `quota_point`,
  facultatif, limite les enregistrements qu'un score choisit sur un même point d'écoute ;
- `positive_mining` : fenêtres proches des positifs, moins les négatifs annotés ; positifs
  faciles, amorcer un nouveau site ;
- `coverage` : les fenêtres les plus éloignées de tout ce qui est déjà annoté (k-centres) ;
  YAPAT fait maison, version automatique : écouter ce qu'on n'a jamais entendu ;
- `cluster` : une dizaine de fenêtres par groupe HDBSCAN ; `label_cluster` étiquette ensuite
  le groupe entier s'il est homogène (négatifs en volume, positifs si un groupe est pur) ;
- `audit` : enregistrements entiers tirés au hasard (micro × heure) ; seule mesure du rappel
  indépendante de tout détecteur ;
- `random` : fenêtres au hasard (site × micro, heures de pic) ; faux négatifs confiants ;
- `negative_mining` : scores élevés là où A. blanci est improbable, ou fenêtres proches des
  faux amis annotés ; apprendre les confusions ;
- `phenology` : template — heures de pic et saison haute d'abord, une part hors strates ;
- `suspects` : détections isolées (statut « suspect ») ; faux positifs probables ou chant
  ponctuel ;
- `gaps` : le miroir — fenêtres négatives encadrées de positives (DECISIONS n° 102) ; mode
  `scores` : trous du modèle dans un chant (faux négatifs du modèle : positifs difficiles) ;
  mode `labels` : négatifs annotés entre deux positifs annotés, à réécouter.

**Points d'écoute de test.** Une file sert à l'entraînement : `select_candidates` retire avant le
choix les enregistrements des points d'écoute que le plan réserve au test
(`inputs/frozen.reserved_recordings`), et la file garde sa taille. Les écouter là userait le test :
choisis par un modèle ou par leur ressemblance avec les positifs, ils n'en seraient plus un
échantillon au hasard. `plan.hold_out_test: false` lève la garde ; sans partition écrite, rien ne
change. Les extraits à réécouter suivent la même règle s'ils sont choisis par un modèle : on ne
corrigerait que ce que ce modèle-là conteste, et la mesure pencherait en sa faveur. Seule
exception, `gaps` en mode `labels` : aucun modèle ne choisit, les annotations seules désignent
l'extrait à revoir, et la correction vaut de la même façon pour tous les modèles jugés ensuite.
Limite : ce mode ne revoit que des négatifs proches de positifs, il peut donc ajouter des
positifs au test, jamais en retirer.

La carte des embeddings (projection 2-D, `embedding_map`) sert au poste d'annotation : on y
choisit à la main une zone à écouter (YAPAT fait maison, sélection interactive). YAPAT lui-même
(Docker, PostgreSQL, embeddings BirdNET, licence non commerciale) reste un outil externe ;
`export_clips` prépare des extraits à écouter dans un autre logiciel. On n'annote que dans le
poste, en y traçant des fenêtres temps-fréquence.
"""

from __future__ import annotations

import inspect
import json
import math
import sqlite3
from collections.abc import Callable, Collection
from datetime import datetime
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from kit.annotation.workbench import (
    CANDIDATE_COLUMNS,
    _drop_labelled,
    _round_robin,
    _unheard_offsets,
    annotated_recordings,
    annotation_status,
)
from kit.core.config import config_path
from kit.core.db import encoder_params
from kit.core.heures import in_hours, local_datetimes, utc_offsets
from kit.embedding.index import l2_normalize, search
from kit.embedding.store import EmbeddingStore, gated_mask
from kit.inputs.dataset import current_labels, embedded_training_set, recordings_table
from kit.inputs.labels import config_for

SELECTION_METHODS = (
    "active",
    "positive_mining",
    "coverage",
    "cluster",
    "audit",
    "random",
    "negative_mining",
    "phenology",
    "suspects",
    "gaps",
)
# Méthodes qui lisent une cible (`target`, option `--cible`) ; les autres la refusent (F26 de
# l'audit de portabilité : avalée sans erreur, elle s'écrivait dans le LISEZMOI de la file).
READS_TARGET = ("active", "positive_mining", "negative_mining", "phenology", "suspects", "gaps")
# Méthodes qui lisent un stock d'embeddings (le poste y ajoute sa carte).
NEEDS_ENCODER = (
    "active",
    "positive_mining",
    "coverage",
    "cluster",
    "negative_mining",
    "suspects",
)


def _store(cfg: dict, encoder_id: str) -> EmbeddingStore:
    return EmbeddingStore(config_path(cfg, "embeddings"), encoder_id)


def _finish(
    con: sqlite3.Connection,
    frame: pd.DataFrame,
    reason,
    source: str,
    drop_labelled: bool = True,
) -> pd.DataFrame:
    """Colonnes du poste d'annotation (chemin, site, micro, heure lus en base) + colonnes en
    plus (groupe, coordonnées de carte) ; fenêtres déjà étiquetées retirées. `reason` : texte,
    ou série alignée sur `frame`."""
    if frame.empty:
        return pd.DataFrame(columns=CANDIDATE_COLUMNS)
    frame = frame.assign(reason=reason, source=source)
    if "score" not in frame:
        frame["score"] = np.nan
    info = recordings_table(con)[["recording_id", "path", "site", "mic_id", "start_utc"]]
    frame = frame.drop(columns=[c for c in ("path", "site", "mic_id", "start_utc") if c in frame])
    out = frame.merge(info, on="recording_id", how="left")
    out = out.assign(offset_s=out["offset_s"].astype(float).round(2))
    if drop_labelled:  # une réécoute (mode labels des trous) garde les fenêtres étiquetées
        out = _drop_labelled(con, out)
    extra = [c for c in ("cluster", "encoder_id", "x", "y") if c in out.columns]
    return out[CANDIDATE_COLUMNS + extra].reset_index(drop=True)


def _best_unheard(con: sqlite3.Connection, windows: pd.DataFrame, n: int) -> pd.DataFrame:
    """Les `n` meilleures fenêtres jamais écoutées de `windows` (colonne `score`), une par
    enregistrement. Les écoutées sortent avant de garder la meilleure de chaque enregistrement :
    une fois celle-ci écoutée, la suivante du même enregistrement se propose à son tour.

    Seuls les enregistrements écoutés en partie sont comparés aux annotations, et seulement pour
    leurs fenêtres d'assez bon score pour entrer dans la file : `windows` peut couvrir tout le
    stock."""
    windows = windows.assign(offset_s=windows["offset_s"].astype(float).round(2))

    def best(frame: pd.DataFrame) -> pd.DataFrame:
        ranked = frame.sort_values("score", ascending=False, kind="stable")
        return ranked.drop_duplicates("recording_id").head(n)

    known = windows["recording_id"].isin(annotated_recordings(con)[0])
    fresh, partly = best(windows[~known]), windows[known]
    if n > 0 and len(fresh) == n:
        partly = partly[partly["score"] >= fresh["score"].min()]
    free = _drop_labelled(con, partly)
    return best(pd.concat([fresh, free])) if len(free) else fresh


def _fill(
    find: Callable[[int], pd.DataFrame], finish: Callable[[pd.DataFrame], pd.DataFrame],
    n: int, k: int,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(voisines trouvées, celles que `finish` garde) d'une recherche par similarité :
    `find(k)` rend les `k` plus proches, et `k` est multiplié par 4 tant que `finish` en garde
    moins de `n` et que le stock n'est pas épuisé. Chaque tour relit le stock : partir d'un `k`
    assez grand pour qu'un seul suffise d'ordinaire."""
    while True:
        found = find(k)
        kept = finish(found)
        if len(kept) >= n or len(found) < k:
            return found, kept
        k *= 4


def _enlarged(
    con: sqlite3.Connection, n: int, exclude: Collection[str], site: str | None = None
) -> int:
    """`n` agrandi pour qu'il en reste environ `n` une fois retirés les enregistrements
    `exclude`, d'après leur part de l'inventaire (du site) ; au plus 4 fois `n`."""
    if not exclude:
        return n
    rec = recordings_table(con)
    if site:
        rec = rec[rec["site"] == site]
    kept = float((~rec["recording_id"].isin(exclude)).mean()) if len(rec) else 1.0
    return math.ceil(n / max(kept, 0.25))


def _open_sample(
    con: sqlite3.Connection, cfg: dict, encoder_id: str, n: int, site: str | None, seed: int,
    exclude: Collection[str],
) -> tuple[pd.DataFrame, np.ndarray]:
    """Échantillon d'environ `n` fenêtres du stock qui ont un embedding, jamais plus, sans celles
    des enregistrements `exclude`. Leur part est compensée d'avance (`_enlarged`), d'après
    l'inventaire ; s'ils sont moins encodés que les autres, il en reste trop : un tirage au hasard
    ramène à `n`. ValueError s'il n'en reste aucune, qui dit si c'est faute de stock ou parce que
    tout est au test."""
    meta, X = _store(cfg, encoder_id).sample(
        _enlarged(con, n, exclude, site), filters={"site": site} if site else None, seed=seed
    )
    embedded = ~gated_mask(meta)
    where = encoder_id + (f", site {site}" if site else "")
    if not embedded.any():
        raise ValueError(f"aucun embedding pour {where}")
    keep = embedded & ~meta["recording_id"].isin(exclude).to_numpy()
    if not keep.any():
        raise ValueError(
            f"tous les embeddings de {where} viennent de points d'écoute réservés au test : aucun "
            "à proposer à l'écoute (`plan.hold_out_test: false` lève la garde)"
        )
    if keep.sum() > n:
        rows = np.random.default_rng(seed).choice(np.flatnonzero(keep), size=n, replace=False)
        keep = np.isin(np.arange(len(keep)), rows)
    return meta[keep].reset_index(drop=True), X[keep]


def _head_model(
    con: sqlite3.Connection,
    encoder_id: str,
    version: str,
    target: str | None = None,
    cfg: dict | None = None,
) -> tuple[str, dict]:
    """(identifiant, paramètres) de la tête d'une cible du détecteur (`target`, facultative
    s'il n'y en a qu'une) : ses scores sont rangés sous cet identifiant."""
    from kit.service import head_id, load_head

    _, params = load_head(con, encoder_id, version, target, cfg=cfg)
    return head_id(encoder_id, params["version"], params["target"]), params


def _best_windows(con: sqlite3.Connection, model_id: str, recording_ids) -> pd.DataFrame:
    """Fenêtre de score maximal de chaque enregistrement (celle qu'on écoute d'abord)."""
    from kit.service import _in_chunks

    rows = _in_chunks(
        con,
        "SELECT w.recording_id, w.offset_s, w.dur_s, s.score FROM scores s "
        "JOIN windows w USING (window_id) WHERE s.model_id = '"
        + model_id.replace("'", "''")
        + "' AND w.recording_id IN ({})",
        list(recording_ids),
    )
    scores = pd.DataFrame(rows, columns=["recording_id", "offset_s", "dur_s", "score"])
    if scores.empty:
        return scores
    return scores.loc[scores.groupby("recording_id")["score"].idxmax()].reset_index(drop=True)


# --- Méthodes ----------------------------------------------------------------------------------


def listening_points(rec: pd.DataFrame, cfg: dict) -> pd.Series:
    """Point d'écoute de chaque enregistrement de `rec` (`dataset`, `site`, `mic_id`) : le triplet
    (jeu, site, micro) ; dans le jeu des stations du plan, la station garde ses enregistreurs
    successifs (`plan.station_of`, la table que lit `plan.point_levels`). Un micro inconnu compte
    pour un seul point par site."""
    from kit.annotation.plan import _nfc, plan_datasets, station_of

    stations, stations_set = {}, None
    if (cfg.get("plan") or {}).get("stations_2023"):
        _points, stations_set = plan_datasets(cfg)
        stations = {(_nfc(s), str(m)): point for (s, m), point in station_of(cfg).items()}
    points = []
    for dataset, site, mic in rec[["dataset", "site", "mic_id"]].fillna("?").astype(str).to_numpy():
        point = f"{_nfc(site)}/{mic}"
        if dataset == stations_set:
            point = stations.get((_nfc(site), mic), point)
        points.append(f"{dataset}/{point}")
    return pd.Series(points, index=rec.index, dtype=object)


def _within_quota(ranked: pd.DataFrame, n: int, quota: int, taken: pd.Series) -> pd.DataFrame:
    """Les `n` premières lignes de `ranked`, `quota` au plus par point d'écoute (`point`), les
    points déjà choisis (`taken`) compris."""
    used = ranked["point"].map(taken.value_counts()).fillna(0)
    return ranked[ranked.groupby("point").cumcount() + used < quota].head(n)


def build_queue(
    scores: pd.DataFrame,
    labels: pd.DataFrame,
    n: int,
    mix: tuple[float, float, float] = (0.6, 0.2, 0.2),
    threshold: float = 0.0,
    seed: int = 0,
    quota_point: int | None = None,
) -> pd.DataFrame:
    """File de vérification pour l'apprentissage actif (§5) : `n` enregistrements non encore
    étiquetés, 60 % incertains, 20 % scores maximaux, 20 % aléatoire stratifié (micro, heure).
    La strate aléatoire mesure les faux négatifs confiants. Unité : l'enregistrement (lots de
    30–50).

    scores : recording_id, score, mic_id, hour (heure locale) ; labels : recording_id déjà vus.
    `threshold` : seuil de décision courant (0 pour un logit), les incertains en sont les plus
    proches. Colonne `reason` ∈ {uncertain, top, random}.

    `quota_point` (défaut : aucun) : enregistrements au plus par point d'écoute (colonne `point`
    de `scores`) dans les deux parts qu'un score choisit, prises ensemble. La part aléatoire n'est
    pas limitée : elle garde son tirage, qui ne dépend d'aucun score. Les enregistrements déjà
    écoutés ne comptent pas : le quota vaut pour cette file. S'il ne laisse pas assez
    d'enregistrements, la file est plus courte, et `attrs["quota_short"]` dit de combien.
    """
    if abs(sum(mix) - 1) > 1e-9:
        raise ValueError("les proportions de la file doivent sommer à 1")
    if quota_point is not None and quota_point < 1:
        raise ValueError(f"quota par point d'écoute : {quota_point} (attendu : au moins 1)")
    rng = np.random.default_rng(seed)
    pool = scores[~scores["recording_id"].isin(labels["recording_id"])].copy()
    n = min(n, len(pool))
    n_unc, n_top = round(n * mix[0]), round(n * mix[1])
    n_rand = n - n_unc - n_top

    pool["_dist"] = (pool["score"] - threshold).abs()
    if quota_point is None:
        uncertain = pool.nsmallest(n_unc, "_dist")
    else:
        ranked = pool.sort_values("_dist", kind="stable")
        uncertain = _within_quota(ranked, n_unc, quota_point, pool["point"].iloc[:0])
    pool = pool.drop(uncertain.index)
    if quota_point is None:
        top = pool.nlargest(n_top, "score")
    else:
        ranked = pool.sort_values("score", ascending=False, kind="stable")
        top = _within_quota(ranked, n_top, quota_point, uncertain["point"])
    pool = pool.drop(top.index)
    uncertain, top = uncertain.assign(reason="uncertain"), top.assign(reason="top")
    random = _stratified_sample(pool, n_rand, rng).assign(reason="random")

    queue = pd.concat([uncertain, top, random]).drop(columns="_dist")
    queue = queue.sample(frac=1.0, random_state=seed).reset_index(drop=True)  # ordre mélangé
    if quota_point is not None:
        missing = n_unc + n_top - len(uncertain) - len(top)
        if (short := min(missing, n - len(queue))) > 0:
            queue.attrs["quota_short"] = {"quota": quota_point, "missing": short}
    return queue


def _stratified_sample(pool: pd.DataFrame, n: int, rng: np.random.Generator) -> pd.DataFrame:
    """Tirage à parts égales entre strates (micro, heure), puis au hasard dans chaque strate."""
    if n <= 0 or pool.empty:
        return pool.iloc[:0]
    strata = [idx.to_numpy() for _, idx in pool.groupby(["mic_id", "hour"]).groups.items()]
    for s in strata:
        rng.shuffle(s)
    chosen: list = []
    depth = 0
    while len(chosen) < n:
        layer = [s[depth] for s in strata if depth < len(s)]
        if not layer:
            break
        rng.shuffle(layer)
        chosen.extend(layer[: n - len(chosen)])
        depth += 1
    return pool.loc[chosen]


def active_candidates(
    con, cfg, encoder_id, n=None, mix=None, version="default", target=None, quota_point=None, **_
) -> pd.DataFrame:
    """File 60-20-20 (proportions `mix`, défaut `active.mix`), unité l'enregistrement ; on
    écoute sa fenêtre de score maximal. `service.make_queue` retire elle-même les points
    d'écoute de test. `quota_point` : voir `build_queue` ; aucun par défaut."""
    from kit.service import make_queue

    model_id, params = _head_model(con, encoder_id, version, target, cfg)
    queue = make_queue(
        con,
        encoder_id,
        cfg,
        n,
        params["version"],
        tuple(mix) if mix else None,
        params["target"],
        quota_point,
    )
    best = _best_windows(con, model_id, queue["recording_id"])
    out = queue[["recording_id", "reason"]].merge(best, on="recording_id", how="inner")
    out = _finish(con, out, "active_" + out["reason"], "active")
    if short := queue.attrs.get("quota_short"):
        out.attrs["quota_short"] = short
    return out


def positive_mining_candidates(
    con, cfg, encoder_id, n=300, site=None, dataset=None, negatives=True, target=None,
    exclude=(), **_
) -> pd.DataFrame:
    """Fenêtres proches des positifs annotés de la cible `target` (`service.similarity_search`,
    F26), facultative s'il n'y en a qu'une. Les `n` plus proches jamais écoutées : la recherche
    va jusqu'à n + les fenêtres annotées, puis retire les écoutées (F52 : un corpus écouté en
    partie rendait une file vide) ; `attrs["heard_skipped"]` les compte. Avec `exclude`, la
    recherche s'élargit jusqu'à `n` fenêtres hors de ces enregistrements (`_fill`)."""
    from kit.service import similarity_search

    filters = {key: value for key, value in (("site", site), ("dataset", dataset)) if value}
    window_s = encoder_params(con, encoder_id)["window_s"]

    def find(k: int) -> pd.DataFrame:
        return similarity_search(
            con,
            encoder_id,
            cfg,
            k=k,
            filters=filters or None,
            use_negatives=negatives,
            target=target,
            pad_known=True,
        ).assign(dur_s=window_s)

    def allowed(found: pd.DataFrame) -> pd.DataFrame:
        # −inf : fenêtre arrêtée, sans embedding, qu'une recherche élargie finit par rendre.
        # `astype` : sans stock (site inconnu), le tableau est vide et ses colonnes sans type.
        usable = np.isfinite(found["score"].astype(float))
        return found[usable & ~found["recording_id"].isin(exclude)]

    def finish(found: pd.DataFrame) -> pd.DataFrame:
        return _finish(con, found, "positive_mining", "positive_mining")

    if exclude:
        k = _enlarged(con, n, exclude, site)
        found, out = _fill(find, lambda found: finish(allowed(found)), n, k)
        found = allowed(found)
    else:
        found = find(n)
        out = finish(found)
    skipped = len(found) - len(out)
    out = out.head(n).reset_index(drop=True)
    out.attrs["heard_skipped"] = skipped
    return out


def coverage_candidates(
    con, cfg, encoder_id, n=50, pool=20000, site=None, seed=0, exclude=(), **_
) -> pd.DataFrame:
    """YAPAT fait maison, version automatique : k-centres gloutons. Part d'un échantillon du
    stock et ajoute à chaque tour la fenêtre la plus éloignée (cosinus) de tout ce qui est déjà
    annoté ou choisi : on écoute ce qu'on n'a jamais entendu."""
    store = _store(cfg, encoder_id)
    meta, X = _open_sample(con, cfg, encoder_id, pool, site, seed, exclude)
    X = l2_normalize(X)
    distance = np.full(len(meta), 2.0)
    try:  # tout ce qui est déjà annoté dans le stock, pas seulement dans l'échantillon
        _, annotated = embedded_training_set(
            con, store, encoder_params(con, encoder_id)["window_s"]
        )
    except ValueError:  # rien d'annoté encore : la couverture part de zéro
        annotated = np.zeros((0, X.shape[1]), dtype=np.float32)
    annotated = l2_normalize(annotated) if len(annotated) else annotated
    for start in range(0, len(annotated), 2048):
        anchors = annotated[start : start + 2048]
        distance = np.minimum(distance, 1.0 - (X @ anchors.T).max(axis=1))
    chosen = []
    for _ in range(min(n, len(meta))):
        i = int(np.argmax(distance))
        chosen.append(i)
        distance = np.minimum(distance, 1.0 - X @ X[i])
        distance[i] = -1.0
    out = meta.iloc[chosen].assign(dur_s=encoder_params(con, encoder_id)["window_s"], score=np.nan)
    return _finish(con, out, "coverage", "coverage")


def cluster_candidates(
    con, cfg, encoder_id, n=10, pool=None, site=None, seed=None, exclude=(), **_
) -> pd.DataFrame:
    """Une dizaine de fenêtres (`n`) par groupe HDBSCAN d'un échantillon du stock. Les groupes
    sont gardés (`paths.reports/clusters/<encodeur>.parquet`) pour `label_cluster`. Les
    enregistrements `exclude` n'entrent dans aucun groupe ; `label_cluster` retire en plus ceux
    d'un fichier de groupes écrit avant la partition (`_groups`)."""
    from kit.heads.cluster import NOISE, cluster_embeddings

    ccfg = cfg["cluster"]
    seed = ccfg["seed"] if seed is None else seed
    meta, X = _open_sample(
        con, cfg, encoder_id, pool or ccfg["c0_sample"], site, seed, exclude
    )
    groups = cluster_embeddings(
        X, ccfg["pca_components"], ccfg["min_cluster_size"], ccfg["min_samples"], seed
    )
    window_s = encoder_params(con, encoder_id)["window_s"]
    assignments = meta.assign(cluster=groups, dur_s=window_s)
    path = cluster_path(cfg, encoder_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    assignments.to_parquet(path, index=False)
    rng = np.random.default_rng(seed)
    picked = []
    for _, part in assignments[assignments["cluster"] != NOISE].groupby("cluster"):
        take = rng.choice(len(part), size=min(n, len(part)), replace=False)
        picked.append(part.iloc[np.sort(take)])
    out = pd.concat(picked) if picked else assignments.iloc[:0]
    out = out.assign(encoder_id=encoder_id)  # le poste d'annotation en a besoin (bloc)
    return _finish(con, out, "cluster_" + out["cluster"].astype(str), "cluster")


def audit_candidates(
    con, cfg, n=30, sites=None, peak_hours=False, reason="audit", seed=0, exclude=(), **_
):
    from kit.annotation.workbench import recording_candidates

    return recording_candidates(con, cfg, n, sites, peak_hours, reason, seed, exclude)


def random_window_candidates(
    con, cfg, n=20, sites=None, peak_hours=True, seed=0, exclude=(), **_
):
    from kit.annotation.workbench import random_candidates

    return random_candidates(con, cfg, n, sites, peak_hours, seed, exclude)


# Négatifs qui ne disent rien d'un son : fond écouté, artefact, doute, bord.
NOT_FRIENDS = (
    "background", "custom_fond", "artefact_muffled", "artefact_in_bag", "uncertain", "edge",
)  # fmt: skip


def named_negatives(labels: pd.Series) -> np.ndarray:
    """Fenêtres dont le label nomme un son hors cible (F30 de l'audit de portabilité) : tout
    label hors du fond (`NOT_FRIENDS`) et des doutes, `custom_…` compris (orage, singes,
    sosies de Gunshot, Rain, Kwata) ; avant, seules six étiquettes du schéma comptaient."""
    from kit.inputs.dataset import EXCLUDED_LABELS

    text = labels.astype(object)
    return (text.notna() & ~text.isin((*NOT_FRIENDS, *EXCLUDED_LABELS))).to_numpy()


def negative_mining_candidates(
    con, cfg, encoder_id, n=50, mode="unlikely", version="default", target=None, exclude=(), **_
) -> pd.DataFrame:
    """Négatifs durs probables, à écouter puis réinjecter, une fenêtre par enregistrement. Les
    fenêtres déjà écoutées sont retirées avant ce choix : une file suivante propose d'autres
    enregistrements, ou d'autres fenêtres des mêmes, au lieu d'être vide.

    - `unlikely` : meilleurs scores de la tête dans les enregistrements sans positif, là où
      la cible est improbable (mois creux, `activity.reference.low_months`, ou hors des heures
      de pic) : ce qui score haut là est d'abord un faux ami. Un enregistrement sans heure
      (`start_utc` vide) n'est ni dans un mois creux ni hors des heures de pic : il n'entre
      pas dans ce tri. Quand les enregistrements improbables n'ont plus aucune fenêtre à
      écouter (ou qu'il n'y en a pas), la file prend parmi tous les enregistrements sans positif ;
    - `false_friends` : fenêtres proches des faux amis déjà annotés (tout négatif étiqueté hors
      du fond : oiseaux, amphibiens, faux amis, étiquettes ajoutées `custom_…` ; avec
      `target`, aussi les positifs des autres cibles) et loin des positifs (recherche par
      similarité, requêtes négatives).
    """
    if mode == "unlikely":
        model_id, head = _head_model(con, encoder_id, version, target, cfg)
        cfg = config_for(cfg, head.get("target"))  # heures de pic et mois creux de la cible (S44)
        scores = pd.read_sql_query(
            "SELECT w.recording_id, w.offset_s, w.dur_s, s.score FROM scores s "
            "JOIN windows w USING (window_id) WHERE s.model_id = ?",
            con,
            params=(model_id,),
        )
        if scores.empty:
            raise ValueError(f"aucun score pour {model_id} (lancer `kit <détecteur> score`)")
        _, positives = annotated_recordings(con)  # labels et intervalles (n° 182)
        rec = recordings_table(con).set_index("recording_id")
        local = local_datetimes(rec["start_utc"], utc_offsets(cfg, rec["dataset"]))
        # Mois creux de la référence d'activité, facultative (`activity.reference: {}` d'un
        # détecteur sans référence connue) : sans elle, seules les heures hors pic comptent.
        reference = (cfg.get("activity") or {}).get("reference") or {}
        low = set(reference.get("low_months") or [])
        dated = local.notna().to_numpy()
        hours = local.dt.hour + local.dt.minute / 60
        off_peak = dated & ~in_hours(hours, cfg["peak_hours_local"])  # heure connue, hors pic
        unlikely = set(rec.index[local.dt.month.isin(low).to_numpy() | off_peak])
        pool = scores[~scores["recording_id"].isin(positives | set(exclude))]
        best = _best_unheard(con, pool[pool["recording_id"].isin(unlikely)], n)
        if best.empty:  # aucun improbable, ou tous écoutés
            best = _best_unheard(con, pool, n)
        return _finish(con, best, "mining_unlikely", "mining")
    if mode == "false_friends":
        from kit.inputs.dataset import gap_radius_of
        from kit.inputs.frozen import frozen_recordings

        params = encoder_params(con, encoder_id)
        store = _store(cfg, encoder_id)
        data, X = embedded_training_set(
            con,
            store,
            params["window_s"],
            exclude_recordings=frozen_recordings(cfg),
            gap_radius_s=gap_radius_of(cfg),
        )
        y = data["y"].to_numpy()
        judged = np.ones(len(data), dtype=bool)
        if target is not None:  # F30 : les positifs des autres cibles sont des faux amis
            from kit.inputs.dataset import target_mask, target_y
            from kit.inputs.labels import resolve_target

            code = resolve_target(target)
            y, judged = target_y(data, code), target_mask(data, code)
        friends = judged & (y == 0) & named_negatives(data["label"])
        if not friends.any():
            raise ValueError(
                "aucun faux ami annoté (négatif étiqueté hors du fond : oiseau, amphibien, "
                "faux ami, étiquette ajoutée custom_…) : pas de requête"
            )
        positives = X[judged & (y == 1)]

        def find(k: int) -> pd.DataFrame:
            return search(
                X[friends], store, k=k, negatives=positives if len(positives) else None
            )

        def finish(found: pd.DataFrame) -> pd.DataFrame:
            # −inf : fenêtre arrêtée, sans embedding, qu'une recherche large finit par rendre.
            usable = np.isfinite(found["score"].astype(float))
            usable &= ~found["recording_id"].isin(exclude)
            found = found[usable].assign(dur_s=params["window_s"])
            kept = _finish(con, found, "mining_false_friends", "mining")
            return kept.drop_duplicates("recording_id")

        # Les faux amis annotés et leurs voisines écoutées sont les plus proches : k les compte.
        k = _enlarged(con, n * 3, exclude) + len(data)
        return _fill(find, finish, n, k)[1].head(n).reset_index(drop=True)
    raise ValueError(f"mode inconnu : {mode!r} (unlikely ou false_friends)")


def stratum_quotas(
    n: int, shares: dict[str, float], sizes: dict[str, int]
) -> dict[str, int]:
    """Quotas des strates de la phénologie : `n` × part / somme des parts des strates non
    vides (`sizes` : enregistrements de chaque strate). Une strate plus petite que son quota
    est prise en entier et ce qui lui manque revient aux autres, au prorata de leurs parts
    (reste du lot 4 de l'audit de portabilité : la file était plus courte que `n` alors que
    d'autres strates avaient de quoi). Sans strate trop petite, les quotas d'avant (Blanci)."""
    quotas = {k: 0 for k, v in sizes.items() if k in shares and v > 0}
    open_ = set(quotas)
    left = int(n)
    while left > 0 and open_:
        total = sum(float(shares[k]) for k in open_)
        if not total:
            break
        want = {k: round(left * float(shares[k]) / total) for k in open_}
        short = {k for k in open_ if quotas[k] + want[k] > sizes[k]}
        if not short:
            for k in open_:
                quotas[k] += want[k]
            break
        for k in short:
            left -= sizes[k] - quotas[k]
            quotas[k] = sizes[k]
        open_ -= short
    return {k: quotas[k] for k in shares if k in quotas}


def phenology_candidates(
    con, cfg, n=40, whole=False, sites=None, seed=0, target=None, exclude=(), **_
) -> pd.DataFrame:
    """Template d'échantillonnage phénologique (`selection.phenology`) : strates « priorité »
    (heures de pic, mois forts), « secondaire » (heures de pic, mois secondaires) et « hors
    strates », tirées dans les proportions `shares`, à parts égales entre micros. À affiner avec
    l'étude de phénologie (Courtois et al. 2025) quand l'inventaire 2023 sera fini.
    Enregistrements sans heure (`start_utc` vide, clips des jeux publics) : strate « undated »,
    à part, qui prend leur part du corpus (n × leur proportion) ; les strates datées se
    partagent le reste. Un corpus tout daté (Blanci) tire comme avant.

    Strates, à défaut de `selection.phenology` : heures = `peak_hours_local`, mois forts =
    `activity.reference.high_months` (sinon tous), mois secondaires = aucun. La part d'une
    strate vide revient aux autres, au prorata de leurs parts : un détecteur sans saison connue
    (tout en « priorité ») tire bien `n` ; de même ce qui manque à une strate trop petite pour
    son quota (`stratum_quotas`). Heure locale : décalage du site de chaque jeu
    (`core.heures.utc_offsets`) ; plages qui passent minuit permises (`in_hours`).
    `target` : strates de cette cible (bloc `ecologie` de `cibles.yaml`, `labels.config_for`,
    S44) ; sans elle, celles de la configuration.

    Déjà écoutés : retirés avant les quotas, comme `random_candidates` et `recording_candidates`
    (la graine est fixe, une deuxième file retirait tout ce qu'elle tirait). Fenêtres : un
    enregistrement écouté en partie n'offre que ses fenêtres libres, un tout écouté sort du
    tirage ; `whole` : ceux écoutés en entier sortent. Rien d'écouté : le tirage d'avant."""
    from kit.embedding.embed import select_recordings
    from kit.embedding.grid import window_grid
    from kit.inputs.qc import excluding_flags

    if target is not None:
        cfg = config_for(cfg, target)
    pcfg = cfg.get("selection", {}).get("phenology", {})
    rng = np.random.default_rng(seed)
    recordings = select_recordings(con, exclude_flags=excluding_flags(cfg))
    recordings = recordings[~recordings["recording_id"].isin(exclude)]
    if sites:
        recordings = recordings[recordings["site"].str.lower().isin({s.lower() for s in sites})]
    w3 = cfg["grids"]["w3"]
    unheard: dict[str, list[float]] = {}
    if whole:
        recordings = _drop_labelled(
            con,
            recordings.assign(
                offset_s=0.0, dur_s=recordings["duration_s"].astype(float).round(2)
            ),
        )
    else:
        unheard = _unheard_offsets(con, recordings, w3["window_s"], w3["hop_s"])
        recordings = recordings[recordings["recording_id"].map(lambda r: unheard.get(r) != [])]
    if recordings.empty:
        return pd.DataFrame(columns=CANDIDATE_COLUMNS)
    local = local_datetimes(recordings["start_utc"], utc_offsets(cfg, recordings["dataset"]))
    hour, month = local.dt.hour + local.dt.minute / 60, local.dt.month
    site_hours = {k.lower(): v for k, v in (pcfg.get("site_hours") or {}).items()}
    default_hours = pcfg.get("priority_hours", cfg["peak_hours_local"])
    reference = (cfg.get("activity") or {}).get("reference") or {}
    strong = pcfg.get("priority_months") or reference.get("high_months") or list(range(1, 13))
    peak = in_hours(hour, default_hours)
    site_of = recordings["site"].astype(str).str.lower().to_numpy()
    for site, ranges in site_hours.items():  # heures propres à un site (Blanci : Molokoi)
        mine = site_of == site
        peak[mine] = in_hours(hour[mine], ranges)
    priority = peak & month.isin(strong).to_numpy()
    secondary = peak & month.isin(pcfg.get("secondary_months") or []).to_numpy() & ~priority
    stratum = np.where(priority, "priority", np.where(secondary, "secondary", "outside"))
    undated = local.isna().to_numpy()
    recordings = recordings.assign(stratum=np.where(undated, "undated", stratum))
    n_undated = round(n * undated.mean())
    shares = pcfg.get("shares") or {"priority": 0.6, "secondary": 0.2, "outside": 0.2}
    sizes = recordings["stratum"].value_counts().to_dict()
    quotas = stratum_quotas(n - n_undated, shares, sizes)
    picked = []
    for name, quota in quotas.items():
        part = recordings[recordings["stratum"] == name]
        picked.append(_round_robin(part, "mic_id", quota, rng))
    picked.append(
        _round_robin(recordings[recordings["stratum"] == "undated"], "mic_id", n_undated, rng)
    )
    chosen = pd.concat(picked) if picked else recordings.iloc[:0]
    if not whole:
        offsets = []
        for r in chosen.itertuples():
            grid = unheard.get(r.recording_id) or [
                a
                for a, _ in window_grid(
                    r.duration_s or w3["window_s"], w3["window_s"], w3["hop_s"]
                )
            ]
            offsets.append(grid[int(rng.integers(len(grid)))])
        chosen = chosen.assign(offset_s=offsets, dur_s=w3["window_s"])
    return _finish(con, chosen, "phenology_" + chosen["stratum"], "phenology")


def suspect_candidates(
    con, cfg, encoder_id, n=50, version="default", target=None, exclude=(), **_
) -> pd.DataFrame:
    """Enregistrements « suspect » (détection isolée, §1) des décisions de la tête d'une cible :
    la fenêtre de meilleur score. Faux positif probable, ou chant ponctuel (à demander au
    tuteur). Les déjà écoutées sont retirées avant de couper à `n` ; l'enregistrement ne revient
    pas avec une autre fenêtre, car la détection à juger est cette fenêtre-là."""
    from kit.service import fusion_id

    model_id, params = _head_model(con, encoder_id, version, target, cfg)
    # Seules les décisions de la logistique de cette cible (`<enc>:head:<v>[:<cible>]:p…`) et
    # de sa fusion (`<enc>:fusion:<v>[:<cible>]:p…`) : le noyau de cette file (`_head_model`)
    # est la logistique. Celles d'une autre tête de la même version (`<enc>:head-<méthode>:…`,
    # `score_and_decide(..., method=)`) ou d'une autre cible sont écartées, même avec une seule
    # cible (avant le registre des têtes, le motif « % » suffisait : seules la logistique et la
    # fusion écrivaient des décisions). Préfixe exact (`substr`), pas LIKE : un « _ » des noms
    # d'encodeurs (perch_v2) y serait un joker.
    prefixes = (f"{model_id}:p", f"{fusion_id(encoder_id, params['version'], params['target'])}:p")
    rows = pd.read_sql_query(
        "SELECT DISTINCT recording_id FROM decisions WHERE encoder_id = ? AND head_version = ? "
        "AND status = 'suspect' AND (substr(threshold_id, 1, ?) = ? OR substr(threshold_id, 1, ?) "
        "= ?)",
        con,
        params=(encoder_id, params["version"], *(x for p in prefixes for x in (len(p), p))),
    )
    rows = rows[~rows["recording_id"].isin(exclude)]
    if rows.empty:
        return pd.DataFrame(columns=CANDIDATE_COLUMNS)
    best = _best_windows(con, model_id, rows["recording_id"]).sort_values("score", ascending=False)
    return _finish(con, best, "suspect", "suspect").head(n)


def _interval_gaps(
    spans: pd.DataFrame,
    intervals: pd.DataFrame,
    min_s: float,
    radius: float,
    target: str | None = None,
) -> pd.DataFrame:
    """Trous écoutés entre deux intervalles positifs successifs d'un même enregistrement
    (annotation par intervalles, n° 182) : recording_id, offset_s, dur_s (le trou entier).
    Un trou compte s'il dure au moins `min_s` (la fenêtre des files d'écoute : il contient alors
    une fenêtre négative entière), s'il est entièrement écouté (réunion des extraits), si aucun
    intervalle de cible (douteux compris) ne le touche, et s'il est encadré de positifs à moins
    de `radius` de son centre (`surrounded_by_positives`, comme les fenêtres). `intervals` :
    intervalles valables (`current_intervals`). `target` : les seuls intervalles de cette cible."""
    from kit.heads.signal_processing import surrounded_by_positives
    from kit.inputs.dataset import _within_union
    from kit.inputs.labels import POSITIVE_LABELS, TARGET_INTERVAL_LABELS, target_of

    rows = []
    targets = intervals[intervals["label"].isin(TARGET_INTERVAL_LABELS)]
    if target is not None:
        targets = targets[targets["label"].map(target_of) == target]
    spans_of = dict(tuple(spans.groupby("recording_id")))
    for rid, part in targets.groupby("recording_id"):
        pos = part[part["label"].isin(POSITIVE_LABELS)].sort_values("start_s")
        listened = spans_of.get(rid)
        if len(pos) < 2 or listened is None:
            continue
        starts, ends = pos["start_s"].to_numpy(float), pos["end_s"].to_numpy(float)
        a, b = np.maximum.accumulate(ends)[:-1], starts[1:]
        keep = b - a >= min_s - 1e-6
        a, b = a[keep], b[keep]
        if not len(a):
            continue
        s0, s1 = listened["start_s"].to_numpy(float), listened["end_s"].to_numpy(float)
        i0, i1 = part["start_s"].to_numpy(float), part["end_s"].to_numpy(float)
        clear = ~((i0[None, :] < b[:, None]) & (i1[None, :] > a[:, None])).any(axis=1)
        around = surrounded_by_positives((a + b) / 2, (starts + ends) / 2, radius)
        ok = _within_union(a, b, s0, s1) & clear & around
        rows += [(rid, x, round(y - x, 2)) for x, y in zip(a[ok], b[ok], strict=True)]
    return pd.DataFrame(rows, columns=["recording_id", "offset_s", "dur_s"])


def gap_candidates(
    con, cfg, encoder_id=None, n=50, mode="scores", version="default", target=None, exclude=(),
    **_
) -> pd.DataFrame:
    """Faux négatifs suspects : fenêtres négatives encadrées de positives à moins de
    `signal_processing.gap_radius_s` (le miroir des détections isolées, DECISIONS n° 102).

    - `scores` : fenêtres sous le seuil de la tête, encadrées de fenêtres au-dessus dans le même
      enregistrement ; les plus hautes d'abord, une par enregistrement. Si A. blanci y chante,
      ce sont les positifs que le modèle rate : les plus utiles à annoter ; un trou écouté laisse
      la place au suivant du même enregistrement (`_best_unheard`) ;
    - `labels` : négatifs annotés entre deux positifs annotés, à réécouter (la réponse s'ajoute
      comme une correction, jamais par-dessus) : fenêtres de l'ancienne table `labels`, et trous
      écoutés entre deux intervalles positifs des extraits du poste (`_interval_gaps`). Sans
      aucun label de fenêtre (détecteur annoté au poste ou par import), seuls ces trous.
      `target` : entre deux positifs de cette cible, le chant d'une autre compris dans le trou
      (sans elle, à plusieurs cibles : leur réunion, un trou entre deux cibles différentes) ;
      un extrait où elle n'était pas cherchée n'en donne pas. `exclude` n'y joue pas : aucun
      modèle ne choisit ces réécoutes (docstring du module).

    Rayon : celui de la cible si elle en a un (bloc `ecologie`, `dataset.gap_radius_of`, S44).
    """
    from kit.heads.signal_processing import surrounded_by_positives
    from kit.inputs.dataset import gap_radius_of
    from kit.inputs.labels import resolve_target

    target = resolve_target(target) if target is not None else None
    radius = float(gap_radius_of(cfg, target))
    if mode == "labels":
        from kit.inputs.dataset import (
            TARGETS_PRESENT,
            current_intervals,
            load_spans,
            positive_annotations,
        )
        from kit.inputs.labels import (
            POSITIVE_LABELS,
            TARGET_CODES,
            UNCERTAIN_LABELS,
            target_of,
        )

        labels = current_labels(con)
        spans, intervals = load_spans(con)
        every = current_intervals(spans, intervals)
        only = target if len(TARGET_CODES) > 1 else None
        yes = tuple(x for x in POSITIVE_LABELS if only in (None, target_of(x)))
        doubt = tuple(x for x in UNCERTAIN_LABELS if only in (None, target_of(x)))
        if only is not None:  # extraits où elle était cherchée (S37)
            asked = spans["searched"].map(lambda s: not isinstance(s, str) or only in s.split("|"))
            spans = spans[asked.astype(bool)]  # sans extrait, la série vide n'a pas de type
        valid = every[every["label"].isin(yes)]
        # Positifs : fenêtres et intervalles (n° 182) ; un négatif qu'un intervalle plus récent
        # rend positif n'est plus un négatif.
        positives = pd.concat(
            [
                positive_annotations(labels[labels["label"].isin(yes)]),
                pd.DataFrame(
                    {
                        "recording_id": valid["recording_id"],
                        "offset_s": valid["start_s"],
                        "dur_s": valid["end_s"] - valid["start_s"],
                    }
                ),
            ],
            ignore_index=True,
        )
        negatives = labels[~labels["label"].isin((*yes, *doubt, "uncertain"))]
        # Sans label de fenêtre, la colonne `positive` est vide et sans type : `~` lèverait
        # TypeError (Gunshot, Rain, Kwata, tout détecteur neuf).
        status = annotation_status(con, negatives)
        heard = (
            status["positive"]
            if only is None
            else status[TARGETS_PRESENT].map(lambda s: isinstance(s, str) and only in s.split("|"))
        )
        negatives = negatives[~heard.to_numpy(dtype=bool)]
        rows = []
        for rid, part in negatives.groupby("recording_id"):
            pos = positives[positives["recording_id"] == rid]
            if pos.empty:
                continue
            centers = part["offset_s"] + part["dur_s"] / 2
            mask = surrounded_by_positives(centers, pos["offset_s"] + pos["dur_s"] / 2, radius)
            rows.append(part[mask][["recording_id", "offset_s", "dur_s"]])
        rows.append(_interval_gaps(spans, every, cfg["grids"]["w3"]["window_s"], radius, only))
        found = pd.concat(rows, ignore_index=True).head(n)
        return _finish(con, found, "gap_labels", "gap", drop_labelled=False)
    if mode != "scores":
        raise ValueError(f"mode inconnu : {mode!r} (scores ou labels)")
    if not encoder_id:
        raise ValueError("gaps, mode scores : un encodeur (stock scoré par sa tête) est nécessaire")
    model_id, params = _head_model(con, encoder_id, version, target, cfg)
    radius = float(gap_radius_of(cfg, params.get("target")))
    scores = pd.read_sql_query(
        "SELECT w.recording_id, w.offset_s, w.dur_s, s.score FROM scores s "
        "JOIN windows w USING (window_id) WHERE s.model_id = ?",
        con,
        params=(model_id,),
    )
    if scores.empty:
        raise ValueError(f"aucun score pour {model_id} (lancer `kit <détecteur> score`)")
    scores = scores[~scores["recording_id"].isin(exclude)]
    threshold = float(params["threshold"])
    holes = []
    for _, part in scores.groupby("recording_id"):
        above = part["score"].to_numpy() >= threshold
        if above.sum() < 2:
            continue
        centers = (part["offset_s"] + part["dur_s"] / 2).to_numpy()
        mask = ~above & surrounded_by_positives(centers, centers[above], radius)
        holes.append(part[mask])
    if not holes:
        return pd.DataFrame(columns=CANDIDATE_COLUMNS)
    return _finish(con, _best_unheard(con, pd.concat(holes), n), "gap_scores", "gap")


_DISPATCH = {
    "active": active_candidates,
    "positive_mining": positive_mining_candidates,
    "coverage": coverage_candidates,
    "cluster": cluster_candidates,
    "audit": audit_candidates,
    "random": random_window_candidates,
    "negative_mining": negative_mining_candidates,
    "phenology": phenology_candidates,
    "suspects": suspect_candidates,
    "gaps": gap_candidates,
}


def select_candidates(
    con: sqlite3.Connection,
    cfg: dict,
    method: str,
    encoder_id: str | None = None,
    **options: Any,
) -> pd.DataFrame:
    """File de candidats de la méthode `method` (voir le tableau du module). Les points d'écoute
    de test du plan sont retirés avant le choix (docstring du module) ;
    `attrs["test_points_skipped"]` compte leurs enregistrements dans l'inventaire du site et du
    jeu demandés (`_held_count`), `test_points_note` le dit."""
    from kit.inputs.frozen import reserved_recordings

    if method not in _DISPATCH:
        raise ValueError(f"méthode inconnue : {method!r} (connues : {SELECTION_METHODS})")
    if options.get("target") is not None and method not in READS_TARGET:
        raise ValueError(
            f"--cible : la méthode {method} ne lit aucune cible (méthodes qui la lisent : "
            f"{', '.join(READS_TARGET)})"
        )
    if method in NEEDS_ENCODER:
        if not encoder_id:
            raise ValueError(f"{method} demande un encodeur (stock d'embeddings)")
    again = method == "gaps" and options.get("mode", "scores") == "labels"
    exclude = set() if again else reserved_recordings(cfg)
    find = _DISPATCH[method]
    out = find(con, cfg, encoder_id=encoder_id, **{**options, "exclude": exclude})
    # Le poste donne `site` et `sites` ensemble : seule compte l'option que la méthode lit.
    reads = inspect.signature(find).parameters
    asked = {k: options.get(k) for k in ("site", "sites", "dataset") if k in reads}
    if held := _held_count(con, exclude, **asked):
        out.attrs["test_points_skipped"] = held
    return out


def _held_count(
    con: sqlite3.Connection,
    exclude: Collection[str],
    site: str | None = None,
    sites: list[str] | None = None,
    dataset: str | None = None,
) -> int:
    """Enregistrements `exclude` de ce qui est demandé : un `site` et un jeu exacts (stock), ou
    des `sites` sans tenir compte de la casse (tirages dans l'inventaire) ; tous sans filtre."""
    if not exclude:
        return 0
    rec = pd.read_sql_query("SELECT recording_id, dataset, site FROM recordings", con)
    rec = rec[rec["recording_id"].isin(exclude)]
    if site:
        rec = rec[rec["site"] == site]
    if sites:
        rec = rec[rec["site"].str.lower().isin({s.lower() for s in sites})]
    if dataset:
        rec = rec[rec["dataset"] == dataset]
    return len(rec)


def test_points_note(queue: pd.DataFrame) -> str:
    """Ce que la garde du jeu de test a retiré du choix d'une file (`select_candidates`) ou de la
    carte (`embedding_map`) ; vide si elle n'a rien retiré."""
    n = queue.attrs.get("test_points_skipped")
    if not n:
        return ""
    return f"{n} enregistrements des points d'écoute de test du plan écartés avant le choix"


def quota_note(queue: pd.DataFrame) -> str:
    """De combien le quota par point d'écoute raccourcit une file `active`, et pourquoi ; vide
    sans quota, ou si la file est remplie."""
    short = queue.attrs.get("quota_short")
    if not short:
        return ""
    return (
        f"file plus courte de {short['missing']} à cause du quota de {short['quota']} par point "
        "d'écoute : pour les parts choisies par un score, chaque point d'écoute a donné son quota "
        "ou tout ce qu'il lui restait à écouter"
    )


def queue_dir(cfg: dict) -> Path:
    """`paths.queues` (une file par dossier) ; à défaut, `files_ecoute/` du dossier d'annotations
    du détecteur (`detecteurs/<Nom>/annotations/files_ecoute/` : le poste de chaque détecteur a
    ses files). Une config sans détecteur (faite à la main) : `paths.reports/files/`."""
    from kit.core import detecteurs

    if cfg["paths"].get("queues"):
        return config_path(cfg, "queues")
    owner = (cfg.get("detecteur") or {}).get("dossier")
    if owner:
        return detecteurs.annotations_dir(owner) / "files_ecoute"
    return config_path(cfg, "reports") / "files"


def write_queue(cfg: dict, candidates: pd.DataFrame, name: str, about: dict | None = None) -> Path:
    """Dossier `paths.reports/files/<nom>/` (DECISIONS n° 195) : `candidats.csv`, ouvert par le
    poste d'annotation, et `LISEZMOI.md`, qui dit d'où vient la file (réglages, date, contenu).
    Les enregistrements n'y sont pas copiés : la file ne garde que leurs références."""
    folder = queue_dir(cfg) / name
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / "candidats.csv"
    candidates.to_csv(path, index=False)
    (folder / "LISEZMOI.md").write_text(_queue_readme(candidates, name, about), encoding="utf-8")
    return path


def _queue_readme(candidates: pd.DataFrame, name: str, about: dict | None) -> str:
    lines = [
        f"# File de candidats « {name} »",
        "",
        f"Écrite le {datetime.now():%d/%m/%Y à %H:%M}. {len(candidates)} candidats, "
        f"{candidates['recording_id'].nunique()} enregistrements.",
        "",
        "`candidats.csv` ne contient que des références (enregistrement, début, durée) : le "
        "poste d'annotation (`kit <détecteur> annotate`) retrouve l'audio sur les disques "
        "branchés.",
        "",
    ]
    if about:
        lines += ["## Réglages", ""]
        lines += [f"- {key} : {value}" for key, value in about.items() if value not in (None, "")]
        lines.append("")
    for note in filter(None, (test_points_note(candidates), quota_note(candidates))):
        lines += [f"{note}.", ""]
    for column, title in (("reason", "Motifs"), ("site", "Sites")):
        if column in candidates and candidates[column].notna().any():
            lines += [f"## {title}", ""]
            counts = candidates[column].fillna("—").value_counts()
            lines += [f"- {value} : {count}" for value, count in counts.items()]
            lines.append("")
    return "\n".join(lines)


# --- Étiquetage en bloc par groupe (§5 bis, C2) ---------------------------------------------------


def cluster_path(cfg: dict, encoder_id: str) -> Path:
    return config_path(cfg, "reports") / "clusters" / f"{encoder_id.replace(':', '_')}.parquet"


_HELD_IN_GROUPS: dict[tuple, set[str]] = {}  # (`_groups`) une lecture de l'inventaire par fichier


def _groups(cfg: dict, encoder_id: str) -> pd.DataFrame:
    """Groupes gardés par `cluster_candidates`, sans les enregistrements des points d'écoute de
    test : un fichier écrit avant la partition, ou garde levée, en contient, et l'étiquetage en
    bloc les toucherait. Les enregistrements à retirer sont gardés en mémoire tant que ni les
    groupes ni la partition ne changent : le poste relit les groupes à chaque clic, et
    `reserved_recordings` lit tout l'inventaire (plus d'une seconde sur la base de Blanci)."""
    from kit.inputs.frozen import partition_guard, reserved_recordings

    path = cluster_path(cfg, encoder_id)
    assignments = pd.read_parquet(path)
    guard = partition_guard(cfg)
    if guard is None or not guard[1]:
        return assignments
    files = [(str(p), p.stat().st_mtime_ns) for p in (path, guard[0])]
    key = (*files, str(config_path(cfg, "db")))
    if key not in _HELD_IN_GROUPS:
        members = set(assignments["recording_id"])
        _HELD_IN_GROUPS[key] = members & reserved_recordings(cfg)
    held = assignments["recording_id"].isin(_HELD_IN_GROUPS[key])
    return assignments[~held].reset_index(drop=True)


def cluster_status(
    con: sqlite3.Connection, cfg: dict, encoder_id: str, min_checked: int = 10
) -> pd.DataFrame:
    """Par groupe : taille, fenêtres écoutées, labels entendus, homogène (assez d'écoutes, un
    seul label) — c'est ce qui autorise l'étiquetage en bloc. Sans les fenêtres des points
    d'écoute de test (`_groups`)."""
    path = cluster_path(cfg, encoder_id)
    if not path.exists():
        raise ValueError(
            f"aucun groupe pour {encoder_id} (kit <détecteur> select --method cluster)"
        )
    assignments = _groups(cfg, encoder_id)
    # Écoutées une à une : labels de fenêtre (hors « bulk ») et intervalles (n° 182).
    status = annotation_status(con, assignments, ignore_sources=("bulk",))
    heard = assignments.assign(label=status["label"])[status["heard"]]
    rows = []
    for cluster, part in assignments.groupby("cluster"):
        mine = heard[heard["cluster"] == cluster]
        counts = mine["label"].value_counts()
        rows.append(
            {
                "cluster": int(cluster),
                "n_windows": len(part),
                "n_listened": len(mine),
                "labels": json.dumps(counts.to_dict(), ensure_ascii=False),
                "homogeneous": bool(len(mine) >= min_checked and len(counts) == 1),
                "label": counts.index[0] if len(counts) == 1 else None,
            }
        )
    return pd.DataFrame(rows)


def cluster_proposals(
    con: sqlite3.Connection, cfg: dict, encoder_id: str, min_checked: int = 10
) -> pd.DataFrame:
    """Groupes à proposer pour l'étiquetage en bloc : homogènes (`cluster_status`) et qui ont
    encore des fenêtres sans aucun label (`n_todo`, celles que `label_cluster` étiquetterait),
    hors ceux que `label_cluster` refuserait faute d'une cible cherchée (`_unsearched_in`).
    Rien ne s'écrit ici : l'annotateur décide, groupe par groupe."""
    status = cluster_status(con, cfg, encoder_id, min_checked)
    ready = status[status["homogeneous"]]
    if ready.empty:
        return ready.assign(n_todo=pd.Series(dtype=int))
    assignments = _groups(cfg, encoder_id)
    members = assignments[assignments["cluster"].isin(ready["cluster"])]
    ready = ready[~ready["cluster"].isin(_unsearched_in(con, members))]
    members = members[members["cluster"].isin(ready["cluster"])]
    todo = members.loc[~annotation_status(con, members)["heard"].to_numpy(), "cluster"]
    counts = todo.value_counts()
    ready = ready.assign(n_todo=[int(counts.get(c, 0)) for c in ready["cluster"]])
    return ready[ready["n_todo"] > 0].reset_index(drop=True)


def _unsearched_in(con: sqlite3.Connection, members: pd.DataFrame) -> dict[int, list[str]]:
    """{groupe : cibles pas cherchées, ou douteuses, dans une des écoutes de ses fenêtres
    `members`}, pour les seuls groupes qui en ont (S37) ; une seule cible : aucun."""
    from kit.inputs.dataset import TARGETS_EXCLUDED
    from kit.inputs.labels import TARGET_CODES

    if len(TARGET_CODES) == 1:
        return {}
    listened = annotation_status(con, members, ignore_sources=("bulk",))
    unsaid = listened.loc[listened["heard"], TARGETS_EXCLUDED].dropna()
    found: dict[int, set[str]] = {}
    for cluster, text in zip(members.loc[unsaid.index, "cluster"], unsaid, strict=True):
        found.setdefault(int(cluster), set()).update(c for c in str(text).split("|") if c)
    return {cluster: sorted(codes) for cluster, codes in found.items() if codes}


def label_cluster(
    con: sqlite3.Connection,
    cfg: dict,
    encoder_id: str,
    cluster: int,
    label: str | None = None,
    annotator: str | None = None,
    min_checked: int = 10,
    force: bool = False,
) -> int:
    """Étiquette en bloc toutes les fenêtres non écoutées d'un groupe homogène (§5 bis, C2).

    Refusé si le groupe n'a pas `min_checked` fenêtres écoutées toutes du même label (sauf
    `force`), ou si `label` contredit ce qu'on a entendu. Source « bulk » : ces labels se
    distinguent toujours des labels écoutés un par un. Plusieurs cibles : refusé aussi (sauf
    `force`) si une cible n'était pas cherchée dans une de ces écoutes (projet d'une seule cible,
    S37 de l'audit de portabilité), ou y est douteuse : un label de fenêtre vaut pour toutes les
    cibles, le groupe entier deviendrait un négatif de celle-là. `conditions.forced` des labels :
    vrai si `force` a passé outre un de ces refus. Les points d'écoute de test ne sont jamais
    étiquetés en bloc, même avec `force` (`_groups`), sauf si `plan.hold_out_test: false`."""
    from kit.heads.cluster import NOISE
    from kit.service import append_labels_bulk

    if cluster == NOISE:
        raise ValueError("le bruit HDBSCAN (−1) n'est pas un groupe")
    status = cluster_status(con, cfg, encoder_id, min_checked).set_index("cluster")
    if cluster not in status.index:
        raise ValueError(
            f"groupe inconnu, ou tout entier sur des points d'écoute de test : {cluster}"
        )
    row = status.loc[cluster]
    heard = row["label"]
    if not row["homogeneous"] and not force:
        raise ValueError(
            f"groupe {cluster} non homogène ou trop peu écouté ({row['n_listened']} écoutes, "
            f"labels {row['labels']}) : écouter encore, ou `kit <détecteur> cluster-label --force`"
        )
    label = label or heard
    if label is None:
        raise ValueError("label à donner : le groupe n'a pas de label unique")
    if heard is not None and label != heard and not force:
        raise ValueError(f"le groupe {cluster} a été entendu « {heard} », pas « {label} »")
    assignments = _groups(cfg, encoder_id)
    members = assignments.loc[assignments["cluster"] == cluster]
    codes = _unsearched_in(con, members).get(int(cluster), [])
    if codes and not force:
        raise ValueError(
            f"groupe {cluster} : {', '.join(codes)} pas cherchée(s), ou douteuse(s), dans une "
            "partie de ses écoutes ; l'étiqueter en bloc en ferait un négatif de cette cible : "
            "réécouter ces fenêtres pour toutes les cibles, ou `kit <détecteur> cluster-label "
            "--force`"
        )
    todo = members.loc[~annotation_status(con, members)["heard"], "window_id"].tolist()
    return append_labels_bulk(
        con,
        todo,
        label,
        "bulk",
        {
            "propagated_from_cluster": int(cluster),
            "encoder_id": encoder_id,
            "checked": int(row["n_listened"]),
            # Un refus outrepassé, quel qu'il soit.
            "forced": bool(not row["homogeneous"] or codes or (heard and label != heard)),
        },
        annotator,
    )


# --- Carte des embeddings (YAPAT fait maison, sélection à la main) --------------------------------


def embedding_map(
    con: sqlite3.Connection,
    cfg: dict,
    encoder_id: str,
    n: int = 5000,
    method: str = "auto",
    site: str | None = None,
    seed: int = 0,
) -> pd.DataFrame:
    """Échantillon du stock projeté en 2-D (x, y) avec son label s'il en a un et son score de
    tête s'il existe : la carte du poste d'annotation, où l'on entoure une zone à écouter. Les
    points d'écoute de test du plan n'y sont pas : la zone entourée devient une file.
    `attrs["test_points_skipped"]` les compte, comme dans `select_candidates`.

    `method` : umap (si installé), tsne, pca ; auto = umap sinon t-SNE (PCA au-delà de 20 000
    fenêtres, t-SNE devenant lent)."""
    from sklearn.decomposition import PCA

    from kit.inputs.frozen import reserved_recordings

    exclude = reserved_recordings(cfg)
    held = _held_count(con, exclude, site=site)
    meta, X = _open_sample(con, cfg, encoder_id, n, site, seed, exclude)
    X = l2_normalize(X)
    if len(meta) < 3:
        beyond = " hors des points d'écoute de test" if held else ""
        raise ValueError(f"trop peu d'embeddings pour {encoder_id}{beyond}")
    Z = PCA(n_components=min(50, X.shape[1], len(X) - 1), random_state=seed).fit_transform(X)
    if method == "auto":
        try:
            import umap  # noqa: F401

            method = "umap"
        except ImportError:
            method = "tsne" if len(meta) <= 20000 else "pca"
    if method == "umap":
        import umap

        xy = umap.UMAP(n_components=2, random_state=seed).fit_transform(Z)
    elif method == "tsne":
        from sklearn.manifold import TSNE

        perplexity = max(2.0, min(30.0, (len(Z) - 1) / 3))
        xy = TSNE(2, perplexity=perplexity, random_state=seed, init="pca").fit_transform(Z)
    elif method == "pca":
        xy = Z[:, :2]
    else:
        raise ValueError(f"projection inconnue : {method!r} (umap, tsne, pca)")
    out = meta.assign(x=xy[:, 0], y=xy[:, 1], dur_s=encoder_params(con, encoder_id)["window_s"])
    status = annotation_status(con, out)  # labels de fenêtre et intervalles (n° 182)
    out = out.assign(label=status["label"].where(status["heard"], "non écouté"))
    if held:
        out.attrs["test_points_skipped"] = held
    return out


def map_selection(con: sqlite3.Connection, selected: pd.DataFrame) -> pd.DataFrame:
    """File de candidats à partir des points entourés sur la carte, avec le compte des
    enregistrements de test que la carte a écartés (`test_points_note`)."""
    out = _finish(con, selected.assign(score=np.nan), "map", "coverage")
    if held := selected.attrs.get("test_points_skipped"):
        out.attrs["test_points_skipped"] = held
    return out


# --- Passerelle vers un outil externe (Raven, Audacity, YAPAT…) -----------------------------------


def export_clips(
    cfg: dict,
    candidates: pd.DataFrame,
    name: str,
    context_s: float = 2.0,
    channel: int | str = 0,
    tracks: Any = None,
) -> Path:
    """Extraits WAV des candidats (fenêtre ± `context_s`) dans `paths.exports/<nom>/`, avec
    `manifest.csv` (extrait → enregistrement, décalage, durée, piste) : de quoi les ouvrir dans
    Raven, Audacity, YAPAT ou tout autre outil. L'audio d'origine n'est que lu. Piste : celle de
    chaque enregistrement (`tracks`, `channels.recording_tracks` : S60), à défaut `channel`.
    Un dossier de `audio.renamed` est lu sous son nom sur le disque (`locate.stored_file`)."""
    from kit.core.locate import stored_file
    from kit.embedding.channels import track_value

    tracks = tracks if tracks is not None else {}
    import soundfile as sf

    from kit.annotation.workbench import read_clip

    directory = config_path(cfg, "exports") / name
    directory.mkdir(parents=True, exist_ok=True)
    rows = []
    for i, c in enumerate(candidates.itertuples()):
        track = track_value(tracks.get(c.recording_id, channel))
        file = stored_file(config_path(cfg, "raw"), c.path, cfg["audio"].get("renamed"))
        wav, sr, start = read_clip(file.parent, file.name, c.offset_s, c.dur_s, context_s, track)
        clip = f"{i:05d}_{Path(str(c.path)).stem}_{c.offset_s:.2f}.wav"
        sf.write(directory / clip, wav, sr, subtype="PCM_16")
        rows.append(
            {
                "clip": clip,
                "recording_id": c.recording_id,
                "offset_s": c.offset_s,
                "dur_s": c.dur_s,
                "clip_start_s": start,
                "channel": track,
                "site": c.site,
                "mic_id": c.mic_id,
                "reason": c.reason,
            }
        )
    manifest = directory / "manifest.csv"
    pd.DataFrame(rows).to_csv(manifest, index=False)
    return manifest
