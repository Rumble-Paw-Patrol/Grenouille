"""L'ordinateur : choisir un dossier avec la fenêtre du système, savoir s'il est branché au secteur,
où est rangé un dossier et combien de place il reste. N'importe ni Streamlit ni les cibles.

La fenêtre de choix s'ouvre dans un petit processus à part (`python -m kit.naturaliste.machine`) :
la page n'est jamais bloquée, elle regarde `Choix.etat` de temps en temps. Il se ferme avec le
serveur qui l'a ouvert (`_partir_avec`). Windows et Linux passent
par Tk, qui ouvre sous Windows la fenêtre habituelle du système ; macOS par `osascript`, car Tk
manque à certains Python. **macOS et Linux n'ont pas été essayés.**
"""

from __future__ import annotations

import contextlib
import json
import os
import shutil
import subprocess
import sys
import threading
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from kit.core.detecteurs import PROJECT_ROOT

ATTEND, CHOISI, ANNULE, ECHEC = "attend", "choisi", "annule", "echec"
TITRE = "Choisir le dossier des enregistrements"
_DRIVE_REMOVABLE = 2  # GetDriveTypeW : clé, carte mémoire


@dataclass
class Choix:
    """Une fenêtre de choix, ouverte ou refermée. `etat` : `attend`, `choisi` (`dossier` est alors
    donné), `annule`, `echec` (la fenêtre n'a pas pu s'ouvrir : proposer un champ de texte)."""

    processus: subprocess.Popen
    _sortie: str | None = field(default=None, repr=False)
    _annule: bool = field(default=False, repr=False)

    def _lue(self) -> str | None:
        if self._sortie is None and self.processus.poll() is not None:
            self._sortie = self.processus.communicate()[0] or ""
        return self._sortie

    @property
    def etat(self) -> str:
        if self._annule:  # fermée d'ici : son code de sortie n'est pas une panne
            return ANNULE
        if self._lue() is None:
            return ATTEND
        if self.processus.returncode:
            return ECHEC
        return CHOISI if self.dossier else ANNULE

    @property
    def dossier(self) -> Path | None:
        try:
            valeur = json.loads(self._lue() or "null")
        except ValueError:
            return None
        return Path(valeur) if isinstance(valeur, str) and valeur else None

    def annuler(self) -> None:
        """Ferme la fenêtre. Sous Windows, le Python d'un environnement virtuel n'est qu'un
        relais : la fenêtre appartient à son enfant, il faut fermer les deux."""
        import psutil

        self._annule = True
        with contextlib.suppress(psutil.Error):
            pere = psutil.Process(self.processus.pid)
            for p in [*pere.children(recursive=True), pere]:
                with contextlib.suppress(psutil.Error):
                    p.kill()


_ouverte: Choix | None = None  # une seule fenêtre à la fois, quel que soit l'onglet
_verrou = threading.Lock()


def encodeur_installe(cfg: dict[str, Any], nom: str) -> bool:
    """L'encodeur `nom` est-il sur cet ordinateur, là où `cfg` le cherche ? Rien n'est téléchargé.
    Sans import de cible : `creation` s'en sert avant qu'un projet soit ouvert."""
    from kit.core.config import weights_dir
    from kit.embedding.poids import weights_status

    paquet = weights_dir(cfg) / "encoder" / nom / "manifest.json"  # `pipeline._onnx_package`
    return paquet.is_file() or bool(weights_status(cfg, nom)["present"])


def choisir_dossier(titre: str = TITRE) -> Choix:
    """Ouvre la fenêtre du système et rend la main aussitôt. Une fenêtre déjà ouverte est fermée :
    elle est peut-être cachée derrière le navigateur."""
    global _ouverte
    with _verrou:
        if _ouverte is not None and _ouverte.etat == ATTEND:
            _ouverte.annuler()
        _ouverte = Choix(subprocess.Popen(
            [sys.executable, "-X", "utf8", "-m", "kit.naturaliste.machine", titre,
             str(os.getpid())],
            cwd=PROJECT_ROOT,
            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            text=True, encoding="utf-8", creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        ))  # fmt: skip
        return _ouverte


def _demander(titre: str = TITRE) -> str | None:
    """La fenêtre elle-même, dans le petit processus."""
    if sys.platform == "darwin":
        script = f'POSIX path of (choose folder with prompt "{titre}")'
        fait = subprocess.run(
            ["osascript", "-e", "activate", "-e", script], capture_output=True, text=True,
            check=False,
        )  # fmt: skip
        if fait.returncode and "-128" not in fait.stderr:  # -128 : annulé
            raise RuntimeError(fait.stderr)
        return fait.stdout.strip() or None
    import tkinter
    from tkinter import filedialog

    if sys.platform == "win32":
        import ctypes

        with contextlib.suppress(OSError):  # sinon la fenêtre est floue
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
    racine = tkinter.Tk()
    racine.withdraw()
    racine.attributes("-topmost", True)  # devant le navigateur
    return filedialog.askdirectory(parent=racine, title=titre, mustexist=True) or None


def _partir_avec(serveur: int) -> None:
    """Ferme la fenêtre quand le processus `serveur` s'arrête (changement de projet, application
    fermée) : plus personne n'attend le dossier choisi."""
    import psutil

    def guetter() -> None:
        with contextlib.suppress(psutil.Error):
            psutil.Process(serveur).wait()
        with contextlib.suppress(psutil.Error):  # sous macOS, la fenêtre est à un enfant
            for enfant in psutil.Process().children(recursive=True):
                enfant.kill()
        os._exit(0)

    threading.Thread(target=guetter, daemon=True).start()


@dataclass(frozen=True)
class Secteur:
    """`branche` : vrai aussi pour un ordinateur sans batterie. `pourcent` : charge, ou None."""

    branche: bool
    pourcent: int | None


def secteur() -> Secteur:
    import psutil

    try:
        batterie = psutil.sensors_battery()
    except (AttributeError, OSError):  # système qui ne le dit pas
        batterie = None
    if batterie is None:
        return Secteur(True, None)
    return Secteur(batterie.power_plugged is not False, round(batterie.percent))


def amovible(dossier: Path) -> bool:
    """Carte mémoire ou clé : Windows seulement. Un disque externe se dit fixe le plus souvent."""
    if sys.platform != "win32":
        return False
    import ctypes

    lecteur = os.path.splitdrive(os.path.abspath(dossier))[0]
    return ctypes.windll.kernel32.GetDriveTypeW(f"{lecteur}\\") == _DRIVE_REMOVABLE


def place_libre(dossier: Path) -> int:
    """Octets libres sur le disque de `dossier`, qui n'existe pas forcément encore."""
    dossier = Path(os.path.realpath(dossier))
    while not dossier.exists() and dossier != dossier.parent:
        dossier = dossier.parent
    return shutil.disk_usage(dossier).free


def main(argv: list[str]) -> None:
    """Le petit processus : le titre de la fenêtre et le numéro du serveur qui l'attend."""
    titre, serveur = argv
    _partir_avec(int(serveur))
    print(json.dumps(_demander(titre)))


if __name__ == "__main__":
    main(sys.argv[1:])
