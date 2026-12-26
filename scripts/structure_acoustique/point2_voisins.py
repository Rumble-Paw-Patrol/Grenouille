"""Point 2 : d'où viennent les plus proches voisines d'une fenêtre ? Et le cas d'école de la pluie.

    uv run python scripts/structure_acoustique/point2_voisins.py

Lit `resultats/tirage.parquet`, `resultats/paires_pluie.csv` et l'échantillon de chaque encodeur.
Écrit dans `resultats/` :

- `point2_voisins.csv` : par encodeur, ensemble (2026, tout), candidates écartées (aucune, même
  enregistrement, même point) et k : part des voisines dans chaque catégorie, part attendue au
  hasard, intervalles à 95 %, rapport des deux ;
- `point2_pluie.csv` : cas d'école. Une pluie face au même point au calme (`calme`) ou sous la
  pluie (`pluie`), contre d'autres sites sous la pluie ou au calme ; par délai et à tranche
  horaire égale ;
- `point2_controles.csv` : `averse` = pluie face à une autre pluie du même point un autre jour (pas
  la même averse), contre les autres sites sous la pluie. Pour chaque campagne de 2026 d'un site
  visité deux fois, part des 10 voisines qui viennent de chacune des autres campagnes, face au
  hasard : `site_revisite` = l'autre passage sur le site, `autre_campagne` = les autres. La
  campagne de la fenêtre n'est pas candidate, ni pour les voisines ni pour le hasard : elle
  prendrait de 5 à 82 % des voisines selon la campagne et l'encodeur (67 à 82 % pour Mataroni de
  janvier) et cacherait la différence entre les autres ;
- `point2.json` : réglages, effectifs, commit.
"""

from __future__ import annotations

import argparse
import json
import time

import commun as C
import numpy as np
import pandas as pd
import voisins as V

KS = (1, 10, 50)
SKIPS = {0: "aucune", 1: "enregistrement", 3: "point"}


def load_all(encoder: str) -> tuple[pd.DataFrame, np.ndarray]:
    folder = C.TRAVAIL / encoder
    sample = pd.read_parquet(folder / "echantillon.parquet").reset_index(names="row")
    draw = pd.read_parquet(C.RESULTATS / "tirage.parquet")
    data = sample.merge(draw, on=["recording_id", "t"], validate="1:1").sort_values("row")
    X = np.load(folder / "X16_echantillon.npy").astype(np.float32)
    return data.reset_index(drop=True), X


def neighbours(data, X, key, args) -> list[dict]:
    rows = []
    keys = V.keys_of(data)
    for skip, name in SKIPS.items():
        shares = V.neighbour_shares(X, keys, KS, skip)
        chance = shares.pop("hasard")
        for k, values in shares.items():
            means = V.point_means(np.hstack([values, chance]), data["point"], data["campagne"])
            est, lo, hi, _ = V.weighted_interval(means, args.tirages, args.graine)
            n = len(V.CATEGORIES)
            for j, category in enumerate(V.CATEGORIES):
                if j < skip:
                    continue
                expected = est[n + j]
                rows.append({**key, "ecartees": name, "k": int(k[1:]), "categorie": category,
                             "part": est[j], "bas": lo[j], "haut": hi[j], "hasard": expected,
                             "rapport": est[j] / expected if expected > 0 else np.nan})  # fmt: skip
    return rows


def rain(data, X, encoder, args) -> list[dict]:
    """Les deux types de paires face à un réservoir d'autres sites, sous la pluie ou au calme."""
    rows_of = {r: g.to_numpy() for r, g in data.groupby("recording_id")["row"]}
    info = data.drop_duplicates("recording_id").set_index("recording_id")
    pairs = pd.read_csv(C.RESULTATS / "paires_pluie.csv")
    for column in ("site", "tranche", "point", "campagne"):
        pairs[column] = pairs["q"].map(info[column])
    pools = {
        "pluie": info[info["reservoir_pluie"]].reset_index(),
        "calme": info[info["equilibre"] & (info["pluie"] == "calme")].reset_index(),
    }
    out = []
    for kind, state in (("pc", "calme"), ("pp", "pluie")):
        sub = pairs[pairs["type"] == kind].reset_index(drop=True)
        for pool_name, pool in pools.items():
            for same_tranche in (False, True):
                res = V.rain_contest(X, rows_of, sub, pool, same_tranche)
                for delay in ("tous", *sorted(sub["delai_min"].unique())):
                    keep = res["gagne"].notna()
                    if delay != "tous":
                        keep &= sub["delai_min"] == delay
                    if not keep.any():
                        continue
                    part = res[keep]
                    means = V.point_means(part, sub.loc[keep, "point"], sub.loc[keep, "campagne"])
                    est, lo, hi, _ = V.weighted_interval(means, args.tirages, args.graine)
                    out.append({
                        "encodeur": encoder, "meme_point": state, "autre_site": pool_name,
                        "tranche_egale": same_tranche, "delai_min": delay, "paires": len(part),
                        "points": len(means),
                        "campagnes": means.index.get_level_values("campagne").nunique(),
                        "cos_point": est[0], "cos_point_bas": lo[0], "cos_point_haut": hi[0],
                        "cos_ailleurs": est[1], "cos_ailleurs_bas": lo[1],
                        "cos_ailleurs_haut": hi[1], "gagne": est[2], "gagne_bas": lo[2],
                        "gagne_haut": hi[2], "gagne_brut": float(part["gagne"].mean()),
                    })  # fmt: skip
    return out


def other_day_rain(data, X, encoder, args) -> dict:
    """Chaque pluie du réservoir face à une pluie du même point tirée un autre jour."""
    rows_of = {r: g.to_numpy() for r, g in data.groupby("recording_id")["row"]}
    pool = data.drop_duplicates("recording_id")
    pool = pool[pool["reservoir_pluie"]].sort_values("recording_id").reset_index(drop=True)
    rng = np.random.default_rng(args.graine)
    rows = []
    for _, g in pool.groupby("point", sort=True):
        ids, days = g["recording_id"].to_numpy(), g["jour"].to_numpy()
        for i, rid in enumerate(ids):
            others = ids[days != days[i]]
            if len(others):
                first = g.iloc[i]
                rows.append((rid, rng.choice(others), first["site"], first["tranche"],
                             first["point"], first["campagne"]))  # fmt: skip
    pairs = pd.DataFrame(rows, columns=["q", "a", "site", "tranche", "point", "campagne"])
    res = V.rain_contest(X, rows_of, pairs, pool)
    means = V.point_means(res, pairs["point"], pairs["campagne"])
    est, lo, hi, _ = V.weighted_interval(means, args.tirages, args.graine)
    return {"encodeur": encoder, "controle": "averse", "campagne": "toutes",
            "origine": "", "n": len(pairs), "points": len(means), "valeur": est[2],
            "bas": lo[2], "haut": hi[2], "hasard": 0.5, "rapport": est[2] / 0.5}  # fmt: skip


def campaign_shares(
    X: np.ndarray, campaign: np.ndarray, asked: str, k: int = 10, batch: int = 500
) -> tuple[list[str], np.ndarray, np.ndarray]:
    """D'où viennent les k plus proches voisines des fenêtres de `asked`, cette campagne exclue.

    Renvoie les autres campagnes, la part de chacune parmi les voisines (fenêtres, campagnes) et
    sa part parmi les candidates (ce que donnerait le hasard).
    """
    X, campaign = V.unit(X), np.asarray(campaign)
    query, base = X[campaign == asked], X[campaign != asked]
    names, codes = np.unique(campaign[campaign != asked], return_inverse=True)
    shares = np.empty((len(query), len(names)))
    for start in range(0, len(query), batch):
        sim = query[start : start + batch] @ base.T
        near = codes[np.argpartition(-sim, k - 1, axis=1)[:, :k]]
        shares[start : start + batch] = (near[:, :, None] == np.arange(len(names))).mean(axis=1)
    return names.tolist(), shares, np.bincount(codes) / len(codes)


def revisited(data, X, encoder, args) -> list[dict]:
    """Pour chaque passage d'un site revisité, part des voisines venues de chaque autre campagne
    (sa propre campagne écartée) et rapport au hasard."""
    keep = (data["equilibre"] & (data["dataset"] == "2026")).to_numpy()
    d, X = data[keep].reset_index(drop=True), X[keep]
    site_of = d.drop_duplicates("campagne").set_index("campagne")["site"]
    rows = []
    for campaign, site in site_of.items():
        if (site_of == site).sum() < 2:
            continue
        names, shares, chance = campaign_shares(X, d["campagne"].to_numpy(), campaign)
        at = (d["campagne"] == campaign).to_numpy()
        means = V.point_means(shares, d.loc[at, "point"], d.loc[at, "campagne"])
        est, lo, hi, _ = V.weighted_interval(means, args.tirages, args.graine)
        for j, name in enumerate(names):
            rows.append({"encodeur": encoder,
                         "controle": "site_revisite" if site_of[name] == site else "autre_campagne",
                         "campagne": campaign, "origine": name, "n": int(at.sum()),
                         "points": len(means), "valeur": est[j], "bas": lo[j], "haut": hi[j],
                         "hasard": chance[j], "rapport": est[j] / chance[j]})  # fmt: skip
    return rows


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--tirages", type=int, default=1000)
    ap.add_argument("--graine", type=int, default=2026)
    ap.add_argument("--controles-seuls", action="store_true", help="garde les autres tableaux")
    args = ap.parse_args()
    t0 = time.time()
    near, wet, checks = [], [], []
    for encoder in C.ENCODEURS:
        data, X = load_all(encoder)
        checks += [other_day_rain(data, X, encoder, args), *revisited(data, X, encoder, args)]
        print(f"{encoder} contrôles ({time.time() - t0:.0f} s)", flush=True)
        if args.controles_seuls:
            continue
        for subset in ("2026", "tout"):
            keep = data["equilibre"].to_numpy()
            if subset != "tout":
                keep = keep & (data["dataset"] == subset).to_numpy()
            key = {"encodeur": encoder, "ensemble": subset, "fenetres": int(keep.sum())}
            near += neighbours(data[keep].reset_index(drop=True), X[keep], key, args)
            print(f"{encoder} {subset} voisins ({time.time() - t0:.0f} s)", flush=True)
        wet += rain(data, X, encoder, args)
        print(f"{encoder} pluie ({time.time() - t0:.0f} s)", flush=True)
    pd.DataFrame(checks).round(5).to_csv(C.RESULTATS / "point2_controles.csv", index=False)
    if args.controles_seuls:
        return
    pd.DataFrame(near).round(5).to_csv(C.RESULTATS / "point2_voisins.csv", index=False)
    pd.DataFrame(wet).round(5).to_csv(C.RESULTATS / "point2_pluie.csv", index=False)
    info = {"tirages": args.tirages, "graine": args.graine, "k": KS, "commit": C.git_commit(),
            "duree_s": round(time.time() - t0)}  # fmt: skip
    (C.RESULTATS / "point2.json").write_text(json.dumps(info, indent=2), "utf-8")


if __name__ == "__main__":
    main()
