"""Textes et page HTML des réécoutes. La page ne charge rien du réseau : images et sons dedans."""

from __future__ import annotations

import html
import math

import pandas as pd
from mesures import origine_des_notes

ETIQUETTES = {
    "blanci": "A. blanci sûr", "blanci_chorus": "chœur d'A. blanci sûr",
    "blanci_uncertain": "« A. blanci ? »", "false_friend": "faux ami",
}  # fmt: skip
PRIORITES = {
    1: "À écouter d'abord : une autre source, ou les trois encodeurs, contredisent l'étiquette.",
    2: "Positifs contestés, dont dépend souvent la réponse d'un point d'écoute ou d'un site ; et "
    "un enregistrement du test que tu as demandé de vérifier en priorité.",
    3: "Doutes plus faibles, ou qui ne changent qu'un point d'écoute.",
    4: "Autres doutes écrits dans le jeu de test.",
}
GROUPES = {
    1: "cas connu", 2: "désaccord avec les modèles (entraînement)", 3: "doute écrit (test)",
}  # fmt: skip


ATTENTE_BLANCINET = (
    "masqué, parce que cet extrait est dans le test. Réponds d'abord au poste pour toutes les "
    "fiches de cet enregistrement, puis coche « écouté » : la ligne apparaît."
)


def nombre(x, chiffres: int = 1) -> str:
    """Nombre écrit à la française ; tiret si absent."""
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return "—"
    return f"{float(x):.{chiffres}f}".replace(".", ",").replace("-", "−")


def resumer_traces(g: pd.DataFrame | None) -> str:
    """« 5 tracés A. blanci sûr (qualité C) ; 1 tracé faux ami » d'une écoute."""
    if g is None or g.empty:
        return "rien de tracé"
    morceaux = []
    for label, part in g.groupby("label", sort=False):
        q = "".join(sorted(set(part["quality"].dropna())))
        nom = ETIQUETTES.get(label, label)
        morceaux.append(f"{len(part)} × {nom}" + (f" (qualité {q})" if q else ""))
    return " ; ".join(morceaux)


def une_ligne(a: dict) -> str:
    portee = f" (écoute de {a['portee']}, tracés de ce morceau seulement)" if a["portee"] else ""
    texte = f"{a['qui']}, {a['quand']}{portee} : {a['traces']}"
    return texte + (f" — « {a['commentaire']} »" if a["commentaire"] else "")


def etiquette_actuelle(avis: list[dict]) -> str:
    """Dernière version de Léonard (celle des exports), à défaut la dernière écoute."""
    siens = [a for a in avis if a["qui"] == "Léonard"] or avis
    return siens[-1]["traces"] if siens else "jamais écouté"


def phrase_blancinet(b: dict) -> str:
    if not b["couvert"]:
        return "Site ou année hors des fichiers de détections de BlanciNet importés en base."
    if not b["n_enregistrement"]:
        texte = "Aucune détection dans l'enregistrement (les fichiers descendent au score 0,1)."
    elif not b["extrait"]:
        texte = (
            f"Aucune détection dans l'extrait ; {b['n_enregistrement']} ailleurs dans "
            f"l'enregistrement, score {nombre(b['max_enregistrement'], 2)} au plus."
        )
    else:
        haut = max(b["extrait"], key=lambda w: w[2])
        texte = (
            f"{len(b['extrait'])} détection(s) dans l'extrait, score {nombre(haut[2], 2)} au plus, "
            f"à {nombre(haut[0], 0)} s."
        )
    if b["verifications"]:
        dits = ", ".join(
            f"{nombre(t, 0)} s : {ETIQUETTES.get(lab, espece or lab)}"
            for t, lab, espece in b["verifications"]
        )
        texte += f" Fenêtres vérifiées par Benoît dans l'enregistrement : {dits}."
    return texte


def phrases_mesures(x: dict, signal: dict, reperes: dict) -> list[tuple[str, str]]:
    """(mesure, valeur) de chaque ligne du petit tableau d'une fiche."""
    if not x["n_notes"]:
        return [("Notes", "aucune note tracée une à une ni trouvée par le calcul : rien à mesurer")]
    auto = x["n_notes"] - x["notes_tracees"]
    origine = " et ".join(
        t for t in (f"{x['notes_tracees']} tracées" if x["notes_tracees"] else "",
                    f"{auto} trouvées par le calcul" if auto else "") if t
    )  # fmt: skip
    bas, haut = signal["ioi_range_s"]
    lignes = [("Notes mesurées", f"{x['n_notes']} ({origine})")]
    hasard = x["rsb_au_hasard_db"]
    repere = (
        f" ; {x['n_au_dessus_du_hasard']} sur {x['n_notes']} au-dessus des autres instants de "
        f"l'extrait, autres chants compris ({nombre(hasard)} dB, 95e centile)"
        if hasard == hasard
        else ""
    )
    lignes += [
        ("Fréquence dominante",
         f"{nombre(x['freq_mediane_hz'] / 1000, 2)} kHz en médiane, de "
         f"{nombre(x['freq_min_hz'] / 1000, 2)} à {nombre(x['freq_max_hz'] / 1000, 2)} "
         f"(bande d'A. blanci : 4,48 à 5,41 ; A. blanci sûrs mesurés de même : "
         f"{nombre(reperes['freq_etendue_hz'][0] / 1000, 2)} à "
         f"{nombre(reperes['freq_etendue_hz'][1] / 1000, 2)} pour neuf sur dix)"),
        ("Signal sur bruit",
         f"{nombre(x['rsb_median_db'])} dB en médiane, {nombre(x['rsb_max_db'])} au plus{repere}"),
    ]  # fmt: skip
    if x["n_intervalles"]:
        quoi = origine_des_notes(x["n_notes"], x["notes_tracees"])
        rep = reperes["intervalles"].get(quoi)
        compare = (
            f" Repère : {nombre(rep['quartiles'][0])} à {nombre(rep['quartiles'][2])} s pour la "
            f"moitié des {rep['extraits']} extraits d'A. blanci sûrs dont les notes sont {quoi} de "
            f"même ; {rep['medianes_dans_plage']} ont leur médiane dans la plage."
            if rep
            else ""
        )
        lignes.append((
            "Intervalle entre notes",
            f"{nombre(x['intervalle_median_s'], 2)} s en médiane ; {x['n_intervalles_dans_plage']} "
            f"sur {x['n_intervalles']} dans la plage d'un mâle seul, {nombre(bas)} à "
            f"{nombre(haut)} s.{compare} En sortir ne dit rien contre l'espèce.",
        ))  # fmt: skip
    else:
        lignes.append(("Intervalle entre notes", "une seule note : pas d'intervalle"))
    return lignes


def _e(x) -> str:
    return html.escape(str(x))


def fiche(x: dict, signal: dict, reperes: dict) -> str:
    mesures = "".join(f"<tr><th>{_e(a)}</th><td>{_e(b)}</td></tr>"
                      for a, b in phrases_mesures(x, signal, reperes))  # fmt: skip
    ecoutes = "".join(f"<li>{_e(une_ligne(a))}</li>" for a in x["avis_liste"])
    ecoutes = ecoutes or "<li>jamais écouté au poste</li>"
    sources = [f"<li><b>Écoutes</b><ul>{ecoutes}</ul></li>"]
    if x["rapport"]:
        sources.append(f"<li><b>Rapport</b> : {_e(x['rapport'])}</li>")
    # Test : BlanciNet, et la ligne « Autre » qui peut citer ses détections, restent masqués jusqu'à
    # la réponse. Sinon le test ne pourrait plus servir à comparer un modèle à BlanciNet.
    masque = ' class="apres"' if x["jeu"] == "test" else ""
    if x["autre"]:
        sources.append(f"<li{masque}><b>Autre</b> : {_e(x['autre'])}</li>")
    sources.append(f"<li{masque}><b>BlanciNet</b> : {_e(x['blancinet'])}</li>")
    if masque:
        sources.append(f'<li class="attente"><b>BlanciNet</b> : {ATTENTE_BLANCINET}</li>')
    cles = [k for k in x if k.startswith("score_")]
    if cles:
        dits = ", ".join(f"{k.removeprefix('score_')} {nombre(x[k], 2)}" for k in cles)
        sources.append(f"<li><b>Nos modèles, scores hors tour (0 à 1)</b> : {_e(dits)}</li>")
    elif x["jeu"] == "test":
        sources.append(
            "<li><b>Nos modèles</b> : extrait du test, leurs scores ne sont ni lus ni montrés.</li>"
        )
    autres = ""
    if x["voisines"]:
        liens = ", ".join(f'<a href="#f{v}">n° {v}</a>' for v in x["voisines"])
        autres = f"<p>Même enregistrement, aussi en doute : {liens}.</p>"
    k = x["numero"]
    return f"""
<article id="f{k}" data-p="{x["priorite"]}" data-g="{x["groupe"]}" data-j="{_e(x["jeu"])}"
 data-id="{_e(x["recording_id"])}@{x["debut_s"]}">
<header><h3>{_e(x["titre"])}</h3>
<label><input type="checkbox" class="vu"> écouté</label></header>
<p class="tags"><span>priorité {x["priorite"]}</span><span>{_e(x["jeu"])}</span></p>
<img loading="lazy" alt="Spectrogrammes de l'extrait n° {k}"
 src="data:image/webp;base64,{x["image64"]}">
<div class="son"><audio controls preload="none" src="data:audio/flac;base64,{x["son64"]}"></audio>
<label><input type="checkbox" class="filtre"> filtre 3 à 7 kHz</label>
<label>volume <input type="range" class="gain" min="0" max="30" step="3" value="0"
 aria-label="gain ajouté en décibels"> <output>+0 dB</output></label></div>
<details><summary>Après l'écoute : la raison, les mesures et ce que dit chaque source</summary>
<p><b>{_e(x["motif"][:1].upper() + x["motif"][1:])}.</b> {_e(x["raison"])}</p>
<p>Origine du doute : {_e(GROUPES[x["groupe"]])}. Étiquette actuelle :
 {_e(x["etiquette_actuelle"])}.</p>{autres}
<table>{mesures}</table>
<ul>{"".join(sources)}</ul>
<p class="fin">Gain du son : {nombre(x["gain_db"], 0)} dB. Enregistrement {_e(x["recording_id"])},
 point d'écoute {_e(x["point"])}.</p></details>
</article>"""


def _reperes(r: dict, signal: dict) -> str:
    """Ce que donnent des A. blanci sûrs avec le même calcul, à lire avant toute fiche."""
    bas, haut = (nombre(v) for v in signal["ioi_range_s"])
    lignes = "".join(
        f"<tr><td>{_e(nom)}</td><td>{v['extraits']}</td><td>{v['medianes_dans_plage']}</td>"
        f"<td>{nombre(v['quartiles'][1])} s</td><td>{nombre(v['quartiles'][0])} à "
        f"{nombre(v['quartiles'][2])} s</td></tr>"
        for nom, v in r["intervalles"].items()
    )
    f0, f1 = (nombre(v / 1000, 2) for v in r["freq_etendue_hz"])
    s1, _, s3 = (nombre(v) for v in r["rsb_quartiles_db"])
    return f"""
<p>Les mêmes mesures ont été faites sur {r["extraits"]} extraits d'<i>A. blanci</i> sûrs que rien ne
 met en doute (entraînement et file de référence, jamais le test). Elles montrent ce qu'un vrai
 chant donne ici, et <b>aucune ne départage les espèces</b>. « Sûr » veut dire : d'après l'oreille
 de l'annotateur.</p>
<table class="large"><tr><th>Notes de l'extrait</th><th>Extraits sûrs de 3 notes ou plus</th>
<th>dont médiane entre {bas} et {haut} s</th><th>Médiane</th><th>La moitié des extraits</th></tr>
{lignes}</table><ul>
<li>Intervalle entre notes : la plage {bas} à {haut} s est la cadence d'un mâle seul dont toutes les
 notes sont connues. Une note oubliée ou un silence l'allonge, un second mâle ou un autre animal le
 raccourcit. « 0 dans la plage » est donc courant chez un positif sûr : ce n'est pas un indice
 contre l'espèce, et être dans la plage n'est pas une preuve.</li>
<li>Fréquence : de {f0} à {f1} kHz pour neuf extraits sûrs sur dix. {r["freq_sous_la_bande"]} sur
 {r["extraits"]} sont sous 4,48 kHz (le plus bas à {nombre(r["freq_min_hz"] / 1000, 2)}),
 {r["freq_au_dessus"]} au-dessus de 5,41. Un peu moins de 4,48 kHz ne dit donc rien contre
 l'espèce.</li>
<li>Signal sur bruit : de {s1} à {s3} dB pour la moitié des extraits sûrs.</li></ul>"""


def _hors_liste(ecartes: pd.DataFrame, laisses: pd.DataFrame) -> str:
    """Doutes déjà tranchés, puis commentaires où la règle n'a pas vu de doute."""
    a = "".join(f"<tr><td>{_e(x.recording_id)}</td><td>{nombre(x.debut_s)}</td>"
                f"<td>{_e(x.raison)}</td></tr>" for x in ecartes.itertuples())  # fmt: skip
    b = "".join(
        f"<tr><td>{_e(x.jeu)}</td><td>{_e(x.etiquette)}</td><td>{_e(x.recording_id)}</td>"
        f"<td>{_e(x.debuts_s)}</td><td>{_e(x.commentaire)}</td></tr>"
        for x in laisses.itertuples()
    )
    return f"""
<p>{len(ecartes)} extraits en doute ne sont pas dans la liste, parce que Benoît a déjà donné une
 réponse contre <i>A. blanci</i>. C'est son avis, pas un verdict de cette page. Quand il ne fait que
 pencher, l'extrait reste dans la liste.</p>
<table class="large"><tr><th>Enregistrement</th><th>Début (s)</th><th>Raison</th></tr>{a}</table>
<details><summary>Commentaires où la règle n'a pas vu de doute ({len(laisses)}), à parcourir pour la
 contredire</summary><table class="large"><tr><th>Jeu</th><th>Étiquette</th><th>Enregistrement</th>
<th>Débuts (s)</th><th>Commentaire</th></tr>{b}</table></details>"""


def _attendus(a: dict, contexte: dict) -> str:
    n, p = a["negatifs"], a["positifs"]
    texte = f"""
<p>Trois têtes logistiques simples, une par encodeur, ont noté chaque point d'écoute de
 l'entraînement sans l'avoir vu ({a["extraits"]} extraits, dont {a["positifs"]["effectif"]}
 positifs). Un extrait est suspect quand au moins deux encodeurs sur trois contredisent son
 étiquette : un négatif noté au moins comme la moyenne des positifs, ou un positif noté au plus
 comme la moyenne des négatifs (seuils de l'apprentissage confiant, Northcutt et al., 2021 ;
 le vote entre encodeurs est de nous).</p>
<table class="large"><tr><th></th><th>Extraits</th><th>Suspects</th><th>Par les trois encodeurs</th>
<th>Attendus si les encodeurs se trompaient chacun de son côté</th></tr>
<tr><td>Négatifs au score haut</td><td>{n["effectif"]}</td><td>{n["suspects"]}</td>
<td>{n["par_les_trois"]}</td><td>{nombre(n["attendus_si_independants"])}</td></tr>
<tr><td>Positifs au score bas</td><td>{p["effectif"]}</td><td>{p["suspects"]}</td>
<td>{p["par_les_trois"]}</td><td>{nombre(p["attendus_si_independants"])}</td></tr></table>
<p><b>Combien par simple erreur du modèle ?</b> Peut-être tous : un score ne distingue pas une
 étiquette fausse d'un son difficile.</p>"""
    if "repere" in a:
        s = a["repere"]
        bas, milieu, haut = s["attendus_ailleurs"]
        texte += f"""
<p>Un repère : {_e(contexte["phrase_repere"])}, {s["suspects"]} négatif sur {s["negatifs"]} est
 suspect{_e(contexte.get("phrase_suspects_repere", ""))}. Au même taux, on en attendrait
 {nombre(milieu)} sur les {s["autres_negatifs"]} autres négatifs (intervalle à 95 % :
 {nombre(bas)} à {nombre(haut)}) ; on en trouve {s["autres_suspects"]}. L'écart n'est donc pas une
 preuve d'étiquettes fausses.</p>"""
    if "injection" in a:
        i = a["injection"]
        texte += f"""
<p><b>Combien la règle en trouve-t-elle ?</b> Sur {i["tirages"]} tirages, on a changé exprès des
 étiquettes justes : la règle retrouve {i["chants_manques_retrouves"]} des {i["chants_manques"]}
 chants rendus « manqués » et {i["faux_positifs_retrouves"]} des {i["faux_positifs"]} faux positifs
 fabriqués. À chaque tirage elle signale aussi, en moyenne,
 {nombre(i["autres_negatifs_signales_par_tirage"])} négatifs et
 {nombre(i["autres_positifs_signales_par_tirage"])} positifs auxquels on n'avait pas touché. Une
 partie des vraies erreurs reste donc hors de cette liste, et une partie de la liste est juste. Les
 erreurs fabriquées sont tirées au hasard ; les vraies portent sans doute sur des chants plus
 difficiles, donc moins bien retrouvés.</p>"""
    return texte


def _poids(d: pd.DataFrame) -> str:
    lignes = "".join(
        f"<tr><td>{_e(x.jeu)}</td><td>{_e(x.cas)}</td><td>{x.extraits_positifs}</td>"
        f"<td>{x.enregistrements_positifs}</td><td>{x.points_positifs}</td>"
        f"<td>{x.dont_points_de_Mataroni}</td></tr>"
        for x in d.itertuples()
    )
    return (
        '<table class="large"><tr><th>Jeu</th><th>Cas</th><th>Extraits positifs</th>'
        "<th>Enregistrements positifs</th><th>Points d'écoute positifs</th>"
        f"<th>dont Mataroni</th></tr>{lignes}</table>"
    )


STYLE = """
:root{color-scheme:light dark;--fond:#fbfaf7;--carte:#fff;--texte:#1d2320;--doux:#5d6762;
--trait:#d9d8d0;--vif:#1c6b52}
@media(prefers-color-scheme:dark){:root{--fond:#141816;--carte:#1d2320;--texte:#e8ebe8;
--doux:#a3ada7;--trait:#39423d;--vif:#7fd1b1}}
*{box-sizing:border-box}body{margin:0;background:var(--fond);color:var(--texte);
font:16px/1.5 "Segoe UI",system-ui,sans-serif}main{max-width:1180px;margin:auto;padding:24px 16px}
h1{font-size:1.7rem;margin:.2em 0}h2{margin-top:2em;font-size:1.25rem}h3{margin:0;font-size:1.02rem}
p,li{max-width:80ch}article,.cadre{background:var(--carte);border:1px solid var(--trait);
border-radius:8px;padding:14px 16px;margin:16px 0}article header{display:flex;gap:16px;
justify-content:space-between;align-items:baseline;flex-wrap:wrap}img{width:100%;height:auto;
display:block;background:#fff;border-radius:4px}.tags{margin:.3em 0 .6em}.tags
 span{font-size:.85rem;
color:var(--doux);border:1px solid var(--trait);border-radius:4px;padding:1px 7px;margin-right:6px}
.son{display:flex;gap:18px;align-items:center;flex-wrap:wrap;margin:10px
 0}audio{width:min(420px,100%)}
summary{cursor:pointer;color:var(--vif);font-weight:600}table{border-collapse:collapse;margin:.6em
 0}
th,td{text-align:left;vertical-align:top;border-bottom:1px solid var(--trait);padding:4px 10px 4px
 0}
.large{display:block;overflow-x:auto}.fin{color:var(--doux);
 font-size:.88rem}code{overflow-wrap:anywhere}
nav{position:sticky;top:0;background:var(--fond);padding:10px 0;border-bottom:1px solid
 var(--trait);
display:flex;gap:14px;flex-wrap:wrap;align-items:center;z-index:2}select,button{font:inherit}
article.fait{opacity:.6}
article:not(.fait) .apres,article.fait .attente{display:none}
"""

SCRIPT = """
const fiches=[...document.querySelectorAll('article')];
const lire=k=>{try{return localStorage.getItem(k)}catch(e){return null}};
const ecrire=(k,v)=>{try{localStorage.setItem(k,v)}catch(e){}};
function trier(){const p=document.getElementById('fp').value,j=document.getElementById('fj').value,
 r=document.getElementById('fr').checked;let n=0;
 for(const a of fiches){const ok=(!p||a.dataset.p===p)&&(!j||a.dataset.j===j)
  &&!(r&&a.classList.contains('fait'));a.hidden=!ok;n+=ok}
 document.getElementById('compte').textContent=n+' fiche(s) sur '+fiches.length+', '
  +fiches.filter(a=>a.classList.contains('fait')).length+' écoutée(s)'}
let ctx;
for(const a of fiches){const vu=a.querySelector('.vu'),k='reecoutes:'+a.dataset.id;
 vu.checked=lire(k)==='1';a.classList.toggle('fait',vu.checked);
 vu.onchange=()=>{ecrire(k,vu.checked?'1':'0');a.classList.toggle('fait',vu.checked);trier()};
 const son=a.querySelector('audio'),f=a.querySelector('.filtre'),g=a.querySelector('.gain');
 let noeuds;
 const regler=()=>{a.querySelector('output').textContent='+'+g.value+' dB';if(!noeuds)return;
  const {src,hp,lp,vol}=noeuds;src.disconnect();src.connect(f.checked?hp:vol);
  vol.gain.value=Math.pow(10,g.value/20)};
 const brancher=()=>{ctx=ctx||new AudioContext();ctx.resume();if(noeuds)return;
  const src=ctx.createMediaElementSource(son),vol=ctx.createGain();
  const chaine=(type,hz)=>{const deux=[0,1].map(()=>{const b=ctx.createBiquadFilter();b.type=type;
   b.frequency.value=hz;return b});deux[0].connect(deux[1]);return deux};
  const h=chaine('highpass',3000),l=chaine('lowpass',7000);h[1].connect(l[0]);l[1].connect(vol);
  vol.connect(ctx.destination);noeuds={src,hp:h[0],lp:l[1],vol};regler()};
 son.addEventListener('play',()=>{brancher();for(const b of fiches){
  const s=b.querySelector('audio');  if(s!==son)s.pause()}});
 f.onchange=regler;g.oninput=regler}
for(const id of ['fp','fj','fr'])document.getElementById(id).onchange=trier;
document.getElementById('tout').onclick=()=>{const d=[...document.querySelectorAll('details')];
 const o=d.some(x=>!x.open);d.forEach(x=>x.open=o)};
trier();
"""

COMMANDE = "uv run kit blanci --config rapports/autonomie-noel/reecoutes/file/poste.yaml annotate"


def page(
    fiches: list[dict], poids: pd.DataFrame, attendus: dict, signal: dict, *, reperes: dict,
    contexte: dict, ecartes: pd.DataFrame, laisses: pd.DataFrame,
) -> str:  # fmt: skip
    n_test = sum(f["jeu"] == "test" for f in fiches)
    par = pd.Series([f["priorite"] for f in fiches]).value_counts()
    guide = "".join(
        f"<li><b>Priorité {p}</b> ({par.get(p, 0)} fiches). {_e(t)}</li>"
        for p, t in PRIORITES.items()
    )
    return f"""<!DOCTYPE html>
<html lang="fr"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Extraits à réécouter</title><style>{STYLE}</style></head><body><main>
<h1>Extraits à réécouter au casque</h1>
<p>{len(fiches)} fiches, une par morceau de 30 secondes, pour vérifier les étiquettes d'<i>A.
 blanci</i>. Cette page ne donne aucun verdict : elle propose un ordre, et sa raison. Une image ne
 remplace pas l'oreille. Document local : il situe une espèce protégée, ne pas le diffuser.</p>
<div class="cadre"><b>Comment s'en servir</b><ol>
<li>N'ouvrir cette page qu'après avoir réécouté les deux files au poste : elle donne la raison de
 chaque doute et l'avis des autres ou d'un modèle, et le lire d'abord pousserait à le suivre. Ne
 plus changer ensuite une réponse du test.</li>
<li>Retrouver une fiche par le micro, la date, l'heure et les secondes : son numéro n'est pas celui
 de l'extrait au poste.</li>
<li>Réécouter au poste d'annotation, pas ici. Depuis le dossier du dépôt :<br>
<code>{COMMANDE}</code><br>puis choisir la file <code>reecoutes_entrainement</code>
 ou <code>reecoutes_test</code>, et vider
 le filtre « Pas encore écoutés par » : ces extraits ont presque tous déjà été écoutés, le poste les
 sauterait. À chaque ouverture, choisir aussi Benoît dans « Masquer les annotations de » et dans
 « Masquer les commentaires de ».</li>
<li>La case « écouté » ne vaut que dans ce navigateur, elle n'écrit rien en base. Pour un extrait du
 test, ne la cocher qu'après avoir répondu au poste : elle découvre ce que dit BlanciNet.</li></ol>
</div>
<h2>Ordre proposé</h2><ul>{guide}</ul>
<p>Dans une priorité, les extraits d'un même enregistrement se suivent. {n_test} fiches viennent du
 test. <b>Aucun extrait du test n'a été choisi d'après nos modèles</b> : ce serait corriger le test
 dans leur sens. Il n'y a là que des doutes écrits par un humain. Ils portent surtout sur des chants
 entendus ; un chant manqué par tous n'y figure pas.</p>
<p>Règle d'un doute écrit, la même pour l'entraînement et le test : la dernière version de l'écoute
 porte « A. blanci ? », ou son commentaire contient une tournure de doute (point d'interrogation,
 « difficile », « on dirait », « sans conviction », « à vérifier »…, liste complète dans
 <code>scripts/reecoutes/preparer.py</code>, <code>DOUTES</code>). Un doute resté dans la tête, ou
 dit dans une version remplacée depuis, n'est pas retrouvé.</p>
<h2>Ce qui n'est pas dans la liste</h2>{_hors_liste(ecartes, laisses)}
<h2>Ce que ces doutes pèsent</h2>
<p>Règle de compte : dernière version de chaque écoute, intervalle encore valable, <i>A. blanci</i>
 sûr. Entraînement : files lot1 et lot2. Une ligne « au plus bas » ou « au plus haut » est une
 borne, pas une prévision : elle prend toute la liste de cette page. {
        _e(contexte.get("hors_compte", ""))
    }</p>
{_poids(poids)}
<h2>D'où viennent les désaccords avec les modèles</h2>{_attendus(attendus, contexte)}
<h2>Ce que valent les mesures</h2>{_reperes(reperes, signal)}<ul>
<li>Une fréquence entre 4,48 et 5,41 kHz ne prouve pas <i>A. blanci</i> : des grenouilles de verre
 et
 <i>Adenomera</i> ont été confondues avec elle ici même.</li>
<li>Dans un long tracé, les notes sont trouvées par un calcul simple : un son bref, étroit, qui
 dépasse de 8 dB le reste de la bande. Il manque les notes faibles et prend parfois un oiseau pour
 une
 note : les triangles blancs de l'image montrent ce qu'il a retenu.</li>
<li>Le rapport signal sur bruit compare la note au niveau habituel de sa fréquence dans l'extrait.
 Une note qui ne dépasse pas les autres instants de l'extrait se confond avec le reste : sa
 fréquence peut être celle d'un autre son. Cela ne prouve pas que l'oreille ait eu tort.</li>
<li>Images : sur les deux vues du bas, le fond continu de chaque fréquence est retiré. Un chant
 faible
 y paraît plus net qu'à l'oreille.</li>
<li>Sons : sans perte, coupés au-dessus de 8 kHz. Le poste joue l'enregistrement entier.</li></ul>
<nav><label>Priorité <select id="fp"><option value="">toutes</option><option>1</option><option>2
</option><option>3</option><option>4</option></select></label>
<label>Jeu <select id="fj"><option value="">les deux</option><option>entraînement</option>
<option>test</option></select></label>
<label><input type="checkbox" id="fr"> cacher les écoutées</label>
<button id="tout" type="button">Déplier ou replier tout</button><span id="compte"></span></nav>
{"".join(fiche(x, signal, reperes) for x in fiches)}
</main><script>{SCRIPT}</script></body></html>"""
