"""Figure de RAPPORT.md, tirée de rapports/swarm-janvier/plan-suivi-tirs/grille.csv.

uv run --no-sync python scripts/plan_suivi_tirs/plan_figure.py
"""

from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib
import pandas as pd
import plan_tirs as P

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

FIGURE = P.ROOT / "scripts" / "plan_suivi_tirs" / "figures" / "plan.png"
ENCRE, GRIS, GRILLE = "#1F2933", "#52606D", "#E4E7EB"
BLEUS = {0.08: "#84b9f3", 0.6: "#338ced", 1.6: "#1b64be", 4.0: "#0e3d7e"}
NOMS = {f: f"{nom} ({f:g})".replace(".", ",") for nom, f in P.FREQUENCES.items()}


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--entree", type=Path, default=P.SORTIE / "grille.csv")
    p.add_argument("--figure", type=Path, default=FIGURE)
    a = p.parse_args()
    g = pd.read_csv(a.entree)
    plt.rcParams.update({"font.size": 10, "text.color": ENCRE, "axes.labelcolor": GRIS,
                         "xtick.color": GRIS, "ytick.color": GRIS})  # fmt: skip
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.9), dpi=150)
    for ax, x, fixe, y, titre, axe_x, graduations in (
        (axes[0], "semaines", g["points"] == 4, "tout_manquer",
         "Chance de ne détecter aucun tir, avec 4 points d'écoute",
         "Semaines d'enregistrement", P.SEMAINES),
        (axes[1], "points", g["semaines"] == 13, "baisse_visible",
         "Plus petite baisse visible à 80 %, avec 13 semaines par an",
         "Nombre de points d'écoute", P.POINTS),
    ):  # fmt: skip
        for (methode, f), t in g[fixe].groupby(["methode", "frequence"]):
            trait = "-" if methode == "continu" else "--"
            ax.plot(t[x], 100 * t[y], trait, color=BLEUS[f], lw=2, marker="o", ms=5)
        ax.set_xscale("log", base=2)
        ax.set_xticks(graduations, [str(v) for v in graduations])
        ax.set_xlim(graduations[0] * 0.9, graduations[-1] * 1.1)
        ax.minorticks_off()
        ax.set_ylim(0, 102)
        ax.set_yticks(range(0, 101, 20), [f"{v} %" for v in range(0, 101, 20)])
        ax.grid(axis="y", color=GRILLE, lw=0.8)
        ax.spines[["top", "right", "left"]].set_visible(False)
        ax.spines["bottom"].set_color(GRILLE)
        ax.tick_params(length=0)
        ax.set_xlabel(axe_x)
        ax.set_title(titre, loc="left", fontsize=10.5, color=ENCRE)
    traits = [plt.Line2D([], [], color=c, lw=2, marker="o", ms=5) for c in BLEUS.values()]
    traits += [plt.Line2D([], [], color=GRIS, lw=2, ls=s) for s in ("-", "--")]
    fig.legend(traits, [*NOMS.values(), "en continu", "une minute sur dix"], ncol=6, frameon=False,
               loc="lower center", fontsize=9,
               title="Données simulées, cas central (3,7 tirs par sortie, aucune variation commune "
               "à tous les points). Chasse, en tirs par semaine et par enregistreur ; façon "
               "d'enregistrer", title_fontsize=9)  # fmt: skip
    fig.tight_layout(rect=(0, 0.12, 1, 1), w_pad=3)
    a.figure.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(a.figure)


if __name__ == "__main__":
    main()
