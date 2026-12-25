"""Ce que 21 points d'écoute positifs permettent de départager : simulation, sans aucun résultat.

    uv run --no-sync python scripts/banc_blanci/puissance.py

Les extraits, leurs lieux et leur vérité sont ceux de lot1 + lot2 ; les scores sont inventés. Deux
têtes fictives A et B notent chaque extrait : score = d × positif + effet du point + effet de
l'extrait + bruit propre à la tête. Les deux premiers effets sont communs aux têtes (elles
entendent le même son). On augmente d pour B, et on regarde à partir de quel écart d'AP réel
l'intervalle apparié à 95 % exclut zéro dans 80 % des cas. Une seule comparaison, sans
correction de Holm : avec elle, il faut davantage. Sortie : puissance.json.
"""

from __future__ import annotations

import analyser as A
import banc_commun as C
import numpy as np
import pandas as pd

SIMULATIONS, TIRAGES = 60, 400
D_A = 2.0  # AP d'environ 0,8 pour la tête A
ECARTS_D = (0.0, 0.25, 0.5, 0.75, 1.0, 1.5)
VARIANCE_POINT, VARIANCE_EXTRAIT = 0.3, 0.5  # reste, 0,2 : bruit propre à chaque tête


def n_efficace(e: pd.DataFrame) -> float:
    """Nombre efficace de points positifs (Kish 1965) : (Σ n)² / Σ n², n = positifs par point."""
    n = e[e["y"] == 1].groupby("point").size().to_numpy(dtype=float)
    return float(n.sum() ** 2 / (n**2).sum())


def main() -> None:
    e = A.table_extraits(C.SORTIE)
    y, foret = e["y"].to_numpy(), e["foret"].to_numpy()
    code = pd.factorize(e["point"])[0]
    W = A.poids_des_tirages(e, TIRAGES, seed=1)
    un = np.ones((1, len(e)))
    lignes = []
    for ecart_d in ECARTS_D:
        vrais, largeurs, detectes, seules, larges_seules = [], [], 0, [], []
        for k in range(SIMULATIONS):
            rng = np.random.default_rng([7, k])
            commun = (np.sqrt(VARIANCE_POINT) * rng.normal(size=code.max() + 1)[code]
                      + np.sqrt(VARIANCE_EXTRAIT) * rng.normal(size=len(e)))  # fmt: skip
            bruit = np.sqrt(1 - VARIANCE_POINT - VARIANCE_EXTRAIT) * rng.normal(size=(2, len(e)))
            a, b = D_A * y + commun + bruit[0], (D_A + ecart_d) * y + commun + bruit[1]
            ta = A.ap_par_foret(y, a, foret, W).mean(axis=1)
            d = A.ap_par_foret(y, b, foret, W).mean(axis=1) - ta
            bas, haut, _ = A.intervalle(d)
            ap_a = A.ap_par_foret(y, a, foret, un).mean()
            vrais.append(A.ap_par_foret(y, b, foret, un).mean() - ap_a)
            largeurs.append(haut - bas)
            detectes += bas > 0 or haut < 0
            seules.append(ap_a)
            ba, ha, _ = A.intervalle(ta)
            larges_seules.append(ha - ba)
        lignes.append({
            "ecart_ap_moyen": round(float(np.mean(vrais)), 3),
            "part_detectee": round(detectes / SIMULATIONS, 2),
            "demi_largeur_ecart": round(float(np.mean(largeurs)) / 2, 3),
            "ap_a": round(float(np.mean(seules)), 3),
            "demi_largeur_ap_a": round(float(np.mean(larges_seules)) / 2, 3),
        })  # fmt: skip
    par_foret = {
        f: {"extraits": len(g), "positifs": int(g["y"].sum()), "points": g["point"].nunique(),
            "points_positifs": g.loc[g["y"] == 1, "point"].nunique()}
        for f, g in e.groupby("foret")
    }  # fmt: skip
    sortie = {
        "par_foret": par_foret, "points_positifs_efficaces": round(n_efficace(e), 1),
        "simulations": SIMULATIONS, "tirages": TIRAGES, "ecarts": lignes,
    }  # fmt: skip
    C.ecrire_json(C.SORTIE / "puissance.json", sortie)
    print(pd.DataFrame(par_foret).T.to_string(), "\n", pd.DataFrame(lignes).to_string())
    print("points positifs efficaces :", sortie["points_positifs_efficaces"])


if __name__ == "__main__":
    main()
