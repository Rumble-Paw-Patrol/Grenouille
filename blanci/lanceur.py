"""Point d'entrée de la commande `blanci` (et de `python -m blanci`).

Les cibles du détecteur sont lues à l'import de `blanci.inputs.labels`, que `blanci.cli` importe :
le détecteur doit donc être choisi avant. `main` lit `--detecteur X`, `--detecteur=X` ou `-d X`
parmi les options placées avant le nom de la commande, pose la variable `BLANCI_DETECTEUR`, puis
seulement importe la CLI et la lance. L'option reste sur la ligne de commande : `cli.main` la
relit et vérifie qu'elle désigne bien le détecteur chargé.
"""

from __future__ import annotations

import os
import sys

# Options globales de `cli.main` qui prennent une valeur : leur valeur n'est pas une commande.
_VALUED = ("--config", "-c")
_DETECTOR = ("--detecteur", "-d")


def detector_option(argv: list[str]) -> str | None:
    """Valeur de `--detecteur` / `-d` dans les arguments placés avant le nom de la commande
    (None si l'option n'y est pas ; la dernière l'emporte, comme pour typer)."""
    found = None
    i = 0
    while i < len(argv):
        arg = argv[i]
        if arg in _DETECTOR:
            if i + 1 < len(argv):
                found = argv[i + 1]
            i += 2
            continue
        if arg.startswith("--detecteur="):
            found = arg.split("=", 1)[1]
        elif arg.startswith("-d") and not arg.startswith("--") and len(arg) > 2:
            found = arg[2:]  # forme collée `-dKwata`, acceptée par click
        elif arg in _VALUED:
            i += 2
            continue
        elif not arg.startswith("-"):
            break  # nom de la commande : la suite est à elle
        i += 1
    return found


def _run_cli() -> None:
    from blanci.cli import app

    app()


def _stop(message: str) -> None:
    """Message d'erreur sur stderr et code 2, au lieu d'une trace Python."""
    if hasattr(sys.stderr, "reconfigure"):  # console Windows en cp1252 (voir cli.py)
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    print(f"Erreur : {message}", file=sys.stderr)
    raise SystemExit(2)


def main(argv: list[str] | None = None) -> None:
    """Pose `BLANCI_DETECTEUR` d'après `--detecteur` (s'il est donné), en chemin absolu (un
    sous-processus lancé d'un autre dossier courant trouve le même détecteur), vérifie que le
    détecteur existe et que ses cibles se lisent (message clair, code 2, au lieu d'une trace à
    l'import), puis lance la CLI."""
    import yaml

    from blanci.core import detecteurs

    value = detector_option(sys.argv[1:] if argv is None else argv)
    if value is not None and not value.strip():
        # `--detecteur=%DET%` d'un lanceur dont la variable est vide : pas Blanci en silence.
        _stop("--detecteur sans valeur")
    try:
        if value is not None:
            os.environ[detecteurs.ENV_VAR] = str(detecteurs.detector_dir(value))
        detecteurs.detector_dir()
    except detecteurs.DetecteurInconnu as error:
        _stop(str(error))
    try:
        import blanci.inputs.labels  # noqa: F401  (lit cibles.yaml)
    except FileNotFoundError as error:  # son message nomme déjà le détecteur et le fichier
        _stop(str(error))
    except (OSError, ValueError, yaml.YAMLError) as error:
        _stop(f"{detecteurs.targets_file()} : {error}")
    _run_cli()


if __name__ == "__main__":
    main()
