"""La chaîne en un clic d'un détecteur : `kit <détecteur> pipeline [ÉTAPES…] [--dry-run]`.

Cinq étapes, dans cet ordre (`STEPS`), appelées par les lanceurs du dossier du détecteur
(`detecteurs/<Nom>/1_inventaire_qc` … `5_visualiser`) :

1. `inventaire` : inventaire de `audio/` (`pipeline.ingest: auto`), import des bases annotées
   déposées dans `annotations_recues/`, contrôle audio, drapeaux, rapport d'inventaire ;
2. `encodage` : un sous-processus `kit … embed` par encodeur de `pipeline.encoders`, relancé
   s'il plante (abandon après plus de `pipeline.retries` échecs rapides d'affilée) ;
3. `tetes` : benchmark des têtes de `pipeline.heads` (têtes COMPARÉES) sur le stock de chaque
   encodeur, puis entraînement des têtes déployables de `pipeline.score_heads` (têtes
   ENTRAÎNÉES et qui scorent) pour chaque encodeur de `pipeline.score_encoders` ;
4. `scores` : encodage de ce qui manque au corpus entier (tout le corpus après un clic 2 en
   `pipeline.encode: annotated`, le reste d'un encodage inachevé en `all`), scores et
   décisions de chaque tête de `score_heads`, points classés, courbes d'activité ;
5. `visualisation` : ce que montrera le tableau de bord du détecteur (`kit/tableau/`) ;
   `kit <détecteur> pipeline visualisation` l'ouvre ensuite dans le navigateur.

Chaque étape est une fonction (`step_<nom>`) qui rend un `StepResult` ; `run_pipeline` les
enchaîne, machine tenue éveillée de la première à la dernière (`keep_awake` : benchmark et
entraînement des têtes durent des heures autant que l'encodage), n'arrête pas la chaîne sur un
échec (une étape ou un encodeur qui échoue est dit, les autres continuent), écrit un journal
Markdown (`<reports>/pipeline.md` : date, détecteur, étape, réglages lus, résultats chiffrés,
durée, échecs) et rend un code de sortie (0 : tout est passé). `--dry-run` (`plan`) affiche ce
qui serait fait sans rien écrire : la base s'ouvre en lecture seule (sans même les fichiers
`-wal`/`-shm` de SQLite, `read_only_database`), aucun sous-processus n'est lancé, le journal
n'est pas touché.

Écart voulu avec scripts/encodage/encode_modele.ps1 : les sous-processus d'encodage héritent
de l'environnement tel quel, sans `HF_HUB_OFFLINE=1` (que le .ps1 pose pour ne rien
retélécharger de Hugging Face en cours d'encodage). Raison : un détecteur neuf doit pouvoir
télécharger les poids qui lui manquent, au clic 2 comme par `kit … poids`. Limite : avec un
réseau, le cache Hugging Face peut être consulté au chargement d'un encodeur ; sans réseau,
lancer d'abord `kit … poids` sur une machine connectée.

Le lancement d'un sous-processus est injectable (`Chain.runner`) : les tests l'appellent en
processus, avec un encodeur factice.
"""

from __future__ import annotations

import contextlib
import json
import os
import re
import shlex
import sqlite3
import subprocess
import sys
import time
from collections.abc import Callable, Collection, Iterator
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd

from kit.core import detecteurs
from kit.core.config import PROJECT_ROOT, config_path, weights_dir
from kit.embedding.poids import (
    expected_rate,
    rate_of,
    weights_dir_text,
    weights_text,
    window_of,
)
from kit.inputs.qc import effective_checks, excluding_flags

STEPS = ("inventaire", "encodage", "tetes", "scores", "visualisation")
# Étapes que chaque lanceur appelle (`detecteurs/<Nom>/<lanceur>.cmd` et `.command`) : contrat
# vérifié par les tests (tests/interfaces/test_pipeline.py).
LAUNCHERS = {
    "1_inventaire_qc": ("pipeline", "inventaire"),
    "2_encodage_tetes": ("pipeline", "encodage", "tetes"),
    "3_scores": ("pipeline", "scores"),
    "4_annoter": ("annotate",),
    "5_visualiser": ("pipeline", "visualisation"),
}
INGEST_MODES = ("auto", "off")
ENCODE_MODES = ("all", "annotated")
# Pause entre deux essais d'un encodeur qui a planté : celle de
# scripts/encodage/encode_modele.ps1 (`Start-Sleep 30`), qui laisse la mémoire se libérer après
# un plantage ponctuel. Limite : choisie à l'usage, jamais mesurée.
RETRY_PAUSE_S = 30.0
# Relances d'un encodeur, règle de scripts/encodage/encode_modele.ps1 : seul un échec RAPIDE
# (essai de moins de 10 min) compte ; un essai plus long remet le compte à zéro, parce qu'un
# encodage de plusieurs jours peut planter ponctuellement (mémoire) après des heures de travail
# utile, que la reprise d'`embed` ne refait pas. Abandon quand les échecs rapides d'affilée
# dépassent `pipeline.retries` (une erreur qui revient tout de suite : config, poids, disque).
# Limite : 10 min est le seuil du .ps1, choisi à l'usage et jamais mesuré ; un encodeur qui
# plante toujours après 10 min serait relancé jusqu'au plafond `MAX_ATTEMPTS`.
RAPID_FAILURE_S = 600.0
# Plafond d'essais d'un encodeur, quelle que soit leur durée : la boucle du .ps1 n'en a pas, une
# chaîne lancée d'un clic doit finir. 50 essais longs, c'est au moins 50 × 10 min ≈ 8 h de
# plantages espacés : au-delà, la panne n'est plus ponctuelle.
MAX_ATTEMPTS = 50
# Têtes dont l'apprentissage se compte en heures (`heads/classiques.COST_NOTES`, mesures du
# 02/12/2026 sous charge) : annoncées avant l'entraînement.
COSTLY_HEADS = ("mlp", "gradient_boosting")
JOURNAL_NAME = "pipeline.md"
NOTHING_ANNOTATED = (
    "rien d'annoté pour l'encodage des seules fenêtres du benchmark (pipeline.encode: "
    "annotated) : annoter d'abord (page Annoter de l'application, ou lanceur 4_annoter), ou "
    "déposer des bases annotées dans annotations_recues/ puis refaire l'inventaire (page "
    "Données et contrôles de l'application, ou lanceur 1_inventaire_qc)"
)

Echo = Callable[[str], None]
# (arguments du sous-processus, journal où copier sa sortie, affichage) → code de sortie.
Runner = Callable[[list[str], Path, Echo], int]


# --- Réglages ----------------------------------------------------------------------------------


def pipeline_settings(cfg: dict[str, Any]) -> dict[str, Any]:
    """Section `pipeline` de la config, lue et contrôlée : `ingest` (auto | off ; YAML lit `off`
    sans guillemets comme faux, pris pour « off »), `encoders`, `encode` (all | annotated),
    `heads` (têtes comparées), `score_heads` (têtes entraînées et qui scorent),
    `score_encoders` (vide ou null : ceux de `encoders`), `retries` (relances après des échecs
    rapides d'affilée, `encode_with_retries`). Les listes passent par `_names` (une chaîne
    « lda, mlp » est découpée aux virgules, jamais lettre par lettre). `ValueError` pour une
    valeur inconnue : mode, encodeur absent de `encoders.models`, tête de `heads` que le
    benchmark ne connaît pas (`unknown_heads`, groupes développés), tête de `score_heads`
    absente du registre ; une faute de frappe ne doit pas changer la chaîne sans le dire. Une
    tête connue mais non déployable dans `score_heads` n'est pas une erreur : elle est dite et
    ignorée (`deployable_heads`)."""
    from kit.heads.registre import REGISTRY

    section = dict(cfg.get("pipeline") or {})
    ingest = section.get("ingest", "auto")
    ingest = {False: "off", True: "auto"}.get(ingest, ingest)
    if ingest not in INGEST_MODES:
        raise ValueError(f"pipeline.ingest : {ingest!r} (attendus : {', '.join(INGEST_MODES)})")
    encode = section.get("encode", "all")
    if encode not in ENCODE_MODES:
        raise ValueError(f"pipeline.encode : {encode!r} (attendus : {', '.join(ENCODE_MODES)})")
    retries = int(section.get("retries", 2) or 0)
    if retries < 0:
        raise ValueError(f"pipeline.retries : {retries} (attendu : 0 ou plus)")
    encoders = _names(section, "encoders")
    score_encoders = _names(section, "score_encoders") or list(encoders)
    known = (cfg.get("encoders") or {}).get("models") or {}
    for key, names in (("encoders", encoders), ("score_encoders", score_encoders)):
        # F10 : un paquet ONNX `<poids>/encoder/<nom>/manifest.json` est un encodeur connu
        unknown = [n for n in names if n not in known and not _onnx_package(cfg, n)]
        if unknown:
            raise ValueError(
                f"pipeline.{key} : encodeur(s) inconnu(s) {', '.join(unknown)} (encodeurs de "
                f"encoders.models : {', '.join(known) or 'aucun'} ; ou paquet ONNX "
                f"{_packages(cfg)}/<nom>/manifest.json)"
            )
        for n in names:  # F6 : backend manquant ou inconnu, dit avant tout encodage
            _check_backend(cfg, n, known.get(n))
    heads = _names(section, "heads")
    unknown = unknown_heads(heads)
    if unknown:
        raise ValueError(
            f"pipeline.heads : tête(s) inconnue(s) {', '.join(unknown)} (têtes du registre, "
            "groupes classiques et toutes, variantes knn:k=5, loss:<perte>, logistic:<pooling>, "
            "suffixes +R<n> ; kit <détecteur> heads --help)"
        )
    score_heads = _names(section, "score_heads")
    unknown = [h for h in score_heads if h not in REGISTRY]
    if unknown:
        raise ValueError(
            f"pipeline.score_heads : tête(s) inconnue(s) {', '.join(unknown)} (une tête du "
            "registre par nom, sans groupe ni variante ; kit <détecteur> train --help)"
        )
    return {
        "ingest": ingest,
        "encoders": encoders,
        "encode": encode,
        "heads": heads,
        "score_heads": score_heads,
        "score_encoders": score_encoders,
        "retries": retries,
    }


def _packages(cfg: dict[str, Any]) -> Path:
    """Dossier des paquets ONNX d'encodeurs : `<poids>/encoder` (`get_encoder`)."""
    try:
        return weights_dir(cfg) / "encoder"
    except (KeyError, TypeError):  # config partielle (tests) : pas de dossier des poids
        return Path("<poids>") / "encoder"


def _onnx_package(cfg: dict[str, Any], name: str) -> bool:
    """Le paquet ONNX `<poids>/encoder/<name>/manifest.json` existe-t-il (`get_encoder`) ?"""
    return (_packages(cfg) / name / "manifest.json").is_file()


def _check_backend(cfg: dict[str, Any], name: str, spec: dict[str, Any] | None) -> None:
    """F6 de l'audit de portabilité : `ValueError` qui liste les backends admis pour une entrée
    de `encoders.models` sans backend (ni paquet ONNX) ou à backend inconnu. Une entrée vide
    (`toy: {}`, encodeur branché par les tests) n'est pas lue ici : `get_encoder` la refuse avec
    le même message."""
    from kit.embedding.encoders import BACKENDS

    if not spec:
        return  # paquet ONNX sans entrée (déjà vérifié) ou entrée vide
    backend = spec.get("backend")
    if backend in BACKENDS or (backend in (None, "onnx") and _onnx_package(cfg, name)):
        return
    what = f"backend {backend!r} inconnu" if backend else "sans backend"
    raise ValueError(
        f"encoders.models.{name} : {what} (admis : {', '.join(BACKENDS)} ; ou paquet ONNX "
        f"{_packages(cfg) / name}/manifest.json)"
    )


def _names(section: dict[str, Any], key: str) -> list[str]:
    """Noms d'une clé de liste de `pipeline` : absente ou null → [] ; liste → ses éléments ;
    chaîne → découpée aux virgules, espaces retirés (« lda, mlp », comme `train --methods`),
    au lieu d'être découpée lettre par lettre ; tout autre type → `ValueError`."""
    value = section.get(key)
    if value is None:
        return []
    if isinstance(value, str):
        return [part.strip() for part in value.split(",") if part.strip()]
    if isinstance(value, (list, tuple)):
        return [str(item).strip() for item in value]
    raise ValueError(f"pipeline.{key} : {value!r} (liste attendue, ex. [birdnet, perch_v2])")


def unknown_heads(heads: list[str]) -> list[str]:
    """Têtes de `pipeline.heads` que le benchmark ne connaît pas, une fois les groupes
    développés (`head_benchmark.expand_methods` : classiques, toutes, losses, neighbors). Connue :
    une base du registre, `loss:<perte>`, `logistic:<pooling>` ou une variante à k voisins
    (`knn:k=5`, `head.neighbor_options`), avec des suffixes `+R<n>` valables pour elle
    (`regularization.names.validate`). Rien à contrôler : aucun import lourd."""
    if not heads:
        return []
    from kit.evaluation.head_benchmark import expand_methods
    from kit.heads.head import neighbor_options
    from kit.heads.losses import LOSSES
    from kit.heads.pooling import POOLINGS
    from kit.heads.registre import REGISTRY
    from kit.heads.regularization.names import parse_head, validate

    unknown = []
    for spec in expand_methods(heads) or []:
        try:
            base, regs = parse_head(spec)
            validate(base, regs)
            kind, _, rest = base.partition(":")
            known = (
                base in REGISTRY
                or (kind == "loss" and rest in LOSSES)
                or (kind == "logistic" and rest in POOLINGS)
                or neighbor_options(base) is not None
            )
        except ValueError:
            known = False
        if not known:
            unknown.append(spec)
    return unknown


def ordered_steps(steps: list[str] | tuple[str, ...] | None) -> list[str]:
    """Étapes demandées, sans doublon, dans l'ordre de la chaîne (`STEPS`) ; aucune : toutes.
    `ValueError` pour une étape inconnue, avec la liste des étapes."""
    if not steps:
        return list(STEPS)
    unknown = [s for s in steps if s not in STEPS]
    if unknown:
        raise ValueError(
            f"étape(s) inconnue(s) : {', '.join(unknown)} (étapes : {', '.join(STEPS)})"
        )
    return [s for s in STEPS if s in steps]


def deployable_heads(methods: list[str]) -> tuple[list[str], list[str]]:
    """(têtes déployables, têtes refusées) parmi `methods` (`registre.deployable_methods`) :
    une tête non déployable (dann, multiclass, variantes régularisées…) ne sert qu'au
    benchmark."""
    from kit.heads.registre import deployable_methods

    allowed = set(deployable_methods())
    kept = [m for m in dict.fromkeys(methods) if m in allowed]
    return kept, [m for m in dict.fromkeys(methods) if m not in allowed]


# --- Résultat d'une étape et journal -----------------------------------------------------------


@dataclass
class StepResult:
    """Ce qu'une étape a lu, fait et raté : la matière du journal."""

    step: str
    settings: dict[str, Any] = field(default_factory=dict)
    results: list[str] = field(default_factory=list)
    failures: list[str] = field(default_factory=list)
    seconds: float = 0.0
    # Stocks comparés sans aucune note (`no_measure_text`) : pas un échec (les têtes sont
    # entraînées), mais l'étape ne finit pas sur un simple « terminé ».
    unmeasured: list[str] = field(default_factory=list)
    compared: int = 0  # comparaisons de têtes finies, avec ou sans note
    # Étape des têtes finie sans échec et sans rien comparer (`no_comparison_text`).
    nothing_compared: bool = False
    unread: int = 0  # enregistrements qu'un inventaire refait n'a pas pu relire (`redo_state`)

    @property
    def ok(self) -> bool:
        return not self.failures

    @property
    def done(self) -> str:
        """Fin d'une étape sans échec : « terminé » ; suivi de `NO_MEASURE` si aucune comparaison
        n'a de note par enregistrement, ou de « … pour 1 comparaison sur 2 » ; de
        `NO_COMPARISON` si rien n'a été comparé ; de « 8 enregistrements PAS RELUS » après un
        inventaire refait incomplet."""
        if self.unread:
            return f"terminé, {_n_recordings(self.unread)} PAS RELU{'S' * (self.unread > 1)},"
        if self.nothing_compared:
            return f"terminé, {NO_COMPARISON},"
        if not self.unmeasured:
            return "terminé"
        n = len(self.unmeasured)
        if n >= self.compared:
            return f"terminé, {NO_MEASURE},"
        return f"terminé, {NO_MEASURE} pour {n} comparaison{'s' * (n > 1)} sur {self.compared},"


@dataclass
class Chain:
    """Contexte d'un passage : la config, l'affichage, le lancement des sous-processus
    (`run_subprocess`, remplaçable dans les tests), le fichier de `--config` à transmettre aux
    sous-processus, la mise en éveil (`keep_awake`, posée par `run_pipeline` pour toute la
    chaîne), la pause entre deux essais et l'horloge qui mesure la durée d'un essai
    (`encode_with_retries` ; remplaçable dans les tests). `current` : le `StepResult` de l'étape
    en cours, posé par chaque étape dès sa création, pour que `run_pipeline` garde au journal
    les réglages et résultats déjà obtenus si l'étape lève une erreur inattendue."""

    cfg: dict[str, Any]
    echo: Echo = print
    runner: Runner | None = None
    config_file: Path | None = None
    awake: Callable[[], contextlib.AbstractContextManager] | None = None
    pause_s: float = RETRY_PAUSE_S
    clock: Callable[[], float] = time.monotonic
    current: StepResult | None = None
    # Encodeurs dont l'encodage a échoué pendant ce passage (S59) : leurs têtes ne sont pas
    # entraînées sur un stock incomplet ou à pistes mêlées.
    failed_encoders: set[str] = field(default_factory=set)
    # Relire aussi les fichiers déjà inventoriés (`kit … ingest --force`) : bouton « Refaire
    # l'inventaire » de l'application, `application/refaire.py`.
    reingest: bool = False

    def start(self, step: str) -> StepResult:
        """`StepResult` neuf de l'étape `step`, retenu comme étape en cours (`current`)."""
        self.current = StepResult(step)
        return self.current

    def say(self, result: StepResult, text: str) -> None:
        """Résultat affiché et gardé pour le journal."""
        self.echo(text)
        result.results.append(text)

    def fail(self, result: StepResult, text: str) -> None:
        """Échec affiché et gardé pour le journal : l'étape rendra un code ≠ 0."""
        self.echo(f"ÉCHEC : {text}")
        result.failures.append(text)


def journal_path(cfg: dict[str, Any]) -> Path:
    """`<reports>/pipeline.md` : le journal de la chaîne du détecteur."""
    return config_path(cfg, "reports") / JOURNAL_NAME


def write_journal(cfg: dict[str, Any], result: StepResult, when: datetime | None = None) -> Path:
    """Ajoute l'entrée d'une étape au journal (`journal_path`) : date, détecteur, étape,
    réglages lus, résultats, durée, échecs. Une puce par ligne ; jamais réécrit, seulement
    complété (une chaîne interrompue garde les étapes déjà faites)."""
    path = journal_path(cfg)
    path.parent.mkdir(parents=True, exist_ok=True)
    when = when or datetime.now()
    name = (cfg.get("detecteur") or {}).get("nom", "?")
    lines = []
    if not path.exists():
        lines += [
            f"# Journal de la chaîne du détecteur {name}",
            "",
            "Écrit par `kit <détecteur> pipeline` (lanceurs du dossier du détecteur), une entrée "
            "par étape, la plus récente en bas.",
            "",
        ]
    lines += [f"## {when:%Y-%m-%d %H:%M} — {name} — {result.step}", ""]
    for key, value in result.settings.items():
        lines.append(f"- Réglage `{key}` : {value}")
    lines += [f"- {text}" for text in result.results]
    lines.append(f"- Durée : {_duration(result.seconds)}")
    if result.failures:
        lines += [f"- ÉCHEC : {text}" for text in result.failures]
    else:
        lines.append("- Échecs : aucun")
    with path.open("a", encoding="utf-8") as out:
        out.write("\n".join(lines) + "\n\n")
    return path


def _duration(seconds: float) -> str:
    if seconds < 60:
        return f"{seconds:.0f} s"
    if seconds < 3600:
        return f"{seconds / 60:.1f} min"
    return f"{seconds / 3600:.1f} h"


# --- Base, stocks, encodage ------------------------------------------------------------------


def _unplugged(cfg: dict[str, Any]) -> bool:
    """La base est-elle déclarée hors du dossier du détecteur (son `local.yaml` : disque externe,
    autre dossier) dans un dossier qui n'existe pas ? C'est un disque non branché, pas un
    détecteur neuf. Même règle pour tous les détecteurs (n° 228)."""
    folder = (cfg.get("detecteur") or {}).get("dossier")
    path = config_path(cfg, "db")
    try:
        external = bool(folder) and not detecteurs.inside(path, folder)
    except detecteurs.DetecteurInconnu:
        external = False
    return external and not path.parent.is_dir()


def open_database(cfg: dict[str, Any], create: bool = False) -> sqlite3.Connection | None:
    """Base du détecteur (`paths.db`), ouverte en écriture (`core.db.connect`). Absente : créée
    si `create` (inventaire), sinon None. Jamais créée sur un disque non branché (`_unplugged` :
    base déclarée hors du dossier du détecteur, dans un dossier absent). Limite : une base hors
    du dossier dont le dossier existe mais qui a été déplacée est recréée vide par l'inventaire."""
    from kit.core.db import connect

    path = config_path(cfg, "db")
    if not path.exists() and (not create or _unplugged(cfg)):
        return None
    return connect(path)


def read_only_database(cfg: dict[str, Any]) -> sqlite3.Connection | None:
    """Base en lecture seule (`--dry-run`), ou None si elle n'existe pas encore. Base fermée
    (pas de `<base>-wal` à côté) : ouverte `mode=ro&immutable=1`, SQLite n'y crée ni `-wal` ni
    `-shm` ; en `mode=ro` seul (`explore.open_readonly`, gardé pour les notebooks), il les crée
    à côté d'une base en WAL et les y laisse, alors que le plan promet de ne rien écrire. Base
    ouverte par un écrivain (`-wal` présent, ex. un encodage en cours) : `mode=ro`, qui lit ses
    pages pas encore reportées, et dont les fichiers existent déjà. Limite : en `immutable`,
    SQLite ne voit pas un écrivain qui démarrerait pendant le plan : ses décomptes peuvent être
    faux (lecture d'un état à moitié écrit), sans que rien ne soit jamais écrit."""
    path = config_path(cfg, "db")
    if not path.exists():
        return None
    if path.with_name(path.name + "-wal").exists():
        from kit.exploration.explore import open_readonly

        try:
            return open_readonly(path)
        except FileNotFoundError:
            return None
    from kit.core.db import sqlite_uri

    con = sqlite3.connect(sqlite_uri(path, mode="ro", immutable=1), uri=True)  # B35
    con.row_factory = sqlite3.Row
    return con


def _missing_database(cfg: dict[str, Any]) -> str:
    return (
        f"base introuvable : {config_path(cfg, 'db')} (paths.db) ; lancer d'abord "
        "1_inventaire_qc (kit <dossier> pipeline inventaire)"
        + (" ; disque de données branché ?" if _unplugged(cfg) else "")
    )


def _stock_tags(cfg: dict[str, Any], name: str) -> tuple[str, str]:
    """(nom rangé par `embed` pour l'encodeur `name`, suffixe attendu de son stock) d'après la
    config : chevauchement hors 0,5 (`@o<%>`), transformations et portes du traitement du
    signal en amont quand `signal_processing.position` contient upstream (comme
    `cli.upstream_chain` sans option). Limite : les `transforms` propres à une entrée de
    `encoders.models` ne sont pas suivies (aucun détecteur n'en a)."""
    from kit.embedding.encoders import stored_name
    from kit.embedding.grid import overlap_from_cfg
    from kit.heads.signal_processing import upstream_from_cfg

    # B8, S113 : nom de l'entrée, passe-bas compris (`encoders.stored_name`)
    name = stored_name(name, ((cfg.get("encoders") or {}).get("models") or {}).get(name))
    overlap = overlap_from_cfg(cfg)
    suffix = "" if abs(overlap - 0.5) < 1e-9 else f"@o{round(overlap * 100, 1):g}"
    position = (cfg.get("signal_processing") or {}).get("position") or []
    if "upstream" in position:
        chain = upstream_from_cfg(cfg)
        if chain.transforms:
            name = f"{name}+{chain.transform_tag()}"
        if chain.gates:
            suffix += f"+{chain.gate_tag()}"
    return name, suffix


def stock_of(con: sqlite3.Connection | None, cfg: dict[str, Any], name: str) -> str | None:
    """Identifiant du stock d'embeddings de l'encodeur `name` (nom de `encoders.models`) aux
    réglages de la config, ou None s'il n'a jamais été encodé : la ligne `models` (kind
    encoder) que `embed` range au début de son premier passage (`embed._register_identity`),
    sous le nom de l'encodeur. Plusieurs versions (bacpipe mis à jour) : la plus récente.
    Comme `cli._stock_dir`, mais sans instancier l'encodeur (il faudrait charger ses poids)."""
    if con is None:
        return None
    stored, suffix = _stock_tags(cfg, name)
    rows = con.execute(
        "SELECT model_id FROM models WHERE kind = 'encoder' AND name = ? "
        "ORDER BY created_at DESC, model_id DESC",
        (stored,),
    ).fetchall()
    for (model_id,) in rows:
        # `<nom>-<version>[@o<%>][+<portes>]` (`base.stock_id`, `embed.embed_recordings`).
        if not str(model_id).startswith(stored + "-"):
            continue
        rest = str(model_id)[len(stored) + 1 :]
        cut = min((i for i in (rest.find("@"), rest.find("+")) if i >= 0), default=len(rest))
        if cut and rest[cut:] == suffix:
            return str(model_id)
    return None


def stock_recordings(cfg: dict[str, Any], stock: str | None) -> set[str]:
    """Enregistrements déjà présents dans le stock (colonne recording_id des partitions,
    lecture seule) : ceux que la reprise d'`embed` sauterait."""
    import pyarrow.parquet as pq

    from kit.embedding.store import EmbeddingStore

    if stock is None:
        return set()
    store = EmbeddingStore(config_path(cfg, "embeddings"), stock)
    if not store.directory.is_dir():
        return set()
    done: set[str] = set()
    for path in store.fragments():
        done.update(pq.read_table(path, columns=["recording_id"]).column(0).to_pylist())
    return done


def _subset(con: sqlite3.Connection, cfg: dict[str, Any]) -> pd.DataFrame:
    """Enregistrements du benchmark (`dataset.benchmark_subset`) ; vide si rien n'est annoté."""
    from kit.inputs.dataset import benchmark_subset

    try:
        return benchmark_subset(con, cfg)
    except ValueError:  # aucune annotation : rien à encoder pour le benchmark
        return pd.DataFrame(columns=["recording_id"])


def stale_tracks(con: sqlite3.Connection, cfg: dict[str, Any], stock: str | None) -> int:
    """Enregistrements du stock encodés sur une autre piste que celle qu'il faudrait lire
    aujourd'hui (`channels.channel_plan` : nouvelle annotation sur l'autre piste, règle ou
    drapeau changés ; S59 de l'audit de portabilité). 0 pour un stock absent ou vide."""
    from kit.embedding.channels import channel_plan, channel_rules
    from kit.embedding.store import EmbeddingStore

    if stock is None:
        return 0
    store = EmbeddingStore(config_path(cfg, "embeddings"), stock)
    if not store.directory.is_dir():
        return 0
    rules = channel_rules(cfg["audio"].get("channel_rules"))
    plan = channel_plan(con, store, cfg["audio"]["channel"], rules, thresholds=cfg["qc"])
    return int(plan.loc[plan["stale"], "recording_id"].nunique())


def stale_text(name: str, stock: str, n: int) -> str:
    """Message d'un stock à pistes périmées : ce qu'il faut lancer."""
    return (
        f"{name} : {n} enregistrements du stock {stock} sont encodés sur une autre piste que "
        "celle à lire (annotés depuis sur l'autre piste, règle ou drapeau changés) : ni "
        f"encodage ni têtes sur ce stock ; `kit <détecteur> pistes --encoder {stock}` les "
        "montre, `--apply` les retire, puis relancer l'encodage, qui les réencode"
    )


def encoding_plan(
    con: sqlite3.Connection | None, cfg: dict[str, Any], name: str, subset: bool
) -> dict[str, Any]:
    """Ce que l'encodage de `name` ferait, sans rien lancer : `stock` (None s'il est neuf),
    `selected` (enregistrements gardés par les drapeaux, `qc.excluding_flags`, et pour
    `subset` ceux du benchmark), `todo` (pas encore dans le stock), `hours` (audio à encoder),
    `windows` (fenêtres estimées : durée de fenêtre et pas du stock, sinon de la config ou de
    `poids.WINDOW_S`), `eta_h` (au débit cumulé du stock, `totals` de sa ligne `models` ; None
    s'il est neuf) et, sans débit mesuré, `expected_h` et `expected` (au débit relevé ailleurs,
    `poids.expected_rate`, et sa source ; None s'il n'y en a pas), `stale` (enregistrements du
    stock à la piste périmée, `stale_tracks` : l'encodage les refuserait, S59), `rate` (f_e de
    l'encodeur : celle rangée avec le stock, sinon `poids.rate_of` ; None si inconnue) et
    `beyond` (enregistrements à encoder que le passe-bande en amont de l'encodeur écartera,
    f_e trop basse pour sa bande, B37).
    Limite : `embed` contrôle au passage les enregistrements pas encore contrôlés et peut en
    écarter : `todo` est un maximum."""
    from kit.core.db import encoder_params
    from kit.embedding.embed import select_recordings

    plan: dict[str, Any] = {"encoder": name, "stock": None, "selected": 0, "todo": 0,
                            "hours": 0.0, "windows": None, "eta_h": None, "expected_h": None,
                            "expected": None, "stale": 0, "rate": rate_of(cfg, name),
                            "beyond": 0}  # fmt: skip
    if con is None:
        return plan
    recordings = select_recordings(
        con,
        utc_offset_h=cfg["recorder"]["filename_utc_offset_h"],
        exclude_flags=excluding_flags(cfg),
    )
    if subset:
        recordings = recordings[recordings["recording_id"].isin(_subset(con, cfg)["recording_id"])]
    stock = stock_of(con, cfg, name)
    done = stock_recordings(cfg, stock)
    todo = recordings[~recordings["recording_id"].isin(done)]
    duration = pd.to_numeric(todo["duration_s"], errors="coerce").fillna(0.0)
    plan |= {"stock": stock, "selected": len(recordings), "todo": len(todo),
             "hours": float(duration.sum()) / 3600,
             "stale": stale_tracks(con, cfg, stock)}  # fmt: skip
    params: dict[str, Any] = {}
    if stock is not None:
        with contextlib.suppress(ValueError):
            params = encoder_params(con, stock)
    plan["rate"] = params.get("sample_rate") or plan["rate"]
    plan["beyond"] = _beyond_band(cfg, name, todo)
    window_s = params.get("window_s") or window_of(cfg, name)
    if window_s:
        from kit.embedding.grid import hop_for_overlap, overlap_from_cfg, window_grid

        hop_s = params.get("hop_s") or hop_for_overlap(round(window_s, 2), overlap_from_cfg(cfg))
        # F9 : la grille d'`embed` (`window_grid`), fenêtre alignée sur la fin comprise, comme
        # `tableau.donnees.expected_windows` (avant : (durée − fenêtre) // pas + 1, sans elle)
        counts = duration[duration > 0].round(2).value_counts()
        plan["windows"] = int(
            sum(n * len(window_grid(float(d), window_s, hop_s)) for d, n in counts.items())
        )
    totals = params.get("totals") or {}
    if plan["windows"] is not None and totals.get("wall_s") and totals.get("windows"):
        plan["eta_h"] = plan["windows"] / (totals["windows"] / totals["wall_s"]) / 3600
    rate = expected_rate(cfg, name)
    if plan["eta_h"] is None and plan["windows"] and rate is not None:
        plan["expected_h"] = plan["windows"] / rate[0] / 3600
        plan["expected"] = f"{rate[0]:g} fenêtres/s, {rate[1]}"
    return plan


def _beyond_band(cfg: dict[str, Any], name: str, todo: pd.DataFrame) -> int:
    """Enregistrements de `todo` que le passe-bande en amont de l'encodeur `name` écartera
    (`Upstream.beyond`, B37) ; 0 sans passe-bande ou sans f_e connue."""
    from kit.embedding.encoders import encoder_upstream

    try:
        chain = encoder_upstream(name, cfg)
    except (ValueError, KeyError, TypeError):  # réglage invalide : `embed` le dira
        return 0
    if chain is None or "bandpass" not in chain.transforms or todo.empty:
        return 0
    rates = pd.to_numeric(todo["sample_rate"], errors="coerce").dropna()
    return int(sum(chain.beyond(int(sr)) for sr in rates))


def plan_text(plan: dict[str, Any], subset: bool) -> str:
    """Une ligne : encodeur, stock, enregistrements à encoder, heures d'audio, durée estimée."""
    scope = "fenêtres du benchmark" if subset else "tout le corpus"
    stock = plan["stock"] or "stock neuf"
    text = (
        f"{plan['encoder']} ({stock}, {scope}) : {plan['todo']} enregistrements à encoder sur "
        f"{plan['selected']} retenus ({plan['hours']:.1f} h d'audio"
    )
    if plan.get("stale"):  # S59 : pas « à jour » quand des pistes sont périmées
        text += f", {plan['stale']} enregistrements encodés sur une autre piste que celle à lire"
    if plan.get("beyond"):  # B37 : écartés par le passe-bande en amont, dits avant l'encodage
        text += (
            f", dont {plan['beyond']} que le passe-bande en amont écartera (f_e trop basse pour "
            "sa bande)"
        )
    if not plan["todo"]:
        return text + (")" if plan.get("stale") else ", stock à jour)")
    if plan["windows"] is not None:
        text += f", ≈ {plan['windows']} fenêtres"
    if plan["eta_h"] is not None:
        text += f", ≈ {_duration(plan['eta_h'] * 3600)} au débit déjà mesuré"
    elif plan.get("expected_h") is not None:
        text += (
            f", ≈ {_duration(plan['expected_h'] * 3600)} au débit relevé ailleurs "
            f"({plan['expected']}), jamais mesuré sur cette machine"
        )
    else:
        text += ", durée inconnue : débit jamais mesuré sur cette machine"
    return text + ")"


def embed_command(
    cfg: dict[str, Any], name: str, subset: bool, config_file: Path | None = None
) -> list[str]:
    """`python -m kit <dossier> [--config <fichier>] embed --encoder <nom>
    [--subset benchmark]` : l'encodage d'un encodeur dans son propre processus (un plantage
    de l'encodeur, mémoire comprise, n'emporte pas la chaîne)."""
    argv = [sys.executable, "-m", "kit", str(cfg["detecteur"]["dossier"])]
    if config_file is not None:
        argv += ["--config", str(Path(config_file).resolve())]
    argv += ["embed", "--encoder", name]
    return argv + (["--subset", "benchmark"] if subset else [])


def shown_command(argv: list[str]) -> str:
    """`argv` (`embed_command`) telle qu'on la colle dans un terminal ouvert à la racine du
    dépôt : `uv run kit <dossier> …`, la forme de l'aide. Un argument qui a un autre caractère
    que lettres, chiffres et « _ . / : - » est entre guillemets sous Windows (cmd, PowerShell et
    bash les acceptent), et protégé pour bash et zsh ailleurs (`shlex.quote` : apostrophe,
    parenthèse, « & », « $ »). X53 du troisième tour de l'audit de portabilité : le plan à blanc
    affichait « -m kit … », qui ne lance rien."""
    args = argv[argv.index("kit") + 1 :]
    if sys.platform == "win32":
        quoted = [a if re.fullmatch(r"[A-Za-z0-9_./:-]+", a) else f'"{a}"' for a in args]
    else:
        quoted = [shlex.quote(a) for a in args]
    return " ".join(["uv run kit", *quoted])


def tokens_command(cfg: dict[str, Any], name: str, config_file: Path | None = None) -> list[str]:
    """`python -m kit <dossier> [--config <fichier>] tokens --encoder <nom>` : les jetons des
    fenêtres du benchmark, dans leur propre processus (F5 de l'audit de portabilité)."""
    argv = [sys.executable, "-m", "kit", str(cfg["detecteur"]["dossier"])]
    if config_file is not None:
        argv += ["--config", str(Path(config_file).resolve())]
    return argv + ["tokens", "--encoder", name]


def has_token_model(cfg: dict[str, Any], name: str) -> bool:
    """Faux si l'entrée `name` ne peut pas rendre de jetons : backend birdnet3, ou bacpipe sur
    un modèle hors de `service.token_encoders()` (BirdNET 2.4…). Vrai sinon (avex, paquet
    ONNX : `kit … tokens` le dit). Relecture du lot 11a de l'audit de portabilité (F5)."""
    from kit.service import token_encoders

    spec = ((cfg.get("encoders") or {}).get("models") or {}).get(name) or {}
    backend = spec.get("backend")
    if backend == "birdnet3":
        return False
    if backend == "bacpipe":
        return spec.get("model", name) in token_encoders()
    return True


def ensure_tokens(
    chain: Chain, result: StepResult, name: str, methods: list[str] | None
) -> list[str] | None:
    """F5 de l'audit de portabilité : `pipeline.heads` nomme une tête à jetons (attentive,
    proto_probe, cascade, logistic:<pooling>) : les jetons qui manquent sont calculés avant le
    benchmark (`kit … tokens`, sous-processus, une seule fois ; ce qui est fait est sauté).
    Sans tête à jetons nommée (liste par défaut comprise), rien : leur calcul est un encodage.
    Un échec est dit ; le benchmark suit, et dit les têtes qu'il ne peut pas évaluer.

    Rend les têtes à comparer pour cet encodeur : `methods`, ou, pour un encodeur sans jetons
    (`has_token_model`), `methods` sans les têtes à jetons, retirées et dites, sans lancer
    `kit … tokens` (relecture du lot 11a : avant, l'étape échouait deux fois, au calcul des
    jetons puis au benchmark, sans dire que BirdNET n'en a pas)."""
    from kit.evaluation.head_benchmark import is_token_method

    if not methods or not any(is_token_method(m) for m in methods):
        return methods
    wanted = ", ".join(m for m in methods if is_token_method(m))
    if not has_token_model(chain.cfg, name):
        from kit.service import token_encoders

        chain.say(
            result,
            f"{name} : {TOKENS_POINTLESS} ({wanted} retirées pour cet encodeur : il "
            f"n'expose pas de jetons ; modèles qui en ont : {', '.join(token_encoders())})",
        )
        return [m for m in methods if not is_token_method(m)]
    log = config_path(chain.cfg, "reports") / "pipeline" / f"jetons_{name}.log"
    runner = chain.runner or run_subprocess
    chain.echo(f"--- {name} : jetons des têtes {wanted} ({log})")
    code = runner(tokens_command(chain.cfg, name, chain.config_file), log, chain.echo)
    if code == 0:
        chain.say(result, f"{name} : jetons à jour ; journal {log}")
    else:
        chain.fail(result, f"{name} : jetons en échec (code {code}) ; journal {log}")
    return methods


def run_subprocess(argv: list[str], log: Path, echo: Echo) -> int:
    """Lance `argv` depuis la racine du dépôt, affiche sa sortie en direct et la copie dans
    `log` (ajout). Rend son code de sortie (127 s'il n'a pas pu démarrer). Interrompu
    (Ctrl+C) : le sous-processus est arrêté avant de rendre la main."""
    log.parent.mkdir(parents=True, exist_ok=True)
    env = {**os.environ, "PYTHONIOENCODING": "utf-8"}
    with log.open("a", encoding="utf-8") as out:
        out.write(f"\n--- {datetime.now():%Y-%m-%d %H:%M:%S} : {' '.join(argv)}\n")
        try:
            proc = subprocess.Popen(
                argv,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
                cwd=PROJECT_ROOT,
                env=env,
            )
        except OSError as error:
            out.write(f"lancement impossible : {error}\n")
            echo(f"lancement impossible : {error}")
            return 127
        try:
            assert proc.stdout is not None
            for line in proc.stdout:
                echo(line.rstrip("\r\n"))
                out.write(line)
                out.flush()
            code = proc.wait()
        except KeyboardInterrupt:
            proc.terminate()
            proc.wait()
            raise
        out.write(f"--- code de sortie {code}\n")
    return code


# Windows, SetThreadExecutionState : ES_CONTINUOUS garde l'état jusqu'au prochain appel,
# ES_SYSTEM_REQUIRED empêche la mise en veille, ES_DISPLAY_REQUIRED l'extinction de l'écran.
# L'écran compte : le PC du stage n'a que la veille moderne (`powercfg /a`, 03/12/2026 :
# « Veille (Mode faible consommation S0) » seule, ni S1, ni S2, ni S3), où l'extinction de
# l'écran fait entrer la machine en veille. D'où 0x80000003, comme
# scripts/encodage/encode_modele.ps1 (« système + écran, contre la veille moderne »).
ES_CONTINUOUS = 0x80000000
ES_SYSTEM_REQUIRED = 0x00000001
ES_DISPLAY_REQUIRED = 0x00000002


@contextlib.contextmanager
def keep_awake() -> Iterator[None]:
    """Machine tenue éveillée pendant le bloc : Windows, `SetThreadExecutionState`
    (ES_CONTINUOUS | ES_SYSTEM_REQUIRED | ES_DISPLAY_REQUIRED = 0x80000003, comme
    scripts/encodage/encode_modele.ps1 : en veille moderne S0, l'écran qui s'éteint endort la
    machine ; rendu à la fin) ; macOS, `caffeinate -i -w <pid>` (s'arrête avec ce processus,
    et à la fin du bloc) ; Linux, `systemd-inhibit --what=idle:sleep` sur un `tail --pid
    <pid>` (s'arrête avec ce processus, et à la fin du bloc ; D21 de l'audit de portabilité).
    Rien n'a pu être posé (Linux sans systemd, autre système, commande absente) : une ligne le
    dit (« lancer sous systemd-inhibit »), au lieu de laisser la veille suspendre le travail en
    silence. Limite : ne retient pas une veille demandée à la main (capot fermé, bouton)."""
    if sys.platform == "win32":
        import ctypes

        kernel = ctypes.windll.kernel32  # type: ignore[attr-defined]
        kernel.SetThreadExecutionState(ES_CONTINUOUS | ES_SYSTEM_REQUIRED | ES_DISPLAY_REQUIRED)
        try:
            yield
        finally:
            kernel.SetThreadExecutionState(ES_CONTINUOUS)
        return
    caffeinate = None
    pid = str(os.getpid())
    if sys.platform == "darwin":
        with contextlib.suppress(OSError):
            caffeinate = subprocess.Popen(["caffeinate", "-i", "-w", pid])
    elif sys.platform.startswith("linux"):
        with contextlib.suppress(OSError):
            caffeinate = subprocess.Popen(
                [
                    "systemd-inhibit", "--what=idle:sleep", "--who=kit",
                    "--why=encodage en cours", "--mode=block", "tail", f"--pid={pid}", "-f",
                    "/dev/null",
                ]  # fmt: skip
            )
    if caffeinate is None:
        print(
            "attention : la machine n'est pas tenue éveillée (Windows, macOS ou Linux avec "
            "systemd seulement) : désactiver la mise en veille, ou lancer sous systemd-inhibit",
            flush=True,
        )
    try:
        yield
    finally:
        if caffeinate is not None:
            caffeinate.terminate()


def encode_with_retries(chain: Chain, result: StepResult, name: str, subset: bool) -> bool:
    """Encode `name` dans un sous-processus, relancé s'il sort en erreur (la reprise d'`embed`
    saute ce qui est fait), pause de `Chain.pause_s` entre deux essais. Règle de
    scripts/encodage/encode_modele.ps1 : seuls comptent les échecs rapides d'affilée (essai de
    moins de `RAPID_FAILURE_S`, mesuré par `Chain.clock`), un essai plus long remet le compte à
    zéro ; abandon quand ce compte dépasse `pipeline.retries` (0 : aucune relance, même après
    un essai long), ou après `MAX_ATTEMPTS` essais. Journal :
    `<reports>/pipeline/encodage_<nom>.log`."""
    settings = pipeline_settings(chain.cfg)
    retries = settings["retries"]
    argv = embed_command(chain.cfg, name, subset, chain.config_file)
    log = config_path(chain.cfg, "reports") / "pipeline" / f"encodage_{name}.log"
    runner = chain.runner or run_subprocess
    rapid = 0
    for attempt in range(1, MAX_ATTEMPTS + 1):
        chain.echo(f"--- {name} : essai {attempt} ({log})")
        began = chain.clock()
        code = runner(argv, log, chain.echo)
        took = chain.clock() - began
        if code == 0:
            chain.say(result, f"{name} : encodé (essai {attempt}) ; journal {log}")
            return True
        rapid = rapid + 1 if took < RAPID_FAILURE_S else 0
        chain.echo(
            f"{name} : sortie en erreur (code {code}) après {_duration(took)}, essai {attempt} ; "
            f"échecs rapides d'affilée : {rapid} (abandon au-delà de {retries} relances)"
        )
        if not retries or rapid > retries:
            why = (
                "aucune relance (pipeline.retries: 0)"
                if not retries
                else f"{rapid} échecs rapides d'affilée (moins de "
                f"{_duration(RAPID_FAILURE_S)} chacun)"
            )
            chain.fail(
                result,
                f"{name} : encodage en échec après {attempt} essais, {why} ; journal {log}",
            )
            return False
        if attempt < MAX_ATTEMPTS and chain.pause_s:
            time.sleep(chain.pause_s)
    chain.fail(
        result,
        f"{name} : encodage en échec après {MAX_ATTEMPTS} essais (plafond MAX_ATTEMPTS) ; "
        f"journal {log}",
    )
    return False


def _awake(chain: Chain) -> contextlib.AbstractContextManager:
    return (chain.awake or keep_awake)()


# --- Messages ---------------------------------------------------------------------------------


def explain(error: Exception) -> str:
    """Message d'une erreur attendue de l'apprentissage, sans trace : cible sans positif, sans
    négatif écouté (le message dit déjà quoi faire, `dataset.single_class_error`), positifs sur
    un seul point, trop peu de micros à positifs pour les folds groupés par micro."""
    from kit.inputs.dataset import NO_LISTENED_NEGATIVE

    text = str(error)
    if NO_LISTENED_NEGATIVE in text:
        return text
    if "au moins deux groupes" in text and "#" in text:  # B22 : un seul enregistrement annoté
        return (
            "annotations sur un seul enregistrement d'un détecteur à un seul point (micro), "
            "jugé par enregistrement : la validation croisée tient un enregistrement à l'écart "
            "dans chaque fold ; annoter au moins un autre enregistrement avant d'entraîner ou de "
            "comparer des têtes"
        )
    if "au moins deux groupes" in text:  # B22 : annotations sur un seul des points
        return (
            "annotations sur un seul point (micro) alors que le détecteur en a plusieurs : la "
            "validation croisée tient un point à l'écart dans chaque fold ; annoter au moins un "
            "autre point avant d'entraîner ou de comparer des têtes (un détecteur qui n'a qu'un "
            "point est jugé par enregistrement, sans rien à faire)"
        )
    if "positifs sur un seul point" in text and "#" in text:  # B22 : folds par enregistrement
        return (
            f"{text} ; détecteur à un seul point, folds par enregistrement : annoter des "
            "positifs dans au moins un autre enregistrement"
        )
    if "positifs sur un seul point" in text:
        return (
            f"{text} ; annoter des positifs sur au moins un autre point (micro) avant "
            "d'entraîner ou de comparer des têtes"
        )
    if "une seule classe" in text or "sans label" in text:
        return (
            f"{text} : une cible sans positif (ou sans négatif) annoté ; annoter d'abord "
            "(4_annoter) ou déposer des bases annotées dans annotations_recues/ puis relancer "
            "1_inventaire_qc"
        )
    if "inconnu dans la table models" in text and ":head" in text:  # B13 (identifiant brut)
        return (
            f"{text} : pas de tête de cette version pour cette cible (cible ajoutée ou sautée "
            "à l'entraînement depuis) ; annoter la cible puis `kit <détecteur> train` ou "
            "`retrain`"
        )
    if "n_splits" in text or "number of groups" in text:
        return (
            f"{text} : trop peu de micros à positifs pour la validation croisée groupée par "
            "micro (head.n_splits) ; annoter des positifs sur plus de micros"
        )
    return text


def track_warnings(con: sqlite3.Connection, cfg: dict[str, Any]) -> list[str]:
    """Problèmes de piste écoutée, dits par l'étape `encodage` comme par `kit … pistes`
    (`embedding.channels.listening_warnings`, aux seuils `qc` du détecteur) : cible tracée sur
    plusieurs pistes d'un enregistrement (S70), commentaire qui contredit les intervalles
    (S65)."""
    from kit.embedding.channels import listening_warnings

    return listening_warnings(con, cfg["qc"])


def band_warnings(
    con: sqlite3.Connection, cfg: dict[str, Any], encoder_rate: float | None = None
) -> list[str]:
    """Cibles et positifs que l'encodeur ne peut pas entendre (S86 de l'audit de portabilité),
    dits par `kit … embed` (donc à l'étape `encodage`, qui le lance) : bande d'une cible
    (`signal.band_hz`) au-dessus de la moitié de la f_e de l'encodeur (`encoder_rate` :
    le rééchantillonnage l'efface ou la coupe), et intervalles certains encore valables d'une
    cible tracés sur des fichiers dont la moitié de la f_e (ou de celle de l'encodeur, si elle
    est plus basse) est sous la borne haute de sa bande. Leurs labels restent positifs : une
    tête y apprendrait autre chose que la cible (f_e du fichier, bruit). Rien n'est retiré."""
    from kit.inputs.dataset import current_intervals, load_spans
    from kit.inputs.labels import UNCERTAIN_LABELS, signals_of, target_of

    signals = signals_of(cfg)
    out = []
    top = float(encoder_rate) / 2 if encoder_rate else None
    for code, signal in signals.items():
        lo, hi = (float(f) for f in signal["band_hz"])
        if top is not None and hi > top:
            what = "effacée" if lo >= top else "coupée"
            out.append(
                f"cible {code} : bande {lo:g}–{hi:g} Hz au-dessus de la moitié de la f_e de "
                f"l'encodeur ({top:g} Hz), {what} au rééchantillonnage"
            )
    spans, intervals = load_spans(con)
    if intervals.empty:
        return out
    valid = current_intervals(spans, intervals)
    valid = valid[~valid["label"].isin(UNCERTAIN_LABELS)]
    valid = valid.assign(target=valid["label"].map(target_of)).dropna(subset=["target"])
    rates = dict(con.execute("SELECT recording_id, sample_rate FROM recordings").fetchall())
    half = valid["recording_id"].map(rates).astype(float) / 2
    if top is not None:
        half = half.clip(upper=top)
    for code, signal in signals.items():
        hi = float(signal["band_hz"][1])
        mine = valid["target"] == code
        cut = mine & (half < hi)
        if cut.any():
            out.append(
                f"cible {code} : {int(cut.sum())} intervalles sur {int(mine.sum())} tracés sur "
                f"{valid.loc[cut, 'recording_id'].nunique()} enregistrements dont la moitié de "
                f"la f_e (fichier ou encodeur) est sous la borne haute de sa bande ({hi:g} Hz) : "
                "positifs que l'encodeur entend mal ou pas"
            )
    return out


def received_only(con: sqlite3.Connection) -> int:
    """Enregistrements que `annotated_recordings` compte comme écoutés alors que tous leurs
    extraits viennent d'une table reçue d'un autre outil (`source` « external »), sans aucun
    label de fenêtre : personne ne les a encore écoutés dans ce projet."""
    query = (
        "SELECT recording_id FROM spans GROUP BY recording_id "
        "HAVING MIN(source IS 'external') = 1 EXCEPT "
        "SELECT w.recording_id FROM labels JOIN windows w USING (window_id)"
    )
    return len(con.execute(query).fetchall())


def listened_text(con: sqlite3.Connection, received: bool = True) -> str:
    """Enregistrements écoutés, avec et sans cible (`workbench.annotated_recordings`) : depuis le
    n° 231, les négatifs ne viennent que de ce qui a été écouté. Sans aucun enregistrement
    écouté sans cible, le dire : les seuls négatifs possibles sont les parties écoutées autour
    des chants, et un clip non listé ne compte plus. Le compte comprend les tables reçues d'un
    autre outil : la phrase dit combien d'enregistrements n'y sont que par elles
    (`received_only`), sauf avec `received=False` (la page Annoter le dit elle-même)."""
    from kit.annotation.workbench import annotated_recordings

    heard, positive = annotated_recordings(con)
    without = len(heard - positive)
    text = (
        f"annotations : {len(heard)} enregistrements écoutés, {len(heard & positive)} avec une "
        f"cible, {without} sans (les négatifs ne viennent que des fenêtres écoutées)"
    )
    if received and (only := received_only(con)):
        text += (
            " ; parmi eux, pas encore écoutés dans ce projet et connus seulement par une table "
            f"d'annotations reçue : {only}"
        )
    if heard and not without:
        text += (
            " ; aucun enregistrement écouté sans cible : seules les parties écoutées autour des "
            "chants donneront des négatifs, un clip non listé n'en donne aucun (déclarer les "
            "clips écoutés sans la cible : table « fond » dans annotations_recues/, ou une "
            "file du poste)"
        )
    return text


def flags_text(flagged: dict[str, int], cfg: dict[str, Any] | None = None) -> str:
    """Drapeaux d'inventaire d'un passage, lus selon `qc.exclude` du détecteur (« jamais
    encodés » pour ceux qui écartent, « remarque » pour les autres). Avec les exclusions
    d'A. blanci : le texte d'avant le template, mot pour mot."""
    keys = excluding_flags(cfg)
    names = {"duration_off": "de durée anormale", "off_campaign": "hors relevé"}
    excluded = [f"{flagged.get(k, 0)} {t}" for k, t in names.items() if k in keys]
    remarks = [f"{flagged.get(k, 0)} {t}" for k, t in names.items() if k not in keys]
    remarks += [
        f"{flagged.get('clock_off', 0)} à l'horloge douteuse",
        f"{flagged.get('survey_edge', 0)} en bordure de relevé (zone tampon, encodés)",
    ]
    head = f"signalés (jamais encodés) : {', '.join(excluded)} ; " if excluded else ""
    return f"{head}remarque : {', '.join(remarks)}"


def annotated_text(counts: dict[str, int], cfg: dict[str, Any] | None = None) -> str:
    """Drapeaux posés à l'écoute ; « jamais encodés » seulement si `muffled` écarte ;
    inutilisables (`discard`, S21) comptés à part, toujours écartés."""
    muffled = "jamais encodés" if "muffled" in excluding_flags(cfg) else "remarque"
    return (
        f"posés à l'écoute, sur {counts['annotated']} enregistrements annotés : "
        f"{counts['muffled']} son étouffé ({muffled}), "
        f"{counts.get('discard', 0)} inutilisables (jamais encodés), "
        f"{counts['rain']} pluie (remarque)"
    )


def survey_rule_lines(con: sqlite3.Connection, cfg: dict[str, Any]) -> list[str]:
    """Journal du hors relevé : relevés aux dates déclarées (`qc.surveys`), et ceux qui passent
    par la règle de repli (trou de plus de `qc.campaign_gap_days`) ; sans cette clé, il n'y a
    pas de règle de repli et le dire."""
    from kit.inputs.qc import declared_surveys, empty_surveys, undeclared_surveys

    recordings = pd.read_sql_query("SELECT path, site FROM recordings", con)
    qc = cfg["qc"]
    n_declared = len({survey for survey, _ in declared_surveys(qc)})
    lines = [f"hors relevé : dates déclarées (qc.surveys) pour {n_declared} relevés"]
    empty = empty_surveys(recordings, qc)
    if empty:  # S77 : un relevé déclaré qui ne couvre rien ne contrôle rien
        lines.append(
            f"  ATTENTION : {len(empty)} relevés déclarés ne couvrent aucun enregistrement "
            "(survey = dossiers du chemin sous audio/, du premier au plus profond voulu ; site "
            "tel qu'en base) : " + " ; ".join(empty)
        )
    if qc.get("campaign_gap_days") is None:
        lines.append(
            "  pas de règle de repli (qc.campaign_gap_days vide) : sans dates déclarées, "
            "off_campaign n'écarte rien"
        )
        return lines
    fallback = undeclared_surveys(recordings, qc)
    if len(fallback):
        lines.append(
            f"  règle de repli (trou de plus de {qc['campaign_gap_days']} jours, qui devine la "
            f"pose) pour {len(fallback)} relevés sans dates :"
        )
        lines += [f"    {survey} ({n} enregistrements)" for survey, n in fallback.itertuples(
            index=False)]  # fmt: skip
    return lines


# --- Rapports partagés avec la CLI ------------------------------------------------------------


def ap_line(row: dict) -> str:
    """« AP 0,612 [lo ; hi] ; par fold 0,590 ; avant recalibration 0,480 » (n° 133, 135)."""
    text = f"AP {row['ap']:.3f}"
    if "ap_lo" in row:
        text += f" [{row['ap_lo']:.3f} ; {row['ap_hi']:.3f}]"
    if pd.notna(row.get("ap_fold_mean")):
        text += f" ; par fold {row['ap_fold_mean']:.3f}"
    if pd.notna(row.get("ap_raw")):
        text += f" ; avant recalibration {row['ap_raw']:.3f}"
    return text


NO_MEASURE = "SANS NOTE PAR ENREGISTREMENT"
NO_COMPARISON = "AUCUNE TÊTE COMPARÉE"
TOKENS_POINTLESS = "têtes à jetons sans objet"  # dit par `ensure_tokens`, montré par la page


def no_comparison_text(skipped: dict[str, str]) -> str:
    """Phrase `NO_COMPARISON` d'une étape des têtes finie sans rien comparer : pourquoi, et que
    faire. `skipped` : encodeur → « jetons » (que des têtes à jetons, et il n'en a pas) ou
    « stock » (pas encodé) ; vide, aucun encodeur n'est choisi."""
    why, todo = [], []
    without = [name for name, reason in skipped.items() if reason == "jetons"]
    empty = [name for name, reason in skipped.items() if reason == "stock"]
    if without:
        from kit.service import token_encoders

        why.append(
            "les têtes choisies ont toutes besoin de jetons (le détail que certains encodeurs "
            f"donnent à l'intérieur d'une fenêtre), et {', '.join(without)} n'en donne pas"
        )
        todo.append(
            "ajouter une tête sans jetons, par exemple logistic, ou choisir un encodeur qui en "
            f"donne ({', '.join(token_encoders())})"
        )
    if empty:
        why.append(f"rien n'est encodé avec {', '.join(empty)}")
        todo.append("lancer l'encodage")
    if not skipped:
        why.append("aucun encodeur n'est choisi (pipeline.encoders)")
        todo.append("en choisir un et lancer l'encodage")
    return (
        f"{NO_COMPARISON} : aucune comparaison n'a été faite, et il n'y a pas de nouvelle note. "
        f"Pourquoi : {' ; '.join(why)}. Que faire : {' ; '.join(todo)}, puis relancer la "
        "comparaison des têtes."
    )


def no_measure_text(table: pd.DataFrame, stock: str, target: str | None = None) -> str | None:
    """Phrase `NO_MEASURE` quand aucune tête du benchmark n'a d'AP par enregistrement (`nan`),
    None sinon : ce qui manque, pourquoi, et quoi faire. L'AP range les enregistrements
    avec la cible avant ceux sans elle : il en faut des deux, et un enregistrement ne compte
    comme « sans » qu'écouté en entier (`evaluate.to_recordings`). `target` : la cible jugée,
    nommée quand le détecteur en a plusieurs. L'AP par fenêtre du même tableau, si elle existe,
    est dite, avec sa limite."""
    part = table[table["level"] == "recording"]
    if part.empty or part["ap"].notna().any():
        return None
    row = part.iloc[0]
    n_pos, n_neg = int(row["n_pos"]), int(row["n_neg"])
    partial = row.get("n_neg_partial")
    partial = 0 if partial is None or pd.isna(partial) else int(partial)
    which = f", cible {target}" if target else ""
    head = (
        f"{NO_MEASURE} : {stock}{which} : aucune note (AP) n'a pu être calculée par "
        "enregistrement. "
    )
    end = " Puis relancer la comparaison des têtes. En attendant, une tête peut être entraînée"
    if table.loc[table["level"] == "window", "ap"].notna().any():
        end += (
            ", et le rapport donne son AP par fenêtre. Cette mesure ne porte que sur les passages "
            "écoutés : elle ne dit pas ce que la tête vaut sur des enregistrements entiers."
        )
    else:
        end += ", mais aucune AP ne dit ce qu'elle vaut."
    if n_pos and not n_neg:
        why = (
            f"Pourquoi : il faut des enregistrements avec la cible et d'autres sans elle, or "
            f"{n_pos} avec la cible sont comptés et aucun sans elle"
        )
        why += (
            f" ; {partial} où elle n'a pas été entendue n'ont été écoutés qu'en partie, et la "
            "cible peut être dans le reste. "
            if partial
            else ". "
        )
        todo = (
            "Que faire : écouter en entier des enregistrements sans la cible. Le poste coupe un "
            "fichier long en passages de 5 minutes : son mode « Extraits au hasard » propose les "
            "passages pas encore écoutés."
        )
        return head + why + todo + end
    return head + (
        f"Pourquoi : il faut des enregistrements avec la cible et d'autres sans elle ; le jeu en "
        f"compte {n_pos} avec et {n_neg} sans. Que faire : annoter ce qui manque."
    ) + end  # fmt: skip


def head_benchmark_report(
    con: sqlite3.Connection,
    cfg: dict[str, Any],
    encoder: str,
    methods: list[str] | None = None,
    filters: dict | None = None,
    target: str | None = None,
) -> tuple[dict[str, Any], Path, list[str]]:
    """Benchmark des têtes d'un stock (`head_benchmark.run_head_benchmark`) et ses rapports,
    pour `kit … heads` et l'étape `tetes` : `tetes_<stock>.csv`, `_comparaisons.csv` et `.md`
    sous `paths.reports` (noms d'avant le template ; `_<cible>` en plus s'il y a plusieurs
    cibles : une cible par rapport, S43). Rend (sortie du benchmark, rapport Markdown, lignes à
    afficher)."""
    from kit.evaluation.benchmark import RECALLS, report_columns, report_notes, to_markdown
    from kit.evaluation.evaluate import MIN_UNITS, holm_reach
    from kit.evaluation.head_benchmark import run_head_benchmark
    from kit.inputs.dataset import intra_point_note
    from kit.inputs.labels import target_part

    out = run_head_benchmark(con, cfg, encoder, methods, filters, target)
    table = out["table"]
    reports = config_path(cfg, "reports")
    reports.mkdir(parents=True, exist_ok=True)
    stem = f"tetes_{encoder}{target_part(out['target'], '_')}".replace(":", "_")
    about = f" (cible {out['target']})" if target_part(out["target"]) else ""
    table.to_csv(reports / f"{stem}.csv", index=False)
    out["comparisons"].to_csv(reports / f"{stem}_comparaisons.csv", index=False)
    shown = ["head", "level", "n_pos", "n_neg", "ap", "ap_lo", "ap_hi", "n_units"]
    shown += ["ap_fold_mean", "ap_raw", RECALLS]
    shown = report_columns(shown, table)
    text = [
        f"# Benchmark des têtes : {encoder}{about}",
        "",
        f"{out.get('n_mics', '?')} points (micros) dans le jeu : unité des plis et du tirage "
        "avec remise des intervalles.",
        "",
    ]
    intra = intra_point_note(con)  # B22 : un seul point, folds par enregistrement
    if intra:
        text[-2] = f"{out.get('n_mics', '?')} enregistrements : {intra}."
    text += [f"Attention : {note}.\n" for note in out.get("notes") or []]  # S97
    several = out["target"] if target_part(out["target"]) else None
    unmeasured = no_measure_text(table, encoder, several)
    if unmeasured:
        text += [unmeasured, ""]
    for level in ("window", "recording"):
        part = table[table["level"] == level]
        text += [f"## Niveau {level}", "", to_markdown(part[[c for c in shown if c in part]]), ""]
    text += ["## Contre la référence (enregistrements)", "", to_markdown(out["comparisons"]), ""]
    text += report_notes(table, out["comparisons"], cfg["benchmark"]["n_boot"])
    selection = out.get("selection") or {}
    if selection:  # R74, R80
        verdict = (
            f"Gagnante du tableau : {selection['winner']} (AP {selection['winner_ap']:.3f}). "
            f"AP moyenne par fold : {selection['fold_ap_winner']:.3f} pour elle, "
            f"{selection['fold_ap_selection']:.3f} pour la procédure « garder la meilleure » "
            "choisie sans voir le fold jugé. Un grand écart = une victoire due à la chance. "
            f"Choix par fold : {selection['chosen']}."
        )
        text += ["## Sélection honnête (R74, R80)", "", verdict, ""]
    by_positive = out.get("by_positive")
    if by_positive is not None and not by_positive.empty:  # solo, chœur (R43)
        pivot = by_positive.pivot_table(index="head", columns="positive_type", values="ap")
        text += ["## Par type de positif (fenêtres)", "", to_markdown(pivot.reset_index()), ""]
    if out["background"]:
        text += ["## Fond capté (différentiel − simple)", "", out["background"]["verdict"], ""]
    report = reports / f"{stem}.md"
    report.write_text("\n".join(text), encoding="utf-8")
    lines = [
        f"  {row['head']:<22} {ap_line(row)}"
        for row in table[table["level"] == "recording"].to_dict("records")
    ]
    if out["background"]:
        lines.append(f"fond capté : {out['background']['verdict']}")
    if selection:
        lines.append(
            f"sélection honnête : {selection['fold_ap_selection']:.3f} par fold contre "
            f"{selection['fold_ap_winner']:.3f} pour la gagnante {selection['winner']}"
        )
    if intra:
        lines.append(f"attention : {intra}")
    for note in out.get("notes") or []:  # S97 : R15 sans effet
        lines.append(f"attention : {note}")
    if int(out.get("n_mics") or 0) < MIN_UNITS:
        lines.append(
            f"{out.get('n_mics')} points seulement : intervalles non interprétables "
            f"(il en faut au moins {MIN_UNITS})"
        )
    reach = holm_reach(out["comparisons"], cfg["benchmark"]["n_boot"])
    # Comme `cli._warn_holm` : plusieurs niveaux corrigés à part, le booléen est vrai dès qu'un
    # seul est atteignable, le texte dit les autres.
    if reach and (not reach[1] or "aucune comparaison ne peut être significative" in reach[0]):
        lines.append(f"Attention : {reach[0]}")
    if unmeasured:
        lines.append(unmeasured)
    lines.append(f"rapport : {report}")
    return out, report, lines


def best_head(table: pd.DataFrame) -> dict[str, Any] | None:
    """Tête à la meilleure AP par enregistrement du benchmark (ligne du tableau), ou None.
    Limite : la gagnante d'un tableau doit une part de sa place à la chance (sélection
    honnête, R74, dans le rapport) ; elle n'est pas déployée d'office."""
    part = table[table["level"] == "recording"].dropna(subset=["ap"])
    if part.empty:
        return None
    return part.loc[part["ap"].idxmax()].to_dict()


def points_filename(
    encoder: str,
    version: str,
    target: str = "",
    method: str = "logistic",
    several: bool = False,
    fusion: bool = False,
) -> str:
    """`points_<enc>_<v>[_<cible>].csv` (logistique : nom d'avant le template),
    `points_<enc>_<méthode>_<v>[_<cible>].csv` ou, décidés par la fusion,
    `points_<enc>_fusion_<v>[_<cible>].csv` : deux têtes d'une même version, ou une tête et sa
    fusion (S109 de l'audit de portabilité), ne s'écrasent pas. La cible n'est dans le nom que
    si le détecteur en a plusieurs."""
    which = f"_{target}" if several and target else ""
    kind = "_fusion" if fusion else "" if method == "logistic" else f"_{method}"
    return f"points_{encoder}{kind}_{version}{which}.csv"


# --- Étapes ------------------------------------------------------------------------------------


def _labels_owner(cfg: dict[str, Any]) -> Path | None:
    """Dossier d'annotations du détecteur de `cfg` pour ses annotateurs et ses étiquettes ;
    None pour le détecteur du processus (fichiers du poste, `etiquettes.LABELS_FILE`)."""
    owner = (cfg.get("detecteur") or {}).get("dossier")
    own = detecteurs.annotations_dir(owner)
    return None if own == detecteurs.annotations_dir() else own


def received_answers(received: Path) -> list[Path]:
    """Réponses du poste déposées dans `annotations_recues/`, que l'étape importe et que le plan
    compte : fichiers « …reponses.json », et exports en CSV posés à la racine (`kit_exports`,
    S73). Dossier absent : aucune."""
    from kit.inputs.externes import kit_exports

    if not received.is_dir():
        return []
    return sorted(received.glob("*reponses.json")) + kit_exports(received)


def _import_received_answers(chain: Chain, result: StepResult, con, cfg, received: Path) -> None:
    """Fichiers de réponses du poste (« …_reponses.json », le format qui passe d'une
    personne à l'autre) déposés dans `annotations_recues/` : importés comme par `blanci
    import-labels` (ajout seul, sans doublon), annotateurs et étiquettes ajoutées inscrits dans
    le projet d'annotation du détecteur. Sans eux, rien n'est dit."""
    from kit.annotation.workbench import register_imported
    from kit.service import import_answers, import_warnings, imported_label_codes

    answers = received_answers(received)
    if not answers:
        return
    try:
        report = import_answers(con, received)
    except (OSError, ValueError, KeyError) as error:
        chain.fail(result, f"réponses du poste dans {received} : {error}")
        return
    chain.say(
        result,
        f"réponses du poste ({len(answers)} fichiers) : {report['spans']} extraits "
        f"({report['intervals']} fenêtres) importés, {report['already']} déjà en base, "
        f"{report['unknown']} sur des enregistrements absents de la base ; annotateurs : "
        + (", ".join(report["annotators"]) or "aucun"),
    )
    for line in import_warnings(report):
        chain.say(result, f"  {line}")
    own = _labels_owner(cfg)
    for line in register_imported(report["annotators"], imported_label_codes(received), own):
        chain.say(result, f"  {line}")


def redo_marker(cfg: dict[str, Any]) -> Path:
    """Fichier présent tant qu'un inventaire refait n'a pas relu tous les enregistrements de la
    base : arrêté en route (`ingest` range par paquets), ou fini sans avoir pu lire des fichiers
    absents ou illisibles. Une partie des enregistrements a alors la nouvelle heure et le reste
    l'ancienne, sans que rien d'autre ne le dise. Lu par `redo_state`."""
    return config_path(cfg, "reports") / "inventaire_a_finir.json"


def redo_state(marker: Path) -> dict[str, Any] | None:
    """Ce que dit `redo_marker` : None, rien à finir ; vide, inventaire refait en cours ou arrêté
    en route (fichier illisible compris : écriture coupée) ; sinon `unread`, les chemins pas
    relus et leur signature d'alors (`_file_signature`), `blocked`, les fichiers et dossiers qui
    ont empêché de les lire, et `recorder`, les réglages d'horloge de ce passage ; `stopped`, le
    dossier dont `kit … ingest --force` n'a pas fini la relecture (`_reingest`, `scope`), « . »
    pour tous."""
    if not marker.is_file():
        return None
    try:
        state = json.loads(marker.read_text(encoding="utf-8"))
        return state if state["unread"] and "recorder" in state else {}
    except (OSError, ValueError, KeyError, TypeError):
        return {}


def redo_notice(cfg: dict[str, Any]) -> str | None:
    """Ce qui reste à finir d'un inventaire refait, et quoi faire ; None s'il n'y a rien."""
    state = redo_state(redo_marker(cfg))
    if state is None:
        return None
    text = unread_text(list(state["unread"])) if state else REDO_PENDING
    if state and state.get("stopped"):
        whole = state["stopped"] == "."
        text = REDO_PENDING if whole else redo_stopped_text(state["stopped"])
    if pipeline_settings(cfg)["ingest"] == "off":  # rien n'y est inventorié en un clic
        text += (" Ce projet s'inventorie à la main (pipeline.ingest: off) : c'est `kit "
                 "<détecteur> ingest --dataset <jeu> --force` qu'il faut relancer, avec les mêmes "
                 "options que la première fois, jeu par jeu.")  # fmt: skip
    return text


def redo_stopped_text(folder: str) -> str:
    """Un `kit … ingest --force` d'un seul dossier de sons ne s'est pas terminé, et la suite."""
    return (
        f"la relecture du dossier {folder} (`ingest --force`) n'est pas allée au bout : une partie "
        "de ses enregistrements a été relue avec les réglages d'aujourd'hui, le reste garde "
        "l'ancienne heure. Relancer l'inventaire : il relira tous les fichiers, depuis le début."
    )


def relinked(cfg: dict[str, Any], paths: Collection[str]) -> None:
    """Oublie dans `redo_marker` les anciens chemins `paths` : leurs enregistrements ont été
    rattachés à un fichier présent (`ingest.apply_relink`), dont ils ont pris l'heure."""
    marker = redo_marker(cfg)
    state = redo_state(marker)
    if not state:  # rien à finir, ou inventaire refait arrêté en route : à relire de toute façon
        return
    state["unread"] = {p: sig for p, sig in state["unread"].items() if p not in paths}
    _write_redo(marker, state)


def _write_redo(marker: Path, state: dict[str, Any]) -> None:
    """Range l'état d'un inventaire refait ; l'ôte s'il ne reste rien à relire."""
    if state["unread"]:
        marker.parent.mkdir(parents=True, exist_ok=True)
        marker.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")
    else:
        marker.unlink(missing_ok=True)


def _n_recordings(n: int) -> str:
    return f"{n} enregistrement{'s' * (n > 1)}"


def unread_text(paths: list[str]) -> str:
    """Les enregistrements qu'un inventaire refait n'a pas relus (trois exemples), et la suite."""
    shown = ", ".join(paths[:3]) + (" …" if len(paths) > 3 else "")
    return (
        f"l'inventaire refait n'a pas pu relire {_n_recordings(len(paths))} (fichier absent, "
        f"illisible ou écarté : {shown}). Leur heure et leur durée peuvent être encore les "
        "anciennes, alors que les autres ont les nouvelles. Remettre ces fichiers à leur place, "
        "les réparer, ou fermer le programme qui les tient ouverts, puis relancer l'inventaire : "
        "il relira alors tous les fichiers. Si ce message revient alors que les fichiers sont "
        "bons, le bouton « Refaire l'inventaire » de l'application relit tout dans tous les cas."
    )


UNREAD = "PAS RELUS"  # début de la ligne d'un inventaire refait incomplet (`unread_text`)
UNREADABLE = "PAS LUS"  # début de la ligne des fichiers en erreur d'un jeu


def _file_signature(path: Path) -> list[int] | None:
    """Taille et date de modification d'un fichier, None s'il est absent ou inaccessible."""
    try:
        stat = path.stat()
    except OSError:
        return None
    return [stat.st_size, stat.st_mtime_ns]


def _file_of(raw: Path, path: str, cfg: dict[str, Any]) -> Path:
    """Fichier d'un enregistrement (ou dossier) sous `raw`, dossiers d'`audio.renamed` compris."""
    from kit.core.locate import variants

    names = variants(path, (cfg.get("audio") or {}).get("renamed"))
    return next((raw / n for n in names if (raw / n).exists()), raw / path)


def _reads_now(raw: Path, path: str, cfg: dict[str, Any]) -> bool:
    """L'inventaire lirait-il aujourd'hui ce fichier (ou ouvrirait-il ce dossier) ? Même lecture
    que la sienne (`ingest.describe_recording`, fichier entier) : ce qu'il refuserait encore ne
    fait pas relire le corpus pour rien."""
    from kit.inputs.ingest import describe_recording, folder_name_problem

    where = _file_of(raw, path, cfg)
    try:
        if where.is_dir():
            with os.scandir(where) as entries:
                next(entries, None)
            return True
        row = describe_recording(
            where, raw, where.relative_to(raw).parts[0], cfg, run_qc=False, hash_file=True,
            fill_missing=True,
        )  # fmt: skip
    except Exception:  # noqa: BLE001  (toute erreur de lecture : l'inventaire la dirait aussi)
        return False
    return not folder_name_problem(str(row["site"] or ""))


def _came_back(raw: Path, state: dict[str, Any], cfg: dict[str, Any]) -> bool:
    """Un des fichiers pas relus est-il revenu, a-t-il changé, ou se lit-il de nouveau sans avoir
    changé (`blocked` : il était tenu par un autre programme, ou son accès refusé) ? Un fichier
    resté illisible ne fait pas relire tout le corpus à chaque inventaire."""
    return any(
        (now := _file_signature(_file_of(raw, path, cfg))) is not None and now != before
        for path, before in state["unread"].items()
    ) or any(_reads_now(raw, path, cfg) for path in state.get("blocked") or [])


def _blocking(reports: list, unread: list[str], cfg: dict[str, Any]) -> list[str]:
    """Parmi les erreurs de l'inventaire, celles qui ont empêché de relire un enregistrement de
    `unread` : le fichier lui-même, ou un dossier qui le contient (`ingest` donne le chemin d'un
    dossier depuis son jeu, celui d'un fichier depuis la racine). Un enregistrement d'un dossier
    d'`audio.renamed` est cherché sous ses deux noms."""
    from kit.core.locate import variants

    errors = {path for report in reports for path, _ in report.errors}
    errors |= {
        (Path(report.dataset) / path).as_posix() for report in reports for path, _ in report.errors
    }
    found = set()
    renamed = (cfg.get("audio") or {}).get("renamed")
    for path in (name for p in unread for name in variants(p, renamed)):
        found |= errors & {path, *(p.as_posix() for p in Path(path).parents)}
    return sorted(found)


def _in_folder(path: str, scope: str | None, cfg: dict[str, Any]) -> bool:
    """L'enregistrement est-il dans le dossier `scope` (relatif à `paths.raw` ; None ou « . » :
    tous), sous son nom ou celui d'`audio.renamed` ?"""
    from kit.core.heures import nfc_name
    from kit.core.locate import variants

    folder = "" if scope in (None, ".") else nfc_name(scope.strip("/")) + "/"
    names = variants(path, (cfg.get("audio") or {}).get("renamed"))
    return any(nfc_name(name).startswith(folder) for name in names)


def _reingest(
    con,
    cfg: dict[str, Any],
    before: dict[str, Any] | None,
    read_files: Callable[[], list] | None = None,
    scope: str | None = None,
) -> tuple[list, list[str]]:
    """Relit tous les fichiers (`ingest_tree(force=True)`) ; rend ses rapports et les chemins des
    enregistrements de la base qui n'ont pas été relus. `redo_marker` est posé avant la première
    écriture (vide), puis ôté si tout est relu, sinon rempli de ce qui reste. `before` : l'état
    d'avant (`redo_state`) ; aux mêmes réglages d'horloge, un enregistrement qui n'y figurait pas
    était déjà à jour, et ne compte pas (double laissé par un dossier renommé puis rétabli).

    `read_files` et `scope` : `kit … ingest --force`, qui ne relit qu'un dossier (`scope`, relatif
    à `paths.raw`). Le repère ne parle alors que de ce dossier, et garde ce qui restait à relire
    ailleurs : après un inventaire refait arrêté en route, tous les autres enregistrements ; aux
    mêmes réglages d'horloge, ceux déjà notés ; à d'autres, tous. Arrêtée en route, elle laisse
    tout son dossier « à relire » (`stopped`).

    Relu : la ligne de la base a été réécrite. Un déclencheur temporaire (propre à cette
    connexion, rien dans le fichier de la base) le note, car le rapport d'`ingest` ne nomme pas
    tout ce qu'il saute ; seul l'inventaire réécrit la colonne `path`. Une erreur avant la première
    ligne relue (dossier mal écrit) rétablit le repère d'avant."""
    from kit.inputs.ingest import ingest_tree

    marker, raw = redo_marker(cfg), config_path(cfg, "raw")
    recorder = json.loads(json.dumps(cfg["recorder"], default=str))
    known = con.execute("SELECT recording_id, path FROM recordings ORDER BY path").fetchall()
    asked = {path for _, path in known if _in_folder(path, scope, cfg)}
    # Tous les autres sont-ils à l'ancienne heure ? Ce que dit l'état d'avant.
    stale = before is not None and (not before or before["recorder"] != recorder)
    noted = set(before["unread"]) if before else set()
    pending = {path for _, path in known} if stale else asked | noted
    previous = marker.read_text(encoding="utf-8", errors="replace") if marker.is_file() else None
    marker.parent.mkdir(parents=True, exist_ok=True)
    if scope is None or before == {}:
        marker.write_text("{}\n", encoding="utf-8")
    else:
        _write_redo(marker, {"recorder": recorder, "unread": dict.fromkeys(sorted(pending)),
                             "blocked": [], "stopped": "." if stale else scope})  # fmt: skip
    con.execute("CREATE TEMP TABLE reread (recording_id TEXT)")
    con.execute(
        "CREATE TEMP TRIGGER note_reread AFTER UPDATE OF path ON main.recordings "
        "BEGIN INSERT INTO reread VALUES (NEW.recording_id); END"
    )
    read: set[str] = set()
    ended = False
    try:
        if read_files is None:
            reports = ingest_tree(con, cfg, run_qc=False, hash_file=True, force=True)
        else:
            reports = read_files()
        ended = True
    finally:
        read = {row[0] for row in con.execute("SELECT recording_id FROM reread")}
        con.execute("DROP TRIGGER note_reread")
        con.execute("DROP TABLE reread")
        if not ended and not read:
            if previous is None:
                marker.unlink(missing_ok=True)
            else:
                marker.write_text(previous, encoding="utf-8")
    unread = [path for rid, path in known if rid not in read and path in pending]
    if scope is None and before and before["recorder"] == recorder:
        unread = [path for path in unread if path in before["unread"]]
    # Hors du dossier relu : signature d'avant, ou vide (« à relire dès que possible »).
    signed = {} if stale or before is None else before["unread"]
    state = {"recorder": recorder, "blocked": _blocking(reports, unread, cfg),
             "unread": {p: _file_signature(_file_of(raw, p, cfg)) if p in asked else signed.get(p)
                        for p in unread}}  # fmt: skip
    if asked.issuperset(unread):
        stopped = None
    else:
        stopped = "." if stale else before.get("stopped")
        state["blocked"] += [] if stale else before.get("blocked") or []
    if stopped:
        state["stopped"] = stopped
    _write_redo(marker, state)
    return reports, unread


def ingest_again(con, cfg: dict[str, Any], scope: str, force: bool) -> str | None:
    """`kit … ingest` d'un dossier doit-il tout relire, et pourquoi ? None : non. Demandé
    (`force`), ou une relecture de ces enregistrements restait à finir (arrêtée en route, ou
    fichiers revenus) : comme l'inventaire en un clic, l'inventaire ordinaire la reprend."""
    if force:
        return "demandé"
    state = redo_state(redo_marker(cfg))
    if state is None:
        return None
    if not state:
        return "une relecture s'était arrêtée en route"
    here = {p: s for p, s in state["unread"].items() if _in_folder(p, scope, cfg)}
    if here and state.get("stopped"):
        return "une relecture s'était arrêtée en route"
    raw = config_path(cfg, "raw")
    blocked = [p for p in state.get("blocked") or [] if _in_folder(f"{p}/", scope, cfg)]
    back = _came_back(raw, {"unread": here, "blocked": blocked}, cfg)
    return "des fichiers pas relus sont revenus" if back else None


REDO_PENDING = (
    "l'inventaire refait n'est pas allé au bout : une partie des enregistrements a été relue avec "
    "les nouveaux réglages, le reste garde l'ancienne heure. Relancer l'inventaire : il relira "
    "tous les fichiers, depuis le début."
)


def step_inventaire(chain: Chain) -> StepResult:
    """Inventaire, import des annotations reçues, contrôle audio, drapeaux, rapport.

    `pipeline.ingest: auto` : `ingest.ingest_tree` (chaque sous-dossier de `paths.raw` est un
    jeu), CSV d'erreurs, de doublons et de conflits par jeu sous `paths.reports`
    (`ingest_<type>_<jeu>.csv`, comme `kit … ingest`) ; `off` (Blanci) : rien n'est
    inventorié, et c'est dit. Puis `externes.import_external` si `annotations_recues/` contient
    des tables, et les fichiers de réponses du poste qui y sont (`_import_received_answers`) ;
    puis le contrôle audio comme `kit … qc` (enregistrements pas encore contrôlés,
    exclusions `qc.excluding_flags` sans `muffled`, qui se rejuge) ; puis les drapeaux comme
    `kit … flag` ; puis `inventaire.inventory_report`, écrit dans `<reports>/inventaire.md`.
    Un inventaire refait (`Chain.reingest`) arrêté en route est repris en entier au passage
    suivant, même ordinaire (`redo_marker`) : un fichier « déjà inventorié » peut y avoir encore
    l'ancienne heure. De même quand un fichier qu'il n'avait pas pu relire est revenu, réparé ou
    de nouveau accessible (`_came_back`) ; tant qu'il manque, c'est dit à chaque inventaire.
    Base absente : créée, sauf si `paths.db` est hors du dossier du détecteur dans un dossier
    absent (disque débranché : `_unplugged`)."""

    from kit.annotation.workbench import duplicate_label_notes, register_base_labels
    from kit.inputs.externes import (
        format_import_report,
        import_external,
        received_dir,
        received_tables,
    )
    from kit.inputs.ingest import (
        apply_clock_corrections,
        ingest_notes,
        ingest_tree,
        metadata_offsets,
    )
    from kit.inputs.qc import (
        AUDIO_FLAGS,
        apply_annotation_flags,
        apply_audio_flags,
        apply_metadata_flags,
        check_recordings,
    )

    cfg = chain.cfg
    settings = pipeline_settings(cfg)
    result = chain.start("inventaire")
    received = received_dir(cfg)
    try:
        checks = sorted(effective_checks(cfg))
        exclude = list(excluding_flags(cfg))
    except ValueError as error:
        chain.fail(result, str(error))
        return result
    correspondances = (cfg.get("annotations") or {}).get("correspondances") or {}
    result.settings = {
        "pipeline.ingest": settings["ingest"],
        "paths.raw": config_path(cfg, "raw"),
        "qc.checks (calculés)": ", ".join(checks) or "aucun",
        "qc.exclude": ", ".join(exclude) or "aucun",
        "annotations.correspondances": f"{len(correspondances)} étiquettes",
    }
    con = open_database(cfg, create=True)
    if con is None:
        chain.fail(result, _missing_database(cfg))
        return result
    raw = config_path(cfg, "raw")
    reports = config_path(cfg, "reports")
    state = redo_state(redo_marker(cfg))
    back = bool(state) and _came_back(raw, state, cfg)
    stopped = state == {} or bool(state and state.get("stopped"))
    again = chain.reingest or stopped or back
    if again and settings["ingest"] != "off":
        result.settings["fichiers déjà inventoriés"] = "relus (inventaire refait)"
    if settings["ingest"] == "off" and chain.reingest:
        chain.fail(result, "inventaire non refait : ce projet s'inventorie à la main "
                           "(pipeline.ingest: off) ; kit <détecteur> ingest --force")  # fmt: skip
    elif settings["ingest"] == "off":
        chain.say(
            result,
            "inventaire : rien n'est inventorié (pipeline.ingest: off ; à la main, relevé par "
            "relevé : kit <détecteur> ingest, documentation/commandes.md)",
        )
        if notice := redo_notice(cfg):
            result.unread = len(state["unread"]) if state else 0
            chain.say(result, f"{UNREAD} : {notice}")
    elif not raw.is_dir():
        chain.fail(result, f"dossier audio introuvable : {raw} (paths.raw) ; y déposer "
                           "audio/<jeu>/<site>/<micro>/*.wav")  # fmt: skip
    else:
        read = "relus ou ajoutés" if again else "ajoutés"
        if again and not chain.reingest:
            why = "il s'était arrêté en route" if stopped else "des fichiers pas relus sont revenus"
            chain.say(result, f"un inventaire refait restait à finir ({why}) : tous les fichiers "
                              "du dossier des sons sont relus")  # fmt: skip
        if again:
            inventoried, unread = _reingest(con, cfg, state)
        else:
            inventoried = ingest_tree(con, cfg, run_qc=False, hash_file=True)
            unread = list(state["unread"]) if state else []
        result.unread = len(unread)
        for report in inventoried:
            chain.say(
                result,
                f"jeu {report.dataset} : {report.added} {read}, {report.skipped} déjà "
                f"inventoriés, {report.relocated} déplacés, {len(report.duplicates)} doublons "
                f"écartés, {len(report.conflicts)} conflits de noms, {len(report.errors)} erreurs",
            )
            for line in ingest_notes(report, cfg):  # S75, S76
                chain.say(result, f"  {line}")
            if report.errors:
                path, reason = report.errors[0]
                chain.say(result, f"  {UNREADABLE} : {len(report.errors)} en erreur, par exemple "
                                  f"{path} ({reason})")  # fmt: skip
            stem = report.dataset.strip("()") or "racine"
            for kind, header, rows in (
                ("errors", ("path", "error"), report.errors),
                ("duplicates", ("ecarte", "conserve"), report.duplicates),
                ("conflicts", ("ecarte", "conserve", "raison"), report.conflicts),
            ):
                if rows:
                    out = reports / f"ingest_{kind}_{stem}.csv"
                    out.parent.mkdir(parents=True, exist_ok=True)
                    pd.DataFrame(rows, columns=list(header)).to_csv(out, index=False)
                    chain.say(result, f"  détail : {out}")
        if unread:
            chain.say(result, f"{UNREAD} : {unread_text(unread)}")
    n = con.execute("SELECT COUNT(*) FROM recordings").fetchone()[0]
    if not n:
        con.close()
        chain.fail(result, "aucun enregistrement dans la base : déposer l'audio dans "
                           "audio/<jeu>/<site>/<micro>/ puis relancer 1_inventaire_qc")  # fmt: skip
        return result
    tables = received_tables(received) if received.is_dir() else []
    if tables:
        try:
            report = import_external(con, cfg)
        except (OSError, ValueError) as error:
            chain.fail(result, f"import de {received} : {error}")
        else:
            chain.say(result, f"annotations reçues ({len(tables)} tables) :")
            for line in format_import_report(report).splitlines():
                chain.say(result, f"  {line}")
            for line in register_base_labels(con, _labels_owner(cfg)):  # F55
                chain.say(result, f"  {line}")
            if report["erreurs"]:
                chain.fail(result, f"{len(report['erreurs'])} tables reçues en erreur")
    else:
        chain.say(result, f"annotations reçues : aucune table dans {received}")
    _import_received_answers(chain, result, con, cfg, received)
    if raw.is_dir():
        from kit.embedding.embed import select_recordings

        recordings = select_recordings(
            con, exclude_flags=tuple(f for f in excluding_flags(cfg) if f != "muffled")
        )
        qc = check_recordings(con, recordings, raw, cfg["qc"], renamed=cfg["audio"].get("renamed"))
        chain.say(
            result,
            f"contrôle audio : {qc['checked']} contrôlés, dont {qc['excluded']} écartés ; "
            f"{qc['skipped']} déjà faits, {qc['errors']} illisibles",
        )
    else:
        chain.fail(result, f"contrôle audio impossible : {raw} inaccessible (paths.raw) ; "
                           "disque branché ?")  # fmt: skip
    corrected = apply_clock_corrections(con, cfg["recorder"])
    chain.say(result, f"horloges corrigées (recorder.clock_corrections) : {corrected}")
    flagged = apply_metadata_flags(con, cfg["qc"], **metadata_offsets(cfg["recorder"]))
    chain.say(result, flags_text(flagged, cfg))
    for line in survey_rule_lines(con, cfg):
        chain.say(result, line)
    audio = apply_audio_flags(con, cfg["qc"])
    chain.say(result, "drapeaux audio : " + ", ".join(f"{k} {audio[k]}" for k in AUDIO_FLAGS))
    chain.say(result, annotated_text(apply_annotation_flags(con), cfg))
    for warning in duplicate_label_notes(con):  # S100
        chain.say(result, f"attention : {warning}")
    line = undated_text(con)
    if line:
        chain.say(result, line)
    for warning in duration_warnings(con):  # S87 : la durée seule sépare les classes d'un jeu
        chain.say(result, f"attention : {warning}")
    con.close()
    path = write_inventory_report(cfg)
    chain.say(result, f"rapport d'inventaire : {path}")
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if line and not line.startswith(("|", "#", "Base :")):
            chain.echo(f"  {line}")
    return result


def undated_text(con) -> str:
    """Enregistrements sans heure de début, jeu par jeu (clic 1) ; vide s'il n'y en a pas. Ni
    GUANO, ni commentaire d'AudioMoth, ni nom reconnu (`ingest.parse_recording_name`,
    `recorder.filename_patterns`) : heures de pic, activité, `off_campaign` et `clock_off` ne
    les voient pas."""
    rows = con.execute(
        "SELECT dataset, COUNT(*) FROM recordings WHERE start_utc IS NULL OR start_utc = '' "
        "GROUP BY dataset ORDER BY dataset"
    ).fetchall()
    if not rows:
        return ""
    return (
        "sans heure de début : " + ", ".join(f"jeu {d} {n}" for d, n in rows)
        + " (ni en-tête daté, ni nom reconnu : recorder.filename_patterns lit d'autres noms ; "
        "heures de pic, activité, off_campaign et clock_off ne les jugent pas)"
    )


# Écart au-delà duquel l'AP de la durée d'un jeu, comparée à sa part de positifs, est dite
# (S87 de l'audit de portabilité) ; jeux de moins de `DURATION_MIN_RECORDINGS` écoutés : non jugés.
DURATION_AP_MARGIN = 0.2
DURATION_MIN_RECORDINGS = 10


def duration_warnings(con: sqlite3.Connection) -> list[str]:
    """Jeux où la durée des enregistrements écoutés suffit à dire s'ils ont une cible (S87 :
    Gunshot, jeu vietnam, bruits tous de 3,00 s et tirs de 3,36 à 6,85 s, AP 1,000) : AP de la
    durée (dans le sens qui la sert le mieux) au-delà de la part de positifs du jeu + 0,2. Une
    tête pourrait apprendre la durée, que l'encodeur voit (fenêtre complétée de zéros, nombre de
    fenêtres), au lieu de la cible. Enregistrements écoutés : `workbench.annotated_recordings` ;
    jeux d'au moins 10 écoutés, avec des deux classes. Rien n'est retiré."""
    from sklearn.metrics import average_precision_score

    from kit.annotation.workbench import annotated_recordings

    heard, positive = annotated_recordings(con)
    if not heard or not positive:
        return []
    rec = pd.read_sql_query("SELECT recording_id, dataset, duration_s FROM recordings", con)
    rec = rec[rec["recording_id"].isin(heard)].dropna(subset=["duration_s"])
    out = []
    for dataset, group in rec.groupby("dataset"):
        y = group["recording_id"].isin(positive).to_numpy()
        if len(group) < DURATION_MIN_RECORDINGS or y.all() or not y.any():
            continue
        d = group["duration_s"].to_numpy(dtype=float)
        ap = max(average_precision_score(y, d), average_precision_score(y, -d))
        share = float(y.mean())
        if ap > share + DURATION_AP_MARGIN:
            out.append(
                f"jeu {dataset} : la durée des enregistrements écoutés sépare les classes (AP "
                f"de la durée {ap:.3f} pour {share:.3f} de positifs, {len(group)} écoutés) ; "
                "une tête peut apprendre la durée au lieu de la cible : clips à durée fixe, ou "
                "comparer par jeu"
            )
    return out


def write_inventory_report(cfg: dict[str, Any]) -> Path:
    """`inventaire.inventory_report` écrit dans `<reports>/inventaire.md` (base en lecture
    seule) ; pour `kit … inventaire` et l'étape `inventaire`."""
    from kit.exploration.inventaire import inventory_report

    text = inventory_report(cfg)
    path = config_path(cfg, "reports") / "inventaire.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def step_encodage(chain: Chain) -> StepResult:
    """Encodage par chaque encodeur de `pipeline.encoders`, chacun dans son sous-processus
    (`encode_with_retries`) ; un encodeur qui échoue n'arrête pas les autres. La machine est
    tenue éveillée par `run_pipeline`, pour toute la chaîne. `pipeline.encode: annotated` :
    les seuls enregistrements du benchmark (`--subset benchmark`) ; rien d'annoté : message,
    échec, aucun sous-processus. Un encodeur à jour (rien à encoder) est sauté."""
    cfg = chain.cfg
    settings = pipeline_settings(cfg)
    subset = settings["encode"] == "annotated"
    result = chain.start("encodage")
    result.settings = {
        "pipeline.encoders": ", ".join(settings["encoders"]) or "aucun",
        "pipeline.encode": settings["encode"],
        "pipeline.retries": settings["retries"],
    }
    if not settings["encoders"]:
        chain.say(result, "aucun encodeur dans pipeline.encoders : rien à encoder")
        return result
    con = open_database(cfg)
    if con is None:
        chain.fail(result, _missing_database(cfg))
        return result
    if subset and _subset(con, cfg).empty:
        con.close()
        chain.fail(result, NOTHING_ANNOTATED)
        return result
    chain.say(result, listened_text(con))
    for warning in track_warnings(con, cfg):  # S65, S70 : pistes écoutées
        chain.say(result, f"attention : {warning}")
    plans = {name: encoding_plan(con, cfg, name, subset) for name in settings["encoders"]}
    # S86 : bandes des cibles contre la f_e de chaque encodeur, dans le bilan de l'étape (pas
    # seulement dans la sortie de `embed`), même quand le stock est à jour ; une fois chacune.
    warnings = [w for plan in plans.values() for w in band_warnings(con, cfg, plan.get("rate"))]
    for warning in dict.fromkeys(warnings):
        chain.say(result, f"attention : {warning}")
    con.close()
    if any(plan["todo"] for plan in plans.values()):
        chain.say(result, weights_dir_text(cfg))  # F3
    for name, plan in plans.items():
        chain.say(result, plan_text(plan, subset))
        if plan.get("stale"):  # S59 : « stock à jour » serait faux, `embed` refuserait
            chain.fail(result, stale_text(name, plan["stock"], plan["stale"]))
            chain.failed_encoders.add(name)
            continue
        if plan["todo"]:
            chain.say(result, f"  {weights_text(cfg, name)}")
        if not plan["todo"]:
            chain.say(result, f"{name} : rien à encoder (stock à jour)")
            continue
        if not encode_with_retries(chain, result, name, subset):
            chain.failed_encoders.add(name)
    return result


def _has_trained_head(con: sqlite3.Connection, stock: str, method: str) -> bool:
    """Une tête `method` est-elle enregistrée pour ce stock (`service.head_id`) ?"""
    from kit.service import DEFAULT_HEAD

    prefix = f"{stock}:head{'' if method == DEFAULT_HEAD else '-' + method}:"
    rows = con.execute(
        "SELECT model_id FROM models WHERE kind = 'head' AND name = ?", (stock,)
    ).fetchall()
    return any(str(model_id).startswith(prefix) for (model_id,) in rows)


def _announce_costs(chain: Chain, result: StepResult, methods: list[str]) -> None:
    """Coût annoncé des têtes à entraîner (`registre.describe_methods`), mlp et
    gradient_boosting en tête : leur apprentissage se compte en heures. L'annonce ne bloque
    jamais l'apprentissage : si elle échoue, « coût non annoncé » et l'entraînement suit."""
    from kit.heads.registre import describe_methods

    try:
        rows = {r["name"]: r for r in describe_methods(chain.cfg["head"]["n_splits"])}
    except (ValueError, TypeError, KeyError) as error:
        chain.say(result, f"  coût non annoncé ({type(error).__name__} : {error})")
        return
    for method in methods:
        cost = (rows.get(method) or {}).get("cost")
        if cost:
            mark = "CHER : " if method in COSTLY_HEADS else ""
            chain.say(result, f"  coût annoncé, {mark}{method} : {cost}")


def train_heads(
    chain: Chain, result: StepResult, con: sqlite3.Connection, stock: str, methods: list[str]
) -> bool:
    """`service.train_and_register(methods=…)` sur le stock : une version, une tête par
    méthode et par cible. Erreur attendue (cible sans positif, trop peu de micros) : message
    clair (`explain`), pas de trace."""
    from kit.service import train_and_register

    _announce_costs(chain, result, methods)
    try:
        trained = train_and_register(con, stock, chain.cfg, methods=methods)
    except ValueError as error:
        chain.fail(result, f"{stock} : entraînement impossible : {explain(error)}")
        return False
    for line in trained.summary().splitlines():
        chain.say(result, f"  {line}")
    return True


def _heads_count(n: int) -> str:
    return f"{n} tête{'s' if n > 1 else ''}"


def _decision_readable(chain: Chain, result: StepResult) -> bool:
    """La section `decision` se lit-elle (`seuil.unit_rule`) ? Sinon, l'échec est dit avant tout
    calcul, au lieu d'une erreur brute après des heures d'encodage ou de comparaison."""
    from kit.evaluation.seuil import unit_rule

    try:
        unit_rule(chain.cfg)
    except ValueError as error:
        chain.fail(result, f"seuil de décision mal réglé : {error}")
        return False
    return True


def step_tetes(chain: Chain) -> StepResult:
    """Benchmark des têtes COMPARÉES (`pipeline.heads`, groupes `classiques` et `toutes`
    développés par `head_benchmark.expand_methods`) sur le stock de chaque encodeur de
    `pipeline.encoders` (rapports de `kit … heads`, `head_benchmark_report`), avec la
    meilleure tête et la façon de la déployer ; puis entraînement des têtes déployables de
    `pipeline.score_heads` (têtes ENTRAÎNÉES et qui scorent) pour chaque encodeur de
    `pipeline.score_encoders`. Stock absent ou vide : sauté, et dit. Plusieurs cibles : un
    benchmark par cible et par stock (S43 de l'audit de portabilité). Rien de comparé, sans
    échec : dit en dernière ligne (`no_comparison_text`)."""
    from kit.evaluation.head_benchmark import expand_methods
    from kit.inputs.frozen import guard_message
    from kit.inputs.labels import TARGET_CODES

    cfg = chain.cfg
    settings = pipeline_settings(cfg)
    result = chain.start("tetes")
    if not _decision_readable(chain, result):
        return result
    methods = expand_methods(settings["heads"]) if settings["heads"] else None
    to_deploy, refused = deployable_heads(settings["score_heads"])
    result.settings = {
        "pipeline.heads (comparées)": ", ".join(settings["heads"])
        + (
            f" ({_heads_count(len(methods))})"
            if methods
            else " (liste par défaut de kit <détecteur> heads)"
        ),
        "pipeline.score_heads (entraînées)": ", ".join(settings["score_heads"]) or "aucune",
        "pipeline.score_encoders": ", ".join(settings["score_encoders"]) or "aucun",
        "benchmark.n_boot": cfg["benchmark"]["n_boot"],
        "head.n_splits": cfg["head"]["n_splits"],
        # Seuil de décision des têtes entraînées (n° 229) : `service.decision_settings`.
        **{
            f"decision.{key}": (cfg.get("decision") or {}).get(key)
            for key in (
                *("min_precision", "prevalence", "min_likelihood_ratio", "min_positives"),
                *("unit", "extract_s", "max_false_positives", "min_recall"),
            )
        },
    }
    con = open_database(cfg)
    if con is None:
        chain.fail(result, _missing_database(cfg))
        return result
    if guard := guard_message(cfg):  # points d'écoute de test écartés : au journal aussi
        chain.say(result, guard)
    # S43 : une cible à la fois (ses positifs contre tout le reste), jamais leur réunion.
    targets = TARGET_CODES if len(TARGET_CODES) > 1 else (None,)
    skipped: dict[str, str] = {}
    for name in settings["encoders"]:
        stock = _usable_stock(chain, result, con, name)
        if stock is None:
            skipped[name] = "stock"
            continue
        here = ensure_tokens(chain, result, name, methods)  # F5
        if methods and not here:  # que des têtes à jetons, sans objet ici (dit)
            skipped[name] = "jetons"
            continue
        count = _heads_count(len(here)) if here else "liste par défaut de kit <détecteur> heads"
        for target in targets:
            which = f", cible {target}" if target else ""
            chain.say(result, f"benchmark des têtes de {stock} ({count}{which}) :")
            try:  # une seule cible : l'appel d'avant
                options = {"target": target} if target else {}
                out, report, lines = head_benchmark_report(con, cfg, stock, here, **options)
            except ValueError as error:
                chain.fail(result, f"{stock}{which} : benchmark impossible : {explain(error)}")
                continue
            for line in lines:
                chain.say(result, line)
            result.compared += 1
            result.unmeasured += [line for line in lines if line.startswith(NO_MEASURE)]
            best = best_head(out["table"])
            if best is not None:
                deployable = not deployable_heads([best["head"]])[1]
                how = (
                    "pour la déployer, l'ajouter à pipeline.score_heads (detecteur.yaml) puis "
                    "relancer 2_encodage_tetes et 3_scores"
                    if deployable
                    else "non déployable (benchmark seulement)"
                )
                chain.say(
                    result,
                    f"meilleure tête de {stock}{which} (enregistrements) : {best['head']}, "
                    f"{ap_line(best)} ; {how}",
                )
    result.nothing_compared = not result.compared and result.ok  # un échec dit déjà pourquoi
    if refused:
        chain.say(result, f"têtes de score_heads non déployables, ignorées : {', '.join(refused)}")
    for name in settings["score_encoders"]:
        if not to_deploy:
            break
        stock = _usable_stock(chain, result, con, name)
        if stock is None:
            continue
        chain.say(result, f"entraînement de {', '.join(to_deploy)} sur {stock} :")
        train_heads(chain, result, con, stock, to_deploy)
    if result.nothing_compared:  # en dernier : la page ne lit que la fin de la sortie
        chain.say(result, no_comparison_text(skipped))
    con.close()
    return result


def _usable_stock(
    chain: Chain, result: StepResult, con: sqlite3.Connection, name: str
) -> str | None:
    """Stock de l'encodeur, ou None (absent ou vide : dit, sans échec : l'encodeur n'a peut-
    être pas encore tourné). S59 : None aussi, en échec, si l'encodage de cet encodeur vient
    d'échouer dans ce passage, ou si son stock contient des enregistrements encodés sur une
    autre piste que celle à lire (`stale_tracks`)."""
    from kit.embedding.store import EmbeddingStore

    if name in chain.failed_encoders:
        chain.fail(result, f"{name} : encodage en échec dans ce passage : têtes non traitées")
        return None
    stock = stock_of(con, chain.cfg, name)
    if stock is None:
        chain.say(result, f"{name} : aucun stock (encodage pas encore fait) : sauté")
        return None
    store = EmbeddingStore(config_path(chain.cfg, "embeddings"), stock)
    if not store.directory.is_dir() or next(iter(store.fragments()), None) is None:
        chain.say(result, f"{name} : stock {stock} vide : sauté")
        return None
    stale = stale_tracks(con, chain.cfg, stock)
    if stale:
        chain.fail(result, stale_text(name, stock, stale))
        return None
    return stock


def step_scores(chain: Chain) -> StepResult:
    """Scores du corpus, pour chaque encodeur de `pipeline.score_encoders` : encodage de ce
    qui manque au corpus entier d'abord, quel que soit `pipeline.encode` (sous-processus,
    relances) : tout le corpus après un clic 2 en `annotated`, le reste d'un encodage en échec
    ou interrompu en `all` (un stock complet n'a rien à encoder : aucun sous-processus) ; pour
    chaque tête déployable de `pipeline.score_heads` (absente : entraînée d'abord),
    `service.score_and_decide(method=m)`, CSV des points classés (`points_filename`) et courbes
    d'activité (`service.activity_curves(method=m)`, `results.activity.write_activity_report` ;
    référence `activity.reference` facultative). Un encodeur dont l'encodage du corpus a échoué
    n'est pas scoré (stock partiel : courbes d'activité biaisées) : échec dit, les autres
    continuent. Encodage réussi : l'encodeur n'est plus en échec dans ce passage, et le plan est
    refait pour dire combien d'enregistrements manquent encore au stock (fichiers introuvables
    ou abîmés, qui reviennent à chaque reprise) : ils n'empêchent pas le score."""
    cfg = chain.cfg
    settings = pipeline_settings(cfg)
    result = chain.start("scores")
    if not _decision_readable(chain, result):
        return result
    methods, refused = deployable_heads(settings["score_heads"])
    result.settings = {
        "pipeline.score_encoders": ", ".join(settings["score_encoders"]) or "aucun",
        "pipeline.score_heads": ", ".join(settings["score_heads"]) or "aucune",
        "pipeline.encode": settings["encode"],
    }
    if refused:
        chain.say(result, f"têtes non déployables, ignorées : {', '.join(refused)}")
    if not methods or not settings["score_encoders"]:
        chain.say(result, "aucune tête ou aucun encodeur à scorer (pipeline.score_heads, "
                          "pipeline.score_encoders)")  # fmt: skip
        return result
    con = open_database(cfg)
    if con is None:
        chain.fail(result, _missing_database(cfg))
        return result
    if notice := redo_notice(cfg):  # heures mêlées : les courbes d'activité seraient fausses
        chain.say(result, f"attention : {notice}")
    incomplete: set[str] = set()
    encoded: list[str] = []
    plans = {n: encoding_plan(con, cfg, n, False) for n in settings["score_encoders"]}
    con.close()
    for name, plan in plans.items():
        chain.say(result, plan_text(plan, False))
        if not plan["todo"]:
            continue
        if encode_with_retries(chain, result, name, False):
            chain.failed_encoders.discard(name)  # un échec de l'étape `encodage` est rattrapé
            encoded.append(name)
        else:
            incomplete.add(name)
    con = open_database(cfg)
    if con is None:  # disque débranché pendant l'encodage
        chain.fail(result, _missing_database(cfg))
        return result
    for name in encoded:
        left = encoding_plan(con, cfg, name, False)
        if left["todo"]:
            chain.say(
                result,
                f"attention : {name} : {left['todo']} enregistrements sur {left['selected']} "
                "manquent encore au stock (introuvables ou non encodés, voir le journal de "
                "l'encodage) : scores, points et activité faits sans eux",
            )
    for name in settings["score_encoders"]:
        if name in incomplete:
            # Un stock partiel donnerait des courbes d'activité biaisées (des mois entiers
            # peuvent manquer) sans que le rapport le dise : pas de score.
            chain.fail(
                result,
                f"{name} : corpus incomplet (encodage en échec), pas de score ; relancer "
                "3_scores (la reprise garde ce qui est encodé)",
            )
            continue
        stock = _usable_stock(chain, result, con, name)
        if stock is None:
            chain.fail(result, f"{name} : rien à scorer (2_encodage_tetes d'abord)")
            continue
        missing = [m for m in methods if not _has_trained_head(con, stock, m)]
        if missing:
            chain.say(result, f"têtes absentes, entraînées d'abord sur {stock} : "
                              f"{', '.join(missing)}")  # fmt: skip
            if not train_heads(chain, result, con, stock, missing):
                continue
        for method in methods:
            score_one(chain, result, con, stock, method)
    con.close()
    return result


def score_one(
    chain: Chain, result: StepResult, con: sqlite3.Connection, stock: str, method: str
) -> None:
    """Scores, décisions, points classés et activité d'une tête sur un stock. Un fichier qui ne
    s'écrit pas (CSV de points ouvert dans Excel, verrouillé sous Windows ; dossier des rapports
    inaccessible) est un échec dit, pas une erreur qui arrête l'étape : les décisions sont déjà
    en base, l'activité et les têtes et encodeurs suivants sont traités."""
    from kit.inputs.labels import TARGET_CODES
    from kit.results.activity import ActivityUnavailable, write_activity_report
    from kit.service import activity_curves, ranked_points, score_and_decide

    cfg = chain.cfg
    reports = config_path(cfg, "reports")
    several = len(TARGET_CODES) > 1
    try:
        scored = score_and_decide(con, stock, cfg, method=method)
    except ValueError as error:
        chain.fail(result, f"{stock} / {method} : score impossible : {explain(error)}")
        return
    for line in scored.summary().splitlines():
        chain.say(result, f"{stock} / {method} : {line}")

    def unwritable(error: OSError) -> None:
        chain.fail(
            result,
            f"{stock} / {method} : écriture impossible ({error}) : fichier ouvert ailleurs ?",
        )

    try:
        reports.mkdir(parents=True, exist_ok=True)
    except OSError as error:
        unwritable(error)
        return
    for res in [scored, *scored.others]:
        points = ranked_points(con, stock, res.version, res.threshold_id, cfg, res.target)
        if several:  # F29 : la cible des points, en première colonne
            points.insert(0, "target", res.target)
        path = reports / points_filename(stock, res.version, res.target, method, several)
        try:
            points.to_csv(path, index=False)
        except OSError as error:  # l'activité, indépendante des points, est quand même faite
            unwritable(error)
        else:
            chain.say(result, f"  points classés : {path}")
        try:
            out = activity_curves(
                con, stock, cfg, res.version, target=res.target or None, method=method
            )
        except ActivityUnavailable as error:  # clips sans heure : dit, pas un échec
            chain.say(result, f"  activité non tracée : {error}")
            continue
        except (ValueError, KeyError) as error:
            chain.fail(result, f"{stock} / {method} : activité impossible : {error}")
            continue
        if out.get("undated"):
            total = out["undated"] + out.get("dated", 0)
            chain.say(
                result,
                f"  activité : {out['undated']} décisions sur {total} sans heure de début, "
                "écartées des courbes",
            )
        # Nom et titre rendus par `activity_curves` (`results/activity.activity_stem`) ; `notes` :
        # ce qui n'est pas jugé faute de référence (détecteur sans `activity.reference`).
        try:
            paths = write_activity_report(
                reports, out["stem"], out["diel"], out["seasonal"], out["checks"],
                out["correlations"], out["min_correlation"], out["description"],
                notes=out["notes"],
            )  # fmt: skip
        except OSError as error:
            unwritable(error)
            continue
        chain.say(result, f"  activité : {paths[0]}")


def step_visualisation(chain: Chain) -> StepResult:
    """Le tableau de bord du détecteur (`kit/tableau/`, DECISIONS n° 230) : l'étape dit ce qu'il
    montrera (`dashboard_lines`) et sort en code 0 ; rien n'est écrit pour lui. La commande
    `kit <détecteur> pipeline visualisation` (lanceur 5_visualiser) l'ouvre ensuite dans le
    navigateur, après le journal : la chaîne ne reste jamais bloquée sur Streamlit."""
    result = chain.start("visualisation")
    for line in dashboard_lines(chain.cfg):
        chain.say(result, line)
    return result


def dashboard_lines(cfg: dict[str, Any]) -> list[str]:
    """Ce que montrera le tableau de bord : rapports de têtes lisibles (`tetes_<stock>.csv`, en-tête
    seul) et sources hors fold (fichiers de `<reports>/oof/`), et la commande qui l'ouvre."""
    from kit.tableau.donnees import head_report_stocks

    reports = config_path(cfg, "reports")
    heads = head_report_stocks(reports) if reports.is_dir() else []
    oof = list((reports / "oof").glob("*.parquet")) if (reports / "oof").is_dir() else []
    name = detecteurs.cli_name(cfg["detecteur"]["dossier"])
    return [
        f"tableau de bord : kit {name} tableau (lecture seule, rien d'écrit)",
        f"  {len(heads)} rapport(s) de têtes, {len(oof)} source(s) hors fold sous {reports}",
    ]


STEP_FUNCTIONS: dict[str, Callable[[Chain], StepResult]] = {
    "inventaire": step_inventaire,
    "encodage": step_encodage,
    "tetes": step_tetes,
    "scores": step_scores,
    "visualisation": step_visualisation,
}


# --- Plan (--dry-run) ----------------------------------------------------------------------------


def _unchecked(con: sqlite3.Connection, cfg: dict[str, Any]) -> int:
    """Enregistrements que l'étape `inventaire` contrôlerait : ceux que `select_recordings`
    garde avec ses exclusions (`qc.excluding_flags` sans `muffled`), pas encore contrôlés ou à
    remesurer (coupure changée, F61 ; piste à lire) : ceux de `qc.recordings_to_check`, comme
    `qc.check_recordings`."""
    from kit.embedding.embed import select_recordings
    from kit.inputs.qc import recordings_to_check

    kept = select_recordings(
        con, exclude_flags=tuple(f for f in excluding_flags(cfg) if f != "muffled")
    )
    return len(recordings_to_check(kept, cfg["qc"]))


def _plan_line(con: sqlite3.Connection | None, cfg: dict[str, Any], name: str, subset: bool) -> str:
    """Ligne du plan d'un encodeur (`plan_text`) ; base absente : rien n'est encore inventorié,
    le décompte viendra après le clic 1 (« stock à jour » serait faux)."""
    if con is None:
        scope = "fenêtres du benchmark" if subset else "tout le corpus"
        return f"{name} ({scope}) : base absente, décompte après 1_inventaire_qc"
    return plan_text(encoding_plan(con, cfg, name, subset), subset)


def plan(
    cfg: dict[str, Any], steps: list[str] | None = None, config_file: Path | None = None
) -> list[str]:
    """Ce que la chaîne ferait, étape par étape, sans rien écrire ni lancer (`--dry-run`) :
    base en lecture seule, aucun sous-processus, aucun journal. Dit pour quels encodeurs,
    combien d'enregistrements chacun aurait à encoder (`encoding_plan`), quelles têtes seraient
    comparées et entraînées (avec le coût annoncé des têtes chères), quels fichiers seraient
    écrits. La commande de chaque encodeur est à copier telle quelle (`shown_command`), avec
    `config_file` (`--config`) s'il est donné."""
    from kit.evaluation.head_benchmark import expand_methods
    from kit.inputs.externes import received_dir, received_tables

    settings = pipeline_settings(cfg)
    steps = ordered_steps(steps)
    con = read_only_database(cfg)
    name = (cfg.get("detecteur") or {}).get("nom", "?")
    reports = config_path(cfg, "reports")
    lines = [
        f"Plan de la chaîne du détecteur {name} ({', '.join(steps)}) : rien n'est écrit.",
        f"base : {config_path(cfg, 'db')}"
        + ("" if con is not None else " (absente" + (" : disque branché ?)" if _unplugged(cfg)
                                                     else " : créée par l'inventaire)")),

    ]  # fmt: skip
    raw = config_path(cfg, "raw")
    subset = settings["encode"] == "annotated"
    if "inventaire" in steps:
        lines.append("[inventaire]")
        if settings["ingest"] == "off":
            lines.append("  aucun inventaire (pipeline.ingest: off) : relevés à la main")
            if notice := redo_notice(cfg):
                lines.append(f"  attention : {notice}")
        elif raw.is_dir():
            sets = sorted(p.name for p in raw.iterdir() if p.is_dir() and p.name[0] != ".")
            lines.append(f"  inventaire de {len(sets)} jeux sous {raw} : {', '.join(sets)}")
            if notice := redo_notice(cfg):
                lines.append(f"  attention : {notice}")
        else:
            lines.append(f"  dossier audio introuvable : {raw}")
        received = received_dir(cfg)
        tables = received_tables(received) if received.is_dir() else []
        answers = received_answers(received)
        lines.append(
            f"  annotations reçues : {len(tables)} tables et {len(answers)} fichiers de réponses "
            f"du poste dans {received}"
        )
        try:
            lines.append(f"  contrôles : {', '.join(sorted(effective_checks(cfg))) or 'aucun'} ; "
                         f"écartent : {', '.join(excluding_flags(cfg)) or 'rien'}")  # fmt: skip
        except ValueError as error:
            lines.append(f"  ERREUR de config : {error}")
        if con is not None:
            lines.append(f"  contrôle audio : {_unchecked(con, cfg)} enregistrements pas encore "
                         "contrôlés (hors écartés)")  # fmt: skip
        lines.append(f"  rapport : {reports / 'inventaire.md'}")
    if "encodage" in steps:
        lines.append(f"[encodage] encode: {settings['encode']}, retries: {settings['retries']}")
        if subset and con is not None and _subset(con, cfg).empty:
            lines.append(f"  {NOTHING_ANNOTATED}")
        if settings["encoders"]:
            lines.append(f"  {weights_dir_text(cfg)}")  # F3
        for enc in settings["encoders"]:
            lines.append("  " + _plan_line(con, cfg, enc, subset))
            lines.append("    " + weights_text(cfg, enc))
            lines.append("    " + shown_command(embed_command(cfg, enc, subset, config_file)))
    if "tetes" in steps:
        methods = expand_methods(settings["heads"]) if settings["heads"] else None
        shown = f"({len(methods)}) {', '.join(methods)}" if methods else (
            ": liste par défaut de kit <détecteur> heads")  # fmt: skip
        lines.append(f"[tetes] comparées {shown} ; n_boot {cfg['benchmark']['n_boot']}")
        for enc in settings["encoders"]:
            stock = stock_of(con, cfg, enc)
            lines.append(f"  {enc} : stock {stock or 'absent pour l’instant (encodage d’abord)'}")
        kept, refused = deployable_heads(settings["score_heads"])
        lines.append(f"  entraînées (score_heads) : {', '.join(kept) or 'aucune'} sur "
                     f"{', '.join(settings['score_encoders']) or 'aucun encodeur'}")  # fmt: skip
        if refused:
            lines.append(f"  non déployables, ignorées : {', '.join(refused)}")
        costly = [m for m in kept if m in COSTLY_HEADS]
        if costly:
            lines.append(f"  CHÈRES : {', '.join(costly)} (heures d'apprentissage)")
    if "scores" in steps:
        kept, _ = deployable_heads(settings["score_heads"])
        lines.append(f"[scores] têtes {', '.join(kept) or 'aucune'}")
        for enc in settings["score_encoders"]:
            # Dans les deux modes : en `all`, le clic 3 finit un encodage inachevé du clic 2.
            if not subset and "encodage" in steps:
                lines.append(f"  corpus entier d'abord : {enc}, ce que l'étape encodage n'aura "
                             "pas fini (encode: all)")  # fmt: skip
            else:
                lines.append("  corpus entier d'abord : " + _plan_line(con, cfg, enc, False))
            lines.append(f"  {enc} : points et activité sous {reports}")
    if "visualisation" in steps:
        first, *rest = dashboard_lines(cfg)
        lines += [f"[visualisation] {first}", *rest]
    if con is not None:
        con.close()
    return lines


# --- Chaîne ------------------------------------------------------------------------------------


def run_pipeline(
    cfg: dict[str, Any],
    steps: list[str] | tuple[str, ...] | None = None,
    *,
    dry_run: bool = False,
    echo: Echo = print,
    runner: Runner | None = None,
    config_file: Path | None = None,
    awake: Callable[[], contextlib.AbstractContextManager] | None = None,
    pause_s: float = RETRY_PAUSE_S,
    reingest: bool = False,
) -> int:
    """Enchaîne les étapes demandées (`ordered_steps` ; aucune : toutes) et rend le code de
    sortie : 0 si aucune n'a échoué, 1 sinon. La machine est tenue éveillée de la première
    étape à la dernière (`keep_awake`, une seule fois : sous Windows, l'état est celui du
    dernier appel du fil, un bloc imbriqué annulerait la demande en sortant) : le benchmark et
    l'entraînement des têtes (clic 2), le score du corpus (clic 3) durent des heures autant que
    l'encodage. Une étape qui échoue (ou lève une erreur inattendue : message, pas de trace)
    n'arrête pas les suivantes ; une erreur inattendue garde au journal ce que l'étape avait
    déjà lu et fait (`Chain.current`). Chaque étape est écrite au journal (`write_journal`) dès
    qu'elle finit. `dry_run` : `plan` affiché, rien d'autre (pas de mise en éveil). `reingest` :
    l'étape `inventaire` relit aussi les fichiers déjà inventoriés (`Chain.reingest`)."""
    steps = ordered_steps(steps)
    pipeline_settings(cfg)  # erreur de config avant toute étape
    if dry_run:
        for line in plan(cfg, steps, config_file):
            echo(line)
        return 0
    chain = Chain(cfg, echo, runner, config_file, awake, pause_s, reingest=reingest)
    failed = []
    with _awake(chain):
        for step in steps:
            echo(f"=== {step} ===")
            began = time.perf_counter()
            chain.current = None
            try:
                result = STEP_FUNCTIONS[step](chain)
            except Exception as error:  # noqa: BLE001  (dit et journalisé ; les étapes suivantes)
                current = chain.current
                result = current if current is not None and current.step == step else (
                    StepResult(step))  # fmt: skip
                chain.fail(result, f"erreur inattendue : {type(error).__name__} : {error}")
            result.seconds = time.perf_counter() - began
            try:
                journal = write_journal(cfg, result)
            except OSError as error:
                echo(f"journal impossible à écrire : {error}")
            else:
                echo(f"{step} : {result.done if result.ok else 'ÉCHEC'} en "
                     f"{_duration(result.seconds)} ; journal {journal}")  # fmt: skip
            if not result.ok:
                failed.append(step)
    if failed:
        echo(f"étapes en échec : {', '.join(failed)}")
        return 1
    return 0
