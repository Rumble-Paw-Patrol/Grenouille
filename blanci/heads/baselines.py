"""Baselines sans encodeur (§3, §6) : seuillage spectral, onsets et rythme, template matching.

Elles répondent à la question du go/no-go de P0 : si aucun encodeur n'atteint AP ≥ 0,5 et
rappel ≥ 0,8 à précision ≥ 0,1, le détecteur primaire sera « DSP + template matching ». Elles
sont jugées exactement comme les encodeurs : mêmes fenêtres annotées, mêmes négatifs appariés,
folds groupés par micro, mêmes métriques (`evaluate`).

Fenêtres évaluées : celles des têtes (`dataset.training_set`) sur la grille w3 des
enregistrements de `benchmark_recordings` : fenêtres étiquetées par les labels de fenêtres et
par les intervalles (n° 182), et `negatives_per_positive` négatifs appariés présumés par
enregistrement positif.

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
- `template_mean`, `template_max` : corrélation normalisée maximale du spectrogramme avec le
  gabarit moyen des notes des positifs d'entraînement, ou avec le meilleur de `n_exemplars`
  notes prises une à une. Gabarits appris dans chaque fold, sans le micro testé : scores hors-fold.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd
import soundfile as sf
from numpy.lib.stride_tricks import sliding_window_view
from scipy.ndimage import uniform_filter1d
from scipy.signal import spectrogram

from blanci.core.audio import resample
from blanci.core.db import window_id_for
from blanci.embedding.grid import window_grid
from blanci.evaluation.evaluate import evaluate, grouped_folds
from blanci.evaluation.oof import labels_fingerprint, oof_frame, save_oof
from blanci.heads.signal_processing import default_signal, detect_onsets
from blanci.inputs.dataset import (
    benchmark_recordings,
    folds_for,
    pairing_options,
    recordings_table,
    target_y,
    training_set,
)
from blanci.inputs.frozen import frozen_recordings
from blanci.inputs.labels import resolve_target, signal_of, target_part
from blanci.inputs.qc import excluding_flags

FIXED = ("band_energy", "band_contrast", "notes", "rhythm")
LEARNED = ("template_mean", "template_max")
BASELINES = FIXED + LEARNED

# Rééchantillonnage commun : les gabarits doivent avoir les mêmes cases de fréquence quel que
# soit l'enregistreur. 24 kHz couvre jusqu'à 12 kHz : une cible plus haute est refusée
# (`contrast_bands`). A. blanci : note ≤ 5,5 kHz et ses voisines ≤ 7 kHz.
SR = 24_000
NPERSEG = 512  # 21 ms, cases de 47 Hz
HOP = 256  # 10,7 ms
# Bandes voisines du contraste et spectrogramme conservé pour les gabarits, tirés de la bande de
# la note de chaque cible (`contrast_bands`), sauf `flanks_hz` / `spec_band_hz` donnés dans son
# bloc `signal`. Règle calée sur le seul cas mesuré, A. blanci (4,4–5,5 kHz) : elle en redonne
# exactement les valeurs d'avant le gabarit (flancs 3,0–4,2 et 5,7–7,0 kHz, spectrogramme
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
    """Fenêtres annotées + négatifs appariés présumés : window_id, recording_id, path,
    offset_s, dur_s, label, y, presumed, point, site.

    Mêmes fenêtres que les têtes (`dataset.training_set`, labels de fenêtres et intervalles,
    n° 182) sur la grille w3 des enregistrements de `benchmark_recordings` (annotés et
    candidats aux négatifs appariés, sans les enregistrements que les drapeaux du détecteur
    écartent, `qc.excluding_flags`), jeu gelé exclu (§6)."""
    bench = cfg["benchmark"]
    frozen = frozen_recordings(cfg)  # jeu gelé : jamais vu en développement (§6)
    candidates = benchmark_recordings(
        con, exclude_flags=excluding_flags(cfg), **pairing_options(cfg)
    )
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
        per_positive=bench["negatives_per_positive"],
        seed=cfg["head"]["seed"],
        exclude_recordings=frozen,
        **pairing_options(cfg),
    )
    data["dur_s"] = grid["dur_s"].to_numpy()[data["row"].to_numpy()]
    recordings = recordings_table(con)
    return data.merge(recordings[["recording_id", "path"]], on="recording_id", how="left")


def read_windows(
    windows: pd.DataFrame, raw_root: Path, channels: tuple[int, ...]
) -> Iterator[tuple[int, dict[int, np.ndarray], int]]:
    """(indice de ligne, {canal: forme d'onde}, f_e) pour chaque fenêtre, fichier par fichier.

    Lecture partielle (seek) : seules les secondes utiles sont lues, jamais écrites. Un
    fichier mono donne son unique canal pour chaque canal demandé.
    """
    for path, group in windows.groupby("path", sort=True):
        with sf.SoundFile(Path(raw_root) / path) as f:
            for i, row in group.iterrows():
                f.seek(min(round(row["offset_s"] * f.samplerate), f.frames))
                wav = f.read(round(row["dur_s"] * f.samplerate), dtype="float32", always_2d=True)
                yield (
                    i,
                    {c: wav[:, min(c, wav.shape[1] - 1)] for c in channels},
                    f.samplerate,
                )


def _band_rows(freqs: np.ndarray, band: tuple[float, float]) -> np.ndarray:
    return (freqs >= band[0]) & (freqs <= band[1])


Band = tuple[float, float]


def contrast_bands(signal_cfg: dict) -> tuple[Band, tuple[Band, ...]]:
    """(bande du spectrogramme conservé, bandes voisines du contraste) d'une cible, en Hz.

    `flanks_hz` et `spec_band_hz` du bloc `signal` de la cible s'ils sont donnés ; sinon tirés
    de `band_hz` (règle et limites : en-tête de `FLANK_GAP_HZ`). A. blanci (4 400–5 500 Hz) :
    (3 000, 7 000) et ((3 000, 4 200), (5 700, 7 000)), les valeurs d'avant. Aucune bande
    voisine (note trop large pour en garder une) : le contraste n'est pas calculé (NaN).
    ValueError si la note sort de 0–12 kHz (spectrogramme à 24 kHz) ou du spectrogramme donné.
    """
    lo, hi = (float(f) for f in signal_cfg["band_hz"])
    nyquist = SR / 2
    if not 0.0 <= lo < hi <= nyquist:
        raise ValueError(
            f"bande de la note {lo:g}–{hi:g} Hz hors de 0–{nyquist:g} Hz : les baselines et les "
            f"portes en bande travaillent sur un spectrogramme à {SR} Hz"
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
    (`contrast_bands`). Sans bande voisine, `band_contrast` vaut NaN."""
    x = resample(wav, sr, SR).astype(np.float64)
    band = tuple(signal_cfg["band_hz"])
    spec_band, flank_bands = contrast_bands(signal_cfg)
    if len(x) < NPERSEG:
        x = np.pad(x, (0, NPERSEG - len(x)))
    freqs, _, power = spectrogram(x, fs=SR, nperseg=NPERSEG, noverlap=NPERSEG - HOP)
    power = power + 1e-12
    in_band = power[_band_rows(freqs, band)].mean(axis=0)

    frames = max(1, round(signal_cfg["note_max_s"] * SR / HOP))  # une note ≈ 10 trames
    energy = uniform_filter1d(10 * np.log10(in_band), frames)
    if flank_bands:
        flanks = np.mean([power[_band_rows(freqs, f)].mean(axis=0) for f in flank_bands], axis=0)
        contrast = uniform_filter1d(10 * np.log10(in_band / flanks), frames)
        band_contrast = float(contrast.max() - np.median(contrast))
    else:
        band_contrast = float("nan")

    onsets = detect_onsets(
        x,
        SR,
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
    }
    spec = 10 * np.log10(power[_band_rows(freqs, spec_band)]).astype(np.float32)
    return WindowFeatures(fixed, spec)


# --- Template matching --------------------------------------------------------------------------


def _band_profile(spec_db: np.ndarray, band: Band, spec_band: Band) -> np.ndarray:
    """Énergie par trame dans la bande de la note, pour caler un gabarit sur la note ;
    `spec_band` : bande du spectrogramme conservé (`contrast_bands`)."""
    freqs = np.linspace(spec_band[0], spec_band[1], spec_db.shape[0])
    return spec_db[_band_rows(freqs, band)].mean(axis=0)


def _znorm(patches: np.ndarray) -> np.ndarray:
    """Centre-réduit chaque gabarit (dernier axe = gabarit aplati)."""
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
    """Gabarit de `width` trames centré sur la trame la plus forte dans la bande de la note
    (`band` ; défaut : celle de la cible, `default_signal`) d'un spectrogramme conservé sur
    `spec_band` (défaut : `contrast_bands`) ; None si trop court."""
    if spec_db.shape[1] < width:
        return None
    band, spec_band = _target_bands(band, spec_band)
    profile = uniform_filter1d(_band_profile(spec_db, band, spec_band), max(1, width // 2))
    start = int(np.clip(profile.argmax() - width // 2, 0, spec_db.shape[1] - width))
    return spec_db[:, start : start + width].ravel()


def template_scores(specs: list[np.ndarray], templates: np.ndarray, width: int) -> np.ndarray:
    """Corrélation normalisée maximale (dans le temps et entre gabarits) de chaque fenêtre."""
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
    presumed: np.ndarray,
    groups: np.ndarray,
    width: int,
    n_splits: int = 5,
    n_exemplars: int = 30,
    seed: int = 0,
    assignment: dict[str, int] | None = None,
    band: Band | None = None,
    spec_band: Band | None = None,
) -> dict[str, np.ndarray]:
    """Scores hors-fold des deux gabarits : appris sur les seuls positifs annotés du fold
    d'entraînement (jamais sur les négatifs présumés), appliqués au micro tenu à l'écart ;
    gabarits calés sur la bande de la note de la cible (`band`, dans un spectrogramme conservé
    sur `spec_band` ; défaut : `default_signal`, `contrast_bands`)."""
    band, spec_band = _target_bands(band, spec_band)
    rng = np.random.default_rng(seed)
    out = {name: np.full(len(specs), np.nan) for name in LEARNED}
    for train, test in grouped_folds(y, groups, n_splits, seed, assignment):
        sources = [i for i in train if y[i] == 1 and not presumed[i]]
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
    channels: tuple[int, ...] = (0,),
    progress_every: int = 200,
    target: str | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(tableau des métriques par baseline, canal et niveau ; scores par fenêtre), pour une
    cible du détecteur (`target`, facultative s'il n'y en a qu'une) : ses positifs, ses réglages
    du signal ; ses scores hors-fold portent son code s'il y a plusieurs cibles. Une baseline
    sans aucun score fini (contraste d'une cible dont la note couvre la bande générique, sans
    bande voisine) a des métriques NaN et une `note` qui dit pourquoi, au lieu d'arrêter les
    autres (énergie, notes, rythme, gabarits)."""
    cible = resolve_target(target)
    signal = signal_of(cfg, cible)
    windows = evaluation_windows(con, cfg)
    windows = windows.assign(y=target_y(windows, cible))
    if windows["y"].nunique() < 2:
        raise ValueError("il faut des positifs et des négatifs pour évaluer les baselines")
    windows = windows.reset_index(drop=True)
    features: dict[int, list[WindowFeatures | None]] = {c: [None] * len(windows) for c in channels}
    for n, (i, waves, sr) in enumerate(read_windows(windows, raw_root, channels), start=1):
        for c, wav in waves.items():
            features[c][i] = window_features(wav, sr, signal)
        if progress_every and n % progress_every == 0:
            print(f"  {n}/{len(windows)} fenêtres lues", flush=True)

    width = max(3, round(2 * signal["note_max_s"] * SR / HOP))  # deux durées de note
    y = windows["y"].to_numpy()
    groups = windows["point"].to_numpy()
    recordings = windows["recording_id"].to_numpy()
    bench, head = cfg["benchmark"], cfg["head"]
    assignment = folds_for(con, cfg)
    fingerprint = labels_fingerprint(con, cfg)

    rows, scored = [], []
    for c in channels:
        feats = features[c]
        scores = {name: np.array([f.fixed[name] for f in feats]) for name in FIXED}
        scores |= oof_template_scores(
            [f.spec_db for f in feats],
            y,
            windows["presumed"].to_numpy(),
            groups,
            width,
            n_splits=head["n_splits"],
            seed=head["seed"],
            assignment=assignment,
            band=tuple(float(f) for f in signal["band_hz"]),
            spec_band=contrast_bands(signal)[0],
        )
        for name, values in scores.items():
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
                    n_boot=bench["n_boot"],
                    seed=head["seed"],
                )
                rows.append(
                    {
                        "baseline": name,
                        "channel": c,
                        **metrics,
                        "n_mics": len(np.unique(groups[finite])),
                    }
                )
    table = pd.DataFrame(rows).sort_values(["level", "ap"], ascending=[True, False], kind="stable")
    return table.reset_index(drop=True), pd.concat(scored, ignore_index=True)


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
    "recall@p0.1",
    "recall@p0.5",
    "note",
]


def write_baseline_report(
    table: pd.DataFrame, scores: pd.DataFrame, reports_dir: Path, stem: str = "baselines"
) -> dict[str, Path]:
    """CSV complet, scores par fenêtre et résumé markdown avec le critère du go/no-go ; la
    colonne `note` (raison d'une baseline sans score fini) n'y figure que si une ligne en a."""
    from blanci.evaluation.benchmark import to_markdown

    reports_dir = Path(reports_dir)
    reports_dir.mkdir(parents=True, exist_ok=True)
    paths = {
        "csv": reports_dir / f"{stem}.csv",
        "scores_csv": reports_dir / f"{stem}_scores.csv",
        "markdown": reports_dir / f"{stem}.md",
    }
    table.to_csv(paths["csv"], index=False)
    scores.to_csv(paths["scores_csv"], index=False)
    shown = [c for c in REPORT_COLUMNS if c in table.columns]
    text = [
        "# Baselines sans encodeur (§3)",
        "",
        "Critère du go/no-go de P0 (§9) : AP ≥ 0,5 et rappel ≥ 0,8 à précision ≥ 0,1, folds par "
        "micro. Les baselines fixes n'apprennent rien : leurs scores sont hors-fold par nature ; "
        "les gabarits sont appris dans chaque fold sans le micro testé.",
        "",
    ]
    for level in ("window", "recording"):
        part = table[table["level"] == level]
        if not part.empty:
            text += [f"## Niveau {level}", "", to_markdown(part[shown]), ""]
    paths["markdown"].write_text("\n".join(text), encoding="utf-8")
    return paths
