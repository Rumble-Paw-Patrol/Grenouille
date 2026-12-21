"""Logits de Perch 2.0 pour les cibles tirs, pluie et kwata, sur tout le corpus encodé par Perch.

Pourquoi refaire passer l'audio : la tête de classes de Perch 2.0 (sortie `label`, 14 795
classes) est une tête à prototypes. Pour chaque classe, 4 prototypes sont comparés (produit
scalaire après normalisation L2) aux 64 jetons spatiaux (grille 16 × 4) ; on garde le maximum
sur les jetons, puis une combinaison linéaire des 4 maxima plus un biais. Le stock
perch_v2-bacpipe1.3.5 ne garde que l'embedding moyen des jetons : les logits ne s'en déduisent
pas. On coupe le graphe ONNX à `spatial_embedding` et on refait la tête pour les seules classes
retenues : la tête complète coûte plus de calcul que le réseau lui-même.

Ordre : les enregistrements sont traités dans une permutation aléatoire figée (`--graine`,
écrite dans `ordre.csv` au premier passage). À tout instant, ce qui est fait est un échantillon
aléatoire simple du corpus : chaque enregistrement y est avec la probabilité n/N, ce qui permet
d'estimer prévalences et rappels avant la fin. Un fichier introuvable (disque débranché) arrête
le calcul au lieu d'être sauté, pour ne pas trouer l'échantillon ; un fichier illisible est noté
dans `echecs.csv` (non-réponse, comptée).

Fenêtres : celles du stock Perch (5 s, au pas de sa grille, lu dans la base : 2,5 s au
chevauchement de 50 %, 1,5 s à 70 %) dont le décalage est un multiple de `--pas` (5 s par
défaut : pavage sans recouvrement), plus la dernière du stock si la fin n'est pas couverte. Même
`window_id` que le stock, même piste (table `stock_channels`). Stock : celui des réglages du
détecteur (`pipeline.stock_of`, S116 de l'audit de portabilité), ou `--stock`.

Reprise (S110) : un dossier commencé ne se complète qu'avec le même stock, le même pas et le
même graphe (`manifeste.json`) ; des enregistrements entrés au stock depuis le premier passage
arrêtent le calcul, sauf `--etendre` (ajoutés à la fin de l'ordre) ou `--sans-nouveaux`. Le
graphe coupé et la tête sont gardés sous `<paths.weights>/.cache/perch_v2_logits/`, dans un
dossier propre au graphe source (taille et sha256, S115).

La base n'est lue qu'une fois, en lecture seule (un encodage en cours y écrit). Les logits vont
dans `<sortie>/lot_<rang>.parquet` (200 enregistrements par fichier) : recording_id, rang,
window_id, offset_s, puis une colonne float32 par classe. Ce qui est fait est sauté à la reprise.

    uv run python scripts/encodage/logits_perch_v2.py --limite 3 --verifier

Pour un détecteur du template (`--detecteur Gunshot`, ou le chemin de son dossier) : sa base,
son audio et son stock Perch (identifiant lu dans `stock_channels`), sorties dans
`<paths.logits>/<stock>/` du détecteur (B20 : défaut data/logits/ de son dossier ; Blanci :
data/logits/ du dépôt), lié à sa base (`manifeste.json`), et journal dans ses rapports.
Classes : celles de `CLASSES`, plus celles de Perch que nomment ses cibles (`cibles.yaml`, bloc
`modeles_fondation.perch_v2`), écrites au manifeste ; un dossier déjà calculé sans elles est
refusé (`classes_du_dossier`). Avec `--pas 2.5`, toutes les fenêtres du stock : les logits se
joignent alors fenêtre à fenêtre aux embeddings (comparaison logits contre têtes,
`scripts/tirs_pluie_kwata/comparer.py`).

    uv run python scripts/encodage/logits_perch_v2.py --detecteur Gunshot --pas 2.5
"""

from __future__ import annotations

import argparse
import hashlib
import json
import logging
import math
import os
import sqlite3
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

from kit.core.audio import cut_windows, load_audio, resample  # noqa: E402
from kit.core.config import config_path, load_config, weights_dir  # noqa: E402
from kit.core.db import sqlite_uri, window_id_for  # noqa: E402
from kit.core.locate import mounted_disks, variants  # noqa: E402
from kit.embedding.grid import window_grid  # noqa: E402

ENCODEUR = "perch_v2-bacpipe1.3.5"  # stock dont on reprend les enregistrements et les pistes
SR = 32_000
FENETRE_S = 5.0
PAS_STOCK_S = 2.5
N_JETONS, DIM = 64, 1536  # grille spatiale 16 × 4, dimension des jetons
N_PROTOS = 4
# Initialiseurs de la tête à prototypes dans perch_v2_no_dft.onnx (lus dans le graphe le
# 03/12/2026) : prototypes (1536, 14 795 × 4), poids (1, 14 795, 4), biais (1, 14 795).
INIT_PROTOS = (
    "jit(infer_fn)/MultiHeadClassifier/MultiHeadClassifier._call_model/"
    "heads_protopnet_logits/dot_general6_reshaped_0"
)
INIT_POIDS, INIT_BIAIS = "arith.constant62", "arith.constant61"

# Classes retenues, par cible. Les classes non taxonomiques de Perch sont les 200 de FSD50K :
# ni mitrailleuse, ni tronçonneuse, ni feuillage. Contexte : sons qui trompent un détecteur des
# trois cibles (insectes, voix, moteurs) ou qui situent la scène.
CLASSES: dict[str, list[str]] = {
    "tirs": [
        "Gunshot_and_gunfire",
        "Explosion",
        "Fireworks",
        "Boom",
        "Crack",
        "Thump_and_thud",
        "Knock",
        "Slam",
        "Hammer",
        "Wood",
        "Sawing",
        "Power_tool",
    ],
    "pluie": [
        "Rain",
        "Raindrop",
        "Thunder",
        "Thunderstorm",
        "Wind",
        "Drip",
        "Trickle_and_dribble",
        "Water",
        "Stream",
        "Splash_and_splatter",
        "Liquid",
        "Pour",
        "Hiss",
        "Whoosh_and_swoosh_and_swish",
    ],
    "kwata": [
        "Ateles paniscus",
        "Ateles belzebuth",
        "Ateles chamek",
        "Ateles fusciceps",
        "Ateles geoffroyi",
        "Ateles marginatus",
        "Alouatta macconnelli",
        "Alouatta seniculus",
        "Sapajus apella",
        "Cebus olivaceus",
        "Saimiri sciureus",
        "Saguinus midas",
        "Pithecia pithecia",
        "Chiropotes satanas",
    ],
    "contexte": [
        "Insect",
        "Cricket",
        "Frog",
        "Animal",
        "Wild_animals",
        "Chirp_and_tweet",
        "Bark",
        "Growling",
        "Screech",
        "Human_voice",
        "Speech",
        "Shout",
        "Yell",
        "Dog",
        "Engine",
        "Motor_vehicle_(road)",
        "Vehicle",
        "Aircraft",
        "Fixed-wing_aircraft_and_airplane",
        "Boat_and_Water_vehicle",
    ],
}
NOMS = [c for groupe in CLASSES.values() for c in groupe]

log = logging.getLogger("logits_perch_v2")


def classes_a_calculer(detecteur: str | Path) -> dict[str, list[str]]:
    """Classes dont on calcule les logits pour ce détecteur : celles de `CLASSES` (tirs, pluie,
    kwata, contexte), plus, dans un groupe « cibles », les classes de Perch 2.0 que ses cibles
    nomment (`cibles.yaml`, bloc `modeles_fondation.perch_v2` : classe, variante, voisines) et
    qui n'y sont pas encore. Une nouvelle espèce (Piha, Lipaugus vociferans) a ainsi sa
    colonne ; Gunshot, Rain et Kwata gardent exactement les colonnes de `CLASSES`."""
    from kit.inputs.labels import read_targets

    deja = set(NOMS)
    cibles: list[str] = []
    for cible in read_targets(detecteur=detecteur)["cibles"]:
        spec = cible["modeles_fondation"].get("perch_v2")
        if not spec:
            continue
        variante = (spec.get("variante") or {}).get("classes", [])
        for nom in [spec["classe"], *variante, *spec["voisines"]]:
            if nom not in deja and nom not in cibles:
                cibles.append(nom)
    return {**CLASSES, "cibles": cibles} if cibles else dict(CLASSES)


def classes_du_dossier(sortie: Path, voulues: dict[str, list[str]]) -> dict[str, list[str]]:
    """Classes des lots de `sortie` : celles de son manifeste s'il existe (tous les lots d'un
    dossier ont les mêmes colonnes), pourvu qu'elles contiennent toutes les classes `voulues` ;
    sinon arrêt, qui dit lesquelles manquent : le dossier a été calculé pour d'autres cibles, à
    déplacer avant de relancer (rien n'est effacé d'office : des heures de calcul). Sans
    manifeste : `voulues`."""
    manifeste = sortie / "manifeste.json"
    if not manifeste.exists():
        return voulues
    ecrites = json.loads(manifeste.read_text(encoding="utf-8")).get("classes") or {}
    if isinstance(ecrites, list):
        ecrites = {"classes": ecrites}
    deja = {c for groupe in ecrites.values() for c in groupe}
    manquent = [c for groupe in voulues.values() for c in groupe if c not in deja]
    if manquent:
        raise SystemExit(
            f"{sortie} : logits calculés sans {', '.join(manquent)} (manifeste.json) ; "
            "déplacer ou renommer ce dossier, puis relancer pour tout recalculer avec ces classes"
        )
    return ecrites


# --- Tête à prototypes -------------------------------------------------------------------------


@dataclass
class Tete:
    """Tête à prototypes de Perch 2.0 réduite aux classes `noms`."""

    noms: list[str]
    protos: np.ndarray  # (1536, n_classes × 4), colonne c × 4 + k
    poids: np.ndarray  # (n_classes, 4)
    biais: np.ndarray  # (n_classes,)

    def __call__(self, spatial: np.ndarray) -> np.ndarray:
        """(n, 16, 4, 1536) -> logits (n, n_classes), comme la sortie `label` du graphe."""
        x = spatial.reshape(len(spatial), N_JETONS, DIM).astype(np.float32)
        x = x / (np.sqrt((x * x).sum(-1, keepdims=True)) + 1e-5)
        s = (x @ self.protos).reshape(len(x), N_JETONS, len(self.noms), N_PROTOS).max(1)
        return (s * self.poids).sum(-1) + self.biais


def empreinte(chemin: Path) -> str:
    """sha256 d'un fichier, lu par blocs."""
    h = hashlib.sha256()
    with open(chemin, "rb") as f:
        while bloc := f.read(1 << 20):
            h.update(bloc)
    return h.hexdigest()


def cache_du_modele(cache: Path, onnx_path: Path, sha256: str) -> Path:
    """Sous-dossier de `cache` propre au graphe source (nom, taille, début du sha256) : S115 de
    l'audit de portabilité, un autre graphe (`--onnx`, `paths.weights` d'un autre détecteur)
    n'hérite plus du graphe coupé ni de la tête d'un autre, communs à tous les détecteurs."""
    return cache / f"{onnx_path.stem}-{onnx_path.stat().st_size}-{sha256[:12]}"


def preparer_modele(onnx_path: Path, cache: Path, noms: list[str]) -> tuple[Path, Tete]:
    """Graphe coupé à `spatial_embedding` et tête des classes `noms`, gardés dans `cache`
    (`cache_du_modele` : propre au graphe source)."""
    import onnx
    from onnx import numpy_helper

    cache.mkdir(parents=True, exist_ok=True)
    coupe = cache / "perch_v2_spatial.onnx"
    tete_npz = cache / "tete.npz"
    labels = [x.strip() for x in open(onnx_path.with_name("labels.txt"), encoding="utf-8")]
    absentes = [n for n in noms if n not in labels]
    if absentes:
        raise SystemExit(f"classes absentes de Perch : {absentes}")
    if not coupe.exists():
        log.info("coupe du graphe à spatial_embedding -> %s", coupe)
        tmp = coupe.with_suffix(".tmp")
        onnx.utils.extract_model(str(onnx_path), str(tmp), ["inputs"], ["spatial_embedding"])
        tmp.replace(coupe)
    if tete_npz.exists():
        z = np.load(tete_npz)
        if list(z["noms"]) == noms:
            return coupe, Tete(noms, z["protos"], z["poids"], z["biais"])
    log.info("lecture de la tête dans %s", onnx_path.name)
    inits = {i.name: i for i in onnx.load(str(onnx_path)).graph.initializer}
    protos = numpy_helper.to_array(inits[INIT_PROTOS])
    poids = numpy_helper.to_array(inits[INIT_POIDS])[0]
    biais = numpy_helper.to_array(inits[INIT_BIAIS])[0]
    if protos.shape != (DIM, len(labels) * N_PROTOS) or poids.shape != (len(labels), N_PROTOS):
        raise SystemExit(f"tête inattendue : {protos.shape}, {poids.shape}")
    idx = [labels.index(n) for n in noms]
    cols = [c * N_PROTOS + k for c in idx for k in range(N_PROTOS)]
    tete = Tete(noms, np.ascontiguousarray(protos[:, cols]), poids[idx], biais[idx])
    np.savez(tete_npz, noms=np.array(noms), protos=tete.protos, poids=tete.poids, biais=tete.biais)
    return coupe, tete


def session(coupe: Path, appareil: str, fils: int, cache: Path):
    """(fonction lot (n, 160 000) -> jetons spatiaux (n, 16, 4, 1536), appareil utilisé).

    `auto` (défaut, F64 de l'audit de portabilité) : l'Iris Xe (`ov-gpu`) s'il est vu, sinon
    ONNX Runtime sur le CPU. `ov-gpu` ou `ov-cpu` demandé sans OpenVINO ou sans le
    périphérique (Mac, PC sans GPU Intel) : repli sur ONNX Runtime CPU, dit, au lieu d'une
    RuntimeError après l'encodage. L'appareil utilisé est écrit au journal.

    Sur l'Iris Xe (`ov-gpu`), la session OpenVINO du dépôt : lot fixe de 4, float32, deux
    requêtes à la fois. Mesuré le 03/12/2026 sur 24 fenêtres contre ONNX Runtime CPU : logits à
    1,1e-5 près, mêmes 5 premières classes, 15,4 fenêtres/s (CPU : 2 à 3 fenêtres/s, partagé).
    Un lot variable sur l'Iris Xe donnait des logits faux (écart 1,9) : ne pas y revenir.
    """
    if appareil != "ort-cpu":
        dev = {"ov-cpu": "CPU", "ov-gpu": "GPU", "auto": "GPU"}[appareil]
        try:
            from kit.embedding.encoders.openvino_session import OpenVinoSession

            s = OpenVinoSession(
                coupe,
                device=dev,
                batch=4,
                precision="f32",
                requests=2,
                cache_dir=cache / "openvino",
            )
            used = "ov-gpu" if dev == "GPU" else "ov-cpu"
            return (lambda x: s.run(None, {"inputs": x})[0]), used
        except (ImportError, RuntimeError) as exc:  # F64 : pas d'OpenVINO ou pas de GPU Intel
            print(f"OpenVINO non utilisé ({exc}) : ONNX Runtime sur le CPU (ort-cpu)", flush=True)
    import onnxruntime as ort

    o = ort.SessionOptions()
    o.intra_op_num_threads = fils
    s = ort.InferenceSession(str(coupe), sess_options=o, providers=["CPUExecutionProvider"])
    return (lambda x: s.run(["spatial_embedding"], {"inputs": x})[0]), "ort-cpu"


# --- Enregistrements, ordre, fenêtres ----------------------------------------------------------


def stock_perch(db: Path) -> str:
    """Identifiant du stock Perch 2.0 de la base : `ENCODEUR` s'il y est, sinon le seul
    `perch_v2…` de `stock_channels`."""
    con = sqlite3.connect(sqlite_uri(db, mode="ro"), uri=True, timeout=60)  # B36
    try:
        ids = [
            r[0]
            for r in con.execute(
                "SELECT DISTINCT encoder_id FROM stock_channels WHERE encoder_id LIKE 'perch_v2%'"
            )
        ]
    finally:
        con.close()
    if ENCODEUR in ids:
        return ENCODEUR
    if len(ids) != 1:
        raise SystemExit(f"stock Perch 2.0 introuvable ou ambigu dans {db} : {ids}")
    return ids[0]


def stock_du_detecteur(cfg: dict, db: Path) -> str:
    """Stock Perch 2.0 aux réglages du détecteur (`pipeline.stock_of` : chevauchement, amont),
    S116 de l'audit de portabilité ; sinon `stock_perch` (base sans ligne `models` pour lui)."""
    from kit.pipeline import stock_of

    con = sqlite3.connect(sqlite_uri(db, mode="ro"), uri=True, timeout=60)  # B36
    try:
        stock = stock_of(con, cfg, "perch_v2")
    finally:
        con.close()
    return stock or stock_perch(db)


def grille_du_stock(db: Path, stock: str) -> tuple[float, float]:
    """(fenêtre, pas) de la grille du stock, rangés par `embed` (`models.params_json`) : S116,
    un stock à `encoders.overlap: 0.7` a un pas de 1,5 s, pas 2,5. Sans ligne : (5, 2,5)."""
    con = sqlite3.connect(sqlite_uri(db, mode="ro"), uri=True, timeout=60)  # B36
    try:
        row = con.execute(
            "SELECT params_json FROM models WHERE model_id = ? AND kind = 'encoder'", (stock,)
        ).fetchone()
    finally:
        con.close()
    params = json.loads(row[0] or "{}") if row else {}
    return float(params.get("window_s") or FENETRE_S), float(params.get("hop_s") or PAS_STOCK_S)


def verifier_pas(pas_s: float, fenetre_s: float, pas_stock_s: float) -> None:
    """SystemExit si `pas_s` n'est pas un multiple du pas du stock, ou dépasse la fenêtre, ou
    si la fenêtre du stock n'est pas celle de Perch : les logits ne seraient pas sur les
    fenêtres du stock (S116 : 24 sur 88 seulement s'y joignaient)."""
    if abs(fenetre_s - FENETRE_S) > 1e-6:
        raise SystemExit(f"fenêtre du stock {fenetre_s:g} s, pas celle de Perch ({FENETRE_S:g} s)")
    ratio = pas_s / pas_stock_s
    if abs(ratio - round(ratio)) > 1e-6 or round(ratio) < 1 or pas_s > fenetre_s + 1e-9:
        multiples = [round(k * pas_stock_s, 2) for k in range(1, int(fenetre_s / pas_stock_s) + 1)]
        raise SystemExit(
            f"--pas {pas_s:g} : doit être un multiple du pas du stock ({pas_stock_s:g} s), au plus "
            f"la fenêtre : {', '.join(f'{m:g}' for m in multiples)} s"
        )


def base_de(db: Path) -> str:
    """Base d'un dossier de logits, écrite au manifeste (B20 de l'audit de portabilité) : chemin
    absolu, casse de Windows ignorée."""
    return os.path.normcase(os.path.abspath(db))


def verifier_manifeste(sortie: Path, attendu: dict) -> None:
    """S110 de l'audit de portabilité : un dossier déjà commencé ne se complète qu'aux mêmes
    réglages (stock, pas, graphe) ; sinon SystemExit qui dit ce qui diffère (rien n'est
    effacé : des heures de calcul). Sans manifeste : rien à comparer."""
    manifeste = sortie / "manifeste.json"
    if not manifeste.exists():
        return
    ecrit = json.loads(manifeste.read_text(encoding="utf-8"))
    ecarts = [
        f"{cle} {ecrit[cle]!r} → {valeur!r}"
        for cle, valeur in attendu.items()
        if cle in ecrit and ecrit[cle] != valeur
    ]
    if ecarts:
        raise SystemExit(
            f"{sortie} : commencé avec d'autres réglages ({'; '.join(ecarts)}, manifeste.json) ; "
            "relancer avec les mêmes, ou déplacer ce dossier pour tout recalculer"
        )


def lire_base(db: Path, encodeur: str = ENCODEUR) -> pd.DataFrame:
    """Enregistrements du stock Perch et leur piste, lus une fois en lecture seule."""
    con = sqlite3.connect(sqlite_uri(db, mode="ro"), uri=True, timeout=60)  # B36
    try:
        return pd.read_sql_query(
            "SELECT r.recording_id, r.path, r.dataset, r.site, r.duration_s, s.channel "
            "FROM stock_channels s JOIN recordings r USING (recording_id) "
            "WHERE s.encoder_id = ?",
            con,
            params=(encodeur,),
        )
    finally:
        con.close()


def ordre_fige(
    sortie: Path, ids: pd.Series, graine: int, nouveaux_mode: str | None = None
) -> pd.DataFrame:
    """Permutation aléatoire des enregistrements, écrite au premier passage puis relue.

    Enregistrements entrés au stock depuis (nouvelle campagne, S110 de l'audit de
    portabilité) : sans `nouveaux_mode`, arrêt qui le dit (avant : ignorés sur un
    avertissement, code 0) ; « etendre » les ajoute à la fin de l'ordre, dans une permutation
    à eux (le préfixe d'avant reste un échantillon aléatoire simple de l'ancien corpus, la
    suite de chaque extension est notée au manifeste) ; « ignorer » garde l'ancien ordre."""
    f = sortie / "ordre.csv"
    if f.exists():
        ordre = pd.read_csv(f, dtype={"recording_id": str})
        nouveaux = np.sort(np.array(sorted(set(ids) - set(ordre["recording_id"])), dtype=object))
        if not len(nouveaux):
            return ordre
        if nouveaux_mode == "ignorer":
            log.warning(
                "%d enregistrements entrés au stock depuis l'ordre : ignorés (--sans-nouveaux)",
                len(nouveaux),
            )
            return ordre
        if nouveaux_mode != "etendre":
            raise SystemExit(
                f"{len(nouveaux)} enregistrements entrés au stock depuis {f} : --etendre pour "
                "les ajouter à la fin de l'ordre (lancer.py <détecteur> perch_v2 logit "
                "--etendre), --sans-nouveaux pour finir l'échantillon d'avant sans eux"
            )
        debut = int(ordre["rang"].max()) + 1 if len(ordre) else 0
        perm = np.random.default_rng(graine + debut).permutation(nouveaux)
        ajout = pd.DataFrame({"rang": np.arange(debut, debut + len(perm)), "recording_id": perm})
        ordre = pd.concat([ordre, ajout], ignore_index=True)
        ordre.to_csv(f, index=False)
        manifeste = sortie / "manifeste.json"
        if manifeste.exists():
            m = json.loads(manifeste.read_text(encoding="utf-8"))
            m.setdefault("extensions", []).append(
                {"rang_debut": debut, "n": len(perm), "date": time.strftime("%Y-%m-%d %H:%M")}
            )
            m["n_enregistrements"] = len(ordre)
            manifeste.write_text(json.dumps(m, ensure_ascii=False, indent=1), encoding="utf-8")
        log.warning(
            "%d enregistrements ajoutés à l'ordre à partir du rang %d (permutation à eux)",
            len(perm),
            debut,
        )
        return ordre
    perm = np.random.default_rng(graine).permutation(np.sort(ids.to_numpy()))
    ordre = pd.DataFrame({"rang": np.arange(len(perm)), "recording_id": perm})
    ordre.to_csv(f, index=False)
    return ordre


def fenetres(
    duree_s: float, pas_s: float, fenetre_s: float = FENETRE_S, pas_stock_s: float = PAS_STOCK_S
) -> list[tuple[float, float]]:
    """Fenêtres du stock (`fenetre_s`, pas `pas_stock_s` : la grille du stock, S116) gardées au
    pas `pas_s`, fin toujours couverte."""
    grille = window_grid(duree_s, fenetre_s, pas_stock_s)
    ratio = round(pas_s / pas_stock_s)
    gardees = [w for i, w in enumerate(grille) if i % ratio == 0]
    if gardees[-1] != grille[-1] and gardees[-1][0] + fenetre_s < duree_s - 0.05:
        gardees.append(grille[-1])
    return gardees


def fait(sortie: Path) -> tuple[set[str], int]:
    """Enregistrements déjà traités (lots écrits et échecs notés), et prochain numéro de lot."""
    import pyarrow.parquet as pq

    ids: set[str] = set()
    lots = sorted(sortie.glob("lot_*.parquet"))
    for f in lots:
        ids.update(pq.read_table(f, columns=["recording_id"]).column(0).to_pylist())
    echecs = sortie / "echecs.csv"
    if echecs.exists():
        ids.update(pd.read_csv(echecs, dtype={"recording_id": str})["recording_id"])
    suivant = 1 + max((int(f.stem.split("_")[1]) for f in lots), default=-1)
    return ids, suivant


# --- Boucle --------------------------------------------------------------------------------------


@dataclass
class Audio:
    rid: str
    rang: int
    fenetres: list[tuple[float, float]] = field(default_factory=list)
    x: np.ndarray | None = None
    erreur: str = ""


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument(
        "--detecteur",
        default="Blanci",
        help="détecteur du template : nom d'un dossier de detecteurs/, ou chemin de son dossier "
        "(défaut : Blanci)",
    )
    p.add_argument("--config", type=Path, help="fichier local (défaut : celui du détecteur)")
    p.add_argument("--onnx", type=Path, help="perch_v2_no_dft.onnx (défaut : paths.weights)")
    p.add_argument(
        "--cache", type=Path, help="défaut : <paths.weights>/.cache/perch_v2_logits (S115)"
    )
    p.add_argument("--sortie", type=Path, help="défaut : <paths.logits>/<stock> du détecteur")
    p.add_argument("--journal", type=Path, help="défaut : rapports/ (Blanci), sinon <reports>")
    p.add_argument(
        "--appareil",
        choices=["auto", "ort-cpu", "ov-cpu", "ov-gpu"],
        default="auto",
        help="auto : ov-gpu (Iris Xe) s'il est vu, sinon ort-cpu (F64)",
    )
    p.add_argument("--fils", type=int, default=4, help="fils de calcul du CPU")
    p.add_argument(
        "--pas", type=float, default=5.0, help="pas des fenêtres (multiple du pas du stock)"
    )
    p.add_argument("--stock", help="stock Perch (défaut : celui des réglages du détecteur)")
    nouveaux = p.add_mutually_exclusive_group()
    nouveaux.add_argument(
        "--etendre",
        dest="nouveaux",
        action="store_const",
        const="etendre",
        help="enregistrements entrés au stock depuis le premier passage : à la fin de l'ordre",
    )
    nouveaux.add_argument(
        "--sans-nouveaux",
        dest="nouveaux",
        action="store_const",
        const="ignorer",
        help="les laisser de côté (l'échantillon d'avant seulement)",
    )
    p.add_argument("--graine", type=int, default=20261203)
    p.add_argument("--lot", type=int, default=200, help="enregistrements par fichier Parquet")
    p.add_argument("--limite", type=int, help="s'arrêter après n enregistrements (essai)")
    p.add_argument(
        "--verifier",
        action="store_true",
        help="comparer la tête refaite à la sortie label du graphe complet",
    )
    a = p.parse_args()
    from kit.core import detecteurs

    try:
        dossier = detecteurs.detector_dir(a.detecteur)
    except detecteurs.DetecteurInconnu as erreur:
        raise SystemExit(str(erreur)) from erreur
    # Les cibles sont lues à l'import de `kit.inputs.labels` : celles de ce détecteur.
    os.environ[detecteurs.ENV_VAR] = str(dossier)
    cfg = load_config(a.config, dossier)
    blanci = cfg["detecteur"]["nom"] == "Blanci"
    db = config_path(cfg, "db")
    encodeur = a.stock or stock_du_detecteur(cfg, db)  # S116 : le stock des réglages
    if a.sortie is None:  # B20 : paths.logits du détecteur (Blanci : data/logits du dépôt)
        a.sortie = config_path(cfg, "logits") / encodeur
    if a.journal is None:
        journaux = REPO / "rapports" if blanci else config_path(cfg, "reports")
        a.journal = journaux / "logits_perch_v2.log"
    fenetre_s, pas_stock_s = grille_du_stock(db, encodeur)
    verifier_pas(a.pas, fenetre_s, pas_stock_s)

    a.journal.parent.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
        handlers=[
            logging.StreamHandler(sys.stdout),
            logging.FileHandler(a.journal, encoding="utf-8"),
        ],
    )
    classes = classes_du_dossier(a.sortie, classes_a_calculer(dossier))
    noms = [c for groupe in classes.values() for c in groupe]
    if "cibles" in classes:
        log.info("classes des cibles ajoutées (cibles.yaml) : %s", ", ".join(classes["cibles"]))
    onnx_path = a.onnx or weights_dir(cfg) / "bacpipe/perch_v2/perch_v2_no_dft.onnx"
    sha256 = empreinte(onnx_path)
    # S110 : un dossier commencé ne se complète qu'aux mêmes réglages
    # B20 : et à la même base (deux détecteurs ne complètent pas le même dossier)
    verifier_manifeste(
        a.sortie,
        {"encodeur": encodeur, "pas_s": a.pas, "sha256_modele": sha256, "base": base_de(db)},
    )
    cache = a.cache or weights_dir(cfg) / ".cache" / "perch_v2_logits"
    cache = cache_du_modele(cache, onnx_path, sha256)  # S115 : propre à ce graphe
    coupe, tete = preparer_modele(onnx_path, cache, noms)
    infer, a.appareil = session(coupe, a.appareil, a.fils, cache)  # F64 : appareil utilisé

    a.sortie.mkdir(parents=True, exist_ok=True)
    recs = lire_base(db, encodeur).set_index("recording_id")
    ordre = ordre_fige(a.sortie, recs.index.to_series(), a.graine, a.nouveaux)
    manifeste = a.sortie / "manifeste.json"
    if not manifeste.exists():
        manifeste.write_text(
            json.dumps(
                {
                    "encodeur": encodeur,
                    "base": base_de(db),
                    "modele": onnx_path.name,
                    "sha256_modele": sha256,
                    "classes": classes,
                    "fenetre_s": fenetre_s,
                    "pas_stock_s": pas_stock_s,
                    "pas_s": a.pas,
                    "graine": a.graine,
                    "n_enregistrements": len(ordre),
                    "debut": time.strftime("%Y-%m-%d %H:%M"),
                },
                ensure_ascii=False,
                indent=1,
            ),
            encoding="utf-8",
        )
    deja, n_lot = fait(a.sortie)
    a_faire = ordre[~ordre["recording_id"].isin(deja) & ordre["recording_id"].isin(recs.index)]
    if a.limite:
        a_faire = a_faire.head(a.limite)
    log.info(
        "%d enregistrements au total, %d faits, %d à faire ; %s, %d fils, pas %.1f s",
        len(ordre),
        len(deja),
        len(a_faire),
        a.appareil,
        a.fils,
        a.pas,
    )

    raw = config_path(cfg, "raw")
    renamed = (cfg.get("audio") or {}).get("renamed") or {}
    racines = [raw, *(d for d in mounted_disks() if d != raw)]

    def trouver(chemin: str) -> Path | None:
        for racine in racines:
            for nom in variants(chemin, renamed):
                if (racine / nom).is_file():
                    racines.insert(0, racines.pop(racines.index(racine)))
                    return racine / nom
        return None

    def preparer(ligne) -> Audio:
        rid, rang = ligne.recording_id, int(ligne.rang)
        rec = recs.loc[rid]
        chemin = trouver(rec["path"])
        if chemin is None:
            return Audio(rid, rang, erreur="introuvable")
        try:
            canal = int(rec["channel"]) if str(rec["channel"]).isdigit() else rec["channel"]
            wav, sr = load_audio(chemin, canal)
            wav = resample(wav, sr, SR)
        except Exception as e:  # noqa: BLE001 - fichier illisible : non-réponse notée
            return Audio(rid, rang, erreur=f"illisible : {type(e).__name__}: {e}"[:300])
        w = fenetres(len(wav) / SR, a.pas, fenetre_s, pas_stock_s)
        return Audio(rid, rang, w, cut_windows(wav, SR, w))

    from kit.core.ahead import ahead

    tampon: list[pd.DataFrame] = []
    debut, n_fen, n_fait = time.perf_counter(), 0, 0

    def ecrire() -> None:
        nonlocal n_lot
        if not tampon:
            return
        f = a.sortie / f"lot_{n_lot:05d}.parquet"
        tmp = f.with_suffix(".tmp")
        pd.concat(tampon, ignore_index=True).to_parquet(tmp, index=False)
        tmp.replace(f)
        n_lot += 1
        tampon.clear()

    lignes = a_faire.itertuples(index=False)
    for _, audio in ahead(lignes, preparer, ahead=3, workers=2):
        if audio.erreur == "introuvable":
            ecrire()
            raise SystemExit(
                f"{audio.rid} ({recs.loc[audio.rid, 'path']}) introuvable : disque "
                "débranché ? Arrêt, pour garder l'échantillon sans trou."
            )
        if audio.erreur:
            log.warning("%s %s", audio.rid, audio.erreur)
            pd.DataFrame(
                [{"recording_id": audio.rid, "rang": audio.rang, "erreur": audio.erreur}]
            ).to_csv(
                a.sortie / "echecs.csv",
                mode="a",
                index=False,
                header=not (a.sortie / "echecs.csv").exists(),
            )
            continue
        sp = infer(audio.x)
        logits = tete(sp)
        if a.verifier and n_fait == 0:
            import onnxruntime as ort

            plein = ort.InferenceSession(str(onnx_path), providers=["CPUExecutionProvider"])
            labels = [x.strip() for x in open(onnx_path.with_name("labels.txt"), encoding="utf-8")]
            ref = plein.run(["label"], {"inputs": audio.x[:8]})[0][
                :, [labels.index(n) for n in noms]
            ]
            log.info(
                "vérification : écart max tête refaite / label = %.2e",
                float(np.abs(ref - logits[:8]).max()),
            )
            del plein
        offs = np.array([o for o, _ in audio.fenetres], dtype=np.float32)
        df = pd.DataFrame(
            {
                "recording_id": audio.rid,
                "rang": np.int32(audio.rang),
                "window_id": [window_id_for(audio.rid, o, d) for o, d in audio.fenetres],
                "offset_s": offs,
            }
        )
        df = pd.concat([df, pd.DataFrame(logits.astype(np.float32), columns=noms)], axis=1)
        tampon.append(df)
        n_fen += len(df)
        n_fait += 1
        if n_fait % a.lot == 0:
            ecrire()
        if n_fait % 100 == 0 or n_fait == len(a_faire):
            dt = time.perf_counter() - debut
            reste = (len(a_faire) - n_fait) * dt / n_fait
            log.info(
                "%d/%d enregistrements (%.1f %% du corpus), %.1f fenêtres/s, reste %s",
                n_fait,
                len(a_faire),
                100 * (len(deja) + n_fait) / len(ordre),
                n_fen / dt,
                _duree(reste),
            )
    ecrire()
    log.info("fin : %d enregistrements, %d fenêtres", n_fait, n_fen)


def _duree(s: float) -> str:
    h = math.floor(s / 3600)
    return f"{h // 24} j {h % 24} h" if h >= 24 else f"{h} h {math.floor(s % 3600 / 60):02d}"


if __name__ == "__main__":
    os.environ.setdefault("OMP_NUM_THREADS", "4")
    main()
