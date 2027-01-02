"""Figure de RAPPORT.md, tirée des tableaux écrits par mesurer.py.

    uv run --no-sync python scripts/seuils_projets/figure.py

Écrit scripts/seuils_projets/figures/seuils.png.
"""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

ICI = Path(__file__).resolve().parent
MESURES = ICI.parents[1] / "rapports" / "swarm-janvier" / "seuils" / "mesures"
BLEU, ORANGE, ENCRE, GRIS, GRILLE = "#257de0", "#f47230", "#1F2933", "#52606D", "#E4E7EB"
PROJETS = {"Gunshot": "Coups de feu", "Rain": "Pluie", "Kwata": "Kwata"}
JEUX = {
    "albufera": "Albufera (Espagne)", "belize": "Belize, forêt", "savane": "Savane, orages",
    "vietnam": "Vietnam, forêt", "beambient": "BE-Ambient", "htsforest": "HTS-Forest",
    "edansa": "EDANSA (Arctique)", "esc50": "ESC-50, sons proches de la pluie",
    "hardrain-bresil": "hardRain, Brésil", "hardrain-java": "hardRain, Java",
    "inaturalist": "iNaturalist", "sauim": "Manaus (Brésil)", "tierstimmenarchiv": "Zoos",
}  # fmt: skip
REGLE, PROMIS = "C, 20 par heure", 20


def habiller(ax) -> None:
    ax.grid(axis="x", color=GRILLE, linewidth=0.8)
    ax.set_axisbelow(True)
    ax.tick_params(length=0, colors=GRIS)
    for s in ax.spines.values():
        s.set_visible(False)


def aujourd_hui(ax) -> None:
    for i, (p, nom) in enumerate(PROJETS.items()):
        g = pd.read_csv(MESURES / p / "guyane.csv").set_index("mesure")
        v = 100 * g.loc["tête en service, seuil en service", "obtenu"] / 720
        ax.barh(-i, v, height=0.5, color=BLEU)
        ax.text(v + 1, -i, f"{v:.0f} sur 100", va="center", fontsize=10, color=ENCRE)
        ax.text(-1, -i, nom, va="center", ha="right", fontsize=10, color=ENCRE)
    ax.set_yticks([])
    ax.set_xlim(0, 115)
    ax.set_xticks([0, 25, 50, 75, 100])
    ax.set_title("Aujourd'hui : extraits de 5 s de Guyane signalés par chaque modèle", loc="left",
                 x=-0.33, fontsize=12, color=ENCRE, fontweight="bold")  # fmt: skip
    habiller(ax)


def promesse(ax) -> None:
    y = 0.0
    for p, nom in PROJETS.items():
        t = pd.read_csv(MESURES / p / "transfert.csv")
        t = t[(t["regle"] == REGLE) & (t["score"] == "logistique")]
        ax.text(-0.02, y, nom, transform=ax.get_yaxis_transform(), ha="right", va="center",
                fontsize=10, fontweight="bold", color=ENCRE)  # fmt: skip
        y -= 1
        for r in t.sort_values("obtenu", ascending=False).itertuples():
            couleur = ORANGE if r.obtenu > 2 * PROMIS else BLEU
            ax.plot([r.bas, r.haut], [y, y], color=couleur, linewidth=2, solid_capstyle="round")
            ax.plot(r.obtenu, y, "o", color=couleur, markersize=8, markeredgecolor="white")
            ax.text(-0.02, y, JEUX[r.jeu], transform=ax.get_yaxis_transform(), ha="right",
                    va="center", fontsize=10, color=GRIS)  # fmt: skip
            ax.text(1.01, y, f"{r.obtenu:.0f}", transform=ax.get_yaxis_transform(), va="center",
                    fontsize=10, color=ENCRE)  # fmt: skip
            y -= 1
        y -= 0.4
    ax.axvline(PROMIS, color=ENCRE, linewidth=1.2, linestyle=(0, (4, 3)))
    ax.text(PROMIS * 1.08, 0.7, "promis : 20", ha="left", va="bottom", fontsize=10, color=ENCRE)
    ax.set_xscale("symlog", linthresh=5)
    ax.set_xlim(-0.3, 720)
    ax.set_ylim(y + 0.6, 1.5)
    ax.set_xticks([0, 5, 20, 100, 700], ["0", "5", "20", "100", "700"])
    ax.minorticks_off()
    ax.set_yticks([])
    ax.set_xlabel("Fausses alarmes par heure obtenues (700 : presque tout est signalé)",
                  fontsize=10, color=GRIS)  # fmt: skip
    for couleur, texte in ((BLEU, "au plus le double"), (ORANGE, "plus du double du promis")):
        ax.plot([], [], "o-", color=couleur, label=texte)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.12), ncol=2, frameon=False, fontsize=9.5)
    ax.set_title("Seuil réglé pour 20 fausses alarmes par heure, essayé dans un jeu jamais vu",
                 loc="left", x=-0.33, fontsize=12, color=ENCRE, fontweight="bold")  # fmt: skip
    habiller(ax)


def main() -> None:
    fig, (haut, bas) = plt.subplots(2, 1, figsize=(10, 9), height_ratios=[1, 4.4])
    aujourd_hui(haut)
    promesse(bas)
    fig.subplots_adjust(left=0.27, right=0.94, top=0.95, bottom=0.11, hspace=0.28)
    (ICI / "figures").mkdir(exist_ok=True)
    fig.savefig(ICI / "figures" / "seuils.png", dpi=150)
    plt.close(fig)


if __name__ == "__main__":
    main()
