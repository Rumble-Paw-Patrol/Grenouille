"""Juge un détecteur sur test_v1 et son complément, une fois la file proposée écoutée.

    uv run --no-sync python scripts/jeux_v2/mesurer.py --scores scores.csv --seuil 0.5

`--scores` : CSV ou parquet, colonnes `recording_id` et `score` (un score par enregistrement de 2
minutes, le même détecteur partout). `--sans-complement` : test_v1 seul, avant toute écoute.

Rend, niveau par niveau, le rappel, la précision, la prévalence et l'AP, pondérés par les
probabilités de tirage (`estimateur.py`), avec l'intervalle par point d'écoute. Les niveaux ne se
mélangent pas : leurs poids viennent de tirages différents. S'arrête si un enregistrement de la file
n'a pas été écouté en entier (ses 2 minutes, en un ou plusieurs extraits) : l'oublier fausserait la
mesure. À lire une seule fois, pour le modèle retenu.
Le seuil se règle sur l'entraînement, jamais ici.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import commun_jeux as J
import estimateur as E
import numpy as np
import pandas as pd

DUREE_S = 120.0  # tous les enregistrements de 2026 du cadre durent 2 minutes
TOLERANCE_S = 1.0


def secondes_ecoutees(lus: pd.DataFrame) -> pd.Series:
    """Par enregistrement, durée de la réunion de ses extraits écoutés : quatre extraits de 30 s ou
    une seule écoute de 0 à 120 s donnent 120, deux extraits qui se chevauchent ne comptent pas
    deux fois."""
    total = {}
    for rid, g in lus.sort_values("start_s").groupby("recording_id"):
        somme, fin = 0.0, 0.0
        for debut, bout in zip(g["start_s"], g["end_s"], strict=True):
            somme += max(0.0, bout - max(debut, fin))
            fin = max(fin, bout)
        total[rid] = somme
    return pd.Series(total, dtype=float)


def assembler(test_v1: pd.DataFrame, cadre: pd.DataFrame | None, lus: pd.DataFrame) -> pd.DataFrame:
    """Une ligne par enregistrement écouté : `niveau`, `point`, `y`, `pi`. `test_v1` :
    `commun_jeux.verite_test` ; `cadre` : `cadre.parquet` de `tirer_file.py`, ou rien ; `lus` :
    `commun_jeux.ecoutes`."""
    v1 = test_v1[["recording_id", "niveau", "point", "pos", "prob_tirage"]]
    v1 = v1.rename(columns={"pos": "y", "prob_tirage": "pi"})
    if cadre is None:
        return v1.reset_index(drop=True)
    c = cadre[cadre["tire"]].copy()
    lus = lus[lus["source"] == "plan"]
    lus = lus[lus["recording_id"].isin(c["recording_id"])]
    entendu = c["recording_id"].map(secondes_ecoutees(lus)).fillna(0.0)
    incomplets = c[entendu < DUREE_S - TOLERANCE_S]
    if len(incomplets):
        raise SystemExit(
            f"{len(incomplets)} enregistrement(s) de la file sur {len(c)} pas écoutés en entier "
            f"({', '.join(incomplets['recording_id'].head(5))}"
            f"{'…' if len(incomplets) > 5 else ''}) : finir la file, ou --sans-complement pour "
            "test_v1 seul"
        )
    c["y"] = c["recording_id"].map(lus.groupby("recording_id")["pos"].max()).astype(bool)
    # Un enregistrement de test_v1 pouvait aussi être tiré par le complément : π de la réunion.
    pi = cadre.set_index("recording_id")["pi"]
    v1 = v1.assign(pi=v1["recording_id"].map(pi).fillna(v1["pi"]))
    c = c.rename(columns={"groupe": "niveau"})[list(v1.columns)]
    return pd.concat([v1, c], ignore_index=True)


def tableau(t: pd.DataFrame, seuil: float) -> pd.DataFrame:
    lignes = []
    for niveau, g in t.groupby("niveau"):
        y, s, pi, pt = (g[k].to_numpy() for k in ("y", "score", "pi", "point"))
        y = y.astype(bool)
        base = {"niveau": J.NOMS_NIVEAUX[niveau], "ecoutes": len(g), "positifs": int(y.sum())}
        base["points_positifs"] = len(np.unique(pt[y].astype(str)))
        for nom, m in (
            ("rappel", E.rappel(y, s >= seuil, pi, pt)),
            ("précision", E.precision(y, s >= seuil, pi, pt)),
            ("prévalence", E.prevalence(y, pi, pt)),
        ):
            lignes.append({**base, "mesure": nom, "valeur": m.valeur, "bas": m.bas, "haut": m.haut})
        if y.any():
            v, bas, haut = E.intervalle_ap(y, s, pi, pt)
            lignes.append({**base, "mesure": "AP", "valeur": v, "bas": bas, "haut": haut})
    return pd.DataFrame(lignes)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--scores", type=Path, required=True)
    ap.add_argument("--seuil", type=float, required=True)
    ap.add_argument("--cadre", type=Path, default=J.SORTIES / "file_proposee" / "cadre.parquet")
    ap.add_argument("--sans-complement", action="store_true")
    args = ap.parse_args()
    cfg, con = J.ouvrir()
    cadre = None if args.sans_complement else pd.read_parquet(args.cadre)
    t = assembler(J.verite_test(con, J.enregistrements(con, cfg)), cadre, J.ecoutes(con))
    lire = pd.read_parquet if args.scores.suffix == ".parquet" else pd.read_csv
    t = t.merge(lire(args.scores)[["recording_id", "score"]], on="recording_id", how="left")
    if t["score"].isna().any():
        raise SystemExit(f"{int(t['score'].isna().sum())} enregistrement(s) du test sans score")
    print(tableau(t, args.seuil).round(3).to_string(index=False))


if __name__ == "__main__":
    main()
