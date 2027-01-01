"""Étape 1 de l'étude « pluie » : les quatre mesures de hardRain, réécrites, pour chaque fichier.

    uv run --no-sync python scripts/signal_pluie/pluie_mesures.py --source Rain
    (sources : Rain, Gunshot, Kwata, Blanci ; quelques minutes chacune, reprise par lots)

Protocole : PROTOCOLE.md, écrit avant tout résultat. Méthode de Metcalf et al. 2020 (Ecological
Indicators 109, 105793), d'après la publication et l'aide publique du paquet R : ni le paquet ni
son code n'ont été lus, les choix non vérifiés sont dits dans le protocole. Audio et bases en
lecture seule. Sorties dans rapports/swarm-janvier/signal-pluie/ (non versionné) :
`mesures_<source>.parquet`, une ligne par morceau de 15 secondes.
"""

from __future__ import annotations

import argparse
import io
import os
import sqlite3
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from pathlib import Path

for _fil in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_fil, "1")

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from scipy.fft import rfft  # noqa: E402
from scipy.signal import get_window  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
SORTIE = ROOT / "rapports" / "swarm-janvier" / "signal-pluie"
DETECTEURS = Path("F:/data/detecteurs")
BANDES = ((600.0, 1200.0), (4400.0, 5600.0))  # Metcalf et al. 2020
MORCEAU_S = 15.0  # durée des fichiers de hardRain
RESTE_S = 5.0  # un dernier morceau plus court est laissé, sauf s'il est seul
TRANCHE_S = 0.1  # constance dans le temps
QUATRE = ("psd1", "s2n1", "psd2", "s2n2")
PLANCHER = 1e-16  # densité d'un son muet, pleine échelle au carré par hertz (-160 dB)
LOT = 400
FILS = 3  # lectures en parallèle : le disque F: est lent à trouver un fichier


@lru_cache(maxsize=32)
def hann(n: int) -> np.ndarray:
    return get_window("hann", n)


def densite(x: np.ndarray, sr: int) -> tuple[np.ndarray, np.ndarray]:
    """(fréquences, densité spectrale de puissance) d'une seule fenêtre de Hann longue comme `x`.

    Unité : pleine échelle au carré par hertz ; la somme fois le pas vaut la variance de `x`."""
    x = np.asarray(x, dtype=np.float64)
    fenetre = hann(len(x))
    p = np.abs(rfft((x - x.mean()) * fenetre)) ** 2 / (sr * np.sum(fenetre**2))
    p[1:-1] *= 2
    return np.arange(len(p)) * (sr / len(x)), p


def moyenne_et_s2n(freqs: np.ndarray, p: np.ndarray, bande) -> tuple[float, float]:
    """(densité moyenne, moyenne / écart-type entre les fréquences) dans la bande ; (NaN, NaN) si
    l'enregistrement ne monte pas jusqu'au haut de la bande."""
    if freqs[-1] < bande[1]:
        return float("nan"), float("nan")
    b = p[(freqs >= bande[0]) & (freqs <= bande[1])]
    ecart = b.std(ddof=1)
    return float(b.mean()), float(b.mean() / ecart) if ecart > 0 else 0.0


def constances(x: np.ndarray, sr: int) -> list[float]:
    """Par bande : dixième centile de l'énergie par tranche de 0,1 s, rapporté à sa moyenne (dB).
    Proche de 0 pour un bruit continu, très négatif pour des sons brefs."""
    n = round(TRANCHE_S * sr)
    k = len(x) // n
    if k < 5:
        return [float("nan")] * len(BANDES)
    t = np.asarray(x[: k * n], dtype=np.float64).reshape(k, n)
    p = np.abs(rfft(t * hann(n), axis=1)) ** 2
    f = np.arange(p.shape[1]) * (sr / n)
    sortie = []
    for bas, haut in BANDES:
        if sr / 2 < haut:
            sortie.append(float("nan"))
            continue
        e = p[:, (f >= bas) & (f <= haut)].mean(axis=1) + 1e-20
        sortie.append(float(10 * np.log10(np.quantile(e, 0.1) / e.mean())))
    return sortie


def mesurer(x: np.ndarray, sr: int) -> dict[str, float]:
    """Les mesures d'un morceau. `psd1`, `psd2` en dB ; `s2n1`, `s2n2` sans unité ; `constance1`,
    `constance2` en dB ; et les raccourcis `niveau` (dB), `ecretage` (part), `coupure` (Hz sous
    laquelle se trouve 95 % de l'énergie)."""
    f, p = densite(x, sr)
    sortie = {}
    tenue = constances(x, sr)
    for i, bande in enumerate(BANDES, start=1):
        m, r = moyenne_et_s2n(f, p, bande)
        sortie[f"psd{i}"] = 10 * np.log10(max(m, PLANCHER)) if np.isfinite(m) else m
        sortie[f"s2n{i}"] = r
        sortie[f"constance{i}"] = tenue[i - 1]
    cumul = np.cumsum(p)
    sortie["niveau"] = float(10 * np.log10(max(np.mean(np.square(x)), 1e-16)))
    sortie["ecretage"] = float(np.mean(np.abs(x) >= 0.999))
    sortie["coupure"] = float(f[np.searchsorted(cumul, 0.95 * cumul[-1])]) if cumul[-1] else 0.0
    return sortie


def morceaux(n: int, sr: int) -> list[tuple[int, int]]:
    """Bornes des morceaux de 15 s d'un son de `n` échantillons."""
    pas = round(MORCEAU_S * sr)
    bornes = [(a, min(a + pas, n)) for a in range(0, n, pas)]
    return [b for b in bornes if b[1] - b[0] >= RESTE_S * sr] or bornes[:1]


# --- Listes de fichiers ---------------------------------------------------------------------------


def lire_base(nom: str) -> pd.DataFrame:
    """Fichiers et étiquettes d'un détecteur de jeux publics, base ouverte en lecture seule."""
    db = DETECTEURS / nom / "data" / "db" / "detecteur.sqlite"
    con = sqlite3.connect(f"file:{db.as_posix()}?mode=ro", uri=True)
    t = pd.read_sql_query(
        "SELECT r.recording_id, r.path, r.dataset AS jeu, r.site || '/' || r.mic_id AS point, "
        "group_concat(DISTINCT i.label) AS etiquette FROM recordings r JOIN spans USING "
        "(recording_id) JOIN intervals i USING (span_id) GROUP BY r.recording_id", con,
    )  # fmt: skip
    con.close()
    t["chemin"] = [str(DETECTEURS / nom / "audio" / p) for p in t["path"]]
    return t.drop(columns="path").assign(debut=0.0, fin=np.nan, piste=0)


def lire_blanci() -> pd.DataFrame:
    """Les 403 extraits de développement d'A. blanci (lot1, lot2), jamais test_v1. Positif :
    dernière version de l'écoute, intervalle encore valable, A. blanci sûr."""
    sys.path.insert(0, str(ROOT / "scripts" / "banc_blanci"))
    import banc_commun as C

    from kit.core.config import config_path, load_config
    from kit.core.locate import RecordingFinder, inventory_audio
    from kit.embedding.channels import recording_tracks, track_value

    cfg = load_config(detecteur="Blanci")
    f, _ = C.charger_dev(C.ENCODEURS[0])
    e = f.groupby("extrait_id")[["recording_id", "start_s", "end_s", "y_extrait"]].first()
    con = C.connecter(config_path(cfg, "db"))
    chemins = dict(con.execute("SELECT recording_id, path FROM recordings").fetchall())
    pistes = recording_tracks(con, cfg, set(e["recording_id"]))
    trouver = RecordingFinder(
        config_path(cfg, "raw"), cfg["audio"].get("renamed"), inventory_audio(con)
    )
    con.close()
    return pd.DataFrame({
        "recording_id": e.index, "jeu": "blanci", "point": "", "debut": e["start_s"].to_numpy(),
        "etiquette": np.where(e["y_extrait"] == 1, "blanci", "sans_blanci"),
        "chemin": [str(trouver(chemins[r])) for r in e["recording_id"]],
        "fin": e["end_s"].to_numpy(), "enregistrement": e["recording_id"].to_numpy(),
        "piste": [track_value(pistes[r]) for r in e["recording_id"]],
    })  # fmt: skip


def lire_son(chemin: str, debut: float, fin: float, piste) -> tuple[np.ndarray, int]:
    import soundfile as sf

    # Un court fichier est lu d'un bloc : deux fois moins d'attente du disque.
    source = io.BytesIO(Path(chemin).read_bytes()) if np.isnan(fin) else chemin
    with sf.SoundFile(source) as s:
        sr = s.samplerate
        s.seek(round(debut * sr))
        n = -1 if np.isnan(fin) else round((fin - debut) * sr)
        x = s.read(n, dtype="float32", always_2d=True)
    return (x.mean(axis=1) if piste == "mean" else x[:, int(piste)]), sr


def traiter(r: dict) -> list[dict]:
    """Une ligne par morceau d'un fichier."""
    x, sr = lire_son(r["chemin"], r["debut"], r["fin"], r["piste"])
    garde = {c: r[c] for c in ("recording_id", "jeu", "point", "etiquette", "enregistrement")
             if c in r} | {"fichier": Path(r["chemin"]).name, "sr": sr}  # fmt: skip
    return [
        garde | {"morceau": k, "debut_s": r["debut"] + b / sr} | mesurer(x[b:c], sr)
        for k, (b, c) in enumerate(morceaux(len(x), sr))
    ]


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--source", required=True, choices=("Rain", "Gunshot", "Kwata", "Blanci"))
    p.add_argument("--limite", type=int, help="seulement les premiers fichiers (essai)")
    a = p.parse_args(argv)
    fichiers = lire_blanci() if a.source == "Blanci" else lire_base(a.source)
    fichiers = fichiers.sort_values("chemin").reset_index(drop=True)
    if a.limite:
        fichiers = fichiers.head(a.limite)
    lots = SORTIE / f"lots_{a.source}"
    lots.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    for i in range(0, len(fichiers), LOT):
        cible = lots / f"lot_{i:06d}{'_essai' if a.limite else ''}.parquet"
        if cible.exists():
            continue
        with ThreadPoolExecutor(FILS) as fils:
            parts = list(fils.map(traiter, fichiers.iloc[i : i + LOT].to_dict("records")))
        lignes = [ligne for part in parts for ligne in part]
        pd.DataFrame(lignes).to_parquet(cible.with_suffix(".tmp"), index=False)
        os.replace(cible.with_suffix(".tmp"), cible)
        print(f"{i + LOT}/{len(fichiers)}  {time.time() - t0:.0f} s", flush=True)
    if not a.limite:
        t = pd.concat([pd.read_parquet(c) for c in sorted(lots.glob("lot_*[0-9].parquet"))])
        t.to_parquet(SORTIE / f"mesures_{a.source}.parquet", index=False)
        print(f"{a.source} : {t['recording_id'].nunique()} fichiers, {len(t)} morceaux")


if __name__ == "__main__":
    main()
