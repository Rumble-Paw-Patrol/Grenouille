"""Les encodeurs du paquet : un graphe ONNX et sa fiche (`manifest.json`), lus par ONNX Runtime
seul (`kit/embedding/encoders/onnx_encoder.py`). Ni torch, ni TensorFlow, ni bacpipe : ils pèsent
plus de 2 Go et ne servent ici qu'à rendre, avec les mêmes poids, les mêmes nombres.

- `perch_v2` et `birdnet_v3_0` : le graphe réduit à l'embedding que le kit prépare déjà pour cet
  ordinateur (`encoders/pruned.py`), copié tel quel ;
- `birdnet` (BirdNET 2.4) : un modèle TensorFlow, réécrit ici en ONNX, opération par opération.
  TensorFlow n'est chargé que pour cela, à la fabrication.

Chaque graphe est comparé à l'encodeur d'origine sur des sons fabriqués (`comparer`), et son
empreinte est fixée dans `ENCODEURS` : un graphe qui changerait rendrait illisibles, pour
l'application, les sons déjà préparés chez les naturalistes. Il faut alors une autre `version`."""

from __future__ import annotations

import os
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np

from kit.embedding.encoders.onnx_encoder import EncoderManifest, file_sha256

COSINUS_MIN = 0.9999  # le kit demande 0,99 à un graphe exporté (`export.check_equivalence`)
# Une fenêtre de zéros : son spectrogramme n'est fait que d'erreurs d'arrondi, que BirdNET 2.4
# agrandit. Elles diffèrent d'une bibliothèque à l'autre, sans que l'une ait raison.
COSINUS_MIN_SILENCE = 0.99


@dataclass(frozen=True)
class Encodeur:
    """`lot` : fenêtres par appel. `licence` : ce qu'en disent les fichiers du dépôt, avec leur
    nom ; rien n'y est interprété."""

    version: str
    f_e: int
    fenetre_s: float
    dim: int
    lot: int
    entree: str
    sortie: str
    jetons: str | None
    empreinte: str
    licence: str


ENCODEURS = {
    "perch_v2": Encodeur(
        "2.0-onnx1", 32000, 5.0, 1536, 1, "inputs", "embedding", "spatial_embedding",
        "70c88503f89db7a7fe3d89f1291e694defac590cf9f58c7dfceff331aa1e6b9c",
        "Apache 2.0, relevée le 29/09/2026 (DECISIONS n° 156)",
    ),
    "birdnet": Encodeur(
        "2.4-onnx1", 48000, 3.0, 1024, 16, "waveform", "embedding", None,
        "d2ddbab209372beb50a1e436977f693edd125d3186508efe514d15a555831b95",
        "CC BY-NC-SA 4.0 (non commerciale), relevée le 29/09/2026 (DECISIONS n° 156)",
    ),
    "birdnet_v3_0": Encodeur(
        "3.0.1-onnx1", 32000, 3.0, 1280, 4, "input", "embeddings", None,
        "fbf15a14070ece5eb79533fea0215fa3811348709ae67d15b2e5b672c4991d6b",
        "Apache-2.0, avec une politique d'usage acceptable non lue "
        "(documentation/encodeurs-bacpipe.md)",
    ),
}  # fmt: skip


class EncodeurRefuse(RuntimeError):
    """Poids absents, graphe changé ou résultats différents de l'encodeur d'origine."""


def preparer(nom: str, poids: Path, dossier: Path, verifier_empreinte: bool = True) -> Path:
    """Écrit `<dossier>/<nom>/model.onnx` et sa fiche. `poids` n'est que lu."""
    e = ENCODEURS[nom]
    cible = dossier / nom
    cible.mkdir(parents=True, exist_ok=True)
    graphe = cible / "model.onnx"
    if nom == "birdnet":
        _birdnet(poids / "bacpipe" / "birdnet", graphe)
    else:
        shutil.copyfile(_reduit(nom, poids, dossier), graphe)
    trouvee = file_sha256(graphe)
    if verifier_empreinte and trouvee != e.empreinte:
        raise EncodeurRefuse(
            f"{nom} : le graphe a changé ({trouvee}, attendu {e.empreinte}). Les sons déjà "
            "préparés avec l'ancien seraient refusés : changer `version` et `empreinte` dans "
            "ENCODEURS si c'est voulu"
        )
    EncoderManifest(
        name=nom, version=e.version, sha256=trouvee, license=e.licence, sample_rate=e.f_e,
        window_s=e.fenetre_s, dim=e.dim, input_name=e.entree, output_name=e.sortie,
        tokens_output_name=e.jetons,
    ).write(cible)  # fmt: skip
    return cible


def _reduit(nom: str, poids: Path, travail: Path) -> Path:
    """Le graphe réduit à l'embedding : celui déjà préparé à côté des poids, sinon refait dans
    `travail` (rien ne s'écrit à côté des poids)."""
    from kit.core.config import DEFAULT_CONFIG, read_yaml
    from kit.embedding.encoders.pruned import pruned_model

    if nom == "perch_v2":
        source = poids / "bacpipe" / "perch_v2" / "perch_v2_no_dft.onnx"
        range_, sorties = poids / "bacpipe" / ".cache", ["embedding", "spatial_embedding"]
    else:
        fiche = read_yaml(DEFAULT_CONFIG)["encoders"]["models"][nom]
        source = poids / nom / fiche["file"]
        range_, sorties = poids / nom / ".cache", ["embeddings"]
    if not source.is_file():
        raise EncodeurRefuse(f"{nom} : poids absents ({source}). Rien n'est téléchargé ici")
    pret = f"{source.stem}-{'+'.join(sorties)}-{source.stat().st_size}.onnx"
    if (range_ / "pruned" / pret).is_file():
        return range_ / "pruned" / pret
    reduit = pruned_model(source, sorties, travail / "reduits")
    if reduit == source:
        raise EncodeurRefuse("la bibliothèque onnx manque : le graphe ne peut pas être réduit")
    return reduit


# --- BirdNET 2.4 ----------------------------------------------------------------------------------


def _birdnet(source: Path, sortie: Path) -> None:
    """Le prétraitement (deux spectrogrammes) et le réseau, jusqu'à l'embedding, dans un seul
    graphe qui prend la forme d'onde."""
    import onnx
    from onnx import TensorProto, helper

    for morceau in ("BirdNET_Preprocessor", "birdnet_tf215"):
        if not (source / morceau / "saved_model.pb").is_file():
            raise EncodeurRefuse(f"birdnet : poids absents ({source / morceau})")
    os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "3")
    import tensorflow as tf
    from tensorflow.python.framework.convert_to_constants import (
        convert_variables_to_constants_v2 as figer,
    )

    g = _Graphe()
    avant = tf.saved_model.load(str(source / "BirdNET_Preprocessor"))
    g.spectrogrammes(figer(avant.signatures["serving_default"]).graph.as_graph_def())
    entier = tf.keras.models.load_model(str(source / "birdnet_tf215"), compile=False)
    # La couche que lit bacpipe (`feature_extractors/birdnet.py`) : la moyenne de la dernière carte.
    jusque_la = tf.keras.Model(entier.input, entier.layers[-3].output)
    forme = tf.TensorSpec([None, *entier.input.shape[1:]], tf.float32)
    calcul = tf.function(lambda x: jusque_la(x, training=False)).get_concrete_function(forme)
    g.reseau(figer(calcul).graph.as_graph_def())
    onde = helper.make_tensor_value_info("waveform", TensorProto.FLOAT, ["lot", 144000])
    embedding = helper.make_tensor_value_info("embedding", TensorProto.FLOAT, ["lot", 1024])
    graphe = helper.make_graph(g.noeuds, "birdnet_2_4", [onde], [embedding], g.constantes)
    modele = helper.make_model(graphe, opset_imports=[helper.make_opsetid("", 17)])
    modele.ir_version = 8
    onnx.checker.check_model(modele)
    onnx.save(modele, str(sortie))


class _Graphe:
    """Construit les nœuds ONNX. TensorFlow range (lot, haut, large, canal), ONNX (lot, canal, haut,
    large) : le réseau entier est écrit dans l'ordre d'ONNX, seuls poids et axes sont permutés."""

    def __init__(self) -> None:
        self.noeuds: list[Any] = []
        self.constantes: list[Any] = []
        self._n = 0

    def noeud(self, op: str, entrees: list[str], sortie: str | None = None, **reglages) -> str:
        from onnx import helper

        self._n += 1
        sortie = sortie or f"t{self._n}"
        self.noeuds.append(helper.make_node(op, entrees, [sortie], f"n{self._n}", **reglages))
        return sortie

    def constante(self, valeur: Any, genre: Any = np.float32) -> str:
        from onnx import numpy_helper

        self._n += 1
        tableau = np.ascontiguousarray(np.asarray(valeur, genre)).reshape(np.shape(valeur))
        self.constantes.append(numpy_helper.from_array(tableau, f"c{self._n}"))
        return f"c{self._n}"

    # Prétraitement ----------------------------------------------------------------------------

    def spectrogrammes(self, gd: Any) -> None:
        """Pour chaque spectrogramme : l'onde ramenée entre -1 et 1, la partie réelle de sa
        transformée de Fourier par trames, 96 bandes, le carré, puis une puissance apprise.

        TensorFlow convertit ici un nombre complexe en réel, ce qui n'en garde que la partie
        réelle : trames, fenêtre de Hann, cosinus et bandes sont alors un seul filtrage linéaire,
        écrit comme une convolution de 96 filtres."""
        valeurs = _constantes(gd)
        cartes = []
        for bloc in ("MEL_SPEC1", "MEL_SPEC2"):
            mienne = {k: v for k, v in valeurs.items() if f"/{bloc}/" in k}

            def une(fin: str, parmi: dict[str, np.ndarray] = mienne) -> np.ndarray:
                (trouvee,) = [v for k, v in parmi.items() if k.endswith(fin)]
                return trouvee

            n, pas = int(une("stft/frame_length")), int(une("stft/frame_step"))
            assert int(une("rfft/fft_length")[0]) == n
            # Les deux seuls paramètres appris du bloc, dans l'ordre du graphe.
            banc = next(v for v in valeurs.values() if v.shape == (n // 2 + 1, 96))
            appris = [v for k, v in valeurs.items() if k.startswith("unknown") and v.ndim == 0]
            exposant = 1.0 / (1.0 + np.exp(np.float64(appris[len(cartes)])))
            t = np.arange(n)
            hann = 0.5 - 0.5 * np.cos(2 * np.pi * t / n)
            cosinus = np.cos(2 * np.pi * np.outer(np.arange(n // 2 + 1), t) / n)
            filtres = banc.astype(np.float64).T @ (cosinus * hann)

            x = "waveform"
            x = self.noeud("Sub", [x, self.noeud("ReduceMin", [x], axes=[1], keepdims=1)])
            haut = self.noeud("ReduceMax", [x], axes=[1], keepdims=1)
            x = self.noeud("Div", [x, self.noeud("Add", [haut, self.constante(1e-6)])])
            x = self.noeud("Mul", [self.noeud("Sub", [x, self.constante(0.5)]),
                                   self.constante(2.0)])  # fmt: skip
            x = self.noeud("Unsqueeze", [x, self.constante([1], np.int64)])
            x = self.noeud("Conv", [x, self.constante(filtres[:, None, :])], strides=[pas])
            x = self.noeud("Mul", [x, x])
            x = self.noeud("Pow", [x, self.constante(exposant)])
            envers = [self.constante([v], np.int64) for v in (-1, -(2**31), 1, -1)]
            x = self.noeud("Slice", [x, *envers])  # les bandes, de l'aigu au grave
            cartes.append(self.noeud("Unsqueeze", [x, self.constante([1], np.int64)]))
        self.noeud("Concat", cartes, "spectrogrammes", axis=1)

    # Réseau -----------------------------------------------------------------------------------

    def reseau(self, gd: Any) -> None:
        valeurs = _constantes(gd)
        noms: dict[str, str] = {}
        fin = ""
        # TensorFlow donne les nœuds dans l'ordre du calcul, sauf quelques constantes.
        for n in _en_ordre(gd):
            entrees = [e.split(":")[0].lstrip("^") for e in n.input]
            if n.op in ("Const", "NoOp", "Shape", "StridedSlice", "Pack"):
                continue  # `Shape`… ne servent qu'à redonner sa forme à une moyenne
            if n.op == "Placeholder":
                noms[n.name] = "spectrogrammes"
                continue
            if n.op in ("Identity", "IdentityN", "Reshape"):  # moyenne : déjà (lot, canal, 1, 1)
                if entrees[0] in valeurs:
                    valeurs[n.name] = valeurs[entrees[0]]
                else:
                    noms[n.name] = fin = noms[entrees[0]]
                continue
            fin = noms[n.name] = self._operation(n, entrees, noms, valeurs)
        self.noeud("Flatten", [fin], "embedding", axis=1)

    def _operation(
        self, n: Any, entrees: list[str], noms: dict[str, str], valeurs: dict[str, np.ndarray]
    ) -> str:
        def lu(i: int) -> str:
            """Une valeur calculée, ou un nombre seul."""
            if entrees[i] in noms:
                return noms[entrees[i]]
            seul = valeurs[entrees[i]]
            if seul.size != 1:
                raise EncodeurRefuse(f"birdnet : constante inattendue pour {n.op} ({n.name})")
            return self.constante(seul.reshape(()))

        def deux(nom: str) -> list[int]:
            return list(n.attr[nom].list.i)[1:3]

        if n.op in ("Conv2D", "DepthwiseConv2dNative"):
            poids = valeurs[entrees[1]]
            groupes = 1
            if n.op == "Conv2D":
                poids = poids.transpose(3, 2, 0, 1)
            else:
                haut, large, canaux, fois = poids.shape
                poids = poids.transpose(2, 3, 0, 1).reshape(canaux * fois, 1, haut, large)
                groupes = canaux
            bord = {b"SAME": "SAME_UPPER", b"VALID": "VALID"}[n.attr["padding"].s]
            return self.noeud(
                "Conv", [lu(0), self.constante(poids)], auto_pad=bord, group=groupes,
                strides=deux("strides"), dilations=deux("dilations"),
            )  # fmt: skip
        if n.op == "FusedBatchNormV3":
            echelle, biais, moyenne, variance = (valeurs[e] for e in entrees[1:5])
            return self.noeud(
                "BatchNormalization",
                [lu(0), *(self.constante(v) for v in (echelle, biais, moyenne, variance))],
                epsilon=n.attr["epsilon"].f,
            )
        if n.op == "BiasAdd":
            return self.noeud(
                "Add", [lu(0), self.constante(valeurs[entrees[1]].reshape(1, -1, 1, 1))]
            )
        if n.op in ("MaxPool", "AvgPool"):
            assert n.attr["padding"].s == b"VALID"
            op = {"MaxPool": "MaxPool", "AvgPool": "AveragePool"}[n.op]
            return self.noeud(op, [lu(0)], kernel_shape=deux("ksize"), strides=deux("strides"))
        if n.op == "Pad":
            lot, haut, large, canal = valeurs[entrees[1]].tolist()
            bords = [c[i] for i in (0, 1) for c in (lot, canal, haut, large)]
            return self.noeud("Pad", [lu(0), self.constante(bords, np.int64)])
        if n.op == "ConcatV2":
            assert int(valeurs[entrees[-1]]) in (3, -1)
            return self.noeud("Concat", [lu(i) for i in range(len(entrees) - 1)], axis=1)
        if n.op == "Mean":
            assert sorted(np.ravel(valeurs[entrees[1]]).tolist()) == [1, 2]
            return self.noeud("GlobalAveragePool", [lu(0)])
        simples = {"Mul": "Mul", "AddV2": "Add", "Sigmoid": "Sigmoid", "Relu": "Relu"}
        if n.op not in simples:
            raise EncodeurRefuse(f"birdnet : opération inconnue {n.op} ({n.name})")
        return self.noeud(simples[n.op], [lu(i) for i in range(len(entrees))])


def _constantes(gd: Any) -> dict[str, np.ndarray]:
    from tensorflow import make_ndarray

    return {n.name: make_ndarray(n.attr["value"].tensor) for n in gd.node if n.op == "Const"}


def _en_ordre(gd: Any) -> list[Any]:
    """Les nœuds, chacun après ceux dont il dépend."""
    par_nom = {n.name: n for n in gd.node}
    ordre: list[Any] = []
    faits: set[str] = set()
    for depart in gd.node:
        pile = [(depart.name, False)]
        while pile:
            nom, pret = pile.pop()
            if nom in faits:
                continue
            if pret:
                faits.add(nom)
                ordre.append(par_nom[nom])
                continue
            pile.append((nom, True))
            pile += [(e.split(":")[0].lstrip("^"), False) for e in par_nom[nom].input]
    return ordre


# --- Comparaison à l'encodeur d'origine -----------------------------------------------------------


def sons_d_essai(f_e: int, fenetre_s: float, n: int = 24, graine: int = 0) -> np.ndarray:
    """Des fenêtres variées et fabriquées : bruits, notes, glissements, silence, faible niveau."""
    tirage = np.random.default_rng(graine)
    t = np.arange(round(f_e * fenetre_s)) / f_e
    fenetres = []
    for i in range(n):
        x = tirage.normal(0, 10 ** tirage.uniform(-4, -1), t.size)
        grave, aigu = np.sort(tirage.uniform(200, 0.45 * f_e, 2))
        if i % 3:
            phase = 2 * np.pi * (grave * t + (aigu - grave) * t**2 / (2 * fenetre_s) * (i % 2))
            x += 10 ** tirage.uniform(-3, -0.5) * np.sin(phase) * (np.sin(9 * t) > 0)
        fenetres.append(np.clip(x, -1, 1))
    fenetres[0][:] = 0
    return np.asarray(fenetres, np.float32)


def comparer(nom: str, paquet: Path, poids: Path, fenetres: np.ndarray | None = None) -> dict:
    """Cosinus, fenêtre par fenêtre, entre l'encodeur d'origine (celui du kit, avec bacpipe ou
    ONNX Runtime) et le graphe du paquet. `EncodeurRefuse` sous `COSINUS_MIN`, ou sous
    `COSINUS_MIN_SILENCE` pour une fenêtre muette."""
    from kit.core.config import DEFAULT_CONFIG, read_yaml
    from kit.embedding.encoders import get_encoder
    from kit.embedding.encoders.onnx_encoder import OnnxEncoder

    e = ENCODEURS[nom]
    if fenetres is None:
        fenetres = sons_d_essai(e.f_e, e.fenetre_s)
    cfg = read_yaml(DEFAULT_CONFIG)
    cfg["paths"]["weights"] = str(poids)
    origine = get_encoder(nom, cfg).embed(fenetres, e.f_e)
    ici = OnnxEncoder(paquet, batch_size=e.lot).embed(fenetres, e.f_e)
    normes = np.linalg.norm(origine, axis=1) * np.linalg.norm(ici, axis=1)
    cosinus = (origine * ici).sum(axis=1) / normes
    ecart = np.abs(origine - ici).max() / np.abs(origine).max()
    muettes = np.ptp(fenetres, axis=1) == 0
    dit = {
        "fenetres": len(fenetres), "cosinus_min": float(cosinus[~muettes].min(initial=1)),
        "cosinus_min_silence": float(cosinus[muettes].min(initial=1)),
        "ecart_max_relatif": float(ecart), "identique": bool((origine == ici).all()),
    }  # fmt: skip
    seuils = np.where(muettes, COSINUS_MIN_SILENCE, COSINUS_MIN)
    if not (cosinus >= seuils).all():
        raise EncodeurRefuse(f"{nom} : le graphe du paquet ne rend pas les mêmes nombres ({dit})")
    return dit
