"""Ce que les corrections des jeux publics (`corriger_bases.py`) changent aux mesures de Perch 2.0.

Refait, sur la base d'origine puis sur sa copie corrigée, trois colonnes de
`documentation/tirs-pluie-kwata/comparaison/<Détecteur>.md`, par les mêmes fonctions du kit :
- la sortie de Perch sans entraînement (classe de la cible, et le maximum de sa variante) ;
- la logistique sur ses embeddings, validation croisée par point ;
- la logistique, jeu tenu à l'écart (la mesure qui compte, l'autre est optimiste).

AP par fichier (maximum des fenêtres), dans chaque jeu aux deux classes, puis moyenne des jeux.
Intervalle à 95 % : `N_TIRAGES` tirages avec remise des points, à l'intérieur de chaque jeu.
Bases et stocks sont lus seulement ; sorties : `ecart_<Détecteur>.csv` (une ligne par base, mesure
et jeu), le tableau à l'écran, et les scores par fichier de chaque base
(`scores_<Détecteur>_<base>.parquet`), repris au passage suivant s'ils sont là : les effacer
après un changement de base. La base d'origine doit redonner les chiffres publiés : c'est le
contrôle du calcul.

    uv run python scripts/tirs_pluie_kwata/mesurer_ecart.py --projet Kwata \\
        --copie <d>/Kwata_corrigee.sqlite --sortie <d>
"""

from __future__ import annotations

import argparse
import sqlite3
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from corriger_bases import configurer, ouvrir  # noqa: E402

ENCODEUR = "perch_v2"
N_TIRAGES = 1000
GRAINE = 20270101


def ap(y: np.ndarray, s: np.ndarray) -> float:
    from sklearn.metrics import average_precision_score

    y = np.asarray(y).astype(int)
    if not len(y) or y.min() == y.max():
        return float("nan")
    return float(average_precision_score(y, s))


def ap_des_jeux(f: pd.DataFrame, colonne: str) -> dict[str, float]:
    """AP de chaque jeu aux deux classes, et « moyenne » : chaque jeu compte autant."""
    v = {j: ap(g["y"], g[colonne]) for j, g in f.groupby("jeu")}
    v = {j: x for j, x in v.items() if np.isfinite(x)}
    return v | {"moyenne": float(np.mean(list(v.values()))) if v else float("nan")}


def intervalles(f: pd.DataFrame, colonne: str) -> dict[str, tuple[float, float]]:
    """Bornes à 95 % de `ap_des_jeux` ; un tirage où un jeu n'a plus qu'une classe ne compte pas
    pour lui ni pour la moyenne ; moins de la moitié de tirages valides : (NaN, NaN)."""
    rng = np.random.default_rng(GRAINE)
    tirages: dict[str, np.ndarray] = {}
    for jeu, g in f.groupby("jeu"):
        y, s = g["y"].to_numpy().astype(int), g[colonne].to_numpy(dtype=float)
        if y.min() == y.max():
            continue
        codes, noms = pd.factorize(g["point"])
        rangs = [np.flatnonzero(codes == k) for k in range(len(noms))]
        vals = []
        for _ in range(N_TIRAGES):
            i = np.concatenate([rangs[k] for k in rng.integers(0, len(noms), len(noms))])
            vals.append(ap(y[i], s[i]))
        tirages[jeu] = np.array(vals)
    if tirages:
        tirages["moyenne"] = np.mean(list(tirages.values()), axis=0)
    out = {}
    for jeu, v in tirages.items():
        v = v[np.isfinite(v)]
        ok = len(v) >= N_TIRAGES / 2
        out[jeu] = tuple(np.quantile(v, [0.025, 0.975])) if ok else (float("nan"),) * 2
    return out


def scores(con: sqlite3.Connection, cfg: dict) -> pd.DataFrame:
    """Une ligne par fichier noté : recording_id, jeu, point, y, puis une colonne par mesure."""
    from kit.core.config import config_path
    from kit.evaluation.head_benchmark import benchmark_data
    from kit.heads.head import calibration_options, oof_scores
    from kit.inputs.dataset import folds_for
    from kit.inputs.labels import TARGET_CODES, foundation_classes

    (code,) = TARGET_CODES
    enc = next(r[0] for r in con.execute("SELECT model_id FROM models WHERE kind = 'encoder'")
               if r[0].startswith(ENCODEUR))  # fmt: skip
    data, X, _ = benchmark_data(con, cfg, enc, target=code)
    jeux = pd.read_sql_query("SELECT recording_id, dataset AS jeu FROM recordings", con)
    data = data.merge(jeux, on="recording_id", how="left").reset_index(drop=True)
    y, tete = data["y"].to_numpy(), cfg["head"]
    commun = {"method": "logistic", "C_grid": tete["C_grid"], "seed": tete["seed"]}
    data["CV par point"] = oof_scores(
        X, y, data["point"].to_numpy(), n_splits=tete["n_splits"],
        assignment=folds_for(con, cfg), **commun, **calibration_options(cfg),
    ).values  # fmt: skip
    data["jeu tenu à l'écart"] = oof_scores(
        X, y, data["jeu"].to_numpy(), n_splits=data["jeu"].nunique(),
        calibration="platt", calibration_splits=3, **commun,
    ).values  # fmt: skip
    spec = foundation_classes(enc, code)
    classes = list(
        dict.fromkeys([spec["classe"], *(spec.get("variante") or {}).get("classes", [])])
    )
    lots = sorted((config_path(cfg, "logits") / enc).glob("lot_*.parquet"))
    lg = pd.concat([pd.read_parquet(f, columns=["window_id", *classes]) for f in lots])
    data = data.merge(lg, on="window_id", how="left", validate="one_to_one")
    data["sortie de Perch, classe"] = data[spec["classe"]]
    data["sortie de Perch, maximum"] = data[classes].max(axis=1)
    mesures = ["sortie de Perch, classe", "sortie de Perch, maximum", "CV par point",
               "jeu tenu à l'écart"]  # fmt: skip
    if data[mesures].isna().any().any():
        raise SystemExit("fenêtres sans score : logits et stock ne vont pas ensemble")
    return data.groupby("recording_id").agg(
        {"jeu": "first", "point": "first", "y": "max"} | dict.fromkeys(mesures, "max")
    )


def resumer(f: pd.DataFrame, base: str) -> pd.DataFrame:
    lignes = []
    for m in f.columns[3:]:
        bornes = intervalles(f, m)
        for jeu, v in ap_des_jeux(f, m).items():
            g = f if jeu == "moyenne" else f[f["jeu"] == jeu]
            pos = g[g["y"] == 1]
            lignes.append((base, m, jeu, v, *bornes[jeu], len(g), len(pos),
                           g["point"].nunique(), pos["point"].nunique()))  # fmt: skip
    return pd.DataFrame(lignes, columns=["base", "mesure", "jeu", "ap", "bas", "haut", "fichiers",
                                         "positifs", "points", "points_positifs"])  # fmt: skip


def main(argv: list[str] | None = None) -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap_ = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap_.add_argument("--projet", required=True, choices=["Gunshot", "Rain", "Kwata"])
    ap_.add_argument("--copie", type=Path, required=True, help="base corrigée")
    ap_.add_argument("--sortie", type=Path, required=True, help="dossier des tableaux")
    a = ap_.parse_args(argv)
    cfg = configurer(a.projet)
    from kit.core.config import config_path

    tables = []
    for nom, base in (("origine", config_path(cfg, "db")), ("corrigée", a.copie)):
        fait = a.sortie / f"scores_{a.projet}_{nom}.parquet"
        if fait.is_file():
            f = pd.read_parquet(fait)
        else:
            con = ouvrir(base)
            try:
                f = scores(con, cfg)
            finally:
                con.close()
            f.to_parquet(fait)
        tables.append(resumer(f, nom))
        print(tables[-1].round(3).to_string(index=False), flush=True)
    pd.concat(tables).to_csv(a.sortie / f"ecart_{a.projet}.csv", index=False, encoding="utf-8")


if __name__ == "__main__":
    main()
