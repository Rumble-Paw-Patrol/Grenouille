"""Étape 3 : mélanger chaque cible à son fond, à chaque niveau, et encoder avec Perch 2.0.

    uv run --no-sync python scripts/injection_fond_guyane/inj_melanger.py tirs
    uv run --no-sync python scripts/injection_fond_guyane/inj_melanger.py kwata

Un fichier par condition (`melanges/<quoi>_<jeu>_<condition>.npz`) : une condition faite n'est pas
refaite. Conditions : les neuf niveaux ; `aucun` (le fond seul) ; `seul` (la cible sur un silence) ;
`calme` (le témoin sans cible, à 30 dB) ; `grave` et `grave20` (le tir
coupé à 1 000 Hz, à 10 et 20 dB).
Contrôle affiché : le fond seul, encodé ici, contre les scores du stock pour la même fenêtre.
"""

from __future__ import annotations

import os
import sys
import time

os.environ.setdefault("KIT_DETECTEUR", "Blanci")  # lu à l'import de kit ; ne sert qu'aux poids

import inj_commun as I  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from scipy.signal import butter, sosfilt  # noqa: E402

PLACE_S = (0.25, 4.25)  # moment fort d'un tir dans la fenêtre
NIVEAU_CALME, NIVEAU_GRAVE, COUPURE_HZ = 30, 10, 1000.0


def plan(quoi: str, m: pd.DataFrame, cibles: pd.DataFrame) -> pd.DataFrame:
    """Une ligne par couple fond × cible : rang du fond, rang de la cible, jeu, début de la cible
    dans la fenêtre (s). Les deux fonds d'une paire reçoivent la même cible au même moment."""
    rng = np.random.default_rng(I.GRAINE + 1)
    cle = np.where(m["paire"] >= 0, "p" + m["paire"].astype(str), "e" + m.index.astype(str))
    if quoi == "kwata":
        m, cle = m[m["role"] == "ecoute"], cle[(m["role"] == "ecoute").to_numpy()]
    noms, lots = pd.unique(cle), []
    for jeu in I.JEUX_TIRS if quoi == "tirs" else I.JEUX_KWATA:
        ici = np.flatnonzero(cibles["jeu"] == jeu)
        choix = ici[I.attribuer(cibles["unite"].iloc[ici], len(noms), rng)]
        borne = PLACE_S if quoi == "tirs" else (0.0, I.FENETRE_S - 3.0)
        debut = rng.uniform(*borne, len(noms)) - (0.06 if quoi == "tirs" else 0.0)
        lots.append(
            pd.DataFrame(
                {
                    "fond": m.index,
                    "jeu": jeu,
                    "cible": pd.Series(choix, noms).loc[cle].to_numpy(),
                    "debut_s": pd.Series(debut, noms).loc[cle].to_numpy(),
                }
            )
        )
    return pd.concat(lots, ignore_index=True)


def graves(x: np.ndarray) -> np.ndarray:
    return sosfilt(butter(4, COUPURE_HZ, "lowpass", fs=I.SR, output="sos"), x).astype(np.float32)


def main(quoi: str) -> None:
    from kit.core.audio import resample

    genre = "tir" if quoi == "tirs" else "cri"
    m = pd.read_parquet(I.SORTIE / "melanges.parquet")
    cibles = pd.read_parquet(I.SORTIE / f"cibles_{quoi}.parquet")
    with np.load(I.SORTIE / f"cibles_{quoi}.npz") as z:
        sons, calmes = z["x"], z["calme"]
    with np.load(I.SORTIE / "fonds_audio.npz") as z:
        fonds = z["x"]
    p = plan(quoi, m, cibles)
    I.ecrire(I.SORTIE / f"plan_{quoi}.parquet", p)
    c = round(I.CONTEXTE_S * I.SR)
    e_fond = np.array([I.energie_fond(f[c:], I.SR, genre) for f in fonds])
    dossier, calcul, t0, n = I.SORTIE / "melanges", I.session_perch(), time.time(), 0

    def encoder(nom: str, x: np.ndarray, borne: np.ndarray) -> None:
        nonlocal n
        emb, z = calcul(x[:, c:])
        df = [I.double_fenetre(resample(s, I.SR, I.D.SR))[200:].max() for s in x]
        I.ecrire(
            dossier / f"{quoi}_{nom}.npz",
            {
                "X": emb,
                "tir": z[:, 0],
                "ateles": z[:, 1:],
                "double_fenetre": np.array(df),
                "borne": borne,
            },
        )
        n += len(x)
        print(f"{nom} : {len(x)} fenêtres, {time.time() - t0:.0f} s", flush=True)

    if not (dossier / f"{quoi}_tous_aucun.npz").exists():
        x = fonds if quoi == "tirs" else fonds[p["fond"].unique()]
        encoder("tous_aucun", x, np.zeros(len(x), bool))
    for jeu, g in p.groupby("jeu"):
        ecoutes = g[(m["role"].to_numpy() == "ecoute")[g["fond"]]]
        essais = [(str(v), g, sons, v) for v in I.NIVEAUX]
        essais += [("calme", ecoutes, calmes, NIVEAU_CALME), ("seul", ecoutes, sons, None)]
        if quoi == "tirs":
            essais += [("grave", ecoutes, sons, NIVEAU_GRAVE), ("grave20", ecoutes, sons, 20)]
        for nom, lignes, source, niveau in essais:
            if (dossier / f"{quoi}_{jeu}_{nom}.npz").exists():
                continue
            x, borne = [], []
            for r in lignes.itertuples():
                cible, e = source[r.cible], cibles["energie"].iloc[r.cible]
                if nom.startswith("grave"):
                    cible = graves(cible)
                    e = I.energie_cible(cible, I.SR, genre)
                fond = np.zeros_like(fonds[r.fond]) if niveau is None else fonds[r.fond]
                gain = 1.0 if niveau is None else I.gain_pour(niveau, e, e_fond[r.fond])
                y, b = I.melanger(fond, cible, gain, c + round(r.debut_s * I.SR))
                x.append(y)
                borne.append(b)
            encoder(f"{jeu}_{nom}", np.stack(x), np.array(borne))
    print(f"{n} fenêtres encodées en {time.time() - t0:.0f} s")

    with (
        np.load(dossier / f"{quoi}_tous_aucun.npz") as z,
        np.load(I.SORTIE / "reference_stock.npz") as s,
    ):
        ou = {
            (r, round(o, 2)): i
            for i, (r, o) in enumerate(zip(s["recording_id"], s["offset_s"], strict=True))
        }
        fonds_vus = m if quoi == "tirs" else m.loc[p["fond"].unique()]
        i = [
            ou[(r, round(o, 2))]
            for r, o in zip(fonds_vus["recording_id"], fonds_vus["offset_s"], strict=True)
        ]
        a, b = z["X"], s["X"][i].astype(np.float32)
        cos = (a * b).sum(1) / np.linalg.norm(a, axis=1) / np.linalg.norm(b, axis=1)
        print(
            f"contrôle sur {len(i)} fonds seuls : cosinus minimal {cos.min():.6f}, plus grand "
            f"écart de la sortie « tir » {np.abs(z['tir'] - s['tir'][i]).max():.1e}"
        )


if __name__ == "__main__":
    main(sys.argv[1])
