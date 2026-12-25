"""Ce que partagent les scripts de l'étude « combien d'annotations de plus, et de quelle sorte ? ».

Lecture seule de la base et des embeddings déjà extraits (`rapports/structure_acoustique/`).
Données : les écoutes d'entraînement des files `lot1` et `lot2`, un extrait de 30 s par
enregistrement. Le test n'entre jamais : ses enregistrements (`kit.inputs.frozen`, garde du jeu de
test) sont retirés avant que leurs étiquettes ou leurs embeddings soient lus par l'étude, et
`preparer` s'arrête s'il en reste un.

- **Positif** : dernière version de l'écoute, intervalle encore valable, A. blanci sûr (`blanci`,
  `blanci_chorus`), de Léonard ou de Benoît.
- **Douteux** : aucun A. blanci sûr, mais un « A. blanci ? ». Appris comme le fait le kit (ses
  fenêtres douteuses sont écartées, les autres sont négatives), jamais jugé.
- **Point d'écoute** : celui de `plan/partition_v1.csv`.
"""

from __future__ import annotations

import hashlib
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "jeux_v2"))
import commun_jeux as J  # noqa: E402

RESULTATS = Path(__file__).resolve().parent / "resultats"
SORTIES = ROOT / "rapports" / "autonomie-noel" / "courbe"
FIGURES = ROOT / "documentation" / "effort-d-annotation"
ENCODEURS = {"birdnet": "birdnet-bacpipe1.3.5", "perch": "perch_v2-bacpipe1.3.5"}
NOMS = {"birdnet": "BirdNET 2.4", "perch": "Perch 2.0"}
# Les quatre campagnes qui ont assez de positifs pour être jugées (10 au moins) : celles du point 5
# de l'étude de structure acoustique.
JUGEES = ("Mataroni 2026-01", "Kaw 2023", "Molokoi 2023", "Tresor 2023")
GRAINE = 20261225


def preparer(cle: str) -> tuple[pd.DataFrame, np.ndarray]:
    """(fenêtres d'entraînement étiquetées, embeddings) d'un encodeur, sans rien du test.

    Colonnes : `extrait` (numéro sans lien avec l'enregistrement), `y`, `campagne`, `lieu` (numéro
    du point d'écoute), `y_extrait`, `douteux`. Gardé dans `rapports/` pour les reprises ; à
    effacer si les écoutes changent."""
    cache = SORTIES / f"fenetres_{cle}"
    if cache.with_suffix(".npy").exists() and cache.with_suffix(".parquet").exists():
        return pd.read_parquet(cache.with_suffix(".parquet")), np.load(cache.with_suffix(".npy"))
    from kit.core.db import encoder_params
    from kit.inputs.dataset import (
        EXCLUDED_LABELS,
        interval_labels,
        load_spans,
        recording_durations,
    )
    from kit.inputs.frozen import frozen_recordings

    encodeur = ENCODEURS[cle]
    cfg, con = J.ouvrir()
    rec = J.enregistrements(con, cfg)
    appris = {r for f in J.FILES_TRAIN for r in J.lire_file(f)["recording_id"]}
    rec = rec[rec["recording_id"].isin(appris - frozen_recordings(cfg))]
    verifier_sans_test(rec)
    dossier = J.structure().TRAVAIL / encodeur
    meta = pd.read_parquet(dossier / "annotees.parquet").reset_index(names="ligne")
    grille = meta[meta["recording_id"].isin(rec["recording_id"])]
    grille = grille.assign(dur_s=float(encoder_params(con, encodeur)["window_s"]))
    spans, intervals = (t[t["recording_id"].isin(rec["recording_id"])] for t in load_spans(con))
    lab = interval_labels(spans, intervals, grille, durations=recording_durations(con))
    tous = lab.groupby("recording_id").agg(
        y_extrait=("y", "max"),
        doute=("label", lambda s: s.isin(set(EXCLUDED_LABELS) - {"edge"}).any()),
    )
    lab = lab[~lab["label"].isin(EXCLUDED_LABELS)]
    lab = lab.merge(grille[["window_id", "ligne"]], on="window_id").sort_values("ligne")
    lab = lab.merge(rec[["recording_id", "point", "campagne"]], on="recording_id")
    lab["y_extrait"] = lab["recording_id"].map(tous["y_extrait"]).astype(int)
    lab["douteux"] = lab["recording_id"].map(tous["doute"]) & (lab["y_extrait"] == 0)
    X = np.load(dossier / "X16_annotees.npy", mmap_mode="r")[lab["ligne"].to_numpy()]
    X = np.asarray(X, dtype=np.float32)
    if (lab.groupby("recording_id")["y"].max() != lab.groupby("recording_id")["y_extrait"].first()
        ).any():  # fmt: skip
        raise SystemExit("un extrait positif n'a plus de fenêtre positive")
    out = pd.DataFrame(
        {
            "extrait": anonymes(lab["recording_id"]),
            "y": lab["y"].astype(int),
            "campagne": lab["campagne"],
            "lieu": anonymes(lab["point"]),
            "y_extrait": lab["y_extrait"],
            "douteux": lab["douteux"].astype(bool),
        }
    ).reset_index(drop=True)
    SORTIES.mkdir(parents=True, exist_ok=True)
    np.save(cache.with_suffix(".npy"), X)
    out.to_parquet(cache.with_suffix(".parquet"), index=False)
    return out, X


def verifier_sans_test(rec: pd.DataFrame) -> None:
    """S'arrête si un enregistrement n'est pas sur un point d'écoute d'entraînement."""
    if rec.empty or set(rec["niveau"]) != {J.TRAIN}:
        raise SystemExit("un enregistrement ne vient pas d'un point d'écoute d'entraînement")


def anonymes(s: pd.Series) -> np.ndarray:
    """Numéros 0, 1, 2… dans l'ordre d'une empreinte : aucun identifiant ne sort de `preparer`, et
    les numéros sont les mêmes pour les deux encodeurs quand les valeurs sont les mêmes."""
    noms = sorted(set(s), key=lambda v: hashlib.sha256(str(v).encode()).hexdigest())
    return s.map({n: i for i, n in enumerate(noms)}).to_numpy()


def extraits(d: pd.DataFrame) -> pd.DataFrame:
    """Un extrait par ligne : `extrait`, `campagne`, `lieu`, `pos`, `douteux`."""
    e = d.groupby("extrait").agg(
        campagne=("campagne", "first"),
        lieu=("lieu", "first"),
        pos=("y_extrait", "first"),
        douteux=("douteux", "first"),
    )
    return e.reset_index()


def ap_ponderees(y: np.ndarray, score: np.ndarray, poids: np.ndarray) -> np.ndarray:
    """AP de `score` pour chaque ligne de `poids` (tirages × extraits) ; NaN sans positif. Même
    valeur que scikit-learn quand aucun score n'est répété."""
    ordre = np.argsort(-score, kind="stable")
    w = poids[:, ordre].astype(float)
    vrais = w * y[ordre]
    total = vrais.sum(axis=1)
    with np.errstate(invalid="ignore", divide="ignore"):
        precision = np.cumsum(vrais, axis=1) / np.cumsum(w, axis=1)
        return np.nansum(vrais * precision, axis=1) / np.where(total > 0, total, np.nan)
