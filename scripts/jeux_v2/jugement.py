"""Le verrou du jugement final : le jeu de test n'est jugé qu'une fois, par un seul script.

`mesurer.py` (cas prévu : test_v1 et son complément) et `scripts/banc_blanci/juger_test.py`
(secours, si le complément est abandonné) cherchent et écrivent le même fichier, à un endroit fixe :
ni `--sortie`, ni `--cadre`, ni `--sans-complement` ne le déplacent. Il est cherché avant toute
lecture des étiquettes du test et écrit avant la première mesure : un arrêt en route laisse sa
trace, et le jugement ne se relance pas sans que quelqu'un décide, à la main, d'effacer ce fichier.
"""

from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
# Suivi par le dépôt public : à pousser dès le jugement, sans aucune mesure.
VERROU = ROOT / "scripts" / "jeux_v2" / "resultats" / "jugement_test_v1.json"
# Les mesures, elles, restent sur le poste (rapports/ est ignoré par git ; n° 158).
RESULTATS = ROOT / "rapports" / "autonomie-noel" / "banc" / "resultats_test_v1.json"
MODELES_MAX = 3  # chaque modèle de plus use le test


class Refus(SystemExit):
    pass


def _refus() -> Refus:
    return Refus(f"le test est déjà jugé ({VERROU}) : une seule lecture, un seul script")


def refuser_si_juge() -> None:
    if VERROU.exists():
        raise _refus()


def _texte(contenu: dict) -> str:
    return json.dumps(contenu, indent=1, ensure_ascii=False, default=str)


def ouvrir(script: str, **infos) -> dict:
    """Pose le verrou, avant la première mesure ; refuse s'il existe (création exclusive : deux
    lancements simultanés ne passent pas tous les deux). Rend son contenu, pour `terminer`."""
    contenu = {
        "etat": "ouvert, non terminé",
        "script": script,
        "quand": time.strftime("%Y-%m-%d %H:%M:%S"),
        **infos,
    }
    VERROU.parent.mkdir(parents=True, exist_ok=True)
    try:
        with VERROU.open("x", encoding="utf-8") as f:
            f.write(_texte(contenu))
    except FileExistsError:
        raise _refus() from None
    return contenu


def terminer(contenu: dict, resultats: list[dict], **prive) -> None:
    """Mesures et `prive` dans RESULTATS ; dans le verrou, leur empreinte."""
    texte = _texte(contenu | {"etat": "jugé", "resultats": resultats, **prive})
    RESULTATS.parent.mkdir(parents=True, exist_ok=True)
    RESULTATS.write_text(texte, encoding="utf-8", newline="\n")
    empreinte = hashlib.sha256(texte.encode()).hexdigest()
    VERROU.write_text(
        _texte(contenu | {"etat": "jugé", "sha256_resultats": empreinte}), encoding="utf-8"
    )
