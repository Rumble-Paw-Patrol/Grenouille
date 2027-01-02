"""Ce que vaut la recette des têtes de Gunshot, Rain et Kwata dans une publication jamais apprise.

La comparaison du 11/12/2026 (`scripts/tirs_pluie_kwata/comparer.py`) écarte un jeu à la fois. Pour
la pluie, cela ne suffit pas : hardRain Brésil et Java viennent des mêmes auteurs, BE-Ambient et
HTS-Forest de la même compilation ; écarter l'un laisse l'autre dans l'apprentissage. Ici, toute la
publication sort. Même recette que la tête rangée : logistique du kit (`fit_logistic`) sur toutes
les fenêtres, à la régularisation C de cette tête (lue dans son manifeste). Limite : ce C a été
choisi avec tous les jeux, publication écartée comprise.

Une table par combinaison, écrite d'un coup :
`<sortie>/hors_publication/<Projet>/<encodeur>__<publication>.parquet`, une ligne par fichier
(score = maximum de ses fenêtres). Chaque table dit d'où elle vient (PROVENANCE : empreinte de la
tête, C, graine, empreintes et date des données extraites). Au lancement suivant, une table de même
provenance est sautée, une autre est refaite ; `mesures_projets.py` refait le contrôle.
Données : celles qu'a extraites `scripts/banc_projets/extraire_projets.py`, lues seulement.

`--corrections <dossier>` mesure ce que changent les étiquettes corrigées depuis dans ces jeux
(`corrections_<Projet>.csv` de `scripts/tirs_pluie_kwata/corriger_bases.py`) : les fichiers passés
en douteux sortent de l'apprentissage et de la mesure, à C inchangé. Ces tables vont à part, dans
`<sortie>/hors_publication_corrigee/`. Un projet sans étiquette corrigée n'en a pas besoin : un
point d'écoute corrigé ne change ni la tête, à C inchangé, ni ses scores.

    uv run --no-sync python scripts/modeles/hors_publication.py --donnees <dossier des bases>
    uv run --no-sync python scripts/modeles/hors_publication.py --donnees <dossier des bases> \\
        --corrections <dossier des corrections>
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

RACINE = Path(__file__).resolve().parents[2]
RAPPORTS = RACINE / "rapports" / "swarm-janvier"
PROJETS = ("Gunshot", "Kwata", "Rain")  # le plus court d'abord
ENCODEURS = ("perch_v2-bacpipe1.3.5", "birdnet-bacpipe1.3.5", "birdnet_v3_0-3.0.1")
# Ce qui doit être pareil pour qu'une table déjà écrite serve encore
PROVENANCE = ("C", "graine", "sha256_poids", "sha256_fenetres", "sha256_embeddings")


def provenance(tete: Path, extraits: Path) -> dict:
    """D'où vient une table : tête rangée et données extraites."""
    from mesures_projets import sha256

    meta = json.loads((tete / "manifest.json").read_text("utf-8"))
    X = extraits / "X16.npy"
    return {
        "C": float(meta["C"]), "graine": int(meta["seed"]),
        "sha256_poids": sha256(tete / "weights.npz"),
        "sha256_fenetres": sha256(extraits / "fenetres.parquet"), "sha256_embeddings": sha256(X),
        "extrait_le": datetime.fromtimestamp(X.stat().st_mtime, UTC).isoformat(),
    }  # fmt: skip


def a_jour(table: Path, attendue: dict) -> bool:
    if not table.exists():
        return False
    voulues = [c for c in (*PROVENANCE, "sha256_corrections") if c in attendue]
    if not set(voulues) <= set(pq.read_schema(table).names):
        return False
    lue = pd.read_parquet(table, columns=voulues).drop_duplicates()
    return len(lue) == 1 and all(lue.iloc[0][c] == attendue[c] for c in voulues)


def une(f: pd.DataFrame, X: np.ndarray, publication: str, C: float, graine: int) -> pd.DataFrame:
    """Scores par fichier de `publication`, d'une tête apprise sur toutes les autres."""
    from kit.heads.head import fit_logistic

    dehors = f["source"].to_numpy() == publication
    y = f["y"].to_numpy().astype(int)
    if len(np.unique(y[~dehors])) < 2:
        raise ValueError(f"{publication} écartée : il ne reste qu'une classe à apprendre")
    tete = fit_logistic(np.asarray(X[~dehors], dtype=np.float32), y[~dehors], C, graine)
    scores = tete.decision(np.asarray(X[dehors]))
    return (
        f.loc[dehors, ["recording_id", "jeu", "source", "point", "y"]]
        .assign(score=scores.astype(float))
        .groupby("recording_id")
        .agg(score=("score", "max"), fenetres=("score", "size"), y=("y", "max"),
             jeu=("jeu", "first"), source=("source", "first"), point=("point", "first"))
        .reset_index()
    )  # fmt: skip


def main(argv: list[str] | None = None) -> int:
    a = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    a.add_argument("--donnees", type=Path, required=True, help="dossier qui contient Gunshot/…")
    a.add_argument("--extraits", type=Path, default=RAPPORTS / "banc-projets")
    a.add_argument("--sortie", type=Path, default=RAPPORTS / "fiches-modeles")
    a.add_argument("--corrections", type=Path, help="dossier des corrections_<Projet>.csv")
    a.add_argument("--projet", choices=PROJETS, action="append")
    a.add_argument("--encodeur", choices=ENCODEURS, action="append")
    o = a.parse_args(argv)
    sys.path[:0] = [str(RACINE), str(Path(__file__).resolve().parent)]
    os.environ.setdefault("KIT_DETECTEUR", "Gunshot")  # le kit veut un détecteur à l'import
    from mesures_projets import lire_corrections, sha256

    for projet in o.projet or PROJETS:
        nom, retires, de_plus = "hors_publication", set(), {}
        if o.corrections:
            fichier = o.corrections / f"corrections_{projet}.csv"
            retires = lire_corrections(fichier)[1]
            nom, de_plus = "hors_publication_corrigee", {"sha256_corrections": sha256(fichier)}
            if not retires:
                print(f"{projet} : aucune étiquette corrigée, rien à réapprendre")
                continue
        for enc in o.encodeur or ENCODEURS:
            d = o.extraits / projet / "donnees" / enc
            f = pd.read_parquet(d / "fenetres.parquet")
            X = np.load(d / "X16.npy", mmap_mode="r")
            tete = o.donnees / projet / "data" / "models" / "head" / f"{enc}-v1"
            origine = provenance(tete, d) | de_plus
            if retires:
                garde = ~f["recording_id"].isin(retires).to_numpy()
                f, X = f[garde].reset_index(drop=True), X[garde]
            dossier = o.sortie / nom / projet
            dossier.mkdir(parents=True, exist_ok=True)
            for publication in sorted(f["source"].unique()):
                cible, debut = dossier / f"{enc}__{publication}.parquet", time.time()
                if a_jour(cible, origine):
                    continue
                t = une(f, X, publication, origine["C"], origine["graine"]).assign(**origine)
                t.to_parquet(cible.with_suffix(".tmp"), index=False)
                cible.with_suffix(".tmp").replace(cible)
                print(f"{projet} {enc} sans {publication} : {len(t)} fichiers, "
                      f"{time.time() - debut:.0f} s", flush=True)  # fmt: skip
    return 0


if __name__ == "__main__":
    sys.exit(main())
