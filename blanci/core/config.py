"""Chargement de la configuration YAML, en couches.

Dans l'ordre, chacune fusionnée clé par clé par-dessus la précédente (`_merge`) :
1. `config/default.yaml` : générique, rien d'un détecteur ni d'une machine ;
2. `detecteurs/<Nom>/detecteur.yaml` du détecteur (`blanci.core.detecteurs`) ;
3. `config/machine.yaml` s'il existe (ignoré par git) : réglages de la machine communs à tous
   les détecteurs (poids des encodeurs, OpenVINO…) ;
4. le fichier passé à `--config`, sinon le fichier local du détecteur s'il existe
   (`config/local.yaml` pour Blanci) : `--config` le remplace, il ne s'y ajoute pas.

Chemins : un chemin relatif de `paths` part de `paths.root`, elle-même relative au dossier du
détecteur (vide : ce dossier ; Blanci : `../..`, la racine du dépôt, comme avant le gabarit).
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import yaml

from blanci.core import detecteurs

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CONFIG = PROJECT_ROOT / "config" / "default.yaml"
LOCAL_CONFIG = PROJECT_ROOT / "config" / "local.yaml"
MACHINE_CONFIG = PROJECT_ROOT / "config" / "machine.yaml"


def default_user_config(detecteur: str | Path | None = None) -> Path | None:
    """Fichier local du détecteur s'il existe (`config/local.yaml` pour Blanci) : la commande et
    le poste le prennent sans `--config`."""
    local = detecteurs.local_file(detecteur)
    return local if local.is_file() else None


def _merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    """`override` par-dessus `base`, section par section. Une section vide dans le fichier
    utilisateur (`qc:` suivi de commentaires seulement, lue None) garde celle par défaut au
    lieu de la remplacer par None."""
    out = dict(base)
    for key, value in override.items():
        if value is None and isinstance(out.get(key), dict):
            continue
        if isinstance(value, dict) and isinstance(out.get(key), dict):
            out[key] = _merge(out[key], value)
        else:
            out[key] = value
    return out


def _read_layer(path: Path) -> dict[str, Any]:
    data = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
    if "sequential" in data:  # ancien nom de la section signal_processing (n° 175)
        data.setdefault("signal_processing", data.pop("sequential"))
    return data


def config_layers(path: Path | None = None, detecteur: str | Path | None = None) -> list[Path]:
    """Fichiers lus par `load_config`, dans l'ordre de fusion (seulement ceux qui existent, sauf
    `path`, qui doit exister) : pour savoir quoi surveiller avant de relire la configuration."""
    layers = [DEFAULT_CONFIG]
    own = detecteurs.config_file(detecteur)
    if own.is_file():
        layers.append(own)
    if MACHINE_CONFIG.is_file():
        layers.append(MACHINE_CONFIG)
    user = Path(path) if path is not None else default_user_config(detecteur)
    if user is not None:
        layers.append(user)
    return layers


def load_config(path: Path | None = None, detecteur: str | Path | None = None) -> dict[str, Any]:
    """Configuration complète du détecteur `detecteur` (défaut : celui du processus,
    `detecteurs.current()`), couche par couche (docstring du module). `path` (`--config`)
    remplace le fichier local du détecteur. Le résultat porte `cfg["detecteur"]` : son nom et
    son dossier (chemin absolu), d'où partent les chemins relatifs (`config_path`)."""
    folder = detecteurs.detector_dir(detecteur)
    cfg: dict[str, Any] = {}
    for layer in config_layers(path, folder):
        cfg = _merge(cfg, _read_layer(layer))
    cfg["detecteur"] = {"nom": folder.name, "dossier": str(folder)}
    if not detecteurs.is_default(folder):
        _check_own_data(cfg)
    return cfg


# Chemins où un détecteur écrit : ils ne doivent jamais être ceux d'A. blanci. `raw` n'y est
# pas : l'audio n'est que lu, et un détecteur (Rain, Gunshot) peut partager le corpus de l'ONF.
WRITTEN_PATHS = ("db", "embeddings", "reports", "models")


def _check_own_data(cfg: dict[str, Any]) -> None:
    """ValueError si un détecteur autre que Blanci écrirait dans les données d'A. blanci : sa
    racine des chemins est celle du dépôt (`paths.root: ../..`, copié du detecteur.yaml de
    Blanci : data/ = jonction vers le disque de données), sa base est `data/db/blanci.sqlite`,
    ou l'un de ses chemins écrits (`WRITTEN_PATHS` : base, stocks, rapports, têtes) est celui
    de la configuration résolue de Blanci sur cette machine (`_blanci_paths` : son
    `config/local.yaml` et `config/machine.yaml` compris). Ce dernier cas est celui d'un
    `--config config/local.yaml` repris pour un autre détecteur, ou d'un `local.yaml` copié de
    celui de Blanci : sans lui, l'inventaire de ce détecteur réécrirait les drapeaux de la vraie
    base d'A. blanci. Limite : deux chemins différents qui mènent au même dossier par une
    jonction ou un lecteur `subst` ne sont pas reconnus."""
    name = cfg["detecteur"]["nom"]
    blanci_db = PROJECT_ROOT / "data" / "db" / "blanci.sqlite"
    if _same_path(paths_root(cfg), PROJECT_ROOT) or _same_path(config_path(cfg, "db"), blanci_db):
        raise ValueError(
            f"détecteur {name} : paths.root ou paths.db mène aux données "
            "d'A. blanci (racine du dépôt, data/db/blanci.sqlite). Ne copier du detecteur.yaml "
            "de Blanci que ce qui change, jamais `paths` (vide : le dossier du détecteur)."
        )
    for key, theirs in _blanci_paths().items():
        if (cfg.get("paths") or {}).get(key) and _same_path(config_path(cfg, key), theirs):
            raise ValueError(
                f"détecteur {name} : paths.{key} ({config_path(cfg, key)}) est celui "
                "d'A. blanci sur cette machine. Ne pas reprendre config/local.yaml (le fichier "
                "local de Blanci) pour un autre détecteur, ni en copier `paths` : son fichier "
                f"local est detecteurs/{name}/local.yaml, ses chemins vides partent de son "
                "dossier."
            )


def _blanci_paths() -> dict[str, Path]:
    """Chemins écrits (`WRITTEN_PATHS`) de la configuration résolue de Blanci sur cette machine
    (`load_config` du détecteur par défaut : default.yaml, son detecteur.yaml, machine.yaml,
    config/local.yaml ; la garde n'y est pas appelée, pas de récursion). Configuration
    illisible ou détecteur absent (dossier de détecteurs d'un test) : {} ; la garde de
    `_check_own_data` sur data/db/blanci.sqlite reste."""
    try:
        blanci = load_config(detecteur=detecteurs.DETECTORS_DIR / detecteurs.DEFAULT_DETECTOR)
        return {key: config_path(blanci, key) for key in WRITTEN_PATHS if blanci["paths"].get(key)}
    except (OSError, ValueError, KeyError, TypeError, yaml.YAMLError):
        return {}


def _same_path(a: Path, b: Path) -> bool:
    return os.path.normcase(os.path.abspath(a)) == os.path.normcase(os.path.abspath(b))


def project_path(value: str | Path) -> Path:
    """Chemin du code : un chemin relatif (« annotations/etiquettes.json ») part de la racine du
    dépôt, pas du dossier d'où la commande est lancée ; lancée depuis D:\\, elle écrirait sinon
    sur le disque externe (DECISIONS n° 144). Les chemins de `paths` passent par
    `config_path`, qui part de la racine du détecteur."""
    path = Path(value)
    return path if path.is_absolute() else PROJECT_ROOT / path


def paths_root(cfg: dict[str, Any]) -> Path:
    """Racine des chemins relatifs de `paths` : `paths.root`, relative au dossier du détecteur
    (`cfg["detecteur"]["dossier"]`) ; vide, ce dossier. Une config sans détecteur (dictionnaire
    fait à la main) part de la racine du dépôt, comme avant le gabarit."""
    owner = (cfg.get("detecteur") or {}).get("dossier")
    base = Path(owner) if owner else PROJECT_ROOT
    root = (cfg.get("paths") or {}).get("root")
    if not root:
        return base
    root = Path(root).expanduser()
    return root if root.is_absolute() else Path(os.path.normpath(base / root))


def config_path(cfg: dict[str, Any], key: str) -> Path:
    """Chemin `paths.<key>` : tel quel s'il est absolu, sinon sous `paths_root(cfg)`."""
    path = Path(cfg["paths"][key])
    return path if path.is_absolute() else paths_root(cfg) / path


def weights_dir(cfg: dict[str, Any]) -> Path:
    """Dossier des poids des encodeurs (bacpipe, paquets ONNX, BirdNET 3.0) : `paths.weights`,
    partagé entre détecteurs (souvent dans `config/machine.yaml`) ; vide, `paths.models` (les
    têtes du détecteur), comme avant le gabarit."""
    if (cfg.get("paths") or {}).get("weights"):
        return config_path(cfg, "weights")
    return config_path(cfg, "models")
