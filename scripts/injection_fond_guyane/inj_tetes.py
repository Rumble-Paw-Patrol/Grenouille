"""Étape 4 : noter le fond et les mélanges par la logistique apprise sur les jeux publics.

    uv run --no-sync python scripts/injection_fond_guyane/inj_tetes.py tirs
    uv run --no-sync python scripts/injection_fond_guyane/inj_tetes.py kwata

Une tête par jeu noté, apprise sans lui. Tirs : la tête de `signal_tirs/tirs_perch.py`, avec le même
C. Kwata : celle de `etude_kwata`, fichiers à poids égal, sur les seules étiquettes encore valables.

Sortie : `tete_<quoi>.parquet`, une ligne par fenêtre et par tour (source, rang, tour, score).
"""

from __future__ import annotations

import sys

import inj_commun as I
import numpy as np
import pandas as pd


def a_noter(quoi: str) -> tuple[pd.DataFrame, np.ndarray]:
    """(source et rang de chaque fenêtre, embeddings) : le fond, puis les mélanges."""
    with np.load(I.SORTIE / "reference_stock.npz") as z:
        X = [z["X"].astype(np.float32)]
    lignes = [pd.DataFrame({"source": "fond", "rang": np.arange(len(X[0]))})]
    for f in sorted((I.SORTIE / "melanges").glob(f"{quoi}_*.npz")):
        with np.load(f) as z:
            X.append(z["X"].astype(np.float32))
        lignes.append(pd.DataFrame({"source": f.stem, "rang": np.arange(len(X[-1]))}))
    return pd.concat(lignes, ignore_index=True), np.concatenate(X)


def tirs(t: pd.DataFrame, Z: np.ndarray) -> list[pd.DataFrame]:
    D = I.D
    cfg, chemins = D.configuration()
    from kit.evaluation.head_benchmark import benchmark_data
    from kit.heads.head import fit_and_score

    f = pd.read_parquet(D.SORTIE / "fichiers.parquet")
    con = D.connecter(chemins["db"])
    d, X, _ = benchmark_data(con, cfg, I.ENCODEUR, target="coup_de_feu")
    con.close()
    d = d.merge(f[["recording_id", "jeu"]], on="recording_id", validate="many_to_one")
    # Tirs du Vietnam recoupés à 3 s, comme dans l'étude précédente
    vietnam = f[(f["jeu"] == "vietnam") & (f["y"] == 1)]
    garde = ~d["recording_id"].isin(vietnam["recording_id"]).to_numpy()
    with np.load(D.SORTIE / "vietnam_recoupe.npz") as z:
        X = np.concatenate([X[garde], z["X"][: len(vietnam)], Z]).astype(np.float32)
    cols = ["y", "point", "jeu"]
    d = pd.concat([d.loc[garde, cols], vietnam[cols]], ignore_index=True)
    n, out = len(d), []
    y = np.append(d["y"].to_numpy(), np.zeros(len(Z), int))
    point = np.append(d["point"].to_numpy(str), np.full(len(Z), "fond"))
    avant = pd.read_parquet(D.SORTIE / f"tete_{I.ENCODEUR}.parquet")
    for jeu in I.JEUX_TIRS:
        C = float(avant.loc[(avant["tour"] == jeu) & (avant["role"] == "test"), "C"].iloc[0])
        s = fit_and_score(
            "logistic", X, y, point, np.flatnonzero(d["jeu"] != jeu), np.arange(n, n + len(Z)), C=C
        )
        out.append(t.assign(tour=jeu, score=s))
        print(f"{jeu} : C = {C}", flush=True)
    return out


def kwata(t: pd.DataFrame, Z: np.ndarray) -> list[pd.DataFrame]:
    sys.path.insert(0, str(I.ROOT / "scripts" / "etude_kwata"))
    import commun as K

    w, X = K.fenetres_perch(pd.read_csv(K.SORTIE / "fichiers.csv", low_memory=False))
    hasard = pd.Series(np.random.default_rng(K.GRAINE).random(len(w)))
    garde = (w["y"] == 1) | (hasard.groupby(w["fid"]).rank() <= 40)  # comme `etiquettes.py`
    out = []
    for jeu in I.JEUX_KWATA:
        i = np.flatnonzero(garde & (w["jeu"] != jeu))
        a = w.iloc[i]
        poids = (1 / a.groupby("fid")["fid"].transform("size")).to_numpy()
        modele, C = K.logistique(X[i], a["y"].to_numpy(), a["groupe"].to_numpy(), poids)
        out.append(t.assign(tour=jeu, score=modele.decision_function(Z)))
        print(f"{jeu} : C = {C}, {a['fid'].nunique()} sons appris", flush=True)
    return out


if __name__ == "__main__":
    quoi = sys.argv[1]
    lignes, Z = a_noter(quoi)
    I.ecrire(
        I.SORTIE / f"tete_{quoi}.parquet",
        pd.concat({"tirs": tirs, "kwata": kwata}[quoi](lignes, Z), ignore_index=True),
    )
