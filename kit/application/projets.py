"""Les projets de l'application : un projet = un détecteur = un dossier `detecteurs/<Nom>/`.

Ce module n'importe rien qui lise des cibles (`kit.inputs.labels` et ce qui l'importe) : la
page Projets tourne aussi dans un serveur sans détecteur (premier lancement, ou dernier projet
disparu), où ces imports échoueraient.

Le dernier projet ouvert est gardé dans un petit fichier JSON par utilisateur
(`~/.kit/application.json`, déplacé par `KIT_APPLICATION_PREFS` dans les tests). Changer de
projet relance le serveur (`request_restart`) : le superviseur (`__main__.py`) voit le code de
sortie `RESTART_CODE` et redémarre Streamlit sur le même port avec le projet retenu ; l'onglet
du navigateur se reconnecte seul.
"""

from __future__ import annotations

import json
import os
import re
import threading
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

from kit.core import detecteurs

PREFS_ENV = "KIT_APPLICATION_PREFS"
# Posée par le superviseur : sans elle (Streamlit lancé à la main), personne ne relancerait le
# serveur après sa sortie, et changer de projet le fermerait.
SUPERVISOR_ENV = "KIT_APPLICATION_SUPERVISEUR"
# Code de sortie du serveur qui demande au superviseur de le relancer (EX_TEMPFAIL de sysexits).
RESTART_CODE = 75
# Délai avant la sortie : le temps que la page affiche « Ouverture de … » dans le navigateur.
RESTART_DELAY_S = 0.8
# Journal de la chaîne (`pipeline.JOURNAL_NAME`, que ce module ne peut pas importer : `pipeline`
# lit les cibles à l'import ; un test vérifie qu'ils sont égaux).
JOURNAL_NAME = "pipeline.md"
_JOURNAL_HEADER = re.compile(r"^## (?P<when>\d{4}-\d\d-\d\d \d\d:\d\d) — .+ — (?P<step>\S+)\s*$")


def prefs_path() -> Path:
    """`~/.kit/application.json` ; `KIT_APPLICATION_PREFS` le déplace (tests)."""
    env = os.environ.get(PREFS_ENV)
    return Path(env) if env else Path.home() / ".kit" / "application.json"


def _read_prefs() -> dict[str, Any]:
    try:
        raw = json.loads(prefs_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return raw if isinstance(raw, dict) else {}


def last_project() -> str | None:
    """Le dernier projet ouvert, s'il existe encore dans `detecteurs/` (nom de son dossier) ;
    sinon None (premier lancement, projet renommé ou effacé)."""
    name = _read_prefs().get("projet")
    if not isinstance(name, str) or not name.strip():
        return None
    for known in detecteurs.list_detectors():
        if known.lower() == name.strip().lower():
            return known
    return None


def remember(name: str | None, first_page: str | None = None) -> None:
    """Retient `name` comme dernier projet ouvert (None : aucun, l'application ouvrira le menu),
    et la page où l'ouvrir (`first_page`, lue une fois par `pop_first_page`). Un dossier en
    lecture seule est ignoré : on perd seulement le souvenir."""
    _write_prefs({**_read_prefs(), "projet": name, "premiere_page": first_page})


def pop_first_page(current: str | None) -> str | None:
    """La page où ouvrir le projet `current` qu'on vient de choisir (adresse d'une page), une
    seule fois : retirée des préférences dès qu'elle est lue. None pour un autre projet."""
    raw = _read_prefs()
    page = raw.get("premiere_page")
    if not page or current is None or raw.get("projet") != current:
        return None
    _write_prefs({**raw, "premiere_page": None})
    return str(page)


def _write_prefs(raw: dict[str, Any]) -> None:
    try:
        path = prefs_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(raw, ensure_ascii=False), encoding="utf-8")
    except OSError:
        pass


def process_project() -> str | None:
    """Projet du serveur : le dossier désigné par `KIT_DETECTEUR` s'il existe et a des réglages
    ou des cibles, sinon None (serveur sans projet : la page Projets seule). Comme pour la
    commande `kit`, ce peut être un dossier hors de `detecteurs/`."""
    value = os.environ.get(detecteurs.ENV_VAR, "").strip()
    if not value:
        return None
    try:
        folder = detecteurs.detector_dir(value)
    except detecteurs.DetecteurInconnu:
        return None
    if not any((folder / n).is_file() for n in (detecteurs.CONFIG_NAME, detecteurs.TARGETS_NAME)):
        return None
    return folder.name


def supervised() -> bool:
    """Le serveur a-t-il été lancé par le superviseur (qui le relancera) ?"""
    return os.environ.get(SUPERVISOR_ENV) == "1"


def request_restart(name: str | None, first_page: str | None = None, exit_now=os._exit) -> None:
    """Retient `name` (et la page où l'ouvrir) et termine le serveur avec `RESTART_CODE` après
    `RESTART_DELAY_S` (le superviseur le relance sur ce projet). `os._exit` et non `sys.exit` :
    le script tourne dans un fil de Streamlit, dont un `SystemExit` n'arrêterait que la page.
    `exit_now` est remplaçable dans les tests."""
    remember(name, first_page)
    timer = threading.Timer(RESTART_DELAY_S, exit_now, args=(RESTART_CODE,))
    timer.daemon = True
    timer.start()


@dataclass
class Project:
    """Ce que la page Projets montre d'un projet, sans ouvrir sa base ni lire ses cibles par
    `kit.inputs.labels`."""

    name: str
    folder: Path
    targets: list[str] = field(default_factory=list)
    problem: str | None = None
    database: Path | None = None
    has_database: bool = False
    last_step: str | None = None
    last_when: str | None = None


def read_targets_text(folder: Path) -> list[str]:
    """Cibles du projet, lues dans son `cibles.yaml` : « A. blanci (blanci) », une par cible.
    `ValueError` ou `OSError` si le fichier manque ou ne se lit pas."""
    data = yaml.safe_load((folder / detecteurs.TARGETS_NAME).read_text(encoding="utf-8")) or {}
    targets = data.get("cibles") if isinstance(data, dict) else None
    if not isinstance(targets, list) or not targets:
        raise ValueError(f"aucune cible dans {folder / detecteurs.TARGETS_NAME}")
    out = []
    for target in targets:
        if not isinstance(target, dict):
            raise ValueError(f"cible illisible dans {folder / detecteurs.TARGETS_NAME}")
        label = target.get("nom_court") or target.get("espece") or "?"
        out.append(f"{label} ({target.get('code', '?')})")
    return out


def last_journal_entry(journal: Path) -> tuple[str, str] | None:
    """(date, étape) de la dernière entrée du journal de la chaîne (`pipeline.md`), ou None."""
    try:
        lines = journal.read_text(encoding="utf-8").splitlines()
    except OSError:
        return None
    for line in reversed(lines):
        match = _JOURNAL_HEADER.match(line)
        if match:
            return match["when"], match["step"]
    return None


def describe(name: str) -> Project:
    """Le projet `name` pour la page Projets : cibles, base présente ou non, dernière étape du
    journal. Une configuration ou des cibles illisibles sont dites (`problem`), jamais levées :
    un projet cassé ne doit pas empêcher d'ouvrir les autres."""
    from kit.core.config import config_path, load_config

    folder = detecteurs.detector_dir(detecteurs.DETECTORS_DIR / name)
    project = Project(name=folder.name, folder=folder)
    try:
        project.targets = read_targets_text(folder)
    except (OSError, ValueError, yaml.YAMLError) as error:
        project.problem = f"cibles illisibles : {error}"
    try:
        cfg = load_config(detecteur=folder)
        project.database = config_path(cfg, "db")
        project.has_database = project.database.is_file()
        entry = last_journal_entry(config_path(cfg, "reports") / JOURNAL_NAME)
    except (OSError, ValueError, KeyError, TypeError, yaml.YAMLError) as error:
        project.problem = project.problem or f"configuration illisible : {error}"
        return project
    if entry is not None:
        project.last_when, project.last_step = entry
    return project


def projects() -> list[Project]:
    """Tous les projets de `detecteurs/`, dans l'ordre alphabétique."""
    return [describe(name) for name in detecteurs.list_detectors()]


def create_project(
    name: str, espece: str, code: str = "", model: str | None = None
) -> tuple[Path, list[str]]:
    """Crée le projet `name` (une cible : `espece`, `code`, tiré du nom de l'espèce s'il est
    vide), réglages repris du détecteur `model` s'il est donné : la fonction de
    `kit <nom> nouveau` (`nouveau.create`), que l'application ne réécrit pas. Rend son dossier et
    les réglages du modèle à revoir (`nouveau.model_warnings`). Ses erreurs (`ValueError` : nom
    pris, nom d'une commande, code refusé, configuration illisible…) remontent telles quelles."""
    from kit import nouveau

    targets = nouveau.targets_from([espece], [code] if code.strip() else [])
    folder = Path(nouveau.create(name, targets, model=model or None))
    return folder, (nouveau.model_warnings(folder) if model else [])
