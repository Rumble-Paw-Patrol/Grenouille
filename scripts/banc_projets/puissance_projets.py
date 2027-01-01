"""Ce que les jeux de chaque projet permettent de départager : simulation, sans aucun résultat.

    uv run --no-sync python scripts/banc_projets/puissance_projets.py --projet Kwata

Les fichiers, leurs points et leur vérité sont les vrais ; les scores sont inventés, comme dans
`scripts/banc_blanci/puissance.py` : score = d × positif + effet du point + effet du fichier +
bruit propre à la tête, deux têtes qui partagent 80 % de leur variance parce qu'elles entendent le
même son. On en tire l'erreur type de l'AP d'une tête et celle de l'écart entre deux têtes, puis le
plus petit écart vu quatre fois sur cinq (loi normale) : (z + 0,84) erreurs types, z = 1,96 pour
une comparaison seule, et z de Bonferroni (premier pas de Holm) pour 79. Sortie : puissance.json.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import analyser_projets as AP
import numpy as np
import pandas as pd
import projets as P

SIMULATIONS, TIRAGES = 20, 300
D = 2.0
VARIANCE_POINT, VARIANCE_FICHIER = 0.3, 0.5
COMPARAISONS = 79  # première vague : 78 têtes et la seconde sortie de Perch


def simuler(e: pd.DataFrame, simulations: int = SIMULATIONS, tirages: int = TIRAGES) -> dict:
    from scipy.stats import norm

    jeux = sorted(set(e["jeu"]))
    y, jeu = e["y"].to_numpy(), e["jeu"].to_numpy()
    point = pd.factorize(e["point"])[0]
    t = AP.tirer(e, tirages, seed=1)
    seules, ecarts, niveaux = [], [], []
    for k in range(simulations):
        rng = np.random.default_rng([7, k])
        commun = (np.sqrt(VARIANCE_POINT) * rng.normal(size=point.max() + 1)[point]
                  + np.sqrt(VARIANCE_FICHIER) * rng.normal(size=len(e)))  # fmt: skip
        propre = np.sqrt(1 - VARIANCE_POINT - VARIANCE_FICHIER) * rng.normal(size=(2, len(e)))
        a, b = (AP.principale(AP.ap_tirees(y, D * y + commun + x, jeu, jeux, t), jeux)
                for x in propre)  # fmt: skip
        seules.append(np.nanstd(a, ddof=1))
        ecarts.append(np.nanstd(a - b, ddof=1))
        niveaux.append(np.nanmean(a))
    n = e[e["y"] == 1].groupby("point").size().to_numpy(dtype=float)
    se = float(np.mean(ecarts))
    return {
        "fichiers": len(e), "positifs": int(y.sum()), "points_positifs": len(n),
        "points_positifs_efficaces": round(float(n.sum() ** 2 / (n**2).sum()), 1),
        "ap_simulee": round(float(np.mean(niveaux)), 2),
        "demi_intervalle_ap": round(1.96 * float(np.mean(seules)), 3),
        "erreur_type_ecart": round(se, 3),
        "ecart_detectable_seul": round((1.96 + 0.84) * se, 3),
        "ecart_detectable_holm": round((float(norm.ppf(1 - 0.025 / COMPARAISONS)) + 0.84) * se, 3),
        "simulations": simulations, "tirages": tirages,
    }  # fmt: skip


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--projet", required=True, choices=P.PROJETS)
    ap.add_argument("--sortie", type=Path, default=P.SORTIE)
    a = ap.parse_args()
    P.console_utf8()
    e = P.fichiers(a.projet, a.sortie)
    r = simuler(e[e["note"]])
    P.C.ecrire_json(P.dossier(a.projet, a.sortie) / "puissance.json", r)
    print(a.projet, r)


if __name__ == "__main__":
    main()
