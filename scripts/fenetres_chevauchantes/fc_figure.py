"""Figure de RAPPORT.md, tirée des seuls tableaux de rapports/swarm-janvier/fenetres-chevauchantes/.

    uv run --no-sync python scripts/fenetres_chevauchantes/fc_figure.py

Écrit `figures/chevauchement.png`. En haut, la part retrouvée selon la place de la cible dans la
fenêtre ; en bas, le gain de chaque découpage sur le bout à bout, à dix alarmes par heure ;
pointillé orange : les 5 points fixés d'avance. Aucun lieu, aucune date.
"""

from __future__ import annotations

from pathlib import Path

import fc_commun as F
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402
from inj_figures import BLEU, ENCRE, GRIS, ORANGE, habiller  # noqa: E402

DECOUPAGES = {
    "pas de 2,5 s": "Pas de 2,5 s partout",
    "seconde passe 5%": "Seconde passe\n(5 % relus)",
    "pas de 1 s": "Pas de 1 s\n(plafond)",
}
CLAIR = {3: ("#9CC3F0", "#5A9BE3", BLEU), 4: ("#BBD6F5", "#85B5EC", "#4F93E0", "#1B5CA8")}


def main() -> None:
    places = pd.read_csv(F.SORTIE / "positions.csv")
    gains = pd.read_csv(F.SORTIE / "gains.csv")
    fig, axes = plt.subplots(2, 2, figsize=(10.5, 7.6), sharey="row", height_ratios=(1.5, 1))
    titres = {"tirs": "Tirs", "kwata": "Sons d'atèles (3 s)"}
    for col, (quoi, titre) in enumerate(titres.items()):
        a, b = axes[:, col]
        g = places[(places["cible"] == quoi) & (places["debit"] == 10)]
        niveaux = F.NIVEAUX[quoi]
        for v, couleur in zip(niveaux, CLAIR[len(niveaux)], strict=True):
            x = g[g["niveau"] == v]
            a.plot(x["place_s"], 100 * x["part"], color=couleur, lw=2, marker="o", markersize=4)
            fin = x.iloc[-1]
            a.annotate(f"{v} dB", (4.87, 100 * fin["part"] - 1), color=ENCRE, fontsize=9)
        a.set_xlim(right=5.5)
        duree = 1.0 if quoi == "tirs" else 3.0
        a.axvspan(0, 5 - duree, color="#E4E7EB", alpha=0.5, lw=0)
        x = "Moment du tir" if quoi == "tirs" else "Début du son"
        habiller(a, f"{titre} : une seule fenêtre", f"{x}, depuis le début de la fenêtre (s)", "")
        p = gains[(gains["cible"] == quoi) & (gains["debit"] == 10) & (gains["jeu"] == "tous")]
        p = p[p["regle"] == "passages"].set_index(["decoupage", "niveau"])
        for niveau, couleur, marque, ecart, texte in (
            ("même seuil", GRIS, "D", -0.13, "au même seuil (plus d'alarmes)"),
            ("tous", BLEU, "o", 0.13, "à nombre égal d'alarmes"),
        ):
            y = p.loc[[(d, niveau) for d in DECOUPAGES]] * 100
            b.errorbar(
                y["valeur"],
                [k + ecart for k in range(len(y))],
                xerr=[y["valeur"] - y["bas"], y["haut"] - y["valeur"]],
                color=couleur,
                marker=marque,
                markersize=7,
                lw=0,
                elinewidth=2,
                label=texte,
            )
        b.axvline(0, color=GRIS, lw=1)
        b.axvline(5, color=ORANGE, lw=1.5, ls="--")
        habiller(b, f"{titre} : gain sur le bout à bout", "Points de part retrouvée", "")
    axes[0, 0].set_ylabel("Part retrouvée (%), 10 alarmes par heure", color=GRIS)
    axes[0, 0].set_ylim(-2, 104)
    axes[1, 0].set_yticks(range(len(DECOUPAGES)), list(DECOUPAGES.values()))
    axes[1, 0].set_ylim(2.5, -0.5)
    poignees, textes = axes[1, 0].get_legend_handles_labels()
    fig.legend(poignees, textes, frameon=False, loc="lower center", ncols=2, labelcolor=ENCRE)
    figures = Path(__file__).resolve().parent / "figures"
    figures.mkdir(exist_ok=True)
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    fig.savefig(figures / "chevauchement.png", dpi=140)


if __name__ == "__main__":
    main()
