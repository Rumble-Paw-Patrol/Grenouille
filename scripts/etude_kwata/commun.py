"""Table des sons du kwata et calculs partagés de l'étude (`scripts/etude_kwata/RAPPORT.md`).

Tout est lu seulement : base et stocks du détecteur Kwata, fiches des jeux téléchargés
(`data/external/kwata/`), sons M4A décodés par `decoder_m4a.ps1`. Les sorties vont dans
`rapports/swarm-janvier/etude-kwata/` (jamais versionné : noms d'auteurs, lieux, dates).

Un fichier est positif s'il porte un intervalle `kwata` (tout Ateles) ; l'étiquette vient de la
fiche du jeu public, posée sur le fichier entier. Personne du projet n'a écouté ces sons.
"""

from __future__ import annotations

import os
import re
import sqlite3
import sys
import unicodedata
from pathlib import Path

import numpy as np
import pandas as pd

RACINE = Path(__file__).resolve().parents[2]
SORTIE = RACINE / "rapports" / "swarm-janvier" / "etude-kwata"
KWATA = Path("F:/data/detecteurs/Kwata")
BASE = KWATA / "data" / "db" / "detecteur.sqlite"
EXTERNE = Path("F:/data/external/kwata")
GRAINE = 20270101
C_GRILLE = (0.001, 0.01, 0.1, 1.0, 10.0)  # celle de config/default.yaml, section head

ATELES = [
    "Ateles paniscus",
    "Ateles belzebuth",
    "Ateles chamek",
    "Ateles fusciceps",
    "Ateles geoffroyi",
    "Ateles marginatus",
]

_ORIGINAL = re.compile(r"Original:.*?([VS])_?(\d+)_(\d+)")
_AUDIOMOTH = re.compile(r"[0-9A-F]{16}")  # numéro de série, lu dans l'en-tête du WAV
_FICHE = re.compile(r"_([VS])_(\d+)_(\d+)(?:_|$)")


def choisir_kwata() -> None:
    """À appeler avant d'importer le kit, qui lit les cibles du détecteur à l'import."""
    os.environ["KIT_DETECTEUR"] = str(RACINE / "detecteurs" / "Kwata")
    if str(RACINE) not in sys.path:
        sys.path.insert(0, str(RACINE))


def bande_originale(notes: str) -> tuple[str, int, int] | None:
    """(série, bande, prise) de l'original que nomme une fiche d'extrait du Tierstimmenarchiv
    (« Mastered Recording - Original: B: V1803_19_Pos_24_20 »), sinon None."""
    m = _ORIGINAL.search(str(notes))
    return (m.group(1), int(m.group(2)), int(m.group(3))) if m else None


def bande_de_fiche(uid: str) -> tuple[str, int, int] | None:
    """(série, bande, prise) d'une fiche « TSA:Ateles_geoffroyi_V_1803_19_1 »."""
    m = _FICHE.search(str(uid))
    return (m.group(1), int(m.group(2)), int(m.group(3))) if m else None


def copies_d_archive(fiches: pd.DataFrame) -> dict[str, str | None]:
    """{uid d'un extrait : uid de son original, ou None si l'original n'est pas dans le jeu}."""
    originaux = {}
    for uid in fiches["uid"]:
        if b := bande_de_fiche(uid):
            originaux.setdefault(b, uid)
    out = {}
    for uid, notes in zip(fiches["uid"], fiches["notes"], strict=True):
        if b := bande_originale(notes):
            out[uid] = originaux.get(b)
    return out


def _cle(texte: object) -> str:
    """Nom sans accent, espace ni ponctuation : « French Guiana » et « French-Guiana » (nom de
    dossier dans la base) donnent la même clé."""
    t = unicodedata.normalize("NFKD", str(texte)).encode("ascii", "ignore").decode()
    return re.sub(r"[^A-Za-z0-9]+", "-", t).strip("-")


def points_de_fiche(fiches: pd.DataFrame) -> list[str]:
    """Point de chaque son d'après sa fiche (colonnes pays, auteur, mic_id) : un auteur dans un
    pays, de la même façon pour la base et les M4A.

    Une fiche sans pays prend celui de l'auteur s'il n'en a qu'un. Deux comptes dont des sons
    portent le même numéro d'AudioMoth font un seul point : mêmes appareils, donc pas
    indépendants. Le numéro seul ne fait jamais un point.
    """
    auteurs = [_cle(a) for a in fiches["auteur"]]
    connus: dict[str, set[str]] = {}
    for a, p in zip(auteurs, fiches["pays"], strict=True):
        if pd.notna(p):
            connus.setdefault(a, set()).add(_cle(p))
    points = []
    for a, p in zip(auteurs, fiches["pays"], strict=True):
        seul = connus.get(a, set())
        pays = _cle(p) if pd.notna(p) else next(iter(seul)) if len(seul) == 1 else "pays-inconnu"
        points.append(f"{pays}/{a}")
    micros = [str(m) if _AUDIOMOTH.fullmatch(str(m)) else None for m in fiches["mic_id"]]
    for micro in sorted({m for m in micros if m}):
        lies = {p for p, m in zip(points, micros, strict=True) if m == micro}
        points = [min(lies) if p in lies else p for p in points]
    return points


def _observations() -> pd.DataFrame:
    """Fiches d'iNaturalist, d'observation.org et du Tierstimmenarchiv, une ligne par son ;
    `cle` : nom du son sans extension."""
    lots = []
    for d in ("inat_ateles_paniscus", "inat_ateles", "inat_confusions"):
        lots.append(pd.read_csv(EXTERNE / d / "observations.csv").assign(source=d))
    lots.append(
        pd.read_csv(EXTERNE / "obsorg_alouatta_macconnelli" / "observations.csv").assign(
            source="obsorg_alouatta_macconnelli"
        )
    )
    tsa = pd.read_csv(EXTERNE / "tierstimmenarchiv" / "fiches.csv")
    lots.append(
        tsa.rename(columns={"author": "auteur", "sound_quality": "qualite"}).assign(
            source="tierstimmenarchiv"
        )
    )
    t = pd.concat(lots, ignore_index=True).dropna(subset=["fichier_local"])
    t["cle"] = [Path(f).stem for f in t["fichier_local"]]
    return t


def etiquettes_valables(spans: pd.DataFrame, intervals: pd.DataFrame) -> pd.DataFrame:
    """Une étiquette par enregistrement écouté (recording_id, label), d'après les seuls
    intervalles encore valables (`kit.inputs.dataset.current_intervals`, dernière version de
    chaque extrait) : `kwata` s'il en reste un sûr, sinon `kwata_uncertain`, sinon la première
    autre ; `custom_aucun` (négatif) si la dernière écoute a tout retiré."""
    choisir_kwata()
    from kit.inputs.dataset import current_intervals

    iv = intervals.merge(spans[["span_id", "recording_id"]], on="span_id")
    valables = current_intervals(spans, iv)
    rang = valables["label"].map({"kwata": 0, "kwata_uncertain": 1}).fillna(2)
    premier = (
        valables.assign(rang=rang)
        .sort_values(["rang", "interval_id"])
        .groupby("recording_id")["label"]
        .first()
    )
    fids = pd.Series(spans["recording_id"].unique(), name="recording_id")
    return fids.to_frame().assign(label=fids.map(premier).fillna("custom_aucun"))


def table_fichiers() -> pd.DataFrame:
    """Une ligne par son : les 147 de la base, puis les M4A décodés (`lot` = « m4a »).

    Colonnes : fid, lot, jeu, chemin, espece, genre, auteur, duree_s, label (celui du dépôt), y
    (1, 0, NaN pour un douteux), original (pour un extrait d'archive), label_corrige et y_corrige
    (un extrait prend l'étiquette de son original ; NaN si l'original est déjà dans le jeu :
    doublon), groupe (point : `points_de_fiche` pour
    iNaturalist et observation.org, zoo et bande au Tierstimmenarchiv, un extrait sous celui de
    son original).
    """
    con = sqlite3.connect(f"file:{BASE.as_posix()}?mode=ro", uri=True)
    base = pd.read_sql_query(
        "SELECT r.recording_id AS fid, r.dataset AS jeu, r.path, r.site, r.mic_id, "
        "r.duration_s AS duree_s, r.qc_flags FROM recordings r",
        con,
    )
    spans = pd.read_sql_query(
        "SELECT span_id, recording_id, start_s, end_s, created_at FROM spans", con
    )
    intervals = pd.read_sql_query(
        "SELECT interval_id, span_id, start_s, end_s, label FROM intervals", con
    )
    con.close()
    labels = etiquettes_valables(spans, intervals).rename(columns={"recording_id": "fid"})
    base = labels.merge(base, on="fid", validate="one_to_one")  # dans l'ordre des écoutes
    prov = pd.concat([pd.read_csv(f) for f in sorted((KWATA / "provenance").glob("*.csv"))])
    base = base.merge(prov, left_on="path", right_on="fichier", how="left")
    base["cle"] = [Path(s).stem for s in base["source"]]
    obs = _observations()
    meta = obs[["cle", "espece", "auteur", "qualite", "date", "sound", "uid", "notes", "obs_id",
                "pays"]]  # fmt: skip
    base = base.merge(meta, on="cle", how="left", validate="one_to_one")
    base["chemin"] = [str(KWATA / "audio" / p) for p in base["path"]]
    base["lot"] = "base"
    base["groupe"] = base["site"].astype(str) + "/" + base["mic_id"].astype(str)

    m4a = obs[obs["fichier_local"].str.endswith(".m4a")].copy()
    m4a["fid"] = "m4a_" + m4a["cle"]
    m4a["lot"], m4a["jeu"] = "m4a", "inaturalist"
    m4a["chemin"] = [str(SORTIE / "m4a" / f"{c}.wav") for c in m4a["cle"]]
    genre = m4a["espece"].str.split().str[0].str.lower()
    m4a["label"] = np.where(genre == "ateles", "kwata", "custom_" + genre)
    t = pd.concat([base, m4a], ignore_index=True)
    fiche = t["jeu"].isin(["inaturalist", "observation-org"])
    t.loc[fiche, "groupe"] = points_de_fiche(t[fiche])

    sauim = t["jeu"] == "sauim"
    t.loc[sauim, "auteur"] = "sauim"
    t.loc[sauim, "espece"] = np.where(
        t.loc[sauim, "label"] == "custom_fond", "fond", "Saguinus bicolor"
    )
    t["genre"] = t["espece"].str.split().str[0]
    t["auteur"] = t["auteur"].fillna("inconnu")
    t["y"] = [_y(v) for v in t["label"]]

    fiches = obs[obs["source"] == "tierstimmenarchiv"]
    par_uid = t.dropna(subset=["uid"]).set_index("uid")
    t["original"], t["label_corrige"] = None, t["label"]
    for uid, orig in copies_d_archive(fiches).items():
        if uid not in par_uid.index:
            continue
        ligne = t["uid"] == uid
        t.loc[ligne, "original"] = orig or "absent du jeu"
        if orig in par_uid.index:
            t.loc[ligne, "groupe"] = par_uid.at[orig, "groupe"]
            t.loc[ligne, "label_corrige"] = "doublon"
    # Même contenu à l'octet près (deux sons d'une même observation) : le premier est gardé
    octets = t["cle"].map(obs.set_index("cle")["sha256"])
    t.loc[octets.notna() & octets.duplicated(), "label_corrige"] = "doublon"
    t["y_corrige"] = [_y(v) for v in t["label_corrige"]]
    colonnes = ["fid", "lot", "jeu", "chemin", "espece", "genre", "auteur", "groupe", "duree_s",
                "qualite", "date", "sound", "label", "y", "original", "label_corrige",
                "y_corrige", "uid", "obs_id", "qc_flags"]  # fmt: skip
    return t[colonnes]


def _y(label: str) -> float:
    if label == "kwata":
        return 1.0
    return 0.0 if str(label).startswith("custom_") else float("nan")


# --- Mesures ---------------------------------------------------------------------------------


def ap(y: np.ndarray, s: np.ndarray) -> float:
    """Précision moyenne, celle de scikit-learn (ex æquo compris), en numpy : des dizaines de
    milliers d'appels pour les tirages avec remise. NaN avec une seule classe."""
    y, s = np.asarray(y).astype(int), np.asarray(s, dtype=float)
    if len(y) == 0 or y.min() == y.max():
        return float("nan")
    ordre = np.argsort(-s, kind="stable")
    y, s = y[ordre], s[ordre]
    fins = np.append(np.flatnonzero(np.diff(s)), len(s) - 1)  # dernier rang de chaque score
    vrais = np.cumsum(y)[fins]
    return float((np.diff(vrais, prepend=0) * vrais / (fins + 1)).sum() / vrais[-1])


def auc(y: np.ndarray, s: np.ndarray) -> float:
    """Chance qu'un positif tiré au hasard dépasse un négatif tiré au hasard (ex æquo : ½)."""
    from scipy.stats import rankdata

    y = np.asarray(y).astype(int)
    if len(y) == 0 or y.min() == y.max():
        return float("nan")
    n = int(y.sum())
    somme = rankdata(s)[y == 1].sum()
    return float((somme - n * (n + 1) / 2) / (n * (len(y) - n)))


def tirages_groupes(groupes: np.ndarray, n: int, rng: np.random.Generator) -> list[np.ndarray]:
    """`n` tirages avec remise des groupes (auteurs, points) : rangs des lignes tirées."""
    codes, noms = pd.factorize(np.asarray(groupes))
    rangs = [np.flatnonzero(codes == k) for k in range(len(noms))]
    return [
        np.concatenate([rangs[k] for k in rng.integers(0, len(noms), len(noms))]) for _ in range(n)
    ]


def intervalle(
    f, y: np.ndarray, s: np.ndarray, groupes: np.ndarray, n: int = 1000, graine: int = GRAINE
) -> tuple[float, float]:
    """Bornes à 95 % de `f(y, s)` par tirage avec remise des groupes (centiles) ; un tirage à
    une seule classe est écarté, et moins de la moitié de valides donne (NaN, NaN)."""
    y, s = np.asarray(y), np.asarray(s)
    vals = [f(y[i], s[i]) for i in tirages_groupes(groupes, n, np.random.default_rng(graine))]
    vals = np.array([v for v in vals if np.isfinite(v)])
    if len(vals) < n / 2:
        return float("nan"), float("nan")
    return float(np.quantile(vals, 0.025)), float(np.quantile(vals, 0.975))


def logistique(
    X: np.ndarray,
    y: np.ndarray,
    groupes: np.ndarray,
    poids: np.ndarray | None = None,
    c: float | None = None,
):
    """(modèle, C) : logistique L2 standardisée, classes équilibrées, C choisi par AP sur 3 plis
    groupés des seules données d'apprentissage (`c` : valeur imposée, sans plis). `poids` : un
    par ligne (fichier ramené à 1, par exemple)."""
    from sklearn.linear_model import LogisticRegression
    from sklearn.model_selection import StratifiedGroupKFold
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler

    y = np.asarray(y).astype(int)
    w = np.ones(len(y)) if poids is None else np.asarray(poids, dtype=float)

    def fit(i, c):
        wi = w[i].copy()
        for k in (0, 1):  # même masse aux deux classes
            wi[y[i] == k] /= wi[y[i] == k].sum()
        m = make_pipeline(StandardScaler(), LogisticRegression(C=c, max_iter=300))
        return m.fit(X[i], y[i], logisticregression__sample_weight=wi * len(i))

    tous = np.arange(len(y))
    if c is not None:
        return fit(tous, c), c
    plis = []
    if min(len(set(np.asarray(groupes)[y == k])) for k in (0, 1)) >= 2:
        plis = list(StratifiedGroupKFold(3, shuffle=True, random_state=0).split(X, y, groupes))
    notes = []
    for essai in C_GRILLE:
        vals = [
            ap(y[b], fit(a, essai).decision_function(X[b]))
            for a, b in plis
            if len(set(y[a])) == 2 and len(set(y[b])) == 2
        ]
        notes.append(np.mean(vals) if vals else -np.inf)
    c = C_GRILLE[int(np.argmax(notes))] if np.isfinite(max(notes)) else 0.01
    return fit(tous, c), c


def fmt(x: float, d: int = 2) -> str:
    return "—" if x is None or not np.isfinite(x) else f"{x:.{d}f}".replace(".", ",")


def fenetres_perch(t: pd.DataFrame) -> tuple[pd.DataFrame, np.ndarray]:
    """(fenêtres de 5 s au pas de 2,5 s, embeddings) de Perch 2.0 pour tous les sons de `t` à
    étiquette corrigée : stock pour la base, `encoder.py` pour les M4A. Colonnes ajoutées aux
    fenêtres : fid, offset_s, logit (max des six Ateles), paniscus, et celles du son."""
    data, X = charger_stock("perch_v2-bacpipe1.3.5")
    lots = sorted((KWATA / "data" / "logits" / "perch_v2-bacpipe1.3.5").glob("lot_*.parquet"))
    lg = pd.concat([pd.read_parquet(f, columns=["window_id", *ATELES]) for f in lots])
    data = data.merge(lg, on="window_id", how="left", validate="one_to_one")
    w = pd.DataFrame({"fid": data["recording_id"], "offset_s": data["offset_s"]})
    w["logit"], w["paniscus"] = data[ATELES].max(axis=1), data["Ateles paniscus"]
    for e in ATELES:
        w[e] = data[e]
    blocs, embs = [w], [X]
    for fid in t.loc[t["lot"] == "m4a", "fid"]:
        z = np.load(SORTIE / "encodage_perch" / f"{fid}.npz")
        b = pd.DataFrame(z["l5"], columns=ATELES).assign(fid=fid, offset_s=z["grille"])
        b["logit"], b["paniscus"] = b[ATELES].max(axis=1), b["Ateles paniscus"]
        blocs.append(b)
        embs.append(z["e5"])
    w, X = pd.concat(blocs, ignore_index=True), np.concatenate(embs).astype(np.float32)
    cols = ["fid", "lot", "jeu", "genre", "espece", "auteur", "groupe", "y_corrige", "duree_s"]
    w = w.merge(t[cols], on="fid", how="left")
    garder = w["y_corrige"].notna().to_numpy()
    w = w[garder].reset_index(drop=True)
    return w.assign(y=w["y_corrige"].astype(int)), X[garder]


def charger_stock(encodeur: str) -> tuple[pd.DataFrame, np.ndarray]:
    """(fenêtres, embeddings) d'un stock du détecteur, rangés par fichier puis décalage, par le
    chemin du kit ; les fichiers douteux n'y sont pas. Base ouverte en lecture seule."""
    choisir_kwata()
    from kit.core.config import load_config
    from kit.evaluation.head_benchmark import benchmark_data

    con = sqlite3.connect(f"file:{BASE.as_posix()}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    cfg = load_config(None, RACINE / "detecteurs" / "Kwata")
    data, X, _ = benchmark_data(con, cfg, encodeur, target="kwata")
    con.close()
    data = data.reset_index(drop=True)
    data["offset_s"] = [float(w.rsplit(":", 1)[1].split("/")[0]) for w in data["window_id"]]
    ordre = np.lexsort((data["offset_s"], data["recording_id"]))
    return data.iloc[ordre].reset_index(drop=True), np.asarray(X)[ordre]
