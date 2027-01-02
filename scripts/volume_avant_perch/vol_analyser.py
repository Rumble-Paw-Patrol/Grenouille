"""Étape 2 : stabilité du seuil, tri, silences signalés, selon la façon de ramener le volume.

    uv run --no-sync python scripts/volume_avant_perch/vol_analyser.py

Règles : PROTOCOLE.md. Lit les sorties de vol_encoder.py et les notes « rien » de l'étude de
robustesse. Écrit sous `<sortie>/` : `scores.parquet`, `stabilite.csv`, `verifications.csv`,
`par_alteration.csv`, `tri.csv`, `par_jeu.csv`, `risque.csv`, `niveau.csv`, `residus.csv`,
`etendues.csv`, `seuils_bas.csv`, `seuils_communs.csv`, `seuils_refaits.csv`, `jumelles.csv`,
`conclusions.csv`, et `figures/volume.png` à côté de ce script.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import vol_encoder as V

for _d in (V.ROOT / "scripts" / "seuils_projets",):
    if str(_d) not in sys.path:
        sys.path.append(str(_d))

import regles  # noqa: E402
import rob_analyser as R  # noqa: E402

E, N = V.E, V.N
CIBLES = ("Gunshot", "Rain", "Kwata")
DECIDENT = ("Gunshot", "Rain")
FAUSSES = 0.05
BAISSE_AP = 0.02
TIRAGES = 10_000
PARTS_REFAITES = (0.05, 0.10, 0.15, 0.20, 0.25)
COMMUNS = tuple(np.arange(2, 7.5, 0.5))


# --- Lecture --------------------------------------------------------------------------------------


def lire_son(fichier: Path) -> tuple[pd.DataFrame, np.ndarray, dict]:
    with np.load(fichier) as z:
        t = pd.DataFrame({k: z[k] for k in ("alteration", "facon", "gain_db")})
        return t, z["z"], json.loads(str(z["mesures"]))


def rassembler(projet: str, sortie: Path, ancien: Path) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(une ligne par son, altération et façon ; contrôles). Les notes « rien » sont celles de
    l'étude de robustesse ; celles refaites ici pour un son sur dix donnent `ecart_rien`."""
    t = pd.read_csv(sortie / projet / "echantillon.csv", index_col="recording_id")
    col = E.COLONNES[projet]
    lignes, controles = [], []
    for i, s in t.iterrows():
        f = sortie / projet / "sons" / f"{i}.npz"
        if not f.exists():
            continue
        g, z, m = lire_son(f)
        g["note"] = z[:, col].max(1)
        with np.load(ancien / projet / "sons" / f"{i}.npz") as a:
            rien = dict(zip(a["noms"], a["z"][:, col].max(1), strict=True))
        refait = g[g["facon"] == "rien"]
        ecart = (refait["note"] - refait["alteration"].map(rien)).abs().max()
        g = pd.concat([g[g["facon"] != "rien"], pd.DataFrame(
            {"alteration": V.ALTERATIONS, "facon": "rien", "gain_db": 0.0,
             "note": [rien[n] for n in V.ALTERATIONS]})])  # fmt: skip
        cles = {"recording_id": i, "jeu": s["jeu"], "source": s["source"], "y": int(s["y"]),
                "point": s["point"]}  # fmt: skip
        lignes.append(g.assign(**cles, efficace_db=m["efficace_db"]))
        controles.append(
            {"projet": projet, "recording_id": i, "ecart_rien": ecart}
            | {k: v for k, v in m.items() if k.startswith("residu_")}
        )
    return pd.concat(lignes, ignore_index=True), pd.DataFrame(controles)


def large(t: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """Par façon : une ligne par son, une colonne par altération, mêmes sons partout."""
    infos = t.drop_duplicates("recording_id").set_index("recording_id").sort_index()
    infos = infos[["jeu", "source", "point", "y", "efficace_db"]]
    return {f: infos.join(g.pivot(index="recording_id", columns="alteration", values="note"))
            for f, g in t.groupby("facon")}  # fmt: skip


# --- Mesures --------------------------------------------------------------------------------------


def seuils_des_autres(w: pd.DataFrame) -> np.ndarray:
    """Seuil de chaque son : 5 % des sons d'origine sans la cible des autres publications."""
    s = np.empty(len(w))
    for source in w["source"].unique():
        autres = w.loc[(w["source"] != source) & (w["y"] == 0), "origine"].to_numpy()
        s[(w["source"] == source).to_numpy()] = regles.seuil_fausses(autres, FAUSSES)
    return s


def par_groupe(valeurs: np.ndarray, groupes: np.ndarray, poids: np.ndarray) -> np.ndarray:
    """Moyenne simple des moyennes pondérées de chaque groupe (jeu × classe), une par tirage."""
    parts = []
    for g in np.unique(groupes):
        i = groupes == g
        parts.append(poids[:, i] @ valeurs[i] / poids[:, i].sum(1))
    return np.mean(parts, axis=0)


def renverses(w: pd.DataFrame, limite: np.ndarray, alteration: str) -> np.ndarray:
    avant, apres = w["origine"].to_numpy() >= limite, w[alteration].to_numpy() >= limite
    return (avant != apres).astype(float)


def renverses_partout(w: pd.DataFrame, alteration: str) -> np.ndarray:
    """La même chose sans choisir un seuil : part, parmi 81 seuils posés du 10e au 90e centile des
    notes d'origine, pour lesquels le son change de côté."""
    limites = np.percentile(w["origine"], np.arange(10, 91))[:, None]
    avant, apres = w["origine"].to_numpy() >= limites, w[alteration].to_numpy() >= limites
    return (avant != apres).mean(0)


def intervalle(tires: np.ndarray) -> dict[str, float]:
    bas, haut = np.nanpercentile(tires, [2.5, 97.5])
    return {"bas": bas, "haut": haut}


def juger(projet: str, t: pd.DataFrame, tirages: int = TIRAGES) -> dict[str, list[dict]]:
    """Les tables d'une cible. Mêmes tirages pour toutes les façons : comparaisons appariées."""
    vues = large(t)
    w0 = vues["rien"]
    y, jeux = w0["y"].to_numpy(), sorted(w0["jeu"].unique())
    groupes = (w0["jeu"] + "|" + w0["y"].astype(str)).to_numpy()
    poids = regles.poids_tirage(w0["point"].to_numpy(), w0.index.to_numpy(), groupes, tirages,
                                np.random.default_rng(E.GRAINE))  # fmt: skip
    un = np.ones((1, len(w0)))
    out: dict[str, list[dict]] = {
        k: [] for k in ("stabilite", "verifications", "par_alteration", "tri", "par_jeu")
    }
    ref: dict[str, tuple] = {}
    ref_verif: dict[str, tuple] = {}
    for f in N.FACONS:
        w = vues[f]
        limite = seuils_des_autres(w)
        change = {a: renverses(w, limite, a) for a in V.ALTERATIONS[1:]}
        moyen = np.mean(list(change.values()), axis=0)
        part, tires = par_groupe(moyen, groupes, un)[0], par_groupe(moyen, groupes, poids)
        origine = w["origine"].to_numpy()
        aps = {j: [R.ap(y[i], origine[i], p[:, i]) for p in (un, poids)]
               for j in jeux for i in [(w0["jeu"] == j).to_numpy()]}  # fmt: skip
        ap = float(np.mean([a[0][0] for a in aps.values()]))
        ap_tires = np.mean([a[1] for a in aps.values()], axis=0)
        ref.setdefault("rien", (part, tires, ap, ap_tires))
        d, da = tires - ref["rien"][1], ap_tires - ref["rien"][3]
        cle = {"projet": projet, "facon": f, "sons": len(w)}
        out["stabilite"].append(
            cle
            | {"part": part, **intervalle(tires), "ecart": part - ref["rien"][0]}
            | {f"ecart_{k}": v for k, v in intervalle(d).items()}
            | {"p": np.nan if f == "rien" else R.p_bilaterale(d)}
        )
        out["tri"].append(
            cle
            | {"ap": ap, **intervalle(ap_tires), "ecart": ap - ref["rien"][2]}
            | {f"ecart_{k}": v for k, v in intervalle(da).items()}
            | {f"ap_{j}": a[0][0] for j, a in aps.items()}
        )
        saturations = [a for a in change if a.startswith("saturation")]
        partout = {a: renverses_partout(w, a) for a in change}
        for nom, v in (
            ("saturations seules", [change[a] for a in saturations]),
            ("tous les seuils", list(partout.values())),
            ("tous les seuils, saturations seules", [partout[a] for a in saturations]),
        ):
            v = np.mean(v, axis=0)
            x, tx = par_groupe(v, groupes, un)[0], par_groupe(v, groupes, poids)
            x0, tx0 = ref_verif.setdefault(nom, (x, tx))
            ecart = {f"ecart_{k}": e for k, e in intervalle(tx - tx0).items()}
            out["verifications"].append(cle | {"mesure": nom, "part": x, "ecart": x - x0} | ecart)
        avant = origine >= limite
        for a, c in change.items():
            apres = w[a].to_numpy() >= limite
            ligne = cle | {"alteration": a, "part": par_groupe(c, groupes, un)[0]}
            for k, nom in ((1, "cible"), (0, "sans")):
                ligne |= {f"signales_{nom}": int(avant[y == k].sum()),
                          f"perdus_{nom}": int((avant & ~apres)[y == k].sum()),
                          f"gagnes_{nom}": int((~avant & apres)[y == k].sum())}  # fmt: skip
            i = np.array([R.ap(y[g], w[a].to_numpy()[g], un[:, g])[0]
                          for j in jeux for g in [(w0["jeu"] == j).to_numpy()]])  # fmt: skip
            out["par_alteration"].append(ligne | {"ap": i.mean()})
        for j in jeux:
            i = (w0["jeu"] == j).to_numpy()
            out["par_jeu"].append(
                cle | {"jeu": j, "seuil": limite[i][0], "ap": aps[j][0][0],
                       "rappel": avant[i & (y == 1)].mean(),
                       "fausses": avant[i & (y == 0)].mean()}
            )  # fmt: skip
    s = [x for x in out["stabilite"] if x["facon"] != "rien"]
    for x, p in zip(s, R.holm(np.array([x["p"] for x in s])), strict=True):
        x["p_holm"] = p
    return out


def lien_niveau(t: pd.DataFrame) -> list[dict]:
    """Pluie : la note garde-t-elle le niveau du son ? Spearman parmi les sons de pluie, et AP du
    niveau seul, par jeu puis en moyenne."""
    lignes = []
    for f, w in large(t).items():
        for j, g in w.groupby("jeu"):
            p = g[g["y"] == 1]
            lignes.append({
                "facon": f, "jeu": j, "n": len(p),
                "spearman": p["origine"].corr(p["efficace_db"], method="spearman"),
                "ap_note": R.ap(g["y"].to_numpy(), g["origine"].to_numpy(), np.ones(len(g)))[0],
                "ap_niveau_seul": R.ap(
                    g["y"].to_numpy(), g["efficace_db"].to_numpy(), np.ones(len(g)))[0],
            })  # fmt: skip
    return lignes


def seuils_globaux(t: pd.DataFrame, part: float = FAUSSES) -> dict[str, float]:
    """Par façon, seuil réglé sur les sons d'origine sans la cible de tous les jeux."""
    o = t[(t["alteration"] == "origine") & (t["y"] == 0)]
    return {f: regles.seuil_fausses(g["note"].to_numpy(), part) for f, g in o.groupby("facon")}


def etendues(projet: str, t: pd.DataFrame) -> list[dict]:
    """Écart entre le jeu le plus haut et le plus bas : notes d'origine médianes des sons avec la
    cible, 95e centile des sons sans. C'est ce qui empêche un seuil de passer d'un jeu à l'autre."""
    lignes = []
    for f, w in large(t).items():
        r = pd.DataFrame([R.reperes(g["y"].to_numpy(), g["origine"].to_numpy())
                          for _, g in w.groupby("jeu")])  # fmt: skip
        lignes.append({"projet": projet, "facon": f} | (r.max() - r.min()).to_dict())
    return lignes


def lire_fonds(sortie: Path, lot: str) -> pd.DataFrame:
    parts = []
    for f in sorted((sortie / lot / "sons").glob("*.npz")):
        g, z, m = lire_son(f)
        for p in CIBLES:
            g[p] = z[:, E.COLONNES[p]].max(1)
        parts.append(g.assign(id=f.stem, efficace_db=m["efficace_db"], crete_db=m["crete_db"]))
    return pd.concat(parts, ignore_index=True)


def risque(projet: str, seuils: dict, fonds: pd.DataFrame, silences: pd.DataFrame,
           tirages: int = TIRAGES) -> list[dict]:  # fmt: skip
    """Part des fonds de nos sites et des silences fabriqués qui passent le seuil. Une note n'est
    pas une présence : personne n'a écouté ces fonds pour cette cible."""
    dessus = {f: (g.set_index("id")[projet].sort_index() >= seuils[f]).to_numpy()
              for f, g in fonds.groupby("facon")}  # fmt: skip
    u = fonds[fonds["facon"] == "rien"].set_index("id").sort_index()
    noms, code = np.unique(u["bloc"].to_numpy().astype(str), return_inverse=True)
    rng = np.random.default_rng(E.GRAINE)
    poids = rng.multinomial(len(noms), np.full(len(noms), 1 / len(noms)), size=tirages)[:, code]
    faible = (u["efficace_db"] <= u["efficace_db"].quantile(0.25)).to_numpy()
    calme = silences[silences["facon"] == "rien"].set_index("id")[projet]
    lignes = []
    for f in N.FACONS:
        s = silences[silences["facon"] == f]
        vus = s[projet] >= seuils[f]
        d = poids @ (dessus[f].astype(float) - dessus["rien"]) / poids.sum(1)
        g = fonds[fonds["facon"] == f]
        lignes.append({
            "projet": projet, "facon": f, "seuil": seuils[f], "fonds": len(u),
            "fonds_signales": int(dessus[f].sum()), "part": dessus[f].mean(),
            "ecart": dessus[f].mean() - dessus["rien"].mean(),
            **{f"ecart_{k}": v for k, v in intervalle(d).items()},
            "nouveaux": int((dessus[f] & ~dessus["rien"]).sum()),
            "quart_faible_signales": int(dessus[f][faible].sum()),
            "quart_faible": int(faible.sum()),
            "gain_median_db": g["gain_db"].median(), "gain_max_db": g["gain_db"].max(),
            "silences": len(s), "silences_signales": int(vus.sum()),
            **{f"silences_{k}": int(vus[s["id"].str.startswith(k)].sum())
               for k in ("mini2", "audiomoth", "arrondi")},
            "silence_note_max": s[projet].max(),
            "silence_hausse_max": (s.set_index("id")[projet] - calme).max(),  # son par son
        })  # fmt: skip
    return lignes


def seuils_bas(projet: str, ancien: Path, fonds: pd.DataFrame, silences: pd.DataFrame,
               tirages: int = TIRAGES) -> list[dict]:  # fmt: skip
    """Le même risque au plus bas des seuils de l'étude de robustesse, réglés sur bien plus de
    fenêtres sans la cible ; le même seuil pour toutes les façons."""
    seuil = pd.read_csv(ancien / projet / "seuils.csv")["perch"].min()
    return seuils_communs(projet, fonds, silences, tirages, (seuil,))


def risque_r3(projet: str, seuils: dict, fonds: pd.DataFrame, silences: pd.DataFrame,
              tirages: int, **cles) -> list[dict]:  # fmt: skip
    """`risque`, avec la règle R3 appliquée à ces seuils, pour information."""
    d = risque(projet, seuils, fonds, silences, tirages)
    avant = d[0]["silences_signales"]
    return [cles | x | {"r3": x["silences_signales"] > avant or x["ecart_bas"] > 0} for x in d]


def seuils_communs(projet: str, fonds: pd.DataFrame, silences: pd.DataFrame,
                   tirages: int = TIRAGES, valeurs=COMMUNS) -> list[dict]:  # fmt: skip
    """Un seuil gardé tel quel d'une façon à l'autre : ce que le volume ramené fait aux notes."""
    lignes = []
    for c in valeurs:
        lignes += risque_r3(projet, dict.fromkeys(N.FACONS, c), fonds, silences, tirages)
    return lignes


def seuils_refaits(projet: str, t: pd.DataFrame, fonds: pd.DataFrame, silences: pd.DataFrame,
                   tirages: int = TIRAGES) -> list[dict]:  # fmt: skip
    """Le seuil refait pour chaque façon, comme dans l'étude, mais avec d'autres parts de sons sans
    la cible laissés passer, et en écartant chaque jeu public à son tour."""
    lignes = []
    for sans in ("aucun", *sorted(t["jeu"].unique())):
        g = t[t["jeu"] != sans]
        for part in PARTS_REFAITES:
            lignes += risque_r3(projet, seuils_globaux(g, part), fonds, silences, tirages,
                                jeu_ecarte=sans, laisses_passer=part)  # fmt: skip
    return lignes


def jumelles(projet: str, t: pd.DataFrame, sortie: Path, ancien: Path) -> list[dict]:
    """Niveau −12 dB et écrêtages, encodés à part pour la crête avec et sans plafond : sons qui
    changent de côté, et plus grand écart de note avec la version que chacun doit redonner."""
    vues, notes = large(t), []
    for i in vues["rien"].index:
        g, z, _ = lire_son(sortie / projet / "jumelles" / f"{i}.npz")
        notes.append(g.assign(recording_id=i, note=z[:, E.COLONNES[projet]].max(1)))
        with np.load(ancien / projet / "sons" / f"{i}.npz") as a:
            rien = dict(zip(a["noms"], a["z"][:, E.COLONNES[projet]].max(1), strict=True))
        notes.append(pd.DataFrame({"alteration": list(V.JUMELLES), "facon": "rien",
                                   "recording_id": i, "gain_db": 0.0,
                                   "note": [rien[n] for n in V.JUMELLES]}))  # fmt: skip
    n = pd.concat(notes)
    lignes = []
    for f in ("rien", *V.FACONS_JUMELLES):
        p = n[n["facon"] == f].pivot(index="recording_id", columns="alteration", values="note")
        w = vues[f].join(p)
        limite = seuils_des_autres(w)
        groupes = (w["jeu"] + "|" + w["y"].astype(str)).to_numpy()
        avant = (w["origine"] >= limite).to_numpy()
        for a, modele in V.JUMELLES.items():
            c = renverses(w, limite, a)
            ecart = (w[a] - w[modele]).abs()
            cible = avant & (w["y"] == 1).to_numpy()
            lignes.append({
                "projet": projet, "facon": f, "alteration": a, "sons": len(w),
                "part": par_groupe(c, groupes, np.ones((1, len(w))))[0],
                "signales_cible": int(cible.sum()), "perdus_cible": int(c[cible].sum()),
                "ecart_median": ecart.median(), "ecart_max": ecart.max(),
                "plafonnes": int(np.isclose(
                    n.loc[(n["facon"] == f) & (n["alteration"] == a), "gain_db"],
                    20 * np.log10(N.GAIN_MAX)).sum()),
            })  # fmt: skip
    return lignes


def conclure(stabilite: pd.DataFrame, tri: pd.DataFrame, risques: pd.DataFrame) -> pd.DataFrame:
    """Les règles R1, R2, R3 du protocole."""
    cles = ["projet", "facon"]
    s, a, r = (t.set_index(cles) for t in (stabilite, tri, risques))
    rien = r.xs("rien", level="facon")["silences_signales"]
    c = pd.DataFrame(index=s.index)
    c["r1_plus_stable"] = (s["ecart"] < 0) & (s["p_holm"] < 0.05)
    c["r2_tri_abime"] = (a["ecart"] < -BAISSE_AP) | (a["ecart_haut"] < 0)
    avant = pd.Series(rien.reindex(r.index.get_level_values("projet")).to_numpy(), index=r.index)
    c["r3_silence_dangereux"] = (r["silences_signales"] > avant) | (r["ecart_bas"] > 0)
    c["conseillee"] = c["r1_plus_stable"] & ~c["r2_tri_abime"] & ~c["r3_silence_dangereux"]
    c = c.reset_index()
    return c[c["facon"] != "rien"].reset_index(drop=True)


# --- Figure ---------------------------------------------------------------------------------------

LIBELLES = {"rien": "rien (aujourd'hui)", "crete": "crête (auteurs)",
            "crete_20dB": "crête, 20 dB au plus", "efficace": "valeur efficace",
            "fond": "niveau du fond"}  # fmt: skip
TITRES = {"Gunshot": "Coups de feu", "Rain": "Pluie", "Kwata": "Atèles"}


def figure(stabilite: pd.DataFrame, tri: pd.DataFrame, risques: pd.DataFrame, chemin: Path):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, axes = plt.subplots(3, 3, figsize=(12, 8), sharey=True, sharex="row")
    places = {f: len(N.FACONS) - i for i, f in enumerate(N.FACONS)}
    for c, p in enumerate(CIBLES):
        panneaux = (
            (stabilite, "part", 100, "sons qui changent de côté du seuil (%)"),
            (tri, "ecart", 1, "changement de précision moyenne (AP)"),
            (risques, "part", 100, "fonds de nos sites signalés (%)"),
        )
        for k, (t, col, fois, titre) in enumerate(panneaux):
            g, ax = t[t["projet"] == p], axes[k, c]
            h = g["facon"].map(places)
            couleur = ["#52514e" if f == "rien" else "#2a78d6" for f in g["facon"]]
            bornes = ("ecart_bas", "ecart_haut") if col == "ecart" else ("bas", "haut")
            if bornes[0] in g:
                ax.hlines(h, *(fois * g[b] for b in bornes), color=couleur, lw=2)
            ax.scatter(fois * g[col], h, color=couleur, s=32, zorder=3)
            ax.axvline(fois * g.loc[g["facon"] == "rien", col].iloc[0], color="#52514e", lw=0.8,
                       ls=":")  # fmt: skip
            ax.set_yticks(list(places.values()), [LIBELLES[f] for f in places])
            ax.set_xlabel(titre)
            ax.grid(axis="x", color="#e1e0d9", lw=0.8)
            ax.tick_params(length=0)
            for cote in ("top", "right", "left"):
                ax.spines[cote].set_visible(False)
        axes[0, c].set_title(TITRES[p])
        axes[0, c].set_xlim(left=0)
        axes[2, c].set_xlim(-0.1, 3)
    fig.tight_layout()
    chemin.parent.mkdir(exist_ok=True)
    fig.savefig(chemin, dpi=130)
    plt.close(fig)


def main(argv: list[str] | None = None) -> int:
    a = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    a.add_argument("--sortie", type=Path, default=V.SORTIE)
    a.add_argument("--tirages", type=int, default=TIRAGES)
    a.add_argument("--figure", type=Path, default=Path(__file__).with_name("figures"))
    o = a.parse_args(argv)
    for flux in (sys.stdout, sys.stderr):
        flux.reconfigure(encoding="utf-8", errors="replace")
    fonds = lire_fonds(o.sortie, "fonds")
    liste = pd.read_csv(o.sortie / "fonds" / "echantillon.csv", dtype={"id": str})
    fonds = fonds.merge(liste[["id", "bloc", "role"]], on="id", validate="many_to_one")
    silences = lire_fonds(o.sortie, "silences")
    tables: dict[str, list] = {}
    tous, controles = [], []
    for p in CIBLES:
        t, c = rassembler(p, o.sortie, E.SORTIE)
        tous.append(t.assign(projet=p))
        controles.append(c)
        for k, v in juger(p, t, o.tirages).items():
            tables.setdefault(k, []).extend(v)
        tables.setdefault("risque", []).extend(
            risque(p, seuils_globaux(t), fonds, silences, o.tirages))  # fmt: skip
        tables.setdefault("etendues", []).extend(etendues(p, t))
        tables.setdefault("seuils_bas", []).extend(
            seuils_bas(p, E.SORTIE, fonds, silences, o.tirages))  # fmt: skip
        tables.setdefault("seuils_communs", []).extend(
            seuils_communs(p, fonds, silences, o.tirages))  # fmt: skip
        tables.setdefault("seuils_refaits", []).extend(
            seuils_refaits(p, t, fonds, silences, o.tirages))  # fmt: skip
        tables.setdefault("jumelles", []).extend(jumelles(p, t, o.sortie, E.SORTIE))
        if p == "Rain":
            tables["niveau"] = lien_niveau(t)
    pd.concat(tous).to_parquet(o.sortie / "scores.parquet", index=False)
    pd.concat(controles).to_csv(o.sortie / "residus.csv", index=False)
    d = {k: pd.DataFrame(v) for k, v in tables.items()}
    d["conclusions"] = conclure(d["stabilite"], d["tri"], d["risque"])
    for k, v in d.items():
        v.to_csv(o.sortie / f"{k}.csv", index=False)
    figure(d["stabilite"], d["tri"], d["risque"], o.figure / "volume.png")
    with pd.option_context("display.width", 200, "display.max_columns", 40):
        for k in (
            "stabilite",
            "verifications",
            "tri",
            "risque",
            "etendues",
            "seuils_bas",
            "jumelles",
            "conclusions",
        ):
            print(k, d[k].round(3).to_string(index=False), sep="\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
