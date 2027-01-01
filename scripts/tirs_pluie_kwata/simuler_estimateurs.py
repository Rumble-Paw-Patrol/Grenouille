"""Contrôle de `estimer.py` par simulation : on invente un corpus dont on connaît la vérité, on
refait 400 fois le tirage et l'écoute, et on compte combien de fois l'intervalle à 95 % contient
la vraie valeur.

Deux essais. « Corpus » : strates du plan réel (N_h et n_h de `tirage.csv`), nombre de positifs
fixé dans chaque strate, tirage sans remise (loi hypergéométrique). On y compare notre méthode au
tirage avec remise des fenêtres écoutées (percentiles), celui qu'annonçait le protocole.
« Autres points » : chaque strate a sa précision moyenne, chaque point d'écoute la sienne autour
(loi bêta, corrélation `RHO` entre deux fenêtres d'un même point) ; la vérité est la précision
moyenne de tous les points possibles.

Les précisions supposées sont des hypothèses de calcul, pas une prévision pour la Guyane. Aucune
donnée écoutée n'est lue.

    uv run --no-sync python scripts/tirs_pluie_kwata/simuler_estimateurs.py   # moins d'une minute
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ICI = Path(__file__).resolve().parent
if str(ICI) not in sys.path:
    sys.path.insert(0, str(ICI))

from estimer import clopper_pearson, combiner, effectif_efficace  # noqa: E402

RARE = {"N": (2569, 23124, 231232, 2312329), "n": (50, 40, 30, 30)}
PLUIE = {"N": (25693, 231232, 513851, 1027702, 770776), "n": (30,) * 5}
# Précision de chaque strate, de la plus haute à la plus basse.
CAS = {
    "rare, pessimiste": (RARE, (0.10, 0.02, 0.005, 0.0)),
    "rare, médian": (RARE, (0.30, 0.05, 0.01, 0.0)),
    "rare, optimiste": (RARE, (0.60, 0.15, 0.02, 0.001)),
    "rare, le logit ne trie pas": (RARE, (0.002, 0.002, 0.002, 0.002)),
    "rare, manqués nombreux": (RARE, (0.60, 0.15, 0.05, 0.03)),
    "pluie, le logit trie": (PLUIE, (0.95, 0.80, 0.50, 0.20, 0.03)),
    "pluie, le logit trie mal": (PLUIE, (0.60, 0.50, 0.40, 0.30, 0.20)),
}
RHO = 0.3  # ressemblance supposée entre deux fenêtres d'un même point
N_POINTS = 60  # ordre de grandeur des points d'écoute d'une file (52 à 66)


def verites(grands_n, k) -> pd.DataFrame:
    w, p = np.asarray(grands_n, float), np.asarray(k, float) / np.asarray(grands_n, float)
    lignes = [{"mesure": "prevalence", "rang": len(w), "vrai": w @ p / w.sum()}]
    for r in range(1, len(w)):
        haut = w[:r] @ p[:r]
        lignes += [
            {"mesure": "precision", "rang": r, "vrai": haut / w[:r].sum()},
            {"mesure": "rappel", "rang": r, "vrai": haut / (w @ p) if (w @ p) else np.nan},
        ]
    return pd.DataFrame(lignes)


def remise(grands_n, x, n, rng, n_sim) -> pd.DataFrame:
    """Percentiles du tirage avec remise des fenêtres écoutées, strate par strate."""
    w, n = np.asarray(grands_n, float), np.asarray(n)
    p = rng.binomial(n, np.asarray(x) / n, size=(n_sim, len(w))) / n
    lignes = []
    tous = p @ w
    lignes.append(tous / w.sum())
    for r in range(1, len(w)):
        haut = p[:, :r] @ w[:r]
        lignes.append(haut / w[:r].sum())
        with np.errstate(invalid="ignore"):
            lignes.append(np.where(tous > 0, haut / tous, np.nan))
    bornes = [
        np.nanquantile(v, [0.025, 0.975]) if np.isfinite(v).any() else (np.nan, np.nan)
        for v in lignes
    ]
    return pd.DataFrame(bornes, columns=["bas", "haut"])


def essai_corpus(plan, p, n_rep: int, n_sim: int, rng) -> pd.DataFrame:
    """Moyenne des estimations (`ecart_z` : écart à la vérité en erreurs types de simulation),
    couverture et largeur moyenne des intervalles, couverture du tirage avec remise."""
    grands_n, n = np.array(plan["N"]), np.array(plan["n"])
    k = np.round(grands_n * np.array(p)).astype(int)
    v = verites(grands_n, k)
    vrai = v["vrai"].to_numpy()
    tirages = rng.hypergeometric(k, grands_n - k, n, size=(n_rep, len(n)))
    uniques, compte = np.unique(tirages, axis=0, return_counts=True)
    sous = sur = ancien = larg = somme = carre = 0.0
    ok = 0
    for i, (x, c) in enumerate(zip(uniques, compte, strict=True)):
        t = combiner(grands_n, x, n, n_sim=n_sim, graine=i)
        bas, haut = t["bas"].to_numpy(), t["haut"].to_numpy()
        sous = sous + c * (vrai < bas - 1e-12)
        sur = sur + c * (vrai > haut + 1e-12)
        larg = larg + c * (haut - bas)
        est = t["sur"].to_numpy()
        somme = somme + c * np.where(np.isnan(est), 0, est)
        carre = carre + c * np.where(np.isnan(est), 0, est) ** 2
        ok = ok + c * ~np.isnan(est)
        r = remise(grands_n, x, n, rng, n_sim)
        dedans = (vrai >= r["bas"].to_numpy() - 1e-12) & (vrai <= r["haut"].to_numpy() + 1e-12)
        ancien = ancien + c * dedans
    moyenne = somme / np.maximum(ok, 1)
    erreur_type = np.sqrt(np.maximum(carre / np.maximum(ok, 1) - moyenne**2, 0) / np.maximum(ok, 1))
    return v.assign(
        moyenne=moyenne,
        ecart_z=(moyenne - vrai) / np.where(erreur_type > 1e-12, erreur_type, np.nan),
        couverture=1 - (sous + sur) / n_rep,
        largeur=larg / n_rep,
        couverture_remise=ancien / n_rep,
    )


def essai_points(plan, p, n_rep: int, rng, rho: float = RHO, n_points: int = N_POINTS):
    """Couverture, strate par strate, de la précision moyenne de tous les points possibles : avec
    l'effet de grappe, et sans lui."""
    lignes = []
    for h, (moyenne, n) in enumerate(zip(p, plan["n"], strict=True)):
        if moyenne == 0:
            continue
        a, b = moyenne * (1 - rho) / rho, (1 - moyenne) * (1 - rho) / rho
        avec = sans = 0
        for _ in range(n_rep):
            taille = rng.lognormal(0, 1, n_points)
            q = rng.beta(a, b, n_points)
            g = rng.choice(n_points, size=n, p=taille / taille.sum())
            y = rng.random(n) < q[g]
            ne = effectif_efficace(y, g)
            bas, haut = clopper_pearson(y.mean() * ne, ne)
            avec += bas <= moyenne <= haut
            bas, haut = clopper_pearson(y.sum(), n)
            sans += bas <= moyenne <= haut
        lignes.append(
            {"strate": h + 1, "vrai": moyenne, "avec": avec / n_rep, "sans": sans / n_rep}
        )
    return pd.DataFrame(lignes)


def main(argv: list[str] | None = None) -> None:
    a = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    a.add_argument("--tirages", type=int, default=400, help="tirages refaits par cas")
    a.add_argument("--n-sim", type=int, default=1000, help="simulations par intervalle")
    a.add_argument("--graine", type=int, default=20270101)
    a = a.parse_args(argv)
    rng = np.random.default_rng(a.graine)
    pd.set_option("display.width", 160)
    for nom, (plan, p) in CAS.items():
        print(f"\n{nom} : précision par strate {p}, {a.tirages} tirages")
        print(essai_corpus(plan, p, a.tirages, a.n_sim, rng).round(4).to_string(index=False))
    for nom in ("rare, médian", "rare, optimiste", "pluie, le logit trie"):
        plan, p = CAS[nom]
        print(f"\n{nom} : autres points d'écoute, ressemblance {RHO}, {a.tirages} tirages")
        print(essai_points(plan, p, a.tirages, rng).round(3).to_string(index=False))


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    main()
