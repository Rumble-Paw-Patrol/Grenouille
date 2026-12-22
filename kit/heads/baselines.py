"""Baselines sans encodeur (§3, §6) : seuillage spectral, onsets et rythme, template matching.

Elles répondent à la question du go/no-go de P0 : si aucun encodeur n'atteint AP ≥ 0,5 et
rappel ≥ 0,8 à précision ≥ 0,1, le détecteur primaire sera « DSP + template matching ». Elles
sont jugées exactement comme les encodeurs : mêmes fenêtres annotées, folds groupés par micro,
mêmes métriques (`evaluate`).

Fenêtres évaluées : celles des têtes (`dataset.training_set`) sur la grille w3 des
enregistrements de `benchmark_recordings` : fenêtres étiquetées par les labels de fenêtres et
par les intervalles (n° 182) ; aucune fenêtre non écoutée (n° 231).

Chaque baseline vise une cible du détecteur (`run_baselines(target=…)`, facultative s'il n'y en
a qu'une) : ses positifs (un contre les autres) et ses réglages du signal (`labels.signal_of` :
bande, durée des notes, plage d'intervalles). Valeurs d'A. blanci entre parenthèses.

Scores (plus haut = plus probablement la cible) :
- `band_energy` : pic d'énergie en bande (4,4–5,5 kHz) au-dessus de sa médiane dans la fenêtre,
  lissé sur la durée d'une note. Le « seuillage spectral » classique.
- `band_contrast` : même chose sur le contraste bande / bandes voisines (3,0–4,2 et 5,7–7,0 kHz ;
  celles de chaque cible, `contrast_bands`) : un son large bande (pluie, insecte, cri d'oiseau)
  monte partout et ne compte pas. NaN pour une cible sans bande voisine utilisable.
- `notes` : nombre d'onsets en bande de durée compatible avec une note (`detect_onsets`).
- `rhythm` : nombre d'intervalles entre notes dans la plage de la cible, départagés par `notes`.
- `band_level` : niveau médian en bande de la fenêtre (dB, pleine échelle), sans référence à la
  fenêtre : ajouté seulement quand l'hypothèse « note brève » des deux premiers ne tient pas
  (son continu : pluie, cours d'eau), S6 de l'audit de portabilité.
- `template_mean`, `template_max` : corrélation normalisée maximale du spectrogramme avec le
  template moyen des notes des positifs d'entraînement, ou avec le meilleur de `n_exemplars`
  notes prises une à une. Templates appris dans chaque fold, sans le micro testé : scores hors-fold.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import soundfile as sf
from numpy.lib.stride_tricks import sliding_window_view
from scipy.ndimage import uniform_filter1d
from scipy.signal import spectrogram

from kit.core.audio import resample
from kit.core.db import window_id_for
from kit.core.locate import inventory_audio
from kit.embedding.grid import window_grid
from kit.evaluation.evaluate import evaluate, grouped_folds, likelihood_ratio_of, listened_of
from kit.evaluation.oof import labels_fingerprint, oof_frame, save_oof
from kit.heads.signal_processing import default_signal, detect_onsets
from kit.inputs.dataset import (
    benchmark_recordings,
    folds_for,
    gap_radius_of,
    recordings_table,
    select_target,
    training_set,
)
from kit.inputs.frozen import frozen_recordings
from kit.inputs.labels import resolve_target, signal_of, target_part

FIXED = ("band_energy", "band_contrast", "notes", "rhythm")
LEARNED = ("template_mean", "template_max")
BASELINES = FIXED + LEARNED
# Scores qui supposent une note brève (S6 de l'audit de portabilité) : un pic en bande mesuré
# contre la médiane de sa propre fenêtre. Un son continu (pluie) ou une note qui remplit la
# fenêtre monte aussi la médiane : le pic ne dit plus rien, l'AP tombe sous le hasard (Rain :
# 0,38 et 0,36 pour une part de positifs de 0,50). Le rapport écrit l'hypothèse et marque une
# AP sous la part de positifs.
BRIEF = ("band_energy", "band_contrast")
# Baseline d'un son continu, jugée seulement quand cette hypothèse ne tient pas (AP d'une de
# BRIEF sous la part de positifs, ou note d'au moins une demi-fenêtre) : les autres détecteurs,
# Blanci compris, gardent les mêmes lignes. Niveau absolu, pas rapporté à la médiane de
# l'enregistrement (proposition de l'audit) : un clip tout de pluie n'a pas de fond. Mesuré le
# 22/12/2026, une fenêtre par enregistrement : Rain (200 positifs, 200 négatifs) 0,79, contre
# 0,44 (`band_energy`), 0,50 (niveau rapporté à l'enregistrement) et 0,50 au hasard ; Kwata (43
# et 60) 0,60 contre 0,47 et 0,42 au hasard. Limite : dépend du gain de l'enregistreur, donc du
# jeu ; pour la même raison, pas de porte en amont tirée de ce niveau (un seuil en dB ne passe
# pas d'un enregistreur à l'autre).
LEVEL = "band_level"
LEVEL_NOTE = (
    "niveau absolu, ajouté parce que l'hypothèse « note brève » ne tient pas ; dépend du gain "
    "de l'enregistreur"
)
BELOW_CHANCE = (
    "AP sous la part de positifs (hasard) : l'hypothèse « note brève » ne tient pas (son continu, "
    "ou note qui remplit la fenêtre)"
)

# Rééchantillonnage commun : les templates doivent avoir les mêmes cases de fréquence quel que
# soit l'enregistreur. Fréquence de travail d'une cible (`work_rate`, B39 de l'audit de
# portabilité) : 24 kHz (jusqu'à 12 kHz), relevée pour une cible plus haute à 2,2 × sa borne
# haute, arrondie au kHz supérieur (orthoptère à 14–18 kHz : 40 kHz). A. blanci (note ≤ 5,5 kHz,
# voisines ≤ 7 kHz) et toute cible sous 10,9 kHz : 24 kHz, comme avant.
SR = 24_000
WORK_FACTOR = 2.2  # marge au-dessus de Nyquist pour la borne haute de la note
NPERSEG = 512  # 21 ms, cases de 47 Hz
HOP = 256  # 10,7 ms
# Bandes voisines du contraste et spectrogramme conservé pour les templates, tirés de la bande de
# la note de chaque cible (`contrast_bands`), sauf `flanks_hz` / `spec_band_hz` donnés dans son
# bloc `signal`. Règle calée sur le seul cas mesuré, A. blanci (4,4–5,5 kHz) : elle en redonne
# exactement les valeurs d'avant le template (flancs 3,0–4,2 et 5,7–7,0 kHz, spectrogramme
# 3–7 kHz). Garde de 200 Hz entre la note et ses flancs (≈ 4 cases de 47 Hz, plus que le lobe
# principal de la fenêtre de Hann, ± 2 cases : la note ne déborde pas dans ses flancs) ; flancs
# larges d'au moins la largeur de la note, bord extérieur arrondi au kHz vers l'extérieur, coupés
# à 0 et à f_e / 2 ; un flanc qui garde moins de la moitié de la largeur de la note est retiré
# (bande trop basse ou trop haute : coups de feu, pluie). Limite : jamais vérifiée hors
# d'A. blanci ; un flanc peut tomber sur un autre son régulier du site (insecte), à régler alors
# par `flanks_hz`.
FLANK_GAP_HZ = 200.0
SPAN_ROUND_HZ = 1000.0
MIN_FLANK_FRACTION = 0.5


@dataclass
class WindowFeatures:
    """Descripteurs d'une fenêtre sur un canal : scores fixes + spectrogramme en bande (dB)."""

    fixed: dict[str, float]
    spec_db: np.ndarray  # (fréquences, temps), bande `contrast_bands(...)[0]` de la cible


def evaluation_windows(con: sqlite3.Connection, cfg: dict) -> pd.DataFrame:
    """Fenêtres annotées : window_id, recording_id, path, offset_s, dur_s, label, y, point,
    site.

    Mêmes fenêtres que les têtes (`dataset.training_set`, labels de fenêtres et intervalles,
    n° 182) sur la grille w3 des enregistrements annotés (`benchmark_recordings`), jeu gelé
    exclu (§6)."""
    frozen = frozen_recordings(cfg)  # jeu gelé : jamais vu en développement (§6)
    candidates = benchmark_recordings(con)
    candidates = candidates[~candidates["recording_id"].isin(frozen)]
    w3 = cfg["grids"]["w3"]
    grid = pd.DataFrame(
        [
            (window_id_for(r.recording_id, o, w3["window_s"]), r.recording_id, o, w3["window_s"])
            for r in candidates.itertuples()
            for o, _ in window_grid(r.duration_s or 0.0, w3["window_s"], w3["hop_s"])
        ],
        columns=["window_id", "recording_id", "offset_s", "dur_s"],
    )
    data = training_set(
        con,
        grid,
        exclude_recordings=frozen,
        gap_radius_s=gap_radius_of(cfg),
    )
    data["dur_s"] = grid["dur_s"].to_numpy()[data["row"].to_numpy()]
    recordings = recordings_table(con)
    return data.merge(recordings[["recording_id", "path"]], on="recording_id", how="left")


# Canal demandé à `read_windows` : la piste de chaque enregistrement, colonne `track` des
# fenêtres (`channels.recording_tracks` : celle de l'encodage, S60 et F60 de l'audit de
# portabilité).
TRACK = "track"


def with_tracks(con: Any, cfg: dict, windows: pd.DataFrame) -> pd.DataFrame:
    """Fenêtres avec la colonne `track` : piste de leur enregistrement
    (`channels.recording_tracks`), à lire avec `read_windows(…, (TRACK,))`."""
    from kit.embedding.channels import recording_tracks

    tracks = recording_tracks(con, cfg, set(windows["recording_id"]))
    return windows.assign(
        track=windows["recording_id"].map(tracks).fillna(str(cfg["audio"]["channel"]))
    )


def read_windows(
    windows: pd.DataFrame,
    raw_root: Path,
    channels: tuple[int | str, ...],
    renamed: dict[str, str] | None = None,
    known: Mapping[str, tuple[Any, Any]] | None = None,
) -> Iterator[tuple[int, dict[int | str, np.ndarray], int]]:
    """(indice de ligne, {canal: forme d'onde}, f_e) pour chaque fenêtre, fichier par fichier.

    Canaux : une piste (0, 1, 2…), « mean » (moyenne de toutes les pistes) ou `TRACK` (la piste
    de l'enregistrement, colonne `track` des fenêtres) ; tous lus par `audio.pick_channel`, la
    lecture de l'encodage. Lecture partielle (seek) : seules les secondes utiles sont lues,
    jamais écrites. Un fichier mono donne son unique canal pour chaque canal demandé.
    Fichiers cherchés comme l'encodage les trouve (`locate.RecordingFinder`, X50) : dossiers
    renommés à la copie (`renamed`, `audio.renamed`), puis autres disques branchés si `known`
    (`locate.inventory_audio`) donne la f_e et la durée attendues. ValueError avant la première
    lecture si un fichier manque, qui les compte et nomme le premier.
    """
    from kit.core.audio import pick_channel
    from kit.core.locate import RecordingFinder, check_present
    from kit.embedding.channels import track_value

    find = RecordingFinder(raw_root, renamed, known)
    files = {path: find(path) for path in windows["path"].unique()}
    check_present(files.values(), raw_root, "Aucune fenêtre lue")
    for path, group in windows.groupby("path", sort=True):
        with sf.SoundFile(files[path]) as f:
            for i, row in group.iterrows():
                f.seek(min(round(row["offset_s"] * f.samplerate), f.frames))
                wav = f.read(round(row["dur_s"] * f.samplerate), dtype="float32", always_2d=True)
                yield (
                    i,
                    {
                        c: pick_channel(wav, track_value(row[TRACK]) if c == TRACK else c)
                        for c in channels
                    },
                    f.samplerate,
                )


def _band_rows(freqs: np.ndarray, band: tuple[float, float]) -> np.ndarray:
    return (freqs >= band[0]) & (freqs <= band[1])


Band = tuple[float, float]


def work_rate(signal_cfg: dict) -> int:
    """Fréquence de travail (Hz) des baselines et des portes en bande pour une cible : `SR`
    (24 kHz), ou 2,2 × la borne haute de sa note arrondie au kHz supérieur si c'est plus
    (B39). Commune à tous les enregistrements (mêmes cases de fréquence pour les templates),
    quelle que soit leur f_e ; tirée de `band_hz`, déjà dans l'identité d'un stock à portes."""
    hi = float(signal_cfg["band_hz"][1])
    return max(SR, int(np.ceil(WORK_FACTOR * hi / SPAN_ROUND_HZ)) * int(SPAN_ROUND_HZ))


def contrast_bands(signal_cfg: dict) -> tuple[Band, tuple[Band, ...]]:
    """(bande du spectrogramme conservé, bandes voisines du contraste) d'une cible, en Hz.

    `flanks_hz` et `spec_band_hz` du bloc `signal` de la cible s'ils sont donnés ; sinon tirés
    de `band_hz` (règle et limites : en-tête de `FLANK_GAP_HZ`). A. blanci (4 400–5 500 Hz) :
    (3 000, 7 000) et ((3 000, 4 200), (5 700, 7 000)), les valeurs d'avant. Aucune bande
    voisine (note trop large pour en garder une) : le contraste n'est pas calculé (NaN).
    Bandes coupées à la moitié de la fréquence de travail (`work_rate`). ValueError si la note
    est vide ou négative, ou sort du spectrogramme donné.
    """
    lo, hi = (float(f) for f in signal_cfg["band_hz"])
    rate = work_rate(signal_cfg)
    nyquist = rate / 2
    if not 0.0 <= lo < hi <= nyquist:
        raise ValueError(
            f"bande de la note {lo:g}–{hi:g} Hz hors de 0–{nyquist:g} Hz : les baselines et les "
            f"portes en bande travaillent sur un spectrogramme à {rate} Hz"
        )
    width = hi - lo
    if signal_cfg.get("flanks_hz") is not None:
        flanks = tuple((float(a), float(b)) for a, b in signal_cfg["flanks_hz"])
    else:
        outer_lo = max(0.0, float(np.floor((lo - width) / SPAN_ROUND_HZ)) * SPAN_ROUND_HZ)
        outer_hi = min(nyquist, float(np.ceil((hi + width) / SPAN_ROUND_HZ)) * SPAN_ROUND_HZ)
        sides = ((outer_lo, lo - FLANK_GAP_HZ), (hi + FLANK_GAP_HZ, outer_hi))
        flanks = tuple((a, b) for a, b in sides if b - a >= MIN_FLANK_FRACTION * width)
    if signal_cfg.get("spec_band_hz") is not None:
        spec = (float(signal_cfg["spec_band_hz"][0]), float(signal_cfg["spec_band_hz"][1]))
        if not spec[0] <= lo < hi <= spec[1]:
            raise ValueError(
                f"spec_band_hz {spec[0]:g}–{spec[1]:g} Hz ne contient pas la bande de la note "
                f"{lo:g}–{hi:g} Hz"
            )
    else:
        spec = (min([lo, *(a for a, _ in flanks)]), max([hi, *(b for _, b in flanks)]))
    return spec, flanks


def window_features(wav: np.ndarray, sr: int, signal_cfg: dict) -> WindowFeatures:
    """Scores fixes et spectrogramme en bande d'une fenêtre (forme d'onde mono), selon les
    réglages du signal d'une cible : bande de la note, bandes voisines et spectrogramme conservé
    (`contrast_bands`), à la fréquence de travail de la cible (`work_rate`). Sans bande
    voisine, `band_contrast` vaut NaN."""
    rate = work_rate(signal_cfg)
    x = resample(wav, sr, rate).astype(np.float64)
    band = tuple(signal_cfg["band_hz"])
    spec_band, flank_bands = contrast_bands(signal_cfg)
    if len(x) < NPERSEG:
        x = np.pad(x, (0, NPERSEG - len(x)))
    freqs, _, power = spectrogram(x, fs=rate, nperseg=NPERSEG, noverlap=NPERSEG - HOP)
    power = power + 1e-12
    in_band = power[_band_rows(freqs, band)].mean(axis=0)

    frames = max(1, round(signal_cfg["note_max_s"] * rate / HOP))  # une note ≈ 10 trames
    energy = uniform_filter1d(10 * np.log10(in_band), frames)
    if flank_bands:
        flanks = np.mean([power[_band_rows(freqs, f)].mean(axis=0) for f in flank_bands], axis=0)
        contrast = uniform_filter1d(10 * np.log10(in_band / flanks), frames)
        band_contrast = float(contrast.max() - np.median(contrast))
    else:
        band_contrast = float("nan")

    onsets = detect_onsets(
        x,
        rate,
        band=band,
        note_dur_s=tuple(signal_cfg["note_dur_s"]),
        k_mad=signal_cfg["onset_k_mad"],
    )
    iois = np.diff(onsets)
    lo, hi = signal_cfg["ioi_range_s"]
    n_rhythm = int(((iois >= lo) & (iois <= hi)).sum())

    fixed = {
        "band_energy": float(energy.max() - np.median(energy)),
        "band_contrast": band_contrast,
        "notes": float(len(onsets)),
        "rhythm": n_rhythm + len(onsets) / 100,
        LEVEL: float(np.median(10 * np.log10(in_band))),
    }
    spec = 10 * np.log10(power[_band_rows(freqs, spec_band)]).astype(np.float32)
    return WindowFeatures(fixed, spec)


# --- Template matching --------------------------------------------------------------------------


def _band_profile(spec_db: np.ndarray, band: Band, spec_band: Band) -> np.ndarray:
    """Énergie par trame dans la bande de la note, pour caler un template sur la note ;
    `spec_band` : bande du spectrogramme conservé (`contrast_bands`)."""
    freqs = np.linspace(spec_band[0], spec_band[1], spec_db.shape[0])
    return spec_db[_band_rows(freqs, band)].mean(axis=0)


def _znorm(patches: np.ndarray) -> np.ndarray:
    """Centre-réduit chaque template (dernier axe = template aplati)."""
    patches = patches - patches.mean(axis=-1, keepdims=True)
    return patches / (np.linalg.norm(patches, axis=-1, keepdims=True) + 1e-9)


def _target_bands(band: Band | None, spec_band: Band | None = None) -> tuple[Band, Band]:
    """(bande de la note, bande du spectrogramme conservé) : celles données, à défaut celles
    de la seule cible du détecteur (`default_signal`, `contrast_bands`) ; une bande de note
    donnée sans spectrogramme : le spectrogramme que `contrast_bands` en tire."""
    signal = default_signal() if band is None else {"band_hz": band}
    band = (float(signal["band_hz"][0]), float(signal["band_hz"][1]))
    if spec_band is None:
        spec_band = contrast_bands(signal)[0]
    return band, (float(spec_band[0]), float(spec_band[1]))


def note_patch(
    spec_db: np.ndarray, width: int, band: Band | None = None, spec_band: Band | None = None
) -> np.ndarray | None:
    """Template de `width` trames centré sur la trame la plus forte dans la bande de la note
    (`band` ; défaut : celle de la cible, `default_signal`) d'un spectrogramme conservé sur
    `spec_band` (défaut : `contrast_bands`) ; None si trop court."""
    if spec_db.shape[1] < width:
        return None
    band, spec_band = _target_bands(band, spec_band)
    profile = uniform_filter1d(_band_profile(spec_db, band, spec_band), max(1, width // 2))
    start = int(np.clip(profile.argmax() - width // 2, 0, spec_db.shape[1] - width))
    return spec_db[:, start : start + width].ravel()


def template_scores(specs: list[np.ndarray], templates: np.ndarray, width: int) -> np.ndarray:
    """Corrélation normalisée maximale (dans le temps et entre templates) de chaque fenêtre."""
    templates = _znorm(np.atleast_2d(templates))
    out = np.full(len(specs), np.nan)
    for i, spec in enumerate(specs):
        if spec.shape[1] < width:
            continue
        # (positions, fréquences, largeur) → (positions, fréquences × largeur)
        view = sliding_window_view(spec, width, axis=1).transpose(1, 0, 2)
        out[i] = float((_znorm(view.reshape(len(view), -1)) @ templates.T).max())
    return out


def oof_template_scores(
    specs: list[np.ndarray],
    y: np.ndarray,
    groups: np.ndarray,
    width: int,
    n_splits: int = 5,
    n_exemplars: int = 30,
    seed: int = 0,
    assignment: dict[str, int] | None = None,
    band: Band | None = None,
    spec_band: Band | None = None,
) -> dict[str, np.ndarray]:
    """Scores hors-fold des deux templates : appris sur les seuls positifs annotés du fold
    d'entraînement, appliqués au micro tenu à l'écart ;
    templates calés sur la bande de la note de la cible (`band`, dans un spectrogramme conservé
    sur `spec_band` ; défaut : `default_signal`, `contrast_bands`)."""
    band, spec_band = _target_bands(band, spec_band)
    rng = np.random.default_rng(seed)
    out = {name: np.full(len(specs), np.nan) for name in LEARNED}
    for train, test in grouped_folds(y, groups, n_splits, seed, assignment):
        sources = [i for i in train if y[i] == 1]
        notes = (note_patch(specs[i], width, band, spec_band) for i in sources)
        patches = [p for p in notes if p is not None]
        if not patches:
            continue
        patches = _znorm(np.stack(patches))
        subset = [specs[i] for i in test]
        out["template_mean"][test] = template_scores(subset, patches.mean(axis=0), width)
        chosen = rng.choice(len(patches), size=min(n_exemplars, len(patches)), replace=False)
        out["template_max"][test] = template_scores(subset, patches[chosen], width)
    return out


# --- Évaluation ---------------------------------------------------------------------------------


def run_baselines(
    con: sqlite3.Connection,
    cfg: dict,
    raw_root: Path,
    channels: tuple[int | str, ...] = (TRACK,),
    progress_every: int = 200,
    target: str | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(tableau des métriques par baseline, canal et niveau ; scores par fenêtre), pour une
    cible du détecteur (`target`, facultative s'il n'y en a qu'une) : ses positifs, ses réglages
    du signal ; ses scores hors-fold portent son code s'il y a plusieurs cibles. Une baseline
    sans aucun score fini (contraste d'une cible dont la note couvre la bande générique, sans
    bande voisine) a des métriques NaN et une `note` qui dit pourquoi, au lieu d'arrêter les
    autres (énergie, notes, rythme, templates). `band_level` (`LEVEL`) n'est jugée que si
    l'hypothèse « note brève » de `BRIEF` ne tient pas sur ce canal (S6)."""
    cible = resolve_target(target)
    signal = signal_of(cfg, cible)
    windows = evaluation_windows(con, cfg)
    windows = select_target(windows, cible)[0]  # y de la cible (S37, S41)
    if windows["y"].nunique() < 2:
        raise ValueError("il faut des positifs et des négatifs pour évaluer les baselines")
    windows = windows.reset_index(drop=True)
    if TRACK in channels:  # piste de l'encodage de chaque enregistrement (S60, F60)
        windows = with_tracks(con, cfg, windows)
    features: dict[Any, list[WindowFeatures | None]] = {c: [None] * len(windows) for c in channels}
    renamed = cfg["audio"].get("renamed")
    read = read_windows(windows, raw_root, channels, renamed, inventory_audio(con))
    for n, (i, waves, sr) in enumerate(read, start=1):
        for c, wav in waves.items():
            features[c][i] = window_features(wav, sr, signal)
        if progress_every and n % progress_every == 0:
            print(f"  {n}/{len(windows)} fenêtres lues", flush=True)

    width, template_note = template_width(
        signal, min(f.spec_db.shape[1] for feats in features.values() for f in feats)
    )
    y = windows["y"].to_numpy()
    groups = windows["point"].to_numpy()
    recordings = windows["recording_id"].to_numpy()
    listened = listened_of(windows)  # négatifs écoutés en partie : pas jugés (S4)
    bench, head = cfg["benchmark"], cfg["head"]
    assignment = folds_for(con, cfg)
    fingerprint = labels_fingerprint(con, cfg)

    rows, scored = [], []
    for read in channels:
        feats = features[read]
        # nom rangé : la piste réglée pour `TRACK` (« c0 » de Blanci, comme avant)
        c = cfg["audio"]["channel"] if read == TRACK else read
        scores = {name: np.array([f.fixed[name] for f in feats]) for name in FIXED}
        scores |= oof_template_scores(
            [f.spec_db for f in feats],
            y,
            groups,
            width,
            n_splits=head["n_splits"],
            seed=head["seed"],
            assignment=assignment,
            band=tuple(float(f) for f in signal["band_hz"]),
            spec_band=contrast_bands(signal)[0],
        )
        scores[LEVEL] = np.array([f.fixed[LEVEL] for f in feats])  # en dernier : jugée ou non
        continuous = float(signal["note_max_s"]) >= float(windows["dur_s"].median()) / 2
        for name, values in scores.items():
            if name == LEVEL and not continuous:
                continue
            scored.append(
                windows[["window_id", "recording_id", "y"]].assign(
                    baseline=name, channel=c, score=values
                )
            )
            save_oof(
                cfg,
                oof_frame(
                    f"baseline/{name}/c{c}{target_part(cible)}",
                    "baseline",
                    windows,
                    values,
                    assignment,
                    fingerprint,
                ),
            )
            finite = np.isfinite(values)
            if not finite.any():
                # Aucun score fini (contraste d'une cible sans bande voisine, `contrast_bands`) :
                # baseline notée absente, les autres restent évaluées.
                why = (
                    "pas de bande voisine (contrast_bands)"
                    if name == "band_contrast" and not contrast_bands(signal)[1]
                    else "aucun score fini"
                )
                rows += [
                    {"baseline": name, "channel": c, "level": level, "ap": np.nan,
                     "n_mics": 0, "note": why}
                    for level in ("window", "recording")
                ]  # fmt: skip
                continue
            for level in ("window", "recording"):
                metrics = evaluate(
                    values[finite],
                    y[finite],
                    recordings[finite],
                    level=level,
                    precisions=tuple(bench["precisions"]),
                    min_likelihood_ratio=likelihood_ratio_of(cfg),  # S2
                    n_boot=bench["n_boot"],
                    seed=head["seed"],
                    listened=None if listened is None else listened[finite],
                )
                row = {
                    "baseline": name,
                    "channel": c,
                    **metrics,
                    "n_mics": len(np.unique(groups[finite])),
                }
                if name in LEARNED and template_note:  # F24
                    row["note"] = template_note
                share = metrics["n_pos"] / max(1, metrics["n_pos"] + metrics["n_neg"])
                if name in BRIEF and metrics["ap"] < share:  # S6 : sous le hasard
                    row["note"] = BELOW_CHANCE
                    continuous = True
                if name == LEVEL:
                    row["note"] = LEVEL_NOTE
                rows.append(row)
    table = pd.DataFrame(rows).sort_values(["level", "ap"], ascending=[True, False], kind="stable")
    table = table.reset_index(drop=True)
    table.attrs["work_hz"] = work_rate(signal)  # dit dans le rapport (B39)
    table.attrs["note_max_s"] = float(signal["note_max_s"])  # hypothèse « note brève » (S6)
    table.attrs["window_s"] = float(windows["dur_s"].median())
    return table, pd.concat(scored, ignore_index=True)


def template_width(signal_cfg: dict, frames: int) -> tuple[int, str | None]:
    """(largeur des templates en trames, note du rapport ou None) : deux notes (`note_max_s`)
    à la fréquence de travail ; une seule si deux ne tiennent pas dans la fenêtre (`frames`,
    trames du spectrogramme le plus court), plafonnée à la fenêtre. F24 de l'audit de
    portabilité : Gunshot (note de 1,5 s) et Kwata (3,5 s) demandaient 281 et 656 trames pour
    280 dans une fenêtre de 3 s, et leurs templates valaient NaN partout. Blanci, Rain :
    deux notes, comme avant."""
    per_note = signal_cfg["note_max_s"] * work_rate(signal_cfg) / HOP
    width = max(3, round(2 * per_note))
    if width <= frames:
        return width, None
    note = max(3, round(per_note))
    one = min(note, frames)
    what = "une note" if note <= frames else "toute la fenêtre"
    return one, (
        f"note de {signal_cfg['note_max_s']:g} s plus longue que la demi-fenêtre : template "
        f"de {what} ({one} trames) au lieu de deux notes ({width})"
    )


def brief_note_lines(
    note_max: float | None, window: float | None, gates: bool = False
) -> list[str]:
    """Paragraphe « Hypothèse « note brève » » d'un rapport (S6 de l'audit de portabilité), et
    une ligne vide ; rien sans durée de note. `gates` : rapport du banc des portes en amont
    (`kit … upstream-bench`), où `band_energy` et `band_contrast` sont des portes qui peuvent
    arrêter les positifs, au lieu des baselines dont l'AP peut tomber sous le hasard."""
    if note_max is None:
        return []
    what = ("les portes " if gates else "") + "`band_energy` et `band_contrast`"
    effect = (
        "ces deux portes n'en disent alors rien et peuvent arrêter les positifs (colonnes "
        "`pos_windows_lost` et `recall_ceiling`)"
        if gates
        else "ces deux scores n'en disent alors rien, et leur AP peut tomber sous le hasard "
        "(colonne `note`)"
    )
    text = (
        f"Hypothèse « note brève » : {what} mesurent le pic en bande (lissé sur une note de "
        f"{note_max:g} s) au-dessus de la médiane de sa propre fenêtre. Un son continu (pluie, "
        "chœur dense) ou une note qui remplit la fenêtre monte aussi la médiane : "
        f"{effect}."
    )
    if window and note_max >= window / 2:
        text += (
            f" Ici la note ({note_max:g} s) dépasse la moitié de la fenêtre ({window:g} s) : "
            "l'hypothèse ne tient pas."
        )
    return [text, ""]


REPORT_COLUMNS = [
    "baseline",
    "channel",
    "level",
    "n_pos",
    "n_neg",
    "n_mics",
    "ap",
    "ap_lo",
    "ap_hi",
    "n_units",
    "recall@p…",  # les colonnes de rappel du tableau (`benchmark.report_columns`, B31)
    "note",
]


def write_baseline_report(
    table: pd.DataFrame, scores: pd.DataFrame, reports_dir: Path, stem: str = "baselines"
) -> dict[str, Path]:
    """CSV complet, scores par fenêtre et résumé markdown avec le critère du go/no-go ; la
    colonne `note` (raison d'une baseline sans score fini) n'y figure que si une ligne en a."""
    from kit.evaluation.benchmark import report_columns, report_notes, to_markdown

    reports_dir = Path(reports_dir)
    reports_dir.mkdir(parents=True, exist_ok=True)
    paths = {
        "csv": reports_dir / f"{stem}.csv",
        "scores_csv": reports_dir / f"{stem}_scores.csv",
        "markdown": reports_dir / f"{stem}.md",
    }
    table.to_csv(paths["csv"], index=False)
    scores.to_csv(paths["scores_csv"], index=False)
    shown = report_columns(REPORT_COLUMNS, table)
    text = [
        "# Baselines sans encodeur (§3)",
        "",
        "Critère du go/no-go de P0 (§9) : AP ≥ 0,5 et rappel ≥ 0,8 à précision ≥ 0,1, folds par "
        "micro. Les baselines fixes n'apprennent rien : leurs scores sont hors-fold par nature ; "
        "les templates sont appris dans chaque fold sans le micro testé.",
        "",
    ]
    if table.attrs.get("work_hz"):  # B39
        text += [
            f"Spectrogramme commun à {table.attrs['work_hz']} Hz (fréquence de travail de la "
            "cible, `baselines.work_rate`).",
            "",
        ]
    text += brief_note_lines(table.attrs.get("note_max_s"), table.attrs.get("window_s"))
    if (table["baseline"] == LEVEL).any():  # S6
        text += [
            f"`{LEVEL}` : niveau médian en bande de la fenêtre (dB, pleine échelle), la référence "
            "d'un son continu. Niveau absolu : il dépend du gain de l'enregistreur, une AP sur "
            "plusieurs jeux mêle la cible et l'enregistreur.",
            "",
        ]
    for level in ("window", "recording"):
        part = table[table["level"] == level]
        if not part.empty:
            text += [f"## Niveau {level}", "", to_markdown(part[shown]), ""]
    text += report_notes(table, None, None)
    paths["markdown"].write_text("\n".join(text), encoding="utf-8")
    return paths
