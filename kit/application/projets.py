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
import shutil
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


def can_reopen(folder: str | Path) -> bool:
    """Le projet ouvert `folder` peut-il être relancé depuis une page ? Il faut le superviseur, et
    un projet de `detecteurs/` : il relit le dernier projet par son nom, et un dossier d'ailleurs
    n'est jamais retenu."""
    return supervised() and Path(folder).parent == detecteurs.DETECTORS_DIR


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


def targets_problem(folder: Path, error: Exception) -> str:
    """L'erreur de lecture du `cibles.yaml` de `folder` en une ligne qui nomme le fichier : une
    erreur de YAML ou d'encodage ne le dit pas (écrite alors comme pour les réglages : ligne,
    cause fréquente, `config._yaml_error`), ni une date impossible (`ValueError` de PyYAML), ni
    celle d'un fichier mal formé (`AttributeError`, `TypeError` : « - blanci » au lieu de
    « - {code: blanci} »)."""
    from kit.core.config import _yaml_error, not_utf8, read_yaml

    path = folder / detecteurs.TARGETS_NAME
    if isinstance(error, UnicodeDecodeError):
        return str(not_utf8(path, error))
    if isinstance(error, yaml.YAMLError):
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:  # effacé depuis : la ligne et la cause se disent sans lui
            text = ""
        return str(_yaml_error(path, text, error))
    if isinstance(error, (AttributeError, TypeError)):
        return (
            f"{path} : mal formé ; attendu, sous `cibles:`, une ligne "
            f"« - {{code: …, espece: …}} » par cible (détail : {error})"
        )
    if isinstance(error, ValueError) and str(path) not in str(error):
        try:  # erreur de lecture (date impossible) : la lecture commune la dit en entier
            read_yaml(path)
        except ValueError as clear:
            return str(clear)
        except OSError:
            pass
        return f"{path} : {error}"
    return str(error)


def read_targets_text(folder: Path) -> list[str]:
    """Cibles du projet, lues dans son `cibles.yaml` : « A. blanci (blanci) », une par cible.
    `ValueError` ou `OSError` si le fichier manque ou ne se lit pas (YAML illisible ou titre écrit
    deux fois compris, `config.read_yaml` : la barre latérale, dessinée avant toute page, ne doit
    jamais s'arrêter dessus)."""
    from kit.core.config import read_yaml

    targets = read_yaml(folder / detecteurs.TARGETS_NAME).get("cibles")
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
    except (OSError, ValueError) as error:
        project.problem = f"cibles illisibles : {error}"
    try:
        cfg = load_config(detecteur=folder)
        project.database = config_path(cfg, "db")
        project.has_database = project.database.is_file()
        entry = last_journal_entry(config_path(cfg, "reports") / JOURNAL_NAME)
    except (OSError, ValueError, KeyError, TypeError, AttributeError, yaml.YAMLError) as error:
        project.problem = project.problem or f"configuration illisible : {error}"
        return project
    if entry is not None:
        project.last_when, project.last_step = entry
    return project


def projects() -> list[Project]:
    """Tous les projets de `detecteurs/`, dans l'ordre alphabétique."""
    return [describe(name) for name in detecteurs.list_detectors()]


# Décalage horaire du site, et ses bornes (heure locale − UTC, en heures) : les fuseaux du monde.
OFFSET_KEY = "recorder.filename_utc_offset_h"
OFFSET_BOUNDS = (-12.0, 14.0)


def model_offset(name: str) -> float | None:
    """Décalage horaire du site écrit dans le `detecteur.yaml` du projet `name` (la valeur de
    départ d'un projet qui en part) ; None s'il ne le dit pas ou ne se lit pas."""
    from kit.core.config import _read_layer

    path = detecteurs.DETECTORS_DIR / name / detecteurs.CONFIG_NAME
    try:
        return float(_read_layer(path)["recorder"]["filename_utc_offset_h"])
    except (OSError, ValueError, KeyError, TypeError):
        return None


def offset_in_bounds(hours: float) -> bool:
    """Un décalage qui existe (`OFFSET_BOUNDS`) ? Une faute de frappe dans un `detecteur.yaml`
    (15, 30) sort des bornes, et le champ de Streamlit refuserait de s'afficher avec elle."""
    low, high = OFFSET_BOUNDS
    return low <= float(hours) <= high


def written_offset(hours: float) -> int | float:
    """Le décalage comme on l'écrit à la main : -3 plutôt que -3.0."""
    return int(hours) if float(hours).is_integer() else float(hours)


def create_project(
    name: str,
    espece: str,
    code: str = "",
    model: str | None = None,
    utc_offset_h: float | None = None,
) -> tuple[Path, list[str]]:
    """Crée le projet `name` (une cible : `espece`, `code`, tiré du nom de l'espèce s'il est
    vide), réglages repris du détecteur `model` s'il est donné : la fonction de
    `kit <nom> nouveau` (`nouveau.create`), que l'application ne réécrit pas. Rend son dossier et
    les réglages du modèle à revoir (`nouveau.model_warnings`). Ses erreurs (`ValueError` : nom
    pris, nom d'une commande, code refusé, configuration illisible…) remontent telles quelles.

    `utc_offset_h` : heure locale du site − UTC, obligatoire (`ValueError` sans elle, avant toute
    écriture) et écrite dans le `detecteur.yaml` du projet : toutes les heures et tous les jours
    locaux en dépendent, et la valeur générique (0) décalait les courbes d'activité sans rien
    dire. Déjà celle du modèle, elle n'est pas réécrite. Si elle ne peut pas être écrite (section
    `recorder` du modèle écrite en ligne), le dossier créé est retiré et l'erreur nomme le
    `detecteur.yaml` du modèle."""
    from kit import nouveau
    from kit.core.reglages import write_settings

    if utc_offset_h is None:
        raise ValueError(
            "le décalage horaire du site est nécessaire (heure locale − UTC : −3 en Guyane, 0 "
            "pour un site à l'heure UTC)"
        )
    if not offset_in_bounds(utc_offset_h):
        low, high = OFFSET_BOUNDS
        raise ValueError(f"décalage horaire du site : {utc_offset_h:g} (de {low:g} à {high:g})")
    targets = nouveau.targets_from([espece], [code] if code.strip() else [])
    folder = Path(nouveau.create(name, targets, model=model or None))
    try:
        write_settings(
            folder / detecteurs.CONFIG_NAME,
            {OFFSET_KEY: written_offset(utc_offset_h)},
            "décalage horaire du site, donné à la création",
        )
    except (OSError, ValueError) as error:
        shutil.rmtree(folder, ignore_errors=True)  # comme `nouveau.create` : rien à moitié
        if model and isinstance(error, ValueError):  # la copie retirée, c'est le modèle à corriger
            source = detecteurs.detector_dir(model) / detecteurs.CONFIG_NAME
            raise ValueError(
                f"projet non créé : le décalage horaire {utc_offset_h:g} ne peut pas être écrit "
                f"dans les réglages repris de {source} ({error}). Y écrire la section sur "
                "plusieurs lignes, ou partir d'un autre projet"
            ) from error
        raise
    warnings = nouveau.model_warnings(folder, model) if model else []
    # Le décalage vient d'être donné : il n'est plus à revoir.
    return folder, [line for line in warnings if not line.startswith(f"{OFFSET_KEY} ")]
