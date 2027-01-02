"""Scores des jeux publics pour juger les règles de seuil : la tête logistique de l'application
et la sortie de Perch 2.0 sans entraînement, une publication écartée à la fois (PROTOCOLE.md).

Lit les données extraites par scripts/banc_projets/extraire_projets.py. Écrit, par projet et par
publication écartée, `<sortie>/scores/<Projet>/<publication>.parquet` : une ligne par passage,
`role` « choix » (scores hors pli des autres publications, où le seuil se choisit) ou « juge »
(la publication écartée) ; et `<sortie>/scores/<Projet>_service.parquet`, les scores hors pli de
tous les jeux, pour la mesure en Guyane. Un fichier déjà écrit n'est pas refait.

    uv run --no-sync python scripts/seuils_projets/scores.py --projet Gunshot   # puis Rain, Kwata
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
for _d in (ROOT, ROOT / "scripts" / "banc_projets"):
    if str(_d) not in sys.path:
        sys.path.append(str(_d))

SORTIE = ROOT / "rapports" / "swarm-janvier" / "seuils"  # non versionné
PROJETS = ("Gunshot", "Rain", "Kwata")
MIN_FICHIERS = 10


def publications(e: pd.DataFrame) -> list[str]:
    """Publications jugées : au moins un de leurs jeux a dix fichiers sans la cible, et les
    autres publications ont de quoi apprendre et choisir un seuil (les deux classes)."""
    sans = e[e["y"] == 0].groupby(["source", "jeu"]).size()
    candidates = sorted({s for (s, _), n in sans.items() if n >= MIN_FICHIERS})
    return [s for s in candidates if e.loc[e["source"] != s, "y"].nunique() == 2]


def sans_voisins(f: pd.DataFrame, appris: np.ndarray, juges: np.ndarray, paires) -> np.ndarray:
    """Retire de `appris` (lignes) les fichiers presque identiques à un fichier jugé."""
    noms = set(f["recording_id"].iloc[juges])
    proches = set(paires.loc[paires["a"].isin(noms), "b"])
    proches |= set(paires.loc[paires["b"].isin(noms), "a"])
    return appris[~f["recording_id"].iloc[appris].isin(proches).to_numpy()]


def une_publication(projet: str, ecartee: str) -> pd.DataFrame:
    import banc_projets as BP
    import projets as P

    from kit.evaluation.evaluate import fold_assignment

    f, X = P.charger(projet, P.PERCH)
    paires, cfg = P.voisins(projet), P.configuration(projet)
    source = f["source"].to_numpy()
    autres, juges = np.flatnonzero(source != ecartee), np.flatnonzero(source == ecartee)
    logits = pd.read_parquet(P.dossier(projet) / "donnees" / "logits.parquet")
    brut = f["window_id"].map(logits.set_index("window_id")[P.REFERENCES[projet]])
    if brut.isna().any():
        raise ValueError(f"{projet} : des passages sans sortie de Perch")

    def noter(appris: np.ndarray, test: np.ndarray) -> np.ndarray:
        appris = P.plafonner(f, sans_voisins(f, appris, test, paires))
        return BP.noter_tour(f, X, "logistic", appris, test, cfg)[0]

    e = P.fichiers(projet)
    e = e[e["source"] != ecartee]
    signature = np.where(e["y"] == 1, 1 + pd.factorize(e["jeu"], sort=True)[0], 0)
    plis = f["point"].map(fold_assignment(e["point"].to_numpy(), signature, 5, P.SEED)).to_numpy()
    hors_pli = np.full(len(f), np.nan)
    for k in range(5):
        test = autres[plis[autres] == k]
        if len(test):
            hors_pli[test] = noter(autres[plis[autres] != k], test)
    hors_pli[juges] = noter(autres, juges)
    lignes = np.concatenate([autres, juges])
    t = f.iloc[lignes][["recording_id", "jeu", "source", "point", "y"]].reset_index(drop=True)
    t["role"] = np.repeat(["choix", "juge"], [len(autres), len(juges)])
    t["logistique"], t["perch"] = hors_pli[lignes], brut.to_numpy(float)[lignes]
    if not np.isfinite(t[["logistique", "perch"]].to_numpy()).all():
        raise ValueError(f"{projet}, {ecartee} : scores manquants")
    return t


def en_service(projet: str) -> pd.DataFrame:
    """Scores hors pli par point d'écoute de la logistique apprise sur tous les jeux, sans
    plafond : ceux d'où le kit tire le seuil de la tête en service. Contrôle : la règle A doit y
    retrouver ce seuil à peu près (les plis ne sont pas exactement les mêmes)."""
    import banc_projets as BP
    import projets as P

    from kit.evaluation.evaluate import fold_assignment

    f, X = P.charger(projet, P.PERCH)
    cfg = P.configuration(projet)
    pli = f["point"].map(fold_assignment(f["point"].to_numpy(), f["y"].to_numpy(), 5, P.SEED))
    pli, s = pli.to_numpy(), np.full(len(f), np.nan)
    for k in np.unique(pli):
        test = np.flatnonzero(pli == k)
        s[test] = BP.noter_tour(f, X, "logistic", np.flatnonzero(pli != k), test, cfg)[0]
    colonnes = ["recording_id", "offset_s", "dur_s", "jeu", "source", "point", "y"]
    return f[colonnes].assign(logistique=s)


def main(argv: list[str] | None = None) -> int:
    a = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    a.add_argument("--projet", required=True, choices=PROJETS)
    projet = a.parse_args(argv).projet
    import projets as P

    P.console_utf8()
    P.choisir(projet)
    dossier = SORTIE / "scores" / projet
    dossier.mkdir(parents=True, exist_ok=True)
    for s in publications(P.fichiers(projet)):
        cible, debut = dossier / f"{s}.parquet", time.time()
        if cible.exists():
            continue
        t = une_publication(projet, s)
        t.to_parquet(cible.with_suffix(".tmp"), index=False)
        cible.with_suffix(".tmp").replace(cible)
        print(f"{projet} sans {s} : {len(t)} passages, {time.time() - debut:.0f} s", flush=True)
    cible = SORTIE / "scores" / f"{projet}_service.parquet"
    if not cible.exists():
        en_service(projet).to_parquet(cible, index=False)
        print(f"{projet} : scores hors pli de tous les jeux", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
