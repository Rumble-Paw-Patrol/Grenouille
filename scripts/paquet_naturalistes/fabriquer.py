"""Fabrique l'application des naturalistes en un dossier à copier : Python, bibliothèques, code et
encodeurs, à ouvrir d'un double-clic sous Windows, sans installation ni internet.

    uv run --no-sync python scripts/paquet_naturalistes/fabriquer.py <dossier> [--encodeurs a,b]

`<dossier>` est créé ; il ne doit pas exister. Rien n'est téléchargé : Python et bibliothèques
viennent de cet ordinateur, les encodeurs des poids déjà là, qui ne sont que lus. Le contrôle
(`controle.py`) passe à la fin ; au moindre écart, le dossier est retiré et la commande échoue."""

from __future__ import annotations

import argparse
import csv
import io
import json
import os
import py_compile
import shutil
import subprocess
import sys
import tempfile
import time
from collections import Counter
from datetime import date
from pathlib import Path
from string import Template

sys.path.insert(0, str(Path(__file__).resolve().parent))

import bibliotheques  # noqa: E402
import code_utile  # noqa: E402
import controle  # noqa: E402
import encodeurs  # noqa: E402

RACINE = code_utile.RACINE
MODELE = Path(__file__).with_name("modele")
# Perch 2.0 seul : l'application n'en prend qu'un par projet, le premier, et sa licence est libre.
PAR_DEFAUT = ("perch_v2",)
NOMS = {"perch_v2": "Perch 2.0", "birdnet": "BirdNET 2.4", "birdnet_v3_0": "BirdNET 3.0"}
PLACE_MIN = 3 * 2**30  # libre sur le disque avant de commencer


class Paquet:
    """Le dossier en cours de fabrication, et l'origine de chaque fichier."""

    def __init__(self, dossier: Path) -> None:
        self.dossier = dossier
        self.origines: dict[str, str] = {}

    def noter(self, fichiers: list[Path] | Path, origine: str) -> None:
        for f in fichiers if isinstance(fichiers, list) else [fichiers]:
            self.origines[f.relative_to(self.dossier).as_posix()] = origine

    def ecrire(self, chemin: str, contenu: bytes, origine: str) -> Path:
        cible = self.dossier / chemin
        cible.parent.mkdir(parents=True, exist_ok=True)
        cible.write_bytes(contenu)
        self.noter(cible, origine)
        return cible

    def tailles(self) -> dict[str, int]:
        total: Counter[str] = Counter()
        for chemin, origine in self.origines.items():
            total[origine] += (self.dossier / chemin).stat().st_size
        return dict(total)


def version(racine: Path = RACINE) -> str:
    """La date du jour et le commit : deux paquets du même jour se distinguent."""
    fait = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=racine, text=True,
                          capture_output=True, check=False)  # fmt: skip
    return f"{date.today():%Y.%m.%d}-{fait.stdout.strip() or 'sans-depot'}"


def poids_par_defaut() -> Path:
    """Le dossier des poids que déclarent les réglages de cet ordinateur (`local.yaml`)."""
    from kit.core import detecteurs
    from kit.core.config import load_config, weights_dir

    for nom in detecteurs.list_detectors():
        try:
            dossier = weights_dir(load_config(detecteur=nom))
        except (OSError, ValueError, KeyError):
            continue
        if (dossier / "bacpipe").is_dir():
            return dossier
    raise SystemExit("Aucun dossier de poids trouvé : le donner avec --poids.")


def mettre_le_code(paquet: Paquet, choisis: tuple[str, ...]) -> list[str]:
    """Code et réglages ; rend les bibliothèques importées."""
    gardes, dehors = code_utile.choisir()
    for nom, source in gardes.items():
        texte = code_utile.retoucher(nom, source.read_text(encoding="utf-8"))
        chemin = f"moteur/code/{source.relative_to(RACINE).as_posix()}"
        paquet.ecrire(chemin, code_utile.alleger(texte).encode(), "code")
    for chemin, texte in code_utile.modele_de_projet().items():
        paquet.ecrire(f"moteur/code/{chemin}", texte.encode(), "code")
    fiches = {n: {"backend": "onnx", "batch_size": encodeurs.ENCODEURS[n].lot} for n in choisis}
    defaut = (RACINE / "config" / "default.yaml").read_text(encoding="utf-8")
    texte = code_utile.reglages(defaut, fiches)
    paquet.ecrire("moteur/code/config/default.yaml", texte.encode(), "code")
    print(f"code : {len(gardes)} modules sur {len(code_utile.modules())}", flush=True)
    return list(dehors)


def mettre_python(paquet: Paquet, importees: list[str]) -> dict[str, str]:
    python = paquet.dossier / "moteur" / "python"
    paquet.noter(bibliotheques.copier_python(python), "Python")
    gardees = bibliotheques.necessaires(importees)
    ou = python / "Lib" / "site-packages"
    for nom in gardees:
        paquet.noter(bibliotheques.copier_bibliotheque(nom, ou), f"bibliothèque {nom}")
    # Lu au démarrage par tout Python du paquet, y compris ceux que l'application lance.
    paquet.ecrire("moteur/python/Lib/site-packages/application.pth",
                  b"../../../code\n", "fabriqué : lanceur")  # fmt: skip
    ajoutees = bibliotheques.completer_dll(paquet.dossier, python)
    paquet.noter(ajoutees, "Microsoft Visual C++")
    print(f"bibliothèques : {len(gardees)} ; DLL de Microsoft ajoutées : "
          f"{', '.join(p.name for p in ajoutees) or 'aucune'}", flush=True)  # fmt: skip
    return gardees


def compiler(paquet: Paquet) -> None:
    """Compile d'avance chaque module : sans cela, un dossier en lecture seule recompilerait tout à
    chaque ouverture. Aucun chemin d'ici n'y est gardé, et la date du fichier n'y compte pas : une
    clé USB l'arrondit."""
    python = paquet.dossier / "moteur" / "python"
    for chemin, origine in list(paquet.origines.items()):
        source = paquet.dossier / chemin
        if source.suffix != ".py" or "/lib2to3/" in chemin:
            continue
        court = chemin.removeprefix("moteur/")
        try:
            fait = py_compile.compile(
                str(source), dfile=court, doraise=True,
                invalidation_mode=py_compile.PycInvalidationMode.UNCHECKED_HASH,
            )  # fmt: skip
        except (py_compile.PyCompileError, UnicodeDecodeError, ValueError):
            if source.is_relative_to(python):  # un modèle de fichier, que rien n'importe
                continue
            raise
        paquet.noter(Path(fait), origine)


def mettre_les_encodeurs(
    paquet: Paquet, choisis: tuple[str, ...], poids: Path, travail: Path
) -> None:
    for nom in choisis:
        pret = encodeurs.preparer(nom, poids, travail)
        dit = encodeurs.comparer(nom, pret, poids)
        print(f"{nom} : {dit['fenetres']} fenêtres d'essai, cosinus minimal "
              f"{dit['cosinus_min']:.7f}{', identique' if dit['identique'] else ''}",
              flush=True)  # fmt: skip
        cible = paquet.dossier / "moteur" / "encodeurs" / "encoder" / nom
        cible.mkdir(parents=True)
        for f in ("model.onnx", "manifest.json"):
            shutil.copyfile(pret / f, cible / f)
            paquet.noter(cible / f, f"encodeur {nom}")


def licences(gardees: dict[str, str], choisis: tuple[str, ...]) -> str:
    sans_texte = [n for n in gardees if not bibliotheques.textes_de_licence(n)]
    lignes = [
        "LICENCES DE CE QUE CONTIENT L'APPLICATION",
        "",
        "Recopié des fichiers présents à la fabrication, sans interprétation. À lire avant toute "
        "distribution.",
        "",
        "Encodeurs (dossier encodeurs)",
        *(
            f"- {NOMS[n]} : {encodeurs.ENCODEURS[n].licence.split(' (DECISIONS')[0]}"
            for n in choisis
        ),
        "",
        "Python (dossier python) : licence dans python\\LICENSE.txt",
        "",
        "Programmes joints, sous leur propre licence",
        "- msvcp140.dll, vcruntime140.dll, vcomp140.dll et voisines (dossier python) : Microsoft "
        "Visual C++ Redistributable, conditions de Microsoft",
        "- libsndfile (dossier _soundfile_data des bibliothèques) : texte dans son fichier COPYING",
        "- bibliothèques de calcul de numpy et de scipy : textes à la fin de leur fichier LICENSE",
        "",
        "Bibliothèques (dossier python\\Lib\\site-packages) ; le texte de la licence est "
        "dans le dossier .dist-info de chacune, sauf mention contraire",
        *(
            f"- {n} {v} : {bibliotheques.licence(n)}"
            + (" ; TEXTE ABSENT de son dossier .dist-info" if n in sans_texte else "")
            for n, v in gardees.items()
        ),
    ]
    return "\r\n".join(lignes) + "\r\n"


def _mo(octets: int) -> str:
    return f"{octets / 1e6:.0f} Mo" if octets < 1e9 else f"{octets / 1e9:.1f} Go".replace(".", ",")


def finir(paquet: Paquet, gardees: dict[str, str], choisis: tuple[str, ...], dit: str) -> None:
    """Lanceurs, notice, version, puis l'inventaire de tout ce qui précède."""
    crlf = {".cmd", ".txt"}
    texte = licences(gardees, choisis)
    paquet.ecrire("moteur/LICENCES.txt", b"\xef\xbb\xbf" + texte.encode(), "fabriqué : notice")
    taille = _mo(sum(paquet.tailles().values()))
    mots = {"version": dit, "taille": taille, "encodeurs": " et ".join(NOMS[n] for n in choisis)}
    for source in sorted(MODELE.iterdir()):
        if not source.is_file():
            continue
        contenu = source.read_text(encoding="utf-8")
        if source.name == "LISEZMOI.txt":
            contenu = "\ufeff" + Template(contenu).substitute(mots)
        if source.suffix in crlf:
            contenu = contenu.replace("\n", "\r\n")
        if source.suffix == ".py":
            contenu = code_utile.alleger(contenu)
        ou = "moteur/" if source.suffix == ".py" else ""
        paquet.ecrire(f"{ou}{source.name}", contenu.encode(), "fabriqué : lanceur")
    moteur = len("moteur/")
    long = max(len(c) - moteur for c in paquet.origines if c.startswith("moteur/"))
    fiche = {"version": dit, "encodeurs": list(choisis), "chemin_le_plus_long": long}
    paquet.ecrire("moteur/VERSION.json", json.dumps(fiche, indent=1).encode(), "fabriqué : notice")
    tampon = io.StringIO()
    table = csv.writer(tampon, lineterminator="\n")
    table.writerow(["chemin", "origine", "octets", "empreinte"])
    for chemin, origine in sorted(paquet.origines.items()):
        f = paquet.dossier / chemin
        table.writerow([chemin, origine, f.stat().st_size, controle.empreinte(f)])
    (paquet.dossier / controle.CONTENU).write_text(tampon.getvalue(), encoding="utf-8")


def fabriquer(dossier: Path, choisis: tuple[str, ...], poids: Path, dit: str) -> dict[str, int]:
    """Fabrique et contrôle ; rend la taille de chaque partie. Au moindre écart, rien n'est laissé
    et `SystemExit` dit lequel."""
    # Le chemin écrit et sa cible : dans le dépôt, un lien (data/) mène à un disque de données.
    ecrit, dossier = Path(os.path.abspath(dossier)), Path(dossier).resolve()
    if ecrit.is_relative_to(RACINE) or dossier.is_relative_to(RACINE.resolve()):
        raise SystemExit("Le paquet se fabrique hors du dépôt : choisir un autre dossier.")
    if dossier.exists():
        raise SystemExit(f"{dossier} existe déjà : choisir un dossier neuf.")
    if inconnus := set(choisis) - set(encodeurs.ENCODEURS):
        raise SystemExit(f"Encodeurs inconnus : {sorted(inconnus)} ({list(encodeurs.ENCODEURS)})")
    noms = controle.lire_noms()  # avant le long travail, que ce contrôle rendrait inutile
    if manques := controle.manques(noms):
        raise SystemExit("Paquet non fabriqué. " + "\n".join(manques) + "\nIl faut un poste qui a "
                         "aussi le dépôt interne ou la base.")  # fmt: skip
    dossier.parent.mkdir(parents=True, exist_ok=True)
    if shutil.disk_usage(dossier.parent).free < PLACE_MIN:
        raise SystemExit("Il faut 3 Go libres pour fabriquer le paquet.")
    paquet = Paquet(dossier)
    try:
        with tempfile.TemporaryDirectory(prefix="paquet_naturalistes_") as travail:
            importees = mettre_le_code(paquet, choisis)
            mettre_les_encodeurs(paquet, choisis, poids, Path(travail))
        gardees = mettre_python(paquet, importees)
        finir(paquet, gardees, choisis, dit)
        compiler(paquet)
        finir(paquet, gardees, choisis, dit)  # les tailles et l'inventaire, avec les compilés
        ecarts = controle.controler(dossier, noms)
        if ecarts:
            raise SystemExit("Le paquet contient ce qu'il ne doit pas contenir :\n  "
                             + "\n  ".join(ecarts[:40]) + f"\n{len(ecarts)} écarts.")  # fmt: skip
        print(f"contrôle : {len(paquet.origines)} fichiers, aucun écart ; "
              f"{controle.bilan(dossier, noms)}", flush=True)  # fmt: skip
    except BaseException:
        shutil.rmtree(dossier, ignore_errors=True)
        raise
    return paquet.tailles()


def main(argv: list[str] | None = None) -> int:
    for sortie in (sys.stdout, sys.stderr):
        sortie.reconfigure(encoding="utf-8", errors="replace")
    lire = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    lire.add_argument("dossier", type=Path)
    lire.add_argument(
        "--encodeurs",
        default=",".join(PAR_DEFAUT),
        help=f"parmi {', '.join(encodeurs.ENCODEURS)} ; le premier sert",
    )
    lire.add_argument("--poids", type=Path, help="dossier des poids (défaut : celui des réglages)")
    args = lire.parse_args(argv)
    choisis = tuple(dict.fromkeys(n.strip() for n in args.encodeurs.split(",") if n.strip()))
    if not choisis:
        raise SystemExit("Il faut au moins un encodeur.")
    debut = time.monotonic()
    try:
        tailles = fabriquer(args.dossier, choisis, args.poids or poids_par_defaut(), version())
    except (ValueError, encodeurs.EncodeurRefuse) as erreur:
        raise SystemExit(f"Paquet non fabriqué. {erreur}") from erreur
    for origine, octets in sorted(tailles.items(), key=lambda x: -x[1]):
        if octets > 5e6:
            print(f"{octets / 1e6:8.1f} Mo  {origine}")
    print(f"{sum(tailles.values()) / 1e6:8.1f} Mo  en tout, {time.monotonic() - debut:.0f} s")
    print(f"Paquet prêt : {args.dossier.resolve()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
