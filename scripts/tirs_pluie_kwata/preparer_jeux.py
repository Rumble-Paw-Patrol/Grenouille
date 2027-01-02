"""Jeux annotés publics des détecteurs Gunshot, Rain et Kwata : audio rangé, étiquettes écrites.

Lit les jeux téléchargés dans `data/external/{coups_de_feu,pluie,kwata}/` (lecture seule) et
prépare pour chaque détecteur ce que le clic 1 (`kit <détecteur> pipeline inventaire`) attend :

- l'audio sous `<paths.root>/audio/<jeu>/<site>/<micro>/` (F:, `detecteurs/<Nom>/local.yaml`) :
  lien dur pour un WAV (même volume que data/external, aucune copie), FLAC décodé pour un MP3 (les
  formats inventoriés sont WAV et FLAC). Un M4A, un AAC ou un WMA aussi si ffmpeg est sur la
  machine (`kit.inputs.convertir.external_decoder`) ou si `--decodes <dossier>` en tient le WAV
  (même nom ; `scripts/etude_kwata/decoder_m4a.ps1` les fait sous Windows, sans ffmpeg), sinon
  compté, sauté ;
- une table `detecteurs/<Nom>/annotations_recues/<jeu>.csv` (`fichier, debut, fin, label`),
  importée par le clic 1 comme fichier annoté en entier (`kit/inputs/externes.py`) ;
- la provenance de chaque fichier (`<paths.root>/provenance/<jeu>.csv` : source, empreinte).

Règles (documentation/tirs-pluie-kwata/jeux-importes.md, qui en donne les sources) :
- un jeu public = un dossier `<jeu>` ; site et micro choisis pour que le point (`site/micro`),
  unité des folds de la validation croisée, soit l'unité de fuite du jeu (jour, enregistrement,
  enregistreur, auteur) ; jamais une classe ni un paquet de livraison (corrections du 01/01/2027 :
  « Clear » de hardRain, paquets de HTS-Forest), et deux noms d'un même appareil font un point ;
- nom de fichier refait `<jeu>-<chemin d'origine>`, `_` remplacés par `-` : unique dans tout le
  détecteur (l'inventaire tient deux noms égaux sous deux sites pour un doublon) et hors du motif
  Song Meter (`kit/inputs/ingest.SONGMETER_NAME`), qui prendrait un préfixe pour le micro ;
- étiquettes de clip entier : la cible (`coup_de_feu`, `pluie`, `kwata`) sur toute la durée,
  `<code>_uncertain` pour un doute (écarté de l'apprentissage), `custom_<nom>` pour le fond et
  les sosies (négatifs : `dataset.interval_labels` leur donne y = 0) ;
- doublons de contenu retirés (empreinte BLAKE2 des octets), le premier rencontré gardé ; deux
  copies aux étiquettes différentes (même clip dans pos/ et neg/) sont écartées toutes deux et
  comptées « doublon contradictoire » (S31). De même pour un même son sous deux formes sans perte
  (WAV et FLAC, WAV aux métadonnées réécrites) : mêmes échantillons une fois décodés
  (`doublons_de_son`, S32). Un son réencodé avec perte (MP3 republié à un autre débit), recoupé
  ou rééchantillonné n'a pas les mêmes échantillons : il n'est pas détecté, sauf quand la fiche
  le dit (`copies_d_archive` : extraits du Tierstimmenarchiv, écartés par `Fichier.ecarte`) ;
- deux sources au même nom refait (noms qui ne diffèrent que par _, -, espace, point ou accent)
  : la seconde prend un suffixe `-2`, comptée « collision de nom » (S27). Une destination déjà
  rangée par un passage précédent n'est reprise que si elle tient le même contenu (octets ;
  pour un FLAC décodé, empreinte de la source à la provenance), sinon suffixe suivant : un
  ordre de lecture changé ne met pas l'étiquette d'une source sur l'audio de l'autre ;
- un fichier déjà rangé n'est jamais effacé par un passage à blanc, ni par un passage qui ne
  l'a pas posé (S30) ; ceux qu'un passage précédent a rangés et que celui-ci ne range plus
  (point renommé) sont comptés, à retirer à la main ;
- les clips du Vietnam sont recoupés à 3 s (`DUREES_FIXES`), comme ceux de tout jeu nommé par
  `--duree-fixe <jeu>=<s>` (0 : durées d'origine), quelle que soit leur étiquette (S87 : la durée
  seule y séparait tirs et bruits). La fenêtre gardée tient le moment le plus fort du clip et au
  moins un tiers de sa durée après lui ; sa place est tirée au hasard, rejouable, pour que la
  position du son ne remplace pas la durée comme indice.

Sans `--appliquer`, rien n'est écrit : le script compte ce qu'il ferait.

Jeux d'une autre cible (F46) : `--manifeste <csv> --detecteur <nom ou chemin>` range de la même
façon (lien dur, empreinte, nom refait, tables, provenance) les fichiers d'un manifeste CSV
(`fichier, jeu, site, micro, label`, et facultatifs `debut, fin, base` : `lire_manifeste`).
`--projet <P> --ecrire-manifeste <dossier>` écrit celui d'une recette, comme modèle.

    uv run python scripts/tirs_pluie_kwata/preparer_jeux.py --projet Rain
    uv run python scripts/tirs_pluie_kwata/preparer_jeux.py --projet Tous --appliquer
    uv run python scripts/tirs_pluie_kwata/preparer_jeux.py --projet Kwata --decodes <wav>
    uv run python scripts/tirs_pluie_kwata/preparer_jeux.py --manifeste jeux.csv --detecteur Strix
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import os
import random
import re
import shutil
import sys
import unicodedata
from collections import Counter
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pandas as pd
import soundfile as sf

REPO = Path(__file__).resolve().parents[2]
EXT = REPO / "data" / "external"
GRAINE = 20261207  # tirages (fond de Belize, orages de Savane) rejouables
# Fond de Belize gardé par tir : 35 235 fonds pour 747 tirs (47 par tir) ; 10 suffisent à
# estimer la précision à ±0,01 près et divisent l'encodage et le benchmark des têtes par 4.
BELIZE_FONDS_PAR_TIR = 10
# Orages de Savane : 21 204 extraits de 2 s décalés de 1 s, dans 6 enregistrements ; un sur 10.
SAVANE_ORAGE_PAS = 10
# Durée commune des clips d'un jeu où la durée seule sépare les classes (S87) : au Vietnam, les
# 642 bruits font 3,00 s et les 87 tirs de 3,36 à 6,85 s. Changée par `--duree-fixe`.
DUREES_FIXES = {"Gunshot": {"vietnam": 3.0}}
# Deux noms de hardRain Brésil pour un même enregistreur : aux 79 heures où les deux existent, les
# deux fichiers sont identiques à l'octet près. Le vrai nom n'est pas connu.
HARDRAIN_MEME_ENREGISTREUR = {"B261T8": "B261T8-ou-T9", "B261T9": "B261T8-ou-T9"}
BLOC_S = 0.05  # pas de la recherche du moment le plus fort d'un clip recoupé (`debut_recoupe`)
# Sosies de la pluie dans ESC-50 (bruits d'eau, de crépitement, de souffle, d'insectes).
ESC50_SOSIES = (
    "water_drops",
    "pouring_water",
    "crackling_fire",
    "sea_waves",
    "wind",
    "insects",
    "crickets",
    "toilet_flush",
)
EDANSA_GROUPES = {
    "pluie": "pluie",
    "eau": "custom_eau",
    "vent": "custom_vent",
    "insectes": "custom_insectes",
}


@dataclass
class Fichier:
    """Un fichier source, rangé sous `<jeu>/<site>/<micro>/`, et ses intervalles :
    (début, fin, étiquette), fin None = jusqu'au bout du fichier."""

    src: Path
    jeu: str
    site: str
    micro: str
    lignes: list[tuple[float, float | None, str]] = field(default_factory=list)
    base: Path | None = None  # dossier d'origine du jeu, pour refaire le nom
    ecarte: str | None = None  # pourquoi la recette ne le range pas (compté, jamais rangé)


def slug(texte: str | None) -> str:
    """Nom de dossier ou de fichier sûr : lettres, chiffres et tirets, sans accents. Une valeur
    manquante (None, NaN de pandas, ou son texte « nan », « None ») donne « inconnu » (S29)."""
    if texte is None or (not isinstance(texte, str) and pd.isna(texte)):
        return "inconnu"
    if str(texte).strip().lower() in ("nan", "none", "<na>", "nat"):
        return "inconnu"
    t = unicodedata.normalize("NFKD", str(texte)).encode("ascii", "ignore").decode()
    t = re.sub(r"[^A-Za-z0-9]+", "-", t).strip("-")
    return t or "inconnu"


def entier(label: str) -> list[tuple[float, float | None, str]]:
    return [(0.0, None, label)]


AUDIOMOTH = re.compile(rb"by AudioMoth ([0-9A-Fa-f]{16})")


def serie_audiomoth(src: Path) -> str | None:
    """Numéro de série qu'un AudioMoth écrit dans l'en-tête de son WAV ; None s'il n'y est pas."""
    if src.suffix.lower() != ".wav" or not src.is_file():
        return None
    with src.open("rb") as fh:
        m = AUDIOMOTH.search(fh.read(4096))
    return m.group(1).decode().upper() if m else None


# --- Gunshot -----------------------------------------------------------------------------


def belize() -> Iterator[Fichier]:
    """Katsis et al. 2022 : clips de 4 s, classe par dossier ; point = jour (horodatage hexadécimal
    des 8 premiers caractères du nom), seule unité lisible (ni site ni enregistreur). Un fond
    daté de la même seconde qu'un tir (un autre enregistreur, pendant ce tir) est douteux."""
    base = EXT / "coups_de_feu" / "belize" / "x48cwz364j-3"
    tirs, fonds = [], []
    for f in sorted(base.glob("*/*/*.WAV")):
        if f.stat().st_size == 0:
            continue
        (tirs if f.parent.name.lower() == "gunshot" else fonds).append(f)

    def jour(f: Path) -> str:
        return datetime.fromtimestamp(int(f.name[:8], 16), UTC).strftime("%Y-%m-%d")

    rng = random.Random(GRAINE)
    fonds = sorted(rng.sample(fonds, min(len(fonds), BELIZE_FONDS_PAR_TIR * len(tirs))))
    for f in tirs:
        yield Fichier(f, "belize", "belize", jour(f), entier("coup_de_feu"), base)
    secondes = {f.name[:8].upper() for f in tirs}
    for f in fonds:
        label = "coup_de_feu_uncertain" if f.name[:8].upper() in secondes else "custom_fond"
        yield Fichier(f, "belize", "belize", jour(f), entier(label), base)


def vietnam() -> Iterator[Fichier]:
    """Vu et al. 2024, sous-ensemble « unbalanced » seul (l'autre redistribue les mêmes clips et
    contient 510 tirs du Belize) ; point = enregistrement d'origine (date et heure du nom)."""
    base = EXT / "coups_de_feu" / "vietnam" / "clipsforzenodo" / "imagesvietnamunbalanced_clips"
    for f in sorted(base.glob("*/*/*.wav")):
        parts = f.stem.split("_")
        rec = f"{parts[1]}-{parts[2]}"
        label = "coup_de_feu" if f.parent.name == "gunshot" else "custom_bruit"
        yield Fichier(f, "vietnam", "chu-mom-ray", rec, entier(label), base)


def albufera() -> Iterator[Fichier]:
    """EUSIPCO 2023 : 55 tirs de chasse et 171 fonds de 3 s, un seul enregistreur."""
    base = EXT / "coups_de_feu" / "albufera" / "Audio_test"
    for f in sorted(base.glob("*/*.wav")):
        label = "coup_de_feu" if f.parent.name == "shooting" else "custom_fond"
        yield Fichier(f, "albufera", "albufera", "SMA07394", entier(label), base)


def savane() -> Iterator[Fichier]:
    """Wirén et Nordenram 2025 : tirs par arme et distance (fenêtres de 2 s décalées de 1 s :
    une sur deux, sans recouvrement) ; orages en sosies, un extrait sur 10 par enregistrement.
    Point = séance. Les appareils à 10 et 50 m ont enregistré les mêmes tirs (décalage constant de
    239 à 241 s pour les trois armes), ceux à 150 et 350 m d'autres tirs (124 à 125 s) : deux
    séances, `tirs-pres` et `tirs-loin`, et non douze points. Orages : un point par date écrite
    dans le nom. Arme et distance restent lisibles dans le nom du fichier rangé."""
    base = EXT / "coups_de_feu" / "savane"
    for d in sorted(p for p in base.iterdir() if p.is_dir() and p.name != "storm"):
        fichiers = []
        for f in d.glob("*.wav"):
            m = re.search(r"from_(\d+)s", f.name)
            if m:
                fichiers.append((int(m.group(1)), f))
        dernier = None
        distance = int(re.search(r"(\d+)m$", d.name).group(1))
        site = "tirs-pres" if distance < 100 else "tirs-loin"
        for debut, f in sorted(fichiers):
            if dernier is not None and debut < dernier + 2:
                continue
            dernier = debut
            yield Fichier(f, "savane", site, site, entier("coup_de_feu"), base)
    for f in sorted((base / "storm").glob("*.wav")):
        m = re.match(r"(.+)_segment_(\d+)$", f.stem)
        if m and int(m.group(2)) % SAVANE_ORAGE_PAS == 0:
            date = re.search(r"(\d+)oct", m.group(1))
            site = "orage-" + (f"{date.group(1)}oct" if date else slug(m.group(1)))
            yield Fichier(f, "savane", site, site, entier("custom_orage"), base)


# --- Rain --------------------------------------------------------------------------------


def hardrain(pays: str) -> Iterator[Fichier]:
    """Metcalf et al. 2020 : fichiers de 15 s, `heavy_rain` ou `clear` (manifeste.tsv) ; point =
    enregistreur lu dans le nom. Au Brésil, les fichiers secs s'appellent
    « Clear_<enregistreur>_<date> » : « Clear » est leur classe, pas un lieu."""
    base = EXT / "pluie" / "hardrain"
    man = pd.read_csv(base / "manifeste.tsv", sep="\t")
    jeu = {"Brazil": "hardrain-bresil", "Java": "hardrain-java"}[pays]
    for row in man[man.pays == pays].itertuples():
        f = base / row.chemin
        enregistreur = slug(f.name.removeprefix("Clear_").split("_")[0])
        site = HARDRAIN_MEME_ENREGISTREUR.get(enregistreur, enregistreur)
        label = "pluie" if row.etiquette == "heavy_rain" else "custom_fond"
        yield Fichier(f, jeu, site, site, entier(label), base)


def edansa() -> Iterator[Fichier]:
    """EDANSA (Alaska) : clips de 10 s tirés par `selection.tsv` (pluie, eau, vent, insectes) ;
    point = région-site / enregistreur. Un clip dont l'étiquette couvre moins que sa durée
    (`Length`) garde la fin en `pluie_uncertain`."""
    base = EXT / "pluie" / "edansa"
    sel = pd.read_csv(base / "selection.tsv", sep="\t")
    lab = pd.read_csv(base / "labels.csv").set_index("Clip Path")
    for row in sel.itertuples():
        f = base / "data" / row.clip
        info = lab.loc[row.clip]
        h, m, s = str(info["Length"]).split(":")
        longueur = int(h) * 3600 + int(m) * 60 + float(s)
        rec = re.search(r"S4A\d+", f.name)
        site = f"{info['region']}-{info['Site ID']}"
        label = EDANSA_GROUPES[row.groupe_selection]
        lignes = [(0.0, longueur, label), (longueur, None, "pluie_uncertain")]
        yield Fichier(f, "edansa", site, rec.group(0) if rec else site, lignes, base / "data")


def coarsesoundnet(jeu: str) -> Iterator[Fichier]:
    """BE-Ambient et HTS-Forest (CoarseSoundNet) : clips à étiquettes Anth/Bio/Geo/Sil. Geo = 1
    sans dossier « Rain » (vent, eau, pluie mêlés) : sauté. Point = parcelle (BE-Ambient). Les
    paquets de HTS-Forest sont des lots d'annotation, pas des lieux (les mêmes minutes reviennent
    d'un paquet à l'autre) et rien ne dit l'enregistreur : un seul point."""
    base = EXT / "pluie" / "coarsesoundnet" / jeu
    table = pd.concat([pd.read_csv(base / f"{p}.csv") for p in ("train", "dev", "test")])
    nom = {"BEambient": "beambient", "HTSforest": "htsforest"}[jeu]
    for row in table.drop_duplicates("filename").itertuples():
        f = base / "default" / row.filename
        dossier = row.filename.split("/")[0]
        if dossier == "Rain":
            label = "pluie"
        elif dossier == "Wind":
            label = "custom_vent"
        elif row.Geo:
            continue
        else:
            label = "custom_anthropophonie" if row.Anth else "custom_fond"
        if nom == "beambient":
            site = f"parcelle-{row.plot}"
        else:
            site = "enregistreur-inconnu"
        yield Fichier(f, nom, site, site, entier(label), base / "default")


def esc50() -> Iterator[Fichier]:
    """ESC-50 : `rain` en positif, huit sosies en `custom_<classe>` ; point = pli officiel
    (les extraits d'un même enregistrement Freesound y sont dans le même pli)."""
    base = EXT / "pluie" / "esc50" / "ESC-50-master"
    meta = pd.read_csv(base / "meta" / "esc50.csv")
    for row in meta[meta.category.isin(("rain", *ESC50_SOSIES))].itertuples():
        label = "pluie" if row.category == "rain" else f"custom_{row.category}"
        pli = f"pli-{row.fold}"
        yield Fichier(base / "audio" / row.filename, "esc50", "esc50", pli, entier(label), base)


def xavier() -> Iterator[Fichier]:
    """Xavier et al. 2024 (Mamirauá) : trois minutes d'exemple, sans pluie, légère, forte."""
    base = EXT / "pluie" / "xavier2024"
    for f in sorted(base.glob("*.wav")):
        label = "custom_fond" if f.stem.endswith("223500") else "pluie"
        yield Fichier(f, "xavier2024", "mamiraua", "SMM00894", entier(label), base)


# --- Kwata -------------------------------------------------------------------------------


def label_primate(espece: str, lieu: str = "") -> str:
    """Ateles (tout le genre : seul A. paniscus vit en Guyane) → kwata ; autre genre →
    custom_<genre>. Les Ateles de Dresde (espèce douteuse, rapport du 07/12) → kwata_uncertain."""
    genre = espece.split()[0].lower()
    if genre == "ateles":
        return "kwata_uncertain" if "Dresden" in lieu else "kwata"
    return f"custom_{genre}"


INAT = ("inat_ateles_paniscus", "inat_ateles", "inat_confusions", "obsorg_alouatta_macconnelli")


def points_d_auteurs() -> dict[Path, tuple[str, str]]:
    """{son : (pays, auteur)} de tous les dossiers d'iNaturalist et d'observation.org. Une fiche
    sans pays prend celui de l'auteur s'il n'en a qu'un. Deux comptes dont des sons portent le
    même numéro d'AudioMoth font un seul point, le premier par ordre alphabétique : mêmes
    appareils, donc pas indépendants."""
    lots = []
    for dossier in INAT:
        table = EXT / "kwata" / dossier / "observations.csv"
        if table.is_file():
            obs = pd.read_csv(table).dropna(subset=["fichier_local"])
            lots += [(table.parent / r.fichier_local, r.pays, slug(r.auteur))
                     for r in obs.itertuples()]  # fmt: skip
    pays_de: dict[str, set[str]] = {}
    for _, pays, auteur in lots:
        if slug(pays) != "inconnu":
            pays_de.setdefault(auteur, set()).add(slug(pays))
    points, appareils = {}, {}
    for src, pays, auteur in lots:
        connus = pays_de.get(auteur, set())
        if slug(pays) == "inconnu" and len(connus) == 1:
            pays = next(iter(connus))
        points[src] = (slug(pays), auteur)
        if serie := serie_audiomoth(src):
            appareils.setdefault(serie, set()).add(points[src])
    for serie in sorted(appareils):
        # relus à chaque appareil : un point peut déjà avoir été réuni à un autre
        lies = appareils[serie]
        garde = min(lies)
        points = {src: garde if p in lies else p for src, p in points.items()}
        appareils = {k: {garde if p in lies else p for p in v} for k, v in appareils.items()}
    return points


def inat(dossier: str) -> Iterator[Fichier]:
    """iNaturalist et observation.org : un son par observation ; point = pays / auteur
    (`points_d_auteurs`)."""
    base = EXT / "kwata" / dossier
    obs = pd.read_csv(base / "observations.csv")
    points = points_d_auteurs()
    jeu = "observation-org" if dossier.startswith("obsorg") else "inaturalist"
    for row in obs.dropna(subset=["fichier_local"]).itertuples():
        f = base / row.fichier_local
        yield Fichier(f, jeu, *points[f], entier(label_primate(row.espece)), base)


_ORIGINAL = re.compile(r"Original:.*?([VS])_?(\d+)_(\d+)")
_PRISE = re.compile(r"_([VS])_(\d+)_(\d+)(?:_|$)")


def copies_d_archive(fiches: pd.DataFrame) -> dict[str, str]:
    """{cote d'un extrait monté du Tierstimmenarchiv : cote de son original}, quand l'original
    que nomme sa fiche (« Mastered Recording - Original: B: V1803_19_Pos_24_20 ») est aussi dans
    le jeu (« TSA:Ateles_geoffroyi_V_1803_19_1 »)."""

    def prise(m: re.Match | None) -> tuple[str, int, int] | None:
        return (m.group(1), int(m.group(2)), int(m.group(3))) if m else None

    originaux: dict[tuple[str, int, int], str] = {}
    for uid in fiches["uid"]:
        if p := prise(_PRISE.search(str(uid))):
            originaux.setdefault(p, str(uid))
    if "notes" not in fiches:
        return {}
    lus = {str(u): prise(_ORIGINAL.search(str(n))) for u, n in zip(fiches["uid"], fiches["notes"],
                                                                 strict=True)}  # fmt: skip
    return {u: originaux[p] for u, p in lus.items() if p in originaux and originaux[p] != u}


def tierstimmenarchiv() -> Iterator[Fichier]:
    """Tierstimmenarchiv (Berlin) : enregistrements de zoo ; point = zoo / bande (V_2119…). Fiche
    sans lieu : point « lieu-inconnu-<auteur> », pour garder ensemble une même séance (S29 : ces
    fiches allaient sous nan/nan). Un extrait monté dont la bande d'origine est dans le jeu
    (`copies_d_archive`) est écarté, au point de cette bande et douteux : compté deux fois
    sinon, et parfois positif quand l'original est douteux (Dresde)."""
    base = EXT / "kwata" / "tierstimmenarchiv"
    fiches = pd.read_csv(base / "fiches.csv")
    copies = copies_d_archive(fiches)
    sortis = {}
    for row in fiches.itertuples():
        lieu = "" if pd.isna(row.lieu) else str(row.lieu)
        bande = re.search(r"_([VS]_\d+)_", str(row.uid))
        if lieu.strip():
            site = slug(lieu.split(";")[0])
        else:
            auteur = getattr(row, "author", None)
            site = "lieu-inconnu" + ("" if slug(auteur) == "inconnu" else "-" + slug(auteur))
        micro = bande.group(1) if bande else site
        lignes = entier(label_primate(row.espece, lieu))
        sortis[str(row.uid)] = Fichier(
            base / row.fichier_local, "tierstimmenarchiv", site, micro, lignes, base
        )
    for uid, f in sortis.items():
        if uid in copies:
            original = sortis[copies[uid]]
            f.site, f.micro, f.lignes = original.site, original.micro, entier("kwata_uncertain")
            f.ecarte = "extrait d'une bande déjà dans le jeu"
        yield f


def sauim() -> Iterator[Fichier]:
    """Sauim (Manaus) : Saguinus bicolor et fond, hors aire des Ateles. Trois lieux d'après la
    fiche : `Sauim.wav` vient du Bosque da Ciência, les fichiers « Mindu » du parc do Mindú ;
    celui de `Background.wav` n'est pas donné."""
    base = EXT / "kwata" / "sauim" / "records"
    for f in sorted(base.rglob("*.wav")):
        label = "custom_fond" if f.stem == "Background" else "custom_saguinus"
        lieu = {"Background": "manaus-lieu-inconnu", "Sauim": "manaus-bosque-da-ciencia"}
        yield Fichier(f, "sauim", lieu.get(f.stem, "manaus-mindu"), "sauim", entier(label), base)


PROJETS: dict[str, list[Callable[[], Iterator[Fichier]]]] = {
    "Gunshot": [belize, vietnam, albufera, savane],
    "Rain": [
        lambda: hardrain("Brazil"),
        lambda: hardrain("Java"),
        edansa,
        lambda: coarsesoundnet("BEambient"),
        lambda: coarsesoundnet("HTSforest"),
        esc50,
        xavier,
    ],
    "Kwata": [
        lambda: inat("inat_ateles_paniscus"),
        lambda: inat("inat_ateles"),
        lambda: inat("inat_confusions"),
        lambda: inat("obsorg_alouatta_macconnelli"),
        tierstimmenarchiv,
        sauim,
    ],
}


# --- Rangement ---------------------------------------------------------------------------


def empreinte(path: Path) -> str:
    h = hashlib.blake2b(digest_size=16)
    with path.open("rb") as fh:
        for bloc in iter(lambda: fh.read(1 << 20), b""):
            h.update(bloc)
    return h.hexdigest()


def empreinte_signal(path: Path) -> str:
    """Empreinte du son décodé, sans son format ni ses métadonnées : échantillons en 32 bits
    entiers (un WAV 16 bits et le FLAC qu'on en tire donnent les mêmes)."""
    h = hashlib.blake2b(digest_size=16)
    with sf.SoundFile(path) as f:
        for bloc in f.blocks(blocksize=1 << 16, dtype="int32", always_2d=True):
            h.update(bloc.tobytes())
    return h.hexdigest()


def doublons_de_son(
    retenus: list[tuple[Fichier, str]], bilan: Counter
) -> list[tuple[Fichier, str]]:
    """S32 : retire de `retenus` (fichier, empreinte des octets) les mêmes sons sous d'autres
    octets : l'un appris dans un jeu, l'autre noté dans un autre, la mesure « jeu tenu à l'écart »
    serait faussée. Le premier rencontré est gardé ; étiquettes différentes : les deux écartés
    (S31). Seuls les fichiers de mêmes durée, f_e et nombre de pistes sont décodés."""
    pareils: dict[tuple[int, int, int], list[int]] = {}
    for i, (f, _) in enumerate(retenus):
        try:
            info = sf.info(f.src)
        except sf.LibsndfileError:  # compté « illisible » au rangement
            continue
        pareils.setdefault((info.frames, info.samplerate, info.channels), []).append(i)
    ecartes: set[int] = set()
    for rangs in pareils.values():
        if len(rangs) < 2:
            continue
        premier: dict[str, int] = {}
        for i in rangs:
            f = retenus[i][0]
            try:
                son = empreinte_signal(f.src)
            except sf.LibsndfileError:
                continue
            j = premier.setdefault(son, i)
            if j == i:
                continue
            autre = retenus[j][0]
            ecartes.add(i)
            if {lab for *_, lab in f.lignes} == {lab for *_, lab in autre.lignes}:
                bilan[f"{f.jeu} : même son que {autre.jeu}, autres octets"] += 1
                continue
            bilan[f"{f.jeu} : même son que {autre.jeu}, étiquettes contradictoires (écartés)"] += 1
            if j not in ecartes:
                ecartes.add(j)
                bilan[f"{autre.jeu} : doublon contradictoire (premier rencontré, écarté)"] += 1
    return [r for i, r in enumerate(retenus) if i not in ecartes]


def nom_cible(f: Fichier) -> str:
    rel = f.src.relative_to(f.base) if f.base else Path(f.src.name)
    return slug(f"{f.jeu}-{rel.with_suffix('').as_posix()}")


def par_ffmpeg(src: Path) -> bool:
    """Vrai pour un format que seul ffmpeg décode : M4A, AAC, WMA… (ceux de `kit … convertir`)."""
    from kit.inputs.convertir import UNREADABLE_SUFFIXES

    return src.suffix.lower() in UNREADABLE_SUFFIXES


def a_decoder(src: Path) -> bool:
    """Vrai pour un format décodé et rangé en FLAC : MP3, ou `par_ffmpeg` ; les autres sont
    rangés tels quels (lien dur)."""
    return src.suffix.lower() == ".mp3" or par_ffmpeg(src)


def deja_decode(src: Path, decodes: Path | None) -> Path | None:
    """WAV d'une source que seul ffmpeg lit, décodée d'avance dans `decodes` sous le même nom ;
    None s'il n'y est pas."""
    wav = decodes / f"{src.stem}.wav" if decodes and par_ffmpeg(src) else None
    return wav if wav and wav.is_file() else None


def lire_son(src: Path, decodes: Path | None = None) -> tuple[np.ndarray, int]:
    """(échantillons, f_e) d'une source entière ; un M4A, un AAC ou un WMA (`par_ffmpeg`) est
    lu dans `decodes` (`deja_decode`), sinon décodé par ffmpeg (`ValueError` s'il échoue)."""
    if wav := deja_decode(src, decodes):
        return sf.read(wav, always_2d=True)
    if par_ffmpeg(src):
        from kit.inputs.convertir import decode_external

        return decode_external(src)
    return sf.read(src, always_2d=True)


def debut_recoupe(son: np.ndarray, sr: int, duree: float, graine: str) -> int:
    """Premier échantillon d'une fenêtre de `duree` secondes d'un clip plus long (S87) : elle
    tient le bloc de `BLOC_S` le plus fort et, si le clip le permet, un tiers de sa durée après
    lui (la queue d'un tir) ; tirée au hasard parmi celles-là, la même pour une même `graine`."""
    n, pas = round(duree * sr), max(1, round(BLOC_S * sr))
    energie = np.add.reduceat((son**2).mean(axis=1), np.arange(0, len(son), pas))
    fort = int(energie.argmax()) * pas
    haut = min(fort, len(son) - n)
    bas = min(max(0, fort + pas + n // 3 - n), haut)
    return random.Random(graine).randint(bas, haut)


def a_recouper(
    f: Fichier, duree: float, bilan: Counter, decodes: Path | None = None
) -> bool:
    """Vrai si le clip dépasse `duree` et porte son étiquette d'un bout à l'autre ; compte ce
    que la durée fixe ne peut pas égaliser : clip plus court, intervalles datés (gardé entier,
    leurs bornes ne vaudraient plus)."""
    try:
        if par_ffmpeg(f.src):
            son, sr = lire_son(f.src, decodes)
            frames = len(son)
        else:
            info = sf.info(f.src)
            frames, sr = info.frames, info.samplerate
    except (sf.LibsndfileError, ValueError):  # compté « illisible » au rangement
        return False
    ecart = frames - round(duree * sr)
    if ecart < 0:
        bilan[f"{f.jeu} : plus courts que {duree:g} s (gardés tels quels)"] += 1
    if ecart <= 0:
        return False
    if any(debut > 0 or fin is not None for debut, fin, _ in f.lignes):
        bilan[f"{f.jeu} : intervalles datés, pas recoupés à {duree:g} s"] += 1
        return False
    bilan[f"{f.jeu} : recoupés à {duree:g} s"] += 1
    return True


def poser(
    src: Path,
    dest: Path,
    recoupe: tuple[float, str] | None = None,
    decodes: Path | None = None,
) -> float:
    """Range `src` en `dest` (lien dur, copie à défaut ; `a_decoder` et clip recoupé, `recoupe`
    = (durée, graine) : FLAC) ; rend la durée."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    if recoupe is not None or a_decoder(src):
        if not dest.exists():
            data, sr = lire_son(src, decodes)
            subtype = "PCM_16"
            if recoupe is not None:
                debut = debut_recoupe(data, sr, *recoupe)
                data = data[debut : debut + round(recoupe[0] * sr)]
                if not a_decoder(src) and sf.info(src).subtype != "PCM_16":
                    subtype = "PCM_24"
            sf.write(dest, data, sr, format="FLAC", subtype=subtype)
    elif not dest.exists():
        try:
            os.link(src.resolve(), dest)
        except OSError:
            shutil.copy2(src, dest)
    info = sf.info(dest)
    return info.frames / info.samplerate


def provenance_rangee(chemin: Path) -> dict[str, str]:
    """Empreinte de la source de chaque fichier rangé par un passage précédent
    (`provenance/<jeu>.csv`), clé : chemin rangé en minuscules ; vide sans provenance."""
    if not chemin.is_file():
        return {}
    with chemin.open(newline="", encoding="utf-8") as fh:
        return {row["fichier"].lower(): row["blake2b"] for row in csv.DictReader(fh)}


def destination_libre(
    src: Path, h: str, dest: Path, h_rangee: str | None, decode: bool = False
) -> bool:
    """Vrai si `dest` est libre pour la source `src` (empreinte `h`) : absente, ou déjà rangée
    avec le même contenu. S27 entre deux passages : `poser()` ne réécrit pas une destination
    qui existe ; si l'ordre de lecture change, elle peut tenir l'audio d'une autre source au
    même nom refait. Lien dur ou copie : octets comparés. FLAC décodé (`decode` : MP3, M4A, clip
    recoupé) : empreinte de sa source à la provenance (`h_rangee`) ; sans provenance, contenu
    invérifiable : pas libre."""
    if not dest.exists():
        return True
    if decode:
        return h_rangee == h
    try:
        if dest.samefile(src):
            return True
    except OSError:
        pass
    return empreinte(dest) == h


def source_citee(src: Path) -> str:
    """Source écrite à la provenance : relative à `data/external` si elle y est, sinon son
    chemin absolu (jeu d'un manifeste rangé ailleurs, F46)."""
    try:
        return src.resolve().relative_to(EXT.resolve()).as_posix()
    except ValueError:
        return src.resolve().as_posix()


def lire_manifeste(chemin: Path) -> list[Fichier]:
    """Fichiers d'un manifeste CSV (F46 : jeu public d'une autre cible, sans recette dans ce
    script). Colonnes : `fichier` (chemin de la source, absolu ou relatif au dossier du
    manifeste), `jeu`, `site`, `micro`, `label` ; facultatives : `debut` et `fin` (secondes ;
    vides : tout le fichier ; plusieurs lignes d'un même fichier = plusieurs intervalles) et
    `base` (dossier d'origine du jeu, dont le chemin relatif refait le nom ; vide : le nom seul
    du fichier). Un même fichier doit garder le même jeu, site et micro sur toutes ses lignes."""
    table = pd.read_csv(chemin, dtype=str, keep_default_na=False)
    manquent = [c for c in ("fichier", "jeu", "site", "micro", "label") if c not in table.columns]
    if manquent:
        raise SystemExit(f"{chemin} : colonnes absentes : {', '.join(manquent)}")
    racine = chemin.resolve().parent
    fichiers: dict[str, Fichier] = {}
    for row in table.itertuples(index=False):
        src = Path(row.fichier)
        src = src if src.is_absolute() else racine / src
        base = str(getattr(row, "base", "") or "")
        base_p = (Path(base) if Path(base).is_absolute() else racine / base) if base else None
        f = fichiers.setdefault(
            str(src), Fichier(src, slug(row.jeu), row.site, row.micro, [], base_p)
        )
        if (f.jeu, f.site, f.micro) != (slug(row.jeu), row.site, row.micro):
            raise SystemExit(f"{chemin} : {row.fichier} a deux jeux, sites ou micros")
        debut = float(getattr(row, "debut", "") or 0.0)
        fin_txt = str(getattr(row, "fin", "") or "")
        f.lignes.append((debut, float(fin_txt) if fin_txt else None, row.label))
    return list(fichiers.values())


def ecrire_manifeste(fichiers: Iterable[Fichier], chemin: Path) -> int:
    """Manifeste CSV d'une recette (`lire_manifeste` le relit) : une ligne par intervalle.
    Rend le nombre de fichiers."""
    lignes, n = [], 0
    for f in fichiers:
        if f.ecarte:
            continue
        n += 1
        for debut, fin, label in f.lignes:
            lignes.append(
                {
                    "fichier": f.src.resolve().as_posix(),
                    "jeu": f.jeu,
                    "site": f.site,
                    "micro": f.micro,
                    "label": label,
                    "debut": f"{debut:g}",
                    "fin": "" if fin is None else f"{fin:g}",
                    "base": f.base.resolve().as_posix() if f.base else "",
                }
            )
    chemin.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(lignes).to_csv(chemin, index=False)
    return n


def preparer(
    projet: str,
    appliquer: bool,
    fichiers: Iterable[Fichier] | None = None,
    durees: dict[str, float] | None = None,
    decodes: Path | None = None,
) -> Counter:
    """Range les fichiers de la recette du détecteur `projet` (`PROJETS`), ou `fichiers` (un
    manifeste, F46), et écrit ses tables. `durees` : {jeu: durée fixe en s} (`--duree-fixe`,
    S87). `decodes` : dossier des WAV déjà décodés (`--decodes`). Rend le bilan (compteur)."""
    sys.path.insert(0, str(REPO))
    from kit.core import detecteurs

    dossier = detecteurs.detector_dir(projet)
    os.environ["KIT_DETECTEUR"] = str(dossier)
    from kit.core.config import config_path, load_config, paths_root
    from kit.inputs.convertir import external_decoder

    ffmpeg = external_decoder() is not None
    cfg = load_config(None, dossier)
    audio = config_path(cfg, "raw")
    prov_dir = paths_root(cfg) / "provenance"
    recues = dossier / "annotations_recues"
    if fichiers is None:
        fichiers = (f for source in PROJETS[projet] for f in source())
    bilan: Counter = Counter()
    # 1. Empreintes : doublons de contenu retirés, le premier gardé ; deux copies aux
    # étiquettes différentes (pos/ et neg/, classe corrigée) écartées toutes deux (S31). Puis
    # les mêmes sons sous d'autres octets (S32).
    retenus: list[tuple[Fichier, str]] = []
    premier: dict[str, tuple[Fichier, frozenset[str]]] = {}
    contradictoires: set[str] = set()
    for f in fichiers:
        if f.ecarte:
            bilan[f"{f.jeu} : {f.ecarte} (écarté)"] += 1
            continue
        ext = f.src.suffix.lower()
        if par_ffmpeg(f.src) and not ffmpeg and not deja_decode(f.src, decodes):
            bilan[f"{f.jeu} : {ext[1:]} sauté (sans ffmpeg)"] += 1
            continue
        if not f.src.exists() or f.src.stat().st_size == 0:
            bilan[f"{f.jeu} : introuvable ou vide"] += 1
            continue
        h = empreinte(f.src)
        etiquettes = frozenset(label for _, _, label in f.lignes)
        if h in premier:
            autre, siennes = premier[h]
            if siennes != etiquettes:
                contradictoires.add(h)
                bilan[f"{f.jeu} : doublon contradictoire de {autre.jeu} (écartés)"] += 1
            else:
                bilan[f"{f.jeu} : doublon de {autre.jeu}"] += 1
            continue
        premier[h] = (f, etiquettes)
        retenus.append((f, h))
    for h in contradictoires:
        bilan[f"{premier[h][0].jeu} : doublon contradictoire (premier rencontré, écarté)"] += 1
    retenus = [(f, h) for f, h in retenus if h not in contradictoires]
    retenus = doublons_de_son(retenus, bilan)

    # 2. Rangement. Une destination déjà prise par une autre source (noms qui ne diffèrent
    # que par _, -, espace, point, accent) reçoit un suffixe (S27) : prise dans ce passage, ou
    # rangée par un passage précédent avec un autre contenu (`destination_libre`).
    prises: dict[str, str] = {}
    anciennes: dict[str, dict[str, str]] = {}
    par_jeu: dict[str, list[tuple[str, float, float, str]]] = {}
    prov: dict[str, list[tuple[str, str, str]]] = {}
    for f, h in retenus:
        fixe = (durees or {}).get(f.jeu)
        recoupe = (fixe, f"{GRAINE}:{h}") if fixe and a_recouper(f, fixe, bilan, decodes) else None
        decode = recoupe is not None or a_decoder(f.src)
        suffixe = ".flac" if decode else ".wav"
        dossier_rel = f"{f.jeu}/{slug(f.site)}/{slug(f.micro)}"
        nom = nom_cible(f) + (f"-{slug(f'{fixe:g}')}s" if recoupe else "")
        if f.jeu not in anciennes:
            anciennes[f.jeu] = provenance_rangee(prov_dir / f"{f.jeu}.csv")
        rel, k = f"{dossier_rel}/{nom}{suffixe}", 1
        while rel.lower() in prises or not destination_libre(
            f.src, h, audio / rel, anciennes[f.jeu].get(rel.lower()), decode
        ):  # Windows : casse ignorée
            k += 1
            rel = f"{dossier_rel}/{nom}-{k}{suffixe}"
        if k > 1:
            bilan[f"{f.jeu} : collision de nom (suffixe -<n>)"] += 1
        prises[rel.lower()] = h
        dest = audio / rel
        existait = dest.exists()
        try:
            if appliquer:
                duree = poser(f.src, dest, recoupe, decodes)
            elif recoupe:
                duree = recoupe[0]
            elif par_ffmpeg(f.src):
                son, sr = lire_son(f.src, decodes)
                duree = len(son) / sr
            else:
                info = sf.info(f.src)
                duree = info.frames / info.samplerate
        except (sf.LibsndfileError, ValueError):  # ex. de l'AAC sous l'extension .mp3
            bilan[f"{f.jeu} : illisible"] += 1
            if appliquer and not existait:  # S30 : seulement ce que ce passage a posé
                dest.unlink(missing_ok=True)
            continue
        for debut, fin, label in f.lignes:
            fin = duree if fin is None else min(fin, duree)
            if fin - debut > 1e-3:
                par_jeu.setdefault(f.jeu, []).append((rel, debut, fin, label))
                bilan[f"{f.jeu} : {label}"] += 1
        bilan[f"{f.jeu} : fichiers"] += 1
        bilan[f"{f.jeu} : secondes"] += round(duree)
        prov.setdefault(f.jeu, []).append((rel, source_citee(f.src), h))
    # Fichiers rangés par un passage précédent sous un jeu de ce passage, qu'il ne range plus
    # (point renommé, suffixe de collision) : comptés, jamais effacés ; l'inventaire les verrait.
    for jeu in sorted({f.jeu for f, _ in retenus}):
        if (audio / jeu).is_dir():
            anciens = [
                p for p in (audio / jeu).rglob("*")
                if p.is_file() and p.relative_to(audio).as_posix().lower() not in prises
            ]  # fmt: skip
            if anciens:
                bilan[f"{jeu} : rangés hors de ce passage (à retirer à la main)"] += len(anciens)
    if appliquer:
        prov_dir.mkdir(parents=True, exist_ok=True)
        recues.mkdir(parents=True, exist_ok=True)
        for jeu, lignes in par_jeu.items():
            with (recues / f"{jeu}.csv").open("w", newline="", encoding="utf-8") as fh:
                w = csv.writer(fh)
                w.writerow(["fichier", "debut", "fin", "label"])
                w.writerows((r, f"{a:.3f}", f"{b:.3f}", lab) for r, a, b, lab in lignes)
        for jeu, lignes in prov.items():
            with (prov_dir / f"{jeu}.csv").open("w", newline="", encoding="utf-8") as fh:
                w = csv.writer(fh)
                w.writerow(["fichier", "source", "blake2b"])
                w.writerows(lignes)
    return bilan


def lire_durees(valeurs: Iterable[str]) -> dict[str, float]:
    """{jeu: durée en s} des options `--duree-fixe <jeu>=<s>` ; `ValueError` si l'une est mal
    écrite (moins de 0,5 s compris). 0 : durées d'origine, défaut de `DUREES_FIXES` annulé."""
    durees = {}
    for valeur in valeurs:
        jeu, _, duree = valeur.partition("=")
        try:
            durees[jeu] = float(duree.replace(",", "."))
        except ValueError:
            durees[jeu] = -1.0
        if not jeu or not (durees[jeu] == 0 or 0.5 <= durees[jeu] < float("inf")):
            raise ValueError(f"{valeur!r} : attendu <jeu>=<secondes>, 0,5 s au moins")
    return durees


def main(argv: list[str] | None = None) -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    quoi = ap.add_mutually_exclusive_group(required=True)
    quoi.add_argument("--projet", choices=[*PROJETS, "Tous"], help="recette d'un des détecteurs")
    quoi.add_argument(
        "--manifeste", type=Path,
        help="CSV fichier, jeu, site, micro, label [, debut, fin, base] : jeux d'un autre "
        "détecteur (avec --detecteur)",
    )  # fmt: skip
    ap.add_argument("--detecteur", help="détecteur (nom ou chemin) du manifeste")
    ap.add_argument(
        "--ecrire-manifeste", type=Path,
        help="avec --projet : écrire le manifeste de la recette dans ce dossier "
        "(<projet>.csv), sans rien ranger",
    )  # fmt: skip
    ap.add_argument(
        "--duree-fixe", action="append", default=[], metavar="JEU=SECONDES",
        help="recouper à cette durée les clips plus longs du jeu (répétable), quand la durée "
        "seule sépare la cible du fond ; défaut : vietnam=3 ; 0 : durées d'origine",
    )  # fmt: skip
    ap.add_argument(
        "--decodes", type=Path, metavar="DOSSIER",
        help="dossier des WAV décodés d'avance (M4A, AAC, WMA), un par source, sous le même nom",
    )  # fmt: skip
    ap.add_argument("--appliquer", action="store_true", help="écrire (sinon : compter)")
    args = ap.parse_args(argv)
    try:
        durees = lire_durees(args.duree_fixe)
    except ValueError as exc:
        ap.error(f"--duree-fixe {exc}")
    if args.decodes and not args.decodes.is_dir():
        ap.error(f"--decodes : dossier introuvable : {args.decodes}")
    if args.manifeste:
        if not args.detecteur:
            ap.error("--manifeste demande --detecteur")
        travaux = [(args.detecteur, lire_manifeste(args.manifeste))]
    else:
        projets = list(PROJETS) if args.projet == "Tous" else [args.projet]
        if args.ecrire_manifeste:
            for projet in projets:
                chemin = args.ecrire_manifeste / f"{projet}.csv"
                n = ecrire_manifeste((f for s in PROJETS[projet] for f in s()), chemin)
                print(f"{chemin} : {n} fichiers")
            return
        travaux = [(projet, None) for projet in projets]
    for projet, fichiers in travaux:
        fixes = (DUREES_FIXES.get(projet, {}) if fichiers is None else {}) | durees
        bilan = preparer(projet, args.appliquer, fichiers, fixes, args.decodes)
        connus = {cle.split(" : ")[0] for cle in bilan}
        for jeu in sorted(set(durees) - connus):
            print(f"--duree-fixe : aucun fichier du jeu {jeu} dans {projet}", file=sys.stderr)
        print(f"\n## {projet}{'' if args.appliquer else ' (à blanc)'}")
        for cle in sorted(bilan):
            print(f"{cle} : {bilan[cle]}")


if __name__ == "__main__":
    main()
