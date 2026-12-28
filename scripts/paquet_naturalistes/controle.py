"""Le paquet ne contient-il rien du projet ? Tout écart fait échouer la fabrication.

    uv run --no-sync python scripts/paquet_naturalistes/controle.py <dossier du paquet>

Trois contrôles, du plus sûr au plus fin :

1. **Provenance.** Chaque fichier est dans `CONTENU.csv`, avec son origine et son empreinte : rien
   n'est arrivé là autrement que par la fabrication.
2. **Nature.** Ni base, ni son, ni table de données, ni réglage d'un poste, ni dossier de projet.
3. **Texte.** Aucun fichier ne contient le nom de l'utilisateur, celui du poste ou un chemin d'ici,
   programmes compilés compris. Les fichiers écrits ou modifiés par nous (code, réglages, lanceurs,
   graphes des encodeurs et leur fiche) ne contiennent en plus ni nom de site, ni numéro
   d'enregistreur, ni nom de personne. Les bibliothèques n'ont que le premier contrôle : leurs
   fichiers sont ceux publiés, à l'octet près, et un nom de site court y est un mot comme un autre.

Le nom d'une espèce étudiée, de la région ou de l'organisme est refusé lui aussi, sauf dans quelques
modules publics du kit qui le citent en exemple (`TOLERES`). Chaque endroit toléré est affiché
(`tolerances`) : le paquet n'est donc pas exempt de ces noms-là.

Les noms cherchés se lisent dans le dépôt et la base au moment du contrôle ; seuls la région et
l'organisme sont écrits ici. S'il n'y a aucun site, aucun enregistreur, aucune personne ou aucune
espèce à chercher (un clone du seul dépôt public n'a pas les annotations), le contrôle échoue : il
ne prouverait rien. Limite : un nom absent de ces fichiers n'est pas connu, donc pas cherché.

D'un graphe d'encodeur, on lit tous les textes (nœuds, notes, étiquettes) et non les poids, qui sont
des nombres : trois lettres s'y trouvent par hasard (`contenus.py`)."""

from __future__ import annotations

import csv
import getpass
import hashlib
import os
import re
import socket
import sqlite3
import stat
import subprocess
import sys
from collections import Counter
from collections.abc import Iterable
from contextlib import closing
from dataclasses import dataclass, field
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import contenus  # noqa: E402

RACINE = Path(__file__).resolve().parents[2]
CONTENU = "moteur/CONTENU.csv"
ENCODEUR = "encodeur"  # fiche écrite et graphe converti ou réduit par `encodeurs.py`
A_NOUS = ("code", "fabriqué", ENCODEUR)  # origines dont le texte est à nous
# Colonnes des tables d'annotation qui nomment un lieu, un enregistreur ou une personne.
COLONNES = {"site": "site", "mic_id": "enregistreur", "micros": "enregistreur",
            "station": "site", "annotator": "personne"}  # fmt: skip
# Valeurs qui remplissent ces colonnes sans nommer personne ni aucun lieu.
# La seconde ligne : des mots courants de l'anglais ou du code, qu'un corpus public a pris pour nom.
MOTS_NEUTRES = {
    "inconnu", "test", "import", "reference", "essai", "nan", "none", "auto",
    "clear", "esc50", "gunshot", "rain",
}  # fmt: skip
ESPECE = "espèce ou projet étudié"
CONTEXTE = {"Guyane": "région", "ONF": "organisme", "Biophonia": "organisme"}
OBLIGATOIRES = ("site", "enregistreur", "personne", ESPECE)
A_TOLERER = {ESPECE, *CONTEXTE.values()}
# Modules publics du kit dont un message cite une espèce en exemple (« ex. Kwata ») ou la région, ou
# qui gardent un nom interne formé sur une espèce. Ces noms sont refusés partout ailleurs, et celui
# d'un site, d'un enregistreur ou d'une personne l'est aussi dans ces modules.
TOLERES = frozenset(
    f"moteur/code/kit/{m}.py"
    for m in (
        "annotation/habillage", "annotation/plan", "annotation/style", "application/etapes",
        "application/projets", "cli", "evaluation/qc_calibration", "evaluation/throughput",
        "heads/classiques", "lanceur", "nouveau", "service",
    )
)  # fmt: skip
SUFFIXES_INTERDITS = {
    ".sqlite", ".sqlite3", ".db", ".wav", ".flac", ".mp3", ".ogg", ".parquet", ".xlsx", ".pptx",
    ".npz", ".gpkg", ".gpx", ".kml", ".geojson", ".log", ".bak",
}  # fmt: skip
# Tables livrées dans une bibliothèque publiée : leur empreinte est déjà contrôlée à la copie.
TABLES_DE_BIBLIOTHEQUE = {".npz", ".parquet"}
NOMS_INTERDITS = {
    "local.yaml", "machine.yaml", "cibles.yaml", "preferences.json", "naturaliste.json",
    "annotateurs.txt", "etiquettes.json", ".env", ".git", ".git-interne", "detecteurs",
    "pyvenv.cfg",
}  # fmt: skip


@dataclass
class Noms:
    """`partout` : cherchés dans tous les fichiers. `chez_nous` : dans les nôtres seulement, en mot
    entier. {nom : ce que c'est}. `sources` : d'où ils viennent, `absentes` : non lues."""

    partout: dict[str, str] = field(default_factory=dict)
    chez_nous: dict[str, str] = field(default_factory=dict)
    sources: list[str] = field(default_factory=list)
    absentes: list[str] = field(default_factory=list)


def noms_du_poste(racine: Path = RACINE) -> dict[str, str]:
    noms = {getpass.getuser(): "utilisateur", socket.gethostname(): "poste"}
    for chemin, quoi in ((Path.home(), "dossier personnel"), (racine, "dépôt")):
        for forme in (str(chemin), chemin.as_posix(), str(chemin).replace("\\", "\\\\")):
            noms[forme] = quoi
    for cle_git, quoi in (("user.email", "adresse"), ("user.name", "personne")):
        fait = subprocess.run(["git", "config", cle_git], cwd=racine, capture_output=True,
                              text=True, encoding="utf-8", check=False)  # fmt: skip
        if len(fait.stdout.strip()) >= 5:
            noms[fait.stdout.strip()] = quoi
    return {n: q for n, q in noms.items() if len(n) >= 4}


def lire_noms(racine: Path = RACINE) -> Noms:
    """Les noms à chercher : poste, puis `detecteurs/` (tables d'annotation, annotateurs, noms des
    projets) et les bases que leurs `local.yaml` indiquent, en lecture seule."""
    noms = Noms(partout=noms_du_poste(racine), chez_nous=dict(CONTEXTE))
    pris = {n.casefold() for n in CONTEXTE}

    def ajouter(valeurs: Iterable[object], quoi: str) -> None:
        for v in valeurs:
            # « SMA1 SMA2 » : deux enregistreurs ; « Site/Micro » : un site, puis un micro.
            for mot in re.split(r"[\s/;,]+", str(v or "").strip()):
                bas = mot.casefold()
                if len(mot) >= 3 and not mot.isdigit() and bas not in MOTS_NEUTRES | pris:
                    pris.add(bas)
                    noms.chez_nous[mot] = quoi

    dossiers = sorted(p for p in (racine / "detecteurs").glob("*") if p.is_dir())
    for dossier in dossiers:
        ajouter([dossier.name, *_especes(dossier)], ESPECE)
    for dossier in dossiers:
        avant = len(noms.sources)
        for table in sorted(dossier.glob("annotations/**/*.csv")):
            with table.open(encoding="utf-8-sig", newline="", errors="replace") as f:
                lignes = csv.DictReader(f)
                colonnes = [c for c in lignes.fieldnames or [] if c in COLONNES]
                if not colonnes:
                    continue
                vus = {(c, ligne[c]) for ligne in lignes for c in colonnes}
            for c, v in vus:
                ajouter([v], COLONNES[c])
            noms.sources.append(table.relative_to(racine).as_posix())
        if len(noms.sources) == avant:
            noms.absentes.append(f"annotations de {dossier.name} : aucune table qui nomme un lieu")
        annotateurs = dossier / "annotations" / "annotateurs.txt"
        if annotateurs.is_file():
            texte = annotateurs.read_text(encoding="utf-8")
            ajouter((x for x in texte.splitlines() if not x.startswith("#")), "personne")
            noms.sources.append(annotateurs.relative_to(racine).as_posix())
        _noms_de_la_base(dossier, noms, ajouter)
    return noms


def _especes(dossier: Path) -> list[str]:
    from kit.core.config import read_yaml

    try:
        cibles = read_yaml(dossier / "cibles.yaml").get("cibles") or []
        noms = [str(c.get("espece") or "") for c in cibles]
    except (OSError, ValueError, AttributeError):
        return []
    # Un binôme latin seulement : « Coup de feu » est fait de mots courants.
    return [n for n in noms if re.fullmatch(r"[A-Z][a-z]+ [a-z]+", n) and len(n) > 12]


def _noms_de_la_base(dossier: Path, noms: Noms, ajouter) -> None:
    from kit.core.config import config_path, load_config

    try:
        base = config_path(load_config(detecteur=dossier), "db")
    except (OSError, ValueError, KeyError) as erreur:
        noms.absentes.append(f"base de {dossier.name} : {erreur}")
        return
    if not base.is_file():
        noms.absentes.append(f"base de {dossier.name} : absente")
        return
    try:
        with closing(sqlite3.connect(f"{base.resolve().as_uri()}?mode=ro", uri=True)) as con:
            for colonne in ("site", "mic_id"):
                valeurs = con.execute(f"SELECT DISTINCT {colonne} FROM recordings")
                ajouter((v for (v,) in valeurs), COLONNES[colonne])
        noms.sources.append(f"base de {dossier.name}")
    except sqlite3.Error as erreur:
        noms.absentes.append(f"base de {dossier.name} : {erreur}")


def manques(noms: Noms) -> list[str]:
    """Les genres de noms dont aucun n'est connu : sans eux, un contrôle vert ne prouve rien."""
    vus = set(noms.chez_nous.values())
    genres = [] if noms.partout else ["poste"]
    genres += [q for q in OBLIGATOIRES if q not in vus]
    return [f"aucun nom à chercher ({q}) : le contrôle ne prouverait rien" for q in genres]


def _jonction(chemin: Path) -> bool:
    marque = getattr(os.lstat(chemin), "st_reparse_tag", 0)
    return marque == getattr(stat, "IO_REPARSE_TAG_MOUNT_POINT", -1)


def empreinte(fichier: Path) -> str:
    with fichier.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def lire_contenu(paquet: Path) -> dict[str, tuple[str, str]]:
    """{chemin : (origine, empreinte)} de `CONTENU.csv`."""
    with (paquet / CONTENU).open(encoding="utf-8", newline="") as f:
        return {x["chemin"]: (x["origine"], x["empreinte"]) for x in csv.DictReader(f)}


def controler(paquet: Path, noms: Noms) -> list[str]:
    """Les écarts, en clair ; vide si le paquet est propre."""
    ecarts = manques(noms)
    contenu = lire_contenu(paquet)
    presents = set()
    for fichier in sorted(paquet.rglob("*")):
        chemin = fichier.relative_to(paquet).as_posix()
        if fichier.is_symlink() or _jonction(fichier):
            ecarts.append(f"{chemin} : un lien, qui mène hors du paquet")
            continue
        if NOMS_INTERDITS & {x.lower() for x in Path(chemin).parts}:
            ecarts.append(f"{chemin} : nom interdit")
        if not fichier.is_file():
            continue
        presents.add(chemin)
        origine, attendue = contenu.get(chemin, ("", ""))
        publie = origine.startswith("bibliothèque ")
        interdits = SUFFIXES_INTERDITS - (TABLES_DE_BIBLIOTHEQUE if publie else set())
        if fichier.suffix.lower() in interdits:
            ecarts.append(f"{chemin} : ce genre de fichier n'a rien à faire dans le paquet")
        if chemin != CONTENU and (not origine or empreinte(fichier) != attendue):
            ecarts.append(f"{chemin} : {'modifié depuis' if origine else 'absent de'} CONTENU.csv")
        octets = fichier.read_bytes()
        ecarts += chercher(chemin, octets, noms.partout, entier=False)
        if origine.startswith(A_NOUS):
            cherches = noms.chez_nous
            if chemin in TOLERES or chemin.endswith(".pyc"):
                # Un compilé vient du source d'à côté, contrôlé, lui, selon sa propre règle.
                cherches = {n: q for n, q in cherches.items() if q not in A_TOLERER}
            lu = contenus.texte(fichier, octets) if origine.startswith(ENCODEUR) else octets
            if lu is None:
                ecarts.append(f"{chemin} : illisible, son texte n'a pas pu être contrôlé")
            ecarts += chercher(chemin, lu or b"", cherches, entier=True)
    ecarts += [f"{c} : dans CONTENU.csv, mais absent" for c in sorted(set(contenu) - presents)]
    return ecarts


def tolerances(paquet: Path, noms: Noms) -> list[str]:
    """Où des noms tolérés restent dans le paquet, même au milieu d'un mot : une ligne par module,
    « module : nom (lignes) »."""
    cherches = {n: q for n, q in noms.chez_nous.items() if q in A_TOLERER}
    dits = []
    for chemin in sorted(TOLERES):
        if not (paquet / chemin).is_file():
            continue
        lignes = (paquet / chemin).read_bytes().splitlines()
        ou: dict[str, list[str]] = {}
        for nom, quoi in cherches.items():
            for i, ligne in enumerate(lignes, 1):
                # « onf » est dans « config » : un nom court se cherche en mot entier.
                if chercher("", ligne, {nom: quoi}, entier=len(nom) < 5):
                    ou.setdefault(nom, []).append(str(i))
        if ou:
            dits.append(f"{chemin.removeprefix('moteur/code/')} : "
                        + ", ".join(f"{n} (l. {' '.join(v)})" for n, v in ou.items()))  # fmt: skip
    return dits


def bilan(paquet: Path, noms: Noms) -> str:
    """Ce qui a été cherché, ce qui est toléré, ce qui n'a pas pu être lu."""
    par_genre = Counter(noms.chez_nous.values())
    dits = [f"{len(noms.partout)} noms du poste et {len(noms.chez_nous)} du projet cherchés : "
            + ", ".join(f"{q} {n}" for q, n in par_genre.items())]  # fmt: skip
    tolere = tolerances(paquet, noms)
    dits.append(f"noms tolérés, dans des messages du code : {len(tolere)} modules")
    dits += [f"  toléré : {x}" for x in tolere]
    dits += [f"  source de noms non lue : {x}" for x in noms.absentes]
    return "\n".join(dits)


def chercher(chemin: str, octets: bytes, noms: dict[str, str], entier: bool) -> list[str]:
    """Les `noms` présents dans le chemin ou le contenu, en UTF-8 comme en UTF-16 (programmes
    Windows), à la casse près. `entier` : seulement en mot entier."""
    texte = f"{chemin}\n".encode() + octets
    bas = texte.lower()
    trouves = []
    for nom, quoi in noms.items():
        formes = {nom.lower().encode(), nom.encode().lower(), nom.lower().encode("utf-16-le")}
        for forme in formes:
            ici = bas.find(forme)
            while ici >= 0:
                autour = bas[max(0, ici - 1) : ici], bas[ici + len(forme) : ici + len(forme) + 1]
                if not entier or not any(re.fullmatch(rb"[0-9a-z\x80-\xff]", c) for c in autour):
                    ligne = texte.count(b"\n", 0, ici)
                    trouves.append(f"{chemin} : {quoi} « {nom} », ligne {ligne}")
                    break
                ici = bas.find(forme, ici + 1)
            if ici >= 0:
                break
    return trouves


def main(argv: list[str]) -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    noms = lire_noms()
    ecarts = controler(Path(argv[0]).resolve(), noms)
    print(bilan(Path(argv[0]).resolve(), noms))
    for e in ecarts:
        print(f"ÉCART {e}")
    print("Aucun écart." if not ecarts else f"{len(ecarts)} écarts.")
    return bool(ecarts)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
