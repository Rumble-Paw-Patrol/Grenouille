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

from pathlib import Path
from typing import Any

from kit.core.config import weights_dir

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
# Modèles que bacpipe charge de Hugging Face (dépôt), et non de son dossier de poids.
HF_REPOS = {"audioprotopnet": "DBD-research-group/AudioProtoPNet-5-BirdSet-XCL"}


def model_of(cfg: dict[str, Any], name: str) -> str:
    """Modèle de l'encodeur `name` : `model` de son entrée bacpipe, sinon son nom."""
    spec = (cfg.get("encoders") or {}).get("models", {}).get(name) or {}
    return str(spec.get("model") or name)


def _filled(folder: Path) -> bool:
    return folder.is_dir() and any(folder.iterdir())


def _hf_cache() -> Path:
    from huggingface_hub.constants import HF_HUB_CACHE

    return Path(HF_HUB_CACHE)


def weights_status(cfg: dict[str, Any], name: str) -> dict[str, Any]:
    """{present : True, False ou None (non vérifiable), where : dossier ou fichier regardé,
    size : texte de la taille relevée ou None} des poids de l'encodeur `name`."""
    spec = (cfg.get("encoders") or {}).get("models", {}).get(name) or {}
    backend, model = spec.get("backend"), model_of(cfg, name)
    root = weights_dir(cfg)
    present: bool | None
    if backend == "bacpipe" and (spec.get("checkpoint") or model in HF_REPOS):
        repo = str(spec.get("checkpoint") or HF_REPOS[model])
        where = _hf_cache() / f"models--{repo.replace('/', '--')}"
        present = _filled(where / "snapshots")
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
