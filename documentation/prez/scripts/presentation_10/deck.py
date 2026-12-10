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
Sortie par défaut : `documentation/prez/presentation_10_suivi.pptx` ; ne jamais relancer par-dessus
une version que Léonard a retouchée à la main (passer une autre sortie)."""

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
SORTIE = Path(sys.argv[1]) if len(sys.argv) > 1 else PREZ / "presentation_10_suivi.pptx"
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
            run.text = t.replace("A. blanci", "A. blanci")  # jamais coupé entre deux lignes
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
s = prs.slides.add_slide(BLANK)
s.background.fill.solid()
s.background.fill.fore_color.rgb = rgb(DARK)
s.shapes.add_picture(str(FIG / "titre.png"), Inches(8.6), 0, Inches(4.733), Inches(7.5))
pastille = "STAGE ONF GUYANE · SUIVI N° 10"
w = 0.09 * len(pastille) + 0.3
box(s, 0.6, 0.55, w, 0.36, DARK2, name="!!rub")
text(s, 0.6, 0.55, w, 0.36, P(pastille, size=11, color="FFFFFF", bold=True, align="c", after=0), anchor="m", name="!!rubt")
text(s, 0.6, 1.2, 7.7, 1.9, [
    P("Détection acoustique d'", R("Anomaloglossus blanci", italic=True), size=34, color="FFFFFF", bold=True, font="Cambria", after=8, line=0.95),
    P("La méthode jugée sur pièces : ce que l'annotation dit du plan, ce que valent les encodeurs, premiers modèles", size=20, color=SAGE, after=0, line=1.0),
])
text(s, 0.6, 3.35, 7.7, 0.4, P("Léonard Laplace-Palette · 11 décembre 2026", size=16, color=GOLD, bold=True, after=0))
for j, nom in enumerate(PARTIES):
    x, y = 0.6 + (j % 2) * 3.85, 4.15 + (j // 2) * 0.8
    box(s, x, y, 3.7, 0.66, DARK2, radius=0.12)
    text(s, x + 0.22, y, 0.45, 0.66, P(str(j + 1), size=24, color=GOLD, bold=True, font="Cambria", after=0), anchor="m")
    text(s, x + 0.72, y, 2.9, 0.66, P(nom, size=17, color="FFFFFF", after=0), anchor="m")
morph(s)
notes(s, """
Bonjour. Aujourd'hui, six parties, de la plus courte à la plus longue.
Un point rapide sur le contrôle qualité. Puis le sujet qui me tient le plus à cœur : pourquoi ce plan d'échantillonnage plutôt qu'un autre, et ce que l'annotation, maintenant terminée, dit de ce plan, y compris ce que j'avais supposé et qui était faux.
Ensuite les encodeurs : ce qu'ils sont, ce qu'ils connaissent, sous quelle licence. Comment on les fait tourner. Et pour finir les premiers modèles, comparés à BlanciNet.
N'hésitez pas à m'interrompre.
""")

# ======================================================================== 1 · contrôle qualité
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
text(s, x, 3.95, W3 - 0.6, 1.9, [
    puce("8 lieux de réglage (Cayenne, Rémire, Matoury…) au lieu des lieux de pose", size=14.5),
    puce("longitudes des enregistreurs 2MA écrites sans signe moins", size=14.5),
    puce("7 points de 2023 seulement ont une position propre", size=14.5),
])
chip(s, x, 6.05, W3 - 0.6, 0.45, "Demande : les coordonnées de pose", GOLD, color=DARK, size=14)
# son étouffé : schéma de la somme cumulée (un sac typique ajoute 1,16 par enregistrement)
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
text(s, x, 4.55, W3 - 0.6, 1.6, [
    puce("écarts au seuil 0,05 cumulés, micro par micro (carte de Page, 1954)", size=14.5),
    puce(f"{CU['etouffes_oreille'][0]} des {CU['etouffes_oreille'][1]} étouffés notés à l'oreille retenus ; {CU['tirage_bons'][0]} faux sur {CU['tirage_bons'][1]} bons", size=14.5),
    puce(f"{CU['micros_sans_episode']} micros sans épisode : {CU['micros_sans_episode_retenus']} alarme", size=14.5),
])
text(s, x, 6.12, W3 - 0.6, 0.5, P("Limite : les cas écoutés viennent presque tous de CDR, décembre 2025.", size=12.5, color=MUTED, after=0, line=0.95))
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
Un, le GPS. J'espérais vérifier le site de chaque micro avec la position écrite dans l'en-tête des fichiers. Ça ne marche pas : pour les 156 points de 2026, la position enregistrée est celle de l'endroit où l'enregistreur a été réglé, huit lieux autour de Cayenne, Rémire, Matoury, pas celle de la pose. Et les enregistreurs 2MA écrivent la longitude sans signe moins. Seuls 7 points de 2023 ont une position propre. Donc j'ai besoin des coordonnées de pose du terrain : c'est une demande.
Deux, le son étouffé, le micro resté dans son sac. L'ancienne règle demandait quatre enregistrements de suite sous le seuil, ce qui suppose une indépendance qui n'existe pas. La nouvelle additionne, micro par micro, l'écart de chaque enregistrement au seuil : c'est une carte de somme cumulée, celle de Page, 1954. Un enregistrement dans un sac ajoute à peu près 1,16 ; l'alarme sonne à {CU['h']}, donc au quatrième, et un enregistrement isolé ne peut jamais la déclencher. Sur quoi c'est réglé : {CU['etouffes_oreille'][1]} enregistrements que j'avais notés étouffés à l'oreille, dont {CU['etouffes_oreille'][0]} sont retenus ; aucun des {CU['tirage_bons'][1]} bons du tirage au hasard n'est retenu, et aucune alarme sur les {CU['micros_sans_episode']} micros sans épisode connu. La limite, je la dis : presque tous les cas écoutés viennent de CDR en décembre 2025.
Trois, les données. Le disque arrivé le 23 novembre ajoute {fr(ajout)} enregistrements : Gabaret, Pai et le relevé 7 de Mataroni. La base en compte {fr(B['recordings'])}, dont {fr(B['excluded'])} écartés. Gabaret et Pai sont hors du plan de tirage : personne ne les a écoutés. J'y reviens à la fin.
""")

# ======================================================================== 2.1 · deux questions
s = content(1, "Un plan d'échantillonnage doit répondre à deux questions à la fois", ["plan.py : draw_partition()", "plan.py : evaluation_set()"])
questions = [
    ("Le détecteur marche-t-il sur un point qu'il n'a jamais entendu ?", "Ce que ça exige",
     "Aucun point d'écoute des deux côtés : on coupe entre les points, jamais dedans (train/test split groupé)."),
    ("Quelle part des enregistrements contient l'espèce ?", "Ce que ça exige",
     "Une probabilité d'être tiré, π, connue pour chaque enregistrement : chacun pèse 1/π dans l'estimation."),
]
for j, (q, e, r) in enumerate(questions):
    x = 0.6 + j * 6.17
    box(s, x, 1.85, 5.96, 2.75, PALER, radius=0.04)
    box(s, x, 1.95, 0.07, 2.55, GOLD)
    text(s, x + 0.35, 1.95, 0.8, 1.0, P(str(j + 1), size=54, bold=True, color=GOLD, font="Cambria", after=0), anchor="m")
    text(s, x + 1.1, 2.0, 4.6, 1.0, P(q, size=22, bold=True, font="Cambria", after=0, line=0.95), anchor="m")
    text(s, x + 0.35, 3.15, 5.3, 0.3, P(e.upper(), size=11, bold=True, color=TEAL, after=0))
    text(s, x + 0.35, 3.45, 5.3, 1.05, P(r, size=17, after=0, line=1.0))
text(s, 0.6, 4.85, 12.13, 0.3, P("TROIS CRITÈRES POUR JUGER UNE MÉTHODE", size=11, bold=True, color=TEAL, after=0))
criteres = ["Répond-elle aux deux questions ?", "Combien d'heures d'écoute ?", "Que casse-t-elle ?"]
for j, c in enumerate(criteres):
    chip(s, 0.6 + j * 4.1, 5.2, 3.93, 0.55, c, DARK2, size=16)
text(s, 0.6, 6.0, 12.13, 0.7, P(R("Déjà écartée le 2 décembre : ", bold=True), "couper au hasard entre les fenêtres. Le même point se retrouve des deux côtés, le modèle reconnaît le micro et le fond sonore, et le score est optimiste (data leakage).", size=15, color=MUTED, after=0, line=1.0))
notes(s, """
Le sujet important de la journée : pourquoi ce plan d'échantillonnage et pas un autre.
Un plan, ici, doit répondre à deux questions en même temps, et c'est ça qui le contraint.
Première question : est-ce que le détecteur marche sur un point d'écoute qu'il n'a jamais entendu ? C'est la question de l'ONF : demain on pose un micro ailleurs. Pour y répondre, il faut qu'aucun point ne soit à la fois dans l'entraînement et dans le test. On coupe entre les points, jamais à l'intérieur.
Deuxième question : quelle part des enregistrements contient l'espèce ? C'est la prévalence, et c'est elle qui dit combien de fausses alarmes on aura par vrai chant. Pour l'estimer sans biais, il faut connaître, pour chaque enregistrement écouté, la probabilité qu'il avait d'être tiré. On l'appelle pi, et chaque enregistrement pèse un sur pi.
Je vais juger chaque méthode sur trois critères : répond-elle aux deux questions, combien d'heures d'écoute elle coûte, et qu'est-ce qu'elle casse.
Une méthode est déjà écartée depuis la dernière fois : couper au hasard entre les fenêtres. Le même point se retrouve des deux côtés et le score est optimiste.
""")

# ======================================================================== 2.2 · quatre alternatives
ALT = [
    ("A", "Aléatoire simple", "On tire des enregistrements au hasard dans tout le corpus.",
     f"≈ {fr(round(K['aleatoire_simple_pour_60'], -2))}", f"enregistrements pour 60 positifs : ≈ {fr(heures_simple)} h d'écoute",
     "Sans biais, mais hors de portée à 1,8 % de prévalence ; et rien sur un point jamais vu."),
    ("B", "Un site entier en test", "On entraîne sur tout, sauf Mataroni, qui sert de test.",
     "1 grappe", f"un site = un seul tirage ; {PA['points_mataroni']} des {PA['points']} points perdus pour l'entraînement",
     "Aucune variance, donc aucun intervalle ; le site est confondu avec sa saison et ses micros."),
    ("C", "Couper entre 2023 et 2026", "2023 pour entraîner, 2026 pour tester.",
     "3 stations", "en 2023 : année, sites et matériel changent ensemble",
     "Si le score chute, impossible de dire pourquoi ; trois grappes ne font pas un intervalle."),
    ("D", "Écoute guidée par un détecteur", "On n'écoute que ce qu'un modèle signale.",
     f"{fr(M['fenetres_3s']['ap'][TOUT]['Blancibird V0.1'], 2)} → {fr(M['fenetres_3s']['ap'][TOUT]['Blancibird V0.2'], 2)}", "AP en ajoutant 396 vérifications de BV à l'entraînement",
     "Jamais un chant raté dans les données (biais de vérification) ; prévalence inestimable."),
]
s = content(1, "Quatre autres méthodes, et ce que chacune casse", ["inventaire.py : weighted_prevalence()"])
for j, (lettre, nom, quoi, gros, legende, casse) in enumerate(ALT):
    x, y = 0.6 + (j % 2) * 6.17, 1.8 + (j // 2) * 2.5
    box(s, x, y, 5.96, 2.36, PALER, radius=0.04, name=f"!!alt{j}")
    dot(s, x + 0.25, y + 0.22, 0.5, DARK2, name=f"!!altc{j}")
    text(s, x + 0.25, y + 0.22, 0.5, 0.5, P(lettre, size=18, bold=True, color=GOLD, font="Cambria", align="c", after=0), anchor="m", name=f"!!altl{j}")
    text(s, x + 0.9, y + 0.2, 4.9, 0.55, P(nom, size=19, bold=True, font="Cambria", after=0), anchor="m", name=f"!!altt{j}")
    text(s, x + 0.25, y + 0.85, 3.3, 0.55, P(quoi, size=14.5, color=MUTED, after=0, line=0.95))
    text(s, x + 0.25, y + 1.42, 3.3, 0.85, P(R("Ce qu'elle casse  ", bold=True, color=TERRA, size=12), casse, size=14.5, after=0, line=0.95))
    box(s, x + 3.75, y + 0.85, 2.0, 1.36, "FFFFFF", radius=0.06)
    text(s, x + 3.85, y + 0.88, 1.8, 0.55, P(gros, size=20, bold=True, color=TERRA, font="Cambria", align="c", after=0), anchor="m")
    text(s, x + 3.85, y + 1.43, 1.8, 0.75, P(legende, size=11.5, color=MUTED, align="c", after=0, line=0.92), anchor="t")
notes(s, f"""
Quatre autres méthodes que j'aurais pu prendre, et pour chacune ce qu'elle casse.
A, l'aléatoire simple : on tire des enregistrements au hasard dans tout le corpus. C'est la méthode sans reproche, sans aucun biais. Le problème, c'est la rareté : avec une prévalence de 1,8 %, il faudrait écouter environ {fr(round(K['aleatoire_simple_pour_60'], -2))} enregistrements pour avoir 60 positifs, soit {fr(heures_simple)} heures d'écoute. Et ça ne dit rien d'un point jamais vu.
B, un site entier en test. C'est l'idée « on entraîne sur tout sauf Mataroni ». Statistiquement, un site, c'est un seul tirage, une seule grappe : avec une grappe on n'a pas de variance, donc pas d'intervalle de confiance. Le site est confondu avec sa saison et ses micros. Et Mataroni, c'est {PA['points_mataroni']} des {PA['points']} points : on se priverait de presque la moitié de l'entraînement.
C, couper dans le temps : 2023 pour entraîner, 2026 pour tester. Entre les deux, tout change en même temps : l'année, les sites, le matériel. Si le score chute, on ne sait pas pourquoi. Et 2023, c'est trois stations.
D, l'écoute guidée par un détecteur : on n'écoute que ce qu'un modèle signale. C'est le plus économe en heures, mais on n'entend jamais un chant que le modèle a raté. C'est le biais de vérification. Et nous avons la preuve chez nous : les vérifications de Benoît sur les détections de BlanciNet, 396 fenêtres ajoutées à l'entraînement, n'ont pas amélioré le modèle. L'AP passe de 0,66 à 0,65.
""")

# ======================================================================== 2.3 · le plan retenu
s = content(1, "Le plan retenu : couper entre les points, tirer par strates", ["plan.py : evaluation_set()", "partition_v1.csv"])
for j, (lettre, nom, *_r) in enumerate(ALT):
    x = 0.6 + j * 3.06
    box(s, x, 1.78, 2.95, 0.5, PALER, radius=0.3, name=f"!!alt{j}")
    dot(s, x + 0.09, 1.86, 0.34, DARK2, name=f"!!altc{j}")
    text(s, x + 0.09, 1.86, 0.34, 0.34, P(lettre, size=12, bold=True, color=GOLD, font="Cambria", align="c", after=0), anchor="m", name=f"!!altl{j}")
    text(s, x + 0.5, 1.78, 2.4, 0.5, P(nom, size=12, bold=True, color=MUTED, font="Cambria", after=0, line=0.9), anchor="m", name=f"!!altt{j}")
etapes = [
    ("Les points sont répartis une fois pour toutes", f"{PA['points']} points, chacun d'un seul côté ; la répartition est versionnée."),
    ("Dans chaque strate, un tirage au hasard", f"Strate = niveau × site × tranche horaire. {n_test} enregistrements de test, écoutés en entier."),
    ("Chaque enregistrement pèse 1/π", "π est exacte par construction : la prévalence s'estime sans biais (Horvitz et Thompson, 1952)."),
]
for j, (t, d) in enumerate(etapes):
    y = (2.5, 4.1, 5.3)[j]
    dot(s, 0.6, y + 0.05, 0.62, GOLD)
    text(s, 0.6, y + 0.05, 0.62, 0.62, P(str(j + 1), size=24, bold=True, color=DARK, font="Cambria", align="c", after=0), anchor="m")
    text(s, 1.42, y, 6.5, 0.4, P(t, size=19, bold=True, after=0))
    text(s, 1.42, y + 0.4, 6.5, 0.5, P(d, size=14.5, color=MUTED, after=0, line=0.95))
# étape 1 : la partition en barre empilée
niveaux = [("entrainement", "entraînement", TEAL), ("niveau1", "niveau 1", GOLD), ("niveau2", "niveau 2 · RNRT", ORANGE), ("niveau3", "niveau 3 · 2023", BLEU)]
bx, bw_tot = 1.42, 6.4
for cle, _nom, coul in niveaux:
    n = PA["par_niveau"][cle]
    wseg = bw_tot * n / PA["points"]
    box(s, bx, 3.4, max(wseg - 0.03, 0.05), 0.2, coul, radius=0.3)
    bx += wseg
legende = []
for cle, nom, coul in niveaux:
    legende += [R("■ ", color=coul, size=11), R(f"{nom} · {PA['par_niveau'][cle]}    ", color=MUTED)]
text(s, 1.42, 3.64, 6.5, 0.25, P(*legende, size=11.5, after=0))
card(s, 8.3, 2.5, 4.43, 2.6, [
    P("Ce qu'il reprend à chacune", size=18, bold=True, color=TEAL, after=8),
    P(R("A  ", bold=True, color=GOLD_DARK), "le hasard, mais strate par strate", size=15, after=6),
    P(R("B  ", bold=True, color=GOLD_DARK), "un site jamais vu : RNRT entier, le niveau 2", size=15, after=6, line=0.95),
    P(R("C  ", bold=True, color=GOLD_DARK), "une autre année : les stations de 2023, le niveau 3", size=15, after=6, line=0.95),
    P(R("D  ", bold=True, color=GOLD_DARK), "rien : aucun score n'entre dans le tirage", size=15, after=0, line=0.95),
])
methode(s, 8.3, 5.3, 4.43, "sondage stratifié à deux degrés (Cochran, 1977) ; validation par blocs pour des données emboîtées (Roberts et al., 2017). Tiré le 7 octobre, graine fixée, avant toute écoute. Limite : le partage égal entre niveaux est un choix, aucun texte ne le fixait.", h=1.2)
notes(s, f"""
Le plan retenu prend ce que chaque alternative a de bon.
Regardez les quatre méthodes se ranger en haut : je garde quelque chose de trois d'entre elles.
Étape un : les {PA['points']} points d'écoute sont répartis une fois pour toutes, chacun d'un seul côté : {PA['par_niveau']['entrainement']} à l'entraînement, {PA['par_niveau']['niveau1']} au niveau 1 du test, qui sont des points nouveaux sur des sites connus ; les {PA['par_niveau']['niveau2']} points de RNRT forment le niveau 2, un site jamais vu ; et {PA['par_niveau']['niveau3']} stations de 2023 forment le niveau 3, une autre année.
Étape deux : dans chaque strate, c'est-à-dire un niveau, un site, une tranche horaire, on tire au hasard. {n_test} enregistrements de test, écoutés en entier.
Étape trois : la probabilité d'inclusion est exacte par construction, donc chaque enregistrement pèse un sur pi, et la prévalence s'estime sans biais. C'est l'estimateur de Horvitz et Thompson.
À droite, ce que le plan reprend : de A, le hasard, mais strate par strate, ce qui coûte beaucoup moins d'heures. De B, le site jamais vu, mais avec RNRT et sans sacrifier Mataroni. De C, l'autre année. Et de D, rien : aucun score de modèle n'entre dans le tirage.
Côté méthode : c'est un sondage stratifié à deux degrés, au sens de Cochran, et une validation par blocs comme le recommandent Roberts et ses coauteurs pour des données emboîtées. Tout a été tiré le 7 octobre, graine fixée, avant la première écoute. La limite, que je signale : le partage égal entre les trois niveaux est un choix de ma part.
Voilà pour la théorie. Maintenant, ce que l'annotation en dit.
""")

# ======================================================================== 3.1 · hypothèses (deux vues)
HYP = [
    ("Le test contiendra une soixantaine de positifs", "l'effectif visé pour mesurer un rappel",
     f"{pos_test} positifs", f"sur {n_test} enregistrements écoutés en entier", "FAUX"),
    ("À RNRT, l'espèce chante", "présence connue sur le terrain : tout le site mis en test",
     f"{N2['pos']} sur {N2['n']}", f"dans {N2['points']} points : le niveau 2 ne mesure que des fausses alarmes", "FAUX"),
    ("Les pics du matin et du soir valent double", "strates des pics tirées deux fois plus",
     f"pic du soir : {TR['2026/pic_soir']['pos']} sur {TR['2026/pic_soir']['n']}",
     f"test 2026 : aube {pct(TR['2026/aube']['ponderee'])}, pic du matin {pct(TR['2026/pic_matin']['ponderee'])}, soir {TR['2026/soir']['pos']} sur {TR['2026/soir']['n']}", "À MOITIÉ"),
    ("Deux enregistrements d'un tirage sont indépendants", "intervalles calculés enregistrement par enregistrement",
     f"{I1['pos']} positifs, {I1['grappes_pos']} points", f"au niveau 1, sur {I1['grappes']} points : corrélation intra-point {fr(I1['icc'], 2)}", "FAUX"),
]
s = content(2, "Quatre hypothèses posées en octobre, avant la première écoute", ["plan.py : training_lot()", "plan.py : evaluation_set()"])
for j, (h, base, *_r) in enumerate(HYP):
    x, y = 0.6 + (j % 2) * 6.17, 1.85 + (j // 2) * 2.45
    box(s, x, y, 5.96, 2.25, PALER, radius=0.04, name=f"!!hyp{j}")
    box(s, x, y + 0.1, 0.07, 2.05, GOLD, name=f"!!hypb{j}")
    text(s, x + 0.35, y + 0.2, 0.7, 0.8, P(str(j + 1), size=40, bold=True, color=GOLD, font="Cambria", after=0), anchor="m", name=f"!!hypn{j}")
    text(s, x + 1.05, y + 0.2, 4.7, 1.2, P(h, size=19, bold=True, font="Cambria", after=0, line=0.95), anchor="m", name=f"!!hypt{j}")
    text(s, x + 1.05, y + 1.45, 4.7, 0.6, P(base, size=14.5, color=MUTED, after=0, line=0.95), name=f"!!hyps{j}")
notes(s, """
Avant d'écouter quoi que ce soit, en octobre, j'ai posé quatre hypothèses. Elles ont décidé de ce que j'ai tiré, donc de ce que j'ai écouté.
Un : le test contiendrait une soixantaine de positifs, de quoi mesurer un rappel.
Deux : à RNRT, l'espèce chante. On la connaît sur le terrain, donc j'ai mis tout le site en test, comme site jamais vu.
Trois : les pics d'activité du matin et du soir valent double. J'ai tiré deux fois plus dans ces tranches horaires.
Quatre, celle que je n'avais même pas formulée : deux enregistrements d'un même tirage sont indépendants. Tous mes intervalles de confiance le supposaient.
Voyons ce que l'écoute a répondu.
""")

s = content(2, "À l'écoute, aucune des quatre ne tient telle quelle", ["inventaire.py : weighted_prevalence()", "inventaire.py : intra_cluster_correlation()"], page=False)
for j, (h, _base, gros, detail, verdict) in enumerate(HYP):
    y = 1.85 + j * 1.2
    box(s, 0.6, y, 4.55, 1.05, PALER, radius=0.04, name=f"!!hyp{j}")
    box(s, 0.6, y + 0.1, 0.07, 0.85, GOLD, name=f"!!hypb{j}")
    text(s, 0.82, y + 0.12, 0.45, 0.8, P(str(j + 1), size=26, bold=True, color=GOLD, font="Cambria", after=0), anchor="m", name=f"!!hypn{j}")
    text(s, 1.3, y + 0.08, 3.75, 0.9, P(h, size=15.5, bold=True, font="Cambria", after=0, line=0.92), anchor="m", name=f"!!hypt{j}")
    faux = verdict == "FAUX"
    chip(s, 5.32, y + 0.33, 1.28, 0.4, verdict, TERRA if faux else GOLD, color="FFFFFF" if faux else DARK, size=12)
    box(s, 6.77, y, 5.96, 1.05, "FFFFFF", radius=0.04, line=PALE)
    text(s, 7.0, y + 0.08, 5.6, 0.45, P(gros, size=21, bold=True, color=TERRA if faux else GOLD_DARK, font="Cambria", after=0), anchor="m")
    text(s, 7.0, y + 0.53, 5.6, 0.47, P(detail, size=13.5, color=INK, after=0, line=0.92))
methode(s, 0.6, 6.62, 12.13, f"test v1, {n_test} enregistrements, prévalences pondérées par 1/π. Limite : 24 à 46 enregistrements par tranche, écarts entre tranches non démontrés.", h=0.32)
notes(s, f"""
Les hypothèses se rangent à gauche ; à droite, ce que l'écoute a répondu.
Un : {pos_test} positifs au test, pas soixante. Ce n'est pas un tirage raté, c'est l'espèce qui est rare.
Deux : à RNRT, zéro positif sur {N2['n']} enregistrements, dans {N2['points']} points. Ça ne prouve pas que l'espèce est absente du site, mais ça veut dire que le niveau 2 ne peut mesurer aucun rappel : seulement des fausses alarmes.
Trois : les pics. Sur le test de 2026, la prévalence pondérée est de {pct(TR['2026/aube']['ponderee'])} à l'aube et de {pct(TR['2026/pic_matin']['ponderee'])} au pic du matin, donc pareil ; et au pic du soir, zéro sur {TR['2026/pic_soir']['n']}. Doubler le pic du soir n'était pas justifié. Je dis « à moitié » et pas « faux », parce qu'avec 24 à 46 enregistrements par tranche, je ne peux pas démontrer un écart entre tranches.
Quatre : l'indépendance. Au niveau 1, les trois positifs sont dans deux points, sur {I1['grappes']}. C'est la diapo suivante.
""")

# ======================================================================== 3.2 · indépendance (deux vues)
points = K["niveau1_points"]
n84 = sum(p["n"] for p in points)
n_eff = int(round(I1["n_efficace"]))
CX, CY, CW, CH = 0.6, 1.85, 1.2, 1.17  # grille 6 × 4 des points


def panneau_independance(s, lignes):
    box(s, 8.2, 1.85, 4.53, 4.68, PALER, radius=0.04)
    text(s, 8.5, 2.05, 3.95, 4.3, lignes)


s = content(2, f"Niveau 1 du test : {n84} enregistrements, mais {I1['grappes']} points seulement", ["inventaire.py : intra_cluster_correlation()"])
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
    P("enregistrements écoutés en entier", size=16, after=12),
    P(f"{I1['grappes']}", size=44, bold=True, color=TEAL, font="Cambria", after=0),
    P("points d'écoute : une case par point", size=16, after=12),
    P(R("●  ", color=GOLD, size=18), R(f"{I1['pos']} avec A. blanci", bold=True), f", tous dans {I1['grappes_pos']} points de Mataroni", size=16, after=6, line=0.95),
    P(R("●  ", color=SAGE, size=18), "sans A. blanci", size=16, after=0),
])
notes(s, f"""
Voici le niveau 1 du test, dessiné tel qu'il est. Chaque rond est un enregistrement de deux minutes que j'ai écouté en entier : il y en a {n84}. Chaque case est un point d'écoute : il y en a {I1['grappes']}.
En or, les enregistrements où l'on entend A. blanci : {I1['pos']}. Ils sont tous dans deux points de Mataroni, en haut à gauche.
Autrement dit : dans un point, soit l'espèce est là et on l'entend souvent, soit elle n'y est pas et on ne l'entend jamais. Les enregistrements d'un même point se ressemblent. Ils ne sont pas indépendants.
Combien est-ce que ça coûte ?
""")

s = content(2, f"…qui ne valent que {n_eff} enregistrements indépendants", ["inventaire.py : intra_cluster_correlation()"], page=False, ms=1600)
for i in range(n84):
    slot = i * n_eff // n84
    dot(s, CX + (slot % 6) * CW + 0.31, CY + (slot // 6) * CH + 0.3, 0.5, TEAL, name=f"!!e{i}")
panneau_independance(s, [
    P(fr(I1["icc"], 2), size=36, bold=True, color=TERRA, font="Cambria", after=0),
    P("corrélation intra-point (0 : indépendants ; 1 : tout ou rien)", size=14.5, after=9, line=0.95),
    P(fr(I1["effet_plan"], 1), size=36, bold=True, color=TERRA, font="Cambria", after=0),
    P("effet de plan : la variance est multipliée par ce facteur", size=14.5, after=9, line=0.95),
    P(str(n_eff), size=36, bold=True, color=TEAL, font="Cambria", after=0),
    P(f"effectif efficace, pour {n84} enregistrements écoutés", size=14.5, after=9, line=0.95),
    P(R("Lot 1 : ", bold=True), f"{LOT['lot1']['grappes_pos']} points sur {LOT['lot1']['grappes']} portent un positif, corrélation {fr(LOT['lot1']['icc'], 2)} ; {LOT['lot1']['n']} extraits en valent {fr(LOT['lot1']['n_efficace'])}.", size=14.5, color=MUTED, after=0, line=0.95),
])
methode(s, 0.6, 6.56, 12.13, "analyse de variance à un facteur (Ridout et al., 1999), effet de plan de Kish (1965). Limite : 3 positifs, un ordre de grandeur sans intervalle.", h=0.32)
notes(s, f"""
Les {n84} enregistrements se regroupent : ils ne portent pas plus d'information que {n_eff} enregistrements indépendants.
Trois nombres. La corrélation intra-point : {fr(I1['icc'], 2)}. Zéro voudrait dire indépendants, un voudrait dire tout ou rien par point ; on est près du tout ou rien. L'effet de plan, celui de Kish : {fr(I1['effet_plan'], 1)}. La variance de mes estimations est multipliée par ce facteur, donc mes intervalles calculés enregistrement par enregistrement étaient trop étroits. Et l'effectif efficace : {n_eff}.
C'est pareil à l'entraînement, en moins fort : au lot 1, {LOT['lot1']['grappes_pos']} points sur {LOT['lot1']['grappes']} portent un positif, la corrélation est de {fr(LOT['lot1']['icc'], 2)}, et {LOT['lot1']['n']} extraits en valent {fr(LOT['lot1']['n_efficace'])}.
La méthode : une analyse de variance à un facteur, le point, avec l'estimateur de Ridout pour une variable oui-non. Et la limite, importante : avec trois positifs, {fr(I1['icc'], 2)} est un ordre de grandeur, je ne donne pas d'intervalle.
La conséquence pratique : désormais tous les intervalles se calculent en retirant des points entiers, pas des enregistrements.
""")

# ======================================================================== 3.3 · prévalence et métriques
s = content(2, "La prévalence change d'un site à l'autre, les métriques la suivent", ["inventaire.py : weighted_prevalence()"])
text(s, 0.6, 1.85, 6.6, 0.55, [
    P("Part des extraits d'entraînement avec A. blanci, par site", size=16, bold=True, after=0),
    P("lots 1 et 2, comptes bruts (quotas par point, pas de poids)", size=12.5, color=MUTED, after=0)])
NOMS = {"Molokoi": "Molokoï", "Tresor": "Trésor", "PatawaEst": "Patawa Est", "PatawaOuest": "Patawa Ouest"}
rows = sorted(SITES_LOTS.values(), key=lambda r: -r["pos"] / r["extraits"])
vmax = max(r["pos"] / r["extraits"] for r in rows)
for j, r in enumerate(rows):
    y = 2.6 + j * 0.47
    part = r["pos"] / r["extraits"]
    coul = BLEU if r["site"] in ("Kaw", "Molokoi", "Tresor") else ORANGE
    text(s, 0.6, y, 1.45, 0.36, P(NOMS.get(r["site"], r["site"]), size=14, align="r", after=0), anchor="m")
    box(s, 2.2, y + 0.04, max(3.3 * part / vmax, 0.04), 0.28, coul, radius=0.3)
    text(s, 2.2 + max(3.3 * part / vmax, 0.04) + 0.1, y, 1.9, 0.36, P(R(pct(part, 0), bold=True), R(f"   {r['pos']} sur {r['extraits']}", color=MUTED, size=12), size=14, after=0), anchor="m")
box(s, 2.19, 2.55, 0.015, 7 * 0.47, SAGE)
text(s, 2.2, 5.92, 5.0, 0.25, P(R("■ ", color=BLEU), R("stations de 2023     ", color=MUTED), R("■ ", color=ORANGE), R("sites de 2026", color=MUTED), size=12, after=0))
text(s, 0.6, 6.25, 6.7, 0.5, P(R("Même site, autres points : ", bold=True), f"Mataroni, {pct(SITES_LOTS['Mataroni']['pos'] / SITES_LOTS['Mataroni']['extraits'], 0)} dans ses points d'entraînement, {TEST_SITE['Mataroni']['pos']} enregistrements sur {TEST_SITE['Mataroni']['n']} dans ses points de test.", size=13.5, color=INK, after=0, line=0.95))
cartes = [
    ("Au test, par niveau", f"{pct(N1['ponderee'])} au niveau 1, {pct(PREV['niveau3']['ponderee'], 0)} au niveau 3 : seize fois plus."),
    ("L'AP ne se compare pas entre niveaux", "À classement égal, elle monte avec la prévalence : on la lit niveau par niveau."),
    ("Des intervalles par points entiers", f"Tirage avec remise des points : niveau 1, {pct(N1['ponderee'])} [{fr(100 * N1['ic_points'][0], 0)} ; {fr(100 * N1['ic_points'][1], 1)}] au lieu de [{fr(100 * N1['ic_enregistrements'][0], 0)} ; {fr(100 * N1['ic_enregistrements'][1], 1)}]."),
    ("Un rappel presque aveugle au niveau 1", f"{N1['pos']} positifs : même 3 trouvés sur 3 laissent le rappel entre {fr(wilson_bas, 2)} et 1 (Wilson)."),
]
for j, (t, d) in enumerate(cartes):
    y = 1.85 + j * 1.22
    card(s, 7.6, y, 5.13, 1.1, [P(t, size=16, bold=True, color=TEAL, after=3), P(d, size=14, after=0, line=0.95)], pad=0.28)
notes(s, f"""
Deuxième enseignement : la prévalence n'est pas la même partout.
À gauche, la part des extraits d'entraînement où l'on entend A. blanci, site par site. Ce sont des comptes bruts, sans poids, parce que les lots d'entraînement sont tirés par quotas. Les trois stations de 2023, en bleu : de 20 à 40 %. Les sites de 2026, en orange : 14 % à Mataroni, moins de 5 % ailleurs, zéro à Patawa Ouest.
Et à l'intérieur d'un même site, ça dépend encore des points : à Mataroni, 14 % dans les points tombés à l'entraînement, et seulement {TEST_SITE['Mataroni']['pos']} enregistrements sur {TEST_SITE['Mataroni']['n']} dans les points tombés au test. Même site, autres points.
Au test, avec les poids : {pct(N1['ponderee'])} au niveau 1, {pct(PREV['niveau3']['ponderee'], 0)} au niveau 3.
Ce que ça change pour les métriques. Un, la précision moyenne, l'AP, dépend de la prévalence : à classement égal, elle est plus haute là où l'espèce est fréquente. Donc on ne compare jamais l'AP d'un niveau à celle d'un autre. Deux, les intervalles se calculent en retirant des points entiers avec remise : pour le niveau 1, on passe de zéro à 4,3 % à zéro à 5,3 %. Trois, avec trois positifs au niveau 1, même un modèle qui les trouve tous les trois a un rappel compris entre {fr(wilson_bas, 2)} et 1. Le niveau 1 est presque aveugle sur le rappel.
""")

# ======================================================================== 3.4 · ce que j'aurais dû faire, test v2
s = content(2, "Ce que j'aurais dû faire avant, et ce que je propose pour le test v2", ["plan.py : evaluation_set()"])
card(s, 0.6, 1.85, 5.2, 4.6, [
    P("Ce que j'aurais dû faire en octobre", size=19, bold=True, color=TERRA, after=10),
    puce(R("Un pilote : ", bold=True), "une centaine d'enregistrements tirés au hasard, écoutés avant de fixer l'allocation", color=TERRA, size=15.5, line=0.97),
    puce("J'aurais su que la prévalence est proche de 2 %, et que les positifs se groupent par point", color=TERRA, size=15.5, line=0.97),
    puce("Je n'aurais ni doublé le pic du soir, ni compté sur RNRT pour mesurer un rappel", color=TERRA, size=15.5, line=0.97),
    puce("L'allocation aurait suivi la variance de chaque strate (Neyman), pas une intuition", color=TERRA, size=15.5, after=0, line=0.97),
], bar=TERRA)
box(s, 6.1, 1.85, 6.63, 4.6, PALER, radius=0.04)
text(s, 6.4, 2.0, 6.0, 0.4, P("Proposition : un test v2 tiré en deux phases", size=19, bold=True, color=TEAL, after=0))
phases = [("1", "Un score pour tout le corpus", "celui de Blanciperch V0, sur les points de test"),
          ("2", "Trois strates : score bas, moyen, haut", "on tire au hasard dans chacune, davantage en haut"),
          ("3", "Chaque enregistrement pèse 1/π", "π connue : estimations sans biais, plus de positifs par heure")]
for j, (n, t, d) in enumerate(phases):
    y = 2.55 + j * 0.95
    dot(s, 6.4, y + 0.04, 0.5, GOLD)
    text(s, 6.4, y + 0.04, 0.5, 0.5, P(n, size=18, bold=True, color=DARK, font="Cambria", align="c", after=0), anchor="m")
    text(s, 7.1, y, 5.4, 0.35, P(t, size=16.5, bold=True, after=0))
    text(s, 7.1, y + 0.36, 5.4, 0.4, P(d, size=14, color=MUTED, after=0))
text(s, 6.4, 5.4, 6.0, 0.95, [
    P(R("Ce n'est pas l'écoute guidée : ", bold=True), "on écoute aussi les scores bas, et π reste connue.", size=14, after=4, line=0.95),
    P(R(f"Gabaret et Pai ({PA['points_hors_plan']} points) : ", bold=True), "un nouveau niveau « site jamais vu », à côté de RNRT.", size=14, after=0, line=0.95)])
methode(s, 0.6, 6.56, 12.13, "sondage à deux phases pour la stratification (Neyman, 1938). Limite : le score dépend d'un modèle, donc le gain en positifs n'est connu qu'après coup.", h=0.32)
notes(s, f"""
Ce que j'aurais dû faire avant, et c'est une diapo que je tiens à garder dans chaque présentation.
J'aurais dû commencer par un pilote : une centaine d'enregistrements tirés complètement au hasard, écoutés avant de fixer quoi que ce soit. En deux ou trois heures d'écoute, j'aurais su que la prévalence est proche de 2 %, et que les positifs se groupent par point. Je n'aurais pas doublé le pic du soir, je n'aurais pas compté sur RNRT pour mesurer un rappel, et j'aurais réparti l'effort d'écoute selon la variance de chaque strate, ce qu'on appelle l'allocation de Neyman, au lieu de suivre une intuition.
À droite, ce que je propose pour la suite : un test version 2, tiré en deux phases. Phase un, on calcule un score pour tout le corpus : celui de Blanciperch, que vous verrez à la fin. Phase deux, on fait trois strates, score bas, moyen, haut, et on tire au hasard dans chacune, en tirant davantage dans le haut. Phase trois, comme la probabilité de tirage reste connue, chaque enregistrement pèse un sur pi et les estimations restent sans biais.
Ce n'est pas l'écoute guidée que j'ai critiquée tout à l'heure : ici on écoute aussi des scores bas, donc on peut entendre un chant que le modèle a raté, et on sait combien pèse chaque écoute.
Et j'ajouterais Gabaret et Pai, {PA['points_hors_plan']} points que personne n'a écoutés, comme nouveau niveau « site jamais vu ». À vous de me dire si l'espèce y est attendue : c'est ce qui manque à RNRT.
C'est une des décisions que j'attends de vous à la fin.
""")

# ======================================================================== 4.1 · fiche d'identité
s = content(3, "Fiche d'identité des encodeurs : quatre réseaux de convolution", ["notes/encodeurs/", "presentation_10/chiffres.py"])
amph = {k: v["par_classe"].get("Amphibia", 0) for k, v in ET.items()}
COLS = ["BirdNET 2.4", "BirdNET+ 3.0.1", "Perch 2.0", "AudioProtoPNet"]
LIGNES = [
    ("Éditeur, date", ["Cornell, TU Chemnitz · 2023", "équipe BirdNET · nov. 2026", "Google DeepMind · 2025", "DBD research group · 2024"]),
    ("Licence des poids", ["CC BY-NC-SA 4.0", "Apache 2.0", "Apache 2.0", "CC BY-NC 4.0"]),
    ("Réseau", ["CNN, type EfficientNet-B0", "CNN, EfficientNetV2-S", "CNN, EfficientNet-B3", "CNN, ConvNeXt-B"]),
    ("Paramètres", ["non publié", "86 M (mesuré sur le fichier)", "≈ 12 M, tête ≈ 91 M", "137,5 M"]),
    ("Entrée", ["48 kHz · 3 s", "32 kHz · 3 s", "32 kHz · 5 s", "32 kHz · 5 s"]),
    ("Embedding", ["1 024 nombres", "1 280 nombres", "1 536 nombres", "1 024 nombres"]),
    ("Logits", ["tête linéaire", "3 têtes pondérées", "4 prototypes par classe", "5 prototypes par classe"]),
    ("Classes", [fr(ET["birdnet_2.4"]["classes"]), "11 725", fr(ET["perch_2.0"]["classes"]), "≈ 9 734, oiseaux seuls"]),
    ("dont amphibiens", [str(amph["birdnet_2.4"]), "649", f"au moins {fr(amph['perch_2.0'])}", "0"]),
    ("Données d'entraînement", ["≈ 10 M d'extraits de 3 s", "≈ 58 000 h, dont 970 h d'amphibiens", "1,54 M d'enregistrements, 3,6 % d'amphibiens", "> 6 800 h, Xeno-canto"]),
]
LX, LW, CW4, TY, HH, RH = 0.6, 2.05, 2.52, 1.75, 0.62, 0.37
for c, nom in enumerate(COLS):
    x = LX + LW + c * CW4
    lance = c < 3
    box(s, x + 0.03, TY, CW4 - 0.06, HH, DARK2 if lance else GRIS, radius=0.08)
    text(s, x, TY + 0.04, CW4, 0.36, P(nom, size=16, bold=True, color="FFFFFF", font="Cambria", align="c", after=0), anchor="m")
    text(s, x, TY + 0.38, CW4, 0.24, P("encodé sur tout le corpus" if lance else "pas lancé", size=10.5, color=GOLD if lance else "FFFFFF", bold=True, align="c", after=0), anchor="m")
for r, (nom, vals) in enumerate(LIGNES):
    y = TY + HH + 0.06 + r * RH
    RH_r = RH + 0.18 * (r == len(LIGNES) - 1)
    if r % 2 == 0:
        box(s, LX, y, 12.13, RH_r, PALER)
    text(s, LX + 0.12, y, LW - 0.15, RH_r, P(nom, size=13, bold=True, color=TEAL, after=0), anchor="m")
    for c, v in enumerate(vals):
        x = LX + LW + c * CW4
        if nom == "Licence des poids":
            libre = v.startswith("Apache")
            chip(s, x + 0.45, y + 0.05, CW4 - 0.9, RH - 0.1, v, VERT if libre else TERRA, size=12.5)
        else:
            gras = nom == "dont amphibiens"
            text(s, x + 0.05, y, CW4 - 0.1, RH_r, P(v, size=12.5 if len(v) > 30 else 13.5, bold=gras, align="c", after=0, line=0.9), anchor="m")
yb = TY + HH + 0.06 + len(LIGNES) * RH + 0.18 + 0.08
box(s, LX, yb, 12.13, 0.42, DARK, radius=0.15)
text(s, LX, yb, 12.13, 0.42, P(R("Anomaloglossus blanci", italic=True), " n'est une classe d'aucun des quatre : pas de logit tout prêt, il faut notre propre tête.", size=14.5, bold=True, color="FFFFFF", align="c", after=0), anchor="m")
notes(s, f"""
Le gros morceau : les encodeurs. Un encodeur, c'est un réseau de neurones déjà entraîné par quelqu'un d'autre sur des millions de sons, qui transforme trois ou cinq secondes de son en une liste de nombres, l'embedding. Voici leur fiche d'identité ; je la lis ligne par ligne.
Qui les fait : BirdNET 2.4, Cornell et l'université de Chemnitz ; BirdNET+ 3.0.1, la même équipe, sorti en novembre ; Perch 2.0, Google DeepMind ; AudioProtoPNet, un groupe universitaire allemand. Les trois premiers sont encodés sur tout notre corpus, le quatrième n'est pas lancé.
La licence, c'est la ligne à regarder. BirdNET 2.4 et AudioProtoPNet interdisent l'usage commercial. BirdNET+ 3.0.1 et Perch 2.0 sont sous licence Apache 2.0, sans cette restriction. Or l'ONF est un établissement public à caractère industriel et commercial : la clause non commerciale est une vraie question pour nous. La FAQ de BirdNET dit qu'un classifieur entraîné avec leur outil suit la licence du modèle de base ; elle ne dit rien d'une tête entraînée ailleurs, ni des organismes publics. Je n'ai rien trouvé de plus chez les fournisseurs, et je ne suis pas juriste.
Le réseau : les quatre sont des réseaux de convolution, des CNN, la famille des réseaux d'images. Aucun transformer. La taille va d'une douzaine de millions de paramètres à plus de cent.
L'entrée : trois secondes pour BirdNET, cinq pour Perch. L'embedding : de 1 024 à 1 536 nombres.
Ce qu'ils connaissent : de 6 500 à près de 15 000 classes, surtout des oiseaux. Les amphibiens : {amph['birdnet_2.4']} dans BirdNET 2.4, 649 dans BirdNET+, au moins {fr(amph['perch_2.0'])} dans Perch, comptés dans leurs listes d'espèces. Pour Perch c'est un minimum : {fr(ET['perch_2.0']['par_classe']['non classée'])} de ses classes n'ont pas pu être rangées dans un groupe.
Les données d'entraînement : pour BirdNET+, 970 heures d'amphibiens sur 58 000, et la moitié des classes d'amphibiens ont moins d'une heure de son. Pour Perch, 3,6 % des enregistrements. Aucun fournisseur ne dit quelle part vient d'Amazonie.
Et la ligne du bas : A. blanci n'est une classe d'aucun des quatre. Il n'y a pas de score tout prêt. Il faut notre propre tête de classification, sur l'embedding.
""")

# ======================================================================== 4.2 · du spectrogramme à l'embedding
s = content(3, "Du son à l'embedding : le même chemin dans les quatre modèles", ["encoders/bacpipe_encoder.py", "encoders/birdnet3.py"])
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
# CNN : couches qui rétrécissent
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
text(s, 11.45, YS + 0.35, 1.28, 0.9, P("stock sur disque", size=13, bold=True, color="FFFFFF", align="c", after=0, line=0.95), anchor="m")
for x1, x2 in ((2.42, 2.88), (4.87, 5.32), (7.05, 7.48), (9.62, 10.28), (10.84, 11.38)):
    arrow(s, x1, YS + HS / 2, x2, YS + HS / 2)
text(s, 9.5, YS + 0.42, 0.9, 0.3, P("moyenne", size=11.5, color=MUTED, align="c", after=0))
etiq = [(0.6, 1.75, "le son", "3 ou 5 secondes"), (2.95, 1.85, "spectrogramme mel", "temps × fréquence"), (5.1, 2.1, "réseau de convolution", "des dizaines de couches"),
        (7.3, 2.5, "carte de positions", "Perch : 16 × 4 = 64"), (9.55, 2.0, "embedding", "1 024 à 1 536 nombres")]
for x, w, t, d in etiq:
    text(s, x, YS + HS + 0.1, w, 0.55, [P(t, size=14, bold=True, align="c", after=0), P(d, size=12, color=MUTED, align="c", after=0)])
fiches = [
    ("BirdNET 2.4", "48 kHz · 3 s", "deux spectrogrammes de 96 bandes (0–3 kHz et 0,5–15 kHz)", "embedding de 1 024"),
    ("BirdNET+ 3.0.1", "32 kHz · 3 s", "un spectrogramme de 128 bandes, jusqu'à 15 kHz", "embedding de 1 280"),
    ("Perch 2.0", "32 kHz · 5 s", "128 bandes de 60 Hz à 16 kHz, 500 colonnes", "carte 16 × 4, embedding de 1 536"),
]
for j, (nom, entree, spectro, sortie) in enumerate(fiches):
    x = 0.6 + j * 3.1
    card(s, x, 4.75, 2.98, 1.7, [
        P(nom, size=16, bold=True, color=TEAL, font="Cambria", after=3),
        P(entree, size=13.5, bold=True, after=2), P(spectro, size=12.5, after=2, line=0.92), P(sortie, size=12.5, color=MUTED, after=0)], pad=0.26)
card(s, 9.9, 4.75, 2.83, 1.7, [
    P("Aucun transformer", size=16, bold=True, color=GOLD_DARK, font="Cambria", after=3),
    P("Les quatre lisent le spectrogramme comme une image, par petites zones voisines.", size=12.5, after=0, line=0.95)], bar=GOLD, pad=0.26)
methode(s, 0.6, 6.56, 12.13, "architectures lues dans les fiches des fournisseurs (10/12). Limite : les 16 × 4 positions de Perch sont celles du modèle distribué, l'article annonce 5 × 3.", h=0.32)
notes(s, """
Comment un encodeur passe du son à l'embedding. Le chemin est le même dans les quatre.
On part du son : trois secondes pour BirdNET, cinq pour Perch. On en fait un spectrogramme, l'image que vous connaissez : le temps en largeur, la fréquence en hauteur. C'est un spectrogramme « mel », c'est-à-dire avec une échelle de fréquences resserrée dans l'aigu, comme l'oreille.
Cette image traverse un réseau de convolution : des dizaines de couches, dont chacune regarde de petites zones de l'image et en résume les motifs. L'image rétrécit à chaque étape et s'enrichit.
À la sortie, il reste une petite carte : quelques positions en temps et en fréquence, et à chaque position un long vecteur de nombres. Chez Perch, 16 positions en temps sur 4 en fréquence, soit 64.
On fait la moyenne de ces positions : c'est l'embedding, 1 024 à 1 536 nombres qui résument la fenêtre. C'est lui qu'on range sur disque, et c'est sur lui qu'on entraîne notre tête.
En bas, ce qui diffère d'un modèle à l'autre : la fréquence d'échantillonnage, la durée, la finesse du spectrogramme. BirdNET 2.4 a une particularité : deux spectrogrammes, un pour le grave et un pour le reste.
Et aucun des quatre n'est un transformer : ce sont tous des réseaux de convolution, qui lisent le spectrogramme comme une image.
Une limite que je signale : pour Perch, l'article annonce une carte de 5 sur 3 ; le modèle distribué, celui qu'on utilise, a 16 sur 4.
""")

# ======================================================================== 4.3 · les logits
s = content(3, "Comment naissent les logits : trois têtes, trois mécanismes", ["encoders/bacpipe_encoder.py", "logits_perch_v2.py"])
TX = [0.6, 4.71, 8.82]
tetes = [("BirdNET 2.4", "Une tête linéaire"), ("BirdNET+ 3.0.1", "Trois têtes pondérées"), ("Perch 2.0", "Des prototypes sur la carte")]
for x, (nom, sous) in zip(TX, tetes, strict=True):
    box(s, x, 1.8, W3, 4.0, PALER, radius=0.04)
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
text(s, x + 1.5, 4.38, 1.5, 0.25, P("un score par classe", size=11.5, color=MUTED, after=0))
text(s, TX[0] + 0.3, 4.75, W3 - 0.6, 0.95, P("L'embedding moyen passe dans une seule couche, puis une sigmoïde par classe : 6 522 scores.", size=14, after=0, line=0.95))
# 2 : trois têtes
x = TX[1] + 0.3
for j, (t, p) in enumerate((("moyenne de la carte", "0,40"), ("attention en temps", "0,35"), ("attention en fréquence", "0,25"))):
    y = 2.85 + j * 0.52
    box(s, x, y, 2.1, 0.42, "FFFFFF", radius=0.2, line=SAGE)
    text(s, x, y, 2.1, 0.42, P(t, size=12.5, align="c", after=0), anchor="m")
    arrow(s, x + 2.15, y + 0.21, x + 2.6, 3.58, width=1.5)
    text(s, x + 2.1, y - 0.03, 0.6, 0.22, P(p, size=11, bold=True, color=GOLD_DARK, align="c", after=0))
dot(s, x + 2.62, 3.3, 0.56, GOLD)
text(s, x + 2.62, 3.3, 0.56, 0.56, P("Σ", size=18, bold=True, color=DARK, align="c", after=0), anchor="m")
text(s, TX[1] + 0.3, 4.75, W3 - 0.6, 0.95, P("Chaque tête lit la carte à sa façon ; leurs scores sont additionnés avec ces poids, puis une sigmoïde.", size=14, after=0, line=0.95))
# 3 : prototypes sur la carte
x = TX[2] + 0.3
box(s, x, 2.85, 2.0, 1.2, "FFFFFF", radius=0.04, line=SAGE, name="!!carte")
for i in range(8):
    for j in range(4):
        box(s, x + 0.08 + i * 0.23, 2.95 + j * 0.26, 0.19, 0.2, GOLD if (i, j) == (5, 1) else SAGE, radius=0.2)
for j in range(4):
    dot(s, x + 2.5, 2.88 + j * 0.3, 0.2, TERRA)
    arrow(s, x + 2.48, 2.98 + j * 0.3, x + 1.44, 3.31, color=TERRA, width=0.75)
text(s, x + 2.3, 4.08, 1.1, 0.4, P("4 prototypes", size=11.5, color=MUTED, align="l", after=0))
text(s, x, 4.08, 2.0, 0.25, P("64 positions", size=11.5, color=MUTED, align="c", after=0))
text(s, TX[2] + 0.3, 4.75, W3 - 0.6, 0.95, P("Chaque classe a 4 prototypes ; on mesure leur ressemblance à chaque position et on garde la meilleure.", size=14, after=0, line=0.95))
box(s, 0.6, 5.95, 12.13, 0.55, DARK, radius=0.12)
text(s, 0.8, 5.95, 11.73, 0.55, P(R("Conséquence : ", bold=True, color=GOLD), "notre stock garde la moyenne des 64 positions. Les logits de Perch ne s'en déduisent pas : il a fallu repasser tout l'audio.", size=14.5, color="FFFFFF", after=0), anchor="m")
methode(s, 0.6, 6.58, 12.13, "tête de Perch refaite pour 60 classes, égale à la sortie du modèle à 2e-6 près. Limite : aucun de ces logits ne concerne A. blanci, absente des classes.", h=0.3)
notes(s, """
Un logit, c'est le score brut qu'un modèle donne à une de ses classes, avant de le ramener entre zéro et un. Les trois modèles ne le fabriquent pas de la même façon, et la carte et l'embedding de la diapo précédente viennent se placer là où chacun les utilise.
BirdNET 2.4, le plus simple : l'embedding moyen passe dans une seule couche, une multiplication par des poids, et donne un score par classe, 6 522 scores, puis une sigmoïde.
BirdNET+ 3.0.1 a trois têtes. La première part de la moyenne de la carte ; la deuxième pondère les instants, c'est une attention en temps ; la troisième pondère les fréquences. Leurs scores sont additionnés avec les poids 0,40, 0,35 et 0,25.
Perch 2.0 fait autrement : chaque classe a quatre prototypes, quatre « exemples types ». On mesure la ressemblance de chaque prototype avec chacune des 64 positions de la carte, et on garde la meilleure. Donc Perch peut reconnaître un son qui n'occupe qu'un coin de la fenêtre.
La conséquence pour nous : notre stock ne garde que la moyenne des 64 positions. On ne peut pas en déduire les logits de Perch. Pour les projets tirs, pluie et kwata, il a fallu repasser tout l'audio, du 3 au 7 décembre. J'ai vérifié que la tête refaite donne la même chose que le modèle, à deux millionièmes près.
Et pour A. blanci, rien de tout ça ne sert directement : l'espèce n'est dans aucune liste. On n'utilise que l'embedding.
""")

# ======================================================================== 5 · encodage
s = content(4, "L'encodage : les mêmes embeddings quel que soit le matériel", ["embed.py : embed_recordings()", "encoders/openvino_session.py"])
chaine = [
    ("Une piste par enregistrement", "la piste écoutée ; l'autre si celle-ci est étouffée ou sourde"),
    ("Rééchantillonnage avant la découpe", "l'enregistrement entier passe de 48 à 32 kHz en une fois"),
    ("Fenêtres chevauchées de moitié", "3 s tous les 1,5 s, ou 5 s tous les 2,5 s"),
    ("Calcul en float32, par lots fixes de 4", "Perch 2.0 et BirdNET+ sur la puce graphique intégrée (Iris Xe, OpenVINO)"),
    ("Rangement en float16, stock identifié", "modèle, version, précision, piste : deux stocks ne se mélangent pas"),
]
for j, (t, d) in enumerate(chaine):
    y = 1.85 + j * 0.92
    dot(s, 0.6, y + 0.06, 0.52, TEAL)
    text(s, 0.6, y + 0.06, 0.52, 0.52, P(str(j + 1), size=18, bold=True, color="FFFFFF", font="Cambria", align="c", after=0), anchor="m")
    if j < len(chaine) - 1:
        box(s, 0.845, y + 0.6, 0.03, 0.36, SAGE)
    text(s, 1.35, y, 4.8, 0.36, P(t, size=17, bold=True, after=0))
    text(s, 1.35, y + 0.36, 4.8, 0.5, P(d, size=13.5, color=MUTED, after=0, line=0.95))
box(s, 6.5, 1.85, 6.23, 4.6, PALER, radius=0.04)
text(s, 6.8, 2.0, 5.6, 0.4, P("Ce qui a été mesuré avant de choisir", size=18, bold=True, color=TEAL, after=0))
essais = [
    ("float32 sur l'Iris Xe", "cosinus 1,000000 avec le CPU", "RETENU", VERT),
    ("float16, BirdNET+ 3.0.1", "embeddings déformés : cosinus minimal 0,79", "REFUSÉ", TERRA),
    ("float16, Perch 2.0", "cosinus ≥ 0,99989 : proche, mais pas identique", "REFUSÉ", TERRA),
    ("lot de taille variable", "logits faux sur l'Iris Xe (écart de 1,9)", "REFUSÉ", TERRA),
]
for j, (t, d, v, coul) in enumerate(essais):
    y = 2.6 + j * 0.8
    box(s, 6.8, y, 5.63, 0.68, "FFFFFF", radius=0.08)
    text(s, 6.98, y + 0.04, 3.9, 0.3, P(t, size=15, bold=True, after=0), anchor="m")
    text(s, 6.98, y + 0.34, 3.9, 0.3, P(d, size=12.5, color=MUTED, after=0), anchor="m")
    chip(s, 11.1, y + 0.16, 1.15, 0.36, v, coul, size=11.5)
text(s, 6.8, 5.82, 5.6, 0.55, P(R("Règle : ", bold=True), "on ne gagne de la vitesse que si les embeddings restent ceux du processeur de référence.", size=13.5, after=0, line=0.95))
methode(s, 0.6, 6.56, 12.13, "comparaisons au cosinus sur 24 à 940 fenêtres par essai. Limite : petits échantillons, et l'effet d'un écart sur l'AP n'a pas été mesuré.", h=0.32)
notes(s, """
Comment on fait tourner ces encodeurs sur plus de cent mille enregistrements, avec un PC portable.
La chaîne, à gauche. Un, on choisit une piste par enregistrement : celle qu'on a écoutée, ou l'autre si la première est étouffée ou sourde. Deux, on rééchantillonne l'enregistrement entier, de 48 à 32 kilohertz, avant de le découper ; avant, on le faisait fenêtre par fenêtre, et le filtre voyait du silence au bord de chaque fenêtre. Trois, on découpe en fenêtres qui se chevauchent de moitié. Quatre, le calcul se fait en float32, c'est-à-dire avec des nombres à 32 bits, par lots fixes de quatre fenêtres ; pour Perch et BirdNET+, sur la puce graphique intégrée du portable. Cinq, on range les embeddings en 16 bits pour la place, et chaque stock porte son identité : deux stocks calculés différemment ne se mélangent jamais.
À droite, ce qui a été mesuré avant de choisir. La règle est simple : on ne gagne de la vitesse que si les embeddings restent les mêmes que sur le processeur, qui sert de référence.
Le float32 sur la puce graphique : identique au processeur, retenu. Le float16 au calcul, qui irait plus vite : pour BirdNET+ 3.0.1 il déforme les embeddings, refusé ; pour Perch, c'est très proche mais pas identique, refusé aussi. Et un lot de taille variable sur cette puce donnait des logits faux : d'où le lot fixe.
Les trois stocks, Perch, BirdNET 2.4 et BirdNET+ 3.0.1, sont donc tous calculés en float32.
La limite : ces contrôles portent sur 24 à 940 fenêtres, et je n'ai pas mesuré ce qu'un petit écart d'embedding ferait à l'AP.
""")

# ======================================================================== 6.1 · qui est qui
MOD = [("BlanciNet v0.1.0", "Biophonia", "encodeur et données non communiqués : nous n'avons que ses scores", GRIS),
       ("Blancibird V0.1", "BirdNET 2.4", "embedding de 1 024, fenêtres de 3 s", BLEU),
       ("Blancibird V3", "BirdNET+ 3.0.1", "embedding de 1 280, fenêtres de 3 s", ORANGE),
       ("Blanciperch V0", "Perch 2.0", "embedding de 1 536, fenêtres de 5 s", VERT)]
s = content(5, "Quatre modèles, dont trois prototypes entraînés de la même façon", ["blancibird_v0_1.py", "modeles/registre.yaml"])
for j, (nom, enc, d, coul) in enumerate(MOD):
    x = 0.6 + j * 3.08
    box(s, x, 1.85, 2.93, 2.55, PALER, radius=0.04)
    box(s, x, 1.85, 2.93, 0.14, coul, name=f"!!mod{j}")
    text(s, x + 0.25, 2.15, 2.5, 0.45, P(nom, size=19, bold=True, font="Cambria", after=0))
    text(s, x + 0.25, 2.62, 2.5, 0.3, P(enc, size=14.5, bold=True, color=TEAL if j else MUTED, after=0))
    text(s, x + 0.25, 3.0, 2.5, 0.75, P(d, size=13, color=MUTED, after=0, line=0.95))
    chip(s, x + 0.25, 3.85, 1.6, 0.36, "référence externe" if j == 0 else "prototype", "FFFFFF", color=MUTED if j == 0 else GOLD_DARK, size=11.5)
box(s, 3.68, 4.6, 9.05, 0.07, GOLD)
text(s, 3.68, 4.75, 9.05, 0.35, P("LE MÊME PROTOCOLE POUR LES TROIS", size=11, bold=True, color=GOLD_DARK, align="c", after=0))
proto = [(fr(ENT["extraits"]), "extraits du lot 1, annotés par Léonard"), (fr(ENT["positives"]), f"fenêtres positives sur {fr(ENT['fenetres'])}"),
         (str(ENT["points"]), "points d'écoute, aucun au test"), ("1", "tête : régression logistique")]
for j, (g, t) in enumerate(proto):
    x = 3.68 + j * 2.28
    text(s, x, 5.1, 2.2, 0.6, P(g, size=32, bold=True, color=TEAL, font="Cambria", align="c", after=0), anchor="m")
    text(s, x, 5.7, 2.2, 0.5, P(t, size=13, color=INK, align="c", after=0, line=0.95))
text(s, 0.6, 4.75, 2.9, 1.5, [P("Entraînement inconnu", size=14.5, bold=True, color=MUTED, after=3), P("Ses détections ont été vérifiées par BV, pas ses silences.", size=13, color=MUTED, after=0, line=0.95)])
methode(s, 0.6, 6.56, 12.13, "aucun négatif présumé, aucune écoute guidée ; jugés sur test v1, jamais vu. Limite : V0 veut dire prototype, la V1 attend l'étude des têtes.", h=0.32)
notes(s, f"""
Dernière partie : les modèles. Ils sont quatre.
BlanciNet, version 0.1.0, c'est le détecteur de Biophonia. C'est notre référence externe. Nous ne savons ni sur quel encodeur il repose, ni sur quelles données il a été entraîné : nous n'avons que ses scores. Benoît a vérifié une partie de ses détections ; par construction, il n'a pas pu vérifier ce que BlanciNet n'a pas détecté.
Les trois autres sont les nôtres, et ce sont des prototypes. Le nom dit l'encodeur : Blancibird V0.1 sur BirdNET 2.4, Blancibird V3 sur BirdNET+ 3.0.1, Blanciperch V0 sur Perch 2.0.
Ce qui les rend comparables : ils sont entraînés exactement de la même façon. Le lot 1 seul : {fr(ENT['extraits'])} extraits que j'ai annotés, soit {fr(ENT['fenetres'])} fenêtres dont {fr(ENT['positives'])} positives, sur {ENT['points']} points d'écoute dont aucun n'est au test. La même tête, la plus simple qui soit, une régression logistique. Aucun négatif présumé, aucune écoute guidée.
Et ils sont tous jugés sur le test v1, qu'aucun n'a jamais vu.
La seule chose qui change de l'un à l'autre, c'est donc l'encodeur.
""")

# ======================================================================== 6.2 · résultats
s = content(5, "Fenêtres de 3 s : Blanciperch V0 devant, écart à confirmer", ["modeles/comparer.py", "modeles/comparaison.md"])
ordre = ["Blanciperch V0", "Blancibird V3", "BlanciNet", "Blancibird V0.1"]
COUL = {"Blanciperch V0": VERT, "Blancibird V3": ORANGE, "BlanciNet": GRIS, "Blancibird V0.1": BLEU}
NOM = {"BlanciNet": "BlanciNet v0.1.0"}


def barres(s, x0, titre, sous, valeurs, vmax, fmt, note_fn=None):
    text(s, x0, 1.85, 5.9, 0.62, [P(titre, size=16, bold=True, after=0), P(sous, size=12.5, color=MUTED, after=0)])
    box(s, x0 + 1.84, 2.62, 0.015, 4 * 0.6, SAGE)
    for j, m in enumerate(ordre):
        y = 2.65 + j * 0.6
        v = valeurs[m]
        wbar = max(3.0 * v / vmax, 0.05)
        text(s, x0, y, 1.75, 0.46, P(NOM.get(m, m), size=14, align="r", after=0), anchor="m")
        box(s, x0 + 1.85, y + 0.07, wbar, 0.32, COUL[m], radius=0.3)
        runs = [R(fmt(v), bold=True)] + ([R("   " + note_fn(v), color=MUTED, size=12)] if note_fn else [])
        text(s, x0 + 1.85 + wbar + 0.1, y, 1.6, 0.46, P(*runs, size=15, after=0), anchor="m")


barres(s, 0.6, "Précision moyenne (AP), fenêtres de 3 s", f"périmètre de BlanciNet : {fr(AP3['unites'])} fenêtres, {fr(AP3['chantees'])} chantées",
       AP3, 1.0, lambda v: fr(v, 2))
barres(s, 6.83, "Fausses alarmes à RNRT, à rappel égal (0,80)", f"sur {fr(F3['unites_rnrt'])} fenêtres d'un site sans aucun chant annoté",
       FA80, max(FA80[m] for m in ordre), lambda v: fr(v), lambda v: pct(v / F3["unites_rnrt"]))
E30, E120 = M["extraits_30s"]["ap"][TOUT], M["enregistrements_2min"]["ap"][TOUT]
box(s, 0.6, 5.2, 12.13, 1.28, PALER, radius=0.04)
box(s, 0.6, 5.3, 0.07, 1.08, TERRA)
text(s, 0.9, 5.28, 2.2, 1.1, P("Ce que ces chiffres ne prouvent pas", size=15.5, bold=True, color=TERRA, after=0, line=0.95), anchor="m")
limites = [
    (f"{fr(AP3['chantees'])} fenêtres chantées", f"venues de {fr(AP3['points_chantes'])} micros de Mataroni : aucun écart n'est démontré"),
    ("Perch juge sur 5 s", "les autres sur 3 s : il voit plus de contexte autour du chant"),
    ("Le classement s'inverse", f"à 30 s et 2 min, Blancibird V3 passe devant ({fr(E30['Blancibird V3'], 2)} et {fr(E120['Blancibird V3'], 2)} contre {fr(E30['Blanciperch V0'], 2)} et {fr(E120['Blanciperch V0'], 2)})"),
]
for j, (t, d) in enumerate(limites):
    x = 3.2 + j * 3.18
    text(s, x, 5.3, 3.05, 1.1, [P(t, size=14.5, bold=True, after=2), P(d, size=12.5, color=INK, after=0, line=0.93)], anchor="m")
methode(s, 0.6, 6.56, 12.13, "AP : aire sous la courbe précision-rappel ; BlanciNet compté 0 sous 0,1. Limite : comparaisons appariées et intervalles à faire sur le test v2.", h=0.32)
notes(s, f"""
Les résultats, sur les fenêtres de trois secondes, dans le périmètre où BlanciNet a tourné : {fr(AP3['unites'])} fenêtres, dont {fr(AP3['chantees'])} chantées.
À gauche, la précision moyenne, l'AP : c'est une note de classement, entre zéro et un, qui ne dépend d'aucun seuil. Blanciperch est à {fr(AP3['Blanciperch V0'], 2)} ; Blancibird V3 à {fr(AP3['Blancibird V3'], 2)} ; BlanciNet à {fr(AP3['BlanciNet'], 2)} ; Blancibird V0.1 à {fr(AP3['Blancibird V0.1'], 2)}.
À droite, une question plus concrète : si on règle chaque modèle pour qu'il trouve 80 % des chants, combien de fausses alarmes donne-t-il à RNRT, où il n'y a aucun chant annoté ? Sur {fr(F3['unites_rnrt'])} fenêtres : {fr(FA80['Blanciperch V0'])} pour Blanciperch, contre {fr(FA80['Blancibird V0.1'])} à {fr(FA80['Blancibird V3'])} pour les trois autres.
Donc, avec la même tête et les mêmes données, changer d'encodeur change beaucoup de choses, et un prototype entraîné sur 433 extraits fait jeu égal ou mieux que BlanciNet sur ce périmètre.
Mais le bandeau du bas compte autant que les barres. Un : tout repose sur {fr(AP3['chantees'])} fenêtres chantées venues de deux micros de Mataroni. Vous avez vu ce que vaut un effectif quand tout vient de deux points : aucun de ces écarts n'est démontré. Deux : Perch juge sur cinq secondes quand les autres jugent sur trois, il voit plus de contexte. Trois : le classement s'inverse quand on change d'unité. À l'échelle de l'extrait de trente secondes et de l'enregistrement de deux minutes, sur tout le test, c'est Blancibird V3 qui passe devant.
La conclusion honnête : deux encodeurs sous licence libre, Perch 2.0 et BirdNET+ 3.0.1, sont devant ; lequel des deux, le test v1 ne permet pas de le dire.
""")

# ======================================================================== 6.3 · suite et décisions
s = content(5, "D'ici la prochaine réunion, et cinq décisions à prendre ensemble")
card(s, 0.6, 1.85, 4.3, 4.6, [
    P("Ce que je fais", size=19, bold=True, color=TEAL, after=10),
    puce("Tirer le test v2 selon l'option retenue, et l'écouter", size=15.5, line=0.97),
    puce("Étudier les têtes sur Perch 2.0 et BirdNET+ 3.0.1, avec des intervalles par points entiers", size=15.5, line=0.97),
    puce("En tirer la V1, la première version qui ne soit plus un prototype", size=15.5, line=0.97),
    puce("Relire chaque clause de licence sur le texte d'origine", size=15.5, after=0, line=0.97),
])
decisions = [
    ("Le test v2", "garder le v1, ou tirer en deux phases sur un score", "je propose : deux phases"),
    ("Gabaret et Pai", f"les écouter comme « site jamais vu » ({PA['points_hors_plan']} points), ou non", "je propose : oui"),
    ("L'encodeur de la V1", "Perch 2.0 ou BirdNET+ 3.0.1 ; BirdNET 2.4 est non commercial, l'ONF est un EPIC", "à trancher après l'étude des têtes"),
    ("AudioProtoPNet", "non commercial, oiseaux seuls, jamais lancé", "je propose : l'abandonner"),
    ("Les coordonnées de pose", "des points de 2026 : qui peut les fournir ?", "demande"),
]
for j, (t, d, r) in enumerate(decisions):
    y = 1.85 + j * 0.93
    box(s, 5.2, y, 7.53, 0.82, PALER, radius=0.06)
    dot(s, 5.35, y + 0.16, 0.5, GOLD)
    text(s, 5.35, y + 0.16, 0.5, 0.5, P(str(j + 1), size=18, bold=True, color=DARK, font="Cambria", align="c", after=0), anchor="m")
    text(s, 6.05, y + 0.06, 4.35, 0.32, P(t, size=16.5, bold=True, after=0), anchor="m")
    text(s, 6.05, y + 0.38, 4.35, 0.4, P(d, size=12.5, color=MUTED, after=0, line=0.92))
    text(s, 10.5, y, 2.1, 0.82, P(r, size=12.5, bold=True, color=GOLD_DARK, align="r", after=0, line=0.95), anchor="m")
notes(s, f"""
Pour finir : ce que je fais d'ici la prochaine réunion, et ce que j'attends de vous.
De mon côté : tirer le test version 2 selon ce qu'on décide aujourd'hui, et l'écouter. Étudier les têtes de classification sur les deux encodeurs qui sont devant, avec cette fois des intervalles calculés par points entiers. En tirer la V1, la première version qui ne soit plus un prototype. Et relire chaque clause de licence sur le texte d'origine.
Cinq décisions.
Un, le test v2 : on garde le v1 tel quel, ou on tire en deux phases sur un score, comme je l'ai proposé ? Je propose les deux phases.
Deux, Gabaret et Pai, {PA['points_hors_plan']} points jamais écoutés : est-ce qu'on les écoute comme « site jamais vu » ? Je propose que oui.
Trois, l'encodeur de la V1 : Perch 2.0 ou BirdNET+ 3.0.1. BirdNET 2.4 est sous licence non commerciale, et l'ONF est un établissement à caractère industriel et commercial : je propose de l'écarter, mais c'est à vous de dire si cette clause vous gêne. Entre les deux autres, on tranchera après l'étude des têtes.
Quatre, AudioProtoPNet : non commercial, entraîné sur des oiseaux seulement, et pas encore lancé : il coûterait des jours de calcul. Je propose de l'abandonner.
Cinq, les coordonnées de pose des points de 2026 : qui peut me les fournir ?
Merci. Je vous écoute.
""")

SORTIE.parent.mkdir(parents=True, exist_ok=True)
prs.save(SORTIE)
print(f"{SORTIE} : {len(prs.slides)} vues, {PAGE[0] + 1} diapos")
