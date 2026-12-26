"""Calibration du contrôle qualité sur les fenêtres étiquetées (§3, indices acoustiques).

Les seuils de `qc` dans la config sont provisoires. Un drapeau audio a une conséquence :
un enregistrement « son étouffé » ou « silencieux » n'est jamais encodé
(`embed.select_recordings`), donc jamais scoré. Un seuil trop large ferait disparaître des
enregistrements où A. blanci chante, sans que personne le voie.

La calibration calcule les indices de chaque enregistrement étiqueté (et de chaque fenêtre
étiquetée), les range par groupe — cible du drapeau (`artefact_muffled`, `rain` ou mention
de pluie) ; à protéger (A. blanci) ; autres — et propose pour chaque drapeau le seuil qui
signale le plus de cibles en restant sous l'indice de chaque enregistrement à A. blanci. Le son
étouffé se juge ensuite par suites d'enregistrements (carte CUSUM) : au seuil proposé, une suite
peut encore retenir un enregistrement à A. blanci. `species_flagged_suggested` les compte ; au-delà
de 0, choisir le réglage avec `--grille`. Rien n'est écrit dans la config : le seuil proposé se
reporte à la main dans le `local.yaml` du détecteur.

Le son étouffé a trois réglages : `muffled_grid` essaie la référence et le seuil de la carte CUSUM,
`cutoff_table` la coupure du rapport, jugés sur les écoutes du détecteur (F61 de l'audit de
portabilité ; `kit … qc-calibrate --grille`).
"""

from __future__ import annotations

import json
import re
import sqlite3
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import soundfile as sf

from kit.core.audio import MissingTrack, pick_channel
from kit.core.db import window_id_for
from kit.core.locate import RecordingFinder
from kit.embedding.channels import DEFAULT_QC, track_value
from kit.embedding.grid import window_grid
from kit.inputs.dataset import EXCLUDED_LABELS, interval_labels, load_spans, recording_durations
from kit.inputs.labels import POSITIVE_LABELS
from kit.inputs.qc import (
    HF_FLOOR,
    MUFFLED_HF_HZ,
    cusum_settings,
    hf_ratios,
    muffled_cusum,
    muffled_hf_hz,
    qc_flags,
    qc_indices,
    track_values,
)

# Colonnes du contexte d'un enregistrement (série de son micro) et des indices de ses pistes 0
# et 1 (S62 : la règle du son étouffé les juge toutes ; `r2_*`, `r3_*`… au-delà de deux pistes).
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

# Grille de `--grille` : multiples de la référence et de la coupure réglées, seuils h essayés en
# plus de celui du détecteur (mêmes étendues que la calibration de Blanci du 19/11/2026).
REFERENCE_FACTORS = (0.5, 1.0, 1.5, 2.0)
CUSUM_H = (2.0, 3.0, 4.0, 5.0)
CUTOFF_FACTORS = (0.25, 0.5, 1.0, 2.0)


def _group(label: pd.Series, tags: pd.Series) -> np.ndarray:
    """Groupe de chaque fenêtre. L'espèce passe avant la pluie : un chant entendu sous la pluie
    reste à protéger."""
    return np.select(
        [
            label.isin(["artefact_muffled", "artefact_in_bag"]),
            label.isin(POSITIVE_LABELS),
            (label == "rain") | tags.map(lambda t: "rain" in t),
        ],
        ["muffled", SPECIES_GROUP, "rain"],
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
    base = ["recording_id", *CONTEXT, *TRACK_COLUMNS, RATE_COLUMN]
    rows = []
    for rid, dataset, site, mic, start, qc, rate, channels in con.execute(
        "SELECT recording_id, dataset, site, mic_id, start_utc, qc_flags, sample_rate, channels "
        "FROM recordings"
    ):
        flags = json.loads(qc) if qc else {}
        idx = flags.get("indices")
        if not idx:
            continue
        row = {"recording_id": rid, "dataset": dataset, "site": site, "mic_id": mic,
               "start_utc": start, RATE_COLUMN: idx.get("sr") or rate or np.nan}  # fmt: skip
        each = {0: idx} | track_values(flags)
        if channels == 1:  # une seule piste : la 1 est la 0, comme `apply_audio_flags`
            each[1] = idx
        for k, values in each.items():
            row[f"r{k}_hf_ratio"] = values.get("hf_ratio", np.nan)
            row[f"r{k}_rms_dbfs"] = values.get("rms_dbfs", np.nan)
        rows.append(row)
    out = pd.DataFrame(rows, columns=None if rows else base)
    return out.reindex(columns=[*base, *(c for c in out if c not in base)])


def _track_numbers(columns: Iterable[str]) -> list[int]:
    """Pistes d'un tableau d'indices, d'après ses colonnes `r<k>_hf_ratio`."""
    found = (re.fullmatch(r"r(\d+)_hf_ratio", str(c)) for c in columns)
    return sorted({int(m.group(1)) for m in found if m})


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
    cutoffs: Iterable[float] = (),
    known: Mapping[str, tuple[Any, Any]] | None = None,
    silent_dbfs: float = DEFAULT_QC["silent_dbfs"],
) -> pd.DataFrame:
    """Indices QC de chaque fenêtre (`w_*`, sur la piste lue de son enregistrement : `tracks`,
    `channels.recording_tracks`, à défaut `channel`) et de son enregistrement entier, piste par
    piste comme le contrôle audio (S62 de l'audit de portabilité) : `r0_*` (piste 0), `r1_*`
    (piste 1, vide pour un mono), `r2_*`… au-delà, et `r_*`, ce que la règle du drapeau juge :
    `r_rms_dbfs` la piste la plus forte (`silent` : toutes les pistes muettes), `r_hf_ratio` la
    plus aiguë (`muffled` : toutes étouffées ; hors pistes muettes, sous `silent_dbfs`, dont le
    souffle est aigu, sauf si toutes le sont), `r_sr` sa f_e (S82). Coupure du son étouffé :
    `hf_hz` (`qc.muffled_hf_hz`, F61). `cutoffs` : autres coupures essayées, une colonne
    `hf_<Hz>` chacune, le rapport de la piste la plus aiguë (`cutoff_table`).

    Chaque enregistrement est lu une fois, en entier (lecture seule), cherché comme l'encodage
    le trouve (`locate.RecordingFinder`, X50) : dossiers renommés (`renamed`, `audio.renamed`),
    puis autres disques branchés si `known` (`locate.inventory_audio`) donne sa f_e et sa durée.
    Ceux qui n'ont pas pu être lus sont sautés, leurs chemins rangés dans `attrs["unread"]` ;
    `attrs["outside_raw"]` : nombre de fichiers lus sur un autre disque que `raw_root`.
    """
    find = RecordingFinder(raw_root, renamed, known)
    unread: list[str] = []
    tracks = {} if tracks is None else tracks
    cutoffs = [float(hz) for hz in cutoffs]
    rows = []
    for path, group in windows.groupby("path"):
        try:
            wav, sr = sf.read(find(path), dtype="float32", always_2d=True)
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
        for t, values in enumerate(each[2:], 2):
            whole |= {f"r{t}_{k}": v for k, v in values.items()}
        whole["r_rms_dbfs"] = max(i["rms_dbfs"] for i in each)
        # une entrée sans micro ne dit rien du son étouffé, comme pour `bagged_recordings`
        heard = [k for k, i in enumerate(each) if i["rms_dbfs"] >= silent_dbfs]
        heard = heard or list(range(len(each)))
        whole["r_hf_ratio"] = max(each[k]["hf_ratio"] for k in heard)
        whole[RATE_COLUMN] = float(sr)
        if cutoffs:
            ratios = np.array([hf_ratios(wav[:, k], sr, cutoffs) for k in heard])
            whole |= {f"hf_{hz:g}": v for hz, v in zip(cutoffs, ratios.max(axis=0), strict=True)}
        for _, row in group.iterrows():
            start = round(row["offset_s"] * sr)
            cut = x[start : start + round(row["dur_s"] * sr)]
            part = {f"w_{k}": v for k, v in qc_indices(cut, sr, hf_hz).items()} if len(cut) else {}
            rows.append({**row.to_dict(), **whole, **part})
    out = pd.DataFrame(rows)
    out.attrs["series"] = windows.attrs.get("series")
    out.attrs["unread"] = unread
    out.attrs["outside_raw"] = find.outside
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
    d'`apply_audio_flags` (S62) : toutes ses pistes, hors pistes muettes, retenues chacune par la
    carte CUSUM de la série de son micro (`muffled_cusum`), et au moins une ; un mono n'a que la
    piste 0, qui vaut pour les deux. Les voisins viennent de `indices.attrs["series"]` quand il
    existe (piste par piste), et l'ensemble rendu compte ceux qui sont retenus ; sans lui, la
    carte se réduit aux enregistrements présents, et à un seuil par enregistrement et par piste
    s'ils n'ont ni micro ni date. Un enregistrement dont la f_e est trop basse pour juger le son
    étouffé (`r_sr`, `hf_measurable_mask`, S82) n'est jamais retenu et sort de la série, comme
    pour `apply_audio_flags`."""
    one = indices.groupby("recording_id").first()
    if "r0_hf_ratio" not in one:  # indices d'une seule piste (tableau d'avant) : la piste 0
        one["r0_hf_ratio"], one["r0_rms_dbfs"] = one["r_hf_ratio"], one["r_rms_dbfs"]
    for column in (*TRACK_COLUMNS, RATE_COLUMN):
        if column not in one:
            one[column] = np.nan
    mono = one["r1_hf_ratio"].isna() & one["r1_rms_dbfs"].isna()
    context = [c for c in CONTEXT if c in one]
    if len(context) < 4:  # pas de micro ni d'heure : pas de suite à juger
        kept = hf_measurable_mask(one[RATE_COLUMN], thresholds)
        some = pd.Series(False, index=one.index)
        for track in _track_numbers(one):
            hf, rms = one[f"r{track}_hf_ratio"], one[f"r{track}_rms_dbfs"]
            low = (rms >= thresholds["silent_dbfs"]) & (hf < thresholds["muffled_hf_ratio"])
            mute = rms < thresholds["silent_dbfs"]
            kept &= low | mute | (mono if track == 1 else rms.isna() & (track > 1))
            some |= low
        return set(one.index[kept & some])
    tracks = [c for k in _track_numbers(one) for c in (f"r{k}_hf_ratio", f"r{k}_rms_dbfs")]
    series = one.reset_index()[["recording_id", *context, *tracks, RATE_COLUMN]]
    stored = indices.attrs.get("series")
    if stored is not None and len(stored):
        series = pd.concat([series, stored[~stored["recording_id"].isin(series["recording_id"])]])
    measurable = hf_measurable_mask(series[RATE_COLUMN], thresholds)
    mono_ids = set(one.index[mono])
    retained = pd.Series(True, index=series["recording_id"].to_numpy())
    some = pd.Series(False, index=retained.index)
    for track in _track_numbers(series):
        rms = series[f"r{track}_rms_dbfs"]
        loud = (rms >= thresholds["silent_dbfs"]) & measurable
        found = muffled_cusum(
            series.assign(hf_ratio=series[f"r{track}_hf_ratio"].where(loud)),
            **cusum_settings(thresholds),
        )
        # piste que ce fichier n'a pas : un mono n'est jugé que sur la 0
        absent = series["recording_id"].isin(mono_ids) if track == 1 else rms.isna() & (track > 1)
        mute = rms < thresholds["silent_dbfs"]
        retained &= retained.index.isin(found) | (absent | mute).to_numpy()
        some |= retained.index.isin(found)
    return set(retained.index[retained & some])


def _flagged_now(
    values: pd.Series, threshold: float, direction: str, flag: str, bagged: set[str]
) -> int:
    """Enregistrements signalés aux seuils actuels : `muffled` suit la carte CUSUM."""
    if flag == "muffled":
        return int(values.index.isin(bagged).sum())
    return _raised(values, threshold, direction)


def _flagged_suggested(
    targets: pd.Series,
    protected: pd.Series,
    suggestion: float,
    direction: str,
    flag: str,
    indices: pd.DataFrame,
    thresholds: dict[str, Any],
    key: str,
) -> tuple[int, int]:
    """(cibles, enregistrements à protéger) signalés au seuil proposé, par la même règle que « aux
    seuils actuels » : pour `muffled`, la carte CUSUM avec le seuil proposé comme référence."""
    bagged: set[str] = set()
    if flag == "muffled" and np.isfinite(suggestion):
        bagged = bagged_recordings(indices, thresholds | {key: suggestion})
    return (
        _flagged_now(targets, suggestion, direction, flag, bagged),
        _flagged_now(protected, suggestion, direction, flag, bagged),
    )


def _judged(
    indices: pd.DataFrame, thresholds: dict[str, Any]
) -> tuple[pd.DataFrame, pd.Series, pd.Series]:
    """Un enregistrement écouté par ligne, et à quoi il sert pour le son étouffé : (table,
    cible du drapeau, à protéger). Une cible qui contient aussi du chant reste à protéger."""
    one = indices.groupby("recording_id").first()
    groups = indices.groupby("recording_id")["group"].agg(set)
    sings = groups.map(lambda g: SPECIES_GROUP in g).astype(bool)
    target = groups.map(lambda g: "muffled" in g).astype(bool) & ~sings
    return one, target, sings


def muffled_grid(
    indices: pd.DataFrame,
    thresholds: dict[str, Any],
    references: Iterable[float] | None = None,
    hs: Iterable[float] | None = None,
) -> pd.DataFrame:
    """Grille (référence, h) de la carte CUSUM du son étouffé, jugée sur les écoutes du détecteur
    (F61 : 0,05 et 4 sont calibrés sur les Song Meter de l'ONF). Une ligne par réglage, avec la
    règle même du drapeau (`bagged_recordings`) : `targets_flagged` sur `targets` (étouffés à
    l'oreille : à retenir), `species_flagged` sur `species_recordings` (une cible y chante : à ne
    pas retenir), `others_flagged` sur `others` (écoutés, ni l'un ni l'autre), et `corpus_flagged`
    sur `corpus` (tous les enregistrements mesurés : ce que le réglage écarterait). `current` : le
    réglage du détecteur. `best` : parmi ceux qui ne retiennent aucun enregistrement à cible et au
    moins un étouffé, le plus d'étouffés, puis le moins d'autres, puis le moins de corpus ; à
    égalité le réglage actuel, sinon le premier. Aucun `best` sans étouffé écouté.

    Limites : réglage choisi et jugé sur les mêmes écoutes, donc optimiste ; à la coupure
    actuelle seulement (les voisins d'une série n'ont d'indices qu'à elle, `cutoff_table`)."""
    now = cusum_settings(thresholds)
    refs = references or [now["ref_ratio"] * f for f in REFERENCE_FACTORS]
    hs = hs or CUSUM_H
    one, target, sings = _judged(indices, thresholds)
    measurable = hf_measurable_mask(one.get(RATE_COLUMN, pd.Series(np.nan, one.index)), thresholds)
    parts = {"targets": target, "species_recordings": sings, "others": ~target & ~sings}
    parts = {k: set(one.index[mask & measurable]) for k, mask in parts.items()}
    stored = indices.attrs.get("series")
    corpus = set(one.index) | (set() if stored is None else set(stored["recording_id"]))
    names = {"targets": "targets_flagged", "species_recordings": "species_flagged",
             "others": "others_flagged"}  # fmt: skip
    rows = []
    pairs = {(round(float(r), 6), float(h)) for r in refs for h in hs}
    for ref, h in sorted(pairs | {(now["ref_ratio"], now["h"])}):
        tried = thresholds | {"muffled_hf_ratio": ref, "muffled_cusum_h": h}
        bagged = bagged_recordings(indices, tried)
        row: dict[str, Any] = {"ref_ratio": ref, "h": h}
        row["current"] = (ref, h) == (now["ref_ratio"], now["h"])
        for part, ids in parts.items():
            row |= {part: len(ids), names[part]: len(ids & bagged)}
        rows.append(row | {"corpus": len(corpus), "corpus_flagged": len(bagged)})
    out = pd.DataFrame(rows)
    usable = out[(out["species_flagged"] == 0) & (out["targets_flagged"] > 0)]
    ranked = usable.sort_values(
        ["targets_flagged", "others_flagged", "corpus_flagged", "current"],
        ascending=[False, True, True, False],
        kind="stable",
    )
    out["best"] = out.index.isin(ranked.index[:1])
    return out


def default_cutoffs(thresholds: Mapping[str, Any]) -> list[float]:
    """Coupures essayées par `--grille` : multiples de celle du détecteur (`CUTOFF_FACTORS`)."""
    return [muffled_hf_hz(dict(thresholds)) * f for f in CUTOFF_FACTORS]


def cutoff_table(
    indices: pd.DataFrame, thresholds: dict[str, Any], cutoffs: Iterable[float]
) -> pd.DataFrame:
    """Ce que vaut chaque coupure du rapport « étouffé » (`qc.muffled_hf_hz`, F61) pour séparer,
    enregistrement par enregistrement, les étouffés à l'oreille des autres écoutés : effectifs
    (`targets`, `others`, ceux dont la f_e permet d'en juger, S82, et non muets), médianes, `auc`
    (part des couples étouffé / autre où l'étouffé a le rapport le plus bas ; 0,5 : aucune
    séparation) et `reference`, milieu des deux médianes en log (la valeur de Page,
    `muffled_cusum`). NaN sans étouffé ou sans autre écouté.

    Limite : jugé sans la carte, dont les voisins n'ont d'indices qu'à la coupure actuelle ;
    changer la coupure fait remesurer le corpus par `kit … qc`, et demande de refaire la
    grille."""
    one, target, _ = _judged(indices, thresholds)
    loud = one["r_rms_dbfs"] >= thresholds["silent_dbfs"]
    current = muffled_hf_hz(thresholds)
    rows = []
    for hz in cutoffs:
        ratio = one[f"hf_{float(hz):g}"].where(loud)
        low = ratio[target].dropna().to_numpy()
        high = ratio[~target].dropna().to_numpy()
        row = {"cutoff_hz": float(hz), "current": float(hz) == current, "targets": len(low),
               "others": len(high), "auc": np.nan, "reference": np.nan}  # fmt: skip
        row["targets_median"] = float(np.median(low)) if len(low) else np.nan
        row["others_median"] = float(np.median(high)) if len(high) else np.nan
        if len(low) and len(high):
            gap = high[None, :] - low[:, None]
            row["auc"] = float(((gap > 0) + 0.5 * (gap == 0)).mean())
            medians = np.maximum([row["targets_median"], row["others_median"]], HF_FLOOR)
            row["reference"] = float(np.sqrt(medians.prod()))
        rows.append(row)
    return pd.DataFrame(rows)


def suggest_thresholds(indices: pd.DataFrame, thresholds: dict[str, Any]) -> pd.DataFrame:
    """Par drapeau : effet du seuil actuel et seuil proposé, au niveau de l'enregistrement
    (celui où le drapeau décide de l'encodage). Un enregistrement est « à protéger » s'il
    contient au moins une fenêtre A. blanci ; « cible » s'il contient une fenêtre du drapeau.
    Pour `muffled`, seuls comptent les enregistrements dont la f_e permet d'en juger
    (`hf_measurable_mask`, S82) : un `hf_ratio` ≈ 0 par construction ne doit pas tirer le seuil
    proposé.

    Le seuil est choisi enregistrement par enregistrement, mais `muffled` retient des suites
    entières : `species_flagged_suggested` compte les enregistrements à protéger qu'il écarterait
    quand même, et la raison renvoie alors à `--grille` (`muffled_grid`)."""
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
        hit, wrong = _flagged_suggested(
            targets, protected, suggestion, direction, flag, indices, thresholds, key
        )
        if wrong:
            why += (
                f" ; mais la carte CUSUM retiendrait {wrong} enregistrement(s) où l'espèce chante :"
                " choisir le réglage avec --grille"
            )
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
                "targets_flagged_suggested": hit,
                "species_flagged_suggested": wrong,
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
