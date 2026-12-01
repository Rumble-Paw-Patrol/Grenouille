# ruff: noqa: E501
"""Présentation n° 9 : point de suivi à mi-stage avec les trois encadrants (2 décembre 2026).
12 diapos, charte de la n° 5 v2 (fond blanc, pastille de rubrique, titre Cambria, badges CODE,
cartes à liseré) ; transition « Poussée » depuis la droite sur chaque diapo. Notes orateur dans
chaque diapo.

    uv run python documentation/prez/scripts/presentation_9/chiffres.py
    uv run --with python-pptx python documentation/prez/scripts/presentation_9/deck.py [sortie.pptx]

Lit `rapports/presentation_9/chiffres.json` (écrit par `chiffres.py`) et deux figures déjà
versionnées : `figures/titre.png`, `figures/annotation/strates.png`.
Sortie par défaut : `documentation/prez/presentation_9_suivi.pptx` ; ne jamais relancer par-dessus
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
FIG = DEPOT / "documentation" / "prez" / "figures"
SORTIE = Path(sys.argv[1]) if len(sys.argv) > 1 else DEPOT / "documentation" / "prez" / "presentation_9_suivi.pptx"
K = json.loads((DEPOT / "rapports" / "presentation_9" / "chiffres.json").read_text(encoding="utf-8"))

DARK, DARK2, INK, MUTED, SAGE = "0E2A24", "173D34", "1B2A24", "5B6B63", "A7BFB2"
PALE, PALER, GOLD, TEAL, TERRA, GOLD_DARK = "E4EEE8", "F3F7F4", "E9B44C", "2A7F72", "C8553D", "9A6B0F"
VERT, ORANGE, BLEU, ROUGE = "2E8B57", "D9822B", "3E7CB1", "C0492F"
NOM_SITE = {"Molokoi": "Molokoï", "Tresor": "Trésor", "PatawaEst": "Patawa Est", "PatawaOuest": "Patawa Ouest"}

prs = Presentation()
prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
BLANK = prs.slide_layouts[6]
PAGE = [0]


def fr(x, d=0):
    """Nombre à la française : espace fine dans les milliers, virgule décimale."""
    s = f"{x:,.{d}f}".replace(",", " ").replace(".", ",")
    return s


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
        sh.line.width = Pt(0.75)
    else:
        sh.line.fill.background()
    sh.shadow.inherit = False
    sh.text_frame.text = ""
    return sh


def R(text, **kw):
    return (text, kw)


def P(*runs, size=13, color=INK, bold=False, after=4, align="l", font="Calibri", line=None):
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
    text(s, 12.33, 7.08, 0.5, 0.25, P(str(PAGE[0]), size=9, color=color, align="r"))


def code(s, modules):
    """Badges CODE en haut à droite : le premier module le plus à droite."""
    x = 12.73
    for m in modules:
        w = 0.094 * len(m) + 0.24
        x -= w
        box(s, x, 0.4, w, 0.32, "FFFFFF", radius=0.2, line=SAGE)
        text(s, x, 0.4, w, 0.32, P(m, size=10.5, color=DARK, bold=True, font="Consolas", align="c"), anchor="m")
        x -= 0.1
    text(s, x - 0.62, 0.4, 0.62, 0.32, P("CODE", size=9, color=MUTED, bold=True, align="r"), anchor="m")


def content(rubrique, titre, modules=()):
    s = prs.slides.add_slide(BLANK)
    s.background.fill.solid()
    s.background.fill.fore_color.rgb = rgb("FFFFFF")
    w = 0.083 * len(rubrique) + 0.32
    box(s, 0.6, 0.4, w, 0.32, PALE)
    text(s, 0.6, 0.4, w, 0.32, P(rubrique, size=10, color=TEAL, bold=True, align="c"), anchor="m")
    text(s, 0.6, 0.8, 12.13, 0.85, P(titre, size=21, color=INK, bold=True, font="Cambria", line=0.95), name="Titre")
    if modules:
        code(s, modules)
    page_number(s)
    pousse(s)
    return s


def label(s, x, y, w, t, color=TEAL):
    text(s, x, y, w, 0.24, P(t.upper(), size=11, color=color, bold=True))


def card(s, x, y, w, h, paras, bar=TEAL, fill=PALER, pad=0.26):
    box(s, x, y, w, h, fill, radius=0.06)
    box(s, x, y + 0.09, 0.06, h - 0.18, bar)
    return text(s, x + pad, y + 0.12, w - pad - 0.18, h - 0.22, paras)


def tile(s, x, y, w, h, big, small, color=TEAL):
    box(s, x, y, w, h, PALER, radius=0.06)
    text(s, x + 0.2, y + 0.1, w - 0.4, 0.56, P(big, size=28, color=color, bold=True, font="Cambria"))
    text(s, x + 0.2, y + 0.68, w - 0.4, h - 0.75, P(small, size=11.5, color=MUTED))


def picture(s, path, x, y, w=None, h=None):
    return s.shapes.add_picture(str(path), Inches(x), Inches(y), Inches(w) if w else None, Inches(h) if h else None)


def arrow(s, x1, y1, x2, y2, color=SAGE, width=1.5):
    c = s.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
    c.line.color.rgb = rgb(color)
    c.line.width = Pt(width)
    ln = c.line._get_or_add_ln()
    ln.append(ln.makeelement(qn("a:tailEnd"), {"type": "triangle", "w": "med", "len": "med"}))
    return c


def table(s, x, y, w, rows, widths, size=12, header_fill=DARK, row_h=0.42, first_col_bold=True):
    nr, nc = len(rows), len(rows[0])
    gt = s.shapes.add_table(nr, nc, Inches(x), Inches(y), Inches(w), Inches(row_h * nr))
    tbl = gt.table
    tblPr = gt._element.graphic.graphicData.tbl.tblPr
    tblPr.set("firstRow", "0")
    tblPr.set("bandRow", "0")
    for j, cw in enumerate(widths):
        tbl.columns[j].width = Inches(cw)
    for i, row in enumerate(rows):
        tbl.rows[i].height = Inches(row_h)
        for j, val in enumerate(row):
            cell = tbl.cell(i, j)
            cell.margin_left = cell.margin_right = Inches(0.08)
            cell.margin_top = cell.margin_bottom = Inches(0.04)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            cell.fill.solid()
            cell.fill.fore_color.rgb = rgb(header_fill if i == 0 else (PALER if i % 2 else "FFFFFF"))
            tf = cell.text_frame
            tf.word_wrap = True
            t, kw = (val, {}) if isinstance(val, str) else val
            tf.text = ""
            run = tf.paragraphs[0].add_run()
            run.text = t
            f = run.font
            f.name = kw.get("font", "Calibri")
            f.size = Pt(kw.get("size", size))
            f.bold = kw.get("bold", i == 0 or (j == 0 and first_col_bold))
            f.color.rgb = rgb(kw.get("color", "FFFFFF" if i == 0 else INK))
    return gt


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
p3 = PV["niveau3"]


def niv(n):
    return T["par_niveau"][n]


# ======================================================================== 1 · titre et ordre du jour
s = prs.slides.add_slide(BLANK)
s.background.fill.solid()
s.background.fill.fore_color.rgb = rgb(DARK)
picture(s, FIG / "titre.png", 8.6, 0, 4.733, 7.5)
pastille = "STAGE ONF GUYANE · SUIVI N° 9 · MI-STAGE"
w = 0.09 * len(pastille) + 0.3
box(s, 0.6, 0.55, w, 0.36, DARK2)
text(s, 0.6, 0.55, w, 0.36, P(pastille, size=11, color="FFFFFF", bold=True, align="c"), anchor="m")
text(s, 0.6, 1.1, 7.7, 1.6, [
    P("Détection acoustique d'", R("Anomaloglossus blanci", italic=True), size=32, color="FFFFFF", bold=True, font="Cambria", after=6, line=0.95),
    P("La méthode, ses failles, et la suite", size=20, color=SAGE),
])
text(s, 0.6, 2.85, 7.7, 0.35, P("Léonard Laplace-Palette · 2 décembre 2026", size=14, color=GOLD, bold=True))
ordre = [
    ("1", "Où on en est", "2"),
    ("2", "S'approprier la base : inventaire et contrôle qualité", "3 – 4"),
    ("3", "Le plan d'échantillonnage : stratifié, trois niveaux", "5 – 7"),
    ("4", "Ce que l'annotation a révélé : failles, erreurs, options", "8 – 10"),
    ("5", "La suite : la V1 à mi-décembre, puis le sprint final", "11 – 12"),
]
text(s, 0.6, 3.45, 7.7, 0.3, P("ORDRE DU JOUR", size=11, color=SAGE, bold=True))
for k, (n, t, pages) in enumerate(ordre):
    y = 3.85 + k * 0.6
    box(s, 0.6, y, 7.6, 0.5, DARK2, radius=0.12)
    text(s, 0.78, y, 0.4, 0.5, P(n, size=18, color=GOLD, bold=True, font="Cambria"), anchor="m")
    text(s, 1.2, y, 5.6, 0.5, P(t, size=14, color="FFFFFF"), anchor="m")
    text(s, 6.7, y, 1.35, 0.5, P(f"diapos {pages}" if "–" in pages else f"diapo {pages}", size=11, color=SAGE, align="r"), anchor="m")
page_number(s)
pousse(s)
notes(s, """
Bonjour à tous les trois. C'est la première fois que vous êtes tous là en même temps, donc j'en profite : ce n'est pas une présentation sur le machine learning, c'est un point sur la méthode et sur la suite du stage.
Cinq sujets. D'abord où j'en suis, en une diapo. Ensuite comment je me suis approprié la base de données : les fonctions d'inventaire et de contrôle qualité. Puis le cœur de la réunion : le plan d'échantillonnage, c'est-à-dire comment j'ai séparé entraînement et test. Ensuite ce que l'annotation a révélé : les failles, mes erreurs, et trois options pour le jeu de test, dont j'aimerais vraiment discuter avec vous. Et pour finir, la suite : un premier modèle officiel à la mi-décembre, puis le sprint final, et la question d'un article.
N'hésitez pas à m'interrompre.
""")

# ======================================================================== 2 · où on en est
s = content("OÙ EN EST-ON", "Un détecteur pour des points d'écoute jamais entendus : les données, la chaîne, où j'en suis")
tiles = [
    (fr(B["recordings"]), f"enregistrements de 2 min inventoriés, {fr(B['hours'])} h, de 2023 à 2026", TEAL),
    (f"{B['sites']} sites", f"{B['points']} points d'écoute, {B['recorders']} enregistreurs", TEAL),
    (fr(B["excluded"]), f"écartés par le contrôle qualité ({pct(B['excluded'] / B['recordings'])}), dont {fr(cdr_ecartes)} à CDR", TERRA),
    (fr(A["extraits"]), f"extraits écoutés, {fr(A['heures'], 0)} h d'écoute, du 8 octobre au 24 novembre", VERT),
]
for k, (b, sm, c) in enumerate(tiles):
    tile(s, 0.6 + k * 3.08, 1.75, 2.93, 1.3, b, sm, color=c)
label(s, 0.6, 3.3, 8, "La chaîne, de la carte SD au détecteur")
etapes = [
    ("Inventaire", "FAIT", VERT), ("Contrôle qualité", "FAIT", VERT), ("Annotation", "FAIT · lot 1, test v1", VERT),
    ("Encodage", "EN COURS", ORANGE), ("Têtes de classification", "EN COURS", ORANGE),
    ("Modèle V1", "MI-DÉCEMBRE", GOLD_DARK), ("Logiciel de bureau", "ENSUITE", MUTED),
]
bw, gap = 1.58, 0.17
for k, (nom, etat, c) in enumerate(etapes):
    x = 0.6 + k * (bw + gap)
    box(s, x, 3.62, bw, 1.05, PALER, radius=0.08)
    box(s, x, 3.62, bw, 0.07, c)
    text(s, x + 0.12, 3.75, bw - 0.24, 0.9, [P(nom, size=13, bold=True, after=4), P(etat, size=10.5, color=c, bold=True)])
    if k < len(etapes) - 1:
        arrow(s, x + bw + 0.01, 4.15, x + bw + gap - 0.01, 4.15, color=SAGE)
card(s, 0.6, 4.9, 6.0, 2.0, [
    P("L'objectif", size=14, bold=True, color=TEAL, after=4),
    P("Un détecteur d'A. blanci qui marche sur les points d'écoute des futures campagnes, des couples micro et lieu qu'il n'a jamais entendus, et que l'ONF utilise et réentraîne sans écrire de code.", size=13, after=4),
    P("Le rappel d'abord : une absence manquée ne se rattrape pas, une fausse alerte se vérifie.", size=12, color=MUTED),
])
card(s, 6.73, 4.9, 6.0, 2.0, [
    P("Les encodeurs, en une phrase", size=14, bold=True, color=GOLD_DARK, after=4),
    P("Quatre réseaux pré-entraînés, gelés : Perch 2.0, BirdNET 2.4, BirdNET+ 3.0, AudioProtoPNet. Critères dans l'ordre : licence libre (un filtre), performance sur des points tenus à l'écart, facilité d'utilisation, durée d'encodage.", size=13, after=4),
    P("Les deux non libres ne servent que de repères à battre. Le choix se fera sur nos données.", size=12, color=MUTED),
], bar=GOLD_DARK)
notes(s, f"""
Où on en est, en une diapo.
Les données : {fr(B['recordings'])} enregistrements de deux minutes, {fr(B['hours'])} heures, dix sites, {B['points']} points d'écoute. {fr(B['excluded'])} enregistrements sont écartés par le contrôle qualité, dont {fr(cdr_ecartes)} à CDR ; on y revient. Et j'ai écouté {fr(A['extraits'])} extraits, dix-sept heures d'écoute, entre le 8 octobre et le 24 novembre.
La chaîne : inventaire, contrôle qualité, annotation sont faits. L'encodage et les têtes de classification sont en cours. Le premier modèle officiel, la V1, c'est pour la mi-décembre. Ensuite le logiciel de bureau.
L'objectif, je le rappelle : un détecteur qui marche sur des points d'écoute qu'il n'a jamais entendus. C'est ça qui va conditionner toute la méthode d'évaluation qu'on va voir. Et le rappel compte plus que la précision : une fausse alerte, on la vérifie à l'oreille ; une absence manquée, on ne la rattrape jamais.
Les encodeurs, je ne m'y attarde pas : quatre réseaux pré-entraînés, on les compare sur nos propres données. La licence est un filtre : un encodeur non libre n'ira pas dans le livrable, il sert seulement de repère.
""")

# ======================================================================== 3 · quatre fonctions
s = content("S'APPROPRIER LA BASE · 1/2", "Quatre fonctions en exemple : ce qu'elles rendent, ce qu'elles nous ont appris", ["qc.py", "inventaire.py"])
label(s, 0.6, 1.72, 6, "Inventaire · lecture seule, rien n'est écrit")
label(s, 6.78, 1.72, 6, "Contrôle qualité · seul à poser les drapeaux", color=GOLD_DARK)


def fonction(x, y, nom, question, sortie, appris, color=TEAL, h=2.4):
    box(s, x, y, 5.95, h, PALER, radius=0.05)
    box(s, x, y + 0.08, 0.06, h - 0.16, color)
    text(s, x + 0.25, y + 0.1, 5.55, h - 0.18, [
        P(nom, size=13, bold=True, color=color, font="Consolas", after=4),
        P(R("Question · ", bold=True, color=MUTED), question, size=12, after=4),
        P(R("Sortie · ", bold=True, color=MUTED), sortie, size=12, after=4),
        P(R("Appris · ", bold=True, color=MUTED), appris, size=12),
    ])


k_, m_, t_, c_, r_ = (SITES[x] for x in ("Kaw", "Molokoi", "Tresor", "CDR", "RNRT"))
fonction(0.6, 2.02, 'counts_by(rec, ["dataset", "site"])',
         "combien d'enregistrements, d'heures, de micros, de jours, d'écartés, par site, micro, jour ou heure ?",
         f"une ligne par groupe. Kaw 2023 : {fr(k_['recordings'])} enr., {k_['recorders']} micros, {k_['days']} jours ; RNRT : {fr(r_['recordings'])} enr., {r_['recorders']} micros, {r_['days']} jours.",
         "deux jeux de nature opposée : des stations suivies un an (les saisons), des relevés d'une semaine avec des dizaines de micros (les lieux).")
fonction(0.6, 4.55, 'clock_lag_correlation(rec, "SMA14636", "SMA14163")',
         "à quel décalage le niveau sonore d'un micro à l'horloge douteuse colle-t-il à celui d'un voisin sain, à 150 m ?",
         "une ligne par décalage essayé : corrélation r et nombre de créneaux communs. Reculé d'1 h : r = 0,57 ; sans décalage : r = 0,34.",
         "l'en-tête de SMA14636 avance d'une heure du 20/02 au 11/04/2024 : 1 521 enregistrements recalés.")
fonction(6.78, 2.02, "qc_indices(wav, sr)",
         "une piste est-elle exploitable : muette, saturée, étouffée ?",
         "niveau (dBFS), crête, part de saturation, hf_ratio (part de l'énergie au-dessus de 2 kHz, spectre de Welch). CDR, SMA14636, 25/12/2025 19 h : piste 0 à 0,003, piste 1 à 0,785.",
         "un sac garde les basses et perd les aigus ; le ratio ne dépend pas du gain (6 ou 18 dB). Seuil de 5 % calé à la main sur 8 enregistrements.", color=GOLD_DARK)
fonction(6.78, 4.55, "muffled_cusum(series)",
         "une piste est-elle étouffée de façon durable, ou est-ce un enregistrement sourd isolé ?",
         "les pistes retenues étouffées, micro par micro. Carte CUSUM de Page (1954) sur log10(hf_ratio) : un sac est retenu au 4e enregistrement, un enregistrement seul jamais.",
         "l'étouffement est un état qui dure (trois fois moins de suites courtes qu'au hasard) ; il se concentre à CDR autour de Noël 2025.", color=GOLD_DARK)
text(s, 0.6, 7.03, 11.5, 0.3, P(f"inventaire.py : 71 fonctions testées sur un jeu fictif ; chaque chiffre lié à l'empreinte de la base ({B['empreinte'][:8]}…). A. blanci entendu : jamais écarté.", size=10.5, color=MUTED))
notes(s, """
Pour m'approprier la base, j'ai écrit deux familles de fonctions. Je vous en montre deux de chaque, pour que vous voyiez ce qui sort concrètement.
À gauche, l'inventaire. Ces fonctions ne font que lire : la base est ouverte en lecture seule, rien n'est modifié. counts_by, c'est la plus simple : on lui donne la table des enregistrements et un regroupement, par site, par micro, par jour, par heure, et elle rend une ligne par groupe avec le nombre d'enregistrements, d'heures, de micros, de jours et d'écartés. C'est elle qui montre qu'on a deux jeux de nature opposée : en 2023, trois stations suivies un an, qui donnent les saisons ; en 2026, des relevés d'une semaine avec des dizaines de micros, qui donnent la diversité des lieux. Ça, ça va peser sur tout le plan d'échantillonnage.
clock_lag_correlation, c'est plus fin : un micro de Molokoï avait deux heures différentes, celle du nom de fichier et celle de l'en-tête. Laquelle croire ? On compare son niveau sonore à celui d'un micro voisin, à 150 mètres, en essayant plusieurs décalages. Une averse s'entend sur les deux en même temps. Reculé d'une heure, la corrélation monte à 0,57 ; sans décalage elle est à 0,34. Donc l'en-tête avait une heure d'avance : 1 521 enregistrements recalés.
À droite, le contrôle qualité. qc_indices lit le son d'une piste et rend quelques indices, dont le plus utile : la part de l'énergie au-dessus de 2 kilohertz. Un micro dans un sac garde les basses et perd les aigus. Sur cet enregistrement de CDR, la piste 0 est à 0,3 %, la piste 1 à 78 %. Le seuil de 5 % a été calé à la main sur huit enregistrements : je le signale.
muffled_cusum décide si une piste est étouffée de façon durable. C'est une carte CUSUM, une méthode de contrôle industriel de 1954 : on additionne les écarts au seuil enregistrement après enregistrement, et on déclenche quand la somme dépasse une limite. Un sac est retenu au quatrième enregistrement ; un enregistrement isolé, jamais.
Et une règle : un enregistrement où j'ai entendu A. blanci n'est jamais écarté. L'écoute prime sur le calcul.
""")

# ======================================================================== 4 · appris et aurait dû
s = content("S'APPROPRIER LA BASE · 2/2", "Ce que l'inventaire et le contrôle qualité ont appris, et ce que j'aurais dû faire avant", ["inventaire.py", "qc.py"])
constats = [
    ("Horloge de Molokoï", "Un micro avec une heure d'avance pendant sept semaines : sans correction, ses enregistrements tombaient dans la mauvaise tranche horaire du tirage. Tranché par le son du voisin, pas par une hypothèse."),
    ("Les étouffés de CDR", f"{fr(cdr_ecartes)} des {fr(B['excluded'])} écartés sont à CDR : 14 pistes de 10 enregistreurs étouffées dans la nuit du 24 au 25 décembre 2025. La cause matérielle n'est pas établie."),
    ("Un micro sourd que le contrôle n'a pas vu", "Kaw D, du 23/05 au 23/07/2024 : piste 0 à −62 dBFS, 30 dB sous la piste 1. Le ratio d'aigus reste normal, donc ni étouffé ni muet : 1 871 enregistrements encodés sur la piste sourde."),
]
for k, (t, d) in enumerate(constats):
    card(s, 0.6, 1.78 + k * 1.72, 6.0, 1.58, [P(t, size=14, bold=True, color=TEAL, after=4), P(d, size=12.5)])
card(s, 6.78, 1.78, 5.95, 3.3, [
    P("Ce que j'aurais dû faire : vérifier le contrôle qualité avant d'annoter", size=14, bold=True, color=TERRA, after=6),
    P(R("Ce qui s'est passé · ", bold=True), "annotation et encodage lancés avant un inventaire et un contrôle qualité sûrs.", size=12.5, after=5),
    P(R("Conséquences · ", bold=True), "4 enregistrements étouffés dans le test, 2 dans le lot 1 ; 68 extraits écoutés sur une piste et encodés sur l'autre, dont 15 à A. blanci ; l'heure fausse de Molokoï dans un tirage par tranche horaire.", size=12.5, after=5),
    P(R("La règle depuis · ", bold=True), "une étape ne démarre que quand la précédente est vérifiée sur un échantillon tiré au hasard.", size=12.5),
], bar=TERRA)
card(s, 6.78, 5.22, 5.95, 1.7, [
    P("Ce que vaut le contrôle, mesuré", size=14, bold=True, color=GOLD_DARK, after=4),
    P("6 étouffés passés sur 674 enregistrements écoutés au hasard : ≈ 1 % (Clopper-Pearson 0,3 – 1,9 %). Mais 5 des 6 sont à CDR du 25 au 27/12 : les erreurs sont groupées, l'intervalle est trop optimiste.", size=12.5),
], bar=GOLD_DARK)
notes(s, """
Ce que ces fonctions ont appris, trois exemples.
L'horloge de Molokoï : un micro avec une heure d'avance pendant sept semaines. Ça paraît anecdotique, mais tout mon tirage est stratifié par tranche horaire : sans correction, ses enregistrements tombaient dans la mauvaise tranche. Et c'est le son du micro voisin qui a tranché, pas une hypothèse.
Les étouffés de CDR : l'essentiel des écartés vient de CDR, et en particulier de la nuit du 24 au 25 décembre, où 14 pistes de 10 enregistreurs deviennent étouffées à quelques heures d'intervalle. On ne sait pas pourquoi.
Et un défaut que le contrôle n'a pas vu : un micro sourd à Kaw, deux mois en 2024, trente décibels sous l'autre piste. Le ratio d'aigus reste normal, donc mon indice ne le voit pas. Il a été trouvé par l'inventaire, en comparant les deux pistes.
À droite, ce que j'aurais dû faire. J'ai lancé l'annotation et l'encodage avant d'avoir un contrôle qualité sûr. Résultat : des étouffés dans le test, des extraits écoutés sur une piste et encodés sur l'autre, l'heure fausse de Molokoï dans le tirage. La règle maintenant : une étape ne démarre que quand la précédente est vérifiée sur un échantillon tiré au hasard.
Et ce que vaut le contrôle : environ 1 % d'étouffés passés, mesuré sur 674 enregistrements tirés au hasard. Mais attention, cinq des six sont à CDR sur trois jours. Les erreurs sont groupées, donc l'intervalle de confiance, qui suppose des cas indépendants, est trop optimiste.
""")

# ======================================================================== 5 · avant la première écoute, le point d'écoute
s = content("PLAN D'ÉCHANTILLONNAGE · 1/3", "Tout est décidé avant la première écoute, et l'unité de découpage est le point d'écoute", ["plan.py : draw_partition()", "partition_v1.csv"])
rows = [
    ["Unité de découpage", "Le test mesure…", "Fuite entre entraînement et test", "Pour nous"],
    ["Fenêtre de 3 – 5 s, au hasard", "rien d'utile : la fenêtre voisine du même chant est à l'entraînement", "maximale : même chant, même fond", ("non", {"color": ROUGE, "bold": True})],
    ["Enregistrement, au hasard", "un enregistrement neuf d'un micro déjà entendu", "forte : même micro, même fond, même semaine", ("non", {"color": ROUGE, "bold": True})],
    ["Point d'écoute (site + micro)", "un micro jamais entendu, sur un site connu", "faible : même site, même semaine", ("oui : niveau 1", {"color": VERT, "bold": True})],
    ["Site entier", "un site absent de l'entraînement", "aucune dans le site", ("oui : niveau 2", {"color": VERT, "bold": True})],
    ["Station suivie un an", "des saisons jamais vues à ce point", "aucune dans le temps", ("oui : niveau 3", {"color": VERT, "bold": True})],
]
table(s, 0.6, 1.75, 12.13, rows, [2.75, 4.35, 3.4, 1.63], size=12.5, row_h=0.5)
regles = [
    ("1", "Les points sont répartis avant d'écouter", f"Les {K['points_plan']} points reçoivent leur statut une fois, à graine fixe (2026), et la liste est versionnée dans git : on peut montrer qu'elle précède toute écoute."),
    ("2", "Aucun détecteur ne choisit", "Ni BirdNET, ni nos têtes, ni aucun score dans le premier tirage : sinon on n'écoute que ce qu'un modèle trouve déjà, et le test mesure ce biais."),
    ("3", "On n'efface jamais", "La base est en ajout seul : une correction ajoute une ligne datée, l'ancienne reste. Toute annotation se retrace."),
]
for k, (n, t, d) in enumerate(regles):
    x = 0.6 + k * 4.1
    box(s, x, 5.0, 3.93, 1.92, PALER, radius=0.06)
    text(s, x + 0.22, 5.08, 0.5, 0.6, P(n, size=28, color=TEAL, bold=True, font="Cambria"))
    text(s, x + 0.72, 5.13, 3.05, 1.75, [P(t, size=13.5, bold=True, after=4), P(d, size=12)])
notes(s, """
Le cœur de la réunion : comment j'ai séparé entraînement et test.
Il y a cinq façons de couper, de la plus fine à la plus grossière. Couper entre fenêtres de quelques secondes, c'est le pire : la fenêtre d'à côté, du même chant, est à l'entraînement, et le modèle reconnaît un chant qu'il a déjà vu. Couper entre enregistrements, c'est encore trop facile : deux enregistrements du même micro partagent le même fond sonore, le même ruisseau, le même gain. L'encodeur encode tout ça avec le chant. Le test mesurerait la mémoire du lieu.
Donc l'unité, c'est le point d'écoute, un micro posé à un endroit. Tout ce qui vient d'un point va du même côté. Et à partir de là on peut couper plus gros : par site, ou dans le temps. Ce sont nos trois niveaux.
Trois règles, posées avant d'écouter quoi que ce soit. Un : les points sont répartis une fois, à graine fixe, et la liste est dans git, datée : on peut prouver qu'elle précède toute écoute. C'est l'équivalent d'un pré-enregistrement. Deux : aucun détecteur ne choisit ce que j'écoute dans le premier lot. Trois : on n'efface jamais, une correction ajoute une ligne.
""")

# ======================================================================== 6 · l'aléatoire stratifié
s = content("PLAN D'ÉCHANTILLONNAGE · 2/3", "L'aléatoire stratifié : tirer au hasard dans chaque strate, surreprésenter les pics, puis repondérer", ["plan.py", "inventaire.py : weighted_prevalence()"])
card(s, 0.6, 1.75, 5.85, 2.55, [
    P("Les strates et le tirage", size=14, bold=True, color=TEAL, after=5),
    P(R("Heure locale · ", bold=True), "aube 5 – 7 h, pic du matin 7 – 9 h, journée 9 – 15 h, pic du soir 15 – 17 h, soir 17 – 20 h.", size=12.5, after=3),
    P(R("Saison (2023) · ", bold=True), "haute de décembre à avril, transition, basse. En 2026, une semaine par site : la saison se confond avec le site.", size=12.5, after=3),
    P(R("Dans une strate · ", bold=True), "un couple (point, jour) au hasard, puis un enregistrement au hasard ; au plus un par point, jour et tranche. La probabilité d'inclusion π de chaque enregistrement est donc exacte, et notée.", size=12.5),
])
card(s, 0.6, 4.45, 5.85, 2.47, [
    P("Pourquoi des négatifs aux mêmes heures", size=14, bold=True, color=GOLD_DARK, after=5),
    P("La tête ne lit pas l'heure, mais l'encodeur entend le fond : chœur d'oiseaux à l'aube, insectes du soir, pluie de l'après-midi. Si les positifs étaient tous du matin et les négatifs de midi, reconnaître un fond de matin suffirait.", size=12.5, after=4),
    P(R("Parade · ", bold=True), "chaque strate qui donne des positifs donne aussi des négatifs, aux mêmes points et aux mêmes heures.", size=12.5),
], bar=GOLD_DARK)
picture(s, FIG / "annotation" / "strates.png", 6.65, 1.72, w=6.08)
card(s, 6.65, 5.3, 6.08, 1.62, [
    P("Repondérer : Horvitz-Thompson (1952)", size=14, bold=True, color=TEAL, after=4),
    P("Les pics font 27 % du programme, mais 64 % des lots et 56 % du test : doublés exprès, pour récolter des chants. Chaque enregistrement du test pèse 1 / π : on revient au programme réel pour la prévalence, la précision et les fausses alarmes par heure.", size=12),
])
notes(s, """
Avant les trois niveaux, la méthode de tirage elle-même : de l'aléatoire stratifié.
Les strates, c'est l'heure, en cinq tranches, et la saison pour 2023. En 2026, chaque site n'a été enregistré qu'une semaine : la saison et le site, c'est la même chose.
Dans une strate, on tire un couple point-jour au hasard, puis un enregistrement au hasard. L'intérêt de procéder comme ça, c'est que la probabilité de tirage de chaque enregistrement est connue exactement. Je l'ai notée pour chacun.
Pourquoi ne pas écouter seulement les pics, là où la grenouille chante ? Parce que l'encodeur entend le fond. Si tous mes positifs étaient du matin et tous mes négatifs de midi, la tête pourrait se contenter de reconnaître un fond de matin. Donc chaque strate qui donne des positifs donne aussi des négatifs, aux mêmes points, aux mêmes heures.
Sur le graphique : les heures de pic, c'est 27 % du programme d'enregistrement, en gris. Dans mes lots, en vert, c'est 64 % ; dans le test, en orange, 56 %. On les a doublées exprès pour récolter des chants. Et on corrige après coup : avec l'estimateur de Horvitz-Thompson, chaque enregistrement pèse un sur sa probabilité de tirage. Un enregistrement d'une strate qu'on a doublée pèse deux fois moins. On retombe ainsi sur le programme réel, pour la prévalence, la précision et les fausses alarmes par heure.
""")

# ======================================================================== 7 · trois niveaux
s = content("PLAN D'ÉCHANTILLONNAGE · 3/3", "Dans le test, trois niveaux de généralisation : chacun pose une question qu'une future campagne posera", ["plan.py : draw_partition()", "partition_v1.csv"])
part = K["partition"]
tot = K["points_plan"]
parts = [(f"entraînement · {part['entrainement']} points", part["entrainement"], PALE, INK), (f"niveau 1 · {part['niveau1']}", part["niveau1"], VERT, "FFFFFF"),
         (f"niveau 2 · {part['niveau2']} (RNRT)", part["niveau2"], BLEU, "FFFFFF"), ("3", part["niveau3"], ORANGE, "FFFFFF")]
x = 0.6
for nom, n, c, tc in parts:
    w = 12.13 * n / tot
    box(s, x, 1.75, w - 0.03, 0.42, c)
    text(s, x, 1.75, w - 0.03, 0.42, P(nom, size=11, color=tc, bold=True, align="c"), anchor="m")
    x += w
cols = [
    ("NIVEAU 1 · NOUVEAU MICRO, SITE CONNU", VERT, "Un micro de plus sur un site qu'on suit déjà.",
     "20 % des points de chaque autre site 2026 (CDR, Mataroni, Patawa), tirés au hasard.",
     "Neuf : le micro, son endroit exact. Connu : le site, la semaine, la faune.", "niveau1"),
    ("NIVEAU 2 · SITE ABSENT DE 2026", BLEU, "Une nouvelle campagne dans une autre réserve.",
     "RNRT entier : 40 points, aucun enregistrement 2026 à l'entraînement.",
     "Neuf : les points, l'année. Mais la réserve de Trésor est connue par une station de 2023 : pas un site vierge.", "niveau2"),
    ("NIVEAU 3 · STATION NEUVE, TOUTE L'ANNÉE", ORANGE, "Le suivi d'une saison à l'autre (phénologie).",
     "Une station 2023 sur deux par site : Kaw D, Molokoï E, Trésor A.",
     "Neuf : la station et les saisons qu'elle a vécues. Connu : l'autre station du site.", "niveau3"),
]
for k, (t, c, q, quoi, neuf, n) in enumerate(cols):
    x = 0.6 + k * 4.1
    box(s, x, 2.35, 3.93, 3.42, PALER, radius=0.05)
    box(s, x, 2.35, 3.93, 0.08, c)
    text(s, x + 0.2, 2.52, 3.55, 3.2, [
        P(t, size=11, bold=True, color=c, after=5),
        P(q, size=14.5, bold=True, after=7),
        P(R("Points · ", bold=True, color=MUTED), quoi, size=12.5, after=5),
        P(R("Neuf / connu · ", bold=True, color=MUTED), neuf, size=12.5, after=5),
        P(R("Test v1 · ", bold=True, color=MUTED), f"{niv(n)['n']} enregistrements entiers de 2 min", size=12.5, bold=True),
    ])
card(s, 0.6, 5.92, 12.13, 1.0, [
    P(R("Pourquoi trois niveaux · ", bold=True, color=TEAL), "la partition ne rend pas le modèle meilleur, elle dit où il casse. Si le score chute du niveau 1 au niveau 2, il faut annoter quelques chants sur chaque nouveau site ; s'il chute au niveau 3, il faut des saisons. Un point tenu à l'écart ne sert jamais à l'entraînement, à la validation croisée ni au réglage du seuil.", size=12.5),
])
notes(s, """
Une fois la méthode de tirage posée, les trois niveaux du test. Ce sont trois questions que l'ONF se posera.
Niveau 1 : j'ajoute un micro sur un site que je suis déjà. Est-ce que le détecteur marche sur ce micro qu'il n'a jamais entendu ? On a pris 20 % des points de chaque site 2026, au hasard.
Niveau 2 : je pars en campagne dans une autre réserve. On a mis RNRT entier de côté, quarante points. Avec une nuance honnête : RNRT, c'est la réserve de Trésor, et une station de Trésor de 2023 est à l'entraînement. Donc ce n'est pas un site vierge.
Niveau 3 : je suis une station toute l'année. Est-ce que le détecteur tient d'une saison à l'autre ? Une station 2023 sur deux par site est mise de côté.
Le test v1, c'est 250 enregistrements entiers de deux minutes, à parts égales entre les trois niveaux.
Pourquoi trois niveaux : la partition ne rend pas le modèle meilleur, elle dit où il casse. Et l'écart entre niveaux dit quoi annoter ensuite. Et une règle stricte : un point tenu à l'écart ne sert jamais, ni à l'entraînement, ni à la validation croisée, ni au réglage du seuil.
""")

# ======================================================================== 8 · failles
s = content("CE QUE L'ANNOTATION A RÉVÉLÉ · 1/3", f"Les failles : {T['positifs']} positifs au test au lieu de 60, presque tous au niveau 3, et des chants concentrés sur peu de points", ["inventaire.py : weighted_prevalence()"])


def ic(p):
    return "—" if p["pos"] == 0 else f"{pct(p['ponderee'])} [{fr(100 * p['bas'], 1)} ; {fr(100 * p['haut'], 1)}]"


rows = [
    ["Niveau du test", "Écoutés", "Positifs", "Prévalence pondérée [IC 95 %]"],
    ["1 · micro neuf", str(niv("niveau1")["n"]), str(niv("niveau1")["positifs"]), ic(p1)],
    ["2 · RNRT", str(niv("niveau2")["n"]), str(niv("niveau2")["positifs"]), "0 : aucun chant entendu"],
    ["3 · station, l'année", str(niv("niveau3")["n"]), str(niv("niveau3")["positifs"]), ic(p3)],
]
label(s, 0.6, 1.75, 6, "Le jeu de test v1, écouté en entier")
table(s, 0.6, 2.05, 6.0, rows, [1.9, 0.95, 0.95, 2.2], size=12.5, row_h=0.45)
card(s, 0.6, 4.0, 6.0, 2.92, [
    P("Ce que ça permet de mesurer", size=14, bold=True, color=TERRA, after=5),
    P(R("Niveau 2 · ", bold=True), "aucun positif : il ne mesure que les fausses alarmes par heure, pas de rappel.", size=12.5, after=4),
    P(R("Niveau 1 · ", bold=True), f"{niv('niveau1')['positifs']} positifs : aucun rappel mesurable (3 sur 3 trouvés : IC de Wilson [0,44 ; 1]).", size=12.5, after=4),
    P(R("Niveau 3 · ", bold=True), f"{niv('niveau3')['positifs']} positifs : un rappel de 0,90 aurait pour IC [0,71 ; 0,97] ; avec 60, [0,80 ; 0,95].", size=12.5, after=4),
    P(R("Pourquoi · ", bold=True), f"à {pct(p1['ponderee'])} de prévalence, 60 positifs au hasard demandent ≈ {fr(K['test_pour_60'])} enregistrements, pas {niv('niveau1')['n']}. Ce n'est pas un tirage raté : c'est la rareté de l'espèce en 2026.", size=12.5),
], bar=TERRA)
label(s, 6.9, 1.75, 6, "Lots d'entraînement : positifs par site")
sites_lots = sorted(L["par_site"].items(), key=lambda kv: -kv[1]["positifs"] / kv[1]["ecoutes"])
for k, (site, v) in enumerate(sites_lots):
    y = 2.08 + k * 0.33
    part_ = v["positifs"] / v["ecoutes"]
    text(s, 6.9, y, 1.45, 0.3, P(NOM_SITE.get(site, site), size=12, align="r"), anchor="m")
    box(s, 8.45, y + 0.05, 2.6, 0.2, PALE)
    if part_ > 0:
        box(s, 8.45, y + 0.05, 2.6 * part_ / 0.45, 0.2, VERT)
    text(s, 11.15, y, 1.6, 0.3, P(f"{v['positifs']} / {v['ecoutes']}", size=12, color=MUTED), anchor="m")
dom = FEN["dominant"]
card(s, 6.9, 4.5, 5.83, 2.42, [
    P("Des fenêtres positives concentrées", size=14, bold=True, color=GOLD_DARK, after=5),
    P(f"À l'entraînement, {fr(FEN['positives'])} fenêtres positives sur {FEN['points']} points de {FEN['sites']} sites, mais {pct(dom['part'], 0)} ({fr(dom['fenetres'])}) viennent d'un seul point, en un seul jour : Trésor TEST-BLANCI, en 2018.", size=12.5, after=5),
    P(R("Le risque · ", bold=True), "que la tête apprenne ce fond-là. ", R("Parade · ", bold=True), "chaque enregistrement pèse autant (poids 1 / nombre de fenêtres), et les sites sans chant fournissent des négatifs variés.", size=12.5),
], bar=GOLD_DARK)
notes(s, f"""
Ce que l'annotation a révélé, une fois finie. Je visais 60 positifs dans le test ; j'en ai {T['positifs']}.
Le niveau 2, RNRT, n'en a aucun : il ne peut mesurer que les fausses alarmes par heure. Le niveau 1, trois : on ne peut rien dire du rappel sur un micro neuf de 2026. Le niveau 3 en a {niv('niveau3')['positifs']}, mais même là l'intervalle est large : un rappel de 0,9 aurait un intervalle de 0,71 à 0,97. Avec 60 positifs, ce serait 0,80 à 0,95.
Pourquoi : la prévalence pondérée en 2026, au niveau 1, c'est {pct(p1['ponderee'])}. Pour avoir 60 positifs en tirant au hasard, il faudrait environ {fr(K['test_pour_60'])} enregistrements. Ce n'est pas un tirage raté, c'est la rareté de l'espèce dans les relevés 2026.
À droite, les lots d'entraînement, par site : beaucoup de positifs à Molokoï, Kaw et Trésor, un peu à Mataroni, presque rien à CDR et aux Patawa.
Et une concentration que je n'avais pas vue : plus d'un tiers des fenêtres positives d'entraînement vient d'un seul point, en un seul jour, à Trésor, en 2018. Le risque, c'est que la tête apprenne ce fond-là. La parade : chaque enregistrement pèse autant à l'entraînement, et les sites sans chant fournissent des négatifs variés.
""")

# ======================================================================== 9 · erreurs et rattrapages
s = content("CE QUE L'ANNOTATION A RÉVÉLÉ · 2/3", "Mes erreurs pendant le stage, et comment chacune a été rattrapée", ["qc.py", "channels.py", "ingest.py"])
rows = [
    ["Erreur", "Conséquence", "Rattrapage"],
    ["Annoté avant un contrôle qualité sûr", "4 enregistrements étouffés dans le test, 2 dans le lot 1", "Écartés du corpus. Un enregistrement écarté n'est jamais encodé : ses labels sortent seuls de l'entraînement et du test, rien n'est effacé."],
    ["Écouté la piste 1, la chaîne encodait la piste 0", "68 extraits, dont 15 à A. blanci : un label sur un son que l'encodeur n'a pas eu", f"La piste écoutée est gardée pour chaque intervalle, et la piste encodée suit la piste écoutée : {fr(K['corpus_23_11']['piste_1'])} enregistrements encodés sur la piste 1."],
    ["Tiré avec l'heure fausse de Molokoï", "3 enregistrements de ce micro au test, dont un rangé « soir » au lieu de « pic du soir »", "Heure recalée (1 521 enregistrements), vérifiée sur le son du voisin. L'enregistrement est gardé : sa probabilité d'inclusion est légèrement fausse, c'est dit."],
    ["Premier seuil du son étouffé à 20 %", "Il prenait des orages et des chœurs pour des sacs", "Seuil à 5 %, puis la carte CUSUM : environ 1 % d'étouffés passés, mesuré sur 674 enregistrements tirés au hasard."],
    ["Durée anormale écartée d'office", "Des fichiers coupés à la pose, valables, écartés ; un contenait A. blanci", "Corrigé le 18/11 : un enregistrement où A. blanci a été entendu n'est plus jamais écarté."],
]
table(s, 0.6, 1.75, 12.13, rows, [3.0, 3.85, 5.28], size=12.5, row_h=0.86)
notes(s, """
Mes erreurs, et comment on les a rattrapées. Je préfère les dire moi-même.
Un : j'ai annoté avant d'avoir un contrôle qualité sûr. Des enregistrements étouffés sont passés dans mes files. Ce qui protège : dans ce projet, un enregistrement écarté n'est jamais encodé. Ses labels ne trouvent pas d'embedding et sortent tout seuls de l'entraînement et du test.
Deux : au poste d'annotation, j'ai parfois écouté le deuxième micro, parce que le chant y était plus net, alors que la chaîne encodait le premier. Un chant entendu sur un micro et absent de l'autre, c'est un label faux pour l'encodeur. Maintenant chaque intervalle garde la piste écoutée, et l'encodage suit cette piste.
Trois : j'ai tiré avec l'heure fausse de Molokoï. Trois enregistrements sont concernés dans le test. On les garde, et on dit que leur probabilité d'inclusion est légèrement fausse.
Quatre : mon premier seuil pour le son étouffé, 20 %, prenait des orages et des chœurs. Il est passé à 5 %, puis à la carte CUSUM, et on a mesuré ce qui passe encore : environ 1 %.
Cinq : la durée anormale écartait aussi des fichiers coupés à la pose, valables, dont un avec A. blanci. Corrigé : un enregistrement où la grenouille a été entendue n'est plus jamais écarté.
""")

# ======================================================================== 10 · trois options
s = content("CE QUE L'ANNOTATION A RÉVÉLÉ · 3/3", "Trois options pour le jeu de test : à décider ensemble", ["plan.py : evaluation_set()"])
opts = [
    ("A · GARDER LE TEST V1", VERT, "Rapporter chaque niveau à part, avec son intervalle",
     "Aucune écoute de plus ; le plan est respecté tel qu'il a été écrit avant l'écoute.",
     "Le rappel ne se mesure qu'au niveau 3, et largement ; le niveau 2 ne dit que les fausses alarmes par heure ; aucun chiffre global (ce serait celui du niveau 3)."),
    ("B · UN TEST V2 CIBLÉ", BLEU, "Tirer d'autres enregistrements sur les points déjà tenus à l'écart",
     f"Aux heures de pic et en saison haute, probabilité d'inclusion notée : toujours repondérable. Les relevés arrivés après le tirage (Gabaret, Pai : {points_hors_plan} points jamais écoutés) pourraient porter un niveau 2 avec des chants, si l'espèce y est.",
     "Des heures d'écoute en plus (≈ 3 min par enregistrement) ; le rappel n'est fiable que dans les strates riches en chants."),
    ("C · RETIRER LA PARTITION", ROUGE, "Refaire les niveaux là où sont les chants",
     "Plus de positifs dans chaque niveau, tout de suite.",
     "Exclu : choisir le test après avoir vu où sont les chants, c'est choisir le résultat. Et les points déjà écoutés ont servi à l'entraînement."),
]
for k, (t, c, q, pour, contre) in enumerate(opts):
    x = 0.6 + k * 4.1
    box(s, x, 1.75, 3.93, 4.0, PALER, radius=0.05)
    box(s, x, 1.75, 3.93, 0.08, c)
    text(s, x + 0.2, 1.92, 3.55, 3.75, [
        P(t, size=11.5, bold=True, color=c, after=5),
        P(q, size=14.5, bold=True, after=8),
        P(R("Pour · ", bold=True, color=VERT), pour, size=12.5, after=6),
        P(R("Contre · ", bold=True, color=TERRA), contre, size=12.5),
    ])
card(s, 0.6, 5.92, 12.13, 1.0, [
    P(R("À trancher avec vous · ", bold=True, color=GOLD_DARK), "A ou B ? Si B, combien d'heures d'écoute, et où ? Le niveau 2 sans chant garde-t-il un sens, réduit aux fausses alarmes ? Gabaret et Pai : un nouveau niveau 2 ?", size=13),
], bar=GOLD_DARK)
notes(s, """
Et donc la question que je veux vraiment discuter avec vous : que faire du jeu de test ?
Option A : on garde le test tel quel, et on rapporte chaque niveau à part, avec son intervalle. Avantage : aucune écoute en plus, et le plan reste celui que j'ai écrit avant d'écouter. Inconvénient : le rappel ne se mesure qu'au niveau 3, le niveau 2 ne mesure que les fausses alarmes, et surtout pas de chiffre global, qui ne serait en fait que celui du niveau 3.
Option B : un test v2 ciblé. On tire d'autres enregistrements sur les mêmes points tenus à l'écart, aux heures de pic et en saison haute, avec la probabilité de tirage notée, donc toujours repondérable. Et il y a une piste : les relevés arrivés après mon tirage, Gabaret et Pai, n'ont jamais été écoutés. Si l'espèce y est, ils pourraient porter un niveau 2 avec des chants. Inconvénient : des heures d'écoute en plus.
Option C : refaire la partition là où sont les chants. Je la mets pour être complet, mais je pense qu'elle est exclue : choisir son test après avoir vu les données, c'est choisir son résultat. Et les points déjà écoutés ont servi à l'entraînement.
Je voudrais votre avis : A ou B, et si B, combien d'écoute et où.
""")

# ======================================================================== 11 · la suite
s = content("LA SUITE · 1/2", "Mi-décembre, mi-stage : un premier modèle officiel, la V1, avant les vacances")
# frise
x0, x1, yf = 0.9, 12.43, 2.55
d0, d1 = 0, 180  # 15/09/2026 → 14/03/2027, en jours


def xj(j):
    return x0 + (x1 - x0) * j / (d1 - d0)


box(s, x0, yf - 0.04, x1 - x0, 0.08, PALE)
box(s, x0, yf - 0.04, xj(78) - x0, 0.08, TEAL)  # jusqu au 2 décembre
box(s, xj(94), yf - 0.11, xj(110) - xj(94), 0.22, SAGE)  # vacances, 18/12 → 3/01
reperes = [
    (0, "15 sept.", "début", MUTED, "b"), (78, "2 déc.", "aujourd'hui", TEAL, "b"), (90, "mi-déc.", "V1 · mi-stage", GOLD_DARK, "h"),
    (94, "18 déc.", "vacances", MUTED, "b"), (110, "janv.", "sprint final", TERRA, "h"), (180, "14 mars", "fin du stage", MUTED, "b"),
]
for j, d, t, c, pos in reperes:
    x = xj(j)
    box(s, x - 0.08, yf - 0.08, 0.16, 0.16, c, shape=MSO_SHAPE.OVAL)
    y = yf + 0.15 if pos == "b" else yf - 0.68
    text(s, x - 0.9, y, 1.8, 0.55, [P(d, size=12, bold=True, color=c, align="c", after=0), P(t, size=11, color=MUTED, align="c")])
card(s, 0.6, 3.35, 4.0, 3.57, [
    P("Le jalon V1, d'ici le 18 décembre", size=14, bold=True, color=GOLD_DARK, after=6),
    P(R("1 · ", bold=True), "terminer l'encodage du corpus par les quatre encodeurs ;", size=12.5, after=4),
    P(R("2 · ", bold=True), "tester les têtes de classification sur les points tenus à l'écart ;", size=12.5, after=4),
    P(R("3 · ", bold=True), "déclarer un premier modèle officiel : la V1.", size=12.5, after=8),
    P("Pourquoi là : c'est la moitié du stage, et je pars deux semaines à Noël. Au retour, on change de régime : le sprint final.", size=12, color=MUTED),
], bar=GOLD_DARK)
apres = [
    ("Réannoter, réentraîner", TEAL, "V2, V3, V4… : des lots choisis par le modèle (apprentissage actif), à l'entraînement seulement, jamais sur les points de test ; chaque version comparée au jeu de test avant de remplacer la précédente."),
    ("Empaqueter pour le bureau", BLEU, "Le poste d'annotation et le détecteur en applications Windows installables sans code, avec un guide de réentraînement pour l'ONF."),
    ("Aller plus loin", ORANGE, "Les autres espèces qu'on m'a proposées, la détection de la pluie, la détection des coups de feu, et un article."),
]
for k, (t, c, d) in enumerate(apres):
    card(s, 4.78, 3.35 + k * 1.21, 7.95, 1.1, [P(R(f"Après · {k + 1} · ", bold=True, color=c), R(t, bold=True), size=13.5, after=3), P(d, size=12)], bar=c)
notes(s, """
La suite. Je voudrais fixer un jalon : d'ici le 18 décembre, avoir terminé l'encodage du corpus par les quatre encodeurs, avoir testé les têtes de classification sur les points tenus à l'écart, et déclarer un premier modèle officiel, la V1.
Pourquoi la mi-décembre : c'est pile la moitié de mon stage, du 15 septembre au 14 mars. Et je pars en vacances le 18 décembre, pour deux semaines. Donc on aura atteint un jalon propre à la fois à mi-stage et avant les vacances. Au retour, changement de régime : le sprint final.
Après la V1, il me restera trois chantiers. Un : réannoter et réentraîner, pour faire des V2, V3, V4. Les nouveaux lots seront choisis par le modèle, c'est de l'apprentissage actif, mais seulement pour l'entraînement, jamais sur les points de test. Deux : empaqueter le projet en applications de bureau, le poste d'annotation et le détecteur, installables sans code. Trois : les pistes pour aller plus loin : les autres espèces qu'on m'a proposées, la détection de la pluie, la détection des coups de feu, et la publication d'un article.
""")

# ======================================================================== 12 · décisions et article
s = content("LA SUITE · 2/2", "À décider ensemble, et un article ?")
card(s, 0.6, 1.75, 5.85, 5.17, [
    P("Décisions attendues", size=15, bold=True, color=GOLD_DARK, after=8),
    P(R("Le jeu de test · ", bold=True), "option A ou B ; si B, combien d'heures d'écoute, et sur quels points.", size=13, after=6),
    P(R("Le niveau 2 · ", bold=True), "RNRT sans chant : le garder pour les fausses alarmes, ou porter le niveau 2 sur Gabaret et Pai ?", size=13, after=6),
    P(R("La V1 · ", bold=True), "sur quel critère la déclarer officielle, sachant que seul le niveau 3 mesure un rappel ?", size=13, after=6),
    P(R("La vérification · ", bold=True), "le calendrier de la réécoute de mes annotations par Élodie et Benoît, avant tout chiffre de benchmark présenté comme un résultat.", size=13, after=6),
    P(R("Les pistes · ", bold=True), "lesquelles, parmi les autres espèces, la pluie et les coups de feu, valent le temps qui restera ?", size=13),
], bar=GOLD_DARK)
label(s, 6.65, 1.75, 6, "Trois angles possibles pour un article")
angles = [
    ("Méthode", TEAL, "Évaluer un détecteur bioacoustique sur des sites neufs : partition par niveaux de généralisation et tirage stratifié à probabilités connues (Horvitz-Thompson)."),
    ("Données", BLEU, "Contrôler la qualité d'un grand corpus d'enregistreurs : son étouffé et carte CUSUM, horloges recalées par le son du micro voisin, micro sourd."),
    ("Écologie", ORANGE, "Le détecteur appliqué aux 2 225 h de 2023 retrouve-t-il les patrons publiés (pics 7 – 9 h et 15 – 17 h, creux de juillet à octobre) ?"),
]
for k, (t, c, d) in enumerate(angles):
    card(s, 6.65, 2.08 + k * 1.33, 6.08, 1.2, [P(t, size=13.5, bold=True, color=c, after=3), P(d, size=12)], bar=c)
card(s, 6.65, 6.12, 6.08, 0.8, [
    P(R("Questions · ", bold=True, color=GOLD_DARK), "quel angle, quelle revue, et quel calendrier par rapport à la fin du stage ?", size=13),
], bar=GOLD_DARK)
notes(s, """
Pour finir, ce que j'attends de vous.
D'abord des décisions. Le jeu de test, option A ou B. Le niveau 2 : on garde RNRT pour les fausses alarmes, ou on regarde Gabaret et Pai. La V1 : sur quel critère on la déclare officielle, sachant que seul le niveau 3 mesure un rappel aujourd'hui. La vérification de mes annotations par Élodie et Benoît : quand, parce qu'aucun chiffre ne vaut avant. Et les pistes pour aller plus loin : lesquelles valent le temps qui restera.
Et la question de l'article. Je vois trois angles possibles. Un angle méthode : comment évaluer honnêtement un détecteur sur des sites neufs, avec les niveaux de généralisation et le tirage à probabilités connues. Un angle données : le contrôle qualité d'un grand corpus d'enregistreurs. Et un angle écologie : est-ce que le détecteur retrouve sur toute l'année 2023 les patrons d'activité déjà publiés.
J'aimerais votre avis sur l'angle, la revue, et le calendrier par rapport à la fin du stage.
""")

prs.save(SORTIE)
print(SORTIE, len(prs.slides), "diapos")
