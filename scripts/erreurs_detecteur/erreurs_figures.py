"""Figures du document, tirées du seul tableau `causes.csv`, sans aucun enregistrement.

    uv run --no-sync python scripts/erreurs_detecteur/erreurs_figures.py

Écrit dans documentation/erreurs-du-detecteur/ : `fausses-alertes.png` et `chants-manques.png`.
"""

from __future__ import annotations

import erreurs_donnees as E  # en premier : borne les fils, pose les chemins du dépôt

# isort: split
import erreurs_etude as T
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402

SORTIE = E.ROOT / "documentation" / "erreurs-du-detecteur"
ENCRE, GRIS, GRILLE = "#1F2933", "#52606D", "#E4E7EB"
STYLES = {"birdnet": ("BirdNET 2.4", "#257de0", "o"), "perch": ("Perch 2.0", "#c2570c", "D")}
NOMS = {
    "faux_ami": "Un faux ami est tracé",
    "contraste": "Pic net dans la bande de l'espèce", "son_continu": "Son continu dans la bande",
    "niveau": "Fond fort, 3 à 7 kHz", "eau": "Pluie ou eau, selon Perch",
    "insectes": "Insectes, selon Perch", "grenouilles": "Grenouille, selon Perch",
    "oiseaux": "Oiseaux, selon Perch", "heure_de_pic": "Heure de pic de chant",
    "lieu_habite": "Point d'écoute avec A. blanci", "chant_faible": "Chant faible",
    "chant_couvert": "Chant peu détaché des bandes voisines", "fond_fort": "Fond fort, 3 à 7 kHz",
    "peu_de_chant": "Deux secondes tracées au plus", "un_seul_appel": "Un seul appel",
    "choeur": "Plusieurs chanteurs", "autre_piste": "Chant plus fort sur l'autre piste",
    "hors_pic": "Hors des heures de pic", "qualite_c": "Tracé de qualité C",
}  # fmt: skip


def figure(t: pd.DataFrame, titre: str, chemin):
    """Un point et un intervalle par cause et par encodeur, les plus gros écarts en haut. Sans
    intervalle calculable (un groupe sans aucune erreur), le point est seul.
    Symbole plein : p corrigée sous 0,05. Rend la figure, déjà écrite et fermée."""
    t = t.dropna(subset=["difference"])
    ordre = t.groupby("cause")["difference"].mean().sort_values(ascending=False).index
    fig, ax = plt.subplots(figsize=(9.5, 0.62 * len(ordre) + 1.5))
    for k, (court, (_, couleur, forme)) in enumerate(STYLES.items()):
        d = t[t["encodeur"] == court].set_index("cause").reindex(ordre)
        for i, r in enumerate(d.itertuples()):
            y = i + (k - 0.5) * 0.3
            ax.plot([100 * r.bas, 100 * r.haut], [y, y], color=couleur, lw=2)
            plein = r.p_holm < 0.05
            ax.plot(100 * r.difference, y, forme, color=couleur, ms=8, mew=1.8,
                    mfc=couleur if plein else "white")  # fmt: skip
    ax.axvline(0, color=GRIS, lw=1)
    ax.set_yticks(range(len(ordre)), [NOMS[c] for c in ordre], fontsize=10, color=ENCRE)
    ax.set_ylim(len(ordre) - 0.4, -0.6)
    ax.set_xlabel(titre, color=GRIS)
    ax.grid(axis="x", color=GRILLE, lw=0.8)
    ax.set_axisbelow(True)
    ax.tick_params(length=0, colors=GRIS)
    for s in ax.spines.values():
        s.set_visible(False)
    # poignées à part : remplir celles de l'axe remplirait aussi les symboles de la première ligne
    poignees = [Line2D([], [], color=c, marker=m, ls="", ms=8) for _, c, m in STYLES.values()]
    fig.legend(
        poignees,
        [nom for nom, _, _ in STYLES.values()],
        loc="upper right",
        ncols=2,
        frameon=False,
        fontsize=10,
    )
    fig.tight_layout(rect=(0, 0, 1, 0.95))
    fig.savefig(chemin, dpi=150)
    plt.close(fig)
    return fig


def main() -> None:
    SORTIE.mkdir(parents=True, exist_ok=True)
    t = pd.read_csv(E.SORTIE / "causes.csv")
    t = t[t["tolerance"] == T.PRINCIPAL]
    for genre, quoi, nom in (
        ("fausse_alerte", "fausses alertes", "fausses-alertes"),
        ("chant_manque", "chants manqués", "chants-manques"),
    ):
        figure(
            t[t["erreur"] == genre],
            f"Écart de {quoi} avec la cause, en points de pourcentage (intervalle à 95 %)",
            SORTIE / f"{nom}.png",
        )


if __name__ == "__main__":
    main()
