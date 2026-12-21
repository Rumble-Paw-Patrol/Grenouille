"""Liens `fichier.py#L<n>` des fiches `FONCTIONS.md` du paquet `kit` : chacun doit pointer sur la
définition qu'il cite (D13 de l'audit de portabilité : des liens restés 80 à 120 lignes trop haut
après des ajouts dans `service.py`).

Le nom cité est lu dans le texte du lien (« [`service._decide`](../service.py#L753) ») ou, si le
texte n'est que « fichier.py:N », dans le dernier terme entre accents graves qui le précède sur la
ligne (« #### `aggregate_recording(…)` — [aggregate.py:24](aggregate.py#L24) »). Sa définition :
`def`, `class` ou une affectation en tête de ligne (`NOM = …`, `NOM: …`). Un lien dont le nom ne
se lit pas, ou n'est défini nulle part dans le fichier lié, n'est pas jugé.

    uv run python scripts/verification/liens_fonctions.py            # liste les liens décalés
    uv run python scripts/verification/liens_fonctions.py --corriger # les recale (n° et texte)

Code de sortie : 1 s'il reste des liens décalés (sans --corriger), 0 sinon.
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

DEPOT = Path(__file__).resolve().parents[2]
LINK = re.compile(r"\[([^\]]*)\]\(([^)#\s]+\.py)#L(\d+)\)")
TICKED = re.compile(r"`([^`]+)`")
IDENT = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")


@dataclass
class Lien:
    fiche: Path
    ligne: int  # ligne de la fiche (1…)
    cible: Path
    nom: str
    cite: int  # ligne du lien
    vraie: int | None  # ligne de la définition (None : introuvable)


def fiches(racine: Path = DEPOT) -> list[Path]:
    """Fiches du paquet : les `.md` de `kit/` suivis par git (pas un chantier non suivi) qui
    lient des lignes ; hors d'un dépôt git, tous ceux de `kit/`."""
    try:
        suivis = subprocess.run(
            ["git", "ls-files", "kit"], cwd=racine, capture_output=True, text=True, check=True
        ).stdout.split()
        chemins = [racine / p for p in suivis if p.endswith(".md")]
    except (OSError, subprocess.CalledProcessError):
        chemins = list((racine / "kit").rglob("*.md"))
    return sorted(p for p in chemins if p.is_file() and "#L" in p.read_text("utf-8"))


def _ident(terme: str) -> str | None:
    """« `service._decide` », « `f(a, b)` » → « _decide », « f »."""
    terme = terme.split("(")[0].strip().rsplit(".", 1)[-1]
    return terme if IDENT.fullmatch(terme) else None


def _nom(texte: str, avant: str) -> str | None:
    """Nom cité par un lien hors d'un titre : son texte entre accents graves, sinon le dernier
    terme entre accents graves juste avant lui (« `CONSTANTE` ([…](…)) »)."""
    termes = TICKED.findall(texte)
    if not termes:
        reste = avant.rstrip(" (—–-:")
        if not reste.endswith("`"):
            return None
        termes = TICKED.findall(reste)[-1:]
    return _ident(termes[0]) if termes else None


def _definitions(lignes: list[str], nom: str) -> list[int]:
    motif = re.compile(
        rf"^\s*(?:async\s+def|def|class)\s+{re.escape(nom)}\b|^{re.escape(nom)}\s*(?::[^=]*)?="
    )
    return [i + 1 for i, ligne in enumerate(lignes) if motif.search(ligne)]


def _jugements(fiche: Path, ligne: str, sources: dict[Path, list[str]]):
    """(début du lien dans la ligne, cible, nom, ligne citée, ligne de la définition) de chaque
    lien jugeable de `ligne`. Titre de fiche (« #### `a(…)`, `b(…)` — [x.py:1](…), [x.py:9](…) ») :
    un lien vaut s'il pointe sur la définition d'un des noms du titre ; sinon il est recalé sur
    celle du nom de même rang (autant de liens que de noms), ou sur la plus proche qu'aucun autre
    lien du titre ne cite."""

    def defs_of(cible: Path, nom: str) -> list[int]:
        if cible not in sources:
            sources[cible] = cible.read_text("utf-8").splitlines()
        return _definitions(sources[cible], nom)

    matches = [m for m in LINK.finditer(ligne) if (fiche.parent / m.group(2)).is_file()]
    titre = ligne.startswith("#") and " — " in ligne
    if titre:
        tete = ligne.split(" — ", 1)[0]
        noms = [n for n in (_ident(x) for x in TICKED.findall(tete)) if n]
        matches = [m for m in matches if m.start() > len(tete)]
        cites = {int(m.group(3)) for m in matches}
        pris: set[int] = set()
        for rang, m in enumerate(matches):
            cible = (fiche.parent / m.group(2)).resolve()
            cite = int(m.group(3))
            par_nom = {n: defs_of(cible, n) for n in noms}
            juste = next((n for n, d in par_nom.items() if cite in d), None)
            if juste:
                yield m, cible, juste, cite, cite
                continue
            if len(matches) == len(noms) and par_nom[noms[rang]]:
                nom = noms[rang]
                vraie = min(par_nom[nom], key=lambda d: abs(d - cite))
            else:
                libres = [(d, n) for n, ds in par_nom.items() for d in ds if d not in cites | pris]
                if not libres:
                    continue
                vraie, nom = min(libres, key=lambda x: abs(x[0] - cite))
            pris.add(vraie)
            yield m, cible, nom, cite, vraie
        return
    for m in matches:
        cible = (fiche.parent / m.group(2)).resolve()
        nom = _nom(m.group(1), ligne[: m.start()])
        defs = defs_of(cible, nom) if nom else []
        if not defs:
            continue
        cite = int(m.group(3))
        vraie = cite if cite in defs else min(defs, key=lambda d: abs(d - cite))
        yield m, cible, nom, cite, vraie


def liens(racine: Path = DEPOT) -> list[Lien]:
    """Tous les liens jugeables des fiches, avec la ligne de leur définition."""
    sources: dict[Path, list[str]] = {}
    out: list[Lien] = []
    for fiche in fiches(racine):
        for n, ligne in enumerate(fiche.read_text("utf-8").splitlines(), start=1):
            for _, cible, nom, cite, vraie in _jugements(fiche, ligne, sources):
                out.append(Lien(fiche, n, cible, nom, cite, vraie))
    return out


def decales(racine: Path = DEPOT) -> list[Lien]:
    return [lien for lien in liens(racine) if lien.vraie != lien.cite]


def corriger(racine: Path = DEPOT) -> int:
    """Recale chaque lien décalé : `#L<n>` et, s'il y est, le « fichier.py:<n> » du texte."""
    total = 0
    sources: dict[Path, list[str]] = {}
    for fiche in fiches(racine):
        lignes = fiche.read_text("utf-8").split("\n")
        change = False
        for i, ligne in enumerate(lignes):
            faits = [(m, vraie) for m, _, _, cite, vraie in _jugements(fiche, ligne, sources)
                     if vraie != cite]
            for m, vraie in sorted(faits, key=lambda x: -x[0].start()):
                texte = re.sub(rf"(\.py:){m.group(3)}\b", rf"\g<1>{vraie}", m.group(1))
                ligne = ligne[: m.start()] + f"[{texte}]({m.group(2)}#L{vraie})" + ligne[m.end() :]
            if faits:
                lignes[i], change, total = ligne, True, total + len(faits)
        if change:
            fiche.write_text("\n".join(lignes), "utf-8", newline="\n")
    return total


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--corriger", action="store_true", help="recaler les liens décalés")
    args = parser.parse_args(argv)
    if args.corriger:
        print(f"{corriger()} liens recalés")
        return 0
    restes = decales()
    for lien in restes:
        print(
            f"{lien.fiche.relative_to(DEPOT)}:{lien.ligne} : {lien.nom} lié en L{lien.cite}, "
            f"défini en L{lien.vraie} ({lien.cible.relative_to(DEPOT)})"
        )
    print(f"{len(restes)} liens décalés")
    return 1 if restes else 0


if __name__ == "__main__":
    sys.exit(main())
