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
from collections.abc import Callable, Collection, Iterator, Sequence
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
    # Déplacés, mais le point d'écoute changerait de rôle dans la partition du plan : laissés à
    # leur ancien chemin (ancien chemin, nouveau, raison).
    held: list[tuple[str, str, str]] = field(default_factory=list)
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


def _kit_name(cfg: dict[str, Any]) -> str:
    """Nom du détecteur de `cfg` tel qu'on le tape après `kit`."""
    from kit.core import detecteurs

    folder = (cfg.get("detecteur") or {}).get("dossier")
    return detecteurs.cli_name(folder) if folder else "<détecteur>"


def ingest_notes(report: IngestReport, cfg: dict[str, Any]) -> list[str]:
    """Ce qu'un inventaire a laissé de côté ou trouvé de douteux, en lignes à afficher (CLI et
    clic 1) : sons issus d'un format avec perte, fichiers d'un format que l'inventaire ne lit pas
    (à convertir : S75), dossiers <micro> aux séries mêlées (S76), fuseau des en-têtes autre que
    celui déclaré pour le jeu (S53 : `header_tz_note`). Vide : rien à dire."""
    lines = []
    if report.lossy:
        lines.append(
            f"{report.lossy} issus d'un format avec perte (drapeau lossy_source, une remarque)"
        )
    if report.other_formats:
        counts = ", ".join(f"{n} {ext}" for ext, n in report.other_formats.items())
        lines.append(
            f"ignorés, format que l'inventaire ne lit pas : {counts} ; les convertir d'abord "
            f"(kit {_kit_name(cfg)} convertir <dossier> <destination>)"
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
            f"audio{same}. Dossier renommé : `kit {_kit_name(cfg)} rattacher` montre ce qui peut "
            "être rattaché au nouveau nom, sans rien changer. Sinon, remettre le dossier à son "
            "ancien nom, ou le déclarer dans audio.renamed"
        )
    held: dict[str, list[tuple[str, str]]] = {}
    for old, new, why in report.held:
        held.setdefault(why, []).append((old, new))
    for why, pairs in held.items():
        lines.append(
            f"{len(pairs)} fichiers déplacés laissés à leur ancien chemin en base "
            f"(ex. {pairs[0][0]} → {pairs[0][1]}) : {why} ; puis relancer l'inventaire"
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
    patterns = recorder.get("filename_patterns")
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
        if not clock_corrected(stem, mic, corrections, patterns):
            # Hors période (plage resserrée) : la remarque part, l'heure rangée reste.
            flags = parse_flags(qc)
            if flags.pop("clock_corrected", None) is not None:
                updates.append((start, json.dumps(flags), rid))
            continue
        concerned += 1
        new_start = start_utc({}, stem, offset, patterns=patterns)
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


def _sound_after_header(source: Path | BinaryIO) -> bool:
    """Un WAV dont l'en-tête annonce zéro échantillon a-t-il quand même du son ? Oui si la taille
    du bloc « data » y vaut 0 et que la suite n'est pas un autre bloc (nom en quatre caractères
    ASCII, taille qui tient dans le fichier) : enregistreur coupé avant d'écrire la taille."""
    if isinstance(source, Path):
        with open(source, "rb") as f:
            return _sound_after_header(f)
    end = source.seek(0, 2)
    source.seek(0)
    header = source.read(12)
    if len(header) < 12 or header[:4] != b"RIFF" or header[8:12] != b"WAVE":
        return False
    in_data = False
    while len(chunk := source.read(8)) == 8:
        size = int.from_bytes(chunk[4:], "little")
        name_ok = all(32 <= c < 127 for c in chunk[:4])
        if in_data and not (name_ok and source.tell() + size <= end):
            return True
        in_data = in_data or (chunk[:4] == b"data" and size == 0)
        source.seek(size + (size & 1), 1)
    return False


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
    `ValueError` « fichier vide » (S75) ; en-tête sans aucun échantillon : `ValueError` aussi,
    dont le message distingue un en-tête jamais refermé (`_sound_after_header`).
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
    if not info.frames and _sound_after_header(source):
        raise ValueError(
            "en-tête jamais refermé (durée de 0 s annoncée) : le son est peut-être récupérable, "
            "en réparant l'en-tête ou en important le fichier comme données brutes (Audacity)"
        )
    if not info.frames:
        raise ValueError("aucun son dans le fichier (en-tête seul) : pile ou carte en fin de vie ?")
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


def _declared_names(
    known: Collection[str], renamed: dict[str, str] | None
) -> dict[str, list[str]]:
    """{chemin sous le nouveau nom (NFC) : chemins en base} d'après `audio.renamed`. Vide sans
    dossier déclaré ; ne lit pas le disque."""
    from kit.core.locate import variants

    found: dict[str, list[str]] = {}
    for path in known if renamed else ():
        for name in variants(path, renamed)[1:]:
            if name != path:
                found.setdefault(nfc(name), []).append(path)
    return found


def _reread_declared(
    con: sqlite3.Connection,
    path: Path,
    root: Path,
    home: str,
    cfg: dict[str, Any],
    run_qc: bool,
    hash_file: bool,
) -> dict[str, Any]:
    """Ligne relue de l'enregistrement `home` (chemin en base), dont le fichier est `path` depuis
    un dossier déclaré dans `audio.renamed` : heure, durée et contrôle relus ; identifiant,
    chemin, jeu, site et micro d'origine gardés, comme partout où ce réglage est lu."""
    stored = con.execute("SELECT * FROM recordings WHERE path = ?", (home,)).fetchone()
    names = [c[1] for c in con.execute("PRAGMA table_info(recordings)")]
    stored = dict(zip(names, stored, strict=True))
    row = describe_recording(
        path, root, stored["dataset"], cfg, run_qc, hash_file, site=stored["site"]
    )
    row.pop("_serial", None)
    row |= {k: stored[k] for k in ("recording_id", "path", "dataset", "site", "mic_id")}
    row["qc_flags"] = _with_kept_flags(row["qc_flags"], stored["qc_flags"], run_qc)
    return row


def _retired(con: sqlite3.Connection) -> dict[str, str]:
    """{identifiant retiré par `apply_relink` : empreinte du son qui le portait}."""
    if not con.execute("SELECT 1 FROM sqlite_master WHERE name = 'retired_ids'").fetchone():
        return {}
    return dict(con.execute("SELECT recording_id, sha256 FROM retired_ids").fetchall())


def spare_id(key: str, n: int) -> str:
    """Le n-ième identifiant de secours d'une clé (`recording_key`) dont le premier est pris."""
    return hashlib.sha256(f"{key}#{n}".encode()).hexdigest()[:16]


def _free_id(
    own: str, key: str, sha: str | None, path_of: dict[str, str], retired: dict[str, str]
) -> str:
    """Identifiant d'un fichier neuf : `own`, celui de son chemin, sauf s'il est pris ou s'il a
    été retiré à un autre son (`apply_relink`), quand un dossier a repris un ancien nom. Pris :
    il écraserait la ligne et les écoutes de l'occupant. Retiré : des fichiers hors de la base
    (groupes, logits, caches des rapports) peuvent encore le citer, et ce qu'ils disent passerait
    au nouveau son ; il ne revient donc qu'au même son (même empreinte)."""
    rid, n = own, 2
    while rid in path_of or retired.get(rid, sha) != sha:
        rid = spare_id(key, n)
        n += 1
    return rid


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
    l'original : un doublon, écarté, jamais rattaché au nouveau site. Déplacement qui ferait
    changer le point d'écoute de rôle dans la partition du plan (micro ou jeu renommé) : la ligne
    reste à l'ancien chemin (`report.held`), sinon des sons de test seraient appris.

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

    Un fichier trouvé sous un dossier déclaré dans `audio.renamed` est l'enregistrement d'origine
    (`_declared_names`) : sauté, ou relu avec `force` sans changer son chemin, son jeu, son site
    ni son micro. Avant le 26/12/2026, il était ajouté une seconde fois ou écarté comme doublon.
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
    # L'identifiant rangé fait foi : après `apply_relink`, ce n'est plus celui du chemin.
    id_of = dict(con.execute("SELECT path, recording_id FROM recordings"))
    path_of = {rid: p for p, rid in id_of.items()}
    declared = _declared_names(known, (cfg.get("audio") or {}).get("renamed"))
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
    retired = _retired(con)
    roles = functools.cache(lambda: _roles(cfg))  # lue au premier fichier déplacé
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
        homes = [p for p in declared.get(nfc(rel), ()) if not (root / p).exists()]
        if homes and not force:
            report.skipped += 1
            continue
        for home in homes:  # dossier de `audio.renamed` : la ligne garde son nom d'origine
            try:
                row = _reread_declared(con, path, root, home, cfg, run_qc, hash_file)
            except Exception as exc:  # comme plus bas : signalé, pas bloquant
                report.errors.append((rel, f"{type(exc).__name__}: {exc}{long_path_note(path)}"))
                continue
            header_tz[rel] = row.pop("_header_tz", None)
            con.execute(sql, tuple(row.values()))
            report.added += 1
        if homes and rel not in known:
            continue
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
        if moved and (why := _role_change(con, roles, by_stem[stem], row)):
            report.held.append((by_stem[stem], rel, why))
            continue
        if serial:
            series.setdefault(f"{row['site']}/{row['mic_id']}", set()).add(str(serial))
        header_tz[rel] = tz
        report.lossy += '"lossy_source": true' in (row["qc_flags"] or "")
        former = rel if rel in id_of else by_stem.get(stem)
        if former in id_of:
            row["recording_id"] = id_of[former]
        else:
            row["recording_id"] = _free_id(
                row["recording_id"], stem, row["sha256"], path_of, retired
            )
        for table, key, value in ((id_of, rel, row["recording_id"]),
                                  (path_of, row["recording_id"], rel)):  # fmt: skip
            table[key] = value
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


# --- Rattacher un dossier renommé après l'inventaire (26/12/2026) --------------------------------

# Drapeaux posés à la main : jamais perdus, et deux valeurs contraires ne se fondent pas.
MANUAL_FLAGS = (*CONFIRMED_FLAGS, KEEP_FLAG)
# Tables qui citent un enregistrement ou une fenêtre et que `apply_relink` sait suivre.
LINKED_TABLES = ("recordings", "windows", "labels", "spans", "scores", "decisions", "onsets",
                 "stock_channels", "retired_ids")  # fmt: skip
# Ce que l'enregistrement gardé prend à son nouvel emplacement.
PLACE_COLUMNS = ("path", "dataset", "site", "mic_id", "start_utc", "duration_s", "sample_rate",
                 "channels", "sha256")  # fmt: skip


@dataclass
class Relink:
    """Un enregistrement à rattacher : `keep`, l'identifiant gardé (`_judge`), `drop`, celui qui
    est retiré (None : aucun), `place`, les valeurs de `PLACE_COLUMNS` au nouvel emplacement.
    `fresh` : `keep` n'est pas encore en base (fichier pas inventorié sous son nouveau nom)."""

    keep: str
    drop: str | None
    old: dict[str, Any]
    place: dict[str, Any]
    qc_flags: str | None
    heard: int = 0  # écoutes (extraits et labels) gardées
    fresh: bool = False


@dataclass
class RelinkPlan:
    links: list[Relink] = field(default_factory=list)
    refused: list[tuple[str, str, str]] = field(default_factory=list)  # (ancien, nouveau, raison)
    lost: list[str] = field(default_factory=list)  # aucun fichier de même empreinte sous la racine
    version: int = 0  # `PRAGMA data_version` : la base a-t-elle changé depuis la lecture ?
    cited: dict[Path, set[str]] = field(default_factory=dict)  # `_cited_ids`
    logits: dict[Path, set[str]] = field(default_factory=dict)  # `_computed_ids`
    clusters: dict[Path, set[str]] = field(default_factory=dict)


def _folder_of(path: str) -> str:
    return path.rpartition("/")[0]


def _heard(con: sqlite3.Connection) -> dict[str, int]:
    """Écoutes de chaque enregistrement : extraits (toutes versions) et labels de fenêtre."""
    found: Counter[str] = Counter()
    for query in (
        "SELECT recording_id, COUNT(*) FROM spans GROUP BY recording_id",
        "SELECT w.recording_id, COUNT(*) FROM labels l JOIN windows w USING (window_id) "
        "GROUP BY w.recording_id",
    ):
        for rid, n in con.execute(query):
            found[rid] += n
    return dict(found)


def _scored(con: sqlite3.Connection, rid: str) -> set[tuple[str, str]]:
    """(fenêtre sans l'identifiant, modèle) des scores de l'enregistrement (« <id>: » : début de
    la clé)."""
    return {(w[len(rid):], m) for w, m in con.execute(
        "SELECT window_id, model_id FROM scores WHERE window_id >= ? AND window_id < ?",
        (f"{rid}:", f"{rid};"),
    )}  # fmt: skip


def _tracks(con: sqlite3.Connection) -> dict[str, dict[str, str]]:
    """{enregistrement : {encodeur : piste encodée}}."""
    found: dict[str, dict[str, str]] = {}
    for eid, rid, channel in con.execute(
        "SELECT encoder_id, recording_id, channel FROM stock_channels"
    ):
        found.setdefault(rid, {})[eid] = channel
    return found


def _roles(cfg: dict[str, Any]) -> tuple[str, Callable[[dict[str, Any]], str]] | None:
    """(nom du fichier de partition du plan, rôle d'un emplacement : niveau de test, ou
    `entrainement`, y compris hors de la partition). None sans partition écrite."""
    import pandas as pd

    from kit.annotation.plan import LEVELS, TRAIN, point_levels, read_partition
    from kit.inputs.frozen import partition_guard

    guard = partition_guard(cfg)
    if guard is None:
        return None
    partition = read_partition(guard[0])

    @functools.cache
    def level(dataset: str, site: str, mic_id: str | None) -> str:
        where = pd.DataFrame([{"dataset": dataset, "site": site, "mic_id": mic_id}])
        found = point_levels(where, partition, cfg).iloc[0]
        return found if found in LEVELS else TRAIN

    return guard[0].name, lambda place: level(place["dataset"], place["site"], place["mic_id"])


def _role_clash(
    roles: tuple[str, Callable[[dict[str, Any]], str]] | None,
    old: dict[str, Any],
    place: dict[str, Any],
) -> str | None:
    """Pourquoi le passage d'`old` à `place` ferait changer le point d'écoute de rôle dans la
    partition du plan (`_roles`), et quoi y écrire ; None s'il garde son rôle."""
    if not roles or (before := roles[1](old)) == (after := roles[1](place)):
        return None
    return (
        f"le point d'écoute changerait de rôle dans la partition du plan ({roles[0]}) : "
        f"{before} → {after}, car elle ne connaît que les noms. Des sons de test "
        "seraient appris, ou l'inverse. Y mettre d'abord une ligne au nouveau nom "
        f"(jeu {place['dataset']}, site {place['site']}, micro {place['mic_id']}), au "
        f"niveau {before}"
    )


def _role_change(
    con: sqlite3.Connection,
    roles: Callable[[], tuple[str, Callable[[dict[str, Any]], str]] | None],
    path: str,
    place: dict[str, Any],
) -> str | None:
    """`_role_clash` de l'enregistrement rangé à `path` et retrouvé à `place` par l'inventaire.
    Partition illisible : la raison aussi, car rien ne dit si le point est de test."""
    where = con.execute("SELECT dataset, site, mic_id FROM recordings WHERE path = ?", (path,))
    old = dict(zip(("dataset", "site", "mic_id"), where.fetchone(), strict=True))
    if all(old[k] == place[k] for k in old):
        return None
    try:
        return _role_clash(roles(), old, place)
    except (OSError, ValueError) as error:
        return f"partition du plan illisible ({error}) : la corriger"


def _tables_citing(con: sqlite3.Connection) -> dict[str, set[str]]:
    """{table inconnue du kit : enregistrements qu'elle cite} : rien n'est rattaché pour eux."""
    found = {}
    for (table,) in con.execute("SELECT name FROM sqlite_master WHERE type = 'table'").fetchall():
        names = {c[1] for c in con.execute(f'PRAGMA table_info("{table}")')}
        key = next((k for k in ("recording_id", "window_id") if k in names), None)
        if table in LINKED_TABLES or key is None:
            continue
        values = con.execute(f'SELECT DISTINCT {key} FROM "{table}"')
        found[table] = {str(v).split(":")[0] for (v,) in values}
    return found


def _stocks(cfg: dict[str, Any]) -> list[Any]:
    """Stocks d'embeddings du détecteur (`EmbeddingStore`), un par encodeur."""
    from kit.core.config import config_path
    from kit.embedding.store import EmbeddingStore

    root = config_path(cfg, "embeddings")
    if not root.is_dir():
        return []
    return [EmbeddingStore(root, d.name) for d in sorted(root.iterdir())
            if d.is_dir() and any(d.glob("*/*/*.parquet"))]  # fmt: skip


def _placed(store: Any, wanted: set[str]) -> dict[str, list[Path]]:
    """{enregistrement de `wanted` : fichiers du stock qui le contiennent}."""
    import pyarrow.parquet as pq

    found: dict[str, list[Path]] = {}
    for path in store.fragments():
        ids = pq.read_table(path, columns=["recording_id"]).column(0).unique().to_pylist()
        for rid in wanted.intersection(ids):
            found.setdefault(rid, []).append(path)
    return found


def _cited_ids(cfg: dict[str, Any]) -> dict[Path, set[str]]:
    """{fichier d'annotation du détecteur : identifiants qu'il cite} : files d'écoute (dossier
    `paths.queues` compris), exports, réponses reçues."""
    from kit.annotation.selection import queue_dir
    from kit.core import detecteurs
    from kit.inputs.externes import received_dir

    found: dict[Path, set[str]] = {}
    owner = (cfg.get("detecteur") or {}).get("dossier")
    folders = {detecteurs.annotations_dir(owner), received_dir(cfg)} if owner else set()
    for folder in sorted(folders | {queue_dir(cfg)}):
        for path in sorted(folder.rglob("*")) if folder.is_dir() else ():
            if path.suffix.lower() not in (".csv", ".json", ".yaml", ".yml"):
                continue
            with contextlib.suppress(OSError):
                if ids := _ids_in(path):
                    found[path] = ids
    return found


def _ids_in(path: Path) -> set[str]:
    """Identifiants d'enregistrement écrits dans un fichier texte."""
    text = path.read_text(encoding="utf-8", errors="replace")
    return set(re.findall(r"\b[0-9a-f]{16}\b", text))


def _computed_ids(cfg: dict[str, Any]) -> tuple[dict[Path, set[str]], dict[Path, set[str]]]:
    """Calculs rangés par identifiant hors de la base : ({dossier de logits d'un stock :
    identifiants}, {fichier de groupes : identifiants}). Logits : les lots, et l'ordre de
    passage et les échecs, que la reprise du calcul relit (scripts/encodage/logits_perch_v2.py).
    Un Parquet illisible arrête tout : ses identifiants seraient retirés sans qu'on le sache."""
    import pyarrow.parquet as pq

    from kit.annotation.selection import cluster_path
    from kit.tableau.donnees import LOGIT_LOTS, places

    def read(path: Path) -> set[str]:
        if path.suffix != ".parquet":
            return _ids_in(path)
        try:
            table = pq.read_table(path, columns=["recording_id"])
        except (OSError, ValueError) as error:  # erreurs de pyarrow comprises
            raise RuntimeError(
                f"{path} est illisible : impossible de savoir quels sons il cite. Le refaire ou "
                f"le retirer d'abord ({error})"
            ) from error
        return set(table.column(0).unique().to_pylist())

    logits: dict[Path, set[str]] = {}
    for folder in places(cfg).logits:
        for name in (LOGIT_LOTS, "ordre.csv", "echecs.csv"):
            for path in sorted(folder.glob(f"*/{name}")):
                logits.setdefault(path.parent, set()).update(read(path))
    groups = cluster_path(cfg, "x").parent
    return logits, {path: read(path) for path in sorted(groups.glob("*.parquet"))}


def _hash_or_none(path: Path) -> str | None:
    try:
        return _sha256(path, None)
    except OSError:
        return None


def _merged_flags(keep: str | None, drop: str | None) -> tuple[str | None, str | None]:
    """(drapeaux fondus, drapeau posé à la main qui se contredit ou None). Ceux de
    l'enregistrement gardé l'emportent ; l'autre ne fait que compléter."""
    kept, other = parse_flags(keep), parse_flags(drop)
    for key in MANUAL_FLAGS:
        if key in kept and key in other and kept[key] != other[key]:
            return None, key
    merged = other | kept
    return (json.dumps(merged) if merged else None), None


def _new_place(path: Path, root: Path, old: dict[str, Any], cfg: dict[str, Any]) -> dict[str, Any]:
    """Valeurs de `PLACE_COLUMNS` d'un fichier pas encore inventorié, comme les donnerait
    `ingest_tree`. ValueError si son site ne se lit pas dans les dossiers."""
    rel = path.relative_to(root).as_posix()
    if not nfc(old["path"]).startswith(f"{old['dataset']}/") or rel.count("/") < 1:
        raise ValueError(
            "inventorié à la main (kit … ingest --site) : son nouveau site ne se lit pas dans les "
            "dossiers. Déclarer l'ancien et le nouveau dossier dans audio.renamed"
        )
    row = describe_recording(path, root, rel.split("/")[0], cfg, False, False, fill_missing=True)
    for what in ("dataset", "site"):
        if problem := folder_name_problem(str(row[what] or "")):
            raise ValueError(f"{what} {row[what]!r} : {problem}")
    return {k: row[k] for k in PLACE_COLUMNS} | {"sha256": old["sha256"]}


def plan_relink(
    con: sqlite3.Connection,
    cfg: dict[str, Any],
    folder: str | None = None,
    to: str | None = None,
) -> RelinkPlan:
    """Ce que `apply_relink` changerait, sans rien écrire : les enregistrements de la base dont
    le fichier n'est plus sous `paths.raw` et dont le même son (empreinte SHA-256 du fichier
    entier) se trouve sous un autre nom, déjà inventorié une seconde fois ou pas. `folder` : les
    seuls enregistrements de cet ancien dossier ; avec `to`, son nouveau nom, donné par
    l'utilisateur : le renommage est alors sûr.

    Empreintes : celles de la base ; seuls sont lus les fichiers qui n'en ont pas et portent le
    nom d'un disparu. Refusés, avec la raison : deux enregistrements écoutés tous les deux,
    empreinte absente, plusieurs copies ou plusieurs disparus du même son, drapeaux posés à la
    main contraires, scores calculés sur une autre piste, table inconnue du kit, un son gelé sous
    un identifiant et écouté ou gelé sous l'autre, un point d'écoute qui changerait de rôle dans la
    partition du plan (un point de test appris), et un nouveau dossier qui contient aussi d'autres
    sons (la copie laissée sur la carte d'un relevé suivant, DECISIONS n° 144), sauf renommage dit
    par `folder` et `to` ou par `audio.renamed`.

    Limite : deux dossiers dont on a échangé les noms ne se voient pas (leurs chemins existent
    toujours)."""
    from kit.core.config import config_path
    from kit.core.locate import variants

    root = config_path(cfg, "raw")
    if not root.is_dir():
        raise FileNotFoundError(f"dossier audio introuvable : {root} (paths.raw), disque branché ?")
    plan = RelinkPlan(version=con.execute("PRAGMA data_version").fetchone()[0])
    renamed = (cfg.get("audio") or {}).get("renamed")
    mode = recording_id_mode(cfg)
    names = ("recording_id", *PLACE_COLUMNS, "qc_flags")
    rows = [dict(zip(names, r, strict=True)) for r in con.execute(
        f"SELECT {', '.join(names)} FROM recordings ORDER BY path")]  # fmt: skip
    known = {r["path"] for r in rows}

    def absent(path: str) -> bool:
        if (root / path).exists():
            return False
        # Déclaré dans audio.renamed et inventorié une seule fois : trouvé, rien à rattacher.
        return not any(v not in known and (root / v).exists() for v in variants(path, renamed))

    gone = [r for r in rows if absent(r["path"])]
    if not gone:
        return plan
    dead = {r["path"] for r in gone}
    copies = Counter(r["sha256"] for r in gone if r["sha256"])
    gone_names = {recording_key(r["path"], "name") for r in gone}
    there: dict[str, list[tuple[str, dict[str, Any] | None]]] = {}
    same_name: set[str] = set()  # noms de disparus portés par un fichier présent
    # Tous les sons présents de chaque dossier : (chemin, identifiant en base, empreinte d'un
    # disparu). `_others` y compte ceux qui ne viennent pas du dossier disparu.
    held: dict[str, list[tuple[str, str | None, str | None]]] = {}
    for r in rows:
        name = recording_key(r["path"], "name")
        if r["path"] in dead or not (root / r["path"]).exists():
            continue
        same_name |= {name} & gone_names
        sha = r["sha256"] or (_hash_or_none(root / r["path"]) if name in gone_names else None)
        if sha in copies:
            there.setdefault(sha, []).append((r["path"], r))
        held.setdefault(_folder_of(r["path"]), []).append(
            (r["path"], r["recording_id"], sha if sha in copies else None)
        )
    suffixes = (cfg.get("audio") or {}).get("suffixes", AUDIO_SUFFIXES)
    for path in iter_audio_files(root, suffixes, skip_hidden_dirs=True):
        rel = path.relative_to(root).as_posix()
        name = recording_key(rel, "name")
        if rel in known:
            continue
        sha = None
        if name in gone_names:
            same_name.add(name)
            if (sha := _hash_or_none(path)) in copies:
                there.setdefault(sha, []).append((rel, None))
            else:
                sha = None
        held.setdefault(_folder_of(rel), []).append((rel, None, sha))

    prefix, new_prefix = (
        None if f is None else nfc(f.replace("\\", "/").strip("/")) + "/" for f in (folder, to)
    )
    found = []
    for old in gone:
        if prefix is not None and not nfc(old["path"]).startswith(prefix):
            continue
        targets = there.get(old["sha256"] or "", [])
        if not old["sha256"] and recording_key(old["path"], "name") in same_name:
            why = ("empreinte absente de la base (inventorié avec --no-hash) : impossible de "
                   "prouver que c'est le même son")  # fmt: skip
            plan.refused.append((old["path"], "", why))
        elif not targets:
            plan.lost.append(old["path"])
        elif len(targets) > 1 or copies[old["sha256"]] > 1:
            why = (f"plusieurs copies du même son ({copies[old['sha256']]} disparues, "
                   f"{len(targets)} présentes) : laquelle garder ne se devine pas")  # fmt: skip
            plan.refused.append((old["path"], targets[0][0], why))
        else:
            found.append((old, *targets[0]))
    sure = set()  # renommages dits par l'utilisateur
    for old, path, _ in found:
        said = [nfc(v) for v in variants(old["path"], renamed)[1:]]
        if prefix is not None and new_prefix is not None:
            said.append(new_prefix + nfc(old["path"])[len(prefix):])  # fmt: skip
        if nfc(path) in said:
            sure.add(old["path"])
    origins: dict[str, set[str]] = {}  # dossiers disparus de chaque empreinte
    for r in gone:
        origins.setdefault(r["sha256"] or "", set()).add(_folder_of(r["path"]))

    @functools.cache
    def others(before: str, after: str) -> int:
        """Sons du dossier `after` qui ne viennent pas du dossier disparu `before` : ni même
        empreinte qu'un de ses disparus, ni enregistrement écouté déjà rattaché depuis lui (mode
        `path` : son identifiant est encore celui de l'ancien chemin)."""
        return sum(
            not (sha and before in origins[sha])
            and not (mode == "path" and rid is not None
                     and rid == recording_id_for(f"{before}/{path.rpartition('/')[2]}", mode))
            for path, rid, sha in held.get(after, ())
        )  # fmt: skip

    if found:
        _judge(con, cfg, root, plan, found, others, sure)
    return plan


def _judge(
    con: sqlite3.Connection,
    cfg: dict[str, Any],
    root: Path,
    plan: RelinkPlan,
    found: list[tuple[dict[str, Any], str, dict[str, Any] | None]],
    others: Callable[[str, str], int],
    sure: set[str],
) -> None:
    """Range chaque paire (disparu, présent) de `found` dans `plan` : à rattacher, ou refusée.
    `others(ancien, nouveau)` : sons du nouveau dossier qui ne viennent pas de l'ancien ; `sure` :
    disparus dont le renommage est déclaré.

    L'identifiant gardé est celui dont dépend quelque chose qui ne se réécrit pas : une écoute
    (tables en ajout seul), un jeu gelé (jamais réécrit), sinon un fichier d'annotation (file
    d'écoute), sinon des logits (des jours de calcul), sinon des groupes. Si rien n'en dépend,
    c'est celui du nouveau chemin : une autre machine qui inventorie le même dossier calcule le
    même, et `import-labels` y retrouve les écoutes. Un identifiant retiré à un autre son n'est
    jamais repris (`_free_id`)."""
    from kit.inputs.frozen import frozen_versions

    heard, citing, tracks, roles = _heard(con), _tables_citing(con), _tracks(con), _roles(cfg)
    frozen: dict[str, list[str]] = {}
    for version, table in frozen_versions(cfg).items():
        for rid in table["recording_id"]:
            frozen.setdefault(rid, []).append(version)
    plan.cited = _cited_ids(cfg)
    plan.logits, plan.clusters = _computed_ids(cfg)
    cited = [set().union(*by.values()) for by in (plan.cited, plan.logits, plan.clusters)]
    mode, retired = recording_id_mode(cfg), _retired(con)
    in_base = {rid for (rid,) in con.execute("SELECT recording_id FROM recordings")}
    for old, path, new in found:
        def refuse(why: str, old: dict = old, path: str = path) -> None:
            plan.refused.append((old["path"], path, why))

        pair = [old["recording_id"], *([new["recording_id"]] if new else [])]
        if new and heard.get(pair[0]) and heard.get(pair[1]):
            refuse("les deux enregistrements ont été écoutés : leurs écoutes ne se fondent pas")
            continue
        tied = [rid for rid in pair if heard.get(rid) or rid in frozen]
        if len(tied) > 1:
            named = ", ".join(sorted({v for rid in tied for v in frozen.get(rid, ())}))
            refuse(f"dans le jeu gelé {named} sous un de ses noms, écouté ou gelé sous l'autre : "
                   "un des deux identifiants sortirait de la base, et un son mis de côté pour le "
                   "test pourrait être appris")  # fmt: skip
            continue
        n = others(_folder_of(old["path"]), _folder_of(path))
        if n and old["path"] not in sure:
            refuse(f"le nouveau dossier contient aussi d'autres sons ({n}) : dossier renommé, "
                   "ou copie laissée sur la carte d'un autre relevé ? Si c'est un renommage, le "
                   f'dire : --dossier "{_folder_of(old["path"])}" --vers "{_folder_of(path)}"'
            )  # fmt: skip
            continue
        if tables := [t for t, ids in citing.items() if ids.intersection(pair)]:
            refuse(f"cité par une table que le kit ne connaît pas ({', '.join(tables)})")
            continue
        own = recording_id_for(path, mode)  # celui que donnerait l'inventaire du nouveau chemin
        sha = old["sha256"]
        fresh = new is None and own not in in_base and retired.get(own, sha) == sha
        if fresh:
            pair.append(own)
        needed = [*tied, *(rid for ids in cited for rid in pair if rid in ids)]
        keep = needed[0] if needed else own if own in pair else pair[0]
        fresh = fresh and keep == own
        if fresh:
            in_base.add(own)
            kept, dropped = {"recording_id": own, "qc_flags": None}, old
        else:
            kept, dropped = (new, old) if new and keep == new["recording_id"] else (old, new)
        flags, clash = _merged_flags(kept["qc_flags"], dropped["qc_flags"] if dropped else None)
        if clash:
            refuse(f"drapeau posé à la main contraire d'un enregistrement à l'autre ({clash})")
            continue
        if dropped:
            ids = kept["recording_id"], dropped["recording_id"]
            mine, his = (tracks.get(rid, {}) for rid in ids)
            differ = [e for e in mine if e in his and mine[e] != his[e]]
            if differ and _scored(con, ids[1]) - _scored(con, ids[0]):
                refuse(f"encodés sur deux pistes différentes ({', '.join(differ)}), et des scores "
                       "n'existent que pour l'un : refaire les scores d'abord")  # fmt: skip
                continue
        try:
            place = {k: new[k] for k in PLACE_COLUMNS} if new else _new_place(
                root / path, root, old, cfg)  # fmt: skip
        except Exception as error:  # noqa: BLE001  (fichier illisible : dit, les autres suivent)
            refuse(str(error) or type(error).__name__)
            continue
        if why := _role_clash(roles, old, place):
            refuse(why)
            continue
        plan.links.append(Relink(
            kept["recording_id"], dropped["recording_id"] if dropped else None, old,
            place | {"sha256": old["sha256"]}, flags, heard.get(kept["recording_id"], 0), fresh,
        ))  # fmt: skip


def _counted(n: int, one: str, many: str) -> str:
    return f"{n} {many if n > 1 else one}"


def relink_lines(plan: RelinkPlan, cfg: dict[str, Any]) -> list[str]:
    """`plan` en clair : les rattachements par dossier, les refus par raison, puis ce qui reste à
    vérifier à la main (réglages et fichiers qui citent un ancien nom ou un identifiant retiré)."""
    lines = []
    groups: dict[tuple[str, str], list[Relink]] = {}
    for link in plan.links:
        where = _folder_of(link.old["path"]), _folder_of(link.place["path"])
        groups.setdefault(where, []).append(link)
    for (before, after), links in sorted(groups.items()):
        heard = [link for link in links if link.heard]
        twice = sum(link.drop is not None and not link.fresh for link in links)
        lines.append(
            f"À RATTACHER : {before} → {after} : "
            f"{_counted(len(links), 'enregistrement', 'enregistrements')}, dont {len(heard)} "
            f"avec des écoutes ({sum(link.heard for link in heard)} en tout), "
            f"{_counted(twice, 'ligne en double à retirer', 'lignes en double à retirer')}"
        )
    reasons: dict[str, list[tuple[str, str]]] = {}
    for before, after, why in plan.refused:
        reasons.setdefault(why, []).append((before, after))
    for why, pairs in reasons.items():
        before, after = pairs[0]
        lines.append(
            f"REFUSÉ : {_counted(len(pairs), 'enregistrement', 'enregistrements')} : {why} "
            f"(ex. {before}{f' → {after}' if after else ''})"
        )
    if plan.lost:
        lines.append(
            f"INTROUVABLE : {_counted(len(plan.lost), 'enregistrement', 'enregistrements')} dont "
            f"aucun fichier de même empreinte n'est sous la racine audio (ex. {plan.lost[0]}) : "
            "disque débranché, fichier modifié ou converti ?"
        )
    if plan.links:
        lines += _to_check(plan, cfg)
    return lines or ["rien à rattacher : tous les fichiers de la base sont à leur place"]


def _to_check(plan: RelinkPlan, cfg: dict[str, Any]) -> list[str]:
    """Ce qu'`apply_relink` ne peut pas vérifier ou ne change pas : partition du plan absente,
    réglages au nom d'un ancien jeu ou micro, écoutes qu'une autre machine ne retrouverait pas,
    fichiers d'annotation qui citent un identifiant retiré."""
    from kit.core.config import detector_path

    lines = []
    mode = recording_id_mode(cfg)
    former = [link for link in plan.links
              if link.keep != recording_id_for(link.place["path"], mode)]  # fmt: skip
    away = [link for link in former if link.heard]
    if later := len(former) - len(away):
        n = _counted(later, "enregistrement jamais écouté garde",
                     "enregistrements jamais écoutés gardent")  # fmt: skip
        lines.append(
            f"À VÉRIFIER : {n} aussi l'identifiant de l'ancien nom : un jeu gelé, une file "
            "d'écoute, des logits ou des groupes déjà calculés le citent, ou l'identifiant du "
            "nouveau nom a servi à un autre son. Rien ne manque ici. Même remarque que pour un "
            "son écouté : `import-labels`, sur une autre machine, range ses écoutes d'après leur "
            "chemin, donc juste seulement si les dossiers y portent les mêmes noms"
        )
    if away:
        n = _counted(len(away), "enregistrement écouté garde", "enregistrements écoutés gardent")
        lines.append(
            f"À VÉRIFIER : {n} l'identifiant de l'ancien nom. Sur cette machine, rien ne manque. "
            "Une autre machine qui a inventorié le nouveau nom n'a pas cet identifiant : "
            "`import-labels` y range ces écoutes d'après leur chemin, et le dit. Si un nom de "
            "dossier y désigne d'autres sons (noms échangés ou réutilisés), il en saute une "
            "partie et peut ranger les autres sur le mauvais son : y porter alors toute la base "
            "(`copier-base`), pas les CSV d'`export-labels`"
        )
    declared = (cfg.get("plan") or {}).get("partition_file")
    if declared and not (path := detector_path(cfg, declared)).is_file():
        lines.append(
            f"À VÉRIFIER : partition du plan introuvable ({path}) : rien ne dit si un point "
            "d'écoute de test passerait à l'entraînement. Si le plan est déjà tiré, la récupérer "
            "avant de rattacher"
        )
    recorder = cfg.get("recorder") or {}
    moved = {k: {l.old[k] for l in plan.links if l.old[k] != l.place[k]}  # noqa: E741
             for k in ("dataset", "mic_id")}  # fmt: skip
    mics = {str(c["mic_id"]) for c in recorder.get("clock_corrections") or ()} & moved["mic_id"]
    sets = {nfc_name(s) for s in moved["dataset"]} & set(dataset_offsets(cfg))
    for key, names in (("clock_corrections", mics), ("dataset_utc_offset_h", sets)):
        if names:
            lines.append(
                f"À VÉRIFIER : recorder.{key} cite l'ancien nom {', '.join(sorted(names))} : y "
                "mettre le nouveau, puis refaire l'inventaire (sinon les heures sont fausses)"
            )
    dropped = {link.drop for link in plan.links if link.drop}
    for path, ids in plan.cited.items():
        if n := len(dropped & ids):
            lines.append(f"À VÉRIFIER : {path} cite {n} identifiant(s) à retirer : une file "
                         "d'écoute préparée depuis le renommage est à refaire, et des réponses "
                         "reçues sont à importer avant")  # fmt: skip
    for path, ids in plan.logits.items():
        if n := sum(link.drop in ids and link.keep not in ids for link in plan.links):
            lines.append(f"À VÉRIFIER : {path} : logits de {n} enregistrement(s) rangés sous un "
                         "identifiant à retirer : reprendre leur calcul "
                         "(logits_perch_v2.py --etendre)")  # fmt: skip
    for path, ids in plan.clusters.items():
        if n := len(dropped & ids):
            lines.append(f"À VÉRIFIER : {path} cite {n} identifiant(s) à retirer : refaire ces "
                         "groupes (`select --method cluster`) avant d'étiqueter un groupe en "
                         "bloc")  # fmt: skip
    return lines


def _swap_stock(store: Any, links: Sequence[Relink], done: list[str]) -> Any:
    """Prépare le stock de `store` pour `links` : les lignes de l'enregistrement gardé vont dans la
    partition du nouvel emplacement ; à défaut, celles du double, à son identifiant ; un double
    de lignes disparaît. Écrit à côté (`*.rattache`, que rien ne lit) et rend la fonction qui met
    en place, les nouveaux morceaux d'abord : coupée au milieu, rien ne manque, et relancer la
    commande achève le travail. `done` reçoit les enregistrements repris du double.
    Un fichier du stock en mémoire à la fois."""
    import pyarrow.parquet as pq

    from kit.embedding.embed import month_of
    from kit.embedding.store import PART_MARK, WRITE_OPTIONS, _insist, _table

    for left in store.directory.glob("*/*/*.rattache"):  # laissé par une coupure
        left.unlink()
    where = _placed(store, {rid for link in links for rid in (link.keep, link.drop) if rid})
    takes: dict[Path, dict[str, tuple[str, Path]]] = {}  # fichier : {id lu : (id gardé, partition)}
    drops: dict[Path, set[str]] = {}
    for link in links:
        mine, his = where.get(link.keep, []), where.get(link.drop or "", [])
        if not mine and not his:
            continue
        place = link.place
        source = link.keep if mine else link.drop
        files = mine or his
        target = files[0].with_name(f"{files[0].stem.split(PART_MARK)[0]}.parquet")
        if place["site"]:  # sans site, `embed` n'a pas de partition où le ranger : il y reste
            target = store.partition_path(
                place["dataset"], place["site"], month_of(place["start_utc"])
            )

        def at_home(f: Path, target: Path = target) -> bool:
            return f.parent == target.parent and f.stem.split(PART_MARK)[0] == target.stem

        home = next((f for f in files if at_home(f)), files[0])
        if not mine:
            done.append(link.keep)
        for rid, held in ((link.keep, mine), (link.drop, his)):
            for f in held:
                if rid == source and f == home:
                    if rid == link.keep and at_home(f):
                        continue  # déjà à sa place
                    takes.setdefault(f, {})[rid] = (link.keep, target)
                drops.setdefault(f, set()).add(rid)
    arrivals: list[tuple[Path, Path]] = []
    departures: list[tuple[Path | None, Path]] = []
    numbers: dict[Path, int] = {}
    for f, gone in drops.items():
        meta, emb = store.read(f)
        by_target: dict[Path, dict[str, str]] = {}
        for rid, (keep, target) in takes.get(f, {}).items():
            by_target.setdefault(target, {})[rid] = keep
        for target, ids in by_target.items():
            mask = meta["recording_id"].isin(ids).to_numpy()
            part = meta[mask].reset_index(drop=True)
            keeps = part["recording_id"].map(ids)
            part["window_id"] = [keep + wid[len(rid):] for keep, wid, rid in zip(
                keeps, part["window_id"], part["recording_id"], strict=True)]  # fmt: skip
            part["recording_id"] = keeps
            if target not in numbers:
                parts = [p.name.split(PART_MARK)[1].split(".")[0]
                         for p in target.parent.glob(f"{target.stem}{PART_MARK}*")]  # fmt: skip
                numbers[target] = max((int(n) for n in parts if n.isdigit()), default=0)
            numbers[target] += 1
            final = target.with_name(f"{target.stem}{PART_MARK}{numbers[target]:06d}.parquet")
            final.parent.mkdir(parents=True, exist_ok=True)
            pq.write_table(_table(part, emb[mask]), final.with_suffix(".rattache"), **WRITE_OPTIONS)
            arrivals.append((final.with_suffix(".rattache"), final))
        stay = ~meta["recording_id"].isin(gone).to_numpy()
        rest = None
        if stay.any():
            rest = f.with_suffix(".rattache")
            pq.write_table(_table(meta[stay].reset_index(drop=True), emb[stay]), rest,
                           **WRITE_OPTIONS)  # fmt: skip
        departures.append((rest, f))

    def swap() -> None:
        for prepared, final in arrivals:
            _insist(functools.partial(prepared.replace, final))
        for rest, f in departures:
            _insist(functools.partial(rest.replace, f) if rest else f.unlink)

    return swap


def _move_tokens(cfg: dict[str, Any], encoder_id: str, links: Sequence[Relink]) -> None:
    """Jetons des fenêtres que le double est seul à avoir, recopiés au nom de l'enregistrement
    gardé (`TokenStore`, ajout seul)."""
    from kit.core.config import config_path
    from kit.heads.attentive import TokenStore

    tokens = TokenStore(config_path(cfg, "tokens"), encoder_id)
    if not links or not tokens.exists():
        return
    keep = {link.drop: link.keep for link in links}
    ids = tokens.window_ids()
    have = set(ids)
    moves = {w: keep[r] + w[len(r):] for w in ids if (r := w.split(":")[0]) in keep}
    moves = {w: new for w, new in moves.items() if new not in have}
    if moves:
        tokens.write(list(moves.values()), tokens.load(list(moves)))


def _move_rows(con: sqlite3.Connection, link: Relink) -> None:
    """Dans la transaction ouverte : ce que le double est seul à avoir passe à l'enregistrement
    gardé, le double est retiré, puis l'enregistrement gardé prend sa nouvelle place. Aucune
    écoute n'est réécrite : c'est l'identifiant écouté qui est gardé."""
    keep, drop = link.keep, link.drop
    if link.fresh:
        con.execute(
            f"INSERT INTO recordings (recording_id, {', '.join(PLACE_COLUMNS)}) "
            f"VALUES (?{', ?' * len(PLACE_COLUMNS)})",
            (keep, *(link.place[k] for k in PLACE_COLUMNS)),
        )  # fmt: skip
    if drop:
        span = (f"{drop}:", f"{drop};")
        cut = len(drop) + 1
        con.execute(
            "INSERT OR IGNORE INTO windows (window_id, recording_id, offset_s, dur_s) "
            "SELECT ? || substr(window_id, ?), ?, offset_s, dur_s FROM windows "
            "WHERE recording_id = ?", (keep, cut, keep, drop),
        )  # fmt: skip
        con.execute(  # fenêtre par fenêtre : un score déjà là reste
            "INSERT OR IGNORE INTO scores (window_id, model_id, score) "
            "SELECT ? || substr(window_id, ?), model_id, score FROM scores "
            "WHERE window_id >= ? AND window_id < ?", (keep, cut, *span),
        )  # fmt: skip
        con.execute("DELETE FROM scores WHERE window_id >= ? AND window_id < ?", span)
        for table, columns in (("onsets", "target, channel, onsets_json, computed_at"),
                               ("stock_channels", "encoder_id, channel")):  # fmt: skip
            con.execute(
                f"INSERT OR IGNORE INTO {table} (recording_id, {columns}) "
                f"SELECT ?, {columns} FROM {table} WHERE recording_id = ?",
                (keep, drop),
            )
            con.execute(f"DELETE FROM {table} WHERE recording_id = ?", (drop,))
        con.execute("DELETE FROM windows WHERE recording_id = ?", (drop,))
        con.execute("DELETE FROM recordings WHERE recording_id = ?", (drop,))
        con.execute("INSERT OR REPLACE INTO retired_ids VALUES (?, ?)", (drop, link.old["sha256"]))
    sets = ", ".join(f"{k} = ?" for k in (*PLACE_COLUMNS, "qc_flags"))
    con.execute(
        f"UPDATE recordings SET {sets} WHERE recording_id = ?",
        (*(link.place[k] for k in PLACE_COLUMNS), link.qc_flags, keep),
    )


def _move_decisions(con: sqlite3.Connection, links: Sequence[Relink]) -> None:
    """Décisions du double passées à l'enregistrement gardé, sauf celles qu'il a déjà pour la même
    tête et le même seuil. En une passe : la table n'a pas d'index par enregistrement."""
    con.execute("CREATE TEMP TABLE relinked (gone TEXT PRIMARY KEY, kept TEXT NOT NULL)")
    con.executemany("INSERT INTO relinked VALUES (?, ?)",
                    [(link.drop, link.keep) for link in links if link.drop])  # fmt: skip
    con.execute(
        "CREATE TEMP TABLE decided_already AS SELECT DISTINCT recording_id, encoder_id, "
        "head_version, threshold_id FROM decisions "
        "WHERE recording_id IN (SELECT kept FROM relinked)"
    )
    con.execute(
        "INSERT INTO decisions (recording_id, encoder_id, head_version, threshold_id, fraction, "
        "status, created_at) SELECT r.kept, d.encoder_id, d.head_version, d.threshold_id, "
        "d.fraction, d.status, d.created_at FROM decisions d JOIN relinked r "
        "ON r.gone = d.recording_id WHERE NOT EXISTS (SELECT 1 FROM decided_already a "
        "WHERE a.recording_id = r.kept AND a.encoder_id = d.encoder_id "
        "AND a.head_version = d.head_version AND a.threshold_id = d.threshold_id)"
    )
    con.execute("DELETE FROM decisions WHERE recording_id IN (SELECT gone FROM relinked)")
    con.execute("DROP TABLE relinked")
    con.execute("DROP TABLE decided_already")


def _write_relinked(plan: RelinkPlan, folder: Path) -> Path:
    """`<reports>/rattachement_<date>.csv` : ancien et nouvel emplacement de chaque enregistrement,
    identifiant gardé et identifiant retiré (de quoi relire un vieux tableau)."""
    import csv

    folder.mkdir(parents=True, exist_ok=True)
    out = folder / f"rattachement_{datetime.now():%Y%m%d_%H%M%S_%f}.csv"
    shown = ("path", "dataset", "site", "mic_id")
    with out.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        names = [f"{when}_{k}" for when in ("ancien", "nouveau") for k in shown]
        writer.writerow(["recording_id", "recording_id_retire", "ecoutes", *names])
        for link in plan.links:
            places = [row[k] for row in (link.old, link.place) for k in shown]
            writer.writerow([link.keep, link.drop or "", link.heard, *places])
    return out


def apply_relink(con: sqlite3.Connection, cfg: dict[str, Any], plan: RelinkPlan) -> Path | None:
    """Rattache les enregistrements de `plan` (`plan_relink`, sur la même connexion) et rend le
    tableau des changements ; None s'il n'y a rien à faire. Jamais appelé par l'inventaire.

    Tout ou rien : une seule transaction, validée après la mise en place des stocks ; la moindre
    erreur annule tout dans la base. Écoutes et intervalles ne sont pas réécrits (ajout seul) :
    l'identifiant écouté est gardé, son emplacement change. Leur nombre est vérifié avant de
    valider. Les identifiants retirés vont dans la table `retired_ids`, pour n'être jamais donnés
    à un autre son (`_free_id`). Les stocks sont sous verrou (`stock_lock`). `RuntimeError` si la
    base a changé depuis le plan. Les drapeaux d'inventaire, qui dépendent de la série de chaque
    micro, sont recalculés après, comme à chaque inventaire."""
    from kit.core.config import config_path
    from kit.embedding.store import stock_lock

    if not plan.links:
        return None
    ids = {rid for link in plan.links for rid in (link.keep, link.drop) if rid}
    tokens = config_path(cfg, "tokens")
    encoders = {p.stem if p.is_file() else p.name for p in (
        tokens.iterdir() if tokens.is_dir() else ())}  # fmt: skip
    count = "SELECT (SELECT COUNT(*) FROM spans), (SELECT COUNT(*) FROM intervals), " \
            "(SELECT COUNT(*) FROM labels)"  # fmt: skip
    report = None
    with contextlib.ExitStack() as locks:
        stores = [s for s in _stocks(cfg) if _placed(s, ids)]
        for store in stores:
            locks.enter_context(stock_lock(store.directory))
        con.commit()
        con.execute("BEGIN IMMEDIATE")
        try:
            if con.execute("PRAGMA data_version").fetchone()[0] != plan.version:
                raise RuntimeError(
                    "la base a changé depuis la lecture (poste, encodage ou inventaire en "
                    "cours ?) : rien n'est changé, relancer"
                )
            before = tuple(con.execute(count).fetchone())
            tracks = _tracks(con)
            con.execute("CREATE TABLE IF NOT EXISTS retired_ids "
                        "(recording_id TEXT PRIMARY KEY, sha256 TEXT NOT NULL)")  # fmt: skip
            _move_decisions(con, plan.links)
            for link in plan.links:
                _move_rows(con, link)
            if tuple(con.execute(count).fetchone()) != before:
                raise RuntimeError("le nombre d'écoutes aurait changé : rien n'est changé")
            report = _write_relinked(plan, config_path(cfg, "reports"))
            swaps = []
            taken: dict[str, list[str]] = {}  # encodeur : enregistrements encodés d'un seul côté
            for store in stores:
                swaps.append(_swap_stock(store, plan.links, taken.setdefault(store.encoder_id, [])))
            for eid in sorted(encoders):

                def same_track(link: Relink, eid: str = eid) -> bool:
                    mine, his = (tracks.get(r or "", {}).get(eid) for r in (link.keep, link.drop))
                    return mine is None or his is None or mine == his

                _move_tokens(cfg, eid, [link for link in plan.links if link.drop and (
                    link.keep in taken.get(eid, ()) or same_track(link))])  # fmt: skip
            for swap in swaps:
                swap()
            con.commit()
        except BaseException:
            con.rollback()
            if report is not None:
                report.unlink(missing_ok=True)
            raise
        finally:
            for store in stores:
                for left in store.directory.glob("*/*/*.rattache"):
                    left.unlink(missing_ok=True)
    apply_clock_corrections(con, cfg["recorder"])
    apply_metadata_flags(con, cfg["qc"], **metadata_offsets(cfg["recorder"]))
    apply_audio_flags(con, cfg["qc"])
    apply_annotation_flags(con)
    return report
