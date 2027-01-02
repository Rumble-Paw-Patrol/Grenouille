"""Figure du rapport, tirée de `resultats/reglages.csv` : ce que devient la tête au Belize quand
les écoutes augmentent, ailleurs et sur le même terrain.

    uv run --no-sync python scripts/tete_et_effectif/tete_effectif_figure.py
"""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

ICI = Path(__file__).resolve().parent
ENCRE, SECOND, GRILLE = "#191919", "#666666", "#e4e4e4"
SERIES = {
    "zero_fixe": ("C fixe (aujourd'hui)", "#257de0"),
    "zero_n": ("C divisé par l'effectif", "#f47230"),
    "perch_fixe": ("Tête partant de Perch", "#00b894"),
    "zero_choisi": ("C choisi par points d'écoute", "#f2a600"),
}


def main() -> None:
    t = pd.read_csv(ICI / "resultats" / "reglages.csv")
    t = t[(t["terrain"] == "belize") & t["chemin"].isin(["melange", "suite_kit"])]
    m = t.groupby(["reglage", "ecoutes"])[["ailleurs", "meme"]].mean()
    fig, axes = plt.subplots(1, 2, figsize=(10.5, 4.6), sharey=True, dpi=150)
    titres = {"ailleurs": "Jeux d'autres publications", "meme": "Points d'écoute mis de côté"}
    for ax, (mesure, titre) in zip(axes, titres.items(), strict=True):
        perch = m.loc["perch_seul", mesure].iloc[0]
        ax.plot([0, 2], [perch] * 2, color=SECOND, lw=1.5, ls=(0, (4, 3)), zorder=1)
        ax.text(1, perch + (0.022 if mesure == "ailleurs" else 0.008), "Perch seul",
                color=SECOND, fontsize=9, va="bottom", ha="center")  # fmt: skip
        for cle, (nom, couleur) in SERIES.items():
            v = m.loc[cle, mesure]
            ax.plot(range(len(v)), v, color=couleur, lw=2, marker="o", ms=8, mec="white", mew=2,
                    label=nom, zorder=3)  # fmt: skip
            if mesure == "meme" and cle in ("zero_fixe", "zero_choisi"):
                continue  # étiquettes superposées ; les valeurs sont dans le rapport
            ax.annotate(
                f"{v.iloc[-1]:.2f}".replace(".", ","),
                (len(v) - 1, v.iloc[-1]),
                (9, 0),
                textcoords="offset points",
                va="center",
                color=ENCRE,
                fontsize=9,
            )
        ax.set_title(titre, loc="left", color=ENCRE, fontsize=11)
        ax.set_xticks(range(3), ["100", "200", "400"])
        ax.set_xlim(-0.15, 2.3)
        ax.set_ylim(0.45, 0.95)
        ax.set_xlabel("Écoutes", color=SECOND)
        ax.yaxis.set_major_formatter(lambda y, _: f"{y:.1f}".replace(".", ","))
        ax.grid(axis="y", color=GRILLE, lw=0.8)
        ax.tick_params(colors=SECOND, length=0)
        ax.spines[:].set_visible(False)
    axes[0].set_ylabel("Précision moyenne (AP)", color=SECOND)
    fig.legend(*axes[0].get_legend_handles_labels(), loc="lower center", ncol=4, frameon=False,
               fontsize=9, labelcolor=ENCRE)  # fmt: skip
    fig.suptitle("Belize : avec plus d'écoutes, la tête actuelle gagne sur place et perd ailleurs",
                 x=0.06, ha="left", color=ENCRE, fontsize=12.5, weight="bold")  # fmt: skip
    fig.tight_layout(rect=(0, 0.06, 1, 1))
    fig.savefig(ICI / "resultats" / "tete_et_effectif.png", facecolor="white")


if __name__ == "__main__":
    main()
