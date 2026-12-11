"""File d'écoute `reference` de Blanci : les 18 sons du jeu `reference`, chacun en entier.

Le jeu réunit, depuis le 11/12/2026, les 8 chants dirigés d'origine (dossier
`audio/R2_2024-02_fevrier/Trésor 20022024/`) et les 10 sons de faune-guyane.fr
(`audio/faune_guyane/`, `recuperer.py`), d'abord inventoriés comme jeu `faune_guyane`. Les
enregistrements déjà écoutés sont en fin de file. La file s'ouvre dans le poste :
`uv run kit blanci annotate`.

    uv run python scripts/faune_guyane/file_ecoute.py
"""

from __future__ import annotations

import os
import sqlite3

import pandas as pd

os.environ.setdefault("KIT_DETECTEUR", "blanci")  # kit lit le détecteur à l'import

from kit.annotation.selection import write_queue  # noqa: E402
from kit.core.config import config_path, load_config  # noqa: E402

NAME = "reference"


def main() -> None:
    cfg = load_config(detecteur="Blanci")
    con = sqlite3.connect(f"file:{config_path(cfg, 'db').as_posix()}?mode=ro", uri=True)
    rec = pd.read_sql_query(
        "SELECT r.recording_id, r.path, r.site, r.mic_id, r.start_utc, r.duration_s, "
        "EXISTS (SELECT 1 FROM spans s WHERE s.recording_id = r.recording_id) AS heard "
        "FROM recordings r WHERE r.dataset = ?",
        con,
        params=(NAME,),
    )
    if rec.empty:
        raise SystemExit(f"aucun enregistrement du jeu {NAME} en base : inventorier d'abord")
    from_site = rec["path"].str.startswith("audio/faune_guyane/")
    origin = from_site.map({True: "faune-guyane.fr", False: "chants dirigés"})
    queue = (
        rec.assign(
            offset_s=0.0,
            dur_s=rec["duration_s"].round(2),
            score=None,
            reason=NAME + "/" + rec["heard"].map({0: "a_ecouter", 1: "deja_ecoute"}),
            source=origin,
        )
        .sort_values(["heard", "source", "path"])
        .drop(columns=["duration_s", "heard"])
    )
    about = {
        "origine": "jeu reference : 8 chants dirigés d'origine et 10 sons de collègues pris "
        "sur faune-guyane.fr (accord des auteurs, 11/12/2026 ; scripts/faune_guyane/)",
        "contenu": "chaque son en entier (3,5 à 55 s), sans heure ; les 6 déjà écoutés en "
        "fin de file",
        "fiche des sons de faune-guyane.fr": "audio/faune_guyane/observations.csv",
    }
    print(write_queue(cfg, queue, NAME, about))


if __name__ == "__main__":
    main()
