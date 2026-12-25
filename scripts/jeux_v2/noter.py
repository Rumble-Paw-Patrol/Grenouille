"""Note tout le corpus avec une tête apprise sur l'entraînement seul (4 minutes par encodeur).

    uv run python scripts/jeux_v2/noter.py --encodeur perch_v2-bacpipe1.3.5

Tête : régression logistique du kit (`heads.head.train_head`), réglage C choisi par validation
croisée par point d'écoute. Elle apprend sur les fenêtres écoutées des lots 1 et 2, et rien
d'autre : aucun enregistrement ni aucun point d'écoute du test (vérifié, le script s'arrête sinon).

Lit le stock d'embeddings partition par partition (lecture seule) et écrit dans
`rapports/autonomie-noel/jeux/scores/` : `<encodeur>.parquet`, une ligne par enregistrement avec
`score` (maximum de ses fenêtres, en logit), `score3` (troisième meilleure fenêtre), `offset_s`
(début de la meilleure) et `fenetres` ; `<encodeur>.json`, la recette (effectifs, C, empreinte des
étiquettes, commit). Reprise : une partition déjà notée (`parties/<encodeur>/`) est sautée si la
tête est la même.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import time

import commun_jeux as J
import numpy as np
import pandas as pd

S = J.structure()


def resumer(ids: np.ndarray, offsets: np.ndarray, scores: np.ndarray) -> pd.DataFrame:
    """Par enregistrement : meilleur score, troisième meilleur, début de la meilleure fenêtre."""
    d = pd.DataFrame({"recording_id": ids, "offset_s": offsets, "score": scores})
    d = d.sort_values(["recording_id", "score"], ascending=[True, False], kind="stable")
    rang = d.groupby("recording_id").cumcount()
    out = d[rang == 0].set_index("recording_id")
    out["score3"] = d[rang == 2].set_index("recording_id")["score"]
    out["fenetres"] = d.groupby("recording_id").size()
    return out.reset_index()


def main() -> None:
    from kit.core.config import config_path
    from kit.embedding.store import EmbeddingStore
    from kit.heads.head import train_head

    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--encodeur", required=True, choices=S.ENCODEURS)
    args = ap.parse_args()
    t0 = time.time()
    cfg, con = J.ouvrir()
    rec = J.enregistrements(con, cfg)
    data, X = J.fenetres_etiquetees(con, args.encodeur, rec)
    train = (data["jeu"] == J.TRAIN).to_numpy()
    if set(data.loc[train, "niveau"]) != {J.TRAIN}:
        raise SystemExit("un enregistrement d'entraînement vient d'un point de test")
    if set(data.loc[train, "point"]) & set(data.loc[~train, "point"]):
        raise SystemExit("un point d'écoute est des deux côtés")
    y = data["y"].to_numpy().astype(int)
    head = train_head(
        X[train],
        y[train],
        data.loc[train, "point"].to_numpy(),
        cfg["head"]["C_grid"],
        seed=cfg["head"]["seed"],
    )
    lignes = sorted(f"{w}:{v}" for w, v in zip(data.loc[train, "window_id"], y[train], strict=True))
    empreinte = hashlib.sha256("\n".join(lignes).encode()).hexdigest()[:16]
    print(
        f"{args.encodeur} : {train.sum()} fenêtres, {y[train].sum()} positives, "
        f"{data.loc[train, 'point'].nunique()} points, meta {head.meta}",
        flush=True,
    )

    store = EmbeddingStore(config_path(cfg, "embeddings"), args.encodeur)
    parties = J.SORTIES / "scores" / "parties" / f"{args.encodeur}-{empreinte}"
    parties.mkdir(parents=True, exist_ok=True)
    chemins = list(store.fragments())
    if not chemins:
        raise SystemExit(f"stock vide : {store.directory}")
    for k, chemin in enumerate(chemins):
        nom = "_".join(chemin.relative_to(store.directory).with_suffix("").parts)
        cible = parties / f"{nom}.parquet"
        if cible.exists():
            continue
        meta, emb = store.read(chemin)
        s = np.concatenate(
            [
                head.decision(np.asarray(emb[i : i + 65536], dtype=np.float32))
                for i in range(0, len(emb), 65536)
            ]
        )
        table = resumer(meta["recording_id"].to_numpy(), meta["offset_s"].to_numpy(), s)
        provisoire = cible.with_suffix(".tmp")
        table.to_parquet(provisoire, index=False)
        provisoire.replace(cible)
        del meta, emb
        if (k + 1) % 10 == 0 or k + 1 == len(chemins):
            print(f"  {k + 1}/{len(chemins)} partitions ({time.time() - t0:.0f} s)", flush=True)
    tout = pd.concat([pd.read_parquet(p) for p in sorted(parties.glob("*.parquet"))])
    if tout["recording_id"].duplicated().any():
        raise SystemExit("un enregistrement est dans deux partitions")
    tout.to_parquet(J.SORTIES / "scores" / f"{args.encodeur}.parquet", index=False)
    info = {
        "encodeur": args.encodeur,
        "entrainement": "lot1 et lot2, dernière version de chaque écoute, A. blanci sûr",
        "enregistrements_train": int(data.loc[train, "recording_id"].nunique()),
        "points_train": int(data.loc[train, "point"].nunique()),
        "fenetres_train": int(train.sum()),
        "fenetres_positives_train": int(y[train].sum()),
        "C": float(head.meta["C"]) if "C" in head.meta else None,
        "empreinte_etiquettes": empreinte,
        "enregistrements_notes": int(len(tout)),
        "commit": S.git_commit(),
        "duree_s": round(time.time() - t0),
    }
    chemin = J.SORTIES / "scores" / f"{args.encodeur}.json"
    chemin.write_text(json.dumps(info, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(info, ensure_ascii=False))


if __name__ == "__main__":
    main()
