"""Superviseur de l'application : `python -m kit.application [--port N] [--projet NOM]`.

Lance le serveur Streamlit de l'application (`app.py`) sur le dernier projet ouvert
(`projets.last_project`, ou `--projet`), sans projet s'il n'y en a pas (la page Projets seule),
et le relance sur le même port quand il sort avec `projets.RESTART_CODE` (changement de
projet) : l'onglet du navigateur se reconnecte seul. Le navigateur ne s'ouvre qu'au premier
lancement. Toute autre sortie (Ctrl+C, fenêtre fermée, plantage) arrête le superviseur avec le
code du serveur.

Le projet est passé au serveur par `KIT_DETECTEUR`, avant tout import, comme le fait
`kit <détecteur> annotate` pour le poste : les cibles sont lues à l'import.
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path

from kit.application import projets
from kit.core import detecteurs, ports
from kit.core.ports import free_port, poste_port  # noqa: F401 (`pages._open_poste`)

APP_FILE = Path(__file__).with_name("app.py")
FIRST_PORT = ports.APPLICATION_PORT


def server_command(port: int, open_browser: bool) -> list[str]:
    """`python -m streamlit run app.py` sur `port` ; `--server.headless true` (pas de nouvel
    onglet) aux relances."""
    return [
        sys.executable, "-m", "streamlit", "run", str(APP_FILE),
        "--server.port", str(port),
        # Cette machine seulement : l'application lance des calculs et écrit des réglages.
        "--server.address", "localhost",
        "--server.headless", "false" if open_browser else "true",
    ]  # fmt: skip


def server_env(project: str | None) -> dict[str, str]:
    """Environnement du serveur : thème du poste (`style.theme_env` ; une variable
    STREAMLIT_THEME_… déjà posée garde la main), rien de Streamlit lui-même à l'écran
    (`lancement.QUIET_ENV`), la marque du superviseur, et `KIT_DETECTEUR` posée sur le dossier
    du projet, ou retirée sans projet."""
    from kit.annotation.style import theme_env
    from kit.tableau.lancement import QUIET_ENV

    env = {**theme_env(), **QUIET_ENV, **os.environ}
    env[projets.SUPERVISOR_ENV] = "1"
    env.pop(detecteurs.ENV_VAR, None)
    if project:
        env[detecteurs.ENV_VAR] = str(detecteurs.detector_dir(detecteurs.DETECTORS_DIR / project))
    return env


def supervise(
    project: str | None,
    port: int,
    open_browser: bool = True,
    run: Callable[[list[str], dict[str, str]], int] | None = None,
) -> int:
    """Lance le serveur, le relance tant qu'il sort avec `RESTART_CODE` (projet relu dans les
    préférences à chaque relance), et rend le code de sa dernière sortie. `run` (arguments,
    environnement → code) est remplaçable dans les tests."""
    run = run or (lambda argv, env: subprocess.call(argv, env=env))
    first = True
    while True:
        code = run(server_command(port, open_browser and first), server_env(project))
        first = False
        if code != projets.RESTART_CODE:
            return code
        project = projets.last_project()


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        prog="python -m kit.application",
        description="Application Streamlit des détecteurs (prototype, DECISIONS n° 225).",
    )
    parser.add_argument(
        "--projet", help="projet à ouvrir, nom ou dossier (défaut : le dernier ouvert)"
    )
    parser.add_argument(
        "--port", type=int, help=f"port (défaut : le premier libre dès {FIRST_PORT})"
    )
    parser.add_argument("--sans-navigateur", action="store_true",
                        help="ne pas ouvrir d'onglet au lancement")  # fmt: skip
    args = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):  # console Windows en cp1252
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    project = projets.last_project()
    if args.projet:
        try:
            folder = detecteurs.detector_dir(args.projet)
        except detecteurs.DetecteurInconnu as error:
            raise SystemExit(f"Erreur : {error}") from error
        # Un dossier hors de detecteurs/ s'ouvre par son chemin, sans devenir « le dernier ».
        inside = folder.parent == detecteurs.DETECTORS_DIR
        project = folder.name if inside else str(folder)
        if inside:
            projets.remember(project)
    wanted = range(FIRST_PORT, FIRST_PORT + ports.TRIES)
    try:
        with ports.reserved(wanted, args.port) as port:  # gardé d'une relance à l'autre
            shown = project or "aucun, menu des projets"
            print(f"Application : http://localhost:{port} (projet : {shown})")
            print("Fermer cette fenêtre (ou Ctrl+C) arrête l'application.")
            code = supervise(project, port, open_browser=not args.sans_navigateur)
    except ports.PortPris as error:
        raise SystemExit(f"Erreur : {error}") from error
    except KeyboardInterrupt:
        code = 0
    raise SystemExit(code)


if __name__ == "__main__":
    main()
