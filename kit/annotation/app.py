"""Poste d'annotation Streamlit (§5, M2, DECISIONS n° 100) : outil de travail, pas le livrable.

    uv sync --group app
    uv run kit <détecteur> annotate   (enregistrements cherchés sur les disques branchés)

Le poste sert à n'importe quel projet d'écoute : l'en-tête (titre, espèces, chant de chacune et
sa bande ; « ➕ Ajouter un taxon » pour en reconnaître plusieurs, chacun devient une
étiquette) se règle dans la fenêtre « Nouveau projet… » ou « Modifier ce projet… » du menu
« Projet » ; les étiquettes et les qualités dans le visualiseur, dont la boîte à outils (🧰)
choisit les boutons affichés ; tout se garde dans le dossier d'annotations du détecteur
(`detecteurs/<Nom>/annotations/`, ouvert par `kit <Nom> annotate`).

- **File d'écoute** (panneau de gauche) : une file déjà écrite, ou une nouvelle file tirée sur
  place par n'importe quelle méthode de l'outil de sélection (`kit/annotation/selection.py` :
  60-20-20 à proportions réglables, similarité, couverture, groupes, audit, hasard, negative
  mining, phénologie, suspects, trous dans un chant), ou la **carte des embeddings** (YAPAT
  fait maison) : on entoure une zone de points, on l'écoute.
- **Navigation** : sous la file, la liste de ses extraits (numérotés dans la file entière,
  ✓ et label pour ceux déjà écoutés) ; on peut revenir sur n'importe lequel et le
  réécouter, une nouvelle réponse s'ajoute à l'ancienne (correction, jamais écrasée).
  Menu « 🔎 Filtres » (les trois filtres de la file, cumulés ; son bouton dit ceux qui jouent) :
  « Pas encore écoutés par » (aucune des personnes choisies : Moi, Quelqu'un d'autre, Tout le
  monde, des annotateurs), « Déjà écoutés par » (chacune d'elles), « Ce qui y a été entendu » :
  ◀ ▶ et la validation vont au précédent ou au prochain extrait qui répond, quoi qu'on masque ;
  plus rien : ◀ ▶ sont grisés. Aucun filtre : on va au voisin. « Déjà par X » et « pas encore
  par Y » se cumulent, comme « déjà par X » et « déjà par Y ». Quitter un extrait
  sans valider ce qu'on y a tracé ou écrit, ou valider des intervalles différents de ceux d'un
  collègue (ou remplacer son propre envoi masqué), demande d'abord « Êtes-vous sûr ? » (oui,
  non, ou oui et ne plus afficher, retenu dans ~/.kit/poste.json).
- **Annotateurs** : on se choisit dans le menu « Annotateur » (liste du détecteur,
  `annotateurs.txt` de son dossier d'annotations, où « Ajouter quelqu'un… » inscrit un nouveau
  venu). En
  rouvrant un extrait, on part d'une page blanche : ses propres envois passés et ceux de chaque
  autre annotateur sont dessinés en lecture seule (pointillés), rien n'est repris dans ce qu'on
  trace ; un nouvel envoi remplace le précédent (« Êtes-vous sûr ? » le rappelle) ; un envoi
  sans intervalle
  est dit en toutes lettres sous le spectrogramme. Un envoi fait sur un extrait plus long qui
  contient celui-ci compte aussi (enregistrement entier annoté avant un découpage).
  « Masquer les annotations de » cache ceux de certains (ou de tout le monde) : leurs envois
  restent listés sous le spectrogramme, marqués « annotations masquées », sans rien dire de leur
  contenu ; « Masquer les commentaires de » est à part. Sous le spectrogramme, un clic sur le
  nom et la date d'un envoi le rend silencieux (plus dessiné), un autre le réaffiche.
  Pour une réécoute, la section `poste` de la configuration règle ces menus à l'ouverture
  (`start_state`) : annotateurs masqués, filtre « Pas encore écoutés par » vide.
- **Écoute** : l'enregistrement entier sur un spectrogramme zoomable (`viewer.py` : molette,
  glisser, barre de lecture qui suit l'un ou l'autre micro), volume et bande d'écoute
  réglable ; filtre dynamique et contraste réglés micro par micro ; rien de cela ne touche
  l'audio d'origine.
- **Étiquettes et qualités** : celles du projet (`etiquettes.json` de son dossier,
  `etiquettes.py`) ; celles affichées sur le poste sont celles cochées dans la boîte à outils.
  Le crayon « ✎ » les modifie : la croix d'une étiquette la masque (la décoche), l'encadré
  affiche celles du projet pas encore affichées, celles déjà connues (retirées, ou vues dans
  les annotations) ou en crée une ; un clic sur une étiquette la renomme ou la recolore, sous
  le même code (les fenêtres posées suivent). « + » et « − » ajoutent ou retirent une qualité.
- **Fenêtres** : on annote en traçant des fenêtres sur le spectrogramme, bornées en temps et,
  au besoin, en fréquence ; chacune a son étiquette, sa qualité (barre au-dessus du
  spectrogramme) et son commentaire. C'est la seule façon d'annoter.
- **Validation** : commentaire global sur l'extrait (zone de texte sous le spectrogramme, dans
  l'encadré du visualiseur), puis « Valider » (le bouton à droite du spectrogramme, seul moyen
  d'envoyer : aucun raccourci clavier) : la réponse est ajoutée (jamais écrasée), copiée dans le
  dossier des annotations validées, et l'extrait suivant s'affiche.
- **Groupes** : une file tirée par groupes montre, groupe par groupe, ce qui a été entendu ; un
  groupe homogène est proposé dans un encadré, et ses fenêtres pas encore écoutées ne
  s'étiquettent en bloc (source « bulk ») que d'un clic sur son bouton.
- **Habillage** : celui du tableau de bord (`style.py`, bandeau dans `bandeau.py`), clair ou
  sombre selon le système ; les thèmes de Streamlit sont passés par `kit … annotate`, la
  feuille de style est injectée ici. Le mode d'emploi est en tête du panneau de gauche et
  s'ouvre en haut de la page.

Toute la logique est dans `workbench.py` et `selection.py` ; ce fichier ne fait qu'afficher.
"""

from __future__ import annotations

import argparse
import itertools
import math
import os
import re
import shutil
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from functools import partial
from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components

from kit.annotation import projets
from kit.annotation.bandeau import (
    MAX_REFERENCES,
    add_reference,
    bandeau,
    header_taxa,
    read_header,
    read_references,
    remove_reference,
    reset_header,
    save_header,
    start_header,
)
from kit.annotation.etiquettes import (
    add_label,
    add_quality,
    add_species,
    is_custom,
    known_labels,
    name_of_code,
    read_set,
    remove_quality,
    rename_label,
    species_positives,
    suggestions,
)
from kit.annotation.habillage import confirm_off, confirm_on, read_prefs, write_prefs
from kit.annotation.selection import NEEDS_ENCODER
from kit.annotation.style import BRAND, CHART_COLORS, LABEL_COLORS, UNHEARD_COLOR, css
from kit.annotation.viewer import HELP, asset, asset_src, viewer, viewer_args
from kit.annotation.workbench import (
    ANSWERS,
    add_annotator,
    audio_duration,
    color_floor_hz,
    content_filter_names,
    default_label_of,
    default_track,
    discard_notice,
    extract_comments,
    extract_history,
    extract_intervals,
    label_bands,
    listened_extent,
    listening_band,
    load_candidates,
    local_time,
    local_times,
    max_extract_s,
    mic_names,
    next_position,
    progress,
    project_targets,
    queue_mask,
    queue_track,
    read_annotators,
    recording_audio,
    recording_offsets,
    require_database,
    save_span,
    track_wavs,
    undated_note,
    view_top_hz,
    visible_annotators,
    with_peak_frequencies,
)
from kit.core import detecteurs
from kit.core.config import (
    DEFAULT_CONFIG,
    MACHINE_CONFIG,
    config_path,
    default_user_config,
    load_config,
)
from kit.core.db import connect
from kit.core.heures import dataset_offsets
from kit.core.locate import locate, remember_root, remembered_roots, same_audio, variants
from kit.inputs.labels import TARGET_CODES, TARGETS
from kit.service import annotation_tables, answers_json, write_answers

NAMES = dict(ANSWERS) | {"edge": "bord d'une fenêtre (écarté)"}


def name_labels(names: dict, known: dict, used) -> dict:
    """Complète `names` ({code : nom affiché}) : les étiquettes inscrites (`known`, de
    `known_labels`) sous leur nom, puis chaque étiquette rangée dans la base (`used`) qui n'en a
    pas encore ; une reçue jamais inscrite sous « Sosie », pas « custom_sosie » (F55)."""
    names.update({c: v["name"] for c, v in known.items()})
    for code in used:
        names.setdefault(code, name_of_code(code) if is_custom(code) else code)
    return names


EXISTING, MAP = "existing", "map"
MODES = {
    EXISTING: "File d'écoute déjà prête",
    "active": "File 60-20-20 (incertains, meilleurs, hasard)",
    "positive_mining": "Positive mining (proches des positifs connus)",
    "coverage": "Couverture (YAPAT maison, automatique)",
    MAP: "Carte des embeddings (YAPAT maison, à la main)",
    "cluster": "Groupes, puis étiquetage en bloc",
    "audit": "Audit aléatoire (enregistrements entiers)",
    "random": "Extraits au hasard",
    "negative_mining": "Negative mining",
    "phenology": "Échantillonnage phénologique",
    "suspects": "Détections isolées (« suspect »)",
    "gaps": "Trous dans un chant (faux négatifs suspects)",
}
ENCODER_MODES = (*NEEDS_ENCODER, MAP)  # la carte lit aussi un stock d'embeddings
# Modes qui lisent les scores d'une tête (une par cible du détecteur).
HEAD_MODES = ("active", "negative_mining", "suspects", "gaps")
# Files sans tête qui lisent pourtant une cible : {mode : aide de la liste des cibles}.
TARGET_MODES = {
    "positive_mining": "Les positifs annotés de cette cible servent de requêtes.",
    "phenology": "Strates de cette cible : heures de pic et mois de son bloc `ecologie` "
    "(cibles.yaml), sinon ceux du détecteur.",
}


def _config_file() -> Path | None:
    """`--config` après `--` sur la ligne de commande streamlit, sinon $KIT_CONFIG, sinon le
    `local.yaml` du détecteur s'il existe. Pas indispensable pour écouter : les enregistrements sont
    aussi cherchés sur les disques branchés (`kit.core.locate`)."""
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", type=Path, default=None)
    args, _ = parser.parse_known_args(sys.argv[1:])
    env = os.environ.get("KIT_CONFIG")
    return args.config or (Path(env) if env else None) or default_user_config()


def _setup(config: Path | None):
    """Config et connexion, rouvertes à chaque rafraîchissement : Streamlit change de fil
    d'exécution entre deux clics, et une connexion SQLite ne se partage pas entre fils. La
    config n'est relue que si une de ses couches a changé (l'analyser coûtait 0,3 s par clic) :
    default.yaml, detecteur.yaml du détecteur, machine.yaml et le fichier local, y compris
    celles qui n'existent pas encore (date 0 : leur création se voit)."""
    files = (
        DEFAULT_CONFIG,
        detecteurs.config_file(),
        MACHINE_CONFIG,
        *([Path(config)] if config else []),
    )
    stamps = tuple(p.stat().st_mtime_ns if p.is_file() else 0 for p in files)
    cfg = _cached_config(str(config) if config else None, stamps)
    # Un détecteur sans base (inventaire pas encore fait) : FileNotFoundError, dite par `main`,
    # plutôt qu'une base vide créée par `connect`. Blanci : inchangé.
    return cfg, connect(require_database(cfg))


@st.cache_data(show_spinner=False)
def _cached_config(config: str | None, stamps: tuple) -> dict:
    """`load_config`, gardé tant que les fichiers ne changent pas (`stamps` : leurs dates de
    modification, dans la clé du cache ; copie à chaque appel)."""
    return load_config(Path(config) if config else None)


def _queues(cfg) -> list[Path]:
    """Files de candidats : un dossier par file (`<paths.queues>/<nom>/candidats.csv`)."""
    from kit.annotation.selection import queue_dir

    found = queue_dir(cfg).glob("*/candidats.csv")
    return sorted(found, key=lambda p: p.stat().st_mtime, reverse=True)


def _queue_name(path: Path) -> str:
    return path.parent.name


def _encoders(con) -> list[str]:
    return [
        r[0]
        for r in con.execute("SELECT model_id FROM models WHERE kind = 'encoder' ORDER BY model_id")
    ]


def _open_queue(path: Path) -> None:
    """Bascule sur une file qui vient d'être écrite, au prochain affichage : un widget déjà
    affiché ne peut plus changer de valeur pendant cette exécution."""
    st.session_state["pending_queue"] = str(path)
    st.rerun()


def _apply_pending_queue() -> None:
    """Début d'exécution, avant tout widget : la file demandée devient la file ouverte."""
    pending = st.session_state.pop("pending_queue", None)
    note = st.session_state.pop("queue_note", None)  # ce que le tirage a écarté (B12)
    if note:
        st.info(note)
    if pending:
        st.session_state["mode"] = EXISTING
        st.session_state["queue_path"] = st.session_state["queue_pick"] = pending


# --- Panneau de gauche : sélection -------------------------------------------------------------


def _project_encoders(con, project: str) -> list[str]:
    """Encodeurs du projet déjà encodés dans la base : ceux qu'il a choisis
    (`projets.read_encoders`), tous ceux encodés s'il n'a rien dit ; aucun pour un projet
    d'annotation seule."""
    chosen = projets.read_encoders(project)
    found = _encoders(con)
    return found if chosen is None else [e for e in found if e in chosen]


def _encoder_windows(con, encoders: list[str]) -> list[tuple[str, float]]:
    """(libellé, durée) des fenêtres des encodeurs, une par durée, la plus courte d'abord :
    (« birdnet, birdnet_v3 », 3.0) ; tirées des paramètres rangés à l'encodage."""
    import json

    by: dict[float, list[str]] = {}
    for model_id, params in con.execute(
        "SELECT model_id, params_json FROM models WHERE kind = 'encoder' ORDER BY model_id"
    ):
        if model_id not in encoders:
            continue
        try:
            window = float(json.loads(params or "{}").get("window_s"))
        except (TypeError, ValueError):
            continue
        if window > 0:
            by.setdefault(round(window, 2), []).append(model_id)
    return [(", ".join(ids), w) for w, ids in sorted(by.items())]


def _selection_panel(cfg, con, project: str) -> tuple[str, Path | None, str | None]:
    """(mode, file choisie ou None, encodeur ou None). Les modes qui lisent des embeddings ne
    sont proposés qu'à un projet qui a des encodeurs (« Modifier le projet ») : un projet
    d'annotation seule tire ses files sans apprentissage automatique."""
    from kit.annotation.selection import select_candidates, test_points_note, write_queue

    st.header("File d'écoute")
    encoders = _project_encoders(con, project)
    pure = projets.read_encoders(project) == []
    modes = [m for m in MODES if not (pure and m in ENCODER_MODES)]
    if st.session_state.get("mode") not in modes:
        st.session_state.pop("mode", None)
    mode = st.selectbox(
        "Mode de sélection",
        modes,
        format_func=MODES.get,
        key="mode",
        help="Projet d'annotation seule : les files qui demandent un encodeur (similarité, "
        "60-20-20, carte…) apparaissent quand le projet en a un (« Modifier le projet »)."
        if pure
        else None,
    )
    encoder = None
    if mode in ENCODER_MODES and not encoders:
        st.info("Aucun encodeur du projet encodé : `kit <détecteur> embed` d'abord.")
        return mode, None, None
    if (mode in ENCODER_MODES or mode == "gaps") and encoders:
        encoder = st.selectbox("Encodeur", encoders, key="encoder")
    if mode == EXISTING:
        queues = _queues(cfg)
        if not queues:
            st.warning("Aucune file d'écoute. En tirer une avec un autre mode.")
            return mode, None, encoder
        # Menu à clé, et file retenue à part (`queue_path`) : sans clé, le menu revenait à la
        # première file (la plus récente, « doutes ») dès qu'un autre menu relançait la page
        # (changer de projet), et Streamlit oublie la valeur d'un menu qui n'est pas affiché.
        paths = [str(q) for q in queues]
        if st.session_state.get("queue_pick") not in paths:
            wanted = st.session_state.get("queue_path")
            st.session_state["queue_pick"] = wanted if wanted in paths else paths[0]
        chosen = Path(
            st.selectbox(
                "File d'écoute",
                paths,
                key="queue_pick",
                format_func=lambda p: _queue_name(Path(p)),
            )
        )
        st.session_state["queue_path"] = str(chosen)
        return mode, chosen, encoder
    if mode == MAP:
        return mode, None, encoder

    options: dict = {}
    options["n"] = st.number_input(
        "Extraits (par groupe pour les groupes)",
        1,
        2000,
        10 if mode == "cluster" else 40,
        key=f"n::{mode}",
    )
    if mode == "active":
        st.caption("Proportions de la file (normalisées à 100 %)")
        mix = [
            st.slider("incertains", 0, 100, 60, 5),
            st.slider("meilleurs scores", 0, 100, 20, 5),
            st.slider("hasard stratifié", 0, 100, 20, 5),
        ]
        total = sum(mix) or 1
        options["mix"] = [m / total for m in mix]
    if mode == "negative_mining":
        options["mode"] = st.radio(
            "Négatifs durs",
            ["unlikely", "false_friends"],
            horizontal=True,
            format_func={
                "unlikely": "scores hauts là où elle est improbable",
                "false_friends": "proches des faux amis annotés",
            }.get,
        )
    if mode == "gaps":
        choices = ["scores", "labels"] if encoder else ["labels"]
        options["mode"] = st.radio(
            "Trous",
            choices,
            horizontal=True,
            format_func={
                "scores": "dans les scores du modèle",
                "labels": "négatifs annotés entre deux positifs",
            }.get,
        )
    if mode in ("positive_mining", "coverage", "cluster", "audit", "random", "phenology"):
        site = st.text_input("Site (vide : tous)", key=f"site::{mode}").strip()
        if site:
            options["site"], options["sites"] = site, [site]
    if mode == "phenology":
        options["whole"] = st.checkbox("Enregistrements entiers")
    # Files qui lisent les scores d'une tête : celle d'une cible du détecteur (une tête par
    # cible) ; s'il y en a plusieurs, on dit laquelle. Positive mining : les positifs de la cible
    # choisie servent de requêtes (F26). Phénologie : strates de la cible (bloc `ecologie` de
    # cibles.yaml, S44).
    if (mode in HEAD_MODES or mode in TARGET_MODES) and len(TARGETS) > 1:
        options["target"] = st.selectbox(
            "Cible du détecteur",
            [t["code"] for t in TARGETS],
            format_func={t["code"]: t["nom_court"] for t in TARGETS}.get,
            key=f"target::{mode}",
            help=TARGET_MODES.get(
                mode, "La file se tire sur les scores de la tête de cette cible."
            ),
        )
    if st.button("Générer la file", type="primary", use_container_width=True):
        try:
            queue = select_candidates(con, cfg, mode, encoder, **options)
        except (ValueError, NotImplementedError, TypeError) as exc:
            st.error(str(exc))
            return mode, None, encoder
        # Tirage aléatoire aux heures de pic : les enregistrements sans heure qu'il écarte (B12).
        note = undated_note(con, cfg, options.get("sites")) if mode == "random" else ""
        if skipped := queue.attrs.get("heard_skipped"):  # F52 : écoutés retirés avant le tirage
            what = "enregistrements tout écoutés" if mode == "random" else "fenêtres déjà écoutées"
            note = "; ".join(filter(None, [note, f"{skipped} {what} écartés du tirage"]))
        note = "; ".join(filter(None, [note, test_points_note(queue)]))
        if queue.empty:
            st.warning("Aucun extrait." + (f" {note}." if note else ""))
            return mode, None, encoder
        if note:
            st.session_state["queue_note"] = note
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        about = {"mode": MODES[mode], "encodeur": encoder} | options
        about["annotateur"] = st.session_state.get("annotator")
        _open_queue(write_queue(cfg, queue, f"{mode}_{stamp}", about))
    return mode, None, encoder


# --- Carte des embeddings -----------------------------------------------------------------------


@st.cache_data(show_spinner="Projection des embeddings…")
def _map_points(config: str | None, encoder: str, n: int, method: str):
    from kit.annotation.selection import embedding_map

    cfg, con = _setup(Path(config) if config else None)
    return embedding_map(con, cfg, encoder, n=n, method=method)


def _map_page(cfg, con, encoder: str | None, config: Path | None) -> None:
    import altair as alt

    from kit.annotation.selection import map_selection, test_points_note, write_queue

    st.subheader("Carte des embeddings")
    if encoder is None:
        st.info("Choisir un encodeur dans le panneau de gauche.")
        return
    cols = st.columns(2)
    n = cols[0].number_input("Points sur la carte", 200, 50000, 5000, 500)
    method = cols[1].selectbox("Projection", ["auto", "umap", "tsne", "pca"])
    try:
        points = _map_points(str(config) if config else None, encoder, int(n), method)
    except (ValueError, ImportError) as exc:
        st.error(str(exc))
        return
    st.caption("Entourer une zone (cliquer-glisser), puis l'écouter. Couleur : label entendu.")
    if note := test_points_note(points):
        st.caption(f"{note}.")
    heard = sorted(set(points["label"]) - {"non écouté"})
    domain = heard + ["non écouté"] * bool((points["label"] == "non écouté").any())
    spare = itertools.cycle(CHART_COLORS)
    palette = [LABEL_COLORS[x] if x in LABEL_COLORS else next(spare) for x in heard]
    chart = (
        alt.Chart(points)
        .mark_circle(size=16, opacity=0.7)
        .encode(
            x=alt.X("x", axis=None),
            y=alt.Y("y", axis=None),
            color=alt.Color(
                "label",
                legend=alt.Legend(title="label"),
                scale=alt.Scale(domain=domain, range=palette + [UNHEARD_COLOR]),
            ),
            tooltip=["site", "recording_id", "offset_s", "label"],
        )
        .add_params(alt.selection_interval(name="zone"))
    )
    event = st.altair_chart(chart, on_select="rerun", key="carte", use_container_width=True)
    zone = (getattr(event, "selection", None) or {}).get("zone") or {}
    if "x" in zone and "y" in zone:
        (x0, x1), (y0, y1) = sorted(zone["x"]), sorted(zone["y"])
        chosen = points[points["x"].between(x0, x1) & points["y"].between(y0, y1)]
    else:
        chosen = points.iloc[:0]
    unheard = chosen[chosen["label"] == "non écouté"]
    st.write(f"{len(chosen)} points dans la zone, dont {len(unheard)} jamais écoutés.")
    if len(unheard) and st.button(f"Écouter la zone ({len(unheard)} extraits)", type="primary"):
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        about = {
            "mode": MODES[MAP],
            "encodeur": encoder,
            "projection": method,
            "zone": f"x {x0:.2f}…{x1:.2f}, y {y0:.2f}…{y1:.2f}",
        }
        _open_queue(write_queue(cfg, map_selection(con, unheard), f"carte_{stamp}", about))


# --- Groupes : étiquetage en bloc ----------------------------------------------------------------


def _cluster_panel(cfg, con, queue) -> None:
    """Groupes de la file : un encadré propose chaque groupe homogène qui a encore des
    fenêtres sans label ; l'étiquetage en bloc ne part que d'un clic sur son bouton."""
    from kit.annotation.selection import cluster_proposals, cluster_status, label_cluster

    encoder = str(queue["encoder_id"].dropna().iloc[0])
    min_checked = int(cfg.get("selection", {}).get("cluster_min_checked", 10))
    for row in cluster_proposals(con, cfg, encoder, min_checked).itertuples():
        name = NAMES.get(row.label, row.label)
        st.info(
            f"Groupe {row.cluster} : {row.n_listened} écoutes, toutes « {name} ». "
            f"Étiqueter en bloc ses {row.n_todo} fenêtres de 3 s pas encore écoutées ?"
        )
        if st.button(
            f"Étiqueter le groupe {row.cluster} « {name} »", key=f"bulk::{encoder}::{row.cluster}"
        ):
            try:
                written = label_cluster(
                    con,
                    cfg,
                    encoder,
                    int(row.cluster),
                    annotator=st.session_state.get("annotator") or None,
                    min_checked=min_checked,
                )
            except ValueError as error:  # S37 : une cible pas cherchée dans ces écoutes
                st.error(str(error))
                continue
            st.success(f"{written} fenêtres étiquetées en bloc (source « bulk »).")
    with st.expander("Groupes : écoutes et étiquetage en bloc", expanded=False):
        st.dataframe(
            cluster_status(con, cfg, encoder, min_checked),
            hide_index=True,
            use_container_width=True,
        )
        st.caption(
            f"Un groupe est proposé à l'étiquetage en bloc après {min_checked} écoutes d'un même "
            "label ; rien ne s'étiquette sans un clic sur son bouton."
            + (
                " Un groupe dont une écoute ne cherchait pas toutes les cibles n'est pas proposé : "
                "le réécouter pour toutes."
                if len(TARGET_CODES) > 1
                else ""
            )
        )


# --- Écoute et réponse ---------------------------------------------------------------------------


# Fenêtres ouvertes : gardées dans l'état de session tant qu'un de leurs boutons ou la croix ne
# les ferme pas, et rouvertes à chaque exécution (sinon une exécution de toute la page, par un
# autre widget, les fermerait sans réponse).
def _closer(state_key: str):
    return lambda: st.session_state.pop(state_key, None)


# « Moi » dans les filtres « … écoutés par » : l'annotateur choisi. « Tout le monde » n'est pas une
# option des menus : c'est leur « Select all » de Streamlit, renommé dans la page
# (`READONLY_MENUS`) ; tous les noms choisis valent tout le monde (`_everyone`).
ME = "Moi"
# « Quelqu'un d'autre » : tout annotateur qui n'est pas soi (ceux de la base, de la liste, et
# les lignes sans annotateur).
OTHERS = "Quelqu'un d'autre"


def _everyone(picked: list[str], names: list[str]) -> bool:
    """Tous les annotateurs de la liste choisis : vaut « tout le monde » (y compris ceux qui ne
    sont pas dans la liste, et les lignes sans annotateur)."""
    picked_keys = {p.strip().casefold() for p in picked}
    return bool(names) and {n.strip().casefold() for n in names} <= picked_keys


def _stored_names(con, names: list[str]) -> list[str]:
    """`names` tels qu'écrits dans la base (à la casse près), plus `names` eux-mêmes."""
    wanted = {n.casefold() for n in names}
    stored = con.execute(
        "SELECT DISTINCT annotator FROM labels UNION SELECT DISTINCT annotator FROM spans"
    )
    return list(dict.fromkeys([*(a for (a,) in stored if a and a.casefold() in wanted), *names]))


def _who_one(con, me: str, pick: str, names: list[str]) -> list[str | None]:
    """Annotateurs que désigne un choix des menus, tels qu'écrits dans la base : « Moi »
    (l'annotateur choisi ; personne tant qu'il ne l'est pas), « Quelqu'un d'autre » (tous ceux
    qui ne sont pas soi, None compris : lignes sans annotateur), ou un nom."""
    if pick == OTHERS:
        me_key = me.strip().casefold()
        stored = con.execute(
            "SELECT DISTINCT annotator FROM spans UNION SELECT DISTINCT annotator FROM labels"
        )
        found = [
            a
            for a in dict.fromkeys([*(a for (a,) in stored), *names])
            if a is None or a.strip().casefold() != me_key
        ]
        named = [a for a in found if a is not None]
        return [*(_stored_names(con, named) if named else []), *([None] if None in found else [])]
    name = me if pick == ME else pick
    return _stored_names(con, [name]) if name else []


def _unheard_by(con, me: str, picked: list[str], names: list[str]) -> list | None | bool:
    """« Pas encore écoutés par » : les annotateurs dont une écoute fait sauter l'extrait
    (aucun d'eux ne doit l'avoir écouté) ; False : pas de filtre ; None : tout le monde, lignes
    sans annotateur comprises. Ne dépend pas de ce qui est masqué."""
    if not picked:
        return False
    named = [me if p == ME else p for p in picked if p != OTHERS and (p != ME or me)]
    if _everyone(named, names) or (OTHERS in picked and ME in picked and me):
        return None
    return list(dict.fromkeys(a for p in picked for a in _who_one(con, me, p, names)))


def _heard_by_each(con, me: str, picked: list[str], names: list[str]) -> list[list] | bool:
    """« Déjà écoutés par » : un groupe d'annotateurs par choix, et chaque groupe doit avoir
    écouté l'extrait (« Moi » et « Benoît » : les deux ; « Quelqu'un d'autre » : au moins un
    autre que soi) ; False : pas de filtre. « Moi » sans annotateur choisi ne garde rien."""
    if not picked:
        return False
    return [_who_one(con, me, p, names) for p in picked]


def _nav_filters(unheard, heard_each, content: str, shown, positives=None) -> tuple:
    """(sauter, groupes qui doivent avoir écouté, contenu, réponses lues par le filtre de
    contenu, étiquettes positives) pour `queue_mask`. Le contenu se lit dans les réponses des
    personnes de « Déjà écoutés par » quand il y en a, sinon dans celles de tous ceux qui ne
    sont pas masqués ; un positif est une des espèces du projet (`positives`)."""
    if heard_each is False:
        return unheard, False, content, shown, positives
    who = list(dict.fromkeys(a for group in heard_each for a in group))
    return unheard, heard_each, content, who, positives


# Libellés du bouton des filtres, à trous ({noms}, {filtres}) : jamais assemblés en morceaux.
FILTER_TEXTS = {
    "button": "🔎 Filtres : {filtres}",
    "none": "🔎 Filtres : aucun",
    "skip": "pas encore écoutés par {noms}",
    "keep": "déjà écoutés par {noms}",
}


def _filters_label(content_names: dict[str, str]) -> str:
    """Bouton du menu des filtres de la navigation : ceux qui jouent, d'après l'état de session
    (lu avant d'afficher les menus, qui sont dedans). `content_names` : libellés du filtre de
    contenu avec les espèces du projet (`content_filter_names`)."""
    skip = st.session_state.get("skip_pick", [ME])
    keep = st.session_state.get("keep_pick", [])
    content = st.session_state.get("content_pick", "any")
    parts = []
    if skip:
        parts.append(FILTER_TEXTS["skip"].format(noms=", ".join(skip)))
    if keep:
        parts.append(FILTER_TEXTS["keep"].format(noms=", ".join(keep)))
    if content != "any":
        parts.append(content_names.get(content, content).lower())
    if not parts:
        return FILTER_TEXTS["none"]
    return FILTER_TEXTS["button"].format(filtres=" · ".join(parts))


def _to_skip(con, queue, nav: tuple):
    """Extraits que ◀ ▶ et la validation sautent, d'après les filtres de la navigation
    (`_nav_filters` : sauter, groupes qui doivent avoir écouté, contenu). (on filtre, série de
    la file : « x » pour ceux à sauter, None pour les autres, `next_position`)."""
    import numpy as np
    import pandas as pd

    skip, keep_each, content, content_who, positives = nav
    filtering = skip is not False or keep_each is not False or content != "any"
    if not filtering:
        return False, pd.Series([None] * len(queue), index=queue.index, dtype=object)
    mask = queue_mask(
        con,
        queue,
        skip,
        False,
        content,
        content_who,
        keep_each=keep_each or None,
        positives=positives,
    )
    return True, pd.Series(np.where(mask.to_numpy(), None, "x"), index=queue.index, dtype=object)


def _advance(con, queue, pos, nav_args, key, end) -> None:
    """Après une réponse : extrait suivant (qui reste à écouter selon les filtres de la
    navigation), ou fin de file si plus rien n'y répond."""
    filtering, nav = _to_skip(con, queue, nav_args)
    st.session_state[key] = next_position(nav, pos, filtering)
    st.session_state[end] = filtering and bool(nav.notna().all())


def _pick(key: str, widget: str, end: str) -> None:
    """Candidat choisi dans la liste : on le rouvre, même dans une file terminée."""
    if st.session_state[widget] is not None:
        st.session_state[key] = st.session_state[widget]
        st.session_state[end] = False


# Rôle d'un extrait dans une file qui en groupe plusieurs (colonne facultative `role`, écrite par
# `scripts/son_etouffe/files_milieu_bordure.py`) : le candidat, ou son voisin (sain, retenu,
# douteux). Premier préfixe qui convient : (début du rôle, signe, couleur Streamlit).
ROLE_MARKS = (("candidat", "●", "red"), ("voisin sain", "○", "green"), ("voisin", "◐", "orange"))


def role_mark(role) -> tuple[str, str] | None:
    """(signe, couleur) du rôle d'un extrait, None s'il n'en a pas (colonne absente ou vide)."""
    if not isinstance(role, str) or not role:
        return None
    return next(
        ((sign, color) for start, sign, color in ROLE_MARKS if role.startswith(start)),
        ("·", "gray"),
    )


def _candidate_strip(queue, done, chosen, key, end, offset_h) -> None:
    """Liste déroulante des extraits de la file ouverte, sous la liste des files : numéro dans
    la file entière, signe du rôle (● candidat, ○ voisin sain, ◐ voisin retenu ou douteux, si la
    file en a), site, micro, heure, et ✓ label s'il a déjà été écouté. File terminée (`end`) :
    aucun extrait n'est sélectionné, n'importe lequel se rouvre."""
    roles = queue["role"] if "role" in queue else [None] * len(queue)
    signs = [(role_mark(r) or ("", ""))[0] for r in roles]
    rows = [
        f"{i + 1}. {sign + ' ' if sign else ''}{site} · {mic} · {start} · {offset:.0f} s"
        + (f" · ✓ {NAMES.get(heard, heard)}" if heard else "")
        for i, (sign, site, mic, start, offset, heard) in enumerate(
            zip(
                signs,
                queue["site"],
                queue["mic_id"],
                local_times(queue["start_utc"], offset_h),
                queue["offset_s"],
                done,
                strict=True,
            )
        )
    ]
    widget = f"strip::{chosen}"
    st.session_state[widget] = None if st.session_state.get(end) else st.session_state[key]
    st.selectbox(
        f"Extraits de la file ({int(done.notna().sum())} / {len(queue)} écoutés)",
        range(len(queue)),
        format_func=rows.__getitem__,
        key=widget,
        on_change=_pick,
        args=(key, widget, end),
        placeholder="Choisir un extrait à réécouter",
    )


@st.cache_resource
def _prefetcher() -> tuple[ThreadPoolExecutor, dict]:
    """Un fil de lecture en arrière-plan et les lectures lancées, par (fichier, début, durée)."""
    return ThreadPoolExecutor(max_workers=1, thread_name_prefix="prefetch"), {}


def _prefetch(targets: list[tuple[str, tuple[float, float] | None, bool]]) -> None:
    """Lit à l'avance les candidats suivants, dans l'ordre, pendant qu'on écoute celui-ci :
    quand on en ouvre un, `_media` reprend le résultat au lieu de relire le disque. Chaque
    cible : (fichier, extrait ou None, `whole`), `whole` : l'enregistrement entier aussi
    (inutile s'il est déjà en cache : extrait suivant du même enregistrement). Les lectures
    d'avance qui ne visent plus aucun des suivants sont abandonnées."""
    pool, pending = _prefetcher()
    wanted = [
        (full, o, d)
        for full, extract, whole in targets
        for o, d in ([(0.0, math.inf)] if whole else []) + ([extract] if extract else [])
    ]
    for stale in [k for k in pending if k not in wanted]:
        future = pending.pop(stale, None)
        if future is not None:
            future.cancel()  # sans effet si la lecture a commencé
    for args in wanted:
        if args not in pending:
            pending[args] = pool.submit(_build_media, *args)


def _media_key(full: str, offset_s: float, dur_s: float, channel: int) -> str:
    """Nom du fichier d'écoute d'un micro (`asset_src`), connu avant de lire l'enregistrement."""
    return f"v1|{full}|{offset_s}|{dur_s}|{channel}"


def _next_audios(full: str, offset_s: float, dur_s: float) -> list[tuple[str, str, float]]:
    """Fichiers d'écoute que `_build_media` écrira pour l'extrait suivant, sans attendre qu'il
    les écrive : le navigateur les guette et prépare l'extrait d'avance."""
    return [
        (name, asset_src(_media_key(full, offset_s, dur_s, c), ".wav"), max(0.0, offset_s))
        for c, name in enumerate(mic_names(full))
    ]


def _build_media(full: str, offset_s: float, dur_s: float) -> dict:
    """Une piste d'écoute par micro, nommée d'après son gain (`mic_names` : il change d'un
    enregistreur à l'autre, et un fichier mono n'a qu'un micro)."""
    path = Path(full)
    wavs, sr, start, frames = track_wavs(path.parent, path.name, offset_s, dur_s)
    names = mic_names(full)[: len(wavs)]
    return {
        "t0": start,
        "t1": start + frames / sr,
        "audios": [
            (
                name,
                asset(
                    wavs[c],
                    ".wav",
                    name_key=_media_key(full, offset_s, dur_s, c),
                ),
                start,
            )
            for c, name in enumerate(names)
        ],
    }


@st.cache_data(max_entries=6, show_spinner="Lecture de l'enregistrement…")
def _media(full: str, offset_s: float = 0.0, dur_s: float = math.inf) -> dict:
    """Enregistrement entier (ou l'extrait [offset_s, offset_s + dur_s]), des deux micros,
    rangé à côté du visualiseur et gardé en cache : tracer ou modifier une fenêtre ne
    relit pas le disque. Le spectrogramme, le volume et la bande d'écoute se
    font dans le navigateur. Reprend la lecture d'avance (`_prefetch`) si elle existe."""
    ahead = _prefetcher()[1].pop((full, offset_s, dur_s), None)
    if ahead is not None:
        try:
            return ahead.result()
        except Exception:  # lecture d'avance ratée : on relit, l'erreur éventuelle remontera
            pass
    return _build_media(full, offset_s, dur_s)


def _extent_args(candidate, full: str, longest: float | None) -> tuple[float, float]:
    """(début, durée) à lire pour l'extrait écouté du candidat (`listened_extent`) ;
    (0, inf) : l'enregistrement entier, comme avant (même cache de `_media`)."""
    total = audio_duration(full)
    t0, t1 = listened_extent(
        candidate.get("source"),
        float(candidate["offset_s"]),
        float(candidate["dur_s"]),
        total,
        longest,
    )
    if total is not None and t0 <= 0.005 and t1 >= total - 0.01:
        return 0.0, math.inf
    return t0, t1 - t0


# Streamlit < 1.37 : sans fragment, toute la page se réaffiche.
_fragment = getattr(st, "fragment", lambda f: f)


@_fragment
def _viewer_fragment(args: dict, extract: str, ikey: str, ckey: str, cmkey: str = ""):
    """Visualiseur et liste des intervalles : tracer, ajuster ou effacer un intervalle ne
    réaffiche que ce fragment, pas toute la page. `ikey` : intervalles de qui annote, une clé par
    extrait et par annotateur (une valeur renvoyée pour un autre des deux est ignorée) ; le
    masque n'y est pas, masquer ou démasquer quelqu'un garde ce qu'on trace ; `cmkey` : où ranger
    le commentaire tapé dans la zone de texte du visualiseur."""
    value = viewer(args)
    if value and value.get("key") == extract and value.get("ivkey") == ikey:
        # Valeur d'avant la dernière validation (le composant renvoie sa dernière valeur à
        # chaque passage : extrait rouvert par ◀ ▶ ou par la liste, ou resté à l'écran) : ses
        # intervalles et son commentaire sont déjà enregistrés, rien n'en est repris dans ce
        # qu'on trace (sinon « Changer d'extrait ? » les croyait à valider).
        current = value.get("reset") == st.session_state.get("validated", 0)
        if current:
            st.session_state[ikey] = value["intervals"]
        st.session_state[ckey] = int(value.get("channel", 0))
        if cmkey and current:
            st.session_state[cmkey] = value.get("comment") or ""
        request = value.get("action")
        if request and st.session_state.get("last_action_nonce") != request.get("nonce"):
            st.session_state["last_action_nonce"] = request.get("nonce")
            if request.get("type") == "toolbox":
                # Déjà appliquée dans le visualiseur : on l'enregistre, sans réafficher.
                try:
                    projets.save_toolbox(str(read_prefs()["projet"]), request)
                except (OSError, ValueError) as exc:
                    st.toast(f"Boîte à outils non enregistrée pour le projet ({exc}).")
                return
            if request.get("type") == "submit":
                st.session_state["submit_request"] = extract
                st.rerun(scope="app")  # l'envoi se fait dans `main`, avec le commentaire
            try:
                _apply(request)
            except ValueError as exc:
                st.error(str(exc))
            else:
                st.rerun(scope="app")  # listes relues par `main`


def _apply(request: dict) -> None:
    """Étiquette proposée, renommée ou recolorée, qualité proposée ou retirée, depuis la barre
    du visualiseur (crayon ✎ des étiquettes)."""
    kind = request.get("type")
    if kind == "add_label":
        add_label(request.get("name") or "", request.get("color"), request.get("code"))
    elif kind == "edit_label":
        rename_label(str(request.get("code")), request.get("name") or "", request.get("color"))
    elif kind == "add_quality":
        add_quality(str(request.get("quality") or ""))
    elif kind == "remove_quality":
        remove_quality(str(request.get("quality")))


# Le bouton de validation reste grisé sans annotateur.
_NO_ANNOTATOR = "Choisir l'annotateur dans le panneau de gauche."


def _comment_key(form_key: str) -> str:
    return f"comment::{form_key}::{st.session_state.get('validated', 0)}"


def _save_extract(
    con,
    candidate,
    t0,
    t1,
    intervals,
    annotator,
    channel,
    comment,
    full=None,
    band_hz=None,
    bands=None,
    targets=None,
) -> bool:
    """Enregistre l'extrait écouté et ses fenêtres ; vrai si c'est fait. `full` :
    l'enregistrement, où la FME de chaque fenêtre est mesurée (`with_peak_frequencies` ; une
    fenêtre en temps seulement, dans la bande de sa cible, `bands` : {étiquette : bande}, sinon
    dans `band_hz`) ; `targets` : cibles cherchées dans le projet (`project_targets`), rangées
    avec l'extrait (S37)."""
    if not annotator.strip():
        st.error(_NO_ANNOTATOR)
        return False
    if full is not None and intervals:
        intervals = with_peak_frequencies(intervals, full, channel, band_hz, bands_by_label=bands)
    try:
        save_span(
            con,
            candidate,
            t0,
            t1,
            [tuple(i) for i in intervals],
            [],
            annotator.strip(),
            comment=comment,
            channel=channel,
            targets=targets,
        )
    except ValueError as exc:
        st.error(str(exc))
        return False
    st.session_state["validated"] = st.session_state.get("validated", 0) + 1
    # Commentaire qui écarte l'enregistrement (S21) : dit au passage suivant (`main`), la page
    # étant relancée juste après l'envoi.
    st.session_state["discard_notice"] = discard_notice(con, candidate["recording_id"], comment)
    _send_copy(con, annotator.strip())
    return True


# Pendant qu'une case ou un menu relance le script, Streamlit grise toute la page (éléments
# « stale ») : on la laisse telle quelle, le visualiseur garde son état et l'audio. Seulement
# l'élément marqué, pas ce qu'il contient : forcer aussi ses descendants rendait leur pleine
# couleur aux boutons grisés (◀ ▶, « Valider ») le temps de chaque clic, qui clignotaient.
NO_GREY = """<style>
[data-stale="true"] { opacity: 1 !important; transition: none !important; }
</style>"""


# Les menus déroulants de Streamlit sont aussi des champs de saisie : on y tape du texte qui
# filtre la liste. Ici les listes sont courtes et choisies à la souris, on rend le champ
# non éditable. Le script tourne dans un cadre de même origine, d'où il atteint la page ; un
# observateur le refait pour les menus créés après coup.
# Il recopie aussi le thème choisi par Streamlit (clair ou sombre : le color-scheme qu'il pose
# sur .stApp) dans `data-gr-theme` sur la page, que lit la feuille de style (`style.py`) ; le
# menu de Streamlit change le thème sans rien recharger, d'où la vérification régulière.
READONLY_MENUS = """<script>
(() => {
  const root = window.parent.document;
  if (window.parent.__blanciMenus) return;
  window.parent.__blanciMenus = true;
  // « Select all » des menus à choix multiples : « Tout le monde ».
  const rename = () => root.querySelectorAll('[role="option"] div').forEach(d => {
    if (d.childElementCount === 0 && d.textContent.trim() === "Select all") {
      d.textContent = "Tout le monde";
    }
  });
  const fix = () => (rename(), root.querySelectorAll('div[data-baseweb="select"] input'))
    .forEach(i => {
    if (i.readOnly) return;
    i.readOnly = true; i.setAttribute("inputmode", "none"); i.style.caretColor = "transparent";
    i.style.cursor = "pointer";
  });
  const theme = () => {
    const app = root.querySelector(".stApp");
    if (!app) return;
    const scheme = window.parent.getComputedStyle(app).colorScheme || "";
    const t = scheme.includes("light") ? "light" : scheme.includes("dark") ? "dark" : null;
    if (t && root.documentElement.dataset.grTheme !== t) root.documentElement.dataset.grTheme = t;
  };
  // Un menu ouvert dans le panneau de gauche se fermait dès qu'on faisait défiler le panneau :
  // le défilement du panneau n'est plus transmis au menu, qui reste ouvert (et suit son champ).
  window.parent.addEventListener("scroll", e => {
    const t = e.target;
    if (t && t.closest && t.closest('[data-testid="stSidebar"]')
        && root.querySelector('[role="listbox"]')) e.stopImmediatePropagation();
  }, true);
  new MutationObserver(fix).observe(root.body, {childList: true, subtree: true});
  window.parent.setInterval(theme, 400);
  fix();
  theme();
})();
</script>"""


_ADD_ANNOTATOR = "➕ Ajouter quelqu'un…"


def _annotator_input(names: list[str]) -> str:
    """Menu « Annotateur » parmi `names` (`annotateurs.txt` du dossier d'annotations du
    détecteur, `workbench.ANNOTATORS_FILE`), vide à chaque ouverture du poste (plusieurs
    personnes annotent sur la même base) : sans lui, l'envoi est impossible. « Ajouter
    quelqu'un… » inscrit un nouveau nom dans la liste du projet."""
    if "annotator_added" in st.session_state:  # un menu ne se change qu'avant d'être affiché
        st.session_state["annotator_pick"] = st.session_state.pop("annotator_added")
    picked = st.selectbox(
        "Annotateur",
        [*names, _ADD_ANNOTATOR],
        index=None,
        key="annotator_pick",
        placeholder="Qui annote ?",
    )
    if picked == _ADD_ANNOTATOR:
        with st.form("new_annotator", border=False):
            name = st.text_input("Nom à ajouter à la liste des annotateurs")
            if st.form_submit_button("Ajouter"):
                try:
                    st.session_state["annotator_added"] = add_annotator(name)
                except ValueError:
                    st.error("Écrire un nom.")
                else:
                    st.rerun()
        picked = None
    annotator = picked or ""
    st.session_state["annotator"] = annotator
    return annotator


# Copie des annotations de chacun, réécrite après chaque validation : un seul fichier par
# annotateur, « Nom_reponses.json » (`service.write_answers`), à envoyer tel quel ; `blanci
# import-labels` le relit sur une autre machine. Pour les lire, « Voir mes annotations ». Tirée
# de `projets.ANNOTATIONS_DIR` (le dossier d'annotations du détecteur) à chaque exécution du
# script : un test qui remplace ce dossier par un dossier temporaire y envoie aussi ses copies,
# jamais dans le vrai `a_envoyer/` (des tests y avaient écrit leurs réponses, 03/12/2026).
SEND_FOLDER = projets.ANNOTATIONS_DIR / "a_envoyer"


def _send_prefix(annotator: str) -> str:
    return re.sub(r"[^\w-]+", "_", annotator).strip("_") + "_"


@st.cache_resource
def _exporter() -> tuple[ThreadPoolExecutor, threading.Lock, set, dict]:
    """Un fil d'écriture des copies à envoyer, les annotateurs dont la copie attend son tour,
    et la dernière erreur de chacun (à montrer au clic suivant)."""
    return (
        ThreadPoolExecutor(max_workers=1, thread_name_prefix="export"),
        threading.Lock(),
        set(),
        {},
    )


def _export_job(db: str, annotator: str) -> None:
    """Copie d'`annotator`, avec sa propre connexion (une connexion SQLite ne se partage pas
    entre fils). Elle relit la base au moment de tourner : elle couvre tous les envois faits
    pendant qu'elle attendait."""
    _, lock, queued, errors = _exporter()
    with lock:
        queued.discard(annotator)
    con = connect(Path(db))
    try:
        write_answers(con, [annotator], SEND_FOLDER, _send_prefix(annotator))
    except OSError as exc:
        errors[annotator] = f"{exc} : fichier ouvert ailleurs ?"
    except Exception as exc:  # sans quoi le fil l'avalerait : on la montre au clic suivant
        errors[annotator] = f"{type(exc).__name__} : {exc}"
    else:
        errors.pop(annotator, None)
    finally:
        con.close()


def _send_copy(con, annotator: str) -> None:
    """Réécrit le fichier d'`annotator` dans `SEND_FOLDER` (`write_answers`), en arrière-plan :
    l'extrait suivant s'affiche sans attendre. Une copie déjà en attente pour lui suffit. Une
    copie qui échoue ne perd rien (l'annotation est dans la base) : elle attend l'envoi suivant
    (on le signale au clic d'après)."""
    pool, lock, queued, errors = _exporter()
    if error := errors.pop(annotator, None):
        st.toast(f"Copie à envoyer non mise à jour ({error}).")
    db = con.execute("PRAGMA database_list").fetchone()[2]
    with lock:
        if annotator in queued:
            return
        queued.add(annotator)
    pool.submit(_export_job, db, annotator)


def _km(hz) -> str:
    """Fréquence en kHz, virgule décimale ; vide si absente."""
    try:
        hz = float(hz)
    except (TypeError, ValueError):
        return ""
    return "" if hz != hz else f"{hz / 1000:.2f}".replace(".", ",")


def my_tables(con, annotator: str, offset_h: float, by_dataset: dict | None = None) -> tuple:
    """Ses annotations en deux tables lisibles, de la plus récente à la plus ancienne, sans
    les versions remplacées par une réécoute : (fenêtres, extraits). Mêmes données que le
    fichier à envoyer, colonnes en clair (heure locale de l'enregistrement au fuseau de son jeu,
    `by_dataset`, sinon `offset_h` ; étiquettes par leur nom, fréquences en kHz)."""
    import pandas as pd

    extracts, intervals, _ = annotation_tables(con, [annotator])
    extracts = extracts[extracts["remplace_par"].isna()]
    when = extracts.set_index("span_id")["created_at"]
    intervals = intervals[intervals["valable"] & intervals["span_id"].isin(extracts["span_id"])]
    n_windows = intervals.groupby("span_id").size()
    recording = extracts.set_index("span_id")["recording_id"]
    extract_offsets = recording_offsets(con, extracts["recording_id"], offset_h, by_dataset)
    window_offsets = recording_offsets(
        con, intervals["span_id"].map(recording), offset_h, by_dataset
    )

    def date(utc) -> list[str]:
        t = pd.to_datetime(utc, utc=True, format="ISO8601", errors="coerce")
        return [v if isinstance(v, str) else "" for v in t.dt.strftime("%Y-%m-%d %H:%M")]

    def secs(a, b) -> list[str]:
        return [f"{x:.2f}–{y:.2f}".replace(".", ",") for x, y in zip(a, b, strict=True)]

    def band(lo, hi) -> list[str]:
        return [
            f"{_km(min(a, b))}–{_km(max(a, b))}" if _km(a) and _km(b) else "toute la hauteur"
            for a, b in zip(lo, hi, strict=True)
        ]

    windows = pd.DataFrame(
        {
            "Validé le": date(intervals["span_id"].map(when)),
            "Site": intervals["site"].fillna(""),
            "Micro": intervals["mic_id"].fillna(""),
            "Enregistrement": local_times(intervals["start_utc"], window_offsets),
            "Fenêtre (s)": secs(intervals["start_s"], intervals["end_s"]),
            "Bande (kHz)": band(intervals["f_min_hz"], intervals["f_max_hz"]),
            "Étiquette": [NAMES.get(c, c) for c in intervals["label"]],
            "Qualité": intervals["quality"].fillna(""),
            "FME (kHz)": [_km(f) for f in intervals["fme_hz"]],
            "Commentaire": intervals["comment"].fillna(""),
            "Fichier": intervals["path"].fillna(""),
        }
    )
    listened = pd.DataFrame(
        {
            "Validé le": date(extracts["created_at"]),
            "Site": extracts["site"].fillna(""),
            "Micro": extracts["mic_id"].fillna(""),
            "Enregistrement": local_times(extracts["start_utc"], extract_offsets),
            "Extrait (s)": secs(extracts["start_s"], extracts["end_s"]),
            "Fenêtres": extracts["span_id"].map(n_windows).fillna(0).astype(int).to_numpy(),
            "Commentaire": extracts["comment"].fillna(""),
            "Fichier": extracts["path"].fillna(""),
        }
    )
    return (
        windows.sort_values("Validé le", ascending=False, kind="stable").reset_index(drop=True),
        listened.sort_values("Validé le", ascending=False, kind="stable").reset_index(drop=True),
    )


def my_workbook(windows, listened) -> bytes:
    """Les deux tables de `my_tables` dans un classeur Excel (un onglet chacune, colonnes à la
    largeur du texte, première ligne figée), à relire, trier ou filtrer."""
    import io

    import pandas as pd

    out = io.BytesIO()
    with pd.ExcelWriter(out, engine="openpyxl") as book:
        for name, frame in (("Fenêtres", windows), ("Extraits écoutés", listened)):
            frame.to_excel(book, sheet_name=name, index=False)
            sheet = book.sheets[name]
            sheet.freeze_panes = "A2"
            for k, col in enumerate(frame.columns):
                width = max([len(str(col)), *(len(str(v)) for v in frame[col].head(500))])
                sheet.column_dimensions[sheet.cell(1, k + 1).column_letter].width = min(
                    width + 2, 60
                )
    return out.getvalue()


@st.dialog("Mes annotations", width="large")
def _my_annotations(con, annotator: str, offset_h: float, by_dataset: dict | None = None) -> None:
    """Ses annotations dans le poste, sans ouvrir de fichier : combien, lesquelles (fenêtres
    et extraits, les plus récents d'abord), un classeur Excel pour les relire ailleurs, et le
    fichier unique à envoyer."""
    windows, listened = my_tables(con, annotator, offset_h, by_dataset)
    if listened.empty:
        st.info(f"Aucune annotation validée au nom de {annotator} pour l'instant.")
        return
    cols = st.columns(3)
    cols[0].metric("Extraits écoutés", len(listened))
    cols[1].metric("Fenêtres tracées", len(windows))
    cols[2].metric("Dernière validation", listened["Validé le"].iloc[0][:10] or "?")
    if len(windows):
        counts = windows["Étiquette"].value_counts()
        st.caption(" · ".join(f"{name} : {n}" for name, n in counts.items()))
    tab_w, tab_e = st.tabs([f"Fenêtres ({len(windows)})", f"Extraits écoutés ({len(listened)})"])
    with tab_w:
        st.dataframe(windows, hide_index=True, use_container_width=True, height=360)
    with tab_e:
        st.dataframe(listened, hide_index=True, use_container_width=True, height=360)
    stem = _send_prefix(annotator)
    left, right = st.columns(2)
    left.download_button(
        "⬇ Classeur Excel (pour relire)",
        my_workbook(windows, listened),
        file_name=f"{stem}annotations.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        use_container_width=True,
        help="Les deux tableaux ci-dessus, un onglet chacun : à trier, filtrer, imprimer.",
    )
    right.download_button(
        "⬇ Fichier à envoyer",
        answers_json(con, [annotator]),
        file_name=f"{stem}reponses.json",
        mime="application/json",
        use_container_width=True,
        help="Un seul fichier, avec tout ce que vous avez validé : à joindre à un mail. La "
        "personne qui le reçoit le relit avec « kit <détecteur> import-labels ».",
    )
    st.caption(
        "Rien à faire pour les garder : chaque validation est enregistrée dans la base du poste, "
        f"et le fichier à envoyer est tenu à jour dans {SEND_FOLDER}."
    )
    if hasattr(os, "startfile") and st.button("📂 Ouvrir ce dossier", type="tertiary"):
        SEND_FOLDER.mkdir(parents=True, exist_ok=True)
        os.startfile(SEND_FOLDER)


def _send_panel(con, annotator: str, offset_h: float, by_dataset: dict | None = None) -> None:
    """« Voir mes annotations » : ce qu'on a validé, dans une fenêtre du poste."""
    st.header("Mes annotations")
    who = annotator.strip()
    if st.button(
        "📋 Voir mes annotations",
        use_container_width=True,
        disabled=not who,
        help="Ce que vous avez validé : tableaux, classeur Excel, fichier à envoyer."
        if who
        else _NO_ANNOTATOR,
    ):
        _my_annotations(con, who, offset_h, by_dataset)


def start_state(cfg: dict, names: list[str]) -> tuple[list[str], list[str]]:
    """(annotateurs masqués, choix de « Pas encore écoutés par ») à l'ouverture du poste, d'après
    la section `poste` de la configuration ; sans réglage : personne, et « Moi ». Les menus restent
    libres ensuite. ValueError sur un nom absent de la liste des annotateurs (`names`) ou une
    valeur illisible : ignorer le réglage montrerait sans le dire ce qu'on voulait cacher."""
    section = cfg.get("poste") or {}
    wanted = section.get("masquer") or []
    wanted = [str(w) for w in (wanted if isinstance(wanted, list) else [wanted])]
    known = {n.strip().casefold(): n for n in names}
    missing = [w for w in wanted if w.strip().casefold() not in known]
    if missing:
        raise ValueError(
            f"Configuration du poste, `poste.masquer` : {', '.join(missing)} n'est pas dans la "
            f"liste des annotateurs ({', '.join(names) or 'vide'}). Corriger le nom : le poste ne "
            "s'ouvre pas, pour ne pas montrer des annotations qui devaient être masquées."
        )
    skip = section.get("sauter_deja_ecoutes")
    if skip is not None and not isinstance(skip, bool):
        raise ValueError("Configuration du poste, `poste.sauter_deja_ecoutes` : écrire true/false.")
    hidden = list(dict.fromkeys(known[w.strip().casefold()] for w in wanted))
    return hidden, [] if skip is False else [ME]


def _masking_panel(
    names: list[str], start: list[str] | None = None
) -> tuple[list[str], bool, list[str], bool]:
    """Menus « Masquer les annotations de » et « Masquer les commentaires de » : des
    annotateurs de la liste, ou tous (« Tout le monde » en tête du menu). Renvoie
    (annotations : noms masqués, tout le monde ; commentaires : noms masqués, tout le monde).
    Les deux sont indépendants ; les envois masqués restent listés sous le spectrogramme,
    marqués « masqué ». Les noms choisis restent affichés dans le menu : un masquage ne
    s'oublie pas. `start` : noms masqués dans les deux menus à l'ouverture (`start_state`)."""
    st.header("Affichage")
    for key in ("hide_pick", "hide_comments_pick"):
        if start and key not in st.session_state:  # à l'ouverture seulement : le menu reste libre
            st.session_state[key] = list(start)
    options = list(names)
    ivs = st.multiselect(
        "Masquer les annotations de", options, key="hide_pick", placeholder="Personne"
    )
    notes = st.multiselect(
        "Masquer les commentaires de", options, key="hide_comments_pick", placeholder="Personne"
    )
    return ivs, _everyone(ivs, names), notes, _everyone(notes, names)


def _comments_panel(comments: list[dict], t0: float, t1: float) -> None:
    """Commentaires déjà laissés sur l'extrait, sous le spectrogramme : qui, quand, et la
    partie de l'enregistrement quand ce n'est pas tout l'extrait (fenêtre tracée, autre extrait)."""
    if not comments:
        return
    lines = []
    for c in comments:
        span = f"{c['start_s']:.1f}–{c['end_s']:.1f} s"
        whole = abs(c["start_s"] - t0) < 0.05 and abs(c["end_s"] - t1) < 0.05
        where = f" · fenêtre {span}" if c.get("window") else "" if whole else f" · {span}"
        date = str(c["date"] or "")[:10]
        lines.append(f"- **{c['who'] or '(sans nom)'}** ({date}{where}) : {c['text']}")
    st.markdown("💬 **Commentaires déjà laissés**\n" + "\n".join(lines))


def _recordings_root(cfg) -> list[Path]:
    """Dossiers collés à la main (retenus à côté de la base), en plus des disques branchés que
    `locate` parcourt seul."""
    return remembered_roots(config_path(cfg, "db"))


def _missing_recording(cfg, path: str, audio=None, refused=()) -> None:
    """Enregistrement introuvable sur tous les disques : on le dit, et on propose de coller le
    dossier où il se trouve (retenu pour les fois suivantes). `audio` : (f_e, durée) de
    l'inventaire, `refused` : les fichiers du même nom qui ne les ont pas (`locate`, S95)."""
    if refused:
        st.warning(
            f"{refused[0]} porte ce nom, mais pas la fréquence d'échantillonnage ou la durée "
            "de l'inventaire : copie rééchantillonnée, ou enregistrement d'un autre projet. Il "
            "n'est pas proposé à l'écoute."
        )
    st.error(
        f"Enregistrement introuvable sur les disques branchés : {path}. Brancher le disque, "
        "ou coller ci-dessous le dossier qui contient ce chemin."
    )
    folder = (
        st.text_input(
            "Dossier des enregistrements",
            placeholder="/Volumes/MonDisque  ou  D:\\",
            help="Le dossier d'où part le chemin ci-dessus (souvent la racine du disque). Retenu "
            "pour les prochaines fois.",
        )
        .strip()
        .strip('"')
    )
    if folder:
        files = [Path(folder) / v for v in variants(path, cfg["audio"].get("renamed"))]
        files = [f for f in files if f.is_file()]
        known = audio is not None and None not in audio
        if any(not known or same_audio(f, *audio) for f in files):
            remember_root(config_path(cfg, "db"), Path(folder))
            st.rerun()
        st.warning(
            f"{files[0]} n'a pas la fréquence d'échantillonnage ou la durée de l'inventaire."
            if files
            else f"Pas de {path} sous {folder}."
        )


AUDIO_TYPES = ["wav", "mp3", "flac", "ogg"]
IMAGE_TYPES = ["png", "jpg", "jpeg"]


def _proj_key(kind: str, *parts) -> str:
    """Clé d'un champ de la fenêtre « Nouveau projet » (`kind` : new) ou « Modifier » (edit)."""
    return "::".join(("proj", kind, *map(str, parts)))


def _extra_blocks(kind: str) -> list[int]:
    """Numéros des espèces ajoutées d'un « + » dans la fenêtre, pas encore enregistrées."""
    return st.session_state.setdefault(_proj_key(kind, "blocks"), [])


def _add_block(kind: str) -> None:
    blocks = _extra_blocks(kind)
    blocks.append(max(blocks, default=0) + 1)


def _drop_block(kind: str, block: int) -> None:
    blocks = _extra_blocks(kind)
    if block in blocks:
        blocks.remove(block)


def _forget_project_form(kind: str) -> None:
    """Fenêtre de projet fermée (croix, Échap, enregistrement) : les espèces ajoutées s'oublient."""
    st.session_state.pop("project_dialog", None)
    st.session_state.pop(_proj_key(kind, "blocks"), None)


def _band_khz(value) -> float | None:
    """Borne de bande pré-remplie (kHz) ramenée dans ce que le champ accepte : None ou un nombre
    ≥ 0 (B3 de l'audit de portabilité : une cible à 120 kHz faisait planter la fenêtre)."""
    try:
        value = float(value)
    except (TypeError, ValueError):
        return None
    return max(0.0, value) if math.isfinite(value) else None


def _band_inputs(cols, band, key_lo: str, key_hi: str) -> tuple[float | None, float | None]:
    """« Bande d'écoute de … à … kHz » : sans borne haute (chauves-souris, insectes,
    hydrophones : au-delà de 96 kHz), valeurs pré-remplies ramenées dans les bornes
    (`_band_khz`)."""
    # F67 : trois décimales (au hertz près), pour une cible grave (rorqual à 0,015–0,025 kHz)
    lo = cols[0].number_input(
        "Bande d'écoute de (kHz)", 0.0, None, _band_khz(band[0]), 0.1, "%.3f", key=key_lo
    )
    hi = cols[1].number_input("à (kHz)", 0.0, None, _band_khz(band[1]), 0.1, "%.3f", key=key_hi)
    return lo, hi


def _species_fields(kind: str, block: int, n: int) -> dict:
    """Champs d'une espèce ajoutée d'un « + » (n° `n` dans la fenêtre) : nom, légende, chant,
    spectrogramme de référence facultatif, bande d'écoute ; « ✕ » la retire de la fenêtre."""

    def k(field: str) -> str:
        return _proj_key(kind, block, field)

    with st.container(border=True):
        head = st.columns([8, 1], vertical_alignment="center")
        head[0].markdown(f"**Espèce {n}**")
        head[1].button(
            "✕",
            key=k("drop"),
            help="Retirer cette espèce de la fenêtre",
            on_click=_drop_block,
            args=(kind, block),
            use_container_width=True,
        )
        cols = st.columns(2)
        species = cols[0].text_input(
            "Espèce ou taxon (genre, famille…)",
            key=k("species"),
            placeholder="Anomaloglossus degranvillei",
        )
        legend = cols[1].text_input(
            "Légende du chant (lieu, date…)", key=k("legend"), placeholder="facultatif"
        )
        cols = st.columns(2)
        song = cols[0].file_uploader("Chant de l'espèce", type=AUDIO_TYPES, key=k("song"))
        image = cols[1].file_uploader(
            "Spectrogramme de référence (facultatif)",
            type=IMAGE_TYPES,
            key=k("image"),
            help="Montré tel quel à la place du spectrogramme calculé sur le chant (figure "
            "d'un article, capture d'un autre logiciel…).",
        )
        cols = st.columns(2)
        lo, hi = _band_inputs(cols, [None, None], k("lo"), k("hi"))
    return {
        "n": n,
        "species": species.strip(),
        "legend": legend,
        "song": song,
        "image": image,
        "lo": lo,
        "hi": hi,
    }


def _extra_problem(e: dict) -> str | None:
    """Ce qui manque à une espèce ajoutée pour l'enregistrer, ou None."""
    if not e["species"]:
        return f"Espèce {e['n']} : donner son nom."
    who = f"Espèce {e['n']} ({e['species']})"
    if e["song"] is None and e["image"] is None:
        return f"{who} : donner son chant, son spectrogramme, ou les deux."
    if e["image"] is None and (e["lo"] is None or e["hi"] is None):
        return f"{who} : donner la bande d'écoute du chant (de … à … kHz)."
    return None


def _reference_row(ref: dict, n: int, folder) -> None:
    """Une espèce déjà enregistrée en plus de celle de l'en-tête, retirable tout de suite."""
    with st.container(border=True):
        cols = st.columns([8, 1], vertical_alignment="center")
        band = ref.get("band_khz")
        cols[0].markdown(
            f"**Espèce {n}** · *{ref['species']}*"
            + (f" · {band[0]:g}–{band[1]:g} kHz" if band else " · image")
            + (" · 🔊" if ref.get("sound") else "")
            + (f" · {ref['legend']}" if ref.get("legend") else "")
        )
        if cols[1].button(
            "✕", key=f"refdel::{ref['id']}", help="Retirer cette espèce", use_container_width=True
        ):
            remove_reference(ref["id"], folder)
            st.rerun()  # la fenêtre reste ouverte (`project_dialog`), l'en-tête se redessine


def _project_fields(kind: str, active: str) -> None:
    """Contenu de la fenêtre « Nouveau projet » ou « Modifier le projet » : nom, titre de
    l'en-tête, puis les espèces du projet. L'espèce 1 est celle de l'en-tête (chant, bande
    d'écoute, légende : `bandeau.save_header`) ; « ➕ Ajouter un taxon » en ajoute d'autres
    (chant ou spectrogramme de référence : `bandeau.add_reference`), montrées sous celle de
    l'en-tête. Chaque espèce nouvelle devient aussi une étiquette du projet
    (`etiquettes.add_species`). Sans espèce ni chant, un nouveau projet garde l'en-tête
    d'origine."""
    new = kind == "new"
    folder = None if new else projets.header_dir(active)
    current = None if new else read_header(folder)
    base = current or start_header()
    band = list(base.get("band_khz") or [None, None]) if not new else [None, None]
    default = not new and active == projets.DEFAULT_PROJECT
    name = st.text_input(
        "Nom du projet",
        value="" if new else projets.label(active),
        disabled=default,
        help="Le projet de départ ne se renomme pas." if default else None,
        key=_proj_key(kind, "name"),
    )
    title = st.text_input("Titre de l'en-tête", value=base["title"], key=_proj_key(kind, "title"))
    subtitle = base["subtitle"]  # plus affiché dans l'en-tête
    with st.container(border=True):
        st.markdown("**Taxon 1** (le premier de l'en-tête)")
        cols = st.columns(2)
        species = cols[0].text_input(
            "Espèce ou taxon (genre, famille…)",
            value="" if new else base["species"],
            placeholder="Anomaloglossus blanci",
            key=_proj_key(kind, "species"),
        )
        legend = cols[1].text_input(
            "Légende du chant (lieu, date…)",
            value=(current or {}).get("legend_text", ""),
            placeholder="facultatif",
            key=_proj_key(kind, "legend"),
        )
        song = st.file_uploader(
            "Chant de l'espèce" + ("" if new else " (vide : garder celui du projet)"),
            type=AUDIO_TYPES,
            help="Ses 30 premières secondes sont gardées : « Écouter le chant » les joue, le "
            "spectrogramme de l'en-tête les montre.",
            key=_proj_key(kind, "song"),
        )
        cols = st.columns(2)
        lo, hi = _band_inputs(cols, band, _proj_key(kind, "lo"), _proj_key(kind, "hi"))
        st.caption("La bande d'écoute est tracée en pointillés sur le spectrogramme de l'en-tête.")
    refs = [] if new else read_references(folder)
    for n, ref in enumerate(refs, 2):
        _reference_row(ref, n, folder)
    blocks = _extra_blocks(kind)
    extras = [_species_fields(kind, b, n) for n, b in enumerate(blocks, len(refs) + 2)]
    st.button(
        "➕ Ajouter un taxon",
        on_click=_add_block,
        args=(kind,),
        disabled=len(refs) + len(blocks) >= MAX_REFERENCES,
        help="Un autre taxon à reconnaître (espèce, genre…) : son chant, ou un spectrogramme de "
        "référence, est montré dans l'en-tête avec les autres, et il devient une étiquette du "
        "projet.",
        use_container_width=True,
    )
    encoders = _encoders(_setup(_config_file())[1])
    if encoders:
        known = projets.read_encoders(active) if not new else []
        picked = st.multiselect(
            "Encodeurs du projet (apprentissage automatique)",
            encoders,
            default=[e for e in (encoders if known is None else known) if e in encoders],
            placeholder="Aucun : annotation seule",
            help="Ceux dont le projet se sert pour tirer ses files (similarité, 60-20-20, "
            "carte…) ; leurs fenêtres règlent les pointillés autour du curseur. Aucun : le poste "
            "sert à annoter, sans apprentissage automatique derrière.",
            key=_proj_key(kind, "encoders"),
        )
    else:
        picked = []
    sent = st.button(
        "Créer le projet" if new else "Enregistrer", type="primary", use_container_width=True
    )
    if not new and current and st.button("Revenir à l'en-tête d'origine", use_container_width=True):
        reset_header(folder)
        _forget_project_form(kind)
        st.rerun()
    if not sent:
        return
    extras = [e for e in extras if e["species"] or e["song"] is not None or e["image"] is not None]
    if problems := [p for p in map(_extra_problem, extras) if p]:
        st.error("\n\n".join(problems))
        return
    unchanged = (title, species, subtitle, song, lo, hi, legend) == (
        base["title"],
        base["species"],
        base["subtitle"],
        None,
        band[0],
        band[1],
        (current or {}).get("legend_text", ""),
    )
    if not new and unchanged and not extras and (default or name.strip() == active):
        _forget_project_form(kind)
        st.rerun()  # rien de changé : la fenêtre se ferme
    has_header = bool(species.strip() or song is not None or current) and not (
        not new and unchanged
    )
    if has_header and (lo is None or hi is None):
        st.error("Donner la bande d'écoute du chant de l'espèce 1 (de … à … kHz).")
        return
    try:
        if new:
            created = projets.create_project(name)
            folder = projets.header_dir(created)
        try:
            if has_header:
                save_header(
                    title,
                    species,
                    subtitle,
                    (lo, hi),
                    song.getvalue() if song is not None else None,
                    legend,
                    folder=folder,
                )
            for e in extras:
                add_reference(
                    e["species"],
                    None if e["lo"] is None or e["hi"] is None else (e["lo"], e["hi"]),
                    e["song"].getvalue() if e["song"] is not None else None,
                    e["image"].getvalue() if e["image"] is not None else None,
                    Path(e["image"].name).suffix if e["image"] is not None else ".png",
                    e["legend"],
                    folder=folder,
                )
        except ValueError:
            if new:  # projet à moitié créé : on le retire, rien n'y a été écrit d'autre
                shutil.rmtree(projets.project_dir(created), ignore_errors=True)
            raise
        target = created if new else active
        if not new and not default:
            target = projets.rename_project(active, name)
    except ValueError as exc:
        st.error(str(exc))
        return
    # Les espèces nouvelles du projet deviennent ses étiquettes (celle déjà connue sous ce nom,
    # ou sous son nom abrégé, est reprise : « A. blanci » pour Anomaloglossus blanci).
    named = [species.strip()] if has_header and species.strip() != base["species"] else []
    for sp in [*named, *(e["species"] for e in extras)]:
        try:
            add_species(sp, projets.labels_file(target))
        except ValueError:  # nom sans lettre ni chiffre : pas d'étiquette, l'en-tête suffit
            pass
    projets.save_encoders(target, picked)
    write_prefs(projet=target)
    st.session_state.pop("project_pick", None)
    _forget_project_form(kind)
    st.rerun()


@st.dialog("Nouveau projet", width="large", on_dismiss=partial(_forget_project_form, "new"))
def _new_project_dialog(active: str) -> None:
    _project_fields("new", active)


@st.dialog("Modifier le projet", width="large", on_dismiss=partial(_forget_project_form, "edit"))
def _edit_project_dialog(active: str) -> None:
    _project_fields("edit", active)


def _project_input() -> None:
    """Menu « Projet » : le projet actif (préréglage : en-tête, étiquettes, files d'écoute et
    style) ; en choisir un autre recharge la page avec ses fichiers. « Modifier ce projet… » et
    « Nouveau projet… » ouvrent une fenêtre au milieu de la page (`_project_fields`), et le menu
    revient au projet actif."""
    names = projets.list_projects()
    active = str(read_prefs()["projet"])
    if active not in names:
        active = names[0]
    if st.session_state.get("project_pick") not in names:
        st.session_state["project_pick"] = active
    st.selectbox(
        "Projet",
        [*names, _EDIT_PROJECT, _NEW_PROJECT],
        key="project_pick",
        format_func=lambda n: (
            f"✏️ Modifier « {projets.label(active)} »…"
            if n == _EDIT_PROJECT
            else n
            if n == _NEW_PROJECT
            else projets.label(n)
        ),
        on_change=_choose_project,
        args=(active,),
    )
    dialog = st.session_state.get("project_dialog")
    if dialog == "new":
        _new_project_dialog(active)
    elif dialog == "edit":
        _edit_project_dialog(active)


_NEW_PROJECT = "➕ Nouveau projet…"
_EDIT_PROJECT = "✏️ Modifier ce projet…"


def _choose_project(active: str) -> None:
    picked = st.session_state.get("project_pick")
    if picked in (_NEW_PROJECT, _EDIT_PROJECT):
        st.session_state["project_dialog"] = "new" if picked == _NEW_PROJECT else "edit"
        st.session_state["project_pick"] = active
    elif picked:
        write_prefs(projet=picked)


def _signature(intervals) -> list:
    """Intervalles comparables d'un envoi à l'autre : bornes au dixième de seconde, étiquette."""
    return sorted((round(float(i[0]), 1), round(float(i[1]), 1), str(i[2])) for i in intervals)


def _submit_doubts(intervals, history: list[dict], me: str, warn_masked: bool = False) -> list[str]:
    """Raisons de demander « Êtes-vous sûr ? » avant d'envoyer `intervals` : le dernier envoi
    d'un autre annotateur affiché est différent ; son propre envoi précédent est masqué (il sera
    remplacé sans avoir été vu) ou avait des fenêtres que celui-ci n'a pas : rouvrir un extrait
    ne reprend pas ses fenêtres passées (dessinées en pointillés), et seul le dernier envoi de
    chacun compte. Rien n'est dit du contenu d'un envoi masqué. `warn_masked` (poste ouvert avec
    `poste.masquer`) : rappeler aussi, quel que soit son contenu, que l'envoi masqué d'un autre
    sera remplacé, s'il est le dernier, donc celui qui compte (`dataset.current_intervals`)."""
    latest: dict = {}
    for h in history:
        latest[h["who"]] = h
    mine = _signature(intervals)

    def is_me(who) -> bool:
        return who is not None and who.casefold() == me.casefold()

    differ = [
        who or "(sans nom)"
        for who, h in latest.items()
        if not is_me(who) and not h["masked"] and _signature(h["intervals"]) != mine
    ]
    reasons = []
    if differ:
        reasons.append(
            "Vos annotations diffèrent de celles de " + ", ".join(differ) + " sur cet extrait."
        )
    last = history[-1] if history else None  # du plus ancien au plus récent (`extract_history`)
    if warn_masked and last is not None and last["masked"] and not is_me(last["who"]):
        reasons.append(
            f"Cet extrait a déjà un envoi de {last['who'] or '(sans nom)'}, masqué en ce moment. "
            "Le vôtre comptera à sa place sur tout l'extrait. L'ancien reste dans la base."
        )
    own = next((h for who, h in latest.items() if is_me(who)), None)
    if own is not None and own["masked"]:
        reasons.append(
            f"Vous avez déjà envoyé cet extrait le {own['date']} ; cet envoi, masqué en ce "
            "moment, sera remplacé par le nouveau."
        )
    elif own is not None and own["intervals"] and not intervals:
        reasons.append(
            f"Votre envoi du {own['date']} avait des intervalles ; celui-ci n'en a aucun : tout "
            "l'extrait deviendra négatif."
        )
    elif own is not None and own["intervals"] and _signature(own["intervals"]) != mine:
        n = len(own["intervals"])
        reasons.append(
            f"Votre envoi du {own['date']} ({n} fenêtre{'s' if n > 1 else ''}, en pointillés) "
            "sera remplacé par celui-ci : seules les fenêtres tracées maintenant compteront."
        )
    return reasons


def _answer_buttons(yes_label: str, no_label: str) -> tuple[bool, bool, bool]:
    """Boutons d'une fenêtre « Êtes-vous sûr ? » : (oui, non, ne plus afficher). « Ne plus
    afficher » vaut oui, et la fenêtre ne s'ouvrira plus (`confirm_off`)."""
    yes, no = st.columns(2)
    said_yes = yes.button(yes_label, type="primary", use_container_width=True)
    said_no = no.button(no_label, use_container_width=True)
    never = st.button(
        "Oui, et ne plus afficher cette fenêtre",
        type="tertiary",
        help="Se rétablit en effaçant « sans_confirmation » de ~/.kit/poste.json.",
    )
    return said_yes or never, said_no, never


@st.dialog("Valider l'annotation ?", on_dismiss=_closer("confirm_submit"))
def _confirm_submit_dialog(extract: str, reasons: list[str]) -> None:
    for reason in reasons:
        st.markdown(reason)
    st.markdown("**Êtes-vous sûr ?**")
    yes, no, never = _answer_buttons("Oui, valider", "Non")
    if yes or no:
        if never:
            confirm_off("valider")
        st.session_state.pop("confirm_submit", None)
        if yes:
            st.session_state["confirmed_submit"] = extract
        st.rerun()


def _leave(key: str, target: int, unsaved: bool, direction: str, cmkey: str = "") -> None:
    """Rappel de ◀ ▶ : on change d'extrait, sauf s'il reste à valider ce qu'on y a tracé ou
    écrit (une fenêtre le demande d'abord, `_confirm_leave_dialog`). `cmkey` : le commentaire,
    relu ici car le visualiseur le renvoie sans redessiner les boutons ◀ ▶."""
    unsaved = unsaved or bool(cmkey and (st.session_state.get(cmkey) or "").strip())
    if unsaved and confirm_on("quitter"):
        st.session_state["confirm_leave"] = (key, target, direction)
    else:
        st.session_state[key] = target


@st.dialog("Changer d'extrait ?", on_dismiss=_closer("confirm_leave"))
def _confirm_leave_dialog(key: str, target: int, direction: str) -> None:
    st.markdown(
        "Vous n'avez pas validé vos annotations (intervalles, commentaire) sur cet extrait. "
        f"**Êtes-vous sûr de passer à l'extrait {direction} ?**"
    )
    st.caption("Ce que vous avez tracé reste là si vous revenez sur cet extrait pendant la séance.")
    yes, no, never = _answer_buttons(f"Oui, extrait {direction}", "Non, rester")
    if yes or no:
        if never:
            confirm_off("quitter")
        st.session_state.pop("confirm_leave", None)
        if yes:
            st.session_state[key] = target
        st.rerun()


def main() -> None:
    # Projet de départ du détecteur (en-tête et étiquettes tirés de ses cibles), créé au premier
    # lancement dans son dossier d'annotations s'il n'a pas encore d'en-tête.
    projets.ensure_start_project()
    prefs = read_prefs()
    project = str(prefs["projet"])
    queues_dir = projets.activate(project)
    species = (read_header() or start_header())["species"]
    # Nom du détecteur dans l'onglet et sous la marque : l'en-tête peut être réécrit, et un onglet
    # resté ouvert peut se reconnecter au poste d'un autre détecteur (core/ports.py).
    detector = detecteurs.detector_name()
    st.set_page_config(
        page_title=f"{detector} · Annotation · {species}", page_icon="🐸", layout="wide"
    )
    st.markdown(NO_GREY + "\n" + css(prefs["theme"], prefs["style"]), unsafe_allow_html=True)
    if hasattr(st, "iframe"):  # `components.html` est retiré des Streamlit récents
        st.iframe(READONLY_MENUS, height=1)
    else:
        components.html(READONLY_MENUS, height=0)
    choice = bandeau()  # boutons ronds de l'en-tête : mode jour / nuit, style
    if choice and choice.get("jeton") != st.session_state.get("look_token"):
        st.session_state["look_token"] = choice.get("jeton")
        write_prefs(theme=choice.get("theme"), style=choice.get("style"))
        st.rerun()
    config = _config_file()
    try:
        cfg, con = _setup(config)
    except FileNotFoundError as exc:  # détecteur sans base : l'inventaire d'abord
        st.error(str(exc))
        return
    names = read_annotators()
    try:  # menus à l'ouverture : personne de masqué et « Moi », sauf réglage (`poste`)
        start_hidden, start_skip = start_state(cfg, names)
    except ValueError as exc:
        st.error(str(exc))
        return
    if notice := st.session_state.pop("discard_notice", None):  # dernier envoi (`_save_extract`)
        st.toast(notice, icon="⚠️", duration="long")
    if queues_dir is not None:  # les files d'écoute du projet, pas celles du projet de départ
        queues_dir.mkdir(parents=True, exist_ok=True)
        cfg = {**cfg, "paths": {**cfg["paths"], "queues": str(queues_dir)}}
    _apply_pending_queue()
    raw = config_path(cfg, "raw")
    extra = _recordings_root(cfg)
    # Piste d'ouverture : `audio.channel` quand il désigne une piste (B28, S61 : la piste 2 d'un
    # enregistreur à 4 pistes), la première pour « mean ».
    spectro_default = default_track(cfg["audio"]["channel"])

    # Étiquettes et qualités du projet ; noms et couleurs de toutes les étiquettes connues.
    label_set = read_set()
    known = known_labels()
    used = [r[0] for r in con.execute("SELECT DISTINCT label FROM intervals ORDER BY label")]
    name_labels(NAMES, known, used)  # étiquette reçue jamais inscrite : « Sosie » (F55)
    # Taxons de l'en-tête du projet (espèces, genres…, tous ceux qu'il montre) : le filtre de
    # contenu les nomme tous, et un extrait est positif dès que l'un d'eux y a été entendu.
    # Un en-tête tiré des cibles d'un détecteur les nomme toutes (`taxa`).
    project_taxa = header_taxa()
    content_names = content_filter_names(project_taxa)
    positives = species_positives(project_taxa) or None
    # Bandes : celles des cibles du projet (leur bloc `signal`, `labels.signals_of`), toutes
    # celles du détecteur si le projet n'en nomme aucune. Passe-bande de départ et FME d'une
    # fenêtre en temps seulement ; la vue s'ouvre assez haut pour les montrer toutes. A. blanci :
    # 4,4–5,5 kHz, vue 0–10 kHz, comme avant le template.
    targets = project_targets(project_taxa)
    # Étiquette des fenêtres quand le visualiseur n'en affiche aucune : celle de l'espèce d'un
    # projet à une cible, si elle est proposée (sinon la première de la liste) ; à plusieurs
    # cibles, aucune : tracer sans étiquette affichée est refusé (S33).
    default_label, choose_label = default_label_of(
        species, targets, {e["code"] for e in label_set["labels"]}
    )
    band_hz = listening_band(cfg, targets)
    bands = label_bands(cfg, targets)
    every_band = [band_hz, *bands.values()]

    with st.sidebar:
        # Marque, puis le mode d'emploi juste dessous (sa fenêtre s'ouvre en haut de la page).
        with st.container(key="marque"):
            st.markdown(BRAND, unsafe_allow_html=True)
            st.caption(f"Détecteur : **{detector}**")
            with st.popover("❓ Mode d'emploi"):
                st.markdown(HELP)
        st.header("Session")
        who_col, project_col = st.columns(2)
        with who_col:
            annotator = _annotator_input(names)
        with project_col:
            _project_input()
        mode, chosen, encoder = _selection_panel(cfg, con, project)
        candidate_slot = st.container()
        st.header("Navigation")
        # Soi-même n'y est que sous « Moi » : son nom en plus ferait un doublon.
        me_key = annotator.strip().casefold()
        options = [ME, OTHERS, *(n for n in names if n.strip().casefold() != me_key)]
        # « Pas encore écoutés par Moi » au départ (sauf `poste.sauter_deja_ecoutes`) ; un nom
        # retiré des options en changeant d'annotateur s'en va.
        for pick_key, start in (("skip_pick", start_skip), ("keep_pick", [])):
            picked = st.session_state.get(pick_key, start)
            st.session_state[pick_key] = [p for p in picked if p in options]
        # Les trois filtres de la file dans un seul menu, dont le bouton dit ceux qui jouent.
        with st.popover(
            _filters_label(content_names),
            key="nav_filters",
            use_container_width=True,
            help="Ce que ◀ ▶ et la validation sautent : les trois filtres se cumulent.",
        ):
            skip_pick = st.multiselect(
                "Pas encore écoutés par",
                options,
                key="skip_pick",
                placeholder="Pas de condition",
                help="Aucune des personnes choisies n'a écouté l'extrait : ce qu'elles ont "
                "écouté est sauté.",
            )
            keep_pick = st.multiselect(
                "Déjà écoutés par",
                options,
                key="keep_pick",
                placeholder="Pas de condition",
                help="Chacune des personnes choisies a écouté l'extrait (« Quelqu'un d'autre » : "
                "au moins un autre que vous). Avec le filtre du dessus : déjà écoutés par X et "
                "pas encore par Y.",
            )
            content_pick = st.selectbox(
                "Ce qui y a été entendu",
                list(content_names),
                format_func=content_names.get,
                key="content_pick",
                help="D'après les réponses des personnes de « Déjà écoutés par » (sinon de tous "
                "ceux qui ne sont pas masqués). Un extrait jamais écouté n'a pas de contenu : il "
                "est sauté dès que ce filtre est choisi.",
            )
        hidden, everyone, hidden_comments, no_comments = _masking_panel(names, start_hidden)
        _send_panel(con, annotator, cfg["recorder"]["filename_utc_offset_h"], dataset_offsets(cfg))

    if mode == MAP:
        _map_page(cfg, con, encoder, config)
        return
    if chosen is None:
        st.info("Choisir une file d'écoute, ou en générer une avec le mode de sélection.")
        return

    try:
        queue = load_candidates(chosen, con)
    except ValueError as exc:
        st.error(str(exc))
        return
    if queue.empty:
        st.warning("File vide.")
        return
    if "cluster" in queue.columns and "encoder_id" in queue.columns:
        _cluster_panel(cfg, con, queue)
    # Annotateurs affichés (`shown`), et ceux dont les réponses font « déjà écouté » dans la
    # liste (`who`) : les mêmes, plus soi-même, même masqué.
    me = annotator.strip()
    shown = visible_annotators(con, hidden, everyone)
    who = visible_annotators(con, hidden, everyone, keep=(me,) if me else ())
    done = progress(con, queue, who)
    n = len(queue)
    # Heure locale de chaque extrait au fuseau de son jeu (S53 de l'audit de portabilité).
    offset_h = recording_offsets(
        con, queue["recording_id"], cfg["recorder"]["filename_utc_offset_h"], dataset_offsets(cfg)
    )
    # Ce que ◀ ▶ et la validation sautent : ses écoutes, celles des collègues, ce qui ne répond
    # pas aux filtres, ou rien.
    nav_args = _nav_filters(
        _unheard_by(con, me, skip_pick, names),
        _heard_by_each(con, me, keep_pick, names),
        content_pick,
        shown,
        positives,
    )
    skipping, nav = _to_skip(con, queue, nav_args)
    only_skip = nav_args[1] is False and content_pick == "any"
    all_heard = skipping and bool(nav.notna().all())

    key = f"pos::{chosen}"
    end = f"end::{chosen}"  # file finie : plus aucun extrait affiché, jusqu'au choix d'un autre
    # Ouverture de la file : premier extrait qui reste à écouter, sinon le premier de la file
    # (file de réécoute) ; l'écran de fin n'apparaît qu'à la réponse qui finit la file.
    # Le nom se choisit après l'ouverture : tant qu'on est au début de la file et que rien n'est
    # tracé, on repart alors du premier extrait que cette personne n'a pas écouté.
    opened_by = f"who::{chosen}"
    draft = any(v for k, v in st.session_state.items() if k.startswith("iv::") and "::::" in k)
    named = me and st.session_state.get(opened_by) == "" and st.session_state.get(key) == 0
    if key not in st.session_state or (named and not draft):
        st.session_state[key] = max(next_position(nav, -1, skipping), 0)
        st.session_state[end] = False
    st.session_state[opened_by] = me
    pos = min(max(int(st.session_state[key]), 0), n - 1)
    st.session_state[key] = pos
    if not all_heard:
        st.session_state[end] = False
    with candidate_slot:  # liste des extraits, puis, en dernier, ce qu'on sait de la file
        _candidate_strip(queue, done, chosen, key, end, offset_h)
        readme = chosen.parent / "LISEZMOI.md"
        if readme.is_file():
            with st.expander("Informations sur cette file d'écoute"):
                st.markdown(readme.read_text(encoding="utf-8"))
    if all_heard and st.session_state.get(end):
        st.success(
            (
                "File terminée : tous les extraits sont écoutés. "
                if only_skip
                else "Plus aucun extrait de la file ne répond aux filtres de la navigation. "
            )
            + "Pour en réécouter un, le choisir dans la liste de la file (panneau de gauche)."
        )
        return

    candidate = queue.iloc[pos].to_dict()
    st.subheader(  # « en-ecoute » : la feuille de style met le point rouge devant
        f"{candidate['site']} · {candidate['mic_id']} · "
        f"{local_time(candidate['start_utc'], offset_h.iloc[pos])} (heure locale)",
        anchor="en-ecoute",
    )
    score = candidate.get("score")
    st.caption(
        f"Extrait {pos + 1} / {n} · {Path(str(candidate['path'])).name} · candidat "
        f"{candidate['offset_s']:.1f}–{candidate['offset_s'] + candidate['dur_s']:.1f} s · "
        f"{candidate.get('reason') or ''}"
        + (f" · score précédent {score:.2f}" if score == score and score is not None else "")
    )
    mark = role_mark(candidate.get("role"))
    if mark:  # file qui groupe un candidat et ses voisins : dire lequel on écoute
        st.markdown(f":{mark[1]}[**{mark[0]} {str(candidate['role']).upper()}**]")
    if isinstance(candidate.get("cause"), str) and candidate["cause"]:
        st.caption(candidate["cause"])

    # Position du candidat dans l'enregistrement (repérée sous le spectrogramme).
    cand_offset, cand_dur = float(candidate["offset_s"]), float(candidate["dur_s"])
    longest = max_extract_s(cfg)
    media = None
    audio, refused = recording_audio(con, candidate["recording_id"]), []
    renamed = cfg["audio"].get("renamed")
    full = locate(str(candidate["path"]), raw, extra, renamed, audio, refused)
    if full is None:  # disque débranché, fichier déplacé, ou copie d'un autre audio (S95)
        _missing_recording(cfg, str(candidate["path"]), audio, refused)
    else:
        try:
            media = _media(str(full), *_extent_args(candidate, str(full), longest))
        except Exception as exc:  # fichier ouvert ailleurs, abîmé
            st.error(f"Lecture impossible : {full} ({exc}). Fichier ouvert ailleurs ou abîmé ?")

    # ◀ ▶ : voisin dans la file, ou précédent / prochain qui reste à écouter (sans faire le tour).
    before = next_position(nav, pos, skipping, step=-1, wrap=False)
    after = next_position(nav, pos, skipping, wrap=False)
    # Chargement d'avance des deux extraits suivants, pendant qu'on écoute celui-ci : lus sur le
    # disque ici (`_prefetch`), puis décodés, dessinés et filtrés par le navigateur
    # (`next_audios`), avant le rendu du visualiseur pour que les deux commencent tout de suite.
    next_audios = []
    if media is not None and after != pos:
        upcoming_pos = [after]
        after2 = next_position(nav, after, skipping, wrap=False)
        if after2 not in (after, pos):
            upcoming_pos.append(after2)
        # Pas `targets` : ce sont les cibles du projet, rangées avec l'extrait à l'envoi (S37).
        ahead, previous = [], str(full)
        for q in upcoming_pos:
            upcoming = queue.iloc[q].to_dict()
            heard = recording_audio(con, upcoming["recording_id"])
            next_full = locate(str(upcoming["path"]), raw, extra, renamed, heard)
            if next_full is None:
                break
            args = _extent_args(upcoming, str(next_full), longest)
            span = None if args == (0.0, math.inf) else args
            # Même enregistrement, entier : déjà lu (seul un extrait, file « plan » ou tranche
            # d'un long fichier, est à lire).
            same = str(next_full) == previous
            previous = str(next_full)
            if same and span is None:
                continue
            ahead.append((str(next_full), span, span is None))
            next_audios.append(_next_audios(str(next_full), *args))
        _prefetch(ahead)

    # Piste imposée par la file (colonne `channel` : extrait à réécouter sur sa piste valable) ;
    # sinon le micro choisi d'habitude dans le visualiseur.
    track = queue_track(candidate)
    start_channel = spectro_default if track is None else track

    intervals: list = []
    full_history: list = []  # tous les envois sur l'extrait, masqués compris
    comment = None
    channel = spectro_default
    form_key = f"span::{chosen}::{pos}"
    # Extrait écouté (`workbench.listened_extent`, le même que le paquet d'écoute) :
    # l'enregistrement entier (n° 182) jusqu'à `selection.max_extract_s`, sa tranche au-delà
    # (S18), la position du candidat pour une file tirée par plan (30 s du lot 1, n° 196).
    # L'extrait enregistré est ce qu'on a écouté : tout ce qui y est sans intervalle devient
    # négatif.
    t0, t1 = (media["t0"], media["t1"]) if media is not None else (0.0, 0.0)
    extract = f"{candidate['path']}:{t0:.2f}:{t1:.2f}"
    submit_now = media is not None and st.session_state.pop("submit_request", None) == extract
    # Une clé par extrait et par annotateur, sans le masque : masquer ou démasquer quelqu'un
    # pendant le tracé vidait la zone de tracé, et « Valider » rangeait l'extrait sans elle.
    ikey = f"iv::{extract}::{me.casefold()}::"
    # « Valider » : enregistré et extrait suivant tout de suite, sans redessiner celui-ci (un
    # passage de page de moins). Seul le cas où il faut d'abord demander « Êtes-vous sûr ? »
    # suit le chemin normal, qui affiche la fenêtre.
    confirmed_early = st.session_state.get("confirmed_submit") == extract
    tried = False  # envoi déjà tenté ici (et refusé : l'erreur est affichée une fois)
    if (submit_now or confirmed_early) and ikey in st.session_state:
        intervals = st.session_state[ikey]
        doubts = []
        if submit_now and me and confirm_on("valider"):
            history_now = extract_history(con, candidate["recording_id"], t0, t1)
            for h in history_now:
                h["masked"] = shown is not None and h["who"] not in shown
            doubts = _submit_doubts(intervals, history_now, me, bool(start_hidden))
        if not doubts:
            st.session_state.pop("confirmed_submit", None)
            comment = (st.session_state.get(_comment_key(form_key)) or "").strip() or None
            channel = st.session_state.get(f"ch::{extract}", start_channel)
            if _save_extract(
                con,
                candidate,
                t0,
                t1,
                intervals,
                annotator,
                channel,
                comment,
                full,
                band_hz,
                bands,
                targets,
            ):
                st.session_state.pop(ikey, None)  # enregistré : plus rien à valider ici
                _advance(con, queue, pos, nav_args, key, end)
                st.rerun()
            tried = True
    if media is not None:
        # Ses intervalles (son dernier envoi, sauf s'il se masque) et ceux des autres affichés.
        saved = extract_intervals(con, candidate["recording_id"], t0, t1, shown)
        # Tous les envois, ceux des annotateurs masqués compris, marqués : la liste sous le
        # spectrogramme dit qu'ils existent (un masquage oublié ne fait pas croire l'extrait
        # jamais annoté), sans les dessiner.
        full_history = extract_history(con, candidate["recording_id"], t0, t1)
        for h in full_history:
            h["masked"] = shown is not None and h["who"] not in shown
        # Le navigateur ne reçoit rien du contenu d'un envoi masqué.
        history = [dict(h, intervals=[]) if h["masked"] else h for h in full_history]
        comments = extract_comments(
            con,
            candidate["recording_id"],
            t0,
            t1,
            visible_annotators(con, hidden_comments, no_comments),
        )
        # Ses propres envois passés restent en pointillés, comme ceux des autres : rouvrir un
        # extrait ne reprend rien dans ce qu'on trace.
        others = {k or "(sans nom)": v for k, v in saved.items()}
        if ikey not in st.session_state:
            # Intervalles tracés avant de s'identifier : repris à son nom, pas perdus.
            anon = f"iv::{extract}::::"
            draft = st.session_state.pop(anon, None) if me else None
            st.session_state[ikey] = [list(i) for i in (draft or [])]
        ckey = f"ch::{extract}"
        st.session_state.setdefault(ckey, start_channel)
        _viewer_fragment(
            viewer_args(
                t0,
                t1,
                media["audios"],
                (cand_offset, cand_offset + cand_dur),
                band_hz,
                key=extract,
                fview_hz=view_top_hz(every_band),
                bands=bands,
                color_floor_hz=color_floor_hz(every_band),
                labels=[(e["code"], e["name"]) for e in label_set["labels"]],
                colors={c: v["color"] for c, v in known.items()},
                intervals=st.session_state[ikey],
                channel=spectro_default,
                next_audios=next_audios,
                others=others,
                intervals_key=ikey,
                qualities=label_set["qualities"],
                names=dict(NAMES),
                suggestions=[(e["code"], e["name"], e["color"]) for e in suggestions(used)],
                submit={
                    "label": "Valider\n▶",
                    "disabled": not me,
                    "help": "Valider l'annotation" if me else _NO_ANNOTATOR,
                },
                history=history,
                comment_reset=st.session_state.get("validated", 0),
                track=track,
                default_label=default_label,
                choose_label=choose_label,
                project=projets.label(project),
                toolbox=projets.toolbox_for(project),
                gap_choices=_encoder_windows(con, _project_encoders(con, project)),
            ),
            extract,
            ikey,
            ckey,
            _comment_key(form_key),
        )
        _comments_panel(comments, t0, t1)
        intervals = st.session_state[ikey]
        channel = st.session_state[ckey]
        # Commentaire tapé dans la zone de texte du visualiseur.
        comment = (st.session_state.get(_comment_key(form_key)) or "").strip() or None

    if media is not None:
        confirmed = st.session_state.pop("confirmed_submit", None) == extract
        reasons = (
            _submit_doubts(intervals, full_history, me, bool(start_hidden))
            if submit_now and me and confirm_on("valider")
            else []
        )
        if reasons:
            st.session_state["confirm_submit"] = (extract, reasons)
        asked = st.session_state.get("confirm_submit")
        if asked and asked[0] == extract:
            _confirm_submit_dialog(*asked)
        elif (
            (submit_now or confirmed)
            and not tried
            and _save_extract(
                con,
                candidate,
                t0,
                t1,
                intervals,
                annotator,
                channel,
                comment,
                full,
                band_hz,
                bands,
                targets,
            )
        ):
            # Enregistré : ce qu'on vient de tracer n'est plus à valider. Rouvrir l'extrait le
            # montre en pointillés (son envoi), la zone de tracé repart vide.
            st.session_state.pop(ikey, None)
            _advance(con, queue, pos, nav_args, key, end)
            st.rerun()

    # ◀ ▶ grisés quand il n'y a plus rien à écouter dans ce sens ; le survol dit pourquoi.
    if all_heard:
        why = (
            "Tous les extraits de la file sont déjà écoutés par les personnes choisies dans "
            "« Pas encore écoutés par » (menu « 🔎 Filtres »). Les retirer du menu pour "
            "parcourir la file."
            if only_skip
            else "Aucun extrait de la file ne répond aux filtres de la navigation (menu "
            "« 🔎 Filtres », panneau de gauche). Les desserrer pour parcourir la file."
        )
        why_before = why_after = why
    else:
        why_before = "Rien à écouter avant celui-ci." if before == pos else None
        why_after = "Rien à écouter après celui-ci." if after == pos else None
    # Chacun une moitié de la largeur, en forme de flèche (`style.py`, `nav_prev`, `nav_next`).
    # Quitter l'extrait sans valider ce qu'on y a tracé ou écrit : une fenêtre le demande.
    unsaved = media is not None and (bool(intervals) or bool(comment))
    live_comment = _comment_key(form_key) if media is not None else ""
    nav_cols = st.columns(2, gap="small")
    nav_cols[0].button(
        "Extrait précédent",
        key="nav_prev",
        disabled=before == pos,
        on_click=_leave,
        args=(key, before, unsaved, "précédent", live_comment),
        help=why_before,
        use_container_width=True,
    )
    nav_cols[1].button(
        "Extrait suivant",
        key="nav_next",
        disabled=after == pos,
        on_click=_leave,
        args=(key, after, unsaved, "suivant", live_comment),
        help=why_after,
        use_container_width=True,
    )
    if leaving := st.session_state.get("confirm_leave"):
        if leaving[0] == key:
            _confirm_leave_dialog(*leaving)
        else:  # autre file entre-temps
            st.session_state.pop("confirm_leave", None)


# Streamlit (`kit … annotate`, et `AppTest` dans les tests) exécute ce script comme module
# `__main__`. Un simple `import kit.annotation.app` (tests de ses fonctions) ne lance donc pas
# le poste : sinon l'import ouvrait la base de la config par défaut (`data/db/blanci.sqlite`,
# c'est-à-dire le disque externe par la jonction `data/`) et réécrivait les préférences.
if __name__ == "__main__":
    main()
