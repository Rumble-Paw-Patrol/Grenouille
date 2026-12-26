"""Interface en ligne de commande `kit <détecteur> <commande>` (§13.5), lancée par `lanceur.py`.

Chaque commande se contente de lire la config, d'ouvrir la base et d'appeler `service.py` :
la future GUI appellera les mêmes fonctions (§4). `export-onnx` attend M5.
"""

from __future__ import annotations

import csv
import inspect
import math
import re
import sqlite3
import sys
from collections import Counter
from pathlib import Path
from typing import Annotated, Any

import pandas as pd
import typer

from kit.annotation.workbench import (
    MY_NAMES,
    base_annotators,
    default_annotators,
    duplicate_label_notes,
    flagged_candidates,
    random_candidates,
    read_annotators,
    recording_candidates,
    register_base_labels,
    register_imported,
    undated_note,
)
from kit.annotation.workbench import agreement as annotator_agreement
from kit.core import detecteurs
from kit.core.config import (
    config_path,
    config_warnings,
    default_user_config,
    deferred_faults,
    detector_path,
    load_config,
    project_path,
)
from kit.core.db import connect, copy_database
from kit.core.heures import dataset_offsets
from kit.embedding.channels import recording_tracks
from kit.embedding.embed import embed_recordings, select_recordings
from kit.embedding.encoders import get_encoder
from kit.embedding.grid import (
    containing_windows,
    hop_for_overlap,
    max_hop_without_cut,
    overlap_from_cfg,
    overlap_of,
    window_grid,
)
from kit.evaluation.benchmark import (
    RECALLS,
    report_columns,
    report_notes,
    run_benchmark,
    write_report,
)
from kit.evaluation.throughput import (
    machine_description,
    measure_in_subprocess,
    write_throughput_report,
)
from kit.heads.baselines import brief_note_lines, run_baselines, write_baseline_report
from kit.heads.signal_processing import Upstream, compute_onsets, upstream_from_cfg
from kit.inputs.dataset import (
    benchmark_subset,
    current_intervals,
    load_spans,
)
from kit.inputs.frozen import freeze as freeze_recordings
from kit.inputs.ingest import (
    IngestReport,
    apply_clock_corrections,
    ingest_notes,
    metadata_offsets,
)
from kit.inputs.ingest import ingest as run_ingest
from kit.inputs.labels import (
    POSITIVE_LABELS,
    TARGET_CODES,
    TARGETS_TEXT,
    resolve_target,
    signal_of,
    signals_of,
    target_part,
)
from kit.inputs.qc import (
    AUDIO_FLAGS,
    CHECKS,
    apply_annotation_flags,
    apply_audio_flags,
    apply_metadata_flags,
    check_recordings,
    effective_checks,
    excluded_counts,
    excluding_flags,
    muffled_hf_hz,
    muffled_mics,
    parse_flags,
)
from kit.pipeline import (
    STEPS,
    annotated_text,
    ap_line,
    band_warnings,
    flags_text,
    head_benchmark_report,
    points_filename,
    survey_rule_lines,
)
from kit.results.activity import ActivityUnavailable, pattern_verdict, write_activity_report
from kit.service import (
    activity_curves,
    compute_tokens,
    evaluate_frozen,
    evaluate_holdout,
    export_annotations,
    import_annotations,
    import_warnings,
    imported_label_codes,
    ranked_points,
    run_clustering,
    score_and_decide,
    train_and_register,
    train_fusion,
    upstream_bench,
)
from kit.service import retrain as retrain_head

# Console Windows en cp1252 : « ≥ », « → » ou « é » y feraient planter l'affichage (aide
# comprise, écrite avant tout callback) quand la sortie est redirigée. La CLI écrit en UTF-8.
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

app = typer.Typer(
    help="Commandes d'un détecteur du template (dossier detecteurs/<Nom>/) : kit <détecteur> "
    "<commande>, le détecteur d'abord (kit blanci qc, kit kwata annotate). Blanci "
    "(Anomaloglossus blanci) est le cas d'étude d'origine. Toutes les commandes : "
    "documentation/commandes/commandes.md.",
    no_args_is_help=True,
)
# Pré-benchmark AnuraSet (§2), terminé : rangé à part pour ne pas encombrer l'aide (`anuraset/`).
anuraset_app = typer.Typer(
    help="Pré-benchmark AnuraSet (terminé, archivé) : lancer avec --config anuraset/anuraset.yaml.",
    no_args_is_help=True,
)
app.add_typer(anuraset_app, name="anuraset")


def _cfg(ctx: typer.Context) -> dict[str, Any]:
    return ctx.obj


def _split(value: str | None) -> list[str]:
    """« tresor,kaw » → ['tresor', 'kaw']."""
    return [part.strip() for part in (value or "").split(",") if part.strip()]


def _deployable() -> list[str]:
    """Têtes que `train --methods` sait entraîner (`registre.deployable_methods`) : aide."""
    from kit.heads.registre import deployable_methods

    return deployable_methods()


def _queue_dir(cfg: dict) -> Path:
    from kit.annotation.selection import queue_dir

    return queue_dir(cfg)


def _learning(function: Any, *args: Any, **kwargs: Any) -> Any:
    """`function(*args, **kwargs)` d'un apprentissage (train, heads, heads-curve, benchmark) :
    une erreur attendue (cible sans positif, aucun négatif écouté, positifs sur un seul point,
    trop peu de micros) est dite sans trace (`pipeline.explain`), code 2."""
    from kit.pipeline import explain

    try:
        return function(*args, **kwargs)
    except ValueError as error:
        typer.echo(f"Erreur : {explain(error)}", err=True)
        raise typer.Exit(2) from error


def _say_outside_raw(n: int) -> None:
    """Dit combien d'enregistrements ont été lus sur un autre disque que `paths.raw` (S95, X50)."""
    if n:
        typer.echo(
            f"{n} enregistrements lus hors de paths.raw (copie sur un autre disque, même f_e et "
            "même durée qu'à l'inventaire)"
        )


# Textes des `RuntimeError` d'`embed_recordings` quand le disque audio manque (au départ, en
# route) : les seules que la commande `embed` rend en un message court.
AUDIO_GONE = ("disque branché", "n'est plus accessible")


def _targets(cible: str | None) -> list[str]:
    """[`cible`] si elle est dite, sinon toutes les cibles du détecteur (`TARGET_CODES`) ; une
    cible inconnue est une erreur d'option (F25 de l'audit de portabilité)."""
    if cible is None:
        return list(TARGET_CODES)
    try:
        return [resolve_target(cible)]
    except ValueError as error:
        raise typer.BadParameter(str(error), param_hint="--cible") from error


def _per_target(cible: str | None, run: Any) -> None:
    """`run(cible)` pour la cible dite, ou pour chaque cible du détecteur, l'une après l'autre
    (F25 de l'audit de portabilité : fusion, fusion-bench, activity, evaluate --frozen sans
    --cible). Une seule cible : comme avant, une erreur sort telle quelle. Plusieurs : une
    cible en échec est dite (`pipeline.explain`) et les suivantes sont faites ; code 1 à la
    fin si l'une a échoué. Comme le clic 3, une `KeyError` ou une `OSError` (rapport ouvert
    dans Excel) n'arrête pas les cibles suivantes non plus (relecture du lot 3a)."""
    from kit.pipeline import explain

    targets = _targets(cible)
    if len(targets) == 1:
        run(targets[0])
        return
    failed = []
    for target in targets:
        typer.echo(f"— cible {target}")
        try:
            run(target)
        except ValueError as error:
            typer.echo(f"Erreur (cible {target}) : {explain(error)}", err=True)
            failed.append(target)
        except OSError as error:
            typer.echo(
                f"Erreur (cible {target}) : écriture ou lecture impossible ({error}) : fichier "
                "ouvert ailleurs ?",
                err=True,
            )
            failed.append(target)
        except KeyError as error:
            typer.echo(f"Erreur (cible {target}) : clé absente {error}", err=True)
            failed.append(target)
        except typer.Exit:  # message déjà écrit (activité non tracée…)
            failed.append(target)
    if failed:
        typer.echo(f"cibles en échec : {', '.join(failed)}", err=True)
        raise typer.Exit(1)


def _warn_intra_point(con: sqlite3.Connection) -> None:
    """Dit, pour un détecteur à un seul point, que l'évaluation est intra-point (B22 de
    l'audit de portabilité, `dataset.fold_groups`)."""
    from kit.inputs.dataset import intra_point_note

    note = intra_point_note(con)
    if note:
        typer.echo(f"attention : {note}")


def _partial(metrics: dict) -> str:
    """« (k négatifs écoutés en partie écartés) » au niveau enregistrement (S4), sinon rien."""
    k = int(metrics.get("n_neg_partial") or 0)
    return f" ({k} négatifs écoutés à moins de 95 % écartés)" if k else ""


def _warn_holm(comparisons: pd.DataFrame, n_boot: int) -> None:
    """Prévient quand aucune comparaison d'un tableau corrigé de Holm, ou d'un de ses niveaux, ne
    peut être significative avec `benchmark.n_boot` tirages (`evaluate.holm_reach`, S1)."""
    from kit.evaluation.evaluate import holm_reach

    reach = holm_reach(comparisons, n_boot)
    # Deux niveaux AnuraSet : le booléen est vrai dès qu'un seul est atteignable, le texte dit
    # l'autre.
    if reach and (not reach[1] or "aucune comparaison ne peut être significative" in reach[0]):
        typer.echo(f"Attention : {reach[0]}", err=True)


def _write_csv(frame: pd.DataFrame, path: Path, message: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    frame.to_csv(path, index=False)
    typer.echo(f"{message} : {path}")


@app.callback()
def main(
    ctx: typer.Context,
    config: Annotated[
        Path | None,
        typer.Option(
            "--config",
            "-c",
            help="Fichier YAML surchargeant la config (défaut : le fichier local du détecteur, "
            "detecteurs/<Nom>/local.yaml).",
        ),
    ] = None,
) -> None:
    # Les cibles sont lues à l'import (`inputs/labels.py`) : le détecteur est choisi par le
    # lanceur (`kit <détecteur> <commande>`, `kit/lanceur.py`) avant tout import, et posé dans
    # la variable KIT_DETECTEUR que lisent `load_config` et la suite.
    try:
        ctx.obj = load_config(config or default_user_config())
        if faults := deferred_faults(ctx.obj):  # sections que `load_config` laisse à l'application
            raise ValueError(" ; ".join(faults))
    except ValueError as error:  # F65 : fichier illisible, chemins d'un autre… sans trace
        typer.echo(f"Erreur de configuration : {error}", err=True)
        raise typer.Exit(2) from error
    for line in config_warnings(ctx.obj):  # F39 : clés retirées, avant ignorées sans un mot
        typer.echo(f"Attention : {line}", err=True)
    from kit.heads.regularization import configure

    configure(ctx.obj)  # R75 : règle de choix des réglages (head.selection_rule)


@app.command("detecteurs")
def list_detectors_command() -> None:
    """Les détecteurs de detecteurs/, leurs cibles, et celui de cette commande."""
    import yaml

    from kit.inputs.labels import read_targets

    loaded = detecteurs.detector_dir()
    folders = [detecteurs.DETECTORS_DIR / name for name in detecteurs.list_detectors()]
    if loaded not in folders:  # passé par son chemin, hors de detecteurs/ (ou une copie)
        folders.append(loaded)
    for folder in folders:
        mark = "*" if folder == loaded else " "
        try:
            detecteurs.check_name(folder.name)  # un dossier au nom d'une commande : dit, pas lu
            targets = read_targets(folder / detecteurs.TARGETS_NAME, detecteur=folder)["cibles"]
            text = ", ".join(f"{t['nom_court']} ({t['code']})" for t in targets)
        except detecteurs.DetecteurInconnu as error:
            text = f"refusé : {error}"
        except (OSError, ValueError, yaml.YAMLError) as error:
            text = f"cibles illisibles : {error}"
        typer.echo(f"{mark} {folder.name} : {text}")
    typer.echo(
        f"Détecteur courant (*) : {loaded.name} ({loaded}) ; autre : "
        "kit <détecteur> <commande> (casse ignorée)."
    )


@app.command("pipeline")
def pipeline_command(
    ctx: typer.Context,
    etapes: Annotated[
        list[str] | None,
        typer.Argument(
            help=f"Étapes, dans l'ordre de la chaîne quel que soit celui donné : "
            f"{', '.join(STEPS)}. Aucune : toutes.",
            show_default=False,
        ),
    ] = None,
    dry_run: Annotated[
        bool,
        typer.Option(
            "--dry-run",
            help="Plan seulement : ce qui serait fait (encodeurs, enregistrements à encoder, "
            "têtes), sans rien écrire ni lancer.",
        ),
    ] = False,
) -> None:
    """La chaîne en un clic du détecteur (`kit/pipeline.py`) : inventaire et contrôles,
    encodage (un sous-processus par encodeur de pipeline.encoders, relancé s'il plante),
    têtes (benchmark de pipeline.heads, entraînement de pipeline.score_heads), scores et
    activité, visualisation (ce que montrera le tableau de bord ; demandée par son nom,
    elle l'ouvre ensuite dans le navigateur, comme `kit <détecteur> tableau`).
    Réglages : section `pipeline` du detecteur.yaml.
    Journal : <reports>/pipeline.md. Code de sortie 1 si une étape ou un encodeur a échoué
    (les autres continuent). Appelée par les lanceurs du dossier du détecteur."""
    from kit.pipeline import run_pipeline

    cfg = _cfg(ctx)
    config = ctx.parent.params.get("config") if ctx.parent else None
    try:
        code = run_pipeline(
            cfg, etapes or None, dry_run=dry_run, echo=typer.echo, config_file=config
        )
    except ValueError as error:  # étape inconnue, réglage de pipeline invalide
        typer.echo(f"Erreur : {error}", err=True)
        raise typer.Exit(2) from error
    if "visualisation" in (etapes or []) and not dry_run:
        # Le tableau de bord après la chaîne (lanceur 5_visualiser), une fois le journal
        # écrit, même si une étape a échoué (le code de sortie le dit) : Streamlit tient
        # la fenêtre jusqu'à Ctrl+C. Pas pour la chaîne entière (`pipeline` sans étape),
        # qui ne doit pas rester bloquée.
        from kit.tableau.lancement import open_dashboard

        opened = open_dashboard(cfg, config)
        code = code or opened
    raise typer.Exit(code)


@app.command("inventaire")
def inventory_command(ctx: typer.Context) -> None:
    """Rapport d'inventaire du détecteur (`exploration.inventaire.inventory_report`, base en
    lecture seule) : corpus par jeu, contrôles calculés et non calculés, drapeaux qui écartent,
    annotations par cible ; écrit dans <reports>/inventaire.md."""
    from kit.pipeline import write_inventory_report

    try:
        path = write_inventory_report(_cfg(ctx))
    except FileNotFoundError as error:
        typer.echo(
            f"Erreur : base introuvable ({error}) : inventorier d'abord (1_inventaire_qc)",
            err=True,
        )
        raise typer.Exit(1) from error
    for line in path.read_text(encoding="utf-8").splitlines():
        if line and not line.startswith("|"):
            typer.echo(line)
    typer.echo(f"rapport : {path}")


@app.command("import-annotations")
def import_annotations_command(
    ctx: typer.Context,
    dossier: Annotated[
        Path | None,
        typer.Option(help="Dossier des tables (défaut : annotations_recues/ du détecteur)."),
    ] = None,
    annotateur: Annotated[
        str | None, typer.Option(help="Nom rangé (défaut : celui du premier import, ou externe).")
    ] = None,
    partiel: Annotated[
        bool,
        typer.Option(
            "--partiel",
            help="Les tables ne relèvent pas tout : un extrait par groupe d'intervalles, sans "
            "fond (défaut : chaque fichier annoté l'est en entier, le reste est du fond).",
        ),
    ] = False,
    relire: Annotated[
        bool,
        typer.Option(
            "--relire",
            help="Reprend les tables déjà importées qui se lisent autrement maintenant "
            "(correspondance ou synonyme ajouté, table corrigée) : nouvelle version des extraits "
            "touchés, l'ancienne reste en base. Jamais un enregistrement réécouté au poste.",
        ),
    ] = False,
) -> None:
    """Importe les bases annotées reçues (tables de sélection Raven, CSV ;
    `inputs/externes.py`) : étiquettes lues par les cibles du détecteur et
    `annotations.correspondances`. Idempotent : une table déjà lue n'est pas réimportée, sauf
    `--relire` si elle se lit autrement depuis."""
    from kit.inputs.externes import format_import_report, import_external

    cfg = _cfg(ctx)
    con = connect(_annotation_db(cfg))  # base absente (détecteur neuf) : l'inventaire d'abord
    try:
        report = import_external(
            con, cfg, dossier, annotator=annotateur, complete_files=not partiel, reread=relire
        )
    except FileNotFoundError as error:
        raise typer.BadParameter(str(error), param_hint="--dossier") from error
    except ValueError as error:  # F34 : correspondance fausse, dite en une ligne
        typer.echo(f"Erreur : {error}", err=True)
        raise typer.Exit(2) from error
    typer.echo(format_import_report(report))
    # Étiquettes ajoutées reçues (`custom_…`, d'un autre poste ou d'une correspondance) :
    # inscrites dans celles du détecteur (etiquettes.json de son dossier d'annotations), pour
    # que le poste les nomme (F55).
    for line in register_base_labels(con, detecteurs.annotations_dir()):
        typer.echo(line)
    for line in duplicate_label_notes(con):  # S100
        typer.echo(f"attention : {line}")
    apply_annotation_flags(con)
    if report["erreurs"]:
        raise typer.Exit(1)


@app.command("poids")
def weights_command(
    ctx: typer.Context,
    encoder: Annotated[
        str | None,
        typer.Option(help="Encodeurs, séparés par des virgules (défaut : pipeline.encoders)."),
    ] = None,
) -> None:
    """Télécharge les poids des encodeurs de la chaîne (pipeline.encoders) dans le dossier des
    poids (`paths.weights`, sinon `paths.models`), en instanciant chaque encodeur comme
    `kit <détecteur> embed` : rien à faire pour un encodeur déjà là. À lancer une fois, avec
    un réseau, avant un encodage sans réseau. Code 1 si un encodeur n'a pas pu être chargé.
    AudioProtoPNet et Bird-MAE viennent de Hugging Face : rangés dans son cache, sauf si
    `<paths.weights>/huggingface` existe (F2 de l'audit de portabilité) ; la commande le dit."""
    from kit.core.config import weights_dir
    from kit.embedding.poids import hf_home, own_weights_dir, weights_status
    from kit.pipeline import _names

    cfg = _cfg(ctx)
    try:  # `encoders: birdnet` (chaîne) : un encodeur, pas sept lettres
        names = _split(encoder) or _names(cfg.get("pipeline") or {}, "encoders")
    except ValueError as error:
        raise typer.BadParameter(str(error), param_hint="pipeline.encoders") from error
    typer.echo(f"dossier des poids : {weights_dir(cfg)}")
    if own_weights_dir(cfg):  # F3 : poids propres à ce détecteur
        typer.echo(
            "  paths.weights vide : poids rangés avec les têtes de ce détecteur ; pour les "
            "partager entre détecteurs, régler paths.weights dans config/machine.yaml "
            "(modèle config/machine.example.yaml)"
        )
    elif not (cfg.get("paths") or {}).get("weights"):
        typer.echo("  paths.weights vide : paths.models sert de dossier des poids")
    failed, from_hub = [], []
    for name in names:
        try:
            model = get_encoder(name, cfg)
        except Exception as error:  # noqa: BLE001  (dit, puis l'encodeur suivant)
            failed.append(name)
            typer.echo(f"  {name} : ÉCHEC : {type(error).__name__} : {error}")
            continue
        typer.echo(f"  {name} : prêt ({model.name}-{model.version})")
        where = weights_status(cfg, name)["where"]
        if "models--" in str(where):  # F2 : rangés par Hugging Face, pas sous paths.weights
            from_hub.append(f"{name} ({where})")
    if from_hub and not hf_home(cfg).is_dir():
        typer.echo(
            "poids rangés dans le cache Hugging Face, hors du dossier des poids : "
            + ", ".join(from_hub)
            + f". Pour une machine sans réseau, les copier sous {hf_home(cfg) / 'hub'} (même "
            "arborescence) : `kit` prend ce dossier comme cache Hugging Face dès qu'il existe"
        )
    if failed:
        raise typer.Exit(1)


@app.command()
def ingest(
    ctx: typer.Context,
    dataset: Annotated[str, typer.Option(help="Jeu (ex. « campagne_2024 ») : une étiquette.")],
    folder: Annotated[
        Path | None,
        typer.Argument(help="Dossier à inventorier, sous paths.raw (défaut : paths.raw/<jeu>)."),
    ] = None,
    site: Annotated[
        str | None,
        typer.Option(help="Site de tous les fichiers du dossier (sinon lu dans l'arborescence)."),
    ] = None,
    qc: Annotated[bool, typer.Option(help="Calculer les indices de contrôle qualité.")] = True,
    hash_files: Annotated[
        bool, typer.Option("--hash/--no-hash", help="SHA-256 du contenu.")
    ] = True,
    force: Annotated[bool, typer.Option(help="Réinventorier les fichiers déjà connus.")] = False,
) -> None:
    """Inventaire des enregistrements + QC → table recordings.

    Inventorier les relevés dans l'ordre chronologique : un fichier déjà vu sous un autre
    chemin (reste de carte SD) est écarté comme doublon, le premier inventorié l'emporte.
    --force relit les fichiers déjà connus, après un changement d'heure par exemple. Arrêtée en
    route, ou sans tous ses fichiers, cette relecture est dite partout jusqu'à ce qu'elle soit
    finie, et l'inventaire suivant du même dossier la reprend.
    """
    from kit.pipeline import UNREAD, _reingest, ingest_again, redo_marker, redo_notice, redo_state

    cfg = _cfg(ctx)
    con = _db(cfg, create=True)
    raw = config_path(cfg, "raw")

    def run(force: bool) -> IngestReport:
        return run_ingest(
            con,
            raw,
            dataset,
            cfg,
            run_qc=qc,
            hash_file=hash_files,
            force=force,
            scan=folder,
            site=site,
            # S71 : comme le clic 1 (`ingest_tree`), jamais de site ni de micro vide (cartes
            # vidées à plat : site = micro = jeu), dossiers cachés ou système ignorés.
            tree_layout=True,
        )

    scope = _under_raw(raw, folder if folder is not None else raw / dataset)
    again = None if scope is None else ingest_again(con, cfg, scope, force)
    if again is None:  # dossier hors de la racine : `ingest` le refuse avant d'écrire
        report = run(force)
    else:
        if not force:
            typer.echo(f"relecture à finir ({again}) : tous les fichiers du dossier sont relus")
        before = redo_state(redo_marker(cfg))
        report = _reingest(con, cfg, before, lambda: [run(True)], scope)[0][0]
    typer.echo(
        f"{report.added} ajoutés, {report.skipped} déjà inventoriés, "
        f"{report.relocated} déplacés, {len(report.duplicates)} doublons écartés, "
        f"{len(report.conflicts)} conflits de noms (même nom, autre contenu), "
        f"{len(report.errors)} erreurs"
    )
    for line in ingest_notes(report, cfg):  # S75, S76
        typer.echo(line)
    if notice := redo_notice(cfg):
        typer.echo(f"{UNREAD} : {notice}")
    blank, no_site = con.execute(
        "SELECT COUNT(*), COALESCE(SUM(site IS NULL OR site = ''), 0) FROM recordings "
        "WHERE dataset = ? AND (site IS NULL OR site = '' OR mic_id IS NULL OR mic_id = '')",
        (dataset,),
    ).fetchone()
    if blank:  # S71 : sans micro, hors du classement des points ; sans site, jamais encodés
        typer.echo(
            f"{blank} enregistrements du jeu {dataset} sans site ou sans micro : le classement "
            f"des points les saute"
            + (f" ; {no_site} sans site, qu'embed n'encode pas" if no_site else "")
            + " ; les réinventorier avec --force (un dossier pris hors de <racine>/<jeu> garde "
            "un micro vide)"
        )
    shared = con.execute(
        "SELECT COUNT(*) FROM (SELECT DISTINCT site, mic_id FROM recordings WHERE dataset = ?) a "
        "WHERE EXISTS (SELECT 1 FROM recordings r WHERE r.dataset != ? AND r.site IS a.site "
        "AND r.mic_id IS a.mic_id)",
        (dataset, dataset),
    ).fetchone()[0]
    if shared:  # S81 : `dataset.point_of` renomme ces points, d'avant comme de ce jeu
        typer.echo(
            f"{shared} couples site/micro du jeu {dataset} se retrouvent dans un autre jeu : "
            "leurs points s'appellent jeu/site/micro, dans chaque jeu ; folds et jeux gelés "
            "tirés avant sur ces points sont à refaire"
        )
    _echo_flags(report.flagged, cfg)
    _echo_survey_rule(con, cfg)
    # Un rapport par (jeu, site) : inventorier un relevé n'écrase pas le rapport du précédent.
    stem = f"{dataset}_{site}" if site else dataset
    reports = config_path(cfg, "reports")
    for kind, header, rows in (
        ("errors", ("path", "error"), report.errors),
        ("duplicates", ("ecarte", "conserve"), report.duplicates),
        ("conflicts", ("ecarte", "conserve", "raison"), report.conflicts),
    ):
        if not rows:
            continue
        out = reports / f"ingest_{kind}_{stem}.csv"
        out.parent.mkdir(parents=True, exist_ok=True)
        with out.open("w", newline="", encoding="utf-8") as f:
            csv.writer(f).writerows([header, *rows])
        names = {"errors": "erreurs", "duplicates": "doublons", "conflicts": "conflits"}
        typer.echo(f"détail ({names[kind]}) : {out}")


def _under_raw(raw: Path, folder: Path) -> str | None:
    """`folder` relatif à la racine audio, en « / » ; None s'il n'est pas dessous."""
    try:
        return folder.resolve().relative_to(raw.resolve()).as_posix()
    except ValueError:
        return None


@app.command("rattacher")
def relink(
    ctx: typer.Context,
    apply: Annotated[
        bool, typer.Option("--apply", help="Rattacher (sans cette option : montrer seulement).")
    ] = False,
    dossier: Annotated[
        str | None,
        typer.Option(
            "--dossier", help="Ancien dossier, tel qu'en base (« 2026/site_nord ») : lui seulement."
        ),
    ] = None,
    vers: Annotated[
        str | None,
        typer.Option(
            "--vers", help="Son nouveau nom, sous paths.raw : confirme que c'est un renommage."
        ),
    ] = None,
) -> None:
    """Dossier de site ou de micro renommé après l'inventaire : rattache ses enregistrements,
    leurs écoutes, leurs embeddings et leurs scores au nouveau nom, et retire les doubles.

    Le même son se reconnaît à l'empreinte de son fichier. Sans --apply, rien n'est écrit : la
    commande montre ce qui serait changé et ce qui est refusé. Faire une copie de la base avant
    (`kit <détecteur> copier-base`). Les fichiers audio ne sont jamais touchés.
    """
    from kit.embedding.store import StockBusy
    from kit.inputs.ingest import apply_relink, plan_relink, relink_lines
    from kit.pipeline import read_only_database, relinked

    if vers is not None and dossier is None:
        raise typer.BadParameter("à donner avec --dossier, l'ancien nom", param_hint="--vers")
    cfg = _cfg(ctx)
    _annotation_db(cfg)  # base absente : dit, code 1
    con = _db(cfg) if apply else read_only_database(cfg)
    try:
        plan = plan_relink(con, cfg, dossier, vers)
        for line in relink_lines(plan, cfg):
            typer.echo(line)
        n = len(plan.links)
        if not apply:
            typer.echo(
                f"essai à blanc : {n} enregistrements à rattacher, {len(plan.refused)} refusés, "
                "rien n'a été changé"
                + (" (--apply pour rattacher, après une copie de la base)" if n else "")
            )
            return
        report = apply_relink(con, cfg, plan)
        relinked(cfg, {link.old["path"] for link in plan.links})
    except (OSError, RuntimeError, ValueError, sqlite3.Error) as error:  # partition illisible
        busy = " (rien n'est changé)" if isinstance(error, StockBusy) else ""
        typer.echo(f"Erreur : {error}{busy}", err=True)
        raise typer.Exit(1) from error
    finally:
        con.close()
    typer.echo(f"rattachement : {n} enregistrements rattachés, {len(plan.refused)} refusés")
    if report is not None:
        typer.echo(f"détail : {report}")
        typer.echo("Ensuite : relancer les scores (tableau des points et courbes), et refaire les "
                   "folds tirés avant, qui citent les anciens noms.")  # fmt: skip


@app.command("copier-base")
def copy_base(
    ctx: typer.Context,
    destination: Annotated[
        Path, typer.Argument(help="Fichier .sqlite à créer, ou dossier existant où le mettre.")
    ],
) -> None:
    """Copie la base du détecteur dans un seul fichier, pour la sauvegarder, la déplacer ou la
    donner.

    Copier le fichier à la main perd les écritures encore dans son `-wal` ; cette commande les
    prend, même poste ouvert ou encodage en cours, et vérifie la copie. Ne remplace jamais un
    fichier. Les enregistrements, embeddings et têtes ne sont pas dans la base.
    """
    source = _annotation_db(_cfg(ctx))
    try:
        copy = copy_database(source, destination)
    except (OSError, sqlite3.Error) as error:
        typer.echo(f"Erreur : {error}", err=True)
        raise typer.Exit(1) from error
    typer.echo(f"{source} → {copy} ({copy.stat().st_size / 1e6:.1f} Mo, copie vérifiée)")


@app.command("convertir")
def convert(
    ctx: typer.Context,
    source: Annotated[Path, typer.Argument(help="Dossier des fichiers à convertir (lu seul).")],
    target: Annotated[
        Path | None,
        typer.Argument(help="Dossier des WAV, sous paths.raw (défaut : paths.raw/<nom>)."),
    ] = None,
    force: Annotated[
        bool,
        typer.Option(
            help="Refaire les WAV déjà écrits par le kit ; un autre WAV du même nom n'est "
            "jamais écrasé."
        ),
    ] = False,
) -> None:
    """Convertit en WAV les MP3, OGG, AIFF… que l'inventaire ne lit pas ; M4A, AAC et WMA
    aussi, si ffmpeg est installé.

    L'original n'est jamais touché. Chaque WAV garde son origine dans son en-tête ;
    l'inventaire pose le drapeau lossy_source sur ceux issus d'un format avec perte.
    """
    from kit.inputs.convertir import MANIFEST, convert_folder

    cfg = _cfg(ctx)
    target = target if target is not None else config_path(cfg, "raw") / source.name
    try:
        report = convert_folder(source, target, force=force)
    except FileNotFoundError as exc:
        typer.echo(f"Erreur : {exc}", err=True)
        raise typer.Exit(2) from exc
    typer.echo(
        f"{len(report.converted)} convertis, {len(report.skipped)} déjà convertis, "
        f"{len(report.native)} déjà lisibles (WAV, FLAC : à inventorier tels quels), "
        f"{len(report.errors)} erreurs"
    )
    for rel, why in report.errors:
        typer.echo(f"  erreur : {rel} : {why}", err=True)
    if report.unreadable:
        typer.echo(
            f"{len(report.unreadable)} d'un format illisible ici sans ffmpeg (M4A, AAC…) : "
            "l'installer et relancer, ou les passer en WAV ou en FLAC avec un autre outil, dont "
            f"{report.unreadable[0]}"
        )
    if report.converted or report.skipped:
        name = detecteurs.cli_name(cfg["detecteur"]["dossier"])
        typer.echo(f"WAV et {MANIFEST} dans {target}")
        typer.echo(f'puis : kit {name} ingest --dataset <jeu> [--site <site>] "{target}"')


def _echo_flags(flagged: dict[str, int], cfg: dict[str, Any] | None = None) -> None:
    """Drapeaux d'inventaire, « jamais encodés » ou « remarque » selon `qc.exclude` du
    détecteur (`pipeline.flags_text` ; Blanci : texte d'avant le template)."""
    typer.echo(flags_text(flagged, cfg))


def _echo_survey_rule(con: Any, cfg: dict[str, Any]) -> None:
    """Journal du hors relevé : combien de relevés ont des dates déclarées (`qc.surveys`), et
    ceux qui passent encore par la règle de repli (trou de plus de `campaign_gap_days`) ; sans
    `campaign_gap_days`, « pas de règle de repli » (`pipeline.survey_rule_lines`)."""
    for line in survey_rule_lines(con, cfg):
        typer.echo(line)


def _echo_annotated(counts: dict[str, int], cfg: dict[str, Any] | None = None) -> None:
    typer.echo(annotated_text(counts, cfg))


@app.command("qc")
def qc_command(
    ctx: typer.Context,
    dataset: Annotated[
        str | None, typer.Option(help="Restreindre à un jeu (dossier de premier niveau d'audio).")
    ] = None,
    site: Annotated[str | None, typer.Option(help="Restreindre à un site.")] = None,
    workers: Annotated[int, typer.Option(help="Fils de lecture et de calcul.")] = 4,
    controles: Annotated[
        str | None,
        typer.Option(
            "--controles",
            help=f"Contrôles calculés pour ce passage, ex. « silent,clock_off » (parmi "
            f"{', '.join(CHECKS)}) : remplace qc.checks sans toucher au fichier.",
        ),
    ] = None,
) -> None:
    """Contrôle audio de tous les enregistrements, avant tout encodage. Lit l'audio, n'encode rien.

    Sort du corpus les fichiers cassés ou sans rapport avec le projet : silencieux, son
    étouffé, selon les contrôles (`qc.checks` ou `--controles`) et les drapeaux qui écartent
    (`qc.exclude`) du détecteur. Lit chaque enregistrement, toutes ses pistes : un fichier à
    plusieurs pistes n'est silencieux, ou étouffé, que si toutes le sont. Fait une fois pour
    toutes, et refait si la coupure `qc.muffled_hf_hz` change : `kit <détecteur> embed` ne
    contrôle que ce qui ne l'a pas été. Reprenable : ce qui est fait est sauté.
    """
    cfg = _cfg(ctx)
    if controles is not None:
        cfg["qc"]["checks"] = _split(controles)
        try:
            checks = effective_checks(cfg)
        except ValueError as error:
            raise typer.BadParameter(str(error), param_hint="--controles") from error
        typer.echo("contrôles de ce passage : " + (", ".join(sorted(checks)) or "aucun"))
    con = _db(cfg)
    raw = config_path(cfg, "raw")
    if not raw.exists():
        typer.echo(f"{raw} est inaccessible (paths.raw) : disque branché ?")
        raise typer.Exit(1)
    # Un enregistrement déjà `muffled` (ou ancien `in_bag`) est relu : sa piste 1 décide s'il reste.
    recordings = select_recordings(
        con,
        dataset=dataset,
        site=site,
        exclude_flags=tuple(f for f in excluding_flags(cfg) if f != "muffled"),
    )
    typer.echo(f"{len(recordings)} enregistrements retenus (ceux déjà écartés ne sont pas lus)")
    report = check_recordings(
        con,
        recordings,
        raw,
        cfg["qc"],
        workers=workers,
        renamed=cfg["audio"].get("renamed"),
    )
    typer.echo(
        f"{report['checked']} contrôlés, dont {report['excluded']} écartés (silencieux) ;"
        f" {report['skipped']} déjà faits, {report['errors']} illisibles"
    )
    audio = apply_audio_flags(con, cfg["qc"])
    typer.echo("drapeaux audio : " + ", ".join(f"{k} {audio[k]}" for k in AUDIO_FLAGS))
    keys = excluding_flags(cfg)
    if audio.get("muffled") and "muffled" in keys:  # S82 : écartés après la carte, dits
        typer.echo(
            f"son étouffé sur toutes les pistes : {audio['muffled']} enregistrements écartés "
            "(qc.exclude), jamais encodés"
        )
    mics = muffled_mics(con)
    if mics:
        typer.echo(
            "Attention : micros presque tout entiers retenus étouffés (plus de 90 %) ; vérifier "
            f"la coupure qc.muffled_hf_hz ({muffled_hf_hz(cfg['qc']):g} Hz) pour une cible "
            "grave, ou retirer muffled de qc.exclude : " + " ; ".join(mics)
        )


@app.command()
def flag(ctx: typer.Context) -> None:
    """Recalcule tous les drapeaux, sans lire l'audio : horloges corrigées
    (`recorder.clock_corrections`), inventaire (durée anormale, hors relevé), audio depuis les
    indices déjà calculés (seuils actuels de `qc`), écoute.

    Écartent du corpus les drapeaux de `qc.exclude` du détecteur (par défaut : silencieux, son
    étouffé, durée anormale, hors relevé) ; les autres sont des remarques.
    Un enregistrement signalé reste dans la base et sur le
    disque ; s'il est écarté, il n'est jamais encodé, donc jamais tiré comme négatif ni
    proposé à la vérification. Un enregistrement où une cible du détecteur a été entendue
    n'est jamais écarté.
    """
    cfg = _cfg(ctx)
    con = _db(cfg)
    corrected = apply_clock_corrections(con, cfg["recorder"])
    typer.echo(f"horloges corrigées (recorder.clock_corrections) : {corrected} enregistrements")
    _echo_flags(
        apply_metadata_flags(con, cfg["qc"], **metadata_offsets(cfg["recorder"])),
        cfg,
    )
    _echo_survey_rule(con, cfg)
    audio = apply_audio_flags(con, cfg["qc"])
    typer.echo(
        "audio (enregistrements déjà contrôlés) : "
        + ", ".join(f"{k} {audio[k]}" for k in AUDIO_FLAGS)
    )
    _echo_annotated(apply_annotation_flags(con), cfg)


@app.command("export-labels")
def export_labels(
    ctx: typer.Context,
    annotateur: Annotated[
        list[str] | None,
        typer.Option(
            help="Annotateur(s) à exporter, le premier nom sert dans les fichiers. Défaut : le "
            "premier de annotateurs.txt du détecteur, sinon le seul annotateur de la base."
        ),
    ] = None,
    dossier: Annotated[
        Path | None,
        typer.Option(help="Dossier de sortie (défaut : annotations/ du dossier du détecteur)."),
    ] = None,
    force: Annotated[
        bool,
        typer.Option(
            "--force",
            help="Réécrire un export qui a des extraits même si l'annotateur n'en a aucun dans "
            "cette base (l'export est alors vidé).",
        ),
    ] = False,
) -> None:
    """Ses propres annotations en CSV, à pousser sur GitHub après chaque session. Rien
    d'importé (vérifications et scores de Biophonia) ni d'un autre annotateur. Les
    fichiers sont décrits dans `service.export_annotations` ; le poste d'annotation écrit les
    mêmes, au nom de qui annote, après chaque envoi (`a_envoyer/` des annotations du détecteur).
    Un export qui a des extraits n'est jamais réécrit vide sans `--force` (mauvais nom, autre
    base)."""
    from kit.service import EXPORT_FILES, annotation_tables

    cfg = _cfg(ctx)
    con = connect(_annotation_db(cfg))  # sans base, le dire avant de chercher le nom
    names = annotateur or _default_annotators("--annotateur", con, empty_ok=True)
    out = dossier or detecteurs.annotations_dir()
    before = _csv_rows(out / EXPORT_FILES[0])
    if before and not force and annotation_tables(con, names)[0].empty:
        whose = f"de {names[0]}" if names else "à exporter"
        typer.echo(
            f"Erreur : aucun extrait {whose} dans cette base, et {out / EXPORT_FILES[0]} "
            f"en a {before} : rien n'est réécrit (--annotateur pour un autre nom, --force pour "
            "vider l'export)",
            err=True,
        )
        raise typer.Exit(1)
    counts = export_annotations(con, names, out)
    typer.echo(
        f"{counts['extraits_annotes.csv']} extraits écoutés, "
        f"{counts['intervalles_annotes.csv']} fenêtres, "
        f"{counts['reannotations.csv']} extraits réécoutés : {out}"
    )


@app.command("import-labels")
def import_labels(
    ctx: typer.Context,
    dossier: Annotated[
        Path | None,
        typer.Option(help="Dossier des CSV (défaut : annotations/ du dossier du détecteur)."),
    ] = None,
) -> None:
    """Recharge dans la base de cette machine les annotations exportées ailleurs : celles
    d'`export-labels` (poussées dans annotations/), et les CSV qu'un autre annotateur envoie
    par mail (« Benoît_reponses.json » du poste empaqueté, ou « Benoît_extraits_annotes.csv »…
    du poste Streamlit ; les déposer dans annotations/). Le poste d'annotation reprend alors là
    où l'écoute s'était arrêtée et montre les intervalles de chacun.
    Un nom encore inconnu rejoint la liste des annotateurs du détecteur (`annotateurs.txt` de
    son dossier d'annotations), une étiquette ajoutée (`custom_…`) ses étiquettes
    (`etiquettes.json`, même dossier).
    Sans doublon : on peut relancer après chaque `git pull`."""
    cfg = _cfg(ctx)
    folder = dossier or detecteurs.annotations_dir()
    report = import_annotations(connect(_annotation_db(cfg)), folder)
    # Liste des annotateurs et étiquettes du détecteur : ceux de son dossier d'annotations, même
    # dossier pour tous (Blanci compris), même si `--dossier` lit ailleurs.
    own = detecteurs.annotations_dir()
    for line in register_imported(report["annotators"], imported_label_codes(folder), own):
        typer.echo(line)
    _echo_import(report)


def _default_annotators(option: str, con: sqlite3.Connection, empty_ok: bool = False) -> list[str]:
    """Annotateur par défaut (`workbench.default_annotators` : liste du détecteur, sinon seul
    annotateur de la base) : dit lequel est pris et d'où ; sinon l'option est obligatoire
    (code 2). `empty_ok` (export-labels) : ni liste ni annotation dans la base, aucun nom
    (export vide, en-têtes seuls ; un export qui a des lignes reste protégé)."""
    path = detecteurs.annotations_dir() / "annotateurs.txt"
    listed, present = read_annotators(path), base_annotators(con)
    if empty_ok and not listed and not present:
        typer.echo("aucune annotation dans cette base ni annotateurs.txt : export vide")
        return []
    try:
        names = default_annotators(path, present)
    except ValueError as error:
        raise typer.BadParameter(str(error), param_hint=option) from error
    origin = "premier de annotateurs.txt" if listed else "seul annotateur de la base"
    typer.echo(f"annotateur : {names[0]} ({origin} ; {option} pour un autre)")
    return names


def _csv_rows(path: Path) -> int:
    """Lignes de données d'un CSV (0 s'il manque ou n'a que son en-tête)."""
    if not path.is_file():
        return 0
    try:
        return len(pd.read_csv(path))
    except pd.errors.EmptyDataError:
        return 0


def _db(cfg: dict[str, Any], create: bool = False) -> sqlite3.Connection:
    """Base du détecteur (`paths.db`) ouverte en écriture, pour toutes les commandes (S15 de
    l'audit de portabilité). Absente : la commande s'arrête sur le message de
    `workbench.require_database` (disque de la base débranché, ou inventaire pas encore fait),
    code 1, au lieu de créer une base vide et de répondre « 0 » ; `create` (ingest, anuraset
    prepare et campaign, demandés explicitement) la crée avec ses dossiers, comme avant, sauf
    sur un lecteur absent (lettre de disque débranché) et, hors du banc AnuraSet, sur un disque
    non branché au sens de `pipeline.open_database` (base déclarée hors du dossier du
    détecteur, dans un dossier absent : `pipeline._unplugged`, la règle de `pipeline
    inventaire` ; relecture du lot 12a). Le banc garde sa base au data/ du dépôt, absent d'un
    clone neuf : il le crée. Un chemin illisible : message, code 1, pas de trace."""
    from kit.pipeline import _unplugged

    path = config_path(cfg, "db")
    if create and not path.exists() and path.anchor and not Path(path.anchor).exists():
        typer.echo(
            f"Erreur : base {path} (paths.db) sur le lecteur {path.anchor}, absent : disque de "
            "données branché ?",
            err=True,
        )
        raise typer.Exit(1)
    if create and not path.exists() and "anuraset" not in cfg and _unplugged(cfg):
        typer.echo(
            f"Erreur : base {path} (paths.db) déclarée hors du dossier du détecteur, dans un "
            f"dossier absent ({path.parent}) : disque de données branché ? Rien n'est créé ; "
            "pour une base neuve à cet endroit, créer d'abord le dossier.",
            err=True,
        )
        raise typer.Exit(1)
    try:
        return connect(path if create else _annotation_db(cfg))
    except (OSError, sqlite3.Error) as error:
        typer.echo(f"Erreur : base {path} (paths.db) illisible : {error}", err=True)
        raise typer.Exit(1) from error


def _annotation_db(cfg: dict[str, Any]) -> Path:
    """Base du détecteur pour les commandes du poste (annotate, export-labels, import-labels,
    paquet) : `workbench.require_database`. Un détecteur sans base (inventaire pas encore fait,
    disque de la base débranché) arrête la commande sur un message clair, code 1, au lieu
    d'ouvrir une base vide."""
    from kit.annotation.workbench import require_database

    try:
        return require_database(cfg)
    except FileNotFoundError as error:
        typer.echo(f"Erreur : {error}", err=True)
        raise typer.Exit(1) from error


def _echo_import(report: dict) -> None:
    typer.echo(
        f"{report['spans']} extraits ({report['intervals']} fenêtres) importés ; "
        f"{report['already']} déjà dans la base"
    )
    if report["unknown"]:
        typer.echo(
            f"  {report['unknown']} lignes sautées : enregistrement absent de cette base "
            "(kit <détecteur> ingest d'abord)"
        )
    for line in import_warnings(report):
        typer.echo(f"  {line}")


@app.command("paquet")
def package(
    ctx: typer.Context,
    nom: Annotated[str, typer.Argument(help="Nom du paquet (dossier, .zip et file d'écoute).")],
    file: Annotated[
        list[str],
        typer.Option(help="File(s) d'écoute de paths.queues (nom du dossier) ou CSV de candidats."),
    ],
    intervalle: Annotated[
        str | None,
        typer.Option(
            help="Seulement les extraits dont notre dernier envoi a un intervalle de "
            "ce label (ex. <code>_uncertain pour une cible douteuse)."
        ),
    ] = None,
    de: Annotated[
        str | None,
        typer.Option(
            help="Qui envoie (nom affiché dans le poste). Défaut : le premier de annotateurs.txt "
            "du détecteur, sinon le seul annotateur de la base."
        ),
    ] = None,
    message: Annotated[str, typer.Option(help="Mot pour l'encadrant, en tête du LISEZ-MOI.")] = "",
    dossier: Annotated[
        Path | None, typer.Option(help="Dossier de sortie (défaut : paths.exports/paquets).")
    ] = None,
    projet: Annotated[
        str | None,
        typer.Option(
            help="Projet du poste d'où viennent les files (dossier de annotations/projets/) : "
            "files cherchées dans ses files d'écoute, ses étiquettes ajoutées et ses qualités "
            "dans le paquet. Défaut : le projet de départ."
        ),
    ] = None,
    taille_max: Annotated[
        float | None,
        typer.Option(
            min=1,
            help="Plafond de la taille estimée du .zip, en Mo : au-delà, rien n'est écrit. "
            "Défaut : selection.max_package_mb.",
        ),
    ] = None,
) -> None:
    """Paquet d'écoute à envoyer à un encadrant sans GitHub ni disques : le poste, une file
    d'écoute, l'audio de ses extraits et nos intervalles, ouvert d'un double-clic
    (`annotation/paquet.py`). Ses réponses reviennent par mail (`kit <détecteur> import-labels`).
    La taille estimée est dite avant l'écriture ; au-delà du plafond (`--taille-max`), code 1."""
    from kit.annotation import projets
    from kit.annotation.bandeau import header_taxa
    from kit.annotation.paquet import (
        build_package,
        estimated_size,
        extracts_with_label,
        listened_extracts,
        max_package_mb,
    )
    from kit.annotation.selection import queue_dir
    from kit.annotation.workbench import max_extract_s, project_targets

    cfg = _cfg(ctx)
    try:  # une limite mal écrite s'arrête ici, avant la lecture de la file
        max_extract_s(cfg)
        limit = max_package_mb(cfg) if taille_max is None else taille_max
    except ValueError as error:
        raise typer.BadParameter(str(error)) from error
    labels_file, queues = None, queue_dir(cfg)
    if projet is not None and projet != projets.DEFAULT_PROJECT:
        if projet not in projets.list_projects():
            known = ", ".join(projets.list_projects()[1:]) or "aucun"
            raise typer.BadParameter(f"projet inconnu : {projet} (projets : {known})")
        labels_file = projets.labels_file(projet)
        queues = projets.project_dir(projet) / projets.QUEUES_NAME
    con = connect(_annotation_db(cfg))
    if de is None:
        authors = _default_annotators("--de", con)
        de = authors[0]
    else:
        authors = list(MY_NAMES) if de in MY_NAMES else [de]
    paths = [Path(f) if f.endswith(".csv") else queues / f / "candidats.csv" for f in file]
    queue = pd.concat([pd.read_csv(p) for p in paths], ignore_index=True)
    queue = queue.drop_duplicates(["recording_id", "offset_s", "dur_s"]).reset_index(drop=True)
    # L'extrait écouté de chaque candidat, le même qu'au poste (S19) : l'enregistrement entier
    # (jusqu'à selection.max_extract_s) hors file « plan ».
    queue = listened_extracts(con, cfg, queue)
    if intervalle:
        queue = extracts_with_label(con, queue, intervalle, authors, cfg)
    if queue.empty:
        raise typer.BadParameter("aucun extrait à envoyer")
    # La taille avant d'écrire : un candidat hors file « plan » part avec son enregistrement
    # entier, ≈ 40 fois l'audio du candidat seul à 120 s (S18, S19).
    size = estimated_size(con, queue)
    typer.echo(
        f"{len(queue)} extraits, {size['audio_s'] / 60:.0f} min d'audio ; taille estimée : "
        f".zip ≈ {size['zip_mb']:.0f} Mo, dossier à côté ≈ {size['folder_mb']:.0f} Mo"
        + (
            f" (sans {size['unknown']} extraits à fréquence ou pistes inconnues en base)"
            if size["unknown"]
            else ""
        )
    )
    if limit is not None and size["zip_mb"] > limit:
        typer.echo(
            f"Erreur : paquet estimé à {size['zip_mb']:.0f} Mo, au-delà du plafond de "
            f"{limit:.0f} Mo ; rien n'est écrit. Réduire la file (moins de candidats, "
            "--intervalle, plusieurs paquets), ou relever le plafond : --taille-max "
            f"{math.ceil(size['zip_mb'])} (ou selection.max_package_mb du détecteur).",
            err=True,
        )
        raise typer.Exit(1)
    out = dossier or config_path(cfg, "exports") / "paquets"
    # Cibles que cherche le projet des files (S37), comme au poste.
    taxa = header_taxa(projets.header_dir(projet or projets.DEFAULT_PROJECT))
    archive = build_package(con, cfg, queue, nom, de, out, message, labels_file,
                            project_targets(taxa, labels_file))  # fmt: skip
    typer.echo(
        f"{len(queue)} extraits ; paquet : {archive} ({archive.stat().st_size / 1e6:.0f} Mo)"
    )


@app.command("check-grid")
def check_grid(ctx: typer.Context) -> None:
    """Vérifie que chaque grille garde entières les notes des annotations positives (la plus
    longue note des cibles du détecteur, `note_max_s` de leurs réglages du signal) : fenêtres
    positives de l'ancienne table `labels`, et intervalles de cible valables tracés au poste ou
    importés (`current_intervals`). Un intervalle plus long que la fenêtre n'y tient jamais
    entier (une averse, un chœur) : compté à part, il est positif par recouvrement."""
    cfg = _cfg(ctx)
    note_s = max(signal_of(cfg, t)["note_max_s"] for t in TARGET_CODES)
    con = _db(cfg)
    rows = con.execute(
        f"""SELECT DISTINCT w.window_id, w.offset_s, w.dur_s, r.duration_s
            FROM labels l JOIN windows w USING (window_id) JOIN recordings r USING (recording_id)
            WHERE l.label IN ({", ".join("?" * len(POSITIVE_LABELS))})""",
        POSITIVE_LABELS,
    ).fetchall()
    found = [(r["window_id"], r["offset_s"], r["offset_s"] + r["dur_s"], r["duration_s"])
             for r in rows]  # fmt: skip
    valid = current_intervals(*load_spans(con))
    valid = valid[valid["label"].isin(POSITIVE_LABELS)]
    durations = dict(con.execute("SELECT recording_id, duration_s FROM recordings").fetchall())
    found += [
        (f"{rid}:{a:.2f}-{b:.2f}", a, b, durations.get(rid) or b)
        for rid, a, b in zip(valid["recording_id"], valid["start_s"], valid["end_s"], strict=True)
    ]
    typer.echo(
        f"{len(rows)} fenêtres positives annotées (table labels, d'avant le poste) ; "
        f"{len(valid)} intervalles de cible valables (poste, imports)"
    )
    for name, grid in cfg["grids"].items():
        window_s, hop_s = grid["window_s"], grid["hop_s"]
        guaranteed = hop_s <= max_hop_without_cut(window_s, note_s) + 1e-9
        longer = [a for a in found if a[2] - a[1] > window_s + 1e-6]
        fit = [a for a in found if a[2] - a[1] <= window_s + 1e-6]
        uncovered = [
            key
            for key, start, end, duration in fit
            if not containing_windows(start, end, window_grid(duration, window_s, hop_s))
        ]
        typer.echo(
            f"  {name} ({window_s} s / {hop_s} s) : note de {note_s} s jamais coupée : "
            f"{'oui' if guaranteed else 'NON'} ; annotations hors de toute fenêtre : "
            f"{len(uncovered)}/{len(fit)}"
            + (
                f" ; {len(longer)} plus longues que la fenêtre (positives par recouvrement)"
                if longer
                else ""
            )  # fmt: skip
        )
        for key in uncovered[:10]:
            typer.echo(f"    - {key}")


@app.command()
def embed(
    ctx: typer.Context,
    encoder: Annotated[str, typer.Option(help="Nom dans encoders.models ou paquet ONNX.")],
    dataset: Annotated[
        str | None, typer.Option(help="Restreindre à un jeu (dossier de premier niveau d'audio).")
    ] = None,
    site: Annotated[str | None, typer.Option(help="Restreindre à un site.")] = None,
    peak_hours: Annotated[
        bool, typer.Option(help="Ne traiter que les heures de pic locales (peak_hours_local).")
    ] = False,
    batch: Annotated[
        int | None,
        typer.Option(help="Défaut : batch_size du modèle, sinon encoders.batch_size."),
    ] = None,
    subset: Annotated[
        str | None,
        typer.Option(help="« benchmark » : enregistrements annotés seulement."),
    ] = None,
    qc: Annotated[
        bool | None,
        typer.Option(
            "--qc/--no-qc",
            help="Contrôle audio au passage des enregistrements qui ne l'ont pas eu "
            "(défaut : qc.during_embed).",
        ),
    ] = None,
    overlap: Annotated[
        float | None,
        typer.Option(
            help="Chevauchement des fenêtres, 0 (jointives) à 0,99 (maximal). "
            "Défaut : encoders.overlap. Hors 0,5, stock séparé <encodeur>@o<%>."
        ),
    ] = None,
    upstream: Annotated[
        str | None,
        typer.Option(
            help="Traitement du signal en amont : fonctionnalités actives (bandpass, denoise, "
            "band_energy, band_contrast, notes, rhythm) ou « none ». Défaut : celles activées "
            "dans signal_processing.upstream, si signal_processing.position contient upstream."
        ),
    ] = None,
    recordings_file: Annotated[
        Path | None,
        typer.Option(
            "--recordings",
            help="CSV à colonne recording_id : n'encoder que ces enregistrements (parmi ceux "
            "que gardent les drapeaux), ex. une file de `scripts/encodage/file_pistes.py`.",
        ),
    ] = None,
    embeddings: Annotated[
        Path | None,
        typer.Option(help="Dossier des stocks (défaut : paths.embeddings)."),
    ] = None,
    logits_only: Annotated[
        bool,
        typer.Option(
            "--logits-only",
            help="Compléter les logits des logit_classes (encoders.models) pour les "
            "enregistrements déjà dans le stock qui ne les ont pas ; les embeddings ne sont ni "
            "refaits ni réécrits. Coûte un encodage de ces enregistrements.",
        ),
    ] = False,
) -> None:
    """Extraction des embeddings → stock Parquet. Reprenable : ce qui est fait est sauté.

    Avec le contrôle audio (défaut), un enregistrement jamais contrôlé l'est sur l'audio déjà
    lu ; silencieux ou au son étouffé, il n'est pas encodé (sauf s'il contient un positif).
    La piste lue suit `audio.channel` et `audio.channel_rules` ; un stock qui contient des
    enregistrements encodés sur une autre piste que celle de la règle est refusé
    (`kit <détecteur> pistes`). `--logits-only` : une classe ajoutée à logit_classes après
    l'encodage est complétée pour les enregistrements déjà faits.
    """
    cfg = _cfg(ctx)
    if batch:  # l'option l'emporte sur le lot de la config, global ou propre au modèle
        cfg["encoders"]["batch_size"] = batch
        spec = cfg["encoders"]["models"].get(encoder) or {}
        spec.pop("batch_size", None)
        if spec.get("openvino"):
            spec["openvino"]["batch_size"] = batch
    overlap = overlap_from_cfg(cfg) if overlap is None else overlap
    con = _db(cfg)
    recordings = select_recordings(
        con,
        dataset=dataset,
        site=site,
        peak_hours=cfg["peak_hours_local"] if peak_hours else None,
        utc_offset_h=cfg["recorder"]["filename_utc_offset_h"],
        dataset_offsets=dataset_offsets(cfg),
        exclude_flags=excluding_flags(cfg),
    )
    if subset == "benchmark":
        wanted = benchmark_subset(con, cfg)
        recordings = recordings[recordings["recording_id"].isin(wanted["recording_id"])]
    elif subset is not None:
        raise typer.BadParameter("attendu : benchmark", param_hint="--subset")
    if recordings_file is not None:
        wanted = set(pd.read_csv(recordings_file, dtype=str)["recording_id"])
        recordings = recordings[recordings["recording_id"].isin(wanted)]
        typer.echo(
            f"{recordings_file.name} : {len(wanted)} enregistrements, {len(recordings)} gardés "
            "par les drapeaux et les filtres"
        )
    if recordings.empty:
        typer.echo("aucun enregistrement retenu par ces filtres")
        raise typer.Exit(1)
    typer.echo(f"{len(recordings)} enregistrements à traiter avec {encoder}")
    dropped = excluded_counts(con, excluding_flags(cfg))
    if dropped:  # S82 : retirés avant l'encodage par les drapeaux du détecteur, dits
        typer.echo(
            "écartés par les drapeaux (qc.exclude), jamais encodés : "
            + ", ".join(f"{k} {n}" for k, n in dropped.items())
        )
    chain = upstream_chain(cfg, upstream)
    model = get_encoder(encoder, cfg, chain)
    if logits_only and not getattr(model, "logit_names", None):
        raise typer.BadParameter(
            f"encoders.models.{encoder} n'a pas de logit_classes", param_hint="--logits-only"
        )
    durations = pd.to_numeric(recordings["duration_s"], errors="coerce").dropna()
    if len(durations):  # D18 : durée médiane des enregistrements à traiter
        _echo_grid(model.window_s, overlap, round(float(durations.median()), 2), median=True)
    else:
        _echo_grid(model.window_s, overlap)
    for warning in band_warnings(con, cfg, getattr(model, "sample_rate", None)):  # S86
        typer.echo(f"attention : {warning}")
    if chain.active:
        gates = [f"{g} ≥ {v:g}" for g, v in chain.gates.items()]
        typer.echo("traitement du signal en amont : " + ", ".join([*chain.transforms, *gates]))
    check_qc = cfg["qc"].get("during_embed", True) if qc is None else qc
    from kit.embedding.embed import PartitionPathError
    from kit.embedding.store import StockBusy

    try:
        report = embed_recordings(
            con,
            model,
            recordings,
            config_path(cfg, "raw"),
            embeddings or config_path(cfg, "embeddings"),
            overlap=overlap,
            channel=cfg["audio"]["channel"],
            qc_thresholds=cfg["qc"] if check_qc else None,
            channel_thresholds=cfg["qc"],  # F62 : piste choisie aux seuils du détecteur
            gates=chain,
            resample=cfg["encoders"].get("resample", "recording"),
            renamed=cfg["audio"].get("renamed"),
            rules=cfg["audio"].get("channel_rules"),
            logits_only=logits_only,
        )
    except (StockBusy, PartitionPathError) as error:  # S96, B32, B33 : un message, code 1
        typer.echo(f"ÉCHEC : {error}", err=True)
        raise typer.Exit(1) from error
    except RuntimeError as error:  # audio absent : un message ; une panne d'encodeur : sa trace
        if not any(text in str(error) for text in AUDIO_GONE):
            raise
        typer.echo(f"ÉCHEC : {error}", err=True)
        raise typer.Exit(1) from error
    lost = getattr(report, "not_found", 0)  # compris dans `errors`
    unread = f"{report.errors - lost} illisibles" + (f", {lost} introuvables" if lost else "")
    if report.qc_checked:
        typer.echo(
            f"contrôle audio : {report.qc_checked} enregistrements, {report.qc_excluded} écartés "
            "(silencieux ; son étouffé : carte CUSUM en fin de passage)"
        )
    if report.gated:
        typer.echo(f"portes : {report.gated} fenêtres arrêtées (non encodées, score minimal)")
    if report.beyond_band:  # B37
        typer.echo(
            f"passe-bande en amont : {report.beyond_band} enregistrements écartés, f_e trop "
            f"basse pour la bande (borne basse au-dessus de f_e / 2) : "
            f"{', '.join(report.beyond_examples)}"
            + (" …" if report.beyond_band > len(report.beyond_examples) else "")
        )
    if report.no_site:  # S71
        typer.echo(
            f"sans jeu ou sans site : {report.no_site} enregistrements jamais encodés : "
            f"{', '.join(report.no_site_examples)}"
            + (" …" if report.no_site > len(report.no_site_examples) else "")
            + " ; les réinventorier (kit <détecteur> ingest --force)"
        )
    if report.elsewhere:  # S92
        typer.echo(
            f"déjà encodés sous un autre mois ou site (inventaire refait depuis) : "
            f"{report.elsewhere} enregistrements, gardés où ils sont, pas réencodés : "
            f"{', '.join(report.elsewhere_examples)}"
            + (" …" if report.elsewhere > len(report.elsewhere_examples) else "")
        )
    _say_outside_raw(report.outside_raw)  # S95
    if logits_only:
        typer.echo(
            f"{report.encoder_id} : logits complétés pour {report.logits_filled} enregistrements "
            f"du stock ({unread}) ; embeddings inchangés"
        )
    else:
        typer.echo(
            f"{report.encoder_id} : {report.recordings} encodés, {report.skipped} déjà faits, "
            f"{unread} ; {report.windows} fenêtres, "
            f"{report.windows_per_s:.1f} fenêtres/s (×{report.realtime_factor:.0f} temps réel)"
        )
    if report.ahead < 2 and report.recordings + report.memory:  # B9 : longs fichiers
        typer.echo(
            f"lecture d'avance réduite à {report.ahead} enregistrement(s) : fichiers longs "
            "(mémoire tenue à la fois bornée, embed.AHEAD_BUDGET)"
        )
    for name, n in report.logits_missing.items():  # S112
        typer.echo(
            f"attention : logit {name} absent de {n} enregistrements déjà dans le stock "
            f"{report.encoder_id} (encodés avant l'ajout de la classe à logit_classes) : la "
            "reprise ne les réencode pas ; seuls les nouveaux en ont. Pour l'avoir partout : "
            "la même commande avec --logits-only (le coût d'un encodage de ces enregistrements)"
        )
    if report.memory:  # B9 : pas « illisible », et pas sauté sans le dire
        typer.echo(
            f"ÉCHEC : mémoire insuffisante pour {report.memory} enregistrements, non encodés : "
            f"{', '.join(report.memory_examples)}"
            + (" …" if report.memory > len(report.memory_examples) else "")
            + " ; fermer d'autres programmes, ou les découper en fichiers plus courts",
            err=True,
        )
        raise typer.Exit(1)
    if report.missing_track:
        # S67 : ni illisibles ni déjà signalés : la piste réglée manque à ces fichiers
        typer.echo(
            f"ÉCHEC : {report.missing_track} enregistrements n'ont pas la piste à lire "
            f"(audio.channel, audio.channel_rules ou piste écoutée), non encodés : "
            f"{', '.join(report.missing_examples)}"
            + (" …" if report.missing_track > len(report.missing_examples) else "")
            + " ; régler leur piste par une règle (audio.channel_rules, par micro)",
            err=True,
        )
        raise typer.Exit(1)


def _stock_dir(root: Path, name: str) -> Path:
    """Dossier du stock : `name` tel quel (« birdnet-bacpipe1.3.5 ») ou le seul stock
    `<name>-<version>` de l'encodeur, sans chevauchement ni portes (« birdnet »)."""
    if (Path(root) / name).is_dir():
        return Path(root) / name
    found = [
        d
        for d in sorted(Path(root).glob(f"{name}-*"))
        if d.is_dir() and "@" not in d.name and "+" not in d.name
    ]
    if len(found) != 1:
        names = ", ".join(d.name for d in found) or "aucun"
        raise typer.BadParameter(f"{name} : stock introuvable sous {root} ({names})")
    return found[0]


@app.command()
def pistes(
    ctx: typer.Context,
    encoder: Annotated[
        str, typer.Option(help="Stocks, ex. « birdnet,birdnet_v3 » ou « perch_v2-bacpipe1.3.5 ».")
    ],
    embeddings: Annotated[
        Path | None, typer.Option(help="Dossier des stocks (défaut : paths.embeddings).")
    ] = None,
    apply: Annotated[
        bool, typer.Option("--apply", help="Retirer (sans cette option : montrer seulement).")
    ] = False,
) -> None:
    """Enregistrements d'un stock encodés sur une autre piste que celle de la règle.

    La piste de la règle : pour un enregistrement annoté, la piste écoutée (intervalles
    des cibles, sinon dernier envoi) ; pour le reste, `audio.channel`, `audio.channel_rules`
    (micro sourd, gain inversé), puis le repli du son étouffé (n° 203). Sans `--apply`, montre
    par partition ce qui serait retiré et écrit la liste sous paths.reports/pistes/. Avec
    `--apply`, retire ces fenêtres du
    stock (partition réécrite d'un bloc) : la reprise de `kit <détecteur> embed` les réencode. Les
    fenêtres retirées sont gardées dans <stocks>/_mis_de_cote/<stock>_pistes_<aaaammjj>/ (mêmes
    partitions, avec retrait.csv), pour comparer les scores sur les anciens et les nouveaux
    embeddings. La table windows n'est pas touchée (même fenêtre pour toute piste, labels
    attachés).
    """
    from datetime import date

    from kit.embedding.channels import (
        archive_store,
        channel_plan,
        channel_rules,
        drop_recordings,
        listening_warnings,
    )
    from kit.embedding.store import EmbeddingStore

    cfg = _cfg(ctx)
    con = _db(cfg)
    root = embeddings or config_path(cfg, "embeddings")
    rules = channel_rules(cfg["audio"].get("channel_rules"))
    out_dir = config_path(cfg, "reports") / "pistes"
    for warning in listening_warnings(con, cfg["qc"]):  # S65, S70
        typer.echo(f"attention : {warning}")
    for name in _split(encoder):
        directory = _stock_dir(root, name)
        store = EmbeddingStore(root, directory.name)
        plan = channel_plan(con, store, cfg["audio"]["channel"], rules, thresholds=cfg["qc"])
        stale = plan[plan["stale"]]
        typer.echo(
            f"{store.encoder_id} ({directory}) : {plan['recording_id'].nunique()} enregistrements, "
            f"{len(stale)} à retirer ({int(stale['windows'].sum())} fenêtres)"
        )
        if stale.empty:
            continue
        by = stale.groupby(["encoded", "expected"]).size()
        for (was, now), n in by.items():
            typer.echo(f"  piste {was} → piste {now} : {n} enregistrements")
        parts = stale.groupby(["dataset", "site", "month"]).agg(
            recordings=("recording_id", "nunique"), windows=("windows", "sum")
        )
        for (dataset, site, month), row in parts.iterrows():
            typer.echo(
                f"  {dataset}/{site}/{month}.parquet : {row.recordings} enregistrements, "
                f"{row.windows} fenêtres"
            )
        out_dir.mkdir(parents=True, exist_ok=True)
        listing = out_dir / f"{store.encoder_id}.csv"
        stale.drop(columns=["stale"]).to_csv(listing, index=False)
        typer.echo(f"  liste : {listing}")
        if apply:
            keep = archive_store(store, f"{date.today():%Y%m%d}")
            done = drop_recordings(con, store, stale, keep)
            typer.echo(
                f"  retiré : {int(done['windows'].sum())} fenêtres de "
                f"{int(done['recordings'].sum())} enregistrements, {len(done)} partitions ; "
                f"gardées dans {keep.directory}"
            )
    if not apply:
        typer.echo("rien n'a été retiré (--apply pour retirer)")


@app.command()
def heads(
    ctx: typer.Context,
    encoder: Annotated[str, typer.Option(help="Stock d'encodeur (identifiant).")],
    methods: Annotated[
        str | None,
        typer.Option(
            help="Têtes à comparer (défaut : toutes celles que l'encodeur permet, liste d'avant "
            "le template), séparées par des virgules, ou un groupe : classiques (logistique et "
            "les 15 têtes scikit-learn du template), toutes (les têtes du registre sans jetons, "
            "26 avec torch), losses, neighbors. Avec "
            "Holm sur M comparaisons, benchmark.n_boot ≥ 2M/α au strict minimum (600 pour "
            "classiques, 1 000 pour toutes : un seul tirage contraire y fait perdre l'écart) ; "
            "viser ≈ 10 × 2M/α (6 000, 10 000)."
        ),
    ] = None,
    site: Annotated[str | None, typer.Option(help="Restreindre à un site.")] = None,
    cible: Annotated[
        str | None,
        typer.Option(
            help="Cible du détecteur (son cibles.yaml). Sans : chaque cible, l'une après l'autre."
        ),
    ] = None,
) -> None:
    """Benchmark des têtes (DECISIONS n° 92) : recherche par l'exemple, prototypes, kNN, linear
    probe (et ses poolings), attentive, cascade, têtes du registre ; mêmes fenêtres, mêmes
    folds, une cible à la fois. Rapports `tetes_<stock>[_<cible>]` sous paths.reports
    (`pipeline.head_benchmark_report`)."""
    cfg = _cfg(ctx)
    con = _db(cfg)

    def one(target: str) -> None:
        _, _, lines = head_benchmark_report(
            con, cfg, encoder, _split(methods) or None, {"site": site} if site else None, target
        )
        for line in lines:
            typer.echo(line)

    _learning(_per_target, cible, one)  # S43


def _ap_line(row: dict) -> str:
    """« AP 0,612 [lo ; hi] ; par fold 0,590 ; avant recalibration 0,480 » (n° 133, 135) :
    `pipeline.ap_line`."""
    return ap_line(row)


@app.command("heads-curve")
def heads_curve(
    ctx: typer.Context,
    encoder: Annotated[str, typer.Option(help="Stock d'encodeur (identifiant).")],
    methods: Annotated[
        str | None, typer.Option(help="Têtes (défaut : head.curve.methods).")
    ] = None,
    k: Annotated[str | None, typer.Option(help="Valeurs de k, ex. « 0,1,2,5,10 ».")] = None,
    repeats: Annotated[int | None, typer.Option(help="Tirages par point ou site jugé.")] = None,
    by: Annotated[
        str | None, typer.Option(help="Point ou site jugé : point (point d'écoute) ou site.")
    ] = None,
    cible: Annotated[
        str | None,
        typer.Option(
            help="Cible du détecteur (son cibles.yaml). Sans : chaque cible, l'une après l'autre."
        ),
    ] = None,
) -> None:
    """Courbe selon le nombre d'annotations de l'unité jugée (point ou site, `--by`) : le
    prototype différentiel fait-il mieux que le linear probe sur une unité peu annotée ? Une
    cible à la fois."""
    from kit.evaluation.benchmark import to_markdown
    from kit.evaluation.head_benchmark import (
        EXACT_UNITS,
        annotation_curve,
        curve_k_note,
        curve_reach_note,
        plot_curve,
    )

    cfg = _cfg(ctx)
    con = _db(cfg)

    def one(target: str) -> None:
        out = annotation_curve(
            con, cfg, encoder, _split(methods) or None, [int(v) for v in _split(k)] or None,
            repeats, by, target=target,
        )  # fmt: skip
        reports = config_path(cfg, "reports")
        reports.mkdir(parents=True, exist_ok=True)
        stem = f"courbe_annotations_{encoder}{target_part(target, '_')}".replace(":", "_")
        for name, table in out.items():
            table.to_csv(reports / f"{stem}_{name}.csv", index=False)
        about = f" (cible {target})" if len(TARGET_CODES) > 1 else ""
        unit = out["summary"].attrs.get("by", "point")  # X14 : l'unité réelle, pas « site »
        note = curve_k_note(out["summary"])  # X10 : k sautés ou jugés sur une partie des unités
        reach = curve_reach_note(out["gaps"])  # X7 : trop peu d'unités pour un « * »
        text = [
            f"# Courbe selon le nombre d'annotations de l'unité jugée ({unit}) : {encoder}{about}",
            "",
            "## AP moyenne par tête et par k",
            "",
            to_markdown(out["summary"]),
            "",
            *([note, ""] if note else []),
            "## Écart à la référence (apparié par point ou site jugé et tirage)",
            "",
            "Intervalle : tirage avec remise des unités, descriptif. « Significatif » : test de "
            f"permutation des signes des écarts par unité (exact jusqu'à {EXACT_UNITS} unités, "
            "signes tirés au hasard au-delà), corrigé de Holm sur toutes les (tête, k) "
            "(`p_holm` < 0,05) ; jamais sous 6 unités.",
            "",
            *([reach, ""] if reach else []),
            to_markdown(out["gaps"]),
            "",
        ]
        if plot_curve(out["summary"], reports / f"{stem}.png"):
            text += [f"![courbe]({stem}.png)", ""]
        (reports / f"{stem}.md").write_text("\n".join(text), encoding="utf-8")
        for row in out["gaps"].itertuples():
            mark = " *" if row.significant else ""
            typer.echo(
                f"  k={row.k:<3} {row.head:<18} − {row.reference} : {row.gap:+.3f} "
                f"[{row.lo:+.3f} ; {row.hi:+.3f}]{mark}"
            )
        for line in filter(None, (note, reach)):
            typer.echo(line)
        typer.echo(f"rapport : {reports / (stem + '.md')}")

    _learning(_per_target, cible, one)  # S43, D20


def upstream_chain(cfg: dict, override: str | None) -> Upstream:
    """Fonctionnalités amont d'une commande : l'option `--upstream` si elle est donnée, sinon
    celles activées dans `signal_processing.upstream` quand `signal_processing.position` contient
    upstream."""
    if override is not None:
        return upstream_from_cfg(cfg, override)
    position = (cfg.get("signal_processing", {}) or {}).get("position") or []
    return upstream_from_cfg(cfg) if "upstream" in position else Upstream()


@app.command("upstream-bench")
def upstream_bench_command(
    ctx: typer.Context,
    encoder: Annotated[
        str | None,
        typer.Option(help="Stock d'encodeur : AP après la porte. Sans : fenêtres des baselines."),
    ] = None,
    upstream: Annotated[
        str | None,
        typer.Option(
            help="Portes de la combinaison à comparer (défaut : signal_processing.upstream)."
        ),
    ] = None,
    cible: Annotated[
        str | None,
        typer.Option(
            help="Cible du détecteur (son cibles.yaml). Sans : chaque cible, l'une après l'autre."
        ),
    ] = None,
) -> None:
    """Banc d'essai des portes du traitement du signal en amont (DECISIONS n° 90, 103) : fenêtres
    arrêtées contre positifs perdus, porte par porte et seuil par seuil, une cible à la fois.
    Lit l'audio (lecture seule)."""
    from kit.evaluation.benchmark import to_markdown
    from kit.evaluation.evaluate import few_units_note

    cfg = _cfg(ctx)
    con = _db(cfg)
    chain = upstream_from_cfg(cfg, upstream)

    def one(cible: str) -> None:
        out = _learning(upstream_bench, con, cfg, encoder, chain, cible)  # X50 : fichier absent
        reports = config_path(cfg, "reports") / "upstream"
        reports.mkdir(parents=True, exist_ok=True)
        stem = f"banc_{encoder or 'baselines'}{target_part(cible, '_')}".replace(":", "_")
        text = ["# Banc d'essai des portes (module de traitement du signal en amont)", ""]
        sweep = out["sweep"]
        if {"band_energy", "band_contrast"} & set(sweep.get("gate", ())):  # S6
            text += brief_note_lines(
                sweep.attrs.get("note_max_s"), sweep.attrs.get("window_s"), gates=True
            )
        if len(TARGET_CODES) > 1:  # X8 : deux portes différentes, à dire
            text += [
                f"Cible {cible}. Balayage (`sweep`) : chaque porte jugée avec les seuls réglages "
                f"du signal de {cible}. Comparaison (`comparison`) : la porte du stock, qu'une "
                "fenêtre passe dès qu'elle la passe pour une des cibles, comme à l'encodage.",
                "",
            ]
        for name, table in out.items():
            table.to_csv(reports / f"{stem}_{name}.csv", index=False)
            text += [f"## {name}", "", to_markdown(table), ""]
        few = few_units_note(out.get("comparison", pd.DataFrame()))  # X9
        if few:
            text += [few, ""]
            typer.echo(few)
        (reports / f"{stem}.md").write_text("\n".join(text), encoding="utf-8")
        for row in sweep.itertuples():
            typer.echo(
                f"  {row.gate:<14} ≥ {row.threshold:<5g} négatifs arrêtés {row.neg_stopped:6.1%}"
                f"  rappel plafond {row.recall_ceiling:6.1%}"
            )
        typer.echo(f"rapport : {reports / (stem + '.md')}")

    _per_target(cible, one)  # X12 : sans --cible, chaque cible (avant : trace ValueError)


def _echo_grid(
    window_s: float, overlap: float, duration_s: float = 120.0, median: bool = False
) -> None:
    """Pas, chevauchement effectif et volume de la grille, comparés à la demi-fenêtre, pour un
    enregistrement de `duration_s` ; `median` : c'est la durée médiane des enregistrements à
    traiter (D18 de l'audit de portabilité : des clips de 4 s n'ont pas les 79 fenêtres d'un
    enregistrement de 120 s)."""
    window_s = round(window_s, 2)
    hop_s = hop_for_overlap(window_s, overlap)
    n = len(window_grid(duration_s, window_s, hop_s))
    n_ref = len(window_grid(duration_s, window_s, hop_for_overlap(window_s, 0.5)))
    which = (
        f"pour la durée médiane ({duration_s:g} s)"
        if median
        else f"par enregistrement de {duration_s:g} s"
    )
    typer.echo(
        f"grille : fenêtre {window_s:g} s, pas {hop_s:g} s, chevauchement "
        f"{overlap_of(window_s, hop_s):.0%} ; {n} fenêtres {which} "
        f"(×{n / n_ref:.1f} par rapport à 50 %)"
    )


@app.command()
def benchmark(
    ctx: typer.Context,
    encoders: Annotated[str, typer.Option(help="Identifiants séparés par des virgules.")],
    site: Annotated[str | None, typer.Option(help="Restreindre à un site.")] = None,
    dataset: Annotated[str | None, typer.Option(help="Restreindre à un jeu.")] = None,
    cible: Annotated[
        str | None,
        typer.Option(
            help="Cible du détecteur (son cibles.yaml). Sans : chaque cible, l'une après l'autre."
        ),
    ] = None,
) -> None:
    """Tableau comparatif des encodeurs (§2), en folds groupés par micro ; une cible à la fois
    (ses positifs contre tout le reste), rapport `benchmark_<cible>` s'il y en a plusieurs."""
    cfg = _cfg(ctx)
    con = _db(cfg)
    filters = {k: v for k, v in (("site", site), ("dataset", dataset)) if v}
    n_boot = cfg["benchmark"]["n_boot"]

    def one(target: str) -> None:
        results, comparisons = run_benchmark(
            con, _split(encoders), config_path(cfg, "embeddings"), cfg, filters or None, target
        )
        stem = f"benchmark{target_part(target, '_')}"
        paths = write_report(results, comparisons, config_path(cfg, "reports"), stem, n_boot)
        for level in ("window", "recording"):
            part = results[results["level"] == level]
            typer.echo(f"Niveau {level} (AP décroissante) :")
            for r in part.itertuples():
                typer.echo(
                    f"  {r.encoder_id:<16} {r.probe:<10} AP {r.ap:.3f} "
                    f"[{r.ap_lo:.3f} ; {r.ap_hi:.3f}]"
                )
        _warn_holm(comparisons, n_boot)
        _warn_intra_point(con)
        typer.echo(f"rapport : {paths['markdown']}")

    _learning(_per_target, cible, one)  # S43


@app.command()
def baselines(
    ctx: typer.Context,
    channels: Annotated[
        str | None,
        typer.Option(help="Pistes à comparer, ex. « 0,1 ». Défaut : celle de l'encodage"),
    ] = None,
    cible: Annotated[
        str | None,
        typer.Option(
            help="Cible du détecteur (son cibles.yaml). Sans : chaque cible, l'une après l'autre."
        ),
    ] = None,
) -> None:
    """Baselines sans encodeur (§3) sur les fenêtres annotées, pour une cible à la fois (ses
    positifs, sa bande, ses notes, son rythme) : lit l'audio, n'encode rien."""
    cfg = _cfg(ctx)
    con = _db(cfg)
    if channels:
        chosen = tuple(int(c) for c in _split(channels))
    else:  # F60, S60 : la piste de l'encodage de chaque enregistrement, lue comme l'encodeur
        from kit.heads.baselines import TRACK

        chosen = (TRACK,)

    def one(cible: str) -> None:
        table, scores = _learning(  # B22 : erreur attendue dite sans trace
            run_baselines, con, cfg, config_path(cfg, "raw"), chosen, target=cible
        )
        _warn_intra_point(con)
        paths = write_baseline_report(
            table, scores, config_path(cfg, "reports"), f"baselines{target_part(cible, '_')}"
        )
        p = cfg["benchmark"]["precisions"][0]  # le premier plancher configuré (B31)
        for level in ("window", "recording"):
            typer.echo(f"Niveau {level} (AP décroissante) :")
            for r in table[table["level"] == level].to_dict("records"):
                typer.echo(
                    f"  {r['baseline']:<14} canal {r['channel']}  AP {r['ap']:.3f} "
                    f"[{r['ap_lo']:.3f} ; {r['ap_hi']:.3f}]  "
                    f"rappel à P≥{r.get(f'floor@p{p}', p):.2f} "
                    f"{r.get(f'recall@p{p}', float('nan')):.2f} (oracle)"
                )
        typer.echo(f"rapport : {paths['markdown']}")

    _per_target(cible, one)  # X12 : sans --cible, chaque cible (avant : trace ValueError)


@app.command()
def train(
    ctx: typer.Context,
    encoder: Annotated[str, typer.Option(help="Identifiant d'encodeur (nom-version).")],
    min_precision: Annotated[
        float | None,
        typer.Option(
            help="Précision plancher du seuil, relevée si elle ne trie rien à la prévalence."
            " Défaut : decision.min_precision."
        ),
    ] = None,
    site: Annotated[str | None, typer.Option(help="N'entraîner que sur un site.")] = None,
    methods: Annotated[
        str,
        typer.Option(
            "--methods",
            help="Têtes à entraîner, séparées par des virgules, parmi les têtes déployables : "
            f"{', '.join(_deployable())}. Toutes sous une même version. Coût "
            "(heads/classiques.COST_NOTES) : la plupart en secondes ou minutes ; mlp ≈ 1 h 30 "
            "par apprentissage avec sa grille et gradient_boosting ≈ 21 min, refaits pour "
            "chaque fold hors-fold et la tête finale.",
        ),
    ] = "logistic",
    cible: Annotated[
        str | None,
        typer.Option(
            help="Une seule cible du détecteur (son cibles.yaml) ; défaut : toutes, celles qui "
            "ne peuvent pas encore être apprises (une seule classe, positifs dans un seul "
            "fold) sautées et dites."
        ),
    ] = None,
) -> None:
    """Entraîne une tête par méthode (`--methods`, la logistique par défaut) et par cible du
    détecteur (son cibles.yaml), et calibre le seuil de chacune sur ses scores hors-fold. Une
    cible pas encore annotée ne bloque pas les autres : elle est sautée et dite."""
    target = _targets(cible)[0] if cible is not None else None
    cfg = _cfg(ctx)
    con = _db(cfg)
    chosen = _split(methods) or ["logistic"]
    from kit.heads.registre import check_deployable, describe_methods

    for method in chosen:
        try:
            check_deployable(method)
        except ValueError as error:
            raise typer.BadParameter(str(error), param_hint="--methods") from error
    try:  # l'annonce du coût ne bloque jamais l'apprentissage
        costs = {r["name"]: r["cost"] for r in describe_methods(cfg["head"]["n_splits"])}
    except (ValueError, TypeError, KeyError) as error:
        typer.echo(f"coût non annoncé ({type(error).__name__} : {error})")
        costs = {}
    for method in chosen:
        if costs.get(method):
            typer.echo(f"coût annoncé, {method} : {costs[method]}")
    result = _learning(
        train_and_register,
        con,
        encoder,
        cfg,
        filters={"site": site} if site else None,
        min_precision=min_precision,
        methods=chosen,
        target=target,
    )
    typer.echo(result.summary())
    for r in [result, *result.others]:
        typer.echo(f"tête enregistrée : {r.directory}")


@app.command()
def score(
    ctx: typer.Context,
    encoder: Annotated[str, typer.Option(help="Identifiant d'encodeur.")],
    head: Annotated[
        str,
        typer.Option(
            help="Version de tête (v1, v2…), latest ou adopted. Défaut : la tête adoptée par "
            "`kit <détecteur> retrain`, sinon la plus récente."
        ),
    ] = "default",
    site: Annotated[str | None, typer.Option(help="Restreindre à un site.")] = None,
    dataset: Annotated[str | None, typer.Option(help="Restreindre à un jeu.")] = None,
    fusion: Annotated[
        bool, typer.Option(help="Décider avec la fusion (tête + rythme + persistance).")
    ] = False,
    cible: Annotated[
        str | None,
        typer.Option(help="Une seule cible du détecteur (son cibles.yaml) ; défaut : toutes."),
    ] = None,
    method: Annotated[
        str,
        typer.Option(
            "--method",
            help="Tête qui score (entraînée par `kit <détecteur> train --methods`) : logistic "
            "(défaut) ou une autre tête déployable. --head reste la version.",
        ),
    ] = "logistic",
) -> None:
    """Score toutes les fenêtres du stock, puis décide par enregistrement (§1) : un score et des
    décisions par cible du détecteur. Points classés : `points_<stock>_<version>[_<cible>].csv`
    (logistique), `points_<stock>_<méthode>_<version>[_<cible>].csv` pour une autre tête,
    `points_<stock>_fusion_<version>[_<cible>].csv` avec `--fusion` ; un point où l'écoute a
    entendu la cible est « présence confirmée », `n_annotated` compte ses enregistrements
    annotés, appris par la tête."""
    if cible is not None:
        _targets(cible)  # cible inconnue : erreur d'option, pas de trace (F25)
    cfg = _cfg(ctx)
    con = _db(cfg)
    filters = {k: v for k, v in (("site", site), ("dataset", dataset)) if v}
    try:
        result = score_and_decide(
            con, encoder, cfg, version=head, filters=filters or None, fusion=fusion,
            target=cible, method=method,
        )  # fmt: skip
    except ValueError as error:
        if method == "logistic":
            raise
        raise typer.BadParameter(str(error), param_hint="--method") from error
    typer.echo(result.summary())
    several = len(TARGET_CODES) > 1
    for res in [result, *result.others]:
        points = ranked_points(con, encoder, res.version, res.threshold_id, cfg, res.target)
        if several:  # F29 : la cible des points, en première colonne
            points.insert(0, "target", res.target)
        _write_csv(
            points,
            config_path(cfg, "reports")
            / points_filename(encoder, res.version, res.target, method, several, fusion),
            "points classés" + (f" ({res.target})" if several else ""),
        )
        for r in points.head(10).itertuples():
            typer.echo(
                f"  {r.site}/{r.mic_id:<6} {r.status:<18} {r.n_positive} positifs "
                f"sur {r.n_recordings} enregistrements, "
                + (
                    "jours inconnus (sans date)"
                    if pd.isna(r.n_days_positive)
                    else f"{r.n_days_positive} jours"
                )
            )


@app.command()
def retrain(
    ctx: typer.Context,
    encoder: Annotated[str, typer.Option(help="Identifiant d'encodeur.")],
    frozen: Annotated[
        str | None, typer.Option(help="Jeu gelé qui juge (défaut : le plus récent).")
    ] = None,
    tolerance: Annotated[
        float | None, typer.Option(help="Perte tolérée d'AP et de rappel (défaut : config).")
    ] = None,
    force: Annotated[bool, typer.Option(help="Adopter même si moins bonne.")] = False,
    methods: Annotated[
        str | None,
        typer.Option(
            help="Têtes réentraînées, jugées et adoptées chacune (ex. "
            "« logistic,random_forest ») ; défaut : pipeline.score_heads. La logistique l'est "
            "toujours."
        ),
    ] = None,
) -> None:
    """Réentraîne la tête sur tous les labels et ne l'adopte que si elle n'est pas moins
    bonne sur le jeu gelé (§4, M5). La tête adoptée est celle de `kit <détecteur> score`.
    Plusieurs cibles : jugement et adoption cible par cible ; une cible que le jeu gelé ne
    juge pas, ou qui ne peut pas encore être apprise, garde sa tête adoptée (sauf si elle date
    d'avant un changement du nombre de cibles : elle ne score plus, et le verdict dit ce que
    `score` prend). Chaque tête de `pipeline.score_heads` (ou de --methods) est jugée et adoptée
    pour elle-même."""
    cfg = _cfg(ctx)
    con = _db(cfg)
    chosen = _split(methods) or None
    out = _learning(retrain_head, con, encoder, cfg, frozen, tolerance, force, chosen)
    for method, part in (out.get("methods") or {}).items():  # F21 : autres têtes, à part
        for target, v in part["targets"].items():
            which = f" ({target})" if len(TARGET_CODES) > 1 else ""
            found = (part["new"] or {}).get(target)
            ap = f", AP {found['ap_recording']:.3f} sur le jeu gelé" if found else ""
            verdict = "ADOPTÉE" if v["adopted"] else "NON ADOPTÉE"
            typer.echo(f"tête {method}{which}{ap} : {verdict} : {v['reason']}")
    before = out["previous_version"]
    if isinstance(before, dict):  # plusieurs cibles : une adoptée par cible (F27)
        before = ", ".join(f"{t} {v or 'aucune'}" for t, v in before.items())
    typer.echo(f"nouvelle tête {out['new_version']} (tête adoptée avant : {before})")
    for key, name in (("new", "nouvelle"), ("previous", "adoptée")):
        found = out.get(key)
        # Une cible : un résumé ; plusieurs : {cible : résumé}.
        by_target = {"": found} if found and "head_version" in found else dict(found or {})
        for target, m in by_target.items():
            if not m:
                continue
            which = f" ({target})" if target else ""
            typer.echo(
                f"  {name} {m['head_version']}{which} sur le jeu gelé : AP "
                f"{m['ap_recording']:.3f} [{m['ap_lo']:.3f} ; {m['ap_hi']:.3f}], rappel au "
                f"seuil {m['recall_at_threshold']:.2f}, {m['false_alarms_per_hour']:.1f} fausses "
                "alarmes par heure"
            )
    if "previous_not_judged" in out:
        typer.echo(f"  adoptée non jugeable : {out['previous_not_judged']}")
    if "targets" in out:  # plusieurs cibles : un verdict par cible
        for target, v in out["targets"].items():
            verdict = "ADOPTÉE" if v["adopted"] else "NON ADOPTÉE"
            typer.echo(f"{target} : {verdict} : {v['reason']}")
    else:
        verdict = "ADOPTÉE" if out["adopted"] else "NON ADOPTÉE"
        typer.echo(f"{verdict} : {out['reason']}")
    for note in out.get("notes") or []:
        typer.echo(f"attention : {note}")
    if out["adopted"]:
        typer.echo(f"suite : kit <détecteur> score --encoder {encoder}")


@app.command()
def activity(
    ctx: typer.Context,
    encoder: Annotated[str, typer.Option(help="Identifiant d'encodeur.")],
    head: Annotated[str, typer.Option(help="Version de tête (défaut : adoptée).")] = "default",
    fusion: Annotated[bool, typer.Option(help="Décisions de la fusion.")] = False,
    dataset: Annotated[str | None, typer.Option(help="Jeu, par exemple campagne_2024.")] = None,
    by: Annotated[
        str,
        typer.Option(
            help="site, ou mic_id : une courbe par point d'écoute (jeu, site et micro), un même "
            "enregistreur ayant pu être posé sur plusieurs sites."
        ),
    ] = "site",
    reference_hours: Annotated[
        Path | None,
        typer.Option(
            help="Courbe horaire de référence numérisée (CSV : [site,] hour, value ; avec --by "
            "mic_id : [mic_id,] hour, value, mic_id écrit « site/micro »)."
        ),
    ] = None,
    reference_months: Annotated[
        Path | None,
        typer.Option(
            help="Courbe mensuelle de référence (CSV : [site,] month, value ; avec --by mic_id : "
            "[mic_id,] month, value)."
        ),
    ] = None,
    suspects_detected: Annotated[
        bool, typer.Option(help="Compter les enregistrements « suspect » comme détectés.")
    ] = False,
    cible: Annotated[
        str | None,
        typer.Option(
            help="Cible du détecteur (son cibles.yaml) ; facultative s'il n'y en a qu'une."
        ),
    ] = None,
    method: Annotated[
        str,
        typer.Option(
            "--method",
            help="Tête dont on lit les décisions (`kit <détecteur> score --method`) : logistic "
            "(défaut) ou une autre tête déployable. --head reste la version.",
        ),
    ] = "logistic",
    sans_annotes: Annotated[
        bool,
        typer.Option(
            "--sans-annotes",
            help="Écarter les enregistrements annotés (hors jeu gelé), appris par la tête : "
            "leurs décisions redisent l'annotation.",
        ),
    ] = False,
) -> None:
    """Courbes d'activité journalières et saisonnières d'une cible du détecteur, confrontées
    aux patrons de référence du détecteur (`activity.reference`, facultative ; Blanci :
    Courtois et al. 2025). Demande les décisions de `kit <détecteur> score`.
    Avec `--fusion`, sorties `activite_<stock>_fusion_<version>…`."""
    if by not in ("site", "mic_id"):
        raise typer.BadParameter("--by attend site ou mic_id")
    from kit.pipeline import explain

    cfg = _cfg(ctx)
    con = _db(cfg)
    reference = {
        key: pd.read_csv(path)
        for key, path in (("hour", reference_hours), ("month", reference_months))
        if path is not None
    }

    def one(target: str) -> None:
        try:
            out = activity_curves(
                con, encoder, cfg, head, fusion, dataset, by, reference or None,
                suspects_detected, target=target, method=method, exclude_learned=sans_annotes,
            )  # fmt: skip
        except ActivityUnavailable as error:  # clips sans heure, référence d'autres groupes
            typer.echo(f"Activité non tracée : {error}", err=True)
            raise typer.Exit(1) from error
        except ValueError as error:  # aucune tête, --fusion avec une autre tête : sans trace
            typer.echo(f"Erreur : {explain(error)}", err=True)
            raise typer.Exit(2) from error
        # Nom et titre rendus par `activity_curves` (`results/activity.activity_stem`) : ceux
        # d'avant le template pour la logistique ; `notes` : ce qui n'est pas jugé faute de
        # référence.
        paths = write_activity_report(
            config_path(cfg, "reports"),
            out["stem"],
            out["diel"],
            out["seasonal"],
            out["checks"],
            out["correlations"],
            out["min_correlation"],  # celle de la cible (bloc ecologie, S44)
            out["description"],
            notes=out["notes"],
        )
        for r in out["checks"].to_dict("records"):  # sans référence : « non jugé »
            typer.echo(
                f"  {r[by]:<14} {r['recordings']:>6} enr.  pics/autres {r['peak_ratio']:.2f}  "
                f"mois forts/creux {r['season_ratio']:.2f}  {pattern_verdict(r)}"
            )
        if out.get("undated"):
            typer.echo(
                f"{out['undated']} décisions sur {out['undated'] + out.get('dated', 0)} sans "
                "heure de début : écartées des courbes (colonne undated des contrôles)"
            )
        typer.echo(f"rapport : {paths[0]}")

    _per_target(cible, one)  # sans --cible : chaque cible (F25)


@app.command()
def evaluate(
    ctx: typer.Context,
    encoder: Annotated[str, typer.Option(help="Identifiant d'encodeur.")],
    level: Annotated[str, typer.Option(help="window | recording.")] = "recording",
    holdout: Annotated[
        str | None,
        typer.Option(
            help="Sites tenus à l'écart, par exemple site_a,site_b, ou jeu/site "
            "(jeu_1/site_a)."
        ),
    ] = None,
    frozen: Annotated[
        str | None,
        typer.Option(help="Juger la dernière tête sur un jeu gelé (version, ou « last »)."),
    ] = None,
    cible: Annotated[
        str | None,
        typer.Option(
            help="Cible du détecteur (son cibles.yaml). Sans : chaque cible, l'une après l'autre."
        ),
    ] = None,
    method: Annotated[
        str,
        typer.Option(
            "--method",
            help="Avec --frozen : la tête jugée (logistic par défaut, ou une autre tête "
            "déployable entraînée par `train --methods`).",
        ),
    ] = "logistic",
) -> None:
    """Évalue sur des sites tenus à l'écart, ou en folds groupés par micro si aucun n'est donné.

    Avec --frozen : la tête enregistrée (`--method`), à son seuil, sur un jeu gelé jamais vu
    (§6).
    """
    from kit.evaluation.evaluate import interval_note

    if level not in ("window", "recording"):
        raise typer.BadParameter("--level attend window ou recording")
    cfg = _cfg(ctx)
    con = _db(cfg)
    n_boot = cfg["benchmark"]["n_boot"]
    if frozen:

        def one(target: str) -> None:
            result = evaluate_frozen(
                con, encoder, cfg, frozen_version=None if frozen == "last" else frozen,
                target=target, method=method,
            )  # fmt: skip
            which = f" ({result['target']})" if len(TARGET_CODES) > 1 else ""
            typer.echo(
                f"{encoder} tête {result['head_version']}{which} — jeu gelé "
                f"{result['frozen_version']} "
                f"({result['n_recordings']} enregistrements écoutés en entier)"
            )
            for lvl in ("recording", "window"):
                m = result[lvl]
                typer.echo(
                    f"  {lvl} : {m['n_pos']} positifs, {m['n_neg']} négatifs{_partial(m)}, "
                    f"AP {m['ap']:.3f} "
                    f"[{m['ap_lo']:.3f} ; {m['ap_hi']:.3f}] "
                    f"({interval_note(m['n_units'], m['n_boot_valid'], n_boot)})"
                )
            typer.echo(
                f"  au seuil de la tête ({result['threshold']:.3f}) : rappel fenêtres "
                f"{result['recall_at_threshold']:.2f}, "
                f"{result['false_alarms_per_hour']:.1f} fausses alarmes par heure"
            )
            for r in result["by_stratum"].to_dict("records"):
                typer.echo(
                    f"    {r['by']} {r['stratum']:<12} {r['n_pos']:>4} positifs  "
                    f"rappel {r['recall']:.2f}"
                )

        _per_target(cible, one)  # sans --cible : chaque cible (F25)
        return

    def holdout_one(target: str) -> None:
        metrics = evaluate_holdout(con, encoder, cfg, _split(holdout), level=level, target=target)
        which = f" ({metrics['target']})" if len(TARGET_CODES) > 1 else ""
        typer.echo(
            f"{metrics['encoder_id']}{which} — {metrics['protocol']}, niveau {metrics['level']}"
        )
        typer.echo(f"  {metrics['n_pos']} positifs, {metrics['n_neg']} négatifs{_partial(metrics)}")
        typer.echo(
            f"  AP {metrics['ap']:.3f} [{metrics['ap_lo']:.3f} ; {metrics['ap_hi']:.3f}] "
            f"({interval_note(metrics['n_units'], metrics['n_boot_valid'], n_boot)})"
        )
        source = {
            "folds": "seuil de chaque fold choisi sur les autres folds",
            "training": "seuil choisi sur les scores hors-fold de l'entraînement",
            "oracle": "seuil choisi sur les scores jugés : oracle, optimiste",
        }[metrics["recall_source"]]
        typer.echo(f"  rappel ({source}) :")
        for p in cfg["benchmark"]["precisions"]:
            floor = metrics[f"floor@p{p}"]
            raised = f" (plancher {p} relevé : part de positifs)" if floor > p + 1e-12 else ""
            obtained = metrics.get(f"precision@p{p}", float("nan"))
            typer.echo(
                f"    à P≥{floor:.2f}{raised} : {metrics[f'recall@p{p}']:.3f} "
                f"[{metrics[f'recall@p{p}_lo']:.3f} ; {metrics[f'recall@p{p}_hi']:.3f}]"
                + (f", précision obtenue {obtained:.3f}" if obtained == obtained else "")
                + (
                    f", oracle {metrics[f'recall@p{p}_oracle']:.3f}"
                    if f"recall@p{p}_oracle" in metrics
                    else ""
                )
            )
        if metrics.get("threshold_note"):
            typer.echo(f"  {metrics['threshold_note']}")
        typer.echo(
            f"  rappel par strate, fenêtres, au seuil de précision ≥ "
            f"{metrics['stratum_precision']:.2f} (même choix du seuil) :"
        )
        for r in metrics["by_stratum"].to_dict("records"):
            typer.echo(
                f"    {r['by']} {r['stratum']:<12} {r['n_pos']:>4} positifs  "
                f"rappel {r['recall']:.2f} "
                f"[{r['recall_lo']:.2f} ; {r['recall_hi']:.2f}]"
            )

    _per_target(cible, holdout_one)  # S43 : la cible lue, sans --cible chacune


@app.command()
def freeze(
    ctx: typer.Context,
    source: Annotated[Path, typer.Argument(help="File CSV (recording_id) : candidats_gele.csv…")],
    version: Annotated[str, typer.Option(help="Nom de la version : v1, v2…")],
    par_point: Annotated[
        bool,
        typer.Option(
            "--par-point",
            help="Geler les points entiers : tous les enregistrements des points de la liste, "
            "pour un jugement hors site.",
        ),
    ] = False,
) -> None:
    """Gèle des enregistrements (§6) : jamais entraînés, seulement jugés. Irréversible."""
    cfg = _cfg(ctx)
    con = _db(cfg)
    path, report = freeze_recordings(con, cfg, source, version, by_point=par_point)
    typer.echo(
        f"jeu gelé {version} : {report['n_recordings']} enregistrements ({path}, lecture seule)"
    )
    if report["added_by_point"]:
        typer.echo(
            f"  dont {report['added_by_point']} ajoutés pour geler les points entiers (--par-point)"
        )
    typer.echo(
        f"  {report['n_points']} points (site/micro), dont {report['shared_points']} partagés "
        f"avec l'entraînement ({report['shared_recordings']} enregistrements annotés hors du "
        "gel sur ces points)"
    )
    if report["shared_points"]:
        typer.echo(
            "  un enregistrement gelé sur un point partagé n'est pas jugé hors site : son fond et "
            "sa faune ont servi à l'entraînement (--par-point gèle les points entiers)"
        )
    if report["labels_withdrawn"]:
        typer.echo(
            f"  {report['labels_withdrawn']} labels existants sortent de l'entraînement, dont "
            f"{report['positive_labels_withdrawn']} positifs"
        )
    if report.get("spans_withdrawn"):
        typer.echo(
            f"  {report['spans_withdrawn']} extraits et "
            f"{report['intervals_withdrawn']} intervalles sortent de l'entraînement, "
            f"dont {report['positive_intervals_withdrawn']} positifs"
        )
    if report["already_frozen"]:
        typer.echo(f"  {report['already_frozen']} déjà gelés dans une autre version")
    for code in TARGET_CODES:  # F28 : le bilan cible par cible (n_<code>)
        keys = ("labels", "intervals", "recordings", "left")
        n = {key: report.get(f"n_{code}_{key}", 0) for key in keys}
        if len(TARGET_CODES) > 1:
            typer.echo(
                f"  {code} : n_{code} retirés, {n['labels']} labels et {n['intervals']} "
                f"intervalles positifs ({n['recordings']} enregistrements) ; "
                f"{n['left']} enregistrements où {code} est tracée restent à l'entraînement"
            )
        if n["recordings"] and not n["left"]:
            typer.echo(
                f"Attention : plus aucun enregistrement positif de {code} hors gel : `train` "
                "ne pourra pas apprendre cette cible (elle sera sautée)",
                err=True,
            )


@app.command()
def onsets(
    ctx: typer.Context,
    subset: Annotated[
        str | None, typer.Option(help="« benchmark » : enregistrements annotés seulement.")
    ] = None,
    site: Annotated[str | None, typer.Option(help="Restreindre à un site.")] = None,
    workers: Annotated[int, typer.Option(help="Fils de lecture et de calcul.")] = 4,
    cible: Annotated[
        str | None,
        typer.Option(help="Une cible du détecteur (son cibles.yaml). Défaut : toutes."),
    ] = None,
) -> None:
    """Débuts de notes par enregistrement et par cible (traitement du signal, §3), selon la
    bande et la durée des notes de chaque cible. Lit l'audio une fois, n'encode rien.

    Seule commande qui les calcule (`kit <détecteur> embed` ne le fait pas) : à lancer avant
    `fusion`, qui en a besoin. Reprenable : les enregistrements traités pour chaque cible sont
    sautés.
    """
    cfg = _cfg(ctx)
    if subset not in (None, "benchmark"):  # comme `embed` : jamais tout le corpus par erreur
        raise typer.BadParameter("attendu : benchmark", param_hint="--subset")
    target = None if cible is None else _targets(cible)[0]  # inconnue : erreur d'option
    con = _db(cfg)
    recordings = select_recordings(con, site=site, exclude_flags=excluding_flags(cfg))
    if subset == "benchmark":
        wanted = benchmark_subset(con, cfg)
        recordings = recordings[recordings["recording_id"].isin(wanted["recording_id"])]
    report = compute_onsets(
        con,
        recordings,
        config_path(cfg, "raw"),
        signals_of(cfg) if target is None else {target: signal_of(cfg, target)},
        cfg["audio"]["channel"],
        workers=workers,
        tracks=recording_tracks(con, cfg, set(recordings["recording_id"])),  # S60
        renamed=cfg["audio"].get("renamed"),  # X50
    )
    typer.echo(
        f"{report['computed']} enregistrements traités, {report['skipped']} déjà faits, "
        f"{report['errors']} illisibles ou en erreur ; {report['onsets']} débuts de notes"
    )
    if report.get("beyond_band"):  # B38
        typer.echo(
            f"{report['beyond_band']} enregistrements à f_e trop basse pour la bande d'une "
            "cible (borne basse au-dessus de f_e / 2) : 0 début de note pour elle"
        )
    _say_outside_raw(report.get("outside_raw", 0))


@app.command()
def fusion(
    ctx: typer.Context,
    encoder: Annotated[str, typer.Option(help="Identifiant d'encodeur.")],
    head: Annotated[
        str,
        typer.Option(
            help="Version de tête (v1, v2…), latest ou adopted. Défaut : l'adoptée, "
            "sinon la plus récente."
        ),
    ] = "default",
    cible: Annotated[
        str | None,
        typer.Option(
            help="Cible du détecteur (son cibles.yaml) ; facultative s'il n'y en a qu'une."
        ),
    ] = None,
) -> None:
    """Fusion (§3) de la tête d'une cible : évaluée hors-fold contre la tête seule, puis
    enregistrée pour `score`."""
    from kit.evaluation.evaluate import MIN_PAIRED_UNITS

    cfg = _cfg(ctx)
    con = _db(cfg)

    def one(target: str) -> None:
        result = train_fusion(con, encoder, cfg, head, target=target)
        typer.echo(
            f"{result['model_id']} : {result['n_windows']} fenêtres, "
            f"{result['n_with_onsets']} avec débuts de notes"
        )
        p0 = cfg["benchmark"]["precisions"][0]  # le premier plancher configuré (B31)
        for level in ("recording", "window"):
            h, f = result["comparison"][f"head_{level}"], result["comparison"][f"fusion_{level}"]
            typer.echo(
                f"  {level} : AP tête {h['ap']:.3f} → fusion {f['ap']:.3f} ; "
                f"rappel à P≥{f.get(f'floor@p{p0}', p0):.2f} "
                f"{h.get(f'recall@p{p0}', float('nan')):.2f}"
                f" → {f.get(f'recall@p{p0}', float('nan')):.2f}"
            )
        p = result["paired"]
        units = "enregistrements" if result["decision"].get("unit") else "micros"  # B22
        verdict = "significatif" if p["significant"] else "non significatif"
        if p["n_units"] < MIN_PAIRED_UNITS:  # X9
            verdict = f"non jugé, il faut au moins {MIN_PAIRED_UNITS} {units}"
        typer.echo(
            f"  écart d'AP par enregistrement {p['diff']:+.3f} [{p['lo']:+.3f} ; {p['hi']:+.3f}] "
            f"(tirage avec remise de {p['n_units']} {units}) : {verdict}"
        )
        coefs = ", ".join(f"{k} {v:+.2f}" for k, v in result["coefficients"].items())
        typer.echo(f"  {result['method']}, traitement du signal : {result['position'] or 'absent'}")
        typer.echo(f"  coefficients (standardisés) : {coefs}")
        parts = ", ".join(f"{k} {v:.0%}" for k, v in result["weights"].items())
        typer.echo(f"  part de chaque entrée : {parts}")
        from kit.service import threshold_lines

        for line in threshold_lines(result["decision"]):
            typer.echo(f"  {line}")
        typer.echo("  décider avec : kit <détecteur> score --fusion")

    _per_target(cible, one)  # sans --cible : chaque cible (F25)


@app.command("fusion-bench")
def fusion_bench(
    ctx: typer.Context,
    encoder: Annotated[str, typer.Option(help="Encodeur principal (identifiant).")],
    methods: Annotated[
        str | None, typer.Option(help="Méthodes (défaut : fusion.benchmark_methods).")
    ] = None,
    positions: Annotated[
        str | None,
        typer.Option(
            help="Emplacements du module de traitement du signal séparés par « ; », ex. "
            "« none;parallel;parallel,downstream » (défaut : fusion.benchmark_positions)."
        ),
    ] = None,
    sources: Annotated[
        str | None,
        typer.Option(help="Autres entrées : head:<encodeur> (défaut : config)."),
    ] = None,
    cible: Annotated[
        str | None,
        typer.Option(
            help="Cible du détecteur (son cibles.yaml) ; facultative s'il n'y en a qu'une."
        ),
    ] = None,
) -> None:
    """Benchmark de la fusion (DECISIONS n° 94–95) : emplacement du module de traitement du signal ×
    méthode de fusion (pondération apprise, fixée, cherchée, moyenne, rangs, OU, ET), contre la
    tête seule, avec la part de chaque entrée."""
    from kit.combination.stacking import fusion_benchmark, positions_from
    from kit.evaluation.benchmark import to_markdown

    cfg = _cfg(ctx)
    con = _db(cfg)
    wanted = [positions_from(p) for p in positions.split(";")] if positions else None

    def one(target: str) -> None:
        out = fusion_benchmark(
            con,
            cfg,
            encoder,
            _split(methods) or None,
            wanted,
            _split(sources) if sources is not None else None,
            target=target,
        )
        reports = config_path(cfg, "reports")
        stem = f"fusion_{encoder}{target_part(target, '_')}".replace(":", "_")
        for name in ("table", "comparisons", "weights"):
            out[name].to_csv(reports / f"{stem}_{name}.csv", index=False)
        table = out["table"]
        shown = ["position", "method", "inputs", "level", "ap", "ap_lo", "ap_hi", "n_units"]
        shown = report_columns([*shown, "ap_fold_mean", "ap_raw", RECALLS], table)
        text = [f"# Benchmark de la fusion : {encoder}", ""]
        for level in ("recording", "window"):
            part = table[table["level"] == level]
            kept = part[[c for c in shown if c in part]]
            text += [f"## Niveau {level}", "", to_markdown(kept), ""]
        comparisons = to_markdown(out["comparisons"])
        text += ["## Contre la tête seule (enregistrements)", "", comparisons, ""]
        text += ["## Part de chaque entrée", "", to_markdown(out["weights"]), ""]
        text += report_notes(table, out["comparisons"], cfg["benchmark"]["n_boot"])
        text += [f"- {note}" for note in out.get("notes", [])]  # F18
        for note in out.get("notes", []):
            typer.echo(note)
        (reports / f"{stem}.md").write_text(chr(10).join(text), encoding="utf-8")
        for row in table[table["level"] == "recording"].to_dict("records"):
            typer.echo(f"  {row['position']:<28} {row['method']:<12} {_ap_line(row)}")
        typer.echo(f"rapport : {reports / (stem + '.md')}")

    _per_target(cible, one)  # sans --cible : chaque cible (F25)


@app.command()
def ensemble(
    ctx: typer.Context,
    sources: Annotated[
        str | None,
        typer.Option(
            help="Sources du stock hors-fold à combiner par enregistrement, ex. "
            "« birdmae-…/logistic,perch_v2-…/logistic,baseline/template_max/c0 »."
        ),
    ] = None,
    concat: Annotated[
        str | None,
        typer.Option(help="Encodeurs de même grille dont concaténer les embeddings."),
    ] = None,
    methods: Annotated[str | None, typer.Option(help="Méthodes de combinaison.")] = None,
    allow_mixed: Annotated[
        bool, typer.Option(help="Accepter des sources calculées sur des labels différents.")
    ] = False,
    cible: Annotated[
        str | None,
        typer.Option(
            help="--concat : cible jugée (sans : chaque cible). --sources : la cible commune "
            "des sources, vérifiée (des sources de cibles différentes sont refusées)."
        ),
    ] = None,
) -> None:
    """Ensemble de modèles (DECISIONS n° 96) : combinaison par enregistrement de sources du
    stock hors-fold (`kit <détecteur> sources` les liste), ou concaténation d'embeddings. Une
    cible à la fois (S34, S36 de l'audit de portabilité)."""
    from kit.combination.ensemble import concat_benchmark, ensemble_stem, run_ensemble
    from kit.evaluation.benchmark import to_markdown

    cfg = _cfg(ctx)
    con = _db(cfg)
    reports = config_path(cfg, "reports")
    if concat:

        def one(target: str) -> None:
            table = concat_benchmark(con, cfg, _split(concat), _split(methods) or None, target)
            stem = "ensemble_concat_" + "+".join(_split(concat)) + target_part(target, "_")
            stem = stem.replace(":", "_")
            table.to_csv(reports / f"{stem}.csv", index=False)
            for row in table[table["level"] == "recording"].itertuples():
                typer.echo(f"  {row.encoders} / {row.head} : AP {row.ap:.3f}")
            typer.echo(f"tableau : {reports / (stem + '.csv')}")

        _learning(_per_target, cible, one)  # S36
        return
    if not sources:
        raise typer.BadParameter("--sources ou --concat")
    if cible:  # vérifiée avant tout calcul : un ensemble refusé n'est pas rangé au stock
        from kit.evaluation.oof import load_oof, same_target

        wanted = _targets(cible)[0]
        found = _learning(lambda: same_target(load_oof(cfg, _split(sources))))
        if found not in (None, wanted):
            raise typer.BadParameter(
                f"les sources jugent la cible {found}, pas {wanted}", param_hint="--cible"
            )
    out = _learning(run_ensemble, con, cfg, _split(sources), _split(methods) or None, allow_mixed)
    stem = ensemble_stem(out["target"], _split(sources))  # F23 : un rapport par ensemble
    out["table"].to_csv(reports / f"{stem}.csv", index=False)
    out["comparisons"].to_csv(reports / f"{stem}_comparaisons.csv", index=False)
    about = f", cible {out['target']}" if out["target"] else ""
    text = [
        f"# Ensemble de modèles ({out['n_recordings']} enregistrements communs{about})",
        "",
        "Sources : " + ", ".join(f"`{s}`" for s in _split(sources)),
        "",
        to_markdown(out["table"]),
        "",
        "## Contre la meilleure source seule",
        "",
        to_markdown(out["comparisons"]),
    ]
    (reports / f"{stem}.md").write_text(chr(10).join(text), encoding="utf-8")
    for row in out["table"].itertuples():
        typer.echo(f"  {row.kind:<9} {row.model:<60} AP {row.ap:.3f}")
    typer.echo(f"rapport : {reports / (stem + '.md')}")


@app.command()
def sources(ctx: typer.Context) -> None:
    """Sources du stock de scores hors-fold : ce que le benchmark complet et les ensembles
    peuvent comparer ou combiner."""
    from kit.evaluation.oof import list_sources

    table = list_sources(_cfg(ctx))
    if table.empty:
        typer.echo("aucun score hors-fold enregistré (lancer benchmark, heads, baselines…)")
        return
    for row in table.itertuples():
        typer.echo(
            f"  {row.kind:<13} {row.source:<60} {row.n_recordings} enreg., "
            f"{row.n_pos} fenêtres positives, empreinte {row.fingerprint}"
        )


@app.command("detector-bench")
def detector_bench(
    ctx: typer.Context,
    detector: Annotated[
        str, typer.Option(help="band_contrast, distilled ou homemade (emplacements réservés).")
    ],
    cible: Annotated[
        str | None,
        typer.Option(
            help="Cible du détecteur (son cibles.yaml). Sans : chaque cible, l'une après l'autre."
        ),
    ] = None,
) -> None:
    """Banc d'essai d'un détecteur audio → score (DECISIONS n° 97) : hors-fold sur les folds
    communs s'il apprend, scores rangés dans le stock commun. Lit l'audio (lecture seule)."""
    from kit.heads.detectors import evaluate_detector, get_detector

    cfg = _cfg(ctx)
    con = _db(cfg)

    def one(cible: str) -> None:
        judge = get_detector(detector, cfg, cible)
        out = _learning(evaluate_detector, con, cfg, judge, target=cible)  # X50 : fichier absent
        for row in out["table"].itertuples():
            typer.echo(
                f"  {row.level:<10} AP {row.ap:.3f} [{row.ap_lo:.3f} ; {row.ap_hi:.3f}] "
                f"({row.n_units} unités tirées)"
            )
        typer.echo(f"scores hors-fold : {out['source']}")

    _per_target(cible, one)  # X12 : sans --cible, chaque cible (avant : trace ValueError)


@app.command("benchmark-all")
def benchmark_all(
    ctx: typer.Context,
    sources: Annotated[
        str | None, typer.Option(help="Sources à comparer (défaut : tout le stock hors-fold).")
    ] = None,
    reference: Annotated[
        str | None,
        typer.Option(
            help="Source de référence (défaut : benchmark.reference, sinon la meilleure AP, "
            "signalée comme choisie après coup)."
        ),
    ] = None,
    own: Annotated[
        bool, typer.Option(help="Chaque source sur ses enregistrements (défaut : communs).")
    ] = False,
    cible: Annotated[
        str | None,
        typer.Option(
            help="Cible du détecteur (son cibles.yaml). Sans : chaque cible, l'une après l'autre."
        ),
    ] = None,
) -> None:
    """Benchmark complet des modèles (DECISIONS n° 98) : encodeurs × têtes, baselines,
    fusions, ensembles, détecteurs, sur les mêmes enregistrements ; à plusieurs cibles, un
    tableau par cible (`benchmark_complet_<cible>`), ses seules sources (S39)."""
    from kit.evaluation.benchmark import to_markdown
    from kit.evaluation.full_benchmark import run_full_benchmark
    from kit.inputs.frozen import reserved_message

    cfg = _cfg(ctx)
    con = _db(cfg)

    def one(target: str) -> None:
        out = run_full_benchmark(
            con, cfg, _split(sources) or None, reference, common=not own, target=target
        )
        reports = config_path(cfg, "reports")
        stem = f"benchmark_complet{target_part(target, '_')}"
        out["table"].to_csv(reports / f"{stem}.csv", index=False)
        out["comparisons"].to_csv(reports / f"{stem}_comparaisons.csv", index=False)
        shown = [
            "source",
            "kind",
            "n_recordings",
            "n_pos",
            "ap",
            "ap_lo",
            "ap_hi",
            "n_units",
            "ap_fold_mean",
            RECALLS,
            "dim",
            "windows_per_s",
            "up_to_date",
        ]
        table = out["table"]
        shown = report_columns(shown, table)
        chosen = (
            " (la meilleure AP, choisie après coup : les écarts à elle sont gonflés)"
            if out["reference_post_hoc"]
            else ""
        )
        about = f" : cible {out['target']}" if out["target"] else ""
        text = [
            f"# Benchmark complet des modèles{about}",
            "",
            f"{out['n_common_recordings']} enregistrements ; référence : "
            f"{out['reference']}{chosen}.",
            "Rappel : seuil choisi sur les autres folds (DECISIONS n° 140), sauf les sources sans "
            "folds (`recall_source` oracle).",
            "Colonnes à remplir à la main : licence, prise en main (§2).",
            "",
            to_markdown(table[[c for c in shown if c in table]]),
            "",
            "## Contre la référence (tirage avec remise apparié par micro, correction de Holm "
            "sur le tableau)",
            "",
            to_markdown(out["comparisons"]),
            "",
            "## Rappel par site (précision plancher)",
            "",
            to_markdown(out["by_site"].reset_index()) if len(out["by_site"]) else "_(vide)_",
            "",
            *report_notes(table, out["comparisons"], cfg["benchmark"]["n_boot"]),
        ]
        if out["excluded"]:  # S39 : sources d'une autre cible ou de leur réunion
            dropped = ", ".join(f"{s} ({t})" for s, t in sorted(out["excluded"].items()))
            text += ["", f"Sources écartées (autre cible, ou réunion des cibles) : {dropped}."]
        if out["reserved"]:  # garde du jeu de test
            text += ["", f"Sources écartées, {reserved_message(out['reserved'])}."]
        if len(out["not_compared"]):
            text += ["", "## Non comparées à la référence (vérités différentes)", "",
                     to_markdown(out["not_compared"])]  # fmt: skip
        (reports / f"{stem}.md").write_text(chr(10).join(text), encoding="utf-8")
        for row in table.itertuples():
            stale = "" if row.up_to_date else "  (labels changés depuis : à relancer)"
            typer.echo(f"  {row.kind:<13} {row.source:<55} AP {row.ap:.3f}{stale}")
        if out["excluded"]:
            n_out = len(out["excluded"])
            typer.echo(f"  {n_out} sources d'une autre cible ou de leur réunion écartées")
        if out["reserved"]:
            typer.echo(f"  sources écartées, {reserved_message(out['reserved'])}")
        typer.echo(f"rapport : {reports / (stem + '.md')}")

    _learning(_per_target, cible, one)  # S39 : une cible à la fois


# Options de `select` et paramètres des méthodes qui les lisent (`selection._DISPATCH`).
SELECT_OPTIONS = {
    "n": "--n", "mix": "--mix", "version": "--head", "dataset": "--dataset",
    "negatives": "--no-negatives", "mode": "--mode", "site": "--site", "sites": "--site",
    "whole": "--whole", "quota_point": "--quota-point",
}  # fmt: skip


def _read_options(method: str, options: dict[str, Any]) -> dict[str, Any]:
    """Les `options` que lit la méthode de sélection `method`, d'après la signature de sa
    fonction. Une option donnée qu'elle ne lit pas est une erreur (code 2) qui nomme les
    méthodes qui la lisent : elle était avalée en silence, et la file passait pour restreinte.
    `--site` est lue sous le nom `site` ou `sites` ; la graine, toujours transmise, n'est jamais
    refusée ; `--cible` a son propre contrôle. Méthode inconnue : `select_candidates` le dit."""
    from kit.annotation.selection import _DISPATCH

    if method not in _DISPATCH:
        return options
    reads = {name: set(inspect.signature(f).parameters) for name, f in _DISPATCH.items()}
    for key in options:
        flag = SELECT_OPTIONS.get(key)
        names = {k for k, v in SELECT_OPTIONS.items() if v == flag}
        if flag and not names & reads[method]:
            readers = ", ".join(m for m, known in reads.items() if names & known)
            raise typer.BadParameter(
                f"la méthode {method} ne lit pas cette option (méthodes qui la lisent : "
                f"{readers})",
                param_hint=flag,
            )
    return {key: value for key, value in options.items() if key in reads[method]}


@app.command()
def select(
    ctx: typer.Context,
    method: Annotated[
        str,
        typer.Option(
            help="active, positive_mining, coverage, cluster, audit, random, negative_mining, "
            "phenology, suspects, gaps."
        ),
    ],
    encoder: Annotated[
        str | None, typer.Option(help="Stock d'encodeur (si la méthode en a besoin).")
    ] = None,
    n: Annotated[
        int | None, typer.Option(help="Nombre de candidats (cluster : par groupe).")
    ] = None,
    mix: Annotated[
        str | None, typer.Option(help="active : proportions incertains,top,aléatoire.")
    ] = None,
    quota_point: Annotated[
        int | None,
        typer.Option(
            min=1,
            help="active : enregistrements au plus par point d'écoute (jeu, site, micro ; une "
            "station garde ses micros successifs) parmi ceux qu'un score choisit. La part "
            "aléatoire et les enregistrements déjà écoutés ne comptent pas. La file peut en être "
            "plus courte. Défaut : aucun quota.",
        ),
    ] = None,
    mode: Annotated[
        str | None,
        typer.Option(help="negative_mining : unlikely ou false_friends ; gaps : scores ou labels."),
    ] = None,
    site: Annotated[
        str | None,
        typer.Option(
            help="Restreindre à un site (audit, random, phenology : ou à des sites). Refusée, "
            "comme toute option que la méthode ne lit pas, par active, negative_mining, "
            "suspects et gaps."
        ),
    ] = None,
    whole: Annotated[
        bool, typer.Option(help="phenology : enregistrements entiers plutôt que fenêtres.")
    ] = False,
    name: Annotated[str | None, typer.Option(help="Nom de la file (défaut : la méthode).")] = None,
    seed: Annotated[int, typer.Option(help="Graine du tirage.")] = 0,
    head: Annotated[
        str | None,
        typer.Option(
            help="active, negative_mining, suspects, gaps : version de tête, latest ou adopted. "
            "Défaut : l'adoptée, sinon la plus récente."
        ),
    ] = None,
    dataset: Annotated[
        str | None, typer.Option(help="positive_mining : chercher dans ce jeu.")
    ] = None,
    negatives: Annotated[
        bool,
        typer.Option(help="positive_mining : retrancher la similarité aux négatifs annotés."),
    ] = True,
    cible: Annotated[
        str | None,
        typer.Option(
            help="active, negative_mining, suspects, gaps : la cible dont on lit les scores ; "
            "positive_mining : celle dont les positifs servent de requêtes ; phenology : ses "
            "strates (bloc ecologie de cibles.yaml). Facultative s'il n'y en a qu'une ; refusée "
            "par les autres méthodes."
        ),
    ] = None,
) -> None:
    """Outil de sélection (DECISIONS n° 99) : une méthode, une file files/<nom>/ (candidats.csv,
    LISEZMOI.md) pour le poste d'annotation. Remplace `queue` (`--method active`) et `search`
    (`--method positive_mining`)."""
    from kit.annotation.selection import (
        quota_note,
        select_candidates,
        test_points_note,
        write_queue,
    )

    cfg = _cfg(ctx)
    options: dict[str, Any] = {"seed": seed}
    if n is not None:
        options["n"] = n
    if mix:
        options["mix"] = [float(v) for v in _split(mix)]
        if len(options["mix"]) != 3:
            raise typer.BadParameter("--mix attend trois proportions, par exemple 0.6,0.2,0.2")
    if quota_point is not None:
        options["quota_point"] = quota_point
    if head:
        options["version"] = head
    if cible:
        from kit.annotation.selection import READS_TARGET

        if method not in READS_TARGET:  # F26 : jamais avalée en silence
            raise typer.BadParameter(
                f"la méthode {method} ne lit aucune cible (méthodes qui la lisent : "
                f"{', '.join(READS_TARGET)})",
                param_hint="--cible",
            )
        options["target"] = _targets(cible)[0]  # cible inconnue : erreur d'option
    if dataset:
        options["dataset"] = dataset
    if not negatives:
        options["negatives"] = False
    if mode:
        options["mode"] = mode
    if site:
        options["site"], options["sites"] = site, _split(site)
    if whole:
        options["whole"] = True
    read = _read_options(method, options | {"encoder_id": encoder})
    con = _db(cfg)
    # Cible à préciser, aucun score, aucun positif : dit en une ligne, code 2.
    queue = _learning(select_candidates, con, cfg, method, encoder, **options)
    if skipped := queue.attrs.get("heard_skipped"):
        what = "enregistrements tout écoutés" if method == "random" else "fenêtres déjà écoutées"
        typer.echo(f"  {skipped} {what} écartés du tirage (F52)")
    if note := test_points_note(queue):  # avant « aucun candidat », qu'elle peut expliquer
        typer.echo(f"  {note}")
    if note := quota_note(queue):
        typer.echo(f"  {note}")
    if queue.empty:
        typer.echo("aucun candidat")
        raise typer.Exit(1)
    for reason, count in queue["reason"].value_counts().items():
        typer.echo(f"  {reason:<28} {count}")
    about = {
        "commande": f"kit <détecteur> select --method {method}",
        "encodeur": read.pop("encoder_id", None),
    } | read
    path = write_queue(cfg, queue, name or method, about)
    typer.echo(f"{len(queue)} candidats : {path}")


@app.command("cluster-status")
def cluster_status_command(
    ctx: typer.Context,
    encoder: Annotated[str, typer.Option(help="Stock d'encodeur des groupes.")],
) -> None:
    """Groupes de `select --method cluster` : écoutes faites, labels entendus, homogénéité."""
    from kit.annotation.selection import cluster_status

    cfg = _cfg(ctx)
    table = cluster_status(_db(cfg), cfg, encoder, cfg["selection"]["cluster_min_checked"])
    for row in table.itertuples():
        mark = "homogène" if row.homogeneous else ""
        typer.echo(
            f"  groupe {row.cluster:>4} : {row.n_windows} fenêtres, {row.n_listened} écoutées "
            f"{row.labels} {mark}"
        )


@app.command("cluster-label")
def cluster_label_command(
    ctx: typer.Context,
    encoder: Annotated[str, typer.Option(help="Stock d'encodeur des groupes.")],
    cluster: Annotated[int, typer.Option(help="Numéro du groupe.")],
    label: Annotated[str | None, typer.Option(help="Label (défaut : celui entendu).")] = None,
    annotator: Annotated[str | None, typer.Option(help="Qui a validé le groupe.")] = None,
    force: Annotated[
        bool,
        typer.Option(
            help="Étiqueter même si le groupe n'est pas homogène, a été entendu autrement, ou si "
            "une de ses écoutes ne cherchait pas toutes les cibles (il devient un négatif de "
            "celles-là) ; noté dans chaque label (`forced`)."
        ),
    ] = False,
) -> None:
    """Étiquetage en bloc d'un groupe homogène (§5 bis, C2) : toutes ses fenêtres non écoutées
    reçoivent le label entendu (source « bulk »)."""
    from kit.annotation.selection import label_cluster

    cfg = _cfg(ctx)
    written = _learning(
        label_cluster,
        _db(cfg),
        cfg,
        encoder,
        cluster,
        label,
        annotator,
        cfg["selection"]["cluster_min_checked"],
        force,
    )
    typer.echo(f"{written} fenêtres étiquetées en bloc (source bulk)")


@app.command("clips-export")
def clips_export(
    ctx: typer.Context,
    queue: Annotated[Path, typer.Argument(help="File de candidats (CSV).")],
    name: Annotated[str, typer.Option(help="Dossier d'export sous paths.exports.")] = "extraits",
    context: Annotated[
        float, typer.Option(help="Secondes de contexte autour de la fenêtre.")
    ] = 2.0,
) -> None:
    """Extraits WAV d'une file + manifest.csv, pour un outil externe (Raven, Audacity…). Lecture
    seule de l'audio d'origine ; l'export est écrit sous paths.exports."""
    from kit.annotation.selection import export_clips
    from kit.annotation.workbench import load_candidates

    cfg = _cfg(ctx)
    con = _db(cfg)
    candidates = load_candidates(queue, con)
    manifest = export_clips(
        cfg,
        candidates,
        name,
        context,
        cfg["audio"]["channel"],
        tracks=recording_tracks(con, cfg, set(candidates["recording_id"])),  # S60
    )
    typer.echo(f"extraits et manifeste : {manifest}")


@app.command("qc-calibrate")
def qc_calibrate(
    ctx: typer.Context,
    grille: Annotated[
        bool,
        typer.Option(
            "--grille",
            help="Essaie aussi d'autres réglages du son étouffé (référence et h de la carte "
            "CUSUM, coupure du rapport), jugés sur les écoutes du détecteur : à lancer pour un "
            "autre enregistreur que les Song Meter de l'ONF.",
        ),
    ] = False,
) -> None:
    """Seuils du contrôle qualité mesurés sur les fenêtres étiquetées (lit l'audio, n'écrit
    rien dans la config) : effet des seuils actuels et seuils proposés."""
    from kit.core.locate import inventory_audio
    from kit.evaluation.qc_calibration import (
        calibration_indices,
        current_flags,
        cutoff_table,
        default_cutoffs,
        labelled_windows,
        muffled_grid,
        suggest_thresholds,
    )
    from kit.inputs.frozen import reserved_recordings

    cfg = _cfg(ctx)
    con = _db(cfg)
    windows = labelled_windows(con)
    # garde du jeu de test : les seuils se choisissent hors des points d'écoute de test
    windows = windows[~windows["recording_id"].isin(reserved_recordings(cfg))]
    if windows.empty:  # F41 : avant, KeyError 'recording_id' en trace
        typer.echo(
            "Erreur : aucune fenêtre étiquetée : annoter d'abord (poste, lanceur 4_annoter) ou "
            "importer les tables de annotations_recues/ (clic 1), puis relancer qc-calibrate.",
            err=True,
        )
        raise typer.Exit(1)
    typer.echo(
        f"{len(windows)} fenêtres étiquetées, {windows['recording_id'].nunique()} "
        f"enregistrements lus en entier : "
        + ", ".join(f"{g} {n}" for g, n in windows["group"].value_counts().items())
    )
    indices = calibration_indices(
        windows,
        config_path(cfg, "raw"),
        cfg["audio"]["channel"],
        tracks=recording_tracks(con, cfg, set(windows["recording_id"])),  # S60
        hf_hz=muffled_hf_hz(cfg["qc"]),  # F61 : la coupure du détecteur
        renamed=cfg["audio"].get("renamed"),  # X50
        cutoffs=default_cutoffs(cfg["qc"]) if grille else (),  # F61
        known=inventory_audio(con),  # X50 : les autres disques, comme l'encodage
        silent_dbfs=cfg["qc"]["silent_dbfs"],
    )
    _say_outside_raw(indices.attrs["outside_raw"])
    unread = indices.attrs["unread"]
    if unread:  # X50 : avant, sautés sans rien dire
        typer.echo(
            f"{len(unread)} enregistrements introuvables sous {config_path(cfg, 'raw')} et sur "
            f"les autres disques, ou illisibles, hors de la calibration (premier : {unread[0]})"
        )
    if indices.empty:
        typer.echo("Erreur : aucun enregistrement étiqueté n'a pu être lu : disque branché ?",
                   err=True)  # fmt: skip
        raise typer.Exit(1)
    table = suggest_thresholds(indices, cfg["qc"])
    for r in table.to_dict("records"):
        typer.echo(
            f"  {r['flag']:<10} {r['index']} {r['direction']} {r['current']:g} : "
            f"cibles signalées {r['targets_flagged_now']}/{r['targets']}, enregistrements à "
            f"cibles ({TARGETS_TEXT}) signalées {r['species_flagged_now']}/"
            f"{r['species_recordings']} ; "
            f"proposé {r['suggested']:.4g} → cibles {r['targets_flagged_suggested']}/"
            f"{r['targets']}{_species_at_suggested(r)} ({r['reason']})"
        )
    reports = config_path(cfg, "reports")
    _write_csv(indices.drop(columns=["path"]), reports / "qc_indices.csv", "indices")
    _write_csv(table, reports / "qc_calibration.csv", "seuils")
    _write_csv(current_flags(indices, cfg["qc"]), reports / "qc_drapeaux_actuels.csv", "drapeaux")
    if grille:
        tried = muffled_grid(indices, cfg["qc"])
        cuts = cutoff_table(indices, cfg["qc"], default_cutoffs(cfg["qc"]))
        _echo_muffled_grid(tried, cuts)
        _write_csv(tried, reports / "qc_grille_etouffe.csv", "réglages")
        _write_csv(cuts, reports / "qc_grille_coupures.csv", "coupures")


def _species_at_suggested(row: dict[str, Any]) -> str:
    """« , enregistrements à cibles signalées 1/9 » : ce que le seuil proposé écarterait à tort
    (`species_flagged_suggested`) ; vide si la table ne le donne pas."""
    n = row.get("species_flagged_suggested")
    if n is None or pd.isna(n):
        return ""
    return f", enregistrements à cibles signalées {int(n)}/{row['species_recordings']}"


def _echo_muffled_grid(tried: pd.DataFrame, cuts: pd.DataFrame) -> None:
    """Grille du son étouffé (`qc-calibrate --grille`, F61) : une ligne par réglage de la carte,
    une par coupure, et ce qu'on peut en conclure."""
    typer.echo("son étouffé, réglages de la carte (référence qc.muffled_hf_ratio, h "
               "qc.muffled_cusum_h), enregistrements retenus :")  # fmt: skip
    for r in tried.to_dict("records"):
        mark = " <- actuel" if r["current"] else ""
        mark += " <- le meilleur sur ces écoutes" if r["best"] else ""
        typer.echo(
            f"  référence {r['ref_ratio']:.3g}, h {r['h']:g} : étouffés à l'oreille "
            f"{r['targets_flagged']}/{r['targets']}, à cibles {r['species_flagged']}/"
            f"{r['species_recordings']}, autres écoutés {r['others_flagged']}/{r['others']}, "
            f"corpus {r['corpus_flagged']}/{r['corpus']}{mark}"
        )
    if not tried["best"].any():
        why = (
            "aucun enregistrement étiqueté artefact_muffled : en annoter au poste"
            if not tried["targets"].iloc[0]
            else "chaque réglage qui retient un étouffé retient aussi un enregistrement à cibles, "
            "ou aucun n'en retient"
        )
        typer.echo(f"  pas de réglage conseillé ({why})")
    typer.echo("coupure du rapport (qc.muffled_hf_hz), séparation des étouffés à l'oreille :")
    for r in cuts.to_dict("records"):
        shown = (
            f"AUC {r['auc']:.2f}, référence au milieu {r['reference']:.3g}"
            if pd.notna(r["auc"])
            else "non jugée"
        )
        typer.echo(
            f"  {r['cutoff_hz']:g} Hz : {r['targets']} étouffés, {r['others']} autres, {shown}"
            + (" <- actuelle" if r["current"] else "")
        )
    typer.echo("choisi et jugé sur les mêmes écoutes : à confirmer sur d'autres. Changer la "
               "coupure : relancer kit <détecteur> qc (il remesure tout), puis cette "
               "grille")  # fmt: skip


@app.command()
def tokens(
    ctx: typer.Context,
    encoder: Annotated[
        str,
        typer.Option(
            help="Nom dans encoders.models d'un encodeur à jetons : perch_v2, birdmae (et ses "
            "checkpoints), beats, naturebeats, audioprotopnet ; pas BirdNET."
        ),
    ],
    overlap: Annotated[
        float | None, typer.Option(help="Chevauchement du stock. Défaut : encoders.overlap.")
    ] = None,
    upstream: Annotated[
        str | None,
        typer.Option(
            help="Traitement du signal en amont, comme pour embed (le stock filtré). Défaut : "
            "celui de la config (signal_processing.upstream si position contient upstream)."
        ),
    ] = None,
) -> None:
    """Jetons des fenêtres du benchmark pour la sonde attentive (§3), sur le stock que
    `kit … embed` a écrit avec les mêmes réglages (`--upstream`, `--overlap`). Annonce la
    taille et la mémoire avant de calculer ; écrit par lots."""
    cfg = _cfg(ctx)
    con = _db(cfg)
    overlap = overlap_from_cfg(cfg) if overlap is None else overlap
    chain = upstream_chain(cfg, upstream)  # B7 : comme `embed`
    try:
        report = compute_tokens(
            con, get_encoder(encoder, cfg, chain), cfg, overlap, gates=chain, echo=typer.echo
        )
    except ValueError as error:  # D16 : un message, pas une trace
        typer.echo(f"Erreur : {error}", err=True)
        raise typer.Exit(2) from error
    typer.echo(
        f"{report['stock']} : {report['windows']} fenêtres ({report['recordings']} "
        f"enregistrements), {report['skipped']} déjà faites ; `kit <détecteur> benchmark` ajoute "
        "alors la sonde attentive"
    )
    _say_outside_raw(report.get("outside_raw", 0))


@anuraset_app.command("prepare")
def anuraset_prepare(ctx: typer.Context) -> None:
    """AnuraSet (§2) : extrait raw_data.zip et l'inventorie (--config anuraset/anuraset.yaml)."""
    from kit.evaluation.anuraset import prepare

    cfg = _cfg(ctx)
    if "anuraset" not in cfg:
        raise typer.BadParameter("lancer avec --config anuraset/anuraset.yaml")
    report = prepare(_db(cfg, create=True), cfg)
    typer.echo(
        f"{report['extracted']} fichiers extraits, {report['added']} inventoriés, "
        f"{report['errors']} illisibles"
    )


@app.command()
def prevalence(
    ctx: typer.Context,
    encoder: Annotated[
        str | None,
        typer.Option(
            help="Stock d'embeddings (identifiant) dont la grille compte les fenêtres : une "
            "fenêtre de 5 s contient plus souvent la cible qu'une de 3 s. Défaut : la grille w3."
        ),
    ] = None,
    cible: Annotated[
        str | None,
        typer.Option(help="Cible mesurée (défaut : chacune, une ligne par cible)."),
    ] = None,
    sources: Annotated[
        str,
        typer.Option(
            help="Sources d'annotation comptées, ex. « random,audit,external » : une campagne "
            "tirée au hasard puis annotée en entier hors du kit (Raven…) est « external ».",
        ),
    ] = "random,audit",
) -> None:
    """R73 : part des fenêtres positives dans le stock, mesurée sur les seules fenêtres écoutées
    sans que le détecteur les ait choisies (strate aléatoire, audit ; `--sources` pour une
    campagne tirée au hasard et annotée ailleurs). À reporter dans decision.prevalence de la
    config, par encodeur ({birdnet: …, perch_v2: …}), pour choisir le seuil
    (kit <détecteur> train, n° 229). Plusieurs cibles : une valeur par cible ({code: …}),
    chacune mesurée sur ses fenêtres ; la réunion n'est dite que pour mémoire. Les points
    d'écoute de test du plan ne sont pas comptés, car la valeur sert à choisir."""
    from kit.core.db import encoder_params
    from kit.inputs.frozen import reserved_recordings
    from kit.inputs.labels import SOURCES
    from kit.service import RANDOM_SOURCES, estimate_prevalence

    cfg = _cfg(ctx)
    con = _db(cfg)
    chosen = tuple(_split(sources))
    unknown = [s for s in chosen if s not in SOURCES]
    if not chosen or unknown:
        raise typer.BadParameter(
            f"sources inconnues : {', '.join(unknown) or 'aucune'} "
            f"(connues : {', '.join(SOURCES)})",
            param_hint="--sources",
        )
    grid = encoder_params(con, encoder) if encoder else cfg["grids"]["w3"]
    targets = _targets(cible)
    out = estimate_prevalence(
        con,
        sources=chosen,
        window_s=grid["window_s"],
        hop_s=grid["hop_s"],
        target=targets[0] if cible else None,
        exclude_recordings=reserved_recordings(cfg),
    )
    typer.echo(f"grille : fenêtres de {grid['window_s']:g} s au pas de {grid['hop_s']:g} s")
    if encoder is None:  # F19 : la prévalence d'une fenêtre de 3 s n'est pas celle d'une de 5 s
        stocks = [
            r[0] for r in con.execute("SELECT model_id FROM models WHERE kind = 'encoder'")
        ]
        others = {s: float(encoder_params(con, s)["window_s"]) for s in sorted(stocks)}
        others = {s: w for s, w in others.items() if w != float(grid["window_s"])}
        if others:
            typer.echo(
                "autre fenêtre pour "
                + ", ".join(f"{s} ({w:g} s)" for s, w in others.items())
                + " : y mesurer la prévalence avec --encoder <stock>, à reporter par encodeur"
            )
    chosen_text = ", ".join(chosen)
    if not out["n_windows"]:
        typer.echo(
            f"aucune fenêtre écoutée au hasard (sources {chosen_text}) : rien à estimer ; une "
            "campagne tirée au hasard et annotée en entier ailleurs : --sources "
            "random,audit,external"
        )
        return
    chosen_not_random = [s for s in chosen if s not in RANDOM_SOURCES]
    if chosen_not_random:  # F19
        typer.echo(
            f"attention : {', '.join(chosen_not_random)} ne sont pas tirées au hasard par le kit ; "
            "la prévalence ne vaut que si ces enregistrements l'ont été, et ont été écoutés en "
            "entier"
        )
    lines = (out.get("targets") or {}).items() or [(None, out)]
    if out.get("targets"):  # S40 : la réunion pour mémoire, une valeur par cible à reporter
        typer.echo(
            f"toutes cibles confondues (pour mémoire, à ne pas reporter) : "
            f"{out['n_positive']} positives sur {out['n_windows']} fenêtres"
        )
    for code, one in lines:
        which = f"cible {code} : " if code else ""
        typer.echo(
            f"{which}{one['n_positive']} positives sur {one['n_windows']} fenêtres écoutées au "
            f"hasard : prévalence {one['prevalence']:.4f} [{one['lo']:.4f} ; {one['hi']:.4f}]"
        )
        if one["n_positive"] < 20:
            typer.echo(
                "moins de 20 positives : intervalle large, à consolider avant de s'en servir"
            )
    if out.get("targets"):
        typer.echo(
            "à reporter par cible : decision.prevalence: {"
            + ", ".join(f"{c}: {o['prevalence']:.4g}" for c, o in out["targets"].items())
            + "}"
        )


@anuraset_app.command("heads")
def anuraset_heads(
    ctx: typer.Context,
    encoder: Annotated[str, typer.Option(help="Stock d'encodeur AnuraSet (identifiant).")],
    species: Annotated[
        str | None, typer.Option(help="Codes AnuraSet ; défaut : anuraset.species.")
    ] = None,
    methods: Annotated[
        str | None,
        typer.Option(help="Têtes, régularisations comprises (défaut : anuraset.heads)."),
    ] = None,
) -> None:
    """R78 : benchmark des têtes sur AnuraSet, un fold par site (généralisation entre sites)."""
    from kit.evaluation.anuraset import (
        read_strong_labels,
        run_anuraset_heads,
        write_anuraset_heads_report,
    )

    cfg = _cfg(ctx)
    if "anuraset" not in cfg:
        raise typer.BadParameter("lancer avec --config anuraset/anuraset.yaml")
    chosen = _split(species) or list(cfg["anuraset"]["species"])
    if not chosen:
        raise typer.BadParameter("aucune espèce : --species ou anuraset.species (voir profile)")
    con = _db(cfg)
    calls = read_strong_labels(project_path(cfg["anuraset"]["labels"]))
    out = run_anuraset_heads(con, cfg, encoder, chosen, calls, _split(methods) or None)
    n_boot = cfg["benchmark"]["n_boot"]
    path = write_anuraset_heads_report(out, encoder, config_path(cfg, "reports"), n_boot)
    _warn_holm(out["comparisons"], n_boot)
    table = out["table"]
    for r in table[table["level"] == "recording"].to_dict("records"):
        typer.echo(f"  {r['species']:<8} {r['head']:<22} AP {r['ap']:.3f}")
    typer.echo(f"rapport : {path}")


def _profile_args(cfg: dict) -> dict:
    """Réglages de `anuraset.dominant_frequencies` (S89) : chants lus par espèce, durée
    maximale d'un chant bref, plancher de fréquence, piste lue (`audio.channel`)."""
    acfg = cfg["anuraset"]
    return {
        "per_species": acfg["profile_per_species"],
        "max_call_s": float(acfg.get("profile_max_call_s", 1.0)),
        "fmin_hz": float(acfg.get("profile_fmin_hz", 100.0)),
        "channel": cfg["audio"]["channel"],
    }


def _species_levels(cfg: dict) -> list[tuple]:
    """Niveaux du choix des espèces AnuraSet tirés de la première cible du détecteur (F20 :
    bande et durée de note de `signal_of`, libellé « proche de <cible> »)."""
    from kit.evaluation.anuraset import species_levels
    from kit.inputs.labels import TARGET_CODES, TARGET_NAMES

    return species_levels(signal_of(cfg, TARGET_CODES[0]), TARGET_NAMES[0])


@anuraset_app.command("profile")
def anuraset_profile(
    ctx: typer.Context,
    audio: Annotated[
        bool, typer.Option(help="Mesurer la fréquence dominante (lit quelques chants).")
    ] = True,
) -> None:
    """Profil des espèces d'AnuraSet et suggestion d'espèces proches de la cible du détecteur
    (§2 ; bande et durée de note de sa première cible, F20)."""
    from kit.evaluation.anuraset import (
        dominant_frequencies,
        read_strong_labels,
        species_profile,
        suggest_species,
    )

    cfg = _cfg(ctx)
    if "anuraset" not in cfg:  # F38 : comme prepare, heads et campaign
        raise typer.BadParameter("lancer avec --config anuraset/anuraset.yaml")
    acfg = cfg["anuraset"]
    calls = read_strong_labels(project_path(acfg["labels"]))
    profile = species_profile(calls, acfg["max_call_s"])
    if audio:
        con = _db(cfg)
        recordings = pd.read_sql_query("SELECT path FROM recordings", con)
        raw = config_path(cfg, "raw")
        freqs = dominant_frequencies(calls, raw, recordings, **_profile_args(cfg))
        profile = profile.merge(freqs, left_on="species", right_index=True, how="left")
        # F20 : premier niveau tiré de la cible du détecteur (A. blanci : 3–6 kHz, ≤ 0,3 s)
        label, band, duration, calls_min, sites_min = _species_levels(cfg)[0]
        chosen = suggest_species(profile, band, duration, calls_min, sites_min)
        typer.echo(f"Espèces {label}, ≥ {sites_min} sites :")
        if chosen.empty:
            typer.echo(
                "  aucune (premier niveau vide) : `anuraset campaign` élargira, ou --species"
            )
        for r in chosen.to_dict("records"):
            typer.echo(
                f"  {r['species']:<8} {r['n_calls']:>6} chants, {r['n_sites']} sites, "
                f"{r['duration_median_s']:.2f} s, {r['dominant_hz']:.0f} Hz"
            )
    _write_csv(profile, config_path(cfg, "reports") / "anuraset_especes.csv", "profil")


@anuraset_app.command("campaign")
def anuraset_campaign(
    ctx: typer.Context,
    encoders: Annotated[
        str, typer.Option(help="Encodeurs à passer (noms de encoders.models), ex. perch_v2.")
    ] = "perch_v2",
    species: Annotated[
        str | None, typer.Option(help="Codes AnuraSet ; défaut : anuraset.species, sinon choisis.")
    ] = None,
    n_species: Annotated[int, typer.Option(help="Espèces choisies si aucune n'est fixée.")] = 3,
    methods: Annotated[
        str | None, typer.Option(help="Têtes (défaut : anuraset.CAMPAIGN_HEADS).")
    ] = None,
) -> None:
    """Campagne AnuraSet d'un seul tenant (DECISIONS n° 136) : extraction et inventaire,
    profil des espèces et choix (note brève dans la bande de la cible d'abord), embeddings,
    encodeurs puis têtes et régularisations, un fold par site. Reprenable : ce qui est fait est
    sauté."""
    from kit.evaluation.anuraset import (
        choose_species,
        dominant_frequencies,
        prepare,
        read_strong_labels,
        run_anuraset_campaign,
        species_profile,
        write_campaign_report,
    )

    cfg = _cfg(ctx)
    if "anuraset" not in cfg:
        raise typer.BadParameter("lancer avec --config anuraset/anuraset.yaml")
    acfg = cfg["anuraset"]
    con = _db(cfg, create=True)
    report = prepare(con, cfg)
    typer.echo(f"1. inventaire : {report['extracted']} extraits, {report['added']} ajoutés")
    calls = read_strong_labels(project_path(acfg["labels"]))
    profile = species_profile(calls, acfg["max_call_s"])
    recordings = pd.read_sql_query("SELECT path FROM recordings", con)
    freqs = dominant_frequencies(calls, config_path(cfg, "raw"), recordings, **_profile_args(cfg))
    profile = profile.merge(freqs, left_on="species", right_index=True, how="left")
    _write_csv(profile, config_path(cfg, "reports") / "anuraset_especes.csv", "profil")
    fixed = _split(species) or list(acfg.get("species") or [])
    if fixed:
        chosen = profile[profile["species"].isin(fixed)].assign(criterion="fixée")
    else:
        levels = _species_levels(cfg)  # F20 : bande et notes de la cible
        chosen = choose_species(profile, n_species, levels)
        first = levels[0][0]
        if not chosen["criterion"].eq(first).any():
            typer.echo(f"   aucune espèce {first} : niveaux suivants")
    if chosen.empty:
        raise typer.BadParameter("aucune espèce sur deux sites avec assez de chants")
    typer.echo("2. espèces : " + ", ".join(chosen["species"]))
    from kit.evaluation.anuraset import campaign_recordings

    weak = acfg.get("weak_labels")
    # Aucun drapeau QC n'écarte un enregistrement AnuraSet : jeu déjà trié par ses auteurs, et
    # la durée attendue (60 s) est celle des Song Meter ONF ; 9 fichiers d'INCT20955 durent
    # 26 à 57 s (DECISIONS n° 141).
    everything = select_recordings(con, exclude_flags=())
    wanted = campaign_recordings(everything, calls, weak or None)
    typer.echo(f"   {len(wanted)} enregistrements à encoder (chants datés ou sans espèce)")
    encoder_ids = []
    for name in _split(encoders):
        model = get_encoder(name, cfg, upstream_chain(cfg, "none"))
        done = embed_recordings(
            con,
            model,
            wanted,
            config_path(cfg, "raw"),
            config_path(cfg, "embeddings"),
            overlap=overlap_from_cfg(cfg),
            channel=cfg["audio"]["channel"],
            resample=cfg["encoders"].get("resample", "recording"),
            renamed=cfg["audio"].get("renamed"),
            rules=cfg["audio"].get("channel_rules"),
            channel_thresholds=cfg["qc"],
        )
        typer.echo(
            f"3. {done.encoder_id} : {done.recordings} encodés, {done.skipped} déjà faits "
            f"({done.windows_per_s:.1f} fenêtres/s)"
        )
        encoder_ids.append(done.encoder_id)
    out = run_anuraset_campaign(con, cfg, encoder_ids, calls, chosen, _split(methods) or None)
    path = write_campaign_report(out, config_path(cfg, "reports"), cfg["benchmark"]["n_boot"])
    _warn_holm(out["heads"]["comparisons"], cfg["benchmark"]["n_boot"])
    typer.echo(f"4. meilleur encodeur : {out['best_encoder']}")
    for r in out["head_ranking"].to_dict("records"):
        typer.echo(f"  {r['head']:<22} rang moyen {r['mean_rank']:.1f}  AP {r['ap']:.3f}")
    typer.echo(f"rapport : {path}")


@anuraset_app.command("benchmark")
def anuraset_benchmark(
    ctx: typer.Context,
    encoders: Annotated[str, typer.Option(help="Identifiants séparés par des virgules.")],
    species: Annotated[
        str | None, typer.Option(help="Codes AnuraSet ; défaut : anuraset.species.")
    ] = None,
) -> None:
    """Pré-benchmark AnuraSet (§2) : sondes par encodeur et par espèce, folds par site."""
    from kit.evaluation.anuraset import (
        read_strong_labels,
        run_anuraset_benchmark,
        write_anuraset_report,
    )

    cfg = _cfg(ctx)
    if "anuraset" not in cfg:  # F38 : avant toute base, comme prepare, heads et campaign
        raise typer.BadParameter("lancer avec --config anuraset/anuraset.yaml")
    chosen = _split(species) or list(cfg["anuraset"]["species"])
    if not chosen:
        raise typer.BadParameter("aucune espèce : --species ou anuraset.species (voir profile)")
    con = _db(cfg)
    calls = read_strong_labels(project_path(cfg["anuraset"]["labels"]))
    results, comparisons = run_anuraset_benchmark(con, cfg, _split(encoders), chosen, calls)
    n_boot = cfg["benchmark"]["n_boot"]
    path = write_anuraset_report(results, comparisons, config_path(cfg, "reports"), n_boot)
    _warn_holm(comparisons, n_boot)
    for r in results[results["level"] == "window"].to_dict("records"):
        typer.echo(f"  {r['encoder_id']:<24} {r['species']:<8} {r['probe']:<16} AP {r['ap']:.3f}")
    typer.echo(f"rapport : {path}")


@app.command()
def cluster(
    ctx: typer.Context,
    encoder: Annotated[str, typer.Option(help="Identifiant d'encodeur (nom-version).")],
    mode: Annotated[str, typer.Option(help="c0 : exploration globale ; c1 : détection ?")] = "c0",
    n: Annotated[
        int | None, typer.Option(help="C0 : fenêtres tirées ; C1 : négatifs annotés gardés.")
    ] = None,
    cible: Annotated[
        str | None,
        typer.Option(
            help="C1 : cible dont les positifs sont groupés (son cibles.yaml) ; facultative s'il "
            "n'y en a qu'une. C0 ne lit pas de cible."
        ),
    ] = None,
) -> None:
    """Clustering HDBSCAN sur ACP (§5 bis) : groupes, AMI avec les micros, verdict C1 (une
    cible, S36 de l'audit de portabilité)."""
    cfg = _cfg(ctx)
    con = _db(cfg)
    if mode not in ("c0", "c1"):
        raise typer.BadParameter("c0 ou c1", param_hint="--mode")
    if cible and mode == "c0":
        raise typer.BadParameter("c0 ne lit pas de cible", param_hint="--cible")
    target = (_targets(cible)[0] if cible else resolve_target(None)) if mode == "c1" else None
    summary, table, windows = _learning(run_clustering, con, encoder, cfg, mode, n, target)
    if summary.get("target"):
        typer.echo(f"cible {summary['target']}")
    typer.echo(
        f"{summary['n_windows']} fenêtres, {summary['n_clusters']} groupes, "
        f"{summary['noise_share']:.0%} de bruit, AMI groupes/micros {summary['ami_mic']:.2f}"
    )
    if mode == "c1":
        typer.echo(
            f"meilleur groupe : rappel {summary['best_recall']:.2f}, enrichissement "
            f"{summary['best_enrichment']:.1f} (au plus {summary['max_enrichment']:.1f}), "
            f"précision {summary['best_precision']:.2f} → C1 {summary['verdict']}"
        )
        if summary["verdict"] == "indécidable":  # X2 : seuil hors d'atteinte, pas un échec
            typer.echo(
                f"  enrichissement de {cfg['cluster']['c1_min_enrichment']} hors d'atteinte : "
                "les positifs dépassent 1/seuil de l'échantillon ; juger sur la précision, "
                "ou garder plus de négatifs (--n) s'il y en a"
            )
    if "share_site" in summary:  # site contre micro (27/09)
        typer.echo(
            f"variance des embeddings : site {summary['share_site']:.0%}, micro dans son site "
            f"{summary['share_mic']:.0%}, dans un micro {summary['share_within']:.0%} "
            f"({summary['n_sites']} sites, {summary['n_mics']} micros)"
            + (f" ; AMI groupes/sites {summary['ami_site']:.2f}" if "ami_site" in summary else "")
        )
    reports = config_path(cfg, "reports")
    stem = f"cluster_{mode}_{encoder}{target_part(target, '_') if target else ''}"
    _write_csv(table, reports / f"{stem}.csv", "groupes")
    _write_csv(windows, reports / f"{stem}_fenetres.csv", "fenêtres")


@app.command()
def pca(
    ctx: typer.Context,
    encoder: Annotated[str, typer.Option(help="Identifiant d'encodeur (nom-version).")],
    n: Annotated[
        int | None, typer.Option(help="Fenêtres tirées (défaut : cluster.c0_sample).")
    ] = None,
) -> None:
    """Part de la variance des embeddings perdue selon le nombre de composantes de l'ACP gardées
    (R18, clustering), telle quelle et après centrage par micro (R19) : CSV et PNG."""
    from kit.service import PCA_KEPT, PCA_MARKS, run_pca_curve, write_pca_curve

    cfg = _cfg(ctx)
    summary, curve = run_pca_curve(_db(cfg), encoder, cfg, n)
    typer.echo(
        f"{summary['n_windows']} fenêtres, {summary['n_mics']} micros, "
        f"dimension {summary['dim']} ; le centrage par micro retire "
        f"{summary['mic_share']:.0%} de la variance"
    )
    for column, name in (("lost_raw", "tels quels"), ("lost_centred", "centrés par micro")):
        kept = ", ".join(f"{k} % → {summary[f'{column}_k{k}']}" for k in PCA_KEPT)
        lost = ", ".join(
            f"{k} : {summary[f'{column}_at{k}']:.1f} %"
            for k in PCA_MARKS
            if f"{column}_at{k}" in summary
        )
        typer.echo(f"{name} : variance gardée {kept} composantes ; perdue à {lost}")
    typer.echo(f"courbe : {write_pca_curve(cfg, summary, curve)} (et .png)")


@app.command()
def agreement(
    ctx: typer.Context,
    annotators: Annotated[
        str, typer.Option(help="Deux annotateurs, ex. « annotateur_a,annotateur_b ».")
    ],
) -> None:
    """Accord de deux annotateurs sur ce qu'ils ont tous deux écouté dans le poste (§5,
    calibration) : leurs fenêtres tracées, projetées sur la grille w3, comparées fenêtre par
    fenêtre de la grille."""
    names = _split(annotators)
    if len(names) != 2:
        raise typer.BadParameter("deux noms séparés par une virgule", param_hint="--annotators")
    cfg = _cfg(ctx)
    con = _db(cfg)
    w3 = cfg["grids"]["w3"]
    summary, table = annotator_agreement(con, *names, w3["window_s"], w3["hop_s"])
    if not summary["n_windows"]:
        typer.echo("aucun extrait écouté par les deux")
        raise typer.Exit(1)
    typer.echo(
        f"{summary['n_windows']} fenêtres communes : même label {summary['label_agreement']:.0%}, "
        f"même réponse cible ({TARGETS_TEXT}) ou non {summary['target_agreement']:.0%}"
        + (" (toutes cibles confondues)" if summary.get("targets") else "")
        + ", accord sur "
        f"les positifs {summary['positive_agreement']:.2f} ({summary['n_positive_first']} "
        f"contre {summary['n_positive_second']} positifs) ; {summary['n_edge']} fenêtres au bord "
        "d'une fenêtre tracée, mises de côté"
    )
    for code, one in (summary.get("targets") or {}).items():  # S38 : une ligne par cible
        typer.echo(
            f"  cible {code} : {one['n_windows']} fenêtres, même réponse {code} ou non "
            f"{one['target_agreement']:.0%}, accord sur les positifs "
            f"{one['positive_agreement']:.2f} ({one['n_positive_first']} contre "
            f"{one['n_positive_second']} positifs)"
        )
    _write_csv(
        table.reset_index(),
        config_path(cfg, "reports") / f"accord_{names[0]}_{names[1]}.csv",
        "tableau croisé",
    )


@app.command()
def throughput(
    ctx: typer.Context,
    encoders: Annotated[str, typer.Option(help="Noms séparés par des virgules.")],
    n_windows: Annotated[int, typer.Option(help="Fenêtres de bruit par mesure.")] = 64,
) -> None:
    """Débit, mémoire, dimension et jetons de chaque encodeur (§2), projetés sur une campagne.

    Bruit synthétique : aucun enregistrement n'est lu. Un processus par encodeur.
    """
    cfg = _cfg(ctx)
    config = ctx.parent.params.get("config") if ctx.parent else None
    profile: dict[str, float] = {}
    if config_path(cfg, "db").exists():  # F68 : f_e, volume et heures de pic du corpus
        from kit.evaluation.throughput import corpus_profile
        from kit.pipeline import read_only_database

        con = read_only_database(cfg)
        if con is not None:
            try:
                profile = corpus_profile(con, cfg)
            finally:
                con.close()
    if profile:
        typer.echo(
            f"corpus : {profile['hours']:.1f} h d'audio, f_e la plus fréquente "
            f"{profile.get('sample_rate', 48000):g} Hz"
        )
    rows = []
    for name in _split(encoders):
        typer.echo(f"{name} : chargement et mesure…")
        row = measure_in_subprocess(
            name, Path(config).resolve() if config else None, n_windows, profile=profile
        )
        rows.append(row)
        if "error" in row:
            typer.echo(f"  échec : {row['error']}")
        else:
            typer.echo(
                f"  {row['windows_per_s']:.1f} fenêtres/s, ×{row['realtime_factor']:.0f} temps "
                f"réel, campagne {row['campaign_h']:.0f} h, {row['peak_memory_mb']:.0f} Mo, "
                f"dim {row['dim']}{' (jetons)' if row['has_tokens'] else ''}"
            )
    paths = write_throughput_report(
        rows, config_path(cfg, "reports"), machine_description(), profile
    )
    typer.echo(f"rapport : {paths['markdown']}")


@app.command()
def candidates(
    ctx: typer.Context,
    random: Annotated[int, typer.Option(help="Fenêtres tirées au hasard (heures de pic).")] = 10,
    whole: Annotated[
        int,
        typer.Option(
            "--entiers",
            help="Enregistrements à écouter en entier, par micro et heure (audit, jeu gelé).",
        ),
    ] = 0,
    reason: Annotated[
        str, typer.Option(help="Motif des enregistrements entiers : audit_aleatoire, jeu_gele…")
    ] = "audit_aleatoire",
    flag: Annotated[
        str | None,
        typer.Option(
            "--drapeau",
            help="Enregistrements écartés par ce drapeau (ex. clock_off), à écouter en entier.",
        ),
    ] = None,
    sites: Annotated[str | None, typer.Option(help="Sites, ex. « site_a,site_b ».")] = None,
    name: Annotated[
        str | None,
        typer.Option(
            help="Nom de la file : files/<nom>/candidats.csv (défaut : candidats_<AAAAMMJJ>)."
        ),
    ] = None,
    seed: Annotated[int, typer.Option(help="Graine du tirage.")] = 0,
    plan: Annotated[
        bool,
        typer.Option(
            "--plan",
            help="Tirage par plan : partition des points, lot 1 et jeu de test, "
            "réglés par la section `plan` de la configuration (les autres options sont ignorées).",
        ),
    ] = False,
    force: Annotated[
        bool,
        typer.Option(
            "--force",
            help="Avec --plan : réécrire files/lot1 et files/test_v1 même si le tirage diffère "
            "de la file déjà écrite ; sans --plan : remplacer la file files/<nom>/ déjà écrite "
            "par candidates (jamais une file du plan, d'un tirage ou du poste).",
        ),
    ] = False,
) -> None:
    """File d'écoute pour le poste d'annotation (§5) : tirage par plan du lot 1 (`--plan`),
    strate aléatoire, enregistrements entiers (audit aléatoire et jeu gelé, §6). Hors `--plan`,
    les points d'écoute de test du plan sont écartés du tirage, sauf pour un jeu gelé (`--reason`
    qui commence par « jeu_gele ») et pour `--drapeau`, qui fait vérifier un contrôle."""
    cfg = _cfg(ctx)
    if plan and cfg.get("plan"):
        from kit.annotation.plan import plan_datasets

        try:
            plan_datasets(cfg)  # B1 : les jeux du plan se lisent dans la configuration
        except ValueError as error:
            typer.echo(f"Erreur : {error}", err=True)
            raise typer.Exit(2) from error
    if plan and not cfg.get("plan"):
        name = (cfg.get("detecteur") or {}).get("nom", "?")
        typer.echo(
            f"Erreur : pas de section `plan` dans la configuration du détecteur {name}. "
            "`candidates --plan` tire le lot 1 et le jeu de test selon le plan d'échantillonnage "
            "de Blanci (ses jeux dans plan.jeux, DECISIONS n° 196). Pour un autre détecteur : "
            "--random, --entiers ou --drapeau, ou une file du poste (4_annoter).",
            err=True,
        )
        raise typer.Exit(2)
    con = _db(cfg)
    if plan:
        _plan_queues(con, cfg, force)
        return
    wanted = _split(sites) or None
    from kit.inputs.frozen import reserved_recordings

    held = reserved_recordings(cfg)
    parts = []
    if random:
        parts.append(random_candidates(con, cfg, random, wanted, seed=seed, exclude=held))
        note = undated_note(con, cfg, wanted)
        if note:
            typer.echo(note)
    if whole:
        exclude = () if reason.startswith("jeu_gele") else held
        parts.append(
            recording_candidates(
                con, cfg, whole, wanted, reason=reason, seed=seed, exclude=exclude
            )
        )
    if flag:
        parts.append(flagged_candidates(con, flag, wanted, seed=seed, cfg=cfg))
    if not parts:
        raise typer.BadParameter("rien à tirer : --random, --entiers ou --drapeau")
    queue = pd.concat(parts, ignore_index=True).sample(frac=1.0, random_state=seed)
    if queue.empty:
        typer.echo("aucun candidat")
        raise typer.Exit(1)
    for (site, reason), n in queue.groupby(["site", "reason"]).size().items():
        typer.echo(f"  {site:<14} {reason:<20} {n}")
    from datetime import datetime

    from kit.annotation.selection import write_queue

    # F35 : <files>/<nom>/candidats.csv et LISEZMOI.md, comme select, pour que le poste la
    # liste (avant : <files>/candidats_<nom>.csv, invisible au poste). Nom par défaut daté
    # (avant : lot1, le dossier de la file du plan) ; --force ne remplace qu'une file écrite
    # par candidates (relecture du lot 12a : lot1 de Blanci, en cours d'écoute, était à un
    # --force près d'être remplacé par un tirage aléatoire).
    name = name or f"candidats_{datetime.now():%Y%m%d}"
    folder = _queue_dir(cfg) / name
    if (folder / "candidats.csv").exists():
        if not force or not _written_by_candidates(folder):
            typer.echo(
                f"Erreur : la file {name} existe déjà ({folder}) : rien n'est réécrit ; "
                + (
                    "choisir un autre --name, ou --force pour la remplacer (on l'écoute "
                    "peut-être déjà)"
                    if _written_by_candidates(folder)
                    else "elle n'a pas été écrite par candidates (file du plan, d'un tirage ou "
                    "du poste), --force ne la remplace pas : choisir un autre --name"
                ),
                err=True,
            )
            raise typer.Exit(1)
    about = {
        "méthode": "candidates : " + ", ".join(sorted(set(queue["reason"].astype(str)))),
        "graine": seed,
        "sites": sites or "tous",
    }
    path = write_queue(cfg, queue.reset_index(drop=True), name, about)
    typer.echo(f"{len(queue)} candidats : {path}")


def _written_by_candidates(folder: Path) -> bool:
    """La file `folder` a-t-elle été écrite par `candidates` sans `--plan` ? Son LISEZMOI.md le
    dit (« méthode : candidates : … », `write_queue`) ; seules celles-là se remplacent par
    `candidates --force` (F35, relecture du lot 12a)."""
    readme = folder / "LISEZMOI.md"
    try:
        text = readme.read_text(encoding="utf-8")
    except OSError:
        return False
    return "\n- méthode : candidates : " in text


def _plan_queues(con, cfg: dict[str, Any], force: bool = False) -> None:
    """Partition versionnée, files `files/lot1/` et `files/test_v1/` (DECISIONS n° 196). Une
    file déjà écrite et identique au tirage est laissée telle quelle ; différente, elle n'est
    réécrite qu'avec `--force` (on écoute peut-être déjà l'ancienne)."""
    import io

    from kit.annotation.plan import draw_plan
    from kit.annotation.selection import queue_dir, write_queue

    partition_path = detector_path(cfg, cfg["plan"]["partition_file"])

    drawn = draw_plan(con, cfg, partition_path)
    partition = drawn["partition"]
    typer.echo(
        f"partition {'tirée et écrite' if drawn['partition_drawn'] else 'relue'} : {partition_path}"
    )
    for (dataset, site), part in partition.groupby(["dataset", "site"]):
        counts = ", ".join(f"{k} {v}" for k, v in part["niveau"].value_counts().items())
        typer.echo(f"  {dataset} {site:<12} {counts}")
    settings = {
        "méthode": "tirage par plan, sans détecteur ni score (DECISIONS §5.2–5.5, n° 196)",
        "graine": cfg["plan"]["seed"],
        "partition": cfg["plan"]["partition_file"],
    }
    files = {"lot1": "lot1", "test": "test_v1"}
    same = {}
    for key, title in files.items():
        path = queue_dir(cfg) / title / "candidats.csv"
        if not path.exists():
            continue
        new = pd.read_csv(io.StringIO(drawn[key].to_csv(index=False)))
        same[key] = pd.read_csv(path).equals(new)
        if not same[key] and not force:
            typer.echo(
                f"{path} existe et diffère du tirage : rien n'est réécrit (--force pour "
                "remplacer la file, qu'on écoute peut-être déjà)",
                err=True,
            )
            raise typer.Exit(1)
    for key, title in files.items():
        queue = drawn[key]
        if same.get(key):
            typer.echo(f"{title} : {len(queue)} candidats, inchangée")
            continue
        path = write_queue(cfg, queue, title, settings)
        typer.echo(f"{title} : {len(queue)} candidats, {path}")
        for niveau, n in queue["niveau"].value_counts().sort_index().items():
            typer.echo(f"  {niveau:<14} {n}")


@app.command()
def annotate(
    ctx: typer.Context,
    port: Annotated[
        int | None,
        typer.Option(
            min=1,
            max=65535,
            help="Port du poste (défaut : 8501 s'il est libre, sinon celui du projet, toujours le "
            "même). Un port déjà pris est refusé.",
        ),
    ] = None,
) -> None:
    """Ouvre le poste d'annotation dans le navigateur (groupe `app` : uv sync --group app),
    avec le thème du tableau de bord (`annotation/style.py`) ; une variable STREAMLIT_THEME_…
    déjà posée garde la main. Le poste ouvre le même détecteur (variable KIT_DETECTEUR) et
    écrit dans son dossier d'annotations (`detecteurs/<Nom>/annotations/`). Un détecteur sans
    base : l'inventaire d'abord (message, code 1). Deux postes ne partagent jamais un port
    (`core/ports.py`) : sinon des écoutes iraient dans la base de l'autre projet."""
    import os
    import subprocess

    from kit.annotation.style import theme_env
    from kit.core import ports

    _annotation_db(_cfg(ctx))
    app_file = Path(__file__).parent / "annotation" / "app.py"
    config = ctx.parent.params.get("config") if ctx.parent else None
    script_args = ["--config", str(Path(config).resolve())] if config else []
    # Pas de question sur l'adresse mail au premier lancement de Streamlit : elle bloquait la
    # fenêtre du poste chez un encadrant (paquet d'écoute) tant qu'on n'appuyait pas sur Entrée.
    quiet = {"STREAMLIT_SERVER_SHOW_EMAIL_PROMPT": "false"}
    # Le poste lit les cibles et la config du même détecteur que la commande (son dossier).
    folder = _cfg(ctx)["detecteur"]["dossier"]
    env = {**theme_env(), **quiet, **os.environ, detecteurs.ENV_VAR: folder}
    # Les réglages d'oreille du visualiseur (volume, gain, zones tampons) sont gardés par le
    # navigateur par adresse : un autre port en a d'autres. Le passe-bande y est en plus retenu
    # par détecteur (`viewer_args`, `detector`) : un détecteur ouvert sur le port d'un autre part
    # de la bande de ses propres cibles.
    try:
        with ports.reserved(ports.candidates(folder), port) as chosen:
            command = [sys.executable, "-m", "streamlit", "run", str(app_file),
                       "--server.port", str(chosen), "--", *script_args]  # fmt: skip
            name = detecteurs.detector_name(folder)
            typer.echo(f"Poste d'annotation de {name} : http://localhost:{chosen}")
            code = subprocess.call(command, env=env)
    except ports.PortPris as error:
        typer.echo(f"Erreur : {error}", err=True)
        raise typer.Exit(1) from error
    raise typer.Exit(code)


@app.command()
def tableau(
    ctx: typer.Context,
    port: Annotated[
        int | None,
        typer.Option(
            min=1,
            max=65535,
            help="Port du tableau de bord (défaut : 8501 s'il est libre, sinon celui du projet, "
            "toujours le même). Un port déjà pris est refusé.",
        ),
    ] = None,
) -> None:
    """Ouvre le tableau de bord des encodeurs et des têtes du détecteur dans le navigateur
    (`kit/tableau/`, groupe `app` : uv sync --group app) : vue d'ensemble, encodeurs comparés
    sur les mêmes enregistrements, têtes par encodeur, coût et stocks, licences, logits. Lecture
    seule : rien n'est écrit. Le lanceur 5_visualiser l'ouvre aussi. Ctrl+C l'arrête."""
    from kit.tableau.lancement import open_dashboard

    config = ctx.parent.params.get("config") if ctx.parent else None
    raise typer.Exit(open_dashboard(_cfg(ctx), config, port))


@app.command()
def status(ctx: typer.Context) -> None:
    """Résumé de la base : enregistrements, drapeaux QC, annotations (extraits écoutés par
    source, intervalles valables par étiquette, labels de fenêtre d'avant le poste)."""
    con = _db(_cfg(ctx))
    typer.echo("Enregistrements (jeu / site : fichiers, micros, heures) :")
    for r in con.execute(
        """SELECT dataset, site, COUNT(*) n, COUNT(DISTINCT mic_id) mics,
                  SUM(duration_s) / 3600.0 hours, MIN(sample_rate) sr_min, MAX(sample_rate) sr_max
           FROM recordings GROUP BY dataset, site ORDER BY dataset, site"""
    ):
        sr = (
            f"{r['sr_min']} Hz" if r["sr_min"] == r["sr_max"] else f"{r['sr_min']}–{r['sr_max']} Hz"
        )
        typer.echo(
            f"  {r['dataset']} / {r['site']} : {r['n']}, {r['mics']} micros, "
            f"{r['hours']:.1f} h, {sr}"
        )
    flags: Counter[str] = Counter()
    heard: Counter[str] = Counter()
    for (qc,) in con.execute("SELECT qc_flags FROM recordings WHERE qc_flags IS NOT NULL"):
        parsed = parse_flags(qc)
        flags.update(k for k, v in parsed.items() if v is True)
        if "annotated" in parsed:
            heard.update(["annotated", *parsed["annotated"]])
    if flags:
        typer.echo("Drapeaux calculés : " + ", ".join(f"{k}={v}" for k, v in flags.items()))
    if heard:
        typer.echo(
            f"Drapeaux posés à l'écoute ({heard.pop('annotated')} enregistrements annotés) : "
            + (", ".join(f"{k}={v}" for k, v in heard.items()) or "aucun")
        )
    spans = con.execute(
        "SELECT source, COUNT(*) n FROM spans GROUP BY source ORDER BY n DESC, source"
    ).fetchall()
    typer.echo(f"Extraits écoutés (source : extraits) :{'' if spans else ' aucun'}")
    for r in spans:
        typer.echo(f"  {r['source']} : {r['n']}")
    counts = current_intervals(*load_spans(con))["label"].value_counts()
    typer.echo(f"Intervalles valables (étiquette : nombre) :{'' if len(counts) else ' aucun'}")
    for label, n in counts.items():
        typer.echo(f"  {label} : {n}")
    labels = con.execute(
        "SELECT source, label, COUNT(*) n FROM labels "
        "GROUP BY source, label ORDER BY source, n DESC"
    ).fetchall()
    typer.echo(f"Labels de fenêtre (table labels, d'avant le poste) :{'' if labels else ' aucun'}")
    for r in labels:
        typer.echo(f"  {r['source']} / {r['label']} : {r['n']}")


# --- Seuil par unité et test d'élusion -----------------------------------------------------------


@app.command("seuil")
def unit_threshold_command(
    ctx: typer.Context,
    encoder: Annotated[str, typer.Option(help="Identifiant d'encodeur (nom-version).")],
    unite: Annotated[
        str, typer.Option(help="enregistrement, extrait (de decision.extract_s) ou les-deux.")
    ] = "les-deux",
    cible: Annotated[
        str | None, typer.Option(help="Une seule cible du détecteur ; défaut : chacune.")
    ] = None,
    method: Annotated[
        str, typer.Option("--method", help="Tête jugée : logistic (défaut) ou une autre.")
    ] = "logistic",
) -> None:
    """Compromis du seuil par enregistrement ou par extrait : ce qu'on retrouve et ce qu'on signale
    à tort selon l'exigence. Lecture seule, sur les scores hors-fold des annotations. À reporter
    dans la section decision du detecteur.yaml (unit, puis max_false_positives ou min_recall),
    avant `kit <détecteur> train`."""
    from kit.service import unit_thresholds

    names = {"enregistrement": ("recording",), "extrait": ("extract",),
             "les-deux": ("recording", "extract")}  # fmt: skip
    if unite not in names:
        raise typer.BadParameter(f"{unite} : {', '.join(names)}", param_hint="--unite")
    cfg = _cfg(ctx)
    con = _db(cfg)
    _targets(cible)

    def one(target: str) -> None:
        table = _learning(unit_thresholds, con, cfg, encoder, names[unite], target, method)
        for name, rows in table.groupby("unite", sort=False):
            first = rows.iloc[0]
            typer.echo(
                f"par {name} : {first['n_pos_units_decided']} avec la cible, "
                f"{first['n_neg_units_decided']} écoutés en entier sans elle ; entre crochets, "
                "intervalle à 95 % sur des points d'écoute non vus par le seuil"
            )
            typer.echo("  exigence        seuil   rappel                  faux positifs pour 100")
            for r in rows.itertuples():
                typer.echo(
                    f"  {r.regle:<14} {r.threshold:>6.2f}   {r.crossfit_recall:.2f} "
                    f"[{r.crossfit_recall_lo:.2f} ; {r.crossfit_recall_hi:.2f}]      "
                    f"{r.crossfit_false_positives:.1f} [{r.crossfit_false_positives_lo:.1f} ; "
                    f"{r.crossfit_false_positives_hi:.1f}]"
                    + ("" if r.status == "ok" else "   (provisoire)" if r.status == "provisional"
                       else "   (aucun seuil)")
                )  # fmt: skip
        for note in table.attrs["notes"]:
            typer.echo(note)
        typer.echo(
            "fp5 : 5 unités signalées à tort tolérées pour 100 sans la cible ; r0.9 : 90 % des "
            "unités avec la cible à retrouver. Choisir l'exigence d'après l'usage du projet, pas "
            "d'après la plus belle ligne"
        )

    _per_target(cible, one)


@app.command("elusion-tirage")
def elusion_draw_command(
    ctx: typer.Context,
    encoder: Annotated[str, typer.Option(help="Identifiant d'encodeur (nom-version).")],
    n: Annotated[int, typer.Option(help="Unités écartées à tirer au hasard et à écouter.")],
    dataset: Annotated[str, typer.Option(help="Jeux de la campagne, séparés par des virgules.")],
    rappel_min: Annotated[
        float | None, typer.Option(help="Règle : rappel à garantir (borne basse), ex. 0.9.")
    ] = None,
    manques_max: Annotated[
        float | None,
        typer.Option(help="Règle : part des unités écartées qui peut cacher l'espèce, ex. 0.1."),
    ] = None,
    unite: Annotated[
        str, typer.Option(help="enregistrement, ou jour (point d'écoute-jour, tiré en entier).")
    ] = "enregistrement",
    n_signales: Annotated[
        int,
        typer.Option(help="Unités signalées à tirer aussi ; 0 : elles seront toutes écoutées."),
    ] = 0,
    site: Annotated[str | None, typer.Option(help="Restreindre à ces sites.")] = None,
    du: Annotated[str | None, typer.Option(help="Premier jour local (AAAA-MM-JJ).")] = None,
    au: Annotated[str | None, typer.Option(help="Dernier jour local compris.")] = None,
    heures_pic: Annotated[
        bool, typer.Option("--heures-pic", help="Seulement les heures de pic (peak_hours_local).")
    ] = False,
    sans_suspects: Annotated[
        bool, typer.Option("--sans-suspects", help="Compter « suspect » comme écarté.")
    ] = False,
    head: Annotated[str, typer.Option(help="Version de tête, comme pour score.")] = "default",
    method: Annotated[str, typer.Option("--method", help="Tête, comme pour score.")] = "logistic",
    cible: Annotated[
        str | None, typer.Option(help="La cible testée (plusieurs cibles : à dire).")
    ] = None,
    name: Annotated[str, typer.Option(help="Nom de la file, jamais réécrite.")] = "elusion",
    seed: Annotated[int, typer.Option(help="Graine du tirage.")] = 0,
) -> None:
    """Test d'élusion, premier temps : après `score` sur une nouvelle campagne, tire au hasard des
    unités parmi celles que le modèle écarte, et écrit la file à écouter avec la règle de décision,
    fixée avant l'écoute (--rappel-min ou --manques-max). Dit d'avance ce que cet effectif peut
    garantir."""
    from kit.evaluation.elusion import UNITS, Rule, campaign_recordings, make_elusion

    if unite not in UNITS:
        raise typer.BadParameter(f"{unite} : {', '.join(UNITS)}", param_hint="--unite")
    cfg = _cfg(ctx)
    con = _db(cfg)
    try:
        rule = Rule(rappel_min, manques_max)
        recordings, settings, notes = campaign_recordings(
            con, cfg, encoder, head, _split(dataset), _split(site) or None, du, au, cible, method,
            heures_pic, not sans_suspects,
        )  # fmt: skip
        folder, _, more = make_elusion(
            con, cfg, recordings, settings, rule, n, unite, n_signales, seed, name
        )
    except ValueError as error:
        typer.echo(f"Erreur : {error}", err=True)
        raise typer.Exit(2) from error
    for line in [*notes, *more]:
        typer.echo(line)
    typer.echo(f"règle : {rule.text(unite)}")
    typer.echo(f"file : {folder} ; une fois écoutée : kit <détecteur> elusion-bilan {name}")


@app.command("elusion-bilan")
def elusion_report_command(
    ctx: typer.Context,
    name: Annotated[str, typer.Argument(help="Nom de la file écrite par elusion-tirage.")],
) -> None:
    """Test d'élusion, second temps : une fois la file écoutée, estime les unités manquées et le
    rappel, avec leur intervalle à 95 %, et applique la règle écrite avant l'écoute. Écrit
    `elusion_<nom>.md` et `.csv` (strates) dans les rapports."""
    from kit.evaluation.elusion import elusion_report

    cfg = _cfg(ctx)
    try:
        result, settings = elusion_report(_db(cfg), _queue_dir(cfg) / name)
    except ValueError as error:
        typer.echo(f"Erreur : {error}", err=True)
        raise typer.Exit(2) from error
    lines = result.lines()
    for line in lines:
        typer.echo(line)
    reports = config_path(cfg, "reports")
    _write_csv(result.strata, reports / f"elusion_{name}.csv", "strates")
    text = [f"# Test d'élusion « {name} »", "", *(f"- {line}" for line in lines), "",
            "## Réglages", "", *(f"- {k} : {v}" for k, v in settings.items()), ""]  # fmt: skip
    (reports / f"elusion_{name}.md").write_text("\n".join(text), encoding="utf-8")


# --- Aides publiques (D4 de l'audit de portabilité) ---------------------------------------------

# Renvois à des documents internes au stage (DECISIONS.md, feuille de route, rapport d'audit) :
# gardés dans les docstrings pour qui lit le code, retirés de l'aide `--help`.
_INTERNAL_REF = re.compile(
    r"\s*[,;]?\s*(?:"
    r"DECISIONS\s+(?:§\s*[\d.]+(?:\s*[–-]\s*[\d.]+)?,?\s*)?(?:n°\s*\d+(?:\s*(?:[–,-]|et)\s*\d+)*)?"
    r"|n°\s*\d+(?:\s*(?:[–,-]|et)\s*\d+)*"
    r"|§\s*\d+(?:\.\d+)*(?:\s*[–-]\s*\d+(?:\.\d+)*)?(?:\s+bis)?"
    r"|(?:[BSFDT]\d+(?:,\s*|\s+et\s+))*[BSFDT]\d+\s+de\s+l'audit\s+de\s+portabilité"
    # code de constat ou jalon de la feuille de route seul en fin de parenthèse ou d'énumération
    # (« sources (S39) », « cible, F20) », « (§4, M5) ») ; jamais « F1 » (le score)
    r"|(?!F1\b)\b(?:[BSFDT]\d{1,3}|M\d{1,2})\b(?=\s*[),;])"
    r")"
)


def public_help(text: str | None) -> str | None:
    """Aide d'une commande sans renvoi interne (« DECISIONS n° 92 », « §5 », « S36 de l'audit de
    portabilité ») : parenthèses vidées retirées, ponctuation recollée."""
    if not text:
        return text
    text = _INTERNAL_REF.sub("", text)
    text = re.sub(r"\(\s*[,;:]\s*", "(", text)
    text = re.sub(r"\s*\(\s*\)", "", text)
    text = re.sub(r"[ \t]+([,)])", r"\1", text)
    return re.sub(r"[ \t]{2,}", " ", text)


for _group in (app, anuraset_app):
    for _info in _group.registered_commands:
        _info.help = public_help(_info.help or inspect.getdoc(_info.callback))
