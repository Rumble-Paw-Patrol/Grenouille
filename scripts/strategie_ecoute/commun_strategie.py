"""Ce que partagent les scripts de l'étude « quelle façon de choisir les extraits à écouter ? ».

Le vivier : les extraits de 30 s des lots 1 et 2 que Léonard a écoutés. Ils ont été tirés par plan
(`kit/annotation/plan.py`, `training_lot`), sans aucun score. Les étiquettes des autres
enregistrements ne sont jamais lues : `masquer` cache à la connexion, par une vue temporaire, toute
écoute hors des lots 1 et 2. Le jeu test_v1 ne peut donc pas entrer dans un calcul, même par erreur.

- **positif** : dernière version de l'écoute, intervalle encore valable, A. blanci sûr
  (`blanci`, `blanci_chorus`) ; règle du banc (`commun_jeux.verite_extraits`) ;
- **douteux** : seulement un « A. blanci ? ». Il coûte une écoute, ne compte pas parmi les positifs
  trouvés, et n'est pas jugé sur la campagne tenue à l'écart.

Base et embeddings sont en lecture seule. `preparer.py` range le vivier dans
`rapports/autonomie-noel/strategie/` (non versionné) ; seuls des tableaux sans micro, date ni
identifiant vont dans `scripts/strategie_ecoute/resultats/`.
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
for dossier in (ROOT, ROOT / "scripts" / "jeux_v2"):
    if str(dossier) not in sys.path:
        sys.path.insert(0, str(dossier))

import commun_jeux as J  # noqa: E402, F401  (relu par les autres scripts : `C.J`)

HERE = Path(__file__).resolve().parent
RESULTATS = HERE / "resultats"
SORTIES = ROOT / "rapports" / "autonomie-noel" / "strategie"
FIGURES = ROOT / "documentation" / "strategie-d-ecoute"
ENCODEURS = {"birdnet": "birdnet-bacpipe1.3.5", "perch": "perch_v2-bacpipe1.3.5"}
NOMS = {"birdnet": "BirdNET 2.4", "perch": "Perch 2.0"}


def masquer(con, recording_ids) -> None:
    """Cache les écoutes des autres enregistrements : les vues temporaires `spans` et `intervals`
    passent devant les tables de la base (le schéma `temp` est lu en premier par SQLite)."""
    con.execute("CREATE TEMP TABLE vivier_ids (recording_id TEXT PRIMARY KEY)")
    con.executemany("INSERT INTO vivier_ids VALUES (?)", [(r,) for r in sorted(set(recording_ids))])
    con.execute(
        "CREATE TEMP VIEW spans AS SELECT * FROM main.spans "
        "WHERE recording_id IN (SELECT recording_id FROM vivier_ids)"
    )
    con.execute(
        "CREATE TEMP VIEW intervals AS SELECT * FROM main.intervals "
        "WHERE span_id IN (SELECT span_id FROM temp.spans)"
    )


def proba_tirage(vivier: pd.DataFrame, rec: pd.DataFrame, cfg: dict) -> np.ndarray:
    """Probabilité qu'avait chaque enregistrement du vivier d'être tiré par `plan.training_lot`,
    recalculée (le plan ne l'a pas écrite pour l'entraînement). `rec` : `plan.eligible_recordings`.

    Un point d'écoute de 2026 : un jour au hasard par tranche, un enregistrement au hasard ce
    jour-là ; les deux pics toujours, une seule des autres tranches (une chance sur trois). Une
    station de 2023 : le nombre moyen d'extraits de la période et de la tranche, un par jour.
    Approchée : le contrôle qualité a changé depuis le tirage."""
    from kit.annotation.plan import PEAKS, _quota

    plan, lot = cfg["plan"], cfg["plan"]["lot1"]
    autres = len(plan["tranches"]) - len(PEAKS)
    par_periode = _quota(lot["per_station_2023"], lot["periods_2023"])
    rec = rec.assign(period=rec["period"].fillna(""))
    cle = ["point", "period", "tranche"]
    jours = rec.groupby(cle)["day"].nunique()
    par_jour = rec.groupby([*cle, "day"]).size()
    place = rec.set_index("recording_id")[[*cle, "day"]]
    out = np.full(len(vivier), np.nan)
    for i, rid in enumerate(vivier["recording_id"]):
        if rid not in place.index:
            continue
        point, periode, tranche, jour = place.loc[rid]
        pic = tranche in PEAKS
        if periode:
            n = par_periode[periode]
            n_pic = round(lot["peak_share"] * n)
            k = n_pic / len(PEAKS) if pic else (n - n_pic) / autres
        else:
            k = 1.0 if pic else (lot["per_point_2026"] - len(PEAKS)) / autres
        d = jours[(point, periode, tranche)]
        out[i] = min(1.0, k / d) / par_jour[(point, periode, tranche, jour)]
    return out


def charger(encodeur: str) -> tuple[pd.DataFrame, pd.DataFrame, np.ndarray]:
    """(extraits, fenêtres, embeddings) rangés par `preparer.py`. `fenetres.extrait` : ligne de la
    table des extraits ; `y` : 1, 0, ou -1 (fenêtre douteuse ou au bord, écartée de la tête)."""
    ext = pd.read_parquet(SORTIES / "vivier.parquet")
    fen = pd.read_parquet(SORTIES / f"fenetres_{encodeur}.parquet")
    return ext, fen, np.load(SORTIES / f"X_{encodeur}.npy")


def ecrire(table: pd.DataFrame, nom: str) -> Path:
    RESULTATS.mkdir(parents=True, exist_ok=True)
    path = RESULTATS / nom
    table.to_csv(path, index=False, float_format="%.4g", lineterminator="\n")
    return path
