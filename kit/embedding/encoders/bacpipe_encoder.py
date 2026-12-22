"""Encodeurs de recherche via bacpipe (§2) : birdmae, beats, naturebeats, perch_v2, birdnet...

bacpipe n'est pas une dépendance du livrable : installé par `uv sync --group research`.
Validé contre bacpipe 1.3.5 (torch 2.6, TensorFlow 2.15, Windows) le 23/09/2026
(DECISIONS n° 64) :

- un module par modèle, `bacpipe.model_pipelines.feature_extractors.<nom>`, avec les
  constantes SAMPLE_RATE et LENGTH_IN_SAMPLES et une classe `Model` ;
- `Model(model_name=..., **réglages)` lit ses réglages (device, dossier des poids, classifieur…)
  dans `bacpipe.settings` seulement si `device` n'est pas donné : on les passe donc tous ;
- `model.preprocess(lot torch)` puis `model(lot prétraité)` → tenseur torch ou TensorFlow ;
- certains modèles rendent la séquence de jetons (lot × jetons × dim) : elle est moyennée
  ici, et l'encodeur est déclaré `has_tokens` ; perch_v2 garde en plus ses jetons spatiaux
  (16 temps × 4 fréquences × 1 536), rendus tels quels par `embed_tokens` : les poolings
  temps × fréquence (DECISIONS n° 92) et l'attentive probing en ont besoin ;
- les poids sont téléchargés par `bacpipe.ensure_models_exist` dans `paths.models/bacpipe`
  (pas dans le dossier courant, défaut de bacpipe) ; birdmae passe par le cache Hugging Face ;
- perch_v2 (ONNX, sans TensorFlow) garde les logits de ses 14 795 classes après chaque appel
  (`model.results["logits"]`, noms dans `model.classes`) : `logit_classes` peut en retenir
  quelques-unes, relues par `pop_logits` après `embed`, sans seconde inférence (aucune par
  défaut, DECISIONS n° 168). birdnet_v3 fait de même avec les probabilités de son classifieur
  (`model.predictions`, 11 560 classes) ;
- jetons (DECISIONS n° 151 : un transformer se juge sur ses jetons) : Bird-MAE (dernière couche
  cachée, jeton de classe retiré, 32 temps × 8 fréquences), BEATs et NatureBEATs (jetons avant
  la moyenne que fait bacpipe, temps × 8 fréquences), AudioProtoPNet (carte de la dernière
  couche, celle que lit sa tête à prototypes) ; `embed_tokens` les rend en grille
  (fenêtres, temps, fréquence, dim) ;
- `openvino` : graphe ONNX (perch_v2) ou réseau torch (AudioProtoPNet, ConvNeXt BirdSet)
  calculé par OpenVINO, sur l'Iris Xe (n° 179, 208).
"""

from __future__ import annotations

import importlib
from pathlib import Path

import numpy as np

from kit.embedding.encoders.base import BaseEncoder


def _birdmae_with(module, checkpoint: str):
    """Classe `Model` de birdmae chargeant `checkpoint` au lieu de Bird-MAE-Huge.

    bacpipe 1.3.5 impose la version Huge (632 M paramètres : 0,5 fenêtre/s sur l'i5,
    DECISIONS n° 72) ; le §7 prévoit Bird-MAE-Base. Même extracteur de spectrogramme et même
    appel que bacpipe : seul le réseau change.
    """
    from bacpipe.model_pipelines.model_utils import ModelBaseClass
    from transformers import AutoFeatureExtractor, AutoModel

    class Model(module.Model):
        def __init__(self, **kwargs):
            ModelBaseClass.__init__(
                self, sr=module.SAMPLE_RATE, segment_length=module.LENGTH_IN_SAMPLES, **kwargs
            )
            self.audio_processor = AutoFeatureExtractor.from_pretrained(
                "DBD-research-group/Bird-MAE-Base", trust_remote_code=True
            )
            self.model = AutoModel.from_pretrained(checkpoint, trust_remote_code=True)
            self.model.to(self.device)
            self.model.eval()
            self.preproc_batch_size = 511

    return Model


def _load_bacpipe_model(
    model_name: str, device: str, model_base_path: Path, checkpoint: str | None = None
):
    """(module, modèle prêt pour l'inférence) ; télécharge les poids s'il le faut.

    `checkpoint` : autre jeu de poids Hugging Face, pour birdmae seulement.
    """
    import bacpipe
    from bacpipe.core.constants import NEEDS_CHECKPOINT

    path = f"bacpipe.model_pipelines.feature_extractors.{model_name}"
    try:
        module = importlib.import_module(path)
    except ModuleNotFoundError as exc:
        if exc.name != path:  # le modèle existe, une de ses dépendances manque
            raise
        raise RuntimeError(
            f"modèle bacpipe {model_name!r} introuvable ; bacpipe est-il installé "
            "(uv sync --group research) ?"
        ) from exc
    model_base_path = Path(model_base_path)
    if model_name in NEEDS_CHECKPOINT:
        bacpipe.ensure_models_exist(model_base_path=model_base_path, model_names=[model_name])
    settings = vars(bacpipe.settings) | {
        "device": device,
        "model_base_path": str(model_base_path),
        "run_pretrained_classifier": False,  # embeddings seulement
    }
    if checkpoint is not None:
        if model_name != "birdmae":
            raise ValueError(f"checkpoint n'est pris en charge que pour birdmae, pas {model_name}")
        model_class = _birdmae_with(module, checkpoint)
    else:
        model_class = module.Model
    model = model_class(model_name=model_name, **settings)
    model.prepare_inference()
    return module, model


def _load_cached_first(
    model_name: str, device: str, model_base_path: Path, checkpoint: str | None = None
):
    """`_load_bacpipe_model`, sans interroger Hugging Face quand ses poids sont dans le cache
    (`poids.hf_offline`, S111) ; s'il y manque un fichier annexe, chargé avec le réseau."""
    from kit.embedding.poids import hf_offline

    try:
        with hf_offline(model_name, checkpoint) as revision:
            return _load_bacpipe_model(model_name, device, model_base_path, checkpoint)
    except OSError as error:
        if revision is None:
            raise
        print(f"{model_name} : cache Hugging Face incomplet ({error}) ; réseau", flush=True)
    return _load_bacpipe_model(model_name, device, model_base_path, checkpoint)


# Modèles dont on sait lire les jetons, et leur nombre de bandes de fréquence (grille temps
# d'abord : jeton t·F + f) ; audioprotopnet rend une carte (lot, canaux, fréquence, temps).
TOKEN_FREQ_BANDS = {"birdmae": 8, "beats": 8, "naturebeats": 8, "audioprotopnet": None}

# Modèles torch dont le réseau (`model.model`, un ConvNeXt Hugging Face qui rend
# `last_hidden_state` et `pooler_output`) peut être calculé par OpenVINO (réglage `openvino`).
OPENVINO_TORCH = {"audioprotopnet", "convnext_birdset"}


def _default_device() -> str:
    try:
        import torch

        return "mps" if torch.backends.mps.is_available() else "cpu"
    except ImportError:
        return "cpu"


def _weights_revision(model, model_name: str = "", checkpoint: str | None = None) -> str | None:
    """Révision (commit) des poids d'un réseau chargé de Hugging Face, ou None (poids d'un
    fichier : perch_v2, birdnet…) : celle du cache pour un dépôt connu (`poids.cached_revision`),
    sinon `config._commit_hash` de transformers. Celui-ci ne suffit pas à AudioProtoPNet : le
    réseau que bacpipe garde porte la configuration du ConvNeXt de base
    (facebook/convnext-base-224-22k), dont la révision ne suit pas celle des poids chargés."""
    from kit.embedding.poids import cached_revision

    known = cached_revision(model_name, checkpoint)
    if known:
        return known
    for holder in (getattr(model, "model", None), model):
        commit = getattr(getattr(holder, "config", None), "_commit_hash", None)
        if commit:
            return str(commit)
    return None


def _to_numpy(out) -> np.ndarray:
    """Tenseur torch ou TensorFlow → numpy float32."""
    if hasattr(out, "detach"):
        out = out.detach().cpu().numpy()
    elif hasattr(out, "numpy"):
        out = out.numpy()
    return np.asarray(out, dtype=np.float32)


class BacpipeEncoder(BaseEncoder):
    logit_names: tuple[str, ...] | list[str] = ()
    _logit_index: tuple[int, ...] | list[int] = ()  # aucun logit gardé par défaut
    _last_tokens: np.ndarray | None = None
    model_name: str = ""  # nom du module bacpipe (birdmae…), distinct de `name` (birdmae_base)

    def __init__(
        self,
        model_name: str,
        batch_size: int = 64,
        device: str | None = None,
        model_base_path: Path | str = "data/models/bacpipe",
        logit_classes: list[str] | None = None,
        checkpoint: str | None = None,
        name: str | None = None,
        openvino: dict | None = None,
    ):
        from importlib.metadata import version

        import bacpipe  # noqa: F401  (message clair si absent)

        self.name = name or model_name  # nom de la config : birdmae_base ≠ birdmae
        self.checkpoint = checkpoint  # rangé avec le stock : un autre checkpoint est refusé
        self.version = f"bacpipe{version('bacpipe')}"
        self.device = device or _default_device()
        self.batch_size = batch_size
        module, self._model = _load_cached_first(
            model_name, self.device, Path(model_base_path), checkpoint
        )
        self.model_name = model_name
        # S111 : révision des poids chargés de Hugging Face (AudioProtoPNet, checkpoints de
        # Bird-MAE), rangée avec le stock : une révision publiée depuis et téléchargée à la
        # reprise est refusée au lieu de mêler deux poids dans un stock. None hors Hugging Face.
        self.weights_revision = _weights_revision(self._model, model_name, checkpoint)
        self.openvino = openvino  # sa précision entre dans l'identité du stock (f16 ≠ f32)
        self._light_session(
            openvino,
            Path(model_base_path),
            keep_logits=bool(logit_classes),
            samples=module.LENGTH_IN_SAMPLES,
        )
        self.sample_rate = int(module.SAMPLE_RATE)
        self.window_s = module.LENGTH_IN_SAMPLES / module.SAMPLE_RATE
        self._last_tokens: np.ndarray | None = None
        self.logit_names = list(logit_classes or [])
        self._logit_index = self._resolve_classes(self.logit_names)
        self._logits: list[np.ndarray] = []
        probe = self._raw(np.zeros((1, module.LENGTH_IN_SAMPLES), np.float32))
        self.has_tokens = (
            probe.ndim == 3 or self._last_tokens is not None or model_name in TOKEN_FREQ_BANDS
        )
        self.dim = int(probe.shape[-1])
        self._logits.clear()

    def _light_session(
        self, openvino: dict | None, model_base_path: Path, keep_logits: bool, samples: int
    ) -> None:
        """Modèle ONNX (perch_v2) : remplace la session de bacpipe par celle d'un graphe réduit
        aux sorties utiles (`pruned`, DECISIONS n° 180), calculé par OpenVINO si `openvino` le
        demande et que le périphérique est là (le lot devient alors celui du réglage), sinon par
        ONNX Runtime comme avant. Modèle torch de `OPENVINO_TORCH` avec `openvino` : son réseau
        est calculé par OpenVINO (`_openvino_backbone`). Sans effet sur les autres modèles."""
        from kit.embedding.encoders.pruned import PrunedSession, pruned_model

        holder = getattr(self._model, "model", None)
        source = getattr(getattr(holder, "session", None), "_model_path", None)
        if source is None:
            if openvino:
                self._openvino_backbone(openvino, model_base_path, samples)
            return
        names = [out.name for out in holder.session.get_outputs()]
        unused = {"spectrogram"} | (set() if keep_logits else {"label"})
        kept = [name for name in names if name not in unused]
        cache = model_base_path / ".cache"
        small = pruned_model(Path(source), kept, cache / "pruned") if kept != names else source
        session = None
        if openvino:
            from kit.embedding.encoders.openvino_session import openvino_session

            session = openvino_session(Path(small), openvino, cache / "openvino")
        if openvino and session is None:
            # S114 : sans le périphérique, ONNX Runtime calcule en f32 ; la précision rangée
            # avec le stock le dit (un stock commencé en f16 refuse alors la reprise), comme
            # `_openvino_backbone` et `birdnet3.py`.
            self.openvino = {**openvino, "precision": "f32"}
        if session is not None:
            self.batch_size = session.batch
            kept = session.output_names
        elif Path(small) != Path(source):
            import onnxruntime as ort

            options = ort.SessionOptions()
            options.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
            session = ort.InferenceSession(
                str(small), options, providers=holder.session.get_providers()
            )
            kept = [out.name for out in session.get_outputs()]
        else:
            return
        holder.session = PrunedSession(session, kept, names)
        print(f"{self.name} : sorties {', '.join(kept)} ; {session.get_providers()[0]}", flush=True)

    def _openvino_backbone(self, openvino: dict, model_base_path: Path, samples: int) -> None:
        """Réseau torch (ConvNeXt) calculé par OpenVINO à la place de torch : sur l'Iris Xe en
        float16, AudioProtoPNet passe de ~0,7 à ~7 fenêtres/s dans `embed` (DECISIONS n° 208).
        Le prétraitement (spectrogramme) reste celui
        de bacpipe, l'encodeur garde son lot (le réseau découpe en lots de `batch_size`). Sans
        OpenVINO ou sans le périphérique : torch, et la précision rangée avec le stock est f32
        (un stock encodé en f16 refuse alors la reprise au lieu de mélanger)."""
        import torch

        from kit.embedding.encoders.openvino_session import openvino_backbone

        if self.model_name not in OPENVINO_TORCH:
            raise ValueError(
                f"{self.name} : le réglage openvino demande un modèle ONNX ou l'un de "
                f"{sorted(OPENVINO_TORCH)}"
            )
        with torch.no_grad():
            example = self._model.preprocess(torch.zeros(1, samples))
        cache = model_base_path / ".cache" / "openvino" / self.model_name
        backbone = openvino_backbone(self._model.model, example, openvino, cache)
        if backbone is None:
            self.openvino = {**openvino, "precision": "f32"}
            return
        self._model.model = backbone
        print(f"{self.name} : réseau sur OpenVINO ({backbone.device})", flush=True)

    def _resolve_classes(self, names: list[str]) -> list[int]:
        if not names:
            return []
        classes = getattr(self._model, "classes", None)
        classes = [] if classes is None else list(classes)  # liste ou tableau numpy
        missing = [n for n in names if n not in classes]
        if missing:
            from difflib import get_close_matches

            near = {n: get_close_matches(n, classes, n=3, cutoff=0.5) for n in missing}
            hints = "; ".join(f"{n} : {', '.join(c)} ?" for n, c in near.items() if c)
            raise ValueError(
                f"{self.name} n'a pas de classe {missing} (logit_classes ; noms de model.classes "
                f"de bacpipe{', proches : ' + hints if hints else ''})"
            )
        return [classes.index(n) for n in names]

    def pop_logits(self) -> np.ndarray | None:
        """Logits des `logit_classes` depuis le dernier appel : (fenêtres, classes) ; vidé."""
        if not self._logit_index:
            return None
        out = (
            np.concatenate(self._logits)
            if self._logits
            else np.zeros((0, len(self._logit_index)), np.float32)
        )
        self._logits.clear()
        return out

    def _raw(self, batch: np.ndarray) -> np.ndarray:
        """Sortie du modèle telle quelle : (lot, dim) ou (lot, jetons, dim)."""
        import torch

        with torch.no_grad():
            x = self._model.preprocess(torch.from_numpy(np.ascontiguousarray(batch)))
            out = _to_numpy(self._model(x))
        results = getattr(self._model, "results", None)
        if self._logit_index:
            if isinstance(results, dict) and "logits" in results:  # perch_v2
                raw = results["logits"]
            elif hasattr(self._model, "predictions"):  # birdnet_v3 : probabilités du dernier appel
                raw = self._model.predictions
            else:  # F7 : BirdNET 2.4 et les autres ne rendent pas leurs logits à bacpipe
                raise ValueError(
                    f"{self.name} : le modèle {self.model_name} ne rend pas les logits de ses "
                    "classes (ni results['logits'] ni predictions) : logit_classes n'est pris en "
                    "charge que pour perch_v2 et birdnet_v3 ; le retirer"
                )
            logits = _to_numpy(raw).reshape(len(batch), -1)
            self._logits.append(logits[:, self._logit_index])
        if isinstance(results, dict) and "spatial_embeddings" in results:
            # perch_v2 : (lot, temps, fréquence, dim), grille gardée (poolings, DECISIONS n° 92).
            self._last_tokens = _to_numpy(results["spatial_embeddings"])
        if out.ndim == 1:
            out = out[None, :]
        if out.ndim > 3:
            out = out.reshape(len(batch), -1, out.shape[-1])
        return out

    def _forward(self, batch: np.ndarray) -> np.ndarray:
        out = self._raw(batch)
        if out.ndim == 3:  # jetons : moyenne (agrégation E du §1 à comparer plus tard)
            out = out.mean(axis=1)
        return out.reshape(len(batch), -1)

    def _forward_tokens(self, batch: np.ndarray) -> np.ndarray | None:
        if self.model_name in TOKEN_FREQ_BANDS:
            return self._model_tokens(batch)
        out = self._raw(batch)
        if out.ndim == 3:
            return out
        return self._last_tokens  # jetons spatiaux du dernier appel (perch_v2), ou None

    def _model_tokens(self, batch: np.ndarray) -> np.ndarray:
        """Jetons en grille (lot, temps, fréquence, dim) des modèles de `TOKEN_FREQ_BANDS`."""
        import torch

        with torch.no_grad():
            x = self._model.preprocess(torch.from_numpy(np.ascontiguousarray(batch)))
            if self.model_name == "birdmae":
                out = self._model.model(x, output_hidden_states=True)
                tokens = _to_numpy(out.hidden_states[-1])[:, 1:, :]  # sans le jeton de classe
            elif self.model_name in ("beats", "naturebeats"):
                holder = getattr(self._model, "beats", None) or self._model.model
                holder.avg_pooling = False  # sans la moyenne de bacpipe, le temps d'un appel
                try:
                    tokens = _to_numpy(self._model(x))
                finally:
                    holder.avg_pooling = True
            else:  # audioprotopnet : carte (lot, canaux, fréquence, temps)
                self._model(x)
                fmap = _to_numpy(self._model.results.last_hidden_state)
                return np.ascontiguousarray(fmap.transpose(0, 3, 2, 1))
        bands = TOKEN_FREQ_BANDS[self.model_name]
        n, count, dim = tokens.shape
        if count % bands:
            raise ValueError(f"{self.name} : {count} jetons, pas un multiple de {bands} bandes")
        return tokens.reshape(n, count // bands, bands, dim)
