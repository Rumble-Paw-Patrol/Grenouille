"""Point 1 : à quelle échelle les fenêtres se ressemblent-elles ?

    uv run python scripts/structure_acoustique/point1_variance.py

Lit `resultats/tirage.parquet` et, par encodeur, l'échantillon extrait par `extraire.py`
(`rapports/structure_acoustique/<encodeur>/`). Ne garde que l'échantillon équilibré par point
(rôle `equilibre`). Écrit dans `resultats/` :

- `point1_parts.csv` : par encodeur et par sous-ensemble (tout, 2026, 2023), la part de chaque
  niveau (campagne, point, jour, enregistrement, fenêtre) : composante de variance avec son
  intervalle à 95 % (tirage avec remise des points dans chaque campagne) et part brute de la
  somme des carrés (comparable à `variance_partition`) ;
- `point1_facteurs.csv` : part de variance expliquée par la tranche horaire, la pluie et, en
  2023, le mois : brute, puis à point égal ;
- `point1_sans_campagne.csv` : les parts recalculées sans chaque campagne à tour de rôle ;
- `point1_effectifs.csv` : campagnes, points, jours, enregistrements et fenêtres de chaque calcul ;
- `point1.json` : réglages, graine, commit.
"""

from __future__ import annotations

import argparse
import json
import time

import commun as C
import numpy as np
import pandas as pd
import partition as P

SUBSETS = {"tout": None, "2026": "2026", "2023": "2023"}
FACTORS = {
    "tout": ("tranche", "pluie"),
    "2026": ("tranche", "pluie"),
    "2023": ("tranche", "pluie", "mois"),
}


def load(encoder: str) -> tuple[pd.DataFrame, np.ndarray]:
    """Fenêtres de l'échantillon équilibré d'un encodeur, avec leurs facteurs, et embeddings."""
    folder = C.TRAVAIL / encoder
    sample = pd.read_parquet(folder / "echantillon.parquet")
    X = np.load(folder / "X16_echantillon.npy", mmap_mode="r")
    draw = pd.read_parquet(C.RESULTATS / "tirage.parquet")
    data = sample.reset_index(names="row").merge(draw, on=["recording_id", "t"], validate="1:1")
    data = data[data["equilibre"]].reset_index(drop=True)
    return data, np.asarray(X[data["row"].to_numpy()], dtype=np.float32)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--tirages", type=int, default=1000)
    ap.add_argument("--graine", type=int, default=2026)
    args = ap.parse_args()
    t0 = time.time()
    parts, factors, loo, counts = [], [], [], []
    for encoder in C.ENCODEURS:
        data, X = load(encoder)
        for subset, dataset in SUBSETS.items():
            keep = (
                np.ones(len(data), bool)
                if dataset is None
                else (data["dataset"] == dataset).to_numpy()
            )
            d, Xs = data[keep], X[keep]
            key = {"encodeur": encoder, "sous_ensemble": subset}
            names = FACTORS[subset]
            stats = P.point_statistics(
                Xs, d["campagne"], d["point"], d["jour"], d["recording_id"],
                factors={f: d[f].to_numpy() for f in names},
            )  # fmt: skip
            est = P.components(stats)
            draws = P.bootstrap(stats, args.tirages, args.graine, factors=names)
            raw = P.nested_sums_of_squares(
                Xs, {"campagne": d["campagne"], "point": d["point"], "jour": d["jour"],
                     "enregistrement": d["recording_id"]},
            )  # fmt: skip
            raw["part_fenetre"] = raw.pop("part_reste")
            for level in P.LEVELS:
                lo, hi = P.interval(draws[f"part_{level}"])
                parts.append({**key, "niveau": level, "part": est[f"part_{level}"], "bas": lo,
                              "haut": hi, "part_brute": raw[f"part_{level}"],
                              "composante": est[f"composante_{level}"]})  # fmt: skip
            for f in names:
                share = P.factor_share(stats, f)
                row = {**key, "facteur": f, "modalites": len(stats.factors[f][0])}
                for kind in ("brute", "dans_point"):
                    lo, hi = P.interval(draws[f"{f}_{kind}"])
                    row |= {kind: share[kind], f"{kind}_bas": lo, f"{kind}_haut": hi}
                factors.append(row)
            out = P.leave_one_campaign_out(stats)
            loo.append(out[["sans", *[f"part_{level}" for level in P.LEVELS]]].assign(**key))
            counts.append(
                {
                    **key,
                    "campagnes": d["campagne"].nunique(),
                    "points": d["point"].nunique(),
                    "jours": d.groupby("point")["jour"].nunique().sum(),
                    "enregistrements": d["recording_id"].nunique(),
                    "fenetres": len(d),
                    "fenetres_pluie": int((d["pluie"] == "pluie").sum()),
                    "variance_totale": est["total"],
                }
            )
            shares = "  ".join(f"{k} {100 * est[f'part_{k}']:.1f}" for k in P.LEVELS)
            print(f"{C.NOMS[encoder]:14s} {subset:5s} {shares}", flush=True)
    first = ["encodeur", "sous_ensemble"]
    pd.DataFrame(parts).round(5).to_csv(C.RESULTATS / "point1_parts.csv", index=False)
    pd.DataFrame(factors).round(5).to_csv(C.RESULTATS / "point1_facteurs.csv", index=False)
    loo = pd.concat(loo, ignore_index=True)
    loo[[*first, *[c for c in loo if c not in first]]].round(5).to_csv(
        C.RESULTATS / "point1_sans_campagne.csv", index=False
    )
    pd.DataFrame(counts).round(5).to_csv(C.RESULTATS / "point1_effectifs.csv", index=False)
    info = {"tirages": args.tirages, "graine": args.graine, "commit": C.git_commit(),
            "tirage": json.loads((C.RESULTATS / "tirage.json").read_text("utf-8"))["tirage"],
            "duree_s": round(time.time() - t0)}  # fmt: skip
    (C.RESULTATS / "point1.json").write_text(
        json.dumps(info, indent=2, ensure_ascii=False), "utf-8"
    )


if __name__ == "__main__":
    main()
