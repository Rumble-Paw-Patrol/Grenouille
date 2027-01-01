"""Étape 4 : calculs décidés APRÈS les résultats, pour les expliquer, hors décision.

    uv run --no-sync python scripts/signal_tirs/tirs_apres_coup.py              (1 à 2 minutes)

1. `double_fenetre`, la meilleure mesure simple, face à Perch et ajoutée à lui par les rangs. Elle a
   été choisie sur ces mêmes jeux : son résultat est optimiste.
2. Raccourcis « stricts » : sans `satures` ni `place`, que le tir lui-même peut modifier.
3. Ce que mesurent les tirs de savane selon la distance.
4. `fusion_tout` refaite avec le score de la tête mis à la même échelle dans chaque jeu. Les scores
   d'apprentissage y viennent de trois têtes différentes, dont les échelles ne se valent pas.
5. Rappel si le premier tri laisse passer la moitié des négatifs, au lieu de 10 %.
6. Savane : extraits qui sont une seconde prise du même tir, et intervalles refaits en tirant les
   séances (arme, appareils proches ou éloignés) au lieu des points.

Sorties (rapports/swarm-janvier/signal-tirs/) : `apres_coup.csv`, `apres_coup_jeux.csv`,
`egalise_strict.csv`, `savane_distance.csv`, `echelle_tete.csv`, `coefficients_echelle.csv`,
`premier_tri.csv`, `secondes_prises.csv`, `seances.csv`, `seances_ap.csv`.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import tirs_descripteurs as D
import tirs_etude as E

STRICTS = ("fond", "nuls", "continu", "aigus")
TRI_LARGE = 0.50
PROCHES, ELOIGNES = ("10", "50"), ("150", "350")


def tete_a_l_echelle(t: pd.DataFrame, tete: pd.DataFrame, par_rangs: bool = False) -> pd.DataFrame:
    """Scores de la tête centrés et réduits (ou mis en rangs) dans chaque tour et chaque jeu, sans
    étiquette. Demande tous les fichiers du jeu noté à la fois, comme les fusions par rangs."""
    out = tete.merge(t[["recording_id", "jeu"]], on="recording_id", validate="many_to_one")
    g = out.groupby(["tour", "jeu"])["score"]
    out["score"] = g.rank(pct=True) if par_rangs else (
        (out["score"] - g.transform("mean")) / g.transform("std"))  # fmt: skip
    return out.drop(columns="jeu")


def meilleur_decalage(a: np.ndarray, b: np.ndarray, tolerance: int = 1) -> tuple[int, int]:
    """(décalage en s, nombre d'éléments de `b` à `tolerance` près d'un élément de `a` décalé)."""
    a, b = np.asarray(a, int), np.asarray(b, int)
    ecarts = np.unique(b[:, None] - a[None, :])
    n = [(np.abs(b[:, None] - a[None, :] - e).min(axis=1) <= tolerance).sum() for e in ecarts]
    k = int(np.argmax(n))
    return int(ecarts[k]), int(n[k])


def tirs_de_savane(t: pd.DataFrame) -> pd.DataFrame:
    """Arme, distance et seconde de début des extraits de tirs, lues dans leurs noms."""
    g = t[(t["jeu"] == "savane") & (t["y"] == 1)]
    out = g["site"].str.extract(r"^(?P<arme>.+?)-?(?P<distance>\d+)m$")
    out["debut"] = g["path"].str.extract(r"from-(\d+)s-to")[0]
    if out.isna().any(axis=None):
        raise ValueError("savane : nom de fichier sans arme, distance ou seconde")
    return out.astype({"debut": int})


def secondes_prises(t: pd.DataFrame) -> pd.DataFrame:
    """Par arme, extraits de l'appareil le plus loin qui suivent ceux de l'autre à un décalage
    constant ; (10 m, 150 m) sert de témoin : deux séances différentes."""
    g = tirs_de_savane(t)
    lignes = []
    for arme, h in g.groupby("arme"):
        for pres, loin in (PROCHES, ELOIGNES, ("10", "150")):
            a, b = (h.loc[h["distance"] == d, "debut"].to_numpy() for d in (pres, loin))
            e, n = meilleur_decalage(a, b)
            lignes.append({"arme": arme, "pres": pres, "loin": loin, "decalage_s": e,
                           "communs": n, "extraits_loin": len(b)})  # fmt: skip
    return pd.DataFrame(lignes)


def points_par_seance(t: pd.DataFrame) -> pd.Series:
    """Les points, ceux des tirs de savane étant réunis par séance."""
    g = tirs_de_savane(t)
    cote = np.where(g["distance"].isin(PROCHES), "proche", "eloigne")
    out = t["point"].copy()
    out.loc[g.index] = "seance/" + g["arme"] + "/" + cote
    return out


def main() -> None:
    from kit.evaluation.evaluate import with_holm

    t = E.charger()
    s = pd.read_parquet(D.SORTIE / "scores.parquet")
    assert (s["recording_id"] == t["recording_id"]).all()
    y, jeu = t["y"].to_numpy(), t["jeu"].to_numpy()

    s["logit_double"] = s.groupby("jeu")["logit"].rank(pct=True) + s.groupby("jeu")[
        "double_fenetre"].rank(pct=True)  # fmt: skip
    tete = pd.read_parquet(D.SORTIE / f"tete_{D.ENCODEUR}.parquet")
    echelles = tete.merge(t[["recording_id", "jeu"]], on="recording_id").groupby(
        ["tour", "jeu"])["score"].agg(["mean", "std"])  # fmt: skip
    coefs = []
    for m, par_rangs in (("fusion_reduite", False), ("fusion_en_rangs", True)):
        v, c = E.scores_par_tour(t, tete_a_l_echelle(t, tete, par_rangs))
        s[m] = v["fusion_tout"]
        coefs.append(c[c["modele"] == "fusion_tout"].assign(modele=m))
    W, un = E.poids_des_tirages(t), np.ones((1, len(t)))
    noms = ("double_fenetre", "logit", "logit_double", "tete", "signal_appris",
            "fusion_tout", "fusion_reduite", "fusion_en_rangs")
    tirees = {m: E.ap_des_jeux(t, s[m].to_numpy(float), W) for m in noms}
    par_jeu = {m: E.ap_des_jeux(t, s[m].to_numpy(float), un)[0] for m in noms}
    paires = [("double_fenetre", "logit"), ("double_fenetre", "tete"),
              ("double_fenetre", "signal_appris"), ("logit_double", "logit"),
              ("fusion_tout", "tete"), ("fusion_reduite", "tete"), ("fusion_en_rangs", "tete"),
              ("fusion_reduite", "fusion_tout"), ("fusion_reduite", "logit")]  # fmt: skip
    ecarts = E.comparer(t, tirees, par_jeu, paires).drop(columns="p")
    for m in ("fusion_rangs", "logit_signal"):
        par_jeu[m] = E.ap_des_jeux(t, s[m].to_numpy(float), un)[0]
    par_seance = t.assign(point=points_par_seance(t))
    Ws = E.poids_des_tirages(par_seance)
    tirees_s = {m: E.ap_des_jeux(t, s[m].to_numpy(float), Ws) for m in par_jeu}
    prevues = with_holm(E.comparer(t, tirees_s, par_jeu, E.COMPARAISONS))
    autres = E.comparer(t, tirees_s, par_jeu, [q for q in paires if q not in E.COMPARAISONS])
    seances = pd.concat([prevues, autres.drop(columns="p")])
    seances_ap = pd.DataFrame([
        {"methode": m, "ap": par_jeu[m].mean(), **dict(zip(("bas", "haut"), E.bornes(
            v.mean(axis=1)), strict=True)), **dict(zip(("savane_bas", "savane_haut"), E.bornes(
                v[:, D.JEUX.index("savane")]), strict=True))} for m, v in tirees_s.items()
    ])  # fmt: skip
    del Ws, tirees_s
    detail = pd.DataFrame({m: par_jeu[m] for m in noms}, index=D.JEUX).T
    detail = detail.rename_axis("methode").reset_index()

    t[["satures", "place"]] = 0.0
    strict = E.raccourcis_appris(t)
    egal = np.zeros(len(t))
    for j in D.JEUX:
        egal[jeu == j] = E.poids_a_raccourci_egal(y[jeu == j], strict[jeu == j])
    lignes = []
    for m in (*noms, "raccourci_strict"):
        v = strict if m == "raccourci_strict" else s[m].to_numpy(float)
        a, b = E.ap_des_jeux(t, v, un)[0], E.ap_des_jeux(t, v, egal[None])[0]
        lignes += [{"methode": m, "jeu": j, "ap": p, "ap_egal": q, "tirs_compares":
                    int(((egal > 0) & (jeu == j) & (y == 1)).sum())}
                   for j, p, q in zip(D.JEUX, a, b, strict=True)]  # fmt: skip

    brut = pd.read_parquet(D.SORTIE / "descripteurs_savane.parquet")
    g = brut.merge(t[["recording_id", "site", "y"]], on="recording_id")
    g["distance"] = g["site"].str.extract(r"(\d+)m$")[0].where(g["y"] == 1, "orage")
    savane = g.groupby("distance")[["energie", "rapport_fond", "fond", "double_fenetre",
                                    "queue", "satures", "place"]].median()  # fmt: skip
    savane.insert(0, "fichiers", g.groupby("distance").size())
    savane["moment_fort_au_bord"] = g["place"].lt(0.1).groupby(g["distance"]).mean()
    tri = pd.DataFrame([
        {"methode": m, "jeu": j, "fausses_alertes": TRI_LARGE,
         "rappel": E.rappel(y[jeu == j], s.loc[jeu == j, m].to_numpy(float), TRI_LARGE)[0]}
        for m in ("signal_appris", "double_fenetre", "logit") for j in D.JEUX
    ])  # fmt: skip
    for nom, table in (("apres_coup", ecarts), ("apres_coup_jeux", detail),
                       ("egalise_strict", pd.DataFrame(lignes)),
                       ("savane_distance", savane.reset_index()),
                       ("echelle_tete", echelles.reset_index()),
                       ("coefficients_echelle", pd.concat(coefs)),
                       ("premier_tri", tri), ("secondes_prises", secondes_prises(t)),
                       ("seances", seances), ("seances_ap", seances_ap)):  # fmt: skip
        D.ecrire(D.SORTIE / f"{nom}.csv", table)
        print(f"\n== {nom}\n{table.round(3).to_string(index=False)}")


if __name__ == "__main__":
    main()
