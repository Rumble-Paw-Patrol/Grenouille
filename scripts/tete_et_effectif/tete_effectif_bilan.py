"""Applique les règles de PROTOCOLE.md aux essais de `tete_effectif_etude.py`. Écrit dans
`resultats/` : `controle.csv`, `reglages.csv`, `cause.csv`, `cause_resume.csv`, `conseil.csv`,
`grille.csv`, `essais.csv`, `essai_croise.csv`, `ecoutes.csv`, `apres_coup.csv`, `echanges.csv`,
`reserve.csv`.

    uv run --no-sync python scripts/tete_et_effectif/tete_effectif_bilan.py
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ICI = Path(__file__).resolve().parent
RAPPORTS = ICI.parents[1] / "rapports" / "swarm-janvier"  # non versionné
CLES = ["terrain", "part", "graine", "chemin", "ecoutes"]
CAUSE = ("melange", "suite_kit")
RECETTES = ("melange", "suite_kit", "suite_hasard")
# essai -> (essai ou réglage de la comparaison, hypothèse)
COMPARAISONS = {
    "sous100": ("complet", "H1, second essai"),
    "sous100_part": ("sous100", "H2"),
    "points_egaux": ("complet", "H3"),
    "neg_varies": ("neg_moitie", "H4"),
    "neg_hasard": ("complet", "H5"),
}


def resumer_jeux(t: pd.DataFrame) -> pd.DataFrame:
    """Ajoute l'AP moyenne ailleurs (le Vietnam dans sa version recoupée) et la même sans savane."""
    jeux = [c for c in t if c.startswith("chez_")]
    if "chez_vietnam_recoupe" in jeux:
        jeux.remove("chez_vietnam")
    # un jeu absent d'un terrain est vide partout : la moyenne l'ignore
    autres = [c for c in jeux if c != "chez_savane"]
    return t.assign(ailleurs=t[jeux].mean(axis=1), sans_savane=t[autres].mean(axis=1))


def lire(dossier: Path) -> pd.DataFrame:
    """Terrain par terrain : les jeux qui jugent ne sont pas les mêmes."""
    fichiers = sorted(dossier.glob("*.parquet"))
    noms = [p.stem.split("_") for p in fichiers]  # terrain, fréquence, graine
    fait = pd.Series([(t, g) for t, _, g in noms]).value_counts()
    # une graine faite pour une seule des deux fréquences attend l'autre
    parts = [pd.read_parquet(p) for p, (t, _, g) in zip(fichiers, noms, strict=True)
             if fait[(t, g)] == 2]  # fmt: skip
    tables = {}
    for p in parts:
        tables.setdefault(p["terrain"].iloc[0] if len(p) else None, []).append(p)
    return pd.concat([resumer_jeux(pd.concat(v, ignore_index=True))
                      for k, v in tables.items() if k], ignore_index=True)  # fmt: skip


def controler(r: pd.DataFrame, suite: Path) -> pd.DataFrame:
    """Écart aux AP déjà publiées de `scripts/ecoute_guidee`, avec C = 0,001."""
    a = pd.concat([pd.read_csv(p) for p in sorted(suite.glob("*.csv"))], ignore_index=True)
    a = a.rename(columns={"regle": "chemin", "ap_meme": "avant_meme"})
    m = r[r["reglage"].isin(["zero_fixe", "aucun"])].merge(a, on=CLES, suffixes=("", "_avant"))
    lignes = []
    for c in ["meme"] + [c for c in r if c.startswith("chez_") and not c.endswith("_recoupe")]:
        autre = "avant_meme" if c == "meme" else f"ap_{c}"
        for terrain, g in m.groupby("terrain"):
            e = (g[c] - g[autre]).abs().dropna()
            if len(e):
                lignes.append({"terrain": terrain, "jeu": c, "essais": len(e),
                               "ecart_max": e.max()})  # fmt: skip
    return pd.DataFrame(lignes)


def parts_expliquees(r: pd.DataFrame, d: pd.DataFrame, mesure: str, frein: str) -> pd.DataFrame:
    """Une ligne par hypothèse et par cas : perte de 100 à 400 écoutes avec C fixe, gain de l'essai
    sur sa comparaison, part expliquée et répétitions où l'essai gagne. `frein` : « fixe », ou « n »
    pour lire H2 à H5 avec C divisé par l'effectif de l'essai."""
    cas, lignes = ["terrain", "part", "chemin"], []
    tirs = d[(d["frein"] == frein)].groupby([*cas, "graine", "essai"])[mesure].mean().unstack()
    for c, g in r[r["chemin"].isin(CAUSE)].groupby(cas):
        t = g.pivot_table(index=["graine", "ecoutes"], columns="reglage", values=mesure)
        dernier = g["ecoutes"].max()
        t = t.unstack("ecoutes")
        perte = (t["zero_fixe"][100] - t["zero_fixe"][dernier]).dropna()
        gains = {"c_par_effectif": ("zero_fixe", "H1, premier essai",
                                    t["zero_n"][dernier] - t["zero_fixe"][dernier])}  # fmt: skip
        e = tirs.loc[c]
        for essai, (contre, nom) in COMPARAISONS.items():
            if essai == "sous100" and frein != "fixe":
                continue  # à frein constant, cet essai ne change que le hasard du tirage
            gains[essai] = contre, nom, e[essai] - e[contre]
        for essai, (contre, nom, gain) in gains.items():
            gain = gain.dropna()
            lignes.append({
                **dict(zip(cas, c, strict=True)), "mesure": mesure, "frein": frein, "essai": essai,
                "contre": contre, "hypothese": nom, "perte": perte.mean(), "gain": gain.mean(),
                "part_expliquee": gain.mean() / perte.mean() if perte.mean() >= 0.02 else np.nan,
                "gagne": int((gain > 0).sum()), "repetitions": len(gain),
            })  # fmt: skip
    return pd.DataFrame(lignes)


def essai_croise(r: pd.DataFrame, d: pd.DataFrame) -> pd.DataFrame:
    """Jeu par jeu, avec C fixe : AP à 100 écoutes et au dernier palier, puis ce que chaque essai
    regagne au dernier palier. `perd` et `gagne` comptent les répétitions."""
    cas, lignes = ["terrain", "part", "chemin"], []
    r = r[r["chemin"].isin(CAUSE) & (r["reglage"] == "zero_fixe")]
    d = d[d["frein"] == "fixe"]
    for c, g in r.groupby(cas):
        e = d[(d[cas] == list(c)).all(axis=1)]
        for v in [k for k in g if k.startswith("chez_")] + ["ailleurs", "sans_savane", "meme"]:
            if g[v].isna().all():
                continue
            # une répétition arrêtée avant le dernier palier ne compte pas dans la perte
            t = g.pivot(index="graine", columns="ecoutes", values=v)
            t = t[[100, t.columns.max()]].dropna()
            essais = e.pivot_table(index="graine", columns="essai", values=v)
            for essai in ("neg_hasard", "pos100_neg400", "pos400_neg100", "points_egaux"):
                gain = (essais[essai] - essais["complet"]).dropna()
                lignes.append({
                    **dict(zip(cas, c, strict=True)), "jeu": v, "ap_100": t.iloc[:, 0].mean(),
                    "ap_dernier": t.iloc[:, 1].mean(),
                    "perd": int((t.iloc[:, 0] > t.iloc[:, 1]).sum()), "repetitions_perte": len(t),
                    "essai": essai, "gain": gain.mean(), "gagne": int((gain > 0).sum()),
                    "repetitions": len(gain),
                })  # fmt: skip
    return pd.DataFrame(lignes)


def resumer_reserve(t: pd.DataFrame) -> pd.DataFrame:
    """Moyenne par cas et par essai. `mieux_notes` : répétitions où les positifs des cent premières
    écoutes ont une note de Perch médiane plus haute que les nouveaux, sur `avec_nouveaux`."""
    cas = ["terrain", "part", "chemin", "essai"]
    jeux = [c for c in t if c.startswith("chez_")] + ["ailleurs", "sans_savane", "meme"]
    decrit = ["positifs_terrain", "positifs_100", "positifs_dernier", "note_pos_100",
              "note_pos_nouveaux"]  # fmt: skip
    u = t.groupby([*cas, "graine"], sort=False)[["appris", *decrit, *jeux]].mean()
    u["mieux_notes"] = u["note_pos_100"] > u["note_pos_nouveaux"]
    u["avec_nouveaux"] = u["note_pos_nouveaux"].notna()
    u["repetitions"] = 1
    regle = {c: "mean" for c in ["appris", *decrit, *jeux]}
    regle |= {c: "sum" for c in ("mieux_notes", "avec_nouveaux", "repetitions")}
    return u.groupby(cas, sort=False).agg(regle).reset_index()


def conclure_cause(t: pd.DataFrame) -> str:
    """Règle du protocole, sur les quatre cas du Belize."""
    if len(t) != 4:
        raise ValueError(f"{len(t)} cas au lieu de 4")
    fort = (t["part_expliquee"] >= 0.5) & (t["gagne"] >= 0.75 * t["repetitions"])
    if fort.sum() >= 3:
        return "retenue"
    return "contribue" if (t["part_expliquee"] >= 0.25).sum() >= 3 else "non retenue"


def conseiller(r: pd.DataFrame) -> pd.DataFrame:
    """Gain de chaque réglage sur C fixe au dernier palier de chaque terrain, moyenne de toutes les
    fréquences et façons d'écouter, puis les quatre critères du protocole."""
    r = r[r["chemin"].isin(RECETTES) & ~r["reglage"].str.startswith("grille")]
    # dernier palier possible de CHAQUE répétition : 400, ou 200 si son terrain est petit
    dernier = r.groupby(["terrain", "part", "graine"])["ecoutes"].transform("max")
    r = r[r["ecoutes"] == dernier].set_index([*CLES, "reglage"])
    mesures = ["ailleurs", "sans_savane", "meme"]
    fixe = r.xs("zero_fixe", level="reglage")[mesures]
    gain = r[mesures].sub(fixe).groupby(["reglage", "terrain", "part", "chemin"]).mean()
    t = gain.groupby(["reglage", "terrain"]).mean().unstack("terrain")
    sortie = pd.DataFrame({f"{m}_{k}": t[m][k] for m in ("ailleurs", "meme") for k in t[m]})
    sortie["belize_sans_savane"] = t["sans_savane"]["belize"]
    sortie["gain_moyen"] = t["ailleurs"].mean(axis=1)
    sortie["critere_1"] = (t["ailleurs"] >= 0.02).sum(axis=1) >= 2
    sortie["critere_2"] = (t["ailleurs"] >= -0.02).all(axis=1)
    sortie["critere_3"] = (t["meme"] >= -0.02).all(axis=1)
    sortie["critere_4"] = sortie["belize_sans_savane"] > 0
    sortie["gagne"] = sortie[[f"critere_{i}" for i in range(1, 5)]].all(axis=1)
    return sortie.reset_index().sort_values("gain_moyen", ascending=False)


def rang_de_simplicite(reglage: str) -> int:
    """« C divisé » de la logistique d'abord, puis les rangs, puis la tête partant de Perch."""
    return {"zero_n": 0, "zero_choisi": 9}.get(reglage, 1 if reglage.startswith("rangs") else 2)


def conseil(t: pd.DataFrame) -> str | None:
    """Le réglage conseillé, ou None si aucun ne gagne."""
    g = t[t["gagne"] & ~t["reglage"].isin(["perch_seul", "zero_fixe"])]
    if g.empty:
        return None
    proches = g[g["gain_moyen"] >= g["gain_moyen"].max() - 0.01]
    return min(proches["reglage"], key=rang_de_simplicite)


def main(argv: list[str] | None = None) -> None:
    a = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    a.add_argument("--essais", type=Path, default=RAPPORTS / "tete-et-effectif")
    a.add_argument("--suite", type=Path, default=RAPPORTS / "ecoute-guidee" / "suite")
    a.add_argument("--sortie", type=Path, default=ICI / "resultats")
    o = a.parse_args(argv)
    r, d = lire(o.essais / "reglages"), lire(o.essais / "diagnostics")

    def ecrire(t, nom):
        t.round(4).to_csv(o.sortie / nom, index=False, lineterminator="\n")
        return t

    print(ecrire(controler(r, o.suite), "controle.csv").to_string())
    valeurs = [c for c in r if c.startswith("chez_")] + ["ailleurs", "sans_savane", "meme"]
    cas = ["terrain", "part", "chemin", "ecoutes"]
    # seules les répétitions qui vont jusqu'au dernier palier du terrain, comme `suite.csv`
    complet = r.groupby(["terrain", "part", "graine"])["ecoutes"].transform("max")
    r2 = r[complet == r.groupby("terrain")["ecoutes"].transform("max")]
    m = r2.groupby([*cas, "reglage"]).agg(**{v: (v, "mean") for v in valeurs},
                                          C_median=("C", "median"),
                                          repetitions=("graine", "nunique"))  # fmt: skip
    m = m.reset_index()
    grille = m["reglage"].str.startswith("grille")
    ecrire(m[~grille], "reglages.csv")
    ecrire(m[grille].drop(columns="reglage"), "grille.csv")
    decrit = ["positifs", "points_pos", "points_neg", "cosinus_neg", "cosinus_pos",
              "cosinus_pos_neg"]  # fmt: skip
    ecrire(r2[r2["reglage"].isin(["zero_fixe", "aucun"])].groupby(cas)[decrit].mean()
           .reset_index(), "ecoutes.csv")  # fmt: skip
    ecrire(d.groupby([*cas, "essai", "frein"])[["appris", "positifs", *valeurs]].mean()
           .reset_index(), "essais.csv")  # fmt: skip
    cause = pd.concat([parts_expliquees(r, d, v, f) for v in ("ailleurs", "sans_savane")
                       for f in ("fixe", "n")], ignore_index=True)  # fmt: skip
    ecrire(cause, "cause.csv")
    ecrire(essai_croise(r, d), "essai_croise.csv")
    if (o.essais / "apres_coup").exists():
        t = lire(o.essais / "apres_coup")
        colonnes = ["appris", *(v for v in valeurs if v in t)]
        t = t.groupby(["terrain", "part", "chemin", "ecoutes", "tete", "essai"])[colonnes].mean()
        ecrire(t.reset_index(), "apres_coup.csv")
    if (o.essais / "echanges").exists():
        t = lire(o.essais / "echanges")
        colonnes = ["appris", *decrit, *(v for v in valeurs if v in t)]
        t = t.groupby(["terrain", "part", "chemin", "essai"], sort=False)[colonnes].mean()
        ecrire(t.reset_index(), "echanges.csv")
    if (o.essais / "reserve").exists():
        ecrire(resumer_reserve(lire(o.essais / "reserve")), "reserve.csv")
    b = cause[cause["terrain"] == "belize"]
    resume = [{"mesure": v, "frein": f, "essai": e, "hypothese": g["hypothese"].iloc[0],
               "part_min": g["part_expliquee"].min(), "part_moyenne": g["part_expliquee"].mean(),
               "part_max": g["part_expliquee"].max(), "conclusion": conclure_cause(g)}
              for (v, f, e), g in b.groupby(["mesure", "frein", "essai"])]  # fmt: skip
    print(ecrire(pd.DataFrame(resume), "cause_resume.csv").round(2).to_string())
    c = ecrire(conseiller(r), "conseil.csv")
    print(c.round(3).to_string())
    print("conseil :", conseil(c))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    main()
