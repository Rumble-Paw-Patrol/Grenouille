"""Étape 2 : Perch 2.0 sur les 87 tirs du Vietnam recoupés à 3,00 s, puis tête et sortie « tir ».

    uv run --no-sync python scripts/signal_tirs/tirs_perch.py      (10 minutes environ ; reprise)

Dans le stock, ces tirs durent de 3,4 à 6,8 s et les bruits 3,0 s : la durée seule sépare les
classes. Le recoupage est celui des descripteurs (`tirs_descripteurs.lire`). Contrôle : 24 fichiers
inchangés sont aussi encodés et comparés au stock. Base, audio et stocks : lecture seule.

La tête est la logistique du kit, jeu tenu à l'écart. Pour chaque jeu noté (« tour »), elle note
aussi les jeux d'apprentissage, chacun par une tête apprise sur les deux autres (`role` interne).

Sorties (rapports/swarm-janvier/signal-tirs/) : `vietnam_recoupe.npz`, `controle_perch.json`,
`tete_<encodeur>.parquet` (tour, role, recording_id, score), `logit.parquet`.
"""

from __future__ import annotations

import json

import numpy as np
import pandas as pd
import tirs_descripteurs as D

CLASSE = "Gunshot_and_gunfire"
SR_PERCH, FENETRE_S = 32_000, 5.0
CONTROLES = 24
AUTRES = ("birdnet-bacpipe1.3.5", "birdnet_v3_0-3.0.1")  # repères, tirs du Vietnam non recoupés


def encoder(cfg: dict, raw, f: pd.DataFrame) -> tuple[np.ndarray, np.ndarray]:
    """(embeddings, sortie « coup de feu ») des fichiers de `f`, une fenêtre de 5 s chacun."""
    import onnxruntime as ort

    from kit.core.audio import cut_windows, resample
    from kit.core.config import weights_dir

    onnx = weights_dir(cfg) / "bacpipe/perch_v2/perch_v2_no_dft.onnx"
    classes = onnx.with_name("labels.txt").read_text(encoding="utf-8").split("\n")
    colonne = [c.strip() for c in classes].index(CLASSE)
    options = ort.SessionOptions()
    options.intra_op_num_threads = 2
    s = ort.InferenceSession(str(onnx), options, providers=["CPUExecutionProvider"])
    X, z = [], []
    for r in f.itertuples():
        _, x, sr = D.lire(raw / r.path, r.jeu)
        lot = cut_windows(resample(x, sr, SR_PERCH), SR_PERCH, [(0.0, FENETRE_S)])
        emb, label = s.run(["embedding", "label"], {"inputs": lot})
        X.append(emb.reshape(-1))
        z.append(label[0, colonne])
    return np.array(X, dtype=np.float32), np.array(z, dtype=np.float32)


def scores_tete(d: pd.DataFrame, X: np.ndarray, grille: list[float]) -> pd.DataFrame:
    """Scores de la logistique : jeu tenu à l'écart, et jeux d'apprentissage notés chacun par une
    tête apprise sur les deux autres, au même C."""
    from kit.heads.head import choose_C, fit_and_score

    y, point, jeu = d["y"].to_numpy(), d["point"].to_numpy(), d["jeu"].to_numpy()
    parts = []

    def noter(train, test, C, tour, role) -> None:
        s = fit_and_score("logistic", X, y, point, train, test, C=C)
        parts.append(pd.DataFrame({"recording_id": d["recording_id"].to_numpy()[test], "score": s,
                                   "tour": tour, "role": role, "C": C}))  # fmt: skip

    for tour in D.JEUX:
        train, test = np.flatnonzero(jeu != tour), np.flatnonzero(jeu == tour)
        C = choose_C("logistic", X, y, point, train, grille)
        noter(train, test, C, tour, "test")
        for j in D.JEUX:
            if j != tour:
                noter(train[jeu[train] != j], train[jeu[train] == j], C, tour, "interne")
        print(f"  {tour} : C = {C}", flush=True)
    t = pd.concat(parts)
    return t.groupby(["tour", "role", "recording_id"], as_index=False).agg(
        score=("score", "max"), C=("C", "first")
    )


def main() -> None:
    cfg, chemins = D.configuration()
    from kit.evaluation.head_benchmark import benchmark_data

    con = D.connecter(chemins["db"])
    f = D.fichiers_ranges()
    lots = sorted((chemins["logits"] / D.ENCODEUR).glob("lot_*.parquet"))
    logits = pd.concat([pd.read_parquet(p, columns=["window_id", CLASSE]) for p in lots])
    for enc in (D.ENCODEUR, *AUTRES):
        sortie = D.SORTIE / f"tete_{enc}.parquet"
        if sortie.exists():
            continue
        d, X, _ = benchmark_data(con, cfg, enc, target="coup_de_feu")
        d = d.drop(columns="point").merge(
            f[["recording_id", "jeu", "point"]], on="recording_id", validate="many_to_one")
        if enc == D.ENCODEUR:
            d = d.merge(logits, on="window_id", how="left", validate="one_to_one")
            stock = d.groupby("recording_id")[CLASSE].max().rename("logit_stock")
            tirs = f[(f["jeu"] == "vietnam") & (f["y"] == 1)]
            temoins = f.drop(tirs.index).sample(CONTROLES, random_state=D.GRAINE)
            cache = D.SORTIE / "vietnam_recoupe.npz"
            if not cache.exists():
                Xn, zn = encoder(cfg, chemins["raw"], pd.concat([tirs, temoins]))
                np.savez(cache, X=Xn, z=zn)
            Xn, zn = (np.load(cache)[k] for k in "Xz")
            n = len(tirs)
            rang = d.drop_duplicates("recording_id").reset_index().set_index("recording_id")
            i = rang.loc[temoins["recording_id"], "index"].to_numpy()
            cos = (X[i] * Xn[n:]).sum(1) / np.linalg.norm(X[i], axis=1)
            cos /= np.linalg.norm(Xn[n:], axis=1)
            controle = {"temoins": len(i), "cosinus_min": float(cos.min()), "ecart_logit_max":
                        float(np.abs(d[CLASSE].to_numpy()[i] - zn[n:]).max())}  # fmt: skip
            (D.SORTIE / "controle_perch.json").write_text(json.dumps(controle, indent=1))
            print(controle, flush=True)
            if controle["cosinus_min"] < 0.999:
                raise SystemExit("Perch recalculé ne retrouve pas le stock")
            garde = ~d["recording_id"].isin(tirs["recording_id"]).to_numpy()
            neufs = tirs[["recording_id", "y", "point", "jeu"]].assign(**{CLASSE: zn[:n]})
            d = pd.concat([d.loc[garde, list(neufs.columns)], neufs], ignore_index=True)
            X = np.concatenate([X[garde], Xn[:n]])
            z = d.groupby("recording_id")[CLASSE].max().rename("logit")
            D.ecrire(D.SORTIE / "logit.parquet", pd.concat([z, stock], axis=1).reset_index())
        print(enc, X.shape, flush=True)
        D.ecrire(sortie, scores_tete(d, X, cfg["head"]["C_grid"]))
    con.close()


if __name__ == "__main__":
    main()
