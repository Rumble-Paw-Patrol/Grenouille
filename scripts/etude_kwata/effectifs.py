"""Volet 4 : combien de points et de positifs pour estimer un rappel à ± 10 points, pour
distinguer deux modèles de 0,05 d'AP, et pour apprendre.

- Rappel : demi-largeur de l'intervalle de Wilson (1927) à 95 %, puis effet de plan de Kish
  (1965), 1 + (m − 1)ρ, pour m positifs par point qui se ressemblent (corrélation ρ).
- Écart d'AP : erreur type de la différence appariée, par tirage avec remise des points, mesurée
  sur nos sons, puis portée à G points par la loi en 1/√G ; puissance 80 %, test bilatéral à 5 % :
  G = G0 × ((1,960 + 0,842) × ET / 0,05)². La loi est contrôlée sur des moitiés d'échantillon.
- Apprentissage : AP hors jeu selon le nombre de points positifs appris (tirés au hasard).

    uv run --no-sync python scripts/etude_kwata/effectifs.py
"""

from __future__ import annotations

from itertools import count

import numpy as np
import pandas as pd
from commun import GRAINE, SORTIE, ap, auc, fenetres_perch, logistique, tirages_groupes

Z = 1.959964
Z_PUISSANCE = 0.841621  # 80 %


def demi_largeur_wilson(p: float, n: int) -> float:
    return float(Z * np.sqrt(p * (1 - p) / n + Z**2 / (4 * n**2)) / (1 + Z**2 / n))


def n_pour_rappel(p: float, marge: float = 0.10) -> int:
    """Plus petit nombre de positifs indépendants dont l'intervalle de Wilson fait ± `marge`."""
    return next(n for n in count(5) if demi_largeur_wilson(p, n) <= marge)


def points_pour_rappel(p: float, m: float, rho: float, marge: float = 0.10) -> int:
    """Points positifs nécessaires quand chacun apporte m positifs de corrélation ρ."""
    return int(np.ceil(n_pour_rappel(p, marge) * (1 + (m - 1) * rho) / m))


def correlation_intra(x: np.ndarray, groupes: np.ndarray) -> float:
    """ρ par analyse de variance à un facteur, effectifs inégaux (Donner 1986)."""
    g = pd.Series(np.asarray(x, float)).groupby(pd.factorize(groupes)[0])
    n, k, tailles = len(x), g.ngroups, g.size().to_numpy()
    inter = (tailles * (g.mean().to_numpy() - np.mean(x)) ** 2).sum() / (k - 1)
    intra = ((x - g.transform("mean").to_numpy()) ** 2).sum() / (n - k)
    m0 = (n - (tailles**2).sum() / n) / (k - 1)
    return float((inter - intra) / (inter + (m0 - 1) * intra))


def facteur_points(erreur_type: float, ecart: float = 0.05) -> float:
    """G / G0 pour voir `ecart` avec 80 % de puissance au seuil bilatéral de 5 %."""
    return ((Z + Z_PUISSANCE) * erreur_type / ecart) ** 2


def erreur_type(g: pd.DataFrame, a: str, b: str, n: int = 1000, graine: int = GRAINE) -> float:
    y, sa, sb = (g[c].to_numpy() for c in ("y", a, b))
    tirs = tirages_groupes(g["groupe"].to_numpy(), n, np.random.default_rng(graine))
    return float(np.nanstd([ap(y[i], sa[i]) - ap(y[i], sb[i]) for i in tirs]))


def controle_loi(g: pd.DataFrame, a: str, b: str, fois: int = 20) -> float:
    """Erreur type sur une moitié des points, rapportée à celle de tous (loi en 1/√G : 1,41)."""
    rng, out = np.random.default_rng(GRAINE), []
    noms = np.unique(g["groupe"])
    for k in range(fois):
        moitie = g[g["groupe"].isin(rng.choice(noms, len(noms) // 2, replace=False))]
        if moitie["y"].nunique() == 2:
            out.append(erreur_type(moitie, a, b, 200, k))
    return float(np.mean(out) / erreur_type(g, a, b))


def courbe_apprentissage(w: pd.DataFrame, X: np.ndarray, fois: int = 10) -> pd.DataFrame:
    """AP hors jeu selon le nombre de points positifs appris ; C = 0,01 imposé (comparable d'un
    effectif à l'autre, et trop peu de points pour le choisir), un fichier = un poids."""
    rng, lignes = np.random.default_rng(GRAINE), []
    for test in ("inaturalist", "tierstimmenarchiv"):
        train, ici = w[w["jeu"] != test], (w["jeu"] == test).to_numpy()
        points = train.loc[train["y"] == 1, "groupe"].unique()
        tailles = [k for k in (1, 2, 5, 10, 20, 40) if k < len(points)] + [len(points)]
        for k in tailles:
            vals = []
            for _ in range(fois if k < len(points) else 1):
                choisis = rng.choice(points, k, replace=False)
                i = train.index[(train["y"] == 0) | train["groupe"].isin(choisis)].to_numpy()
                a = w.loc[i]
                poids = 1 / a.groupby("fid")["fid"].transform("size")
                m, _ = logistique(X[i], a["y"], a["groupe"], poids, c=0.01)
                f = pd.DataFrame({"fid": w["fid"][ici], "y": w["y"][ici],
                                  "s": m.decision_function(X[ici])})  # fmt: skip
                f = f.groupby("fid").max()
                vals.append((ap(f["y"], f["s"]), auc(f["y"], f["s"])))
            v = np.array(vals)
            lignes.append((test, k, v[:, 0].mean(), v[:, 0].min(), v[:, 0].max(), v[:, 1].mean()))
    return pd.DataFrame(lignes, columns=["test", "points positifs", "AP", "min", "max", "AUC"])


def main() -> None:
    f = pd.read_parquet(SORTIE / "scores_instants.parquet")
    print("positifs indépendants pour ± 10 points :",
          {p: n_pour_rappel(p) for p in (0.5, 0.7, 0.8, 0.9)})  # fmt: skip
    print("pour ± 5 points :", {p: n_pour_rappel(p, 0.05) for p in (0.5, 0.7, 0.8, 0.9)})
    rhos = []
    for j in ("inaturalist", "tierstimmenarchiv"):
        pos = f[(f["jeu"] == j) & (f["y"] == 1)]
        for c in ("Perch 5 s | jeu", "BirdNET 3.0 3 s | jeu",
                  "Perch sans entraînement, max des 6 Ateles"):  # fmt: skip
            for rappel in (0.5, 0.8):
                x = (pos[c] >= pos[c].quantile(1 - rappel)).to_numpy(float)
                rhos.append((j, c, rappel, len(pos), pos["groupe"].nunique(),
                             correlation_intra(x, pos["groupe"])))  # fmt: skip
    print(pd.DataFrame(rhos, columns=["jeu", "score", "rappel", "positifs", "points", "rho"])
          .round(2).to_string())  # fmt: skip
    # Plan de collecte : au plus 33 points d'A. paniscus dans les jeux publics
    print("points positifs pour ± 10 points au rappel 0,8 (et 0,5), nombre de cris par point :")
    for rho in (0.2, 0.5, 0.8):
        print("  rho", rho, {m: (points_pour_rappel(0.8, m, rho), points_pour_rappel(0.5, m, rho))
                             for m in (1, 2, 3, 5, 10)})  # fmt: skip

    paires = [("Perch 5 s | jeu", "BirdNET 3.0 3 s | jeu"), ("Perch 5 s | jeu", "Perch 3 s | jeu"),
              ("BirdNET 3.0 5 s | jeu", "BirdNET 3.0 3 s | jeu"),
              ("Perch sans entraînement, max des 6 Ateles", "Perch 5 s | jeu")]  # fmt: skip
    lignes = []
    for j in ("inaturalist", "tierstimmenarchiv"):
        g = f[f["jeu"] == j]
        g0, p0 = g["groupe"].nunique(), int(g["y"].sum())
        pp = g.loc[g["y"] == 1, "groupe"].nunique()
        for a, b in paires:
            et = erreur_type(g, a, b)
            k = facteur_points(et)
            lignes.append((j, f"{a} − {b}", p0, g0, pp, et, Z * et, (Z + Z_PUISSANCE) * et,
                           controle_loi(g, a, b), g0 * k, pp * k, p0 * k))  # fmt: skip
    r = pd.DataFrame(lignes, columns=["jeu", "paire", "positifs", "points", "points pos.", "ET",
        "± 95 %", "écart visible", "moitié/tout", "points requis", "points pos. requis",
        "positifs requis"])  # fmt: skip
    print(r.round(3).to_string())
    r.to_csv(SORTIE / "effectifs_ap.csv", index=False)

    t = pd.read_csv(SORTIE / "fichiers.csv", low_memory=False)
    w, X = fenetres_perch(t)
    h = pd.Series(np.random.default_rng(GRAINE).random(len(w))).groupby(w["fid"]).rank()
    garde = ((w["y"] == 1) | (h <= 20)).to_numpy()  # au plus 20 fenêtres par son négatif
    c = courbe_apprentissage(w[garde].reset_index(drop=True), X[garde])
    c.to_csv(SORTIE / "courbe_apprentissage.csv", index=False)
    print(c.round(2).to_string())


if __name__ == "__main__":
    main()
