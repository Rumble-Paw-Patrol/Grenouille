"""Inventaire des enregistrements : scan récursif, en-têtes, nommage Song Meter et AudioMoth, QC.

Le micro est le numéro de série de l'enregistreur (GUANO, sinon préfixe du nom de fichier :
`2LA00001_20260101_060000.wav` → `2LA00001`). Le site est donné à l'inventaire (`--site`),
ou lu dans l'arborescence <racine>/<jeu>/<site>/<micro>/ si elle est respectée.
Un AudioMoth nomme ses fichiers `AAAAMMJJ_HHMMSS.WAV` (sans préfixe de série, heure en UTC par
défaut) et écrit l'heure et son fuseau dans le commentaire de l'en-tête WAV (`ICMT`) : l'heure se
lit dans ce commentaire, sinon dans le nom au décalage `recorder.filename_tz_h` ; le micro est
le dossier parent (`ingest_tree`).
La racine audio n'est jamais modifiée.
"""

from __future__ import annotations

import contextlib
import functools
import hashlib
import io
import json
import os
import re
import sqlite3
import sys
import unicodedata
from collections import Counter
from collections.abc import Collection, Iterator, Sequence
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, BinaryIO

import numpy as np
import soundfile as sf

from kit.core.db import recording_id_for, recording_id_mode, recording_key
from kit.core.heures import dataset_offsets, nfc_name
from kit.inputs.qc import (
    CONFIRMED_FLAGS,
    KEEP_FLAG,
    apply_annotation_flags,
    apply_audio_flags,
    apply_metadata_flags,
    audio_qc,
    parse_flags,
)

# <préfixe>_<AAAAMMJJ>_<HHMMSS>[_suffixe] — convention Wildlife Acoustics.
SONGMETER_NAME = re.compile(r"^(?P<prefix>.+?)_(?P<date>\d{8})_(?P<time>\d{6})(?:_.*)?$")
# <AAAAMMJJ>_<HHMMSS> — AudioMoth (Open Acoustic Devices), sans préfixe de série.
AUDIOMOTH_NAME = re.compile(r"^(?P<date>\d{8})_(?P<time>\d{6})$")
# Autres noms datés, lus après Song Meter et AudioMoth et après ceux du détecteur
# (`recorder.filename_patterns`). Groupes nommés : year (2 ou 4 chiffres), month, day, hour,
# minute, second (facultatif), tz (facultatif, « +1000 », « -03:00 » : l'heure du nom est alors
# celle de ce fuseau, sans `recorder.filename_tz_h`), prefix (facultatif : le micro, comme le
# préfixe d'un Song Meter).
NAME_PATTERNS = (
    # BAR-LT (Frontier Labs) : 20190403T000000+1000_REC, fuseau écrit dans le nom.
    r"^(?P<year>\d{4})(?P<month>\d{2})(?P<day>\d{2})T(?P<hour>\d{2})(?P<minute>\d{2})"
    r"(?P<second>\d{2})(?P<tz>[+-]\d{2}:?\d{2})(?:_.*)?$",
    # SoundTrap (Ocean Instruments) : <numéro de série>.<AAMMJJHHMMSS>.
    r"^(?P<prefix>\d+)\.(?P<year>\d{2})(?P<month>\d{2})(?P<day>\d{2})(?P<hour>\d{2})"
    r"(?P<minute>\d{2})(?P<second>\d{2})$",
    # Date ISO à tirets : [préfixe_]AAAA-MM-JJ_HH-MM-SS (ou « T », espace ; « : » ou « - »).
    r"^(?:.+?_)?(?P<year>\d{4})-(?P<month>\d{2})-(?P<day>\d{2})[_T ](?P<hour>\d{2})[-:]"
    r"(?P<minute>\d{2})[-:](?P<second>\d{2})(?:_.*)?$",
)
# Commentaire WAV d'un AudioMoth : « Recorded at 21:00:00 24/02/2019 (UTC) by AudioMoth
# 0FE081F80FE081F0 … », fuseau « (UTC) », « (UTC-3) » ou « (UTC+5:30) » (guide de
# configuration AudioMoth, firmware 1.4 et suivants).
AUDIOMOTH_COMMENT = re.compile(
    r"Recorded at (?P<time>\d{2}:\d{2}:\d{2}) (?P<date>\d{2}/\d{2}/\d{4}) "
    r"\(UTC(?:(?P<sign>[+-])(?P<hours>\d{1,2})(?::(?P<minutes>\d{2}))?)?\)"
)
# Numéro de série de la carte dans ce commentaire (firmwares sans GUANO).
AUDIOMOTH_SERIAL = re.compile(r"by AudioMoth ([0-9A-Fa-f]{16})\b")

# Formats lus par libsndfile et utilisés sur le terrain. Les Song Meter Mini 2 écrivent en
# WAV ou en FLAC selon leur réglage de compression ; les deux se lisent de la même façon.
AUDIO_SUFFIXES = (".wav", ".flac")


@dataclass
class IngestReport:
    dataset: str = ""  # jeu inventorié (une étiquette)
    added: int = 0
    skipped: int = 0
    errors: list[tuple[str, str]] = field(default_factory=list)
    duplicates: list[tuple[str, str]] = field(default_factory=list)  # (écarté, conservé)
    # Même nom, contenu différent : (écarté faute d'identifiant libre, conservé, raison).
    conflicts: list[tuple[str, str, str]] = field(default_factory=list)
    relocated: int = 0  # déjà connus sous un chemin qui n'existe plus : chemin mis à jour
    flagged: dict[str, int] = field(default_factory=dict)  # drapeaux d'inventaire, total
    # Fichiers audio d'un format que l'inventaire ne lit pas, par extension (`kit … convertir`).
    other_formats: dict[str, int] = field(default_factory=dict)
    lossy: int = 0  # ajoutés ou réinventoriés, issus d'un format avec perte (`lossy_source`)
    # S76 : dossier <micro> (micro lu dans le dossier, `recorder.mic_from: dossier`) dont les
    # fichiers portent plusieurs numéros de série : {« site/micro » : [séries]}.
    mixed_series: dict[str, list[str]] = field(default_factory=dict)
    # S53 : fuseaux écrits dans les en-têtes lus (`header_stamp`), en heures : {décalage : n}.
    header_tz: dict[float, int] = field(default_factory=dict)
    # S94 : enregistrements du jeu en base dont le fichier n'est plus sous la racine, et, parmi
    # eux, ceux dont l'empreinte (sha256) est celle d'un fichier du jeu sous un autre chemin
    # (dossier renommé en mode `path`) : [(ancien chemin, nouveau chemin)].
    missing: int = 0
    moved_like: list[tuple[str, str]] = field(default_factory=list)


# Micro d'un enregistrement (`recorder.mic_from`, S76 de l'audit de portabilité) : `dossier`, le
# dossier <micro> de l'arborescence <jeu>/<site>/<micro>/ (défaut du template : on range une
# carte par dossier) ; `serie`, le numéro de série GUANO, sinon le préfixe du nom, sinon le
# dossier (Blanci : un même enregistreur s'appelle « SM4 A » ou « SMA00001 » d'un relevé à
# l'autre). Moins de trois niveaux sous le jeu : la série, puis le repli (`describe_recording`).
MIC_FROM = ("dossier", "serie")


def mic_from(cfg: dict[str, Any]) -> str:
    """`recorder.mic_from` (`MIC_FROM`, `dossier` si absent) ; `ValueError` sinon."""
    value = str((cfg.get("recorder") or {}).get("mic_from") or "dossier").lower()
    value = {"série": "serie", "folder": "dossier", "serial": "serie"}.get(value, value)
    if value not in MIC_FROM:
        raise ValueError(
            f"recorder.mic_from : {value!r} inconnu (attendus : {', '.join(MIC_FROM)})"
        )
    return value


# Dossiers système d'un disque ou d'une carte SD, jamais un jeu (F11) : corbeille de Windows,
# index du volume ; ceux qui commencent par « $ » ou « . » (`.Trashes`, `.Spotlight-V100`…).
SYSTEM_DIRS = ("system volume information", "lost+found", "recycler", "found.000")


def is_system_dir(name: str) -> bool:
    """Dossier système (`SYSTEM_DIRS`, nom commençant par « $ » ou « . »), à ne pas lire."""
    return name.startswith((".", "$")) or name.lower() in SYSTEM_DIRS


def nfc(value: Any) -> Any:
    """`value` en Unicode NFC si c'est du texte (S106), sinon tel quel (None)."""
    return unicodedata.normalize("NFC", value) if isinstance(value, str) else value


def ingest_notes(report: IngestReport, cfg: dict[str, Any]) -> list[str]:
    """Ce qu'un inventaire a laissé de côté ou trouvé de douteux, en lignes à afficher (CLI et
    clic 1) : sons issus d'un format avec perte, fichiers d'un format que l'inventaire ne lit pas
    (à convertir : S75), dossiers <micro> aux séries mêlées (S76), fuseau des en-têtes autre que
    celui déclaré pour le jeu (S53 : `header_tz_note`). Vide : rien à dire."""
    from kit.core import detecteurs

    lines = []
    if report.lossy:
        lines.append(
            f"{report.lossy} issus d'un format avec perte (drapeau lossy_source, une remarque)"
        )
    if report.other_formats:
        counts = ", ".join(f"{n} {ext}" for ext, n in report.other_formats.items())
        folder = (cfg.get("detecteur") or {}).get("dossier")
        name = detecteurs.cli_name(folder) if folder else "<détecteur>"
        lines.append(
            f"ignorés, format que l'inventaire ne lit pas : {counts} ; les convertir d'abord "
            f"(kit {name} convertir <dossier> <destination>)"
        )
    if report.missing:  # S94 : chemins morts, jamais effacés ni rattachés sans le dire
        pairs = report.moved_like
        same = (
            f" ; {len(pairs)} ont la même empreinte qu'un fichier inventorié sous un autre "
            f"chemin (dossier renommé ? ex. {pairs[0][0]} → {pairs[0][1]}) : deux "
            "enregistrements pour un fichier, ses annotations et embeddings restent sur l'ancien"
            if pairs
            else ""
        )
        lines.append(
            f"{report.missing} enregistrements du jeu en base sont introuvables sous la racine "
            f"audio{same}. Remettre le dossier à son ancien nom, ou le déclarer dans "
            "audio.renamed"
        )
    for where, serials in report.mixed_series.items():
        lines.append(
            f"dossier {where} : plusieurs numéros de série ({', '.join(serials)}) ; un "
            "seul micro pour le kit (recorder.mic_from: dossier) : deux cartes mêlées ?"
        )
    if note := header_tz_note(report, cfg):
        lines.append(note)
    if report.conflicts and (cfg.get("recorder") or {}).get("recording_id") == "name":
        lines.append(  # F36 : réglage d'un modèle (Blanci) repris sur des cartes AudioMoth
            f"{len(report.conflicts)} conflits de noms avec recorder.recording_id: name "
            "(identifiant = nom du fichier) : deux cartes qui nomment leurs fichiers de la même "
            "façon (AudioMoth) se confondent ; recorder.recording_id: path (le défaut) les "
            "distingue, avant tout encodage ou annotation"
        )
    return lines


def _utc(hours: float) -> str:
    """« UTC-4 », « UTC+5.5 », « UTC » pour 0."""
    return f"UTC{hours:+g}" if hours else "UTC"


def header_tz_note(report: IngestReport, cfg: dict[str, Any]) -> str:
    """S53 de l'audit de portabilité : la ligne qui compare le fuseau des en-têtes du jeu
    (`report.header_tz`) à celui déclaré pour son site (`recorder.dataset_utc_offset_h`, sinon
    `filename_utc_offset_h`), quand plus de la moitié des en-têtes en ont un autre ; vide sinon,
    ou s'ils sont au fuseau déclaré des enregistreurs (`filename_tz_h`). Des en-têtes en UTC ne
    disent que le réglage de l'horloge (un AudioMoth), pas le fuseau du site : la ligne demande de
    le déclarer pour le jeu, et se tait une fois le jeu dans `dataset_utc_offset_h`. Ne corrige
    rien. Limite : ne voit pas un site mal déclaré par cette clé dont les enregistreurs sont en
    UTC, ni un jeu sans en-tête daté (FLAC, clips)."""
    recorder = cfg.get("recorder") or {}
    total = sum(report.header_tz.values())
    if not total or "filename_utc_offset_h" not in recorder:
        return ""
    site = filename_tz({**recorder, "filename_tz_h": None}, report.dataset)
    declared = {site, filename_tz(recorder, report.dataset)}
    if nfc_name(report.dataset) in dataset_offsets(cfg):
        declared.add(0.0)  # fuseau du site déclaré : une horloge en UTC n'apprend plus rien
    others = {tz: n for tz, n in report.header_tz.items() if tz not in declared}
    if sum(others.values()) * 2 <= total:
        return ""
    ranked = sorted(others.items(), key=lambda item: (-item[1], item[0]))
    found = ", ".join(f"{_utc(tz)} ({n})" for tz, n in ranked)
    main = ranked[0][0]
    todo = (
        "horloge réglée en UTC (réglage courant d'un AudioMoth) ? Elle ne dit pas le fuseau du "
        f"site : le déclarer, même s'il est à {_utc(site)}, dans recorder.dataset_utc_offset_h: "
        f"{{{report.dataset}: <heure locale - UTC>}} (cette ligne ne revient plus) ; "
        "recorder.filename_tz_h: 0 si les noms de fichiers de tout le détecteur sont en UTC"
        if main == 0
        else f"si le site est à {_utc(main)}, recorder.dataset_utc_offset_h: "
        f"{{{report.dataset}: {main:g}}} ; si seule l'horloge l'est, recorder.filename_tz_h: "
        f"{main:g}"
    )
    return (
        f"en-têtes à {found} sur {total} datés, site déclaré à {_utc(site)} (heures locales, "
        f"heures de pic, jours) : {todo}"
    )


# Limite d'un chemin sous Windows sans `LongPathsEnabled` (MAX_PATH : 260 avec le zéro final).
WINDOWS_MAX_PATH = 259
# Caractères refusés dans un nom de dossier sous Windows ; noms réservés (avec ou sans extension).
WINDOWS_FORBIDDEN = '<>:"/\\|?*'
WINDOWS_RESERVED = {"con", "prn", "aux", "nul"} | {
    f"{d}{i}" for d in ("com", "lpt") for i in "123456789"
}


def folder_name_problem(name: str) -> str | None:
    """Pourquoi `name` (jeu, site) ne peut pas nommer un dossier du stock d'embeddings
    (<encodeur>/<jeu>/<site>/), sur toute machine : barre oblique ou antislash (le dossier
    descend d'un niveau, le stock ne le voit plus), caractère interdit sous Windows
    (`WINDOWS_FORBIDDEN`, contrôle), point ou espace final (Windows les retire : « Site B. »
    devient « Site B »), nom réservé (CON, NUL, COM1…). None si le nom convient (B32 de l'audit
    de portabilité)."""
    if not name:
        return None
    bad = sorted({c for c in name if c in WINDOWS_FORBIDDEN or ord(c) < 32})
    if bad:
        shown = " ".join(repr(c) for c in bad)
        return f"caractère interdit dans un nom de dossier ({shown})"
    if name[-1] in ". ":
        return "finit par un point ou une espace (Windows les retire du nom de dossier)"
    if name.split(".")[0].strip().lower() in WINDOWS_RESERVED:
        return "nom réservé sous Windows (CON, PRN, AUX, NUL, COM1…, LPT1…)"
    return None


def check_folder_name(name: str | None, what: str) -> None:
    """ValueError si `name` (le `what` : « jeu », « site ») ne peut pas nommer un dossier du
    stock (`folder_name_problem`), avec ce qu'il faut faire."""
    problem = folder_name_problem(name or "")
    if problem:
        raise ValueError(
            f"{what} {name!r} : {problem} ; le stock d'embeddings range chaque {what} dans un "
            "dossier à son nom. Renommer le dossier (ou l'option) puis relancer l'inventaire"
        )


def long_path_note(path: Path | str) -> str:
    """Conseil pour un chemin au-delà de `WINDOWS_MAX_PATH` sous Windows, sinon vide."""
    n = len(str(path))
    if sys.platform != "win32" or n <= WINDOWS_MAX_PATH:
        return ""
    return (
        f" ; chemin de {n} caractères, au-delà des {WINDOWS_MAX_PATH} que Windows lit sans "
        "LongPathsEnabled (activer LongPathsEnabled, ou ranger l'audio moins profond)"
    )


def _folder_error(path: str | None, error: OSError) -> str:
    """Raison lisible d'un dossier que le parcours n'a pas pu ouvrir (B34)."""
    name = Path(str(path or "")).name
    if name and name[-1] in ". ":
        why = (
            "nom de dossier qui finit par un point ou une espace (créé sous macOS ou Linux) : "
            "Windows ne l'ouvre pas ; le renommer"
        )
    else:
        why = f"dossier illisible ({type(error).__name__}: {error.strerror or error})"
    return why + long_path_note(path or "")


def _walk_audio(
    directory: Path,
    wanted: set[str],
    skip_hidden_dirs: bool,
    errors: list[tuple[str, str]] | None,
) -> list[Path]:
    """Fichiers de `directory` dont l'extension est dans `wanted`, non cachés. Parcours par
    `os.walk` (B34, S105 de l'audit de portabilité) : un dossier qui ne s'ouvre pas (« Site B. »
    venu d'un Mac, chemin trop long) est noté dans `errors` (chemin relatif, raison) et le
    parcours continue ; le type d'une entrée est celui que donne la liste du dossier, sans
    nouvel accès au fichier, pour qu'un fichier au chemin trop long soit lu (et compté en
    erreur) au lieu d'être sauté sans le dire."""
    found: list[Path] = []

    def failed(error: OSError) -> None:
        if errors is None:
            return
        where = error.filename or ""
        try:
            rel = Path(where).relative_to(directory).as_posix()
        except ValueError:
            rel = str(where)
        errors.append((rel, _folder_error(where, error)))

    for top, dirs, files in os.walk(directory, onerror=failed):
        if skip_hidden_dirs:
            dirs[:] = [d for d in dirs if not is_system_dir(d)]
        for name in files:
            if not name.startswith(".") and Path(name).suffix.lower() in wanted:
                found.append(Path(top) / name)
    return found


def iter_audio_files(
    directory: Path,
    suffixes: Sequence[str] = AUDIO_SUFFIXES,
    skip_hidden_dirs: bool = False,
    errors: list[tuple[str, str]] | None = None,
) -> Iterator[Path]:
    """Fichiers audio triés dans l'ordre naturel : « RELEVE 2 » avant « RELEVE 10 », pour que
    la règle « le premier inventorié l'emporte » suive l'ordre des relevés.

    Ignore les fichiers cachés, dont les `._*` que macOS sème sur un disque externe ; avec
    `skip_hidden_dirs`, aussi tout ce qui est sous un dossier caché (`.Trashes`,
    `.Spotlight-V100`…) ou système (`$RECYCLE.BIN`… : `is_system_dir`, F11).

    Un dossier illisible (nom finissant par un point ou une espace, chemin trop long sous
    Windows) ne fait plus tout échouer (B34) : il va dans `errors` (relatif à `directory`, avec
    la raison), les autres sont parcourus. Un fichier au chemin trop long est rendu : sa
    lecture échouera et l'inventaire le comptera en erreur (S105), au lieu de le sauter.
    """
    wanted = {s.lower() for s in suffixes}
    yield from sorted(_walk_audio(directory, wanted, skip_hidden_dirs, errors), key=natural_key)


def other_audio_formats(
    directory: Path, suffixes: Sequence[str] = AUDIO_SUFFIXES
) -> dict[str, int]:
    """{extension : nombre} des fichiers audio de `directory` qu'il faut d'abord convertir
    (`kit … convertir`) : MP3, OGG, AIFF… et ceux que libsndfile ne lit pas (M4A, AAC…).
    L'inventaire les sautait sans le dire."""
    from kit.inputs.convertir import CONVERTIBLE_SUFFIXES, UNREADABLE_SUFFIXES

    wanted = set(CONVERTIBLE_SUFFIXES + UNREADABLE_SUFFIXES) - {s.lower() for s in suffixes}
    found: dict[str, int] = {}
    for path in _walk_audio(directory, wanted, False, None):  # dossier illisible : déjà dit
        suffix = path.suffix.lower()
        found[suffix] = found.get(suffix, 0) + 1
    return dict(sorted(found.items()))


def natural_key(path: Path) -> list[str | int]:
    """Clé de tri naturel : les nombres du chemin comparés comme des nombres."""
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", path.as_posix())]


def read_guano(source: Path | BinaryIO) -> dict[str, str]:
    """Métadonnées GUANO (bloc RIFF `guan`) écrites par les Song Meter ; {} si absentes.

    Propre au WAV : un FLAC renvoie {} et l'horodatage vient alors du nom de fichier.
    """
    if isinstance(source, Path):
        with open(source, "rb") as f:
            return read_guano(f)
    source.seek(0)
    header = source.read(12)
    if len(header) < 12 or header[:4] != b"RIFF" or header[8:12] != b"WAVE":
        return {}
    while True:
        chunk = source.read(8)
        if len(chunk) < 8:
            return {}
        size = int.from_bytes(chunk[4:], "little")
        if chunk[:4] == b"guan":
            text = source.read(size).decode("utf-8", errors="replace")
            break
        source.seek(size + (size & 1), 1)
    meta = {}
    for line in text.splitlines()[1:]:
        key, sep, value = line.partition(":")
        if sep:
            meta[key.strip()] = value.strip()
    return meta


def parse_songmeter_name(stem: str) -> tuple[str, datetime] | None:
    """(préfixe, horodatage naïf) depuis le nom de fichier, ou None."""
    match = SONGMETER_NAME.match(stem)
    if not match:
        return None
    try:
        stamp = datetime.strptime(match["date"] + match["time"], "%Y%m%d%H%M%S")
    except ValueError:
        return None
    return match["prefix"], stamp


def parse_recording_name(
    stem: str, patterns: Sequence[str] | None = None
) -> tuple[str | None, datetime] | None:
    """(préfixe ou None, horodatage) : nom Song Meter (`parse_songmeter_name`), sinon
    AudioMoth `AAAAMMJJ_HHMMSS` (pas de préfixe), sinon les motifs du détecteur (`patterns`,
    `recorder.filename_patterns`) puis ceux du kit (`NAME_PATTERNS` : BAR-LT, SoundTrap, date
    ISO à tirets) ; None si le nom ne porte pas d'heure. Horodatage naïf, sauf un motif à
    groupe `tz` (BAR-LT) : il porte alors son fuseau."""
    parsed = parse_songmeter_name(stem)
    if parsed is not None:
        return parsed
    match = AUDIOMOTH_NAME.match(stem)
    if match:
        try:
            return None, datetime.strptime(match["date"] + match["time"], "%Y%m%d%H%M%S")
        except ValueError:
            return None
    for pattern in (*(patterns or ()), *NAME_PATTERNS):
        found = _compiled(pattern).match(stem)
        if found:
            stamp = _stamp_of(found)
            if stamp is not None:
                return found.groupdict().get("prefix"), stamp
    return None


@functools.lru_cache(maxsize=64)
def _compiled(pattern: str) -> re.Pattern[str]:
    """Motif de nom compilé ; ValueError qui le nomme s'il est invalide ou incomplet."""
    try:
        compiled = re.compile(pattern)
    except re.error as error:
        raise ValueError(
            f"recorder.filename_patterns : motif {pattern!r} invalide ({error})"
        ) from error
    missing = {"year", "month", "day", "hour", "minute"} - set(compiled.groupindex)
    if missing:
        raise ValueError(
            f"recorder.filename_patterns : motif {pattern!r} sans les groupes nommés "
            + ", ".join(sorted(missing))
        )
    return compiled


def _stamp_of(match: re.Match[str]) -> datetime | None:
    """Horodatage d'un nom reconnu par un motif à groupes nommés (`NAME_PATTERNS`) ; None si
    la date est impossible (mois 13…)."""
    parts = match.groupdict()
    year = int(parts["year"])
    year += 2000 if len(parts["year"]) == 2 else 0
    try:
        stamp = datetime(year, int(parts["month"]), int(parts["day"]), int(parts["hour"]),
                         int(parts["minute"]), int(parts.get("second") or 0))  # fmt: skip
    except ValueError:
        return None
    tz = parts.get("tz")
    if tz:
        digits = tz[1:].replace(":", "")
        hours = int(digits[:2]) + int(digits[2:4] or 0) / 60
        stamp = stamp.replace(tzinfo=timezone(timedelta(hours=hours * (-1 if tz[0] == "-" else 1))))
    return stamp


def read_wav_comment(source: Path | BinaryIO) -> str | None:
    """Commentaire de l'en-tête WAV (bloc `LIST`/`INFO`, champ `ICMT`), où l'AudioMoth écrit
    l'heure, son fuseau et son numéro ; None s'il n'y en a pas (ou fichier non WAV)."""
    if isinstance(source, Path):
        with open(source, "rb") as f:
            return read_wav_comment(f)
    source.seek(0)
    header = source.read(12)
    if len(header) < 12 or header[:4] != b"RIFF" or header[8:12] != b"WAVE":
        return None
    while True:
        chunk = source.read(8)
        if len(chunk) < 8:
            return None
        size = int.from_bytes(chunk[4:], "little")
        if chunk[:4] == b"LIST":
            body = source.read(size)
            if body[:4] == b"INFO":
                at = 4
                while at + 8 <= len(body):
                    key, length = body[at : at + 4], int.from_bytes(body[at + 4 : at + 8], "little")
                    if key == b"ICMT":
                        text = body[at + 8 : at + 8 + length]
                        return text.split(b"\0", 1)[0].decode("utf-8", errors="replace")
                    at += 8 + length + (length & 1)
            if size & 1:
                source.seek(1, 1)
            continue
        source.seek(size + (size & 1), 1)


def audiomoth_timestamp(comment: str | None) -> datetime | None:
    """Heure de début, fuseau compris, lue dans le commentaire d'un AudioMoth
    (`AUDIOMOTH_COMMENT`) ; None si le commentaire n'a pas cette forme."""
    match = AUDIOMOTH_COMMENT.search(comment or "")
    if not match:
        return None
    try:
        stamp = datetime.strptime(f"{match['date']} {match['time']}", "%d/%m/%Y %H:%M:%S")
    except ValueError:
        return None
    hours = int(match["hours"] or 0) + int(match["minutes"] or 0) / 60
    sign = -1 if match["sign"] == "-" else 1
    return stamp.replace(tzinfo=timezone(timedelta(hours=sign * hours)))


def filename_tz(recorder: dict[str, Any], dataset: str | None = None) -> float:
    """Décalage horaire des noms de fichiers (et de l'horodatage sans fuseau), en heures :
    `recorder.filename_tz_h`, par défaut le décalage du site (l'enregistreur est réglé à
    l'heure locale du site, cas des Song Meter de l'ONF) : celui du jeu `dataset` dans
    `recorder.dataset_utc_offset_h`, sinon `recorder.filename_utc_offset_h`. 0 pour un
    enregistreur réglé en UTC (réglage recommandé des AudioMoth) sur un site qui ne l'est pas."""
    value = recorder.get("filename_tz_h")
    if value is not None:
        return float(value)
    by_dataset = dataset_offsets({"recorder": recorder})  # noms en NFC (X52)
    if dataset is not None and nfc_name(dataset) in by_dataset:
        return by_dataset[nfc_name(dataset)]
    return float(recorder["filename_utc_offset_h"])


def metadata_offsets(recorder: dict[str, Any]) -> dict[str, Any]:
    """Décalages de `qc.apply_metadata_flags` et `qc.metadata_flags`, tirés de `recorder` :
    `utc_offset_h` (`filename_utc_offset_h`), `filename_tz_h` (vide : celui du site de chaque
    jeu) et `dataset_utc_offset_h`. Le contrôle `clock_off` lit ainsi les noms au décalage même
    de l'ingestion (`filename_tz`, jeu par jeu)."""
    tz = recorder.get("filename_tz_h")
    return {
        "utc_offset_h": float(recorder["filename_utc_offset_h"]),
        "filename_tz_h": None if tz is None else float(tz),
        "dataset_utc_offset_h": dataset_offsets({"recorder": recorder}),
    }


# Décalage horaire GUANO écrit par les Song Meter sans zéro : « -3:00 », « +0:00 ».
_GUANO_OFFSET = re.compile(r"([+-])(\d):(\d{2})$")


def parse_guano_timestamp(value: str) -> datetime | None:
    """Horodatage GUANO, fuseau compris ; None s'il est illisible.

    Les Song Meter écrivent « 2025-12-27 15:30:00-3:00 », que `fromisoformat` refuse faute
    de zéro devant l'heure du décalage. Le fuseau varie d'un enregistreur à l'autre (heure
    locale ou UTC selon le réglage) : le perdre fausse l'heure de 3 h sans le dire.
    """
    try:
        return datetime.fromisoformat(_GUANO_OFFSET.sub(r"\g<1>0\2:\3", value.strip()))
    except ValueError:
        return None


def header_stamp(guano: dict[str, str], comment: str | None) -> datetime | None:
    """Début écrit dans l'en-tête : horodatage GUANO, sinon commentaire d'un AudioMoth ; None
    s'il n'y en a pas. Sans fuseau quand l'en-tête n'en dit pas."""
    stamp = parse_guano_timestamp(guano["Timestamp"]) if "Timestamp" in guano else None
    return audiomoth_timestamp(comment) if stamp is None else stamp


def _tz_hours(stamp: datetime | None) -> float | None:
    """Fuseau d'un horodatage, en heures ; None s'il n'en dit pas."""
    offset = stamp.utcoffset() if stamp is not None else None
    return None if offset is None else offset.total_seconds() / 3600


# En-têtes comparés au fuseau déclaré quand un passage en lit moins (S53) : complétés par des
# fichiers déjà inventoriés, répartis sur tout le jeu (les premiers et derniers fichiers d'une
# carte sont souvent des essais, à une autre heure).
HEADER_SAMPLE = 20


def _known_header_tz(
    con: sqlite3.Connection, root: Path, dataset: str, n: int, read: Collection[str] = ()
) -> dict[str, float | None]:
    """{chemin : fuseau de l'en-tête} de `n` WAV du jeu déjà en base, pris à intervalles
    réguliers, présents sous `root` et hors de `read` (déjà lus) ; en-têtes seuls. Sans les
    horloges corrigées (`clock_corrected`), dont l'en-tête est déjà déclaré faux."""
    rows = [p for (p,) in con.execute(
        "SELECT path FROM recordings WHERE dataset = ? AND LOWER(path) LIKE '%.wav' "
        "AND COALESCE(qc_flags, '') NOT LIKE '%\"clock_corrected\": true%' ORDER BY path",
        (nfc(dataset),),
    ) if p not in read]  # fmt: skip
    n = min(n, len(rows))
    found = {}
    for rel in (rows[(2 * i + 1) * len(rows) // (2 * n)] for i in range(n)):
        with contextlib.suppress(Exception):  # absent ou illisible : rien à comparer
            path = root / rel
            found[rel] = _tz_hours(header_stamp(read_guano(path), read_wav_comment(path)))
    return found


def start_utc(
    guano: dict[str, str],
    stem: str,
    utc_offset_h: float,
    comment: str | None = None,
    patterns: Sequence[str] | None = None,
) -> str | None:
    """Début en UTC : horodatage GUANO en priorité, puis commentaire d'un AudioMoth (fuseau
    écrit), sinon nom de fichier (`parse_recording_name`, motifs `patterns` du détecteur
    compris) + `utc_offset_h`, le décalage des noms (`filename_tz`), sauf fuseau écrit dans le
    nom (BAR-LT)."""
    local_tz = timezone(timedelta(hours=utc_offset_h))
    stamp = header_stamp(guano, comment)
    if stamp is None:
        parsed = parse_recording_name(stem, patterns)
        if parsed is None:
            return None
        stamp = parsed[1]
    if stamp.tzinfo is None:
        stamp = stamp.replace(tzinfo=local_tz)
    return stamp.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def recorder_serial(guano: dict[str, str], comment: str | None) -> str | None:
    """Numéro de série de l'enregistreur écrit dans le fichier : GUANO, sinon commentaire
    d'un AudioMoth (`AUDIOMOTH_SERIAL`) ; None s'il n'y est pas. Sert à voir deux cartes
    mêlées dans un dossier (S76) ; celui du commentaire ne nomme jamais le micro."""
    found = AUDIOMOTH_SERIAL.search(comment or "")
    return guano.get("Serial") or (found.group(1).upper() if found else None)


def _known_serials(root: Path, paths: Sequence[str]) -> set[str]:
    """Numéros de série du premier et du dernier de ces enregistrements déjà en base encore
    présents sous `root` (en-têtes seuls) : la carte posée là avant celle qu'on inventorie."""
    wavs = [root / p for p in paths if p.lower().endswith(".wav")]
    ends = (next((p for p in side if p.is_file()), None) for side in (wavs, reversed(wavs)))
    found = set()
    for path in {p for p in ends if p is not None}:
        with contextlib.suppress(Exception):  # illisible : rien à comparer
            guano = read_guano(path)
            found.add(recorder_serial(guano, read_wav_comment(path)))
    return {str(s) for s in found if s}


SIGNATURE_S = 1.0  # secondes d'audio décodé comparées entre deux copies
SIGNATURE_TOLERANCE = 4 / 32768  # écart d'échantillon toléré : quelques pas de quantification


def audio_signature(path: Path) -> dict[str, Any]:
    """Ce qui identifie un enregistrement au-delà de son nom : nombre d'échantillons, fréquence,
    pistes, numéro de série et horodatage GUANO (WAV seulement), et trois secondes décodées :
    la première (`head`), celle du milieu (`middle`) et la dernière (`tail`). Décodées, pas
    lues en octets : un WAV et le FLAC tiré du même enregistrement (compression sans perte)
    donnent le même son, à un pas d'arrondi près. S79 de l'audit de portabilité : la première
    seconde seule confondait deux clips de même durée qui commencent par du silence."""
    info = sf.info(path)
    is_wav = path.suffix.lower() == ".wav"
    guano = read_guano(path) if is_wav else {}
    frames = min(info.frames, int(SIGNATURE_S * info.samplerate))
    with sf.SoundFile(path) as f:
        segments = {}
        for key, at in (("head", 0), ("middle", (info.frames - frames) // 2),
                        ("tail", info.frames - frames)):  # fmt: skip
            f.seek(max(0, at))
            segments[key] = f.read(frames, dtype="float32", always_2d=True)
    return {
        "frames": info.frames,
        "sample_rate": info.samplerate,
        "channels": info.channels,
        "serial": guano.get("Serial"),
        "timestamp": guano.get("Timestamp"),
        # Commentaire d'en-tête d'un AudioMoth : heure, fuseau et numéro de série de la carte.
        "comment": read_wav_comment(path) if is_wav and "Serial" not in guano else None,
        **segments,
    }


def same_recording(a: Path, b: Path) -> tuple[bool, str]:
    """(même enregistrement, raison du désaccord). Les champs GUANO et le commentaire d'un
    AudioMoth (numéro de série et heure) ne se comparent que s'ils sont présents dans les deux
    fichiers (un FLAC n'en a pas) ; l'audio, échantillon par échantillon sur la première
    seconde, celle du milieu et la dernière, à `SIGNATURE_TOLERANCE` près. Dans le doute (une
    seconde qui diffère), un conflit, jamais un doublon (S79)."""
    return same_signature(audio_signature(a), audio_signature(b))


_SEGMENTS = {"head": "la première seconde", "middle": "la seconde du milieu",
             "tail": "la dernière seconde"}  # fmt: skip


def same_signature(sa: dict[str, Any], sb: dict[str, Any]) -> tuple[bool, str]:
    """`same_recording` sur deux `audio_signature` déjà lues."""
    for key in ("frames", "sample_rate", "channels", "serial", "timestamp", "comment"):
        if sa[key] is not None and sb[key] is not None and sa[key] != sb[key]:
            return False, f"{key} : {sa[key]} ≠ {sb[key]}"
    for key, where in _SEGMENTS.items():
        a, b = sa.get(key), sb.get(key)
        if a is None and b is None:
            continue
        if a is None or b is None or a.shape != b.shape:
            return False, f"audio : {where} illisible ou de taille différente"
        gap = float(np.abs(a - b).max()) if a.size else 0.0
        if gap > SIGNATURE_TOLERANCE:
            return False, f"audio : écart maximal {gap:.4f} sur {where}"
    return True, ""


def _bound(value: Any) -> str:
    """Borne d'une correction d'horloge au format ISO. Écrite avec les secondes et sans
    guillemets, YAML la lit comme une date-heure, que `str` écrit avec une espace au lieu du
    « T » : la comparaison des textes était fausse toute la journée de la borne. Une borne
    restée en texte avec une espace (« 2024-02-20 16:30 ») ou une heure à un chiffre (« 8:30 »)
    est remise au même format."""
    if isinstance(value, date):
        return value.isoformat()
    found = re.fullmatch(r"(\d{4}-\d{2}-\d{2})[T\s]\s*(\d{1,2})(:.*)", str(value).strip())
    return f"{found[1]}T{found[2]:0>2}{found[3]}" if found else str(value).strip()


def clock_corrected(
    stem: str, mic_id: str | None, corrections: Any, patterns: Sequence[str] | None = None
) -> bool:
    """L'horloge de ce fichier est dans `recorder.clock_corrections` : micro, et horodatage du
    nom de fichier dans [from, to[ (« AAAA-MM-JJ » ou « AAAA-MM-JJTHH:MM », une espace
    valant le « T », comparés au format ISO). Son heure de début se lit alors dans le nom, pas
    dans le GUANO."""
    parsed = parse_recording_name(stem, patterns)
    if parsed is None or mic_id is None:
        return False
    stamp = parsed[1].isoformat()
    return any(
        str(c["mic_id"]) == mic_id and _bound(c["from"]) <= stamp < _bound(c["to"])
        for c in corrections or ()
    )


def apply_clock_corrections(con: sqlite3.Connection, recorder: dict[str, Any]) -> int:
    """Remet l'heure de début des horloges corrigées (`recorder.clock_corrections`) sur le nom
    de fichier et y pose `clock_corrected` (une remarque). Idempotent : l'heure se recalcule
    depuis le nom, jamais depuis l'heure déjà rangée. Un enregistrement sorti de la période
    perd la remarque, pas l'heure corrigée (seul un réinventaire relit le GUANO). Renvoie le
    nombre d'enregistrements concernés."""
    corrections = recorder.get("clock_corrections") or []
    mics = sorted({str(c["mic_id"]) for c in corrections})
    if not mics:
        return 0
    rows = con.execute(
        "SELECT recording_id, path, mic_id, start_utc, qc_flags, dataset FROM recordings "
        f"WHERE mic_id IN ({', '.join('?' * len(mics))})",
        mics,
    ).fetchall()
    concerned, updates = 0, []
    for rid, path, mic, start, qc, dataset in rows:
        offset = filename_tz(recorder, dataset)  # celui de l'ingestion, jeu par jeu
        stem = Path(path).stem
        if not clock_corrected(stem, mic, corrections):
            # Hors période (plage resserrée) : la remarque part, l'heure rangée reste.
            flags = parse_flags(qc)
            if flags.pop("clock_corrected", None) is not None:
                updates.append((start, json.dumps(flags), rid))
            continue
        concerned += 1
        new_start = start_utc({}, stem, offset, patterns=recorder.get("filename_patterns"))
        flags = parse_flags(qc)
        new_flags = flags | {"clock_corrected": True}
        if new_start != start or new_flags != flags:
            updates.append((new_start, json.dumps(new_flags), rid))
    if updates:
        with con:
            con.executemany(
                "UPDATE recordings SET start_utc = ?, qc_flags = ? WHERE recording_id = ?", updates
            )
    return concerned


LONG_FILE_BYTES = 512 * 1024**2  # fichier lu par blocs, jamais entier en mémoire (B9)


def _sha256(path: Path, data: bytes | None) -> str:
    """Empreinte du fichier : de `data` s'il est déjà lu, sinon par blocs."""
    if data is not None:
        return hashlib.sha256(data).hexdigest()
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def describe_recording(
    path: Path,
    root: Path,
    dataset: str,
    cfg: dict[str, Any],
    run_qc: bool,
    hash_file: bool,
    site: str | None = None,
    fill_missing: bool = False,
) -> dict[str, Any]:
    """Ligne de la table recordings pour un fichier ; lit le fichier une seule fois.

    Micro (`recorder.mic_from`, S76) : `dossier` (défaut), le dossier <micro> de
    <jeu>/<site>/<micro>/ quand le fichier est au moins à ce niveau ; sinon, et toujours avec
    `serie`, numéro de série GUANO, sinon préfixe du nom de fichier, sinon dossier. Blanci garde
    `serie` : sur le terrain, le même enregistreur s'appelle « SM4 A », « SM A_SMA00001 » ou
    « SMA00001 » selon le relevé, seul le numéro de série est stable. La série lue
    (`recorder_serial`, AudioMoth sans GUANO compris) est rendue sous la clé `_serial` (retirée
    avant l'écriture : `ingest` y cherche les dossiers aux séries mêlées), et le fuseau écrit
    dans l'en-tête sous `_header_tz`, retirée aussi (S53). Fichier de 0 octet :
    `ValueError` « fichier vide » (S75).
    Site : `site` s'il est donné, sinon le dossier sous <racine>/<jeu> (<jeu>/<site>/<micro>/).
    Identifiant : `recorder.recording_id` (`core.db.recording_key`, nom ou chemin).

    `fill_missing` (`ingest_tree`) : jamais de site ni de micro vide, repli sur l'arborescence
    moins profonde : <jeu>/<site>/fichier → micro = site ; <jeu>/fichier → site = micro = jeu
    (sans eux, `embed`, qui groupe par site, sauterait l'enregistrement sans le dire). Un
    fichier scanné hors de <racine>/<jeu> (`kit … ingest --site` sur un autre dossier, jeu
    `reference` de Blanci) n'est pas rempli : son micro reste vide, comme avant le lot 8.
    """
    rel = path.relative_to(root).as_posix()
    outside = False
    try:
        parts = path.relative_to(root / dataset).parts
    except ValueError:  # dossier scanné hors de <racine>/<jeu> : pas d'inférence par dossier
        parts, outside = (), True
    # Contrôle qualité et empreinte demandent tout le fichier (23 Mo en 48 kHz stéréo) ;
    # sans eux, l'en-tête suffit et l'inventaire d'un disque entier prend des minutes.
    # Au-delà de `LONG_FILE_BYTES`, l'empreinte et le contrôle lisent par blocs (B9).
    whole = (run_qc or hash_file) and path.stat().st_size <= LONG_FILE_BYTES
    data = path.read_bytes() if whole else None
    if (len(data) if data is not None else path.stat().st_size) == 0:
        raise ValueError("fichier vide (0 octet) : copie interrompue ? le recopier")
    source: Path | BinaryIO = io.BytesIO(data) if data is not None else path
    info = sf.info(source)
    guano = read_guano(source)
    comment = read_wav_comment(source) if "Timestamp" not in guano else None
    patterns = cfg["recorder"].get("filename_patterns")
    parsed = parse_recording_name(path.stem, patterns)

    if mic_from(cfg) == "dossier" and len(parts) >= 3:  # S76 : le dossier <micro> fait foi
        mic_id = parts[1]
    else:
        mic_id = guano.get("Serial") or (parsed[0] if parsed else None)
    if mic_id is None and len(parts) >= 3:
        mic_id = parts[1]
    if site is None and len(parts) >= 2:
        site = parts[0]
    if fill_missing and not outside:  # hors de <racine>/<jeu> : rien à déduire, rien rempli
        site = site or (parts[0] if len(parts) >= 2 else dataset)
        mic_id = mic_id or (parts[0] if len(parts) == 2 else dataset)

    # WAV converti par `kit … convertir` depuis un format avec perte (MP3…) : drapeau
    # `lossy_source`, une remarque (le son garde les défauts de la compression). Import ici :
    # `convertir` importe ce module.
    from kit.inputs.convertir import is_lossy_conversion

    source_flags = {"lossy_source": True} if is_lossy_conversion(comment) else {}
    qc = json.dumps(source_flags) if source_flags else None
    if run_qc:
        checked = audio_qc(io.BytesIO(data) if data is not None else path, cfg["qc"])
        qc = json.dumps(checked | source_flags)
    # Horloge corrigée : l'heure du nom de fichier fait foi (`apply_clock_corrections`).
    serial = recorder_serial(guano, comment)
    if clock_corrected(path.stem, mic_id, cfg["recorder"].get("clock_corrections"), patterns):
        guano = {k: v for k, v in guano.items() if k != "Timestamp"}
        comment = None

    return {
        "recording_id": recording_id_for(rel, recording_id_mode(cfg)),
        "path": rel,
        # S106 : jeu, site, micro en Unicode NFC, comme les réglages tapés au clavier (un
        # dossier créé dans le Finder ou dézippé sous macOS est en NFD : « Élise » décomposé).
        "dataset": nfc(dataset),
        "site": nfc(site),
        "mic_id": nfc(mic_id),
        "start_utc": start_utc(
            guano, path.stem, filename_tz(cfg["recorder"], dataset), comment, patterns
        ),
        "duration_s": info.frames / info.samplerate,
        "sample_rate": info.samplerate,
        "channels": info.channels,
        "sha256": _sha256(path, data) if hash_file else None,
        "qc_flags": qc,
        "_serial": serial,  # retiré avant l'écriture (S76)
        "_header_tz": _tz_hours(header_stamp(guano, comment)),  # retiré aussi (S53)
    }


def _with_kept_flags(new: str | None, old: str | None, run_qc: bool) -> str | None:
    """`qc_flags` à ranger pour un enregistrement déjà en base (`force`, fichier déplacé).
    Contrôle audio refait : le nouveau, plus les drapeaux de l'ancien qu'aucun calcul ne pose
    (`CONFIRMED_FLAGS`, `KEEP_FLAG`) ; le reste de l'ancien est périmé. Sans contrôle : tout
    l'ancien, complété par le nouveau (`lossy_source`), ou None, que l'écriture ignore."""
    if new is None:
        return None
    before = parse_flags(old)
    if run_qc:
        before = {k: before[k] for k in (*CONFIRMED_FLAGS, KEEP_FLAG) if k in before}
    return json.dumps(parse_flags(new) | before if run_qc else before | parse_flags(new))


def _vanished(
    con: sqlite3.Connection,
    root: Path,
    dataset: str,
    whole: bool,
    renamed: dict[str, str] | None = None,
) -> tuple[int, list[tuple[str, str]]]:
    """S94 : (nombre d'enregistrements du jeu dont le fichier n'est plus sous `root`, paires
    (ancien chemin, chemin de même sha256 inventorié ailleurs, dans ce jeu ou un autre)).
    `whole` faux (`--site` sur un sous-dossier, autre dossier scanné) : rien compté, le jeu n'a
    pas été parcouru en entier. Un chemin est présent sous son nom ou sous le nom que lui donne
    `audio.renamed` (`locate.variants`)."""
    from kit.core.locate import variants

    if not whole:
        return 0, []
    rows = con.execute(
        "SELECT path, sha256 FROM recordings WHERE dataset = ?", (nfc(dataset),)
    ).fetchall()
    gone = [(p, h) for p, h in rows if not any((root / v).exists() for v in variants(p, renamed))]
    if not gone:
        return 0, []
    dead = {p for p, _ in gone}
    everywhere = con.execute("SELECT path, sha256 FROM recordings WHERE sha256 IS NOT NULL")
    present = {h: p for p, h in everywhere if p not in dead}  # dossier renommé : autre jeu
    pairs = [(p, present[h]) for p, h in gone if h and h in present and present[h] != p]
    return len(gone), pairs


def _identical_homonym(path: Path, root: Path, homonyms: Sequence[str]) -> str | None:
    """Mode `path` : le premier homonyme (même nom, autre dossier, encore présent sous `root`)
    de même contenu que `path` (`same_signature`), sinon None. Un fichier illisible n'est le
    double de rien : `describe_recording` le signalera."""
    present = [h for h in homonyms if (root / h).exists()]
    if not present:
        return None
    try:
        mine = audio_signature(path)
    except Exception:  # illisible : signalé par `describe_recording`
        return None
    for other in present:
        try:
            same, _ = same_signature(mine, audio_signature(root / other))
        except Exception:  # homonyme illisible : pas un double
            continue
        if same:
            return other
    return None


def ingest(
    con: sqlite3.Connection,
    root: Path,
    dataset: str,
    cfg: dict[str, Any],
    run_qc: bool = True,
    hash_file: bool = True,
    force: bool = False,
    progress_every: int = 500,
    scan: Path | None = None,
    site: str | None = None,
    tree_layout: bool = False,
) -> IngestReport:
    """Inventorie `scan` (défaut : <root>/<jeu>) ; chemins stockés relatifs à `root`.

    Reprenable : un chemin déjà inventorié est sauté. Un **doublon** (même nom de fichier,
    à la casse près, déjà inventorié sous un autre chemin, **et même contenu** : nombre
    d'échantillons, fréquence, pistes, GUANO, trois secondes décodées (début, milieu, fin),
    `same_recording`) est écarté et signalé : les cartes SD rapportées d'un relevé contiennent
    encore les fichiers du relevé précédent, copies exactes qui compteraient deux fois, sous
    deux sites. Même nom et contenu différent : un **conflit** (`report.conflicts`), signalé,
    jamais confondu avec un doublon ; le second fichier n'est pas inventorié (même
    identifiant), il faut trancher à la main. Le premier inventorié l'emporte : inventorier
    les relevés dans l'ordre chronologique, pour que chaque fichier reste rattaché au relevé
    où il a été enregistré.

    Si l'autre chemin n'existe plus sous la racine (fichiers copiés sur un autre disque,
    dossiers réorganisés) et que le site est le même, ce n'est pas un doublon mais un
    déplacement : l'identifiant ne dépend que du nom de fichier, la ligne est mise à jour et
    labels, fenêtres et embeddings restent attachés. Sous un autre site, c'est la copie
    laissée sur une carte SD d'un relevé suivant, vue depuis un disque qui ne porte pas
    l'original : un doublon, écarté, jamais rattaché au nouveau site.

    « Même nom » se lit selon `recorder.recording_id` (`core.db.recording_key`) : en mode
    `name`, le nom du fichier ; en mode `path`, le chemin sans extension (même dossier) : un
    fichier déplacé de dossier devient un autre enregistrement (ses labels ne le suivent pas).
    En mode `path`, un fichier au chemin nouveau dont le nom existe déjà ailleurs est comparé à
    chacun de ses homonymes (`same_recording`) : même contenu, c'est un **doublon** de carte SD,
    écarté comme en mode `name` ; contenu différent (deux AudioMoth, même `AAAAMMJJ_HHMMSS`),
    ce sont deux enregistrements, sans conflit. Coût : une seconde d'audio lue par homonyme
    encore présent sous la racine (un AudioMoth par micro : autant de lectures que de micros
    ayant enregistré à la même seconde).

    `tree_layout` (`ingest_tree`, et `kit … ingest` depuis le lot 8 de l'audit de portabilité,
    S71) : dossiers cachés ignorés, site et micro jamais vides
    (`describe_recording(fill_missing=True)`). `report.mixed_series` : dossiers <micro> aux
    séries mêlées (`recorder.mic_from: dossier`, S76), y compris une carte ajoutée à un dossier
    déjà inventorié (`_known_serials` : en-têtes de deux de ses fichiers). `report.header_tz` :
    fuseaux des en-têtes lus, complétés jusqu'à `HEADER_SAMPLE` fichiers par des enregistrements
    déjà en base (S53 : un jeu mal déclaré est dit à chaque inventaire, pas au premier seulement).
    """
    root = Path(root)
    directory = Path(scan) if scan is not None else root / dataset
    if not directory.is_dir():
        raise FileNotFoundError(f"dossier introuvable : {directory}")
    try:
        directory.resolve().relative_to(root.resolve())
    except ValueError as exc:
        raise ValueError(
            f"{directory} n'est pas sous la racine audio {root} (paths.raw) : "
            "les chemins stockés doivent lui être relatifs"
        ) from exc

    check_folder_name(dataset, "jeu")  # B32 : un jeu ou un site qui ne peut nommer un dossier
    check_folder_name(site, "site")
    mode = recording_id_mode(cfg)
    inventory = con.execute("SELECT path, site FROM recordings").fetchall()
    known = {row[0] for row in inventory}
    folders: dict[str, list[str]] = {}  # S76 : fichiers déjà en base de chaque « site/micro »
    for p, *where in con.execute(
        "SELECT path, site, mic_id FROM recordings WHERE dataset = ? ORDER BY path", (nfc(dataset),)
    ):
        folders.setdefault("/".join(map(str, where)), []).append(p)
    by_stem = {recording_key(p, mode): p for p in known}
    site_of = {recording_key(p, mode): str(s or "").lower() for p, s in inventory}
    # Mode `path` : les chemins de chaque nom, pour reconnaître une copie dans un autre dossier.
    by_name: dict[str, list[str]] = {}
    if mode == "path":
        for p in sorted(known, key=lambda p: natural_key(Path(p))):
            by_name.setdefault(recording_key(p, "name"), []).append(p)
    report = IngestReport(dataset=dataset)
    columns = (
        "recording_id, path, dataset, site, mic_id, start_utc, duration_s, "
        "sample_rate, channels, sha256, qc_flags"
    )
    # Un réinventaire sans contrôle qualité ni empreinte n'efface pas ceux déjà calculés.
    keep = ("sha256", "qc_flags")
    updates = ", ".join(
        f"{c} = COALESCE(excluded.{c}, recordings.{c})" if c in keep else f"{c} = excluded.{c}"
        for c in columns.split(", ")[1:]
    )
    sql = (
        f"INSERT INTO recordings ({columns}) VALUES ({', '.join('?' * 11)}) "
        f"ON CONFLICT(recording_id) DO UPDATE SET {updates}"
    )

    suffixes = cfg.get("audio", {}).get("suffixes", AUDIO_SUFFIXES)
    files = iter_audio_files(
        directory, suffixes, skip_hidden_dirs=tree_layout, errors=report.errors
    )
    series: dict[str, set[str]] = {}  # S76 : séries lues de chaque « site/micro »
    header_tz: dict[str, float | None] = {}  # S53 : fuseau de chaque en-tête lu
    for n, path in enumerate(files, start=1):
        rel = path.relative_to(root).as_posix()
        if rel in known and not force:
            report.skipped += 1
            continue
        stem = recording_key(rel, mode)
        moved = False
        if stem in by_stem and by_stem[stem] != rel:
            if (root / by_stem[stem]).exists():
                # L'autre copie est toujours là : doublon si le contenu concorde (taille,
                # GUANO, audio décodé), sinon conflit de noms, signalé (même identifiant).
                try:
                    same, why = same_recording(path, root / by_stem[stem])
                except Exception as exc:  # fichier illisible : signalé, pas bloquant
                    same, why = False, f"illisible : {type(exc).__name__}: {exc}"
                if same:
                    report.duplicates.append((rel, by_stem[stem]))
                else:
                    report.conflicts.append((rel, by_stem[stem], why))
                continue
            # L'ancien chemin n'existe plus sous cette racine : le fichier a été copié ou
            # déplacé (nouveau disque, dossiers réorganisés). Même identifiant, donc labels et
            # embeddings conservés ; seule la ligne de l'inventaire est mise à jour.
            moved = True
        name = recording_key(rel, "name")
        if mode == "path" and stem not in by_stem:
            copy_of = _identical_homonym(path, root, by_name.get(name, ()))
            if copy_of is not None:
                report.duplicates.append((rel, copy_of))
                continue
        try:
            row = describe_recording(
                path, root, dataset, cfg, run_qc, hash_file, site=site, fill_missing=tree_layout
            )
        except Exception as exc:  # fichier tronqué ou illisible : signalé, pas bloquant
            report.errors.append((rel, f"{type(exc).__name__}: {exc}{long_path_note(path)}"))
            continue
        problem = folder_name_problem(str(row["site"] or ""))
        if problem:  # B32 : site lu dans un nom de dossier impossible ailleurs
            report.errors.append((rel, f"site {row['site']!r} : {problem} ; renommer le dossier"))
            continue
        serial, tz = row.pop("_serial", None), row.pop("_header_tz", None)
        if moved and str(row["site"] or "").lower() != site_of.get(stem, ""):
            # Autre site : la copie d'un relevé précédent, pas un déplacement (DECISIONS n° 144).
            report.duplicates.append((rel, by_stem[stem]))
            continue
        if serial:
            series.setdefault(f"{row['site']}/{row['mic_id']}", set()).add(str(serial))
        header_tz[rel] = tz
        report.lossy += '"lossy_source": true' in (row["qc_flags"] or "")
        stored = con.execute(
            "SELECT qc_flags FROM recordings WHERE recording_id = ?", (row["recording_id"],)
        ).fetchone()
        if stored is not None:
            row["qc_flags"] = _with_kept_flags(row["qc_flags"], stored[0], run_qc)
        con.execute(sql, tuple(row.values()))
        if mode == "path" and stem not in by_stem:
            by_name.setdefault(name, []).append(rel)
        by_stem[stem] = rel
        site_of[stem] = str(row["site"] or "").lower()
        if moved:
            report.relocated += 1
        else:
            report.added += 1
        if n % progress_every == 0:
            con.commit()
            print(f"  {n} fichiers parcourus ({report.added} ajoutés)", flush=True)
    con.commit()
    renamed = (cfg.get("audio") or {}).get("renamed")
    report.missing, report.moved_like = _vanished(con, root, dataset, scan is None, renamed)
    if mic_from(cfg) == "dossier":  # un dossier <micro> à plusieurs séries : cartes mêlées ?
        for where, found in series.items():
            found |= _known_serials(root, folders.get(where, []))
        report.mixed_series = {k: sorted(v) for k, v in sorted(series.items()) if len(v) > 1}
    if len(header_tz) < HEADER_SAMPLE:
        missing = HEADER_SAMPLE - len(header_tz)
        header_tz |= _known_header_tz(con, root, dataset, missing, header_tz)
    report.header_tz = dict(Counter(tz for tz in header_tz.values() if tz is not None))
    report.other_formats = other_audio_formats(directory, suffixes)
    apply_clock_corrections(con, cfg["recorder"])
    # Les drapeaux d'inventaire dépendent de toute la série d'un micro : recalculés ici.
    report.flagged = apply_metadata_flags(con, cfg["qc"], **metadata_offsets(cfg["recorder"]))
    if run_qc:  # `muffled_*` rangés ne sont que des candidats : carte CUSUM (n° 203)
        apply_audio_flags(con, cfg["qc"])
    # Un contrôle audio refait réécrit qc_flags : `annotated` se recalcule des annotations.
    apply_annotation_flags(con)
    return report


def ingest_tree(
    con: sqlite3.Connection,
    cfg: dict[str, Any],
    *,
    run_qc: bool = False,
    hash_file: bool = True,
    force: bool = False,
) -> list[IngestReport]:
    """Inventaire en un clic d'un détecteur du template : chaque sous-dossier de `paths.raw`
    (`audio/` du détecteur) est un jeu, à son nom, inventorié par `ingest` ; renvoie un rapport
    par jeu, dans l'ordre naturel des dossiers.

    Arborescence attendue : <jeu>/<site>/<micro>/fichiers (sous-dossiers plus profonds lus,
    rattachés à ce site et ce micro). Moins profonde, avec repli (`describe_recording`,
    `fill_missing`) : <jeu>/<site>/fichiers → micro = numéro GUANO ou préfixe du nom, sinon le
    site ; <jeu>/fichiers → site = jeu, micro = GUANO, préfixe ou jeu. Jamais de site ni de micro
    vide. Dossiers et fichiers cachés ignorés, et dossiers système d'un disque (`$RECYCLE.BIN`,
    `System Volume Information` : `is_system_dir`, F11). Un fichier audio posé directement dans
    `paths.raw` n'appartient à aucun jeu : il n'est pas inventorié, et figure dans les erreurs
    d'un rapport « (racine) », jamais en silence.

    Lecture seule de l'audio : rien n'est écrit dans `paths.raw`. `run_qc` (défaut : non, le
    contrôle audio est `kit … qc`), `hash_file`, `force` : comme `ingest`. Un jeu inventorié
    l'est dans l'ordre de ses dossiers : le premier fichier vu l'emporte sur ses doublons.
    Un jeu en base dont le dossier a disparu (renommé : S94) a son rapport, qui compte ses
    enregistrements introuvables (`IngestReport.missing`, `ingest_notes`).
    """
    from kit.core.config import config_path

    root = config_path(cfg, "raw")
    if not root.is_dir():
        raise FileNotFoundError(f"dossier audio introuvable : {root} (paths.raw)")
    suffixes = {s.lower() for s in cfg.get("audio", {}).get("suffixes", AUDIO_SUFFIXES)}
    reports = []
    loose = [
        p.name
        for p in sorted(root.iterdir(), key=natural_key)
        if p.is_file() and p.suffix.lower() in suffixes and not p.name.startswith(".")
    ]
    if loose:
        reason = "fichier hors d'un dossier de jeu (paths.raw/<jeu>/…) : non inventorié"
        reports.append(IngestReport(dataset="(racine)", errors=[(n, reason) for n in loose]))
    for folder in sorted(root.iterdir(), key=natural_key):
        if not folder.is_dir() or is_system_dir(folder.name):
            continue
        reports.append(
            ingest(
                con,
                root,
                folder.name,
                cfg,
                run_qc=run_qc,
                hash_file=hash_file,
                force=force,
                tree_layout=True,
            )
        )
    # S94 : jeux en base dont le dossier n'est plus sous paths.raw (renommé, déplacé) : dits,
    # jamais effacés ni rattachés aux nouveaux chemins.
    scanned = {nfc(r.dataset) for r in reports}
    renamed = (cfg.get("audio") or {}).get("renamed")
    for (dataset,) in con.execute("SELECT DISTINCT dataset FROM recordings ORDER BY dataset"):
        if dataset is None or nfc(dataset) in scanned:
            continue
        missing, pairs = _vanished(con, root, dataset, True, renamed)
        if missing:
            reports.append(IngestReport(dataset=dataset, missing=missing, moved_like=pairs))
    return reports
