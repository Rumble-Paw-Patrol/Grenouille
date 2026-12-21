"""Tire au hasard des extraits déjà annotés, à faire vérifier par un encadrant.

Parmi les extraits écoutés dans le poste (à leur dernière version), tire `--n` extraits sans
remise. Sont exclus : les extraits réécoutés (voir `reannotations.csv` dans le projet de Blanci),
les extraits des tirages déjà envoyés (`--exclure`) et, par défaut, les extraits de contrôle
rapide (`flag`). Écrit une file d'écoute dans `paths.queues/<nom>/` ; elle devient un paquet
avec `kit <détecteur> paquet <nom> --file <nom>`.

Détecteur : `--detecteur` (nom ou chemin), sinon `KIT_DETECTEUR`, sinon Blanci. Défauts de
Blanci : files du plan (`--source plan`), annotateur Léonard. Pour un autre détecteur (F50 de
l'audit de portabilité) : toutes les sources écoutées sauf `flag` (files random, audit,
similarity…) et tous les annotateurs, chacun ses versions ; `--annotateur` et `--source`
restreignent.

Lecture seule de la base.

    uv run python scripts/verification/tirage_verification.py verif_1 --n 50 --seed 1
    uv run python scripts/verification/tirage_verification.py verif_2 --n 50 --exclure verif_1
    uv run python scripts/verification/tirage_verification.py verif_1 --n 30 --detecteur Kwata
"""

from __future__ import annotations

import argparse
import os
import sqlite3
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))
BLANCI_NAMES = ("Léonard", "L")  # annotateur par défaut de Blanci


def arguments(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("nom", help="nom de la file écrite dans paths.queues")
    parser.add_argument("--n", type=int, required=True, help="nombre d'extraits à tirer")
    parser.add_argument("--seed", type=int, default=0, help="graine du tirage (défaut 0)")
    parser.add_argument(
        "--detecteur", help="détecteur (nom ou chemin) ; défaut : KIT_DETECTEUR, sinon Blanci"
    )
    parser.add_argument(
        "--annotateur", nargs="+",
        help="défaut : Léonard, L pour Blanci, tous les annotateurs sinon",
    )  # fmt: skip
    parser.add_argument(
        "--source", nargs="+",
        help="défaut : plan pour Blanci, toutes les sources écoutées sauf flag sinon",
    )  # fmt: skip
    parser.add_argument("--exclure", nargs="*", default=[], help="files déjà envoyées (noms)")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    args = arguments(argv)
    from kit.core import detecteurs

    choisi = args.detecteur or os.environ.get(detecteurs.ENV_VAR) or "Blanci"
    try:
        dossier = detecteurs.detector_dir(choisi)
    except detecteurs.DetecteurInconnu as erreur:
        raise SystemExit(str(erreur)) from erreur
    os.environ[detecteurs.ENV_VAR] = str(dossier)  # avant les modules du poste
    from kit.annotation.selection import queue_dir, write_queue
    from kit.annotation.verification import DEFAULT_SOURCES, read_sent, verification_sample
    from kit.core.config import config_path, load_config

    cfg = load_config(None, dossier)
    blanci = cfg["detecteur"]["nom"] == "Blanci"
    annotateurs = args.annotateur or (list(BLANCI_NAMES) if blanci else None)
    sources = args.source or (list(DEFAULT_SOURCES) if blanci else None)
    queues = queue_dir(cfg)
    if (queues / args.nom).exists():
        raise SystemExit(f"la file existe déjà : {queues / args.nom} (autre nom ou la supprimer)")
    previous = read_sent([queues / name / "candidats.csv" for name in args.exclure])

    db = Path(config_path(cfg, "db")).as_posix()
    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    try:
        sample, info = verification_sample(
            con, annotateurs, args.n, args.seed, sources, previous
        )
    finally:
        con.close()
    if sample.empty:
        raise SystemExit(f"aucun extrait tirable ({info})")
    about = {
        "origine": "scripts/verification/tirage_verification.py",
        "annotateur": ", ".join(annotateurs) if annotateurs else "tous",
        "graine": args.seed,
        "sources": ", ".join(sources) if sources else "toutes sauf flag",
        "déjà envoyés (exclus)": ", ".join(args.exclure),
        **{k.replace("_", " "): v for k, v in info.items()},
    }
    path = write_queue(cfg, sample, args.nom, about)
    print(f"{info['tires']} extraits tirés sur {info['tirables']} tirables : {path}")
    n_old, n_sent = info["versions_remplacees_exclues"], info["deja_envoyes_exclus"]
    print(f"  écartés : {n_old} versions remplacées, {n_sent} déjà envoyés")
    appel = detecteurs.cli_name(dossier)
    print(f"Paquet : uv run kit {appel} paquet {args.nom} --file {args.nom}")
    if info["tires"] < args.n:
        print(f"  Attention : {info['tires']} extraits seulement sur {args.n} demandés.")


if __name__ == "__main__":
    main()
