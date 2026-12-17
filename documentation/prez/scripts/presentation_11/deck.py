# ruff: noqa: E501
"""Présentation n° 11 : suivi de mi-parcours du 17 décembre 2026, le plan d'attaque (19 diapos, dont 5 transitions).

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

v3 (consignes du même jour) : une diapo de transition entre deux parties, le tableau d'analyse des
modèles (maquette, valeurs inventées), positive et negative mining face au tirage par score, une
diapo finale par sujets (priorités, idées pour plus tard) à la place du calendrier et des demandes.

v4 (retours de Léonard sur la v2) : le graphique de l'étude en similarité (cosinus moyen) et non en
différence, la pluie dans le même graphique, une diapo dédiée au plan v2 sans comparaison avec le v1.

v5 (retours sur la v3) : mini graphique des intervalles de confiance dans le bandeau de l'objectif,
modèle final en « tour 8 » face au jeu de test gelé, distributions de scores bruitées et barres
transparentes, « jeu de données » au lieu de « groupe de données ».

v7 (accord de Léonard) : validation croisée en trois tours, un par forêt (Kaw, Molokoï, Mataroni), le
modèle final en tour 4.

Les schémas sans données le disent sur la diapo. Références vérifiées le
17/12/2026 : Roberts et al. 2017 (Ecography 40, 913-929), Wood et Kahl 2024 (Journal of Ornithology
165, 777-782). Léonard retouche les .pptx à la main : ne jamais écrire par-dessus, changer de nom."""

from __future__ import annotations

import csv
import json
import math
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
SORTIE = Path(sys.argv[1]) if len(sys.argv) > 1 else PREZ / "presentation_11_suivi_v7.pptx"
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


def ligne(s, points, color, width=2.25):
    """Ligne brisée en pouces (courbe d'un graphique), d'un seul tenant."""
    f = s.shapes.build_freeform(Inches(points[0][0]), Inches(points[0][1]))
    f.add_line_segments([(Inches(x), Inches(y)) for x, y in points[1:]], close=False)
    sh = f.convert_to_shape()
    sh.fill.background()
    sh.line.color.rgb = rgb(color)
    sh.line.width = Pt(width)
    sh.shadow.inherit = False
    return sh


def voile(sh, opacite):
    """Rend le fond d'une forme transparent (opacité de 0 à 1)."""
    c = sh._element.spPr.find(qn("a:solidFill")).find(qn("a:srgbClr"))
    c.append(c.makeelement(qn("a:alpha"), {"val": str(round(100000 * opacite))}))
    return sh


def scores_tires(melange, n, graine):
    """Scores inventés : n tirages dans un mélange de lois bêta [(part, a, b)]. D'où un histogramme
    irrégulier, comme un vrai, et non une courbe lisse."""
    alea = random.Random(graine)
    parts = [p for p, _, _ in melange]
    return [alea.betavariate(a, b) for _, a, b in alea.choices(melange, parts, k=n)]


def histogramme(s, x, base, w, haut, barres, sans, avec, seuil):
    """Deux histogrammes superposés, barres transparentes : sans l'espèce derrière, chants devant."""
    def compte(valeurs):
        n = [0] * barres
        for v in valeurs:
            n[min(int(v * barres), barres - 1)] += 1
        return n
    a, b = compte(sans), compte(avec)
    echelle, pas = haut / max(a + b), w / barres
    for i in range(barres):
        chant = GOLD if (i + 0.5) / barres >= seuil else TERRA
        for n, c, o in ((a[i], "8FA79B", 0.65), (b[i], chant, 0.72)):
            if n:
                voile(box(s, x + i * pas, base - n * echelle, pas * 0.88, n * echelle, c), o)


def transition(k, phrase, dit):
    """Diapo de passage vers la partie k (0 à 5) : les six parties à droite, la question qui y mène."""
    s = prs.slides.add_slide(BLANK)
    s.background.fill.solid()
    s.background.fill.fore_color.rgb = rgb(DARK)
    text(s, 0.9, 2.0, 1.6, 1.3, P(str(k + 1), size=80, bold=True, color=GOLD, font="Cambria", after=0), anchor="m", name="!!numero")
    text(s, 2.4, 2.0, 5.9, 1.3, P(PARTIES[k], size=38, bold=True, color="FFFFFF", font="Cambria", after=0, line=0.9), anchor="m")
    box(s, 0.95, 3.5, 1.1, 0.05, GOLD)
    text(s, 0.95, 3.75, 7.2, 1.6, P(phrase, size=22, color="DCE9E2", after=0, line=1.0))
    for j, nom in enumerate(PARTIES):
        y = 1.65 + j * 0.7
        ici = j == k
        box(s, 9.2, y, 3.53, 0.58, GOLD if ici else DARK2, radius=0.14, name=f"!!partie{j}")
        text(s, 9.4, y, 0.4, 0.58, P(str(j + 1), size=16, bold=True, color=DARK if ici else GOLD, font="Cambria", after=0), anchor="m", name=f"!!partien{j}")
        text(s, 9.8, y, 2.85, 0.58, P(nom, size=15, bold=ici, color=DARK if ici else ("6F9186" if j < k else "FFFFFF"), after=0), anchor="m", name=f"!!partiet{j}")
    PAGE[0] += 1
    morph(s)
    notes(s, dit)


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
ENC = [("perch_v2", "Perch 2.0"), ("birdnet", "BirdNET 2.4"), ("birdnet_v3_0", "BirdNET+ 3.0.1")]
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
    box(s, x, y, 3.7, 0.66, DARK2, radius=0.12, name=f"!!partie{j}")
    text(s, x + 0.22, y, 0.45, 0.66, P(str(j + 1), size=24, color=GOLD, bold=True, font="Cambria", after=0), anchor="m", name=f"!!partien{j}")
    text(s, x + 0.72, y, 2.9, 0.66, P(nom, size=17, color="FFFFFF", after=0), anchor="m", name=f"!!partiet{j}")
morph(s)
notes(s, """
Bonjour. Je suis à la moitié de mon stage, et demain je pars deux semaines en congé. Je n'ai donc presque pas de résultat à vous montrer aujourd'hui. Je veux vous montrer la direction que je prends pour les dix semaines qui restent.
Six parties : le bilan. Ce que veut dire « généraliser » pour notre détecteur. Le nouveau plan d'annotation. La façon de juger un modèle. Deux pistes pour l'améliorer. Et ce que je fais en priorité à mon retour.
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

# ======================================================================== transition
transition(1, "La chaîne tourne. Avant de refaire un jeu de test, une question : que doit-il mesurer ?", "La chaîne tourne, mais le jeu de test ne dit presque rien sur 2026. Avant d'en refaire un, je me suis posé une question plus simple : qu'est-ce qu'il doit mesurer ?")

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
text(s, 6.06, 3.33, 1.3, 0.5, P("d'un autre côté", size=12.5, color=MUTED, after=0, line=0.9), anchor="m").rotation = -20.8
arrow(s, 5.88, 4.6, 7.45, 4.6)
text(s, 5.86, 4.3, 1.6, 0.3, P("alors", size=12.5, color=MUTED, align="c", after=0), anchor="m")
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
s = content(1, "Le mot « site » avait deux sens : un lieu sur la carte, et un jeu de données")
CAMPAGNES = {r["campagne"]: r for r in lire_csv("campagnes.csv")}


def pts(prefixe):
    """Points d'écoute de la seule campagne dont le nom commence par `prefixe`."""
    (r,) = [r for k, r in CAMPAGNES.items() if k.startswith(prefixe)]
    return int(r["points"])


def groupe(s, x, y, w, h, nom, quand, n, coul):
    """Un jeu de données : son nom, sa période, un rond par point d'écoute."""
    box(s, x, y, w, h, "FFFFFF", radius=0.08, line=coul, lw=1.5)
    text(s, x + 0.12, y + 0.05, w - 0.2, 0.45, [P(nom, bold=True, size=14, after=0, line=0.9), P(quand, color=MUTED, size=11.5, after=0, line=0.9)])
    par_ligne = int((w - 0.24) / 0.088)
    for i in range(n):
        dot(s, x + 0.12 + (i % par_ligne) * 0.088, y + 0.56 + (i // par_ligne) * 0.1, 0.07, coul)
    text(s, x + 0.12, y + h - 0.29, w - 0.2, 0.25, P(f"{n} points d'écoute", size=11.5, color=MUTED, after=0), anchor="m")


XG4, WG4, XD4, WD4 = 0.6, 4.6, 6.75, 5.98
text(s, XG4, 1.62, WG4, 0.34, P(R("SENS 1  ", color=MUTED), "UN LIEU SUR LA CARTE", size=13, bold=True, color=TEAL, after=0), anchor="m")
text(s, XD4, 1.62, WD4, 0.34, P(R("SENS 2  ", color=MUTED), "UN JEU DE DONNÉES", size=13, bold=True, color=GOLD_DARK, after=0), anchor="m")
# le continuum de Kaw, places retouchées par Léonard (17/12), et six jeux de données à droite
box(s, 0.63, 2.0, WG4, 2.5, "CFE3D8", shape=MSO_SHAPE.OVAL)
text(s, 2.2, 2.08, 1.4, 0.3, P("Kaw", size=16, bold=True, color=DARK, align="c", after=0), anchor="m")
box(s, 0.59, 2.57, 2.0, 1.3, "8FBFB1", shape=MSO_SHAPE.OVAL, line="FFFFFF", lw=1.5)
text(s, 0.59, 2.63, 2.0, 0.5, [P("Trésor", size=14, bold=True, color=DARK, align="c", after=0, line=0.9), P("enclave", size=11, color=DARK, align="c", after=0, line=0.9)], anchor="m")
for x, y, w, h, nom, c in ((1.03, 3.09, 1.1, 0.55, "RNRT", TEAL), (2.71, 2.42, 1.05, 0.6, "CDR", "5FA397"), (3.95, 2.62, 1.12, 0.6, "Patawa\nOuest", "5FA397"), (3.1, 3.31, 1.12, 0.6, "Patawa\nEst", "5FA397")):
    box(s, x, y, w, h, c, shape=MSO_SHAPE.OVAL, line="FFFFFF", lw=1.5)
    text(s, x, y, w, h, [P(li, size=11.5, bold=True, color="FFFFFF", align="c", after=0, line=0.85) for li in nom.split("\n")], anchor="m")
text(s, 1.9, 3.95, 2.0, 0.3, P("un seul continuum", size=13, bold=True, color=DARK, align="c", after=0), anchor="m")
SIX = [("Kaw", "2023, un an", "Kaw 2023"), ("Trésor", "2023, un an", "Tr"), ("CDR", "déc. 2025", "CDR"),
       ("Patawa Ouest", "janv. 2026", "PatawaOuest"), ("RNRT", "févr. 2026", "RNRT"), ("Patawa Est", "févr. 2026", "PatawaEst")]
for j, (nom, quand, cle) in enumerate(SIX):
    n = sum(int(r["points"]) for k, r in CAMPAGNES.items() if k.replace(" ", "").startswith(cle.replace(" ", "")))
    groupe(s, XD4 + (j % 3) * 2.02, 2.0 + (j // 3) * 1.28, 1.94, 1.2, nom, quand, n, TEAL)
# Mataroni : une forêt, deux jeux de données
box(s, XG4, 4.68, WG4, 1.12, "F3DDB0", shape=MSO_SHAPE.OVAL)
text(s, XG4, 4.68, WG4, 1.12, [P("Mataroni", size=16, bold=True, color=DARK, align="c", after=0), P("une seule forêt", size=13, bold=True, color=DARK, align="c", after=0)], anchor="m")
groupe(s, XD4, 4.64, 3.7, 1.2, "Mataroni", "janvier 2026", pts("Mataroni 2026-01"), "C98F2B")
groupe(s, XD4 + 3.78, 4.64, 2.2, 1.2, "Mataroni", "mai 2026", pts("Mataroni 2026-05"), "C98F2B")
for y, n, c in ((2.75, "6", TEAL), (4.74, "2", "C98F2B")):
    text(s, 5.28, y, 1.39, 0.5, P(n, size=32, bold=True, color=c, font="Cambria", align="c", after=0), anchor="m")
    text(s, 5.28, y + 0.5, 1.39, 0.25, P("jeux de données", size=10.5, color=MUTED, align="c", after=0), anchor="m")
    arrow(s, 5.35, y + 0.86, 6.62, y + 0.86, color=c)
notes(s, f"""
Je précise maintenant le vocabulaire, parce que j'utilisais le mot « site » dans deux sens, et que ces deux sens ne se superposent pas.
À gauche, le premier sens : un lieu sur la carte. À droite, le deuxième : un jeu de données, des enregistreurs qui ont tourné ensemble. Chaque petit rond est un point d'écoute, c'est-à-dire un enregistreur, à un endroit, pendant une campagne.
En haut, Kaw. Trésor est une enclave dans la réserve de Kaw, RNRT est à Trésor, et Patawa et CDR sont dans le même ensemble. Sur la carte, c'est un seul continuum. Dans mes données, ce sont six jeux, que je traitais comme six sites bien séparés.
En bas, l'inverse. Mataroni est une seule forêt, mais on y est allé deux fois : en janvier 2026, avec {MAT['janvier']} points d'écoute, puis en mai, avec {MAT['mai']}. Je les comptais comme un seul site. Pourtant ce n'est pas la même saison, donc pas le même fond sonore. L'étude que je vous montre dans deux diapos le confirme : d'un passage à l'autre, les sons de Mataroni se ressemblent à peine plus que ceux de deux sites différents.
Dans la suite, j'emploie donc deux mots. La forêt, c'est le lieu. La campagne de pose, c'est le jeu de données. Et les prochaines données arriveront par campagne.
Le schéma de gauche n'est pas une vraie carte : il me manque les coordonnées de pose de 2026. Si vous les avez, je suis preneur.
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
s = content(1, "Deux sons se ressemblent par leur lieu, mais aussi par leur ambiance sonore", ["structure_acoustique/similarite.py"])
text(s, 0.6, 1.6, 7.6, 0.62, [P("À quel point deux sons se ressemblent-ils, selon ce qu'ils partagent ?", size=17, bold=True, after=1), P("Similarité entre leurs embeddings (cosinus), en moyenne. 1 : identiques. 0 : rien en commun.", size=13, color=MUTED, after=0)])
SIM = {(r["encodeur"].split("-")[0], r["partage"]): float(r["cosinus"]) for r in lire_csv("similarite_partage.csv")}
SIMP = {(r["encodeur"].split("-")[0], r["paire"]): (float(r["cosinus"]), int(r["n"])) for r in lire_csv("similarite_pluie.csv")}
LIGNES = [
    ("le même enregistrement", "à quelques secondes d'écart", [SIM[e, "enregistrement"] for e, _ in ENC], TEAL),
    ("le même point d'écoute", "le même jour", [SIM[e, "jour"] for e, _ in ENC], TEAL),
    ("le même point d'écoute", "un autre jour", [SIM[e, "point"] for e, _ in ENC], TEAL),
    ("la même campagne", "un autre point d'écoute", [SIM[e, "campagne"] for e, _ in ENC], TEAL),
    ("rien", "deux campagnes différentes", [SIM[e, "autre_campagne"] for e, _ in ENC], TEAL),
    ("la pluie", "deux sites différents", [SIMP[e, "pluie_pluie_ailleurs"][0] for e, _ in ENC], GOLD),
    ("le même point d'écoute", "l'un sous la pluie, l'autre au calme", [SIMP[e, "pluie_calme_meme_point"][0] for e, _ in ENC], GOLD),
]
XB, WB, PAS, HL = 3.3, 1.12, 1.66, 0.47
for c, (_, nom) in enumerate(ENC):
    text(s, XB + c * PAS, 2.3, 1.6, 0.28, P(nom, size=13, bold=True, color=TEAL, after=0), anchor="m")
text(s, 0.6, 2.3, 2.6, 0.28, P("Les deux sons partagent…", size=12.5, color=MUTED, after=0), anchor="m")
for j, (quoi, detail, valeurs, coul) in enumerate(LIGNES):
    y = 2.6 + j * HL + (0.36 if j > 4 else 0)
    if j in (0, 2, 4):
        box(s, 0.5, y, 7.8, HL, PALER)
    if j == 5:
        text(s, 0.6, y - 0.34, 7.5, 0.32, P("Et quand Perch repère de la pluie", size=13, bold=True, color=GOLD_DARK, after=0), anchor="m")
        box(s, 0.5, y, 7.8, 2 * HL, "FDF6E6")
    text(s, 0.6, y, 2.7, HL, [P(quoi, size=13.5, bold=True, after=0, line=0.88), P(detail, size=11, color=MUTED, after=0, line=0.88)], anchor="m")
    for c, v in enumerate(valeurs):
        x = XB + c * PAS
        box(s, x, y + 0.12, WB, 0.23, PALE)
        box(s, x, y + 0.12, WB * v, 0.23, coul)
        text(s, x + WB + 0.04, y, 0.5, HL, P(fr(v, 2), size=12.5, bold=True, after=0), anchor="m")
# ce que les cartes affirment, vérifié sur les trois encodeurs
for e, _ in ENC:
    v = [SIM[e, p] for p in ("enregistrement", "jour", "point", "campagne", "autre_campagne")]
    assert v == sorted(v, reverse=True) and max(a - b for a, b in zip(v, v[1:], strict=False)) == v[0] - v[1]
    assert SIMP[e, "pluie_pluie_ailleurs"][0] > v[1] - 0.01 and SIMP[e, "pluie_pluie_ailleurs"][0] > SIMP[e, "pluie_calme_meme_point"][0] + 0.15
n_pluie = SIMP[ENC[0][0], "pluie_pluie_ailleurs"][1]
card(s, 8.55, 1.62, 4.18, 1.95, [
    P("Le lieu compte", size=17, bold=True, color=TEAL, after=4),
    P("Plus deux sons sont proches dans l'espace et dans le temps, plus ils se ressemblent.", size=14, after=4, line=0.95),
    P("Mais la plus forte baisse arrive ", R("dès qu'on change d'enregistrement", bold=True), ", sans changer d'endroit ni de jour.", size=14, after=0, line=0.95)], anchor="m")
card(s, 8.55, 3.72, 4.18, 2.76, [
    P("La pluie aussi", size=17, bold=True, color=GOLD_DARK, after=4),
    P("Quand Perch repère de la pluie dans deux sons, leurs embeddings se ressemblent, ", R("même s'ils viennent de deux sites différents", bold=True), " : autant, ou plus, que deux sons du même endroit le même jour.", size=14, after=4, line=0.95),
    P(f"{fr(n_pluie)} enregistrements où le score « pluie » de Perch est élevé, pas vérifiés à l'oreille. Les deux BirdNET, qui n'ont pas servi à les choisir, le confirment.", size=12, color=MUTED, after=0, line=0.95)], bar=GOLD, anchor="m")
methode(s, 0.6, 6.57, 12.13, "toutes les paires parmi 30 444 fenêtres de 2026, 9 campagnes au même poids. Comparer les lignes, pas les encodeurs. Limite : le paysage sonore, pas le chant.", h=0.3)
notes(s, f"""
Pour sortir de l'intuition, je mesure. C'est la seule diapo avec des résultats.
D'abord, comment on mesure. L'encodeur transforme quelques secondes de son en une liste de nombres : l'embedding. Pour comparer deux sons, on calcule le cosinus entre leurs deux listes. 1, elles pointent dans la même direction : pour l'encodeur, les deux sons sont identiques. 0, elles n'ont rien en commun. C'est donc une similarité : plus la barre est longue, plus les deux sons se ressemblent.
Chaque barre est une moyenne sur toutes les paires de sons de 2026 qui ont ce point commun. Les neuf campagnes pèsent autant, pour que Mataroni, la plus grosse, ne décide pas seule.
On lit de haut en bas. Deux moments du même enregistrement se ressemblent beaucoup : {fr(SIM[ENC[0][0], 'enregistrement'], 2)} pour Perch. Un autre enregistrement du même jour, au même endroit : {fr(SIM[ENC[0][0], 'jour'], 2)}, c'est déjà la plus grosse baisse. Puis un autre jour, un autre point d'écoute, une autre campagne : {fr(SIM[ENC[0][0], 'autre_campagne'], 2)}. Le lieu compte donc, la similarité baisse à chaque étape. Mais il n'explique pas tout.
En bas, l'ambiance sonore. Perch donne à chaque son un score de pluie. Je prends les enregistrements où ce score est élevé. Deux pluies, sur deux sites différents : {fr(SIMP[ENC[0][0], 'pluie_pluie_ailleurs'][0], 2)}. C'est autant que deux sons du même endroit, le même jour. Et le même point d'écoute, une fois sous la pluie, une fois au calme : seulement {fr(SIMP[ENC[0][0], 'pluie_calme_meme_point'][0], 2)}. Une même ambiance sonore rapproche deux sites ; une ambiance différente éloigne deux sons du même site.
Une précaution. Le score de pluie est calculé par Perch à partir de ses propres embeddings : pour Perch, il est presque normal que les pluies se ressemblent. C'est pour ça que les deux BirdNET sont importants : ils n'ont pas servi à choisir les pluies, et ils disent la même chose. Je n'ai pas encore vérifié ces pluies à l'oreille.
Si on vous demande pourquoi BirdNET a des valeurs plus hautes que Perch : chaque encodeur a sa propre échelle. On compare les lignes entre elles, pas les colonnes.
""")

# ======================================================================== transition
transition(2, "On sait à quoi le jeu de test doit ressembler. Comment le construire ?", "On sait maintenant à quoi le jeu de test doit ressembler : au terrain. Reste à le construire, avec assez de chants dedans.")

# ======================================================================== 7 · plan v2
s = content(2, "Le plan d'annotation v2 : deux étapes et une règle")
box(s, 0.6, 1.6, 12.13, 0.66, DARK, radius=0.14)
text(s, 0.9, 1.6, 11.6, 0.66, P(R("Le but   ", bold=True, color=GOLD), "un jeu de test qui ressemble au terrain, avec assez de chants pour mesurer un rappel", size=17, color="FFFFFF", after=0), anchor="m")
LC, EC = 5.8, 0.53
etapes = [
    ("Compléter le jeu de test", "Environ 150 enregistrements de plus à écouter, choisis pour trouver des chants : deux méthodes, à la diapo suivante."),
    ("Compléter l'entraînement", "Par apprentissage actif : j'écoute en premier les sons sur lesquels le détecteur hésite."),
]
for j, (nom, d) in enumerate(etapes):
    x = 0.6 + j * (LC + EC)
    box(s, x, 2.5, LC, 3.05, PALER, radius=0.04)
    dot(s, x + 0.22, 2.68, 0.52, TEAL)
    text(s, x + 0.22, 2.68, 0.52, 0.52, P(str(j + 1), size=19, bold=True, color="FFFFFF", font="Cambria", align="c", after=0), anchor="m")
    text(s, x + 0.88, 2.62, LC - 1.0, 0.64, P(nom, size=20, bold=True, color=TEAL, after=0, line=0.9), anchor="m")
    text(s, x + 0.22, 3.4, LC - 0.42, 0.95, P(d, size=16, after=0, line=0.97))
    box(s, x + 0.18, 4.48, LC - 0.36, 0.9, "FFFFFF", radius=0.1)
    if j < 1:
        box(s, x + LC + 0.12, 3.87, 0.29, 0.34, GOLD, shape=MSO_SHAPE.RIGHT_ARROW)
# 1 : de 24 à 60 positifs
x = 0.6
LB = LC - 0.72
box(s, x + 0.36, 4.62, LB, 0.2, PALE, radius=0.4)
box(s, x + 0.36, 4.62, LB * test_pos / CIBLE, 0.2, GOLD, radius=0.4)
text(s, x + 0.36, 4.9, LB, 0.4, P(R(f"{test_pos} positifs", bold=True, color=GOLD_DARK), " aujourd'hui, objectif ", R(f"{CIBLE}", bold=True, color=TEAL), size=13, after=0), anchor="m")
# 2 : la boucle
x = 0.6 + LC + EC
for k, mot in enumerate(("il hésite", "j'écoute", "il réapprend")):
    chip(s, x + 0.48 + k * 1.68, 4.6, 1.48, 0.32, mot, TEAL if k != 1 else GOLD, color="FFFFFF" if k != 1 else DARK, size=13)
    if k < 2:
        text(s, x + 1.96 + k * 1.68, 4.6, 0.2, 0.32, P("›", size=16, bold=True, color=MUTED, align="c", after=0), anchor="m")
text(s, x + 0.28, 4.95, LC - 0.5, 0.35, P("et on recommence", size=12.5, color=MUTED, align="c", after=0), anchor="m")
# la règle
box(s, 0.6, 5.75, 12.13, 0.72, PALE, radius=0.12)
box(s, 0.6, 5.82, 0.07, 0.58, GOLD)
text(s, 0.9, 5.75, 11.6, 0.72, P(R("Toujours la même règle : ", bold=True, color=GOLD_DARK), "un point d'écoute sert à l'entraînement ou au test, ", R("jamais aux deux.", bold=True), size=17, after=0), anchor="m")
methode(s, 0.6, 6.57, 12.13, f"les {ecoutes} écoutes déjà faites sont toutes gardées, et la répartition des points d'écoute, tirée au sort avant toute écoute, ne change pas.", h=0.3)
notes(s, f"""
Après toutes ces questions, voici le plan. Il tient en deux étapes et une règle.
Le but : un jeu de test qui ressemble au terrain, et avec assez de chants dedans pour mesurer un rappel, c'est-à-dire la part des chants que le détecteur retrouve.
Étape un : compléter le jeu de test. Environ 150 enregistrements de plus à écouter. Pas au hasard : en 2026, hors RNRT, le tirage au hasard a donné {N1['pos']} positifs sur {N1['n']} écoutes. Il faut aller chercher les chants, et j'ai deux méthodes pour ça, à la diapo suivante. Aujourd'hui {test_pos} positifs, objectif {CIBLE}.
Étape deux : compléter l'entraînement, par apprentissage actif. Le détecteur propose les sons sur lesquels il hésite, je les écoute, il réapprend, et on recommence. Chaque heure d'écoute sert à ce qu'il ne sait pas encore faire.
Et une règle, qui ne change jamais : un point d'écoute sert soit à l'entraînement, soit au test. Jamais aux deux. Sinon le détecteur passerait un examen dont il connaît déjà les réponses.
Si on vous demande ce que devient le travail déjà fait : les {ecoutes} écoutes sont toutes gardées. RNRT, où je n'ai trouvé aucun positif, servira à compter les fausses alertes.
""")

# ======================================================================== 8 · deux méthodes pour trouver des positifs
s = content(2, "Pour trouver des positifs, deux méthodes en concurrence", ["selection.py"])
YP, HP = 1.5, 3.72
for x in (0.6, 6.77):
    box(s, x, YP, 5.96, HP, PALER, radius=0.03)
# A · prototype : trois tranches de score
text(s, 0.82, YP + 0.08, 5.6, 0.62, [P(R("A  ", color=GOLD_DARK), "Un prototype de détecteur", size=17, bold=True, color=TEAL, after=0), P("Il note chaque enregistrement ; on tire au sort dans trois tranches de score.", size=12.5, color=MUTED, after=0)])
strates = [("Score haut", "beaucoup d'écoutes", 11, 8, 5, "un positif y compte pour peu", TEAL), ("Score moyen", "quelques écoutes", 22, 5, 1, "il compte davantage", "5FA397"), ("Score bas", "très peu d'écoutes", 33, 3, 0, "il compterait beaucoup", SAGE)]
y = YP + 0.8
for nom, quoi, n, tires, chant, poids, coul in strates:
    rangs_n = math.ceil(n / 11)
    h = {1: 0.66, 2: 0.74, 3: 0.92}[rangs_n]
    box(s, 0.78, y, 5.6, h, "FFFFFF", radius=0.06)
    box(s, 0.78, y + 0.07, 0.06, h - 0.14, coul)
    text(s, 0.97, y, 1.5, h, [P(nom, size=14, bold=True, after=0, line=0.92), P(quoi, size=11.5, color=MUTED, after=0, line=0.92)], anchor="m")
    pris = {round(i * n / tires) for i in range(tires)}
    vus = 0
    for i in range(n):
        c = "FFFFFF"
        if i in pris:
            c, vus = (GOLD if vus < chant else TEAL), vus + 1
        dot(s, 2.5 + (i % 11) * 0.225, y + (h - 0.25 * rangs_n) / 2 + 0.03 + (i // 11) * 0.25, 0.185, c, line=SAGE if i not in pris else c)
    text(s, 5.08, y, 1.25, h, P(poids, size=11.5, after=0, line=0.92), anchor="m")
    y += h + 0.07
for x, c, tt, ln in ((0.85, GOLD, "écouté, avec A. blanci", GOLD), (2.85, TEAL, "écouté, sans A. blanci", TEAL), (4.8, "FFFFFF", "pas écouté", SAGE)):
    dot(s, x, YP + HP - 0.27, 0.15, c, line=ln)
    text(s, x + 0.2, YP + HP - 0.32, 1.8, 0.25, P(tt, size=11, after=0), anchor="m")
# B · positive et negative mining : on part des sons connus et on écoute leurs voisins
text(s, 6.99, YP + 0.08, 5.6, 0.62, [P(R("B  ", color=GOLD_DARK), "Positive et negative mining", size=17, bold=True, color=TEAL, after=0), P("On part des sons déjà connus ; on écoute ceux qui leur ressemblent le plus.", size=12.5, color=MUTED, after=0)])
CX0, CY0, CW0, CH0 = 6.95, YP + 0.8, 3.5, 2.48
box(s, CX0, CY0, CW0, CH0, "FFFFFF", radius=0.04)
alea = random.Random(7)
foyers = [(7.95, YP + 1.53, GOLD, "chant connu"), (9.45, YP + 2.43, TERRA, "faux ami connu")]
places = [(x, y) for x, y, _, _ in foyers]
for x, y, c, _ in foyers:
    box(s, x - 0.62, y - 0.62, 1.24, 1.24, "FBEFD3" if c == GOLD else "F6DDD7", shape=MSO_SHAPE.OVAL)
while len(places) < 92:
    x, y = alea.uniform(CX0 + 0.14, CX0 + CW0 - 0.14), alea.uniform(CY0 + 0.14, CY0 + CH0 - 0.14)
    if all(math.hypot(x - a, y - b) > (0.24 if k < 2 else 0.19) for k, (a, b) in enumerate(places)):
        places.append((x, y))
for x, y in places[2:]:
    proche = next((c for a, b, c, _ in foyers if math.hypot(x - a, y - b) < 0.58), None)
    dot(s, x - 0.065, y - 0.065, 0.13, "FFFFFF", line=proche or SAGE)
    if proche:
        dot(s, x - 0.04, y - 0.04, 0.08, proche)
for x, y, c, _ in foyers:
    box(s, x - 0.15, y - 0.15, 0.3, 0.3, c, shape=MSO_SHAPE.STAR_5_POINT, line="FFFFFF")
for yy, c, fond, tt, d in ((CY0, GOLD_DARK, GOLD, "Positive mining", "les voisins d'un chant connu : de nouveaux chants d'A. blanci"), (CY0 + 1.27, TERRA, TERRA, "Negative mining", "les voisins d'un faux ami connu : les sons qui trompent le détecteur")):
    box(s, 10.57, yy, 2.0, 1.21, "FFFFFF", radius=0.06)
    box(s, 10.57, yy + 0.07, 0.06, 1.07, fond)
    text(s, 10.75, yy, 1.78, 1.21, [P(tt, size=14, bold=True, color=c, after=1), P(d, size=12, after=0, line=0.93)], anchor="m")
box(s, 7.0, YP + HP - 0.28, 0.17, 0.17, GOLD, shape=MSO_SHAPE.STAR_5_POINT)
text(s, 7.22, YP + HP - 0.32, 1.3, 0.25, P("son déjà connu", size=11, after=0), anchor="m")
dot(s, 8.5, YP + HP - 0.27, 0.15, "FFFFFF", line=GOLD)
dot(s, 8.535, YP + HP - 0.235, 0.08, GOLD)
text(s, 8.72, YP + HP - 0.32, 1.3, 0.25, P("voisin à écouter", size=11, after=0), anchor="m")
dot(s, 10.0, YP + HP - 0.27, 0.15, "FFFFFF", line=SAGE)
text(s, 10.22, YP + HP - 0.32, 1.3, 0.25, P("pas écouté", size=11, after=0), anchor="m")
# l'objectif, commun aux deux, et l'intervalle de confiance en mini graphique
b60, b30, b3 = wilson(54, 60), wilson(27, 30), wilson(3, 3)
YB, HB = 5.32, 1.2
box(s, 0.6, YB, 12.13, HB, DARK, radius=0.08)
text(s, 0.85, YB, 4.75, HB, [P(f"L'objectif : au moins {CIBLE} positifs dans le test", size=17, bold=True, color="FFFFFF", font="Cambria", after=2, line=0.95), P(f"Nous en avons {test_pos}, dont {pos_2026} en 2026.", size=14, color=GOLD, after=0)], anchor="m")
box(s, 5.75, YB + 0.07, 6.88, HB - 0.14, DARK2, radius=0.06, line=SAGE)
text(s, 5.93, YB + 0.09, 6.6, 0.25, P("Si le test mesure un rappel de ", R("90 %", bold=True, color=GOLD), ", où est le vrai rappel ? ", R("(intervalle de confiance à 95 %)", color=SAGE), size=12, color="FFFFFF", after=0), anchor="m")
XR, LR = 7.35, 4.9


def xr(v):
    return XR + LR * (v - 0.6) / 0.4


for g in (0.6, 0.7, 0.8, 0.9, 1.0):
    box(s, xr(g) - 0.004, YB + 0.38, 0.008, 0.52, GOLD if g == 0.9 else "3B5F54")
    text(s, xr(g) - 0.35, YB + 0.91, 0.7, 0.18, P(pct(g, 0), size=10.5, bold=g == 0.9, color=GOLD if g == 0.9 else SAGE, align="c", after=0), anchor="m")
for j, (n, (a, b)) in enumerate(((60, b60), (30, b30))):
    yy, c = YB + 0.39 + j * 0.26, GOLD if n == 60 else SAGE
    text(s, 5.93, yy, 1.2, 0.24, P(f"avec {n} positifs", size=12, bold=n == 60, color="FFFFFF", after=0), anchor="m")
    box(s, xr(a), yy + 0.1, xr(b) - xr(a), 0.045, c)
    for v in (a, b):
        box(s, xr(v) - 0.015, yy + 0.035, 0.03, 0.175, c)
    dot(s, xr(0.9) - 0.065, yy + 0.058, 0.13, "FFFFFF")
    text(s, xr(a) - 0.6, yy, 0.52, 0.24, P(pct(a, 0), size=12, bold=True, color="FFFFFF", align="r", after=0), anchor="m")
    text(s, xr(b) + 0.07, yy, 0.5, 0.24, P(pct(b, 0), size=12, bold=True, color="FFFFFF", after=0), anchor="m")
methode(s, 0.6, 6.57, 12.13, "schémas sans données. A : sondage à probabilités inégales (Horvitz et Thompson 1952). Intervalle de Wilson, qui suppose des chants indépendants.", h=0.3)
notes(s, f"""
Quand l'espèce est rare, un tirage au hasard ne trouve presque rien. Il faut donc aller chercher les positifs. J'ai deux méthodes, et je les mets en concurrence.
À gauche, la méthode A : un de nos prototypes note chaque enregistrement. On les range en trois tranches et on tire au sort dans les trois. Beaucoup dans les scores hauts, quelques-uns dans les scores bas. Comme on connaît la chance de tirage de chacun, on peut corriger le calcul du rappel.
Son défaut, à dire à l'oral : le test dépend du prototype qui l'a tiré. Les chants qu'il rate ne sont représentés que par quelques écoutes, qui pèsent très lourd.
À droite, la méthode B : pas de détecteur. On part des sons qu'on connaît déjà. Chaque rond est un son, et deux ronds proches se ressemblent pour l'encodeur. Le positive mining prend les voisins d'un chant connu, pour trouver de nouveaux chants. Le negative mining prend les voisins d'un faux ami connu, c'est-à-dire d'un son qu'on confond avec A. blanci. Cela donne un test avec des cas faciles à confondre, donc un test exigeant.
Son défaut à elle : on ne trouve que des chants qui ressemblent à ceux qu'on a déjà. Un chant lointain, ou un chant différent, reste invisible, et le rappel mesuré est trop beau. Une parade : tirer aussi au sort, à chances connues, quelques sons loin des étoiles.
Pour les départager : le même nombre d'écoutes d'essai pour chacune, et on compte les positifs trouvés, et sur combien de points d'écoute.
En bas, l'objectif est le même pour les deux : au moins {CIBLE} positifs. Pourquoi 60 ? Regardez le petit graphique. Supposons que le détecteur trouve neuf chants sur dix dans le test : le point blanc, 90 %. Ce chiffre dépend des chants qu'on a tirés. Le vrai rappel, celui qu'on aurait sur tous les chants du terrain, est quelque part dans la barre. Avec 60 positifs, il est entre {pct(b60[0], 0)} et {pct(b60[1], 0)}. Avec 30, entre {pct(b30[0], 0)} et {pct(b30[1], 0)}. Avec nos 3 positifs de 2026, même si on les trouve tous, il serait entre {pct(b3[0], 0)} et 100 %.
Si on vous demande : c'est un intervalle de confiance à 95 % autour du rappel mesuré sur le test, calculé par la méthode de Wilson. Il suppose des chants indépendants. Si beaucoup viennent du même point d'écoute, l'incertitude réelle est plus grande : il faut 60 positifs, mais répartis sur le plus de points d'écoute possible.
""")

# ======================================================================== transition
transition(3, "Les écoutes sont prêtes. Comment juger un détecteur sans se tromper soi-même ?", "Supposons que les écoutes soient faites. Comment juger un détecteur honnêtement, sans se laisser flatter par un bon chiffre ?")

# ======================================================================== 9 · validation croisée et jeu de test gelé
s = content(3, "La validation croisée choisit la méthode, le jeu de test gelé juge le modèle")
FORETS = [
    ("Kaw : un seul continuum", "Kaw", [("Kaw", "2023", "Kaw"), ("Trésor", "2023", "Tresor"), ("CDR", "déc. 2025", "CDR"), ("Patawa Est", "févr. 2026", "PatawaEst"), ("Patawa O.", "janv. 2026", "PatawaOuest")]),
    ("Molokoï", "Molokoï", [("Molokoï", "2023", "Molokoi")]),
    ("Mataroni", "Mataroni", [("Mataroni", "janv. 2026", "Mataroni")]),
]
assert sum(len(c) for _, _, c in FORETS) == 7 and sum(LOTS[cle]["pos"] for _, _, c in FORETS for _, _, cle in c) == ent_pos
XC, PC, WC9, EF = 1.98, 0.867, 0.79, 0.12
box(s, 0.6, 1.62, 7.75, 4.86, PALER, radius=0.02)
text(s, 0.82, 1.72, 7.35, 0.95, [
    P("La validation croisée : et dans une autre forêt ?", size=17, bold=True, color=TEAL, after=2),
    P(R("Tours 1 à 3 : ", bold=True), "on apprend sur deux forêts, on juge sur la troisième. On garde la méthode la meilleure.", size=13, after=1, line=0.95),
    P(R("Tour 4 : ", bold=True, color=TEAL), "avec cette méthode, le modèle final apprend sur toutes les forêts.", size=13, after=0, line=0.95)])
for x, c, tt in ((0.82, "7FB5AB", "on apprend dessus"), (2.75, GOLD, "forêt écartée : on juge dessus")):
    box(s, x, 2.72, 0.24, 0.16, c, radius=0.15)
    text(s, x + 0.32, 2.65, 3.0, 0.3, P(tt, size=12.5, after=0), anchor="m")
YT, PT, HT = 3.83, 0.46, 0.36
pos_foret, x = [], XC
for f, (titre, _, camps) in enumerate(FORETS):
    wf = len(camps) * PC - (PC - WC9)
    box(s, x, 3.03, wf, 0.28, TEAL, radius=0.2)
    text(s, x, 3.03, wf, 0.28, P(titre, size=12, bold=True, color="FFFFFF", align="c", after=0), anchor="m")
    for c, (nom, quand, _) in enumerate(camps):
        xc = x + c * PC
        lignes = [P(quand, size=10.5, color=MUTED, align="c", after=0, line=0.9)]
        if len(camps) > 1:
            lignes.insert(0, P(nom, size=11, bold=True, align="c", after=0, line=0.9))
        text(s, xc - 0.04, 3.37, WC9 + 0.08, 0.4, lignes, anchor="m")
        for tour in range(3):
            box(s, xc, YT + tour * PT, WC9, HT, GOLD if tour == f else "7FB5AB", radius=0.12)
        box(s, xc, 5.46, WC9, 0.34, "7FB5AB", radius=0.12)
    detail = [LOTS[cle]["pos"] for _, _, cle in camps]
    pos_foret.append(sum(detail))
    runs = [R(str(sum(detail)), bold=True, size=17, color=INK)]
    if len(detail) > 1:
        runs.append(R("   soit " + " + ".join(map(str, detail)), size=11.5, color=MUTED))
    text(s, x, 5.98, wf, 0.38, P(*runs, align="c", after=0), anchor="m")
    x += wf + EF
for tour, (_, court, _) in enumerate(FORETS):
    text(s, 0.82, YT + tour * PT, 1.14, HT, [P(f"tour {tour + 1}", size=12, bold=True, after=0, line=0.88), P(f"sans {court}", size=11, color=MUTED, after=0, line=0.88)], anchor="m")
box(s, 0.72, 5.38, 7.53, 0.5, None, radius=0.15, line=TEAL, lw=1.75)
text(s, 0.82, 5.4, 1.15, 0.46, [P("tour 4", size=13, bold=True, color=TEAL, after=0, line=0.9), P("modèle final", size=12, bold=True, color=TEAL, after=0, line=0.9)], anchor="m")
text(s, 0.82, 5.98, 1.15, 0.38, P("extraits positifs", size=11, color=MUTED, after=0), anchor="m")
# à droite, le jeu de test gelé : un rond par point d'écoute mis de côté
XT = 8.75
GELE = [*FORETS[0][2][:4], ("Patawa Ouest", "janv. 2026", "PatawaOuest"), ("RNRT", "févr. 2026", "RNRT"), *FORETS[1][2], *FORETS[2][2]]
n_gele = sum(TEST[cle]["points"] for _, _, cle in GELE)
box(s, XT, 1.62, 3.98, 4.86, DARK, radius=0.03)
box(s, XT + 0.3, 1.8, 0.28, 0.34, None, shape=MSO_SHAPE.OVAL, line=GOLD, lw=2.5)
box(s, XT + 0.22, 1.97, 0.44, 0.34, GOLD, radius=0.15)
text(s, XT + 0.85, 1.74, 3.0, 0.62, P("Le jeu de test gelé", size=19, bold=True, color="FFFFFF", font="Cambria", after=0), anchor="m")
text(s, XT + 0.22, 2.43, 3.6, 0.62, P(R(f"{n_gele} points d'écoute", bold=True, color=GOLD), " mis de côté avant de commencer. Aucun tour ne les utilise.", size=13.5, color="FFFFFF", after=0, line=0.95))
y = 3.16
for nom, _, cle in GELE:
    n = TEST[cle]["points"]
    rangs_n = math.ceil(n / 16)
    h = 0.265 if rangs_n == 1 else 0.36
    text(s, XT + 0.22, y, 1.2, h, P(nom, size=12, color="FFFFFF", after=0), anchor="m")
    for i in range(n):
        dot(s, XT + 1.4 + (i % 16) * 0.125, y + h / 2 - rangs_n * 0.0625 + (i // 16) * 0.125 + 0.01, 0.1, GOLD)
    text(s, XT + 3.4, y, 0.4, h, P(str(n), size=13, bold=True, color="FFFFFF", align="r", after=0), anchor="m")
    y += h
box(s, 8.27, 5.5, 0.6, 0.26, GOLD, shape=MSO_SHAPE.RIGHT_ARROW)
box(s, XT + 0.14, 5.47, 3.7, 0.84, GOLD, radius=0.1)
text(s, XT + 0.28, 5.47, 3.42, 0.84, [P("Le modèle final y passe une seule fois", size=14, bold=True, color=DARK, after=0, line=0.95), P("de nouveaux endroits, dans des forêts connues", size=12.5, color=DARK, after=0, line=0.95)], anchor="m")
methode(s, 0.6, 6.57, 12.13, "un rond = un point d'écoute du test. Limite : " + f"avec 20 positifs dans une forêt, un rappel mesuré de 90 % peut cacher {pct(wilson(18, 20)[0], 0)} à {pct(wilson(18, 20)[1], 0)} (Wilson, 95 %).", h=0.3)
notes(s, f"""
Comment juger un modèle ? En deux temps, avec deux jeux de données différents.
À gauche, la validation croisée. Une colonne, c'est une campagne, et je les ai regroupées par forêt. Une ligne, c'est un tour. À chaque tour, j'écarte une forêt entière, en or. Le modèle apprend sur les deux autres, en vert, et je regarde s'il se débrouille dans une forêt qu'il n'a jamais entendue. Trois forêts, donc trois tours.
Pourquoi par forêt, et pas par campagne ? Pour deux raisons. D'abord, Kaw, Trésor, CDR et Patawa forment un seul continuum : écarter CDR en gardant Kaw ne serait pas vraiment une forêt nouvelle. Ensuite, certaines campagnes ont un positif ou zéro, on ne peut rien y mesurer. Par forêt, il y en a {pos_foret[0]} à Kaw, {pos_foret[1]} à Molokoï, {pos_foret[2]} à Mataroni : chaque tour dit quelque chose.
Ces trois tours ne jugent pas un modèle, ils comparent des méthodes : quel encodeur, quelle tête, quels réglages.
Le tour 4, c'est le modèle final. La méthode est choisie, je n'écarte plus rien : il apprend sur toutes les forêts.
Mais alors, sur quoi le juger ? Il a tout entendu. C'est le rôle du jeu de test gelé, à droite. Ce sont {n_gele} points d'écoute mis de côté avant de commencer. Chaque rond est un enregistreur. Aucun des tours ne les a utilisés. Il y en a dans chaque campagne. RNRT, lui, n'est que dans le test : aucun de ses points d'écoute n'a servi à apprendre.
Le modèle final y passe une seule fois, à la fin. Cela mesure ce qu'il vaut à de nouveaux endroits, dans des forêts qu'il connaît. Ce qu'il vaudrait dans une forêt nouvelle, c'est la validation croisée qui le dit. J'annoncerai les deux chiffres. Pourquoi une seule fois ? Parce que si j'essaie vingt modèles sur le test et que je garde le meilleur, son score est un peu dû à la chance.
La limite : 20 à 25 positifs par forêt, c'est encore peu. Un rappel mesuré de 90 % sur 20 positifs veut dire un vrai rappel entre {pct(wilson(18, 20)[0], 0)} et {pct(wilson(18, 20)[1], 0)}. Et trois forêts, cela reste trois essais. C'est pour ça qu'il faut trouver d'autres positifs.
Si on vous demande : « en apprenant sur toutes les forêts, ne perd-on pas la généralisation ? » Non. Écarter une forêt sert à mesurer la généralisation, pas à la créer. Ce qui aide le modèle, c'est d'avoir entendu des forêts variées. Les trois tours disent ce que vaut la recette ; une fois choisie, je la refais avec tous les ingrédients, sans plus rien régler. C'est la pratique standard (Hastie, Tibshirani et Friedman, The Elements of Statistical Learning, paragraphe 7.10).
Si on vous demande : « que faire si le score chute sur un tour ? » D'abord regarder combien il y a de positifs : avec 10 positifs, 9 trouvés veut dire un vrai rappel entre {pct(wilson(9, 10)[0], 0)} et {pct(wilson(9, 10)[1], 0)}. Puis voir si c'est le seuil qui est mal placé ou le modèle qui ne reconnaît pas les chants. Puis vérifier que ce n'est pas le manque d'exemples : écarter Mataroni retire {LOTS['Mataroni']['pos']} des {ent_pos} positifs. Enfin, réécouter les erreurs. Le remède, c'est d'annoter plus de sons de ce type, pas de régler le modèle pour ce tour.
Si on vous demande : « pourquoi ne pas écarter seulement Mataroni ? » C'est déjà le tour 3. Mais c'est un seul essai : on ne saurait pas si le résultat tient au modèle ou à Mataroni.
""")

# ======================================================================== 10 · seuil
s = content(3, "Le seuil de décision ne se règle pas une fois pour toutes")
GX, GW, NB, SEUIL = 1.15, 7.65, 70, 0.5
box(s, 0.6, 1.62, 8.55, 4.88, PALER, radius=0.02)


SANS_A = scores_tires([(0.7, 3, 13), (0.3, 5, 10)], 1300, 1)
AVEC_A = scores_tires([(0.75, 13, 5), (0.25, 8, 5)], 700, 2)
SANS_B = scores_tires([(0.75, 2.4, 15), (0.25, 4, 12)], 1300, 3)
AVEC_B = scores_tires([(0.65, 11, 9), (0.35, 8, 9)], 700, 4)


def manques(scores):
    return sum(v < SEUIL for v in scores) / len(scores)


for x, c, tt in ((1.2, "8FA79B", "fenêtre sans l'espèce"), (3.15, GOLD, "chant trouvé"), (4.55, TERRA, "chant manqué")):
    box(s, x, 1.77, 0.16, 0.16, c)
    text(s, x + 0.22, 1.7, 1.7, 0.3, P(tt, size=12.5, after=0), anchor="m")
for k, (nom, dit, coul, sans, avec) in enumerate((
        ("Campagne A : le seuil est réglé ici", "presque tous les chants sont trouvés", TEAL, SANS_A, AVEC_A),
        ("Campagne B : un autre fond sonore", "près de la moitié des chants sont manqués", TERRA, SANS_B, AVEC_B))):
    base, haut = 3.92 + k * 2.1, 1.42
    text(s, GX + 0.12, base - 1.83, 4.6, 0.3, P(nom, size=14, bold=True, after=0), anchor="m")
    histogramme(s, GX, base, GW, haut, NB, sans, avec, SEUIL)
    box(s, GX, base, GW, 0.015, INK)
    box(s, GX - 0.015, base - haut - 0.05, 0.015, haut + 0.065, INK)
    for g in range(0, 11, 2):
        x = GX + GW * g / 10
        box(s, x, base, 0.012, 0.05, INK)
        text(s, x - 0.3, base + 0.05, 0.6, 0.2, P(fr(g / 10, 1), size=10.5, color=MUTED, align="c", after=0), anchor="m")
    xs = GX + GW * SEUIL
    box(s, xs - 0.012, base - 1.55, 0.025, 1.55, INK)
    chip(s, xs - 0.5, base - 1.78, 1.0, 0.25, "seuil : 0,5", INK, size=11)
    text(s, xs + 0.62, base - 1.83, 3.3, 0.3, P(dit, size=13, bold=True, color=coul, align="l", after=0), anchor="m")
    axe = text(s, 0.02, base - 0.82, 1.9, 0.22, P("nombre de fenêtres", size=11, color=MUTED, align="c", after=0), anchor="m")
    axe.rotation = -90
text(s, GX, 6.24, GW, 0.24, P("score donné par le détecteur à chaque fenêtre de son (0 : sûrement pas l'espèce, 1 : sûrement l'espèce)", size=11.5, color=MUTED, align="c", after=0), anchor="m")
for y, h, tt, d, c, bar in ((1.62, 1.5, "Un score n'est pas une probabilité", "Il dépend du site, de la saison, du bruit. Un bon seuil ici peut être mauvais ailleurs.", TEAL, TEAL),
                            (3.25, 1.5, "Je mesurerai ce que coûte le transfert", "Rappel avec un seuil réglé ailleurs, face au meilleur seuil possible.", TEAL, TEAL),
                            (4.88, 1.62, "Une prospection peut s'en passer", "On écoute les meilleurs scores de chaque point d'écoute, quel que soit leur niveau.", GOLD_DARK, GOLD)):
    card(s, 9.35, y, 3.38, h, [P(tt, size=15, bold=True, color=c, after=3, line=0.92), P(d, size=13, after=0, line=0.95)], bar=bar, pad=0.24, anchor="m")
methode(s, 0.6, 6.57, 12.13, "schéma, sans données ; les fenêtres sans l'espèce sont en réalité bien plus nombreuses. Wood et Kahl (2024) pour les scores de BirdNET.", h=0.3)
assert manques(AVEC_A) < 0.08 and 0.42 < manques(AVEC_B) < 0.5, (manques(AVEC_A), manques(AVEC_B))
notes(s, """
Un point que je croyais simple et qui ne l'est pas : le seuil. Un détecteur donne un score à chaque fenêtre de son. Au-dessus du seuil, on dit que l'espèce est là.
Comment lire ces graphiques. De gauche à droite, le score, de zéro à un. En hauteur, le nombre de fenêtres qui ont reçu ce score. La bosse grise, ce sont les fenêtres sans l'espèce : elles ont des scores bas. La bosse de droite, ce sont les chants. Les barres sont transparentes : là où les deux se mélangent, on voit les deux. Et le gris à droite du seuil, ce sont les fausses alertes.
En haut, la campagne sur laquelle j'ai réglé le seuil. Presque tous les chants, en or, sont au-dessus. En bas, une autre campagne. Le fond sonore est différent, et tous les scores ont glissé vers la gauche. Le seuil, lui, n'a pas bougé. En rouge, tous les chants qu'on rate : près de la moitié. Le détecteur n'est pas devenu mauvais, les deux bosses sont toujours bien séparées. C'est le seuil qui n'est plus au bon endroit.
C'est un schéma : je ne sais pas encore si cet effet est fort chez nous. Je le mesurerai avec la validation croisée. Je règle le seuil sur deux forêts, je regarde le rappel sur celle qui est écartée, et je le compare au meilleur seuil possible.
La bonne nouvelle, c'est qu'une prospection peut s'en passer. La question est : est-ce que l'espèce est à ce point d'écoute ? On écoute ses meilleurs scores. S'ils sont tous bas, quelques écoutes suffisent pour lever le doute.
""")

# ======================================================================== 10 bis · tableau d'analyse des modèles
# Maquette : toutes les valeurs sont inventées, et la diapo le dit deux fois.
s = content(3, "Un tableau de bord pour comprendre chaque modèle, pas seulement le noter")
chip(s, 9.63, 0.4, 3.1, 0.32, "MAQUETTE : valeurs inventées", GOLD, color=DARK, size=11.5)
box(s, 0.6, 1.5, 12.13, 5.02, "EAF2ED", radius=0.015, line=SAGE)
box(s, 0.6, 1.5, 12.13, 0.46, DARK, radius=0.1)
text(s, 0.82, 1.5, 3.0, 0.46, P("Analyse de modèle", size=15, bold=True, color="FFFFFF", font="Cambria", after=0), anchor="m")
for x, w, a, b in ((3.75, 2.0, "Espèce", "A. blanci"), (5.85, 2.1, "Modèle", "version testée"), (8.05, 2.35, "Données", "forêt écartée"), (10.5, 2.1, "Durée", "fenêtre, 2 min")):
    box(s, x, 1.58, w, 0.3, DARK2, radius=0.25)
    text(s, x + 0.12, 1.58, w - 0.2, 0.3, P(R(f"{a} ", color=SAGE), R(b, bold=True, color="FFFFFF"), R("  ▾", color=GOLD), size=11, after=0), anchor="m")


def panneau(x, y, w, h, titre):
    box(s, x, y, w, h, "FFFFFF", radius=0.04)
    text(s, x + 0.14, y + 0.05, w - 0.25, 0.26, P(titre, size=12, bold=True, color=TEAL, after=0), anchor="m")


# indicateurs
for j, (nom, v, d, c) in enumerate((("Précision moyenne (AP)", "0,71", "0,62 à 0,79", TEAL), ("Rappel", "84 %", "73 à 91 %", TEAL), ("Précision", "66 %", "57 à 74 %", TEAL), ("Fausses alertes", "1,8 / h", "au site sans positif", TERRA), ("Coût du seuil transféré", "− 11 pts", "de rappel", GOLD_DARK))):
    x = 0.72 + j * 2.4
    box(s, x, 2.06, 2.29, 0.84, "FFFFFF", radius=0.07)
    text(s, x + 0.14, 2.09, 2.1, 0.26, P(nom, size=11, color=MUTED, after=0), anchor="m")
    text(s, x + 0.14, 2.35, 2.1, 0.5, P(R(v, bold=True, size=21, color=c, font="Cambria"), R(f"   {d}", size=10.5, color=MUTED), after=0), anchor="m")
# courbe précision-rappel
panneau(0.72, 3.0, 2.75, 1.72, "Précision et rappel")
gx, gy, gw, gh = 1.12, 4.42, 2.15, 1.0
box(s, gx, gy, gw, 0.012, MUTED)
box(s, gx, gy - gh, 0.012, gh, MUTED)
courbe = [(i / 24, 0.98 - 0.12 * (i / 24) - 0.7 * (i / 24) ** 6) for i in range(25)]
ligne(s, [(gx + gw * a, gy - gh * b) for a, b in courbe], TEAL, 2.5)
ligne(s, [(gx + gw * a, gy - gh * max(b - 0.16 - 0.15 * a, 0.02)) for a, b in courbe], SAGE, 1.75)
a, b = courbe[20]
dot(s, gx + gw * a - 0.07, gy - gh * b - 0.07, 0.14, GOLD, line="FFFFFF")
text(s, gx, gy + 0.03, gw, 0.22, P("rappel", size=10, color=MUTED, align="c", after=0), anchor="m")
text(s, gx + 0.1, gy - 0.5, 1.5, 0.42, [P(R("● ", color=TEAL), "ce modèle", size=10, after=0), P(R("● ", color=SAGE), "BlanciNet", size=10, after=0)], anchor="m")
# distribution des scores
panneau(3.57, 3.0, 4.35, 1.72, "Distribution des scores")
sx, sw, sn = 3.75, 4.0, 60
histogramme(s, sx, 4.42, sw, 1.05, sn, SANS_A, AVEC_A, 0.5)
box(s, sx, 4.42, sw, 0.012, MUTED)
box(s, sx + sw * 0.5 - 0.01, 3.32, 0.02, 1.1, INK)
text(s, sx, 4.45, sw, 0.22, P("score : 0 à gauche, 1 à droite ; trait noir : seuil", size=10, color=MUTED, align="c", after=0), anchor="m")
# rappel par campagne
panneau(8.02, 3.0, 4.6, 1.72, "Rappel par forêt écartée")
for j, (nom, v, lo, hi) in enumerate((("Kaw", 0.88, 0.7, 0.96), ("Molokoï", 0.85, 0.64, 0.95), ("Mataroni", 0.67, 0.47, 0.82))):
    y = 3.42 + j * 0.4
    text(s, 8.16, y, 1.25, 0.28, P(nom, size=11, after=0), anchor="m")
    box(s, 9.4, y + 0.05, 2.5, 0.18, PALE)
    box(s, 9.4, y + 0.05, 2.5 * v, 0.18, TEAL if v > 0.75 else TERRA)
    box(s, 9.4 + 2.5 * lo, y + 0.13, 2.5 * (hi - lo), 0.02, INK)
    text(s, 11.98, y, 0.6, 0.28, P(pct(v, 0), size=11.5, bold=True, after=0), anchor="m")
# par point d'écoute
panneau(0.72, 4.82, 3.75, 1.6, "Par point d'écoute et par enregistreur")
alea = random.Random(3)
for i in range(48):
    v = alea.random()
    c = "D3E0D9" if v < 0.45 else "7FB5AB" if v < 0.75 else TEAL if v < 0.93 else TERRA
    box(s, 0.88 + (i % 12) * 0.287, 5.16 + (i // 12) * 0.235, 0.25, 0.2, c, radius=0.15)
text(s, 0.86, 6.12, 3.5, 0.26, P(R("■ ", color=TEAL), "tout trouvé  ", R("■ ", color="7FB5AB"), "en partie  ", R("■ ", color=TERRA), "se trompe  ", R("■ ", color="D3E0D9"), "sans chant", size=10.5, after=0), anchor="m")
# cas particuliers
panneau(4.57, 4.82, 3.75, 1.6, "Cas particuliers : rappel")
for j, (nom, v) in enumerate((("chant proche", 0.97), ("chant lointain", 0.58), ("sous la pluie", 0.41), ("en chœur", 0.88))):
    y = 5.15 + j * 0.3
    text(s, 4.71, y, 1.2, 0.27, P(nom, size=11, after=0), anchor="m")
    box(s, 5.9, y + 0.05, 1.7, 0.17, PALE)
    box(s, 5.9, y + 0.05, 1.7 * v, 0.17, TEAL if v > 0.75 else GOLD if v > 0.5 else TERRA)
    text(s, 7.68, y, 0.6, 0.27, P(pct(v, 0), size=11.5, bold=True, after=0), anchor="m")
# à réécouter
panneau(8.42, 4.82, 4.2, 1.6, "À réécouter : ses pires erreurs")
for j, (c, nom, d, v) in enumerate(((TERRA, "chant manqué", "Mataroni, 06:30", "0,12"), (TERRA, "chant manqué", "Kaw, 17:00, pluie", "0,19"), (GOLD, "fausse alerte", "RNRT, insecte", "0,93"), (GOLD, "fausse alerte", "CDR, autre grenouille", "0,88"))):
    y = 5.15 + j * 0.3
    dot(s, 8.57, y + 0.03, 0.21, c)
    text(s, 8.585, y + 0.03, 0.21, 0.21, P("▶", size=7, color="FFFFFF", align="c", after=0), anchor="m")
    text(s, 8.88, y, 3.2, 0.27, P(R(nom, bold=True), R(f"  {d}", color=MUTED), size=11, after=0), anchor="m")
    text(s, 11.98, y, 0.6, 0.27, P(v, size=11.5, bold=True, after=0), anchor="m")
methode(s, 0.6, 6.57, 12.13, "un template : le même tableau pour chaque modèle, chaque espèce, chaque projet. Les intervalles se calculent par point d'écoute entier.", h=0.3)
notes(s, """
Voilà ce vers quoi je veux aller. Attention, c'est une maquette : toutes les valeurs sont inventées, il n'y a aucun résultat ici.
L'idée : une note unique ne suffit pas. Deux modèles peuvent avoir le même score et se tromper sur des choses très différentes. Je veux pouvoir comprendre un modèle, pas seulement le classer.
En haut, on choisit l'espèce, le modèle, les données. Puis l'étude globale : les grandes mesures, chacune avec sa marge d'erreur. Le rappel, la part des chants retrouvés. La précision, la part de vraies détections parmi ses alertes. Les fausses alertes par heure sur un site sans l'espèce. Et ce que coûte un seuil réglé ailleurs.
Au milieu, les courbes. La précision face au rappel, comparée à BlanciNet. La distribution des scores, celle de la diapo d'avant. Et le rappel forêt par forêt : c'est là qu'on voit si le modèle généralise.
En bas, l'étude fine. Chaque petit carré est un point d'écoute, donc un enregistreur : on repère tout de suite celui où le modèle se trompe. Puis les cas particuliers : un chant lointain, sous la pluie, en chœur. Et enfin ses pires erreurs, à réécouter d'un clic.
Je veux en faire un template : le même tableau pour chaque modèle, chaque espèce et chaque projet. C'est ce qui permettra de comparer des détecteurs de façon équitable, même après mon stage.
""")

# ======================================================================== transition
transition(4, "On sait juger un détecteur. Comment le rendre meilleur ?", "Une fois qu'on sait juger, on peut essayer des idées et voir si elles aident vraiment. J'en ai deux.")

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
card(s, 8.3, 3.82, 4.43, 2.7, [
    P("Comment je l'essaierai", size=16, bold=True, color=TEAL, after=3),
    puce("Entre le stock d'embeddings et la tête : le stock n'est jamais modifié.", size=12.5, after=2.5, line=0.94),
    puce("Une nouvelle tête apprise sur les embeddings transformés.", size=12.5, after=2.5, line=0.94),
    puce("La méthode classique tourne à côté, pour comparer.", size=12.5, after=2.5, line=0.94),
    puce("Variantes : diviser aussi par la dispersion, ou donner la moyenne à la tête comme une information en plus. Plein de possibilités s'offrent à nous.", size=12.5, after=0, line=0.94),
])
methode(s, 0.6, 6.58, 12.13, "jugée par la validation croisée entre forêts. Limite : gain pas encore mesuré ; on suppose que chant et fond s'additionnent dans l'embedding.", h=0.3)
notes(s, """
Maintenant, deux pistes pour améliorer le détecteur. La première s'appelle l'arithmétique d'embedding.
Un embedding, c'est la liste de nombres que l'encodeur tire d'une fenêtre de son. Ici je l'ai dessinée avec huit barres, en vrai il y en a plus de mille. Dans cette liste, le chant et le fond sonore du lieu sont mélangés.
L'idée : pour chaque point d'écoute, je calcule l'embedding moyen. C'est son fond habituel : le ruisseau, les insectes. Et je le soustrais à chaque fenêtre. Ce qui reste, c'est ce qui change par rapport à d'habitude. Si la grenouille se met à chanter, ça devrait ressortir.
Pourquoi c'est important chez nous ? Parce qu'A. blanci chante au bord des cours d'eau. Le détecteur pourrait apprendre le bruit du ruisseau au lieu du chant.
La question, c'est quelle moyenne soustraire. J'en garde deux : celle de la campagne et celle du point d'écoute. J'écarte la moyenne de la journée, de la même heure ou de l'enregistrement, parce que l'espèce chante à heures régulières et parfois sans arrêt : on retirerait le chant avec le fond.
Le cas difficile, c'est un point d'écoute où elle chante beaucoup. Là, la moyenne contient le chant. C'est pour ça que la méthode classique tourne toujours à côté.
Si on vous demande : une valeur peut devenir négative après la soustraction, et ce n'est pas un problème.
Et il faut réapprendre la tête sur ces nouveaux embeddings. L'ancien modèle ne classerait pas mieux les fenêtres d'un même point d'écoute, puisqu'elles sont toutes décalées de la même façon.
Si on vous demande ce que veut dire « diviser par la dispersion » : soustraire la moyenne dit de combien chaque nombre de l'embedding s'écarte de son habitude. La dispersion, l'écart-type, dit si cet écart est banal ou rare à cet endroit. Un nombre qui bouge tout le temps à cause du ruisseau, un petit écart ne veut rien dire. Un nombre d'habitude stable, le même petit écart est remarquable. Diviser met tout à la même échelle. Le risque : là où l'espèce chante souvent, le chant fait partie de l'habitude, et on l'atténue.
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
                (6.77, "La règle", "jamais dans le test ; gardée si elle aide sur la forêt écartée")):
    text(s, x, 6.08, 5.96, 0.45, P(R(f"{t} : ", bold=True, color=TEAL), d, size=13, after=0, line=0.93), anchor="m")
methode(s, 0.6, 6.58, 12.13, "jugée par la validation croisée entre forêts. Limite : un positif fabriqué n'ajoute pas de nouvel individu chanteur, seulement un nouveau fond.", h=0.3)
notes(s, f"""
Deuxième piste : l'augmentation de données. C'est fabriquer des exemples d'entraînement en plus.
Le problème, c'est que nous avons {positifs} écoutes positives, et que {pos_2023} viennent de six stations de 2023. Le détecteur entend donc presque toujours le chant sur les mêmes fonds sonores.
L'idée est de lui montrer le même chant sur d'autres fonds. Il y a deux façons.
La première, dans les embeddings, c'est la suite de la diapo précédente. Je prends un chant enregistré au ruisseau 1, je retire le fond du ruisseau 1, j'ajoute celui du ruisseau 2. J'obtiens à peu près ce qu'on aurait entendu si la grenouille avait chanté là-bas. C'est gratuit, mais approximatif.
La deuxième, dans le son. Je superpose un chant propre à un enregistrement d'une autre campagne où l'espèce n'est pas, à plusieurs volumes, comme si elle était plus ou moins loin. Puis je passe ce mélange dans l'encodeur. C'est plus fidèle, parce que les sons s'additionnent vraiment dans l'air.
La règle est stricte : ces exemples fabriqués servent à apprendre, jamais à tester. Et on ne les garde que s'ils améliorent le résultat sur la forêt écartée.
""")

# ======================================================================== transition
transition(5, "Tout ne se fera pas en même temps. Par quoi commencer ?", "Cela fait beaucoup de choses. Je termine par l'ordre dans lequel je les prends.")

# ======================================================================== 13 · suite
s = content(5, "La suite : quatre priorités, et des idées gardées pour plus tard")
box(s, 0.6, 1.65, 12.13, 0.36, TEAL, radius=0.2)
text(s, 0.6, 1.65, 12.13, 0.36, P("EN PRIORITÉ, DÈS JANVIER", size=13, bold=True, color="FFFFFF", align="c", after=0), anchor="m")
priorites = [
    ("Connaître les données", "La fin de l'étude sur ce qui fait que deux sons se ressemblent.", "un découpage justifié"),
    ("Plan d'annotation v2", "Compléter le jeu de test, en départageant les deux méthodes pour trouver des positifs.", "un test qui mesure 2026"),
    ("Apprentissage actif", "Le détecteur propose les sons sur lesquels il hésite, je les écoute, il réapprend.", "un meilleur entraînement"),
    ("Évaluation des modèles", "Validation croisée entre forêts, jeu de test gelé, et le tableau de bord qui réunit tout.", "un template réutilisable"),
]
for j, (nom, d, but) in enumerate(priorites):
    x = 0.6 + j * 3.08
    box(s, x, 2.13, 2.89, 2.42, PALER, radius=0.05)
    box(s, x, 2.13, 2.89, 0.07, TEAL)
    dot(s, x + 0.2, 2.36, 0.46, GOLD)
    text(s, x + 0.2, 2.36, 0.46, 0.46, P(str(j + 1), size=17, bold=True, color=DARK, font="Cambria", align="c", after=0), anchor="m")
    text(s, x + 0.78, 2.3, 2.05, 0.6, P(nom, size=16, bold=True, color=TEAL, after=0, line=0.9), anchor="m")
    text(s, x + 0.2, 2.98, 2.55, 1.0, P(d, size=13.5, after=0, line=0.95))
    text(s, x + 0.2, 4.05, 2.55, 0.4, P(R("→  ", color=GOLD_DARK, bold=True), R(but, bold=True, color=GOLD_DARK), size=13, after=0), anchor="m")
    if j < 3:
        arrow(s, x + 2.9, 3.35, x + 3.07, 3.35, width=1.75)
box(s, 0.6, 4.78, 12.13, 0.36, PALE, radius=0.2)
text(s, 0.6, 4.78, 12.13, 0.36, P("EN TÊTE POUR PLUS TARD", size=13, bold=True, color=MUTED, align="c", after=0), anchor="m")
plus_tard = [
    ("Arithmétique d'embedding", "Retirer le fond sonore pour faire ressortir le chant."),
    ("Augmentation de données", "Montrer le même chant sur d'autres fonds sonores."),
    ("Nouvelles forêts", "Regarder où tombe un nouveau jeu de données sur la carte des sons, avant d'y lancer le détecteur."),
]
for j, (nom, d) in enumerate(plus_tard):
    x = 0.6 + j * 4.11
    box(s, x, 5.26, 3.91, 1.2, "FFFFFF", radius=0.07, line=SAGE, lw=1.25)
    text(s, x + 0.22, 5.26, 3.5, 1.2, [P(nom, size=15.5, bold=True, after=2), P(d, size=13, color=MUTED, after=0, line=0.95)], anchor="m")
notes(s, """
Pour finir, l'ordre dans lequel je prends les choses. Je reviens le 4 janvier et mon stage se termine le 14 mars.
En priorité, quatre sujets, et chacun prépare le suivant.
Un, connaître les données : la fin de l'étude sur ce qui fait que deux sons se ressemblent. C'est ce qui justifiera le découpage.
Deux, le plan d'annotation v2 : compléter le jeu de test, en départageant les deux méthodes pour trouver des positifs. Il me faut un test qui mesure vraiment quelque chose sur 2026.
Trois, l'apprentissage actif : le détecteur me propose les sons sur lesquels il hésite, je les écoute, et il réapprend. C'est la façon la plus rentable d'utiliser mes heures d'écoute.
Quatre, l'évaluation des modèles : la validation croisée, le test final, et le tableau de bord qui réunit tout.
Et je garde trois idées pour plus tard, quand je saurai mesurer si elles aident : l'arithmétique d'embedding, l'augmentation de données, et la carte des sons pour anticiper ce que vaudra le détecteur dans une forêt nouvelle.
Merci. Je vous écoute.
""")

SORTIE.parent.mkdir(parents=True, exist_ok=True)
prs.save(SORTIE)
print(f"{SORTIE} : {len(prs.slides)} diapos")
