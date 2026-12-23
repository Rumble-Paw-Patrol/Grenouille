"""Retrouver un enregistrement sur les disques branchés, sans configuration (DECISIONS n° 195).

La base garde le chemin de chaque enregistrement relatif à la racine du disque utilisée à
l'inventaire (`paths.raw`). Ce module essaie ce chemin sous chaque racine possible, dans
l'ordre : racines qui ont déjà marché (la dernière d'abord), `paths.raw`, racines retenues
(dossier collé à la main sur le poste d'annotation), puis les disques branchés (`/Volumes/*`
sur Mac, les disques locaux `D:` à `Z:` sur Windows, sans les lecteurs réseau, `/media/<moi>/*`
et `/mnt/*` sous Linux), et un niveau de dossier sous chacun d'eux (disque inventorié depuis
un sous-dossier). Un partage réseau sert s'il est collé à la main (racine retenue).

Coût : un test d'existence de fichier par racine essayée, quelques dizaines au plus pour le
premier enregistrement ; ensuite la racine trouvée passe devant et un seul test suffit.
Plusieurs disques : chaque enregistrement est cherché sur tous, le premier qui l'a gagne.
"""

from __future__ import annotations

import os
import string
import sys
from collections.abc import Iterable, Mapping
from pathlib import Path
from threading import Lock
from typing import Any

from kit.core.heures import nfc_name

# Racines qui ont déjà donné un enregistrement, la plus récente d'abord (le temps du processus).
_FOUND: list[Path] = []


def remembered_file(db: Path) -> Path:
    """Fichier des racines collées à la main, à côté de la base (hors git, propre au poste)."""
    return Path(db).parent / "racines_audio.txt"


def remembered_roots(db: Path) -> list[Path]:
    path = remembered_file(db)
    if not path.is_file():
        return []
    lines = path.read_text(encoding="utf-8").splitlines()
    return [Path(line.strip()) for line in lines if line.strip()]


def remember_root(db: Path, root: Path) -> None:
    """Ajoute `root` en tête des racines retenues (sans doublon)."""
    roots = [Path(root), *(r for r in remembered_roots(db) if r != Path(root))]
    path = remembered_file(db)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(f"{r}\n" for r in roots), encoding="utf-8")


# Types de lecteur Windows (GetDriveTypeW) gardés : amovible, fixe, disque virtuel en mémoire.
# Les lecteurs réseau (partages de l'ONF) et les CD sont écartés : tester un fichier sur un
# partage coûte une demi-seconde, et sonder les lettres ainsi branchées prenait 15 s.
_LOCAL_DRIVE_TYPES = {2, 3, 6}


def _local_drive_letters() -> list[str]:
    """Lettres D à Z attribuées à un disque local (USB compris), sans toucher aux autres."""
    import ctypes

    kernel32 = ctypes.windll.kernel32
    attached = kernel32.GetLogicalDrives()
    return [
        d
        for i, d in enumerate(string.ascii_uppercase)
        if i >= 3 and attached >> i & 1 and kernel32.GetDriveTypeW(f"{d}:\\") in _LOCAL_DRIVE_TYPES
    ]


# Systèmes de fichiers réseau (nom donné par `psutil.disk_partitions`, macOS et Linux).
NETWORK_FILESYSTEMS = ("nfs", "nfs4", "cifs", "smb", "smb2", "smb3", "smbfs", "afpfs", "webdav",
                       "davfs", "fuse.sshfs", "9p")  # fmt: skip
_DRIVE_REMOTE = 4  # GetDriveTypeW : lecteur réseau


def on_network(path: Path | str) -> bool:
    """`path` est-il sur un partage réseau ? Windows : chemin UNC (\\\\serveur\\partage) ou
    lettre d'un lecteur réseau ; ailleurs : système de fichiers du point de montage
    (`NETWORK_FILESYSTEMS`). Lit le type du lecteur, jamais le partage. Inconnu : non."""
    full = os.path.abspath(os.fspath(path))
    if sys.platform == "win32":
        import ctypes

        drive = os.path.splitdrive(full)[0]
        if drive.startswith("\\\\"):  # \\?\C: et \\.\C: disques locaux
            return drive[2:4] not in ("?\\", ".\\") or drive[4:8].upper() == "UNC\\"
        return ctypes.windll.kernel32.GetDriveTypeW(f"{drive}\\") == _DRIVE_REMOTE
    try:
        import psutil

        parts = psutil.disk_partitions(all=True)
    except (ImportError, OSError):
        return False
    parts = [p for p in parts if p.mountpoint.startswith("/")]
    under = [p for p in parts if os.path.commonpath([full, p.mountpoint]) == p.mountpoint]
    best = max(under, key=lambda p: len(p.mountpoint), default=None)
    return best is not None and best.fstype.lower() in NETWORK_FILESYSTEMS


def mounted_disks() -> list[Path]:
    """Disques branchés, selon le système."""
    if sys.platform == "win32":
        return [Path(f"{d}:/") for d in _local_drive_letters()]
    bases = [Path("/Volumes")] if sys.platform == "darwin" else []
    user = os.environ.get("USER", "")
    bases += [Path("/media") / user, Path("/run/media") / user, Path("/mnt")]
    disks = []
    for base in bases:
        try:
            disks += sorted(p for p in base.iterdir() if p.is_dir())
        except OSError:
            continue
    return disks


def _children(root: Path) -> list[Path]:
    try:
        return sorted(p for p in root.iterdir() if p.is_dir() and not p.name.startswith("."))
    except OSError:
        return []


def candidate_roots(raw: Path | None, extra: list[Path] = ()):
    """Racines à essayer, dans l'ordre, sans doublon ; les disques ne sont parcourus que si
    les racines connues n'ont pas suffi. `raw` (paths.raw) vient toujours en premier ; seul
    l'ordre des secours suit le dernier qui a servi (S95 de l'audit de portabilité : un seul
    fichier absent de paths.raw mettait une copie en tête pour tous les suivants)."""
    seen: set[Path] = set()

    def fresh(roots):
        for root in roots:
            if root not in seen:
                seen.add(root)
                yield root

    yield from fresh([*([Path(raw)] if raw else []), *_FOUND, *map(Path, extra)])
    disks = mounted_disks()
    yield from fresh(disks)
    yield from fresh(child for disk in disks for child in _children(disk))


def variants(rel: str, renamed: dict[str, str] | None = None) -> list[str]:
    """`rel`, puis le même chemin sous chaque nom de dossier qui a remplacé le sien à la copie
    sur un disque du stage (`audio.renamed`). Dossiers comparés en NFC (`heures.nfc_name`),
    comme les réglages par jeu (X52) : une clé collée du Finder de macOS est en NFD."""
    rel = str(rel).replace("\\", "/")
    out = [rel]
    parts = rel.split("/")
    for old, new in (renamed or {}).items():
        old = old.strip("/")
        depth = old.count("/") + 1
        if len(parts) > depth and nfc_name("/".join(parts[:depth])) == nfc_name(old):
            out.append("/".join([new.strip("/"), *parts[depth:]]))
    return out


def stored_file(raw: Path, rel: str, renamed: dict[str, str] | None = None) -> Path:
    """Fichier de l'enregistrement `rel` (chemin en base) sous `raw` (`paths.raw`) seulement :
    son nom d'origine, puis celui de chaque dossier renommé à la copie (`variants`). Aucun de
    présent : `raw/rel`, dont l'ouverture échouera. Pour ce qui se lit sans l'inventaire
    (extraits, exploration) et pour le contrôle audio ; l'encodage et les relectures des
    enregistrements encodés cherchent aussi sur les autres disques (`RecordingFinder`, X50)."""
    files = [Path(raw) / name for name in variants(rel, renamed)]
    if len(files) == 1:
        return files[0]
    return next((f for f in files if f.is_file()), files[0])


def same_audio(path: Path, sample_rate: Any, duration_s: Any) -> bool:
    """S95 : le fichier a-t-il la f_e et la durée (à 0,05 s près) rangées à l'inventaire ?
    Sans f_e ni durée en base, ou fichier illisible : non."""
    import soundfile as sf

    try:
        info = sf.info(str(path))
        rate, duration = float(sample_rate), float(duration_s)
        same_length = abs(info.frames / info.samplerate - duration) < 0.05
        return int(info.samplerate) == int(rate) and same_length
    except Exception:  # noqa: BLE001  (fichier illisible ou inventaire incomplet : refusé)
        return False


def inventory_audio(con: Any) -> dict[str, tuple[Any, Any]]:
    """{chemin en base : (f_e, durée)} : ce que `RecordingFinder` compare avant de prendre une
    copie, pour les appelants qui n'ont que le chemin des enregistrements."""
    rows = con.execute("SELECT path, sample_rate, duration_s FROM recordings")
    return {path: (rate, duration) for path, rate, duration in rows}


class RecordingFinder:
    """Fichier d'un enregistrement inventorié, comme l'encodage le trouve : `raw` (`paths.raw`)
    d'abord, toujours, puis la racine de chaque disque branché, sous son nom en base et ceux de
    `renamed` (`audio.renamed`, `variants`). Une copie hors de `raw` n'est prise que si sa f_e
    et sa durée sont celles de l'inventaire (S95 de l'audit de portabilité : une sauvegarde
    rééchantillonnée, ou un autre projet aux mêmes noms AAAAMMJJ_HHMMSS, ne passe pas) ; f_e et
    durée viennent de l'appel, à défaut de `known` (`inventory_audio`), et sans elles rien n'est
    pris hors de `raw`. Aucun de présent : `raw/rel`, dont l'ouverture échouera.

    Une seule règle pour l'encodage et pour les relectures (jetons, débuts de notes, baselines,
    portes, détecteurs, calibration du contrôle) : X50 du troisième tour, un corpus réparti sur
    deux disques s'encodait, puis ces commandes ne trouvaient que la moitié de `raw`.

    Les disques sont listés une fois, au premier fichier absent de `raw` ; le dernier qui a
    servi passe devant les autres. Appelable depuis plusieurs fils. `outside` : nombre de
    lectures hors de `raw` ; `last_root` : la dernière racine qui a donné un fichier."""

    def __init__(
        self,
        raw: Path,
        renamed: dict[str, str] | None = None,
        known: Mapping[str, tuple[Any, Any]] | None = None,
    ) -> None:
        self.raw = Path(raw)
        self.renamed = renamed
        self.known = known or {}
        self.outside = 0
        self.last_root: Path | None = None
        self._disks: list[Path] | None = None
        self._lock = Lock()

    def __call__(self, rel: str, sample_rate: Any = None, duration_s: Any = None) -> Path:
        names = variants(rel, self.renamed)
        for name in names:
            if (self.raw / name).is_file():
                self.last_root = self.raw
                return self.raw / name
        if sample_rate is None or duration_s is None:
            sample_rate, duration_s = self.known.get(rel, (None, None))
        if sample_rate is None or duration_s is None:
            return self.raw / names[0]
        with self._lock:
            if self._disks is None:
                self._disks = [d for d in mounted_disks() if d != self.raw]
            disks = list(self._disks)
        for disk in disks:
            for name in names:
                full = disk / name
                if full.is_file() and same_audio(full, sample_rate, duration_s):
                    with self._lock:
                        self._disks = [disk, *(d for d in self._disks if d != disk)]
                        self.outside += 1
                        self.last_root = disk
                    return full
        return self.raw / names[0]


def check_present(files: Iterable[Path], raw: Path, consequence: str) -> None:
    """ValueError qui compte les fichiers absents et nomme le premier (X50) : avant un calcul qui
    les demande tous, plutôt qu'une exception de lecture au milieu. `consequence` : ce qui n'a
    pas été fait."""
    files = list(files)
    absent = sorted(str(f) for f in files if not f.is_file())
    if absent:
        raise ValueError(
            f"{len(absent)} enregistrements sur {len(files)} introuvables sous {raw} et sur les "
            f"autres disques branchés (premier : {absent[0]}) : disque branché ? dossier renommé "
            f"depuis l'inventaire : le déclarer dans audio.renamed. {consequence}"
        )


def locate(
    rel: str,
    raw: Path | None,
    extra: list[Path] = (),
    renamed: dict[str, str] | None = None,
    audio: tuple[Any, Any] | None = None,
    refused: list[Path] | None = None,
) -> Path | None:
    """Chemin complet de l'enregistrement `rel` (relatif, séparateurs POSIX), ou None.

    `audio` : (f_e, durée) de l'inventaire ; un fichier hors de `raw` n'est alors pris que s'il
    les a (`same_audio`, la règle de `RecordingFinder`), les autres vont dans `refused` (S95 de
    l'audit de portabilité : le poste et les paquets faisaient écouter une sauvegarde
    rééchantillonnée, ou l'enregistrement d'un autre projet au même nom AAAAMMJJ_HHMMSS). Sans
    `audio`, ou f_e ou durée absente de la base : pas de contrôle."""
    names = variants(rel, renamed)
    checked = audio is not None and None not in audio
    for root in candidate_roots(raw, extra):
        for name in names:
            full = root / name
            if full.is_file():
                if raw is None or root != Path(raw):  # paths.raw n'entre pas dans les secours
                    if checked and not same_audio(full, *audio):
                        if refused is not None:
                            refused.append(full)
                        continue
                    if root in _FOUND:
                        _FOUND.remove(root)
                    _FOUND.insert(0, root)
                return full
    return None
