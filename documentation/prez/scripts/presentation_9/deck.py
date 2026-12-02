# ruff: noqa: E501
"""Présentation n° 9, v2 : point de suivi à mi-stage avec les trois encadrants (2 décembre 2026).
Une idée par diapo, peu de texte et en gros (corps de 18 à 22 pt), des graphiques plutôt que des
paragraphes ; le détail est dans les notes de l'orateur. Charte de la n° 5 v2 ; transition
« Poussée » depuis la droite sur chaque diapo.

    uv run python documentation/prez/scripts/presentation_9/chiffres.py
    uv run python documentation/prez/scripts/presentation_9/figures.py
    uv run --with python-pptx python documentation/prez/scripts/presentation_9/deck.py [sortie.pptx]

Lit `rapports/presentation_9/chiffres.json`, les figures de `figures/presentation_9/` (figures.py),
quatre figures de la prez 4 (`figures/inventaire_qc/`) et `figures/annotation/strates.png`.
La diapo 2 est recopiée telle quelle de `presentation_9_suivi.pptx` (la v1, retouchée par Léonard).
Sortie par défaut : `documentation/prez/presentation_9_suivi_v2.pptx` ; ne jamais relancer par-dessus
une version que Léonard a retouchée à la main (passer une autre sortie)."""

from __future__ import annotations

import copy
import json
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
SORTIE = Path(sys.argv[1]) if len(sys.argv) > 1 else PREZ / "presentation_9_suivi_v2.pptx"
SOURCE_DIAPO_2 = PREZ / "presentation_9_suivi.pptx"
K = json.loads((DEPOT / "rapports" / "presentation_9" / "chiffres.json").read_text(encoding="utf-8"))

DARK, DARK2, INK, MUTED, SAGE = "0E2A24", "173D34", "1B2A24", "5B6B63", "A7BFB2"
PALE, PALER, GOLD, TEAL, TERRA, GOLD_DARK = "E4EEE8", "F3F7F4", "E9B44C", "2A7F72", "C8553D", "9A6B0F"
VERT, ORANGE, BLEU, ROUGE = "2E8B57", "D9822B", "3E7CB1", "C0492F"

prs = Presentation()
prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
BLANK = prs.slide_layouts[6]
PAGE = [0]


def fr(x, d=0):
    """Nombre à la française : espace fine dans les milliers, virgule décimale."""
    return f"{x:,.{d}f}".replace(",", " ").replace(".", ",")


def pct(x, d=1):
    return fr(100 * x, d) + " %"


def rgb(h):
    return RGBColor.from_string(h)


def box(s, x, y, w, h, fill, radius=None, line=None, shape=None):
    kind = shape or (MSO_SHAPE.ROUNDED_RECTANGLE if radius else MSO_SHAPE.RECTANGLE)
    sh = s.shapes.add_shape(kind, Inches(x), Inches(y), Inches(w), Inches(h))
    if radius and kind == MSO_SHAPE.ROUNDED_RECTANGLE:
        sh.adjustments[0] = radius
    if fill is None:
        sh.fill.background()
    else:
        sh.fill.solid()
        sh.fill.fore_color.rgb = rgb(fill)
    if line:
        sh.line.color.rgb = rgb(line)
        sh.line.width = Pt(1)
    else:
        sh.line.fill.background()
    sh.shadow.inherit = False
    sh.text_frame.text = ""
    return sh


def R(text, **kw):
    return (text, kw)


def P(*runs, size=20, color=INK, bold=False, after=6, align="l", font="Calibri", line=None):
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
            run.text = t
            f = run.font
            f.name = kw.get("font", p["font"])
            f.size = Pt(kw.get("size", p["size"]))
            f.bold = kw.get("bold", p["bold"])
            f.italic = kw.get("italic", False)
            f.color.rgb = rgb(kw.get("color", p["color"]))
    return tb


def puce(t, color=TEAL, size=20, after=10, **kw):
    """Une puce : un carré de couleur, puis le texte (une chaîne ou des runs)."""
    runs = t if isinstance(t, tuple) and t and isinstance(t[0], tuple) else (t,)
    return P(R("■  ", color=color, size=size - 6), *runs, size=size, after=after, **kw)


def notes(s, txt):
    s.notes_slide.notes_text_frame.text = txt.strip()


def pousse(s):
    """Transition « Poussée » : la diapo précédente part à gauche, la nouvelle arrive de la droite."""
    el = etree.fromstring('<p:transition xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" '
                          'spd="med"><p:push dir="l"/></p:transition>')
    clr = s._element.find(qn("p:clrMapOvr"))
    if clr is not None:
        clr.addnext(el)
    else:
        s._element.append(el)


def page_number(s, color=SAGE):
    PAGE[0] += 1
    text(s, 12.33, 7.08, 0.5, 0.25, P(str(PAGE[0]), size=10, color=color, align="r", after=0))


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


def content(rubrique, titre, modules=()):
    s = prs.slides.add_slide(BLANK)
    s.background.fill.solid()
    s.background.fill.fore_color.rgb = rgb("FFFFFF")
    w = 0.085 * len(rubrique) + 0.34
    box(s, 0.6, 0.4, w, 0.32, PALE)
    text(s, 0.6, 0.4, w, 0.32, P(rubrique, size=10.5, color=TEAL, bold=True, align="c", after=0), anchor="m")
    text(s, 0.6, 0.85, 12.13, 0.75, P(titre, size=28, color=INK, bold=True, font="Cambria", line=0.95, after=0), name="Titre")
    if modules:
        code(s, modules)
    page_number(s)
    pousse(s)
    return s


def section(n, titre, sous_titre):
    """Diapo de transition entre parties : fond sombre, grand numéro."""
    s = prs.slides.add_slide(BLANK)
    s.background.fill.solid()
    s.background.fill.fore_color.rgb = rgb(DARK)
    box(s, 0.6, 2.35, 0.1, 2.6, GOLD)
    text(s, 1.0, 2.0, 2.2, 2.15, P(str(n), size=120, color=GOLD, bold=True, font="Cambria", after=0))
    text(s, 3.0, 2.5, 9.7, 1.4, P(titre, size=44, color="FFFFFF", bold=True, font="Cambria", after=0, line=0.95), anchor="b")
    text(s, 3.0, 4.1, 9.7, 0.9, P(sous_titre, size=22, color=SAGE, after=0))
    page_number(s)
    pousse(s)
    return s


def card(s, x, y, w, h, paras, bar=TEAL, fill=PALER, pad=0.3, anchor="t"):
    box(s, x, y, w, h, fill, radius=0.05)
    box(s, x, y + 0.1, 0.07, h - 0.2, bar)
    return text(s, x + pad, y + 0.16, w - pad - 0.2, h - 0.3, paras, anchor=anchor)


def tile(s, x, y, w, h, big, small, color=TEAL, big_size=44):
    box(s, x, y, w, h, PALER, radius=0.05)
    text(s, x + 0.25, y + 0.15, w - 0.5, 0.85, P(big, size=big_size, color=color, bold=True, font="Cambria", after=0))
    text(s, x + 0.25, y + 1.05, w - 0.5, h - 1.15, P(small, size=17, color=INK, after=0))


def picture(s, path, x, y, w=None, h=None):
    return s.shapes.add_picture(str(path), Inches(x), Inches(y), Inches(w) if w else None, Inches(h) if h else None)


def arrow(s, x1, y1, x2, y2, color=SAGE, width=2.25):
    c = s.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
    c.line.color.rgb = rgb(color)
    c.line.width = Pt(width)
    ln = c.line._get_or_add_ln()
    ln.append(ln.makeelement(qn("a:tailEnd"), {"type": "triangle", "w": "med", "len": "med"}))
    return c


def chip(s, x, y, w, h, t, fill, color="FFFFFF", size=16):
    box(s, x, y, w, h, fill, radius=0.3)
    text(s, x, y, w, h, P(t, size=size, color=color, bold=True, align="c", after=0), anchor="m")


def recopier_diapo(source, index):
    """Recopie une diapo sans image d'un autre pptx (formes, notes) et lui met la transition."""
    src = Presentation(source).slides[index - 1]
    s = prs.slides.add_slide(BLANK)
    for el in src.shapes._spTree.iterchildren():
        if el.tag not in (qn("p:nvGrpSpPr"), qn("p:grpSpPr")):
            s.shapes._spTree.append(copy.deepcopy(el))
    bg = src._element.cSld.bg
    if bg is not None:
        s._element.cSld.insert(0, copy.deepcopy(bg))
    if src.has_notes_slide:
        notes(s, src.notes_slide.notes_text_frame.text)
    PAGE[0] += 1
    pousse(s)
    return s


# ---------------------------------------------------------------- chiffres
B = K["base"]
A = K["annotation"]
T = K["test"]
PV = K["prevalence"]
L = K["lots"]
FEN = K["fenetres"]
SITES = {r["site"]: r for r in K["par_site"]}
cdr_ecartes = SITES["CDR"]["excluded"]
points_hors_plan = sum(SITES[s]["recorders"] for s in K["hors_plan"])
p1 = PV["niveau1"]
n1, n2, n3 = (T["par_niveau"][k] for k in ("niveau1", "niveau2", "niveau3"))
dom = FEN["dominant"]
sites_2026 = [r for r in K["par_site"] if r["dataset"] == "2026"]

# ======================================================================== titre
s = prs.slides.add_slide(BLANK)
s.background.fill.solid()
s.background.fill.fore_color.rgb = rgb(DARK)
picture(s, FIG / "titre.png", 8.6, 0, 4.733, 7.5)
pastille = "STAGE ONF GUYANE · SUIVI N° 9 · MI-STAGE"
w = 0.09 * len(pastille) + 0.3
box(s, 0.6, 0.55, w, 0.36, DARK2)
text(s, 0.6, 0.55, w, 0.36, P(pastille, size=11, color="FFFFFF", bold=True, align="c", after=0), anchor="m")
text(s, 0.6, 1.15, 7.7, 1.7, [
    P("Détection acoustique d'", R("Anomaloglossus blanci", italic=True), size=34, color="FFFFFF", bold=True, font="Cambria", after=8, line=0.95),
    P("La méthode, ses failles, et la suite", size=22, color=SAGE, after=0),
])
text(s, 0.6, 3.05, 7.7, 0.4, P("Léonard Laplace-Palette · 2 décembre 2026", size=16, color=GOLD, bold=True, after=0))
ordre = ["Où on en est", "S'approprier la base", "Le plan d'échantillonnage", "Ce que l'annotation a révélé", "La suite"]
for k, t in enumerate(ordre):
    y = 3.75 + k * 0.62
    box(s, 0.6, y, 7.6, 0.52, DARK2, radius=0.12)
    text(s, 0.8, y, 0.5, 0.52, P(str(k + 1), size=20, color=GOLD, bold=True, font="Cambria", after=0), anchor="m")
    text(s, 1.3, y, 6.7, 0.52, P(t, size=18, color="FFFFFF", after=0), anchor="m")
page_number(s)
pousse(s)
notes(s, """
Bonjour à tous les trois. C'est la première fois que vous êtes tous là en même temps, donc j'en profite : ce n'est pas une présentation sur le machine learning, c'est un point sur la méthode et sur la suite du stage.
Cinq parties : où j'en suis ; comment je me suis approprié la base de données ; le cœur de la réunion, le plan d'échantillonnage ; ce que l'annotation a révélé, avec trois options pour le jeu de test dont j'aimerais vraiment discuter avec vous ; et la suite, avec la question d'un article.
N'hésitez pas à m'interrompre.
""")

# ======================================================================== 2 · où on en est (diapo de Léonard)
recopier_diapo(SOURCE_DIAPO_2, 2)

# ======================================================================== partie 2 · s'approprier la base
notes(section(2, "S'approprier la base", "Inventaire et contrôle qualité : ce que les fonctions rendent, ce qu'elles ont appris"),
      "Deuxième partie : comment je me suis approprié la base. Deux familles de fonctions, l'inventaire et le contrôle qualité ; je vous en montre deux de chaque, pour que vous voyiez ce qui en sort.")

s = content("S'APPROPRIER LA BASE", "Deux jeux de données de nature opposée", ["inventaire.py : counts_by()"])
picture(s, FIG / "presentation_9" / "sites.png", 0.6, 2.1, w=7.7)
card(s, 8.55, 1.85, 4.18, 1.9, [
    P("2023 · le temps", size=17, bold=True, color=TEAL, after=2),
    P("3 stations × 1 an", size=26, bold=True, font="Cambria", after=2),
    P("→ les saisons", size=18, color=MUTED, after=0),
])
card(s, 8.55, 3.95, 4.18, 1.9, [
    P("2026 · les lieux", size=17, bold=True, color=GOLD_DARK, after=2),
    P(f"{len(sites_2026)} sites × 1 semaine", size=26, bold=True, font="Cambria", after=2),
    P("→ des dizaines de micros", size=18, color=MUTED, after=0),
], bar=GOLD)
text(s, 8.55, 6.1, 4.18, 0.8, P(R("counts_by", font="Consolas", bold=True), " : une ligne par site, micro, jour ou heure", size=16, color=MUTED, after=0))
notes(s, f"""
Première fonction d'inventaire : counts_by. On lui donne la table des enregistrements et un regroupement, par site, par micro, par jour ou par heure, et elle rend une ligne par groupe : nombre d'enregistrements, d'heures, de micros, de jours, d'écartés. Toutes ces fonctions ne font que lire : la base est ouverte en lecture seule.
Ce qu'elle montre : deux jeux de nature opposée. En 2023, trois stations suivies un an, à Trésor, Kaw et Molokoï : elles donnent les saisons. En 2026, des relevés d'une semaine environ avec des dizaines de micros : ils donnent la diversité des lieux. Mataroni, c'est {SITES['Mataroni']['recorders']} micros.
Gabaret et Pai sont arrivés après le tirage du plan : ils n'en font pas partie, on y reviendra pour le jeu de test.
Ça va peser sur tout le plan d'échantillonnage.
""")

s = content("S'APPROPRIER LA BASE", "L'horloge d'un micro de Molokoï avançait d'une heure", ["inventaire.py : clock_lag_correlation()"])
picture(s, FIG / "inventaire_qc" / "inv_horloge_molokoi.png", 0.6, 1.95, w=7.7)
text(s, 8.65, 2.0, 4.1, 3.0, [
    puce("Deux heures possibles : le nom de fichier ou l'en-tête"),
    puce("Une averse s'entend sur deux micros voisins en même temps"),
    puce("On cherche le décalage où leurs niveaux sonores collent"),
])
tile(s, 8.65, 5.0, 4.08, 1.9, fr(1521), "enregistrements recalés d'une heure", color=TEAL)
notes(s, """
clock_lag_correlation. Un micro de Molokoï, SMA14636, avait deux heures différentes : celle du nom de fichier et celle de l'en-tête. Laquelle croire ?
On compare son niveau sonore à celui d'un micro voisin sain, à 150 mètres, en essayant plusieurs décalages. Une averse, un chœur, ça s'entend sur les deux en même temps. La fonction rend une ligne par décalage essayé : la corrélation et le nombre de créneaux communs.
Reculé d'une heure, la corrélation monte à 0,57 ; sans décalage elle est à 0,34. Donc l'en-tête avait une heure d'avance, du 20 février au 11 avril 2024 : 1 521 enregistrements recalés. C'est le son qui a tranché, pas une hypothèse.
""")

s = content("S'APPROPRIER LA BASE", "Un micro dans un sac perd ses aigus", ["qc.py : qc_indices()"])
picture(s, FIG / "inventaire_qc" / "qc_welch.png", 0.6, 2.0, w=7.9)
tile(s, 8.75, 1.85, 1.95, 1.75, "0,785", "piste saine", color=VERT, big_size=34)
tile(s, 10.8, 1.85, 1.93, 1.75, "0,003", "piste étouffée", color=ROUGE, big_size=34)
text(s, 8.75, 3.9, 4.0, 3.0, [
    puce(("hf_ratio", {"bold": True}), size=20),
    P("part de l'énergie au-dessus de 2 kHz", size=18, color=MUTED, after=14),
    puce("Ne dépend pas du gain", size=20),
    puce("Seuil de 5 % : calé à la main sur 8 enregistrements", size=20, color=TERRA),
])
notes(s, """
Côté contrôle qualité, qc_indices lit le son d'une piste et rend quelques indices : niveau, crête, saturation, et le plus utile, le hf_ratio, la part de l'énergie au-dessus de 2 kilohertz, mesurée sur un spectre de Welch.
Un micro dans un sac garde les basses et perd les aigus. Sur cet enregistrement de CDR, le 25 décembre 2025, les deux micros au même instant : la piste 1 est à 0,785, la piste 0 à 0,003.
Le ratio ne dépend pas du gain, 6 ou 18 dB. Et je le signale : le seuil de 5 % a été calé à la main sur huit enregistrements seulement.
""")

s = content("S'APPROPRIER LA BASE", "Un sac dure des jours ; un enregistrement sourd isolé passe", ["qc.py : muffled_cusum()"])
picture(s, FIG / "inventaire_qc" / "qc_origine_cdr.png", 1.3, 1.75, w=10.7)
card(s, 0.6, 6.05, 5.9, 0.95, P(R("Carte CUSUM", bold=True), " (Page, 1954) : un sac est retenu au 4ᵉ enregistrement", size=18, after=0), anchor="m")
card(s, 6.83, 6.05, 5.9, 0.95, P(R(f"{cdr_ecartes} des {B['excluded']} écartés", bold=True), " sont à CDR, autour de Noël 2025", size=18, after=0), bar=TERRA, anchor="m")
notes(s, f"""
muffled_cusum décide si une piste est étouffée de façon durable. C'est une carte CUSUM, une méthode de contrôle industriel de Page, 1954 : on additionne les écarts au seuil enregistrement après enregistrement, et on déclenche quand la somme dépasse une limite. Un sac est retenu au quatrième enregistrement étouffé ; un enregistrement sourd isolé, jamais.
Le graphique : CDR du 20 au 28 décembre 2025, un carré par enregistrement. En rouge les écartés, en orange les pistes 0 étouffées encodées sur la piste 1. Tout bascule dans la nuit du 24 au 25 : 14 pistes de 10 enregistreurs. On ne connaît pas la cause matérielle.
{cdr_ecartes} des {B['excluded']} enregistrements écartés du corpus sont à CDR.
""")

s = content("S'APPROPRIER LA BASE", "Ce que le contrôle qualité a laissé passer", ["qc.py", "inventaire.py"])
tile(s, 0.6, 1.85, 3.9, 1.95, "≈ 1 %", "d'étouffés passés : 6 sur 674 écoutés au hasard", color=TEAL)
tile(s, 4.72, 1.85, 3.9, 1.95, "5 sur 6", "à CDR en trois jours : des erreurs groupées", color=GOLD_DARK)
tile(s, 8.84, 1.85, 3.89, 1.95, fr(1871), "enregistrements de Kaw encodés sur un micro sourd", color=TERRA)
picture(s, FIG / "inventaire_qc" / "qc_micro_sourd.png", 2.17, 4.0, w=9.0)
notes(s, """
Ce que vaut le contrôle, mesuré. Sur 674 enregistrements écoutés au hasard, 6 étouffés sont passés : environ 1 %, intervalle de Clopper-Pearson de 0,3 à 1,9 %. Mais cinq des six sont à CDR du 25 au 27 décembre : les erreurs sont groupées, donc l'intervalle, qui suppose des cas indépendants, est trop optimiste.
Et un défaut que le contrôle n'a pas vu du tout : un micro sourd à Kaw, du 23 mai au 23 juillet 2024, 30 décibels sous l'autre piste, à −62 dBFS. Le ratio d'aigus reste normal, donc ni étouffé ni muet pour mes indices. C'est l'inventaire qui l'a trouvé, en comparant les deux pistes : à droite, la courbe rouge qui plonge à −25 dB. 1 871 enregistrements encodés sur la piste sourde.
""")

s = content("S'APPROPRIER LA BASE", "Ce que j'aurais dû faire : vérifier le contrôle avant d'annoter")
cols = [
    ("Ce qui s'est passé", TERRA, [puce("Annotation et encodage lancés avant un contrôle qualité sûr", color=TERRA)]),
    ("Conséquences", GOLD_DARK, [
        puce("6 étouffés dans le test et le lot 1", color=GOLD_DARK, size=19),
        puce("68 extraits écoutés sur une piste, encodés sur l'autre", color=GOLD_DARK, size=19),
        puce("L'heure fausse de Molokoï dans le tirage", color=GOLD_DARK, size=19),
    ]),
    ("La règle depuis", VERT, [puce("Une étape ne démarre que quand la précédente est vérifiée sur un échantillon tiré au hasard", color=VERT)]),
]
for k, (t, c, paras) in enumerate(cols):
    x = 0.6 + k * 4.15
    box(s, x, 1.95, 3.8, 4.9, PALER, radius=0.04)
    box(s, x, 1.95, 3.8, 0.1, c)
    text(s, x + 0.28, 2.25, 3.3, 4.5, [P(t, size=22, bold=True, color=c, font="Cambria", after=16), *paras])
    if k < 2:
        arrow(s, x + 3.84, 4.4, x + 4.11, 4.4, color=SAGE)
notes(s, """
Ce que j'aurais dû faire. J'ai lancé l'annotation et l'encodage avant d'avoir un inventaire et un contrôle qualité sûrs.
Conséquences : quatre enregistrements étouffés dans le test, deux dans le lot 1 ; 68 extraits écoutés sur une piste et encodés sur l'autre, dont 15 avec A. blanci ; et l'heure fausse de Molokoï dans un tirage stratifié par tranche horaire.
La règle maintenant : une étape ne démarre que quand la précédente est vérifiée sur un échantillon tiré au hasard.
""")

# ======================================================================== partie 3 · plan d'échantillonnage
notes(section(3, "Le plan d'échantillonnage", "Séparer entraînement et test, avant la première écoute"), "Le cœur de la réunion : comment j'ai séparé entraînement et test.")

s = content("PLAN D'ÉCHANTILLONNAGE", "L'unité de découpage : le point d'écoute", ["plan.py : draw_partition()"])
rows = [
    ("Fenêtre de 3 s", "le même chant des deux côtés", "non", ROUGE),
    ("Enregistrement", "même micro, même fond sonore", "non", ROUGE),
    ("Point d'écoute", "même site, même semaine", "niveau 1", VERT),
    ("Site entier", "aucune dans le site", "niveau 2", BLEU),
    ("Station suivie un an", "aucune dans le temps", "niveau 3", ORANGE),
]
text(s, 0.6, 1.8, 3.6, 0.35, P("COUPER ENTRE…", size=14, bold=True, color=MUTED, after=0))
text(s, 4.55, 1.8, 5.0, 0.35, P("CE QUI FUIT DE L'ENTRAÎNEMENT AU TEST", size=14, bold=True, color=MUTED, after=0))
for k, (nom, fuite, verdict, c) in enumerate(rows):
    y = 2.2 + k * 0.86
    box(s, 0.6, y, 12.13, 0.74, PALER if k % 2 == 0 else "FFFFFF", radius=0.08)
    text(s, 0.85, y, 3.6, 0.74, P(nom, size=21, bold=True, after=0), anchor="m")
    text(s, 4.55, y, 5.4, 0.74, P(fuite, size=20, color=MUTED, after=0), anchor="m")
    chip(s, 10.35, y + 0.14, 2.1, 0.46, verdict, c, size=17)
text(s, 0.6, 6.6, 12.13, 0.45, P("Tout ce qui vient d'un point va du même côté.", size=22, bold=True, color=TEAL, after=0))
notes(s, """
Il y a cinq façons de couper, de la plus fine à la plus grossière. Couper entre fenêtres de quelques secondes, c'est le pire : la fenêtre d'à côté, du même chant, est à l'entraînement. Couper entre enregistrements, c'est encore trop facile : deux enregistrements du même micro partagent le même fond sonore, le même ruisseau, le même gain. L'encodeur encode tout ça avec le chant ; le test mesurerait la mémoire du lieu.
Donc l'unité, c'est le point d'écoute, un micro posé à un endroit. Tout ce qui vient d'un point va du même côté. Et à partir de là on peut couper plus gros : par site, ou dans le temps. Ce sont nos trois niveaux.
""")

s = content("PLAN D'ÉCHANTILLONNAGE", "Trois règles, posées avant la première écoute", ["partition_v1.csv"])
regles = [
    ("1", "Répartir les points d'abord", f"{K['points_plan']} points, graine fixe, liste datée dans git"),
    ("2", "Aucun détecteur ne choisit", "ni BirdNET ni nos têtes dans le premier tirage"),
    ("3", "Ne jamais effacer", "une correction ajoute une ligne datée"),
]
for k, (n, t, d) in enumerate(regles):
    x = 0.6 + k * 4.15
    box(s, x, 1.95, 3.8, 4.9, PALER, radius=0.04)
    text(s, x + 0.3, 2.1, 3.3, 1.6, P(n, size=88, bold=True, color=TEAL, font="Cambria", after=0))
    text(s, x + 0.3, 3.85, 3.3, 1.1, P(t, size=24, bold=True, font="Cambria", after=0, line=0.95))
    text(s, x + 0.3, 5.1, 3.3, 1.6, P(d, size=19, color=MUTED, after=0))
notes(s, f"""
Trois règles, posées avant d'écouter quoi que ce soit.
Un : les {K['points_plan']} points sont répartis une fois, à graine fixe, 2026, et la liste est versionnée dans git, datée : on peut prouver qu'elle précède toute écoute. C'est l'équivalent d'un pré-enregistrement.
Deux : aucun détecteur ne choisit ce que j'écoute dans le premier lot. Sinon on n'écoute que ce qu'un modèle trouve déjà, et le test mesure ce biais.
Trois : on n'efface jamais. La base est en ajout seul : une correction ajoute une ligne datée, l'ancienne reste.
""")

s = content("PLAN D'ÉCHANTILLONNAGE", "L'aléatoire stratifié : tirer au hasard dans chaque strate", ["plan.py"])
etapes = [("Une strate", "heure × site\n(× saison en 2023)"), ("Un point et un jour", "au hasard"), ("Un enregistrement", "au hasard"), ("Sa probabilité π", "exacte, notée")]
for k, (t, d) in enumerate(etapes):
    x = 0.6 + k * 3.13
    box(s, x, 1.95, 2.75, 1.85, PALER, radius=0.06)
    box(s, x, 1.95, 2.75, 0.09, TEAL if k < 3 else GOLD)
    text(s, x + 0.2, 2.2, 2.35, 1.5, [P(t, size=21, bold=True, after=6, align="c"), *[P(li, size=17, color=MUTED, after=0, align="c") for li in d.split("\n")]])
    if k < 3:
        arrow(s, x + 2.79, 2.87, x + 3.09, 2.87)
text(s, 0.6, 4.25, 12, 0.4, P("LES CINQ TRANCHES HORAIRES", size=14, bold=True, color=MUTED, after=0))
tranches = [("aube", "5 – 7 h", False), ("pic du matin", "7 – 9 h", True), ("journée", "9 – 15 h", False), ("pic du soir", "15 – 17 h", True), ("soir", "17 – 20 h", False)]
for k, (t, h, pic) in enumerate(tranches):
    x = 0.6 + k * 2.47
    box(s, x, 4.7, 2.3, 1.3, GOLD if pic else PALE, radius=0.08)
    text(s, x, 4.8, 2.3, 1.1, [P(t, size=20, bold=True, align="c", after=2), P(h, size=17, align="c", color=INK if pic else MUTED, after=0)], anchor="m")
text(s, 0.6, 6.3, 12.13, 0.6, P(R("Pics doublés", bold=True, color=GOLD_DARK), " exprès, pour récolter des chants · au plus un enregistrement par point, jour et tranche", size=19, after=0))
notes(s, """
Avant les trois niveaux, la méthode de tirage : de l'aléatoire stratifié.
Une strate, c'est une tranche horaire sur un site, et en 2023 une saison en plus. En 2026, chaque site n'a été enregistré qu'une semaine : la saison et le site, c'est la même chose.
Dans une strate, on tire un couple point-jour au hasard, puis un enregistrement au hasard, au plus un par point, jour et tranche. L'intérêt : la probabilité de tirage de chaque enregistrement est connue exactement. Je l'ai notée pour chacun.
Les deux pics d'activité, le matin et la fin d'après-midi, sont doublés exprès, pour récolter des chants.
""")

s = content("PLAN D'ÉCHANTILLONNAGE", "Les pics sont surreprésentés, puis repondérés", ["inventaire.py : weighted_prevalence()"])
picture(s, FIG / "annotation" / "strates.png", 0.6, 1.9, w=7.7)
box(s, 8.65, 1.95, 4.08, 2.3, DARK, radius=0.05)
text(s, 8.65, 2.1, 4.08, 1.1, P("poids = 1 / π", size=40, bold=True, color=GOLD, font="Cambria", align="c", after=0), anchor="m")
text(s, 8.85, 3.25, 3.7, 0.9, P("Horvitz-Thompson (1952)", size=18, color="FFFFFF", align="c", after=0), anchor="m")
text(s, 8.65, 4.6, 4.1, 2.3, [
    puce("On revient au programme réel", size=20),
    puce("Prévalence, précision, fausses alarmes par heure", size=20),
])
notes(s, """
Sur le graphique : les heures de pic, c'est 27 % du programme d'enregistrement, en gris. Dans mes lots, en vert, c'est 64 % ; dans le test, en orange, 56 %. On les a doublées exprès.
Et on corrige après coup avec l'estimateur de Horvitz-Thompson, 1952 : chaque enregistrement pèse un sur sa probabilité de tirage. Un enregistrement d'une strate qu'on a doublée pèse deux fois moins. On retombe ainsi sur le programme réel, pour la prévalence, la précision et les fausses alarmes par heure.
""")

s = content("PLAN D'ÉCHANTILLONNAGE", "Des négatifs aux mêmes heures que les positifs")
card(s, 0.6, 1.95, 5.9, 4.9, [
    P("Le piège", size=24, bold=True, color=TERRA, font="Cambria", after=14),
    puce("Positifs tous du matin", color=TERRA, size=21),
    puce("Négatifs tous de midi", color=TERRA, size=21),
    P("→ le modèle reconnaît le fond du matin, pas la grenouille", size=21, bold=True, after=0),
], bar=TERRA)
card(s, 6.83, 1.95, 5.9, 4.9, [
    P("La parade", size=24, bold=True, color=VERT, font="Cambria", after=14),
    puce("Chaque strate qui donne des positifs donne aussi des négatifs", color=VERT, size=21),
    puce("Aux mêmes points, aux mêmes heures", color=VERT, size=21),
], bar=VERT)
notes(s, """
Pourquoi ne pas écouter seulement les pics ? La tête de classification ne lit pas l'heure, mais l'encodeur entend le fond : le chœur d'oiseaux à l'aube, les insectes du soir, la pluie de l'après-midi. Si tous mes positifs étaient du matin et tous mes négatifs de midi, la tête pourrait se contenter de reconnaître un fond de matin.
Donc chaque strate qui donne des positifs donne aussi des négatifs, aux mêmes points, aux mêmes heures.
""")

s = content("PLAN D'ÉCHANTILLONNAGE", "Trois niveaux de généralisation dans le test", ["partition_v1.csv"])
part = K["partition"]
tot = K["points_plan"]
segs = [(f"entraînement · {part['entrainement']} points", part["entrainement"], PALE, INK), (f"niv. 1 · {part['niveau1']}", part["niveau1"], VERT, "FFFFFF"),
        (f"niveau 2 · {part['niveau2']}", part["niveau2"], BLEU, "FFFFFF"), (str(part["niveau3"]), part["niveau3"], ORANGE, "FFFFFF")]
x = 0.6
for nom, n, c, tc in segs:
    w = 12.13 * n / tot
    box(s, x, 1.85, w - 0.03, 0.55, c)
    text(s, x, 1.85, w - 0.03, 0.55, P(nom, size=15, color=tc, bold=True, align="c", after=0), anchor="m")
    x += w
niveaux = [
    ("NIVEAU 1", VERT, "Un nouveau micro, sur un site connu", "20 % des points de chaque site 2026", n1),
    ("NIVEAU 2", BLEU, "Une nouvelle réserve", "RNRT entier : 40 points", n2),
    ("NIVEAU 3", ORANGE, "Une nouvelle station, toute l'année", "Kaw D, Molokoï E, Trésor A", n3),
]
for k, (t, c, q, quoi, nv) in enumerate(niveaux):
    x = 0.6 + k * 4.15
    box(s, x, 2.65, 3.8, 3.6, PALER, radius=0.04)
    box(s, x, 2.65, 3.8, 0.1, c)
    text(s, x + 0.28, 2.9, 3.3, 3.3, [
        P(t, size=15, bold=True, color=c, after=6),
        P(q, size=23, bold=True, font="Cambria", after=12, line=0.95),
        P(quoi, size=18, color=MUTED, after=12),
        P(f"{nv['n']} enregistrements au test", size=18, bold=True, after=0),
    ])
text(s, 0.6, 6.45, 12.13, 0.5, P("Un point tenu à l'écart ne sert jamais : ni entraînement, ni validation croisée, ni seuil.", size=20, bold=True, color=TEAL, after=0))
notes(s, """
Une fois la méthode de tirage posée, les trois niveaux du test. Ce sont trois questions que l'ONF se posera.
Niveau 1 : j'ajoute un micro sur un site que je suis déjà. Le détecteur marche-t-il sur ce micro qu'il n'a jamais entendu ? 20 % des points de chaque site 2026, au hasard.
Niveau 2 : je pars en campagne dans une autre réserve. RNRT entier est mis de côté, quarante points. Nuance honnête : RNRT, c'est la réserve de Trésor, et une station de Trésor de 2023 est à l'entraînement. Ce n'est pas un site vierge.
Niveau 3 : je suis une station toute l'année. Le détecteur tient-il d'une saison à l'autre ? Une station 2023 sur deux par site est mise de côté.
Le test v1, c'est 250 enregistrements entiers de deux minutes, à parts égales entre les trois niveaux. Et une règle stricte : un point tenu à l'écart ne sert jamais, ni à l'entraînement, ni à la validation croisée, ni au réglage du seuil.
""")

s = content("PLAN D'ÉCHANTILLONNAGE", "Où le modèle casse dit quoi annoter ensuite")
cas = [
    ("Le score chute au niveau 2", BLEU, "annoter quelques chants sur chaque nouveau site"),
    ("Le score chute au niveau 3", ORANGE, "annoter d'autres saisons"),
    ("Le score tient partout", VERT, "le modèle généralise : on peut le déployer"),
]
for k, (si, c, alors) in enumerate(cas):
    y = 2.0 + k * 1.6
    chip(s, 0.6, y + 0.15, 4.6, 1.0, si, c, size=21)
    arrow(s, 5.35, y + 0.65, 6.25, y + 0.65, color=MUTED, width=3)
    text(s, 6.5, y, 6.2, 1.3, P(alors, size=24, bold=True, after=0), anchor="m")
notes(s, """
Pourquoi trois niveaux : la partition ne rend pas le modèle meilleur, elle dit où il casse. Et l'écart entre niveaux dit quoi annoter ensuite.
Si le score chute du niveau 1 au niveau 2, il faut annoter quelques chants sur chaque nouveau site avant de l'utiliser. S'il chute au niveau 3, il faut des saisons. S'il tient partout, le modèle généralise et on peut le déployer tel quel.
""")

# ======================================================================== partie 4 · ce que l'annotation a révélé
notes(section(4, "Ce que l'annotation a révélé", "Les failles, mes erreurs, trois options pour le test"), "Ce que l'annotation a révélé, une fois finie.")

s = content("CE QUE L'ANNOTATION A RÉVÉLÉ", f"{T['positifs']} positifs au test au lieu de 60", ["annotations/extraits_annotes.csv"])
picture(s, FIG / "presentation_9" / "test_niveaux.png", 0.8, 1.85, h=5.0)
text(s, 7.0, 2.1, 5.73, 4.6, [
    puce((("Niveau 1 · ", {"bold": True, "color": VERT}), ("3 positifs : pas de rappel mesurable", {})), color=VERT, size=21, after=18),
    puce((("Niveau 2 · ", {"bold": True, "color": BLEU}), ("aucun chant : il ne mesure que les fausses alarmes", {})), color=BLEU, size=21, after=18),
    puce((("Niveau 3 · ", {"bold": True, "color": ORANGE}), ("21 positifs : le seul rappel mesurable", {})), color=ORANGE, size=21, after=0),
])
notes(s, f"""
Je visais 60 positifs dans le test, une vingtaine par niveau ; j'en ai {T['positifs']}.
Le niveau 1 en a trois : on ne peut rien dire du rappel sur un micro neuf de 2026. Le niveau 2, RNRT, n'en a aucun : il ne peut mesurer que les fausses alarmes par heure. Le niveau 3 en a {n3['positifs']} : c'est le seul niveau où le rappel se mesure.
""")

s = content("CE QUE L'ANNOTATION A RÉVÉLÉ", "La raison : l'espèce est rare dans les relevés 2026", ["inventaire.py : weighted_prevalence()"])
tile(s, 0.6, 1.95, 4.2, 2.3, pct(p1["ponderee"]), f"prévalence pondérée au niveau 1 (IC 95 % : 0 – {pct(p1['haut'])})", color=TERRA, big_size=54)
text(s, 5.3, 1.95, 7.4, 0.45, P("POUR 60 POSITIFS TIRÉS AU HASARD, IL FAUDRAIT ÉCOUTER…", size=15, bold=True, color=MUTED, after=0))
maxw = 7.4
for k, (nom, n, c) in enumerate([("test v1", T["enregistrements"], SAGE), ("pour 60 positifs", K["test_pour_60"], TERRA)]):
    y = 2.55 + k * 0.95
    w = maxw * n / K["test_pour_60"]
    box(s, 5.3, y, w, 0.6, c, radius=0.15)
    text(s, 5.3 + w + 0.15 if k == 0 else 5.45, y, 4.5, 0.6, P(f"{fr(n)} enregistrements" + (" · " + nom if k == 0 else ""), size=20, bold=True, color=INK if k == 0 else "FFFFFF", after=0), anchor="m")
text(s, 0.6, 5.0, 12.13, 1.6, [
    P("Ce n'est pas un tirage raté : c'est la rareté de l'espèce.", size=28, bold=True, font="Cambria", color=INK, after=0),
])
notes(s, f"""
Pourquoi si peu ? La prévalence pondérée en 2026, au niveau 1, c'est {pct(p1['ponderee'])}, avec un intervalle de 0 à {pct(p1['haut'])}. Pour avoir 60 positifs en tirant au hasard, il faudrait écouter environ {fr(K['test_pour_60'])} enregistrements, pas {T['enregistrements']}.
Ce n'est pas un tirage raté : c'est la rareté de l'espèce dans les relevés 2026.
""")

s = content("CE QUE L'ANNOTATION A RÉVÉLÉ", "Avec 21 positifs, le rappel reste incertain")
picture(s, FIG / "presentation_9" / "ic_rappel.png", 0.7, 2.0, h=4.6)
text(s, 7.5, 2.1, 5.23, 4.6, [
    puce("Intervalle de Wilson à 95 %", size=21, after=18),
    puce("3 positifs sur 3 : rappel entre 0,44 et 1", color=VERT, size=21, after=18),
    puce("21 positifs : 0,71 – 0,97", color=ORANGE, size=21, after=18),
    puce("60 positifs : 0,80 – 0,95", color=MUTED, size=21, after=0),
])
notes(s, """
Ce que ça veut dire concrètement. Avec trois positifs, même si le modèle les trouve tous, l'intervalle de confiance du rappel va de 0,44 à 1 : on ne sait rien.
Au niveau 3, avec 21 positifs, un rappel mesuré de 0,90 a un intervalle de 0,71 à 0,97. Avec les 60 visés, ce serait 0,80 à 0,95. Intervalles de Wilson à 95 %.
""")

s = content("CE QUE L'ANNOTATION A RÉVÉLÉ", "À l'entraînement, des chants surtout à Molokoï, Kaw et Trésor", ["annotations/files_ecoute"])
picture(s, FIG / "presentation_9" / "lots_sites.png", 0.6, 2.1, w=7.7)
tile(s, 8.55, 1.95, 4.18, 2.2, str(L["positifs"]), f"positifs sur {L['ecoutes']} extraits des lots 1 et 2", color=VERT, big_size=54)
cdr_pat = [L["par_site"][x] for x in ("CDR", "PatawaEst", "PatawaOuest")]
tile(s, 8.55, 4.4, 4.18, 2.2, f"{sum(v['positifs'] for v in cdr_pat)} sur {sum(v['ecoutes'] for v in cdr_pat)}", "à CDR et aux deux Patawa", color=TERRA, big_size=44)
notes(s, f"""
Les lots d'entraînement, par site : {L['positifs']} positifs sur {L['ecoutes']} extraits. Beaucoup à Molokoï, Kaw et Trésor, les stations de 2023 ; un peu à Mataroni ; presque rien à CDR et aux Patawa.
""")

s = content("CE QUE L'ANNOTATION A RÉVÉLÉ", f"{pct(dom['part'], 0)} des fenêtres positives : un seul point, un seul jour", ["figures_onf.py"])
x0, wtot = 0.6, 12.13
wd = wtot * dom["part"]
box(s, x0, 2.0, wd - 0.03, 1.3, GOLD)
box(s, x0 + wd, 2.0, wtot - wd, 1.3, TEAL)
text(s, x0 + 0.2, 2.0, wd - 0.4, 1.3, [P(fr(dom["fenetres"]), size=32, bold=True, font="Cambria", after=0), P("Trésor TEST-BLANCI · 1 jour", size=17, after=0)], anchor="m")
text(s, x0 + wd + 0.2, 2.0, wtot - wd - 0.4, 1.3, [P(fr(FEN["positives"] - dom["fenetres"]), size=32, bold=True, font="Cambria", color="FFFFFF", after=0), P(f"les {FEN['points'] - 1} autres points", size=17, color="FFFFFF", after=0)], anchor="m")
card(s, 0.6, 3.85, 5.9, 3.0, [
    P("Le risque", size=24, bold=True, color=TERRA, font="Cambria", after=12),
    P("La tête apprend le fond de ce point-là, pas la grenouille", size=21, after=0),
], bar=TERRA)
card(s, 6.83, 3.85, 5.9, 3.0, [
    P("La parade", size=24, bold=True, color=VERT, font="Cambria", after=12),
    puce("Chaque enregistrement pèse autant", color=VERT, size=21),
    puce("Des négatifs variés, pris aux sites sans chant", color=VERT, size=21, after=0),
], bar=VERT)
notes(s, f"""
Et une concentration que je n'avais pas vue : à l'entraînement, {fr(FEN['positives'])} fenêtres positives sur {FEN['points']} points de {FEN['sites']} sites, mais {fr(dom['fenetres'])}, soit {pct(dom['part'], 0)}, viennent d'un seul point en un seul jour : Trésor TEST-BLANCI, en décembre 2018.
Le risque, c'est que la tête apprenne ce fond-là. La parade : chaque enregistrement pèse autant à l'entraînement, un poids de un sur son nombre de fenêtres, et les sites sans chant fournissent des négatifs variés.
""")

s = content("CE QUE L'ANNOTATION A RÉVÉLÉ", "Mes erreurs, et comment chacune a été rattrapée", ["qc.py", "channels.py", "ingest.py"])
erreurs = [
    ("Annoté avant un contrôle qualité sûr", "Jamais encodés : leurs labels sortent seuls"),
    ("Écouté la piste 1, encodé la piste 0", "L'encodage suit la piste écoutée"),
    ("Tiré avec l'heure fausse de Molokoï", "Heure recalée ; π un peu fausse, c'est dit"),
    ("Seuil d'étouffement à 20 %", "5 %, puis la carte CUSUM : ≈ 1 % passés"),
    ("Durée anormale écartée d'office", "A. blanci entendu : jamais écarté"),
]
text(s, 0.6, 1.75, 5.5, 0.35, P("ERREUR", size=14, bold=True, color=TERRA, after=0))
text(s, 6.83, 1.75, 5.5, 0.35, P("RATTRAPAGE", size=14, bold=True, color=VERT, after=0))
for k, (e, r) in enumerate(erreurs):
    y = 2.15 + k * 0.97
    card(s, 0.6, y, 5.75, 0.82, P(e, size=19, bold=True, after=0), bar=TERRA, anchor="m")
    arrow(s, 6.4, y + 0.41, 6.78, y + 0.41)
    card(s, 6.83, y, 5.9, 0.82, P(r, size=19, after=0), bar=VERT, anchor="m")
notes(s, f"""
Mes erreurs, et comment on les a rattrapées. Je préfère les dire moi-même.
Un : j'ai annoté avant d'avoir un contrôle qualité sûr. Ce qui protège : un enregistrement écarté n'est jamais encodé ; ses labels ne trouvent pas d'embedding et sortent tout seuls de l'entraînement et du test. Rien n'est effacé.
Deux : au poste d'annotation, j'ai parfois écouté le deuxième micro, où le chant était plus net, alors que la chaîne encodait le premier : 68 extraits, dont 15 avec A. blanci. Maintenant chaque intervalle garde la piste écoutée, et l'encodage suit cette piste : {fr(K['corpus_23_11']['piste_1'])} enregistrements encodés sur la piste 1.
Trois : j'ai tiré avec l'heure fausse de Molokoï. Trois enregistrements concernés dans le test. On les garde, et on dit que leur probabilité d'inclusion est légèrement fausse.
Quatre : mon premier seuil pour le son étouffé, 20 %, prenait des orages et des chœurs pour des sacs. Passé à 5 %, puis à la carte CUSUM, et on a mesuré ce qui passe encore : environ 1 %.
Cinq : la durée anormale écartait aussi des fichiers coupés à la pose, valables, dont un avec A. blanci. Corrigé le 18 novembre : un enregistrement où la grenouille a été entendue n'est plus jamais écarté.
""")

s = content("CE QUE L'ANNOTATION A RÉVÉLÉ", "Trois options pour le jeu de test", ["plan.py : evaluation_set()"])
opts = [
    ("A", "Garder le test v1", VERT, ["Aucune écoute de plus", "Le plan reste celui d'avant l'écoute"], ["Rappel au seul niveau 3", "Pas de chiffre global"]),
    ("B", "Un test v2 ciblé", BLEU, ["Mêmes points tenus à l'écart, aux pics", f"Gabaret et Pai : {points_hors_plan} points jamais écoutés"], ["Des heures d'écoute en plus"]),
    ("C", "Refaire la partition", ROUGE, ["Plus de positifs, tout de suite"], ["Choisir le test après avoir vu les chants : choisir le résultat"]),
]
for k, (lettre, t, c, pour, contre) in enumerate(opts):
    x = 0.6 + k * 4.15
    box(s, x, 1.85, 3.8, 4.45, PALER, radius=0.04)
    box(s, x, 1.85, 3.8, 0.1, c)
    text(s, x + 0.28, 2.0, 0.9, 1.0, P(lettre, size=54, bold=True, color=c, font="Cambria", after=0))
    text(s, x + 1.1, 2.1, 2.55, 0.9, P(t, size=22, bold=True, font="Cambria", after=0, line=0.95), anchor="m")
    text(s, x + 0.28, 3.15, 3.35, 3.1, [
        *[puce(p, color=VERT, size=18, after=6) for p in pour],
        P("", size=6, after=4),
        *[puce(p, color=TERRA, size=18, after=6) for p in contre],
    ])
    if lettre == "C":
        chip(s, x + 2.55, 1.6, 1.1, 0.42, "exclu", ROUGE, size=15)
card(s, 0.6, 6.45, 12.13, 0.65, P(R("À trancher ensemble · ", bold=True, color=GOLD_DARK), "A ou B ? Si B, combien d'heures d'écoute, et où ?", size=20, after=0), bar=GOLD_DARK, anchor="m")
notes(s, """
Et donc la question que je veux vraiment discuter avec vous : que faire du jeu de test ?
Option A : on le garde tel quel, et on rapporte chaque niveau à part, avec son intervalle. Avantage : aucune écoute en plus, et le plan reste celui que j'ai écrit avant d'écouter. Inconvénient : le rappel ne se mesure qu'au niveau 3, le niveau 2 ne mesure que les fausses alarmes, et pas de chiffre global, qui ne serait en fait que celui du niveau 3.
Option B : un test v2 ciblé. On tire d'autres enregistrements sur les mêmes points tenus à l'écart, aux heures de pic et en saison haute, avec la probabilité de tirage notée, donc toujours repondérable. Et les relevés arrivés après mon tirage, Gabaret et Pai, n'ont jamais été écoutés : si l'espèce y est, ils pourraient porter un niveau 2 avec des chants. Inconvénient : des heures d'écoute, environ trois minutes par enregistrement.
Option C : refaire la partition là où sont les chants. Je la mets pour être complet, mais elle est exclue : choisir son test après avoir vu les données, c'est choisir son résultat. Et les points déjà écoutés ont servi à l'entraînement.
""")

# ======================================================================== partie 5 · la suite
notes(section(5, "La suite", "La V1 à mi-décembre, puis le sprint final"), "La suite du stage.")

s = content("LA SUITE", "Mi-décembre, mi-stage : la V1 avant les vacances")
x0, x1, yf = 0.95, 12.38, 2.75
d1 = 180  # 15/09/2026 → 14/03/2027, en jours


def xj(j):
    return x0 + (x1 - x0) * j / d1


box(s, x0, yf - 0.06, x1 - x0, 0.12, PALE)
box(s, x0, yf - 0.06, xj(78) - x0, 0.12, TEAL)
box(s, xj(94), yf - 0.16, xj(110) - xj(94), 0.32, SAGE)
reperes = [(0, "15 sept.", "début", MUTED, "b"), (78, "2 déc.", "aujourd'hui", TEAL, "b"), (90, "mi-déc.", "V1", GOLD_DARK, "h"),
           (110, "janv.", "sprint final", TERRA, "h"), (102, "", "vacances", MUTED, "b"), (180, "14 mars", "fin", MUTED, "b")]
for j, d, t, c, pos in reperes:
    x = xj(j)
    if d:
        box(s, x - 0.11, yf - 0.11, 0.22, 0.22, c, shape=MSO_SHAPE.OVAL)
    y = yf + 0.2 if pos == "b" else yf - 0.95
    text(s, x - 1.0, y, 2.0, 0.75, [P(d, size=17, bold=True, color=c, align="c", after=0), P(t, size=16, color=MUTED if pos == "b" else c, align="c", after=0, bold=pos == "h")] if d else [P(t, size=16, color=MUTED, align="c", after=0)])
jalons = [("1", "Finir l'encodage", "BirdNET et Perch faits"), ("2", "Tester les têtes", "sur les points tenus à l'écart"), ("3", "Déclarer la V1", "premier modèle officiel")]
for k, (n, t, d) in enumerate(jalons):
    x = 0.6 + k * 4.15
    box(s, x, 4.05, 3.8, 1.95, PALER, radius=0.05)
    box(s, x, 4.05, 3.8, 0.09, GOLD)
    text(s, x + 0.25, 4.2, 0.8, 1.2, P(n, size=48, bold=True, color=GOLD_DARK, font="Cambria", after=0))
    text(s, x + 1.05, 4.35, 2.6, 1.5, [P(t, size=22, bold=True, after=4), P(d, size=17, color=MUTED, after=0)])
text(s, 0.6, 6.35, 12.13, 0.6, P(R("Pourquoi là · ", bold=True, color=GOLD_DARK), "la moitié du stage, et deux semaines de vacances à partir du 18 décembre", size=20, after=0))
notes(s, """
La suite. Je voudrais fixer un jalon : d'ici le 18 décembre, avoir terminé l'encodage du corpus, BirdNET et Perch sont faits, avoir testé les têtes de classification sur les points tenus à l'écart, et déclarer un premier modèle officiel, la V1.
Pourquoi la mi-décembre : c'est pile la moitié de mon stage, du 15 septembre au 14 mars. Et je pars en vacances le 18 décembre, pour deux semaines. On aura atteint un jalon propre à la fois à mi-stage et avant les vacances. Au retour, changement de régime : le sprint final.
""")

s = content("LA SUITE", "Après la V1 : trois chantiers")
chantiers = [
    ("Amélioration continue", TEAL, ["Réannoter, réentraîner", "V2, V3, V4…", "Jamais sur les points de test"]),
    ("Logiciel de bureau", BLEU, ["Poste d'annotation", "Détecteur", "Installables sans code"]),
    ("Élargissement du scope", ORANGE, ["Autres espèces", "Pluie, coups de feu", "Un article"]),
]
for k, (t, c, items) in enumerate(chantiers):
    x = 0.6 + k * 4.15
    box(s, x, 1.95, 3.8, 4.9, PALER, radius=0.04)
    box(s, x, 1.95, 3.8, 0.1, c)
    text(s, x + 0.28, 2.3, 3.3, 4.4, [P(t, size=25, bold=True, color=c, font="Cambria", after=20, line=0.95), *[puce(i, color=c, size=21, after=14) for i in items]])
notes(s, """
Après la V1, trois chantiers.
Un : l'amélioration continue. Réannoter et réentraîner, pour faire des V2, V3, V4. Les nouveaux lots seront choisis par le modèle, c'est de l'apprentissage actif, mais seulement pour l'entraînement, jamais sur les points de test ; chaque version est comparée au jeu de test avant de remplacer la précédente.
Deux : empaqueter le projet en logiciels de bureau, le poste d'annotation et le détecteur, installables sans code, avec un guide de réentraînement pour l'ONF.
Trois : élargir : les autres espèces qu'on m'a proposées, la détection de la pluie, la détection des coups de feu, et la publication d'un article.
""")

s = content("LA SUITE", "Un article ? Trois angles possibles")
angles = [
    ("Méthode", TEAL, "Évaluer un détecteur sur des sites neufs", "niveaux de généralisation, tirage à probabilités connues"),
    ("Données", BLEU, "Contrôler la qualité d'un grand corpus", "son étouffé et CUSUM, horloges recalées, micro sourd"),
    ("Écologie", ORANGE, "Retrouver les patrons d'activité publiés", "le détecteur sur les 2 225 h de 2023"),
]
for k, (t, c, q, d) in enumerate(angles):
    x = 0.6 + k * 4.15
    box(s, x, 1.95, 3.8, 3.9, PALER, radius=0.04)
    box(s, x, 1.95, 3.8, 0.1, c)
    text(s, x + 0.28, 2.3, 3.3, 3.5, [P(t, size=17, bold=True, color=c, after=10), P(q, size=24, bold=True, font="Cambria", after=14, line=0.95), P(d, size=18, color=MUTED, after=0)])
card(s, 0.6, 6.1, 12.13, 0.85, P(R("Questions · ", bold=True, color=GOLD_DARK), "quel angle, quelle revue, quel calendrier par rapport à la fin du stage ?", size=21, after=0), bar=GOLD_DARK, anchor="m")
notes(s, """
La question de l'article. Je vois trois angles possibles.
Un angle méthode : comment évaluer honnêtement un détecteur bioacoustique sur des sites neufs, avec les niveaux de généralisation et le tirage stratifié à probabilités connues, Horvitz-Thompson.
Un angle données : le contrôle qualité d'un grand corpus d'enregistreurs : son étouffé et carte CUSUM, horloges recalées par le son du micro voisin, micro sourd.
Un angle écologie : le détecteur appliqué aux 2 225 heures de 2023 retrouve-t-il les patrons d'activité déjà publiés, les pics de 7 à 9 h et de 15 à 17 h, le creux de juillet à octobre ?
J'aimerais votre avis sur l'angle, la revue, et le calendrier par rapport à la fin du stage.
""")

s = content("LA SUITE", "À décider ensemble aujourd'hui")
decisions = [
    ("Le jeu de test", "A ou B ? Si B, combien d'écoute, et où ?"),
    ("Le niveau 2", "RNRT pour les fausses alarmes, ou Gabaret et Pai ?"),
    ("La V1", "Sur quel critère la déclarer officielle ?"),
    ("La vérification", "Quand Élodie et Benoît réécoutent-ils mes annotations ?"),
    ("Les pistes", "Lesquelles valent le temps qui reste ?"),
]
for k, (t, q) in enumerate(decisions):
    y = 1.95 + k * 0.98
    box(s, 0.6, y, 12.13, 0.82, PALER if k % 2 == 0 else "FFFFFF", radius=0.08)
    text(s, 0.85, y, 0.6, 0.82, P(str(k + 1), size=28, bold=True, color=GOLD_DARK, font="Cambria", after=0), anchor="m")
    text(s, 1.5, y, 3.3, 0.82, P(t, size=22, bold=True, after=0), anchor="m")
    text(s, 4.9, y, 7.7, 0.82, P(q, size=21, after=0), anchor="m")
notes(s, """
Pour finir, ce que j'attends de vous aujourd'hui.
Le jeu de test : option A ou B, et si B, combien d'écoute et où. Le niveau 2 : on garde RNRT pour les fausses alarmes, ou on regarde Gabaret et Pai. La V1 : sur quel critère on la déclare officielle, sachant que seul le niveau 3 mesure un rappel aujourd'hui. La vérification de mes annotations par Élodie et Benoît : quand, parce qu'aucun chiffre de benchmark ne vaut avant. Et les pistes pour aller plus loin : lesquelles valent le temps qui restera.
Merci.
""")

prs.save(SORTIE)
print(SORTIE, len(prs.slides), "diapos")
