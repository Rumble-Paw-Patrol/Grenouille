"""Ce que partagent les scripts de l'étude « cible publique dans notre fond sonore » (PROTOCOLE.md).

Mesures de niveau, mélange, seuil à nombre fixé de fausses alarmes par heure, niveau de moitié.
Rien n'est lu ni écrit ici, sauf par `ecrire` et `session_perch`. Les sorties vont dans
`rapports/swarm-janvier/injection/`, jamais versionné : points d'écoute et dates y figurent.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

for _fil in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_fil, "2")

ROOT = Path(__file__).resolve().parents[2]
for _chemin in (ROOT, ROOT / "scripts" / "signal_tirs"):
    if str(_chemin) not in sys.path:
        sys.path.insert(0, str(_chemin))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import tirs_descripteurs as D  # noqa: E402
from scipy.signal import butter, sosfilt  # noqa: E402

SORTIE = ROOT / "rapports" / "swarm-janvier" / "injection"
GRAINE = 20270101
SR, FENETRE_S, CONTEXTE_S = 32_000, 5.0, 1.0
NIVEAUX = tuple(range(-10, 31, 5))  # dB au-dessus du fond
JEUX_TIRS = ("belize", "savane", "vietnam")
JEUX_KWATA = ("inaturalist", "tierstimmenarchiv")
BANDE_CRI = (300.0, 5300.0)
TIR = "Gunshot_and_gunfire"
ATELES = [
    "Ateles paniscus",
    "Ateles belzebuth",
    "Ateles chamek",
    "Ateles fusciceps",
    "Ateles geoffroyi",
    "Ateles marginatus",
]
ENCODEUR = "perch_v2-bacpipe1.3.5"


def ecrire(chemin: Path, t: pd.DataFrame | dict) -> None:
    """Écriture par un fichier provisoire : un arrêt ne laisse jamais un résultat à moitié."""
    chemin.parent.mkdir(parents=True, exist_ok=True)
    tmp = chemin.with_name(f"{chemin.stem}.{os.getpid()}.tmp{chemin.suffix}")
    if isinstance(t, dict):
        np.savez(tmp, **t)
    elif chemin.suffix == ".parquet":
        t.to_parquet(tmp)
    else:
        t.to_csv(tmp, index=False)
    os.replace(tmp, chemin)


# --- Niveaux --------------------------------------------------------------------------------------


def energie_par_bloc(
    x: np.ndarray, sr: int, bande: tuple[float, float], bloc_s: float
) -> np.ndarray:
    """Énergie moyenne de la bande par bloc ; filtre causal, comme dans `signal_tirs`."""
    x = np.asarray(x, dtype=np.float64)
    sos = butter(4, [bande[0], min(bande[1], 0.45 * sr)], "bandpass", fs=sr, output="sos")
    n = round(bloc_s * sr)
    y = sosfilt(sos, x - x.mean())
    return (y[: len(y) // n * n].reshape(-1, n) ** 2).mean(axis=1)


def plus_fort(e: np.ndarray, n: int) -> tuple[int, float]:
    """(premier bloc, énergie moyenne) des `n` blocs consécutifs les plus forts."""
    m = np.convolve(e, np.ones(n) / n, "valid")
    i = int(m.argmax())
    return i, float(m[i])


def mesure(cible: str) -> tuple[tuple[float, float], float, int]:
    """(bande, durée d'un bloc, nombre de blocs du moment fort) : 20 ms pour un tir, 500 ms pour un
    cri."""
    return (D.BANDE, 0.005, 4) if cible == "tir" else (BANDE_CRI, 0.05, 10)


def energie_cible(x: np.ndarray, sr: int, cible: str) -> float:
    bande, bloc, n = mesure(cible)
    from kit.core.audio import resample

    if cible == "tir":  # à 8 kHz, comme les descripteurs et le fond
        x, sr = resample(x, sr, D.SR), D.SR
    return plus_fort(energie_par_bloc(x, sr, bande, bloc), n)[1]


def energie_fond(x: np.ndarray, sr: int, cible: str) -> float:
    """Énergie médiane des blocs du fond."""
    bande, bloc, _ = mesure(cible)
    from kit.core.audio import resample

    if cible == "tir":
        x, sr = resample(x, sr, D.SR), D.SR
    return float(np.median(energie_par_bloc(x, sr, bande, bloc)))


def double_fenetre(x8: np.ndarray) -> np.ndarray:
    """Par bloc de 5 ms d'un son à 8 kHz : 20 ms contre les 500 ms d'avant, en dB (même calcul que
    `tirs_descripteurs.decrire`) ; −inf là où moins de 100 ms précèdent."""
    x8 = np.asarray(x8, dtype=np.float64)
    e = D.blocs(D.filtrer(x8 - x8.mean(), D.BANDE))
    court = np.convolve(e, np.ones(4) / 4, "valid")
    long = D.moyenne_avant(e, 100, 20)[: len(court)]
    r = D.db(court) - D.db(np.where(np.isnan(long), np.inf, long))
    return np.where(np.isnan(long), -np.inf, r)


# --- Heure et soleil ------------------------------------------------------------------------------


def instant(chemins: pd.Series) -> pd.Series:
    """Date et heure locales du début de l'enregistrement, lues dans le nom du fichier."""
    e = chemins.str.extract(r"(\d{8})_(\d{6})")
    return pd.to_datetime(e[0] + e[1], format="%Y%m%d%H%M%S")


def hauteur_soleil(t: pd.Series, latitude: float = 4.9, longitude: float = -52.3) -> np.ndarray:
    """Hauteur du centre du soleil (degrés), formule approchée de la NOAA (développement de
    Spencer), sans réfraction ; heure locale UTC−3. Par défaut, la ville de Cayenne : d'un bout à
    l'autre de la côte, le résultat change de moins de 2 degrés. Sous −6°, le crépuscule civil est
    fini."""
    u = pd.DatetimeIndex(t) + pd.Timedelta(hours=3)
    minutes = u.hour * 60 + u.minute + u.second / 60
    a = (2 * np.pi / 365 * (u.dayofyear - 1 + (minutes / 60 - 12) / 24)).to_numpy()
    c, s = np.cos, np.sin
    equation = 229.18 * (
        0.000075 + 0.001868 * c(a) - 0.032077 * s(a) - 0.014615 * c(2 * a) - 0.040849 * s(2 * a)
    )
    declinaison = (
        0.006918
        - 0.399912 * c(a)
        + 0.070257 * s(a)
        - 0.006758 * c(2 * a)
        + 0.000907 * s(2 * a)
        - 0.002697 * c(3 * a)
        + 0.00148 * s(3 * a)
    )
    angle = np.radians((minutes.to_numpy() + equation + 4 * longitude) / 4 - 180)
    la = np.radians(latitude)
    return np.degrees(
        np.arcsin(s(la) * s(declinaison) + c(la) * c(declinaison) * c(angle)),
    )


# --- Mélange --------------------------------------------------------------------------------------


def fondus(x: np.ndarray, sr: int, entree_s: float, sortie_s: float) -> np.ndarray:
    x = np.array(x, dtype=np.float32)
    a, b = round(entree_s * sr), round(sortie_s * sr)
    x[:a] *= np.sin(np.linspace(0, np.pi / 2, a)) ** 2
    x[len(x) - b :] *= np.cos(np.linspace(0, np.pi / 2, b)) ** 2
    return x


def gain_pour(niveau_db: float, e_cible: float, e_fond: float) -> float:
    """Facteur d'amplitude qui met la cible `niveau_db` au-dessus du fond."""
    return float(10 ** (niveau_db / 20) * np.sqrt(max(e_fond, D.PLANCHER) / e_cible))


def melanger(fond: np.ndarray, cible: np.ndarray, gain: float, debut: int) -> tuple:
    """(fond + gain × cible à partir de `debut`, mélange borné à ±1 ?). Ce qui dépasse la fin du
    fond est perdu."""
    y = np.array(fond, dtype=np.float32)
    a, b = max(debut, 0), min(debut + len(cible), len(y))
    y[a:b] += gain * cible[a - debut : b - debut]
    return np.clip(y, -1, 1), bool(np.abs(y).max() > 1)


def attribuer(unites: pd.Series, n: int, rng: np.random.Generator) -> np.ndarray:
    """Positions de `n` cibles : toutes les unités (points, séances) passent avant qu'une serve une
    fois de plus ; dans une unité, une cible au hasard, sans reprise tant qu'il en reste."""
    unites = pd.Series(np.asarray(unites))
    piles = {u: list(rng.permutation(g)) for u, g in unites.groupby(unites).indices.items()}
    reste, out = {u: list(p) for u, p in piles.items()}, []
    while len(out) < n:
        for u in rng.permutation(np.array(sorted(piles), dtype=object)):
            reste[u] = reste[u] or list(piles[u])
            out.append(int(reste[u].pop()))
    return np.array(out[:n])


# --- Seuil et niveau de moitié --------------------------------------------------------------------


def seuils(s: np.ndarray, par_heure: float, W: np.ndarray) -> np.ndarray:
    """Pour chaque ligne de poids (un tirage avec remise), plus petit score du fond qu'au plus
    `par_heure` fenêtres de 5 s par heure dépassent strictement."""
    s, W = np.asarray(s, dtype=float), np.atleast_2d(W)
    permis = par_heure * W.sum(axis=1) * FENETRE_S / 3600
    ordre = np.argsort(-s, kind="stable")
    haut = min(len(s), 50 + int(20 * permis.max()))  # les plus hauts scores suffisent
    while True:
        k = (np.cumsum(W[:, ordre[:haut]], axis=1) <= permis[:, None] + 1e-9).sum(axis=1)
        if haut == len(s) or k.max() < haut:  # s[k] ferait dépasser
            return s[ordre][np.minimum(k, len(s) - 1)]
        haut = len(s)


def seuil(s: np.ndarray, par_heure: float) -> float:
    return float(seuils(s, par_heure, np.ones(len(s)))[0])


def niveau_atteint(part: np.ndarray, cible: float = 0.5, niveaux=NIVEAUX) -> float:
    """Premier niveau où la part retrouvée atteint `cible`, interpolé ; −inf si elle l'atteint dès
    le plus bas niveau essayé, +inf si jamais."""
    part = np.asarray(part, dtype=float)
    ok = np.flatnonzero(part >= cible)
    if not len(ok):
        return np.inf
    i = ok[0]
    if i == 0:
        return -np.inf if part[0] > cible else float(niveaux[0])
    a, b = part[i - 1], part[i]
    return float(niveaux[i - 1] + (niveaux[i] - niveaux[i - 1]) * (cible - a) / (b - a))


# --- Perch ----------------------------------------------------------------------------------------


def session_perch(fils: int = 3):
    """lot (n, 160 000) à 32 kHz -> (embeddings, sorties « coup de feu » et six *Ateles*). Graphe
    coupé déjà préparé par l'encodage, tête à prototypes lue une fois et gardée dans SORTIE."""
    import onnxruntime as ort

    from kit.core.config import load_config, weights_dir
    from scripts.encodage.logits_perch_v2 import INIT_BIAIS, INIT_POIDS, INIT_PROTOS, N_PROTOS, Tete

    poids = weights_dir(load_config(detecteur="Blanci")) / "bacpipe"
    noms, npz = [TIR, *ATELES], SORTIE / "tete_perch.npz"
    if not npz.exists():
        import onnx
        from onnx import numpy_helper

        source = poids / "perch_v2" / "perch_v2_no_dft.onnx"
        classes = source.with_name("labels.txt").read_text(encoding="utf-8").split("\n")
        idx = [[c.strip() for c in classes].index(n) for n in noms]
        inits = {i.name: i for i in onnx.load(str(source)).graph.initializer}
        cols = [c * N_PROTOS + k for c in idx for k in range(N_PROTOS)]
        ecrire(
            npz,
            {
                "protos": numpy_helper.to_array(inits[INIT_PROTOS])[:, cols],
                "poids": numpy_helper.to_array(inits[INIT_POIDS])[0][idx],
                "biais": numpy_helper.to_array(inits[INIT_BIAIS])[0][idx],
            },
        )
    z = np.load(npz)
    tete = Tete(noms, np.ascontiguousarray(z["protos"]), z["poids"], z["biais"])
    options = ort.SessionOptions()
    options.intra_op_num_threads = fils
    graphe = next(
        (poids / ".cache" / "pruned").glob("perch_v2_no_dft-embedding+spatial_embedding-*.onnx")
    )
    s = ort.InferenceSession(str(graphe), options, providers=["CPUExecutionProvider"])

    def encoder(x: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        paires = [
            s.run(["embedding", "spatial_embedding"], {"inputs": x[i : i + 1]})
            for i in range(len(x))
        ]
        return (
            np.concatenate([e.reshape(1, -1) for e, _ in paires]),
            np.concatenate([tete(j) for _, j in paires]),
        )

    return encoder
