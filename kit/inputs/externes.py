"""Bases annotées reçues : tables de sélection Raven et CSV, rangées comme des extraits écoutés.

Un détecteur du template reçoit des annotations faites ailleurs (Raven Pro, Audacity exporté en
CSV, tableur d'un partenaire). On les dépose dans `<dossier du détecteur>/annotations_recues/` ;
`import_external` les range dans la base par les fonctions du poste (`service.append_span`) :
un extrait par fichier annoté, ses intervalles, source `external`.

Formats lus (`read_external_annotations`), noms de colonnes insensibles à la casse, aux accents,
aux unités entre parenthèses et aux tirets bas :
- table de sélection Raven (.txt, .tsv, tabulations) : `Begin Time (s)`, `End Time (s)`,
  `Low Freq (Hz)`, `High Freq (Hz)`, `Begin Path` ou `Begin File` (sinon le nom de la table,
  `<audio>.Table.1.selections.txt`), `File Offset (s)` s'il y est (début dans le fichier d'une
  sélection d'une suite de fichiers), `Channel`, et l'étiquette : `Species`, `Annotation`,
  `Label`, `espece`, `code`… Les lignes en double des vues (`View` : forme d'onde et
  spectrogramme) ne comptent qu'une fois ; tables réunies (sélections numérotées depuis 1 dans
  chacune) : un doublon a les mêmes numéro, fichier, bornes, piste, étiquette, jeu, site et
  micro (S72) ; la même sélection écrite sur deux pistes donne donc deux intervalles ;
- CSV générique (séparateur « , » ou « ; », virgule décimale acceptée) : `fichier` ou `file`,
  `debut`/`start`/`begin`, `fin`/`end`, `label`/`espece`/`species`, `fmin` et `fmax` facultatifs ;
  `jeu`, `site`, `micro` facultatifs (départagent deux enregistrements de même nom, F14). Sans
  colonnes de début ni de fin (jeu de clips `fichier,label` : ESC-50, UrbanSound8K), chaque
  ligne vaut pour le fichier entier (F15) ; une fin au-delà de la durée vaut « jusqu'au bout » ;
- étiquettes d'Audacity (`.txt`, sans en-tête : début, fin, étiquette, tabulations ; lignes
  « \\ fmin fmax » de la sélection spectrale lues comme bande) : fichier audio au nom de la
  table (F13). Texte en UTF-8, UTF-16 (« Texte Unicode » d'Excel) ou Windows-1252.

Une table sans colonne de temps ni d'étiquette (métadonnées d'un jeu : `esc50.csv` d'origine)
est ignorée, et dite (`ignorees`), pas en erreur. Un export du poste (`extraits_annotes.csv`,
`intervalles_annotes.csv`, S73) n'est pas une table d'un autre outil : posé à la racine du
dossier, il est importé comme les réponses du poste (`service.import_answers`) ; plus bas, il
est refusé avec la marche à suivre.

Correspondance des étiquettes (`label_resolver`) : code de cible, nom d'espèce, nom court,
synonymes (`cibles.yaml`), étiquette d'intervalle du poste (`<code>_chorus`, `false_friend`,
`custom_…`), plus la table `annotations.correspondances` de la configuration ; une cible notée
douteuse (« ? », « douteux », « cf. ») devient `<code>_uncertain`, écartée ; une étiquette
inconnue devient `inconnu_<nom simplifié>`, écartée de l'apprentissage tant qu'une
correspondance ne la rattache pas (à une cible, ou à `custom_<nom>` pour en faire un négatif
nommé), et le rapport la compte (S98, S99 de l'audit de portabilité).

Plusieurs cibles : une table d'un partenaire qui n'en cherchait qu'une ne dit rien des autres ;
`annotations.cibles_cherchees` le déclare ({table, dossier ou motif : codes}, `searched_targets`),
sinon ce qu'elle n'annote pas est un négatif de toutes les cibles (S37).
"""

from __future__ import annotations

import io
import json
import re
import sqlite3
from collections import Counter
from collections.abc import Callable
from fnmatch import fnmatchcase
from pathlib import Path
from typing import Any, NamedTuple

import pandas as pd

from kit.core.db import recording_key
from kit.inputs.convertir import CONVERTIBLE_SUFFIXES, UNREADABLE_SUFFIXES
from kit.inputs.ingest import AUDIO_SUFFIXES
from kit.inputs.labels import (
    TARGET_CODES,
    TARGETS,
    UNCERTAIN_LABELS,
    edges_of,
    is_unknown,
    normalize,
    target_of,
)

RECEIVED_DIR_NAME = "annotations_recues"
TABLE_SUFFIXES = (".txt", ".tsv", ".csv")
SOURCE = "external"  # `labels.SOURCES` : réponse d'un outil externe (Raven…)
# Marge autour de chaque intervalle quand le fichier n'est pas annoté en entier : la précision
# d'un cadre tracé à la main (bords posés à quelques dixièmes de seconde près). Moins de la
# moitié d'une fenêtre d'encodage (3 s pour les encodeurs du template) : une fenêtre entière ne
# tient jamais dans la seule marge, donc l'import partiel ne crée aucune fenêtre de fond, il
# n'ajoute que des chants. Limite : une grille de fenêtres de moins de 1 s verrait du fond dans
# la marge.
MARGIN_S = 0.5
# Étiquette d'un intervalle reçu sans étiquette (cellule vide) : inconnue, écartée, comptée.
NO_LABEL = "inconnu_sans_etiquette"

# Colonnes reconnues (`_column_key`), par ordre de préférence. Pour le fichier, le chemin
# complet de Raven passe avant le nom seul : il départage deux enregistrements de même nom.
COLUMNS: dict[str, tuple[str, ...]] = {
    "file": (
        "begin path",
        "begin file",
        "fichier",
        "file",
        "filename",
        "file name",
        "nom du fichier",
        "nom fichier",
        "chemin",
        "path",
        "enregistrement",
        "recording",
    ),
    "start": ("begin time", "debut", "start", "begin", "start time", "temps debut", "t0"),
    "end": ("end time", "fin", "end", "stop", "temps fin", "t1"),
    "fmin": ("low freq", "fmin", "f min", "freq min", "low frequency", "frequence min"),
    "fmax": ("high freq", "fmax", "f max", "freq max", "high frequency", "frequence max"),
    "label": (
        "species",
        "annotation",
        "label",
        "espece",
        "code",
        "etiquette",
        "classe",
        "class",
        "taxon",
    ),
    "offset": ("file offset",),
    "selection": ("selection",),
    "view": ("view",),
    "channel": ("channel", "piste", "canal"),
    # F14 : jeu, site, micro de l'enregistrement, pour départager deux fichiers de même nom.
    "dataset": ("jeu", "dataset"),
    "site": ("site",),
    "mic": ("micro", "mic", "mic id", "enregistreur", "recorder"),
}
# Colonnes d'un export du poste (`service.export_annotations`), jamais d'un autre outil (S73).
KIT_EXPORT_COLUMNS = ("span_id",)


class NotAnAnnotationTable(ValueError):
    """Table sans colonne de temps ni d'étiquette (métadonnées d'un jeu, `esc50.csv`
    d'origine) : ignorée et dite, pas une erreur (F13)."""
# Nom d'une table Raven : `<audio>.Table.<n>.selections.txt`.
_RAVEN_TABLE = re.compile(r"^(?P<stem>.+?)\.Table\.\d+\.selections$", re.IGNORECASE)


def _column_key(name: str) -> str:
    """Nom de colonne comparable : minuscules, sans accents, sans unité entre parenthèses ni
    unité finale (`_s`, ` hz`), tirets bas et espaces réduits."""
    text = re.sub(r"\(.*?\)", " ", str(name)).replace("_", " ")
    key = re.sub(r"\s+", " ", normalize(text)).strip()
    return re.sub(r"\s+(s|hz)$", "", key)


def _read_text(path: Path) -> str:
    """Texte du fichier : UTF-16 s'il commence par sa marque (FF FE ou FE FF : « Texte
    Unicode » d'Excel, F13), UTF-8 (avec ou sans BOM), sinon Windows-1252 (Raven sous Windows,
    Excel en français)."""
    data = path.read_bytes()
    if data[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return data.decode("utf-16")
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return data.decode("cp1252")


def _separator(text: str) -> str:
    """Séparateur de la ligne d'en-tête : tabulation, « ; » ou « , », le plus fréquent (à
    égalité, dans cet ordre)."""
    header = next((line for line in text.splitlines() if line.strip()), "")
    counts = {sep: header.count(sep) for sep in ("\t", ";", ",")}
    best = max(counts, key=lambda s: counts[s])
    return best if counts[best] else ","


def _number(value: Any) -> float:
    """Nombre d'une cellule (virgule décimale acceptée) ; NaN si vide ou illisible."""
    text = str(value).strip().replace(",", ".") if value is not None else ""
    try:
        return float(text) if text else float("nan")
    except ValueError:
        return float("nan")


def _audacity_labels(text: str) -> pd.DataFrame | None:
    """Étiquettes d'Audacity (sans en-tête : début, fin, étiquette, séparés par des
    tabulations ; une ligne « \\ fmin fmax » après une étiquette donne sa bande, sélection
    spectrale) en table à colonnes `debut`, `fin`, `label`, `fmin`, `fmax` ; None si le texte
    n'a pas cette forme (première ligne dont les deux premiers champs ne sont pas des
    nombres)."""
    lines = [line for line in text.splitlines() if line.strip()]
    if not lines:
        return None
    first = lines[0].split("\t")
    if len(first) < 2 or any(_number(v) != _number(v) for v in first[:2]):
        return None
    rows: list[dict[str, Any]] = []
    for line in lines:
        cells = line.split("\t")
        if cells[0].strip() == "\\" and rows:  # sélection spectrale de l'étiquette d'avant
            rows[-1]["fmin"], rows[-1]["fmax"] = (cells + ["", "", ""])[1:3]
            continue
        cells += [""] * (3 - len(cells))
        rows.append({"debut": cells[0], "fin": cells[1], "label": "\t".join(cells[2:]).strip(),
                     "fmin": "", "fmax": ""})  # fmt: skip
    return pd.DataFrame(rows, dtype=str)


def is_kit_export(path: Path) -> bool:
    """Un export du poste (`extraits_annotes.csv`, `intervalles_annotes.csv`, colonne
    `span_id`), pas une table d'un autre outil (S73) ?"""
    try:
        header = next((line for line in _read_text(Path(path)).splitlines() if line.strip()), "")
    except OSError:
        return False
    names = {_column_key(c) for c in re.split(r"[\t;,]", header)}
    return all(_column_key(c) in names for c in KIT_EXPORT_COLUMNS)


def read_external_annotations(path: Path) -> pd.DataFrame:
    """Les annotations d'une table de sélection Raven, d'un CSV générique ou d'étiquettes
    d'Audacity.

    Sortie : une ligne par sélection : `file` (chemin ou nom tel qu'écrit), `start_s`, `end_s`
    (secondes depuis le début du fichier ; 0 et +inf, le fichier entier, pour une table sans
    colonnes de début ni de fin, F15), `label` (étiquette telle qu'écrite), `f_min_hz`,
    `f_max_hz` (NaN si absentes), `channel` (piste en base 0, ou None : une table Raven numérote
    à partir de 1, un CSV générique à partir de 0, comme le poste ; S69), `dataset`, `site`,
    `mic` (tels qu'écrits, None sans colonne : F14), `line` (numéro de la ligne de données, à
    partir de 1). Une ligne aux bornes illisibles ou vides (fin avant le début) garde ses
    bornes NaN : `import_external` la compte écartée.
    `ValueError` si une colonne obligatoire manque (étiquette ; début et fin, sauf tous deux
    absents ; fichier, sauf table Raven ou étiquettes d'Audacity nommées d'après leur audio),
    ou pour un export du poste (S73) ; `NotAnAnnotationTable` (une `ValueError`) pour une
    table sans colonne de temps ni d'étiquette (F13).
    """
    path = Path(path)
    text = _read_text(path)
    if is_kit_export(path):
        raise ValueError(
            f"{path.name} : export du poste d'annotation (colonne span_id), pas une table d'un "
            f"autre outil : le poser à la racine de {RECEIVED_DIR_NAME}/ (importé comme les "
            "réponses du poste), ou l'importer par kit <détecteur> import-labels <dossier>"
        )
    audacity = _audacity_labels(text) if path.suffix.lower() == ".txt" else None
    if audacity is not None:
        table = audacity
    else:
        table = pd.read_csv(
            io.StringIO(text), sep=_separator(text), dtype=str, keep_default_na=False,
            engine="python",
        )  # fmt: skip
    keys = {_column_key(c): c for c in reversed(table.columns)}  # la première l'emporte

    def column(field: str) -> str | None:
        return next((keys[k] for k in COLUMNS[field] if k in keys), None)

    found = {field: column(field) for field in COLUMNS}
    whole = found["start"] is None and found["end"] is None  # F15 : un clip par ligne
    if whole and found["label"] is None:
        raise NotAnAnnotationTable(
            f"{path.name} : ni colonne de temps ni étiquette (colonnes lues : "
            f"{list(table.columns)}) : pas une table d'annotations, ignorée"
        )
    missing = [f for f in ("start", "end", "label") if found[f] is None and not (
        whole and f != "label")]  # fmt: skip
    raven_stem = _RAVEN_TABLE.match(path.stem)
    # Fichier audio au nom de la table : Raven `<audio>.Table.1.selections`, Audacity `<audio>`.
    named = raven_stem["stem"] if raven_stem else (path.stem if audacity is not None else None)
    if found["file"] is None and named is None:
        missing.append("file")
    if missing:
        names = {f: COLUMNS[f][:4] for f in missing}
        raise ValueError(
            f"{path.name} : colonne(s) introuvable(s) {missing} (noms attendus : {names} ; "
            f"colonnes lues : {list(table.columns)})"
        )
    if found["view"] is not None:  # Raven : une ligne par vue, la même sélection
        views = table[found["view"]].str.strip().str.lower()
        spectro = views.str.startswith("spectrogram")
        if spectro.any():
            table = table[spectro]
    n_read = len(table)
    if found["selection"] is not None:
        # S72 : tables réunies, chacune numérotée depuis 1 (plusieurs fichiers, ou deux passages
        # sur le même) : le numéro ne suffit pas. Un doublon (vues Raven) est identique sur
        # toutes ces colonnes, celles que la table a ; sur deux pistes, deux sélections.
        same = ("selection", "file", "start", "end", "channel", "label", "dataset", "site", "mic")
        table = table.drop_duplicates(subset=[found[f] for f in same if found[f] is not None])
    if whole:
        start = pd.Series(0.0, index=table.index)
        end = pd.Series(float("inf"), index=table.index)
    else:
        start = table[found["start"]].map(_number)
        end = table[found["end"]].map(_number)
    if found["offset"] is not None:  # suite de fichiers : bornes relatives au fichier de début
        offset = table[found["offset"]].map(_number)
        shift = offset.notna()
        end = end.where(~shift, offset + (end - start))
        start = start.where(~shift, offset)
    out = pd.DataFrame(
        {
            "file": table[found["file"]].str.strip()
            if found["file"] is not None
            else named,
            "start_s": start,
            "end_s": end,
            "label": table[found["label"]].astype(str).str.strip(),
            "f_min_hz": table[found["fmin"]].map(_number) if found["fmin"] else float("nan"),
            "f_max_hz": table[found["fmax"]].map(_number) if found["fmax"] else float("nan"),
        }
    )
    if found["channel"] is not None:
        written = table[found["channel"]].map(_number)
        # S69 : seule une table Raven (colonnes Selection et View, ou nom `….Table.n.selections`)
        # numérote ses pistes à partir de 1 ; un CSV générique (export du kit, partenaire) les
        # écrit en base 0, comme le poste. S63 : toute piste gardée (contrôlée à l'import contre
        # le nombre de pistes du fichier).
        raven = raven_stem is not None or (
            found["selection"] is not None and found["view"] is not None
        )
        first = 1 if raven else 0
        # Colonne objet : une liste [0, None] deviendrait du float avec NaN, refusé ensuite.
        out["channel"] = pd.Series(
            [
                int(c) - first if c == c and c is not None and c == int(c) and c >= first else None
                for c in written
            ],
            index=out.index,
            dtype=object,
        )
    else:
        out["channel"] = pd.Series([None] * len(out), index=out.index, dtype=object)
    for field in ("dataset", "site", "mic"):  # F14 : None sans colonne
        out[field] = (
            table[found[field]].astype(str).str.strip().replace("", None)
            if found[field] is not None
            else None
        )
    out["line"] = range(1, len(out) + 1)
    out = out.reset_index(drop=True)
    out.attrs["doublons"] = n_read - len(table)  # S72 : sélections retirées en double
    return out


def _label_key(text: Any) -> str:
    """Étiquette comparable : minuscules, sans accents, ponctuation et tirets bas en espaces
    (« A. blanci », « a blanci » et « A_blanci » se valent)."""
    return re.sub(r"[^a-z0-9]+", " ", normalize(str(text))).strip()


# S98 : marques d'un doute dans une étiquette reçue (« Strix virgata ? », « kwata? », « Strix
# virgata (douteux) », « Strix cf. virgata »), mots comparés après `_label_key`.
DOUBT_WORDS = frozenset(
    ("douteux", "douteuse", "doute", "incertain", "incertaine", "uncertain", "prob", "probable",
     "cf", "possible", "maybe", "unsure")
)  # fmt: skip


def _doubt(raw: Any) -> tuple[str, bool]:
    """(clé de l'étiquette sans ses marques de doute, doute ?) : un « ? » n'importe où, ou un
    mot de `DOUBT_WORDS` (S98 de l'audit de portabilité : `_label_key` effaçait le « ? » et
    rendait certaine une cible notée douteuse)."""
    words = _label_key(raw).split()
    kept = [w for w in words if w not in DOUBT_WORDS]
    return " ".join(kept), ("?" in str(raw) or len(kept) < len(words))


def label_resolver(cfg: dict[str, Any] | None = None) -> Callable[[str], tuple[str, bool]]:
    """Fonction étiquette reçue → (étiquette d'intervalle, reconnue ?).

    Reconnues : code de cible, nom d'espèce, nom court ou synonyme de `cibles.yaml` (→ code de
    la cible ; `synonymes`, S99), étiquette d'intervalle du poste (`<code>_chorus`,
    `<code>_uncertain`, `false_friend`, `custom_…`), clé de `annotations.correspondances`
    (étiquette reçue → code de cible, étiquette du poste, `custom_…`, ou étiquette hors cibles
    du schéma comme `background`, `bird`, `rain` : F34, seulement comme correspondance). Une
    étiquette qui marque un doute (`_doubt` : « ? », « douteux », « cf. »…) sur une cible
    donne `<code>_uncertain`, écartée
    (S98). Inconnue : `inconnu_<nom simplifié>` (`labels.UNKNOWN_PREFIX`), écartée de
    l'apprentissage, non reconnue (S99 : avant, `custom_…`, un négatif dur). `ValueError` si
    une valeur de `annotations.correspondances` n'est elle-même pas reconnue.
    """
    from kit.annotation.etiquettes import slug
    from kit.inputs.labels import OTHER_LABELS, UNKNOWN_PREFIX
    from kit.service import CUSTOM_PREFIX, INTERVAL_LABELS

    base: dict[str, str] = {}
    for label in INTERVAL_LABELS:
        base[_label_key(label)] = label
    for target in TARGETS:
        names = (target["code"], target.get("espece"), target.get("nom_court"))
        for name in (*names, *(target.get("synonymes") or ())):
            if name:
                base[_label_key(name)] = target["code"]

    def known(text: str) -> str | None:
        if str(text).startswith((CUSTOM_PREFIX, UNKNOWN_PREFIX)):
            return str(text)
        return base.get(_label_key(text))

    # F34 : une correspondance peut aussi viser une étiquette hors cibles du schéma (fond,
    # oiseau, pluie…) ; une étiquette reçue telle quelle (« bird ») n'est pas reconnue pour
    # autant : « rain » d'un partenaire de Rain dit peut-être sa cible.
    others = {_label_key(label): label for label in OTHER_LABELS}
    table = ((cfg or {}).get("annotations") or {}).get("correspondances") or {}
    mapped: dict[str, str] = {}
    for received, wanted in table.items():
        resolved = known(str(wanted)) or others.get(_label_key(wanted))
        if resolved is None:
            raise ValueError(
                f"annotations.correspondances : {received!r} → {wanted!r}, étiquette inconnue "
                f"(attendu : un code de cible {list(TARGET_CODES)}, une étiquette du poste "
                f"(false_friend, custom_…) ou hors cibles ({', '.join(OTHER_LABELS)}))"
            )
        mapped[_label_key(received)] = resolved

    def doubtful(label: str) -> str:
        """`<code>_uncertain` pour une étiquette de cible, l'étiquette sinon."""
        code = target_of(label)
        return f"{code}_uncertain" if code is not None else label

    def resolve(raw: str) -> tuple[str, bool]:
        key = _label_key(raw)
        if not str(raw).startswith((CUSTOM_PREFIX, UNKNOWN_PREFIX)):
            # Le doute avant la correspondance : `_label_key` efface le « ? », « tir ? » aurait
            # rendu la cible de `tir` certaine (relecture du lot 9). Une correspondance écrite
            # avec son mot de doute (« strix probable » → strix) fait foi.
            plain, doubt = _doubt(raw)
            if doubt and plain and not (key != plain and key in mapped):
                found = mapped.get(plain) or base.get(plain)
                if found is not None:
                    return doubtful(found), True
        if key in mapped:
            return mapped[key], True
        found = known(raw)
        if found is not None:
            return found, True
        name = slug(str(raw))[len(CUSTOM_PREFIX) :]
        return (UNKNOWN_PREFIX + name if name else NO_LABEL), False

    return resolve


def _declared_targets(cfg: dict[str, Any] | None) -> dict[str, set[str]]:
    """`annotations.cibles_cherchees`, contrôlé : {clé telle qu'écrite : cibles}, vide pour une
    seule cible. `ValueError` si un code n'est pas une cible du détecteur."""
    table = ((cfg or {}).get("annotations") or {}).get("cibles_cherchees") or {}
    declared: dict[str, set[str]] = {}
    for pattern, codes in table.items() if len(TARGET_CODES) > 1 else ():
        codes = [codes] if isinstance(codes, str) else list(codes or [])
        unknown = [str(c) for c in codes if c not in TARGET_CODES]
        if unknown or not codes:
            raise ValueError(
                f"annotations.cibles_cherchees : {pattern!r} → {', '.join(unknown) or 'rien'}, "
                f"attendu un ou plusieurs codes de cible ({', '.join(TARGET_CODES)})"
            )
        declared[str(pattern)] = set(codes)
    return declared


def _declaration_of(name: str, declared: dict[str, set[str]]) -> str | None:
    """La première clé de `declared` qui convient à la table `name` (chemin, dossier au-dessus
    ou motif), casse ignorée : Windows et macOS ne la distinguent pas dans un nom de dossier."""
    name = name.casefold()
    for key in declared:
        pattern = key.replace("\\", "/").strip("/").casefold()
        if fnmatchcase(name, pattern) or name.startswith(f"{pattern}/"):
            return key
    return None


def searched_targets(cfg: dict[str, Any] | None) -> Callable[[list[str]], list[str] | None]:
    """Fonction tables reçues (chemins sous `annotations_recues/`) → cibles qu'elles cherchaient,
    d'après `annotations.cibles_cherchees` : {table, dossier ou motif (`dubois/*.txt`) : code, ou
    liste de codes}, le premier qui convient, casse ignorée. None = toutes : une seule cible,
    table non déclarée, ou réunion des tables d'un extrait qui les couvre toutes. `ValueError` si
    un code n'est pas une cible du détecteur (reste de S37 de l'audit de portabilité : un extrait
    entier d'une table « strix » faisait de ce qu'elle n'annote pas des négatifs de pulsatrix)."""
    declared = _declared_targets(cfg)
    if not declared:
        return lambda tables: None

    def one(name: str) -> set[str]:
        key = _declaration_of(name, declared)
        return set(TARGET_CODES) if key is None else declared[key]

    def searched(tables: list[str]) -> list[str] | None:
        found = set().union(*(one(name) for name in tables)) if tables else set(TARGET_CODES)
        return None if len(found) == len(TARGET_CODES) else [c for c in TARGET_CODES if c in found]

    return searched


def received_dir(cfg: dict[str, Any] | None = None) -> Path:
    """`<dossier du détecteur>/annotations_recues/` (le détecteur de la configuration, sinon
    celui du processus)."""
    folder = ((cfg or {}).get("detecteur") or {}).get("dossier")
    if not folder:
        from kit.core import detecteurs

        folder = detecteurs.detector_dir()
    return Path(folder) / RECEIVED_DIR_NAME


def received_tables(folder: Path) -> list[Path]:
    """Tables déposées sous `folder` (sous-dossiers compris, `TABLE_SUFFIXES`), cachées
    exclues, dans l'ordre : celles qu'`import_external` lit, et que la chaîne compte (étape
    `inventaire` et son plan). Les exports du poste posés à la racine (`kit_exports`) n'en sont
    pas : ils s'importent comme les réponses du poste (S73)."""
    exports = set(kit_exports(folder))
    out = []
    for path in sorted(folder.rglob("*")):
        rel = path.relative_to(folder).parts
        if path.is_file() and path.suffix.lower() in TABLE_SUFFIXES and path not in exports:
            if not any(part.startswith(".") for part in rel):
                out.append(path)
    return out


def kit_exports(folder: Path) -> list[Path]:
    """Exports du poste (`service.EXPORT_FILES`, « <nom>_extraits_annotes.csv »…) posés à la
    racine de `folder` : le clic 1 les importe comme les réponses du poste
    (`service.import_answers`), jamais comme une table d'un autre outil (S73)."""
    from kit.service import EXPORT_FILES

    if not Path(folder).is_dir():
        return []
    return sorted(
        p
        for p in Path(folder).iterdir()
        if p.is_file() and not p.name.startswith(".") and p.name.lower().endswith(EXPORT_FILES)
    )


# Un enregistrement de l'index : (recording_id, parties du chemin, durée, (jeu, site, micro)).
_Entry = tuple[Any, ...]


def _recording_index(con: sqlite3.Connection) -> dict[str, list[_Entry]]:
    """{nom sans extension : [(recording_id, parties du chemin, durée, (jeu, site, micro) en
    minuscules)]} de la base."""
    index: dict[str, list[_Entry]] = {}
    rows = con.execute(
        "SELECT recording_id, path, duration_s, dataset, site, mic_id FROM recordings"
    )
    for rid, path, duration, dataset, site, mic in rows:
        parts = recording_key(str(path), "path").split("/")
        meta = tuple(None if v is None else str(v).strip().lower() for v in (dataset, site, mic))
        index.setdefault(parts[-1], []).append((rid, parts, duration, meta))
    return index


# Chemin absolu de la machine de l'annotateur (Raven `Begin Path`) : « C:/… », « /home/… ».
_ABSOLUTE = re.compile(r"^([a-z]:)?/|^//", re.IGNORECASE)


# Extensions audio retirées d'emblée d'un nom cité par une table ; une autre (`audio.suffixes`
# du détecteur, `.wac`, « .labels »…) l'est ensuite, si le nom est introuvable.
_CITED_SUFFIXES = (*AUDIO_SUFFIXES, *CONVERTIBLE_SUFFIXES, *UNREADABLE_SUFFIXES)


def _cited_parts(path: str) -> list[str]:
    """Dossiers et nom d'un chemin cité, comme `recording_key(…, "path")`, mais seule une
    extension audio connue est retirée : « 5815.180103120000 » (SoundTrap), tiré du nom de sa
    table, n'en a pas et garde son point."""
    path = path.rstrip("/")
    if Path(path).suffix.lower() not in _CITED_SUFFIXES:
        path += ".wav"  # retirée par `recording_key`, à la place d'une fausse extension
    return recording_key(path, "path").split("/")


def match_recording(
    index: dict[str, list[_Entry]],
    file: str,
    *,
    where: tuple[Any, Any, Any] | None = None,
    folder: str | None = None,
) -> tuple[tuple[str, Any] | None, str]:
    """((recording_id, durée) ou None, statut) de l'enregistrement que désigne `file` : statut
    « ok », « introuvable » (aucun enregistrement de ce nom), « ambigu » (plusieurs, que les
    dossiers donnés ne départagent pas) ou « dossier différent » (S74).

    Règle : même nom sans extension audio (`_cited_parts`), à la casse près ; introuvable ainsi,
    le nom est relu sans ce qui suit son dernier point, quel qu'il soit. S'il y en a plusieurs
    (AudioMoth : le même nom sur chaque carte), les dossiers de `file`, du plus proche au plus
    lointain, doivent correspondre à ceux du chemin en base jusqu'à n'en laisser qu'un. Un chemin
    complet de la machine de l'annotateur (Raven `Begin Path`) convient donc. Les parties « . »
    (`./bois/…`) sont ignorées.

    S74 : un chemin relatif (celui d'un CSV, relatif à `audio/`) doit correspondre en entier,
    dossier par dossier depuis le nom, au chemin en base : `lisiere/m1/enreg_008` ne désigne
    pas l'unique `bois/m1/enreg_008` (« dossier différent », compté, non importé : sa carte
    n'est peut-être pas encore inventoriée). Un chemin absolu, de la machine de l'annotateur,
    peut avoir d'autres dossiers au-dessus (`C:/Users/…/Bureau/`) : il n'est écarté que s'il
    cite un dossier du chemin en base, le plus haut trouvé servant d'ancre, puis, sous cette
    ancre, un dossier que ce chemin n'a pas (`E:/jeu1/lisiere/m1/enreg_008` contre
    `jeu1/bois/m1/enreg_008` : « dossier différent ») ; `_anchored_conflict`.

    F14 : encore ambigu, `where` (jeu, site, micro écrits dans la table, None pour une colonne
    absente) garde ceux dont la base dit les mêmes ; puis `folder` (dossier de la table sous
    `annotations_recues/`), devant un nom écrit sans dossier ou un chemin absolu, se lit comme
    ses dossiers."""
    query = str(file).replace("\\", "/").strip()
    parts = _cited_parts(query) if query else [""]
    if query and parts[-1] not in index:  # extension d'`audio.suffixes`, « <audio>.labels »…
        parts = recording_key(query, "path").split("/")
    parts = [p for p in parts[:-1] if p not in (".", "")] + parts[-1:]
    absolute = bool(_ABSOLUTE.match(query))
    found = index.get(parts[-1], [])
    if not found:
        return None, "introuvable"
    if len(parts) > 1:  # S74 : chemin relatif en entier, chemin absolu sans contradiction
        if absolute:
            kept = [f for f in found if not _anchored_conflict(f[1], parts)]
        else:
            kept = [f for f in found if _tail_matches(f[1], parts)]
        if not kept:
            return None, "dossier différent"
        found = kept
    depth = 1
    while len(found) > 1 and depth < len(parts):
        depth += 1
        narrowed = [f for f in found if len(f[1]) >= depth and f[1][-depth:] == parts[-depth:]]
        if not narrowed:
            break
        found = narrowed
    if len(found) > 1 and where is not None and any(w is not None for w in where):
        wanted = tuple(None if w is None else str(w).strip().lower() for w in where)
        found = [
            f
            for f in found
            if len(f) > 3 and all(w is None or w == m for w, m in zip(wanted, f[3], strict=True))
        ] or found
    if len(found) > 1 and folder and (len(parts) == 1 or absolute):
        # Le nom n'a déjà plus d'extension : seul le dossier est à lire.
        hint = [p for p in recording_key(f"{folder}/x", "path").split("/")[:-1] if p]
        hint.append(parts[-1])
        found = [f for f in found if _tail_matches(f[1], hint)] or found
    if len(found) == 1:
        return (found[0][0], found[0][2]), "ok"
    return None, "ambigu"


def _anchored_conflict(stored: list[str], cited: list[str]) -> bool:
    """Le chemin absolu `cited` contredit-il le chemin en base `stored` ? Ancre : le plus haut
    dossier de `stored` que `cited` nomme (sa dernière occurrence) ; contradiction si, sous
    l'ancre, `cited` nomme un dossier que `stored` n'a pas sous elle. Sans ancre (copie sur le
    Bureau, carte renommée), pas de contradiction : les homonymes se départagent ensuite."""
    folders = cited[:-1]
    for k, name in enumerate(stored[:-1]):
        if name in folders:
            at = len(folders) - 1 - folders[::-1].index(name)
            return not set(folders[at + 1 :]) <= set(stored[k + 1 : -1])
    return False


def _tail_matches(stored: list[str], cited: list[str]) -> bool:
    """Les parties du chemin cité correspondent-elles à celles du chemin en base, depuis le
    nom, sur toute la longueur commune ?"""
    n = min(len(stored), len(cited))
    return stored[-n:] == cited[-n:]


def _merged(ranges: list[tuple[float, float]]) -> list[tuple[float, float]]:
    """Plages qui se recouvrent ou se touchent, réunies."""
    out: list[list[float]] = []
    for a, b in sorted(ranges):
        if out and a <= out[-1][1]:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return [(a, b) for a, b in out]


def _groups(
    intervals: list[tuple], margin_s: float, limit: float
) -> list[tuple[tuple[float, float], list[int]]]:
    """[((début, fin), numéros des intervalles)] des extraits partiels : intervalles élargis de
    `margin_s`, ceux qui se recouvrent réunis ; bornes au centième, comme `append_span` les
    range."""
    ranges = _merged([(max(0.0, i[0] - margin_s), min(limit, i[1] + margin_s)) for i in intervals])
    return [
        (
            (round(a, 2), round(b, 2)),
            [k for k, i in enumerate(intervals) if i[0] >= a - 1e-9 and i[1] <= b + 1e-9],
        )
        for a, b in ranges
    ]


def _channel(value: Any, width: Any = None) -> int | None:
    """Piste d'un intervalle reçu : 0, 1, 2… ou None (vide, NaN, ou piste que le fichier n'a
    pas : `width`, nombre de pistes de l'enregistrement, inconnu = toute piste)."""
    if value is None or (isinstance(value, float) and value != value):
        return None
    track = int(value)
    try:
        n = int(width)
    except (TypeError, ValueError):
        return track
    return track if track < max(n, 1) or (n == 1 and track <= 1) else None


def _ours(source: Any, annotator: Any, conditions: Any, wanted: str) -> bool:
    """Extrait d'un import précédent de la même famille : source `external`, même annotateur,
    rangé par `import_external` (`conditions.import`)."""
    if source != SOURCE or annotator != wanted:
        return False
    try:
        return (json.loads(conditions) or {}).get("import") == RECEIVED_DIR_NAME
    except (TypeError, ValueError, AttributeError):
        return False


def _source_tables(conditions: Any) -> list[str] | None:
    """`conditions.fichiers_source` d'un extrait importé (tables dont il vient), ou None."""
    try:
        found = (json.loads(conditions) or {}).get("fichiers_source")
    except (TypeError, ValueError, AttributeError):
        return None
    return [str(t) for t in found] if isinstance(found, list) else None


def _stored_targets(conditions: Any) -> list[str] | None:
    """`conditions.targets` d'un extrait importé (cibles cherchées), ou None : toutes."""
    try:
        found = (json.loads(conditions) or {}).get("targets")
    except (TypeError, ValueError, AttributeError):
        return None
    return [c for c in TARGET_CODES if c in found] if isinstance(found, list) else None


def _searched_change(old: list[str] | None, new: list[str] | None) -> list[tuple[str, str]]:
    """[(cibles cherchées rangées, cibles déclarées maintenant)] si elles diffèrent, sinon []."""
    if old == new:
        return []
    before, after = ("toutes" if codes is None else ", ".join(codes) for codes in (old, new))
    return [(f"cibles cherchées {before}", after)]


def _last_searched(state: dict[str, Any], which: set[int] | None = None) -> dict[tuple, Any]:
    """{(début, fin, tables) : cibles cherchées} de la dernière version de chaque extrait importé
    (`_history`, `imported`), ou des seuls numéros `which` : une version relue remplace l'ancienne,
    restée en base."""
    return {
        (round(a, 2), round(b, 2), frozenset(tables)): targets
        for j, (a, b, tables, targets) in enumerate(state["imported"])
        if which is None or j in which
    }


# Bornes d'extrait et d'intervalle rangées au centième (`append_span`) : 5 ms d'écart au plus.
_ROUNDING_S = 0.006


def _covers(s0: float, s1: float, a: float, b: float) -> bool:
    """L'extrait [s0, s1] couvre-t-il entièrement l'intervalle [a, b] (au centième près) ?"""
    return s0 <= a + _ROUNDING_S and s1 >= b - _ROUNDING_S


class _Heard(NamedTuple):
    """Un extrait écouté : bornes, cibles cherchées (« a|b », None : toutes), piste écoutée (None :
    inconnue), étiquette du reste de l'extrait, rang de version (`dataset.version_rank`)."""

    start: float
    end: float
    searched: str | None = None
    channel: int | None = None
    other_label: str = "background"
    rank: int = 0


def _history(
    con: sqlite3.Connection, rid: str, annotator: str, length: float | None
) -> dict[str, Any]:
    """Ce que la base sait déjà de l'enregistrement `rid`, pour `import_external`. Famille :
    les extraits `_ours` (source `external`, même annotateur, rangés par `import_external`).

    - `listened` : il a un extrait hors de la famille (poste, autre annotateur), ou un extrait
      de la famille qui ne couvre pas tout le fichier (import partiel d'avant, `--partiel`) :
      un extrait entier par-dessus effacerait ce qui y est tracé, ou changerait en fond ce que
      l'import partiel n'avait pas relevé ;
    - `foreign` : bornes des intervalles des extraits hors de la famille ;
    - `imported` : [(début, fin, tables, cibles cherchées)] des extraits de la famille
      (`fichiers_source`, `targets` : None = toutes) ;
    - `stored` : [((début, fin) au centième, marque, tables)] des intervalles de la famille
      encore valables (`dataset.current_intervals` sur tous les extraits de l'enregistrement) ;
      marque : `_mark` (étiquette, piste, bande) ; tables : celles de leur extrait ;
    - `ever` : bornes (au centième) de tous les intervalles de la famille, corrigés compris ;
    - `heard` : il a un extrait hors de la famille (poste, autre annotateur) ;
    - `decisions` : extraits hors de la famille (`_Heard`) et leurs intervalles encore valables
      [(début, fin, étiquette)], ceux du poste (`poste`) à part de ceux d'autres tables reçues
      (`tables`), pour `_disagreement` ;
    - `removed` : [(début, fin, cible, piste)] des intervalles corrigés depuis, de toute origine.

    Limite : sans durée en base (`length` None), un extrait de la famille ne passe pour partiel
    que s'il commence après 0."""
    from kit.inputs.dataset import _searched, current_intervals, version_rank
    from kit.service import _channel as stored_channel

    rows = con.execute(
        "SELECT span_id, start_s, end_s, source, annotator, conditions, created_at, other_label "
        "FROM spans WHERE recording_id = ? ORDER BY span_id",
        (rid,),
    ).fetchall()
    family = {r[0] for r in rows if _ours(r[3], r[4], r[5], annotator)}
    partial = any(
        r[1] > _ROUNDING_S or (length is not None and r[2] < length - _ROUNDING_S)
        for r in rows
        if r[0] in family
    )
    imported = [
        (float(r[1]), float(r[2]), set(_source_tables(r[5]) or ()), _stored_targets(r[5]))
        for r in rows
        if r[0] in family
    ]
    marks = ", ".join("?" * len(rows)) or "NULL"
    intervals = pd.DataFrame(
        con.execute(
            "SELECT span_id, start_s, end_s, label, channel, f_min_hz, f_max_hz "
            f"FROM intervals WHERE span_id IN ({marks})",
            [r[0] for r in rows],
        ).fetchall(),
        columns=["span_id", "start_s", "end_s", "label", "channel", "f_min_hz", "f_max_hz"],
    )
    intervals["recording_id"] = rid
    intervals["row"] = range(len(intervals))
    foreign = [
        (float(a), float(b))
        for s, a, b in intervals[["span_id", "start_s", "end_s"]].itertuples(index=False)
        if s not in family
    ]
    spans = pd.DataFrame(  # S93 : created_at, pour l'ordre des versions (`version_rank`)
        [(*r[:3], r[6]) for r in rows], columns=["span_id", "start_s", "end_s", "created_at"]
    )
    spans["recording_id"] = rid
    valid = current_intervals(spans, intervals) if len(intervals) else intervals
    width = con.execute(
        "SELECT channels FROM recordings WHERE recording_id = ?", (rid,)
    ).fetchone()
    tables_of = {r[0]: frozenset(_source_tables(r[5]) or ()) for r in rows}
    stored = [
        (
            (round(float(row.start_s), 2), round(float(row.end_s), 2)),
            _mark(row.label, row.channel, row.f_min_hz, row.f_max_hz, width and width[0]),
            tables_of[row.span_id],
        )
        for row in valid[valid["span_id"].isin(family)].itertuples(index=False)
    ]
    decisions: dict[str, tuple[list, list]] = {"poste": ([], []), "tables": ([], [])}
    who = {r[0]: "tables" if r[3] == SOURCE else "poste" for r in rows if r[0] not in family}
    rank = version_rank(spans)
    for r in rows:
        if r[0] in who:
            track = (json.loads(r[5]) if r[5] else {}).get("channel_listened")
            decisions[who[r[0]]][0].append(
                _Heard(
                    start=float(r[1]),
                    end=float(r[2]),
                    searched=_searched(r[5], r[6]),
                    channel=stored_channel(track, width and width[0]),
                    other_label=r[7],
                    rank=rank[r[0]],
                )
            )
    for s, a, b, label in valid[["span_id", "start_s", "end_s", "label"]].itertuples(index=False):
        if s in who:
            decisions[who[s]][1].append((float(a), float(b), label))
    own = intervals[intervals["span_id"].isin(family)]
    lost = intervals[~intervals["row"].isin(valid["row"])]
    return {
        "stored": stored,
        "ever": {
            (round(float(a), 2), round(float(b), 2))
            for a, b in own[["start_s", "end_s"]].itertuples(index=False)
        },
        "decisions": decisions,
        "removed": [
            (
                float(row.start_s),
                float(row.end_s),
                target_of(row.label),
                stored_channel(row.channel, width and width[0]),
            )
            for row in lost.itertuples(index=False)
        ],
        "heard": len(family) < len(rows),
        "listened": len(family) < len(rows) or partial,
        "foreign": foreign,
        "imported": imported,
    }


def _judged(a: float, b: float, start: float, end: float, label: str) -> bool:
    """La plage écoutée [a, b] juge-t-elle une partie de l'intervalle [start, end] ? Oui si une
    fenêtre entièrement écoutée pourrait en devenir positive : même seuil du bord coupé que
    `dataset.interval_labels` (`labels.edges_of`, au plus la moitié de l'intervalle)."""
    common = min(b, end) - max(a, start)
    if common <= 0 or _covers(a, b, start, end) or (a > start and b < end):
        return common > 0
    first, last = edges_of(label)
    return common >= min((end - start) / 2, first if a <= start else last) - 1e-6


def _uncovered(a: float, b: float, traced: list[tuple[float, float]]) -> list[tuple]:
    """Les morceaux de [a, b] qu'aucune plage de `traced` ne couvre."""
    out, at = [], a
    for i, j in [*_merged(traced), (b, b)]:
        if i > at + _ROUNDING_S:
            out.append((at, min(i, b)))
        at = max(at, j)
    return out


def _contradicted(
    extracts: list[_Heard], traced: list[tuple], start: float, end: float, label: str
) -> str | None:
    """Ce que des écoutes disent de l'intervalle reçu, plage écoutée par plage écoutée (extraits
    qui se touchent réunis), même partielle. Du plus fort au plus faible :

    - « contre » : sur une des plages, rien de la cible n'est tracé, ou seulement un doute là où
      la table est sûre ;
    - « bornes » : un chant y est tracé, mais l'intervalle reçu en déborde dans la plage écoutée ;
    - « doute » : douteux des deux côtés, là où rien n'est tracé ;
    - « accord » : tout ce qui a été écouté de l'intervalle est dans un chant tracé ;
    - None : aucune écoute ne l'a jugé."""
    code, unsure = target_of(label), label in UNCERTAIN_LABELS
    same = [
        (i, j)
        for i, j, other in traced
        if target_of(other) == code and (unsure or other not in UNCERTAIN_LABELS)
    ]
    said = set()
    for a, b in _merged([(e.start, e.end) for e in extracts]):
        if not _judged(a, b, start, end, label):
            continue
        p0, p1 = max(a, start), min(b, end)
        common = [(i, j) for i, j in same if min(j, p1) > max(i, p0)]
        said.add("accord" if common else None)
        for q0, q1 in _uncovered(p0, p1, common):
            # Reste très court entre le chant tracé et la limite de l'écoute : aucune fenêtre
            # entièrement écoutée ne le voit sans voir aussi le chant tracé.
            if common and (q0 == a or q1 == b) and q1 - q0 < min(edges_of(label)):
                continue
            # L'étiquette du reste de l'extrait, comme pour une fenêtre de fond : l'extrait qui en
            # couvre le plus, le plus récent à égalité.
            last = max(
                extracts, key=lambda e: (round(min(e.end, q1) - max(e.start, q0), 2), e.rank)
            )
            rest = last.other_label
            if unsure and (rest in (f"{code}_uncertain", "uncertain") or is_unknown(rest)):
                said.add("doute")
            else:
                said.add("bornes" if common else "contre")
    return next((v for v in ("contre", "bornes", "doute", "accord") if v in said), None)


def _disagreement(
    state: dict[str, Any], start: float, end: float, label: str, channel: int | None = None
) -> str | None:
    """Ce que les écoutes d'ailleurs disent de l'intervalle reçu [start, end] d'une cible, sûr ou
    douteux, sur la piste `channel` (None : inconnue) :

    - « poste » : une écoute au poste le contredit (`_contradicted`), même si elle n'en couvre
      qu'une partie ;
    - « bornes » : le poste y a tracé un chant, et l'intervalle reçu en déborde dans la partie
      écoutée : le ranger rendrait positif ce que le poste a jugé sans l'espèce ;
    - « doute » : douteux, là où le poste a répondu un doute pour le reste de l'extrait ;
    - « tables », « bornes_tables » : les deux mêmes désaccords, avec une table reçue sous un
      autre annotateur ;
    - « piste » : le poste le contredit, mais n'a écouté qu'une autre piste ;
    - None : rien à dire.

    Une écoute qui cherchait une autre cible ne dit rien. Une écoute d'une autre piste non plus,
    sauf si elle a déjà remplacé ce chant en base (`removed`) : `dataset.current_intervals` ne
    regarde pas la piste, et un chant retiré ne revient pas. Une étiquette hors cibles n'est
    jamais contredite : elle ne crée aucun positif. Le poste est lu d'abord ; s'il est d'accord,
    les autres tables ne comptent pas."""
    code = target_of(label)
    if code is None:
        return None

    def same_track(other: int | None) -> bool:
        return channel is None or other is None or other == channel

    was_removed = any(
        target == code and same_track(track) and min(b, end) > max(a, start)
        for a, b, target, track in state["removed"]
    )
    elsewhere = None
    for who in ("poste", "tables"):
        extracts, traced = state["decisions"][who]
        extracts = [e for e in extracts if e.searched is None or code in e.searched.split("|")]
        here = [e for e in extracts if was_removed or same_track(e.channel)]
        verdict = _contradicted(here, traced, start, end, label)
        if verdict == "contre":
            return who
        if who == "tables":
            return elsewhere or ("bornes_tables" if verdict == "bornes" else None)
        if verdict is not None:
            return None if verdict == "accord" else verdict
        if _contradicted(extracts, traced, start, end, label) in ("contre", "bornes"):
            elsewhere = "piste"
    return elsewhere


# Réponse de `_disagreement` et clé du rapport d'`import_external` où elle est comptée.
_DISAGREEMENTS = (
    ("poste", "conflits"),
    ("bornes", "bornes_du_poste"),
    ("tables", "desaccords"),
    ("bornes_tables", "bornes_entre_tables"),
    ("piste", "autres_pistes"),
    ("doute", "doutes_connus"),
)


def _already(
    con: sqlite3.Connection, rid: str, start: float, end: float, annotator: str, tables: list[str]
) -> bool:
    """Extrait déjà importé : même enregistrement, mêmes bornes (au centième, comme
    `append_span` les range), même annotateur, mêmes tables reçues (`fichiers_source`)."""
    rows = con.execute(
        "SELECT conditions FROM spans WHERE recording_id = ? AND ABS(start_s - ?) < 0.006 "
        "AND ABS(end_s - ?) < 0.006 AND annotator IS ? AND source = ?",
        (rid, round(start, 2), round(end, 2), annotator, SOURCE),
    ).fetchall()
    for (conditions,) in rows:
        found = _source_tables(conditions)
        if found is not None and sorted(found) == tables:
            return True
    return False


ABSENT, REMOVED = "(absente)", "(retirée)"
DEFAULT_ANNOTATOR = "externe"

# Un intervalle rangé (`_history`, `stored`) : ((début, fin), marque, tables de son extrait).
_Stored = tuple[tuple[float, float], tuple, frozenset]


def _mark(label: Any, channel: Any, f_min: Any, f_max: Any, width: Any = None) -> tuple:
    """(étiquette, piste, fréquence basse, haute) comparables d'un intervalle, comme
    `append_span` les range : piste ramenée à celles du fichier (`width`), bande au dixième."""
    from kit.service import _band
    from kit.service import _channel as stored_channel

    return (str(label), stored_channel(channel, width), *_band(f_min, f_max))


def _gone(state: dict[str, Any], reading: dict[tuple, set], read: set[str]) -> list[_Stored]:
    """Intervalles rangés, encore valables, que leurs tables ne disent plus : toutes lues cette
    fois (`read`), aucune ne donne cette étiquette, cette piste et cette bande à ces bornes
    (`reading`, {(début, fin) : marques}). D'une table absente du dossier ou illisible, on ne
    sait rien : ses intervalles n'y sont jamais."""
    return [
        e for e in state["stored"] if e[2] and e[2] <= read and e[1] not in reading.get(e[0], ())
    ]


def _changed(
    state: dict[str, Any], reading: dict[tuple, set], gone: list[_Stored]
) -> list[tuple[str, str]]:
    """[(étiquette rangée, étiquette lue maintenant)] de ce qui se lirait autrement dans une table
    déjà importée : correspondance ou synonyme ajouté depuis, table corrigée sous le même nom
    (bornes, bande, piste, ligne retirée), import d'avant S99 (`custom_…`, négatif, au lieu
    d'`inconnu_…`, écarté). `state` : `_history` ; `reading` : {(début, fin) : marques lues} ;
    `gone` : `_gone`. Un intervalle absent de la base ne compte que si personne n'a réécouté
    l'enregistrement ailleurs (sinon c'est une correction faite au poste), ou s'il n'y a jamais
    été rangé (ligne ajoutée à la table depuis : aucune écoute ne l'a corrigé)."""

    def names(marks: set[tuple]) -> str:
        return " ou ".join(sorted({m[0] for m in marks}))

    out = []
    stored, dropped = (
        _by_key([e[0] for e in v], [e[1] for e in v]) for v in (state["stored"], gone)
    )
    for key in sorted(set(reading) | set(dropped)):
        had, old = stored.get(key, set()), dropped.get(key, set())
        new = reading.get(key, set()) - had
        if new and not had:
            if not state["heard"] or key not in state["ever"]:
                out += [(ABSENT, mark[0]) for mark in new]
            continue
        for mark in new:
            same = [m for m in old or had if m[0] == mark[0]]
            if same:
                what = "bande" if any(m[1] == mark[1] for m in same) else "piste"
                out.append((mark[0], f"{mark[0]} ({what} corrigée)"))
            else:
                out.append((names(old or had), mark[0]))
        if old and not new:
            out.append((names(old), REMOVED))
    return out


def _by_key(keys: list[tuple], marks: list[tuple]) -> dict[tuple, set]:
    """{(début, fin) : marques} des intervalles lus."""
    out: dict[tuple, set] = {}
    for key, mark in zip(keys, marks, strict=True):
        out.setdefault(key, set()).add(mark)
    return out


def _conditions(tables: list[str], searched: list[str] | None) -> dict[str, Any]:
    """`conditions` d'un extrait importé : ses tables, sa famille, les cibles cherchées."""
    out: dict[str, Any] = {"fichiers_source": tables, "import": RECEIVED_DIR_NAME}
    return out if searched is None else out | {"targets": searched}


def _table_owners(con: sqlite3.Connection) -> dict[str, str]:
    """{table reçue : annotateur sous lequel elle a été importée la première fois}."""
    owners: dict[str, str] = {}
    for annotator, conditions in con.execute(
        "SELECT annotator, conditions FROM spans WHERE source = ? ORDER BY span_id", (SOURCE,)
    ):
        if annotator is not None and _ours(SOURCE, annotator, conditions, annotator):
            for name in _source_tables(conditions) or ():
                owners.setdefault(name, annotator)
    return owners


def _reread_command(annotator: str | None, complete_files: bool, folder: Path | None) -> str:
    """La commande qui reprend les tables de cet import, avec les options qu'il avait."""
    parts = ["kit <détecteur> import-annotations --relire"]
    if not complete_files:
        parts.append("--partiel")
    if annotator is not None:
        parts.append(f'--annotateur "{annotator}"')
    if folder is not None:
        parts.append(f'--dossier "{folder}"')
    return " ".join(parts)


def _no_longer_cited(
    con: sqlite3.Connection, annotator: str | None, cited: dict[str, set[str]], read: set[str]
) -> dict[str, int]:
    """{chemin de l'enregistrement : intervalles encore valables} des enregistrements déjà
    importés que leurs tables, toutes lues cette fois (`read`), ne citent plus. `cited` :
    {recording_id : tables qui y ont une ligne valable}. `annotator` None : tous."""
    families: dict[tuple[str, str], set[str]] = {}
    for rid, who, conditions in con.execute(
        "SELECT recording_id, annotator, conditions FROM spans WHERE source = ?", (SOURCE,)
    ):
        if who is not None and annotator in (None, who) and _ours(SOURCE, who, conditions, who):
            families.setdefault((rid, who), set()).update(_source_tables(conditions) or ())
    out: Counter = Counter()
    for (rid, who), tables in families.items():
        if not tables & read or tables & cited.get(rid, set()):
            continue
        n = len(_gone(_history(con, rid, who, None), {}, read))
        if n:
            path = con.execute("SELECT path FROM recordings WHERE recording_id = ?", (rid,))
            out[str(path.fetchone()[0])] += n
    return dict(out)


def import_external(
    con: sqlite3.Connection,
    cfg: dict[str, Any],
    folder: Path | None = None,
    *,
    annotator: str | None = None,
    complete_files: bool = True,
    margin_s: float = MARGIN_S,
    reread: bool = False,
) -> dict[str, Any]:
    """Range dans la base les bases annotées déposées dans `folder` (défaut : `received_dir`).

    Toutes les tables (`read_external_annotations`) sont lues d'abord et leurs lignes
    regroupées par enregistrement (`match_recording`) : deux tables sur le même fichier (une
    table par cible, par annotateur), ou un fichier écrit de deux façons (nom seul, chemin
    complet), donnent les intervalles d'un même extrait, jamais deux extraits dont le second
    effacerait le premier (`dataset.current_intervals` : un extrait plus récent qui couvre un
    intervalle le remplace). Un intervalle reçu deux fois à l'identique (mêmes bornes au
    centième, étiquette, piste, bande) ne compte qu'une fois (`doublons`).

    Avec `complete_files` (défaut), un extrait couvre l'enregistrement entier (0 à sa durée en
    base) : ce qui n'y est pas annoté est du fond (`background`), à ne choisir que si
    l'annotateur a tout relevé dans chaque fichier ; sinon, un extrait par groupe
    d'intervalles, chacun élargi de `margin_s` (`MARGIN_S`), sans fond. Un enregistrement déjà
    écouté ailleurs (poste, autre annotateur : tout extrait hors de cette famille d'imports) ou
    déjà importé en extraits partiels (`--partiel` d'avant : `_history`) n'a jamais d'extrait
    entier par-dessus : il passe en extraits partiels, compté (`deja_annotes`). En extraits
    partiels, un intervalle d'une table déjà importée sur cet enregistrement (citée dans
    `fichiers_source` d'un extrait de la famille qui le couvre) n'est pas repris : sinon un
    extrait neuf, plus récent, rétablirait à chaque relance un intervalle corrigé depuis au
    poste (`dataset.current_intervals`), ou changerait en fond le reste d'un import partiel.
    Un extrait partiel qui couvrirait entièrement un intervalle encore valable (il le
    remplacerait) n'est pas rangé, compté (`chevauchements`) : intervalle tracé ailleurs, ou
    importé avant d'une autre table, sauf s'il reprend ses bornes (même intervalle réimporté).

    Désaccords (`_disagreement`) : la dernière décision humaine sur l'extrait l'emporte. Une table
    ne dit pas quand elle a été écrite, et sa date d'import n'est pas celle d'une écoute : un
    chant reçu là où une écoute du poste n'a rien gardé de la cible n'est pas rangé, compté
    (`conflits`) et dit à chaque import, jusqu'à une nouvelle écoute au poste ; de même s'il
    dépasse de la plage écoutée (le ranger ferait des positifs dans la partie écoutée). Avant,
    une table neuve ou renommée faisait revenir un chant retiré au poste, sans un mot. Un chant
    que le poste a tracé plus court n'est pas rangé non plus : les bornes du poste sont gardées,
    et c'est dit (`bornes_du_poste`). Face à une table d'un autre annotateur, aucune des deux
    n'est connue comme la dernière : le chant est rangé, comme avant, et le désaccord est dit
    (`desaccords`, `bornes_entre_tables`), une fois. Sur une piste que le
    poste n'a pas écoutée : rangé et dit (`autres_pistes`). Douteux là où le poste doutait déjà
    de tout l'extrait : rien à ranger (`doutes_connus`), ces fenêtres sont déjà écartées, et les
    marges de l'extrait importé en feraient du fond.

    Les intervalles gardent leur bande (Hz) et leur piste ; l'étiquette reçue, si elle diffère
    de celle rangée, est gardée en commentaire de l'intervalle. Écrit par
    `service.append_span` (source `external`, annotateur `annotator`,
    `conditions.fichiers_source` = liste triée des tables, chemins sous `folder`, dont
    viennent les intervalles de l'extrait ; `conditions.import` = `annotations_recues` ;
    `conditions.targets` = cibles que ces tables cherchaient, si elles sont déclarées et qu'il
    en manque : `searched_targets`, S37).

    Idempotent : un extrait de même enregistrement, mêmes bornes, même annotateur et mêmes
    tables est sauté (`deja_importes`), et en extraits partiels les tables déjà importées ne
    sont pas reprises (l'extrait de la famille qui les contient compte dans `deja_importes`).
    Une table déjà importée qui se lirait autrement (`_changed` : correspondance ajoutée, table
    corrigée sous le même nom, bornes, bande, piste ou ligne retirée ; cibles cherchées
    déclarées depuis) est comptée (`a_relire`), pas reprise ; `reread`
    (`import-annotations --relire`, commande complète dans `commande`) range alors une nouvelle
    version des extraits touchés (`relus`), sauf pour un enregistrement réécouté ailleurs, à
    corriger au poste (`a_corriger`). En extraits partiels, un intervalle que ses tables ne
    disent plus (`_gone` : ligne retirée ou déplacée) ne bloque plus l'extrait qui le couvre ;
    si aucun ne le couvre, un extrait sans intervalle, étiquette `uncertain` (ni positif ni
    fond : la table ne dit pas ce qui s'y entend), le remplace (`retires`). Une ligne neuve à
    côté d'un intervalle déjà rangé attend aussi `reread`, qui les réunit. Un enregistrement
    que ses tables ne citent plus du tout n'est jamais repris, seulement dit (`plus_cites`) :
    l'annotateur a pu le retirer, ou son nom devenir ambigu.

    `annotator` : None (défaut) = « externe », ou, pour une table déjà importée (même chemin
    sous `folder`), l'annotateur de son premier import (`_table_owners`) : le clic 1 et
    `--relire` sans `--annotateur` reconnaissent ainsi une table importée sous un nom. Un nom
    donné ne reconnaît que les imports de ce nom ; les tables importées sous un autre sont
    dites (`autre_annotateur`).
    Limites : deux tables de même chemin dans deux `folder` passent pour la même ; une table
    ajoutée plus tard sur un enregistrement déjà importé en entier, jamais écouté ailleurs,
    donne un nouvel extrait entier qui reprend aussi les intervalles des tables d'avant
    (comptés de nouveau dans `intervalles`) ; une table retirée du dossier n'est plus reprise
    par l'extrait suivant.

    Rapport : `fichiers` (tables lues), `lignes`, `extraits` (ajoutés), `deja_importes`,
    `intervalles` (ajoutés), `n_<code>` (intervalles ajoutés de chaque cible, chœurs et douteux
    compris), `relus` (extraits rangés de nouveau par `reread`), `retires` (intervalles que leur
    table ne dit plus, remplacés par un extrait sans intervalle), `a_relire` (« rangée → lue » →
    nombre d'intervalles, non repris), `a_corriger` (enregistrements réécoutés dont l'étiquette
    reçue se lirait autrement), `plus_cites` (enregistrement que ses tables ne citent plus →
    intervalles gardés), `autre_annotateur` (table → annotateur de son premier import),
    `commande` (à lancer pour reprendre), à plusieurs cibles `cibles_cherchees` (cibles cherchées,
    ou « toutes » → extraits ajoutés) et `cibles_cherchees_inutiles` (clés de
    `annotations.cibles_cherchees` qui n'ont servi à aucune table du dossier), `autres`
    (étiquettes reconnues hors cibles, par étiquette), `inconnus` (étiquette reçue → nombre,
    rangées en `inconnu_…`, écartées), `introuvables` (absents de la base et du disque),
    `non_inventories` (présents sous `paths.raw` mais pas en base : format à convertir, fichier
    vide ou illisible, S75), `ambigus` et `dossiers_differents` (S74) (fichier → nombre de
    lignes, non importées), `ignorees` ([(table, raison)] : tables sans colonne de temps ni
    d'étiquette, F13), `lignes_ecartees` (bornes illisibles ou vides, hors de
    l'enregistrement, fichier entier sans durée en base), `doublons` (intervalles reçus deux
    fois, sélections Raven en double), `pistes_hors_fichier`
    (intervalles sur une piste que leur fichier n'a pas, rangés sans piste), `deja_annotes`
    (enregistrements écoutés ailleurs, importés en extraits partiels), `chevauchements`
    (fichier → extraits non rangés), `conflits`, `bornes_du_poste`, `desaccords`,
    `bornes_entre_tables`, `autres_pistes` et `doutes_connus`
    (fichier → [« début-fin s étiquette »] : chants reçus que le poste contredit, non rangés ;
    qui débordent du chant tracé au poste, non rangés ; qu'une autre table contredit, rangés ;
    qui débordent du chant d'une autre table, rangés ; sur une piste que le poste n'a pas
    écoutée, rangés ; douteux aussi au poste, non rangés), `erreurs` ([(tables, message)] :
    table illisible, extrait refusé, export du poste dans un sous-dossier), `exports_du_poste`
    (exports du poste à la racine, laissés à `service.import_answers`, S73). Jamais d'erreur muette.
    """
    from kit.service import append_span

    command = _reread_command(annotator, complete_files, folder)
    folder = Path(folder) if folder is not None else received_dir(cfg)
    if not folder.is_dir():
        raise FileNotFoundError(f"dossier des annotations reçues introuvable : {folder}")
    resolve = label_resolver(cfg)
    searched_by = searched_targets(cfg)
    index = _recording_index(con)
    counts: Counter = Counter()
    report: dict[str, Any] = {
        "dossier": str(folder),
        "fichiers": 0,
        "lignes": 0,
        "extraits": 0,
        "deja_importes": 0,
        "relus": 0,
        "retires": 0,
        "a_relire": {},
        "a_corriger": 0,
        "plus_cites": {},
        "autre_annotateur": {},
        "commande": command,
        "cibles_cherchees": {},
        "cibles_cherchees_inutiles": [],
        "intervalles": 0,
        **{f"n_{code}": 0 for code in TARGET_CODES},
        "autres": {},
        "inconnus": {},
        "introuvables": {},
        "non_inventories": {},
        "ambigus": {},
        "dossiers_differents": {},
        "ignorees": [],
        # S73 : exports du poste posés à la racine, importés comme ses réponses
        "exports_du_poste": [p.name for p in kit_exports(folder)],
        "lignes_ecartees": 0,
        "doublons": 0,
        "pistes_hors_fichier": 0,
        "deja_annotes": 0,
        "chevauchements": {},
        "conflits": {},
        "bornes_du_poste": {},
        "desaccords": {},
        "bornes_entre_tables": {},
        "autres_pistes": {},
        "doutes_connus": {},
        "erreurs": [],
    }
    others, unknown, missing, ambiguous, overlaps, asked = (Counter() for _ in range(6))
    elsewhere, absent, stale = Counter(), Counter(), Counter()
    raw = _raw_root(cfg)
    owners = _table_owners(con)
    read: set[str] = set()  # tables lues, un export ou une table illisible exclus
    cited: dict[str, set[str]] = {}
    # 1. Toutes les tables lues d'abord, leurs lignes regroupées par enregistrement (et par
    # annotateur, si des tables ont été importées sous plusieurs noms).
    by_recording: dict[tuple[str, str], dict[str, Any]] = {}
    declared = _declared_targets(cfg)
    used: set[str | None] = set()  # clés de `cibles_cherchees` qui servent
    for table_path in received_tables(folder):
        name = table_path.relative_to(folder).as_posix()
        used.add(_declaration_of(name, declared))
        try:
            table = read_external_annotations(table_path)
        except NotAnAnnotationTable as exc:  # F13 : métadonnées d'un jeu, ignorées et dites
            report["ignorees"].append((name, str(exc)))
            continue
        except (ValueError, OSError, pd.errors.ParserError) as exc:
            report["erreurs"].append((name, str(exc)))
            continue
        read.add(name)
        who = owners.get(name, DEFAULT_ANNOTATOR) if annotator is None else annotator
        if owners.get(name, who) != who:
            report["autre_annotateur"][name] = owners[name]
        report["fichiers"] += 1
        report["lignes"] += len(table)
        report["doublons"] += int(table.attrs.get("doublons", 0))  # S72
        hint = table_path.parent.relative_to(folder).as_posix()  # F14 : dossier de la table
        keys = ["file", "dataset", "site", "mic"]
        for (file, *where), rows in table.groupby(keys, sort=False, dropna=False):
            where = tuple(None if w is None or w != w else w for w in where)
            found, status = match_recording(
                index, file, where=tuple(where), folder=None if hint == "." else hint
            )
            if found is None:
                if status == "introuvable":  # S75 : sous audio/ mais pas en base ?
                    (absent if _on_disk(raw, str(file)) else missing)[str(file)] += len(rows)
                else:
                    (ambiguous if status == "ambigu" else elsewhere)[str(file)] += len(rows)
                continue
            rid, duration = found
            entry = by_recording.setdefault(
                (rid, who), {"duration": duration, "file": str(file), "rows": []}
            )
            entry["rows"] += [(name, row) for row in rows.itertuples(index=False)]

    # 2. Les extraits de chaque enregistrement, toutes tables réunies.
    widths = dict(con.execute("SELECT recording_id, channels FROM recordings").fetchall())
    for (rid, who), entry in by_recording.items():
        duration, file = entry["duration"], entry["file"]
        length = float(duration) if duration is not None and duration == duration else None
        intervals: list[tuple] = []
        sources: list[str] = []
        seen: set[tuple] = set()
        for name, row in entry["rows"]:
            start, end = float(row.start_s), float(row.end_s)
            if not (start == start and end == end) or end <= start:
                report["lignes_ecartees"] += 1
                continue
            start = max(start, 0.0)
            if length is not None:  # une fin au-delà de la durée : jusqu'au bout
                end = min(end, length)
            if end == float("inf"):  # F15 : fichier entier, sans durée en base
                report["lignes_ecartees"] += 1
                continue
            if end - start < 0.01:  # hors de l'enregistrement, ou plus court qu'un centième
                report["lignes_ecartees"] += 1
                continue
            label, recognised = resolve(row.label)
            if not recognised:
                unknown[row.label or "(vide)"] += 1
            note = row.label if row.label and row.label != label else None
            band = (row.f_min_hz, row.f_max_hz)
            # Bande incomplète, négative ou de moins de 1 Hz (refusée par `append_span`) :
            # fenêtre en temps seulement, plutôt que perdre l'extrait entier.
            if any(f != f for f in band) or min(band) < 0 or abs(band[1] - band[0]) < 1:
                band = (None, None)
            channel = _channel(row.channel, widths.get(rid))
            if channel is None and _channel(row.channel) is not None:
                report["pistes_hors_fichier"] += 1  # S69 : piste que le fichier n'a pas
            key = (round(start, 2), round(end, 2), label, channel, band[0], band[1])
            if key in seen:
                report["doublons"] += 1
                continue
            seen.add(key)
            intervals.append((start, end, label, None, channel, band[0], band[1], None, note))
            sources.append(name)
        if not intervals:
            continue
        cited.setdefault(rid, set()).update(sources)
        state = _history(con, rid, who, length)
        partial = not complete_files or state["listened"]
        keys = [(round(i[0], 2), round(i[1], 2)) for i in intervals]
        marks = [_mark(i[2], i[4], i[5], i[6], widths.get(rid)) for i in intervals]
        reading = _by_key(keys, marks)
        gone = _gone(state, reading, read)
        limit = length if length is not None else float("inf")
        redo = reread and not state["heard"]
        known: set[int] = set()
        told: set[tuple[float, float]] = set()  # extraits neufs dits dans `a_relire`
        if partial:
            # Table déjà importée sur cet enregistrement (un extrait de la famille qui couvre
            # l'intervalle la cite) : pas reprise, pour ne rien rétablir ni changer en fond ;
            # les extraits qui la contiennent comptent dans `deja_importes`.
            fresh, covering = [], set()
            for k, i in enumerate(intervals):
                hits = [
                    j
                    for j, (a, b, tables, _) in enumerate(state["imported"])
                    if sources[k] in tables and _covers(a, b, i[0], i[1])
                ]
                covering |= set(hits[-1:])  # sa dernière version : les autres sont remplacées
                if not hits:
                    fresh.append(k)
            known = set(range(len(intervals))) - set(fresh)
            changed = _changed(
                state, _by_key(*([v[k] for k in sorted(known)] for v in (keys, marks))), gone
            )
            for (_, _, tables), before in _last_searched(state, covering).items():
                changed += _searched_change(before, searched_by(sorted(tables)))
            # Ligne neuve si proche d'un intervalle déjà rangé que son extrait le remplacerait :
            # à ranger avec lui, donc sur demande, si les tables lues disent encore ce voisin
            # (réuni au même extrait) ou ne le disent plus.
            added = [intervals[k] for k in fresh] if not state["heard"] else []
            for (a, b), members in _groups(added, margin_s, limit):
                own = {keys[fresh[k]] for k in members}
                under = [e for e in state["stored"] if _covers(a, b, *e[0]) and e[0] not in own]
                if under and all(e in gone or e[1] in reading.get(e[0], ()) for e in under):
                    changed += [(ABSENT, added[k][2]) for k in members]
                    told.add((a, b))
            redo = redo and bool(changed)
            if changed and state["heard"]:
                report["a_corriger"] += 1
            elif redo:  # tout le groupe : sans lui, un voisin serait recouvert
                fresh, covering = list(range(len(intervals))), set()
            else:
                stale.update(f"{old} → {new}" for old, new in changed)
            report["deja_importes"] += len(covering)
            intervals = [intervals[k] for k in fresh]
            sources, keys, marks = ([v[k] for k in fresh] for v in (sources, keys, marks))
            # La dernière décision humaine l'emporte : un chant que le poste a écouté sans le
            # garder n'est pas rangé. (`fresh` vaut tout le groupe si `redo`, jamais écouté.)
            against = [
                _disagreement(state, i[0], i[1], i[2], mark[1])
                for i, mark in zip(intervals, marks, strict=True)
            ]
            for who_says, key in _DISAGREEMENTS:
                said = [
                    f"{i[0]:.1f}-{i[1]:.1f} s {i[2]}"
                    for i, a in zip(intervals, against, strict=True)
                    if a == who_says
                ]
                if said:
                    report[key].setdefault(file, []).extend(said)
            keep = [k for k, a in enumerate(against) if a not in ("poste", "bornes", "doute")]
            intervals, sources, keys, marks = (
                [v[k] for k in keep] for v in (intervals, sources, keys, marks)
            )
            if not intervals:
                continue
        if not partial:
            end_all = length if length is not None else max(i[1] for i in intervals)
            groups = [((0.0, end_all), list(range(len(intervals))))]
        else:
            if complete_files:  # écouté ou importé en partiel : jamais de fond par-dessus
                report["deja_annotes"] += 1
            groups = _groups(intervals, margin_s, limit)
        # Un extrait plus récent qui couvre un intervalle le remplacerait
        # (`dataset.current_intervals`) : pas rangé s'il couvre un intervalle tracé ailleurs,
        # ni, en extraits partiels, un intervalle encore valable d'un import d'avant dont il ne
        # reprend pas les bornes, sauf si ses tables ne le disent plus (`gone`).
        accepted = []
        for (s0, s1), members in groups:
            s0, s1 = round(s0, 2), round(s1, 2)  # comme `append_span` les range
            if (s0, s1) in told and not redo:
                continue
            kept = {keys[k] for k in members}
            under = [e for e in state["stored"] if _covers(s0, s1, *e[0]) and e[0] not in kept]
            if any(_covers(s0, s1, a, b) for a, b in state["foreign"]) or (
                partial and any(state["heard"] or e not in gone for e in under)
            ):
                overlaps[file] += 1
            else:
                accepted.append((s0, s1, members, bool(under)))
        cleared: list[tuple[float, float]] = []
        if partial and redo:
            # Intervalles que leurs tables ne disent plus et qu'aucun extrait ne remplace.
            left = [
                e
                for e in gone
                if e[0] not in keys and not any(_covers(a, b, *e[0]) for a, b, _, _ in accepted)
            ]
            again_said = {keys[k] for _, _, members, _ in accepted for k in members}
            wide = [(max(0.0, a - margin_s), min(limit, b + margin_s)) for (a, b), _, _ in left]
            for a, b in _merged(wide):
                a, b = round(a, 2), round(b, 2)
                under = [e for e in state["stored"] if _covers(a, b, *e[0])]
                if any((e not in gone or e[0] in keys) and e[0] not in again_said for e in under):
                    overlaps[file] += 1  # l'intervalle d'une table absente serait perdu
                    continue
                removed = [e for e in left if _covers(a, b, *e[0])]
                tables = sorted(set().union(*(e[2] for e in removed)))
                append_span(
                    con,
                    rid,
                    a,
                    b,
                    [],
                    other_label="uncertain",
                    source=SOURCE,
                    conditions=_conditions(tables, searched_by(tables)),
                    annotator=who,
                )
                cleared.append((a, b))
                report["retires"] += len(removed)
        for s0, s1, members, replaces in accepted:
            tables = sorted({sources[k] for k in members})
            chosen = [intervals[k] for k in members]
            again = _already(con, rid, s0, s1, who, tables)
            # Recouvert à l'instant par un extrait sans intervalle : à ranger de nouveau.
            hidden = any(_covers(a, b, *keys[k]) for a, b in cleared for k in members)
            if again and not hidden:
                said = _by_key(*([v[k] for k in members] for v in (keys, marks)))
                changed = _changed(state, said, [e for e in gone if _covers(s0, s1, *e[0])])
                before = _last_searched(state).get((s0, s1, frozenset(tables)))
                changed += _searched_change(before, searched_by(tables))
                if not (changed and redo):
                    stale.update(f"{old} → {new}" for old, new in changed)
                    report["deja_importes"] += 1
                    continue
            try:
                append_span(
                    con,
                    rid,
                    s0,
                    s1,
                    chosen,
                    other_label="background",
                    source=SOURCE,
                    conditions=_conditions(tables, searched_by(tables)),
                    annotator=who,
                )
            except ValueError as exc:
                report["erreurs"].append((", ".join(tables), f"{file} : {exc}"))
                continue
            report["extraits"] += 1
            asked[", ".join(searched_by(tables) or ["toutes"])] += 1
            report["relus"] += int(again or (redo and (replaces or bool(known & set(members)))))
            report["intervalles"] += len(chosen)
            for member in chosen:
                target = target_of(member[2])
                if target is not None:
                    counts[f"n_{target}"] += 1
                elif not member[2].startswith(("custom_", "inconnu_")):
                    others[member[2]] += 1
    for key, value in counts.items():
        report[key] = int(value)
    if len(TARGET_CODES) > 1:
        report["cibles_cherchees"] = dict(asked)
        report["cibles_cherchees_inutiles"] = [key for key in declared if key not in used]
    report["a_relire"] = dict(stale)
    report["plus_cites"] = _no_longer_cited(con, annotator, cited, read)
    report["autres"] = dict(others)
    report["inconnus"] = dict(unknown)
    report["introuvables"] = dict(missing)
    report["non_inventories"] = dict(absent)
    report["ambigus"] = dict(ambiguous)
    report["dossiers_differents"] = dict(elsewhere)
    report["chevauchements"] = dict(overlaps)
    return report


def _raw_root(cfg: dict[str, Any]) -> Path | None:
    """`paths.raw` du détecteur, ou None s'il ne se lit pas (configuration partielle)."""
    try:
        from kit.core.config import config_path

        return config_path(cfg, "raw")
    except (KeyError, TypeError, ValueError):
        return None


def _on_disk(raw: Path | None, file: str) -> bool:
    """Le fichier cité existe-t-il (sous `paths.raw` pour un chemin relatif, tel quel pour un
    chemin absolu) ? Il est alors absent de la base parce que l'inventaire ne l'a pas pris :
    format à convertir, fichier vide ou illisible (S75)."""
    text = str(file).replace("\\", "/").strip()
    if not text:
        return False
    path = Path(text) if _ABSOLUTE.match(text) else (raw / text if raw is not None else None)
    try:
        return path is not None and path.is_file()
    except OSError:
        return False


def _places(found: dict[str, list[str]], limit: int = 20) -> str:
    """« fichier (10.0-12.0 s blanci, …) ; … » des `limit` premiers fichiers, puis le reste."""
    shown = [f"{file} ({', '.join(places)})" for file, places in list(found.items())[:limit]]
    rest = len(found) - len(shown)
    return " ; ".join(shown) + (f" ; et {rest} autres fichiers" if rest > 0 else "")


def format_import_report(report: dict[str, Any]) -> str:
    """Le rapport d'`import_external` en quelques lignes de texte, à afficher."""
    targets = ", ".join(f"{k} {v}" for k, v in report.items() if k.startswith("n_"))
    command = report.get("commande") or _reread_command(None, True, None)
    lines = [
        f"{report['fichiers']} tables lues ({report['lignes']} lignes) dans {report['dossier']}",
        f"{report['extraits']} extraits et {report['intervalles']} intervalles ajoutés "
        f"({targets}) ; {report['deja_importes']} extraits déjà importés",
    ]
    if report.get("cibles_cherchees"):
        lines.append(
            "cibles cherchées des extraits ajoutés (annotations.cibles_cherchees ; ce qu'un "
            "extrait n'annote pas est un négatif de chacune) : "
            + ", ".join(f"{codes} {n}" for codes, n in report["cibles_cherchees"].items())
        )
    if report.get("cibles_cherchees_inutiles"):
        lines.append(
            "attention : clés d'annotations.cibles_cherchees qui n'ont servi à aucune table de ce "
            "dossier (nom mal écrit, ou table déjà prise par une clé placée avant) : "
            + ", ".join(report["cibles_cherchees_inutiles"])
        )
    if report.get("relus"):
        lines.append(f"dont {report['relus']} extraits relus (--relire) : nouvelle version")
    if report.get("retires"):
        lines.append(
            f"{report['retires']} intervalles que leur table ne dit plus, retirés (--relire) : "
            "leur place est écartée, ni positive ni fond"
        )
    if report.get("a_relire"):
        lines.append(
            "tables déjà importées qui se lisent autrement maintenant (correspondance ou cibles "
            "cherchées ajoutées, table corrigée depuis), pas reprises : étiquette rangée → lue, "
            + json.dumps(report["a_relire"], ensure_ascii=False)
            + f" ; pour les reprendre : {command}"
        )
    if report.get("a_corriger"):
        lines.append(
            f"{report['a_corriger']} enregistrements réécoutés depuis leur import, dont une "
            "étiquette reçue se lirait autrement : à corriger au poste (jamais repris)"
        )
    if report.get("plus_cites"):
        lines.append(
            "enregistrements déjà importés que leurs tables ne citent plus (lignes supprimées, ou "
            "nom devenu introuvable ou ambigu), intervalles gardés tels quels, à corriger au "
            "poste s'ils sont faux : " + json.dumps(report["plus_cites"], ensure_ascii=False)
        )
    if report.get("autre_annotateur"):
        lines.append(
            "tables déjà importées sous un autre annotateur, non reconnues sous celui-ci (sans "
            "--annotateur, elles le sont) : "
            + json.dumps(report["autre_annotateur"], ensure_ascii=False)
        )
    if report["autres"]:
        lines.append(
            "autres étiquettes reconnues : " + json.dumps(report["autres"], ensure_ascii=False)
        )
    if report["inconnus"]:
        lines.append(
            "étiquettes inconnues, rangées en inconnu_… et écartées de l'apprentissage (pour "
            "les rattacher à une cible, ou à custom_<nom> pour en faire des négatifs nommés : "
            f"les ajouter à annotations.correspondances, puis {command} ; une table déjà lue "
            "n'est pas relue d'elle-même) : "
            + json.dumps(report["inconnus"], ensure_ascii=False)
        )
    for key, text in (
        ("introuvables", "fichiers absents de la base et du dossier audio (inventorier d'abord)"),
        (
            "non_inventories",
            "fichiers présents sous le dossier audio mais pas en base (format à convertir, "
            "fichier vide ou illisible : voir les erreurs de l'inventaire)",
        ),
        (
            "ambigus",
            "fichiers ambigus (plusieurs enregistrements de ce nom ; colonnes jeu, site ou "
            "micro, ou table rangée dans un dossier <jeu>/<site>/<micro>/, pour départager)",
        ),
        (
            "dossiers_differents",
            "fichiers d'un autre dossier que celui en base (même nom, chemin cité différent : "
            "non importés)",
        ),
    ):
        if report.get(key):
            lines.append(f"{text} : " + json.dumps(report[key], ensure_ascii=False))
    lines += [f"table ignorée : {table} : {why}" for table, why in report.get("ignorees", [])]
    if report.get("exports_du_poste"):
        lines.append(
            "exports du poste, pas des tables d'un autre outil : importés comme ses réponses "
            "(clic 1, ou kit <détecteur> import-labels <ce dossier>) : "
            + ", ".join(report["exports_du_poste"])
        )
    if report["lignes_ecartees"]:
        lines.append(
            f"{report['lignes_ecartees']} lignes écartées (bornes illisibles, vides ou "
            "hors de l'enregistrement)"
        )
    if report.get("pistes_hors_fichier"):
        lines.append(
            f"{report['pistes_hors_fichier']} intervalles sur une piste que leur fichier n'a pas "
            "(colonne channel, piste ou canal : base 1 dans une table Raven, base 0 dans un CSV) : "
            "rangés sans piste"
        )
    if report.get("doublons"):
        lines.append(
            f"{report['doublons']} intervalles ou sélections reçus deux fois, comptés une fois"
        )
    if report["deja_annotes"]:
        lines.append(
            f"{report['deja_annotes']} enregistrements déjà écoutés ailleurs ou importés en "
            "partiel : importés en extraits partiels, sans fond, pour ne rien effacer"
        )
    if report.get("chevauchements"):
        lines.append(
            "extraits non rangés, car ils couvriraient un intervalle déjà tracé ailleurs ou "
            "importé avant : " + json.dumps(report["chevauchements"], ensure_ascii=False)
        )
    if report.get("conflits"):
        n = sum(len(places) for places in report["conflits"].values())
        lines.append(
            f"attention : {n} chants reçus sont contredits par une écoute au poste, qui a "
            "couvert tout ou partie du passage et n'y a pas gardé l'espèce, ou seulement un "
            "doute ; l'écoute du poste l'emporte, ils ne sont pas rangés. Si la table a raison, "
            "réécouter ces passages en entier au poste et y tracer le chant : "
            + _places(report["conflits"])
        )
    if report.get("bornes_du_poste"):
        n = sum(len(places) for places in report["bornes_du_poste"].values())
        lines.append(
            f"attention : {n} chants reçus débordent des bornes d'un chant tracé au poste ; les "
            "bornes du poste sont gardées et les chants reçus ne sont pas rangés. Si le chant est "
            "vraiment plus long, réécouter le passage en entier au poste et le retracer : "
            + _places(report["bornes_du_poste"])
        )
    if report.get("desaccords"):
        n = sum(len(places) for places in report["desaccords"].values())
        lines.append(
            f"attention : {n} chants reçus sont absents d'une autre table déjà importée, d'un "
            "autre annotateur, qui couvrait tout ou partie de ces passages ; ils sont rangés "
            "et comptent comme chants. Écouter ces passages au poste pour trancher : "
            + _places(report["desaccords"])
        )
    if report.get("bornes_entre_tables"):
        n = sum(len(places) for places in report["bornes_entre_tables"].values())
        lines.append(
            f"{n} chants reçus débordent des bornes du même chant dans une autre table, d'un autre "
            "annotateur ; les deux sont rangés, et tout ce que l'un ou l'autre couvre compte "
            "comme chant. Écouter ces passages au poste pour trancher : "
            + _places(report["bornes_entre_tables"])
        )
    if report.get("autres_pistes"):
        n = sum(len(places) for places in report["autres_pistes"].values())
        lines.append(
            f"attention : {n} chants reçus sont sur une piste que l'écoute au poste n'a pas jugée "
            "(elle portait sur une autre piste et n'y a pas gardé l'espèce, ou moins longtemps) ; "
            "ils sont rangés et comptent comme chants. Pour trancher, écouter cette piste au "
            "poste : "
            + _places(report["autres_pistes"])
        )
    if report.get("doutes_connus"):
        n = sum(len(places) for places in report["doutes_connus"].values())
        lines.append(
            f"{n} chants douteux reçus là où le poste doutait déjà de l'extrait : rien de neuf à "
            "ranger, ces passages restent écartés de l'apprentissage : "
            + _places(report["doutes_connus"])
        )
    lines += [f"erreur : {table} : {message}" for table, message in report["erreurs"]]
    return "\n".join(lines)
