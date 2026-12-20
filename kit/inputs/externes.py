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
  spectrogramme) ne comptent qu'une fois ;
- CSV générique (séparateur « , » ou « ; », virgule décimale acceptée) : `fichier` ou `file`,
  `debut`/`start`/`begin`, `fin`/`end`, `label`/`espece`/`species`, `fmin` et `fmax` facultatifs.

Correspondance des étiquettes (`label_resolver`) : code de cible, nom d'espèce, nom court
(`cibles.yaml`), étiquette d'intervalle du poste (`<code>_chorus`, `false_friend`…), plus la
table `annotations.correspondances` de la configuration ; une étiquette inconnue devient
`custom_<nom simplifié>`, comme une étiquette ajoutée dans le poste (l'entraînement l'ignore),
et le rapport la compte.
"""

from __future__ import annotations

import io
import json
import re
import sqlite3
from collections import Counter
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pandas as pd

from kit.core.db import recording_key
from kit.inputs.labels import TARGET_CODES, TARGETS, normalize, target_of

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
# Étiquette d'un intervalle reçu sans étiquette (cellule vide) : une étiquette ajoutée, comptée.
NO_LABEL = "custom_sans_etiquette"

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
}
# Nom d'une table Raven : `<audio>.Table.<n>.selections.txt`.
_RAVEN_TABLE = re.compile(r"^(?P<stem>.+?)\.Table\.\d+\.selections$", re.IGNORECASE)


def _column_key(name: str) -> str:
    """Nom de colonne comparable : minuscules, sans accents, sans unité entre parenthèses ni
    unité finale (`_s`, ` hz`), tirets bas et espaces réduits."""
    text = re.sub(r"\(.*?\)", " ", str(name)).replace("_", " ")
    key = re.sub(r"\s+", " ", normalize(text)).strip()
    return re.sub(r"\s+(s|hz)$", "", key)


def _read_text(path: Path) -> str:
    """Texte du fichier : UTF-8 (avec ou sans BOM), sinon Windows-1252 (Raven sous Windows,
    Excel en français)."""
    data = path.read_bytes()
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


def read_external_annotations(path: Path) -> pd.DataFrame:
    """Les annotations d'une table de sélection Raven ou d'un CSV générique.

    Sortie : une ligne par sélection : `file` (chemin ou nom tel qu'écrit), `start_s`, `end_s`
    (secondes depuis le début du fichier), `label` (étiquette telle qu'écrite), `f_min_hz`,
    `f_max_hz` (NaN si absentes), `channel` (piste en base 0, ou None : une table Raven numérote
    à partir de 1, un CSV générique à partir de 0, comme le poste ; S69),
    `line` (numéro de la ligne de données, à partir de 1). Une ligne aux bornes illisibles ou
    vides (fin avant le début) garde ses bornes NaN : `import_external` la compte écartée.
    `ValueError` si une colonne obligatoire manque (début, fin, étiquette ; fichier, sauf
    table Raven nommée d'après son audio).
    """
    path = Path(path)
    text = _read_text(path)
    table = pd.read_csv(
        io.StringIO(text), sep=_separator(text), dtype=str, keep_default_na=False, engine="python"
    )
    keys = {_column_key(c): c for c in reversed(table.columns)}  # la première l'emporte

    def column(field: str) -> str | None:
        return next((keys[k] for k in COLUMNS[field] if k in keys), None)

    found = {field: column(field) for field in COLUMNS}
    missing = [f for f in ("start", "end", "label") if found[f] is None]
    raven_stem = _RAVEN_TABLE.match(path.stem)
    if found["file"] is None and raven_stem is None:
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
    if found["selection"] is not None:
        table = table.drop_duplicates(subset=[found["selection"]])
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
            else raven_stem["stem"],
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
    out["line"] = range(1, len(out) + 1)
    return out.reset_index(drop=True)


def _label_key(text: Any) -> str:
    """Étiquette comparable : minuscules, sans accents, ponctuation et tirets bas en espaces
    (« A. blanci », « a blanci » et « A_blanci » se valent)."""
    return re.sub(r"[^a-z0-9]+", " ", normalize(str(text))).strip()


def label_resolver(cfg: dict[str, Any] | None = None) -> Callable[[str], tuple[str, bool]]:
    """Fonction étiquette reçue → (étiquette d'intervalle, reconnue ?).

    Reconnues : code de cible, nom d'espèce ou nom court de `cibles.yaml` (→ code de la cible),
    étiquette d'intervalle du poste (`<code>_chorus`, `<code>_uncertain`, `false_friend`,
    `custom_…`), clé de `annotations.correspondances` (étiquette reçue → code de cible,
    étiquette du poste, ou `custom_…`). Inconnue : `custom_<nom simplifié>`
    (`annotation.etiquettes.slug`, comme le poste), non reconnue. `ValueError` si une valeur de
    `annotations.correspondances` n'est elle-même pas reconnue.
    """
    from kit.annotation.etiquettes import slug
    from kit.service import CUSTOM_PREFIX, INTERVAL_LABELS

    base: dict[str, str] = {}
    for label in INTERVAL_LABELS:
        base[_label_key(label)] = label
    for target in TARGETS:
        for name in (target["code"], target.get("espece"), target.get("nom_court")):
            if name:
                base[_label_key(name)] = target["code"]

    def known(text: str) -> str | None:
        if str(text).startswith(CUSTOM_PREFIX):
            return str(text)
        return base.get(_label_key(text))

    table = ((cfg or {}).get("annotations") or {}).get("correspondances") or {}
    mapped: dict[str, str] = {}
    for received, wanted in table.items():
        resolved = known(str(wanted))
        if resolved is None:
            raise ValueError(
                f"annotations.correspondances : {received!r} → {wanted!r}, étiquette inconnue "
                f"(attendu : un code de cible {list(TARGET_CODES)}, une étiquette du poste ou "
                "custom_…)"
            )
        mapped[_label_key(received)] = resolved

    def resolve(raw: str) -> tuple[str, bool]:
        key = _label_key(raw)
        if key in mapped:
            return mapped[key], True
        found = known(raw)
        if found is not None:
            return found, True
        code = slug(str(raw))
        return (code if code != CUSTOM_PREFIX else NO_LABEL), False

    return resolve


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
    `inventaire` et son plan)."""
    out = []
    for path in sorted(folder.rglob("*")):
        rel = path.relative_to(folder).parts
        if path.is_file() and path.suffix.lower() in TABLE_SUFFIXES:
            if not any(part.startswith(".") for part in rel):
                out.append(path)
    return out


def _recording_index(con: sqlite3.Connection) -> dict[str, list[tuple[str, list[str], Any]]]:
    """{nom sans extension : [(recording_id, parties du chemin, durée)]} de la base."""
    index: dict[str, list[tuple[str, list[str], Any]]] = {}
    for rid, path, duration in con.execute("SELECT recording_id, path, duration_s FROM recordings"):
        parts = recording_key(str(path), "path").split("/")
        index.setdefault(parts[-1], []).append((rid, parts, duration))
    return index


def match_recording(
    index: dict[str, list[tuple[str, list[str], Any]]], file: str
) -> tuple[tuple[str, Any] | None, str]:
    """((recording_id, durée) ou None, statut) de l'enregistrement que désigne `file` : statut
    « ok », « introuvable » (aucun enregistrement de ce nom) ou « ambigu » (plusieurs, que les
    dossiers donnés ne départagent pas).

    Règle : même nom sans extension, à la casse près ; s'il y en a plusieurs (AudioMoth : le
    même nom sur chaque carte), les dossiers de `file`, du plus proche au plus lointain, doivent
    correspondre à ceux du chemin en base jusqu'à n'en laisser qu'un. Un chemin complet de la
    machine de l'annotateur (Raven `Begin Path`) convient donc."""
    query = str(file).replace("\\", "/").strip()
    parts = recording_key(query, "path").split("/") if query else [""]
    found = index.get(parts[-1], [])
    if not found:
        return None, "introuvable"
    depth = 1
    while len(found) > 1 and depth < len(parts):
        depth += 1
        narrowed = [f for f in found if len(f[1]) >= depth and f[1][-depth:] == parts[-depth:]]
        if not narrowed:
            break
        found = narrowed
    if len(found) == 1:
        return (found[0][0], found[0][2]), "ok"
    return None, "ambigu"


def _merged(ranges: list[tuple[float, float]]) -> list[tuple[float, float]]:
    """Plages qui se recouvrent ou se touchent, réunies."""
    out: list[list[float]] = []
    for a, b in sorted(ranges):
        if out and a <= out[-1][1]:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return [(a, b) for a, b in out]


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


# Bornes d'extrait et d'intervalle rangées au centième (`append_span`) : 5 ms d'écart au plus.
_ROUNDING_S = 0.006


def _covers(s0: float, s1: float, a: float, b: float) -> bool:
    """L'extrait [s0, s1] couvre-t-il entièrement l'intervalle [a, b] (au centième près) ?"""
    return s0 <= a + _ROUNDING_S and s1 >= b - _ROUNDING_S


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
    - `imported` : [(début, fin, tables)] des extraits de la famille (`fichiers_source`) ;
    - `ours` : bornes des intervalles de la famille encore valables
      (`dataset.current_intervals` sur tous les extraits de l'enregistrement).

    Limite : sans durée en base (`length` None), un extrait de la famille ne passe pour partiel
    que s'il commence après 0."""
    from kit.inputs.dataset import current_intervals

    rows = con.execute(
        "SELECT span_id, start_s, end_s, source, annotator, conditions FROM spans "
        "WHERE recording_id = ? ORDER BY span_id",
        (rid,),
    ).fetchall()
    family = {r[0] for r in rows if _ours(r[3], r[4], r[5], annotator)}
    partial = any(
        r[1] > _ROUNDING_S or (length is not None and r[2] < length - _ROUNDING_S)
        for r in rows
        if r[0] in family
    )
    imported = [
        (float(r[1]), float(r[2]), set(_source_tables(r[5]) or ())) for r in rows if r[0] in family
    ]
    marks = ", ".join("?" * len(rows)) or "NULL"
    intervals = pd.DataFrame(
        con.execute(
            f"SELECT span_id, start_s, end_s FROM intervals WHERE span_id IN ({marks})",
            [r[0] for r in rows],
        ).fetchall(),
        columns=["span_id", "start_s", "end_s"],
    )
    intervals["recording_id"] = rid
    foreign = [
        (float(a), float(b))
        for s, a, b in intervals[["span_id", "start_s", "end_s"]].itertuples(index=False)
        if s not in family
    ]
    spans = pd.DataFrame([r[:3] for r in rows], columns=["span_id", "start_s", "end_s"])
    spans["recording_id"] = rid
    valid = current_intervals(spans, intervals) if len(intervals) else intervals
    ours = [
        (float(a), float(b))
        for s, a, b in valid[["span_id", "start_s", "end_s"]].itertuples(index=False)
        if s in family
    ]
    return {
        "listened": len(family) < len(rows) or partial,
        "foreign": foreign,
        "imported": imported,
        "ours": ours,
    }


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


def import_external(
    con: sqlite3.Connection,
    cfg: dict[str, Any],
    folder: Path | None = None,
    *,
    annotator: str = "externe",
    complete_files: bool = True,
    margin_s: float = MARGIN_S,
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
    Les intervalles gardent leur bande (Hz) et leur piste ; l'étiquette reçue, si elle diffère
    de celle rangée, est gardée en commentaire de l'intervalle. Écrit par
    `service.append_span` (source `external`, annotateur `annotator`,
    `conditions.fichiers_source` = liste triée des tables, chemins sous `folder`, dont
    viennent les intervalles de l'extrait ; `conditions.import` = `annotations_recues`).

    Idempotent : un extrait de même enregistrement, mêmes bornes, même annotateur et mêmes
    tables est sauté (`deja_importes`), et en extraits partiels les tables déjà importées ne
    sont pas reprises (l'extrait de la famille qui les contient compte dans `deja_importes`).
    Limites : une table modifiée sous le même nom n'est pas relue (la renommer la réimporte :
    une table renommée est une table neuve) ; une table ajoutée plus tard sur un
    enregistrement déjà importé en entier, jamais écouté ailleurs, donne un nouvel
    extrait entier qui reprend aussi les intervalles des tables d'avant (comptés de nouveau
    dans `intervalles`) ; une table retirée du dossier n'est plus reprise par l'extrait
    suivant.

    Rapport : `fichiers` (tables lues), `lignes`, `extraits` (ajoutés), `deja_importes`,
    `intervalles` (ajoutés), `n_<code>` (intervalles ajoutés de chaque cible, chœurs et douteux
    compris), `autres` (étiquettes reconnues hors cibles, par étiquette), `inconnus` (étiquette
    reçue → nombre, rangées en `custom_…`), `introuvables` et `ambigus` (fichier → nombre de
    lignes, non importées), `lignes_ecartees` (bornes illisibles ou vides, hors de
    l'enregistrement), `doublons` (intervalles reçus deux fois), `pistes_hors_fichier`
    (intervalles sur une piste que leur fichier n'a pas, rangés sans piste), `deja_annotes`
    (enregistrements écoutés ailleurs, importés en extraits partiels), `chevauchements`
    (fichier → extraits non rangés), `erreurs` ([(tables, message)] : table illisible,
    extrait refusé). Jamais d'erreur muette.
    """
    from kit.service import append_span

    folder = Path(folder) if folder is not None else received_dir(cfg)
    if not folder.is_dir():
        raise FileNotFoundError(f"dossier des annotations reçues introuvable : {folder}")
    resolve = label_resolver(cfg)
    index = _recording_index(con)
    counts: Counter = Counter()
    report: dict[str, Any] = {
        "dossier": str(folder),
        "fichiers": 0,
        "lignes": 0,
        "extraits": 0,
        "deja_importes": 0,
        "intervalles": 0,
        **{f"n_{code}": 0 for code in TARGET_CODES},
        "autres": {},
        "inconnus": {},
        "introuvables": {},
        "ambigus": {},
        "lignes_ecartees": 0,
        "doublons": 0,
        "pistes_hors_fichier": 0,
        "deja_annotes": 0,
        "chevauchements": {},
        "erreurs": [],
    }
    others, unknown, missing, ambiguous, overlaps = (Counter() for _ in range(5))
    # 1. Toutes les tables lues d'abord, leurs lignes regroupées par enregistrement.
    by_recording: dict[str, dict[str, Any]] = {}
    for table_path in received_tables(folder):
        name = table_path.relative_to(folder).as_posix()
        try:
            table = read_external_annotations(table_path)
        except (ValueError, OSError, pd.errors.ParserError) as exc:
            report["erreurs"].append((name, str(exc)))
            continue
        report["fichiers"] += 1
        report["lignes"] += len(table)
        for file, rows in table.groupby("file", sort=False):
            found, status = match_recording(index, file)
            if found is None:
                (missing if status == "introuvable" else ambiguous)[str(file)] += len(rows)
                continue
            rid, duration = found
            entry = by_recording.setdefault(
                rid, {"duration": duration, "file": str(file), "rows": []}
            )
            entry["rows"] += [(name, row) for row in rows.itertuples(index=False)]

    # 2. Les extraits de chaque enregistrement, toutes tables réunies.
    widths = dict(con.execute("SELECT recording_id, channels FROM recordings").fetchall())
    for rid, entry in by_recording.items():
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
            if length is not None:
                end = min(end, length)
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
        state = _history(con, rid, annotator, length)
        partial = not complete_files or state["listened"]
        if partial:
            # Table déjà importée sur cet enregistrement (un extrait de la famille qui couvre
            # l'intervalle la cite) : pas reprise, pour ne rien rétablir ni changer en fond ;
            # les extraits qui la contiennent comptent dans `deja_importes`.
            fresh, covering = [], set()
            for k, i in enumerate(intervals):
                hits = {
                    j
                    for j, (a, b, tables) in enumerate(state["imported"])
                    if sources[k] in tables and _covers(a, b, i[0], i[1])
                }
                covering |= hits
                if not hits:
                    fresh.append(k)
            report["deja_importes"] += len(covering)
            intervals = [intervals[k] for k in fresh]
            sources = [sources[k] for k in fresh]
            if not intervals:
                continue
        if not partial:
            end_all = length if length is not None else max(i[1] for i in intervals)
            groups = [((0.0, end_all), list(range(len(intervals))))]
        else:
            if complete_files:  # écouté ou importé en partiel : jamais de fond par-dessus
                report["deja_annotes"] += 1
            limit = length if length is not None else float("inf")
            ranges = _merged(
                [(max(0.0, i[0] - margin_s), min(limit, i[1] + margin_s)) for i in intervals]
            )
            groups = [
                (
                    (a, b),
                    [k for k, i in enumerate(intervals) if i[0] >= a - 1e-9 and i[1] <= b + 1e-9],
                )
                for a, b in ranges
            ]
        for (s0, s1), members in groups:
            s0, s1 = round(s0, 2), round(s1, 2)  # comme `append_span` les range
            # Un extrait plus récent qui couvre un intervalle le remplacerait
            # (`dataset.current_intervals`) : pas rangé s'il couvre un intervalle tracé
            # ailleurs, ni, en extraits partiels, un intervalle encore valable d'un import
            # d'avant dont il ne reprend pas les bornes.
            kept = {(round(intervals[k][0], 2), round(intervals[k][1], 2)) for k in members}
            if any(_covers(s0, s1, a, b) for a, b in state["foreign"]) or (
                partial
                and any(
                    _covers(s0, s1, a, b) and (round(a, 2), round(b, 2)) not in kept
                    for a, b in state["ours"]
                )
            ):
                overlaps[file] += 1
                continue
            tables = sorted({sources[k] for k in members})
            if _already(con, rid, s0, s1, annotator, tables):
                report["deja_importes"] += 1
                continue
            chosen = [intervals[k] for k in members]
            try:
                append_span(
                    con,
                    rid,
                    s0,
                    s1,
                    chosen,
                    other_label="background",
                    source=SOURCE,
                    conditions={"fichiers_source": tables, "import": RECEIVED_DIR_NAME},
                    annotator=annotator,
                )
            except ValueError as exc:
                report["erreurs"].append((", ".join(tables), f"{file} : {exc}"))
                continue
            report["extraits"] += 1
            report["intervalles"] += len(chosen)
            for member in chosen:
                target = target_of(member[2])
                if target is not None:
                    counts[f"n_{target}"] += 1
                elif not member[2].startswith("custom_"):
                    others[member[2]] += 1
    for key, value in counts.items():
        report[key] = int(value)
    report["autres"] = dict(others)
    report["inconnus"] = dict(unknown)
    report["introuvables"] = dict(missing)
    report["ambigus"] = dict(ambiguous)
    report["chevauchements"] = dict(overlaps)
    return report


def format_import_report(report: dict[str, Any]) -> str:
    """Le rapport d'`import_external` en quelques lignes de texte, à afficher."""
    targets = ", ".join(f"{k} {v}" for k, v in report.items() if k.startswith("n_"))
    lines = [
        f"{report['fichiers']} tables lues ({report['lignes']} lignes) dans {report['dossier']}",
        f"{report['extraits']} extraits et {report['intervalles']} intervalles ajoutés "
        f"({targets}) ; {report['deja_importes']} extraits déjà importés",
    ]
    if report["autres"]:
        lines.append(
            "autres étiquettes reconnues : " + json.dumps(report["autres"], ensure_ascii=False)
        )
    if report["inconnus"]:
        lines.append(
            "étiquettes inconnues, rangées en custom_… (pour les rattacher : les ajouter à "
            "annotations.correspondances, puis renommer la table pour la réimporter ; une table "
            "déjà lue n'est pas relue) : " + json.dumps(report["inconnus"], ensure_ascii=False)
        )
    for key, text in (
        ("introuvables", "fichiers absents de la base (inventorier d'abord)"),
        ("ambigus", "fichiers ambigus (plusieurs enregistrements de ce nom)"),
    ):
        if report[key]:
            lines.append(f"{text} : " + json.dumps(report[key], ensure_ascii=False))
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
        lines.append(f"{report['doublons']} intervalles reçus deux fois, comptés une fois")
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
    lines += [f"erreur : {table} : {message}" for table, message in report["erreurs"]]
    return "\n".join(lines)
