"""Étape 2 : découper les cibles publiques, tirs et cris d'atèles (bases et sons lus seulement).

    uv run --no-sync python scripts/injection_fond_guyane/inj_cibles.py tirs
    uv run --no-sync python scripts/injection_fond_guyane/inj_cibles.py kwata

Un tir va de 60 ms avant son moment fort à 1 s après ; un « cri » est fait des 3 s autour du moment
le plus fort d'un son étiqueté atèle, sans qu'une oreille l'ait vérifié. Pour chaque cible, un
témoin : le morceau le plus calme du même clip, prolongé par réflexion à la même durée.

Sorties (rapports/swarm-janvier/injection/) : `cibles_<quoi>.parquet` (jeu, unité, niveaux)
et `cibles_<quoi>.npz` (sons à 32 kHz).
"""

from __future__ import annotations

import sys
from pathlib import Path

import inj_commun as I
import numpy as np
import pandas as pd

MIN_DB = {"tirs": 25.0, "kwata": 20.0}
AVANT_S, APRES_S, RESTE_MIN_S = 0.06, 1.0, 0.6  # tir
CRI_S, CRI_AVANT_S = 3.0, 1.0
CALME_S = 0.4


def morceau_calme(x: np.ndarray, sr: int, interdit: tuple[float, float], n: int) -> np.ndarray:
    """`n` échantillons tirés des 400 ms les plus calmes hors de `interdit` (secondes), prolongés
    par réflexion ; vide si aucun morceau n'est libre."""
    c, pas = round(CALME_S * sr), round(0.05 * sr)
    libres = [
        i
        for i in range(0, len(x) - c + 1, pas)
        if i + c <= interdit[0] * sr or i >= interdit[1] * sr
    ]
    if not libres:
        return np.zeros(0, np.float32)
    i = min(libres, key=lambda i: float((x[i : i + c] ** 2).mean()))
    return np.pad(x[i : i + c], (0, n - c), mode="reflect").astype(np.float32)


def decouper_tir(x: np.ndarray, sr: int) -> tuple[np.ndarray, np.ndarray] | None:
    """(tir, témoin calme) à 32 kHz, ou None si le clip n'a pas assez de son autour du tir."""
    from kit.core.audio import resample

    x = np.asarray(x, np.float32) - np.mean(x, dtype=np.float32)
    e = I.D.blocs(I.D.filtrer(resample(x, sr, I.D.SR).astype(float), I.D.BANDE))
    pic = I.plus_fort(e, 4)[0] * 0.005
    y = resample(x, sr, I.SR)
    a, b = pic - AVANT_S, min(pic + APRES_S, len(y) / I.SR)
    if a < 0 or b - pic < RESTE_MIN_S:
        return None
    plein = round((AVANT_S + APRES_S) * I.SR)
    tir = I.fondus(y[round(a * I.SR) : round(b * I.SR)], I.SR, 0.01, 0.1)
    calme = morceau_calme(y, I.SR, (pic - AVANT_S, pic + 0.4), plein)
    if len(calme):
        calme = I.fondus(calme, I.SR, 0.01, 0.1)
    return np.pad(tir, (0, max(0, plein - len(tir))))[:plein], calme


def decouper_cri(x: np.ndarray, sr: int) -> tuple[np.ndarray, np.ndarray, float] | None:
    """(3 s autour du moment fort, témoin calme, dB au-dessus du fond du son) à 32 kHz."""
    from kit.core.audio import resample

    if len(x) < CRI_S * sr:
        return None
    x = np.asarray(x, np.float32) - np.mean(x, dtype=np.float32)
    bande, bloc, n = I.mesure("cri")
    e = I.energie_par_bloc(x, sr, bande, bloc)
    i, fort = I.plus_fort(e, n)
    db = float(I.D.db(fort) - I.D.db(np.percentile(e, 20)))
    y = resample(x, sr, I.SR)
    plein = round(CRI_S * I.SR)
    a = int(np.clip(round((i * bloc - CRI_AVANT_S) * I.SR), 0, len(y) - plein))
    cri = I.fondus(y[a : a + plein], I.SR, 0.1, 0.1)
    calme = morceau_calme(y, I.SR, (a / I.SR, a / I.SR + CRI_S), plein)
    return cri, I.fondus(calme, I.SR, 0.1, 0.1) if len(calme) else calme, db


def ranger(quoi: str, lignes: list[dict], sons: list, calmes: list) -> None:
    vide = np.zeros_like(sons[0])
    t = pd.DataFrame(lignes).assign(a_un_calme=[len(c) > 0 for c in calmes])
    genre = "tir" if quoi == "tirs" else "cri"
    t["energie"] = [I.energie_cible(s, I.SR, genre) for s in sons]
    I.ecrire(
        I.SORTIE / f"cibles_{quoi}.npz",
        {"x": np.stack(sons), "calme": np.stack([c if len(c) else vide for c in calmes])},
    )
    I.ecrire(I.SORTIE / f"cibles_{quoi}.parquet", t)
    print(
        t.groupby("jeu").agg(
            cibles=("unite", "size"),
            unites=("unite", "nunique"),
            avec_temoin=("a_un_calme", "sum"),
            db=("rapport_fond", "median"),
        )
    )


def lots_de_tir(f: pd.DataFrame) -> pd.Series:
    """Le lot où choisir un tir : le point, ou en savane l'arme et le côté (appareils proches ou
    éloignés), pour varier les armes. Ce n'est pas l'unité des intervalles (`unites_de_tirage`)."""
    g = I.D.tirs_de_savane(f)
    out = f["point"].copy()
    cote = np.where(g["distance"] < 100, "proche", "eloigne")
    out.loc[g.index] = "seance/" + g["arme"] + "/" + cote
    return out


def tirs() -> None:
    D = I.D
    _, chemins = D.configuration()
    f = pd.read_parquet(D.SORTIE / "fichiers.parquet")
    d = pd.concat([pd.read_parquet(D.SORTIE / f"descripteurs_{j}.parquet") for j in D.JEUX])
    f = f.merge(d[["recording_id", "rapport_fond"]], on="recording_id", validate="one_to_one")
    f["unite"] = lots_de_tir(f)
    f = f[(f["y"] == 1) & f["jeu"].isin(I.JEUX_TIRS) & (f["rapport_fond"] >= MIN_DB["tirs"])]
    lignes, sons, calmes = [], [], []
    for r in f.itertuples():
        _, x, sr = D.lire(chemins["raw"] / r.path, r.jeu)
        coupe = decouper_tir(x, sr)
        if coupe is None:
            continue
        sons.append(coupe[0])
        calmes.append(coupe[1])
        lignes.append(
            {
                "recording_id": r.recording_id,
                "jeu": r.jeu,
                "unite": str(r.unite),
                "rapport_fond": r.rapport_fond,
                "sr": sr,
            }
        )
    print(f"{len(f)} tirs de 25 dB ou plus, {len(sons)} gardés")
    ranger("tirs", lignes, sons, calmes)


def kwata() -> None:
    import soundfile as sf

    t = pd.read_csv(I.ROOT / "rapports/swarm-janvier/etude-kwata/fichiers.csv", low_memory=False)
    t = t[(t["y_corrige"] == 1) & t["jeu"].isin(I.JEUX_KWATA)]
    lignes, sons, calmes = [], [], []
    for r in t.itertuples():
        with sf.SoundFile(Path(r.chemin)) as s:
            x, sr = s.read(300 * s.samplerate, dtype="float32", always_2d=True)[:, 0], s.samplerate
        coupe = decouper_cri(x, sr)
        if coupe is None or coupe[2] < MIN_DB["kwata"]:
            continue
        sons.append(coupe[0])
        calmes.append(coupe[1])
        lignes.append(
            {
                "recording_id": r.fid,
                "jeu": r.jeu,
                "unite": str(r.groupe),
                "rapport_fond": coupe[2],
                "sr": sr,
                "espece": r.espece,
            }
        )
    print(f"{len(t)} sons d'atèles, {len(sons)} avec un moment de 20 dB ou plus")
    ranger("kwata", lignes, sons, calmes)


if __name__ == "__main__":
    {"tirs": tirs, "kwata": kwata}[sys.argv[1]]()
