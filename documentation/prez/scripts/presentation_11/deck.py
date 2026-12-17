# ruff: noqa: E501
"""Présentation n° 11 : suivi de mi-parcours du 17 décembre 2026, le plan d'attaque (13 diapos).

    uv run python documentation/prez/scripts/presentation_10/chiffres.py      # si le JSON manque
    uv run --with python-pptx python documentation/prez/scripts/presentation_11/deck.py [sortie.pptx]

Plan : `documentation/prez/plan-prez-11-mi-parcours.md` (validé par Léonard). Charte et aides de la
n° 10 (verts, or, Cambria et Calibri, pastille de rubrique, rail des parties, Morphose). Tout est
dessiné en formes PowerPoint, hormis l'image du titre : les schémas se retouchent à la main.

Lit, sans rien recalculer dans la base :
- `rapports/presentation_10/chiffres.json` : positifs par site et par niveau du test (règle « dernière
  version de chaque écoute, intervalle encore valable d'A. blanci sûr ») ;
- `scripts/structure_acoustique/resultats/{point1_parts,point2_pluie,campagnes}.csv` : deux premiers
  résultats de l'étude de structure acoustique, points d'écoute par campagne ;
- `documentation/prez/figures/titre.png`.
Les intervalles du rappel (diapo 8) sont calculés ici (Wilson, 1927).

Retouches de Léonard du 17/12 reprises (v2) : phrase de la diapo 2, diapo des erreurs retirée (on regarde
vers l'avenir), sa réflexion sur le site et l'ambiance sonore en diapo 3.

Les schémas des diapos 5, 8, 10 et 11 n'ont pas de données : ils le disent. Références vérifiées le
17/12/2026 : Roberts et al. 2017 (Ecography 40, 913-929), Wood et Kahl 2024 (Journal of Ornithology
165, 777-782). Léonard retouche les .pptx à la main : ne jamais écrire par-dessus, changer de nom."""

from __future__ import annotations

import csv
import json
import math
import sys
from pathlib import Path

from lxml import etree
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Inches, Pt

DEPOT = Path(__file__).resolve().parents[4]
PREZ = DEPOT / "documentation" / "prez"
FIG = PREZ / "figures"
SORTIE = Path(sys.argv[1]) if len(sys.argv) > 1 else PREZ / "presentation_11_suivi_v2.pptx"
K = json.loads((DEPOT / "rapports" / "presentation_10" / "chiffres.json").read_text(encoding="utf-8"))
ETUDE = DEPOT / "scripts" / "structure_acoustique" / "resultats"

DARK, DARK2, INK, MUTED, SAGE = "0E2A24", "173D34", "1B2A24", "5B6B63", "A7BFB2"
PALE, PALER, GOLD, TEAL, TERRA, GOLD_DARK = "E4EEE8", "F3F7F4", "E9B44C", "2A7F72", "C8553D", "9A6B0F"
NS = {"p": "http://schemas.openxmlformats.org/presentationml/2006/main",
      "mc": "http://schemas.openxmlformats.org/markup-compatibility/2006",
      "p14": "http://schemas.microsoft.com/office/powerpoint/2010/main",
      "p159": "http://schemas.microsoft.com/office/powerpoint/2015/09/main"}

prs = Presentation()
prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
BLANK = prs.slide_layouts[6]
PAGE = [1]  # la diapo de titre est la n° 1 : le numéro affiché est celui de PowerPoint
PARTIES = ["Bilan", "Généraliser", "Plan d'annotation v2", "Évaluation", "Pistes", "Suite"]


def fr(x, d=0):
    """Nombre à la française : espace fine insécable dans les milliers, virgule décimale."""
    return f"{x:,.{d}f}".replace(",", " ").replace(".", ",")


def pct(x, d=1):
    return fr(100 * x, d) + " %"


def rgb(h):
    return RGBColor.from_string(h)


def box(s, x, y, w, h, fill, radius=None, line=None, shape=None, name=None, lw=1):
    kind = shape or (MSO_SHAPE.ROUNDED_RECTANGLE if radius else MSO_SHAPE.RECTANGLE)
    sh = s.shapes.add_shape(kind, Inches(x), Inches(y), Inches(max(w, 0.001)), Inches(max(h, 0.001)))
    if name:
        sh.name = name
    if radius and kind == MSO_SHAPE.ROUNDED_RECTANGLE:
        sh.adjustments[0] = radius
    if fill is None:
        sh.fill.background()
    else:
        sh.fill.solid()
        sh.fill.fore_color.rgb = rgb(fill)
    if line:
        sh.line.color.rgb = rgb(line)
        sh.line.width = Pt(lw)
    else:
        sh.line.fill.background()
    sh.shadow.inherit = False
    sh.text_frame.text = ""
    return sh


def dot(s, x, y, d, fill, name=None, line=None):
    return box(s, x, y, d, d, fill, shape=MSO_SHAPE.OVAL, name=name, line=line)


def R(text, **kw):
    return (text, kw)


def P(*runs, size=18, color=INK, bold=False, after=6, align="l", font="Calibri", line=None):
    return dict(runs=runs, size=size, color=color, bold=bold, after=after, align=align, font=font, line=line)


def text(s, x, y, w, h, paras, anchor="t", name=None):
    tb = s.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    if name:
        tb.name = name
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = {"t": MSO_ANCHOR.TOP, "m": MSO_ANCHOR.MIDDLE, "b": MSO_ANCHOR.BOTTOM}[anchor]
    if isinstance(paras, (str, dict)):
        paras = [paras]
    for k, p in enumerate(paras):
        if isinstance(p, str):
            p = P(p)
        para = tf.paragraphs[0] if k == 0 else tf.add_paragraph()
        para.alignment = {"l": PP_ALIGN.LEFT, "c": PP_ALIGN.CENTER, "r": PP_ALIGN.RIGHT}[p["align"]]
        para.space_after = Pt(p["after"])
        if p["line"]:
            para.line_spacing = p["line"]
        for r in p["runs"]:
            t, kw = (r, {}) if isinstance(r, str) else r
            run = para.add_run()
            # jamais coupé entre deux lignes : le nom de l'espèce, ni un signe double seul en début de ligne
            for a, b in (("A. blanci", "A. blanci"), (" ?", " ?"), (" ;", " ;"), (" %", " %"), (" »", " »"), ("« ", "« ")):
                t = t.replace(a, b)
            run.text = t
            f = run.font
            f.name = kw.get("font", p["font"])
            f.size = Pt(kw.get("size", p["size"]))
            f.bold = kw.get("bold", p["bold"])
            f.italic = kw.get("italic", False)
            f.color.rgb = rgb(kw.get("color", p["color"]))
    return tb


def puce(*runs, color=TEAL, size=16, after=7, **kw):
    """Une puce : un carré de couleur, puis le texte."""
    return P(R("■  ", color=color, size=size - 6), *runs, size=size, after=after, **kw)


def notes(s, txt):
    s.notes_slide.notes_text_frame.text = "\n".join(" ".join(x.split()) for x in txt.strip().split("\n"))


def morph(s, ms=1100):
    """Transition Morphose (par objet) ; un PowerPoint plus ancien fait un fondu."""
    xml = (f'<mc:AlternateContent xmlns:mc="{NS["mc"]}" xmlns:p="{NS["p"]}">'
           f'<mc:Choice xmlns:p159="{NS["p159"]}" xmlns:p14="{NS["p14"]}" Requires="p159">'
           f'<p:transition spd="slow" p14:dur="{ms}"><p159:morph option="byObject"/></p:transition>'
           f'</mc:Choice><mc:Fallback><p:transition spd="slow"><p:fade/></p:transition></mc:Fallback>'
           "</mc:AlternateContent>")
    clr = s._element.find(qn("p:clrMapOvr"))
    el = etree.fromstring(xml)
    if clr is not None:
        clr.addnext(el)
    else:
        s._element.append(el)


def code(s, modules):
    """Badges CODE en haut à droite : le premier module le plus à droite."""
    x = 12.73
    for m in modules:
        w = 0.094 * len(m) + 0.24
        x -= w
        box(s, x, 0.4, w, 0.32, "FFFFFF", radius=0.2, line=SAGE)
        text(s, x, 0.4, w, 0.32, P(m, size=10.5, color=DARK, bold=True, font="Consolas", align="c", after=0), anchor="m")
        x -= 0.1
    text(s, x - 0.62, 0.4, 0.62, 0.32, P("CODE", size=9, color=MUTED, bold=True, align="r", after=0), anchor="m")


def rail(s, k, sombre=False):
    """Les six parties en bas de la diapo ; un curseur or sous la partie en cours (il glisse en Morphose)."""
    w = 1.9
    for j, nom in enumerate(PARTIES):
        x = 0.6 + j * w
        courante = j == k
        c = (GOLD if courante else "557A6E") if sombre else (TEAL if courante else SAGE)
        text(s, x, 6.96, w - 0.1, 0.22, P(f"{j + 1} · {nom}", size=10.5, color=c, bold=courante, after=0))
        box(s, x, 7.215, w - 0.1, 0.03, DARK2 if sombre else PALE)
    if k is not None:
        box(s, 0.6 + k * w, 7.2, w - 0.1, 0.06, GOLD, name="!!curseur")


def content(k, titre, modules=(), page=True, ms=1100):
    """Diapo de contenu de la partie k (0 à 5) : pastille, titre, badges CODE, rail, numéro de page."""
    s = prs.slides.add_slide(BLANK)
    s.background.fill.solid()
    s.background.fill.fore_color.rgb = rgb("FFFFFF")
    rubrique = f"{k + 1} · {PARTIES[k].upper()}"
    w = 0.085 * len(rubrique) + 0.34
    box(s, 0.6, 0.4, w, 0.32, PALE, name="!!rub")
    text(s, 0.6, 0.4, w, 0.32, P(rubrique, size=10.5, color=TEAL, bold=True, align="c", after=0), anchor="m", name="!!rubt")
    text(s, 0.6, 0.85, 12.13, 0.8, P(titre, size=28 if len(titre) <= 66 else 24, color=INK, bold=True, font="Cambria", line=0.95, after=0), name="Titre")
    if modules:
        code(s, modules)
    rail(s, k)
    PAGE[0] += page
    text(s, 12.33, 6.98, 0.4, 0.25, P(str(PAGE[0]), size=10, color=SAGE, align="r", after=0))
    morph(s, ms)
    return s


def card(s, x, y, w, h, paras, bar=TEAL, fill=PALER, pad=0.3, anchor="t", name=None):
    box(s, x, y, w, h, fill, radius=0.05, name=name)
    box(s, x, y + 0.1, 0.07, h - 0.2, bar, name=name + "b" if name else None)
    return text(s, x + pad, y + 0.16, w - pad - 0.2, h - 0.3, paras, anchor=anchor, name=name + "t" if name else None)


def arrow(s, x1, y1, x2, y2, color=SAGE, width=2.25):
    c = s.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
    c.line.color.rgb = rgb(color)
    c.line.width = Pt(width)
    ln = c.line._get_or_add_ln()
    ln.append(ln.makeelement(qn("a:tailEnd"), {"type": "triangle", "w": "med", "len": "med"}))
    return c


def chip(s, x, y, w, h, t, fill, color="FFFFFF", size=13, name=None):
    box(s, x, y, w, h, fill, radius=0.3, name=name)
    text(s, x, y, w, h, P(t, size=size, color=color, bold=True, align="c", after=0), anchor="m", name=name + "t" if name else None)


def methode(s, x, y, w, t, h=0.5):
    """Ligne « méthode » : effectif, loi ou référence, limite."""
    text(s, x, y, w, h, P(R("MÉTHODE  ", bold=True, color=TEAL, size=10.5), t, size=12.5, color=MUTED, after=0, line=0.95))


def wilson(k, n, z=1.96):
    """Intervalle de confiance à 95 % d'une proportion (Wilson, 1927)."""
    p, d = k / n, 1 + z * z / n
    c, h = (p + z * z / (2 * n)) / d, z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return c - h, c + h


def lire_csv(nom):
    with open(ETUDE / nom, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


# ---------------------------------------------------------------- chiffres
PREV = {r["niveau"]: r for r in K["test_prevalence"]["niveau"]}
N1, N2, N3 = PREV["niveau1"], PREV["niveau2"], PREV["niveau3"]
LOTS = {r["site"]: r for r in K["lots_bruts"]["site"]}
TEST = {r["site"]: r for r in K["test_prevalence"]["site"]}
S2023 = ("Kaw", "Molokoi", "Tresor")
ent_n, ent_pos = sum(r["extraits"] for r in LOTS.values()), sum(r["pos"] for r in LOTS.values())
test_n, test_pos = sum(r["n"] for r in PREV.values()), sum(r["pos"] for r in PREV.values())
ecoutes, positifs = ent_n + test_n, ent_pos + test_pos
pos_2023 = sum(LOTS[s]["pos"] + TEST[s]["pos"] for s in S2023)
n_2026, pos_2026 = N1["n"] + N2["n"], N1["pos"] + N2["pos"]
corpus = round(K["base"]["recordings"], -3)
CIBLE = 60
PARTS = {(r["encodeur"].split("-")[0], r["niveau"]): float(r["part"]) for r in lire_csv("point1_parts.csv") if r["sous_ensemble"] == "2026"}
ENC = [("perch_v2", "Perch 2.0"), ("birdnet", "BirdNET 2.4"), ("birdnet_v3_0", "BirdNET+ 3.0.1")]
camp = [PARTS[e, "campagne"] for e, _ in ENC]
MAT = {("mai" if r["campagne"].endswith("mai") or "05" in r["campagne"] else "janvier"): int(r["points"])
       for r in lire_csv("campagnes.csv") if r["campagne"].startswith("Mataroni")}


def de_a(v):
    a, b = round(100 * min(v)), round(100 * max(v))
    return f"{a} %" if a == b else f"{a} à {b} %"


# ======================================================================== 1 · titre
s = prs.slides.add_slide(BLANK)
s.background.fill.solid()
s.background.fill.fore_color.rgb = rgb(DARK)
s.shapes.add_picture(str(FIG / "titre.png"), Inches(8.6), 0, Inches(4.733), Inches(7.5))
pastille = "STAGE ONF GUYANE · SUIVI N°6"
w = 0.09 * len(pastille) + 0.3
box(s, 0.6, 0.55, w, 0.36, DARK2, name="!!rub")
text(s, 0.6, 0.55, w, 0.36, P(pastille, size=11, color="FFFFFF", bold=True, align="c", after=0), anchor="m", name="!!rubt")
text(s, 0.6, 1.2, 7.7, 1.2, P("Mi-parcours : le plan d'attaque", size=38, color="FFFFFF", bold=True, font="Cambria", after=0, line=0.95))
text(s, 0.6, 2.1, 7.7, 0.5, P("Détection automatique d'", R("Anomaloglossus blanci", italic=True), size=20, color=SAGE, font="Cambria", after=0))
text(s, 0.6, 3.1, 7.7, 0.4, P("Léonard Laplace-Palette · 17 décembre 2026", size=16, color=GOLD, bold=True, after=0))
for j, nom in enumerate(PARTIES):
    x, y = 0.6 + (j % 2) * 3.85, 4.15 + (j // 2) * 0.8
    box(s, x, y, 3.7, 0.66, DARK2, radius=0.12)
    text(s, x + 0.22, y, 0.45, 0.66, P(str(j + 1), size=24, color=GOLD, bold=True, font="Cambria", after=0), anchor="m")
    text(s, x + 0.72, y, 2.9, 0.66, P(nom, size=17, color="FFFFFF", after=0), anchor="m")
morph(s)
notes(s, """
Bonjour. Je suis à la moitié de mon stage, et demain je pars deux semaines en congé. Je n'ai donc presque pas de résultat à vous montrer aujourd'hui. Je veux vous montrer la direction que je prends pour les dix semaines qui restent.
Six parties : le bilan. Ce que veut dire « généraliser » pour notre détecteur. Le nouveau plan d'annotation. La façon de juger un modèle. Deux pistes pour l'améliorer. Et le calendrier, avec ce que j'attends de vous.
N'hésitez pas à m'interrompre.
""")

# ======================================================================== 2 · bilan
s = content(0, "La chaîne existe de bout en bout, mais le test ne mesure presque rien en 2026")
etapes = [
    (f"≈ {fr(corpus)}", "enregistrements inventoriés et contrôlés"),
    ("3", "encodeurs passés sur tout le corpus : Perch 2.0, BirdNET 2.4, BirdNET+ 3.0.1"),
    (fr(ecoutes), f"écoutes annotées : {ent_n} extraits de 30 secondes, {test_n} enregistrements de 2 minutes"),
    ("3", "prototypes de détecteur, déjà comparés à BlanciNet"),
]
for j, (gros, t) in enumerate(etapes):
    x = 0.6 + j * 3.08
    box(s, x, 1.85, 2.89, 1.75, PALER, radius=0.06)
    text(s, x + 0.22, 1.95, 2.5, 0.65, P(gros, size=30, bold=True, color=TEAL, font="Cambria", after=0), anchor="m")
    text(s, x + 0.22, 2.62, 2.5, 0.95, P(t, size=14, after=0, line=0.95))
    if j < 3:
        arrow(s, x + 2.9, 2.72, x + 3.07, 2.72, width=1.75)
# phrase de Léonard (17/12), reprise telle quelle
text(s, 0.6, 3.85, 12.13, 0.4, P(f"MAIS : peu d’enregistrements où l'on entend A. blanci, dans les {test_n} du jeu de test", size=17, bold=True, color=TERRA, after=0), anchor="m")
lignes = [
    ("Stations de 2023", N3, "les seules où l'on peut mesurer un rappel (la part des chants retrouvés)"),
    ("Points d'écoute de 2026, hors RNRT", N1, "trop peu pour mesurer un rappel"),
    ("RNRT (2026)", N2, "aucun positif : on ne peut y compter que les fausses alertes"),
]
for j, (nom, r, dit) in enumerate(lignes):
    y = 4.45 + j * 0.68
    text(s, 0.6, y, 3.35, 0.5, P(nom, size=15, bold=True, after=0), anchor="m")
    long = 3.6
    box(s, 4.05, y + 0.1, long, 0.3, PALE, radius=0.3)
    if r["pos"]:
        box(s, 4.05, y + 0.1, max(long * r["pos"] / r["n"], 0.12), 0.3, GOLD, radius=0.3)
    text(s, 7.85, y, 1.45, 0.5, P(R(str(r["pos"]), bold=True, size=20, font="Cambria", color=INK if r["pos"] else TERRA), R(f"  sur {r['n']}", color=MUTED), size=14, after=0), anchor="m")
    text(s, 9.35, y, 3.38, 0.5, P(dit, size=12.5, color=MUTED, after=0, line=0.92), anchor="m")
methode(s, 0.6, 6.55, 12.13, "un enregistrement est positif s'il porte au moins un chant sûr, dans la dernière version de son écoute.", h=0.3)
notes(s, f"""
Commençons par ce qui est acquis. Environ {fr(corpus)} enregistrements sont inventoriés et contrôlés. Trois encodeurs, c'est-à-dire trois réseaux déjà entraînés qui transforment le son en nombres, sont passés sur tout le corpus. J'ai annoté {ecoutes} écoutes. Et trois prototypes de détecteur existent, je vous les ai montrés la semaine dernière.
Donc la chaîne marche d'un bout à l'autre. Ce qui manque, c'est un jeu de test qui mesure quelque chose.
Regardez les trois barres. Dans les stations de 2023, {N3['pos']} enregistrements positifs sur {N3['n']} : là, on peut mesurer la part des chants qu'un détecteur retrouve, ce qu'on appelle le rappel. Dans les points d'écoute de 2026 hors RNRT, {N1['pos']} sur {N1['n']}. À RNRT, aucun sur {N2['n']}.
En 2026, cela fait {pos_2026} positifs sur {n_2026} enregistrements écoutés. Or les données de 2026 sont celles qui ressemblent aux prochaines campagnes. C'est donc là qu'il faut mesurer, et on ne le peut pas.
""")

# ======================================================================== 3 · réflexion de Léonard
# Chaîne de pensée de Léonard (17/12), resserrée pour la diapo et reprise presque mot pour mot dans les notes.
s = content(1, "Faut-il séparer les données par lieu ou par ambiance sonore ?")
XL, XR2, WC, HC = 0.6, 7.53, 5.2, 1.5
for x, nom, c in ((XL, "LE LIEU", TEAL), (XR2, "LE SON", GOLD_DARK)):
    text(s, x, 1.66, WC, 0.3, P(nom, size=13, bold=True, color=c, align="c", after=0), anchor="m")
pensees = [
    (XL, 2.02, TEAL, "FFFFFF", "Je sépare les données par site", "Cela contrôle l'origine des sons, pas leur ambiance sonore. Et Trésor, Kaw, RNRT, Patawa et CDR forment un continuum : comment vraiment les séparer ?"),
    (XR2, 2.02, GOLD, DARK, "Et si un site était une ambiance sonore ?", "Le lieu n'est pas dans les données elles-mêmes. Ce qui différencie deux enregistrements, c'est le son et seulement le son."),
    (XL, 3.74, TEAL, "FFFFFF", "Mais on prospecte par forêt", "On ne pose pas un enregistreur par ambiance sonore : sur le terrain, on ne la connaît pas. Un site reste un jeu de données."),
    (XR2, 3.74, GOLD, DARK, "L'ambiance sonore sert à vérifier", "Le jeu de test couvre-t-il des ambiances distinctes ? Le détecteur tient-il sur une ambiance qu'il n'a jamais entendue ?"),
]
for j, (x, y, c, enc, t, d) in enumerate(pensees):
    box(s, x, y, WC, HC, PALER, radius=0.06, line=c, lw=1.25)
    dot(s, x + 0.2, y + 0.5, 0.5, c)
    text(s, x + 0.2, y + 0.5, 0.5, 0.5, P(str(j + 1), size=18, bold=True, color=enc, font="Cambria", align="c", after=0), anchor="m")
    text(s, x + 0.92, y + 0.06, WC - 1.1, HC - 0.12, [P(t, size=17, bold=True, after=3), P(d, size=14, after=0, line=0.95)], anchor="m")
arrow(s, 5.88, 2.77, 7.45, 2.77)
text(s, 5.85, 2.42, 1.6, 0.3, P("une idée", size=12.5, color=MUTED, align="c", after=0), anchor="m")
arrow(s, 7.45, 3.45, 5.88, 4.05)
text(s, 5.88, 3.1, 1.3, 0.5, P("d'un autre côté", size=12.5, color=MUTED, after=0, line=0.9), anchor="m")
arrow(s, 5.88, 4.6, 7.45, 4.6)
text(s, 5.85, 4.65, 1.6, 0.3, P("alors", size=12.5, color=MUTED, align="c", after=0), anchor="m")
box(s, 0.6, 5.46, 12.13, 1.3, DARK, radius=0.08)
dot(s, 0.85, 5.86, 0.5, GOLD)
text(s, 0.85, 5.86, 0.5, 0.5, P("5", size=18, bold=True, color=DARK, font="Cambria", align="c", after=0), anchor="m")
text(s, 1.6, 5.5, 10.9, 1.22, [
    P("Le jeu de test doit être représentatif du terrain", size=20, bold=True, color="FFFFFF", font="Cambria", after=3),
    P("On tolère entre l'entraînement et le test une dépendance du même ordre qu'entre l'entraînement et le terrain. Cela se mesure sur nos plus de 100 000 enregistrements, et à chaque nouveau jeu de données.", size=14.5, color="DCE9E2", after=0, line=0.95)], anchor="m")
notes(s, """
Avant de parler du nouveau plan, je vous déroule la réflexion qui m'y a mené.
Un. Jusqu'ici, je sépare l'entraînement et le test par site, par métadonnées. C'est une approximation, pas une garantie d'indépendance acoustique. Je contrôle l'origine des données, pas l'ambiance sonore. D'ailleurs, la réserve Trésor est une enclave dans la réserve de Kaw. Trésor et Kaw en 2023, RNRT, Patawa Est, Patawa Ouest et CDR en 2026 forment un continuum géographique. Comment vraiment les séparer ?
Deux. Je me suis donc dit qu'un site devrait plutôt être défini par son ambiance sonore. Il n'est nullement question du lieu dans les données elles-mêmes : ce qui les différencie, c'est le son et seulement le son. Ce serait un changement de paradigme complet.
Trois. D'un autre côté, les futures campagnes se décident par forêt. On ne place pas des enregistreurs par ambiance sonore, c'est une information qu'on n'a pas sur le terrain. C'est là que le mot « site » s'est éclairci pour moi : un site est un jeu de données, mais les données se groupent par ambiance sonore.
Quatre. L'ambiance sonore garde donc un rôle : vérifier. Est-ce que l'entraînement et le test couvrent des ambiances distinctes ? Est-ce que le détecteur reste bon sur une ambiance, un groupe de sons qui se ressemblent, qu'on lui a cachée ?
Cinq, ma conclusion. Créer un jeu de test pour mesurer la généralisation, ce n'est pas respecter religieusement l'indépendance des données. C'est le découper pour qu'il soit représentatif du terrain. On tolère une certaine dépendance entre l'entraînement et le test, si elle est du même ordre de grandeur qu'entre l'entraînement et le terrain. Et ça se mesure : on a déjà plus de 100 000 enregistrements.
Une limite : notre corpus n'est qu'un échantillon du terrain. Une forêt vraiment nouvelle peut être plus loin que tout ce qu'on a. À chaque nouveau jeu de données, on regardera donc où il tombe sur la carte des sons, pour anticiper ce que vaudra le détecteur dessus.
Les trois diapos suivantes reprennent ces idées une par une.
""")

# ======================================================================== 4 · site
s = content(1, "Le mot « site » avait deux sens : un lieu sur la carte, et un groupe de données")
CAMPAGNES = {r["campagne"]: r for r in lire_csv("campagnes.csv")}


def pts(prefixe):
    """Points d'écoute de la seule campagne dont le nom commence par `prefixe`."""
    (r,) = [r for k, r in CAMPAGNES.items() if k.startswith(prefixe)]
    return int(r["points"])


def groupe(s, x, y, w, h, nom, quand, n, coul):
    """Un groupe de données : son nom, sa période, un rond par point d'écoute."""
    box(s, x, y, w, h, "FFFFFF", radius=0.08, line=coul, lw=1.5)
    text(s, x + 0.12, y + 0.05, w - 0.2, 0.45, [P(nom, bold=True, size=14, after=0, line=0.9), P(quand, color=MUTED, size=11.5, after=0, line=0.9)])
    par_ligne = int((w - 0.24) / 0.088)
    for i in range(n):
        dot(s, x + 0.12 + (i % par_ligne) * 0.088, y + 0.56 + (i // par_ligne) * 0.1, 0.07, coul)
    text(s, x + 0.12, y + h - 0.29, w - 0.2, 0.25, P(f"{n} points d'écoute", size=11.5, color=MUTED, after=0), anchor="m")


XG4, WG4, XD4, WD4 = 0.6, 4.6, 6.75, 5.98
text(s, XG4, 1.62, WG4, 0.34, P(R("SENS 1  ", color=MUTED), "UN LIEU SUR LA CARTE", size=13, bold=True, color=TEAL, after=0), anchor="m")
text(s, XD4, 1.62, WD4, 0.34, P(R("SENS 2  ", color=MUTED), "UN GROUPE DE DONNÉES", size=13, bold=True, color=GOLD_DARK, after=0), anchor="m")
# le continuum de Kaw : une carte schématique à gauche, six groupes de données à droite
box(s, XG4, 2.0, WG4, 2.5, "CFE3D8", shape=MSO_SHAPE.OVAL)
text(s, 2.2, 2.08, 1.4, 0.3, P("Kaw", size=16, bold=True, color=DARK, align="c", after=0), anchor="m")
box(s, 1.95, 2.5, 2.0, 1.3, "8FBFB1", shape=MSO_SHAPE.OVAL, line="FFFFFF", lw=1.5)
text(s, 1.95, 2.56, 2.0, 0.5, [P("Trésor", size=14, bold=True, color=DARK, align="c", after=0, line=0.9), P("enclave", size=11, color=DARK, align="c", after=0, line=0.9)], anchor="m")
for x, y, w, h, nom, c in ((2.4, 3.1, 1.1, 0.55, "RNRT", TEAL), (0.8, 2.95, 1.05, 0.6, "CDR", "5FA397"), (3.95, 2.62, 1.12, 0.6, "Patawa\nOuest", "5FA397"), (3.85, 3.35, 1.12, 0.6, "Patawa\nEst", "5FA397")):
    box(s, x, y, w, h, c, shape=MSO_SHAPE.OVAL, line="FFFFFF", lw=1.5)
    text(s, x, y, w, h, [P(li, size=11.5, bold=True, color="FFFFFF", align="c", after=0, line=0.85) for li in nom.split("\n")], anchor="m")
text(s, 1.9, 3.95, 2.0, 0.3, P("un seul continuum", size=13, bold=True, color=DARK, align="c", after=0), anchor="m")
SIX = [("Kaw", "2023, un an", "Kaw 2023"), ("Trésor", "2023, un an", "Tr"), ("CDR", "déc. 2025", "CDR"),
       ("Patawa Ouest", "janv. 2026", "PatawaOuest"), ("RNRT", "févr. 2026", "RNRT"), ("Patawa Est", "févr. 2026", "PatawaEst")]
for j, (nom, quand, cle) in enumerate(SIX):
    n = sum(int(r["points"]) for k, r in CAMPAGNES.items() if k.replace(" ", "").startswith(cle.replace(" ", "")))
    groupe(s, XD4 + (j % 3) * 2.02, 2.0 + (j // 3) * 1.28, 1.94, 1.2, nom, quand, n, TEAL)
# Mataroni : une forêt, deux groupes de données
box(s, XG4, 4.68, WG4, 1.12, "F3DDB0", shape=MSO_SHAPE.OVAL)
text(s, XG4, 4.68, WG4, 1.12, [P("Mataroni", size=16, bold=True, color=DARK, align="c", after=0), P("une seule forêt", size=13, bold=True, color=DARK, align="c", after=0)], anchor="m")
groupe(s, XD4, 4.64, 3.7, 1.2, "Mataroni", "janvier 2026", pts("Mataroni 2026-01"), "C98F2B")
groupe(s, XD4 + 3.78, 4.64, 2.2, 1.2, "Mataroni", "mai 2026", pts("Mataroni 2026-05"), "C98F2B")
for y, n, c in ((2.75, "6", TEAL), (4.74, "2", "C98F2B")):
    text(s, 5.28, y, 1.39, 0.5, P(n, size=32, bold=True, color=c, font="Cambria", align="c", after=0), anchor="m")
    text(s, 5.28, y + 0.5, 1.39, 0.25, P("groupes de données", size=10.5, color=MUTED, align="c", after=0), anchor="m")
    arrow(s, 5.35, y + 0.86, 6.62, y + 0.86, color=c)
# les deux mots de la suite
box(s, 0.6, 5.98, 12.13, 0.84, DARK, radius=0.1)
text(s, 0.85, 5.98, 11.65, 0.84, [
    P("Dans la suite, deux mots différents : ", R("la forêt", color=GOLD, bold=True), " pour le lieu, ", R("la campagne de pose", color=GOLD, bold=True), " pour le groupe de données.", size=16, bold=True, color="FFFFFF", after=2),
    P("Une campagne : des enregistreurs posés en même temps dans une forêt, une semaine environ. C'est ainsi que les prochaines données arriveront.", size=13, color="DCE9E2", after=0)], anchor="m")
text(s, 0.6, 4.4, 2.2, 0.24, P("schéma, positions non exactes", size=10.5, color=MUTED, after=0), anchor="m")
notes(s, f"""
Je précise maintenant le vocabulaire, parce que j'utilisais le mot « site » dans deux sens, et que ces deux sens ne se superposent pas.
À gauche, le premier sens : un lieu sur la carte. À droite, le deuxième : un groupe de données, des enregistreurs qui ont tourné ensemble. Chaque petit rond est un point d'écoute, c'est-à-dire un enregistreur, à un endroit, pendant une campagne.
En haut, Kaw. Trésor est une enclave dans la réserve de Kaw, RNRT est à Trésor, et Patawa et CDR sont dans le même ensemble. Sur la carte, c'est un seul continuum. Dans mes données, ce sont six groupes, que je traitais comme six sites bien séparés.
En bas, l'inverse. Mataroni est une seule forêt, mais on y est allé deux fois : en janvier 2026, avec {MAT['janvier']} points d'écoute, puis en mai, avec {MAT['mai']}. Je les comptais comme un seul site. Pourtant ce n'est pas la même saison, donc pas le même fond sonore. L'étude que je vous montre dans deux diapos le confirme : d'un passage à l'autre, les sons de Mataroni se ressemblent à peine plus que ceux de deux sites différents.
Dans la suite, j'emploie donc deux mots. La forêt, c'est le lieu. La campagne de pose, c'est le groupe de données. Et les prochaines données arriveront par campagne.
Le schéma de gauche n'est pas une vraie carte : il me manque les coordonnées de pose de 2026, j'y reviens à la fin.
""")

# ======================================================================== 5 · généraliser
s = content(1, "Un bon jeu de test ressemble au terrain qui nous attend, même s'il n'est pas parfaitement indépendant")
text(s, 0.6, 1.95, 12.13, 0.4, P(R("Généraliser", bold=True, color=TEAL), ", c'est rester bon sur les données qu'on recevra. Cela pose deux questions différentes :", size=17, after=0), anchor="m")
for x, n, t, d in ((0.6, "1", "Une nouvelle campagne dans une forêt connue", "Le cœur du stage : les prochaines prospections à Mataroni."),
                   (6.77, "2", "Une nouvelle forêt", "Plus tard : des forêts que le détecteur n'a jamais entendues.")):
    box(s, x, 2.5, 5.96, 1.05, PALER, radius=0.06)
    dot(s, x + 0.2, 2.77, 0.5, GOLD)
    text(s, x + 0.2, 2.77, 0.5, 0.5, P(n, size=18, bold=True, color=DARK, font="Cambria", align="c", after=0), anchor="m")
    text(s, x + 0.95, 2.53, 4.85, 1.0, [P(t, size=16.5, bold=True, after=2), P(d, size=13.5, color=MUTED, after=0)], anchor="m")
# schéma : distance à l'entraînement
box(s, 0.6, 3.75, 7.75, 2.68, "FFFFFF", radius=0.03, line=PALE)
text(s, 0.8, 3.83, 7.3, 0.3, P("À QUELLE DISTANCE DE L'ENTRAÎNEMENT FAUT-IL TESTER ?  ", R("schéma, sans données", bold=False, color=MUTED), size=11, bold=True, color=TEAL, after=0), anchor="m")
box(s, 4.05, 4.25, 1.95, 1.3, PALE, radius=0.08)
text(s, 4.05, 4.28, 1.95, 0.3, P("le terrain futur", size=12.5, bold=True, color=TEAL, align="c", after=0), anchor="m")
arrow(s, 0.95, 5.1, 8.1, 5.1, color=MUTED, width=1.75)
dot(s, 0.85, 4.9, 0.4, TEAL)
text(s, 0.75, 4.5, 1.5, 0.35, P("entraînement", size=12.5, bold=True, color=TEAL, after=0), anchor="m")
for x, t, d, coul in ((2.65, "trop facile", "le score est flatteur", TERRA), (5.02, "juste", "le score annonce la réalité", GOLD), (7.2, "trop dur", "le score est pessimiste", TERRA)):
    box(s, x - 0.15, 4.95, 0.3, 0.3, coul, shape=MSO_SHAPE.DIAMOND)
    text(s, x - 1.1, 5.6, 2.2, 0.6, [P(f"test {t}", size=13.5, bold=True, color=GOLD_DARK if coul == GOLD else TERRA, align="c", after=0), P(d, size=12, color=MUTED, align="c", after=0)])
text(s, 8.65, 3.8, 4.08, 2.63, [
    puce(R("La règle : ", bold=True), "la ressemblance entre l'entraînement et le test doit être du même ordre que celle entre l'entraînement et le terrain.", size=14, line=0.95),
    puce(R("Elle se mesure : ", bold=True), f"nous avons déjà plus de {fr(math.floor(corpus / 1e5) * 1e5)} enregistrements pour comparer.", size=14, line=0.95),
    puce(R("L'ambiance sonore ", bold=True), "(pluie, heure, insectes) reste un second axe, pour vérifier la robustesse.", size=14, after=0, line=0.95),
], anchor="m")
methode(s, 0.6, 6.53, 12.13, "validation par blocs pour des données structurées dans l'espace et le temps (Roberts et al. 2017). Limite : notre corpus n'est qu'un échantillon du terrain futur.", h=0.3)
notes(s, """
Alors, qu'est-ce que ça veut dire, « généraliser » ? C'est rester bon sur les données qu'on recevra. Et il y a deux cas.
Premier cas : une nouvelle campagne dans une forêt qu'on connaît. C'est Mataroni, c'est le cœur du stage. Deuxième cas : une forêt que le détecteur n'a jamais entendue. C'est pour plus tard. Ce sont deux questions différentes, il faut deux mesures.
Je me suis longtemps demandé s'il fallait un jeu de test parfaitement indépendant de l'entraînement. Ma réponse aujourd'hui est non : il faut un jeu de test qui ressemble au terrain.
Regardez le schéma. Si le test est trop proche de l'entraînement, le score est flatteur. C'est le cas si je mets deux enregistrements du même point d'écoute des deux côtés. Si le test est trop loin, le score est pessimiste. Le bon test est à la même distance que le terrain.
Et cette distance se mesure. Les encodeurs transforment chaque son en une liste de nombres, on peut donc calculer à quel point deux sons se ressemblent. On le fera sur tout le corpus, avant de figer le test.
L'ambiance sonore, c'est-à-dire la pluie, l'heure, les insectes, j'ai pensé en faire la définition d'un site. J'y ai renoncé, parce qu'on ne pose pas des enregistreurs par ambiance sonore, on les pose par forêt. Mais je la garde pour vérifier que le détecteur est robuste.
""")

# ======================================================================== 6 · étude
s = content(1, "Avant de redécouper, je mesure ce qui fait que deux sons se ressemblent", ["structure_acoustique/partition.py"])
text(s, 0.6, 1.72, 7.5, 0.62, [P("À quel point deux sons diffèrent-ils, selon ce qu'ils partagent ?", size=17, bold=True, after=1), P("0 % : identiques. 100 % : aussi différents que deux sons de deux campagnes différentes.", size=13, color=MUTED, after=0)])
PARTAGE = [
    ("le même enregistrement", "à quelques secondes d'écart", ("fenetre",)),
    ("le même jour", "au même point d'écoute", ("fenetre", "enregistrement")),
    ("le même point d'écoute", "un autre jour", ("fenetre", "enregistrement", "jour")),
    ("la même campagne", "un autre point d'écoute", ("fenetre", "enregistrement", "jour", "point")),
    ("rien", "deux campagnes différentes", ("fenetre", "enregistrement", "jour", "point", "campagne")),
]
XB, WB, PAS = 2.95, 1.2, 1.76
for c, (_, nom) in enumerate(ENC):
    text(s, XB + c * PAS, 2.5, 1.6, 0.3, P(nom, size=13, bold=True, color=TEAL, after=0), anchor="m")
text(s, 0.6, 2.5, 2.3, 0.3, P("Les deux sons partagent…", size=12.5, color=MUTED, after=0), anchor="m")
ECART = {e: [sum(PARTS[e, n] for n in niveaux) for _, _, niveaux in PARTAGE] for e, _ in ENC}
for j, (quoi, detail, _) in enumerate(PARTAGE):
    y = 2.86 + j * 0.53
    if j % 2 == 0:
        box(s, 0.5, y, 7.72, 0.53, PALER)
    text(s, 0.6, y, 2.3, 0.53, [P(quoi, size=14, bold=True, after=0, line=0.9), P(detail, size=11.5, color=MUTED, after=0, line=0.9)], anchor="m")
    for c, (e, _) in enumerate(ENC):
        v, x = ECART[e][j], XB + c * PAS
        box(s, x, y + 0.14, WB, 0.25, PALE)
        box(s, x, y + 0.14, WB * v, 0.25, SAGE if j == 4 else GOLD if j == 0 else TEAL)
        text(s, x + WB + 0.05, y, 0.5, 0.53, P(f"{100 * v:.0f} %", size=12, bold=True, after=0), anchor="m")
instant = [ECART[e][0] for e, _ in ENC]
text(s, 0.6, 5.62, 7.5, 0.88, [
    puce(R(f"Deux instants d'un même enregistrement diffèrent déjà de {de_a(instant)}", bold=True), " : même lieu, même heure, seul l'instant change.", color=GOLD, size=14.5, after=3, line=0.95),
    puce(R(f"Changer de campagne n'ajoute que {de_a(camp)}.", bold=True), " Le lieu compte, sans tout expliquer.", size=14.5, after=0, line=0.95),
], anchor="m")
PLUIE = [1 - float(r["gagne"]) for r in lire_csv("point2_pluie.csv") if (r["meme_point"], r["autre_site"], r["tranche_egale"], r["delai_min"]) == ("calme", "pluie", "False", "tous")]
assert len(PLUIE) == 3
card(s, 8.4, 1.8, 4.33, 2.2, [
    P("La pluie l'emporte sur le lieu", size=17, bold=True, color=GOLD_DARK, after=4),
    P("Un son sous la pluie ressemble plus à la pluie d'un autre site qu'à son propre point d'écoute au calme, ", R(f"dans {de_a(PLUIE)} des cas.", bold=True), size=14.5, after=4, line=0.95),
    P("303 paires ; pluie repérée par Perch 2.0, pas encore vérifiée à l'oreille.", size=12, color=MUTED, after=0, line=0.95)], bar=GOLD, anchor="m")
card(s, 8.4, 4.15, 4.33, 2.3, [
    P("Ce qu'il reste à mesurer", size=17, bold=True, color=TEAL, after=5),
    puce(R("Le coût pour le détecteur", bold=True), " quand on écarte un point d'écoute, puis une campagne", size=14, after=4, line=0.95),
    puce(R("La distance au terrain : ", bold=True), "le test est-il aussi loin de l'entraînement que le reste du corpus ?", size=14, after=4, line=0.95),
    puce(R("L'enregistreur : ", bold=True), "laisse-t-il une trace ?", size=14, after=0, line=0.95)], anchor="m")
methode(s, 0.6, 6.55, 12.13, "191 points d'écoute de 2026, 9 campagnes, 30 444 fenêtres ; partage de la variance des embeddings. Limite : décrit le paysage sonore, pas le chant.", h=0.3)
notes(s, f"""
Pour sortir de l'intuition, je mesure. C'est la seule diapo avec des résultats, et ils sont tout frais.
L'encodeur transforme chaque fenêtre de son, quelques secondes, en une liste de nombres : l'embedding. Deux sons qui se ressemblent ont des embeddings proches. J'ai pris des sons de 2026 deux par deux, et j'ai regardé à quel point ils diffèrent, selon ce qu'ils ont en commun.
On lit de haut en bas. Première ligne : deux fenêtres du même enregistrement, à quelques secondes d'écart. Elles diffèrent déjà de {de_a(instant)}, selon l'encodeur. Même lieu, même heure, même enregistreur : ce qui change, c'est ce qui se passe à cet instant.
Puis on leur retire des points communs un par un. Un autre enregistrement du même jour. Un autre jour. Un autre point d'écoute. Et en bas, deux campagnes différentes : c'est notre référence, 100 %.
Ce que j'en retiens : le plus gros de la différence apparaît avant même de changer d'endroit. Passer d'une campagne à une autre n'ajoute que {de_a(camp)}. Le lieu compte, mais il n'explique pas tout.
À droite, la question de l'ambiance sonore, testée sur la pluie. Je prends un enregistrement sous la pluie. À quoi ressemble-t-il le plus : au même point d'écoute, une demi-heure à une heure avant ou après, au calme ? Ou à un autre site, sous la pluie ? Réponse : à l'autre site sous la pluie, dans {de_a(PLUIE)} des cas. L'ambiance sonore l'emporte sur le lieu.
Deux précautions. La pluie est repérée automatiquement par Perch, je ne l'ai pas vérifiée à l'oreille. Et tout cela décrit le paysage sonore, pas le chant de la grenouille. Ce que cela coûte au détecteur reste à mesurer : c'est la suite de l'étude, et c'est ce qui décidera du découpage.
Si on vous demande : quand il pleut des deux côtés, c'est le même point d'écoute qui gagne, dans 74 à 92 % des cas. Le lieu ne disparaît donc pas.
""")

# ======================================================================== 7 · plan v2
s = content(2, "Le plan v2 garde la répartition des points d'écoute et change la façon de choisir les écoutes")
COL = [(0.6, 2.75), (3.45, 4.1), (7.65, 5.08)]
for (x, w), t, f, c in zip(COL, ("", "Plan v1, en octobre", "Plan v2, en janvier"), (None, PALE, TEAL), (INK, INK, "FFFFFF"), strict=True):
    if t:
        box(s, x, 1.85, w, 0.42, f, radius=0.12)
        text(s, x, 1.85, w, 0.42, P(t, size=15, bold=True, color=c, align="c", after=0), anchor="m")
rangs = [
    ("Présence de l'espèce", "supposée", "vérifiée d'abord : fiches de site, puis quelques écoutes guidées par point d'écoute", True),
    ("Points d'écoute", "répartis au sort entre entraînement et test, avant toute écoute", "répartition gardée : jamais un point d'écoute des deux côtés", False),
    ("Écoutes du test", f"tirées au sort sans détecteur : {N1['pos']} positifs sur {N1['n']} en 2026, hors RNRT", "tirées au sort selon le score d'un détecteur (diapo suivante)", True),
    ("RNRT", "site nouveau, pour mesurer le rappel", "site sans positif, pour compter les fausses alertes", True),
    ("Écoutes déjà faites", f"{ecoutes} écoutes", "toutes gardées, plus environ 150 enregistrements dans le test", False),
    ("Entraînement", "tiré au sort, par point d'écoute et par heure", "complété par les sons proches des chants connus (positive mining) et par les sons qui trompent le détecteur", True),
]
for j, (t, a, b, change) in enumerate(rangs):
    y = 2.37 + j * 0.69
    box(s, 0.6, y, 12.13, 0.62, PALER if j % 2 == 0 else "FFFFFF")
    text(s, COL[0][0] + 0.15, y, COL[0][1] - 0.2, 0.62, P(t, size=15, bold=True, after=0), anchor="m")
    text(s, COL[1][0] + 0.1, y, COL[1][1] - 0.2, 0.62, P(a, size=13.5, color=MUTED, after=0, line=0.93), anchor="m")
    box(s, COL[2][0], y + 0.08, 0.06, 0.46, GOLD if change else SAGE)
    text(s, COL[2][0] + 0.2, y, COL[2][1] - 0.3, 0.62, P(b, size=13.5, bold=change, after=0, line=0.93), anchor="m")
methode(s, 0.6, 6.58, 12.13, "en or, ce qui change. Les écoutes choisies sans tirage au sort vont à l'entraînement, jamais au test. Limite : il faut savoir où l'espèce est présente en 2026.", h=0.3)
notes(s, f"""
Voici le nouveau plan d'annotation, comparé à l'ancien. En or, ce qui change.
Première ligne, la plus importante : avant, j'avais supposé la présence de l'espèce. Maintenant, on la vérifie d'abord. Avec vous, par les fiches de site : une page par site, qui réunit ce que disent les données, les documents, et ce que vous savez du terrain. Puis par quelques écoutes guidées à chaque point d'écoute.
Deuxième ligne : la répartition des points d'écoute entre l'entraînement et le test était saine. Elle avait été tirée au sort avant toute écoute. Je la garde.
Troisième ligne : ce qui change, c'est le choix des écoutes. Quand l'espèce est rare, un tirage au hasard n'en trouve presque pas : {N1['pos']} positifs sur {N1['n']}. Je vous montre la solution à la diapo suivante.
RNRT change de rôle. Les {ecoutes} écoutes déjà faites sont toutes gardées.
Et pour l'entraînement, on est beaucoup plus libre. On peut demander au modèle de nous proposer des sons proches des chants qu'on connaît : c'est ce qu'on appelle le positive mining. Et des sons qui le trompent, pour qu'il apprenne à ne plus les confondre. Mais ces écoutes-là ne vont jamais dans le test.
""")

# ======================================================================== 8 · strates de score
s = content(2, "Pour trouver des positifs sans fausser la mesure, on tire au sort dans des tranches de score")
text(s, 0.6, 1.8, 7.3, 0.6, P("Un prototype donne un score à chaque enregistrement. On tire ensuite au sort dans trois tranches, pas seulement dans les meilleurs scores.", size=14.5, after=0, line=0.95))
strates = [("Score haut", "on écoute beaucoup", 11, 8, 5, "chaque positif compte pour peu", TEAL), ("Score moyen", "on écoute un peu", 22, 5, 1, "chaque positif compte davantage", "5FA397"), ("Score bas", "on écoute quelques-uns", 33, 3, 0, "chaque positif compterait beaucoup", SAGE)]
y = 2.5
for nom, quoi, n, tires, chant, poids, coul in strates:
    h = 0.42 + 0.3 * math.ceil(n / 11)
    h = max(h, 0.98)
    box(s, 0.6, y, 7.3, h, PALER, radius=0.05)
    box(s, 0.6, y + 0.08, 0.07, h - 0.16, coul)
    text(s, 0.85, y, 1.9, h, [P(nom, size=15.5, bold=True, after=0), P(quoi, size=12.5, color=MUTED, after=0)], anchor="m")
    haut = 0.3 * math.ceil(n / 11)
    pris = {round(i * n / tires) for i in range(tires)}
    vus = 0
    for i in range(n):
        ecoute = i in pris
        c = "FFFFFF"
        if ecoute:
            c, vus = (GOLD if vus < chant else TEAL), vus + 1
        dot(s, 2.8 + (i % 11) * 0.285, y + (h - haut) / 2 + 0.04 + (i // 11) * 0.3, 0.21, c, line=SAGE if not ecoute else c)
    text(s, 6.05, y, 1.75, h, P(poids, size=12.5, color=INK, after=0, line=0.93), anchor="m")
    y += h + 0.1
for x, c, t, ln in ((0.6, GOLD, "écouté, avec A. blanci", GOLD), (2.75, TEAL, "écouté, sans A. blanci", TEAL), (4.9, "FFFFFF", "pas écouté", SAGE)):
    dot(s, x, y + 0.05, 0.17, c, line=ln)
    text(s, x + 0.24, y, 1.9, 0.27, P(t, size=12, after=0), anchor="m")
text(s, 6.2, y, 1.7, 0.27, P("schéma, sans données", size=11, color=MUTED, align="r", after=0), anchor="m")
b60, b30, b3 = wilson(54, 60), wilson(27, 30), wilson(3, 3)
box(s, 8.2, 1.85, 4.53, 2.55, PALER, radius=0.04)
text(s, 8.45, 1.95, 4.05, 0.62, [P(f"Objectif : au moins {CIBLE} positifs dans le test", size=15.5, bold=True, color=TEAL, after=1), P(f"nous en avons {test_pos}, dont {pos_2026} en 2026", size=12.5, color=MUTED, after=0)])
text(s, 8.45, 2.68, 4.05, 0.28, P("Marge d'erreur si le détecteur trouve 9 chants sur 10", size=12, bold=True, after=0), anchor="m")
XR, LR = 9.75, 2.2
for j, (n, (a, b)) in enumerate(((60, b60), (30, b30))):
    yy = 3.05 + j * 0.42
    text(s, 8.45, yy, 1.25, 0.32, P(f"{n} positifs", size=13, bold=True, after=0), anchor="m")
    box(s, XR, yy + 0.14, LR, 0.04, PALE)
    box(s, XR + LR * (a - 0.5) / 0.5, yy + 0.08, LR * (b - a) / 0.5, 0.16, TEAL if n == 60 else SAGE, radius=0.4)
    text(s, XR + LR * (a - 0.5) / 0.5 - 0.62, yy, 0.56, 0.32, P(pct(a, 0), size=11.5, color=MUTED, align="r", after=0), anchor="m")
    text(s, XR + LR * (b - 0.5) / 0.5 + 0.06, yy, 0.6, 0.32, P(pct(b, 0), size=11.5, color=MUTED, after=0), anchor="m")
text(s, 8.45, 3.93, 4.05, 0.4, P("rappel possible, de la borne basse à la borne haute", size=11.5, color=MUTED, after=0), anchor="m")
card(s, 8.2, 4.52, 4.53, 1.95, [
    P("Le défaut de cette méthode", size=15, bold=True, color=TERRA, after=3),
    P("Le test dépend du prototype qui l'a tiré. Les chants qu'il rate reposent sur quelques écoutes qui pèsent lourd, donc comparer d'autres détecteurs sur ce test est moins sûr. Une écoute d'essai de 20 enregistrements fixera la taille du tirage.", size=13, after=0, line=0.95)], bar=TERRA, anchor="m")
methode(s, 0.6, 6.58, 12.13, "sondage à probabilités inégales (Horvitz et Thompson 1952), intervalle de Wilson. Limite : marge plus large si les positifs viennent de peu de points d'écoute.", h=0.3)
notes(s, f"""
Comment trouver des positifs sans tricher ? Si je n'écoute que ce que le détecteur trouve, je ne verrai jamais les chants qu'il rate. Le rappel serait faussé.
La solution, c'est l'option deux que je vous avais présentée la semaine dernière : un tirage en deux temps. Un de nos prototypes donne un score à chaque enregistrement. On range les enregistrements en trois tranches : score haut, moyen, bas. Et on tire au sort dans les trois. Beaucoup dans la tranche haute, où l'on a le plus de chances d'entendre l'espèce. Quelques-uns dans la tranche basse.
Comme on connaît la chance de tirage de chaque enregistrement, on peut corriger : un positif trouvé dans la tranche basse représente beaucoup d'enregistrements qu'on n'a pas écoutés, il compte donc beaucoup. Le rappel reste juste.
L'objectif est d'au moins {CIBLE} enregistrements positifs. Pourquoi {CIBLE} ? Si le détecteur trouve neuf chants sur dix, avec 60 positifs le vrai rappel est entre {pct(b60[0], 0)} et {pct(b60[1], 0)}. Avec 30, entre {pct(b30[0], 0)} et {pct(b30[1], 0)}. À titre de comparaison, avec nos 3 positifs de 2026, même si on les trouve tous, il serait entre {pct(b3[0], 0)} et 100 %.
Cette méthode a un défaut, je ne le cache pas : le test dépend du prototype qui a servi à le tirer. Les chants qu'il rate ne sont représentés que par quelques écoutes.
Et une limite : si l'espèce ne chante qu'à deux ou trois points d'écoute, la marge d'erreur sera plus large que ce que montre la diapo.
""")

# ======================================================================== 9 · évaluation
s = content(3, "La validation croisée choisit la méthode, un petit test final juge le modèle")
CAMP = [("Kaw\n2023", "Kaw"), ("Molokoï\n2023", "Molokoi"), ("Trésor\n2023", "Tresor"), ("Mataroni\njanv. 2026", "Mataroni"), ("CDR\ndéc. 2025", "CDR"), ("Patawa\nEst", "PatawaEst"), ("Patawa\nOuest", "PatawaOuest")]
box(s, 0.6, 1.85, 7.5, 4.6, PALER, radius=0.03)
text(s, 0.85, 1.93, 7.0, 0.62, [P("1 · Validation croisée entre campagnes", size=17, bold=True, color=TEAL, after=0), P("À chaque tour, on écarte une campagne, on apprend sur les autres et on juge sur elle.", size=12.5, color=MUTED, after=0)])
CW = 0.86
for c, (nom, cle) in enumerate(CAMP):
    x = 1.8 + c * CW
    text(s, x, 2.68, CW - 0.06, 0.42, [P(li, size=11, bold=True, align="c", after=0, line=0.9) for li in nom.split("\n")], anchor="m")
    for t in range(len(CAMP)):
        box(s, x, 3.16 + t * 0.29, CW - 0.06, 0.23, GOLD if t == c else "7FB5AB", radius=0.15)
    n = LOTS[cle]["pos"]
    text(s, x, 5.2, CW - 0.06, 0.34, P(str(n), size=17, bold=True, font="Cambria", color=INK if n > 5 else TERRA, align="c", after=0), anchor="m")
for t in range(len(CAMP)):
    text(s, 0.85, 3.16 + t * 0.29, 0.85, 0.23, P(f"tour {t + 1}", size=11, color=MUTED, after=0), anchor="m")
text(s, 0.85, 5.2, 0.95, 0.34, P("positifs", size=11.5, bold=True, after=0), anchor="m")
text(s, 0.85, 5.6, 7.05, 0.8, P(R("Elle sert à choisir ", bold=True), "l'encodeur, la tête (la méthode de décision) et les réglages. Le modèle final apprend ensuite sur toutes les campagnes. Pour la question « nouvelle forêt », on écarte toutes les campagnes d'une même forêt.", size=13, after=0, line=0.95), anchor="m")
card(s, 8.4, 1.85, 4.33, 1.75, [
    P("2 · Un petit test final, gelé", size=17, bold=True, color=TEAL, after=3),
    P("Lu une seule fois, pour le modèle retenu. Il corrige l'optimisme d'avoir gardé le meilleur parmi beaucoup d'essais.", size=13.5, after=0, line=0.95)], anchor="m")
card(s, 8.4, 3.75, 4.33, 1.4, [
    P("3 · Un tableau d'analyse par modèle", size=17, bold=True, color=TEAL, after=3),
    P("Par site, par point d'écoute et pour les cas particuliers. Il resservira à d'autres espèces.", size=13.5, after=0, line=0.95)], anchor="m")
card(s, 8.4, 5.3, 4.33, 1.15, [
    P("La limite", size=15, bold=True, color=TERRA, after=2),
    P("Quatre campagnes seulement ont assez de positifs. Une seule, Mataroni, ressemble aux prochaines.", size=13, after=0, line=0.95)], bar=TERRA, anchor="m")
methode(s, 0.6, 6.58, 12.13, f"positifs : les {ent_pos} extraits d'entraînement du plan v1. On lit campagne par campagne : la part de positifs change trop de l'une à l'autre pour tout mélanger.", h=0.3)
notes(s, """
Comment juger un modèle ? Avec deux instruments, qui ne servent pas à la même chose.
Le premier, c'est la validation croisée entre campagnes. Chaque ligne est un tour. À chaque tour, j'écarte une campagne, en or. Le modèle apprend sur toutes les autres, en vert. Et je regarde s'il se débrouille sur celle qu'il n'a jamais entendue. Je recommence avec chaque campagne.
Ce que ça juge, ce n'est pas un modèle, c'est une méthode : quel encodeur, quelle tête, quels réglages. Une fois la méthode choisie, le modèle final apprend sur toutes les données.
Le deuxième instrument, c'est un petit test final. Pourquoi en plus ? Parce que si j'essaie vingt méthodes et que je garde la meilleure, son score est un peu dû à la chance. Le test final, lu une seule fois, corrige ça.
Et je construirai un tableau d'analyse pour chaque modèle : ses résultats par site, par point d'écoute, les cas où il se trompe. Il sera fait pour resservir à d'autres espèces.
La limite se lit en bas de la grille. Quatre campagnes ont assez de positifs : les trois de 2023 et Mataroni. Pour les autres, on ne pourra compter que les fausses alertes. C'est aussi pour ça qu'il faut trouver d'autres positifs en 2026.
""")

# ======================================================================== 10 · seuil
s = content(3, "Le seuil de décision ne se règle pas une fois pour toutes")
box(s, 0.6, 1.85, 6.6, 4.6, PALER, radius=0.03)
text(s, 0.85, 1.92, 6.1, 0.3, P("LE MÊME SEUIL SUR DEUX CAMPAGNES  ", R("schéma, sans données", bold=False, color=MUTED), size=11, bold=True, color=TEAL, after=0), anchor="m")
SANS = [3, 7, 9, 7, 4, 2, 1, 0, 0, 0, 0, 0]
AVEC = [0, 0, 0, 0, 0, 1, 2, 4, 6, 5, 3, 1]
SEUIL, BW = 6, 0.43
for r, (nom, dec, dit) in enumerate((("Campagne A, où le seuil a été réglé", 0, "presque tous les chants sont au-dessus"), ("Campagne B : autre saison, autre fond sonore", -3, "beaucoup de chants passent sous le seuil"))):
    base = 4.15 + r * 1.95
    text(s, 0.85, base - 1.68, 4.2, 0.28, P(nom, size=13.5, bold=True, after=0), anchor="m")
    text(s, 3.95, base - 1.4, 3.1, 0.28, P(dit, size=12, bold=True, color=TEAL if r == 0 else TERRA, align="r", after=0), anchor="m")
    for i in range(12):
        x = 1.1 + i * BW
        a = SANS[i - dec + (0 if dec == 0 else -2)] if 0 <= i - dec + (0 if dec == 0 else -2) < 12 else 0
        b = AVEC[i - dec] if 0 <= i - dec < 12 else 0
        if a:
            box(s, x, base - 0.115 * a, BW / 2 - 0.03, 0.115 * a, SAGE)
        if b:
            rate = i < SEUIL
            box(s, x + BW / 2 - 0.02, base - 0.115 * b, BW / 2 - 0.03, 0.115 * b, TERRA if rate else GOLD)
    box(s, 0.95, base, 5.95, 0.018, MUTED)
    xs = 1.1 + SEUIL * BW - 0.03
    box(s, xs, base - 1.32, 0.03, 1.32, INK)
    text(s, xs - 0.75, base + 0.03, 1.5, 0.24, P("seuil", size=11.5, bold=True, align="c", after=0), anchor="m")
    text(s, 5.2, base + 0.03, 1.7, 0.24, P("score  →", size=11.5, color=MUTED, align="r", after=0), anchor="m")
for x, c, t in ((0.95, SAGE, "sans l'espèce"), (2.3, GOLD, "chant trouvé"), (3.6, TERRA, "chant manqué")):
    box(s, x, 2.28, 0.15, 0.15, c)
    text(s, x + 0.2, 2.215, 1.2, 0.28, P(t, size=11.5, after=0), anchor="m")
card(s, 7.5, 1.85, 5.23, 1.5, [
    P("Un score n'est pas une probabilité", size=16.5, bold=True, color=TEAL, after=3),
    P("Il peut dépendre du site, de la saison et du bruit. Un seuil réglé sur une campagne peut donc perdre du rappel sur la suivante.", size=13.5, after=0, line=0.95)], anchor="m")
card(s, 7.5, 3.5, 5.23, 1.5, [
    P("Ce que je mesurerai", size=16.5, bold=True, color=TEAL, after=3),
    P("Le rappel avec le seuil réglé sur les autres campagnes, face au rappel avec le meilleur seuil possible. L'écart est le coût du transfert.", size=13.5, after=0, line=0.95)], anchor="m")
card(s, 7.5, 5.15, 5.23, 1.3, [
    P("Une prospection peut se passer de seuil", size=16.5, bold=True, color=GOLD_DARK, after=3),
    P("On écoute les meilleurs scores de chaque point d'écoute. S'ils sont tous bas, quelques écoutes confirment l'absence de détection.", size=13.5, after=0, line=0.95)], bar=GOLD, anchor="m")
methode(s, 0.6, 6.58, 12.13, "Wood et Kahl (2024) pour les scores de BirdNET. Limite : l'effet d'une campagne à l'autre n'est pas encore mesuré sur nos détecteurs.", h=0.3)
notes(s, """
Un point que je croyais simple et qui ne l'est pas : le seuil. Un détecteur donne un score. Au-dessus du seuil, on dit que l'espèce est là.
Mais un score n'est pas une probabilité. Un score de 0,8 ne veut pas dire 80 % de chances. C'est ce que rappellent Wood et Kahl pour BirdNET. Et ce score peut dépendre du site, de la saison, du bruit de fond.
Regardez le schéma. En haut, la campagne sur laquelle j'ai réglé le seuil. Presque tous les chants, en or, sont au-dessus. En bas, une autre campagne. Le fond sonore est différent, tous les scores ont baissé. Avec le même seuil, on rate une bonne partie des chants, en rouge. Le détecteur n'est pas devenu mauvais : c'est le seuil qui n'est plus au bon endroit.
Je ne sais pas encore si cet effet est fort chez nous. Je vais le mesurer, avec la validation croisée : je règle le seuil sur les autres campagnes, je regarde le rappel sur celle qui est écartée, et je le compare au meilleur seuil possible.
La bonne nouvelle, c'est qu'une prospection peut s'en passer. La question est : est-ce que l'espèce est à ce point d'écoute ? On écoute les meilleurs scores de chaque point d'écoute. S'ils sont tous bas, quelques écoutes suffisent pour lever le doute.
""")

# ======================================================================== 11 · arithmétique
s = content(4, "Arithmétique d'embedding : retirer le fond pour faire ressortir le chant")
FEN = [5, 2, 6, 3, 1, 5, 2, 4]
FOND = [4, 2, 2, 3, 2, 5, 1, 3]


def vecteur(s, x, y, v, fill, signe=False):
    """Un embedding en huit barres ; `signe` : les valeurs négatives descendent."""
    box(s, x, y, 2.75, 1.25, "FFFFFF", radius=0.05, line=SAGE)
    zero = y + (0.88 if signe else 1.12)
    box(s, x + 0.12, zero, 2.51, 0.012, MUTED)
    for i, a in enumerate(v):
        hh = abs(a) * 0.15
        box(s, x + 0.2 + i * 0.3, zero - hh if a > 0 else zero + 0.012, 0.22, hh, (GOLD if a > 2 else fill) if signe else fill)


for x, v, fill, t, d, sg in ((0.6, FEN, "5FA397", "Une fenêtre", "le chant et le fond sonore, mélangés", False),
                             (4.1, FOND, SAGE, "La moyenne du point d'écoute", "son fond habituel : ruisseau, insectes", False),
                             (7.6, [a - b for a, b in zip(FEN, FOND, strict=True)], SAGE, "Ce qui change", "le chant ressort mieux", True)):
    vecteur(s, x, 1.85, v, fill, sg)
    text(s, x - 0.2, 3.14, 3.15, 0.55, [P(t, size=14.5, bold=True, align="c", after=0), P(d, size=12, color=MUTED, align="c", after=0)])
for x, t in ((3.35, "−"), (6.85, "=")):
    text(s, x, 1.95, 0.75, 1.0, P(t, size=36, bold=True, color=TEAL, font="Cambria", align="c", after=0), anchor="m")
text(s, 10.6, 1.85, 2.13, 1.8, [P("L'idée", size=15, bold=True, color=TEAL, after=3), P("La tête apprend le chant, et non le bruit du ruisseau où chante la grenouille.", size=13, after=5, line=0.95), P("schéma, sans données", size=11, color=MUTED, after=0)], anchor="m")
text(s, 0.6, 3.88, 7.4, 0.35, P("Quelle moyenne soustraire ?", size=16, bold=True, after=0), anchor="m")
moyennes = [
    ("La campagne", "retenue", "saison, météo de la semaine, type de forêt ; le chant y est rare, donc peu de risque", TEAL),
    ("Le point d'écoute", "retenue", "ruisseau, insectes ; attention là où l'espèce chante beaucoup", TEAL),
    ("La journée, ou la même heure", "écartée", "l'espèce chante à heures régulières : on retirerait le chant avec le fond", TERRA),
    ("L'enregistrement", "écartée", "l'espèce peut chanter du début à la fin des 2 minutes", TERRA),
]
for j, (t, v, d, c) in enumerate(moyennes):
    y = 4.28 + j * 0.55
    box(s, 0.6, y, 7.4, 0.49, PALER, radius=0.06)
    text(s, 0.75, y, 2.0, 0.49, P(t, size=13, bold=True, after=0, line=0.9), anchor="m")
    chip(s, 2.78, y + 0.11, 0.85, 0.27, v, c, size=10.5)
    text(s, 3.77, y, 4.15, 0.49, P(d, size=12, after=0, line=0.9), anchor="m")
card(s, 8.3, 3.88, 4.43, 2.6, [
    P("Comment je l'essaierai", size=16, bold=True, color=TEAL, after=5),
    puce("Entre le stock d'embeddings et la tête : le stock n'est jamais modifié.", size=13, after=4, line=0.94),
    puce("La tête est réapprise sur les embeddings transformés.", size=13, after=4, line=0.94),
    puce("La méthode classique tourne à côté, pour comparer.", size=13, after=4, line=0.94),
    puce("Variantes : diviser aussi par la dispersion, ou donner la moyenne à la tête comme une information en plus.", size=13, after=0, line=0.94),
])
methode(s, 0.6, 6.58, 12.13, "jugée par la validation croisée entre campagnes. Limite : gain pas encore mesuré ; on suppose que chant et fond s'additionnent dans l'embedding.", h=0.3)
notes(s, """
Maintenant, deux pistes pour améliorer le détecteur. La première s'appelle l'arithmétique d'embedding.
Un embedding, c'est la liste de nombres que l'encodeur tire d'une fenêtre de son. Ici je l'ai dessinée avec huit barres, en vrai il y en a plus de mille. Dans cette liste, le chant et le fond sonore du lieu sont mélangés.
L'idée : pour chaque point d'écoute, je calcule l'embedding moyen. C'est son fond habituel : le ruisseau, les insectes. Et je le soustrais à chaque fenêtre. Ce qui reste, c'est ce qui change par rapport à d'habitude. Si la grenouille se met à chanter, ça devrait ressortir.
Pourquoi c'est important chez nous ? Parce qu'A. blanci chante au bord des cours d'eau. Le détecteur pourrait apprendre le bruit du ruisseau au lieu du chant.
La question, c'est quelle moyenne soustraire. J'en garde deux : celle de la campagne et celle du point d'écoute. J'écarte la moyenne de la journée, de la même heure ou de l'enregistrement, parce que l'espèce chante à heures régulières et parfois sans arrêt : on retirerait le chant avec le fond.
Le cas difficile, c'est un point d'écoute où elle chante beaucoup. Là, la moyenne contient le chant. C'est pour ça que la méthode classique tourne toujours à côté.
Si on vous demande : une valeur peut devenir négative après la soustraction, et ce n'est pas un problème.
Et il faut réapprendre la tête sur ces nouveaux embeddings. L'ancien modèle ne classerait pas mieux les fenêtres d'un même point d'écoute, puisqu'elles sont toutes décalées de la même façon.
""")

# ======================================================================== 12 · augmentation
s = content(4, "Augmentation de données : montrer le même chant sur d'autres fonds sonores")
box(s, 0.6, 1.85, 12.13, 0.82, PALER, radius=0.08)
text(s, 0.85, 1.85, 11.6, 0.82, P(R("Le problème : ", bold=True, color=TERRA), f"nous avons {positifs} écoutes positives, dont {pos_2023} dans six stations de 2023. Le détecteur entend toujours le chant sur les mêmes fonds, et risque d'apprendre le fond avec.", size=15, after=0, line=0.95), anchor="m")


def case(s, x, y, t, d, fill, color=INK, w=2.35, line=None):
    box(s, x, y, w, 0.92, fill, radius=0.1, line=line)
    text(s, x + 0.08, y, w - 0.16, 0.92, [P(t, size=14, bold=True, color=color, align="c", after=0, line=0.92), P(d, size=11.5, color=color, align="c", after=0, line=0.92)], anchor="m")


voies = [
    ("A", "Dans les embeddings", "un simple calcul, gratuit, mais approximatif",
     (("Chant au ruisseau 1", "embedding d'un positif", GOLD, DARK), ("Fond du ruisseau 1", "sa moyenne", SAGE, INK), ("Fond du ruisseau 2", "une autre moyenne", "7FB5AB", INK), ("Chant au ruisseau 2", "positif fabriqué", DARK2, "FFFFFF")), ("−", "+", "=")),
    ("B", "Dans le son", "fidèle à la physique, mais il faut encoder les mélanges",
     (("Chant propre", "enregistré de près", GOLD, DARK), ("Fond d'une autre campagne", "sans A. blanci", "7FB5AB", INK), ("Mélange", "à plusieurs volumes", PALE, INK), ("Nouvel embedding", "positif fabriqué", DARK2, "FFFFFF")), ("+", "=", "→")),
]
for r, (lettre, t, d, cases, ops) in enumerate(voies):
    y = 2.9 + r * 1.62
    dot(s, 0.6, y, 0.42, TEAL)
    text(s, 0.6, y, 0.42, 0.42, P(lettre, size=15, bold=True, color="FFFFFF", font="Cambria", align="c", after=0), anchor="m")
    text(s, 1.15, y, 11.5, 0.42, P(R(t, bold=True, size=16), R(f"   {d}", color=MUTED, size=13.5), after=0), anchor="m")
    for c, (tt, dd, f, col) in enumerate(cases):
        x = 0.6 + c * 3.26
        case(s, x, y + 0.5, tt, dd, f, col)
        if c < 3:
            text(s, x + 2.35, y + 0.5, 0.91, 0.92, P(ops[c], size=28, bold=True, color=TEAL, font="Cambria", align="c", after=0), anchor="m")
for x, t, d in ((0.6, "La matière", "nos chants dirigés, enregistrés de près (jeu de référence)"),
                (6.77, "La règle", "jamais dans le test ; gardée si elle aide sur la campagne écartée")):
    text(s, x, 6.08, 5.96, 0.45, P(R(f"{t} : ", bold=True, color=TEAL), d, size=13, after=0, line=0.93), anchor="m")
methode(s, 0.6, 6.58, 12.13, "jugée par la validation croisée entre campagnes. Limite : un positif fabriqué n'ajoute pas de nouvel individu chanteur, seulement un nouveau fond.", h=0.3)
notes(s, f"""
Deuxième piste : l'augmentation de données. C'est fabriquer des exemples d'entraînement en plus.
Le problème, c'est que nous avons {positifs} écoutes positives, et que {pos_2023} viennent de six stations de 2023. Le détecteur entend donc presque toujours le chant sur les mêmes fonds sonores.
L'idée est de lui montrer le même chant sur d'autres fonds. Il y a deux façons.
La première, dans les embeddings, c'est la suite de la diapo précédente. Je prends un chant enregistré au ruisseau 1, je retire le fond du ruisseau 1, j'ajoute celui du ruisseau 2. J'obtiens à peu près ce qu'on aurait entendu si la grenouille avait chanté là-bas. C'est gratuit, mais approximatif.
La deuxième, dans le son. Je superpose un chant propre à un enregistrement d'une autre campagne où l'espèce n'est pas, à plusieurs volumes, comme si elle était plus ou moins loin. Puis je passe ce mélange dans l'encodeur. C'est plus fidèle, parce que les sons s'additionnent vraiment dans l'air.
La règle est stricte : ces exemples fabriqués servent à apprendre, jamais à tester. Et on ne les garde que s'ils améliorent le résultat sur la campagne écartée.
""")

# ======================================================================== 13 · suite
s = content(5, "Dix semaines au retour : les jalons, et ce que j'attends de vous")
XS, SEM = 2.75, 0.43
semaines = ["04/01", "11/01", "18/01", "25/01", "01/02", "08/02", "15/02", "22/02", "01/03", "08/03"]
text(s, 0.6, 1.78, 2.1, 0.4, P("semaine du", size=11, color=MUTED, after=0), anchor="m")
for i, t in enumerate(semaines):
    x = XS + i * SEM
    text(s, x - 0.03, 1.78, SEM + 0.06, 0.4, P(t, size=10, color=MUTED, align="c", after=0), anchor="m")
    box(s, x, 2.18, SEM - 0.03, 4.22, PALER)
jalons = [
    ("Fiches de site, étude, plan v2 figé", 0, 1, TEAL), ("Écoute du test v2", 1, 3, TEAL), ("Écoutes pour l'entraînement", 2, 5, "5FA397"),
    ("Comparaison des têtes, arithmétique, augmentation", 4, 7, "5FA397"), ("Modèle gelé, test final", 7, 8, GOLD), ("Rapport, soutenance, application", 8, 10, DARK2),
]
for j, (t, a, b, c) in enumerate(jalons):
    y = 2.28 + j * 0.69
    text(s, 0.6, y, 2.1, 0.56, P(t, size=13, bold=True, after=0, line=0.9), anchor="m")
    box(s, XS + a * SEM + 0.02, y + 0.1, (b - a) * SEM - 0.07, 0.36, c, radius=0.25)
text(s, 7.35, 1.8, 5.38, 0.35, P("CE QUE J'ATTENDS DE VOUS", size=12, bold=True, color=GOLD_DARK, after=0), anchor="m")
demandes = [
    ("Où seront les prochaines campagnes ?", "Mataroni d'abord, mais quelles forêts ensuite ?"),
    ("Où l'espèce est-elle connue en 2026 ?", "Site par site, et si possible par point d'écoute. Et à Gabaret et Pai ?"),
    ("Les coordonnées de pose de 2026", "Qui les a ? Elles manquent pour les points d'écoute de 2026."),
    ("Mataroni en mai 2026", "L'espèce y chantait-elle encore ? Ces 15 points d'écoute n'ont pas été écoutés pour l'espèce.".replace("15", str(MAT["mai"]))),
    ("Votre temps en janvier", "Combien d'écoutes pouvez-vous vérifier à l'aveugle, Élodie et Benoît ?"),
]
for j, (t, d) in enumerate(demandes):
    y = 2.2 + j * 0.85
    box(s, 7.35, y, 5.38, 0.77, PALER, radius=0.07)
    dot(s, 7.48, y + 0.16, 0.45, GOLD)
    text(s, 7.48, y + 0.16, 0.45, 0.45, P(str(j + 1), size=16, bold=True, color=DARK, font="Cambria", align="c", after=0), anchor="m")
    text(s, 8.1, y, 4.55, 0.77, [P(t, size=14.5, bold=True, after=0), P(d, size=12.5, color=MUTED, after=0, line=0.92)], anchor="m")
text(s, 0.6, 6.5, 12.13, 0.32, P("Calendrier proposé, à ajuster avec vous. Congés du 18 décembre au 3 janvier, fin du stage le 14 mars 2027.", size=12.5, color=MUTED, after=0), anchor="m")
notes(s, f"""
Pour finir, le calendrier. Je reviens le 4 janvier, et mon stage se termine le 14 mars. Cela fait dix semaines.
La première semaine, je complète les fiches de site avec vos réponses, je termine l'étude, et je fige le plan d'annotation. Ensuite j'écoute le nouveau test, et Élodie et Benoît en vérifient une partie à l'aveugle. En parallèle, les écoutes pour l'entraînement.
En février, la comparaison des têtes, avec l'arithmétique d'embedding et l'augmentation. Fin février, le modèle est gelé et on lit le test final, une seule fois. Mars est pour le rapport, la soutenance et l'application.
C'est une proposition, dites-moi si quelque chose vous gêne.
Et j'ai besoin de vous sur cinq points. Un : où seront posées les prochaines campagnes ? C'est ça qui définit ce que le détecteur doit savoir faire. Deux : où l'espèce est-elle connue, en 2026 ? Y compris à Gabaret et Pai, que je n'ai jamais écoutés. Trois : les coordonnées de pose. Quatre : il y a eu un deuxième passage à Mataroni en mai, sur {MAT['mai']} points d'écoute. Est-ce qu'elle y chantait encore ? Cinq : combien d'écoutes pouvez-vous vérifier en janvier ?
Merci. Je vous écoute.
""")

SORTIE.parent.mkdir(parents=True, exist_ok=True)
prs.save(SORTIE)
print(f"{SORTIE} : {len(prs.slides)} diapos")
