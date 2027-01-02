"""Le lecteur de l'écoute : le spectrogramme, une ligne qui avance avec le son, et la zone « À quel
moment ? ». Un composant de Streamlit, car `st.audio` et `st.image` ne disent rien à Python. Rien
n'est chargé d'ailleurs : le son et l'image viennent du serveur local.
"""

from __future__ import annotations

import base64
from collections.abc import Iterable

import streamlit as st

from kit.naturaliste import style, textes
from kit.naturaliste.ecoute import Son

JOUES = "nat_joues"  # les sons lancés pendant cette séance
ENTIERS = "nat_joues_entiers"  # ceux dont tout a été joué

HTML = """
<div class="cadre">
  <div class="kilohertz"></div>
  <div class="image" role="group" aria-label="Spectrogramme du passage">
    <img alt="Spectrogramme"><div class="reperes"></div>
    <div class="zone" hidden>
      <i class="debut" tabindex="0" role="slider" aria-label="Début du moment"></i>
      <i class="fin" tabindex="0" role="slider" aria-label="Fin du moment"></i></div>
    <div class="tete"></div></div>
  <div class="noms"></div><div class="secondes"></div>
</div>
<div class="barre">
  <button type="button" aria-label="Écouter"></button><span class="temps"></span>
  <span class="aide"></span>
</div>
<audio preload="auto"></audio>
"""

CSS = f"""
:host {{display:block}}
* {{box-sizing:border-box}}
.cadre {{display:grid;grid-template-columns:52px 1fr;font:13px {style.POLICE};
  color:{style.TEXTE_SECOND};user-select:none}}
.cadre.plusieurs {{grid-template-columns:52px 1fr 164px}}
.kilohertz, .noms {{position:relative}}
.kilohertz span {{position:absolute;right:12px;transform:translateY(-50%);white-space:nowrap}}
.cadre i {{position:absolute;width:4px;background:{style.PRESENCE}}}
.cadre:not(.plusieurs) .noms {{display:none}}
.image {{position:relative;height:clamp(160px,calc(100vh - var(--nat-autour,416px)),420px);
  cursor:pointer;touch-action:none;
  outline:1px solid {style.FILET}}}
.image img {{width:100%;height:100%;display:block;pointer-events:none}}
.image:focus-visible {{outline:2px solid {style.ACCENT};outline-offset:2px}}
.image.demande {{cursor:crosshair;outline:2px solid {style.ACCENT}}}
.tete {{position:absolute;top:0;bottom:0;width:2px;margin-left:-1px;background:{style.TEXTE};
  pointer-events:none}}
.zone {{position:absolute;top:0;bottom:0;background:rgba(20,83,45,.14);pointer-events:none}}
.zone i {{top:0;bottom:0;width:16px;cursor:ew-resize;pointer-events:auto;background:none}}
.zone i::after {{content:"";position:absolute;top:0;bottom:0;left:7px;width:2px;
  background:{style.PRESENCE}}}
.zone .debut {{left:-8px}} .zone .fin {{right:-8px}}
.zone i:focus-visible {{outline:2px solid {style.ACCENT};outline-offset:-2px}}
.noms span {{position:absolute;right:0;color:{style.TEXTE};line-height:18px;
  white-space:nowrap;overflow:hidden;text-overflow:ellipsis}}
.reperes span {{position:absolute;top:0;border-top:4px solid {style.PRESENCE}}}
.reperes.signale span {{border-top:4px dashed {style.TEXTE_SECOND}}}
.secondes {{position:relative;height:24px;grid-column:2}}
.secondes span {{position:absolute;top:5px;transform:translateX(-50%)}}
.barre {{display:flex;align-items:center;gap:12px;margin:4px 0 0 52px;
  font:15px {style.POLICE};color:{style.TEXTE_SECOND};font-variant-numeric:tabular-nums}}
button {{width:40px;height:40px;border-radius:50%;border:1px solid {style.FILET};cursor:pointer;
  background:{style.BLANC};display:grid;place-items:center;padding:0}}
button:hover {{border-color:{style.ACCENT}}}
button:focus-visible {{outline:2px solid {style.ACCENT};outline-offset:2px}}
.aide {{margin-left:auto;font-size:13px}}
.barre.attend button {{background:{style.ACCENT};border-color:{style.ACCENT};fill:{style.BLANC}}}
.barre.attend .aide {{margin-left:0;font-size:15px;color:{style.TEXTE}}}
.barre.demande .aide {{margin-left:0;font-size:17px;font-weight:600;color:{style.TEXTE}}}
"""

JS = """
const LIRE = '<svg width="14" height="14" viewBox="0 0 14 14"><path d="M3 1l10 6-10 6z"/></svg>';
const PAUSE = '<svg width="14" height="14" viewBox="0 0 14 14">'
  + '<path d="M2 1h3.5v12H2zM8.5 1H12v12H8.5z"/></svg>';
const heure = s => {
  s = Math.max(0, Math.floor(s + 1e-6));
  return String(Math.floor(s / 60)).padStart(2, "0") + ":" + String(s % 60).padStart(2, "0");
};
const borner = (x, a, b) => Math.min(b, Math.max(a, x));
const VALIDER = '[class*="st-key-nat_la_"] button:not(:disabled)';
const FEUILLETER = '.st-key-nat_precedent, .st-key-nat_suivant';

export default function ({ data, parentElement, setStateValue }) {
  const q = s => parentElement.querySelector(s);
  const audio = q("audio"), image = q(".image"), zone = q(".zone"), tete = q(".tete");
  const bouton = q("button");
  const moi = parentElement.__lecteur || (parentElement.__lecteur = {});
  const duree = data.fin - data.debut;
  const part = t => 100 * (t - data.debut) / duree + "%";
  const instant = () => data.debut + audio.currentTime / data.ralenti;
  const aller = t => { audio.currentTime = (t - data.debut) * data.ralenti; };
  const lire = () => audio.play().catch(() => {});

  const peindre = () => {
    tete.style.left = part(borner(instant(), data.debut, data.fin));
    q(".temps").textContent = heure(instant()) + " / " + heure(data.fin);
  };
  const montrerZone = () => {
    const visible = !!data.etape && !!moi.zone;
    zone.hidden = !visible;
    if (visible) {
      zone.style.left = part(moi.zone[0]);
      zone.style.width = 100 * (moi.zone[1] - moi.zone[0]) / duree + "%";
      zone.querySelectorAll("i").forEach((bord, k) => {
        bord.setAttribute("aria-valuemin", data.debut);
        bord.setAttribute("aria-valuemax", data.fin);
        bord.setAttribute("aria-valuenow", moi.zone[k].toFixed(1));
        bord.setAttribute("aria-valuetext", moi.zone[k].toFixed(1).replace(".", ",") + " s");
      });
    }
    q(".aide").textContent = data.attend && !moi.lance ? data.lancer : !data.etape
      ? [moi.entier ? "" : data.consigne, data.aide].filter(Boolean).join(" ")
      : moi.zone ? "Déplacez les deux bords si besoin."
      : "Cliquez sur l\\u2019image là où vous l\\u2019entendez, "
        + "ou appuyez sur Entrée à ce moment-là.";
    q(".barre").classList.toggle("attend", !!data.attend && !moi.lance);
    // Sans moment, cliquer l'image est la seule chose à faire : la consigne et l'image le disent.
    q(".barre").classList.toggle("demande", !!data.etape && !moi.zone);
    image.classList.toggle("demande", !!data.etape && !moi.zone);
    // Sans zone, l'image prend la main : Entrée y pose le moment, à l'endroit de lecture.
    if (data.etape && !moi.zone) image.tabIndex = 0; else image.removeAttribute("tabindex");
  };

  // La boucle qui suit le son garde les données d'un affichage précédent : elle passe par ici.
  moi.montrer = montrerZone;

  if (moi.vue !== data.vue) {  // un autre passage, ou la hauteur d'une autre cible
    moi.vue = data.vue;
    q("img").src = data.image;
    const axe = q(".kilohertz"), temps = q(".secondes"), reperes = q(".reperes");
    reperes.classList.toggle("signale", data.signale);
    axe.replaceChildren(); temps.replaceChildren(); reperes.replaceChildren();
    const pas = [0.5, 1, 2, 3, 5, 10, 20, 50].find(p => data.haut / 1000 / p <= 4.5) || 100;
    for (let k = 0; k * pas * 1000 < data.haut * 0.97; k++) {
      const e = document.createElement("span"), f = k * pas;
      e.style.top = borner(100 - 100000 * f / data.haut, 4, 96) + "%";
      e.textContent = String(f).replace(".", ",") + (k ? " kHz" : "");
      axe.append(e);
    }
    // Un seul son : son trait est contre l'image, à gauche. Plusieurs : à droite, avec leur nom, à
    // leur hauteur et hors de l'image, où un son peut se trouver.
    const noms = q(".noms"), hauts = [], plusieurs = data.bandes.length > 1;
    q(".cadre").classList.toggle("plusieurs", plusieurs);
    noms.replaceChildren();
    data.bandes.forEach(([nom, bas, haut], k) => {
      const bande = document.createElement("i");
      const sommet = 100 * (1 - Math.min(1, haut / data.haut));
      bande.style.top = sommet + "%";
      bande.style.bottom = 100 * bas / data.haut + "%";
      bande.style[plusieurs ? "left" : "right"] = (plusieurs ? 4 + 6 * k : 0) + "px";
      bande.title = "Hauteur habituelle : " + nom;
      (plusieurs ? noms : axe).append(bande);
      if (!plusieurs) return;
      const e = document.createElement("span");
      let ici = Math.min(sommet, 88);
      while (hauts.some(h => Math.abs(h - ici) < 11)) ici += 11;
      hauts.push(ici);
      e.style.top = ici + "%"; e.style.left = 10 + 6 * data.bandes.length + "px";
      e.textContent = e.title = nom;
      noms.append(e);
    });
    const pasT = [1, 2, 5, 10, 15, 30, 60].find(p => duree / p <= 11) || 120;
    for (let t = Math.ceil(data.debut / pasT) * pasT; t <= data.fin; t += pasT) {
      const place = (t - data.debut) / duree;
      if (place < 0.015 || place > 0.985) continue;
      const e = document.createElement("span");
      e.style.left = part(t); e.textContent = heure(t);
      temps.append(e);
    }
    for (const [a, b] of data.reperes) {
      const e = document.createElement("span");
      e.style.left = part(a); e.style.width = 100 * (b - a) / duree + "%";
      reperes.append(e);
    }
  }
  if (moi.cle !== data.cle) {  // un autre son
    moi.cle = data.cle;
    moi.zone = null;
    moi.etape = null;
    moi.joues = new Set(); moi.lu = null; moi.lance = moi.entier = false;
    audio.src = data.audio;
    // Un bouton resté actif répondrait à la barre d'espace sur le passage suivant. « Précédent » et
    // « Suivant » gardent la main : Entrée continue, et Espace joue le son.
    const actif = document.activeElement;
    if (actif?.closest(FEUILLETER)) {
      moi.donne = actif;
      actif.addEventListener("blur", () => { moi.donne = null; }, { once: true });
    } else if (actif?.tagName === "BUTTON") actif.blur();
    if (data.demarrer) lire();
  }
  if (moi.etape !== data.etape) {
    moi.etape = data.etape;
    moi.zone = data.etape ? data.propose : null;
    moi.enZone = false;
    moi.valider = !!data.etape;
  }
  // « C'est là » prend la main quand il devient possible : Entrée valide, comme pour tout bouton.
  // Un raccourci de page prendrait aussi Entrée sur « Revenir ».
  const donnerLaMain = essais => {
    const la = document.querySelector(VALIDER);
    if (!moi.valider || !parentElement.isConnected) return;
    if (!la) return essais && setTimeout(() => donnerLaMain(essais - 1), 60);
    moi.valider = false;
    moi.donne = la;
    la.addEventListener("blur", () => { moi.donne = null; }, { once: true });
    la.focus({ preventScroll: true });
  };
  if (moi.valider && moi.zone) donnerLaMain(30);

  const icone = () => {
    bouton.innerHTML = audio.paused ? LIRE : PAUSE;
    bouton.setAttribute("aria-label", audio.paused ? "Écouter" : "Mettre en pause");
  };
  // Pendant « À quel moment ? », on n'écoute que la zone, pour juger de ses bords.
  const finDeZone = () => {
    if (data.etape && moi.zone && moi.enZone && !audio.paused && instant() >= moi.zone[1])
      audio.pause();
  };
  const lireZone = () => { moi.enZone = true; aller(moi.zone[0]); lire(); };
  // Ce qui a vraiment été joué, par dixièmes de seconde. Sauter à la fin n'est pas tout écouter.
  const noter = () => {
    const t = audio.currentTime, avant = moi.lu, d = audio.duration;
    moi.lu = t;
    if (!data.marque || moi.entier || !(d > 0) || avant == null) return;
    for (let k = Math.floor(avant * 10); k < t * 10; k++) moi.joues.add(k);
    if (moi.joues.size < 10 * (d - Math.max(0.5, 0.02 * d))) return;
    moi.entier = true;
    moi.montrer();
    setStateValue("entier", data.marque);
  };
  audio.onseeking = () => { moi.lu = null; };
  const suivre = () => {
    noter();
    finDeZone();
    peindre();
    if (!audio.paused && parentElement.isConnected !== false) requestAnimationFrame(suivre);
  };
  audio.onplay = () => {
    document.dispatchEvent(new CustomEvent("nat-joue", { detail: audio }));
    if (data.marque && moi.marque !== data.marque)
      setStateValue("joue", moi.marque = data.marque);
    moi.lance = true;
    icone(); montrerZone(); suivre();
  };
  audio.onpause = audio.onended = () => { noter(); icone(); peindre(); };
  audio.onseeked = peindre;
  audio.ontimeupdate = () => { noter(); finDeZone(); };  // onglet caché : plus aucun dessin
  const basculer = () => {
    if (!audio.paused) return audio.pause();
    if (data.etape && moi.zone) return lireZone();
    if (audio.ended) audio.currentTime = 0;
    lire();
  };
  bouton.onclick = basculer;

  const sous = e => {
    const r = image.getBoundingClientRect();
    return data.debut + duree * borner((e.clientX - r.left) / r.width, 0, 1);
  };
  const envoyer = () => setStateValue("moment",
    [data.etape, ...moi.zone.map(x => Math.round(x * 100) / 100)]);
  zone.querySelectorAll("i").forEach((bord, k) => {
    bord.onkeydown = e => {
      const sens = { ArrowLeft: -1, ArrowDown: -1, ArrowRight: 1, ArrowUp: 1 }[e.key];
      if (!sens || !moi.zone) return;
      e.preventDefault();
      const mini = Math.min(0.2, duree), t = moi.zone[k] + sens * (e.shiftKey ? 1 : 0.1);
      moi.zone = k ? [moi.zone[0], borner(t, moi.zone[0] + mini, data.fin)]
        : [borner(t, data.debut, moi.zone[1] - mini), moi.zone[1]];
      moi.bouge = true;
      montrerZone();
    };
    bord.onkeyup = () => {
      if (!moi.bouge) return;
      moi.bouge = false;
      envoyer();
    };
  });
  const poser = t => {
    const large = Math.min(duree, moi.zone ? moi.zone[1] - moi.zone[0] : data.largeur);
    const a = borner(t - large / 2, data.debut, data.fin - large);
    moi.zone = [a, a + large];
    montrerZone();
    envoyer();
    lireZone();
  };
  image.onkeydown = e => {
    if (e.key !== "Enter" || e.target !== image || !data.etape || moi.zone) return;
    e.preventDefault();
    moi.valider = false;  // la main passe aux bords, que les flèches déplacent
    poser(instant());
    zone.querySelector(".debut").focus();
  };
  image.onpointerdown = e => {
    if (!data.etape) { aller(sous(e)); return lire(); }
    const bord = e.target.closest(".zone i");
    if (bord) {
      moi.tire = bord.className === "debut" ? 0 : 1;
      image.setPointerCapture(e.pointerId);
    } else {
      poser(sous(e));
    }
  };
  image.onpointermove = e => {
    if (moi.tire == null) return;
    const mini = Math.min(0.2, duree);
    moi.zone = moi.tire ? [moi.zone[0], Math.max(sous(e), moi.zone[0] + mini)]
      : [Math.min(sous(e), moi.zone[1] - mini), moi.zone[1]];
    montrerZone();
  };
  image.onpointerup = image.onpointercancel = () => {
    if (moi.tire == null) return;
    moi.tire = null;
    envoyer();
    lireZone();
  };

  if (moi.touche) document.removeEventListener("keydown", moi.touche);
  moi.touche = e => {
    if (e.code !== "Space") return;
    // Une fenêtre ouverte (« Exemple ») a son propre lecteur : celui de la page se tait.
    const boite = document.querySelector('[role="dialog"]');
    if (boite && !boite.contains(parentElement.getRootNode().host || parentElement)) return;
    // Sur « C'est là » qui vient de recevoir la main, Espace écoute encore.
    const donne = moi.donne && e.target === moi.donne;
    if (!donne && (e.repeat || e.target.closest("input,textarea,button,a"))) return;
    if (e.repeat) return e.preventDefault();
    e.preventDefault();
    basculer();
  };
  document.addEventListener("keydown", moi.touche);
  // Un autre son de la page, un exemple par exemple, fait taire celui-ci.
  const ceder = e => { if (e.detail !== audio) audio.pause(); };
  document.addEventListener("nat-joue", ceder);
  icone(); peindre(); montrerZone();
  if (data.etape && !moi.zone && moi.demande !== data.etape) image.focus({ preventScroll: true });
  moi.demande = data.etape;
  return () => { audio.pause(); document.removeEventListener("nat-joue", ceder);
    document.removeEventListener("keydown", moi.touche); };
}
"""


@st.cache_resource(show_spinner=False)
def _composant():
    return st.components.v2.component("nat_lecteur", html=HTML, css=CSS, js=JS)


def _adresse(octets: bytes, genre: str, place: str) -> str:
    """L'adresse locale de ces octets. Le serveur les donne à part : un son de cinq minutes ne passe
    pas dans les données de la page."""
    from streamlit import runtime

    if runtime.exists():
        return runtime.get_instance().media_file_mgr.add(octets, genre, place)
    return f"data:{genre};base64,{base64.b64encode(octets).decode()}"


def joue(marque: str) -> bool:
    """Ce son a-t-il été lancé pendant cette séance ?"""
    return marque in st.session_state.get(JOUES, ())


def tout_joue(marque: str) -> bool:
    """Ce son a-t-il été joué du début à la fin, en une ou plusieurs fois ?"""
    return marque in st.session_state.get(ENTIERS, ())


def afficher(
    son: Son,
    cle: str,
    etape: str | None = None,
    propose: tuple[float, float] | None = None,
    reperes: Iterable[tuple[float, float]] = (),
    signale: bool = False,
    demarrer: bool = True,
    aide: str = "",
    vue: str = "",
    marque: str = "",
    attend: bool = False,
    lancer: str = "",
    consigne: str = "",
) -> tuple[float, float] | None:
    """Montre et joue `son`. `cle` change avec le passage. `etape` : on demande le moment, et ce
    nom change à chaque demande ; rend alors la zone choisie, en secondes de l'enregistrement
    (`propose` tant qu'on n'y a pas touché). `reperes` : en trait vert, là où une oreille a entendu
    la cible ; en tirets gris (`signale`), là où le modèle la signale. `vue` : les cibles dont on
    montre la hauteur ; en changer refait l'image sans relancer le son. `marque` : ce que `joue`
    retient une fois le son lancé, et `tout_joue` une fois tout entendu ; `attend` : le bouton de
    lecture est alors le premier geste, en vert. `lancer` : dit alors à la
    place du reste, jusqu'au premier son ; `consigne` : dite avant `aide`, jusqu'à ce que tout ait
    été joué. Ces deux-là s'effacent dans la page, qui le sait avant le serveur."""
    rendu = _composant()(
        key=f"nat_lecteur_{cle}",
        data={
            "cle": f"{cle}-{son.ralenti}", "vue": f"{cle}-{vue}",
            "audio": _adresse(son.wav, "audio/wav", f"{cle}-son"),
            "image": _adresse(son.image, "image/png", f"{cle}-image-{vue}"),
            "debut": son.debut_s, "fin": son.fin_s, "haut": son.haut_hz,
            "bandes": [[textes.typo(nom), bas, haut] for nom, bas, haut in son.bandes],
            "ralenti": son.ralenti, "etape": etape,
            "propose": list(propose) if propose else None,
            "largeur": min(3.0, (son.fin_s - son.debut_s) / 3),
            "reperes": [list(r) for r in reperes], "signale": signale,
            "demarrer": demarrer, "aide": aide, "marque": marque, "attend": attend,
            "lancer": lancer, "consigne": consigne,
        },
        on_moment_change=lambda: None, on_joue_change=lambda: None, on_entier_change=lambda: None,
    )  # fmt: skip
    for etat, retenus in (("joue", JOUES), ("entier", ENTIERS)):
        if marque and rendu.get(etat) == marque:
            st.session_state.setdefault(retenus, set()).add(marque)
    choisi = rendu.get("moment")
    if etape is None:
        return None
    return (choisi[1], choisi[2]) if choisi and choisi[0] == etape else propose
