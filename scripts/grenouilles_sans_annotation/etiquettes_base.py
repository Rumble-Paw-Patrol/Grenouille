"""La base de Blanci nomme-t-elle ces espèces, ou un « congénère » sans le nommer ? Lecture seule.

    uv run --no-sync python scripts/grenouilles_sans_annotation/etiquettes_base.py \
        --base C:/Users/<vous>/base_blanci/blanci.sqlite

Points d'écoute de test de la partition et lot `test_v1` écartés : ils ne se lisent pas. Dernière
version de chaque écoute : un extrait recouvert par une écoute plus récente ne compte pas, et une
fenêtre ne garde que sa dernière étiquette. Deux tables sont lues : `spans` (extraits, avec leurs
intervalles) et `labels` (anciennes étiquettes de fenêtre). Résultat (identifiants, commentaires)
dans rapports/, jamais versionné : il situe des enregistrements réels.
"""

from __future__ import annotations

import argparse
import json
import re
import sqlite3
from pathlib import Path

import pandas as pd

RACINE = Path(__file__).resolve().parents[2]
SORTIE = RACINE / "rapports" / "swarm-janvier" / "grenouilles-sans-son"
PARTITION = RACINE / "detecteurs" / "Blanci" / "annotations" / "plan" / "partition_v1.csv"
ESPECES = re.compile(r"surinam|degranv|dewynt|esp[eé]deus|anomaloglossus (?!blanci)|baeobatr"
                     r"|stepheni|pristimantis", re.I)  # fmt: skip
VAGUE = re.compile(r"cong[eé]n", re.I)


def derniers(extraits: pd.DataFrame) -> pd.DataFrame:
    """Extraits que ne recouvre aucune écoute plus récente du même enregistrement (date, puis
    numéro), la règle de `kit.inputs.dataset.current_intervals`."""
    garder = []
    for _, g in extraits.groupby("recording_id", sort=False):
        g = g.sort_values(["created_at", "span_id"])
        for i in range(len(g)):
            a, suite = g.iloc[i], g.iloc[i + 1 :]
            if not ((suite["start_s"] <= a["start_s"] + 1e-6)
                    & (suite["end_s"] >= a["end_s"] - 1e-6)).any():  # fmt: skip
                garder.append(a["span_id"])
    return extraits[extraits["span_id"].isin(garder)]


def hors_test(extraits: pd.DataFrame, partition: pd.DataFrame) -> pd.DataFrame:
    """Sans le lot test_v1 ni les enregistrements des micros d'un point de test."""
    test = {
        (str(r.dataset), r.site, m)
        for r in partition.itertuples()
        if r.niveau != "entrainement"
        for m in str(r.micros).split()
    }
    cle = list(zip(extraits["dataset"].astype(str), extraits["site"], extraits["mic_id"],
                   strict=True))  # fmt: skip
    lot = extraits["conditions"].fillna("").str.contains("test_v1")
    return extraits[~lot & ~pd.Series([c in test for c in cle], index=extraits.index)]


def lire(base: Path) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(extraits, étiquettes de fenêtre). `etiquette` : tout ce qui y nomme un son, soit la
    classe, l'étiquette hors cible et les étiquettes et commentaires des intervalles."""
    con = sqlite3.connect(f"file:{base.as_posix()}?mode=ro", uri=True)
    try:
        extraits = pd.read_sql_query(
            "SELECT s.span_id, s.recording_id, s.start_s, s.end_s, s.species, s.conditions, "
            "s.created_at, r.dataset, r.site, r.mic_id, "
            "COALESCE(s.other_label, '') || ' ' || COALESCE(s.classes, '') || ' ' || COALESCE("
            "(SELECT group_concat(i.label || ' ' || COALESCE(i.comment, ''), ' ') "
            "FROM intervals i WHERE i.span_id = s.span_id), '') AS etiquette "
            "FROM spans s JOIN recordings r USING (recording_id)", con)  # fmt: skip
        fenetres = pd.read_sql_query(
            "SELECT l.label_id, l.window_id, w.recording_id, w.offset_s AS start_s, "
            "w.offset_s + w.dur_s AS end_s, l.species, l.conditions, l.created_at, r.dataset, "
            "r.site, r.mic_id, l.label AS etiquette FROM labels l "
            "JOIN windows w USING (window_id) JOIN recordings r USING (recording_id)",
            con)  # fmt: skip
    finally:
        con.close()
    return extraits, fenetres


def dernieres_fenetres(fenetres: pd.DataFrame) -> pd.DataFrame:
    """La dernière étiquette de chaque fenêtre (date, puis numéro)."""
    return fenetres.sort_values(["created_at", "label_id"]).drop_duplicates(
        "window_id", keep="last"
    )


def commentaire(conditions: str | None) -> str:
    try:
        return str(json.loads(conditions or "{}").get("comment") or "")
    except (json.JSONDecodeError, AttributeError):
        return str(conditions or "")


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--base", type=Path, required=True)
    p.add_argument("--sortie", type=Path, default=SORTIE)
    a = p.parse_args(argv)
    partition = pd.read_csv(PARTITION)
    extraits, fenetres = (hors_test(t, partition) for t in lire(a.base))
    extraits, fenetres = derniers(extraits), dernieres_fenetres(fenetres)
    d = pd.concat([extraits.assign(table="spans"), fenetres.assign(table="labels")],
                  ignore_index=True)  # fmt: skip
    d = d.assign(commentaire=d["conditions"].map(commentaire))
    texte = d["species"].fillna("") + " | " + d["etiquette"] + " | " + d["commentaire"]
    nommes, vagues = d[texte.str.contains(ESPECES)], d[texte.str.contains(VAGUE)]
    print(f"{len(extraits)} extraits et {len(fenetres)} anciennes étiquettes de fenêtre lus "
          "(dernière version, hors test)")  # fmt: skip
    print(f"{len(nommes)} nomment une de ces espèces ou un autre Anomaloglossus ou Pristimantis")
    print(f"{len(vagues)} parlent d'un « congénère » sans le nommer, sur "
          f"{vagues['recording_id'].nunique()} enregistrements et "
          f"{vagues['mic_id'].nunique()} micros")  # fmt: skip
    a.sortie.mkdir(parents=True, exist_ok=True)
    trouves = d[d.index.isin(nommes.index.union(vagues.index))]
    trouves.drop(columns="conditions").to_csv(a.sortie / "congeneres_base_blanci.csv", index=False)


if __name__ == "__main__":
    main()
