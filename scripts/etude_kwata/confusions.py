"""Volet 3 : avec quel primate le kwata se confond, 3 s contre 5 s, et les classes Ateles des
modèles. Le score d'un son est le maximum de ses fenêtres ; il ne se compare qu'à l'intérieur
d'un jeu (un modèle par jeu tenu à l'écart).

Partie A : les trois stocks du détecteur (sons de la base, toutes leurs fenêtres).
Partie B : base et M4A, six instants au plus par son (`encoder.py`), donc même effort pour un son
de 5 s et un son de 44 min.

La mesure par genre est l'AUC (chance qu'un son d'Ateles dépasse un son de ce genre ; hasard :
0,5) et non l'AP, qui changerait avec le nombre de sons de chaque genre.

    uv run --no-sync python scripts/etude_kwata/confusions.py instants
    uv run --no-sync python scripts/etude_kwata/confusions.py especes     (relit `instants`)
    uv run --no-sync python scripts/etude_kwata/confusions.py stocks      (reprise par stock)
"""

from __future__ import annotations

import sys

import numpy as np
import pandas as pd
from commun import (
    ATELES,
    GRAINE,
    SORTIE,
    ap,
    auc,
    charger_stock,
    fenetres_perch,
    fmt,
    intervalle,
    logistique,
    tirages_groupes,
)

JEUX = ("inaturalist", "tierstimmenarchiv")  # les deux seuls qui ont positifs et négatifs
STOCKS = {
    "Perch 2.0 (5 s)": "perch_v2-bacpipe1.3.5",
    "BirdNET 3.0.1 (3 s)": "birdnet_v3_0-3.0.1",
    "BirdNET 2.4 (3 s)": "birdnet-bacpipe1.3.5",
}
NEG_MAX = 20  # fenêtres apprises par son négatif de la partie A


def plis(w: pd.DataFrame, tenu: str) -> list[tuple[np.ndarray, np.ndarray]]:
    """(apprentissage, test) : `jeu` : chaque jeu de JEUX prédit par les autres ; `auteur` :
    cinq plis d'auteurs d'iNaturalist, et de bandes au Tierstimmenarchiv (un seul auteur y a
    presque tout enregistré), le reste toujours à l'apprentissage."""
    from sklearn.model_selection import StratifiedGroupKFold

    jeu = w["jeu"].to_numpy()
    if tenu == "jeu":
        return [(np.flatnonzero(jeu != j), np.flatnonzero(jeu == j)) for j in JEUX]
    out = []
    for j, unite in zip(JEUX, ("auteur", "groupe"), strict=True):
        ici = np.flatnonzero(jeu == j)
        g = w[unite].to_numpy()[ici]
        decoupe = StratifiedGroupKFold(5, shuffle=True, random_state=0)
        for _, b in decoupe.split(ici, w["y"].to_numpy()[ici], g):
            test = ici[b]
            out.append((np.setdiff1d(np.arange(len(w)), test), test))
    return out


def scorer(w: pd.DataFrame, X: np.ndarray, tenu: str) -> np.ndarray:
    """Scores hors pli, en logit de la logistique, centrés sur les négatives d'apprentissage de
    chaque pli : les plis d'un même jeu deviennent à peu près comparables."""
    s = np.full(len(w), np.nan)
    for a, b in plis(w, tenu):
        a = a[w["appris"].to_numpy()[a]]
        poids = 1 / w.iloc[a].groupby("fid")["fid"].transform("size")
        m, _ = logistique(X[a], w["y"].to_numpy()[a], w["groupe"].to_numpy()[a], poids)
        fond = m.decision_function(X[a][w["y"].to_numpy()[a] == 0])
        s[b] = (m.decision_function(X[b]) - fond.mean()) / fond.std()
    return s


def par_son(w: pd.DataFrame, colonnes: list[str]) -> pd.DataFrame:
    garde = {"jeu": "first", "genre": "first", "espece": "first", "groupe": "first",
             "auteur": "first", "y": "max"}  # fmt: skip
    return w.groupby("fid").agg({**garde, **dict.fromkeys(colonnes, "max")}).reset_index()


def tableau_genres(f: pd.DataFrame, colonnes: list[str], jeux=JEUX) -> pd.DataFrame:
    """AUC d'Ateles contre chaque genre, et AP contre tous, jeu par jeu."""
    lignes = []
    for j in jeux:
        g = f[f["jeu"] == j]
        for genre in ["tous", *sorted(set(g.loc[g["y"] == 0, "genre"]))]:
            h = g if genre == "tous" else g[(g["y"] == 1) | (g["genre"] == genre)]
            n = int((h["y"] == 0).sum())
            for c in colonnes:
                y, s, gr = h["y"].to_numpy(), h[c].to_numpy(), h["groupe"].to_numpy()
                lo, hi = intervalle(auc, y, s, gr)
                ligne = (j, genre, n, h.loc[h["y"] == 0, "groupe"].nunique(), c, auc(y, s), lo, hi)
                extra = (np.nan,) * 3
                if genre == "tous":
                    extra = (ap(y, s), *intervalle(ap, y, s, gr))
                lignes.append(ligne + extra)
    return pd.DataFrame(lignes, columns=["jeu", "genre", "n_neg", "points_neg", "score", "auc",
                        "bas", "haut", "ap", "ap_bas", "ap_haut"])  # fmt: skip


def ecart(f: pd.DataFrame, a: str, b: str, n: int = 2000) -> list[str]:
    """AP(a) − AP(b) par jeu, sur les mêmes sons, et sa moyenne sur les deux jeux ; intervalle à
    95 % par tirage avec remise des points de chaque jeu."""
    d, est = [], []
    for k, j in enumerate(JEUX):
        g = f[f["jeu"] == j]
        y, sa, sb = (g[c].to_numpy() for c in ("y", a, b))
        est.append(ap(y, sa) - ap(y, sb))
        tirs = tirages_groupes(g["groupe"].to_numpy(), n, np.random.default_rng(GRAINE + k))
        d.append(np.array([ap(y[i], sa[i]) - ap(y[i], sb[i]) for i in tirs]))
    est.append(np.mean(est))
    d.append((d[0] + d[1]) / 2)
    return [f"{fmt(e, 3)} [{fmt(np.nanquantile(v, 0.025), 3)} ; {fmt(np.nanquantile(v, 0.975), 3)}]"
            for e, v in zip(est, d, strict=True)]  # fmt: skip


def ecart_genres(
    f: pd.DataFrame, jeu: str, a: str, b: str, score: str, n: int = 2000
) -> tuple[float, float, float]:
    """AUC contre le genre `a` moins AUC contre `b`, mêmes positifs et même modèle (donc un seul
    jeu), avec son intervalle à 95 % par tirage avec remise des points. Négatif : `a` est plus
    confondu que `b`."""
    g = f[(f["jeu"] == jeu) & ((f["y"] == 1) | f["genre"].isin([a, b]))]
    y, s, genre = g["y"].to_numpy(), g[score].to_numpy(), g["genre"].to_numpy()

    def d(i):
        ia, ib = (i[(y[i] == 1) | (genre[i] == x)] for x in (a, b))
        return auc(y[ia], s[ia]) - auc(y[ib], s[ib])

    tirs = tirages_groupes(g["groupe"].to_numpy(), n, np.random.default_rng(GRAINE))
    v = [d(i) for i in tirs]
    return d(np.arange(len(g))), float(np.nanquantile(v, 0.025)), float(np.nanquantile(v, 0.975))


def partie_a(t: pd.DataFrame) -> None:
    infos = t.set_index("fid")
    for nom, stock in STOCKS.items():
        fichier = SORTIE / f"confusions_{stock}.csv"
        if fichier.exists():
            continue
        data, X = charger_stock(stock)
        w = pd.DataFrame({"fid": data["recording_id"]})
        for c in ("jeu", "genre", "espece", "auteur", "groupe", "y_corrige"):
            w[c] = w["fid"].map(infos[c])
        garde = w["y_corrige"].notna().to_numpy()
        w, X = w[garde].reset_index(drop=True), X[garde]
        w["y"] = w["y_corrige"].astype(int)
        h = pd.Series(np.random.default_rng(GRAINE).random(len(w)))
        w["appris"] = (w["y"] == 1) | (h.groupby(w["fid"]).rank() <= NEG_MAX)
        w[nom] = scorer(w, X, "jeu")
        r = tableau_genres(par_son(w, [nom]), [nom])
        print(r.round(2).to_string(), flush=True)
        r.to_csv(fichier, index=False)


def charger_instants(t: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, np.ndarray]]:
    """Fenêtres aux six instants, et embeddings de chaque encodeur × durée."""
    w5, X5 = fenetres_perch(t)
    place = {
        (f, round(o, 2)): i for i, (f, o) in enumerate(zip(w5["fid"], w5["offset_s"], strict=True))
    }
    lignes, E = (
        [],
        {k: [] for k in ("Perch 5 s", "Perch 3 s", "BirdNET 3.0 5 s", "BirdNET 3.0 3 s")},
    )
    for fid in w5["fid"].unique():
        zp = np.load(SORTIE / "encodage_perch" / f"{fid}.npz")
        fb = SORTIE / "encodage_birdnet" / f"{fid}.npz"
        zb = np.load(fb)
        for k, o in enumerate(zp["instants"]):
            i = place.get((fid, round(float(o), 2)))
            if i is None:
                continue
            E["Perch 5 s"].append(X5[i])
            E["Perch 3 s"].append(zp["e3"][k])
            E["BirdNET 3.0 5 s"].append(zb["e5"][k])
            E["BirdNET 3.0 3 s"].append(zb["e3"][k])
            lp, pb = zp["l3"][k], zb["p5"][k]
            lignes.append({**w5.loc[i].to_dict(), "perch3_max": lp.max(), "perch3_pan": lp[0],
                           "bn5_max": pb.max(), "bn5_pan": pb[3],
                           "bn3_max": zb["p3"][k].max(), "bn3_pan": zb["p3"][k][3],
                           **{f"bn_{j}": v for j, v in enumerate(pb)}})  # fmt: skip
    w = pd.DataFrame(lignes)
    w["sans_paniscus"] = w[ATELES[1:]].max(axis=1)
    return w.assign(appris=True), {k: np.array(v, np.float32) for k, v in E.items()}


def partie_b(t: pd.DataFrame) -> None:
    w, E = charger_instants(t)
    print(f"\n== Partie B : {w['fid'].nunique()} sons, {len(w)} instants")
    bn = {0: "belzebuth", 1: "chamek", 2: "geoffroyi", 3: "paniscus"}
    print("contrôle des classes BirdNET : espèce du son × classe la plus haute")
    pos = w[w["y"] == 1].groupby("fid").agg({"espece": "first", **{f"bn_{j}": "max" for j in bn}})
    haute = pos[[f"bn_{j}" for j in bn]].to_numpy().argmax(1)
    print(pd.crosstab(pos["espece"].str.split().str[1], haute).rename(columns=bn))
    print("contrôle des classes Perch : espèce du son × classe la plus haute")
    pp = w[w["y"] == 1].groupby("fid").agg({"espece": "first", **dict.fromkeys(ATELES, "max")})
    print(
        pd.crosstab(pp["espece"].str.split().str[1], pp[ATELES].idxmax(axis=1).str.split().str[1])
    )

    for nom, X in E.items():
        for tenu in ("jeu", "auteur"):
            w[f"{nom} | {tenu}"] = scorer(w, X, tenu)
    sans = {"logit": "Perch sans entraînement, max des 6 Ateles",
            "paniscus": "Perch sans entraînement, A. paniscus seul",
            "sans_paniscus": "Perch sans entraînement, 5 autres Ateles",
            "perch3_max": "Perch 3 s sans entraînement, max des 6",
            "bn3_max": "BirdNET 3 s sans entraînement, max des 4",
            "bn5_max": "BirdNET 5 s sans entraînement, max des 4",
            "bn3_pan": "BirdNET 3 s sans entraînement, A. paniscus seul"}  # fmt: skip
    colonnes = [f"{n} | {k}" for k in ("jeu", "auteur") for n in E] + list(sans)
    f = par_son(w, colonnes).rename(columns=sans)
    f.to_parquet(SORTIE / "scores_instants.parquet")
    noms = [sans.get(c, c) for c in colonnes]
    r = tableau_genres(f, noms)
    r.to_csv(SORTIE / "confusions_instants.csv", index=False)
    print(r[r["genre"] == "tous"].drop(columns=["genre"]).round(2).to_string())
    print(r[r["genre"] != "tous"].pivot_table(index=["score"], columns=["jeu", "genre"],
          values="auc", sort=False).round(2).to_string())  # fmt: skip
    print("\nécarts d'AP (iNaturalist ; Tierstimmenarchiv ; moyenne)")
    for a, b in [("Perch 5 s | jeu", "Perch 3 s | jeu"),
                 ("BirdNET 3.0 5 s | jeu", "BirdNET 3.0 3 s | jeu"),
                 ("Perch 5 s | jeu", "BirdNET 3.0 3 s | jeu"),
                 ("Perch 5 s | jeu", "BirdNET 3.0 5 s | jeu"),
                 ("Perch 5 s | auteur", "Perch 5 s | jeu"),
                 ("BirdNET 3.0 3 s | auteur", "BirdNET 3.0 3 s | jeu"),
                 (sans["logit"], sans["paniscus"]), (sans["logit"], sans["sans_paniscus"]),
                 (sans["logit"], "Perch 5 s | jeu"), (sans["logit"], "Perch 5 s | auteur"),
                 (sans["logit"], sans["bn3_max"])]:  # fmt: skip
        print(f"{a} − {b} :", " ; ".join(ecart(f, a, b)))


def especes(t: pd.DataFrame) -> None:
    """Chaque espèce d'Ateles d'iNaturalist contre tous les négatifs d'iNaturalist, et ce que
    valent deux témoins qui n'écoutent rien : le format du fichier et sa durée."""
    f = pd.read_parquet(SORTIE / "scores_instants.parquet").merge(
        t[["fid", "lot", "duree_s"]], on="fid"
    )
    for j in JEUX:
        g = f[f["jeu"] == j]
        y = g["y"].to_numpy()
        m4a, court = (g["lot"] == "m4a").to_numpy(float), -g["duree_s"].to_numpy()
        print(f"{j} : {int(y.sum())} positifs, {int((y == 0).sum())} négatifs, AP d'un score "
              f"constant {fmt(y.mean())} ; témoin « M4A » {fmt(ap(y, m4a))} ; témoin « court » "
              f"{fmt(ap(y, court))} (AUC {fmt(auc(y, court))})")  # fmt: skip
    print("\nécart d'AUC entre deux genres (négatif : le premier est plus confondu)")
    for j, a, b in [("inaturalist", "Alouatta", "Sapajus"), ("inaturalist", "Alouatta", "Saimiri"),
                    ("inaturalist", "Sapajus", "Saimiri"),
                    ("tierstimmenarchiv", "Cebus", "Saimiri"),
                    ("tierstimmenarchiv", "Pithecia", "Saimiri")]:  # fmt: skip
        for c in ("Perch 5 s | jeu", "BirdNET 3.0 3 s | jeu"):
            e, lo, hi = ecart_genres(f, j, a, b, c)
            print(f"{j}, {a} − {b}, {c} : {fmt(e)} [{fmt(lo)} ; {fmt(hi)}]")
    print("\nA. paniscus de terrain seuls contre chaque genre")
    pan = f[(f["y"] == 0) | f["espece"].str.startswith("Ateles paniscus")]
    for c in ("Perch sans entraînement, A. paniscus seul",
              "BirdNET 3 s sans entraînement, A. paniscus seul"):  # fmt: skip
        r = tableau_genres(pan[pan["jeu"] == "inaturalist"], [c], ("inaturalist",))
        print(r.drop(columns=["ap", "ap_bas", "ap_haut"]).round(2).to_string())

    g = f[f["jeu"] == "inaturalist"]
    lignes = []
    for c in [c for c in f.columns if "|" in c or "sans entraînement" in c]:
        ligne = {"score": c}
        for e in ("Ateles paniscus", "Ateles geoffroyi", "Ateles chamek"):
            h = g[(g["y"] == 0) | g["espece"].str.startswith(e)]
            y, s = h["y"].to_numpy(), h[c].to_numpy()
            lo, hi = intervalle(auc, y, s, h["groupe"].to_numpy())
            n = f"{e[7:]} ({int(y.sum())} sons, {h.loc[h.y == 1, 'auteur'].nunique()} auteurs)"
            ligne[n] = f"{fmt(auc(y, s))} [{fmt(lo)} ; {fmt(hi)}]"
        lignes.append(ligne)
    r = pd.DataFrame(lignes)
    r.to_csv(SORTIE / "especes.csv", index=False)
    print(r.to_string())


def part_contenue(cri_s: float, fenetre_s: float, pas_s: float) -> float:
    """Chance qu'un cri placé au hasard tienne entier dans au moins une fenêtre de la grille."""
    return float(np.clip((fenetre_s - cri_s) / pas_s, 0, 1))


def main(quoi: str) -> None:
    for d in (0.4, 1.0, 1.5, 2.0, 2.5, 3.0, 3.5):
        print(f"cri de {d} s : entier dans une fenêtre, 3 s au pas de 1,5 : "
              f"{part_contenue(d, 3, 1.5):.0%} ; 5 s au pas de 2,5 : {part_contenue(d, 5, 2.5):.0%}"
              f" ; part de la fenêtre occupée {d / 3:.0%} et {d / 5:.0%}")  # fmt: skip
    t = pd.read_csv(SORTIE / "fichiers.csv", low_memory=False)
    {"stocks": partie_a, "especes": especes, "instants": partie_b}[quoi](t)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "instants")
