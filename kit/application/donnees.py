"""Ce que les pages des étapes lisent et écrivent, sans Streamlit (n° 225).

Lecture : base ouverte en lecture seule (`pipeline.read_only_database`), rapports et réglages.
Écriture : le seul `detecteur.yaml` du projet, par `core/reglages.write_settings`, après
vérification (`save`). Tout calcul passe par la commande `kit … pipeline` (`calculs.py`) : ce
module n'en refait aucun, il rend les nombres des fonctions de la chaîne.

À n'importer que dans une page d'un projet ouvert : `kit.pipeline` lit les cibles à l'import.
"""

from __future__ import annotations

import copy
import json
import re
import sqlite3
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pandas as pd

from kit import pipeline
from kit.application import calculs
from kit.application.projets import OFFSET_KEY
from kit.core import detecteurs
from kit.core.config import (
    DEFAULT_CONFIG,
    _read_layer,
    config_layers,
    config_path,
    deferred_faults,
    load_config,
)
from kit.core.reglages import chosen_in_application, format_value, write_settings
from kit.inputs.labels import (
    FLAG_NAMES,
    POSITIVE_LABELS,
    TARGET_CODES,
    TARGET_FILE,
    TARGETS_FILE,
    read_targets,
    target_part,
)
from kit.inputs.qc import (
    CHECKS,
    DISCARD_FLAG,
    KEEP_FLAG,
    effective_checks,
    excluding_flags,
    flag_raised,
    parse_flags,
    positive_recordings,
)
from kit.tableau.donnees import HeadReport, head_report

# Au-delà, « ce qu'il reste à encoder » n'est calculé que sur demande : 23 à 41 s par encodeur
# sur A. blanci (108 024 enregistrements, mesuré le 24/12/2026, PC chargé), instantané sur un
# petit projet.
SLOW_PLAN_RECORDINGS = 5000

# Ce que dit la page de chaque contrôle de `qc.checks` (`kit/inputs/qc.py`).
CHECK_TEXTS = {
    "silent": ("Silencieux", "enregistrement muet ; lit tout l'audio"),
    "muffled": ("Son étouffé", "micro dans un sac, bonnette contre le sol ; lit tout l'audio ; "
                "à retirer pour une cible grave (coups de feu, pluie)"),
    "duration_off": ("Durée anormale", "durée autre que celle du programme "
                     "(qc.expected_duration_s) ; ne lit que l'inventaire"),
    "off_campaign": ("Hors relevé", "daté hors des dates de pose et de relève (qc.surveys) ; ne "
                     "lit que l'inventaire"),
    "clock_off": ("Horloge douteuse", "l'heure du nom et celle de l'en-tête diffèrent ; ne lit "
                  "que l'inventaire"),
}  # fmt: skip
FLAG_TEXTS = {
    **{key: title for key, (title, _) in CHECK_TEXTS.items()},
    "survey_edge": "En bordure de relevé (zone tampon)",
    "rain": "Pluie (notée à l'écoute)",
    DISCARD_FLAG: "Inutilisable (dit à l'écoute)",
}


# --- Réglages ---------------------------------------------------------------------------------


def jobs_folder(cfg: dict[str, Any]) -> Path:
    """`<reports>/application/` : état et sorties des calculs du projet."""
    return config_path(cfg, "reports") / calculs.FOLDER_NAME


def setting(cfg: dict[str, Any], dotted: str) -> Any:
    """Valeur de la clé pointée `dotted` (« qc.checks ») dans la configuration, ou None."""
    value: Any = cfg
    for key in dotted.split("."):
        value = value.get(key) if isinstance(value, dict) else None
    return value


def settings_file(cfg: dict[str, Any]) -> Path:
    return Path(cfg["detecteur"]["dossier"]) / detecteurs.CONFIG_NAME


def is_chosen(cfg: dict[str, Any], dotted: str) -> bool:
    """La clé a-t-elle été validée dans l'application (`reglages.chosen_in_application`) ?"""
    return chosen_in_application(settings_file(cfg), dotted)


def check_values(cfg: dict[str, Any], values: dict[str, Any]) -> None:
    """`ValueError` si les réglages `values` rendraient la configuration illisible pour la
    chaîne (encodeur, tête, contrôle ou drapeau inconnus…) : dit avant d'écrire."""
    tried = copy.deepcopy(cfg)
    for dotted, value in values.items():
        *sections, key = dotted.split(".")
        place = tried
        for section in sections:
            if not isinstance(place.get(section), dict):
                place[section] = {}
            place = place[section]
        place[key] = value
    pipeline.pipeline_settings(tried)
    effective_checks(tried)
    excluding_flags(tried)
    floor = setting(tried, "decision.min_precision")
    if floor is not None and not 0 < float(floor) < 1:
        raise ValueError(f"decision.min_precision : {floor} (attendu : entre 0 et 1, exclus)")


def section_fault(cfg: dict[str, Any], section: str) -> str | None:
    """Ce que toute commande dit d'une section mal formée (`config.deferred_faults`) : le fichier,
    la ligne et quoi écrire. None si elle est bien formée."""
    alone = setting(cfg, section)
    for key in reversed(section.split(".")):
        alone = {key: alone}
    faults = deferred_faults({"detecteur": cfg.get("detecteur")} | alone)
    return faults[0] if faults else None


def unit_rule_text(cfg: dict[str, Any]) -> str | None:
    """La règle du seuil par enregistrement ou par extrait (`decision.unit`) en clair, None si le
    seuil se choisit par fenêtre, d'après `decision.min_precision`. `ValueError` si la règle est
    mal écrite : l'entraînement la refuserait aussi. Section mal formée : le fichier (celui du
    projet ou `local.yaml`), la ligne et quoi écrire, comme la commande (`section_fault`)."""
    from kit.evaluation.seuil import UNITS, unit_rule

    if fault := section_fault(cfg, "decision"):
        raise ValueError(fault)
    rule = unit_rule(cfg)
    if rule is None:
        return None
    unit = UNITS[rule.unit] + (f" de {rule.extract_s:g} s" if rule.unit == "extract" else "")
    if rule.min_recall is None:
        wanted = (f"au plus {rule.max_false_positives:g} signalés à tort pour 100 écoutés en "
                  "entier sans la cible (decision.max_false_positives)")  # fmt: skip
    else:
        wanted = (f"au moins {100 * rule.min_recall:g} % de ceux qui ont la cible retrouvés "
                  "(decision.min_recall)")  # fmt: skip
    return f"par {unit} (decision.unit), {wanted}"


def save(
    cfg: dict[str, Any], values: dict[str, Any], raison: str, mark: Iterable[str] = ()
) -> tuple[list[str], list[str]]:
    """Vérifie `values` (clés pointées → valeurs), les écrit dans le `detecteur.yaml` du projet et
    relit la configuration. Rend (une ligne par clé changée, une ligne par clé que
    `config/machine.yaml` ou `local.yaml` remplace : le choix est écrit mais n'aura pas d'effet).
    `mark` : clés marquées comme choisies même à valeur égale (`write_settings`).
    `ValueError` ou `OSError` : rien n'est écrit."""
    check_values(cfg, values)
    changes = write_settings(settings_file(cfg), values, raison, mark=tuple(mark))
    fresh = load_config(None, cfg["detecteur"]["dossier"])
    upper = [p for p in config_layers(None, cfg["detecteur"]["dossier"])[1:]
             if p.name != detecteurs.CONFIG_NAME]  # fmt: skip
    masked = []
    for dotted, value in values.items():
        if setting(fresh, dotted) == value:
            continue
        where = [p.name for p in upper if setting(_read_layer(p), dotted) is not None]
        masked.append(
            f"{dotted} : {format_value(value)} est écrit dans detecteur.yaml, mais "
            f"{where[-1] if where else 'une autre couche'} dit "
            f"{format_value(setting(fresh, dotted))}, qui l'emporte"
        )
    return changes, masked


def stamp(cfg: dict[str, Any]) -> tuple[float, ...]:
    """Dates de la base et de son journal d'écriture : clé des caches des pages."""
    path = config_path(cfg, "db")
    out = []
    for file in (path, path.with_name(path.name + "-wal")):
        try:
            out.append(file.stat().st_mtime)
        except OSError:
            out.append(0.0)
    return tuple(out)


def config_stamp(cfg: dict[str, Any]) -> str:
    """Réglages lus par le plan d'encodage, en texte : l'autre clé des caches."""
    keys = ("paths", "audio", "recorder", "qc", "encoders", "grids", "signal_processing")
    return json.dumps({k: cfg.get(k) for k in keys}, sort_keys=True, default=str)


def targets_changed() -> bool:
    """`cibles.yaml` dit-il autre chose qu'à l'ouverture du projet ? Le serveur garde les cibles
    lues à l'import (`labels.TARGETS_FILE`), les calculs relisent le fichier : tout ce qu'il dit
    est comparé (codes, noms, signal, écologie), pas ses commentaires. Un fichier devenu illisible
    lève l'erreur de `labels.read_targets`."""
    return read_targets(TARGET_FILE) != TARGETS_FILE


# --- Données et contrôles --------------------------------------------------------------------


def utc_text(hours: float) -> str:
    """« UTC-3 », « UTC+5.5 », « UTC » pour 0."""
    return f"UTC{hours:+g}" if hours else "UTC"


def hours_of(value: Any) -> float | None:
    """Un décalage des réglages en heures ; None s'il n'est pas un nombre (« -3h »)."""
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def site_offset(cfg: dict[str, Any]) -> tuple[float | None, bool]:
    """(heure locale du site − UTC en vigueur, None si elle n'est pas un nombre ; est-elle écrite
    par le projet ou la machine ?). Non écrite, c'est la valeur générique de
    `config/default.yaml` : à vérifier."""
    layers = config_layers(None, cfg["detecteur"]["dossier"])[1:]
    declared = any(setting(_read_layer(p), OFFSET_KEY) is not None for p in layers if p.is_file())
    return hours_of(setting(cfg, OFFSET_KEY) or 0.0), declared


RECORDER_KEY = "recorder.filename_tz_h"
# L'exemple de la page : un nom de fichier de Song Meter, enregistré à 06:00 à l'horloge du micro.
EXAMPLE_NAME, EXAMPLE_HOUR = "N1_20260302_060000.wav", 6


def recorder_clock(cfg: dict[str, Any]) -> tuple[float | None, Any]:
    """(horloge des enregistreurs − UTC, en heures ; ce qui est écrit) d'après
    `recorder.filename_tz_h`. Rien d'écrit : (None, None), l'horloge est à l'heure du site. Un
    texte illisible : (None, ce texte)."""
    written = setting(cfg, RECORDER_KEY)
    return (None if written is None else hours_of(written)), written


def example_hour(site: float, clock: float | None) -> str:
    """Heure du site à laquelle commence `EXAMPLE_NAME` (« 03:00 »), avec ce décalage du site et
    cette horloge d'enregistreur (None : celle du site) ; « la veille » ou « le lendemain » si le
    jour change."""
    minutes = round((EXAMPLE_HOUR - (site if clock is None else clock) + site) * 60)
    day, minutes = divmod(minutes, 24 * 60)
    where = {-1: ", la veille", 0: "", 1: ", le lendemain"}[max(-1, min(1, day))]
    return f"{minutes // 60:02d}:{minutes % 60:02d}{where}"


def unmeasured(output: str) -> list[str]:
    """Lignes `pipeline.NO_MEASURE` de la sortie d'un calcul (`pipeline.no_measure_text`) : les
    comparaisons finies sans note par enregistrement, à dire autrement qu'en vert."""
    lines = dict.fromkeys(line.strip() for line in output.splitlines())
    return [line for line in lines if line.startswith(pipeline.NO_MEASURE)]


def nothing_compared(output: str) -> list[str]:
    """Ligne `pipeline.NO_COMPARISON` de la sortie d'un calcul (`pipeline.no_comparison_text`) :
    étape des têtes finie sans rien comparer, à dire autrement qu'en vert."""
    lines = dict.fromkeys(line.strip() for line in output.splitlines())
    return [line for line in lines if line.startswith(f"{pipeline.NO_COMPARISON} : ")]


def without_tokens(cfg: dict[str, Any], heads: list[str]) -> tuple[list[str], list[str]]:
    """(têtes à jetons parmi `heads`, encodeurs comparés qui n'en donnent pas) : l'étape des têtes
    retire ces têtes pour ces encodeurs (`pipeline.ensure_tokens`)."""
    from kit.evaluation.head_benchmark import is_token_method

    asked = [h for h in heads if is_token_method(h)]
    names = pipeline.pipeline_settings(cfg)["encoders"] if asked else []
    return asked, [n for n in names if not pipeline.has_token_model(cfg, n)]


def partly_measured(output: str) -> tuple[int, int] | None:
    """(comparaisons sans note, comparaisons faites) quand une partie seulement est sans note
    (`pipeline.StepResult.done`), None sinon : le bandeau ne dit pas « aucune » à tort."""
    found = re.findall(rf"{pipeline.NO_MEASURE} pour (\d+) comparaisons? sur (\d+),", output)
    return (int(found[-1][0]), int(found[-1][1])) if found else None


def missing_files(output: str) -> list[str]:
    """Lignes d'un inventaire sur les enregistrements dont le fichier n'est plus là (dossier
    renommé ou déplacé, `ingest.ingest_notes`), précédées de leur jeu."""
    return _set_lines(output, MISSING_FILES)


def unreadable_files(output: str) -> list[str]:
    """Lignes d'un inventaire sur les fichiers en erreur (illisibles, hors d'un jeu), précédées de
    leur jeu."""
    return _set_lines(output, f"{pipeline.UNREADABLE} : ")


def not_reread(output: str) -> bool:
    """Un inventaire refait a-t-il laissé des enregistrements pas relus (`pipeline.UNREAD`) ?"""
    return any(line.startswith(f"{pipeline.UNREAD} : ") for line in output.splitlines())


RELINK_LINES = ("À RATTACHER", "REFUSÉ", "INTROUVABLE", "À VÉRIFIER", "rien à rattacher",
                "essai à blanc", "rattachement :")  # fmt: skip


def relink_command(cfg: dict[str, Any], apply: bool) -> list[str]:
    """`kit <projet> rattacher`, à blanc ou pour de bon."""
    command = calculs.chain_command(cfg["detecteur"]["dossier"], ())[:-1]
    return [*command, "rattacher", *(["--apply"] if apply else [])]


def relink_lines(output: str) -> list[str]:
    """Lignes de `kit … rattacher` à montrer sans ouvrir le volet (`ingest.relink_lines`)."""
    lines = dict.fromkeys(line.strip() for line in output.splitlines())
    return [line for line in lines if line.startswith(RELINK_LINES)]


def relink_seen(cfg: dict[str, Any], job: calculs.Job | None) -> bool:
    """Le dernier calcul est-il un essai à blanc réussi, qui a quelque chose à rattacher, et la
    base n'a-t-elle pas changé depuis ? Sinon le bouton « Rattacher » reste gris."""
    if job is None or job.running or job.state != calculs.DONE or job.title != RELINK_TRY:
        return False
    if not any(line.startswith("À RATTACHER") for line in relink_lines(calculs.tail(job.log, 400))):
        return False
    base = config_path(cfg, "db")
    files = [base, base.with_name(base.name + "-wal")]
    return all(f.stat().st_mtime <= job.log.stat().st_mtime for f in files if f.exists())


RELINK_TRY = "essai à blanc du rattachement"
RELINK_DONE = "rattachement des dossiers renommés"


def _set_lines(output: str, text: str) -> list[str]:
    """Lignes de l'inventaire qui contiennent `text`, précédées de leur jeu, sans doublon."""
    dataset, found = "", []
    for line in map(str.strip, output.splitlines()):
        if match := re.match(r"(jeu .+?) : \d+ (?:relus ou )?ajoutés, ", line):
            dataset = f"{match[1]} : "
        elif text in line:
            found.append(f"{dataset}{line}")
    return list(dict.fromkeys(found))


MISSING_FILES = "enregistrements du jeu en base sont introuvables"


def job_notes(output: str) -> tuple[list[str], list[str]]:
    """Lignes de la sortie d'un calcul à montrer sans ouvrir le volet : (échecs, les cinq
    derniers, puis encodeurs sautés et têtes à jetons retirées ; fuseau des en-têtes autre que
    celui du site, `ingest.header_tz_note`). Une ligne répétée n'est rendue qu'une fois."""
    lines = list(dict.fromkeys(line.strip() for line in output.splitlines()))
    failed = [line for line in lines if line.startswith("ÉCHEC")][-5:]
    skipped = [line for line in lines
               if line.endswith(" : sauté") or f" : {pipeline.TOKENS_POINTLESS} (" in line]
    clock = [line for line in lines if line.startswith("en-têtes à ") and "site déclaré à" in line]
    return failed + skipped, clock


@dataclass(frozen=True)
class Deposit:
    """Ce qui est déposé : jeux de `audio/` (dossiers), annotations reçues, et les jeux de la
    base (enregistrements, heures)."""

    raw: Path
    sets: list[str] | None  # None : dossier introuvable
    received: Path
    tables: int
    answers: int
    ingest: str
    in_base: pd.DataFrame


def deposit(con: sqlite3.Connection | None, cfg: dict[str, Any]) -> Deposit:
    from kit.inputs.externes import kit_exports, received_dir, received_tables

    raw = config_path(cfg, "raw")
    received = received_dir(cfg)
    there = received.is_dir()
    in_base = pd.DataFrame(columns=["jeu", "enregistrements", "heures", "micros"])
    if con is not None:
        in_base = pd.read_sql_query(
            "SELECT dataset AS jeu, COUNT(*) AS enregistrements, "
            "ROUND(SUM(duration_s) / 3600.0, 1) AS heures, "
            "COUNT(DISTINCT mic_id) AS micros "
            "FROM recordings GROUP BY dataset ORDER BY dataset",
            con,
        )
    return Deposit(
        raw=raw,
        sets=sorted(
            p.name
            for p in raw.iterdir()
            # Dossiers du système à la racine d'un disque externe : pas des jeux.
            if p.is_dir() and p.name[0] not in ".$" and p.name != "System Volume Information"
        )
        if raw.is_dir()
        else None,
        received=received,
        tables=len(received_tables(received)) if there else 0,
        answers=len([*received.glob("*reponses.json"), *kit_exports(received)]) if there else 0,
        ingest=pipeline.pipeline_settings(cfg)["ingest"],
        in_base=in_base,
    )


@dataclass(frozen=True)
class Flags:
    """Drapeaux de tous les enregistrements de la base. `patterns` : combien d'enregistrements
    portent exactement cet ensemble de drapeaux, hors ceux que rien n'écarte (`protected` : une
    cible y a été entendue, ou `keep`). Les compter par ensemble rend le total immédiat quand
    on coche une case, même sur 100 000 enregistrements. `received` : ceux que rien ne protège
    alors qu'une table reçue d'un autre outil y note une cible (`qc.positive_recordings`)."""

    total: int
    raised: dict[str, int]
    patterns: dict[frozenset[str], int]
    protected: int
    received: int = 0

    def excluded(self, keys: Iterable[str]) -> int:
        """Enregistrements écartés si `keys` écartent : la décision d'`embed.select_recordings`
        (`qc.is_excluded`, positifs entendus gardés)."""
        chosen = set(keys)
        return sum(n for flags, n in self.patterns.items() if flags & chosen)


def read_flags(con: sqlite3.Connection) -> Flags:
    heard = positive_recordings(con, heard_only=True)
    noted = positive_recordings(con, heard_only=False)
    names = [k for k in FLAG_NAMES if k not in (KEEP_FLAG, "annotated")]
    raised: Counter = Counter()
    patterns: Counter = Counter()
    total = protected = received = 0
    for rid, qc in con.execute("SELECT recording_id, qc_flags FROM recordings"):
        total += 1
        flags = parse_flags(qc)
        here = frozenset(k for k in names if flag_raised(flags, k))
        # « signalé » : le drapeau, calculé, noté à l'écoute ou confirmé à l'écoute.
        raised.update({k.removeprefix("confirmed_") for k in here})
        if rid in heard or flags.get(KEEP_FLAG):
            protected += 1
        else:
            patterns[here] += 1
            received += rid in noted
    return Flags(total, dict(raised), dict(patterns), protected, received)


def excluding(cfg: dict[str, Any], chosen: Iterable[str]) -> tuple[str, ...]:
    """Drapeaux écartants pour une liste `qc.exclude` donnée (versions confirmées et
    `discard` compris : `qc.excluding_flags`)."""
    return excluding_flags({"qc": {**(cfg.get("qc") or {}), "exclude": list(chosen)}})


def exclude_choices(cfg: dict[str, Any]) -> tuple[list[str], list[str]]:
    """(drapeaux proposés à cocher, autres drapeaux déjà dans `qc.exclude`, gardés tels quels)."""
    shown = [k for k in FLAG_TEXTS if k != DISCARD_FLAG]
    present = [str(k) for k in setting(cfg, "qc.exclude") or []]
    return shown, [k for k in present if k not in shown]


def computed_checks(cfg: dict[str, Any]) -> list[str]:
    """Contrôles cochés de `qc.checks`, dans l'ordre de `CHECKS`."""
    from kit.inputs.qc import enabled_checks

    return [c for c in CHECKS if c in enabled_checks(cfg)]


# --- Annotations -------------------------------------------------------------------------------


def received_text(con: sqlite3.Connection) -> str:
    """Part des tables reçues d'un autre outil dans le compte de `pipeline.listened_text`, qui
    les mêle aux écoutes d'ici ; vide s'il n'y en a pas. Une cible notée seulement dans une table :
    même règle que `read_flags` (`qc.positive_recordings`)."""
    only = {
        rid
        for (rid,) in con.execute(
            "SELECT recording_id FROM spans GROUP BY recording_id "
            "HAVING MIN(source IS 'external') = 1 EXCEPT "
            "SELECT w.recording_id FROM labels JOIN windows w USING (window_id)"
        )
    }
    noted = positive_recordings(con) - positive_recordings(con, heard_only=True)
    if not only and not noted:
        return ""
    return (
        "Ce compte comprend les tables d'annotations reçues : "
        f"{len(only)} de ces enregistrements n'ont pas encore été écoutés dans ce projet, et "
        f"{len(noted)} ont une cible notée seulement dans une table."
    )


def annotation_summary(con: sqlite3.Connection) -> tuple[str, str, pd.DataFrame]:
    """(phrase de la chaîne sur les enregistrements écoutés, `pipeline.listened_text` ; ce qui y
    vient des tables reçues, `received_text` ; intervalles encore valables par étiquette, dans la
    dernière version de chaque extrait : `dataset.current_intervals`)."""
    from kit.inputs.dataset import current_intervals, load_spans

    valid = current_intervals(*load_spans(con))
    table = (
        valid.groupby("label")
        .agg(fenêtres=("label", "size"), enregistrements=("recording_id", "nunique"))
        .reset_index()
        .rename(columns={"label": "étiquette"})
    )
    table["cible"] = table["étiquette"].isin(POSITIVE_LABELS).map({True: "positif sûr", False: ""})
    table = table.sort_values("fenêtres", ascending=False)
    return pipeline.listened_text(con), received_text(con), table


# --- Encodeurs et têtes ------------------------------------------------------------------------


def known_encoders(cfg: dict[str, Any]) -> tuple[list[str], list[str]]:
    """(encodeurs du projet, les autres) : ceux de `pipeline.encoders` et de la liste par défaut
    d'abord ; le reste d'`encoders.models` et les paquets ONNX du dossier des poids ensuite."""
    chosen = pipeline.pipeline_settings(cfg)["encoders"]
    usual = (_read_layer(DEFAULT_CONFIG).get("pipeline") or {}).get("encoders") or []
    models = list((cfg.get("encoders") or {}).get("models") or {})
    packages = sorted(p.parent.name for p in pipeline._packages(cfg).glob("*/manifest.json"))
    first = list(dict.fromkeys([*chosen, *(n for n in usual if n in models)]))
    return first, [n for n in dict.fromkeys([*models, *packages]) if n not in first]


def encoder_plan(cfg: dict[str, Any], name: str, subset: bool) -> dict[str, Any]:
    """`pipeline.encoding_plan` d'un encodeur, la ligne de texte de la chaîne et l'état de ses
    poids (`text`, `weights`)."""
    from kit.embedding.poids import weights_text

    con = pipeline.read_only_database(cfg)
    try:
        plan = pipeline.encoding_plan(con, cfg, name, subset)
        nothing = subset and con is not None and pipeline._subset(con, cfg).empty
    finally:
        if con is not None:
            con.close()
    return {**plan, "text": pipeline.plan_text(plan, subset), "weights": weights_text(cfg, name),
            "nothing_annotated": nothing}  # fmt: skip


def encoded_encoders(
    con: sqlite3.Connection | None, cfg: dict[str, Any]
) -> tuple[list[str], list[str]]:
    """(encodés, pas encore) parmi les encodeurs de l'étape Têtes : ceux qu'elle compare
    (`pipeline.encoders`) et ceux dont elle entraîne les têtes (`pipeline.score_encoders`). Même
    règle que la chaîne (`pipeline._usable_stock`) : un stock inscrit en base mais sans aucune
    partition est vide."""
    from kit.embedding.store import EmbeddingStore

    settings = pipeline.pipeline_settings(cfg)
    ready, missing = [], []
    for name in dict.fromkeys([*settings["encoders"], *settings["score_encoders"]]):
        stock = pipeline.stock_of(con, cfg, name)
        there = stock is not None and any(
            EmbeddingStore(config_path(cfg, "embeddings"), stock).fragments()
        )
        (ready if there else missing).append(name)
    return ready, missing


def recordings_count(con: sqlite3.Connection | None) -> int:
    if con is None:
        return 0
    return int(con.execute("SELECT COUNT(*) FROM recordings").fetchone()[0])


def head_rows(cfg: dict[str, Any]) -> pd.DataFrame:
    """Les têtes du registre : nom, famille, résumé, déployable, besoins, coût annoncé
    (`registre.describe_methods`)."""
    from kit.heads.registre import describe_methods

    return pd.DataFrame(
        {
            "tête": r["name"],
            "famille": r["family"],
            "ce qu'elle fait": r["summary"],
            "peut scorer": "oui" if r["deployable"] else "non (comparaison seule)",
            "demande": ", ".join(r["needs"]),
            "coût annoncé": ("CHÈRE : " if r["name"] in pipeline.COSTLY_HEADS else "")
            + (r["cost"] or "non mesuré"),
        }
        for r in describe_methods(cfg["head"]["n_splits"])
    )


@dataclass(frozen=True)
class Benchmark:
    """Le rapport de têtes d'un encodeur (et d'une cible s'il y en a plusieurs)."""

    encoder: str
    stock: str
    target: str | None
    report: HeadReport

    @property
    def recordings(self) -> pd.DataFrame:
        """Une ligne par tête, par enregistrement, de la meilleure AP à la moins bonne."""
        return self.report.table[self.report.table["level"] == "recording"]


def benchmarks(con: sqlite3.Connection | None, cfg: dict[str, Any]) -> list[Benchmark]:
    """Rapports `tetes_<stock>[_<cible>].csv` des encodeurs du projet, lus par le tableau de
    bord (`tableau.donnees.head_report`)."""
    settings = pipeline.pipeline_settings(cfg)
    reports = config_path(cfg, "reports")
    targets = TARGET_CODES if len(TARGET_CODES) > 1 else (None,)
    out = []
    for name in dict.fromkeys([*settings["encoders"], *settings["score_encoders"]]):
        stock = pipeline.stock_of(con, cfg, name)
        for target in targets if stock else ():
            key = f"{stock}{target_part(target, '_') if target else ''}".replace(":", "_")
            if (reports / f"tetes_{key}.csv").is_file():
                out.append(Benchmark(name, str(stock), target, head_report(reports, key)))
    return out


def best_choice(found: list[Benchmark]) -> tuple[list[str], list[str]]:
    """(encodeurs, têtes) cochés par défaut : pour chaque cible, l'encodeur et la tête
    déployable à la plus grande AP par enregistrement. Vides sans benchmark. Limite : la
    gagnante d'un tableau doit une part de sa place à la chance ; ce n'est qu'une case cochée
    d'avance, on choisit à la main, la sélection honnête sous les yeux."""
    best: dict[str | None, tuple[float, str, str]] = {}
    for bench in found:
        rows = bench.recordings.dropna(subset=["ap"])
        kept, _ = pipeline.deployable_heads(list(rows["head"]))
        for head, ap in zip(rows["head"], rows["ap"], strict=True):
            if head in kept and (bench.target not in best or ap > best[bench.target][0]):
                best[bench.target] = (float(ap), bench.encoder, head)
    return (
        list(dict.fromkeys(e for _, e, _ in best.values())),
        list(dict.fromkeys(h for _, _, h in best.values())),
    )


def thresholds(
    con: sqlite3.Connection | None, stocks: Iterable[str]
) -> list[tuple[str, list[str]]]:
    """(tête, ses lignes de seuil : `service.threshold_lines`) des dernières têtes entraînées
    de chaque stock : une version par stock, la plus récente."""
    from kit.service import threshold_lines

    out = []
    for stock in dict.fromkeys(stocks) if con is not None else ():
        rows = con.execute(
            "SELECT model_id, version, params_json FROM models WHERE kind = 'head' AND name = ? "
            "ORDER BY created_at DESC, model_id DESC",
            (stock,),
        ).fetchall()
        for model_id, version, params in rows:
            if version != rows[0][1]:
                continue
            decision = json.loads(params or "{}").get("decision")
            if decision:
                out.append((str(model_id), threshold_lines(decision)))
    return out


# --- Résultats des scores ----------------------------------------------------------------------

# Colonnes des points classés (`service.ranked_points`), dans l'ordre de l'écran : la conclusion
# juste après le point d'écoute. Le CSV garde ses noms et son ordre.
POINT_COLUMNS = {
    "target": ("cible", ""),
    "dataset": ("jeu", ""),
    "site": ("site", ""),
    "mic_id": ("micro", ""),
    "status": (
        "conclusion",
        "Présence confirmée : quelqu'un y a entendu la cible. À vérifier : le détecteur la "
        "signale, personne ne l'a encore entendue. Non détecté : ce n'est pas une absence.",
    ),
    "n_positive": ("signalés", "Enregistrements où le détecteur signale la cible."),
    "n_verified": ("entendus", "Enregistrements où quelqu'un a entendu la cible."),
    "n_annotated": ("déjà écoutés", "Enregistrements écoutés, dont le détecteur a appris."),
    "n_recordings": ("enregistrements", "Enregistrements notés."),
    "n_days_positive": ("jours signalés", "Jours avec au moins un signalement."),
    "n_suspect": ("suspects", "Signal trop bref ou isolé pour la règle d'agrégation."),
    "max_fraction": (
        "part de fenêtres, au plus",
        "Plus grande part de fenêtres signalées dans un même enregistrement.",
    ),
}


def point_columns(points: pd.DataFrame) -> tuple[list[str], dict[str, tuple[str, str]]]:
    """(ordre des colonnes, colonne → (en-tête, explication)) des points classés ; une colonne
    inconnue suit, sous son nom."""
    order = [c for c in POINT_COLUMNS if c in points]
    order += [c for c in points.columns if c not in POINT_COLUMNS]
    texts = {}
    for name in order:
        text, tip = POINT_COLUMNS.get(name, (name, ""))
        source = f"Dans le fichier : {name}." if text != name else ""
        texts[name] = (text, f"{tip} {source}".strip())
    return order, texts


def score_files(cfg: dict[str, Any], prefix: str, suffix: str) -> list[Path]:
    """Fichiers `<prefix>*<suffix>` des rapports (`points_*.csv`, `activite_*.png`), le plus
    récent d'abord."""
    folder = config_path(cfg, "reports")
    found = folder.glob(f"{prefix}*{suffix}") if folder.is_dir() else []
    return sorted(found, key=lambda p: p.stat().st_mtime, reverse=True)
