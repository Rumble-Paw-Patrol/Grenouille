"""Étape 3 : combien de positifs d'un lieu nouveau faut-il pour dépasser Perch nu ? Règles :
PROTOCOLE.md, « La courbe d'apprentissage ». Après `tete_perch_etude.py` (il en lit les réglages).

    uv run --no-sync python scripts/tete_partant_de_perch/tete_perch_courbe.py --projet Gunshot
    uv run --no-sync python scripts/tete_partant_de_perch/tete_perch_courbe.py --projet Gunshot \
        --jeu savane                                       (un seul jeu, pour répartir le calcul)
    uv run --no-sync python scripts/tete_partant_de_perch/tete_perch_courbe.py --bilan

Reprise : un fichier par jeu et par répétition dans `courbe/<Projet>/` ; ce qui est fait est sauté.
`--bilan` écrit `courbe.csv` (gains, intervalles, Holm), `courbe_jeux.csv`,
`courbe_sans_une_publication.csv` (le gain tient-il à une seule ?) et `unites_jugees.csv` (ce qui
est tiré avec remise). Ensuite, `--apres-coup` écrit `meme_point.csv` (même comparaison à
l'intérieur de chaque point) et `--doubles <Projet>` écrit `quasi_doubles_<Projet>.csv` (effet des
quasi-doubles d'un même point ; un projet par processus). `--savane` écrit
`savane_seances.csv` (le gain en savane quand une séance de tir et une date d'orage sont jugées
entières).
"""

from __future__ import annotations

import argparse
import json

import numpy as np
import pandas as pd
import tete_perch_donnees as D
import tete_perch_etude as E
import tete_perch_modele as M

P = D.P
REPETITIONS = 20
TAILLES = (5, 10, 20, 50)
NEGATIFS_PAR_POSITIF = 4
PART_ECOUTEE = 2 / 3
TIRAGES_PAR_REPETITION = 250
TETES = ("local_zero", "local_perch", "tout_zero", "tout_perch")
MIN_POINTS = 5  # comme `tirer` du banc : en dessous, on partage les fichiers


def unites_du_partage(e: pd.DataFrame) -> tuple[pd.Series, pd.Series]:
    """(unité, strate) de chaque fichier d'un jeu. Strates : points avec positifs, points sans.
    Moins de cinq points portent les négatifs, ou les positifs : ces fichiers se partagent un à
    un."""
    unite = E.unites(e)
    avec = unite.isin(set(unite[e["y"] == 1]))
    strate = pd.Series(np.where(avec, "avec", "sans"), index=e.index)
    for c in (0, 1):
        ici = e["y"] == c
        if unite[ici].nunique() < MIN_POINTS:
            unite = unite.mask(ici, "fichier/" + e.index.to_series())
            strate = strate.mask(ici, f"fichiers {c}")
    return unite, strate


def partager(e: pd.DataFrame, paires: pd.DataFrame, graine: int) -> tuple[pd.Index, pd.Index]:
    """(fichiers à écouter, fichiers jugés) d'un jeu. Aucun point des deux côtés, sauf là où l'on
    partage les fichiers. Les quasi-doubles d'un fichier jugé sont retirés des fichiers à écouter,
    mais `paires` (`P.voisins`) ne connaît que ceux de deux points DIFFÉRENTS : dans un jeu partagé
    par fichier, ceux d'un même point restent (effet mesuré par `quasi_doubles`)."""
    rng = np.random.default_rng([P.SEED, graine])
    unite, strate = unites_du_partage(e)
    ecoutes: set[str] = set()
    for s in sorted(set(strate)):
        noms = rng.permutation(np.unique(unite[strate == s].to_numpy(dtype=str)))
        k = round(PART_ECOUTEE * len(noms))
        ecoutes |= set(noms[: min(max(k, 1), max(len(noms) - 1, 1))])
    dedans = unite.isin(ecoutes)
    juges = e.index[~dedans]
    proches = set(paires.loc[paires["a"].isin(juges), "b"])
    proches |= set(paires.loc[paires["b"].isin(juges), "a"])
    return e.index[dedans & ~e.index.isin(proches)], juges


def ecouter(e: pd.DataFrame, a_ecouter: pd.Index, graine: int) -> tuple[list[str], list[str]]:
    """(positifs, négatifs) dans l'ordre d'écoute : les positifs point entier après point entier,
    les négatifs un par point à tour de rôle."""
    rng = np.random.default_rng([P.SEED, 1, graine])
    g = e.loc[a_ecouter].assign(unite=E.unites(e).loc[a_ecouter])
    g = g.iloc[rng.permutation(len(g))]
    noms = {u: i for i, u in enumerate(rng.permutation(np.unique(g["unite"].to_numpy(dtype=str))))}
    g["ordre"] = g["unite"].map(noms)
    pos = g[g["y"] == 1].sort_values("ordre", kind="stable")
    neg = g[g["y"] == 0]
    neg = neg.assign(tour=neg.groupby("unite").cumcount()).sort_values(["tour", "ordre"])
    return list(pos.index), list(neg.index)


def c_des_sources(projet: str, ecarte: str) -> dict[str, float]:
    """C des têtes qui apprennent aussi sur les autres publications : celui de la validation
    principale ; pour `tout_perch`, le meilleur C non nul."""
    g = pd.read_csv(D.SORTIE / f"grille_{projet}.csv")
    g = g[g["tour"] == ecarte]
    non_nul = g[(g["famille"] == "decalage") & (g["C"] > 0)].set_index("C")["ap_interne"]
    reglages = json.loads((D.SORTIE / f"reglages_{projet}.json").read_text("utf-8"))
    return {"tout_zero": reglages[ecarte]["logistique"], "tout_perch": E.meilleur(dict(non_nul))}


def lignes_de(f: pd.DataFrame, fichiers) -> np.ndarray:
    return np.flatnonzero(f["recording_id"].isin(set(fichiers)).to_numpy())


def calculer(projet: str, seulement: str | None = None) -> None:
    d = E.charger(projet)
    paires = P.voisins(projet)
    dossier = D.SORTIE / "courbe" / projet
    dossier.mkdir(parents=True, exist_ok=True)
    z, y, jeu = d.libres["z"], d.y, d.f["jeu"].to_numpy()
    for j in sorted(d.e.loc[d.e["note"], "jeu"].unique()):
        if seulement and j != seulement:
            continue
        src = P.source_de(j)
        C_tout = c_des_sources(projet, src)
        appris = P.plafonner(d.f, np.flatnonzero(d.f["source"].to_numpy() != src))
        p = M.poids_egaux(jeu[appris], y[appris])
        mo, ec = M.moments(d.X[appris], p)
        mz, ez = M.moments(z[appris][:, None], p)
        rep = M.repere(d.X[appris], mo, ec, d.axes)
        R = rep(d.X[appris])
        e = d.e[d.e["jeu"] == j]
        for r in range(REPETITIONS):
            chemin = dossier / f"{j}_{r:02d}.parquet"
            if chemin.exists():
                continue
            a_ecouter, juges = partager(e, paires, r)
            pos, neg = ecouter(e, a_ecouter, r)
            notes = lignes_de(d.f, juges)
            # réduction sur tout ce qui n'est pas jugé, sans étiquette
            m, s = M.moments(d.X[lignes_de(d.f, e.index.difference(juges))])
            Rn = rep(d.X[notes])
            cols = {"perch": E.par_fichier(d.f, notes, z[notes])}
            for n in TAILLES:
                if len(pos) < n:
                    continue
                ici = lignes_de(d.f, pos[:n] + neg[: NEGATIFS_PAR_POSITIF * n])
                pl = M.poids_classes(y[ici])
                petit = M.repere(d.X[ici], m, s)
                A, An = petit(d.X[ici]), petit(d.X[notes])
                mu, eu = M.moments(z[ici][:, None], pl)
                u, un = (z[ici] - mu[0]) / eu[0], (z[notes] - mu[0]) / eu[0]
                for C in E.grille("logistique"):
                    t = M.ajuster(A, y[ici], pl, C)
                    cols[f"local_zero|{n}|{C:g}"] = E.par_fichier(d.f, notes, t.score(An))
                for C in E.grille("decalage"):
                    t = M.ajuster(A, y[ici], pl, C, u)
                    cols[f"local_perch|{n}|{C:g}"] = E.par_fichier(d.f, notes, t.score(An, un))
                B, yb = np.vstack([R, rep(d.X[ici])]), np.concatenate([y[appris], y[ici]])
                pb = M.poids_egaux(np.concatenate([jeu[appris], jeu[ici]]), yb)
                ub = (np.concatenate([z[appris], z[ici]]) - mz[0]) / ez[0]
                t = M.ajuster(B, yb, pb, C_tout["tout_zero"])
                cols[f"tout_zero|{n}|0"] = E.par_fichier(d.f, notes, t.score(Rn))
                t = M.ajuster(B, yb, pb, C_tout["tout_perch"], ub)
                cols[f"tout_perch|{n}|0"] = E.par_fichier(
                    d.f, notes, t.score(Rn, (z[notes] - mz[0]) / ez[0])
                )
            t = pd.DataFrame(cols).astype(np.float64)
            t.index.name = "recording_id"
            P.C.ecrire_atomique(chemin, lambda q, t=t: t.to_parquet(q))
        print(f"{projet} {j} : {REPETITIONS} répétitions", flush=True)


# --- Bilan ----------------------------------------------------------------------------------------


def choisir_c(ap: dict[str, pd.DataFrame], jeu: str, tete: str, n: int) -> str | None:
    """Colonne « tête|n|C » qui a la meilleure AP moyenne dans les AUTRES publications, celles où
    `n` positifs étaient disponibles à chaque répétition. Égalité : le plus petit C."""
    autres = {j: t for j, t in ap.items() if P.source_de(j) != P.source_de(jeu)}
    colonnes = {c for t in autres.values() for c in t if c.startswith(f"{tete}|{n}|")}
    notes = {}
    for c in colonnes:
        v = {j: t[c].mean() for j, t in autres.items() if c in t and t[c].notna().all()}
        if v:
            notes[float(c.split("|")[2])] = (E.principale(v), c)
    if not notes:
        return None
    return notes[E.meilleur({k: v[0] for k, v in notes.items()})][1]


def bilan(projets: tuple[str, ...] = ("Gunshot", "Rain")) -> None:
    import analyser_projets as A

    from kit.evaluation.evaluate import bootstrap_p, with_holm

    sortie, detail, sans, unites_jugees = [], [], [], []
    for projet in projets:
        e = P.fichiers(projet)
        jeux = sorted(e.loc[e["note"], "jeu"].unique())
        lus = {j: [pd.read_parquet(D.SORTIE / "courbe" / projet / f"{j}_{r:02d}.parquet")
                   for r in range(REPETITIONS)] for j in jeux}  # fmt: skip
        ap = {j: pd.DataFrame([{c: P.C.ap(e["y"].loc[t.index].to_numpy(), t[c].to_numpy())
                                for c in t} for t in ts]) for j, ts in lus.items()}  # fmt: skip
        # mêmes tirages des points jugés pour toutes les têtes
        tir = {(j, r): E.tirages(e.loc[t.index], TIRAGES_PAR_REPETITION, r)
               for j, ts in lus.items() for r, t in enumerate(ts)}  # fmt: skip

        for j in jeux:
            u = pd.DataFrame([compter_unites(e.loc[t.index], tir[j, r])
                              for r, t in enumerate(lus[j])])  # fmt: skip
            unites_jugees.append({"projet": projet, "jeu": j, **u.mean().to_dict()})

        def tirees(j: str, r: int, colonne: str, lus=lus, tir=tir, e=e) -> np.ndarray:
            t = lus[j][r]
            g = e.loc[t.index]
            return A.ap_tirees(g["y"].to_numpy(), t[colonne].to_numpy(), g["jeu"].to_numpy(), [j],
                               tir[j, r])[:, 0]  # fmt: skip

        base = {(j, r): tirees(j, r, "perch") for j in jeux for r in range(REPETITIONS)}
        lignes = []
        for tete in TETES:
            for n in TAILLES:
                gains, tires = {}, {}
                for j in jeux:
                    c = f"{tete}|{n}|0" if tete.startswith("tout") else choisir_c(ap, j, tete, n)
                    if c is None or c not in ap[j] or ap[j][c].isna().any():
                        continue
                    g = ap[j][c] - ap[j]["perch"]
                    gains[j] = float(g.mean())
                    tires[j] = np.concatenate([tirees(j, r, c) - base[j, r]
                                               for r in range(REPETITIONS)])  # fmt: skip
                    detail.append({"projet": projet, "jeu": j, "tete": tete, "n": n,
                                   "C": c.split("|")[2], "ap_perch": ap[j]["perch"].mean(),
                                   "ap": ap[j][c].mean(), "gain": gains[j],
                                   "repetitions_gagnees": int((g > 0).sum())})  # fmt: skip
                if not gains:
                    continue
                noms = list(gains)
                tout = A.principale(np.column_stack([tires[j] for j in noms]), noms)
                bas, haut = np.nanquantile(tout, [0.025, 0.975])
                lignes.append({"projet": projet, "tete": tete, "n": n, "jeux": " ".join(noms),
                               "gain": E.principale(gains), "bas": bas, "haut": haut,
                               "p": bootstrap_p(tout)})  # fmt: skip
                sans += sans_une_publication(projet, tete, n, gains, tires)
        t = with_holm(pd.DataFrame(lignes))
        t["gagne"] = t["significant_holm"] & (t["gain"] > 0)
        sortie.append(t)
    t = pd.concat(sortie, ignore_index=True)
    t["depasse_a_partir_de"] = [depasse(g) for g in
                                (t[(t["projet"] == r.projet) & (t["tete"] == r.tete)]
                                 for r in t.itertuples())]  # fmt: skip
    E.ecrire(t, "courbe.csv")
    E.ecrire(pd.DataFrame(detail), "courbe_jeux.csv")
    E.ecrire(pd.DataFrame(sans), "courbe_sans_une_publication.csv")
    E.ecrire(pd.DataFrame(unites_jugees), "unites_jugees.csv")
    print(t.round(3).to_string())


def sans_une_publication(projet: str, tete: str, n: int, gains: dict, tires: dict) -> list[dict]:
    """Le gain moyen et son intervalle en laissant de côté une publication à la fois, avec les
    mêmes tirages. Décidé après les résultats ; p n'est pas corrigée."""
    import analyser_projets as A

    from kit.evaluation.evaluate import bootstrap_p

    out = []
    sources = sorted({P.source_de(j) for j in gains})
    for s in sources if len(sources) > 1 else []:
        noms = [j for j in gains if P.source_de(j) != s]
        tout = A.principale(np.column_stack([tires[j] for j in noms]), noms)
        bas, haut = np.nanquantile(tout, [0.025, 0.975])
        out.append({"projet": projet, "tete": tete, "n": n, "sans": s,
                    "gain": E.principale({j: gains[j] for j in noms}), "bas": bas, "haut": haut,
                    "p": bootstrap_p(tout)})  # fmt: skip
    return out


def compter_unites(e: pd.DataFrame, tir) -> dict[str, float]:
    """Points d'écoute jugés par classe, et 1 si `tirer` y a tiré des fichiers un à un : plus
    d'unités tirées que de points."""
    point, out = E.unites(e).to_numpy(), {}
    for nom, c in (("positifs", 1), ("negatifs", 0)):
        ici = e["y"].to_numpy() == c
        out[f"points_{nom}"] = len(set(point[ici]))
        out[f"{nom}_un_a_un"] = float(len(set(tir.unite[ici])) > len(set(point[ici])))
    return out


def depasse(g: pd.DataFrame) -> float:
    """Plus petite taille où la tête gagne, à elle et à toutes les suivantes ; NaN sinon."""
    seuil = np.nan
    for r in g.sort_values("n", ascending=False).itertuples():
        if not r.gagne:
            break
        seuil = r.n
    return seuil


def auc_meme_point(y: np.ndarray, s: np.ndarray, point: np.ndarray) -> tuple[float, int]:
    """(probabilité qu'un positif dépasse un négatif du MÊME point, moyenne des points ; nombre de
    points qui ont les deux classes)."""
    from scipy.stats import rankdata

    aucs = []
    for p in np.unique(point):
        ici = point == p
        pos, n1 = y[ici] == 1, int((y[ici] == 1).sum())
        n0 = len(pos) - n1
        if n1 and n0:
            aucs.append((rankdata(s[ici])[pos].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))
    return (float(np.mean(aucs)) if aucs else np.nan), len(aucs)


def apres_coup() -> None:
    """Décidé après les résultats : le gain local vient-il de la cible, ou de ce qui distingue les
    enregistrements à positifs des autres ? À l'intérieur d'un point, ce second indice disparaît."""
    d = pd.read_csv(D.SORTIE / "courbe_jeux.csv", dtype={"C": str})
    lignes = []
    for r in d[d["tete"].str.startswith("local")].itertuples():
        e = P.fichiers(r.projet)
        v = []
        for k in range(REPETITIONS):
            t = pd.read_parquet(D.SORTIE / "courbe" / r.projet / f"{r.jeu}_{k:02d}.parquet")
            g = e.loc[t.index]
            y, point = g["y"].to_numpy(), g["point"].to_numpy(dtype=str)
            colonne = f"{r.tete}|{r.n}|{r.C}"
            a, n = auc_meme_point(y, t["perch"].to_numpy(), point)
            v.append((a, auc_meme_point(y, t[colonne].to_numpy(), point)[0], n))
        v = np.array(v)[~np.isnan([x[0] for x in v])]
        if len(v):
            ecart = v[:, 1] - v[:, 0]
            lignes.append({"projet": r.projet, "jeu": r.jeu, "tete": r.tete, "n": r.n,
                           "points": v[:, 2].mean(), "repetitions": len(v),
                           "auc_perch": v[:, 0].mean(), "auc": v[:, 1].mean(),
                           "gagnees": int((ecart > 0).sum())})  # fmt: skip
    t = pd.DataFrame(lignes)
    E.ecrire(t, "meme_point.csv")
    print(t.round(3).to_string())


def voisins_du_jeu(f: pd.DataFrame, X: np.ndarray) -> pd.DataFrame:
    """Paires de fichiers d'un jeu dont deux fenêtres ont un cosinus d'au moins `P.VOISIN`, même
    point compris, contrairement à `P.voisins`."""
    import extraire_projets as X_

    return X_.paires_voisines(f.assign(point=f["recording_id"]), X)


def ap_locale(
    d: E.Donnees, pos, neg, n: int, C: float, notes: np.ndarray, m, s, tete: str = "local_perch"
) -> float:
    """AP d'une tête locale apprise sur les `n` premiers positifs et leurs négatifs."""
    if len(pos) < n:
        return np.nan
    z, y = d.libres["z"], d.y
    ici = lignes_de(d.f, pos[:n] + neg[: NEGATIFS_PAR_POSITIF * n])
    pl = M.poids_classes(y[ici])
    petit = M.repere(d.X[ici], m, s)
    if tete == "local_perch":
        mu, eu = M.moments(z[ici][:, None], pl)
        t = M.ajuster(petit(d.X[ici]), y[ici], pl, C, (z[ici] - mu[0]) / eu[0])
        v = t.score(petit(d.X[notes]), (z[notes] - mu[0]) / eu[0])
    else:
        v = M.ajuster(petit(d.X[ici]), y[ici], pl, C).score(petit(d.X[notes]))
    v = E.par_fichier(d.f, notes, v)
    return P.C.ap(d.e["y"].loc[v.index].to_numpy(), v.to_numpy())


def quasi_doubles(projet: str) -> None:
    """Décidé après les résultats. Là où l'on partage les fichiers, la tête locale qui part de
    Perch est réapprise au C publié, sans les fichiers écoutés presque identiques à un fichier jugé
    (les suivants de l'ordre d'écoute les remplacent) ; témoin : les mêmes sons que l'étude."""
    publies = pd.read_csv(D.SORTIE / "courbe_jeux.csv")
    publies = publies[(publies["tete"] == "local_perch") & (publies["projet"] == projet)]
    d, connues = E.charger(projet), P.voisins(projet)

    lignes = []
    for j, g in publies.groupby("jeu"):
        e = d.e[d.e["jeu"] == j]
        if not unites_du_partage(e)[0].str.startswith("fichier/").any():
            continue
        du_jeu = lignes_de(d.f, e.index)
        paires = voisins_du_jeu(d.f.iloc[du_jeu], d.X[du_jeu])
        for r in range(REPETITIONS):
            a_ecouter, juges = partager(e, connues, r)
            pos, neg = ecouter(e, a_ecouter, r)
            proches = set(paires.loc[paires["a"].isin(juges), "b"])
            proches |= set(paires.loc[paires["b"].isin(juges), "a"])
            notes = lignes_de(d.f, juges)
            m, s = M.moments(d.X[lignes_de(d.f, e.index.difference(juges))])
            pos2, neg2 = ([x for x in o if x not in proches] for o in (pos, neg))
            for n, C in zip(g["n"], g["C"], strict=True):
                sans = ap_locale(d, pos2, neg2, n, float(C), notes, m, s)
                # les deux AP se comparent sur les mêmes répétitions
                etude = np.nan
                if not np.isnan(sans):
                    etude = ap_locale(d, pos, neg, n, float(C), notes, m, s)
                lignes.append({"projet": projet, "jeu": j, "n": n, "paires": len(paires),
                               "a_ecouter": len(a_ecouter),
                               "doubles_a_ecouter": len(proches & set(a_ecouter)),
                               "repetitions": int(not np.isnan(sans)), "ap_etude": etude,
                               "ap_sans_doubles": sans})  # fmt: skip
        print(f"{projet} {j} : quasi-doubles, fait", flush=True)
    t = pd.DataFrame(lignes).groupby(["projet", "jeu", "n"])
    t = t.mean().assign(repetitions=t["repetitions"].sum()).reset_index()
    E.ecrire(t, f"quasi_doubles_{projet}.csv")
    print(t.round(3).to_string())


def seances_de_savane(e: pd.DataFrame) -> pd.Series:
    """Les cinq vrais points de la savane : deux séances de tir (près, loin), toutes armes
    réunies, et trois dates d'orage (`jeux-importes.md`, corrections du 01/01/2027)."""
    u = E.unites(e)
    date = u.str.extract(r"(\d+oct)")[0]
    if date[e["y"] == 0].isna().any():
        raise ValueError("savane : date d'orage illisible dans le nom d'un point")
    return ("orage/" + date).where(e["y"] == 0, "tirs/" + u.str.split("/").str[-1])


def savane_par_seance(ordres: int = REPETITIONS) -> None:
    """Décidé après les résultats. En savane, l'étude laisse d'autres tirs de la séance jugée, et
    d'autres orages de la date jugée, parmi les sons écoutés. Ici une séance de tir et une date
    d'orage entières sont jugées (six combinaisons), les têtes locales réapprises au C publié."""
    publies = pd.read_csv(D.SORTIE / "courbe_jeux.csv")
    publies = publies[(publies["jeu"] == "savane") & publies["tete"].str.startswith("local")]
    d = E.charger("Gunshot")
    e = d.e[d.e["jeu"] == "savane"]
    seance = seances_de_savane(e)
    lignes = []
    for tirs in sorted(set(seance[e["y"] == 1])):
        for orage in sorted(set(seance[e["y"] == 0])):
            juge = seance.isin([tirs, orage])
            notes = lignes_de(d.f, e.index[juge])
            m, s = M.moments(d.X[lignes_de(d.f, e.index[~juge])])
            perch = E.par_fichier(d.f, notes, d.libres["z"][notes])
            nu = P.C.ap(e["y"].loc[perch.index].to_numpy(), perch.to_numpy())
            for r in range(ordres):
                pos, neg = ecouter(e, e.index[~juge], r)
                for q in publies.itertuples():
                    ap = ap_locale(d, pos, neg, q.n, float(q.C), notes, m, s, q.tete)
                    lignes.append({"tete": q.tete, "n": q.n, "tirs": tirs, "orage": orage,
                                   "ap_perch": nu, "gain": ap - nu,
                                   "gain_etude": q.gain})  # fmt: skip
    t = pd.DataFrame(lignes)
    t = t.groupby(["tete", "n", "tirs", "orage"]).mean().reset_index()
    E.ecrire(t, "savane_seances.csv")
    print(t.round(3).to_string())
    print(t.groupby(["tete", "n"])[["ap_perch", "gain", "gain_etude"]].mean().round(3).to_string())


def main() -> None:
    a = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    a.add_argument("--projet", choices=("Gunshot", "Rain"))
    a.add_argument("--jeu")
    a.add_argument("--bilan", action="store_true")
    a.add_argument("--apres-coup", action="store_true")
    a.add_argument("--doubles", choices=("Gunshot", "Rain"))
    a.add_argument("--savane", action="store_true")
    o = a.parse_args()
    P.console_utf8()
    if o.projet:
        calculer(P.choisir(o.projet), o.jeu)
    if o.bilan:
        bilan()
    if o.apres_coup:
        apres_coup()
    if o.doubles:
        quasi_doubles(P.choisir(o.doubles))
    if o.savane:
        P.choisir("Gunshot")
        savane_par_seance()


if __name__ == "__main__":
    main()
