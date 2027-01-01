"""Figures de RAPPORT.md, tirées des seuls tableaux de rapports/swarm-janvier/signal-tirs/.

    uv run --no-sync python scripts/signal_tirs/tirs_figures.py                 (30 secondes)

Écrit dans scripts/signal_tirs/figures/ : `ap.png` (AP de chaque méthode), `raccourcis.png` (AP
avant et après égalisation des raccourcis), `niveau.png` (rappel selon le rapport au fond et la
distance). Les spectrogrammes des fausses alertes vont, eux, dans rapports/ (`faux.png`).
"""

from __future__ import annotations

import matplotlib
import tirs_descripteurs as D

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

FIGURES = D.ROOT / "scripts" / "signal_tirs" / "figures"
BLEU, ORANGE, ENCRE, GRIS, GRILLE = "#257de0", "#c2571a", "#1F2933", "#52606D", "#E4E7EB"
NOMS = {
    "logit": "Perch 2.0, sortie « coup de feu »", "tete": "Logistique sur Perch 2.0",
    "signal_appris": "Signal seul, sept mesures apprises",
    "fusion_tout": "Logistique Perch + sept mesures",
    "fusion_rangs": "Logistique Perch et signal, rangs",
    "logit_signal": "Sortie de Perch et signal, rangs", "energie": "Énergie 0-2 kHz",
    "rapport_fond": "Rapport au fond", "attaque": "Brusquerie de l'attaque",
    "double_fenetre": "Double fenêtre", "decroissance": "Décroissance",
    "queue": "Queue réverbérée", "grave": "Part de grave", "filtre_adapte": "Filtre adapté",
}  # fmt: skip
LIEUX = {"albufera": "Albufera", "belize": "Belize", "savane": "Savane", "vietnam": "Vietnam"}


def fr(x: float) -> str:
    return f"{x:.2f}".replace(".", ",")


def habiller(ax, axe: str) -> None:
    ax.grid(axis=axe, color=GRILLE, linewidth=0.8)
    ax.set_axisbelow(True)
    ax.tick_params(length=0, colors=GRIS)
    for s in ax.spines.values():
        s.set_visible(False)


def enregistrer(fig, chemin) -> None:
    fig.tight_layout()
    fig.savefig(chemin, dpi=150)
    plt.close(fig)


def figure_ap() -> None:
    t = pd.read_csv(D.SORTIE / "ap.csv")
    t = t[t["methode"].isin(NOMS)].sort_values("ap", ascending=False).reset_index(drop=True)
    hasard = pd.read_csv(D.SORTIE / "jeux.csv").groupby("jeu")["hasard"].first().mean()
    fig, ax = plt.subplots(figsize=(9, 5.8))
    for i, r in t.iterrows():
        couleur = BLEU if r["methode"] in ("logit", "tete", "signal_appris") else GRIS
        ax.plot([r["bas"], r["haut"]], [i, i], color=couleur, linewidth=2)
        ax.plot(r["ap"], i, "o", color=couleur, markersize=8, markeredgecolor="white")
        ax.annotate(fr(r["ap"]), (r["haut"], i), xytext=(8, 0), textcoords="offset points",
                    va="center", fontsize=9.5, color=GRIS)  # fmt: skip
    ax.axvline(hasard, color=GRIS, linewidth=1, linestyle=(0, (4, 3)))
    ax.annotate("hasard", (hasard, 1), xycoords=("data", "axes fraction"), xytext=(4, 3),
                textcoords="offset points", fontsize=9, color=GRIS)  # fmt: skip
    habiller(ax, "x")
    ax.set_yticks(range(len(t)), [NOMS[m] for m in t["methode"]], fontsize=10, color=ENCRE)
    ax.set_ylim(len(t) - 0.4, -0.6)
    ax.set_xlim(0, 1)
    ax.set_xticks([0, 0.25, 0.5, 0.75, 1], ["0", "0,25", "0,50", "0,75", "1"])
    ax.set_xlabel("Précision moyenne par fichier, moyenne des quatre jeux, intervalle à 95 %",
                  color=GRIS)  # fmt: skip
    enregistrer(fig, FIGURES / "ap.png")


def figure_raccourcis() -> None:
    t = pd.read_csv(D.SORTIE / "egalise.csv").set_index(["methode", "jeu"])
    fig, axes = plt.subplots(1, 4, figsize=(11, 3), sharey=True)
    methodes = ("logit", "tete", "signal_appris")
    for ax, (j, lieu) in zip(axes, LIEUX.items(), strict=True):
        for i, m in enumerate(methodes):
            r = t.loc[(m, j)]
            ax.plot([r["ap"], r["ap_egal"]], [i, i], color=GRILLE, linewidth=4)
            ax.plot(r["ap"], i, "o", color=GRIS, markersize=8, label="tel quel")
            ax.plot(r["ap_egal"], i, "D", color=ORANGE, markersize=7, label="à raccourci égal")
        ax.axvline(r["hasard_egal"], color=GRIS, linewidth=1, linestyle=(0, (4, 3)))
        habiller(ax, "x")
        ax.set_title(lieu, fontsize=11, color=ENCRE)
        ax.set_xlim(0, 1.04)
        ax.set_xticks([0, 0.5, 1], ["0", "0,5", "1"])
    axes[0].set_yticks(range(3), [NOMS[m] for m in methodes], color=ENCRE)
    axes[0].set_ylim(2.5, -0.5)
    fig.supxlabel("Précision moyenne par fichier (tirets : hasard)", fontsize=10, color=GRIS)
    poignees, textes = axes[0].get_legend_handles_labels()
    fig.legend(poignees[:2], textes[:2], loc="upper left", fontsize=9, frameon=False)
    enregistrer(fig, FIGURES / "raccourcis.png")


def figure_niveau() -> None:
    t = pd.read_csv(D.SORTIE / "rappels.csv")
    fig, axes = plt.subplots(1, 3, figsize=(11, 3.6), sharey=True)
    vues = (("rapport_fond", "belize", "Belize, selon le rapport au fond", "dB au-dessus du fond",
             {0: "< 10", 10: "10-20", 20: "20-30", 30: "> 30"}),
            ("rapport_fond", "savane", "Savane, selon le rapport au fond", "dB au-dessus du fond",
             {0: "< 10", 10: "10-20", 20: "20-30", 30: "> 30"}),
            ("distance", "savane", "Savane, selon la distance", "distance du tireur",
             {10: "10 m", 50: "50 m", 150: "150 m", 350: "350 m"}))  # fmt: skip
    for ax, (selon, jeu, titre, legende, classes) in zip(axes, vues, strict=True):
        g = t[(t["selon"] == selon) & (t["jeu"] == jeu)]
        for m, couleur, trait in (("logit", BLEU, "-"), ("tete", GRIS, "--"),
                                  ("signal_appris", ORANGE, "-")):  # fmt: skip
            h = g[g["methode"] == m].set_index("valeur")["rappel"].reindex(classes)
            ax.plot(range(len(classes)), h, trait, color=couleur, marker="o", markersize=6,
                    linewidth=2, label=NOMS[m])  # fmt: skip
        n = g[g["methode"] == "logit"].set_index("valeur")["tirs"].reindex(classes).fillna(0)
        habiller(ax, "y")
        ax.set_xticks(range(len(classes)),
                      [f"{c}\nn = {int(k)}" for c, k in zip(classes.values(), n, strict=True)])
        ax.set_title(titre, fontsize=10.5, color=ENCRE)
        ax.set_xlabel(legende, color=GRIS)
        ax.set_ylim(0, 1.03)
    axes[0].set_yticks([0, 0.5, 1], ["0 %", "50 %", "100 %"])
    axes[0].set_ylabel("Extraits de tirs retrouvés", color=GRIS)
    axes[2].legend(fontsize=8.5, frameon=False, loc="lower left")
    enregistrer(fig, FIGURES / "niveau.png")


def figure_faux(n: int = 6) -> None:
    """Spectrogrammes des négatifs les mieux notés, pour décrire leur forme (rien n'est écouté)."""
    from kit.core.audio import resample

    faux = pd.read_csv(D.SORTIE / "faux.csv")
    _, chemins = D.configuration()
    vues = [(d, j) for d in ("signal_appris", "logit") for j in ("belize", "savane")]
    fig, axes = plt.subplots(len(vues), n, figsize=(2.1 * n, 1.9 * len(vues)))
    for ligne, (d, j) in zip(axes, vues, strict=True):
        g = faux[(faux["detecteur"] == d) & (faux["jeu"] == j)].head(n)
        for ax, r in zip(ligne, g.itertuples(), strict=True):
            _, x, sr = D.lire(chemins["raw"] / r.path, j)
            s = D.image(resample(x, sr, D.SR)).T
            ax.imshow(s, origin="lower", aspect="auto", cmap="magma", vmin=s.max() - 50)
            ax.set_xticks([])
            ax.set_yticks([])
        ligne[0].set_ylabel(f"{d}\n{j}", fontsize=8)
    enregistrer(fig, D.SORTIE / "faux.png")


if __name__ == "__main__":
    FIGURES.mkdir(parents=True, exist_ok=True)
    figure_ap()
    figure_raccourcis()
    figure_niveau()
    figure_faux()
