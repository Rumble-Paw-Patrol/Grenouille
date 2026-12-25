"""Figures des points 5 et 7, tirées des seuls fichiers de `resultats/`.

    uv run --no-sync python scripts/structure_acoustique/figures_points_5_7.py

Écrit dans `documentation/structure-acoustique/figures/` : `point5_ecart.png` (AP selon ce qu'on
écarte de l'entraînement, moyenne de quatre campagnes) et `point7_eloignement.png` (le terrain
est-il plus loin de l'entraînement que le test ?).
"""

from __future__ import annotations

import commun as C
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

FIGURES = C.ROOT / "documentation" / "structure-acoustique" / "figures"
ENCRE, GRIS, GRILLE = "#1F2933", "#52606D", "#E4E7EB"
COULEURS = dict(zip(C.ENCODEURS, ("#257de0", "#f47230", "#00b894"), strict=True))
ECARTS = {
    "enregistrement": "Enregis-\ntrement",
    "point": "Point\nd'écoute",
    "campagne": "Campagne",
    "foret": "Forêt",
}
COMPARAISONS = {
    "tout le corpus": "Tout le corpus",
    "points absents, 2026": "Points d'écoute jamais appris, 2026",
    "points absents, 2023": "Points d'écoute jamais appris, 2023",
}


def nettoyer(ax) -> None:
    ax.tick_params(length=0, colors=GRIS)
    ax.set_axisbelow(True)
    for s in ax.spines.values():
        s.set_visible(False)


def point5() -> None:
    d = pd.read_csv(C.RESULTATS / "point5_niveaux.csv")
    d = d[(d["campagne"] == "moyenne") & (d["C"] == 0.001)]
    fig, axes = plt.subplots(1, 3, figsize=(11, 3.4), sharey=True)
    for ax, e in zip(axes, C.ENCODEURS, strict=True):
        g = d[d["encodeur"] == e].set_index("niveau").loc[list(ECARTS)]
        ax.vlines(range(4), g["bas"], g["haut"], color=COULEURS[e], linewidth=2)
        ax.plot(
            range(4),
            g["ap"],
            "o-",
            color=COULEURS[e],
            markersize=8,
            linewidth=2,
            markeredgecolor="white",
        )
        for i, v in enumerate(g["ap"]):
            ax.annotate(
                f"{v:.2f}".replace(".", ","),
                (i, v),
                xytext=(8, 5),
                textcoords="offset points",
                fontsize=10,
                color=ENCRE,
            )
        ax.set_title(C.NOMS[e], loc="left", fontsize=11, color=ENCRE)
        ax.set_xticks(range(4), list(ECARTS.values()), fontsize=8.5)
        ax.set_xlim(-0.3, 3.6)
        ax.set_ylim(0.6, 0.95)
        ax.set_yticks([0.6, 0.7, 0.8, 0.9], ["0,6", "0,7", "0,8", "0,9"])
        ax.grid(axis="y", color=GRILLE, linewidth=0.8)
        nettoyer(ax)
    axes[0].set_ylabel("AP des extraits de 30 s", color=GRIS)
    fig.supxlabel("Ce qu'on écarte de l'entraînement", fontsize=10, color=GRIS)
    fig.tight_layout()
    fig.savefig(FIGURES / "point5_ecart.png", dpi=150)
    plt.close(fig)


def point7() -> None:
    d = pd.read_csv(C.RESULTATS / "point7_eloignement.csv")
    d = d[d["k"] == 1]
    fig, ax = plt.subplots(figsize=(9.5, 3.8))
    for i, comparaison in enumerate(COMPARAISONS):
        for j, e in enumerate(C.ENCODEURS):
            r = d[(d["comparaison"] == comparaison) & (d["encodeur"] == e)].iloc[0]
            y = i + 0.24 * (j - 1)
            ax.plot([100 * r["bas"], 100 * r["haut"]], [y, y], color=COULEURS[e], linewidth=2)
            ax.plot(
                100 * r["corpus_plus_loin"],
                y,
                "o",
                color=COULEURS[e],
                markersize=8,
                markeredgecolor="white",
                label=C.NOMS[e] if i == 0 else None,
            )
            ax.annotate(
                f"{100 * r['corpus_plus_loin']:.0f}",
                (100 * r["haut"], y),
                xytext=(6, 0),
                textcoords="offset points",
                va="center",
                fontsize=9,
                color=GRIS,
            )
    ax.axvline(50, color=GRIS, linewidth=1)
    ax.set_yticks(range(3), list(COMPARAISONS.values()), fontsize=10, color=ENCRE)
    ax.set_ylim(2.6, -0.6)
    ax.set_xlim(20, 80)
    ax.set_xlabel(
        "Chance (%) qu'une fenêtre du terrain soit plus loin de l'entraînement\nqu'une "
        "fenêtre du test ; 50 : même éloignement",
        color=GRIS,
    )
    ax.grid(axis="x", color=GRILLE, linewidth=0.8)
    nettoyer(ax)
    fig.legend(loc="upper center", ncols=3, frameon=False, fontsize=10)
    fig.tight_layout(rect=(0, 0, 1, 0.92))
    fig.savefig(FIGURES / "point7_eloignement.png", dpi=150)
    plt.close(fig)


if __name__ == "__main__":
    point5()
    point7()
