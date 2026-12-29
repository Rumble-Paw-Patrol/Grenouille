"""Fabrique un poste d'essai pour dérouler le guide de l'utilisateur sans aucune vraie donnée.

    uv run --no-sync python scripts/guide_utilisateur/fabriquer.py <dossier> --poids <dossier> \
        [--travail]

Écrit dans `<dossier>` (neuf ou vide, hors du dépôt) :

- `depot/` : une copie du code tel qu'il est dans le dernier commit (`git archive`, qui ne fait que
  lire) ou, avec `--travail`, tel qu'il est dans le dossier, changements non committés compris ;
  avec trois détecteurs publics comme modèles, sans leurs données et sans Blanci. Les projets créés
  pendant l'essai vont dans cette copie, jamais dans le vrai dépôt ;
- `sons/` et `annotations_a_deposer/` : les sons fabriqués et la table d'annotations qu'on dépose
  à la main, comme le ferait l'utilisateur ;
- `prefs/` : les préférences de l'application et du poste, à la place de `~/.kit` ;
- `essai.cmd` : pose les variables de l'essai, puis lance ce qu'on lui donne
  (`essai.cmd depot\\Application.cmd`).

Les sons : du bruit, et un « sifflet » synthétique (série de notes de 0,15 s à 3 kHz, une toutes les
0,8 s). La moitié des enregistrements en contient. Des leurres (glissés de 6 à 5 kHz) sont dans une
partie des autres. Un enregistrement est muet et un fichier est vide, pour voir les messages du
contrôle. Tout est tiré avec une graine fixe : deux passages donnent les mêmes fichiers.

Limite : ces sons sont très faciles. Les notes obtenues montrent que la chaîne marche, rien de plus.
"""

from __future__ import annotations

import argparse
import io
import os
import shutil
import subprocess
import tarfile
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
import soundfile as sf

DEPOT = Path(__file__).resolve().parents[2]
COPIES = (
    "kit", "config", "pyproject.toml", "uv.lock", "README.md", "Application.cmd",
    "Application.command", ".python-version", "scripts/lancer.py", "detecteurs/README.md",
    "detecteurs/Kwata", "detecteurs/Rain", "detecteurs/Gunshot",
)  # fmt: skip

SR = 24_000
DUREE_S = 30.0
# {jeu : ({site : micros}, enregistrements par micro, premier jour)}. Le second jeu arrive plus
# tard, sans aucune écoute : c'est la nouvelle campagne sur laquelle on se sert du détecteur.
JEU, NOUVEAU = "campagne_essai", "nouvelle_campagne"
MICROS = {"site_nord": ("N1", "N2", "N3"), "site_sud": ("S1", "S2", "S3")}
PAR_MICRO = 8
JEUX = {
    JEU: (MICROS, PAR_MICRO, datetime(2026, 3, 2, 6)),
    NOUVEAU: ({"site_est": ("E1", "E2")}, 6, datetime(2026, 4, 6, 6)),
}
# Micros dont les annotations sont « reçues » dans une table ; les autres s'écoutent au poste.
RECUS = ("N1", "N2", "S1", "S2")
MUET = ("N3", 6)
VIDE = ("S3", 7)
CHANT, RIEN = "Sifflet", "rien"


def heure(rang: int, premier: datetime = JEUX[JEU][2]) -> datetime:
    """Heure de l'enregistrement `rang` d'un micro : deux par jour, à 6 h et à 18 h."""
    return premier + timedelta(hours=12 * rang)


def bouts_de_chant(graine: int, rang: int) -> list[tuple[float, float]]:
    """(début, fin) des séries de notes d'un enregistrement : une série un enregistrement sur
    deux, aucune sinon. Le rang seul en décide, pour que chaque micro ait les deux."""
    if rang % 4 not in (0, 3):  # 6 h un jour, 18 h le lendemain : pas liée à l'heure
        return []
    rng = np.random.default_rng(1000 + graine)
    debut = float(np.round(rng.uniform(3, 12), 1))
    return [(debut, float(np.round(debut + rng.uniform(8, 14), 1)))]


def son(graine: int, chants: list[tuple[float, float]], leurre: bool) -> np.ndarray:
    """Signal de `DUREE_S` secondes : bruit coloré, séries de sifflets, leurre facultatif."""
    rng = np.random.default_rng(graine)
    n = int(SR * DUREE_S)
    t = np.arange(n) / SR
    bruit = rng.normal(0, 1, n)
    x = 0.012 * bruit + 0.03 * np.convolve(bruit, np.ones(12) / 12, mode="same")

    def note(instant: float, duree: float, f0: float, f1: float, force: float) -> None:
        a, b = int(instant * SR), min(int((instant + duree) * SR), n)
        u = t[a:b] - instant
        phase = 2 * np.pi * (f0 * u + (f1 - f0) * u**2 / (2 * duree))
        x[a:b] += force * np.sin(phase) * np.hanning(b - a)

    for debut, fin in chants:
        for instant in np.arange(debut, fin - 0.15, 0.8):
            note(float(instant), 0.15, 2950, 3050, 0.16)
    if leurre:
        for instant in rng.uniform(1, DUREE_S - 1, 6):
            note(float(instant), 0.4, 6000, 5000, 0.12)
    return x


def enregistrements() -> list[dict]:
    """Une ligne par fichier à fabriquer, avec ce qu'il contient (la vérité de l'essai)."""
    lignes, graine = [], 0
    for jeu, (sites, nombre, premier) in JEUX.items():
        for site, micros in sites.items():
            for micro in micros:
                for rang in range(nombre):
                    graine += 1
                    muet, vide = (micro, rang) == MUET, (micro, rang) == VIDE
                    chants = [] if muet or vide else bouts_de_chant(graine, rang)
                    if jeu == NOUVEAU and micro == "E2":
                        chants = []  # un micro sans l'espèce, pour le classement des points
                    lignes.append({
                        "fichier": f"{jeu}/{site}/{micro}/"
                        f"{micro}_{heure(rang, premier):%Y%m%d_%H%M%S}.wav",
                        "jeu": jeu, "micro": micro, "graine": graine, "chants": chants,
                        "leurre": rang % 2 == 1 and not chants, "muet": muet, "vide": vide,
                    })  # fmt: skip
    return lignes


def ecrire_sons(dossier: Path) -> list[dict]:
    """Écrit `<dossier>/<jeu>/<site>/<micro>/*.wav` ; rend `enregistrements()`."""
    lignes = enregistrements()
    for ligne in lignes:
        chemin = dossier / ligne["fichier"]
        chemin.parent.mkdir(parents=True, exist_ok=True)
        if ligne["vide"]:
            chemin.write_bytes(b"")
            continue
        x = son(ligne["graine"], ligne["chants"], ligne["leurre"])
        if ligne["muet"]:
            x = np.zeros_like(x)
        sf.write(chemin, x.astype(np.float32), SR, subtype="PCM_16")
    return lignes


def ecrire_table(chemin: Path, lignes: list[dict]) -> int:
    """Table d'annotations « reçue » (CSV à points-virgules) des micros `RECUS`. Un enregistrement
    sans chant a une ligne `rien` sur toute sa durée. Rend le nombre de lignes."""
    sortie = ["fichier;debut;fin;label"]
    for ligne in lignes:
        if ligne["micro"] not in RECUS:
            continue
        for debut, fin in ligne["chants"]:
            sortie.append(f"{ligne['fichier']};{debut};{fin};{CHANT}")
        if not ligne["chants"]:
            sortie.append(f"{ligne['fichier']};0;{DUREE_S:g};{RIEN}")
    chemin.parent.mkdir(parents=True, exist_ok=True)
    chemin.write_text("\n".join(sortie) + "\n", encoding="utf-8")
    return len(sortie) - 1


def copier_code(cible: Path, travail: bool = False) -> None:
    """Copie des fichiers de `COPIES`, au dernier commit (`git archive` ne change rien) ; avec
    `travail`, tels qu'ils sont sur le disque, sauf ceux que git ignore."""
    if travail:
        noms = subprocess.run(
            ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard", "--", *COPIES],
            cwd=DEPOT, check=True, capture_output=True,
        ).stdout.decode("utf-8")  # fmt: skip
        for nom in filter(None, noms.split("\0")):
            if (DEPOT / nom).is_file():  # supprimé sur le disque, encore suivi
                (cible / nom).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(DEPOT / nom, cible / nom)
        return
    archive = subprocess.run(
        ["git", "archive", "--format=tar", "HEAD", *COPIES],
        cwd=DEPOT, check=True, capture_output=True,
    ).stdout  # fmt: skip
    with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
        tar.extractall(cible, filter="data")


def ecrire_environnement(dossier: Path, poids: Path) -> None:
    """`essai.cmd` et `config/machine.yaml` de la copie : même Python que le dépôt, rien
    d'installé, rien de téléchargé, préférences de l'utilisateur laissées de côté."""
    depot, prefs = dossier / "depot", dossier / "prefs"
    prefs.mkdir()
    (depot / "config" / "machine.yaml").write_text(
        f'paths:\n  weights: "{poids.as_posix()}"\n', encoding="utf-8"
    )
    variables = {
        "PYTHONPATH": depot,  # la copie passe devant le paquet installé
        "PYTHONDONTWRITEBYTECODE": "1",
        "UV_PROJECT_ENVIRONMENT": DEPOT / ".venv",
        "UV_NO_SYNC": "1",
        "UV_OFFLINE": "1",
        "HF_HUB_OFFLINE": "1",
        "KIT_APPLICATION_PREFS": prefs / "application.json",
        "KIT_POSTE_PREFS": prefs / "poste.json",
        "KIT_PORTS": prefs / "ports",
        "STREAMLIT_BROWSER_GATHER_USAGE_STATS": "false",
        "BROWSER": "cmd.exe /c rem %%s",  # pas d'onglet sur l'écran de la personne qui travaille
    }
    texte = ["@echo off", "chcp 65001 >nul"]
    texte += [f'set "{nom}={valeur}"' for nom, valeur in variables.items()]
    texte += [f'cd /d "{dossier}"', "call %*", ""]
    (dossier / "essai.cmd").write_bytes("\r\n".join(texte).encode("utf-8"))


def verifier_poids(poids: Path) -> Path:
    """Le chemin complet des modèles. Un modèle absent y serait téléchargé pendant l'essai : ni le
    dépôt (`--poids ""` désigne le dossier courant), ni un lien qui en part (`data/`), ni un
    dossier vide ou absent."""
    ecrit, reel = Path(os.path.abspath(poids)), poids.resolve()
    if ecrit.is_relative_to(DEPOT) or reel.is_relative_to(DEPOT):
        raise SystemExit(f"Erreur : le dossier de modèles {ecrit} est dans le dépôt, "
                         "en donner un autre")  # fmt: skip
    if not reel.is_dir() or not any(reel.iterdir()):
        raise SystemExit(f"Erreur : le dossier de modèles {ecrit} est vide ou absent")
    return reel


def fabriquer(dossier: Path, poids: Path, code: bool = True, travail: bool = False) -> list[dict]:
    """Tout le poste d'essai ; `code=False` : les sons et la table seulement. `travail` : voir
    `copier_code`."""
    dossier = dossier.resolve()
    if dossier.is_relative_to(DEPOT):
        raise SystemExit(f"Erreur : {dossier} est dans le dépôt, choisir un dossier temporaire")
    if dossier.exists() and any(dossier.iterdir()):
        raise SystemExit(f"Erreur : {dossier} n'est pas vide")
    if code:
        poids = verifier_poids(poids)
    dossier.mkdir(parents=True, exist_ok=True)
    lignes = ecrire_sons(dossier / "sons")
    ecrire_table(dossier / "annotations_a_deposer" / "annotations_partenaire.csv", lignes)
    if code:
        copier_code(dossier / "depot", travail)
        ecrire_environnement(dossier, poids)
    return lignes


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("dossier", type=Path)
    parser.add_argument("--poids", type=Path, required=True,
                        help="poids des encodeurs déjà téléchargés (paths.weights)")  # fmt: skip
    parser.add_argument("--travail", action="store_true",
                        help="copier le code du dossier, modifications non committées "
                        "comprises, au lieu du dernier commit")  # fmt: skip
    args = parser.parse_args()
    lignes = fabriquer(args.dossier, args.poids, travail=args.travail)
    avec = sum(bool(ligne["chants"]) for ligne in lignes)
    print(f"{len(lignes)} fichiers sons, dont {avec} avec le sifflet, dans {args.dossier}")


if __name__ == "__main__":
    main()
