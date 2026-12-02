"""Interface en ligne de commande `blanci` (§13.5).

Chaque commande se contente de lire la config, d'ouvrir la base et d'appeler `service.py` :
la future GUI appellera les mêmes fonctions (§4). `export-onnx` attend M5.
"""

from __future__ import annotations

import csv
import sys
from collections import Counter
from pathlib import Path
from typing import Annotated, Any

import pandas as pd
import typer

from blanci.annotation.workbench import (
    add_annotator,
    flagged_candidates,
    random_candidates,
    read_annotators,
    recording_candidates,
)
from blanci.annotation.workbench import agreement as annotator_agreement
from blanci.core.config import config_path, default_user_config, load_config, project_path
from blanci.core.db import connect
from blanci.embedding.embed import embed_recordings, select_recordings
from blanci.embedding.encoders import get_encoder
from blanci.embedding.grid import (
    containing_windows,
    hop_for_overlap,
    max_hop_without_cut,
    overlap_from_cfg,
    overlap_of,
    window_grid,
)
from blanci.evaluation.benchmark import run_benchmark, write_report
from blanci.evaluation.throughput import (
    machine_description,
    measure_in_subprocess,
    write_throughput_report,
)
from blanci.heads.baselines import run_baselines, write_baseline_report
from blanci.heads.signal_processing import Upstream, compute_onsets, upstream_from_cfg
from blanci.inputs.dataset import (
    benchmark_subset,
)
from blanci.inputs.frozen import freeze as freeze_recordings
from blanci.inputs.ingest import apply_clock_corrections
from blanci.inputs.ingest import ingest as run_ingest
from blanci.inputs.labels import (
    POSITIVE_LABELS,
    TARGET_CODES,
    TARGETS_TEXT,
    resolve_target,
    signal_of,
    signals_of,
    target_part,
)
from blanci.inputs.qc import (
    AUDIO_FLAGS,
    EXCLUDING_FLAGS,
    apply_annotation_flags,
    apply_audio_flags,
    apply_metadata_flags,
    check_recordings,
    declared_surveys,
    parse_flags,
    undeclared_surveys,
)
from blanci.results.activity import write_activity_report
from blanci.service import (
    activity_curves,
    compute_tokens,
    evaluate_frozen,
    evaluate_holdout,
    export_annotations,
    import_annotations,
    ranked_points,
    run_clustering,
    score_and_decide,
    train_and_register,
    train_fusion,
    upstream_bench,
)
from blanci.service import retrain as retrain_head

# Console Windows en cp1252 : « ≥ », « → » ou « é » y feraient planter l'affichage (aide
# comprise, écrite avant tout callback) quand la sortie est redirigée. La CLI écrit en UTF-8.
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

app = typer.Typer(help="Détection acoustique d'Anomaloglossus blanci.", no_args_is_help=True)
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


def _queue_dir(cfg: dict) -> Path:
    from blanci.annotation.selection import queue_dir

    return queue_dir(cfg)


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
            help="Fichier YAML surchargeant la config (défaut : config/local.yaml).",
        ),
    ] = None,
) -> None:
    ctx.obj = load_config(config or default_user_config())
    from blanci.heads.regularization import configure

    configure(ctx.obj)  # R75 : règle de choix des réglages (head.selection_rule)


@app.command()
def ingest(
    ctx: typer.Context,
    dataset: Annotated[str, typer.Option(help="Jeu (2023, 2026…) : une étiquette.")],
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
    """
    cfg = _cfg(ctx)
    con = connect(config_path(cfg, "db"))
    report = run_ingest(
        con,
        config_path(cfg, "raw"),
        dataset,
        cfg,
        run_qc=qc,
        hash_file=hash_files,
        force=force,
        scan=folder,
        site=site,
    )
    typer.echo(
        f"{report.added} ajoutés, {report.skipped} déjà inventoriés, "
        f"{report.relocated} déplacés, {len(report.duplicates)} doublons écartés, "
        f"{len(report.conflicts)} conflits de noms (même nom, autre contenu), "
        f"{len(report.errors)} erreurs"
    )
    _echo_flags(report.flagged)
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


def _echo_flags(flagged: dict[str, int]) -> None:
    typer.echo(
        f"signalés (jamais encodés) : {flagged.get('duration_off', 0)} de durée anormale, "
        f"{flagged.get('off_campaign', 0)} hors relevé ; "
        f"remarque : {flagged.get('clock_off', 0)} à l'horloge douteuse, "
        f"{flagged.get('survey_edge', 0)} en bordure de relevé (zone tampon, encodés)"
    )


def _echo_survey_rule(con: Any, cfg: dict[str, Any]) -> None:
    """Journal du hors relevé : combien de relevés ont des dates déclarées (`qc.surveys`), et
    ceux qui passent encore par la règle de repli (trou de plus de `campaign_gap_days`)."""
    recordings = pd.read_sql_query("SELECT path, site FROM recordings", con)
    qc = cfg["qc"]
    n_declared = len({survey for survey, _ in declared_surveys(qc)})
    fallback = undeclared_surveys(recordings, qc)
    typer.echo(f"hors relevé : dates déclarées (qc.surveys) pour {n_declared} relevés")
    if len(fallback):
        typer.echo(
            f"  règle de repli (trou de plus de {qc['campaign_gap_days']} jours, qui devine la "
            f"pose) pour {len(fallback)} relevés sans dates :"
        )
        for survey, n in fallback.itertuples(index=False):
            typer.echo(f"    {survey} ({n} enregistrements)")


def _echo_annotated(counts: dict[str, int]) -> None:
    typer.echo(
        f"posés à l'écoute, sur {counts['annotated']} enregistrements annotés : "
        f"{counts['muffled']} son étouffé (jamais encodés), {counts['rain']} pluie (remarque)"
    )


@app.command("qc")
def qc_command(
    ctx: typer.Context,
    dataset: Annotated[str | None, typer.Option(help="Restreindre à un jeu (2023, 2026).")] = None,
    site: Annotated[str | None, typer.Option(help="Restreindre à un site.")] = None,
    workers: Annotated[int, typer.Option(help="Fils de lecture et de calcul.")] = 4,
) -> None:
    """Contrôle audio de tous les enregistrements, avant tout encodage. Lit l'audio, n'encode rien.

    Sort du corpus les fichiers cassés ou sans rapport avec le projet : silencieux, son étouffé
    sur les deux pistes (jamais encodés). Lit les deux pistes de chaque enregistrement. Fait
    une fois pour toutes : `blanci embed` ne contrôle que ce qui ne
    l'a pas été. Reprenable : ce qui est fait est sauté.
    """
    cfg = _cfg(ctx)
    con = connect(config_path(cfg, "db"))
    raw = config_path(cfg, "raw")
    if not raw.exists():
        typer.echo(f"{raw} est inaccessible (paths.raw) : disque branché ?")
        raise typer.Exit(1)
    # Un enregistrement déjà `muffled` (ou ancien `in_bag`) est relu : sa piste 1 décide s'il reste.
    recordings = select_recordings(
        con,
        dataset=dataset,
        site=site,
        exclude_flags=tuple(f for f in EXCLUDING_FLAGS if f != "muffled"),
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


@app.command()
def flag(ctx: typer.Context) -> None:
    """Recalcule tous les drapeaux, sans lire l'audio : horloges corrigées
    (`recorder.clock_corrections`), inventaire (durée anormale, hors relevé), audio depuis les
    indices déjà calculés (seuils actuels de `qc`), écoute.

    Écartent du corpus : silencieux, son étouffé (les deux pistes), durée anormale, hors relevé. Un
    enregistrement signalé reste dans la base et sur le
    disque ; s'il est écarté, il n'est jamais encodé, donc jamais tiré comme négatif ni
    proposé à la vérification. Un enregistrement où A. blanci a été entendu n'est jamais
    écarté.
    """
    cfg = _cfg(ctx)
    con = connect(config_path(cfg, "db"))
    corrected = apply_clock_corrections(con, cfg["recorder"])
    typer.echo(f"horloges corrigées (recorder.clock_corrections) : {corrected} enregistrements")
    _echo_flags(apply_metadata_flags(con, cfg["qc"], cfg["recorder"]["filename_utc_offset_h"]))
    _echo_survey_rule(con, cfg)
    audio = apply_audio_flags(con, cfg["qc"])
    typer.echo(
        "audio (enregistrements déjà contrôlés) : "
        + ", ".join(f"{k} {audio[k]}" for k in AUDIO_FLAGS)
    )
    _echo_annotated(apply_annotation_flags(con))


# Noms sous lesquels Léonard a annoté ; « L » : faute de frappe du 08/10/2026 (un extrait).
MY_NAMES = ("Léonard", "L")


@app.command("export-labels")
def export_labels(
    ctx: typer.Context,
    annotateur: Annotated[
        list[str] | None,
        typer.Option(help="Annotateur(s) à exporter, le premier nom sert dans les fichiers."),
    ] = None,
    dossier: Annotated[
        Path | None, typer.Option(help="Dossier de sortie (défaut : annotations/ du dépôt).")
    ] = None,
) -> None:
    """Ses propres annotations en CSV, à pousser sur GitHub après chaque session. Rien
    d'importé (vérifications et scores de Biophonia) ni d'un autre annotateur. Les
    fichiers sont décrits dans `service.export_annotations` ; le poste d'annotation écrit les
    mêmes, au nom de qui annote, après chaque envoi (`annotations/a_envoyer/`)."""
    cfg = _cfg(ctx)
    names = annotateur or list(MY_NAMES)
    out = dossier or project_path("annotations")
    counts = export_annotations(connect(config_path(cfg, "db")), names, out)
    typer.echo(
        f"{counts['extraits_annotes.csv']} extraits écoutés, "
        f"{counts['intervalles_annotes.csv']} fenêtres, "
        f"{counts['reannotations.csv']} extraits réécoutés : {out}"
    )


@app.command("import-labels")
def import_labels(
    ctx: typer.Context,
    dossier: Annotated[
        Path | None, typer.Option(help="Dossier des CSV (défaut : annotations/ du dépôt).")
    ] = None,
) -> None:
    """Recharge dans la base de cette machine les annotations exportées ailleurs : celles
    d'`export-labels` (poussées dans annotations/), et les CSV qu'un autre annotateur envoie
    par mail (« Benoît_reponses.json » du poste empaqueté, ou « Benoît_extraits_annotes.csv »…
    du poste Streamlit ; les déposer dans annotations/). Le poste d'annotation reprend alors là
    où l'écoute s'était arrêtée et montre les intervalles de chacun.
    Un nom encore inconnu rejoint la liste des annotateurs (`annotations/annotateurs.txt`).
    Sans doublon : on peut relancer après chaque `git pull`."""
    cfg = _cfg(ctx)
    folder = dossier or project_path("annotations")
    report = import_annotations(connect(config_path(cfg, "db")), folder)
    known = {n.casefold() for n in read_annotators()}
    for name in report["annotators"]:
        if name.casefold() not in known and name not in MY_NAMES:
            typer.echo(f"Nouvel annotateur ajouté à la liste : {add_annotator(name)}")
    # Étiquettes ajoutées par un autre annotateur : seul leur code voyage (custom_crapaud), le
    # nom s'en déduit et la couleur est celle par défaut (à changer dans le poste).
    from blanci.annotation.etiquettes import DEFAULT_COLOR, add_custom, is_custom, known_labels

    codes = {
        str(code)
        for path in folder.glob("*intervalles_annotes.csv")
        for code in pd.read_csv(path, usecols=["label"])["label"].dropna()
    }
    for code in sorted(c for c in codes if is_custom(c) and c not in known_labels()):
        name = code.removeprefix("custom_").replace("_", " ").capitalize()
        code = add_custom(name, DEFAULT_COLOR)
        typer.echo(f"Nouvelle étiquette ajoutée à la liste : {name} ({code})")
    typer.echo(
        f"{report['spans']} extraits ({report['intervals']} fenêtres) importés ; "
        f"{report['already']} déjà dans la base"
    )
    if report["unknown"]:
        typer.echo(
            f"  {report['unknown']} lignes sautées : enregistrement absent de cette base "
            "(blanci ingest d'abord)"
        )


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
            "ce label (blanci_uncertain pour « A. blanci ? »)."
        ),
    ] = None,
    de: Annotated[str, typer.Option(help="Qui envoie (nom affiché dans le poste).")] = "Léonard",
    message: Annotated[str, typer.Option(help="Mot pour l'encadrant, en tête du LISEZ-MOI.")] = "",
    dossier: Annotated[
        Path | None, typer.Option(help="Dossier de sortie (défaut : paths.exports/paquets).")
    ] = None,
) -> None:
    """Paquet d'écoute à envoyer à un encadrant sans GitHub ni disques : le poste, une file
    d'écoute, l'audio de ses extraits et nos intervalles, ouvert d'un double-clic
    (`annotation/paquet.py`). Ses réponses reviennent par mail (`blanci import-labels`)."""
    from blanci.annotation.paquet import build_package, extracts_with_label
    from blanci.annotation.selection import queue_dir

    cfg = _cfg(ctx)
    con = connect(config_path(cfg, "db"))
    paths = [Path(f) if f.endswith(".csv") else queue_dir(cfg) / f / "candidats.csv" for f in file]
    queue = pd.concat([pd.read_csv(p) for p in paths], ignore_index=True)
    queue = queue.drop_duplicates(["recording_id", "offset_s", "dur_s"]).reset_index(drop=True)
    if intervalle:
        authors = list(MY_NAMES) if de in MY_NAMES else [de]
        queue = extracts_with_label(con, queue, intervalle, authors)
    if queue.empty:
        raise typer.BadParameter("aucun extrait à envoyer")
    out = dossier or config_path(cfg, "exports") / "paquets"
    archive = build_package(con, cfg, queue, nom, de, out, message)
    size = archive.stat().st_size / 1e6
    typer.echo(f"{len(queue)} extraits ; paquet : {archive} ({size:.0f} Mo)")


@app.command("check-grid")
def check_grid(ctx: typer.Context) -> None:
    """Vérifie que chaque grille garde entières les notes des fenêtres positives annotées (la
    plus longue note des cibles du détecteur, `note_max_s` de leurs réglages du signal)."""
    cfg = _cfg(ctx)
    note_s = max(signal_of(cfg, t)["note_max_s"] for t in TARGET_CODES)
    con = connect(config_path(cfg, "db"))
    rows = con.execute(
        f"""SELECT DISTINCT w.window_id, w.offset_s, w.dur_s, r.duration_s
            FROM labels l JOIN windows w USING (window_id) JOIN recordings r USING (recording_id)
            WHERE l.label IN ({", ".join("?" * len(POSITIVE_LABELS))})""",
        POSITIVE_LABELS,
    ).fetchall()
    typer.echo(f"{len(rows)} fenêtres positives annotées")
    for name, grid in cfg["grids"].items():
        window_s, hop_s = grid["window_s"], grid["hop_s"]
        guaranteed = hop_s <= max_hop_without_cut(window_s, note_s) + 1e-9
        uncovered = [
            r["window_id"]
            for r in rows
            if not containing_windows(
                r["offset_s"],
                r["offset_s"] + r["dur_s"],
                window_grid(r["duration_s"], window_s, hop_s),
            )
        ]
        typer.echo(
            f"  {name} ({window_s} s / {hop_s} s) : note de {note_s} s jamais coupée : "
            f"{'oui' if guaranteed else 'NON'} ; annotations hors de toute fenêtre : "
            f"{len(uncovered)}/{len(rows)}"
        )
        for window_id in uncovered[:10]:
            typer.echo(f"    - {window_id}")


@app.command()
def embed(
    ctx: typer.Context,
    encoder: Annotated[str, typer.Option(help="Nom dans encoders.models ou paquet ONNX.")],
    dataset: Annotated[str | None, typer.Option(help="Restreindre à un jeu (2023, 2026).")] = None,
    site: Annotated[str | None, typer.Option(help="Restreindre à un site.")] = None,
    peak_hours: Annotated[
        bool, typer.Option(help="Ne traiter que les heures de pic locales (§5).")
    ] = False,
    batch: Annotated[
        int | None,
        typer.Option(help="Défaut : batch_size du modèle, sinon encoders.batch_size."),
    ] = None,
    subset: Annotated[
        str | None,
        typer.Option(help="« benchmark » : annotés + candidats aux négatifs appariés seulement."),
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
) -> None:
    """Extraction des embeddings → stock Parquet. Reprenable : ce qui est fait est sauté.

    Avec le contrôle audio (défaut), un enregistrement jamais contrôlé l'est sur l'audio déjà
    lu ; silencieux ou au son étouffé, il n'est pas encodé (sauf s'il contient un positif).
    La piste lue suit `audio.channel` et `audio.channel_rules` ; un stock qui contient des
    enregistrements encodés sur une autre piste que celle de la règle est refusé (`blanci pistes`).
    """
    cfg = _cfg(ctx)
    if batch:  # l'option l'emporte sur le lot de la config, global ou propre au modèle
        cfg["encoders"]["batch_size"] = batch
        spec = cfg["encoders"]["models"].get(encoder) or {}
        spec.pop("batch_size", None)
        if spec.get("openvino"):
            spec["openvino"]["batch_size"] = batch
    overlap = overlap_from_cfg(cfg) if overlap is None else overlap
    con = connect(config_path(cfg, "db"))
    recordings = select_recordings(
        con,
        dataset=dataset,
        site=site,
        peak_hours=cfg["peak_hours_local"] if peak_hours else None,
        utc_offset_h=cfg["recorder"]["filename_utc_offset_h"],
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
    chain = upstream_chain(cfg, upstream)
    model = get_encoder(encoder, cfg, chain)
    _echo_grid(model.window_s, overlap)
    if chain.active:
        gates = [f"{g} ≥ {v:g}" for g, v in chain.gates.items()]
        typer.echo("traitement du signal en amont : " + ", ".join([*chain.transforms, *gates]))
    check_qc = cfg["qc"].get("during_embed", True) if qc is None else qc
    report = embed_recordings(
        con,
        model,
        recordings,
        config_path(cfg, "raw"),
        embeddings or config_path(cfg, "embeddings"),
        overlap=overlap,
        channel=cfg["audio"]["channel"],
        qc_thresholds=cfg["qc"] if check_qc else None,
        gates=chain,
        resample=cfg["encoders"].get("resample", "recording"),
        renamed=cfg["audio"].get("renamed"),
        rules=cfg["audio"].get("channel_rules"),
    )
    if report.qc_checked:
        typer.echo(
            f"contrôle audio : {report.qc_checked} enregistrements, {report.qc_excluded} écartés "
            "(silencieux ; son étouffé : carte CUSUM en fin de passage)"
        )
    if report.gated:
        typer.echo(f"portes : {report.gated} fenêtres arrêtées (non encodées, score minimal)")
    typer.echo(
        f"{report.encoder_id} : {report.recordings} encodés, {report.skipped} déjà faits, "
        f"{report.errors} illisibles ; {report.windows} fenêtres, "
        f"{report.windows_per_s:.1f} fenêtres/s (×{report.realtime_factor:.0f} temps réel)"
    )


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
    A. blanci, sinon dernier envoi) ; pour le reste, `audio.channel`, `audio.channel_rules`
    (micro sourd, gain inversé), puis le repli du son étouffé (n° 203). Sans `--apply`, montre
    par partition ce qui serait retiré et écrit la liste sous paths.reports/pistes/. Avec
    `--apply`, retire ces fenêtres du
    stock (partition réécrite d'un bloc) : la reprise de `blanci embed` les réencode. Les
    fenêtres retirées sont gardées dans <stocks>/_mis_de_cote/<stock>_pistes_<aaaammjj>/ (mêmes
    partitions, avec retrait.csv), pour comparer les scores sur les anciens et les nouveaux
    embeddings. La table windows n'est pas touchée (même fenêtre pour toute piste, labels
    attachés).
    """
    from datetime import date

    from blanci.embedding.channels import (
        archive_store,
        channel_plan,
        channel_rules,
        drop_recordings,
    )
    from blanci.embedding.store import EmbeddingStore

    cfg = _cfg(ctx)
    con = connect(config_path(cfg, "db"))
    root = embeddings or config_path(cfg, "embeddings")
    rules = channel_rules(cfg["audio"].get("channel_rules"))
    out_dir = config_path(cfg, "reports") / "pistes"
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
        typer.Option(help="Têtes à comparer (défaut : toutes celles que l'encodeur permet)."),
    ] = None,
    site: Annotated[str | None, typer.Option(help="Restreindre à un site.")] = None,
) -> None:
    """Benchmark des têtes (DECISIONS n° 92) : recherche par l'exemple, prototypes, kNN, linear
    probe (et ses poolings), attentive, cascade ; mêmes fenêtres, mêmes folds."""
    from blanci.evaluation.benchmark import to_markdown
    from blanci.evaluation.head_benchmark import run_head_benchmark

    cfg = _cfg(ctx)
    con = connect(config_path(cfg, "db"))
    out = run_head_benchmark(
        con, cfg, encoder, _split(methods) or None, {"site": site} if site else None
    )
    table = out["table"]
    reports = config_path(cfg, "reports")
    stem = f"tetes_{encoder}".replace(":", "_")
    table.to_csv(reports / f"{stem}.csv", index=False)
    out["comparisons"].to_csv(reports / f"{stem}_comparaisons.csv", index=False)
    shown = ["head", "level", "n_pos", "n_neg", "ap", "ap_lo", "ap_hi", "ap_fold_mean", "ap_raw"]
    shown += ["recall@p0.1", "recall@p0.5"]
    text = [f"# Benchmark des têtes : {encoder}", ""]
    for level in ("window", "recording"):
        part = table[table["level"] == level]
        text += [f"## Niveau {level}", "", to_markdown(part[[c for c in shown if c in part]]), ""]
    text += ["## Contre la référence (enregistrements)", "", to_markdown(out["comparisons"]), ""]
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
    (reports / f"{stem}.md").write_text("\n".join(text), encoding="utf-8")
    for row in table[table["level"] == "recording"].to_dict("records"):
        typer.echo(f"  {row['head']:<22} {_ap_line(row)}")
    if out["background"]:
        typer.echo(f"fond capté : {out['background']['verdict']}")
    if selection:
        typer.echo(
            f"sélection honnête (R74) : {selection['fold_ap_selection']:.3f} par fold contre "
            f"{selection['fold_ap_winner']:.3f} pour la gagnante {selection['winner']}"
        )
    typer.echo(f"rapport : {reports / (stem + '.md')}")


def _ap_line(row: dict) -> str:
    """« AP 0,612 [lo ; hi] ; par fold 0,590 ; avant recalibration 0,480 » (n° 133, 135)."""
    text = f"AP {row['ap']:.3f}"
    if "ap_lo" in row:
        text += f" [{row['ap_lo']:.3f} ; {row['ap_hi']:.3f}]"
    if pd.notna(row.get("ap_fold_mean")):
        text += f" ; par fold {row['ap_fold_mean']:.3f}"
    if pd.notna(row.get("ap_raw")):
        text += f" ; avant recalibration {row['ap_raw']:.3f}"
    return text


@app.command("heads-curve")
def heads_curve(
    ctx: typer.Context,
    encoder: Annotated[str, typer.Option(help="Stock d'encodeur (identifiant).")],
    methods: Annotated[
        str | None, typer.Option(help="Têtes (défaut : head.curve.methods).")
    ] = None,
    k: Annotated[str | None, typer.Option(help="Valeurs de k, ex. « 0,1,2,5,10 ».")] = None,
    repeats: Annotated[int | None, typer.Option(help="Tirages par cible.")] = None,
    by: Annotated[str | None, typer.Option(help="Cible : point (micro) ou site.")] = None,
) -> None:
    """Courbe selon le nombre d'annotations du site cible (DECISIONS n° 93) : le prototype
    différentiel fait-il mieux que le linear probe sur un site peu annoté ?"""
    from blanci.evaluation.benchmark import to_markdown
    from blanci.evaluation.head_benchmark import annotation_curve, plot_curve

    cfg = _cfg(ctx)
    con = connect(config_path(cfg, "db"))
    out = annotation_curve(
        con,
        cfg,
        encoder,
        _split(methods) or None,
        [int(v) for v in _split(k)] or None,
        repeats,
        by,
    )
    reports = config_path(cfg, "reports")
    stem = f"courbe_annotations_{encoder}".replace(":", "_")
    for name, table in out.items():
        table.to_csv(reports / f"{stem}_{name}.csv", index=False)
    text = [
        f"# Courbe selon le nombre d'annotations du site cible : {encoder}",
        "",
        "## AP moyenne par tête et par k",
        "",
        to_markdown(out["summary"]),
        "",
        "## Écart à la référence (apparié par cible et tirage)",
        "",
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
    typer.echo(f"rapport : {reports / (stem + '.md')}")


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
            help="Cible du détecteur (config/cible.yaml) ; facultative s'il n'y en a qu'une."
        ),
    ] = None,
) -> None:
    """Banc d'essai des portes du traitement du signal en amont (DECISIONS n° 90, 103) : fenêtres
    arrêtées contre positifs perdus, porte par porte et seuil par seuil. Lit l'audio (lecture
    seule)."""
    from blanci.evaluation.benchmark import to_markdown

    cfg = _cfg(ctx)
    con = connect(config_path(cfg, "db"))
    cible = resolve_target(cible)
    out = upstream_bench(con, cfg, encoder, upstream_from_cfg(cfg, upstream), cible)
    reports = config_path(cfg, "reports") / "upstream"
    reports.mkdir(parents=True, exist_ok=True)
    stem = f"banc_{encoder or 'baselines'}{target_part(cible, '_')}".replace(":", "_")
    text = ["# Banc d'essai des portes (module de traitement du signal en amont)", ""]
    for name, table in out.items():
        table.to_csv(reports / f"{stem}_{name}.csv", index=False)
        text += [f"## {name}", "", to_markdown(table), ""]
    (reports / f"{stem}.md").write_text("\n".join(text), encoding="utf-8")
    sweep = out["sweep"]
    for row in sweep.itertuples():
        typer.echo(
            f"  {row.gate:<14} ≥ {row.threshold:<5g} négatifs arrêtés {row.neg_stopped:6.1%}  "
            f"rappel plafond {row.recall_ceiling:6.1%}"
        )
    typer.echo(f"rapport : {reports / (stem + '.md')}")


def _echo_grid(window_s: float, overlap: float, duration_s: float = 120.0) -> None:
    """Pas, chevauchement effectif et volume de la grille, comparés à la demi-fenêtre."""
    window_s = round(window_s, 2)
    hop_s = hop_for_overlap(window_s, overlap)
    n = len(window_grid(duration_s, window_s, hop_s))
    n_ref = len(window_grid(duration_s, window_s, hop_for_overlap(window_s, 0.5)))
    typer.echo(
        f"grille : fenêtre {window_s:g} s, pas {hop_s:g} s, chevauchement "
        f"{overlap_of(window_s, hop_s):.0%} ; {n} fenêtres par enregistrement de "
        f"{duration_s:g} s (×{n / n_ref:.1f} par rapport à 50 %)"
    )


@app.command()
def benchmark(
    ctx: typer.Context,
    encoders: Annotated[str, typer.Option(help="Identifiants séparés par des virgules.")],
    site: Annotated[str | None, typer.Option(help="Restreindre à un site.")] = None,
    dataset: Annotated[str | None, typer.Option(help="Restreindre à un jeu.")] = None,
) -> None:
    """Tableau comparatif des encodeurs (§2), en folds groupés par micro."""
    cfg = _cfg(ctx)
    con = connect(config_path(cfg, "db"))
    filters = {k: v for k, v in (("site", site), ("dataset", dataset)) if v}
    results, comparisons = run_benchmark(
        con, _split(encoders), config_path(cfg, "embeddings"), cfg, filters or None
    )
    paths = write_report(results, comparisons, config_path(cfg, "reports"))
    for level in ("window", "recording"):
        part = results[results["level"] == level]
        typer.echo(f"Niveau {level} (AP décroissante) :")
        for r in part.itertuples():
            typer.echo(
                f"  {r.encoder_id:<16} {r.probe:<10} AP {r.ap:.3f} [{r.ap_lo:.3f} ; {r.ap_hi:.3f}]"
            )
    typer.echo(f"rapport : {paths['markdown']}")


@app.command()
def baselines(
    ctx: typer.Context,
    channels: Annotated[
        str | None,
        typer.Option(help="Canaux à comparer, ex. « 0,1 ». Défaut : audio.channel."),
    ] = None,
    cible: Annotated[
        str | None,
        typer.Option(
            help="Cible du détecteur (config/cible.yaml) ; facultative s'il n'y en a qu'une."
        ),
    ] = None,
) -> None:
    """Baselines sans encodeur (§3) sur les fenêtres annotées, pour une cible (ses positifs, sa
    bande, ses notes, son rythme) : lit l'audio, n'encode rien."""
    cfg = _cfg(ctx)
    con = connect(config_path(cfg, "db"))
    if channels:
        chosen = tuple(int(c) for c in _split(channels))
    else:
        default = cfg["audio"]["channel"]
        chosen = (default if isinstance(default, int) else 0,)
    cible = resolve_target(cible)
    table, scores = run_baselines(con, cfg, config_path(cfg, "raw"), chosen, target=cible)
    paths = write_baseline_report(
        table, scores, config_path(cfg, "reports"), f"baselines{target_part(cible, '_')}"
    )
    for level in ("window", "recording"):
        typer.echo(f"Niveau {level} (AP décroissante) :")
        for r in table[table["level"] == level].to_dict("records"):
            typer.echo(
                f"  {r['baseline']:<14} canal {r['channel']}  AP {r['ap']:.3f} "
                f"[{r['ap_lo']:.3f} ; {r['ap_hi']:.3f}]  "
                f"rappel à P>=0,1 {r.get('recall@p0.1', float('nan')):.2f}"
            )
    typer.echo(f"rapport : {paths['markdown']}")


@app.command()
def train(
    ctx: typer.Context,
    encoder: Annotated[str, typer.Option(help="Identifiant d'encodeur (nom-version).")],
    min_precision: Annotated[
        float | None,
        typer.Option(help="Précision plancher du seuil. Défaut : benchmark.precisions[0]."),
    ] = None,
    site: Annotated[str | None, typer.Option(help="N'entraîner que sur un site.")] = None,
) -> None:
    """Entraîne une tête logistique par cible du détecteur (config/cible.yaml) et calibre son
    seuil sur les scores hors-fold."""
    cfg = _cfg(ctx)
    con = connect(config_path(cfg, "db"))
    result = train_and_register(
        con, encoder, cfg, filters={"site": site} if site else None, min_precision=min_precision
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
            "`blanci retrain`, sinon la plus récente."
        ),
    ] = "default",
    site: Annotated[str | None, typer.Option(help="Restreindre à un site.")] = None,
    dataset: Annotated[str | None, typer.Option(help="Restreindre à un jeu.")] = None,
    fusion: Annotated[
        bool, typer.Option(help="Décider avec la fusion (tête + rythme + persistance).")
    ] = False,
    cible: Annotated[
        str | None,
        typer.Option(help="Une seule cible du détecteur (config/cible.yaml) ; défaut : toutes."),
    ] = None,
) -> None:
    """Score toutes les fenêtres du stock, puis décide par enregistrement (§1) : un score et des
    décisions par cible du détecteur."""
    cfg = _cfg(ctx)
    con = connect(config_path(cfg, "db"))
    filters = {k: v for k, v in (("site", site), ("dataset", dataset)) if v}
    result = score_and_decide(
        con, encoder, cfg, version=head, filters=filters or None, fusion=fusion, target=cible
    )
    typer.echo(result.summary())
    for res in [result, *result.others]:
        points = ranked_points(con, encoder, res.version, res.threshold_id)
        which = f"_{res.target}" if len(TARGET_CODES) > 1 else ""
        _write_csv(
            points,
            config_path(cfg, "reports") / f"points_{encoder}_{res.version}{which}.csv",
            "points classés" + (f" ({res.target})" if which else ""),
        )
        for r in points.head(10).itertuples():
            typer.echo(
                f"  {r.site}/{r.mic_id:<6} {r.status:<18} {r.n_positive} positifs "
                f"sur {r.n_recordings} enregistrements, {r.n_days_positive} jours"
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
) -> None:
    """Réentraîne la tête sur tous les labels et ne l'adopte que si elle n'est pas moins
    bonne sur le jeu gelé (§4, M5). La tête adoptée est celle de `blanci score`."""
    cfg = _cfg(ctx)
    con = connect(config_path(cfg, "db"))
    out = retrain_head(con, encoder, cfg, frozen, tolerance, force)
    typer.echo(
        f"nouvelle tête {out['new_version']} (tête adoptée avant : {out['previous_version']})"
    )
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
    verdict = "ADOPTÉE" if out["adopted"] else "NON ADOPTÉE"
    typer.echo(f"{verdict} : {out['reason']}")
    if out["adopted"]:
        typer.echo(f"suite : blanci score --encoder {encoder}")


@app.command()
def activity(
    ctx: typer.Context,
    encoder: Annotated[str, typer.Option(help="Identifiant d'encodeur.")],
    head: Annotated[str, typer.Option(help="Version de tête (défaut : adoptée).")] = "default",
    fusion: Annotated[bool, typer.Option(help="Décisions de la fusion.")] = False,
    dataset: Annotated[str | None, typer.Option(help="Jeu, par exemple 2023.")] = None,
    by: Annotated[str, typer.Option(help="site | mic_id.")] = "site",
    reference_hours: Annotated[
        Path | None,
        typer.Option(help="Courbe horaire de référence numérisée (CSV : [site,] hour, value)."),
    ] = None,
    reference_months: Annotated[
        Path | None,
        typer.Option(help="Courbe mensuelle de référence (CSV : [site,] month, value)."),
    ] = None,
    suspects_detected: Annotated[
        bool, typer.Option(help="Compter les enregistrements « suspect » comme détectés.")
    ] = False,
    cible: Annotated[
        str | None,
        typer.Option(
            help="Cible du détecteur (config/cible.yaml) ; facultative s'il n'y en a qu'une."
        ),
    ] = None,
) -> None:
    """Courbes d'activité journalières et saisonnières d'une cible du détecteur, confrontées
    aux patrons de Courtois et al. 2025 (§6 niveau 3, M4). Demande les décisions de
    `blanci score`."""
    if by not in ("site", "mic_id"):
        raise typer.BadParameter("--by attend site ou mic_id")
    cfg = _cfg(ctx)
    con = connect(config_path(cfg, "db"))
    reference = {
        key: pd.read_csv(path)
        for key, path in (("hour", reference_hours), ("month", reference_months))
        if path is not None
    }
    out = activity_curves(
        con, encoder, cfg, head, fusion, dataset, by, reference or None, suspects_detected,
        target=cible,
    )  # fmt: skip
    which = f"_{out['target']}" if len(TARGET_CODES) > 1 else ""
    stem = f"activite_{encoder}_{out['head_version']}{which}" + (f"_{dataset}" if dataset else "")
    paths = write_activity_report(
        config_path(cfg, "reports"),
        stem,
        out["diel"],
        out["seasonal"],
        out["checks"],
        out["correlations"],
        cfg["activity"]["min_correlation"],
        f"{encoder} tête {out['head_version']}" + (f", jeu {dataset}" if dataset else ""),
    )
    for r in out["checks"].to_dict("records"):
        typer.echo(
            f"  {r[by]:<14} {r['recordings']:>6} enr.  pics/autres {r['peak_ratio']:.2f}  "
            f"mois forts/creux {r['season_ratio']:.2f}  "
            f"{'patrons retrouvés' if r['peaks_found'] and r['season_found'] else 'À EXAMINER'}"
        )
    typer.echo(f"rapport : {paths[0]}")


@app.command()
def evaluate(
    ctx: typer.Context,
    encoder: Annotated[str, typer.Option(help="Identifiant d'encodeur.")],
    level: Annotated[str, typer.Option(help="window | recording.")] = "recording",
    holdout: Annotated[
        str | None, typer.Option(help="Sites tenus à l'écart, par exemple tresor,kaw (§6).")
    ] = None,
    frozen: Annotated[
        str | None,
        typer.Option(help="Juger la dernière tête sur un jeu gelé (version, ou « last »)."),
    ] = None,
    cible: Annotated[
        str | None,
        typer.Option(
            help="Cible du détecteur (config/cible.yaml) ; facultative s'il n'y en a qu'une."
        ),
    ] = None,
) -> None:
    """Évalue sur des sites tenus à l'écart, ou en folds groupés par micro si aucun n'est donné.

    Avec --frozen : la tête enregistrée, à son seuil, sur un jeu gelé jamais vu (§6).
    """
    if level not in ("window", "recording"):
        raise typer.BadParameter("--level attend window ou recording")
    cfg = _cfg(ctx)
    con = connect(config_path(cfg, "db"))
    if frozen:
        result = evaluate_frozen(
            con, encoder, cfg, frozen_version=None if frozen == "last" else frozen, target=cible
        )
        which = f" ({result['target']})" if len(TARGET_CODES) > 1 else ""
        typer.echo(
            f"{encoder} tête {result['head_version']}{which} — jeu gelé "
            f"{result['frozen_version']} "
            f"({result['n_recordings']} enregistrements écoutés en entier)"
        )
        for lvl in ("recording", "window"):
            m = result[lvl]
            typer.echo(
                f"  {lvl} : {m['n_pos']} positifs, {m['n_neg']} négatifs, AP {m['ap']:.3f} "
                f"[{m['ap_lo']:.3f} ; {m['ap_hi']:.3f}]"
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
        return
    metrics = evaluate_holdout(con, encoder, cfg, _split(holdout), level=level)
    typer.echo(f"{metrics['encoder_id']} — {metrics['protocol']}, niveau {metrics['level']}")
    typer.echo(f"  {metrics['n_pos']} positifs, {metrics['n_neg']} négatifs")
    typer.echo(f"  AP {metrics['ap']:.3f} [{metrics['ap_lo']:.3f} ; {metrics['ap_hi']:.3f}]")
    for p in cfg["benchmark"]["precisions"]:
        typer.echo(
            f"  rappel à P≥{p} : {metrics[f'recall@p{p}']:.3f} "
            f"[{metrics[f'recall@p{p}_lo']:.3f} ; {metrics[f'recall@p{p}_hi']:.3f}]"
        )
    typer.echo(
        f"  rappel par strate, fenêtres, au seuil de précision ≥ {metrics['stratum_precision']} :"
    )
    for r in metrics["by_stratum"].to_dict("records"):
        typer.echo(
            f"    {r['by']} {r['stratum']:<12} {r['n_pos']:>4} positifs  rappel {r['recall']:.2f} "
            f"[{r['recall_lo']:.2f} ; {r['recall_hi']:.2f}]"
        )


@app.command()
def freeze(
    ctx: typer.Context,
    source: Annotated[Path, typer.Argument(help="File CSV (recording_id) : candidats_gele.csv…")],
    version: Annotated[str, typer.Option(help="Nom de la version : v1, v2…")],
) -> None:
    """Gèle des enregistrements (§6) : jamais entraînés, seulement jugés. Irréversible."""
    cfg = _cfg(ctx)
    con = connect(config_path(cfg, "db"))
    path, report = freeze_recordings(con, cfg, source, version)
    typer.echo(
        f"jeu gelé {version} : {report['n_recordings']} enregistrements ({path}, lecture seule)"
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


@app.command()
def onsets(
    ctx: typer.Context,
    subset: Annotated[
        str | None, typer.Option(help="« benchmark » : annotés + négatifs appariés seulement.")
    ] = None,
    site: Annotated[str | None, typer.Option(help="Restreindre à un site.")] = None,
    workers: Annotated[int, typer.Option(help="Fils de lecture et de calcul.")] = 4,
    cible: Annotated[
        str | None,
        typer.Option(help="Une cible du détecteur (config/cible.yaml). Défaut : toutes."),
    ] = None,
) -> None:
    """Débuts de notes par enregistrement et par cible (traitement du signal, §3), selon la
    bande et la durée des notes de chaque cible. Lit l'audio une fois, n'encode rien.

    Seule commande qui les calcule (`blanci embed` ne le fait pas) : à lancer avant `fusion`,
    qui en a besoin. Reprenable : les enregistrements traités pour chaque cible sont sautés.
    """
    cfg = _cfg(ctx)
    con = connect(config_path(cfg, "db"))
    recordings = select_recordings(con, site=site)
    if subset == "benchmark":
        wanted = benchmark_subset(con, cfg)
        recordings = recordings[recordings["recording_id"].isin(wanted["recording_id"])]
    report = compute_onsets(
        con,
        recordings,
        config_path(cfg, "raw"),
        signals_of(cfg) if cible is None else {resolve_target(cible): signal_of(cfg, cible)},
        cfg["audio"]["channel"],
        workers=workers,
    )
    typer.echo(
        f"{report['computed']} enregistrements traités, {report['skipped']} déjà faits, "
        f"{report['errors']} illisibles ; {report['onsets']} débuts de notes"
    )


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
            help="Cible du détecteur (config/cible.yaml) ; facultative s'il n'y en a qu'une."
        ),
    ] = None,
) -> None:
    """Fusion (§3) de la tête d'une cible : évaluée hors-fold contre la tête seule, puis
    enregistrée pour `score`."""
    cfg = _cfg(ctx)
    con = connect(config_path(cfg, "db"))
    result = train_fusion(con, encoder, cfg, head, target=cible)
    typer.echo(
        f"{result['model_id']} : {result['n_windows']} fenêtres, "
        f"{result['n_with_onsets']} avec débuts de notes"
    )
    for level in ("recording", "window"):
        h, f = result["comparison"][f"head_{level}"], result["comparison"][f"fusion_{level}"]
        typer.echo(
            f"  {level} : AP tête {h['ap']:.3f} → fusion {f['ap']:.3f} ; "
            f"rappel à P≥0.1 {h['recall@p0.1']:.2f} → {f['recall@p0.1']:.2f}"
        )
    p = result["paired"]
    typer.echo(
        f"  écart d'AP par enregistrement {p['diff']:+.3f} [{p['lo']:+.3f} ; {p['hi']:+.3f}] : "
        f"{'significatif' if p['significant'] else 'non significatif'}"
    )
    coefs = ", ".join(f"{k} {v:+.2f}" for k, v in result["coefficients"].items())
    typer.echo(f"  {result['method']}, traitement du signal : {result['position'] or 'absent'}")
    typer.echo(f"  coefficients (standardisés) : {coefs}")
    parts = ", ".join(f"{k} {v:.0%}" for k, v in result["weights"].items())
    typer.echo(f"  part de chaque entrée : {parts}")
    typer.echo(
        f"  seuil {result['threshold']:.3f} (rappel {result['recall_at_threshold']:.2f}) ; "
        "décider avec : blanci score --fusion"
    )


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
            help="Cible du détecteur (config/cible.yaml) ; facultative s'il n'y en a qu'une."
        ),
    ] = None,
) -> None:
    """Benchmark de la fusion (DECISIONS n° 94–95) : emplacement du module de traitement du signal ×
    méthode de fusion (pondération apprise, fixée, cherchée, moyenne, rangs, OU, ET), contre la
    tête seule, avec la part de chaque entrée."""
    from blanci.combination.stacking import fusion_benchmark, positions_from
    from blanci.evaluation.benchmark import to_markdown

    cfg = _cfg(ctx)
    con = connect(config_path(cfg, "db"))
    wanted = [positions_from(p) for p in positions.split(";")] if positions else None
    out = fusion_benchmark(
        con,
        cfg,
        encoder,
        _split(methods) or None,
        wanted,
        _split(sources) if sources is not None else None,
        target=resolve_target(cible),
    )
    reports = config_path(cfg, "reports")
    stem = f"fusion_{encoder}{target_part(cible, '_')}".replace(":", "_")
    for name in ("table", "comparisons", "weights"):
        out[name].to_csv(reports / f"{stem}_{name}.csv", index=False)
    table = out["table"]
    shown = ["position", "method", "inputs", "level", "ap", "ap_lo", "ap_hi", "ap_fold_mean"]
    shown += ["ap_raw", "recall@p0.1"]
    text = [f"# Benchmark de la fusion : {encoder}", ""]
    for level in ("recording", "window"):
        part = table[table["level"] == level]
        text += [f"## Niveau {level}", "", to_markdown(part[[c for c in shown if c in part]]), ""]
    text += ["## Contre la tête seule (enregistrements)", "", to_markdown(out["comparisons"]), ""]
    text += ["## Part de chaque entrée", "", to_markdown(out["weights"]), ""]
    (reports / f"{stem}.md").write_text(chr(10).join(text), encoding="utf-8")
    for row in table[table["level"] == "recording"].to_dict("records"):
        typer.echo(f"  {row['position']:<28} {row['method']:<12} {_ap_line(row)}")
    typer.echo(f"rapport : {reports / (stem + '.md')}")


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
) -> None:
    """Ensemble de modèles (DECISIONS n° 96) : combinaison par enregistrement de sources du
    stock hors-fold (`blanci sources` les liste), ou concaténation d'embeddings."""
    from blanci.combination.ensemble import concat_benchmark, run_ensemble
    from blanci.evaluation.benchmark import to_markdown

    cfg = _cfg(ctx)
    con = connect(config_path(cfg, "db"))
    reports = config_path(cfg, "reports")
    if concat:
        table = concat_benchmark(con, cfg, _split(concat), _split(methods) or None)
        stem = "ensemble_concat_" + "+".join(_split(concat)).replace(":", "_")
        table.to_csv(reports / f"{stem}.csv", index=False)
        for row in table[table["level"] == "recording"].itertuples():
            typer.echo(f"  {row.encoders} / {row.head} : AP {row.ap:.3f}")
        typer.echo(f"tableau : {reports / (stem + '.csv')}")
        return
    if not sources:
        raise typer.BadParameter("--sources ou --concat")
    out = run_ensemble(con, cfg, _split(sources), _split(methods) or None, allow_mixed)
    stem = "ensemble"
    out["table"].to_csv(reports / f"{stem}.csv", index=False)
    out["comparisons"].to_csv(reports / f"{stem}_comparaisons.csv", index=False)
    text = [
        f"# Ensemble de modèles ({out['n_recordings']} enregistrements communs)",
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
    from blanci.evaluation.oof import list_sources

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
            help="Cible du détecteur (config/cible.yaml) ; facultative s'il n'y en a qu'une."
        ),
    ] = None,
) -> None:
    """Banc d'essai d'un détecteur audio → score (DECISIONS n° 97) : hors-fold sur les folds
    communs s'il apprend, scores rangés dans le stock commun. Lit l'audio (lecture seule)."""
    from blanci.heads.detectors import evaluate_detector, get_detector

    cfg = _cfg(ctx)
    con = connect(config_path(cfg, "db"))
    cible = resolve_target(cible)
    out = evaluate_detector(con, cfg, get_detector(detector, cfg, cible), target=cible)
    for row in out["table"].itertuples():
        typer.echo(f"  {row.level:<10} AP {row.ap:.3f} [{row.ap_lo:.3f} ; {row.ap_hi:.3f}]")
    typer.echo(f"scores hors-fold : {out['source']}")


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
) -> None:
    """Benchmark complet des modèles (DECISIONS n° 98) : encodeurs × têtes, baselines,
    fusions, ensembles, détecteurs, sur les mêmes enregistrements."""
    from blanci.evaluation.benchmark import to_markdown
    from blanci.evaluation.full_benchmark import run_full_benchmark

    cfg = _cfg(ctx)
    con = connect(config_path(cfg, "db"))
    out = run_full_benchmark(con, cfg, _split(sources) or None, reference, common=not own)
    reports = config_path(cfg, "reports")
    out["table"].to_csv(reports / "benchmark_complet.csv", index=False)
    out["comparisons"].to_csv(reports / "benchmark_complet_comparaisons.csv", index=False)
    shown = [
        "source",
        "kind",
        "n_recordings",
        "n_pos",
        "ap",
        "ap_lo",
        "ap_hi",
        "ap_fold_mean",
        "recall@p0.1",
        "dim",
        "windows_per_s",
        "up_to_date",
    ]
    table = out["table"]
    chosen = (
        " (la meilleure AP, choisie après coup : les écarts à elle sont gonflés)"
        if out["reference_post_hoc"]
        else ""
    )
    text = [
        "# Benchmark complet des modèles",
        "",
        f"{out['n_common_recordings']} enregistrements ; référence : {out['reference']}{chosen}.",
        "Rappel : seuil choisi sur les autres folds (DECISIONS n° 140).",
        "Colonnes à remplir à la main : licence, prise en main (§2).",
        "",
        to_markdown(table[[c for c in shown if c in table]]),
        "",
        "## Contre la référence (bootstrap apparié par micro, Holm sur le tableau)",
        "",
        to_markdown(out["comparisons"]),
        "",
        "## Rappel par site (précision plancher)",
        "",
        to_markdown(out["by_site"].reset_index()) if len(out["by_site"]) else "_(vide)_",
    ]
    (reports / "benchmark_complet.md").write_text(chr(10).join(text), encoding="utf-8")
    for row in table.itertuples():
        stale = "" if row.up_to_date else "  (labels changés depuis : à relancer)"
        typer.echo(f"  {row.kind:<13} {row.source:<55} AP {row.ap:.3f}{stale}")
    typer.echo(f"rapport : {reports / 'benchmark_complet.md'}")


@app.command()
def select(
    ctx: typer.Context,
    method: Annotated[
        str,
        typer.Option(
            help="active, similarity, coverage, cluster, audit, random, negative_mining, "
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
    mode: Annotated[
        str | None,
        typer.Option(help="negative_mining : unlikely ou false_friends ; gaps : scores ou labels."),
    ] = None,
    site: Annotated[str | None, typer.Option(help="Restreindre à un site (ou des sites).")] = None,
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
    dataset: Annotated[str | None, typer.Option(help="similarity : chercher dans ce jeu.")] = None,
    paired_negatives: Annotated[
        bool,
        typer.Option(help="similarity : retrancher la similarité aux négatifs appariés (§3)."),
    ] = True,
    cible: Annotated[
        str | None,
        typer.Option(
            help="active, negative_mining, suspects, gaps : la cible dont on lit les scores ; "
            "facultative s'il n'y en a qu'une."
        ),
    ] = None,
) -> None:
    """Outil de sélection (DECISIONS n° 99) : une méthode, une file files/<nom>/ (candidats.csv,
    LISEZMOI.md) pour le poste d'annotation. Remplace `queue` (`--method active`) et `search`
    (`--method similarity`)."""
    from blanci.annotation.selection import select_candidates, write_queue

    cfg = _cfg(ctx)
    con = connect(config_path(cfg, "db"))
    options: dict[str, Any] = {"seed": seed}
    if n is not None:
        options["n"] = n
    if mix:
        options["mix"] = [float(v) for v in _split(mix)]
        if len(options["mix"]) != 3:
            raise typer.BadParameter("--mix attend trois proportions, par exemple 0.6,0.2,0.2")
    if head:
        options["version"] = head
    if cible:
        options["target"] = cible
    if dataset:
        options["dataset"] = dataset
    if not paired_negatives:
        options["paired_negatives"] = False
    if mode:
        options["mode"] = mode
    if site:
        options["site"], options["sites"] = site, _split(site)
    if whole:
        options["whole"] = True
    queue = select_candidates(con, cfg, method, encoder, **options)
    if queue.empty:
        typer.echo("aucun candidat")
        raise typer.Exit(1)
    for reason, count in queue["reason"].value_counts().items():
        typer.echo(f"  {reason:<28} {count}")
    about = {"commande": f"blanci select --method {method}", "encodeur": encoder} | options
    path = write_queue(cfg, queue, name or method, about)
    typer.echo(f"{len(queue)} candidats : {path}")


@app.command("cluster-status")
def cluster_status_command(
    ctx: typer.Context,
    encoder: Annotated[str, typer.Option(help="Stock d'encodeur des groupes.")],
) -> None:
    """Groupes de `select --method cluster` : écoutes faites, labels entendus, homogénéité."""
    from blanci.annotation.selection import cluster_status

    cfg = _cfg(ctx)
    table = cluster_status(
        connect(config_path(cfg, "db")), cfg, encoder, cfg["selection"]["cluster_min_checked"]
    )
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
        bool, typer.Option(help="Étiqueter même si le groupe n'est pas homogène.")
    ] = False,
) -> None:
    """Étiquetage en bloc d'un groupe homogène (§5 bis, C2) : toutes ses fenêtres non écoutées
    reçoivent le label entendu (source « bulk »)."""
    from blanci.annotation.selection import label_cluster

    cfg = _cfg(ctx)
    written = label_cluster(
        connect(config_path(cfg, "db")),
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
    from blanci.annotation.selection import export_clips
    from blanci.annotation.workbench import load_candidates

    cfg = _cfg(ctx)
    con = connect(config_path(cfg, "db"))
    manifest = export_clips(
        cfg,
        load_candidates(queue, con),
        name,
        context,
        0 if cfg["audio"]["channel"] == "mean" else int(cfg["audio"]["channel"]),
    )
    typer.echo(f"extraits et manifeste : {manifest}")


@app.command("qc-calibrate")
def qc_calibrate(ctx: typer.Context) -> None:
    """Seuils du contrôle qualité mesurés sur les fenêtres étiquetées (lit l'audio, n'écrit
    rien dans la config) : effet des seuils actuels et seuils proposés."""
    from blanci.evaluation.qc_calibration import (
        calibration_indices,
        current_flags,
        labelled_windows,
        suggest_thresholds,
    )

    cfg = _cfg(ctx)
    con = connect(config_path(cfg, "db"))
    windows = labelled_windows(con)
    typer.echo(
        f"{len(windows)} fenêtres étiquetées, {windows['recording_id'].nunique()} "
        f"enregistrements lus en entier : "
        + ", ".join(f"{g} {n}" for g, n in windows["group"].value_counts().items())
    )
    indices = calibration_indices(windows, config_path(cfg, "raw"), cfg["audio"]["channel"])
    table = suggest_thresholds(indices, cfg["qc"])
    for r in table.to_dict("records"):
        typer.echo(
            f"  {r['flag']:<10} {r['index']} {r['direction']} {r['current']:g} : "
            f"cibles signalées {r['targets_flagged_now']}/{r['targets']}, enregistrements à "
            f"cibles ({TARGETS_TEXT}) signalées {r['species_flagged_now']}/"
            f"{r['species_recordings']} ; "
            f"proposé {r['suggested']:.4g} → cibles {r['targets_flagged_suggested']}/"
            f"{r['targets']} ({r['reason']})"
        )
    reports = config_path(cfg, "reports")
    _write_csv(indices.drop(columns=["path"]), reports / "qc_indices.csv", "indices")
    _write_csv(table, reports / "qc_calibration.csv", "seuils")
    _write_csv(current_flags(indices, cfg["qc"]), reports / "qc_drapeaux_actuels.csv", "drapeaux")


@app.command()
def tokens(
    ctx: typer.Context,
    encoder: Annotated[str, typer.Option(help="Nom dans encoders.models (perch_v2).")],
    overlap: Annotated[
        float | None, typer.Option(help="Chevauchement du stock. Défaut : encoders.overlap.")
    ] = None,
) -> None:
    """Jetons des fenêtres du benchmark pour la sonde attentive (§3). Encode ~1 500 fenêtres."""
    cfg = _cfg(ctx)
    con = connect(config_path(cfg, "db"))
    overlap = overlap_from_cfg(cfg) if overlap is None else overlap
    report = compute_tokens(con, get_encoder(encoder, cfg), cfg, overlap)
    typer.echo(
        f"{report['windows']} fenêtres ({report['recordings']} enregistrements), "
        f"{report['skipped']} déjà faites ; `blanci benchmark` ajoute alors la sonde attentive"
    )


@anuraset_app.command("prepare")
def anuraset_prepare(ctx: typer.Context) -> None:
    """AnuraSet (§2) : extrait raw_data.zip et l'inventorie (--config anuraset/anuraset.yaml)."""
    from blanci.evaluation.anuraset import prepare

    cfg = _cfg(ctx)
    if "anuraset" not in cfg:
        raise typer.BadParameter("lancer avec --config anuraset/anuraset.yaml")
    report = prepare(connect(config_path(cfg, "db")), cfg)
    typer.echo(
        f"{report['extracted']} fichiers extraits, {report['added']} inventoriés, "
        f"{report['errors']} illisibles"
    )


@app.command()
def prevalence(ctx: typer.Context) -> None:
    """R73 : part des fenêtres positives dans le stock, mesurée sur les seules fenêtres écoutées
    sans que le détecteur les ait choisies (strate aléatoire, audit). À reporter dans
    decision.prevalence de la config pour choisir le seuil (blanci train)."""
    from blanci.service import estimate_prevalence

    cfg = _cfg(ctx)
    w3 = cfg["grids"]["w3"]
    out = estimate_prevalence(
        connect(config_path(cfg, "db")), window_s=w3["window_s"], hop_s=w3["hop_s"]
    )
    if not out["n_windows"]:
        typer.echo("aucune fenêtre écoutée au hasard (sources random, audit) : rien à estimer")
        return
    typer.echo(
        f"{out['n_positive']} positives sur {out['n_windows']} fenêtres écoutées au hasard : "
        f"prévalence {out['prevalence']:.4f} [{out['lo']:.4f} ; {out['hi']:.4f}]"
    )
    if out["n_positive"] < 20:
        typer.echo("moins de 20 positives : intervalle large, à consolider avant de s'en servir")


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
    from blanci.evaluation.anuraset import (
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
    con = connect(config_path(cfg, "db"))
    calls = read_strong_labels(project_path(cfg["anuraset"]["labels"]))
    out = run_anuraset_heads(con, cfg, encoder, chosen, calls, _split(methods) or None)
    path = write_anuraset_heads_report(out, encoder, config_path(cfg, "reports"))
    table = out["table"]
    for r in table[table["level"] == "recording"].to_dict("records"):
        typer.echo(f"  {r['species']:<8} {r['head']:<22} AP {r['ap']:.3f}")
    typer.echo(f"rapport : {path}")


@anuraset_app.command("profile")
def anuraset_profile(
    ctx: typer.Context,
    audio: Annotated[
        bool, typer.Option(help="Mesurer la fréquence dominante (lit quelques chants).")
    ] = True,
) -> None:
    """Profil des espèces d'AnuraSet et suggestion d'espèces proches d'A. blanci (§2)."""
    from blanci.evaluation.anuraset import (
        dominant_frequencies,
        read_strong_labels,
        species_profile,
        suggest_species,
    )

    cfg = _cfg(ctx)
    acfg = cfg["anuraset"]
    calls = read_strong_labels(project_path(acfg["labels"]))
    profile = species_profile(calls, acfg["max_call_s"])
    if audio:
        con = connect(config_path(cfg, "db"))
        recordings = pd.read_sql_query("SELECT path FROM recordings", con)
        freqs = dominant_frequencies(
            calls, config_path(cfg, "raw"), recordings, acfg["profile_per_species"]
        )
        profile = profile.merge(freqs, left_on="species", right_index=True, how="left")
        chosen = suggest_species(profile)  # note brève, 3–6 kHz, ≥ 300 chants, ≥ 2 sites
        typer.echo("Espèces proches d'A. blanci (note brève, 3–6 kHz, ≥ 2 sites) :")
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
    profil des espèces et choix (note brève en 3–6 kHz d'abord), embeddings, encodeurs puis
    têtes et régularisations, un fold par site. Reprenable : ce qui est fait est sauté."""
    from blanci.evaluation.anuraset import (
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
    con = connect(config_path(cfg, "db"))
    report = prepare(con, cfg)
    typer.echo(f"1. inventaire : {report['extracted']} extraits, {report['added']} ajoutés")
    calls = read_strong_labels(project_path(acfg["labels"]))
    profile = species_profile(calls, acfg["max_call_s"])
    recordings = pd.read_sql_query("SELECT path FROM recordings", con)
    freqs = dominant_frequencies(
        calls, config_path(cfg, "raw"), recordings, acfg["profile_per_species"]
    )
    profile = profile.merge(freqs, left_on="species", right_index=True, how="left")
    _write_csv(profile, config_path(cfg, "reports") / "anuraset_especes.csv", "profil")
    fixed = _split(species) or list(acfg.get("species") or [])
    if fixed:
        chosen = profile[profile["species"].isin(fixed)].assign(criterion="fixée")
    else:
        chosen = choose_species(profile, n_species)
    if chosen.empty:
        raise typer.BadParameter("aucune espèce sur deux sites avec assez de chants")
    typer.echo("2. espèces : " + ", ".join(chosen["species"]))
    from blanci.evaluation.anuraset import campaign_recordings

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
        )
        typer.echo(
            f"3. {done.encoder_id} : {done.recordings} encodés, {done.skipped} déjà faits "
            f"({done.windows_per_s:.1f} fenêtres/s)"
        )
        encoder_ids.append(done.encoder_id)
    out = run_anuraset_campaign(con, cfg, encoder_ids, calls, chosen, _split(methods) or None)
    path = write_campaign_report(out, config_path(cfg, "reports"))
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
    from blanci.evaluation.anuraset import (
        read_strong_labels,
        run_anuraset_benchmark,
        write_anuraset_report,
    )

    cfg = _cfg(ctx)
    chosen = _split(species) or list(cfg["anuraset"]["species"])
    if not chosen:
        raise typer.BadParameter("aucune espèce : --species ou anuraset.species (voir profile)")
    con = connect(config_path(cfg, "db"))
    calls = read_strong_labels(project_path(cfg["anuraset"]["labels"]))
    results, comparisons = run_anuraset_benchmark(con, cfg, _split(encoders), chosen, calls)
    path = write_anuraset_report(results, comparisons, config_path(cfg, "reports"))
    for r in results[results["level"] == "window"].to_dict("records"):
        typer.echo(f"  {r['encoder_id']:<24} {r['species']:<8} {r['probe']:<16} AP {r['ap']:.3f}")
    typer.echo(f"rapport : {path}")


@app.command()
def cluster(
    ctx: typer.Context,
    encoder: Annotated[str, typer.Option(help="Identifiant d'encodeur (nom-version).")],
    mode: Annotated[str, typer.Option(help="c0 : exploration globale ; c1 : détection ?")] = "c0",
    n: Annotated[
        int | None, typer.Option(help="C0 : fenêtres tirées ; C1 : négatifs appariés.")
    ] = None,
) -> None:
    """Clustering HDBSCAN sur ACP (§5 bis) : groupes, AMI avec les micros, verdict C1."""
    cfg = _cfg(ctx)
    con = connect(config_path(cfg, "db"))
    if mode not in ("c0", "c1"):
        raise typer.BadParameter("c0 ou c1", param_hint="--mode")
    summary, table, windows = run_clustering(con, encoder, cfg, mode, n)
    typer.echo(
        f"{summary['n_windows']} fenêtres, {summary['n_clusters']} groupes, "
        f"{summary['noise_share']:.0%} de bruit, AMI groupes/micros {summary['ami_mic']:.2f}"
    )
    if mode == "c1":
        typer.echo(
            f"meilleur groupe : rappel {summary['best_recall']:.2f}, enrichissement "
            f"{summary['best_enrichment']:.1f} → C1 {'réussi' if summary['passed'] else 'échoué'}"
        )
    if "share_site" in summary:  # site contre micro (27/09)
        typer.echo(
            f"variance des embeddings : site {summary['share_site']:.0%}, micro dans son site "
            f"{summary['share_mic']:.0%}, dans un micro {summary['share_within']:.0%} "
            f"({summary['n_sites']} sites, {summary['n_mics']} micros)"
            + (f" ; AMI groupes/sites {summary['ami_site']:.2f}" if "ami_site" in summary else "")
        )
    reports = config_path(cfg, "reports")
    _write_csv(table, reports / f"cluster_{mode}_{encoder}.csv", "groupes")
    _write_csv(windows, reports / f"cluster_{mode}_{encoder}_fenetres.csv", "fenêtres")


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
    from blanci.service import PCA_KEPT, PCA_MARKS, run_pca_curve, write_pca_curve

    cfg = _cfg(ctx)
    summary, curve = run_pca_curve(connect(config_path(cfg, "db")), encoder, cfg, n)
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
    annotators: Annotated[str, typer.Option(help="Deux annotateurs, ex. « léonard,tuteur ».")],
) -> None:
    """Accord de deux annotateurs sur ce qu'ils ont tous deux écouté dans le poste (§5,
    calibration) : leurs fenêtres tracées, projetées sur la grille w3, comparées fenêtre par
    fenêtre de la grille."""
    names = _split(annotators)
    if len(names) != 2:
        raise typer.BadParameter("deux noms séparés par une virgule", param_hint="--annotators")
    cfg = _cfg(ctx)
    con = connect(config_path(cfg, "db"))
    w3 = cfg["grids"]["w3"]
    summary, table = annotator_agreement(con, *names, w3["window_s"], w3["hop_s"])
    if not summary["n_windows"]:
        typer.echo("aucun extrait écouté par les deux")
        raise typer.Exit(1)
    typer.echo(
        f"{summary['n_windows']} fenêtres communes : même label {summary['label_agreement']:.0%}, "
        f"même réponse cible ({TARGETS_TEXT}) ou non {summary['target_agreement']:.0%}, accord sur "
        f"les positifs {summary['positive_agreement']:.2f} ({summary['n_positive_first']} "
        f"contre {summary['n_positive_second']} positifs) ; {summary['n_edge']} fenêtres au bord "
        "d'une fenêtre tracée, mises de côté"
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
    rows = []
    for name in _split(encoders):
        typer.echo(f"{name} : chargement et mesure…")
        row = measure_in_subprocess(name, Path(config).resolve() if config else None, n_windows)
        rows.append(row)
        if "error" in row:
            typer.echo(f"  échec : {row['error']}")
        else:
            typer.echo(
                f"  {row['windows_per_s']:.1f} fenêtres/s, ×{row['realtime_factor']:.0f} temps "
                f"réel, campagne {row['campaign_h']:.0f} h, {row['peak_memory_mb']:.0f} Mo, "
                f"dim {row['dim']}{' (jetons)' if row['has_tokens'] else ''}"
            )
    paths = write_throughput_report(rows, config_path(cfg, "reports"), machine_description())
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
    sites: Annotated[str | None, typer.Option(help="Sites, ex. « CDR,PatawaOuest ».")] = None,
    name: Annotated[str, typer.Option(help="Nom de la file : files/<nom>/candidats.csv.")] = "lot1",
    seed: Annotated[int, typer.Option(help="Graine du tirage.")] = 0,
    plan: Annotated[
        bool,
        typer.Option(
            "--plan",
            help="Tirage par plan (§5.2–5.5) : partition des points, lot 1 et jeu de test, "
            "réglés par la section `plan` de la configuration (les autres options sont ignorées).",
        ),
    ] = False,
    force: Annotated[
        bool,
        typer.Option(
            "--force",
            help="Avec --plan : réécrire files/lot1 et files/test_v1 même si le tirage diffère "
            "de la file déjà écrite.",
        ),
    ] = False,
) -> None:
    """File d'écoute pour le poste d'annotation (§5) : tirage par plan du lot 1 (`--plan`),
    strate aléatoire, enregistrements entiers (audit aléatoire et jeu gelé, §6)."""
    cfg = _cfg(ctx)
    con = connect(config_path(cfg, "db"))
    if plan:
        _plan_queues(con, cfg, force)
        return
    wanted = _split(sites) or None
    parts = []
    if random:
        parts.append(random_candidates(con, cfg, random, wanted, seed=seed))
    if whole:
        parts.append(recording_candidates(con, cfg, whole, wanted, reason=reason, seed=seed))
    if flag:
        parts.append(flagged_candidates(con, flag, wanted, seed=seed))
    if not parts:
        raise typer.BadParameter("rien à tirer : --random, --entiers ou --drapeau")
    queue = pd.concat(parts, ignore_index=True).sample(frac=1.0, random_state=seed)
    if queue.empty:
        typer.echo("aucun candidat")
        raise typer.Exit(1)
    for (site, reason), n in queue.groupby(["site", "reason"]).size().items():
        typer.echo(f"  {site:<14} {reason:<20} {n}")
    _write_csv(
        queue.reset_index(drop=True),
        _queue_dir(cfg) / f"candidats_{name}.csv",
        f"{len(queue)} candidats",
    )


def _plan_queues(con, cfg: dict[str, Any], force: bool = False) -> None:
    """Partition versionnée, files `files/lot1/` et `files/test_v1/` (DECISIONS n° 196). Une
    file déjà écrite et identique au tirage est laissée telle quelle ; différente, elle n'est
    réécrite qu'avec `--force` (on écoute peut-être déjà l'ancienne)."""
    import io

    from blanci.annotation.plan import draw_plan
    from blanci.annotation.selection import queue_dir, write_queue

    partition_path = project_path(cfg["plan"]["partition_file"])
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
def annotate(ctx: typer.Context) -> None:
    """Ouvre le poste d'annotation dans le navigateur (groupe `app` : uv sync --group app),
    avec le thème du tableau de bord (`annotation/style.py`) ; une variable STREAMLIT_THEME_…
    déjà posée garde la main."""
    import os
    import subprocess

    from blanci.annotation.style import theme_env

    app_file = Path(__file__).parent / "annotation" / "app.py"
    command = [sys.executable, "-m", "streamlit", "run", str(app_file), "--"]
    config = ctx.parent.params.get("config") if ctx.parent else None
    if config:
        command += ["--config", str(Path(config).resolve())]
    # Pas de question sur l'adresse mail au premier lancement de Streamlit : elle bloquait la
    # fenêtre du poste chez un encadrant (paquet d'écoute) tant qu'on n'appuyait pas sur Entrée.
    quiet = {"STREAMLIT_SERVER_SHOW_EMAIL_PROMPT": "false"}
    raise typer.Exit(subprocess.call(command, env={**theme_env(), **quiet, **os.environ}))


@app.command()
def status(ctx: typer.Context) -> None:
    """Résumé de la base : enregistrements, drapeaux QC, labels."""
    con = connect(config_path(_cfg(ctx), "db"))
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
    typer.echo("Labels :")
    for r in con.execute(
        "SELECT source, label, COUNT(*) n FROM labels "
        "GROUP BY source, label ORDER BY source, n DESC"
    ):
        typer.echo(f"  {r['source']} / {r['label']} : {r['n']}")
