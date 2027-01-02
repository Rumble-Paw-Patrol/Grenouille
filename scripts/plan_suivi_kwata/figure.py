"""Figure du rapport, tirée des tableaux de `resultats/`."""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

ICI = Path(__file__).parent
BLEU, ORANGE, VERT = "#257de0", "#f47230", "#00b894"
ENCRE, GRIS = "#191919", "#666666"
COULEURS = {"central": BLEU, "sosies": VERT, "défavorable": ORANGE}


def lire(nom):
    return pd.read_csv(ICI / "resultats" / nom)


def main():
    plt.rcParams.update({
        "font.family": ["Segoe UI", "Arial", "DejaVu Sans"], "font.size": 9, "text.color": ENCRE,
        "axes.labelcolor": GRIS, "xtick.color": GRIS, "ytick.color": GRIS, "axes.edgecolor": "#ccc",
        "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True,
        "grid.color": "#ececec", "grid.linewidth": 0.8, "axes.axisbelow": True,
        "axes.titlelocation": "left", "axes.titlesize": 10.5,
        "axes.titleweight": "bold", "lines.linewidth": 2, "lines.markersize": 5,
    })
    fig, axes = plt.subplots(2, 2, figsize=(11, 8.2))
    a, b, c, d = axes.ravel()

    t = lire("presence.csv").query("extraits_par_jour == 10 and points == 4")
    for nom, couleur in COULEURS.items():
        u = t[t.scenario == nom]
        a.plot(u.jours, 100 * u.chance, "o-", color=couleur, label=nom)
    t = lire("ecoutes.csv").query("extraits_au_plus == 30 and points == 4")
    for nom in ("sosies", "défavorable"):
        u = t[t.scenario == nom]
        a.plot(u.jours, 100 * u.chance_de_confirmer, "o:", color=COULEURS[nom],
               label=f"{nom}, 30 extraits par lieu")
    a.legend(frameon=False, loc="lower right", bbox_to_anchor=(1, 0.0), fontsize=8.5)
    a.axhline(95, color=GRIS, lw=1, ls="--")
    a.set(title="A. Confirmer la présence, 4 points étalés dans un domaine",
          xlabel="jours d'écoute", ylabel="chance d'un cri confirmé (%)",
          ylim=(0, 105), xlim=(0, 29))

    t = lire("plan_precision.csv").query(
        "disposition == '4 points à 500 m' and jours == 14 and part_domaines == 0.2"
        " and ecoute == '10 par lieu et par jour'")
    for nom, couleur in COULEURS.items():
        u = t[(t.scenario == nom) & (t.lieux <= 200)]
        b.plot(u.lieux, 100 * u.erreur_95, "o-", color=couleur, label=nom)
    u = t[(t.scenario == "central") & (t.lieux <= 200)]
    b.plot(u.lieux, 100 * u.erreur_95_part_domaines, "o:", color=BLEU,
           label="central, lu à tort comme part du territoire")
    b.axhline(10, color=GRIS, lw=1, ls="--")
    b.legend(frameon=False, fontsize=8.5)
    b.set(title="B. Part des lieux traversés (35 % en vrai), 4 points, 14 jours",
          xlabel="nombre de lieux", ylabel="erreur dans 95 % des cas (points)", ylim=(0, None))

    t = lire("fausses_alarmes.csv").query("part == 0.2")
    egales, inegales = t[~t.inegales], t[t.inegales]
    c.plot(egales.fausses_par_heure, 100 * egales.mackenzie, "o-", color=BLEU,
           label="modèle sans fausse alarme (MacKenzie)")
    for u, couleur, nom in ((egales, VERT, "modèle avec fausses alarmes (Royle et Link)"),
                            (inegales, ORANGE, "le même, fausses alarmes inégales entre lieux")):
        dit = u[u.royle_link_largeur_intervalle <= 0.8]
        muet = u[u.royle_link_largeur_intervalle > 0.8]
        c.plot(dit.fausses_par_heure, 100 * dit.royle_link, "o-", color=couleur, label=nom)
        for i, x in enumerate(muet.fausses_par_heure):
            c.plot([x, x], [0, 100], color=couleur, lw=5, alpha=0.3, solid_capstyle="butt",
                   label="" if i else "barre : ce modèle ne peut rien dire")
    c.axhline(20, color=GRIS, lw=1, ls="--")
    c.annotate("vraie part : 20 %", (0.02, 20), xytext=(0, -11), textcoords="offset points",
               ha="right", fontsize=8.5)
    c.set_xscale("log")
    c.set_xticks([0.001, 0.01, 0.1, 1], ["0,001", "0,01", "0,1", "1"])
    c.legend(frameon=False, fontsize=8.5)
    c.set(title="C. Sans écoute humaine, 7 jours", xlabel="fausses alarmes par heure",
          ylabel="part estimée, moyenne (%)", ylim=(0, 148),
          yticks=range(0, 101, 20))

    t = lire("espacement.csv").query("part == 0.5")
    d.plot(t.ecart_m, 100 * 1.96 * t.ecart_type_vrai, "o-", color=ORANGE, label="erreur vraie")
    d.plot(t.ecart_m, 100 * t.demi_largeur_annoncee, "o-", color=BLEU,
           label="erreur annoncée par le modèle")
    d.axvline(1597, color=GRIS, lw=1, ls="--")
    d.annotate("largeur d'un domaine", (1597, 50), xytext=(5, 0), textcoords="offset points",
               fontsize=8.5)
    d.legend(frameon=False)
    d.set_xticks(np.arange(0, 4001, 1000))
    d.set(title="D. 36 points en carré, 14 jours, vraie part 50 %",
          xlabel="écart entre points voisins (m)", ylabel="± points, à 95 %", ylim=(0, None))

    fig.text(0.01, 0.005, "Données simulées, d'après des valeurs publiées surtout pour l'atèle de "
             "Geoffroy. Extraits écoutés au plus : 10 par point et par jour en A (trait plein) "
             "et D, 10 par lieu et par jour en B.",
             fontsize=8.5, color=GRIS)
    fig.tight_layout(rect=(0, 0.025, 1, 1), h_pad=2, w_pad=2)
    fig.savefig(ICI / "plan_suivi_kwata.png", dpi=150)


if __name__ == "__main__":
    main()
