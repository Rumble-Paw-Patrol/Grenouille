"""Projets connus de l'application et dernier projet ouvert. Aucun import de cible : ce module sert
au superviseur (`__main__.py`) et à la page qui s'affiche sans projet.

Tout est sous `~/.kit/` (`KIT_NATURALISTE_MAISON` le déplace, pour les tests) :

- `naturaliste.json` : `{"dernier": dossier, "autres": [dossiers hors de detecteurs/],
  "personnes": [noms]}` ;
- `naturaliste-ouvrir.json` : le projet demandé au superviseur, effacé dès qu'il l'a lu ;
- `naturaliste/<empreinte>/` : ce que l'application range pour un projet en lecture seule ;
- `demonstration/<Projet>/` : les projets d'exemple.

Ces préférences ne sont pas celles de l'application de travail (`~/.kit/application.json`) :
ouvrir un projet ici ne change pas celui que l'autre ouvrira.
"""

from __future__ import annotations

import contextlib
import os
import threading
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from kit.core import detecteurs
from kit.naturaliste.erreurs import ErreurClaire
from kit.naturaliste.fichiers import ecrire_json, lire_json, modifier_json

# Quand un modèle signale, dans un projet créé par l'application : au plus deux enregistrements sur
# cent signalés à tort. Sans règle, le kit choisit par passage, en tolérant neuf détections fausses
# sur dix : une carte pleine de fausses alertes, pour qui n'a pas demandé à trier.
DECISION = {"unit": "recording", "max_false_positives": 2}
MAISON_ENV = "KIT_NATURALISTE_MAISON"
# Posée par `--demo` : le menu ne propose que les projets d'exemple.
DEMO_ENV = "KIT_NATURALISTE_DEMO"
SUPERVISEUR_ENV = "KIT_NATURALISTE_SUPERVISEUR"
# Code de sortie du serveur qui demande au superviseur de le relancer (comme kit.application).
RELANCE = 75
# Dans le dossier du projet : `{"nom": …}`, tel que la personne l'a écrit. Celui du dossier n'a ni
# accent ni espace. À part de `detecteur.yaml`, trop long à lire pour chaque ligne du menu.
FICHE = "application.json"
# Le temps que la page affiche « Ouverture de … » dans le navigateur avant la coupure.
DELAI_RELANCE_S = 0.8
# Dans un projet d'exemple, écrite en dernier par `demo` : sans elle, il est encore en fabrication.
MARQUE_EXEMPLE = "exemple.json"
PERSONNES = 5  # noms retenus pour « Qui écoute ? »


@dataclass(frozen=True)
class ProjetConnu:
    """Une ligne du menu des projets, lue sans ouvrir la base. `probleme` : pourquoi il ne peut
    pas s'ouvrir, None sinon."""

    dossier: Path
    nom: str
    cibles: tuple[str, ...]
    probleme: str | None = None
    absent: bool = False  # son dossier n'est pas là : disque débranché, ou projet parti


def maison() -> Path:
    env = os.environ.get(MAISON_ENV)
    return Path(env) if env else Path.home() / ".kit"


def dossier_demo() -> Path:
    return (maison() / "demonstration").resolve()


def en_demo() -> bool:
    return os.environ.get(DEMO_ENV) == "1"


def _fichier() -> Path:
    return maison() / "naturaliste.json"


def _lire() -> dict[str, Any]:
    return lire_json(_fichier())


def _ecrire(valeurs: dict[str, Any]) -> None:
    _changer(lambda avant: valeurs)


def _changer(nouvelles: Callable[[dict[str, Any]], dict[str, Any]]) -> None:
    """`nouvelles` : ce qui change, d'après ce que le fichier contient à cet instant."""
    # Dossier personnel protégé, ou fichier tenu trop longtemps : on perd seulement le souvenir.
    with contextlib.suppress(OSError, ErreurClaire):
        modifier_json(_fichier(), lambda avant: {**avant, **nouvelles(avant)})


def _cle_dernier() -> str:
    return "dernier_exemple" if en_demo() else "dernier"


def dernier() -> Path | None:
    """Dossier du dernier projet ouvert, s'il existe encore et si le menu le propose."""
    valeur = _lire().get(_cle_dernier())
    if not isinstance(valeur, str) or not est_projet(Path(valeur)):
        return None
    if en_demo() and Path(valeur).parent != dossier_demo():
        return None
    return Path(valeur)


def retenir(dossier: Path) -> None:
    """Retient `dossier` comme dernier projet ; hors de `detecteurs/`, l'ajoute au menu."""
    dossier = Path(dossier).resolve()
    ailleurs = not en_demo() and dossier.parent not in (detecteurs.DETECTORS_DIR, dossier_demo())

    def nouvelles(avant: dict[str, Any]) -> dict[str, Any]:
        valeurs: dict[str, Any] = {_cle_dernier(): str(dossier)}
        if ailleurs:
            restes = [str(a) for a in _autres(avant) if a != dossier]
            valeurs["autres"] = [*restes, str(dossier)]
        return valeurs

    _changer(nouvelles)


def _autres(lues: dict[str, Any]) -> list[Path]:
    valeurs = lues.get("autres")
    return [Path(v) for v in valeurs if isinstance(v, str)] if isinstance(valeurs, list) else []


def oublier(dossier: Path) -> None:
    """Retire du menu un projet ouvert hors de `detecteurs/`. Rien n'est effacé : le rouvrir l'y
    remet."""
    _changer(lambda avant: {"autres": [str(a) for a in _autres(avant) if a != Path(dossier)]})


def personnes() -> list[str]:
    """Les noms de qui a écouté sur cet ordinateur, le dernier d'abord."""
    return _personnes(_lire())


def _personnes(lues: dict[str, Any]) -> list[str]:
    noms = lues.get("personnes")
    return [n for n in noms if isinstance(n, str)] if isinstance(noms, list) else []


def retenir_personne(nom: str) -> None:
    def nouvelles(avant: dict[str, Any]) -> dict[str, Any]:
        restes = [n for n in _personnes(avant) if n.casefold() != nom.casefold()]
        return {"personnes": [nom, *restes][:PERSONNES]}

    _changer(nouvelles)


def est_projet(dossier: Path) -> bool:
    return (Path(dossier) / detecteurs.TARGETS_NAME).is_file()


def nom_affiche(dossier: Path) -> str:
    """Le nom donné au projet dans l'application ; à défaut, celui de son dossier."""
    nom = lire_json(Path(dossier) / FICHE).get("nom")
    return nom if isinstance(nom, str) and nom.strip() else Path(dossier).name


def decrire(dossier: Path) -> ProjetConnu:
    """Nom et cibles du projet, lus dans son `cibles.yaml` ; une faute est dite, jamais levée : un
    projet abîmé n'empêche pas d'ouvrir les autres."""
    from kit.core.config import read_yaml

    dossier = Path(dossier)
    if not dossier.is_dir():
        return ProjetConnu(
            dossier, dossier.name, (),
            "dossier introuvable, le disque est peut-être débranché", absent=True,
        )  # fmt: skip
    nom = nom_affiche(dossier)
    try:
        cibles = read_yaml(dossier / detecteurs.TARGETS_NAME).get("cibles") or []
        noms = tuple(str(c.get("nom_court") or c.get("espece") or c["code"]) for c in cibles)
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return ProjetConnu(dossier, nom, (), "le fichier de ses cibles ne se lit pas")
    return ProjetConnu(dossier, nom, noms, None if noms else "il n'a aucune cible")


def projets() -> list[ProjetConnu]:
    """Les projets du menu : ceux de `detecteurs/`, ceux ouverts ailleurs, puis les exemples déjà
    fabriqués ; avec `--demo`, les exemples seulement. Un exemple dont la fabrication n'est pas
    finie n'y est pas : ouvert à ce moment-là, il montrait une moitié de projet."""
    racine = dossier_demo()
    dossiers = sorted(p for p in racine.iterdir() if est_projet(p) and _fini(p)) \
        if racine.is_dir() else []  # fmt: skip
    if not en_demo():
        ici = [detecteurs.DETECTORS_DIR / nom for nom in detecteurs.list_detectors()]
        dossiers = [d for d in ici if est_projet(d)] + _autres(_lire()) + dossiers
    return [decrire(d) for d in dossiers]


def _fini(exemple: Path) -> bool:
    """Un ancien exemple mis de côté s'ouvre toujours : quelqu'un y a travaillé."""
    return (exemple / MARQUE_EXEMPLE).is_file() or "(ancien" in exemple.name


def supervise() -> bool:
    """Le serveur sera-t-il relancé s'il sort ? Faux quand Streamlit a été lancé à la main."""
    return os.environ.get(SUPERVISEUR_ENV) == "1"


def _demande() -> Path:
    return maison() / "naturaliste-ouvrir.json"


def a_ouvrir() -> Path | None:
    """Le projet qu'on vient de demander, une seule fois ; à défaut le dernier ouvert. Une demande à
    part, car une autre page encore ouverte réécrit « dernier » avec l'ancien projet."""
    valeur = lire_json(_demande()).get("dossier")
    with contextlib.suppress(OSError):
        _demande().unlink(missing_ok=True)
    if isinstance(valeur, str) and est_projet(Path(valeur)):
        return Path(valeur)
    return dernier()


def demander_ouverture(dossier: Path, sortir=os._exit) -> None:
    """Demande `dossier` et arrête le serveur, que le superviseur relance sur ce projet : les
    cibles sont lues à l'import, un même processus ne peut pas en servir deux. `os._exit`, car un
    `SystemExit` levé dans un fil de Streamlit n'arrêterait que la page."""
    retenir(dossier)
    with contextlib.suppress(OSError):
        ecrire_json(_demande(), {"dossier": str(Path(dossier).resolve())})
    minuterie = threading.Timer(DELAI_RELANCE_S, sortir, args=(RELANCE,))
    minuterie.daemon = True
    minuterie.start()
