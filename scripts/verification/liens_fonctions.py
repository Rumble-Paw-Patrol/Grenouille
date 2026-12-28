"""Liens `fichier.py#L<n>` des fiches `FONCTIONS.md` du paquet `kit` et de ses tests (`tests/`) :
chacun doit pointer sur la définition qu'il cite (D13 de l'audit de portabilité : des
liens restés 80 à 120 lignes trop haut après des ajouts dans `service.py`).

Le nom cité est lu dans le texte du lien (« [`service._decide`](../service.py#L753) ») ou, si le
texte n'est que « fichier.py:N », dans les noms du titre de la fiche (« #### `aggregate(…)`
— [aggregate.py:24](aggregate.py#L24) ; `b` — […] ») ou dans les termes entre accents graves
accolés au lien (« (`nom`, [x.py:N](…)) », « `NOM` = 0,95 ([x.py:N](…)) »). Sa définition : `def`,
`class` ou une affectation en tête de ligne (`NOM = …`, `NOM: …`). Un lien dont le nom ne se lit
pas (nom suivi d'une phrase : le lien montre une ligne de code), ou n'est défini nulle part dans le
fichier lié, n'est pas jugé : après un ajout de lignes, le relire à la main. Un lien vers une ligne
vide ou hors du fichier est signalé.

    uv run python scripts/verification/liens_fonctions.py            # liste les liens décalés
    uv run python scripts/verification/liens_fonctions.py --corriger # les recale (n° et texte)

Après tout changement de code sous `kit/` ou `tests/`, lancer `--corriger` avant le commit : le
test qui le vérifie (`tests/interfaces/test_documentation.py`) n'est pas dans les tests ciblés de
`kit/`.
Code de sortie : 1 s'il reste des liens décalés ou dans le vide (sans --corriger), 0 sinon.
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

DEPOT = Path(__file__).resolve().parents[2]
PRIVEES = ("kit/exploration/inventaire.md",)  # suivie par le dépôt interne
LINK = re.compile(r"\[([^\]]*)\]\(([^)#\s]+\.py)#L(\d+)\)")
TICKED = re.compile(r"`([^`]+)`")
IDENT = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
# Ce qui peut séparer un nom de son lien : ponctuation, autres noms, « = valeur », « à la ligne ».
ACCOLE = re.compile(r"(?:[\s,(—–:-]|`[^`]*`|=[^\[`]{0,60}|est (?:maintenant )?à la ligne)*")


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
    lient des lignes ; hors d'un dépôt git, tous ceux de `kit/`. Fiches des tests :
    `tests/*/FONCTIONS.md`, lues sur le disque : le dépôt public ne les suit pas, et elles
    manquent sur un poste qui n'a que lui."""
    try:
        suivis = subprocess.run(
            ["git", "ls-files", "kit"], cwd=racine, capture_output=True, text=True, check=True
        ).stdout.split()
        chemins = [racine / p for p in [*suivis, *PRIVEES] if p.endswith(".md")]
    except (OSError, subprocess.CalledProcessError):
        chemins = list((racine / "kit").rglob("*.md"))
    chemins += (racine / "tests").glob("*/FONCTIONS.md")
    return sorted(p for p in chemins if p.is_file() and "#L" in p.read_text("utf-8"))


def _ident(terme: str) -> str | None:
    """« `service._decide` », « `f(a, b)` » → « _decide », « f »."""
    terme = terme.split("(")[0].strip().rsplit(".", 1)[-1]
    return terme if IDENT.fullmatch(terme) else None


def _noms(texte: str, avant: str) -> list[str]:
    """Noms que peut citer un lien hors d'un titre, du plus probable au moins probable : son texte
    entre accents graves (« [`service._decide`](…) ») ; sinon les termes entre accents graves qui
    lui sont accolés depuis le lien précédent, du plus proche au plus lointain : « `CONSTANTE`
    ([…](…)) », « (`a`, `b`, [x.py:N](…)) », « `NOM` = 0,95 ([x.py:N](…)) », « `NOM` = `x`, `y`
    ([…](…)) », « `f` est maintenant à la ligne [N](…) ». Un terme suivi d'une phrase avant le lien
    (« `validate` s'arrête après … ([names.py:133](…)) ») n'est pas pris : le lien montre alors une
    ligne de code, pas une définition."""
    termes = TICKED.findall(texte)
    if termes:
        nom = _ident(termes[0])
        return [nom] if nom else []
    depuis = re.split(r"\]\([^)]*\)", avant)[-1]
    accoles = [m.group(1) for m in TICKED.finditer(depuis) if ACCOLE.fullmatch(depuis[m.end() :])]
    return [n for n in (_ident(t) for t in reversed(accoles)) if n]


def _definitions(lignes: list[str], nom: str) -> list[int]:
    motif = re.compile(
        rf"^\s*(?:async\s+def|def|class)\s+{re.escape(nom)}\b|^{re.escape(nom)}\s*(?::[^=]*)?="
    )
    return [i + 1 for i, ligne in enumerate(lignes) if motif.search(ligne)]


def _jugements(fiche: Path, ligne: str, sources: dict[Path, list[str]]):
    """(début du lien dans la ligne, cible, nom, ligne citée, ligne de la définition) de chaque
    lien jugeable de `ligne`. Titre de fiche (« #### `a(…)`, `b(…)` — [x.py:1](…), [x.py:9](…) ») :
    un lien vaut s'il pointe sur la définition d'un des noms du titre ; sinon il est recalé sur
    celle du nom de même rang (autant de liens que de noms), sur la première du fichier (un seul
    lien pour plusieurs noms : l'usage des fiches), ou sur la plus proche qu'aucun autre lien du
    titre ne cite."""

    def defs_of(cible: Path, nom: str) -> list[int]:
        if cible not in sources:
            sources[cible] = cible.read_text("utf-8").splitlines()
        return _definitions(sources[cible], nom)

    matches = [m for m in LINK.finditer(ligne) if (fiche.parent / m.group(2)).is_file()]
    titre = ligne.startswith("#") and " — " in ligne
    if titre:
        tete = ligne.split(" — ", 1)[0]
        matches = [m for m in matches if m.start() > len(tete)]
        # noms de tout le titre, liens ôtés (« #### `a`, `b` — […], […] ; `c(…)` — […] »)
        fin = matches[-1].end() if matches else len(tete)
        noms = [n for n in (_ident(x) for x in TICKED.findall(LINK.sub("", ligne[:fin]))) if n]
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
                # un seul lien : « la plus proche » menait au second nom après un décalage
                seul = len(matches) == 1
                vraie, nom = min(libres, key=lambda x: x[0] if seul else abs(x[0] - cite))
            pris.add(vraie)
            yield m, cible, nom, cite, vraie
        return
    for m in matches:
        cible = (fiche.parent / m.group(2)).resolve()
        cite = int(m.group(3))
        noms = _noms(m.group(1), ligne[: m.start()])
        par_nom = [(n, d) for n in noms if (d := defs_of(cible, n))]
        if not par_nom:
            continue
        juste = next((n for n, d in par_nom if cite in d), None)
        if juste:  # la ligne citée définit un des noms de la proposition
            yield m, cible, juste, cite, cite
            continue
        nom, defs = par_nom[0]  # sinon le nom le plus proche défini dans le fichier lié
        yield m, cible, nom, cite, min(defs, key=lambda d: abs(d - cite))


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


def dans_le_vide(racine: Path = DEPOT) -> list[str]:
    """Liens, jugeables ou non, qui pointent sur une ligne vide ou au-delà de la fin du fichier
    lié : décalés à coup sûr, même quand le nom cité ne se lit pas (« fiche:n vers x.py#LN »)."""
    sources: dict[Path, list[str]] = {}
    out = []
    for fiche in fiches(racine):
        for n, ligne in enumerate(fiche.read_text("utf-8").splitlines(), start=1):
            for m in LINK.finditer(ligne):
                cible = (fiche.parent / m.group(2)).resolve()
                if not cible.is_file():
                    continue
                if cible not in sources:
                    sources[cible] = cible.read_text("utf-8").splitlines()
                k = int(m.group(3))
                if k > len(sources[cible]) or not sources[cible][k - 1].strip():
                    out.append(f"{fiche.relative_to(racine)}:{n} vers {m.group(2)}#L{k}")
    return out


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
    vides = dans_le_vide()
    for lien in vides:
        print(f"{lien} : ligne vide ou hors du fichier (nom cité illisible, à recaler à la main)")
    if vides:
        print(f"{len(vides)} liens dans le vide")
    return 1 if restes or vides else 0


if __name__ == "__main__":
    sys.exit(main())
