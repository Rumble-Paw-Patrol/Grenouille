"""Étape 4 des erreurs du détecteur : une page locale des 40 erreurs les plus instructives.

    uv run --no-sync python scripts/erreurs_detecteur/erreurs_page.py       (environ 5 minutes)

À ouvrir : rapports/autonomie-noel/erreurs/page/index.html. Images et sons sont à côté, dans le
même dossier ; rien n'est chargé du réseau, rien n'est versionné. La page ne rend aucun verdict :
ce que dit l'étiquette et ce que dit le modèle restent repliés, à ouvrir après l'écoute. L'ordre
est tiré au hasard, pour qu'il ne dise pas de quel type d'erreur il s'agit.

Le choix (`choisir`) est une règle fixe, écrite avant d'avoir vu un seul extrait. Reprise : une
image et un son déjà écrits ne sont pas refaits.
"""

from __future__ import annotations

import html
import sys

import erreurs_donnees as E  # en premier : borne les fils, pose les chemins du dépôt

# isort: split
import banc_commun as C
import erreurs_etude as T
import numpy as np
import pandas as pd

sys.path.append(str(E.ROOT / "scripts" / "reecoutes"))

DOSSIER = E.SORTIE / "page"
TOTAL = 40
COMMUNES = 14  # par type d'erreur, ratées par les deux encodeurs
SEULES = 3  # par type d'erreur et par encodeur, ratées par lui seul
FILTRE_HZ = (3000, 7000)
PAR_POINT = 3  # au plus, dans chaque groupe, pour ne pas montrer dix fois le même lieu
NOMS = {"birdnet": "BirdNET 2.4", "perch": "Perch 2.0"}
LIBELLES = {
    "fausse_alerte|faux_ami": "un faux ami est tracé",
    "fausse_alerte|contraste": "un pic net dans la bande de l'espèce",
    "fausse_alerte|son_continu": "un son continu dans la bande de l'espèce",
    "fausse_alerte|niveau": "un fond fort entre 3 et 7 kHz",
    "fausse_alerte|eau": "Perch entend de la pluie ou de l'eau",
    "fausse_alerte|insectes": "Perch entend des insectes",
    "fausse_alerte|grenouilles": "Perch entend une grenouille",
    "fausse_alerte|oiseaux": "Perch entend des oiseaux",
    "fausse_alerte|heure_de_pic": "heure de pic de chant",
    "fausse_alerte|lieu_habite": "un autre extrait de ce point d'écoute est positif",
    "chant_manque|chant_faible": "chant faible",
    "chant_manque|chant_couvert": "chant peu détaché des bandes voisines",
    "chant_manque|fond_fort": "fond fort entre 3 et 7 kHz",
    "chant_manque|peu_de_chant": "deux secondes tracées au plus",
    "chant_manque|un_seul_appel": "un seul appel tracé",
    "chant_manque|choeur": "plusieurs chanteurs",
    "chant_manque|faux_ami": "un faux ami est aussi tracé",
    "chant_manque|autre_piste": "chant plus fort sur l'autre piste",
    "chant_manque|hors_pic": "hors des heures de pic",
    "chant_manque|qualite_c": "un tracé de qualité C",
}
ETIQUETTES = {
    "blanci": "A. blanci", "blanci_chorus": "A. blanci, plusieurs",
    "blanci_uncertain": "A. blanci ?", "false_friend": "faux ami",
}  # fmt: skip


def choisir(e: pd.DataFrame) -> pd.DataFrame:
    """Les erreurs à montrer, `genre` et `par` (encodeurs qui se trompent). Dans chaque groupe, les
    plus nettes d'abord (rang moyen parmi les négatifs de la campagne), `PAR_POINT` au plus par
    point d'écoute et un extrait par enregistrement ; puis on complète jusqu'à `TOTAL` avec les
    erreurs communes restantes, puis les autres."""
    t, courts = T.PRINCIPAL, tuple(T.COURTS.values())
    positif = e["y_extrait"] == 1
    erreur = pd.DataFrame({c: e[f"{c}_alerte_{t}"].astype(bool) ^ positif for c in courts})
    nettete = e[[f"{c}_rang" for c in courts]].mean(axis=1)
    d = e.assign(
        genre=np.where(positif, "chant_manque", "fausse_alerte"),
        par=erreur.apply(lambda x: "+".join(c for c in courts if x[c]), axis=1),
        nettete=nettete.where(~positif, 1 - nettete),
    )
    d = d[d["par"] != ""].sort_values("nettete", ascending=False, kind="stable")
    pris: list[str] = []

    def prendre(groupe: pd.DataFrame, n: int, par_point: int) -> None:
        points: dict[str, int] = {}
        for x in groupe.itertuples():
            if n <= 0 or len(pris) >= TOTAL:
                return
            if x.Index in pris or x.recording_id in set(d.loc[pris, "recording_id"]):
                continue
            if points.get(x.point, 0) >= par_point:
                continue
            points[x.point] = points.get(x.point, 0) + 1
            pris.append(x.Index)
            n -= 1

    deux = "+".join(courts)
    for genre in T.CAUSES:
        # 2023 : une station est un seul point d'écoute pour un an ; plus de place par point
        prendre(d[(d["genre"] == genre) & (d["par"] == deux)], COMMUNES,
                PAR_POINT if genre == "fausse_alerte" else 2 * PAR_POINT)  # fmt: skip
        for c in courts:
            prendre(d[(d["genre"] == genre) & (d["par"] == c)], SEULES, PAR_POINT)
    prendre(d[d["par"] == deux], TOTAL, TOTAL)
    prendre(d, TOTAL, TOTAL)
    ordre = np.random.default_rng(C.SEED).permutation(len(pris))
    return d.loc[[pris[i] for i in ordre]].assign(numero=range(1, len(pris) + 1))


def fr(x: float, chiffres: int = 1) -> str:
    return "—" if x != x else f"{x:.{chiffres}f}".replace(".", ",").replace("-", "−")


def dits(x: pd.Series) -> str:
    """Rang de l'extrait pour chaque encodeur, en clair."""
    phrases = []
    for c, nom in NOMS.items():
        cote = "au-dessus" if x[f"{c}_alerte_{T.PRINCIPAL}"] else "au-dessous"
        phrases.append(
            f"{nom} : {cote} du seuil ; plus haut que {round(100 * x[f'{c}_rang'])} % des "
            "extraits sans A. blanci de la campagne"
        )
    return "<br>".join(phrases)


def fiche(x: pd.Series, traces: pd.DataFrame, nom: str) -> str:
    e = html.escape
    etiquette = "A. blanci sûr" if x["y_extrait"] == 1 else "pas d'A. blanci sûr"
    lignes = "".join(
        f"<li>{fr(t.debut)} à {fr(t.fin)} s : {e(ETIQUETTES.get(t.label, t.label))}"
        f"{f' (qualité {e(t.quality)})' if isinstance(t.quality, str) and t.quality else ''}</li>"
        for t in traces.sort_values("debut").itertuples()
    )
    presents = [v for k, v in LIBELLES.items() if x[k] is not pd.NA and bool(x[k])]
    commentaire = x["comment"] if isinstance(x["comment"], str) and x["comment"] else "aucun"
    k = x["numero"]
    return f"""<article id="f{k}" data-id="{e(x.name)}">
<header><h2>n° {k}</h2><label><input type="checkbox" class="vu"> écouté</label></header>
<img loading="lazy" src="images/{nom}.webp" alt="Spectrogrammes de l'extrait n° {k}">
<p class="son"><label>Son entier<br><audio controls preload="none" src="sons/{nom}.flac"></audio>
</label><label>De 3 à 7 kHz seulement<br><audio controls preload="none"
 src="sons/{nom}_filtre.flac"></audio></label></p>
<details><summary>Après l'écoute : l'étiquette, le modèle et les mesures</summary>
<p><b>Étiquette actuelle :</b> {etiquette}. Commentaire : {e(commentaire)}</p>
<ul>{lignes or "<li>rien de tracé</li>"}</ul>
<p><b>Modèles, sans avoir appris cette campagne :</b><br>{dits(x)}</p>
<p><b>Ce qui accompagne cette erreur :</b> {e(" ; ".join(presents) or "aucune des causes")}.</p>
<p class="fin">{e(x["point"])}, {e(x["jour"])} à {int(x["heure"])} h
{round(x["heure"] % 1 * 60):02d}, secondes {fr(x["start_s"])} à {fr(x["end_s"])},
piste {int(x["piste"]) + 1}. Enregistrement {e(x["recording_id"])}.</p></details></article>"""


STYLE = """:root{color-scheme:light dark;--f:#fbfaf7;--c:#fff;--t:#1d2320;--d:#5d6762;--l:#d9d8d0;
--v:#1c6b52}@media(prefers-color-scheme:dark){:root{--f:#141816;--c:#1d2320;--t:#e8ebe8;--d:#a3ada7;
--l:#39423d;--v:#7fd1b1}}*{box-sizing:border-box}body{margin:0;background:var(--f);color:var(--t);
font:16px/1.5 "Segoe UI",system-ui,sans-serif}main{max-width:1180px;margin:auto;padding:24px 16px}
p,li{max-width:80ch}article{background:var(--c);border:1px solid var(--l);border-radius:8px;
padding:14px 16px;margin:16px 0}header{display:flex;justify-content:space-between;
align-items:baseline}h2{margin:0;font-size:1.1rem}img{width:100%;height:auto;display:block}
audio{width:min(420px,100%)}
.son{display:flex;gap:18px;flex-wrap:wrap}summary{cursor:pointer;color:var(--v);font-weight:600}
.fin{color:var(--d);font-size:.88rem}article.fait{opacity:.6}"""
SCRIPT = """const c='erreurs-detecteur:';document.querySelectorAll('article').forEach(a=>{
const b=a.querySelector('.vu'),k=c+a.dataset.id;let v=null;try{v=localStorage.getItem(k)}catch(e){}
const m=()=>a.classList.toggle('fait',b.checked);b.checked=v==='1';m();
b.onchange=()=>{try{localStorage.setItem(k,b.checked?'1':'0')}catch(e){};m()}});"""


def page(fiches: list[str], n_erreurs: int) -> str:
    return f"""<!doctype html><html lang="fr"><meta charset="utf-8">
<meta name="viewport" content="width=device-width"><title>{len(fiches)} erreurs du détecteur</title>
<style>{STYLE}</style><main><h1>{len(fiches)} erreurs du détecteur à réécouter</h1>
<p>Ces extraits de 30 secondes viennent de lot1 et lot2. Au moins un des deux modèles contredit
l'étiquette, sans avoir appris la campagne de l'extrait. Ils ont été choisis parmi
{n_erreurs} erreurs : les plus nettes, avec quelques extraits par point d'écoute au plus.</p>
<p><b>À ouvrir après les deux files de réécoute</b> : 13 des 41 extraits d'entraînement à
réécouter sont aussi ici. La page ne dit pas qui a raison. Écoute d'abord, note ce que tu
entends, puis ouvre « Après l'écoute ». L'ordre est tiré au hasard. Si une étiquette te semble fausse, elle se corrige au poste
d'annotation : cette page n'enregistre que la case « écouté », dans ce navigateur.</p>
<p>Images : de 0 à 12 kHz, puis de 3 à 7 kHz avec le fond retiré, puis 8 secondes de plus près.
Le son est ramené au même niveau maximal pour tous : un extrait faible est donc amplifié.</p>
{"".join(fiches)}</main><script>{SCRIPT}</script></html>"""


def main() -> None:
    import mesures as R  # scripts/reecoutes : même image et même son que la page des réécoutes
    import soundfile as sf
    from scipy.signal import butter, sosfiltfilt

    from kit.core.audio import load_slice
    from kit.core.config import config_path
    from kit.core.locate import RecordingFinder, inventory_audio

    e = pd.read_parquet(E.SORTIE / "erreurs.parquet")
    _, traces = E.lire_tables()
    scores = pd.read_parquet(E.SORTIE / f"scores_{C.ENCODEURS[0]}.parquet")
    scores = scores[scores["role"] == "test"].sort_values("score", ascending=False)
    meilleure = scores.drop_duplicates("extrait_id").set_index("extrait_id")
    choix = choisir(e)
    cfg, con = E.ouvrir()
    chemins = dict(con.execute("SELECT recording_id, path FROM recordings").fetchall())
    trouver = RecordingFinder(
        config_path(cfg, "raw"), cfg["audio"].get("renamed"), inventory_audio(con)
    )
    for d in ("images", "sons"):
        (DOSSIER / d).mkdir(parents=True, exist_ok=True)
    fiches = []
    for cle, x in choix.iterrows():
        tr = traces[traces["extrait_id"] == cle]
        nom = f"{x['numero']:02d}_{x['recording_id']}_{x['start_s']:.0f}"
        image, son = DOSSIER / "images" / f"{nom}.webp", DOSSIER / "sons" / f"{nom}.flac"
        filtre = son.with_stem(f"{nom}_filtre")
        if not (image.exists() and son.exists() and filtre.exists()):
            fichier = trouver(chemins[x["recording_id"]])
            sr = sf.info(str(fichier)).samplerate
            onde = load_slice(
                fichier, round(x["start_s"] * sr), round(x["end_s"] * sr), int(x["piste"])
            )
            surs = tr[tr["label"].isin(C.SURS)]
            w = meilleure.loc[cle]
            centre = float(surs["debut"].iloc[0]) + 2 if len(surs) else w["offset_s"] + 1.5
            # aucun tracé ni note sur l'image : elle ne doit pas donner la réponse
            C.ecrire_atomique(image, lambda t, o=onde, s=sr, x=x, c=centre: t.write_bytes(
                R.dessiner(o, s, x["start_s"], x["start_s"], x["end_s"], [], [],
                           f"n° {x['numero']}", c)))  # fmt: skip
            C.ecrire_atomique(son, lambda t, o=onde, s=sr: t.write_bytes(R.son(o, s)[0]))
            etroit = sosfiltfilt(butter(4, FILTRE_HZ, "bandpass", fs=sr, output="sos"), onde)
            C.ecrire_atomique(filtre, lambda t, o=etroit, s=sr: t.write_bytes(R.son(o, s)[0]))
            print(f"  {x['numero']}/{len(choix)}", flush=True)
        fiches.append(fiche(x, tr, nom))
    faux = pd.concat([
        e[f"{c}_alerte_{T.PRINCIPAL}"].astype(bool) ^ (e["y_extrait"] == 1)
        for c in T.COURTS.values()
    ], axis=1).any(axis=1)  # fmt: skip
    texte = page(fiches, int(faux.sum()))
    C.ecrire_atomique(DOSSIER / "index.html", lambda t: t.write_text(texte, encoding="utf-8"))
    choix.reset_index()[["numero", "extrait_id", "genre", "par", "point", "nettete"]].to_csv(
        DOSSIER / "liste.csv", index=False, encoding="utf-8-sig"
    )
    print(choix.groupby(["genre", "par"]).size())


if __name__ == "__main__":
    main()
