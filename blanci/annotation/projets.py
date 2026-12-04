"""Projets du poste d'annotation : un projet est un préréglage (en-tête, étiquettes et qualités,
files d'écoute, boîte à outils du visualiseur, style), choisi dans le panneau de gauche à côté
de l'annotateur.

Le projet de départ (`DEFAULT_PROJECT`) est celui d'origine : ses fichiers sont ceux du dossier
d'annotations du détecteur (`detecteurs.annotations_dir` : `annotations/` du dépôt pour Blanci,
`detecteurs/<Nom>/annotations/` pour un autre ; `entete/`, `etiquettes.json`, `files_ecoute/`,
`boite_a_outils.json`). Un autre projet vit dans son sous-dossier `projets/<nom>/` (mêmes noms
de fichiers). Un détecteur autre que Blanci reçoit au premier lancement du poste un projet de
départ tiré de ses cibles (`ensure_start_project` : son en-tête ; ses étiquettes sont celles
des cibles tant que le projet n'en change pas). La boîte à outils (🧰 du
visualiseur : boutons et étiquettes affichés) est un préréglage du projet, le même pour tous
ses annotateurs ; les réglages d'oreille (bande, volume, zones tampons) restent à chacun,
dans son navigateur. Le style de chaque projet, lui, est
gardé avec les préférences de l'utilisateur (`habillage.py`). Les annotations validées restent
dans la base commune : elles portent l'espèce et l'étiquette, pas le projet.

`activate` redirige les fichiers d'en-tête et d'étiquettes vers ceux du projet pour la
séance en cours ; les modules les lisent à chaque appel.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from blanci.annotation import bandeau, etiquettes
from blanci.annotation.habillage import DEFAULT_PROJECT
from blanci.core import detecteurs

# Dossier d'annotations du détecteur du processus (Blanci : `annotations/` du dépôt, comme avant
# le gabarit) ; les globales ci-dessous en partent, les tests les remplacent.
ANNOTATIONS_DIR = detecteurs.annotations_dir()
PROJECTS_DIR = ANNOTATIONS_DIR / "projets"
QUEUES_NAME = "files_ecoute"
TOOLBOX_NAME = "boite_a_outils.json"
DEFAULT_TOOLBOX = ANNOTATIONS_DIR / TOOLBOX_NAME
# Réglages du projet hors en-tête et étiquettes : ses encodeurs (apprentissage automatique).
SETTINGS_NAME = "projet.json"
DEFAULT_SETTINGS = ANNOTATIONS_DIR / SETTINGS_NAME

# Fichiers du projet de départ, à remettre quand on y revient.
_default_files: dict[str, Path] = {}


def project_dir(name: str) -> Path | None:
    """Dossier du projet, ou None pour le projet de départ."""
    return None if name == DEFAULT_PROJECT else PROJECTS_DIR / name


def list_projects() -> list[str]:
    """Le projet de départ, puis les projets de `PROJECTS_DIR` par ordre alphabétique."""
    found = (
        sorted(p.name for p in PROJECTS_DIR.iterdir() if p.is_dir())
        if PROJECTS_DIR.is_dir()
        else []
    )
    return [DEFAULT_PROJECT, *found]


def label(name: str) -> str:
    """Nom affiché du projet ; le projet de départ prend celui de l'espèce de son en-tête (à
    défaut, celui de l'en-tête de départ du détecteur, `bandeau.start_header`)."""
    if name != DEFAULT_PROJECT:
        return name
    from blanci.annotation.bandeau import read_header, start_header

    return (read_header(header_dir(name)) or start_header())["species"]


def _valid_name(name: str, keep: str | None = None) -> str:
    """`name` nettoyé ; ValueError s'il est vide, déjà pris (sauf par `keep`) ou impropre à un
    dossier."""
    name = re.sub(r"\s+", " ", name or "").strip()
    if not name:
        raise ValueError("Écrire le nom du projet.")
    if re.search(r'[\\/:*?"<>|]', name) or name.startswith(".") or name == DEFAULT_PROJECT:
        raise ValueError(
            'Nom de projet impossible : éviter / \\ : * ? " < > | et le point initial.'
        )
    taken = [p.casefold() for p in list_projects() if p != keep]
    if name.casefold() in taken or name.casefold() == label(DEFAULT_PROJECT).casefold():
        raise ValueError(f"Le projet « {name} » existe déjà.")
    return name


def create_project(name: str) -> str:
    """Crée le projet (dossiers vides : en-tête et étiquettes d'origine tant qu'on n'y touche
    pas) et renvoie son nom. ValueError si le nom est vide, déjà pris ou impropre à un dossier."""
    name = _valid_name(name)
    (PROJECTS_DIR / name / QUEUES_NAME).mkdir(parents=True)
    return name


def rename_project(old: str, new: str) -> str:
    """Renomme le dossier du projet `old` (pas le projet de départ) ; renvoie le nouveau nom.
    Le style retenu pour lui le suit (`habillage.rename_style`)."""
    from blanci.annotation.habillage import rename_style

    if old == DEFAULT_PROJECT:
        raise ValueError("Le projet de départ ne se renomme pas.")
    new = _valid_name(new, keep=old)
    if new != old:
        (PROJECTS_DIR / old).rename(PROJECTS_DIR / new)
        rename_style(old, new)
    return new


def header_dir(name: str) -> Path:
    """Dossier de l'en-tête du projet `name` (celui d'origine pour le projet de départ)."""
    folder = project_dir(name)
    if folder is None:
        return _default_files.get("header") or bandeau.HEADER_DIR
    return folder / "entete"


def labels_file(name: str) -> Path:
    """Fichier des étiquettes du projet `name` (celui d'origine pour le projet de départ)."""
    folder = project_dir(name)
    if folder is None:
        return _default_files.get("labels") or etiquettes.LABELS_FILE
    return folder / "etiquettes.json"


def _ours(path: Path) -> bool:
    return PROJECTS_DIR in path.parents


def activate(name: str) -> Path | None:
    """Met en service le projet `name` : en-tête et étiquettes redirigés vers ses fichiers.
    Renvoie le dossier de ses files d'écoute, ou None pour le projet de départ (celui de
    `paths.queues`). Un projet disparu ramène au projet de départ."""
    # Les fichiers du projet de départ : ceux que les modules ont quand nous n'y avons pas
    # touché (un test peut avoir posé les siens).
    if not _ours(bandeau.HEADER_DIR):
        _default_files["header"] = bandeau.HEADER_DIR
    if not _ours(etiquettes.LABELS_FILE):
        _default_files["labels"] = etiquettes.LABELS_FILE
    folder = project_dir(name)
    if folder is None or not folder.is_dir():
        bandeau.HEADER_DIR = _default_files["header"]
        etiquettes.LABELS_FILE = _default_files["labels"]
        return None
    bandeau.HEADER_DIR = folder / "entete"
    etiquettes.LABELS_FILE = folder / "etiquettes.json"
    return folder / QUEUES_NAME


def toolbox_file(name: str) -> Path:
    """Fichier de la boîte à outils du projet `name` (`annotations/` pour le projet de départ)."""
    folder = project_dir(name)
    return DEFAULT_TOOLBOX if folder is None else folder / TOOLBOX_NAME


def _clean_toolbox(data) -> dict:
    """{tools : {outil : affiché}, labelsOn : [codes]}, et gapS (écart des pointillés autour
    du curseur, en s, s'il a été choisi) ; le reste est ignoré."""
    data = data if isinstance(data, dict) else {}
    tools = data.get("tools") if isinstance(data.get("tools"), dict) else {}
    labels = data.get("labelsOn") if isinstance(data.get("labelsOn"), list) else []
    out = {
        "tools": {str(k): bool(v) for k, v in tools.items()},
        "labelsOn": list(dict.fromkeys(str(c) for c in labels)),
    }
    try:
        gap = float(data.get("gapS"))
    except (TypeError, ValueError):
        gap = 0.0
    if 0 < gap <= 60:
        out["gapS"] = gap
    return out


def read_toolbox(name: str) -> dict | None:
    """Boîte à outils retenue pour le projet `name`, ou None s'il n'en a pas encore (le
    visualiseur garde alors celle du navigateur, et l'enregistre au premier changement)."""
    try:
        return _clean_toolbox(json.loads(toolbox_file(name).read_text(encoding="utf-8")))
    except (OSError, ValueError):
        return None


def toolbox_for(name: str) -> dict | None:
    """Boîte à outils à mettre en service à l'ouverture du projet `name` : la sienne ; pour un
    projet qui n'en a pas encore, celle de départ (aucun outil choisi : les réglages par défaut
    du visualiseur), sauf le projet de départ (None : le visualiseur reprend celle que le
    navigateur gardait avant que la boîte soit rangée dans les projets, et l'enregistre)."""
    found = read_toolbox(name)
    if found is None and project_dir(name) is not None:
        return _clean_toolbox({})
    return found


def settings_file(name: str) -> Path:
    """Fichier des réglages du projet `name` (`annotations/` pour le projet de départ)."""
    folder = project_dir(name)
    return DEFAULT_SETTINGS if folder is None else folder / SETTINGS_NAME


def read_encoders(name: str) -> list[str] | None:
    """Encodeurs liés au projet `name` (ceux dont il se sert pour tirer ses files, et dont les
    fenêtres règlent les pointillés autour du curseur) ; [] : annotation seule, sans apprentissage
    automatique ; None : pas dit (projet d'avant ce réglage), tous ceux encodés."""
    try:
        data = json.loads(settings_file(name).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    found = data.get("encodeurs") if isinstance(data, dict) else None
    return None if not isinstance(found, list) else list(dict.fromkeys(str(e) for e in found))


def save_encoders(name: str, encoders: list[str] | None) -> None:
    """Enregistre les encodeurs du projet `name` (None : retire le réglage, tous ceux encodés)."""
    path = settings_file(name)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        data = {}
    data = data if isinstance(data, dict) else {}
    if encoders is None:
        data.pop("encodeurs", None)
    else:
        data["encodeurs"] = list(dict.fromkeys(encoders))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def save_toolbox(name: str, data) -> dict:
    """Enregistre la boîte à outils du projet `name` ; la renvoie, nettoyée. ValueError si le
    projet n'existe plus."""
    clean = _clean_toolbox(data)
    path = toolbox_file(name)
    if not path.parent.is_dir():
        raise ValueError(f"Projet introuvable : {name}")
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(clean, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(path)
    return clean


def ensure_start_project() -> Path | None:
    """Projet de départ d'un détecteur autre que Blanci, créé au premier lancement du poste dans
    `ANNOTATIONS_DIR` (`detecteurs/<Nom>/annotations/`) : `entete/entete.json`, l'en-tête tiré
    des cibles du détecteur (titre : son nom ; taxons : ses cibles ; ni chant ni sprite,
    `bandeau.detector_header`), s'il n'en a pas encore ; un en-tête déjà là n'est jamais
    réécrit. Renvoie le dossier, ou None pour Blanci (rien n'est créé : ses fichiers sont ceux
    d'avant le gabarit).

    Rien d'autre n'est écrit d'avance : sans `etiquettes.json`, `etiquettes.read_set` tire à
    chaque lecture les étiquettes des cibles (chant, plusieurs, douteux de chacune, puis faux
    ami), et le fichier n'est écrit qu'au premier changement d'étiquette dans le poste. Limite :
    une fois ce fichier écrit, une cible ajoutée plus tard à `cibles.yaml` n'entre plus d'office
    dans la liste proposée (à y remettre au crayon ✎ du visualiseur). Les files d'écoute
    (`files_ecoute/`, ou `paths.queues`) se créent avec la première file écrite
    (`selection.write_queue`)."""
    if detecteurs.is_default():
        return None
    head = header_dir(DEFAULT_PROJECT)
    if bandeau.read_header(head) is None:
        head.mkdir(parents=True, exist_ok=True)
        text = json.dumps(bandeau.detector_header(), ensure_ascii=False, indent=2) + "\n"
        (head / "entete.json").write_text(text, encoding="utf-8")
    return ANNOTATIONS_DIR
