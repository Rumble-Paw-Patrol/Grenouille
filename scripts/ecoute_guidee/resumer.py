"""Tableaux et figure de RAPPORT.md, tirés des essais écrits par simuler.py.

    uv run --no-sync python scripts/ecoute_guidee/resumer.py

Écrit dans scripts/ecoute_guidee/resultats/ : `cas.csv` (une ligne par terrain, fréquence, règle et
nombre d'écoutes), `conclusion.csv` (les règles de PROTOCOLE.md, comptées en cas), `frequence.csv`
(la fréquence rejouée 1 000 fois), `sensibilite.csv` (C = 0,1, dix répétitions), `controle.csv`
(plans des files prêtes, AP ailleurs sans ESC-50), `frequence_kit.csv` (fréquence tirée de la file
du kit, selon la formule), `suite.csv` (de 25 à 400 écoutes à répétitions égales, avec la suite des
cent premières), `suite_par_jeu.csv` (la même suite, jugée sur chaque publication seule puis sans
elle) et `ecoute_guidee.png`. Refuse de conclure s'il manque un essai.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ICI = Path(__file__).resolve().parent
if str(ICI) not in sys.path:
    sys.path.append(str(ICI))

import regles as R  # noqa: E402
import simuler as S  # noqa: E402

LU = 100  # écoutes : le palier de la question
CAS_MIN = 5  # sur six
FOIS, GAIN_AP, ECART_FREQUENCE = 2.0, 0.02, 0.10
CLE = ["terrain", "part", "regle", "ecoutes"]


def lire(dossier: Path, terrains=tuple(S.TERRAINS), repetitions: int = S.REPETITIONS):
    attendus = [dossier / f"{t}_{p:g}_{g:02d}.csv" for t in terrains for p in S.FREQUENCES
                for g in range(repetitions)]  # fmt: skip
    absents = [f.name for f in attendus if not f.exists()]
    if absents:
        raise SystemExit(f"{len(absents)} essais manquent dans {dossier.name} (dont {absents[0]}) :"
                         " lancer simuler.py")  # fmt: skip
    return pd.concat([pd.read_csv(f) for f in attendus], ignore_index=True)


def par_cas(t: pd.DataFrame) -> pd.DataFrame:
    """Moyennes sur les répétitions, et écarts avec le hasard sur le même terrain."""
    h = t[t["regle"] == "hasard"].set_index(["terrain", "part", "graine", "ecoutes"])
    meme = pd.MultiIndex.from_frame(t[["terrain", "part", "graine", "ecoutes"]])
    t = t.assign(
        role=t["terrain"].map(lambda n: S.TERRAINS[n][2]),
        rien=t["positifs"] == 0,
        gain_ap=t["ap_ailleurs"] - h["ap_ailleurs"].reindex(meme).to_numpy(),
        gain_ap_meme=t["ap_meme"] - h["ap_meme"].reindex(meme).to_numpy(),
        mieux_que_perch=(t["ap_ailleurs"] > t["perch_ailleurs"]).astype(float),
        rapport_naif=t["naive"] / t["vrai"],
        rapport=t["corrigee"] / t["vrai"],
        carre=(t["corrigee"] / t["vrai"] - 1) ** 2,
        carre_naif=(t["naive"] / t["vrai"] - 1) ** 2,
        couvre=((t["bas"] <= t["vrai"]) & (t["vrai"] <= t["haut"])).where(t["haut"].notna()),
        haut_sur_vrai=t["haut"] / t["vrai"],
    )
    g = t.groupby(["role", *CLE])
    moyennes = ["extraits", "vrai", "positifs", "points_positifs", "rien", "ap_ailleurs",
                "perch_ailleurs", "chance_ailleurs", "gain_ap", "ap_meme", "perch_meme",
                "chance_meme", "gain_ap_meme", "mieux_que_perch", "rapport_naif", "rapport",
                "couvre", "haut_sur_vrai"]  # fmt: skip
    c = g[moyennes].agg(lambda v: v.astype(float).mean())
    c["gain_ap_bas"], c["gain_ap_haut"] = g["gain_ap"].quantile(0.1), g["gain_ap"].quantile(0.9)
    c["erreur"], c["erreur_naive"] = np.sqrt(g["carre"].mean()), np.sqrt(g["carre_naif"].mean())
    c = c.reset_index()
    h = c[c["regle"] == "hasard"].set_index(["terrain", "part", "ecoutes"])["positifs"]
    c["fois"] = c["positifs"] / h.reindex(
        pd.MultiIndex.from_frame(c[["terrain", "part", "ecoutes"]])).to_numpy()  # fmt: skip
    return c


def conclure(c: pd.DataFrame, n: int = LU) -> pd.DataFrame:
    """Les règles écrites d'avance, en nombre de cas principaux sur six."""
    p = c[(c["role"] == "principal") & (c["ecoutes"] == n)]
    g = p.groupby("regle")
    d = pd.DataFrame({
        "cas": g.size(),
        "fois_moyen": g["fois"].mean(),
        "cas_deux_fois_plus": g["fois"].agg(lambda v: (v >= FOIS).sum()),
        "gain_ap_moyen": g["gain_ap"].mean(),
        "cas_ap_gagne": g["gain_ap"].agg(lambda v: (v >= GAIN_AP).sum()),
        "cas_ap_perdu": g["gain_ap"].agg(lambda v: (v <= -GAIN_AP).sum()),
        "gain_ap_meme_moyen": g["gain_ap_meme"].mean(),
        "rapport_naif_moyen": g["rapport_naif"].mean(),
        "rapport_moyen": g["rapport"].mean(),
        "erreur_moyenne": g["erreur"].mean(),
        "cas_frequence": g["rapport"].agg(lambda v: ((v - 1).abs() < ECART_FREQUENCE).sum()),
        "couverture": g["couvre"].mean(),
        "sans_exemple": g["rien"].mean(),
    }).reindex(R.REGLES)  # fmt: skip
    d["trouve_plus"] = d["cas_deux_fois_plus"] >= CAS_MIN
    d["meilleur_modele"] = d["cas_ap_gagne"] >= CAS_MIN
    d["donne_la_frequence"] = d["cas_frequence"] >= CAS_MIN
    d["garde"] = d["trouve_plus"] & (d["cas_ap_perdu"] <= 1) & d["donne_la_frequence"]
    return d.rename_axis("regle").reset_index()


def rejouer_frequence(t: pd.DataFrame) -> pd.DataFrame:
    """Par terrain, fréquence et règle : rapport moyen de la fréquence estimée à la vraie, erreur
    quadratique relative, part des estimations nulles, couverture et borne haute moyenne."""
    t = t.assign(rapport=t["corrigee"] / t["vrai"], nulle=(t["corrigee"] == 0).astype(float),
                 haut_sur_vrai=t["haut"] / t["vrai"],
                 couvre=((t["bas"] <= t["vrai"]) & (t["vrai"] <= t["haut"]))
                 .where(t["haut"].notna()).astype(float))  # fmt: skip
    t["carre"] = (t["rapport"] - 1) ** 2
    g = t.groupby(CLE)
    d = g[["rapport", "carre", "nulle", "couvre", "haut_sur_vrai"]].mean()
    d["repetitions"] = g.size()
    d["erreur"] = np.sqrt(d.pop("carre"))
    d["juste"] = (d["rapport"] - 1).abs() < ECART_FREQUENCE
    return d.reset_index()


def controler(t: pd.DataFrame) -> pd.DataFrame:
    """Par cas et par règle, à 100 écoutes : exemples et AP, avec puis sans les sons que Perch a
    appris (`_propre`). Les écarts sont pris avec le hasard sur le même terrain."""
    cas = ["terrain", "part", "graine"]
    h = t[t["regle"] == "hasard"].set_index(cas)
    meme = pd.MultiIndex.from_frame(t[cas])
    t = t.assign(gain_ap=t["ap_ailleurs"] - h["ap_ailleurs"].reindex(meme).to_numpy(),
                 gain_propre=t["ap_propre"] - h["ap_propre"].reindex(meme).to_numpy())
    d = t.groupby(["terrain", "part", "regle"])[
        ["positifs", "ap_ailleurs", "gain_ap", "perch_ailleurs", "ap_propre", "gain_propre",
         "perch_propre", "ap_meme", "corrigee", "vrai"]].mean()  # fmt: skip
    d["rapport"] = d.pop("corrigee") / d.pop("vrai")
    return d.reset_index()


def formules_du_kit(t: pd.DataFrame) -> pd.DataFrame:
    """Par cas, file et formule : rapport moyen de la fréquence estimée à la vraie, son erreur type,
    l'erreur quadratique relative d'une estimation et la part des estimations nulles."""
    formules = ["protocole", "dernier_lot", "dernier_lot_points"]
    d = t.melt(["terrain", "part", "graine", "regle", "ecoutes", "vrai"], formules,
               var_name="formule", value_name="estimee")  # fmt: skip
    # pour la file au hasard simple, les deux dernières formules sont la même
    d = d[(d["regle"] == "file_kit") | (d["formule"] != "dernier_lot_points")]
    d["rapport"] = d["estimee"] / d["vrai"]
    g = d.groupby(["terrain", "part", "regle", "formule"])["rapport"]
    return pd.DataFrame({
        "repetitions": g.size(), "rapport": g.mean(), "erreur_type": g.std() / np.sqrt(g.size()),
        "erreur": g.agg(lambda v: np.sqrt(((v - 1) ** 2).mean())),
    }).reset_index()  # fmt: skip


def jusqu_au_bout(t: pd.DataFrame) -> pd.DataFrame:
    """Les seules répétitions qui vont au dernier palier de leur cas."""
    fin = t.groupby(["terrain", "part", "graine"])["ecoutes"].transform("max")
    return t[fin == t.groupby(["terrain", "part"])["ecoutes"].transform("max")]


def suivre_par_jeu(suite: pd.DataFrame) -> pd.DataFrame:
    """La suite, selon la publication qui juge : AP chez elle seule (`ap`), puis moyenne des autres
    (`sans`). Pour chacune : écart avec les cent écoutes de la même règle, part des répétitions où
    il est négatif, et écart avec le hasard au même palier."""
    cle, morceaux = ["terrain", "part", "graine", "regle", "ecoutes"], []
    for _, t in jusqu_au_bout(suite).groupby("terrain"):
        chez = t.filter(like="ap_chez_").dropna(axis=1, how="all")
        if not np.allclose(chez.mean(axis=1), t["ap_ailleurs"], atol=1e-6):
            raise SystemExit("l'AP ailleurs n'est pas la moyenne des publications")
        for c in chez:
            morceaux.append(t[cle].assign(juge=c.removeprefix("ap_chez_"), ap=chez[c],
                                          sans=chez.drop(columns=c).mean(axis=1)))  # fmt: skip
    d = pd.concat(morceaux, ignore_index=True)
    base = ["terrain", "part", "graine", "juge"]
    cent = d[d["ecoutes"] == LU].set_index([*base, "regle"])
    hasard = d[d["regle"] == "hasard"].set_index([*base, "ecoutes"])
    for m in ("ap", "sans"):
        avant = cent[m].reindex(pd.MultiIndex.from_frame(d[[*base, "regle"]])).to_numpy()
        h = hasard[m].reindex(pd.MultiIndex.from_frame(d[[*base, "ecoutes"]])).to_numpy()
        d[f"{m}_depuis_100"], d[f"{m}_baisses"] = d[m] - avant, (d[m] < avant).astype(float)
        d[f"{m}_contre_hasard"] = d[m] - h
    g = d.drop(columns="graine").groupby(["terrain", "part", "juge", "regle", "ecoutes"])
    return g.mean().assign(repetitions=g.size()).reset_index()


def suivre(essais: pd.DataFrame, suite: pd.DataFrame) -> pd.DataFrame:
    """Par cas, règle et palier, sur les seules répétitions qui vont au dernier palier du cas : sans
    cela, deux paliers ne portent pas sur les mêmes terrains. `depuis_100` : écart d'AP
    ailleurs avec les cent écoutes de la même règle, et `baisses` la part des répétitions où il est
    négatif. `part_trouvee` : part des exemples du terrain déjà écoutés ; près de 1, il n'en reste
    plus à trouver. Arrête tout si les règles communes aux deux passages n'ont pas les mêmes
    résultats."""
    cle = ["terrain", "part", "graine", "regle", "ecoutes"]
    mesures = ["positifs", "ap_ailleurs", "ap_meme"]
    communs = essais.merge(suite, on=cle, suffixes=("", "_suite"))
    for m in mesures:
        if communs.empty or not np.allclose(communs[m], communs[f"{m}_suite"], atol=1e-6):
            raise SystemExit(f"{m} : la suite et les essais d'origine ne s'accordent pas")
    essais, suite = (x.assign(part_trouvee=x["positifs"] / (x["extraits"] * x["vrai"]))
                     for x in (essais, suite))  # fmt: skip
    debut = essais[essais["regle"].isin(S.SUITE) & essais["terrain"].isin(suite["terrain"])
                   & ~essais["ecoutes"].isin(suite["ecoutes"])]  # fmt: skip
    # sans ESC-50 (`ap_propre`) : mesurée seulement dans la suite, vide avant cent écoutes
    gardees = [*cle, *mesures, "part_trouvee"]
    t = jusqu_au_bout(pd.concat([debut[gardees], suite[[*gardees, "ap_propre"]]]))
    cent = t[t["ecoutes"] == LU].set_index(cle[:-1])["ap_ailleurs"]
    avant = cent.reindex(pd.MultiIndex.from_frame(t[cle[:-1]])).to_numpy()
    t = t.assign(depuis_100=t["ap_ailleurs"] - avant, baisses=t["ap_ailleurs"] < avant)
    g = t.groupby(CLE)
    return g[[*mesures, "part_trouvee", "ap_propre", "depuis_100", "baisses"]].mean().assign(
        repetitions=g.size()).reset_index()  # fmt: skip


def figure(c: pd.DataFrame, chemin: Path) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    encre, gris, grille = "#1F2933", "#52606D", "#E4E7EB"
    couleurs = {0.01: "#f47230", 0.05: "#257de0"}
    marques = {"belize": "o", "coarsesoundnet": "s", "edansa": "^"}
    noms = {"belize": "tirs, Belize", "coarsesoundnet": "pluie, CoarseSoundNet",
            "edansa": "pluie, EDANSA"}  # fmt: skip
    p = c[(c["role"] == "principal") & (c["ecoutes"] == LU)]
    panneaux = [
        ("fois", "Exemples trouvés,\npar rapport au hasard", 1, "fois le hasard"),
        ("gain_ap", "Qualité du modèle ailleurs,\nécart avec le hasard", 0, "écart d'AP"),
        ("frequence", "Fréquence annoncée,\npar rapport à la vraie", 1, "fois la vraie fréquence"),
    ]
    # fréquence corrigée quand elle existe, naïve sinon (marque creuse)
    p = p.assign(frequence=p["rapport"].fillna(p["rapport_naif"]), creux=p["rapport"].isna())
    fig, axes = plt.subplots(1, 3, figsize=(13, 6.6), sharey=True)
    for ax, (col, titre, zero, unite) in zip(axes, panneaux, strict=True):
        for i, r in enumerate(R.REGLES):
            for (part, lieu), v in p[p["regle"] == r].groupby(["part", "terrain"]):
                creux = col == "frequence" and bool(v["creux"].iloc[0])
                bord = couleurs[part]
                ax.scatter(v[col], [i + (0.14 if part == 0.05 else -0.14)], marker=marques[lieu],
                           s=52, facecolor="white" if creux else bord, edgecolor=bord,
                           linewidth=1.4, zorder=3)  # fmt: skip
        ax.axvline(zero, color=gris, linewidth=1.2, zorder=1)
        if col != "gain_ap":
            ax.set_xscale("log")
            bornes = [v for v in (0.5, 1, 2, 5, 10, 20, 50) if v <= 1.15 * p[col].max()]
            ax.set_xticks(bornes, [f"{v:g}".replace(".", ",") for v in bornes])
            ax.minorticks_off()
        else:
            ax.xaxis.set_major_formatter(lambda v, _: f"{v:+.1f}".replace(".", ","))
        ax.set_title(titre, loc="left", fontsize=12, color=encre, fontweight="bold")
        ax.set_xlabel(unite, color=gris)
        ax.grid(axis="x", color=grille, linewidth=0.8)
        ax.set_axisbelow(True)
        ax.tick_params(length=0, colors=gris)
        for s in ax.spines.values():
            s.set_visible(False)
    axes[0].set_yticks(range(len(R.REGLES)), [R.NOMS[r] for r in R.REGLES], color=encre,
                       fontsize=10.5)  # fmt: skip
    axes[0].invert_yaxis()
    poignees = [plt.Line2D([], [], marker=m, color="none", markerfacecolor=gris,
                           markeredgecolor=gris, label=noms[k]) for k, m in marques.items()]
    poignees += [plt.Line2D([], [], marker="o", color="none", markerfacecolor=v,
                            markeredgecolor=v, label=f"cible dans {100 * k:g} % des extraits")
                 for k, v in couleurs.items()]  # fmt: skip
    poignees.append(plt.Line2D([], [], marker="o", color="none", markerfacecolor="white",
                               markeredgecolor=gris, label="aucune correction possible"))
    fig.legend(handles=poignees, loc="lower center", ncol=6, frameon=False, fontsize=9.5,
               labelcolor=encre)  # fmt: skip
    fig.suptitle(f"Après {LU} écoutes", x=0.01, ha="left", fontsize=13, color=encre)
    fig.tight_layout(rect=(0, 0.06, 1, 1))
    fig.savefig(chemin, dpi=150, facecolor="white")
    plt.close(fig)


def main(argv: list[str] | None = None) -> int:
    a = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    a.add_argument("--entree", type=Path, default=S.SORTIE)
    a.add_argument("--sortie", type=Path, default=ICI / "resultats")
    o = a.parse_args(argv)
    o.sortie.mkdir(parents=True, exist_ok=True)
    essais = lire(o.entree / "essais")
    c = par_cas(essais)
    d = conclure(c)
    c.round(4).to_csv(o.sortie / "cas.csv", index=False)
    q = rejouer_frequence(pd.concat([
        pd.read_parquet(o.entree / "frequences" / f"{n}.parquet")
        for n, v in S.TERRAINS.items() if v[2] == "principal"]))  # fmt: skip
    lu = q[q["ecoutes"] == LU].groupby("regle")["juste"].sum()
    d["cas_frequence_rejouee"] = d["regle"].map(lu)  # vide : rien à corriger
    q.round(4).to_csv(o.sortie / "frequence.csv", index=False)
    principaux = [n for n, v in S.TERRAINS.items() if v[2] == "principal"]
    controler(pd.concat([pd.read_csv(o.entree / "controle" / f"{n}_{p:g}_{g:02d}.csv")
                         for n in principaux for p in S.FREQUENCES for g in range(S.REPETITIONS)])
              ).round(4).to_csv(o.sortie / "controle.csv", index=False)  # fmt: skip
    suite = lire(o.entree / "suite", principaux)
    suivre(essais, suite).round(4).to_csv(o.sortie / "suite.csv", index=False)
    suivre_par_jeu(suite).round(4).to_csv(o.sortie / "suite_par_jeu.csv", index=False)
    k = formules_du_kit(pd.concat([pd.read_csv(o.entree / "frequences_kit" / f"{n}_{p:g}.csv")
                                   for n in principaux for p in S.FREQUENCES]))  # fmt: skip
    k.round(4).to_csv(o.sortie / "frequence_kit.csv", index=False)
    k = k[(k["regle"] == "file_kit") & (k["formule"] == "dernier_lot_points")]
    d.loc[d["regle"] == "file_kit", "cas_frequence_rejouee"] = (
        (k["rapport"] - 1).abs() < ECART_FREQUENCE).sum()
    mieux = q.set_index(CLE)["rapport"]  # 1 000 répétitions au lieu de 20, quand elles existent
    ici = mieux.reindex(pd.MultiIndex.from_frame(c[CLE])).to_numpy()
    c["rapport"] = np.where(np.isfinite(ici), ici, c["rapport"])
    k = k.assign(ecoutes=LU).set_index(CLE)["rapport"]  # la formule juste, pas celle du protocole
    ici = k.reindex(pd.MultiIndex.from_frame(c[CLE])).to_numpy()
    c["rapport"] = np.where(np.isfinite(ici), ici, c["rapport"])
    d.round(4).to_csv(o.sortie / "conclusion.csv", index=False)
    figure(c, o.sortie / "ecoute_guidee.png")
    autre = o.entree / "essais_C0.1"
    if autre.exists():
        conclure(par_cas(lire(autre, principaux, 10))).round(4).to_csv(
            o.sortie / "sensibilite.csv", index=False)  # fmt: skip
    print(d.round(3).to_string(index=False))
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
