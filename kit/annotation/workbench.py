"""Poste d'annotation (§5, M2) : candidats à écouter, extraits, écoute, labels.

Logique pure, sans interface : l'application Streamlit (`kit/annotation/app.py`) n'en est qu'un
affichage, et la future GUI du livrable appellera les mêmes fonctions (§4).

Candidats = une file CSV (recording_id, offset_s, dur_s, reason, source, score…) :
- `random_candidates` : fenêtres tirées au hasard (site, micro, heure), qui mesurent ce
  qu'aucun détecteur n'a remonté ;
- les files de l'outil de sélection (`selection.py`, `kit … select`) et du tirage par plan
  (`plan.py`, `kit … candidates --plan`).

Chaque réponse est un extrait écouté et les fenêtres qu'on y a tracées, bornées en temps et
au besoin en fréquence (`save_span` → `service.append_span`), en ajout seul. L'audio n'est que
lu.
"""

from __future__ import annotations

import functools
import io
import json
import math
import sqlite3
import unicodedata
from collections import Counter
from collections.abc import Collection, Mapping
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import soundfile as sf

from kit.core import detecteurs
from kit.core.config import config_path
from kit.core.db import window_id_for
from kit.core.heures import dataset_offsets, row_offsets, utc_offsets
from kit.embedding.embed import select_recordings
from kit.embedding.grid import window_grid
from kit.inputs.dataset import local_minutes, recordings_table, version_rank
from kit.inputs.labels import (
    TARGET_CODES,
    TARGET_INTERVAL_LABELS,
    TARGETS,
    TARGETS_TEXT,
    comment_fields,
    signals_of,
    target_of,
)
from kit.service import CUSTOM_PREFIX, INTERVAL_LABELS, append_span

CANDIDATE_COLUMNS = [
    "recording_id",
    "path",
    "site",
    "mic_id",
    "start_utc",
    "offset_s",
    "dur_s",
    "score",
    "reason",
    "source",
]


def _uncertain_of(*labels) -> str:
    """Label douteux de la cible que disent ces labels (le premier qui en dit une) ; celui de
    la première cible du détecteur si aucun n'en dit."""
    code = next((t for t in map(target_of, labels) if t), TARGET_CODES[0])
    return f"{code}_uncertain"


# Classes hors cibles proposées à l'écoute (§5), après celles des cibles, dans l'ordre des boutons.
OTHER_ANSWERS = (
    ("false_friend", "faux ami"),
    ("amphibian", "autre amphibien"),
    ("amphibian_contact_call", "cri de contact"),
    ("bird", "oiseau"),
    ("orthoptera", "insecte"),
    ("rain", "pluie"),
    ("artefact_muffled", "son étouffé"),
    ("background", "rien"),
    ("other", "autre"),
)


def _plain(text: object) -> str:
    """Texte comparable : sans accents, en minuscules, « _ » et « - » lus comme des espaces."""
    flat = unicodedata.normalize("NFKD", str(text)).encode("ascii", "ignore").decode()
    return " ".join(flat.casefold().replace("_", " ").replace("-", " ").split())


def meaning_duplicates(
    targets: list[dict] | None = None, others: tuple = OTHER_ANSWERS
) -> dict[str, str]:
    """{code de la classe hors cibles : code de la cible} des classes hors cibles qui disent la
    même chose qu'une cible du détecteur : même code ou même nom (code, espèce ou nom court de
    la cible ; code ou nom affiché de la classe), aux accents, à la casse et aux « _ » près.
    Ex. la classe « rain » (« pluie ») et la cible `pluie` du détecteur Rain. Aucune pour
    A. blanci. Limite : un synonyme qui ne s'écrit pas pareil (« averse ») n'est pas vu."""
    targets = TARGETS if targets is None else targets
    found = {}
    for t in targets:
        names = {_plain(t.get(k)) for k in ("code", "espece", "nom_court") if t.get(k)}
        for code, name in others:
            if code not in found and ({_plain(code), _plain(name)} & names):
                found[code] = t["code"]
    return found


# Classes hors cibles en double de sens avec une cible (`meaning_duplicates`) : la cible passe
# en premier (ses boutons sont devant, et `ordered_classes` la retient d'abord) ; la classe reste
# connue (labels de la base, `LABELS` inchangé), sous un nom qui la distingue de la cible.
DUPLICATES = meaning_duplicates()

def duplicate_label_notes(con: sqlite3.Connection) -> list[str]:
    """Une ligne par étiquette hors cibles de la base qui dit la même chose qu'une cible (classe
    en double, `meaning_duplicates` : « rain » pour la cible `pluie` ; étiquette ajoutée du nom
    de la cible : `custom_pluie`), avec le nombre de fenêtres et d'intervalles courants qui la
    portent : ils comptent comme des négatifs de la cible, donc sans doute à tort (S100 de
    l'audit de portabilité ; rien n'est changé en base). Vide pour A. blanci."""
    from kit.inputs.dataset import current_intervals, current_labels, load_spans

    spans, intervals = load_spans(con)
    valid = current_intervals(spans, intervals[intervals["span_id"].isin(spans["span_id"])])
    counts = pd.concat([current_labels(con)["label"], valid["label"]]).value_counts()
    names = {
        _plain(t[key]): t["code"]
        for t in TARGETS
        for key in ("code", "espece", "nom_court")
        if t.get(key)
    }
    twins = meaning_duplicates(TARGETS)
    out = []
    for label, n in sorted(counts.items()):
        code = twins.get(label)
        if code is None and str(label).startswith(CUSTOM_PREFIX):
            code = names.get(_plain(str(label).removeprefix(CUSTOM_PREFIX)))
        if code is not None:
            out.append(
                f"{n} annotations « {label} », comptées comme négatifs de la cible {code}, dont "
                f"elles ont le nom : si c'est elle, les réétiqueter « {code} » au poste"
            )
    return out


# Réponses proposées à l'écoute : labels du schéma (§5), dans l'ordre des boutons.
ANSWERS = (
    # Chaque cible du détecteur : son chant, plusieurs individus, douteux (son `cibles.yaml`).
    *(
        answer
        for code, name in ((t["code"], t["nom_court"]) for t in TARGETS)
        for answer in (
            (code, name),
            (f"{code}_chorus", f"{name}, plusieurs"),
            (f"{code}_uncertain", f"{name} ?"),
        )
    ),
    *(
        (code, f"{name} (classe {code}, hors cibles : voir {DUPLICATES[code]})")
        if code in DUPLICATES
        else (code, name)
        for code, name in OTHER_ANSWERS
    ),
)


# --- Constitution des files ---------------------------------------------------------------------


def _round_robin(
    frame: pd.DataFrame,
    by: str,
    n: int,
    rng: np.random.Generator,
    used: Counter | None = None,
) -> pd.DataFrame:
    """Jusqu'à `n` lignes, à parts égales entre les valeurs de `by`, au hasard dans chacune.

    `used` compte les tirages déjà faits par valeur (d'une tranche de score à l'autre) : les
    valeurs les moins servies passent d'abord. Il est mis à jour.
    """
    used = used if used is not None else Counter()
    if n <= 0 or frame.empty:
        return frame.iloc[:0]
    groups = {
        key: list(g.sample(frac=1.0, random_state=int(rng.integers(1 << 31))).index)
        for key, g in frame.groupby(by)
    }
    picked = []
    while len(picked) < n and any(groups.values()):
        keys = [k for k, rows in groups.items() if rows]
        rng.shuffle(keys)
        key = min(keys, key=lambda k: used[k])  # à égalité, l'ordre mélangé départage
        picked.append(groups[key].pop(0))
        used[key] += 1
    return frame.loc[picked]


def random_candidates(
    con: sqlite3.Connection,
    cfg: dict,
    n: int = 20,
    sites: list[str] | None = None,
    peak_hours: bool = True,
    seed: int = 0,
    exclude: Collection[str] = (),
) -> pd.DataFrame:
    """`n` fenêtres au hasard, à parts égales entre sites puis micros, aux heures de pic.

    La strate aléatoire mesure les faux négatifs : ce qu'aucun modèle n'a proposé (§5).
    `exclude` : enregistrements retirés avant le tirage (points d'écoute de test du plan,
    `selection.select_candidates`).
    """
    from kit.inputs.qc import excluding_flags

    rng = np.random.default_rng(seed)
    recordings = select_recordings(
        con,
        peak_hours=cfg["peak_hours_local"] if peak_hours else None,
        utc_offset_h=cfg["recorder"]["filename_utc_offset_h"],
        dataset_offsets=dataset_offsets(cfg),
        exclude_flags=excluding_flags(cfg),
    )
    recordings = recordings[~recordings["recording_id"].isin(exclude)]
    if sites:
        wanted = {s.lower() for s in sites}
        recordings = recordings[recordings["site"].str.lower().isin(wanted)]
    if recordings.empty:
        return pd.DataFrame(columns=CANDIDATE_COLUMNS)
    w3 = cfg["grids"]["w3"]
    # Fenêtres déjà écoutées retirées AVANT les quotas (F52 de l'audit de portabilité) : tirer
    # puis retirer rendait « Aucun extrait » sur un corpus écouté en partie (table de partenaire
    # importée) et biaisait la strate. Un enregistrement tout écouté sort du tirage.
    unheard = _unheard_offsets(con, recordings, w3["window_s"], w3["hop_s"])
    skipped = int(sum(1 for v in unheard.values() if not v))
    recordings = recordings[recordings["recording_id"].map(lambda r: unheard.get(r) != [])]
    if recordings.empty:
        return _finish(pd.DataFrame(columns=CANDIDATE_COLUMNS), seed).pipe(
            _skipped, skipped
        )
    picked = []
    for quota, (_, part) in zip(
        _split_quota(n, recordings["site"].nunique()), recordings.groupby("site"), strict=True
    ):
        picked.append(_round_robin(part, "mic_id", quota, rng))
    chosen = pd.concat(picked)
    offsets = []
    for r in chosen.itertuples():
        grid = unheard.get(r.recording_id) or [
            a for a, _ in window_grid(r.duration_s or w3["window_s"], w3["window_s"], w3["hop_s"])
        ]
        offsets.append(grid[int(rng.integers(len(grid)))])
    out = chosen.assign(
        offset_s=offsets, dur_s=w3["window_s"], score=np.nan, reason="random", source="random"
    )
    return _finish(_drop_labelled(con, out), seed).pipe(_skipped, skipped)


def _skipped(queue: pd.DataFrame, n: int) -> pd.DataFrame:
    """`attrs["heard_skipped"]` : enregistrements tout écoutés écartés du tirage (F52)."""
    queue.attrs["heard_skipped"] = n
    return queue


def _unheard_offsets(
    con: sqlite3.Connection, recordings: pd.DataFrame, window_s: float, hop_s: float
) -> dict[str, list[float]]:
    """{enregistrement déjà écouté en partie ou en entier : débuts des fenêtres de sa grille
    jamais écoutées (`annotation_status`)} ; liste vide : tout écouté. Les enregistrements
    jamais écoutés n'y sont pas (toute leur grille est libre) : seuls ceux qui ont un label
    ou un extrait sont relus, le tirage reste rapide sur un grand corpus."""
    heard = {r for (r,) in con.execute("SELECT DISTINCT recording_id FROM spans")}
    # Partir des labels (quelques centaines) et chercher leurs fenêtres par clé : la jointure
    # `labels JOIN windows` parcourait toute la table windows (13 M de lignes pour Blanci, 6 s
    # par tirage ; relecture du lot 6).
    heard |= {
        r
        for (r,) in con.execute(
            "SELECT DISTINCT recording_id FROM windows"
            " WHERE window_id IN (SELECT window_id FROM labels)"
        )
    }
    rows = recordings[recordings["recording_id"].isin(heard)]
    if rows.empty:
        return {}
    grid = pd.DataFrame(
        [
            (r.recording_id, a, window_s)
            for r in rows.itertuples()
            for a, _ in window_grid(r.duration_s or window_s, window_s, hop_s)
        ],
        columns=["recording_id", "offset_s", "dur_s"],
    )
    free = grid[~annotation_status(con, grid)["heard"].to_numpy()]
    out: dict[str, list[float]] = {r: [] for r in rows["recording_id"]}
    for rid, offset in zip(free["recording_id"], free["offset_s"], strict=True):
        out[rid].append(float(offset))
    return out


def undated_note(con: sqlite3.Connection, cfg: dict, sites: list[str] | None = None) -> str:
    """Ce que les vraies heures de pic écartent du tirage aléatoire : les enregistrements sans
    heure (`start_utc` vide) de la base, ou de ces `sites`, quand `peak_hours_local` ne couvre
    pas toute la journée ; vide sinon. Dit par `candidates --random` et par le poste."""
    from kit.embedding.embed import undated_count, whole_day

    peak = cfg["peak_hours_local"]
    undated = 0 if whole_day(peak) else undated_count(con, sites)
    if not undated:
        return ""
    return (
        f"{undated} enregistrements sans heure écartés du tirage aléatoire : peak_hours_local "
        f"{peak} ne couvre pas toute la journée (avec [[0, 24]], ils sont gardés)"
    )


def recording_candidates(
    con: sqlite3.Connection,
    cfg: dict,
    n: int,
    sites: list[str] | None = None,
    peak_hours: bool = False,
    reason: str = "audit",
    seed: int = 0,
    exclude: Collection[str] = (),
) -> pd.DataFrame:
    """`n` enregistrements à écouter en entier, à parts égales entre micros puis heures locales.

    Sert à l'audit aléatoire (§6 : 300 enregistrements de Mataroni, seule mesure du rappel qui
    ne dépend d'aucun détecteur) et au jeu gelé (§6 : 60 enregistrements stratifiés
    par micro et heure). La fenêtre couvre tout l'enregistrement : son label vaut pour toutes
    les fenêtres de la grille (annotation par enregistrement, §5). Source « audit ».
    Les enregistrements qui portent déjà un label d'enregistrement entier sont écartés, comme
    ceux d'`exclude` (points d'écoute de test du plan, `selection.select_candidates`).
    """
    from kit.inputs.qc import excluding_flags

    rng = np.random.default_rng(seed)
    recordings = select_recordings(
        con,
        peak_hours=cfg["peak_hours_local"] if peak_hours else None,
        utc_offset_h=cfg["recorder"]["filename_utc_offset_h"],
        dataset_offsets=dataset_offsets(cfg),
        exclude_flags=excluding_flags(cfg),
    )
    recordings = recordings[~recordings["recording_id"].isin(exclude)]
    if sites:
        wanted = {s.lower() for s in sites}
        recordings = recordings[recordings["site"].str.lower().isin(wanted)]
    recordings = recordings.assign(
        offset_s=0.0, dur_s=recordings["duration_s"].astype(float).round(2)
    )
    recordings = _drop_labelled(con, recordings)
    if recordings.empty:
        return pd.DataFrame(columns=CANDIDATE_COLUMNS)
    hours = local_minutes(recordings["start_utc"], utc_offsets(cfg, recordings["dataset"])) // 60
    recordings = recordings.assign(
        stratum=recordings["mic_id"].astype(str) + "@" + hours.astype(str)
    )
    # Parts égales entre micros ; dans chaque micro, les heures les moins servies d'abord.
    picked = []
    mics = sorted(recordings["mic_id"].dropna().unique())
    for mic, quota in zip(mics, _split_quota(n, len(mics)), strict=True):
        part = recordings[recordings["mic_id"] == mic]
        picked.append(_round_robin(part, "stratum", quota, rng))
    out = pd.concat(picked).assign(score=np.nan, reason=reason, source="audit")
    return _finish(out, seed)


def _split_quota(n: int, parts: int) -> list[int]:
    """n réparti en `parts` entiers qui diffèrent d'au plus 1."""
    if parts <= 0:
        return []
    return [n // parts + (1 if i < n % parts else 0) for i in range(parts)]


def flagged_candidates(
    con: sqlite3.Connection,
    flag: str,
    sites: list[str] | None = None,
    seed: int = 0,
    cfg: dict | None = None,
) -> pd.DataFrame:
    """Enregistrements écartés par le drapeau `flag` (ex. `clock_off`), à écouter en entier
    pour juger ce qu'ils valent (DECISIONS n° 154). Écartés, ils ne sont jamais encodés : seule
    l'écoute les rend utiles. Source « flag », motif = le drapeau. Sautés : ceux qu'un autre
    drapeau écarte aussi (un test de quelques secondes resterait écarté quoi qu'on entende), et
    ceux qui portent déjà un label d'enregistrement entier. Les drapeaux qui écartent sont ceux
    du détecteur (`qc.excluding_flags(cfg)` : `qc.exclude` ; sans `cfg`, ceux par défaut)."""
    from kit.inputs.qc import excluding_flags, flag_raised, is_excluded, parse_flags

    recordings = recordings_table(con)
    others = tuple(k for k in excluding_flags(cfg) if k != flag)
    raised = recordings["qc_flags"].map(
        lambda q: flag_raised(parse_flags(q), flag) and not is_excluded(q, others)
    )
    recordings = recordings[raised]
    if sites:
        wanted = {s.lower() for s in sites}
        recordings = recordings[recordings["site"].str.lower().isin(wanted)]
    recordings = recordings.assign(
        offset_s=0.0, dur_s=recordings["duration_s"].astype(float).round(2)
    )
    recordings = _drop_labelled(con, recordings)
    out = recordings.assign(score=np.nan, reason=flag, source="flag")
    return _finish(out, seed)


def annotation_status(
    con: sqlite3.Connection, frame: pd.DataFrame, ignore_sources: tuple[str, ...] = ()
) -> pd.DataFrame:
    """État d'écoute des fenêtres de `frame` (recording_id, offset_s, dur_s), sur son index :
    window_id ; `label`, celui que lui donnent les intervalles (`interval_labels`), sinon son
    dernier label de fenêtre ; `heard`, l'un ou l'autre existe (fenêtre étiquetée, ou couverte
    par un extrait annoté par intervalles, n° 182) ; `positive`, dernier label positif ou
    intervalle positif courant. Comme `_merge_labelled`, un label de fenêtre et un intervalle
    en désaccord (positif / négatif) écartent la fenêtre : elle reste écoutée (jamais
    reproposée), de label `blanci_uncertain` et jamais positive ferme.
    `ignore_sources` : labels de fenêtre de ces sources non comptés
    (« bulk » : ce qui a été entendu, pas ce qui a été propagé).
    Plusieurs cibles : en plus, `targets_present` et `targets_excluded` des intervalles
    (`dataset.interval_labels`, vides en conflit ; fenêtre étiquetée seule : `targets_present`
    vide, `targets_excluded` de son label, `dataset.current_labels`)."""
    from kit.inputs.dataset import (
        EXCLUDED_LABELS,
        TARGETS_EXCLUDED,
        TARGETS_PRESENT,
        current_labels,
        interval_labels,
        load_spans,
        recording_durations,
    )
    from kit.inputs.labels import POSITIVE_LABELS

    ids = _window_ids(frame) if len(frame) else []
    labels = current_labels(con)
    labels = labels[~labels["source"].isin(ignore_sources)]
    own = dict(zip(labels["window_id"], labels["label"], strict=True))
    grid = pd.DataFrame(
        {
            "window_id": ids,
            "recording_id": frame["recording_id"].to_numpy(),
            "offset_s": frame["offset_s"].to_numpy(dtype=float),
            "dur_s": frame["dur_s"].to_numpy(dtype=float),
        }
    ).drop_duplicates("window_id")
    derived = interval_labels(*load_spans(con), grid, durations=recording_durations(con))
    spans = dict(zip(derived["window_id"], derived["label"], strict=True))
    y = dict(zip(derived["window_id"], derived["y"], strict=True))
    label = [spans.get(i, own.get(i)) for i in ids]

    def clash(i: str) -> bool:
        mine, theirs = own.get(i), spans.get(i)
        if mine is None or theirs is None:
            return False
        if mine in EXCLUDED_LABELS or theirs in EXCLUDED_LABELS:
            return False
        return (mine in POSITIVE_LABELS) != (y.get(i) == 1)

    conflict = [clash(i) for i in ids]
    label = [
        _uncertain_of(own.get(i), spans.get(i)) if c else lab
        for i, c, lab in zip(ids, conflict, label, strict=True)
    ]
    out = pd.DataFrame(
        {
            "window_id": ids,
            "label": pd.Series(label, dtype=object).to_numpy(),
            "heard": [lab is not None for lab in label],
            "positive": [
                not c and (own.get(i) in POSITIVE_LABELS or y.get(i) == 1)
                for c, i in zip(conflict, ids, strict=True)
            ],
        },
        index=frame.index,
    )
    if TARGETS_PRESENT in derived:  # plusieurs cibles (S40, S41)
        for column in (TARGETS_PRESENT, TARGETS_EXCLUDED):
            values = {}
            if column in labels:  # cible ajoutée depuis un label de fenêtre
                values = dict(zip(labels["window_id"], labels[column], strict=True))
            values |= dict(zip(derived["window_id"], derived[column], strict=True))
            out[column] = [
                None if c else values.get(i) for c, i in zip(conflict, ids, strict=True)
            ]
    return out


def annotated_recordings(con: sqlite3.Connection) -> tuple[set[str], set[str]]:
    """(enregistrements écoutés, enregistrements où A. blanci a été entendu), mêmes règles que
    `annotation_status` à l'échelle de l'enregistrement : un label de fenêtre ou un extrait ;
    un dernier label positif ou un intervalle positif courant."""
    from kit.inputs.dataset import current_intervals, current_labels, load_spans
    from kit.inputs.labels import POSITIVE_LABELS

    labels = current_labels(con)
    spans, intervals = load_spans(con)
    valid = current_intervals(spans, intervals)
    heard = set(labels["recording_id"]) | set(spans["recording_id"])
    positive = set(labels.loc[labels["label"].isin(POSITIVE_LABELS), "recording_id"]) | set(
        valid.loc[valid["label"].isin(POSITIVE_LABELS), "recording_id"]
    )
    return heard, positive


def _drop_labelled(con: sqlite3.Connection, candidates: pd.DataFrame) -> pd.DataFrame:
    """Candidats jamais écoutés (`annotation_status`)."""
    if candidates.empty:
        return candidates
    return candidates[~annotation_status(con, candidates)["heard"].to_numpy()]


def _window_ids(frame: pd.DataFrame) -> list[str]:
    return [
        window_id_for(r, o, d)
        for r, o, d in zip(frame["recording_id"], frame["offset_s"], frame["dur_s"], strict=True)
    ]


def _finish(candidates: pd.DataFrame, seed: int) -> pd.DataFrame:
    """Colonnes de la file, ordre mélangé : l'annotateur ne doit pas deviner la strate."""
    out = candidates.reindex(columns=CANDIDATE_COLUMNS)
    return out.sample(frac=1.0, random_state=seed).reset_index(drop=True)


def _queue_recordings(con: sqlite3.Connection, ids: pd.Series, chunk: int = 500) -> pd.DataFrame:
    """Chemin, site, micro et heure des seuls enregistrements de la file : relire toute la table
    `recordings` à chaque clic du poste coûtait une seconde (inventaire complet)."""
    ids = [str(i) for i in pd.unique(ids)]
    parts = [
        pd.read_sql_query(
            "SELECT recording_id, path, site, mic_id, start_utc FROM recordings "
            f"WHERE recording_id IN ({','.join('?' * len(batch))})",
            con,
            params=batch,
        )
        for batch in (ids[i : i + chunk] for i in range(0, len(ids), chunk))
    ]
    columns = ["recording_id", "path", "site", "mic_id", "start_utc"]
    return pd.concat(parts, ignore_index=True) if parts else pd.DataFrame(columns=columns)


def load_candidates(path: Path, con: sqlite3.Connection) -> pd.DataFrame:
    """Relit une file CSV (celles-ci, ou `kit … select`) et la complète depuis la
    base : chemin, site, micro. Une file sans `offset_s` (unité : l'enregistrement) démarre
    à 0 s ; sans `dur_s`, le candidat fait 3 s."""
    queue = pd.read_csv(path)
    if "recording_id" not in queue.columns:
        raise ValueError(f"{Path(path).name} : colonne recording_id absente")
    queue = queue.drop(columns=[c for c in ("path", "site", "mic_id", "start_utc") if c in queue])
    recordings = _queue_recordings(con, queue["recording_id"])
    missing = ~queue["recording_id"].isin(recordings["recording_id"])
    if missing.any():
        total = con.execute("SELECT COUNT(*) FROM recordings").fetchone()[0]
        raise ValueError(
            f"{Path(path).name} : {int(missing.sum())} enregistrement(s) sur {len(queue)} absents "
            f"de la base ({total} enregistrements) — mauvaise base, ou `kit <détecteur> ingest` "
            "pas encore lancé ?"
        )
    queue = queue.merge(recordings, on="recording_id", how="left")
    for column, default in (("offset_s", 0.0), ("dur_s", 3.0), ("score", np.nan)):
        if column not in queue:
            queue[column] = default
    if "reason" not in queue:
        queue["reason"] = ""
    if "source" not in queue:
        queue["source"] = DEFAULT_SOURCE
    return queue


def queue_track(candidate: Any) -> int | None:
    """Piste sur laquelle la file fait écouter ce candidat (colonne facultative `channel` : 0,
    1, 2…, ex. extraits écoutés sur une piste cassée, à réécouter sur l'autre ; B28 : toute
    piste, le poste écarte celle que le fichier n'a pas) ; None : celle que l'annotateur a
    choisie d'habitude."""
    try:
        value = candidate.get("channel")
        track = None if value is None or pd.isna(value) else float(value)
    except (TypeError, ValueError):
        return None
    return int(track) if track is not None and track >= 0 and track.is_integer() else None


def default_track(channel: Any) -> int:
    """Piste sur laquelle le poste et le paquet d'écoute ouvrent un extrait : `audio.channel`
    s'il désigne une piste (0, 1, 2… : B28, S61), la première pour « mean »."""
    return int(channel) if isinstance(channel, int) and not isinstance(channel, bool) else 0


# --- Annotateurs ---------------------------------------------------------------------------------

# Liste des annotateurs du détecteur, une personne par ligne, versionnée avec ses annotations
# (`detecteurs/<Nom>/annotations/`) : le poste la propose dans son menu et y ajoute les nouveaux
# venus.
ANNOTATORS_FILE = detecteurs.annotations_dir() / "annotateurs.txt"


def require_database(cfg: dict) -> Path:
    """Base du détecteur (`paths.db`), ou FileNotFoundError avec la marche à suivre si elle
    n'existe pas : le poste ne doit pas en ouvrir une vide (`connect` la créerait). Base hors du
    dossier du détecteur (déclarée dans son `local.yaml`) : disque à brancher ; dans son
    dossier : l'inventaire la crée. Même règle pour tous les détecteurs."""
    path = config_path(cfg, "db")
    owner = (cfg.get("detecteur") or {}).get("dossier")
    if path.is_file() or not owner:
        return path
    name = detecteurs.detector_name(owner)
    if not detecteurs.inside(path, owner):
        raise FileNotFoundError(
            f"base du détecteur {name} introuvable : {path} (paths.db de son local.yaml) ; "
            "disque de données branché ?"
        )
    raise FileNotFoundError(
        f"le détecteur {name} n'a pas encore de base ({path}) : lancer d'abord l'inventaire et "
        f"le contrôle qualité (lanceur 1_inventaire_qc de son dossier, ou `kit "
        f"{name} pipeline`), puis relancer."
    )


def read_annotators(path: Path | None = None) -> list[str]:
    """Annotateurs de la liste (`ANNOTATORS_FILE` par défaut), dans l'ordre du fichier
    (lignes vides et « # » ignorées)."""
    path = path or ANNOTATORS_FILE
    if not path.is_file():
        return []
    names = (line.strip() for line in path.read_text(encoding="utf-8").splitlines())
    return list(dict.fromkeys(n for n in names if n and not n.startswith("#")))


def add_annotator(name: str, path: Path | None = None) -> str:
    """Ajoute `name` à la liste (sauf s'il y est déjà, à la casse près) ; renvoie le nom tel
    qu'il est dans la liste."""
    path = path or ANNOTATORS_FILE
    name = " ".join(name.split())
    if not name or name.startswith("#"):
        raise ValueError("nom d'annotateur vide")
    known = {n.casefold(): n for n in read_annotators(path)}
    if name.casefold() in known:
        return known[name.casefold()]
    text = path.read_text(encoding="utf-8") if path.is_file() else ""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text + ("" if not text or text.endswith("\n") else "\n") + name + "\n", "utf-8")
    return name


# Noms sous lesquels Léonard a annoté ; « L » : faute de frappe du 08/10/2026 (un extrait).
# Jamais ajoutés à la liste des annotateurs par un import.
MY_NAMES = ("Léonard", "L")


def base_annotators(con: sqlite3.Connection) -> list[str]:
    """Annotateurs des extraits de la base, par ordre d'arrivée, casse ignorée, sans les
    réponses d'outils externes (`externes.SOURCE`, Raven…) ni les extraits sans nom."""
    from kit.inputs.externes import SOURCE as EXTERNAL

    rows = con.execute(
        "SELECT annotator FROM spans WHERE source != ? AND COALESCE(annotator, '') != '' "
        "ORDER BY span_id",
        (EXTERNAL,),
    ).fetchall()
    seen: dict[str, str] = {}
    for (name,) in rows:
        seen.setdefault(name.casefold(), name)
    return list(seen.values())


def default_annotators(path: Path | None = None, present: list[str] | None = None) -> list[str]:
    """Annotateur par défaut d'`export-labels` et de `paquet --de` : le premier de la liste du
    détecteur (`annotateurs.txt`, `ANNOTATORS_FILE` par défaut ; celui qui l'a commencée, le
    poste ajoute les nouveaux venus à la fin) ; sans liste, le seul annotateur de la base
    (`present`, `base_annotators`). Avec ses autres noms s'il en a (`MY_NAMES` pour Léonard,
    premier de la liste de Blanci : comme avant). ValueError sans liste et sans annotateur
    unique dans la base : le nom est alors à donner (`--annotateur`, `--de`), jamais pris d'un
    autre détecteur."""
    names = read_annotators(path) or (present if present and len(present) == 1 else [])
    if not names:
        found = f"{len(present)} ({', '.join(present)})" if present else "aucun"
        raise ValueError(
            f"aucun annotateur dans {path or ANNOTATORS_FILE}, {found} dans la base : donner "
            "le nom (--annotateur pour export-labels, --de pour paquet)"
        )
    return list(MY_NAMES) if names[0] in MY_NAMES else [names[0]]


def register_imported(
    annotators: list[str], codes: set[str], own: Path | None
) -> list[str]:
    """Après un import d'annotations (`kit … import-labels`, clic 1) : un annotateur inconnu
    rejoint la liste du détecteur, une étiquette ajoutée (`custom_…`) inconnue ses étiquettes.
    `own` : dossier d'annotations du détecteur (None : fichiers par défaut du poste, ceux du
    détecteur du processus). Seul le code d'une étiquette ajoutée voyage (custom_crapaud) : son
    nom s'en déduit, sa couleur est celle par défaut (à changer dans le poste). Renvoie les
    messages à afficher."""
    from kit.annotation.etiquettes import DEFAULT_COLOR, add_custom, is_custom, known_labels

    listing = own / "annotateurs.txt" if own else None
    labels_file = own / "etiquettes.json" if own else None
    known = {n.casefold() for n in read_annotators(listing)}
    lines = [
        f"Nouvel annotateur ajouté à la liste : {add_annotator(name, listing)}"
        for name in annotators
        if name.casefold() not in known and name not in MY_NAMES
    ]
    for code in sorted(c for c in codes if is_custom(c) and c not in known_labels(labels_file)):
        name = code.removeprefix("custom_").replace("_", " ").capitalize()
        code = add_custom(name, DEFAULT_COLOR, labels_file)
        lines.append(f"Nouvelle étiquette ajoutée à la liste : {name} ({code})")
    return lines


def register_base_labels(con: sqlite3.Connection, own: Path | None) -> list[str]:
    """Étiquettes ajoutées (`custom_…`) des fenêtres de la base qui manquent aux étiquettes du
    détecteur (`etiquettes.json` de `own`, comme `register_imported`) : inscrites sous le nom
    tiré du code (« custom_sosie » → « Sosie »). Après `externes.import_external` (F55 de
    l'audit de portabilité) : une étiquette ajoutée reçue (d'un autre poste ou d'une
    correspondance) n'était jamais inscrite, et le poste l'affichait sous son code. Une
    étiquette reçue inconnue (`inconnu_…`, lot 9) n'est pas inscrite : écartée, elle n'est pas
    proposée au poste. Une étiquette retirée du projet n'est pas remise. Renvoie les messages à
    afficher."""
    codes = {
        str(c)
        for (c,) in con.execute(
            "SELECT DISTINCT label FROM intervals WHERE label LIKE 'custom\\_%' ESCAPE '\\'"
        )
    }
    return register_imported([], codes, own)


def visible_annotators(
    con: sqlite3.Connection,
    hidden: list[str],
    everyone: bool = False,
    keep: tuple[str, ...] = (),
) -> list[str | None] | None:
    """Annotateurs dont le poste montre les réponses, tels qu'écrits dans la base : tous sauf
    `hidden` (sans tenir compte de la casse), aucun si `everyone`, et `keep` dans tous les cas.
    None : personne de masqué, tout compte, y compris les lignes sans annotateur (import).
    Pour `annotator_filter` (`progress`, `extract_intervals`)."""
    if not everyone and not hidden:
        return None
    masked = {h.casefold() for h in hidden}
    kept = {k.casefold() for k in keep}

    def shown(name: str | None) -> bool:
        if name is not None and name.casefold() in kept:
            return True
        return not everyone and (name is None or name.casefold() not in masked)

    stored = con.execute("SELECT DISTINCT annotator FROM spans")
    return [a for (a,) in stored if shown(a)] + list(keep)  # `keep` : même s'il n'a rien écrit


def progress(
    con: sqlite3.Connection,
    queue: pd.DataFrame,
    annotator: str | list[str | None] | None = None,
    only: Collection[str] | None = None,
) -> pd.Series:
    """Pour chaque candidat : le label qui se déduit des extraits écoutés qui le couvrent
    (A. blanci s'il touche une fenêtre tracée, `interval_labels`), sinon None. Avec `annotator`
    (un nom ou une liste, `visible_annotators`), seuls leurs envois comptent : on écoute la même
    file sans voir ce que les annotateurs masqués ont répondu (§5). `only` : seules ces
    étiquettes de fenêtre sont lues, aux mêmes règles de recouvrement (`queue_mask` : un taxon
    qu'une cible du même extrait cacherait)."""
    from kit.inputs.dataset import interval_labels, load_spans, recording_durations

    ids = _window_ids(queue)
    grid = pd.DataFrame(
        {
            "window_id": ids,
            "recording_id": queue["recording_id"].to_numpy(),
            "offset_s": queue["offset_s"].to_numpy(dtype=float),
            "dur_s": queue["dur_s"].to_numpy(dtype=float),
        }
    ).drop_duplicates("window_id")
    spans, intervals = load_spans(con, annotator)
    if only is not None:  # tous les extraits restent : une réécoute corrige toujours
        intervals = intervals[intervals["label"].isin(only)]
    derived = interval_labels(spans, intervals, grid, durations=recording_durations(con))
    latest = dict(zip(derived["window_id"], derived["label"], strict=True))
    return pd.Series([latest.get(i) for i in ids], index=queue.index, dtype=object)


# Filtre « Ce qui y a été entendu » de la navigation (`queue_mask`) : code → nom affiché.
# Libellés à trou : {taxons} = les taxons de l'en-tête du projet (espèces, genres…), en noms
# courts (« A. blanci, A. femoralis ») ; un libellé entier par choix, jamais assemblé en
# morceaux (traduction).
CONTENT_FILTERS = {
    "any": "Peu importe",
    "positive": "Un taxon du projet entendu ({taxons})",
    "negative": "Aucun taxon du projet entendu ({taxons})",
    "commented": "Un commentaire (extrait ou fenêtre)",
    "disagree": "Des avis différents (un taxon du projet contre rien)",
}


def content_filter_names(taxa: list[str]) -> dict[str, str]:
    """`CONTENT_FILTERS` avec les taxons du projet (noms courts) à leur place : le nom court
    d'une cible du détecteur (`etiquettes.target_named` : « kwata » pour « Ateles paniscus »),
    sinon le nom au genre abrégé (`short_name`)."""
    from kit.annotation.etiquettes import short_name, target_named

    def short(name: str) -> str:
        target = target_named(name)
        return str(target["nom_court"]) if target else short_name(name)

    names = ", ".join(dict.fromkeys(short(s) for s in taxa if s.strip())) or "aucun"
    return {k: v.format(taxons=names) for k, v in CONTENT_FILTERS.items()}


def commented(
    con: sqlite3.Connection, queue: pd.DataFrame, annotator: list[str | None] | None = None
) -> pd.Series:
    """Pour chaque candidat : vrai si un envoi de ces annotateurs (`annotator_filter`) qui le
    recouvre porte un commentaire, sur l'extrait ou sur une fenêtre qui le touche."""
    from kit.inputs.dataset import load_spans

    spans, intervals = load_spans(con, annotator)
    marks: dict[str, list[tuple[float, float]]] = {}
    for rid, a, b in spans.loc[
        spans["comment"].notna(), ["recording_id", "start_s", "end_s"]
    ].itertuples(index=False):
        marks.setdefault(rid, []).append((float(a), float(b)))
    noted = intervals[intervals["comment"].notna() & (intervals["comment"].astype(str) != "")]
    for rid, a, b in noted[["recording_id", "start_s", "end_s"]].itertuples(index=False):
        marks.setdefault(rid, []).append((float(a), float(b)))
    out = []
    for rid, o, d in zip(queue["recording_id"], queue["offset_s"], queue["dur_s"], strict=True):
        o, e = float(o), float(o) + float(d)
        out.append(any(a < e and b > o for a, b in marks.get(rid, ())))
    return pd.Series(out, index=queue.index, dtype=bool)


def queue_mask(
    con: sqlite3.Connection,
    queue: pd.DataFrame,
    skip: list[str | None] | None | bool = False,
    keep: list[str | None] | None | bool = False,
    content: str = "any",
    content_who: list[str | None] | None = None,
    everyone: list[str] | None = None,
    keep_each: list[list[str | None] | None] | None = None,
    positives: tuple[str, ...] | None = None,
) -> pd.Series:
    """Extraits de la file à écouter (vrai) selon les filtres de la navigation, combinés :

    - `skip` : sauter ceux déjà écoutés par l'un de ces annotateurs (None : par n'importe qui ;
      False : pas de filtre) ;
    - `keep` : ne garder que ceux déjà écoutés par l'un d'eux (même codage), par exemple « ce
      que les autres ont écouté », pour le réécouter derrière eux ;
    - `keep_each` : ne garder que ceux que chaque groupe a écoutés (un groupe : des annotateurs
      dont l'un suffit, même codage ; « déjà écoutés par X et par Y » : [[X], [Y]]) ;
    - `content` (`CONTENT_FILTERS`) : ne garder que ceux où les réponses de `content_who`
      (None : tout le monde) disent un des taxons du projet (l'un au moins ; `positives` :
      leurs étiquettes, `etiquettes.species_positives`, défaut : celles des cibles du
      détecteur),
      aucune, un commentaire, ou des avis différents (l'un positif, un autre négatif).
      Chacun compte par sa dernière réponse ; `everyone` : les noms à comparer, ceux de la
      base par défaut.
    Un extrait jamais écouté n'a pas de contenu : tout filtre de contenu l'écarte.
    `progress` ne rend qu'une étiquette par extrait, celle d'une cible du détecteur dès qu'il y
    en a une : les autres taxons de `positives` et, à plusieurs cibles, chaque cible sont donc
    cherchés aussi à part, parmi les seules fenêtres qui les portent. Jamais ensemble : une cible
    à peine effleurée (`edge`) cacherait encore un autre taxon."""
    from kit.inputs.labels import POSITIVE_LABELS, TARGET_CODES, target_of

    keep_mask = pd.Series(True, index=queue.index)
    if skip is not False:
        keep_mask &= progress(con, queue, skip).isna()
    if keep is not False:
        keep_mask &= progress(con, queue, keep).notna()
    for group in keep_each or []:
        keep_mask &= progress(con, queue, group).notna()
    if content == "any":
        return keep_mask
    if content not in CONTENT_FILTERS:
        raise ValueError(f"filtre de contenu inconnu : {content!r}")
    if content == "commented":
        return keep_mask & commented(con, queue, content_who)
    # Réponses de chacun : un extrait est positif si l'un l'a dit, même si un autre l'a
    # réécouté depuis sans rien entendre (c'est alors aussi un avis différent).
    names = everyone
    if names is None:
        names = [a for (a,) in con.execute("SELECT DISTINCT annotator FROM spans")]
    if content_who is not None:
        allowed = {(n or "").casefold() for n in content_who}
        names = [n for n in names if (n or "").casefold() in allowed]
    pos = pd.Series(False, index=queue.index)
    neg = pd.Series(False, index=queue.index)
    apart: dict[str | None, list[str]] = {}  # cible → ses étiquettes ; None : hors cibles
    for label in positives or ():
        apart.setdefault(target_of(label), []).append(label)
    if len(TARGET_CODES) == 1:  # une seule cible : `progress` la rend déjà
        apart = {code: labels for code, labels in apart.items() if code is None}
    for name in dict.fromkeys(names):
        heard = progress(con, queue, [name])
        positive = heard.isin(POSITIVE_LABELS if positives is None else positives)
        for labels in apart.values():
            positive |= progress(con, queue, [name], only=labels).isin(labels)
        pos |= positive
        neg |= heard.notna() & ~positive
    if content == "positive":
        return keep_mask & pos
    if content == "negative":
        return keep_mask & neg & ~pos
    return keep_mask & pos & neg


def next_position(
    done: pd.Series, pos: int, unheard_only: bool, step: int = 1, wrap: bool = True
) -> int:
    """Candidat qui suit `pos` dans la file (`step` -1 : qui le précède), en position dans la
    file entière, jamais dans les seuls candidats restants : « 2 / 1521 » suit « 1 / 1521 ».
    `unheard_only` : le prochain jamais écouté, en faisant le tour de la file si `wrap`.
    Renvoie `pos` s'il n'y en a pas (bout de la file, ou tout est écouté)."""
    n = len(done)
    if not unheard_only:
        return min(max(pos + step, 0), n - 1)
    heard = done.notna().to_numpy()
    ahead = range(pos + 1, n) if step > 0 else range(pos - 1, -1, -1)
    behind = (range(pos + 1) if step > 0 else range(n - 1, pos - 1, -1)) if wrap else ()
    for i in [*ahead, *behind]:
        if not heard[i]:
            return i
    return pos


def ordered_classes(classes: list[str]) -> tuple[str, list[str]]:
    """(label, autres classes) d'une réponse à plusieurs classes : le label retenu (celui du
    reste de l'extrait, `spans.other_label`) est la première dans l'ordre de `ANSWERS`
    (A. blanci d'abord). Rien de coché : « rien » ; « rien » coché avec une autre classe est
    ignoré."""
    order = [label for label, _ in ANSWERS]
    chosen = sorted(dict.fromkeys(classes), key=lambda c: order.index(c) if c in order else 99)
    if len(chosen) > 1:
        chosen = [c for c in chosen if c != "background"]
    if not chosen:
        return "background", []
    return chosen[0], chosen[1:]


# --- Écoute ---------------------------------------------------------------------------------------


def read_clip(
    raw_root: Path,
    path: str,
    offset_s: float,
    dur_s: float,
    context_s: float = 2.0,
    channel: int = 0,
) -> tuple[np.ndarray, int, float]:
    """(forme d'onde, f_e, début de l'extrait en s) : la fenêtre avec `context_s` de chaque côté.

    Lecture partielle, jamais d'écriture. `channel` : 0 = micro 1, 1 = micro 2 (gains réglés
    sur chaque enregistreur, le plus souvent 6 et 18 dB, parfois l'inverse : `mic_names`).
    """
    from kit.core.audio import pick_channel

    wav, sr, start = read_channels(raw_root, path, offset_s, dur_s, context_s)
    track = channel if channel == "mean" else min(int(channel), wav.shape[1] - 1)
    return pick_channel(wav, track), sr, start


READ_FRAMES = 2**20  # échantillons lus d'un coup par `track_wavs`


def read_channels(
    raw_root: Path, path: str, offset_s: float, dur_s: float, context_s: float = 2.0
) -> tuple[np.ndarray, int, float]:
    """Comme `read_clip`, tous les canaux d'un coup (échantillons × canaux) : une lecture du
    fichier au lieu d'une par micro."""
    with sf.SoundFile(Path(raw_root) / path) as f:
        start = max(0.0, offset_s - context_s)
        stop = min(f.frames / f.samplerate, offset_s + dur_s + context_s)
        f.seek(round(start * f.samplerate))
        wav = f.read(round((stop - start) * f.samplerate), dtype="float32", always_2d=True)
        sr = f.samplerate
    return wav, sr, start


def track_wavs(
    raw_root: Path, path: str, offset_s: float, dur_s: float
) -> tuple[list[bytes], int, float, int]:
    """(un WAV 16 bits par piste, f_e, début en s, échantillons par piste) de l'extrait : les
    octets de `wav_bytes` sur chaque piste de `read_channels`, sans contexte, écrits par blocs
    de `READ_FRAMES`. Un long extrait à très haut taux (300 s de stéréo à 384 kHz : 0,9 Go en
    flottants) ne tient jamais en flottants en mémoire (B4 de l'audit de portabilité)."""
    with sf.SoundFile(Path(raw_root) / path) as f:
        sr = f.samplerate
        start = max(0.0, offset_s)
        stop = min(f.frames / sr, offset_s + dur_s)
        f.seek(round(start * sr))
        left, n = round((stop - start) * sr), 0
        buffers = [io.BytesIO() for _ in range(f.channels)]
        outs = [sf.SoundFile(b, "w", sr, 1, format="WAV", subtype="PCM_16") for b in buffers]
        while left > 0:
            wav = f.read(min(left, READ_FRAMES), dtype="float32", always_2d=True)
            if not len(wav):  # en-tête plus long que l'audio
                break
            for c, out in enumerate(outs):
                out.write(np.clip(wav[:, c], -1.0, 1.0))
            left, n = left - len(wav), n + len(wav)
        for out in outs:
            out.close()
    return [b.getvalue() for b in buffers], sr, start, n


def wav_bytes(
    wav: np.ndarray,
    sr: int,
    gain_db: float = 0.0,
    band_hz: tuple[float, float] | None = None,
) -> bytes:
    """WAV 16 bits en mémoire pour le lecteur ; `gain_db` et `band_hz` (passe-bande : on
    n'entend que cette bande) n'agissent que sur l'écoute."""
    if band_hz is not None:
        from kit.heads.signal_processing import bandpass

        wav = bandpass(wav, sr, band_hz)
    x = np.clip(wav * 10 ** (gain_db / 20), -1.0, 1.0)
    buffer = io.BytesIO()
    sf.write(buffer, x, sr, format="WAV", subtype="PCM_16")
    return buffer.getvalue()


def peak_frequency(
    wav: np.ndarray, sr: int, band_hz: tuple[float, float] | None = None, n_fft: int = 2048
) -> float | None:
    """Fréquence du maximum d'énergie (FME, Hz) d'un morceau de signal : sommet du spectre de
    puissance moyen (trames de Hann de `n_fft` points, recouvrement de moitié), cherché dans
    `band_hz` (bande de la fenêtre temps-fréquence ; None : de 0 à la moitié de f_e), affiné par
    une parabole sur les trois raies autour du sommet. None pour un morceau vide ou muet."""
    x = np.asarray(wav, dtype=np.float64).ravel()
    if x.size < 16 or not np.any(x):
        return None
    n = int(min(n_fft, 1 << int(np.floor(np.log2(x.size)))))
    hop = max(1, n // 2)
    frames = np.lib.stride_tricks.sliding_window_view(x, n)[::hop] * np.hanning(n)
    power = (np.abs(np.fft.rfft(frames, axis=1)) ** 2).mean(axis=0)
    freqs = np.fft.rfftfreq(n, 1 / sr)
    lo, hi = (0.0, sr / 2) if band_hz is None else sorted(float(f) for f in band_hz)
    keep = np.flatnonzero((freqs >= lo) & (freqs <= hi))
    if keep.size == 0 or not np.any(power[keep]):
        return None
    k = int(keep[np.argmax(power[keep])])
    f = float(freqs[k])
    if 0 < k < len(power) - 1:  # parabole sur les log-puissances voisines
        a, b, c = np.log(power[k - 1 : k + 2] + 1e-30)
        den = a - 2 * b + c
        if den < 0:
            f += 0.5 * (a - c) / den * (freqs[1] - freqs[0])
    return round(min(max(f, lo), hi), 1)


def with_peak_frequencies(
    intervals: list,
    path: str | Path,
    channel: int = 0,
    default_band: tuple[float, float] | None = None,
    n_fft: int = 2048,
    bands_by_label: dict[str, tuple[float, float]] | None = None,
) -> list[list]:
    """Fenêtres du poste ([début, fin, label, qualité, piste, f basse, f haute, FME,
    commentaire], les dernières facultatives) avec leur FME mesurée dans l'enregistrement
    `path` (`peak_frequency`), sur la piste de chaque fenêtre (sinon `channel`), dans sa bande ;
    une fenêtre en temps seulement est mesurée dans la bande de la cible que dit son label
    (`bands_by_label`, tiré de `label_bands(cfg)`), sinon dans `default_band` (la bande d'écoute
    du projet, `listening_band` : le bruit grave du vent ou de la pluie ne l'emporte pas), ou
    sur toute la hauteur sans elles. Une FME que la lecture n'a pas pu mesurer reste vide."""
    out = []
    path = Path(path)
    for iv in intervals:
        row = [*iv, *[None] * (9 - len(iv))][:9]
        t0, t1, ch, f0, f1 = float(row[0]), float(row[1]), row[4], row[5], row[6]
        own = (bands_by_label or {}).get(str(row[2]))
        band = (
            (float(f0), float(f1))
            if f0 is not None and f1 is not None
            else (own if own is not None else default_band)
        )
        try:
            wav, sr, _ = read_clip(
                path.parent, path.name, t0, t1 - t0, 0.0, int(channel if ch is None else ch)
            )
            row[7] = peak_frequency(wav, sr, band, n_fft)
        except (OSError, RuntimeError, ValueError):
            row[7] = None
        out.append(row)
    return out


# --- Bandes des cibles ----------------------------------------------------------------------------

# Haut de la vue du spectrogramme à l'ouverture d'un extrait (Hz) : 0–10 kHz, la vue d'A. blanci
# (note vers 5 kHz, oiseaux et insectes au-dessus), gardée comme plancher pour tout détecteur ;
# elle monte au-dessus d'une cible plus haute (`view_top_hz`).
VIEW_TOP_HZ = 10_000.0
# Bas de l'échelle des couleurs du visualiseur (Hz) : le centile 99,5 se prend au-dessus de
# 500 Hz (bruit grave du vent hors calcul), sauf pour une cible plus basse (`color_floor_hz`).
COLOR_FLOOR_HZ = 500.0


def target_bands(cfg: dict) -> dict[str, tuple[float, float]]:
    """{code : (f basse, f haute) en Hz} de chaque cible du détecteur : `band_hz` de son bloc
    `signal` (`labels.signals_of` : celui de `cibles.yaml`, sinon celui de la config)."""
    return {
        code: tuple(sorted(float(f) for f in signal["band_hz"]))
        for code, signal in signals_of(cfg).items()
    }


def project_targets(taxa: list[str], path: Path | None = None) -> tuple[str, ...]:
    """Cibles du détecteur que nomment les taxons d'un projet (`bandeau.header_taxa`), par leur
    étiquette (`etiquettes.species_code` dans le fichier d'étiquettes `path`) ; toutes les
    cibles si aucun taxon n'en est une (projet d'une autre espèce : la bande reste celle du
    détecteur, comme avant le template)."""
    from kit.annotation.etiquettes import species_code

    codes = (target_of(species_code(t, path)) for t in taxa)
    found = tuple(dict.fromkeys(c for c in codes if c))
    return found or TARGET_CODES


def default_label_of(
    species: str, targets: tuple[str, ...], codes: set[str] | frozenset[str]
) -> tuple[str | None, bool]:
    """(étiquette des fenêtres quand le visualiseur n'en affiche aucune, choix obligé) d'un
    projet : à une cible, celle de l'espèce du projet (`etiquettes.species_code`) si elle est
    parmi `codes`, les étiquettes proposées (sinon None : la première de la liste) ; à plusieurs
    cibles (`project_targets`), aucune, et le visualiseur refuse de tracer tant qu'aucune n'est
    affichée : une fenêtre tracée « sans étiquette » ne doit pas revenir à la première cible
    de `cibles.yaml` (S33 de l'audit de portabilité)."""
    from kit.annotation.etiquettes import species_code

    if len(targets) > 1:
        return None, True
    label = species_code(species)
    return (label if label in codes else None), False


def listening_band(cfg: dict, targets: tuple[str, ...] | None = None) -> tuple[float, float]:
    """Bande d'écoute du poste (Hz) : de la plus basse à la plus haute des bandes de `targets`
    (défaut : toutes les cibles du détecteur). Elle règle le passe-bande de départ du
    visualiseur et la FME d'une fenêtre en temps seulement hors cibles. A. blanci : 4 400–5 500,
    la bande d'avant le template (`signal.band_hz`). Limite : deux cibles éloignées donnent une
    bande qui couvre aussi l'entre-deux."""
    bands = target_bands(cfg)
    chosen = [bands[c] for c in (targets or TARGET_CODES) if c in bands] or list(bands.values())
    return (min(b[0] for b in chosen), max(b[1] for b in chosen))


def label_bands(cfg: dict, targets: tuple[str, ...] | None = None) -> dict[str, tuple]:
    """{étiquette : bande de sa cible} pour les étiquettes de chaque cible de `targets` (défaut :
    toutes) : chant, plusieurs, solo, douteux. La FME d'une fenêtre en temps seulement se cherche
    dans la bande de sa cible (`with_peak_frequencies`, `fmeOf` du visualiseur)."""
    bands = target_bands(cfg)
    return {
        label: bands[code]
        for code in (targets or TARGET_CODES)
        if code in bands
        for label in (code, f"{code}_chorus", f"{code}_solo", f"{code}_uncertain")
    }


def view_top_hz(bands: list[tuple[float, float]], floor: float = VIEW_TOP_HZ) -> float:
    """Haut de la vue par défaut du spectrogramme (Hz) : `floor` (10 kHz), ou plus si une bande
    monte au-dessus : sa borne haute + 10 %, arrondie au kHz supérieur (la cible entière et un
    peu d'air au-dessus). Une cible basse (coup de feu, 250–2 000 Hz) reste visible sous 10 kHz.
    Le visualiseur le borne à la moitié de la fréquence d'échantillonnage."""
    top = max((float(b[1]) for b in bands), default=0.0)
    return max(float(floor), math.ceil(top * 1.1 / 1000) * 1000.0)


def color_floor_hz(bands: list[tuple[float, float]], floor: float = COLOR_FLOOR_HZ) -> float:
    """Bas de l'échelle des couleurs (Hz) : `floor` (500 Hz), ou la borne basse d'une cible plus
    basse, pour que son énergie compte dans le calage des couleurs. A. blanci : 500 Hz."""
    return min([float(floor), *(float(b[0]) for b in bands)])


# --- Réponses -------------------------------------------------------------------------------------


INTERVAL_ANSWERS = tuple((label, name) for label, name in ANSWERS if label in INTERVAL_LABELS)
# Les micros d'un enregistreur, sous ces noms quand le fichier ne dit pas leur gain : « micro
# k + 1 » pour la piste k (B28 : autant que de pistes, antenne d'hydrophones, ambisonique).
CHANNELS = {0: "micro 1", 1: "micro 2"}


def mic_name(track: int) -> str:
    """Nom de la piste `track` dans le poste : « micro 1 » pour la piste 0."""
    return f"micro {int(track) + 1}"


@functools.lru_cache(maxsize=256)
def mic_names(path: str) -> tuple[str, ...]:
    """Un nom par piste de l'enregistrement (toutes : B28) : « micro 1 (gain 18 dB) », gain lu
    dans l'en-tête GUANO des Song Meter (`WA|Song Meter|Audio settings`), car il n'est pas le
    même d'un enregistreur à l'autre (piste 0 à 18 dB sur 21 points, DECISIONS n° 215) ;
    « micro 1 » sans gain connu (autre enregistreur, FLAC) ; « micro » pour un fichier mono.
    Ne lit que l'en-tête."""
    from kit.inputs.ingest import read_guano

    try:
        n = int(sf.info(path).channels)
    except (OSError, RuntimeError, ValueError):
        return tuple(CHANNELS.values())
    try:
        settings = json.loads(read_guano(Path(path)).get("WA|Song Meter|Audio settings", "[]"))
    except (OSError, RuntimeError, ValueError):
        settings = []
    gains = [s.get("gain") if isinstance(s, dict) else None for s in settings]
    if n == 1:
        return ("micro" + (f" (gain {gains[0]:g} dB)" if gains and _number(gains[0]) else ""),)
    return tuple(
        mic_name(c) + (f" (gain {gains[c]:g} dB)" if c < len(gains) and _number(gains[c]) else "")
        for c in range(n)
    )


def _number(x: Any) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def save_span(
    con: sqlite3.Connection,
    candidate: dict[str, Any],
    start_s: float,
    end_s: float,
    intervals: list[tuple],
    classes: list[str],
    annotator: str,
    quality: str | None = None,
    comment: str | None = None,
    channel: int | None = None,
    species: str | None = None,
    multiclass: bool = False,
    targets: tuple[str, ...] | list[str] | None = None,
) -> int:
    """Enregistre un extrait écouté et les fenêtres qu'on y a tracées ; renvoie span_id.

    `classes` : classes entendues dans l'extrait ; celles des fenêtres (A. blanci, faux ami,
    étiquettes ajoutées) s'ajoutent d'elles-mêmes. A. blanci coché sans aucune fenêtre tracée
    est refusé : tout l'extrait deviendrait négatif. Le reste de l'extrait, hors des fenêtres,
    prend la première des autres classes (`ordered_classes`), « rien » sinon.
    `multiclass` faux (par défaut) : seule A. blanci a été notée, les autres classes n'ont pas
    été cherchées (`conditions.multiclass` = false) ; « rien » veut alors dire « pas d'A. blanci ».
    `targets` : cibles cherchées dans l'extrait (celles du projet, `project_targets`), rangées
    dans `conditions.targets` à plusieurs cibles : l'extrait ne dit rien des autres, ses
    fenêtres ne sont pas leurs négatifs (`dataset.target_mask`, S37 de l'audit de portabilité).
    None, ou toutes les cibles : rien de rangé (toutes cherchées, comme avant).
    """
    if set(TARGET_INTERVAL_LABELS) & set(classes) and not intervals:
        raise ValueError(
            f"Cible du détecteur cochée sans fenêtre ({TARGETS_TEXT}) : tracer où elle chante"
        )
    heard = list(dict.fromkeys([*classes, *(i[2] for i in intervals)]))
    # Les faux amis ont leurs intervalles : ils ne donnent pas leur label au reste de l'extrait.
    other, _ = ordered_classes([c for c in classes if c not in INTERVAL_LABELS])
    conditions: dict[str, Any] = {"candidate_reason": candidate.get("reason") or None}
    if comment:
        conditions |= comment_fields(comment) | {"comment": comment}
    if channel is not None:
        conditions["channel_listened"] = channel
    if not multiclass:
        conditions["multiclass"] = False
    searched = [t for t in TARGET_CODES if t in set(targets or ())]
    if searched and len(searched) < len(TARGET_CODES):
        conditions["targets"] = searched
    conditions = {k: v for k, v in conditions.items() if v is not None}
    return append_span(
        con,
        candidate["recording_id"],
        start_s,
        end_s,
        intervals,
        other,
        source=candidate.get("source") or "active",
        classes=heard or ["background"],
        quality=quality,
        species=species or None,
        conditions=conditions,
        annotator=annotator,
    )


def discard_notice(con: sqlite3.Connection, recording_id: str, comment: str | None) -> str | None:
    """Message du poste quand le commentaire d'un extrait qu'on vient d'envoyer dit
    l'enregistrement inutilisable (« poubelle », « dans le sac », « à supprimer »… :
    `labels.CONDITION_TAGS["discard"]`, S21 de l'audit de portabilité) : tout l'enregistrement
    est écarté (`qc.excluding_flags`), ou gardé quand même s'il porte `keep`. None : rien à
    dire."""
    from kit.inputs.qc import DISCARD_FLAG, KEEP_FLAG, flag_raised, parse_flags

    if DISCARD_FLAG not in comment_fields(comment).get("tags", ()):
        return None
    row = con.execute(
        "SELECT path, qc_flags FROM recordings WHERE recording_id = ?", (recording_id,)
    ).fetchone()
    flags = parse_flags(row[1]) if row else {}
    if not flag_raised(flags, DISCARD_FLAG):
        return None
    name = str(row[0]).replace("\\", "/").rsplit("/", 1)[-1]
    if flags.get(KEEP_FLAG):
        return (
            f"{name} gardé malgré le commentaire (inutilisable) : une cible y a été entendue, "
            "ou il a été gardé à la main."
        )
    return (
        f"{name} écarté en entier (commentaire : inutilisable). Pour annuler, renvoyer l'extrait "
        "avec un autre commentaire."
    )


# --- Extrait écouté d'un candidat --------------------------------------------------------------

# Extrait le plus long écouté d'un coup, au poste comme dans le paquet d'écoute (S18 et S19 de
# l'audit de portabilité, DECISIONS n° 238) : au-delà, un candidat ouvre la tranche de
# `max_extract_s` secondes qui le contient, pas tout le fichier (44 min de Kwata, 1 h d'un
# AudioMoth). 300 s : un enregistrement de Blanci (120 s) reste écouté en entier.
MAX_EXTRACT_S = 300.0

# Source d'une file qui n'en dit pas (colonne `source` absente) : « active », l'enregistrement
# entier, au poste (`load_candidates`) comme dans le paquet d'écoute (relecture du lot 6 : le
# paquet la lisait « plan », le candidat seul, et n'envoyait pas ce que le poste range).
DEFAULT_SOURCE = "active"


def max_extract_s(cfg: dict | None) -> float | None:
    """`selection.max_extract_s` du détecteur (défaut `MAX_EXTRACT_S`) ; None : pas de limite,
    l'enregistrement entier quelle que soit sa durée (le poste d'avant)."""
    return selection_limit(cfg, "max_extract_s", MAX_EXTRACT_S)


def selection_limit(cfg: dict | None, key: str, default: float) -> float | None:
    """Limite `selection.<key>` du détecteur : un nombre > 0, ou None (null : pas de limite).
    `ValueError` qui nomme la clé pour toute autre valeur (« beaucoup », 0, true)."""
    value = ((cfg or {}).get("selection") or {}).get(key, default)
    if value is None:
        return None
    try:
        number = 0.0 if isinstance(value, bool) else float(value)
    except (TypeError, ValueError):
        number = 0.0
    if not number > 0:
        raise ValueError(f"selection.{key} : {value!r} (attendu : un nombre > 0 ou null)")
    return number


def audio_duration(path: str | Path) -> float | None:
    """Durée du fichier audio (s), lue dans son en-tête ; None s'il est illisible."""
    try:
        return float(sf.info(str(path)).duration)
    except Exception:  # fichier absent, abîmé, format inconnu
        return None


def _finite(value: Any) -> float | None:
    try:
        value = float(value)
    except (TypeError, ValueError):
        return None
    return value if math.isfinite(value) and value > 0 else None


def listened_extent(
    source: Any,
    offset_s: float,
    dur_s: float,
    duration_s: float | None,
    max_extract: float | None = MAX_EXTRACT_S,
) -> tuple[float, float]:
    """(début, fin) de l'extrait écouté pour un candidat [offset_s, offset_s + dur_s], le même
    au poste, dans le paquet d'écoute (`paquet.build_package`) et pour `paquet
    --intervalle` (`paquet.extracts_with_label`) : S19 de l'audit de portabilité.

    - file « plan » (`source` == "plan") : le candidat lui-même (30 s du lot 1, n° 196) ;
    - autre file : l'enregistrement entier (n° 182), jusqu'à `max_extract` secondes ; au-delà
      (S18), la tranche [k·max, (k+1)·max] qui contient le milieu du candidat, élargie pour le
      contenir en entier. Deux candidats proches d'un long fichier ouvrent la même tranche ;
    - toujours bornée à la durée du fichier (S22 : un clip de 2 s n'a pas d'extrait 0–3 s).

    `duration_s` inconnue (None, NaN) : le candidat seul. L'extrait enregistré est ce qu'on a
    écouté : tout ce qui y est sans intervalle devient négatif."""
    offset_s, dur_s = max(0.0, float(offset_s)), float(dur_s)
    total = _finite(duration_s)
    end = offset_s + dur_s
    if source == "plan" or total is None:
        t0, t1 = offset_s, end
    elif max_extract is None or total <= max_extract + 0.005:
        t0, t1 = 0.0, total
    else:
        k = math.floor(min(offset_s + dur_s / 2, total) / max_extract)
        t0, t1 = k * max_extract, (k + 1) * max_extract
        t0, t1 = min(t0, offset_s), max(t1, end)
    if total is not None:
        t1 = min(t1, total)
        t0 = min(t0, t1)
    return round(t0, 2), round(t1, 2)


def extract_intervals(
    con: sqlite3.Connection,
    recording_id: str,
    start_s: float,
    end_s: float,
    annotator: str | list[str | None] | None = None,
) -> dict[str | None, list[tuple[float, float, str, str | None, int | None]]]:
    """Intervalles (début, fin, label, qualité, piste écoutée) du dernier envoi de chaque
    annotateur sur l'extrait [start_s, end_s], à réafficher quand on y revient : {annotateur :
    intervalles}, dans l'ordre des envois (liste vide : extrait envoyé sans intervalle). Un
    envoi compte s'il a les bornes de l'extrait ou s'il le contient (enregistrement entier
    annoté avant un découpage en extraits plus courts, comme `test_v1` le 23/10) : ses
    intervalles sont alors coupés aux bornes de l'extrait. `annotator` : ces annotateurs
    seulement (`visible_annotators`). Dernier par date d'écoute puis `span_id`
    (`dataset.version_rank`, comme `current_intervals` : S93 de l'audit de portabilité ; un
    envoi plus ancien, importé après une réécoute, ne revient pas à l'écran)."""
    from kit.inputs.dataset import annotator_filter

    condition, params = annotator_filter(annotator)
    tol = 0.006
    rows = con.execute(
        "SELECT span_id, annotator, created_at FROM spans WHERE recording_id = ? "
        "AND start_s < ? + ? AND end_s > ? - ?" + (f" AND {condition}" if condition else ""),
        (recording_id, start_s, tol, end_s, tol, *params),
    ).fetchall()
    latest: dict[str | None, int] = {}
    for span_id, who, _ in _by_version(rows):
        latest.pop(who, None)  # l'ordre du résultat est celui des derniers envois
        latest[who] = span_id
    return {who: _clipped(con, span_id, start_s, end_s) for who, span_id in latest.items()}


def _by_version(rows: list) -> list:
    """Lignes (span_id, annotator, created_at) de la plus ancienne version à la plus récente
    (`dataset.version_rank`)."""
    rows = [tuple(row) for row in rows]
    rank = version_rank(pd.DataFrame(rows, columns=["span_id", "annotator", "created_at"]))
    return sorted(rows, key=lambda row: rank[row[0]])


def recording_audio(con: sqlite3.Connection, recording_id: str) -> tuple[Any, Any]:
    """(f_e, durée) de l'enregistrement à l'inventaire, que `locate` compare avant de prendre
    une copie hors de `paths.raw` (S95) ; (None, None) s'il n'est pas en base."""
    row = con.execute(
        "SELECT sample_rate, duration_s FROM recordings WHERE recording_id = ?", (recording_id,)
    ).fetchone()
    return (None, None) if row is None else (row[0], row[1])


def _clipped(con: sqlite3.Connection, span_id: int, start_s: float, end_s: float) -> list[tuple]:
    """Fenêtres (début, fin, label, qualité, piste écoutée, puis fréquence basse, fréquence
    haute, FME, commentaire) de l'envoi `span_id`, coupées aux bornes de l'extrait
    [start_s, end_s]. Piste : celle de la fenêtre, sinon celle de l'envoi
    (`conditions.channel_listened`) : un réenvoi la garde. Les quatre dernières ne sont
    données que si l'une existe (fenêtre en temps seulement, sans FME ni commentaire : cinq
    valeurs, comme avant la migration 8)."""
    kept = []
    for a, b, c, q, ch, f0, f1, fme, note in con.execute(
        "SELECT i.start_s, i.end_s, i.label, i.quality, "
        "COALESCE(i.channel, json_extract(s.conditions, '$.channel_listened')), "
        "i.f_min_hz, i.f_max_hz, i.fme_hz, i.comment "
        "FROM intervals i JOIN spans s USING (span_id) WHERE i.span_id = ? ORDER BY i.start_s",
        (span_id,),
    ):
        a, b = max(float(a), start_s), min(float(b), end_s)
        if b - a >= 0.01:
            row: tuple = (round(a, 3), round(b, 3), str(c), q, None if ch is None else int(ch))
            extra = (f0, f1, fme, note)
            if any(x is not None for x in extra):
                row += extra
            kept.append(row)
    return kept


def extract_history(
    con: sqlite3.Connection,
    recording_id: str,
    start_s: float,
    end_s: float,
    annotator: str | list[str | None] | None = None,
) -> list[dict[str, Any]]:
    """Tous les envois sur l'extrait [start_s, end_s], du plus ancien au plus récent par date
    d'écoute (`_by_version`, S93) : {id, who,
    date (heure locale du poste, « 17/11/2026 11:17 »), intervals}. Mêmes envois que
    `extract_intervals` (bornes de l'extrait, ou extrait plus long qui le contient), mais pas
    seulement le dernier de chacun : un annotateur qui repasse apparaît une fois par passage."""
    from datetime import datetime

    from kit.inputs.dataset import annotator_filter

    condition, params = annotator_filter(annotator)
    tol = 0.006
    rows = con.execute(
        "SELECT span_id, annotator, created_at FROM spans WHERE recording_id = ? "
        "AND start_s < ? + ? AND end_s > ? - ?"
        + (f" AND {condition}" if condition else ""),
        (recording_id, start_s, tol, end_s, tol, *params),
    ).fetchall()
    out = []
    for span_id, who, created in _by_version(rows):
        try:
            date = datetime.fromisoformat(str(created).replace("Z", "+00:00")).astimezone()
            when = date.strftime("%d/%m/%Y %H:%M")
        except ValueError:
            when = str(created or "")[:10]
        out.append(
            {
                "id": int(span_id),
                "who": who,
                "date": when,
                "intervals": _clipped(con, span_id, start_s, end_s),
            }
        )
    return out


def extract_comments(
    con: sqlite3.Connection,
    recording_id: str,
    start_s: float,
    end_s: float,
    annotator: str | list[str | None] | None = None,
) -> list[dict[str, Any]]:
    """Commentaires laissés sur l'extrait [start_s, end_s], du plus ancien au plus récent :
    {who, date, text, start_s, end_s}. Ceux des extraits écoutés qui le recouvrent d'au moins
    `SAME_EXTRACT_OVERLAP` du plus court (toutes versions : un réenvoi sans commentaire n'efface
    pas l'ancien), et ceux des fenêtres tracées dans les envois qui le touchent (`window` :
    vrai). Un même texte
    du même annotateur n'est gardé qu'une fois, à sa dernière date. `annotator` : comme
    `extract_intervals`."""
    from kit.inputs.dataset import SAME_EXTRACT_OVERLAP, annotator_filter

    condition, params = annotator_filter(annotator)
    extra = f" AND {condition}" if condition else ""
    spans = con.execute(
        "SELECT annotator, created_at, conditions, start_s, end_s FROM spans "
        "WHERE recording_id = ? AND conditions LIKE '%\"comment\"%'"
        " AND MIN(end_s, ?) - MAX(start_s, ?) >= ? * MAX(MIN(end_s - start_s, ?), 1e-9)" + extra,
        (recording_id, end_s, start_s, SAME_EXTRACT_OVERLAP, end_s - start_s, *params),
    ).fetchall()
    # Commentaires des fenêtres tracées (migration 8) : ceux des envois qui touchent l'extrait.
    condition, params = annotator_filter(annotator, "s.annotator")
    boxes = con.execute(
        "SELECT s.annotator, s.created_at, i.comment, i.start_s, i.end_s FROM intervals i "
        "JOIN spans s USING (span_id) WHERE s.recording_id = ? AND i.comment IS NOT NULL "
        "AND i.start_s < ? AND i.end_s > ?" + (f" AND {condition}" if condition else ""),
        (recording_id, end_s, start_s, *params),
    ).fetchall()
    rows = [(*r, False) for r in spans] + [(*r, True) for r in boxes]
    kept: dict[tuple, dict[str, Any]] = {}
    for who, date, conditions, a, b, box in sorted(rows, key=lambda r: r[1] or ""):
        text = (conditions if box else json.loads(conditions or "{}").get("comment") or "").strip()
        if text:
            # Un même texte sur deux fenêtres différentes reste deux commentaires.
            key = ((who or "").casefold(), text, *((round(a, 1), round(b, 1)) if box else ()))
            kept.pop(key, None)  # réordonné à sa dernière date
            kept[key] = {"who": who, "date": date, "text": text, "start_s": a, "end_s": b}
            if box:
                kept[key]["window"] = True
    return list(kept.values())


def recording_offsets(
    con: sqlite3.Connection,
    recording_ids: Any,
    utc_offset_h: float,
    by_dataset: Mapping[str, float] | None = None,
) -> pd.Series:
    """Décalage de l'heure locale du site de chaque enregistrement, pour l'affichage du poste
    et du paquet : `by_dataset[jeu]` (`recorder.dataset_utc_offset_h`), sinon `utc_offset_h`
    (`recorder.filename_utc_offset_h`), comme `core.heures.utc_offsets`. Un nombre par
    identifiant, dans l'ordre de `recording_ids` ; sans décalage par jeu, la base n'est pas lue
    (S53 de l'audit de portabilité : le poste affichait le jeu du Belize à l'heure de Guyane)."""
    ids = pd.Series(list(recording_ids), dtype=object)
    if not by_dataset or ids.empty:
        return pd.Series(float(utc_offset_h), index=ids.index, dtype=float)
    unique = [str(i) for i in pd.unique(ids)]
    datasets: dict[str, str] = {}
    for batch in (unique[i : i + 500] for i in range(0, len(unique), 500)):
        datasets |= dict(
            con.execute(
                "SELECT recording_id, dataset FROM recordings "
                f"WHERE recording_id IN ({','.join('?' * len(batch))})",
                batch,
            ).fetchall()
        )
    return row_offsets(ids.astype(str).map(datasets), float(utc_offset_h), by_dataset)


def local_time(start_utc: str | None, utc_offset_h: float) -> str:
    """« 2026-01-10 07:00 » en heure locale, pour l'affichage."""
    if not start_utc:
        return "?"
    minutes = local_minutes(pd.Series([start_utc]), utc_offset_h).iloc[0]
    day = (pd.to_datetime(start_utc, utc=True) + pd.Timedelta(hours=utc_offset_h)).date()
    return f"{day} {int(minutes) // 60:02d}:{int(minutes) % 60:02d}"


def local_times(start_utc: pd.Series, utc_offset_h: Any) -> list[str]:
    """`local_time` sur toute une colonne en une conversion : appelé ligne à ligne sur une file
    de quelques centaines de candidats, il prenait deux secondes à chaque clic du poste.
    `utc_offset_h` : un décalage, ou un par ligne, dans l'ordre de `start_utc`
    (`recording_offsets` : le fuseau du jeu de chaque enregistrement)."""
    t = pd.to_datetime(pd.Series(list(start_utc)), utc=True, format="ISO8601", errors="coerce")
    hours = np.broadcast_to(np.asarray(utc_offset_h, dtype=float), (len(t),))
    t = t + pd.Series(pd.to_timedelta(hours, unit="h"), index=t.index)
    shown = t.dt.strftime("%Y-%m-%d %H:%M")
    return ["?" if not s or pd.isna(v) else v for s, v in zip(start_utc, shown, strict=True)]


# --- Accord entre annotateurs ---------------------------------------------------------------------


def _pair_agreement(pos_a: np.ndarray, pos_b: np.ndarray, keep: np.ndarray) -> dict[str, Any]:
    """Accords de deux annotateurs sur une cible (`agreement`, `targets`) : positifs de chacun
    (0/1) sur les fenêtres `keep`."""
    pos_a, pos_b = np.asarray(pos_a, bool)[keep], np.asarray(pos_b, bool)[keep]
    n_both, only, n = int((pos_a & pos_b).sum()), int((pos_a ^ pos_b).sum()), len(pos_a)
    return {
        "n_windows": n,
        "target_agreement": float((pos_a == pos_b).mean()) if n else float("nan"),
        "positive_agreement": (
            2 * n_both / (2 * n_both + only) if (n_both + only) else float("nan")
        ),
        "n_positive_first": int(pos_a.sum()),
        "n_positive_second": int(pos_b.sum()),
    }


def agreement(
    con: sqlite3.Connection,
    first: str,
    second: str,
    window_s: float = 3.0,
    hop_s: float = 1.5,
) -> tuple[dict[str, Any], pd.DataFrame]:
    """Accord de deux annotateurs sur ce qu'ils ont tous deux écouté dans le poste (§5).

    Les fenêtres tracées par chacun sont projetées sur la grille d'encodage (`window_s`,
    `hop_s` : la grille w3), avec la règle de l'entraînement (`interval_labels`, dernier envoi
    de chacun) ; on compare les fenêtres de la grille que les deux ont écoutées. Celles qui ne
    font qu'effleurer une fenêtre tracée par l'un ou l'autre (`edge`) sont mises de côté et
    comptées (`n_edge`). Rapporte l'accord brut sur le label, l'accord sur la question
    « une cible ou non » (un douteux compte comme non) et l'accord sur les positifs,
    2a / (2a + b + c), qui ne se laisse pas gonfler par les nombreux négatifs faciles. Renvoie
    aussi le tableau croisé des labels.

    Plusieurs cibles (S38 de l'audit de portabilité) : « une cible ou non » est la réunion des
    cibles (l'un trace kwata, l'autre coup_de_feu : accord parfait) ; `targets` donne donc, pour
    chaque cible, les mêmes accords sur ses seules fenêtres (`n_windows`, `target_agreement`,
    `positive_agreement`, `n_positive_first`, `n_positive_second`), positives si elle y est
    certaine (`dataset.target_y`), sans les fenêtres douteuses ou au bord pour elle chez l'un ou
    l'autre (`dataset.target_mask`).
    """
    from kit.inputs.dataset import (
        interval_labels,
        load_spans,
        recording_durations,
        target_mask,
        target_y,
    )
    from kit.inputs.labels import POSITIVE_LABELS

    heard = [load_spans(con, [name]) for name in (first, second)]
    both = set(heard[0][0]["recording_id"]) & set(heard[1][0]["recording_id"])
    rows = []
    for rid, duration in con.execute("SELECT recording_id, duration_s FROM recordings"):
        if rid in both:
            for offset, dur in window_grid(duration or window_s, window_s, hop_s):
                rows.append((window_id_for(rid, offset, dur), rid, offset, dur))
    grid = pd.DataFrame(rows, columns=["window_id", "recording_id", "offset_s", "dur_s"])

    lengths = recording_durations(con)  # S83 : fenêtres bornées à la fin du fichier
    derived = [interval_labels(*h, grid, durations=lengths).set_index("window_id") for h in heard]
    a, b = (d["label"] for d in derived)
    shared = a.index.intersection(b.index)
    a, b = a.loc[shared].astype(object), b.loc[shared].astype(object)
    edge = (a == "edge") | (b == "edge")
    a, b = a[~edge], b[~edge]
    pos_a, pos_b = a.isin(POSITIVE_LABELS), b.isin(POSITIVE_LABELS)
    n_both, only = int((pos_a & pos_b).sum()), int((pos_a ^ pos_b).sum())
    n = len(a)
    summary = {
        "first": first,
        "second": second,
        "n_windows": n,
        "n_edge": int(edge.sum()),
        "label_agreement": float((a == b).mean()) if n else float("nan"),
        "target_agreement": float((pos_a == pos_b).mean()) if n else float("nan"),
        "positive_agreement": (
            2 * n_both / (2 * n_both + only) if (n_both + only) else float("nan")
        ),
        "n_positive_first": int(pos_a.sum()),
        "n_positive_second": int(pos_b.sum()),
    }
    if len(TARGET_CODES) > 1:
        kept = [d.loc[a.index] for d in derived]
        summary["targets"] = {
            code: _pair_agreement(
                *(target_y(d, code) for d in kept),
                target_mask(kept[0], code) & target_mask(kept[1], code),
            )
            for code in TARGET_CODES
        }
    table = pd.crosstab(a.rename(first), b.rename(second), dropna=False) if n else pd.DataFrame()
    return summary, table
