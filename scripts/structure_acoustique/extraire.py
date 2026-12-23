"""Étape 2 : une lecture du stock d'un encodeur, tout ce dont l'étude a besoin.

    uv run python scripts/structure_acoustique/extraire.py --encodeur perch_v2-bacpipe1.3.5

Lecture seule du stock (`paths.embeddings` du détecteur, ou `--stock`) et de la base. Écrit dans
`rapports/structure_acoustique/<encodeur>/` (gros fichiers, non versionnés) :

- `echantillon.parquet` et `X16_echantillon.npy` : une fenêtre par position de
  `resultats/tirage.parquet`, embeddings float16 tels que dans le stock, dans le même ordre ;
- `annotees.parquet` et `X16_annotees.npy` : toutes les fenêtres des enregistrements qui portent
  une annotation (table `spans` ou `labels`), pour les mesures sur les labels ;
- `meta.json` : effectifs, positions sans fenêtre, durée, commit.

Fenêtre d'une position : le tirage donne un début `t` sur une grille de 5 s. La fenêtre retenue
est celle dont le centre est le plus proche du centre de ce créneau (`t` + 2,5 s) : la fenêtre
de 5 s qui commence à `t` pour Perch, celle de 3 s qui commence vers `t` + 1 s pour BirdNET.
Deux positions d'un enregistrement étant à 5 s au moins, deux fenêtres retenues ne se chevauchent
jamais. Une position sans fenêtre à moins d'un demi-pas (fin d'un fichier court) est écartée.
"""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import commun as C
import numpy as np
import pandas as pd

from kit.core.config import config_path, load_config  # noqa: E402
from kit.core.db import encoder_params  # noqa: E402
from kit.embedding.store import EmbeddingStore  # noqa: E402


def nearest_windows(meta: pd.DataFrame, targets: pd.DataFrame, tolerance: float) -> pd.DataFrame:
    """Pour chaque ligne de `targets` (recording_id, t, cible), la ligne de `meta` du même
    enregistrement dont `offset_s` est le plus proche de `cible`, à `tolerance` près.

    Renvoie `targets` avec `row` (indice dans `meta`) et `offset_s`, sans les positions orphelines.
    """
    m = meta[["recording_id", "offset_s"]].reset_index(names="row")
    m = m[m["recording_id"].isin(set(targets["recording_id"]))]
    m = m.astype({"offset_s": "float64"}).sort_values("offset_s", kind="stable")
    t = targets.astype({"cible": "float64"}).sort_values("cible", kind="stable")
    out = pd.merge_asof(
        t,
        m,
        left_on="cible",
        right_on="offset_s",
        by="recording_id",
        direction="nearest",
        tolerance=tolerance,
    )
    return out.dropna(subset=["row"]).astype({"row": "int64"})


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--encodeur", required=True, choices=C.ENCODEURS)
    ap.add_argument("--stock", type=Path, default=None, help="racine des stocks d'embeddings")
    args = ap.parse_args()
    t0 = time.time()
    cfg = load_config(detecteur="Blanci")
    con = C.connect(config_path(cfg, "db"))
    params = encoder_params(con, args.encodeur)
    window_s, dim = float(params["window_s"]), int(params["dim"])
    store = EmbeddingStore(args.stock or config_path(cfg, "embeddings"), args.encodeur)
    out = C.TRAVAIL / args.encodeur
    out.mkdir(parents=True, exist_ok=True)

    draw = pd.read_parquet(C.RESULTATS / "tirage.parquet", columns=["recording_id", "t"])
    draw["cible"] = draw["t"] + (C.SLOT_S - window_s) / 2
    annotated = {
        r[0]
        for table in ("spans", "labels l JOIN windows w USING (window_id)")
        for r in con.execute(f"SELECT DISTINCT recording_id FROM {table}")
    }
    wanted = set(draw["recording_id"])
    paths = list(store.fragments())
    if not paths:
        raise SystemExit(f"stock vide : {store.directory}")
    print(f"{args.encodeur} : {len(paths)} partitions, {len(draw)} positions, "
          f"{len(annotated)} enregistrements annotés", flush=True)  # fmt: skip

    hops = []
    samples, sample_X, labelled, labelled_X = [], [], [], []
    for k, path in enumerate(paths):
        ids = store.read_meta(path)
        hit_draw = ids["recording_id"].isin(wanted).to_numpy()
        hit_lab = ids["recording_id"].isin(annotated).to_numpy()
        if not (hit_draw.any() or hit_lab.any()):
            continue
        meta, emb = store.read(path)
        if emb.shape[1] != dim:
            raise SystemExit(f"dimension {emb.shape[1]} au lieu de {dim} dans {path}")
        if not hops:
            first = meta[meta["recording_id"] == meta["recording_id"].iloc[0]]["offset_s"]
            hops.append(float(np.diff(np.sort(first.to_numpy()))[:1].min(initial=window_s)))
        picked = nearest_windows(
            meta, draw[draw["recording_id"].isin(ids["recording_id"])], hops[0] / 2
        )
        samples.append(picked.assign(window_id=meta["window_id"].to_numpy()[picked["row"]]))
        sample_X.append(emb[picked["row"].to_numpy()].astype(np.float16, copy=False))
        rows = np.flatnonzero(hit_lab)
        labelled.append(meta.iloc[rows])
        labelled_X.append(emb[rows].astype(np.float16, copy=False))
        del meta, emb
        if (k + 1) % 10 == 0 or k + 1 == len(paths):
            print(f"  {k + 1}/{len(paths)} partitions ({time.time() - t0:.0f} s)", flush=True)

    sample = pd.concat(samples, ignore_index=True).drop(columns=["row", "cible"])
    X = np.concatenate(sample_X)
    order = np.lexsort((sample["t"].to_numpy(), sample["recording_id"].to_numpy()))
    sample, X = sample.iloc[order].reset_index(drop=True), X[order]
    if sample.duplicated(["recording_id", "t"]).any():
        raise SystemExit(
            "une position a deux fenêtres : un enregistrement est dans deux partitions"
        )
    sample.to_parquet(out / "echantillon.parquet", index=False)
    np.save(out / "X16_echantillon.npy", X)
    lab = pd.concat(labelled, ignore_index=True)
    lab.to_parquet(out / "annotees.parquet", index=False)
    np.save(out / "X16_annotees.npy", np.concatenate(labelled_X))
    info = {
        "encodeur": args.encodeur,
        "stock": store.directory.as_posix(),
        "dim": dim,
        "window_s": window_s,
        "pas_s": hops[0],
        "positions_tirees": int(len(draw)),
        "fenetres_echantillon": int(len(sample)),
        "positions_sans_fenetre": int(len(draw) - len(sample)),
        "enregistrements_annotes": int(lab["recording_id"].nunique()),
        "fenetres_annotees": int(len(lab)),
        "commit": C.git_commit(),
        "duree_s": round(time.time() - t0),
    }
    (out / "meta.json").write_text(json.dumps(info, indent=2, ensure_ascii=False), "utf-8")
    print(json.dumps(info, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
