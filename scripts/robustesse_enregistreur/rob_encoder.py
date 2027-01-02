"""Étape 1 : tire les sons, les altère et les encode avec Perch 2.0 (PROTOCOLE.md).

    uv run --no-sync python scripts/robustesse_enregistreur/rob_encoder.py --projet Gunshot
    uv run --no-sync python scripts/robustesse_enregistreur/rob_encoder.py --projet Rain
    uv run --no-sync python scripts/robustesse_enregistreur/rob_encoder.py --projet Kwata

Lit les tables de scripts/banc_projets/extraire_projets.py, l'audio et la base du projet, en
lecture seule. Écrit `<sortie>/<Projet>/echantillon.csv` puis un .npz par son (reprise : un son
déjà rangé n'est pas refait, une altération nouvelle s'y ajoute ; `--limite` n'en fait que
quelques-uns). Une place de calcul, environ
1 Go de mémoire.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import time
from pathlib import Path

for _fil in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_fil, "2")

ROOT = Path(__file__).resolve().parents[2]
for _d in (ROOT, ROOT / "scripts" / "banc_projets"):
    if str(_d) not in sys.path:
        sys.path.append(str(_d))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import rob_alterations as A  # noqa: E402

SORTIE = ROOT / "rapports" / "swarm-janvier" / "robustesse-enregistreur"  # non versionné
GRAINE = 20270101
PAR_CLASSE = 30  # fichiers par jeu et par classe
# Cinq jeux de pluie : à 30, l'encodage dépasserait dix minutes (PROTOCOLE.md, « Changements »).
PAR_CLASSE_DE = {"Rain": 18}
SR_PERCH, FENETRE_S = 32_000, 5.0
MARGE_S = 2.0  # lue de part et d'autre de la fenêtre, pour les filtres et les décalages
BANDE_ATELES = (300.0, 5_300.0)
LU_AU_PLUS_S = 600.0
TIRS_RECOUPES_S = 3.0
ECART_REPRISE = 0.05  # écart de sortie toléré entre deux encodages du même son
ATELES = ("paniscus", "belzebuth", "chamek", "fusciceps", "geoffroyi", "marginatus")
CLASSES = ("Gunshot_and_gunfire", "Rain", *(f"Ateles {e}" for e in ATELES))
COLONNES = {"Gunshot": [0], "Rain": [1], "Kwata": [2, 3, 4, 5, 6, 7]}


def hasard(texte: str) -> int:
    """Nombre tiré d'un nom : le même d'une machine et d'une version à l'autre."""
    h = hashlib.blake2b(f"{GRAINE}|{texte}".encode(), digest_size=7).digest()
    return int.from_bytes(h, "big")


def tirer(e: pd.DataFrame, par_classe: int = PAR_CLASSE) -> pd.DataFrame:
    """Au plus `par_classe` fichiers par jeu noté et par classe, en passant d'un point d'écoute
    à l'autre ; `e` a pour index recording_id. Ne regarde que les noms."""
    t = e[e["note"]].copy()
    t["h"] = [hasard(i) for i in t.index]
    t["h_point"] = [hasard(p) for p in t["point"]]
    t["rang"] = t.groupby(["jeu", "y", "point"])["h"].rank(method="first")
    t = t.sort_values(["jeu", "y", "rang", "h_point", "h"])
    return t.groupby(["jeu", "y"]).head(par_classe).drop(columns=["h", "h_point", "rang"])


def energie_bande(x: np.ndarray, sr: int, bande: tuple[float, float]) -> float:
    p = np.abs(np.fft.rfft(x)) ** 2
    hz = np.fft.rfftfreq(len(x), 1 / sr)
    return float(p[(hz >= bande[0]) & (hz <= bande[1])].sum())


def choisir_debut(projet: str, nom: str, debuts: list[float], lire_fenetre) -> float:
    """Début de la fenêtre parmi ceux du stock : au hasard, sauf les atèles (la plus forte)."""
    debuts = sorted(debuts)
    if len(debuts) == 1:
        return debuts[0]
    if projet != "Kwata":
        return debuts[hasard(f"{nom}|fenetre") % len(debuts)]
    lus = [d for d in debuts if d + FENETRE_S <= LU_AU_PLUS_S] or debuts[:1]
    return lus[int(np.argmax([lire_fenetre(d) for d in lus]))]


def lire_extrait(chemin: Path, canal, jeu: str, y: int, projet: str, debuts: list[float]):
    """(extrait, fréquence, début de l'extrait dans le fichier, début de la fenêtre, durée)."""
    import soundfile as sf

    from kit.core.audio import load_audio, load_slice

    info = sf.info(str(chemin))
    sr, duree = info.samplerate, info.frames / info.samplerate
    if jeu == "vietnam" and duree > TIRS_RECOUPES_S:
        sys.path.append(str(ROOT / "scripts" / "tirs_pluie_kwata"))
        from preparer_jeux import debut_recoupe

        x, _ = load_audio(chemin, canal)
        d = debut_recoupe(x[:, None], sr, TIRS_RECOUPES_S, chemin.name)
        x = x[d : d + round(TIRS_RECOUPES_S * sr)]
        return x, sr, 0.0, 0.0, len(x) / sr

    def mesurer(d: float) -> float:
        bout = load_slice(chemin, round(d * sr), round((d + FENETRE_S) * sr), canal)
        return energie_bande(bout, sr, BANDE_ATELES)

    debut = choisir_debut(projet, chemin.name, debuts, mesurer)
    a = max(0, round((debut - MARGE_S) * sr))
    x = load_slice(chemin, a, round((debut + FENETRE_S + MARGE_S) * sr), canal)
    return x, sr, a / sr, debut, duree


def versions(x, sr: int, a_s: float, debut_s: float, duree_s: float, nom_son: str, voulus=A.NOMS):
    """(noms, lot de fenêtres à 32 kHz) : chaque altération de `voulus` qui a un objet.

    Les altérations portent sur la fenêtre et sa marge ; l'écrêtage et le fond se règlent sur
    l'extrait entier, marge comprise."""
    from kit.core.audio import resample

    noms, lot = [], []
    for nom in voulus:
        if A.sans_objet(nom, sr):
            continue
        rng = np.random.default_rng(hasard(f"{nom_son}|bruit"))  # même bruit, à l'échelle près
        y = A.alterer(nom, x, sr, rng)
        d = A.debut_decale(nom, debut_s, duree_s, FENETRE_S) - a_s
        noms.append(nom)
        lot.append(A.couper(resample(y, sr, SR_PERCH), SR_PERCH, d, FENETRE_S))  # ordre du kit
    return noms, np.stack(lot).astype(np.float32)


def tete_des_classes(poids: Path, cache: Path):
    """Sorties de Perch pour `CLASSES`, refaites depuis ses jetons ; matrices tirées une fois."""
    from scripts.encodage.logits_perch_v2 import INIT_BIAIS, INIT_POIDS, INIT_PROTOS, N_PROTOS, Tete

    if not cache.exists():
        import onnx
        from onnx import numpy_helper

        source = poids / "bacpipe/perch_v2/perch_v2_no_dft.onnx"
        labels = [s.strip() for s in source.with_name("labels.txt").read_text("utf-8").split("\n")]
        inits = {i.name: i for i in onnx.load(str(source)).graph.initializer}
        idx = [labels.index(c) for c in CLASSES]
        cols = [c * N_PROTOS + k for c in idx for k in range(N_PROTOS)]
        np.savez(cache, protos=numpy_helper.to_array(inits[INIT_PROTOS])[:, cols],
                 poids=numpy_helper.to_array(inits[INIT_POIDS])[0][idx],
                 biais=numpy_helper.to_array(inits[INIT_BIAIS])[0][idx])  # fmt: skip
    with np.load(cache) as z:
        return Tete(list(CLASSES), np.ascontiguousarray(z["protos"]), z["poids"], z["biais"])


def moteur(poids: Path, cache: Path):
    """lot (n, 160 000) -> (embeddings, sorties des classes), et le nom de l'appareil.

    Processeur graphique Intel s'il est là (lot fixe de 4, 32 bits), sinon ONNX Runtime. Le
    graphe compilé va dans `cache`, jamais avec les poids."""
    tete = tete_des_classes(poids, cache / "tete_classes.npz")
    graphe = next((poids / "bacpipe/.cache/pruned").glob(
        "perch_v2_no_dft-embedding+spatial_embedding-[0-9]*.onnx"))  # fmt: skip
    noms = ["embedding", "spatial_embedding"]
    try:
        from kit.embedding.encoders.openvino_session import OpenVinoSession

        s = OpenVinoSession(graphe, batch=4, requests=2, cache_dir=cache / "openvino")
        appareil = s.device

        def sorties(x):
            d = dict(zip(s.output_names, s.run(None, {"inputs": x}), strict=True))
            return [d[n] for n in noms]
    except (ImportError, RuntimeError) as erreur:
        import onnxruntime as ort

        print(f"processeur graphique non utilisé ({erreur})", flush=True)
        o = ort.SessionOptions()
        o.intra_op_num_threads = 2
        b = ort.InferenceSession(str(graphe), o, providers=["CPUExecutionProvider"])
        appareil = "ONNX Runtime, processeur"

        def sorties(x):
            lots = [b.run(noms, {"inputs": x[i : i + 1]}) for i in range(len(x))]
            return [np.concatenate([lot[k] for lot in lots]) for k in (0, 1)]

    def calcul(x):
        emb, jetons = sorties(x)
        return emb.reshape(len(x), -1), tete(jetons)

    return calcul, appareil


def deja_range(fichier: Path) -> tuple[dict | None, tuple[str, ...]]:
    """(contenu du .npz ou None, altérations qui y manquent)."""
    if not fichier.exists():
        return None, A.NOMS
    with np.load(fichier) as z:
        d = {c: z[c] for c in z.files}
    sr = json.loads(str(d["mesures"]))["sr"]
    eus = set(d["noms"])
    return d, tuple(n for n in A.NOMS if n not in eus and not A.sans_objet(n, sr))


def completer(ancien: dict, noms: list[str], emb: np.ndarray, z: np.ndarray, son: str):
    """Ajoute des altérations à un son déjà rangé. `noms` commence par l'origine, refaite pour
    vérifier que les deux encodages se valent."""
    i = list(ancien["noms"]).index("origine")
    ecart = np.abs(z[0] - ancien["z"][i]).max()
    if noms[0] != "origine" or ecart > ECART_REPRISE:
        raise ValueError(f"{son} : l'origine refaite s'écarte de {ecart:.3f} de celle rangée")
    return ([*ancien["noms"], *noms[1:]], np.vstack([ancien["X"], emb[1:]]),
            np.vstack([ancien["z"], z[1:]]))  # fmt: skip


def preparer(projet: str, dossier: Path) -> tuple[pd.DataFrame, dict]:
    """L'échantillon avec chemins et débuts possibles, et les réglages du projet."""
    import extraire_projets as X
    import projets as P

    from kit.core.config import config_path, weights_dir

    P.choisir(projet)
    cfg = P.configuration(projet)
    t = tirer(P.fichiers(projet), PAR_CLASSE_DE.get(projet, PAR_CLASSE))
    f = pd.read_parquet(P.dossier_donnees(projet, P.PERCH) / "fenetres.parquet",
                        columns=["recording_id", "offset_s"])  # fmt: skip
    t["debuts"] = f.groupby("recording_id")["offset_s"].agg(list)
    con = X.connecter(config_path(cfg, "db"))
    chemins = pd.read_sql_query("SELECT recording_id, path FROM recordings", con)
    con.close()
    t = t.join(chemins.set_index("recording_id"))
    dossier.mkdir(parents=True, exist_ok=True)
    t.drop(columns="debuts").to_csv(dossier / "echantillon.csv")
    return t, {"audio": Path(config_path(cfg, "raw")), "poids": Path(weights_dir(cfg)),
               "canal": cfg["audio"]["channel"]}  # fmt: skip


def main(argv: list[str] | None = None) -> int:
    a = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    a.add_argument("--projet", required=True, choices=sorted(COLONNES))
    a.add_argument("--limite", type=int, help="nombre de sons à encoder au plus")
    a.add_argument("--sortie", type=Path, default=SORTIE)
    args = a.parse_args(argv)
    for flux in (sys.stdout, sys.stderr):
        flux.reconfigure(encoding="utf-8", errors="replace")
    dossier = args.sortie / args.projet
    t, r = preparer(args.projet, dossier)
    sons = dossier / "sons"
    sons.mkdir(exist_ok=True)
    # Les jeux et classes alternent : un arrêt laisse un échantillon encore équilibré.
    t["tour"] = t.groupby(["jeu", "y"]).cumcount()
    a_faire = t[[bool(deja_range(sons / f"{i}.npz")[1]) for i in t.index]].sort_values(
        "tour", kind="stable")[: args.limite]  # fmt: skip
    print(f"{args.projet} : {len(t)} sons tirés, {len(a_faire)} à faire", flush=True)
    if not len(a_faire):
        return 0
    calcul, appareil = moteur(r["poids"], args.sortie)
    print(f"moteur : {appareil}", flush=True)
    debut, fenetres = time.time(), 0
    for k, s in enumerate(a_faire.itertuples(), 1):
        ancien, voulus = deja_range(sons / f"{s.Index}.npz")
        debuts = s.debuts if ancien is None else [json.loads(str(ancien["mesures"]))["debut_s"]]
        if ancien is not None:
            voulus = ("origine", *voulus)
        x, sr, a_s, d, duree = lire_extrait(
            r["audio"] / s.path, r["canal"], s.jeu, s.y, args.projet, debuts)  # fmt: skip
        noms, lot = versions(x, sr, a_s, d, duree, s.Index, voulus)
        emb, z = calcul(lot)
        if not (np.isfinite(emb).all() and np.isfinite(z).all()):
            raise ValueError(f"{s.Index} : sortie de Perch qui n'est pas un nombre")
        mesures = {"debut_s": d, "sr": sr, "pic_dbfs": 20 * np.log10(np.abs(x).max() + 1e-9),
                   "fond_dbfs": 10 * np.log10(A.puissance_fond(x, sr) + 1e-18)}  # fmt: skip
        fenetres += len(noms)
        if ancien is not None:
            noms, emb, z = completer(ancien, noms, emb, z, s.Index)
        tmp = sons / f"{s.Index}.tmp"
        with tmp.open("wb") as flux:
            np.savez(flux, noms=np.array(noms), X=emb.astype(np.float32), z=z.astype(np.float32),
                     mesures=json.dumps({c: float(v) for c, v in mesures.items()}))  # fmt: skip
        tmp.replace(sons / f"{s.Index}.npz")
        if k % 20 == 0 or k == len(a_faire):
            duree_s = time.time() - debut
            debit = f"{duree_s:.0f} s, {fenetres / duree_s:.1f} fenêtres/s"
            print(f"{k}/{len(a_faire)} sons, {debit}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
