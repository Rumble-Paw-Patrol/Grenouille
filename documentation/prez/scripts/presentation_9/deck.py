# ruff: noqa: E501
"""Présentation n° 9, v5 : point de suivi à mi-stage avec les trois encadrants (2 décembre 2026).
15 diapos : le titre, puis trois parties ouvertes chacune par une diapo de transition. Le plan
d'échantillonnage en cinq étapes, dans l'ordre (l'unité de séparation, la partition, les lots
d'entraînement, le test, le poids 1/π) ; ce que révèle le jeu annoté (5) ; la suite (1). Un fil
d'Ariane en bas de chaque diapo situe l'étape dans sa partie. Corps de 16 à 22 pt, des graphiques plutôt que des
paragraphes ; le détail est dans les notes de l'orateur. Charte de la n° 5 v2 ; transition
« Poussée » depuis la droite sur chaque diapo.

    uv run python documentation/prez/scripts/presentation_9/chiffres.py
    uv run python documentation/prez/scripts/presentation_9/figures.py
    uv run --with python-pptx python documentation/prez/scripts/presentation_9/deck.py [sortie.pptx]

Lit `rapports/presentation_9/chiffres.json`, les figures de `figures/presentation_9/` (figures.py),
`figures/annotation/strates.png` et `figures/titre.png`.
Sortie par défaut : `documentation/prez/presentation_9_suivi_v5.pptx` ; ne jamais relancer par-dessus
une version que Léonard a retouchée à la main (passer une autre sortie)."""

from __future__ import annotations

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
SORTIE = Path(sys.argv[1]) if len(sys.argv) > 1 else PREZ / "presentation_9_suivi_v5.pptx"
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


PARTIES = [("Le plan d'échantillonnage", "Où couper entre entraînement et test, et quoi écouter"),
           ("Ce que révèle le jeu annoté", "Ce que l'écoute a appris sur l'espèce et sur le test"),
           ("La suite du stage", "La V1 à mi-décembre, puis le sprint final")]
RUB = {1: "1 · PLAN D'ÉCHANTILLONNAGE", 2: "2 · LE JEU ANNOTÉ", 3: "3 · LA SUITE"}
ETAPES_PLAN = ["l'unité", "la partition", "les lots", "le test", "le poids 1/π"]
ETAPES_JEU = ["vue d'ensemble", "la rareté", "ce que le test mesure", "la concentration", "trois options"]
ETAPES_SUITE = ["la V1 à mi-décembre", "trois chantiers jusqu'en mars"]


def fil(s, etapes, i):
    """Fil d'Ariane en bas à gauche : les étapes de la partie, celle de la diapo en couleur."""
    runs = []
    for j, e in enumerate(etapes):
        if j:
            runs.append(R("   ›   ", color=SAGE))
        runs.append(R(f"{j + 1} · {e}", color=TEAL if j == i else SAGE, bold=j == i))
    text(s, 0.6, 7.04, 11.4, 0.28, P(*runs, size=12, after=0))


def section(k, etapes, txt):
    """Diapo de transition : la partie k en grand, les trois parties à droite, la courante en or."""
    s = prs.slides.add_slide(BLANK)
    s.background.fill.solid()
    s.background.fill.fore_color.rgb = rgb(DARK)
    pastille = f"PARTIE {k} SUR 3"
    w = 0.09 * len(pastille) + 0.3
    box(s, 0.6, 0.55, w, 0.36, DARK2)
    text(s, 0.6, 0.55, w, 0.36, P(pastille, size=11, color="FFFFFF", bold=True, align="c", after=0), anchor="m")
    titre, question = PARTIES[k - 1]
    text(s, 0.6, 1.05, 3, 1.95, P(str(k), size=110, bold=True, color=GOLD, font="Cambria", after=0), anchor="b")
    text(s, 0.6, 3.05, 7.4, 1.0, P(titre, size=40, bold=True, color="FFFFFF", font="Cambria", after=0, line=0.95))
    text(s, 0.6, 4.1, 7.4, 0.8, P(question, size=22, color=SAGE, after=0))
    text(s, 0.6, 5.2, 7.4, 0.3, P("DANS CETTE PARTIE", size=12, bold=True, color=SAGE, after=0))
    runs = []
    for j, e in enumerate(etapes):
        if j:
            runs.append(R("  ›  ", color=SAGE))
        runs.append(R(f"{j + 1} · {e}".replace(" ", " "), color="FFFFFF"))
    text(s, 0.6, 5.55, 7.4, 1.0, P(*runs, size=18, after=0, line=1.1))
    for j, (t, _) in enumerate(PARTIES):
        y = 2.0 + j * 1.25
        courante = j == k - 1
        if courante:
            box(s, 8.6, y, 4.13, 1.05, DARK2, radius=0.1)
            box(s, 8.6, y + 0.12, 0.08, 0.81, GOLD)
        else:
            box(s, 8.6, y, 4.13, 1.05, None, radius=0.1, line=DARK2)
        c = "FFFFFF" if courante else "557A6E"
        text(s, 8.9, y, 0.5, 1.05, P(str(j + 1), size=28, bold=True, color=GOLD if courante else c, font="Cambria", after=0), anchor="m")
        text(s, 9.45, y, 3.15, 1.05, P(t, size=19, bold=courante, color=c, after=0, line=0.95), anchor="m")
    page_number(s, color=DARK2)
    pousse(s)
    notes(s, txt)
    return s


# ---------------------------------------------------------------- chiffres
A = K["annotation"]
T = K["test"]
PV = K["prevalence"]
L = K["lots"]
FEN = K["fenetres"]
SITES = {r["site"]: r for r in K["par_site"]}
points_hors_plan = sum(SITES[s]["recorders"] for s in K["hors_plan"])
p1 = PV["niveau1"]
n1, n2, n3 = (T["par_niveau"][k] for k in ("niveau1", "niveau2", "niveau3"))
dom = FEN["dominant"]
S23 = {"Kaw", "Molokoi", "Tresor"}
k23 = sum(r["positifs"] for r in K["site_tranche"] if r["site"] in S23)
e23 = sum(r["ecoutes"] for r in K["site_tranche"] if r["site"] in S23)
k26 = sum(r["positifs"] for r in K["site_tranche"] if r["site"] not in S23)
e26 = sum(r["ecoutes"] for r in K["site_tranche"] if r["site"] not in S23)

# ======================================================================== 1 · titre
s = prs.slides.add_slide(BLANK)
s.background.fill.solid()
s.background.fill.fore_color.rgb = rgb(DARK)
picture(s, FIG / "titre.png", 8.6, 0, 4.733, 7.5)
pastille = "STAGE ONF GUYANE · SUIVI N° 9 · MI-STAGE"
w = 0.09 * len(pastille) + 0.3
box(s, 0.6, 0.55, w, 0.36, DARK2)
text(s, 0.6, 0.55, w, 0.36, P(pastille, size=11, color="FFFFFF", bold=True, align="c", after=0), anchor="m")
text(s, 0.6, 1.25, 7.7, 1.8, [
    P("Détection acoustique d'", R("Anomaloglossus blanci", italic=True), size=34, color="FFFFFF", bold=True, font="Cambria", after=8, line=0.95),
    P("Le plan d'échantillonnage à l'épreuve du jeu annoté", size=22, color=SAGE, after=0),
])
text(s, 0.6, 3.3, 7.7, 0.4, P("Léonard Laplace-Palette · 2 décembre 2026", size=16, color=GOLD, bold=True, after=0))
for k, (t, _) in enumerate(PARTIES):
    y = 4.2 + k * 0.78
    box(s, 0.6, y, 7.6, 0.64, DARK2, radius=0.12)
    text(s, 0.85, y, 0.5, 0.64, P(str(k + 1), size=24, color=GOLD, bold=True, font="Cambria", after=0), anchor="m")
    text(s, 1.45, y, 6.6, 0.64, P(t, size=20, color="FFFFFF", after=0), anchor="m")
page_number(s)
pousse(s)
notes(s, """
Bonjour à tous les trois. C'est la première fois que vous êtes tous là en même temps, donc j'en profite : ce n'est pas une présentation sur le machine learning, c'est un point sur la méthode.
Trois parties. D'abord le plan d'échantillonnage : comment j'ai séparé entraînement et test. Ensuite ce que révèle le jeu annoté, une fois l'annotation finie, avec trois options pour le jeu de test dont j'aimerais vraiment discuter avec vous. Et pour finir la suite du stage.
N'hésitez pas à m'interrompre.
""")

# ======================================================================== transition · partie 1
section(1, ETAPES_PLAN, """
Première partie : le plan d'échantillonnage. Il répond à deux questions, dans cet ordre. Un : quelle est la plus petite unité qu'on ne coupe jamais entre entraînement et test ? Deux : une fois les points répartis, comment choisir ce qu'on écoute, et comment en tirer des chiffres justes ?
Cinq étapes, une par diapo : l'unité, la partition, les lots d'entraînement, le test, le poids.
""")

# ======================================================================== 1.1 · l'unité de séparation
s = content(RUB[1], "Le plus petit niveau de séparation : le point d'écoute", ["plan.py : draw_partition()"])
fil(s, ETAPES_PLAN, 0)
sites_plan = len({r["site"] for r in K["par_site"]} - set(K["hors_plan"]))
niveaux_donnees = [
    ("Campagne", "2023 : un an de suivi · 2026 : relevés courts"),
    ("Site", f"Kaw, Mataroni, RNRT… · {sites_plan} sites dans le plan"),
    ("Point d'écoute", f"un micro à un endroit (en 2023, la station) · {K['points_plan']} points"),
    ("Point × jour", "les enregistrements d'un point, un jour donné"),
    ("Enregistrement · 2 min", "l'unité tirée pour le test"),
    ("Extrait · 30 s", "l'unité écoutée au poste d'annotation"),
    ("Fenêtre · 3 s", "un embedding : l'unité vue par le modèle"),
]
Y0, DY, H = 1.9, 0.7, 0.6
for k, (nom, ex) in enumerate(niveaux_donnees):
    x, y = 0.6 + 0.15 * k, Y0 + k * DY
    w = 8.05 - x
    unite = k == 2
    box(s, x, y, w, H, TEAL if unite else PALER, radius=0.15)
    text(s, x + 0.25, y, 3.95 - x - 0.3, H, P(nom, size=17, bold=True, color="FFFFFF" if unite else INK, after=0), anchor="m")
    text(s, 4.0, y, 3.9, H, P(ex, size=14.5, color="FFFFFF" if unite else MUTED, after=0, line=0.9), anchor="m")
# accolades : au-dessus du point, de quoi faire les niveaux ; le point et dessous, jamais coupés
for k0, k1, c in ((0, 1, GOLD_DARK), (2, 6, TEAL)):
    ya, yb = Y0 + k0 * DY + 0.05, Y0 + k1 * DY + H - 0.05
    box(s, 8.3, ya, 0.06, yb - ya, c)
text(s, 8.6, Y0, 4.13, 2 * DY - 0.1, [
    P("Plus gros : des groupes de points", size=18, bold=True, color=GOLD_DARK, after=2),
    P("ils servent à faire les niveaux de test 2 et 3", size=16, color=MUTED, after=0),
], anchor="m")
card(s, 8.6, Y0 + 2 * DY, 4.13, 5 * DY - 0.1, [
    P("Toujours du même côté", size=20, bold=True, color=TEAL, after=8),
    P("Sous le point, tout partage le même micro, le même fond sonore, souvent les mêmes individus.", size=16, after=8),
    P(R("Couper plus fin = data leakage", bold=True), " : le modèle reconnaît le point, pas la grenouille, et le score est optimiste.", size=16, after=0),
])
notes(s, f"""
Première étape : quelle est la plus petite unité qu'on ne coupe jamais entre entraînement et test ?
Nos données s'emboîtent, de haut en bas. Une campagne, 2023 ou 2026. Dans une campagne, des sites : Kaw, Mataroni, RNRT… {sites_plan} sites dans le plan. Dans un site, des points d'écoute : un point, c'est un micro posé à un endroit ; en 2023, c'est la station, Kaw D par exemple, qui garde ses micros successifs. {K['points_plan']} points en tout. Un point enregistre plusieurs jours : les enregistrements d'un point un jour donné forment un couple point-jour, c'est par là que commence le tirage du test. Le jour seul n'est pas emboîté dans le point, un même jour du calendrier vaut pour tous les points ; c'est le couple qui l'est. Chaque jour, des enregistrements de 2 minutes ; je les écoute par extraits de 30 secondes ; et le modèle, lui, voit des fenêtres de 3 secondes, un embedding chacune.
L'unité de séparation, c'est le point d'écoute, en vert foncé. Tout ce qui est en dessous, couples point-jour, enregistrements, extraits, fenêtres, va toujours du même côté. Pourquoi pas plus fin ? Parce que sous le point, tout partage le même micro, le même fond sonore, souvent les mêmes individus. Si on coupait par fenêtre ou par enregistrement, le modèle n'aurait pas besoin de reconnaître la grenouille : il reconnaîtrait le point. C'est le data leakage, et le score serait optimiste. C'est un split groupé, au sens du GroupKFold, avec le point d'écoute comme groupe.
Et au-dessus du point, le site et la campagne, on s'en sert pour former des groupes de points : ce sont les niveaux 2 et 3 du test. C'est l'étape suivante.
""")

# ======================================================================== 1.2 · la partition
s = content(RUB[1], "La partition : chaque point va d'un seul côté, tirée une seule fois", ["plan.py : draw_partition()", "partition_v1.csv"])
fil(s, ETAPES_PLAN, 1)
part = K["partition"]
tot = K["points_plan"]
segs = [(f"entraînement · {part['entrainement']} points", part["entrainement"], PALE, INK), (f"niv. 1 · {part['niveau1']}", part["niveau1"], VERT, "FFFFFF"),
        (f"niveau 2 · {part['niveau2']}", part["niveau2"], BLEU, "FFFFFF"), (str(part["niveau3"]), part["niveau3"], ORANGE, "FFFFFF")]
text(s, 0.6, 1.8, 12.13, 0.32, P(f"LES {tot} POINTS DU PLAN", size=13, bold=True, color=MUTED, after=0))
x = 0.6
for nom, n, c, tc in segs:
    w = 12.13 * n / tot
    box(s, x, 2.15, w - 0.03, 0.55, c)
    text(s, x, 2.15, w - 0.03, 0.55, P(nom, size=15, color=tc, bold=True, align="c", after=0), anchor="m")
    x += w
niveaux = [
    ("NIVEAU 1", VERT, "Un nouveau micro, sur un site connu", "20 % des points de chaque site 2026", f"{part['niveau1']} points"),
    ("NIVEAU 2", BLEU, "Une nouvelle réserve", "un site 2026 entier : RNRT", f"{part['niveau2']} points"),
    ("NIVEAU 3", ORANGE, "Une nouvelle station, toute l'année", "une station 2023 sur deux par site", "Kaw D, Molokoï E, Trésor A"),
]
for k, (t, c, q, quoi, combien) in enumerate(niveaux):
    x = 0.6 + k * 4.15
    box(s, x, 2.95, 3.8, 2.75, PALER, radius=0.04)
    box(s, x, 2.95, 3.8, 0.1, c)
    text(s, x + 0.28, 3.17, 3.3, 2.45, [
        P(t, size=15, bold=True, color=c, after=6),
        P(q, size=22, bold=True, font="Cambria", after=10, line=0.95),
        P(R("on retire : ", color=MUTED), quoi, size=17, after=6),
        P(combien, size=17, bold=True, after=0),
    ])
card(s, 0.6, 5.9, 12.13, 1.0, [
    puce((("Tirée une seule fois · ", {"bold": True}), ("seed 2026, partition_v1.csv versionnée le 7 octobre, avant toute écoute", {})), size=17, after=4),
    puce((("Un point de test ne sert jamais · ", {"bold": True}), ("ni à l'entraînement, ni à la validation croisée, ni au seuil", {})), size=17, after=0),
], anchor="m")
notes(s, f"""
Deuxième étape : on répartit les {tot} points. Chacun va d'un seul côté, entraînement ou un des trois niveaux de test, et y reste.
Chaque niveau retire un groupe de points différent, et pose une question que l'ONF se posera.
Niveau 1 : un nouveau micro sur un site connu. On retire 20 % des points de chaque site 2026, au hasard : {part['niveau1']} points.
Niveau 2 : une nouvelle réserve. On retire un site 2026 entier, RNRT, {part['niveau2']} points. Nuance honnête : RNRT, c'est la réserve de Trésor, et une station de Trésor de 2023 est à l'entraînement. Ce n'est pas un site vierge.
Niveau 3 : une nouvelle station suivie toute l'année. On retire une station 2023 sur deux par site : Kaw D, Molokoï E, Trésor A.
Tout le reste, {part['entrainement']} points, va à l'entraînement.
Deux règles. La partition est tirée une seule fois, à seed fixe, et le fichier est versionné dans git le 7 octobre, avant toute écoute : on peut prouver qu'elle précède l'annotation, c'est l'équivalent d'un pré-enregistrement. Et un point de test ne sert jamais : ni à l'entraînement, ni à la validation croisée, ni au réglage du seuil.
Ce qu'on y gagne : la partition ne rend pas le modèle meilleur, elle dit où il casse. S'il chute au niveau 2, il faut des chants de chaque nouveau site ; au niveau 3, d'autres saisons.
Maintenant que chaque point a son côté, reste à choisir quoi écouter dans ces points.
""")

# ======================================================================== 1.3 · les lots d'entraînement
s = content(RUB[1], "Les lots d'entraînement : des quotas fixés d'avance, tirés au hasard", ["plan.py : training_lot()"])
fil(s, ETAPES_PLAN, 2)
TR = [("aube", 5, 7), ("pic du matin", 7, 9), ("journée", 9, 15), ("pic du soir", 15, 17), ("soir", 17, 20)]
H0, H1, XA, XB, YT = 5, 20, 0.6, 12.73, 1.85


def xh(h):
    return XA + (XB - XA) * (h - H0) / (H1 - H0)


for nom, h0, h1 in TR:
    pic = nom.startswith("pic")
    box(s, xh(h0) + 0.02, YT, xh(h1) - xh(h0) - 0.04, 0.55, GOLD if pic else PALE, radius=0.15)
    text(s, xh(h0), YT, xh(h1) - xh(h0), 0.55, P(nom, size=16, bold=True, color=INK, align="c", after=0), anchor="m")
for h in (5, 7, 9, 15, 17, 20):
    text(s, xh(h) - 0.4, YT + 0.58, 0.8, 0.3, P(f"{h} h", size=13, color=MUTED, align="c", after=0))
LP = L["par_strate"]
n_lot1 = sum(v for k, v in LP.items() if k.startswith("2026/"))
n_lot2 = sum(v for k, v in LP.items() if k.startswith("2023/"))
# lot 1 : 2026, trois extraits par point
box(s, 0.6, 2.95, 5.98, 3.35, PALER, radius=0.04)
box(s, 0.6, 2.95, 5.98, 0.09, VERT)
text(s, 0.88, 3.12, 5.4, 0.85, [P("LOT 1 · 2026", size=15, bold=True, color=VERT, after=2), P("3 extraits par point", size=24, bold=True, font="Cambria", after=0)])
for k, (t, w, c) in enumerate([("pic du matin", 1.55, GOLD), ("pic du soir", 1.45, GOLD), ("une autre, au hasard", 2.2, PALE)]):
    x = 0.88 + sum((1.55, 1.45, 2.2)[:k]) + 0.1 * k
    chip(s, x, 4.15, w, 0.5, t, c, color=INK, size=15)
text(s, 0.88, 4.9, 5.4, 1.3, [
    P(f"{L['points']['lot1']} points d'entraînement → {fr(n_lot1)} extraits", size=18, bold=True, after=6),
    P("la 3e tranche change d'un point à l'autre : aube, journée ou soir", size=15, color=MUTED, after=0),
])
# lot 2 : 2023, 50 extraits par station, quotas par période
box(s, 6.75, 2.95, 5.98, 3.35, PALER, radius=0.04)
box(s, 6.75, 2.95, 5.98, 0.09, TEAL)
text(s, 7.03, 3.12, 5.4, 0.85, [P("LOT 2 · 2023 · Kaw C, Molokoï F, Trésor B", size=15, bold=True, color=TEAL, after=2),
                                 P("50 extraits par station, sur l'année", size=24, bold=True, font="Cambria", after=0)])
periodes = [("haute · févr.–mars", "haute_fevmars"), ("haute · déc., janv., avr.", "haute"), ("transition · mai, juin, nov.", "transition"), ("basse · juil.–oct.", "basse")]
par_station = {cle: sum(v for k, v in LP.items() if k.startswith(f"2023/{cle}/")) // L["points"]["lot2"] for _, cle in periodes}
for k, (nom, cle) in enumerate(periodes):
    y = 4.08 + k * 0.42
    n = par_station[cle]
    text(s, 7.03, y, 2.75, 0.34, P(nom, size=14.5, color=INK, after=0), anchor="m")
    box(s, 9.8, y + 0.04, 2.3 * n / 17, 0.26, TEAL, radius=0.3)
    text(s, 9.8 + 2.3 * n / 17 + 0.1, y, 0.5, 0.34, P(str(n), size=15, bold=True, after=0), anchor="m")
text(s, 7.03, 5.82, 5.5, 0.4, P(R("puis, par période : ", color=MUTED), "60 % aux pics, 40 % ailleurs", size=15, after=0), anchor="m")
card(s, 0.6, 6.42, 12.13, 0.55, P(R("Dans chaque case · ", bold=True, color=TEAL), "jours au hasard → un enregistrement → un début d'extrait ; aucun score de détecteur", size=16, after=0), anchor="m", pad=0.25)
notes(s, f"""
Troisième étape : maintenant que chaque point a son côté, quoi écouter ? On ne peut pas tout écouter, 3 600 heures. On commence par l'entraînement, les lots.
En haut, les cinq tranches horaires de la journée, en heure locale, les mêmes partout dans le plan : l'aube de 5 à 7 heures, le pic du matin de 7 à 9, la journée de 9 à 15, le pic du soir de 15 à 17, et le soir jusqu'à 20 heures. Les pics, en or, ce sont les heures où A. blanci chante le plus.
Lot 1, les {L['points']['lot1']} points d'entraînement de 2026 : trois extraits de 30 secondes par point. Un au pic du matin, un au pic du soir, et un dans une des trois autres tranches, tirée au hasard pour chaque point. {fr(n_lot1)} extraits.
Lot 2, les trois stations d'entraînement de 2023, Kaw C, Molokoï F et Trésor B, qui ont enregistré toute l'année : cinquante extraits par station. D'abord un quota par période de l'année : 17 en haute saison de février-mars, 8 dans le reste de la haute saison, 10 en transition, 15 en saison basse. Puis, dans chaque période, 60 % aux pics, en alternant matin et soir, et le reste dans une autre tranche au hasard. « Sur l'année » veut dire réparti entre quatre périodes, pas régulièrement dans le temps : les 15 extraits de la saison basse peuvent tomber surtout en juillet-août.
Et dans chaque case, par exemple une station, une période, une tranche : on tire des jours au hasard, sans remise ; dans chaque jour, un enregistrement au hasard ; dans l'enregistrement, le début de l'extrait au hasard. Aucun score de détecteur ne choisit quoi écouter, sinon on n'annoterait que ce qu'un modèle trouve déjà.
Ces parts suréchantillonnent les heures et la saison où l'on attend des chants, pour avoir assez de positifs. Ce sont des choix de conception, pas le résultat d'un calcul d'effectif. Et ces lots ne sont pas repondérés : ils servent à apprendre, pas à mesurer. Pour mesurer, il y a le test.
""")

# ======================================================================== 1.4 · le test
s = content(RUB[1], "Le test : aléatoire stratifié, une strate = niveau × site × tranche", ["plan.py : evaluation_set()"])
fil(s, ETAPES_PLAN, 3)
x = 0.6
text(s, x, 1.85, 2.1, 0.55, P("Une strate =", size=22, bold=True, font="Cambria", after=0), anchor="m")
x += 2.1
for k, (t, c, w) in enumerate([("niveau", TEAL, 1.45), ("site", TEAL, 1.1), ("tranche horaire", GOLD_DARK, 2.5), ("période, en 2023", MUTED, 2.65)]):
    if k:
        text(s, x, 1.85, 0.45, 0.55, P("×", size=26, bold=True, color=MUTED, align="c", after=0), anchor="m")
        x += 0.45
    chip(s, x, 1.88, w, 0.5, t, c, size=18)
    x += w
ST = K["test"]["strates"]
text(s, 0.6, 2.7, 6.9, 0.32, P("LES 20 STRATES DU NIVEAU 1 : ENREGISTREMENTS TIRÉS", size=13, bold=True, color=MUTED, after=0))
cols_tr = [("aube", "aube"), ("pic_matin", "pic matin"), ("journee", "journée"), ("pic_soir", "pic soir"), ("soir", "soir")]
sites_n1 = sorted({k.split("/")[1] for k in ST if k.startswith("niveau1/")}, key=lambda si: -sum(v for k, v in ST.items() if k.startswith(f"niveau1/{si}/")))
NOMS = {"PatawaEst": "Patawa Est", "PatawaOuest": "Patawa Ouest"}
for j, (_, lab) in enumerate(cols_tr):
    text(s, 2.35 + j * 1.0, 3.05, 0.95, 0.3, P(lab, size=13, color=MUTED, align="c", after=0))
for i, si in enumerate(sites_n1):
    y = 3.4 + i * 0.58
    text(s, 0.6, y, 1.7, 0.5, P(NOMS.get(si, si), size=15, after=0), anchor="m")
    for j, (cle, _) in enumerate(cols_tr):
        pic = cle.startswith("pic")
        box(s, 2.35 + j * 1.0, y, 0.95, 0.5, GOLD if pic else PALE, radius=0.12)
        text(s, 2.35 + j * 1.0, y, 0.95, 0.5, P(str(ST.get(f"niveau1/{si}/{cle}", 0)), size=17, bold=True, align="c", after=0), anchor="m")
n_st = {lv: sum(1 for k in ST if k.startswith(lv + "/")) for lv in ("niveau1", "niveau2", "niveau3")}
text(s, 0.6, 5.8, 6.9, 0.35, P(f"niveau 2 : {n_st['niveau2']} strates (RNRT) · niveau 3 : {n_st['niveau3']} (avec les 4 périodes)", size=14, color=MUTED, after=0))
card(s, 7.75, 2.7, 4.98, 3.45, [
    P("Comment on remplit les strates", size=19, bold=True, color=TEAL, after=8),
    puce(f"{T['enregistrements']} enregistrements entiers de 2 min, un tiers par niveau", size=16, after=6),
    puce("dans un niveau : selon la taille de la strate, pics et période haute comptent double", size=16, after=6),
    puce("dans une strate : des couples (point, jour) au hasard, puis un enregistrement", size=16, after=0),
])
ex = ST.get("niveau1/Mataroni/pic_matin", 0)
card(s, 0.6, 6.3, 12.13, 0.67, P(R("Exemple · ", bold=True, color=GOLD_DARK), f"niveau 1 × Mataroni × pic du matin = les enregistrements de 7 h à 9 h des points de niveau 1 de Mataroni → {ex} tirés", size=16, after=0), bar=GOLD_DARK, anchor="m", pad=0.25)
notes(s, f"""
Quatrième étape : le test. Là, on veut mesurer, donc le tirage doit être plus rigoureux : un aléatoire stratifié.
Une strate, c'est une case d'un tableau. On croise le niveau, le site et la tranche horaire, et en 2023 la période de l'année. Exemple, en bas : niveau 1, Mataroni, pic du matin. C'est l'ensemble des enregistrements faits entre 7 et 9 heures par les points de niveau 1 de Mataroni. Dans cette case, on en a tiré {ex}.
À gauche, les 20 strates du niveau 1 : quatre sites, cinq tranches. Le niveau 2, c'est RNRT seul, donc cinq strates ; le niveau 3, trois sites, cinq tranches et quatre périodes, soixante strates. {sum(n_st.values())} en tout.
Comment on remplit : {T['enregistrements']} enregistrements entiers de 2 minutes, un tiers par niveau. Dans un niveau, chaque strate reçoit une part proportionnelle à sa taille, c'est-à-dire au nombre de couples point-jour qu'elle contient, et les pics et la haute saison comptent double. C'est pour ça qu'à Mataroni on a 14 enregistrements à chaque pic et 7 ou 8 dans les autres tranches. Puis, dans une strate, on tire des couples point-jour distincts au hasard, et un enregistrement au hasard dans chacun.
Pourquoi stratifier : chaque site et chaque heure ont leur part garantie, on peut doubler exprès les heures de chant, et surtout on sait exactement quelle chance avait chaque enregistrement d'être tiré. C'est l'étape suivante.
""")

# ======================================================================== 1.5 · le poids 1/π
s = content(RUB[1], "Une probabilité d'inclusion π connue : on repondère par 1/π", ["plan.py : evaluation_set()", "inventaire.py : weighted_prevalence()"])
fil(s, ETAPES_PLAN, 4)
etapes = [("Une strate h", "M_h couples (point, jour)"), ("Un couple tiré", "probabilité n_h / M_h"), ("Un enregistrement", "probabilité 1 / R"), ("π = n_h / M_h × 1 / R", "exacte, notée")]
for k, (t, d) in enumerate(etapes):
    x = 0.6 + k * 3.13
    box(s, x, 1.85, 2.78, 1.2, PALER, radius=0.06)
    box(s, x, 1.85, 2.78, 0.08, TEAL if k < 3 else GOLD)
    text(s, x + 0.1, 1.95, 2.58, 1.05, [P(t, size=19, bold=True, after=3, align="c"), P(d, size=16, color=MUTED, after=0, align="c")], anchor="m")
    if k < 3:
        arrow(s, x + 2.82, 2.45, x + 3.09, 2.45)
picture(s, FIG / "annotation" / "strates.png", 0.6, 3.3, w=6.5)
box(s, 7.45, 3.3, 5.28, 1.6, DARK, radius=0.05)
text(s, 7.45, 3.4, 5.28, 0.9, P("poids = 1 / π", size=38, bold=True, color=GOLD, font="Cambria", align="c", after=0), anchor="m")
text(s, 7.45, 4.3, 5.28, 0.45, P("Horvitz-Thompson (1952) : retour au programme réel", size=16, color="FFFFFF", align="c", after=0), anchor="m")
card(s, 7.45, 5.1, 5.28, 1.85, [
    P("Des négatifs aux mêmes heures", size=19, bold=True, color=GOLD_DARK, after=4),
    P("chaque strate qui donne des chants donne aussi des négatifs : le modèle n'apprend pas le fond du matin", size=16, after=0),
], bar=GOLD_DARK)
notes(s, """
Cinquième et dernière étape : on a doublé les pics dans le test, il faut le corriger quand on mesure.
Chaque enregistrement du test a une probabilité d'inclusion, notée π, comme dans Horvitz et Thompson : c'est la notation standard des sondages, et ça évite de la confondre avec p, la prévalence. Le tirage se fait en deux temps. Dans une strate h, il y a M_h couples point-jour ; on en tire n_h, donc chacun a une chance n_h sur M_h. Puis, dans le couple tiré, un enregistrement parmi R. π, c'est le produit, et il est noté pour chaque enregistrement dans le fichier du test.
Sur le graphique : les heures de pic, c'est 27 % du programme d'enregistrement, en gris. Dans les lots, en vert, 64 % ; dans le test, en orange, 56 %. On corrige avec l'estimateur de Horvitz-Thompson : chaque enregistrement du test pèse un sur π. Un enregistrement de pic, deux fois plus probable, pèse deux fois moins. On retombe sur le programme réel pour la prévalence, la précision et les fausses alarmes par heure.
Dernier point : pourquoi ne pas écouter seulement les pics ? L'encodeur entend le fond : le chœur d'oiseaux à l'aube, les insectes du soir. Si tous les positifs étaient du matin et tous les négatifs de midi, la tête apprendrait le fond du matin. Donc chaque strate qui donne des positifs donne aussi des négatifs, aux mêmes points, aux mêmes heures.
Voilà le plan. Il a été écrit et tiré avant d'écouter. Voyons maintenant ce que l'écoute a donné.
""")

# ======================================================================== transition · partie 2
section(2, ETAPES_JEU, """
Deuxième partie : ce que révèle le jeu annoté, une fois l'annotation finie. Cinq diapos : une vue d'ensemble, la rareté de l'espèce, ce que le test peut donc mesurer, la concentration des positifs, et trois options pour le jeu de test, que j'aimerais trancher avec vous.
""")

# ======================================================================== 5 · le jeu annoté
s = content(RUB[2], f"Le jeu annoté : {fr(A['extraits'])} extraits, {fr(A['heures'], 0)} h d'écoute", ["annotations/extraits_annotes.csv"])
fil(s, ETAPES_JEU, 0)
tuiles = [
    (fr(A["extraits"]), "extraits de 30 s écoutés, du 8 octobre au 24 novembre", TEAL),
    (fr(A["intervalles_surs"]), "chants sûrs d'A. blanci, délimités", VERT),
    (fr(A["faux_amis"]), "faux amis : des sons qui lui ressemblent", GOLD_DARK),
    (fr(A["intervalles_incertains"]), "« A. blanci ? » : comptés à part", MUTED),
]
for k, (b, t, c) in enumerate(tuiles):
    tile(s, 0.6 + k * 3.08, 1.9, 2.9, 2.0, b, t, color=c)
for k, (t, num, sous, c) in enumerate([
    ("Lots 1 et 2 · entraînement", f"{L['positifs']} / {L['ecoutes']}", f"extraits avec A. blanci ({pct(L['positifs'] / L['ecoutes'], 0)})", VERT),
    ("Test v1 · tenu à l'écart", f"{T['positifs']} / {T['enregistrements']}", f"enregistrements entiers avec A. blanci ({pct(T['positifs'] / T['enregistrements'], 0)})", ORANGE),
]):
    x = 0.6 + k * 6.15
    box(s, x, 4.15, 5.98, 2.8, PALER, radius=0.04)
    box(s, x, 4.15, 5.98, 0.1, c)
    text(s, x + 0.3, 4.4, 5.4, 2.4, [
        P(t, size=17, bold=True, color=c, after=6),
        P(num, size=48, bold=True, font="Cambria", after=4),
        P(sous, size=18, color=MUTED, after=0),
    ])
notes(s, f"""
Le jeu annoté, une fois l'annotation finie. {fr(A['extraits'])} extraits de 30 secondes écoutés entre le 8 octobre et le 24 novembre, {fr(A['heures'], 0)} heures d'écoute : {fr(A['plan'])} viennent du plan d'échantillonnage, {fr(A['files_qc'])} des files de contrôle qualité.
Dedans : {fr(A['intervalles_surs'])} chants sûrs d'A. blanci, délimités au poste d'annotation ; {fr(A['faux_amis'])} faux amis, des sons qui lui ressemblent, précieux comme négatifs difficiles ; et {fr(A['intervalles_incertains'])} « A. blanci ? », que je compte à part et jamais comme positifs.
Côté entraînement, les lots 1 et 2 : {L['positifs']} extraits positifs sur {L['ecoutes']}. Côté test, {T['positifs']} enregistrements entiers positifs sur {T['enregistrements']}.
""")

# ======================================================================== 6 · la rareté
s = content(RUB[2], f"{T['positifs']} positifs au test au lieu de 60 : l'espèce est rare", ["inventaire.py : weighted_prevalence()"])
fil(s, ETAPES_JEU, 1)
picture(s, FIG / "presentation_9" / "test_niveaux.png", 0.6, 1.95, h=4.9)
tile(s, 6.75, 1.95, 5.98, 1.95, pct(p1["ponderee"]), f"prévalence pondérée en 2026, niveau 1 (IC 95 % : 0 – {pct(p1['haut'])})", color=TERRA, big_size=48)
text(s, 6.75, 4.15, 5.98, 0.35, P("POUR 60 POSITIFS TIRÉS AU HASARD…", size=14, bold=True, color=MUTED, after=0))
for k, (n, c, tc, lab) in enumerate([(T["enregistrements"], SAGE, INK, "test v1"), (K["test_pour_60"], TERRA, "FFFFFF", "à écouter")]):
    y = 4.6 + k * 0.75
    w = 5.98 * n / K["test_pour_60"]
    box(s, 6.75, y, w, 0.58, c, radius=0.15)
    if k == 0:
        text(s, 6.75 + w + 0.15, y, 4.5, 0.58, P(f"{fr(n)} enregistrements · {lab}", size=19, bold=True, after=0), anchor="m")
    else:
        text(s, 6.95, y, 5.6, 0.58, P(f"≈ {fr(n)} enregistrements {lab}", size=19, bold=True, color=tc, after=0), anchor="m")
text(s, 6.75, 6.2, 5.98, 0.7, P("Pas un tirage raté : la rareté de l'espèce.", size=21, bold=True, font="Cambria", after=0))
notes(s, f"""
Je visais 60 positifs dans le test, une vingtaine par niveau ; j'en ai {T['positifs']}. Trois au niveau 1, aucun au niveau 2, {n3['positifs']} au niveau 3.
Pourquoi : la prévalence pondérée en 2026, au niveau 1, c'est {pct(p1['ponderee'])}, avec un intervalle de 0 à {pct(p1['haut'])}. Pour avoir 60 positifs en tirant au hasard, il faudrait écouter environ {fr(K['test_pour_60'])} enregistrements, pas {T['enregistrements']}.
Ce n'est pas un tirage raté : c'est la rareté de l'espèce dans les relevés 2026.
""")

# ======================================================================== 7 · ce que le test mesure
s = content(RUB[2], "Ce que le test v1 peut mesurer, niveau par niveau")
fil(s, ETAPES_JEU, 2)
picture(s, FIG / "presentation_9" / "ic_rappel.png", 0.6, 1.95, h=4.8)
text(s, 7.6, 2.05, 5.13, 4.8, [
    puce((("Niveau 1 · ", {"bold": True, "color": VERT}), ("3 sur 3 trouvés : rappel entre 0,44 et 1", {})), color=VERT, size=20, after=20),
    puce((("Niveau 2 · ", {"bold": True, "color": BLEU}), ("aucun chant : seulement les fausses alarmes par heure", {})), color=BLEU, size=20, after=20),
    puce((("Niveau 3 · ", {"bold": True, "color": ORANGE}), ("21 positifs : le seul rappel mesurable, à ± 0,13", {})), color=ORANGE, size=20, after=20),
    puce((("Avec 60 · ", {"bold": True, "color": MUTED}), ("0,80 – 0,95", {})), color=MUTED, size=20, after=0),
])
notes(s, """
Ce que ça veut dire concrètement, avec des intervalles de Wilson à 95 %.
Niveau 1 : même si le modèle trouve les trois positifs, l'intervalle du rappel va de 0,44 à 1. On ne sait rien.
Niveau 2 : aucun chant, donc pas de rappel du tout ; il ne mesure que les fausses alarmes par heure.
Niveau 3 : avec 21 positifs, un rappel mesuré de 0,90 a un intervalle de 0,71 à 0,97. Avec les 60 visés, ce serait 0,80 à 0,95.
""")

# ======================================================================== 8 · positifs déséquilibrés
s = content(RUB[2], "Des positifs concentrés : les sites de 2023, et un seul point", ["annotations/files_ecoute", "figures_onf.py"])
fil(s, ETAPES_JEU, 3)
picture(s, FIG / "presentation_9" / "site_tranche.png", 0.6, 1.9, w=7.5)
text(s, 0.6, 6.45, 7.5, 0.5, P("extraits avec A. blanci / extraits écoutés, lots et test, par tranche horaire", size=14, color=MUTED, after=0))
for k, (b, t, c) in enumerate([
    (pct(k23 / e23, 0), f"des extraits de 2023 ({k23} / {e23})", VERT),
    (pct(k26 / e26, 0), f"en 2026 ({k26} / {e26}) ; aucun à RNRT", TERRA),
    (pct(dom["part"], 0), "des fenêtres positives : un seul point", GOLD_DARK),
]):
    tile(s, 8.4, 1.9 + k * 1.72, 4.33, 1.58, b, t, color=c, big_size=36)
notes(s, f"""
La répartition des positifs est très déséquilibrée. Sur la carte, chaque case donne les extraits avec A. blanci sur les extraits écoutés, lots et test réunis, par site et par tranche horaire.
Les trois stations de 2023 portent l'essentiel : {k23} positifs sur {e23} extraits, {pct(k23 / e23, 0)}. En 2026, {k26} sur {e26}, {pct(k26 / e26, 0)}, presque tous à Mataroni, et aucun sur les {fr(SITES['RNRT']['recordings'])} enregistrements de RNRT écoutés par le test.
Et à l'intérieur même des positifs : {pct(dom['part'], 0)} des fenêtres positives d'entraînement, {fr(dom['fenetres'])} sur {fr(FEN['positives'])}, viennent d'un seul point en un seul jour, Trésor TEST-BLANCI en décembre 2018. Le risque : que la tête apprenne ce fond-là. La parade : chaque enregistrement pèse autant à l'entraînement, et les sites sans chant fournissent des négatifs variés.
""")

# ======================================================================== 9 · trois options
s = content(RUB[2], "Trois options pour le jeu de test", ["plan.py : evaluation_set()"])
fil(s, ETAPES_JEU, 4)
opts = [
    ("A", "Garder le test v1", VERT, ["Aucune écoute de plus", "Le plan reste celui d'avant l'écoute"], ["Rappel au seul niveau 3", "Pas de chiffre global"]),
    ("B", "Un test v2 ciblé", BLEU, ["Mêmes points tenus à l'écart, aux pics", f"Gabaret et Pai : {points_hors_plan} points jamais écoutés"], ["Des heures d'écoute en plus"]),
    ("C", "Refaire la partition", ROUGE, ["Plus de positifs, tout de suite"], ["Choisir le test après avoir vu les chants : choisir le résultat"]),
]
for k, (lettre, t, c, pour, contre) in enumerate(opts):
    x = 0.6 + k * 4.15
    box(s, x, 1.85, 3.8, 4.35, PALER, radius=0.04)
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
card(s, 0.6, 6.33, 12.13, 0.62, P(R("À trancher ensemble · ", bold=True, color=GOLD_DARK), "A ou B ? Si B, combien d'heures d'écoute, et où ?", size=20, after=0), bar=GOLD_DARK, anchor="m")
notes(s, """
Et donc la question que je veux vraiment discuter avec vous : que faire du jeu de test ?
Option A : on le garde tel quel, et on rapporte chaque niveau à part, avec son intervalle. Avantage : aucune écoute en plus, et le plan reste celui que j'ai écrit avant d'écouter. Inconvénient : le rappel ne se mesure qu'au niveau 3, le niveau 2 ne mesure que les fausses alarmes, et pas de chiffre global, qui ne serait en fait que celui du niveau 3.
Option B : un test v2 ciblé. On tire d'autres enregistrements sur les mêmes points tenus à l'écart, aux heures de pic et en saison haute, avec la probabilité de tirage notée, donc toujours repondérable. Et les relevés arrivés après mon tirage, Gabaret et Pai, n'ont jamais été écoutés : si l'espèce y est, ils pourraient porter un niveau 2 avec des chants. Inconvénient : des heures d'écoute, environ trois minutes par enregistrement.
Option C : refaire la partition là où sont les chants. Je la mets pour être complet, mais elle est exclue : choisir son test après avoir vu les données, c'est choisir son résultat. Et les points déjà écoutés ont servi à l'entraînement.
""")

# ======================================================================== transition · partie 3
section(3, ETAPES_SUITE, """
Dernière partie, courte : la suite du stage. Un jalon, la V1 à mi-décembre, puis trois chantiers jusqu'à la fin, en mars.
""")

# ======================================================================== 3.1 · la suite
s = content(RUB[3], "La V1 à mi-décembre, puis trois chantiers jusqu'en mars")
X0, X1, YB, HB = 0.8, 12.53, 2.6, 0.6
D1 = 180  # 15/09/2026 → 14/03/2027, en jours


def xj(j):
    return X0 + (X1 - X0) * j / D1


# (début, fin, nom, couleur, couleur du nom, début et fin du nom : il laisse la place au losange de la V1)
phases = [(0, 23, "Inventaire · QC", DARK2, "FFFFFF", 0, 23), (23, 70, "Annotation", TEAL, "FFFFFF", 23, 70), (70, 94, "Encodage", GOLD, INK, 70, 91),
          (94, 111, "Vacances", PALE, MUTED, 97, 111), (111, 180, "Sprint final", TERRA, "FFFFFF", 111, 180)]
for d0, d1, nom, c, tc, debut_texte, fin_texte in phases:
    xa, xb = xj(d0), xj(d1)
    box(s, xa + 0.02, YB, xb - xa - 0.04, HB, c, radius=0.18)
    text(s, xj(debut_texte), YB, xj(fin_texte) - xj(debut_texte), HB, P(nom, size=14, bold=True, color=tc, align="c", after=0), anchor="m")
mois = [(7.5, "sept."), (31, "oct."), (61.5, "nov."), (92, "déc."), (123, "janv."), (152.5, "févr."), (173.5, "mars")]
for j, m in mois:
    text(s, xj(j) - 0.5, YB + HB + 0.1, 1.0, 0.32, P(m, size=15, color=MUTED, align="c", after=0))
for j in (16, 47, 77, 108, 139, 167):
    box(s, xj(j) - 0.005, YB + HB + 0.08, 0.01, 0.3, SAGE)
text(s, X0, YB - 0.42, 2.5, 0.32, P("15 sept. · début", size=14, color=MUTED, after=0))
text(s, X1 - 2.5, YB - 0.42, 2.5, 0.32, P("fin · 14 mars", size=14, color=MUTED, align="r", after=0))
# aujourd'hui
xt = xj(78)
box(s, xt - 0.13, YB + HB + 0.08, 0.26, 0.22, INK, shape=MSO_SHAPE.ISOSCELES_TRIANGLE)
chip(s, xt - 0.95, YB + HB + 0.48, 1.9, 0.38, "aujourd'hui · 2 déc.", INK, size=14)
# V1, à la fin de l'encodage
xv = xj(94)
box(s, xv - 0.015, YB - 0.55, 0.03, 0.55, GOLD_DARK)
chip(s, xv - 1.05, YB - 0.97, 2.1, 0.42, "V1 · mi-décembre", GOLD_DARK, size=15)
box(s, xv - 0.24, YB + HB / 2 - 0.24, 0.48, 0.48, GOLD_DARK, shape=MSO_SHAPE.DIAMOND, line="FFFFFF")
text(s, 0.6, 4.2, 12, 0.32, P("APRÈS LA V1 : LE SPRINT FINAL", size=14, bold=True, color=TERRA, after=0))
chantiers = [
    ("Amélioration continue", TEAL, ["Réannoter, réentraîner", "V2, V3, V4…"]),
    ("Logiciel de bureau", BLEU, ["Poste d'annotation", "Détecteur, sans code"]),
    ("Élargissement du scope", ORANGE, ["Autres espèces, pluie, coups de feu", "Un article"]),
]
for k, (t, c, items) in enumerate(chantiers):
    x = 0.6 + k * 4.15
    box(s, x, 4.6, 3.8, 2.35, PALER, radius=0.05)
    box(s, x, 4.6, 3.8, 0.09, c)
    text(s, x + 0.28, 4.82, 3.3, 2.05, [P(t, size=21, bold=True, color=c, font="Cambria", after=10), *[puce(i, color=c, size=18, after=6) for i in items]])
notes(s, """
La suite. Le jalon : d'ici le 18 décembre, finir l'encodage du corpus (BirdNET et Perch sont faits), tester les têtes de classification sur les points tenus à l'écart, et déclarer un premier modèle officiel, la V1.
Pourquoi la mi-décembre : c'est pile la moitié de mon stage, du 15 septembre au 14 mars, et je pars en vacances le 18 décembre pour deux semaines. Un jalon propre, à mi-stage et avant les vacances.
Au retour, le sprint final, en trois chantiers. L'amélioration continue : réannoter et réentraîner pour faire des V2, V3, V4 ; les nouveaux lots seront choisis par le modèle, mais seulement pour l'entraînement, jamais sur les points de test. Le logiciel de bureau : le poste d'annotation et le détecteur, installables sans code, avec un guide de réentraînement pour l'ONF. Et l'élargissement du scope : les autres espèces qu'on m'a proposées, la détection de la pluie, des coups de feu, et un article.
""")

prs.save(SORTIE)
print(SORTIE, len(prs.slides), "diapos")
