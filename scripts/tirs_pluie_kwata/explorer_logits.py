"""Premier regard sur les logits Perch 2.0 déjà calculés (tirs, pluie, kwata).

Lit les lots écrits par `scripts/encodage/logits_perch_v2.py` (un préfixe de l'ordre aléatoire :
un échantillon aléatoire simple des enregistrements du corpus) et la base, en lecture seule.
Écrit dans `documentation/tirs-pluie-kwata/logits-partiels/` :

- `classes.csv` : par classe, quantiles des logits par fenêtre et part des fenêtres au-dessus
  de 0, 2, 4 ;
- `<cible>_sites.csv`, `<cible>_heures.csv`, `<cible>_mois.csv` : pour le logit principal de
  chaque cible, part des fenêtres au-dessus de son quantile 99,9 % (calculé sur tout
  l'échantillon), par site, heure locale (UTC−3) et mois ;
- `<cible>_meilleures.csv` : les 50 fenêtres de plus haut logit, avec les trois autres
  classes les plus hautes de la fenêtre (ce que Perch « croit entendre » en même temps) ;
- `correlations.csv` : corrélations de rang (Spearman) entre classes, sur un tirage de 200 000
  fenêtres au plus ;
- `echantillon.json` : taille de l'échantillon (enregistrements, fenêtres, part du corpus).

Limite : le logit n'est pas une probabilité calibrée ; un quantile dit où une fenêtre se range
dans le corpus, pas si la cible y est.

    uv run python scripts/tirs_pluie_kwata/explorer_logits.py
"""

from __future__ import annotations

import argparse
import json
import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd

REPO = Path(__file__).resolve().parents[2]
CLES = ["recording_id", "rang", "window_id", "offset_s"]
PRINCIPALES = {"tirs": "Gunshot_and_gunfire", "pluie": "Rain", "kwata": "Ateles paniscus"}
QUANTILES = [0.5, 0.9, 0.99, 0.999, 0.9999]


def lire_lots(dossier: Path) -> pd.DataFrame:
    lots = sorted(dossier.glob("lot_*.parquet"))
    if not lots:
        raise SystemExit(f"aucun lot dans {dossier}")
    return pd.concat([pd.read_parquet(f) for f in lots], ignore_index=True)


def lire_enregistrements(db: Path, ids: list[str]) -> pd.DataFrame:
    con = sqlite3.connect(f"file:{db.as_posix()}?mode=ro", uri=True, timeout=60)
    try:
        rec = pd.read_sql_query(
            "SELECT recording_id, path, dataset, site, mic_id, start_utc FROM recordings", con
        )
    finally:
        con.close()
    return rec[rec["recording_id"].isin(set(ids))]


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--logits", type=Path, default=REPO / "data/logits/perch_v2-bacpipe1.3.5")
    p.add_argument("--db", type=Path, default=Path("C:/Users/ll34272/base_blanci/blanci.sqlite"))
    p.add_argument(
        "--sortie", type=Path, default=REPO / "documentation/tirs-pluie-kwata/logits-partiels"
    )
    a = p.parse_args()
    a.sortie.mkdir(parents=True, exist_ok=True)

    d = lire_lots(a.logits)
    classes = [c for c in d.columns if c not in CLES]
    n_corpus = len(pd.read_csv(a.logits / "ordre.csv"))
    echecs = a.logits / "echecs.csv"
    n_echecs = len(pd.read_csv(echecs)) if echecs.exists() else 0
    rec = lire_enregistrements(a.db, d["recording_id"].unique().tolist())
    d = d.merge(rec, on="recording_id", how="left")
    debut = pd.to_datetime(d["start_utc"], utc=True) + pd.to_timedelta(d["offset_s"], unit="s")
    local = debut - pd.Timedelta(hours=3)  # Guyane : UTC−3, sans heure d'été
    d["heure"] = local.dt.hour
    d["mois"] = local.dt.strftime("%Y-%m")

    n_rec = d["recording_id"].nunique()
    rangs = d["rang"].max() + 1
    info = {
        "enregistrements": int(n_rec),
        "fenetres": int(len(d)),
        "corpus": int(n_corpus),
        "part_du_corpus": round(n_rec / n_corpus, 4),
        "prefixe_de_l_ordre": int(rangs),
        "echecs": int(n_echecs),
        "sites": int(d["site"].nunique()),
    }
    (a.sortie / "echantillon.json").write_text(json.dumps(info, indent=1), encoding="utf-8")
    print(info)

    x = d[classes].to_numpy(np.float32)
    q = np.quantile(x, QUANTILES, axis=0)
    tab = pd.DataFrame(
        {
            "classe": classes,
            "min": x.min(0),
            "moyenne": x.mean(0),
            **{f"q{round(v * 100, 2):g}": q[i] for i, v in enumerate(QUANTILES)},
            "max": x.max(0),
            "part_sup_0": (x > 0).mean(0),
            "part_sup_2": (x > 2).mean(0),
            "part_sup_4": (x > 4).mean(0),
        }
    ).round(4)
    tab.to_csv(a.sortie / "classes.csv", index=False)

    for cible, col in PRINCIPALES.items():
        seuil = float(np.quantile(d[col], 0.999))
        haut = d[col] > seuil
        for cle, nom in (("site", "sites"), ("heure", "heures"), ("mois", "mois")):
            g = d.assign(haut=haut).groupby(cle)
            t = pd.DataFrame(
                {
                    "fenetres": g.size(),
                    "enregistrements": g["recording_id"].nunique(),
                    "logit_moyen": g[col].mean(),
                    "logit_q99": g[col].quantile(0.99),
                    "part_au_dessus_q999": g["haut"].mean(),
                }
            ).round(5)
            t.attrs["seuil"] = seuil
            t.to_csv(a.sortie / f"{cible}_{nom}.csv")
        top = d.nlargest(50, col)
        autres = top[[c for c in classes if c != col]]
        voisins = [
            ", ".join(f"{k} {v:.1f}" for k, v in ligne.nlargest(3).items())
            for _, ligne in autres.iterrows()
        ]
        sortie = top[["window_id", "recording_id", "path", "site", "mic_id", "offset_s"]].copy()
        sortie.insert(0, "logit", top[col].round(2))
        sortie["heure_locale"] = local.loc[top.index].dt.strftime("%Y-%m-%d %H:%M:%S")
        sortie["autres_classes_hautes"] = voisins
        sortie.to_csv(a.sortie / f"{cible}_meilleures.csv", index=False)
        print(f"{cible} ({col}) : q99,9 % = {seuil:.2f}, max = {d[col].max():.2f}")

    rng = np.random.default_rng(0)
    idx = rng.choice(len(d), size=min(200_000, len(d)), replace=False)
    d.iloc[idx][classes].rank().corr().round(3).to_csv(a.sortie / "correlations.csv")


if __name__ == "__main__":
    main()
