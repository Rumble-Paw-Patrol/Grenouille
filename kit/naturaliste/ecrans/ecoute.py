"""Écran « Écoute ». Paramètres de l'adresse, tous facultatifs :
- `point` : le point d'écoute ; sans lui, tout le projet ;
- `objectif` : un de `ecoute.OBJECTIFS` ; sans lui, on choisit ;
- `enregistrement` : écouter celui-là, en entier, sans file.

La file se prépare une fois et reste dans la session : redemander la vue après chaque réponse
relirait tout le projet. La carte se refait au retour. Rien de ce que le modèle pense ne se montre
avant la réponse."""

from __future__ import annotations

import math
import time
from collections import Counter
from html import escape
from typing import Any

import pandas as pd
import streamlit as st

from kit.naturaliste import (
    composants,
    contexte,
    donnees,
    ecoute,
    lecteur,
    preferences,
    textes,
)
from kit.naturaliste.erreurs import ErreurClaire
from kit.naturaliste.projet import lire_garde

ETAT, PERSONNE, DEJA_JOUE = "nat_ecoute", "nat_personne", "nat_deja_joue"
REPONDUS = "nat_repondus"  # enregistrements où l'on a répondu pendant cette session
MOTS = {"entendu": "Entendu", "rien": "Rien", "pas_sur": "Pas sûr"}
RIEN_DE_SUITE = 10
PRESENCE = ("confirmer", "mieux")  # on y cherche une première présence
AUTOUR = 416  # ce qui entoure le spectrogramme, en hauteur, avec une rangée de réponses
# Une touche ou un clic doublés ne répondent pas au passage suivant. Les boutons restent gris ce
# temps-là (`_prets`) : une réponse n'est jamais ignorée sans le montrer.
DELAI_S = 0.6
OBJECTIFS = {
    "confirmer": ("", ""),
    "mieux": ("Écouter les mieux notés, sans détection", ""),
    "aider": ("Aider le modèle", "Les passages où le modèle hésite."),
    "hasard": (
        "Vérifier au hasard",
        "Des enregistrements tirés au sort parmi ceux où le modèle ne signale rien. Le seul moyen "
        "d'estimer ce qu'il rate.",
    ),
    "douteux": ("Réécouter les écoutes incertaines", "Celles où la réponse était « Pas sûr »."),
    "confirmes": ("Écouter les passages confirmés", "Là où une présence a déjà été entendue."),
    "parcourir": ("Écouter quelques enregistrements", "Tirés au sort, joués en entier."),
}


def afficher() -> None:
    point = contexte.parametre("point")
    objectif = contexte.parametre("objectif")
    enregistrement = contexte.parametre("enregistrement")
    with composants.page_large(), st.container(gap="small"):  # tient à 640 px de haut
        if enregistrement:
            _un_seul(point, enregistrement)
        elif objectif in ecoute.OBJECTIFS:
            _guidee(point, objectif)
        else:
            _choisir(point)


# --- Choisir ce qu'on écoute ----------------------------------------------------------------------


def _nom(vue: donnees.Vue, point: str | None) -> str | None:
    p = vue.point(point)
    return None if p is None else textes.nom_point(p)


def _origine() -> str:
    """D'où l'on vient : `carte`, `modeles`, sinon la fiche du point (`point`)."""
    origine = st.session_state.get("nat_origine")
    return origine if origine in ("carte", "modeles") else "point"


def _retour(point: str | None, nom: str | None) -> None:
    if _origine() == "modeles":
        composants.retour("modeles", "Modèles")
    elif point and nom and _origine() == "point":
        composants.retour("point", nom, point=point)
    else:
        composants.retour("carte", "Carte")


def _perdu(point: str | None, nom: str | None) -> bool:
    """Le point de l'adresse n'existe plus."""
    if not point or nom:
        return False
    composants.retour("carte", "Carte")
    composants.titre("Ce point n'existe plus", "Choisissez-le de nouveau sur la carte.")
    return True


def _choisir(point: str | None) -> None:
    vue = contexte.vue()
    nom = _nom(vue, point)
    if _perdu(point, nom):
        return
    _retour(point, nom)
    composants.titre("Que voulez-vous écouter ?", None if nom else "Tout le projet")
    composants.choix_cible()
    if vue.garde.scores_masques:
        composants.texte(vue.garde.raison or "", "second")
        return
    analyse = vue.points if point is None else vue.points[vue.points["id"] == point]
    if vue.modele is None or not analyse["n_analyses"].sum():
        if (analyse["n_utilisables"] == 0).all():
            composants.texte(_rien_d_ouvert(analyse), "second")
            return
        composants.texte("Aucun enregistrement n'est encore analysé ici.", "second")
        with _lignes():
            _proposer("parcourir", point, conseillee=True)
            if ecoute.incertaines(vue, point):
                _proposer("douteux", point)
        return
    tirage = ecoute.tirage_en_cours(vue, point)
    en_cours = tirage if tirage and not tirage.fini else None
    with _lignes():
        _proposer("confirmer", point, textes.action_ecoute(analyse), conseillee=True)
        if ecoute.incertaines(vue, point) and analyse["n_detections"].sum():
            _proposer("douteux", point)
        if point is not None and ecoute.a_confirmes(vue, point):
            _proposer("confirmes", point)
        if vue.modele.seuil is not None:
            _proposer("aider", point)
        if en_cours:
            fait = en_cours.total - len(en_cours.a_ecouter)
            _proposer("hasard", point, "Reprendre la vérification au hasard",
                      f"{fait} sur {en_cours.total} écoutés.")  # fmt: skip
    if vue.projet.lecture_seule:
        return
    if en_cours:
        if st.button(
            "Abandonner ce tirage",
            key="nat_abandonner",
            type="tertiary",
            help="Vos réponses restent. Vous pourrez faire un autre tirage.",
        ):
            ecoute.abandonner(vue.projet, en_cours)
            st.rerun()
        return
    composants.titre(*OBJECTIFS["hasard"], niveau=3)
    _combien(vue, point)
    if tirage:
        _dire_bilan(tirage, point)


def _rien_d_ouvert(points: Any) -> str:
    if points["n_reserves"].sum():
        return "Les enregistrements d'ici servent à évaluer le modèle : ils ne s'écoutent pas."
    return "Aucun enregistrement ne peut être écouté ici."


def _lignes() -> Any:
    return st.container(gap=None, key="nat_lignes_ecoutes")


def _proposer(
    objectif: str, point: str | None, nom: str | None = None, phrase: str | None = None,
    conseillee: bool = False,
) -> None:  # fmt: skip
    """Une écoute possible : toute sa ligne se clique. `conseillee` : la première, en vert."""
    nom, phrase = nom or OBJECTIFS[objectif][0], phrase or OBJECTIFS[objectif][1]
    if objectif == "aider" and contexte.projet().lecture_seule:  # aucune réponse n'y est gardée
        nom, phrase = "Passages où le modèle hésite", ""
    suite = f" :small[{textes.typo(phrase)}]" if phrase else ""
    if st.button(f"{textes.typo(nom)}{suite}", key=f"nat_objectif_{objectif}", width="stretch",
                 type="primary" if conseillee else "tertiary",
                 icon=":material/chevron_right:", icon_position="right"):  # fmt: skip
        contexte.aller("ecoute", point=point, objectif=objectif)


def _tirer_d_abord(vue: donnees.Vue, point: str | None) -> None:
    """On a demandé une vérification au hasard : il ne reste qu'à dire combien."""
    nom = _nom(vue, point)
    _retour(point, nom)
    composants.titre(*OBJECTIFS["hasard"])
    composants.choix_cible()
    composants.texte(f"Dans {nom}." if nom else "Dans tout le projet.", "second")
    if vue.projet.lecture_seule:
        composants.texte("Un projet en lecture seule ne garde pas de tirage.")
        return
    _combien(vue, point)


def _combien(vue: donnees.Vue, point: str | None) -> None:
    """Le nombre d'enregistrements à tirer ; en choisir un lance le tirage."""
    if raison := ecoute.hasard_possible(vue, point):
        composants.texte(raison, "second")
        return
    rec = vue.enregistrements if point is None else vue.du_point(point)
    typique = float(rec["duree_s"].median())
    choix = [n for n in ecoute.EFFECTIFS if n <= ecoute.tirables(vue, point)]
    with st.container(horizontal=True, gap="small"):
        for n in choix:
            # À la minute, pour toutes : des arrondis différents ne se comparaient pas.
            mots = f"{n} enregistrements, {textes.duree(60 * math.ceil(n * typique / 60))}"
            if st.button(textes.typo(mots), key=f"nat_hasard_{n}"):
                ecoute.tirer(vue, point, n)
                contexte.aller("ecoute", point=point, objectif="hasard")
    composants.texte("Plus vous en écoutez, plus l'estimation est précise. Il faut aller au bout ; "
                     "vous pouvez vous arrêter et reprendre.", "petit")  # fmt: skip


# --- Préparer la file -----------------------------------------------------------------------------


def _oublier() -> None:
    st.session_state.pop(ETAT, None)


def _session(cle: list[Any]) -> dict[str, Any] | None:
    etat = st.session_state.get(ETAT)
    return etat if etat and etat["cle"] == cle else None


def _cle(*parties: Any) -> list[Any]:
    return [str(contexte.projet().dossier), contexte.cible(), *parties]


def _ouvrir(cle: list[Any], vue: donnees.Vue, point: str | None, objectif: str,
            file: list[dict[str, Any]], **suite: Any) -> dict[str, Any]:  # fmt: skip
    etat = {
        "cle": cle, "point": point, "nom": _nom(vue, point), "objectif": objectif, "file": file,
        "noms": {p["id"]: textes.nom_point(p) for _, p in vue.points.iterrows()},
        "encodeur": vue.modele.encodeur if vue.modele else None, "modele": vue.modele,
        "i": 0, "faites": {}, "extraits": {}, "derniere": None, "a_dater": [], "reponses": {},
        "moments": {}, "groupe": 0, "partielles": {}, "vues": 0,
        "tour": 0, "vu": None, "pause": None, "corrige": None,
        "rien_depuis": 0, "passes": [], "total": len(file), "avant": 0, "actuelle": {},
        "deja_entendu": point is not None and vue.point(point)["etat"] == "confirmee", **suite,
    }  # fmt: skip
    st.session_state[ETAT] = etat
    if point:  # la carte se rouvrira sur le dernier point écouté
        st.session_state["nat_choix"] = (point,)
    return etat


def _guidee(point: str | None, objectif: str) -> None:
    cle = _cle(point, objectif)
    etat = _session(cle)
    if etat is None:
        vue = contexte.vue()
        if _perdu(point, _nom(vue, point)):
            return
        if vue.garde.scores_masques:
            _retour(point, _nom(vue, point))
            composants.texte(vue.garde.raison or "")
            return
        ici = vue.points if point is None else vue.points[vue.points["id"] == point]
        if (ici["n_utilisables"] == 0).all():
            _retour(point, _nom(vue, point))
            composants.titre("Rien à écouter", _rien_d_ouvert(ici))
            return
        if objectif == "hasard" and ecoute.tirage_en_cours(vue, point) is None:
            _tirer_d_abord(vue, point)  # sans changer l'adresse, pour « Retour »
            return
        if objectif == "confirmer" and point is None and (
            suivants := ecoute.points_suivants(vue, contexte.passes())
        ):  # fmt: skip
            contexte.aller("ecoute", point=suivants[0], objectif=objectif)
        file = ecoute.file(vue, objectif, point).to_dict("records")
        suite: dict[str, Any] = {}
        if objectif == "hasard" and (tirage := ecoute.tirage_en_cours(vue, point)):
            suite = {"total": tirage.total, "avant": tirage.total - len(file)}
        if objectif in PRESENCE:  # d'avance : à la pause, relire le projet prendrait du temps
            affiches = st.session_state.get("nat_affiches")
            tous = [s for s in ecoute.points_suivants(vue) if not affiches or s in affiches]
            deja = {point, *contexte.passes()}
            suite = {"suivants": [s for s in tous if s not in deja], "serie": tous}
        etat = _ouvrir(cle, vue, point, objectif, file, **suite)
    fini = etat["i"] >= len(etat["file"])
    if point and objectif in PRESENCE and (etat["pause"] or fini or _au_bout(etat)):
        if point not in contexte.passes():
            contexte.passes().append(point)
    if etat["pause"]:
        _pause(etat)
    elif etat["i"] >= len(etat["file"]):
        _fin(etat)
    else:
        _ecouter(etat)


def _au_bout(etat: dict[str, Any]) -> bool:
    """Le dernier passage d'une file qu'on feuillette sans répondre."""
    return contexte.projet().lecture_seule and etat["i"] + 1 >= len(etat["file"])


def _un_seul(point: str | None, enregistrement: str) -> None:
    cle = _cle(point, "libre", enregistrement)
    etat = _session(cle)
    if etat is None:
        vue = contexte.vue()
        try:
            passage = ecoute.un_enregistrement(vue, enregistrement)
        except ErreurClaire as e:  # réservé à l'évaluation
            _retour(point, _nom(vue, point))
            composants.titre(e.quoi, e.que_faire)
            return
        if passage is None:
            composants.retour("carte", "Carte")
            composants.titre("Cet enregistrement n'est plus dans le projet")
            return
        # Le point de l'adresse peut mentir : celui de l'enregistrement fait foi.
        etat = _ouvrir(cle, vue, passage["point"], "libre", [passage])
    _ecouter(etat)


# --- Écouter et répondre --------------------------------------------------------------------------


@st.cache_data(show_spinner=False, max_entries=6)
def _son(dossier: str, enregistrement: str, debut_s: float, fin_s: float, cibles: tuple[str, ...],
         encodeur: str | None) -> ecoute.Son:  # fmt: skip
    return ecoute.son(contexte.projet(), enregistrement, debut_s, fin_s, cibles, encodeur)


def _minutes(s: float) -> str:
    return f"{int(s) // 60:02d}:{int(s) % 60:02d}"


def _rangees(n_cibles: int) -> int:
    """Rangées de réponses : une par cible jusqu'à trois, puis deux cibles par rangée."""
    return n_cibles if n_cibles <= 3 else (n_cibles + 1) // 2


def _place(n_cibles: int) -> None:
    """Ce qui entoure le spectrogramme en hauteur. Il se fait plus petit pour que tout tienne sans
    défiler. Et les boutons de réponse, gris le temps de `DELAI_S` à chaque nouveau passage : deux
    animations égales, car une même animation ne repart pas sur un élément réemployé."""
    autour = AUTOUR + 56 * (_rangees(n_cibles) - 1)
    gris = "".join(
        f"@keyframes nat-pret-{k} {{0%,99% {{opacity:.45;pointer-events:none}}}}"
        f".st-key-nat_prets_{k} {{animation:nat-pret-{k} {DELAI_S}s}}" for k in (0, 1)
    )  # fmt: skip
    # Plus serré que les autres pages : la réponse précédente, tout en bas, se corrige sans défiler.
    serre = (
        "[data-testid='stMainBlockContainer'] {padding:72px 32px 8px}"
        "[data-testid='stMainBlockContainer'] [data-testid='stVerticalBlock'] {gap:8px}"
        ".nat-filet {margin:0}"
    )
    st.html(f"<style>:root {{--nat-autour:{autour}px}}{serre}{gris}</style>")


def _sans_question(etat: dict[str, Any]) -> bool:
    """On écoute sans rien demander : un projet en lecture seule, ou des passages déjà confirmés
    dont on ne corrige pas la réponse."""
    return contexte.projet().lecture_seule or (
        etat["objectif"] == "confirmes" and etat["corrige"] is None)  # fmt: skip


def _cherchees(etat: dict[str, Any], p: dict[str, Any]) -> tuple[str, ...]:
    """Les cibles que cherche l'écran : celle dont on demande le moment ; celles du groupe en cours
    (`ecoute.groupes`) quand on répond ; sinon celle de la carte. Vide : aucune ne peut être dans
    cet enregistrement, trop aiguë pour lui."""
    if etat["a_dater"]:
        return (etat["a_dater"][0],)
    if _sans_question(etat):
        return tuple({contexte.cible()} - set(p["sans"]))
    groupes = ecoute.groupes(contexte.projet(), p["sans"])
    return groupes[etat["groupe"]] if groupes else ()


def _ecouter(etat: dict[str, Any]) -> None:
    projet, p = contexte.projet(), etat["file"][etat["i"]]
    libre = etat["objectif"] == "libre"
    try:
        lire_garde(projet).verifier(p["id"])  # à chaque affichage : le son peut être en mémoire
    except ErreurClaire as e:
        _retour(etat["point"], etat["nom"])
        composants.titre(e.quoi, e.que_faire)
        return
    p.setdefault("sans", ecoute.impossibles(projet, p["id"]))
    if not (cherchees := _cherchees(etat, p)):
        _retour(etat["point"], etat["nom"])
        composants.titre("Ce son ne peut pas s'entendre ici",
                         f"{textes.majuscule(textes.TROP_AIGU)}.")  # fmt: skip
        _enregistrement_suivant(etat, p)
        return
    sans_question = _sans_question(etat)
    confirmes = etat["objectif"] == "confirmes" and etat["corrige"] is None
    if not sans_question and not _qui(projet, etat):
        return
    _place(len(cherchees))
    _entete(etat, p)
    a_dater = etat["a_dater"][0] if etat["a_dater"] else None
    entier = p["fin_s"] - p["debut_s"] >= (p["duree_s"] or 0) - 0.05
    deja = None
    if confirmes and pd.notna(p["propose_debut_s"]):
        deja = ecoute.derniere(projet, p["id"], p["propose_debut_s"], p["propose_fin_s"])
    elif confirmes or libre and etat["corrige"] is None:
        deja = ecoute.derniere(projet, p["id"], p["debut_s"], p["fin_s"])
    try:
        son = _son(str(projet.dossier), p["id"], p["debut_s"], p["fin_s"], cherchees,
                   etat["encodeur"])  # fmt: skip
    except ErreurClaire as e:
        composants.erreur(e)
        with st.container(horizontal=True):
            st.button("Réessayer", key="nat_son_reessayer")
            if not libre and st.button("Passer", key="nat_son_passer"):
                _passer(etat)
            if etat["objectif"] == "hasard" and e.quoi != ecoute.INTROUVABLE \
                    and st.button("Laisser de côté : son illisible", key="nat_son_ecarter",
                                  type="tertiary"):  # fmt: skip
                ecoute.laisser_de_cote(projet, p["id"])
                etat["file"].pop(etat["i"])
                etat["avant"] += 1
                st.rerun()
        return
    reperes = []
    if libre and etat["modele"] is not None:
        t = donnees.passages(projet, etat["modele"], p["id"])
        reperes = [(a, min(b, son.fin_s)) for a, b, s in
                   zip(t["debut_s"], t["fin_s"], t["signale"], strict=True)
                   if s and a >= son.debut_s and a < son.fin_s]  # fmt: skip
    if confirmes and pd.notna(p["propose_debut_s"]):
        reperes = [(max(p["propose_debut_s"], son.debut_s), min(p["propose_fin_s"], son.fin_s))]
    propose = _moment_propose(etat, p, a_dater, reperes, son) if a_dater else None
    marque = f"{p['id']}-{p['debut_s']}-{p['fin_s']}-{son.ralenti}"
    demarrer, joue = st.session_state.get(DEJA_JOUE, False), lecteur.joue(marque)
    question = not (sans_question or deja or a_dater)
    attend = question and not joue and not demarrer
    aides = []
    consigne = "Écoutez jusqu'au bout pour répondre « Rien »."
    if not question or lecteur.tout_joue(marque):
        consigne = ""
    if son.ralenti > 1:
        aides.append(f"Trop aigu pour l'oreille : joué {son.ralenti} fois plus lentement.")
    elif confirmes and reperes:
        aides.append("Trait vert : le moment entendu.")
    elif reperes:
        aides.append("Tirets gris : passages signalés par le modèle.")
    elif p["sans"] and not sans_question:
        noms = ", ".join(projet.cible(c).nom for c in p["sans"])
        aides.append(f"{textes.majuscule(noms)} : trop aigu pour cet enregistreur.")
    passage = f"{p['id']}-{p['debut_s']}-{p['fin_s']}-{etat['i']}-{etat['corrige'] or 0}"
    moment = lecteur.afficher(
        son, passage, etape=f"{a_dater}-{etat['tour']}" if a_dater else None, propose=propose,
        reperes=reperes, signale=not confirmes, demarrer=demarrer,
        aide=textes.typo(" ".join(aides)), vue="|".join(cherchees),
        marque="" if sans_question else marque, attend=attend,
        lancer=textes.typo("Lancez le son pour pouvoir répondre."), consigne=textes.typo(consigne),
    )  # fmt: skip
    joue = joue or lecteur.joue(marque)
    if etat["vu"] != (montre := f"{passage}-{etat['groupe']}"):
        etat["vu"], etat["vu_a"], etat["vues"] = montre, time.monotonic(), etat["vues"] + 1
    st.session_state[DEJA_JOUE] = True  # le navigateur laisse ensuite les sons partir seuls
    if sans_question:
        if deja is not None:
            _deja(etat, p, deja)
        _dire_ancienne(etat)
        if not libre:
            _feuilleter(etat)
        else:
            with st.container(horizontal=True, horizontal_alignment="center", gap="medium"):
                _suite(p)
                _enregistrement_suivant(etat, p)
        return
    try:
        if a_dater:
            _dater(etat, p, a_dater, moment, son)
        elif deja is not None:
            _deja(etat, p, deja)
            with st.container(horizontal=True, gap="medium"):
                _suite(p)
                _enregistrement_suivant(etat, p, principal=True)
        else:
            _repondre(etat, p, entier, joue, lecteur.tout_joue(marque))
    except ErreurClaire as e:  # la réponse reste à l'écran : on n'avance pas
        composants.erreur(e)
    _pied(etat)


def _moment_propose(
    etat: dict[str, Any], p: dict[str, Any], code: str,
    signales: list[tuple[float, float]], son: ecoute.Son,
) -> tuple[float, float] | None:  # fmt: skip
    """Le moment déjà donné quand on corrige ; sinon le passage que le modèle note le mieux.
    `signales` : ceux de l'enregistrement ouvert depuis la fiche, le mieux noté d'abord."""
    moment = None
    if etat["corrige"] is not None:
        avant = ecoute.derniere(contexte.projet(), p["id"], p["debut_s"], p["fin_s"])
        moment = avant and avant.moments.get(code)
    if moment is None and code == contexte.cible():
        if pd.notna(p["propose_debut_s"]):
            moment = (p["propose_debut_s"], p["propose_fin_s"])
        elif signales:
            moment = signales[0]
    if moment is None:
        return None
    a, b = max(moment[0], son.debut_s), min(moment[1], son.fin_s)
    return (a, b) if b > a else None


def _entete(etat: dict[str, Any], p: dict[str, Any]) -> None:
    gauche, droite = st.columns([4, 1], vertical_alignment="center")
    with gauche:
        _retour(etat["point"], etat["nom"])
    if etat["objectif"] != "libre":
        rang = etat["avant"] + etat["i"] + 1
        droite.html(f'<p class="nat-second" style="text-align:right">{rang} sur '
                    f"{etat['total']}</p>")  # fmt: skip
    projet = contexte.projet()
    cibles = [projet.cible(c) for c in _cherchees(etat, p)]
    if etat["a_dater"]:
        question = "À quel moment ?"
        if len(projet.cibles) > 1:
            nom = contexte.projet().cible(etat["a_dater"][0]).nom
            question = f"{textes.majuscule(nom)} : à quel moment ?"
    elif _sans_question(etat):
        question = textes.majuscule(cibles[0].nom)
    elif len(cibles) > 1:
        question = "Qu'entendez-vous ?"
    else:
        question = f"{textes.majuscule(cibles[0].nom)} : l'entendez-vous ?"
    quand = textes.majuscule(textes.moment(p["debut_local"]))
    if p["fin_s"] - p["debut_s"] >= (p["duree_s"] or 0) - 0.05:
        ou = f"enregistrement entier, {textes.duree(p['fin_s'] - p['debut_s'])}"
    else:
        ou = f"passage de {_minutes(p['debut_s'])} à {_minutes(p['fin_s'])}"
        if p["duree_s"] and p["duree_s"] > ecoute.LIMITE_S:  # ce qu'il reste à écouter se voit
            ou += f", sur {textes.duree(p['duree_s'])}"
    retour_au_point = etat["point"] and _origine() == "point"  # son nom est déjà en haut
    lieu = "" if retour_au_point else f"{etat['noms'].get(p['point'], '')} · "
    sous = f"{lieu}{quand}, {ou} · {p['fichier']}"
    if etat["corrige"] is not None and not etat["a_dater"]:  # sur la même ligne : rien ne bouge
        sous += f". Réponse actuelle : {_mots(etat['actuelle'])}."
    elif p.get("pas_sur", 0) > 0 and not etat["a_dater"]:
        sous += f". Réponse actuelle : {MOTS['pas_sur']}."
    composants.titre(question, sous)


def _qui(projet: Any, etat: dict[str, Any]) -> bool:
    """Le nom de la personne, demandé une fois par session."""
    if st.session_state.get(PERSONNE):
        return True
    _retour(etat["point"], etat["nom"])
    composants.titre("Qui écoute ?", "Votre nom reste avec vos réponses.")
    derniere = ecoute.derniere_personne(projet)
    connus = list(dict.fromkeys(n for n in (derniere, *preferences.personnes()) if n))
    choisi = None
    if connus and not etat.get("autre_nom"):
        with st.container(horizontal=True, vertical_alignment="center", gap="medium"):
            if st.button(f"Continuer avec {textes.litteral(connus[0])}", key="nat_qui_0",
                         type="primary"):  # fmt: skip
                choisi = connus[0]
            if st.button("Un autre nom", key="nat_qui_autre", type="tertiary"):
                etat["autre_nom"] = True
                st.rerun()
        composants.donner_la_main("qui")
    else:
        if connus[1:]:
            with st.container(horizontal=True, gap="small"):
                for i, nom in enumerate(connus[1:], 1):
                    if st.button(textes.litteral(nom), key=f"nat_qui_{i}"):
                        choisi = nom
        with st.form("nat_qui", border=False, width=360):
            nom = st.text_input("Votre nom", key="nat_qui_nom", max_chars=60)
            if st.form_submit_button("Commencer", type="primary"):
                choisi = nom
                if not nom.strip():
                    composants.texte("Écrivez votre nom.", "erreur")
        composants.donner_la_main("quel nom", ".st-key-nat_qui_nom input")
    if choisi and choisi.strip():
        st.session_state[PERSONNE] = " ".join(choisi.split())
        ecoute.retenir_personne(projet, st.session_state[PERSONNE])
        st.rerun()
    return False


def _mot(texte: str) -> None:
    """Un texte gris dans une rangée, pas plus large que ses mots."""
    st.html(f'<p class="nat-second">{escape(textes.typo(texte))}</p>', width="content")


def _trop_vite(etat: dict[str, Any]) -> bool:
    return time.monotonic() - etat["vu_a"] < DELAI_S


def _repondre(
    etat: dict[str, Any], p: dict[str, Any], entier: bool, joue: bool, tout: bool
) -> None:
    """`joue` : le son a été lancé ; d'ici là, rien ne se répond. `tout` : il a été joué du début à
    la fin ; d'ici là, pas de « Rien », qui vaut une absence sur toute la durée."""
    projet = contexte.projet()
    cibles = tuple(projet.cible(c) for c in _cherchees(etat, p))
    cle = f"{etat['i']}_{etat['tour']}"
    actuelle = etat["actuelle"] if etat["corrige"] is not None else {}
    if len(cibles) == 1:
        with st.container(horizontal=True, horizontal_alignment="center", gap="medium",
                          key=f"nat_prets_{etat['vues'] % 2}"):  # fmt: skip
            for touche, (code, mot) in enumerate(MOTS.items(), 1):
                genre = "primary" if actuelle.get(cibles[0].code) == code else "secondary"
                if st.button(mot, key=f"nat_{code}_{cle}", shortcut=str(touche), type=genre,
                             width=180, disabled=not (tout if code == "rien" else joue)
                             ) and not _trop_vite(etat):  # fmt: skip
                    _recevoir(etat, p, {cibles[0].code: code})
        composants.script(CLAVIER, "rangees")
        rangee = st.container(horizontal=True, horizontal_alignment="center", gap="medium")
    else:
        rangee = _repondre_plusieurs(etat, p, cibles, cle, actuelle, joue, tout)
    with rangee:
        if etat["corrige"] is not None:
            if st.button("Annuler", key="nat_annuler", type="tertiary"):
                _finir_correction(etat)
            return
        # Un long enregistrement se poursuit de lui-même : c'est lui qu'on quitte, pas le passage.
        passer = "Autre enregistrement" if etat["objectif"] == "parcourir" and not entier \
            else "Passer"  # fmt: skip
        if etat["objectif"] != "libre" and st.button(passer, key=f"nat_passer_{cle}",
                                                     type="tertiary"):  # fmt: skip
            _passer(etat)
        if st.button("Écouter un exemple", key="nat_exemple_son", type="tertiary"):
            _exemple(etat, p)
        if etat["objectif"] == "libre":
            _suite(p)
            _enregistrement_suivant(etat, p)
        if etat["objectif"] in ("libre", "parcourir"):
            return
        a, b = ecoute.entier(contexte.projet(), p["debut_s"], p["fin_s"], p["duree_s"])
        if not entier and (a, b) != (p["debut_s"], p["fin_s"]) and st.button(
            textes.typo("Écouter l'enregistrement entier" if b - a >= p["duree_s"] - 0.05 else
                        "Écouter plus longtemps"), key=f"nat_entier_{cle}", type="tertiary",
        ):  # fmt: skip
            p["debut_s"], p["fin_s"] = a, b
            st.rerun()


@st.dialog("Exemple", width="large")
def _exemple(etat: dict[str, Any], p: dict[str, Any]) -> None:
    """Le son cherché, tel qu'on l'a déjà entendu dans ce projet, sans quitter le passage."""
    projet, vue = contexte.projet(), contexte.vue()
    for code in _cherchees(etat, p):
        cible = projet.cible(code)
        nom = textes.majuscule(cible.nom)
        entendus = {p["id"], *st.session_state.get(REPONDUS, ())}
        x = ecoute.exemple(vue, code, entendus, st.session_state[PERSONNE])
        if x is None and ecoute.exemple(vue, code, [p["id"]]) is not None:
            composants.texte(f"{nom} : pas d'autre exemple que vos réponses de cette séance.")
            continue
        if x is None:
            bas, haut = (f"{f / 1000:.1f}".rstrip("0").rstrip(".").replace(".", ",")
                         for f in cible.bande_hz)  # fmt: skip
            composants.texte(f"{nom} : pas encore d'exemple, aucune présence n'est confirmée dans "
                             "ce projet.")  # fmt: skip
            composants.texte(f"Ce son est attendu entre {bas} et {haut} kHz, à la hauteur du trait "
                             "vert, à gauche de l'image.", "second")  # fmt: skip
            continue
        try:
            son = _son(str(projet.dossier), x.enregistrement, x.debut_s, x.fin_s, (code,),
                       etat["encodeur"])  # fmt: skip
        except ErreurClaire as e:
            composants.erreur(e)
            continue
        r = vue.enregistrements.set_index("id").loc[x.enregistrement]
        ralenti = f" Joué {son.ralenti} fois plus lentement." if son.ralenti > 1 else ""
        par = f" par {x.personne}" if x.personne and not textes.importee(x.personne) else ""
        composants.titre(nom, f"Entendu{par} à {textes.nom_point(r)}, "
                              f"{textes.moment(r['debut_local'])}.{ralenti}", 3)  # fmt: skip
        lecteur.afficher(
            son, f"exemple-{code}-{x.enregistrement}", vue=code,
            aide=textes.typo("Trait vert : le moment entendu."),
            reperes=[(max(x.moment[0], son.debut_s), min(x.moment[1], son.fin_s))],
            demarrer=len(_cherchees(etat, p)) == 1,
        )  # fmt: skip


def _suite(p: dict[str, Any]) -> None:
    """Un enregistrement de plus de cinq minutes se joue par tranches."""
    a, b = p["debut_s"], p["fin_s"]
    suivante = ecoute.tranche_suivante(b, p["duree_s"])
    if suivante is None and (a <= 0.05 or p["duree_s"] <= ecoute.LIMITE_S):
        return
    mots = "Écouter la suite" if suivante else "Revenir au début"
    if st.button(textes.typo(mots), key=f"nat_tranche_{a}", type="tertiary"):
        p["debut_s"], p["fin_s"] = suivante or (0.0, min(p["duree_s"], ecoute.LIMITE_S))
        st.rerun()


def _enregistrement_suivant(
    etat: dict[str, Any], p: dict[str, Any], principal: bool = False
) -> None:
    """Celui de la ligne d'après, quand on vient de la table de la fiche."""
    point, ordre = st.session_state.get("nat_fiche_ordre") or (None, [])
    if point != etat["point"] or p["id"] not in ordre[:-1]:
        return
    if st.button("Enregistrement suivant", key="nat_enregistrement_suivant",
                 type="primary" if principal else "tertiary"):  # fmt: skip
        contexte.aller("ecoute", point=point, enregistrement=ordre[ordre.index(p["id"]) + 1])


def _repondre_plusieurs(
    etat: dict, p: dict, cibles: tuple, cle: str, actuelle: dict[str, str], joue: bool, tout: bool
) -> Any:
    """Une ligne par cible. On ne répond pas pour une seule : le silence sur l'autre serait lu
    comme « Rien ». Rend la rangée des boutons, pour ce qui suit : une de moins à faire tenir."""
    cles = {c.code: f"nat_reponse_{c.code}_{cle}" for c in cibles}
    n = _rangees(len(cibles))
    cadre = st.container(key=f"nat_prets_{etat['vues'] % 2}")
    places = [cadre] * n if n == len(cibles) else cadre.columns(2, gap="small") * n
    touches = {r: f"{mot} `{k}`" for k, (r, mot) in enumerate(MOTS.items(), 1)}
    for c, place in zip(cibles, places, strict=False):
        with place, st.container(horizontal=True, horizontal_alignment="center",
                                 vertical_alignment="center", gap="medium"):  # fmt: skip
            nom = escape(textes.typo(textes.majuscule(c.nom)))
            st.html(f'<p class="nat-texte nat-coupe" title="{nom}" style="text-align:right">'
                    f"{nom}</p>", width=180 if n == len(cibles) else 150)  # fmt: skip
            st.segmented_control(c.nom, list(MOTS), format_func=touches.get, key=cles[c.code],
                                 default=actuelle.get(c.code), disabled=not joue,
                                 label_visibility="collapsed", width=330)  # fmt: skip
    choisies = {code: st.session_state.get(k) for code, k in cles.items()}
    rangee = cadre.container(horizontal=True, horizontal_alignment="center",
                             vertical_alignment="center", gap="medium")  # fmt: skip
    with rangee:
        rien = st.button("Rien de tout cela", key=f"nat_aucune_{cle}", shortcut="0",
                         disabled=not tout)  # fmt: skip
        if rien and not _trop_vite(etat):
            _recevoir(etat, p, dict.fromkeys(cles, "rien"))
        pret = all(choisies.values()) and (tout or "rien" not in choisies.values())
        if st.button("Enregistrer", key=f"nat_enregistrer_{cle}", disabled=not pret,
                     type="primary" if pret else "secondary"):  # fmt: skip
            _recevoir(etat, p, choisies)
    choix = "".join(f" {r}" for r in choisies.values())
    composants.script(f"{CLAVIER}/* {cle}{choix} */ attendre('{cle}', 20);"
                      + ("valider(20);" if pret else ""), "rangees")  # fmt: skip
    return rangee


# Les touches des réponses, prises avant Streamlit : il lit le caractère, donc les chiffres d'un
# clavier français lui échappent sans Majuscule, et il répondait au passage caché par la fenêtre
# « Exemple ». À plusieurs cibles, 1, 2 et 3 vont à la première rangée vide, ou, quand toutes sont
# remplies (une correction), à la suivante de celles qu'on n'a pas encore reprises ; elle seule
# montre ses touches. Ensuite « Enregistrer » prend la main et Entrée valide. Aucune touche ne
# compte tant que les réponses sont grises : perdue pour une rangée, elle décalait les suivantes.
CLAVIER = """
const rangees = () => [...document.querySelectorAll('[class*="st-key-nat_reponse_"]')];
const reprises = () => (window.natReprises ??= new Set());
const suivante = () => rangees().find(r => !r.querySelector('[aria-checked="true"]'))
  || rangees().find(r => !reprises().has(r.className.match(/st-key-nat_reponse_\\S+/)[0]));
const montrer = () => { const s = suivante();
  rangees().forEach(r => r.toggleAttribute("data-attend", r === s)); };
if (!window.natRangees) { window.natRangees = true;
  window.addEventListener("keydown", e => {
    const chiffre = /^(?:Digit|Numpad)([0-3])$/.exec(e.code)?.[1];
    const prets = document.querySelector('[class*="st-key-nat_prets_"]');
    if (!chiffre || !prets || e.ctrlKey || e.altKey || e.metaKey
        || (e.code[0] === "N" && e.key !== chiffre)
        || e.target.closest?.("input,textarea")) return;
    e.preventDefault(); e.stopImmediatePropagation();
    if (e.repeat || document.querySelector('[role="dialog"]')
        || getComputedStyle(prets).pointerEvents === "none") return;
    const cliquer = nom => prets.querySelector(`[class*="st-key-nat_${nom}_"] button`)?.click();
    if (chiffre === "0") return cliquer("aucune");
    if (!rangees().length) return cliquer(["entendu", "rien", "pas_sur"][chiffre - 1]);
    const r = suivante(), b = r?.querySelectorAll("button")[chiffre - 1];
    if (!b || b.disabled) return;
    reprises().add(r.className.match(/st-key-nat_reponse_\\S+/)[0]);
    if (b.getAttribute("aria-checked") !== "true") b.click();  // recliquer l'effacerait
    montrer();
  }, true);
}
const attendre = (cle, k) => {
  if (window.natTour !== cle) { window.natTour = cle; reprises().clear(); }
  if (rangees().length) montrer();
  if (k) setTimeout(() => attendre(cle, k - 5), 120);
};
const valider = k => {
  const b = document.querySelector('[class*="st-key-nat_enregistrer_"] button:not(:disabled)');
  if (b) b.focus({ preventScroll: true }); else if (k) setTimeout(() => valider(k - 1), 60);
};
"""


def _recevoir(etat: dict[str, Any], p: dict[str, Any], reponses: dict[str, str]) -> None:
    """Une réponse par cible du groupe. Rien ne s'enregistre avant d'avoir celles de toutes."""
    projet = contexte.projet()
    toutes = etat["partielles"] | reponses
    if etat["groupe"] + 1 < len(ecoute.groupes(projet, p["sans"])):
        etat["partielles"] = toutes
        etat["groupe"] += 1
        etat["tour"] += 1
        st.rerun()
    etat["reponses"] = {c.code: toutes[c.code] for c in projet.cibles if c.code in toutes}
    etat["moments"] = {}
    etat["a_dater"] = [c for c, r in etat["reponses"].items() if r == "entendu"]
    if etat["a_dater"]:
        etat["tour"] += 1
    else:
        _enregistrer(etat, p)
    st.rerun()


def _repartir(etat: dict[str, Any]) -> None:
    """Les questions de ce passage reprennent du début."""
    etat["a_dater"], etat["groupe"], etat["partielles"] = [], 0, {}
    etat["tour"] += 1


def _dater(etat: dict[str, Any], p: dict[str, Any], code: str,
           moment: tuple[float, float] | None, son: ecoute.Son) -> None:  # fmt: skip
    """« À quel moment ? » : sans cette question, tout ce qui a été joué passerait pour la cible."""
    choisi = None
    with st.container(horizontal=True, horizontal_alignment="center",
                      vertical_alignment="center", gap="medium"):  # fmt: skip
        if st.button("Revenir", key=f"nat_revenir_{etat['tour']}"):
            _repartir(etat)
            st.rerun()
        # Pas de raccourci Entrée : il répondrait aussi depuis « Revenir ». Le lecteur donne la
        # main à ce bouton, où Entrée marche comme partout.
        if st.button(textes.typo("C'est là"), key=f"nat_la_{etat['tour']}",
                     type="primary" if moment else "secondary",
                     disabled=moment is None):  # fmt: skip
            choisi = moment
        # Discret et en dernier : pris par défaut, il apprendrait les silences au modèle.
        if st.button("Du début à la fin", key=f"nat_tout_{etat['tour']}", type="tertiary"):
            choisi = (son.debut_s, son.fin_s)
    if choisi is None:
        return
    etat["moments"][code] = choisi
    if len(etat["a_dater"]) == 1:
        _enregistrer(etat, p)
    else:
        etat["a_dater"] = etat["a_dater"][1:]
        etat["tour"] += 1
    st.rerun()


def _enregistrer(etat: dict[str, Any], p: dict[str, Any]) -> None:
    """Range la réponse et avance. Tout ce qui se lit dans la session se lit avant d'écrire : un
    second clic interrompt la page à ces lectures-là, et la réponse serait écrite deux fois. Une
    erreur laisse la question à l'écran."""
    projet, cible, i = contexte.projet(), contexte.cible(), etat["i"]
    qui = st.session_state[PERSONNE]
    reponses, moments = etat["reponses"], etat["moments"]
    if etat["corrige"] is not None:
        extrait = ecoute.corriger(projet, etat["corrige"], reponses, qui, moments)
    else:
        extrait = ecoute.repondre(projet, p, reponses, qui, moments)
    st.session_state.setdefault(REPONDUS, set()).add(p["id"])
    etat["faites"][i], etat["extraits"][i] = reponses, extrait
    etat["derniere"] = i
    _repartir(etat)
    if etat["corrige"] is not None:
        etat["ancienne"] = reponses.get(cible) != "entendu" and ecoute.reste_entendu(
            projet, p["id"], cible
        )
        if etat["objectif"] == "confirmes":  # le trait vert suit la réponse
            p["propose_debut_s"], p["propose_fin_s"] = moments.get(cible) or (None, None)
        _finir_correction(etat, relancer=False)
        entendus = int(etat["deja_entendu"]) + sum(
            r.get(cible) == "entendu" for r in etat["faites"].values()
        )
        if etat["pause"] == "confirmee" and not entendus:
            etat["pause"] = None  # la présence vient d'être retirée : on reprend la file
        elif etat["objectif"] in PRESENCE and reponses.get(cible) == "entendu" and entendus == 1:
            etat["pause"] = "confirmee"
        elif etat["objectif"] == "parcourir":
            _poursuivre(etat, p)
        return
    if etat["objectif"] == "libre":
        return
    etat["i"] += 1
    if etat["objectif"] == "parcourir":
        _poursuivre(etat, p)
    if etat["objectif"] in PRESENCE:
        deja = int(etat["deja_entendu"]) + sum(
            r.get(cible) == "entendu" for r in etat["faites"].values()
        )
        if reponses.get(cible) == "entendu" and deja == 1:
            etat["pause"] = "confirmee"
        etat["rien_depuis"] = etat["rien_depuis"] + 1 if reponses.get(cible) == "rien" else 0
        if etat["rien_depuis"] == RIEN_DE_SUITE:
            etat["pause"], etat["rien_depuis"] = "rien", 0


def _poursuivre(etat: dict[str, Any], p: dict[str, Any]) -> None:
    """Après une réponse, neuve ou corrigée : la suite du même enregistrement vient maintenant, ou
    s'en va si elle n'apprendrait plus rien. Le compte à l'écran reste celui des enregistrements."""
    file, i = etat["file"], etat["i"]
    passes = [k for k in etat["passes"] if file[k]["id"] == p["id"]]
    tranche = ecoute.a_poursuivre(contexte.projet(), p)
    if tranche is None:
        reste = [x for x in file[i:] if x["id"] != p["id"]]
        etat["avant"] += len(file) - i - len(reste)
        file[i:] = reste
        etat["passes"] = [k for k in etat["passes"] if k not in passes]
    elif not passes and all(x["id"] != p["id"] for x in file[i:]):  # ni passée, ni déjà là
        file.insert(i, {**p, "debut_s": tranche[0], "fin_s": tranche[1]})
        etat["avant"] -= 1


def _finir_correction(etat: dict[str, Any], relancer: bool = True) -> None:
    etat["corrige"] = None
    _repartir(etat)
    etat["i"], etat["pause"] = etat.pop("reprise", (etat["i"], None))
    if relancer:
        st.rerun()


def _passer(etat: dict[str, Any]) -> None:
    """Le passage suivant, sans répondre. Un tirage au hasard s'écoute jusqu'au bout : le passage
    sauté revient à la fin."""
    _repartir(etat)
    if etat["objectif"] == "hasard":
        etat["file"].append(etat["file"].pop(etat["i"]))
    else:
        etat["passes"].append(etat["i"])
        etat["i"] += 1
    st.rerun()


def _reprendre_les_passes(etat: dict[str, Any]) -> None:
    """Les passages passés reviennent maintenant. Ils s'ajoutent à la file sans rien déplacer de ce
    qui a déjà sa réponse ; le compte à l'écran, lui, ne grandit pas."""
    i, n = etat["i"], len(etat["passes"])
    etat["file"][i:i] = [dict(etat["file"][k]) for k in etat["passes"]]
    etat["avant"] -= n
    etat["passes"], etat["pause"] = [], None
    etat["tour"] += 1
    st.rerun()


def _bouton_passes(etat: dict[str, Any], principal: bool = False) -> None:
    n = len(etat["passes"])
    mots = "Reprendre le passage passé" if n == 1 else f"Reprendre les {n} passages passés"
    if n and st.button(mots, key="nat_reprendre_passes",
                       type="primary" if principal else "secondary"):  # fmt: skip
        _reprendre_les_passes(etat)


def _dire_passes(etat: dict[str, Any]) -> str:
    n = len(etat["passes"])
    return "" if not n else textes.compte(n, "passage passé", "passages passés") + " sans réponse."


def _feuilleter(etat: dict[str, Any]) -> None:
    """Lecture seule : écouter sans répondre."""
    with st.container(horizontal=True, horizontal_alignment="center", gap="medium"):
        if st.button("Précédent", key="nat_precedent", disabled=etat["i"] == 0, width=180,
                     shortcut="left"):  # fmt: skip
            etat["i"], etat["ancienne"] = etat["i"] - 1, False
            st.rerun()
        if etat["i"] + 1 < len(etat["file"]):
            if st.button("Suivant", key="nat_suivant", width=180, shortcut="right"):
                etat["i"], etat["ancienne"] = etat["i"] + 1, False
                st.rerun()
        elif not _point_suivant(etat):
            _quitter(suite=False)


# --- Ce qui a été répondu -------------------------------------------------------------------------


def _mots(reponses: dict[str, str], note: float | None = None) -> str:
    """`note` : celle du modèle, qui ne porte que sur la cible choisie."""
    score = "" if note is None or note != note else f", score {textes.note(note)} sur 10"
    if len(contexte.projet().cibles) == 1:
        return MOTS[next(iter(reponses.values()))] + score
    return ", ".join(
        f"{contexte.projet().cible(c).nom} ({MOTS[r].lower()}"
        f"{score if c == contexte.cible() else ''})"
        for c, r in reponses.items()
    )


def _corriger(etat: dict[str, Any], i: int, extrait: int, actuelle: dict[str, str]) -> None:
    etat["reprise"], etat["actuelle"] = (etat["i"], etat["pause"]), actuelle
    etat["i"], etat["pause"], etat["corrige"] = i, None, extrait
    etat["ancienne"] = False
    _repartir(etat)
    st.rerun()


def _deja(etat: dict[str, Any], p: dict[str, Any], r: ecoute.Reponse) -> None:
    qui = textes.auteur(r.personne)
    with st.container(horizontal=True, vertical_alignment="center", gap="medium"):
        _mot(f"{_mots(r.reponses)}{qui} le {textes.jour(r.quand)}.")
        if not contexte.projet().lecture_seule and st.button(
            "Corriger", key="nat_corriger_deja", type="tertiary"
        ):  # fmt: skip
            p["debut_s"], p["fin_s"] = r.debut_s, r.fin_s
            _corriger(etat, etat["i"], r.extrait, r.reponses)


def _dire_ancienne(etat: dict[str, Any]) -> None:
    if etat.get("ancienne"):
        composants.texte(
            "Une autre écoute de cet enregistrement dit encore « Entendu ». Une annotation "
            "ancienne se corrige dans le poste d'annotation.", "second",
        )  # fmt: skip


def _deja_en_partie(p: dict[str, Any]) -> None:
    """Les réponses qui ne portent que sur un morceau de ce qui est joué."""
    a, b = p["debut_s"], p["fin_s"]
    dites = [
        r for r in ecoute.reponses(contexte.projet(), p["id"])
        if r.debut_s < b and r.fin_s > a and not (r.debut_s <= a + 0.05 and r.fin_s >= b - 0.05)
    ]  # fmt: skip
    if not dites:
        return
    mots = [f"{_minutes(r.debut_s)} à {_minutes(r.fin_s)} : {_mots(r.reponses)}"
            + textes.auteur(r.personne)
            for r in sorted(dites, key=lambda r: r.debut_s)[:2]]  # fmt: skip
    suite = f" ; {textes.nombre(len(dites) - 2)} de plus" if len(dites) > 2 else ""
    _mot("Déjà écouté en partie. " + " ; ".join(mots) + suite + ".")


def _pied(etat: dict[str, Any]) -> None:
    """La réponse précédente, à corriger d'un clic, et le nom de la personne."""
    composants.filet()
    _dire_ancienne(etat)
    i = etat["derniere"]
    with st.container(horizontal=True, vertical_alignment="center", gap="medium",
                      key="nat_pied_ecoute"):  # fmt: skip
        if i is not None and etat["corrige"] is None and etat["objectif"] not in (
            "libre", "confirmes"
        ):  # fmt: skip
            _mot(f"Réponse précédente : {_mots(etat['faites'][i], etat['file'][i]['note'])}.")
            if st.button("Corriger", key="nat_corriger", type="tertiary"):
                _corriger(etat, i, etat["extraits"][i], etat["faites"][i])
        elif etat["objectif"] == "libre" and etat["i"] < len(etat["file"]):
            _deja_en_partie(etat["file"][etat["i"]])
        st.space("stretch")
        # Ensemble : en fenêtre étroite, « Changer » passait seul à la ligne, sous la réponse.
        with st.container(horizontal=True, vertical_alignment="center", gap="medium",
                          width="content", key="nat_qui_ecoute"):  # fmt: skip
            _mot(f"Écoute : {st.session_state[PERSONNE]}")
            if st.button("Changer", key="nat_changer", type="tertiary"):
                st.session_state.pop(PERSONNE)
                st.rerun()


# --- Pauses et fins -------------------------------------------------------------------------------


def _quitter(suite: bool) -> None:
    """`suite` : un autre bouton continue le travail ; sinon, celui-ci est le principal."""
    genre = "secondary" if suite else "primary"
    if st.button("Revenir à la carte", key="nat_vers_carte", type=genre):
        contexte.aller("carte")


def _point_suivant(etat: dict[str, Any]) -> bool:
    """« Point suivant » (rend vrai), ou « Revoir les points » quand la série les a tous vus."""
    if suivants := etat.get("suivants"):
        if st.button("Point suivant", key="nat_point_suivant", type="primary"):
            contexte.aller("ecoute", point=suivants[0], objectif="confirmer")
        return True
    if len(etat.get("serie") or ()) > 1:
        if st.button("Revoir les points depuis le début", key="nat_recommencer"):
            contexte.passes().clear()
            contexte.aller("ecoute", point=etat["serie"][0], objectif="confirmer")
    return False


def _tous_vus(etat: dict[str, Any]) -> None:
    if not etat.get("suivants") and (n := len(etat.get("serie") or ())) > 1:
        composants.texte(f"C'était le dernier des {textes.points(n)} à écouter.", "second")


def _pause(etat: dict[str, Any]) -> None:
    _retour(etat["point"], etat["nom"])
    cible = contexte.projet().cible(contexte.cible())
    rien = f"{textes.majuscule(cible.nom)} : rien entendu dans dix passages de suite"
    ici = f"{etat['nom']}. " if etat["nom"] else ""
    if etat["pause"] == "confirmee":
        tete = "Présence confirmée" if len(contexte.projet().cibles) < 2 else \
            f"{textes.majuscule(cible.nom)}, présence confirmée"  # fmt: skip
        composants.titre(f"{tete} : {etat['nom']}" if etat["nom"] else tete)
    elif etat["deja_entendu"] or any(
        r.get(cible.code) == "entendu" for r in etat["faites"].values()
    ):
        composants.titre(rien, f"{ici}La présence y est déjà confirmée.")
    else:
        composants.titre(rien, f"{ici}Une présence peut être ailleurs dans les enregistrements.")
        if passes := _dire_passes(etat):
            composants.texte(f"{passes} Ils étaient parmi les mieux notés." if
                             len(etat["passes"]) > 1 else
                             f"{passes} Il était parmi les mieux notés.")  # fmt: skip
    _tous_vus(etat)
    with st.container(horizontal=True, gap="small"):
        suite = _point_suivant(etat)
        _bouton_passes(etat)
        if etat["i"] < len(etat["file"]) and st.button("Continuer ici", key="nat_continuer"):
            etat["pause"] = None
            st.rerun()
        _quitter(suite)
    _pied(etat)
    composants.donner_la_main(f"pause {etat['tour']}")


def _compte(etat: dict[str, Any], code: str) -> str:
    """« 3 entendus, 11 où rien n'a été entendu » : les réponses de cette séance pour une cible."""
    c = Counter(r[code] for r in etat["faites"].values() if code in r)
    if not c["entendu"] and not c["pas_sur"]:
        return "rien entendu" if c["rien"] else "trop aigu pour ces enregistreurs"
    dits = [textes.compte(c[r], *mots) for r, mots in (
        ("entendu", ("entendu", "entendus")), ("pas_sur", ("pas sûr", "pas sûrs")),
    ) if c[r]]  # fmt: skip
    if c["rien"]:
        dits.append(f"{textes.nombre(c['rien'])} où rien n'a été entendu")
    return ", ".join(dits)


def _dire_compte(etat: dict[str, Any]) -> None:
    n = textes.compte(len(etat["faites"]), "passage écouté", "passages écoutés")
    passes, cibles = _dire_passes(etat) or None, contexte.projet().cibles
    if len(cibles) == 1:
        dit = _compte(etat, cibles[0].code)
        composants.titre(f"{n}{', ' if dit == 'rien entendu' else ' : '}{dit}.", passes)
        return
    composants.titre(f"{n}.", passes)
    for c in cibles:
        composants.texte(f"{textes.majuscule(c.nom)} : {_compte(etat, c.code)}.")


def _fin(etat: dict[str, Any]) -> None:
    _retour(etat["point"], etat["nom"])
    vides = {
        "confirmer": "Tout ce que le modèle propose ici a été écouté.",
        "mieux": "Tout ce que le modèle propose ici a été écouté.",
        "aider": "Le modèle n'hésite sur aucun passage à écouter ici.",
        "douteux": "Il ne reste aucune écoute incertaine ici.",
        "hasard": "Aucun tirage n'est en cours ici.",
        "confirmes": "Aucun passage confirmé ne peut s'écouter ici.",
        "parcourir": "Tous les enregistrements d'ici ont été écoutés.",
    }
    tirage = ecoute.tirage_en_cours(contexte.vue(), etat["point"]) \
        if etat["objectif"] == "hasard" else None  # fmt: skip
    if tirage is not None and tirage.fini:
        composants.titre("Tirage terminé")
        _dire_bilan(tirage, etat["point"])
        if not contexte.projet().lecture_seule and not ecoute.hasard_possible(
            contexte.vue(), etat["point"]
        ):
            composants.titre("Faire un autre tirage", niveau=3)
            _combien(contexte.vue(), etat["point"])
    elif etat["faites"]:
        _dire_compte(etat)
    elif etat["passes"]:
        composants.titre("Aucune réponse", _dire_passes(etat))
    else:
        composants.titre("Rien à écouter", vides[etat["objectif"]])
    _tous_vus(etat)
    encore = etat["objectif"]
    if etat["faites"] and encore in (*PRESENCE, "douteux"):
        signale = any(p["note"] >= 5 for p in etat["file"])
        encore = ecoute.suite(contexte.vue(), etat["point"])
        if signale and encore != "confirmer":
            composants.texte("Tout ce que le modèle signale "
                             f"{'à ce point' if etat['point'] else 'ici'} a été "
                             "écouté.", "second")  # fmt: skip
    with st.container(horizontal=True, gap="small"):
        suite = _point_suivant(etat)
        if etat["passes"] and not etat["faites"]:  # aucune réponse ici : y revenir
            _bouton_passes(etat, principal=not suite)
            suite = True
        else:
            _bouton_passes(etat)
        if etat["faites"] and encore not in (None, "hasard"):
            # Ce qui suit n'est pas de même nature : le bouton le dit.
            autre = encore != etat["objectif"] and encore != "confirmer"
            if st.button(textes.typo(OBJECTIFS[encore][0] if autre else "Écouter la suite"),
                         key="nat_suite", type="secondary" if suite else "primary"):  # fmt: skip
                _oublier()
                if encore == etat["objectif"]:
                    st.rerun()
                contexte.aller("ecoute", point=etat["point"], objectif=encore)
            suite = True
        _quitter(suite)
    if etat["faites"] and not contexte.projet().lecture_seule:
        _pied(etat)
        composants.donner_la_main(f"fin {etat['tour']}")


def _dire_bilan(tirage: ecoute.Tirage, point: str | None) -> None:
    b = ecoute.bilan(contexte.projet(), tirage)

    def borne(n: int) -> str:
        part = textes.nombre(round(100 * n / b.ecartes, 1))
        des = f" des {textes.nombre(b.ecartes)}" if b.deja else ""
        return f"jusqu'à {textes.nombre(n)}{des} peuvent en contenir une, soit {part} %"

    suite = f"{borne(b.au_plus)}."
    if b.douteux:
        si = "ce doute n'est pas" if b.douteux < 2 else "aucun de ces doutes n'est"
        suite = f"{borne(b.au_plus)}, si {si} une présence ; sinon {borne(b.au_plus_doutes)}."
    doutes = f", « Pas sûr » dans {textes.nombre(b.douteux)}" if b.douteux else ""
    tires = (f"{textes.enregistrements(b.ecoutes)} tirés au hasard parmi les "
             f"{textes.nombre(b.ecartes)} où le modèle ne signale rien.")  # fmt: skip
    if b.deja:  # écoutés avant pour une autre raison : ils comptent, sans rien devoir au hasard
        avant = "1 avait déjà été écouté" if b.deja < 2 else \
            f"{textes.nombre(b.deja)} avaient déjà été écoutés"  # fmt: skip
        tires = (f"le modèle ne signale rien dans {textes.enregistrements(b.ecartes)}. {avant} : "
                 f"présence entendue dans {textes.nombre(b.deja_entendus)}. "
                 f"{textes.nombre(b.ecoutes)} ont été tirés au hasard parmi les "
                 f"{textes.nombre(b.ecartes - b.deja)} autres.")  # fmt: skip
    composants.texte(
        f"{textes.jour(tirage.date)} : {tires} Présence entendue dans "
        f"{textes.nombre(b.entendus)}{doutes}. À 95 % de confiance, {suite}"
    )
    if b.douteux and not contexte.projet().lecture_seule and st.button(
        OBJECTIFS["douteux"][0], key="nat_bilan_doutes"
    ):  # fmt: skip
        contexte.aller("ecoute", point=point, objectif="douteux")
    if b.illisibles:
        mots = textes.compte(b.illisibles, "enregistrement laissé", "enregistrements laissés")
        composants.texte(f"{mots} de côté : son illisible.", "second")
    if tirage.sans_son:
        combien = textes.enregistrements(tirage.sans_son)
        composants.texte(f"Le son de {combien} n'était pas accessible ce jour-là : l'estimation "
                         "n'en dit rien.", "second")  # fmt: skip
