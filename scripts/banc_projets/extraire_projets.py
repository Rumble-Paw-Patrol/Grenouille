"""Étape 1 du banc des projets : fenêtres étiquetées et embeddings des trois encodeurs, en lecture
seule depuis F:, rangés sur C: pour que le calcul ne relise plus le disque externe.

    uv run --no-sync python scripts/banc_projets/extraire_projets.py --projet Gunshot
    uv run --no-sync python scripts/banc_projets/extraire_projets.py --projet Gunshot --bandes

Écrit sous rapports/swarm-janvier/banc-projets/<Projet>/donnees/ :
- <encodeur>/fenetres.parquet, X16.npy, meta.json : toutes les fenêtres étiquetées (les doutes
  sont déjà écartés par le kit), fichiers communs aux trois encodeurs et aux logits ;
- fichiers.parquet : une ligne par fichier ; voisins.parquet : quasi-doublons entre points ;
- logits.parquet : sorties de Perch sans entraînement, par fenêtre de Perch ;
- bandes.csv (--bandes) : bande de fréquences réelle de chaque jeu et classe, lue dans l'audio.
Aucune tête n'est apprise et aucun score n'est comparé ici.
"""

from __future__ import annotations

import argparse
import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd
import projets as P

MIN_ECOUTE = 0.95  # un négatif écouté à moins de 95 % n'est pas jugé (règle S4 du kit)
FICHIERS_BANDE = 60  # fichiers lus par jeu et par classe
SECONDES_BANDE = 60.0


def connecter(db: Path) -> sqlite3.Connection:
    """Base en lecture seule. `immutable` quand le journal est vide : SQLite n'écrit alors même
    pas ses fichiers de service à côté de la base, sur F:."""
    journal = db.with_name(db.name + "-wal")
    vide = not journal.exists() or journal.stat().st_size == 0
    uri = f"file:{db.as_posix()}?mode=ro" + ("&immutable=1" if vide else "")
    con = sqlite3.connect(uri, uri=True)
    con.row_factory = sqlite3.Row
    return con


def fichiers_communs(tables: list[pd.DataFrame]) -> pd.Index:
    """Fichiers présents partout, sans les négatifs écoutés en partie."""
    partiels = set()
    for t in tables:
        partiels |= set(t.loc[(t["y"] == 0) & (t["listened"] < MIN_ECOUTE), "recording_id"])
    communs = set.intersection(*(set(t["recording_id"]) for t in tables)) - partiels
    return pd.Index(sorted(communs), name="recording_id")


def table_fichiers(f: pd.DataFrame, enregistrements: pd.DataFrame) -> pd.DataFrame:
    g = f.groupby("recording_id")
    if (g["y"].nunique() > 1).any():
        raise ValueError("un fichier porte des fenêtres des deux classes : clip entier attendu")
    e = g[["jeu", "source", "point", "y"]].first()
    r = enregistrements.set_index("recording_id").loc[e.index]
    e["duree_s"], e["frequence_hz"] = r["duration_s"], r["sample_rate"]
    n = e.groupby("jeu")["y"].agg(pos="sum", tous="size")
    bons = n.index[(n["pos"] >= P.MIN_FICHIERS) & (n["tous"] - n["pos"] >= P.MIN_FICHIERS)]
    return e.assign(note=e["jeu"].isin(bons)).sort_index()


def paires_voisines(f: pd.DataFrame, X: np.ndarray, seuil: float = P.VOISIN) -> pd.DataFrame:
    """Paires de fichiers de points différents dont deux fenêtres ont un cosinus ≥ `seuil`."""
    X = X.astype(np.float32)
    X /= np.maximum(np.linalg.norm(X, axis=1, keepdims=True), 1e-9)
    point = pd.factorize(f["point"])[0]
    rec = f["recording_id"].to_numpy()
    morceaux = []
    for a in range(0, len(X), 1000):
        S = X[a : a + 1000] @ X.T
        i, j = np.nonzero(S >= seuil)
        garde = (point[a + i] != point[j]) & (a + i < j)
        i, j = i[garde], j[garde]
        morceaux.append(pd.DataFrame({"a": rec[a + i], "b": rec[j], "cosinus": S[i, j]}))
    p = pd.concat(morceaux, ignore_index=True)
    return p.groupby(["a", "b"], as_index=False)["cosinus"].max()


def scores_logits(lg: pd.DataFrame, spec: dict) -> pd.DataFrame:
    """Colonnes « classe » et « variante » (max ou différence), selon cibles.yaml."""
    out = pd.DataFrame({"window_id": lg["window_id"], "classe": lg[spec["classe"]]})
    v = spec.get("variante")
    if v:
        cols = v["classes"]
        out["variante"] = (
            lg[cols].max(axis=1) if v["formule"] == "max"
            else lg[cols[0]] - lg[cols[1:]].max(axis=1)
        )  # fmt: skip
    return out


def extraire(projet: str, sortie: Path = P.SORTIE) -> None:
    P.choisir(projet)
    from kit.core.config import config_path
    from kit.evaluation.head_benchmark import benchmark_data
    from kit.inputs.labels import foundation_classes, resolve_target

    cfg, C = P.configuration(projet), P.C
    con = connecter(config_path(cfg, "db"))
    r = pd.read_sql_query(
        "SELECT recording_id, dataset AS jeu, duration_s, sample_rate FROM recordings", con
    )
    tables, embeddings = [], []
    for enc in P.ENCODEURS:
        f, X, _ = benchmark_data(con, cfg, enc, target=resolve_target())
        X16 = X.astype(np.float16)
        ecart = float(np.abs(X16.astype(np.float32) - X).max())
        f = f.merge(r[["recording_id", "jeu"]], on="recording_id", how="left", validate="m:1")
        f["source"] = f["jeu"].map(P.source_de)
        f["point"] = f["jeu"] + "/" + f["point"].astype(str)
        tables.append(f)
        embeddings.append(X16)
        print(f"{projet} {enc} : {len(f)} fenêtres, arrondi en 16 bits au plus {ecart:.1e}")
    con.close()

    d = config_path(cfg, "logits") / P.PERCH
    lots = sorted(d.glob("lot_*.parquet"))
    if not lots:
        raise SystemExit(f"{projet} : pas de logits dans {d}")
    lg = pd.concat([pd.read_parquet(x) for x in lots], ignore_index=True)
    perch = tables[P.ENCODEURS.index(P.PERCH)]
    avec = perch["window_id"].isin(set(lg["window_id"]))
    sans = set(perch.loc[~avec, "recording_id"])
    communs = fichiers_communs(tables).difference(pd.Index(sorted(sans)))
    for enc, f in zip(P.ENCODEURS, tables, strict=True):
        perdus = f["recording_id"].nunique() - len(communs)
        print(f"{projet} {enc} : {perdus} fichiers écartés, absents ailleurs ou écoutés en partie")

    racine = P.dossier(projet, sortie) / "donnees"
    e = None
    for enc, f, X in zip(P.ENCODEURS, tables, embeddings, strict=True):
        ici = f["recording_id"].isin(communs).to_numpy()
        f, X = f.loc[ici, P.COLONNES].reset_index(drop=True), X[ici]
        ordre = f.sort_values(["recording_id", "offset_s"], kind="stable").index.to_numpy()
        f, X = f.iloc[ordre].reset_index(drop=True), X[ordre]
        t = table_fichiers(f, r)
        if e is not None and not t["y"].equals(e["y"]):
            raise ValueError("la vérité d'un fichier dépend de l'encodeur")
        e = t
        if enc == P.PERCH:
            paires = paires_voisines(f, X)
            codes = scores_logits(lg, foundation_classes(enc, resolve_target()))
            logits = f[["window_id", "recording_id"]].merge(codes, on="window_id", validate="1:1")
        dd = P.dossier_donnees(projet, enc, sortie)
        C.ecrire_atomique(dd / "fenetres.parquet", lambda p, f=f: f.to_parquet(p, index=False))

        def sauver(tmp: Path, X=X) -> None:
            with tmp.open("wb") as flux:
                np.save(flux, X)

        C.ecrire_atomique(dd / "X16.npy", sauver)
        C.ecrire_json(dd / "meta.json", {"empreinte": P.empreinte(f, X), "fenetres": len(f),
                                         "fichiers": len(t), "dimensions": X.shape[1]})  # fmt: skip
    C.ecrire_atomique(racine / "fichiers.parquet", lambda p: e.to_parquet(p))
    C.ecrire_atomique(racine / "voisins.parquet", lambda p: paires.to_parquet(p, index=False))
    C.ecrire_atomique(racine / "logits.parquet", lambda p: logits.to_parquet(p, index=False))
    entre = paires["a"].map(e["source"]) != paires["b"].map(e["source"])
    print(f"{len(e)} fichiers, {int(e['y'].sum())} positifs, {e['point'].nunique()} points ; "
          f"{len(paires)} paires voisines (cosinus ≥ {P.VOISIN}) entre points, dont "
          f"{int(entre.sum())} entre sources")  # fmt: skip
    print(decrire(e).to_string())


def auc(y: np.ndarray, s: np.ndarray) -> float:
    """Probabilité qu'un positif dépasse un négatif, quel que soit le sens (0,5 à 1)."""
    from sklearn.metrics import roc_auc_score

    if len(np.unique(y)) < 2:
        return float("nan")
    a = float(roc_auc_score(y, s))
    return max(a, 1 - a)


def decrire(e: pd.DataFrame) -> pd.DataFrame:
    """Effectifs de chaque jeu, et ce que la durée (au dixième de seconde) ou la fréquence
    d'échantillonnage suffiraient à deviner (AUC, 0,5 : rien ; 1 : tout)."""
    lignes = {}
    for j, g in e.groupby("jeu"):
        pos = g["y"] == 1
        lignes[j] = {
            "source": g["source"].iloc[0], "note": bool(g["note"].iloc[0]),
            "fichiers": len(g), "positifs": int(pos.sum()),
            "points": g["point"].nunique(), "points_positifs": g.loc[pos, "point"].nunique(),
            "auc_duree": round(auc(g["y"], g["duree_s"].round(1)), 2),
            "auc_frequence": round(auc(g["y"], g["frequence_hz"]), 2),
        }  # fmt: skip
    return pd.DataFrame(lignes).T


def bande_hz(x: np.ndarray, sr: int, part: float = 0.99) -> float:
    """Fréquence sous laquelle tient `part` de l'énergie, après préaccentuation (différence d'un
    échantillon à l'autre) : sans elle, le grave du vent cacherait la coupure haute."""
    from scipy.signal import welch

    x = np.diff(x - x.mean())
    if len(x) < 64 or not np.any(x):
        return float("nan")
    hz, p = welch(x, sr, nperseg=min(1024, len(x)))
    return float(hz[np.searchsorted(np.cumsum(p) / p.sum(), part)])


def bandes(projet: str, sortie: Path = P.SORTIE) -> pd.DataFrame:
    """Bande réelle d'un échantillon de fichiers de chaque jeu et classe ; audio lu seulement."""
    import soundfile as sf

    P.choisir(projet)
    from kit.core.config import config_path

    cfg = P.configuration(projet)
    con = connecter(config_path(cfg, "db"))
    chemin = pd.read_sql_query("SELECT recording_id, path FROM recordings", con)
    con.close()
    chemin = chemin.set_index("recording_id")["path"]
    audio = config_path(cfg, "raw")
    e = P.fichiers(projet, sortie)
    e = e.assign(h=P._hasard(pd.Series(e.index, index=e.index))).sort_values("h")
    lignes = []
    for rec, r in e.groupby(["jeu", "y"]).head(FICHIERS_BANDE).iterrows():
        fichier = Path(chemin[rec])
        fichier = fichier if fichier.is_absolute() else audio / fichier
        with sf.SoundFile(fichier) as s:
            x = s.read(int(SECONDES_BANDE * s.samplerate), always_2d=True)[:, 0]
            lignes.append({"jeu": r["jeu"], "y": r["y"], "bande_hz": bande_hz(x, s.samplerate)})
    t = pd.DataFrame(lignes)
    g = t.groupby(["jeu", "y"])["bande_hz"]
    out = g.quantile([0.1, 0.5, 0.9]).unstack().round(0)
    out.columns = ["bande_10pc", "bande_mediane", "bande_90pc"]
    out.insert(0, "fichiers_lus", g.size())
    valides = t.dropna()
    a = valides.groupby("jeu")[["y", "bande_hz"]].apply(lambda d: auc(d["y"], d["bande_hz"]))
    out["auc_bande"] = a.round(2).reindex(out.index.get_level_values(0)).to_numpy()
    P.C.ecrire_atomique(P.dossier(projet, sortie) / "donnees" / "bandes.csv",
                        lambda p: out.to_csv(p))  # fmt: skip
    print(out.to_string())
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--projet", required=True, choices=P.PROJETS)
    ap.add_argument("--sortie", type=Path, default=P.SORTIE)
    ap.add_argument("--bandes", action="store_true", help="mesurer seulement la bande des jeux")
    a = ap.parse_args()
    P.console_utf8()
    (bandes if a.bandes else extraire)(a.projet, a.sortie)


if __name__ == "__main__":
    main()
