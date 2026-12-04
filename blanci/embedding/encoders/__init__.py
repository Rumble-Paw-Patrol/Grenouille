"""Encodeurs : toujours obtenus par `get_encoder`, jamais appelés en direct (§13.7)."""

from __future__ import annotations

from typing import Any

from blanci.core.config import weights_dir
from blanci.embedding.encoders.base import BaseEncoder, Encoder, encoder_id, stock_id

__all__ = ["BaseEncoder", "Encoder", "encoder_id", "get_encoder", "stock_id"]


def get_encoder(name: str, cfg: dict[str, Any], upstream: Any = None) -> Encoder:
    """Encodeur de recherche (bacpipe) ou paquet ONNX `<poids>/encoder/<name>`. Les poids
    (bacpipe, BirdNET 3.0, paquets ONNX) sont sous `core.config.weights_dir` : `paths.weights`,
    partagé entre détecteurs, sinon `paths.models` (Blanci : comme avant le gabarit).

    Une entrée de `encoders.models` avec `lowpass_hz` enveloppe l'encodeur d'un passe-bas
    (contrôle du §2, `blanci/embedding/encoders/lowpass.py`) ; avec `transforms` (ex. `{bandpass:
    {band_hz: [3000, 7000]}}`), des transformations du traitement du signal en amont. `upstream`
    (`blanci.heads.signal_processing.Upstream`, option `--upstream`) y ajoute ses transformations
    actives.
    """
    return _with_transforms(_get_encoder(name, cfg), name, cfg, upstream)


def _with_transforms(encoder: Encoder, name: str, cfg: dict[str, Any], upstream: Any) -> Encoder:
    from blanci.heads.signal_processing import Upstream

    spec = cfg["encoders"]["models"].get(name) or {}
    transforms = dict(spec.get("transforms") or {})
    if upstream is not None:
        transforms |= upstream.transforms
    if not transforms:
        return encoder
    from blanci.embedding.encoders.upstream import UpstreamEncoder
    from blanci.heads.signal_processing import upstream_from_cfg

    defaults = upstream_from_cfg(cfg, only=list(transforms))  # réglages manquants
    merged = {k: defaults.transforms.get(k, {}) | (v or {}) for k, v in transforms.items()}
    return UpstreamEncoder(encoder, Upstream(merged, signals=defaults.signals))


def _get_encoder(name: str, cfg: dict[str, Any]) -> Encoder:
    spec = cfg["encoders"]["models"].get(name)
    # Lot propre au modèle s'il en a un : le meilleur lot dépend du moteur (perch_v2, n° 172).
    batch = (spec or {}).get("batch_size") or cfg["encoders"]["batch_size"]
    if spec is not None and spec["backend"] == "bacpipe":
        from blanci.embedding.encoders.bacpipe_encoder import BacpipeEncoder

        encoder: Encoder = BacpipeEncoder(
            spec["model"],
            batch_size=batch,
            model_base_path=weights_dir(cfg) / "bacpipe",
            logit_classes=spec.get("logit_classes"),
            checkpoint=spec.get("checkpoint"),
            name=name if spec.get("checkpoint") else None,
            openvino=spec.get("openvino"),
        )
        if spec.get("lowpass_hz"):
            from blanci.embedding.encoders.lowpass import LowpassEncoder

            encoder = LowpassEncoder(encoder, spec["lowpass_hz"])
        return encoder
    if spec is not None and spec["backend"] == "avex":  # esp-aves2 (n° 151)
        from blanci.embedding.encoders.avex_encoder import AvexEncoder

        return AvexEncoder(
            spec["model"], batch_size=batch, window_s=spec.get("window_s", 5.0), name=name
        )
    if spec is not None and spec["backend"] == "birdnet3":  # BirdNET+ V3.0, version finale
        from blanci.embedding.encoders.birdnet3 import BirdNet3Encoder

        return BirdNet3Encoder(
            name, spec, weights_dir(cfg), batch_size=batch, openvino=spec.get("openvino")
        )
    package = weights_dir(cfg) / "encoder" / name
    if (package / "manifest.json").exists():
        from blanci.embedding.encoders.onnx_encoder import OnnxEncoder

        return OnnxEncoder(package, batch_size=batch)
    raise ValueError(
        f"encodeur inconnu : {name!r} (ni dans encoders.models, ni paquet ONNX dans {package})"
    )
