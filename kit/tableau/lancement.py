"""Ouverture du tableau de bord dans le navigateur : `kit <détecteur> tableau`, et la fin de
`kit <détecteur> pipeline` quand l'étape `visualisation` est demandée (lanceur 5_visualiser).

Même mécanique que le poste d'annotation (`kit … annotate`) : `python -m streamlit run` sur
`app.py`, le thème du poste en variables d'environnement (`annotation.style.theme_env` ; une
variable STREAMLIT_THEME_… déjà posée garde la main), le détecteur dans KIT_DETECTEUR, le
fichier de `--config` après `--`. Le processus attend que Streamlit s'arrête (Ctrl+C, ou la
fenêtre fermée), comme le poste. N'importe pas Streamlit : la CLI reste légère.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path
from typing import Any

from kit.core import detecteurs

APP_FILE = Path(__file__).with_name("app.py")


def command(config_file: Path | str | None = None, port: int | None = None) -> list[str]:
    """La ligne de commande Streamlit du tableau de bord."""
    argv = [sys.executable, "-m", "streamlit", "run", str(APP_FILE)]
    if port is not None:
        argv += ["--server.port", str(port)]
    argv.append("--")
    if config_file:
        argv += ["--config", str(Path(config_file).resolve())]
    return argv


def environment(cfg: dict[str, Any], base: dict[str, str] | None = None) -> dict[str, str]:
    """Environnement du processus Streamlit : thème du poste, pas de question sur l'adresse mail
    au premier lancement (elle bloquait la fenêtre), le détecteur de la commande."""
    from kit.annotation.style import theme_env

    quiet = {"STREAMLIT_SERVER_SHOW_EMAIL_PROMPT": "false"}
    owner = {detecteurs.ENV_VAR: str(cfg["detecteur"]["dossier"])}
    return {**theme_env(), **quiet, **(os.environ if base is None else base), **owner}


def open_dashboard(
    cfg: dict[str, Any], config_file: Path | str | None = None, port: int | None = None
) -> int:
    """Lance Streamlit et attend qu'il s'arrête ; rend son code de sortie."""
    return subprocess.call(command(config_file, port), env=environment(cfg))
