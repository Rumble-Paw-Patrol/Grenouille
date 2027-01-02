"""Sorties directes de BirdNET 2.4 et 3.0.1 (sans entraînement) pour Gunshot, Rain et Kwata.

    uv run --no-sync python scripts/sorties_birdnet/extraire.py tetes     # une fois
    uv run --no-sync python scripts/sorties_birdnet/extraire.py controle  # 1 Go de mémoire
    uv run --no-sync python scripts/sorties_birdnet/extraire.py stock     # tous les fichiers
    uv run --no-sync python scripts/sorties_birdnet/extraire.py audio --projet Gunshot --minutes 9

- BirdNET 2.4 : son classifieur est une couche linéaire sur l'embedding. Les embeddings de tous les
  fichiers sont déjà dans les stocks : `stock` en tire la sortie exacte, sans relire un son.
- BirdNET 3.0.1 : sa sortie ajoute à une partie linéaire sur l'embedding deux blocs d'attention qui
  lisent le son avant la moyenne. `stock` ne donne donc que la partie linéaire ; la sortie entière
  demande de relire le son (`audio`), ici par un graphe ONNX réduit aux classes utiles.

`audio` prend les fichiers au hasard dans chaque jeu, un jeu après l'autre, dans un ordre toujours
le même : arrêté n'importe quand, ce qui est fait reste un échantillon aléatoire simple de chaque
jeu. Un lot écrit n'est pas refait : relancer la commande reprend.

Base, stocks et sons sont lus seulement. Sorties (logits, avant sigmoïde) sous
rapports/swarm-janvier/sorties-birdnet/ (non versionné) : `tete_*.npz`, `graphe_birdnet3.onnx`,
`stock/<Projet>/<encodeur>.parquet`, `audio/<Projet>/lot_*.parquet`.
"""

from __future__ import annotations

import argparse
import hashlib
import os
import sqlite3
import sys
import time
from functools import lru_cache
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.append(str(ROOT))
# Le kit exige un détecteur à l'import (ses étiquettes, sans effet ici) ; les réglages de chaque
# projet sont lus par leur nom (`load_config(detecteur=…)`).
os.environ.setdefault("KIT_DETECTEUR", "Gunshot")

SORTIE = ROOT / "rapports" / "swarm-janvier" / "sorties-birdnet"
PROJETS = ("Gunshot", "Rain", "Kwata")
B24, B30 = "birdnet-bacpipe1.3.5", "birdnet_v3_0-3.0.1"
SR, FENETRE_S = 32_000, 3.0
LOT_FENETRES = 400  # fenêtres par fichier de reprise

# Rangs des sorties de BirdNET 3.0.1 : les poids du poste ne portent pas les noms, et la liste
# officielle (BirdNET+_V3.0_Global_12K_Labels.csv, Zenodo 24362980) n'y est pas. Rangs relevés dans
# documentation/biblio/notes/coups-de-feu-pluie-kwata/modeles_fondation.md ; les trois Ateles autres
# que paniscus sont déduits de l'ordre alphabétique (scripts/etude_kwata/encoder.py).
CLASSES_30 = {
    "Ateles belzebuth": 1104, "Ateles chamek": 1105, "Ateles geoffroyi": 1106,
    "Ateles paniscus": 1107, "Gun": 11709, "Chainsaw": 11710, "Aircraft": 11711, "Boat": 11712,
    "Explosion": 11713, "Engine": 11714, "Fire": 11715, "Fireworks": 11716, "Hammer": 11717,
    "Motor vehicle": 11718, "Music": 11719, "Power tool": 11720, "Train": 11721, "Sawing": 11722,
    "Siren": 11723, "Vehicle horn": 11724,
}  # fmt: skip
# BirdNET 2.4 : les onze classes qui ne sont pas des espèces, et son seul primate.
CLASSES_24 = ("Dog", "Engine", "Environmental", "Fireworks", "Gun", "Human non-vocal",
              "Human vocal", "Human whistle", "Noise", "Power tools", "Siren",
              "Alouatta pigra")  # fmt: skip


def dossier_poids() -> Path:
    return Path.home() / "models_pc"


def dossier_24() -> Path:
    return dossier_poids() / "bacpipe" / "birdnet" / "birdnet_tf215"


def noms_24() -> list[str]:
    """Noms scientifiques des 6 522 classes de BirdNET 2.4, dans l'ordre des sorties."""
    from importlib.util import find_spec

    f = (Path(find_spec("bacpipe").origin).parent / "model_pipelines" / "model_specific_utils"
         / "birdnet" / "BirdNET_GLOBAL_6K_V2.4_Labels_en_uk.txt")  # fmt: skip
    return [x.split("_")[0] for x in f.read_text(encoding="utf-8").splitlines() if x.strip()]


# --- Classifieurs ---------------------------------------------------------------------------------


def tete_24(sortie: Path) -> None:
    """Dernière couche de BirdNET 2.4, lue dans ses poids sans monter le réseau (peu de mémoire).
    `controler_24` vérifie que embedding × poids redonne la sortie du modèle."""
    import tensorflow as tf

    v = tf.train.load_checkpoint(str(dossier_24() / "variables" / "variables"))
    noms = noms_24()
    formes = v.get_variable_to_shape_map()
    W = [k for k, f in formes.items() if f == [1024, len(noms)] and "OPTIMIZER" not in k.upper()]
    b = [k for k, f in formes.items() if f == [len(noms)] and "OPTIMIZER" not in k.upper()]
    if len(W) != 1 or len(b) != 1:
        raise ValueError(f"BirdNET 2.4 : classifieur attendu unique, trouvé {W} et {b}")
    i = [noms.index(c) for c in CLASSES_24]
    np.savez(sortie, classes=np.array(CLASSES_24), W=v.get_tensor(W[0])[:, i],
             b=v.get_tensor(b[0])[i])  # fmt: skip


def controler_24(tete: Path) -> float:
    """Plus grand écart entre la sortie du modèle entier et embedding × poids, sur du bruit :
    vérifie la formule seule. L'écart des valeurs livrées se lit dans `controler_24_sons`."""
    import tensorflow as tf

    m = tf.keras.models.load_model(dossier_24(), compile=False)
    x = np.random.default_rng(0).normal(size=(4, *m.input_shape[1:])).astype(np.float32)
    plonge = tf.keras.Model(m.input, m.layers[-3].output)(x, training=False).numpy()
    z, noms = np.load(tete), noms_24()
    sortie = m(x, training=False).numpy()[:, [noms.index(c) for c in CLASSES_24]]
    return float(np.abs(appliquer(plonge, z["W"], z["b"]) - sortie).max())


def controler_24_sons(projet: str, par_jeu: int = 6, maximum: int = 4) -> pd.Series:
    """Écart de logit entre les valeurs livrées (`stock`) et le modèle entier, qui relit le son :
    le plus grand de chaque fichier, sur `par_jeu` fichiers au hasard de chaque jeu et leurs
    `maximum` premières fenêtres."""
    import tensorflow as tf

    livre = pd.read_parquet(SORTIE / "stock" / projet / f"{B24}.parquet")
    cfg, r = enregistrements(projet)
    r = r[r["recording_id"].isin(set(livre["recording_id"]))]
    rang = {x: i for i, x in enumerate(ordre(r))}
    r = r.assign(rang=r["recording_id"].map(rang)).sort_values("rang")
    r = r.groupby("jeu").head(par_jeu)
    m = tf.keras.models.load_model(dossier_24(), compile=False)
    image = tf.saved_model.load(str(dossier_24().parent / "BirdNET_Preprocessor"))
    image, noms = image.signatures["serving_default"], noms_24()
    rangs, ecarts = [noms.index(c) for c in CLASSES_24], {}
    canal, mode = cfg["audio"]["channel"], cfg["encoders"].get("resample", "recording")
    for rec, chemin in zip(r["recording_id"], r["path"], strict=True):
        g = livre[livre["recording_id"] == rec].sort_values("offset_s").head(maximum)
        lots = fenetres(chemin_du_son(cfg, chemin), g["offset_s"].tolist(), canal, mode, 48_000)
        x = np.concatenate(list(lots)).astype(np.float32)
        z = m(image(tf.constant(x))["concatenate"], training=False).numpy()[:, rangs]
        ecarts[rec] = float(np.abs(z - g[list(CLASSES_24)].to_numpy()).max())
    return pd.Series(ecarts)


# Champs du format ONNX (onnx.proto) : modèle.graph, graph.initializer, tensor.name
_GRAPHE, _POIDS, _NOM = 7, 5, 8


def _champs(m, debut: int, fin: int):
    """(numéro, début de la valeur, fin) des champs d'un message protobuf, sans le charger."""

    def entier(i: int) -> tuple[int, int]:
        v = d = 0
        while True:
            o = m[i]
            i, v, d = i + 1, v | (o & 127) << d, d + 7
            if o < 128:
                return v, i

    i = debut
    while i < fin:
        tete = i
        cle, i = entier(i)
        genre = cle & 7
        if genre == 2:
            n, i = entier(i)
            yield cle >> 3, tete, i, i + n
            i += n
        else:
            i = entier(i)[1] if genre == 0 else i + {1: 8, 5: 4}[genre]
            yield cle >> 3, tete, i, i


def lire_reduit(source: Path, rangs: list[int]):
    """Modèle ONNX dont le classifieur ne garde que les lignes `rangs`. Lu champ par champ : le
    classifieur entier (11 725 classes, plus de la moitié du fichier) ne tient jamais en mémoire."""
    import mmap

    import onnx
    from onnx import numpy_helper

    modele, classes = onnx.ModelProto(), 0
    with open(source, "rb") as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as m:
        for champ, tete, debut, fin in _champs(m, 0, len(m)):
            if champ != _GRAPHE:
                modele.MergeFromString(m[tete:fin])
                continue
            for c, t, a, b in _champs(m, debut, fin):
                if c != _POIDS:
                    modele.graph.MergeFromString(m[t:b])
                    continue
                nom = next(m[x:y].decode() for n, _, x, y in _champs(m, a, b) if n == _NOM)
                p = modele.graph.initializer.add()
                p.ParseFromString(m[a:b])
                if nom.startswith(("head.", "att_block.", "att_block2.")):
                    classes = p.dims[0]
                    lignes = np.ascontiguousarray(numpy_helper.to_array(p)[rangs])
                    p.CopyFrom(numpy_helper.from_array(lignes, nom))
    # le graphe prépare aussi des zéros « une case par classe » : leur nombre suit
    for p in modele.graph.initializer:
        if p.data_type == onnx.TensorProto.INT64 and list(p.dims) == [1]:
            if numpy_helper.to_array(p)[0] == classes:
                p.CopyFrom(numpy_helper.from_array(np.array([len(rangs)], np.int64), p.name))
    return modele


def graphe_reduit(source: Path, cible: Path, rangs: list[int]) -> None:
    """Graphe de BirdNET 3.0.1 qui rend `logits` (avant la sigmoïde, classes `rangs`) et
    `embeddings`. Seules les lignes des classes gardées restent dans le classifieur."""
    import onnx
    from onnx.utils import Extractor

    modele = lire_reduit(source, rangs)
    del modele.graph.value_info[:]  # tailles annoncées pour toutes les classes
    for s in modele.graph.output:
        s.type.tensor_type.ClearField("shape")
    avant = [n.input[0] for n in modele.graph.node
             if n.op_type == "Sigmoid" and "predictions" in n.output]  # fmt: skip
    if len(avant) != 1:
        raise ValueError("sortie `predictions` sans sigmoïde : autre version du modèle ?")
    # la valeur avant la sigmoïde devient une sortie à part entière, pour l'extracteur
    modele.graph.value_info.add(name=avant[0]).type.tensor_type.elem_type = onnx.TensorProto.FLOAT
    petit = Extractor(modele).extract_model(
        [e.name for e in modele.graph.input], [avant[0], "embeddings"]
    )
    for n in petit.graph.node:
        n.output[:] = ["logits" if o == avant[0] else o for o in n.output]
    petit.graph.output[0].name = "logits"
    tmp = cible.with_suffix(".tmp")
    onnx.save(petit, str(tmp))
    tmp.replace(cible)


def tete_30(graphe: Path, sortie: Path) -> None:
    """Partie linéaire du classifieur de BirdNET 3.0.1, lue dans le graphe réduit."""
    import onnx
    from onnx import numpy_helper

    poids = {i.name: numpy_helper.to_array(i) for i in onnx.load(str(graphe)).graph.initializer
             if i.name in ("head.weight", "head.bias")}  # fmt: skip
    np.savez(sortie, classes=np.array(list(CLASSES_30)), W=poids["head.weight"].T,
             b=poids["head.bias"])  # fmt: skip


def controler_graphe(source: Path, petit: Path) -> float:
    """Plus grand écart de probabilité entre le graphe réduit et l'original, sur du bruit."""
    import onnxruntime as ort

    o = ort.SessionOptions()
    o.intra_op_num_threads = 2
    x = np.random.default_rng(0).normal(0, 0.05, (2, round(FENETRE_S * SR))).astype(np.float32)
    cpu = ["CPUExecutionProvider"]
    s = ort.InferenceSession(str(source), o, providers=cpu)
    p = s.run(["predictions"], {"input": x})[0][:, list(CLASSES_30.values())]
    del s
    z = ort.InferenceSession(str(petit), o, providers=cpu).run(["logits"], {"input": x})[0]
    return float(np.abs(1 / (1 + np.exp(-z)) - p).max())


def source_30() -> Path:
    return dossier_poids() / "birdnet_v3_0" / "BirdNET+_V3.0_Global_12K_FP32.onnx"


def preparer_tetes() -> None:
    SORTIE.mkdir(parents=True, exist_ok=True)
    petit = SORTIE / "graphe_birdnet3.onnx"
    if not petit.exists():
        graphe_reduit(source_30(), petit, list(CLASSES_30.values()))
    if not (SORTIE / "tete_30.npz").exists():
        tete_30(petit, SORTIE / "tete_30.npz")
    if not (SORTIE / "tete_24.npz").exists():
        tete_24(SORTIE / "tete_24.npz")
    print("classifieurs prêts")


def controler() -> None:
    a = controler_graphe(source_30(), SORTIE / "graphe_birdnet3.onnx")
    print(f"BirdNET 3.0.1, graphe réduit : écart de probabilité au plus {a:.1e}", flush=True)
    b = controler_24(SORTIE / "tete_24.npz")
    print(f"BirdNET 2.4, embedding × poids, bruit : écart de logit au plus {b:.1e}", flush=True)
    for p in PROJETS:
        e = controler_24_sons(p)
        print(f"BirdNET 2.4, valeurs livrées contre modèle entier, {len(e)} sons de {p} : écart de "
              f"logit médian {e.median():.1e}, au plus {e.max():.1e}", flush=True)  # fmt: skip


# --- Depuis les embeddings ------------------------------------------------------------------------


def appliquer(X: np.ndarray, W: np.ndarray, b: np.ndarray) -> np.ndarray:
    return X.astype(np.float32) @ W + b


def stock(projet: str) -> None:
    """Sorties calculées sur les embeddings de toutes les fenêtres du stock."""
    import pyarrow.parquet as pq

    from kit.core.config import config_path, load_config

    racine = config_path(load_config(detecteur=projet), "embeddings")
    for enc, tete in ((B24, "tete_24.npz"), (B30, "tete_30.npz")):
        cible = SORTIE / "stock" / projet / f"{enc}.parquet"
        if cible.exists():
            continue
        z, debut, parts = np.load(SORTIE / tete), time.time(), []
        for f in sorted((racine / enc).rglob("*.parquet")):
            t = pq.ParquetFile(f).read(["window_id", "recording_id", "offset_s", "emb"])
            emb = t["emb"].combine_chunks()
            X = emb.flatten().to_numpy(zero_copy_only=False).reshape(len(emb), -1)
            s = pd.DataFrame(appliquer(X, z["W"], z["b"]), columns=z["classes"].tolist())
            parts.append(pd.concat([t.drop(["emb"]).to_pandas(), s], axis=1))
        t = pd.concat(parts, ignore_index=True)
        if t["window_id"].duplicated().any():
            raise ValueError(f"{projet} {enc} : fenêtres en double dans le stock")
        cible.parent.mkdir(parents=True, exist_ok=True)
        t.to_parquet(cible.with_suffix(".tmp"), index=False)
        cible.with_suffix(".tmp").replace(cible)
        print(f"{projet} {enc} : {len(t)} fenêtres, {t['recording_id'].nunique()} fichiers, "
              f"{time.time() - debut:.0f} s", flush=True)  # fmt: skip


# --- Depuis le son (BirdNET 3.0.1, sortie entière) ------------------------------------------------


def enregistrements(projet: str) -> tuple[dict, pd.DataFrame]:
    """Réglages du projet, puis identifiant, jeu et chemin de ses sons (base lue seulement)."""
    from kit.core.config import config_path, load_config

    cfg = load_config(detecteur=projet)
    base = config_path(cfg, "db")
    con = sqlite3.connect(f"file:{base.as_posix()}?mode=ro&immutable=1", uri=True)
    r = pd.read_sql_query("SELECT recording_id, dataset AS jeu, path FROM recordings", con)
    con.close()
    return cfg, r


def chemin_du_son(cfg: dict, chemin: str) -> Path:
    from kit.core.config import config_path

    return Path(chemin) if Path(chemin).is_absolute() else config_path(cfg, "raw") / chemin


def ordre(fichiers: pd.DataFrame) -> list[str]:
    """Fichiers au hasard dans chaque jeu (empreinte du nom), pris un jeu après l'autre."""
    h = [hashlib.blake2b(f"0|{r}".encode(), digest_size=8).hexdigest()
         for r in fichiers["recording_id"]]  # fmt: skip
    f = fichiers.assign(h=h).sort_values("h")
    f["rang"] = f.groupby("jeu").cumcount()
    return f.sort_values(["rang", "jeu"])["recording_id"].tolist()


def faits(dossier: Path) -> set[str]:
    return {r for f in dossier.glob("lot_*.parquet")
            for r in pd.read_parquet(f, columns=["recording_id"])["recording_id"]}  # fmt: skip


@lru_cache(maxsize=1)  # une compilation (1 Go) pour les trois projets
def session(graphe: Path):
    """Processeur graphique Intel s'il répond, sinon ONNX Runtime."""
    from kit.embedding.encoders.openvino_session import OpenVinoSession

    try:
        s = OpenVinoSession(graphe, batch=4, samples=round(FENETRE_S * SR), requests=2)
        return s, s.output_names
    except (ImportError, RuntimeError) as erreur:
        import onnxruntime as ort

        print(f"processeur graphique non utilisé ({erreur}) : ONNX Runtime", flush=True)
        o = ort.SessionOptions()
        o.intra_op_num_threads = 3
        s = ort.InferenceSession(str(graphe), o, providers=["CPUExecutionProvider"])
        return s, [x.name for x in s.get_outputs()]


def fenetres(chemin: Path, debuts: list[float], canal, mode: str, hz: int = SR):
    """Paquets de fenêtres de 3 s à `hz`, lues et rééchantillonnées comme à l'encodage du
    stock ; un long fichier se lit par tranches, pour ne pas tenir 44 min en mémoire."""
    import soundfile as sf

    from kit.core.audio import load_audio, resample
    from kit.embedding.embed import encoder_windows, sliced_windows

    w, info = [(o, FENETRE_S) for o in debuts], sf.info(chemin)
    if info.duration <= 120:
        x, sr = load_audio(chemin, canal)
        paquets = [encoder_windows(SimpleNamespace(sample_rate=hz), x, sr, w, mode)]
    else:
        paquets = ((lot, sr) for _, lot, sr in
                   sliced_windows(chemin, info.samplerate, canal, w, hz, mode))  # fmt: skip
    for lot, sr in paquets:
        for i in range(0, len(lot), 200):
            yield lot[i : i + 200] if sr == hz else resample(lot[i : i + 200], sr, hz)


def entiere(projet: str, minutes: float, maximum: int | None = None) -> None:
    cfg, r = enregistrements(projet)
    t = pd.read_parquet(SORTIE / "stock" / projet / f"{B30}.parquet")
    t = t[["window_id", "recording_id", "offset_s"]].sort_values(["recording_id", "offset_s"])
    par_fichier = dict(list(t.groupby("recording_id")))
    r = r[r["recording_id"].isin(par_fichier)]
    chemins = r.set_index("recording_id")["path"]
    dossier = SORTIE / "audio" / projet
    dossier.mkdir(parents=True, exist_ok=True)
    deja = faits(dossier)
    reste = [x for x in ordre(r) if x not in deja]
    print(f"{projet} : {len(deja)} fichiers faits, {len(reste)} à faire", flush=True)
    canal, mode = cfg["audio"]["channel"], cfg["encoders"].get("resample", "recording")
    z, gun = np.load(SORTIE / "tete_30.npz"), list(CLASSES_30).index("Gun")
    W, b = z["W"][:, [gun]], z["b"][[gun]]
    s, noms = session(SORTIE / "graphe_birdnet3.onnx")
    debut, lot, n_fen, n_fic, numero = time.time(), [], 0, 0, len(list(dossier.glob("lot_*")))

    def ecrire() -> None:
        nonlocal lot, numero
        if lot:
            f = dossier / f"lot_{numero:05d}.parquet"
            pd.concat(lot, ignore_index=True).to_parquet(f.with_suffix(".tmp"), index=False)
            f.with_suffix(".tmp").replace(f)
            lot, numero = [], numero + 1

    for rec in reste[:maximum]:
        if time.time() - debut > 60 * minutes:
            break
        g = par_fichier[rec].reset_index(drop=True)
        chemin = chemin_du_son(cfg, chemins[rec])
        lots = [s.run(None, {"input": x})
                for x in fenetres(chemin, g["offset_s"].tolist(), canal, mode)]  # fmt: skip
        sorties = {n: np.concatenate(c) for n, c in zip(noms, zip(*lots, strict=True), strict=True)}
        g[list(CLASSES_30)] = sorties["logits"]
        # contrôle : à comparer à la même valeur tirée du stock (même son, même découpe ?)
        g["lineaire_Gun"] = appliquer(sorties["embeddings"], W, b)[:, 0]
        lot.append(g)
        n_fen, n_fic = n_fen + len(g), n_fic + 1
        if sum(map(len, lot)) >= LOT_FENETRES:
            ecrire()
    ecrire()
    duree = time.time() - debut
    print(f"{projet} : {n_fic} fichiers, {n_fen} fenêtres en {duree:.0f} s "
          f"({n_fen / max(duree, 1e-9):.1f} fenêtres/s) ; reste {len(reste) - n_fic} fichiers, "
          f"{len(t) - sum(len(par_fichier[x]) for x in deja) - n_fen} fenêtres")  # fmt: skip


def main(argv: list[str] | None = None) -> None:
    a = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    a.add_argument("quoi", choices=("tetes", "controle", "stock", "audio"))
    a.add_argument("--projet", choices=PROJETS, help="tous par défaut")
    a.add_argument("--minutes", type=float, default=9, help="audio : durée au plus, par projet")
    a.add_argument("--max", type=int, help="audio : nombre de fichiers au plus, par projet")
    a = a.parse_args(argv)
    for flux in (sys.stdout, sys.stderr):
        if hasattr(flux, "reconfigure"):
            flux.reconfigure(encoding="utf-8", errors="replace")
    if a.quoi == "tetes":
        return preparer_tetes()
    if a.quoi == "controle":
        return controler()
    for p in (a.projet,) if a.projet else PROJETS:
        stock(p) if a.quoi == "stock" else entiere(p, a.minutes, a.max)


if __name__ == "__main__":
    main()
