"""Refaire l'inventaire d'un projet : `python -m kit.application.refaire <dossier>`.

L'étape `inventaire` de la chaîne (`kit <projet> pipeline inventaire`), qui relit en plus les
fichiers déjà inventoriés (`run_pipeline(reingest=True)`, l'équivalent de `kit <projet> ingest
--dataset <jeu> --force` pour tous les jeux). Lancé par le bouton « Refaire l'inventaire » de la
page Données et contrôles, dans le même gardien que les autres calculs (`calculs.start`).
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

from kit.core import detecteurs


def command(detector: str | Path) -> list[str]:
    """La commande que lance la page."""
    return [sys.executable, "-m", __name__, str(detector)]


def main(argv: list[str] | None = None) -> int:
    """Rend le code de sortie de la chaîne : 0 si l'étape a réussi, 1 sinon, 2 sans dossier."""
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 1:
        print("usage : python -m kit.application.refaire <dossier du projet>", file=sys.stderr)
        return 2
    for stream in (sys.stdout, sys.stderr):  # sortie lue par la page, en UTF-8
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    folder = detecteurs.detector_dir(argv[0])
    # Avant l'import de la chaîne : les cibles du projet sont lues à l'import des étiquettes.
    os.environ[detecteurs.ENV_VAR] = str(folder)
    from kit.core.config import deferred_faults, load_config
    from kit.pipeline import run_pipeline

    try:
        cfg = load_config(None, folder)
        if faults := deferred_faults(cfg):  # comme `cli.main` : dit avant de commencer
            raise ValueError(" ; ".join(faults))
        return run_pipeline(cfg, ["inventaire"], reingest=True)
    except ValueError as error:  # réglage illisible : dit, sans trace
        print(f"ÉCHEC : {error}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
