"""Figures de l'étude, tirées des seuls fichiers de `resultats/`.

    uv run python scripts/structure_acoustique/figures.py

Écrit dans `documentation/structure-acoustique/figures/` :

- `point1_partition.png` : part de la variance des embeddings à chaque niveau (campagne, point
  d'écoute, jour, enregistrement, fenêtre), par encodeur : campagnes de 2026, puis tout le corpus ;
- `point2_voisins.png` : d'où viennent les 10 plus proches voisines d'une fenêtre (2026, même
  enregistrement écarté), face au hasard ;
- `point2_pluie.png` : cas d'école de la pluie, probabilité que le même point d'écoute ressemble
  plus à une pluie qu'un autre site sous la pluie.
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


def bare(ax) -> None:
    ax.tick_params(colors=MUTED, length=0, labelsize=10)
    for side in ("top", "right", "left", "bottom"):
        ax.spines[side].set_visible(False)


def neighbours_figure() -> None:
    table = pd.read_csv(C.RESULTATS / "point2_voisins.csv")
    table["ensemble"] = table["ensemble"].astype(str)
    sub = table[(table["ensemble"] == "2026") & (table["ecartees"] == "enregistrement")]
    sub = sub[sub["k"] == 10]
    names = {"jour": "Même point, même jour", "point": "Même point, autre jour",
             "campagne": "Même campagne, autre point", "site": "Même site, autre campagne",
             "autre_site": "Autre site"}  # fmt: skip
    rows = {
        C.NOMS[e]: sub[sub["encodeur"] == e].set_index("categorie")["part"] for e in C.ENCODEURS
    }
    first = sub[sub["encodeur"] == C.ENCODEURS[0]].set_index("categorie")
    rows["Au hasard"] = first["hasard"]
    fig, ax = plt.subplots(figsize=(10, 3.6))
    for y, values in enumerate(rows.values()):
        left = 0.0
        for category, color in zip(names, RAMP, strict=True):
            share = 100 * float(values[category])
            ax.barh(y, share, left=left, height=0.62, color=color, edgecolor="white", linewidth=2)
            if share >= 4:
                ink = "white" if color in RAMP[:3] else INK
                ax.text(left + share / 2, y, f"{share:.0f}", ha="center", va="center",
                        fontsize=11, color=ink)  # fmt: skip
            left += share
    ax.set_yticks(range(len(rows)), list(rows), fontsize=11)
    ax.invert_yaxis()
    ax.set_xlim(0, 100)
    ax.set_xlabel("Part des 10 plus proches voisines (%)", color=MUTED, fontsize=10)
    bare(ax)
    ax.tick_params(axis="y", colors=INK, labelsize=11)
    handles = [plt.Rectangle((0, 0), 1, 1, color=c) for c in RAMP]
    fig.legend(
        handles, list(names.values()), loc="lower center", ncol=3, frameon=False, fontsize=10
    )
    fig.tight_layout(rect=(0, 0.14, 1, 1))
    fig.savefig(FIGURES / "point2_voisins.png", dpi=200, facecolor="white")
    plt.close(fig)


def rain_figure() -> None:
    table = pd.read_csv(C.RESULTATS / "point2_pluie.csv")
    rain = table[(table["delai_min"] == "tous") & ~table["tranche_egale"]]
    rain = rain[rain["autre_site"] == "pluie"].set_index(["meme_point", "encodeur"])
    checks = pd.read_csv(C.RESULTATS / "point2_controles.csv")
    other_day = checks[checks["controle"] == "averse"].set_index("encodeur")
    cases = ("Même point, au calme\n(30 à 60 min avant ou après)",
             "Même point, sous la pluie\n(30 à 60 min avant ou après)",
             "Même point, sous la pluie\n(un autre jour)")  # fmt: skip
    fig, axes = plt.subplots(1, 3, figsize=(11, 3.2), sharey=True)
    for ax, encoder in zip(axes, C.ENCODEURS, strict=True):
        r = [rain.loc[(state, encoder)] for state in ("calme", "pluie")]
        points = [(x["gagne"], x["gagne_bas"], x["gagne_haut"]) for x in r]
        o = other_day.loc[encoder]
        points.append((o["valeur"], o["bas"], o["haut"]))
        ax.axvline(50, color="#CBD2D9", linewidth=1.5, zorder=0)
        for y, (value, lo, hi) in enumerate(points):
            ax.plot([100 * lo, 100 * hi], [y, y], color=RAMP[1], linewidth=2)
            ax.plot(100 * value, y, "o", color=RAMP[1], markersize=9, markeredgecolor="white")
            ax.text(
                100 * value, y - 0.25, f"{100 * value:.0f} %", ha="center", fontsize=11, color=INK
            )
        ax.set_title(C.NOMS[encoder], fontsize=11, color=INK, loc="left")
        ax.set_xlim(-5, 105)
        ax.set_ylim(2.5, -0.6)
        ax.set_xticks([0, 50, 100], ["0\nl'autre site\ngagne", "50", "100\nle même point\ngagne"])
        bare(ax)
    axes[0].set_yticks(range(3), cases)
    axes[0].tick_params(axis="y", colors=INK, labelsize=10)
    fig.tight_layout()
    fig.savefig(FIGURES / "point2_pluie.png", dpi=200, facecolor="white")
    plt.close(fig)


if __name__ == "__main__":
    partition_figure()
    neighbours_figure()
    rain_figure()
