"""Encodeurs : toujours obtenus par `get_encoder`, jamais appelés en direct (§13.7)."""

from __future__ import annotations

from typing import Any

from kit.core.config import weights_dir
from kit.embedding.encoders.base import BaseEncoder, Encoder, encoder_id, stock_id

__all__ = ["BaseEncoder", "Encoder", "encoder_id", "get_encoder", "stock_id", "stored_name"]


def get_encoder(name: str, cfg: dict[str, Any], upstream: Any = None) -> Encoder:
    """Encodeur de recherche (bacpipe) ou paquet ONNX `<poids>/encoder/<name>`. Les poids
    (bacpipe, BirdNET 3.0, paquets ONNX) sont sous `core.config.weights_dir` : `paths.weights`,
    partagé entre détecteurs, sinon `paths.models` (Blanci : comme avant le template).

    Le cache Hugging Face est `<poids>/huggingface` s'il existe (`poids.use_weights_hf_cache`,
    F2 de l'audit de portabilité). L'encodeur porte le nom de son entrée (`stored_name`, B8).
    Une entrée de `encoders.models` avec `lowpass_hz` enveloppe l'encodeur d'un passe-bas
    (contrôle du §2, `kit/embedding/encoders/lowpass.py`), quel que soit son backend (S113) ;
    avec `transforms` (ex. `{bandpass: {band_hz: [3000, 7000]}}`), des transformations du
    traitement du signal en amont. `upstream` (`kit.heads.signal_processing.Upstream`, option
    `--upstream`) y ajoute ses transformations actives.
    """
    from kit.embedding.poids import use_weights_hf_cache

    use_weights_hf_cache(cfg)
    return _with_transforms(_get_encoder(name, cfg), name, cfg, upstream)


def encoder_upstream(name: str, cfg: dict[str, Any], upstream: Any = None) -> Any:
    """Transformations en amont de l'encodeur `name` (`transforms` de son entrée, plus celles
    actives d'`upstream`), réglages manquants pris dans la config ; None s'il n'y en a pas.
    Sans rien charger : le plan de l'encodage s'en sert (B37, fichiers que le passe-bande
    écartera)."""
    spec = cfg["encoders"]["models"].get(name) or {}
    transforms = dict(spec.get("transforms") or {})
    if upstream is not None:
        transforms |= upstream.transforms
    if not transforms:
        return None
    from kit.heads.signal_processing import Upstream, upstream_from_cfg

    defaults = upstream_from_cfg(cfg, only=list(transforms))  # réglages manquants
    merged = {k: defaults.transforms.get(k, {}) | (v or {}) for k, v in transforms.items()}
    return Upstream(merged, signals=defaults.signals)


def _with_transforms(encoder: Encoder, name: str, cfg: dict[str, Any], upstream: Any) -> Encoder:
    chain = encoder_upstream(name, cfg, upstream)
    if chain is None:
        return encoder
    from kit.embedding.encoders.upstream import UpstreamEncoder

    return UpstreamEncoder(encoder, chain)


BACKENDS = ("bacpipe", "avex", "birdnet3")  # backends de `encoders.models` (sinon paquet ONNX)


def stored_name(name: str, spec: dict[str, Any] | None) -> str:
    """Nom sous lequel `embed` range l'encodeur `name` de `encoders.models` (son stock, ses
    têtes) : le nom de l'entrée (B8 de l'audit de portabilité : `perch_court: {model:
    perch_v2}` encode sous `perch_court`, comme le cherche `pipeline.stock_of`). Avec un
    passe-bas (`lowpass_hz`) sur une entrée qui porte le nom de son modèle, `<nom>_lp<kHz>k` :
    jamais le stock de l'encodeur natif (S113 : `birdnet_v3_0` + `lowpass_hz: 4000` →
    `birdnet_v3_0_lp4k`). Inchangé pour les entrées d'A. blanci et du défaut (`birdmae_lp8k`,
    `birdmae_base`…)."""
    spec = spec or {}
    if spec.get("lowpass_hz") and name == str(spec.get("model") or name):
        return f"{name}_lp{float(spec['lowpass_hz']) / 1000:g}k"
    return name


def _get_encoder(name: str, cfg: dict[str, Any]) -> Encoder:
    """Encodeur de l'entrée `name`, passe-bas compris (S113 : tout backend, plus seulement
    bacpipe ; avant, `lowpass_hz` était ignoré hors bacpipe et le « contrôle » rendait les
    embeddings natifs)."""
    spec = cfg["encoders"]["models"].get(name)
    encoder = _base_encoder(name, spec, cfg)
    if spec is not None and spec.get("lowpass_hz"):
        from kit.embedding.encoders.lowpass import LowpassEncoder

        encoder = LowpassEncoder(encoder, spec["lowpass_hz"], name=stored_name(name, spec))
    return encoder


def _no_logits(name: str, spec: dict[str, Any], backend: str) -> None:
    """F4 de l'audit de portabilité : `logit_classes` sur un backend qui ne range pas de
    logits est refusé, au lieu d'être ignoré sans un mot."""
    if spec.get("logit_classes"):
        raise ValueError(
            f"encoders.models.{name} : logit_classes n'est pris en charge que par le backend "
            f"bacpipe (perch_v2, birdnet_v3), pas par {backend} ; retirer logit_classes"
        )


def _base_encoder(name: str, spec: dict[str, Any] | None, cfg: dict[str, Any]) -> Encoder:
    # Lot propre au modèle s'il en a un : le meilleur lot dépend du moteur (perch_v2, n° 172).
    batch = (spec or {}).get("batch_size") or cfg["encoders"]["batch_size"]
    backend = (spec or {}).get("backend")  # F6 : une entrée sans backend n'est pas une trace
    if backend == "bacpipe":
        from kit.embedding.encoders.bacpipe_encoder import BacpipeEncoder

        if not spec.get("model"):
            raise ValueError(f"encoders.models.{name} : backend bacpipe sans `model`")
        return BacpipeEncoder(
            spec["model"],
            batch_size=batch,
            model_base_path=weights_dir(cfg) / "bacpipe",
            logit_classes=spec.get("logit_classes"),
            checkpoint=spec.get("checkpoint"),
            name=name,  # B8 : toujours le nom de l'entrée
            openvino=spec.get("openvino"),
        )
    if backend == "avex":  # esp-aves2 (n° 151)
        from kit.embedding.encoders.avex_encoder import AvexEncoder

        _no_logits(name, spec, backend)
        return AvexEncoder(
            spec["model"], batch_size=batch, window_s=spec.get("window_s", 5.0), name=name
        )
    if backend == "birdnet3":  # BirdNET+ V3.0, version finale
        from kit.embedding.encoders.birdnet3 import BirdNet3Encoder

        _no_logits(name, spec, backend)
        return BirdNet3Encoder(
            name, spec, weights_dir(cfg), batch_size=batch, openvino=spec.get("openvino")
        )
    package = weights_dir(cfg) / "encoder" / name
    if backend in (None, "onnx") and (package / "manifest.json").exists():
        from kit.embedding.encoders.onnx_encoder import OnnxEncoder

        _no_logits(name, spec or {}, "onnx")
        return OnnxEncoder(package, batch_size=batch, name=name)  # B8, comme bacpipe
    if spec is not None and backend not in (None, "onnx"):
        raise ValueError(
            f"encoders.models.{name} : backend {backend!r} inconnu (admis : "
            f"{', '.join(BACKENDS)} ; ou paquet ONNX dans {package})"
        )
    where = "dans encoders.models sans backend" if spec is not None else "ni dans encoders.models"
    raise ValueError(
        f"encodeur inconnu : {name!r} ({where}, ni paquet ONNX dans {package}) ; backends "
        f"admis : {', '.join(BACKENDS)}"
    )
