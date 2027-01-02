"""Résume le rejeu (`rejouer.py`) et applique les décisions du PROTOCOLE.md.

    uv run --no-sync python scripts/nouvelle_cible/resumer.py [--methode <méthode retenue>]

Écrit `resultats/premier_tour.csv`, `resultats/second_tour.csv` et `resultats/decisions.md` à
côté de ce fichier : des moyennes par jeu public, ni nom de fichier, ni lieu, ni date.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd
import recherche as R
from rejouer import JEUX_LIEUX, PERCH, SORTIE

RESULTATS = Path(__file__).resolve().parent / "resultats"
# Publication de chaque jeu noté : les deux hardRain n'en font qu'une.
PUBLICATION = {"hardrain-bresil": "hardrain", "hardrain-java": "hardrain"}
K_DECISION = (3, 5, 10)
# Ses « points » sont des morceaux d'une même séance de tir ou d'une même date d'orage : en prendre
# trois ne varie pas le lieu (scripts/seuils_projets/points_savane.py).
SANS_POINTS = ("savane",)


def lire(dossier: Path) -> pd.DataFrame:
    parts = [pd.read_parquet(f) for f in sorted(dossier.glob("*.parquet"))]
    if not parts:
        raise SystemExit(f"Erreur : aucun résultat dans {dossier} : lancer rejouer.py")
    return pd.concat(parts, ignore_index=True)


def resume_premier(t: pd.DataFrame) -> pd.DataFrame:
    """Moyenne et centiles 10 et 90 des tirages, par jeu, encodeur, situation, méthode et k."""
    g = t.groupby(["projet", "jeu", "encodeur", "situation", "methode", "k"])
    out = g.agg(
        tirages=("tirage", "nunique"), fichiers=("n_fichiers", "median"),
        positifs=("n_positifs", "median"), sur_50=("trouves_50", "mean"),
        sur_50_bas=("trouves_50", lambda x: x.quantile(0.1)),
        sur_50_haut=("trouves_50", lambda x: x.quantile(0.9)),
        sur_10=("trouves_10", "mean"), sur_10_bas=("trouves_10", lambda x: x.quantile(0.1)),
        sur_10_haut=("trouves_10", lambda x: x.quantile(0.9)), points=("points_50", "mean"),
    )  # fmt: skip
    return out.reset_index().round(3)


def par_publication(r: pd.DataFrame, valeur: str) -> pd.Series:
    """Moyenne de `valeur` par projet, publication et méthode : jeux d'une publication moyennés."""
    r = r.assign(publication=r["jeu"].map(PUBLICATION).fillna(r["jeu"]))
    par_jeu = r.groupby(["projet", "publication", "jeu", "methode"])[valeur].mean()
    return par_jeu.groupby(["projet", "publication", "methode"]).mean()


def choisir_methode(moyennes: pd.Series, marge: float = 1.0) -> str:
    """Décision 1 : la plus simple des méthodes à moins d'un positif de la meilleure."""
    meilleure = moyennes[list(R.METHODES)].max()
    return next(m for m in R.METHODES if meilleure - moyennes[m] < marge)


def selon_donneur(t: pd.DataFrame, methode: str, k: int = 5) -> pd.DataFrame:
    """Sons trouvés, par jeu cherché (lignes) et jeu d'où viennent les exemples (colonnes)."""
    t = t[(t["encodeur"] == PERCH) & (t["situation"] == "rare") & (t["k"] == k)]
    t = t[t["methode"] == methode]
    return t.pivot_table(index="jeu", columns="donneur", values="trouves_50")


def ecarts_points(t: pd.DataFrame) -> pd.DataFrame:
    """Sons trouvés avec un point ou trois, par jeu donneur (moyenne des jeux où l'on cherche)."""
    g = t.groupby(["donneur", "jeu", "points"])["trouves_50"].mean().unstack("points")
    g = g.groupby("donneur")[["un", "trois"]].mean()
    return g.assign(ecart=g["trois"] - g["un"])


def student(ecarts: np.ndarray, niveau: float = 0.95) -> tuple[float, float, float]:
    """(moyenne, bornes) : intervalle de Student, un écart par publication."""
    from scipy.stats import t as loi

    x = np.asarray(ecarts, float)
    marge = loi.ppf(0.5 + niveau / 2, len(x) - 1) * x.std(ddof=1) / np.sqrt(len(x))
    return float(x.mean()), float(x.mean() - marge), float(x.mean() + marge)


def fr(x: float, d: int = 1) -> str:
    return f"{x:.{d}f}".replace(".", ",")


def borne(x: float) -> str:
    """Deux décimales près de zéro : « -0,0 » cacherait de quel côté est la borne."""
    return fr(x, 2 if 0 < abs(x) < 0.05 else 1)


def tableau(t: pd.DataFrame, d: int = 1) -> str:
    tete = [t.index.name or "", *map(str, t.columns)]
    lignes = ["| " + " | ".join(tete) + " |", "|" + "---|" * len(tete)]
    for nom, ligne in t.iterrows():
        cases = ["—" if pd.isna(x) else fr(x, d) for x in ligne]
        lignes.append("| " + " | ".join([str(nom), *cases]) + " |")
    return "\n".join(lignes)


def rediger(
    r: pd.DataFrame, second: pd.DataFrame | None, methode: str | None,
    quotas: pd.DataFrame | None = None, sources: pd.DataFrame | None = None,
    brut: pd.DataFrame | None = None, points: pd.DataFrame | None = None,
) -> str:  # fmt: skip
    perch = r[r["encodeur"] == PERCH]
    rare = perch[(perch["situation"] == "rare") & ~perch["methode"].str.contains("variee")]
    texte = ["# Rejeu : chiffres et décisions", "",
             "Écrit par `resumer.py`. Sons trouvés en 50 écoutes, sauf mention. Protocole : "
             "[PROTOCOLE.md](../PROTOCOLE.md).", ""]  # fmt: skip

    d1 = par_publication(rare[rare["k"].isin(K_DECISION)], "sur_50").unstack("methode")
    d1 = d1[[m for m in R.METHODES if m in d1]]
    moyennes = d1.mean()
    retenue = methode or choisir_methode(moyennes)
    t = d1.droplevel("projet").T.assign(moyenne=moyennes).rename_axis("Méthode")
    texte += ["## 1. Méthode (cas rare : 5 %, moyenne de 3, 5 et 10 exemples)", "", tableau(t), "",
              f"Retenue : **{retenue}**.", ""]  # fmt: skip

    k10 = pd.concat([rare[rare["k"] == 10], rare[rare["k"] == 0]])
    d2 = par_publication(k10, "sur_50").unstack("methode")
    ecart, bas, haut = student((d2["perch"] - d2[retenue]).to_numpy())
    t = d2.droplevel("projet")[["hasard", *R.METHODES, "perch"]].T.rename_axis("Méthode")
    texte += ["## 2. Dix exemples, ou la sortie de Perch", "",
              tableau(t.assign(moyenne=t.mean(axis=1))), "",
              f"Perch moins {retenue} : {fr(ecart)} sons sur 50 [{fr(bas)} ; {fr(haut)}] "
              f"(Student, {len(d2)} publications).", ""]  # fmt: skip

    texte += ["## Selon le nombre d'exemples", ""]
    for situation in ("rare", "tres_rare", "tel_quel", "interne"):
        for mesure in ("sur_50", "sur_10"):
            s = perch[(perch["situation"] == situation) & perch["methode"].isin(
                [retenue, "hasard", "perch"])]  # fmt: skip
            if s.empty:
                continue
            s = s.assign(colonne=np.where(s["k"] == 0, s["methode"], s["k"].astype(str)))
            c = s.pivot_table(index="jeu", columns="colonne", values=mesure, sort=False)
            ordre = ["hasard", *[str(k) for k in (1, 3, 5, 10, 30)], "perch"]
            c = c[[x for x in ordre if x in c]].rename_axis("Jeu")
            n = s.groupby("jeu")[["fichiers", "positifs"]].median()
            texte += [f"### {situation}, {mesure}", "", tableau(c.join(n)), ""]

    if brut is not None:
        t = selon_donneur(brut, retenue).rename_axis("Jeu où l'on cherche")
        titre = "## Selon le jeu d'où viennent les exemples (rare, 5 exemples)"
        texte += [titre, "", tableau(t), ""]
    if sources is not None:
        s = sources.assign(
            jeu=sources["jeu"].map(PUBLICATION).fillna(sources["jeu"]),
            rate=100 * (sources["trouves_50"] <= 2),
        )
        g = s.groupby(["methode", "sources", "jeu"])[["trouves_50", "rate"]].mean()
        ecarts = g["trouves_50"].unstack("sources")
        ecarts = (ecarts["trois"] - ecarts["une"]).loc[retenue if retenue in s["methode"].values
                                                       else "moyenne"]  # fmt: skip
        g = g.groupby(level=["methode", "sources"]).mean()
        g.index = [f"{m}, {n} source{'s' if n == 'trois' else ''}" for m, n in g.index]
        g.columns = ["sons sur 50", "tirages presque ratés, %"]
        e, b, h = student(ecarts.to_numpy())
        texte += ["## Six exemples : une source, ou trois (essai ajouté)", "",
                  tableau(g.rename_axis("Méthode")), "",
                  f"Trois sources moins une : {fr(e)} sons sur 50 [{fr(b)} ; {fr(h)}] (Student, "
                  f"{len(ecarts)} publications).", ""]  # fmt: skip

    if points is not None:
        points = points[~points["donneur"].isin(SANS_POINTS)]
        g = ecarts_points(points).rename_axis("Jeu donneur")
        t = g.rename(columns={"un": "un point", "trois": "trois points", "ecart": "écart"})
        titre = "## Six exemples d'un même jeu : un point, ou trois (essai ajouté)"
        note = "Sans la savane comme jeu donneur : ses points ne sont pas des lieux."
        texte += [titre, "", note, "", tableau(t), ""]
        groupes = {
            "tous les donneurs": g,
            "donneurs où le point est un vrai lieu": g[g.index.isin(JEUX_LIEUX)],
        }
        for quoi, h in groupes.items():
            par_pub = h["ecart"].groupby(lambda x: PUBLICATION.get(x, x)).mean()
            if len(par_pub) < 2:
                continue
            e, b, s = student(par_pub.to_numpy())
            ic = f"[{borne(b)} ; {borne(s)}]"
            phrase = f"Trois points moins un, {quoi} : {fr(e)} sons sur 50 {ic}"
            texte += [f"{phrase} (Student, {len(par_pub)} publications donneuses).", ""]
        couples = len(points[["donneur", "jeu"]].drop_duplicates())
        texte += [f"{couples} couples (jeu donneur, jeu où l'on cherche), non indépendants.", ""]

    v = perch[(perch["situation"] == "rare") & (perch["k"] == 5)]
    v = v.set_index(["jeu", "methode"])[["sur_50", "points"]]
    if (variees := v[v.index.get_level_values(1) == retenue + "+variee"]).size:
        lignes = {}
        for jeu in variees.index.get_level_values(0):
            a, b = v.loc[(jeu, retenue)], v.loc[(jeu, retenue + "+variee")]
            lignes[jeu] = {"sons, sans": a["sur_50"], "sons, avec": b["sur_50"],
                           "points, sans": a["points"], "points, avec": b["points"]}  # fmt: skip
        t = pd.DataFrame(lignes).T.rename_axis("Jeu")
        somme = t.sum()
        perte = 100 * (1 - somme["sons, avec"] / somme["sons, sans"])
        garde = perte < 10 and somme["points, avec"] > somme["points, sans"]
        texte += ["## 3. Varier les points d'écoute (5 exemples)", "", tableau(t), "",
                  f"Perte de sons : {fr(perte)} %. Variété {'gardée' if garde else 'refusée'}.",
                  ""]  # fmt: skip

    if quotas is not None:
        par_jeu = quotas.groupby(["jeu", "quota"])[["trouves_50", "points_50"]].mean().unstack()
        t = par_jeu.mean().unstack(0).rename(
            columns={"trouves_50": "sons", "points_50": "points d'écoute avec le son"}
        )  # fmt: skip
        t["perte de sons, %"] = 100 * (1 - t["sons"] / t["sons"].iloc[-1])
        texte += ["### Limites plus larges (essai ajouté, moyenne des trois jeux)", "",
                  tableau(t.rename_axis("Extraits au plus par point")), ""]  # fmt: skip

    if second is not None:
        s = second.groupby(["jeu", "methode"])[["premier", "second"]].mean().reset_index()
        t = s.pivot(index="methode", columns="jeu", values="second")
        publications = t.T.groupby(lambda j: PUBLICATION.get(j, j)).mean().T
        premier = s.groupby("jeu")["premier"].first()
        t.loc["(premier tour)"] = premier
        t["moyenne"] = publications.mean(axis=1)
        texte += ["## 4. Second tour (5 exemples, 50 écoutes de plus)", "",
                  tableau(t.rename_axis("Façon")), ""]  # fmt: skip

    autres = r[(r["situation"] == "rare") & r["k"].isin(K_DECISION) & (r["methode"] == retenue)]
    if autres["encodeur"].nunique() > 1:
        t = autres.pivot_table(index="jeu", columns="encodeur", values="sur_50")
        texte += ["## Autres encodeurs (même méthode, 3, 5 et 10 exemples)", "",
                  tableau(t.rename_axis("Jeu")), ""]  # fmt: skip

    kwata = perch[(perch["projet"] == "Kwata")]
    if len(kwata):
        t = kwata.assign(colonne=kwata["jeu"] + ", " + kwata["k"].astype(str))
        t = t.pivot_table(index="methode", columns="colonne", values="sur_10", sort=False)
        texte += ["## Kwata : sons d'atèles parmi les 10 premiers", "",
                  tableau(t.rename_axis("Méthode")), ""]  # fmt: skip
    return "\n".join(texte)


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--entree", type=Path, default=SORTIE)
    p.add_argument("--sortie", type=Path, default=RESULTATS)
    p.add_argument("--methode", choices=R.METHODES, help="défaut : celle que choisit la règle")
    a = p.parse_args(argv)
    brut = lire(a.entree / "premier")
    premier = resume_premier(brut)
    a.sortie.mkdir(parents=True, exist_ok=True)
    premier.to_csv(a.sortie / "premier_tour.csv", index=False, lineterminator="\n")
    second = None
    if (a.entree / "second").is_dir():
        second = lire(a.entree / "second")
        g = second.groupby(["projet", "jeu", "methode"])[["premier", "second", "n_positifs"]]
        g.mean().round(3).reset_index().to_csv(
            a.sortie / "second_tour.csv", index=False, lineterminator="\n"
        )
    quotas = lire(a.entree / "quotas") if (a.entree / "quotas").is_dir() else None
    sources = lire(a.entree / "sources") if (a.entree / "sources").is_dir() else None
    points = lire(a.entree / "points") if (a.entree / "points").is_dir() else None
    texte = rediger(premier, second, a.methode, quotas, sources, brut, points)
    (a.sortie / "decisions.md").write_text(texte + "\n", encoding="utf-8", newline="\n")
    print(f"écrit : {a.sortie / 'decisions.md'}")


if __name__ == "__main__":
    main()
