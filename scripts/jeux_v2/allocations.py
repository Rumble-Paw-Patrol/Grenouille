"""Choisit la répartition des écoutes entre les strates (simulation, niveau 1).

    uv run --no-sync python scripts/jeux_v2/allocations.py [--repetitions 300]    (2 minutes)

À nombre d'écoutes voisin, chaque répartition est essayée dans les mêmes mondes fabriqués
(`options.monde`, effet du point 1). On regarde l'erreur (racine de l'erreur quadratique moyenne,
sur les 24 points d'écoute du niveau 1) du rappel, de la précision, de l'AP et de l'écart d'AP
entre deux détecteurs, la largeur de l'intervalle du rappel par point d'écoute, et le nombre de
positifs. Écrit `resultats/allocations.csv`.
"""

from __future__ import annotations

import argparse

import commun_jeux as J
import estimateur as E
import numpy as np
import pandas as pd
import strates as T
import tirer_file as F
from options import GRAINE, JUGES, RAPPEL_VISE, monde, preparer, seuil

# nom : (bornes des strates, strates tirées par point d'écoute, haut, moyen, bas)
ESSAIS = {
    "hasard simple, 122": ((0.05, 0.25), (), None, None, None),
    "4 par point, 25, 20": ((0.05, 0.25), ("haut",), 4, 25, 20),
    "3 par point, 45, 20": ((0.05, 0.25), ("haut",), 3, 45, 20),
    "2 par point, 65, 20": ((0.05, 0.25), ("haut",), 2, 65, 20),
    "3 par point, 2 par point, 20": ((0.05, 0.25), ("haut", "moyen"), 3, 2, 20),
    "77 au hasard, 25, 20": ((0.05, 0.25), (), 77, 25, 20),
    "50 au hasard, 50, 20": ((0.05, 0.25), (), 50, 50, 20),
    "bornes 10 et 40 %, 4 par point, 25, 10": ((0.10, 0.40), ("haut",), 4, 25, 10),
    "bornes 10 et 40 %, 3 par point, 45, 10": ((0.10, 0.40), ("haut",), 3, 45, 10),
}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--repetitions", type=int, default=300)
    args = ap.parse_args()
    cfg, con = J.ouvrir()
    m = preparer(con, cfg)
    b, cov = T.lire_calibration()
    p = T.chance(m["score"].to_numpy(), b)
    cible = m["groupe"].isin(["niveau1", J.TRAIN]).to_numpy()
    seuils = {e: seuil(m.loc[cible, e].to_numpy(), p[cible], RAPPEL_VISE) for e in JUGES}
    c = m[m["groupe"] == "niveau1"].reset_index(drop=True)
    c["code_point"] = pd.factorize(c["point"])[0]
    lignes = []
    for rep in range(args.repetitions):
        rng = np.random.default_rng([GRAINE, 11, rep])
        y = monde(c, b, cov, 1.0, rng)
        juge = list(JUGES)[rep % 3]
        det = c[juge].to_numpy() > seuils[juge]
        autre = list(JUGES)[(rep + 1) % 3]
        if not y.any():
            continue
        s, s2, uns = c[juge].to_numpy(), c[autre].to_numpy(), np.ones(len(c))
        vrai = (y & det).sum() / y.sum()
        vraie_prec = (y & det).sum() / max(det.sum(), 1)
        ap = E.ap_ponderee(y, s, uns)
        ap_ecart = ap - E.ap_ponderee(y, s2, uns)
        c["deja"] = rng.random(len(c)) < c["pi1"].to_numpy()
        for nom, (bornes, par_point, haut, moyen, bas) in ESSAIS.items():
            d = c.assign(strate=T.ranger(c["score"].to_numpy(), c["groupe"].to_numpy(), bornes))
            if haut is None:
                d["strate"], plan = "bas", {("niveau1", "bas"): 122}
            else:
                plan = {
                    ("niveau1", s): n for s, n in zip(T.STRATES, (haut, moyen, bas), strict=True)
                }
            t = F.tirer(d, plan, graine=int(rng.integers(2**31)), par_point=par_point)
            pris = (t["deja"] | t["tire"]).to_numpy()
            pi, pt = t["pi"].to_numpy()[pris], t["point"].to_numpy()[pris]
            r = E.rappel(y[pris], det[pris], pi, pt)
            lignes.append(
                {
                    "repartition": nom,
                    "ecoutes": int(t["tire"].sum()),
                    "positifs": int(y[pris].sum()),
                    "points_positifs": len(np.unique(pt[y[pris]])),
                    "erreur_rappel": r.valeur - vrai,
                    "erreur_precision": E.rapport((y & det)[pris], det[pris], pi) - vraie_prec,
                    "erreur_ap": E.ap_ponderee(y[pris], s[pris], pi) - ap,
                    "erreur_ecart_ap": E.ap_ponderee(y[pris], s[pris], pi)
                    - E.ap_ponderee(y[pris], s2[pris], pi)
                    - ap_ecart,
                    "ecart": r.valeur - vrai,
                    "largeur": r.haut - r.bas,
                }
            )
    d = pd.DataFrame(lignes)
    erreurs = [k for k in d if k.startswith("erreur_")]
    d[erreurs] = d[erreurs] ** 2
    out = d.groupby("repartition", sort=False).mean().reset_index()
    out[erreurs] = np.sqrt(out[erreurs])
    J.ecrire(out, "allocations.csv")
    print(out.round(3).to_string(index=False))


if __name__ == "__main__":
    main()
