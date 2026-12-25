"""Figures du document, tirées des seuls tableaux de rapports/autonomie-noel/signal/.

    uv run --no-sync python scripts/signal_blanci/signal_figures.py

Écrit dans documentation/traitement-du-signal-blanci/ : `ap.png` et `portes.png`.
"""

from __future__ import annotations

import matplotlib
import signal_descripteurs as D

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

SORTIE = D.ROOT / "documentation" / "traitement-du-signal-blanci"
BLEU, ENCRE, GRIS, GRILLE = "#257de0", "#1F2933", "#52606D", "#E4E7EB"
NOMS = {
    "tete": "Tête sur BirdNET 2.4, seule", "fusion_rythme": "Tête + périodicité",
    "porte_95": "Tête derrière une porte", "fusion_rangs": "Tête et signal, moyenne des rangs",
    "fusion_tout": "Tête + les sept descripteurs", "signal_appris": "Signal seul, les sept appris",
    "contraste": "Contraste avec les bandes voisines", "periodicite": "Périodicité",
    "notes_hysteresis": "Notes à deux seuils", "notes": "Nombre de notes", "rythme": "Rythme",
    "pcen": "Pic après PCEN", "energie": "Pic d'énergie, 3-7 kHz",
}  # fmt: skip


def fr(x: float, chiffres: int = 2) -> str:
    return f"{x:.{chiffres}f}".replace(".", ",")


def habiller(ax, noms: list[str]) -> None:
    ax.set_yticks(range(len(noms)), noms, fontsize=10)
    ax.set_ylim(len(noms) - 0.4, -0.6)
    ax.grid(axis="x", color=GRILLE, linewidth=0.8)
    ax.set_axisbelow(True)
    ax.tick_params(length=0, colors=GRIS)
    for t in ax.get_yticklabels():
        t.set_color(ENCRE)
    for s in ax.spines.values():
        s.set_visible(False)


def points(ax, t: pd.DataFrame, valeur: str, bas: str, haut: str, texte) -> None:
    for i, r in enumerate(t.to_dict("records")):
        ax.plot([r[bas], r[haut]], [i, i], color=BLEU, linewidth=2, solid_capstyle="round")
        ax.plot(r[valeur], i, "o", color=BLEU, markersize=9, markeredgecolor="white")
        ax.annotate(texte(r), (r[haut], i), xytext=(8, 0), textcoords="offset points",
                    va="center", fontsize=9.5, color=GRIS,
                    bbox={"facecolor": "white", "edgecolor": "none", "pad": 1})  # fmt: skip


def repere(ax, x: float, texte: str) -> None:
    ax.axvline(x, color=GRIS, linewidth=1, linestyle=(0, (4, 3)))
    ax.annotate(texte, (x, 1), xycoords=("data", "axes fraction"), xytext=(4, 3),
                textcoords="offset points", fontsize=9, color=GRIS)  # fmt: skip


def figure_ap() -> None:
    t = pd.read_csv(D.SORTIE / "seuls.csv")
    t = t[t["encodeur"] == "birdnet-bacpipe1.3.5"].sort_values("ap", ascending=False)
    fig, ax = plt.subplots(figsize=(9, 5.2))
    points(ax, t, "ap", "bas", "haut", lambda r: fr(r["ap"]))
    habiller(ax, [NOMS[m] for m in t["methode"]])
    repere(ax, t["hasard"].iloc[0], "hasard")
    ax.set_xlim(0, 1)
    ax.set_xticks([0, 0.25, 0.5, 0.75, 1], ["0", "0,25", "0,50", "0,75", "1"])
    ax.set_xlabel("Précision moyenne par extrait, moyenne des trois forêts, intervalle à 95 %",
                  color=GRIS)  # fmt: skip
    fig.tight_layout()
    fig.savefig(SORTIE / "ap.png", dpi=150)
    plt.close(fig)


def figure_portes() -> None:
    t = pd.read_csv(D.SORTIE / "portes.csv")
    t = t[(t["cible"] == 0.95) & (t["foret"] == "toutes")]
    t = t.sort_values("heures_ecartees", ascending=False)
    fig, (g, d) = plt.subplots(1, 2, figsize=(10.5, 3.9), sharey=True)
    points(g, t, "heures_ecartees", "heures_ecartees_bas", "heures_ecartees_haut",
           lambda r: f"{100 * r['heures_ecartees']:.0f} %")  # fmt: skip
    points(d, t, "part_perdue", "part_perdue_bas", "part_perdue_haut",
           lambda r: f"{r['positifs_perdus']} sur {r['positifs']}")  # fmt: skip
    for ax in (g, d):
        habiller(ax, [NOMS[m] for m in t["variante"]])
    repere(g, 0.5, "au moins 50 % demandés")
    repere(d, 0.05, "au plus 5 % permis")
    g.set_xlim(-0.02, 0.85)
    g.set_xticks([0, 0.25, 0.5, 0.75], ["0 %", "25 %", "50 %", "75 %"])
    d.set_xlim(-0.01, 0.25)
    d.set_xticks([0, 0.1, 0.2], ["0 %", "10 %", "20 %"])
    g.set_xlabel("Heures d'enregistrement écartées", color=GRIS)
    d.set_xlabel("Extraits positifs perdus", color=GRIS)
    fig.tight_layout()
    fig.savefig(SORTIE / "portes.png", dpi=150)
    plt.close(fig)


if __name__ == "__main__":
    SORTIE.mkdir(parents=True, exist_ok=True)
    figure_ap()
    figure_portes()
