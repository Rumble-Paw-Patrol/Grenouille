"""Bruit de la forêt dans la bande de chant de chaque espèce, heure par heure.

    KIT_DETECTEUR=blanci python scripts/plan_suivi_grenouilles/bruit_terrain.py \
        --base <base.sqlite> --partition <partition_v1.csv> --audio <racine> --detail <dossier>

Lecture seule : aucun commentaire, étiquette ni score n'est lu, et seuls servent les points d'écoute
d'entraînement de la partition (ceux de test restent fermés). Un enregistrement par point et par
heure, tiré au hasard, dont on lit 20 s. Le détail par enregistrement reste dans `--detail`
(jamais versionné) ; `resultats/bruit_par_heure.csv` n'a ni lieu, ni date, ni numéro d'appareil.

Niveau : notice du Song Meter Mini 2, 94 dB SPL à 1 kHz donnent +12 dBFS (± 4 dB) au gain de 18 dB.
L'écart entre deux heures ou deux bandes est donc plus sûr que le niveau lui-même.
"""

from __future__ import annotations

import argparse
import json
import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd
import soundfile as sf

ICI = Path(__file__).resolve().parent
BANDES = {"espedeus": (2550, 2950), "dewynteri": (3250, 3800), "degranvillei": (3350, 3900),
          "surinamensis": (4450, 5450)}  # fmt: skip
DBFS_VERS_SPL = 94.0 - 12.0
GAIN = 18
NFFT = 4096


def niveaux_bande(x: np.ndarray, sr: int, bandes: dict = BANDES) -> dict[str, float]:
    """Niveau médian (sur des tranches de NFFT points) de chaque bande, en dBFS : une sinusoïde
    de pleine échelle vaut 0."""
    n = len(x) // NFFT
    if n == 0:
        raise ValueError(f"extrait trop court : {len(x)} points, il en faut {NFFT}")
    fenetre = np.hanning(NFFT)
    t = np.asarray(x[: n * NFFT], dtype=np.float64).reshape(n, NFFT)
    p = np.abs(np.fft.rfft(t * fenetre, axis=1)) ** 2
    p *= 2 / (NFFT * (fenetre**2).sum())  # somme sur la bande = carré moyen du signal
    f = np.fft.rfftfreq(NFFT, 1 / sr)
    out = {}
    for nom, (bas, haut) in bandes.items():
        ms = p[:, (f >= bas) & (f <= haut)].sum(axis=1)
        out[nom] = float(10 * np.log10(2 * np.median(ms) + 1e-20))
    return out


def canal_au_gain(reglages: str, gain: int = GAIN) -> int | None:
    """Numéro du canal enregistré au gain voulu, d'après l'en-tête du Song Meter."""
    try:
        gains = [c.get("gain") for c in json.loads(reglages)]
    except (ValueError, TypeError, AttributeError):
        return None
    return gains.index(gain) if gain in gains else None


def tirage(base: Path, partition: Path, graine: int = 0) -> pd.DataFrame:
    """Un enregistrement par point d'écoute d'entraînement de 2026 et par heure locale, 5 h-19 h."""
    con = sqlite3.connect(f"file:{base.as_posix()}?mode=ro", uri=True)
    r = pd.read_sql(
        "select path, dataset, site, mic_id, start_utc, qc_flags from recordings "
        "where sample_rate = 48000 and duration_s > 100", con)  # fmt: skip
    con.close()
    p = pd.read_csv(partition, dtype=str)
    p = p[(p.niveau == "entrainement") & (p.dataset == "2026")]
    p = p.assign(mic_id=p.micros.str.split()).explode("mic_id")
    r["dataset"] = r.dataset.astype(str)
    r = r.merge(p[["dataset", "site", "mic_id", "point"]], on=["dataset", "site", "mic_id"])
    drapeaux = r.qc_flags.map(lambda s: json.loads(s) if isinstance(s, str) else {})
    r = r[~drapeaux.map(lambda d: any(d.get(k) for k in ("muffled", "silent", "off_campaign")))]
    r["heure"] = (pd.to_datetime(r.start_utc, utc=True, format="mixed").dt.hour - 3) % 24
    r = r[r.heure.between(5, 19)].sample(frac=1, random_state=graine)
    return r.drop_duplicates(["point", "heure"]).sort_values(["point", "heure"])


def resumer(d: pd.DataFrame) -> pd.DataFrame:
    """Par espèce et heure : médiane et 10e, 25e, 75e, 90e centiles entre points d'écoute."""
    return pd.DataFrame([
        {"espece": nom, "heure": h, "points": len(g),
         **{f"p{q}": round(float(np.percentile(g[nom], q)), 1) for q in (10, 25, 50, 75, 90)}}
        for nom in BANDES for h, g in d.groupby("heure")
    ])  # fmt: skip


def main() -> None:
    from kit.inputs.ingest import read_guano

    a = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    for nom in ("base", "partition", "audio", "detail"):
        a.add_argument(f"--{nom}", type=Path, required=True)
    a.add_argument("--max", type=int, default=None, help="n'en lire que tant (essai)")
    o = a.parse_args()
    voulus = tirage(o.base, o.partition)
    if o.max:
        voulus = voulus.sample(o.max, random_state=0)
    dossiers = [d for d in o.audio.iterdir() if "_2025-" in d.name or "_2026-" in d.name]
    chemins = {f.name: f for d in dossiers for f in d.rglob("*.wav")}
    lignes, rates = [], {"introuvable": 0, "gain": 0, "court": 0, "illisible": 0}
    for r in voulus.itertuples():
        f = chemins.get(Path(r.path).name)
        if f is None:
            rates["introuvable"] += 1
            continue
        canal = canal_au_gain(read_guano(f).get("WA|Song Meter|Audio settings", ""))
        if canal is None:
            rates["gain"] += 1
            continue
        try:
            with sf.SoundFile(f) as s:
                s.seek(min(50 * s.samplerate, max(0, len(s) - 20 * s.samplerate)))
                x = s.read(20 * s.samplerate, always_2d=True)
                sr = s.samplerate
        except sf.LibsndfileError:
            rates["illisible"] += 1
            continue
        if len(x) < 19 * sr:
            rates["court"] += 1
            continue
        niv = {k: v + DBFS_VERS_SPL for k, v in niveaux_bande(x[:, canal], sr).items()}
        lignes.append({"point": r.point, "heure": r.heure, **niv})
    d = pd.DataFrame(lignes)
    o.detail.mkdir(parents=True, exist_ok=True)
    d.to_csv(o.detail / "bruit_detail.csv", index=False)
    print(f"{len(d)} enregistrements, {d.point.nunique()} points d'écoute ; écartés : {rates}")
    if not o.max:
        (ICI / "resultats").mkdir(exist_ok=True)
        resumer(d).to_csv(ICI / "resultats" / "bruit_par_heure.csv", index=False)


if __name__ == "__main__":
    main()
