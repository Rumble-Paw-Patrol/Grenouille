"""Étape 4 : la figure de RAPPORT.md, tirée de `courbe.csv`.

    uv run --no-sync python scripts/tete_partant_de_perch/tete_perch_figure.py

Écrit `scripts/tete_partant_de_perch/figures/courbe.png` : gain d'AP sur Perch nu selon le nombre
de positifs locaux écoutés, pour les quatre têtes.
"""

from __future__ import annotations

from pathlib import Path

import matplotlib
import pandas as pd
import tete_perch_donnees as D

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

FIGURES = Path(__file__).resolve().parent / "figures"
ENCRE, GRIS, GRILLE = "#1F2933", "#52606D", "#E4E7EB"
TETES = {  # couleur, forme, trait : lisible sans la couleur
    "local_perch": ("Sons locaux seuls, part de Perch", "#257de0", "o", "-"),
    "tout_perch": ("Sons locaux et autres jeux, part de Perch", "#257de0", "s", "--"),
    "local_zero": ("Sons locaux seuls, part de zéro", "#c2571a", "o", "-"),
    "tout_zero": ("Sons locaux et autres jeux, part de zéro", "#c2571a", "s", "--"),
}
ABSENTS = {"Gunshot": "Albufera", "Rain": "esc50"}  # moins de 50 positifs à écouter
TITRES = {"Gunshot": "Coups de feu", "Rain": "Pluie"}


def main() -> None:
    t = pd.read_csv(D.SORTIE / "courbe.csv")
    fig, axes = plt.subplots(1, 2, figsize=(10.5, 5.2), sharey=True)
    for ax, (projet, titre) in zip(axes, TITRES.items(), strict=True):
        ax.axhline(0, color=ENCRE, linewidth=1.2)
        for k, (tete, (nom, couleur, forme, trait)) in enumerate(TETES.items()):
            g = t[(t["projet"] == projet) & (t["tete"] == tete)].sort_values("n")
            tailles = {n: i for i, n in enumerate(sorted(t["n"].unique()))}
            x = g["n"].map(tailles) + (k - 1.5) * 0.11
            ax.vlines(x, g["bas"], g["haut"], color=couleur, linewidth=1.4, alpha=0.55)
            # à 50, un jeu manque : le point n'est pas relié, ce n'est pas la même moyenne
            suite = (g["n"] < 50).to_numpy()
            for ici, lien in ((suite, trait), (~suite, "none")):
                ax.plot(x[ici], g["gain"][ici], color=couleur, linestyle=lien, linewidth=1.8,
                        marker=forme, markersize=7, markeredgecolor="white",
                        label=nom if lien != "none" else None)  # fmt: skip
        noms = [f"50\n(sans {ABSENTS[projet]})" if n == 50 else str(n) for n in tailles]
        ax.set_xticks(range(len(tailles)), noms)
        ax.set_title(titre, loc="left", color=ENCRE, fontsize=12)
        ax.set_xlabel("Sons positifs écoutés dans le lieu nouveau", color=GRIS)
        ax.grid(axis="y", color=GRILLE, linewidth=0.8)
        ax.set_axisbelow(True)
        ax.tick_params(length=0, colors=GRIS)
        ax.yaxis.set_major_formatter(lambda v, _: f"{v:+.1f}".replace(".", ",") if v else "0")
        for s in ax.spines.values():
            s.set_visible(False)
    axes[0].set_ylabel("Écart d'AP à Perch nu (ligne noire)", color=GRIS)
    fig.legend(*axes[0].get_legend_handles_labels(), loc="lower center", ncol=2, frameon=False,
               labelcolor=ENCRE)  # fmt: skip
    fig.tight_layout(rect=(0, 0.11, 1, 1))
    FIGURES.mkdir(exist_ok=True)
    fig.savefig(FIGURES / "courbe.png", dpi=150)
    plt.close(fig)


if __name__ == "__main__":
    main()
