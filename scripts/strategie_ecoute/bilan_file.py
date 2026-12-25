"""Après l'écoute de la file proposée : le score a-t-il aidé à trouver des chants ?

    uv run --no-sync python scripts/strategie_ecoute/bilan_file.py              # après l'écoute
    uv run --no-sync python scripts/strategie_ecoute/bilan_file.py --fiabilite  # sûreté de la règle

Compare les deux parts de la même file, « scores » et « plan », dans la même unité :
l'enregistrement entier. La présence des lots 1 et 2 ne peut pas servir de repère : elle est comptée
par extrait de 30 s, et un enregistrement de 2 minutes a plus de chances de contenir un chant.

Lecture seule. Seules les écoutes de la file sont visibles (`commun_strategie.masquer`). Tant que la
file n'est pas écoutée en entier, seul l'avancement est donné. Positif : intervalle encore valable,
A. blanci sûr (`commun_jeux.verite_extraits`).

`--fiabilite` ne lit aucune écoute : il tire au sort des files de même composition, d'après la
présence par campagne de `resultats/vivier.csv`, et compte les verdicts faux. Un enregistrement vaut
`k` extraits de 30 s indépendants : 1 si le chant dure 2 minutes ou n'est jamais là, 4 si les quatre
extraits n'ont aucun lien. La vérité est entre les deux.
"""

from __future__ import annotations

import argparse

import commun_strategie as C
import numpy as np
import pandas as pd

J = C.J
TOLERANCE_S = 1.0


def comparer(part: pd.Series, y: np.ndarray) -> tuple[pd.DataFrame, bool]:
    """(effectifs par part, vrai si la part « scores » a une plus forte proportion de positifs)."""
    t = pd.DataFrame({"part": np.asarray(part), "positif": y == 1, "douteux": y == -1})
    t = t.groupby("part").agg(
        enregistrements=("positif", "size"),
        positifs=("positif", "sum"),
        douteux=("douteux", "sum"),
        proportion=("positif", "mean"),
    )
    return t, bool(t.loc["scores", "proportion"] > t.loc["plan", "proportion"])


def fiabilite(tirage: pd.DataFrame, presence: pd.Series, n: int = 20_000) -> pd.DataFrame:
    """Part des files tirées au sort où la règle dit « le score n'a pas aidé ». `effet` : par
    combien le score multiplie la présence dans sa part (1 : score inutile)."""
    rng = np.random.default_rng(0)
    q = tirage["campagne"].map(presence).to_numpy(dtype=float)
    s = (tirage["part"] == "scores").to_numpy()
    lignes = []
    for k in (1, 2, 4):
        base = 1 - (1 - q) ** k
        for effet in (1, 1.5, 2):
            p = np.where(s, np.minimum(effet * base, 0.95), base)
            tire = rng.random((n, len(p))) < p
            non = tire[:, s].mean(axis=1) <= tire[:, ~s].mean(axis=1)
            lignes.append({"k": k, "effet": effet, "positifs": p.sum(), "pas_aide": non.mean()})
    return pd.DataFrame(lignes)


def seuil_non_atteint(
    tirage: pd.DataFrame, presence: pd.Series, ecoutes: int = 40, seuil: int = 4, n: int = 20_000
) -> pd.DataFrame:
    """Part des files, tirées avec un score inutile, où `ecoutes` enregistrements pris au hasard
    donnent moins de `seuil` positifs : dit pourquoi un seuil fixe ne juge pas le score."""
    rng = np.random.default_rng(0)
    q = tirage["campagne"].map(presence).to_numpy(dtype=float)
    lignes = []
    for k in (1, 2, 4):
        pris = rng.random((n, len(q))).argsort(axis=1)[:, :ecoutes]
        positifs = (rng.random((n, ecoutes)) < (1 - (1 - q) ** k)[pris]).sum(axis=1)
        lignes.append({"k": k, "sous_le_seuil": (positifs < seuil).mean()})
    return pd.DataFrame(lignes)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--fiabilite", action="store_true", help="sûreté de la règle, sans écoute")
    args = ap.parse_args()
    tirage = pd.read_csv(C.SORTIES / "file_proposee" / "tirage.csv", dtype={"recording_id": str})
    if args.fiabilite:
        v = pd.read_csv(C.RESULTATS / "vivier.csv").set_index("campagne")
        for nom in ("presence", "presence_ponderee"):
            print(nom, "\n", fiabilite(tirage, v[nom]).round(3).to_string(index=False))
            print("moins de 4 positifs sur 40 avec un score inutile")
            print(seuil_non_atteint(tirage, v[nom]).round(3).to_string(index=False))
        return
    from mesurer import secondes_ecoutees

    _, con = J.ouvrir()
    C.masquer(con, tirage["recording_id"])
    lus, iv = J.annotations(con)
    secondes = secondes_ecoutees(lus).reindex(tirage["recording_id"]).fillna(0)
    faits = int((secondes >= len(J.DEBUTS) * J.EXTRAIT_S - TOLERANCE_S).sum())
    print(f"{faits} enregistrements écoutés en entier sur {len(tirage)}")
    if faits < len(tirage):
        print("Comparaison donnée quand toute la file est écoutée.")
        return
    e = J.en_extraits(tirage["recording_id"])
    y = J.reunir_extraits(pd.Series(J.verite_extraits(e, lus, iv)), e["recording_id"])
    t, aide = comparer(tirage["part"], y.reindex(tirage["recording_id"]).to_numpy())
    print(t.round(3).to_string())
    print("Le score a aidé." if aide else "Le score n'a pas aidé : revoir la règle.")


if __name__ == "__main__":
    main()
