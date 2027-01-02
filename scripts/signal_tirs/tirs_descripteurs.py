"""Étape 1 de l'étude « signal des tirs » : huit descripteurs et sept raccourcis par fichier.

    uv run --no-sync python scripts/signal_tirs/tirs_descripteurs.py

Protocole : PROTOCOLE.md, écrit avant tout résultat. Lit la base, l'audio et les stocks de Gunshot
en lecture seule. Durée : environ 23 minutes le 01/01/2027, sur une machine chargée à 100 %.
Reprise : un fichier écrit par jeu, un jeu déjà rangé n'est pas relu.

Sorties (rapports/swarm-janvier/signal-tirs/, non versionné) : `fichiers.parquet` (vérité, jeu,
point), `descripteurs_<jeu>.parquet`, `templates.csv` (les tirs pris comme templates).
"""

from __future__ import annotations

import os
import sqlite3
import sys
import time
from pathlib import Path

for _fil in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_fil, "2")

ROOT = Path(__file__).resolve().parents[2]
DETECTEUR = ROOT / "detecteurs" / "Gunshot"
for _chemin in (ROOT, ROOT / "scripts" / "tirs_pluie_kwata"):
    sys.path.insert(0, str(_chemin))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from scipy.signal import butter, sosfilt, spectrogram  # noqa: E402

SORTIE = ROOT / "rapports" / "swarm-janvier" / "signal-tirs"
GRAINE = 20270101
SR, BLOC = 8_000, 40  # blocs de 5 ms
BANDE, AIGUS = (50.0, 2000.0), (2000.0, 3500.0)
PLANCHER = (2.0**-15) ** 2 / 12  # bruit de quantification d'un fichier 16 bits
JEUX = ("albufera", "belize", "savane", "vietnam")
DUREE_FIXE = {"vietnam": 3.0}
TEMPLATES_PAR_JEU = 3
AVANT, TRAMES = 5, 40  # template : 50 ms avant le moment fort, 400 ms en tout (trames de 10 ms)
SIMPLES = ("energie", "rapport_fond", "attaque", "double_fenetre", "decroissance", "queue", "grave")
DESCRIPTEURS = (*SIMPLES, "filtre_adapte")
RACCOURCIS = ("duree", "fond", "nuls", "satures", "continu", "aigus", "place")
ENCODEUR = "perch_v2-bacpipe1.3.5"


# --- Descripteurs ---------------------------------------------------------------------------------


def db(x: np.ndarray | float) -> np.ndarray:
    return 10 * np.log10(np.maximum(x, PLANCHER))


def filtrer(x: np.ndarray, bande: tuple[float, float]) -> np.ndarray:
    """Passe-bande causal : un filtre aller-retour étalerait l'attaque avant le tir."""
    return sosfilt(butter(4, bande, "bandpass", fs=SR, output="sos"), x)


def blocs(x: np.ndarray) -> np.ndarray:
    """Énergie moyenne par bloc de 5 ms (le reste final, plus court, est laissé)."""
    n = len(x) // BLOC
    return (x[: n * BLOC].reshape(n, BLOC) ** 2).mean(axis=1)


def moyenne_avant(e: np.ndarray, n: int, mini: int) -> np.ndarray:
    """Moyenne des `n` blocs qui précèdent chaque bloc (au moins `mini`, sinon NaN)."""
    cumul = np.concatenate([[0.0], np.cumsum(e)])
    fin = np.arange(len(e))
    debut = np.maximum(0, fin - n)
    with np.errstate(invalid="ignore", divide="ignore"):
        m = (cumul[fin] - cumul[debut]) / (fin - debut)
    return np.where(fin - debut >= mini, m, np.nan)


def moment_fort(e: np.ndarray) -> int:
    """Premier bloc des 20 ms les plus fortes."""
    return int(np.convolve(e, np.ones(4), "valid").argmax())


def decrire(x: np.ndarray) -> dict[str, float]:
    """Les sept descripteurs simples d'un son à 8 kHz."""
    x = np.asarray(x, dtype=np.float64)
    x = x - x.mean()
    e = blocs(filtrer(x, BANDE))
    court = np.convolve(e, np.ones(4) / 4, "valid")  # 20 ms à partir de chaque bloc
    i = moment_fort(e)
    fond, pic = float(db(np.median(e))), float(db(court[i]))
    dix = db(np.convolve(e, np.ones(2) / 2, "valid"))  # 10 ms
    long = moyenne_avant(e, 100, 20)[: len(court)]  # 500 ms avant, au moins 100
    rapport = db(court) - db(np.where(np.isnan(long), np.inf, long))
    plus_tard = e[i + 40 : i + 60]
    apres = e[i + 10 : i + 40]
    if not len(plus_tard):
        plus_tard = e[-10:]
    if not len(apres):
        apres = e[-10:]
    ici = slice(i * BLOC, (i + 20) * BLOC)
    aigus = filtrer(x, AIGUS)[ici]
    return {
        "energie": pic,
        "rapport_fond": pic - fond,
        "attaque": float((dix[2:] - dix[:-2]).max()),
        "double_fenetre": float(rapport.max()),
        "decroissance": pic - float(db(plus_tard.mean())),
        "queue": float(db(apres.mean())) - fond,
        "grave": float(db(e[i : i + 20].mean()) - db((aigus**2).mean())),
    }


def raccourcis(x: np.ndarray, sr: int) -> dict[str, float]:
    """Propriétés du fichier d'origine qui ne disent rien d'un tir."""
    x = np.asarray(x, dtype=np.float64)
    centre = x - x.mean()
    n = max(1, round(0.005 * sr))
    e = (centre[: len(x) // n * n].reshape(-1, n) ** 2).mean(axis=1)
    spectre = np.abs(np.fft.rfft(centre)) ** 2
    haut = np.fft.rfftfreq(len(x), 1 / sr) > 4000
    maxi = np.abs(x).max()
    return {
        "duree": len(x) / sr,
        "fond": float(db(np.median(e))),
        "nuls": float((x == 0).mean()),
        "satures": float((np.abs(x) >= maxi).mean()) if maxi > 0 else 1.0,
        "continu": float(abs(x.mean())),
        "aigus": float(spectre[haut].sum() / max(spectre.sum(), 1e-30)),
        "place": moment_fort(e) / len(e),
    }


# --- Filtre adapté --------------------------------------------------------------------------------


def image(x: np.ndarray) -> np.ndarray:
    """Spectrogramme en dB (trames de 10 ms, fréquences de la bande), à 8 kHz."""
    f, _, p = spectrogram(np.asarray(x, float) - np.mean(x), fs=SR, nperseg=256, noverlap=256 - 80)
    return db(p[(f >= BANDE[0]) & (f <= BANDE[1])] * (SR / 256)).T


def normer(a: np.ndarray) -> np.ndarray:
    a = a - a.mean(axis=-1, keepdims=True)
    return a / np.maximum(np.linalg.norm(a, axis=-1, keepdims=True), 1e-9)


def template(x: np.ndarray) -> np.ndarray:
    """Morceau de 400 ms du spectrogramme autour du moment fort, centré et normé."""
    s = image(x)
    e = blocs(filtrer(np.asarray(x, float) - np.mean(x), BANDE))
    debut = int(np.clip(moment_fort(e) // 2 - AVANT, 0, len(s) - TRAMES))
    return normer(s[debut : debut + TRAMES].ravel())


def correlations(x: np.ndarray, templates: np.ndarray) -> np.ndarray:
    """Plus forte corrélation de chaque template avec le son, sur tous les décalages."""
    s = image(x).astype(np.float32)
    vues = np.lib.stride_tricks.sliding_window_view(s, TRAMES, axis=0).transpose(0, 2, 1)
    return (normer(vues.reshape(len(vues), -1)) @ templates.T.astype(np.float32)).max(axis=0)


def filtre_adapte(t: pd.DataFrame, jeux_appris: list[str]) -> np.ndarray:
    """Moyenne, sur `jeux_appris`, de la meilleure corrélation avec les templates du jeu ; le jeu
    du fichier lui-même est laissé de côté."""
    par_jeu = np.column_stack([
        np.where(
            t["jeu"] == j, np.nan,
            t[[f"corr_{j}_{k}" for k in range(TEMPLATES_PAR_JEU)]].max(axis=1),
        )
        for j in jeux_appris
    ])  # fmt: skip
    return np.nanmean(par_jeu, axis=1)


# --- Lecture --------------------------------------------------------------------------------------


def configuration():
    """(réglages, chemins) de Gunshot. À appeler avant tout autre import de `kit` : les cibles se
    lisent à l'import. Posé ici et non en tête de module, pour ne rien changer aux autres tests."""
    os.environ["KIT_DETECTEUR"] = str(DETECTEUR)
    from kit.core.config import config_path, load_config

    cfg = load_config(None, DETECTEUR)
    return cfg, {k: Path(config_path(cfg, k)) for k in ("db", "raw", "embeddings", "logits")}


def connecter(base: Path) -> sqlite3.Connection:
    con = sqlite3.connect(f"file:{base.as_posix()}?mode=ro", uri=True, timeout=60)
    con.row_factory = sqlite3.Row
    return con


def lire(chemin: Path, jeu: str) -> tuple[np.ndarray, np.ndarray, int]:
    """(son d'origine, son à durée fixe, fréquence). Un tir trop long est recoupé par la règle de
    `preparer_jeux.py` (`--duree-fixe`), la graine étant le nom du fichier."""
    from preparer_jeux import debut_recoupe

    from kit.core.audio import load_audio

    x, sr = load_audio(chemin)
    duree = DUREE_FIXE.get(jeu)
    if duree is None or len(x) <= round(duree * sr):
        return x, x, sr
    d = debut_recoupe(x[:, None], sr, duree, chemin.name)
    return x, x[d : d + round(duree * sr)], sr


def tirs_de_savane(f: pd.DataFrame) -> pd.DataFrame:
    """Arme, distance et seconde de début des extraits de tirs, lues dans le nom du fichier : le
    point et le site de la base ne donnent plus la distance une fois les séances corrigées."""
    noms = f.loc[(f["jeu"] == "savane") & (f["y"] == 1), "path"]
    out = noms.str.extract(
        r"savane-(?P<arme>.+?)-?(?P<distance>\d+)m-.*from-(?P<debut>\d+)s-to-\d+s\.wav$"
    )
    if out.isna().any(axis=None):
        raise ValueError("savane : nom de fichier sans arme, distance ou seconde")
    return out.astype({"distance": int, "debut": int})


def par_seance(f: pd.DataFrame) -> pd.Series:
    """Les points, ceux de savane étant réunis par séance de tir (10 et 50 m ; 150 et 350 m) ou par
    date d'orage : deux séances et trois dates, d'après les noms de fichiers."""
    out = f["point"].copy()
    tirs = tirs_de_savane(f)
    out.loc[tirs.index] = np.where(tirs["distance"] < 100, "savane/tirs-pres", "savane/tirs-loin")
    orages = f.loc[(f["jeu"] == "savane") & (f["y"] == 0), "path"]
    jours = orages.str.extract(r"(\d+)oct")[0]
    if jours.isna().any():
        raise ValueError("savane : orage sans date dans le nom de fichier")
    out.loc[orages.index] = "savane/orage-" + jours + "oct"
    return out


def fichiers_ranges() -> pd.DataFrame:
    """`fichiers.parquet`, points de savane par séance même si la table date d'avant la règle."""
    f = pd.read_parquet(SORTIE / "fichiers.parquet")
    return f.assign(point=par_seance(f))


def fichiers(con: sqlite3.Connection, cfg: dict) -> pd.DataFrame:
    """Une ligne par fichier jugé : vérité, jeu, point, chemin ; ceux du benchmark du kit."""
    from kit.evaluation.head_benchmark import benchmark_data

    d, _, _ = benchmark_data(con, cfg, ENCODEUR, target="coup_de_feu")
    f = d.groupby("recording_id").agg(y=("y", "max"), point=("point", "first"))
    r = pd.read_sql_query(
        "SELECT recording_id, path, dataset AS jeu, site FROM recordings", con
    ).set_index("recording_id")
    f = f.join(r).sort_values("path").reset_index()
    return f.assign(point=par_seance(f))


def choisir_templates(f: pd.DataFrame) -> pd.DataFrame:
    """Trois tirs par jeu, au hasard (graine fixée), d'avance et sans regarder aucun score."""
    rng = np.random.default_rng(GRAINE)
    parts = []
    for j in JEUX:
        tirs = f[(f["jeu"] == j) & (f["y"] == 1)]
        parts.append(tirs.iloc[np.sort(rng.choice(len(tirs), TEMPLATES_PAR_JEU, replace=False))])
    return pd.concat(parts)


def ecrire(chemin: Path, t: pd.DataFrame) -> None:
    tmp = chemin.with_name(f"{chemin.name}.{os.getpid()}.tmp")
    t.to_parquet(tmp) if chemin.suffix == ".parquet" else t.to_csv(tmp, index=False)
    os.replace(tmp, chemin)


def main() -> None:
    from kit.core.audio import resample

    SORTIE.mkdir(parents=True, exist_ok=True)
    cfg, chemins = configuration()
    con = connecter(chemins["db"])
    f = fichiers(con, cfg)
    con.close()
    ecrire(SORTIE / "fichiers.parquet", f)
    choisis = choisir_templates(f)
    ecrire(SORTIE / "templates.csv", choisis[["recording_id", "jeu", "path"]])
    modeles = []
    for r in choisis.itertuples():
        _, x, sr = lire(chemins["raw"] / r.path, r.jeu)
        modeles.append(template(resample(x, sr, SR)))
    modeles = np.stack(modeles)
    noms = [f"corr_{j}_{k}" for j in JEUX for k in range(TEMPLATES_PAR_JEU)]
    for jeu in sys.argv[1:] or JEUX:
        sortie = SORTIE / f"descripteurs_{jeu}.parquet"
        if sortie.exists():
            continue
        lignes, debut = [], time.perf_counter()
        for r in f[f["jeu"] == jeu].itertuples():
            entier, x, sr = lire(chemins["raw"] / r.path, jeu)
            t0 = time.perf_counter()
            huit = resample(x, sr, SR)
            simples = decrire(huit)
            t1 = time.perf_counter()
            corr = dict(zip(noms, correlations(huit, modeles).tolist(), strict=True))
            bruts = raccourcis(x, sr) | {"duree": len(entier) / sr}
            lignes.append({"recording_id": r.recording_id, "calcul_s": t1 - t0}
                          | simples | corr | bruts)  # fmt: skip
        ecrire(sortie, pd.DataFrame(lignes))
        print(f"{jeu} : {len(lignes)} fichiers, {time.perf_counter() - debut:.0f} s", flush=True)


if __name__ == "__main__":
    main()
