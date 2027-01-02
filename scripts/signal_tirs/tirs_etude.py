"""Étape 3 : le signal seul, sa fusion avec Perch 2.0, les erreurs et les raccourcis.

    uv run --no-sync python scripts/signal_tirs/tirs_etude.py                    (2 minutes environ)

Protocole : PROTOCOLE.md. Un jeu tenu à l'écart à la fois ; AP par fichier, moyenne des quatre
jeux à poids égal ; intervalle par tirage avec remise des points dans chaque jeu (en savane, des
deux séances de tir et des trois dates d'orage : trop peu pour un intervalle de ce jeu seul).

Sorties (rapports/swarm-janvier/signal-tirs/) : `scores.parquet`, `ap.csv`, `jeux.csv`,
`comparaisons.csv`, `descriptif.csv`, `rappels.csv`, `raccourcis.csv`, `egalise.csv`,
`faux.csv`, `coefficients.csv`, `resume.json`.
"""

from __future__ import annotations

import json

import numpy as np
import pandas as pd
import tirs_descripteurs as D

TIRAGES, PAQUET = 2000, 200
APPRIS = tuple(d for d in D.DESCRIPTEURS if d != "energie")
COMPARAISONS = (("fusion_tout", "tete"), ("fusion_rangs", "tete"), ("logit_signal", "logit"))
REPERES = {"tete_birdnet24": "birdnet-bacpipe1.3.5", "tete_birdnet301": "birdnet_v3_0-3.0.1"}
PERTE_PERMISE = 0.02
FAUSSES_ALERTES = 0.10
SANS_INTERVALLE = ("savane",)  # deux séances de tir : un intervalle de ce jeu seul ne vaut rien


# --- Mesures --------------------------------------------------------------------------------------


def ap_ponderee(y: np.ndarray, s: np.ndarray, W: np.ndarray) -> np.ndarray:
    """AP pour chaque ligne de poids, ex æquo pris ensemble (même calcul que scikit-learn)."""
    y, s = np.asarray(y, float), np.asarray(s, float)
    W = np.atleast_2d(np.asarray(W, float))
    ordre = np.argsort(-s, kind="stable")
    fin = np.append(np.flatnonzero(np.diff(s[ordre])), len(s) - 1)
    vrais = np.cumsum(W[:, ordre] * y[ordre], axis=1)[:, fin]
    tous = np.cumsum(W[:, ordre], axis=1)[:, fin]
    with np.errstate(invalid="ignore", divide="ignore"):
        precision = np.where(tous > 0, vrais / tous, 0.0)
        ap = (precision * np.diff(vrais, axis=1, prepend=0.0)).sum(axis=1) / vrais[:, -1]
    return np.where((vrais[:, -1] > 0) & (tous[:, -1] > vrais[:, -1]), ap, np.nan)


def ap(y, s, w=None) -> float:
    return float(ap_ponderee(y, s, np.ones(len(y)) if w is None else w)[0])


def poids_des_tirages(t: pd.DataFrame, n: int = TIRAGES, graine: int = D.GRAINE) -> np.ndarray:
    """(n, fichiers) : points tirés avec remise, jeu par jeu, à part ceux qui ont un tir. Un jeu
    d'un seul point (Albufera) : ses fichiers sont tirés, classe par classe."""
    rng = np.random.default_rng(graine)
    W = np.zeros((n, len(t)), dtype=np.uint8)
    for _, g in t.reset_index(drop=True).groupby("jeu"):
        unite = g["point"] if g["point"].nunique() > 1 else g["recording_id"]
        avec = g["y"].groupby(unite).transform("max")
        for _, h in g.groupby(avec):
            code, noms = pd.factorize(unite.loc[h.index])
            fois = rng.multinomial(len(noms), np.full(len(noms), 1 / len(noms)), size=n)
            W[:, h.index] = fois[:, code]
    return W


def ap_des_jeux(t: pd.DataFrame, s: np.ndarray, W: np.ndarray) -> np.ndarray:
    """(tirages, jeux)."""
    y, jeu = t["y"].to_numpy(), t["jeu"].to_numpy()
    return np.column_stack([
        np.concatenate([ap_ponderee(y[jeu == j], s[jeu == j], W[a : a + PAQUET][:, jeu == j])
                        for a in range(0, len(W), PAQUET)])
        for j in D.JEUX
    ])  # fmt: skip


def bornes(v: np.ndarray) -> tuple[float, float]:
    return tuple(np.nanquantile(v, [0.025, 0.975]).tolist())


def rappel(y: np.ndarray, s: np.ndarray, part: float) -> tuple[float, np.ndarray]:
    """(rappel, fichiers signalés) au seuil qui laisse passer au plus `part` des négatifs."""
    neg = np.sort(s[y == 0])[::-1]
    signale = s > neg[int(part * len(neg))]
    return float(signale[y == 1].mean()), signale


# --- Scores ---------------------------------------------------------------------------------------


def poids_egaux(jeu: np.ndarray, y: np.ndarray) -> np.ndarray:
    """Chaque couple (jeu, classe) pèse autant ; moyenne 1."""
    cle = pd.Series(jeu).astype(str) + "|" + pd.Series(np.asarray(y)).astype(str)
    w = 1 / cle.map(cle.value_counts()).to_numpy()
    return w / w.mean()


def logistique(X, y, jeu, Z):
    """(marge sur Z, coefficients centrés-réduits) d'une logistique C = 1, jeux à poids égal."""
    from sklearn.linear_model import LogisticRegression
    from sklearn.preprocessing import StandardScaler

    w = poids_egaux(jeu, y)
    regle = StandardScaler().fit(X, sample_weight=w)
    m = LogisticRegression(C=1.0, max_iter=5000).fit(regle.transform(X), y, sample_weight=w)
    return m.decision_function(regle.transform(Z)), m.coef_[0]


def rangs(s: np.ndarray) -> np.ndarray:
    return pd.Series(s).rank(pct=True).to_numpy()


def charger() -> pd.DataFrame:
    f = D.fichiers_ranges()
    d = pd.concat([pd.read_parquet(D.SORTIE / f"descripteurs_{j}.parquet") for j in D.JEUX])
    t = f.merge(d, on="recording_id", validate="one_to_one")
    t = t.merge(pd.read_parquet(D.SORTIE / "logit.parquet"), on="recording_id",
                validate="one_to_one")  # fmt: skip
    if len(t) != len(f):
        raise SystemExit("descripteurs ou sortie de Perch incomplets")
    return t


def mesures(t: pd.DataFrame, appris: list[str]) -> np.ndarray:
    """Les sept descripteurs de `signal_appris`, le filtre adapté ne voyant que `appris`."""
    return np.column_stack([
        D.filtre_adapte(t, appris) if d == "filtre_adapte" else t[d].to_numpy() for d in APPRIS
    ])  # fmt: skip


def scores_par_tour(t: pd.DataFrame, tete: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(scores de chaque méthode, jeu noté jamais appris ; coefficients)."""
    y, jeu = t["y"].to_numpy(), t["jeu"].to_numpy()
    out = t[["energie", *(d for d in APPRIS if d != "filtre_adapte"), "logit",
             "logit_stock"]].copy()  # fmt: skip
    coefs = []
    for tour in D.JEUX:
        appris = [j for j in D.JEUX if j != tour]
        train, test = jeu != tour, jeu == tour
        X = mesures(t, appris)
        h = t["recording_id"].map(
            tete[tete["tour"] == tour].set_index("recording_id")["score"]
        ).to_numpy()  # fmt: skip
        if np.isnan(h).any():
            raise ValueError(f"{tour} : fichiers sans score de tête")
        signal, c1 = logistique(X[train], y[train], jeu[train], X[test])
        tout = np.column_stack([h, X])
        fusion, c2 = logistique(tout[train], y[train], jeu[train], tout[test])
        valeurs = {
            "filtre_adapte": X[test][:, APPRIS.index("filtre_adapte")], "signal_appris": signal,
            "tete": h[test], "fusion_tout": fusion,
            "fusion_rangs": rangs(h[test]) + rangs(signal),
            "logit_signal": rangs(t["logit"].to_numpy()[test]) + rangs(signal),
        }  # fmt: skip
        for nom, v in valeurs.items():
            out.loc[test, nom] = v
        coefs.append({"tour": tour, "modele": "signal_appris"} | dict(zip(APPRIS, c1, strict=True)))
        coefs.append({"tour": tour, "modele": "fusion_tout"}
                     | dict(zip(("tete", *APPRIS), c2, strict=True)))  # fmt: skip
    return out, pd.DataFrame(coefs)


# --- Raccourcis -----------------------------------------------------------------------------------


def raccourcis_appris(t: pd.DataFrame, plis: int = 5) -> np.ndarray:
    """Probabilité de tir d'une forêt d'arbres sur les seuls raccourcis (sans la durée), validée
    dans chaque jeu par point (par fichier s'il n'a qu'un point)."""
    from sklearn.ensemble import RandomForestClassifier
    from sklearn.model_selection import StratifiedGroupKFold

    colonnes = [r for r in D.RACCOURCIS if r != "duree"]
    out = np.full(len(t), np.nan)
    for j in D.JEUX:
        ici = np.flatnonzero(t["jeu"] == j)
        g = t.iloc[ici]
        unite = g["point"] if g["point"].nunique() > 1 else g["recording_id"]
        X, y = g[colonnes].to_numpy(), g["y"].to_numpy()
        n = min(plis, *(unite[y == c].nunique() for c in (0, 1)))
        for a, b in StratifiedGroupKFold(n, shuffle=True, random_state=0).split(X, y, unite):
            m = RandomForestClassifier(300, min_samples_leaf=5, class_weight="balanced",
                                       random_state=0, n_jobs=2).fit(X[a], y[a])  # fmt: skip
            out[ici[b]] = m.predict_proba(X[b])[:, 1]
    return out


def poids_a_raccourci_egal(y: np.ndarray, r: np.ndarray, classes: int = 5) -> np.ndarray:
    """Poids des fichiers d'un jeu : les négatifs prennent la répartition des tirs dans les
    classes du raccourci `r` (quantiles des tirs), au même poids total. Une classe de tirs sans
    négatif ne peut pas être comparée : poids 0."""
    bords = np.unique(np.quantile(r[y == 1], np.linspace(0, 1, classes + 1)[1:-1]))
    c = np.searchsorted(bords, r, side="right")
    w = np.zeros(len(y))
    for k in np.unique(c):
        pos, neg = (c == k) & (y == 1), (c == k) & (y == 0)
        if pos.any() and neg.any():
            w[pos] = 1.0
            w[neg] = pos.sum() / neg.sum()
    garde = w[y == 1].sum()
    w[y == 0] *= (y == 0).sum() * garde / (y == 1).sum() / max(garde, 1)
    return w


# --- Programme ------------------------------------------------------------------------------------


def comparer(t, tirees, par_jeu, paires) -> pd.DataFrame:
    from kit.evaluation.evaluate import bootstrap_p

    lignes = []
    for a, b in paires:
        d = tirees[a].mean(axis=1) - tirees[b].mean(axis=1)
        bas, haut = bornes(d)
        ecarts = par_jeu[a] - par_jeu[b]
        lignes.append({"methode": a, "face_a": b, "ecart": ecarts.mean(), "bas": bas, "haut": haut,
                       "p": bootstrap_p(d)} | {f"ecart_{j}": v for j, v in
                                               zip(D.JEUX, ecarts, strict=True)})  # fmt: skip
    return pd.DataFrame(lignes)


def main() -> None:
    from kit.evaluation.evaluate import with_holm

    t = charger()
    y, jeu = t["y"].to_numpy(), t["jeu"].to_numpy()
    tete = pd.read_parquet(D.SORTIE / f"tete_{D.ENCODEUR}.parquet")
    scores, coefs = scores_par_tour(t, tete)
    for nom, enc in REPERES.items():
        r = pd.read_parquet(D.SORTIE / f"tete_{enc}.parquet")
        scores[nom] = t["recording_id"].map(
            r[r["role"] == "test"].set_index("recording_id")["score"])  # fmt: skip
    noms = [*D.DESCRIPTEURS, "signal_appris", "logit", "logit_stock", "tete", "fusion_tout",
            "fusion_rangs", "logit_signal", *REPERES]  # fmt: skip
    W = poids_des_tirages(t)
    un = np.ones((1, len(t)))
    raccourci = raccourcis_appris(t)
    egal = np.zeros(len(t))
    for j in D.JEUX:
        egal[jeu == j] = poids_a_raccourci_egal(y[jeu == j], raccourci[jeu == j])

    resume_ap, jeux, egalise, rappels, tirees, par_jeu = [], [], [], [], {}, {}
    distance = D.tirs_de_savane(t)["distance"].reindex(t.index)
    signales = {}
    for nom in noms:
        s = scores[nom].to_numpy(float)
        tirees[nom], par_jeu[nom] = ap_des_jeux(t, s, W), ap_des_jeux(t, s, un)[0]
        bas, haut = bornes(tirees[nom].mean(axis=1))
        resume_ap.append({"methode": nom, "ap": par_jeu[nom].mean(), "bas": bas, "haut": haut})
        e = ap_des_jeux(t, s, egal[None])[0]
        for k, j in enumerate(D.JEUX):
            b, h = (np.nan,) * 2 if j in SANS_INTERVALLE else bornes(tirees[nom][:, k])
            ici = jeu == j
            r, signale = rappel(y[ici], s[ici], FAUSSES_ALERTES)
            signales.setdefault(nom, np.zeros(len(t), bool))[ici] = signale
            jeux.append({"methode": nom, "jeu": j, "ap": par_jeu[nom][k], "bas": b, "haut": h,
                         "hasard": y[ici].mean(), "rappel_10pc": r})  # fmt: skip
            pds = egal[ici]
            egalise.append({"methode": nom, "jeu": j, "ap": par_jeu[nom][k], "ap_egal": e[k],
                            "hasard_egal": pds[y[ici] == 1].sum() / pds.sum(),
                            "tirs_compares": int((pds[y[ici] == 1] > 0).sum())})  # fmt: skip
        for d, g in t.groupby(distance):
            rappels.append({"methode": nom, "selon": "distance", "jeu": "savane", "valeur": int(d),
                            "tirs": len(g), "rappel": signales[nom][g.index].mean()})  # fmt: skip
        classe = pd.cut(t["rapport_fond"], [-np.inf, 10, 20, 30, np.inf], labels=[0, 10, 20, 30])
        for (j, c), g in t[t["y"] == 1].groupby(["jeu", classe], observed=True):
            rappels.append({"methode": nom, "selon": "rapport_fond", "jeu": j, "valeur": int(c),
                            "tirs": len(g), "rappel": signales[nom][g.index].mean()})  # fmt: skip

    comparaisons = with_holm(comparer(t, tirees, par_jeu, COMPARAISONS))
    ecarts = comparaisons[[f"ecart_{j}" for j in D.JEUX]].min(axis=1)
    comparaisons["retenue"] = (comparaisons["significant_holm"] & (comparaisons["ecart"] > 0)
                               & (ecarts >= -PERTE_PERMISE))  # fmt: skip
    descriptif = comparer(t, tirees, par_jeu, [
        ("signal_appris", "logit"), ("signal_appris", "tete"), ("tete", "logit"),
        ("fusion_tout", "logit"), ("logit", "logit_stock"),
    ]).drop(columns="p")  # fmt: skip

    lignes = []
    for nom in D.RACCOURCIS:
        s = t[nom].to_numpy(float)
        a, b = ap_des_jeux(t, s, un)[0], ap_des_jeux(t, -s, un)[0]
        lignes += [{"raccourci": nom, "jeu": j, "ap": max(x, z), "sens": "haut" if x >= z else
                    "bas", "hasard": y[jeu == j].mean()}
                   for j, x, z in zip(D.JEUX, a, b, strict=True)]  # fmt: skip
    for j, v in zip(D.JEUX, ap_des_jeux(t, raccourci, un)[0], strict=True):
        lignes.append({"raccourci": "raccourcis_appris", "jeu": j, "ap": v, "sens": "",
                       "hasard": y[jeu == j].mean()})  # fmt: skip

    faux = []
    for nom in ("signal_appris", "logit", "tete"):
        for j in D.JEUX:
            neg = t[(jeu == j) & (y == 0)].index
            pire = scores.loc[neg, nom].sort_values(ascending=False).index[:20]
            faux.append(t.loc[pire, ["recording_id", "path", "jeu", "site", "point",
                                     *D.SIMPLES]].assign(
                detecteur=nom, rang=range(1, len(pire) + 1), score=scores.loc[pire, nom]))
    tables = {
        "ap": pd.DataFrame(resume_ap), "jeux": pd.DataFrame(jeux), "comparaisons": comparaisons,
        "descriptif": descriptif, "rappels": pd.DataFrame(rappels),
        "raccourcis": pd.DataFrame(lignes), "egalise": pd.DataFrame(egalise),
        "faux": pd.concat(faux), "coefficients": coefs,
    }  # fmt: skip
    for nom, table in tables.items():
        D.ecrire(D.SORTIE / f"{nom}.csv", table)
        if nom != "faux":
            print(f"\n== {nom}\n{table.round(3).to_string(index=False)}")
    D.ecrire(D.SORTIE / "scores.parquet", pd.concat([
        t[["recording_id", "jeu", "point", "site", "y"]], scores[noms],
        pd.Series(raccourci, name="raccourcis_appris"), pd.Series(egal, name="poids_egal"),
    ], axis=1))  # fmt: skip

    communs = {}
    for j in D.JEUX:
        tirs, neg = (jeu == j) & (y == 1), (jeu == j) & (y == 0)
        a, b = signales["signal_appris"], signales["logit"]
        communs[j] = {
            "tirs": int(tirs.sum()), "rates_signal": int((~a & tirs).sum()),
            "rates_logit": int((~b & tirs).sum()), "rates_deux": int((~a & ~b & tirs).sum()),
            "faux_signal": int((a & neg).sum()), "faux_logit": int((b & neg).sum()),
            "faux_deux": int((a & b & neg).sum()),
        }  # fmt: skip
    orages = {
        nom: pd.Series(signales[nom]).groupby(
            t["path"].str.extract(r"savane-storm-(.+)-segment")[0]).mean().to_dict()
        for nom in ("signal_appris", "logit", "tete")
    }  # fmt: skip
    resume = {
        "fichiers": len(t), "tirs": int(y.sum()), "points": int(t["point"].nunique()),
        "tirages": TIRAGES, "erreurs_communes": communs, "fausses_alertes_par_orage": orages,
        "calcul_ms_par_fichier": float(1000 * t["calcul_s"].median()),
        "correlation_signal_logit": {j: float(scores.loc[jeu == j, "signal_appris"].corr(
            scores.loc[jeu == j, "logit"], method="spearman")) for j in D.JEUX},
    }  # fmt: skip
    (D.SORTIE / "resume.json").write_text(
        json.dumps(resume, indent=1, ensure_ascii=False), encoding="utf-8")  # fmt: skip
    print(json.dumps(resume, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
