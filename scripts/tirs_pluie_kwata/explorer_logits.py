"""Premier regard sur les logits Perch 2.0 déjà calculés (tirs, pluie, kwata).

Lit les lots écrits par `scripts/encodage/logits_perch_v2.py` (un préfixe de l'ordre aléatoire :
un échantillon aléatoire simple des enregistrements du corpus) et la base, en lecture seule.
Écrit dans `<rapports du détecteur>/logits-partiels/` (`--sortie` ; le premier regard publié
est dans `documentation/tirs-pluie-kwata/logits-partiels/`) :

- `classes.csv` : par classe, quantiles des logits par fenêtre et part des fenêtres au-dessus
  de 0, 2, 4 ;
- `<cible>_sites.csv`, `<cible>_heures.csv`, `<cible>_mois.csv` : pour le logit principal de
  chaque cible, part des fenêtres au-dessus de son quantile 99,9 % (calculé sur tout
  l'échantillon), par site, heure locale (fuseau du site de chaque jeu, lu dans la
  configuration du détecteur `--detecteur` : `core.heures.utc_offsets`) et mois. Les fenêtres
  sans heure (clips sans `start_utc`) n'entrent pas dans les tables par heure et par mois,
  qui ne sont pas écrites quand moins de `--couverture-min` des fenêtres ont une heure ;
- `<cible>_meilleures.csv` : les 50 fenêtres de plus haut logit, avec les trois autres
  classes les plus hautes de la fenêtre (ce que Perch « croit entendre » en même temps) ;
- `correlations.csv` : corrélations de rang (Spearman) entre classes, sur un tirage de 200 000
  fenêtres au plus ;
- `echantillon.json` : taille de l'échantillon (enregistrements, fenêtres, part du corpus,
  fenêtres sans heure).

Limite : le logit n'est pas une probabilité calibrée ; un quantile dit où une fenêtre se range
dans le corpus, pas si la cible y est.

    uv run python scripts/tirs_pluie_kwata/explorer_logits.py
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import sqlite3
import sys
from pathlib import Path

import numpy as np
import pandas as pd

REPO = Path(__file__).resolve().parents[2]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))
CLES = ["recording_id", "rang", "window_id", "offset_s"]
PRINCIPALES = {"tirs": "Gunshot_and_gunfire", "pluie": "Rain", "kwata": "Ateles paniscus"}
QUANTILES = [0.5, 0.9, 0.99, 0.999, 0.9999]


def lire_lots(dossier: Path) -> pd.DataFrame:
    lots = sorted(dossier.glob("lot_*.parquet"))
    if not lots:
        raise SystemExit(f"aucun lot dans {dossier}")
    return pd.concat([pd.read_parquet(f) for f in lots], ignore_index=True)


def lire_enregistrements(db: Path, ids: list[str]) -> pd.DataFrame:
    from kit.core.db import sqlite_uri

    con = sqlite3.connect(sqlite_uri(db, mode="ro"), uri=True, timeout=60)  # B36
    try:
        rec = pd.read_sql_query(
            "SELECT recording_id, path, dataset, site, mic_id, start_utc FROM recordings", con
        )
    finally:
        con.close()
    return rec[rec["recording_id"].isin(set(ids))]


def extracteur():
    """Module de l'extracteur des logits (`scripts/encodage/logits_perch_v2.py`), chargé une
    fois par son chemin (les scripts ne sont pas un paquet)."""
    if "logits_perch_v2" not in sys.modules:
        chemin = REPO / "scripts" / "encodage" / "logits_perch_v2.py"
        spec = importlib.util.spec_from_file_location("logits_perch_v2", chemin)
        module = importlib.util.module_from_spec(spec)
        sys.modules["logits_perch_v2"] = module
        spec.loader.exec_module(module)
    return sys.modules["logits_perch_v2"]


def dossier_logits(cfg: dict, db: Path) -> Path:
    """Dossier des logits du stock Perch 2.0 du détecteur, où l'extracteur les range
    (`scripts/encodage/logits_perch_v2.py`) : F49 de l'audit de portabilité, ceux de Blanci
    étaient lus pour tout détecteur. Stock : celui de l'extracteur (`stock_du_detecteur`, même
    repli sans ligne `models` : le seul stock `perch_v2…` de la base)."""
    stock = extracteur().stock_du_detecteur(cfg, db)
    from kit.core.config import config_path

    return config_path(cfg, "logits") / stock  # B20 : paths.logits du détecteur


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument(
        "--logits", type=Path,
        help="défaut : le dossier où l'extracteur range les logits du stock Perch 2.0 du "
        "détecteur (<paths.logits>/<stock> ; Blanci : data/logits/<stock> du dépôt)",
    )  # fmt: skip
    p.add_argument("--db", type=Path, help="défaut : la base du détecteur (paths.db)")
    p.add_argument(
        "--detecteur", default="blanci",
        help="détecteur (nom ou chemin) dont la configuration donne la base, le fuseau des sites "
        "et le dossier des rapports ; défaut : blanci",
    )  # fmt: skip
    p.add_argument("--sortie", type=Path, help="défaut : <rapports du détecteur>/logits-partiels")
    p.add_argument(
        "--couverture-min", type=float, default=0.5,
        help="part des fenêtres avec une heure en dessous de laquelle les tables par heure et "
        "par mois ne sont pas écrites",
    )  # fmt: skip
    a = p.parse_args()
    from kit.core import detecteurs
    from kit.core.config import config_path, load_config

    try:
        dossier_detecteur = detecteurs.detector_dir(a.detecteur)
    except detecteurs.DetecteurInconnu as erreur:
        raise SystemExit(f"--detecteur : {erreur}") from erreur
    os.environ[detecteurs.ENV_VAR] = str(dossier_detecteur)  # lu à l'import de kit.pipeline
    cfg = load_config(None, dossier_detecteur)
    a.db = a.db or config_path(cfg, "db")  # base et fuseau du même détecteur
    a.sortie = a.sortie or config_path(cfg, "reports") / "logits-partiels"
    a.logits = a.logits or dossier_logits(cfg, a.db)  # F49 : celui du détecteur
    a.sortie.mkdir(parents=True, exist_ok=True)

    d = lire_lots(a.logits)
    classes = [c for c in d.columns if c not in CLES]
    n_corpus = len(pd.read_csv(a.logits / "ordre.csv"))
    echecs = a.logits / "echecs.csv"
    n_echecs = len(pd.read_csv(echecs)) if echecs.exists() else 0
    rec = lire_enregistrements(a.db, d["recording_id"].unique().tolist())
    d = d.merge(rec, on="recording_id", how="left")
    local = heures_locales(d, cfg)
    d["heure"] = local.dt.hour
    d["mois"] = local.dt.strftime("%Y-%m")
    sans_heure = int(local.isna().sum())
    couverture = 1 - sans_heure / len(d) if len(d) else 0.0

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
        "fenetres_sans_heure": sans_heure,
        "enregistrements_sans_heure": int(d.loc[local.isna(), "recording_id"].nunique()),
    }
    (a.sortie / "echantillon.json").write_text(json.dumps(info, indent=1), encoding="utf-8")
    print(info)
    par_temps = couverture >= a.couverture_min
    if sans_heure:
        print(
            f"{sans_heure} fenêtres sur {len(d)} sans heure de début : hors des tables par heure "
            "et par mois"
            + ("" if par_temps else f" (couverture {couverture:.1%} < {a.couverture_min:.0%} : "
               "tables par heure et par mois non écrites)")
        )  # fmt: skip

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
        cles = (("site", "sites"), ("heure", "heures"), ("mois", "mois"))
        for cle, nom in cles if par_temps else cles[:1]:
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


def heures_locales(d: pd.DataFrame, cfg: dict) -> pd.Series:
    """Heure locale (naïve) du début de chaque fenêtre : début de l'enregistrement plus le
    décalage de la fenêtre, au fuseau du site de son jeu (`core.heures.utc_offsets`) ; NaT
    sans `start_utc`."""
    from kit.core.heures import local_datetimes, utc_offsets

    debut = local_datetimes(d["start_utc"], utc_offsets(cfg, d["dataset"]))
    return debut + pd.to_timedelta(d["offset_s"], unit="s")


if __name__ == "__main__":
    main()
