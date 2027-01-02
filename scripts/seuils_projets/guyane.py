"""Scores du corpus de Guyane, sans étiquette : combien de passages un seuil y signalerait.

Ce n'est ni une présence ni une fausse alarme : personne n'a encore écouté (PROTOCOLE.md). Le jeu
test_v1 d'A. blanci et les points d'écoute de test de la partition sont écartés avant de lire un
score ; aucune étiquette ni aucun commentaire de la base n'est lu. Base et disques en lecture
seule.

Deux tables, sous `<sortie>/guyane/`, jamais versionnées :
- perch.parquet : sorties de Perch 2.0 sans entraînement, tous les passages permis
  (une fenêtre de 5 s toutes les 5 s : 24 par enregistrement de 2 minutes) ;
- tetes.parquet : les têtes logistiques en service, sur des blocs d'embeddings tirés au hasard
  (une fenêtre de 5 s toutes les 2,5 s, 47 par enregistrement : elles se recouvrent).
Les points d'écoute et les enregistrements n'y sont que des numéros.

    uv run --no-sync python scripts/seuils_projets/guyane.py --donnees <dossier data> \\
        --base <base de Blanci> [--blocs 300]
"""

from __future__ import annotations

import argparse
import os
import sqlite3
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

SORTIE = ROOT / "rapports" / "swarm-janvier" / "seuils"
ANNOTATIONS = ROOT / "detecteurs" / "Blanci" / "annotations"
STOCK = "perch_v2-bacpipe1.3.5"
ATELES = ["Ateles paniscus", "Ateles belzebuth", "Ateles chamek", "Ateles fusciceps",
          "Ateles geoffroyi", "Ateles marginatus"]  # fmt: skip
PROJETS = ("Gunshot", "Rain", "Kwata")


def permis(base: Path) -> pd.DataFrame:
    """Enregistrements hors test_v1, sur un point d'écoute d'entraînement de la partition :
    `recording_id`, `enr` et `point` (numéros), `site` (numéro), `jeu`."""
    os.environ["KIT_DETECTEUR"] = "Blanci"
    from kit.annotation.plan import TRAIN, point_levels, read_partition
    from kit.core.config import load_config
    from kit.inputs.dataset import point_of

    con = sqlite3.connect(f"{base.resolve().as_uri()}?mode=ro", uri=True)
    try:
        rec = pd.read_sql_query("SELECT recording_id, dataset, site, mic_id FROM recordings", con)
    finally:
        con.close()
    test = pd.read_csv(ANNOTATIONS / "files_ecoute" / "test_v1" / "candidats.csv",
                       usecols=["recording_id"])  # fmt: skip
    partition = read_partition(ANNOTATIONS / "plan" / "partition_v1.csv")
    niveau = point_levels(rec, partition, load_config(detecteur="Blanci"))
    garde = (niveau == TRAIN).to_numpy() & ~rec["recording_id"].isin(test["recording_id"])
    rec = rec[garde].reset_index(drop=True)
    return pd.DataFrame({
        "recording_id": rec["recording_id"], "enr": np.arange(len(rec), dtype=np.int32),
        "point": pd.factorize(point_of(rec))[0].astype(np.int16),
        "site": pd.factorize(rec["site"])[0].astype(np.int16), "jeu": rec["dataset"],
    })  # fmt: skip


def sorties_perch(donnees: Path, rec: pd.DataFrame) -> pd.DataFrame:
    rang = rec.set_index("recording_id")
    colonnes = ["recording_id", "Gunshot_and_gunfire", "Rain", *ATELES]
    parts = []
    for lot in sorted((donnees / "logits" / STOCK).glob("lot_*.parquet")):
        t = pd.read_parquet(lot, columns=colonnes)
        t = t[t["recording_id"].isin(rang.index)]
        ou = rang.loc[t["recording_id"]]
        parts.append(pd.DataFrame({
            "enr": ou["enr"].to_numpy(), "point": ou["point"].to_numpy(),
            "site": ou["site"].to_numpy(),
            "Gunshot": t["Gunshot_and_gunfire"].to_numpy(np.float32),
            "Rain": t["Rain"].to_numpy(np.float32),
            "Kwata": t[ATELES].to_numpy(np.float32).max(1),
        }))  # fmt: skip
    return pd.concat(parts, ignore_index=True)


def scores_tetes(donnees: Path, rec: pd.DataFrame, blocs: int, graine: int = 0) -> pd.DataFrame:
    """Les trois têtes en service sur `blocs` blocs (row groups) tirés au hasard du stock."""
    from kit.heads.head import Head

    tetes = {
        p: Head.load(donnees / "detecteurs" / p / "data" / "models" / "head" / f"{STOCK}-v1")
        for p in PROJETS
    }
    rang = rec.set_index("recording_id")
    liste = [
        (f, g)
        for f in sorted((donnees / "embeddings" / STOCK).rglob("*.parquet"))
        for g in range(pq.ParquetFile(f).num_row_groups)
    ]
    tires = np.random.default_rng(graine).permutation(len(liste))[:blocs]
    parts = []
    for i in sorted(tires):
        f, g = liste[i]
        t = pq.ParquetFile(f).read_row_group(g, columns=["recording_id", "offset_s", "emb"])
        noms = t["recording_id"].to_pandas()
        garde = noms.isin(rang.index).to_numpy()
        if not garde.any():
            continue
        x = t["emb"].combine_chunks().flatten().to_numpy(zero_copy_only=False)
        x = x.reshape(len(noms), -1)[garde].astype(np.float32)
        ou = rang.loc[noms[garde]]
        parts.append(pd.DataFrame({
            "bloc": i, "enr": ou["enr"].to_numpy(), "point": ou["point"].to_numpy(),
            "debut_s": t["offset_s"].to_numpy()[garde].astype(np.float32),
            **{p: np.asarray(h.decision(x), np.float32) for p, h in tetes.items()},
        }))  # fmt: skip
    return pd.concat(parts, ignore_index=True)


def main(argv: list[str] | None = None) -> int:
    a = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    a.add_argument("--donnees", type=Path, required=True, help="dossier data, lu seulement")
    a.add_argument("--base", type=Path, required=True, help="base de Blanci, lue seulement")
    a.add_argument("--blocs", type=int, default=300)
    o = a.parse_args(argv)
    dossier = SORTIE / "guyane"
    dossier.mkdir(parents=True, exist_ok=True)
    rec = permis(o.base)
    print(f"{len(rec)} enregistrements permis, {rec['point'].nunique()} points d'écoute, "
          f"{rec['site'].nunique()} sites")  # fmt: skip
    for nom, calcul in (
        ("perch", lambda: sorties_perch(o.donnees, rec)),
        ("tetes", lambda: scores_tetes(o.donnees, rec, o.blocs)),
    ):
        if not (dossier / f"{nom}.parquet").exists():
            t = calcul()
            t.to_parquet(dossier / f"{nom}.parquet", index=False)
            print(f"{nom} : {len(t)} fenêtres, {t['enr'].nunique()} enregistrements, "
                  f"{t['point'].nunique()} points d'écoute", flush=True)  # fmt: skip
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
