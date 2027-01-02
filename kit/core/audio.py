"""Décodage (forme d'onde float32 mono, f_e native) et rééchantillonnage.

Le spectrogramme n'est jamais calculé ici : chaque encodeur calcule le sien (§4).
"""

from __future__ import annotations

from math import gcd
from pathlib import Path
from typing import BinaryIO

import numpy as np
import soundfile as sf
from scipy.signal import resample_poly


class MissingTrack(ValueError):
    """Piste demandée que le fichier n'a pas (parc mixte : `audio.channel: 2` sur un stéréo)."""


def pick_channel(wav: np.ndarray, channel: int | str) -> np.ndarray:
    """La lecture partagée d'une piste (F60 de l'audit de portabilité) : `wav` (échantillons ×
    pistes) → une piste (0, 1, 2…) ou la moyenne de **toutes** les pistes (« mean »). Un
    fichier mono donne son unique piste, quel que soit `channel`. `MissingTrack` pour une piste
    que le fichier n'a pas. L'encodage (`load_audio`), les baselines, les détecteurs sans
    encodeur et les portes (`baselines.read_windows`) lisent tous par elle."""
    wav = np.asarray(wav)
    if wav.ndim == 1:
        return wav
    if channel == "mean":
        return wav.mean(axis=1)
    if wav.shape[1] == 1:
        return wav[:, 0]
    if isinstance(channel, str) and channel.isdigit():
        channel = int(channel)
    if not isinstance(channel, (int, np.integer)) or not 0 <= channel < wav.shape[1]:
        raise MissingTrack(f"canal {channel!r} absent : le fichier en a {wav.shape[1]}")
    return wav[:, channel]


def finite(wav: np.ndarray) -> np.ndarray:
    """`wav`, ses échantillons qui ne sont pas des nombres (NaN, infinis : WAV en virgule
    flottante abîmé ou mal exporté) remplacés par 0. Un seul rendait toute la fenêtre NaN dans le
    stock, et plus aucune tête du projet n'apprenait. Rend le tableau reçu s'il n'y en a pas : un
    son codé en entiers (WAV 16 ou 24 bits, FLAC) n'en a jamais. Le contrôle audio range leur
    part et écarte un fichier qui en a trop (`inputs.qc.INVALID_MAX`)."""
    good = np.isfinite(wav)
    return wav if good.all() else np.where(good, wav, np.zeros((), dtype=wav.dtype))


BLOCK_FRAMES = 1 << 20  # trames lues à la fois d'un fichier à plusieurs pistes (`load_audio`)


def invalid_fraction(source: Path | BinaryIO, channel: int | str = 0) -> float:
    """Part des échantillons d'une piste qui ne sont pas des nombres (« mean » : moyenne des parts
    de toutes les pistes), lue par blocs : `load_audio` rend le son déjà corrigé (`finite`). 0
    sans rien lire pour un son qui n'est pas codé en virgule flottante."""
    with sf.SoundFile(source) as f:
        if f.subtype not in ("FLOAT", "DOUBLE"):
            return 0.0
        bad, count = 0.0, 0
        for block in f.blocks(blocksize=BLOCK_FRAMES, dtype="float32", always_2d=True):
            bad += float(pick_channel(~np.isfinite(block), channel).sum())
            count += len(block)
    return bad / count if count else 0.0


def load_audio(source: Path | BinaryIO, channel: int | str = "mean") -> tuple[np.ndarray, int]:
    """Lit un fichier audio entier, mono : un canal (0, 1…) ou la moyenne de toutes les pistes
    (« mean »), par `pick_channel`.

    Les Song Meter du projet enregistrent deux micros distincts, à 6 et 18 dB de gain
    (DECISIONS n° 50) : les moyenner mélange deux points d'écoute et hérite des saturations du
    micro le plus amplifié. Un fichier mono est lu tel quel, quel que soit `channel`.

    Un fichier à plusieurs pistes est lu par blocs de `BLOCK_FRAMES` trames, dont on ne garde
    que la piste voulue (B9 de l'audit de portabilité : un hydrophone à 4 pistes à 96 kHz en
    fichiers d'1 h tenait les 4 pistes en float32, 5,5 Go, pour n'en garder qu'une). Mêmes
    valeurs qu'une lecture entière, à l'échantillon près. Un échantillon qui n'est pas un nombre
    est lu comme un zéro (`finite`).
    """
    with sf.SoundFile(source) as f:
        sr, width = f.samplerate, f.channels
        if width == 1:
            return finite(f.read(dtype="float32", always_2d=True)[:, 0]), sr
        pick_channel(np.zeros((1, width), dtype=np.float32), channel)  # MissingTrack d'abord
        out = np.empty(max(int(f.frames), 0), dtype=np.float32)
        extra: list[np.ndarray] = []  # trames au-delà de celles annoncées (formats compressés)
        pos = 0
        for block in f.blocks(blocksize=BLOCK_FRAMES, dtype="float32", always_2d=True):
            part = pick_channel(finite(block), channel)
            room = min(len(part), len(out) - pos)
            out[pos : pos + room] = part[:room]
            pos += room
            if room < len(part):
                extra.append(np.array(part[room:], dtype=np.float32))
    wav = out[:pos] if pos < len(out) else out
    return (np.concatenate([wav, *extra]) if extra else wav), sr


def load_slice(
    source: Path | BinaryIO, start: int, stop: int, channel: int | str = "mean"
) -> np.ndarray:
    """Trames `start` à `stop` (exclue ; bornées au fichier) d'une piste, en float32 : mêmes
    valeurs que `load_audio(source, channel)[0][start:stop]`, sans lire le reste. Pour
    l'encodage par tranches des très longs fichiers (`embed.LONG_BYTES`, B9 de l'audit de
    portabilité)."""
    with sf.SoundFile(source) as f:
        start, stop = max(start, 0), min(stop, int(f.frames))
        out = np.empty(max(stop - start, 0), dtype=np.float32)
        f.seek(min(start, int(f.frames)))
        pos = 0
        while pos < len(out):
            block = f.read(min(BLOCK_FRAMES, len(out) - pos), dtype="float32", always_2d=True)
            if not len(block):  # fichier plus court que son en-tête
                raise sf.SoundFileRuntimeError(
                    f"fin de fichier à la trame {start + pos}, {stop} attendue"
                )
            out[pos : pos + len(block)] = pick_channel(finite(block), channel)
            pos += len(block)
    return out


def resample(wav: np.ndarray, sr: int, target_sr: int) -> np.ndarray:
    """Rééchantillonnage polyphase avec filtre anti-repliement (scipy), le long du dernier
    axe : un signal, ou un lot de fenêtres (chacune comme si elle était seule)."""
    if sr == target_sr:
        return np.asarray(wav, dtype=np.float32)
    g = gcd(sr, target_sr)
    return resample_poly(wav, target_sr // g, sr // g, axis=-1).astype(np.float32)


def cut_windows(wav: np.ndarray, sr: int, windows: list[tuple[float, float]]) -> np.ndarray:
    """Découpe les fenêtres (offset_s, dur_s) de même durée ; complète la fin par des zéros."""
    durations = {round(dur, 6) for _, dur in windows}
    if len(durations) != 1:
        raise ValueError(f"fenêtres de durées différentes : {sorted(durations)}")
    n = round(windows[0][1] * sr)
    out = np.zeros((len(windows), n), dtype=np.float32)
    for i, (offset, _) in enumerate(windows):
        start = round(offset * sr)
        chunk = wav[start : start + n]
        out[i, : len(chunk)] = chunk
    return out
