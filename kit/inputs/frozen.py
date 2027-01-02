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

**Garde du jeu de test.** Un détecteur dont le plan a une partition écrite (`plan.partition_file`,
`annotation/plan.py`) réserve des points d'écoute au test, qu'ils soient gelés ou non. Tous leurs
enregistrements sont donc écartés comme des gelés : `frozen_recordings` les ajoute à ce que ses
appelants (tête, folds, bancs, empilement, fusion, références, sélection) n'apprennent pas, avec
un message sur la sortie d'erreur. Écarter le point entier, et non les seuls enregistrements
écoutés pour le test, suit la validation par blocs (Roberts et al. 2017, Ecography 40, 913-929) :
deux enregistrements d'un même lieu partagent fond et faune. Les mesures sur un jeu gelé lisent
`frozen_versions`, qui ne rend que de vrais gels : la garde ne crée aucun jeu à juger.
`plan.hold_out_test: false` la lève, et le message le dit. Sans plan, rien ne change ; un plan
dont le fichier de partition manque ne réserve rien, et un message le dit.

Ce que la garde ne voit pas : des scores hors-fold rangés avant elle et relus sans passer par
`frozen_recordings` (`reserved_sources` les reconnaît) ; une tête apprise avant elle ; un code qui
lit les écoutes sans passer par `frozen_recordings`, et doit ôter lui-même `reserved_recordings`.
"""

from __future__ import annotations

import hashlib
import os
import re
import sqlite3
import stat
import sys
from contextlib import closing
from pathlib import Path

import pandas as pd

from kit.core.config import config_path, detector_path
from kit.core.db import utc_now
from kit.inputs.dataset import current_intervals, current_labels, load_spans, recordings_table
from kit.inputs.labels import POSITIVE_LABELS, TARGET_CODES, target_of

PREFIX = "jeu_gele_"
# Colonnes lues en texte telles quelles : un identifiant en chiffres seuls ou de la forme 1234e5
# serait lu comme un nombre, et un site nommé « NA » ou « nan » comme une case vide.
_AS_TEXT = {"recording_id": str, "site": str}


def frozen_directory(cfg: dict) -> Path:
    return config_path(cfg, "frozen_test")


def frozen_versions(cfg: dict) -> dict[str, pd.DataFrame]:
    """{version: liste des enregistrements} de tous les gels."""
    directory = frozen_directory(cfg)
    if not directory.is_dir():
        return {}
    return {
        path.stem.removeprefix(PREFIX): pd.read_csv(path, converters=_AS_TEXT)
        for path in sorted(directory.glob(f"{PREFIX}*.csv"))
    }


def latest_frozen(frozen: dict[str, pd.DataFrame]) -> str:
    """La version gelée la plus récente de `frozen_versions` : la plus grande date de gel
    (`frozen_at`, écrite par `freeze`). À date égale, ou sans cette colonne (rangée alors avant
    les datées), le nom départage en lisant ses nombres : v10 après v9."""

    def key(version: str) -> tuple[str, list]:
        table = frozen[version]
        dates = table["frozen_at"].dropna().astype(str) if "frozen_at" in table else []
        parts = re.split(r"([0-9]+)", version)  # texte, nombre, texte… : toujours comparable
        name = [int(p) if i % 2 else p for i, p in enumerate(parts)]
        return max(dates, default=""), name

    if not frozen:
        raise ValueError("aucun jeu gelé (kit <détecteur> freeze)")
    return max(frozen, key=key)


def frozen_recordings(
    cfg: dict, versions: list[str] | None = None, test_points: bool = True
) -> set[str]:
    """Enregistrements à ne jamais apprendre : ceux de tous les jeux gelés et, si le plan a une
    partition écrite, ceux des points d'écoute de test (`reserved_recordings`). `versions` : les
    gelés de ces versions seulement ; `test_points=False` : les gelés seulement."""
    frozen = frozen_versions(cfg)
    wanted = versions or list(frozen)
    unknown = set(wanted) - set(frozen)
    if unknown:
        raise ValueError(f"jeu gelé inconnu : {sorted(unknown)} (existants : {sorted(frozen)})")
    ids = {rid for v in wanted for rid in frozen[v]["recording_id"]}
    return ids if versions or not test_points else ids | reserved_recordings(cfg)


# --- Garde du jeu de test ------------------------------------------------------------------------

_SAID: set[str] = set()  # messages déjà affichés par ce processus (une seule fois chacun)


def partition_guard(cfg: dict) -> tuple[Path, bool] | None:
    """(fichier de partition du plan, garde active ?), ou None sans plan ou tant que la partition
    n'est pas écrite. ValueError si `plan.hold_out_test` n'est ni true ni false."""
    plan = cfg.get("plan") or {}
    if not plan.get("partition_file"):
        return None
    active = plan.get("hold_out_test", True)
    if not isinstance(active, bool):
        raise ValueError(f"plan.hold_out_test : true ou false attendu, pas {active!r}")
    path = detector_path(cfg, plan["partition_file"])
    if path.is_file():
        return path, active
    if active:
        _say(
            f"Attention : partition du plan introuvable ({path}) : aucun point d'écoute n'est "
            "réservé au test. Normal tant que le plan n'est pas tiré ; sinon, la récupérer avant "
            "d'entraîner (scripts/depots.sh pull)"
        )
    return None


def guard_tag(cfg: dict) -> str | None:
    """Empreinte courte des points d'écoute de test écartés, None si la garde ne joue pas ou si
    la base de `paths.db` n'a aucun enregistrement de ces points (base d'AnuraSet lue sous un
    détecteur qui a un plan). À ranger avec une tête ou des scores hors-fold : ceux d'avant la
    garde ont appris le test."""
    from kit.annotation.plan import TRAIN, read_partition

    found = partition_guard(cfg)
    if found is None or not found[1] or not _guarded(cfg, found[0])[0]:
        return None
    table = read_partition(found[0])
    held = table.loc[table["niveau"] != TRAIN, ["dataset", "site", "micros", "niveau"]]
    text = "\n".join(sorted("|".join(map(str, row)) for row in held.itertuples(index=False)))
    return f"{found[0].stem}:{hashlib.sha256(text.encode('utf-8')).hexdigest()[:12]}"


def guard_message(cfg: dict) -> str | None:
    """La phrase de la garde (combien d'écoutés sont écartés et pourquoi, ou garde levée), pour un
    rapport ou un journal ; None sans partition écrite ou sans point de test dans la base."""
    found = partition_guard(cfg)
    if found is None:
        return None
    reserved, heard, outside = _guarded(cfg, found[0])
    if not reserved:
        return None
    return _guard_message(len(reserved & heard), outside, found[0].name, found[1])


def reserved_recordings(cfg: dict) -> set[str]:
    """Enregistrements des points d'écoute de test du plan (`plan.point_levels`), écoutés ou non ;
    vide sans partition écrite, ou si `plan.hold_out_test: false`. Dit une fois par processus
    combien et pourquoi, sur la sortie d'erreur. Lit `paths.db` en lecture seule."""
    found = partition_guard(cfg)
    if found is None:
        return set()
    path, active = found
    reserved, heard, outside = _guarded(cfg, path)
    if not reserved:  # rien à garder : rien à dire
        return set()
    _say(_guard_message(len(reserved & heard), outside, path.name, active))
    return reserved if active else set()


def reserved_sources(cfg: dict, scores: pd.DataFrame) -> dict[str, int]:
    """{source : nombre d'enregistrements de points d'écoute de test} de scores hors-fold rangés
    (colonnes `source` et `recording_id`, `oof.load_oof`) ; seules les sources qui en ont. Ces
    scores datent d'avant la garde, ou d'une garde levée : les têtes des autres folds ont appris
    ces enregistrements. Retirer leurs lignes ne suffit donc pas, la source est à relancer."""
    touched = scores[scores["recording_id"].isin(reserved_recordings(cfg))]
    return {str(s): int(n) for s, n in touched.groupby("source")["recording_id"].nunique().items()}


def reserved_message(used: dict[str, int]) -> str:
    """Phrase qui dit les sources de `reserved_sources`, pour une erreur, un rapport ou la page."""
    named = ", ".join(f"{source} ({n} enregistrements)" for source, n in sorted(used.items()))
    return (
        "à relancer, car leurs têtes ont pu apprendre ou choisir sur des enregistrements réservés "
        f"au test : {named}"
    )


def _guarded(cfg: dict, path: Path) -> tuple[set[str], set[str], int]:
    """(enregistrements des points de test, enregistrements écoutés, nombre d'écoutés hors de la
    partition). Vides si la base n'existe pas ou n'a aucun point de test : les tables
    d'annotation ne sont alors pas lues (la base d'AnuraSet peut ne pas avoir `spans`)."""
    from kit.pipeline import read_only_database

    con = read_only_database(cfg)
    if con is None:
        return set(), set(), 0
    with closing(con):
        levels = _levels(con, cfg, path)
        reserved = _held(levels)
        if not reserved:
            return set(), set(), 0
        # CROSS JOIN : part des labels (quelques centaines), pas des millions de fenêtres.
        heard = {
            row[0]
            for row in con.execute(
                "SELECT recording_id FROM spans UNION SELECT w.recording_id "
                "FROM labels l CROSS JOIN windows w WHERE w.window_id = l.window_id"
            )
        }
    outside = int((levels["niveau"].isna() & levels["recording_id"].isin(heard)).sum())
    return reserved, heard, outside


def _levels(con: sqlite3.Connection, cfg: dict, path: Path) -> pd.DataFrame:
    """recording_id, dataset, site, mic_id, niveau (`plan.point_levels`) de tout l'inventaire."""
    from kit.annotation.plan import point_levels, read_partition

    rec = pd.read_sql_query("SELECT recording_id, dataset, site, mic_id FROM recordings", con)
    return rec.assign(niveau=point_levels(rec, read_partition(path), cfg))


def _held(levels: pd.DataFrame) -> set[str]:
    from kit.annotation.plan import LEVELS

    return set(levels.loc[levels["niveau"].isin(LEVELS), "recording_id"])


def _guard_message(n: int, outside: int, name: str, active: bool) -> str:
    """`n` : enregistrements écoutés sur les points de test ; `outside` : écoutés hors de la
    partition."""
    if not active:
        return (
            f"Attention : garde du jeu de test levée (plan.hold_out_test: false) : {n} "
            f"enregistrements écoutés sur les points d'écoute de test de {name} peuvent être "
            "appris ; un modèle appris ainsi ne peut plus être jugé sur eux"
        )
    text = (
        f"Garde du jeu de test : {n} enregistrements écoutés ne sont ni appris ni utilisés pour "
        f"choisir, car {name} réserve leur point d'écoute au test"
    )
    if outside:
        text += f" ; {outside} écoutés hors de la partition restent à l'entraînement"
    return text


def _say(text: str) -> None:
    if text not in _SAID:
        _SAID.add(text)
        print(text, file=sys.stderr, flush=True)


# --- Gel -----------------------------------------------------------------------------------------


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
    ids = pd.read_csv(source, converters=_AS_TEXT)["recording_id"].drop_duplicates()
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
    already = frozen_recordings(cfg, test_points=False)  # de vrais gels seulement
    guard = partition_guard(cfg)
    reserved = _held(_levels(con, cfg, guard[0])) if guard and guard[1] else set()
    outside = annotated - set(ids) - already - reserved  # ce qui reste à l'entraînement
    shared = recordings.loc[sorted(outside & set(recordings.index)), "point"]
    shared = shared[shared.isin(points)]
    gone = set(ids) | already | reserved
    by_target = _targets_withdrawn(withdrawn, intervals, labels, every_interval, gone)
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
    est tracée qui restent à l'entraînement, hors de tous les gels, des points d'écoute de test
    du plan et des verdicts d'un autre détecteur). `withdrawn` et `intervals` : labels et
    intervalles valables des gelés ; `every` : tous les intervalles valables."""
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
