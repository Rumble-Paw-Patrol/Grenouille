"""Ce que partagent les scripts de l'étude « structure acoustique du corpus ».

Base ouverte en lecture seule (`mode=ro`), campagnes de pose, tranches horaires, graines.
Rien ici n'écrit dans la base ni dans les stocks d'embeddings.
"""

from __future__ import annotations

import os
import sqlite3
import subprocess
import sys
import zlib
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("KIT_DETECTEUR", "Blanci")  # lu à l'import de kit

HERE = Path(__file__).resolve().parent
RESULTATS = HERE / "resultats"
TRAVAIL = ROOT / "rapports" / "structure_acoustique"  # gros fichiers, jamais versionnés
ENCODEURS = ("perch_v2-bacpipe1.3.5", "birdnet-bacpipe1.3.5", "birdnet_v3_0-3.0.1")
NOMS = {
    "perch_v2-bacpipe1.3.5": "Perch 2.0",
    "birdnet-bacpipe1.3.5": "BirdNET 2.4",
    "birdnet_v3_0-3.0.1": "BirdNET 3.0.1",
}
JEUX = ("2023", "2026")
UTC_OFFSET_H = -3  # Guyane, pas d'heure d'été
GAP_DAYS = 7  # trou qui sépare deux campagnes d'un même site (qc.campaign_gap_days de Blanci)
# Tranches horaires (heure locale, début inclus) : les enregistreurs tournent de 05 h à 19 h 30.
TRANCHES = ((5, "05-08"), (8, "08-11"), (11, "11-14"), (14, "14-17"), (17, "17-20"))
SLOT_S = 5.0  # grille des positions tirées dans un enregistrement (celle des logits Perch)


def connect(db: Path | str) -> sqlite3.Connection:
    """La base en lecture seule, lignes nommées comme `kit.core.db.connect`."""
    con = sqlite3.connect(f"file:{Path(db).as_posix()}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    return con


def git_commit() -> str:
    out = subprocess.run(
        ["git", "-C", str(ROOT), "rev-parse", "HEAD"], capture_output=True, text=True
    )
    return out.stdout.strip()


def tranche_of(hours: pd.Series) -> pd.Series:
    """Tranche horaire d'une heure locale (0-23) ; avant 05 h : la première tranche."""
    starts = np.array([h for h, _ in TRANCHES])
    names = np.array([n for _, n in TRANCHES])
    idx = np.clip(np.searchsorted(starts, hours.to_numpy(), side="right") - 1, 0, None)
    return pd.Series(names[idx], index=hours.index)


def add_time(rec: pd.DataFrame) -> pd.DataFrame:
    """Ajoute `jour`, `mois`, `heure`, `tranche` (heure de Guyane) à partir de `start_utc`."""
    local = pd.to_datetime(rec["start_utc"], utc=True) + pd.Timedelta(hours=UTC_OFFSET_H)
    rec = rec.copy()
    rec["local"] = local.dt.tz_localize(None)
    rec["jour"] = local.dt.strftime("%Y-%m-%d")
    rec["mois"] = local.dt.strftime("%Y-%m")
    rec["heure"] = local.dt.hour
    rec["tranche"] = tranche_of(rec["heure"])
    return rec


def add_campaigns(rec: pd.DataFrame, gap_days: int = GAP_DAYS) -> pd.DataFrame:
    """Ajoute `campagne` et `point` (point d'écoute d'une campagne) à des enregistrements datés.

    Jeu 2023 : une pose d'un an par site, la campagne est le site (« Kaw 2023 »).
    Autres jeux : les jours enregistrés d'un site, triés, sont coupés à chaque trou de plus de
    `gap_days` jours ; chaque bloc est une campagne, nommée par son site et le mois de son premier
    jour (« Mataroni 2026-01 », « Mataroni 2026-05 »).
    `point` = campagne + numéro de série : un enregistreur revenu au même site à une autre
    période compte pour un autre point, parce que rien ne dit qu'il est au même emplacement.
    Colonnes attendues : `dataset`, `site`, `mic_id`, `jour`.
    """
    rec = rec.copy()
    campaign = pd.Series("", index=rec.index, dtype=object)
    for (dataset, site), part in rec.groupby(["dataset", "site"]):
        if str(dataset) == "2023":
            campaign.loc[part.index] = f"{site} 2023"
            continue
        days = pd.to_datetime(pd.Series(sorted(part["jour"].unique())))
        block = (days.diff().dt.days.fillna(0) > gap_days).cumsum().to_numpy()
        first = {b: days[block == b].min().strftime("%Y-%m") for b in np.unique(block)}
        name = {
            d.strftime("%Y-%m-%d"): f"{site} {first[b]}" for d, b in zip(days, block, strict=True)
        }
        campaign.loc[part.index] = part["jour"].map(name)
    rec["campagne"] = campaign
    rec["point"] = rec["campagne"] + "/" + rec["mic_id"].astype(str)
    return rec


def seed_of(graine: int, key: str) -> list[int]:
    """Graine propre à une clé (un enregistrement), indépendante de l'ordre de parcours."""
    return [int(graine), zlib.crc32(key.encode("utf-8"))]
