"""Figure de RAPPORT.md, tirée des tableaux de `savane.py` et de `simuler.py`.

uv run --no-sync python scripts/tirs_entre_micros/figure.py        (quelques secondes)
"""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

ICI = Path(__file__).resolve().parent
SORTIE = ICI.parents[1] / "rapports" / "swarm-janvier" / "tirs-entre-micros"
ENCRE, GRIS, GRILLE = "#1F2933", "#52606D", "#E4E7EB"
LIGNES = {  # simulation → (savane, couleur, marque)
    "somme des micros": ("sans regrouper", "#52606D", "s"),
    "fenêtre de 5 s, sans calage": ("fenêtre de 5 s", "#c2571a", "^"),
    "méthode complète": ("méthode complète", "#257de0", "o"),
}
ESPACEMENTS = {100: "espacement_100", 250: "espacement_250", 500: "depart",
               1000: "espacement_1000", 2000: "espacement_2000"}  # fmt: skip


def habiller(ax, titre: str, x: str, y: str) -> None:
    ax.set_title(titre, loc="left", fontsize=10.5, color=ENCRE)
    ax.set_xlabel(x, color=GRIS)
    ax.set_ylabel(y, color=GRIS)
    ax.grid(axis="y", color=GRILLE, linewidth=0.8)
    ax.set_axisbelow(True)
    ax.tick_params(length=0, colors=GRIS)
    for s in ax.spines.values():
        s.set_visible(False)


def main(semaines: int = 40) -> None:
    sim = pd.read_csv(SORTIE / f"simulation_{semaines}" / "bilan.csv").set_index(
        ["scenario", "methode"])  # fmt: skip
    sav = pd.read_csv(SORTIE / "savane_essai.csv")
    sav = sav[sav["seance"] == "10 et 50 m"]
    fig, (g, *droite) = plt.subplots(1, 3, figsize=(13.5, 4.7))
    for nom, (reel, couleur, marque) in LIGNES.items():
        trait = {"color": couleur, "marker": marque, "markersize": 7, "linewidth": 2,
                 "markeredgecolor": "white"}  # fmt: skip
        t = sim.loc[[(s, nom) for s in ESPACEMENTS.values()]]
        rang = range(len(ESPACEMENTS))
        g.fill_between(rang, t["bas"], t["haut"], color=couleur, alpha=0.15, linewidth=0)
        g.plot(rang, t["rapport"], label=nom.capitalize().replace("calage", "réglage"), **trait)
        u = sav[sav["methode"] == reel]
        for ax, erreur in zip(droite, ("part_doubles", "part_fausses"), strict=True):
            ax.plot(range(len(u)), 100 * u[erreur], **trait)
            ax.set_xticks(range(len(u)), [str(e) for e in u["episodes"]])
            ax.set_ylim(-2, 105)
    g.axhline(1, color=ENCRE, linewidth=1, linestyle=(0, (4, 3)))
    g.annotate("compte juste", (4, 1), xytext=(0, -13), textcoords="offset points", ha="right",
               fontsize=9, color=ENCRE)  # fmt: skip
    g.set_xticks(range(len(ESPACEMENTS)), [str(e) for e in ESPACEMENTS])
    g.set_ylim(0, None)
    g.yaxis.set_major_formatter(lambda y, _: f"{y:.1f}".replace(".", ","))
    habiller(g, "Simulation, fausses détections retirées",
             "Côté du carré de micros (m)", "Tirs comptés pour un tir audible")  # fmt: skip
    for ax, titre in zip(droite, ("Savane, 10 et 50 m : comptés deux fois",
                                  "Savane, 10 et 50 m : réunis à tort"), strict=True):  # fmt: skip
        habiller(ax, titre, "Épisodes disponibles pour régler les horloges",
                 "Pour 100 sons communs")  # fmt: skip
    fig.legend(loc="lower center", ncol=3, frameon=False, labelcolor=ENCRE)
    fig.tight_layout(rect=(0, 0.07, 1, 1))
    (ICI / "figures").mkdir(exist_ok=True)
    fig.savefig(ICI / "figures" / "comptes.png", dpi=150)


if __name__ == "__main__":
    main()
