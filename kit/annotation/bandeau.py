"""Bandeau du poste d'annotation, repris du tableau de bord : titre, A. blanci en 8-bit perchée
sur un vrai chant (spectrogramme balayé par une tête de lecture), mosaïque de pixels ambrés.

Composant Streamlit à part, comme le visualiseur : la page et ses fichiers sont servis une
fois, l'animation continue d'un clic à l'autre (rien n'est renvoyé à chaque réexécution).
Il est posé sur la page sans cadre : son fond (dégradé de nuit, lueurs, filet du bas) et ses
marges sont ceux du conteneur, dans la feuille de style du poste (`style.py`) ; la page du
composant reste transparente. Ses encres suivent le thème que Streamlit lui passe (clair ou
sombre) ; le spectrogramme reste sombre dans les deux.
L'image, le son et la grenouille sont ceux du tableau de bord (`documentation/tableau-de-bord/`,
produits par `spectrogramme.py` et `grenouille.py`), recopiés à côté de la page quand ils
changent ; sans eux, le bandeau garde son titre (sans `chant.mp3`, pas de bouton d'écoute).

**En-tête d'un autre projet** (`save_header`, panneau « Projet » du poste) : titre, espèce,
sous-titre et un chant (WAV, MP3, FLAC, OGG) avec sa bande de fréquences ; le spectrogramme
est calculé ici, cadré sur la bande (pointillés), et le bouton d'écoute joue ce chant. La
grenouille 8-bit est celle d'A. blanci : elle n'apparaît qu'avec l'en-tête d'origine. Le tout
est rangé dans `entete/` du dossier d'annotations du détecteur
(`detecteurs/<Nom>/annotations/entete/` : `entete.json`, `chant.wav`, `spectrogramme.png`).

**En-tête de départ d'un détecteur** (`detector_header`) : tiré de ses cibles (titre : son nom ;
taxons : ses cibles ; ni chant, ni spectrogramme, ni sprite), écrit dans son projet de départ au
premier lancement du poste (`projets.ensure_start_project`) ; `start_header` le donne à défaut.
Celui d'A. blanci et sa grenouille (`ORIGINAL_HEADER`) est l'`entete/entete.json` du projet de
Blanci, comme l'en-tête de tout projet : le code ne fait de cas d'aucun détecteur (n° 228).

**Références supplémentaires** (`add_reference`, annotation multi-espèces) : d'autres chants
de référence, chacun avec son espèce, son spectrogramme (calculé d'après le son et cadré sur sa
bande, ou une image fournie telle quelle) et son bouton d'écoute, en vignettes sous le
spectrogramme principal. Rangées à côté de l'en-tête (`references.json`, `reference_*.wav`,
`reference_*.png`), y compris pour l'en-tête d'origine.
"""

from __future__ import annotations

import hashlib
import io
import json
import shutil
import tempfile
from pathlib import Path

from kit.annotation.habillage import look
from kit.annotation.style import FONTS
from kit.core import detecteurs
from kit.core.config import PROJECT_ROOT

BANDEAU_DIR = Path(tempfile.gettempdir()) / "blanci_bandeau"
SOURCES = PROJECT_ROOT / "documentation" / "tableau-de-bord"
FILES = ("spectrogramme.jpg", "chant.mp3", "grenouille.json")
REFERENCES_FILE = "references.json"
MAX_REFERENCES = 12
HEADER_DIR = detecteurs.annotations_dir() / "entete"
MAX_SONG_S = 30.0  # chant du bandeau : les 30 premières secondes au plus

# En-tête d'origine du poste : A. blanci, le chant et le spectrogramme du tableau de bord
# (3–6 kHz, bande 4,4–5,5 kHz), la grenouille 8-bit (`sprite` : image et son servis depuis
# `SOURCES`). C'est l'`entete/entete.json` du projet de Blanci (n° 228) ; gardé ici pour le
# réécrire et pour les tests.
ORIGINAL_HEADER = {
    "title": "Poste d'annotation d'",
    "species": "Anomaloglossus blanci",
    "subtitle": "",
    "image": "spectrogramme.jpg",
    "sound": "chant.mp3",
    "alt": "Spectrogramme de 18 s d'un chant d'A. blanci enregistré à Molokoi, de 3 à 6 kHz : "
    "notes brèves et régulières vers 5 kHz",
    "legend": "chant d'A. blanci enregistré à Molokoi le 26/02/2024, 18 s : notes de 0,09 s · "
    "bande 4,4–5,5 kHz en pointillés",
    "top_khz": 6.0,
    "bottom_khz": 3.0,
    "band_top": 16.7,
    "band_height": 36.7,
    "cycle_ms": 18000,
    "sprite": True,
    "band_khz": [4.4, 5.5],  # pour pré-remplir « Modifier le projet »
}

INDEX = r"""<!doctype html>
<html lang="fr"><head><meta charset="utf-8">
<link rel="stylesheet" href="__FONTS__">
<style>
  /* Le bandeau du tableau de bord (modele.html), resserré pour laisser la place au poste. Pas
     de color-scheme sombre : différent de celui du cadre, il rendrait son fond opaque. */
  :root { --ink: #E9F2EC; --muted: #93A89D; --accent: #F5A53A;
          --mono: "JetBrains Mono", ui-monospace, Menlo, monospace;
          --titre: linear-gradient(100deg, #FFFFFF 0%, #FFF3D6 40%, #FFD27A 70%, #F5A53A 100%);
          --titre-i: linear-gradient(100deg, #FFE08A, #F5A53A 45%, #E4573F 80%, #C0397A);
          --titre-ombre: drop-shadow(0 2px 10px rgba(4, 8, 7, .9)); }
  /* Thème clair (data-theme : celui que Streamlit passe au composant ; avant, le système). */
  @media (prefers-color-scheme: light) {
    html:not([data-theme="dark"]) {
      --ink: #11201A; --muted: #55675E; --accent: #B9530D; --titre-ombre: none;
      --titre: linear-gradient(100deg, #11201A 0%, #3A2414 45%, #8A3A0C 75%, #B9530D 100%);
      --titre-i: linear-gradient(100deg, #A86F00, #B9530D 45%, #C2352A 80%, #8A1F5C); }
  }
  html[data-theme="light"] {
    --ink: #11201A; --muted: #55675E; --accent: #B9530D; --titre-ombre: none;
    --titre: linear-gradient(100deg, #11201A 0%, #3A2414 45%, #8A3A0C 75%, #B9530D 100%);
    --titre-i: linear-gradient(100deg, #A86F00, #B9530D 45%, #C2352A 80%, #8A1F5C); }
  /* Boutons ronds de l'en-tête : mode jour / nuit, et style (celui qui est actif ; un clic
     déploie les autres vers la droite). */
  .outils { position: relative; z-index: 3; display: flex; align-items: center; gap: 10px; }
  .rond { flex: none; width: 36px; height: 36px; padding: 0; border-radius: 50%; cursor: pointer;
          display: grid; place-items: center; font-size: 17px; line-height: 1; color: var(--ink);
          background: color-mix(in srgb, var(--ink) 9%, transparent);
          border: 1px solid color-mix(in srgb, var(--ink) 28%, transparent);
          transition: border-color .2s, box-shadow .2s, transform .15s; }
  .rond:hover { border-color: var(--accent); box-shadow: 0 0 16px -4px var(--accent);
                transform: translateY(-1px); }
  .rond:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }
  .styles { display: flex; align-items: center; }
  .choix { display: flex; align-items: center; gap: 8px; overflow: hidden; max-width: 0;
           opacity: 0; pointer-events: none; padding: 5px 0;
           transition: max-width .35s cubic-bezier(.2, .7, .2, 1), opacity .25s, padding .35s; }
  .styles.ouvert .choix { max-width: 320px; opacity: 1; pointer-events: auto;
                          padding: 5px 5px 5px 10px; }
  .choix .rond { transform: translateX(-26px); opacity: 0;
                 transition: transform .35s cubic-bezier(.2, .7, .2, 1), opacity .3s,
                             border-color .2s, box-shadow .2s; }
  .styles.ouvert .choix .rond { transform: none; opacity: 1; }
  .styles.ouvert .choix .rond:nth-child(2) { transition-delay: .05s; }
  .styles.ouvert .choix .rond:nth-child(3) { transition-delay: .1s; }
  .styles.ouvert .choix .rond:nth-child(4) { transition-delay: .15s; }
  .rond[aria-expanded="true"] { border-color: var(--accent); }
  @media (prefers-reduced-motion: reduce) { .choix, .choix .rond { transition: none; } }
  [hidden] { display: none !important; }
  html, body { margin: 0; background: transparent; }
  body { color: var(--ink); font: 15px/1.55 "Hanken Grotesk", "Segoe UI", system-ui, sans-serif;
         -webkit-font-smoothing: antialiased; }
  /* Ni fond ni bord : ils sont au conteneur, sur la page. */
  .bande { position: relative; isolation: isolate; overflow: hidden; display: grid; gap: 12px;
           padding: clamp(8px, 1.4vw, 16px) 0 22px; }
  h1, p { margin: 0; }
  /* Titre et sous-titre, devant la grenouille, assez hauts pour qu'elle tienne dans le cadre
     au-dessus du spectrogramme (--grenouille-h : hauteur de sa toile, posée par son script ;
     34 px : les rangs vides du haut de la toile, l'écart avant le perchoir, la marge du haut). */
  .texte { position: relative; z-index: 2; display: grid; gap: 12px; align-content: start;
           min-height: calc(var(--grenouille-h, 34px) - 34px); }
  h1 { font-family: "Unbounded", "Segoe UI", system-ui, sans-serif; font-weight: 700;
       font-size: clamp(24px, 3.6vw, 44px); line-height: 1.08; letter-spacing: -.025em;
       max-width: 19ch; text-wrap: balance;
       background: var(--titre); -webkit-background-clip: text; background-clip: text;
       color: transparent; filter: var(--titre-ombre); }
  h1 i { font-family: "Instrument Serif", Georgia, serif; font-style: italic; font-weight: 400;
         font-size: 1.12em; letter-spacing: 0; padding-right: .08em;
         background: var(--titre-i); -webkit-background-clip: text; background-clip: text;
         color: transparent; }
  /* Le bouton d'écoute, sous le titre et à gauche de la grenouille (--perchoir : la place
     qu'elle prend au bord droit, posée par son script). */
  .accroche { display: flex; flex-wrap: wrap; align-items: center; gap: 12px 24px;
              max-width: calc(100% - var(--perchoir, 0px) - 16px); }
  .ecouter { flex: none; display: inline-flex; align-items: center; gap: 12px; height: 50px;
    padding: 0 22px 0 5px; border: 0; border-radius: 999px; cursor: pointer;
    font: 600 15px/1 "Hanken Grotesk", "Segoe UI", system-ui, sans-serif; letter-spacing: .01em;
    color: #1A0B03; background: linear-gradient(100deg, #FFE08A 0%, #F5A53A 48%, #E4573F 100%);
    box-shadow: 0 0 0 1px rgba(255, 224, 138, .4) inset, 0 12px 34px -12px rgba(228, 87, 63, .8),
                0 0 40px -14px rgba(245, 165, 58, .6);
    transition: transform .15s, filter .2s; }
  .ecouter:hover { transform: translateY(-1px); filter: brightness(1.07) saturate(1.05); }
  .ecouter:active { transform: none; filter: brightness(.96); }
  .ecouter:focus-visible { outline: 2px solid #FFE08A; outline-offset: 3px; }
  .ecouter .disque { width: 40px; height: 40px; border-radius: 50%; display: grid;
    place-items: center; background: #120A06; color: #FFE08A;
    box-shadow: 0 0 0 1px rgba(255, 224, 138, .25); }
  .ecouter .lire { width: 15px; height: 15px; margin-left: 2px; fill: currentColor; }
  .ecouter .egaliseur { display: none; align-items: flex-end; gap: 3px; height: 15px; }
  .ecouter .egaliseur i { width: 3px; height: 100%; border-radius: 2px; background: currentColor;
                          transform-origin: bottom; }
  .ecouter[aria-pressed="true"] .lire { display: none; }
  .ecouter[aria-pressed="true"] .egaliseur { display: flex; }
  /* A. blanci perchée sur le spectrogramme, sous le titre qui la chevauche, calée au bord
     droit du cadre (sur le tableau de bord, son tibia mord sur la marge de la page, que le
     cadre du composant ne couvre pas). */
  .perchoir { position: relative; z-index: 1; height: 0; margin-bottom: -12px;
              pointer-events: none; }
  #grenouille { position: absolute; right: 0; bottom: 0; max-width: none;
                image-rendering: pixelated; image-rendering: crisp-edges; }
  @media (max-width: 480px) {
    .texte { min-height: 0; }
    .accroche { max-width: none; }
    .perchoir { height: auto; display: flex; justify-content: flex-end; }
    #grenouille { position: static; }
  }
  .spectro { position: relative; border-radius: 12px; overflow: hidden; background: #000004;
             box-shadow: 0 0 0 1px rgba(255, 210, 120, .14),
                         0 30px 80px -30px rgba(228, 87, 63, .55),
                         0 0 60px -20px rgba(245, 165, 58, .35); }
  .spectro img { width: 100%; height: clamp(56px, 6vw, 80px); display: block; object-fit: fill;
                 filter: saturate(1.15) contrast(1.06); }
  .spectro::before { content: ""; position: absolute; inset: 0; pointer-events: none; z-index: 1;
    background: linear-gradient(180deg, rgba(0, 0, 0, .25), transparent 22%, transparent 78%,
                                rgba(0, 0, 0, .35)),
                repeating-linear-gradient(90deg, rgba(255, 255, 255, .05) 0 1px,
                                          transparent 1px 10%); }
  .tete-lecture { position: absolute; top: 0; bottom: 0; left: 0; width: 2px; z-index: 2;
    background: linear-gradient(180deg, transparent, #FFF6DC 20%, #FFF6DC 80%, transparent);
    box-shadow: 0 0 12px 2px rgba(255, 224, 138, .8), 0 0 40px 8px rgba(245, 165, 58, .35);
    pointer-events: none; opacity: 0; }
  .joue .tete-lecture { opacity: 1; }
  .tete-lecture::before { content: ""; position: absolute; top: 0; bottom: 0; right: 2px;
    width: 90px; background: linear-gradient(90deg, transparent, rgba(255, 224, 138, .12)); }
  .bande-f { position: absolute; left: 0; right: 0; top: 16.7%; height: 36.7%; z-index: 1;
    border-block: 1px dashed rgba(255, 224, 138, .85); pointer-events: none;
    background: linear-gradient(180deg, rgba(255, 224, 138, .05), rgba(255, 224, 138, 0) 50%,
                                rgba(255, 224, 138, .05)); }
  .axe { position: absolute; z-index: 2; left: 8px; font: 10.5px/1.2 var(--mono); color: #FFF0C8;
         background: rgba(0, 0, 0, .45); padding: 2px 6px; border-radius: 4px; }
  .legende { font: 11px/1.4 var(--mono); color: var(--muted); }
  /* Références supplémentaires : une vignette par espèce, sous le spectrogramme principal. */
  .refs { display: grid; gap: 10px; grid-template-columns: repeat(auto-fit, minmax(210px, 1fr)); }
  .ref { margin: 0; display: grid; gap: 5px; }
  .ref figcaption { display: flex; align-items: baseline; gap: 8px; flex-wrap: wrap;
                    font-size: 13px; }
  .ref figcaption i { font-family: "Instrument Serif", Georgia, serif; font-size: 17px;
                      color: var(--ink); }
  .ref .ref-leg { font: 10.5px/1.3 var(--mono); color: var(--muted); }
  .ref .spectro img { height: clamp(44px, 4.6vw, 60px); }
  .ref .spectro:not(.joue) .tete-lecture { opacity: 0; }
  .ref-ecouter { flex: none; align-self: center; height: 24px; padding: 0 10px; border: 0;
    border-radius: 999px; cursor: pointer; font: 600 11.5px/1 "Hanken Grotesk", system-ui,
    sans-serif; color: #1A0B03;
    background: linear-gradient(100deg, #FFE08A 0%, #F5A53A 48%, #E4573F 100%); }
  .ref-ecouter[aria-pressed="true"] { filter: brightness(.9); }
  @media (prefers-reduced-motion: no-preference) {
    .tete-lecture { opacity: 1; animation: balayage 18s linear infinite; }
    .ecouter .egaliseur i { animation: egaliseur .9s ease-in-out infinite alternate; }
    .ecouter .egaliseur i:nth-child(2) { animation-delay: -.3s; }
    .ecouter .egaliseur i:nth-child(3) { animation-delay: -.6s; }
    @keyframes egaliseur { from { transform: scaleY(.25); } to { transform: scaleY(1); } }
    .tete-lecture { animation-duration: var(--cycle, 18s); }
    @keyframes balayage { from { left: 0; } to { left: 100%; } }
    .bande > * { animation: leve .9s cubic-bezier(.2, .7, .2, 1) both; }
    .bande > :nth-child(2) { animation-delay: .08s; }
    .bande > :nth-child(3) { animation-delay: .16s; }
    .bande > :nth-child(4) { animation-delay: .24s; }
    @keyframes leve { from { transform: translateY(14px); opacity: 0; } to { transform: none; } }
  }
</style></head><body>
<header class="bande">
  <div class="texte">
    <div class="outils" id="outils">
      <button type="button" class="rond" id="mode"></button>
      <div class="styles" id="styles">
        <button type="button" class="rond" id="style" aria-expanded="false"></button>
        <div class="choix" id="choix"></div>
      </div>
    </div>
    <h1 id="titre"></h1>
    <div class="accroche">
      <button type="button" class="ecouter" id="ecouter" aria-pressed="false" hidden>
        <span class="disque" aria-hidden="true"><svg class="lire" viewBox="0 0 16 16">
          <path d="M4.5 2.6v10.8L13.4 8z"/></svg><span class="egaliseur"><i></i><i></i><i></i>
        </span></span>
        <span class="libelle">Écouter le chant</span>
      </button>
    </div>
  </div>
  <div class="perchoir" aria-hidden="true" hidden><canvas id="grenouille"></canvas></div>
  <div class="spectro">
    <img alt="">
    <span class="bande-f" aria-hidden="true"></span>
    <span class="tete-lecture" aria-hidden="true"></span>
    <span class="axe" id="axe-haut" style="top: 6px" aria-hidden="true"></span>
    <span class="axe" id="axe-bas" style="bottom: 6px" aria-hidden="true"></span>
  </div>
  <div class="legende"></div>
  <div class="refs" id="refs" hidden></div>
</header>
<script>
const $ = s => document.querySelector(s);
const bande = $(".bande");

// --- Échanges avec Streamlit : la hauteur du cadre suit celle du bandeau ------------------
function send(type, data) {
  window.parent.postMessage(Object.assign({isStreamlitMessage: true, type}, data), "*");
}
let hauteur = 0;
function setHeight(force) {
  const h = Math.ceil(bande.getBoundingClientRect().height);
  if (force || h !== hauteur) { hauteur = h; send("streamlit:setFrameHeight", {height: h}); }
}
new ResizeObserver(() => setHeight()).observe(bande);
$(".spectro img").addEventListener("error", () => {
  $(".spectro").hidden = true; $(".legende").hidden = true; $("#ecouter").hidden = true;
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
// Textes, image, son et grenouille : ceux que le poste passe (l'en-tête du projet), posés à la
// première réception et quand ils changent.
let entete = "";
function poser(a) {
  const sig = JSON.stringify(a || {});
  if (!a || sig === entete) return;
  entete = sig;
  const h1 = $("#titre");
  h1.textContent = a.title + (/['’]$/.test(a.title) || !a.title ? "" : " ");
  const i = document.createElement("i"); i.textContent = a.species; h1.appendChild(i);
  const img = $(".spectro img");
  $(".spectro").hidden = !a.image; $(".legende").hidden = !a.image;
  if (a.image) { img.src = a.image; img.alt = a.alt || ""; }
  $(".legende").textContent = a.legend || "";
  $("#axe-haut").textContent = `${a.top_khz} kHz`.replace(".", ",");
  $("#axe-bas").textContent = `${a.bottom_khz} kHz`.replace(".", ",");
  $(".bande-f").style.top = `${a.band_top}%`; $(".bande-f").style.height = `${a.band_height}%`;
  document.documentElement.style.setProperty("--cycle", `${a.cycle_ms / 1000}s`);
  ecouteur.charger(a.image ? a.sound : null, a.cycle_ms);
  if (a.sprite) montrerGrenouille(); else $(".perchoir").hidden = true;
  references(a.references || []);
}
// Références supplémentaires (multi-espèces) : une vignette chacune, avec son écoute.
const ecouteurs = [];
function references(refs) {
  const box = $("#refs");
  ecouteurs.splice(0).forEach(e => e.charger(null));
  box.replaceChildren();
  box.hidden = !refs.length;
  refs.forEach(r => {
    const fig = document.createElement("figure");
    fig.className = "ref";
    fig.innerHTML = `<figcaption><button type="button" class="ref-ecouter" aria-pressed="false"
      hidden><span class="libelle">Écouter le chant</span></button><i></i>
      <span class="ref-leg"></span></figcaption><div class="spectro"><img alt="">
      <span class="bande-f" aria-hidden="true"></span>
      <span class="tete-lecture" aria-hidden="true"></span>
      <span class="axe" style="top: 4px" aria-hidden="true"></span>
      <span class="axe" style="bottom: 4px" aria-hidden="true"></span></div>`;
    fig.querySelector("i").textContent = r.species;
    fig.querySelector(".ref-leg").textContent = r.legend || "";
    const spectro = fig.querySelector(".spectro"), img = spectro.querySelector("img");
    img.src = r.image; img.alt = r.alt || `Spectrogramme de référence : ${r.species}`;
    const [haut, bas] = spectro.querySelectorAll(".axe"), bande = spectro.querySelector(".bande-f");
    if (r.top_khz != null) {
      haut.textContent = `${r.top_khz} kHz`.replace(".", ",");
      bas.textContent = `${r.bottom_khz} kHz`.replace(".", ",");
    } else { haut.hidden = true; bas.hidden = true; }
    if (r.band_top != null) {
      bande.style.top = `${r.band_top}%`; bande.style.height = `${r.band_height}%`;
    } else bande.hidden = true;
    spectro.style.setProperty("--cycle", `${(r.cycle_ms || 18000) / 1000}s`);
    box.appendChild(fig);
    const e = ecoute(fig.querySelector(".ref-ecouter"), spectro);
    e.charger(r.sound || null, r.cycle_ms);
    ecouteurs.push(e);
  });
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
  outils(l, mode);
}
// Boutons de l'en-tête. Un clic envoie son choix au poste (valeur du composant, avec un jeton
// pour qu'un même choix refait plus tard compte de nouveau) : il l'écrit dans les préférences
// et réaffiche la page.
function choisir(choix) {
  send("streamlit:setComponentValue", {dataType: "json",
    value: Object.assign({jeton: Date.now() + "-" + Math.random()}, choix)});
}
let outilsSig = "";
function outils(l, mode) {
  const sig = JSON.stringify([mode, l.style, l.styles]);
  if (sig === outilsSig) return;
  outilsSig = sig;
  const bMode = $("#mode"), jour = mode === "light";
  bMode.textContent = jour ? "☀️" : "🌙";
  const nom = jour ? "jour" : "nuit";
  bMode.title = `mode : ${nom}`; bMode.setAttribute("aria-label", `mode : ${nom}`);
  bMode.onclick = () => choisir({theme: jour ? "dark" : "light"});
  const styles = l.styles || [], actif = styles.find(x => x.id === l.style) || styles[0];
  const zone = $("#styles"), bStyle = $("#style"), choix = $("#choix");
  zone.classList.remove("ouvert"); bStyle.setAttribute("aria-expanded", "false");
  if (!actif) { zone.hidden = true; return; }
  zone.hidden = false;
  bStyle.textContent = actif.icon;
  bStyle.title = `style : ${actif.name.toLowerCase()}`;
  bStyle.setAttribute("aria-label", bStyle.title);
  bStyle.onclick = () => {
    const ouvert = zone.classList.toggle("ouvert");
    bStyle.setAttribute("aria-expanded", String(ouvert));
  };
  choix.replaceChildren(...styles.filter(x => x.id !== actif.id).map(x => {
    const b = document.createElement("button");
    b.type = "button"; b.className = "rond"; b.textContent = x.icon;
    b.title = `style : ${x.name.toLowerCase()}`; b.setAttribute("aria-label", b.title);
    b.onclick = () => { zone.classList.remove("ouvert"); choisir({style: x.id}); };
    return b;
  }));
}
window.addEventListener("message", e => {
  if (e.data && e.data.type === "streamlit:render") {
    const a = e.data.args || {};
    theme(e.data.theme); look(a.look); poser(a.header); setHeight(true);
  }
});
send("streamlit:componentReady", {apiVersion: 1});

// --- Le chant à l'écoute -------------------------------------------------------------------
// Le code du tableau de bord : chant.mp3 (spectrogramme.py), les 18 s du spectrogramme ; le
// bouton n'apparaît que si le fichier est là. Le son part de l'endroit où passe la tête de
// lecture et tourne en boucle avec elle ; pendant l'écoute, c'est l'horloge du son qui la place
// (Web Audio : boucle sans blanc, position exacte, même sans requêtes partielles du serveur de
// Streamlit). « Couper le son » rend la main au balayage, là où il en est.
function ecoute(bouton, spectro) {
  const tete = spectro.querySelector(".tete-lecture");
  let CYCLE = 18000;  // ms, durée du balayage (celle du chant)
  let octets = null, ctx = null, tampon = null, source = null, gain = null, t0 = 0, depart = 0;
  let occupe = false, voulu = null;
  function charger(src, cycle) {  // un autre chant : on coupe l'ancien, on lit le nouveau
    if (src === voulu) return;
    voulu = src; CYCLE = cycle || CYCLE;
    if (source) couper();
    octets = null; tampon = null; bouton.hidden = true;
    if (!src) return;
    fetch(src).then(r => (r.ok ? r.arrayBuffer() : null)).then(b => {
      if (b && voulu === src && window.AudioContext && !spectro.hidden) {
        octets = b; bouton.hidden = false;
      }
    }).catch(() => {});
  }
  // le balayage de la feuille de style (absent si l'on a demandé moins d'animations)
  const balayage = () => tete.getAnimations().find(a => a.animationName === "balayage");
  const placer = f => {  // f : fraction de l'extrait
    const a = balayage();
    if (a) a.currentTime = f * CYCLE; else tete.style.left = `${f * 100}%`;
  };
  const etat = joue => {
    bouton.setAttribute("aria-pressed", String(joue));
    bouton.querySelector(".libelle").textContent = joue ? "Couper le son" : "Écouter le chant";
    spectro.classList.toggle("joue", joue);
  };
  function suivre() {
    if (!source) return;
    const d = tampon.duration;
    const s = depart + Math.max(0, ctx.currentTime - t0 - (ctx.outputLatency || 0));
    placer((s % d) / d);
    requestAnimationFrame(suivre);
  }
  async function lancer() {
    if (!ctx) ctx = new AudioContext();
    if (!tampon) tampon = await ctx.decodeAudioData(octets.slice(0));
    await ctx.resume();
    const a = balayage();
    depart = a ? (((a.currentTime || 0) % CYCLE) / CYCLE) * tampon.duration : 0;
    if (a) a.pause();
    gain = ctx.createGain(); gain.connect(ctx.destination);
    source = ctx.createBufferSource();
    source.buffer = tampon; source.loop = true; source.connect(gain);
    t0 = ctx.currentTime;
    // fondu de 40 ms à l'entrée, et à la sortie dans couper() : sans claquement
    gain.gain.setValueAtTime(0, t0); gain.gain.linearRampToValueAtTime(1, t0 + 0.04);
    source.start(t0, depart);
    etat(true); requestAnimationFrame(suivre);
  }
  function couper() {
    const s = source, g = gain, t = ctx.currentTime;
    source = null;
    g.gain.setValueAtTime(g.gain.value, t); g.gain.linearRampToValueAtTime(0, t + 0.04);
    s.stop(t + 0.05);
    const a = balayage();
    if (a) a.play();
    etat(false);
  }
  bouton.addEventListener("click", async () => {
    if (occupe) return;
    if (source) { couper(); return; }
    occupe = true;
    try { await lancer(); } catch { bouton.hidden = true; } finally { occupe = false; }
  });
  return {charger};
}
const ecouteur = ecoute($("#ecouter"), $(".spectro"));

// --- A. blanci en 8-bit -------------------------------------------------------------------
// Le code du tableau de bord : sprite de grenouille.py (images codées par plages : « O12 » =
// douze pixels de la couleur O), dans une toile de 32 pixels de plus en largeur et 8 en
// hauteur, sur une mosaïque de tuiles ambrées de 2 × 2 qui scintillent. Elle respire (flanc),
// sa gorge palpite, elle cligne, et de temps en temps elle baisse ou relève un peu la tête.
let grenouilleLancee = false;
function montrerGrenouille() {
  $(".perchoir").hidden = false;
  if (grenouilleLancee) return;
  grenouilleLancee = true;
  fetch("grenouille.json").then(r => (r.ok ? r.json() : null)).then(G => {
    if (G) grenouille(G); else $(".perchoir").hidden = true;
  }).catch(() => { $(".perchoir").hidden = true; });
}

function grenouille(G) {
  const toile = $("#grenouille"), ctx = toile.getContext("2d");
  const IMG = Object.fromEntries(Object.entries(G.images).map(([k, rangs]) =>
    [k, rangs.map(r => [...r.matchAll(/(\D)(\d+)/g)].map(m => [m[1], +m[2]]))]));
  const DX = 24, DY = 8, TUILE = 2, COL = G.largeur + 32, LIG = G.hauteur + DY;
  const NC = COL / TUILE, NL = LIG / TUILE;
  const CX = (DX + G.largeur * 0.54) / TUILE, CY = (DY + G.hauteur / 2) / TUILE;
  const RX = G.largeur * 0.625 / TUILE, RY = G.hauteur * 0.525 / TUILE;
  const calme = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const phases = Array.from({length: NC * NL},
                            () => [Math.random() * 6.28, 0.6 + Math.random() * 1.6]);
  let p = 1;
  const dimension = () => {
    // 2 px d'écran par pixel du sprite (le bandeau du poste est plus bas que celui du tableau
    // de bord), arrondi aux pixels de l'appareil pour garder des pixels nets
    const dpr = devicePixelRatio || 1;
    p = Math.max(1, Math.floor(2 * dpr));
    toile.width = COL * p; toile.height = LIG * p;
    toile.style.width = (COL * p / dpr) + "px"; toile.style.height = (LIG * p / dpr) + "px";
    // place qu'elle prend au bord droit, jusqu'au bord gauche du sprite : le sous-titre et le
    // bouton d'écoute restent à sa gauche
    bande.style.setProperty("--perchoir", ((COL - DX) * p / dpr) + "px");
    bande.style.setProperty("--grenouille-h", (LIG * p / dpr) + "px");
  };
  let cligne = -9, prochainCligne = 2.5, tete = 1, prochaineTete = 4 + Math.random() * 3;
  function dessiner(t) {
    ctx.clearRect(0, 0, toile.width, toile.height);
    const q = p * TUILE, jeu = Math.max(1, Math.round(q / 7));
    for (let y = 0; y < NL; y++) for (let x = 0; x < NC; x++) {
      const d = Math.hypot((x - CX) / RX, (y - CY) / RY);
      if (d >= 1) continue;
      const [ph, v] = phases[y * NC + x];
      const a = (1 - d) * (1 - d) * (calme ? 0.16 : 0.1 + 0.1 * Math.sin(t * v + ph));
      if (a < 0.015) continue;
      ctx.fillStyle = `rgba(245, 165, 58, ${a.toFixed(3)})`;
      ctx.fillRect(x * q + jeu, y * q + jeu, q - jeu, q - jeu);
    }
    const souffle = !calme && t % 3.2 < 1.3 ? 1 : 0;
    const gorge = !calme && t % 7 < 2.4 && t % 0.6 < 0.3 ? 1 : 0;
    if (!calme && t > prochainCligne) {
      cligne = t;
      prochainCligne = t + 3 + Math.random() * 4.5 + (Math.random() < 0.25 ? -2.8 : 0);
    }
    const yeux = !calme && t - cligne < 0.13 ? 1 : 0;
    // tête : la plupart du temps droite, parfois un peu baissée ou relevée, quelques secondes
    if (!calme && t > prochaineTete) {
      tete = tete !== 1 ? 1 : Math.random() < 0.5 ? 0 : 2;
      prochaineTete = t + (tete === 1 ? 4 + Math.random() * 5 : 1.6 + Math.random() * 2.4);
    }
    const img = IMG[`${gorge}${souffle}${yeux}${tete}`] || IMG["0001"];
    for (let y = 0; y < img.length; y++) {
      let x = 0;
      for (const [c, n] of img[y]) {
        if (c !== ".") {
          ctx.fillStyle = G.palette[c]; ctx.fillRect((x + DX) * p, (y + DY) * p, n * p, p);
        }
        x += n;
      }
    }
  }
  dimension();
  addEventListener("resize", () => { dimension(); dessiner(performance.now() / 1000); });
  if (calme) dessiner(0);
  else {
    let dernier = -1;
    const boucle = ms => {
      const t = ms / 1000;
      if (t - dernier >= 1 / 12) { dernier = t; dessiner(t); }  // 12 images par seconde
      requestAnimationFrame(boucle);
    };
    requestAnimationFrame(boucle);
  }
}
</script></body></html>
"""


def _prepare() -> Path:
    """Page du composant (réécrite si elle a changé) et fichiers du tableau de bord (recopiés
    quand ils sont plus récents que la copie)."""
    BANDEAU_DIR.mkdir(parents=True, exist_ok=True)
    index = BANDEAU_DIR / "index.html"
    page = INDEX.replace("__FONTS__", FONTS)
    if not index.exists() or index.read_text(encoding="utf-8") != page:
        index.write_text(page, encoding="utf-8")
    for name in FILES:
        source, copy = SOURCES / name, BANDEAU_DIR / name
        if source.is_file() and (
            not copy.is_file()
            or copy.stat().st_size != source.stat().st_size
            or copy.stat().st_mtime < source.stat().st_mtime
        ):
            shutil.copyfile(source, copy)
    return BANDEAU_DIR


def detector_header() -> dict:
    """En-tête de départ d'un détecteur, tiré de ses cibles : titre = son nom,
    espèce = sa première cible (`espece` de `cibles.yaml`), `taxa` = toutes ses cibles (elles
    entrent dans les taxons du projet, `header_taxa`), sous-titre qui les nomme ; ni chant, ni
    spectrogramme, ni grenouille (le sprite et le chant de Molokoi sont ceux d'A. blanci).
    `band_khz` : la bande la plus large des blocs `signal` des cibles qui en donnent une (pour
    pré-remplir « Modifier le projet »), None sinon."""
    from kit.inputs.labels import TARGET_SIGNALS, TARGETS

    species = [str(t["espece"]) for t in TARGETS]
    bands = [TARGET_SIGNALS.get(t["code"], {}).get("band_hz") for t in TARGETS]
    bands = [sorted(float(f) for f in b) for b in bands if b]
    band = [min(b[0] for b in bands) / 1000, max(b[1] for b in bands) / 1000] if bands else None
    plural = "Cibles" if len(species) > 1 else "Cible"
    return {
        "title": f"{detecteurs.detector_name()} ·",
        "species": species[0],
        "taxa": species,
        "subtitle": f"{plural} : " + ", ".join(t["nom_court"] for t in TARGETS),
        "image": None,
        "sound": None,
        "alt": "",
        "legend": "",
        "top_khz": None,
        "bottom_khz": None,
        "band_top": 0,
        "band_height": 0,
        "cycle_ms": 1000,
        "sprite": False,
        "band_khz": band,
    }


def start_header() -> dict:
    """En-tête quand le projet n'en a pas : celui tiré des cibles du détecteur
    (`detector_header`), pour tous les détecteurs."""
    return detector_header()



def header_taxa(folder: Path | None = None) -> list[str]:
    """Taxons du projet, sans doublon : l'espèce de son en-tête (`start_header` s'il n'en a
    pas), les cibles qu'il nomme (`taxa`, en-tête tiré des cibles) et ses références."""
    found = read_header(folder) or start_header()
    names = [found["species"], *(found.get("taxa") or [])]
    names += [r["species"] for r in read_references(folder)]
    return list(dict.fromkeys(str(n) for n in names if n))


def read_header(folder: Path | None = None) -> dict | None:
    """En-tête du projet (`save_header`), ou None : celui d'origine."""
    folder = folder or HEADER_DIR
    try:
        data = json.loads((folder / "entete.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) and data.get("species") else None


def header(folder: Path | None = None) -> dict:
    """Arguments du bandeau : l'en-tête du projet s'il y en a un, sinon celui de départ du
    détecteur (`start_header`)."""
    return read_header(folder) or start_header()


def _khz(f: float) -> str:
    return f"{f:.1f}".rstrip("0").rstrip(".").replace(".", ",")


def too_narrow(lo_khz: float, hi_khz: float) -> bool:
    """Bande d'écoute trop étroite pour être voulue (bornes égales, oubliées) : moins de
    0,05 kHz de large, seuil relatif sous 0,5 kHz (un dixième de la borne haute ; F67 de l'audit
    de portabilité : un chant de rorqual à 15–25 Hz était refusé). Inchangé au-dessus."""
    return hi_khz - lo_khz < min(0.05, 0.1 * hi_khz) or hi_khz <= lo_khz


def save_header(
    title: str,
    species: str,
    subtitle: str,
    band_khz: tuple[float, float],
    audio: bytes | None = None,
    legend: str = "",
    folder: Path | None = None,
) -> dict:
    """Écrit l'en-tête du projet : `audio` (un fichier WAV, MP3, FLAC ou OGG entier, ou None
    pour garder le chant déjà enregistré) est ramené à ses `MAX_SONG_S` premières secondes, en
    mono ; son spectrogramme est cadré sur la bande d'écoute `band_khz` (en pointillés, avec
    autant de marge au-dessus et au-dessous que sa largeur). Renvoie les arguments du bandeau."""
    import numpy as np
    import soundfile as sf

    folder = folder or HEADER_DIR
    lo, hi = sorted(float(f) for f in band_khz)
    if not species.strip():
        raise ValueError("nom d'espèce vide")
    if too_narrow(lo, hi):
        raise ValueError("bande d'écoute trop étroite : donner ses deux bornes en kHz")
    folder.mkdir(parents=True, exist_ok=True)
    song = folder / "chant.wav"
    if audio is not None:
        try:
            x, sr = sf.read(io.BytesIO(audio), dtype="float32", always_2d=True)
        except Exception as exc:  # format inconnu, fichier abîmé
            raise ValueError(f"fichier audio illisible ({exc})") from exc
        x = x[: int(MAX_SONG_S * sr)].mean(axis=1)
        x = x / max(float(np.max(np.abs(x))), 1e-9) * 0.9
        sf.write(song, x, sr, subtype="PCM_16")
    if not song.is_file():
        raise ValueError("choisir un enregistrement du chant (WAV, MP3, FLAC ou OGG)")
    x, sr = sf.read(song, dtype="float32")
    nyquist = sr / 2000
    if lo >= nyquist:
        raise ValueError(f"bande au-dessus de ce que l'enregistrement contient ({nyquist:g} kHz)")
    hi = min(hi, nyquist)
    width = hi - lo
    f0, f1 = max(0.0, lo - width), min(nyquist, hi + width)
    _spectrogram_png(x, sr, f0 * 1000, f1 * 1000, folder / "spectrogramme.png")
    duration = len(x) / sr
    data = {
        "title": title.strip(),
        "species": species.strip(),
        "subtitle": subtitle.strip(),
        "image": "spectrogramme.png",
        "sound": "chant.wav",
        "alt": f"Spectrogramme de {duration:.0f} s d'un chant de {species.strip()}, de "
        f"{_khz(f0)} à {_khz(f1)} kHz",
        "legend": (legend.strip() + " · " if legend.strip() else "")
        + f"{species.strip()}, {duration:.0f} s · bande {_khz(lo)}–{_khz(hi)} kHz en pointillés",
        "top_khz": round(f1, 2),
        "bottom_khz": round(f0, 2),
        "band_top": round((f1 - hi) / (f1 - f0) * 100, 2),
        "band_height": round((hi - lo) / (f1 - f0) * 100, 2),
        "cycle_ms": max(1000, round(duration * 1000)),
        "sprite": False,
        "band_khz": [lo, hi],
        "legend_text": legend.strip(),  # la légende telle que tapée, pour la modifier
    }
    taxa = (read_header(folder) or {}).get("taxa")
    if taxa:  # cibles d'un en-tête tiré du détecteur : gardées quand on lui donne un chant
        data["taxa"] = taxa
    (folder / "entete.json").write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return data


def read_references(folder: Path | None = None) -> list[dict]:
    """Références supplémentaires de l'en-tête (`add_reference`), dans l'ordre d'ajout."""
    try:
        data = json.loads(((folder or HEADER_DIR) / REFERENCES_FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    return (
        [r for r in data if isinstance(r, dict) and r.get("species")]
        if isinstance(data, list)
        else []
    )


def _write_references(refs: list[dict], folder: Path) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    (folder / REFERENCES_FILE).write_text(
        json.dumps(refs, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


def add_reference(
    species: str,
    band_khz: tuple[float, float] | None = None,
    audio: bytes | None = None,
    image: bytes | None = None,
    image_suffix: str = ".png",
    legend: str = "",
    folder: Path | None = None,
) -> dict:
    """Ajoute une référence (annotation multi-espèces) : `species`, et un chant (`audio`, ses
    `MAX_SONG_S` premières secondes en mono, comme `save_header`) ou un spectrogramme (`image`,
    PNG ou JPEG, montré tel quel), ou les deux. Sans image, le spectrogramme est calculé sur le
    chant et cadré sur `band_khz` (exigée alors, en pointillés). Renvoie la référence."""
    import numpy as np
    import soundfile as sf

    folder = folder or HEADER_DIR
    species = species.strip()
    if not species:
        raise ValueError("nom d'espèce vide")
    if audio is None and image is None:
        raise ValueError("donner le chant de référence, son spectrogramme, ou les deux")
    refs = read_references(folder)
    if len(refs) >= MAX_REFERENCES:
        raise ValueError(f"{MAX_REFERENCES} références au plus : en retirer une d'abord")
    key = hashlib.sha1((audio or b"") + (image or b"") + species.encode()).hexdigest()[:12]
    if any(r.get("id") == key for r in refs):
        raise ValueError(f"cette référence de {species} est déjà dans l'en-tête")
    folder.mkdir(parents=True, exist_ok=True)
    ref: dict = {"id": key, "species": species, "legend": legend.strip(), "sound": None}
    x = sr = None
    if audio is not None:
        try:
            x, sr = sf.read(io.BytesIO(audio), dtype="float32", always_2d=True)
        except Exception as exc:  # format inconnu, fichier abîmé
            raise ValueError(f"fichier audio illisible ({exc})") from exc
        x = x[: int(MAX_SONG_S * sr)].mean(axis=1)
        x = x / max(float(np.max(np.abs(x))), 1e-9) * 0.9
        ref["sound"] = f"reference_{key}.wav"
        ref["cycle_ms"] = max(1000, round(len(x) / sr * 1000))
    if image is not None:
        suffix = (
            image_suffix.lower() if image_suffix.lower() in (".png", ".jpg", ".jpeg") else ".png"
        )
        ref["image"] = f"reference_{key}{suffix}"
        ref.update(top_khz=None, bottom_khz=None, band_top=None, band_height=None)
        ref["band_khz"] = None
        (folder / ref["image"]).write_bytes(image)
    else:
        if band_khz is None or None in band_khz:
            raise ValueError("bande d'écoute du chant de référence : de … à … kHz")
        lo, hi = sorted(float(f) for f in band_khz)
        nyquist = sr / 2000
        if too_narrow(lo, hi):
            raise ValueError("bande trop étroite : donner ses deux bornes en kHz")
        if lo >= nyquist:
            raise ValueError(
                f"bande au-dessus de ce que l'enregistrement contient ({nyquist:g} kHz)"
            )
        hi = min(hi, nyquist)
        f0, f1 = max(0.0, lo - (hi - lo)), min(nyquist, hi + (hi - lo))
        ref["image"] = f"reference_{key}.png"
        _spectrogram_png(x, sr, f0 * 1000, f1 * 1000, folder / ref["image"])
        ref.update(
            top_khz=round(f1, 2),
            bottom_khz=round(f0, 2),
            band_top=round((f1 - hi) / (f1 - f0) * 100, 2),
            band_height=round((hi - lo) / (f1 - f0) * 100, 2),
            band_khz=[lo, hi],
        )
    if x is not None:
        sf.write(folder / ref["sound"], x, sr, subtype="PCM_16")
    duration = f", {ref['cycle_ms'] / 1000:.0f} s" if ref.get("cycle_ms") else ""
    band = ref.get("band_khz")
    ref["alt"] = f"Spectrogramme de référence de {species}{duration}" + (
        f", bande {_khz(band[0])}–{_khz(band[1])} kHz" if band else ""
    )
    _write_references([*refs, ref], folder)
    return ref


def remove_reference(ref_id: str, folder: Path | None = None) -> None:
    """Retire une référence de l'en-tête, et ses fichiers."""
    folder = folder or HEADER_DIR
    refs = read_references(folder)
    for r in refs:
        if r.get("id") == ref_id:
            for key in ("image", "sound"):
                if r.get(key):
                    (folder / str(r[key])).unlink(missing_ok=True)
    _write_references([r for r in refs if r.get("id") != ref_id], folder)


def reset_header(folder: Path | None = None) -> None:
    """Revient à l'en-tête d'origine (le chant enregistré est gardé pour plus tard)."""
    (folder or HEADER_DIR).joinpath("entete.json").unlink(missing_ok=True)


def _spectrogram_png(x, sr: int, f0: float, f1: float, out: Path) -> None:
    """Spectrogramme en magma de [f0, f1] Hz, 60 dB sous le centile 99,5, au plus 1500
    colonnes."""
    import numpy as np
    from matplotlib import colormaps
    from matplotlib.image import imsave

    n = 2048 if sr > 30000 else 1024
    if len(x) < n:
        x = np.pad(x, (0, n - len(x)))
    hop = max(n // 4, (len(x) - n) // 1500 + 1)
    frames = np.lib.stride_tricks.sliding_window_view(x, n)[::hop] * np.hanning(n)
    power = np.abs(np.fft.rfft(frames, axis=1)) ** 2
    freqs = np.fft.rfftfreq(n, 1 / sr)
    keep = (freqs >= f0) & (freqs <= f1)
    db = 10 * np.log10(power[:, keep].T + 1e-12)
    top = np.percentile(db, 99.5)
    level = np.clip((db - (top - 60)) / 60, 0, 1)
    imsave(out, level[::-1], cmap=colormaps["magma"], vmin=0, vmax=1)


def _publish(source: Path) -> str:
    """Copie `source` à côté de la page sous un nom tiré de son contenu (le navigateur ne garde
    pas l'ancienne image en cache) ; renvoie ce nom."""
    data = source.read_bytes()
    target = f"projet_{hashlib.sha1(data).hexdigest()[:12]}{source.suffix}"
    if not (BANDEAU_DIR / target).is_file():
        BANDEAU_DIR.mkdir(parents=True, exist_ok=True)
        (BANDEAU_DIR / target).write_bytes(data)
    return target


_component = None


def bandeau() -> dict | None:
    """Affiche le bandeau en haut de la page ; renvoie le dernier choix fait sur ses boutons ronds
    (`{"theme": …}` ou `{"style": …}`, avec un `jeton` propre à chaque clic), ou None."""
    global _component
    if _component is None:
        import streamlit.components.v1 as components

        _component = components.declare_component("blanci_bandeau", path=str(_prepare()))
    args = header()
    if not args.get("sprite"):  # en-tête du projet : ses fichiers, à côté de la page
        for key in ("image", "sound"):
            path = HEADER_DIR / str(args.get(key) or "")
            args[key] = _publish(path) if args.get(key) and path.is_file() else None
    refs = []
    for ref in read_references():
        ref = dict(ref)
        for key in ("image", "sound"):
            path = HEADER_DIR / str(ref.get(key) or "")
            ref[key] = _publish(path) if ref.get(key) and path.is_file() else None
        if ref["image"]:
            refs.append(ref)
    args["references"] = refs
    return _component(header=args, look=look(), key="bandeau", default=None)
