"""Étape 1 : scores par fichier de dix modèles qui n'ont pas appris le jeu jugé (PROTOCOLE.md).

Lit les données extraites par scripts/banc_projets/extraire_projets.py. Un fichier écrit par
combinaison, sous rapports/swarm-janvier/erreurs-projets/<Projet>/scores/ ; relancé, le script ne
refait que ce qui manque. Un processus par projet.

    uv run --no-sync python scripts/erreurs_projets/scores_hors_jeu.py --projet Kwata
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
for _d in (ROOT, ROOT / "scripts" / "banc_projets"):
    if str(_d) not in sys.path:
        sys.path.append(str(_d))

import banc_projets as BP  # noqa: E402
import projets as P  # noqa: E402

SORTIE = ROOT / "rapports" / "swarm-janvier" / "erreurs-projets"  # non versionné
TETES = ("logistic", "lda_shrunk", "prototype")
SANS = "perch|sans entraînement"
COURTS = dict(zip(P.ENCODEURS, ("birdnet2", "perch", "birdnet3"), strict=True))
DETECTEUR = "perch|logistic"


def nom(encodeur: str, tete: str) -> str:
    return f"{COURTS[encodeur]}|{tete}"


MODELES = (*(nom(e, t) for e in P.ENCODEURS for t in TETES), SANS)


def une_combinaison(projet: str, encodeur: str, tete: str, donnees: Path) -> pd.DataFrame:
    """Score de chaque fichier noté par une tête qui n'a pas appris sa publication."""
    f, X = P.charger(projet, encodeur, donnees)
    e, paires = P.fichiers(projet, donnees), P.voisins(projet, donnees)
    cfg = P.configuration(projet)
    parts = []
    for train, test in P.tours(f, e, "jeu", paires).values():
        if set(f["source"].iloc[train]) & set(f["source"].iloc[test]):
            raise ValueError("la publication jugée a servi à apprendre")
        scores, _ = BP.noter_tour(f, X, tete, train, test, cfg)
        parts.append(BP.scores_fichiers(f, test, scores)["score"])
    return pd.concat(parts).rename("score").to_frame()


def sans_entrainement(projet: str, donnees: Path) -> tuple[pd.Series, pd.Series]:
    """(sortie de Perch par fichier, début de la fenêtre où elle est la plus haute)."""
    lg = pd.read_parquet(P.dossier(projet, donnees) / "donnees" / "logits.parquet")
    f = pd.read_parquet(P.dossier_donnees(projet, P.PERCH, donnees) / "fenetres.parquet")
    f = f.merge(lg[["window_id", P.REFERENCES[projet]]], on="window_id", validate="1:1")
    haut = f.loc[f.groupby("recording_id")[P.REFERENCES[projet]].idxmax()]
    haut = haut.set_index("recording_id")
    return haut[P.REFERENCES[projet]], haut["offset_s"]


def lire(projet: str, sortie: Path = SORTIE, donnees: Path = P.SORTIE) -> pd.DataFrame:
    """Un fichier noté par ligne : jeu, source, point, y, duree_s, `debut` (fenêtre la plus haute
    de Perch) et une colonne par modèle. Refuse une table incomplète."""
    e = P.fichiers(projet, donnees)
    e = e[e["note"]].drop(columns="note")
    for m in MODELES[:-1]:
        e[m] = pd.read_parquet(chemin(projet, m, sortie))["score"].reindex(e.index)
    sortie_perch, debut = sans_entrainement(projet, donnees)
    e[SANS], e["debut"] = sortie_perch.reindex(e.index), debut.reindex(e.index)
    if e[list(MODELES)].isna().any().any():
        raise ValueError(f"{projet} : des fichiers sans score")
    return e


def chemin(projet: str, modele: str, sortie: Path = SORTIE) -> Path:
    return Path(sortie) / projet / "scores" / f"{modele.replace('|', '_')}.parquet"


def main(argv: list[str] | None = None) -> int:
    a = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    a.add_argument("--projet", required=True, choices=P.PROJETS)
    projet = a.parse_args(argv).projet
    P.console_utf8()
    P.choisir(projet)
    from threadpoolctl import threadpool_limits

    with threadpool_limits(2):
        for encodeur in P.ENCODEURS:
            for tete in TETES:
                cible, debut = chemin(projet, nom(encodeur, tete)), time.time()
                if cible.exists():
                    continue
                t = une_combinaison(projet, encodeur, tete, P.SORTIE)
                P.C.ecrire_atomique(cible, lambda p, t=t: t.to_parquet(p))
                print(f"{projet} {nom(encodeur, tete)} : {len(t)} fichiers, "
                      f"{time.time() - debut:.0f} s", flush=True)  # fmt: skip
    return 0


if __name__ == "__main__":
    sys.exit(main())
