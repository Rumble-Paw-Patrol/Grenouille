"""Ce que test_v1 peut mesurer (point A du chantier).

    uv run --no-sync python scripts/jeux_v2/diagnostic.py      (moins d'une minute)

Écrit dans `scripts/jeux_v2/resultats/` :

- `effectifs.csv` : écoutes, positifs, douteux et points d'écoute positifs, par jeu et par niveau,
  en extraits de 30 s et en enregistrements ;
- `largeurs.csv` : rappel, AP et prévalence de test_v1 avec leurs intervalles, par niveau. Le
  détecteur jugé est le score auxiliaire (`strates.py`), la moyenne de trois têtes logistiques.
  Les enregistrements douteux ne sont pas jugés. Le résultat ne sert à aucun choix. Seuil : celui
  qui trouve 80 % des extraits positifs de l'entraînement, chaque point étant noté par une tête qui
  ne l'a pas appris. C'est la largeur qui se lit, pas la valeur ;
- `largeurs_theoriques.csv` : largeur de l'intervalle d'un rappel selon le nombre de positifs et
  de points d'écoute où ils se trouvent.
"""

from __future__ import annotations

import commun_jeux as J
import estimateur as E
import numpy as np
import pandas as pd
import strates as T
from scipy import stats

RHO = (0.0, 0.1, 0.3)  # ressemblance des détections d'un même point (0 : aucune)


def effectifs(con, rec: pd.DataFrame) -> pd.DataFrame:
    derniers = J.ecoutes(con)
    d = pd.concat([J.apparier(f, derniers) for f in J.FILES_TRAIN])
    d = d[["recording_id", "start_s", "file"]].assign(end_s=d["start_s"] + J.EXTRAIT_S)
    # Le test en extraits de 30 s, comme au jugement : une écoute de 120 s en fait quatre.
    test = J.en_extraits(J.verite_test(con, rec)["recording_id"]).assign(file="test_v1")
    d = pd.concat([d, test], ignore_index=True)
    d["y"] = J.verite_extraits(d, *J.annotations(con))
    d["pos"] = d["y"] == 1
    # Le contrôle qualité a écarté depuis quelques enregistrements écoutés : ils ne comptent pas.
    d = d.merge(rec[["recording_id", "point", "niveau", "campagne"]], on="recording_id")
    groupes = [("Entraînement", d["file"].isin(J.FILES_TRAIN)), ("Test v1", d["file"] == "test_v1")]
    groupes += [
        (J.NOMS_NIVEAUX[n], (d["file"] == "test_v1") & (d["niveau"] == n)) for n in J.NIVEAUX_TEST
    ]
    lignes = []
    for nom, masque in groupes:
        g, p = d[masque], d[masque & d["pos"]]
        entier = J.reunir_extraits(g["y"], g["recording_id"])
        lignes.append(
            {
                "jeu": nom,
                "extraits": len(g),
                "extraits_positifs": len(p),
                "extraits_douteux": int((g["y"] < 0).sum()),
                "enregistrements": g["recording_id"].nunique(),
                "enregistrements_positifs": p["recording_id"].nunique(),
                "enregistrements_douteux": int((entier < 0).sum()),
                "points": g["point"].nunique(),
                "points_positifs": p["point"].nunique(),
                "campagnes_positives": p["campagne"].nunique(),
            }
        )
    return pd.DataFrame(lignes)


def largeur(rappel: float, n: int, points: int, rho: float) -> tuple[float, float, float]:
    """(effectif efficace, bas, haut) pour `n` positifs répartis également sur `points` points
    d'écoute, `rho` étant la corrélation des détections d'un même point (Kish, 1965)."""
    n_eff = n / (1 + (n / points - 1) * rho)
    k = rappel * n_eff
    return n_eff, stats.beta.ppf(0.025, k, n_eff - k + 1), stats.beta.ppf(0.975, k + 1, n_eff - k)


def main() -> None:
    cfg, con = J.ouvrir()
    rec = J.enregistrements(con, cfg)
    eff = effectifs(con, rec)
    J.ecrire(eff, "effectifs.csv")
    print(eff.to_string(index=False))

    cal = pd.read_parquet(J.SORTIES / "calibration.parquet")
    train_pos = cal[(cal["jeu"] == J.TRAIN) & (cal["y"] == 1)]
    seuil = float(train_pos["score"].quantile(0.2))
    t = J.verite_test(con, rec).merge(T.lire_scores(), on="recording_id")
    t = t[t["score"].notna() & (t["y"] >= 0)]
    lignes = []
    for nom, garde in [("test_v1 entier", np.ones(len(t), bool))] + [
        (J.NOMS_NIVEAUX[n], (t["niveau"] == n).to_numpy()) for n in J.NIVEAUX_TEST
    ]:
        g = t[garde]
        y, s, pi = g["pos"].to_numpy(), g["score"].to_numpy(), g["prob_tirage"].to_numpy()
        base = {
            "niveau": nom,
            "enregistrements": len(g),
            "positifs": int(y.sum()),
            "points_positifs": g.loc[g["pos"], "point"].nunique(),
        }
        for par, blocs in (("strate", g["strate"]), ("point", g["point"])):
            for mesure, m in (
                ("rappel", E.rappel(y, s > seuil, pi, blocs, par)),
                ("prévalence", E.prevalence(y, pi, blocs, par)),
            ):
                lignes.append(
                    {
                        **base,
                        "mesure": mesure,
                        "par": par,
                        "valeur": m.valeur,
                        "bas": m.bas,
                        "haut": m.haut,
                        "n_efficace": m.n_efficace,
                    }
                )
        if y.any():
            v, bas, haut = E.intervalle_ap(y, s, pi, g["point"])
            lignes.append(
                {
                    **base,
                    "mesure": "AP",
                    "par": "point",
                    "valeur": v,
                    "bas": bas,
                    "haut": haut,
                    "n_efficace": np.nan,
                }
            )
    lar = pd.DataFrame(lignes)
    J.ecrire(lar, "largeurs.csv")
    print(f"seuil {seuil:.2f}\n{lar.round(3).to_string(index=False)}")

    theo = [
        {
            "rappel": 0.8,
            "positifs": n,
            "points": k,
            "rho": rho,
            **dict(zip(("n_efficace", "bas", "haut"), largeur(0.8, n, k, rho), strict=True)),
        }
        for n in (3, 10, 24, 40, 60, 100)
        for k in (2, 5, 10, 20)
        if k <= n
        for rho in RHO
    ]
    J.ecrire(pd.DataFrame(theo), "largeurs_theoriques.csv")


if __name__ == "__main__":
    main()
