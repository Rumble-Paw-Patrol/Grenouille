"""Étape 1 : une lecture du stock d'un encodeur, tout ce dont les mesures ont besoin.

Lecture seule du stock et de la base (ouverte en `mode=ro`). Écrit dans `--sortie` :

- `fenetres.parquet` : fenêtres étiquetées (labels du kit, `dataset.training_set`, jeu gelé
  exclu), avec `row` (ligne du stock), `part` (partition), `split` (`train` : validation
  croisée ; `test` : enregistrements de la file `test_v1`, jamais appris), `fold` (folds du kit,
  `dataset.benchmark_folds`, calculés sans le jeu gelé ni `test_v1`), `point`, `listened`,
  `gated` ;
- `X16_fenetres.npy` : leurs embeddings float16, tels que dans le stock ;
- `minmax.npz` : minimum et maximum par dimension de chaque partition lue (formats `_dim`) ;
- `echantillon.npz` : un échantillon aléatoire simple de fenêtres de tout le stock (graine
  fixée), pour la fidélité géométrique et l'ACP ;
- `pca.npz` : base de l'ACP, ajustée sur la moitié paire de l'échantillon (l'autre moitié sert
  à juger la reconstruction, hors ajustement) ;
- `tailles.csv` : octets après zstd de chaque format sur des blocs de `BLOCK` fenêtres
  contiguës, chacun dans une partition tirée au hasard (échelles `_dim` : celles de la
  partition entière) ;
- `partitions.csv` : chaque partition, ses lignes, ses octets Parquet de `emb` ;
- `meta.json` : encodeur, effectifs, empreinte des labels, versions, commit.
"""

from __future__ import annotations

import argparse
import json
import os
import sqlite3
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
import sklearn

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("KIT_DETECTEUR", "Blanci")  # lu à l'import de kit
sys.path.insert(0, str(Path(__file__).resolve().parent))

import formats as F  # noqa: E402

from kit.core.config import load_config  # noqa: E402
from kit.core.db import encoder_params  # noqa: E402
from kit.embedding.store import EmbeddingStore, gated_mask  # noqa: E402
from kit.evaluation.oof import labels_fingerprint  # noqa: E402
from kit.inputs.dataset import benchmark_folds, gap_radius_of, training_set  # noqa: E402
from kit.inputs.frozen import frozen_recordings  # noqa: E402

TEST_FILE = ROOT / "detecteurs/Blanci/annotations/files_ecoute/test_v1/candidats.csv"
PCA_MAX = 512  # plus grande ACP essayée (formats.FORMATS)
BLOCK = 8192  # fenêtres par bloc comprimé (24 Mo de float16 brut en dimension 1536)
LEVELS = (3, 19)  # zstd : niveau par défaut de Parquet et niveau élevé (repères du 08/12)


def git_commit() -> str:
    out = subprocess.run(
        ["git", "-C", str(ROOT), "rev-parse", "HEAD"], capture_output=True, text=True
    )
    return out.stdout.strip()


def read_emb(path: Path) -> np.ndarray:
    """Colonne `emb` d'une partition en float16 (n, dim), sans conversion."""
    column = pq.read_table(path, columns=["emb"]).column("emb").combine_chunks()
    dim = column.type.list_size
    values = column.flatten().to_numpy(zero_copy_only=False)
    return values.astype(np.float16, copy=False).reshape(-1, dim)


def emb_parquet_bytes(path: Path) -> int:
    """Octets comprimés de la colonne `emb` dans le Parquet (métadonnées, sans lecture)."""
    md = pq.ParquetFile(path).metadata
    total = 0
    for g in range(md.num_row_groups):
        rg = md.row_group(g)
        for c in range(rg.num_columns):
            col = rg.column(c)
            if col.path_in_schema.split(".")[0] == "emb":
                total += col.total_compressed_size
    return total


def sizes_of(
    name: str, X16: np.ndarray, lo: np.ndarray, hi: np.ndarray, pca: F.Pca | None
) -> dict[int, dict[str, int]]:
    coded = F.encode(name, X16, lo, hi, pca)
    return {level: F.compressed_size(coded, level) for level in LEVELS}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--encodeur", required=True)
    ap.add_argument("--stock", required=True, type=Path, help="racine des stocks d'embeddings")
    ap.add_argument("--sortie", required=True, type=Path)
    ap.add_argument("--echantillon", type=int, default=40_000, help="fenêtres tirées du stock")
    ap.add_argument("--tailles-mo", type=float, default=256.0, help="float16 brut à comprimer")
    ap.add_argument("--graine", type=int, default=0)
    args = ap.parse_args()
    out = args.sortie
    out.mkdir(parents=True, exist_ok=True)
    t0 = time.time()

    cfg = load_config(detecteur="Blanci")
    cfg["plan"]["hold_out_test"] = False  # test_v1 est séparé plus bas : la garde le viderait
    db = Path(cfg["paths"]["db"])
    con = sqlite3.connect(f"file:{db.as_posix()}?mode=ro", uri=True)  # lecture seule
    con.row_factory = sqlite3.Row  # comme kit.core.db.connect
    params = encoder_params(con, args.encodeur)
    store = EmbeddingStore(args.stock, args.encodeur)
    paths, meta = store.load_meta()
    if not len(meta):
        raise SystemExit(f"stock vide : {store.directory}")
    counts = np.array([pq.ParquetFile(p).metadata.num_rows for p in paths])
    offsets = np.concatenate([[0], np.cumsum(counts)])
    part_of_row = np.repeat(np.arange(len(paths)), counts)
    print(f"{args.encodeur} : {len(paths)} partitions, {len(meta)} fenêtres", flush=True)

    # --- Labels du kit, jeu gelé exclu ; test_v1 jamais appris ---------------------------------
    frozen = frozen_recordings(cfg)
    test_ids = set(pd.read_csv(TEST_FILE, usecols=["recording_id"])["recording_id"].astype(str))
    data = training_set(
        con, meta.assign(dur_s=params["window_s"]), frozen, gap_radius_of(cfg)
    ).copy()
    data["gated"] = gated_mask(meta)[data["row"].to_numpy()]
    data["split"] = np.where(data["recording_id"].astype(str).isin(test_ids), "test", "train")
    assignment = benchmark_folds(
        con, cfg["head"]["n_splits"], cfg["head"]["seed"], frozen | test_ids
    )
    data["fold"] = [
        assignment.get(str(p), -1) if s == "train" else -1
        for p, s in zip(data["point"], data["split"], strict=True)
    ]
    data["part"] = part_of_row[data["row"].to_numpy()]
    data = data.sort_values("row", kind="stable").reset_index(drop=True)
    keep = [
        "window_id", "recording_id", "offset_s", "y", "row", "part", "split", "fold", "point",
        "site", "listened", "gated", "suspect_fn",
    ]  # fmt: skip
    data[[c for c in keep if c in data]].to_parquet(out / "fenetres.parquet", index=False)
    print(
        f"fenêtres étiquetées : {len(data)} (train {int((data.split == 'train').sum())}, "
        f"test {int((data.split == 'test').sum())}), positives {int(data.y.sum())}",
        flush=True,
    )

    # --- Tirages (graine fixée) ------------------------------------------------------------------
    rng = np.random.default_rng(args.graine)
    sample_rows = np.sort(rng.choice(len(meta), min(args.echantillon, len(meta)), replace=False))
    dim = int(params["dim"])
    # Tailles : blocs contigus de BLOCK fenêtres (l'ordre du stock, fenêtres voisines côte à
    # côte, comme dans un fichier), un par partition tirée au hasard, jusqu'au budget.
    n_blocks = max(1, int(args.tailles_mo * 2**20 // (BLOCK * dim * 2)))
    blocks: dict[int, int] = {}  # partition -> première ligne du bloc
    for i in rng.permutation(len(paths)):
        if len(blocks) == n_blocks:
            break
        if counts[i] >= BLOCK:
            blocks[int(i)] = int(rng.integers(0, counts[i] - BLOCK + 1))

    # --- Lecture du stock ------------------------------------------------------------------------
    needed = set(data["part"].tolist()) | set(part_of_row[sample_rows].tolist()) | set(blocks)
    los = np.full((len(paths), dim), np.nan, dtype=np.float32)
    his = np.full((len(paths), dim), np.nan, dtype=np.float32)
    X_lab = np.empty((len(data), dim), dtype=np.float16)
    X_smp = np.empty((len(sample_rows), dim), dtype=np.float16)
    held: dict[int, np.ndarray] = {}
    size_rows = []
    lab_rows = data["row"].to_numpy()
    for k, i in enumerate(sorted(needed)):
        X = read_emb(paths[i])
        if X.shape != (counts[i], dim):
            raise SystemExit(f"forme inattendue {X.shape} dans {paths[i]}")
        los[i], his[i] = X.min(axis=0), X.max(axis=0)  # exacts en float16
        sel = np.flatnonzero((lab_rows >= offsets[i]) & (lab_rows < offsets[i + 1]))
        X_lab[sel] = X[lab_rows[sel] - offsets[i]]
        sel = np.flatnonzero((sample_rows >= offsets[i]) & (sample_rows < offsets[i + 1]))
        X_smp[sel] = X[sample_rows[sel] - offsets[i]]
        if i in blocks:
            held[i] = X = X[blocks[i] : blocks[i] + BLOCK].copy()
            for name in F.FORMATS:
                if name.startswith("pca"):
                    continue  # après l'ajustement de l'ACP
                for level, s in sizes_of(name, X, los[i], his[i], None).items():
                    size_rows.append({"part": i, "format": name, "level": level, "n": len(X), **s})
        if (k + 1) % 25 == 0 or k + 1 == len(needed):
            print(f"  {k + 1}/{len(needed)} partitions lues ({time.time() - t0:.0f} s)", flush=True)

    # --- ACP : ajustée sur la moitié paire de l'échantillon ----------------------------------
    fit_half = np.arange(len(sample_rows)) % 2 == 0
    pca = F.Pca.fit(X_smp[fit_half].astype(np.float32), min(PCA_MAX, dim))
    np.savez(out / "pca.npz", mean=pca.mean, components=pca.components)
    for i, X in held.items():
        for name in F.FORMATS:
            if name.startswith("pca"):
                for level, s in sizes_of(name, X, los[i], his[i], pca).items():
                    size_rows.append({"part": i, "format": name, "level": level, "n": len(X), **s})

    # --- Écritures -------------------------------------------------------------------------------
    np.save(out / "X16_fenetres.npy", X_lab)
    np.savez(
        out / "echantillon.npz",
        rows=sample_rows,
        part=part_of_row[sample_rows],
        X16=X_smp,
        fit_half=fit_half,
    )
    np.savez(out / "minmax.npz", lo=los, hi=his)
    parts = pd.DataFrame(
        {
            "part": np.arange(len(paths)),
            "path": [p.relative_to(store.directory).as_posix() for p in paths],
            "n": counts,
            "emb_parquet_bytes": [emb_parquet_bytes(p) for p in paths],
            "file_bytes": [p.stat().st_size for p in paths],
            "bloc_tailles": [blocks.get(i, -1) for i in range(len(paths))],
        }
    )
    parts.to_csv(out / "partitions.csv", index=False)
    pd.DataFrame(size_rows).to_csv(out / "tailles.csv", index=False)
    info = {
        "encodeur": args.encodeur,
        "stock": store.directory.as_posix(),
        "dim": dim,
        "window_s": params["window_s"],
        "n_partitions": len(paths),
        "n_fenetres_stock": int(len(meta)),
        "n_echantillon": int(len(sample_rows)),
        "blocs_tailles": {
            paths[i].relative_to(store.directory).as_posix(): b for i, b in blocks.items()
        },
        "fenetres_par_bloc": BLOCK,
        "graine": args.graine,
        "n_enregistrements_geles": len(frozen),
        "n_enregistrements_test_v1": len(test_ids),
        "empreinte_labels": labels_fingerprint(con, cfg),
        "commit": git_commit(),
        "versions": {
            "python": sys.version.split()[0],
            "numpy": np.__version__,
            "pandas": pd.__version__,
            "pyarrow": pa.__version__,
            "scikit-learn": sklearn.__version__,
        },
        "duree_s": round(time.time() - t0),
    }
    (out / "meta.json").write_text(json.dumps(info, indent=2, ensure_ascii=False), "utf-8")
    print(f"fini en {time.time() - t0:.0f} s → {out}", flush=True)


if __name__ == "__main__":
    main()
