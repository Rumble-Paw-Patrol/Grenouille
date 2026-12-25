"""Tirage par plan du lot 1 (DECISIONS §5.1–5.5, n° 157, n° 196) : sans détecteur ni score,
graine fixée, tout avant écoute.

1. **Partition des points** (`draw_partition`) : niveau 2, un site 2026 entier ; niveau 1,
   20 % des points de chacun des autres sites 2026 ; niveau 3, une station 2023 sur deux par
   site. Tout le reste va à l'entraînement. Un point 2026 est le couple site/micro
   (`recordings_table`, n° 38) ; un point 2023 est la station (Kaw C, Kaw D…), qui garde ses
   micros successifs (`plan.stations_2023`). La partition est versionnée
   (`plan.partition_file`) et relue ensuite telle quelle : on ne la tire qu'une fois. Une fois
   écrite, elle écarte les points de test de tout apprentissage (`point_levels`, garde-fou de
   `inputs/frozen.py`).
2. **Lot d'entraînement 1** (`training_lot`) : extraits de 30 s, début tiré au hasard dans
   l'enregistrement. 3 par point 2026 (pic du matin, pic du soir, une autre tranche au
   hasard) ; 50 par station 2023 (périodes haute 50 % dont deux tiers en février–mars,
   transition 20 %, basse 30 % ; pics 60 %, autres tranches 40 %).
3. **Jeu de test** (`evaluation_set`) : enregistrements de 2 min entiers sur les points tenus à
   l'écart. Strate = niveau × site × tranche (× période en 2023) ; dans une strate, des
   couples (point, jour) distincts tirés au hasard, puis un enregistrement au hasard dans
   chacun. La probabilité d'inclusion est donc exacte : n_h / M_h × 1 / R, avec M_h les
   couples (point, jour) de la strate et R les enregistrements du couple tiré. Le tirage est
   réparti entre strates en proportion de M_h × poids (pics × 2, période haute × 2).
   Chaque enregistrement tiré est écouté en extraits consécutifs de `plan.test.extract_s`
   (30 s : quatre par enregistrement), à la suite dans la file : l'unité tirée reste
   l'enregistrement entier, le poste n'a que 30 s à afficher à la fois.

Partout : au plus un enregistrement par point, jour et tranche ; enregistrements écartés par
un drapeau et enregistrements labellisés avant le tirage (écoutes ciblées : leur sélection
n'était pas aléatoire) exclus ; pluie et saturation restent. « Avant le
tirage » : label ou intervalle créé avant `plan.labels_before` ; les écoutes postérieures
n'entrent pas dans le tirage, sinon chaque relance déplacerait le lot 1 et le test et
fausserait les probabilités d'inclusion. Sans cette date, tout label exclut.

Les deux jeux (« 2026 » : points site/micro ; « 2023 » : stations) se lisent dans
`plan.jeux` (`points`, `stations`) du détecteur (B1 de l'audit de portabilité, lot 12a) ; les
textes ci-dessus gardent les noms de ceux de Blanci.
"""

from __future__ import annotations

import functools
import sqlite3
import unicodedata
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from kit.annotation.workbench import CANDIDATE_COLUMNS
from kit.core.heures import utc_offsets
from kit.inputs.dataset import local_days, local_minutes, recordings_table
from kit.inputs.qc import excluding_flags, is_excluded

TRAIN = "entrainement"
LEVELS = ("niveau1", "niveau2", "niveau3")
PEAKS = ("pic_matin", "pic_soir")
# Colonnes ajoutées à la file du poste (relues telles quelles par `load_candidates`).
PLAN_COLUMNS = ["point", "niveau", "strate", "prob_tirage"]


def plan_datasets(cfg: dict) -> tuple[str, str]:
    """(jeu des points site/micro, jeu des stations) : `plan.jeux.points` et
    `plan.jeux.stations` (Blanci : « 2026 », « 2023 »). ValueError qui dit la clé s'il en manque
    une : plus de jeux écrits en dur (B1 de l'audit de portabilité)."""
    jeux = (cfg.get("plan") or {}).get("jeux") or {}
    missing = [key for key in ("points", "stations") if not str(jeux.get(key) or "").strip()]
    if missing:
        raise ValueError(
            f"plan.jeux.{', plan.jeux.'.join(missing)} manquant : les deux jeux du plan "
            '(ex. jeux: {points: "2026", stations: "2023"}, ceux de Blanci)'
        )
    return str(jeux["points"]), str(jeux["stations"])


# --- Enregistrements éligibles ------------------------------------------------------------------


def _tranche(minutes: pd.Series, tranches: dict[str, list[int]]) -> pd.Series:
    """Tranche horaire (heure locale, [début, fin[) ; hors tranche (nuit) : None."""
    hours = minutes / 60
    out = pd.Series(None, index=minutes.index, dtype=object)
    for name, (start, stop) in tranches.items():
        out[(hours >= start) & (hours < stop)] = name
    return out


def _period(months: pd.Series, periods: dict[str, list[int]]) -> pd.Series:
    """Période 2023 (§5.3) par mois local : haute_fevmars, haute (reste de décembre–avril),
    transition, basse."""
    out = pd.Series(None, index=months.index, dtype=object)
    for name, wanted in periods.items():
        out[months.isin(wanted)] = name
    return out


def station_of(cfg: dict) -> dict[tuple[str, str], str]:
    """(site, micro) 2023 → point « site/station » (`plan.stations_2023`)."""
    return {
        (site, mic): f"{site}/{station}"
        for site, stations in cfg["plan"]["stations_2023"].items()
        for station, mics in stations.items()
        for mic in mics
    }


def eligible_recordings(con: sqlite3.Connection, cfg: dict) -> pd.DataFrame:
    """Enregistrements tirables, avec point, jour, tranche et période locaux.

    Écartés : drapeau d'exclusion (`qc.excluding_flags`), hors tranche horaire, labellisés avant
    le tirage (une fenêtre ou un intervalle créé avant `plan.labels_before`, quelle qu'en soit la
    source ; sans cette date, tout label). Les écoutes postérieures ne changent pas le vivier."""
    plan = cfg["plan"]
    _points, stations_set = plan_datasets(cfg)
    rec = recordings_table(con)
    keys = excluding_flags(cfg)
    rec = rec[~rec["qc_flags"].map(lambda q: is_excluded(q, keys))].copy()
    cutoff = plan.get("labels_before")
    before, params = ("", ()) if cutoff is None else (" WHERE {0} IS NULL OR {0} < ?", (cutoff,))
    labelled = {
        r[0]
        for r in con.execute(
            "SELECT DISTINCT w.recording_id FROM labels l JOIN windows w USING (window_id)"
            + before.format("l.created_at")
            + " UNION SELECT DISTINCT recording_id FROM spans"
            + before.format("created_at"),
            params * 2,
        )
    }
    rec = rec[~rec["recording_id"].isin(labelled)]
    stations = station_of(cfg)
    is_2023 = rec["dataset"].astype(str) == stations_set
    rec.loc[is_2023, "point"] = [
        stations.get((s, m), f"{s}/{m}")
        for s, m in zip(rec.loc[is_2023, "site"], rec.loc[is_2023, "mic_id"], strict=True)
    ]
    # Heure locale au fuseau du jeu (`recorder.dataset_utc_offset_h`, S53 de l'audit de
    # portabilité), sinon `recorder.filename_utc_offset_h`.
    offset = utc_offsets(cfg, rec["dataset"])
    rec["day"] = local_days(rec["start_utc"], offset)
    rec["tranche"] = _tranche(local_minutes(rec["start_utc"], offset), plan["tranches"])
    months = pd.to_datetime(rec["day"]).dt.month
    rec["period"] = np.where(is_2023, _period(months, plan["periods_2023"]), None)
    return rec[rec["tranche"].notna()].reset_index(drop=True)


# --- 1. Partition des points --------------------------------------------------------------------


def draw_partition(rec: pd.DataFrame, cfg: dict) -> pd.DataFrame:
    """Une ligne par point : dataset, site, point, micros, niveau (niveau1/2/3 ou
    entrainement). Graine `plan.seed`."""
    plan = cfg["plan"]
    points_set, _stations = plan_datasets(cfg)
    rng = np.random.default_rng(plan["seed"])
    points = (
        rec.groupby(["dataset", "site", "point"])["mic_id"]
        .agg(lambda s: " ".join(sorted(set(s))))
        .rename("micros")
        .reset_index()
        .sort_values(["dataset", "site", "point"])
        .reset_index(drop=True)
    )
    points["niveau"] = TRAIN
    level2 = plan["level2_site"]
    for (dataset, site), part in points.groupby(["dataset", "site"], sort=True):
        if str(dataset) == points_set and site == level2:
            points.loc[part.index, "niveau"] = "niveau2"
        elif str(dataset) == points_set:
            k = max(1, round(plan["level1_fraction"] * len(part)))
            points.loc[rng.choice(part.index, size=k, replace=False), "niveau"] = "niveau1"
        else:  # 2023 : une station sur deux (la moitié, arrondie à l'inférieur, au moins 1)
            k = max(1, len(part) // 2)
            points.loc[rng.choice(part.index, size=k, replace=False), "niveau"] = "niveau3"
    if level2 not in set(points.loc[points["dataset"].astype(str) == points_set, "site"]):
        raise ValueError(f"site du niveau 2 introuvable en {points_set} : {level2}")
    return points


def read_partition(path: Path) -> pd.DataFrame:
    return pd.read_csv(path, dtype={"dataset": str})


def _nfc(name: Any) -> Any:
    return unicodedata.normalize("NFC", name) if isinstance(name, str) else name


def point_levels(rec: pd.DataFrame, partition: pd.DataFrame, cfg: dict) -> pd.Series:
    """Niveau de chaque enregistrement de `rec` (`dataset`, `site`, `mic_id`) d'après la partition
    écrite : un des `LEVELS` (point d'écoute de test), `TRAIN`, ou None (hors de la partition).
    Sert au garde-fou de `inputs/frozen.py`, qui écarte les points de test de l'apprentissage.

    Un point d'écoute se reconnaît à (jeu, site, micro), jamais au micro seul : un enregistreur
    reposé dans une autre forêt y fait un autre point. Dans l'ordre :
    1. la colonne `micros` du fichier : tous les enregistreurs successifs d'une station ;
    2. un micro ajouté depuis à une station de `plan.stations_2023` suit le niveau de sa station ;
    3. un site tenu à l'écart en entier (toutes ses lignes au niveau 2) l'est aussi pour un micro
       ou un jeu arrivés après le tirage : on y mesure un site jamais entendu ;
    4. sans micro connu, dans un jeu de la partition et sur un site qui a un point de test : de
       test, rien ne prouvant le contraire.
    Un même micro sur deux points d'un site (déplacé en cours de campagne) : de test si l'un des
    deux l'est, la partition ne dit pas à quelle date il a bougé."""
    missing = {"dataset", "site", "point", "micros", "niveau"} - set(partition.columns)
    unknown = set() if missing else set(partition["niveau"]) - {TRAIN, *LEVELS}
    if missing or unknown:
        what = f"colonnes absentes {sorted(missing)}" if missing else f"niveaux {unknown} inconnus"
        raise ValueError(f"partition des points d'écoute illisible : {what}")
    # « é » s'écrit en un ou deux caractères selon le système : mêmes noms des deux côtés.
    partition = partition.assign(site=[_nfc(s) for s in partition["site"]])
    known: dict[tuple[str, str, str], str] = {}

    def add(key: tuple[str, str, str], level: str) -> None:
        if known.get(key, TRAIN) == TRAIN:  # le test l'emporte
            known[key] = level

    rows = list(partition.astype({"dataset": str}).itertuples())
    for row in rows:
        for mic in str(row.micros).split():
            add((row.dataset, row.site, mic), row.niveau)
    if (cfg.get("plan") or {}).get("stations_2023"):
        _points, stations_set = plan_datasets(cfg)
        of_point = {row.point: row.niveau for row in rows if row.dataset == stations_set}
        for (site, mic), point in station_of(cfg).items():
            if point in of_point:
                add((stations_set, _nfc(site), str(mic)), of_point[point])
    per_site = partition.groupby("site")["niveau"].agg(set)
    whole = {site for site, levels in per_site.items() if levels == {"niveau2"}}
    unnamed = {(row.dataset, row.site): row.niveau for row in rows if row.niveau in LEVELS}

    @functools.cache  # une fois par (jeu, site, micro) : l'inventaire a 100 000 lignes
    def level(dataset: str, site: str, mic: Any) -> str | None:
        if site in whole:
            return "niveau2"
        if pd.isna(mic) or not str(mic).strip():
            return unnamed.get((dataset, site))
        return known.get((dataset, site, str(mic)))

    values = [
        level(str(d), _nfc(s), m)
        for d, s, m in zip(rec["dataset"], rec["site"], rec["mic_id"], strict=True)
    ]
    return pd.Series(values, index=rec.index, dtype=object)


# --- Tirage commun -----------------------------------------------------------------------------


def _pick_days(pool: pd.DataFrame, k: int, rng: np.random.Generator) -> tuple[pd.DataFrame, int]:
    """k jours distincts du pool (un point, une tranche…), puis un enregistrement au hasard
    dans chacun. Renvoie les enregistrements tirés (colonne `n_day` : enregistrements du jour)
    et le nombre de jours disponibles."""
    days = sorted(pool["day"].unique())
    if not days or k <= 0:
        return pool.iloc[:0], len(days)
    chosen = rng.choice(days, size=min(k, len(days)), replace=False)
    rows = []
    for day in chosen:
        same = pool[pool["day"] == day]
        row = same.iloc[[int(rng.integers(len(same)))]].assign(n_day=len(same))
        rows.append(row)
    return pd.concat(rows), len(days)


def _largest_remainder(weights: pd.Series, n: int, caps: pd.Series) -> pd.Series:
    """n réparti en proportion de `weights` (plus forts restes), sans dépasser `caps`."""
    out = pd.Series(0, index=weights.index, dtype="int64")
    left = n
    active = weights[(weights > 0) & (caps > 0)].index
    while left > 0 and len(active):
        share = weights[active] / weights[active].sum() * left
        base = np.minimum(
            np.floor(share).astype("int64"), caps[active].astype("int64") - out[active]
        )
        out[active] += base
        left -= int(base.sum())
        room = active[out[active] < caps[active]]
        if left > 0 and len(room):
            rest = (share - np.floor(share))[room].sort_values(ascending=False, kind="stable")
            for key in rest.index[:left]:
                out[key] += 1
                left -= 1
        active = active[out[active] < caps[active]]
        if base.sum() == 0 and left > 0 and not len(room):
            break
    return out


def _as_queue(picked: pd.DataFrame, offsets, dur_s, seed: int) -> pd.DataFrame:
    out = picked.assign(offset_s=offsets, dur_s=dur_s, score=np.nan, source="plan")
    out = out.reindex(columns=CANDIDATE_COLUMNS + PLAN_COLUMNS)
    return out.sample(frac=1.0, random_state=seed).reset_index(drop=True)


# --- 2. Lot d'entraînement 1 ---------------------------------------------------------------------


def _quota(n: int, shares: dict[str, float]) -> dict[str, int]:
    weights = pd.Series(shares, dtype=float)
    return _largest_remainder(weights, n, pd.Series(n, index=weights.index)).to_dict()


def training_lot(rec: pd.DataFrame, partition: pd.DataFrame, cfg: dict) -> pd.DataFrame:
    """Extraits de 30 s des points d'entraînement (§5.4). Colonnes du poste + point, niveau,
    strate (prob_tirage vide : l'entraînement n'est pas repondéré)."""
    plan, lot = cfg["plan"], cfg["plan"]["lot1"]
    points_set, stations_set = plan_datasets(cfg)
    rng = np.random.default_rng(plan["seed"] + 1)
    train = set(partition.loc[partition["niveau"] == TRAIN, "point"])
    rec = rec[rec["point"].isin(train)]
    others = [t for t in plan["tranches"] if t not in PEAKS]
    picked = []
    for _point, part in rec[rec["dataset"].astype(str) == points_set].groupby("point", sort=True):
        tranches = [*PEAKS, str(rng.choice(others))][: lot["per_point_2026"]]
        for tranche in tranches:
            got, _ = _pick_days(part[part["tranche"] == tranche], 1, rng)
            picked.append(got.assign(strate=f"{points_set}/{tranche}"))
    for _point, part in rec[rec["dataset"].astype(str) == stations_set].groupby("point", sort=True):
        per_period = _quota(lot["per_station_2023"], lot["periods_2023"])
        for period, n in per_period.items():
            n_peak = round(lot["peak_share"] * n)
            wanted = [PEAKS[i % 2] for i in range(n_peak)]
            rng.shuffle(wanted)  # le pic en plus (n impair) tombe au hasard
            wanted += [str(rng.choice(others)) for _ in range(n - n_peak)]
            for tranche in sorted(set(wanted)):
                k = wanted.count(tranche)
                pool = part[(part["period"] == period) & (part["tranche"] == tranche)]
                got, _ = _pick_days(pool, k, rng)
                picked.append(got.assign(strate=f"{stations_set}/{period}/{tranche}"))
    out = pd.concat(picked, ignore_index=True)
    extract = float(lot["extract_s"])
    room = (out["duration_s"].astype(float) - extract).clip(lower=0)
    offsets = np.round(rng.uniform(0, 1, len(out)) * room, 1)
    out = out.assign(niveau=TRAIN, reason="lot1/" + out["strate"], prob_tirage=np.nan)
    return _as_queue(out, offsets, extract, plan["seed"])


# --- 3. Jeu de test ----------------------------------------------------------------------------


def evaluation_set(rec: pd.DataFrame, partition: pd.DataFrame, cfg: dict) -> pd.DataFrame:
    """Enregistrements entiers des points tenus à l'écart (§5.5), avec leur probabilité
    d'inclusion (`prob_tirage`), coupés en extraits si `plan.test.extract_s`."""
    plan, test = cfg["plan"], cfg["plan"]["test"]
    rng = np.random.default_rng(plan["seed"] + 2)
    level = partition.set_index("point")["niveau"]
    rec = rec[rec["point"].map(level).isin(LEVELS)].copy()
    rec["niveau"] = rec["point"].map(level)
    rec["strate"] = (
        rec["niveau"]
        + "/"
        + rec["site"]
        + "/"
        + np.where(rec["period"].notna(), rec["period"].astype(str) + "/", "")
        + rec["tranche"]
    )
    rec["psu"] = rec["point"] + "|" + rec["day"]
    strata = rec.groupby("strate").agg(
        niveau=("niveau", "first"),
        tranche=("tranche", "first"),
        period=("period", "first"),
        m=("psu", "nunique"),
    )
    weight = strata["m"].astype(float)
    weight[strata["tranche"].isin(PEAKS)] *= test["peak_weight"]
    weight[strata["period"].isin(test["high_periods"])] *= test["high_weight"]
    per_level = _quota(test["n"], {lv: 1.0 for lv in sorted(strata["niveau"].unique())})
    alloc = pd.concat(
        [
            _largest_remainder(
                weight[strata["niveau"] == lv], n, strata.loc[strata["niveau"] == lv, "m"]
            )
            for lv, n in per_level.items()
        ]
    )
    picked = []
    for strate, n in alloc.items():
        if n <= 0:
            continue
        units = rec[rec["strate"] == strate]
        psus = sorted(units["psu"].unique())
        chosen = rng.choice(psus, size=int(n), replace=False)
        for psu in chosen:
            same = units[units["psu"] == psu]
            row = same.iloc[[int(rng.integers(len(same)))]]
            picked.append(row.assign(prob_tirage=n / len(psus) / len(same)))
    out = pd.concat(picked, ignore_index=True)
    out = out.assign(reason="test_v1/" + out["strate"])
    queue = _as_queue(out, 0.0, out["duration_s"].astype(float).round(2).to_numpy(), plan["seed"])
    extract = test.get("extract_s")
    return split_extracts(queue, float(extract)) if extract else queue


def split_extracts(queue: pd.DataFrame, extract_s: float) -> pd.DataFrame:
    """Chaque ligne (enregistrement entier) coupée en extraits consécutifs de `extract_s`, à la
    suite dans la file et dans le même ordre d'enregistrements. Le nombre d'extraits est la
    durée arrondie en multiples de `extract_s` (120 s → 4) ; le dernier va jusqu'au bout."""
    rows = []
    for row in queue.itertuples(index=False):
        start, dur = float(row.offset_s), float(row.dur_s)
        k = max(1, int(np.floor(dur / extract_s + 0.5)))
        cuts = [start + i * extract_s for i in range(k)] + [start + dur]
        for a, b in zip(cuts[:-1], cuts[1:], strict=True):
            rows.append(row._replace(offset_s=round(a, 2), dur_s=round(b - a, 2)))
    return pd.DataFrame(rows, columns=queue.columns)


def draw_plan(con: sqlite3.Connection, cfg: dict, partition_path: Path) -> dict[str, Any]:
    """Partition (relue si `partition_path` existe, tirée et écrite sinon), lot 1, test v1."""
    rec = eligible_recordings(con, cfg)
    if partition_path.exists():
        partition, drawn = read_partition(partition_path), False
    else:
        partition, drawn = draw_partition(rec, cfg), True
        partition_path.parent.mkdir(parents=True, exist_ok=True)
        partition.to_csv(partition_path, index=False)
    return {
        "partition": partition,
        "partition_drawn": drawn,
        "lot1": training_lot(rec, partition, cfg),
        "test": evaluation_set(rec, partition, cfg),
    }
