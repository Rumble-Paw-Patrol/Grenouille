"""Prépare le détecteur Essai (A. blanci), premier essai réel de la chaîne de bout en bout
(DECISIONS n° 226) : un petit lot de vrais enregistrements annotés par Léonard, copiés des
disques du stage dans `detecteurs/Essai/audio/<jeu>/<site>/<micro>/`, et ses réponses du poste
réduites à ce lot dans `detecteurs/Essai/annotations_recues/`, que le clic 1 importe.

Tirage, rejouable (graine fixe) : parmi les enregistrements des jeux de terrain (`--jeux`, par
défaut ceux du rapport d'inventaire de Blanci, 2023 et 2026 ; ni les essais d'enregistreur de
2018 ni les chants dirigés de `reference`) dont Léonard a annoté au moins un extrait (son
fichier de réponses du poste, format `blanci-reponses-1`), `--positifs` qui ont au
moins un intervalle valable `blanci` ou `blanci_chorus` dans la dernière version d'un extrait, et
`--negatifs` sans aucun intervalle d'A. blanci (`blanci_uncertain` compris). Ceux qui n'ont que
du douteux sont laissés : l'essai doit avoir des positifs et des négatifs nets. Chaque groupe est
réparti entre les sites à tour de rôle, dans un ordre aléatoire au sein de chaque site, pour que
chaque site annoté soit représenté. Un enregistrement introuvable sur les disques branchés est
remplacé par le suivant de son site.

Limites : 60 + 60 enregistrements sont un essai de la chaîne, pas un jeu d'évaluation. Les
métriques du clic 2 y ont des intervalles de confiance larges, et les positifs viennent surtout
des sites où Léonard en a trouvé. La plupart des extraits annotés couvrent 30 s d'un
enregistrement de 2 min : le reste n'a pas été écouté.

Seul `detecteurs/Essai/` est écrit. La base réelle est ouverte en lecture seule (`mode=ro`) et
les disques ne sont que lus. Le lot et ses raisons vont dans `detecteurs/Essai/tirage_essai.csv`.

    uv run python scripts/essai/preparer_essai.py --dry-run
    uv run python scripts/essai/preparer_essai.py
"""

from __future__ import annotations

import argparse
import io
import json
import os
import shutil
import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd

os.environ.setdefault("KIT_DETECTEUR", "Blanci")  # détecteur du script (n° 228)
from kit.core.config import PROJECT_ROOT, config_path, load_config
from kit.core.locate import locate
from kit.service import ANSWERS_FORMAT

POSITIVE = {"blanci", "blanci_chorus"}  # chant net d'A. blanci
BLANCI = POSITIVE | {"blanci_uncertain"}  # tout ce qui en évoque un
DEST = PROJECT_ROOT / "detecteurs" / "Essai"


def _table(answers: dict, name: str) -> pd.DataFrame:
    return pd.read_csv(io.StringIO(answers[name]))


def classify(extracts: pd.DataFrame, intervals: pd.DataFrame) -> pd.DataFrame:
    """Une ligne par enregistrement annoté : `statut` positif, négatif ou douteux (dernière
    version de chaque extrait : `remplace_par` vide), nombre d'extraits, étiquettes vues."""
    last = extracts[extracts["remplace_par"].isna()]
    valid = intervals[intervals["valable"].astype(str).str.lower() == "true"]
    labels = valid.groupby("span_id")["label"].agg(lambda s: set(s))
    rows = []
    for rid, group in last.groupby("recording_id"):
        seen = set().union(*(labels.get(s, set()) for s in group["span_id"]))
        statut = (
            "positif" if seen & POSITIVE else "douteux" if seen & BLANCI else "negatif"
        )
        rows.append(
            {
                "recording_id": rid,
                "statut": statut,
                "n_extraits": len(group),
                "etiquettes": ",".join(sorted(seen)),
            }
        )
    return pd.DataFrame(rows)


def draw(pool: pd.DataFrame, n: int, rng: np.random.Generator, found) -> pd.DataFrame:
    """`n` enregistrements de `pool`, les sites à tour de rôle (ordre des sites et ordre au sein
    de chaque site aléatoires) ; `found(row)` donne le fichier sur disque ou None (sauté)."""
    queues = {
        site: list(rng.permutation(group.index.to_numpy()))
        for site, group in pool.groupby("site")
    }
    order = list(rng.permutation(sorted(queues)))
    chosen = []
    while len(chosen) < n and any(queues.values()):
        for site in order:
            while queues[site] and len(chosen) < n:
                row = pool.loc[queues[site].pop(0)]
                full = found(row)
                if full is not None:
                    chosen.append({**row.to_dict(), "source": str(full)})
                    break
    return pd.DataFrame(chosen)


def reduce_answers(answers: dict, rids: set[str]) -> dict:
    """Le fichier de réponses réduit aux enregistrements `rids` (même format)."""
    extracts = _table(answers, "extraits_annotes")
    intervals = _table(answers, "intervalles_annotes")
    again = _table(answers, "reannotations")
    kept = extracts[extracts["recording_id"].isin(rids)]
    return answers | {
        "extraits_annotes": kept.to_csv(index=False),
        "intervalles_annotes": intervals[intervals["span_id"].isin(kept["span_id"])].to_csv(
            index=False
        ),
        "reannotations": again[again["recording_id"].isin(rids)].to_csv(index=False),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--reponses",
        type=Path,
        default=PROJECT_ROOT / "detecteurs/Blanci/annotations/a_envoyer/Léonard_reponses.json",
    )
    parser.add_argument("--positifs", type=int, default=60)
    parser.add_argument("--negatifs", type=int, default=60)
    parser.add_argument("--graine", type=int, default=20261207)
    parser.add_argument("--jeux", nargs="+", help="défaut : inventaire.datasets de Blanci")
    parser.add_argument("--dry-run", action="store_true", help="tirer et compter, rien copier")
    args = parser.parse_args()

    answers = json.loads(args.reponses.read_text(encoding="utf-8-sig"))
    if answers.get("format") != ANSWERS_FORMAT:
        raise SystemExit(f"{args.reponses} : pas un fichier de réponses du poste")
    status = classify(_table(answers, "extraits_annotes"), _table(answers, "intervalles_annotes"))

    cfg = load_config(detecteur="Blanci")  # base réelle, racine audio et dossiers renommés
    db = config_path(cfg, "db")
    con = sqlite3.connect(f"file:{db.as_posix()}?mode=ro", uri=True)
    recordings = pd.read_sql_query(
        "SELECT recording_id, path, dataset, site, mic_id, start_utc, duration_s, qc_flags "
        "FROM recordings",
        con,
    )
    con.close()
    datasets = [str(d) for d in (args.jeux or cfg["inventaire"]["datasets"])]
    pool = status.merge(recordings, on="recording_id", how="inner")
    pool = pool[pool["dataset"].astype(str).isin(datasets)]
    print(f"réponses : {args.reponses.name}, {len(status)} enregistrements annotés")
    print(f"  {status['statut'].value_counts().to_dict()} ; {len(pool)} dans la base {db}, "
          f"jeux {', '.join(datasets)}")  # fmt: skip

    raw, renamed = config_path(cfg, "raw"), cfg["audio"].get("renamed")

    def found(row) -> Path | None:
        return locate(str(row["path"]), raw, [], renamed)

    rng = np.random.default_rng(args.graine)
    lot = pd.concat(
        [
            draw(pool[pool["statut"] == "positif"], args.positifs, rng, found),
            draw(pool[pool["statut"] == "negatif"], args.negatifs, rng, found),
        ],
        ignore_index=True,
    )
    lot["copie"] = [
        f"audio/{r.dataset}/{r.site}/{r.mic_id}/{Path(r.source).name}" for r in lot.itertuples()
    ]
    size = sum(Path(s).stat().st_size for s in lot["source"]) / 1e9
    counts = lot["statut"].value_counts().to_dict()
    print(f"lot : {len(lot)} enregistrements ({counts}), {size:.2f} Go")
    print("  par site :", lot.groupby(["site", "statut"]).size().unstack(fill_value=0).to_dict())
    if args.dry_run:
        return

    for row in lot.itertuples():
        target = DEST / row.copie
        if target.is_file() and target.stat().st_size == Path(row.source).stat().st_size:
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(row.source, target)  # le disque n'est que lu
    received = DEST / "annotations_recues"
    received.mkdir(parents=True, exist_ok=True)
    reduced = reduce_answers(answers, set(lot["recording_id"]))
    out = received / args.reponses.name
    out.write_text(json.dumps(reduced, ensure_ascii=False, indent=1), encoding="utf-8")
    columns = ["recording_id", "statut", "n_extraits", "etiquettes", "dataset", "site", "mic_id",
               "start_utc", "duration_s", "qc_flags", "path", "copie"]  # fmt: skip
    lot[columns].sort_values(["statut", "site", "start_utc"]).to_csv(
        DEST / "tirage_essai.csv", index=False
    )
    n_extracts = len(_table(reduced, "extraits_annotes"))
    print(f"copiés sous {DEST / 'audio'} ; réponses réduites : {out} ({n_extracts} extraits)")
    # Fichiers d'un tirage précédent (autres réglages) : signalés, jamais effacés ici.
    copies = {(DEST / c).resolve() for c in lot["copie"]}
    stale = [p for p in (DEST / "audio").rglob("*.wav") if p.resolve() not in copies]
    if stale:
        print(f"{len(stale)} fichiers de audio/ hors de ce tirage (à retirer à la main) :")
        for path in stale:
            print(f"  {path.relative_to(DEST)}")


if __name__ == "__main__":
    main()
