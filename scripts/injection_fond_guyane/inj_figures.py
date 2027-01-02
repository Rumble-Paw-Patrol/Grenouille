"""Figures de RAPPORT.md, tirées des seuls tableaux de rapports/swarm-janvier/injection/.

    uv run --no-sync python scripts/injection_fond_guyane/inj_figures.py            (20 secondes)

Écrit dans scripts/injection_fond_guyane/figures/ : `niveau.png` (part retrouvée selon le niveau) et
`nuit.png` (19 h contre midi ; niveau du fond selon l'heure). Aucun nom de lieu, aucune date.
"""

from __future__ import annotations

import inj_commun as I
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

FIGURES = I.ROOT / "scripts" / "injection_fond_guyane" / "figures"
BLEU, ORANGE, ENCRE, GRIS, GRILLE = "#257de0", "#c2571a", "#1F2933", "#52606D", "#E4E7EB"
METHODES = {
    "perch": ("Perch 2.0, sortie directe", BLEU, "o"),
    "logistique": ("Logistique sur Perch", ORANGE, "s"),
    "double_fenetre": ("Double fenêtre", GRIS, "^"),
}


def habiller(ax, titre: str, x: str, y: str) -> None:
    ax.set_title(titre, loc="left", color=ENCRE, fontsize=11)
    ax.set_xlabel(x, color=GRIS)
    ax.set_ylabel(y, color=GRIS)
    ax.grid(color=GRILLE, linewidth=0.8)
    ax.set_axisbelow(True)
    ax.tick_params(length=0, colors=GRIS)
    for s in ax.spines.values():
        s.set_visible(False)


def courbe(ax, g: pd.DataFrame, nom: str, couleur: str, marque: str) -> None:
    g = g.sort_values("niveau")
    ax.fill_between(g["niveau"], 100 * g["bas"], 100 * g["haut"], color=couleur, alpha=0.15, lw=0)
    ax.plot(
        g["niveau"], 100 * g["part"], marker=marque, color=couleur, lw=2, markersize=6, label=nom
    )


def enregistrer(fig, nom: str) -> None:
    FIGURES.mkdir(exist_ok=True)
    fig.tight_layout()
    fig.savefig(FIGURES / nom, dpi=150)
    plt.close(fig)


def figure_niveau(c: pd.DataFrame) -> None:
    c = c[(c["debit"] == 1) & (c["groupe"] == "ecoute") & (c["jeu"] == "moyenne")]
    fig, axes = plt.subplots(1, 2, figsize=(10.5, 4.4), sharey=True)
    for ax, quoi, titre in zip(
        axes, ("tirs", "kwata"), ("Tirs (Belize, savane, Vietnam)", "Sons d'atèles"), strict=True
    ):
        for m, (nom, couleur, marque) in METHODES.items():
            g = c[(c["cible"] == quoi) & (c["methode"] == m)]
            if len(g):
                courbe(ax, g, nom, couleur, marque)
        habiller(ax, titre, "Niveau au-dessus du fond (dB)", "")
        ax.set_ylim(-2, 102)
    axes[0].set_ylabel("Part retrouvée (%), 1 fausse alarme par heure", color=GRIS)
    axes[0].legend(frameon=False, loc="upper left", labelcolor=ENCRE)
    enregistrer(fig, "niveau.png")


def figure_nuit(c: pd.DataFrame, h: pd.DataFrame) -> None:
    fig, (a, b) = plt.subplots(1, 2, figsize=(10.5, 4.4))
    c = c[(c["debit"] == 1) & (c["cible"] == "tirs") & (c["methode"] == "perch")]
    c = c[c["jeu"] == "moyenne"]
    for role, nom, couleur, marque in (
        ("midi", "Midi", ORANGE, "s"),
        ("nuit", "19 h", BLEU, "o"),
    ):
        courbe(a, c[c["groupe"] == role], nom, couleur, marque)
    habiller(
        a,
        "Tirs retrouvés par Perch, mêmes tirs",
        "Niveau au-dessus du fond (dB)",
        "Part retrouvée (%), 1 fausse alarme par heure",
    )
    a.set_ylim(-2, 102)
    a.legend(frameon=False, loc="upper left", labelcolor=ENCRE)
    for bande, nom, couleur, marque in (
        ("fond_tir", "Bande des tirs, 50 à 2 000 Hz", BLEU, "o"),
        ("fond_insectes", "2 000 à 7 000 Hz", ORANGE, "s"),
    ):
        g = h[h["bande"] == bande].sort_values("heure")
        b.fill_between(g["heure"], g["bas"], g["haut"], color=couleur, alpha=0.15, lw=0)
        b.plot(g["heure"], g["ecart"], marker=marque, color=couleur, lw=2, label=nom)
    b.axhline(0, color=GRIS, lw=1)
    habiller(b, "Niveau du fond selon l'heure", "Heure (Guyane)", "Écart à midi (dB)")
    b.legend(frameon=False, loc="best", labelcolor=ENCRE)
    enregistrer(fig, "nuit.png")


if __name__ == "__main__":
    courbes = pd.read_csv(I.SORTIE / "courbes.csv")
    figure_niveau(courbes)
    figure_nuit(courbes, pd.read_csv(I.SORTIE / "fond_par_heure.csv"))
