"""Vérifie l'estimateur sur des mondes fabriqués où la vérité est connue (biais et couverture).

    uv run --no-sync python scripts/jeux_v2/verifier_estimateur.py [--repetitions 1000]

Même fabrique de mondes que `options.py`, vrai plan de tirage (test_v1 puis complément). Deux
questions, donc deux vérités, lues sur le niveau 1 :

1. « ces points d'écoute-là » (`par="strate"`) : la vérité est le rappel sur tous les
   enregistrements des 24 points de test ;
2. « d'autres points d'écoute » (`par="point"`) : la vérité est le rappel sur les 116 points de
   2026 hors RNRT. À chaque fois, 24 points d'écoute sont retirés au sort par site, dans les mêmes
   nombres que le vrai test, puis le tirage est fait dans ces points.

Un intervalle à 95 % doit contenir la vérité dans 95 % des mondes. Les mondes où aucun positif n'est
entendu comptent comme couverts (l'intervalle rendu est [0 ; 1]) et sont comptés à part. Écrit
`resultats/estimateur.csv`. Environ 3 minutes.
"""

from __future__ import annotations

import argparse
import time

import commun_jeux as J
import estimateur as E
import numpy as np
import pandas as pd
import strates as T
import tirer_file as F
from options import GRAINE, RAPPEL_VISE, monde, preparer, seuil


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--repetitions", type=int, default=1000)
    args = ap.parse_args()
    t0 = time.time()
    cfg, con = J.ouvrir()
    m = preparer(con, cfg)
    m = m[m["groupe"].isin(["niveau1", J.TRAIN])].reset_index(drop=True)
    m["code_point"] = pd.factorize(m["point"])[0]
    b, cov = T.lire_calibration()
    score, point = m["score"].to_numpy(), m["point"].to_numpy(str)
    p = T.chance(score, b)
    juge = "birdnet_v3_0-3.0.1"
    det = m[juge].to_numpy() > seuil(m[juge].to_numpy(), p, RAPPEL_VISE)
    vrais = (m["groupe"] == "niveau1").to_numpy()
    par_site = m[vrais].groupby("campagne")["point"].nunique()
    tous = {s: np.unique(point[(m["campagne"] == s).to_numpy()]) for s in par_site.index}
    # test_v1 n'a de probabilités que sur ses points : la médiane du niveau 1 sert aux autres.
    pi1 = np.where(vrais, m["pi1"], m.loc[vrais, "pi1"].median())
    lignes = []
    for rep in range(args.repetitions):
        rng = np.random.default_rng([GRAINE, 7, rep])
        y = monde(m, b, cov, 1.0, rng)
        neufs = np.concatenate([rng.choice(tous[s], k, replace=False) for s, k in par_site.items()])
        for par, dans, monde_vrai in (
            ("strate", vrais, vrais),
            ("point", np.isin(point, neufs), np.ones(len(m), bool)),
        ):
            c = m[dans].assign(groupe="niveau1", pi1=pi1[dans])
            c["strate"] = T.ranger(c["score"].to_numpy(), c["groupe"].to_numpy())
            c["deja"] = rng.random(len(c)) < c["pi1"].to_numpy()
            t = F.tirer(c, graine=int(rng.integers(2**31)))
            pris = (t["deja"] | t["tire"]).to_numpy()
            yy, dd, pi = y[dans][pris], det[dans][pris], t["pi"].to_numpy()[pris]
            blocs = t["cellule" if par == "strate" else "point"].to_numpy()[pris]
            for mesure, e, v in (
                (
                    "rappel",
                    E.rappel(yy, dd, pi, blocs, par),
                    (y & det & monde_vrai).sum() / max((y & monde_vrai).sum(), 1),
                ),
                (
                    "précision",
                    E.precision(yy, dd, pi, blocs, par),
                    (y & det & monde_vrai).sum() / (det & monde_vrai).sum(),
                ),
                ("prévalence", E.prevalence(yy, pi, blocs, par), y[monde_vrai].mean()),
            ):
                lignes.append(
                    {
                        "par": par,
                        "mesure": mesure,
                        "vrai": v,
                        "estime": e.valeur,
                        "ecart": e.valeur - v,
                        "largeur": e.haut - e.bas,
                        "couverture": float(e.bas <= v <= e.haut),
                        "porteurs": e.n,
                        "vide": float(e.n == 0),
                    }
                )
    d = pd.DataFrame(lignes)
    out = d.groupby(["par", "mesure"], sort=False).mean().reset_index()
    out["ecart_type"] = d.groupby(["par", "mesure"], sort=False)["ecart"].std().to_numpy()
    out["mondes"] = args.repetitions
    J.ecrire(out, "estimateur.csv")
    print(out.round(4).to_string(index=False), f"\n{time.time() - t0:.0f} s")


if __name__ == "__main__":
    main()
