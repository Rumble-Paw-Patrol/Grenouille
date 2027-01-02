"""Guide d'écoute de la pluie : choix des exemples, images, planche d'essai, PDF.

    uv run --no-sync python scripts/guides_ecoute/pluie.py choisir --scores <scores.parquet> \\
        --mesures <mesures_Rain.parquet>   # refait choix.csv (inutile pour refaire les images)
    uv run --no-sync python scripts/guides_ecoute/pluie.py images        # depuis choix.csv
    uv run --no-sync python scripts/guides_ecoute/pluie.py reponses      # reponses.md
    uv run --no-sync python scripts/guides_ecoute/pluie.py pdf           # deux pages, avec Edge
    uv run --no-sync python scripts/guides_ecoute/pluie.py ecouter planche 3

Les sons viennent des jeux publics de `data/external/pluie` (--sons pour un autre dossier). Ils sont
lus, jamais copiés. Les étiquettes sont celles des auteurs : personne ne les a réécoutées ici.

Règle de choix, écrite avant de regarder les images :
- Exemple ordinaire : parmi les fichiers de la classe, celui dont la réponse « Rain » de Perch 2.0
  est la plus proche de la médiane. Exemple difficile : le plus proche du 10e centile pour la pluie
  (Perch la reconnaît mal), du 90e centile pour le reste (Perch le prend pour de la pluie). Les
  exemples se choisissent dans l'ordre d'ORDINAIRES, sans reprendre un lieu déjà montré : celui
  qui est gardé n'est donc pas toujours le plus proche de toute la classe.
- Planche : un fichier tiré au hasard par classe (graine GRAINE), ordre mélangé, sans reprendre un
  lieu déjà montré dans le guide ou la planche (fichiers voisins d'un même enregistrement).

Changé après un premier passage, qui avait montré les images : les sons d'un même auteur d'ESC-50
comptent comme un même lieu (deux sons de gouttes se suivaient) ; quatre cas ajoutés au guide (pluie
ordinaire, pluie et vent, insecte difficile, grillons ordinaires au lieu de difficiles) ; le blanc
des images se règle au-dessus de 500 Hz. Aucun fichier n'a été écarté à cause de son image.

Changé après relecture : l'étiquette « water_drops » d'ESC-50 couvre aussi un caillou lâché dans
l'eau et des éclaboussures. Une goutte n'est gardée que si le titre donné par son auteur parle de
goutte, sans caillou ni éclaboussure (TITRE_GOUTTE, TITRE_AUTRE), et si le fichier n'est pas
complété par du silence (plus d'un cinquième d'échantillons nuls). L'eau d'EDANSA aussi étiquetée
« insecte » est laissée de côté. Le titre d'origine, ou les autres animaux étiquetés, vont dans la
colonne « mention », écrite sous l'image et dans les réponses. La colonne « trous » est, elle,
mesurée ici : les passages entièrement nuls de plus de TROU secondes dans l'extrait montré. Elle
n'écarte aucun fichier.
"""

from __future__ import annotations

import argparse
import io
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd
import soundfile as sf

RACINE = Path(__file__).resolve().parents[2]
GUIDE = RACINE / "documentation" / "guides-ecoute" / "pluie"
SONS = RACINE / "data" / "external" / "pluie"
GRAINE = 20270101
DUREE = 10.0  # secondes montrées, prises au milieu du fichier
HAUT = 10_000  # Hz, comme la vue demandée par le protocole
PLAGE = 50.0  # dB montrés sous le son le plus fort
GRAVE = 500  # Hz : en dessous, un ronflement n'entre pas dans le réglage des couleurs
COLONNES = ["usage", "numero", "classe", "titre", "jeu", "fichier", "lieu", "debut_s", "duree_s",
            "score_perch", "effectif", "licence", "mention", "trous"]  # fmt: skip
NULS = 0.2  # part d'échantillons nuls au-delà de laquelle un fichier est « complété »
TROU = 0.02  # secondes de zéros d'affilée au-delà desquelles on parle d'un trou
TITRE_GOUTTE = re.compile(r"\b(drops?|droplets?|drip|dripping)\b", re.I)
TITRE_AUTRE = re.compile(r"splash|stone|pebble", re.I)
ANIMAUX = {"Bird": "oiseau", "Mam": "mammifère", "Bug": "insecte"}  # colonnes d'EDANSA

CREDIT = {
    "xavier2024": "Xavier et al. 2024, Mamirauá (Brésil), CC BY 4.0",
    "hardrain": "Metcalf et al. 2020 (hardRain), CC BY 4.0",
    "edansa": "Çoban et al. 2022 (EDANSA), Alaska, CC BY 4.0",
    "esc50": "Piczak 2015 (ESC-50)",
}
REPONSE = {
    "pluie_forte_bresil": "pluie forte",
    "pluie_forte_java": "pluie forte",
    "pluie_seule": "pluie, sans vent ni animal ni activité humaine",
    "pluie_vent": "pluie et vent",
    "vent": "vent, sans pluie",
    "eau": "eau, sans pluie, vent ni insecte",
    "insectes": "insecte, sans pluie ni vent",
    "grillons": "grillons",
    "gouttes": "gouttes d'eau",
    "sans_pluie_forte": "« Clear » : sans pluie forte (une pluie faible reste possible)",
}
ANOTER = {
    "pluie_forte_bresil": "`pluie`, qualité `forte`",
    "pluie_forte_java": "`pluie`, qualité `forte`",
    "pluie_seule": "`pluie` ; la qualité se juge à l'oreille, les auteurs ne la donnent pas",
    "pluie_vent": "`pluie` ; le vent ne change rien, l'intensité se juge sur la pluie",
    "vent": "rien pour la cible ; « faux ami », code `vent`",
    "eau": "« faux ami », code `crique` ; `pluie douteuse` si l'on hésite vraiment",
    "insectes": "rien pour la cible ; « faux ami », code `insecte`",
    "grillons": "rien pour la cible ; « faux ami », code `insecte` ; un autre son annoncé par le"
    " titre, comme du vent, se note en plus s'il s'entend",
    "gouttes": "en forêt, des gouttes isolées se notent `pluie`, qualité `egout` ; ici le"
    " titre ne parle ni de pluie ni d'arbres : l'extrait sert à reconnaître le son d'une goutte",
    "sans_pluie_forte": "rien pour la cible si aucune goutte ne s'entend ; `pluie`, qualité"
    " `faible`, si des impacts s'entendent : l'étiquette des auteurs le permet. Elle ne dit rien"
    " des animaux : un insecte entendu se note en plus, « faux ami », code `insecte`",
}
ORDINAIRES = [  # (classe, titre, difficile)
    ("pluie_forte_bresil", "Pluie forte, cas ordinaire", False),
    ("pluie_seule", "Pluie, cas ordinaire", False),
    ("pluie_seule", "Pluie, cas difficile", True),
    ("pluie_vent", "Pluie et vent", False),
    ("vent", "Vent, cas ordinaire", False),
    ("vent", "Vent, cas difficile", True),
    ("eau", "Eau, cas ordinaire", False),
    ("eau", "Eau, cas difficile", True),
    ("insectes", "Insecte, cas ordinaire", False),
    ("insectes", "Insecte, cas difficile", True),
    ("grillons", "Grillons, cas ordinaire", False),
    ("gouttes", "Gouttes d'eau", False),
]
XAVIER = [  # trois fichiers du même micro : tout le jeu, rien à choisir
    ("SMM00894_20230510_223500.wav", "sec", "Sans pluie"),
    ("SMM00894_20230510_224500.wav", "pluie_legere", "Pluie légère"),
    ("SMM00894_20230510_225500.wav", "pluie_forte", "Pluie forte"),
]


# --- Choix ----------------------------------------------------------------------------------------


def au_centile(classe: pd.DataFrame, centile: float, pris: set[str]) -> pd.Series:
    """Le fichier au score le plus proche du centile de la classe, hors des lieux déjà pris ; à
    égalité, le premier par nom."""
    vise = np.quantile(classe["score_perch"], centile / 100)
    t = classe[~classe["lieu"].isin(pris)]
    t = t.assign(ecart=(t["score_perch"] - vise).abs())
    return t.sort_values(["ecart", "fichier"]).iloc[0].drop("ecart")


def licences_esc(texte: str) -> dict[str, tuple[str, str, str]]:
    """{clip : (auteur, licence, titre du son d'origine)} lu dans le fichier LICENSE d'ESC-50."""
    motif = re.compile(r"^- \[(\S+)\.ogg\]: clip derived from (.+) \(http\S*\) by (.+) \[([^\]]+)\]"
                       r"\s*$", re.M)  # fmt: skip
    return {c: (a, lic, titre) for c, titre, a, lic in motif.findall(texte)}


def est_goutte(titre: str) -> bool:
    titre = titre.replace("_", " ")
    return bool(TITRE_GOUTTE.search(titre)) and not TITRE_AUTRE.search(titre)


def part_nulle(fichier: Path) -> float:
    return float((sf.read(fichier, dtype="float32")[0] == 0).mean())


def trous(onde: np.ndarray, sr: int) -> str:
    """« 7 trous, 27 ms au plus » : suites d'échantillons nuls de plus de TROU ; ou ""."""
    bords = np.diff(np.r_[0, (onde == 0).astype(int), 0])
    durees = (np.flatnonzero(bords == -1) - np.flatnonzero(bords == 1)) / sr
    durees = durees[durees > TROU]
    if not len(durees):
        return ""
    s = "s" if len(durees) > 1 else ""
    return f"{len(durees)} trou{s}, {durees.max() * 1000:.0f} ms au plus"


def mention_edansa(ligne: pd.Series) -> str:
    """Les animaux étiquetés par les auteurs en plus de la classe."""
    if ligne["Bio"] != 1:
        return ""
    noms = [nom for c, nom in ANIMAUX.items() if ligne[c] == 1]
    if ligne["classe"] == "insectes":
        noms.remove("insecte")
        return f"étiqueté aussi : {', '.join(noms)}" if noms else ""
    return f"étiqueté aussi : {', '.join(noms) or 'animal, sans précision'}"


def candidats_edansa(labels: pd.DataFrame, presents: set[str]) -> pd.DataFrame:
    """Clips étiquetés sur leurs dix secondes, une classe chacun ; les autres sont laissés."""
    t = labels[labels["Clip Path"].isin(presents) & (labels["Length"] == "00:00:10.000000")].copy()
    sans = (t["Bio"] == 0) & (t["Anth"] == 0)
    pluie, vent, eau = (t[c] == 1 for c in ("Rain", "Wind", "Water"))
    t["classe"] = ""
    t.loc[sans & pluie & ~vent & ~eau, "classe"] = "pluie_seule"
    t.loc[sans & pluie & vent & ~eau, "classe"] = "pluie_vent"
    t.loc[sans & ~pluie & vent & ~eau, "classe"] = "vent"
    t.loc[(t["Anth"] == 0) & ~pluie & ~vent & eau & (t["Bug"] == 0), "classe"] = "eau"
    insecte = (t["Bug"] == 1) & (t["Bird"] == 0) & (t["Anth"] == 0)
    t.loc[insecte & ~pluie & ~vent & ~eau, "classe"] = "insectes"
    t = t[t["classe"] != ""]
    return pd.DataFrame({
        "classe": t["classe"], "jeu": "edansa", "fichier": "edansa/data/" + t["Clip Path"],
        "lieu": "edansa/" + t["Clip Path"].str.split("/").str[:2].str.join("/"),
        "licence": CREDIT["edansa"],
        "mention": [mention_edansa(x) for _, x in t.iterrows()],
    })  # fmt: skip


def candidats_hardrain(manifeste: pd.DataFrame) -> pd.DataFrame:
    """Pluie forte des deux pays, et « Clear » du Brésil (trois enregistreurs)."""
    t = manifeste.copy()
    bresil, forte = t["pays"] == "Brazil", t["etiquette"] == "heavy_rain"
    t["classe"] = np.select(
        [bresil & forte, ~bresil & forte, bresil & ~forte],
        ["pluie_forte_bresil", "pluie_forte_java", "sans_pluie_forte"], "")  # fmt: skip
    t = t[t["classe"] != ""]
    micro = t["chemin"].str.rsplit("/", n=1).str[1].str.extract(r"(B\d+(?:T\d+)?)")[0]
    lieu = np.where(t["pays"] == "Brazil", "Santarém (Brésil)", "Java (Indonésie)")
    return pd.DataFrame({
        "classe": t["classe"], "jeu": "hardrain", "fichier": "hardrain/" + t["chemin"],
        "lieu": "hardrain/" + t["pays"] + "/" + micro.fillna("?"),
        "licence": [CREDIT["hardrain"].replace("(hardRain)", f"(hardRain), {x}") for x in lieu],
    })  # fmt: skip


def candidats_esc(meta: pd.DataFrame, licences: dict[str, tuple[str, str, str]]) -> pd.DataFrame:
    """Grillons et gouttes dont le son d'origine est en CC0 ou CC BY (le jeu entier est en NC)."""
    lignes = []
    noms = {"crickets": "grillons", "water_drops": "gouttes"}
    for m in meta[meta["category"].isin(list(noms))].itertuples():
        auteur, lic, titre = licences.get(m.filename.rsplit("-", 1)[0], ("", "", ""))
        if m.category == "water_drops" and not est_goutte(titre):
            continue
        if lic in ("CC0", "CC-BY"):
            lignes.append({
                "classe": noms[m.category], "jeu": "esc50",
                "fichier": f"esc50/ESC-50-master/audio/{m.filename}",
                "lieu": f"esc50/{auteur}",
                "licence": f"{CREDIT['esc50']}, son {m.src_file} de {auteur} sur Freesound,"
                f" {lic.replace('CC-BY', 'CC BY')}",
                "mention": f"titre : «\u00a0{titre}\u00a0»",
            })  # fmt: skip
    return pd.DataFrame(lignes)


def choisir(candidats: pd.DataFrame, graine: int = GRAINE) -> pd.DataFrame:
    """Exemples du guide (centiles) puis planche (hasard), sans lieu répété entre les deux."""
    effectifs = candidats["classe"].value_counts()
    lignes, pris = [], set()
    for classe, titre, difficile in ORDINAIRES:
        centile = 50 if not difficile else 10 if classe.startswith("pluie") else 90
        r = au_centile(candidats[candidats["classe"] == classe], centile, pris)
        pris.add(r["lieu"])
        lignes.append(r.to_dict() | {"usage": "guide", "titre": titre})
    rng = np.random.default_rng(graine)
    planche = []
    for classe in REPONSE:
        t = candidats[(candidats["classe"] == classe) & ~candidats["lieu"].isin(pris)]
        r = t.sort_values("fichier").iloc[int(rng.integers(len(t)))]
        pris.add(r["lieu"])
        planche.append(r.to_dict() | {"usage": "planche", "titre": ""})
    lignes += [planche[i] for i in rng.permutation(len(planche))]
    sortie = pd.DataFrame(lignes)
    sortie["effectif"] = sortie["classe"].map(effectifs)
    sortie["numero"] = sortie.groupby("usage").cumcount() + 1
    return sortie


def lire_candidats(sons: Path, scores: Path, mesures: Path) -> pd.DataFrame:
    """Tous les fichiers éligibles, avec la réponse « Rain » de Perch déjà calculée.

    Les scores portent un nom refait (`<jeu>-<chemin>`, « _ » et « / » remplacés) : on refait le
    même nom depuis le chemin d'origine."""
    lab = pd.read_csv(sons / "edansa" / "labels.csv")
    presents = set(pd.read_csv(sons / "edansa" / "selection.tsv", sep="\t")["clip"])
    esc = sons / "esc50" / "ESC-50-master"
    t = pd.concat([
        candidats_edansa(lab, presents),
        candidats_hardrain(pd.read_csv(sons / "hardrain" / "manifeste.tsv", sep="\t")),
        candidats_esc(pd.read_csv(esc / "meta" / "esc50.csv"),
                      licences_esc((esc / "LICENSE").read_text(encoding="utf-8"))),
    ]).reset_index(drop=True)  # fmt: skip
    goutte = t["classe"] == "gouttes"
    complete = [f for f in t.loc[goutte, "fichier"] if part_nulle(sons / f) > NULS]
    t = t[~t["fichier"].isin(complete)].copy()
    m = pd.read_parquet(mesures)[["recording_id", "fichier"]].drop_duplicates()
    s = pd.read_parquet(scores).reset_index()[["recording_id", "perch_logit"]]
    par_nom = m.merge(s, on="recording_id").set_index("fichier")["perch_logit"]
    t["score_perch"] = [par_nom.get(nom_refait(f)) for f in t["fichier"]]
    return t.dropna(subset="score_perch").reset_index(drop=True)


def nom_refait(fichier: str) -> str:
    jeu, reste = fichier.split("/", 1)
    if jeu == "hardrain":
        jeu = "hardrain-bresil" if reste.startswith("Brazil") else "hardrain-java"
    reste = re.sub(r"^(data|ESC-50-master)/", "", reste)
    return f"{jeu}-" + re.sub(r"[-_ /]+", "-", reste)


def bornes(duree_fichier: float) -> tuple[float, float]:
    """(début, durée) des dix secondes du milieu, ou du fichier entier s'il est plus court."""
    d = min(DUREE, duree_fichier)
    return round((duree_fichier - d) / 2, 3), round(d, 3)


def commande_choisir(sons: Path, scores: Path, mesures: Path) -> None:
    t = choisir(lire_candidats(sons, scores, mesures))
    x = pd.DataFrame([{
        "usage": "xavier", "numero": i, "classe": c, "titre": titre, "jeu": "xavier2024",
        "fichier": f"xavier2024/{f}", "lieu": "xavier2024/SMM00894", "effectif": 1,
        "licence": CREDIT["xavier2024"],
    } for i, (f, c, titre) in enumerate(XAVIER, 1)])  # fmt: skip
    t = pd.concat([x, t], ignore_index=True)
    b = [bornes(sf.info(sons / f).duration) for f in t["fichier"]]
    t["debut_s"], t["duree_s"] = [a for a, _ in b], [d for _, d in b]
    t["score_perch"] = t["score_perch"].round(2)
    t["mention"] = t["mention"].fillna("")
    t["trous"] = [trous(*extrait(sons, r)) for r in t.itertuples()]
    t[COLONNES].to_csv(GUIDE / "choix.csv", index=False, encoding="utf-8", lineterminator="\n")
    print(t[["usage", "numero", "classe", "fichier", "score_perch", "effectif"]].to_string())


# --- Son et images --------------------------------------------------------------------------------


def extrait(sons: Path, ligne) -> tuple[np.ndarray, int]:
    with sf.SoundFile(sons / ligne.fichier) as f:
        f.seek(round(ligne.debut_s * f.samplerate))
        onde = f.read(round(ligne.duree_s * f.samplerate), dtype="float32", always_2d=True)
        return onde[:, 0], f.samplerate


def spectrogramme_db(onde: np.ndarray, sr: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """(fréquences, temps, dB) jusqu'à HAUT ; fenêtre d'environ 20 ms, la même pour tous."""
    from scipy.signal import spectrogram

    n = 2 ** round(np.log2(sr * 0.02))
    f, t, p = spectrogram(onde, sr, window="hann", nperseg=n, noverlap=n // 2, scaling="spectrum")
    garde = f <= HAUT
    return f[garde], t, 10 * np.log10(p[garde] + 1e-14)


def niveau_db(onde: np.ndarray, sr: int) -> float:
    """Niveau efficace entre GRAVE et HAUT, en dB sous la pleine échelle (sinus plein : -3 dB)."""
    n = len(onde)
    f = np.fft.rfftfreq(n, 1 / sr)
    p = 2 * np.abs(np.fft.rfft(onde - onde.mean())) ** 2 / n**2
    return float(10 * np.log10(p[(f >= GRAVE) & (f <= HAUT)].sum() + 1e-14))


def dessiner(lignes, sons: Path, sortie: Path, colonnes: int, commun: bool, legende: bool) -> None:
    """Une planche d'images. `commun` : même échelle de couleur pour tous (même micro)."""
    import textwrap

    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    sonores = [extrait(sons, r) for r in lignes]
    vues = [spectrogramme_db(*s) for s in sonores]
    niveaux = [niveau_db(*s) for s in sonores]
    hauts = [float(np.quantile(db[f >= GRAVE], 0.999)) for f, _, db in vues]
    if commun:
        hauts = [max(hauts)] * len(hauts)
    rangs = -(-len(lignes) // colonnes)
    fig, axes = plt.subplots(rangs, colonnes, figsize=(9.6, 2.45 * rangs + 0.4), squeeze=False,
                             layout="constrained")  # fmt: skip
    for ax in axes.flat[len(lignes) :]:
        ax.axis("off")
    panneaux = zip(axes.flat, lignes, vues, hauts, strict=False)
    for i, (ax, r, (f, t, db), haut) in enumerate(panneaux):
        im = ax.pcolormesh(t, f / 1000, db - haut, cmap="magma", vmin=-PLAGE, vmax=0,
                           shading="nearest", rasterized=True)  # fmt: skip
        ax.set(
            xlim=(0, DUREE),
            ylim=(0, HAUT / 1000),
            yticks=range(0, 11, 2),
            xticks=range(0, 11, 5 if colonnes > 3 else 2),
        )
        ax.set_facecolor("white")
        ax.tick_params(labelsize=9)
        ax.set_title(r.titre if legende else f"Extrait {r.numero}", loc="left",
                     fontsize=9.5 if colonnes > 3 else 11,
                     fontweight="bold")  # fmt: skip
        ax.text(
            0.02,
            0.97,
            f"niveau {niveaux[i]:.0f} dB".replace("-", "−"),
            va="top",
            fontsize=8,
            transform=ax.transAxes,
            bbox={"fc": "white", "ec": "none", "pad": 1.5},
        )
        source = "\n" + textwrap.fill(r.licence, 120 // colonnes) if legende else ""
        if legende and r.mention:
            source += "\n" + textwrap.fill(r.mention, 120 // colonnes)
        if legende and r.trous:
            source += "\n" + textwrap.fill(r.trous, 120 // colonnes)
        ax.set_xlabel("secondes" + source, fontsize=8.5)
        if i % colonnes == 0:
            ax.set_ylabel("fréquence (kHz)", fontsize=9.5)
        if r.duree_s < DUREE:
            ax.text((r.duree_s + DUREE) / 2, HAUT / 2000, f"fichier de\n{r.duree_s:.0f} s",
                    ha="center", va="center", fontsize=9, color="#52606D")  # fmt: skip
    barre = fig.colorbar(im, ax=axes, fraction=0.025, pad=0.01)
    quoi = "des trois images" if commun else "de chaque image"
    barre.set_label(f"dB sous le plus fort\n{quoi}", fontsize=9)
    barre.ax.tick_params(labelsize=8.5)
    fig.savefig(sortie, dpi=125, facecolor="white")
    plt.close(fig)


def lire_choix(usage: str) -> list:
    t = pd.read_csv(GUIDE / "choix.csv", keep_default_na=False)
    return list(t[t["usage"] == usage].itertuples())


def commande_images(sons: Path) -> None:
    guide = lire_choix("guide")
    dessiner(lire_choix("xavier"), sons, GUIDE / "pluie-meme-micro.png", 3, True, True)
    dessiner([r for r in guide if r.classe.startswith("pluie")], sons,
             GUIDE / "pluie-autres-cas.png", 4, False, True)  # fmt: skip
    dessiner([r for r in guide if not r.classe.startswith("pluie")], sons,
             GUIDE / "faux-amis.png", 4, False, True)  # fmt: skip
    dessiner(lire_choix("planche"), sons, GUIDE / "planche.png", 2, False, False)


# --- Réponses, PDF, écoute ------------------------------------------------------------------------


def texte_reponses(planche: list) -> str:
    lignes = [
        "# Planche d'essai : réponses",
        "",
        "À ouvrir après avoir noté les dix extraits de [planche.md](planche.md). La colonne « selon"
        " les auteurs » recopie l'étiquette publiée avec le son ; personne ne l'a réécoutée pour ce"
        " guide, et elle peut être fausse. La colonne « chez nous » applique le protocole à cette"
        " étiquette. Si votre oreille n'est pas d'accord, gardez votre réponse et notez pourquoi :"
        " c'est un cas à discuter, pas une faute. Les parenthèses donnent ce que les auteurs disent"
        " de plus : un autre son, ou le titre du son d'origine. Noter aussi un autre son qui"
        " s'entend n'est pas une erreur, même si les auteurs ne l'annoncent pas.",
        "",
        "| Extrait | Ce que c'est, selon les auteurs | Ce qu'on noterait chez nous | Source et"
        " licence | Fichier d'origine |",
        "|---|---|---|---|---|",
    ]
    for r in planche:
        nom = r.fichier.rsplit("/", 1)[1]
        plus = f" ({r.mention})" if r.mention else ""
        defaut = ""
        if r.trous:
            defaut = (
                f". Le fichier a aussi {r.trous}, mesurés ici et non annoncés par les auteurs : un"
                " intervalle ne porte qu'un code, celui du son annoncé ; un deuxième intervalle,"
                " code `artefact`, n'est pas une erreur"
            )
        lignes.append(f"| {r.numero} | {REPONSE[r.classe]}{plus} | {ANOTER[r.classe]}{defaut} |"
                      f" {r.licence} | `{nom}` |")  # fmt: skip
    return "\n".join(lignes) + "\n"


def compter_pages(pdf: bytes) -> int:
    return len(re.findall(rb"/Type\s*/Page(?![s\w])", pdf))


STYLE = """@page{size:A4;margin:9mm 11mm}body{font:9.1pt/1.3 "Segoe UI",Arial,sans-serif;
color:#1F2933;
margin:0}h1{font-size:15pt;margin:0 0 3pt}h2{font-size:10.8pt;margin:6pt 0 2pt}p{margin:2.5pt 0}
ul,ol{margin:2pt 0;padding-left:14pt}li{margin:1pt 0}table{border-collapse:collapse;width:100%;
margin:3pt 0}td,th{border-bottom:.5pt solid #CBD2D9;padding:1.6pt 4pt;text-align:left;
vertical-align:top}th{background:#F0F3F5}img{width:90%;max-height:VAR;object-fit:contain;
display:block;margin:2pt auto}code{font-size:8.2pt;background:#F0F3F5;padding:0 2pt}
h2.page{break-before:page}h2,tr,img{break-inside:avoid}"""


def commande_pdf() -> int:
    """guide.md -> guide.pdf par Edge ou Chrome sans fenêtre. Refuse un guide de plus de 2 pages."""
    import markdown

    noms = ("msedge", "google-chrome", "chromium", "chrome")
    fixes = [Path(p) / "Microsoft/Edge/Application/msedge.exe"
             for p in ("C:/Program Files (x86)", "C:/Program Files")]  # fmt: skip
    navigateur = next((shutil.which(n) for n in noms if shutil.which(n)), None) or next(
        (str(p) for p in fixes if p.exists()), None
    )
    if navigateur is None:
        print("Ni Edge ni Chrome : le PDF n'est pas refait.")
        return 1
    corps = markdown.markdown((GUIDE / "guide.md").read_text(encoding="utf-8"),
                              extensions=["tables"])  # fmt: skip
    corps = corps.replace("<h2>Ce qui n'est pas", '<h2 class="page">Ce qui n\'est pas')
    # Un lien relatif deviendrait dans le PDF un chemin de ce poste : on n'en garde que le texte.
    corps = re.sub(r'<a href="(?!http)[^"]*">(.*?)</a>', r"\1", corps)
    page = (f'<!doctype html><html lang="fr"><meta charset="utf-8"><base href="{GUIDE.as_uri()}/">'
            f"<title>Écouter la pluie</title><style>{STYLE.replace('VAR', '100mm')}</style>"
            f"{corps}</html>")  # fmt: skip
    dossier = Path(tempfile.mkdtemp(prefix="guide_pluie_"))
    try:
        (dossier / "guide.html").write_text(page, encoding="utf-8")
        pdf = dossier / "guide.pdf"
        subprocess.run([navigateur, "--headless", "--disable-gpu", "--no-pdf-header-footer",
                        f"--user-data-dir={dossier / 'profil'}", f"--print-to-pdf={pdf}",
                        (dossier / "guide.html").as_uri()],
                       check=True, timeout=400, capture_output=True)  # fmt: skip
        n = compter_pages(pdf.read_bytes())
        print(f"{n} pages")
        if n != 2:
            shutil.copyfile(pdf, GUIDE / "trop-long.pdf")
            return 1
        shutil.copyfile(pdf, GUIDE / "guide.pdf")
    finally:
        shutil.rmtree(dossier, ignore_errors=True)
    return 0


def jouer(onde: np.ndarray, sr: int) -> None:
    """Joue l'extrait depuis la mémoire, au niveau du fichier, sans rien écrire sur le disque."""
    if sys.platform != "win32":
        raise SystemExit("« ecouter » ne marche que sous Windows ; ouvrir le fichier d'origine.")
    import winsound

    tampon = io.BytesIO()
    sf.write(tampon, onde, sr, format="WAV", subtype="PCM_16")
    winsound.PlaySound(tampon.getvalue(), winsound.SND_MEMORY)


def commande_ecouter(sons: Path, usage: str, numero: int) -> int:
    ligne = next((r for r in lire_choix(usage) if r.numero == numero), None)
    if ligne is None:
        print(f"Pas d'extrait {numero} dans « {usage} ».")
        return 2
    print(f"Extrait {numero}, {ligne.duree_s:.0f} s" + (f" : {ligne.titre}" if ligne.titre else ""))
    jouer(*extrait(sons, ligne))
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--sons", type=Path, default=SONS, help="dossier des jeux publics de pluie")
    s = p.add_subparsers(dest="quoi", required=True)
    c = s.add_parser("choisir")
    c.add_argument("--scores", type=Path, required=True)
    c.add_argument("--mesures", type=Path, required=True)
    s.add_parser("images")
    s.add_parser("reponses")
    s.add_parser("pdf")
    e = s.add_parser("ecouter")
    e.add_argument("usage", choices=["xavier", "guide", "planche"])
    e.add_argument("numero", type=int)
    a = p.parse_args(argv)
    if a.quoi == "choisir":
        commande_choisir(a.sons, a.scores, a.mesures)
    elif a.quoi == "images":
        commande_images(a.sons)
    elif a.quoi == "reponses":
        (GUIDE / "reponses.md").write_text(texte_reponses(lire_choix("planche")), "utf-8",
                                           newline="\n")  # fmt: skip
    elif a.quoi == "pdf":
        return commande_pdf()
    else:
        return commande_ecouter(a.sons, a.usage, a.numero)
    return 0


if __name__ == "__main__":
    sys.exit(main())
