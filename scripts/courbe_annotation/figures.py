"""Figures du document, tirées des seuls fichiers de `resultats/`.

    uv run --no-sync python scripts/courbe_annotation/figures.py

Écrit dans `documentation/effort-d-annotation/` : `courbes.png` (AP selon la quantité apprise) et
`ecarts.png` (ce que rapporte chaque sorte d'annotation).
"""

from __future__ import annotations

import commun_courbe as C
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

COULEURS = {"BirdNET 2.4": "#257DE0", "Perch 2.0": "#C2410C"}
ENCRE, GRIS, GRILLE = "#1F2933", "#52606D", "#E4E7EB"
PANNEAUX = (
    ("campagnes", "k", "Campagnes de pose apprises", "4 campagnes jugées"),
    ("points", "k", "Points d'écoute positifs de Mataroni", "3 campagnes jugées"),
    ("positifs", "appris_pos", "Extraits positifs appris", "4 campagnes jugées"),
    ("negatifs", "appris_neg", "Extraits négatifs appris", "4 campagnes jugées"),
)
# Sans les deux écarts où la qualité des lieux change avec leur nombre (voir le document).
LIGNES = (
    ("campagnes : 1 → 2 campagnes riches", "Toutes les écoutes d'une 2e campagne"),
    ("grille : 5 → 10 positifs, même campagne", "5 positifs de plus, même campagne"),
    ("grille : 5 → 5 + 5 dans une 2e campagne", "5 positifs de plus, dans une 2e campagne"),
    ("grille : 10 positifs, 2 campagnes contre 1", "10 positifs : 2 campagnes au lieu d'une"),
    ("lieux : 6 points, 1 → 2 positifs par point", "6 positifs de plus, mêmes points d'écoute"),
    ("lieux : 6 → 12 points, 1 positif par point", "6 positifs de plus, points d'écoute nouveaux"),
    ("lieux : 6 positifs, 6 points contre 3", "6 positifs : 6 points d'écoute au lieu de 3"),
    ("positifs : 20 → 40", "Positifs doublés, au hasard (20 à 40)"),
    ("négatifs : 80 → 160", "Négatifs doublés, au hasard (80 à 160)"),
)


def habiller(ax) -> None:
    ax.set_axisbelow(True)
    ax.tick_params(length=0, colors=GRIS)
    for s in ax.spines.values():
        s.set_visible(False)


def courbes(d: pd.DataFrame) -> None:
    fig, axes = plt.subplots(2, 2, figsize=(10, 7), sharey=True)
    for ax, (experience, x, titre, jugees) in zip(axes.flat, PANNEAUX, strict=True):
        for i, (nom, g) in enumerate(d[d["experience"] == experience].groupby("encodeur")):
            g = g.sort_values(x)
            xs = g[x] * (0.985 if i == 0 else 1.015)
            ax.plot(xs, g["valeur"], "-o", color=COULEURS[nom], linewidth=2, markersize=6)
            ax.vlines(xs, g["bas"], g["haut"], color=COULEURS[nom], linewidth=1.2, alpha=0.6)
        ax.set_xscale("log", base=2)
        # Les deux encodeurs diffèrent d'un négatif au plus : une graduation pour les deux.
        un = (d["experience"] == experience) & (d["encodeur"] == "BirdNET 2.4")
        ticks = sorted({round(v) for v in d.loc[un, x]})
        ax.set_xticks(ticks, [str(t) for t in ticks])
        ax.minorticks_off()
        ax.set_ylim(0, 1)
        ax.set_title(f"{titre} ({jugees})", loc="left", fontsize=10.5, color=ENCRE)
        ax.grid(axis="y", color=GRILLE, linewidth=0.8)
        habiller(ax)
    for ax in axes[:, 0]:
        ax.set_ylabel("AP sur une campagne jamais apprise", color=GRIS)
    for nom, couleur in COULEURS.items():
        axes[0, 0].plot([], [], "-o", color=couleur, linewidth=2, label=nom)
    axes[0, 0].legend(frameon=False, loc="lower left", fontsize=11)
    enregistrer(fig, "courbes.png")


def ecarts(d: pd.DataFrame) -> None:
    fig, ax = plt.subplots(figsize=(10, 6.2))
    for i, (nom, d_nom) in enumerate(d.groupby("encodeur")):
        par = d_nom.set_index("ecart")
        for j, (cle, _) in enumerate(LIGNES):
            r, y = 100 * par.loc[cle, ["valeur", "bas", "haut", "t_bas", "t_haut"]], j + 0.3 * i
            ax.plot([r["t_bas"], r["t_haut"]], [y, y], color=COULEURS[nom], linewidth=1, alpha=0.5)
            ax.plot([r["bas"], r["haut"]], [y, y], color=COULEURS[nom], linewidth=3.5)
            ax.plot(r["valeur"], y, "o", color=COULEURS[nom], markersize=8, markeredgecolor="white")
        ax.plot([], [], "-o", color=COULEURS[nom], linewidth=3, label=nom)
    ax.axvline(0, color=ENCRE, linewidth=1)
    ax.set_yticks([j + 0.15 for j in range(len(LIGNES))], [t for _, t in LIGNES], color=ENCRE)
    ax.invert_yaxis()
    ax.set_xlabel(
        "Gain d'AP, en points. Trait épais : tirage avec remise ; trait fin : loi de Student",
        color=GRIS,
    )
    ax.grid(axis="x", color=GRILLE, linewidth=0.8)
    ax.legend(frameon=False, loc="lower center", bbox_to_anchor=(0.5, 1), ncols=2)
    habiller(ax)
    for t in ax.get_yticklabels():
        t.set_color(ENCRE)
    enregistrer(fig, "ecarts.png")


def enregistrer(fig, nom: str) -> None:
    C.FIGURES.mkdir(parents=True, exist_ok=True)
    fig.tight_layout()
    fig.savefig(C.FIGURES / nom, dpi=150)
    plt.close(fig)


def main() -> None:
    for nom, dessiner in (("courbes", courbes), ("ecarts", ecarts)):
        d = pd.read_csv(C.RESULTATS / f"{nom}.csv")
        dessiner(d[d["C"] == 0.001])


if __name__ == "__main__":
    main()
