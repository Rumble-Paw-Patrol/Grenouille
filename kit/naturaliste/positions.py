"""La table des positions des points d'écoute, `positions.csv` dans le dossier de l'application.

Colonnes : `jeu, site, enregistreur, debut, fin, latitude, longitude, origine`. `origine` vaut
`GPS` ou `inventée` : une position inventée est marquée à l'écran et dans tout export. Les dates
(jours locaux, inclus) disent pendant quelle période l'enregistreur était à cet endroit ; vides, la
ligne vaut pour toutes. Une ligne se rattache par (jeu, site, enregistreur, dates), jamais par
l'identifiant d'un point, qui change si l'on ajoute des enregistrements plus anciens.

`lire` accepte ce que produit un Excel français : `;` ou `,`, virgule décimale, UTF-8, UTF-16,
Windows-1252 ou codage du Mac, titre au-dessus des en-têtes ; et ce qu'affiche un GPS
(`_un_degre`). Chaque import garde le précédent à côté, daté.
"""

from __future__ import annotations

import codecs
import csv
import io
import itertools
import re
import unicodedata
from dataclasses import dataclass, field, replace
from datetime import datetime
from pathlib import Path
from typing import IO, TYPE_CHECKING

import pandas as pd

from kit.naturaliste.erreurs import ErreurClaire
from kit.naturaliste.fichiers import ecrire, verrou

if TYPE_CHECKING:  # `textes` passe par ici, et la page sans projet n'a pas de cible à lire
    from kit.naturaliste.projet import Projet

FICHIER = "positions.csv"
COLONNES = ["jeu", "site", "enregistreur", "debut", "fin", "latitude", "longitude", "origine"]
GPS, INVENTEE, ABSENTE = "GPS", "inventée", "absente"
PRES_DEGRES = 2e-4  # environ 20 m : deux relevés du même endroit
PRESQUE_TOUTES = 0.9  # part des lignes échangées qui fait dire que les colonnes le sont
LOIN_DEGRES = 10  # environ 1 100 km : plus loin que les points d'un même projet
EXEMPLES = {"latitude": "2,0583 ou 2°03'30\" N", "longitude": "-1,0583 ou 1°03'30\" O"}
_AUTRES_NOMS = {
    "micro": "enregistreur", "mic": "enregistreur", "mic_id": "enregistreur",
    "lat": "latitude", "lon": "longitude", "long": "longitude", "lng": "longitude",
    "dataset": "jeu",
}  # fmt: skip
VOULUES = {"site", "enregistreur", "latitude", "longitude"}
# « Date de début », « Jour du début », « Début de la pose », « Fin de pose »…
_PERIODE = re.compile(r"(?:(?:date|jour)_)?(?:d[eu]_)?(debut|fin)(?:_d[eu](?:_la)?(?:_pose)?)?")
LIGNES_DE_TITRE = 10  # les en-têtes sont cherchés dans les premières lignes seulement
# Les lettres d'un nom français (et le signe des degrés), dans le codage de Windows et dans celui
# du Mac : une même table n'a que les unes ou que les autres.
_WINDOWS = re.compile(rb"[\xb0\xc0\xc7-\xcb\xe0\xe2\xe7-\xeb\xee\xef\xf4\xf9\xfb]")
_MAC = re.compile(rb"[\x83\x88\x89\x8d-\x90\x95\x99\x9d\x9e\xa1]")
_COTE = r"NORD|SUD|EST|OUEST|[NSEWO]"
NORD_SUD = r"[NS]\s*$|^\s*[NS]"
_GPS_ECRIT = re.compile(
    rf"(?P<avant>{_COTE})?\s*(?P<moins>[-+])?\s*(?P<d>\d+(?:\.\d+)?)"
    r"(?:(?P<signe_d>\s*[°º:]\s*|\s+)(?P<m>\d+(?:\.\d+)?)"
    r"(?:(?:\s*['’′´:]\s*|\s+)(?P<s>\d+(?:\.\d+)?)\s*(?:[\"”″]|['’′´]{2})?|\s*['’′´])?"
    rf"|\s*[°º])?\s*(?P<apres>{_COTE})?"
)


@dataclass(frozen=True)
class ImportPositions:
    """Le bilan d'une table, avant de l'enregistrer. `table` : lignes reconnues ; `refusees` :
    (numéro de ligne du fichier, raison) ; `places` : points d'écoute qui auront une position ;
    `a_completer` : points écrits sans latitude ni longitude, ce qui n'est pas une faute ;
    `inversees` : latitude et longitude semblent échangées dans toute la table (`echanger` les
    remet) ; `sens_ecrit` : une ligne au moins dit sans doute possible laquelle est laquelle ;
    `hors_dates` : lignes gardées, mais dont les dates ne sont celles d'aucun enregistrement du
    point ; `numeros` : le numéro de ligne, dans le fichier, de chaque ligne de `table` ;
    `non_lues` : les colonnes remplies dont le nom ne dit rien ici, telles qu'elles sont écrites."""

    table: pd.DataFrame
    refusees: list[tuple[int, str]] = field(default_factory=list)
    places: int = 0
    inversees: bool = False
    sens_ecrit: bool = False
    a_completer: tuple[str, ...] = ()
    hors_dates: tuple[int, ...] = ()
    numeros: tuple[int, ...] = ()
    non_lues: tuple[str, ...] = ()


def fichier(projet: Projet) -> Path:
    return projet.donnees_app / FICHIER


def charger(projet: Projet) -> pd.DataFrame:
    """La table enregistrée ; vide (avec ses colonnes) s'il n'y en a pas, ou si elle ne se lit plus
    (`illisible`). Quelqu'un a pu l'ouvrir dans Excel et l'enregistrer : séparateur, virgule
    décimale, dates et accents d'Excel se lisent aussi."""
    return _relire(projet)[0]


def illisible(projet: Projet) -> bool:
    """La table est là, mais ne se lit pas : la carte doit le dire. Elle n'est pas perdue,
    `enregistrer` la garde à côté."""
    return _relire(projet)[1]


def _relire(projet: Projet) -> tuple[pd.DataFrame, bool]:
    vide = pd.DataFrame({c: pd.Series(dtype=str) for c in COLONNES})
    table, abimee = vide, False
    try:
        brut = fichier(projet).read_bytes()
    except FileNotFoundError:
        brut = b""
    except OSError:
        brut, abimee = b"", True
    if brut.strip():
        try:
            table = _decouper(_en_texte(brut)).table
        except (ValueError, csv.Error):
            table = vide.iloc[:, :0]
        if not VOULUES <= set(table.columns) \
                or table.columns.duplicated().any():  # fmt: skip
            table, abimee = vide, True
    table = table.reindex(columns=COLONNES, fill_value="")
    return table.assign(
        latitude=_degres(table["latitude"]), longitude=_degres(table["longitude"]),
        debut=_dates(table["debut"]), fin=_dates(table["fin"]),
    ), abimee  # fmt: skip


def _en_texte(brut: bytes) -> str:
    if brut[:2] in (codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE):  # « Texte Unicode » d'Excel
        return brut.decode("utf-16", errors="replace")
    try:
        return brut.decode("utf-8-sig")
    except UnicodeDecodeError:
        mac = len(_MAC.findall(brut)) > len(_WINDOWS.findall(brut))
        return brut.decode("mac_roman" if mac else "cp1252", errors="replace")


@dataclass(frozen=True)
class _Decoupee:
    table: pd.DataFrame  # des textes ; colonnes nommées par `_nom`
    trop: set[int]  # rangs des lignes qui ont une valeur de trop
    premiere: int  # numéro, dans le fichier, de la ligne qui suit les en-têtes
    ecrits: list[str]  # les noms de colonnes, tels qu'ils sont écrits
    separateur: str


def entete(texte: str) -> tuple[int, str, int]:
    """(combien de colonnes voulues la meilleure ligne d'en-têtes nomme, son séparateur, son rang).
    Un titre, ou « sep=; » écrit pour Excel, peut la précéder."""
    mieux = 0, "", 0
    for separateur in ";,\t":
        lignes = csv.reader(io.StringIO(texte, newline=""), delimiter=separateur)
        for rang, ligne in enumerate(itertools.islice(lignes, LIGNES_DE_TITRE)):
            if (n := len(VOULUES & {_nom(c) for c in ligne})) > mieux[0]:
                mieux = n, separateur, rang
    if not mieux[0]:
        lignes = texte.split("\n", 2)
        rang = int(lignes[0].strip().lower().startswith("sep=") and len(lignes) > 1)
        mieux = 0, max(";,\t", key=lignes[rang].count), rang
    return mieux


def _decouper(texte: str) -> _Decoupee:
    """Excel finit parfois ses lignes par un séparateur de trop. Autre chose de trop : des virgules
    décimales dans une table séparée par des virgules, dont les colonnes sont décalées."""
    _, separateur, rang = entete(texte)
    toutes = csv.reader(io.StringIO(texte, newline=""), delimiter=separateur)
    tete, *lignes = itertools.islice(toutes, rang, None)
    n = len(tete)
    trop = {i for i, ligne in enumerate(lignes) if any(x.strip() for x in ligne[n:])}
    table = pd.DataFrame(
        [[*ligne[:n], *[""] * (n - len(ligne))] for ligne in lignes],
        columns=[_nom(c) for c in tete], dtype=str,
    )  # fmt: skip
    return _Decoupee(table, trop, rang + 2, [c.strip() for c in tete], separateur)


def _decimales_coupees(lue: _Decoupee) -> bool:
    """« 2,05,-1,05 » séparé par des virgules : si la table a d'autres colonnes, rien ne dépasse,
    et 2,05 devient latitude 2 et longitude 5. Cela se voit à des degrés tous entiers, suivis d'une
    colonne qui n'a, elle aussi, que des nombres entiers."""
    if lue.separateur != ",":
        return False
    remplies = lue.table[lue.table["latitude"].str.strip() != ""]
    entiers = remplies.apply(lambda c: c.str.fullmatch(r"\s*[-+]?\d+\s*")).all()
    autres = [c not in VOULUES for c in entiers.index]
    return bool(
        len(remplies) and entiers[["latitude", "longitude"]].all() and entiers[autres].any()
    )


def _degres(valeurs: pd.Series) -> pd.Series:
    return valeurs.map(_un_degre).astype(float)


def _un_degre(texte: str) -> float:
    """Des degrés décimaux, ou ce qu'affiche un GPS : degrés et minutes, ou degrés, minutes et
    secondes, avec N, S, E, W ou O. NaN si le nombre ne se lit pas sans hésiter."""
    texte = str(texte).strip().replace(",", ".").replace("\N{MINUS SIGN}", "-").upper()
    try:
        return float(texte)
    except ValueError:
        lu = _GPS_ECRIT.fullmatch(texte)
    if lu is None or lu["avant"] and lu["apres"]:
        return float("nan")
    cote = lu["avant"] or lu["apres"] or ""
    degres, minutes, secondes = (float(lu[c] or 0) for c in ("d", "m", "s"))
    entiers = [lu["d"], *([lu["m"]] if lu["s"] else [])] if lu["m"] else []
    if minutes >= 60 or secondes >= 60 or any("." in x for x in entiers) \
            or lu["m"] and not (cote or lu["signe_d"].strip()) \
            or lu["moins"] == "-" and cote and cote[0] in "NE":  # fmt: skip
        return float("nan")
    valeur = degres + minutes / 60 + secondes / 3600
    return -valeur if lu["moins"] == "-" or cote and cote[0] in "SWO" else valeur


def _nom(texte: object) -> str:
    """Un nom de colonne sans accent, ni casse, ni ponctuation, ni unité entre parenthèses."""
    sans_unite = re.sub(r"[(\[].*?[)\]]", "", str(texte))
    plat = unicodedata.normalize("NFKD", sans_unite).encode("ascii", "ignore").decode()
    plat = re.sub(r"[^a-z0-9]+", "_", plat.lower()).strip("_")
    if periode := _PERIODE.fullmatch(plat):
        return periode[1]
    return _AUTRES_NOMS.get(plat, plat)


def cle(valeur: object) -> str:
    """Un nom de site ou d'enregistreur, pour les comparer : NFC, sans casse ni espace autour."""
    return unicodedata.normalize("NFC", str(valeur)).strip().casefold()


def sans_accent(nom: object) -> str:
    """Un nom sans accent, ni casse, ni espace de trop : « prés du bas » vaut « Pres du  Bas ».
    C'est aussi l'ordre de toutes les listes de lieux."""
    plat = unicodedata.normalize("NFKD", cle(nom))
    return " ".join("".join(c for c in plat if not unicodedata.combining(c)).split())


def rattacher(table: pd.DataFrame, points: pd.DataFrame) -> pd.DataFrame:
    """`table`, où un nom écrit sans ses accents, ou qu'Excel a pris pour un nombre (« 001 » devenu
    « 1 »), retrouve celui du projet, si un seul site et enregistreur peut être le sien."""

    def lisse(nom: object) -> str:
        return re.sub(r"^0+(?=\d+$)", "", sans_accent(nom))

    connus, par_lisse = set(), {}
    for s, m in points[["site", "enregistreur"]].drop_duplicates().itertuples(index=False):
        connus.add((cle(s), cle(m)))
        par_lisse.setdefault((lisse(s), lisse(m)), {})[cle(s), cle(m)] = (s, m)
    noms = []
    for s, m in zip(table["site"], table["enregistreur"], strict=True):
        siens = par_lisse.get((lisse(s), lisse(m)), {})
        seul = (cle(s), cle(m)) not in connus and len(siens) == 1
        noms.append(next(iter(siens.values())) if seul else (s, m))
    return table.assign(site=[s for s, _ in noms], enregistreur=[m for _, m in noms])


def _dates(valeurs: pd.Series) -> pd.Series:
    """Jours écrits AAAA-MM-JJ ou JJ/MM/AAAA."""
    texte = valeurs.str.strip()
    iso = pd.to_datetime(texte, format="%Y-%m-%d", errors="coerce")
    return iso.fillna(pd.to_datetime(texte, format="%d/%m/%Y", errors="coerce"))


def lire(source: Path | bytes | IO[bytes], points: pd.DataFrame, origine: str = GPS):
    """Lit une table et la confronte aux points du projet (`Vue.points`). N'enregistre rien. Rend
    un `ImportPositions` ; `ErreurClaire` si le fichier n'est pas une telle table. `origine` : celle
    des lignes qui ne disent pas la leur."""
    if isinstance(source, bytes):
        brut = source
    else:
        brut = source.read_bytes() if isinstance(source, Path) else source.read()
    try:
        lue = _decouper(_en_texte(brut))
    except (ValueError, csv.Error) as error:
        raise ErreurClaire(
            "Ce fichier ne se lit pas.", "Enregistrez la table au format CSV.", str(error)
        ) from error
    table, trop, premiere = lue.table, lue.trop, lue.premiere
    for nom in COLONNES:
        if (table.columns == nom).sum() > 1:
            raise ErreurClaire(f"Deux colonnes disent « {nom} ».", "N'en gardez qu'une.")
    if manquantes := VOULUES - set(table.columns):
        lus = ", ".join(filter(None, lue.ecrits))[:200]
        raise ErreurClaire(
            f"Il manque des colonnes : {', '.join(sorted(manquantes))}.",
            "La première ligne de la table doit porter les noms : site, enregistreur, latitude, "
            f"longitude. Elle porte : {lus or 'rien'}.",
        )
    if _decimales_coupees(lue):
        raise ErreurClaire(
            "Des virgules décimales semblent prises pour des séparateurs de colonnes.",
            "Séparez les colonnes par des points-virgules, ou écrivez les degrés avec un point, "
            "par exemple 2.0583.",
        )
    dites = [c for c in ("origine", "position") if c in table]  # `position` : celle des exports
    connues = {*COLONNES, *dites}
    non_lues = tuple(
        ecrit for i, ecrit in enumerate(lue.ecrits)
        if ecrit and table.columns[i] not in connues and (table.iloc[:, i].str.strip() != "").any()
    )  # fmt: skip
    origines = [table.loc[:, [c]].iloc[:, 0].map(cle) for c in dites]
    ecrites = {c: table[c].str.strip() for c in ("debut", "fin") if c in table}
    table = table[[c for c in COLONNES if c in table]].reindex(columns=COLONNES, fill_value="")
    sans = (table["latitude"].str.strip() == "") & (table["longitude"].str.strip() == "")
    tournees, sens_ecrit = _sens(table)
    inversees = not sens_ecrit and tournees.sum() >= PRESQUE_TOUTES * max(1, (~sans).sum())
    au_nord = _porte(table["longitude"], NORD_SUD)
    for colonne in ("latitude", "longitude"):
        table[colonne] = _degres(table[colonne])
    table["debut"], table["fin"] = _dates(table["debut"]), _dates(table["fin"])
    # L'origine du fichier l'emporte : une table d'exemple réimportée reste « inventée ».
    table["origine"] = origine
    for dite in origines:
        table.loc[dite == cle(GPS), "origine"] = GPS
    for dite in origines:
        table.loc[dite.str.startswith("invent"), "origine"] = INVENTEE

    table = rattacher(table, points)
    connus = {(cle(s), cle(m)) for s, m in zip(points["site"], points["enregistreur"], strict=True)}
    fausses = _inventees(points)
    refusees, gardees, a_completer = [], [], []
    for i, ligne in table.iterrows():
        numero = int(i) + premiere
        if not ligne["site"].strip() and not ligne["enregistreur"].strip():
            continue  # ligne vide d'Excel
        lieu = cle(ligne["site"]), cle(ligne["enregistreur"])
        if (*lieu, *_ici(ligne["latitude"], ligne["longitude"])) in fausses:
            table.loc[i, "origine"] = INVENTEE  # une colonne « origine » a pu se perdre
        dates_fausses = [c for c, e in ecrites.items() if e[i] and pd.isna(ligne[c])]
        if i in trop:
            refusees.append((numero, "trop de colonnes : séparez-les par des points-virgules"))
        elif lieu in connus and sans[i]:
            a_completer.append(", ".join(dict.fromkeys(
                x.strip() for x in (ligne["site"], ligne["enregistreur"]))))  # fmt: skip
        elif pd.isna(ligne["latitude"]) or pd.isna(ligne["longitude"]):
            refusees.append((numero, "latitude ou longitude illisible, écrivez par exemple "
                                     "2,0583"))  # fmt: skip
        elif abs(ligne["latitude"]) > 180 or abs(ligne["longitude"]) > 180:
            refusees.append((numero, "latitude ou longitude hors limites : des degrés sont voulus"))
        elif ligne["latitude"] == 0 and ligne["longitude"] == 0:
            refusees.append((numero, "position 0 ; 0, celle d'un GPS qui n'a pas encore trouvé la "
                                     "sienne"))  # fmt: skip
        elif tournees[i] and (not inversees or abs(ligne["longitude"]) > 90):
            ecrite = f"{ligne['latitude']:g}".replace(".", ",").replace("-", "\u2212")
            raison = f"la latitude {ecrite} dépasse 90 degrés" if abs(ligne["latitude"]) > 90 \
                else "la latitude est écrite vers l'est ou l'ouest"  # fmt: skip
            refusees.append((numero, raison))
        elif au_nord[i]:
            refusees.append((numero, "la longitude est écrite vers le nord ou le sud"))
        elif dates_fausses:
            refusees.append((numero, "date illisible : écrire 31/12/2026"))
        elif ligne["debut"] > ligne["fin"]:  # faux si l'une manque
            refusees.append((numero, "la date de début est après la date de fin"))
        elif lieu not in connus and not all(lieu):
            manque = "l'enregistreur" if lieu[0] else "le site"
            refusees.append((numero, f"il manque {manque}, à écrire sur chaque ligne"))
        elif lieu not in connus:
            nom = f"{ligne['site']}, {ligne['enregistreur']}"
            refusees.append((numero, f"aucun point d'écoute « {nom} » dans ce projet"))
        else:
            gardees.append(i)
    for rang, autres in _contradictoires(table.loc[gardees]).items():
        nom = ", ".join(dict.fromkeys(
            table.loc[rang, c].strip() for c in ("site", "enregistreur")))  # fmt: skip
        lignes = " et ".join(str(i + premiere) for i in sorted({rang, *autres}))
        remede = "les dates se recouvrent" if pd.notna(table.loc[rang, "debut"]) \
            or pd.notna(table.loc[rang, "fin"]) else "ajoutez les dates"  # fmt: skip
        refusees.append((rang + premiere, f"plusieurs positions pour « {nom} », lignes {lignes} : "
                                          f"{remede}"))  # fmt: skip
        gardees.remove(rang)
    refusees.sort()
    datees = table.loc[gardees, ["debut", "fin"]].notna().any(axis=1)
    hors_dates = tuple(
        int(i) + premiere for i in datees.index[datees]
        if placer(points, table.loc[[i]])["latitude"].isna().all()
    )  # fmt: skip
    table = table.loc[gardees].reset_index(drop=True)
    places = int(placer(points, table)["latitude"].notna().sum())
    return ImportPositions(table, refusees, places, bool(inversees and gardees), sens_ecrit,
                           tuple(a_completer), hors_dates,
                           tuple(int(i) + premiere for i in gardees), non_lues)  # fmt: skip


def _sens(table: pd.DataFrame) -> tuple[pd.Series, bool]:
    """(lignes dont la latitude ne peut pas en être une, une ligne au moins est-elle forcément dans
    le bon sens ?). Quand les deux lettres d'une ligne sont croisées, elles disent laquelle est
    laquelle : la ligne est remise à l'endroit ici."""
    eo = r"[EWO]\s*$|^\s*[EWO]"
    lat, lon = table["latitude"], table["longitude"]
    croisees = _porte(lat, eo) & _porte(lon, NORD_SUD)
    table.loc[croisees, ["latitude", "longitude"]] = table.loc[
        croisees, ["longitude", "latitude"]].to_numpy()  # fmt: skip
    lat, lon = table["latitude"], table["longitude"]
    tournees = (_degres(lat).abs() > 90) | _porte(lat, eo)
    sures = ~tournees & (_porte(lat, NORD_SUD) | _porte(lon, eo) | (_degres(lon).abs() > 90))
    return tournees, bool(sures.any())


def _porte(valeurs: pd.Series, lettres: str) -> pd.Series:
    return valeurs.str.contains(lettres, case=False)


def _contradictoires(table: pd.DataFrame) -> dict[int, list[int]]:
    """{rang d'une ligne : rangs de celles qui donnent une autre position au même enregistreur, au
    même moment}. Une ligne datée précise une ligne sans date, une ligne qui dit le jeu précise
    celle qui ne le dit pas : elles ne se contredisent pas (`placer`). Le jour où l'on déplace un
    enregistreur appartient aux deux périodes."""
    tot, tard = pd.Timestamp.min, pd.Timestamp.max
    lieux: dict[tuple, list] = {}
    for x in table.itertuples():
        datee = pd.notna(x.debut) or pd.notna(x.fin)
        lieux.setdefault((cle(x.site), cle(x.enregistreur), cle(x.jeu), datee), []).append(x)
    sortie: dict[int, list[int]] = {}
    for (*_, datee), siennes in lieux.items():
        for i, a in enumerate(siennes):
            for b in siennes[i + 1 :]:
                debut = max(tot if pd.isna(x.debut) else x.debut for x in (a, b))
                fin = min(tard if pd.isna(x.fin) else x.fin for x in (a, b))
                meme_jour = a.debut == b.debut and a.fin == b.fin
                ensemble = not datee or debut < fin or meme_jour
                ecart = max(abs(a.latitude - b.latitude), abs(a.longitude - b.longitude))
                if ensemble and ecart > PRES_DEGRES:
                    sortie.setdefault(a.Index, []).append(b.Index)
                    sortie.setdefault(b.Index, []).append(a.Index)
    return sortie


def _ici(latitude: float, longitude: float) -> tuple[float, float]:
    return round(float(latitude), 5), round(float(longitude), 5)


def _inventees(points: pd.DataFrame) -> set[tuple]:
    """(site, enregistreur, latitude, longitude) des points dont la position est inventée."""
    if "position" not in points:
        return set()
    p = points[points["position"] == INVENTEE]
    return {
        (cle(x.site), cle(x.enregistreur), *_ici(x.latitude, x.longitude))
        for x in p.itertuples(index=False)
    }


def echanger(lu: ImportPositions) -> ImportPositions:
    table = lu.table.rename(columns={"latitude": "longitude", "longitude": "latitude"})[COLONNES]
    return replace(lu, table=table, inversees=bool((table["latitude"].abs() > 90).any()))


def loin(table: pd.DataFrame, ancienne: pd.DataFrame) -> bool:
    """Une position lue est-elle à plus de `LOIN_DEGRES` de toutes celles relevées avant ? Deux
    colonnes échangées ne se voient pas autrement quand les deux nombres restent sous 90."""
    avant = ancienne[ancienne["origine"] != INVENTEE]
    if avant.empty or table.empty:
        return False
    ecarts = [
        ((avant["latitude"] - lat).abs().clip(lower=(avant["longitude"] - lon).abs())).min()
        for lat, lon in zip(table["latitude"], table["longitude"], strict=True)
    ]
    return max(ecarts) > LOIN_DEGRES


def conseil_loin(table: pd.DataFrame, ancienne: pd.DataFrame) -> str:
    """D'une table trop loin (`loin`) : la faute qui l'explique, si l'une des deux courantes le
    fait. Vide sinon."""
    tournee = table.assign(longitude=-table["longitude"])
    if not loin(tournee, ancienne):
        return "À l'ouest, la longitude est négative ; à l'est, elle est positive."
    echangee = table.assign(latitude=table["longitude"], longitude=table["latitude"])
    if not loin(echangee, ancienne):
        return "Latitude et longitude sont-elles dans le bon ordre ?"
    return ""


def isolees(table: pd.DataFrame) -> list[tuple[int, str]]:
    """(rang dans `table`, faute probable ou vide) des lignes à plus de `LOIN_DEGRES` du milieu des
    autres : au premier import, rien d'enregistré ne permet encore de les voir (`loin`). Vide sous
    trois lignes, où l'on ne sait pas laquelle est fausse, et quand la moitié le serait : les points
    sont alors vraiment dispersés."""
    if len(table) < 3:
        return []
    sortie = []
    for i, (lat, lon) in enumerate(zip(table["latitude"], table["longitude"], strict=True)):
        autres = table.drop(index=table.index[i])
        ici = autres["latitude"].median(), autres["longitude"].median()

        def pres(a: float, b: float, ici: tuple[float, float] = ici) -> bool:
            return max(abs(a - ici[0]), abs(b - ici[1])) <= LOIN_DEGRES

        if pres(lat, lon):
            continue
        fautes = {"signe de la longitude": (lat, -lon), "signe de la latitude": (-lat, lon),
                  "latitude et longitude échangées": (lon, lat)}  # fmt: skip
        sortie.append((i, next((nom for nom, essai in fautes.items() if pres(*essai)), "")))
    return sortie if len(sortie) < len(table) / 2 else []


class PositionLointaine(ErreurClaire):
    """Peut-être juste, sans doute une faute de frappe : à la personne de le dire."""


def enregistrer(projet: Projet, table: pd.DataFrame) -> None:
    """Remplace la table du projet ; l'ancienne est gardée à côté (`positions_<date>.csv`). Permis
    en lecture seule : la table est alors dans le dossier personnel, hors du projet."""
    if fichier(projet).resolve().is_relative_to(projet.dossier):
        projet.interdire_ecriture()
    if (table["latitude"].abs() > 90).any():
        raise ErreurClaire("Une latitude dépasse 90 degrés.", "Vérifiez les deux colonnes.")
    cible = fichier(projet)
    texte = table[COLONNES].to_csv(index=False, date_format="%Y-%m-%d", lineterminator="\n")
    garde = cible.with_name(f"positions_{datetime.now():%Y-%m-%d_%H%M%S_%f}.csv")
    try:
        with verrou(cible):
            if cible.is_file():
                ecrire(garde, cible.read_bytes())
            ecrire(cible, texte.encode("utf-8"))
    except PermissionError as error:  # Excel garde pour lui le fichier qu'il a ouvert
        garde.unlink(missing_ok=True)
        raise ErreurClaire(
            "La table des positions est ouverte dans un autre programme.",
            "Fermez-le, puis enregistrez à nouveau.", str(error),
        ) from error  # fmt: skip


def ajouter(projet: Projet, nouvelle: pd.DataFrame) -> None:
    """Enregistre une table importée, avec les lignes qu'elle ne remplace pas (`completer`), telles
    qu'elles sont maintenant : un autre onglet a pu en poser une depuis que le bilan s'affiche."""
    with verrou(fichier(projet)):
        enregistrer(projet, completer(charger(projet), nouvelle))


def completer(ancienne: pd.DataFrame, nouvelle: pd.DataFrame) -> pd.DataFrame:
    """La table neuve, plus les lignes d'avant qu'elle ne remplace pas : importer deux points ne
    doit pas effacer les autres. Remplacée : même site, même enregistreur, même jeu (ou aucun dans
    la ligne neuve), dates qui se touchent (une date vide vaut toujours). Une ligne neuve datée ne
    remplace pas une ligne sans date : celle-ci vaut encore pour les autres périodes, et `placer`
    préfère la plus précise."""
    loin, tot = pd.Timestamp.max, pd.Timestamp.min

    def datee(x) -> bool:
        return pd.notna(x.debut) or pd.notna(x.fin)

    def remplacee(a) -> bool:
        return any(
            cle(a.site) == cle(n.site)
            and cle(a.enregistreur) == cle(n.enregistreur)
            and (not n.jeu or cle(a.jeu) == cle(n.jeu))
            and (datee(a) or not datee(n))
            and (tot if pd.isna(a.debut) else a.debut) <= (loin if pd.isna(n.fin) else n.fin)
            and (tot if pd.isna(n.debut) else n.debut) <= (loin if pd.isna(a.fin) else a.fin)
            for n in nouvelle.itertuples(index=False)
        )

    garde = [not remplacee(a) for a in ancienne.itertuples(index=False)]
    restes = ancienne[garde]
    return pd.concat([restes, nouvelle], ignore_index=True) if len(restes) else nouvelle


def _paire(texte: str) -> tuple[str, str] | None:
    """Les deux nombres d'une position collée d'un bloc dans un seul champ (« 2.0583, -1.0583 »),
    si une seule coupure les donne ; None pour un nombre seul, virgule décimale comprise."""
    if not pd.isna(_un_degre(texte)):
        return None
    for separateur in (r"[;\t]", ",", r"\s+"):
        coupures = [(texte[: m.start()].strip(), texte[m.end() :].strip())
                    for m in re.finditer(separateur, texte)]  # fmt: skip
        lues = [c for c in coupures if not any(pd.isna(_un_degre(x)) for x in c)]
        if len(lues) == 1:
            return lues[0]
    return None


def poser(
    projet: Projet, points: pd.DataFrame, point: str, latitude: str, longitude: str,
    meme_loin: bool = False,
) -> None:  # fmt: skip
    """Enregistre la position d'un seul point, écrite à la main. Lue comme une table d'une ligne :
    mêmes refus, mêmes formes acceptées. Un autre point du même enregistreur, à d'autres dates,
    garde la sienne. `ErreurClaire` si elle ne se lit pas ; `PositionLointaine` si elle est loin de
    toutes les autres, sauf avec `meme_loin`."""
    ecrites = {"latitude": latitude.strip(), "longitude": longitude.strip()}
    seul = ecrites["latitude"] or ecrites["longitude"]
    if not all(ecrites.values()) and (paire := _paire(seul)):  # collée telle qu'une carte la donne
        ecrites = dict(zip(ecrites, paire, strict=True))
    if vides := [nom for nom, texte in ecrites.items() if not texte]:
        raise ErreurClaire(f"Il manque la {' et la '.join(vides)}.")
    for nom, texte in ecrites.items():
        if pd.isna(_un_degre(texte)):
            raise ErreurClaire(f"{nom.capitalize()} illisible.",
                               f"Écrivez par exemple {EXEMPLES[nom]}.")  # fmt: skip
    ici = points["id"] == point
    table = _table(points)[ici].assign(**ecrites)
    lu = lire(table.to_csv(index=False, sep=";").encode("utf-8"), points)
    if lu.refusees or lu.inversees:
        raison = lu.refusees[0][1] if lu.refusees else "latitude et longitude semblent inversées"
        raise ErreurClaire(raison[0].upper() + raison[1:] + ".")
    with verrou(fichier(projet)):
        ancienne = charger(projet)
        entiere = completer(ancienne, lu.table)
        autres = entiere.iloc[: len(entiere) - len(lu.table)]
        if not meme_loin and loin(lu.table, autres):
            raise PositionLointaine("Ce point serait à plus de 1 000 km des autres.",
                                    conseil_loin(lu.table, autres))  # fmt: skip
        enregistrer(projet, _garder_les_autres(points[~ici], ancienne, entiere))


def _garder_les_autres(
    points: pd.DataFrame, ancienne: pd.DataFrame, neuve: pd.DataFrame
) -> pd.DataFrame:
    """`neuve`, avec une ligne de plus, à ses dates, pour chacun de ces points que le changement
    aurait déplacé : le même enregistreur, au même lieu, à d'autres dates."""
    avant, apres = placer(points, ancienne), placer(points, neuve)
    bouge = avant["latitude"].notna() & avant.ne(apres).any(axis=1)
    if not bouge.any():
        return neuve
    lignes = (
        points[bouge]
        .reindex(columns=COLONNES)
        .assign(**avant.loc[bouge, ["latitude", "longitude"]], origine=avant.loc[bouge, "position"])
    )
    return pd.concat([neuve, lignes], ignore_index=True)


def a_remplir(points: pd.DataFrame) -> bytes:
    """Table à compléter, avec les points du projet, qu'un Excel français ouvre bien. Une position
    inventée y est à écrire : recopiée, elle reviendrait comme une position relevée. Le jeu et les
    dates seulement là où ils séparent deux points d'un même endroit : ailleurs, ils priveraient de
    position les enregistrements ajoutés plus tard. Une colonne sans rien à dire n'y est pas. Les
    points sans position viennent d'abord, puis par site et enregistreur."""
    table = _table(points)
    placee = table["latitude"].notna().rename("placee")
    noms = table[["site", "enregistreur"]].map(sans_accent)
    ordre = pd.concat([placee, noms, points["debut"]], axis=1)
    table = table.loc[ordre.sort_values(list(ordre.columns)).index]
    texte = table.to_csv(index=False, sep=";", decimal=",", lineterminator="\r\n")
    return texte.encode("utf-8-sig")


def _table(points: pd.DataFrame) -> pd.DataFrame:
    """Une ligne par point, même index que `points` : ce qu'une table doit dire pour chacun."""
    table = points.reindex(columns=[*COLONNES[:7]]).copy()
    if "position" in points:
        table.loc[points["position"] == INVENTEE, ["latitude", "longitude"]] = float("nan")
    lieu = [table["site"].map(cle), table["enregistreur"].map(cle)]
    plusieurs = table.duplicated(["jeu", "site", "enregistreur"], keep=False)
    table["jeu"] = table["jeu"].where(table.groupby(lieu)["jeu"].transform("nunique") > 1)
    for colonne in ("debut", "fin"):
        table[colonne] = pd.to_datetime(table[colonne]).dt.strftime("%d/%m/%Y").where(plusieurs)
    return table.drop(columns=[c for c in ("jeu", "debut", "fin") if table[c].isna().all()])


def placer(points: pd.DataFrame, table: pd.DataFrame) -> pd.DataFrame:
    """`latitude`, `longitude` et `position` (GPS, inventée, absente) de chaque point, même index
    que `points`. Une ligne s'applique si site et enregistreur sont les mêmes, le jeu aussi s'il
    est dit, et si ses dates recouvrent celles du point ; la plus précise l'emporte (le plus de
    jours communs, puis une ligne datée, puis une ligne qui dit le jeu)."""
    lignes: dict[tuple[str, str], list] = {}
    for ligne in rattacher(table, points).itertuples(index=False):
        lignes.setdefault((cle(ligne.site), cle(ligne.enregistreur)), []).append(ligne)
    sortie = []
    for p in points.itertuples(index=False):
        mieux, note = None, (-1.0, 0, 0)
        for ligne in lignes.get((cle(p.site), cle(p.enregistreur)), ()):
            if ligne.jeu and cle(ligne.jeu) != cle(p.jeu):
                continue
            datee = pd.notna(ligne.debut) or pd.notna(ligne.fin)
            jours = 0.0
            if datee and pd.notna(p.debut):
                debut = p.debut if pd.isna(ligne.debut) else max(p.debut, ligne.debut)
                fin = p.fin if pd.isna(ligne.fin) else min(p.fin, ligne.fin)
                if (fin - debut).days < 0:
                    continue
                jours = (fin - debut).days + 1.0
            elif datee:
                continue  # point sans date : aucune période ne lui revient
            if (essai := (jours, int(datee), int(bool(ligne.jeu)))) > note:
                mieux, note = ligne, essai
        sortie.append(
            (float("nan"), float("nan"), ABSENTE)
            if mieux is None
            else (mieux.latitude, mieux.longitude, mieux.origine or GPS)
        )
    return pd.DataFrame(sortie, columns=["latitude", "longitude", "position"], index=points.index)
