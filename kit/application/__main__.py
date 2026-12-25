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
import errno
import os
import socket
import subprocess
import sys
import zlib
from collections.abc import Callable
from pathlib import Path

from kit.application import projets
from kit.core import detecteurs

APP_FILE = Path(__file__).with_name("app.py")
# Premier port essayé : loin de 8501, celui des lanceurs `4_annoter` et `5_visualiser`.
FIRST_PORT = 8510
# Ports des postes d'annotation : hors de ceux que le système donne aux connexions sortantes.
POSTE_PORTS = 20_000


def free_port(first: int = FIRST_PORT, tries: int = 50) -> int:
    """Premier port libre à partir de `first`. Le serveur garde ensuite ce port d'une relance à
    l'autre : l'onglet du navigateur s'y reconnecte."""
    for port in range(first, first + tries):
        if _is_free(port):
            return port
    raise SystemExit(f"aucun port libre entre {first} et {first + tries - 1}")


def poste_port(folder: str | Path) -> int:
    """Port du poste d'annotation du projet `folder` : toujours le même (tiré de son chemin, entre
    20000 et 29999), ou le premier libre après lui. Le même, car le navigateur garde les réglages
    d'écoute (volume, gain) par adresse. Un par projet, car un poste met plusieurs secondes à
    écouter : son port semble encore libre si un autre projet ouvre le sien. Et jamais 8501, que
    les lanceurs prennent sans regarder."""
    key = os.path.normcase(os.path.abspath(folder)).encode()
    return free_port(POSTE_PORTS + zlib.crc32(key) % 10_000)


def _is_free(port: int) -> bool:
    """Personne n'écoute `port`, à aucune adresse, en IPv4 comme en IPv6. Sous Windows, deux
    serveurs peuvent écouter le même port sans erreur, et le navigateur arrive chez le premier :
    d'où l'essai exclusif, sur toutes les adresses."""
    for family, host in ((socket.AF_INET, "0.0.0.0"), (socket.AF_INET6, "::")):
        try:
            probe = socket.socket(family, socket.SOCK_STREAM)
        except OSError:  # pas d'IPv6 sur cette machine
            continue
        with probe:
            try:
                if sys.platform == "win32":
                    probe.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
                if family == socket.AF_INET6:
                    probe.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_V6ONLY, 1)
                probe.bind((host, port))
            except OSError as error:
                if error.errno == errno.EADDRNOTAVAIL:  # IPv6 connu mais coupé
                    continue
                return False
    return True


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
    STREAMLIT_THEME_… déjà posée garde la main), pas de question sur l'adresse mail au premier
    lancement de Streamlit, la marque du superviseur, et `KIT_DETECTEUR` posée sur le dossier
    du projet, ou retirée sans projet."""
    from kit.annotation.style import theme_env

    env = {**theme_env(), "STREAMLIT_SERVER_SHOW_EMAIL_PROMPT": "false", **os.environ}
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
    port = args.port or free_port()
    print(
        f"Application : http://localhost:{port} (projet : {project or 'aucun, menu des projets'})"
    )
    print("Fermer cette fenêtre (ou Ctrl+C) arrête l'application.")
    try:
        code = supervise(project, port, open_browser=not args.sans_navigateur)
    except KeyboardInterrupt:
        code = 0
    raise SystemExit(code)


if __name__ == "__main__":
    main()
