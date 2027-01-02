"""Sorties directes de BirdNET et de Perch comparées fichier par fichier, sans rien apprendre.

    uv run --no-sync python scripts/sorties_birdnet/comparer.py

Lit ce qu'ont écrit `extraire.py` et scripts/banc_projets/extraire_projets.py (fichiers retenus,
étiquettes, sorties de Perch). Écrit `mesures.csv`, `ecarts.csv`, `accord.csv` et
`toutes_classes.csv` dans rapports/swarm-janvier/sorties-birdnet/.

Méthode, fixée avant de lire un résultat :
- score d'un fichier : maximum de ses fenêtres ; mesure : précision moyenne (AP), jeu par jeu, puis
  moyenne des jeux à poids égal ;
- hasard : AP moyenne des mêmes scores de fenêtres permutés (le maximum avantage un fichier qui a
  plus de fenêtres : ce hasard-là en tient compte, la part de positifs non) ;
- premier tri : part de vrais parmi les 10 % de fichiers les mieux notés ;
- intervalle à 95 % : tirage avec remise des points, jeu par jeu, à part les points qui ont un
  positif (un jeu d'un seul point : ses fichiers) ; écart à la référence de Perch sur les mêmes
  tirages ;
- BirdNET 3.0.1 « entière » n'existe que pour les fichiers déjà calculés : elle est comparée à part,
  aux autres sorties sur ces fichiers-là.

Ajouté après la première lecture des résultats, sur relecture :
- les points de savane sont réunis par séance (`par_seance`) ;
- au Vietnam la durée d'un fichier dit s'il porte un tir, et BirdNET, qui découpe plus fin, y prend
  le maximum de plus de fenêtres pour un tir que pour un bruit : deux lectures de plus, à une seule
  fenêtre par fichier dans ce jeu, et sans ce jeu ; la durée seule est notée comme une sortie ;
- `toutes_classes.csv` : AP de chaque classe extraite, sans intervalle. La meilleure ligne y est
  choisie après coup, donc flatteuse.
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
for _d in (ROOT, ROOT / "scripts" / "banc_projets", ROOT / "scripts" / "sorties_birdnet"):
    if str(_d) not in sys.path:
        sys.path.append(str(_d))

import extraire as E  # noqa: E402

TIRAGES, PERMUTATIONS, GRAINE = 2000, 200, 20270101
MIN_FICHIERS = 10  # de chaque classe, pour noter un jeu (règle du banc des projets)
PART_TRI = 0.10
B24, B30 = "BirdNET 2.4", "BirdNET 3.0.1"

DUREE_TRAHIT = {"Gunshot": "vietnam"}  # la durée y sépare les deux classes

ATELES = ["Ateles paniscus", "Ateles belzebuth", "Ateles chamek", "Ateles geoffroyi"]
# Sorties comparées, par projet : nom -> classes dont on prend la plus haute. La première est celle
# de la cible ; « exploratoire » : aucune classe ne dit la cible, celles-ci sont les plus proches.
CANDIDATS = {
    "Gunshot": {B24: {"Gun": ["Gun"]},
                B30: {"Gun": ["Gun"], "Gun ou Explosion": ["Gun", "Explosion"]}},
    "Rain": {B24: {"Noise (exploratoire)": ["Noise"],
                   "Environmental (exploratoire)": ["Environmental"]},
             B30: {"Fire (exploratoire)": ["Fire"]}},
    "Kwata": {B24: {"Alouatta pigra (exploratoire)": ["Alouatta pigra"]},
              B30: {"max des 4 Ateles": ATELES, "A. paniscus": ATELES[:1]}},
}  # fmt: skip


def evaluables(t: pd.DataFrame) -> list[str]:
    n = t.groupby("jeu")["y"].agg(["sum", "size"])
    return sorted(n.index[(n["sum"] >= MIN_FICHIERS) & (n["size"] - n["sum"] >= MIN_FICHIERS)])


def par_fichier(fen: pd.DataFrame, t: pd.DataFrame) -> np.ndarray:
    """Maximum des fenêtres (colonnes recording_id, s) de chaque fichier de `t`."""
    s = fen.groupby("recording_id")["s"].max().reindex(t.index)
    if s.isna().any():
        raise ValueError(f"{int(s.isna().sum())} fichiers sans score")
    return s.to_numpy(float)


def poids(t: pd.DataFrame, n: int = TIRAGES, graine: int = GRAINE) -> np.ndarray:
    """(n, fichiers) : nombre de fois où chaque fichier est tiré, par points avec remise."""
    rng = np.random.default_rng(graine)
    W = np.zeros((n, len(t)), dtype=np.int16)
    u = t.reset_index()
    for _, g in u.groupby("jeu"):
        unite = g["point"] if g["point"].nunique() > 1 else g["recording_id"]
        avec = g["y"].groupby(unite).transform("max")
        for _, h in g.groupby(avec):
            code, noms = pd.factorize(unite.loc[h.index])
            fois = rng.multinomial(len(noms), np.full(len(noms), 1 / len(noms)), size=n)
            W[:, h.index] = fois[:, code]
    return W


def part_de_vrais(y: np.ndarray, s: np.ndarray, part: float = PART_TRI) -> float:
    """Part de positifs parmi les `part` mieux notés ; les ex æquo de la limite comptent tous
    au prorata."""
    k = max(1, round(part * len(s)))
    seuil = np.sort(s)[::-1][k - 1]
    dessus, limite = s > seuil, s == seuil
    return float((y[dessus].sum() + (k - dessus.sum()) * y[limite].mean()) / k)


def hasard(y: np.ndarray, fen: pd.DataFrame, t: pd.DataFrame, ap) -> float:
    """AP moyenne quand les scores de fenêtres du jeu sont permutés."""
    code = t.index.get_indexer(fen["recording_id"])
    garde = code >= 0
    code, s = code[garde], fen["s"].to_numpy(float)[garde]
    ordre = np.argsort(code, kind="stable")
    bords = np.flatnonzero(np.diff(code[ordre], prepend=-1))
    rng = np.random.default_rng(GRAINE)
    tirs = [ap(y, np.maximum.reduceat(rng.permutation(s), bords)) for _ in range(PERMUTATIONS)]
    return float(np.mean(tirs))


def mesurer(projet: str, t: pd.DataFrame, scores: dict[str, pd.DataFrame], ref: str,
            fichiers: str, ap_ponderee) -> tuple[list[dict], list[dict]]:  # fmt: skip
    """Une ligne par sortie et par jeu (et la moyenne des jeux) ; écarts à la référence."""
    jeux = evaluables(t)
    t = t[t["jeu"].isin(jeux)]
    if not jeux:
        return [], []
    W, y, jeu = poids(t), t["y"].to_numpy(int), t["jeu"].to_numpy()

    def ap(y, s):
        return float(ap_ponderee(y, s, np.ones((1, len(y))))[0])

    lignes, tires = [], {}
    for nom, fen in scores.items():
        s, boites = par_fichier(fen, t), []
        locales = []
        for j in jeux:
            ici = jeu == j
            b = np.concatenate([ap_ponderee(y[ici], s[ici], W[a : a + 250][:, ici])
                                for a in range(0, TIRAGES, 250)])  # fmt: skip
            boites.append(b)
            locales.append({
                "projet": projet, "fichiers_compares": fichiers, "sortie": nom, "jeu": j,
                "fichiers": int(ici.sum()), "positifs": int(y[ici].sum()),
                "points": int(t.loc[ici, "point"].nunique()), "ap": ap(y[ici], s[ici]),
                "hasard": hasard(y[ici], fen, t[ici], ap),
                "bas": np.nanquantile(b, 0.025), "haut": np.nanquantile(b, 0.975),
                "vrais_10pc": part_de_vrais(y[ici], s[ici]),
            })  # fmt: skip
        tires[nom] = np.column_stack(boites + [np.mean(boites, axis=0)])
        m = tires[nom][:, -1]
        moyenne = {k: float(np.mean([x[k] for x in locales])) for k in ("ap", "hasard",
                                                                        "vrais_10pc")}  # fmt: skip
        lignes += locales + [
            locales[0] | moyenne | {
                "jeu": "moyenne des jeux", "fichiers": len(t), "positifs": int(y.sum()),
                "points": int(t["point"].nunique()),
                "bas": np.nanquantile(m, 0.025), "haut": np.nanquantile(m, 0.975),
            }]  # fmt: skip
    noms_jeux, ecarts = [*jeux, "moyenne des jeux"], []
    valeur = {(x["sortie"], x["jeu"]): x["ap"] for x in lignes}
    for nom in scores:
        for k, j in enumerate(noms_jeux if nom != ref else []):
            d = tires[nom][:, k] - tires[ref][:, k]
            ecarts.append({
                "projet": projet, "fichiers_compares": fichiers, "sortie": nom, "jeu": j,
                "reference": ref, "ecart": valeur[nom, j] - valeur[ref, j],
                "bas": np.nanquantile(d, 0.025), "haut": np.nanquantile(d, 0.975),
            })  # fmt: skip
    return lignes, ecarts


def scores_de(t: pd.DataFrame, classes: list[str]) -> pd.DataFrame:
    """Score et début de chaque fenêtre (`window_id` : « enregistrement:début », suivi de
    « /durée » quand elle n'est pas de 3 s)."""
    debut = t["window_id"].str.extract(r":([\d.]+)", expand=False).astype(float)
    if debut.isna().any():
        raise ValueError("fenêtres sans début lisible dans window_id")
    return pd.DataFrame(
        {"recording_id": t["recording_id"], "debut": debut, "s": t[classes].max(axis=1)}
    )


def une_fenetre(fen: pd.DataFrame, fichiers: pd.Index) -> pd.DataFrame:
    """`fen` où les `fichiers` ne gardent que leur première fenêtre."""
    return fen[(fen["debut"] == 0) | ~fen["recording_id"].isin(fichiers)]


def par_seance(point: pd.Series) -> pd.Series:
    """Savane : les trois armes ont été prises dans un même enregistrement, à 10 et 50 m à la fois,
    puis dans un autre à 150 et 350 m (secondes des noms de fichiers : même décalage entre les deux
    distances pour les trois armes). Il reste deux points de tir ; les orages se groupent par date.
    Les autres jeux ne changent pas, ni les points déjà réunis par la nouvelle recette d'import."""
    savane = point.str.startswith("savane/")
    p = point[savane].str.split("/").str[1]
    metres = p.str.extract(r"(\d+)m$", expand=False)
    cote = metres.map({"10": "pres", "50": "pres", "150": "loin", "350": "loin"})
    jour = p.str.extract(r"(\d+)oct", expand=False)
    seance = ("tirs-" + cote).where(cote.notna(), "orage-" + jour + "oct")
    seance = seance.mask(p.isin(["tirs-pres", "tirs-loin"]), p)
    if seance.isna().any():
        raise ValueError(f"points de savane non reconnus : {sorted(set(p[seance.isna()]))}")
    return point.mask(savane, "savane/" + seance.reindex(point.index))


def toutes_classes(projet: str, t: pd.DataFrame, sorties: dict, ap_ponderee) -> list[dict]:
    """AP de chaque classe extraite, par jeu et en moyenne : lecture après coup."""
    lignes = []
    for nom, (fen, classes) in sorties.items():
        hauts = fen.groupby("recording_id")[classes].max()
        ici = t[t.index.isin(hauts.index)]
        jeux = evaluables(ici)
        for c in classes if jeux else []:
            x = {}
            for j in jeux:
                u = ici[ici["jeu"] == j]
                y, s = u["y"].to_numpy(int), hauts.loc[u.index, c].to_numpy(float)
                x[j] = float(ap_ponderee(y, s, np.ones((1, len(y))))[0])
            lignes.append({"projet": projet, "sortie": nom, "classe": c,
                           "moyenne": float(np.mean(list(x.values()))), **x})  # fmt: skip
    return sorted(lignes, key=lambda x: (x["sortie"], -x["moyenne"]))


def sans_copies(t: pd.DataFrame) -> pd.DataFrame:
    """Kwata : sans les dix extraits d'archive déjà présents dans le jeu (n° 301)."""
    f = pd.read_csv(E.SORTIE.parent / "etude-kwata" / "fichiers.csv",
                    usecols=["fid", "y_corrige", "groupe"]).set_index("fid")  # fmt: skip
    bons = f.index[f["y_corrige"].notna()]
    return t[t.index.isin(bons)]


def un_projet(projet: str) -> tuple[list[dict], list[dict], dict, list[dict]]:
    import projets as P

    t = P.fichiers(projet)[["jeu", "point", "y", "duree_s"]]
    if projet == "Kwata":
        t = sans_copies(t)
    t = t.assign(point=par_seance(t["point"]))
    perch = pd.read_parquet(P.dossier(projet) / "donnees" / "logits.parquet")
    colonnes = {"classe": {"Gunshot": "Perch 2.0, Gunshot_and_gunfire", "Rain": "Perch 2.0, Rain",
                           "Kwata": "Perch 2.0, A. paniscus"}[projet],
                "variante": {"Gunshot": "Perch 2.0, tir ou Explosion",
                             "Rain": "Perch 2.0, Rain moins Stream",
                             "Kwata": "Perch 2.0, max des 6 Ateles"}[projet]}  # fmt: skip
    ref = colonnes[P.REFERENCES[projet]]
    scores = {n: scores_de(perch, [c]) for c, n in colonnes.items()}
    brut = {enc: pd.read_parquet(E.SORTIE / "stock" / projet / f"{enc}.parquet")
            for enc in (E.B24, E.B30)}  # fmt: skip
    for nom, classes in CANDIDATS[projet][B24].items():
        scores[f"{B24}, {nom}"] = scores_de(brut[E.B24], classes)
    for nom, classes in CANDIDATS[projet][B30].items():
        scores[f"{B30} partie linéaire, {nom}"] = scores_de(brut[E.B30], classes)
    duree = pd.DataFrame({"recording_id": t.index, "debut": 0.0})
    scores["Durée du fichier"] = duree.assign(s=t["duree_s"].round(2).to_numpy(float))
    lignes, ecarts = [], []

    def noter(tt: pd.DataFrame, fichiers: str) -> None:
        cas = [(tt, scores, fichiers)]
        if jeu := DUREE_TRAHIT.get(projet):
            dedans = tt.index[tt["jeu"] == jeu]
            egales = {n: une_fenetre(f, dedans) for n, f in scores.items()}
            cas += [(tt, egales, f"{fichiers}, une fenêtre : {jeu}"),
                    (tt[tt["jeu"] != jeu], scores, f"{fichiers}, sans {jeu}")]  # fmt: skip
        for x, s, nom in cas:
            a, b = mesurer(projet, x, s, ref, nom, P.C.ap_ponderee)
            lignes.extend(a)
            ecarts.extend(b)

    noter(t, "tous")
    detail = {B24: (brut[E.B24], list(E.CLASSES_24)),
              f"{B30} partie linéaire": (brut[E.B30], list(E.CLASSES_30))}  # fmt: skip

    lots = sorted((E.SORTIE / "audio" / projet).glob("lot_*.parquet"))
    accord = {}
    if lots:
        a = pd.concat([pd.read_parquet(x) for x in lots], ignore_index=True)
        ts = t[t.index.isin(set(a["recording_id"]))]
        for nom, classes in CANDIDATS[projet][B30].items():
            scores[f"{B30} entière, {nom}"] = scores_de(a, classes)
        noter(ts, "relus")
        detail[f"{B30} entière"] = (a, list(E.CLASSES_30))
        m = a.merge(brut[E.B30], on="window_id", suffixes=("", "_stock"), validate="1:1")
        c = next(iter(CANDIDATS[projet][B30].values()))
        plein, lineaire = m[c].max(axis=1), m[[f"{x}_stock" for x in c]].max(axis=1)
        relu = (m["lineaire_Gun"] - m["Gun_stock"]).abs()  # même son, même découpe : zéro
        accord = {
            "projet": projet,
            "fichiers": a["recording_id"].nunique(),
            "fenetres": len(a),
            "relecture_ecart_median": float(relu.median()),
            "relecture_ecart_99pc": float(relu.quantile(0.99)),
            "spearman_entiere_lineaire": float(plein.corr(lineaire, method="spearman")),
        }
    return lignes, ecarts, accord, toutes_classes(projet, t, detail, P.C.ap_ponderee)


def kwata_six_instants(ap_ponderee) -> tuple[list[dict], list[dict]]:
    """Sortie entière de BirdNET 3.0.1 et de Perch sur tous les sons du kwata, six fenêtres au plus
    par son, aux mêmes instants : déjà calculées par scripts/etude_kwata/ (M4A compris)."""
    d = E.SORTIE.parent / "etude-kwata"
    f = pd.read_csv(d / "fichiers.csv", usecols=["fid", "y_corrige"]).set_index("fid")
    t = pd.read_parquet(d / "scores_instants.parquet").set_index("fid")
    t = t.join(f).dropna(subset=["y_corrige"]).rename(columns={"groupe": "point"})
    t["y"] = t["y_corrige"].astype(int)
    t.index.name = "recording_id"
    ref = "Perch 2.0, max des 6 Ateles"
    noms = {ref: "Perch sans entraînement, max des 6 Ateles",
            "Perch 2.0, A. paniscus": "Perch sans entraînement, A. paniscus seul",
            f"{B30} entière, max des 4 Ateles": "BirdNET 3 s sans entraînement, max des 4",
            f"{B30} entière, A. paniscus":
                "BirdNET 3 s sans entraînement, A. paniscus seul"}  # fmt: skip
    scores = {n: pd.DataFrame({"recording_id": t.index, "s": t[c].to_numpy(float)})
              for n, c in noms.items()}  # fmt: skip
    return mesurer("Kwata", t[["jeu", "point", "y"]], scores, ref,
                   "six instants, M4A compris", ap_ponderee)  # fmt: skip


def main() -> None:
    import projets as P

    P.console_utf8()
    lignes, ecarts, accords, classes = [], [], [], []
    for p in E.PROJETS:
        a, b, c, d = un_projet(p)
        classes += d
        lignes, ecarts, accords = lignes + a, ecarts + b, accords + ([c] if c else [])
    a, b = kwata_six_instants(P.C.ap_ponderee)
    lignes, ecarts = lignes + a, ecarts + b
    for nom, t in (("mesures", lignes), ("ecarts", ecarts), ("accord", accords),
                   ("toutes_classes", classes)):  # fmt: skip
        t = pd.DataFrame(t)
        t.to_csv(E.SORTIE / f"{nom}.csv", index=False)
        print(t.round(3).to_string())


if __name__ == "__main__":
    main()
