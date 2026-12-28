"""Essaie un paquet fabriqué comme sur l'ordinateur de quelqu'un d'autre.

    uv run --no-sync python scripts/paquet_naturalistes/essayer.py <paquet> [--encodeurs a,b]

Le paquet est copié dans un dossier au nom plein d'accents et d'espaces, puis lancé avec un
environnement réduit : Windows seul dans le PATH (ni uv, ni Python), un dossier personnel neuf. On
vérifie que les deux lanceurs servent la page, puis, pour chaque encodeur, qu'un projet se crée hors
de l'application, que douze sons fabriqués s'analysent, s'écoutent, entraînent un modèle, et que ce
modèle se sert ensuite sur la carte ; que rien n'est chargé d'ailleurs que du paquet ; que rien de
ce qui s'écrit chez la personne ne porte un nom de ce projet-ci ; enfin que le paquet n'a pas changé
d'un octet. Tout ce que l'essai a créé est effacé, sauf `--garder`.

Ce que l'essai ne montre pas : un Windows sans aucun outil de développement, un poste où
l'antivirus ou une stratégie bloque les programmes copiés, un autre processeur."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import contenus  # noqa: E402
import controle  # noqa: E402

# « % » et « ^ » : cmd les relit une seconde fois après un « call ».
LIEU = "Été à 100% ^ l'essai (n° 1) – forêt & crique"
LANCEURS = ("Ouvrir l'application.cmd", "Ouvrir les exemples.cmd")
SCENARIO = Path(__file__).with_name("scenario.py")
DELAI_S = 900
NOM_LONG = 6


def environnement(chez_soi: Path) -> dict[str, str]:
    """Ce qu'a un compte Windows neuf, et rien d'autre."""
    windows = os.environ["SYSTEMROOT"]
    local, itinerant = chez_soi / "AppData" / "Local", chez_soi / "AppData" / "Roaming"
    temporaire = local / "Temp"
    for d in (temporaire, itinerant):
        d.mkdir(parents=True, exist_ok=True)
    return {
        "SYSTEMROOT": windows, "WINDIR": windows, "SYSTEMDRIVE": os.environ["SYSTEMDRIVE"],
        "COMSPEC": rf"{windows}\System32\cmd.exe", "PATHEXT": ".COM;.EXE;.BAT;.CMD",
        "PATH": rf"{windows}\System32;{windows}", "OS": "Windows_NT",
        "PROCESSOR_ARCHITECTURE": os.environ.get("PROCESSOR_ARCHITECTURE", "AMD64"),
        "NUMBER_OF_PROCESSORS": os.environ.get("NUMBER_OF_PROCESSORS", "2"),
        "USERPROFILE": str(chez_soi), "HOMEDRIVE": chez_soi.drive,
        "HOMEPATH": str(chez_soi)[len(chez_soi.drive):], "USERNAME": "essai",
        "LOCALAPPDATA": str(local), "APPDATA": str(itinerant), "TEMP": str(temporaire),
        "TMP": str(temporaire), "KIT_NATURALISTE_MAISON": str(chez_soi / ".kit-naturaliste"),
        "OMP_NUM_THREADS": "2",
    }  # fmt: skip


def port_libre() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def essayer_le_lanceur(
    paquet: Path, env: dict[str, str], journal: Path, lanceur: str = LANCEURS[0]
) -> float:
    """Ouvre l'application par son lanceur, attend la page, et la ferme. Rend les secondes
    d'attente."""
    import psutil

    port = port_libre()
    debut = time.monotonic()
    with journal.open("wb") as sortie:
        p = subprocess.Popen(
            # En un seul texte, comme le fait l'Explorateur au double-clic.
            f'cmd.exe /d /s /c ""{paquet / lanceur}" --port {port} --sans-navigateur"',
            env=env, cwd=env["USERPROFILE"], stdin=subprocess.DEVNULL, stdout=sortie,
            stderr=subprocess.STDOUT, creationflags=subprocess.CREATE_NO_WINDOW,
        )  # fmt: skip
        try:
            while True:
                try:
                    for page, attendu in (("_stcore/health", b"ok"), ("", b"<title>")):
                        adresse = f"http://localhost:{port}/{page}"
                        with urllib.request.urlopen(adresse, timeout=5) as r:
                            if attendu not in r.read():
                                raise SystemExit(f"réponse inattendue de /{page}")
                    return time.monotonic() - debut
                except OSError as erreur:
                    if p.poll() is not None or time.monotonic() - debut > DELAI_S:
                        dit = journal.read_text(encoding="utf-8", errors="replace")[-3000:]
                        raise SystemExit(f"la page ne répond pas : {erreur}\n{dit}") from erreur
                    time.sleep(0.5)
        finally:  # seulement les processus de cet essai
            if p.poll() is None:
                siens = [*psutil.Process(p.pid).children(recursive=True), psutil.Process(p.pid)]
                for x in siens:
                    try:
                        x.kill()
                    except psutil.NoSuchProcess:
                        pass
                psutil.wait_procs(siens, timeout=20)


def scenario(paquet: Path, env: dict[str, str], encodeur: str, travail: Path) -> dict:
    """Un projet de bout en bout avec `encodeur`, dans des processus du Python du paquet."""
    copie = travail / "scenario.py"
    shutil.copyfile(SCENARIO, copie)
    resultat: dict = {}
    for etape in ("creer", "analyser"):
        fait = subprocess.run(
            [str(paquet / "moteur" / "python" / "python.exe"), "-s", "-X", "utf8", str(copie),
             etape, str(paquet), encodeur, str(travail)],
            env=env, cwd=travail, capture_output=True, text=True, encoding="utf-8",
            errors="replace", timeout=DELAI_S, check=False,
        )  # fmt: skip
        if fait.returncode or "RESULTAT" not in fait.stdout:
            raise SystemExit(f"{encodeur}, {etape} : {fait.stdout[-1500:]}\n{fait.stderr[-4000:]}")
        resultat |= json.loads(fait.stdout.split("RESULTAT")[1])
    return resultat


def noms_chez_la_personne(chez_soi: Path, noms: controle.Noms) -> tuple[list[str], list[str]]:
    """Les noms de ce projet-ci dans ce que l'application a écrit (projets, bases, tables, modèles,
    mémoire), puis les fichiers dont le texte ne se lit pas : image, son. Dans ceux-là, seuls
    les noms d'au moins `NOM_LONG` lettres sont cherchés : trois lettres s'y trouvent par hasard."""
    longs = {n: q for n, q in noms.chez_nous.items() if len(n) >= NOM_LONG}
    trouves, illisibles = [], []
    for f in sorted(chez_soi.rglob("*")):
        if not f.is_file():
            continue
        octets, chemin = f.read_bytes(), f.relative_to(chez_soi).as_posix()
        lu = contenus.texte(f, octets)
        if lu is None:
            illisibles.append(chemin)
        # Le chemin et le texte, puis les octets : une base garde des lignes effacées.
        trouves += controle.chercher(chemin, lu or b"", noms.chez_nous, entier=True)
        if lu != octets:
            trouves += controle.chercher(chemin, octets, longs, entier=True)
    return list(dict.fromkeys(trouves)), illisibles


def dire_les_noms(chez_soi: Path, noms: controle.Noms) -> str:
    """Le résultat en clair, limite comprise ; `SystemExit` si un nom est trouvé."""
    fuites, illisibles = noms_chez_la_personne(chez_soi, noms)
    if fuites:
        raise SystemExit("Des noms du projet arrivent chez la personne :\n" + "\n".join(fuites))
    dit = (f"aucun des {len(noms.chez_nous)} noms du projet dans ce que l'application a écrit chez "
           "la personne, bases et tables comprises")  # fmt: skip
    if illisibles:
        genres = Counter(Path(c).suffix or "sans extension" for c in illisibles)
        dit += (
            f" ; {len(illisibles)} fichiers sans texte lisible ("
            + ", ".join(f"{n} {g}" for g, n in sorted(genres.items()))
            + f"), où seuls les noms d'au moins {NOM_LONG} lettres sont cherchés"
        )
    return dit


def changes(paquet: Path) -> list[str]:
    """Fichiers ajoutés, retirés ou modifiés depuis la fabrication."""
    attendus = {c: e for c, (_, e) in controle.lire_contenu(paquet).items()}
    vus = {
        f.relative_to(paquet).as_posix(): controle.empreinte(f)
        for f in paquet.rglob("*") if f.is_file()
    }  # fmt: skip
    vus.pop(controle.CONTENU, None)
    return sorted(c for c in attendus.keys() | vus.keys() if attendus.get(c) != vus.get(c))


def essayer(source: Path, encodeurs: list[str], dossier: Path) -> None:
    lieu = dossier / LIEU
    paquet = lieu / source.name
    chez_soi = lieu / "Utilisateur Zoé"
    travail = lieu / "Carte mémoire"
    for d in (chez_soi, travail):
        d.mkdir(parents=True)
    fiche = json.loads((source / "moteur" / "VERSION.json").read_text(encoding="utf-8"))
    if (long := len(str(paquet / "moteur")) + 1 + fiche["chemin_le_plus_long"]) > 259:
        raise SystemExit(f"{long} caractères : trop pour Windows. Donner un --dossier plus court.")
    print(f"copie vers {paquet}", flush=True)
    shutil.copytree(source, paquet)
    env = environnement(chez_soi)
    for lanceur in LANCEURS:
        attente = essayer_le_lanceur(paquet, env, lieu / "fenetre noire.txt", lanceur)
        print(f"« {lanceur} » : la page répond après {attente:.0f} s", flush=True)
    for nom in encodeurs:
        debut = time.monotonic()
        dit = scenario(paquet, env, nom, travail)
        print(f"{nom} : {json.dumps(dit, ensure_ascii=False)} ({time.monotonic() - debut:.0f} s)",
              flush=True)  # fmt: skip
    print(dire_les_noms(chez_soi, controle.lire_noms()), flush=True)
    if modifies := changes(paquet):
        raise SystemExit(f"L'usage a changé le paquet : {modifies[:20]}")
    print("paquet inchangé après usage")


def main(argv: list[str] | None = None) -> int:
    for sortie in (sys.stdout, sys.stderr):
        sortie.reconfigure(encoding="utf-8", errors="replace")
    lire = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    lire.add_argument("paquet", type=Path)
    lire.add_argument("--encodeurs", help="à essayer (défaut : tous ceux du paquet)")
    lire.add_argument("--dossier", type=Path, help="où essayer (défaut : dossier temporaire)")
    lire.add_argument("--garder", action="store_true", help="ne pas effacer l'essai")
    args = lire.parse_args(argv)
    source = args.paquet.resolve()
    fiche = json.loads((source / "moteur" / "VERSION.json").read_text(encoding="utf-8"))
    noms = args.encodeurs.split(",") if args.encodeurs else fiche["encodeurs"]
    dossier = Path(tempfile.mkdtemp(prefix="essai_", dir=args.dossier))
    try:
        essayer(source, noms, dossier)
    finally:
        if not args.garder:
            shutil.rmtree(dossier, ignore_errors=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
