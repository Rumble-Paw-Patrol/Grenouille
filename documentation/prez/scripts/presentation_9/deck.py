# ruff: noqa: E501
"""Présentation n° 9, v3 : point de suivi à mi-stage avec les trois encadrants (2 décembre 2026).
10 diapos sur trois parties : le plan d'échantillonnage (3), ce que révèle le jeu annoté (5), la
suite (1). Une idée par diapo, corps de 16 à 22 pt, des graphiques plutôt que des paragraphes ; le
détail est dans les notes de l'orateur. Charte de la n° 5 v2 ; transition « Poussée » depuis la
droite sur chaque diapo.

    uv run python documentation/prez/scripts/presentation_9/chiffres.py
    uv run python documentation/prez/scripts/presentation_9/figures.py
    uv run --with python-pptx python documentation/prez/scripts/presentation_9/deck.py [sortie.pptx]

Lit `rapports/presentation_9/chiffres.json`, les figures de `figures/presentation_9/` (figures.py),
`figures/annotation/strates.png` et `figures/titre.png`.
Sortie par défaut : `documentation/prez/presentation_9_suivi_v3.pptx` ; ne jamais relancer par-dessus
une version que Léonard a retouchée à la main (passer une autre sortie)."""

from __future__ import annotations

import json
import random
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
SORTIE = Path(sys.argv[1]) if len(sys.argv) > 1 else PREZ / "presentation_9_suivi_v3.pptx"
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
for k, t in enumerate(["Le plan d'échantillonnage", "Ce que révèle le jeu annoté", "La suite du stage"]):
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

# ======================================================================== 2 · split groupé par point d'écoute
s = content("PLAN D'ÉCHANTILLONNAGE", "Train/test split groupé par point d'écoute, contre le data leakage", ["plan.py : draw_partition()", "partition_v1.csv"])
TRAIN_C, TEST_C = SAGE, ORANGE
alea = random.Random(7)
grilles = [
    ("Split aléatoire, par fenêtre", ROUGE, [[alea.random() < 0.25 for _ in range(12)] for _ in range(4)],
     "Les fenêtres voisines d'un même enregistrement tombent des deux côtés : le modèle reconnaît le fond du point, le score est optimiste."),
    ("Split groupé : groups = point d'écoute", VERT, [[r == 2] * 12 for r in range(4)],
     "Tout un point va du même côté : le test mesure un micro jamais entendu, comme sur une future campagne."),
]
for k, (titre, c, grille, legende) in enumerate(grilles):
    x0 = 0.6 + k * 6.23
    box(s, x0, 1.8, 5.9, 3.45, PALER, radius=0.04)
    box(s, x0, 1.8, 5.9, 0.08, c)
    text(s, x0 + 0.25, 1.95, 5.4, 0.4, P(titre, size=19, bold=True, color=c, after=0))
    for r, ligne in enumerate(grille):
        y = 2.45 + r * 0.42
        text(s, x0 + 0.25, y, 0.85, 0.34, P(f"point {r + 1}", size=13, color=MUTED, after=0), anchor="m")
        for j, est_test in enumerate(ligne):
            box(s, x0 + 1.1 + j * 0.39, y, 0.33, 0.33, TEST_C if est_test else TRAIN_C, radius=0.12)
    text(s, x0 + 0.25, 4.2, 5.4, 1.0, P(legende, size=16, after=0))
text(s, 0.6, 5.32, 12.13, 0.32, [P(R("■ ", color=TRAIN_C), "entraînement     ", R("■ ", color=TEST_C), "test     ■ = une fenêtre de 3 s (un embedding)", size=14, color=MUTED, after=0)])
regles = [("Partition tirée une fois", "seed fixe, partition_v1.csv versionnée avant l'annotation"),
          ("Pas de biais de sélection", "aucun score de détecteur dans le tirage"),
          ("Test hors de tout réglage", "ni entraînement, ni validation croisée, ni seuil")]
for k, (t, d) in enumerate(regles):
    x = 0.6 + k * 4.15
    box(s, x, 5.8, 3.8, 1.18, PALE, radius=0.06)
    text(s, x + 0.2, 5.82, 0.5, 1.14, P(str(k + 1), size=30, bold=True, color=TEAL, font="Cambria", after=0), anchor="m")
    text(s, x + 0.75, 5.85, 2.95, 1.1, [P(t, size=17, bold=True, after=2, line=0.95), P(d, size=14.5, color=MUTED, after=0)], anchor="m")
notes(s, f"""
Le cœur de la réunion : le train/test split.
Le piège en bioacoustique, c'est le data leakage. Si on découpe au hasard par fenêtre de 3 secondes, à gauche, les fenêtres d'un même enregistrement tombent des deux côtés. Elles sont quasi identiques : même fond sonore, même individu, même micro. Le modèle n'a pas besoin de reconnaître la grenouille, il reconnaît le point d'écoute. Le score est optimiste, et il ne prédit rien sur une nouvelle campagne. Découper par enregistrement ne suffit pas non plus : deux enregistrements du même micro partagent la même signature.
Donc, à droite, un split groupé, au sens du GroupKFold : le groupe, c'est le point d'écoute, un micro posé à un endroit. Tout ce qui vient d'un point va du même côté. Le test mesure alors la performance sur un micro jamais entendu. On peut aussi grouper plus gros, par site ou dans le temps : ce sont nos trois niveaux de test, diapo suivante après le tirage.
Trois règles. Un : la partition des {K['points_plan']} points est tirée une seule fois, à seed fixe, et le fichier est versionné dans git avant toute annotation : on peut prouver qu'elle précède l'écoute, c'est l'équivalent d'un pré-enregistrement. Deux : aucun score de détecteur ne choisit ce que j'annote dans le tirage, sinon on n'annote que ce qu'un modèle trouve déjà, et le test mesure ce biais de sélection. Trois : un point de test ne sert jamais, ni à l'entraînement, ni à la validation croisée, ni au réglage du seuil.
""")

# ======================================================================== 3 · l'aléatoire stratifié
s = content("PLAN D'ÉCHANTILLONNAGE", "Aléatoire stratifié : les pics doublés, puis repondérés", ["plan.py", "inventaire.py : weighted_prevalence()"])
etapes = [("Une strate", "heure × site (× saison)"), ("Un point, un jour", "au hasard"), ("Un enregistrement", "au hasard"), ("Sa probabilité π", "exacte, notée")]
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
    P("sinon le modèle apprend le fond du matin, pas la grenouille", size=17, after=0),
], bar=GOLD_DARK)
notes(s, """
La méthode de tirage : de l'aléatoire stratifié. Une strate, c'est une tranche horaire sur un site, et en 2023 une saison en plus. Dans une strate, on tire un couple point-jour au hasard, puis un enregistrement au hasard, au plus un par point, jour et tranche. L'intérêt : la probabilité de tirage de chaque enregistrement est connue exactement, et notée.
Sur le graphique : les heures de pic, c'est 27 % du programme d'enregistrement, en gris. Dans mes lots, en vert, c'est 64 % ; dans le test, en orange, 56 %. On les a doublées exprès pour récolter des chants. Et on corrige après coup avec l'estimateur de Horvitz-Thompson : chaque enregistrement pèse un sur sa probabilité de tirage. On retombe sur le programme réel pour la prévalence, la précision et les fausses alarmes par heure.
Pourquoi ne pas écouter seulement les pics ? L'encodeur entend le fond : le chœur d'oiseaux à l'aube, les insectes du soir. Si tous les positifs étaient du matin et tous les négatifs de midi, la tête apprendrait le fond du matin. Donc chaque strate qui donne des positifs donne aussi des négatifs, aux mêmes points, aux mêmes heures.
""")

# ======================================================================== 4 · trois niveaux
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
    box(s, x, 2.6, 3.8, 3.3, PALER, radius=0.04)
    box(s, x, 2.6, 3.8, 0.1, c)
    text(s, x + 0.28, 2.85, 3.3, 3.0, [
        P(t, size=15, bold=True, color=c, after=6),
        P(q, size=23, bold=True, font="Cambria", after=12, line=0.95),
        P(quoi, size=18, color=MUTED, after=10),
        P(f"{nv['n']} enregistrements au test", size=18, bold=True, after=0),
    ])
card(s, 0.6, 6.1, 12.13, 0.85, P(R("Où le score chute dit quoi annoter · ", bold=True, color=TEAL), "niveau 2 → des chants de chaque nouveau site ; niveau 3 → d'autres saisons", size=18, after=0), anchor="m")
notes(s, """
Les trois niveaux du test : trois questions que l'ONF se posera.
Niveau 1 : j'ajoute un micro sur un site que je suis déjà. 20 % des points de chaque site 2026, au hasard.
Niveau 2 : je pars en campagne dans une autre réserve. RNRT entier est mis de côté, quarante points. Nuance honnête : RNRT, c'est la réserve de Trésor, et une station de Trésor de 2023 est à l'entraînement. Ce n'est pas un site vierge.
Niveau 3 : je suis une station toute l'année. Une station 2023 sur deux par site est mise de côté.
Le test v1, c'est 250 enregistrements entiers de deux minutes, à parts égales entre les trois niveaux. Un point tenu à l'écart ne sert jamais : ni à l'entraînement, ni à la validation croisée, ni au réglage du seuil.
La partition ne rend pas le modèle meilleur, elle dit où il casse, et donc quoi annoter ensuite : s'il chute au niveau 2, des chants de chaque nouveau site ; au niveau 3, d'autres saisons.
""")

# ======================================================================== 5 · le jeu annoté
s = content("LE JEU ANNOTÉ", f"Le jeu annoté : {fr(A['extraits'])} extraits, {fr(A['heures'], 0)} h d'écoute", ["annotations/extraits_annotes.csv"])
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
s = content("LE JEU ANNOTÉ", f"{T['positifs']} positifs au test au lieu de 60 : l'espèce est rare", ["inventaire.py : weighted_prevalence()"])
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
s = content("LE JEU ANNOTÉ", "Ce que le test v1 peut mesurer, niveau par niveau")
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
s = content("LE JEU ANNOTÉ", "Des positifs concentrés : les sites de 2023, et un seul point", ["annotations/files_ecoute", "figures_onf.py"])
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
s = content("LE JEU ANNOTÉ", "Trois options pour le jeu de test", ["plan.py : evaluation_set()"])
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

# ======================================================================== 10 · la suite
s = content("LA SUITE", "La V1 à mi-décembre, puis trois chantiers jusqu'en mars")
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
