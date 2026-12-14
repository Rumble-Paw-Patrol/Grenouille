"""Figures de l'étude, tirées des seuls fichiers de `resultats/`.

    uv run python scripts/structure_acoustique/figures.py

Écrit dans `documentation/structure-acoustique/figures/` :

- `point1_partition.png` : part de la variance des embeddings à chaque niveau (campagne, point
  d'écoute, jour, enregistrement, fenêtre), par encodeur : campagnes de 2026, puis tout le corpus.
"""

from __future__ import annotations

import commun as C
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

FIGURES = C.ROOT / "documentation" / "structure-acoustique" / "figures"
LEVELS = {
    "campagne": "Campagne",
    "point": "Point d'écoute",
    "jour": "Jour",
    "enregistrement": "Enregistrement",
    "fenetre": "Fenêtre",
}
# Un seul bleu, du plus foncé (le niveau le plus large) au plus clair : les niveaux sont ordonnés.
RAMP = ("#0B3C6F", "#1F5FA3", "#4C8FCB", "#8DBBE3", "#C9DFF2")
INK, MUTED = "#1F2933", "#52606D"
# Les poses de 2023 (3 sites, 8 points) sont trop peu nombreuses pour une barre : tableau seul.
SUBSETS = {"2026": "Campagnes de 2026", "tout": "Avec les poses de 2023"}


def partition_figure() -> None:
    parts = pd.read_csv(C.RESULTATS / "point1_parts.csv")
    counts = pd.read_csv(C.RESULTATS / "point1_effectifs.csv")
    fig, axes = plt.subplots(1, 2, figsize=(11, 3.6), sharey=True)
    for ax, (subset, title) in zip(axes, SUBSETS.items(), strict=True):
        sub = parts[parts["sous_ensemble"] == subset]
        for row, encoder in enumerate(C.ENCODEURS):
            left = 0.0
            values = sub[sub["encodeur"] == encoder].set_index("niveau")["part"]
            for level, color in zip(LEVELS, RAMP, strict=True):
                share = max(100 * float(values[level]), 0.0)
                ax.barh(
                    row, share, left=left, height=0.62, color=color, edgecolor="white", linewidth=2
                )
                if share >= 6:
                    ax.text(left + share / 2, row, f"{share:.0f}", ha="center", va="center",
                            fontsize=11, color="white" if color in RAMP[:3] else INK)  # fmt: skip
                left += share
        n = counts[
            (counts["sous_ensemble"] == subset) & (counts["encodeur"] == C.ENCODEURS[0])
        ].iloc[0]
        ax.set_title(f"{title}\n{n['campagnes']} campagnes, {n['points']} points d'écoute",
                     fontsize=11, color=INK, loc="left")  # fmt: skip
        ax.set_xlim(0, 100)
        ax.set_xticks([0, 25, 50, 75, 100])
        ax.tick_params(colors=MUTED, length=0, labelsize=10)
        ax.set_xlabel("Part de la variance (%)", color=MUTED, fontsize=10)
        for side in ("top", "right", "left", "bottom"):
            ax.spines[side].set_visible(False)
    axes[0].set_yticks(
        range(len(C.ENCODEURS)), [C.NOMS[e] for e in C.ENCODEURS], fontsize=11, color=INK
    )
    axes[0].invert_yaxis()
    handles = [plt.Rectangle((0, 0), 1, 1, color=c) for c in RAMP]
    fig.legend(handles, list(LEVELS.values()), loc="lower center", ncol=5, frameon=False,
               fontsize=10, bbox_to_anchor=(0.5, -0.02))  # fmt: skip
    fig.tight_layout(rect=(0, 0.07, 1, 1))
    FIGURES.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIGURES / "point1_partition.png", dpi=200, facecolor="white")
    plt.close(fig)


if __name__ == "__main__":
    partition_figure()
