"""BirdNET+ V3.0, version finale (3.0.1, Zenodo 24362980), embeddings seulement.

Distinct de `birdnet_v3` (la préversion 3.1 que charge bacpipe 1.3.5) : autres poids, autre
stock (`birdnet_v3_0-3.0.1`). Réglage dans `encoders.models` : `{backend: birdnet3, version,
file, url, md5, window_s}`.

Entrée du graphe : (lot, échantillons) float32 dans [-1, 1] à 32 kHz, le spectrogramme est dans
le graphe. Deux sorties, `predictions` (11 725 classes) et `embeddings` (1 280) : le graphe est
coupé à la seconde (`pruned_model`), le classifieur n'est jamais calculé. Option `openvino`
(`{device, batch_size, precision, requests}`) comme pour perch_v2 ; `requests: 2` calcule deux
paquets à la fois.

Poids téléchargés une fois dans `<dossier>/<nom>/<file>`, vérifiés par leur md5 ; une seconde
entrée au même fichier prend ceux d'une autre entrée s'ils ont le même md5 (`same_weights`). Licence
Apache-2.0 avec une politique d'usage acceptable (ACCEPTABLE_USE.txt du même dépôt Zenodo).
"""

from __future__ import annotations

import hashlib
import urllib.request
from pathlib import Path
from typing import Any

import numpy as np

from kit.embedding.encoders.base import BaseEncoder
from kit.embedding.encoders.pruned import pruned_model

SAMPLE_RATE = 32000
OUTPUT = "embeddings"


def _md5(path: Path) -> str:
    digest = hashlib.md5()
    with open(path, "rb") as f:
        while block := f.read(1 << 20):
            digest.update(block)
    return digest.hexdigest()


def fetch_weights(path: Path, url: str, md5: str) -> Path:
    """`path` s'il existe et porte le bon md5 ; sinon téléchargé depuis `url`, écrit dans un
    `.tmp` renommé seulement une fois vérifié. ValueError si le md5 ne correspond pas : un
    fichier présent mais différent n'est jamais écrasé (autre version du modèle ?)."""
    path = Path(path)
    if path.exists():
        if _md5(path) != md5:
            raise ValueError(f"{path} : md5 différent de {md5} (fichier abîmé ou autre version)")
        return path
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    print(f"téléchargement de {url} vers {path}", flush=True)
    urllib.request.urlretrieve(url, tmp)
    found = _md5(tmp)
    if found != md5:
        tmp.unlink()
        raise ValueError(f"{url} : md5 {found}, attendu {md5}")
    tmp.replace(path)
    return path


def same_weights(models_dir: Path, own: Path, md5: str) -> Path | None:
    """F8 de l'audit de portabilité : poids d'une seconde entrée birdnet3 (variante OpenVINO,
    autre fenêtre, passe-bas) déjà présents sous le dossier d'une autre entrée, même fichier et
    même md5 (`<poids>/birdnet_v3_0/<file>`) : pris là au lieu d'être retéléchargés. None si
    `own` existe (vérifié par `fetch_weights`) ou si aucun voisin ne convient."""
    if own.exists():
        return None
    for other in sorted(models_dir.glob(f"*/{own.name}")):
        if other != own and other.is_file() and _md5(other) == md5:
            return other
    return None


class BirdNet3Encoder(BaseEncoder):
    sample_rate = SAMPLE_RATE

    def __init__(
        self,
        name: str,
        spec: dict[str, Any],
        models_dir: Path | str,
        batch_size: int = 16,
        openvino: dict | None = None,
    ):
        import onnxruntime as ort

        self.name = name
        self.version = str(spec["version"])
        self.window_s = float(spec.get("window_s", 3.0))
        self.batch_size = batch_size
        own = Path(models_dir) / name / spec["file"]
        found = same_weights(Path(models_dir), own, spec["md5"])
        source = found or fetch_weights(own, spec["url"], spec["md5"])
        cache = source.parent / ".cache"  # graphe coupé partagé avec l'entrée qui a les poids
        model = pruned_model(source, [OUTPUT], cache / "pruned")
        samples = round(self.window_s * self.sample_rate)
        session = None
        if openvino:
            from kit.embedding.encoders.openvino_session import openvino_session

            session = openvino_session(Path(model), openvino, cache / "openvino", samples=samples)
        # Précision rangée avec le stock : sans le périphérique, ONNX Runtime calcule en f32, et
        # un stock encodé en f16 refuse alors la reprise au lieu de mélanger.
        self.openvino = None
        if openvino:
            self.openvino = openvino if session is not None else {**openvino, "precision": "f32"}
        if session is not None:
            # Avec plusieurs requêtes, un appel porte assez de paquets pour les occuper toutes.
            self.batch_size = session.batch if session.requests == 1 else 64 * session.batch
        else:
            options = ort.SessionOptions()
            options.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
            session = ort.InferenceSession(str(model), options, providers=["CPUExecutionProvider"])
        self._session = session
        self._input = "input"
        names = (
            session.output_names
            if hasattr(session, "output_names")
            else [out.name for out in session.get_outputs()]
        )
        # Sans le paquet `onnx`, le graphe reste entier : on n'y lit que l'embedding.
        self._index = names.index(OUTPUT) if len(names) > 1 else 0
        self.dim = int(self._forward(np.zeros((1, samples), np.float32)).shape[-1])
        print(f"{self.name} : embeddings ({self.dim}) ; {session.get_providers()[0]}", flush=True)

    def _forward(self, batch: np.ndarray) -> np.ndarray:
        outputs = self._session.run(None, {self._input: np.ascontiguousarray(batch, np.float32)})
        return np.asarray(outputs[self._index], dtype=np.float32)
