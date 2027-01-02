"""Le score d'un détecteur bouge-t-il avec le nombre « pluie » ? Protocole : PROTOCOLE.md.

    uv run --no-sync python scripts/covariable_pluie/covariable_etude.py [--projets Kwata …]

`--projets` ne refait que ces projets et garde les lignes des autres dans les tableaux déjà écrits ;
la correction des six tests est toujours refaite en entier.

Lit les tables de covariable.py (<sortie>/Gunshot, Kwata, Blanci), les scores par fichier de
comparer.py, ceux de scripts/erreurs_detecteur/ et les niveaux de scripts/signal_pluie/. Rien n'est
lu de test_v1. « Groupe » : ce que la base range comme point d'écoute, un vrai lieu pour A. blanci
seulement (Belize : un jour ; Vietnam : un enregistrement). La Savane fait exception : ses 18 noms
de la base sont ramenés aux deux séances de tir et aux trois dates d'orage, et elle seule n'a pas
d'intervalle.
Écrit un CSV par tableau dans <sortie>/etude/, non versionné : A. blanci y est agrégé, ses campagnes
n'y ont que des numéros.
"""

from __future__ import annotations

import argparse
import sqlite3
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
SORTIE = ROOT / "rapports" / "swarm-janvier" / "covariable-pluie"
NIVEAUX = ROOT / "rapports" / "swarm-janvier" / "signal-pluie"
ERREURS = ROOT / "rapports" / "autonomie-noel" / "erreurs"
DETECTEURS = Path("F:/data/detecteurs")

GRAINE, TIRAGES = 20270101, 5000
MIN_SONS, MIN_GROUPES = 10, 3
ALERTES = 0.10  # part des sons sans la cible au-dessus du seuil descriptif
COVARIABLES = ("rain", "niveau")
TEST = ("birdnet24", "rain")  # le seul couple testé
MODELES = {  # nom long de comparer.py (début) : nom court
    "BirdNET 2.4 + logistic (jeu": "birdnet24",
    "BirdNET 3.0.1 + logistic (jeu": "birdnet3",
    "Perch 2.0 + logistic (jeu": "perch",
}
DIRECT = {"Gunshot": "Perch 2.0, logit Gunshot", "Kwata": "Perch 2.0, max de Ateles"}
SIMULATIONS, COUVERTURES, TIRAGES_COUVERTURE = 10_000, 1000, 1000
# façon de comparer : colonne dont on retire la moyenne des rangs. Les moments ne sont connus que
# pour le Belize et A. blanci ; une strate sans eux ne compte pas dans ces façons.
FACONS = {"toute": None, "dans_point": "point", "dans_heure": "tranche", "dans_mois": "mois",
          "dans_saison": "saison", "dans_periode_heure": "periode_heure",
          "dans_point_heure": "point_heure"}  # fmt: skip
MOMENTS = ("tranche", "mois", "saison", "periode_heure", "point_heure")
CLASSES = {0: "sans la cible", 1: "avec la cible"}
PROJETS = ("Gunshot", "Kwata", "Blanci")
# tableaux qui ne portent que sur Gunshot : aucun autre projet à y garder
TABLES_GUNSHOT = ("par_groupe",)
# trois dates d'orage, deux séances de tir : pas d'intervalle pour elle seule (décision n° 336)
SANS_INTERVALLE = ("savane",)
DIXIEMES_DES = 100  # sons au moins dans une strate pour la couper en dixièmes
# Seul extrait sans lieu du Tierstimmenarchiv dont la bande d'origine n'est pas déjà dans le jeu.
SANS_ORIGINAL = "TSA-1297-"


# --- Données : une ligne par son, colonnes strate, groupe, point, y, n, rain, niveau, scores ------


def _rain(projet: str) -> pd.DataFrame:
    t = pd.read_csv(SORTIE / projet / "enregistrements.csv", dtype={"recording_id": str})
    return t[t["source"] == "rain"].set_index("recording_id")


def moments_belize(noms: pd.Series) -> pd.DataFrame:
    """Jour, mois et tranche de trois heures des clips du Belize, d'après l'horodatage hexadécimal
    de leur nom (UTC ; l'heure locale, UTC-6, garde les mêmes tranches). La base ne date qu'une
    partie des clips, avec les mêmes heures ; le nom les date tous."""
    hexa = noms.str.extract(r"(?i)-(?:gunshot|background)-([0-9a-f]{8})")[0]
    d = pd.to_datetime([int(h, 16) for h in hexa], unit="s", utc=True)
    t = pd.DataFrame({"mois": d.strftime("%Y-%m"), "tranche": (d.hour // 3).astype(str),
                      "jour": d.strftime("%Y-%m-%d")}, index=noms.index)  # fmt: skip
    t["periode_heure"] = t["mois"] + "/" + t["tranche"]
    t["point_heure"] = t["jour"] + "/" + t["tranche"]
    return t.drop(columns="jour")


def _noms(projet: str) -> pd.Series:
    base = DETECTEURS / projet / "data/db/detecteur.sqlite"
    con = sqlite3.connect(f"{base.as_uri()}?mode=ro&immutable=1", uri=True)
    try:
        return pd.read_sql_query("SELECT recording_id, path FROM recordings", con,
                                 index_col="recording_id")["path"]  # fmt: skip
    finally:
        con.close()


def charger_public(projet: str) -> pd.DataFrame:
    c = pd.read_parquet(DETECTEURS / projet / "data/reports/comparaison/fichiers.parquet")
    un = c.drop_duplicates("recording_id").set_index("recording_id")
    t = pd.DataFrame({"strate": un["jeu"], "groupe": un["point"], "point": un["point"],
                      "y": un["y"].astype(int)})  # fmt: skip
    for debut, court in {**MODELES, DIRECT[projet]: "perch_direct"}.items():
        ici = c[c["concurrent"].str.startswith(debut)]
        if ici["concurrent"].nunique() != 1:
            raise ValueError(f"{projet} : « {debut} » désigne {ici['concurrent'].unique()}")
        t[court] = ici.set_index("recording_id")["score"]
    r = _rain(projet)
    t["rain"], t["n"] = r["moyenne"], r["fenetres"]
    m = pd.read_parquet(NIVEAUX / f"mesures_{projet}.parquet")
    t["niveau"] = m.groupby("recording_id")["psd1"].mean()
    if projet == "Kwata":
        t = sans_copies(t, _noms(projet))
    if projet == "Gunshot":
        belize = t.index[t["strate"] == "belize"]
        t = t.join(moments_belize(_noms(projet).loc[belize]))
    return _complet(projet, t)


def sans_copies(t: pd.DataFrame, noms: pd.Series) -> pd.DataFrame:
    """Retire les extraits montés du Tierstimmenarchiv (fiches sans lieu, rangées sous nan/nan) dont
    la bande d'origine est déjà dans le jeu : décision n° 301 et jeux-importes.md."""
    chemins = noms.loc[t.index]
    copie = chemins.str.startswith("tierstimmenarchiv/nan/nan/") & ~chemins.str.contains(
        SANS_ORIGINAL, regex=False)  # fmt: skip
    print(f"{copie.sum()} extraits montés du Tierstimmenarchiv écartés (copies)")
    return t[~copie]


def regrouper_savane(t: pd.DataFrame) -> pd.DataFrame:
    """La base garde 18 groupes en Savane (arme et distance, ou fichier d'orage) pour deux séances
    de tir et trois dates d'orage : les mêmes tirs ont été pris à 10 et 50 m, à 150 et 350 m
    (documentation/tirs-pluie-kwata/jeux-importes.md). Rend la table avec ces cinq groupes."""
    t = t.copy()
    ici = t["strate"] == "savane"
    g = t.loc[ici, "groupe"]
    date = g.str.extract(r"(\d+)oct")[0]
    metres = pd.to_numeric(g.str.extract(r"(\d+)m$")[0])
    if (date.isna() & metres.isna()).any():
        raise ValueError(f"groupes inconnus : {g[date.isna() & metres.isna()].unique()}")
    tirs = metres.lt(100).map({True: "tirs-pres", False: "tirs-loin"})
    t.loc[ici, "groupe"] = ("orage-" + date).where(date.notna(), tirs)
    return t


def sans_intervalle(t: pd.DataFrame) -> pd.DataFrame:
    """Vide les bornes et la p des jeux trop pauvres en groupes pour en donner de croyables. Ils
    gardent leur place dans la moyenne, tirés par groupe entier."""
    vides = [c for c in ("bas", "haut", "p") if c in t]
    t.loc[t["strate"].isin(SANS_INTERVALLE), vides] = np.nan
    return t


def rain_des_extraits(fenetres: pd.DataFrame, e: pd.DataFrame) -> pd.DataFrame:
    """Moyenne et nombre des fenêtres entières dans chaque extrait (index extrait_id)."""
    m = fenetres.merge(e[["extrait_id", "recording_id", "start_s", "end_s"]], on="recording_id")
    dedans = (m["offset_s"] >= m["start_s"] - 0.01) & (
        m["offset_s"] + m["dur_s"] <= m["end_s"] + 0.01)  # fmt: skip
    return m[dedans].groupby("extrait_id")["valeur"].agg(rain="mean", n="size")


def charger_blanci() -> pd.DataFrame:
    e = pd.read_parquet(ERREURS / "extraits.parquet")
    f = pd.read_parquet(SORTIE / "Blanci" / "fenetres.parquet")
    e = e[e["recording_id"].isin(f["recording_id"])]
    if (e["niveau"] != "entrainement").any() or not e["file"].isin(["lot1", "lot2"]).all():
        raise SystemExit("extrait hors de lot1 et lot2, ou sur un point de test : arrêt")
    seul = e.groupby("campagne")["point"].transform("nunique") == 1
    t = pd.DataFrame({
        "strate": [f"campagne {k + 1}" for k in pd.factorize(e["campagne"], sort=True)[0]],
        "groupe": e["point"].where(~seul, e["jour"].astype(str)).to_numpy(),
        "point": e["point"].to_numpy(), "y": e["y_extrait"].astype(int).to_numpy(),
        "tranche": (e["heure"] // 3).astype(int).astype(str).to_numpy(),  # heure locale
        "mois": e["jour"].astype(str).str[:7].to_numpy(),
        # la saison du plan, écrite dans la strate de tirage en 2023 ; une seule période en 2026
        "saison": e["strate"].str.rsplit("/", n=1).str[0].to_numpy(),
    }, index=e["extrait_id"].to_numpy())  # fmt: skip
    t["periode_heure"] = t["saison"] + "/" + t["tranche"]
    t = t.join(rain_des_extraits(f, e))
    for stock, court in (("birdnet-bacpipe1.3.5", "birdnet24"), ("perch_v2-bacpipe1.3.5", "perch")):
        s = pd.read_parquet(ERREURS / f"scores_{stock}.parquet")
        t[court] = s[s["role"] == "test"].groupby("extrait_id")["score"].max()
    m = pd.read_parquet(NIVEAUX / "mesures_Blanci.parquet")
    t["niveau"] = m.groupby("recording_id")["psd1"].mean()  # recording_id : l'extrait, ici
    return _complet("Blanci", t)


def _complet(projet: str, t: pd.DataFrame) -> pd.DataFrame:
    t = t.copy()
    valeurs = t.drop(columns=[c for c in MOMENTS if c in t])
    trous = valeurs.isna().any(axis=1)
    if trous.any():
        print(f"{projet} : {trous.sum()} sons sur {len(t)} sans toutes les valeurs, écartés "
              f"({valeurs.isna().sum()[lambda s: s > 0].to_dict()})")  # fmt: skip
    return t[~trous]


# --- Mesure ---------------------------------------------------------------------------------------


def tirer(k: int, rng: np.random.Generator, n: int = TIRAGES) -> np.ndarray:
    """(n + 1, k) : combien de fois chaque groupe est pris ; la première ligne est l'échantillon."""
    return np.vstack([np.ones(k), rng.multinomial(k, np.full(k, 1 / k), size=n)])


def correlations(
    score: np.ndarray, pluie: np.ndarray, duree: np.ndarray, groupes: np.ndarray, W: np.ndarray,
    points: np.ndarray | None = None,
) -> np.ndarray:  # fmt: skip
    """Corrélation des rangs de `score` et `pluie`, effet du rang de `duree` retiré, pour chaque
    ligne de `W` (tirages, groupes). `points` : à l'intérieur de chaque point seulement (moyenne du
    point retirée). Les sommes par groupe suffisent : un tirage est un produit de matrices."""
    from scipy.stats import rankdata

    X = np.column_stack([rankdata(v) for v in (score, pluie, duree)]) / len(score)
    X -= X.mean(axis=0)
    if points is not None:
        X -= pd.DataFrame(X).groupby(points).transform("mean").to_numpy()
    code = np.unique(groupes, return_inverse=True)[1]
    k = W.shape[1]

    def sommes(v: np.ndarray) -> np.ndarray:
        return W @ np.bincount(code, weights=v, minlength=k)

    n, m = sommes(np.ones(len(X))), [sommes(X[:, i]) for i in range(3)]

    def cov(i: int, j: int) -> np.ndarray:
        return sommes(X[:, i] * X[:, j]) / n - m[i] * m[j] / n**2

    ss, pp, sp, dd, sd, pd_ = (cov(*ij) for ij in ((0, 0), (1, 1), (0, 1), (2, 2), (0, 2), (1, 2)))
    varie = dd > 1e-9  # durées toutes égales : rien à retirer
    with np.errstate(invalid="ignore", divide="ignore"):
        inv = np.where(varie, 1 / dd, 0.0)
        a, b = ss - sd**2 * inv, pp - pd_**2 * inv
        return np.where((a > 1e-9) & (b > 1e-9), (sp - sd * pd_ * inv) / np.sqrt(a * b), np.nan)


def bilan(t: np.ndarray) -> tuple[float, float, float, float]:
    """(valeur, borne basse, borne haute à 95 %, p des deux côtés contre 0) ; `t[0]` est
    l'échantillon. Vide si plus d'un tirage sur dix n'a pas de valeur."""
    b = t[1:][np.isfinite(t[1:])]
    if len(b) < 0.9 * (len(t) - 1):
        return float(t[0]), float("nan"), float("nan"), float("nan")
    p = 2 * (1 + min((b <= 0).sum(), (b >= 0).sum())) / (len(b) + 1)
    return float(t[0]), *(float(q) for q in np.percentile(b, (2.5, 97.5))), min(1.0, float(p))


def strates_jugees(t: pd.DataFrame, y: int) -> list[str]:
    g = t[t["y"] == y].groupby("strate")["groupe"].agg(["size", "nunique"])
    return sorted(g.index[(g["size"] >= MIN_SONS) & (g["nunique"] >= MIN_GROUPES)])


def liens(projet: str, t: pd.DataFrame, modeles: list[str]) -> pd.DataFrame:
    """Une ligne par classe, modèle, nombre « pluie », façon (`FACONS`) et strate, plus
    « moyenne » : les strates à poids égal."""
    lignes = []
    for y, classe in CLASSES.items():
        strates = strates_jugees(t, y)
        donnees = {s: t[(t["y"] == y) & (t["strate"] == s)] for s in strates}
        rng = np.random.default_rng(GRAINE + y)
        W = {s: tirer(d["groupe"].nunique(), rng) for s, d in donnees.items()}
        for m in modeles:
            for c in COVARIABLES:
                for facon, colonne in FACONS.items():
                    if colonne and colonne not in t:
                        continue
                    par = []
                    # sans moment connu, la strate ne compte pas dans cette façon
                    connues = [s for s in strates
                               if not colonne or donnees[s][colonne].notna().all()]  # fmt: skip
                    for s in connues:
                        d = donnees[s]
                        points = d[colonne].to_numpy() if colonne else None
                        par.append(correlations(*(d[x].to_numpy(float) for x in (m, c, "n")),
                                                d["groupe"].to_numpy(), W[s], points))  # fmt: skip
                    if not par:
                        continue
                    # un point par son : plus rien ne varie dans un point, la strate ne compte pas
                    utiles = [(s, b) for s, b in zip(connues, par, strict=True)
                              if np.isfinite(b[0])]  # fmt: skip
                    tous = [*utiles]
                    if utiles:
                        tous.append(("moyenne", np.mean([b for _, b in utiles], axis=0)))
                    for s, b in tous:
                        d = donnees[s] if s != "moyenne" else pd.concat(
                            [donnees[x] for x, _ in utiles])  # fmt: skip
                        lignes.append((projet, classe, m, c, facon, s, len(d),
                                       d.groupby("strate")["groupe"].nunique().sum(), len(utiles),
                                       *bilan(b)))  # fmt: skip
    return pd.DataFrame(lignes, columns=[
        "projet", "classe", "modele", "pluie", "facon", "strate", "sons", "groupes", "strates",
        "lien", "bas", "haut", "p"])  # fmt: skip


def tiers(projet: str, t: pd.DataFrame, modeles: list[str]) -> pd.DataFrame:
    """Part des sons au-dessus du seuil descriptif dans le tiers haut du nombre « pluie » et dans
    les deux autres ; intervalle de la différence. Une ligne par strate, puis « moyenne », à poids
    égal. `max_groupe` : alertes du tiers haut venues d'un seul groupe."""
    lignes = []
    jugees = strates_jugees(t, 0)
    for y, classe in CLASSES.items():
        strates = [s for s in jugees if s in strates_jugees(t, y)]
        rng = np.random.default_rng(GRAINE + 10 + y)
        W = {s: tirer(t.loc[t["strate"] == s, "groupe"].nunique(), rng) for s in strates}
        for m in modeles:
            for c in COVARIABLES:
                par = []
                for s in strates:
                    d = t[t["strate"] == s]
                    seuil = np.quantile(d.loc[d["y"] == 0, m], 1 - ALERTES)
                    fort = (d[c].rank(pct=True) > 2 / 3).to_numpy()
                    ici, alerte = (d["y"] == y).to_numpy(), (d[m] > seuil).to_numpy()
                    code = np.unique(d["groupe"], return_inverse=True)[1]
                    k = W[s].shape[1]
                    comptes = [np.bincount(code, weights=v.astype(float), minlength=k)
                               for v in (ici & fort & alerte, ici & fort, ici & ~fort & alerte,
                                         ici & ~fort)]  # fmt: skip
                    sommes = [W[s] @ v for v in comptes]
                    if min(sommes[1][0], sommes[3][0]) < 1:
                        continue
                    with np.errstate(invalid="ignore", divide="ignore"):
                        par.append((s, np.array([int(x[0]) for x in sommes]),
                                    int(comptes[0].max()), sommes[0] / sommes[1],
                                    sommes[2] / sommes[3]))  # fmt: skip
                if par:
                    _, effectifs, plus, hauts, restes = zip(*par, strict=True)
                    par.append(("moyenne", sum(effectifs), max(plus), np.mean(hauts, axis=0),
                                np.mean(restes, axis=0)))  # fmt: skip
                for s, n, mx, h, r in par:
                    lignes.append((projet, classe, m, c, s, len(par) - 1, *n, mx, h[0], r[0],
                                   *bilan(h - r)[:3]))  # fmt: skip
    return pd.DataFrame(lignes, columns=[
        "projet", "classe", "modele", "pluie", "strate", "strates", "alertes_haut", "sons_haut",
        "alertes_reste", "sons_reste", "max_groupe", "part_haut", "part_reste", "difference",
        "bas", "haut"])  # fmt: skip


def courbe(projet: str, t: pd.DataFrame, modeles: list[str]) -> tuple[pd.DataFrame, pd.DataFrame]:
    """La forme du lien, que la corrélation de tout le classement cache. Deux tables.

    Moitiés : dans chaque strate et classe, le lien refait (rangs compris) parmi les sons au nombre
    « pluie » bas, puis haut, et leur différence ; « moyenne » : strates à poids égal. Dixièmes : le
    rang moyen du score (0 à 1, 0,5 = le milieu) et la part des 10 % de scores les plus hauts, par
    dixième croissant du nombre, durée non retirée."""
    moities, dixiemes = [], []
    for y, classe in CLASSES.items():
        rng = np.random.default_rng(GRAINE + 30 + y)
        donnees = {s: t[(t["y"] == y) & (t["strate"] == s)] for s in strates_jugees(t, y)}
        W = {s: tirer(d["groupe"].nunique(), rng) for s, d in donnees.items()}
        for m in modeles:
            for c in COVARIABLES:
                for facon, colonne in FACONS.items():
                    if colonne and colonne not in t:
                        continue
                    par = []
                    for s, d in donnees.items():
                        if colonne and d[colonne].isna().any():
                            continue
                        haut = (d[c].rank(pct=True) > 0.5).to_numpy()
                        tous = np.unique(d["groupe"])
                        liens_, n = [], []
                        for ici in (d[~haut], d[haut]):
                            la = np.isin(tous, ici["groupe"].unique())
                            if len(ici) < MIN_SONS or la.sum() < MIN_GROUPES:
                                break
                            points = ici[colonne].to_numpy() if colonne else None
                            with np.errstate(invalid="ignore", divide="ignore"):  # moitié vide
                                liens_.append(correlations(
                                    *(ici[x].to_numpy(float) for x in (m, c, "n")),
                                    ici["groupe"].to_numpy(), W[s][:, la], points))  # fmt: skip
                            n += [len(ici), int(la.sum())]
                        if len(liens_) == 2 and all(np.isfinite(b[0]) for b in liens_):
                            par.append((s, n, *liens_))
                    if par:
                        _, n, bas, haut = zip(*par, strict=True)
                        par.append(("moyenne", np.sum(n, axis=0), np.mean(bas, axis=0),
                                    np.mean(haut, axis=0)))  # fmt: skip
                    for s, n, bas, haut in par:
                        for nom, k, b in (("basse", 0, bas), ("haute", 2, haut),
                                          ("haute - basse", None, haut - bas)):  # fmt: skip
                            effectifs = (n[k], n[k + 1]) if k is not None else (sum(n[::2]), "")
                            moities.append((projet, classe, m, c, facon, s, nom, *effectifs,
                                            len(par) - 1, *bilan(b)[:3]))  # fmt: skip
                for s, d in donnees.items():
                    if len(d) < DIXIEMES_DES:
                        continue
                    rang = d[m].rank(pct=True).to_numpy()
                    dixieme = np.ceil(d[c].rank(pct=True).to_numpy() * 10 - 1e-9).astype(int)
                    code = np.unique(d["groupe"], return_inverse=True)[1]
                    for q in range(1, 11):
                        ici = dixieme == q
                        k = W[s].shape[1]
                        nq = W[s] @ np.bincount(code, weights=ici.astype(float), minlength=k)
                        with np.errstate(invalid="ignore", divide="ignore"):
                            b = W[s] @ np.bincount(code, weights=ici * rang, minlength=k) / nq
                        if not ici.any():  # beaucoup de nombres égaux
                            continue
                        dixiemes.append((projet, classe, m, c, s, q, ici.sum(),
                                         len(np.unique(code[ici])), *bilan(b)[:3],
                                         float((rang[ici] > 1 - ALERTES).mean())))  # fmt: skip
    return (
        pd.DataFrame(moities, columns=[
            "projet", "classe", "modele", "pluie", "facon", "strate", "moitie", "sons", "groupes",
            "strates", "lien", "bas", "haut"]),
        pd.DataFrame(dixiemes, columns=[
            "projet", "classe", "modele", "pluie", "strate", "dixieme", "sons", "groupes",
            "rang_score", "bas", "haut", "part_scores_hauts"]),
    )  # fmt: skip


def par_groupe(projet: str, t: pd.DataFrame, m: str = TEST[0], c: str = TEST[1]) -> pd.DataFrame:
    """Le lien dans chaque groupe pris seul, sons sans la cible, pour les strates de 10 groupes au
    plus : tous ses sons, puis ceux qui tombent dans la moitié basse ou haute de la strate. Dit si
    le lien d'une strate se retrouve dans ses groupes ou les oppose entre eux. Sans intervalle."""
    lignes = []
    for s in strates_jugees(t, 0):
        d = t[(t["y"] == 0) & (t["strate"] == s)]
        if d["groupe"].nunique() > 10:
            continue
        haut = d[c].rank(pct=True) > 0.5
        for k, (_, g) in enumerate(d.groupby("groupe"), 1):  # un numéro, pas le nom
            for nom, ici in (("toutes", g), ("basse", g[~haut[g.index]]),
                             ("haute", g[haut[g.index]])):  # fmt: skip
                lien = float("nan")
                if len(ici) >= MIN_SONS:
                    lien = correlations(*(ici[x].to_numpy(float) for x in (m, c, "n")),
                                        np.zeros(len(ici)), np.ones((1, 1)))[0]  # fmt: skip
                lignes.append((projet, m, c, s, k, nom, len(ici), lien))
    return pd.DataFrame(lignes, columns=[
        "projet", "modele", "pluie", "strate", "groupe", "moitie", "sons", "lien"])  # fmt: skip


def accord(projet: str, t: pd.DataFrame) -> pd.DataFrame:
    """Corrélation de rang entre les deux nombres « pluie », par strate."""
    return pd.DataFrame([
        {"projet": projet, "strate": s, "sons": len(d),
         "accord": float(d["rain"].rank().corr(d["niveau"].rank()))}
        for s, d in t.groupby("strate") if len(d) >= MIN_SONS
    ])  # fmt: skip


def ressemblance(score: np.ndarray, groupes: np.ndarray) -> float:
    """Part de la variation du score due au groupe (corrélation intraclasse, analyse de variance à
    un facteur, groupes inégaux), sur le score mis en rang puis en loi normale."""
    from scipy.stats import norm, rankdata

    z = norm.ppf((rankdata(score) - 0.5) / len(score))
    code = np.unique(groupes, return_inverse=True)[1]
    n = np.bincount(code)
    N, k = len(z), len(n)
    if k < 2 or N <= k:
        return 0.0
    moy = np.bincount(code, weights=z) / n
    entre = (n * (moy - z.mean()) ** 2).sum() / (k - 1)
    dedans = ((z - moy[code]) ** 2).sum() / (N - k)
    n0 = (N - (n**2).sum() / N) / (k - 1)
    return float(np.clip((entre - dedans) / (entre + (n0 - 1) * dedans), 0, 0.99))


def simulation(t: pd.DataFrame, y: int, n: int = SIMULATIONS, couvertures: int = COUVERTURES
               ) -> dict:  # fmt: skip
    """Le couple testé, contre des scores inventés SANS lien avec la pluie, sur les vrais nombres
    « pluie », les vraies durées et les vrais groupes ; les sons d'un groupe se ressemblent autant
    que chez le vrai score. `p_sim` : part des scores inventés au lien au moins aussi fort que
    l'observé. `couverture` : part des intervalles à 95 % qui contiennent zéro."""
    from scipy.stats import rankdata

    rng = np.random.default_rng(GRAINE + 20 + y)
    plans, vrai = [], []
    for s in strates_jugees(t, y):
        d = t[(t["y"] == y) & (t["strate"] == s)]
        duree, pluie = d["n"].to_numpy(float), d[TEST[1]].to_numpy(float)
        code = np.unique(d["groupe"], return_inverse=True)[1]
        r = rankdata(duree) - (len(d) + 1) / 2
        base = r / np.linalg.norm(r) if r.any() else r  # durées toutes égales : rien à retirer

        def reste(v: np.ndarray, base=base) -> np.ndarray:
            x = rankdata(v) - (len(v) + 1) / 2
            x = x - base * (base @ x)
            return x / np.linalg.norm(x)

        rp, score = reste(pluie), d[TEST[0]].to_numpy(float)
        vrai.append(float(reste(score) @ rp))
        plans.append((code, ressemblance(score, code), reste, rp, pluie, duree))

    def inventer(code: np.ndarray, icc: float) -> np.ndarray:
        groupe = rng.normal(size=code.max() + 1)[code]
        return np.sqrt(icc) * groupe + np.sqrt(1 - icc) * rng.normal(size=len(code))

    hasard = np.array([np.mean([reste(inventer(code, icc)) @ rp
                                for code, icc, reste, rp, *_ in plans])
                       for _ in range(n)])  # fmt: skip
    contient = 0
    for _ in range(couvertures):
        b = np.mean([correlations(inventer(code, icc), pluie, duree, code,
                                  tirer(code.max() + 1, rng, TIRAGES_COUVERTURE))
                     for code, icc, _, _, pluie, duree in plans], axis=0)  # fmt: skip
        _, bas, haut, _ = bilan(b)
        contient += bas <= 0 <= haut
    return {"lien_sim": float(np.mean(vrai)),
            "p_sim": (1 + int((np.abs(hasard) >= abs(np.mean(vrai))).sum())) / (n + 1),
            "couverture": contient / couvertures if couvertures else float("nan")}  # fmt: skip


def corriger(t: pd.DataFrame, sims: pd.DataFrame) -> pd.DataFrame:
    """Les six tests du protocole et leur p corrigée par Holm, avec les deux p : celle des tirages
    avec remise (prévue) et celle de la simulation sans lien (ajoutée, `sims` : projet, classe,
    p_sim…). « démontré » demande les deux sous 0,05 ; une seule : « à la limite »."""
    from kit.evaluation.evaluate import holm

    ici = t[(t["modele"] == TEST[0]) & (t["pluie"] == TEST[1]) & (t["facon"] == "toute")
            & (t["strate"] == "moyenne")].merge(sims, on=["projet", "classe"],
                                                how="left", validate="1:1")  # fmt: skip
    # un test impossible à calculer compte dans la correction, sans pouvoir être démontré
    for p in ("p", "p_sim"):
        ici[f"{p}_holm"] = np.asarray(holm(ici[p].fillna(1.0).to_list()))
    reussis = (ici["p_holm"] < 0.05).astype(int) + (ici["p_sim_holm"] < 0.05)
    ici["verdict"] = reussis.map({2: "démontré", 1: "à la limite", 0: "non démontré"})
    return ici


def controle_p(t: pd.DataFrame, graines: int = 20) -> list[float]:
    """La p du couple testé, sons sans la cible, refaite avec d'autres graines (chaque fois
    `TIRAGES` tirages) : de combien bouge-t-elle au hasard des tirages ? Ne dit rien du biais de
    l'intervalle, que mesure `simulation`."""
    sortie = []
    for g in range(graines):
        rng, par = np.random.default_rng(1000 + g), []
        for s in strates_jugees(t, 0):
            d = t[(t["y"] == 0) & (t["strate"] == s)]
            par.append(correlations(*(d[x].to_numpy(float) for x in (*TEST, "n")),
                                    d["groupe"].to_numpy(),
                                    tirer(d["groupe"].nunique(), rng)))  # fmt: skip
        sortie.append(bilan(np.mean(par, axis=0))[3])
    return sortie


def completer(nom: str, neuf: pd.DataFrame, dossier: Path, projets: list[str]) -> pd.DataFrame:
    """`neuf`, plus les lignes des projets non refaits lues dans le tableau déjà écrit."""
    if set(projets) == set(PROJETS) or nom in TABLES_GUNSHOT:
        return neuf
    chemin = dossier / f"{nom}.csv"
    if not chemin.exists():
        raise SystemExit(f"{chemin} manque : lancer une fois l'étude sur les trois projets")
    ancien = pd.read_csv(chemin, float_precision="round_trip")
    reste = ancien[~ancien["projet"].isin(projets)]
    t = pd.concat([x for x in (reste, neuf) if len(x)], ignore_index=True)
    ordre = t["projet"].map(PROJETS.index)
    return t.iloc[np.argsort(ordre.to_numpy(), kind="stable")].reset_index(drop=True)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--projets", nargs="+", choices=PROJETS, default=list(PROJETS))
    ap.add_argument("--courbe", action="store_true",
                    help="seulement la forme du lien (moities, dixiemes, par_groupe)")  # fmt: skip
    args = ap.parse_args(argv)
    sys.path.insert(0, str(ROOT))
    dossier = SORTIE / "etude"
    dossier.mkdir(parents=True, exist_ok=True)
    tables: dict[str, list] = {}

    def ranger(nom: str, t: pd.DataFrame) -> None:
        parts = tables.setdefault(nom, [])
        if len(t) or not parts:  # Kwata est trop petit pour des dixièmes
            parts.append(t)

    for projet in args.projets:
        t = charger_blanci() if projet == "Blanci" else charger_public(projet)
        print(f"{projet} : {len(t)} sons", flush=True)
        modeles = [m for m in (*MODELES.values(), "perch_direct") if m in t]
        if projet == "Gunshot":
            ranger("par_groupe", par_groupe(projet, t))  # fichier par fichier, sans intervalle
            t = regrouper_savane(t)
        for nom, table in zip(("moities", "dixiemes"), courbe(projet, t, modeles), strict=True):
            ranger(nom, sans_intervalle(table))
        if args.courbe:
            continue
        ranger("effectifs", t.groupby(["strate", "y"]).agg(
            sons=("n", "size"), groupes=("groupe", "nunique"), points=("point", "nunique"),
        ).reset_index().assign(projet=projet))  # fmt: skip
        ranger("liens", sans_intervalle(liens(projet, t, modeles)))
        ranger("tiers", sans_intervalle(tiers(projet, t, modeles)))
        ranger("accord", accord(projet, t))
        ranger("sims", pd.DataFrame([{"projet": projet, "classe": classe, **simulation(t, y)}
                                     for y, classe in CLASSES.items()]))  # fmt: skip
        p = controle_p(t)
        print(f"  p sans la cible, 20 graines : {min(p):.4f} à {max(p):.4f}, médiane "
              f"{np.median(p):.4f}")  # fmt: skip
    sims = tables.pop("sims", None)
    faits = {
        nom: completer(nom, pd.concat(parts, ignore_index=True), dossier, args.projets)
        for nom, parts in tables.items()
    }
    if sims:
        # les simulations des projets non refaits sont dans le tableau des tests
        s = completer("tests", pd.concat(sims, ignore_index=True), dossier, args.projets)
        s = s[["projet", "classe", "lien_sim", "p_sim", "couverture"]]
        faits["tests"] = corriger(faits["liens"], s)
        print(faits["tests"].to_string(index=False))
    for nom, t in faits.items():
        t.to_csv(dossier / f"{nom}.csv", index=False, encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
