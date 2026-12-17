"""À quel point deux sons se ressemblent-ils, selon ce qu'ils partagent ? En cosinus moyen.

    uv run python scripts/structure_acoustique/similarite.py

Même question que le point 1 (`point1_variance.py`), dite en similarité et non en part de variance :
pour des embeddings de norme 1, la moitié de l'écart quadratique entre deux fenêtres est
1 − cosinus. Campagnes de 2026, échantillon équilibré par point de `resultats/tirage.parquet`.
Écrit dans `resultats/` :

- `similarite_partage.csv` : cosinus moyen de toutes les paires de fenêtres qui partagent
  l'enregistrement, le jour au même point, le point, la campagne, ou rien (deux campagnes) ;
- `similarite_pluie.csv` : cosinus moyen de deux enregistrements (leurs 4 × 4 paires de
  fenêtres) : pluie et pluie d'un autre site, pluie et calme d'un autre site, calme et calme d'un
  autre site, pluie et calme du même point. « Pluie » et « calme » viennent du logit « Rain » de
  Perch 2.0, non vérifié à l'oreille ; il est calculé à partir de l'embedding de Perch 2.0, donc
  pour cet encodeur la ressemblance des pluies tient en partie à la définition.

Chaque campagne pèse autant, et chaque point autant dans sa campagne ; intervalle à 95 % par tirage
avec remise des points dans chaque campagne, comme au point 2.
"""

from __future__ import annotations

import commun as C
import numpy as np
import pandas as pd
import voisins as V
from point2_voisins import load_all

PARTAGES = ("enregistrement", "jour", "point", "campagne", "autre_campagne")


def mean_cosines(X: np.ndarray, keys: np.ndarray, batch: int = 1000) -> np.ndarray:
    """(fenêtres, partages) : cosinus moyen de chaque fenêtre avec toutes celles de chaque
    catégorie (nan si aucune). La fenêtre elle-même n'est pas comptée."""
    X, n, c = V.unit(X), len(X), len(PARTAGES)
    out = np.full((n, c), np.nan)
    for start in range(0, n, batch):
        rows = np.arange(start, min(start + batch, n))
        sim = X[rows] @ X.T
        cat = np.minimum(V.categories(keys[rows], keys), c - 1)  # autre passage, autre site : idem
        cat[np.arange(len(rows)), rows] = -1
        for j in range(c):
            at = cat == j
            total = at.sum(axis=1)
            with np.errstate(invalid="ignore"):
                out[rows, j] = np.where(at, sim, 0).sum(axis=1, dtype=np.float64) / total
    return out


def recording_cosines(
    Q: np.ndarray, A: np.ndarray, q: pd.DataFrame, a: pd.DataFrame, same: str
) -> np.ndarray:
    """Cosinus moyen de chaque enregistrement de `q` avec ceux de `a` du même point
    (`same="point"`) ou d'un autre site (`same="ailleurs"`, chaque autre site pesant autant).
    `Q` et `A` : moyennes des fenêtres normées, dont le produit est la moyenne des cosinus."""
    sim = Q @ A.T
    if same == "point":
        at = q["point"].to_numpy()[:, None] == a["point"].to_numpy()[None, :]
        with np.errstate(invalid="ignore"):
            return np.where(at, sim, 0).sum(axis=1) / at.sum(axis=1)
    sites = a["site"].to_numpy()
    means = np.stack([sim[:, sites == s].mean(axis=1) for s in np.unique(sites)], axis=1)
    means[q["site"].to_numpy()[:, None] == np.unique(sites)[None, :]] = np.nan
    return np.nanmean(means, axis=1)


def summary(values: np.ndarray, frame: pd.DataFrame) -> dict:
    keep = ~np.isnan(values)
    means = V.point_means(values[keep, None], frame.loc[keep, "point"], frame.loc[keep, "campagne"])
    est, lo, hi, _ = V.weighted_interval(means, 1000, 2026)
    return {"cosinus": est[0], "bas": lo[0], "haut": hi[0], "n": int(keep.sum()),
            "points": len(means),
            "campagnes": means.index.get_level_values("campagne").nunique()}  # fmt: skip


def main() -> None:
    shared, rain = [], []
    for encoder in C.ENCODEURS:
        data, X = load_all(encoder)
        in_2026 = (data["dataset"] == "2026").to_numpy()
        keep = in_2026 & data["equilibre"].to_numpy()
        d = data[keep].reset_index(drop=True)
        cos = mean_cosines(X[keep], V.keys_of(d))
        for j, name in enumerate(PARTAGES):
            shared.append({"encodeur": encoder, "partage": name, **summary(cos[:, j], d)})

        U = V.unit(X[in_2026])
        e = data[in_2026].reset_index(drop=True)
        codes, ids = pd.factorize(e["recording_id"])
        M = np.zeros((len(ids), U.shape[1]), dtype=np.float64)
        np.add.at(M, codes, U)
        M /= np.bincount(codes)[:, None]
        info = e.drop_duplicates("recording_id").reset_index(drop=True)
        wet = info["reservoir_pluie"].to_numpy()
        dry = (info["equilibre"] & (info["pluie"] == "calme")).to_numpy()
        for name, a, b, same in (
            ("pluie_pluie_ailleurs", wet, wet, "ailleurs"),
            ("pluie_calme_ailleurs", wet, dry, "ailleurs"),
            ("calme_calme_ailleurs", dry, dry, "ailleurs"),
            ("pluie_calme_meme_point", wet, dry, "point"),
        ):
            q, r = info[a].reset_index(drop=True), info[b].reset_index(drop=True)
            values = recording_cosines(M[a], M[b], q, r, same)
            rain.append({"encodeur": encoder, "paire": name, "candidats": len(r),
                         **summary(values, q)})  # fmt: skip
        print(C.NOMS[encoder], flush=True)
    for rows, name in ((shared, "partage"), (rain, "pluie")):
        table = pd.DataFrame(rows).round(5)
        table.to_csv(C.RESULTATS / f"similarite_{name}.csv", index=False)
        print(table.to_string(index=False))


if __name__ == "__main__":
    main()
