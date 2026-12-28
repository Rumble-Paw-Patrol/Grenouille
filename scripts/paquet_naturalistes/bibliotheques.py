"""Python et les bibliothèques du paquet, copiés de cet ordinateur : rien n'est téléchargé.

- Python : celui que gère uv, qui marche de n'importe quel dossier ;
- bibliothèques : celles qu'importe le code embarqué, et ce qu'elles déclarent exiger. Chaque
  fichier est comparé à l'empreinte publiée par la bibliothèque (`RECORD`) avant d'être copié : un
  fichier modifié sur cet ordinateur arrête la fabrication ;
- bibliothèques de Microsoft (`msvcp140.dll`…) : un Windows neuf ne les a pas toutes. Celles qui
  manquent au paquet sont prises dans le Windows de cet ordinateur (`completer_dll`)."""

from __future__ import annotations

import base64
import hashlib
import os
import re
import shutil
import struct
import sys
from importlib import metadata
from pathlib import Path, PurePosixPath

# Importées par du code embarqué, mais jamais par l'application, ou seulement si elles sont là.
ECARTEES = {
    "bacpipe": "encodeurs de recherche ; le paquet a leurs graphes ONNX",
    "huggingface_hub": "téléchargement de poids : l'application n'en fait aucun",
    "imageio_ffmpeg": "conversion de formats rares ; ffmpeg n'est pas embarqué",
    "matplotlib": "figures des rapports ; le kit s'en passe quand il manque",
    "openvino": "calcul sur processeur graphique",
    "playwright": "copies d'écran pour la documentation",
    "torch": "encodeurs de recherche et têtes profondes",
    "umap": "projection facultative du poste d'annotation",
}

DOSSIERS_ECARTES = {"tests", "__pycache__"}
# (bibliothèque, début du chemin) : ce qui n'est jamais chargé, et pèse.
MORCEAUX_ECARTES = (
    ("numpy", "numpy/core/include/"),
    ("numpy", "numpy/f2py/"),
    ("onnx", "onnx/backend/test/"),
    ("onnx", "onnx/test/"),
    ("onnxruntime", "onnxruntime/quantization/"),
    ("onnxruntime", "onnxruntime/tools/"),
    ("onnxruntime", "onnxruntime/transformers/"),
    ("plotly", "plotly/labextension/"),
    ("plotly", "plotly/package_data/widgetbundle.js"),
    ("pyarrow", "pyarrow/_flight"),
    ("pyarrow", "pyarrow/arrow_flight"),
    ("pyarrow", "pyarrow/arrow_python_flight"),
    ("pyarrow", "pyarrow/include/"),
    ("pyarrow", "pyarrow/src/"),
    ("pydeck", "pydeck/nbextension/"),
    ("streamlit", "streamlit/.agents/"),
)
SUFFIXES_ECARTES = (".lib", ".pyc", ".pyi", ".pxd", ".pyx", ".h", ".hpp")
# Fiches d'installation qui portent un chemin de cet ordinateur.
FICHES_ECARTEES = {"direct_url.json", "INSTALLER", "REQUESTED", "uv_cache.json", "RECORD"}

PYTHON_ECARTE = (
    "include/", "libs/", "Scripts/", "share/", "Lib/site-packages/", "Lib/test/", "Lib/idlelib/",
    "Lib/ensurepip/", "Lib/lib2to3/", "Lib/turtledemo/", "Lib/pydoc_data/", "Lib/tkinter/test/",
    "Lib/unittest/test/", "Lib/distutils/tests/", "tcl/tk8.6/demos/", "tcl/tk8.6/images/",
)  # fmt: skip


TEXTE_DE_LICENCE = re.compile(r"(licen[sc]e|copying|notice|authors)", re.IGNORECASE)


def cle(nom: str) -> str:
    return re.sub(r"[-_.]+", "-", nom).lower()


def necessaires(importees: list[str]) -> dict[str, str]:
    """{bibliothèque : version} de tout ce qu'il faut pour importer `importees` (noms d'import)."""
    from packaging.requirements import Requirement

    par_import = metadata.packages_distributions()
    pile = []
    for nom in importees:
        if nom in ECARTEES:
            continue
        if nom not in par_import:
            raise ValueError(f"bibliothèque importée et absente d'ici : {nom}")
        pile += par_import[nom]
    gardees: dict[str, str] = {}
    while pile:
        fiche = metadata.distribution(pile.pop())
        nom = cle(fiche.metadata["Name"])
        if nom in gardees:
            continue
        gardees[nom] = fiche.version
        for ligne in fiche.requires or []:
            besoin = Requirement(ligne)
            if besoin.marker is None or besoin.marker.evaluate({"extra": ""}):
                pile.append(besoin.name)
    return dict(sorted(gardees.items()))


def garde(bibliotheque: str, chemin: str) -> bool:
    """Ce fichier (chemin sous `site-packages`) entre-t-il dans le paquet ?"""
    p = PurePosixPath(chemin)
    if p.is_absolute() or ".." in p.parts or DOSSIERS_ECARTES & set(p.parts[:-1]):
        return False  # « ../../Scripts/x.exe » porte le chemin du Python de cet ordinateur
    if p.name in FICHES_ECARTEES or p.name.endswith(SUFFIXES_ECARTES):
        return False
    return not any(b == bibliotheque and chemin.startswith(d) for b, d in MORCEAUX_ECARTES)


def copier_bibliotheque(nom: str, dossier: Path) -> list[Path]:
    """Copie la bibliothèque dans `dossier` (`site-packages` du paquet) et rend ses fichiers."""
    fiche = metadata.distribution(nom)
    faits = []
    for f in fiche.files or []:
        chemin = PurePosixPath(*f.parts).as_posix()
        if not garde(cle(nom), chemin):
            continue
        source = Path(fiche.locate_file(f))
        contenu = source.read_bytes()
        if f.hash is not None:
            vu = hashlib.new(f.hash.mode, contenu).digest()
            if base64.urlsafe_b64encode(vu).rstrip(b"=").decode() != f.hash.value.rstrip("="):
                raise ValueError(f"{nom} : {chemin} n'est plus celui de la version publiée")
        elif not chemin.endswith(".py"):
            raise ValueError(f"{nom} : {chemin} n'a pas d'empreinte publiée")
        cible = dossier / chemin
        cible.parent.mkdir(parents=True, exist_ok=True)
        cible.write_bytes(contenu)
        faits.append(cible)
    if not faits:
        raise ValueError(f"{nom} : aucun fichier à copier")
    return faits


def textes_de_licence(nom: str) -> list[str]:
    """Les fichiers de licence copiés dans le `.dist-info` de la bibliothèque."""
    return [
        chemin
        for f in metadata.distribution(nom).files or []
        if garde(cle(nom), chemin := PurePosixPath(*f.parts).as_posix())
        and ".dist-info/" in chemin
        and TEXTE_DE_LICENCE.match(f.name)
    ]


def licence(nom: str) -> str:
    """Ce que la bibliothèque déclare, en une ligne."""
    m = metadata.distribution(nom).metadata
    if m.get("License-Expression"):
        return m["License-Expression"]
    classees = [c.split(" :: ")[-1] for c in m.get_all("Classifier") or []
                if c.startswith("License ::")]  # fmt: skip
    if classees:
        return ", ".join(classees)
    libre = (m.get("License") or "").strip().splitlines()
    return libre[0][:80] if libre else "non dite dans sa fiche : voir son dossier .dist-info"


# --- Python ---------------------------------------------------------------------------------------


def dossier_python() -> Path:
    """Le Python géré par uv dont vient l'environnement du dépôt."""
    base = Path(sys.base_prefix).resolve()
    if sys.platform != "win32" or not (base / "python.exe").is_file():
        raise ValueError("ce paquet se fabrique sous Windows, avec le Python géré par uv")
    if not (base / "BUILD").is_file():
        raise ValueError(f"{base} n'est pas un Python géré par uv : il pourrait ne pas se déplacer")
    return base


def copier_python(dossier: Path) -> list[Path]:
    base = dossier_python()
    faits = []
    for source in sorted(base.rglob("*")):
        chemin = source.relative_to(base).as_posix()
        if not source.is_file() or chemin.startswith(PYTHON_ECARTE):
            continue
        if "__pycache__" in source.parts or source.suffix in (".pyc", ".pdb"):
            continue
        cible = dossier / chemin
        cible.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, cible)
        faits.append(cible)
    return faits


# --- Bibliothèques de Windows ---------------------------------------------------------------------

# Livrées par Microsoft à part de Windows : absentes d'un poste neuf. « msvcp140-<empreinte>.dll »
# n'en est pas : la bibliothèque qui la demande la livre, et sait où la trouver.
A_PART = re.compile(r"(msvcp|vcruntime|concrt|vcomp|vccorlib|mfc)\d+(_\w+)?\.dll", re.IGNORECASE)


def dll_importees(fichier: Path) -> set[str]:
    """Noms des DLL qu'un programme Windows (64 bits) demande au chargement, en minuscules."""
    b = fichier.read_bytes()
    if b[:2] != b"MZ":
        return set()
    pe = struct.unpack_from("<I", b, 0x3C)[0]
    n_sections, taille_opt = struct.unpack_from("<H12xH", b, pe + 6)
    opt = pe + 24
    if b[pe : pe + 4] != b"PE\0\0" or struct.unpack_from("<H", b, opt)[0] != 0x20B:
        return set()
    sections = [
        struct.unpack_from("<IIII", b, opt + taille_opt + 40 * i + 8) for i in range(n_sections)
    ]

    def place(rva: int) -> int | None:
        for taille, debut, brut, position in sections:
            if debut <= rva < debut + max(taille, brut):
                return rva - debut + position
        return None

    noms = set()
    # 1 : imports ordinaires, nom au 13e octet ; 13 : imports différés, nom au 5e.
    for table, pas, ou_nom in ((1, 20, 12), (13, 32, 4)):
        ici = place(struct.unpack_from("<I", b, opt + 112 + 8 * table)[0] or -1)
        while ici is not None:
            nom = place(struct.unpack_from("<I", b, ici + ou_nom)[0] or -1)
            if nom is None:
                break
            noms.add(b[nom : b.index(b"\0", nom)].decode("ascii", "replace").lower())
            ici += pas
    return noms


def dll_manquantes(racine: Path, python: Path) -> dict[str, list[str]]:
    """{DLL de Microsoft : qui la demande}, quand elle n'est ni à côté de `python.exe`, ni à côté
    de qui la demande : un poste neuf ne la trouverait pas."""
    ici = {p.name.lower() for p in python.iterdir()}
    manque: dict[str, list[str]] = {}
    for p in sorted(racine.rglob("*")):
        if p.suffix.lower() not in (".pyd", ".dll", ".exe"):
            continue
        for nom in dll_importees(p):
            if A_PART.fullmatch(nom) and nom not in ici and not (p.parent / nom).is_file():
                manque.setdefault(nom, []).append(p.relative_to(racine).as_posix())
    return manque


def completer_dll(racine: Path, python: Path, windows: Path | None = None) -> list[Path]:
    """Copie à côté de `python.exe` les DLL de Microsoft qui manquent, prises toutes dans le
    `System32` d'ici, où le « Visual C++ Redistributable » les a mises : une même version entre
    elles, et l'assemblage que le kit fait déjà tourner ici. ValueError s'il en reste."""
    windows = windows or Path(os.environ["SYSTEMROOT"]) / "System32"
    faites = []
    while manque := dll_manquantes(racine, python):
        for nom, qui in manque.items():
            if not (windows / nom).is_file():
                raise ValueError(f"{nom} manque au paquet et à cet ordinateur ; pour {qui[:3]}")
            shutil.copyfile(windows / nom, python / nom)
            faites.append(python / nom)
    return faites
