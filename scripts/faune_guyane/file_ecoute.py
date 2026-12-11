"""File d'écoute `faune_guyane` de Blanci : les 10 sons de faune-guyane.fr, chacun en entier.

À lancer après `recuperer.py` et l'inventaire du jeu `faune_guyane` (voir sa docstring). La file
s'ouvre dans le poste : `uv run kit blanci annotate`.

    uv run python scripts/faune_guyane/file_ecoute.py
"""

from __future__ import annotations

import os
import sqlite3

import pandas as pd

os.environ.setdefault("KIT_DETECTEUR", "blanci")  # kit lit le détecteur à l'import

from kit.annotation.selection import write_queue  # noqa: E402
from kit.core.config import config_path, load_config  # noqa: E402

NAME = "faune_guyane"


def main() -> None:
    cfg = load_config(detecteur="Blanci")
    con = sqlite3.connect(f"file:{config_path(cfg, 'db').as_posix()}?mode=ro", uri=True)
    rec = pd.read_sql_query(
        "SELECT recording_id, path, site, mic_id, start_utc, duration_s FROM recordings "
        "WHERE dataset = ? ORDER BY site, path",
        con,
        params=(NAME,),
    )
    if rec.empty:
        raise SystemExit(f"aucun enregistrement du jeu {NAME} en base : inventorier d'abord")
    queue = rec.assign(
        offset_s=0.0,
        dur_s=rec["duration_s"].round(2),
        score=None,
        reason=NAME + "/" + rec["site"],
        source="faune-guyane.fr",
    ).drop(columns="duration_s")
    about = {
        "origine": "sons d'A. blanci déposés par des collègues sur faune-guyane.fr, accord des "
        "auteurs (11/12/2026) ; scripts/faune_guyane/recuperer.py",
        "contenu": "chaque son en entier (3,5 à 55 s), MP3 convertis en WAV, sans heure",
        "fiche des observations": "audio/faune_guyane/observations.csv (auteur, date, lieu)",
    }
    print(write_queue(cfg, queue, NAME, about))


if __name__ == "__main__":
    main()
