"""Petits fichiers de l'application : JSON et tables, écrits d'un coup ou pas du tout."""

from __future__ import annotations

import hashlib
import json
import os
import tempfile
import threading
import time
import uuid
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Any

from kit.application import calculs
from kit.naturaliste.erreurs import ErreurClaire

_VERROU = threading.RLock()  # deux onglets du même serveur sont deux fils
_TENUS: set[str] = set()  # ce que ce serveur tient déjà : un verrou peut en contenir un autre
ATTENTE_S = 10.0


@contextmanager
def verrou(chemin: Path) -> Iterator[None]:
    """Tient `chemin` le temps de le lire, de le changer et de le réécrire : ni un autre onglet, ni
    un second serveur du même ordinateur (deux clics sur le lanceur) n'écrit entre-temps. Le fichier
    verrouillé est dans le dossier temporaire : rien ne s'ajoute à côté de ceux de la personne."""
    lieu = os.path.normcase(os.path.realpath(chemin))
    nom = f"{hashlib.sha256(lieu.encode()).hexdigest()[:16]}.lock"
    with _VERROU:
        if lieu in _TENUS:
            yield
            return
        dossier = Path(tempfile.gettempdir()) / "kit-naturaliste-verrous"
        with calculs._locked(dossier / nom, wait_s=ATTENTE_S) as tenu:
            if not tenu:
                raise ErreurClaire("Une autre fenêtre de l'application écrit en ce moment.",
                                   "Réessayez dans un instant.", str(chemin))  # fmt: skip
            _TENUS.add(lieu)
            try:
                yield
            finally:
                _TENUS.discard(lieu)


def _insister(action: Callable[[], Any], essais: int = 40) -> Any:
    """Windows refuse un instant de remplacer un fichier qu'un autre lit : quelques essais."""
    for _ in range(essais - 1):
        try:
            return action()
        except PermissionError:
            time.sleep(0.05)
    return action()


def ecrire(chemin: Path, contenu: bytes) -> None:
    """Écrit `chemin` par un fichier temporaire, puis le remplace : jamais de fichier à moitié."""
    chemin = Path(chemin)
    chemin.parent.mkdir(parents=True, exist_ok=True)
    provisoire = chemin.with_name(f"{chemin.name}.{uuid.uuid4().hex[:12]}.tmp")
    try:
        provisoire.write_bytes(contenu)
        _insister(lambda: os.replace(provisoire, chemin))
    finally:
        provisoire.unlink(missing_ok=True)


def illisible(chemin: Path) -> bool:
    """Le fichier est là, mais ce n'est pas un dictionnaire JSON (disque plein, retouche)."""
    try:
        return not isinstance(json.loads(Path(chemin).read_text(encoding="utf-8")), dict)
    except OSError:  # absent, ou tenu un instant par un autre : rien n'est dit de son contenu
        return False
    except ValueError:
        return True


def ecrire_json(chemin: Path, valeur: Any) -> None:
    """Un fichier qui ne se lisait pas est mis de côté, jamais écrasé : `lire_json` l'a cru vide, et
    ce qu'on écrit à sa place ne contient donc rien de lui."""
    chemin = Path(chemin)
    if illisible(chemin):
        date = datetime.now().strftime("%Y%m%d-%H%M%S")
        _insister(lambda: os.replace(chemin, f"{chemin}.illisible-{date}"))
    ecrire(chemin, json.dumps(valeur, ensure_ascii=False, indent=1).encode("utf-8"))


def lire_json(chemin: Path) -> dict[str, Any]:
    """Le dictionnaire de `chemin` ; vide s'il manque, ne se lit pas ou n'en est pas un."""
    try:
        valeur = json.loads(_insister(lambda: Path(chemin).read_text(encoding="utf-8")))
    except (OSError, ValueError):
        return {}
    return valeur if isinstance(valeur, dict) else {}


def modifier_json(chemin: Path, changer: Callable[[dict[str, Any]], dict[str, Any]]) -> None:
    """Lit, change et réécrit : personne d'autre ne peut écrire entre les deux (`verrou`)."""
    with verrou(chemin):
        ecrire_json(chemin, changer(lire_json(chemin)))


def date_de(chemin: Path) -> float:
    """Date de modification, 0 si le fichier manque : une part des clés de cache."""
    try:
        return Path(chemin).stat().st_mtime
    except OSError:
        return 0.0
