"""Rassemble sous `audio/reference/` tout ce qui n'appartient pas à une campagne de pose, et
verse ces enregistrements dans le jeu `reference` (demande de Léonard du 14/12/2026).

    audio/reference/chants_diriges/   les chants dirigés et les sons rangés avec eux
    audio/reference/tests_2018/       les TEST-BLANCI de 2018 (BV), jusque-là jeu `2018`
    audio/reference/faune_guyane/     les sons de collègues pris sur faune-guyane.fr

Les fichiers sont déplacés (renommés sur le même disque), jamais recopiés ni supprimés ; chaque
déplacement est noté dans `audio/reference/deplacements.csv`. En base, seuls le chemin et le jeu
changent (l'identifiant est le nom du fichier : annotations et embeddings restent attachés) ; les
partitions des stocks d'embeddings, rangées par jeu, suivent. Sans `--appliquer`, rien n'est
écrit. Passé une fois le 14/12/2026 ; relancé, il ne trouve plus rien à déplacer.

    uv run python scripts/reference/ranger.py [--appliquer]
"""

from __future__ import annotations

import argparse
import csv
import filecmp
import os
import sqlite3
from datetime import date
from pathlib import Path

os.environ.setdefault("KIT_DETECTEUR", "blanci")  # kit lit le détecteur à l'import

from kit.core.config import config_path, load_config  # noqa: E402
from kit.core.db import connect  # noqa: E402
from kit.inputs.ingest import filename_tz  # noqa: E402
from kit.inputs.qc import apply_annotation_flags, apply_metadata_flags  # noqa: E402

TRESOR = "audio/R2_2024-02_fevrier/Trésor 20022024"
DIRECTED = f"{TRESOR}/chants AB enregistrements dirigés"
SM4 = f"{TRESOR}/Enregistrements SM4"
# Copie renommée d'un fichier de campagne (SMA13417_20231205_073000.wav) : reste où elle est.
CAMPAIGN_COPY = "Anomaloglossus blanci_Trésor_déc2023.wav"
REFERENCE = "audio/reference"
OTHER_STOCKS = (Path("F:/data/embeddings"),)  # stocks hors de paths.embeddings


def plan_moves(raw: Path) -> list[tuple[str, str]]:
    """(ancien chemin, nouveau chemin), relatifs à la racine audio."""
    moves: list[tuple[str, str]] = []
    taken: dict[str, Path] = {}

    def add(path: Path, folder: str) -> None:
        target = f"{REFERENCE}/{folder}/{path.name}"
        if target in taken and filecmp.cmp(path, taken[target], shallow=False):
            target = f"{REFERENCE}/{folder}/doublons/{path.name}"  # même octets : mis à part
        if target in taken or (raw / target).exists():
            raise SystemExit(f"deux fichiers visent {target} : rien n'est déplacé")
        taken[target] = path
        moves.append((path.relative_to(raw).as_posix(), target))

    for path in sorted((raw / SM4).rglob("TEST-BLANCI_*")):
        add(path, "tests_2018")
    # Le dossier des chants dirigés d'abord : la base pointe sur ses fichiers, ceux de la racine
    # de Trésor qui en sont des copies vont dans `doublons/`.
    for folder in (raw / DIRECTED, raw / TRESOR):
        if folder.is_dir():
            for path in sorted(folder.iterdir()):
                if path.is_file() and path.name != CAMPAIGN_COPY:
                    add(path, "chants_diriges")
    faune = raw / "audio" / "faune_guyane"
    for path in sorted(faune.rglob("*")) if faune.is_dir() else []:
        if path.is_file():
            target = f"{REFERENCE}/faune_guyane/{path.relative_to(faune).as_posix()}"
            moves.append((path.relative_to(raw).as_posix(), target))
    return moves


def move_partitions(stocks: list[Path], apply: bool) -> int:
    """Partitions `<stock>/2018/<site>/<mois>.parquet` → `<stock>/reference/<site>/`."""
    n = 0
    for root in stocks:
        for path in sorted(root.glob("*/2018/*/*.parquet")) if root.is_dir() else []:
            encoder, _, site, name = path.relative_to(root).parts
            target = root / encoder / "reference" / site / name
            if target.exists():
                raise SystemExit(f"partition déjà là : {target}")
            print(f"  stock {path} → {target}")
            n += 1
            if apply:
                target.parent.mkdir(parents=True, exist_ok=True)
                path.rename(target)
    return n


def flags(con: sqlite3.Connection) -> dict[str, str | None]:
    return dict(con.execute("SELECT recording_id, qc_flags FROM recordings").fetchall())


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--appliquer", action="store_true", help="sans elle, montre seulement")
    apply = parser.parse_args().appliquer
    cfg = load_config(detecteur="Blanci")
    raw = config_path(cfg, "raw")
    moves = plan_moves(raw)
    con = connect(config_path(cfg, "db"))
    known = {row[0] for row in con.execute("SELECT path FROM recordings")}
    print(f"{len(moves)} fichiers à déplacer, dont {sum(a in known for a, _ in moves)} en base")
    for old, new in moves:
        print(f"  {old} → {new}" + ("" if old in known else "  (pas en base)"))
    stocks = [config_path(cfg, "embeddings"), *OTHER_STOCKS]
    if not apply:
        print(f"{move_partitions(stocks, apply=False)} partitions à déplacer")
        return
    if not moves:
        return
    backup = config_path(cfg, "db").with_name(
        f"blanci_avant_rangement_reference_{date.today():%Y%m%d}.sqlite"
    )
    if not backup.exists():
        with sqlite3.connect(backup) as copy:
            con.backup(copy)
    before = flags(con)
    log = raw / REFERENCE / "deplacements.csv"
    log.parent.mkdir(parents=True, exist_ok=True)
    new_log = not log.exists()
    with log.open("a", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        if new_log:
            writer.writerow(["ancien", "nouveau"])
        for old, new in moves:
            (raw / new).parent.mkdir(parents=True, exist_ok=True)
            (raw / old).rename(raw / new)
            writer.writerow([old, new])
            f.flush()
            con.execute(
                "UPDATE recordings SET path = ?, dataset = 'reference' WHERE path = ?", (new, old)
            )
            con.commit()
    print(f"{move_partitions(stocks, apply=True)} partitions déplacées")
    for folder in (raw / DIRECTED, raw / SM4, raw / "audio" / "faune_guyane"):
        for path in [*sorted(folder.rglob("*"), reverse=True), folder]:
            if path.is_dir() and not any(path.iterdir()):
                path.rmdir()  # seulement les dossiers vidés
    apply_metadata_flags(
        con, cfg["qc"], cfg["recorder"]["filename_utc_offset_h"], filename_tz(cfg["recorder"])
    )
    apply_annotation_flags(con)
    after = flags(con)
    changed = {rid for rid in after if (before.get(rid) or "{}") != (after[rid] or "{}")}
    print(f"drapeaux modifiés : {len(changed)} enregistrements")
    for rid in sorted(changed)[:20]:
        print(f"  {rid} : {before.get(rid)} → {after[rid]}")


if __name__ == "__main__":
    main()
