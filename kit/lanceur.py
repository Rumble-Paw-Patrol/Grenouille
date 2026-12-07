"""Point d'entrée de la commande `kit` (et de `python -m kit`) : `kit <détecteur> <commande>`.

Le premier argument est le détecteur : le nom d'un dossier de `detecteurs/` (casse ignorée :
`kit blanci qc`, `kit kwata annotate`) ou un chemin de dossier (les lanceurs en un clic passent
le leur). Une commande sans détecteur (`kit qc`) est refusée, avec la forme attendue.

Les cibles du détecteur sont lues à l'import de `kit.inputs.labels`, que `kit.cli` importe :
le détecteur doit donc être choisi avant. `main` le lit, pose la variable `KIT_DETECTEUR`
(chemin absolu de son dossier), vérifie ses cibles, puis seulement importe la CLI et la lance
sur le reste des arguments (`--config`, la commande et ses options).

`kit <nom> nouveau …` crée un détecteur (`kit/nouveau.py`) : il passe avant la recherche du
dossier, qui n'existe pas encore, et sans la CLI.
"""

from __future__ import annotations

import os
import sys
import textwrap

USAGE = "kit <détecteur> <commande> [options]"
_HELP = ("--help", "-h")
# Anciennes formes (`blanci --detecteur X <commande>`) : un message dit la nouvelle.
_OLD_DETECTOR = ("--detecteur", "-d")


def _stop(message: str) -> None:
    """Message d'erreur sur stderr et code 2, au lieu d'une trace Python."""
    if hasattr(sys.stderr, "reconfigure"):  # console Windows en cp1252 (voir cli.py)
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    print(f"Erreur : {message}", file=sys.stderr)
    raise SystemExit(2)


def _known() -> str:
    from kit.core import detecteurs

    return ", ".join(name.lower() for name in detecteurs.list_detectors()) or "aucun"


def _fill(text: str) -> str:
    """Paragraphe replié à 90 colonnes, sans couper un nom de commande à son tiret."""
    return textwrap.fill(text, width=90, subsequent_indent="  ", break_on_hyphens=False)


def help_text() -> str:
    """Aide de `kit` sans détecteur : la forme, les détecteurs, les commandes."""
    from kit.core import detecteurs

    commands = ", ".join(sorted(detecteurs.COMMANDS)) + "."
    lines = [
        f"Usage : {USAGE}",
        "",
        "Le détecteur d'abord : le nom d'un dossier de detecteurs/ (casse ignorée) ou un chemin",
        "de dossier. Exemples : kit blanci qc, kit kwata annotate, kit essai pipeline --dry-run.",
        "",
        _fill(f"Détecteurs : {_known()}."),
        "",
        _fill(f"Commandes : {commands}"),
        "",
        "Aide des commandes : kit <détecteur> --help ; d'une commande : "
        "kit <détecteur> <commande> --help.",
        "Créer un détecteur : kit <nom> nouveau --espece <espèce> [--code <code>] "
        "[--modele <détecteur>].",
    ]
    return "\n".join(lines)


def _print_help() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    print(help_text())


def check_first(argument: str) -> None:
    """Refuse (`_stop`) un premier argument qui n'est pas un détecteur : une option (dont
    l'ancien `--detecteur`) ou le nom d'une commande (`kit qc`)."""
    from kit.core import detecteurs

    if argument in _OLD_DETECTOR or argument.startswith("--detecteur="):
        _stop(
            f"plus d'option --detecteur : le détecteur vient en premier, {USAGE} "
            f"(ex. kit kwata qc ; détecteurs : {_known()})"
        )
    if argument in ("--config", "-c") or argument.startswith("--config="):
        _stop(
            "--config se place après le détecteur : kit <détecteur> --config <fichier> <commande>"
        )
    if argument.startswith("-"):
        _stop(f"le premier argument est le détecteur : {USAGE} (option inconnue : {argument})")
    if argument.strip().lower() in detecteurs.COMMANDS:
        command = argument.strip().lower()
        _stop(
            f"la commande {command} demande un détecteur : kit <détecteur> {command} "
            f"(détecteurs : {_known()} ; ex. kit blanci {command})"
        )
    if not argument.strip():
        _stop(f"détecteur vide : {USAGE}")  # `kit "%DET%" …` d'un lanceur sans dossier


def _run_cli(args: list[str], prog_name: str) -> None:
    from kit.cli import app

    app(args=args, prog_name=prog_name)


def main(argv: list[str] | None = None) -> None:
    """`kit <détecteur> <commande> …` : pose `KIT_DETECTEUR` d'après le premier argument, en
    chemin absolu (un sous-processus lancé d'un autre dossier courant trouve le même
    détecteur), vérifie que le détecteur existe et que ses cibles se lisent (message clair,
    code 2, au lieu d'une trace à l'import), puis lance la CLI sur le reste des arguments.
    Sans argument, ou `--help` : l'aide de `kit` (code 2 sans argument, 0 pour `--help`)."""
    import yaml

    from kit.core import detecteurs

    args = list(sys.argv[1:] if argv is None else argv)
    if not args or args[0] in _HELP:
        _print_help()
        raise SystemExit(0 if args else 2)
    first, rest = args[0], args[1:]
    check_first(first)
    if rest[:1] == ["nouveau"]:
        from kit.nouveau import main as create

        raise SystemExit(create(first, rest[1:]))
    try:
        folder = detecteurs.detector_dir(first)
    except detecteurs.DetecteurInconnu as error:
        _stop(str(error))
    os.environ[detecteurs.ENV_VAR] = str(folder)
    try:
        import kit.inputs.labels  # noqa: F401  (lit cibles.yaml)
    except FileNotFoundError as error:  # son message nomme déjà le détecteur et le fichier
        _stop(str(error))
    except (OSError, ValueError, yaml.YAMLError) as error:
        _stop(f"{detecteurs.targets_file()} : {error}")
    # Aide et messages d'usage : « kit kwata qc [OPTIONS] », le détecteur tel qu'il se tape.
    inside = os.path.normcase(str(folder.parent)) == os.path.normcase(
        str(detecteurs.DETECTORS_DIR.resolve())
    )
    _run_cli(rest, f"kit {folder.name.lower() if inside else first}")


if __name__ == "__main__":
    main()
