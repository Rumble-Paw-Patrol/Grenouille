"""Les détecteurs du template : un dossier par détecteur sous `detecteurs/`.

Un détecteur a son nom (celui de son dossier), ses cibles (`cibles.yaml`), ses réglages
(`detecteur.yaml`, surcouche de `config/default.yaml`), son fichier propre à la machine
(`local.yaml`, ignoré par git) et son projet d'annotation (`annotations/`). `Blanci`, le cas
d'étude d'origine, garde son fichier local `config/local.yaml` et ses annotations
`annotations/` à la racine du dépôt, comme avant le template.

Un processus = un détecteur : il est choisi par la variable d'environnement `KIT_DETECTEUR`
(nom ou chemin de dossier), que le lanceur (`kit <détecteur> <commande>`, `kit/lanceur.py`)
pose avant tout import, car les cibles sont lues à l'import de `kit.inputs.labels`. La
commande nomme toujours son détecteur ; sans la variable (tests, scripts et notebooks qui
importent le paquet), c'est `Blanci` (`DEFAULT_DETECTOR`).

Un détecteur ne peut pas porter le nom d'une commande (`COMMANDS`) : `kit qc` serait ambigu.

Aucun import de `kit.core.config` au chargement : `config` importe ce module.
"""

from __future__ import annotations

import os
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DETECTORS_DIR = PROJECT_ROOT / "detecteurs"
DEFAULT_DETECTOR = "Blanci"
ENV_VAR = "KIT_DETECTEUR"
CONFIG_NAME = "detecteur.yaml"
TARGETS_NAME = "cibles.yaml"
# Fichier propre à la machine d'un détecteur autre que celui par défaut (les tests le
# remplacent par un nom absent, comme `config.LOCAL_CONFIG`).
LOCAL_NAME = "local.yaml"

# Commandes de `kit <détecteur> <commande>` (`kit/cli.py`, groupe `anuraset` compris) : noms
# interdits à un détecteur. Ici et non lus de la CLI, que ce module ne peut pas importer (elle
# lit les cibles à l'import) ; tests/interfaces/test_lanceur.py vérifie qu'ils sont les mêmes.
COMMANDS = frozenset(
    {
        "activity", "agreement", "annotate", "anuraset", "baselines", "benchmark",
        "benchmark-all", "candidates", "check-grid", "clips-export", "cluster", "cluster-label",
        "cluster-status", "detecteurs", "detector-bench", "embed", "ensemble", "evaluate",
        "export-labels", "flag", "freeze", "fusion", "fusion-bench", "heads", "heads-curve",
        "import-annotations", "import-labels", "ingest", "inventaire", "onsets", "paquet", "pca",
        "pipeline", "pistes", "poids", "prevalence", "qc", "qc-calibrate", "retrain", "score",
        "select", "sources", "status", "throughput", "tokens", "train", "upstream-bench",
    }
)  # fmt: skip


class DetecteurInconnu(ValueError):
    """Détecteur introuvable (ni un dossier de `detecteurs/`, ni un chemin de dossier), ou dont
    le nom est celui d'une commande."""


def check_name(name: str) -> None:
    """`DetecteurInconnu` si `name` (nom d'un dossier de détecteur) est celui d'une commande,
    casse ignorée : `kit qc pipeline` ne se lirait pas."""
    if name.strip().lower() in COMMANDS:
        raise DetecteurInconnu(
            f"un détecteur ne peut pas s'appeler {name!r}, nom d'une commande "
            f"(kit <détecteur> {name.strip().lower()}) : renommer son dossier"
        )


def current() -> str:
    """Le détecteur du processus : `KIT_DETECTEUR` s'il est posé (nom ou chemin de dossier),
    sinon `DEFAULT_DETECTOR`."""
    value = os.environ.get(ENV_VAR, "").strip()
    return value or DEFAULT_DETECTOR


def _looks_like_path(value: str | Path) -> bool:
    text = str(value)
    return isinstance(value, Path) or "/" in text or "\\" in text or Path(text).is_absolute()


def _folders() -> list[Path]:
    if not DETECTORS_DIR.is_dir():
        return []
    return sorted((p for p in DETECTORS_DIR.iterdir() if p.is_dir()), key=lambda p: p.name.lower())


def list_detectors() -> list[str]:
    """Noms des détecteurs de `detecteurs/` : les dossiers qui ont un `detecteur.yaml` ou un
    `cibles.yaml` (un dossier vide ou de travail n'en est pas un)."""
    return [
        p.name for p in _folders() if (p / CONFIG_NAME).is_file() or (p / TARGETS_NAME).is_file()
    ]


def detector_dir(name: str | Path | None = None) -> Path:
    """Dossier du détecteur `name` (défaut : `current()`) : un nom de `detecteurs/`, insensible à
    la casse, ou un chemin de dossier (le lanceur d'un détecteur passe le sien ; relatif : au
    dossier courant). `DetecteurInconnu` s'il est introuvable, avec la liste des détecteurs, ou
    si son dossier porte le nom d'une commande (`check_name`)."""
    folder = _find(current() if name is None or str(name).strip() == "" else name)
    check_name(folder.name)
    return folder


def _find(value: str | Path) -> Path:
    if _looks_like_path(value):
        # Chemin résolu (liens, jonctions, lecteur subst, `%~dp0` d'un lanceur) ; un dossier de
        # `detecteurs/` reprend le nom de son dossier, quelle que soit la casse tapée.
        folder = Path(value).expanduser().resolve()
        if not folder.is_dir():
            raise DetecteurInconnu(f"détecteur introuvable : le dossier {folder} n'existe pas")
        if _same(folder.parent, DETECTORS_DIR):
            for known in _folders():
                if known.name.lower() == folder.name.lower():
                    return known
        return folder
    wanted = str(value).strip().lower()
    for folder in _folders():
        if folder.name.lower() == wanted:
            return folder
    known = ", ".join(name.lower() for name in list_detectors()) or "aucun"
    raise DetecteurInconnu(
        f"détecteur inconnu : {value!r} (détecteurs de {DETECTORS_DIR} : {known} ; "
        "ou un chemin de dossier)"
    )


def detector_name(name: str | Path | None = None) -> str:
    """Nom du détecteur : celui de son dossier (« Blanci », « Kwata »…)."""
    return detector_dir(name).name


def _same(a: Path, b: Path) -> bool:
    """Même dossier, une fois résolus les liens et la casse (Windows)."""
    return os.path.normcase(str(Path(a).resolve())) == os.path.normcase(str(Path(b).resolve()))


def is_default(name: str | Path | None = None) -> bool:
    """Le détecteur est-il celui par défaut (`Blanci`), désigné par son nom ou par son dossier ?"""
    return _same(detector_dir(name), DETECTORS_DIR / DEFAULT_DETECTOR)


def targets_file(name: str | Path | None = None) -> Path:
    """`<dossier>/cibles.yaml` : les cibles du détecteur (lu par `inputs/labels.py`)."""
    return detector_dir(name) / TARGETS_NAME


def config_file(name: str | Path | None = None) -> Path:
    """`<dossier>/detecteur.yaml` : ses réglages, par-dessus `config/default.yaml`."""
    return detector_dir(name) / CONFIG_NAME


def local_file(name: str | Path | None = None) -> Path:
    """Fichier propre à la machine : `config/local.yaml` pour le détecteur par défaut (inchangé,
    DECISIONS n° 192), `<dossier>/local.yaml` pour les autres. Il peut ne pas exister."""
    if is_default(name):
        from kit.core import config  # import tardif : config importe ce module

        return config.LOCAL_CONFIG
    return detector_dir(name) / LOCAL_NAME


def annotations_dir(name: str | Path | None = None) -> Path:
    """Projet d'annotation du détecteur : `annotations/` à la racine du dépôt pour le détecteur
    par défaut (inchangé), `<dossier>/annotations` pour les autres."""
    if is_default(name):
        return PROJECT_ROOT / "annotations"
    return detector_dir(name) / "annotations"
