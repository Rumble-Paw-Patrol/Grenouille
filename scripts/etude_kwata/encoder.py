"""Encodages en plus des stocks : M4A décodés, et fenêtres de 3 s et de 5 s aux mêmes instants.

Deux calculs, chacun sous 10 min sur le PC du stage, repris fichier par fichier :

- `perch` : la grille entière des 74 M4A (5 s au pas de 2,5 s, comme le stock), et, en
  `INSTANTS` instants par son, la fenêtre de 3 s du milieu, le reste mis à zéro (Perch n'admet
  que 5 s) ;
- `birdnet` : aux mêmes instants, BirdNET 3.0.1 sur 3 s puis sur 5 s, qu'il admet toutes deux.

Graphes ONNX lus tels quels (`paths.weights`, rien n'y est écrit). Contrôle du 01/01/2027 : les
embeddings refaits d'un son du stock lui sont égaux (cosinus 1,0000, 6 fenêtres).

    uv run --no-sync python scripts/etude_kwata/encoder.py perch
    uv run --no-sync python scripts/etude_kwata/encoder.py birdnet
"""

from __future__ import annotations

import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
from commun import ATELES, SORTIE, choisir_kwata

POIDS = Path.home() / "models_pc"
INSTANTS = 6  # par son, régulièrement espacés : les sons longs ne pèsent pas plus que les courts
SR = 32000
FILS = 3
LONG_S = 300.0  # au-delà, le son se lit par morceaux
# BirdNET 3.0.1 : A. paniscus est la classe 1107 (cibles.yaml) ; les trois autres Ateles la
# précèdent dans l'ordre alphabétique des étiquettes (déduit, contrôlé par `controle_birdnet`).
BIRDNET_ATELES = {
    "Ateles belzebuth": 1104,
    "Ateles chamek": 1105,
    "Ateles geoffroyi": 1106,
    "Ateles paniscus": 1107,
}


def instants(duree_s: float, n: int = INSTANTS) -> list[float]:
    """Débuts de `n` fenêtres de 5 s au plus, pris régulièrement dans la grille du stock."""
    from kit.embedding.grid import window_grid

    grille = [o for o, _ in window_grid(duree_s, 5.0, 2.5)]
    if len(grille) <= n:
        return grille
    return [grille[i] for i in np.unique(np.linspace(0, len(grille) - 1, n).round().astype(int))]


def debut_3s(offset_5s: float, duree_s: float) -> float:
    """Début de la fenêtre de 3 s au milieu de celle de 5 s, sans sortir d'un son court."""
    return max(0.0, min(offset_5s + 1.0, duree_s - 3.0))


def tete_perch(dossier: Path):
    """Tête à prototypes de Perch 2.0 pour les six Ateles ; matrices extraites une fois."""
    from scripts.encodage.logits_perch_v2 import INIT_BIAIS, INIT_POIDS, INIT_PROTOS, N_PROTOS, Tete

    npz = dossier / "tete_ateles.npz"
    if not npz.exists():
        import onnx
        from onnx import numpy_helper

        source = POIDS / "bacpipe" / "perch_v2" / "perch_v2_no_dft.onnx"
        labels = [x.strip() for x in open(source.with_name("labels.txt"), encoding="utf-8")]
        inits = {i.name: i for i in onnx.load(str(source)).graph.initializer}
        idx = [labels.index(n) for n in ATELES]
        cols = [c * N_PROTOS + k for c in idx for k in range(N_PROTOS)]
        np.savez(
            npz,
            protos=numpy_helper.to_array(inits[INIT_PROTOS])[:, cols],
            poids=numpy_helper.to_array(inits[INIT_POIDS])[0][idx],
            biais=numpy_helper.to_array(inits[INIT_BIAIS])[0][idx],
        )
    z = np.load(npz)
    return Tete(ATELES, np.ascontiguousarray(z["protos"]), z["poids"], z["biais"])


def _session(chemin: Path):
    import onnxruntime as ort

    o = ort.SessionOptions()
    o.intra_op_num_threads = FILS
    return ort.InferenceSession(str(chemin), o, providers=["CPUExecutionProvider"])


def moteur_perch(dossier: Path):
    """lot (n, 160 000) -> (embeddings, logits des six Ateles)."""
    tete = tete_perch(dossier)
    cache = POIDS / "bacpipe" / ".cache" / "pruned"
    s = _session(next(cache.glob("perch_v2_no_dft-embedding+spatial_embedding-*.onnx")))

    def calcul(x):
        sorties = [s.run(["embedding", "spatial_embedding"], {"inputs": x[i : i + 1]})
                   for i in range(len(x))]  # fmt: skip
        return (np.concatenate([e for e, _ in sorties]),
                np.concatenate([tete(j) for _, j in sorties]))  # fmt: skip

    return calcul


def moteur_birdnet():
    """lot (n, échantillons) -> (embeddings, probabilités des quatre Ateles). Processeur
    graphique Intel s'il est là (une compilation par durée de fenêtre, rien gardé sur disque),
    sinon ONNX Runtime ; `controler_birdnet` compare les deux."""
    from kit.embedding.encoders.openvino_session import OpenVinoSession

    chemin = POIDS / "birdnet_v3_0" / "BirdNET+_V3.0_Global_12K_FP32.onnx"
    cols = list(BIRDNET_ATELES.values())
    sessions: dict[int, object] = {}

    def calcul(x):
        n = x.shape[1]
        if n not in sessions:
            try:
                sessions[n] = OpenVinoSession(chemin, batch=4, samples=n, requests=2)
            except (ImportError, RuntimeError) as erreur:
                print(f"processeur graphique non utilisé ({erreur}) : ONNX Runtime", flush=True)
                sessions[n] = _session(chemin)
        noms = [o.name for o in sessions[n].get_outputs()] if hasattr(
            sessions[n], "get_outputs") else sessions[n].output_names  # fmt: skip
        sorties = dict(zip(noms, sessions[n].run(None, {"input": x}), strict=True))
        return sorties["embeddings"], sorties["predictions"][:, cols]

    return calcul


def controler_birdnet(n: int = 2) -> None:
    """Plus grand écart entre le moteur choisi et ONNX Runtime, sur les fenêtres de `n` sons."""
    choisir_kwata()
    s = _session(POIDS / "birdnet_v3_0" / "BirdNET+_V3.0_Global_12K_FP32.onnx")
    calcul, cols = moteur_birdnet(), list(BIRDNET_ATELES.values())
    t = pd.read_csv(SORTIE / "fichiers.csv", low_memory=False)
    for r in t[t["y"] == 1].head(n).itertuples():
        for d in (3.0, 5.0):
            x = decouper(Path(r.chemin), r.duree_s, [(o, d) for o in instants(r.duree_s)])
            (e, p), (pr, er) = calcul(x), s.run(["predictions", "embeddings"], {"input": x})
            cos = (e * er).sum(1) / np.linalg.norm(e, axis=1) / np.linalg.norm(er, axis=1)
            print(f"{r.fid}, {d} s : cosinus minimal {cos.min():.6f}, "
                  f"écart de probabilité {np.abs(p - pr[:, cols]).max():.1e}")  # fmt: skip


def decouper(chemin: Path, duree_s: float, fenetres: list[tuple[float, float]]) -> np.ndarray:
    """Fenêtres (début, durée) à 32 kHz, piste 0. Un son de plus de `LONG_S` se lit par morceaux
    (début arrondi à la seconde, 1 s de marge), pour ne jamais tenir 44 min en mémoire."""
    from kit.core.audio import cut_windows, load_audio, load_slice, resample

    if duree_s <= LONG_S:
        wav, sr = load_audio(chemin, 0)
        return cut_windows(resample(wav, sr, SR), SR, fenetres)
    import soundfile as sf

    sr = sf.info(chemin).samplerate
    out = []
    for o, d in fenetres:
        a = max(0, int(o) - 1)
        wav = load_slice(chemin, a * sr, (int(o + d) + 2) * sr, 0)
        out.append(cut_windows(resample(wav, sr, SR), SR, [(o - a, d)]))
    return np.concatenate(out)


def main(quoi: str) -> None:
    choisir_kwata()
    from kit.embedding.grid import window_grid

    dossier = SORTIE / f"encodage_{quoi}"
    dossier.mkdir(exist_ok=True)
    t = pd.read_csv(SORTIE / "fichiers.csv", low_memory=False)
    t = t[t["y"].notna() & ~t["qc_flags"].fillna("").str.contains('"silent": true')]
    calcul = moteur_perch(SORTIE) if quoi == "perch" else moteur_birdnet()
    t0, n = time.time(), 0
    for r in t.itertuples():
        sortie = dossier / f"{r.fid}.npz"
        if sortie.exists():
            continue
        chemin, duree = Path(r.chemin), r.duree_s
        debuts = instants(duree)
        d3 = [debut_3s(o, duree) for o in debuts]
        x3 = decouper(chemin, duree, [(o, 3.0) for o in d3])
        res = {"instants": np.array(debuts), "debuts_3s": np.array(d3)}
        if quoi == "perch":
            plein = np.zeros((len(x3), 5 * SR), np.float32)
            plein[:, SR : 4 * SR] = x3  # 1 s de silence de chaque côté
            res["e3"], res["l3"] = calcul(plein)
            if r.lot == "m4a":
                grille = [o for o, _ in window_grid(duree, 5.0, 2.5)]
                res["grille"] = np.array(grille)
                res["e5"], res["l5"] = calcul(decouper(chemin, duree, [(o, 5.0) for o in grille]))
        else:
            res["e3"], res["p3"] = calcul(x3)
            res["e5"], res["p5"] = calcul(decouper(chemin, duree, [(o, 5.0) for o in debuts]))
        tmp = sortie.with_suffix(".tmp.npz")
        np.savez(tmp, **res)
        tmp.replace(sortie)
        n += 1
    print(f"{quoi} : {n} sons encodés en {time.time() - t0:.0f} s, {len(t)} attendus")


if __name__ == "__main__":
    if sys.argv[1] == "controle":
        controler_birdnet()
    else:
        main(sys.argv[1])
