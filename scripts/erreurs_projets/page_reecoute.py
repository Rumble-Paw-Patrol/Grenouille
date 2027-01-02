"""Étape 3 : la page locale de réécoute d'un projet, 40 extraits au plus (PROTOCOLE.md).

Écrit rapports/swarm-janvier/erreurs-projets/<Projet>/page/index.html, avec images et sons à côté.
À ouvrir dans Edge, sans serveur. Rien ne vient du réseau et rien n'est versionné. Les sons
d'origine sont seulement lus. L'étiquette ne s'affiche qu'après la réponse, et le code source de la
page ne la montre pas non plus ; les réponses restent dans le navigateur et se téléchargent en un
fichier, lu par bilan_reecoute.py.

    uv run --no-sync python scripts/erreurs_projets/page_reecoute.py --projet Kwata
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import html
import io
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import scores_hors_jeu as S

P = S.P
TOTAL, TEMOINS, DOUTEUSES, PAR_POINT = 40, 16, 14, 3
DUREE_MAX = 60.0
HAUT_HZ = {"Gunshot": 8000, "Rain": 24000, "Kwata": 10000}
TITRES = {"Gunshot": "Coups de feu", "Rain": "Pluie", "Kwata": "Singes-araignées"}
QUESTIONS = {
    "Gunshot": "Y a-t-il un coup de feu dans cet extrait ?",
    "Rain": "Pleut-il dans cet extrait ?",
    "Kwata": "Entend-on un singe-araignée (genre Ateles) dans cet extrait ?",
}
PRESENTS = {
    "Gunshot": ("coup de feu", "pas de coup de feu"),
    "Rain": ("pluie", "pas de pluie"),
    "Kwata": ("singe-araignée", "pas de singe-araignée"),
}
GROUPES = {
    "douteuse": "Tous les modèles contredisent cette étiquette.",
    "erreur": "Le détecteur se trompe, mais les modèles ne sont pas tous contre l'étiquette.",
    "temoin": "Extrait sans problème : tous les modèles vont dans le sens de l'étiquette.",
}


# --- Choix ----------------------------------------------------------------------------------------


def tour_a_tour(d: pd.DataFrame, cles: list[str], n: int, points: dict[str, int]) -> list[str]:
    """`n` lignes de `d`, déjà trié, en prenant tour à tour dans chaque groupe de `cles` ;
    `PAR_POINT` au plus par point d'écoute, compté dans `points` d'un appel à l'autre."""
    files = [list(g.index) for _, g in d.groupby(cles, sort=True)]
    point, pris = d["point"], []
    while len(pris) < n and any(files):
        for file in files:
            while file:
                x = file.pop(0)
                if points.get(point[x], 0) < PAR_POINT:
                    points[point[x]] = points.get(point[x], 0) + 1
                    pris.append(x)
                    break
            if len(pris) == n:
                break
    return pris


def choisir(e: pd.DataFrame, graine: int = P.SEED) -> pd.DataFrame:
    """Les extraits de la page : `groupe` et `numero`, dans un ordre tiré au hasard."""
    rng, points = np.random.default_rng(graine), {}
    cles = ["jeu", "y"]
    d = e[e["douteux"]].sort_values("nettete", ascending=False, kind="stable")
    douteuses = tour_a_tour(d, cles, DOUTEUSES, points)
    d = e[e["erreur"] & ~e["douteux"]]
    d = d.sort_values("nettete_detecteur", ascending=False, kind="stable")
    erreurs = tour_a_tour(d, cles, TOTAL - TEMOINS - len(douteuses), points)
    sains = e[(e["contredit"] == 0) & ~e["erreur"]]
    sains = sains.iloc[rng.permutation(len(sains))]
    temoins, autres = [], {}  # comptés à part : un point peut servir aux deux
    for y in (1, 0):
        temoins += tour_a_tour(sains[sains["y"] == y], ["jeu"], TEMOINS // 2, autres)
    noms = douteuses + erreurs + temoins
    groupe = ["douteuse"] * len(douteuses) + ["erreur"] * len(erreurs) + ["temoin"] * len(temoins)
    c = e.loc[noms].assign(groupe=groupe).iloc[rng.permutation(len(noms))]
    return c.assign(numero=range(1, len(c) + 1))


def bornes(duree: float, fenetre: float) -> tuple[float, float]:
    """Le fichier entier, ou les 60 s autour de `fenetre` (début d'une fenêtre de 5 s)."""
    if duree <= DUREE_MAX:
        return 0.0, duree
    debut = min(max(fenetre + 2.5 - DUREE_MAX / 2, 0.0), duree - DUREE_MAX)
    return debut, debut + DUREE_MAX


# --- Image et son ---------------------------------------------------------------------------------


def image(x: np.ndarray, sr: int, haut_hz: float) -> bytes:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from scipy.signal import spectrogram

    n = min(1024 if sr > 16000 else 256, len(x))
    pas = max(1, len(x) // 2400)
    f, t, p = spectrogram(x, sr, nperseg=n, noverlap=max(0, n - max(pas, n // 8)))
    garde = f <= min(haut_hz, sr / 2)
    db = 10 * np.log10(p[garde] + 1e-16)
    bas, haut = np.percentile(db, (10, 99.9))
    fig, ax = plt.subplots(figsize=(11, 3.6), dpi=100, layout="constrained")
    ax.imshow(
        db, origin="lower", aspect="auto", cmap="magma", vmin=bas, vmax=max(haut, bas + 20),
        extent=(0, len(x) / sr, 0, f[garde][-1] / 1000), interpolation="nearest",
    )  # fmt: skip
    ax.set(xlabel="Temps (s)", ylabel="Fréquence (kHz)")
    tampon = io.BytesIO()
    fig.savefig(tampon, format="webp", pil_kwargs={"quality": 82, "method": 4})
    plt.close(fig)
    return tampon.getvalue()


def son(x: np.ndarray, sr: int) -> tuple[bytes, float]:
    """(FLAC à la fréquence d'origine, gain en dB) : maximum amené à −1 dBFS."""
    import soundfile as sf

    x = x - x.mean()
    gain = 10 ** (-1 / 20) / max(float(np.abs(x).max()), 1e-9)
    tampon = io.BytesIO()
    sf.write(tampon, x * gain, sr, format="FLAC", subtype="PCM_16")
    return tampon.getvalue(), float(20 * np.log10(gain))


# --- Page -----------------------------------------------------------------------------------------

STYLE = """:root{color-scheme:light dark;--f:#f7f7f5;--c:#fff;--t:#1d1d1f;--d:#6b6b70;--l:#deded9;
--v:#1c6b52;--vt:#fff}@media(prefers-color-scheme:dark){:root{--f:#161617;--c:#1f1f21;--t:#ececee;
--d:#a1a1a6;--l:#3a3a3d;--v:#7fd1b1;--vt:#10241d}}*{box-sizing:border-box}body{margin:0;
background:var(--f);color:var(--t);font:16px/1.5 "Segoe UI",system-ui,sans-serif}
main{max-width:960px;margin:auto;padding:20px 16px}h1{font-size:1.25rem;margin:0}p{max-width:75ch}
.haut{display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap}
.carte{background:var(--c);border:1px solid var(--l);border-radius:12px;padding:16px;margin:14px 0}
img{width:100%;height:auto;display:block;border-radius:6px}audio{width:100%;margin:12px 0}
h2{font-size:1.05rem;margin:0 0 10px}.boutons{display:flex;gap:10px;flex-wrap:wrap}
button,a.b{font:inherit;color:var(--t);background:var(--c);border:1px solid var(--l);
border-radius:8px;padding:9px 18px;cursor:pointer;text-decoration:none}
button:hover,a.b:hover{border-color:var(--v)}button[aria-pressed=true]{background:var(--v);
border-color:var(--v);color:var(--vt)}button:disabled{opacity:.4;cursor:default}
:focus-visible{outline:2px solid var(--v);outline-offset:2px}.d{color:var(--d);font-size:.9rem}
progress{width:100%;height:6px;accent-color:var(--v)}#apres{border-top:1px solid var(--l);
margin-top:14px;padding-top:4px}[hidden]{display:none!important}"""

SCRIPT = """const D=JSON.parse(document.getElementById('donnees').textContent),E=D.extraits;
const $=i=>document.getElementById(i),CLE='reecoute:'+D.projet+':'+D.version;let R={},k=0;
try{R=JSON.parse(localStorage.getItem(CLE))||{}}catch(e){}
const garder=()=>{try{localStorage.setItem(CLE,JSON.stringify(R));$('garde').hidden=true}
catch(e){$('garde').hidden=false}};
function lire(x){let g=7;for(const c of x.nom)g=(Math.imul(g,31)+c.charCodeAt(0))>>>0;
const o=Uint8Array.from(atob(x.cache),c=>{g=(Math.imul(g,1664525)+1013904223)>>>0;
return c.charCodeAt(0)^(g>>>24)});return JSON.parse(new TextDecoder().decode(o))}
function voir(){const x=E[k],r=R[x.numero];$('titre').textContent='Extrait '+(k+1)+' sur '+E.length;
const im='images/'+x.nom+'.webp',s='sons/'+x.nom+'.flac';
if($('image').getAttribute('src')!==im){$('image').src=im;$('son').src=s}
const v=r?lire(x):{};$('image').alt="Spectrogramme de l'extrait "+(k+1);
$('partie').textContent=x.partie;
document.querySelectorAll('[data-r]').forEach(b=>b.setAttribute('aria-pressed',
String(!!r&&r.reponse===b.dataset.r)));$('apres').hidden=!r;
$('etiquette').textContent=v.etiquette||'';$('groupe').textContent=v.groupe||'';
$('detail').textContent=v.detail||'';$('avant').disabled=k===0;$('suivant').disabled=k===E.length-1;
const n=Object.keys(R).length;$('barre').value=n;$('compte').textContent=n+' sur '+E.length
+' écoutés';}
function aller(i){$('son').pause();k=Math.min(Math.max(i,0),E.length-1);voir()}
function repondre(v){const n=E[k].numero,t=new Date().toISOString();
if(!R[n])R[n]={premiere:v,reponse:v,a:t};else{R[n].reponse=v;R[n].a=t}garder();voir()}
document.querySelectorAll('[data-r]').forEach(b=>b.onclick=()=>repondre(b.dataset.r));
$('avant').onclick=()=>aller(k-1);$('suivant').onclick=()=>aller(k+1);
$('telecharger').onclick=()=>{const t=JSON.stringify({projet:D.projet,version:D.version,
enregistre:new Date().toISOString(),reponses:R},null,1),a=document.createElement('a');
a.href=URL.createObjectURL(new Blob([t],{type:'application/json'}));
a.download='reponses_'+D.projet+'.json';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1e4)};
document.addEventListener('keydown',e=>{if(e.ctrlKey||e.altKey||e.metaKey)return;
const r={1:'present',2:'absent',3:'doute'}[e.key];if(r)repondre(r)});
$('barre').max=E.length;const p=E.findIndex(x=>!R[x.numero]);k=p<0?0:p;voir();"""


CACHES = ("etiquette", "groupe", "detail")


def brouiller(octets: bytes, nom: str) -> bytes:
    """Mélange réversible (le refaire rend l'original), propre à chaque extrait ; `lire`, dans le
    script de la page, fait le même calcul. Il évite de lire une réponse par mégarde dans le code
    source ; ce n'est pas un secret."""
    g, sortie = 7, bytearray()
    for c in nom.encode():
        g = (g * 31 + c) % 2**32
    for o in octets:
        g = (g * 1664525 + 1013904223) % 2**32
        sortie.append(o ^ (g >> 24))
    return bytes(sortie)


def cacher(extraits: list[dict]) -> list[dict]:
    """Les extraits, ce qui dit la réponse brouillé, à la même longueur pour tous."""
    clairs = [json.dumps({c: x[c] for c in CACHES}, ensure_ascii=False).encode() for x in extraits]
    long = max(map(len, clairs), default=0)
    return [
        {c: v for c, v in x.items() if c not in CACHES}
        | {"cache": base64.b64encode(brouiller(t.ljust(long), x["nom"])).decode()}
        for x, t in zip(extraits, clairs, strict=True)
    ]


def page(projet: str, extraits: list[dict], version: str) -> str:
    donnees = json.dumps({"projet": projet, "version": version, "extraits": cacher(extraits)},
                         ensure_ascii=False).replace("<", "\\u003c")  # fmt: skip
    return f"""<!doctype html><html lang="fr"><meta charset="utf-8">
<meta name="viewport" content="width=device-width"><title>{TITRES[projet]} : réécoute</title>
<style>{STYLE}</style><main><div class="haut"><h1>{TITRES[projet]} : réécoute</h1>
<button id="telecharger">Télécharger les réponses</button></div>
<p class="d">Écoutez, puis répondez. L'étiquette du jeu public s'affiche après votre réponse ; c'est
votre première réponse qui compte. Certains extraits n'ont aucun problème, d'autres oui, dans un
ordre tiré au hasard. « Doute » est une vraie réponse. Cette page ne change aucune étiquette.
Touches 1, 2 et 3 pour répondre.</p>
<progress id="barre" value="0" aria-label="Avancement"></progress><p class="d" id="compte"></p>
<section class="carte"><h2 id="titre"></h2><img id="image" alt="" width="1100" height="360">
<audio id="son" controls preload="auto"></audio><p class="d" id="partie"></p>
<h2>{html.escape(QUESTIONS[projet])}</h2><div class="boutons">
<button data-r="present" aria-pressed="false">Présent</button>
<button data-r="absent" aria-pressed="false">Absent</button>
<button data-r="doute" aria-pressed="false">Doute</button></div>
<div id="apres" aria-live="polite" hidden><p><b id="etiquette"></b></p><p id="groupe"></p>
<p class="d" id="detail"></p></div></section>
<div class="boutons"><button id="avant">Précédent</button>
<button id="suivant">Suivant</button></div>
<p class="d">Le son est amplifié pour que tous les extraits aient le même niveau maximal : le fond
d'un extrait faible paraît donc fort. Commencez à volume bas.</p>
<p id="garde" hidden>Le navigateur refuse de garder les réponses : téléchargez-les avant de
fermer.</p></main><script type="application/json" id="donnees">{donnees}</script>
<script>{SCRIPT}</script></html>"""


def fr(x: float) -> str:
    return f"{x:.0f}".replace("-", "−")


def etiquette(projet: str, y: int) -> str:
    return f"Étiquette du jeu public : {PRESENTS[projet][0 if y else 1]}."


def fiche(projet: str, x: pd.Series, nom: str, a: float, b: float, gain: float) -> dict:
    duree = x["duree_s"]
    partie = "" if duree <= DUREE_MAX else (
        f"Extrait de {fr(b - a)} secondes d'un fichier de {fr(duree)} secondes : "
        "« absent » ne vaut que pour cet extrait."
    )  # fmt: skip
    sens = int(x["contredit"])
    contre = (
        "aucun modèle ne contredit" if sens == 0 else f"{sens} modèles sur {x['voix']} contredisent"
    )
    if sens == 1:
        contre = f"1 modèle sur {x['voix']} contredit"
    return {
        "numero": int(x["numero"]), "nom": nom, "partie": partie,
        "etiquette": etiquette(projet, x["y"]),
        "groupe": GROUPES[x["groupe"]],
        "detail": f"Jeu {x['jeu']}, rangé sous « {x['sorte']} » ; {contre} l'étiquette ; "
                  f"son amplifié de {fr(gain)} dB. Fichier {x.name}.",
    }  # fmt: skip


def fabriquer(projet: str, e: pd.DataFrame, audio: Path, sortie: Path) -> pd.DataFrame:
    """Écrit la page et ses fichiers ; rend la liste des extraits (liste.csv, à ne pas ouvrir avant
    d'avoir répondu)."""
    import soundfile as sf

    c = choisir(e)
    version = hashlib.sha256("|".join(c.index).encode()).hexdigest()[:8]
    fiches, debuts, fins = [], [], []
    for _, x in c.iterrows():
        a, b = bornes(x["duree_s"], x["debut"])
        with sf.SoundFile(audio / x["chemin"]) as s:
            s.seek(round(a * s.samplerate))
            onde = s.read(round((b - a) * s.samplerate), always_2d=True)[:, 0]
            sr = s.samplerate
        # la version dans le nom : une page refaite ne montre pas l'ancien son gardé en mémoire
        nom = f"{version}_{x['numero']:02d}"
        flac, gain = son(onde, sr)
        webp = image(onde, sr, HAUT_HZ[projet])
        P.C.ecrire_atomique(sortie / "sons" / f"{nom}.flac", lambda t, d=flac: t.write_bytes(d))
        P.C.ecrire_atomique(sortie / "images" / f"{nom}.webp", lambda t, d=webp: t.write_bytes(d))
        fiches.append(fiche(projet, x, nom, a, b, gain))
        debuts.append(a)
        fins.append(b)
    P.C.ecrire_atomique(
        sortie / "index.html",
        lambda t: t.write_text(page(projet, fiches, version), encoding="utf-8"),
    )
    liste = c.assign(version=version, debut_s=debuts, fin_s=fins)[
        ["numero", "version", "groupe", "jeu", "y", "sorte", "point", "contredit", "nettete",
         "debut_s", "fin_s", "duree_s", "chemin"]
    ]  # fmt: skip
    P.C.ecrire_atomique(sortie / "liste.csv", lambda t: liste.to_csv(t, encoding="utf-8-sig"))
    return liste


def main(argv: list[str] | None = None) -> int:
    a = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    a.add_argument("--projet", required=True, choices=P.PROJETS)
    projet = a.parse_args(argv).projet
    P.console_utf8()
    P.choisir(projet)
    from kit.core.config import config_path

    e = pd.read_parquet(S.SORTIE / projet / "fichiers.parquet")
    sortie = S.SORTIE / projet / "page"
    liste = fabriquer(projet, e, config_path(P.configuration(projet), "raw"), sortie)
    print(liste.groupby(["groupe", "jeu", "y"]).size().to_string())
    print(sortie / "index.html")
    return 0


if __name__ == "__main__":
    sys.exit(main())
