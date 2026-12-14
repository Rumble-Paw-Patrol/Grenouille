"""File d'écoute `reference` de Blanci : tous les sons du jeu `reference`, chacun en entier.

Le jeu réunit ce qui n'appartient pas à une campagne de pose, rangé sous `audio/reference/`
(`ranger.py`, 14/12/2026) : les chants dirigés (`chants_diriges/`), les TEST-BLANCI de 2018
(`tests_2018/`) et les sons de collègues pris sur faune-guyane.fr (`faune_guyane/`,
`scripts/faune_guyane/recuperer.py`). Les enregistrements déjà écoutés sont en fin de file. La
file s'ouvre dans le poste : `uv run kit blanci annotate`.

    uv run python scripts/reference/file_ecoute.py
"""

from __future__ import annotations

import os
import sqlite3

import pandas as pd

os.environ.setdefault("KIT_DETECTEUR", "blanci")  # kit lit le détecteur à l'import

from kit.annotation.selection import write_queue  # noqa: E402
from kit.core.config import config_path, load_config  # noqa: E402

NAME = "reference"
ORIGINS = {
    "chants_diriges": "chants dirigés",
    "tests_2018": "tests 2018 (BV)",
    "faune_guyane": "faune-guyane.fr",
}
# Mêmes échantillons, à l'octet près, que « Anomaloglossus blanci_Trésor 2021.WAV », déjà annoté :
# l'annoter aussi compterait deux fois le même chant.
DUPLICATES = ("audio/reference/chants_diriges/Anomaloglossus blanci_20210203_161722.WAV",)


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
    rec = rec[~rec["path"].isin(DUPLICATES)]
    origin = rec["path"].str.split("/").str[2].map(ORIGINS).fillna("autre")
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
    counts = ", ".join(f"{n} {name}" for name, n in origin.value_counts().items())
    about = {
        "origine": f"jeu reference, hors campagnes de pose : {counts}",
        "contenu": f"chaque son en entier ; {int(rec['heard'].sum())} déjà écoutés en fin de file",
        "écarté": "chants_diriges/Anomaloglossus blanci_20210203_161722.WAV : même son que "
        "« Anomaloglossus blanci_Trésor 2021.WAV », déjà annoté",
        "fiche des sons de faune-guyane.fr": "audio/reference/faune_guyane/observations.csv",
    }
    print(write_queue(cfg, queue, NAME, about))


if __name__ == "__main__":
    main()
