"""Jeu gelé (§6) : le jeu de test, enregistrements écoutés en entier, mis de côté pour toujours.

La validation croisée (folds groupés par micro) sert à choisir : C, seuil, encodeur, fusion.
Le jeu gelé ne sert qu'à juger, une fois les choix faits.

Un jeu gelé est une liste d'enregistrements figée à une date, versionnée
(`paths.frozen_test/jeu_gele_<version>.csv`, en lecture seule). Ses enregistrements :
- ne servent **jamais** à entraîner ni à régler quoi que ce soit : ni tête, ni seuil, ni
  benchmark, ni template de baseline, ni requête de similarité, ni fusion ;
- servent à mesurer, toujours sur les mêmes enregistrements : comparer deux versions de la
  tête ou deux encodeurs avant de basculer, tracer la courbe d'apprentissage, décider l'arrêt
  des tours d'annotation (gain d'AP < 0,02 sur deux tours, §5).

Sans jeu gelé, chaque mesure se fait sur des données qui ont aidé à construire le modèle
(directement, ou en guidant nos choix) : elle est optimiste, et de plus en plus à mesure que
les tours s'enchaînent. Un nouveau gel crée une nouvelle version ; une version existante ne
change jamais.
"""

from __future__ import annotations

import os
import sqlite3
import stat
from pathlib import Path

import pandas as pd

from kit.core.config import config_path
from kit.core.db import utc_now
from kit.inputs.dataset import current_intervals, current_labels, load_spans, recordings_table
from kit.inputs.labels import POSITIVE_LABELS, TARGET_CODES, target_of

PREFIX = "jeu_gele_"


def frozen_directory(cfg: dict) -> Path:
    return config_path(cfg, "frozen_test")


def frozen_versions(cfg: dict) -> dict[str, pd.DataFrame]:
    """{version: liste des enregistrements} de tous les gels."""
    directory = frozen_directory(cfg)
    if not directory.is_dir():
        return {}
    return {
        path.stem.removeprefix(PREFIX): pd.read_csv(path)
        for path in sorted(directory.glob(f"{PREFIX}*.csv"))
    }


def frozen_recordings(cfg: dict, versions: list[str] | None = None) -> set[str]:
    """Identifiants des enregistrements gelés (toutes versions par défaut)."""
    frozen = frozen_versions(cfg)
    wanted = versions or list(frozen)
    unknown = set(wanted) - set(frozen)
    if unknown:
        raise ValueError(f"jeu gelé inconnu : {sorted(unknown)} (existants : {sorted(frozen)})")
    return {rid for v in wanted for rid in frozen[v]["recording_id"]}


def freeze(
    con: sqlite3.Connection, cfg: dict, source: Path, version: str, by_point: bool = False
) -> tuple[Path, dict]:
    """Gèle les enregistrements d'une file CSV (colonne recording_id) sous `version`.

    Refuse d'écraser une version existante. Renvoie le chemin et un bilan : nombre
    d'enregistrements, déjà gelés ailleurs, et labels existants qui sortent de l'entraînement ;
    de même pour l'annotation par intervalles (extraits, intervalles valables, n° 182).

    Points (site/micro) : un enregistrement gelé dont le point a d'autres enregistrements
    annotés hors du gel n'est pas jugé hors site ; les enregistrements d'un même micro
    partagent fond et faune (S5 de l'audit de portabilité : Gunshot, 13 enregistrements par
    point, gel au hasard de 20 % : 99,7 % des gelés partagent leur point avec l'entraînement).
    Le bilan les compte (`n_points`, `shared_points`, `shared_recordings` : enregistrements
    annotés hors du gel sur ces points). `by_point` : le gel prend les points entiers, tous
    leurs enregistrements de l'inventaire (`added_by_point` : ceux ajoutés à la liste).
    """
    target = frozen_directory(cfg) / f"{PREFIX}{version}.csv"
    if target.exists():
        raise FileExistsError(f"le jeu gelé {version} existe déjà ({target}) : jamais réécrit")
    ids = pd.read_csv(source)["recording_id"].drop_duplicates()
    recordings = recordings_table(con).set_index("recording_id")
    unknown = set(ids) - set(recordings.index)
    if unknown:
        raise ValueError(f"{len(unknown)} enregistrements inconnus de l'inventaire dans {source}")
    points = set(recordings.loc[ids, "point"])
    added = 0
    if by_point:
        same = recordings.index[recordings["point"].isin(points) & ~recordings.index.isin(ids)]
        ids = pd.concat([ids, pd.Series(same, name="recording_id")], ignore_index=True)
        added = len(same)
    table = recordings.loc[ids, ["path", "site", "mic_id", "start_utc"]].reset_index()
    table["frozen_at"] = utc_now()

    labels = current_labels(con)
    withdrawn = labels[labels["recording_id"].isin(ids)]
    spans, intervals = load_spans(con)
    annotated = set(labels["recording_id"]) | set(spans["recording_id"])
    every_interval = current_intervals(spans, intervals)
    intervals = every_interval[every_interval["recording_id"].isin(ids)]
    already = frozen_recordings(cfg)
    outside = annotated - set(ids) - already  # ce qui reste à l'entraînement
    shared = recordings.loc[sorted(outside & set(recordings.index)), "point"]
    shared = shared[shared.isin(points)]
    by_target = _targets_withdrawn(withdrawn, intervals, labels, every_interval, set(ids) | already)
    report = {
        **by_target,
        "n_recordings": len(table),
        "already_frozen": len(set(ids) & already),
        "labels_withdrawn": len(withdrawn),
        "positive_labels_withdrawn": int(withdrawn["label"].isin(POSITIVE_LABELS).sum()),
        "spans_withdrawn": int(spans["recording_id"].isin(ids).sum()),
        "intervals_withdrawn": len(intervals),
        "positive_intervals_withdrawn": int(intervals["label"].isin(POSITIVE_LABELS).sum()),
        "n_points": len(points),
        "shared_points": int(shared.nunique()),
        "shared_recordings": len(shared),
        "added_by_point": added,
    }
    target.parent.mkdir(parents=True, exist_ok=True)
    table.to_csv(target, index=False)
    os.chmod(target, stat.S_IREAD | stat.S_IRGRP | stat.S_IROTH)  # lecture seule
    return target, report


def _targets_withdrawn(
    withdrawn: pd.DataFrame,
    intervals: pd.DataFrame,
    labels: pd.DataFrame,
    every: pd.DataFrame,
    frozen_ids: set[str],
) -> dict[str, int]:
    """Bilan du gel cible par cible (F28 de l'audit de portabilité, règle `n_<code>`), pour
    chaque code de `cibles.yaml` : `n_<code>_labels` (labels positifs de la cible retirés),
    `n_<code>_intervals` (intervalles positifs valables retirés), `n_<code>_recordings`
    (enregistrements gelés où la cible est tracée) et `n_<code>_left` (enregistrements où elle
    est tracée qui restent à l'entraînement, hors de tous les gels et hors verdicts d'un autre
    détecteur). `withdrawn` et `intervals` : labels et intervalles valables des gelés ; `every` :
    tous les intervalles valables."""
    from kit.inputs.dataset import DETECTOR_VERDICT_SOURCES

    own = labels[~labels["source"].isin(DETECTOR_VERDICT_SOURCES)]
    heard = pd.concat(
        [own[["recording_id", "label"]], every[["recording_id", "label"]]], ignore_index=True
    )
    heard = heard[heard["label"].isin(POSITIVE_LABELS)]
    left = heard[~heard["recording_id"].isin(frozen_ids)]
    gone = pd.concat(
        [withdrawn[["recording_id", "label"]], intervals[["recording_id", "label"]]],
        ignore_index=True,
    )
    gone = gone[gone["label"].isin(POSITIVE_LABELS)]
    out: dict[str, int] = {}
    for code in TARGET_CODES:
        out[f"n_{code}_labels"] = int(
            (withdrawn["label"].isin(POSITIVE_LABELS) & (withdrawn["label"].map(target_of) == code))
            .sum()
        )  # fmt: skip
        out[f"n_{code}_intervals"] = int(
            (intervals["label"].isin(POSITIVE_LABELS) & (intervals["label"].map(target_of) == code))
            .sum()
        )  # fmt: skip
        for key, frame in (("recordings", gone), ("left", left)):
            mine = frame["label"].map(target_of) == code
            out[f"n_{code}_{key}"] = int(frame.loc[mine, "recording_id"].nunique())
    return out
