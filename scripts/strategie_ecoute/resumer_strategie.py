"""Résume les répétitions de `simuler.py` : tableaux et figures du document.

    uv run --no-sync python scripts/strategie_ecoute/resumer_strategie.py

Seules les graines complètes comptent (les deux encodeurs, tous les viviers) : toutes les moyennes
portent sur les mêmes départs. `bas` et `haut` : 10e et 90e centiles des départs. Ils disent l'effet
du hasard du départ, pas ce qu'un autre corpus donnerait. `gain` : écart moyen avec « au hasard »,
au même départ ; `mieux` : part des départs où l'écart est positif.
"""

from __future__ import annotations

import commun_strategie as C
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402
import strategies as S  # noqa: E402

COULEURS = {"birdnet": "#257de0", "perch": "#d9822b"}
ENCRE, GRIS, GRILLE = "#1F2933", "#52606D", "#E4E7EB"
CLE = ["encodeur", "vivier", "strategie", "tour"]
VIVIERS = {
    "tout": "Lots 1 et 2",
    "2026": "2026 seul",
    "2026_rare": "2026, chants plus rares",
}


def lire(partie: str) -> pd.DataFrame:
    """Répétitions des graines complètes."""
    d = pd.concat(
        [pd.read_parquet(p) for p in sorted((C.SORTIES / partie).glob("*.parquet"))],
        ignore_index=True,
    )
    vus = d[["graine", "encodeur", "vivier"]].drop_duplicates()
    n = vus.groupby("graine").size()
    return d[d["graine"].isin(n.index[n == n.max()])].reset_index(drop=True)


def resumer(d: pd.DataFrame, mesure: str) -> pd.DataFrame:
    """Une ligne par encodeur, vivier, façon de choisir et tour."""
    ref = d[d["strategie"] == "hasard"].set_index(["encodeur", "vivier", "tour", "graine"])[mesure]
    cle = pd.MultiIndex.from_frame(d[["encodeur", "vivier", "tour", "graine"]])
    d = d.assign(ecart=d[mesure].to_numpy() - ref.reindex(cle).to_numpy())
    g = d.groupby(CLE, sort=False)
    out = g.agg(
        ecoutes=("ecoutes", "first"),
        departs=("graine", "nunique"),
        moyenne=(mesure, "mean"),
        bas=(mesure, lambda x: x.quantile(0.1)),
        haut=(mesure, lambda x: x.quantile(0.9)),
        gain=("ecart", "mean"),
        mieux=("ecart", lambda x: (x > 0).mean()),
    )
    return out.reset_index().assign(mesure=mesure)


def habiller(ax, titre: str) -> None:
    ax.set_title(titre, fontsize=10.5, color=ENCRE, loc="left")
    ax.grid(axis="x", color=GRILLE, linewidth=0.8)
    ax.set_axisbelow(True)
    ax.tick_params(length=0, colors=GRIS, labelsize=9)
    for s in ax.spines.values():
        s.set_visible(False)


def points(ax, t: pd.DataFrame) -> None:
    """Moyenne (point) et 10e à 90e centiles (trait), une couleur par encodeur."""
    noms = list(S.STRATEGIES)
    for k, e in enumerate(C.ENCODEURS):
        u = t[t["encodeur"] == e].set_index("strategie").reindex(noms)
        y = [i + (k - 0.5) * 0.34 for i in range(len(noms))]
        ax.hlines(y, u["bas"], u["haut"], color=COULEURS[e], linewidth=2, alpha=0.45)
        ax.plot(u["moyenne"], y, "o", color=COULEURS[e], markersize=7, label=C.NOMS[e])
    ax.set_yticks(range(len(noms)), [S.NOMS[n] for n in noms], color=ENCRE)
    ax.set_ylim(len(noms) - 0.4, -0.6)


def figure(t: pd.DataFrame, panneaux: dict, titre_x: str, nom: str, zero: bool = True) -> None:
    fig, axes = plt.subplots(1, len(panneaux), figsize=(4 * len(panneaux) + 2, 4.4), sharey=True)
    for ax, (vivier, titre) in zip(axes, panneaux.items(), strict=True):
        points(ax, t[t["vivier"] == vivier])
        habiller(ax, titre)
        ax.set_xlabel(titre_x, color=GRIS, fontsize=9.5)
        if zero:
            ax.set_xlim(left=0)
    fig.legend(*axes[0].get_legend_handles_labels(), frameon=False, ncol=2, loc="upper right")
    fig.tight_layout(rect=(0, 0, 1, 0.94))
    C.FIGURES.mkdir(parents=True, exist_ok=True)
    fig.savefig(C.FIGURES / nom, dpi=150)
    plt.close(fig)


def main() -> None:
    d = lire("recolte")
    mesures = ["positifs", "points", "campagnes", "positifs_2026", "points_2026"]
    r = pd.concat([resumer(d, m) for m in mesures], ignore_index=True)
    C.ecrire(r, "recolte.csv")
    e = lire("ecart")
    plafond = e.dropna(subset="ap_plafond").groupby(["encodeur", "vivier"])["ap_plafond"].first()
    a = resumer(e, "ap")
    # Moyenne des quatre campagnes, départ par départ : chaque campagne pèse autant.
    moyen = e.groupby(["encodeur", "strategie", "tour", "graine"], sort=False)
    moyen = moyen[["ap", "ecoutes"]].mean().reset_index().assign(vivier="moyenne")
    a = pd.concat([a, resumer(moyen, "ap")], ignore_index=True)
    cle = pd.MultiIndex.from_frame(a[["encodeur", "vivier"]])
    a["tout_ecoute"] = plafond.reindex(cle).to_numpy()
    haut = plafond.groupby("encodeur").mean()
    m = a["vivier"] == "moyenne"
    a.loc[m, "tout_ecoute"] = a.loc[m, "encodeur"].map(haut)
    C.ecrire(a, "ecart.csv")
    print(f"départs : recolte {d['graine'].nunique()}, ecart {e['graine'].nunique()}")
    t = r[(r["tour"] == 2) & (r["mesure"] == "positifs")]
    figure(t, VIVIERS, "Positifs trouvés sur 120 écoutes", "positifs.png")
    t = r[(r["tour"] == 2) & (r["mesure"] == "points")]
    figure(t, VIVIERS, "Points d'écoute positifs, 120 écoutes", "points.png")
    figure(
        a[a["tour"] == 2],
        {"moyenne": "Moyenne des quatre", "sans Mataroni 2026-01": "Mataroni, janvier 2026"},
        "AP sur la campagne écartée, 120 écoutes",
        "ecart.png",
        zero=False,
    )
    for nom, t in (("recolte", r[r["mesure"].isin(["positifs", "points"])]), ("ecart", a)):
        dernier = t[t["tour"] == 2]
        vue = dernier.pivot_table(
            index="strategie", columns=["mesure", "vivier", "encodeur"], values="moyenne"
        )
        print(nom, "\n", vue.reindex(list(S.STRATEGIES)).round(2).to_string())


if __name__ == "__main__":
    main()
