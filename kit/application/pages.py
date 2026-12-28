"""Les pages des étapes d'un projet ouvert (n° 225) : chacune montre ses choix avant tout calcul,
attend qu'on les valide, les écrit dans le `detecteur.yaml` du projet (`donnees.save`), puis lance
la commande des lanceurs dans un processus à part (`calculs.start`) et en suit l'avancement.

`kit.pipeline` et les cibles sont lus à l'import de ce module : `etapes.py` ne l'importe que dans
la page d'un projet ouvert. Aucun calcul ni aucune règle ici : tout vient de `donnees.py`, de la
chaîne et du tableau de bord.
"""

from __future__ import annotations

import sqlite3
import sys
import threading
import time
from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd
import streamlit as st
import yaml

from kit import pipeline
from kit.application import calculs, projets, refaire
from kit.application import donnees as d
from kit.application.etapes import KEY, Step, flash, restart, restarting, show_flash
from kit.core import detecteurs
from kit.core.config import config_path, load_config
from kit.inputs.qc import CHECKS, DISCARD_FLAG

REFRESH_S = 2.0
_VALIDATE = threading.Lock()  # deux onglets qui valident au même instant
# Clés dont la valeur cochée d'avance dépend d'un choix déjà validé ou non (page Scores).
MARKED = {"pipeline.score_encoders", "pipeline.score_heads"}
# Erreurs attendues (configuration, disque débranché, base occupée) : dites, sans trace.
EXPECTED_ERRORS = (OSError, ValueError, KeyError, RuntimeError, sqlite3.Error)


def show(step: Step) -> None:
    """La page de l'étape `step`."""
    if step.url != "visualiser":  # le tableau de bord a son propre titre
        st.title(step.title)
        st.write(step.what)
    if restarting():
        return
    show_flash()
    _targets_notice(step)
    try:
        cfg = load_config()
        running = _job_panel(cfg)
        if not running and (notice := pipeline.redo_notice(cfg)):
            st.warning(f"**Inventaire à finir** : {notice} Avant cela, ne pas se fier "
                       "aux heures ni aux courbes d'activité. Page Données et contrôles, "
                       "bouton « Valider et lancer l'inventaire et les contrôles ».")  # fmt: skip
        BODIES[step.url](cfg, running)
    except EXPECTED_ERRORS as error:
        st.error(f"{error}" if isinstance(error, ValueError) else f"{type(error).__name__} : "
                 f"{error}")  # fmt: skip
        return
    if step.chain:
        _plan_button(cfg, step)


def _targets_notice(step: Step) -> None:
    """Avertit si `cibles.yaml` a changé depuis l'ouverture du projet : les pages gardent les
    anciennes cibles, les calculs lisent les nouvelles (rapports cherchés sous un autre nom)."""
    folder = d.TARGET_FILE.parent
    try:
        if not d.targets_changed():
            return
    except (OSError, ValueError, AttributeError, TypeError, yaml.YAMLError) as error:
        st.error("cibles.yaml a changé depuis l'ouverture du projet et ne se lit plus : "
                 f"{projets.targets_problem(folder, error)}\n\nLe corriger avant tout "
                 "calcul.")  # fmt: skip
        return
    text = ("Les cibles ont changé (cibles.yaml) depuis l'ouverture du projet : les pages montrent "
            "encore les anciennes.")  # fmt: skip
    if not projets.can_reopen(folder):
        st.warning(f"{text} Fermer l'application et la relancer.")
        return
    st.warning(f"{text} Rouvrir le projet.")
    if st.button("Rouvrir le projet", key=KEY + "rouvrir", icon=":material/refresh:"):
        restart(folder.name, step.url)
        st.rerun()


# --- Calcul en cours -----------------------------------------------------------------------------


def _duration(job: calculs.Job) -> str:
    return pipeline._duration(job.seconds)


REDO_STOP = (
    "Attention : cet inventaire refait ne reprend pas là où il en était. Arrêté maintenant, il "
    "laisse une partie des enregistrements à l'ancienne heure ; il faudra relancer l'inventaire, "
    "qui relira tous les fichiers depuis le début."
)


def _redoing(job: calculs.Job, marker: Path) -> bool:
    """Ce calcul est-il un inventaire refait qui relit encore les fichiers, le seul qui ne reprend
    pas où il en était ? Le repère vide ne suffit pas : laissé par un arrêt, il est là aussi
    pendant une comparaison de têtes ou un encodage."""
    return "inventaire" in job.steps and pipeline.redo_state(marker) == {}


@st.fragment(run_every=REFRESH_S)
def _live(folder: str, marker: str) -> None:
    """Suivi du calcul, relu toutes les `REFRESH_S` secondes sans redessiner la page ; à la
    fin, la page entière est relue (résultats). `marker` : `pipeline.redo_marker`
    (`_redoing`)."""
    job = calculs.status(Path(folder))
    if job is None or not job.running:
        st.rerun()
        return
    with st.container(border=True):
        left, right = st.columns([4, 1], vertical_alignment="center")
        left.markdown(f"**Calcul en cours : {job.title}** · depuis {_duration(job)}")
        redoing = _redoing(job, Path(marker))
        if right.button("Arrêter", key=KEY + "arreter", icon=":material/stop_circle:",
                        help="Arrête le calcul tout de suite. "
                        + (REDO_STOP if redoing else "Ce qui est déjà rangé reste "
                           ": relancer l'étape reprend là où elle en était.")):  # fmt: skip
            calculs.stop(Path(folder))
            st.caption("Arrêt demandé…")
        st.code(calculs.tail(job.log) or "(rien d'affiché pour l'instant)", language=None,
                wrap_lines=True)  # fmt: skip
        st.caption(
            "On peut fermer cette page et l'application : le calcul continue, et le suivi reprend "
            "à la réouverture. Pendant ce temps, ne pas lancer les fichiers en un clic du projet."
        )


def _job_panel(cfg: dict[str, Any]) -> bool:
    """Le calcul en cours (rend True), ou le bilan du dernier."""
    folder = d.jobs_folder(cfg)
    job = calculs.status(folder)
    if job is None:
        return False
    if job.running:
        _live(str(folder), str(pipeline.redo_marker(cfg)))
        return True
    when = f"{datetime.fromisoformat(job.started):%d/%m/%Y à %H:%M}"
    if job.state == calculs.LOST:
        text = f"{job.title}, lancé le {when}, a été interrompu (PC éteint ou processus tué)"
        redo = _redoing(job, pipeline.redo_marker(cfg))  # suite dite par `show`
        text += "." if redo else " : relancer l'étape, elle reprend là où elle en était."
    else:
        link = "après" if job.state == calculs.STOPPED else "en"
        text = f"Dernier calcul : {job.title}, {job.state} {link} {_duration(job)} (le {when})."
    output = calculs.tail(job.log, 400)
    unmeasured = d.unmeasured(output)
    show_as = {calculs.DONE: st.success, calculs.FAILED: st.error}.get(job.state, st.warning)
    if unmeasured and job.state == calculs.DONE:  # fini, mais sans la note attendue : pas de vert
        show_as = st.warning
        part = d.partly_measured(output)
        text += (
            " **Mais aucune note par enregistrement n'a pu être calculée :** le détail est dessous."
            if part is None
            else f" **Mais {part[0]} des {part[1]} comparaisons de têtes n'"
            f"{'ont' if part[0] > 1 else 'a'} pas de note par enregistrement :** le détail est "
            "dessous. Les autres en ont une."
        )
    nothing = d.nothing_compared(output)
    missing = d.missing_files(output)  # dossier renommé : écoutes restées sur l'ancien
    unreadable = d.unreadable_files(output)
    problems = [
        said
        for lines, said in (
            (nothing, "aucune tête n'a été comparée"),
            (missing, "des fichiers déjà inventoriés sont introuvables"),
            (unreadable, "des fichiers n'ont pas pu être lus"),
        )
        if lines
    ]
    if problems and job.state == calculs.DONE:
        show_as = st.warning
        text += f" **Mais {' et '.join(problems)} :** voir dessous."
    if d.not_reread(output) and job.state == calculs.DONE:  # détail : `show`, tant que ça dure
        show_as = st.warning
        start = "Des" if problems else "Mais des"
        text += f" **{start} enregistrements déjà inventoriés n'ont pas été relus.**"
    show_as(text)
    for line in [*unmeasured, *nothing, *missing, *unreadable]:
        st.warning(line.replace("<", "\\<"))
    for line in d.relink_lines(output) if job.title in (d.RELINK_TRY, d.RELINK_DONE) else ():
        (st.warning if line.startswith(("REFUSÉ", "À VÉRIFIER")) else st.info)(
            line.replace("<", "\\<"))  # fmt: skip
    notes, clock = d.job_notes(output)
    for line in notes:
        st.caption(line)
    for line in clock:
        st.warning(line.replace("<", "\\<"))
    with st.expander("Ce que le calcul a affiché", icon=":material/terminal:"):
        st.code(output or "(rien)", language=None, wrap_lines=True)
        st.caption(f"Fichier : {job.log}")
    return False


def _save(cfg: dict[str, Any], values: dict[str, Any], raison: str) -> bool:
    """Écrit les choix ; dit ce qui a changé, ce qu'une autre couche remplace, ou l'erreur. Rien
    n'est écrit pendant un calcul (page affichée avant son départ, dans un autre onglet) :
    `detecteur.yaml` doit décrire le passage en cours."""
    if calculs.busy(d.jobs_folder(cfg)):
        flash("error", "Rien n'est écrit, rien n'est lancé : un calcul de ce projet tourne déjà. "
              "L'attendre ou l'arrêter, puis valider de nouveau.")  # fmt: skip
        return False
    try:
        changes, masked = d.save(cfg, values, raison, mark=values.keys() & MARKED)
    except (OSError, ValueError) as error:
        flash("error", f"Rien n'est écrit : {error}")
        return False
    if changes:
        flash("success", "Écrit dans detecteur.yaml :\n\n" + "\n".join(f"- {c}" for c in changes))
    else:
        flash("info", "Choix déjà écrits dans detecteur.yaml : rien à changer.")
    for line in masked:
        flash("warning", line)
    return True


def _launch(
    cfg: dict[str, Any],
    values: dict[str, Any],
    raison: str,
    steps: tuple[str, ...],
    title: str,
    argv: list[str] | None = None,
) -> None:
    """Valide les choix (écrits d'abord : le calcul relit `detecteur.yaml`), puis lance les
    étapes (`argv` : une autre commande que celle des lanceurs) et redessine la page."""
    with _VALIDATE:  # écriture et départ d'un seul tenant
        if _save(cfg, values, raison):
            try:
                argv = argv or calculs.chain_command(cfg["detecteur"]["dossier"], steps)
                calculs.start(d.jobs_folder(cfg), argv, title, steps)
            except (OSError, RuntimeError) as error:
                flash("error", f"Calcul non lancé : {error}")
    st.rerun()


def _launch_button(label: str, key: str, running: bool, disabled: bool = False) -> bool:
    clicked = st.button(
        label,
        key=KEY + key,
        type="primary",
        icon=":material/play_arrow:",
        disabled=running or disabled,
    )
    if running:
        st.info("Un calcul tourne : son suivi et le bouton Arrêter sont en haut de la page.")
    return clicked


def _plan_button(cfg: dict[str, Any], step: Step) -> None:
    st.divider()
    if st.button("Plan à blanc de l'étape", key=f"{KEY}plan-{step.url}",
                 help="Ce que la chaîne ferait avec les réglages écrits, sans rien lancer ni "
                 "écrire (kit <projet> pipeline … --dry-run)."):  # fmt: skip
        st.code("\n".join(pipeline.plan(cfg, list(step.chain))), language=None)


# --- Lectures gardées en mémoire (par date de la base) -------------------------------------------


@st.cache_data(show_spinner="Lecture des drapeaux…", max_entries=4)
def _flags(db: str, stamp: tuple, _cfg: dict[str, Any]) -> d.Flags | None:
    con = pipeline.read_only_database(_cfg)
    if con is None:
        return None
    try:
        return d.read_flags(con)
    finally:
        con.close()


@st.cache_data(show_spinner="Lecture des annotations…", max_entries=4)
def _annotations(
    db: str, stamp: tuple, _cfg: dict[str, Any]
) -> tuple[str, str, pd.DataFrame] | None:
    con = pipeline.read_only_database(_cfg)
    if con is None:
        return None
    try:
        return d.annotation_summary(con)
    finally:
        con.close()


@st.cache_data(show_spinner="Décompte de ce qu'il reste à encoder…", max_entries=64)
def _encoder_plan(
    name: str, subset: bool, stamp: tuple, config: str, _cfg: dict[str, Any]
) -> dict[str, Any]:
    return d.encoder_plan(_cfg, name, subset)


def _read(cfg: dict[str, Any], reader: Callable[[sqlite3.Connection | None], Any]) -> Any:
    """`reader` sur la base en lecture seule (None si elle n'existe pas), refermée ensuite."""
    con = pipeline.read_only_database(cfg)
    try:
        return reader(con)
    finally:
        if con is not None:
            con.close()


def _plans(cfg: dict[str, Any], names: list[str], subset: bool, running: bool, key: str) -> None:
    """Ce qu'il reste à encoder pour chaque encodeur coché. Sur une grosse base, à la demande :
    le décompte lit tout le stock."""
    if running or not names:
        return
    count = _read(cfg, d.recordings_count)
    if not count:
        st.caption("Pas encore de base : le décompte viendra après l'inventaire.")
        return
    if count > d.SLOW_PLAN_RECORDINGS and not st.toggle(
        f"Compter ce qu'il reste à encoder (environ une minute par encodeur : {count} "
        "enregistrements)",
        key=f"{KEY}{key}-compter",
    ):
        return
    for name in names:
        plan = _encoder_plan(name, subset, d.stamp(cfg), d.config_stamp(cfg), cfg)
        st.markdown(f"- {plan['text']}")
        if plan["nothing_annotated"]:
            st.warning(pipeline.NOTHING_ANNOTATED)
        if plan["stale"]:
            st.warning(pipeline.stale_text(name, plan["stock"], plan["stale"]))
        if plan["todo"]:
            st.caption(f"{name} : {plan['weights']}")


# --- Données et contrôles ------------------------------------------------------------------------


def _site_time(cfg: dict[str, Any], running: bool, count: int) -> dict[str, Any]:
    """Décalage horaire du site et horloge des enregistreurs (`_recorder_clock`) : montrés, et
    réglables avant l'inventaire, qui s'en sert pour lire l'heure des noms de fichiers. Rend les
    réglages que les champs changent : lancer l'inventaire sans y toucher n'écrit rien."""
    st.subheader("Heure du site")
    current, declared = d.site_offset(cfg)
    written = d.setting(cfg, projets.OFFSET_KEY)
    shown = d.utc_text(current) if current is not None else str(written)
    possible = current is not None and projets.offset_in_bounds(current)
    if not possible:
        fault = "n'est pas un nombre d'heures" if current is None else "n'existe pas"
        st.warning(f"Heure du site : `{projets.OFFSET_KEY}: {written}` dans les réglages, un "
                   f"décalage qui {fault}. À corriger ci-dessous avant tout calcul.")  # fmt: skip
    elif declared:
        st.markdown(f"Heure du site : **{shown}**. Les heures et les jours locaux en dépendent.")
    else:
        st.warning(f"Heure du site : {shown}, valeur par défaut, à vérifier. Les heures et les "
                   "jours locaux (courbes d'activité, heures de pic) en dépendent.")  # fmt: skip
    others = d.setting(cfg, "recorder.dataset_utc_offset_h") or {}
    hours = {k: d.hours_of(v) for k, v in others.items()} if isinstance(others, dict) else None
    if fault := d.section_fault(cfg, "recorder.dataset_utc_offset_h"):
        st.warning(f"{fault}. À corriger avant tout calcul.")
    elif hours is None or None in hours.values():
        st.warning(f"`recorder.dataset_utc_offset_h: {others}` dans les réglages : attendu, un "
                   "nombre d'heures par jeu. À corriger avant tout calcul, dans detecteur.yaml, "
                   "ou dans local.yaml si le réglage y est écrit.")  # fmt: skip
    elif hours:
        shown = ", ".join(f"{name} {d.utc_text(h)}" for name, h in hours.items())
        st.caption(f"Jeux d'un autre fuseau (recorder.dataset_utc_offset_h) : {shown}.")
    low, high = projets.OFFSET_BOUNDS
    start = current if declared and possible else None
    # La valeur écrite est dans la clé : corrigée à la main dans detecteur.yaml, page ouverte,
    # elle remplace celle que Streamlit garde pour le champ.
    offset = st.number_input(
        "Décalage horaire du site : heure locale moins UTC, en heures", min_value=low,
        max_value=high, step=1.0, format="%g", value=start,
        placeholder="-3 en Guyane, 0 pour un site à l'heure UTC",
        key=f"{KEY}offset-{written if declared else ''}",
    )  # fmt: skip
    clock = _recorder_clock(cfg, offset)
    if count:
        text = ("Des enregistrements sont déjà inventoriés. Si leur heure vient du nom du fichier, "
                "changer ces réglages ne la corrige pas : il faut ensuite refaire ")  # fmt: skip
        if pipeline.pipeline_settings(cfg)["ingest"] == "off":
            name = detecteurs.cli_name(cfg["detecteur"]["dossier"])
            text += f"l'inventaire de chaque jeu : `kit {name} ingest --dataset <jeu> --force`."
        else:
            text += "l'inventaire, avec le bouton « Refaire l'inventaire », plus bas."
        st.caption(text)
    if st.button("Valider l'heure du site", key=KEY + "valider-heure", icon=":material/check:",
                 disabled=running or (offset is None and not clock)):  # fmt: skip
        with _VALIDATE:
            _save(cfg, {**_offset_value(offset), **clock}, "heure du site et des enregistreurs")
        st.rerun()
    return {**_offset_value(None if offset == start else offset), **clock}


CLOCKS = {
    "site": "à l'heure du site",
    "utc": "à l'heure universelle (UTC), le réglage conseillé des AudioMoth",
    "autre": "à une autre heure",
}


def _recorder_clock(cfg: dict[str, Any], offset: float | None) -> dict[str, Any]:
    """À quelle heure était réglée l'horloge des enregistreurs (`recorder.filename_tz_h`), qui
    donne l'heure des noms de fichiers. Rend le réglage à écrire s'il change, vide sinon.
    `offset` : le décalage du site affiché, pour l'exemple."""
    current, written = d.recorder_clock(cfg)
    fits = current is not None and projets.offset_in_bounds(current)
    if written is not None and not fits:
        st.warning(f"Horloge des enregistreurs : `{d.RECORDER_KEY}: {written}` dans les réglages "
                   "n'est pas un décalage possible. À corriger ci-dessous avant tout "
                   "calcul.")  # fmt: skip
    choices = list(CLOCKS)
    start = "site" if written is None else "utc" if current == 0 else "autre"
    chosen = st.radio(
        "Horloge des enregistreurs : à quelle heure étaient-ils réglés pendant la pose ?",
        choices, index=choices.index(start), format_func=CLOCKS.get,
        key=f"{KEY}horloge-{written if written is not None else ''}",
        help="Un enregistreur écrit dans le nom de chaque fichier l'heure de sa propre horloge. "
        "Si le fichier porte aussi son fuseau (en-tête des Song Meter et des AudioMoth), c'est "
        "lui qui est lu, et ce réglage ne change rien. Réglage écrit : " + d.RECORDER_KEY + ".",
    )  # fmt: skip
    clock = {"site": None, "utc": 0.0}.get(chosen)
    if chosen == "autre":
        low, high = projets.OFFSET_BOUNDS
        clock = st.number_input(
            "Horloge des enregistreurs moins UTC, en heures", min_value=low, max_value=high,
            step=1.0, format="%g", value=current if fits and start == "autre" else None,
            placeholder="1 pour des enregistreurs restés à l'heure d'hiver de Paris",
            key=f"{KEY}horloge-heures-{written if written is not None else ''}",
        )  # fmt: skip
        if clock is None:
            st.caption("Donner ce décalage pour que le choix soit écrit.")
            return {}
    if offset is not None:
        st.caption(
            f"Exemple : avec ces deux réglages, `{d.EXAMPLE_NAME}` (06:00 dans le nom) commence à "
            f"**{d.example_hour(offset, clock)}**, heure du site. Si ce n'est pas ce que vous "
            "savez de la pose, l'un des deux est faux."
        )
    if clock == current and (written is None or fits):
        return {}
    return {d.RECORDER_KEY: None if clock is None else projets.written_offset(clock)}


def _offset_value(offset: float | None) -> dict[str, Any]:
    """Le réglage à écrire, vide sans décalage à écrire : jamais une valeur supposée."""
    return {} if offset is None else {projets.OFFSET_KEY: projets.written_offset(offset)}


def _donnees(cfg: dict[str, Any], running: bool) -> None:
    count = _read(cfg, d.recordings_count)
    times = _site_time(cfg, running, count)
    there = _read(cfg, lambda con: d.deposit(con, cfg))
    st.subheader("1. Ce qui est déposé")
    if there.sets is None:
        st.warning(f"Dossier des enregistrements introuvable : {there.raw}. Disque branché ?")
    else:
        sets = ", ".join(there.sets) or "aucun pour l'instant"
        if there.ingest == "off":  # rangement libre : ses dossiers ne sont pas des jeux
            st.markdown("Enregistrements :")
        else:
            st.markdown(
                f"Enregistrements, rangés en `<jeu>/<site>/<micro>/`. Jeux déposés : {sets}."
            )
        st.code(str(there.raw), language=None, wrap_lines=True)
    st.markdown(f"Annotations reçues : {there.tables} table(s) et {there.answers} fichier(s) du "
                "poste d'annotation.")  # fmt: skip
    st.code(str(there.received), language=None, wrap_lines=True)
    if there.ingest == "off":
        st.info("Ce projet s'inventorie à la main (pipeline.ingest: off) : l'étape ne relit que "
                "les annotations et les contrôles.")  # fmt: skip
    if not there.in_base.empty:
        st.caption("Déjà dans la base :")
        st.dataframe(there.in_base, hide_index=True)

    st.subheader("2. Contrôles à calculer")
    st.caption("À choisir avant le calcul : un contrôle qui lit l'audio prend du temps.")
    enabled = d.computed_checks(cfg)
    checks = []
    for name in CHECKS:
        title, text = d.CHECK_TEXTS[name]
        if st.checkbox(f"**{title}** : {text}", value=name in enabled, key=f"{KEY}check-{name}"):
            checks.append(name)
    if "duration_off" in checks and d.setting(cfg, "qc.expected_duration_s") is None:
        st.caption("Durée anormale : sans effet tant que la durée du programme "
                   "(qc.expected_duration_s) n'est pas donnée dans detecteur.yaml.")  # fmt: skip
    if _launch_button("Valider et lancer l'inventaire et les contrôles", "lancer-inventaire",
                      running):  # fmt: skip
        _launch(cfg, {"qc.checks": checks, **times}, "réglages de l'inventaire", ("inventaire",),
                "inventaire et contrôles")  # fmt: skip
    if count and there.ingest != "off":
        _redo_inventory(cfg, running, bool(there.sets), {"qc.checks": checks, **times})
    if count:
        _relink(cfg, running, there.sets is not None)

    st.subheader("3. Enregistrements écartés")
    if running:
        st.caption("À la fin du calcul.")
        return
    flags = _flags(str(config_path(cfg, "db")), d.stamp(cfg), cfg)
    if flags is None or not flags.total:
        st.caption("Après l'inventaire : chaque contrôle avec le nombre d'enregistrements qu'il "
                   "signale, et une case pour l'écarter.")  # fmt: skip
        return
    _exclusions(cfg, flags)
    report = config_path(cfg, "reports") / "inventaire.md"
    if report.is_file():
        with st.expander("Rapport d'inventaire", icon=":material/description:"):
            st.markdown(report.read_text(encoding="utf-8"))


def _redo_inventory(
    cfg: dict[str, Any], running: bool, sounds: bool, values: dict[str, Any]
) -> None:
    """Relire les fichiers déjà inventoriés (`refaire.py`) : ce que cela change et garde, puis le
    bouton. `sounds` : y a-t-il des jeux dans le dossier des sons ? L'état du volet est suivi,
    comme celui de `_relink` : sans cela, il se refermait au clic."""
    with st.expander("Refaire l'inventaire des fichiers déjà lus", icon=":material/restart_alt:",
                     key=KEY + "volet-refaire", on_change="rerun"):  # fmt: skip
        st.markdown(
            "L'inventaire ordinaire ne lit que les nouveaux fichiers. Celui-ci relit tous ceux du "
            "dossier des sons. À faire après un changement d'heure (en haut de cette page).\n\n"
            "- **Ce qui change** : l'heure et la durée de chaque enregistrement, et les contrôles "
            "qui en dépendent.\n"
            "- **Ce qui n'est pas corrigé** : un site ou un micro mal rangé. Leur nom vient des "
            "dossiers. Après avoir renommé un dossier déjà inventorié, passer par « Dossier "
            "renommé après l'inventaire », plus bas : sans cela, ses écoutes restent attachées à "
            "l'ancien emplacement, et ses fichiers sont comptés une seconde fois ou écartés "
            "comme doublons.\n"
            "- **Ce qui est gardé** : toutes les écoutes, les sons déjà encodés, les têtes "
            "entraînées, les enregistrements écartés à l'écoute et les contrôles du son déjà "
            "faits. Les fichiers de son ne sont pas touchés. Un fichier absent ou "
            "illisible garde ce que la base en disait, avec l'ancienne heure : la page le dit, et "
            "il faut relancer l'inventaire quand le fichier est revenu ou réparé.\n"
            "- **Durée** : celle du premier inventaire, car chaque fichier est relu en entier. "
            "Le laisser finir : arrêté en route, il laisse deux heures mêlées dans la base, et il "
            "faut relancer l'inventaire, qui repart alors du début.\n"
            "- **Ensuite** : relancer la page Scores, car le tableau des points d'écoute et les "
            "courbes d'activité gardent les anciennes heures jusque-là."
        )
        if not sounds:
            st.caption("Aucun jeu dans le dossier des sons : rien à relire. Disque branché ?")
        if st.button("Refaire l'inventaire", key=KEY + "refaire-inventaire",
                     icon=":material/restart_alt:", disabled=running or not sounds):  # fmt: skip
            _launch(cfg, values, "inventaire refait", ("inventaire",), "inventaire refait",
                    refaire.command(cfg["detecteur"]["dossier"]))  # fmt: skip


def _relink(cfg: dict[str, Any], running: bool, sounds: bool) -> None:
    """Dossier renommé après l'inventaire (`kit … rattacher`) : l'essai à blanc d'abord ; le
    rattachement ne s'ouvre qu'après lui, tant que la base n'a pas changé. L'état du volet est
    suivi (`key`, `on_change`) : sans cela, il se refermait au premier clic, et cachait le second
    bouton."""
    with st.expander("Dossier renommé après l'inventaire", icon=":material/drive_file_move:",
                     key=KEY + "volet-rattacher", on_change="rerun"):  # fmt: skip
        st.markdown(
            "Un dossier de site ou de micro a changé de nom, et ses écoutes sont restées sur "
            "l'ancien. Cet outil les rattache au nouveau nom, et retire les enregistrements "
            "comptés deux fois.\n\n"
            "- **Comment** : le même son se reconnaît à l'empreinte de son fichier, calculée sur "
            "tout son contenu. Un fichier modifié ou converti n'est donc pas reconnu.\n"
            "- **Ce qui est gardé** : toutes les écoutes, les drapeaux posés à la main, les sons "
            "encodés et les scores. Les fichiers de son ne sont pas touchés.\n"
            "- **Ce qui est refusé** : les cas douteux, par exemple un son écouté sous ses deux "
            "noms. Ils sont listés avec leur raison, et rien ne change pour eux.\n"
            "- **Avant de rattacher** : fermer le poste d'annotation, et copier le dossier `data` "
            "du projet. Le rattachement ne s'annule pas d'un clic.\n"
            "- **Ensuite** : relancer la page Scores."
        )
        if not sounds:
            st.caption("Dossier des sons introuvable. Disque branché ?")
        job = calculs.status(d.jobs_folder(cfg))
        ready = d.relink_seen(cfg, job)
        left, right = st.columns(2)
        chosen = None
        if left.button("1. Voir ce qui serait rattaché", key=KEY + "rattacher-essai",
                       icon=":material/search:", disabled=running or not sounds):  # fmt: skip
            chosen = False
        if right.button("2. Rattacher", key=KEY + "rattacher", icon=":material/link:",
                        disabled=running or not sounds or not ready):  # fmt: skip
            chosen = True
        if not ready:
            st.caption("Le second bouton s'ouvre après un essai à blanc qui a trouvé des "
                       "enregistrements à rattacher.")  # fmt: skip
        if chosen is not None:
            with _VALIDATE:
                try:
                    calculs.start(d.jobs_folder(cfg), d.relink_command(cfg, chosen),
                                  d.RELINK_DONE if chosen else d.RELINK_TRY)  # fmt: skip
                except (OSError, RuntimeError) as error:
                    flash("error", f"Calcul non lancé : {error}")
            st.rerun()


def _exclusions(cfg: dict[str, Any], flags: d.Flags) -> None:
    st.caption(
        "Un enregistrement écarté n'est ni encodé, ni appris, ni scoré ; son fichier n'est pas "
        "touché. Changer ces cases ne relance aucun calcul."
    )
    shown, others = d.exclude_choices(cfg)
    current = d.setting(cfg, "qc.exclude") or []
    computed = pipeline.effective_checks(cfg)
    chosen = []
    for name in shown:
        raised = flags.raised.get(name, 0)
        alone = flags.excluded(d.excluding(cfg, [name])) - flags.excluded([DISCARD_FLAG])
        label = f"Écarte : **{d.FLAG_TEXTS[name]}**, {raised} enregistrement(s) signalé(s)"
        if raised != alone:
            label += f", {alone} écarté(s) en plus par cette seule case"
        if name in CHECKS and name not in computed:
            label += " (contrôle non calculé)"
        if st.checkbox(label, value=name in current, key=f"{KEY}exclude-{name}"):
            chosen.append(name)
    st.caption(f"{d.FLAG_TEXTS[DISCARD_FLAG]} : {flags.raised.get(DISCARD_FLAG, 0)} "
               "enregistrement(s), toujours écartés.")  # fmt: skip
    values = [k for k in current if k in chosen or k in others]
    values += [k for k in chosen if k not in values]
    out = flags.excluded(d.excluding(cfg, values))
    st.metric("Enregistrements gardés", f"{flags.total - out} sur {flags.total}",
              f"{out} écarté(s)", delta_color="off", delta_arrow="off")  # fmt: skip
    if flags.protected:
        st.caption(f"{flags.protected} enregistrement(s) ne sont jamais écartés : une cible y a "
                   "été entendue, ou ils ont été gardés à l'écoute.")  # fmt: skip
    if flags.received:
        others = "autre(s) " if flags.protected else ""  # rien avant : « autre » ne renvoie à rien
        st.caption(
            f"{flags.received} {others}enregistrement(s) ont une cible notée dans une table "
            "d'annotations reçue, et pas encore entendue dans ce projet : ils ne sont pas "
            "protégés, et les cases ci-dessus peuvent les écarter."
        )
    if st.button("Valider ces exclusions", key=KEY + "valider-exclusions", type="primary",
                 icon=":material/check:"):  # fmt: skip
        with _VALIDATE:
            _save(cfg, {"qc.exclude": values},
                  f"{flags.total - out} enregistrements gardés sur {flags.total}")  # fmt: skip
        st.rerun()


# --- Annoter -------------------------------------------------------------------------------------


def _annoter(cfg: dict[str, Any], running: bool) -> None:
    folder = d.jobs_folder(cfg)
    st.subheader("Le poste d'annotation")
    poste = calculs.status(folder, calculs.POSTE)
    if poste is not None and poste.running:
        port = poste.extra["port"]
        st.success("Le poste est ouvert (il met quelques secondes à s'afficher au lancement).")
        left, right = st.columns(2)
        left.link_button("Aller au poste", f"http://localhost:{port}",
                         icon=":material/open_in_new:")  # fmt: skip
        if right.button("Fermer le poste", key=KEY + "fermer-poste"):
            calculs.stop(folder, calculs.POSTE)
            flash("info", "Fermeture du poste demandée. Les écoutes envoyées sont enregistrées.")
            _wait_end(folder)
            st.rerun()
        st.caption("Fermer la fenêtre de l'application ferme aussi le poste.")
    else:
        if poste is not None and poste.state == calculs.FAILED:
            st.error("Le poste s'est arrêté sur une erreur.")
            st.code(calculs.tail(poste.log), language=None)
        ready = config_path(cfg, "db").exists()
        if not ready:
            st.info("Le poste a besoin de l'inventaire : passer d'abord par « Données et "
                    "contrôles ».")  # fmt: skip
        if st.button("Ouvrir le poste", key=KEY + "ouvrir-poste", type="primary",
                     icon=":material/open_in_new:", disabled=not ready):  # fmt: skip
            _open_poste(cfg, folder)
            st.rerun()

    st.subheader("Déjà annoté")
    found = _annotations(str(config_path(cfg, "db")), d.stamp(cfg), cfg)
    if found is None:
        st.caption("Rien : pas encore de base.")
        return
    text, received, table = found
    st.write(text[0].upper() + text[1:] + ".")
    if received:
        st.caption(received)
    if not table.empty:
        st.dataframe(table, hide_index=True)
        st.caption("Fenêtres tracées encore valables, dans la dernière version de chaque écoute. "
                   "« Positif sûr » : une cible entendue sans doute.")  # fmt: skip


def _open_poste(cfg: dict[str, Any], folder: Path) -> None:
    from kit.application.__main__ import poste_port

    detector = str(cfg["detecteur"]["dossier"])
    try:
        port = poste_port(detector)
        argv = [sys.executable, "-m", "kit", detector, "annotate", "--port", str(port)]
        calculs.start(folder, argv, "poste d'annotation", kind=calculs.POSTE, extra={"port": port})
    except (OSError, RuntimeError) as error:
        flash("error", f"Poste non ouvert : {error}")


def _wait_end(folder: Path, seconds: float = 10.0) -> None:
    until = time.monotonic() + seconds
    while calculs.busy(folder, calculs.POSTE) and time.monotonic() < until:
        time.sleep(0.2)


# --- Encodage ------------------------------------------------------------------------------------

ENCODE_TEXTS = {
    "annotated": "les seuls enregistrements annotés : de quoi comparer encodeurs et têtes",
    "all": "tout le corpus gardé : bien plus long, utile une fois l'encodeur choisi",
}


def _encodage(cfg: dict[str, Any], running: bool) -> None:
    settings = pipeline.pipeline_settings(cfg)
    st.subheader("1. Encodeurs")
    first, others = d.known_encoders(cfg)
    chosen = [n for n in first
              if st.checkbox(n, value=n in settings["encoders"], key=f"{KEY}enc-{n}")]  # fmt: skip
    if others:
        with st.expander(f"{len(others)} autres encodeurs"):
            st.caption("Licences et usage commercial : page Visualiser, onglet Licences.")
            chosen += [n for n in others if st.checkbox(n, key=f"{KEY}enc-{n}")]
    st.subheader("2. Ce qui est encodé")
    modes = list(ENCODE_TEXTS)
    mode = st.radio(
        "Ce qui est encodé", modes, index=modes.index(settings["encode"]),
        format_func=ENCODE_TEXTS.get, key=KEY + "encode", label_visibility="collapsed",
    )  # fmt: skip
    _plans(cfg, chosen, mode == "annotated", running, "encodage")
    st.caption("Le seuil de décision ne se choisit pas ici : il est recalculé pour chaque encodeur "
               "à l'entraînement des têtes (page Têtes).")  # fmt: skip
    if not chosen:
        st.warning("Cocher au moins un encodeur.")
    if _launch_button("Valider et lancer l'encodage", "lancer-encodage", running, not chosen):
        _launch(cfg, {"pipeline.encoders": chosen, "pipeline.encode": mode}, "étape Encodage",
                ("encodage",), "encodage")  # fmt: skip


# --- Têtes ---------------------------------------------------------------------------------------


def _tetes(cfg: dict[str, Any], running: bool) -> None:
    from kit.evaluation.head_benchmark import expand_methods, method_groups
    from kit.heads.registre import METHODS
    from kit.tableau.donnees import holm_needs

    settings = pipeline.pipeline_settings(cfg)
    st.subheader("1. Têtes comparées")
    table = d.head_rows(cfg)
    groups = {"classiques": "groupe : têtes classiques", "toutes": "groupe : toutes, sans jetons"}
    options = list(dict.fromkeys([*groups, *table["tête"], *settings["heads"]]))
    heads = st.multiselect(
        "Têtes comparées", options, default=settings["heads"], key=KEY + "heads",
        format_func=lambda h: f"{h} ({groups[h]})" if h in groups else h,
        placeholder="vide : la liste par défaut", label_visibility="collapsed",
    )  # fmt: skip
    compared = expand_methods(heads) if heads else list(METHODS)
    kind = "" if heads else " (liste par défaut ; celles à jetons seulement si l'encodeur en a)"
    count = f"{len(compared)} tête{'s' if len(compared) > 1 else ''}"
    st.caption(f"{count}{kind}, sur : {', '.join(settings['encoders']) or 'aucun'} "
               "(encodeurs de la page Encodage).")  # fmt: skip
    picked = table[table["tête"].isin(compared)]
    st.dataframe(picked, hide_index=True)
    n_boot, needed = cfg["benchmark"]["n_boot"], holm_needs(len(compared) - 1)
    if len(compared) > 1 and n_boot < needed:
        st.warning(
            f"Comparer {len(compared)} têtes demande au moins {needed} tirages avec remise pour "
            f"qu'un écart puisse être dit significatif (correction de Holm) ; benchmark.n_boot "
            f"vaut {n_boot} : à augmenter dans detecteur.yaml ({10 * needed} conseillés), ou "
            "comparer moins de têtes."
        )
    st.caption(f"Groupes : {', '.join(f'{g} ({len(method_groups()[g])} têtes)' for g in groups)}.")

    values: dict[str, Any] = {"pipeline.heads": heads, **_threshold_choice(cfg)}
    trained = ", ".join(settings["score_heads"]) or "aucune"
    st.caption(f"Après la comparaison, l'étape entraîne les têtes qui scorent ({trained}, choisies "
               "à la page Scores).")  # fmt: skip
    ready = running or (_ready_to_compare(cfg) and _tokens_there(cfg, compared if heads else []))
    if _launch_button("Valider et lancer la comparaison", "lancer-tetes", running, not ready):
        _launch(cfg, values, "étape Têtes", ("tetes",), "comparaison des têtes")

    st.subheader("3. Résultats")
    if running:
        st.caption("À la fin du calcul.")
        return
    found = _read(cfg, lambda con: d.benchmarks(con, cfg))
    if not found:
        st.caption("Aucune comparaison faite pour l'instant.")
    for bench in found:
        _benchmark(bench)
    _thresholds(cfg, [b.stock for b in found])


def _ready_to_compare(cfg: dict[str, Any]) -> bool:
    """Y a-t-il au moins un encodeur encodé ? L'étape saute les autres sans échouer : sans cette
    question, elle finissait « terminée » sans rien comparer."""
    encoded, missing = _read(cfg, lambda con: d.encoded_encoders(con, cfg))
    if not encoded:
        st.warning("Rien d'encodé : passer d'abord par la page Encodage. Stocks cherchés sous "
                   f"{config_path(cfg, 'embeddings')}.")  # fmt: skip
    elif missing:
        st.warning(f"Pas encore encodé : {', '.join(missing)}. L'étape sautera ce qui manque ; "
                   "pour le comparer aussi, passer d'abord par la page Encodage.")  # fmt: skip
    return bool(encoded)


def _tokens_there(cfg: dict[str, Any], heads: list[str]) -> bool:
    """Reste-t-il une tête à comparer une fois retirées celles à jetons des encodeurs qui n'en
    donnent pas ? Dit ce que l'étape retirera."""
    asked, without = d.without_tokens(cfg, heads)
    if not without:
        return True
    names, tokens = ", ".join(without), ", ".join(asked)
    if len(asked) < len(heads):
        st.caption(f"Têtes à jetons ({tokens}) : non comparées avec {names}, qui ne donne pas de "
                   "jetons.")  # fmt: skip
        return True
    left = len(without) < len(pipeline.pipeline_settings(cfg)["encoders"])
    st.warning(
        f"Les têtes choisies ({tokens}) ont toutes besoin de jetons, et {names} n'en donne pas : "
        + ("rien ne sera comparé avec cet encodeur." if left else "il n'y aurait rien à comparer.")
        + " Ajouter une tête sans jetons, par exemple logistic."
    )
    return left


def _threshold_choice(cfg: dict[str, Any]) -> dict[str, float]:
    """Ce qui règle le seuil de décision, et le réglage à écrire : la précision demandée, ou rien
    si le seuil se choisit par enregistrement ou par extrait (`decision.unit`), où elle ne sert
    pas : la règle en vigueur est alors montrée, sans champ."""
    st.subheader("2. Seuil de décision")
    rule = d.unit_rule_text(cfg)
    if rule is not None:
        st.info(f"Le seuil de chaque encodeur est recalculé à l'entraînement {rule}. La précision "
                "minimale (decision.min_precision) ne sert pas avec cette règle. Pour changer de "
                "règle : section decision du detecteur.yaml.")  # fmt: skip
        return {}
    current = float(d.setting(cfg, "decision.min_precision") or 0.1)
    floor = st.number_input(
        "Précision minimale", min_value=min(0.01, current), max_value=max(0.99, current),
        value=current, step=0.05, format="%.2f", key=KEY + "min_precision",
        help="Part de vrais chants parmi les détections, au moins, **mesurée sur vos écoutes**. "
        "0,10 : le détecteur signale beaucoup et manque peu. 0,80 : moins de détections à "
        "réécouter, mais plus de chants manqués. Dans les deux cas, écouter les détections : "
        "aucune valeur ne permet de les prendre telles quelles. Sur le terrain, cette part baisse "
        "quand l'espèce est plus rare que dans vos écoutes : il y a moins de vrais chants à "
        "trouver, et autant d'occasions de se tromper. Exemple, calculé et non mesuré (règle de "
        "Bayes) : 0,80 dans des écoutes où 20 fenêtres sur 100 ont l'espèce devient environ 0,25 "
        "si elle n'est que dans 2 fenêtres sur 100.",
    )  # fmt: skip
    prevalence = d.setting(cfg, "decision.prevalence")
    st.caption(
        "Le seuil de chaque encodeur est recalculé à l'entraînement d'après cette précision. Part "
        "de fenêtres avec la cible sur le terrain (decision.prevalence) : "
        + (f"{prevalence}." if prevalence else "non donnée, celle du jeu annoté est prise.")
    )
    return {"decision.min_precision": round(float(floor), 4)}


def _benchmark(bench: d.Benchmark) -> None:
    """Tableau d'une comparaison (AP par enregistrement) et sa sélection honnête."""
    rows = bench.recordings
    about = f", cible {bench.target}" if bench.target else ""
    st.markdown(f"**{bench.stock}**{about} · comparaison du {bench.report.written:%d/%m/%Y %H:%M}")
    names = {"head": "tête", "ap": "AP", "ap_lo": "AP, borne basse", "ap_hi": "AP, borne haute",
             "n_pos": "positifs", "n_neg": "négatifs"}  # fmt: skip
    shown = rows[[c for c in names if c in rows]].rename(columns=names)
    formats = {c: st.column_config.NumberColumn(c, format="%.3f") for c in shown if "AP" in c}
    st.dataframe(shown, hide_index=True, column_config=formats)
    if message := pipeline.no_measure_text(bench.report.table, bench.stock, bench.target):
        st.warning(message)
    st.caption("AP (précision moyenne) par enregistrement, de la meilleure à la moins bonne ; "
               "bornes à 95 % par tirage avec remise, dont l'unité est dite dans le rapport. La "
               "première doit une part de sa place à la chance. Positifs : la cible y est "
               "entendue sans doute, dans la dernière version de chaque écoute.")  # fmt: skip
    if bench.report.selection:
        st.info(f"Sélection honnête : {bench.report.selection}")


def _thresholds(cfg: dict[str, Any], stocks: list[str]) -> None:
    lines = _read(cfg, lambda con: d.thresholds(con, stocks))
    if lines:
        with st.expander("Seuils de décision des têtes entraînées", icon=":material/tune:"):
            for head, texts in lines:
                bullets = (f"- {t.removeprefix('· ')}" for t in texts)  # une note a déjà son point
                st.markdown(f"**{head}**\n\n" + "\n".join(bullets))


# --- Scores --------------------------------------------------------------------------------------


def _scores(cfg: dict[str, Any], running: bool) -> None:
    from kit.heads.registre import deployable_methods

    settings = pipeline.pipeline_settings(cfg)
    found = _read(cfg, lambda con: d.benchmarks(con, cfg))
    st.subheader("1. La comparaison des têtes")
    if not found:
        st.caption("Aucune comparaison faite : passer d'abord par la page Têtes, ou choisir sans "
                   "elle.")  # fmt: skip
    for bench in found:
        _benchmark(bench)

    st.subheader("2. Ce qui score tout le corpus")
    best_encoders, best_heads = d.best_choice(found)
    encoders = settings["score_encoders"]
    if best_encoders and not d.is_chosen(cfg, "pipeline.score_encoders"):
        encoders = best_encoders
    heads, _ = pipeline.deployable_heads(settings["score_heads"])
    if best_heads and not d.is_chosen(cfg, "pipeline.score_heads"):
        heads = best_heads
    known = list(dict.fromkeys([*settings["encoders"], *settings["score_encoders"]]))
    chosen_encoders = st.multiselect("Encodeurs", known, default=encoders,
                                     placeholder="choisir un encodeur",
                                     key=KEY + "score_encoders")  # fmt: skip
    chosen_heads = st.multiselect("Têtes", deployable_methods(), default=heads,
                                  placeholder="choisir une tête",
                                  key=KEY + "score_heads")  # fmt: skip
    if best_heads:
        st.caption(f"Meilleure de la comparaison parmi celles qui peuvent scorer : "
                   f"{', '.join(best_heads)} sur {', '.join(best_encoders)}.")  # fmt: skip
    if chosen_heads:
        table = d.head_rows(cfg)
        st.dataframe(table[table["tête"].isin(chosen_heads)], hide_index=True)
    st.caption("L'étape encode d'abord ce qui manque du corpus, et entraîne les têtes qui ne le "
               "sont pas encore.")  # fmt: skip
    _plans(cfg, chosen_encoders, False, running, "scores")
    ready = bool(chosen_encoders and chosen_heads)
    if not ready:
        st.warning("Choisir au moins un encodeur et une tête.")
    if _launch_button("Valider et lancer les scores", "lancer-scores", running, not ready):
        values = {"pipeline.score_encoders": chosen_encoders, "pipeline.score_heads": chosen_heads}
        _launch(cfg, values, "étape Scores", ("scores",), "scores du corpus")

    st.subheader("3. Résultats")
    if running:
        st.caption("À la fin du calcul.")
        return
    points, curves = d.score_files(cfg, "points_", ".csv"), d.score_files(cfg, "activite_", ".png")
    if not points:
        st.caption("Aucun score pour l'instant.")
        return
    path = st.selectbox("Points classés", points, format_func=lambda p: p.stem.removeprefix(
        "points_"), key=KEY + "points")  # fmt: skip
    table = pd.read_csv(path)
    order, texts = d.point_columns(table)
    st.dataframe(
        table, hide_index=True, column_order=order,
        column_config={c: st.column_config.Column(text, help=tip or None)
                       for c, (text, tip) in texts.items()},
    )  # fmt: skip
    st.caption(f"Fichier : {path}")
    if curves:
        curve = st.selectbox("Courbes d'activité", curves, format_func=lambda p: p.stem
                             .removeprefix("activite_"), key=KEY + "activite")  # fmt: skip
        st.image(str(curve))
        st.caption(f"Résumé : {curve.with_suffix('.md')}")


# --- Visualiser ----------------------------------------------------------------------------------


def _visualiser(cfg: dict[str, Any], running: bool) -> None:
    """Le tableau de bord des encodeurs et des têtes (`kit/tableau/`, n° 230), tel quel ;
    l'habillage est déjà posé par l'application."""
    from kit.tableau.page import render

    render(cfg, habiller=False)


BODIES: dict[str, Callable[[dict[str, Any], bool], None]] = {
    "donnees": _donnees,
    "annoter": _annoter,
    "encodage": _encodage,
    "tetes": _tetes,
    "scores": _scores,
    "visualiser": _visualiser,
}
