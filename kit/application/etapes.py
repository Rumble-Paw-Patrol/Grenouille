"""Les pages de l'application, dans l'ordre du travail (Léonard, 07/12) : Projets, puis, pour le
projet ouvert, Données et contrôles, Annoter, Encodage, Têtes, Scores, Visualiser.

Ici : la navigation, les messages d'une page à la suivante, la page Projets (ouvrir, créer,
revenir au menu). Le contenu des étapes est dans `pages.py`, qui lit les cibles à l'import : il
n'est importé que par la page d'une étape, jamais au chargement, puisque la page Projets tourne
aussi sans projet.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

import streamlit as st
import yaml

from kit.application import projets

# Préfixe des clés de widgets et de `st.session_state` de l'application (une page incluse, comme
# le tableau des encodeurs, a le sien).
KEY = "app-"


@dataclass(frozen=True)
class Step:
    """Une page d'étape : son adresse, son titre, son icône, ce qu'elle fait, les étapes de la
    chaîne dont elle montre le plan à blanc."""

    url: str
    title: str
    icon: str
    what: str
    chain: tuple[str, ...] = ()


STEPS = (
    Step(
        "donnees", "Données et contrôles", ":material/fact_check:",
        "Déposer les enregistrements et les annotations reçues, choisir les contrôles de qualité, "
        "puis les enregistrements à écarter.",
        ("inventaire",),
    ),
    Step(
        "annoter", "Annoter", ":material/edit_note:",
        "Écouter et tracer les chants dans le poste d'annotation, ouvert dans un autre onglet. La "
        "comparaison des encodeurs et des têtes a besoin de ces annotations.",
    ),
    Step(
        "encodage", "Encodage", ":material/memory:",
        "Choisir les encodeurs, les réseaux déjà entraînés qui résument chaque fenêtre de son en "
        "une suite de nombres.",
        ("encodage",),
    ),
    Step(
        "tetes", "Têtes", ":material/model_training:",
        "Comparer les têtes, les petits classifieurs qui apprennent à reconnaître la cible dans "
        "ce que rend l'encodeur, à partir des annotations.",
        ("tetes",),
    ),
    Step(
        "scores", "Scores", ":material/insights:",
        "Choisir la tête et l'encodeur retenus, puis scorer tous les enregistrements gardés : "
        "points d'écoute classés et courbes d'activité.",
        ("scores",),
    ),
    Step(
        "visualiser", "Visualiser", ":material/monitoring:",
        "Le tableau de bord des encodeurs et des têtes du projet, en lecture seule.",
    ),
)  # fmt: skip

# Pages de la séance en cours, posées par `navigation` (pour `st.switch_page`).
_PAGES: dict[str, Any] = {}


def navigation(project: str | None) -> list | dict:
    """Pages à donner à `st.navigation` : Projets seule sans projet ; sinon Projets, puis les
    étapes du projet sous son nom, la première ouverte par défaut."""
    home = st.Page(
        page_projects, title="Projets", icon=":material/folder_open:", url_path="projets",
        default=project is None,
    )  # fmt: skip
    _PAGES.clear()
    _PAGES["projets"] = home
    if project is None:
        return [home]
    steps = []
    for k, step in enumerate(STEPS):
        page = st.Page(
            _step_page(step), title=step.title, icon=step.icon, url_path=step.url, default=k == 0
        )
        _PAGES[step.url] = page
        steps.append(page)
    return {"": [home], project: steps}


def flash(kind: str, text: str) -> None:
    """Message (`error`, `warning`, `info`, `success`) à montrer au prochain affichage : il
    survit au `st.rerun` qui suit un clic."""
    st.session_state.setdefault(KEY + "messages", []).append((kind, text))


def show_flash() -> None:
    for kind, text in st.session_state.pop(KEY + "messages", []):
        getattr(st, kind)(text)


def land(project: str | None, selected: Any) -> None:
    """Premier affichage après l'ouverture d'un projet : la page retenue par `request_restart`
    est lue (et oubliée) quelle que soit la page affichée ; si c'est la page Projets (l'onglet
    est revenu à l'adresse où il était quand on a cliqué « Ouvrir »), on passe à elle. Lue
    seulement sur la page Projets, elle y resterait et renverrait plus tard « Changer de
    projet » vers la première étape (vu le 07/12)."""
    pending = projets.pop_first_page(project)
    if pending in _PAGES and getattr(selected, "url_path", None) == "projets":
        st.switch_page(_PAGES[pending])


def sidebar(project: str | None) -> None:
    """Sous la navigation : le projet ouvert et ses cibles."""
    with st.sidebar:
        if project is None:
            st.caption("Aucun projet ouvert.")
            return
        try:
            targets = projets.read_targets_text(projets.detecteurs.detector_dir())
        except (OSError, ValueError) as error:
            targets = [f"cibles illisibles : {error}"]
        st.caption(f"Projet ouvert : **{project}** · " + ", ".join(targets))
        if st.button("Changer de projet", key=KEY + "changer", icon=":material/swap_horiz:"):
            st.switch_page(_PAGES["projets"])


# --- Projets -------------------------------------------------------------------------------------

# Recharge l'onglet quand le serveur relancé sur un autre projet répond : vu le 07/12 (Streamlit
# 1.59), l'onglet se reconnecte seul au nouveau serveur mais garde l'ancienne page sans relancer
# le script. Le script attend d'abord que le serveur tombe (`/_stcore/health` en échec), puis
# qu'il réponde à nouveau, et recharge la page. Exécuté dans la page (`window.parent`) : le cadre
# du composant peut disparaître entre-temps.
RELOAD_WHEN_BACK = """<script>
(() => {
  const w = window.parent;
  if (w.__kitReload) return;
  w.__kitReload = true;
  const url = w.location.origin + "/_stcore/health";
  let down = false;
  const poll = () => w.fetch(url, {cache: "no-store"})
    .then(r => { if (!r.ok) throw new Error(); if (down) w.location.reload();
                 else w.setTimeout(poll, 400); })
    .catch(() => { down = true; w.setTimeout(poll, 400); });
  poll();
})();
</script>"""


def _script(html: str) -> None:
    """Script injecté dans un cadre invisible, comme le poste (`st.iframe` des Streamlit
    récents, `components.html` avant)."""
    if hasattr(st, "iframe"):
        st.iframe(html, height=1)
    else:
        import streamlit.components.v1 as components

        components.html(html, height=0)


def restarting() -> bool:
    """Pendant la relance du serveur (« Ouvrir » un autre projet, rouvrir celui-ci) : l'annonce, et
    le script qui recharge l'onglet. Rend True : la page n'a rien d'autre à dessiner."""
    name = st.session_state.get(KEY + "restarting")
    if not name:
        return False
    st.info(
        f"Ouverture de {name}… La page se recharge seule dans quelques secondes "
        "(l'application redémarre sur ce projet)."
    )
    _script(RELOAD_WHEN_BACK)
    return True


def restart(name: str, page: str) -> None:
    """Relance le serveur sur le projet `name`, ouvert à la page d'adresse `page` ; `restarting`
    l'annonce au prochain affichage."""
    projets.request_restart(name, first_page=page)
    st.session_state[KEY + "restarting"] = name


def _open(name: str, current: str | None) -> None:
    """Ouvre le projet `name` : le projet courant, on passe à sa première étape ; un autre, le
    serveur est relancé sur lui (superviseur)."""
    if name == current:
        st.switch_page(_PAGES[STEPS[0].url])
    if not projets.supervised():
        flash(
            "error",
            "Application lancée sans son superviseur : pour ouvrir un autre projet, la fermer et "
            "la relancer par Application.cmd (ou python -m kit.application --projet "
            f"{name}).",
        )
        return
    restart(name, STEPS[0].url)


def _project_card(project: projets.Project, current: str | None) -> None:
    with st.container(border=True):
        left, right = st.columns([4, 1], vertical_alignment="center")
        with left:
            mark = " · ouvert" if project.name == current else ""
            st.markdown(f"**{project.name}**{mark}")
            st.caption(", ".join(project.targets) or "cibles inconnues")
            if project.problem:
                st.warning(project.problem)
            else:
                base = "base présente" if project.has_database else "pas encore de base"
                last = (
                    f"dernière étape : {project.last_step}, le {project.last_when}"
                    if project.last_step
                    else "chaîne jamais lancée"
                )
                st.caption(f"{base} · {last}")
        with right:
            label = "Continuer" if project.name == current else "Ouvrir"
            if st.button(label, key=f"{KEY}open-{project.name}", use_container_width=True):
                _open(project.name, current)
                st.rerun()


def _creation_form(names: list[str]) -> None:
    with st.expander("Créer un projet", icon=":material/add:"):
        # Hors du formulaire : le choisir redessine la page, et remplit le décalage horaire.
        model = st.selectbox(
            "Partir des réglages de", ["(aucun : réglages génériques)", *names],
            help="Les réglages d'un projet proche (heure du site, contrôles, têtes), "
            "recopiés ; jamais ses données.",
        )  # fmt: skip
        source = None if model.startswith("(") else model
        start = projets.model_offset(source) if source else None
        if start is not None and not projets.offset_in_bounds(start):
            st.warning(
                f"Le décalage horaire écrit dans {source} ({start:g} h) n'existe pas : donner "
                "celui du site ci-dessous, et corriger le detecteur.yaml de ce projet."
            )
            start = None
        with st.form(KEY + "creation", border=False):
            name = st.text_input("Nom du projet (celui de son dossier)", placeholder="Surinamensis")
            espece = st.text_input("Cible : nom scientifique", placeholder="Genre espèce")
            code = st.text_input("Code de la cible (choisi une fois pour toutes)",
                                 placeholder="vide : tiré du nom (genre_espece)")  # fmt: skip
            low, high = projets.OFFSET_BOUNDS
            offset = st.number_input(
                "Décalage horaire du site : heure locale moins UTC, en heures",
                min_value=low, max_value=high, step=1.0, format="%g",
                value=start,
                placeholder="obligatoire : -3 en Guyane, 0 pour un site à l'heure UTC",
                key=f"{KEY}creation-offset-{source or ''}",
                help="Les heures et les jours locaux en dépendent (courbes d'activité, heures de "
                "pic). C'est l'heure du site, pas le réglage de l'enregistreur.",
            )  # fmt: skip
            sent = st.form_submit_button("Créer et ouvrir")
        if not sent:
            return
        if not (name.strip() and espece.strip()):
            st.error("Le nom du projet et l'espèce sont nécessaires (le code peut rester vide).")
            return
        try:
            folder, warnings = projets.create_project(name, espece, code, source, offset)
        except (ValueError, OSError) as error:
            st.error(str(error))
            return
        if warnings:
            # Réglages du modèle à revoir : le dire avant d'ouvrir, le redémarrage l'effacerait.
            lines = "\n".join(f"- {line}" for line in warnings)
            flash(
                "warning",
                f"Projet créé : {folder}. À revoir dans son detecteur.yaml avant "
                "l'inventaire (page « Données et contrôles ») :\n\n"
                f"{lines}\n\nPuis « Ouvrir » sur sa carte.",
            )
        else:
            _open(folder.name, projets.process_project())
        st.rerun()


def page_projects() -> None:
    """Le menu des projets : ouvrir l'un d'eux, en créer un."""
    current = projets.process_project()
    st.title("Projets")
    if restarting():
        return
    show_flash()
    st.caption(
        "Un projet est un détecteur : un dossier de detecteurs/, avec ses cibles, ses réglages "
        "(detecteur.yaml), ses enregistrements et ses données."
    )
    found = projets.projects()
    for project in found:
        _project_card(project, current)
    _creation_form([p.name for p in found])


# --- Étapes ----------------------------------------------------------------------------------


def _step_page(step: Step) -> Callable[[], None]:
    """La page de l'étape, dessinée par `pages.show` (importé ici : il lit les cibles). Des cibles
    refusées par le kit (YAML illisible, clé inconnue, code en double, fichier mal formé) sont
    dites, sans trace ; Python ne garde pas un import échoué : le fichier corrigé, recharger la
    page suffit."""

    def refused(error: Exception) -> None:
        st.title(step.title)
        problem = projets.targets_problem(projets.detecteurs.detector_dir(), error)
        st.error(f"{problem}\n\nCorriger le fichier, puis recharger la page.")

    def page() -> None:
        # Les cibles d'abord, seules : une AttributeError y vient d'un fichier mal formé ; venue
        # d'un autre module, ce serait un défaut du kit, à ne pas mettre sur le compte du fichier.
        try:
            from kit.inputs import labels  # noqa: F401
        except (OSError, ValueError, AttributeError, TypeError, yaml.YAMLError) as error:
            refused(error)
            return
        # Le `try` s'arrête à l'import : `show` lève des exceptions de contrôle de Streamlit.
        try:
            from kit.application.pages import show
        except (OSError, ValueError, yaml.YAMLError) as error:
            refused(error)
            return
        show(step)

    page.__name__ = f"page_{step.url}"
    return page
