"""Figures et tableaux du rapport, recalculés depuis `donnees/*.csv` (rien d'autre à lancer).

    uv run --group notebook python \
        anuraset/benchmarks/__DOSSIER__/generer.py

(ou detecteurs/<Nom>/benchmarks/__DOSSIER__/generer.py pour un autre détecteur)

Couleurs : palette de référence du skill dataviz (catégorielle pour les sites, rampe bleue pour
les AP, bleu/orange pour AP poolée / AP par site, formes différentes en plus de la couleur).

À remplacer : __DOSSIER__, __ENCODEUR__, __FENETRE__, __TIRAGE__. Les cibles et les sites sont lus
dans `donnees/` ; CIBLES, SITES et CAS_AMORCAGE ne servent qu'à imposer un ordre, des couleurs ou
d'autres cas. Sans `donnees/amorcage.csv`, pas de figure 5 ; présent, il a les colonnes qu'écrit
`anuraset/calcul/rassembler.py` (COLONNES_AMORCAGE ; `precision_site` facultative).
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap  # noqa: E402

ICI = Path(__file__).resolve().parent
DONNEES = ICI / "donnees"
FIGURES = ICI / "figures"
# anuraset/benchmarks/tableaux.py (rendu des tableaux), cherché en remontant du rapport, où qu'il
# soit rangé (anuraset/benchmarks/ ou detecteurs/<Nom>/benchmarks/), puis du dossier courant.
for racine in (*ICI.parents, Path.cwd()):
    if (racine / "anuraset" / "benchmarks" / "tableaux.py").is_file():
        sys.path.insert(0, str(racine / "anuraset" / "benchmarks"))
        break
else:
    raise SystemExit("anuraset/benchmarks/tableaux.py introuvable : lancer depuis le dépôt")
import tableaux  # noqa: E402

SURFACE, ENCRE, ENCRE_2, FILET = "#fcfcfb", "#0b0b0b", "#52514e", "#e1e0d9"
COULEURS = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#7a5cd0", "#d0508c", "#0f9d9a"]
AUTRES = "#b5b3ac"  # sites au-delà des couleurs, réunis sur la figure 1
POOLEE, PAR_SITE = "#2a78d6", "#eb6834"
BLEUS = ["#f0efec", "#cde2fb", "#9ec5f4", "#6da7ec", "#3987e5", "#256abf", "#184f95", "#0d366b"]
REFERENCE = "logistic"
ENCODEUR = "__ENCODEUR__"
FENETRE_S = "__FENETRE__"  # durée des fenêtres de l'encodeur
TIRAGE = "__TIRAGE__"  # négatifs jugés ; AnuraSet : « 20 négatifs par positif et par site »
# None : lus dans donnees/. Sinon, une liste (cibles, sites, couples cible-site).
CIBLES: list[str] | None = None  # défaut : de la plus dure à la plus facile (AP de REFERENCE)
SITES: list[str] | None = None  # défaut : ordre naturel des noms
CAS_AMORCAGE: list[tuple[str, str]] | None = None  # défaut : `sites_presque_vides`
# Colonnes lues dans amorcage.csv, aux noms de rassembler.py (le rapport 04 en a d'autres).
COLONNES_AMORCAGE = [
    "species",
    "head",
    "site",
    "n_pos",
    "ap_site",
    "recall_seuil_ailleurs",
    "precision_seuil_ailleurs",
    "recall_seuil_sur_place",
]

plt.rcParams.update(
    {
        "font.family": "DejaVu Sans",
        "font.size": 10,
        "axes.edgecolor": FILET,
        "axes.labelcolor": ENCRE_2,
        "xtick.color": ENCRE_2,
        "ytick.color": ENCRE,
        "axes.facecolor": SURFACE,
        "figure.facecolor": SURFACE,
        "savefig.facecolor": SURFACE,
    }
)


def site_key(site: object) -> str:
    return str(site).replace("INCT04", "INCT4")


def load() -> dict[str, pd.DataFrame]:
    out = {p.stem: pd.read_csv(p) for p in DONNEES.glob("*.csv")}
    if "amorcage" in out:
        absentes = [c for c in COLONNES_AMORCAGE if c not in out["amorcage"]]
        if absentes:
            raise SystemExit(
                f"donnees/amorcage.csv : colonnes absentes : {', '.join(absentes)} (format"
                " attendu : celui d'anuraset/calcul/rassembler.py ; sans ce fichier, pas de figure)"
            )
    for key, col in (("sites", "held_out_site"), ("amorcage", "site")):
        if key in out:
            out[key][col] = out[key][col].map(site_key)
    return out


def cibles(tetes: pd.DataFrame) -> list[str]:
    """Cibles de `tetes.csv`, de la plus dure à la plus facile (AP poolée de REFERENCE)."""
    if CIBLES is not None:
        return CIBLES
    w = tetes[(tetes["level"] == "window") & (tetes["head"] == REFERENCE)]
    ranked = w.sort_values("ap")["species"].drop_duplicates().tolist()
    return ranked + sorted(set(tetes["species"]) - set(ranked))


def noms_sites(sites: pd.DataFrame) -> list[str]:
    """Sites de `sites.csv`, dans l'ordre naturel (INCT4 avant INCT17)."""
    if SITES is not None:
        return SITES
    return sorted(
        sites["held_out_site"].unique(),
        key=lambda s: [
            (0, int(t), "") if t.isdigit() else (1, 0, t) for t in re.split(r"(\d+)", s)
        ],
    )


def sites_presque_vides(amorcage: pd.DataFrame) -> list[tuple[str, str]]:
    """Le site le moins fourni de chaque cible, s'il a au moins 10 fenêtres positives (en dessous,
    un rappel ne se lit pas) et moins de 10 % de celles du site le plus fourni. Sur AnuraSet :
    PITAZU à INCT41 et LEPLAT à INCT4, les deux cas des rapports."""
    if CAS_AMORCAGE is not None:
        return CAS_AMORCAGE
    out = []
    for sp, part in amorcage.groupby("species", sort=False):
        n = part.groupby("site")["n_pos"].first()
        few = n[(n >= 10) & (n < 0.1 * n.max())]
        if len(few):
            out.append((sp, few.idxmin()))
    return out


def head_order(tetes: pd.DataFrame) -> list[str]:
    """Têtes par rang moyen de l'AP poolée (fenêtres) sur les espèces, la meilleure en haut."""
    w = tetes[tetes["level"] == "window"].copy()
    w["rang"] = w.groupby("species")["ap"].rank(ascending=False)
    return w.groupby("head")["rang"].mean().sort_values().index.tolist()


def figure_positifs(sites: pd.DataFrame, especes: list[str], noms: list[str]) -> None:
    """Fenêtres positives de chaque cible, par site : où elle est entendue, et combien."""
    counts = (
        sites[sites["head"] == REFERENCE]
        .pivot_table(index="species", columns="held_out_site", values="n_pos", aggfunc="first")
        .reindex(index=especes[::-1], columns=noms)
        .fillna(0)
    )
    couleurs = dict(zip(noms, COULEURS, strict=False))
    if len(noms) > len(COULEURS):  # les plus fournis en couleur, les autres réunis
        order = counts.sum().sort_values(ascending=False, kind="stable").index
        gardes = [s for s in noms if s in set(order[: len(COULEURS)])]
        reste = f"{len(noms) - len(gardes)} autres sites"
        counts[reste] = counts[[s for s in noms if s not in gardes]].sum(axis=1)
        couleurs = {**dict(zip(gardes, COULEURS, strict=True)), reste: AUTRES}
    total_max = max(counts[list(couleurs)].sum(axis=1).max(), 1)
    fig, ax = plt.subplots(figsize=(8.5, 1.2 + 0.4 * len(counts)))
    left = np.zeros(len(counts))
    for site, color in couleurs.items():
        values = counts[site].to_numpy()
        ax.barh(
            counts.index,
            values,
            left=left,
            color=color,
            edgecolor=SURFACE,
            linewidth=2,
            height=0.62,
            label=site,
        )
        for i, v in enumerate(values):
            if v >= 0.04 * total_max:  # assez large pour le nombre
                ax.text(
                    left[i] + v / 2,
                    i,
                    f"{int(v)}",
                    ha="center",
                    va="center",
                    fontsize=8.5,
                    color=ENCRE,
                )
        left += values
    for i, total in enumerate(left):
        ax.text(
            total + 0.013 * total_max, i, f"{int(total)}", va="center", fontsize=9, color=ENCRE_2
        )
    ax.set_xlabel(f"fenêtres positives ({FENETRE_S} s)")
    ax.set_xlim(0, total_max * 1.1)
    ax.spines[["top", "right"]].set_visible(False)
    ax.legend(ncol=4, frameon=False, loc="lower center", bbox_to_anchor=(0.5, 1.0), fontsize=9)
    ax.grid(axis="x", color=FILET, linewidth=0.6)
    ax.set_axisbelow(True)
    fig.tight_layout()
    fig.savefig(FIGURES / "1_positifs_par_site.png", dpi=150)
    plt.close(fig)


def figure_ap_par_site(
    sites: pd.DataFrame, order: list[str], especes: list[str], noms: list[str]
) -> None:
    """AP de chaque tête sur chaque site tenu à l'écart (sites où la cible a des positifs)."""
    s = sites[sites["n_pos"] > 0]
    columns = [
        (sp, site)
        for sp in especes
        for site in noms
        if ((s["species"] == sp) & (s["held_out_site"] == site)).any()
    ]
    ap = s.set_index(["species", "held_out_site", "head"])["ap"]
    grid = np.array([[ap.get((sp, site, h), np.nan) for sp, site in columns] for h in order])
    n_pos = [
        int(s[(s["species"] == sp) & (s["held_out_site"] == site)]["n_pos"].iloc[0])
        for sp, site in columns
    ]
    cmap = LinearSegmentedColormap.from_list("bleus", BLEUS)
    fig, ax = plt.subplots(figsize=(1.8 + 0.72 * len(columns), 0.36 * len(order) + 1.8))
    ax.imshow(grid, cmap=cmap, vmin=0, vmax=1, aspect="auto")
    for i in range(grid.shape[0]):
        for j in range(grid.shape[1]):
            v = grid[i, j]
            ax.text(
                j,
                i,
                "–" if np.isnan(v) else f"{v:.2f}",
                ha="center",
                va="center",
                fontsize=8,
                color="#ffffff" if v > 0.62 else ENCRE,
            )
    ax.set_yticks(range(len(order)), order, fontsize=9, family="DejaVu Sans Mono")
    labels = [f"{sp}\n{site}\n{n} pos." for (sp, site), n in zip(columns, n_pos, strict=True)]
    ax.set_xticks(range(len(columns)), labels, fontsize=7.5)
    ax.xaxis.tick_top()
    for j in range(1, len(columns)):  # séparation entre espèces
        if columns[j][0] != columns[j - 1][0]:
            ax.axvline(j - 0.5, color=SURFACE, linewidth=4)
    ax.tick_params(length=0)
    for side in ax.spines.values():
        side.set_visible(False)
    fig.tight_layout()
    fig.savefig(FIGURES / "2_ap_par_site.png", dpi=150)
    plt.close(fig)


def figure_poolee_site(tetes: pd.DataFrame, order: list[str], especes: list[str]) -> None:
    """AP poolée (tous les sites ensemble) contre AP moyenne par site, tête par tête."""
    w = tetes[tetes["level"] == "window"]
    fig, grille = plt.subplots(
        1,
        len(especes),
        figsize=(3 + 2 * len(especes), 0.3 * len(order) + 1.6),
        sharey=True,
        squeeze=False,  # une seule cible : un seul panneau
    )
    axes = grille[0]
    y = np.arange(len(order))[::-1]
    for ax, sp in zip(axes, especes, strict=True):
        part = w[w["species"] == sp].set_index("head").reindex(order)
        for yi, (a, b) in zip(y, zip(part["ap"], part["ap_fold_mean"], strict=True), strict=True):
            ax.plot([a, b], [yi, yi], color=FILET, linewidth=2, zorder=1)
        ax.scatter(
            part["ap"],
            y,
            s=36,
            color=POOLEE,
            marker="o",
            zorder=2,
            edgecolor=SURFACE,
            linewidth=1,
            label="AP poolée",
        )
        ax.scatter(
            part["ap_fold_mean"],
            y,
            s=40,
            color=PAR_SITE,
            marker="D",
            zorder=2,
            edgecolor=SURFACE,
            linewidth=1,
            label="AP moyenne par site",
        )
        ax.set_title(sp, fontsize=10, color=ENCRE)
        ax.set_xlim(0, 1)
        ax.set_xticks([0, 0.5, 1])
        ax.grid(axis="x", color=FILET, linewidth=0.6)
        ax.set_axisbelow(True)
        ax.spines[["top", "right", "left"]].set_visible(False)
        ax.tick_params(axis="y", length=0)
    axes[0].set_yticks(y, order, fontsize=9, family="DejaVu Sans Mono")
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, ncol=2, frameon=False, loc="upper center", fontsize=9)
    fig.tight_layout(rect=(0, 0, 1, 0.95))
    fig.savefig(FIGURES / "3_poolee_contre_site.png", dpi=150)
    plt.close(fig)


def tableau_tetes(
    tetes: pd.DataFrame, comparaisons: pd.DataFrame, order: list[str], especes: list[str]
) -> None:
    """Tableau PNG : AP poolée · AP par site, en vert/rouge si l'écart apparié à la
    logistique survit à Holm (toutes cibles et têtes du niveau fenêtre) et atteint 0,02."""
    w = tetes[tetes["level"] == "window"]
    c = comparaisons[comparaisons["level"] == "window"]
    rows = []
    for h in order:
        row: list = [tableaux.C(h, "ref") if h == REFERENCE else h]
        for sp in especes:
            r = w[(w["species"] == sp) & (w["head"] == h)]
            if r.empty:  # tête non jugée sur cette cible
                row.append("–")
                continue
            r = r.iloc[0]
            text = f"{r['ap']:.2f} · {r['ap_fold_mean']:.2f}".replace(".", ",")
            k = c[(c["species"] == sp) & (c["head"] == h)]
            tag = "ref" if h == REFERENCE else None
            if len(k) and bool(k["significant_holm"].iloc[0]) and abs(k["diff"].iloc[0]) >= 0.02:
                tag = "mieux" if k["diff"].iloc[0] > 0 else "moins"
            row.append(tableaux.C(text, tag) if tag else text)
        rows.append(row)
    table = tableaux.Tableau(
        "tetes",
        "Têtes jugées un site à la fois : AP poolée · AP moyenne par site",
        f"{ENCODEUR}, fenêtres de {FENETRE_S} s, {TIRAGE}."
        " Couleur : écart apparié"
        " à la logistique (AP poolée) significatif après Holm et d'au moins 0,02 ; bootstrap par"
        " enregistrement, donc optimiste (les sites ne sont pas tirés).",
        [
            tableaux.Section(
                [tableaux.Colonne("Tête", 1.3, code=True)]
                + [tableaux.Colonne(sp, 1.0) for sp in especes],
                rows,
            )
        ],
        ["Têtes par rang moyen de l'AP poolée."],
        largeur=max(1300, 450 + 250 * len(especes)),  # 1 300 : la place du titre
    )
    tableaux.verifier(table)
    image = tableaux.rendre(table).quantize(colors=48)
    image.save(FIGURES / "4_tableau_tetes.png", optimize=True)


def tableau_amorcage(amorcage: pd.DataFrame, order: list[str], cas: list[tuple[str, str]]) -> None:
    """Tableau PNG : amorcer un site presque vide. AP du site · rappel à précision 0,5 au seuil
    choisi sur les autres sites (entre parenthèses : seuil choisi sur place, optimiste). La
    précision du tirage est suivie de celle estimée sur tout le site (`precision_site`,
    anuraset/calcul/prevalence.py)."""
    rows = []
    for h in order:
        row: list = [tableaux.C(h, "ref") if h == REFERENCE else h]
        for sp, site in cas:
            r = amorcage[(amorcage["species"] == sp) & (amorcage["site"] == site)]
            r = r[r["head"] == h]
            if r.empty:
                row.append("–")
                continue
            r = r.iloc[0]
            prec = r["precision_seuil_ailleurs"]
            prec = "–" if pd.isna(prec) else f"{prec:.2f}"
            if pd.notna(r.get("precision_site")):
                prec += f" → {r['precision_site']:.2f}"
            text = (
                f"{r['ap_site']:.2f} · {r['recall_seuil_ailleurs']:.2f} / {prec} "
                f"({r['recall_seuil_sur_place']:.2f})"
            ).replace(".", ",")
            row.append(tableaux.C(text, "ref") if h == REFERENCE else text)
        rows.append(row)
    n_pos = {
        (sp, site): int(
            amorcage[(amorcage["species"] == sp) & (amorcage["site"] == site)]["n_pos"].iloc[0]
        )
        for sp, site in cas
    }
    table = tableaux.Tableau(
        "amorcage",
        "Amorcer un site presque vide",
        f"{ENCODEUR}. AP du site · rappel / précision obtenus au seuil de précision 0,5 choisi sur"
        f" les autres sites (– : aucune alerte), sur les fenêtres jugées ({TIRAGE}) → précision"
        " estimée sur toutes les fenêtres du site. Entre parenthèses : rappel au seuil choisi sur"
        " place (oracle).",
        [
            tableaux.Section(
                [tableaux.Colonne("Tête", 1.3, code=True)]
                + [
                    tableaux.Colonne(f"{sp} · {site} ({n_pos[(sp, site)]} pos.)", 1.4)
                    for sp, site in cas
                ],
                rows,
            )
        ],
        ["Têtes par rang moyen de l'AP poolée (figure 2)."],
        largeur=max(1300, 400 + 450 * len(cas)),
    )
    tableaux.verifier(table)
    image = tableaux.rendre(table).quantize(colors=48)
    image.save(FIGURES / "5_amorcage.png", optimize=True)


def main() -> None:
    FIGURES.mkdir(exist_ok=True)
    d = load()
    order = head_order(d["tetes"])
    especes, noms = cibles(d["tetes"]), noms_sites(d["sites"])
    figure_positifs(d["sites"], especes, noms)
    figure_ap_par_site(d["sites"], order, especes, noms)
    figure_poolee_site(d["tetes"], order, especes)
    tableau_tetes(d["tetes"], d["comparaisons"], order, especes)
    cas = sites_presque_vides(d["amorcage"]) if "amorcage" in d else []
    if cas:
        tableau_amorcage(d["amorcage"], order, cas)
    else:
        print("pas de figure 5 : ni donnees/amorcage.csv, ni site presque vide (CAS_AMORCAGE)")
    print(sorted(p.name for p in FIGURES.iterdir()))


if __name__ == "__main__":
    main()
