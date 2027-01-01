"""Volet 1 : ce que contiennent les sons du kwata (espèce, lieu, durée, auteurs, copies).

    uv run --no-sync python scripts/etude_kwata/audit.py

Écrit `fichiers.csv`, `copies.csv` (rapports/swarm-janvier/etude-kwata/) et imprime les tableaux.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import soundfile as sf
from commun import SORTIE, table_fichiers
from scipy.signal import fftconvolve, resample_poly, spectrogram


def spectre(chemin: str) -> np.ndarray:
    """Spectrogramme en dB (0,3-5 kHz, 20 ms), centré par bande : sans le niveau ni la couleur
    de l'enregistrement, qui changent d'une copie à l'autre."""
    x, sr = sf.read(chemin, always_2d=True)
    x = resample_poly(x[:, 0], 11025, sr)
    f, _, s = spectrogram(x, 11025, nperseg=512, noverlap=512 - 220)
    db = 10 * np.log10(s[(f >= 300) & (f <= 5000)] + 1e-10)
    return db - db.mean(1, keepdims=True)


def ressemblance(court: np.ndarray, long: np.ndarray) -> float:
    """Plus haute corrélation du spectrogramme `court` glissé le long de `long` (1 : identique)."""
    n = court.shape[1]
    if long.shape[1] < n:
        court, long, n = long, court, long.shape[1]
    num = sum(fftconvolve(b, a[::-1], mode="valid") for a, b in zip(court, long, strict=True))
    energie = np.convolve((long**2).sum(0), np.ones(n), mode="valid")
    return float((num / np.sqrt(energie * (court**2).sum() + 1e-9)).max())


def verifier_copies(t: pd.DataFrame) -> pd.DataFrame:
    """Chaque extrait face à l'original que nomme sa fiche, et face à cinq autres sons du même
    genre (témoin : ce que vaut la ressemblance de deux sons sans lien)."""
    par_uid = t.dropna(subset=["uid"]).set_index("uid")
    lignes = []
    for _, c in t[t["original"].notna() & (t["original"] != "absent du jeu")].iterrows():
        s = spectre(c["chemin"])
        vrai = ressemblance(s, spectre(par_uid.at[c["original"], "chemin"]))
        autres = t[(t["genre"] == c["genre"]) & (t["jeu"] == c["jeu"]) & t["original"].isna()
                   & (t["uid"] != c["original"])].sort_values("fid").head(5)  # fmt: skip
        temoin = max(ressemblance(s, spectre(p)) for p in autres["chemin"])
        lignes.append((c["uid"], c["original"], c["label"], par_uid.at[c["original"], "label"],
                       vrai, temoin))  # fmt: skip
    return pd.DataFrame(
        lignes,
        columns=["extrait", "original", "label", "label_original", "ressemblance", "temoin"],
    )


def main() -> None:
    t = table_fichiers()
    for i in t.index[t["lot"] == "m4a"]:
        t.loc[i, "duree_s"] = sf.info(t.loc[i, "chemin"]).duration
    t.to_csv(SORTIE / "fichiers.csv", index=False)
    pd.set_option("display.width", 200)
    for titre, g in (("base", t[t["lot"] == "base"]), ("m4a", t[t["lot"] == "m4a"]), ("tout", t)):
        pos = g[g["y"] == 1]
        print(f"\n== {titre} : {len(g)} sons, {len(pos)} positifs, {int((g['y'] == 0).sum())} "
              f"négatifs, {g['y'].isna().sum()} douteux, {g['groupe'].nunique()} points, "
              f"{pos['groupe'].nunique()} points positifs, {pos['auteur'].nunique()} auteurs de "
              f"positifs")  # fmt: skip
        print(pd.crosstab(pos["espece"].str.split().str[:2].str.join(" "), pos["jeu"]))
        print(pos.groupby("jeu")["duree_s"].describe().round(1))
        print("auteurs :", pos["auteur"].value_counts().head(4).to_dict())
        print(g.groupby(["genre", "jeu"]).agg(n=("fid", "size"), h=("duree_s", "sum"),
              points=("groupe", "nunique"), auteurs=("auteur", "nunique")))  # fmt: skip
        c = pos["y_corrige"]
        print("positifs sans les extraits déjà présents :", int((c == 1).sum()))
    print("\nqualité iNat des positifs", t[(t["y"] == 1) & (t["jeu"] == "inaturalist")]
          .groupby("lot")["qualite"].value_counts().to_dict())  # fmt: skip
    copies = verifier_copies(t)
    copies.to_csv(SORTIE / "copies.csv", index=False)
    print(copies.round(2).to_string())


if __name__ == "__main__":
    main()
