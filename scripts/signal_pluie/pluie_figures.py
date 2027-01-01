"""Étape 3 de l'étude « pluie » : figures du rapport, tirées des seuls CSV de pluie_etude.py.

    uv run --no-sync python scripts/signal_pluie/pluie_figures.py

Écrit dans scripts/signal_pluie/figures/ : ap.png, prix.png, pluie_mesuree.png.
"""

from __future__ import annotations

from pathlib import Path

import matplotlib
import pluie_mesures as M

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

SORTIE = Path(__file__).resolve().parent / "figures"
BLEU, ORANGE, ENCRE, GRIS, GRILLE = "#257de0", "#c2571a", "#1F2933", "#52606D", "#E4E7EB"
NOMS = {
    "psd1": "Niveau 0,6-1,2 kHz", "psd2": "Niveau 4,4-5,6 kHz",
    "s2n1": "Rapport signal/bruit 0,6-1,2 kHz", "s2n2": "Rapport signal/bruit 4,4-5,6 kHz",
    "hardrain_et": "hardRain, règle ET", "hardrain_ou": "hardRain, règle OU",
    "signal4": "Logistique, quatre mesures", "signal6": "Logistique, mesures et constance",
    "perch_logit": "Perch 2.0, réponse « Rain »", "perch_logistique": "Logistique sur Perch 2.0",
    "birdnet3_logistique": "Logistique sur BirdNET 3.0.1",
}  # fmt: skip
JEUX = {"beambient": "BE-Ambient (Europe)", "edansa": "EDANSA (Alaska)", "esc50": "ESC-50 (web)"}


def fr(x: float, chiffres: int = 2) -> str:
    return f"{x:.{chiffres}f}".replace(".", ",")


def sobre(ax, axe: str) -> None:
    ax.grid(axis=axe, color=GRILLE, linewidth=0.8)
    ax.set_axisbelow(True)
    ax.tick_params(length=0, colors=GRIS, labelsize=9.5)
    for s in ax.spines.values():
        s.set_visible(False)


def enregistrer(fig, nom: str) -> None:
    SORTIE.mkdir(exist_ok=True)
    fig.tight_layout()
    fig.savefig(SORTIE / nom, dpi=130, facecolor="white")
    plt.close(fig)


def figure_ap() -> None:
    t = pd.read_csv(M.SORTIE / "ap.csv").query("jeu == 'moyenne_3_jeux'")
    t = t.sort_values("ap", ascending=False).reset_index(drop=True)
    fig, ax = plt.subplots(figsize=(9, 5))
    for i, r in t.iterrows():
        c = ORANGE if r["methode"].startswith(("perch", "birdnet")) else BLEU
        ax.plot([r["bas"], r["haut"]], [i, i], color=c, linewidth=2, solid_capstyle="round")
        ax.plot(r["ap"], i, "o", color=c, markersize=9, markeredgecolor="white")
        ax.annotate(fr(r["ap"]), (r["haut"], i), xytext=(8, 0), textcoords="offset points",
                    va="center", fontsize=9.5, color=GRIS)  # fmt: skip
    hasard = t["hasard"].mean()
    ax.axvline(hasard, color=GRIS, linewidth=1, linestyle=(0, (4, 3)))
    ax.annotate(f"hasard {fr(hasard)}", (hasard, 1), xycoords=("data", "axes fraction"),
                xytext=(4, 3), textcoords="offset points", fontsize=9, color=GRIS)  # fmt: skip
    ax.set_yticks(range(len(t)), [NOMS[m] for m in t["methode"]])
    ax.invert_yaxis()
    ax.set_xlim(0, 1.05)
    ax.set_xticks([0, 0.25, 0.5, 0.75, 1], ["0", "0,25", "0,50", "0,75", "1"])
    ax.set_xlabel("Précision moyenne par fichier, moyenne de trois jeux jamais appris, intervalle "
                  "à 95 %\nbleu : traitement du signal ; orange : réseau de neurones",
                  color=GRIS, fontsize=9.5)  # fmt: skip
    sobre(ax, "x")
    enregistrer(fig, "ap.png")


def figure_prix() -> None:
    p = pd.read_csv(M.SORTIE / "prix.csv").query("mode == 'regle_ailleurs' and rappel_vise == 0.9")
    methodes = ("psd2", "hardrain_et", "signal4", "perch_logit", "perch_logistique")
    fig, axes = plt.subplots(1, 3, figsize=(11, 3.9), sharey=True)
    for ax, (j, nom) in zip(axes, JEUX.items(), strict=True):
        t = p[p["jeu"] == j].set_index("methode").loc[list(methodes)]
        y = range(len(t))
        ax.hlines(y, 0, 1, color=GRILLE, linewidth=0.8)
        ax.plot(t["pluie_trouvee"], y, "o", color=BLEU, markersize=9, label="pluie trouvée")
        ax.plot(t["sans_pluie_ecartes"], y, "s", color=ORANGE, markersize=8,
                label="sons sans pluie écartés à tort")  # fmt: skip
        ax.axvline(0.9, color=GRIS, linewidth=1, linestyle=(0, (4, 3)))
        ax.set_title(nom, fontsize=10.5, color=ENCRE)
        ax.set_xlim(-0.04, 1.04)
        ax.set_xticks([0, 0.5, 0.9], ["0", "50 %", "90 % visé"])
        sobre(ax, "x")
    axes[0].set_yticks(range(len(methodes)), [NOMS[m] for m in methodes])
    axes[0].invert_yaxis()
    fig.legend(*axes[0].get_legend_handles_labels(), loc="lower center", ncols=2, frameon=False,
               fontsize=9.5)  # fmt: skip
    fig.tight_layout(rect=(0, 0.09, 1, 1))
    SORTIE.mkdir(exist_ok=True)
    fig.savefig(SORTIE / "prix.png", dpi=130, facecolor="white")
    plt.close(fig)


def figure_xavier() -> None:
    t = pd.read_csv(M.SORTIE / "xavier.csv")
    classes = {"light": "faible", "moderate": "modérée", "heavy": "forte"}
    fig, axes = plt.subplots(1, 2, figsize=(9, 3.6), sharey=True)
    noms = {"low_varzea": "Forêt inondable, site 1", "chavascal": "Forêt inondable, site 2"}
    for ax, (s, nom) in zip(axes, noms.items(), strict=True):
        for m, c, forme in (("psd1", BLEU, "o"), ("psd2", ORANGE, "s")):
            g = t[(t["site"] == s) & (t["methode"] == m)].set_index("classe")
            ax.plot(range(3), g.loc[list(classes), "trouvee_a_5pc"], "-" + forme, color=c,
                    label=NOMS[m], markersize=8)  # fmt: skip
        n = g.loc[list(classes), "n_pluie"]
        ax.set_xticks(range(3), [f"{v}\n({n[k]} fichiers)" for k, v in classes.items()])
        ax.set_title(nom, fontsize=10.5, color=ENCRE)
        ax.set_ylim(0, 1.03)
        ax.set_yticks([0, 0.5, 1], ["0", "50 %", "100 %"])
        ax.set_xlim(-0.3, 2.3)
        sobre(ax, "y")
    axes[0].set_ylabel("Pluie trouvée, 5 % des\nfichiers secs pris à tort\n(seuil réglé sur place)",
                       color=GRIS)  # fmt: skip
    axes[1].legend(frameon=False, fontsize=9.5, loc="center right", bbox_to_anchor=(1, 0.3))
    enregistrer(fig, "pluie_mesuree.png")


if __name__ == "__main__":
    figure_ap()
    figure_prix()
    figure_xavier()
