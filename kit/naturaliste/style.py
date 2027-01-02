"""Couleurs, signes et feuille de style. Le vert dit deux choses proches et rien d'autre : ce qu'on
peut faire (bouton plein) et la présence (points). La forme d'un signe dit d'où vient l'information,
la couleur la précise : rond à coche, une oreille ; losange, le modèle signale ; rond simple, il ne
signale rien ; carré, on ne sait pas.

Aucune police n'est téléchargée, aucune image extérieure : la page marche sans internet.
"""

from __future__ import annotations

import base64
from dataclasses import dataclass

BLANC, FOND_DOUX = "#FFFFFF", "#F5F5F7"
TEXTE, TEXTE_SECOND = "#1D1D1F", "#55555A"
FILET = "#D2D2D7"
ACCENT, ACCENT_SURVOL = "#1F6B45", "#185638"
PRESENCE, DETECTION = "#14532D", "#8CCB9B"
GRIS, GRIS_CONTOUR = "#7C7C82", "#6E6E73"
ERREUR = "#B3261E"
# Points « aucune détection », de la note la plus faible à la plus proche de la détection. Ni vert
# (la présence), ni gris (ce qu'on ignore).
TEINTES = ("#FBF5EA", "#F3E4C8", "#E8CF9F", "#D9B67A")
# Tableau croisé : du vert, car ces cases comptent des détections. Trois teintes qui se distinguent
# d'un coup d'œil ; la dernière porte un texte blanc.
PARTS = ("#DCF0E1", DETECTION, ACCENT)
POLICE = "-apple-system, 'Segoe UI Variable Text', 'Segoe UI', system-ui, sans-serif"


@dataclass(frozen=True)
class Signe:
    """`forme` : nom de symbole Plotly. `taille` : diamètre sur la carte, en pixels."""

    forme: str
    fond: str
    contour: str
    trait: float
    taille: int


# Un signe par état (`points.ETATS`), et `ecartees` : des détections que l'écoute a toutes écartées.
SIGNES = {
    "confirmee": Signe("circle", PRESENCE, BLANC, 1.5, 21),
    "probable": Signe("diamond", DETECTION, PRESENCE, 1.5, 17),
    "a_verifier": Signe("diamond", BLANC, PRESENCE, 2.5, 15),
    "aucune": Signe("circle", TEINTES[1], GRIS_CONTOUR, 1.5, 13),
    "ecartees": Signe("circle-x", TEINTES[1], GRIS_CONTOUR, 1.5, 13),
    "non_analysee": Signe("square", GRIS, GRIS, 0, 10),
    "inutilisable": Signe("x-thin", GRIS, GRIS, 2, 10),
    "reservee": Signe("square", FOND_DOUX, GRIS, 1.5, 10),
    "sans_seuil": Signe("square-x", FOND_DOUX, GRIS, 1.5, 10),
    "masquee": Signe("square", FOND_DOUX, GRIS, 1.5, 10),
}


def teinte(rang: int) -> str:
    """Couleur d'un point « aucune détection » (`teinte` de la table des points) ; -1 : pas de note,
    une seule teinte."""
    return TEINTES[rang] if 0 <= rang < len(TEINTES) else TEINTES[1]


def onglet(page: str, origine: str | None) -> str:
    """Sur une page sans onglet (`point`, `ecoute`), marque « Modèles » ou « Carte » comme Streamlit
    marque celui de la page. Une feuille vide ailleurs : elle garde sa place."""
    if page not in ("point", "ecoute"):
        return "<style></style>"
    modeles = page == "ecoute" and origine == "modeles"
    lequel = '[href$="/modeles"]' if modeles else ':not([href$="/modeles"], [href$="/analyser"])'
    ici = f'[data-testid="stTopNavLink"]{lequel}, [data-testid="stSidebarNavLink"]{lequel}'
    return (f"<style>:is({ici}) {{background:rgba(164,164,182,.25)}}"
            f":is({ici}) span {{font-weight:600}}</style>")  # fmt: skip


def fond(signe: str, rang: int) -> str:
    """La couleur d'un signe ; `rang` : la `teinte` du point."""
    return teinte(rang) if signe in ("aucune", "ecartees") else SIGNES[signe].fond


def image(signe: str, rang: int = -1) -> str:
    """L'adresse `data:` d'un signe, pour une table ou une feuille de style."""
    return svg(signe, rang).split('src="', 1)[1].split('"', 1)[0]


def svg(etat: str, rang: int = -1, cote: int = 20) -> str:
    """Un signe (`SIGNES`), à mettre dans une phrase ou une légende. Une image dans la page :
    Streamlit retire les balises `<svg>` de `st.html`."""
    s = SIGNES[etat]
    couleur = fond(etat, rang)
    r = {21: 9.0, 17: 9.0, 15: 8.0, 13: 6.5, 10: 5.0}[s.taille]
    trait = f'stroke="{s.contour}" stroke-width="{s.trait}"' if s.trait else ""
    if s.forme.startswith("circle"):
        dessin = f'<circle cx="10" cy="10" r="{r}" fill="{couleur}" {trait}/>'
        if s.forme == "circle-x":
            c = 0.7 * r
            dessin += (f'<path d="M{10 - c} {10 - c}L{10 + c} {10 + c}M{10 + c} {10 - c}'
                       f'L{10 - c} {10 + c}" {trait}/>')  # fmt: skip
    elif s.forme == "diamond":
        d = r - s.trait / 2
        dessin = (f'<path d="M10 {10 - d}L{10 + d} 10L10 {10 + d}L{10 - d} 10Z" fill="{couleur}" '
                  f'{trait} stroke-linejoin="round"/>')  # fmt: skip
    elif s.forme == "x-thin":
        dessin = f'<path d="M5 5l10 10M15 5l-10 10" {trait}/>'
    else:
        dessin = (f'<rect x="{10 - r}" y="{10 - r}" width="{2 * r}" height="{2 * r}" '
                  f'fill="{couleur}" {trait}/>')  # fmt: skip
    if etat == "confirmee":
        dessin += ('<path d="M6 10.2l2.8 2.8 5.2-5.8" stroke="#fff" stroke-width="2" fill="none" '
                   'stroke-linecap="round" stroke-linejoin="round"/>')  # fmt: skip
    if etat == "sans_seuil":
        dessin += f'<path d="M5 5l10 10M15 5l-10 10" stroke="{s.contour}" stroke-width="1.5"/>'
    image = (
        '<svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 20 20">'
        f"{dessin}</svg>"
    )
    code = base64.b64encode(image.encode()).decode()
    return (
        f'<img class="signe" width="{cote}" height="{cote}" alt="" '
        f'src="data:image/svg+xml;base64,{code}">'
    )


def theme() -> dict[str, str]:
    """Le thème, en variables d'environnement de Streamlit : clair seulement dans le prototype."""
    options = {
        "BASE": "light", "PRIMARY_COLOR": ACCENT, "BACKGROUND_COLOR": BLANC,
        # Noir plein : Streamlit pâlit de 40 % les titres de colonnes, illisibles à partir de
        # `TEXTE`. Le reste de la page prend `TEXTE` dans la feuille de style.
        "SECONDARY_BACKGROUND_COLOR": FOND_DOUX, "TEXT_COLOR": "#000000", "BORDER_COLOR": FILET,
        "DATAFRAME_HEADER_BACKGROUND_COLOR": BLANC,
        "FONT": POLICE, "HEADING_FONT": POLICE, "BASE_RADIUS": "10px", "BASE_FONT_SIZE": "16",
        "LINK_COLOR": ACCENT,
    }  # fmt: skip
    return {f"STREAMLIT_THEME_{cle}": valeur for cle, valeur in options.items()}


CSS = f"""<style>
[data-testid="stMainMenu"], [data-testid="stStatusWidget"], [data-testid="stSkillsNudge"],
[data-testid="stAppDeployButton"], [data-testid="stElementToolbar"],
[data-testid="stHeaderActionElements"], [data-testid="InputInstructions"]
  {{display:none!important}}
[class*="st-key-nat_script_"], [data-testid="stLayoutWrapper"]:has(>[class*="st-key-nat_script_"])
  {{position:absolute!important;height:0!important;overflow:hidden}}
[data-testid="stHeader"] {{background:{BLANC};border-bottom:1px solid {FILET};height:60px}}
[data-testid="stMainBlockContainer"] {{padding:84px 32px 24px;max-width:1600px}}
[data-testid="stToolbar"] {{padding:0 32px 0 18px;max-width:1600px;margin:0 auto}}
[data-testid="stTopNavLink"] {{border-radius:10px;padding:8px 14px}}
[data-testid="stTopNavLink"] span {{font-size:16px}}
[data-testid="stTextInputRootElement"], [data-testid="stNumberInputContainer"],
[data-testid="stSelectbox"] [role="group"],
[data-testid="stTextInputRootElement"]:focus-within {{border:1px solid {GRIS}!important}}
[data-testid="stTextInputRootElement"]:focus-within {{border-color:{ACCENT}!important}}
[data-testid="stDateInput"] label+div>div {{border:1px solid {GRIS}!important}}
[data-testid="stCheckbox"] label:not(:has(input:checked))>span:first-child+div
  {{border-color:{GRIS}!important}}
[data-testid="stRadioOption"]:not([data-selected])>div>div:first-child>div:first-child
  {{background:{GRIS}!important}}
/* Jamais sous `.stApp` : les fenêtres et les menus sont ailleurs dans la page. */
.stApp, html body p, html body button, html body label {{color:{TEXTE}}}
html body h1 {{font-size:28px;font-weight:600;letter-spacing:-.01em;line-height:1.25;padding:0}}
html body h2, html body [data-testid="stDialog"] [data-testid="stDialogTitle"]
  {{font-size:22px;font-weight:600;letter-spacing:-.01em;line-height:1.3;padding:0}}
html body h3 {{font-size:17px;font-weight:600;line-height:1.35;padding:0}}
html body button[kind^="primary"], html body button[kind^="primary"] p {{color:{BLANC}}}
html body button[kind^="primary"]:hover {{background:{ACCENT_SURVOL};border-color:{ACCENT_SURVOL}}}
html body button:disabled, html body button:disabled p {{color:{GRIS}}}
html body button[kind^="primary"]:disabled {{background:{FOND_DOUX};border-color:{FILET}}}
html body [data-testid^="stBaseButton-primary"], html body [data-testid^="stBaseButton-secondary"]
  {{min-height:40px;padding:0 18px}}
html body [data-testid="stBaseButton-tertiary"] {{min-height:32px}}
/* Sans cadre ni signe, seule la couleur dit qu'un texte se clique. */
html body button[kind="tertiary"]:not(:disabled):not(:has([data-testid="stIconMaterial"])) p
  {{color:{ACCENT}}}
html body [class*="st-key-nat_lignes"] button[kind="tertiary"]:not(:disabled) p {{color:{TEXTE}}}
html body kbd {{color:{TEXTE_SECOND}!important;opacity:1!important;border:1px solid {GRIS};
  border-radius:4px;padding:0 5px;margin-left:4px;font-size:12px;line-height:16px}}
html body button[kind^="primary"] kbd {{color:{BLANC}!important;border-color:{BLANC}}}
/* À plusieurs sons, les mêmes touches, et sur la seule rangée qui les attend. */
[class*="st-key-nat_reponse_"] button code {{font:12px/16px {POLICE};color:{TEXTE_SECOND};
  background:none;border:1px solid {GRIS};border-radius:4px;padding:0 5px;margin-left:4px;
  visibility:hidden}}
[class*="st-key-nat_reponse_"][data-attend] button code {{visibility:visible}}
.nat-coupe {{overflow:hidden;white-space:nowrap;text-overflow:ellipsis}}
html body [class*="st-key-nat_retirer_"] button p {{font-size:13px;color:{ACCENT}}}
html body button[kind^="primary"]:focus:not(:hover, :disabled) {{background:{ACCENT};
  border-color:{ACCENT}}}
/* Streamlit pose son propre contour, une ombre pâle : invisible sur les onglets et les boutons. */
html body :is(button, a, summary, [role="radio"], [role="tab"]):focus-visible
  {{outline:2px solid {ACCENT}!important;outline-offset:2px!important;box-shadow:none!important}}
html body [data-testid="stTopNavLink"]:focus-visible {{outline-offset:-2px!important}}
html body label:has(input:is([type="checkbox"], [type="radio"]):focus-visible)
  {{outline:2px solid {ACCENT};outline-offset:2px;border-radius:4px}}
.st-key-nat_projet {{position:fixed;top:10px;right:max(32px,calc((100vw - 1600px)/2 + 32px));
  z-index:1000000;width:auto!important;
  flex-wrap:nowrap!important;gap:24px}}
.st-key-nat_projet button {{white-space:nowrap}}
.st-key-nat_projet>div {{width:auto!important;flex:none!important}}
.st-key-nat_projet>div:not(:has(button)) {{display:none}}
/* La liste des projets défile seule : ce qui la suit reste à l'écran. */
[data-testid="stPopoverBody"]:has(.st-key-nat_lignes_projets)
  {{max-height:calc(100vh - 72px)!important}}
[data-testid="stPopoverBody"] .st-key-nat_lignes_projets
  {{max-height:max(180px,calc(100vh - 330px)); overflow-y:auto;flex-wrap:nowrap}}
/* Des lignes entièrement cliquables : un nom, sa précision en gris dessous. */
[class*="st-key-nat_lignes"] button>div, [class*="st-key-nat_lignes"] button>div>span
  {{width:100%;justify-content:space-between!important}}
[class*="st-key-nat_lignes"] button {{text-align:left;
  padding:7px 10px!important;min-height:0!important;border-radius:8px}}
[class*="st-key-nat_lignes"] button:hover, .st-key-nat_arbre button:hover {{background:{FOND_DOUX}}}
[class*="st-key-nat_lignes"] button p {{line-height:1.3;font-size:15px}}
[class*="st-key-nat_lignes"] button p>span {{display:block;color:{TEXTE_SECOND};
  font-size:13px!important}}
/* « Que voulez-vous écouter ? » : l'écoute conseillée est le bouton vert, les autres la suivent. */
.st-key-nat_lignes_ecoutes {{margin-bottom:16px}}
.st-key-nat_lignes_ecoutes button {{padding:14px 16px!important}}
.st-key-nat_lignes_ecoutes button p {{font-size:16px;font-weight:600;white-space:normal}}
.st-key-nat_lignes_ecoutes button p>span {{font-weight:400;font-size:15px!important;
  margin-top:2px}}
.st-key-nat_lignes_ecoutes button[kind="primary"] p>span {{color:{BLANC}}}
.st-key-nat_lignes_ecoutes button[kind="primary"]:hover {{background:{ACCENT_SURVOL}}}
.st-key-nat_lignes_ecoutes button[kind="tertiary"] {{border-bottom:1px solid {FILET};
  border-radius:0}}
.st-key-nat_arbre button {{padding:0 8px!important;border-radius:8px;min-height:36px!important}}
.st-key-nat_arbre button>div, .st-key-nat_arbre button>div>span
  {{width:100%;justify-content:flex-start!important}}
.st-key-nat_arbre button p {{font-size:15px;text-align:left}}
.st-key-nat_arbre button p>span {{color:{TEXTE_SECOND};font-size:14px!important;margin-left:8px}}
.st-key-nat_arbre button strong, [class*="st-key-nat_autres_"] button p
  {{font-size:15px;font-weight:600}}
.nat-exemples {{padding:10px 10px 4px}}
.st-key-nat_centre, .st-key-nat_erreur {{max-width:640px;margin:0 auto}}
.st-key-nat_large {{max-width:1100px;margin:0 auto}}
.stApp:has(.st-key-nat_large) .nat-ligne {{max-width:1100px;margin:0 auto}}
.stApp:has(.st-key-nat_centre) .nat-ligne {{max-width:640px;margin:0 auto}}
html body h1, html body h2, html body h3 {{margin:0}}
.nat-second {{font-size:15px;line-height:1.5;color:{TEXTE_SECOND}!important;margin:0}}
.nat-petit {{font-size:13px;line-height:1.45;color:{TEXTE_SECOND}!important;margin:0}}
.nat-texte {{font-size:16px;line-height:1.5;margin:0}}
.nat-etat {{display:flex;gap:10px;align-items:flex-start;font-size:16px;line-height:1.45;margin:0}}
.nat-etat .signe {{flex:none;margin-top:2px}}
.nat-legende {{margin:4px 0;display:grid;gap:10px}}
.nat-legende div {{display:flex;gap:10px;align-items:center;font-size:15px}}
.nat-legende b {{margin-left:auto;font-weight:600;font-variant-numeric:tabular-nums}}
.nat-echelle {{padding-left:30px;font-size:13px;color:{TEXTE_SECOND}}}
.nat-echelle i {{display:inline-block;width:40px;height:10px;border:1px solid {GRIS_CONTOUR};
  margin-right:-1px}}
.nat-echelle p {{display:flex;justify-content:space-between;width:160px;font-size:13px;margin:0;
  color:{TEXTE_SECOND}!important}}
.nat-nombres {{display:grid;grid-template-columns:repeat(auto-fit,minmax(130px,1fr));gap:16px}}
/* quatre nombres : tous sur une rangée, ou deux et deux */
.nat-nombres:has(>:nth-child(4):last-child) {{
  grid-template-columns:repeat(auto-fit,minmax(clamp(130px,calc((640px - 100%)*999),45%),1fr))}}
.nat-nombres div {{font-size:14px;line-height:1.4;color:{TEXTE_SECOND}}}
.nat-nombres strong {{display:block;font-size:22px;line-height:1.3;font-weight:600;color:{TEXTE};
  font-variant-numeric:tabular-nums}}
.nat-ligne {{border-bottom:1px solid {FILET};padding:0 0 12px;margin:0}}
.nat-erreur {{color:{ERREUR}!important;margin:0}}
.nat-filet {{border:0;border-top:1px solid {FILET};margin:8px 0}}
/* Demi-fenêtre : deux colonnes passent l'une sous l'autre. Côte à côte, les nombres de la carte et
   la légende des courbes étaient coupés. */
@media (max-width:900px) {{
  :is(.st-key-nat_deux, .st-key-nat_fiche_courbes)>[data-testid="stLayoutWrapper"]
    >[data-testid="stHorizontalBlock"] {{flex-wrap:wrap;gap:24px}}
  :is(.st-key-nat_deux, .st-key-nat_fiche_courbes)>[data-testid="stLayoutWrapper"]
    >[data-testid="stHorizontalBlock"]>[data-testid="stColumn"]
    {{flex:1 1 100%;width:100%;min-width:100%}}
  .st-key-nat_fiche_entete>[data-testid="stLayoutWrapper"]>[data-testid="stHorizontalBlock"]
    >[data-testid="stColumn"]:last-child {{flex:0 0 256px;min-width:256px}}
}}
/* Plus étroit encore, Streamlit range les onglets dans un volet fermé, derrière « » » que rien ne
   nomme. On laisse ce volet fermé à sa place dans la page, et on pose ses trois liens en haut. */
@media (max-width:767.98px) {{
  [data-testid="stSidebar"] {{position:fixed!important;top:0;left:0;height:60px!important;
    width:auto!important;min-width:0!important;transform:none!important;margin:0!important;
    visibility:visible!important;background:none!important;border:0!important;z-index:999999}}
  [data-testid="stSidebarHeader"], [data-testid="stSidebarUserContent"],
  [data-testid="stExpandSidebarButton"],
  [data-testid="stSidebar"]>div:not([data-testid="stSidebarContent"]) {{display:none!important}}
  [data-testid="stSidebarContent"] {{overflow:visible!important;padding:0!important}}
  [data-testid="stSidebarNav"] {{margin:0!important;padding:0 0 0 20px!important}}
  [data-testid="stSidebarNavItems"] {{display:flex!important;align-items:center;gap:2px;
    height:60px;margin:0!important;padding:0!important;max-height:none!important;
    overflow:visible!important}}
  [data-testid="stSidebarNavLink"] {{padding:8px 12px!important;margin:0!important;
    border-radius:10px;height:40px}}
  [data-testid="stSidebarNavLink"] p {{font-size:16px}}
  .st-key-nat_projet {{max-width:calc(100vw - 340px);gap:16px!important}}
  .st-key-nat_projet>div:last-child {{flex:0 1 auto!important;min-width:0}}
  .st-key-nat_projet>div:last-child button {{max-width:100%}}
  .st-key-nat_projet>div:last-child button p {{overflow:hidden;text-overflow:ellipsis}}
}}
.nat-attente {{text-align:center;font-size:20px;margin-top:28vh}}
</style>"""
