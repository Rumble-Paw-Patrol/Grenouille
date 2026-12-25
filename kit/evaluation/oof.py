"""Scores hors-fold enregistrés (DECISIONS n° 91) : le format commun de tous les benchmarks.

Chaque benchmark (encodeur × tête, baseline, fusion, ensemble, détecteur) écrit ses
scores hors-fold dans `paths.reports/oof/<source>.parquet`, une ligne par fenêtre évaluée :

    source, kind, window_id, recording_id, offset_s, dur_s, point, site, y, score, fold,
    fingerprint

- `fold` : fold où la fenêtre a été testée (folds communs à tous, `dataset.folds_for`) ;
- `fingerprint` : empreinte des labels, du jeu gelé et des réglages d'évaluation (folds,
  graine) au moment du calcul. Deux sources d'empreintes différentes n'ont pas
  vu les mêmes données : le benchmark complet le signale au lieu de les comparer en silence.

Le niveau enregistrement est commun à toutes les sources : une fenêtre de 3 s et une de 5 s ne
se comparent pas, deux scores maximaux par enregistrement si. Le stock sert aussi de matière
première aux ensembles et à la fusion à plusieurs entrées : des scores déjà hors-fold, sur les
mêmes folds.
"""

from __future__ import annotations

import hashlib
import json
import re
import sqlite3
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from kit.core.config import config_path

OOF_COLUMNS = [
    "source",
    "kind",
    "window_id",
    "recording_id",
    "offset_s",
    "dur_s",
    "point",
    "site",
    "y",
    "score",
    "fold",
    "fingerprint",
]
# Colonnes facultatives : part écoutée de l'enregistrement (`dataset.training_set`, S4) ; les
# sources rangées avant ne l'ont pas, leurs enregistrements restent tous jugés. Cible jugée
# (`target`, plusieurs cibles, S34 et S39 de l'audit de portabilité) : `y` est celui de cette
# cible ; une source rangée sans elle à plusieurs cibles jugeait la réunion des cibles.
OPTIONAL_COLUMNS = ["listened", "target"]
KINDS = ("encoder_head", "baseline", "fusion", "ensemble", "detector")


def labels_fingerprint(con: sqlite3.Connection, cfg: dict) -> str:
    """Empreinte courte de ce qui définit un benchmark : labels courants, jeux gelés, folds,
    graine. Change dès qu'un label est ajouté. « negatives » : depuis le n° 231, seulement des
    fenêtres écoutées ; les scores d'avant (avec négatifs présumés) ont une autre empreinte."""
    from kit.inputs.dataset import current_labels
    from kit.inputs.frozen import frozen_versions, guard_tag

    labels = current_labels(con)[["window_id", "label"]].sort_values("window_id")
    payload = {
        "labels": labels.to_numpy().tolist(),
        "frozen": sorted(frozen_versions(cfg)),
        "negatives": "annotated",
        "n_splits": cfg["head"]["n_splits"],
        "seed": cfg["head"]["seed"],
    }
    if tag := guard_tag(cfg):  # garde du jeu de test : sans elle, le test est appris
        payload["test_points"] = tag
    text = json.dumps(payload, sort_keys=True, default=str)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:12]


def source_path(cfg: dict, source: str) -> Path:
    """Fichier d'une source : caractères interdits dans un nom de fichier remplacés, et une
    empreinte courte du nom exact pour que deux sources ne tombent jamais sur le même fichier."""
    safe = re.sub(r"[^A-Za-z0-9_.@+=-]", "_", source)
    tag = hashlib.sha256(source.encode("utf-8")).hexdigest()[:6]
    return config_path(cfg, "reports") / "oof" / f"{safe}-{tag}.parquet"


def oof_frame(
    source: str,
    kind: str,
    data: pd.DataFrame,
    scores: np.ndarray,
    assignment: dict[str, int] | None,
    fingerprint: str,
    dur_s: float | None = None,
    target: str | None = None,
) -> pd.DataFrame:
    """Lignes d'une source à partir d'un jeu évalué (`embedded_training_set`, fenêtres des
    baselines…) : window_id, recording_id, offset_s, y, point, site[, dur_s], et
    `listened` si le jeu l'a (part écoutée de l'enregistrement, S4). `target` : la cible dont
    `y` est la vérité (colonne `target`, rangée à plusieurs cibles seulement)."""
    if kind not in KINDS:
        raise ValueError(f"sorte de source inconnue : {kind!r} (attendues : {KINDS})")
    scores = np.asarray(scores, dtype=float)
    if len(scores) != len(data):
        raise ValueError("autant de scores que de fenêtres évaluées")
    points = data["point"].astype(str)
    out = pd.DataFrame(
        {
            "source": source,
            "kind": kind,
            "window_id": data["window_id"].to_numpy(),
            "recording_id": data["recording_id"].to_numpy(),
            "offset_s": data["offset_s"].to_numpy(dtype=float),
            "dur_s": data["dur_s"].to_numpy(dtype=float) if "dur_s" in data else dur_s,
            "point": points.to_numpy(),
            "site": data["site"].to_numpy() if "site" in data else None,
            "y": data["y"].to_numpy(dtype=int),
            "score": scores,
            "fold": points.map(assignment).fillna(-1).astype(int).to_numpy() if assignment else -1,
            "fingerprint": fingerprint,
        }
    )
    if "listened" in data:
        out["listened"] = data["listened"].to_numpy(dtype=float)
    if target is not None and _several_targets():
        out["target"] = str(target)
    return out[_columns(out)]


def _several_targets() -> bool:
    from kit.inputs.labels import TARGET_CODES

    return len(TARGET_CODES) > 1


def source_targets(table: pd.DataFrame) -> pd.Series:
    """{source : cible jugée} d'un extrait du stock hors-fold : la colonne `target`, sinon le
    suffixe `:<code>` du nom (sources rangées avant la colonne : baselines, détecteurs) ; None
    pour une source sans cible connue (à plusieurs cibles : jugée sur la réunion des cibles,
    à relancer). Une seule cible : None partout (rien à séparer)."""
    from kit.inputs.labels import TARGET_CODES

    names = list(dict.fromkeys(table["source"]))
    if len(TARGET_CODES) == 1:
        return pd.Series(dict.fromkeys(names), dtype=object)
    given = (
        table.dropna(subset=["target"]).groupby("source")["target"].first()
        if "target" in table
        else pd.Series(dtype=object)
    )
    out = {}
    for name in names:
        code = given.get(name)
        if code is None:
            suffix = str(name).rsplit(":", 1)[-1] if ":" in str(name) else None
            code = suffix if suffix in TARGET_CODES else None
        out[name] = code
    return pd.Series(out, dtype=object)


def same_target(table: pd.DataFrame) -> str | None:
    """La cible commune des sources de `table` (None à une seule cible). ValueError à plusieurs
    cibles si une source n'en a pas (rangée avant le jugement par cible) ou si elles en ont
    plusieurs : leurs `y` ne sont pas la même vérité (S34 de l'audit de portabilité)."""
    targets = source_targets(table)
    if not _several_targets():
        return None
    unknown = sorted(targets[targets.isna()].index)
    if unknown:
        raise ValueError(
            f"sources sans cible connue (jugées sur la réunion des cibles) : {unknown} ; les "
            "relancer pour une cible (--cible)"
        )
    found = sorted(set(targets))
    if len(found) > 1:
        raise ValueError(
            "sources de cibles différentes ("
            + ", ".join(f"{s} : {t}" for s, t in targets.items())
            + ") : leurs vérités ne se comparent pas ; une seule cible à la fois"
        )
    return found[0]


def _columns(frame: pd.DataFrame) -> list[str]:
    return OOF_COLUMNS + [c for c in OPTIONAL_COLUMNS if c in frame]


def save_oof(cfg: dict, frame: pd.DataFrame) -> Path:
    """Écrit (remplace) une source. Une seule source par appel."""
    sources = frame["source"].unique()
    if len(sources) != 1:
        raise ValueError(f"une source par fichier, reçu {list(sources)}")
    path = source_path(cfg, str(sources[0]))
    path.parent.mkdir(parents=True, exist_ok=True)
    frame[_columns(frame)].to_parquet(path, index=False)
    return path


_IGNORED: set[str] = set()  # sources d'un ancien type déjà signalées (une seule fois)


def load_oof(cfg: dict, sources: list[str] | None = None) -> pd.DataFrame:
    """Toutes les sources enregistrées (ou celles demandées). Sans `sources`, les fichiers
    d'un type qui n'est plus dans `KINDS` (anciennes sources `external/…`) sont ignorés, avec
    un message une seule fois : aucune commande ne sait les relancer."""
    directory = config_path(cfg, "reports") / "oof"
    if sources is not None:
        paths = [source_path(cfg, s) for s in sources]
        missing = [s for s, p in zip(sources, paths, strict=True) if not p.exists()]
        if missing:
            raise ValueError(f"sources sans scores hors-fold : {missing}")
    else:
        paths = sorted(directory.glob("*.parquet")) if directory.exists() else []
    if not paths:
        return pd.DataFrame(columns=OOF_COLUMNS)
    table = pd.concat([pd.read_parquet(p) for p in paths], ignore_index=True)
    if sources is None:
        old = ~table["kind"].isin(KINDS)
        new = sorted(set(table.loc[old, "source"]) - _IGNORED)
        if new:
            _IGNORED.update(new)
            print(f"sources d'un ancien type ignorées (hors {KINDS}) : {new}", file=sys.stderr)
        table = table[~old].reset_index(drop=True)
    return table


def list_sources(cfg: dict) -> pd.DataFrame:
    """Une ligne par source : sorte, fenêtres, enregistrements, positifs, empreinte."""
    table = load_oof(cfg)
    if table.empty:
        return pd.DataFrame(
            columns=["source", "kind", "n_windows", "n_recordings", "n_pos", "fingerprint"]
        )
    return (
        table.groupby("source")
        .agg(
            kind=("kind", "first"),
            n_windows=("window_id", "size"),
            n_recordings=("recording_id", "nunique"),
            n_pos=("y", "sum"),
            fingerprint=("fingerprint", "first"),
        )
        .reset_index()
    )


def recording_scores(table: pd.DataFrame, drop_partial: bool = True) -> pd.DataFrame:
    """Score par (source, enregistrement) = maximum de ses fenêtres ; label = maximum ; point
    (micro), fold de l'enregistrement (-1 si la source n'en a pas) et part écoutée
    (`listened`, NaN si la source ne l'a pas rangée). `drop_partial` : les négatifs écoutés à
    moins de `evaluate.MIN_LISTENED` sont retirés, comme dans `evaluate.to_recordings` (S4)."""
    from kit.evaluation.evaluate import MIN_LISTENED

    table = table.assign(fold=table["fold"].fillna(-1).astype(int))
    if "listened" not in table:
        table = table.assign(listened=np.nan)
    out = (
        table.groupby(["source", "recording_id"])
        .agg(
            score=("score", "max"),
            y=("y", "max"),
            point=("point", "first"),
            fold=("fold", "first"),
            listened=("listened", "min"),
        )
        .reset_index()
    )
    if drop_partial:
        out = out[~((out["y"] == 0) & (out["listened"] < MIN_LISTENED))]
    return out.reset_index(drop=True)
