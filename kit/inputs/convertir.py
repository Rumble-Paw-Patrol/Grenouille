"""Conversion en WAV, à l'entrée, des fichiers audio que l'inventaire ne lit pas.

L'inventaire ne prend que le WAV et le FLAC (`ingest.AUDIO_SUFFIXES`), ce qu'écrivent les
enregistreurs de terrain. Un son d'une autre source (MP3 d'un site naturaliste, OGG, AIFF…)
est converti une fois, ici, plutôt que lu directement partout dans le kit. Essais du
11/12/2026 sur 10 MP3 réels (libsndfile 1.2.0) : la durée annoncée par l'en-tête était fausse
pour 2 fichiers (jusqu'à 0,13 s de trop), et 0,5 % des sauts à une position (`SoundFile.seek`,
utilisé par le poste, le paquet, les baselines…) donnaient des échantillons différents du
décodage entier sur les 37 premières ms. Le WAV écrit ici vient du décodage entier : vraie
durée, et des sauts exacts ensuite.

L'original n'est jamais modifié ni déplacé. Le WAV garde son origine dans le commentaire de son
en-tête (`ICMT`, `conversion_comment`) : format, perte ou non, nom et empreinte SHA-256 de
l'original. L'inventaire la relit et pose le drapeau `lossy_source` sur un son issu d'un
format avec perte : la compression ne s'annule pas en convertissant, et entraînement et test
doivent pouvoir séparer ces sons des enregistrements de terrain. `conversions.csv`, à la racine
de la destination, récapitule les conversions (réécrit d'après les commentaires des WAV).

Formats que libsndfile ne lit pas (M4A, AAC, WMA… des téléphones) : décodés par ffmpeg s'il est
sur la machine (`external_decoder` : le PATH, ou le paquet Python imageio-ffmpeg ; rien n'est
téléchargé ici), sinon signalés, pas convertis. Leur WAV est toujours dit avec perte : le rare
M4A sans perte (ALAC) l'est aussi, une remarque de trop plutôt qu'une de moins.
"""

from __future__ import annotations

import csv
import hashlib
import io
import re
import shutil
import subprocess
import tempfile
from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import soundfile as sf

from kit.core.audio import BLOCK_FRAMES
from kit.inputs.ingest import AUDIO_SUFFIXES, natural_key, read_wav_comment

# Formats avec perte lus par libsndfile.
LOSSY_SUFFIXES = (".mp3", ".ogg", ".oga", ".opus")
# Formats sans perte lus par libsndfile mais pas par l'inventaire.
LOSSLESS_SUFFIXES = (".aif", ".aiff", ".aifc", ".caf", ".w64", ".rf64")
CONVERTIBLE_SUFFIXES = LOSSY_SUFFIXES + LOSSLESS_SUFFIXES
# Formats audio courants que libsndfile ne lit pas : décodés par ffmpeg s'il est là.
UNREADABLE_SUFFIXES = (".m4a", ".aac", ".wma", ".mp4", ".amr", ".3gp", ".webm")
MANIFEST = "conversions.csv"
WAV_MAX_BYTES = 2**32 - 2**16  # un WAV écrit sa taille sur 32 bits ; 64 Kio pour l'en-tête
MARKER = "kit:converti"
_FIELDS = re.compile(r"(\w+)=(\S+)")
# Sous-types gardés tels quels pour un original sans perte ; les autres passent en 24 bits.
_SAMPLE_BYTES = {"PCM_16": 2, "PCM_24": 3, "PCM_32": 4, "FLOAT": 4, "DOUBLE": 8}
_KEPT_SUBTYPES = tuple(_SAMPLE_BYTES)


@dataclass
class ConversionReport:
    converted: list[tuple[str, str]] = field(default_factory=list)  # (original, WAV)
    skipped: list[str] = field(default_factory=list)  # WAV déjà là (sans --force)
    native: list[str] = field(default_factory=list)  # WAV, FLAC : déjà lus par l'inventaire
    unreadable: list[str] = field(default_factory=list)  # M4A, AAC… sans ffmpeg
    errors: list[tuple[str, str]] = field(default_factory=list)


def external_decoder() -> list[str] | None:
    """Commande de ffmpeg : celui du PATH, sinon celui du paquet Python imageio-ffmpeg s'il est
    dans l'environnement ; None sans l'un ni l'autre."""
    found = shutil.which("ffmpeg")
    if found is None:
        try:
            import imageio_ffmpeg

            found = imageio_ffmpeg.get_ffmpeg_exe()
        except (ImportError, RuntimeError):  # paquet absent, ou sans binaire pour ce système
            return None
    return [str(found)]


def decode_external(source: Path, decoder: list[str] | None = None) -> tuple[np.ndarray, int]:
    """(échantillons, f_e) de la première piste sonore d'un fichier que libsndfile ne lit pas,
    décodée en 16 bits par ffmpeg (`external_decoder` par défaut) à sa f_e et avec ses pistes.
    `ValueError` sans ffmpeg, ou avec son message si le fichier n'est pas lisible."""
    decoder = decoder or external_decoder()
    if decoder is None:
        raise ValueError("ffmpeg introuvable (PATH ou paquet Python imageio-ffmpeg)")
    with tempfile.TemporaryDirectory() as folder:
        wav = Path(folder) / "son.wav"
        done = subprocess.run(
            [*decoder, "-v", "error", "-nostdin", "-y", "-i", str(Path(source).resolve()),
             "-map", "0:a:0", "-c:a", "pcm_s16le", str(wav)],
            capture_output=True, text=True, encoding="utf-8", errors="replace", check=False,
        )  # fmt: skip
        if done.returncode or not wav.is_file():
            lines = done.stderr.strip().splitlines()
            raise ValueError(f"ffmpeg : {lines[-1] if lines else 'rien décodé'}")
        return sf.read(wav, dtype="float32", always_2d=True)


def conversion_comment(source: Path, kind: str, subtype: str, sha256: str) -> str:
    """Commentaire du WAV : « kit:converti format=MP3 sous_type=MPEG_LAYER_III perte=oui
    sha256=… original=<nom> ». Le nom de l'original vient en dernier : il peut avoir des
    espaces."""
    suffix = source.suffix.lower()
    lossy = "oui" if suffix in LOSSY_SUFFIXES + UNREADABLE_SUFFIXES else "non"
    return (
        f"{MARKER} format={kind} sous_type={subtype} perte={lossy} "
        f"sha256={sha256} original={source.name}"
    )


def parse_conversion(comment: str | None) -> dict[str, str] | None:
    """Champs d'un commentaire `conversion_comment` (format, sous_type, perte, sha256,
    original), ou None si le WAV n'a pas été converti par le kit."""
    if not comment or not comment.startswith(MARKER):
        return None
    head, _, original = comment.partition(" original=")
    return dict(_FIELDS.findall(head)) | {"original": original}


def is_lossy_conversion(comment: str | None) -> bool:
    """Vrai pour un WAV converti par le kit depuis un format avec perte."""
    fields = parse_conversion(comment)
    return fields is not None and fields.get("perte") == "oui"


def convert_file(source: Path, target: Path, decoder: list[str] | None = None) -> None:
    """Décode tout `source` et écrit `target` (WAV) : 16 bits depuis un format avec perte,
    le sous-type d'origine sinon (24 bits s'il n'existe pas en WAV). Un format que libsndfile ne
    lit pas (M4A…) passe par ffmpeg (`decode_external`). Écrit d'abord un fichier
    temporaire, renommé à la fin : une conversion interrompue ne laisse pas de WAV tronqué.
    Décodé et écrit par blocs (24 h de MP3 : 31 Gio d'un seul tenant) ; au-delà de
    `WAV_MAX_BYTES`, `ValueError` : couper l'original."""
    # Tout est lu depuis les octets : par son chemin, libsndfile prend le « ._a.mp3 » qu'un Mac
    # laisse à côté de « a.mp3 » pour le son lui-même (« bad data offset », 14/12/2026).
    data = source.read_bytes()
    suffix = source.suffix.lower()
    if suffix in UNREADABLE_SUFFIXES:
        kind, coding, subtype = suffix[1:].upper(), "ffmpeg", "PCM_16"
        audio, rate = decode_external(source, decoder)
        _write_wav(target, [audio], rate, audio.shape[1], subtype, source, kind, coding, data)
    else:
        info = sf.info(io.BytesIO(data))
        kind, coding = info.format, info.subtype
        lossy = suffix in LOSSY_SUFFIXES
        subtype = "PCM_16" if lossy else (coding if coding in _KEPT_SUBTYPES else "PCM_24")
        dtype = "float32" if lossy else "float64"
        with sf.SoundFile(io.BytesIO(data)) as f:
            blocks = f.blocks(blocksize=BLOCK_FRAMES, dtype=dtype, always_2d=True)
            _write_wav(
                target, blocks, f.samplerate, f.channels, subtype, source, kind, coding, data
            )


def _write_wav(
    target: Path,
    blocks: Iterable[np.ndarray],
    rate: int,
    channels: int,
    subtype: str,
    source: Path,
    kind: str,
    coding: str,
    data: bytes,
) -> None:
    """Écrit `blocks` dans `target` avec le commentaire de conversion, par un fichier temporaire
    effacé en cas d'échec."""
    target.parent.mkdir(parents=True, exist_ok=True)
    partial = target.with_name(target.name + ".partiel")
    frame_bytes = channels * _SAMPLE_BYTES[subtype]
    written = 0
    try:
        with sf.SoundFile(partial, "w", rate, channels, subtype, format="WAV") as out:
            sha256 = hashlib.sha256(data).hexdigest()
            out.comment = conversion_comment(source, kind, coding, sha256)
            for block in blocks:
                written += len(block) * frame_bytes
                if written > WAV_MAX_BYTES:
                    raise ValueError("plus de 4 Gio une fois en WAV : couper l'original d'abord")
                out.write(block)
        partial.replace(target)
    except BaseException:
        partial.unlink(missing_ok=True)
        raise


def _is_converted(wav: Path) -> bool:
    """`wav` vient-il d'une conversion du kit ? Faux dans le doute (fichier illisible)."""
    try:
        return parse_conversion(read_wav_comment(wav)) is not None
    except OSError:
        return False


def convert_folder(source: Path, target: Path, force: bool = False) -> ConversionReport:
    """Convertit en WAV tout fichier de `source` (sous-dossiers compris) d'un format que
    l'inventaire ne lit pas, à la même place sous `target`, puis réécrit `target/conversions.csv`.
    Un WAV déjà là n'est pas refait, sauf `force`. Un WAV déjà là qui ne vient pas d'une
    conversion du kit (enregistrement de terrain du même nom, commentaire absent ou illisible)
    n'est jamais écrasé, même avec `force` : c'est une erreur. Deux originaux de même nom dans le
    même dossier (« a.mp3 », « a.ogg ») : le second est une erreur, jamais un écrasement."""
    source, target = Path(source), Path(target)
    if not source.is_dir():
        raise FileNotFoundError(f"dossier introuvable : {source}")
    report = ConversionReport()
    decoder = external_decoder()
    written: dict[Path, str] = {}
    for path in sorted(source.rglob("*"), key=natural_key):
        if not path.is_file() or path.name.startswith("."):
            continue
        rel = path.relative_to(source)
        suffix = path.suffix.lower()
        if suffix in AUDIO_SUFFIXES:
            report.native.append(rel.as_posix())
            continue
        if suffix in UNREADABLE_SUFFIXES and decoder is None:
            report.unreadable.append(rel.as_posix())
            continue
        if suffix not in CONVERTIBLE_SUFFIXES + UNREADABLE_SUFFIXES:
            continue
        wav = target / rel.with_suffix(".wav")
        if wav in written:
            report.errors.append((rel.as_posix(), f"même nom que {written[wav]}"))
            continue
        written[wav] = rel.as_posix()
        if wav.exists() and not _is_converted(wav):
            why = f"{wav.name} existe déjà et ne vient pas du kit : laissé tel quel, pas converti"
            report.errors.append((rel.as_posix(), why))
            continue
        if wav.exists() and not force:
            report.skipped.append(rel.as_posix())
            continue
        try:
            convert_file(path, wav, decoder)
        except Exception as exc:  # fichier tronqué ou illisible : signalé, pas bloquant
            report.errors.append((rel.as_posix(), f"{type(exc).__name__}: {exc}"))
            continue
        report.converted.append((rel.as_posix(), wav.relative_to(target).as_posix()))
    if target.is_dir():
        write_manifest(target)
    return report


def write_manifest(target: Path) -> Path | None:
    """`conversions.csv` de `target` : une ligne par WAV converti par le kit (lu dans son
    commentaire), avec sa durée, sa fréquence et ses pistes ; None s'il n'y en a aucun."""
    rows = []
    for wav in sorted(target.rglob("*"), key=natural_key):
        if not wav.is_file() or wav.suffix.lower() != ".wav":
            continue
        fields = parse_conversion(read_wav_comment(wav))
        if fields is None:
            continue
        info = sf.info(wav)
        rows.append(
            {
                "wav": wav.relative_to(target).as_posix(),
                "original": fields.get("original", ""),
                "format": fields.get("format", ""),
                "sous_type": fields.get("sous_type", ""),
                "perte": fields.get("perte", ""),
                "sha256_original": fields.get("sha256", ""),
                "duree_s": round(info.frames / info.samplerate, 3),
                "frequence_hz": info.samplerate,
                "pistes": info.channels,
            }
        )
    if not rows:
        return None
    path = target / MANIFEST
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    return path
