"""Le tableau de bord seul, lancé par `kit <détecteur> tableau` (`lancement.open_dashboard`) :

    python -m streamlit run kit/tableau/app.py -- [--config <fichier>]

Le détecteur vient de KIT_DETECTEUR (posé par la commande) ; `--config`, après `--`, sinon
$KIT_CONFIG, sinon la config du détecteur. Pose la page (titre, largeur) puis appelle
`page.render`, que l'application Streamlit du projet appelle aussi comme une de ses pages.
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

import streamlit as st

from kit.core.config import load_config
from kit.tableau.page import PAGE_TITLE, render


def config_file(argv: list[str] | None = None) -> Path | None:
    """`--config` de la ligne de commande, sinon $KIT_CONFIG, sinon None."""
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--config", type=Path, default=None)
    args, _ = parser.parse_known_args(sys.argv[1:] if argv is None else argv)
    if args.config:
        return args.config
    env = os.environ.get("KIT_CONFIG")
    return Path(env) if env else None


def main() -> None:
    cfg = load_config(config_file())
    name = (cfg.get("detecteur") or {}).get("nom", "")
    st.set_page_config(page_title=f"{PAGE_TITLE} · {name}", page_icon="🐸", layout="wide")
    render(cfg)


main()
