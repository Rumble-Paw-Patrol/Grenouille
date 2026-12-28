"""Démarre l'application du paquet. Lancé par « Ouvrir l'application.cmd », avec le Python du
paquet. Ne s'écrit jamais rien dans le dossier de l'application : il peut être sur une clé, sur un
dossier partagé en lecture seule, et une mise à jour le remplace en entier.

- projets : `<dossier personnel>/Projets acoustiques` (`KIT_PROJETS` pour un autre endroit) ;
- mémoire de l'application (dernier projet, prénoms) : `<dossier personnel>/.kit-naturaliste`
  (`KIT_NATURALISTE_MAISON`)."""

import json
import os
import sys
from pathlib import Path

MOTEUR = Path(__file__).resolve().parent
PROJETS, MAISON = "Projets acoustiques", ".kit-naturaliste"
# Windows refuse au-delà de 260 caractères ; le paquet sait la longueur de son plus long chemin.
CHEMIN_MAX = 259


def preparer(moteur: Path = MOTEUR, env: dict | None = None) -> dict[str, str]:
    """Les variables à poser avant d'importer l'application ; crée les dossiers de la personne."""
    env = dict(os.environ if env is None else env)
    chez_soi = Path(env.get("USERPROFILE") or Path.home())
    projets = Path(env.get("KIT_PROJETS") or chez_soi / PROJETS)
    maison = Path(env.get("KIT_NATURALISTE_MAISON") or chez_soi / MAISON)
    projets.mkdir(parents=True, exist_ok=True)
    maison.mkdir(parents=True, exist_ok=True)
    # L'endroit des encodeurs change si l'on déplace l'application : redit à chaque ouverture. Un
    # fichier par emplacement, car deux versions peuvent servir en même temps.
    import hashlib

    lieu = hashlib.sha256(str(moteur).lower().encode()).hexdigest()[:12]
    machine = maison / "installations" / f"{lieu}.yaml"
    machine.parent.mkdir(exist_ok=True)
    poids = json.dumps((moteur / "encodeurs").as_posix(), ensure_ascii=False)
    texte = f"# Réécrit à chaque ouverture de l'application.\npaths:\n  weights: {poids}\n"
    if not machine.is_file() or machine.read_text(encoding="utf-8") != texte:
        machine.write_text(texte, encoding="utf-8")
    return {
        "KIT_PROJETS": str(projets),
        "KIT_NATURALISTE_MAISON": str(maison),
        "KIT_MACHINE": str(machine),
        "KIT_PORTS": str(maison / "ports"),
        "PYTHONNOUSERSITE": "1",  # jamais les bibliothèques d'un autre Python de ce poste
        "PYTHONDONTWRITEBYTECODE": "1",
    }


def main() -> None:
    for sortie in (sys.stdout, sys.stderr):
        sortie.reconfigure(encoding="utf-8", errors="replace")
    fiche = json.loads((MOTEUR / "VERSION.json").read_text(encoding="utf-8"))
    print(f"Application pour les naturalistes, version {fiche['version']}")
    if len(str(MOTEUR)) + 1 + fiche["chemin_le_plus_long"] > CHEMIN_MAX:
        raise SystemExit(
            "Le dossier de l'application est rangé trop profond pour Windows.\n"
            "Déplacez-le plus haut, par exemple dans vos Documents, puis rouvrez-la."
        )
    try:
        pose = preparer()
    except OSError as erreur:
        raise SystemExit(
            "Impossible d'écrire dans votre dossier personnel : vos projets ne pourraient pas y "
            f"être gardés.\nMontrez ce message à votre service informatique : {erreur}"
        ) from erreur
    os.environ.update(pose)
    print(f"Vos projets : {pose['KIT_PROJETS']}")
    from kit.naturaliste.__main__ import main as ouvrir

    ouvrir(sys.argv[1:])


if __name__ == "__main__":
    main()
