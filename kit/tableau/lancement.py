"""Ouverture du tableau de bord dans le navigateur : `kit <détecteur> tableau`, et la fin de
`kit <détecteur> pipeline` quand l'étape `visualisation` est demandée (lanceur 5_visualiser).

Même mécanique que le poste d'annotation (`kit … annotate`) : `python -m streamlit run` sur
`app.py`, le thème du poste en variables d'environnement (`annotation.style.theme_env` ; une
variable STREAMLIT_THEME_… déjà posée garde la main), le détecteur dans KIT_DETECTEUR, le
fichier de `--config` après `--`. Le processus attend que Streamlit s'arrête (Ctrl+C, ou la
fenêtre fermée), comme le poste. Le port suit la règle du poste (`core/ports.py`) : jamais celui
d'une autre page. N'importe pas Streamlit : la CLI reste légère.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path
from typing import Any

from kit.core import detecteurs, ports

APP_FILE = Path(__file__).with_name("app.py")
# Ce que Streamlit ajoute de lui-même, en anglais, et qui ne sert pas ici : la question sur
# l'adresse mail au premier lancement (elle bloquait la fenêtre), le bouton « Deploy » et les
# menus de développeur, la bulle « Help agents write better apps » (elle cachait des boutons ;
# Streamlit la lie à son message d'accueil dans la console, que nos lanceurs remplacent).
QUIET_ENV = {
    "STREAMLIT_SERVER_SHOW_EMAIL_PROMPT": "false",
    "STREAMLIT_CLIENT_TOOLBAR_MODE": "viewer",
    "STREAMLIT_LOGGER_HIDE_WELCOME_MESSAGE": "true",
}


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
    """Environnement du processus Streamlit : thème du poste, rien de Streamlit lui-même à
    l'écran (`QUIET_ENV`), le détecteur de la commande."""
    from kit.annotation.style import theme_env

    owner = {detecteurs.ENV_VAR: str(cfg["detecteur"]["dossier"])}
    return {**theme_env(), **QUIET_ENV, **(os.environ if base is None else base), **owner}


def open_dashboard(
    cfg: dict[str, Any], config_file: Path | str | None = None, port: int | None = None
) -> int:
    """Lance Streamlit et attend qu'il s'arrête ; rend son code de sortie. Port : `port`, ou
    8501 s'il est libre, sinon celui du tableau de ce projet, réservé tant que la page tourne ;
    un `port` déjà pris est refusé (message, code 1)."""
    owner = cfg["detecteur"]["dossier"]
    try:
        with ports.reserved(ports.candidates(owner, "tableau"), port) as chosen:
            name = detecteurs.detector_name(owner)
            print(f"Tableau des encodeurs de {name} : http://localhost:{chosen}", flush=True)
            return subprocess.call(command(config_file, chosen), env=environment(cfg))
    except ports.PortPris as error:
        print(f"Erreur : {error}", file=sys.stderr)
        return 1
