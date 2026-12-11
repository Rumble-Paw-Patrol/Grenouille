# ruff: noqa: E501
"""Présentation n° 10 : point de suivi du 11 décembre 2026 (15 diapos, 18 vues).

    uv run python documentation/prez/scripts/presentation_10/chiffres.py
    uv run --with python-pptx python documentation/prez/scripts/presentation_10/deck.py [sortie.pptx]

Six parties : contrôle qualité, plan d'échantillonnage, retour d'annotation, encodeurs, encodage,
modèles. Charte de la n° 9 (verts, or, Cambria et Calibri, pastille de rubrique, badges CODE), avec
en plus un rail des six parties en bas de chaque diapo. Tout est dessiné en formes PowerPoint
(aucune image hormis celle du titre) : graphiques et schémas se retouchent à la main.

Transitions : Morphose partout (PowerPoint 2019 ou Microsoft 365 ; fondu sinon). Les formes
nommées « !!… » glissent, grandissent et changent de couleur d'une diapo à l'autre : le curseur du
rail, les quatre alternatives qui se rangent en haut de la diapo du plan retenu, les hypothèses qui
se rangent à gauche de ce que l'écoute a répondu, les 84 enregistrements du niveau 1 qui se
regroupent en 23, la carte et l'embedding qui passent du schéma de l'encodeur à celui des têtes.
Aucune diapo n'avance seule.

Lit `rapports/presentation_10/chiffres.json` (chiffres.py) et `documentation/prez/figures/titre.png`.
Les faits sur les encodeurs (licences, architectures, données d'entraînement) viennent des notes de
recherche `documentation/biblio/notes/encodeurs/` (consultées le 10/12/2026) ; les réglages
d'encodage, des mesures consignées dans le dépôt (config des détecteurs, `scripts/encodage/`).
Textes en langage clair (demande de Léonard du 11/12, public qui ne connaît ni les statistiques ni
le deep learning) : phrases complètes, « point d'écoute » et jamais « point » seul, chaque terme
technique expliqué là où il apparaît. Ses retouches des trois premières diapos sont reprises.

Sortie par défaut : `documentation/prez/presentation_10_suivi_v2.pptx` ; `presentation_10_suivi.pptx`
est la version que Léonard a retouchée à la main, ne jamais écrire par-dessus."""

from __future__ import annotations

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
SORTIE = Path(sys.argv[1]) if len(sys.argv) > 1 else PREZ / "presentation_10_suivi_v2.pptx"
K = json.loads((DEPOT / "rapports" / "presentation_10" / "chiffres.json").read_text(encoding="utf-8"))

DARK, DARK2, INK, MUTED, SAGE = "0E2A24", "173D34", "1B2A24", "5B6B63", "A7BFB2"
PALE, PALER, GOLD, TEAL, TERRA, GOLD_DARK = "E4EEE8", "F3F7F4", "E9B44C", "2A7F72", "C8553D", "9A6B0F"
VERT, ORANGE, BLEU, GRIS = "2E8B57", "D9822B", "3E7CB1", "8C9A93"
ECRAN, ONDE = "0D1A1F", "CFE6EE"
NS = {"p": "http://schemas.openxmlformats.org/presentationml/2006/main",
      "mc": "http://schemas.openxmlformats.org/markup-compatibility/2006",
      "p14": "http://schemas.microsoft.com/office/powerpoint/2010/main",
      "p159": "http://schemas.microsoft.com/office/powerpoint/2015/09/main"}

prs = Presentation()
prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
BLANK = prs.slide_layouts[6]
PAGE = [0]
PARTIES = ["Contrôle qualité", "Plan d'échantillonnage", "Retour d'annotation", "Encodeurs", "Encodage", "Modèles"]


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
    text(s, 0.6, 0.85, 12.13, 0.8, P(titre, size=28, color=INK, bold=True, font="Cambria", line=0.95, after=0), name="Titre")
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


# ---------------------------------------------------------------- chiffres
B, CU, PA, M = K["base"], K["cusum"], K["partition"], K["modeles"]
PREV = {r["niveau"]: r for r in K["test_prevalence"]["niveau"]}
TR = {r["jeu_tranche"]: r for r in K["test_prevalence"]["jeu_tranche"]}
IND = {r["niveau"]: r for r in K["test_independance"]["niveau"]}
LOT = {r["lot"]: r for r in K["lots_independance"]["lot"]}
SITES_LOTS = {r["site"]: r for r in K["lots_bruts"]["site"]}
MATA = next(r for r in K["lots_independance"]["site"] if r["site"] == "Mataroni")
TEST_SITE = {r["site"]: r for r in K["test_prevalence"]["site"]}
ET = K["etiquettes"]
ENT = K["entrainement_prototypes"]
disque = {k.split(" (")[0] if "R7" not in k else "Mataroni, relevé 7": v for k, v in B["disque_23_11"].items()}
ajout = sum(disque.values())
n_test = sum(r["n"] for r in PREV.values())
pos_test = sum(r["pos"] for r in PREV.values())
N1, N2 = PREV["niveau1"], PREV["niveau2"]
I1 = IND["niveau1"]
heures_simple = K["aleatoire_simple_pour_60"] * 2 / 60
F3 = M["fenetres_3s"]
PERI = "périmètre BlanciNet | tous niveaux"
TOUT = "test_v1 complet | tous niveaux"
AP3 = F3["ap"][PERI]
FA80 = F3["fausses_alarmes_rnrt"]["0,80"]
wilson_bas = 3 / (3 + 1.96 ** 2)  # borne basse de Wilson à 95 % pour 3 trouvés sur 3

# ======================================================================== titre
# Pastille, titre et absence de sous-titre : retouches de Léonard du 11/12, reprises telles quelles.
s = prs.slides.add_slide(BLANK)
s.background.fill.solid()
s.background.fill.fore_color.rgb = rgb(DARK)
s.shapes.add_picture(str(FIG / "titre.png"), Inches(8.6), 0, Inches(4.733), Inches(7.5))
pastille = "STAGE ONF GUYANE · SUIVI N°5"
w = 0.09 * len(pastille) + 0.3
box(s, 0.6, 0.55, w, 0.36, DARK2, name="!!rub")
text(s, 0.6, 0.55, w, 0.36, P(pastille, size=11, color="FFFFFF", bold=True, align="c", after=0), anchor="m", name="!!rubt")
text(s, 0.6, 1.2, 7.7, 1.09, P("Détection automatique d'", R("Anomaloglossus blanci", italic=True), size=34, color="FFFFFF", bold=True, font="Cambria", after=0, line=0.95))
text(s, 0.6, 3.35, 7.7, 0.4, P("Léonard Laplace-Palette · 11 décembre 2026", size=16, color=GOLD, bold=True, after=0))
for j, nom in enumerate(PARTIES):
    x, y = 0.6 + (j % 2) * 3.85, 4.15 + (j // 2) * 0.8
    box(s, x, y, 3.7, 0.66, DARK2, radius=0.12)
    text(s, x + 0.22, y, 0.45, 0.66, P(str(j + 1), size=24, color=GOLD, bold=True, font="Cambria", after=0), anchor="m")
    text(s, x + 0.72, y, 2.9, 0.66, P(nom, size=17, color="FFFFFF", after=0), anchor="m")
morph(s)
notes(s, """
Bonjour. Aujourd'hui, six parties.
Un point rapide sur le contrôle qualité des enregistrements. Puis le sujet principal : comment on choisit les enregistrements à écouter, pourquoi cette méthode plutôt qu'une autre, et ce que l'écoute, maintenant terminée, nous apprend sur ce choix. Y compris ce que j'avais supposé et qui était faux.
Ensuite les encodeurs : ce sont les réseaux de neurones déjà entraînés sur lesquels on s'appuie. Ce qu'ils sont, ce qu'ils connaissent, et sous quelle licence on peut les utiliser. Comment on les fait tourner. Et pour finir, les premiers détecteurs, comparés à BlanciNet.
N'hésitez pas à m'interrompre.
""")

# ======================================================================== 1 · contrôle qualité
# Textes de cette diapo relus par Léonard le 11/12 (puces retirées) : ne pas les rallonger.
s = content(0, "Contrôle qualité : trois changements depuis la dernière fois", ["inventaire.py : gps_places()", "qc.py : muffled_cusum()"])
X3, W3 = [0.6, 4.71, 8.82], 3.91
titres = ["POSITION GPS", "SON ÉTOUFFÉ", "NOUVELLES DONNÉES"]
for x, t in zip(X3, titres, strict=True):
    box(s, x, 1.8, W3, 4.95, PALER, radius=0.04)
    text(s, x + 0.3, 2.0, W3 - 0.6, 0.3, P(t, size=12, bold=True, color=TEAL, after=0))
# GPS
x = X3[0] + 0.3
text(s, x, 2.3, W3 - 0.6, 0.9, P("0 sur 156", size=40, bold=True, color=TERRA, font="Cambria", after=0))
text(s, x, 3.2, W3 - 0.6, 0.6, P("points de 2026 situés par le GPS de l'en-tête des fichiers", size=16, bold=True, after=0, line=0.95))
text(s, x, 3.95, W3 - 0.6, 1.2, [
    puce("8 lieux de réglage (Cayenne, Rémire, Matoury…) au lieu des lieux de pose", size=14.5),
    puce("7 points de 2023 seulement ont une position propre", size=14.5),
])
chip(s, x, 6.05, W3 - 0.6, 0.45, "Demande : les coordonnées de pose", GOLD, color=DARK, size=14)
# son étouffé : schéma de la somme cumulée (un enregistrement étouffé ajoute 1,16)
x = X3[1] + 0.3
text(s, x, 2.3, W3 - 0.6, 0.6, P("De « 4 de suite » à une somme cumulée", size=18, bold=True, after=0, line=0.95))
gx, gy, gh, bw = x + 0.05, 4.15, 1.15, 0.36
for j in range(6):
    v = 1.16 * (j + 1)
    hh = gh * min(v, 6.2) / 6.2
    box(s, gx + j * (bw + 0.08), gy - hh, bw, hh, TERRA if v >= CU["h"] else SAGE, radius=0.12)
yh = gy - gh * CU["h"] / 6.2
box(s, gx - 0.05, yh, 6 * (bw + 0.08) + 0.05, 0.02, INK)
text(s, gx + 6 * (bw + 0.08) + 0.08, yh - 0.14, 0.75, 0.28, P(f"alarme à {CU['h']}", size=11.5, color=INK, bold=True, after=0), anchor="m")
text(s, gx, gy + 0.04, 3.2, 0.25, P("enregistrements successifs d'un micro dans un sac", size=11, color=MUTED, after=0))
text(s, x, 4.55, W3 - 0.6, 1.2, [
    puce("écarts au seuil 0,05 cumulés, micro par micro", size=14.5),
    puce(f"{CU['etouffes_oreille'][0]} des {CU['etouffes_oreille'][1]} étouffés notés à l'oreille retenus ; {CU['tirage_bons'][0]} faux sur {CU['tirage_bons'][1]} bons", size=14.5),
])
# données
x = X3[2] + 0.3
text(s, x, 2.3, W3 - 0.6, 0.9, P(f"+ {fr(ajout)}", size=40, bold=True, color=TEAL, font="Cambria", after=0))
text(s, x, 3.2, W3 - 0.6, 0.6, P("enregistrements arrivés sur le disque du 23 novembre", size=16, bold=True, after=0, line=0.95))
vmax = max(disque.values())
for j, (nom, v) in enumerate(sorted(disque.items(), key=lambda kv: -kv[1])):
    y = 4.0 + j * 0.5
    text(s, x, y, 1.45, 0.34, P(nom, size=13, after=0), anchor="m")
    box(s, x + 1.5, y + 0.05, 1.15 * v / vmax, 0.24, TEAL, radius=0.3)
    text(s, x + 1.5 + 1.15 * v / vmax + 0.08, y, 0.7, 0.34, P(fr(v), size=13, bold=True, after=0), anchor="m")
text(s, x, 5.55, W3 - 0.6, 1.1, [
    puce(f"base : {fr(B['recordings'])} enregistrements, {fr(B['excluded'])} écartés", size=14.5),
    puce(f"Gabaret et Pai ({PA['points_hors_plan']} points) : hors du plan de tirage, jamais écoutés", size=14.5, after=0),
])
notes(s, f"""
Le contrôle qualité, en une diapo : trois choses ont changé depuis la dernière fois que je vous en ai parlé.
Un, le GPS. J'espérais vérifier le site de chaque enregistreur grâce à la position écrite dans ses fichiers. Ça ne marche pas : pour les 156 points d'écoute de 2026, la position enregistrée est celle de l'endroit où l'enregistreur a été réglé, huit lieux autour de Cayenne, Rémire, Matoury, et pas celle de l'endroit où il a été posé. Seuls 7 points d'écoute de 2023 ont une position à eux. J'ai donc besoin des coordonnées de pose relevées sur le terrain : c'est une demande.
Deux, le son étouffé, c'est-à-dire le micro resté dans son sac. L'ancienne règle demandait quatre enregistrements étouffés de suite. La nouvelle additionne, micro par micro, l'écart de chaque enregistrement à un seuil. Un enregistrement étouffé ajoute à peu près 1,16. L'alarme sonne quand le total atteint {CU['h']}, donc au quatrième enregistrement étouffé. Un enregistrement isolé ne peut jamais la déclencher. Comment c'est réglé : j'avais noté {CU['etouffes_oreille'][1]} enregistrements étouffés à l'oreille, la règle en retient {CU['etouffes_oreille'][0]}. Et sur {CU['tirage_bons'][1]} enregistrements bons tirés au hasard, elle n'en retient aucun. La limite : presque tous les cas que j'ai écoutés viennent de CDR, en décembre 2025.
Trois, les données. Le disque arrivé le 23 novembre ajoute {fr(ajout)} enregistrements : Gabaret, Pai, et le relevé 7 de Mataroni. La base en compte maintenant {fr(B['recordings'])}, dont {fr(B['excluded'])} écartés. Gabaret et Pai ne faisaient pas partie du tirage au sort : personne ne les a écoutés. J'y reviens à la fin.
""")

# ======================================================================== 2.1 · deux questions
s = content(1, "Un plan d'échantillonnage doit répondre à deux questions à la fois", ["plan.py : draw_partition()", "plan.py : evaluation_set()"])
questions = [
    ("Le détecteur marche-t-il sur un point d'écoute qu'il n'a jamais entendu ?",
     "POURQUOI CETTE QUESTION",
     "Le détecteur servira sur de nouveaux points d'écoute, pas sur ceux qui ont servi à l'entraîner.",
     # phrase de Léonard (11/12), reprise telle quelle
     "Le découpage train test split se fait à l'échelle du micro. Un même micro ne peut avoir des enregistrements des deux côtés."),
    ("Quelle est la prévalence de l'espèce ?",
     "CE QUE C'EST, ET POURQUOI",
     "La prévalence est la part des enregistrements où l'on entend l'espèce. Plus elle est faible, plus le détecteur donne de fausses alertes.",
     "Savoir quelle chance chaque enregistrement avait d'être tiré au sort. Tiré avec 1 chance sur 10, il compte pour 10."),
]
for j, (q, lab, pourquoi, exige) in enumerate(questions):
    x = 0.6 + j * 6.17
    box(s, x, 1.8, 5.96, 3.5, PALER, radius=0.04)
    box(s, x, 1.9, 0.07, 3.3, GOLD)
    text(s, x + 0.35, 1.9, 0.8, 1.1, P(str(j + 1), size=54, bold=True, color=GOLD, font="Cambria", after=0), anchor="m")
    text(s, x + 1.1, 1.9, 4.65, 1.1, P(q, size=20, bold=True, font="Cambria", after=0, line=0.95), anchor="m")
    text(s, x + 0.35, 3.1, 5.3, 0.25, P(lab, size=11, bold=True, color=TEAL, after=0))
    text(s, x + 0.35, 3.36, 5.3, 0.78, P(pourquoi, size=15, after=0, line=0.97))
    text(s, x + 0.35, 4.2, 5.3, 0.25, P("CE QUE ÇA EXIGE", size=11, bold=True, color=TEAL, after=0))
    text(s, x + 0.35, 4.46, 5.3, 0.78, P(exige, size=15, after=0, line=0.97))
text(s, 0.6, 5.52, 12.13, 0.3, P("TROIS CRITÈRES POUR JUGER UNE MÉTHODE", size=11, bold=True, color=TEAL, after=0))
criteres = ["Répond-elle aux deux questions ?", "Combien d'heures d'écoute ?", "Quel est son défaut ?"]
for j, c in enumerate(criteres):
    chip(s, 0.6 + j * 4.1, 5.85, 3.93, 0.55, c, DARK2, size=16)
notes(s, """
Le sujet important de la journée : comment choisir les enregistrements qu'on écoute. C'est ce qu'on appelle le plan d'échantillonnage.
Ce plan doit répondre à deux questions en même temps.
Première question : est-ce que le détecteur marche sur un point d'écoute qu'il n'a jamais entendu ? C'est la question de l'ONF : demain, on posera un micro ailleurs. Pour y répondre, il faut qu'aucun micro ne serve à la fois à entraîner le détecteur et à le tester. Sinon le détecteur reconnaît le micro et son fond sonore, et on croit qu'il est meilleur qu'il n'est.
Deuxième question : quelle est la prévalence de l'espèce ? La prévalence, c'est simplement la part des enregistrements où l'on entend l'espèce. Pourquoi on en a besoin : plus l'espèce est rare, plus le détecteur donne de fausses alertes pour un vrai chant. Un même détecteur peut être très utile là où l'espèce est fréquente, et presque inutilisable là où elle est rare.
Pour calculer la prévalence, il faut savoir quelle chance chaque enregistrement avait d'être tiré au sort. Par exemple, si on a tiré deux fois plus d'enregistrements le matin, il faut en tenir compte. Un enregistrement tiré avec une chance sur dix compte pour dix.
Je vais juger chaque méthode sur trois critères : répond-elle aux deux questions, combien d'heures d'écoute elle demande, et quel est son défaut.
""")

# ======================================================================== 2.2 · quatre alternatives
p_n1 = N1["ponderee"]
ALT = [
    ("A", "Tirage au hasard simple",
     "On tire des enregistrements au hasard dans tout le corpus, et on les écoute tous.",
     [f"L'espèce est rare : au test, sa prévalence est de {pct(p_n1)}. Pour réunir 60 enregistrements positifs (où l'on entend l'espèce), il faudrait en écouter environ {fr(round(K['aleatoire_simple_pour_60'], -2))}, soit ",
      R(f"{fr(heures_simple)} heures d'écoute", bold=True), "."]),
    ("B", "Un site entier réservé au test",
     "On entraîne le détecteur sur tous les sites sauf Mataroni, qui ne sert qu'à le tester.",
     ["On ne teste que sur ", R("un seul site", bold=True), ". Si le détecteur y réussit, on ne sait pas si c'est vrai ailleurs ou si c'est propre à Mataroni. "
      f"Et Mataroni regroupe {PA['points_mataroni']} des {PA['points']} points d'écoute : on les perdrait pour l'entraînement."]),
    ("C", "Entraîner sur 2023, tester sur 2026",
     "On entraîne le détecteur sur les enregistrements de 2023 et on le teste sur ceux de 2026.",
     ["Entre 2023 et 2026, ", R("tout change en même temps", bold=True), " : l'année, les sites et le matériel. Si le détecteur marche moins bien en 2026, on ne peut pas savoir laquelle de ces trois causes est en jeu."]),
    ("D", "Écoute guidée par un détecteur",
     "Un premier détecteur parcourt le corpus. On n'écoute que les enregistrements qu'il signale.",
     ["On n'écoute ", R("jamais les chants qu'il a manqués", bold=True), " : impossible de compter ses oublis, ni de calculer la prévalence. Essai fait : 396 détections de BlanciNet vérifiées par BV, ajoutées à l'entraînement, n'améliorent pas notre détecteur "
      f"(précision moyenne : de {fr(M['fenetres_3s']['ap'][TOUT]['Blancibird V0.1'], 2)} à {fr(M['fenetres_3s']['ap'][TOUT]['Blancibird V0.2'], 2)})."]),
]
s = content(1, "Quatre autres méthodes possibles, et le défaut de chacune", ["inventaire.py : weighted_prevalence()"])
for j, (lettre, nom, principe, defaut) in enumerate(ALT):
    x, y = 0.6 + (j % 2) * 6.17, 1.75 + (j // 2) * 2.56
    box(s, x, y, 5.96, 2.46, PALER, radius=0.04, name=f"!!alt{j}")
    dot(s, x + 0.25, y + 0.2, 0.5, DARK2, name=f"!!altc{j}")
    text(s, x + 0.25, y + 0.2, 0.5, 0.5, P(lettre, size=18, bold=True, color=GOLD, font="Cambria", align="c", after=0), anchor="m", name=f"!!altl{j}")
    text(s, x + 0.9, y + 0.18, 4.9, 0.55, P(nom, size=18, bold=True, font="Cambria", after=0), anchor="m", name=f"!!altt{j}")
    text(s, x + 0.28, y + 0.84, 5.45, 1.56, [
        P(R("LE PRINCIPE   ", bold=True, color=TEAL, size=10.5), principe, size=13, after=7, line=0.98),
        P(R("SON DÉFAUT   ", bold=True, color=TERRA, size=10.5), *defaut, size=13, after=0, line=0.98),
    ])
notes(s, f"""
Voici quatre autres méthodes que j'aurais pu prendre. Pour chacune, le principe, puis son défaut.
A, le tirage au hasard simple. On tire des enregistrements au hasard dans tout le corpus et on les écoute. C'est la méthode la plus propre. Son défaut, c'est le temps : l'espèce est rare. Au test, on l'entend dans {pct(p_n1)} des enregistrements des sites de 2026. Pour réunir soixante enregistrements avec l'espèce, il faudrait en écouter environ {fr(round(K['aleatoire_simple_pour_60'], -2))}, soit {fr(heures_simple)} heures d'écoute. Pourquoi soixante : c'est ce qu'il faut pour mesurer la part des chants trouvés à dix points près. Et ce {pct(p_n1)} est lui-même incertain : il repose sur trois enregistrements, la vraie valeur est quelque part entre 0 et {pct(N1['ic_points'][1])}.
B, un site entier réservé au test. C'est l'idée « on entraîne sur tout, sauf Mataroni ». Le défaut : on ne teste que sur un seul site. Si le détecteur réussit à Mataroni, on ne sait pas si c'est parce qu'il est bon, ou parce que Mataroni est un site facile. Il faudrait plusieurs sites de test pour le savoir. Et Mataroni, c'est {PA['points_mataroni']} points d'écoute sur {PA['points']} : on se priverait de presque la moitié des données pour l'entraînement.
C, entraîner sur 2023 et tester sur 2026. Le défaut : entre les deux campagnes, tout change en même temps. L'année, les sites, et le matériel d'enregistrement. Si le détecteur marche moins bien en 2026, on ne peut pas dire si c'est à cause de l'année, du site ou du micro.
D, l'écoute guidée par un détecteur. On laisse un premier détecteur parcourir le corpus, et on n'écoute que ce qu'il signale. C'est le plus économe en heures. Le défaut : on n'écoute jamais les chants qu'il a manqués. On ne peut donc pas compter ses oublis, et on ne peut pas calculer la prévalence. Nous avons fait l'essai : Benoît a vérifié 396 détections de BlanciNet. Ajoutées à l'entraînement, elles n'améliorent pas notre détecteur : sa note passe de 0,66 à 0,65.
""")

# ======================================================================== 2.3 · le plan retenu
s = content(1, "Le plan retenu : séparer les points d'écoute, puis tirer au sort", ["plan.py : evaluation_set()", "partition_v1.csv"])
for j, (lettre, nom, *_r) in enumerate(ALT):
    x = 0.6 + j * 3.06
    box(s, x, 1.75, 2.95, 0.5, PALER, radius=0.3, name=f"!!alt{j}")
    dot(s, x + 0.09, 1.83, 0.34, DARK2, name=f"!!altc{j}")
    text(s, x + 0.09, 1.83, 0.34, 0.34, P(lettre, size=12, bold=True, color=GOLD, font="Cambria", align="c", after=0), anchor="m", name=f"!!altl{j}")
    text(s, x + 0.5, 1.75, 2.4, 0.5, P(nom, size=12, bold=True, color=MUTED, font="Cambria", after=0, line=0.9), anchor="m", name=f"!!altt{j}")
n_test_points = PA["points"] - PA["par_niveau"]["entrainement"]
etapes = [
    ("Chaque point d'écoute va d'un seul côté",
     f"Les {PA['points']} points d'écoute sont répartis une fois pour toutes : {PA['par_niveau']['entrainement']} pour entraîner le détecteur, {n_test_points} pour le tester. Aucun n'est des deux côtés."),
    ("Dans chaque strate, on tire au sort",
     f"Une strate = un site et une tranche horaire. On tire au sort dans chaque strate : {n_test} enregistrements de 2 minutes pour le test, tous écoutés en entier."),
    ("Chaque écoute est comptée avec son poids",
     "On sait quelle chance chaque enregistrement avait d'être tiré. Tiré avec 1 chance sur 10, il compte pour 10 : on retrouve ainsi la prévalence du corpus entier."),
]
for j, (t, d) in enumerate(etapes):
    y = (2.45, 4.25, 5.45)[j]
    dot(s, 0.6, y + 0.05, 0.62, GOLD)
    text(s, 0.6, y + 0.05, 0.62, 0.62, P(str(j + 1), size=24, bold=True, color=DARK, font="Cambria", align="c", after=0), anchor="m")
    text(s, 1.42, y, 6.5, 0.4, P(t, size=19, bold=True, after=0))
    text(s, 1.42, y + 0.4, 6.5, 0.72, P(d, size=14.5, color=MUTED, after=0, line=0.95))
# étape 1 : la répartition des points d'écoute en barre empilée
niveaux = [("entrainement", "entraînement", TEAL), ("niveau1", "test : points d'écoute nouveaux, sites connus", GOLD),
           ("niveau2", "test : RNRT, site jamais entendu", ORANGE), ("niveau3", "test : stations de 2023", BLEU)]
bx, bw_tot = 1.42, 6.4
for cle, _nom, coul in niveaux:
    n = PA["par_niveau"][cle]
    wseg = bw_tot * n / PA["points"]
    box(s, bx, 3.4, max(wseg - 0.03, 0.05), 0.2, coul, radius=0.3)
    bx += wseg
legende = []
for cle, nom, coul in niveaux:
    legende += [R("■ ", color=coul, size=11), R(f"{nom} : {PA['par_niveau'][cle]}     ", color=MUTED)]
text(s, 1.42, 3.65, 6.5, 0.45, P(*legende, size=11.5, after=0, line=0.95))
card(s, 8.3, 2.45, 4.43, 2.95, [
    P("Ce qu'il garde de chaque méthode", size=16, bold=True, color=TEAL, after=7),
    P(R("A  ", bold=True, color=GOLD_DARK), "le tirage au sort, mais strate par strate : beaucoup moins d'heures d'écoute", size=14, after=5, line=0.95),
    P(R("B  ", bold=True, color=GOLD_DARK), "un site jamais entendu pour le test : RNRT, sans se priver de Mataroni", size=14, after=5, line=0.95),
    P(R("C  ", bold=True, color=GOLD_DARK), "2023 et 2026 des deux côtés : on ne confond plus l'année et le site", size=14, after=5, line=0.95),
    P(R("D  ", bold=True, color=GOLD_DARK), "rien : aucun détecteur ne choisit ce qu'on écoute", size=14, after=0, line=0.95),
])
methode(s, 8.3, 5.55, 4.43, "tirage fait le 7 octobre, avant toute écoute. Références : Cochran (1977), Roberts et al. (2017). Limite : écouter autant d'enregistrements dans chacun des trois niveaux de test est mon choix.", h=1.05)
notes(s, f"""
Le plan retenu prend ce que chaque méthode a de bon. Regardez les quatre méthodes se ranger en haut.
Étape un : les {PA['points']} points d'écoute sont répartis une fois pour toutes. {PA['par_niveau']['entrainement']} servent à entraîner le détecteur. {n_test_points} servent à le tester, en trois niveaux de difficulté. Niveau 1 : {PA['par_niveau']['niveau1']} points d'écoute nouveaux, mais sur des sites que le détecteur connaît. Niveau 2 : les {PA['par_niveau']['niveau2']} points d'écoute de RNRT, un site qu'il n'a jamais entendu. Niveau 3 : {PA['par_niveau']['niveau3']} stations de 2023, suivies sur toutes les saisons ; l'autre station de chaque site est à l'entraînement.
Étape deux : on forme des strates. Une strate, c'est un site et une tranche horaire. Dans chaque strate, on tire au sort. Cela donne {n_test} enregistrements de test, de deux minutes, que j'ai tous écoutés en entier.
Étape trois : comme c'est nous qui avons tiré au sort, on sait quelle chance chaque enregistrement avait d'être tiré. On peut donc donner à chacun son poids, et retrouver la prévalence du corpus entier.
À droite, ce que le plan garde de chaque méthode. De A, le tirage au sort, mais strate par strate, ce qui demande beaucoup moins d'heures. De B, le site jamais entendu, mais c'est RNRT, et on garde Mataroni pour l'entraînement. De C : les deux années sont présentes des deux côtés, donc on ne confond plus l'effet de l'année avec celui du site. Et de D, rien : aucun détecteur ne choisit ce qu'on écoute.
Tout a été tiré le 7 octobre, avant la première écoute. Une limite que je signale : j'ai choisi d'écouter autant d'enregistrements dans chacun des trois niveaux, c'est mon choix.
Voilà pour la théorie. Maintenant, ce que l'écoute en dit.
""")

# ======================================================================== 3.1 · suppositions (deux vues)
T26 = {k.split("/")[1]: v for k, v in TR.items() if k.startswith("2026/")}
pos_2023 = PREV["niveau3"]["pos"]
HYP = [
    ("Le test contiendra assez d'enregistrements positifs",
     "assez pour mesurer le rappel : la part des chants que le détecteur trouve",
     f"{pos_test} sur {n_test}",
     f"positifs : {pos_2023} dans les stations de 2023, {pos_test - pos_2023} seulement sur les sites de 2026. Trop peu pour mesurer un rappel.", "FAUX"),
    ("À RNRT, on entendra l'espèce",
     "elle y est connue sur le terrain : j'ai donc réservé tout ce site au test",
     f"{N2['pos']} sur {N2['n']}",
     f"positif, dans {N2['points']} points d'écoute. À RNRT, on ne peut donc mesurer que les fausses alertes, pas le rappel.", "FAUX"),
    ("L'espèce chante surtout aux pics du matin et du soir",
     "j'ai donc tiré deux fois plus d'enregistrements dans ces deux tranches horaires",
     f"{T26['pic_soir']['pos']} sur {T26['pic_soir']['n']} au pic du soir",
     f"En 2026 : {T26['aube']['pos']} positif sur {T26['aube']['n']} à l'aube, {T26['pic_matin']['pos']} sur {T26['pic_matin']['n']} au pic du matin, {T26['soir']['pos']} sur {T26['soir']['n']} le soir. Le matin se confirme, pas le soir.", "EN PARTIE"),
    ("Deux enregistrements tirés au sort sont indépendants",
     "je pensais que chaque enregistrement apportait une information nouvelle",
     f"{I1['grappes_pos']} points d'écoute sur {I1['grappes']}",
     f"Au niveau 1, les {I1['pos']} positifs viennent de {I1['grappes_pos']} points d'écoute. Les enregistrements d'un même point d'écoute se ressemblent.", "FAUX"),
]
s = content(2, "En octobre, avant d'écouter, j'avais fait quatre suppositions", ["plan.py : training_lot()", "plan.py : evaluation_set()"])
for j, (h, base, *_r) in enumerate(HYP):
    x, y = 0.6 + (j % 2) * 6.17, 1.85 + (j // 2) * 2.45
    box(s, x, y, 5.96, 2.25, PALER, radius=0.04, name=f"!!hyp{j}")
    box(s, x, y + 0.1, 0.07, 2.05, GOLD, name=f"!!hypb{j}")
    text(s, x + 0.35, y + 0.2, 0.7, 0.8, P(str(j + 1), size=40, bold=True, color=GOLD, font="Cambria", after=0), anchor="m", name=f"!!hypn{j}")
    text(s, x + 1.05, y + 0.2, 4.7, 1.2, P(h, size=19, bold=True, font="Cambria", after=0, line=0.95), anchor="m", name=f"!!hypt{j}")
    text(s, x + 1.05, y + 1.45, 4.7, 0.6, P(base, size=14.5, color=MUTED, after=0, line=0.95), name=f"!!hyps{j}")
notes(s, """
Avant d'écouter quoi que ce soit, en octobre, j'avais fait quatre suppositions. Elles ont décidé de ce que j'ai tiré au sort, donc de ce que j'ai écouté.
Un : le test contiendrait assez d'enregistrements avec l'espèce pour mesurer quelle part des chants le détecteur trouve.
Deux : à RNRT, on entendrait l'espèce. Elle y est connue sur le terrain. J'ai donc réservé tout ce site au test, comme site jamais entendu.
Trois : l'espèce chante surtout aux pics d'activité du matin et du soir. J'ai tiré deux fois plus d'enregistrements dans ces deux tranches horaires.
Quatre, celle que je n'avais même pas formulée : deux enregistrements tirés au sort sont indépendants, c'est-à-dire que chacun apporte une information nouvelle.
Voyons ce que l'écoute a répondu.
""")

s = content(2, "Après l'écoute : trois suppositions fausses, une vraie en partie", ["inventaire.py : weighted_prevalence()", "inventaire.py : intra_cluster_correlation()"], page=False)
for j, (h, _base, gros, detail, verdict) in enumerate(HYP):
    y = 1.8 + j * 1.2
    box(s, 0.6, y, 4.55, 1.1, PALER, radius=0.04, name=f"!!hyp{j}")
    box(s, 0.6, y + 0.1, 0.07, 0.9, GOLD, name=f"!!hypb{j}")
    text(s, 0.82, y + 0.15, 0.45, 0.8, P(str(j + 1), size=26, bold=True, color=GOLD, font="Cambria", after=0), anchor="m", name=f"!!hypn{j}")
    text(s, 1.3, y + 0.1, 3.75, 0.9, P(h, size=15, bold=True, font="Cambria", after=0, line=0.92), anchor="m", name=f"!!hypt{j}")
    faux = verdict == "FAUX"
    chip(s, 5.32, y + 0.35, 1.28, 0.4, verdict, TERRA if faux else GOLD, color="FFFFFF" if faux else DARK, size=12)
    box(s, 6.77, y, 5.96, 1.1, "FFFFFF", radius=0.04, line=PALE)
    text(s, 7.0, y + 0.06, 5.6, 0.42, P(gros, size=20, bold=True, color=TERRA if faux else GOLD_DARK, font="Cambria", after=0), anchor="m")
    text(s, 7.0, y + 0.5, 5.6, 0.55, P(detail, size=13, color=INK, after=0, line=0.93))
methode(s, 0.6, 6.62, 12.13, f"chiffres tirés des {n_test} enregistrements du test. Limite : 24 à 46 enregistrements par tranche horaire, trop peu pour comparer deux tranches entre elles.", h=0.3)
notes(s, f"""
Les suppositions se rangent à gauche. À droite, ce que l'écoute a répondu.
Un : sur les {n_test} enregistrements du test, {pos_test} contiennent l'espèce. Mais {pos_2023} viennent des stations de 2023. Sur les sites de 2026, il n'y en a que {pos_test - pos_2023}. C'est trop peu pour mesurer quelle part des chants un détecteur trouve. Ce n'est pas le tirage qui est raté : c'est l'espèce qui est rare.
Deux : à RNRT, aucun enregistrement avec l'espèce, sur {N2['n']} écoutés dans {N2['points']} points d'écoute. Cela ne prouve pas que l'espèce est absente du site. Mais sur ce site, on ne peut compter que les fausses alertes du détecteur, pas les chants qu'il trouve.
Trois : les pics. En 2026, on entend l'espèce dans {T26['aube']['pos']} enregistrement sur {T26['aube']['n']} à l'aube et {T26['pic_matin']['pos']} sur {T26['pic_matin']['n']} au pic du matin. Mais aucun sur {T26['pic_soir']['n']} au pic du soir, et aucun sur {T26['soir']['n']} le soir. Tirer deux fois plus au pic du soir n'était pas justifié. Je dis « en partie » et pas « faux », parce que les effectifs sont trop petits pour comparer deux tranches horaires.
Quatre : l'indépendance. Au niveau 1, les {I1['pos']} enregistrements avec l'espèce viennent de {I1['grappes_pos']} points d'écoute, sur {I1['grappes']}. C'est la diapo suivante.
""")

# ======================================================================== 3.2 · indépendance (deux vues)
points = K["niveau1_points"]
n84 = sum(p["n"] for p in points)
n_eff = int(round(I1["n_efficace"]))
CX, CY, CW, CH = 0.6, 1.85, 1.2, 1.17  # grille 6 × 4 des points d'écoute


def panneau_independance(s, lignes):
    box(s, 8.2, 1.85, 4.53, 4.68, PALER, radius=0.04)
    text(s, 8.5, 2.03, 3.95, 4.35, lignes)


s = content(2, f"Niveau 1 du test : {n84} enregistrements pour {I1['grappes']} points d'écoute", ["inventaire.py : intra_cluster_correlation()"])
i = 0
for k, p in enumerate(points):
    x, y = CX + (k % 6) * CW, CY + (k // 6) * CH
    box(s, x, y, CW - 0.08, CH - 0.08, PALER, radius=0.06)
    text(s, x + 0.1, y + 0.06, CW - 0.25, 0.22, P(p["point"].split("/")[0], size=10, color=MUTED, after=0))
    for j in range(p["n"]):
        dot(s, x + 0.12 + (j % 4) * 0.25, y + 0.36 + (j // 4) * 0.27, 0.2, GOLD if j < p["pos"] else SAGE, name=f"!!e{i}")
        i += 1
panneau_independance(s, [
    P(f"{n84}", size=44, bold=True, color=TEAL, font="Cambria", after=0),
    P("enregistrements de 2 minutes, écoutés en entier : un rond par enregistrement", size=15, after=12, line=0.95),
    P(f"{I1['grappes']}", size=44, bold=True, color=TEAL, font="Cambria", after=0),
    P("points d'écoute : une case par point d'écoute, avec le nom de son site", size=15, after=12, line=0.95),
    P(R("●  ", color=GOLD, size=18), R(f"{I1['pos']} enregistrements avec A. blanci", bold=True), f", tous dans {I1['grappes_pos']} points d'écoute de Mataroni", size=15, after=6, line=0.95),
    P(R("●  ", color=SAGE, size=18), "enregistrement sans A. blanci", size=15, after=0),
])
notes(s, f"""
Voici le niveau 1 du test, dessiné tel qu'il est. Chaque rond est un enregistrement de deux minutes que j'ai écouté en entier : il y en a {n84}. Chaque case est un point d'écoute, avec le nom de son site : il y en a {I1['grappes']}.
En or, les enregistrements où l'on entend A. blanci : il y en a {I1['pos']}. Ils sont tous dans deux points d'écoute de Mataroni, en haut à gauche.
Autrement dit : dans un point d'écoute, soit l'espèce est là et on l'entend souvent, soit elle n'y est pas et on ne l'entend jamais. Les enregistrements d'un même point d'écoute se ressemblent. Écouter un deuxième enregistrement du même point d'écoute apprend peu de chose.
Alors, combien valent vraiment ces {n84} enregistrements ?
""")

s = content(2, f"…et ces {n84} enregistrements n'en valent que {n_eff}", ["inventaire.py : intra_cluster_correlation()"], page=False, ms=1600)
for i in range(n84):
    slot = i * n_eff // n84
    dot(s, CX + (slot % 6) * CW + 0.31, CY + (slot // 6) * CH + 0.3, 0.5, TEAL, name=f"!!e{i}")
panneau_independance(s, [
    P("Dans un point d'écoute, l'espèce est souvent là, ou jamais. Un deuxième enregistrement du même point d'écoute apprend donc peu de chose.", size=13.5, after=7, line=0.95),
    P(fr(I1["icc"], 2), size=28, bold=True, color=TERRA, font="Cambria", after=0),
    P("corrélation entre deux enregistrements d'un même point d'écoute (0 : aucune ressemblance ; 1 : identiques)", size=13.5, after=7, line=0.95),
    P(str(n_eff), size=28, bold=True, color=TEAL, font="Cambria", after=0),
    P(f"enregistrements indépendants apporteraient autant d'information que nos {n84}", size=13.5, after=9, line=0.95),
    P(R("Conséquence : ", bold=True), "nos intervalles de confiance (marges d'erreur) étaient trop étroits. Ils sont maintenant calculés par point d'écoute entier.", size=13.5, after=7, line=0.95),
    P(f"Même effet, moins fort, à l'entraînement : les {LOT['lot1']['n']} extraits de 2026 en valent {fr(LOT['lot1']['n_efficace'])}.", size=13, color=MUTED, after=0, line=0.95),
])
methode(s, 0.6, 6.58, 12.13, f"références : Ridout et al. (1999), Kish (1965). Limite : avec {I1['pos']} positifs seulement, {n_eff} est un ordre de grandeur.", h=0.3)
notes(s, f"""
Les {n84} ronds se regroupent. Ces {n84} enregistrements n'apportent pas plus d'information que {n_eff} enregistrements indépendants.
D'où vient ce chiffre ? On mesure à quel point deux enregistrements d'un même point d'écoute se ressemblent. Zéro voudrait dire qu'ils n'ont rien à voir. Un voudrait dire qu'ils sont identiques. Ici, on trouve {fr(I1['icc'], 2)} : c'est très élevé.
La conséquence pratique : mes marges d'erreur étaient trop étroites. Je les calculais comme si j'avais {n84} informations indépendantes, alors que j'en ai {n_eff}. Désormais, toutes les marges d'erreur sont calculées en raisonnant par point d'écoute entier, et plus par enregistrement.
C'est pareil à l'entraînement, en moins fort : les {LOT['lot1']['n']} extraits tirés sur les sites de 2026 en valent {fr(LOT['lot1']['n_efficace'])}.
La limite, et elle est importante : tout repose sur {I1['pos']} enregistrements avec l'espèce. {n_eff} est un ordre de grandeur, pas un chiffre précis.
""")

# ======================================================================== 3.3 · prévalence et métriques
s = content(2, "La prévalence change beaucoup d'un site à l'autre", ["inventaire.py : weighted_prevalence()"])
text(s, 0.6, 1.85, 6.6, 0.55, [
    P("Part des extraits d'entraînement où l'on entend A. blanci, par site", size=16, bold=True, after=0),
    P("extraits écoutés pour l'entraînement ; comptage simple, sans poids", size=12.5, color=MUTED, after=0)])
NOMS = {"Molokoi": "Molokoï", "Tresor": "Trésor", "PatawaEst": "Patawa Est", "PatawaOuest": "Patawa Ouest"}
rows = sorted(SITES_LOTS.values(), key=lambda r: -r["pos"] / r["extraits"])
vmax = max(r["pos"] / r["extraits"] for r in rows)
for j, r in enumerate(rows):
    y = 2.6 + j * 0.47
    part = r["pos"] / r["extraits"]
    coul = BLEU if r["site"] in ("Kaw", "Molokoi", "Tresor") else ORANGE
    text(s, 0.6, y, 1.45, 0.36, P(NOMS.get(r["site"], r["site"]), size=14, align="r", after=0), anchor="m")
    box(s, 2.2, y + 0.04, max(3.3 * part / vmax, 0.04), 0.28, coul, radius=0.3)
    text(s, 2.2 + max(3.3 * part / vmax, 0.04) + 0.1, y, 2.2, 0.36, P(R(pct(part, 0), bold=True), R(f"   {r['pos']} extraits sur {r['extraits']}", color=MUTED, size=12), size=14, after=0), anchor="m")
box(s, 2.19, 2.55, 0.015, 7 * 0.47, SAGE)
text(s, 2.2, 5.92, 5.0, 0.25, P(R("■ ", color=BLEU), R("stations de 2023, suivies toute l'année     ", color=MUTED), R("■ ", color=ORANGE), R("sites de 2026", color=MUTED), size=12, after=0))
mata_part = SITES_LOTS["Mataroni"]["pos"] / SITES_LOTS["Mataroni"]["extraits"]
text(s, 0.6, 6.22, 6.8, 0.55, P(R("Et à l'intérieur d'un site, cela dépend du point d'écoute : ", bold=True), f"à Mataroni, {pct(mata_part, 0)} des extraits d'entraînement, mais {TEST_SITE['Mataroni']['pos']} enregistrements sur {TEST_SITE['Mataroni']['n']} au test.", size=13.5, color=INK, after=0, line=0.95))
cartes = [
    ("Au test aussi, l'écart est grand",
     f"Prévalence de {pct(N1['ponderee'])} sur les sites de 2026 (niveau 1), de {pct(PREV['niveau3']['ponderee'], 0)} dans les stations de 2023 (niveau 3)."),
    ("L'AP ne se compare pas d'un niveau à l'autre",
     "La précision moyenne (AP) d'un détecteur monte toute seule quand la prévalence est forte : on la lit niveau par niveau."),
    ("Des intervalles de confiance plus larges, mais justes",
     f"Calculés par point d'écoute entier : au niveau 1, la prévalence est de {pct(N1['ponderee'])}, avec un intervalle de {fr(100 * N1['ic_points'][0], 0)} à {pct(N1['ic_points'][1])}."),
    ("Niveau 1 : trop peu de positifs pour un rappel",
     f"{N1['pos']} positifs seulement : même si un détecteur les trouve tous, son vrai rappel peut aller de {pct(wilson_bas, 0)} à 100 %."),
]
for j, (t, d) in enumerate(cartes):
    y = 1.85 + j * 1.22
    card(s, 7.6, y, 5.13, 1.12, [P(t, size=15, bold=True, color=TEAL, after=3), P(d, size=13, after=0, line=0.95)], pad=0.28)
notes(s, f"""
Deuxième enseignement : la prévalence, c'est-à-dire la part des enregistrements où l'on entend l'espèce, n'est pas la même partout.
À gauche, la part des extraits écoutés pour l'entraînement où l'on entend A. blanci, site par site. C'est un comptage simple. En bleu, les trois stations de 2023, suivies toute l'année : de 20 à 40 %. En orange, les sites de 2026 : {pct(mata_part, 0)} à Mataroni, moins de 5 % ailleurs, zéro à Patawa Ouest.
Et à l'intérieur d'un même site, cela dépend encore du point d'écoute. À Mataroni : {pct(mata_part, 0)} des extraits d'entraînement, mais seulement {TEST_SITE['Mataroni']['pos']} enregistrements sur {TEST_SITE['Mataroni']['n']} dans les points d'écoute tombés au test.
À droite, ce que cela change pour juger un détecteur.
Un : au test aussi, l'écart est grand. La prévalence est de {pct(N1['ponderee'])} sur les sites de 2026, et de {pct(PREV['niveau3']['ponderee'], 0)} dans les stations de 2023.
Deux : la note qu'on donne à un détecteur monte toute seule là où l'espèce est fréquente. Donc on ne compare jamais la note obtenue sur un niveau à celle obtenue sur un autre.
Trois : les marges d'erreur, calculées par point d'écoute entier, sont plus larges, mais justes. Au niveau 1, la prévalence est de {pct(N1['ponderee'])}, mais la vraie valeur peut être n'importe où entre 0 et {pct(N1['ic_points'][1])}.
Quatre : au niveau 1, il n'y a que {N1['pos']} enregistrements avec l'espèce. Même si un détecteur les trouve tous les trois, on ne peut pas conclure qu'il trouve tous les chants : sa vraie part de chants trouvés peut aller de {pct(wilson_bas, 0)} à 100 %.
""")

# ======================================================================== 3.4 · ce que j'aurais dû faire, test n° 2
s = content(2, "Ce que j'aurais dû faire avant, et ma proposition pour la suite", ["plan.py : evaluation_set()"])
card(s, 0.6, 1.85, 5.2, 4.6, [
    P("Ce que j'aurais dû faire en octobre", size=19, bold=True, color=TERRA, after=10),
    puce(R("Écouter d'abord un petit échantillon : ", bold=True), "une centaine d'enregistrements tirés au hasard, avant de décider du reste", color=TERRA, size=15, line=0.97),
    puce("J'aurais su tout de suite que la prévalence est faible (environ 2 %) et que l'espèce se concentre sur quelques points d'écoute", color=TERRA, size=15, line=0.97),
    puce("Je n'aurais pas tiré deux fois plus au pic du soir, ni compté sur RNRT pour entendre l'espèce", color=TERRA, size=15, line=0.97),
    puce("J'aurais mis plus d'heures d'écoute là où le résultat est le plus incertain, au lieu de suivre une intuition", color=TERRA, size=15, after=0, line=0.97),
], bar=TERRA)
box(s, 6.1, 1.85, 6.63, 4.6, PALER, radius=0.04)
text(s, 6.4, 2.0, 6.0, 0.4, P("Ma proposition : un deuxième test, tiré en trois temps", size=19, bold=True, color=TEAL, after=0))
phases = [("1", "Un détecteur donne un score à chaque enregistrement", "Blanciperch V0, un de nos prototypes, sur les points d'écoute du test"),
          ("2", "On range les enregistrements en trois strates", "score bas, moyen, élevé ; on tire au sort dans chacune, davantage dans la strate élevée"),
          ("3", "Chaque écoute est comptée avec son poids", "comme aujourd'hui : prévalence et rappel restent justes, avec plus de positifs par heure d'écoute")]
for j, (n, t, d) in enumerate(phases):
    y = 2.5 + j * 0.92
    dot(s, 6.4, y + 0.04, 0.5, GOLD)
    text(s, 6.4, y + 0.04, 0.5, 0.5, P(n, size=18, bold=True, color=DARK, font="Cambria", align="c", after=0), anchor="m")
    text(s, 7.1, y, 5.4, 0.35, P(t, size=16, bold=True, after=0))
    text(s, 7.1, y + 0.36, 5.4, 0.45, P(d, size=13.5, color=MUTED, after=0, line=0.95))
text(s, 6.4, 5.28, 6.05, 1.1, [
    P(R("Différence avec l'écoute guidée (méthode D) : ", bold=True), "on écoute aussi des enregistrements à score bas. On peut donc entendre un chant que le détecteur a manqué.", size=13, after=4, line=0.95),
    P(R(f"Gabaret et Pai ({PA['points_hors_plan']} points d'écoute jamais écoutés) : ", bold=True), "je propose de les ajouter au test, comme deuxième site jamais entendu.", size=13, after=0, line=0.95)])
methode(s, 0.6, 6.58, 12.13, "référence : sondage en deux phases (Neyman, 1938). Limite : le gain dépend de la qualité du détecteur, on ne le connaîtra qu'après l'écoute.", h=0.3)
notes(s, f"""
Ce que j'aurais dû faire avant. C'est une diapo que je tiens à garder dans chaque présentation.
J'aurais dû commencer par écouter un petit échantillon : une centaine d'enregistrements tirés complètement au hasard, avant de décider du reste. En trois ou quatre heures d'écoute, j'aurais su que l'espèce est rare, environ 2 % des enregistrements, et qu'elle se concentre sur quelques points d'écoute. Je n'aurais pas tiré deux fois plus au pic du soir. Je n'aurais pas compté sur RNRT pour entendre l'espèce. Et j'aurais mis plus d'heures d'écoute là où le résultat est le plus incertain, au lieu de suivre une intuition.
À droite, ce que je propose pour la suite : un deuxième test, tiré en trois temps.
Un : un détecteur donne un score à chaque enregistrement. Je propose Blanciperch, un de nos prototypes, que vous verrez à la fin.
Deux : on range les enregistrements en trois groupes, score bas, moyen, élevé. On tire au sort dans chacun, en tirant davantage dans le groupe élevé, là où il y a le plus de chances d'entendre l'espèce.
Trois : comme c'est nous qui tirons au sort, on sait toujours quelle chance chaque enregistrement avait d'être tiré. Chaque écoute garde donc son poids, et les résultats restent justes.
Ce n'est pas l'écoute guidée que j'ai critiquée tout à l'heure. La différence : ici, on écoute aussi des enregistrements à score bas. On peut donc entendre un chant que le détecteur a manqué.
Et je propose d'ajouter Gabaret et Pai, {PA['points_hors_plan']} points d'écoute que personne n'a écoutés, comme deuxième site jamais entendu. À vous de me dire si l'espèce y est attendue : c'est ce qui a manqué à RNRT.
C'est une des décisions que j'attends de vous à la fin.
""")

# ======================================================================== 4.1 · fiche d'identité
s = content(3, "Les encodeurs : quatre réseaux déjà entraînés sur des sons", ["notes/encodeurs/", "presentation_10/chiffres.py"])
amph = {k: v["par_classe"].get("Amphibia", 0) for k, v in ET.items()}
COLS = ["BirdNET 2.4", "BirdNET+ 3.0.1", "Perch 2.0", "AudioProtoPNet"]
LIGNES = [
    ("Auteur, date", ["Cornell, TU Chemnitz · 2023", "équipe BirdNET · nov. 2026", "Google DeepMind · 2025", "DBD research group · 2024"]),
    ("Usage commercial", ["interdit · CC BY-NC-SA 4.0", "autorisé · Apache 2.0", "autorisé · Apache 2.0", "interdit · CC BY-NC 4.0"]),
    ("Type de réseau", ["convolution, EfficientNet-B0", "convolution, EfficientNetV2-S", "convolution, EfficientNet-B3", "convolution, ConvNeXt-B"]),
    ("Paramètres du réseau", ["non publié", "86 millions (mesuré)", "≈ 12 millions (réseau seul)", "137,5 millions"]),
    ("Son écouté à la fois", ["3 secondes", "3 secondes", "5 secondes", "5 secondes"]),
    ("Résumé produit (embedding)", ["1 024 nombres", "1 280 nombres", "1 536 nombres", "1 024 nombres"]),
    ("Score d'une espèce (logit)", ["un seul calcul", "trois calculs combinés", "4 sons modèles par espèce", "5 sons modèles par espèce"]),
    ("Espèces et sons connus", [fr(ET["birdnet_2.4"]["classes"]), "11 725", fr(ET["perch_2.0"]["classes"]), "≈ 9 734, oiseaux seuls"]),
    ("dont amphibiens", [str(amph["birdnet_2.4"]), "649", f"au moins {fr(amph['perch_2.0'])}", "0"]),
    ("Sons d'entraînement", ["≈ 10 millions d'extraits de 3 secondes", "≈ 58 000 heures, dont 970 d'amphibiens", "1,54 million d'enregistrements, dont 3,6 % d'amphibiens", "plus de 6 800 heures, venues de Xeno-canto"]),
]
LX, LW, TY, HH, RH = 0.6, 2.55, 1.75, 0.62, 0.37
CW4 = (12.13 - LW) / 4
for c, nom in enumerate(COLS):
    x = LX + LW + c * CW4
    lance = c < 3
    box(s, x + 0.03, TY, CW4 - 0.06, HH, DARK2 if lance else GRIS, radius=0.08)
    text(s, x, TY + 0.04, CW4, 0.34, P(nom, size=16, bold=True, color="FFFFFF", font="Cambria", align="c", after=0), anchor="m")
    text(s, x, TY + 0.36, CW4, 0.22, P("calculé sur tout notre corpus" if lance else "pas encore lancé", size=10.5, color=GOLD if lance else "FFFFFF", bold=True, align="c", after=0), anchor="m")
for r, (nom, vals) in enumerate(LIGNES):
    y = TY + HH + 0.06 + r * RH
    RH_r = RH + 0.18 * (r == len(LIGNES) - 1)
    if r % 2 == 0:
        box(s, LX, y, 12.13, RH_r, PALER)
    text(s, LX + 0.12, y, LW - 0.15, RH_r, P(nom, size=12.5, bold=True, color=TEAL, after=0), anchor="m")
    for c, v in enumerate(vals):
        x = LX + LW + c * CW4
        if nom == "Usage commercial":
            chip(s, x + 0.1, y + 0.04, CW4 - 0.2, RH - 0.08, v, VERT if v.startswith("autorisé") else TERRA, size=11.5)
        else:
            text(s, x + 0.05, y, CW4 - 0.1, RH_r, P(v, size=12 if len(v) > 28 else 13, bold=nom == "dont amphibiens", align="c", after=0, line=0.9), anchor="m")
yb = TY + HH + 0.06 + len(LIGNES) * RH + 0.18 + 0.08
box(s, LX, yb, 12.13, 0.42, DARK, radius=0.15)
text(s, LX, yb, 12.13, 0.42, P("Aucun des quatre ne connaît ", R("Anomaloglossus blanci", italic=True), " : il faut entraîner notre propre détecteur, à partir de leurs résumés.", size=14.5, bold=True, color="FFFFFF", align="c", after=0), anchor="m")
notes(s, f"""
Les encodeurs. Un encodeur, c'est un réseau de neurones déjà entraîné par quelqu'un d'autre, sur des millions de sons. On lui donne trois ou cinq secondes de son, il rend une liste de nombres qui résume ce son. Cette liste s'appelle l'embedding. Notre détecteur travaille sur ces résumés, pas sur le son lui-même.
Voici la fiche d'identité des quatre encodeurs que nous avons retenus. Je la lis ligne par ligne.
Qui les a faits : BirdNET 2.4, l'université Cornell et celle de Chemnitz. BirdNET+ 3.0.1, la même équipe, sorti en novembre. Perch 2.0, Google DeepMind. AudioProtoPNet, un groupe universitaire allemand. Les trois premiers ont tourné sur tout notre corpus. Le quatrième n'a pas été lancé.
L'usage commercial, c'est la ligne à regarder. BirdNET 2.4 et AudioProtoPNet l'interdisent. BirdNET+ 3.0.1 et Perch 2.0 l'autorisent. Or l'ONF est un établissement public à caractère industriel et commercial : cette clause est une vraie question pour nous. Les fournisseurs ne disent rien de précis sur les organismes publics, et je ne suis pas juriste.
Le type de réseau : les quatre sont des réseaux de convolution, la famille des réseaux qui analysent des images. La taille va d'une douzaine de millions de paramètres à plus de cent millions. Un paramètre, c'est un réglage que le réseau a appris.
Le son écouté à la fois : trois secondes pour BirdNET, cinq pour Perch. Le résumé produit : de 1 024 à 1 536 nombres.
Ce qu'ils connaissent : de 6 500 à près de 15 000 espèces et sons, surtout des oiseaux. Les amphibiens : {amph['birdnet_2.4']} dans BirdNET 2.4, 649 dans BirdNET+, au moins {fr(amph['perch_2.0'])} dans Perch. Pour Perch c'est un minimum : {fr(ET['perch_2.0']['par_classe']['non classée'])} noms de sa liste n'ont pas pu être rangés dans un groupe d'animaux.
Les sons d'entraînement : pour BirdNET+, 970 heures d'amphibiens sur 58 000. Pour Perch, 3,6 % des enregistrements. Aucun fournisseur ne dit quelle part vient d'Amazonie.
Et la ligne du bas : aucun des quatre ne connaît A. blanci. Il n'y a pas de score tout prêt pour notre espèce. Il faut entraîner notre propre détecteur, à partir de leurs résumés.
""")

# ======================================================================== 4.2 · du son à l'embedding
s = content(3, "Du son à l'embedding : le même chemin dans les quatre encodeurs", ["encoders/bacpipe_encoder.py", "encoders/birdnet3.py"])
YS, HS = 2.2, 1.6
# onde
box(s, 0.6, YS, 1.75, HS, ECRAN, radius=0.05)
for j in range(26):
    a = (0.18 + 0.5 * abs(math.sin(j * 1.9)) * abs(math.sin(j * 0.37 + 1))) * HS * 0.42
    box(s, 0.72 + j * 0.058, YS + HS / 2 - a, 0.028, 2 * a, ONDE)
# spectrogramme
gx, cols, rws = 2.95, 13, 8
cw, chh = 1.85 / cols, HS / rws
for i in range(cols):
    for j in range(rws):
        v = 0.5 + 0.5 * math.sin(i * 0.9 + j * 0.2) * math.cos(j * 1.3 - i * 0.15)
        if j in (2, 3) and i % 3 != 2:
            v = 1
        box(s, gx + i * cw, YS + j * chh, cw + 0.004, chh + 0.004, GOLD if v > 0.93 else TEAL if v > 0.62 else DARK2 if v > 0.35 else DARK)
# réseau : couches qui rétrécissent
for dx, hh, coul in [(0, 1.6, DARK2), (0.42, 1.3, DARK2), (0.84, 1.0, TEAL), (1.26, 0.72, TEAL)]:
    box(s, 5.4 + dx, YS + (HS - hh) / 2, 0.3, hh, coul, radius=0.2)
# carte 8 × 4
box(s, 7.55, YS + 0.2, 2.0, 1.2, PALER, radius=0.04, line=SAGE, name="!!carte")
for i in range(8):
    for j in range(4):
        v = abs(math.sin(i * 1.7 + j * 2.3))
        box(s, 7.63 + i * 0.23, YS + 0.3 + j * 0.26, 0.19, 0.2, GOLD if (i, j) == (5, 1) else TEAL if v > 0.6 else SAGE, radius=0.2)
# embedding
box(s, 10.35, YS, 0.42, HS, "FFFFFF", radius=0.1, line=SAGE, name="!!emb")
for j in range(8):
    v = abs(math.sin(j * 2.1 + 0.5))
    box(s, 10.41, YS + 0.08 + j * 0.185, 0.3, 0.14, GOLD if v > 0.85 else TEAL if v > 0.45 else SAGE)
# stock
box(s, 11.45, YS + 0.35, 1.28, 0.9, DARK2, radius=0.12)
text(s, 11.45, YS + 0.35, 1.28, 0.9, P("rangé sur disque", size=13, bold=True, color="FFFFFF", align="c", after=0, line=0.95), anchor="m")
for x1, x2 in ((2.42, 2.88), (4.87, 5.32), (7.05, 7.48), (9.62, 10.28), (10.84, 11.38)):
    arrow(s, x1, YS + HS / 2, x2, YS + HS / 2)
text(s, 9.5, YS + 0.42, 0.9, 0.3, P("moyenne", size=11.5, color=MUTED, align="c", after=0))
etiq = [(0.5, 1.95, "le son", "3 ou 5 secondes"), (2.75, 2.25, "spectrogramme", "l'image du son : temps × fréquence"),
        (5.0, 2.3, "réseau de convolution", "des dizaines de couches qui repèrent des motifs"),
        (7.45, 2.15, "carte", "ce que le réseau a repéré, zone par zone"), (9.71, 1.7, "embedding", "le résumé du son : 1 024 à 1 536 nombres")]
for x, w, t, d in etiq:
    text(s, x, YS + HS + 0.1, w, 0.7, [P(t, size=14, bold=True, align="c", after=0), P(d, size=11.5, color=MUTED, align="c", after=0, line=0.92)])
fiches = [
    ("BirdNET 2.4", "écoute 3 secondes", "deux spectrogrammes : un pour les graves (0 à 3 kHz), un pour le reste (0,5 à 15 kHz)"),
    ("BirdNET+ 3.0.1", "écoute 3 secondes", "un seul spectrogramme, plus fin, qui monte jusqu'à 15 kHz"),
    ("Perch 2.0", "écoute 5 secondes", "spectrogramme de 60 Hz à 16 kHz ; carte de 16 × 4, soit 64 zones"),
]
for j, (nom, entree, spectro) in enumerate(fiches):
    x = 0.6 + j * 3.1
    card(s, x, 4.85, 2.98, 1.6, [
        P(nom, size=16, bold=True, color=TEAL, font="Cambria", after=3),
        P(entree, size=13.5, bold=True, after=2), P(spectro, size=12.5, after=0, line=0.93)], pad=0.26)
card(s, 9.9, 4.85, 2.83, 1.6, [
    P("Quatre réseaux de convolution", size=13.5, bold=True, color=GOLD_DARK, font="Cambria", after=3, line=0.92),
    P("Ils lisent le spectrogramme comme une image. Aucun n'est un transformer, l'autre grande famille de réseaux.", size=12, after=0, line=0.93)], bar=GOLD, pad=0.26)
methode(s, 0.6, 6.58, 12.13, "source : documentation des fournisseurs, lue le 10/12. Limite : pour Perch, l'article annonce une carte de 5 × 3 zones ; le modèle distribué en a 16 × 4.", h=0.3)
notes(s, """
Comment un encodeur passe du son à l'embedding, c'est-à-dire au résumé chiffré. Le chemin est le même dans les quatre.
On part du son : trois secondes pour BirdNET, cinq pour Perch.
On en fait un spectrogramme. C'est l'image du son que vous connaissez : le temps en largeur, la fréquence en hauteur.
Cette image traverse un réseau de convolution. Ce sont des dizaines de couches. Chaque couche regarde de petites zones de l'image et y repère des motifs. D'une couche à l'autre, l'image rétrécit et les motifs deviennent plus élaborés.
À la sortie, il reste une petite carte : pour chaque zone du spectrogramme, ce que le réseau y a repéré. Chez Perch, cette carte a 64 zones.
On fait la moyenne de toutes les zones. Le résultat, c'est l'embedding : une liste de 1 024 à 1 536 nombres qui résume la fenêtre de son. C'est lui qu'on range sur disque, et c'est sur lui qu'on entraîne notre détecteur.
En bas, ce qui change d'un encodeur à l'autre : la durée écoutée et la finesse du spectrogramme. BirdNET 2.4 a une particularité : il fabrique deux spectrogrammes, un pour les graves et un pour le reste.
Les quatre sont des réseaux de convolution. Aucun n'est un transformer, qui est l'autre grande famille de réseaux, celle des outils comme ChatGPT.
Une limite : pour Perch, l'article scientifique annonce une carte de 5 sur 3 ; le modèle qu'on télécharge, celui qu'on utilise, a 16 sur 4.
""")

# ======================================================================== 4.3 · les logits
s = content(3, "Comment un encodeur donne un score à une espèce (le « logit »)", ["encoders/bacpipe_encoder.py", "logits_perch_v2.py"])
TX = [0.6, 4.71, 8.82]
tetes = [("BirdNET 2.4", "Un seul calcul"), ("BirdNET+ 3.0.1", "Trois calculs combinés"), ("Perch 2.0", "Quatre sons modèles par espèce")]
for x, (nom, sous) in zip(TX, tetes, strict=True):
    box(s, x, 1.8, W3, 4.15, PALER, radius=0.04)
    text(s, x + 0.3, 1.95, W3 - 0.6, 0.6, [P(nom, size=17, bold=True, color=TEAL, font="Cambria", after=0), P(sous, size=13.5, bold=True, after=0)])
# 1 : embedding → poids → scores
x = TX[0] + 0.45
box(s, x, 2.85, 0.42, 1.5, "FFFFFF", radius=0.1, line=SAGE, name="!!emb")
for j in range(7):
    v = abs(math.sin(j * 2.1 + 0.5))
    box(s, x + 0.06, 2.93 + j * 0.2, 0.3, 0.14, GOLD if v > 0.85 else TEAL if v > 0.45 else SAGE)
arrow(s, x + 0.55, 3.6, x + 1.35, 3.6)
text(s, x + 0.5, 3.25, 0.9, 0.3, P("× poids", size=12, color=MUTED, align="c", after=0))
for j, v in enumerate((0.25, 0.9, 0.4, 0.15, 0.6)):
    box(s, x + 1.5, 2.95 + j * 0.28, 1.3 * v, 0.2, GOLD if v > 0.8 else SAGE, radius=0.3)
text(s, x + 1.5, 4.38, 1.6, 0.25, P("un score par espèce", size=11.5, color=MUTED, after=0))
text(s, TX[0] + 0.3, 4.72, W3 - 0.6, 1.15, P(f"Chaque nombre de l'embedding est multiplié par un poids, puis on additionne. On obtient un score pour chacune des {fr(ET['birdnet_2.4']['classes'])} espèces.", size=13.5, after=0, line=0.95))
# 2 : trois calculs
x = TX[1] + 0.3
for j, (t, p) in enumerate((("la carte entière", "0,40"), ("les moments importants", "0,35"), ("les fréquences importantes", "0,25"))):
    y = 2.85 + j * 0.52
    box(s, x, y, 2.1, 0.42, "FFFFFF", radius=0.2, line=SAGE)
    text(s, x, y, 2.1, 0.42, P(t, size=12, align="c", after=0), anchor="m")
    arrow(s, x + 2.15, y + 0.21, x + 2.6, 3.58, width=1.5)
    text(s, x + 2.1, y - 0.03, 0.6, 0.22, P(p, size=11, bold=True, color=GOLD_DARK, align="c", after=0))
dot(s, x + 2.62, 3.3, 0.56, GOLD)
text(s, x + 2.62, 3.3, 0.56, 0.56, P("Σ", size=18, bold=True, color=DARK, align="c", after=0), anchor="m")
text(s, TX[1] + 0.3, 4.72, W3 - 0.6, 1.15, P("Le premier calcul regarde la carte entière, le deuxième les moments importants, le troisième les fréquences importantes. Les trois scores sont additionnés avec ces poids.", size=13.5, after=0, line=0.95))
# 3 : sons modèles sur la carte
x = TX[2] + 0.3
box(s, x, 2.85, 2.0, 1.2, "FFFFFF", radius=0.04, line=SAGE, name="!!carte")
for i in range(8):
    for j in range(4):
        box(s, x + 0.08 + i * 0.23, 2.95 + j * 0.26, 0.19, 0.2, GOLD if (i, j) == (5, 1) else SAGE, radius=0.2)
for j in range(4):
    dot(s, x + 2.5, 2.88 + j * 0.3, 0.2, TERRA)
    arrow(s, x + 2.48, 2.98 + j * 0.3, x + 1.44, 3.31, color=TERRA, width=0.75)
text(s, x + 2.2, 4.08, 1.2, 0.4, P("4 sons modèles", size=11.5, color=MUTED, align="l", after=0))
text(s, x, 4.08, 2.0, 0.25, P("carte de 64 zones", size=11.5, color=MUTED, align="c", after=0))
text(s, TX[2] + 0.3, 4.72, W3 - 0.6, 1.15, P("Pour chaque espèce, Perch garde 4 sons modèles (des « prototypes »). Il cherche la zone de la carte qui ressemble le plus à l'un d'eux.", size=13.5, after=0, line=0.95))
box(s, 0.6, 6.05, 12.13, 0.5, DARK, radius=0.12)
text(s, 0.8, 6.05, 11.73, 0.5, P(R("Conséquence : ", bold=True, color=GOLD), "notre stock ne garde que l'embedding, pas la carte. Pour avoir les scores de Perch (tirs, pluie, kwata), il a fallu refaire passer tout l'audio.", size=13.5, color="FFFFFF", after=0), anchor="m")
methode(s, 0.6, 6.62, 12.13, "vérifié : nos scores de Perch sont égaux à ceux du modèle d'origine, à 0,000002 près. Limite : aucun de ces scores ne concerne A. blanci.", h=0.3)
notes(s, f"""
Un encodeur ne fait pas que résumer le son. Il donne aussi un score à chacune des espèces qu'il connaît. Ce score brut s'appelle un logit. Les trois encodeurs ne le calculent pas de la même façon.
BirdNET 2.4, le plus simple : un seul calcul. Chaque nombre de l'embedding est multiplié par un poids, et on additionne. On obtient un score pour chacune de ses {fr(ET['birdnet_2.4']['classes'])} espèces.
BirdNET+ 3.0.1 combine trois calculs. Le premier regarde la carte entière. Le deuxième repère les moments importants de la fenêtre. Le troisième repère les fréquences importantes. Les trois scores sont additionnés, avec les poids 0,40, 0,35 et 0,25.
Perch 2.0 fait autrement. Pour chaque espèce, il garde en mémoire quatre sons modèles, qu'on appelle des prototypes. Il cherche, sur la carte, la zone qui ressemble le plus à l'un de ces sons modèles. Perch peut donc reconnaître un son qui n'occupe qu'un petit coin de la fenêtre.
La conséquence pour nous : notre stock ne garde que l'embedding, c'est-à-dire la moyenne de la carte, pas la carte elle-même. On ne peut donc pas en déduire les scores de Perch. Pour les projets tirs, pluie et kwata, il a fallu refaire passer tout l'audio, du 3 au 7 décembre. J'ai vérifié que nos scores sont égaux à ceux du modèle d'origine.
Et pour A. blanci, rien de tout cela ne sert directement : aucun encodeur ne connaît l'espèce. Notre détecteur n'utilise que l'embedding.
""")

# ======================================================================== 5 · encodage
s = content(4, "Le calcul des embeddings : même résultat quel que soit le matériel", ["embed.py : embed_recordings()", "encoders/openvino_session.py"])
chaine = [
    ("On choisit une piste par enregistrement", "Chaque enregistreur a deux micros, donc deux pistes. On prend celle qui a été écoutée ; si elle est étouffée, on prend l'autre."),
    ("On adapte le son à l'encodeur", "Le son est converti de 48 à 32 kHz, sur l'enregistrement entier et en une seule fois."),
    ("On découpe en fenêtres", "3 secondes toutes les 1,5 s, ou 5 secondes toutes les 2,5 s : chaque fenêtre recouvre la moitié de la suivante."),
    ("L'encodeur calcule un embedding par fenêtre", "En pleine précision (32 bits, « float32 »), 4 fenêtres à la fois. Perch 2.0 et BirdNET+ : sur la puce graphique du portable."),
    ("On range le résultat avec son étiquette", "Chaque stock note son encodeur et ses réglages : deux stocks calculés différemment ne peuvent pas être mélangés."),
]
for j, (t, d) in enumerate(chaine):
    y = 1.85 + j * 0.93
    dot(s, 0.6, y + 0.06, 0.52, TEAL)
    text(s, 0.6, y + 0.06, 0.52, 0.52, P(str(j + 1), size=18, bold=True, color="FFFFFF", font="Cambria", align="c", after=0), anchor="m")
    if j < len(chaine) - 1:
        box(s, 0.845, y + 0.6, 0.03, 0.37, SAGE)
    text(s, 1.35, y, 5.3, 0.36, P(t, size=17, bold=True, after=0))
    text(s, 1.35, y + 0.36, 5.3, 0.5, P(d, size=13.5, color=MUTED, after=0, line=0.95))
box(s, 6.9, 1.85, 5.83, 4.6, PALER, radius=0.04)
text(s, 7.2, 2.0, 5.3, 0.4, P("Ce que j'ai mesuré avant de choisir", size=18, bold=True, color=TEAL, after=0))
text(s, 7.2, 2.45, 5.25, 0.6, P(R("La règle : ", bold=True), "un réglage plus rapide n'est accepté que s'il donne les mêmes embeddings que le calcul de référence, sur le processeur.", size=13.5, after=0, line=0.95))
essais = [
    ("Puce graphique, 32 bits", "mêmes embeddings que sur le processeur", "RETENU", VERT),
    ("16 bits, BirdNET+ 3.0.1", "plus rapide, mais embeddings déformés", "REFUSÉ", TERRA),
    ("16 bits, Perch 2.0", "embeddings proches, mais pas identiques", "REFUSÉ", TERRA),
    ("Paquets de taille variable", "scores faux sur la puce graphique", "REFUSÉ", TERRA),
]
for j, (t, d, v, coul) in enumerate(essais):
    y = 3.2 + j * 0.79
    box(s, 7.2, y, 5.23, 0.68, "FFFFFF", radius=0.08)
    text(s, 7.38, y + 0.04, 3.6, 0.3, P(t, size=14.5, bold=True, after=0), anchor="m")
    text(s, 7.38, y + 0.34, 3.6, 0.3, P(d, size=12.5, color=MUTED, after=0), anchor="m")
    chip(s, 11.1, y + 0.16, 1.15, 0.36, v, coul, size=11.5)
methode(s, 0.6, 6.58, 12.13, "comparaisons sur 24 à 940 fenêtres par essai. Limite : petits échantillons ; l'effet d'un petit écart sur le détecteur final n'a pas été mesuré.", h=0.3)
notes(s, """
Comment on calcule ces embeddings sur plus de cent mille enregistrements, avec un ordinateur portable.
À gauche, les cinq étapes.
Un : on choisit une piste par enregistrement. Chaque enregistreur a deux micros, donc deux pistes. On prend celle qui a été écoutée. Si elle est étouffée, on prend l'autre.
Deux : on adapte le son à l'encodeur. Perch et BirdNET+ attendent un son à 32 kilohertz, nos fichiers sont à 48. On convertit l'enregistrement entier, en une seule fois.
Trois : on découpe en fenêtres de trois ou cinq secondes. Chaque fenêtre recouvre la moitié de la suivante, pour ne pas couper un chant en deux.
Quatre : l'encodeur calcule un embedding par fenêtre. Le calcul se fait en pleine précision, avec des nombres sur 32 bits, quatre fenêtres à la fois. Pour Perch et BirdNET+, il tourne sur la puce graphique du portable, plus rapide que le processeur.
Cinq : on range le résultat sur disque, avec une étiquette qui dit quel encodeur et quels réglages l'ont produit. Deux stocks calculés différemment ne peuvent pas être mélangés. Sur disque, les nombres sont rangés sur 16 bits pour gagner de la place.
À droite, ce que j'ai mesuré avant de choisir. La règle est simple : un réglage plus rapide n'est accepté que s'il donne les mêmes embeddings que le calcul de référence, celui du processeur.
La puce graphique en pleine précision : mêmes embeddings, retenu. Le calcul en précision réduite, sur 16 bits, serait plus rapide. Mais pour BirdNET+ il déforme les embeddings : refusé. Pour Perch, le résultat est très proche mais pas identique : refusé aussi. Et faire varier le nombre de fenêtres calculées à la fois donnait des scores faux sur la puce graphique : on calcule donc toujours par paquets de quatre.
La limite : ces vérifications portent sur quelques dizaines à quelques centaines de fenêtres. Et je n'ai pas mesuré ce qu'un petit écart d'embedding changerait pour le détecteur final.
""")

# ======================================================================== 6.1 · qui est qui
MOD = [("BlanciNet v0.1.0", "détecteur de Biophonia", "Encodeur et données d'entraînement inconnus : nous n'avons que ses scores.", GRIS),
       ("Blancibird V0.1", "encodeur : BirdNET 2.4", "écoute par fenêtres de 3 secondes", BLEU),
       ("Blancibird V3", "encodeur : BirdNET+ 3.0.1", "écoute par fenêtres de 3 secondes", ORANGE),
       ("Blanciperch V0", "encodeur : Perch 2.0", "écoute par fenêtres de 5 secondes", VERT)]
s = content(5, "Quatre détecteurs comparés : BlanciNet et nos trois prototypes", ["blancibird_v0_1.py", "modeles/registre.yaml"])
for j, (nom, enc, d, coul) in enumerate(MOD):
    x = 0.6 + j * 3.08
    box(s, x, 1.85, 2.93, 2.55, PALER, radius=0.04)
    box(s, x, 1.85, 2.93, 0.14, coul, name=f"!!mod{j}")
    text(s, x + 0.25, 2.15, 2.5, 0.45, P(nom, size=19, bold=True, font="Cambria", after=0))
    text(s, x + 0.25, 2.62, 2.5, 0.3, P(enc, size=14, bold=True, color=TEAL if j else MUTED, after=0))
    text(s, x + 0.25, 3.0, 2.5, 0.75, P(d, size=13, color=MUTED, after=0, line=0.95))
    chip(s, x + 0.25, 3.85, 1.6, 0.36, "référence externe" if j == 0 else "prototype", "FFFFFF", color=MUTED if j == 0 else GOLD_DARK, size=11.5)
box(s, 3.68, 4.6, 9.05, 0.07, GOLD)
text(s, 3.68, 4.75, 9.05, 0.35, P("LE MÊME ENTRAÎNEMENT POUR NOS TROIS PROTOTYPES", size=11, bold=True, color=GOLD_DARK, align="c", after=0))
proto = [(fr(ENT["extraits"]), "extraits annotés par Léonard"), (fr(ENT["positives"]), f"fenêtres avec l'espèce, sur {fr(ENT['fenetres'])}"),
         (str(ENT["points"]), "points d'écoute, tous absents du test"), ("1", "tête (méthode de décision) : régression logistique")]
for j, (g, t) in enumerate(proto):
    x = 3.68 + j * 2.28
    text(s, x, 5.1, 2.2, 0.6, P(g, size=32, bold=True, color=TEAL, font="Cambria", align="c", after=0), anchor="m")
    text(s, x, 5.7, 2.2, 0.6, P(t, size=13, color=INK, align="c", after=0, line=0.95))
text(s, 0.6, 4.75, 2.9, 1.6, [P("Vérifié en partie", size=14.5, bold=True, color=MUTED, after=3), P("BV a vérifié des détections de BlanciNet. Ce que BlanciNet n'a pas signalé n'a pas pu être vérifié.", size=13, color=MUTED, after=0, line=0.95)])
methode(s, 0.6, 6.58, 12.13, "seule différence entre nos trois prototypes : l'encodeur. Tous sont jugés sur le test, qu'aucun n'a vu pendant l'entraînement. « V0 » veut dire prototype.", h=0.3)
notes(s, f"""
Dernière partie : les détecteurs. Ils sont quatre.
BlanciNet, version 0.1.0, c'est le détecteur de Biophonia. C'est notre point de comparaison extérieur. Nous ne savons ni sur quel encodeur il repose, ni avec quelles données il a été entraîné : nous n'avons que les scores qu'il donne. Benoît a vérifié une partie de ses détections. Mais ce que BlanciNet n'a pas signalé, personne n'a pu le vérifier.
Les trois autres sont les nôtres, et ce sont des prototypes. Leur nom dit sur quel encodeur ils reposent : Blancibird V0.1 sur BirdNET 2.4, Blancibird V3 sur BirdNET+ 3.0.1, Blanciperch V0 sur Perch 2.0.
Ce qui permet de les comparer : ils sont entraînés exactement de la même façon. Les mêmes {fr(ENT['extraits'])} extraits, que j'ai annotés. Cela fait {fr(ENT['fenetres'])} fenêtres, dont {fr(ENT['positives'])} avec l'espèce. Ces extraits viennent de {ENT['points']} points d'écoute, dont aucun n'est dans le test. Et la même méthode de décision, la plus simple qui existe, une régression logistique.
La seule chose qui change de l'un à l'autre, c'est donc l'encodeur. Et tous sont jugés sur le test, qu'aucun n'a vu pendant son entraînement.
""")

# ======================================================================== 6.2 · résultats
s = content(5, "Résultats : Blanciperch V0 en tête sur les fenêtres de 3 secondes", ["modeles/comparer.py", "modeles/comparaison.md"])
ordre = ["Blanciperch V0", "Blancibird V3", "BlanciNet", "Blancibird V0.1"]
COUL = {"Blanciperch V0": VERT, "Blancibird V3": ORANGE, "BlanciNet": GRIS, "Blancibird V0.1": BLEU}
NOM = {"BlanciNet": "BlanciNet v0.1.0"}


def barres(s, x0, titre, sous, valeurs, vmax, fmt, note_fn=None):
    text(s, x0, 1.85, 5.9, 0.62, [P(titre, size=16, bold=True, after=0), P(sous, size=12.5, color=MUTED, after=0)])
    box(s, x0 + 1.84, 2.6, 0.015, 4 * 0.58, SAGE)
    for j, m in enumerate(ordre):
        y = 2.62 + j * 0.58
        v = valeurs[m]
        wbar = max(3.0 * v / vmax, 0.05)
        text(s, x0, y, 1.75, 0.46, P(NOM.get(m, m), size=14, align="r", after=0), anchor="m")
        box(s, x0 + 1.85, y + 0.07, wbar, 0.32, COUL[m], radius=0.3)
        runs = [R(fmt(v), bold=True)] + ([R("   " + note_fn(v), color=MUTED, size=12)] if note_fn else [])
        text(s, x0 + 1.85 + wbar + 0.1, y, 1.9, 0.46, P(*runs, size=15, after=0), anchor="m")


barres(s, 0.6, "Précision moyenne (AP) : note de classement, de 0 à 1", f"{fr(AP3['unites'])} fenêtres de 3 secondes, dont {fr(AP3['chantees'])} avec chant ; 1 = classement parfait",
       AP3, 1.0, lambda v: fr(v, 2))
barres(s, 6.83, "Fausses alertes à RNRT, pour un rappel de 80 %", f"sur {fr(F3['unites_rnrt'])} fenêtres de RNRT, où aucun chant n'a été annoté",
       FA80, max(FA80[m] for m in ordre), lambda v: fr(v), lambda v: "soit " + pct(v / F3["unites_rnrt"]))
E30, E120 = M["extraits_30s"]["ap"][TOUT], M["enregistrements_2min"]["ap"][TOUT]
box(s, 0.6, 5.05, 12.13, 1.45, PALER, radius=0.04)
box(s, 0.6, 5.15, 0.07, 1.25, TERRA)
text(s, 0.9, 5.1, 2.1, 1.35, P("Pourquoi rester prudent", size=15.5, bold=True, color=TERRA, after=0, line=0.95), anchor="m")
limites = [
    ("Peu de chants, peu de points d'écoute", f"Les {fr(AP3['chantees'])} fenêtres avec chant viennent de {fr(AP3['points_chantes'])} points d'écoute de Mataroni. Les écarts entre détecteurs ne sont pas prouvés."),
    ("Perch écoute 5 secondes", "Les autres écoutent 3 secondes. Perch entend donc plus de son autour du chant."),
    ("Le classement change avec la durée", f"Sur 30 secondes et sur 2 minutes, Blancibird V3 passe devant ({fr(E30['Blancibird V3'], 2)} et {fr(E120['Blancibird V3'], 2)} contre {fr(E30['Blanciperch V0'], 2)} et {fr(E120['Blanciperch V0'], 2)})."),
]
for j, (t, d) in enumerate(limites):
    x = 3.1 + j * 3.22
    text(s, x, 5.1, 3.1, 1.35, [P(t, size=14, bold=True, after=2), P(d, size=12.5, color=INK, after=0, line=0.93)], anchor="m")
methode(s, 0.6, 6.58, 12.13, "fenêtres où BlanciNet a tourné ; ses scores sous 0,1, absents, sont comptés comme 0. Limite : écarts à confirmer au prochain test.", h=0.3)
notes(s, f"""
Les résultats. On compare les quatre détecteurs sur les fenêtres de trois secondes où BlanciNet a tourné : {fr(AP3['unites'])} fenêtres, dont {fr(AP3['chantees'])} avec chant.
À gauche, une note de classement, entre zéro et un. Elle s'appelle la précision moyenne. Voici ce qu'elle mesure : on demande au détecteur de classer toutes les fenêtres, de la plus probable à la moins probable. Si toutes les fenêtres avec chant arrivent en tête, la note vaut un. Blanciperch obtient {fr(AP3['Blanciperch V0'], 2)}. Blancibird V3, {fr(AP3['Blancibird V3'], 2)}. BlanciNet, {fr(AP3['BlanciNet'], 2)}. Blancibird V0.1, {fr(AP3['Blancibird V0.1'], 2)}.
À droite, une question plus concrète. On règle chaque détecteur pour qu'il trouve 80 % des chants. Combien de fausses alertes donne-t-il alors à RNRT, où aucun chant n'a été annoté ? Sur {fr(F3['unites_rnrt'])} fenêtres : {fr(FA80['Blanciperch V0'])} pour Blanciperch, contre {fr(FA80['Blancibird V0.1'])} à {fr(FA80['Blancibird V3'])} pour les trois autres.
Donc, avec les mêmes données et la même méthode de décision, changer d'encodeur change beaucoup le résultat. Et un prototype entraîné sur {fr(ENT['extraits'])} extraits fait aussi bien ou mieux que BlanciNet sur ces fenêtres.
Mais le bandeau du bas compte autant que les barres. Trois raisons de rester prudent.
Un : les {fr(AP3['chantees'])} fenêtres avec chant viennent de deux points d'écoute de Mataroni. Vous avez vu ce que vaut un effectif quand tout vient de deux points d'écoute. Les écarts entre détecteurs ne sont pas prouvés.
Deux : Perch écoute cinq secondes quand les autres en écoutent trois. Il entend plus de son autour du chant, ce qui l'avantage peut-être.
Trois : le classement change quand on juge sur une durée plus longue. Sur l'extrait de trente secondes et sur l'enregistrement de deux minutes, c'est Blancibird V3 qui passe devant.
La conclusion honnête : les deux encodeurs dont l'usage commercial est autorisé, Perch 2.0 et BirdNET+ 3.0.1, sont devant. Lequel des deux est le meilleur, ce test ne permet pas de le dire.
""")

# ======================================================================== 6.3 · suite et décisions
s = content(5, "La suite, et cinq décisions à prendre ensemble")
card(s, 0.6, 1.85, 4.3, 4.75, [
    P("Ce que je fais d'ici la prochaine réunion", size=17, bold=True, color=TEAL, after=9, line=0.95),
    puce("Tirer au sort le prochain test selon ce que nous décidons aujourd'hui, puis l'écouter", size=14.5, line=0.97),
    puce("Comparer les têtes (méthodes de décision) sur Perch 2.0 et BirdNET+ 3.0.1, avec des intervalles de confiance par point d'écoute", size=14.5, line=0.97),
    puce("En tirer la version 1 du détecteur, la première qui ne soit plus un prototype", size=14.5, line=0.97),
    puce("Relire chaque licence sur son texte d'origine", size=14.5, after=0, line=0.97),
])
decisions = [
    ("Le prochain test", "Garder le test actuel, ou en tirer un nouveau en s'aidant d'un détecteur (diapo 8) ?", "ma proposition : un nouveau test"),
    ("Gabaret et Pai", f"Écouter ces {PA['points_hors_plan']} points d'écoute pour en faire un deuxième site jamais entendu ?", "ma proposition : oui"),
    ("L'encodeur de la version 1", "Perch 2.0 ou BirdNET+ 3.0.1 ? BirdNET 2.4 interdit l'usage commercial, or l'ONF est un établissement commercial (EPIC).", "à décider après la comparaison"),
    ("AudioProtoPNet", "Usage commercial interdit, entraîné sur des oiseaux seulement, jamais lancé chez nous.", "ma proposition : l'abandonner"),
    ("Les coordonnées GPS des points d'écoute de 2026", "Qui peut me fournir les positions où les enregistreurs ont été posés ?", "ma demande"),
]
for j, (t, d, r) in enumerate(decisions):
    y = 1.85 + j * 0.96
    box(s, 5.2, y, 7.53, 0.87, PALER, radius=0.06)
    dot(s, 5.35, y + 0.18, 0.5, GOLD)
    text(s, 5.35, y + 0.18, 0.5, 0.5, P(str(j + 1), size=18, bold=True, color=DARK, font="Cambria", align="c", after=0), anchor="m")
    text(s, 6.05, y + 0.06, 4.9, 0.32, P(t, size=16, bold=True, after=0), anchor="m")
    text(s, 6.05, y + 0.39, 4.9, 0.44, P(d, size=12.5, color=MUTED, after=0, line=0.92))
    text(s, 11.05, y, 1.55, 0.87, P(r, size=12.5, bold=True, color=GOLD_DARK, align="r", after=0, line=0.95), anchor="m")
notes(s, f"""
Pour finir : ce que je fais d'ici la prochaine réunion, et ce que j'attends de vous.
De mon côté. Tirer au sort le prochain test selon ce qu'on décide aujourd'hui, et l'écouter. Comparer plusieurs méthodes de décision sur les deux encodeurs qui sont devant, avec cette fois des marges d'erreur calculées par point d'écoute. En tirer la version 1 du détecteur, la première qui ne soit plus un prototype. Et relire chaque licence sur son texte d'origine.
Cinq décisions.
Un, le prochain test : on garde le test actuel, ou on en tire un nouveau en s'aidant d'un détecteur, comme je l'ai proposé ? Je propose un nouveau test.
Deux, Gabaret et Pai : {PA['points_hors_plan']} points d'écoute jamais écoutés. Est-ce qu'on les écoute, pour en faire un deuxième site jamais entendu ? Je propose que oui.
Trois, l'encodeur de la version 1 : Perch 2.0 ou BirdNET+ 3.0.1. BirdNET 2.4 interdit l'usage commercial, et l'ONF est un établissement à caractère industriel et commercial. Je propose de l'écarter, mais c'est à vous de dire si cette clause vous gêne. Entre les deux autres, on décidera après la comparaison.
Quatre, AudioProtoPNet : usage commercial interdit, entraîné sur des oiseaux seulement, et jamais lancé chez nous. Je propose de l'abandonner.
Cinq, les coordonnées GPS des points d'écoute de 2026 : qui peut me fournir les positions où les enregistreurs ont été posés ?
Merci. Je vous écoute.
""")

SORTIE.parent.mkdir(parents=True, exist_ok=True)
prs.save(SORTIE)
print(f"{SORTIE} : {len(prs.slides)} vues, {PAGE[0] + 1} diapos")
