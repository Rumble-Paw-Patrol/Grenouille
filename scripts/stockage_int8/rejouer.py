"""Rejoue toute l'étude du stockage réduit des embeddings, en une commande :

    uv run python scripts/stockage_int8/rejouer.py --travail <dossier temporaire>

Pour chaque encodeur : `extraire.py` (une lecture du stock, lecture seule), puis `mesurer.py`
(fidélité, têtes), puis `resumer.py` (tableaux du rapport, tirés des fichiers de résultats).
Le disque des stocks (étiquette BLANCI_2025-26) doit être branché ; sa lettre se donne par
`--disque` (F par défaut). Les résultats vont dans `scripts/stockage_int8/resultats/`.
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ENCODERS = {  # encodeur -> stock, relatif à la racine du disque
    "perch_v2-bacpipe1.3.5": "data/embeddings",
    "birdnet_v3_0-3.0.1": "data/embeddings_pc",
}


def run(*args: str) -> None:
    print("→", " ".join(args), flush=True)
    env = os.environ | {"PYTHONIOENCODING": "utf-8", "KIT_DETECTEUR": "Blanci"}
    subprocess.run([sys.executable, *args], check=True, env=env)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--travail", required=True, type=Path, help="fichiers de travail (gros)")
    ap.add_argument("--disque", default="F", help="lettre du disque BLANCI_2025-26")
    ap.add_argument("--sans-extraction", action="store_true", help="reprend l'étape 2")
    args = ap.parse_args()
    results = HERE / "resultats"
    for encoder, stock in ENCODERS.items():
        if not args.sans_extraction:
            run(
                str(HERE / "extraire.py"),
                "--encodeur", encoder,
                "--stock", f"{args.disque}:/{stock}",
                "--sortie", str(args.travail / encoder),
            )  # fmt: skip
        run(
            str(HERE / "mesurer.py"),
            "--encodeur", encoder,
            "--travail", str(args.travail),
            "--resultats", str(results),
            "--verifier",
        )  # fmt: skip
    run(str(HERE / "resumer.py"), "--resultats", str(results))


if __name__ == "__main__":
    main()
