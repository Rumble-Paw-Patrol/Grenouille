"""Étape 2 de l'étude « pluie » : tous les chiffres du rapport, à partir des mesures rangées.

    uv run --no-sync python scripts/signal_pluie/pluie_etude.py

Protocole : PROTOCOLE.md. Lit `mesures_*.parquet` (pluie_mesures.py), les scores par fichier du
rapport `comparaison/Rain.md` (comparer.py), les logits de Perch et les tables de Xavier et al.
2024, en lecture seule. Écrit un CSV par tableau dans rapports/swarm-janvier/signal-pluie/.
"""

from __future__ import annotations

import argparse
from collections.abc import Callable
from itertools import product
from pathlib import Path

import numpy as np
import pandas as pd
import pluie_mesures as M

GRAINE, TIRAGES = 20270101, 5000
PRINCIPAUX = ("beambient", "edansa", "esc50")
HARDRAIN = ("hardrain-bresil", "hardrain-java")
SANS_APPRENTISSAGE = ("xavier2024",)  # trois minutes : cité, jamais appris ni pesé
RAPPELS = (0.5, 0.8, 0.9, 0.95)
LOGIT = "perch_logit"
REPRIS = {
    "Perch 2.0, logit Rain (sans entraînement)": LOGIT,
    "Perch 2.0 + logistic (jeu tenu à l'écart)": "perch_logistique",
    "BirdNET 3.0.1 + logistic (jeu tenu à l'écart)": "birdnet3_logistique",
}
CANDIDATS = ("psd1", "psd2", "s2n1", "s2n2", "hardrain_et", "signal4", LOGIT, "perch_logistique")
SEUIL_TROUVE, SEUIL_PERDU = 0.80, 0.05  # règle de décision du protocole

Score = Callable[[pd.DataFrame], np.ndarray]


# --- hardRain -------------------------------------------------------------------------------------


def quatre(t: pd.DataFrame) -> np.ndarray:
    """Les quatre mesures, les rapports signal sur bruit passés en dB comme les densités."""
    x = t[list(M.QUATRE)].to_numpy(dtype=float).copy()
    x[:, [1, 3]] = 10 * np.log10(np.maximum(x[:, [1, 3]], 1e-6))
    return x


def seuils(pluie: pd.DataFrame, sorte: str | float = "min") -> np.ndarray:
    """Seuil de chaque mesure, appris sur des fichiers de pluie seulement : « min », « Q2 »
    (médiane), ou un centile donné par son nombre."""
    return np.nanpercentile(quatre(pluie), {"min": 0, "Q2": 50}.get(sorte, sorte), axis=0)


def ecarts(t: pd.DataFrame, pluie: pd.DataFrame, sorte: str | float = "min") -> np.ndarray:
    """Écart de chaque mesure à son seuil, en écarts-types des fichiers de pluie appris."""
    return (quatre(t) - seuils(pluie, sorte)) / np.nanstd(quatre(pluie), axis=0)


def score_et(t: pd.DataFrame, pluie: pd.DataFrame, sorte: str | float = "min") -> np.ndarray:
    """≥ 0 exactement quand les quatre mesures atteignent leur seuil (une bande absente de
    l'enregistrement ne compte pas)."""
    return np.nanmin(ecarts(t, pluie, sorte), axis=1)


def score_ou(t: pd.DataFrame, pluie: pd.DataFrame, sorte: str | float = "min") -> np.ndarray:
    return np.nanmax(ecarts(t, pluie, sorte), axis=1)


def score_psd(t: pd.DataFrame, pluie: pd.DataFrame, sorte: str | float = "min") -> np.ndarray:
    """ET sur les deux densités seules, sans les rapports signal sur bruit (ajout : voir les
    « Changements » du protocole)."""
    return np.nanmin(ecarts(t, pluie, sorte)[:, [0, 2]], axis=1)


def poids_egaux(t: pd.DataFrame) -> np.ndarray:
    """Un poids par ligne : chaque (jeu, classe) pèse autant."""
    n = t.groupby(["jeu", "y"])["y"].transform("size").to_numpy()
    w = 1 / n
    for c in (0, 1):
        ici = t["y"].to_numpy() == c
        w[ici] /= w[ici].sum()
    return w * len(t) / 2


def logistique(colonnes) -> Callable[[pd.DataFrame], Score]:
    """Régression logistique C = 1 sur ces mesures, jeux à poids égal."""

    def apprendre(t: pd.DataFrame) -> Score:
        from sklearn.linear_model import LogisticRegression

        def x(d: pd.DataFrame) -> np.ndarray:
            v = np.column_stack([quatre(d), d[["constance1", "constance2"]].to_numpy()])
            return v[:, : len(colonnes)]

        moyenne, ecart = x(t).mean(axis=0), x(t).std(axis=0)
        m = LogisticRegression(C=1.0, max_iter=2000)
        m.fit((x(t) - moyenne) / ecart, t["y"], sample_weight=poids_egaux(t))
        return lambda d: m.decision_function((x(d) - moyenne) / ecart)

    return apprendre


APPRIS: dict[str, Callable[[pd.DataFrame], Score]] = {
    "hardrain_et": lambda t: lambda d: score_et(d, t[t["y"] == 1]),
    "hardrain_ou": lambda t: lambda d: score_ou(d, t[t["y"] == 1]),
    "signal4": logistique(M.QUATRE),
    "signal6": logistique((*M.QUATRE, "constance1", "constance2")),
}


def par_fichier(t: pd.DataFrame, s: np.ndarray) -> pd.Series:
    """Score d'un fichier : le plus haut de ses morceaux de 15 secondes."""
    return pd.Series(s, index=t["recording_id"].to_numpy()).groupby(level=0).max()


# --- Mesures --------------------------------------------------------------------------------------


def ap_ponderee(y: np.ndarray, s: np.ndarray, W: np.ndarray) -> np.ndarray:
    """AP de chaque ligne de poids de `W` (tirages, fichiers) ; ex æquo regroupés."""
    if len(W) > 250:  # par paquets : la mémoire est partagée
        return np.concatenate([ap_ponderee(y, s, W[i : i + 250]) for i in range(0, len(W), 250)])
    ordre = np.argsort(-s, kind="stable")
    fin = np.flatnonzero(np.r_[np.diff(s[ordre]) != 0, True])
    w = W[:, ordre].astype(float)
    vrais = np.cumsum(w * y[ordre], axis=1)[:, fin]
    tous = np.cumsum(w, axis=1)[:, fin]
    gain = np.diff(np.c_[np.zeros(len(w)), vrais], axis=1)
    with np.errstate(invalid="ignore", divide="ignore"):
        precision = np.where(tous > 0, vrais / tous, 0)
        return (gain * precision).sum(axis=1) / vrais[:, -1]


def ap(y: np.ndarray, s: np.ndarray) -> float:
    return float(ap_ponderee(np.asarray(y), np.asarray(s), np.ones((1, len(y))))[0])


def auc(pos: np.ndarray, neg: np.ndarray) -> float:
    """Probabilité qu'un positif ait un score plus haut qu'un négatif (ex æquo : une moitié)."""
    from scipy.stats import rankdata

    r = rankdata(np.r_[pos, neg])
    return float((r[: len(pos)].sum() - len(pos) * (len(pos) + 1) / 2) / (len(pos) * len(neg)))


def tirages(groupes: np.ndarray, rng: np.random.Generator, n: int = TIRAGES) -> np.ndarray:
    """(n, lignes) : nombre de fois où chaque ligne est prise, groupes entiers tirés avec remise."""
    codes, noms = pd.factorize(groupes)
    tires = rng.multinomial(len(noms), np.full(len(noms), 1 / len(noms)), size=n)
    return tires.astype(np.int16)[:, codes]


def quantile_pondere(x: np.ndarray, w: np.ndarray, q: float) -> float:
    """Plus haute valeur de `x` qui garde au moins 1 − q du poids au-dessus ou à égalité."""
    ordre = np.argsort(-x, kind="stable")
    cumul = np.cumsum(w[ordre]) / w.sum()
    return float(x[ordre][min(np.searchsorted(cumul, 1 - q - 1e-12), len(x) - 1)])


def seuil_rappel(s: pd.Series, jeux: pd.Series, rappel: float) -> float:
    """Seuil gardant `rappel` des fichiers de pluie, chaque jeu pesant autant."""
    w = 1 / jeux.groupby(jeux).transform("size").to_numpy()
    return quantile_pondere(s.to_numpy(), w, 1 - rappel)


def holm(p: list[float]) -> list[float]:
    ordre = np.argsort(p)
    ajuste = np.maximum.accumulate(np.array(p)[ordre] * np.arange(len(p), 0, -1))
    sortie = np.empty(len(p))
    sortie[ordre] = np.minimum(ajuste, 1)
    return sortie.tolist()


# --- Chargement et scores -------------------------------------------------------------------------


def vrais_points(t: pd.DataFrame) -> pd.Series:
    """Point d'écoute de chaque ligne. La base range les 500 fichiers secs de hardRain Brésil sous
    un point « Clear », qui est leur classe et non un lieu : on relit leur enregistreur dans le
    nom du fichier (B399T7, B69T8 ou B160T10)."""
    faux = (t["jeu"] == "hardrain-bresil") & t["point"].str.startswith("Clear")
    lu = t["fichier"].str.extract(r"-(B[A-Z0-9]+)-\d{4}-\d\d-\d\d-", expand=False)
    if lu[faux].isna().any():
        raise ValueError("enregistreur illisible dans un nom de fichier de hardRain Brésil")
    return t["point"].where(~faux, lu + "/" + lu)


def charger() -> tuple[pd.DataFrame, pd.DataFrame]:
    """(morceaux mesurés des fichiers comparés ; fichiers, index recording_id, avec y, jeu, point,
    étiquette et les scores repris du rapport du 11 décembre)."""
    c = pd.read_parquet(M.DETECTEURS / "Rain/data/reports/comparaison/fichiers.parquet")
    f = c.drop_duplicates("recording_id").set_index("recording_id")[["y", "jeu", "point"]]
    f["y"] = f["y"].astype(int)
    for long, court in REPRIS.items():
        f[court] = c[c["concurrent"] == long].set_index("recording_id")["score"]
    t = pd.read_parquet(M.SORTIE / "mesures_Rain.parquet")
    t["point"] = vrais_points(t)
    un = t.drop_duplicates("recording_id").set_index("recording_id")
    f["point"], f["etiquette"] = un["point"], un["etiquette"]
    f["etiquette"] = f["etiquette"].str.replace(",pluie_uncertain", "")  # fin de clip douteuse
    t = t[t["recording_id"].isin(f.index)].copy()
    t["y"] = f["y"].reindex(t["recording_id"]).to_numpy()
    if f[[*REPRIS.values()]].isna().any().any() or t["recording_id"].nunique() != len(f):
        raise ValueError("fichiers sans score ou sans mesure")
    return t.reset_index(drop=True), f


def scores_hors_jeu(t: pd.DataFrame, f: pd.DataFrame, methodes: dict | None = None):
    """(f complété d'une colonne par méthode, notée sans avoir appris le jeu ; {(méthode, jeu) :
    scores des fichiers de pluie des AUTRES jeux, notés eux aussi sans leur propre jeu, pour y
    régler les seuils}). Les scores repris du rapport sont ceux d'un modèle par jeu : pour eux,
    le modèle qui note un autre jeu a pu apprendre le jeu écarté (réglage un peu optimiste)."""
    f = f.copy()
    appris = t[~t["jeu"].isin(SANS_APPRENTISSAGE)]
    jeux = sorted(t["jeu"].unique())
    avec_pluie = sorted(appris.loc[appris["y"] == 1, "jeu"].unique())
    for m in M.QUATRE:
        f[m] = par_fichier(t, t[m].to_numpy())
    reglage = {}
    for nom, apprendre in (methodes or APPRIS).items():
        for j in jeux:
            hors = appris[appris["jeu"] != j]
            ici = t[t["jeu"] == j]
            f.loc[f["jeu"] == j, nom] = par_fichier(ici, apprendre(hors)(ici))
            parts = []
            for autre in avec_pluie:
                if autre != j:
                    p = appris[(appris["jeu"] == autre) & (appris["y"] == 1)]
                    parts.append(par_fichier(p, apprendre(hors[hors["jeu"] != autre])(p)))
            reglage[nom, j] = pd.concat(parts)
    pluie = f[(f["y"] == 1) & ~f["jeu"].isin(SANS_APPRENTISSAGE)]
    for nom in (*M.QUATRE, *REPRIS.values()):
        for j in jeux:
            reglage[nom, j] = pluie.loc[pluie["jeu"] != j, nom]
    return f, reglage


# --- Tableaux -------------------------------------------------------------------------------------

METHODES = (*M.QUATRE, *APPRIS, *REPRIS.values())


def table_ap(f: pd.DataFrame, rng: np.random.Generator) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(AP par méthode et jeu, et moyenne des trois jeux principaux ; comparaisons de Holm)."""
    lignes, moyennes = [], {m: [] for m in METHODES}
    for j, g in f.groupby("jeu"):
        y = g["y"].to_numpy()
        if y.min() == y.max() or j in SANS_APPRENTISSAGE:
            continue
        W = tirages(g["point"].to_numpy(), rng)
        for m in METHODES:
            s = g[m].to_numpy()
            b = ap_ponderee(y, s, W)
            hasard = np.mean([ap(y, rng.permutation(s)) for _ in range(200)])
            lignes.append((m, j, ap(y, s), *np.nanquantile(b, [0.025, 0.975]), hasard,
                           int(np.isfinite(b).sum())))  # fmt: skip
            if j in PRINCIPAUX:
                moyennes[m].append((lignes[-1][2], hasard, b))
    for m, v in moyennes.items():
        b = np.mean([x[2] for x in v], axis=0)
        moyennes[m] = b
        lignes.append((m, "moyenne_3_jeux", np.mean([x[0] for x in v]),
                       *np.nanquantile(b, [0.025, 0.975]), np.mean([x[1] for x in v]),
                       int(np.isfinite(b).sum())))  # fmt: skip
    t = pd.DataFrame(lignes, columns=["methode", "jeu", "ap", "bas", "haut", "hasard", "valides"])
    comp = []
    for autre in (LOGIT, "perch_logistique"):
        d = moyennes["hardrain_et"] - moyennes[autre]
        d = d[np.isfinite(d)]
        p = min(1.0, 2 * (min((d <= 0).sum(), (d >= 0).sum()) + 1) / (len(d) + 1))
        v = t[t["jeu"] == "moyenne_3_jeux"].set_index("methode")["ap"]
        comp.append(("hardrain_et", autre, v["hardrain_et"] - v[autre],
                     *np.quantile(d, [0.025, 0.975]), p))  # fmt: skip
    comp = pd.DataFrame(comp, columns=["methode", "contre", "ecart", "bas", "haut", "p"])
    comp["p_holm"] = holm(comp["p"].tolist())
    return t, comp


def table_prix(f: pd.DataFrame, reglage: dict) -> pd.DataFrame:
    """Seuil réglé sur les autres jeux, puis (mode « sur_place ») sur le jeu lui-même : part de
    pluie trouvée, part de sons sans pluie écartés."""
    lignes = []
    for (m, j), s in reglage.items():
        g = f[f["jeu"] == j]
        pos, neg = g.loc[g["y"] == 1, m], g.loc[g["y"] == 0, m]
        for r in RAPPELS:
            modes = {"regle_ailleurs": seuil_rappel(s, f.loc[s.index, "jeu"], r)}
            if len(pos) >= 20:
                w = np.ones(len(pos))
                modes["regle_sur_place"] = quantile_pondere(pos.to_numpy(), w, 1 - r)
            for mode, seuil in modes.items():
                lignes.append((m, j, r, mode, seuil, (pos >= seuil).mean(), (neg >= seuil).mean(),
                               len(pos), len(neg)))  # fmt: skip
    return pd.DataFrame(lignes, columns=["methode", "jeu", "rappel_vise", "mode", "seuil",
                                         "pluie_trouvee", "sans_pluie_ecartes", "n_pluie",
                                         "n_sans_pluie"])  # fmt: skip


def table_centiles(t: pd.DataFrame, f: pd.DataFrame) -> pd.DataFrame:
    """Le prix de hardRain ET quand le seuil de départ n'est plus la valeur la plus basse mais un
    centile des fichiers de pluie : l'échec du transport vient-il d'un fichier extrême ?"""
    methodes = {
        f"centile_{q}": lambda a, q=q: lambda d: score_et(d, a[a["y"] == 1], q)
        for q in (0, 1, 5, 10)
    }
    f, reglage = scores_hors_jeu(t, f, methodes)
    return table_prix(f, {c: s for c, s in reglage.items() if c[0] in methodes})


def table_sosies(f: pd.DataFrame, reglage: dict) -> pd.DataFrame:
    lignes = []
    for (j, e), g in f[f["y"] == 0].groupby(["jeu", "etiquette"]):
        pluie = f[(f["jeu"] == j) & (f["y"] == 1)]
        for m in METHODES:
            s = reglage[m, j]
            seuil = seuil_rappel(s, f.loc[s.index, "jeu"], 0.9)
            a = auc(pluie[m].to_numpy(), g[m].to_numpy()) if len(pluie) >= 20 else np.nan
            lignes.append((j, e, len(g), m, a, (g[m] >= seuil).mean()))
    return pd.DataFrame(lignes, columns=["jeu", "sosie", "n", "methode", "auc", "pris_a_90"])


def bilan(y: np.ndarray, oui: np.ndarray) -> tuple[float, float, float]:
    """(sensibilité, spécificité, exactitude équilibrée)."""
    sens, spec = oui[y == 1].mean(), (~oui[y == 0]).mean() if (y == 0).any() else np.nan
    return float(sens), float(spec), float((sens + spec) / 2)


REGLES = (("ET", score_et), ("OU", score_ou), ("PSD", score_psd))


def table_hardrain(t: pd.DataFrame) -> pd.DataFrame:
    """La règle oui / non de hardRain : sur la partie test des auteurs, apprise sur leur partie
    d'entraînement du même pays (à comparer à leur tableau 1) ; et apprise sur les autres points
    d'écoute du même jeu, ou sur les autres jeux."""
    from sklearn.model_selection import GroupKFold

    lignes = []
    un = t[~t["jeu"].isin(SANS_APPRENTISSAGE)]
    for j, g in un.groupby("jeu"):
        y = g["y"].to_numpy()
        plans = {}
        if j in HARDRAIN:
            entr = g["fichier"].str.contains("Training-data", case=False).to_numpy()
            plans["partage_des_auteurs"] = [(g[entr], ~entr)]
        if y.any():
            k = min(5, g.loc[g["y"] == 1, "point"].nunique())
            plis = np.zeros(len(g), dtype=int)
            for i, (_, te) in enumerate(GroupKFold(k).split(g, groups=g["point"])):
                plis[te] = i
            plans["autres_points"] = [(g[plis != i], plis == i) for i in range(k)]
        plans["autres_jeux"] = [(un[un["jeu"] != j], np.ones(len(g), dtype=bool))]
        for plan, plis_ in plans.items():
            for sorte in ("min", "Q2"):
                for combi, score in REGLES:
                    oui, vus = np.zeros(len(g), dtype=bool), np.zeros(len(g), dtype=bool)
                    for entrainement, test in plis_:
                        pluie = entrainement[entrainement["y"] == 1]
                        oui[test] = score(g[test], pluie, sorte) >= 0
                        vus |= test
                    b = bilan(y[vus], oui[vus]) if y.any() else (np.nan, 1 - oui.mean(), np.nan)
                    lignes.append((j, plan, sorte, combi, *b, int(vus.sum())))
    return pd.DataFrame(lignes, columns=["jeu", "plan", "seuil", "regle", "sensibilite",
                                         "specificite", "exactitude_equilibree", "n"])  # fmt: skip


def table_raccourcis(t: pd.DataFrame, f: pd.DataFrame) -> pd.DataFrame:
    """AP d'indices qui ne disent rien de la pluie (le sens le plus favorable est gardé, donc
    un peu au-dessus du hasard par construction), et du lieu seul. L'aire ROC se lit face à 0,5
    quelle que soit la part de pluie ; les parts non nulles disent combien de fichiers ont au moins
    un échantillon écrêté."""
    lignes = []
    for j, g in f.groupby("jeu"):
        y = g["y"].to_numpy()
        if y.min() == y.max() or j in SANS_APPRENTISSAGE:
            continue
        m = t[t["jeu"] == j].drop_duplicates("recording_id").set_index("recording_id")
        for c in ("niveau", "coupure", "ecretage"):
            s = m[c].reindex(g.index).to_numpy()
            aire = auc(s[y == 1], s[y == 0])
            lignes.append((j, c, max(ap(y, s), ap(y, -s)), y.mean(),
                           np.median(s[y == 1]), np.median(s[y == 0]), max(aire, 1 - aire),
                           (s[y == 1] != 0).mean(), (s[y == 0] != 0).mean()))  # fmt: skip
        par = g.groupby("point")["y"]
        somme, n = par.transform("sum").to_numpy(), par.transform("size").to_numpy()
        lieu = np.where(n > 1, (somme - y) / np.maximum(n - 1, 1), y.mean())
        aire = auc(lieu[y == 1], lieu[y == 0])
        lignes.append((j, "lieu", ap(y, lieu), y.mean(), np.nan, np.nan, aire, np.nan, np.nan))
    return pd.DataFrame(lignes, columns=["jeu", "raccourci", "ap", "part_de_pluie",
                                         "mediane_pluie", "mediane_sans_pluie", "auc",
                                         "non_nul_pluie", "non_nul_sans_pluie"])  # fmt: skip


# --- Autres projets, pluie mesurée, pluie affaiblie -----------------------------------------------


def logits_rain(dossier: Path, gardes: set) -> pd.DataFrame:
    parts = []
    for c in sorted(dossier.glob("lot_*.parquet")):
        d = pd.read_parquet(c, columns=["recording_id", "offset_s", "Rain"])
        parts.append(d[d["recording_id"].isin(gardes)])
    return pd.concat(parts, ignore_index=True)


def table_autres(t: pd.DataFrame, f: pd.DataFrame) -> pd.DataFrame:
    """Sons utiles des autres projets qu'un filtre écarterait, seuils réglés sur les cinq jeux de
    pluie. Unité : le fichier de Gunshot ; le morceau de 15 s de Kwata (fenêtre de 5 s pour
    Perch) ; l'extrait de 30 s d'A. blanci (écarté si un morceau ou une fenêtre est signalé)."""
    appris = t[~t["jeu"].isin(SANS_APPRENTISSAGE)]
    pluie = f[(f["y"] == 1) & ~f["jeu"].isin(SANS_APPRENTISSAGE)]
    notes = {m: (lambda d, m=m: d[m].to_numpy()) for m in M.QUATRE}
    notes |= {m: a(appris) for m, a in APPRIS.items()}
    lignes = []

    def compter(source, etiquette, methode, scores):
        for r in RAPPELS:
            seuil = seuil_rappel(pluie[methode], pluie["jeu"], r)
            s = scores[np.isfinite(scores)]
            if len(s):
                lignes.append((source, etiquette, methode, r, (s >= seuil).mean(), len(s)))

    for source in ("Gunshot", "Kwata", "Blanci"):
        d = pd.read_parquet(M.SORTIE / f"mesures_{source}.parquet")
        d["groupe"] = d["jeu"] + " : " + d["etiquette"] if source == "Gunshot" else d["etiquette"]
        for m, note in notes.items():
            entier = d if m in M.QUATRE else d[d["psd2"].notna()]  # 8 kHz : bande haute absente
            if entier.empty:
                continue
            s = pd.Series(note(entier), index=entier.index)
            if source != "Kwata":
                s = s.groupby(entier["recording_id"]).max()
                g = entier.drop_duplicates("recording_id").set_index("recording_id")["groupe"]
            else:
                g = entier["groupe"]
            for e in sorted(g.unique()):
                compter(source, e, m, s[g == e].to_numpy())
        if source == "Blanci":
            e = d.groupby("recording_id").agg(
                rec=("enregistrement", "first"), debut=("debut_s", "min"), g=("groupe", "first")
            )
            lg = logits_rain(Path("F:/data/logits/perch_v2-bacpipe1.3.5"), set(e["rec"]))
            x = e.merge(lg, left_on="rec", right_on="recording_id")
            x = x[(x["offset_s"] >= x["debut"] - 1e-3) & (x["offset_s"] + 5 <= x["debut"] + 30.001)]
            x["cle"] = x["rec"] + "_" + x["debut"].round(2).astype(str)
            x = x.groupby("cle").agg(s=("Rain", "max"), g=("g", "first"))
            niveau = par_fichier(d, notes["psd1"](d)).rename("psd1")
            accord = e.assign(cle=e["rec"] + "_" + e["debut"].round(2).astype(str), psd1=niveau)
            accord = accord.merge(x[["s"]], left_on="cle", right_index=True)
            accord[["psd1", "s"]].to_csv(M.SORTIE / "blanci_accord.csv", index=False)
        else:
            dossier = M.DETECTEURS / source / "data" / "logits" / "perch_v2-bacpipe1.3.5"
            x = logits_rain(dossier, set(d["recording_id"]))
            g = d.drop_duplicates("recording_id").set_index("recording_id")["groupe"]
            if source == "Gunshot":
                x = x.groupby("recording_id", as_index=False)["Rain"].max()
            x = pd.DataFrame({"s": x["Rain"], "g": g.reindex(x["recording_id"]).to_numpy()})
        for e_ in sorted(x["g"].unique()):
            compter(source, e_, LOGIT, x.loc[x["g"] == e_, "s"].to_numpy())
    return pd.DataFrame(
        lignes, columns=["projet", "etiquette", "methode", "rappel_vise", "ecartes", "n"]
    )


def lire_xavier(site: str) -> tuple[pd.DataFrame, list[list[str]]]:
    """(une ligne par fichier : date, pluie en mm sur 5 min, classe, densités ; colonnes des deux
    bandes). La table d'entraînement n'a pas de classe."""
    chemin = Path("F:/data/external/pluie/xavier2024") / f"psds_{site}.csv"
    cols = pd.read_csv(chemin, nrows=0).columns
    textes = ("timestamp", "total_rain", "rain_class", "filename")
    bandes = [[c for c in cols if c not in textes and lo <= float(c) <= hi] for lo, hi in M.BANDES]
    utiles = [c for c in textes[:3] if c in cols]
    d = pd.read_csv(
        chemin, usecols=[*utiles, *bandes[0], *bandes[1]],
        dtype={c: "float32" for b in bandes for c in b},
    )  # fmt: skip
    return d, bandes


def table_relatif() -> pd.DataFrame:
    """Ajout après lecture des premiers résultats (PROTOCOLE.md, « Changements »). Un seuil réglé
    sur un enregistreur de Xavier et al. (pour garder 90 % de sa pluie, ou pour prendre 5 % de ses
    fichiers secs), appliqué à lui-même et aux autres : en niveau brut, et en niveau au-dessus de
    la médiane de chaque enregistreur."""
    niveaux, pluies, lignes = {}, {}, []
    for site in ("training", "low_varzea", "chavascal"):
        d, bandes = lire_xavier(site)
        v = d[bandes[0]].to_numpy(dtype=float).mean(axis=1)
        niveaux[site] = 10 * np.log10(np.maximum(v, 1e-12))
        pluies[site] = d["total_rain"].to_numpy() > 0
    for mode in ("brut", "relatif"):
        x = {s: v - (np.median(v) if mode == "relatif" else 0) for s, v in niveaux.items()}
        for source in x:
            pos = x[source][pluies[source]]
            reglages = {
                "90 % de la pluie": quantile_pondere(pos, np.ones(len(pos)), 0.1),
                "5 % des secs": np.quantile(x[source][~pluies[source]], 0.95),
            }
            for (reglage, seuil), cible in product(reglages.items(), x):
                oui, y = x[cible] >= seuil, pluies[cible]
                lignes.append((mode, reglage, source, cible, seuil, oui[y].mean(), oui[~y].mean(),
                               y[oui].mean(), int(y.sum()), int((~y).sum())))  # fmt: skip
    return pd.DataFrame(lignes, columns=["mode", "reglage", "regle_sur", "applique_a", "seuil_db",
                                         "pluie_trouvee", "secs_pris", "precision", "n_pluie",
                                         "n_sec"])  # fmt: skip


def table_xavier(rng: np.random.Generator) -> pd.DataFrame:
    """Pluie mesurée au pluviomètre, Mamirauá : AP, aire ROC, et part de pluie trouvée quand 5 %
    des fichiers sans pluie sont écartés à tort, par site et classe de pluie. Ce seuil est réglé
    sur les fichiers secs du site noté ; son transport est dans table_relatif."""
    lignes = []
    for site in ("low_varzea", "chavascal"):
        d, bandes = lire_xavier(site)
        jour = d["timestamp"].str[:10].to_numpy()
        s = {}
        for i, b in enumerate(bandes, start=1):
            v = d[b].to_numpy(dtype=float)
            s[f"psd{i}"] = v.mean(axis=1)
            s[f"s2n{i}"] = v.mean(axis=1) / np.maximum(v.std(axis=1, ddof=1), 1e-12)
        rangs = {m: pd.Series(x).rank(pct=True).to_numpy() for m, x in s.items()}
        s["deux_bandes"] = np.minimum(rangs["psd1"], rangs["psd2"])
        sec = (d["rain_class"] == "no rain").to_numpy()
        W = tirages(jour, rng, 1000)
        for classe in ("toutes", *[c for c in d["rain_class"].unique() if c != "no rain"]):
            ici = ~sec if classe == "toutes" else (d["rain_class"] == classe).to_numpy()
            garde = ici | sec
            for m, x in s.items():
                y = ici[garde].astype(int)
                b = ap_ponderee(y, x[garde], W[:, garde])
                seuil = np.quantile(x[sec], 0.95)
                lignes.append((site, classe, m, int(ici.sum()), int(sec.sum()), ap(y, x[garde]),
                               *np.nanquantile(b, [0.025, 0.975]), y.mean(),
                               auc(x[ici], x[sec]), (x[ici] > seuil).mean(),
                               len(set(jour[ici])), len(set(jour))))  # fmt: skip
    return pd.DataFrame(lignes, columns=["site", "classe", "methode", "n_pluie", "n_sec", "ap",
                                         "bas", "haut", "hasard", "auc", "trouvee_a_5pc",
                                         "jours_de_pluie", "jours"])  # fmt: skip


def table_affaiblie(t: pd.DataFrame, rng: np.random.Generator, n: int = 60) -> pd.DataFrame:
    """Pluie forte baissée de 0 à 40 dB et ajoutée à un fichier sans pluie du même pays ; règle
    « min » ET apprise sur la partie d'entraînement du pays."""
    base = M.lire_base("Rain").set_index("recording_id")["chemin"]
    lignes = []
    for j in HARDRAIN:
        g = t[t["jeu"] == j]
        entr = g["fichier"].str.contains("Training-data", case=False)
        pluie = g[entr & (g["y"] == 1)]
        a = rng.choice(g.loc[~entr & (g["y"] == 1), "recording_id"], n, replace=False)
        b = rng.choice(g.loc[g["y"] == 0, "recording_id"], n, replace=False)
        sons = [[M.lire_son(base[i], 0, np.nan, 0) for i in ids] for ids in (a, b)]
        for gain in (0, -5, -10, -15, -20, -25, -30, -40, -np.inf):
            m = []
            for (x, sr), (z, _) in zip(*sons, strict=True):
                k = round(M.MORCEAU_S * sr)
                k = min(k, len(x), len(z))
                m.append(M.mesurer(x[:k] * 10 ** (gain / 20) + z[:k], sr))
            m = pd.DataFrame(m)
            e = ecarts(m, pluie) >= 0
            lignes.append((j, gain, (score_et(m, pluie) >= 0).mean(), *e.mean(axis=0),
                           m["psd1"].median(), m["psd2"].median(), n))  # fmt: skip
    return pd.DataFrame(lignes, columns=["jeu", "gain_db", "pluie", *M.QUATRE, "psd1_db",
                                         "psd2_db", "n"])  # fmt: skip


def decision(prix: pd.DataFrame, autres: pd.DataFrame) -> pd.DataFrame:
    """La règle fixée par le protocole, candidat par candidat, du plus simple au plus compliqué."""
    utiles = autres[autres["etiquette"].str.contains("coup_de_feu|^kwata$|^blanci$")]
    lignes = []
    for m in CANDIDATS:
        p = prix[(prix["methode"] == m) & (prix["rappel_vise"] == 0.9)
                 & (prix["mode"] == "regle_ailleurs") & prix["jeu"].isin(PRINCIPAUX)]  # fmt: skip
        u = utiles[(utiles["methode"] == m) & (utiles["rappel_vise"] == 0.9)]
        pire = (p["pluie_trouvee"].min(), p["sans_pluie_ecartes"].max(), u["ecartes"].max())
        ok = pire[0] >= SEUIL_TROUVE and pire[1] <= SEUIL_PERDU and pire[2] <= SEUIL_PERDU
        lignes.append((m, *pire, bool(ok)))
    return pd.DataFrame(lignes, columns=["methode", "pire_pluie_trouvee",
                                         "pire_sans_pluie_ecartes", "pire_sons_utiles_ecartes",
                                         "filtre_possible"])  # fmt: skip


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--tables", nargs="+", help="seulement ces tableaux (défaut : tous)")
    a = p.parse_args(argv)
    t, f = charger()
    f, reglage = scores_hors_jeu(t, f)
    f.drop(columns="point").to_parquet(M.SORTIE / "scores.parquet")

    def rng() -> np.random.Generator:
        return np.random.default_rng(GRAINE)  # une par tableau : refaire l'un ne change pas l'autre

    def lire(nom: str) -> pd.DataFrame:
        return pd.read_csv(M.SORTIE / f"{nom}.csv")

    faire = {
        "ap": lambda: table_ap(f, rng()), "prix": lambda: table_prix(f, reglage),
        "centiles": lambda: table_centiles(t, f),
        "sosies": lambda: table_sosies(f, reglage), "hardrain": lambda: table_hardrain(t),
        "raccourcis": lambda: table_raccourcis(t, f), "xavier": lambda: table_xavier(rng()),
        "relatif": table_relatif, "affaiblie": lambda: table_affaiblie(t, rng()),
        "autres": lambda: table_autres(t, f),
        "decision": lambda: decision(lire("prix"), lire("autres")),
    }  # fmt: skip
    for nom in a.tables or faire:
        x = faire[nom]()
        if nom == "ap":
            x, comparaisons = x
            comparaisons.to_csv(M.SORTIE / "comparaisons.csv", index=False)
        x.to_csv(M.SORTIE / f"{nom}.csv", index=False)
        print(f"{nom} : {len(x)} lignes", flush=True)


if __name__ == "__main__":
    main()
