"""Module de traitement du signal (l'ancien « module séquentiel », DECISIONS n° 175) et
seuillage spectral, fusionnés (§3, n° 103) : débuts de notes, rythme, persistance, descripteurs
du signal calculés hors encodeur, placés là où `signal_processing.position` le dit.

- Rythme : onsets de notes en bande, intervalles entre notes (IOI), selon les réglages du
  signal de chaque cible (son `cibles.yaml`, `labels.signal_of`) : chaque cible a ses débuts
  de notes, son rythme (colonne `frac_ioi_<code>`) et sa fusion. A. blanci : bande 4,4–5,5 kHz,
  note de 0,090–0,103 s, IOI 1,200–1,906 s (moyenne 1,414 s). Une fonction appelée sans réglage
  prend ceux de la cible dans la config du détecteur courant (`default_signal`).
- Persistance : fraction de fenêtres positives, plus longue série, détections isolées (faux
  positifs suspects), trous (fenêtres négatives encadrées de positives : faux négatifs suspects).
- Solo contre chœur [HYPOTHÈSE H21] : IOI courts (< 0,6 s) et densité d'onsets élevée
  signalent plusieurs chanteurs.
- Spectre : énergie et contraste en bande (comme les baselines).

Emplacements (`signal_processing.position`, liste, vide = pas du tout) :
- `upstream` (amont, avant l'encodeur) : transformations du son et portes (seuillage
  spectral : énergie, contraste ; rythme : notes, intervalles), réglées dans
  `signal_processing.upstream` ;
- `parallel` : descripteurs de rythme fusionnés avec le score de la tête ;
- `downstream` (aval) : descripteurs de persistance, qui n'existent qu'après la tête.
En parallèle et en aval, le module module la décision (fusion), il ne met jamais de veto ; en
amont, une porte arrête la fenêtre (c'est son rôle), jugée d'abord par `upstream-bench`.
"""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

import numpy as np
import pandas as pd
from scipy.ndimage import uniform_filter1d
from scipy.signal import butter, hilbert, istft, sosfiltfilt, stft


def default_signal(target: str | None = None) -> dict[str, Any]:
    """Réglages du signal d'une cible (`labels.signal_of` sur la config du détecteur courant,
    `load_config`) : ce que prennent les fonctions de ce module appelées sans bande, durée de
    note, seuil ou plage d'intervalles. `target` facultative s'il n'y a qu'une cible. Les
    chaînes de production passent toujours les réglages de leur config ; Blanci : ceux de son
    `cibles.yaml`, les valeurs d'avant (4 400–5 500 Hz, 0,07–0,13 s, k = 4, 1,2–1,906 s)."""
    from kit.core.config import load_config
    from kit.inputs.labels import signal_of

    return signal_of(load_config(), target)


def band_beyond(band: tuple[float, float] | list[float], sr: int) -> bool:
    """Vrai si la bande ne tient pas sous Nyquist : sa borne basse atteint 0,99 × f_e / 2
    (B37, B38 de l'audit de portabilité : cible à 5–9 kHz dans un fichier à 8 kHz). Le fichier
    ne peut pas contenir la bande : rien à y filtrer, aucune note à y chercher."""
    return float(band[0]) >= 0.99 * sr / 2


def band_envelope_db(
    wav: np.ndarray, sr: int, band: tuple[int, int], smooth_s: float = 0.01
) -> np.ndarray:
    """Enveloppe en dB du signal filtré dans la bande, lissée sur `smooth_s`."""
    high = min(band[1], 0.99 * sr / 2)
    sos = butter(4, [band[0], high], btype="bandpass", fs=sr, output="sos")
    env = np.abs(hilbert(sosfiltfilt(sos, wav)))
    n = max(1, round(smooth_s * sr))
    if len(env) >= n:  # moyenne glissante de np.convolve(env, 1/n, "same"), sept fois plus vite
        env = uniform_filter1d(env, n, mode="constant")
    else:
        env = np.convolve(env, np.ones(n) / n, mode="same")
    return 20 * np.log10(env + 1e-10)


def detect_onsets(
    wav: np.ndarray,
    sr: int,
    band: tuple[float, float] | None = None,
    note_dur_s: tuple[float, float] | None = None,
    k_mad: float | None = None,
    smooth_s: float = 0.01,
    target: str | None = None,
) -> np.ndarray:
    """Instants (s) de début des événements en bande dont la durée est celle d'une note.

    Seuil adaptatif : médiane + k × MAD de l'enveloppe en dB (robuste au fond de chaque
    enregistrement), enveloppe lissée sur `smooth_s`. Sert au traitement du signal, jamais de
    filtre amont (bande saturée, §3). Bande, durées et k non donnés : ceux de la cible `target`
    (`default_signal`). Bande au-dessus de Nyquist (`band_beyond`, B38) : aucun début de note.
    """
    if band is None or note_dur_s is None or k_mad is None:
        signal = default_signal(target)
        band = tuple(signal["band_hz"]) if band is None else band
        note_dur_s = tuple(signal["note_dur_s"]) if note_dur_s is None else note_dur_s
        k_mad = signal["onset_k_mad"] if k_mad is None else k_mad
    if band_beyond(band, sr):
        return np.zeros(0)
    env = band_envelope_db(np.asarray(wav, dtype=np.float64), sr, band, smooth_s)
    median = np.median(env)
    mad = np.median(np.abs(env - median)) + 1e-6
    above = np.concatenate([[False], env > median + k_mad * mad, [False]])
    edges = np.flatnonzero(np.diff(above.astype(np.int8)))
    starts, ends = edges[::2], edges[1::2]
    durations = (ends - starts) / sr
    keep = (durations >= note_dur_s[0]) & (durations <= note_dur_s[1])
    return starts[keep] / sr


def frac_ioi_column(target: str | None = None) -> str:
    """Nom de la colonne « part des intervalles dans la plage de la cible » : `frac_ioi_<code>`
    (Blanci : `frac_ioi_blanci`, le nom d'avant, lu par sa fusion enregistrée et sa config)."""
    from kit.inputs.labels import resolve_target

    return f"frac_ioi_{resolve_target(target)}"


def rhythm_columns(target: str | None = None) -> tuple[str, ...]:
    """Colonnes de rythme d'une cible, dans l'ordre de `rhythm_features`."""
    return ("onset_rate_hz", "ioi_median_s", "ioi_cv", frac_ioi_column(target), "frac_ioi_short")


def all_rhythm_columns() -> tuple[str, ...]:
    """Colonnes de rythme de toutes les cibles du détecteur (une `frac_ioi_<code>` par cible) :
    ce que `signal_processing.columns` peut nommer. Blanci : les cinq colonnes d'avant."""
    from kit.inputs.labels import TARGET_CODES

    per_target = tuple(frac_ioi_column(c) for c in TARGET_CODES)
    return ("onset_rate_hz", "ioi_median_s", "ioi_cv", *per_target, "frac_ioi_short")


# Intervalle « court » (plusieurs chanteurs, H21) : sous la moitié de l'intervalle minimal d'un
# chanteur seul (`ioi_range_s[0]` de la cible). A. blanci : 1,2 s → 0,6 s, le seuil d'H21. La
# moitié suppose deux chanteurs à peu près en alternance ; hypothèse non vérifiée, et pour une
# cible sans rythme (plage large, 0,05 s en générique) la colonne ne dit presque rien.
SHORT_IOI_FRACTION = 0.5


def rhythm_features(
    onsets: np.ndarray,
    duration_s: float,
    ioi_range_s: tuple[float, float] | None = None,
    target: str | None = None,
) -> dict[str, float]:
    """Rythme d'une suite de débuts de notes, pour une cible (`target`, facultative s'il n'y en a
    qu'une) : débit, intervalle médian, CV des intervalles, part des intervalles dans sa plage
    (`frac_ioi_<code>`, plage `ioi_range_s`, à défaut celle de la cible : `default_signal`), part
    des intervalles courts (`frac_ioi_short`, sous `SHORT_IOI_FRACTION` × le bas de la plage)."""
    if ioi_range_s is None:
        ioi_range_s = tuple(default_signal(target)["ioi_range_s"])
    short_s = SHORT_IOI_FRACTION * ioi_range_s[0]
    iois = np.diff(np.sort(onsets))
    in_range = (iois >= ioi_range_s[0]) & (iois <= ioi_range_s[1])
    out = {
        "onset_rate_hz": len(onsets) / duration_s if duration_s > 0 else 0.0,
        "ioi_median_s": float(np.median(iois)) if len(iois) else float("nan"),
        "ioi_cv": float(iois.std() / iois.mean()) if len(iois) > 1 else float("nan"),
        frac_ioi_column(target): float(np.mean(in_range)) if len(iois) else 0.0,
        "frac_ioi_short": float(np.mean(iois < short_s)) if len(iois) else 0.0,  # chœur ? (H21)
    }
    return out


# Rayon des trous par défaut (config `signal_processing.gap_radius_s`, 6,0 dans default.yaml) :
# ≈ 4 notes d'A. blanci (intervalle moyen 1,414 s). Valeur d'A. blanci gardée comme générique : un
# détecteur au rythme différent règle `gap_radius_s` dans son detecteur.yaml.
GAP_RADIUS_S = 6.0


def surrounded_by_positives(
    centers: np.ndarray, positive_centers: np.ndarray, radius: float = GAP_RADIUS_S
) -> np.ndarray:
    """Vrai pour chaque centre qui a un positif avant lui **et** un après lui, chacun à moins
    de `radius` : une fenêtre négative ainsi encadrée est un faux négatif suspect (DECISIONS
    n° 102), le miroir du « suspect » (positif isolé, faux positif probable)."""
    centers = np.asarray(centers, dtype=float)
    positives = np.sort(np.asarray(positive_centers, dtype=float))
    if not len(positives) or not len(centers):
        return np.zeros(len(centers), dtype=bool)
    left = np.searchsorted(positives, centers, side="left") - 1  # dernier positif < centre
    right = np.searchsorted(positives, centers, side="right")  # premier positif > centre
    has_left = (left >= 0) & (centers - positives[np.clip(left, 0, None)] <= radius)
    has_right = (right < len(positives)) & (
        positives[np.clip(right, None, len(positives) - 1)] - centers <= radius
    )
    return has_left & has_right


def persistence_features(
    window_scores: np.ndarray,
    threshold: float,
    offsets_s: np.ndarray | None = None,
    gap_radius_s: float = GAP_RADIUS_S,
) -> dict[str, float]:
    """Fraction de fenêtres positives, plus longue série, nombre de séries isolées (faux
    positifs suspects), étendue, nombre de trous (fenêtres négatives encadrées de positives à
    moins de `gap_radius_s` : faux négatifs suspects ; sans décalages, rayon de 2 fenêtres)."""
    positive = np.asarray(window_scores) >= threshold
    padded = np.concatenate([[False], positive, [False]]).astype(np.int8)
    edges = np.flatnonzero(np.diff(padded))
    runs = edges[1::2] - edges[::2]
    if offsets_s is not None and positive.any():
        span = float(np.ptp(np.asarray(offsets_s)[positive]))
    else:
        span = float(np.ptp(np.flatnonzero(positive))) if positive.any() else 0.0
    where = np.asarray(offsets_s, dtype=float) if offsets_s is not None else None
    if where is None:
        where, radius = np.arange(len(positive), dtype=float), 2.0
    else:
        radius = gap_radius_s
    gaps = surrounded_by_positives(where[~positive], where[positive], radius)
    return {
        "frac_windows": float(positive.mean()) if len(positive) else 0.0,
        "n_positive": int(positive.sum()),
        "longest_run": int(runs.max()) if len(runs) else 0,
        "n_isolated": int((runs == 1).sum()),
        "span": span,
        "n_gaps": int(gaps.sum()),
    }


def signal_features(
    onsets: np.ndarray,
    window_scores: np.ndarray,
    threshold: float = 0.5,
    duration_s: float = 120.0,
    offsets_s: np.ndarray | None = None,
    ioi_range_s: tuple[float, float] | None = None,
    target: str | None = None,
) -> dict[str, float]:
    """Descripteurs d'un enregistrement : rythme (audio) + persistance (scores de fenêtres).
    Plage d'intervalles non donnée : celle de la cible (`default_signal`)."""
    return rhythm_features(onsets, duration_s, ioi_range_s, target) | persistence_features(
        window_scores, threshold, offsets_s
    )


def note_snr_db(
    wav: np.ndarray,
    sr: int,
    band: tuple[float, float] | None = None,
    note_dur_s: tuple[float, float] | None = None,
    k_mad: float | None = None,
    neighbour_s: float = 0.5,
    target: str | None = None,
) -> float:
    """RSB estimé du chant (§6) : énergie en bande pendant les notes détectées, contre les
    `neighbour_s` voisines de part et d'autre (notes exclues). NaN sans note détectée.
    Bande, durées et k non donnés : ceux de la cible (`default_signal`).

    Sert à ventiler le rappel par RSB : un détecteur qui ne rate que les chants à < 6 dB
    n'a pas le même défaut qu'un détecteur qui rate des chants nets.
    """
    if band is None or note_dur_s is None or k_mad is None:
        signal = default_signal(target)
        band = tuple(signal["band_hz"]) if band is None else band
        note_dur_s = tuple(signal["note_dur_s"]) if note_dur_s is None else note_dur_s
        k_mad = signal["onset_k_mad"] if k_mad is None else k_mad
    wav = np.asarray(wav, dtype=np.float64)
    onsets = detect_onsets(wav, sr, band, note_dur_s, k_mad)
    if not len(onsets):
        return float("nan")
    env = 10 ** (band_envelope_db(wav, sr, band) / 10)  # puissance d'enveloppe
    note_n = round(note_dur_s[1] * sr)
    near_n = round(neighbour_s * sr)
    in_note = np.zeros(len(env), dtype=bool)
    near = np.zeros(len(env), dtype=bool)
    for t in onsets:
        i = round(t * sr)
        in_note[i : i + note_n] = True
        near[max(0, i - near_n) : i + note_n + near_n] = True
    near &= ~in_note
    if not near.any():
        return float("nan")
    return float(10 * np.log10(env[in_note].mean() / env[near].mean()))


# --- Débuts de notes stockés et descripteurs par fenêtre ---------------------------------------


def recording_onsets(wav: np.ndarray, sr: int, signal_cfg: dict) -> np.ndarray:
    """Débuts de notes d'un enregistrement entier, selon les réglages du signal d'une cible
    (`labels.signal_of`)."""
    return detect_onsets(
        wav,
        sr,
        band=tuple(signal_cfg["band_hz"]),
        note_dur_s=tuple(signal_cfg["note_dur_s"]),
        k_mad=signal_cfg["onset_k_mad"],
    )


def store_onsets(
    con: sqlite3.Connection,
    recording_id: str,
    onsets: np.ndarray,
    channel: int | str,
    target: str | None = None,
) -> None:
    """Range les débuts de notes d'un enregistrement pour une cible (`target`, facultative s'il
    n'y en a qu'une : `labels.resolve_target`) : chaque cible a les siens, tirés de sa bande et
    de la durée de ses notes."""
    from kit.core.db import utc_now
    from kit.inputs.labels import resolve_target

    con.execute(
        "INSERT OR REPLACE INTO onsets (recording_id, target, channel, onsets_json, computed_at) "
        "VALUES (?, ?, ?, ?, ?)",
        (
            recording_id,
            resolve_target(target),
            str(channel),
            json.dumps([round(float(t), 4) for t in onsets]),
            utc_now(),
        ),
    )


def load_onsets(
    con: sqlite3.Connection,
    recording_ids=None,
    target: str | None = None,
    tracks: Mapping[str, Any] | None = None,
) -> dict[str, np.ndarray]:
    """{recording_id: débuts de notes (s)} d'une cible (`target`, facultative s'il n'y en a
    qu'une) pour les enregistrements déjà traités. Avec `recording_ids`, seules leurs lignes
    sont lues (filtre SQL, par paquets) : `embed` le demande pour chaque enregistrement. Avec
    `tracks` ({recording_id : piste}, `channels.recording_tracks`), seuls les débuts calculés
    sur cette piste (S60 de l'audit de portabilité : la fusion et les portes ne mêlent plus
    deux pistes ; les autres sont à recalculer, `kit … onsets`)."""
    from kit.inputs.labels import resolve_target

    code = resolve_target(target)
    if recording_ids is None:
        rows = con.execute(
            "SELECT recording_id, onsets_json, channel FROM onsets WHERE target = ?", (code,)
        ).fetchall()
    else:
        wanted = list(dict.fromkeys(recording_ids))
        rows = []
        for i in range(0, len(wanted), 500):  # sous la limite de paramètres de SQLite
            chunk = wanted[i : i + 500]
            rows += con.execute(
                "SELECT recording_id, onsets_json, channel FROM onsets "
                f"WHERE recording_id IN ({', '.join('?' * len(chunk))}) AND target = ?",
                [*chunk, code],
            ).fetchall()
    return {
        rid: np.asarray(json.loads(text), dtype=float)
        for rid, text, channel in rows
        if tracks is None or rid not in tracks or str(tracks[rid]) == str(channel)
    }


PERSISTENCE_COLUMNS = (
    "frac_windows",
    "n_positive",
    "longest_run",
    "n_isolated",
    "span",
    "n_gaps",
)


def window_rhythm(
    windows: pd.DataFrame,
    onsets: dict[str, np.ndarray],
    ioi_range_s: tuple[float, float] | None = None,
    target: str | None = None,
) -> pd.DataFrame:
    """Rythme d'une cible (`target`, facultative s'il n'y en a qu'une) dans chaque fenêtre
    (recording_id, offset_s, dur_s) : débuts de notes tombant dans la fenêtre, colonnes
    `rhythm_columns(target)`. NaN si l'enregistrement n'a pas de débuts de notes calculés."""
    if ioi_range_s is None:
        ioi_range_s = tuple(default_signal(target)["ioi_range_s"])
    columns = rhythm_columns(target)
    rows = []
    for rid, offset, dur in zip(
        windows["recording_id"], windows["offset_s"], windows["dur_s"], strict=True
    ):
        if rid not in onsets:
            rows.append(dict.fromkeys(columns, np.nan))
            continue
        times = onsets[rid]
        inside = times[(times >= offset) & (times < offset + dur)] - offset
        rows.append(rhythm_features(inside, dur, ioi_range_s, target))
    return pd.DataFrame(rows, index=windows.index, columns=list(columns))


def recording_persistence(
    scores: pd.DataFrame, threshold: float = 0.0, gap_radius_s: float = GAP_RADIUS_S
) -> pd.DataFrame:
    """Persistance par enregistrement à partir des scores de **toutes** ses fenêtres
    (recording_id, offset_s, score) : fraction positive, plus longue série, isolées, étendue,
    trous à moins de `gap_radius_s` (celui du détecteur, `dataset.gap_radius_of`, que la fusion
    passe à l'entraînement comme au score : S7 de l'audit de portabilité)."""
    rows = {}
    for rid, group in scores.sort_values("offset_s").groupby("recording_id"):
        rows[rid] = persistence_features(
            group["score"].to_numpy(), threshold, group["offset_s"].to_numpy(), gap_radius_s
        )
    return pd.DataFrame.from_dict(rows, orient="index", columns=list(PERSISTENCE_COLUMNS))


def compute_onsets(
    con: sqlite3.Connection,
    recordings: pd.DataFrame,
    raw_root,
    signals: dict[str, dict],
    channel: int | str = 0,
    commit_every: int = 50,
    workers: int = 1,
    tracks: Mapping[str, Any] | None = None,
    renamed: dict[str, str] | None = None,
) -> dict[str, int]:
    """Débuts de notes des enregistrements qui n'en ont pas encore, pour chaque cible de
    `signals` ({code : réglages du signal}, `labels.signals_of`) : l'audio est lu une fois
    (lecture seule), dans `workers` fils, et seules les cibles qui manquent sont calculées.
    Piste : `tracks` ({recording_id : piste}, `channels.recording_tracks`, S60), à défaut
    `channel` ; des débuts rangés sur une autre piste sont recalculés. Fichiers
    cherchés comme l'encodage les trouve (`locate.RecordingFinder`, X50) : dossiers renommés à
    la copie (`renamed`, `audio.renamed`), autres disques branchés.

    Rapport : `computed`, `skipped`, `errors` (fichier illisible, ou calcul en erreur : compté,
    les suivants continuent, B38), `onsets`, et `beyond_band` : enregistrements dont la f_e
    est trop basse pour la bande d'une cible (`band_beyond`) ; ils reçoivent 0 début de note
    pour elle, rangé (une relance ne les reprend pas) ; `outside_raw` : fichiers lus sur un
    autre disque que `raw_root`."""
    from kit.core.ahead import ahead
    from kit.core.audio import load_audio
    from kit.core.locate import RecordingFinder
    from kit.embedding.channels import track_value

    tracks = {} if tracks is None else tracks

    def track_of(rid: str) -> Any:
        return tracks.get(rid, channel)

    done: dict[str, set[str]] = {}
    for rid, target, stored in con.execute("SELECT recording_id, target, channel FROM onsets"):
        if str(stored) == str(track_of(rid)):
            done.setdefault(rid, set()).add(target)
    missing = {
        rec.recording_id: [t for t in signals if t not in done.get(rec.recording_id, set())]
        for rec in recordings.itertuples()
    }
    todo = [rec for rec in recordings.itertuples() if missing[rec.recording_id]]
    report = {
        "computed": 0,
        "skipped": len(recordings) - len(todo),
        "errors": 0,
        "onsets": 0,
        "beyond_band": 0,
        "outside_raw": 0,
    }
    find = RecordingFinder(raw_root, renamed)

    def prepare(rec) -> tuple[dict[str, np.ndarray], bool] | None:
        try:
            rate, duration = getattr(rec, "sample_rate", None), getattr(rec, "duration_s", None)
            file = find(rec.path, rate, duration)
            wav, sr = load_audio(file, track_value(track_of(rec.recording_id)))
            targets = missing[rec.recording_id]
            beyond = any(band_beyond(signals[t]["band_hz"], sr) for t in targets)
            return {t: recording_onsets(wav, sr, signals[t]) for t in targets}, beyond
        except Exception:  # fichier illisible (signalé à l'inventaire), calcul en erreur (B38)
            return None

    for rec, prepared in ahead(todo, prepare, 2 * workers, workers):
        if prepared is None:
            report["errors"] += 1
            continue
        found, beyond = prepared
        report["beyond_band"] += int(beyond)
        for target, times in found.items():
            store_onsets(con, rec.recording_id, times, track_of(rec.recording_id), target)
            report["onsets"] += len(times)
        report["computed"] += 1
        if report["computed"] % commit_every == 0:
            con.commit()
    con.commit()
    report["outside_raw"] = find.outside
    return report


# --- En amont : seuillage spectral, transformations et portes (DECISIONS n° 90, 103) --------------
#
# Le traitement du signal et le seuillage spectral ne font qu'un : les mêmes descripteurs du signal
# (énergie et contraste en bande, débuts de notes, rythme, persistance) servent là où
# `signal_processing.position` les place. En amont (`upstream`), avant l'encodeur :
# - transformations (le son donné à l'encodeur change → autre encodeur, stock `<nom>+<étiquette>`) :
#   `bandpass` (passe-bande à phase nulle), `denoise` (soustraction spectrale du fond médian) ;
# - portes (une fenêtre arrêtée n'est pas encodée ; score `GATED_SCORE`, jamais apprise ; un
#   positif arrêté compte comme manqué) : `band_energy`, `band_contrast` (calculées sur le son
#   de la fenêtre, comme les baselines), `notes`, `rhythm` (comptées sur les débuts de notes de
#   l'enregistrement, les mêmes qu'en parallèle : une seule détection partout).

TRANSFORMS = ("bandpass", "denoise")
GATES = ("band_energy", "band_contrast", "notes", "rhythm")
ONSET_GATES = ("notes", "rhythm")
FEATURES = TRANSFORMS + GATES
GATE_THRESHOLD_KEY = {
    "band_energy": "min_db",
    "band_contrast": "min_db",
    "notes": "min_count",
    "rhythm": "min_count",
}
GATE_DEFAULTS = {"band_energy": 6.0, "band_contrast": 3.0, "notes": 1, "rhythm": 1}
GATED_SCORE = -1.0e6  # score d'une fenêtre arrêtée : fini (les métriques refusent −inf)


def bandpass(wav: np.ndarray, sr: int, band_hz: tuple[float, float], order: int = 4) -> np.ndarray:
    """Passe-bande à phase nulle sur le dernier axe ; la borne haute est ramenée sous Nyquist."""
    low, high = float(band_hz[0]), min(float(band_hz[1]), 0.99 * sr / 2)
    if not 0 < low < high:
        raise ValueError(f"bande {band_hz} impossible à {sr} Hz")
    sos = butter(order, [low, high], btype="bandpass", fs=sr, output="sos")
    return sosfiltfilt(sos, np.asarray(wav, dtype=np.float64), axis=-1).astype(np.float32)


def denoise(
    wav: np.ndarray, sr: int, strength: float = 1.0, floor: float = 0.1, frame_s: float = 0.02
) -> np.ndarray:
    """Soustraction spectrale : |X| − strength × médiane de chaque fréquence, jamais sous
    `floor` × |X|. La phase est gardée. Fenêtre par fenêtre (dernier axe = temps)."""
    x = np.asarray(wav, dtype=np.float64)
    nperseg = int(2 ** round(np.log2(max(16, frame_s * sr))))
    if x.shape[-1] < nperseg:
        return x.astype(np.float32)
    noverlap = nperseg * 3 // 4
    _, _, spec = stft(x, fs=sr, nperseg=nperseg, noverlap=noverlap, axis=-1)
    magnitude = np.abs(spec)
    noise = np.median(magnitude, axis=-1, keepdims=True)
    cleaned = np.maximum(magnitude - strength * noise, floor * magnitude)
    _, y = istft(cleaned * np.exp(1j * np.angle(spec)), fs=sr, nperseg=nperseg, noverlap=noverlap)
    out = np.zeros_like(x)
    n = min(x.shape[-1], y.shape[-1])
    out[..., :n] = y[..., :n]
    return out.astype(np.float32)


@dataclass
class Upstream:
    """Fonctionnalités actives en amont et leurs réglages.

    `transforms` : {nom: réglages} dans l'ordre d'application ; `gates` : {nom: seuil} ;
    `signals` : {code de cible : réglages du signal} (`labels.signals_of`). Le stock
    d'embeddings est commun aux cibles : une fenêtre passe les portes dès qu'elle les passe
    pour une des cibles, jugée sur la bande, les notes et le rythme de chacune.
    """

    transforms: dict[str, dict[str, Any]] = field(default_factory=dict)
    gates: dict[str, float] = field(default_factory=dict)
    combine: str = "all"
    signals: dict[str, dict[str, Any]] = field(default_factory=dict)

    @property
    def active(self) -> bool:
        return bool(self.transforms or self.gates)

    def gate_signal(self) -> dict[str, Any]:
        """Réglages du signal des portes, dans l'identité d'un stock (`embed.stock_identity`) :
        ceux de la seule cible, tels qu'avant les cibles au pluriel (un stock déjà encodé
        reste valable), sinon {code : réglages}."""
        from kit.heads.baselines import SR, work_rate

        def one(signal: dict[str, Any]) -> dict[str, Any]:
            # B39 : fréquence de travail dite seulement si elle n'est pas celle d'avant
            rate = work_rate(signal) if signal.get("band_hz") else SR
            return dict(signal) | ({"work_hz": rate} if rate != SR else {})

        if len(self.signals) == 1:
            return one(next(iter(self.signals.values())))
        return {code: one(signal) for code, signal in self.signals.items()}

    def transform_tag(self) -> str:
        """Étiquette des transformations, ajoutée au nom de l'encodeur (« bp3-7k+dn1 »).
        Un ordre de filtre ou un plancher de débruitage hors défaut y entre aussi
        (« bp3-7k-o6 », « dn1-f0.2 ») : deux réglages, deux stocks (DECISIONS n° 143)."""
        parts = []
        for name, opts in self.transforms.items():
            if name == "bandpass":
                lo, hi = opts["band_hz"]
                order = int(opts.get("order", 4))
                parts.append(
                    f"bp{lo / 1000:g}-{hi / 1000:g}k" + (f"-o{order}" if order != 4 else "")
                )
            elif name == "denoise":
                floor = float(opts.get("floor", 0.1))
                suffix = f"-f{floor:g}" if abs(floor - 0.1) > 1e-12 else ""
                parts.append(f"dn{opts.get('strength', 1.0):g}{suffix}")
        return "+".join(parts)

    def gate_tag(self) -> str:
        """Étiquette des portes, ajoutée au nom du stock (« g-notes1-rhythm1-all »)."""
        if not self.gates:
            return ""
        body = "-".join(f"{name}{value:g}" for name, value in self.gates.items())
        return f"g-{body}-{self.combine}"

    def beyond(self, sr: int) -> bool:
        """Vrai si le passe-bande est impossible à cette f_e (`band_beyond` : borne basse
        au-dessus de 0,99 × f_e / 2, B37) : le fichier ne contient pas la bande, l'encodage
        l'écarte (`EmbedReport.beyond_band`) au lieu de s'arrêter sur lui."""
        opts = self.transforms.get("bandpass")
        return opts is not None and band_beyond(opts["band_hz"], sr)

    def transform(self, wav: np.ndarray, sr: int) -> np.ndarray:
        for name, opts in self.transforms.items():
            if name == "bandpass":
                wav = bandpass(wav, sr, tuple(opts["band_hz"]), int(opts.get("order", 4)))
            elif name == "denoise":
                wav = denoise(
                    wav, sr, float(opts.get("strength", 1.0)), float(opts.get("floor", 0.1))
                )
        return np.asarray(wav, dtype=np.float32)

    def passes(self, values: pd.DataFrame) -> np.ndarray:
        """Fenêtres qui passent les portes actives (toutes si aucune porte)."""
        return gate_mask(values, self.gates, self.combine)


def gate_mask(values: pd.DataFrame, gates: dict[str, float], combine: str = "all") -> np.ndarray:
    """Vrai si la fenêtre passe : valeur ≥ seuil pour toutes (`all`) ou une (`any`) des portes.
    Une valeur manquante (NaN) laisse passer : dans le doute, on encode."""
    if combine not in ("all", "any"):
        raise ValueError(f"combinaison inconnue : {combine!r} (all ou any)")
    if not gates:
        return np.ones(len(values), dtype=bool)
    checks = [
        (values[name].isna() | (values[name] >= threshold)).to_numpy()
        for name, threshold in gates.items()
    ]
    return np.logical_and.reduce(checks) if combine == "all" else np.logical_or.reduce(checks)


def _upstream_section(cfg: dict) -> dict:
    """`signal_processing.upstream` ; une ancienne config à section `prefilter` reste lue."""
    section = (cfg.get("signal_processing", {}) or {}).get("upstream")
    return (section if section is not None else cfg.get("prefilter", {})) or {}


def upstream_from_cfg(cfg: dict, only: str | list[str] | None = None) -> Upstream:
    """Fonctionnalités amont activées (`enabled`) dans `signal_processing.upstream`.

    `only` (option `--upstream`) remplace les interrupteurs : liste de noms (« bandpass,notes »)
    ou « none » ; les réglages (bande, seuils) restent ceux de la config. ValueError si la
    porte `band_contrast` est active pour une cible sans bande voisine (`baselines.
    contrast_bands`) : son contraste vaudrait NaN et laisserait tout passer.
    """
    section = _upstream_section(cfg)
    gate_section = section.get("gates", {}) or {}
    if only is not None:
        names = [n.strip() for n in (only.split(",") if isinstance(only, str) else only)]
        names = [n for n in names if n and n != "none"]
        unknown = sorted(set(names) - set(FEATURES))
        if unknown:
            raise ValueError(f"fonctionnalités inconnues : {unknown} (connues : {FEATURES})")
        enabled = set(names)
    else:
        enabled = {n for n in TRANSFORMS if (section.get(n) or {}).get("enabled")}
        enabled |= {n for n in GATES if (gate_section.get(n) or {}).get("enabled")}
    defaults = {
        "bandpass": {"band_hz": targets_band(cfg), "order": 4},
        "denoise": {"strength": 1.0, "floor": 0.1},
    }
    transforms = {
        n: defaults[n] | {k: v for k, v in (section.get(n) or {}).items() if k != "enabled"}
        for n in TRANSFORMS
        if n in enabled
    }
    gates = {n: gate_threshold(cfg, n) for n in GATES if n in enabled}
    from kit.inputs.labels import signals_of

    signals = signals_of(cfg)
    if "band_contrast" in gates:
        from kit.heads.baselines import contrast_bands

        # Sans bande voisine, le contraste vaut NaN et la porte laisserait tout passer.
        flat = [code for code, signal in signals.items() if not contrast_bands(signal)[1]]
        if flat:
            raise ValueError(
                f"porte band_contrast : pas de bande voisine pour {', '.join(flat)} (note trop "
                "large ou trop près de 0 Hz et de la moitié de la fréquence de travail, "
                "`baselines.work_rate`) ; donner `flanks_hz` dans le bloc "
                "`signal` de la cible, ou couper la porte"
            )
    return Upstream(transforms, gates, str(gate_section.get("combine", "all")), signals)


def targets_band(cfg: dict) -> list[float]:
    """Bande du passe-bande en amont quand `signal_processing.upstream.bandpass.band_hz` n'est
    pas donnée : l'enveloppe des bandes de toutes les cibles (`labels.signals_of`), du plus bas
    au plus haut. Le stock d'embeddings est commun aux cibles : aucune ne doit perdre sa bande.
    Limite : un Butterworth d'ordre 4 atténue de 3 dB aux bornes ; une marge (Blanci : 3–7 kHz
    autour de 4,4–5,5 kHz, écrite dans son detecteur.yaml) s'écrit dans `band_hz`."""
    from kit.inputs.labels import signals_of

    bands = [signal["band_hz"] for signal in signals_of(cfg).values()]
    return [min(b[0] for b in bands), max(b[1] for b in bands)]


def gate_threshold(cfg: dict, name: str) -> float:
    """Seuil de la porte `name` dans la config (défaut `GATE_DEFAULTS`)."""
    gate_section = _upstream_section(cfg).get("gates", {}) or {}
    return float((gate_section.get(name) or {}).get(GATE_THRESHOLD_KEY[name], GATE_DEFAULTS[name]))


def onset_gates(cfg: dict) -> tuple[dict[str, float], str]:
    """Portes « notes » et « rhythm » du module en amont, pour la chaîne de décision (fusion,
    score) : celles activées, sinon `notes` à son seuil (un module en amont sans porte de
    rythme activée garde au moins celle-là)."""
    upstream = upstream_from_cfg(cfg)
    gates = {n: v for n, v in upstream.gates.items() if n in ONSET_GATES}
    return (gates or {"notes": gate_threshold(cfg, "notes")}), upstream.combine


def onset_counts(
    windows: pd.DataFrame, onsets: dict[str, np.ndarray], ioi_range_s: tuple[float, float]
) -> pd.DataFrame:
    """Débuts de notes (`notes`) et intervalles dans la plage d'une cible (`rhythm`,
    `ioi_range_s` de ses réglages du signal) dans chaque fenêtre (recording_id, offset_s, dur_s),
    à partir des débuts de notes de l'enregistrement pour cette cible. NaN sans débuts de notes
    calculés (une porte laisse alors passer)."""
    rows = []
    for rid, offset, dur in zip(
        windows["recording_id"], windows["offset_s"], windows["dur_s"], strict=True
    ):
        times = onsets.get(rid)
        if times is None:
            rows.append((np.nan, np.nan))
            continue
        inside = np.sort(times[(times >= offset) & (times < offset + dur)])
        iois = np.diff(inside)
        rhythm = ((iois >= ioi_range_s[0]) & (iois <= ioi_range_s[1])).sum()
        rows.append((float(len(inside)), float(rhythm)))
    return pd.DataFrame(rows, columns=list(ONSET_GATES), index=windows.index)


def gate_values(
    windows: np.ndarray,
    sr: int,
    signal_cfg: dict,
    offsets_s: np.ndarray | None = None,
    onsets: np.ndarray | None = None,
    dur_s: float | None = None,
) -> pd.DataFrame:
    """Valeurs des quatre portes pour un lot de fenêtres (n, échantillons), à la f_e native,
    selon les réglages du signal d'une cible (`signal_cfg`, `labels.signal_of`).

    Énergie et contraste : calculés sur le son de chaque fenêtre, comme les baselines (bandes
    voisines de la cible, `baselines.contrast_bands` ; contraste NaN sans elles). Notes et
    rythme : comptés sur les débuts de notes de l'enregistrement (`onsets`, avec `offsets_s` et
    `dur_s` des fenêtres) — les mêmes que le module en parallèle ; à défaut, détectés dans la
    fenêtre seule.
    """
    from kit.heads.baselines import window_features

    rows = []
    for wav in np.atleast_2d(np.asarray(windows, dtype=np.float32)):
        fixed = window_features(wav, sr, signal_cfg).fixed
        rows.append(
            {
                "band_energy": fixed["band_energy"],
                "band_contrast": fixed["band_contrast"],
                "notes": fixed["notes"],
                "rhythm": float(np.floor(fixed["rhythm"])),  # intervalles dans la plage
            }
        )
    values = pd.DataFrame(rows, columns=list(GATES))
    if onsets is not None and offsets_s is not None and len(values):
        placed = pd.DataFrame(
            {"recording_id": "r", "offset_s": np.asarray(offsets_s, dtype=float), "dur_s": dur_s}
        )
        counts = onset_counts(
            placed, {"r": np.asarray(onsets, dtype=float)}, tuple(signal_cfg["ioi_range_s"])
        )
        values[list(ONSET_GATES)] = counts.to_numpy()
    return values


GATE_GRIDS = {
    "band_energy": (0.0, 3.0, 6.0, 9.0, 12.0, 15.0),
    "band_contrast": (0.0, 1.5, 3.0, 4.5, 6.0, 9.0),
    "notes": (1, 2, 3, 4),
    "rhythm": (1, 2, 3),
}


def gate_sweep(
    values: pd.DataFrame,
    y: np.ndarray,
    recordings: np.ndarray,
    grids: dict[str, tuple[float, ...]] | None = None,
) -> pd.DataFrame:
    """Une ligne par (porte, seuil) : fenêtres arrêtées (part des négatifs, calcul économisé),
    positifs perdus (fenêtres et enregistrements), rappel plafond.

    Un enregistrement positif est perdu si **toutes** ses fenêtres positives sont arrêtées : il
    ne peut plus être détecté, quel que soit l'encodeur.
    """
    from kit.evaluation.evaluate import wilson_interval

    y = np.asarray(y).astype(int)
    recordings = np.asarray(recordings)
    grids = grids or GATE_GRIDS
    rows = []
    positive_recordings = np.unique(recordings[y == 1])
    for name, thresholds in grids.items():
        for threshold in thresholds:
            passed = gate_mask(values, {name: threshold})
            rows.append(_sweep_row(name, threshold, passed, y, recordings, positive_recordings))
    table = pd.DataFrame(rows)
    lo_hi = [
        wilson_interval(int(k), int(n))
        for k, n in zip(table["pos_recordings_kept"], table["pos_recordings"], strict=True)
    ]
    table["recall_ceiling_lo"] = [lo for lo, _ in lo_hi]
    table["recall_ceiling_hi"] = [hi for _, hi in lo_hi]
    return table


def _sweep_row(name, threshold, passed, y, recordings, positive_recordings) -> dict[str, Any]:
    kept_recordings = set(recordings[(y == 1) & passed])
    n_kept = sum(r in kept_recordings for r in positive_recordings)
    negatives = y == 0
    return {
        "gate": name,
        "threshold": float(threshold),
        "neg_stopped": float((~passed[negatives]).mean()) if negatives.any() else float("nan"),
        "pos_windows_lost": int(((y == 1) & ~passed).sum()),
        "pos_windows": int((y == 1).sum()),
        "pos_recordings_kept": int(n_kept),
        "pos_recordings": int(len(positive_recordings)),
        "recall_ceiling": n_kept / len(positive_recordings)
        if len(positive_recordings)
        else float("nan"),
    }


def apply_gate(scores: np.ndarray, passed: np.ndarray) -> np.ndarray:
    """Scores après la porte : une fenêtre arrêtée prend `GATED_SCORE`."""
    out = np.asarray(scores, dtype=float).copy()
    out[~np.asarray(passed, dtype=bool)] = GATED_SCORE
    return out
