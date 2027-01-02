"""Tableaux, verdict et figure du témoin par templates, à partir des scores déjà calculés.

    uv run --no-sync python scripts/temoin_templates/analyser.py

Sorties : `resume_<cible>.csv`, `ecarts_<cible>.csv`, `verdict.csv`, `un_seul_point.csv` et
`regle.csv` dans rapports/swarm-janvier/temoin-templates/ ; `figures/ap.png` à côté du rapport.
"""

from __future__ import annotations

from pathlib import Path

import mesure as M
import numpy as np
import pandas as pd

# isort: split
from commun import auc

CIBLES = {"ateles": ("Atèles", False), "tirs": ("Tirs", True)}
PRINCIPALES = ("témoin", "voisin Perch", "logistique")
DECISION = 8


def resumer(m: M.Mesures, tirages: dict) -> pd.DataFrame:
    """AP de chaque méthode : par jeu, moyenne des jeux, étendue de 80 % des tirages de templates,
    intervalle à 95 % (points et tirages de templates)."""
    lignes = []
    for cle in tirages:
        a = m.ap(cle)
        moy = a.mean(axis=1)
        bas, haut = M.bornes(tirages[cle])
        lignes.append({"methode": cle[0], "k": cle[1], "ap": moy.mean(),
                       "tirage_bas": np.quantile(moy, 0.1), "tirage_haut": np.quantile(moy, 0.9),
                       "ic_bas": bas, "ic_haut": haut, "tirages": len(a),
                       **dict(zip(m.jeux, a.mean(axis=0), strict=True))})  # fmt: skip
    return pd.DataFrame(lignes)


def ecarts(m: M.Mesures, t: dict) -> pd.DataFrame:
    """Témoin moins chaque autre méthode, aux mêmes exemples, et variantes moins témoin."""
    lignes = []

    def ajouter(a, b):
        d = t[a] - t[b]
        bas, haut = M.bornes(d)
        lignes.append((a[0], b[0], a[1], m.ap(a).mean() - m.ap(b).mean(), bas, haut,
                       M.p_bilateral(d), int(np.isfinite(d).sum())))  # fmt: skip

    for k in M.TAILLES:
        ajouter(("témoin", k), ("Perch nu", 0))
        ajouter(("témoin", k), ("hasard", 0))
        ajouter(("fond non retiré", k), ("Perch nu", 0))  # après coup, comme la ligne suivante
        ajouter(("fond non retiré", k), ("logistique", k))
        for autre in PRINCIPALES[1:]:
            ajouter(("témoin", k), (autre, k))
        for v in sorted({a for a, n in t if n == k} - set(PRINCIPALES)):
            ajouter((v, k), ("témoin", k))
    return pd.DataFrame(lignes, columns=["a", "b", "k", "ecart", "bas", "haut", "p", "valables"])


def un_seul_point(m: M.Mesures) -> pd.DataFrame:
    """Les deux écarts du verdict quand les jeux d'un seul point sont tirés son par son : tirer leur
    unique point n'y change rien. Décrit, après coup ; sans effet si chaque jeu a deux points."""
    seuls = tuple(n for n, j in m.jeux.items() if len(np.unique(j["groupe"])) == 1)
    cles = [("témoin", DECISION), ("Perch nu", 0), ("logistique", DECISION)]
    t = m.tirages(cles, par_son=seuls) if seuls else {}
    lignes = []
    for autre in cles[1:] if seuls else []:
        d = t[cles[0]] - t[autre]
        lignes.append((", ".join(seuls), autre[0], *M.bornes(d), M.p_bilateral(d),
                       int(np.isfinite(d).sum())))  # fmt: skip
    return pd.DataFrame(lignes, columns=["jeux", "contre", "bas", "haut", "p", "valables"])


def especes() -> pd.DataFrame:
    """AUC des A. paniscus et des A. geoffroyi de terrain contre les autres primates de terrain."""
    f = pd.read_csv(M.SORTIE / "ateles_sons.csv")
    f = f[f["jeu"] == "inaturalist"].reset_index(drop=True)
    j = M.charger("ateles")["inaturalist"]
    lignes = []
    for cle in [("Perch nu", 0), *((a, k) for a in PRINCIPALES for k in (3, 8))]:
        for e in ("Ateles paniscus", "Ateles geoffroyi"):
            i = ((f["y"] == 0) | f["espece"].str.startswith(e)).to_numpy()  # sous-espèces
            v = [auc(j["y"][i], s[i]) for s in j["m"][cle]]
            n, etendue = int(f.loc[i, "y"].sum()), np.quantile(v, [0.1, 0.9])
            lignes.append((*cle, e, n, np.mean(v), *etendue))
    return pd.DataFrame(lignes, columns=["methode", "k", "espece", "sons", "auc", "bas", "haut"])


def figure(resumes: dict[str, pd.DataFrame]) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    styles = {"témoin": ("#2a78d6", "o", "Templates (sans réseau)"),
              "voisin Perch": ("#1baf7a", "s", "Ressemblance selon Perch"),
              "logistique": ("#eb6834", "^", "Logistique sur Perch")}  # fmt: skip
    fig, axes = plt.subplots(1, 2, figsize=(9.5, 4), sharey=True)
    for ax, (cible, r) in zip(axes, resumes.items(), strict=True):
        x = np.arange(len(M.TAILLES))
        for d, (nom, (c, forme, texte)) in zip((-0.08, 0, 0.08), styles.items(), strict=True):
            g = r[r["methode"] == nom].sort_values("k")
            ax.errorbar(x + d, g["ap"], [g["ap"] - g["tirage_bas"], g["tirage_haut"] - g["ap"]],
                        color=c, marker=forme, ms=6, lw=2, elinewidth=1.2, label=texte)  # fmt: skip
        nu, h = (r.loc[r["methode"] == n, "ap"].iloc[0] for n in ("Perch nu", "hasard"))
        ax.axhline(nu, color="#52514e", lw=1.5, ls="--", label="Perch sans exemple")
        ax.axhline(h, color="#a3a29c", lw=1.5, ls=":", label="Hasard")
        ax.set_xticks(x, M.TAILLES)
        ax.set_title(CIBLES[cible][0], loc="left", fontsize=11)
        ax.set_xlabel("Exemples disponibles")
        ax.set_ylim(0, 1)
        ax.grid(axis="y", color="#e6e5e0", lw=0.7)
        ax.spines[["top", "right"]].set_visible(False)
    axes[0].set_ylabel("AP, jeu tenu à l'écart")
    fig.legend(*axes[0].get_legend_handles_labels(), loc="lower center", ncol=5, frameon=False,
               fontsize=8.5)  # fmt: skip
    fig.tight_layout(rect=(0, 0.07, 1, 1))
    dossier = Path(__file__).parent / "figures"
    dossier.mkdir(exist_ok=True)
    fig.savefig(dossier / "ap.png", dpi=150)


def main() -> None:
    resumes, verdict, seuls, regles = {}, [], [], []
    for cible, (nom, par_classe) in CIBLES.items():
        m = M.Mesures(M.charger(cible), par_classe)
        for j in m.jeux.values():  # score constant : son AP est la part de positifs
            j["m"]["hasard", 0] = np.zeros((1, len(j["y"])))
        t = m.tirages(list(next(iter(m.jeux.values()))["m"]))
        resumes[cible], e = resumer(m, t), ecarts(m, t)
        resumes[cible].to_csv(M.SORTIE / f"resume_{cible}.csv", index=False)
        e.to_csv(M.SORTIE / f"ecarts_{cible}.csv", index=False)
        print(nom, resumes[cible].round(2).to_string(), e.round(3).to_string(), sep="\n")
        v = e[(e["a"] == "témoin") & (e["k"] == DECISION) & e["b"].isin(["Perch nu", "logistique"])]
        verdict.append(v.assign(cible=nom))
        seuls.append(un_seul_point(m).assign(cible=nom))
        g = pd.concat([pd.read_csv(f) for f in sorted(M.SORTIE.glob(f"{cible}_regle*.csv"))])
        g = g.groupby(["methode", "k", "jeu"])[["rappel", "fausses"]].mean().reset_index()
        regles.append(g.assign(cible=nom))
    v = pd.concat(verdict)
    v["p_holm"] = M.holm(v["p"].tolist())
    v.to_csv(M.SORTIE / "verdict.csv", index=False)
    u = pd.concat([d for d in seuls if len(d)])
    u.to_csv(M.SORTIE / "un_seul_point.csv", index=False)
    print(u.round(4).to_string())
    r = pd.concat(regles)
    r.to_csv(M.SORTIE / "regle.csv", index=False)
    e = especes()
    e.to_csv(M.SORTIE / "especes.csv", index=False)
    print(v.round(4).to_string(), r.round(2).to_string(), e.round(2).to_string(), sep="\n")
    figure(resumes)


if __name__ == "__main__":
    main()
