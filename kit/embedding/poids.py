"""Poids des encodeurs : présents sur cette machine ou à télécharger, et débit attendu.

Pour le plan de la chaîne (`kit <détecteur> pipeline --dry-run`) et le clic 2 : un encodeur dont
les poids manquent les télécharge au premier encodage, sans prévenir (AudioProtoPNet : 525 Mo
de Hugging Face) ; un encodeur lent sur le processeur (AudioProtoPNet par torch) coûte des
heures. Rien n'est téléchargé ni chargé ici : on regarde seulement les dossiers.

Tailles et débits : seulement ceux relevés, avec leur source ; un encodeur absent de ces tables
n'en a pas (« taille non relevée », « débit non relevé »). Un débit déjà mesuré sur cette
machine (ligne `models` du stock) l'emporte toujours (`pipeline.encoding_plan`).
"""

from __future__ import annotations

import os
import sys
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from kit.core.config import DEFAULT_CONFIG, _read_layer, weights_dir

# Taille des poids téléchargés (Mo), par modèle (`model` de bacpipe, sinon nom de l'encodeur).
SIZES_MB: dict[str, tuple[int, str]] = {
    "perch_v2": (413, "fichier ONNX, DECISIONS n° 180"),
    "birdnet_v3_0": (345, "345 363 389 octets, config/default.yaml"),
    "audioprotopnet": (525, "Hugging Face, audit de portabilité du 09/12/2026"),
}
# Débit relevé (fenêtres/s) : (sans OpenVINO, avec OpenVINO), chacun (débit, source) ou None.
RATES: dict[str, tuple[tuple[float, str] | None, tuple[float, str] | None]] = {
    "perch_v2": ((21.0, "processeur, lot de 1, n° 172"), None),
    "birdnet_v3_0": (None, (34.6, "Iris Xe, lot de 4, deux requêtes, n° 222")),
    # Avec OpenVINO, « environ 10 fois plus rapide que torch » (n° 208) : pas de chiffre relevé.
    "audioprotopnet": ((0.7, "torch sur le processeur, audit du 09/12/2026"), None),
}
# Fenêtre du modèle (s), pour estimer les fenêtres d'un stock encore neuf (bacpipe ne la met
# pas dans encoders.models) : Perch 2.0 et AudioProtoPNet 5 s (160 000 échantillons à 32 kHz),
# BirdNET 2.4 3 s.
WINDOW_S = {"perch_v2": 5.0, "audioprotopnet": 5.0, "birdnet": 3.0}
# f_e du modèle (Hz), pour juger avant tout encodage la bande des cibles contre sa moitié
# (`pipeline.band_warnings`, S86) : SAMPLE_RATE des modules de bacpipe et de birdnet3.py.
SAMPLE_RATE = {"perch_v2": 32000, "audioprotopnet": 32000, "birdnet": 48000,
               "birdnet_v3": 32000, "birdnet_v3_0": 32000}  # fmt: skip
# Modèles que bacpipe charge de Hugging Face (dépôt de ses poids, écrit dans son module), et non
# de son dossier de poids ; le `checkpoint` d'une entrée passe avant.
HF_REPOS = {
    "audioprotopnet": "DBD-research-group/AudioProtoPNet-5-BirdSet-XCL",
    "birdmae": "DBD-research-group/Bird-MAE-Huge",
    "convnext_birdset": "DBD-research-group/ConvNeXT-Base-BirdSet-XCL",
    "biolingual": "davidrrobinson/BioLingual",
}
HF_WEIGHTS = ("*.safetensors", "*.bin")  # fichiers de poids d'un dépôt Hugging Face


def model_of(cfg: dict[str, Any], name: str) -> str:
    """Modèle de l'encodeur `name` : `model` de son entrée bacpipe, sinon son nom."""
    spec = (cfg.get("encoders") or {}).get("models", {}).get(name) or {}
    return str(spec.get("model") or name)


def _filled(folder: Path) -> bool:
    return folder.is_dir() and any(folder.iterdir())


def _hf_weights_in(repo: Path) -> bool:
    """Un fichier de poids (`HF_WEIGHTS`) dans un instantané de ce dossier du cache Hugging
    Face ? La fiche de configuration seule : téléchargement interrompu, comme dans
    `cached_revision`."""
    return any(p.exists() for pat in HF_WEIGHTS for p in repo.glob(f"snapshots/*/{pat}"))


HF_FOLDER = "huggingface"  # sous le dossier des poids : cache Hugging Face qui voyage avec eux


def hf_home(cfg: dict[str, Any]) -> Path:
    """`<paths.weights>/huggingface` : le cache Hugging Face rangé avec les autres poids (F2 de
    l'audit de portabilité)."""
    return weights_dir(cfg) / HF_FOLDER


def use_weights_hf_cache(cfg: dict[str, Any]) -> Path | None:
    """F2 de l'audit de portabilité : si `<paths.weights>/huggingface` existe, en faire le
    cache Hugging Face (`HF_HOME`) avant de charger un encodeur, sous-processus compris (ils
    héritent de l'environnement) : une machine sans réseau préparée en copiant le dossier des
    poids trouve AudioProtoPNet et Bird-MAE sans les retélécharger. Le dossier n'est jamais créé
    ici (choix du lot 11a : sur ce PC, le cache reste ~/.cache/huggingface tant qu'on n'y a rien
    copié, rien n'est retéléchargé) ; un `HF_HOME` déjà posé l'emporte. Rend le dossier pris, ou
    None."""
    folder = hf_home(cfg)
    if not folder.is_dir() or os.environ.get("HF_HOME"):
        return None
    os.environ["HF_HOME"] = str(folder)
    constants = sys.modules.get("huggingface_hub.constants")
    if constants is not None:  # déjà importé : ses chemins sont lus à l'import
        constants.HF_HOME = str(folder)
        constants.HF_HUB_CACHE = str(folder / "hub")
    return folder


def _hf_cache() -> Path:
    """Cache des dépôts de huggingface_hub (~/.cache/huggingface/hub, ou `HF_HOME`)."""
    from huggingface_hub.constants import HF_HUB_CACHE

    return Path(HF_HUB_CACHE)


def cached_revision(model: str, checkpoint: str | None = None) -> str | None:
    """Révision des poids d'un modèle de Hugging Face que le cache tient pour `main` ; None pour
    un modèle d'une autre source, ou si le dépôt n'y est pas en entier (téléchargement
    interrompu : la fiche de configuration sans les poids)."""
    repo = checkpoint or HF_REPOS.get(model)
    if not repo:
        return None
    folder = _hf_cache() / f"models--{repo.replace('/', '--')}"
    try:
        revision = (folder / "refs" / "main").read_text(encoding="utf-8").strip()
    except OSError:
        return None
    snapshot = folder / "snapshots" / revision
    found = revision and any(p.exists() for pat in HF_WEIGHTS for p in snapshot.glob(pat))
    return revision if found else None


@contextmanager
def hf_offline(model: str, checkpoint: str | None = None) -> Iterator[str | None]:
    """S111 de l'audit de portabilité : charge les poids d'un modèle de Hugging Face depuis le
    cache, sans interroger le site, quand ils y sont (`HF_HUB_OFFLINE`, le temps du chargement).
    Un encodage de plusieurs jours repris garde ainsi la révision de ses débuts, au lieu de
    télécharger celle publiée entre-temps, que `check_stock_identity` refuserait. Rend la
    révision prise, ou None (modèle d'une autre source, poids absents du cache : le réseau sert
    comme avant). `HF_HUB_OFFLINE` déjà posée, à 0 comme à 1, est respectée : à 0, une nouvelle
    révision est cherchée."""
    revision = cached_revision(model, checkpoint)
    if revision is None or os.environ.get("HF_HUB_OFFLINE"):
        yield None
        return
    # Lue à l'import par huggingface_hub, recopiée par transformers : posée aux trois endroits.
    held = [
        (module, name, getattr(module, name))
        for module, name in (
            (sys.modules.get("huggingface_hub.constants"), "HF_HUB_OFFLINE"),
            (sys.modules.get("transformers.utils.hub"), "_is_offline_mode"),
        )
        if module is not None and hasattr(module, name)
    ]
    os.environ["HF_HUB_OFFLINE"] = "1"
    for module, name, _ in held:
        setattr(module, name, True)
    try:
        yield revision
    finally:
        os.environ.pop("HF_HUB_OFFLINE", None)
        for module, name, value in held:
            setattr(module, name, value)


def weights_status(cfg: dict[str, Any], name: str) -> dict[str, Any]:
    """{present : True, False ou None (non vérifiable), where : dossier ou fichier regardé,
    size : texte de la taille relevée ou None} des poids de l'encodeur `name`."""
    spec = (cfg.get("encoders") or {}).get("models", {}).get(name) or {}
    backend, model = spec.get("backend"), model_of(cfg, name)
    root = weights_dir(cfg)
    present: bool | None
    if backend == "bacpipe" and (spec.get("checkpoint") or model in HF_REPOS):
        repo = str(spec.get("checkpoint") or HF_REPOS[model])
        # F2 : `<paths.weights>/huggingface/hub` s'il existe (`use_weights_hf_cache`)
        hub = hf_home(cfg) / "hub" if hf_home(cfg).is_dir() else _hf_cache()
        where = hub / f"models--{repo.replace('/', '--')}"
        present = _hf_weights_in(where)
    elif backend == "bacpipe":
        where = root / "bacpipe" / model
        present = _filled(where)
    elif backend == "birdnet3":
        where = root / name / str(spec.get("file", ""))
        present = where.is_file()
    elif backend is None:
        where = root / "encoder" / name
        present = (where / "manifest.json").is_file()
    else:  # avex : sa bibliothèque range ses poids elle-même
        where, present = root, None
    size = SIZES_MB.get(model) or SIZES_MB.get(name)
    return {
        "present": present,
        "where": where,
        "size": f"≈ {size[0]} Mo ({size[1]})" if size else None,
    }


def own_weights_dir(cfg: dict[str, Any]) -> bool:
    """Vrai si les poids vont dans le dossier propre au détecteur : ni `paths.weights`, ni
    `paths.models` réglé ailleurs que dans config/default.yaml (F3 de l'audit de portabilité ;
    relecture : Blanci n'a pas de `paths.weights` mais son `paths.models` est le dossier
    partagé models_pc, qui n'est pas le sien)."""
    paths = cfg.get("paths") or {}
    if paths.get("weights"):
        return False
    default = (_read_layer(DEFAULT_CONFIG).get("paths") or {}).get("models")
    return str(paths.get("models") or "") == str(default)


def weights_dir_text(cfg: dict[str, Any]) -> str:
    """F3 de l'audit de portabilité : une ligne du plan qui dit le dossier des poids, et, s'il
    est propre au détecteur (`own_weights_dir`), que ses poids y sont retéléchargés même s'ils
    sont déjà sur la machine pour un autre détecteur."""
    text = f"dossier des poids : {weights_dir(cfg)}"
    if (cfg.get("paths") or {}).get("weights"):
        return text
    if not own_weights_dir(cfg):
        return text + " (paths.weights vide : paths.models sert de dossier des poids)"
    return (
        text + " (paths.weights vide : propre à ce détecteur ; des poids déjà téléchargés pour "
        "un autre détecteur y seraient téléchargés à nouveau : régler paths.weights dans "
        "config/machine.yaml, modèle config/machine.example.yaml)"
    )


def weights_text(cfg: dict[str, Any], name: str) -> str:
    """Une ligne du plan : poids présents, à télécharger (taille relevée), ou non vérifiés."""
    status = weights_status(cfg, name)
    if status["present"]:
        return f"poids présents ({status['where']})"
    if status["present"] is None:
        return "poids non vérifiés (rangés par leur bibliothèque) : téléchargés au premier encodage"
    size = status["size"] or "taille non relevée"
    return f"poids absents ({status['where']}) : téléchargés au premier encodage, {size}"


def expected_rate(cfg: dict[str, Any], name: str) -> tuple[float, str] | None:
    """(fenêtres/s, source) relevé pour cet encodeur dans son mode (avec ou sans OpenVINO,
    `openvino` de son entrée), ou None s'il n'y en a pas."""
    spec = (cfg.get("encoders") or {}).get("models", {}).get(name) or {}
    rates = RATES.get(model_of(cfg, name)) or RATES.get(name)
    if rates is None:
        return None
    return rates[1] if spec.get("openvino") else rates[0]


def rate_of(cfg: dict[str, Any], name: str) -> int | None:
    """f_e de l'encodeur (Hz) : `sample_rate` de son entrée, sinon celle de `SAMPLE_RATE`."""
    spec = (cfg.get("encoders") or {}).get("models", {}).get(name) or {}
    return spec.get("sample_rate") or SAMPLE_RATE.get(model_of(cfg, name))


def window_of(cfg: dict[str, Any], name: str) -> float | None:
    """Fenêtre de l'encodeur (s) : `window_s` de son entrée, sinon celle de `WINDOW_S`."""
    spec = (cfg.get("encoders") or {}).get("models", {}).get(name) or {}
    return spec.get("window_s") or WINDOW_S.get(model_of(cfg, name))
