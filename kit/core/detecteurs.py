"""Les détecteurs du template : un dossier par détecteur sous `detecteurs/`.

Un détecteur a son nom (celui de son dossier), ses cibles (`cibles.yaml`), ses réglages
(`detecteur.yaml`, surcouche de `config/default.yaml`), son fichier propre à la machine
(`local.yaml`, ignoré par git : où sont ses données sur cette machine), son projet d'annotation
(`annotations/`), ses enregistrements (`audio/`) et ses données (`data/`). Tous suivent les
mêmes règles, Blanci (le cas d'étude d'origine) compris : aucun détecteur par défaut, aucun
cas à part (DECISIONS n° 228).

Un processus = un détecteur : il est choisi par la variable d'environnement `KIT_DETECTEUR`
(nom ou chemin de dossier), que le lanceur (`kit <détecteur> <commande>`, `kit/lanceur.py`)
pose avant tout import, car les cibles sont lues à l'import de `kit.inputs.labels`. Sans la
variable, `current()` refuse : un script ou un notebook nomme son détecteur
(`os.environ.setdefault("KIT_DETECTEUR", "Blanci")` avant d'importer `kit`).

Un détecteur ne peut pas porter le nom d'une commande (`COMMANDS`) : `kit qc` serait ambigu.
`kit/nouveau.py` en crée un (`kit <nom> nouveau`).

Aucun import de `kit.core.config` au chargement : `config` importe ce module.
"""

from __future__ import annotations

import os
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
# `KIT_PROJETS` : les projets rangés ailleurs que dans le code (dossier sans installation).
DETECTORS_DIR = Path(os.environ.get("KIT_PROJETS") or PROJECT_ROOT / "detecteurs")
ENV_VAR = "KIT_DETECTEUR"
CONFIG_NAME = "detecteur.yaml"
TARGETS_NAME = "cibles.yaml"
ANNOTATIONS_NAME = "annotations"
# Fichier propre à la machine (les tests le remplacent par un nom absent).
LOCAL_NAME = "local.yaml"

# Commandes de `kit <détecteur> <commande>` (`kit/cli.py`, groupe `anuraset` compris, plus
# `nouveau`, que le lanceur passe à `kit/nouveau.py` sans importer la CLI) : noms interdits à un
# détecteur. Ici et non lus de la CLI, que ce module ne peut pas importer (elle lit les cibles à
# l'import) ; tests/interfaces/test_lanceur.py vérifie qu'ils sont les mêmes.
COMMANDS = frozenset(
    {
        "activity", "agreement", "annotate", "anuraset", "baselines", "benchmark",
        "benchmark-all", "candidates", "check-grid", "clips-export", "cluster", "cluster-label",
        "cluster-status", "convertir", "copier-base", "detecteurs", "detector-bench",
        "elusion-bilan", "elusion-tirage", "embed", "ensemble", "evaluate",
        "export-labels", "flag", "freeze", "fusion", "fusion-bench", "heads", "heads-curve",
        "import-annotations", "import-labels", "ingest", "inventaire", "nouveau", "onsets",
        "paquet", "pca", "pipeline", "pistes", "poids", "prevalence", "qc", "qc-calibrate",
        "rattacher", "retrain", "score",
        "select", "seuil", "sources", "status", "tableau", "throughput", "tokens", "train",
        "upstream-bench",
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
    """Le détecteur du processus : `KIT_DETECTEUR` (nom ou chemin de dossier). Absent :
    `DetecteurInconnu`, qui dit comment le choisir (il n'y a pas de détecteur par défaut)."""
    value = os.environ.get(ENV_VAR, "").strip()
    if not value:
        known = ", ".join(name.lower() for name in list_detectors()) or "aucun"
        raise DetecteurInconnu(
            "aucun détecteur choisi : lancer `kit <détecteur> <commande>`, ou poser la variable "
            f"{ENV_VAR} (nom d'un dossier de detecteurs/, ou chemin) avant d'importer kit "
            f"(détecteurs : {known})"
        )
    return value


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


def cli_name(folder: str | Path) -> str:
    """Ce qui se tape après `kit` pour le détecteur du dossier `folder` : son nom en minuscules
    s'il est sous `detecteurs/` (`kit kwata tableau`), sinon son chemin entre guillemets
    (`kit "D:\\partenaire\\Strixv" tableau`) : un nom seul serait cherché dans `detecteurs/`, où
    il est inconnu, ou y désignerait un autre détecteur du même nom. Commandes affichées par la
    chaîne, le tableau de bord, `kit <nom> nouveau` ; même règle que l'aide de `kit/lanceur.py`."""
    folder = Path(folder)
    if _same(folder.parent, DETECTORS_DIR):
        return folder.name.lower()
    return f'"{folder}"'


def targets_file(name: str | Path | None = None) -> Path:
    """`<dossier>/cibles.yaml` : les cibles du détecteur (lu par `inputs/labels.py`)."""
    return detector_dir(name) / TARGETS_NAME


def config_file(name: str | Path | None = None) -> Path:
    """`<dossier>/detecteur.yaml` : ses réglages, par-dessus `config/default.yaml`."""
    return detector_dir(name) / CONFIG_NAME


def local_file(name: str | Path | None = None) -> Path:
    """`<dossier>/local.yaml` : ce qui est propre à cette machine (où sont l'audio, la base, les
    stocks quand ils ne sont pas dans le dossier du détecteur ; réglages de l'encodeur). Ignoré
    par git ; il peut ne pas exister."""
    return detector_dir(name) / LOCAL_NAME


def annotations_dir(name: str | Path | None = None) -> Path:
    """`<dossier>/annotations` : le projet d'annotation du détecteur (étiquettes, annotateurs,
    files d'écoute, en-tête du poste, exports d'annotations versionnés)."""
    return detector_dir(name) / ANNOTATIONS_NAME


def inside(path: str | Path, name: str | Path | None = None) -> bool:
    """`path` est-il dans le dossier du détecteur ? Un chemin hors du dossier vient de son
    `local.yaml` (disque externe, autre dossier de la machine) : absent, il veut dire un disque
    non branché plutôt qu'un détecteur neuf."""
    folder = os.path.normcase(os.path.abspath(detector_dir(name)))
    target = os.path.normcase(os.path.abspath(path))
    return target == folder or target.startswith(folder + os.sep)
