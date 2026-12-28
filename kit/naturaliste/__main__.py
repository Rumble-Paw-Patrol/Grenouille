"""Superviseur : `python -m kit.naturaliste [--projet DOSSIER] [--demo] [--port N]`.

Lance le serveur Streamlit sur le projet retenu et le relance sur le même port quand il sort avec
`preferences.RELANCE` (changement de projet) : l'onglet du navigateur se reconnecte seul. Le projet
passe par `KIT_DETECTEUR`, posé sur son dossier absolu avant tout import, car les cibles sont lues
à l'import de `kit.inputs.labels`. Un calcul en cours survit à la relance : il est détaché.

Rien ne sort de la machine : le serveur n'écoute que l'adresse locale et la mesure d'audience de
Streamlit est coupée.
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path

from kit.core import detecteurs, ports
from kit.naturaliste import preferences, style

PAGE = Path(__file__).with_name("app.py")
PREMIER_PORT = 8610


def commande(port: int, ouvrir_navigateur: bool) -> list[str]:
    return [
        sys.executable, "-m", "streamlit", "run", str(PAGE),
        "--server.port", str(port),
        "--server.address", "localhost",
        "--server.headless", "false" if ouvrir_navigateur else "true",
        "--server.fileWatcherType", "none",
        "--browser.gatherUsageStats", "false",
        "--client.toolbarMode", "minimal",
    ]  # fmt: skip


def environnement(projet: Path | None, demo: bool = False) -> dict[str, str]:
    """Variables du serveur. `KIT_DETECTEUR` y est posée sur le projet, ou retirée sans projet."""
    from kit.tableau.lancement import QUIET_ENV

    env = {**os.environ, **QUIET_ENV, **style.theme(), preferences.SUPERVISEUR_ENV: "1"}
    env.pop(detecteurs.ENV_VAR, None)
    env.pop(preferences.DEMO_ENV, None)
    if demo:
        env[preferences.DEMO_ENV] = "1"
    if projet is not None:
        env[detecteurs.ENV_VAR] = str(Path(projet).resolve())
    return env


def superviser(
    projet: Path | None,
    port: int,
    demo: bool = False,
    navigateur: bool = True,
    lancer: Callable[[list[str], dict[str, str]], int] | None = None,
) -> int:
    """Lance le serveur, et recommence tant qu'il le demande. Rend le code de sa dernière sortie.
    `lancer` (arguments, environnement → code) se remplace dans les tests."""
    lancer = lancer or (lambda argv, env: subprocess.call(argv, env=env))
    premier = True
    while True:
        code = lancer(commande(port, navigateur and premier), environnement(projet, demo))
        premier = False
        if code != preferences.RELANCE:
            return code
        projet = preferences.a_ouvrir()


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="python -m kit.naturaliste", description=__doc__)
    parser.add_argument("--projet", help="dossier du projet, ou son nom dans detecteurs/")
    parser.add_argument("--demo", action="store_true", help="projets d'exemple, tout est inventé")
    parser.add_argument("--port", type=int, help="port (défaut : le premier libre)")
    parser.add_argument("--sans-navigateur", action="store_true")
    args = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):  # console Windows en cp1252
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if args.demo:
        os.environ[preferences.DEMO_ENV] = "1"
    projet = preferences.dernier()
    if args.demo:
        from kit.naturaliste import demo

        racine = preferences.dossier_demo()
        if not demo.tout_pret(racine) or demo.gardes(racine):
            projet = None  # la page fabrique d'abord les exemples, ou dit où est l'ancien
        elif projet is None:
            projet = racine / demo.EXEMPLES[0].nom
    if args.projet:
        demande = Path(args.projet)
        if args.demo and not demande.is_absolute():
            demande = preferences.dossier_demo() / args.projet
        try:
            projet = detecteurs.detector_dir(demande if demande.is_absolute() else args.projet)
        except detecteurs.DetecteurInconnu as error:
            raise SystemExit(f"Erreur : {error}") from error
        preferences.retenir(projet)
    if projet is None and len(connus := preferences.projets()) == 1 and not connus[0].probleme:
        projet = connus[0].dossier
    essais = range(PREMIER_PORT, PREMIER_PORT + ports.TRIES)
    try:
        with ports.reserved(essais, args.port) as port:  # gardé d'une relance à l'autre
            print(f"Application : http://localhost:{port}", flush=True)
            print("Fermer cette fenêtre arrête l'application.", flush=True)
            code = superviser(projet, port, args.demo, not args.sans_navigateur)
    except ports.PortPris as error:
        raise SystemExit(f"Erreur : {error}") from error
    except KeyboardInterrupt:
        code = 0
    raise SystemExit(code)


if __name__ == "__main__":
    main()
