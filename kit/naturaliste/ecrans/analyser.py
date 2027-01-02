"""Écran « Analyser » : choisir un dossier, vérifier, attendre, lire le résultat. Un seul de ces
quatre moments est à l'écran, et il se déduit de ce qui est sur le disque : fermer la page ou
l'application ne perd rien."""

from __future__ import annotations

import os
from datetime import datetime
from pathlib import Path
from typing import Any

import streamlit as st

from kit.application import calculs
from kit.naturaliste import (
    analyse,
    composants,
    contexte,
    donnees,
    dossiers,
    entrainement,
    machine,
    modeles,
    textes,
)
from kit.naturaliste.donnees import Vue
from kit.naturaliste.erreurs import ErreurClaire
from kit.naturaliste.projet import Projet

CHOIX, SAISIE, REFUS = "nat_ana_choix", "nat_ana_saisie", "nat_ana_refus"
VIDE = "nat_ana_vide"  # le dernier dossier où il n'y avait rien à lancer
DIRECT = "nat_ana_direct"  # l'analyse à lancer dès que sa lecture est finie : on l'a demandée
LIEUX_VUS = 5  # au-delà, la liste des lieux défile seule, haute de ce qui reste sous les autres
HAUTEUR_LIEUX, AUTOUR_DES_LIEUX = 150, 600


def afficher() -> None:
    projet = contexte.projet()
    if st.session_state.get("nat_arrivee"):
        st.session_state.pop(VIDE, None)
    with composants.colonne():
        if projet.lecture_seule:
            composants.titre("Aucun dossier ne peut être ajouté ici")  # le bandeau a dit pourquoi
            return
        calcul = contexte.analyse()
        if calcul is None or not calcul.en_cours:
            analyse.achever(projet)
        if calcul is not None and calcul.en_cours and calcul.dossier is None:
            composants.titre("Un calcul est en cours",
                             "Il a été lancé depuis une autre page ou une autre application. Une "
                             "analyse pourra commencer quand il sera fini.")  # fmt: skip
            _attendre_la_fin()
            return
        en_vue = analyse.a_montrer(projet)
        if en_vue is not None and en_vue.en_cours:
            _en_cours(en_vue)
        elif (choix := st.session_state.get(CHOIX)) is not None and choix.etat == machine.ATTEND:
            _fenetre_ouverte(projet)
        elif (lecture := dossiers.lecture(projet)) is not None and lecture.en_cours:
            _lecture(projet)
        elif lecture is not None and lecture.erreur is not None:
            _retour(projet)
            composants.titre(lecture.nom)
            composants.erreur(lecture.erreur)
            _bouton_choisir("Choisir un autre dossier", principal=True)
            _saisie(projet)
        elif (bilan := _bilan(projet)) is not None:
            _retour(projet)
            _verifier(projet, bilan)
        elif en_vue is not None:
            _resultat(projet, en_vue)
        else:
            _choisir(projet)


def _bilan(projet: Projet) -> dossiers.Bilan | None:
    """La lecture à montrer. Celle où il n'y a rien à lancer ne reste pas sur le disque : elle se
    lit une fois, et recharger la page ramène au choix d'un dossier."""
    bilan = dossiers.bilan(projet)
    if bilan is not None:
        st.session_state.pop(VIDE, None)
        if not bilan.a_analyser and bilan.moteurs == tuple(dossiers.moteurs(projet)):
            st.session_state[VIDE] = bilan
            dossiers.abandonner_bilan(projet)
    elif (vide := st.session_state.get(VIDE)) is not None:
        if vide.moteurs == tuple(dossiers.moteurs(projet)):
            return vide
        del st.session_state[VIDE]  # dit d'un modèle qui n'est plus en service
    return bilan


def commencer(vue: Vue, point: str | None = None) -> None:
    """Depuis la carte ou une fiche : analyse ce seul point, ou tout ce qui attend dans le projet
    (`restants`). Pendant une autre analyse, l'écran montre celle-là."""
    calcul = contexte.analyse()
    if calcul is None or not calcul.en_cours:
        st.session_state.pop(REFUS, None)
        if point is None:
            voulus = dossiers.DU_PROJET, restants(vue.projet)
        else:
            rec = vue.du_point(point)
            ids = list(rec.loc[~rec["analyse"].fillna(False).astype(bool), "id"])
            voulus = textes.nom_point(vue.point(point)), ids
        try:
            st.session_state[DIRECT] = dossiers.lancer_bilan(vue.projet, None, voulus)
        except ErreurClaire as e:
            st.session_state[REFUS] = e
    contexte.aller("analyser")


def restants(projet: Projet) -> list[str]:
    """Les enregistrements du projet qui attendent le modèle en service (après un changement de
    modèle, par exemple). Pas ceux d'une analyse inachevée : « Reprendre » s'en charge."""
    return sorted(dossiers.en_retard(projet) - dossiers.promis(projet, inachevees(projet)))


def inachevees(projet: Projet) -> list[Path]:
    """Les dossiers de travail des analyses qui n'ont pas de résultat : en cours, ou à reprendre."""
    return [a.travail for a in analyse.analyses(projet) if a.etat != analyse.FINIE]


def _texte_bouton(texte: str) -> str:
    return textes.typo(texte)


# --- 1. Choisir -----------------------------------------------------------------------------------


def _ouvrir_fenetre() -> None:
    st.session_state.pop(REFUS, None)
    st.session_state[CHOIX] = machine.choisir_dossier()


def _bouton_choisir(libelle: str, principal: bool = False) -> None:
    st.button(
        _texte_bouton(libelle), key="nat_ana_choisir", on_click=_ouvrir_fenetre,
        type="primary" if principal else "secondary",
    )  # fmt: skip


def _retour(projet: Projet) -> None:
    """Renoncer à ce dossier : rien n'y est encore fait."""
    if st.button("Analyser", icon=":material/chevron_left:", type="tertiary",
                 key="nat_retour_analyser"):  # fmt: skip
        dossiers.abandonner_bilan(projet)
        for cle in (REFUS, SAISIE, VIDE):
            st.session_state.pop(cle, None)
        st.rerun()


def _saisie(projet: Projet) -> None:
    """Sous le bouton qui choisit un dossier : pourquoi ce n'est pas fait, et le chemin à écrire
    quand la fenêtre de l'ordinateur ne s'ouvre pas."""
    _refus()
    if not st.session_state.get(SAISIE):
        return
    with st.form("nat_ana_chemin", border=False):
        chemin = st.text_input(_texte_bouton("La fenêtre n'a pas pu s'ouvrir. Chemin du dossier"))
        if st.form_submit_button("Lire ce dossier") and chemin.strip():
            _lire(projet, chemin.strip().strip('"'))


def _choisir(projet: Projet) -> None:
    composants.titre(
        "Analyser de nouveaux enregistrements",
        "Choisissez le dossier copié depuis la carte mémoire. Ses sous-dossiers sont lus aussi.",
    )
    if not dossiers.modeles_en_service(projet):
        if dossiers.encodeur_du_projet(projet) is None:
            composants.erreur(ErreurClaire(*dossiers.SANS_ENCODEUR))
            return
        if connus := [m for c in projet.cibles for m in modeles.lister(projet, c.code)]:
            composants.texte(f"{textes.modeles_prets(connus)} L'application préparerait les sons "
                             "sans rien y chercher : mettez d'abord un modèle en service, dans "
                             "l'onglet Modèles.")  # fmt: skip
        else:
            composants.texte("Ce projet n'a pas encore de modèle. L'application prépare les sons ; "
                             "vous les écoutez, puis le modèle s'apprend sur vos "
                             "réponses.")  # fmt: skip
    try:
        analyse.moteurs_presents(projet)
    except ErreurClaire as e:
        composants.erreur(e)
        _precedentes(projet, analyse.a_rappeler(projet))
        return
    _bouton_choisir("Choisir un dossier", principal=True)
    _saisie(projet)
    _en_retard(projet)
    _precedentes(projet, analyse.a_rappeler(projet))


def _refus() -> None:
    if (refus := st.session_state.get(REFUS)) is not None:
        composants.erreur(refus)


def _en_retard(projet: Projet) -> None:
    """Le projet a des enregistrements que son modèle n'a pas vus."""
    ids = restants(projet)
    n = len(ids)
    if not n:
        return
    composants.filet()
    fait, seul, tous, qui = \
        ("analysé", "L'analyser", "Les analyser", " par le modèle en service") \
        if dossiers.modeles_en_service(projet) else \
        ("préparé", "Le préparer", "Les préparer", "")  # fmt: skip
    composants.texte(
        f"{textes.enregistrements(n)} du projet {'n’a' if n < 2 else 'n’ont'} pas encore été "
        f"{fait if n < 2 else fait + 's'}{qui}."
    )
    if st.button(_texte_bouton(seul if n < 2 else tous), key="nat_ana_retard"):
        _lire(projet, None, (dossiers.DU_PROJET, ids))


def _lire(projet: Projet, dossier: Any, voulus: tuple[str, list[str]] | None = None) -> None:
    st.session_state.pop(REFUS, None)
    try:
        travail = dossiers.lancer_bilan(projet, dossier, voulus)
        for cle in (SAISIE, VIDE):
            st.session_state.pop(cle, None)
        if voulus is not None:  # « Les analyser » : c'est déjà l'avoir demandé
            st.session_state[DIRECT] = travail
    except ErreurClaire as e:
        st.session_state[REFUS] = e
    st.rerun()


def _fenetre_ouverte(projet: Projet) -> None:
    composants.titre(
        "Choisissez un dossier",
        "La fenêtre de choix est ouverte. Si vous ne la voyez pas, elle est derrière le "
        "navigateur.",
    )
    if st.button("Annuler", key="nat_ana_annuler"):
        st.session_state.pop(CHOIX).annuler()
        st.rerun()
    _attendre_fenetre(projet)


@composants.morceau(run_every=0.5)
def _attendre_fenetre(projet: Projet) -> None:
    choix = st.session_state.get(CHOIX)
    if choix is None or choix.etat == machine.ATTEND:
        return
    st.session_state.pop(CHOIX)
    st.session_state[SAISIE] = choix.etat == machine.ECHEC
    if choix.etat == machine.CHOISI:
        _lire(projet, choix.dossier)
    st.rerun()


@composants.morceau(run_every=5)
def _attendre_la_fin() -> None:
    calcul = contexte.analyse()
    if calcul is None or not calcul.en_cours:
        st.rerun()


def _precedentes(projet: Projet, passees: list[analyse.Analyse]) -> None:
    if not passees:
        return
    composants.filet()
    composants.titre("Analyses précédentes", niveau=3)
    for i, a in enumerate(passees):
        gauche, droite = st.columns([4, 1], vertical_alignment="center")
        droite = droite.container(horizontal_alignment="right")
        with gauche:
            composants.texte(a.nom)
            if a.etat == analyse.FINIE:
                fait = f"{textes.enregistrements(a.total)}"
            else:
                fait = (f"inachevée, {textes.nombre(analyse.faits(projet, a))} sur "
                        f"{textes.nombre(a.total)}")  # fmt: skip
            composants.texte(f"{textes.jour(a.lancee_le)}, {fait}", "petit")
        if a.etat != analyse.FINIE and droite.button("Reprendre", key=f"nat_ana_reprendre_{i}",
                                                     type="tertiary"):  # fmt: skip
            _reprendre(projet, a)
        if a.etat == analyse.FINIE and analyse.montre(a) and droite.button(
            "Voir", key=f"nat_ana_voir_{i}", type="tertiary"
        ):  # fmt: skip
            _sur_la_carte(a)


# --- 2. Vérifier ----------------------------------------------------------------------------------


@composants.morceau(run_every=1)
def _lecture(projet: Projet) -> None:
    lecture = dossiers.lecture(projet)
    if lecture is None or not lecture.en_cours:
        st.rerun()
    composants.titre(lecture.nom, "Lecture du dossier…")
    if lecture.trouves:
        mots = f"{textes.compte(lecture.trouves, 'fichier trouvé', 'fichiers trouvés')}"
        if lecture.lus:
            mots += f", {textes.nombre(lecture.lus)} {'lu' if lecture.lus < 2 else 'lus'}"
        composants.texte(mots, "second")
    if st.button("Annuler", key="nat_ana_abandon"):
        dossiers.abandonner_bilan(projet)
        st.rerun()


def _chemin(dossier: Path) -> str:
    """Le chemin sur une ligne : son disque et ses derniers dossiers quand il est long."""
    morceaux, fin = dossier.parts, len(dossier.parts) - 1
    if len(str(dossier)) <= 70 or fin < 2:
        return str(dossier)
    while fin > 1 and sum(map(len, morceaux[fin - 1 :])) <= 55:
        fin -= 1
    return morceaux[0] + os.sep.join(["…", *morceaux[fin:]])


def _duree_dite(secondes: float) -> str:
    return "moins d'une minute" if secondes < 60 else f"environ {textes.duree_estimee(secondes)}"


def _verifier(projet: Projet, bilan: dossiers.Bilan) -> None:
    if bilan.moteurs != tuple(dossiers.moteurs(projet)):  # un autre modèle est en service depuis
        try:
            dossiers.relire(projet, bilan)
        except ErreurClaire as e:  # la carte a été retirée
            dossiers.abandonner_bilan(projet)
            st.session_state[REFUS] = e
        st.rerun()
    if st.session_state.pop(DIRECT, None) == bilan.analyse and _sans_reserve(bilan):
        _lancer(projet, bilan.analyse.name, {})
        st.rerun()  # l'analyse en cours, ou ce qui l'a empêchée
    sans_modele = not dossiers.modeles_en_service(projet)
    composants.titre(bilan.nom, None if bilan.du_projet else _chemin(bilan.dossier))
    lisibles = (bilan.a_analyser, bilan.deja_analyses, bilan.ecartes, bilan.doubles,
                len(bilan.conflits))  # fmt: skip
    if not bilan.trouves or bilan.illisibles and not bilan.du_projet and not any(lisibles):
        _dossier_vide(projet, bilan)
        return
    n, deja = bilan.a_analyser, bilan.deja_analyses
    if not n:
        _rien_a_faire(projet, bilan)
        return
    nombres = [(textes.nombre(n), "à préparer" if sans_modele else "à analyser")]
    if deja:
        mot = "déjà préparé" if sans_modele else "déjà analysé"
        nombres.append((textes.nombre(deja), mot if deja < 2 else f"{mot}s"))
    fichiers, fermes = _separer(bilan.illisibles)
    if ko := len(fichiers):
        nombres.append((textes.nombre(ko), _mot_laisses(fichiers, bilan.du_projet)))
    if fermes:
        nombres.append((textes.nombre(len(fermes)),
                        "dossier non ouvert" if len(fermes) < 2 else
                        "dossiers non ouverts"))  # fmt: skip
    composants.nombres(nombres)
    with st.container(gap="small"):
        for avis in _trop_aigus(projet, bilan):  # avant de lancer : ce calcul ne servirait à rien
            composants.texte(avis)
        _duree(bilan)
        _branchement(bilan)
    champs = _champs(bilan)
    if champs:  # avant le bouton : un nom faux se corrige mieux ici qu'après
        composants.titre("Où ont-ils été enregistrés ?", _d_ou_viennent_les_noms(bilan), 2)
        _lieux(projet, bilan, champs)
    with st.container(horizontal=True):
        st.button(
            _texte_bouton("Préparer les sons" if sans_modele else "Lancer l'analyse"),
            key="nat_ana_lancer", type="primary", on_click=_lancer,
            args=(projet, bilan.analyse.name, champs),
        )  # fmt: skip
        _bouton_choisir("Choisir un autre dossier")
    _saisie(projet)
    _remarques(bilan)


def _sans_reserve(bilan: dossiers.Bilan) -> bool:
    """Rien à lire avant de lancer une analyse demandée d'un bouton : ni fichier introuvable, ni son
    que la cible ne peut pas habiter."""
    return bool(bilan.du_projet and bilan.a_analyser
                and not bilan.illisibles and not bilan.trop_aigus)  # fmt: skip


def _d_ou_viennent_les_noms(bilan: dossiers.Bilan) -> str | None:
    if not bilan.points["site"].any():
        return None
    return "Noms lus dans les dossiers et les fichiers. Corrigez-les si besoin."


def _lancer(projet: Projet, nom: str, champs: dict[tuple[str, str], tuple[str, str]]) -> None:
    """Lance le dossier que cette page montrait (`nom`), avec ce qui est écrit dans ses `champs`.
    Une autre page a pu en choisir un autre entre-temps."""
    st.session_state.pop(REFUS, None)
    bilan = dossiers.bilan(projet)
    try:
        if (projet.donnees_app / dossiers.ANALYSES / nom / dossiers.DEMANDE).exists():
            return  # un second clic : l'analyse de ce dossier est lancée
        if bilan is None or bilan.analyse.name != nom:
            raise ErreurClaire("Rien n'a été lancé : un autre dossier a été choisi dans une autre "
                               "page.", "Vérifiez celui-ci.")  # fmt: skip
        analyse.lancer(projet, bilan, {
            lu: tuple(st.session_state.get(champ) or "" for champ in siens)
            for lu, siens in champs.items()
        })  # fmt: skip
    except ErreurClaire as e:
        st.session_state[REFUS] = e


def _champs(bilan: dossiers.Bilan) -> dict[tuple[str, str], tuple[str, str]]:
    """Par ligne de `Bilan.points` (lieu et enregistreur lus) : les clés de ses deux champs."""
    cle = f"nat_ana_lieu_{bilan.analyse.name}"
    return {(p.site, p.enregistreur or ""): (f"{cle}_{i}", f"{cle}_micro_{i}")
            for i, p in enumerate(bilan.points.itertuples())}  # fmt: skip


def _lieux(
    projet: Projet, bilan: dossiers.Bilan, champs: dict[tuple[str, str], tuple[str, str]]
) -> None:
    """Une ligne par dossier d'enregistreur : le lieu, l'enregistreur, ce qu'on y a enregistré. Deux
    dossiers de lieu du même nom : chacun dit où il est."""
    largeurs = [4, 3, 5]
    connus = dossiers.lieux(projet)[0]
    composants.proposer_noms(connus, *(lieu for lieu, _ in champs.values()))
    reserves = dossiers.noms_reserves(
        projet, [(st.session_state.get(lieu, p.lieu), st.session_state.get(micro, p.enregistreur))
                 for p, (lieu, micro) in zip(bilan.points.itertuples(), champs.values(),
                                             strict=True)])  # fmt: skip
    # Une longue liste défile seule, dans ce que la fenêtre lui laisse : le bouton qui lance reste à
    # l'écran.
    if len(champs) > LIEUX_VUS:
        st.html(f"<style>.st-key-nat_lieux {{max-height:max({HAUTEUR_LIEUX}px,"
                f"calc(100vh - {AUTOUR_DES_LIEUX}px));overflow-y:auto;flex-wrap:nowrap}}"
                "</style>")  # fmt: skip
    with st.container(gap="small", key="nat_lieux"):
        for colonne, mot in zip(st.columns(largeurs), ("Lieu", "Enregistreur"), strict=False):
            with colonne:
                composants.texte(mot, "petit")
        for p, siens, reserve in zip(bilan.points.itertuples(), champs.values(), reserves,
                                     strict=True):  # fmt: skip
            gauche, milieu, droite = st.columns(largeurs, vertical_alignment="center")
            lieu = gauche.text_input("Lieu", value=p.lieu, key=siens[0], placeholder="À compléter",
                                     label_visibility="collapsed").strip()  # fmt: skip
            milieu.text_input("Enregistreur", value=p.enregistreur or "", key=siens[1],
                              placeholder="Inconnu", label_visibility="collapsed")  # fmt: skip
            with droite:
                composants.texte(f"{textes.enregistrements(p.n)}, "
                                 f"{textes.periode(p.debut, p.fin)}", "second")  # fmt: skip
                if "/" in p.site:
                    composants.texte(p.site.replace("/", " › "), "petit")
                if connus and lieu and dossiers.comme_connu(lieu, connus) not in connus:
                    composants.texte("Nouveau lieu", "petit")
                if reserve:  # le nom d'un point réservé ne se change plus une fois rangé
                    composants.texte("Réservé à l'évaluation : ce nom ne se changera plus.",
                                     "petit")  # fmt: skip


def _trop_aigus(projet: Projet, bilan: dossiers.Bilan) -> list[str]:
    """Des sons où la cible ne peut pas être, même si le modèle n'y signale rien."""
    dites = []
    for code, n in bilan.trop_aigus.items():
        ce_son = "ce son" if len(projet.cibles) == 1 else f"« {projet.cible(code).nom} »"
        tous = n == bilan.a_analyser and n > 1
        combien = "Ces enregistrements" if tous else textes.enregistrements(n)
        dites.append(f"{combien} {'ne peut' if n < 2 else 'ne peuvent'} pas contenir {ce_son} : "
                     f"{textes.TROP_AIGU}.")  # fmt: skip
    return dites


def _remarques(bilan: dossiers.Bilan) -> None:
    """Ce que les nombres ne disent pas ; rien quand il n'y a rien à dire."""
    lignes = []
    if n := bilan.sans_date:
        lignes.append(f"{textes.enregistrements(n)} sans date : "
                      + ("il sera analysé, mais n'entrera pas dans les courbes." if n < 2 else
                         "ils seront analysés, mais n'entreront pas dans les courbes.")
                      )  # fmt: skip
    if n := bilan.dates_fausses:
        lignes.append(f"{textes.enregistrements(n)} {'daté' if n < 2 else 'datés'} d'avant 2000 ou "
                      "d'après aujourd'hui : l'horloge de l'enregistreur était sans doute à "
                      f"régler. {'Il comptera' if n < 2 else 'Ils compteront'} comme sans "
                      "date.")  # fmt: skip
    if n := bilan.doubles:
        lignes.append(f"{textes.compte(n, 'copie')} en double, "
                      f"{'laissée' if n < 2 else 'laissées'} de côté.")  # fmt: skip
    if n := bilan.ecartes:
        lignes.append(f"{textes.enregistrements(n)} déjà {'écarté' if n < 2 else 'écartés'} par le "
                      "contrôle des sons.")  # fmt: skip
    if n := sum(bilan.autres_formats.values()):
        formats = ", ".join(sorted(bilan.autres_formats))
        lignes.append(f"{textes.compte(n, 'fichier')} dans un format que l'application ne lit pas "
                      f"({formats}).")  # fmt: skip
    for ligne in lignes:
        composants.texte(ligne, "second")
    if bilan.illisibles:
        if bilan.du_projet:
            composants.texte("Les fichiers introuvables sont sur un disque débranché, ou dans un "
                             "dossier déplacé. Choisissez ce dossier pour les retrouver.",
                             "second")  # fmt: skip
        if longs := sum(raison == dossiers.CHEMIN_TROP_LONG for _, raison in bilan.illisibles):
            composants.texte(
                f"{textes.compte(longs, 'son a', 'sons ont')} un chemin trop long pour Windows. "
                "Raccourcissez les noms de leurs dossiers, puis choisissez à nouveau celui-ci.",
                "second",
            )  # fmt: skip
        _dire_les_fermes(bilan.illisibles, "puis choisissez à nouveau celui-ci")
        _dire_les_courts(bilan.illisibles)
        _voir_laisses(bilan.illisibles, bilan.du_projet)
    if n := len(bilan.conflits):
        composants.texte(
            f"{textes.compte(n, 'fichier')} {'porte' if n < 2 else 'portent'} le nom d'un autre "
            "enregistrement du projet, avec un contenu différent. "
            f"{'Il ne sera pas analysé.' if n < 2 else 'Ils ne seront pas analysés.'}", "second",
        )  # fmt: skip
        with st.expander("Voir la liste des noms en double"):
            for chemin in bilan.conflits[:200]:
                composants.texte(chemin, "petit")


def _mot_laisses(fichiers: list[tuple[str, str]], du_projet: bool = False) -> str:
    """Ce que sont ces fichiers, accordé : illisibles, introuvables, ou un mélange avec des sons
    trop courts, qui se lisent."""
    s = "" if len(fichiers) < 2 else "s"
    if any(raison == dossiers.TROP_COURT for _, raison in fichiers):
        return f"laissé{s} de côté"
    return ("introuvable" if du_projet else "illisible") + s


def _separer(
    laisses: list[tuple[str, str]],
) -> tuple[list[tuple[str, str]], list[tuple[str, str]]]:
    """Les fichiers laissés de côté, et les dossiers qui n'ont pas pu être ouverts."""
    fermes = [x for x in laisses if x[1] in dossiers.DOSSIERS_FERMES]
    return [x for x in laisses if x not in fermes], fermes


def _dire_les_fermes(laisses: list[tuple[str, str]], suite: str) -> None:
    """Un dossier fermé n'est pas un son : on ne sait pas combien il en contient."""
    remedes = {
        dossiers.DOSSIER_TROP_LONG: "Chemin trop long pour Windows : raccourcissez les noms des "
                                    "dossiers",
        dossiers.DOSSIER_MAL_NOMME: "Nom qui finit par un point ou une espace : renommez, sans ce "
                                    "dernier signe",
        dossiers.DOSSIER_FERME: "Vérifiez que vous pouvez l'ouvrir vous-même",
    }  # fmt: skip
    for raison, remede in remedes.items():
        if n := sum(r == raison for _, r in laisses):
            composants.texte(
                f"{textes.compte(n, 'dossier n’a', 'dossiers n’ont')} pas pu être "
                f"{'ouvert' if n < 2 else 'ouverts'} : tous {'ses' if n < 2 else 'leurs'} sons "
                f"manquent. {remede}, {suite}.", "second",
            )  # fmt: skip


def _dire_les_courts(fichiers: list[tuple[str, str]]) -> None:
    if n := sum(raison == dossiers.TROP_COURT for _, raison in fichiers):
        composants.texte(f"{textes.compte(n, 'son dure', 'sons durent')} moins d'une seconde : "
                         f"{'il n’est pas analysé' if n < 2 else 'ils ne sont pas analysés'}.",
                         "second")  # fmt: skip


def _voir_laisses(fichiers: list[tuple[str, str]], du_projet: bool = False) -> None:
    mots = f"fichier{'' if len(fichiers) < 2 else 's'} {_mot_laisses(fichiers, du_projet)}"
    mots = f"{'le' if len(fichiers) < 2 else 'les'} {mots}"
    if _separer(fichiers)[1]:
        mots = "ce qui est laissé de côté"
    with st.expander(textes.typo(f"Voir {mots}")):
        dites = (dossiers.TROP_COURT, *dossiers.DOSSIERS_FERMES)
        for chemin, raison in fichiers[:200]:
            composants.texte(f"{chemin} : {raison}" if raison in dites else chemin, "petit")
        if len(fichiers) > 200:
            composants.texte(f"et {textes.nombre(len(fichiers) - 200)} autres", "petit")


def _duree(bilan: dossiers.Bilan) -> None:
    if bilan.duree_estimee_s is None:
        composants.texte("Durée inconnue : elle s'affichera après quelques minutes.")
        return
    duree = textes.majuscule(_duree_dite(bilan.duree_estimee_s))
    if bilan.duree_mesuree_ici:
        composants.texte(f"{duree} sur cet ordinateur.")
    else:
        composants.texte(f"{duree}, à la vitesse des analyses passées de ce projet.")


@composants.morceau(run_every=10)
def _branchement(bilan: dossiers.Bilan) -> None:
    if not machine.secteur().branche:
        composants.texte("Branchez l'ordinateur avant de lancer.")
    if "amovible" in bilan.avertissements:
        composants.texte(
            "Ce dossier est sur une carte ou une clé. Copiez-le d'abord sur un disque : une fois "
            "la carte retirée, les résultats restent, mais les sons ne s'écoutent plus.",
        )  # fmt: skip


def _dossier_vide(projet: Projet, bilan: dossiers.Bilan) -> None:
    formats = (projet.cfg.get("audio") or {}).get("suffixes") or (".wav", ".flac")
    if bilan.illisibles:
        courts = any(raison == dossiers.TROP_COURT for _, raison in bilan.illisibles)
        composants.texte(f"Aucun son de ce dossier ne peut être {'analysé' if courts else 'lu'}.")
        _remarques(bilan)
        _bouton_choisir("Choisir un autre dossier", principal=True)
        _saisie(projet)
        return
    composants.texte("Aucun enregistrement dans ce dossier. L'application lit les fichiers "
                     f"{' et '.join(formats)}.")  # fmt: skip
    if bilan.autres_formats:
        autres = ", ".join(f"{textes.nombre(n)} {ext}" for ext, n in bilan.autres_formats.items())
        composants.texte(f"Il contient des sons à convertir d'abord : {autres}.", "second")
    _bouton_choisir("Choisir un autre dossier", principal=True)
    _saisie(projet)


def _rien_a_faire(projet: Projet, bilan: dossiers.Bilan) -> None:
    n = bilan.deja_analyses
    if n and not dossiers.modeles_en_service(projet):
        composants.texte("Cet enregistrement est déjà préparé." if n == 1 else
                         f"Ces {textes.nombre(n)} enregistrements sont déjà "
                         "préparés.")  # fmt: skip
    elif n == 1:
        composants.texte("Cet enregistrement a déjà été analysé par ce modèle.")
    elif n:
        composants.texte(f"Ces {textes.nombre(n)} enregistrements ont déjà été analysés par ce "
                         "modèle.")  # fmt: skip
    else:
        composants.texte("Rien à analyser dans ce dossier.")
    _remarques(bilan)
    with st.container(horizontal=True):
        if n and st.button("Voir sur la carte", key="nat_ana_carte", type="primary"):
            dossiers.abandonner_bilan(projet)
            contexte.aller("carte")
        _bouton_choisir("Choisir un autre dossier", principal=not n)
    _saisie(projet)


# --- 3. En cours ----------------------------------------------------------------------------------


def _en_cours(a: analyse.Analyse) -> None:
    st.session_state["nat_ana_part"] = None
    if st.session_state.get("nat_ana_arret") == str(a.travail):
        composants.titre("Arrêt en cours…", f"{analyse.GARDE}.")
        _avancement(str(a.travail), muet=True)
        return
    composants.titre(f"{a.mot} en cours", a.nom)
    _avancement(str(a.travail))
    composants.texte("Laissez l'ordinateur allumé, branché et ouvert. Vous pouvez fermer cette "
                     "page : le calcul continue.")  # fmt: skip
    if not st.session_state.get("nat_ana_confirmer"):
        if st.button("Arrêter", key="nat_ana_arreter"):
            st.session_state["nat_ana_confirmer"] = True
            st.rerun()
        return
    composants.texte(f"Arrêter maintenant ? {analyse.GARDE} : la reprise les refera.")
    with st.container(horizontal=True):
        if st.button("Arrêter", key="nat_ana_arreter_oui"):
            analyse.arreter(contexte.projet())
            st.session_state.pop("nat_ana_confirmer")
            st.session_state["nat_ana_arret"] = str(a.travail)
            st.rerun()
        if st.button("Continuer", key="nat_ana_arreter_non"):
            st.session_state.pop("nat_ana_confirmer")
            st.rerun()


@composants.morceau(run_every=2)
def _avancement(travail: str, muet: bool = False) -> None:
    """Suit le calcul et refait la page quand il finit ; `muet` : sans rien écrire."""
    a = analyse.a_montrer(contexte.projet())
    if a is None or not a.en_cours or str(a.travail) != travail:
        st.session_state.pop("nat_ana_confirmer", None)
        st.session_state.pop("nat_ana_arret", None)
        st.rerun()
    if muet:
        return
    part = min(1.0, a.fait / a.total) if a.total else 0.0
    vue = int(100 * part) if a.etape == "encodage" else a.etape
    avant, st.session_state["nat_ana_part"] = st.session_state.get("nat_ana_part"), vue
    if avant is not None and avant != vue:  # le bandeau, hors de ce fragment, dit la même chose
        st.rerun()
    if not machine.secteur().branche:
        composants.texte("L'ordinateur est sur batterie : branchez-le.")
    st.progress(part if a.etape in ("preparation", "demarrage", "encodage") else 1.0)
    if a.etape == "preparation":
        composants.texte("Préparation…", "second")
    elif a.etape == "demarrage":
        composants.texte("Démarrage : le premier résultat peut demander une minute…", "second")
    elif a.etape == "encodage":
        reste = "Estimation du temps restant…" if a.reste_s is None else (
            f"Encore {_duree_dite(a.reste_s)}.")  # fmt: skip
        composants.texte(f"{textes.enregistrements(a.fait)} sur {textes.nombre(a.total)}. "
                         f"{reste}", "second")  # fmt: skip
    else:
        composants.texte("Dernière étape…", "second")


# --- 4. Résultat ----------------------------------------------------------------------------------


def _reprendre(projet: Projet, a: analyse.Analyse) -> None:
    st.session_state.pop(REFUS, None)
    try:
        analyse.reprendre(projet, a)
    except ErreurClaire as e:
        st.session_state[REFUS] = e
    st.rerun()


def _resultat(projet: Projet, a: analyse.Analyse) -> None:
    analyse.montrer(a)
    if a.etat == analyse.FINIE:
        _fini(projet, a)
        return
    if a.etat == calculs.STOPPED:
        composants.titre(f"{a.mot} arrêtée", a.nom)
    elif a.etat == calculs.LOST:
        composants.titre(f"{a.mot} interrompue", a.nom)
    else:
        composants.titre(f"{a.mot} inachevée", a.nom)
        composants.erreur(a.erreur)
    refus = st.session_state.get(REFUS)
    encore = refus is not None and a.erreur is not None and refus.quoi == a.erreur.quoi
    n = analyse.faits(projet, a)
    composants.texte(f"{textes.enregistrements(n)} sur {textes.nombre(a.total)} "
                     f"{'est fait' if n < 2 else 'sont faits'}.")  # fmt: skip
    if encore:  # la même erreur, déjà écrite au-dessus
        composants.texte("La reprise vient d'échouer pour la même raison.")
    else:
        _refus()
    with st.container(horizontal=True):
        if st.button("Reprendre", key="nat_ana_reprendre", type="primary"):
            _reprendre(projet, a)
        if st.button("Plus tard", key="nat_ana_plus_tard"):
            st.session_state.pop(REFUS, None)
            analyse.refermer(projet, a)
            st.rerun()


def _fini(projet: Projet, a: analyse.Analyse) -> None:
    r = a.resume
    if not r["cibles"]:
        _pret(projet, a)
        return
    premiere = r["cibles"][0]
    composants.titre("Analyse terminée", a.nom)
    n, lieux = premiere["n_analyses"], premiere["n_points"]
    if n:
        composants.texte(f"{textes.enregistrements(n)} {'analysé' if n < 2 else 'analysés'}, à "
                         f"{textes.points(lieux)}.")  # fmt: skip
    trouves = {c["cible"]: c for c in r["cibles"]}
    if len(projet.cibles) == 1:
        composants.texte(_trouve(premiere, False))
    else:  # chaque son est nommé, même celui que rien n'a cherché
        for cible in projet.cibles:
            c = trouves.get(cible.code)
            composants.texte(
                f"{textes.majuscule(cible.nom)} : "
                + (_trouve(c, True) if c else "aucun modèle en service, rien n'a été cherché.")
            )
    _de_cote(a)
    a_passer = _depasses(projet, r["cibles"])
    with st.container(horizontal=True):
        if a_passer is not None and st.button("Mettre la carte à jour", key="nat_ana_passer",
                                              type="primary"):  # fmt: skip
            analyse.refermer(projet, a)
            entrainement.passer(projet, a_passer)
            contexte.aller("carte")
        if st.button("Voir sur la carte", key="nat_ana_carte",
                     type="secondary" if a_passer else "primary"):  # fmt: skip
            analyse.refermer(projet, a)  # vu : le bandeau cesse d'en parler
            _sur_la_carte(a)
        if st.button("Analyser un autre dossier", key="nat_ana_autre"):
            analyse.refermer(projet, a)
            st.rerun()
    _fini_le(r)


def _depasses(projet: Projet, cibles: list[dict[str, Any]]) -> modeles.Modele | None:
    """Un autre modèle a été mis en service depuis cette analyse : le dit, et rend celui qu'il reste
    à passer sur ces sons."""
    a_passer = None
    for c in cibles:
        servi = modeles.en_service(projet, c["cible"])
        if servi is None or servi.id == c["modele"]:
            continue
        nom = next((m.nom for m in modeles.lister(projet, c["cible"]) if m.id == c["modele"]), None)
        composants.texte(f"Analysé par {nom or 'un modèle'}, qui n'est plus en service : "
                         f"{servi.nom} l'a remplacé.", "second")  # fmt: skip
        if entrainement.reste(donnees.charger(projet, c["cible"], servi)).prets:
            a_passer = a_passer or servi
    return None if contexte.carte_en_retard() else a_passer


def _fini_le(r: dict[str, Any]) -> None:
    fini = datetime.fromisoformat(r["fini_le"])
    composants.texte(f"Terminée le {textes.moment(fini)}.", "petit")


def _pret(projet: Projet, a: analyse.Analyse) -> None:
    """Sans modèle : la préparation est finie, l'écoute est la suite."""
    r, n = a.resume, a.resume["n_prets"]
    composants.titre("Préparation terminée", a.nom)
    composants.texte(f"{textes.enregistrements(n)} {'prêt' if n < 2 else 'prêts'} à écouter, à "
                     f"{textes.points(len(r['points']))}. Vos réponses serviront à créer un "
                     "modèle, dans l'onglet Modèles.")  # fmt: skip
    _de_cote(a)
    with st.container(horizontal=True):
        if n and st.button("Écouter quelques enregistrements", key="nat_ana_ecouter",
                           type="primary"):  # fmt: skip
            analyse.refermer(projet, a)
            contexte.actualiser()
            contexte.aller("ecoute", objectif="parcourir")
        if st.button("Choisir un autre dossier", key="nat_ana_autre"):
            analyse.refermer(projet, a)
            st.rerun()
    _fini_le(r)


def _sur_la_carte(a: analyse.Analyse) -> None:
    """La carte, limitée aux points de cette analyse."""
    from kit.naturaliste.ecrans import carte

    contexte.actualiser()
    vue = contexte.vue()
    carte.limiter(a.nom, analyse.points(vue, a), vue.points)
    contexte.aller("carte")


def _trouve(c: dict[str, Any], suite: bool) -> str:
    if not c["conclut"]:
        phrase = "ce modèle ne permet pas de conclure."
    elif not c["n_analyses"]:
        phrase = "aucun résultat à montrer."
    else:
        isoles = c.get("n_isoles") or 0  # une analyse d'avant ne les comptait pas
        signaux = textes.compte(isoles, "signal isolé", "signaux isolés")
        if c["n_detections"]:
            phrase = (f"{textes.enregistrements(c['n_detections'])} avec détection, à "
                      f"{textes.points(c['n_points_detection'])}")  # fmt: skip
            phrase += f" ; et {signaux}." if isoles else "."
        elif isoles:
            phrase = (f"aucune détection franche ; {signaux} à vérifier, à "
                      f"{textes.points(c['n_points_isoles'])}.")  # fmt: skip
        else:
            phrase = "aucune détection."
    return phrase if suite else textes.majuscule(phrase)


def _de_cote(a: analyse.Analyse) -> None:
    """Ce qui n'a pas de résultat à montrer, et pourquoi. Les fichiers déjà refusés avant de lancer
    en sont : la page de fin ne doit pas laisser croire que tout le dossier a été analysé."""
    r, laisses = a.resume, analyse.laisses(a)
    if n := r["n_reserves"]:
        composants.texte(f"{textes.enregistrements(n)} {'réservé' if n < 2 else 'réservés'} à "
                         "l'évaluation du modèle : rien n'en est montré.", "second")  # fmt: skip
    if n := r["n_ecartes"]:
        composants.texte(f"{textes.enregistrements(n)} {'écarté' if n < 2 else 'écartés'} par le "
                         "contrôle des sons (silence, son étouffé ou durée anormale).",
                         "second")  # fmt: skip
    if n := r["n_illisibles"] - len(r.get("illisibles") or ()):  # seul leur nombre est gardé
        composants.texte(f"{textes.enregistrements(n)} {'illisible' if n < 2 else 'illisibles'}.",
                         "second")  # fmt: skip
    if laisses:
        du_projet = a.nom == dossiers.DU_PROJET
        fichiers, _ = _separer(laisses)
        if fichiers:
            composants.texte(f"{textes.compte(len(fichiers), 'fichier')} "
                             f"{_mot_laisses(fichiers, du_projet)}.", "second")  # fmt: skip
        _dire_les_fermes(laisses, "puis analysez à nouveau ce dossier")
        _voir_laisses(laisses, du_projet)
