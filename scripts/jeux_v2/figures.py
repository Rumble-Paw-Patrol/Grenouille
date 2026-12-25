"""Figures du document, tirées des seuls fichiers de `resultats/`.

    uv run --no-sync python scripts/jeux_v2/figures.py

Écrit dans `documentation/jeux-v2/figures/` : `largeurs.png` (ce que test_v1 sait du rappel, par
niveau) et `options.png` (positifs et largeur d'intervalle de chaque option, simulés).
"""

from __future__ import annotations

import commun_jeux as J
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

BLEU, ENCRE, GRIS, GRILLE = "#257de0", "#1F2933", "#52606D", "#E4E7EB"


def habiller(ax, noms: list[str]) -> None:
    ax.set_yticks(range(len(noms)), noms, fontsize=10, color=ENCRE)
    ax.invert_yaxis()
    ax.grid(axis="x", color=GRILLE, linewidth=0.8)
    ax.set_axisbelow(True)
    ax.tick_params(length=0, colors=GRIS)
    for t in ax.get_yticklabels():
        t.set_color(ENCRE)
    for s in ax.spines.values():
        s.set_visible(False)


def intervalles(ax, y: int, valeur: float, bas: float, haut: float, texte: str) -> None:
    ax.plot([bas, haut], [y, y], color=BLEU, linewidth=2, solid_capstyle="round")
    if pd.notna(valeur):
        ax.plot(valeur, y, "o", color=BLEU, markersize=9, markeredgecolor="white")
    ax.annotate(
        texte,
        (haut, y),
        xytext=(8, 0),
        textcoords="offset points",
        va="center",
        fontsize=9.5,
        color=GRIS,
    )


def largeurs() -> None:
    d = pd.read_csv(J.RESULTATS / "largeurs.csv")
    d = d[(d["mesure"] == "rappel") & (d["par"] == "point")].reset_index(drop=True)
    fig, ax = plt.subplots(figsize=(9, 2.9))
    for i, r in d.iterrows():
        s = "s" if r["positifs"] > 1 else ""
        texte = f"{r['positifs']} positif{s}, {r['points_positifs']} points d'écoute"
        texte = "aucun positif : rien n'est mesuré" if r["positifs"] == 0 else texte
        intervalles(ax, i, r["valeur"], r["bas"], r["haut"], texte)
    habiller(ax, list(d["niveau"]))
    ax.set_xlim(0, 1.65)
    ax.set_xticks([0, 0.25, 0.5, 0.75, 1], ["0 %", "25 %", "50 %", "75 %", "100 %"])
    ax.set_xlabel("Part des chants trouvés (rappel), intervalle à 95 %", color=GRIS)
    fig.tight_layout()
    fig.savefig(J.FIGURES / "largeurs.png", dpi=150)
    plt.close(fig)


def options() -> None:
    d = pd.read_csv(J.RESULTATS / "options.csv")
    d = d[d["effet_point"] == 1].reset_index(drop=True)
    noms = [o[0].upper() + o[1:] for o in d["option"]]
    fig, (a, b) = plt.subplots(1, 2, figsize=(11, 4.2), sharey=True)
    for i, r in d.iterrows():
        intervalles(
            a,
            i,
            r["positifs"],
            r["positifs_q10"],
            r["positifs_q90"],
            f"{r['positifs']:.0f} sur {r['points_positifs']:.0f} points",
        )
        b.barh(i, 100 * r["largeur"], height=0.5, color=BLEU)
        b.annotate(
            f"{100 * r['largeur']:.0f}",
            (100 * r["largeur"], i),
            xytext=(5, 0),
            textcoords="offset points",
            va="center",
            fontsize=9.5,
            color=GRIS,
        )
    for ax in (a, b):
        habiller(ax, noms)
    a.set_ylim(len(d) - 0.5, -0.5)
    a.set_xlim(0, 95)
    b.set_xlim(0, 105)
    a.set_title("Écoutes positives de 2026 (8 mondes sur 10)", loc="left", fontsize=11, color=ENCRE)
    b.set_title(
        "Largeur de l'intervalle du rappel, en points", loc="left", fontsize=11, color=ENCRE
    )
    note = f"Résultats simulés : {d['mondes'].iloc[0]} mondes fabriqués."
    fig.text(0.01, 0.01, note, fontsize=9, color=GRIS)
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    fig.savefig(J.FIGURES / "options.png", dpi=150)
    plt.close(fig)


if __name__ == "__main__":
    J.FIGURES.mkdir(parents=True, exist_ok=True)
    largeurs()
    options()
