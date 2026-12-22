"""Visualiseur de spectrogramme du poste d'annotation : composant Streamlit (page HTML et
JavaScript, sans outil de construction) qui renvoie à Python les fenêtres tracées (en temps,
ou en temps et en fréquence), avec leur commentaire.

Tout ce qui ne change pas l'annotation se fait dans le navigateur, sans aller-retour avec
Python : le spectrogramme est calculé à la résolution de la vue (zoomer l'affine), une fois
la molette ou la souris lâchée (pendant le geste, l'image déjà calculée est étirée), la bande
d'écoute et le volume passent par Web Audio (on entend le réglage pendant qu'on le fait).
L'audio est servi comme fichier à côté de la page (`VIEWER_DIR/assets`) et chargé en mémoire
dans le navigateur, ce qui permet de reprendre la lecture n'importe où.

Commandes : voir `HELP` (affiché aussi dans le poste).
"""

from __future__ import annotations

import hashlib
import json
import tempfile
import threading
from pathlib import Path

from kit.annotation.habillage import look
from kit.annotation.style import FONTS, LABEL_COLORS
from kit.inputs.labels import QUALITIES

VIEWER_DIR = Path(tempfile.gettempdir()) / "blanci_viewer"
KEEP_ASSETS = 40  # fichiers d'écoute gardés (les plus récents)

HELP = """\
| Fonction | Geste |
|---|---|
| Placer le lecteur à un instant précis | **Clic** sur le spectrogramme (sans glisser), ou clic \
sur la piste audio d'un micro |
| Changer de micro (spectrogramme et son) | **Clic** sur son bouton, au-dessus du \
spectrogramme : le zoom et la lecture continuent, les deux micros jouent ensemble et seul \
celui choisi s'entend |
| Lecture / pause | **Barre d'espace** |
| Zoom en temps autour du curseur | **Molette** |
| Zoom en fréquence autour du curseur | **Maj + molette** |
| Revenir à la vue de base (tout l'extrait, 0 à 10 kHz) | **Double-clic**, ou bouton « Vue de \
base » |
| Se déplacer dans le spectrogramme | **Clic droit + glisser** |
| Se déplacer dans le temps | **Flèches ← →** du clavier |
| Déplacer les frontières de la bande d'écoute | **Tirer le bord** de la bande (pointillé, \
curseur ↕) |
| Choisir les boutons affichés | **🧰** en haut à droite de l'encadré : cocher ceux à montrer, les \
autres restent rangés. C'est un préréglage du projet, le même pour tous ses annotateurs. Au \
départ : bande d'écoute, « Bande seule », « Vue de base », réglages des micros, commentaire de \
l'extrait |
| Tracer une fenêtre | **Clic gauche + glisser** sur le spectrogramme : un rectangle en temps et \
en fréquence ; **Alt + glisser** (ou un geste sans hauteur) trace une fenêtre en temps (toute la \
hauteur). Le bouton **Temps / Temps-fréquence** (🧰) change la sorte par défaut |
| Choisir l'étiquette des prochaines fenêtres | Étiquettes affichées en haut (les mêmes que \
celles cochées dans la 🧰) : touches **1** à **9** du clavier, ou **clic** sur l'une (aucune \
fenêtre sélectionnée). Aucune affichée : chaque fenêtre prend celle de l'espèce du projet ; \
projet à plusieurs cibles : en afficher une avant de tracer, sinon la fenêtre est refusée |
| Afficher, masquer, créer, renommer ou recolorer une étiquette | **✎** à côté des étiquettes : \
la **croix** d'une étiquette la masque (comme la décocher dans la 🧰) ; l'encadré qui s'ouvre \
liste, par ordre alphabétique, toutes les autres étiquettes connues (du projet ou vues dans les \
annotations) : un **clic** l'affiche et l'ouvre au renommage ; on peut aussi en créer une \
nouvelle. Un **clic** sur une étiquette affichée la renomme ou change sa couleur (même code \
dans la base : les fenêtres déjà posées suivent). **✎** de nouveau pour finir |
| Ajouter ou retirer une qualité | **+** et **−** à côté des qualités (les fenêtres déjà notées \
gardent la leur) |
| Régler le spectrogramme d'un micro | Filtre dynamique et contraste dans l'encadré du micro, \
au-dessus du spectrogramme |
| Ajuster une fenêtre | **Tirer son bord** (curseur ↔ en temps, ↕ en fréquence) |
| Voir les zones tampons | Bouton **Zones tampons** (🧰) ; sa flèche **▼** règle chacune à part, \
cochée ou non, largeur libre : début et fin en temps, bas et haut en fréquence (± 100 Hz \
autour des bornes d'une fenêtre temps-fréquence). Au départ, chaque fenêtre en temps a les \
tampons de l'apprentissage de sa cible (`cibles.yaml` du détecteur) ; une largeur tapée vaut pour \
toutes. Réglage de chacun, le même dans tous les projets ; affichage seulement |
| Deux notes dans la même fenêtre ? | Bouton **±3 s** (🧰) : deux pointillés gris de part et \
d'autre du curseur, à la durée d'une fenêtre d'encodeur ; sa flèche **▼** choisit la durée : celle \
d'un encodeur du projet (BirdNET : 3 s), ou une autre. Préréglage du projet |
| Sélectionner une fenêtre | **Clic** dessus, ou sur sa pastille sous le spectrogramme : une bulle \
s'ouvre en haut à droite de la fenêtre (temps, fréquences, FME) ; sa croix la ferme |
| Commenter une fenêtre | Dans sa bulle : la zone de texte (positif, doute, faux ami, autre \
espèce…) ; une fenêtre commentée porte une petite bulle 💬 sur le spectrogramme et sur sa pastille \
|
| Caler une fenêtre sur la bande d'écoute | Dans sa bulle : **Borner à la bande d'écoute** (toute \
fenêtre dont les bornes en fréquence ne sont pas déjà celles de la bande) ; **↶ Annuler** rend \
les bornes d'avant |
| Voir la FME (fréquence du maximum d'énergie) | Mesurée et enregistrée à chaque envoi, bouton ou \
pas ; toujours dans la bulle ; le bouton **FME** (🧰) l'ajoute en trait blanc sur chaque \
fenêtre et sur les pastilles |
| Voir ce que l'on entend en « Bande seule » | Le spectrogramme est filtré comme le son : noir \
hors de la bande en coupure franche (FFT), assombri selon la raideur du filtre sinon |
| Modifier l'étiquette d'une fenêtre | Une fois sélectionnée, **clic** sur une étiquette en haut |
| Supprimer une fenêtre | Une fois sélectionnée, touche **Suppr**, ou **clic** sur la petite \
croix de sa pastille |
| Valider l'annotation | Bouton **Valider** à droite du spectrogramme, seul moyen d'envoyer \
(aucun raccourci clavier ; le commentaire global sur l'extrait se tape dans la zone de texte \
sous le spectrogramme) |
"""

INDEX = r"""<!doctype html>
<html><head><meta charset="utf-8">
<link rel="stylesheet" href="__FONTS__">
<style>
  /* Couleurs et polices du tableau de bord (style.py) ; le cadre est posé par la page.
     Thème clair ou sombre : celui que Streamlit passe au composant (data-theme), avant lui
     celui du système. Le spectrogramme (la toile) reste sombre dans les deux. */
  :root { color-scheme: dark; --ink: #E9F2EC; --muted: #93A89D; --accent: #F5A53A;
          --accent-2: #E4573F; --accent-ink: #1A0B03; --gold: #FFE08A;
          --line: rgba(160, 210, 185, .14); --line-fort: rgba(160, 210, 185, .28);
          --surface-2: rgba(255, 255, 255, .055); --surface-3: rgba(255, 255, 255, .14);
          --fond: #08120F; --champ: #0F1C18; --sel: #FFFFFF; --anneau: rgba(255, 210, 110, .12);
          --mono: "JetBrains Mono", ui-monospace, Menlo, monospace; }
  @media (prefers-color-scheme: light) {
    html:not([data-theme="dark"]) {
      color-scheme: light; --ink: #11201A; --muted: #55675E; --accent: #B9530D;
        --accent-2: #C2352A; --accent-ink: #FFFFFF; --gold: #A86F00;
        --line: rgba(20, 70, 50, .14); --line-fort: rgba(20, 70, 50, .26);
        --surface-2: rgba(20, 60, 45, .06); --surface-3: rgba(20, 60, 45, .12); --fond: #E3ECE6;
        --champ: #FFFFFF; --sel: #11201A; --anneau: rgba(215, 150, 20, .16); }
  }
  html[data-theme="light"] {
    color-scheme: light; --ink: #11201A; --muted: #55675E; --accent: #B9530D;
    --accent-2: #C2352A; --accent-ink: #FFFFFF; --gold: #A86F00;
    --line: rgba(20, 70, 50, .14); --line-fort: rgba(20, 70, 50, .26);
    --surface-2: rgba(20, 60, 45, .06); --surface-3: rgba(20, 60, 45, .12); --fond: #E3ECE6;
    --champ: #FFFFFF; --sel: #11201A; --anneau: rgba(215, 150, 20, .16); }
  [hidden] { display: none !important; }
  body { margin: 0; padding: 10px 12px 12px; color: var(--ink); background: var(--fond);
         position: relative;
         font: 12.5px "Hanken Grotesk", "Segoe UI", system-ui, sans-serif;
         -webkit-font-smoothing: antialiased; }
  .bar { display: flex; gap: 6px 9px; align-items: center; flex-wrap: wrap; padding: 2px 0 7px; }
  /* Le premier bandeau visible laisse la place du bouton de la boîte à outils. */
  .bar.first { padding-right: 46px; min-height: 28px; }
  /* Boîte à outils : en haut à droite de l'encadré ; elle choisit les boutons affichés. */
  #toolbtn { position: absolute; top: 9px; right: 12px; z-index: 6; width: 36px; height: 30px;
             padding: 0; font-size: 17px; line-height: 1; border-radius: 9px; }
  #toolbtn.on { border-color: var(--accent); box-shadow: 0 0 0 1px var(--accent) inset; }
  .popup { position: absolute; z-index: 7; display: grid; gap: 8px; padding: 10px 12px;
           border-radius: 12px; background: var(--champ); border: 1px solid var(--line-fort);
           box-shadow: 0 14px 34px -14px rgba(0, 0, 0, .8); }
  #toolbox { top: 44px; right: 12px; width: 290px; max-height: 520px; overflow: auto; }
  .popup h4 { margin: 2px 0 0; font: 600 10px var(--mono); letter-spacing: .1em;
              text-transform: uppercase; color: var(--muted); }
  .popup label { display: flex; gap: 7px; align-items: center; color: var(--ink);
                 cursor: pointer; }
  .popup .sw { width: 9px; height: 9px; border-radius: 50%; flex: none; }
  .popup .row { display: flex; gap: 6px; flex-wrap: wrap; align-items: center; }
  .popup .hint { color: var(--muted); font-size: 11.5px; }
  .popup label.all { color: var(--muted); font-style: italic; }
  .types .none { color: var(--muted); font-style: italic; font-size: 12px; }
  /* Tracé refusé faute d'étiquette (plusieurs cibles) : la mention clignote en rouge. */
  .types .none.refused { color: #e5534b; animation: refused 0.4s 3; }
  @keyframes refused { 50% { opacity: 0.2; } }
  /* Zones tampons : le bouton, et sa flèche qui ouvre le choix des zones. */
  .split { display: inline-flex; position: relative; }
  .split > button:first-child { border-radius: 8px 0 0 8px; }
  .split > button.caret { border-radius: 0 8px 8px 0; margin-left: -1px; padding: 3px 6px;
                          font-size: 10px; }
  .split > button.caret.on { border-color: var(--accent); color: var(--accent); }
  #edgespop { top: calc(100% + 6px); right: 0; width: 300px; }
  #gappop { top: calc(100% + 6px); left: 0; width: 280px; }
  .popup .edge { display: grid; grid-template-columns: 1fr auto; gap: 6px;
                 align-items: center; }
  .popup .edge span { display: inline-flex; gap: 4px; align-items: center;
                      color: var(--muted); }
  button, select, input { background: var(--champ); color: var(--ink); border-radius: 8px;
                          border: 1px solid var(--line-fort); padding: 3px 9px; font: inherit;
                          transition: color .2s, border-color .2s, box-shadow .2s; }
  /* Tailles plancher : un élément qui manque de place passe à la ligne au lieu de
     rétrécir, quelle que soit la largeur laissée par le bandeau de Streamlit. */
  button { cursor: pointer; flex-shrink: 0; min-height: 24px; white-space: nowrap; }
  button:hover:not(:disabled) { border-color: var(--accent);
                                box-shadow: 0 0 14px -4px var(--accent); }
  button:disabled { opacity: .4; cursor: default; }
  input:hover { border-color: var(--accent); }
  input:focus { outline: none; border-color: var(--accent);
                box-shadow: 0 0 0 3px var(--anneau); }
  input[type=number] { width: 4.4em; font-family: var(--mono); font-size: 11.5px; }
  input[type=range] { width: 80px; min-width: 80px; vertical-align: middle; padding: 0; border: 0;
                      background: none;
                      accent-color: var(--accent); box-shadow: none; }
  input[type=checkbox] { accent-color: var(--accent); vertical-align: -2px; }
  label { color: var(--muted); }
  .inl { display: inline-flex; gap: 5px; align-items: center; }
  .group { display: flex; flex-wrap: wrap; gap: 5px; align-items: center; padding-right: 9px;
           border-right: 1px solid var(--line); }
  .lbl { font-family: var(--mono); font-size: 10px; letter-spacing: .1em; color: var(--muted);
         text-transform: uppercase; margin-right: 2px; }
  .val { font-family: var(--mono); font-size: 11px; color: var(--ink); min-width: 3.2em;
         flex-shrink: 0; }
  .contrastv { min-width: 1.2em; text-align: center; }
  button.mini { padding: 1px 8px; border-radius: 999px; font-weight: 600; min-width: 26px; }
  /* Boutons à deux états (Suivre, Bande seule) : allumés comme le bouton du micro choisi. */
  button.toggle { font-weight: 600; color: var(--muted); }
  button.toggle.on { background: linear-gradient(135deg, var(--accent), var(--accent-2));
                     color: var(--accent-ink); border-color: transparent;
                     box-shadow: 0 4px 16px -6px var(--accent-2); }
  button.mini.on { border-color: var(--accent-2); color: var(--accent-2);
                   box-shadow: 0 0 0 1px var(--accent-2) inset; }
  /* Un encadré par micro (moitié de la largeur chacun) : volume, filtre dynamique et
     contraste sur une ligne en haut, son lecteur, puis le bouton qui l'affiche et le fait
     entendre, contre la toile. */
  /* Côte à côte tant que chaque encadré garde 330 px, l'un sous l'autre sinon. */
  .mics { display: grid; gap: 10px; margin: 2px 0 8px;
          grid-template-columns: repeat(auto-fit, minmax(min(100%, 330px), 1fr)); }
  .mic { display: grid; gap: 7px; padding: 8px 9px 9px; border: 1px solid var(--line);
         border-radius: 12px; background: var(--surface-2); transition: border-color .2s; }
  .mic.on { border-color: var(--accent); box-shadow: 0 0 18px -10px var(--accent); }
  /* Volume, filtre et contraste : sur une ligne si l'encadré (pas la fenêtre) a la place,
     sinon chacun passe à la ligne ; les curseurs gardent 110 px, ni écrasés ni étirés. */
  .mic-set { display: flex; flex-wrap: wrap; gap: 6px 14px; align-items: center;
             justify-content: center; }
  .mic-set > span { display: inline-flex; gap: 5px; align-items: center; flex: 0 0 auto;
                    white-space: nowrap; }
  .mic-set input[type=range] { width: 110px; min-width: 110px; flex: 0 0 110px; }
  .mic-set .gainv, .mic-set .rangev { min-width: 3.4em; }
  .mic-audio audio { display: block; width: 100%; height: 32px; }
  .mic:not(.on) .mic-audio { opacity: .55; }
  body.no-micset .mic-set { display: none; }
  .mic-btn { width: 100%; padding: 5px 10px; font-weight: 600; color: var(--muted); }
  .mic.on .mic-btn { background: linear-gradient(135deg, var(--accent), var(--accent-2));
                     color: var(--accent-ink); border-color: transparent;
                     box-shadow: 0 4px 16px -6px var(--accent-2); }
  /* Toile et, à sa droite, « Valider » (sans descendre jusqu'au formulaire). */
  .stage { display: flex; gap: 10px; align-items: stretch; position: relative; }
  /* Bulle d'une fenêtre sélectionnée : en haut à droite, hors de la fenêtre ; temps, bande,
     FME, et son commentaire (modifiable pour les siennes, en lecture pour celles des autres). */
  #bubble { position: absolute; z-index: 5; width: 250px; display: grid; gap: 6px;
            padding: 8px 10px 9px; border-radius: 12px 12px 12px 3px;
            background: var(--champ); border: 1px solid var(--accent);
            box-shadow: 0 10px 30px -12px rgba(0, 0, 0, .8), 0 0 18px -8px var(--accent); }
  #bubble.left { border-radius: 12px 12px 3px 12px; }
  #bubble .bhead { display: flex; gap: 6px; align-items: center; font-weight: 600; }
  #bubble .bhead .dot { width: 9px; height: 9px; border-radius: 50%; flex: none; }
  #bubble .bhead .bwho { color: var(--muted); font: 10px var(--mono); letter-spacing: .06em;
                         text-transform: uppercase; }
  #bubble .bclose { margin-left: auto; width: 30px; height: 28px; min-height: 0; padding: 0;
                    border: 0; border-radius: 8px; background: transparent; color: var(--muted);
                    font-size: 24px; line-height: 1; font-weight: 400; }
  #bubble .bclose:hover { color: var(--ink); background: var(--surface-3); box-shadow: none; }
  #bubble .binfo { font: 11px/1.45 var(--mono); color: var(--muted); }
  #bubble .binfo b { color: var(--ink); font-weight: 600; }
  #bubble textarea { box-sizing: border-box; width: 100%; resize: vertical; min-height: 44px;
                     padding: 5px 8px; border-radius: 8px; font: inherit; color: var(--ink);
                     background: var(--fond); border: 1px solid var(--line-fort); }
  #bubble textarea:focus { outline: none; border-color: var(--accent);
                           box-shadow: 0 0 0 3px var(--anneau); }
  #bubble .bnote { font-size: 12.5px; white-space: pre-wrap; padding: 4px 8px;
                   border-left: 3px solid var(--gold); background: var(--anneau);
                   border-radius: 0 6px 6px 0; }
  #bubble .brow { display: flex; gap: 6px; flex-wrap: wrap; }
  #bubble .brow button { padding: 1px 8px; min-height: 22px; font-size: 11.5px; }
  #submit { flex: none; width: 92px; padding: 8px; border: 0; border-radius: 12px;
            font-weight: 700; line-height: 1.3; white-space: pre-line;
            background: linear-gradient(160deg, var(--accent), var(--accent-2));
            color: var(--accent-ink); box-shadow: 0 6px 22px -8px var(--accent-2); }
  #submit:hover:not(:disabled) { filter: brightness(1.08); }
  /* Commentaire global sur l'extrait : sous la toile, dans le même encadré. */
  #commentbox { margin-top: 8px; }
  #comment { box-sizing: border-box; width: 100%; padding: 7px 10px; border-radius: 10px; }
  #comment::placeholder { color: var(--muted); opacity: .85; }
  /* Proposer une étiquette : celles déjà connues d'abord (retirées, vues dans les annotations),
     puis un nom libre. */
  .panel { display: grid; gap: 7px; padding: 8px 10px; margin: 0 0 8px; border-radius: 12px;
           border: 1px dashed var(--line-fort); background: var(--surface-2); }
  .panel .row { display: flex; gap: 6px; flex-wrap: wrap; align-items: center; }
  .panel .hint { color: var(--muted); font-size: 11.5px; }
  .medailles.removing button[data-q]::after { content: " ×"; font-weight: 700; }
  /* Crayon des étiquettes : une croix sur chacune (la masque), un clic la renomme. */
  #ivbtns .x { margin-left: 6px; font-weight: 700; opacity: .75; }
  #ivbtns .x:hover { opacity: 1; color: var(--accent-2); }
  .types.editing #ivbtns button.renaming { outline: 2px solid var(--gold); }
  /* Ce que les autres (ou soi-même) ont déjà dit de l'extrait, sans intervalle à montrer. */
  #notes { display: grid; gap: 4px; margin-top: 6px; }
  #notes div { padding: 5px 10px; border-left: 3px solid var(--gold); border-radius: 0 8px 8px 0;
               background: linear-gradient(90deg, var(--anneau), transparent);
               font-size: 12.5px; }
  canvas { display: block; flex: 1 1 0; width: 0; min-width: 260px; cursor: crosshair;
           outline: none;
           border-radius: 10px;
           user-select: none; -webkit-user-select: none;
           box-shadow: 0 0 0 1px rgba(255, 210, 120, .14); transition: box-shadow .2s; }
  canvas:focus { box-shadow: 0 0 0 1px rgba(245, 165, 58, .7), 0 0 22px -8px var(--accent); }
  #status { color: var(--muted); margin-left: auto; font-family: var(--mono); font-size: 11px; }
  /* Intervalles : une ligne pour soi (« Vous », modifiable), puis une par envoi déjà fait sur
     l'extrait, du plus ancien au plus récent ; liseré or et fondu à gauche. */
  #list { margin-top: 8px; }
  #others { display: grid; gap: 5px; margin-top: 5px; }
  .ivrow { display: flex; gap: 6px; flex-wrap: wrap; align-items: center; min-height: 26px;
           padding: 4px 10px; border-left: 3px solid var(--gold); border-radius: 0 8px 8px 0;
           background: linear-gradient(90deg, var(--anneau), transparent); }
  .ivrow .who { font-family: var(--mono); font-size: 10.5px; letter-spacing: .08em;
                color: var(--muted); text-transform: uppercase; margin-right: 2px; }
  .ivrow .who.me { color: var(--gold); }
  .ivrow .when { font-family: var(--mono); font-size: 10px; color: var(--muted); opacity: .8;
                 margin-right: 4px; }
  .ivrow .none { font-size: 12.5px; color: var(--muted); font-style: italic; }
  /* Nom et date d'un envoi : bouton qui le rend silencieux (barré, ligne pâlie) ou le
     réaffiche. Envoi d'un annotateur masqué : liseré en tirets, gris. */
  .ivrow .head { display: inline-flex; gap: 6px; align-items: baseline; padding: 2px 6px;
                 margin-left: -6px; border: 0; border-radius: 6px; background: transparent;
                 color: inherit; font: inherit; }
  .ivrow button.head { cursor: pointer; }
  .ivrow button.head:hover { background: var(--anneau); box-shadow: none; }
  .ivrow button.head:hover .who { color: var(--gold); }
  .ivrow.silent { border-left-color: var(--line-fort); background: transparent; }
  .ivrow.silent .head .who, .ivrow.silent .head .when { text-decoration: line-through; }
  .ivrow.silent .chip { opacity: .4; }
  .ivrow.masked { border-left: 3px dashed var(--muted); background: transparent; }
  .chip { border: 1px solid var(--line-fort); border-radius: 999px; padding: 2px 3px 2px 10px;
          font-size: 12px;
          display: flex; gap: 4px; align-items: center; cursor: pointer;
          transition: box-shadow .2s; }
  .chip:hover { box-shadow: 0 0 14px -5px currentColor; }
  .chip.sel { border-color: var(--sel); box-shadow: 0 0 0 1px var(--sel) inset; }
  .chip button { padding: 0 6px; border: 0; background: transparent; color: var(--muted);
                 border-radius: 999px; }
  .chip button:hover:not(:disabled) { color: #F07A63; box-shadow: none; }
  .chip .q { font-weight: 700; }
  .chip .fme { font-family: var(--mono); font-size: 10.5px; opacity: .85; }
  /* Intervalles des autres annotateurs : en lecture seule, cerclés de tirets. */
  .chip.ro { border-style: dashed; padding-right: 10px; }
  .pills { display: flex; gap: 5px; flex-wrap: wrap; }
  /* Étiquettes : pleine = celle des prochains intervalles, cerclée (de blanc en sombre, de
     noir en clair) = celle de l'intervalle sélectionné. */
  .types #ivbtns button { border-width: 1.5px; border-radius: 999px; padding: 3px 11px; }
  .types #ivbtns button.on { color: #0B0B0B; font-weight: 600; }
  .types #ivbtns button.sel { outline: 2px solid var(--sel); outline-offset: 2px; }
  .seg { display: inline-flex; padding: 2px; gap: 2px; background: var(--surface-2);
         border: 1px solid var(--line); border-radius: 10px; }
  .seg button { border: 0; background: transparent; color: var(--muted); padding: 3px 10px;
                border-radius: 7px; }
  .seg button:hover:not(:disabled) { color: var(--ink); box-shadow: none; }
  .seg button.on { background: linear-gradient(135deg, var(--accent), var(--accent-2));
                   color: var(--accent-ink); font-weight: 600;
                   box-shadow: 0 4px 16px -6px var(--accent-2); }
  /* Qualité en médailles : A or, B argent, C bronze ; « — » (non dite) reste neutre. */
  [data-q="A"] { --m: #F2C14E; --m1: #FFEDB0; --m2: #C8901A; }
  [data-q="B"] { --m: #C9D2DA; --m1: #FAFCFD; --m2: #8E9AA5; }
  [data-q="C"] { --m: #D9925A; --m1: #F5C59B; --m2: #9A5626; }
  /* En clair, les médailles foncent pour rester lisibles sur le fond. */
  @media (prefers-color-scheme: light) {
    html:not([data-theme="dark"]) [data-q="A"] { --m: #A87A00; }
    html:not([data-theme="dark"]) [data-q="B"] { --m: #6B7882; }
    html:not([data-theme="dark"]) [data-q="C"] { --m: #9A5626; }
  }
  html[data-theme="light"] [data-q="A"] { --m: #A87A00; }
  html[data-theme="light"] [data-q="B"] { --m: #6B7882; }
  html[data-theme="light"] [data-q="C"] { --m: #9A5626; }
  .medailles button[data-q], .chip .q { color: var(--m); font-weight: 700; }
  .medailles button[data-q]:hover:not(:disabled) { color: var(--m1); }
  .medailles button[data-q].on { background: linear-gradient(135deg, var(--m1), var(--m2));
                                 color: #1A1206; box-shadow: 0 0 14px -3px var(--m2); }
  .medailles button:not([data-q]).on { background: var(--surface-3); color: var(--ink);
                                       box-shadow: none; }
</style></head><body>
<button id="toolbtn" title="Boîte à outils : choisir les boutons affichés">🧰</button>
<div class="popup" id="toolbox" hidden></div>
<div class="bar" id="bar1">
  <span class="group types" id="ivbar"
        title="Pleine : étiquette des prochaines fenêtres (touches 1 à 9).
Cerclée : celle de la fenêtre sélectionnée (un clic la change).">
    <span class="lbl">Étiquette</span><span class="pills" id="ivbtns"></span>
    <button id="edlbl" class="mini" title="Modifier les étiquettes affichées : en masquer (×),
 en afficher ou en créer, en renommer ou recolorer (clic sur l'une)">✎</button>
  </span>
  <span class="group" id="qbar"
        title="Qualité du chant : de la fenêtre sélectionnée, et des prochaines">
    <span class="lbl">Qualité</span><span class="seg medailles" id="qbtns"></span>
    <button id="addq" class="mini" hidden title="Ajouter une qualité (D…)">+</button>
    <button id="rmq" class="mini" hidden
            title="Retirer des qualités de la liste : un clic sur celle à retirer">−</button>
    <span id="newq" hidden><input id="newqname" type="text" size="4" maxlength="8"
      placeholder="D"> <button id="newqok">Ajouter</button><button id="newqno"
      title="Annuler">✕</button></span>
  </span>
</div>
<div class="panel" id="newlbl" hidden>
  <div class="row" id="editrow" hidden><span class="lbl">Renommer</span>
    <input id="editname" type="text" size="24"><input id="editcolor" type="color">
    <button id="editok">Enregistrer</button><button id="editno" title="Annuler">✕</button>
    <span class="hint" id="edithint"></span></div>
  <div class="row" id="suggestrow"><span class="pills" id="suggest"></span></div>
  <div class="row">
    <input id="newname" type="text" list="knownnames" size="28"
           placeholder="Nouvelle étiquette (nom d'espèce…)"><datalist id="knownnames"></datalist>
    <input id="newcolor" type="color" value="#B08CF2">
    <button id="newok">Créer</button>
    <span class="hint" id="newhint"></span>
  </div>
</div>
<div class="bar" id="bar2">
  <span class="group" id="bandgrp"><span class="inl" id="bandset"><span class="lbl">Bande</span>
    <input type="number" id="lo" min="0" max="24" step="0.1"> –
    <input type="number" id="hi" min="0" max="24" step="0.1"> kHz
    <select id="slope" title="Raideur du filtre hors de la bande : plus elle est forte, plus les
 sons hors bande sont coupés, mais plus le filtre « sonne » sur les claquements">
      <option value="12">12 dB/oct</option><option value="24">24 dB/oct</option>
      <option value="48">48 dB/oct</option><option value="96">96 dB/oct</option>
      <option value="fft" title="Coupure franche : rien hors de la bande, mais pré-écho et
 traînée à la fréquence des frontières sur les claquements">FFT (coupure franche)</option>
    </select></span>
    <button id="bandonly" class="toggle" aria-pressed="false"
            title="Allumé : on n'entend que la bande, filtrée comme choisi à gauche ; le
 spectrogramme montre ce qu'on entend (noir hors de la bande en FFT)">Bande
 seule</button></span>
  <span class="group" id="viewgrp">
    <button id="home" title="Tout l'extrait, 0 à 10 kHz (double-clic)">Vue de base</button>
    <button id="follow" class="toggle" aria-pressed="false"
            title="La vue suit la tête de lecture pendant l'écoute">Suivre</button>
    <span class="split" id="gapgrp"><button id="gap3" class="toggle" aria-pressed="false"
            title="Allumé : deux pointillés gris de part et d'autre du curseur, à la durée d'une
 fenêtre d'encodeur. Deux notes plus proches : même fenêtre ; plus loin : on la clôt puis on en
 ouvre une autre">±3 s</button><button id="gapmenu" class="caret" aria-expanded="false"
      title="Choisir l'écart des pointillés">▼</button>
      <div class="popup" id="gappop" hidden>
        <h4>Pointillés autour du curseur</h4>
        <div id="gapchoices"></div>
        <div class="edge"><label><input type="radio" name="gapsel" id="gap-free"> Autre</label>
          <span>± <input type="number" id="gap-w" min="0.1" max="60" step="0.1"> s</span></div>
        <span class="hint" id="gaphint"></span>
      </div></span>
    <span class="seg" id="boxbar" title="Sorte des prochaines fenêtres (Alt + glisser : l'autre)">
      <button id="boxt" value="t" title="Fenêtre en temps : toute la hauteur du spectrogramme"
        >Temps</button><button id="boxtf" value="tf"
        title="Fenêtre en temps et en fréquence : un rectangle (bande de fréquences de la fenêtre)"
        >Temps-fréquence</button></span>
    <button id="fmebtn" class="toggle" aria-pressed="false"
            title="Allumé : la FME (fréquence du maximum d'énergie) de chaque fenêtre, en trait
 blanc sur le spectrogramme et sur les pastilles. Toujours lisible dans la bulle d'une fenêtre
 sélectionnée">FME</button>
    <span class="split" id="edgesgrp"><button id="edges" class="toggle on" aria-pressed="true"
            title="Allumé : les zones tampons de chaque fenêtre, pointillés gris et zone voilée
 (en temps : écartées de l'apprentissage ; en fréquence : marge autour des bornes). Éteint : on
 ne les trace plus, rien ne change pour l'apprentissage">Zones tampons</button><button
      id="edgesmenu" class="caret" aria-expanded="false"
      title="Choisir les zones tampons (en temps, en fréquence)">▼</button>
      <div class="popup" id="edgespop" hidden>
        <h4>Zones tampons affichées</h4>
        <span class="hint">Chacune à part : cochée ou non, largeur libre. Réglage à vous, le même
          dans tous les projets ; il ne change que le dessin.</span>
        <h4>En temps</h4>
        <div class="edge"><label><input type="checkbox" id="edge-start"> Début</label>
          <span><input type="number" id="edge-start-w" min="0" max="10" step="0.01"
            placeholder="appr."> s</span></div>
        <div class="edge"><label><input type="checkbox" id="edge-end"> Fin</label>
          <span><input type="number" id="edge-end-w" min="0" max="10" step="0.01"
            placeholder="appr."> s</span></div>
        <div class="row"><span class="hint">Vide (« appr. ») : ceux de l'apprentissage, propres
          à la cible de chaque fenêtre. __EDGE_TXT__.</span>
          <button id="edge-train" class="mini" title="Reprendre les largeurs de l'apprentissage,
 cible par cible (une fenêtre d'entraînement qui ne couvre que ce bord est écartée)"
            >Reprendre</button></div>
        <h4>En fréquence (fenêtres temps-fréquence)</h4>
        <div class="edge"><label><input type="checkbox" id="edge-lo"> Borne basse ±</label>
          <span><input type="number" id="edge-lo-w" min="0" max="5000" step="10"> Hz</span></div>
        <div class="edge"><label><input type="checkbox" id="edge-hi"> Borne haute ±</label>
          <span><input type="number" id="edge-hi-w" min="0" max="5000" step="10"> Hz</span></div>
        <span class="hint">La marge d'incertitude du tracé, de part et d'autre de la borne.</span>
      </div></span>
  </span>
  <button id="slow" class="toggle" aria-pressed="false" hidden
          title="Expansion de temps : la lecture 10 fois plus lente, sans garder la hauteur.
 Un cri à 45 kHz s'entend à 4,5 kHz (fichier échantillonné au-delà de ce que le navigateur
 restitue)">Ralenti ×10</button>
  <span id="status"></span>
</div>
<div class="mics" id="mics"></div>
<div class="stage"><canvas id="c" tabindex="0"></canvas>
  <button id="submit" hidden></button><div id="bubble" hidden></div></div>
<div id="commentbox" hidden>
  <input type="text" id="comment" maxlength="1000" autocomplete="off"
         placeholder="Commentaire global sur l'extrait"></div>
<div id="list"></div>
<div id="others"></div>
<div id="notes"></div>
<script>
const MAGMA = __MAGMA__;
// Zones tampons de l'apprentissage (`labels.edges_of`) : une fenêtre d'apprentissage dont la
// part commune avec l'intervalle est plus courte est un « bord », écartée. Celles de chaque
// cible du détecteur (`cibles.yaml` du détecteur), par étiquette ; celles par défaut hors cibles.
const EDGE_DEFAULT = __EDGE_DEFAULT__, EDGE_OF = __EDGE_OF__;
const trainEdges = label => EDGE_OF[label] || EDGE_DEFAULT;
let hoverT = null;
const canvas = document.getElementById("c");
const ctx = canvas.getContext("2d");
const M = {l: 44, r: 8, t: 8, b: 24};
// Couleurs du tableau de bord : tête de lecture crème à lueur ambrée, bande d'écoute en
// pointillés or ; étiquettes des intervalles : `style.LABEL_COLORS`.
const PLAYHEAD = "#FFF6DC", GLOW = "rgba(245, 165, 58, 0.9)", BAND = "rgba(255, 224, 138, 0.85)";
const BG = "#08120F", AXIS = "#93A89D", TICK = "rgba(160, 210, 185, 0.35)";
const MONO = '10.5px "JetBrains Mono", ui-monospace, Menlo, monospace';
const COLORS = __COLORS__;
const MEDALS = {A: "or : chant net", B: "argent : chant chevauché (pluie, bruit, autre espèce)",
                C: "bronze : chant lointain"};
const $ = id => document.getElementById(id);
let D = null, players = [], graphs = [], buffers = [], active = 0, actx = null;
let raw = [], decoding = [];  // fichiers chargés, décodages lancés (`decode`)
let view = null, intervals = [], selected = -1, vmax = [], loading = 0, newLabel = null;
// Piste imposée par l'extrait (`track` : file d'écoute à réécouter sur une piste) ; ne
// touche pas au micro choisi d'habitude (S.channel), et un clic sur un micro l'annule.
let forcedTrack = null;
let otherSel = null;  // intervalle d'un envoi déjà fait mis en relief : "rang de l'envoi:j"
// Envois rendus silencieux d'un clic sur leur nom (plus dessinés), par extrait.
const muted = new Set();
// Ses propres intervalles cachés (clic sur « Vous : ») pour mieux voir les envois déjà faits
// dessous ; rien n'est effacé. Tracer un intervalle, ou en choisir un, les remontre.
let ownHidden = false;
const muteKey = r => `${D.extract}|${r.id}`;
// Envois déjà faits (historique, ou à défaut un par annotateur de `others`), avec leur rang
// `idx` et `silent` : masqués dans le panneau de gauche, ou rendus silencieux. Ses propres
// envois passés aussi : en pointillés, jamais repris dans « Vous ».
function histRows() {
  return (D.history
    || (D.others || []).map((o, k) => ({id: `o${k}`, who: o.who, date: "",
                                        intervals: o.intervals})))
    .map((r, idx) => ({...r, idx,
                       silent: !!r.masked || muted.has(muteKey(r))}));
}
const drawnRows = () => histRows().filter(r => !r.silent);
let newQuality = null;  // qualité des prochains intervalles (null : non dite)
let spec = document.createElement("canvas"), specKey = "", specView = null;
const specCache = new Map();  // clé → toile : dernières vues calculées (et celle préparée)
// Pendant un zoom ou un déplacement, l'image déjà calculée est seulement étirée ; le calcul à
// pleine résolution attend que l'on ait lâché la molette ou la souris.
let settling = false, settle = null;

// --- Réglages d'écoute, gardés d'une séance à l'autre --------------------------------------
const store = (() => { try { return window.localStorage; } catch (e) { return null; } })();
// Clés neutres (D22) ; celles d'avant le template (« blanci-… ») sont relues tant que les
// nouvelles n'existent pas.
const SETTINGS = "kit-viewer-settings";
let S = (() => {
  try {
    return JSON.parse(store.getItem(SETTINGS) ?? store.getItem("blanci-viewer-settings")) || {};
  } catch (e) { return {}; }
})();
function saveSettings() {
  try { store.setItem(SETTINGS, JSON.stringify(S)); } catch (e) {}
}
// --- Boîte à outils : les boutons affichés, au choix, retenus d'une séance à l'autre ----------
// C'est un préréglage du projet (`projets.toolbox_for`) : reçue du poste à l'ouverture et à
// chaque changement de projet (`D.toolbox`), renvoyée au poste à chaque changement pour qu'il
// l'enregistre dans le dossier du projet : la dernière en service est celle qui revient.
// Null (projet de départ qui n'en a pas encore) : celle du navigateur devient la sienne. Sans
// projet (paquet d'écoute), elle reste dans le navigateur. Prise une fois par projet et par
// version reçue : un réaffichage avec les arguments d'avant ne défait pas un changement en cours.
let toolboxSeen = null;
function takeToolbox() {
  const sig = JSON.stringify([D.project ?? null, D.toolbox ?? null]);
  if (sig === toolboxSeen) return;
  toolboxSeen = sig;
  if (D.toolbox) {
    S.tools = Object.assign({}, D.toolbox.tools); S.labelsOn = [...D.toolbox.labelsOn];
    if (Number.isFinite(D.toolbox.gapS)) S.gapS = D.toolbox.gapS; else delete S.gapS;
    saveSettings();
  } else if (D.project != null) {
    toolboxChanged();  // projet qui n'en a pas encore : celle du navigateur devient la sienne
  }
}
function toolboxChanged() {
  saveSettings();
  if (D && D.project != null) {
    const box = {tools: S.tools || {}, labelsOn: S.labelsOn || []};
    if (Number.isFinite(S.gapS)) box.gapS = S.gapS;
    action("toolbox", box);
  }
}
// --- Pointillés autour du curseur : à la durée d'une fenêtre d'encodeur ----------------------
// Choix : la fenêtre de chaque encodeur du projet (`D.gap_choices` : [libellé, s]), ou une
// durée libre (projet sans encodeur : annotation seule). Retenue avec la boîte à outils, comme
// préréglage du projet. Sans choix : la plus courte des fenêtres du projet, sinon 3 s (BirdNET).
const gapS = () => Number.isFinite(S.gapS) && S.gapS > 0 ? S.gapS
  : (D && D.gap_choices && D.gap_choices.length ? D.gap_choices[0][1] : 3);
const secText = s => String(Math.round(s * 100) / 100).replace(".", ",");
function showGapMenu(on) {
  $("gappop").hidden = !on; $("gapmenu").classList.toggle("on", on);
  $("gapmenu").setAttribute("aria-expanded", String(on));
}
function setGap(s) {
  if (!(s > 0)) return;
  S.gapS = Math.min(s, 60); toolboxChanged(); showGap();
  if (D && view) draw();
}
function showGap() {
  const s = gapS(), choices = (D && D.gap_choices) || [];
  $("gap3").textContent = `±${secText(s)} s`;
  const box = $("gapchoices"), sig = JSON.stringify(choices);
  if (box.dataset.sig !== sig) {
    box.dataset.sig = sig; box.innerHTML = "";
    choices.forEach(([name, w]) => {
      const lab = document.createElement("label"), rb = document.createElement("input");
      rb.type = "radio"; rb.name = "gapsel"; rb.value = String(w);
      rb.onchange = () => setGap(w);
      lab.append(rb, `${secText(w)} s : ${name}`); box.append(lab);
    });
  }
  const known = [...box.querySelectorAll("input")];
  known.forEach(rb => { rb.checked = Math.abs(+rb.value - s) < 1e-6; });
  $("gap-free").checked = !known.some(rb => rb.checked);
  if (document.activeElement !== $("gap-w")) $("gap-w").value = String(s);
  $("gaphint").textContent = choices.length
    ? "La durée d'une fenêtre d'un encodeur du projet : deux notes plus proches tombent dans la"
      + " même fenêtre."
    : "Projet sans encodeur : la durée se choisit librement.";
}
$("gapmenu").onclick = () => showGapMenu($("gappop").hidden);
$("gap-free").onchange = () => setGap(parseFloat(String($("gap-w").value).replace(",", ".")));
$("gap-w").oninput = () => setGap(parseFloat(String($("gap-w").value).replace(",", ".")));
// Par défaut, l'essentiel seulement ; ce qui est propre à un projet ou rarement utile se
// rajoute ici. Un outil caché ne joue plus : Suivre, ±3 s, FME et zones tampons éteints,
// fenêtres tracées en temps-fréquence, qualité non dite. Étiquettes : aucune affichée au départ,
// chaque fenêtre prend alors celle de l'espèce du projet (`D.default_label`).
const TOOLS = [
  ["Écoute et vue", [
    ["band", "Bande d'écoute (bornes, raideur du filtre)", true],
    ["bandonly", "Bande seule", true],
    ["home", "Vue de base", true],
    ["follow", "Suivre la lecture", false],
    ["micset", "Volume, filtre dynamique et contraste des micros", true],
  ]],
  ["Fenêtres", [
    ["boxbar", "Temps / temps-fréquence (caché : tout en temps-fréquence)", false],
    ["gap3", "Pointillés ± une fenêtre d'encodeur autour du curseur", false],
    ["fme", "FME sur le spectrogramme (toujours enregistrée)", false],
    ["edges", "Zones tampons", false],
    ["quality", "Qualité (A, B, C…)", false],
    ["comment", "Commentaire de l'extrait", true],
  ]],
];
const TOOL_DEFAULT = Object.fromEntries(
  TOOLS.flatMap(([, items]) => items.map(([id, , on]) => [id, on])));
const tool = id => S.tools && id in S.tools ? !!S.tools[id] : TOOL_DEFAULT[id];
const shownLabels = () => D ? D.labels.filter(([c]) => (S.labelsOn || []).includes(c)) : [];
const fmeOn = () => tool("fme") && !!S.fme;
const edgesOn = () => tool("edges") && S.edges !== false;
// Zones tampons, chacune à part (début, fin en temps ; borne basse, haute en fréquence) :
// {on, w}, largeur en s ou en Hz. Réglage de chacun, gardé dans le navigateur avec la bande et
// le volume, le même dans tous les projets. Départ : en temps, w nul = ceux de l'apprentissage,
// propres à la cible de chaque fenêtre (`trainEdges`) ; en fréquence, ± 100 Hz.
const EDGE_IDS = ["start", "end", "lo", "hi"];
const EDGE_MAX = {start: 10, end: 10, lo: 5000, hi: 5000};
function edgeZones() {
  if (!S.edgeZones) {  // réglage d'avant : en temps, en fréquence, une largeur commune
    const t = S.edgesT !== false, f = S.edgesF !== false;
    const hz = Number.isFinite(S.edgesHz) ? S.edgesHz : 100;
    S.edgeZones = {start: {on: t, w: null}, end: {on: t, w: null},
                   lo: {on: f, w: hz}, hi: {on: f, w: hz}};
    delete S.edgesT; delete S.edgesF; delete S.edgesHz;
  }
  if (!S.edgeZonesV) {  // largeurs d'avant, celles d'A. blanci recopiées : celles des cibles
    ["start", "end"].forEach((z, k) => {
      if (S.edgeZones[z].w === [0.07, 0.2][k]) S.edgeZones[z].w = null;
    });
    S.edgeZonesV = 2;
  }
  return S.edgeZones;
}
// La zone `z` à tracer ({on, w}), ou null ; en temps, w nul : ceux de l'apprentissage.
const edge = z => {
  const e = edgesOn() && edgeZones()[z];
  return e && e.on && (e.w > 0 || (e.w == null && (z === "start" || z === "end"))) ? e : null;
};
// Largeur d'une zone en temps pour une fenêtre : celle tapée, sinon celle de sa cible.
const edgeWidth = (e, iv, k) => e.w == null ? trainEdges(iv.label)[k] : e.w;
// Étiquette des prochaines fenêtres : une de celles affichées ; aucune affichée, celle de
// l'espèce du projet (sinon la première de la liste), sauf à plusieurs cibles
// (`D.choose_label`) : aucune, et tracer est refusé tant qu'aucune n'est choisie (S33).
const defaultLabel = () => D.choose_label ? null
  : (D.labels.find(([c]) => c === D.default_label) || D.labels[0]);
function fixNewLabel() {
  const all = D.labels, vis = shownLabels();
  if (!all.length) { newLabel = null; return; }
  const def = all.some(([c]) => c === D.default_label) ? D.default_label : all[0][0];
  if (!vis.length) newLabel = D.choose_label ? null : def;
  else if (!vis.some(([c]) => c === newLabel)) {
    newLabel = vis.some(([c]) => c === def) ? def : vis[0][0];
  }
}
function applyTools() {
  if (!D) return;
  $("bandset").hidden = !tool("band");
  $("bandonly").hidden = !tool("bandonly");
  $("home").hidden = !tool("home");
  $("follow").hidden = !tool("follow");
  $("gapgrp").hidden = !tool("gap3");
  if ($("gapgrp").hidden) showGapMenu(false);
  $("boxbar").hidden = !tool("boxbar");
  $("fmebtn").hidden = !tool("fme");
  $("edgesgrp").hidden = !tool("edges");
  if ($("edgesgrp").hidden) showEdgesMenu(false);
  $("qbar").hidden = !tool("quality");
  $("ivbar").hidden = false;  // aucune affichée : « Aucune », avec + et −
  document.body.classList.toggle("no-micset", !tool("micset"));
  $("commentbox").hidden = !(D.reset != null && tool("comment"));
  ["bandgrp", "viewgrp"].forEach(id => {
    $(id).hidden = [...$(id).children].every(c => c.hidden);
  });
  $("bar1").hidden = $("ivbar").hidden && $("qbar").hidden;
  $("bar1").classList.toggle("first", !$("bar1").hidden);
  $("bar2").classList.toggle("first", $("bar1").hidden);
}
function setTools(ids, on) {  // un ou plusieurs outils, un seul enregistrement
  S.tools = Object.assign({}, S.tools, Object.fromEntries(ids.map(id => [id, on])));
  if (ids.includes("bandonly") && !on && S.bandOnly) $("bandonly").click();
  toolboxChanged(); afterTools();
}
const setTool = (id, on) => setTools([id], on);
function setLabelsShown(codes, on) {
  const now = new Set(S.labelsOn || []);
  codes.forEach(code => { if (on) now.add(code); else now.delete(code); });
  // Dans l'ordre de la liste du projet ; celles d'un autre projet gardées pour lui.
  S.labelsOn = D.labels.map(([c]) => c).filter(c => now.has(c))
    .concat([...now].filter(c => !D.labels.some(([x]) => x === c)));
  toolboxChanged(); afterTools();
}
function afterTools() {
  if (!D) return;
  render(D);
  if (!$("toolbox").hidden) buildToolbox();
  if (view) { list(); draw(); }
}
function toolCheck(box, text, on, change, swatch) {
  const lab = document.createElement("label"), cb = document.createElement("input");
  cb.type = "checkbox"; cb.checked = on;
  cb.onchange = () => { cb.blur(); change(cb.checked); };
  lab.append(cb);
  if (swatch) {
    const dot = document.createElement("span");
    dot.className = "sw"; dot.style.background = swatch; lab.append(dot);
  }
  lab.append(text); box.append(lab);
  return lab;
}
// Une section de la boîte : son titre, « Tout sélectionner » (coché quand toutes ses cases le
// sont ; le cocher les coche toutes, le décocher les décoche toutes), puis ses cases.
// `items` : [texte, coché, (coché) => …, pastille], `all` : (coché) => … pour toutes.
function toolSection(box, title, items, all, hint) {
  const h = document.createElement("h4"); h.textContent = title; box.append(h);
  if (hint) {
    const say = document.createElement("span");
    say.className = "hint"; say.textContent = hint; box.append(say);
  }
  if (!items.length) return;
  toolCheck(box, "Tout sélectionner", items.every(([, on]) => on), all).classList.add("all");
  items.forEach(([text, on, change, swatch]) => toolCheck(box, text, on, change, swatch));
}
function buildToolbox() {
  const box = $("toolbox");
  box.innerHTML = "";
  const head = document.createElement("div");
  head.className = "row"; head.innerHTML = '<b style="flex: 1">Boîte à outils</b>';
  const close = document.createElement("button");
  close.textContent = "×"; close.title = "Fermer"; close.className = "mini";
  close.onclick = () => showToolbox(false);
  head.append(close); box.append(head);
  const hint = document.createElement("span");
  hint.className = "hint";
  hint.textContent = "Cocher les boutons à afficher dans l'encadré ; les autres restent ici."
    + (D && D.project != null ? ` Préréglage du projet « ${D.project} », le même pour tous ses`
      + " annotateurs." : "");
  box.append(hint);
  TOOLS.forEach(([title, items]) => toolSection(box, title,
    items.map(([id, name]) => [name, tool(id), on => setTool(id, on)]),
    on => setTools(items.map(([id]) => id), on)));
  if (D) {
    const def = defaultLabel();
    const codes = D.labels.map(([c]) => c);
    toolSection(box, "Étiquettes",
      D.labels.map(([code, name]) => [name, (S.labelsOn || []).includes(code),
        on => setLabelsShown([code], on), `rgb(${rgb(code)})`]),
      on => setLabelsShown(codes, on),
      def ? `Aucune cochée : chaque fenêtre est « ${def[1]} ». Touches 1 à 9 : les étiquettes`
        + " cochées, dans l'ordre."
      : D.choose_label ? "Plusieurs cibles : en cocher au moins une pour tracer. Touches 1 à 9 :"
        + " les étiquettes cochées, dans l'ordre." : "");
  }
  const reset = document.createElement("button");
  reset.textContent = "Revenir aux réglages de départ";
  reset.onclick = () => { S.tools = {}; S.labelsOn = []; toolboxChanged(); afterTools(); };
  box.append(reset);
}
function showToolbox(on) {
  $("toolbox").hidden = !on; $("toolbtn").classList.toggle("on", on);
  if (on) buildToolbox();
  setHeight();
}
$("toolbtn").onclick = () => showToolbox($("toolbox").hidden);
function showEdgesMenu(on) {
  $("edgespop").hidden = !on; $("edgesmenu").classList.toggle("on", on);
  $("edgesmenu").setAttribute("aria-expanded", String(on));
}
$("edgesmenu").onclick = () => showEdgesMenu($("edgespop").hidden);
EDGE_IDS.forEach(z => {
  const cb = $(`edge-${z}`), num = $(`edge-${z}-w`);
  cb.onchange = () => { edgeZones()[z].on = cb.checked; edgesChanged(); };
  // Une largeur tapée se voit aussitôt ; elle allume sa zone (et seulement elle).
  num.oninput = () => {
    if (String(num.value).trim() === "" && (z === "start" || z === "end")) {
      Object.assign(edgeZones()[z], {w: null, on: true});  // vide : ceux de l'apprentissage
      cb.checked = true; edgesChanged(false); return;
    }
    const v = parseFloat(String(num.value).replace(",", "."));
    if (!Number.isFinite(v) || v < 0) return;
    Object.assign(edgeZones()[z], {w: Math.min(v, EDGE_MAX[z]), on: v > 0});
    cb.checked = v > 0;
    edgesChanged(false);
  };
});
$("edge-train").onclick = () => {
  const zones = edgeZones();
  Object.assign(zones.start, {w: null, on: true});
  Object.assign(zones.end, {w: null, on: true});
  edgesChanged();
};
function edgesChanged(refill = true) {
  if (S.edges === false) S.edges = true;  // régler une zone l'affiche
  saveSettings();
  if (refill) showSettings();
  else { $("edges").classList.add("on"); $("edges").setAttribute("aria-pressed", "true"); }
  if (D && view) draw();
}
// Un clic ailleurs ferme la boîte à outils et le choix des zones tampons.
document.addEventListener("mousedown", e => {
  if (!$("toolbox").hidden && !$("toolbox").contains(e.target) && e.target !== $("toolbtn")) {
    showToolbox(false);
  }
  if (!$("edgespop").hidden && !$("edgesgrp").contains(e.target)) showEdgesMenu(false);
  if (!$("gappop").hidden && !$("gapgrp").contains(e.target)) showGapMenu(false);
});
// Étiquette proposée d'ici : affichée dès qu'elle arrive dans la liste (par son code, ou son nom).
const pendingShow = new Set();
function showPending() {
  if (!pendingShow.size) return;
  let shown = false;
  D.labels.forEach(([code, name]) => {
    const key = [code, name.toLowerCase()].find(k => pendingShow.has(k));
    if (key === undefined) return;
    pendingShow.delete(key);
    if (!(S.labelsOn || []).includes(code)) {
      S.labelsOn = [...(S.labelsOn || []), code]; shown = true;
    }
  });
  if (shown) toolboxChanged();
}
function showSettings() {
  ["lo", "hi"].forEach((id, k) => {
    $(id).value = (S.band[k] / 1000).toFixed(digits(1));
    $(id).step = fineHz() ? "0.001" : "0.1";
    $(id).max = String(Math.max(24, D ? fmax() / 1000 : 0));  // au-delà de 48 kHz : ultrasons
  });
  $("bandonly").classList.toggle("on", !!S.bandOnly);
  $("bandonly").setAttribute("aria-pressed", String(!!S.bandOnly));
  $("edges").classList.toggle("on", S.edges !== false);  // allumé tant qu'on ne l'a pas éteint
  $("edges").setAttribute("aria-pressed", String(S.edges !== false));
  $("slope").value = String(S.slope);
  ["boxt", "boxtf"].forEach(id => $(id).classList.toggle("on", $(id).value === boxKind()));
  $("fmebtn").classList.toggle("on", !!S.fme);
  $("fmebtn").setAttribute("aria-pressed", String(!!S.fme));
  showGap();
  EDGE_IDS.forEach(z => {
    const e = edgeZones()[z];
    $(`edge-${z}`).checked = !!e.on;
    if (document.activeElement !== $(`edge-${z}-w`)) {
      $(`edge-${z}-w`).value = e.w == null ? "" : String(e.w);
    }
  });
  [...$("mics").children].forEach((card, i) => {
    const m = mic(i), q = c => card.querySelector(c);
    q(".gain").value = m.gain; q(".gainv").textContent = `+${m.gain} dB`;
    q(".range").value = String(m.range); q(".rangev").textContent = `${m.range} dB`;
    q(".contrastv").textContent = String(m.contrast);
    q(".cless").disabled = m.contrast <= 0; q(".cmore").disabled = m.contrast >= 8;
    card.classList.toggle("on", i === shownTrack());
  });
}
// Volume, filtre dynamique et contraste : propres à chaque micro (gains différents) ;
// un ancien réglage commun sert de départ aux deux.
const MIC_DEFAULT = {gain: 0, range: 60, contrast: 4};
function mic(i) {
  S.mics = S.mics || [];
  while (S.mics.length <= i) {
    S.mics.push({gain: S.gain ?? MIC_DEFAULT.gain, range: S.range ?? MIC_DEFAULT.range,
                 contrast: S.contrast ?? MIC_DEFAULT.contrast});
  }
  // Réglage enregistré avant qu'un champ existe (le volume) : sans valeur, le gain vaudrait
  // NaN, que Web Audio refuse en levant une erreur qui couperait tout `applyAudio`.
  for (const [k, v] of Object.entries(MIC_DEFAULT)) {
    if (!Number.isFinite(S.mics[i][k])) S.mics[i][k] = k === "gain" ? (S.gain ?? v) : v;
  }
  return S.mics[i];
}
function micCards() {  // un encadré par micro, refait quand les micros changent
  const box = $("mics"), names = D.audios.map(a => a.name).join("|");
  if (box.dataset.names === names) return;
  box.dataset.names = names;
  box.innerHTML = ""; box.style.setProperty("--n", Math.max(1, D.audios.length));
  D.audios.forEach((a, i) => {
    const card = document.createElement("div");
    card.className = "mic";
    card.innerHTML = `<div class="mic-set">
      <span title="Gain manuel appliqué à l'écoute de ce micro">
        <span class="lbl">Volume</span>
        <input type="range" class="gain" min="0" max="30" step="1">
        <span class="val gainv"></span></span>
      <span title="Seuls les sons à moins de N dB des plus forts gardent une couleur">
        <span class="lbl">Filtre dynamique</span>
        <input type="range" class="range" min="30" max="90" step="10">
        <span class="val rangev"></span></span>
      <span title="Assombrit les sons moyens (bruit de fond), garde les plus forts">
        <span class="lbl">Contraste</span> <button class="cless">－</button>
        <span class="val contrastv"></span> <button class="cmore">＋</button></span>
      </div><div class="mic-audio"></div>
      <button class="mic-btn" title="Afficher ce micro sur le spectrogramme et l'écouter (la
 vue et la lecture continuent ; l'autre micro joue en silence)"></button>`;
    const q = c => card.querySelector(c);
    q(".mic-btn").textContent = a.name;
    q(".mic-btn").onclick = () => setChannel(i);
    const changedMic = () => {
      showSettings(); saveSettings();
      if (i === shownTrack()) draw();
      prepSoon();
    };
    q(".gain").oninput = () => {
      mic(i).gain = +q(".gain").value; showSettings(); applyAudio(); saveSettings();
    };
    q(".range").oninput = () => { mic(i).range = +q(".range").value; changedMic(); };
    const contrast = c => { mic(i).contrast = Math.max(0, Math.min(8, c)); changedMic(); };
    q(".cless").onclick = () => contrast(mic(i).contrast - 1);
    q(".cmore").onclick = () => contrast(mic(i).contrast + 1);
    card.addEventListener("mousedown", e => {
      if (e.target.tagName === "BUTTON") e.preventDefault();
    });
    box.appendChild(card);
  });
}
// Passe-haut et passe-bas de Butterworth d'ordre 2n, chacun fait de n biquads d'ordre 2 dont
// les Q sont ceux des paires de pôles : −3 dB pile sur la frontière, puis 12 n dB par octave.
// (Mettre des biquads à Q = 0,707 en cascade amollirait le coude.) Web Audio lit le Q d'un
// passe-haut ou d'un passe-bas en dB (α = sin ω0 / (2·10^(Q/20))) : on lui passe 20 log10 Q,
// sinon chaque étage bombe à la coupure (+1,9 dB à 24 dB/oct, +17 dB à 96 dB/oct). En mode
// FFT, ils laissent tout passer : c'est le son lu qui est déjà filtré (`applyFFT`).
const stages = () => S.slope === "fft" ? 1 : S.slope / 12;
function butterQ(n) {
  return Array.from({length: n}, (_, k) => 1 / (2 * Math.cos((2 * k + 1) * Math.PI / (4 * n))));
}
function wire(g) {
  g.source.disconnect(); [...g.hp, ...g.lp].forEach(f => f.disconnect());
  const qs = butterQ(stages()).map(q => 20 * Math.log10(q));  // Q en dB pour Web Audio
  g.hp = qs.map(Q => new BiquadFilterNode(actx, {type: "highpass", Q}));
  g.lp = qs.map(Q => new BiquadFilterNode(actx, {type: "lowpass", Q}));
  [g.source, ...g.hp, ...g.lp, g.gain].reduce((a, b) => (a.connect(b), b));
}
// Les deux micros jouent ensemble ; seul celui affiché (`active`) s'entend, l'autre a un gain
// nul : changer de micro bascule le son sans couper la lecture.
function applyAudio() {
  graphs.forEach((g, i) => {
    if (g.hp.length !== stages()) wire(g);
    // Ralenti (`slow`) : une fréquence f s'entend à f / slow, la bande aussi.
    const nyq = actx.sampleRate / 2, on = S.bandOnly && S.slope !== "fft";
    const lo = on ? Math.max(S.band[0] / slow, 10) : 10;
    const hi = on ? Math.min(S.band[1] / slow, nyq * 0.99) : nyq * 0.99;
    g.hp.forEach(f => f.frequency.value = lo);
    g.lp.forEach(f => f.frequency.value = hi);
    g.gain.gain.value = i === active ? Math.pow(10, mic(i).gain / 20) : 0;
  });
  clearTimeout(fftTimer);  // pas à chaque pas d'un glisser
  fftTimer = setTimeout(() => { applyFFT(); prepareNext(); }, 250);
}

// --- Mode FFT : tout l'extrait passe en fréquences, ce qui sort de la bande est mis à zéro, on
// revient au signal et le lecteur bascule sur ce son, au même instant. Seule la piste écoutée
// (`active`) est filtrée en premier, puis l'autre, d'avance et même hors du mode FFT.
let fftTimer = null;
function fftInPlace(re, im, inverse) {
  const n = re.length;
  for (let i = 1, j = 0; i < n; i++) {
    let bit = n >> 1;
    for (; j & bit; bit >>= 1) j ^= bit;
    j ^= bit;
    if (i < j) { [re[i], re[j]] = [re[j], re[i]]; [im[i], im[j]] = [im[j], im[i]]; }
  }
  for (let size = 2; size <= n; size *= 2) {
    const half = size / 2, a0 = (inverse ? 2 : -2) * Math.PI / size;
    for (let j = 0; j < half; j++) {
      const c = Math.cos(a0 * j), sn = Math.sin(a0 * j);
      for (let a = j; a < n; a += size) {
        const b = a + half;
        const tr = c * re[b] - sn * im[b], ti = c * im[b] + sn * re[b];
        re[b] = re[a] - tr; im[b] = im[a] - ti; re[a] += tr; im[a] += ti;
      }
    }
  }
}
// Au-delà de LONG échantillons (350 s à 48 kHz, 44 s à 384 kHz), l'extrait est filtré par blocs
// (d'un seul tenant, 300 s à 384 kHz demandaient 2 Go), et seulement quand on veut l'écouter.
const LONG = 2 ** 24;
// `x` : flottants, ou entiers 16 bits (`pcm16`) ; le son rendu est du même type.
function brickwall(x, rate, lo, hi, long = LONG) {
  const len = x.length, whole = x instanceof Int16Array;
  const out = whole ? new Int16Array(len) : new Float32Array(len);
  let n = 1; while (n < len + rate) n *= 2;  // au moins 1 s de zéros : pas de repliement
  let edge = 0, step = len;
  if (n > long) {  // blocs qui se recouvrent d'une demi-seconde de chaque côté, jetée ensuite
    edge = Math.ceil(rate / 2);
    n = long / 8; while (n < 4 * edge) n *= 2;
    step = n - 2 * edge;
  }
  const re = new Float64Array(n), im = new Float64Array(n);
  for (let at = 0; at < len; at += step) {
    const from = Math.max(0, at - edge), lead = at - from;
    re.fill(0); im.fill(0);
    re.set(x.subarray(from, Math.min(len, at + step + edge)));
    fftInPlace(re, im, false);
    for (let k = 0; k < n; k++) {
      const f = Math.min(k, n - k) * rate / n;
      if (f < lo || f > hi) { re[k] = 0; im[k] = 0; }
    }
    fftInPlace(re, im, true);
    for (let i = 0, m = Math.min(step, len - at); i < m; i++) {
      const y = re[lead + i] / n;
      out[at + i] = whole ? Math.max(-32768, Math.min(32767, Math.round(y))) : y;
    }
  }
  return out;
}
// Chromium ne décode ni ne lit un son sous 3 kHz (hydrophone à 2 kHz, F67 ; essayé dans Edge) : la
// page restait vide et muette. Ses échantillons sont lus dans le WAV (`pcm16`, `decodeTrack`), et
// le lecteur reçoit le même son à un multiple de son taux, au moins 8 kHz, points intermédiaires
// en ligne droite (reflets au-dessus de la moitié du taux, à l'écoute seulement).
const LOW_RATE = 3000;
function playable(x, rate) {
  if (rate >= LOW_RATE) return [x, rate];
  const k = Math.ceil(8000 / rate), out = new x.constructor(x.length * k);
  for (let i = 0; i < x.length; i++) {
    const a = x[i], b = x[Math.min(i + 1, x.length - 1)];
    for (let j = 0; j < k; j++) out[i * k + j] = a + (b - a) * j / k;
  }
  return [out, rate * k];
}
function sourceURL(data, type) {  // ce que lit un lecteur : le fichier tel quel, sauf sous 3 kHz
  const rate = nativeRate(data), x = rate && rate < LOW_RATE ? pcm16(data) : null;
  return x ? wavURL(x, rate) : URL.createObjectURL(new Blob([data], {type}));
}
function wavURL(x, rate) {  // WAV 16 bits mono
  [x, rate] = playable(x, rate);
  const v = new DataView(new ArrayBuffer(44 + 2 * x.length));
  const txt = (o, t) => [...t].forEach((ch, k) => v.setUint8(o + k, ch.charCodeAt(0)));
  txt(0, "RIFF"); v.setUint32(4, 36 + 2 * x.length, true); txt(8, "WAVEfmt ");
  v.setUint32(16, 16, true); v.setUint16(20, 1, true); v.setUint16(22, 1, true);
  v.setUint32(24, rate, true); v.setUint32(28, 2 * rate, true); v.setUint16(32, 2, true);
  v.setUint16(34, 16, true); txt(36, "data"); v.setUint32(40, 2 * x.length, true);
  if (x instanceof Int16Array) new Int16Array(v.buffer, 44).set(x);
  else for (let i = 0; i < x.length; i++) {
    v.setInt16(44 + 2 * i, Math.max(-1, Math.min(1, x[i])) * 32767, true);
  }
  return URL.createObjectURL(new Blob([v.buffer], {type: "audio/wav"}));
}
// Le dernier son filtré de chaque lecteur reste en mémoire (`el._fft`) : décocher puis recocher
// « n'écouter qu'elle » le remet aussitôt, sans refaire la FFT ; seule une nouvelle bande la
// relance (et libère l'ancien son).
function swapSource(el, url, key) {
  const t = el.currentTime, playing = !el.paused;
  if (key && el._fft?.key !== key) {
    if (el._fft) URL.revokeObjectURL(el._fft.url);
    el._fft = {key, url};
  }
  el._key = key; el.src = url; setRate(el);
  el.addEventListener("loadedmetadata", () => {
    el.currentTime = t; if (playing) el.play();
  }, {once: true});
}
// --- Ultrasons (B4 de l'audit de portabilité) ---------------------------------------------
// `decodeAudioData` rééchantillonne au taux de sortie (48 kHz d'ordinaire) : un fichier à 96,
// 256 ou 384 kHz y perdait tout au-delà de 24 kHz, à la vue comme à l'écoute. Une piste plus
// rapide que la sortie est décodée à son taux (`OfflineAudioContext`), la vue monte jusqu'à sa
// moitié (`fmax`), et « Ralenti ×10 » (expansion de temps) rend les ultrasons audibles. Ses
// échantillons restent en entiers 16 bits (300 s à 384 kHz : 230 Mo, au lieu de 460 en
// flottants), lus sur place dans un WAV (`pcm16`) : rien de plus que le fichier chargé.
let slow = 1;
// Blocs d'un WAV : {nom : [début, taille]} ; un fichier coupé rend ceux qu'on a pu lire.
function wavBlocks(b) {
  const out = {}, tag = o => String.fromCharCode(...[0, 1, 2, 3].map(k => b.getUint8(o + k)));
  if (b.byteLength < 12 || tag(0) !== "RIFF" || tag(8) !== "WAVE") return out;
  for (let o = 12; o + 8 <= b.byteLength; ) {
    const size = b.getUint32(o + 4, true);
    out[tag(o)] = [o + 8, Math.min(size, b.byteLength - o - 8)];
    o += 8 + size + (size & 1);  // blocs alignés sur 2 octets
  }
  return out;
}
// Échantillons d'un WAV mono en entiers 16 bits (ce que le poste écrit), vus dans le fichier
// chargé, sans copie ; null pour un autre format.
function pcm16(data) {
  const b = new DataView(data), {"fmt ": fmt, data: x} = wavBlocks(b);
  if (!fmt || fmt[1] < 16 || !x) return null;
  const [kind, tracks, bits] = [0, 2, 14].map(k => b.getUint16(fmt[0] + k, true));
  return kind === 1 && tracks === 1 && bits === 16
    ? new Int16Array(data, x[0], x[1] >> 1) : null;
}
function toInt16(x) {
  const out = new Int16Array(x.length);
  for (let i = 0; i < x.length; i++) {
    out[i] = Math.max(-32768, Math.min(32767, Math.round(x[i] * 32768)));
  }
  return out;
}
// Taux d'échantillonnage écrit dans l'en-tête d'un WAV (bloc « fmt ») ou d'un FLAC
// (STREAMINFO) ; null pour un autre format.
function nativeRate(data) {
  const b = new DataView(data), tag = o => String.fromCharCode(
    b.getUint8(o), b.getUint8(o + 1), b.getUint8(o + 2), b.getUint8(o + 3));
  try {
    const fmt = wavBlocks(b)["fmt "];
    if (fmt) return b.getUint32(fmt[0] + 4, true) || null;
    if (tag(0) === "fLaC") {
      return ((b.getUint8(18) << 12) | (b.getUint8(19) << 4) | (b.getUint8(20) >> 4)) || null;
    }
  } catch (e) {}
  return null;
}
function setRate(el) {
  el.preservesPitch = el.mozPreservesPitch = el.webkitPreservesPitch = slow === 1;
  el.defaultPlaybackRate = el.playbackRate = 1 / slow;
}
function ultrasound() {  // une piste décodée au-delà du taux de sortie ?
  return !!(buffers.native && actx && buffers.native > actx.sampleRate);
}
function showSlow() {
  const on = ultrasound();
  if (!on && slow !== 1) { slow = 1; players.forEach(setRate); applyAudio(); }
  $("slow").hidden = !on;
  $("slow").classList.toggle("on", slow !== 1);
  $("slow").setAttribute("aria-pressed", String(slow !== 1));
  if (on && !$("status").textContent) {
    $("status").textContent = `fichier à ${buffers.native / 1000} kHz` +
      (slow === 1 ? ` : au-delà de ${actx.sampleRate / 2000} kHz, inaudible sans ralenti` : "");
  }
}
$("slow").onclick = () => {
  slow = slow === 1 ? 10 : 1;
  players.forEach(setRate); applyAudio();
  $("status").textContent = ""; showSlow();
};
// Bande filtrée d'avance (mode FFT), case « n'écouter qu'elle » cochée ou non : la cocher
// bascule aussitôt sur un son déjà calculé. `fftKey` : le son à faire jouer.
// Le son filtré se calcule toujours en arrière-plan, filtre FFT choisi ou non : d'abord pour la
// piste écoutée, puis pour l'autre. Choisir « FFT » ou changer de micro bascule alors aussitôt.
const fftWant = () => S.band.join("-");
const fftKey = () => S.bandOnly && S.slope === "fft" ? fftWant() : "";
const FILTERING = "filtrage FFT…";
function filteringDone() {
  if ($("status").textContent === FILTERING && !players[active]?._busy) {
    $("status").textContent = "";
  }
}
function applyFFT() {
  const first = active;
  fftTrack(first).then(() => {
    if (active === first) players.forEach((_, i) => { if (i !== first) fftTrack(i); });
  });
}
function fftTrack(i) {
  const key = fftKey(), want = fftWant(), el = players[i];
  if (!el) return Promise.resolve();
  if (i === active && el._key !== key) {
    if (!key) swapSource(el, el._orig, "");
    else if (el._fft?.key === key) swapSource(el, el._fft.url, key);
  }
  if (el._key === want || el._fft?.key === want) return Promise.resolve();
  // Long extrait à ultrasons : filtré à la demande, pas d'avance (LONG).
  if ((!key || i !== active) && buffers.some(b => b.length > LONG)) return Promise.resolve();
  if (key && i === active) $("status").textContent = FILTERING;  // on l'attend pour écouter
  if (el._busy === want) return Promise.resolve();
  if (!buffers[i]) {
    const d = decode(i);
    return d ? d.then(() => buffers[i] ? fftTrack(i) : undefined) : Promise.resolve();
  }
  el._busy = want;
  const token = loading, rate = buffers.rate;
  return filtered(buffers[i], rate, Math.max(S.band[0], 1), S.band[1]).then(out => {
    if (el._busy === want) el._busy = null;
    if (token !== loading) return;
    // Case décochée, autre bande, autre lecteur : le son filtré est gardé pour plus tard, mais
    // le lecteur n'y bascule pas.
    if (fftKey() !== want || active !== i) {
      if (!el._fft || el._fft.key !== el._key) {  // sans libérer le son en cours de lecture
        if (el._fft) URL.revokeObjectURL(el._fft.url);
        el._fft = {key: want, url: wavURL(out, rate)};
      }
      if (!el._busy) filteringDone();
      return;
    }
    swapSource(el, wavURL(out, rate), want);
    filteringDone();
  });
}
// La FFT tourne dans un fil à part (Web Worker) : l'interface ne gèle pas pendant le filtrage,
// ni pendant celui de l'extrait suivant, préparé en cours d'annotation. Sans Worker (refusé
// par le navigateur), elle se fait sur place.
let worker, jobId = 0;
const jobs = new Map();
function filtered(x, rate, lo, hi) {
  if (worker === undefined) {
    try {
      const code = `const LONG = ${LONG};\n${fftInPlace}\n${brickwall}\nonmessage = e => {
        const {id, x, rate, lo, hi} = e.data, y = brickwall(x, rate, lo, hi);
        postMessage({id, y}, [y.buffer]);
      };`;
      worker = new Worker(URL.createObjectURL(new Blob([code], {type: "text/javascript"})));
      worker.onmessage = e => { jobs.get(e.data.id).ok(e.data.y); jobs.delete(e.data.id); };
      worker.onerror = () => {
        worker = null;
        jobs.forEach(({ok, args}) => ok(brickwall(...args))); jobs.clear();
      };
    } catch (e) { worker = null; }
  }
  if (!worker) return new Promise(ok => setTimeout(() => ok(brickwall(x, rate, lo, hi)), 30));
  const id = ++jobId, copy = x.slice();
  return new Promise(ok => {
    jobs.set(id, {ok, args: [x, rate, lo, hi]});
    worker.postMessage({id, x: copy, rate, lo, hi}, [copy.buffer]);
  });
}
function setBand(lo, hi) {
  const least = minBandHz(), step = fineHz() ? 1 : 10;
  lo = Math.max(0, Math.min(lo, hi - least)); hi = Math.max(hi, lo + least);
  S.band = [Math.round(lo / step) * step, Math.round(hi / step) * step];
  S.bandBy = Object.assign({}, S.bandBy, {[S.bandFor || "Blanci"]: S.band});
  showSettings(); applyAudio(); saveSettings();
  if (S.bandOnly) moved(); else draw();  // spectrogramme filtré : recalculé une fois au repos
}
$("lo").onchange = () => setBand(+$("lo").value * 1000, S.band[1]);
$("hi").onchange = () => setBand(S.band[0], +$("hi").value * 1000);
$("bandonly").onclick = () => {
  S.bandOnly = !S.bandOnly; showSettings(); applyAudio(); applyFFT(); saveSettings();
  if (D && view) draw();
};
$("slope").onchange = () => {
  const v = $("slope").value; S.slope = v === "fft" ? v : +v; applyAudio(); saveSettings();
  if (D && view) draw();
};
// Choisir un micro : son spectrogramme (même vue, même zoom) et son son ; la lecture continue,
// le lecteur choisi est recalé sur l'autre s'ils ont dérivé.
function setChannel(c) {
  forcedTrack = null; S.channel = c;
  if (S.channelFor) S.channelBy = Object.assign({}, S.channelBy, {[S.channelFor]: c});
  saveSettings();
  const prev = players[active];
  if (players.length && active !== shownTrack()) {
    active = shownTrack();
    const p = players[active];
    if (prev && p && Math.abs(p.currentTime - prev.currentTime) > SYNC) {
      p.currentTime = prev.currentTime;
    }
    applyAudio(); applyFFT(); emit();
  }
  showSettings(); draw(); decode(shownTrack()); prepSoon();
}
const SYNC = 0.03;  // écart (s) au-delà duquel un lecteur est recalé sur l'autre

// --- Étiquette des intervalles : un bouton par étiquette, toujours visibles ---------------
// Deux choses distinctes : l'étiquette des prochains intervalles (touches 1 à 4, ou un clic
// quand rien n'est sélectionné) et celle de l'intervalle sélectionné (un clic la change, sans
// toucher à celle des prochains).
const rgb = label => COLORS[label] || [200, 200, 200];
const labelName = code =>
  (D.names && D.names[code]) || (D.labels.find(([c]) => c === code) || [code, code])[1];
// Crayon des étiquettes (✎) : `editingLabels` ; `renaming` : code de celle qu'on renomme.
// Retrait de qualités (« − ») : un clic sur l'une la retire de la liste.
let editingLabels = false, renaming = null, removingQualities = false, actionNonce = 0;
function action(type, data) {
  emit({action: Object.assign({type, nonce: `${Date.now()}-${++actionNonce}`}, data)});
}
function showTypes() {
  const current = selected >= 0 ? intervals[selected].label : null;
  [...$("ivbtns").querySelectorAll("button")].forEach(b => {
    const on = b.value === newLabel;
    b.classList.toggle("on", on);
    b.classList.toggle("sel", b.value === current);
    b.style.background = on ? `rgb(${rgb(b.value)})` : `rgba(${rgb(b.value)}, 0.15)`;
    b.style.boxShadow = on ? `0 0 16px -4px rgb(${rgb(b.value)})` : "";
  });
}
function setNext(code) { newLabel = code; showTypes(); }  // prochains intervalles seulement
function setType(code) {  // clic : l'intervalle sélectionné s'il y en a un, sinon les prochains
  if (editingLabels) { startRename(code); return; }
  if (selected < 0) setNext(code);
  else if (intervals[selected].label !== code) { intervals[selected].label = code; changed(); }
}
// Qualité : un intervalle a la sienne (un même extrait mêle chants nets et lointains).
function showQualities() {
  const current = selected >= 0 ? intervals[selected].quality : newQuality;
  [...$("qbtns").querySelectorAll("button")]
    .forEach(b => b.classList.toggle("on", (b.value || null) === current));
}
function setQuality(q) {  // qualité des prochains intervalles, et de l'intervalle sélectionné
  if (removingQualities) {
    if (q) action("remove_quality", {quality: q});
    return;
  }
  newQuality = q;
  if (selected >= 0 && intervals[selected].quality !== q) {
    intervals[selected].quality = q; changed();
  } else showQualities();
}

// --- Échanges avec Streamlit ----------------------------------------------------------------
function send(type, data) {
  window.parent.postMessage(Object.assign({isStreamlitMessage: true, type}, data), "*");
}
function setHeight() { send("streamlit:setFrameHeight", {height: document.body.scrollHeight}); }
const round = t => Math.round(t * 100) / 100;
// `extra` : {add_label} (nouvelle étiquette, lu aussi par le paquet d'écoute) ou {action} (une
// demande au poste : étiquette proposée ou retirée, qualité, « Valider »), chacune avec son
// `nonce` pour n'être traitée qu'une fois.
// Copie de sauvegarde des intervalles dans le navigateur (par extrait et annotateur) : un
// « Actualiser le cadre », un F5 ou un plantage ne perd plus le travail en cours. Effacée à
// l'envoi ; les 30 plus récentes seulement.
const BACKUP = "kit-viewer-work";
const backupKey = () => `${D.extract}|${D.ivkey}`;
function backupRead() {
  try {
    return JSON.parse(store.getItem(BACKUP) ?? store.getItem("blanci-viewer-work")) || {};
  } catch (e) { return {}; }
}
function backupWrite(all) {
  try {
    const keep = Object.entries(all).sort((a, b) => b[1].t - a[1].t).slice(0, 30);
    store.setItem(BACKUP, JSON.stringify(Object.fromEntries(keep)));
  } catch (e) {}
}
function backupSave(list) {
  const all = backupRead(); all[backupKey()] = {t: Date.now(), iv: list}; backupWrite(all);
}
function backupClear(key) {
  const all = backupRead(); delete all[key || backupKey()]; backupWrite(all);
}
// Une fenêtre reçue ([début, fin, label, qualité, piste, f basse, f haute, FME, commentaire]) :
// la piste est celle qu'on écoutait en la traçant (`shownTrack`), gardée quand on déplace ses
// bords ou qu'on change d'étiquette ; null quand elle n'est pas connue (envoi d'avant, paquet
// relu). Bande (Hz) : null pour une fenêtre en temps seulement (toute la hauteur).
const ivOf = ([t0, t1, l, q, ch, f0, f1, fme, note]) => ({
  t0, t1, label: l, quality: q || null, channel: ch ?? null, f0: f0 ?? null, f1: f1 ?? null,
  fme: fme ?? null, note: note || null});
const hzRound = f => f == null ? null : Math.round(f);
// La FME envoyée est celle mesurée ici ; le poste la remesure à l'envoi dans le fichier
// d'origine (`workbench.with_peak_frequencies`).
const ivList = () => intervals.map(i => [round(i.t0), round(i.t1), i.label, i.quality,
  i.channel, hzRound(i.f0), hzRound(i.f1), fmeOf(i), i.note || null]);
function emit(extra, keepBackup) {
  const list = ivList();
  if (extra && extra.action && extra.action.type === "submit") backupClear();
  else if (!keepBackup) backupSave(list);
  send("streamlit:setComponentValue", {dataType: "json", value: Object.assign({
    key: D.extract, ivkey: D.ivkey, channel: shownTrack(),
    comment: $("comment").value, reset: D.reset,
    intervals: list, add_label: null, action: null,
  }, extra || {})});
}
// Crayon (✎) : la croix de chaque étiquette affichée la masque (la décoche dans la boîte à
// outils), l'encadré affiche celles du projet qui ne le sont pas, celles déjà connues, ou en
// crée une ; un clic sur une étiquette la renomme ou la recolore (même code dans la base).
function showEditLabels(on) {
  editingLabels = on; $("newlbl").hidden = !on; $("edlbl").classList.toggle("on", on);
  $("ivbar").classList.toggle("editing", on);
  if (on) suggestions();
  else { $("newname").value = ""; $("newhint").textContent = ""; }
  startRename(null);
  labelPills();
}
const hexOf = code => "#" + rgb(code).map(v => v.toString(16).padStart(2, "0")).join("");
function startRename(code) {
  renaming = D && D.manage ? code : null;
  $("editrow").hidden = renaming == null; $("edithint").textContent = "";
  if (renaming != null) {
    $("editname").value = labelName(code); $("editcolor").value = hexOf(code);
    $("editname").focus(); $("editname").select();
  }
  [...$("ivbtns").querySelectorAll("button")]
    .forEach(b => b.classList.toggle("renaming", b.value === renaming));
  setHeight();
}
$("editno").onclick = () => startRename(null);
$("editok").onclick = () => {
  const name = $("editname").value.trim(), code = renaming;
  if (!name || code == null) { $("editname").focus(); return; }
  const taken = D.labels.concat((D.suggestions || []).map(([c, n]) => [c, n]))
    .find(([c, n]) => c !== code && n.toLowerCase() === name.toLowerCase());
  if (taken) { $("edithint").textContent = `« ${name} » est déjà une autre étiquette.`; return; }
  action("edit_label", {code, name, color: $("editcolor").value.toUpperCase()});
  startRename(null);
};
$("editname").addEventListener("keydown", e => {
  if (e.key === "Enter") $("editok").click(); else if (e.key === "Escape") $("editno").click();
});
// Dans l'encadré, par ordre alphabétique et sans distinction : les étiquettes du projet pas
// encore affichées et celles déjà connues hors du projet (retirées, ou vues dans les
// annotations), avant un nom nouveau, pour ne pas créer un second nom pour la même espèce. Un
// clic l'affiche (la coche dans la boîte à outils, la remet au projet s'il le faut) et l'ouvre
// au renommage.
let pendingRename = null;  // remise au projet demandée au poste : renommée dès son retour
function suggestions() {
  const on = new Set(S.labelsOn || []);
  const items = D.labels.filter(([c]) => !on.has(c))
    .map(([code, name]) => ({code, name, color: `rgb(${rgb(code)})`, known: false}))
    .concat((D.manage ? D.suggestions || [] : [])
      .filter(([c]) => !D.labels.some(([x]) => x === c))
      .map(([code, name, color]) => ({code, name, color, known: true})))
    .sort((a, b) => a.name.localeCompare(b.name, "fr", {sensitivity: "base"}));
  $("suggestrow").hidden = !items.length;
  $("suggest").innerHTML = ""; $("knownnames").innerHTML = "";
  items.forEach(({code, name, color, known}) => {
    const b = document.createElement("button");
    b.textContent = name; b.title = `Afficher « ${name} » et la renommer`;
    b.style.borderColor = color;
    b.style.background = known ? `${color}26` : `rgba(${rgb(code)}, 0.15)`;
    b.onclick = () => {
      if (known) {
        pendingShow.add(code); pendingRename = code;
        action("add_label", {code, name, color: null});
      } else {
        setLabelsShown([code], true); startRename(code);
      }
    };
    $("suggest").appendChild(b);
    const o = document.createElement("option"); o.value = name; $("knownnames").appendChild(o);
  });
  setHeight();
}
$("edlbl").onclick = () => showEditLabels(!editingLabels);
$("newok").onclick = () => {
  const name = $("newname").value.trim();
  if (!name) { $("newname").focus(); return; }
  const same = ([, n]) => n.toLowerCase() === name.toLowerCase();
  const inProject = D.labels.find(same);
  if (inProject) {  // déjà au projet : on l'affiche
    setLabelsShown([inProject[0]], true); $("newname").value = ""; return;
  }
  const known = (D.suggestions || []).find(same);
  const nonce = `${Date.now()}-${++actionNonce}`, color = $("newcolor").value;
  pendingShow.add(known ? known[0] : name.toLowerCase());
  emit({add_label: {name, color, nonce},
        action: {type: "add_label", name, color, code: known ? known[0] : null, nonce}});
  $("newname").value = ""; $("newhint").textContent = "";
};
// Étiquettes de la barre : celles cochées dans la boîte à outils, avec une croix pendant le
// crayon (✎) ; aucune : « Aucune ». Reconstruites quand la liste, les noms, les couleurs, ce qui
// est coché ou le crayon changent.
function labelPills() {
  const pills = shownLabels();
  const sig = JSON.stringify([D.labels, D.colors, S.labelsOn, editingLabels]);
  if (sig === $("ivbtns").dataset.sig) return;
  $("ivbtns").dataset.sig = sig;
  $("ivbtns").innerHTML = "";
  if (!pills.length) {
    const none = document.createElement("span");
    const def = defaultLabel();
    none.className = "none";
    none.textContent = D.choose_label && D.labels.length
      ? "Aucune : en afficher une (✎) pour tracer" : "Aucune";
    none.title = def ? `Aucune étiquette affichée : chaque fenêtre est « ${def[1]} ». Le crayon`
      + " (✎) ou la boîte à outils (🧰) en affichent."
      : D.choose_label && D.labels.length ? "Plusieurs cibles : aucune étiquette par défaut."
        + " Le crayon (✎) ou la boîte à outils (🧰) en affichent ; tracer sans étiquette est"
        + " refusé."
      : "Aucune étiquette : le crayon (✎) en crée.";
    $("ivbtns").appendChild(none);
  }
  pills.forEach(([code, name], k) => {
    const b = document.createElement("button");
    b.value = code; b.textContent = name; b.title = k < 9 ? `Touche ${k + 1}` : name;
    b.style.borderColor = `rgb(${rgb(code)})`;
    b.onclick = () => setType(code);
    if (editingLabels) {
      b.title = D.manage ? "Clic : renommer ou changer la couleur" : name;
      const x = document.createElement("span");
      x.className = "x"; x.textContent = "×";
      x.title = "Masquer (la décocher dans la boîte à outils) ; le crayon la réaffiche";
      x.onclick = e => { e.stopPropagation(); setLabelsShown([code], false); };
      b.appendChild(x);
      b.classList.toggle("renaming", code === renaming);
    }
    $("ivbtns").appendChild(b);
  });
  fixNewLabel();
  showTypes();
}
function showRemoving() {
  if (D) labelPills();
  $("qbtns").classList.toggle("removing", removingQualities);
  $("rmq").classList.toggle("on", removingQualities);
}
$("rmq").onclick = () => { removingQualities = !removingQualities; showRemoving(); };
function showNewQuality(on) {
  $("newq").hidden = !on; $("addq").hidden = on || !D.manage;
  if (on) $("newqname").focus(); else $("newqname").value = "";
  setHeight();
}
$("addq").onclick = () => showNewQuality(true);
$("newqno").onclick = () => showNewQuality(false);
$("newqok").onclick = () => {
  const q = $("newqname").value.trim();
  if (!/^[A-Za-z0-9+\-]{1,8}$/.test(q)) { $("newqname").focus(); return; }
  action("add_quality", {quality: q}); showNewQuality(false);
};
$("newqname").addEventListener("keydown", e => {
  if (e.key === "Enter") $("newqok").click(); else if (e.key === "Escape") $("newqno").click();
});
// Seul un clic de souris envoie l'extrait (detail 0 : clic fabriqué par Entrée ou Espace sur le
// bouton resté au premier plan) ; le bouton ne prend pas non plus le focus au clavier.
$("submit").tabIndex = -1;
$("submit").onclick = e => {
  if (e.detail === 0) return;
  if (D && D.submit && !D.submit.disabled) action("submit", {});
};
$("newname").addEventListener("keydown", e => {
  if (e.key === "Enter") $("newok").click();
  else if (e.key === "Escape") showEditLabels(false);
});
// Commentaire : transmis au poste en sortant du champ ou sur Entrée, et avec « Valider ».
$("comment").addEventListener("change", () => { if (D) emit(); });

function render(args) {
  const fresh = !D || args.extract !== D.extract;
  const nextChanged = !D || JSON.stringify(args.next) !== JSON.stringify(D.next);
  // Autre annotateur, ou autres masqués : mêmes son et vue, autres intervalles.
  const ivChanged = !D || args.ivkey !== D.ivkey;
  const othersChanged = !D || JSON.stringify([args.others, args.history])
    !== JSON.stringify([D.others, D.history]);
  // Zone de commentaire vidée pour un autre extrait, ou après une validation.
  if (fresh || args.reset !== D.reset) $("comment").value = "";
  D = args;
  takeToolbox();
  showPending();
  // Passe-bande (pointillés, « Bande seule ») retenu par détecteur (`S.bandBy`) : le
  // navigateur garde les réglages par adresse, donc par port, pas par détecteur ; un poste de
  // coups de feu ouvert sur le port de Blanci aurait gardé 4,4–5,5 kHz. Les autres réglages
  // d'oreille (volume, gain, contraste, pente, zones tampons) restent communs. Celui gardé
  // avant le template est celui d'A. blanci.
  if (S.band !== undefined && !S.bandBy) { S.bandBy = {Blanci: S.band}; S.bandFor = "Blanci"; }
  if (S.band === undefined) {
    S = {band: D.band, bandOnly: false, gain: 0, range: 60, channel: D.channel,
         tools: S.tools, labelsOn: S.labelsOn};
  }
  const detector = D.detector || "Blanci";
  S.bandBy = S.bandBy || {};
  if (S.bandFor !== detector) { S.band = S.bandBy[detector] || D.band; S.bandFor = detector; }
  S.bandBy[detector] = S.band;
  // Micro retenu par détecteur et par piste réglée (`D.channel`, `audio.channel` : S57 de
  // l'audit de portabilité) : un autre détecteur, ou une autre piste réglée, repart de celle-ci
  // au lieu du micro choisi ailleurs.
  const channelFor = `${detector}|${D.channel}`;
  if (S.channelFor !== channelFor) {
    S.channelBy = S.channelBy || {};
    S.channel = S.channelBy[channelFor] ?? D.channel ?? 0;
    S.channelFor = channelFor;
  }
  if (fresh) forcedTrack = D.track ?? null;
  if (![12, 24, 48, 96, "fft"].includes(S.slope)) S.slope = "fft";
  D.audios.forEach((a, i) => mic(i));
  applyTools();
  // « + » et « − » des qualités, renommer une étiquette : seulement là où la liste se garde
  // (le poste ; pas le paquet d'écoute).
  $("rmq").hidden = !D.manage;
  if ($("newq").hidden) $("addq").hidden = !D.manage;
  if (!D.manage) { removingQualities = false; renaming = null; $("editrow").hidden = true; }
  if (renaming != null && !D.labels.some(([c]) => c === renaming)) startRename(null);
  showRemoving();
  if (pendingRename != null && editingLabels && D.labels.some(([c]) => c === pendingRename)) {
    const code = pendingRename;
    pendingRename = null; startRename(code);
  }
  // Qualités : reconstruites quand la liste change (qualité ajoutée ou retirée).
  const qualitySig = JSON.stringify(D.qualities);
  if (qualitySig !== $("qbtns").dataset.sig) {
    $("qbtns").dataset.sig = qualitySig; $("qbtns").innerHTML = "";
    ["—", ...D.qualities].forEach((q, k) => {
      const b = document.createElement("button");
      b.value = k ? q : ""; b.textContent = q; b.onclick = () => setQuality(k ? q : null);
      if (k) { b.dataset.q = q; b.title = MEDALS[q] ? `${q}, ${MEDALS[q]}` : q; }
      $("qbtns").appendChild(b);
    });
    if (newQuality && !D.qualities.includes(newQuality)) newQuality = null;
  }
  fixNewLabel();
  micCards();
  if (editingLabels) suggestions();
  $("submit").hidden = !D.submit;
  if (D.submit) {
    $("submit").textContent = D.submit.label; $("submit").disabled = !!D.submit.disabled;
    $("submit").title = D.submit.help || "Valider l'annotation";
  }
  $("notes").innerHTML = "";
  (D.notes || []).forEach(t => {
    const div = document.createElement("div"); div.textContent = t; $("notes").appendChild(div);
  });
  // Étiquettes : reconstruites quand la liste ou les couleurs changent (étiquette ajoutée).
  Object.assign(COLORS, D.colors || {});
  labelPills();
  showSettings();
  if (fresh) {
    view = {t0: D.t0, t1: D.t1, f0: 0, f1: D.fview};
    intervals = (D.intervals || [])
      .map(ivOf);
    // Travail non envoyé retrouvé dans le navigateur (cadre actualisé, page rechargée).
    const saved = backupRead()[backupKey()];
    const same = saved && JSON.stringify(saved.iv) === JSON.stringify(D.intervals || []);
    if (saved && !same) intervals = saved.iv.map(ivOf);
    // Le poste (ou le paquet d'écoute) reçoit tout de suite le micro montré, et les intervalles
    // retrouvés s'il y en a : un « rien » envoyé sans geste garde la piste écoutée, même quand
    // le micro choisi d'habitude n'est pas celui que le poste croyait (S57).
    const restored = saved && !same;
    setTimeout(() => emit(undefined, !restored), 0);
    selected = -1; otherSel = null; vmax = []; specKey = ""; ownHidden = false;
    fmeCache.clear(); $("bubble")._sig = null;
    specView = null; settling = false; buffers = [];
    if (wide) clearTimeout(wide.timer);
    wide = null;
    load();
    list();
  } else {
    if (ivChanged) {
      intervals = (D.intervals || [])
        .map(ivOf);
      selected = -1;
    }
    if (othersChanged) otherSel = null;
    if (ivChanged || othersChanged) list();
    if (nextChanged) prepareNext();
  }
  resize(); setHeight();
}

// --- Audio : chargé en mémoire (lecture n'importe où), décodé pour le spectrogramme --------
async function load() {
  const token = ++loading;
  players.forEach(p => {
    p.pause(); URL.revokeObjectURL(p._orig); if (p._fft) URL.revokeObjectURL(p._fft.url);
  });
  const slots = [...$("mics").querySelectorAll(".mic-audio")];
  slots.forEach(s => { s.innerHTML = ""; });
  players = []; graphs = []; active = shownTrack(); raw = []; decoding = [];
  prepToken++;  // la préparation en cours visait cet extrait ou un autre : on reprend ce qu'elle a
  // Ce qui était préparé pour cet extrait passe au chargement ; le reste (l'extrait d'après)
  // reste en réserve, `prepareNext` le reprend ou le libère.
  given = {};
  for (const [src, p] of Object.entries(ahead)) {
    if (D.audios.some(a => a.src === src)) { given[src] = p; delete ahead[src]; }
  }
  $("status").textContent = "chargement de l'audio…";
  if (!actx) actx = new (window.AudioContext || window.webkitAudioContext)();
  const data = await Promise.all(D.audios.map(a =>
    given[a.src]?.raw || fetch(a.src).then(r => r.arrayBuffer())));
  if (token !== loading) return;
  raw = data;
  // Un lecteur par micro, dans son encadré ; lancer, arrêter ou déplacer l'un fait de même
  // avec l'autre. Lancer un micro à la main le choisit (`_auto` : lancé par l'autre).
  D.audios.forEach((a, i) => {
    const el = document.createElement("audio");
    el.controls = true; el.preload = "auto";
    // `a.type` : FLAC dans le paquet d'écoute en page web (`annotation/web/poste.html`).
    el.src = el._orig = sourceURL(data[i], a.type || "audio/wav");
    el._key = ""; el._fft = given[a.src]?.fft; setRate(el);
    const source = actx.createMediaElementSource(el);
    const g = {source, hp: [], lp: [], gain: new GainNode(actx)};
    g.gain.connect(actx.destination); wire(g); graphs.push(g);
    el.addEventListener("play", () => {
      if (actx.state !== "running") actx.resume();
      const auto = el._auto; el._auto = false;
      if (!auto && i !== active) setChannel(i);
      players.forEach(p => {
        if (p === el || !p.paused) return;
        if (Math.abs(p.currentTime - el.currentTime) > SYNC) p.currentTime = el.currentTime;
        p._auto = true; p.play().catch(() => { p._auto = false; });
      });
      loop();
    });
    el.addEventListener("pause", () => players.forEach(p => { if (!p.paused) p.pause(); }));
    el.addEventListener("seeked", () => {
      players.forEach(p => {
        if (Math.abs(p.currentTime - el.currentTime) > SYNC) p.currentTime = el.currentTime;
      });
      draw();
    });
    (slots[i] || slots[0]).appendChild(el); players.push(el);
  });
  applyAudio(); setHeight();
  await decode(shownTrack());
  if (token !== loading) return;
  $("status").textContent = "";
  showSlow();  // fichier à ultrasons : le dire, et offrir le ralenti
  applyFFT();
  prepareNext();
}
// Décodage et niveau de référence d'une piste, à la demande : au chargement, seulement la
// piste affichée ; une autre quand on l'affiche, ou quand on la lance en mode FFT.
const shownTrack = () => {
  const c = forcedTrack ?? S.channel;
  return c < D.audios.length ? c : 0;
};
function decode(i) {
  if (!decoding[i] && raw[i]) {
    const token = loading, p = given[D.audios[i].src];
    decoding[i] = (p?.x ? Promise.resolve(p) : decodeTrack(raw[i])).then(r => {
      if (token !== loading) return;
      buffers[i] = r.x; buffers.rate = r.rate; buffers.native = r.native; vmax[i] = r.vmax;
      showSlow();
      // Vue d'ouverture (`D.fview`) plus haute que la moitié de la fréquence d'échantillonnage
      // (cible haute, enregistrement à 32 kHz) : ramenée sous elle, comme le double-clic.
      if (view && view.f1 > fmax()) clampView();
      if (fineHz()) showSettings();  // bande d'écoute lue au hertz (F67)
      if (fmeOn() || $("bubble").hidden === false) list();  // FME mesurables
      // Paquet d'écoute (pas de poste pour la remesurer) : la FME des fenêtres de cette piste,
      // mesurable maintenant, repart avec elles.
      if (!D.manage && intervals.some(iv => iv.channel === i)) emit();
      draw();
    });
  }
  return decoding[i];
}
async function decodeTrack(data) {
  const native = nativeRate(data), fast = !!native && native > actx.sampleRate;
  let rate = native, x = fast || (native && native < LOW_RATE) ? pcm16(data) : null, buf = null;
  if (fast && !x) {  // ultrasons en FLAC (paquet d'écoute) : décodés à leur taux (B4)
    try { buf = await new OfflineAudioContext(1, 1, native).decodeAudioData(data.slice(0)); }
    catch (e) { buf = null; }  // taux refusé par ce navigateur : celui de la sortie, comme avant
    if (buf) x = toInt16(buf.getChannelData(0));
  }
  if (!x) {
    buf = await actx.decodeAudioData(data.slice(0));
    x = buf.getChannelData(0); rate = buf.sampleRate;
  }
  return {x, rate, native, vmax: reference(x, rate)};
}

// --- Extraits suivants, préparés pendant qu'on annote celui-ci ------------------------------
// Python donne les fichiers des deux extraits suivants (`D.next`, une liste de micros par
// extrait) avant de les avoir écrits : on les guette, puis, un extrait après l'autre, on les
// charge, on décode la piste affichée, on calcule son niveau de référence, son spectrogramme à
// la vue d'ouverture et son son filtré FFT. `load`, `decode` et `renderSpectrogram` reprennent
// tout cela à l'ouverture. Le décodage et le spectrogramme attendent que la page soit libre
// (`idle`), la FFT tourne dans un fil à part : l'annotation en cours n'est pas ralentie.
let ahead = {}, given = {}, prepToken = 0, prepTimer = null;
// Au plus 1 s d'attente : une page jamais libre (onglet caché, lecture en cours) ne bloque pas
// la préparation.
const idle = () => new Promise(ok => window.requestIdleCallback
  ? requestIdleCallback(() => ok(), {timeout: 1000}) : setTimeout(ok, 30));
function prepSoon() { clearTimeout(prepTimer); prepTimer = setTimeout(prepareNext, 400); }
async function waitFile(src, token) {
  for (let k = 0; k < 300 && token === prepToken; k++) {  // 5 min au plus
    const r = await fetch(src, {cache: "no-store"}).catch(() => null);
    if (r?.ok) return r.arrayBuffer();
    await new Promise(ok => setTimeout(ok, 1000));
  }
  return null;
}
async function prepareNext() {
  const token = ++prepToken, list = (D.next || []).filter(x => x.length);
  const wanted = new Set(list.flat().map(a => a.src));
  for (const [src, p] of Object.entries(ahead)) {
    if (wanted.has(src)) continue;
    if (p.fft) URL.revokeObjectURL(p.fft.url);
    delete ahead[src];
  }
  pinned.clear();
  if (!actx) return;
  for (const next of list) {
    if (token !== prepToken || !await prepareOne(next, token)) return;
  }
}
async function prepareOne(next, token) {
  const raws = await Promise.all(next.map(a => ahead[a.src]?.raw || waitFile(a.src, token)));
  if (token !== prepToken || raws.some(r => !r)) return false;
  next.forEach((a, i) => { ahead[a.src] = ahead[a.src] || {raw: raws[i]}; });
  const ch = S.channel < next.length ? S.channel : 0, a = next[ch], p = ahead[a.src];
  if (!p.x) { await idle(); Object.assign(p, await decodeTrack(p.raw)); }
  await idle();
  if (token !== prepToken) return false;
  const top = Math.min(D.fview, topHz(p.rate, p.native));  // comme `fmax` après décodage
  const v = {t0: a.start, t1: a.start + p.x.length / p.rate, f0: 0, f1: top};
  const cols = Math.max(1, Math.round(W())), rows = Math.max(1, Math.round(PH()));
  const n = fftSize(v, p.rate), m = mic(ch), flt = specFilter();
  const key = specKeyOf(a.src, v, cols, rows, n, m, flt);
  pinned.add(key);
  if (!specCache.has(key)) {
    remember(key, paint(p.x, p.rate, a.start, p.vmax, v, cols, rows, n, m, flt));
  }
  if (p.x.length > LONG) return false;  // un seul long extrait d'avance, sans son filtré
  const fk = fftWant();  // le son filtré : celui du micro affiché
  if (p.fft?.key === fk) return true;
  const y = await filtered(p.x, p.rate, Math.max(S.band[0], 1), S.band[1]);
  if (token !== prepToken || !ahead[a.src]) return false;
  if (p.fft) URL.revokeObjectURL(p.fft.url);
  p.fft = {key: fk, url: wavURL(y, p.rate)};
  return true;
}

// --- Spectrogramme calculé à la résolution de la vue --------------------------------------
const ffts = {};
function fftPlan(n) {
  if (ffts[n]) return ffts[n];
  const cos = new Float32Array(n / 2), sin = new Float32Array(n / 2), win = new Float32Array(n);
  for (let i = 0; i < n / 2; i++) {
    cos[i] = Math.cos(2 * Math.PI * i / n); sin[i] = -Math.sin(2 * Math.PI * i / n);
  }
  let wsum = 0;
  for (let i = 0; i < n; i++) {
    win[i] = 0.5 - 0.5 * Math.cos(2 * Math.PI * i / n); wsum += win[i];
  }
  const rev = new Uint32Array(n);
  for (let i = 0, bits = Math.log2(n); i < n; i++) {
    let r = 0; for (let b = 0; b < bits; b++) r = (r << 1) | ((i >> b) & 1); rev[i] = r;
  }
  return (ffts[n] = {cos, sin, win, rev, norm: wsum * wsum, re: new Float32Array(n),
                     im: new Float32Array(n), db: new Float32Array(n / 2 + 1)});
}
function spectrum(x, center, n) {  // dB de la trame centrée sur l'échantillon `center`
  const P = fftPlan(n), {re, im, rev, win} = P;
  const start = Math.round(center - n / 2);
  const unit = x instanceof Int16Array ? 1 / 32768 : 1;  // pleine échelle à 1 (`pcm16`)
  for (let i = 0; i < n; i++) {
    const s = start + i;
    re[rev[i]] = s >= 0 && s < x.length ? x[s] * unit * win[i] : 0; im[rev[i]] = 0;
  }
  for (let size = 2; size <= n; size *= 2) {
    const half = size / 2, step = n / size;
    for (let i = 0; i < n; i += size) {
      for (let j = 0, k = 0; j < half; j++, k += step) {
        const a = i + j, b = a + half;
        const tr = P.cos[k] * re[b] - P.sin[k] * im[b], ti = P.cos[k] * im[b] + P.sin[k] * re[b];
        re[b] = re[a] - tr; im[b] = im[a] - ti; re[a] += tr; im[a] += ti;
      }
    }
  }
  for (let k = 0; k <= n / 2; k++) {
    P.db[k] = 10 * Math.log10((re[k] * re[k] + im[k] * im[k]) / P.norm + 1e-14);
  }
  return P.db;
}
// Haut de l'échelle de couleurs, fixe pour l'extrait et propre à chaque micro : le centile
// 99,5 des niveaux entre 500 Hz (`D.fcolor` : plus bas pour une cible plus basse) et le haut
// de la vue par défaut, comme les figures de la présentation (un claquement isolé n'assombrit
// plus tout le reste).
function reference(x, rate) {
  const n = 1024, cols = 600, binHz = rate / n;
  const k0 = Math.max(1, Math.ceil((D.fcolor ?? 500) / binHz));
  const k1 = Math.min(n / 2, Math.floor(D.fview / binHz));
  const levels = new Float32Array(cols * (k1 - k0 + 1));
  let m = 0;
  for (let c = 0; c < cols; c++) {
    const db = spectrum(x, (c + 0.5) / cols * x.length, n);
    for (let k = k0; k <= k1; k++) levels[m++] = db[k];
  }
  levels.sort();
  return levels[Math.floor(0.995 * (m - 1))];
}
function fftSize(v, rate) {
  const tspan = v.t1 - v.t0, fspan = v.f1 - v.f0;
  if (rate < LOW_RATE) return fspan <= rate / 16 ? 2048 : 512;  // 4 096 points : 2 s à 2 kHz
  if (fspan <= 1200) return rate > 30000 ? 8192 : 4096;
  if (fspan <= 3000) return rate > 30000 ? 4096 : 2048;
  if (tspan <= 2) return rate > 30000 ? 1024 : 512;
  return rate > 30000 ? 2048 : 1024;
}
// Clé d'une image : la piste (son fichier), la vue (au centième, pour retrouver celle préparée
// d'avance malgré les arrondis du décodage), la taille et les réglages.
function specKeyOf(src, v, cols, rows, n, m, flt) {
  const t = [v.t0, v.t1, v.f0, v.f1].map(z => z.toFixed(2));
  return [src, ...t, cols, rows, n, m.range, m.contrast, filterSig(flt)].join();
}
// Les spectrogrammes préparés pour les extraits suivants (`pinned`) ne sont pas chassés par
// les vues calculées pendant un zoom sur l'extrait en cours.
const pinned = new Set();
function remember(key, canvas) {
  specCache.delete(key); specCache.set(key, canvas);
  for (const k of [...specCache.keys()]) {
    if (specCache.size <= 6 + pinned.size) break;
    if (!pinned.has(k)) specCache.delete(k);
  }
}
function renderSpectrogram(cols, rows) {
  const ch = shownTrack(), a = D.audios[ch], n = fftSize(view, buffers.rate), m = mic(ch);
  const flt = specFilter(), key = specKeyOf(a.src, view, cols, rows, n, m, flt);
  if (key === specKey) return;
  specKey = key; specView = {...view};
  spec = specCache.get(key)
    || paint(buffers[ch], buffers.rate, a.start, vmax[ch], view, cols, rows, n, m, flt);
  remember(key, spec);
}
// Zone élargie (une demi-vue de plus de chaque côté), calculée en tâche de fond, par petits
// morceaux et du centre vers les bords, dès que la vue est au repos : un déplacement n'a plus
// rien à calculer, il montre ce qui est prêt (noir au-delà si l'on va plus vite que le calcul).
// Demi-résolution et FFT réduite : le rendu net revient au relâchement.
let wide = null;
function startWide() {
  const ch = shownTrack(), a = D.audios[ch];
  const v = {t0: Math.max(D.t0, view.t0 - (view.t1 - view.t0) / 2),
             t1: Math.min(D.t1, view.t1 + (view.t1 - view.t0) / 2),
             f0: Math.max(0, view.f0 - (view.f1 - view.f0) / 2),
             f1: Math.min(fmax(), view.f1 + (view.f1 - view.f0) / 2)};
  const cols = Math.max(1, Math.round(W() * (v.t1 - v.t0) / (view.t1 - view.t0) / 2));
  const rows = Math.max(1, Math.round(PH() * (v.f1 - v.f0) / (view.f1 - view.f0) / 2));
  const n = Math.min(fftSize(view, buffers.rate), 4096), m = mic(ch), flt = specFilter();
  const key = specKeyOf(a.src, v, cols, rows, n, m, flt);
  if (wide && wide.key === key) return;
  if (wide) clearTimeout(wide.timer);
  const out = document.createElement("canvas"); out.width = cols; out.height = rows;
  const step = 16, order = [];
  for (let c = 0; c < cols; c += step) order.push(c);
  order.sort((p, q) => Math.abs(p + step / 2 - cols / 2) - Math.abs(q + step / 2 - cols / 2));
  const job = wide = {key, src: a.src, canvas: out, view: v, order, timer: null};
  const x = buffers[ch], rate = buffers.rate, top = vmax[ch];
  (function work() {
    const t = performance.now();
    while (job.order.length && performance.now() - t < 12) {
      const c0 = job.order.shift();
      paintCols(out, x, rate, a.start, top, v, cols, rows, n, c0, Math.min(cols, c0 + step), m,
                flt);
    }
    if (drag) draw();
    if (job.order.length) job.timer = setTimeout(work, 0);
  })();
}
function paint(x, rate, start, top, v, cols, rows, n, m, flt) {
  const out = document.createElement("canvas"); out.width = cols; out.height = rows;
  return paintCols(out, x, rate, start, top, v, cols, rows, n, 0, cols, m, flt);
}
function paintCols(out, x, rate, start, top, v, cols, rows, n, c0, c1, m, flt) {
  const sctx = out.getContext("2d"), image = sctx.createImageData(c1 - c0, rows), px = image.data;
  const binHz = rate / n, range = m.range;
  // Contraste : courbe en puissance sur l'échelle (0 = linéaire) ; le haut ne bouge pas, les
  // niveaux moyens (bruit de fond) s'assombrissent.
  const gamma = 1 + 0.35 * m.contrast, lut = new Uint8Array(256);
  for (let i = 0; i < 256; i++) lut[i] = Math.round(255 * Math.pow(i / 255, gamma));
  const binOf = new Float32Array(rows), att = new Float32Array(rows);
  for (let r = 0; r < rows; r++) {
    binOf[r] = (v.f1 - (r + 0.5) / rows * (v.f1 - v.f0)) / binHz;
    if (!flt) continue;  // « Bande seule » : la ligne atténuée comme le son (`specFilter`)
    const f = Math.max(binOf[r] * binHz, 1);
    if (!flt.order) att[r] = f < flt.lo || f > flt.hi ? -1e9 : 0;
    else {
      const e = 2 * flt.order;
      att[r] = -10 * Math.log10(1 + Math.pow(f / flt.hi, e))
               - 10 * Math.log10(1 + Math.pow(flt.lo / f, e));
    }
  }
  for (let c = c0; c < c1; c++) {
    const t = v.t0 + (c + 0.5) / cols * (v.t1 - v.t0);
    const db = spectrum(x, (t - start) * rate, n);
    for (let r = 0; r < rows; r++) {
      const b = binOf[r], k = Math.floor(b), f = b - k;
      const l = (k + 1 < db.length ? db[k] * (1 - f) + db[k + 1] * f : db[db.length - 1])
        + att[r];
      const i = Math.max(0, Math.min(255, Math.round((l - (top - range)) / range * 255)));
      const o = (r * (c1 - c0) + c - c0) * 4, color = MAGMA[lut[i]];
      px[o] = color[0]; px[o + 1] = color[1]; px[o + 2] = color[2]; px[o + 3] = 255;
    }
  }
  sctx.putImageData(image, c0, 0);
  return out;
}

// --- Vue ---------------------------------------------------------------------------------
const H = () => D ? D.height : 300;
const W = () => canvas.clientWidth - M.l - M.r;
const PH = () => H() - M.t - M.b;
// Haut de la vue : la moitié du taux du fichier (en-tête WAV ou FLAC, `nativeRate`), sans
// dépasser celle du taux décodé : un fichier à 8 kHz décodé à 48 kHz s'arrête à 4 kHz (F66), un
// fichier à 384 kHz décodé à son taux monte à 192 kHz (B4). Taux du fichier inconnu (MP3…) :
// la moitié du taux décodé, au plus 24 kHz, comme avant.
const topHz = (rate, native) => native ? Math.min(rate / 2, native / 2) : Math.min(rate / 2, 24000);
// Bandes des cibles, et la largeur de la plus étroite : les réglages en fréquence les suivent à
// tout taux d'échantillonnage (F67 : un rorqual à 15–25 Hz, à 2 kHz comme à 48 kHz).
const targetBands = () => D ? [D.band, ...Object.values(D.bands || {})].filter(Boolean) : [];
const targetHz = () => Math.min(...targetBands().map(b => b[1] - b[0]).filter(w => w > 0));
// Hauteur minimale de la vue (cinq fois la cible la plus étroite) et d'une boîte (sa moitié),
// proportionnelle aussi au haut de la vue ; 200 Hz et 50 Hz dès 4 kHz de haut et 100 Hz de
// cible, comme avant.
const minSpanHz = () => Math.min(200, fmax() / 20, 5 * targetHz());
const minBoxHz = () => Math.min(50, fmax() / 80, targetHz() / 2);
// Bande d'écoute (F67) : 100 Hz de large au moins et des champs au pas de 0,1 kHz effaçaient
// 15–25 Hz ; au plus un centième du haut de la vue et la moitié de la cible la plus étroite. Au
// hertz près quand ce minimum descend, ou qu'une cible commence sous 100 Hz.
const minBandHz = () => D ? Math.min(100, fmax() / 100, targetHz() / 2) : 100;
const fineHz = () => minBandHz() < 100 || targetBands().some(b => b[0] > 0 && b[0] < 100);
const digits = n => fineHz() ? 3 : n;  // décimales d'une fréquence en kHz, `n` d'ordinaire
const fmax = () => buffers.rate ? topHz(buffers.rate, buffers.native) : D.fview;
const xOf = t => M.l + (t - view.t0) / (view.t1 - view.t0) * W();
const yOf = f => M.t + (1 - (f - view.f0) / (view.f1 - view.f0)) * PH();
const tOf = x => view.t0 + (x - M.l) / W() * (view.t1 - view.t0);
const fOf = y => view.f0 + (1 - (y - M.t) / PH()) * (view.f1 - view.f0);

function resize() {
  const r = window.devicePixelRatio || 1;
  canvas.width = canvas.clientWidth * r; canvas.height = H() * r;
  canvas.style.height = H() + "px";
  ctx.setTransform(r, 0, 0, r, 0, 0);
  draw();
}
function clampView() {
  const span = Math.min(Math.max(view.t1 - view.t0, 0.1), D.t1 - D.t0);
  const t0 = Math.min(Math.max(view.t0, D.t0), D.t1 - span);
  view.t0 = t0; view.t1 = t0 + span;
  const fspan = Math.min(Math.max(view.f1 - view.f0, minSpanHz()), fmax());
  const f0 = Math.min(Math.max(view.f0, 0), fmax() - fspan);
  view.f0 = f0; view.f1 = f0 + fspan;
}
function niceStep(span, n) {
  const raw = span / n, p = Math.pow(10, Math.floor(Math.log10(raw)));
  return [1, 2, 5, 10].map(m => m * p).find(s => s >= raw);
}
function minorStep(step) {  // 5 petites graduations par grande (4 pour un pas de 2)
  const lead = Math.round(step / Math.pow(10, Math.floor(Math.log10(step) + 1e-9)));
  return step / (lead === 2 ? 4 : 5);
}
function playheadTime() {
  const p = players[active];
  return p ? D.audios[active].start + p.currentTime : null;
}

function moved() {  // vue changée : image étirée tout de suite, recalculée une fois au repos
  settling = true; draw();
  clearTimeout(settle);
  settle = setTimeout(function rest() {
    if (drag) settle = setTimeout(rest, 150); else { settling = false; draw(); }
  }, 250);
}
function draw() {
  if (!D || !view) return;
  const w = canvas.clientWidth;
  ctx.fillStyle = BG; ctx.fillRect(0, 0, w, H());
  const ready = buffers[shownTrack()] && vmax[shownTrack()] !== undefined;
  if (ready && settling && specView) {
    ctx.save(); ctx.beginPath(); ctx.rect(M.l, M.t, W(), PH()); ctx.clip();
    ctx.imageSmoothingEnabled = true;
    const x0 = xOf(specView.t0), y0 = yOf(specView.f1);
    ctx.drawImage(spec, x0, y0, xOf(specView.t1) - x0, yOf(specView.f0) - y0);
    ctx.restore();
  } else if (ready) {
    renderSpectrogram(Math.max(1, Math.round(W())), Math.max(1, Math.round(PH())));
    ctx.imageSmoothingEnabled = true;
    ctx.drawImage(spec, M.l, M.t, W(), PH());
    if (!drag) setTimeout(startWide, 0);
  } else {
    ctx.fillStyle = AXIS; ctx.font = MONO;
    ctx.fillText("calcul du spectrogramme…", M.l + 10, M.t + 20);
  }
  ctx.save();
  ctx.beginPath(); ctx.rect(M.l, M.t, W(), PH()); ctx.clip();
  // Position du candidat de la file : trait jaune au pied du spectrogramme.
  if (D.candidate) {
    const x0 = xOf(D.candidate[0]), x1 = xOf(D.candidate[1]);
    ctx.fillStyle = "#FFE08A"; ctx.fillRect(x0, M.t + PH() - 3, x1 - x0, 3);
  }
  // Les envois déjà faits, sous ses intervalles : comme les siens (voile, barre haute épaisse,
  // bords latéraux), mais en tirets ; une bande nommée par envoi en bas ; un clic en met un en
  // relief. Les envois masqués ou rendus silencieux ne sont pas dessinés.
  // Fenêtre temps-fréquence : le même dessin sur son rectangle (bords haut et bas compris).
  drawnRows().forEach((o, k) => {
    const y = M.t + PH() - 3 - 13 * (k + 1);
    o.intervals.forEach((raw, j) => {
      const iv = ivOf(raw), box = isBox(iv), c = rgb(iv.label), on = otherSel === `${o.idx}:${j}`;
      const x0 = xOf(iv.t0), x1 = xOf(iv.t1), y0 = ivTop(iv), y1 = ivBot(iv);
      ctx.fillStyle = `rgba(${c}, ${on ? 0.32 : 0.20})`; ctx.fillRect(x0, y0, x1 - x0, y1 - y0);
      ctx.setLineDash([8, 5]); ctx.strokeStyle = `rgba(${c}, 0.95)`; ctx.lineWidth = box ? 3 : 5;
      const yb = y0 + (box ? 1.5 : 2.5);
      ctx.beginPath(); ctx.moveTo(x0, yb); ctx.lineTo(x1, yb); ctx.stroke();
      ctx.setLineDash([6, 4]); ctx.strokeStyle = `rgb(${c})`; ctx.lineWidth = on ? 3 : 1.5;
      ctx.beginPath(); ctx.moveTo(x0, y0); ctx.lineTo(x0, y1);
      ctx.moveTo(x1, y0); ctx.lineTo(x1, y1);
      if (box) { ctx.moveTo(x0, y1); ctx.lineTo(x1, y1); }
      ctx.stroke(); ctx.setLineDash([]);
      if (fmeOn()) { const f = fmeOf(iv); if (f != null) fmeLine(x0, x1, f, true); }
      if (iv.note) noteMark(x0, x1, y0 + (box ? 2 : 4), true);
      ctx.fillStyle = `rgba(${c}, 0.8)`; ctx.fillRect(x0, y, x1 - x0, 11);
      ctx.fillStyle = "#0B0B0B"; ctx.font = '600 9.5px "Hanken Grotesk", system-ui, sans-serif';
      ctx.fillText(o.who, x0 + 3, y + 9, Math.max(x1 - x0 - 6, 1));
    });
  });
  const drawing = drag && drag.mode === "draw" && drag.moved ? drawnBox(drag) : null;
  const shown = drawing ? [...intervals, drawing] : ownHidden ? [] : intervals;
  shown.forEach((iv, i) => {
    const x0 = xOf(iv.t0), x1 = xOf(iv.t1), c = COLORS[iv.label] || [200, 200, 200];
    const box = isBox(iv), y0 = ivTop(iv), y1 = ivBot(iv);
    ctx.fillStyle = `rgba(${c}, 0.20)`; ctx.fillRect(x0, y0, x1 - x0, y1 - y0);
    ctx.fillStyle = `rgba(${c}, 0.95)`; ctx.fillRect(x0, y0, x1 - x0, box ? 3 : 5);
    ctx.strokeStyle = `rgb(${c})`; ctx.lineWidth = i === selected ? 3 : 1.5;
    if (box) ctx.strokeRect(x0, y0, x1 - x0, y1 - y0);
    else {
      ctx.beginPath(); ctx.moveTo(x0, M.t); ctx.lineTo(x0, M.t + PH());
      ctx.moveTo(x1, M.t); ctx.lineTo(x1, M.t + PH()); ctx.stroke();
    }
    if (iv === drawing) return;
    if (fmeOn()) { const f = fmeOf(iv); if (f != null) fmeLine(x0, x1, f, false); }
    if (iv.note) noteMark(x0, x1, y0 + (box ? 2 : 4), false);
  });
  // Zones tampons au bord de chaque intervalle tracé, chacune si elle est cochée : pointillé
  // gris à l'intérieur (début : sa largeur après t0 ; fin : avant t1, au plus la moitié de
  // l'intervalle), zone voilée.
  const eStart = edge("start"), eEnd = edge("end"), eLo = edge("lo"), eHi = edge("hi");
  if (eStart || eEnd) {
    ctx.setLineDash([3, 3]); ctx.lineWidth = 1;
    shown.forEach(iv => {
      const a0 = Math.min(iv.t0, iv.t1), a1 = Math.max(iv.t0, iv.t1);
      const half = (a1 - a0) / 2, y0 = ivTop(iv), y1 = ivBot(iv), zones = [];
      if (eStart) zones.push([a0, a0 + Math.min(edgeWidth(eStart, iv, 0), half)]);
      if (eEnd) zones.push([a1 - Math.min(edgeWidth(eEnd, iv, 1), half), a1]);
      zones.forEach(([a, b]) => {
          const xa = xOf(a), xb = xOf(b);
          ctx.fillStyle = "rgba(200, 200, 200, 0.18)"; ctx.fillRect(xa, y0, xb - xa, y1 - y0);
          ctx.strokeStyle = "rgba(210, 210, 210, 0.85)";
          ctx.beginPath(); ctx.moveTo(xa, y0); ctx.lineTo(xa, y1);
          ctx.moveTo(xb, y0); ctx.lineTo(xb, y1); ctx.stroke();
        });
    });
    ctx.setLineDash([]);
  }
  // En fréquence : ± sa largeur autour de la borne basse, de la borne haute de chaque fenêtre
  // temps-fréquence (chacune si elle est cochée), même dessin.
  if (eLo || eHi) {
    ctx.setLineDash([3, 3]); ctx.lineWidth = 1;
    shown.forEach(iv => {
      if (!isBox(iv)) return;
      const x0 = xOf(Math.min(iv.t0, iv.t1)), x1 = xOf(Math.max(iv.t0, iv.t1)), zones = [];
      if (eLo) zones.push([Math.min(iv.f0, iv.f1), eLo.w]);
      if (eHi) zones.push([Math.max(iv.f0, iv.f1), eHi.w]);
      zones.forEach(([f, w]) => {
        const ya = yOf(f + w), yb = yOf(Math.max(0, f - w));
        ctx.fillStyle = "rgba(200, 200, 200, 0.18)"; ctx.fillRect(x0, ya, x1 - x0, yb - ya);
        ctx.strokeStyle = "rgba(210, 210, 210, 0.85)";
        ctx.beginPath(); ctx.moveTo(x0, ya); ctx.lineTo(x1, ya);
        ctx.moveTo(x0, yb); ctx.lineTo(x1, yb); ctx.stroke();
      });
    });
    ctx.setLineDash([]);
  }
  if (gapOn() && hoverT !== null) {
    ctx.setLineDash([2, 5]); ctx.lineWidth = 1.5; ctx.strokeStyle = "rgba(225, 225, 225, 0.9)";
    [hoverT - gapS(), hoverT + gapS()].forEach(t => {
      const x = xOf(t);
      ctx.beginPath(); ctx.moveTo(x, M.t); ctx.lineTo(x, M.t + PH()); ctx.stroke();
    });
    ctx.setLineDash([]);
  }
  ctx.setLineDash([5, 4]); ctx.strokeStyle = BAND; ctx.lineWidth = 1.2;
  S.band.forEach(f => {
    const y = yOf(f); ctx.beginPath(); ctx.moveTo(M.l, y); ctx.lineTo(M.l + W(), y); ctx.stroke();
  });
  ctx.setLineDash([]);
  const t = playheadTime();
  if (t !== null) {
    const x = xOf(t);
    ctx.strokeStyle = "rgba(0, 0, 0, 0.7)"; ctx.lineWidth = 4;
    ctx.beginPath(); ctx.moveTo(x, M.t); ctx.lineTo(x, M.t + PH()); ctx.stroke();
    ctx.strokeStyle = PLAYHEAD; ctx.lineWidth = 2; ctx.shadowColor = GLOW; ctx.shadowBlur = 10;
    ctx.beginPath(); ctx.moveTo(x, M.t); ctx.lineTo(x, M.t + PH()); ctx.stroke();
    ctx.shadowBlur = 0;
  }
  ctx.restore();
  axes();
  placeBubble();
}
function axes() {
  ctx.fillStyle = AXIS; ctx.strokeStyle = TICK; ctx.lineWidth = 1; ctx.font = MONO;
  const ts = niceStep(view.t1 - view.t0, Math.max(2, W() / 90)), tm = minorStep(ts);
  for (let v = Math.ceil(view.t0 / tm) * tm; v <= view.t1 + 1e-9; v += tm) {
    const x = Math.round(xOf(v)) + 0.5, major = Math.abs(v / ts - Math.round(v / ts)) < 1e-6;
    ctx.beginPath(); ctx.moveTo(x, M.t + PH());
    ctx.lineTo(x, M.t + PH() + (major ? 6 : 3)); ctx.stroke();
    if (major) ctx.fillText(+v.toFixed(3) + " s", x - 10, H() - 5);
  }
  const fs = niceStep(view.f1 - view.f0, Math.max(2, PH() / 40)), fm = minorStep(fs);
  for (let v = Math.ceil(view.f0 / fm) * fm; v <= view.f1 + 1e-9; v += fm) {
    const y = Math.round(yOf(v)) + 0.5, major = Math.abs(v / fs - Math.round(v / fs)) < 1e-6;
    ctx.beginPath(); ctx.moveTo(M.l - (major ? 6 : 3), y); ctx.lineTo(M.l, y); ctx.stroke();
    if (major) ctx.fillText(+(v / 1000).toFixed(4) + "", 4, y + 4);
  }
  ctx.fillText("kHz", 4, H() - 5);
}

let raf = null;
function loop() {
  if (raf) return;
  const step = () => {
    const p = players[active], t = playheadTime();
    const follow = tool("follow") && $("follow").classList.contains("on");
    if (t !== null && follow && !drag && (t > view.t1 || t < view.t0)) {
      const span = view.t1 - view.t0;
      view.t0 = t - 0.1 * span; view.t1 = view.t0 + span; clampView(); moved();
    } else draw();
    raf = p && !p.paused ? requestAnimationFrame(step) : null;
  };
  raf = requestAnimationFrame(step);
}
function zoomTime(factor, at) {
  at = at ?? (view.t0 + view.t1) / 2;
  view.t0 = at - (at - view.t0) * factor; view.t1 = at + (view.t1 - at) * factor;
  clampView(); moved();
}
function zoomFreq(factor, at) {
  at = at ?? (view.f0 + view.f1) / 2;
  view.f0 = at - (at - view.f0) * factor; view.f1 = at + (view.f1 - at) * factor;
  clampView(); moved();
}

// --- Fenêtres temps-fréquence, FME, bulle ------------------------------------------------
// Sorte des prochaines fenêtres : « t » (en temps, toute la hauteur) ou « tf » (rectangle en
// temps et en fréquence) ; Alt + glisser trace l'autre. Retenue d'une séance à l'autre.
const boxKind = () => !tool("boxbar") || S.box !== "t" ? "tf" : "t";
const isBox = iv => iv.f0 != null && iv.f1 != null;
const ivTop = iv => isBox(iv) ? yOf(iv.f1) : M.t;
const ivBot = iv => isBox(iv) ? yOf(iv.f0) : M.t + PH();
const khz = f => (f / 1000).toFixed(digits(f < 10000 ? 2 : 1)).replace(".", ",");
// FME : sommet du spectre de puissance moyen de la fenêtre (trames de Hann de 2048 points,
// recouvrement de moitié, 400 au plus), dans sa bande, ou, pour une fenêtre en temps
// seulement, dans la bande de la cible de son étiquette (`D.bands`), sinon dans la bande
// d'écoute (`D.band`) ; parabole sur les trois raies du sommet. Même calcul que
// `workbench.peak_frequency` (et `with_peak_frequencies` pour le choix de la bande). Gardée
// en mémoire par fenêtre (clé : piste, bornes, bande).
const fmeCache = new Map();
function fmeOf(iv) {
  // Sur la piste de la fenêtre (décodée à la demande), sinon celle affichée.
  const ch = D && iv.channel != null && iv.channel < D.audios.length ? iv.channel : shownTrack();
  if (!buffers[ch] && raw[ch]) decode(ch);
  const x = buffers[ch], rate = buffers.rate, a0 = D && D.audios[ch];
  if (!x || !rate || !a0) return iv.fme ?? null;
  const band = isBox(iv) ? [Math.min(iv.f0, iv.f1), Math.max(iv.f0, iv.f1)]
    : ((D.bands && D.bands[iv.label]) || D.band || [0, rate / 2]);
  const key = [a0.src, iv.t0.toFixed(3), iv.t1.toFixed(3), Math.round(band[0]),
               Math.round(band[1])].join();
  if (fmeCache.has(key)) return fmeCache.get(key);
  const a = Math.max(0, Math.round((iv.t0 - a0.start) * rate));
  const b = Math.min(x.length, Math.round((iv.t1 - a0.start) * rate));
  let value = null;
  if (b - a >= 64) {
    const m = Math.min(2048, 2 ** Math.floor(Math.log2(b - a)));
    const hop = Math.max(m / 2, Math.ceil((b - a - m) / 400));
    const pow = new Float64Array(m / 2 + 1);
    for (let c = a + m / 2; c + m / 2 <= b; c += hop) {
      const db = spectrum(x, c, m);
      for (let k = 0; k <= m / 2; k++) pow[k] += Math.pow(10, db[k] / 10);
    }
    const binHz = rate / m, k0 = Math.ceil(band[0] / binHz);
    const k1 = Math.min(m / 2, Math.floor(band[1] / binHz));
    let k = -1;
    for (let j = k0; j <= k1; j++) if (k < 0 || pow[j] > pow[k]) k = j;
    if (k >= 0) {
      let f = k * binHz;
      if (k > 0 && k < m / 2) {
        const [l, c, h] = [pow[k - 1], pow[k], pow[k + 1]].map(v => Math.log(v + 1e-30));
        const den = l - 2 * c + h;
        if (den < 0) f += 0.5 * (l - h) / den * binHz;
      }
      value = Math.round(Math.min(Math.max(f, band[0]), band[1]) * 10) / 10;
    }
  }
  fmeCache.set(key, value);
  return value;
}
// Petite bulle dorée en haut à droite d'une fenêtre commentée (dedans, sous sa barre ; dehors
// si la fenêtre est trop étroite).
function noteMark(x0, x1, y0, ro) {
  const w = 13, h = 9, x = x1 - x0 > w + 8 ? x1 - w - 4 : x1 + 3, y = y0 + 7;
  ctx.save();
  ctx.globalAlpha = ro ? 0.8 : 1;
  ctx.fillStyle = "#FFE08A"; ctx.strokeStyle = "rgba(10, 8, 4, 0.85)"; ctx.lineWidth = 1;
  ctx.beginPath();
  ctx.moveTo(x + 2, y); ctx.lineTo(x + w - 2, y); ctx.quadraticCurveTo(x + w, y, x + w, y + 2);
  ctx.lineTo(x + w, y + h - 2); ctx.quadraticCurveTo(x + w, y + h, x + w - 2, y + h);
  ctx.lineTo(x + 6, y + h); ctx.lineTo(x + 2.5, y + h + 3.5); ctx.lineTo(x + 3, y + h);
  ctx.lineTo(x + 2, y + h); ctx.quadraticCurveTo(x, y + h, x, y + h - 2); ctx.lineTo(x, y + 2);
  ctx.quadraticCurveTo(x, y, x + 2, y); ctx.closePath(); ctx.fill(); ctx.stroke();
  ctx.fillStyle = "rgba(10, 8, 4, 0.8)";
  [3.5, 6.5, 9.5].forEach(dx => ctx.fillRect(x + dx - 0.6, y + h / 2 - 0.6, 1.3, 1.3));
  ctx.restore();
}
// Trait de la FME : blanc cerné de noir, sur la largeur de la fenêtre.
function fmeLine(x0, x1, f, dashed) {
  const y = Math.round(yOf(f)) + 0.5;
  ctx.save();
  if (dashed) ctx.setLineDash([4, 3]);
  ctx.strokeStyle = "rgba(0, 0, 0, 0.75)"; ctx.lineWidth = 3.5;
  ctx.beginPath(); ctx.moveTo(x0 + 1, y); ctx.lineTo(x1 - 1, y); ctx.stroke();
  ctx.strokeStyle = "rgba(255, 255, 255, 0.95)"; ctx.lineWidth = 1.5;
  ctx.beginPath(); ctx.moveTo(x0 + 1, y); ctx.lineTo(x1 - 1, y); ctx.stroke();
  ctx.restore();
}
// La bulle : celle de sa fenêtre sélectionnée (commentaire modifiable), ou de la fenêtre d'un
// autre envoi mise en relief (lecture seule).
function bubbleTarget() {
  if (!D) return null;
  if (selected >= 0 && intervals[selected] && !ownHidden) {
    return {own: true, iv: intervals[selected], sig: `own:${selected}`};
  }
  if (otherSel) {
    const [k, j] = otherSel.split(":").map(Number);
    const row = histRows().find(o => o.idx === k);
    if (row && !row.silent && row.intervals[j]) {
      return {own: false, iv: ivOf(row.intervals[j]), who: row.who, date: row.date,
              sig: `other:${otherSel}`};
    }
  }
  return null;
}
let noteTimer = null;
function bubbleInfo(tg) {
  const iv = tg.iv, f = fmeOf(iv), t0 = Math.min(iv.t0, iv.t1), t1 = Math.max(iv.t0, iv.t1);
  const band = isBox(iv) ? `${khz(Math.min(iv.f0, iv.f1))}–${khz(Math.max(iv.f0, iv.f1))} kHz`
    : "toute la hauteur";
  return `<div><b>${t0.toFixed(2).replace(".", ",")}–${t1.toFixed(2).replace(".", ",")} s</b>`
    + ` (${(t1 - t0).toFixed(2).replace(".", ",")} s)</div><div>${band}</div>`
    + `<div>FME <b>${f == null ? "—" : khz(f) + " kHz"}</b></div>`;
}
function buildBubble() {
  const box = $("bubble"), tg = bubbleTarget();
  if (!tg) { box.hidden = true; box.innerHTML = ""; box._sig = null; return; }
  box.hidden = false;
  if (box._sig === tg.sig && box.contains(document.activeElement)) return;  // on y écrit
  box._sig = tg.sig; box.innerHTML = "";
  const iv = tg.iv, head = document.createElement("div");
  head.className = "bhead";
  const dot = document.createElement("span");
  dot.className = "dot"; dot.style.background = `rgb(${rgb(iv.label)})`;
  head.append(dot, labelName(iv.label));
  if (iv.quality) {
    const q = document.createElement("b");
    q.className = "q"; q.dataset.q = iv.quality; q.textContent = iv.quality;
    q.style.color = "var(--m)"; head.append(q);
  }
  if (!tg.own) {
    const who = document.createElement("span");
    who.className = "bwho"; who.textContent = tg.who; head.append(who);
  }
  const close = document.createElement("button");
  close.className = "bclose"; close.textContent = "×"; close.title = "Fermer la bulle";
  close.onclick = () => { selected = -1; otherSel = null; list(); draw(); };
  head.append(close);
  const info = document.createElement("div");
  info.className = "binfo"; info.innerHTML = bubbleInfo(tg);
  box.append(head, info);
  if (tg.own) {
    const area = document.createElement("textarea");
    area.rows = 2; area.maxLength = 1000; area.value = iv.note || "";
    area.placeholder = "Commentaire de la fenêtre : positif, doute, faux ami, autre espèce…";
    area.oninput = () => {
      iv.note = area.value.trim() ? area.value : null;
      clearTimeout(noteTimer);
      noteTimer = setTimeout(() => emit(), 700);
      list(); draw();
    };
    area.onchange = () => { clearTimeout(noteTimer); emit(); };
    const row = document.createElement("div");
    row.className = "brow";
    // « Borner à la bande d'écoute », pour toute fenêtre (temps-fréquence comprise, la sorte
    // tracée par défaut) dont les bornes ne sont pas déjà celles de la bande ; « Annuler » rend
    // les bornes d'avant le premier bornage (tant que l'extrait reste ouvert).
    const lo = Math.min(...S.band), hi = Math.max(...S.band);
    const onBand = isBox(iv) && Math.abs(Math.min(iv.f0, iv.f1) - lo) < 1
      && Math.abs(Math.max(iv.f0, iv.f1) - hi) < 1;
    if (!onBand) {
      const b = document.createElement("button");
      b.textContent = "Borner à la bande d'écoute";
      b.title = `Bornes en fréquence de la fenêtre : celles de la bande d'écoute (${khz(lo)}–`
        + `${khz(hi)} kHz), bords à tirer ensuite`;
      b.onclick = () => {
        if (!iv._prev) iv._prev = [iv.f0, iv.f1];
        [iv.f0, iv.f1] = [lo, hi]; box._sig = null; changed();
      };
      row.append(b);
    }
    if (iv._prev) {
      const undo = document.createElement("button");
      undo.textContent = "↶ Annuler"; undo.title = "Revenir aux bornes en fréquence d'avant";
      undo.onclick = () => {
        [iv.f0, iv.f1] = iv._prev; delete iv._prev; box._sig = null; changed();
      };
      row.append(undo);
    }
    box.append(area);
    if (row.children.length) box.append(row);
  } else if (iv.note) {
    const note = document.createElement("div");
    note.className = "bnote"; note.textContent = iv.note; box.append(note);
  } else {
    const none = document.createElement("div");
    none.className = "binfo"; none.textContent = "sans commentaire"; box.append(none);
  }
}
// La bulle ne prend pas la main du spectrogramme : ses boutons ne gardent pas le focus (barre
// d'espace, Suppr restent au spectrogramme), sa zone de texte si.
$("bubble").addEventListener("mousedown", e => {
  e.stopPropagation();
  if (e.target.tagName === "BUTTON") e.preventDefault();
});
// Position : coin bas-gauche de la bulle contre le coin haut-droit de la fenêtre, dehors ; à
// gauche de la fenêtre si la place manque à droite ; cachée quand la fenêtre sort de la vue.
function placeBubble() {
  const box = $("bubble");
  if (box.hidden) return;
  const tg = bubbleTarget();
  if (!tg) { buildBubble(); return; }
  const info = box.querySelector(".binfo"), html = bubbleInfo(tg);
  if (info && info.innerHTML !== html) info.innerHTML = html;
  const iv = tg.iv, x0 = xOf(Math.min(iv.t0, iv.t1)), x1 = xOf(Math.max(iv.t0, iv.t1));
  const y0 = Math.max(M.t, Math.min(ivTop(iv), ivBot(iv)));
  const out = x1 < M.l || x0 > M.l + W() || y0 > M.t + PH();
  box.style.visibility = out ? "hidden" : "";
  if (out) return;
  const bw = box.offsetWidth, bh = box.offsetHeight, cw = canvas.clientWidth;
  let left = Math.min(x1, M.l + W()) + 6, onLeft = false;
  if (left + bw > cw) { left = Math.max(x0, M.l) - 6 - bw; onLeft = true; }
  left = Math.max(0, Math.min(left, cw - bw));
  const stageTop = box.parentElement.offsetTop;
  const top = Math.max(2 - stageTop, y0 - bh - 4);
  box.classList.toggle("left", onLeft);
  box.style.left = `${canvas.offsetLeft + left}px`; box.style.top = `${canvas.offsetTop + top}px`;
}
// Spectrogramme de ce qu'on entend : en « Bande seule », chaque ligne est atténuée comme le
// son (Butterworth d'ordre raideur / 6 de chaque côté, −3 dB sur les frontières), noire hors de
// la bande en coupure franche (FFT).
function specFilter() {
  if (!S.bandOnly) return null;
  return {lo: Math.max(S.band[0], 10), hi: S.band[1], order: S.slope === "fft" ? 0 : S.slope / 6};
}
const filterSig = f => f ? `${f.lo}-${f.hi}-${f.order}` : "";

// --- Intervalles -------------------------------------------------------------------------
// Pastilles sous le spectrogramme, sans menu déroulant : le type se change en sélectionnant
// l'intervalle puis en cliquant un bouton de type (ou 1 à 4).
function list() {
  const box = $("list");
  box.innerHTML = "";
  box.className = "ivrow" + (ownHidden ? " silent" : "");
  const me = document.createElement("button");
  me.className = "head";
  me.innerHTML = '<span class="who me">Vous :</span>';
  me.title = ownHidden ? "Vos fenêtres sont cachées : cliquer pour les remontrer"
                       : "Cacher vos fenêtres, pour mieux voir celles déjà posées dessous "
                         + "(rien n'est effacé)";
  me.onclick = () => { ownHidden = !ownHidden; selected = -1; list(); draw(); };
  box.appendChild(me);
  if (!intervals.length) {
    const none = document.createElement("span");
    none.className = "none"; none.textContent = "aucune fenêtre (tout l'extrait sera négatif)";
    box.appendChild(none);
  }
  intervals.map((iv, i) => [iv, i]).sort((a, b) => a[0].t0 - b[0].t0).forEach(([iv, i]) => {
    const chip = document.createElement("span");
    chip.className = "chip" + (i === selected ? " sel" : "");
    chip.style.background = `rgba(${rgb(iv.label)}, 0.18)`;
    chip.style.borderColor = i === selected ? "var(--sel)" : `rgb(${rgb(iv.label)})`;
    chip.title = "Sélectionner (sa bulle s'ouvre : commentaire, FME), puis cliquer une "
      + "étiquette en haut pour la changer";
    chip.append(`${chipText(iv)} · ${labelName(iv.label)}`);
    if (iv.quality) {
      const q = document.createElement("b");
      q.className = "q"; q.dataset.q = iv.quality; q.textContent = iv.quality;
      q.title = MEDALS[iv.quality] ? `Qualité ${iv.quality}, ${MEDALS[iv.quality]}` : "";
      chip.append(" · ", q);
    }
    if (D.audios.length > 1 && iv.channel !== null && D.audios[iv.channel]) {
      chip.append(` · 🎧 ${iv.channel + 1}`);
      chip.title += `\nTracé en écoutant ${D.audios[iv.channel].name}`;
    }
    chipExtras(chip, iv);
    const x = document.createElement("button");
    x.textContent = "×"; x.title = "Effacer";
    x.onclick = ev => { ev.stopPropagation(); remove(i); };
    chip.onclick = () => {
      selected = i; otherSel = null; ownHidden = false;
      const span = view.t1 - view.t0;
      if (iv.t1 < view.t0 || iv.t0 > view.t1) {
        view.t0 = (iv.t0 + iv.t1) / 2 - span / 2; view.t1 = view.t0 + span; clampView();
      }
      list(); draw();
    };
    chip.append(x); box.appendChild(chip);
  });
  others();
  showTypes(); showQualities(); buildBubble(); setHeight();
}
// Texte d'une pastille : le temps, et la bande d'une fenêtre temps-fréquence.
const chipText = iv => `${iv.t0.toFixed(1)}–${iv.t1.toFixed(1)} s`
  + (isBox(iv) ? ` · ${[iv.f0, iv.f1].map(f => (f / 1000).toFixed(digits(1))).join("–")} kHz` : "");
// FME (bouton « FME » allumé) et bulle 💬 d'une fenêtre commentée, au bout de la pastille.
function chipExtras(chip, iv) {
  const f = fmeOn() ? fmeOf(iv) : null;
  if (f != null) {
    const s = document.createElement("span");
    s.className = "fme"; s.textContent = `FME ${(f / 1000).toFixed(digits(2))}`;
    s.title = `Fréquence du maximum d'énergie : ${khz(f)} kHz`;
    chip.append(" · ", s);
  }
  if (iv.note) {
    const n = document.createElement("span");
    n.textContent = " 💬"; n.title = `Commentaire : ${iv.note}`;
    chip.append(n);
  }
}
// Envois déjà faits sur l'extrait, une ligne chacun du plus ancien au plus récent (soi compris,
// et plusieurs fois la même personne si elle est repassée). Un clic sur le nom et la date rend
// l'envoi silencieux (plus dessiné), un autre le réaffiche ; un clic sur une pastille y amène la
// vue ; rien ne s'y modifie. Un envoi d'un annotateur masqué dans le panneau de gauche reste
// listé, marqué « masqué » : un extrait sans rien de dessiné n'est pas pris pour non annoté.
function others() {
  const box = $("others");
  box.innerHTML = "";
  histRows().forEach(r => {
    const row = document.createElement("div");
    row.className = "ivrow" + (r.masked ? " masked" : r.silent ? " silent" : "");
    const head = document.createElement(r.masked ? "span" : "button");
    head.className = "head";
    head.innerHTML = '<span class="who"></span><span class="when"></span>';
    head.querySelector(".who").textContent = `${r.who} :`;
    head.querySelector(".when").textContent = r.date;
    if (r.masked) {
      head.title = "Annotateur choisi dans « Masquer les annotations de » (panneau de gauche)";
    } else {
      head.title = r.silent ? "Envoi silencieux : cliquer pour le réafficher"
        : "Cliquer pour rendre cet envoi silencieux (plus dessiné)";
      head.onclick = () => {
        const key = muteKey(r);
        if (muted.has(key)) muted.delete(key); else muted.add(key);
        otherSel = null; list(); draw();
      };
    }
    row.appendChild(head);
    const say = text => {
      const none = document.createElement("span");
      none.className = "none"; none.textContent = text; row.appendChild(none);
    };
    if (r.masked) {  // rien sur le contenu (vide ou pas) : ce serait le dévoiler
      say("annotations masquées : décocher le bouton « Masquer les annotations »");
    } else if (!r.intervals.length) {
      say("aucune fenêtre");
    }
    if (!r.masked) r.intervals.forEach((raw, j) => {
      const iv = ivOf(raw), {t0, t1, label: l, quality: q} = iv;
      const chip = document.createElement("span");
      chip.className = "chip ro" + (otherSel === `${r.idx}:${j}` ? " sel" : "");
      chip.style.background = `rgba(${rgb(l)}, 0.10)`; chip.style.borderColor = `rgb(${rgb(l)})`;
      chip.title = `Tracé par ${r.who}${r.date ? ` le ${r.date}` : ""} (lecture seule)`;
      chip.append(`${chipText(iv)} · ${labelName(l)}`);
      if (q) {
        const b = document.createElement("b");
        b.className = "q"; b.dataset.q = q; b.textContent = q; chip.append(" · ", b);
      }
      chipExtras(chip, iv);
      chip.onclick = () => {
        selected = -1; otherSel = r.silent ? null : `${r.idx}:${j}`;
        const span = view.t1 - view.t0;
        if (t1 < view.t0 || t0 > view.t1) {
          view.t0 = (t0 + t1) / 2 - span / 2; view.t1 = view.t0 + span; clampView();
        }
        list(); draw();
      };
      row.appendChild(chip);
    });
    box.appendChild(row);
  });
}
function changed() { list(); draw(); emit(); }
function remove(i) { intervals.splice(i, 1); selected = -1; changed(); }
const localX = e => e.clientX - canvas.getBoundingClientRect().left;
const localY = e => e.clientY - canvas.getBoundingClientRect().top;
// [indice, bord ("t0", "t1" en temps ; "f0", "f1" en fréquence) ou null] de la fenêtre sous le
// curseur ; la dernière tracée d'abord (dessinée au-dessus).
function hit(x, y) {
  if (ownHidden) return [-1, null];  // ses fenêtres cachées ne se prennent pas
  for (let i = intervals.length - 1; i >= 0; i--) {
    const iv = intervals[i], x0 = xOf(iv.t0), x1 = xOf(iv.t1), y0 = ivTop(iv), y1 = ivBot(iv);
    const inY = y >= y0 - 6 && y <= y1 + 6, inX = x >= x0 - 6 && x <= x1 + 6;
    if (inY && Math.abs(x - x0) < 6) return [i, "t0"];
    if (inY && Math.abs(x - x1) < 6) return [i, "t1"];
    if (isBox(iv) && inX && Math.abs(y - y0) < 6) return [i, "f1"];
    if (isBox(iv) && inX && Math.abs(y - y1) < 6) return [i, "f0"];
  }
  const t = tOf(x), f = fOf(y);
  for (let i = intervals.length - 1; i >= 0; i--) {
    if (inside(intervals[i], t, f)) return [i, null];
  }
  return [-1, null];
}
const inside = (iv, t, f) => t >= Math.min(iv.t0, iv.t1) && t <= Math.max(iv.t0, iv.t1)
  && (!isBox(iv) || (f >= Math.min(iv.f0, iv.f1) && f <= Math.max(iv.f0, iv.f1)));
function otherAt(t, f) {  // "k:j" de la fenêtre d'un autre annotateur sous (t, f), ou null
  let found = null;
  drawnRows().forEach(o => o.intervals.forEach((raw, j) => {
    if (inside(ivOf(raw), t, f)) found = `${o.idx}:${j}`;
  }));
  return found;
}
// Fenêtre en cours de tracé : rectangle si l'on trace en temps-fréquence et que le geste a une
// hauteur (6 px au moins), sinon toute la hauteur.
function drawnBox(d) {
  const iv = {t0: Math.min(d.t, d.t2), t1: Math.max(d.t, d.t2), label: newLabel,
              f0: null, f1: null};
  if (d.tf && Math.abs(yOf(d.f) - yOf(d.f2)) >= 6) {
    iv.f0 = Math.min(d.f, d.f2); iv.f1 = Math.max(d.f, d.f2);
  }
  return iv;
}
const clampF = f => Math.min(Math.max(f, 0), fmax());
function bandLine(y) {  // 0 ou 1 : pointillé de la bande sous le curseur, sinon -1
  return S.band.findIndex(f => Math.abs(yOf(f) - y) < 5);
}

// --- Souris et clavier -------------------------------------------------------------------
canvas.addEventListener("wheel", e => {
  e.preventDefault();
  const factor = Math.exp((e.deltaY || e.deltaX) * 0.0015);
  if (e.shiftKey) zoomFreq(factor, fOf(localY(e)));
  else zoomTime(factor, tOf(localX(e)));
}, {passive: false});

// Clic gauche : tracer un intervalle, en tirer un bord, ou tirer une limite de la bande.
// Clic droit + glisser : se déplacer. Le menu du clic droit ne s'ouvre pas sur le
// spectrogramme, ni au relâché d'un déplacement (Windows l'ouvre là).
let drag = null, noMenuUntil = 0;
canvas.addEventListener("mousedown", e => {
  if ((e.button !== 0 && e.button !== 2) || !D || drag) return;
  canvas.focus();
  const x = localX(e), y = localY(e), line = bandLine(y);
  const t = Math.min(Math.max(tOf(x), D.t0), D.t1);  // un clic hors de l'extrait est borné
  const f = clampF(fOf(y));
  const right = e.button === 2;
  const [i, edge] = !right ? hit(x, y) : [-1, null];
  let mode = "pan";
  // Bord en fréquence d'une fenêtre, puis frontière de la bande d'écoute, puis bord en temps.
  if (!right && edge && edge[0] === "f") mode = "edge";
  else if (!right && line >= 0) mode = "band";
  else if (!right) mode = edge ? "edge" : "draw";
  if (mode === "draw" && ownHidden) { ownHidden = false; list(); }
  drag = {mode, right, x: e.clientX, y: e.clientY, view: {...view}, moved: false, t, t2: t, i,
          edge, line, f, f2: f, tf: (boxKind() === "tf") !== e.altKey};
});
const gapOn = () => tool("gap3") && $("gap3").classList.contains("on");
canvas.addEventListener("mouseleave", () => { hoverT = null; if (gapOn() && D && view) draw(); });
canvas.addEventListener("mousemove", e => {
  if (!D) return;
  hoverT = tOf(localX(e));
  if (gapOn() && view && !drag) draw();
  if (drag) return;
  const x = localX(e), y = localY(e), edge = hit(x, y)[1];
  canvas.style.cursor = edge && edge[0] === "f" ? "ns-resize"
    : bandLine(y) >= 0 ? "ns-resize" : edge ? "ew-resize" : "crosshair";
});
window.addEventListener("mousemove", e => {
  if (!drag) return;
  if (view) hoverT = tOf(localX(e));
  const dx = e.clientX - drag.x, dy = e.clientY - drag.y;
  if (Math.abs(dx) + Math.abs(dy) > 3) drag.moved = true;
  if (!drag.moved) return;
  if (drag.mode === "pan" && !drag.wide) {
    drag.wide = true;
    if (wide && wide.src === D.audios[shownTrack()].src) {
      spec = wide.canvas; specView = wide.view; specKey = "large";
    }
  }
  const t = Math.min(Math.max(tOf(localX(e)), D.t0), D.t1);
  if (drag.mode === "pan") {
    canvas.style.cursor = "grabbing";
    const dt = dx / W() * (drag.view.t1 - drag.view.t0);
    const df = dy / PH() * (drag.view.f1 - drag.view.f0);
    view = {t0: drag.view.t0 - dt, t1: drag.view.t1 - dt,
            f0: drag.view.f0 + df, f1: drag.view.f1 + df};
    clampView(); moved(); return;
  } else if (drag.mode === "band") {
    const f = Math.max(0, fOf(localY(e)));
    if (drag.line === 0) setBand(Math.min(f, S.band[1] - minBandHz()), S.band[1]);
    else setBand(S.band[0], Math.max(f, S.band[0] + minBandHz()));
  } else if (drag.mode === "edge") {
    intervals[drag.i][drag.edge] = drag.edge[0] === "f" ? clampF(fOf(localY(e))) : t;
  } else {
    drag.t2 = t; drag.f2 = clampF(fOf(localY(e)));
  }
  draw();
});
window.addEventListener("mouseup", e => {
  if (!drag || (e.button === 2) !== drag.right) return;
  const d = drag; drag = null;
  if (d.right) noMenuUntil = performance.now() + 500;
  if (d.mode === "pan" && d.moved) {
    canvas.style.cursor = "crosshair"; clearTimeout(settle); settling = false; draw(); return;
  }
  if (!d.moved) {
    if (d.right) return;  // clic droit sans glisser : rien
    // Sélection par un clic seulement : un clic sur une étiquette change alors cet intervalle.
    selected = d.i;
    otherSel = d.i >= 0 ? null : otherAt(d.t, d.f);
    list();
    const p = players[active];  // la lecture reprendra de cet instant
    if (p && d.t >= D.t0 && d.t <= D.t1) p.currentTime = Math.max(0, d.t - D.audios[active].start);
    draw();
    return;
  }
  if (d.mode === "draw") {
    const box = drawnBox(d);
    if (box.label == null) {  // plusieurs cibles, aucune étiquette choisie : rien n'est rangé
      const none = document.querySelector("#ivbtns .none");
      if (none) { none.classList.remove("refused"); void none.offsetWidth;
                  none.classList.add("refused"); }
      draw();
    } else if (box.t1 - box.t0 >= 0.05) {
      intervals.push({...box, quality: tool("quality") ? newQuality : null,
                      channel: shownTrack(), fme: null, note: null});
      selected = -1; changed();
    } else draw();
  } else if (d.mode === "edge") {
    const iv = intervals[d.i];
    [iv.t0, iv.t1] = [Math.min(iv.t0, iv.t1), Math.max(iv.t0, iv.t1)];
    if (isBox(iv)) {  // 50 Hz de hauteur au moins (moins pour une cible étroite : `minBoxHz`)
      [iv.f0, iv.f1] = [Math.min(iv.f0, iv.f1), Math.max(iv.f0, iv.f1)];
      if (iv.f1 - iv.f0 < minBoxHz()) iv.f1 = Math.min(fmax(), iv.f0 + minBoxHz());
    }
    if (iv.t1 - iv.t0 < 0.05) remove(d.i); else changed();
  }
});
canvas.addEventListener("contextmenu", e => e.preventDefault());
window.addEventListener("contextmenu", e => {
  if (drag || performance.now() < noMenuUntil) e.preventDefault();
});
canvas.addEventListener("dblclick", () => {
  view = {t0: D.t0, t1: D.t1, f0: 0, f1: Math.min(D.fview, fmax())}; draw();
});
// Les boutons de la barre ne prennent pas la main : barre d'espace, Suppr et 1 à 4 restent
// au spectrogramme.
document.querySelectorAll(".bar").forEach(bar => bar.addEventListener("mousedown", e => {
  if (e.target.tagName === "BUTTON") e.preventDefault();
}));
$("follow").onclick = () => {
  const on = $("follow").classList.toggle("on");
  $("follow").setAttribute("aria-pressed", String(on));
};
$("gap3").onclick = () => {
  const on = $("gap3").classList.toggle("on");
  $("gap3").setAttribute("aria-pressed", String(on));
  if (D && view) draw();
};
$("edges").onclick = () => {
  S.edges = S.edges === false;  // allumé <-> éteint ; retenu d'un extrait à l'autre
  saveSettings(); showSettings();
  if (D && view) draw();
};
$("home").onclick = () => canvas.dispatchEvent(new Event("dblclick"));
["boxt", "boxtf"].forEach(id => {
  $(id).onclick = () => { S.box = $(id).value; saveSettings(); showSettings(); };
});
$("fmebtn").onclick = () => {
  S.fme = !S.fme; saveSettings(); showSettings();
  if (D && view) { list(); draw(); }
};
document.addEventListener("keydown", e => {
  // Aucun raccourci n'envoie l'extrait : seul le bouton « Valider » à l'écran le fait.
  if (["SELECT", "INPUT", "TEXTAREA"].includes(e.target.tagName)) return;
  if (e.code === "Space") {
    e.preventDefault();
    const p = players[active]; if (p) (p.paused ? p.play() : p.pause());
  } else if (D && /^[1-9]$/.test(e.key) && shownLabels()[+e.key - 1]) {
    setNext(shownLabels()[+e.key - 1][0]);
  } else if ((e.key === "Delete" || e.key === "Backspace") && selected >= 0) {
    remove(selected);
  } else if (view && (e.key === "ArrowLeft" || e.key === "ArrowRight")) {
    e.preventDefault();  // un quart de la vue par appui
    const span = view.t1 - view.t0, s = (e.key === "ArrowLeft" ? -0.25 : 0.25) * span;
    view.t0 += s; view.t1 += s; clampView(); moved();
  }
});

// Thème de la page, clair ou sombre : `base` s'il est donné, sinon d'après la couleur du fond.
function theme(t) {
  if (!t) return;
  let base = t.base;
  const m = /^#?([0-9a-f]{2})([0-9a-f]{2})([0-9a-f]{2})/i.exec(t.backgroundColor || "");
  if (!base && m) {
    const [r, g, b] = m.slice(1).map(x => parseInt(x, 16));
    base = 0.299 * r + 0.587 * g + 0.114 * b > 128 ? "light" : "dark";
  }
  if (base === "light" || base === "dark") document.documentElement.dataset.theme = base;
}
// Habillage choisi dans le poste : mode (jour / nuit) et style, posés en variables de la page.
function look(l) {
  if (!l) return;
  const root = document.documentElement, rename = {"bg-2": "fond", "surface-solid": "champ"};
  if (l.theme) root.dataset.theme = l.theme;
  const mode = root.dataset.theme
    || (matchMedia("(prefers-color-scheme: light)").matches ? "light" : "dark");
  for (const [k, v] of Object.entries((l.vars || {})[mode] || {})) {
    const name = "--" + (rename[k] || k);
    if (l.style === "braise" && !l.theme) root.style.removeProperty(name);
    else root.style.setProperty(name, v);
  }
}
window.addEventListener("message", e => {
  if (e.data && e.data.type === "streamlit:render") {
    theme(e.data.theme); look(e.data.args && e.data.args.look); render(e.data.args);
  }
  // Paquet d'écoute : extrait envoyé, sa copie de sauvegarde est effacée (S20).
  if (e.data && e.data.type === "kit:forget" && e.data.key) backupClear(e.data.key);
});
window.addEventListener("resize", () => { if (D) resize(); });
// Polices chargées après le premier dessin : graduations et hauteur de la barre à refaire.
if (document.fonts) {
  document.fonts.addEventListener("loadingdone", () => { if (D) { resize(); setHeight(); } });
}
send("streamlit:componentReady", {apiVersion: 1});
</script></body></html>
"""


def _page() -> str:
    from matplotlib import colormaps

    from kit.inputs.labels import (
        DEFAULT_EDGES_S,
        TARGET_EDGES_S,
        TARGET_INTERVAL_LABELS,
        TARGETS,
        edges_of,
    )

    magma = [[round(255 * c) for c in colormaps["magma"](i / 255)[:3]] for i in range(256)]
    colors = {k: [int(v[i : i + 2], 16) for i in (1, 3, 5)] for k, v in LABEL_COLORS.items()}
    return (
        INDEX.replace("__MAGMA__", json.dumps(magma))
        .replace("__COLORS__", json.dumps(colors))
        .replace("__EDGE_DEFAULT__", json.dumps(list(DEFAULT_EDGES_S)))
        .replace(
            "__EDGE_OF__", json.dumps({lab: list(edges_of(lab)) for lab in TARGET_INTERVAL_LABELS})
        )
        .replace("__EDGE_TXT__", _edges_text(TARGETS, TARGET_EDGES_S, DEFAULT_EDGES_S))
        .replace("__FONTS__", FONTS)
    )


def _edges_text(targets: list[dict], edges: dict, default: tuple[float, float]) -> str:
    """« A. blanci : 0,07 s au début, 0,2 s à la fin ; hors cibles : … » (libellés à trous)."""

    def one(name: str, pair: tuple[float, float]) -> str:
        first, last = (f"{x:g}".replace(".", ",") for x in pair)  # virgule : les nombres seuls
        return EDGES_TEXT.format(nom=name, debut=first, fin=last)

    parts = [one(t["nom_court"], edges[t["code"]]) for t in targets]
    return " ; ".join([*parts, one("hors cibles", default)])


# Tampons de l'apprentissage d'une cible, dans l'aide des zones tampons.
EDGES_TEXT = "{nom} : {debut} s au début, {fin} s à la fin"


def _prepare() -> Path:
    """Page du composant, réécrite si elle a changé (mise à jour du code)."""
    (VIEWER_DIR / "assets").mkdir(parents=True, exist_ok=True)
    index = VIEWER_DIR / "index.html"
    page = _page()
    if not index.exists() or index.read_text(encoding="utf-8") != page:
        index.write_text(page, encoding="utf-8")
    return VIEWER_DIR


def asset_src(name_key: str, suffix: str) -> str:
    """Chemin, relatif à la page, du fichier que `asset(…, name_key=name_key)` écrira : connu
    avant d'avoir le contenu (le navigateur peut attendre le fichier de l'extrait suivant)."""
    return f"assets/{hashlib.sha1(name_key.encode()).hexdigest()[:20]}{suffix}"


def asset(data: bytes, suffix: str, name_key: str | None = None) -> str:
    """Range `data` à côté de la page (nom = empreinte du contenu, ou de `name_key`) ; chemin
    relatif à la page. Écriture atomique : le navigateur ne voit jamais un fichier à moitié
    écrit. Seuls les `KEEP_ASSETS` fichiers les plus récents sont gardés."""
    folder = VIEWER_DIR / "assets"
    folder.mkdir(parents=True, exist_ok=True)
    if name_key is None:
        name = hashlib.sha1(data).hexdigest()[:20] + suffix
    else:
        name = asset_src(name_key, suffix).removeprefix("assets/")
    path = folder / name
    if not path.exists():
        tmp = path.with_name(f".{name}.{threading.get_ident()}")
        tmp.write_bytes(data)
        tmp.replace(path)
        old = sorted(  # sans les fichiers en cours d'écriture (« . ») d'un autre fil
            (p for p in folder.iterdir() if not p.name.startswith(".")),
            key=_mtime,
            reverse=True,
        )
        for stale in old[KEEP_ASSETS:]:
            try:
                stale.unlink(missing_ok=True)
            except OSError:  # Windows : fichier encore ouvert (lecteur, serveur) ; au prochain
                pass
    return f"assets/{name}"


def _mtime(path: Path) -> float:
    try:
        return path.stat().st_mtime
    except FileNotFoundError:  # effacé entre-temps par un autre fil
        return 0.0


_component = None


def _intervals(intervals: list | None) -> list[list]:
    """[début, fin, label, qualité, piste écoutée, fréquence basse, fréquence haute, FME,
    commentaire] de chaque fenêtre (None si absentes : fenêtre en temps seulement, FME pas
    encore mesurée, pas de commentaire)."""

    def hz(x) -> float | None:
        try:
            x = float(x)
        except (TypeError, ValueError):
            return None
        return x if x == x else None  # NaN (case vide relue par pandas) : absente

    out = []
    for i in intervals or []:
        i = [*i, *[None] * (9 - len(i))]
        out.append(
            [
                float(i[0]),
                float(i[1]),
                str(i[2]),
                i[3],
                None if i[4] is None else int(i[4]),
                hz(i[5]),
                hz(i[6]),
                hz(i[7]),
                (str(i[8]).strip() or None) if isinstance(i[8], str) else None,
            ]
        )
    return out


def viewer_args(
    t0: float,
    t1: float,
    audios: list[tuple[str, str, float]],
    candidate: tuple[float, float] | None,
    band_hz: tuple[float, float],
    key: str,
    labels: list[tuple[str, str]],
    intervals: list | None = None,
    channel: int = 0,
    others: dict[str, list] | None = None,
    intervals_key: str = "",
    colors: dict[str, str] | None = None,
    fview_hz: float = 10_000.0,
    height: int = 320,
    next_audios: list[list[tuple[str, str, float]]] | None = None,
    qualities: list[str] | None = None,
    names: dict[str, str] | None = None,
    suggestions: list[tuple[str, str, str]] | None = None,
    submit: dict | None = None,
    notes: list[str] | None = None,
    history: list[dict] | None = None,
    comment_reset: int | None = None,
    track: int | None = None,
    default_label: str | None = None,
    project: str | None = None,
    toolbox: dict | None = None,
    gap_choices: list[tuple[str, float]] | None = None,
    bands: dict[str, tuple[float, float]] | None = None,
    color_floor_hz: float = 500.0,
    detector: str | None = None,
    choose_label: bool = False,
) -> dict:
    """Arguments du composant. `audios` : (nom, chemin rendu par `asset`, début en s dans
    l'enregistrement), couvrant [t0, t1] ; `candidate` : (début, fin) du candidat de la file,
    repéré au pied du spectrogramme (None : pas de repère) ;
    `key` : identifie l'extrait (un autre extrait remet la vue et les intervalles à zéro) ;
    `labels` : (code, nom) des intervalles, `colors` : {code : #RRGGBB} de celles qui n'ont pas
    de couleur dans `style.LABEL_COLORS` ; `intervals` : [début, fin, label, qualité] affichés à
    l'ouverture de l'extrait, ou quand `intervals_key` change (autre annotateur) ; `others` :
    {annotateur : intervalles}, ceux des autres, affichés sans pouvoir être modifiés ;
    `band_hz`, `channel` : réglages de départ, la première fois ; `track` : piste sur
    laquelle s'ouvre cet extrait, quel que soit le micro choisi d'habitude (un clic sur un
    micro la quitte) ;
    `next_audios` : une liste comme `audios` par extrait suivant (les deux prochains), que le
    navigateur prépare dans l'ordre pendant qu'on annote celui-ci (fichiers attendus s'ils ne
    sont pas encore écrits) ;
    `qualities` : celles proposées (défaut : A, B, C) ; `names` : {code : nom} de toutes les
    étiquettes connues, même retirées (pastilles des intervalles déjà posés) ; `suggestions` :
    (code, nom, #RRGGBB) que le « + » propose avant un nom libre ; avec elles, les « − » et les
    « + » des qualités (la liste se garde : `etiquettes.py`) ; `submit` : {label, disabled,
    help} du bouton « Valider » à droite du spectrogramme (absent : pas de bouton) ; `notes` :
    phrases sous le spectrogramme ; `history` : les envois déjà faits sur l'extrait, du plus
    ancien au plus récent ({id, who, date, intervals, masked},
    `workbench.extract_history` ; les siens compris, en pointillés comme les autres),
    une ligne chacun sous la sienne (« Vous »), en lecture seule, chacun dessiné sur le
    spectrogramme sauf s'il est masqué (`masked` : son annotateur est coché dans « Masquer les
    annotations de », la ligne le dit) ou rendu silencieux d'un clic sur son nom ; sans lui,
    une ligne par annotateur de `others` ; `default_label` : étiquette des fenêtres quand
    aucune n'est affichée (boîte à outils), celle de l'espèce du projet (défaut : la première
    de `labels`) ; `project` : nom du projet affiché dans la boîte à outils, dont le poste
    enregistre la boîte (action « toolbox ») ; `toolbox` : celle retenue pour lui
    (`projets.read_toolbox`, None s'il n'en a pas encore) ; `gap_choices` : (libellé, s) des
    fenêtres des encodeurs du projet, proposées pour les pointillés autour du curseur (vide :
    durée libre, 3 s au départ) ; `comment_reset` : compteur de validations, qui affiche la
    zone de commentaire global sur l'extrait sous le spectrogramme (absent : pas de zone) et la
    vide quand il change ; la valeur renvoyée porte `comment` et ce `reset` ; `bands` :
    {étiquette : bande en Hz} de chaque cible (`workbench.label_bands`), où se cherche la FME
    d'une fenêtre en temps seulement de cette étiquette (sinon dans `band_hz`) ; `fview_hz` :
    haut de la vue à l'ouverture (`workbench.view_top_hz`) ; `color_floor_hz` : bas de la bande
    où se cale l'échelle des couleurs (`workbench.color_floor_hz`, 500 Hz pour A. blanci) ;
    `detector` : nom du détecteur (défaut : celui du processus, `detecteurs.detector_name`),
    sous lequel le navigateur retient le passe-bande réglé (les autres réglages d'oreille sont
    communs à tous les détecteurs) ; `choose_label` : projet à plusieurs cibles sans étiquette
    par défaut (`workbench.default_label_of`) : aucune étiquette implicite, tracer sans en avoir
    affiché une est refusé (S33 de l'audit de portabilité)."""
    from kit.core import detecteurs

    return {
        "t0": float(t0),
        "t1": float(t1),
        "fview": float(fview_hz),
        "audios": [
            {"name": name, "src": src, "start": float(start)} for name, src, start in audios
        ],
        "candidate": None if candidate is None else [float(c) for c in candidate],
        "band": [float(f) for f in band_hz],
        "bands": {str(k): [float(f) for f in v] for k, v in (bands or {}).items()},
        "fcolor": float(color_floor_hz),
        "detector": str(detector if detector is not None else detecteurs.detector_name()),
        "extract": key,
        "labels": [list(label) for label in labels],
        "colors": {
            k: [int(v[i : i + 2], 16) for i in (1, 3, 5)] for k, v in (colors or {}).items()
        },
        "intervals": _intervals(intervals),
        "ivkey": str(intervals_key),
        "others": [
            {"who": str(who), "intervals": _intervals(ivs)} for who, ivs in (others or {}).items()
        ],
        "qualities": list(qualities if qualities is not None else QUALITIES),
        "names": {str(k): str(v) for k, v in (names or {}).items()},
        "suggestions": [list(x) for x in suggestions] if suggestions is not None else None,
        "manage": suggestions is not None,
        "submit": submit,
        "reset": comment_reset,
        "notes": [str(n) for n in notes or []],
        "history": None
        if history is None
        else [
            {
                "id": str(h.get("id", i)),
                "who": str(h["who"] or "(sans nom)"),
                "date": str(h.get("date") or ""),
                "intervals": _intervals(h["intervals"]),
                "masked": bool(h.get("masked")),
            }
            for i, h in enumerate(history)
        ],
        "channel": int(channel),
        "track": None if track is None else int(track),
        "default_label": None if default_label is None else str(default_label),
        "choose_label": bool(choose_label),
        "project": None if project is None else str(project),
        "toolbox": toolbox,
        "gap_choices": [[str(n), float(s)] for n, s in gap_choices or []],
        "height": int(height),
        "next": [
            [{"name": name, "src": src, "start": float(start)} for name, src, start in audios]
            for audios in next_audios or []
        ],
    }


def viewer(args: dict, component_key: str = "viewer") -> dict | None:
    """Affiche le visualiseur ; renvoie sa dernière valeur ({key, ivkey, channel, intervals}) ou
    None."""
    global _component
    if _component is None:
        import streamlit.components.v1 as components

        _component = components.declare_component("blanci_viewer", path=str(_prepare()))
    return _component(**args, look=look(), key=component_key, default=None)
