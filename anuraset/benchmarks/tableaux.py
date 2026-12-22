"""Rendu des tableaux de benchmark en images PNG, pour les `generer.py` des rapports.

Partie publique de `documentation/tableaux/generer.py` (dépôt interne), qui garde les données
des tableaux du projet et importe d'ici le rendu. Les `generer.py` des rapports l'importent sous
le nom `tableaux` : ceux d'`anuraset/benchmarks/` par le dossier parent, `generer_modele.py` en
remontant jusqu'à la racine du dépôt (rapport d'un détecteur sous `detecteurs/<Nom>/benchmarks/`).

Rendu avec Pillow et les polices DejaVu fournies par matplotlib (groupes `notebook` ou `app`) :
rien à télécharger. Les tableaux Markdown s'affichent mal dans Xcode : chaque tableau lourd
d'un rapport est rendu en PNG, lisible partout.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import matplotlib
from PIL import Image, ImageDraw, ImageFont

POLICES = Path(matplotlib.get_data_path()) / "fonts" / "ttf"

# Encre et surfaces : palette de référence du skill dataviz (clair).
FOND = "#fcfcfb"
ENCRE = "#0b0b0b"
ENCRE_2 = "#52514e"
ENCRE_3 = "#898781"
FILET = "#e1e0d9"
ENTETE = "#efeee9"
ZEBRE = "#f6f5f1"


def _teinte(hexa: str, part: float) -> str:
    """Couleur mêlée au blanc (part = part de la couleur)."""
    r, g, b = (int(hexa[i : i + 2], 16) for i in (1, 3, 5))
    return "#" + "".join(f"{round(255 - (255 - c) * part):02x}" for c in (r, g, b))


# Étiquettes des cellules : fond teinté + légende en bas de l'image. Le texte de la cellule dit
# toujours la même chose que la couleur (jamais la couleur seule).
ETIQUETTES = {
    "bon": (_teinte("#0ca30c", 0.18), "facile, déjà en place, à considérer"),
    "moyen": (_teinte("#fab219", 0.28), "moyen, à surveiller"),
    "dur": (_teinte("#d03b3b", 0.16), "difficile, écarté, risqué"),
    "ref": (_teinte("#52514e", 0.12), "référence"),
    "neuf": (_teinte("#2a6fdb", 0.13), "ajouté le 26/09/2026"),
    "neuf27": (_teinte("#0f9d9a", 0.16), "ajouté le 27/09/2026"),
    "attente": (_teinte("#8a5cd0", 0.13), "en discussion, pas programmé"),
    # Rapports de benchmark : écart apparié à la référence, significatif (Holm) et ≥ 0,02.
    "mieux": (_teinte("#0ca30c", 0.18), "meilleure que la référence (Holm, écart ≥ 0,02)"),
    "moins": (_teinte("#d03b3b", 0.16), "moins bonne que la référence (Holm, écart ≥ 0,02)"),
}


@dataclass
class C:
    """Cellule : texte et étiquette de couleur (clé de `ETIQUETTES`)."""

    texte: str
    etiquette: str | None = None


@dataclass
class Colonne:
    titre: str
    largeur: float  # part relative
    code: bool = False  # police à chasse fixe (noms de têtes, commandes)


@dataclass
class Section:
    colonnes: list[Colonne]
    lignes: list[list[str | C]]
    titre: str = ""
    etiquettes_lignes: dict[int, str] = field(default_factory=dict)  # ligne → étiquette


@dataclass
class Tableau:
    fichier: str
    titre: str
    sous_titre: str
    sections: list[Section]
    notes: list[str] = field(default_factory=list)
    largeur: int = 2000


# --- Rendu --------------------------------------------------------------------------------------


class Polices:
    def __init__(self, taille: int):
        def charge(nom: str, t: int) -> ImageFont.FreeTypeFont:
            return ImageFont.truetype(str(POLICES / nom), t)

        self.texte = charge("DejaVuSans.ttf", taille)
        self.gras = charge("DejaVuSans-Bold.ttf", taille)
        self.code = charge("DejaVuSansMono.ttf", taille - 1)
        self.code_gras = charge("DejaVuSansMono-Bold.ttf", taille - 1)
        self.petit = charge("DejaVuSans.ttf", taille - 3)
        self.titre = charge("DejaVuSans-Bold.ttf", taille + 12)
        self.section = charge("DejaVuSans-Bold.ttf", taille + 3)


def couper(texte: str, police: ImageFont.FreeTypeFont, largeur: float) -> list[str]:
    """Lignes de `texte` tenant dans `largeur` pixels (retours à la ligne gardés)."""
    lignes: list[str] = []
    for paragraphe in texte.split("\n"):
        courante = ""
        for mot in paragraphe.split(" "):
            essai = f"{courante} {mot}".strip()
            if police.getlength(essai) <= largeur:
                courante = essai
                continue
            if courante:
                lignes.append(courante)
            while police.getlength(mot) > largeur:  # mot trop long : coupé au caractère
                n = len(mot)
                while n > 1 and police.getlength(mot[:n]) > largeur:
                    n -= 1
                lignes.append(mot[:n])
                mot = mot[n:]
            courante = mot
        lignes.append(courante)
    return lignes


def lignes_cellule(
    texte: str, code: bool, premiere: bool, p: Polices, largeur: float
) -> list[tuple[str, ImageFont.FreeTypeFont, str]]:
    """(ligne, police, encre) d'une cellule. Colonne de code : le premier paragraphe est le nom
    (chasse fixe, gras), les suivants une précision (discrète, plus petite en 1re colonne)."""
    if not code:
        return [(ligne, p.texte, ENCRE) for ligne in couper(texte, p.texte, largeur)]
    nom, *reste = texte.split("\n")
    out = [(ligne, p.code_gras, ENCRE) for ligne in couper(nom, p.code_gras, largeur)]
    police = p.petit if premiere else p.texte
    for paragraphe in reste:
        out += [(ligne, police, ENCRE_2) for ligne in couper(paragraphe, police, largeur)]
    return out


def rendre(tableau: Tableau, taille: int = 19) -> Image.Image:
    p = Polices(taille)
    marge, pad, interligne = 36, 10, round(taille * 1.35)
    largeur_utile = tableau.largeur - 2 * marge

    y = marge
    titre_h = round((taille + 12) * 1.3)
    sous_titre = couper(tableau.sous_titre, p.texte, largeur_utile)
    y += titre_h + 6 + len(sous_titre) * interligne + 18
    mises_en_page = []
    for section in tableau.sections:
        total = sum(c.largeur for c in section.colonnes)
        largeurs = [largeur_utile * c.largeur / total for c in section.colonnes]
        section_h = round((taille + 3) * 1.5) if section.titre else 0
        entete = [
            couper(c.titre, p.gras, w - 2 * pad)
            for c, w in zip(section.colonnes, largeurs, strict=True)
        ]
        entete_h = max(len(e) for e in entete) * interligne + 2 * pad
        lignes = []
        for rang in section.lignes:
            cellules = []
            for j, cellule in enumerate(rang):
                c = cellule if isinstance(cellule, C) else C(cellule)
                code = section.colonnes[j].code
                texte = lignes_cellule(c.texte, code, j == 0, p, largeurs[j] - 2 * pad)
                cellules.append((c, texte))
            h = max(len(t) for _, t in cellules) * interligne + 2 * pad
            lignes.append((cellules, h))
        mises_en_page.append((section, largeurs, section_h, entete, entete_h, lignes))
        y += section_h + entete_h + sum(h for _, h in lignes) + 28
    etiquettes = sorted(
        {
            (cellule.etiquette if isinstance(cellule, C) else None)
            for s in tableau.sections
            for rang in s.lignes
            for cellule in rang
        }
        - {None},
        key=list(ETIQUETTES).index,
    )
    notes = [couper("• " + n, p.petit, largeur_utile) for n in tableau.notes]
    y += sum(len(n) for n in notes) * round((taille - 3) * 1.4) + (8 if notes else 0)
    y += (interligne + 14) if etiquettes else 0
    hauteur = y + marge

    image = Image.new("RGB", (tableau.largeur, hauteur), FOND)
    d = ImageDraw.Draw(image)
    y = marge
    d.text((marge, y), tableau.titre, font=p.titre, fill=ENCRE)
    y += titre_h + 6
    for ligne in sous_titre:
        d.text((marge, y), ligne, font=p.texte, fill=ENCRE_2)
        y += interligne
    y += 18
    for section, largeurs, section_h, entete, entete_h, lignes in mises_en_page:
        if section.titre:
            d.text((marge, y), section.titre, font=p.section, fill=ENCRE)
            y += section_h
        x = marge
        d.rectangle([marge, y, marge + largeur_utile, y + entete_h], fill=ENTETE)
        for w, texte in zip(largeurs, entete, strict=True):
            for k, ligne in enumerate(texte):
                d.text((x + pad, y + pad + k * interligne), ligne, font=p.gras, fill=ENCRE)
            x += w
        y += entete_h
        for i, (cellules, h) in enumerate(lignes):
            x = marge
            fond_ligne = ZEBRE if i % 2 else FOND
            for (c, texte), w in zip(cellules, largeurs, strict=True):
                fond = ETIQUETTES[c.etiquette][0] if c.etiquette else fond_ligne
                d.rectangle([x, y, x + w, y + h], fill=fond)
                for k, (ligne, police, encre) in enumerate(texte):
                    d.text((x + pad, y + pad + k * interligne), ligne, font=police, fill=encre)
                x += w
            d.line([marge, y + h, marge + largeur_utile, y + h], fill=FILET, width=1)
            y += h
        x = marge
        for w in largeurs[:-1]:  # filets verticaux discrets
            x += w
            d.line([x, y - sum(h for _, h in lignes), x, y], fill=FILET, width=1)
        y += 28
    for n in notes:
        for ligne in n:
            d.text((marge, y), ligne, font=p.petit, fill=ENCRE_2)
            y += round((taille - 3) * 1.4)
    if etiquettes:
        y += 8 + 6
        x = marge
        for cle in etiquettes:
            couleur, sens = ETIQUETTES[cle]
            d.rectangle([x, y + 2, x + 26, y + interligne - 4], fill=couleur, outline=FILET)
            d.text((x + 34, y), sens, font=p.petit, fill=ENCRE_2)
            x += 34 + p.petit.getlength(sens) + 36
    return image


def verifier(tableau: Tableau) -> None:
    for section in tableau.sections:
        for rang in section.lignes:
            if len(rang) != len(section.colonnes):
                raise ValueError(
                    f"{tableau.fichier} : {len(rang)} cellules au lieu de "
                    f"{len(section.colonnes)} dans {rang[0]!r}"
                )
            for cellule in rang:
                if isinstance(cellule, C) and cellule.etiquette not in (None, *ETIQUETTES):
                    raise ValueError(f"{tableau.fichier} : étiquette {cellule.etiquette!r}")

