"""Ce que chaque option couvre du corpus : campagnes, points d'écoute, heures, pluie.

    uv run --no-sync python scripts/jeux_v2/couverture.py      (moins d'une minute)

Part du corpus : enregistrements des campagnes où l'option a au moins un point d'écoute de test,
divisés par ceux du corpus (107 266). La pluie vient du marqueur du point 7 (logit « Rain » de Perch
2.0, jamais validé à l'oreille), lu dans `rapports/structure_acoustique/`. Lit la file proposée
(`tirer_file.py`). Écrit `resultats/couverture.csv`.
"""

from __future__ import annotations

import sys

import commun_jeux as J
import numpy as np
import pandas as pd

sys.path.insert(0, str(J.ROOT / "scripts" / "structure_acoustique"))


def main() -> None:
    import point7_representativite as P7

    cfg, con = J.ouvrir()
    rec = J.enregistrements(con, cfg)
    rec["pluie"] = P7.pluie(rec, cfg) == "pluie"
    v1 = set(J.verite_test(con, rec)["recording_id"])
    file = set(pd.read_csv(J.SORTIES / "file_proposee" / "tirage.csv")["recording_id"])
    neufs = (rec["niveau"] == "hors plan").to_numpy()
    lot1 = set(J.lire_file("lot1")["recording_id"]) | set(J.lire_file("lot2")["recording_id"])
    options = {
        "corpus": np.ones(len(rec), bool),
        "entraînement": rec["recording_id"].isin(lot1).to_numpy(),
        "test_v1": rec["recording_id"].isin(v1).to_numpy(),
        "test_v1 + file proposée": rec["recording_id"].isin(v1 | file).to_numpy(),
        "test_v1 + file + Gabaret et Pai (tous leurs points)": rec["recording_id"]
        .isin(v1 | file)
        .to_numpy()
        | neufs,
    }
    lignes = []
    for nom, m in options.items():
        g = rec[m]
        camp = set(g["campagne"])
        lignes.append(
            {
                "option": nom,
                "enregistrements": len(g),
                "points": g["point"].nunique(),
                "campagnes": len(camp),
                "campagnes_absentes": ", ".join(sorted(set(rec["campagne"]) - camp)),
                "part_corpus_des_campagnes": rec["campagne"].isin(camp).mean(),
                "sous_la_pluie": int(g["pluie"].sum()),
                "part_pluie": g["pluie"].mean(),
                "part_journee": (g["tranche"] == "journee").mean(),
            }
        )
    out = pd.DataFrame(lignes)
    J.ecrire(out, "couverture.csv")
    print(out.round(3).to_string(index=False))


if __name__ == "__main__":
    main()
