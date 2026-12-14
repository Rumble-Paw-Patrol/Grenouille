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

Formats que libsndfile ne lit pas (M4A, AAC, WMA… des téléphones) : signalés, pas convertis ;
les passer d'abord en WAV ou en FLAC avec un autre outil.
"""

from __future__ import annotations

import csv
import hashlib
import io
import re
from dataclasses import dataclass, field
from pathlib import Path

import soundfile as sf

from kit.inputs.ingest import AUDIO_SUFFIXES, natural_key, read_wav_comment

# Formats avec perte lus par libsndfile.
LOSSY_SUFFIXES = (".mp3", ".ogg", ".oga", ".opus")
# Formats sans perte lus par libsndfile mais pas par l'inventaire.
LOSSLESS_SUFFIXES = (".aif", ".aiff", ".aifc", ".caf", ".w64", ".rf64")
CONVERTIBLE_SUFFIXES = LOSSY_SUFFIXES + LOSSLESS_SUFFIXES
# Formats audio courants que libsndfile ne lit pas.
UNREADABLE_SUFFIXES = (".m4a", ".aac", ".wma", ".mp4", ".amr", ".3gp", ".webm")
MANIFEST = "conversions.csv"
MARKER = "kit:converti"
_FIELDS = re.compile(r"(\w+)=(\S+)")
# Sous-types gardés tels quels pour un original sans perte ; les autres passent en 24 bits.
_KEPT_SUBTYPES = ("PCM_16", "PCM_24", "PCM_32", "FLOAT", "DOUBLE")


@dataclass
class ConversionReport:
    converted: list[tuple[str, str]] = field(default_factory=list)  # (original, WAV)
    skipped: list[str] = field(default_factory=list)  # WAV déjà là (sans --force)
    native: list[str] = field(default_factory=list)  # WAV, FLAC : déjà lus par l'inventaire
    unreadable: list[str] = field(default_factory=list)  # M4A, AAC… : autre outil
    errors: list[tuple[str, str]] = field(default_factory=list)


def conversion_comment(source: Path, info: sf._SoundFileInfo, sha256: str) -> str:
    """Commentaire du WAV : « kit:converti format=MP3 sous_type=MPEG_LAYER_III perte=oui
    sha256=… original=<nom> ». Le nom de l'original vient en dernier : il peut avoir des
    espaces."""
    lossy = "oui" if source.suffix.lower() in LOSSY_SUFFIXES else "non"
    return (
        f"{MARKER} format={info.format} sous_type={info.subtype} perte={lossy} "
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


def convert_file(source: Path, target: Path) -> None:
    """Décode tout `source` et écrit `target` (WAV) : 16 bits depuis un format avec perte,
    le sous-type d'origine sinon (24 bits s'il n'existe pas en WAV). Écrit d'abord un fichier
    temporaire, renommé à la fin : une conversion interrompue ne laisse pas de WAV tronqué."""
    # Tout est lu depuis les octets : par son chemin, libsndfile prend le « ._a.mp3 » qu'un Mac
    # laisse à côté de « a.mp3 » pour le son lui-même (« bad data offset », 14/12/2026).
    data = source.read_bytes()
    info = sf.info(io.BytesIO(data))
    lossy = source.suffix.lower() in LOSSY_SUFFIXES
    subtype = "PCM_16" if lossy else (info.subtype if info.subtype in _KEPT_SUBTYPES else "PCM_24")
    audio, rate = sf.read(io.BytesIO(data), dtype="float32" if lossy else "float64", always_2d=True)
    target.parent.mkdir(parents=True, exist_ok=True)
    partial = target.with_name(target.name + ".partiel")
    with sf.SoundFile(partial, "w", rate, audio.shape[1], subtype, format="WAV") as out:
        out.comment = conversion_comment(source, info, hashlib.sha256(data).hexdigest())
        out.write(audio)
    partial.replace(target)


def convert_folder(source: Path, target: Path, force: bool = False) -> ConversionReport:
    """Convertit en WAV tout fichier de `source` (sous-dossiers compris) d'un format que
    l'inventaire ne lit pas, à la même place sous `target`, puis réécrit `target/conversions.csv`.
    Un WAV déjà là n'est pas refait, sauf `force`. Deux originaux de même nom dans le même
    dossier (« a.mp3 », « a.ogg ») : le second est une erreur, jamais un écrasement."""
    source, target = Path(source), Path(target)
    if not source.is_dir():
        raise FileNotFoundError(f"dossier introuvable : {source}")
    report = ConversionReport()
    written: dict[Path, str] = {}
    for path in sorted(source.rglob("*"), key=natural_key):
        if not path.is_file() or path.name.startswith("."):
            continue
        rel = path.relative_to(source)
        suffix = path.suffix.lower()
        if suffix in AUDIO_SUFFIXES:
            report.native.append(rel.as_posix())
            continue
        if suffix in UNREADABLE_SUFFIXES:
            report.unreadable.append(rel.as_posix())
            continue
        if suffix not in CONVERTIBLE_SUFFIXES:
            continue
        wav = target / rel.with_suffix(".wav")
        if wav in written:
            report.errors.append((rel.as_posix(), f"même nom que {written[wav]}"))
            continue
        written[wav] = rel.as_posix()
        if wav.exists() and not force:
            report.skipped.append(rel.as_posix())
            continue
        try:
            convert_file(path, wav)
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
