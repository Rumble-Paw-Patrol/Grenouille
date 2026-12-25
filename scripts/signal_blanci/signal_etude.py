"""Étape 2 de l'étude « traitement du signal » : seul, en amont, en parallèle d'une tête.

    uv run --no-sync python scripts/signal_blanci/signal_etude.py --tetes   (scores, 5 minutes)
    uv run --no-sync python scripts/signal_blanci/signal_etude.py           (mesures, 1 minute)

Protocole : PROTOCOLE.md, écrit avant tout résultat. Développement seulement (lot1, lot2) : une
forêt écartée à la fois, AP par extrait moyennée sur les forêts, tirage avec remise des points
d'écoute. Positifs : dernière version de chaque écoute, intervalle encore valable, A. blanci sûr.
La tête est recalculée ici avec les fonctions du banc ; les sorties du banc ne sont pas lues.

Sorties (rapports/autonomie-noel/signal/) : `tete_<encodeur>.parquet` (scores des fenêtres, un
fichier par tour dans `tours/`, ce qui permet la reprise), `scores.parquet` (une colonne par
méthode), `seuls.csv`, `forets.csv`, `portes.csv`, `portes_kit.csv`, `candidates.csv`,
`comparaisons.csv`, `apres_coup.csv` (signal seul face à la tête, hors des comparaisons annoncées),
`resume.json`.
"""

from __future__ import annotations

import argparse
import json

import signal_descripteurs as D  # en premier : borne les fils, pose les chemins du dépôt

# isort: split
import banc_commun as C
import numpy as np
import pandas as pd

TIRAGES = 10_000
CIBLES = (1.0, 0.95, 0.90, 0.80)  # part des positifs des autres forêts que la porte doit garder
CANDIDATES = 4  # fenêtres gardées par extrait
PLIS = 5
SIGNAL_APPRIS = "signal_appris"
VARIANTES = (*D.DESCRIPTEURS, SIGNAL_APPRIS)
FUSIONS = ("fusion_tout", "fusion_rythme", "fusion_rangs", "porte_95")
TETE = C.ENCODEURS[0]  # BirdNET 2.4, la tête en service
CONTROLE = C.ENCODEURS[1]  # Perch 2.0
PORTES_KIT = {"band_energy": 6.0, "band_contrast": 3.0, "notes": 1, "rhythm": 1}


# --- Scores ---------------------------------------------------------------------------------------


def plis_internes(point: np.ndarray, jour: np.ndarray, y: np.ndarray) -> np.ndarray:
    """Pli (0 à 4) de chaque extrait d'apprentissage, par point d'écoute entier ; par jour si un
    seul point a des positifs (règle de `banc_commun.groupes_internes`)."""
    from kit.evaluation.evaluate import fold_assignment

    groupes = np.asarray(point, dtype=str)
    if len(set(groupes[y == 1])) < 2:
        groupes = np.char.add(np.char.add(groupes, "|"), np.asarray(jour, dtype=str))
    plis = fold_assignment(groupes, y == 1, PLIS, C.SEED)
    return np.array([plis[g] for g in groupes])


def scores_tete(encodeur: str) -> pd.DataFrame:
    """Une ligne par (tour, fenêtre) : `score`, noté par une tête qui n'a pas appris la fenêtre.
    `role` : « test » pour la forêt écartée, « interne » pour les fenêtres d'apprentissage, notées
    par la tête apprise sur les autres plis de l'apprentissage. Un fichier par tour."""
    import banc as B

    f, X = C.charger_dev(encodeur)
    e = C.extraits_de(f)
    cfg = B._config()
    parts = []
    for tour, (train, test) in C.tours(f, "foret").items():
        chemin = D.SORTIE / "tours" / encodeur / f"{tour.split('=')[1]}.parquet"
        if not chemin.exists():
            lignes = [(test, B.noter(f, X, "logistic", train, test, cfg)[0], "test")]
            ext = e.loc[sorted(set(f["extrait_id"].iloc[train]))]
            pli = dict(zip(ext.index, plis_internes(*(ext[c].to_numpy()
                       for c in ("point", "jour", "y"))), strict=True))  # fmt: skip
            pli_fenetre = f["extrait_id"].map(pli)
            for k in sorted(set(pli.values())):
                dehors = np.flatnonzero(pli_fenetre == k)
                dedans = train[(pli_fenetre.iloc[train] != k).to_numpy()]
                lignes.append(
                    (dehors, B.noter(f, X, "logistic", dedans, dehors, cfg)[0], "interne")
                )
            table = pd.concat([
                f.iloc[i][["window_id", "extrait_id"]].assign(tour=tour, role=role, score=s)
                for i, s, role in lignes
            ])  # fmt: skip
            C.ecrire_atomique(chemin, lambda t, p=table: p.to_parquet(t))
            print(f"  {encodeur}, {tour} : fait", flush=True)
        parts.append(pd.read_parquet(chemin))
    return pd.concat(parts, ignore_index=True)


def logistique(X: np.ndarray, y: np.ndarray, Z: np.ndarray) -> np.ndarray:
    """Marge sur `Z` d'une logistique C = 1 apprise sur (X, y) ; centrage sur X seulement."""
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler

    modele = make_pipeline(
        StandardScaler(), LogisticRegression(C=1.0, class_weight="balanced", max_iter=2000)
    )
    return modele.fit(X, y).decision_function(Z)


def rangs(s: np.ndarray) -> np.ndarray:
    return pd.Series(s).rank(pct=True).to_numpy()


def seuil_gardant(positifs: np.ndarray, part: float) -> float:
    """Plus haut seuil qui garde au moins `part` de ces scores positifs (gardé si ≥ seuil)."""
    s = np.sort(np.asarray(positifs, dtype=float))[::-1]
    return float(s[int(np.ceil(part * len(s) - 1e-9)) - 1])


def scores_par_tour(e: pd.DataFrame, tete: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(scores hors tour de chaque méthode, seuils des portes), extraits de `e` (vérité, lieux et
    les sept descripteurs). Rien de la forêt écartée ne sert à apprendre ni à régler un seuil ;
    seule `fusion_rangs` range entre eux les extraits de la forêt notée, sans étiquette."""
    y = e["y"].to_numpy()
    colonnes = list(D.DESCRIPTEURS)
    X = e[colonnes].to_numpy(dtype=float)
    out = pd.DataFrame(index=e.index, columns=["tete", SIGNAL_APPRIS, *FUSIONS], dtype=float)
    seuils = []
    for foret in sorted(set(e["foret"])):
        test = (e["foret"] == foret).to_numpy()
        train = ~test
        t = tete[tete["tour"] == f"ecarte={foret}"]
        par_role = {
            r: t[t["role"] == r].groupby("extrait_id")["score"].max().reindex(e.index).to_numpy()
            for r in ("test", "interne")
        }
        h = np.where(test, par_role["test"], par_role["interne"])
        if np.isnan(h).any():
            raise ValueError(f"{foret} : extraits sans score de tête")
        pli = np.full(len(e), -1)
        pli[train] = plis_internes(e["point"].to_numpy()[train], e["jour"].to_numpy()[train],
                                   y[train])  # fmt: skip
        appris = np.empty(len(e))
        appris[test] = logistique(X[train], y[train], X[test])
        for k in sorted(set(pli[train])):
            dedans, dehors = train & (pli != k), pli == k
            appris[dehors] = logistique(X[dedans], y[dedans], X[dehors])
        tout = np.column_stack([h, X])
        rythme = tout[:, [0, 1 + colonnes.index("periodicite")]]
        valeurs = {
            "tete": h[test], SIGNAL_APPRIS: appris[test],
            "fusion_tout": logistique(tout[train], y[train], tout[test]),
            "fusion_rythme": logistique(rythme[train], y[train], rythme[test]),
            "fusion_rangs": rangs(h[test]) + rangs(appris[test]),
        }  # fmt: skip
        for nom in VARIANTES:
            s = appris if nom == SIGNAL_APPRIS else X[:, colonnes.index(nom)]
            for cible in CIBLES:
                seuil = seuil_gardant(s[train & (y == 1)], cible)
                seuils.append({"variante": nom, "cible": cible, "foret": foret, "seuil": seuil})
                if nom == SIGNAL_APPRIS and cible == 0.95:
                    # arrêté : après tous les autres, ex æquo entre eux
                    passe = s[test] >= seuil
                    valeurs["porte_95"] = np.where(passe, h[test], h[test].min() - 1)
        for nom, v in valeurs.items():
            out.loc[test, nom] = v
    return pd.concat([e[colonnes], out], axis=1), pd.DataFrame(seuils)


# --- Portes ---------------------------------------------------------------------------------------


def heures_par_extrait(con, cfg: dict, e: pd.DataFrame) -> tuple[pd.Series, dict]:
    """(heures d'enregistrement que représente chaque extrait, couverture). Strate : campagne ×
    tranche horaire (× période en 2023), dans les points d'écoute d'apprentissage du plan ; les
    enregistrements d'une strate se partagent entre ses extraits. Les nuits ne sont pas tirables."""
    from extraire import lieux

    from kit.annotation.plan import TRAIN, eligible_recordings, point_levels, read_partition

    rec = eligible_recordings(con, cfg)
    partition = read_partition(
        C.ROOT / "detecteurs" / "Blanci" / "annotations" / "plan" / "partition_v1.csv"
    )
    rec = rec[(point_levels(rec, partition, cfg) == TRAIN).to_numpy()].copy()
    rec["campagne"] = rec["recording_id"].map(lieux(con)["campagne"])
    total = rec.groupby("campagne")["duration_s"].sum() / 3600
    absentes = total[~total.index.isin(set(e["campagne"]))]
    rec = rec[rec["campagne"].isin(set(e["campagne"]))]
    # même écriture que la strate des files : « 2026/aube », « 2023/haute/aube »
    milieu = rec["period"].map(lambda p: f"/{p}" if isinstance(p, str) else "")
    rec["strate"] = rec["dataset"].astype(str) + milieu + "/" + rec["tranche"].astype(str)
    heures = rec.groupby(["campagne", "strate"])["duration_s"].sum() / 3600
    cle = pd.MultiIndex.from_frame(e[["campagne", "strate"]])
    n = pd.Series(1, index=cle).groupby(level=[0, 1]).size()
    if set(n.index) - set(heures.index):
        raise ValueError(f"strates inconnues : {sorted(set(n.index) - set(heures.index))[:3]}")
    poids = pd.Series((heures.reindex(cle) / n.reindex(cle)).to_numpy(), index=e.index)
    return poids, {
        "heures_apprentissage": float(total.sum()),
        "campagnes_sans_extrait": {str(c): float(h) for c, h in absentes.items()},
        "heures_du_vivier": float(heures.sum()), "heures_couvertes": float(poids.sum()),
        "enregistrements_du_vivier": len(rec),
    }  # fmt: skip


def bilan_porte(passe: np.ndarray, e: pd.DataFrame, heures: np.ndarray, W: np.ndarray) -> dict:
    """Positifs perdus et extraits, heures écartés, avec l'intervalle à 95 % des tirages."""
    y = e["y"].to_numpy() == 1
    stop = ~np.asarray(passe, dtype=bool)

    def part(w: np.ndarray) -> np.ndarray:
        w = np.atleast_2d(w).astype(float)
        with np.errstate(invalid="ignore", divide="ignore"):
            return (w * stop).sum(axis=1) / w.sum(axis=1)

    out = {"extraits": len(e), "positifs": int(y.sum()), "positifs_perdus": int((y & stop).sum())}
    un = np.ones(len(e))
    for nom, w in (("part_perdue", y * un), ("extraits_ecartes", un), ("heures_ecartees", heures)):
        tire = part(W * w)
        out[nom] = float(part(w)[0])
        out[f"{nom}_bas"], out[f"{nom}_haut"] = np.nanquantile(tire, [0.025, 0.975]).tolist()
    return out


def table_portes(
    scores: pd.DataFrame, seuils: pd.DataFrame, e: pd.DataFrame, heures: np.ndarray, W: np.ndarray
) -> pd.DataFrame:
    lignes = []
    for (nom, cible), g in seuils.groupby(["variante", "cible"], sort=False):
        s = e["foret"].map(g.set_index("foret")["seuil"]).to_numpy()
        passe = scores[nom].to_numpy() >= s
        for foret in ("toutes", *sorted(set(e["foret"]))):
            ici = np.ones(len(e), bool) if foret == "toutes" else (e["foret"] == foret).to_numpy()
            b = bilan_porte(passe[ici], e[ici], heures[ici], W[:, ici])
            lignes.append({"variante": nom, "cible": cible, "foret": foret} | b)
    return pd.DataFrame(lignes)


def table_portes_kit(w: pd.DataFrame, e: pd.DataFrame, W: np.ndarray) -> pd.DataFrame:
    """Portes du kit à leur seuil par défaut, sur les fenêtres de 3 s : fenêtres arrêtées, et
    extraits positifs dont toutes les fenêtres positives sont arrêtées."""
    lignes = []
    un = np.ones(len(e))
    for porte, seuil in PORTES_KIT.items():
        w = w.assign(passe=w[porte] >= seuil)
        garde = w[(w["y"] == 1) & w["passe"]].groupby("extrait_id").size()
        passe = (e.index.isin(garde.index)) | (e["y"].to_numpy() == 0)
        b = bilan_porte(passe, e, un, W)
        lignes.append({
            "porte": porte, "seuil": seuil, "fenetres": len(w),
            "fenetres_arretees": float((~w["passe"]).mean()),
            "fenetres_positives_arretees": float((~w.loc[w["y"] == 1, "passe"]).mean()),
        } | {k: b[k] for k in ("positifs", "positifs_perdus", "part_perdue", "part_perdue_bas",
                               "part_perdue_haut")})  # fmt: skip
    return pd.DataFrame(lignes)


def table_candidates(w: pd.DataFrame, e: pd.DataFrame, k: int = CANDIDATES) -> pd.DataFrame:
    """Extraits positifs où une fenêtre positive est gardée quand on ne garde que `k` fenêtres :
    les plus hautes en PCEN, ou au hasard (loi hypergéométrique). Et l'AP de la tête sur elles :
    `score` est celui de la tête, hors tour ; au hasard, moyenne de 200 tirages."""
    from scipy.stats import hypergeom

    w = w.reset_index(drop=True)
    foret = e["foret"].to_numpy()

    def ap(lignes: np.ndarray) -> float:
        s = w.loc[lignes].groupby("extrait_id")["score"].max().reindex(e.index).to_numpy()
        return float(np.mean([
            C.ap(e["y"].to_numpy()[foret == f], s[foret == f]) for f in sorted(set(foret))
        ]))  # fmt: skip

    def premieres(cle: np.ndarray) -> np.ndarray:
        rang = pd.Series(cle).groupby(w["extrait_id"].to_numpy()).rank(
            ascending=False, method="first")  # fmt: skip
        return (rang <= k).to_numpy()

    g = w[w["extrait_id"].isin(e.index[e["y"] == 1])].groupby("extrait_id")
    n, pos = g.size(), g["y"].agg(lambda s: int((s == 1).sum()))
    garde = premieres(w["pcen"].to_numpy())
    trouve = w[garde & (w["y"] == 1)]["extrait_id"].nunique()
    rng = np.random.default_rng(C.SEED)
    hasard = np.mean([ap(premieres(rng.random(len(w)))) for _ in range(200)])
    commun = {"fenetres_gardees": float(garde.mean()), "positifs": len(n)}
    return pd.DataFrame([
        {"choix": "toutes les fenêtres", "positifs_retrouves": len(n), "ap_tete": ap(w["y"] > -9)}
        | commun | {"fenetres_gardees": 1.0},
        {"choix": "pic PCEN", "positifs_retrouves": trouve, "ap_tete": ap(garde)} | commun,
        {"choix": "au hasard", "ap_tete": hasard,
         "positifs_retrouves": float((1 - hypergeom.pmf(0, n, pos, np.minimum(k, n))).sum())}
        | commun,
    ])  # fmt: skip


# --- Mesures --------------------------------------------------------------------------------------


def mesurer(scores: pd.DataFrame, e: pd.DataFrame, W: np.ndarray):
    """(AP de chaque méthode et son intervalle, AP par forêt, AP moyenne de chaque tirage)."""
    from analyser import FORETS, ap_par_foret, intervalle

    y, foret = e["y"].to_numpy(), e["foret"].to_numpy()
    un = np.ones((1, len(e)))
    hasard = {f: float(y[foret == f].mean()) for f in FORETS}
    lignes, forets, tirees = [], [], {}
    for nom in scores:
        s = scores[nom].to_numpy(dtype=float)
        par = ap_par_foret(y, s, foret, un)[0]
        tirees[nom] = ap_par_foret(y, s, foret, W).mean(axis=1)
        bas, haut, n = intervalle(tirees[nom])
        lignes.append({"methode": nom, "ap": float(par.mean()), "bas": bas, "haut": haut,
                       "hasard": float(np.mean(list(hasard.values()))),
                       "tirages_valides": n})  # fmt: skip
        forets += [
            {"methode": nom, "foret": f, "ap": float(v), "hasard": hasard[f],
             "rappel_10pc_fa": C.rappel_a_fausses_alertes(y[foret == f], s[foret == f], 0.10)}
            for f, v in zip(FORETS, par, strict=True)
        ]  # fmt: skip
    return pd.DataFrame(lignes), pd.DataFrame(forets), tirees


def comparer(table: pd.DataFrame, tirees: dict, noms, base: str = "tete") -> pd.DataFrame:
    """Écarts appariés à `base`, corrigés ensemble par Holm."""
    from analyser import intervalle

    from kit.evaluation.evaluate import bootstrap_p, with_holm

    ap = table.set_index("methode")["ap"]
    lignes = []
    for nom in noms:
        d = tirees[nom] - tirees[base]
        bas, haut, _ = intervalle(d)
        lignes.append({"methode": nom, "face_a": base, "ecart": ap[nom] - ap[base], "bas": bas,
                       "haut": haut, "p": bootstrap_p(d)})  # fmt: skip
    return with_holm(pd.DataFrame(lignes))


def charger() -> tuple[pd.DataFrame, pd.DataFrame]:
    """(extraits avec vérité, lieux, strate et descripteurs ; fenêtres de BirdNET avec portes)."""
    f, _ = C.charger_dev(TETE)
    e = C.extraits_de(f).join(f.groupby("extrait_id")["strate"].first())
    d = pd.read_parquet(D.SORTIE / "descripteurs.parquet").set_index("extrait_id")
    if set(d.index) != set(e.index):
        raise SystemExit("descripteurs incomplets : relancer signal_descripteurs.py")
    w = pd.read_parquet(D.SORTIE / "fenetres.parquet").merge(
        f[["window_id", "y"]], on="window_id", validate="one_to_one"
    )
    return e.join(d), w


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--tetes", action="store_true", help="calculer les scores des têtes, et rien")
    ap.add_argument("--tirages", type=int, default=TIRAGES)
    args = ap.parse_args()
    import banc as B

    D.priorite_reduite()
    B.borner_les_fils(1)
    if args.tetes:
        for enc in (TETE, CONTROLE):
            t = scores_tete(enc)
            C.ecrire_atomique(D.SORTIE / f"tete_{enc}.parquet", lambda p, t=t: t.to_parquet(p))
        return

    from analyser import poids_des_tirages

    from kit.core.config import config_path, load_config

    cfg = load_config(detecteur="Blanci")
    con = C.connecter(config_path(cfg, "db"))
    e, w = charger()
    heures, couverture = heures_par_extrait(con, cfg, e)
    con.close()
    W = poids_des_tirages(e, args.tirages)
    tetes = {enc: pd.read_parquet(D.SORTIE / f"tete_{enc}.parquet") for enc in (TETE, CONTROLE)}
    scores, seuils = scores_par_tour(e, tetes[TETE])
    controle, _ = scores_par_tour(e, tetes[CONTROLE])
    table, forets, tirees = mesurer(scores, e, W)
    table_c, forets_c, tirees_c = mesurer(controle[["tete", *FUSIONS]], e, W)
    test = tetes[TETE][tetes[TETE]["role"] == "test"].set_index("window_id")["score"]
    w = w.assign(score=w["window_id"].map(test))
    comparaisons = comparer(table, tirees, FUSIONS)
    # décidé après les résultats : une description, sans correction ni test annoncé
    apres_coup = comparer(table, tirees, [SIGNAL_APPRIS])[["methode", "face_a", "ecart", "bas",
                                                           "haut"]]  # fmt: skip
    controles = comparer(table_c, tirees_c, FUSIONS).drop(columns=["p_holm", "significant_holm"])
    sorties = {
        "seuls": pd.concat([table.assign(encodeur=TETE), table_c.assign(encodeur=CONTROLE)]),
        "forets": pd.concat([forets.assign(encodeur=TETE), forets_c.assign(encodeur=CONTROLE)]),
        "portes": table_portes(scores, seuils, e, heures.to_numpy(), W),
        "seuils": seuils,
        "portes_kit": table_portes_kit(w, e, W),
        "candidates": table_candidates(w, e),
        "comparaisons": pd.concat([comparaisons.assign(encodeur=TETE),
                                   controles.assign(encodeur=CONTROLE)]),
        "apres_coup": apres_coup.assign(encodeur=TETE),
    }  # fmt: skip
    for nom, t in sorties.items():
        C.ecrire_atomique(D.SORTIE / f"{nom}.csv", lambda p, t=t: t.to_csv(p, index=False))
    C.ecrire_atomique(D.SORTIE / "scores.parquet",
                      lambda p: e[["y", "foret", "point"]].join(scores).to_parquet(p))  # fmt: skip
    resume = {
        "extraits": len(e), "positifs": int(e["y"].sum()),
        "points_positifs": int(e.loc[e["y"] == 1, "point"].nunique()),
        "tirages": args.tirages, "couverture": couverture,
        "calcul_ms_par_extrait": float(1000 * e["calcul_s"].median()),
        "lecture_ms_par_extrait": float(1000 * e["lecture_s"].median()),
        "correlation_tete": {n: float(scores[n].corr(scores["tete"], method="spearman"))
                             for n in VARIANTES},
    }  # fmt: skip
    C.ecrire_json(D.SORTIE / "resume.json", resume)
    for nom, t in sorties.items():
        print(f"\n== {nom}\n{t.round(3).to_string(index=False)}")
    print(json.dumps(resume, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
