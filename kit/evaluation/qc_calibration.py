"""Calibration du contrôle qualité sur les fenêtres étiquetées (§3, indices acoustiques).

Les seuils de `qc` dans la config sont provisoires. Un drapeau audio a une conséquence :
un enregistrement « son étouffé » ou « silencieux » n'est jamais encodé
(`embed.select_recordings`), donc jamais scoré. Un seuil trop large ferait disparaître des
enregistrements où A. blanci chante, sans que personne le voie.

La calibration calcule les indices de chaque enregistrement étiqueté (et de chaque fenêtre
étiquetée), les range par groupe — cible du drapeau (`artefact_muffled`, `rain` ou mention
de pluie) ; à protéger (A. blanci) ; autres — et propose pour chaque drapeau le seuil qui
signale le plus de cibles sans signaler aucun enregistrement à A. blanci. Elle n'écrit
rien dans la config : le seuil proposé se reporte à la main dans le `local.yaml` du détecteur.
"""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Mapping
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import soundfile as sf

from kit.core.audio import MissingTrack, pick_channel
from kit.core.db import window_id_for
from kit.core.locate import stored_file
from kit.embedding.channels import track_value
from kit.embedding.grid import window_grid
from kit.inputs.dataset import EXCLUDED_LABELS, interval_labels, load_spans, recording_durations
from kit.inputs.labels import POSITIVE_LABELS
from kit.inputs.qc import (
    MUFFLED_HF_HZ,
    cusum_settings,
    muffled_cusum,
    muffled_hf_hz,
    qc_flags,
    qc_indices,
)

# Colonnes du contexte d'un enregistrement (série de son micro) et des indices de ses pistes 0
# et 1 (S62 : la règle du son étouffé juge les deux).
CONTEXT = ("dataset", "site", "mic_id", "start_utc")
TRACK_COLUMNS = ("r0_hf_ratio", "r0_rms_dbfs", "r1_hf_ratio", "r1_rms_dbfs")
# f_e de l'enregistrement : sous 2 × `qc.muffled_hf_hz`, le son étouffé ne se juge pas (S82).
RATE_COLUMN = "r_sr"

# Groupe des fenêtres où chante l'espèce cible (enregistrements « à protéger »).
SPECIES_GROUP = "cible"

# (drapeau, indice, sens) : le drapeau se lève quand l'indice est sous (« below ») ou
# au-dessus (« above ») du seuil. Clé de config du seuil.
FLAGS = {
    "muffled": ("hf_ratio", "below", "muffled_hf_ratio"),
    "silent": ("rms_dbfs", "below", "silent_dbfs"),
}


def _group(label: pd.Series, tags: pd.Series) -> np.ndarray:
    return np.select(
        [
            label.isin(["artefact_muffled", "artefact_in_bag"]),
            (label == "rain") | tags.map(lambda t: "rain" in t),
            label.isin(POSITIVE_LABELS),
        ],
        ["muffled", "rain", SPECIES_GROUP],
        default="other",
    )


def labelled_windows(con: sqlite3.Connection) -> pd.DataFrame:
    """Dernier label de chaque fenêtre, avec ses conditions et le chemin de l'enregistrement ;
    plus les fenêtres couvertes par un extrait écouté (annotation par intervalles, `spans`),
    étiquetées comme `interval_labels` le fait pour l'entraînement, sur la grille w3 découpée
    dans les extraits (la table `windows` n'en a pas besoin). Un label de fenêtre prime sur celui
    de l'extrait quand ils s'accordent ; en désaccord (positif / négatif), la fenêtre est
    écartée, comme `_merge_labelled`.

    `attrs["series"]` : indices déjà rangés par le contrôle audio pour tous les enregistrements
    (voisins compris), dont la carte CUSUM de `muffled` a besoin."""
    cols = "r.path, r.dataset, r.site, r.mic_id, r.start_utc"
    df = pd.read_sql_query(
        f"""SELECT l.window_id, l.label, l.conditions, w.recording_id, w.offset_s, w.dur_s,
                  {cols}
           FROM labels l JOIN windows w USING (window_id) JOIN recordings r USING (recording_id)
           WHERE l.label_id IN (SELECT MAX(label_id) FROM labels GROUP BY window_id)""",
        con,
    )
    tags = df["conditions"].map(lambda c: set(json.loads(c).get("tags", [])) if c else set())
    df["group"] = _group(df["label"], tags)
    df = df.drop(columns="conditions")
    spans, intervals = load_spans(con)
    if not spans.empty:
        grid = _span_grid(con)
        found = interval_labels(spans, intervals, grid, durations=recording_durations(con))
        # Même règle que `_merge_labelled` : une fenêtre que son label et un intervalle étiquettent
        # en désaccord (positive / négative) est écartée ; d'accord, le label de fenêtre prime.
        own_y = df.set_index("window_id")["label"].isin(POSITIVE_LABELS)
        own_y = own_y[~own_y.index.duplicated()]
        certain = ~found["label"].isin(EXCLUDED_LABELS)
        clash = (
            found["window_id"].isin(df.loc[~df["label"].isin(EXCLUDED_LABELS), "window_id"])
            & certain
            & (found["y"].to_numpy() != found["window_id"].map(own_y).fillna(False).to_numpy())
        )
        df = df[~df["window_id"].isin(found.loc[clash, "window_id"])]
        found = found[~found["window_id"].isin(df["window_id"]) & ~clash]
        if len(found):
            found = found[["window_id", "label"]].merge(grid, on="window_id", how="left")
            found["group"] = _group(found["label"], pd.Series([set()] * len(found)))
            df = pd.concat([df, found], ignore_index=True)
    df.attrs["series"] = _stored_indices(con)
    return df


def _span_grid(con: sqlite3.Connection, window_s: float = 3.0, hop_s: float = 1.5) -> pd.DataFrame:
    """Grille des fenêtres (w3 par défaut, comme `estimate_prevalence`) des enregistrements
    qui ont un extrait écouté. Elle ne dépend pas de la table `windows`, que `append_span`
    ne remplit pas : un enregistrement écouté mais jamais encodé y compte aussi."""
    recordings = pd.read_sql_query(
        """SELECT r.recording_id, r.path, r.dataset, r.site, r.mic_id, r.start_utc,
                  r.duration_s, MAX(s.end_s) AS last_end_s
           FROM recordings r JOIN spans s USING (recording_id) GROUP BY r.recording_id""",
        con,
    )
    rows = [
        (window_id_for(r.recording_id, offset, dur), r.recording_id, offset, dur, r.path,
         r.dataset, r.site, r.mic_id, r.start_utc)
        for r in recordings.itertuples()
        for offset, dur in window_grid(r.duration_s or r.last_end_s, window_s, hop_s)
    ]  # fmt: skip
    return pd.DataFrame(
        rows,
        columns=["window_id", "recording_id", "offset_s", "dur_s", "path", "dataset", "site",
                 "mic_id", "start_utc"],
    )  # fmt: skip


def _stored_indices(con: sqlite3.Connection) -> pd.DataFrame:
    """Indices du contrôle audio rangés avec chaque enregistrement (`recordings.qc_flags`), et
    sa f_e (`r_sr` : celle des indices, sinon `recordings.sample_rate`, S82)."""
    rows = []
    for rid, dataset, site, mic, start, qc, rate in con.execute(
        "SELECT recording_id, dataset, site, mic_id, start_utc, qc_flags, sample_rate "
        "FROM recordings"
    ):
        flags = json.loads(qc) if qc else {}
        idx, idx_1 = flags.get("indices"), flags.get("indices_1") or {}
        if idx:
            rows.append(
                (rid, dataset, site, mic, start, idx.get("hf_ratio"), idx.get("rms_dbfs"),
                 idx_1.get("hf_ratio", np.nan), idx_1.get("rms_dbfs", np.nan),
                 idx.get("sr") or rate or np.nan)
            )  # fmt: skip
    return pd.DataFrame(rows, columns=["recording_id", *CONTEXT, *TRACK_COLUMNS, RATE_COLUMN])


def hf_measurable_mask(rates: pd.Series, thresholds: Mapping[str, Any]) -> pd.Series:
    """Par enregistrement, le son étouffé se juge-t-il ? Règle de `qc.hf_measurable` (S82) :
    non quand la moitié de la f_e ne dépasse pas `qc.muffled_hf_hz` ; f_e inconnue : oui."""
    rate = pd.to_numeric(rates, errors="coerce")
    return rate.isna() | (rate <= 0) | (rate / 2 > muffled_hf_hz(dict(thresholds)))


def calibration_indices(
    windows: pd.DataFrame,
    raw_root: Path,
    channel: int | str = 0,
    tracks: Mapping[str, Any] | None = None,
    hf_hz: float = MUFFLED_HF_HZ,
    renamed: dict[str, str] | None = None,
) -> pd.DataFrame:
    """Indices QC de chaque fenêtre (`w_*`, sur la piste lue de son enregistrement : `tracks`,
    `channels.recording_tracks`, à défaut `channel`) et de son enregistrement entier, piste par
    piste comme le contrôle audio (S62 de l'audit de portabilité) : `r0_*` (piste 0), `r1_*`
    (piste 1, vide pour un mono), et `r_*`, ce que la règle du drapeau juge : `r_rms_dbfs` la
    piste la plus forte (`silent` : toutes les pistes muettes), `r_hf_ratio` la plus aiguë des
    pistes 0 et 1 (`muffled` : les deux étouffées), `r_sr` sa f_e (S82). Coupure du son
    étouffé : `hf_hz` (`qc.muffled_hf_hz`, F61).

    Chaque enregistrement est lu une fois, en entier (lecture seule), sous son nom ou celui de
    `renamed` (`audio.renamed`, `locate.stored_file`, X50). Ceux qui n'ont pas pu être lus sont
    sautés, leurs chemins rangés dans `attrs["unread"]`.
    """
    unread: list[str] = []
    tracks = {} if tracks is None else tracks
    rows = []
    for path, group in windows.groupby("path"):
        try:
            file = stored_file(raw_root, path, renamed)
            wav, sr = sf.read(file, dtype="float32", always_2d=True)
        except Exception:  # absent ou illisible : compté, dit par `kit … qc-calibrate`
            unread.append(str(path))
            continue
        rid = group["recording_id"].iloc[0] if "recording_id" in group else None
        try:
            x = pick_channel(wav, track_value(tracks.get(rid, channel)))
        except MissingTrack:
            x = wav[:, 0]
        each = [qc_indices(wav[:, k], sr, hf_hz) for k in range(wav.shape[1])]
        whole = {f"r0_{k}": v for k, v in each[0].items()}
        second = each[1] if len(each) > 1 else {}
        whole |= {f"r1_{k}": second.get(k, np.nan) for k in each[0]}
        whole["r_rms_dbfs"] = max(i["rms_dbfs"] for i in each)
        whole["r_hf_ratio"] = max(i["hf_ratio"] for i in each[:2])
        whole[RATE_COLUMN] = float(sr)
        for _, row in group.iterrows():
            start = round(row["offset_s"] * sr)
            cut = x[start : start + round(row["dur_s"] * sr)]
            part = {f"w_{k}": v for k, v in qc_indices(cut, sr, hf_hz).items()} if len(cut) else {}
            rows.append({**row.to_dict(), **whole, **part})
    out = pd.DataFrame(rows)
    out.attrs["series"] = windows.attrs.get("series")
    out.attrs["unread"] = unread
    return out


def _suggest(targets: np.ndarray, protected: np.ndarray, direction: str) -> tuple[float, str]:
    """Seuil qui lève le drapeau sur le plus de cibles sans toucher aucun protégé."""
    if not len(targets):
        return float("nan"), "aucune cible étiquetée"
    if not len(protected):
        return float("nan"), "aucun enregistrement à protéger"
    if direction == "below":
        lo, hi = float(np.max(targets)), float(np.min(protected))
        if lo < hi:
            return (lo + hi) / 2, "séparation nette : milieu entre cibles et positifs"
        return hi, "chevauchement : juste sous le positif le plus bas"
    lo, hi = float(np.max(protected)), float(np.min(targets))
    if lo < hi:
        return (lo + hi) / 2, "séparation nette : milieu entre positifs et cibles"
    return lo, "chevauchement : juste au-dessus du positif le plus haut"


def _raised(values: pd.Series, threshold: float, direction: str) -> int:
    """Nombre de valeurs qui lèvent le drapeau à ce seuil (0 si le seuil est indéfini)."""
    if not np.isfinite(threshold):
        return 0
    return int((values < threshold).sum() if direction == "below" else (values > threshold).sum())


def bagged_recordings(indices: pd.DataFrame, thresholds: dict[str, Any]) -> set[str]:
    """Enregistrements que le drapeau `muffled` retient vraiment au réglage actuel, par la règle
    d'`apply_audio_flags` (S62) : pistes 0 **et** 1 retenues chacune par la carte CUSUM de la
    série de son micro (`muffled_cusum`, hors pistes muettes) ; un mono n'a que la piste 0, qui
    vaut pour les deux. Les voisins viennent de `indices.attrs["series"]` quand il existe (piste
    par piste) ; sans lui, la carte se réduit aux enregistrements présents, et à un seuil par
    enregistrement et par piste s'ils n'ont ni micro ni date. Un enregistrement dont la f_e
    est trop basse pour juger le son étouffé (`r_sr`, `hf_measurable_mask`, S82) n'est jamais
    retenu et sort de la série, comme pour `apply_audio_flags`."""
    one = indices.groupby("recording_id").first()
    if "r0_hf_ratio" not in one:  # indices d'une seule piste (tableau d'avant) : la piste 0
        one["r0_hf_ratio"], one["r0_rms_dbfs"] = one["r_hf_ratio"], one["r_rms_dbfs"]
    for column in (*TRACK_COLUMNS, RATE_COLUMN):
        if column not in one:
            one[column] = np.nan
    mono = one["r1_hf_ratio"].isna() & one["r1_rms_dbfs"].isna()
    context = [c for c in CONTEXT if c in one]
    if len(context) < 4:  # pas de micro ni d'heure : pas de suite à juger
        kept = []
        measurable = hf_measurable_mask(one[RATE_COLUMN], thresholds)
        for track in ("r0", "r1"):
            hf, rms = one[f"{track}_hf_ratio"], one[f"{track}_rms_dbfs"]
            kept.append((rms >= thresholds["silent_dbfs"]) & (hf < thresholds["muffled_hf_ratio"]))
        return set(one.index[kept[0] & (kept[1] | mono) & measurable])
    series = one.reset_index()[["recording_id", *context, *TRACK_COLUMNS, RATE_COLUMN]]
    stored = indices.attrs.get("series")
    if stored is not None and len(stored):
        stored = stored.reindex(columns=["recording_id", *CONTEXT, *TRACK_COLUMNS, RATE_COLUMN])
        series = pd.concat([series, stored[~stored["recording_id"].isin(series["recording_id"])]])
    measurable = hf_measurable_mask(series[RATE_COLUMN], thresholds)
    mono_ids = set(one.index[mono])
    retained = []
    for track in ("r0", "r1"):
        loud = (series[f"{track}_rms_dbfs"] >= thresholds["silent_dbfs"]) & measurable
        retained.append(
            muffled_cusum(
                series.assign(hf_ratio=series[f"{track}_hf_ratio"].where(loud)),
                **cusum_settings(thresholds),
            )
        )
    return {rid for rid in retained[0] if rid in retained[1] or rid in mono_ids}


def _flagged_now(
    values: pd.Series, threshold: float, direction: str, flag: str, bagged: set[str]
) -> int:
    """Enregistrements signalés aux seuils actuels : `muffled` suit la carte CUSUM."""
    if flag == "muffled":
        return int(values.index.isin(bagged).sum())
    return _raised(values, threshold, direction)


def _flagged_suggested(
    targets: pd.Series,
    suggestion: float,
    direction: str,
    flag: str,
    indices: pd.DataFrame,
    thresholds: dict[str, Any],
    key: str,
) -> int:
    """Cibles signalées au seuil proposé, par la même règle que « aux seuils actuels » :
    pour `muffled`, la carte CUSUM avec le seuil proposé comme référence."""
    if flag != "muffled":
        return _raised(targets, suggestion, direction)
    if not np.isfinite(suggestion):
        return 0
    bagged = bagged_recordings(indices, thresholds | {key: suggestion})
    return _flagged_now(targets, suggestion, direction, flag, bagged)


def suggest_thresholds(indices: pd.DataFrame, thresholds: dict[str, Any]) -> pd.DataFrame:
    """Par drapeau : effet du seuil actuel et seuil proposé, au niveau de l'enregistrement
    (celui où le drapeau décide de l'encodage). Un enregistrement est « à protéger » s'il
    contient au moins une fenêtre A. blanci ; « cible » s'il contient une fenêtre du drapeau.
    Pour `muffled`, seuls comptent les enregistrements dont la f_e permet d'en juger
    (`hf_measurable_mask`, S82) : un `hf_ratio` ≈ 0 par construction ne doit pas tirer le seuil
    proposé."""
    recordings = indices.groupby("recording_id").agg(
        groups=("group", lambda g: set(g)), **{c: (c, "first") for c in indices if c[:2] == "r_"}
    )
    rows = []
    bagged = bagged_recordings(indices, thresholds)
    has_blanci = recordings["groups"].map(lambda g: SPECIES_GROUP in g)
    rates = recordings.get(RATE_COLUMN, pd.Series(np.nan, index=recordings.index))
    measurable = hf_measurable_mask(rates, thresholds)
    for flag, (index, direction, key) in FLAGS.items():
        column = f"r_{index}"
        judged = measurable if flag == "muffled" else pd.Series(True, index=recordings.index)
        protected = recordings.loc[has_blanci & judged, column]
        if flag == "muffled":
            is_target = recordings["groups"].map(lambda g, f=flag: f in g)
            # Une cible qui contient aussi du chant reste à protéger.
            targets = recordings.loc[is_target & ~has_blanci & judged, column]
        else:
            targets = pd.Series(dtype=float)
        current = float(thresholds[key])
        suggestion, why = _suggest(targets.to_numpy(), protected.to_numpy(), direction)
        rows.append(
            {
                "flag": flag,
                "index": index,
                "direction": "sous" if direction == "below" else "au-dessus",
                "config_key": key,
                "current": current,
                "targets": len(targets),
                "targets_flagged_now": _flagged_now(targets, current, direction, flag, bagged),
                "species_recordings": len(protected),
                "species_flagged_now": _flagged_now(protected, current, direction, flag, bagged),
                "suggested": suggestion,
                "targets_flagged_suggested": _flagged_suggested(
                    targets, suggestion, direction, flag, indices, thresholds, key
                ),
                "reason": why,
            }
        )
    return pd.DataFrame(rows)


def current_flags(indices: pd.DataFrame, thresholds: dict[str, Any]) -> pd.DataFrame:
    """Drapeaux que lèveraient les seuils actuels, enregistrement par enregistrement."""
    rows = []
    bagged = bagged_recordings(indices, thresholds)
    for rid, group in indices.groupby("recording_id"):
        values = {k[2:]: v for k, v in group.iloc[0].items() if k.startswith("r_")}
        flags = qc_flags(values, thresholds)
        rows.append(
            {
                "recording_id": rid,
                "groups": ",".join(sorted(set(group["group"]))),
                "silent": flags["silent"],
                "muffled": rid in bagged,
            }
        )
    return pd.DataFrame(rows)
