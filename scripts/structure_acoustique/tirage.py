"""Étape 1 : tire les enregistrements et les positions, les mêmes pour tous les encodeurs.

    uv run python scripts/structure_acoustique/tirage.py

Lit la base (lecture seule) et les logits Perch 2.0 du corpus (`paths.logits`, colonne `Rain`).
Écrit `resultats/tirage.parquet` (une ligne par enregistrement et par position tirée) et
`resultats/tirage.json` (effectifs, seuils de pluie, graine, commit).

Population : enregistrements des jeux 2023 et 2026, non écartés par le contrôle qualité
(`qc.is_excluded`), présents dans les trois stocks d'embeddings et dans les logits.

Rôles (colonnes booléennes) :

- `equilibre` : échantillon équilibré par point d'écoute. Jeux d'une semaine : `--par-point`
  enregistrements par point de campagne ; jeu 2023 (un an par point) : `--par-mois` par point et
  par mois. Dans chaque groupe, le tirage tourne sur les strates jour × tranche horaire (un
  enregistrement par strate avant d'en prendre un second), dans un ordre aléatoire.
- cas d'école de la pluie : `q_pc` / `a_pc` = un enregistrement sous la pluie et son voisin du
  même point au calme (30 min après ; à défaut 30 min avant, puis 60 min après : la pluie retombe
  rarement en 30 min) ; `q_pp` / `a_pp` = la même chose quand il pleut encore ;
  `resultats/paires_pluie.csv` relie les deux et donne le délai. Au plus `--paires-par-point`
  paires par point et `--paires` par type.
- `reservoir_pluie` : enregistrements sous la pluie, au plus `--reservoir-par-campagne` par
  campagne, d'où viennent les « autres sites sous la pluie ».

Pluie : médiane du logit « Rain » des 24 fenêtres de 5 s de l'enregistrement. Le niveau habituel
de ce logit change d'une campagne à l'autre (médiane 1,1 à Gabaret en février, 5,5 à RNRT) : un
seuil unique marquerait des sites entiers. La règle est donc relative au point d'écoute :
« pluie » = au-dessus du quantile `--q-pluie` des médianes du corpus et à `--marge` au moins
au-dessus de la médiane du point ; « calme » = à la médiane du point ou en dessous ; « entre »
sinon. Limite : ce logit n'a jamais été évalué (ni par ses auteurs, ni ici) ; sa tête est un
softmax où la pluie est en concurrence avec les espèces de la fenêtre.

Positions : `--positions` débuts tirés sans remise sur la grille de 5 s d'un enregistrement,
avec une graine propre à l'enregistrement. Deux positions sont à 5 s au moins l'une de l'autre :
les fenêtres extraites ne se chevauchent pas, quel que soit l'encodeur.
"""

from __future__ import annotations

import argparse
import glob
import json
import time
from pathlib import Path

import commun as C
import numpy as np
import pandas as pd
import pyarrow.parquet as pq

from kit.core.config import load_config  # noqa: E402
from kit.inputs.qc import is_excluded  # noqa: E402


def population(con) -> pd.DataFrame:
    """Enregistrements de 2023 et 2026 gardés par le contrôle qualité, présents dans les trois
    stocks, avec jour, tranche, campagne et point."""
    rec = pd.read_sql_query(
        "SELECT recording_id, dataset, site, mic_id, start_utc, duration_s, qc_flags "
        f"FROM recordings WHERE dataset IN ({', '.join('?' * len(C.JEUX))})",
        con,
        params=C.JEUX,
    )
    rec = rec[~rec["qc_flags"].map(is_excluded) & rec["start_utc"].notna()]
    stock = pd.read_sql_query("SELECT encoder_id, recording_id, channel FROM stock_channels", con)
    for encoder in C.ENCODEURS:
        rec = rec[rec["recording_id"].isin(stock.loc[stock.encoder_id == encoder, "recording_id"])]
    # Canal lu : le même pour les trois stocks ? gardé comme covariable de l'enregistreur.
    channel = stock[stock.encoder_id == C.ENCODEURS[0]].set_index("recording_id")["channel"]
    rec["canal"] = rec["recording_id"].map(channel)
    rec = C.add_campaigns(C.add_time(rec.drop(columns="qc_flags")))
    return rec.sort_values("recording_id", kind="stable").reset_index(drop=True)


def rain_table(logits: Path) -> pd.DataFrame:
    """Logit « Rain » de chaque fenêtre de 5 s du corpus : recording_id, offset_s, Rain."""
    files = sorted(glob.glob(str(logits / "*.parquet")))
    if not files:
        raise SystemExit(f"aucun lot de logits dans {logits}")
    parts = [pq.read_table(f, columns=["recording_id", "offset_s", "Rain"]) for f in files]
    table = pd.concat([p.to_pandas() for p in parts], ignore_index=True)
    return table.drop_duplicates(["recording_id", "offset_s"])


def round_robin(part: pd.DataFrame, n: int, rng: np.random.Generator) -> np.ndarray:
    """`n` lignes de `part` (indices), en tournant sur les strates jour × tranche."""
    order = rng.permutation(len(part))
    shuffled = part.iloc[order]
    turn = shuffled.groupby(["jour", "tranche"]).cumcount().to_numpy()
    keep = np.argsort(turn, kind="stable")[:n]  # stable : l'ordre aléatoire départage
    return shuffled.index[keep].to_numpy()


def balanced_sample(rec: pd.DataFrame, per_point: int, per_month: int, rng) -> np.ndarray:
    picked = []
    for (dataset, _point), part in rec.groupby(["dataset", "point"], sort=True):
        if str(dataset) == "2023":
            for _month, sub in part.groupby("mois", sort=True):
                picked.append(round_robin(sub, per_month, rng))
        else:
            picked.append(round_robin(part, per_point, rng))
    return np.concatenate(picked)


LAGS = (1, -1, 2)  # rang du voisin dans la série du point : 30 min après, avant, 60 min après


def rain_pairs(rec: pd.DataFrame, follow: str, per_point: int, total: int, rng) -> pd.DataFrame:
    """Paires (enregistrement sous la pluie, voisin du même point de classe `follow`) : indices
    `q`, `a` et `delai_min` (30, −30 ou 60 : le voisin vient après ou avant la pluie). Une pluie
    ne sert qu'une fois, avec son voisin le plus tôt dans `LAGS`."""
    r = rec.sort_values(["point", "local"])
    found = []
    for lag in LAGS:
        nxt = r.groupby("point").shift(-lag)
        gap = (nxt["local"] - r["local"]).dt.total_seconds() / 60
        ok = (r["pluie"] == "pluie") & (nxt["pluie"] == follow) & (gap - 30 * lag).abs().le(5)
        at = np.flatnonzero(ok.to_numpy())
        found.append(
            pd.DataFrame({"q": r.index[at], "a": r.index[at + lag], "delai_min": 30 * lag})
        )
    pairs = pd.concat(found, ignore_index=True).drop_duplicates("q")
    pairs["point"] = rec.loc[pairs["q"], "point"].to_numpy()
    pairs = pairs.iloc[rng.permutation(len(pairs))]
    pairs = pairs[pairs.groupby("point").cumcount() < per_point]
    # Au plus `total` : on tourne sur les points pour qu'aucun ne domine.
    turn = pairs.groupby("point").cumcount().to_numpy()
    return pairs.iloc[np.argsort(turn, kind="stable")[:total]].reset_index(drop=True)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--logits", type=Path, default=None, help="dossier des lots de logits")
    ap.add_argument("--par-point", type=int, default=40)
    ap.add_argument("--par-mois", type=int, default=30)
    ap.add_argument("--positions", type=int, default=4)
    ap.add_argument("--q-pluie", type=float, default=0.95)
    ap.add_argument("--marge", type=float, default=1.5, help="logit au-dessus du point")
    ap.add_argument("--campagne-min", type=int, default=100, help="enregistrements par campagne")
    ap.add_argument("--paires", type=int, default=1500)
    ap.add_argument("--paires-par-point", type=int, default=20)
    ap.add_argument("--reservoir-par-campagne", type=int, default=200)
    ap.add_argument("--graine", type=int, default=2026)
    args = ap.parse_args()
    t0 = time.time()
    cfg = load_config(detecteur="Blanci")
    con = C.connect(cfg["paths"]["db"])
    logits = args.logits or Path(cfg["paths"]["embeddings"]).parent / "logits" / C.ENCODEURS[0]
    rng = np.random.default_rng(args.graine)

    rec = population(con)
    rain = rain_table(logits)
    rain = rain[rain["recording_id"].isin(set(rec["recording_id"]))]
    per_rec = rain.groupby("recording_id")["Rain"].agg(["median", "size"])
    n_before = len(rec)
    rec = rec[rec["recording_id"].isin(per_rec.index)]
    # Un bloc de quelques fichiers (horloge fausse non signalée) n'est pas une campagne.
    size = rec.groupby("campagne")["recording_id"].transform("size")
    stray = int((size < args.campagne_min).sum())
    rec = rec[size >= args.campagne_min].reset_index(drop=True)
    rec["rain_rec"] = rec["recording_id"].map(per_rec["median"]).astype(np.float32)
    hi, lo = np.quantile(rec["rain_rec"], [args.q_pluie, 0.5])
    rec["rain_point"] = rec.groupby("point")["rain_rec"].transform("median").astype(np.float32)
    above = rec["rain_rec"] - rec["rain_point"]
    rec["pluie"] = np.where(
        (rec["rain_rec"] >= hi) & (above >= args.marge),
        "pluie",
        np.where(above <= 0, "calme", "entre"),
    )
    win_hi, win_lo = np.quantile(rain["Rain"], [args.q_pluie, 0.5])
    print(
        f"population : {len(rec)} enregistrements ({n_before - len(rec) - stray} sans logits, "
        f"{stray} dans un bloc de moins de {args.campagne_min}), "
        f"{rec['point'].nunique()} points, {rec['campagne'].nunique()} campagnes",
        flush=True,
    )

    roles = pd.DataFrame(
        False,
        index=rec.index,
        columns=["equilibre", "q_pc", "a_pc", "q_pp", "a_pp", "reservoir_pluie"],
    )
    roles.loc[balanced_sample(rec, args.par_point, args.par_mois, rng), "equilibre"] = True
    pair_rows = []
    for kind, follow in (("pc", "calme"), ("pp", "pluie")):
        pairs = rain_pairs(rec, follow, args.paires_par_point, args.paires, rng)
        roles.loc[pairs["q"], f"q_{kind}"] = True
        roles.loc[pairs["a"], f"a_{kind}"] = True
        pair_rows.append(
            pd.DataFrame(
                {
                    "type": kind,
                    "q": rec.loc[pairs["q"], "recording_id"].to_numpy(),
                    "a": rec.loc[pairs["a"], "recording_id"].to_numpy(),
                    "delai_min": pairs["delai_min"].to_numpy(),
                }
            )
        )
    wet = rec[rec["pluie"] == "pluie"]
    wet = wet.iloc[rng.permutation(len(wet))]
    wet = wet[wet.groupby("campagne").cumcount() < args.reservoir_par_campagne]
    roles.loc[wet.index, "reservoir_pluie"] = True

    chosen = pd.concat([rec, roles], axis=1)[roles.any(axis=1)].copy()
    slots = np.arange(0.0, 120.0, C.SLOT_S)
    rows = []
    for rid, duration in zip(chosen["recording_id"], chosen["duration_s"], strict=True):
        usable = slots[slots + C.SLOT_S <= float(duration) + 1e-6]
        r = np.random.default_rng(C.seed_of(args.graine, rid))
        for t in np.sort(r.choice(usable, min(args.positions, len(usable)), replace=False)):
            rows.append((rid, float(t)))
    out = pd.DataFrame(rows, columns=["recording_id", "t"]).merge(chosen, on="recording_id")
    out = out.merge(
        rain.rename(columns={"offset_s": "t", "Rain": "rain_fen"}),
        on=["recording_id", "t"],
        how="left",
    )
    out = out.drop(columns=["local"])
    C.RESULTATS.mkdir(parents=True, exist_ok=True)
    out.to_parquet(C.RESULTATS / "tirage.parquet", index=False)
    pd.concat(pair_rows, ignore_index=True).to_csv(C.RESULTATS / "paires_pluie.csv", index=False)

    eq = chosen[chosen["equilibre"]]
    campaigns = (
        rec.groupby("campagne")
        .agg(
            jeu=("dataset", "first"),
            site=("site", "first"),
            debut=("jour", "min"),
            fin=("jour", "max"),
            enregistrements=("recording_id", "size"),
            points=("point", "nunique"),
            pluie=("pluie", lambda s: int((s == "pluie").sum())),
        )
        .join(eq.groupby("campagne").size().rename("tires"))
        .reset_index()
    )
    campaigns.to_csv(C.RESULTATS / "campagnes.csv", index=False)
    info = {
        "graine": args.graine,
        "population": {
            "enregistrements": int(len(rec)),
            "points": int(rec["point"].nunique()),
            "campagnes": int(rec["campagne"].nunique()),
        },
        "pluie": {
            "quantile": args.q_pluie,
            "seuil_pluie_enregistrement": float(hi),
            "marge_au_dessus_du_point": args.marge,
            "mediane_corpus_enregistrement": float(lo),
            "seuil_pluie_fenetre": float(win_hi),
            "seuil_calme_fenetre": float(win_lo),
            "logits": logits.as_posix(),
        },
        "tirage": {
            "enregistrements": int(len(chosen)),
            "positions": int(len(out)),
            **{c: int(roles[c].sum()) for c in roles},
        },
        "reglages": {k: v for k, v in vars(args).items() if k != "logits"},
        "commit": C.git_commit(),
        "duree_s": round(time.time() - t0),
    }
    (C.RESULTATS / "tirage.json").write_text(
        json.dumps(info, indent=2, ensure_ascii=False), "utf-8"
    )
    print(campaigns.to_string(index=False))
    print(json.dumps(info["tirage"], ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
