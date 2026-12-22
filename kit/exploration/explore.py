"""Exploration en notebook (`notebooks/`) : un enregistrement, ses fenêtres, le module
séquentiel, les embeddings et le prototype différentiel.

Tout est en lecture seule : la base est ouverte en lecture (`open_readonly`), l'audio est lu,
jamais écrit (disques de l'ONF). Les graphiques sont dans
`kit/exploration/explore_plots.py` (matplotlib, groupe `notebook`).
"""

from __future__ import annotations

import os
import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq
import soundfile as sf
from scipy.signal import istft, spectrogram, stft

from kit.core.audio import load_audio, pick_channel
from kit.core.config import config_path
from kit.core.db import encoder_params, window_id_for
from kit.core.heures import local_datetimes, utc_offsets
from kit.core.locate import stored_file
from kit.embedding.channels import recording_tracks, track_value
from kit.embedding.embed import month_of
from kit.embedding.grid import hop_for_overlap, window_grid
from kit.embedding.index import l2_normalize
from kit.embedding.store import EmbeddingStore
from kit.heads.head import differential_prototype
from kit.heads.signal_processing import (
    GAP_RADIUS_S,
    GATES,
    Upstream,
    detect_onsets,
    gate_threshold,
    gate_values,
    surrounded_by_positives,
)
from kit.inputs.dataset import (
    EXCLUDED_LABELS,
    _merge_labelled,
    current_intervals,
    current_labels,
    embedded_training_set,
    gap_radius_of,
    interval_labels,
    load_spans,
    positive_annotations,
    recording_durations,
    recordings_table,
    select_target,
    transfer_labels,
    version_rank,
)
from kit.inputs.frozen import frozen_recordings
from kit.inputs.labels import POSITIVE_LABELS, resolve_target, signal_of
from kit.inputs.qc import excluding_flags, is_excluded


def open_readonly(path: Path) -> sqlite3.Connection:
    """Base ouverte en lecture seule : un notebook ne peut rien y écrire."""
    from kit.core.db import sqlite_uri

    path = Path(os.path.abspath(path))  # B35 : un lecteur réseau garde sa lettre
    if not path.exists():
        raise FileNotFoundError(path)
    con = sqlite3.connect(sqlite_uri(path, mode="ro"), uri=True)
    con.row_factory = sqlite3.Row
    return con


# --- Enregistrements ----------------------------------------------------------------------------


def current_annotations(con: sqlite3.Connection) -> pd.DataFrame:
    """Les annotations encore valables, des deux sortes, en une table (recording_id, offset_s,
    dur_s, label, source) : dernier label de chaque fenêtre annotée (`current_labels`, Blanci
    d'avant les intervalles) et intervalles valables de l'annotation par intervalles (poste,
    `import-annotations` : `dataset.current_intervals`, `source` « intervalle »), et le reste
    écouté de chaque extrait (`extract_background`, `source` « extrait »). S80 de l'audit de
    portabilité : un détecteur annoté au poste n'a que des extraits et des intervalles, et la
    lecture des seuls labels de fenêtre lui donnait 0 positif et aucun négatif."""
    columns = ["recording_id", "offset_s", "dur_s", "label", "source"]
    labels = current_labels(con)
    labels = labels.assign(source="fenetre")[columns]
    spans, intervals = load_spans(con)
    valid = current_intervals(spans, intervals[intervals["span_id"].isin(spans["span_id"])])
    if len(valid):
        valid = pd.DataFrame(
            {
                "span_id": valid["span_id"],
                "recording_id": valid["recording_id"],
                "offset_s": valid["start_s"].astype(float),
                "dur_s": (valid["end_s"] - valid["start_s"]).astype(float),
                "label": valid["label"],
                "source": "intervalle",
            }
        )
    parts = [p[columns] for p in (labels, valid, extract_background(spans, valid)) if len(p)]
    if parts:
        labels = pd.concat(parts, ignore_index=True)
    return labels.reset_index(drop=True)


def extract_background(spans: pd.DataFrame, valid: pd.DataFrame) -> pd.DataFrame:
    """Le reste écouté des extraits : pour chaque extrait, ses plages que ne couvre ni un de
    ses intervalles encore valables (`valid`, colonnes de `current_annotations`, avec
    `span_id` s'il y en a) ni un extrait plus récent du même enregistrement (par date d'écoute,
    `dataset.version_rank`, comme `current_intervals` : X51 du troisième tour), sous son
    `other_label` (le fond, ou l'étiquette du reste choisie au poste). Un extrait écouté sans
    intervalle est la forme ordinaire d'un négatif au poste (S80). Un `other_label` positif
    n'est pas repris (le reste d'un extrait est toujours un négatif pour l'apprentissage,
    `dataset.interval_labels`). Colonnes de `current_annotations`, `source` « extrait »."""
    columns = ["recording_id", "offset_s", "dur_s", "label", "source"]
    rows = []
    if spans.empty:
        return pd.DataFrame(columns=columns)
    own = {}
    if len(valid) and "span_id" in valid:
        own = {sid: g for sid, g in valid.groupby("span_id")}
    rank = version_rank(spans)
    for rid, group in spans.groupby("recording_id", sort=False):
        ids = group["span_id"].to_numpy()
        ranks = np.array([rank[sid] for sid in ids])
        a0 = group["start_s"].to_numpy(dtype=float)
        a1 = group["end_s"].to_numpy(dtype=float)
        for k, (sid, label) in enumerate(zip(ids, group["other_label"], strict=True)):
            if not isinstance(label, str) or label in POSITIVE_LABELS:
                continue
            later = ranks > rank[sid]
            cut = list(zip(a0[later], a1[later], strict=True))
            mine = own.get(sid)
            if mine is not None:
                start = mine["offset_s"].to_numpy(dtype=float)
                cut += list(zip(start, start + mine["dur_s"].to_numpy(dtype=float), strict=True))
            for b0, b1 in _uncovered(a0[k], a1[k], cut):
                rows.append((rid, b0, b1 - b0, label, "extrait"))
    return pd.DataFrame(rows, columns=columns)


def _uncovered(start: float, end: float, cut: list[tuple[float, float]]) -> list:
    """Plages de [start, end] hors de la réunion des plages `cut` (plus de 0,01 s)."""
    out, at = [], start
    for c0, c1 in sorted(cut):
        if c1 <= at or c0 >= end:
            continue
        if c0 > at + 0.01:
            out.append((at, c0))
        at = max(at, c1)
    if end > at + 0.01:
        out.append((at, end))
    return out


def recordings_overview(con: sqlite3.Connection, cfg: dict) -> pd.DataFrame:
    """Un enregistrement par ligne, avec de quoi choisir : heure locale (au fuseau du jeu),
    annotations (positives, négatives : fenêtres annotées et intervalles valables,
    `current_annotations`), exclusion par les drapeaux QC du détecteur (`qc.excluding_flags`),
    jeu gelé. Les positifs d'abord."""
    rec = recordings_table(con)
    rec = rec[~rec["recording_id"].duplicated()].copy()
    # Heure locale au fuseau du jeu (`core.heures.utc_offsets`, S53 de l'audit de portabilité).
    rec["local"] = local_datetimes(rec["start_utc"], utc_offsets(cfg, rec["dataset"]))
    labels = current_annotations(con)
    labels = labels[~labels["label"].isin(EXCLUDED_LABELS)]
    counts = (
        labels.assign(positive=labels["label"].isin(POSITIVE_LABELS))
        .groupby("recording_id")["positive"]
        .agg(n_positive="sum", n_labelled="size")
    )
    rec = rec.join(counts, on="recording_id")
    rec[["n_positive", "n_labelled"]] = rec[["n_positive", "n_labelled"]].fillna(0).astype(int)
    rec["n_negative"] = rec["n_labelled"] - rec["n_positive"]
    keys = excluding_flags(cfg)
    rec["excluded"] = rec["qc_flags"].map(lambda q: is_excluded(q, keys))
    rec["frozen"] = rec["recording_id"].isin(frozen_recordings(cfg))
    return rec.sort_values(["n_positive", "path"], ascending=[False, True]).reset_index(drop=True)


def audio_tracks(
    con: sqlite3.Connection,
    cfg: dict,
    recording_ids,
    encoder_id: str | None = None,
) -> dict[str, int | str]:
    """{recording_id : piste} à passer en `channel` à `read_recording` et `read_segment` : la
    piste que lisent l'encodage, les portes et les débuts de notes rangés
    (`channels.recording_tracks`, S60 de l'audit de portabilité) : celle rangée pour le stock
    `encoder_id` s'il a encodé l'enregistrement, sinon règles de `audio.channel_rules`, repli
    d'une piste étouffée, `audio.channel`. X35 du troisième tour : les notebooks relisaient
    tout sur `audio.channel` (Kaw D de Blanci sur sa piste sourde, replis d'étouffé)."""
    tracks = recording_tracks(con, cfg, list(recording_ids), encoder_id)
    return {rid: track_value(track) for rid, track in tracks.items()}


def _file(cfg: dict, path: str) -> Path:
    """Fichier d'un enregistrement sous `paths.raw`, dossiers de `audio.renamed` compris (X50)."""
    return stored_file(config_path(cfg, "raw"), path, cfg["audio"].get("renamed"))


def read_recording(cfg: dict, path: str, channel: int | str | None = None):
    """Enregistrement entier, mono : (forme d'onde, f_e). `channel` vide : `audio.channel` de
    la config, pas la piste de l'enregistrement ; celle-ci : `audio_tracks` (X35)."""
    channel = cfg["audio"]["channel"] if channel is None else channel
    return load_audio(_file(cfg, path), channel)


def read_segment(
    cfg: dict, path: str, offset_s: float, dur_s: float, channel: int | str | None = None
) -> tuple[np.ndarray, int]:
    """Lecture partielle (seek) d'un segment, complété par des zéros après la fin du fichier.
    La piste est prise par `core.audio.pick_channel`, comme `read_recording` et l'encodage :
    `MissingTrack` pour une piste que le fichier n'a pas (X30 du troisième tour de l'audit de
    portabilité : avant, la dernière piste était lue à la place, sans rien dire). `channel`
    vide : `audio.channel` ; la piste de l'enregistrement : `audio_tracks` (X35)."""
    channel = cfg["audio"]["channel"] if channel is None else channel
    with sf.SoundFile(_file(cfg, path)) as f:
        sr = f.samplerate
        f.seek(min(max(0, round(offset_s * sr)), f.frames))
        data = f.read(round(dur_s * sr), dtype="float32", always_2d=True)
    return _fit(pick_channel(data, channel), round(dur_s * sr)), sr


def cut(wav: np.ndarray, sr: int, offset_s: float, dur_s: float) -> np.ndarray:
    """Segment [offset_s, offset_s + dur_s[ d'une forme d'onde, complété par des zéros."""
    start = max(0, round(offset_s * sr))
    return _fit(wav[start : start + round(dur_s * sr)], round(dur_s * sr))


def _fit(wav: np.ndarray, n: int) -> np.ndarray:
    wav = np.asarray(wav, dtype=np.float32)
    return np.pad(wav, (0, n - len(wav))) if len(wav) < n else wav[:n]


def spectrogram_db(
    wav: np.ndarray, sr: int, nperseg: int = 512, overlap: float = 0.75
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """(fréquences Hz, temps s, puissance dB) ; fenêtre de Hann de `nperseg` échantillons."""
    x = np.asarray(wav, dtype=np.float64)
    nperseg = min(nperseg, len(x))
    freqs, times, power = spectrogram(
        x, fs=sr, nperseg=nperseg, noverlap=int(nperseg * overlap), scaling="spectrum"
    )
    return freqs, times, 10 * np.log10(power + 1e-12)


def mean_spectrum_db(wav: np.ndarray, sr: int, nperseg: int = 1024) -> tuple[np.ndarray, ...]:
    """Spectre moyen (dB) d'un segment : (fréquences Hz, niveau dB)."""
    freqs, _, power_db = spectrogram_db(wav, sr, nperseg)
    return freqs, 10 * np.log10(np.mean(10 ** (power_db / 10), axis=1))


# --- Fenêtres ---------------------------------------------------------------------------------


def recording_windows(
    con: sqlite3.Connection,
    cfg: dict,
    recording_id: str,
    grid: str = "w3",
    overlap: float | None = None,
) -> pd.DataFrame:
    """Fenêtres de la grille d'un enregistrement, avec ce qu'on en sait.

    Colonnes : window_id, recording_id, offset_s, dur_s, center_s ; label et y (annotation
    transférée à la grille, vide sinon) ; overlaps_positive, distance_to_positive_s (écart à
    l'annotation positive la plus proche, 0 si chevauchement) ; suspect_fn (encadrée de
    positives, DECISIONS n° 102).
    `overlap` (0–0,99) remplace le pas de la grille de la config.

    Labels comme ceux du jeu d'entraînement (`dataset.training_set`) : fenêtres annotées
    (`current_labels`, vérifications de BlanciNet comprises, comme avant) et intervalles
    valables des extraits (`interval_labels`, reste écouté compris), une fenêtre en désaccord
    écartée ; annotations positives des deux sortes (`current_annotations`). X34 du troisième
    tour de l'audit de portabilité : seuls les labels de fenêtre étaient lus, et un détecteur
    annoté au poste ou par import n'avait aucune fenêtre positive.
    """
    rec = recordings_table(con).drop_duplicates("recording_id").set_index("recording_id")
    window_s = float(cfg["grids"][grid]["window_s"])
    hop = cfg["grids"][grid]["hop_s"] if overlap is None else hop_for_overlap(window_s, overlap)
    offsets = [o for o, _ in window_grid(rec.at[recording_id, "duration_s"] or 0.0, window_s, hop)]
    out = pd.DataFrame(
        {
            "window_id": [window_id_for(recording_id, o, window_s) for o in offsets],
            "recording_id": recording_id,
            "offset_s": offsets,
            "dur_s": window_s,
        }
    )
    out["center_s"] = out["offset_s"] + window_s / 2
    labels = current_labels(con)
    labels = labels[labels["recording_id"] == recording_id]
    spans, intervals = load_spans(con)
    spans = spans[spans["recording_id"] == recording_id]
    intervals = intervals[intervals["span_id"].isin(spans["span_id"])]
    from_intervals = interval_labels(spans, intervals, out, durations=recording_durations(con))
    from_intervals = from_intervals[~from_intervals["label"].isin(EXCLUDED_LABELS)]
    labelled = _merge_labelled(transfer_labels(labels, out), from_intervals)
    out = out.merge(labelled[["window_id", "label", "y"]], on="window_id", how="left")

    annotations = current_annotations(con)
    positives = positive_annotations(annotations[annotations["recording_id"] == recording_id])
    p0 = positives["offset_s"].to_numpy(dtype=float)
    p1 = p0 + positives["dur_s"].to_numpy(dtype=float)
    w0 = out["offset_s"].to_numpy(dtype=float)
    w1 = w0 + window_s
    if len(p0):
        overlaps = ((w0[:, None] < p1[None, :] - 1e-6) & (w1[:, None] > p0[None, :] + 1e-6)).any(1)
        gap = np.maximum(p0[None, :] - w1[:, None], w0[:, None] - p1[None, :]).clip(min=0)
        distance = gap.min(axis=1)
    else:
        overlaps, distance = np.zeros(len(out), dtype=bool), np.full(len(out), np.nan)
    radius = (cfg.get("signal_processing") or {}).get("gap_radius_s", GAP_RADIUS_S)
    out["overlaps_positive"] = overlaps
    out["distance_to_positive_s"] = distance
    out["suspect_fn"] = ~overlaps & surrounded_by_positives(out["center_s"], (p0 + p1) / 2, radius)
    return out


def annotation_coverage(con: sqlite3.Connection) -> pd.DataFrame:
    """Pour chaque enregistrement à annotation positive : annotations positives (fenêtres et
    intervalles valables, `current_annotations`), secondes couvertes (union des annotations),
    durée de l'enregistrement. Sans positif : tableau vide, mêmes colonnes (S80)."""
    columns = ["recording_id", "n_positive", "covered_s", "duration_s"]
    positives = positive_annotations(current_annotations(con))
    if positives.empty:
        return pd.DataFrame(columns=columns)
    durations = recordings_table(con).drop_duplicates("recording_id").set_index("recording_id")
    rows = []
    for rid, group in positives.sort_values("offset_s").groupby("recording_id"):
        p0 = group["offset_s"].to_numpy(dtype=float)
        p1 = p0 + group["dur_s"].to_numpy(dtype=float)
        covered, end = 0.0, -np.inf
        for a, b in zip(p0, p1, strict=True):
            covered += max(0.0, b - max(a, end))
            end = max(end, b)
        rows.append(
            {
                "recording_id": rid,
                "n_positive": len(group),
                "covered_s": covered,
                "duration_s": durations.at[rid, "duration_s"],
            }
        )
    return pd.DataFrame(rows).sort_values("n_positive", ascending=False).reset_index(drop=True)


def window_indices(
    wav: np.ndarray,
    sr: int,
    windows: pd.DataFrame,
    cfg: dict,
    onsets: np.ndarray | None = None,
    target: str | None = None,
) -> pd.DataFrame:
    """Valeurs des portes (énergie, contraste, notes, rythme) de chaque fenêtre, sur la forme
    d'onde de l'enregistrement déjà lue ; notes et rythme comptés sur `onsets` (débuts de notes
    de l'enregistrement) s'ils sont donnés, comme à l'encodage."""
    segments = np.stack(
        [cut(wav, sr, o, d) for o, d in zip(windows["offset_s"], windows["dur_s"], strict=True)]
    )
    values = gate_values(
        segments,
        sr,
        signal_of(cfg, target),
        offsets_s=windows["offset_s"].to_numpy(dtype=float),
        onsets=onsets,
        dur_s=float(windows["dur_s"].iloc[0]),
    )
    return values.set_axis(windows.index)


# --- Module de traitement du signal en amont ------------------------------------------------------


def upstream_stages(wav: np.ndarray, sr: int, upstream: Upstream) -> list[tuple[str, np.ndarray]]:
    """Le son à chaque étape des transformations actives, dans leur ordre d'application :
    brut, puis après chacune (cumulé) — ce que l'encodeur recevrait."""
    stages = [("brut", np.asarray(wav, dtype=np.float32))]
    for name, opts in upstream.transforms.items():
        step = Upstream({name: opts})
        stages.append((step.transform_tag() or name, step.transform(stages[-1][1], sr)))
    return stages


def gate_report(values: pd.Series, cfg: dict, upstream: Upstream) -> pd.DataFrame:
    """Une ligne par porte : valeur de la fenêtre, seuil de la config, porte activée dans
    `upstream`, passe (une valeur manquante laisse passer, comme `gate_mask`)."""
    rows = []
    for gate in GATES:
        value, threshold = float(values[gate]), gate_threshold(cfg, gate)
        rows.append(
            {
                "gate": gate,
                "value": value,
                "threshold": threshold,
                "enabled": gate in upstream.gates,
                "passes": bool(np.isnan(value) or value >= threshold),
            }
        )
    return pd.DataFrame(rows)


# Fréquence commune minimale des segments comparés par le notebook 03 : celle d'A. blanci (et de
# tout détecteur dont la bande tient sous 21,8 kHz), inchangée depuis le notebook d'origine.
COMMON_RATE_FLOOR = 48_000


def common_rate(band: tuple[float, float] | list[float], floor: int = COMMON_RATE_FLOOR) -> int:
    """Fréquence commune des segments rééchantillonnés avant `onset_sweep` : au moins
    2,2 × la borne haute de la bande de la cible (arrondie au kHz), et `floor` au moins
    (X38 du troisième tour de l'audit de portabilité : 48 kHz fixes ramenaient une cible à
    30–40 kHz au-dessus de Nyquist, 0 note partout et des AUC de 0,5 sans message)."""
    return max(int(floor), int(np.ceil(2.2 * float(band[1]) / 1000)) * 1000)


def onset_sweep(
    segments: list[np.ndarray],
    sr: int,
    cfg: dict,
    k_values: tuple[float, ...] = (1.0, 1.5, 2.0, 3.0, 4.0),
    smooth_values: tuple[float, ...] = (0.005, 0.01, 0.02),
    target: str | None = None,
) -> pd.DataFrame:
    """Notes et intervalles de la cible `target` (facultative s'il n'y en a qu'une ;
    réglages `labels.signal_of`, S91 de l'audit de portabilité) détectés dans chaque segment
    (fenêtre seule) pour chaque réglage (k × MAD, lissage de l'enveloppe) : de quoi régler
    `onset_k_mad`.
    Une ligne par (segment, k, lissage) : segment, k_mad, smooth_s, notes, rhythm."""
    signal = signal_of(cfg, target)
    band, note_dur = tuple(signal["band_hz"]), tuple(signal["note_dur_s"])
    lo, hi = signal["ioi_range_s"]
    rows = []
    for i, wav in enumerate(segments):
        for k in k_values:
            for smooth in smooth_values:
                onsets = detect_onsets(wav, sr, band, note_dur, k, smooth)
                iois = np.diff(onsets)
                rows.append((i, k, smooth, len(onsets), int(((iois >= lo) & (iois <= hi)).sum())))
    return pd.DataFrame(rows, columns=["segment", "k_mad", "smooth_s", "notes", "rhythm"])


def subtract_background(
    wav: np.ndarray,
    background: np.ndarray,
    sr: int,
    strength: float = 1.0,
    floor: float = 0.1,
    frame_s: float = 0.02,
) -> np.ndarray:
    """Soustraction spectrale du fond d'un autre segment (un négatif annoté) : |X| −
    strength × médiane de |B| par fréquence, jamais sous `floor` × |X| ; la phase de X est
    gardée. L'analogue sonore du prototype différentiel, qui retranche aux positifs le
    centroïde des négatifs annotés (`signal_processing.denoise` prend le fond dans la fenêtre
    elle-même)."""
    nperseg = int(2 ** round(np.log2(max(16, frame_s * sr))))
    noverlap = nperseg * 3 // 4
    x = np.asarray(wav, dtype=np.float64)
    b = np.asarray(background, dtype=np.float64)
    _, _, spec = stft(x, fs=sr, nperseg=nperseg, noverlap=noverlap)
    _, _, noise = stft(b, fs=sr, nperseg=nperseg, noverlap=noverlap)
    magnitude = np.abs(spec)
    profile = np.median(np.abs(noise), axis=-1, keepdims=True)
    cleaned = np.maximum(magnitude - strength * profile, floor * magnitude)
    _, y = istft(cleaned * np.exp(1j * np.angle(spec)), fs=sr, nperseg=nperseg, noverlap=noverlap)
    return _fit(y, len(x))


# --- Négatifs annotés ----------------------------------------------------------------------------


def annotated_negatives(
    con: sqlite3.Connection,
    cfg: dict,
    recording_id: str,
    offset_s: float,
    min_dur_s: float | None = None,
) -> pd.DataFrame:
    """Fenêtres annotées négatives du même micro que `recording_id` (écoutées, jamais tirées
    au hasard : n° 231), rangées pour la fenêtre à `offset_s` : celles du même enregistrement
    d'abord, de la plus proche à la plus lointaine, puis les autres enregistrements du micro,
    du plus proche au plus lointain dans le temps. Colonnes : recording_id, offset_s, dur_s,
    label, path, local, where (« même enregistrement » ou « même micro »).

    Les négatifs sont de longueur quelconque (`dur_s`) : fenêtres annotées, intervalles et
    restes écoutés des extraits (S80). `min_dur_s` (la durée d'une fenêtre) ne garde que ceux
    qui la contiennent : couper `min_dur_s` secondes en leur milieu reste dans le temps écouté
    sans la cible (X36 du troisième tour de l'audit de portabilité : le notebook 01 coupait
    une fenêtre entière depuis le début d'un reste plus court, et l'appel voisin y entrait)."""
    rec = recordings_overview(con, cfg).set_index("recording_id")
    point = rec.at[recording_id, "point"]
    labels = current_annotations(con)  # S80 : intervalles négatifs compris
    labels = labels[~labels["label"].isin([*EXCLUDED_LABELS, *POSITIVE_LABELS])]
    labels = labels[labels["recording_id"].map(rec["point"]) == point].copy()
    if min_dur_s is not None:
        labels = labels[labels["dur_s"].astype(float) >= float(min_dur_s) - 1e-6]
    if labels.empty:
        longer = "" if min_dur_s is None else f" d'au moins {float(min_dur_s):g} s"
        raise ValueError(f"aucun négatif annoté{longer} sur le micro {point}")
    labels["path"] = labels["recording_id"].map(rec["path"])
    labels["local"] = labels["recording_id"].map(rec["local"])
    same = labels["recording_id"] == recording_id
    labels["where"] = np.where(same, "même enregistrement", "même micro")
    closeness = np.where(
        same,
        (labels["offset_s"] - offset_s).abs(),
        (labels["local"] - rec.at[recording_id, "local"]).abs().dt.total_seconds(),
    )
    order = np.lexsort((closeness, (~same).to_numpy()))
    columns = ["recording_id", "offset_s", "dur_s", "label", "path", "local", "where"]
    return labels.iloc[order][columns].reset_index(drop=True)


# --- Embeddings et prototypes ------------------------------------------------------------------


def embedding_stocks(cfg: dict) -> list[str]:
    """Stocks d'embeddings présents (dossiers de `paths.embeddings`)."""
    root = config_path(cfg, "embeddings")
    return sorted(p.name for p in root.iterdir() if p.is_dir()) if root.is_dir() else []


def recording_embeddings(
    cfg: dict, encoder_id: str, recording: pd.Series
) -> tuple[pd.DataFrame, np.ndarray]:
    """Fenêtres encodées d'un enregistrement (`recording` : ligne de `recordings_overview`)
    dans le stock `encoder_id`. Seules ses lignes sont lues dans la partition (filtre Parquet) :
    une partition entière ne tiendrait pas toujours en mémoire."""
    store = EmbeddingStore(config_path(cfg, "embeddings"), encoder_id)
    filters = {
        "dataset": str(recording["dataset"]),
        "site": str(recording["site"]),
        "month": month_of(recording["start_utc"]),
    }
    metas, embs = [], []
    for path in store.fragments(filters):
        table = pq.read_table(path, filters=[("recording_id", "=", recording["recording_id"])])
        if not table.num_rows:
            continue
        column = table.column("emb").combine_chunks()
        dim = column.type.list_size
        embs.append(column.flatten().to_numpy(zero_copy_only=False).reshape(-1, dim))
        metas.append(table.drop(["emb"]).to_pandas())
    if not metas:
        return pd.DataFrame(columns=["window_id", "recording_id", "offset_s"]), np.zeros((0, 0))
    meta = pd.concat(metas, ignore_index=True)
    order = np.argsort(meta["offset_s"].to_numpy(), kind="stable")
    return meta.iloc[order].reset_index(drop=True), np.concatenate(embs)[order].astype(np.float32)


def stock_window_s(con: sqlite3.Connection, encoder_id: str, default: float = 3.0) -> float:
    """Durée des fenêtres d'un stock, telle qu'`embed` l'a enregistrée (défaut sinon)."""
    try:
        return float(encoder_params(con, encoder_id.split("@")[0])["window_s"])
    except (ValueError, KeyError):
        return default


def nearest_embedding(
    meta: pd.DataFrame,
    emb: np.ndarray,
    center_s: float,
    window_s: float,
    within: tuple[float, float] | None = None,
) -> tuple[pd.Series, np.ndarray]:
    """La fenêtre du stock dont le centre est le plus proche de `center_s`, et son embedding.

    `within` (début, fin) : l'intervalle d'un négatif annoté, centré sur `center_s` ;
    ValueError si cette fenêtre en sort. La plus proche de son milieu est la seule candidate :
    si aucune n'y tient, aucune ne tient. X36 du troisième tour de l'audit de portabilité,
    reprise après relecture : une fenêtre de stock plus longue que le négatif (perch_v2 : 5 s)
    ou décalée par la grille du stock entendait l'appel voisin."""
    if not len(meta):
        raise ValueError("aucune fenêtre encodée pour cet enregistrement")
    i = int(np.argmin(np.abs(meta["offset_s"].to_numpy(dtype=float) + window_s / 2 - center_s)))
    if within is not None:
        start, end = (float(v) for v in within)
        offset = float(meta["offset_s"].iloc[i])
        if offset < start - 1e-6 or offset + window_s > end + 1e-6:
            raise ValueError(
                f"la fenêtre de {window_s:g} s la plus proche ({offset:g}–{offset + window_s:g} s)"
                f" sort du négatif {start:g}–{end:g} s : elle entendrait le son voisin"
            )
    return meta.iloc[i], emb[i]


def compare_embeddings(e_pos: np.ndarray, e_neg: np.ndarray) -> dict:
    """Une fenêtre et un négatif annoté : cosinus, normes, différence des embeddings
    normalisés — le prototype différentiel d'une seule paire (w = ê₊ − ê₋)."""
    pos, neg = l2_normalize(e_pos)[0], l2_normalize(e_neg)[0]
    return {
        "cosine": float(pos @ neg),
        "norm_pos": float(np.linalg.norm(e_pos)),
        "norm_neg": float(np.linalg.norm(e_neg)),
        "difference": pos - neg,
    }


def corpus_prototypes(
    con: sqlite3.Connection, cfg: dict, encoder_id: str, target: str | None = None
) -> dict:
    """Prototypes appris sur tout le stock, comme la tête `prototype` : différentiel
    (w = μ₊ − μ₋ sur embeddings normalisés, b au milieu) et simple (μ₊), sur les labels du
    benchmark (jeu gelé exclu), pour la cible `target` contre les autres (`select_target`,
    comme `service._train_target`). `target` : la seule cible du détecteur par défaut ;
    ValueError s'il en a plusieurs et qu'aucune n'est dite (X28 du troisième tour de l'audit
    de portabilité : avant, μ₊ réunissait les fenêtres de toutes les cibles)."""
    data, X = embedded_training_set(
        con,
        EmbeddingStore(config_path(cfg, "embeddings"), encoder_id),
        stock_window_s(con, encoder_id),
        exclude_recordings=frozen_recordings(cfg),
        gap_radius_s=gap_radius_of(cfg),
    )
    data, X = select_target(data, resolve_target(target), np.asarray(X))
    y = data["y"].to_numpy()
    X = np.asarray(X, dtype=np.float32)
    w, b = differential_prototype(X[y == 1], X[y == 0])
    mu_pos = l2_normalize(X[y == 1]).mean(axis=0)
    mu_neg = l2_normalize(X[y == 0]).mean(axis=0)
    return {
        "w": w,
        "b": b,
        "mu_pos": mu_pos,
        "mu_neg": mu_neg,
        "n_pos": int((y == 1).sum()),
        "n_neg": int((y == 0).sum()),
        "cosine_centroids": float(l2_normalize(mu_pos)[0] @ l2_normalize(mu_neg)[0]),
    }


def prototype_scores(X: np.ndarray, prototypes: dict) -> pd.DataFrame:
    """Scores des prototypes : différentiel (ê·w + b, seuil 0) et simple (cosinus à μ₊)."""
    E = l2_normalize(np.asarray(X, dtype=np.float32))
    return pd.DataFrame(
        {
            "differential": E @ prototypes["w"] + prototypes["b"],
            "simple": E @ l2_normalize(prototypes["mu_pos"])[0],
        }
    )
