"""Écran « Modèles » : le modèle en service, comment l'améliorer, les autres, l'historique.

Trois vues sous la même adresse : l'atelier ; `?modele=ID`, la fiche d'un modèle ;
`?comparer=ID`, ce modèle face à celui en service. Un identifiant périmé ramène à l'atelier. Rien
n'est mesuré sur le jeu réservé tant qu'on n'a pas ouvert une comparaison.
"""

from __future__ import annotations

import streamlit as st

from kit.naturaliste import composants, contexte, donnees, entrainement, modeles, qualite, textes
from kit.naturaliste.donnees import Vue
from kit.naturaliste.entrainement import Fiche
from kit.naturaliste.erreurs import ErreurClaire
from kit.naturaliste.fichiers import illisible
from kit.naturaliste.modeles import Modele

DIT = "nat_modeles_dit"  # ce qui vient d'être fait, dit une fois
HAUT = "nat_modeles_haut"
NOM_MAX = 40


def afficher() -> None:
    vue = contexte.vue()
    connus = modeles.lister(vue.projet, vue.cible)
    # `HAUT` : un entraînement vient de finir, et c'est en haut de la page que son modèle s'annonce.
    with composants.page_large():
        for parametre, ouvrir in (("comparer", _comparer), ("modele", _fiche)):
            demande = contexte.parametre(parametre)
            choisi = next((m for m in connus if m.id == demande), None)
            if choisi is not None:
                ouvrir(vue, choisi)
                break
        else:
            _atelier(vue, connus)
    # Après la page : devant elle, ce script vide abaissait le titre. `HAUT` : un entraînement vient
    # de finir, et c'est en haut que son modèle s'annonce.
    composants.remonter(f"{contexte.parametre('modele')}|{contexte.parametre('comparer')}|"
                        f"{st.session_state.get(HAUT, 0)}")  # fmt: skip


# --- L'atelier ------------------------------------------------------------------------------------


def _atelier(vue: Vue, connus: list[Modele]) -> None:
    # À plusieurs sons, le choix juste au-dessous dit déjà lequel.
    seul = f" Son cherché : {vue.nom_cible}." if len(vue.projet.cibles) == 1 else ""
    composants.titre("Modèles", textes.EXPLICATION_MODELE + seul)
    composants.choix_cible()
    if dit := st.session_state.pop(DIT, None):
        composants.texte(dit)
    if illisible(modeles.fichier(vue.projet)):
        composants.texte("Le fichier qui garde les noms des modèles et le choix du modèle en "
                         "service ne se lit pas : vérifiez les deux. Il sera mis de côté, sans "
                         "être effacé, au prochain changement.")  # fmt: skip
    nouveau = _a_comparer(vue, connus)
    assez = nouveau is not None and entrainement.departageables(vue.projet, vue.modele, nouveau)
    if assez:  # sinon il s'annonce plus bas, avec les autres : rien à décider ici
        dit, action = st.columns([3, 1], vertical_alignment="center")
        with dit:
            composants.texte(f"{nouveau.nom} est prêt. {vue.modele.nom} reste en service.")
        with action.container(horizontal_alignment="right"):
            if st.button(textes.litteral(f"Comparer avec {vue.modele.nom}"), type="primary",
                         key="nat_comparer_nouveau"):  # fmt: skip
                contexte.aller("modeles", comparer=nouveau.id)
    faits = entrainement.historique(vue.projet, vue.cible)
    servi = vue.modele
    autres = [m for m in reversed(connus) if not m.en_service]
    if servi is None and autres:  # en choisir un passe avant tout le reste
        composants.titre("Aucun modèle en service", niveau=2)
        for m in autres:
            _ligne(vue, m)
    elif servi is not None:
        depuis = next((f.le for f in reversed(faits) if f.modele.id == servi.id), None)
        quand = f"En service depuis le {_jour(depuis)}" if depuis else "En service"
        _description(vue, entrainement.fiche(vue.projet, servi), quand)
        _carte_a_jour(vue)
    if connus:
        composants.filet()
    _ameliorer(vue, connus, assez)
    if servi is not None and autres:
        composants.filet()
        composants.titre(
            "Autres modèles",
            "Leurs nombres ne viennent pas toujours des mêmes enregistrements : seule une "
            "comparaison départage deux modèles.", 2,
        )  # fmt: skip
        if nouveau is not None and not assez:
            encore = "" if entrainement.sans_recours(vue.projet, vue.modele, nouveau) else "encore "
            composants.texte(f"{nouveau.nom} est prêt, mais on ne peut pas {encore}le départager "
                             f"de {vue.modele.nom}. {_pour_trancher(vue, nouveau)}")  # fmt: skip
        for m in autres:
            _ligne(vue, m)
    if faits:
        _historique(vue, faits)


def _description(vue: Vue, f: Fiche, quand: str) -> None:
    """Le nom, la qualité et ses limites : le même bloc pour le modèle en service et une fiche."""
    with st.container(horizontal=True, vertical_alignment="top"):
        with st.container():
            composants.titre(f.modele.nom, quand, 2)
        if not vue.projet.lecture_seule:
            _renommer(vue, f.modele)
    if f.modele.seuil is None:
        composants.texte(
            "Ce modèle ne permet pas de conclure : aucun réglage ne limite assez ses fausses "
            "alertes. D'autres écoutes peuvent y remédier."
        )
    q = f.qualite
    if q is None:
        if f.modele.seuil is not None:
            composants.texte("Qualité non mesurée.", "second")
        return
    composants.nombres(qualite.nombres(q))
    with st.container(gap="xsmall"):
        if dites := qualite.fausses_alertes_ailleurs(q, f.autre):
            composants.texte(dites)
        composants.texte(" ".join(filter(None, (qualite.source(q), qualite.fragilite(q)))),
                         "second")  # fmt: skip
        if limite := qualite.flatteuse(q):
            composants.texte(limite)
        for phrase in _points_forts(f, q)[0]:
            composants.texte(phrase)
    with st.expander("Conditions de la mesure", key=f"nat_conditions_{f.modele.id}"):
        for ligne in (*_points_forts(f, q)[1], *_conditions(f, q)):
            composants.texte(ligne, "second")


def _points_forts(f: Fiche, q: qualite.Qualite) -> tuple[list[str], list[str]]:
    """(les sites qui se distinguent, ce qu'il faut en dire quand il n'y en a pas). Le détail par
    site d'une mesure réservée dirait le résultat de points tenus cachés."""
    q = f.autre if q.groupes is None and f.autre else q
    trouves = qualite.points_forts(q)
    if trouves is None:
        return [], ["Points forts et points faibles : pas mesurés pour ce modèle."]
    if phrases := [*trouves[0], *trouves[1]]:
        return phrases, []
    if not q.groupes_juges:
        return [], ["Pas assez d'écoutes pour distinguer des points forts et des points faibles."]
    return [], ["Aucun site ne se distingue nettement, en mieux ou en moins bien."]


def _conditions(f: Fiche, q: qualite.Qualite) -> list[str]:
    nom = qualite.nom_unites(f.modele.unite, f.modele.extrait_s)
    lignes = [f"Mesure du {_jour(q.le)}."]
    if f.fausses_alertes_max is not None:
        lignes.append(
            f"Réglage demandé : au plus {textes.nombre(f.fausses_alertes_max)} fausses alertes "
            f"pour 100 {nom} sans ce son."
        )
    elif f.presences_min is not None:
        lignes.append(
            f"Réglage demandé : signaler au moins {textes.nombre(100 * f.presences_min)} {nom} "
            "où ce son est présent, sur 100."
        )
    elif f.precision_min is not None:
        lignes.append(
            f"Réglage demandé : au moins {textes.nombre(100 * f.precision_min)} {nom} avec ce son "
            "sur 100 signalés."
        )
        if f.precision_tenue and f.rapport_min:
            tenue = textes.nombre(round(100 * f.precision_tenue, 1))
            lignes.append(
                f"Ce réglage a été relevé à {tenue} sur 100, pour qu'un passage avec ce son soit "
                f"signalé au moins {textes.nombre(f.rapport_min)} fois plus souvent qu'un autre."
            )
    if q.unite is None:
        lignes.append(
            "Ces nombres comptent des passages : sur de longs enregistrements, la part "
            "d'enregistrements signalés à tort est plus grande."
        )
    if f.modele.seuil_etat == "provisional":
        lignes.append("Réglage provisoire : trop peu d'écoutes pour le vérifier.")
    if f.autre is not None:
        dits = " ; ".join(f"{v} {quoi}" for v, quoi in qualite.nombres(f.autre))
        lignes.append(f"Autre mesure. {qualite.source(f.autre)} {dits}.")
    if q.classement is not None:
        note = f"{q.classement:.2f}".replace(".", ",")
        lignes.append(f"Note de classement, de 0 à 1 : {note}.")
    lignes.append(
        "Les nombres entre parenthèses disent l'incertitude (intervalle à 95 %), pour des points "
        "d'écoute semblables à ceux-ci. Avec peu d'emplacements, elle est plus grande encore. Un "
        "emplacement est un site et un enregistreur : deux périodes au même endroit comptent pour "
        "un."
    )
    lignes.append("Dans un lieu ou une saison très différents, le modèle peut faire moins bien.")
    if f.reglages_changes:
        lignes.append(
            "Les réglages du projet ont changé depuis l'entraînement de ce modèle : ils serviront "
            "au prochain."
        )
    return lignes


def _renommer(vue: Vue, m: Modele) -> None:
    with st.popover("Renommer", type="tertiary", key=f"nat_renommer_{m.id}"):
        nom = st.text_input("Nom du modèle", m.nom, max_chars=NOM_MAX, key=f"nat_nom_{m.id}")
        if not st.button("Enregistrer", key=f"nat_nommer_{m.id}"):
            return
        pris = {a.nom.casefold() for a in modeles.lister(vue.projet, vue.cible) if a.id != m.id}
        if not nom.strip():
            composants.texte("Écrivez un nom.", "erreur")
        elif nom.strip().casefold() in pris:
            composants.texte("Un autre modèle porte déjà ce nom.", "erreur")
        else:
            modeles.renommer(vue.projet, m, nom)
            contexte.actualiser()
            st.rerun()


def _carte_a_jour(vue: Vue) -> None:
    """Un modèle tout juste mis en service n'a pas vu tous les enregistrements déjà préparés."""
    calculs = entrainement.travail(vue.projet), contexte.analyse()
    if vue.projet.lecture_seule or any(c is not None and c.en_cours for c in calculs):
        return
    n = entrainement.reste(vue).prets
    if not n:
        return
    pluriel = "n'ont pas encore été analysés" if n > 1 else "n'a pas encore été analysé"
    composants.texte(f"{textes.enregistrements(n)} {pluriel} par ce modèle : ils sont en gris sur "
                     "la carte.")  # fmt: skip
    if st.button("Mettre la carte à jour", key="nat_passer"):
        entrainement.passer(vue.projet, vue.modele)
        st.rerun()


# --- Améliorer ------------------------------------------------------------------------------------


def _ameliorer(vue: Vue, connus: list[Modele], a_comparer: bool) -> None:
    ferme = vue.projet.lecture_seule
    composants.titre("Écoutes du projet" if ferme else "Améliorer le modèle" if connus else
                     "Créer un modèle", niveau=2)  # fmt: skip
    e = entrainement.ecoutes(vue)
    if not ferme:  # ce qu'il y a à faire d'abord : plus bas, le bouton sortait de l'écran
        _conseiller(vue, connus, a_comparer, e)
    if not connus and not (e.avec or e.sans or e.nouvelles):  # quatre zéros n'apprennent rien
        return
    composants.nombres([
        (textes.nombre(e.avec), "enregistrement où ce son est entendu" if e.avec < 2 else
         "enregistrements où ce son est entendu"),
        (textes.nombre(e.sans), f"{'écouté' if e.sans < 2 else 'écoutés'} en entier sans "
         "l'entendre"),
        (textes.nombre(e.lieux),
         f"{'emplacement' if e.lieux < 2 else 'emplacements'} où il est entendu"),
        *([] if ferme else [(textes.nombre(e.nouvelles), _mot_nouvelles(e))]),
    ])  # fmt: skip
    if e.lieux < (vue.points["n_entendus"] > vue.points["n_entendus_reserves"]).sum():
        composants.texte("Un emplacement est un site et un enregistreur : deux périodes au même "
                         "endroit comptent pour un.", "petit")  # fmt: skip
    if e.reserves:
        mot = "réservé" if e.reserves < 2 else "réservés"
        composants.texte(f"Sans compter {textes.enregistrements(e.reserves)} {mot} à l'évaluation, "
                         f"à {textes.emplacements(e.lieux_reserves)}.", "second")  # fmt: skip
    if e.a_preparer and not ferme:
        un, fait = e.a_preparer == 1, "analysé" if vue.modele else "préparé"
        composants.texte(
            f"{textes.enregistrements(e.a_preparer)} "
            + (f"écouté n'a pas encore été {fait} : il ne servira" if un else
               f"écoutés n'ont pas encore été {fait}s : ils ne serviront")
            + " pas à l'entraînement.", "second",
        )  # fmt: skip


def _mot_nouvelles(e: entrainement.Ecoutes) -> str:
    if e.dernier is None:
        return "écouté en tout" if e.nouvelles < 2 else "écoutés en tout"
    # Pas « depuis Modèle 1 » : un son écouté avant lui, et préparé après, en est aussi.
    return ("écoute nouvelle" if e.nouvelles < 2 else "écoutes nouvelles") + \
        " pour le prochain modèle"  # fmt: skip


def _conseiller(vue: Vue, connus: list[Modele], a_comparer: bool, e: entrainement.Ecoutes) -> None:
    travail = entrainement.travail(vue.projet)
    if travail is not None and travail.en_cours:
        _en_cours()
        return
    refus = entrainement.refus(vue, e)
    if travail is not None and travail.cible == vue.cible:
        _dire_coupe(vue, travail, refus)
    c = entrainement.conseil(vue, e)
    with st.container(gap="xsmall"):
        composants.texte(c.raison)
        # Avant la première écoute, le conseil suffit.
        if refus not in (None, c.raison) and (connus or e.avec or e.sans or e.commences):
            composants.texte(refus, "second")
    # Un seul bouton vert par page : ce qu'on conseille, sauf s'il y a d'abord un modèle à choisir.
    choisir_d_abord = a_comparer or (vue.modele is None and bool(connus))
    with st.container(horizontal=True):
        if c.entrainer:
            _entrainer(vue, connus, principal=not choisir_d_abord)
        if st.button(textes.typo(c.action), key="nat_conseil", type="secondary"
                     if choisir_d_abord or c.entrainer else "primary"):  # fmt: skip
            if c.objectif is None:
                contexte.aller(c.page)
            contexte.aller("ecoute", objectif=c.objectif, point=c.point)
        if refus is None and not c.entrainer:
            _entrainer(vue, connus, principal=False)


def _dire_coupe(vue: Vue, travail: entrainement.Travail, refus: str | None) -> None:
    """Le dernier calcul, s'il n'est pas allé au bout. « Relancez-le » seulement si son bouton est
    sur la page."""
    if travail.erreur is not None:
        e, encore = travail.erreur, refus is None
        if travail.genre == entrainement.PASSER:
            encore = entrainement.reste(vue).prets > 0
        elif travail.genre == entrainement.MESURER:
            encore = travail.a_mesurer is not None
        suite = f"{e.que_faire} Relancez-le." if encore and e.que_faire == entrainement.INTACTS \
            else e.que_faire  # fmt: skip
        composants.erreur(ErreurClaire(e.quoi, suite, e.detail))
    if (m := travail.a_mesurer) is not None:
        composants.texte(f"{m.nom} est prêt, mais le calcul s'est arrêté avant de mesurer sa "
                         "qualité.")  # fmt: skip
        if st.button(textes.litteral(f"Mesurer {m.nom}"), key="nat_mesurer"):
            entrainement.mesurer(vue.projet, m)
            st.rerun()


def _entrainer(vue: Vue, connus: list[Modele], principal: bool) -> None:
    if st.button("Entraîner un nouveau modèle" if connus else "Entraîner le modèle",
                 key="nat_entrainer", type="primary" if principal else "secondary"):  # fmt: skip
        entrainement.entrainer(vue.projet, vue.cible)
        st.rerun()


def _pour_trancher(vue: Vue, nouveau: Modele) -> str:
    if entrainement.sans_recours(vue.projet, vue.modele, nouveau):
        return SANS_RECOURS
    if (m := entrainement.a_mesurer_d_abord(vue.projet, vue.modele, nouveau)) is not None:
        return (f"Le calcul s'est arrêté avant de mesurer la qualité de {m.nom} : mesurez-la "
                "d'abord, dans l'onglet Modèles.")  # fmt: skip
    return _il_faut()


SANS_RECOURS = (
    "Il manque à l'un de ces modèles, ou aux deux, la mesure que l'application fait à "
    "l'entraînement : sans enregistrements réservés, écouter davantage n'y changera rien. Deux "
    "modèles entraînés et mesurés dans l'application, eux, se comparent."
)


def _il_faut() -> str:
    n = entrainement.lieux_necessaires()
    return (f"Pour trancher, il faut ce son entendu à {n} emplacements, et des enregistrements "
            f"sans lui à {n} emplacements : écoutez à des endroits nouveaux.")  # fmt: skip


def _a_comparer(vue: Vue, connus: list[Modele]) -> Modele | None:
    """Le modèle le plus récent, s'il attend encore d'être comparé à celui en service."""
    dernier = max(connus, key=lambda m: m.cree_le, default=None)
    if vue.projet.lecture_seule or vue.modele is None or dernier is None or dernier.en_service:
        return None
    if dernier.cree_le < vue.modele.cree_le or modeles.refuse(vue.projet, dernier):
        return None
    if entrainement.deja_comparees(vue.projet, dernier):
        return None
    return dernier


@composants.morceau(run_every=2.0)
def _en_cours() -> None:
    travail = entrainement.travail(contexte.projet())
    if travail is None or not travail.en_cours:
        if travail is not None and travail.genre == entrainement.ENTRAINER and not travail.erreur:
            st.session_state[HAUT] = st.session_state.get(HAUT, 0) + 1
        st.rerun(scope="app")
        return
    passe = travail.genre == entrainement.PASSER
    quoi = "Mise à jour de la carte en cours" if passe else \
        f"{entrainement.MOTS[travail.genre]} en cours"  # fmt: skip
    suite = (
        "Les points se colorent à la fin du calcul."
        if passe
        else "Le modèle en service ne change pas."
        if contexte.vue().modele
        else ""
    )
    composants.texte(f"{quoi}, depuis {textes.duree(travail.secondes)}.")
    composants.texte(
        f"{suite} Vous pouvez continuer à utiliser l'application, ou la fermer ; laissez "
        "l'ordinateur allumé.", "second",
    )  # fmt: skip
    if st.button("Arrêter", key="nat_arreter_modele"):
        entrainement.arreter(contexte.projet())


# --- Les autres modèles, l'historique -------------------------------------------------------------


def _ligne(vue: Vue, m: Modele) -> None:
    f = entrainement.fiche(vue.projet, m)
    nom, mesure, action = st.columns([2, 5, 2], vertical_alignment="center")
    with nom, st.container(gap=None, key=f"nat_autres_{m.id}"):
        if st.button(
            textes.litteral(m.nom),
            type="tertiary",
            key=f"nat_fiche_{m.id}",
            icon=":material/chevron_right:",
            icon_position="right",
        ):
            contexte.aller("modeles", modele=m.id)
        composants.texte(_jour(m.cree_le), "petit")
    with mesure, st.container(gap="xxsmall"):
        if f.qualite is None:
            composants.texte("Qualité non mesurée.", "second")
        else:
            _en_lignes(f)
    if vue.projet.lecture_seule:
        return
    with action, st.container(horizontal_alignment="right"):
        if vue.modele is None:
            if st.button("Mettre en service", key=f"nat_servir_{m.id}", type="primary"):
                _servir(vue, m)
        elif st.button("Comparer", key=f"nat_comparer_{m.id}"):
            contexte.aller("modeles", comparer=m.id)


def _en_lignes(f: Fiche) -> None:
    for valeur, quoi in qualite.nombres(f.qualite):
        composants.texte(f"{valeur} {quoi}", "second")
    if dites := qualite.fausses_alertes_ailleurs(f.qualite, f.autre):
        composants.texte(dites, "second")


def _historique(vue: Vue, faits: list[entrainement.MiseEnService]) -> None:
    with st.expander("Historique"):
        for f in reversed(faits):
            quoi = f"{f.modele.nom} remplace {f.avant.nom}" if f.avant else (
                f"{f.modele.nom} est mis en service")  # fmt: skip
            par = f", par {f.par}" if f.par else ""
            composants.texte(f"{_jour(f.le)} : {quoi}{par}.", "second")
        avant = next(
            (f.avant for f in reversed(faits) if vue.modele and f.modele.id == vue.modele.id), None
        )
        if avant is not None and not vue.projet.lecture_seule and st.button(
            textes.litteral(f"Revenir à {avant.nom}"), key="nat_revenir"
        ):  # fmt: skip
            _servir(vue, avant)


def _servir(vue: Vue, m: Modele) -> None:
    """Met `m` en service, puis le passe sur ce qui est déjà préparé, pour que la carte suive."""
    from kit.naturaliste.ecoute import derniere_personne

    entrainement.mettre_en_service(vue.projet, m, derniere_personne(vue.projet) or None)
    contexte.actualiser()  # même pendant une analyse, où la vue est figée
    st.session_state[DIT] = f"{m.nom} est en service."
    if vue.modele is not None:
        st.session_state[DIT] += f" Pour revenir à {vue.modele.nom}, ouvrez l'historique, plus bas."
    if entrainement.reste(donnees.charger(vue.projet, vue.cible, m)).prets:
        try:
            entrainement.passer(vue.projet, m)
        except ErreurClaire:  # une analyse tourne : l'atelier garde le bouton de mise à jour
            pass
    contexte.aller("modeles")


# --- La fiche d'un modèle -------------------------------------------------------------------------


def _fiche(vue: Vue, m: Modele) -> None:
    composants.retour("modeles", "Modèles")
    quand = f"Entraîné le {_jour(m.cree_le)}" + (", en service" if m.en_service else "")
    _description(vue, entrainement.fiche(vue.projet, m), quand)
    if m.en_service or vue.projet.lecture_seule:
        return
    if vue.modele is not None:
        if st.button(
            textes.litteral(f"Comparer avec {vue.modele.nom}"),
            type="primary",
            key="nat_comparer_fiche",
        ):
            contexte.aller("modeles", comparer=m.id)
    elif st.button("Mettre en service", type="primary", key="nat_servir"):
        _servir(vue, m)


# --- Comparer -------------------------------------------------------------------------------------


def _comparer(vue: Vue, m: Modele) -> None:
    composants.retour("modeles", "Modèles")
    servi = vue.modele
    if servi is None or m.en_service or vue.projet.lecture_seule:
        _description(vue, entrainement.fiche(vue.projet, m), f"Entraîné le {_jour(m.cree_le)}")
        return
    composants.titre(f"{m.nom} ou {servi.nom} ?")
    comparaison = None
    try:
        with st.spinner(textes.typo("Mesure des deux modèles…")):
            comparaison = entrainement.comparer(vue.projet, servi, m)
    except ErreurClaire as e:
        composants.erreur(e)
    if comparaison is not None:
        _verdict(comparaison)
    else:
        _sans_comparaison(vue, servi, m)
    composants.filet()
    _consequences(vue, m)
    # Sans raison démontrée de changer, garder est le choix sûr : il est vert, et en premier.
    # Meilleur d'un côté et moins bon de l'autre : c'est une préférence, aucun des deux n'est vert.
    verdict = comparaison.verdict if comparaison else None
    changer, garder = verdict == entrainement.MEILLEUR, verdict != entrainement.PARTAGE
    with st.container(horizontal=True):
        premier, second = st.container(width="content"), st.container(width="content")
        with premier if changer else second:
            if st.button("Mettre en service" if comparaison else
                         "Mettre en service sans comparaison", key="nat_servir",
                         type="primary" if changer else "secondary"):  # fmt: skip
                _servir(vue, m)
        with second if changer else premier:
            if st.button(textes.litteral(f"Garder {servi.nom}"), key="nat_garder",
                         type="primary" if garder and not changer else "secondary"):  # fmt: skip
                modeles.refuser(vue.projet, m)
                contexte.actualiser()
                contexte.aller("modeles")


def _jour(instant: str) -> str:
    return textes.jour(textes.date_locale(instant))


def _sans_comparaison(vue: Vue, servi: Modele, m: Modele) -> None:
    """Faute de pouvoir les départager : ce qu'on sait de chacun, et pourquoi cela ne suffit pas."""
    fiches = [entrainement.fiche(vue.projet, x) for x in (servi, m)]
    for colonne, f, role in zip(
        st.columns(2, gap="large"), fiches, ("En service", f"Entraîné le {_jour(m.cree_le)}"),
        strict=True,
    ):  # fmt: skip
        with colonne:
            composants.titre(f.modele.nom, role, 2)
            if f.qualite is None:
                composants.texte("Qualité non mesurée.", "second")
            else:
                _en_lignes(f)
    composants.texte(
        "Ces nombres ne viennent pas des mêmes enregistrements : ils ne départagent pas les deux "
        "modèles." if all(f.qualite for f in fiches) else
        f"Rien ne dit que {m.nom} fasse mieux que {servi.nom}."
    )  # fmt: skip
    composants.texte(_pour_trancher(vue, m))


# (écart, sens) : ce qu'on en dit, du plus grave au plus favorable.
CONSTATS = (
    (entrainement.ALERTES, -1, "signale {} à tort"),
    (entrainement.PRESENCES, -1, "retrouve {} de présences"),
    (entrainement.CLASSEMENT, -1, "classe moins bien les enregistrements"),
    (entrainement.PRESENCES, 1, "retrouve {} de présences"),
    (entrainement.ALERTES, 1, "signale {} à tort"),
    (entrainement.CLASSEMENT, 1, "classe mieux les enregistrements"),
)
BEAUCOUP = 0.2  # 20 enregistrements de plus, ou de moins, sur 100


def _constats(c: entrainement.Comparaison) -> list[str]:
    """Les écarts démontrés, le plus défavorable au nouveau modèle d'abord."""
    phrases = []
    for nom, sens, phrase in CONSTATS:
        e = c.ecarts[nom]
        if e.sens == sens:
            mot = "plus" if e.ecart > 0 else "moins"
            phrases.append(phrase.format(f"beaucoup {mot}" if abs(e.ecart) >= BEAUCOUP else mot))
    return phrases


def _titre_du_verdict(c: entrainement.Comparaison) -> tuple[str, str | None]:
    if c.verdict == entrainement.TROP_PEU:
        return ("Trop peu d'emplacements pour les départager.",
                f"{textes.majuscule(textes.emplacements(c.lieux_avec))} avec ce son, "
                f"{textes.nombre(c.lieux_sans)} sans. {_il_faut()}")  # fmt: skip
    constats = _constats(c)
    if not constats:
        return ("Pas de différence démontrée.", "Des écoutes à d'autres emplacements rendraient la "
                "comparaison plus nette.")  # fmt: skip
    if c.verdict in (entrainement.MEILLEUR, entrainement.MOINS_BON):
        mot = "meilleur" if c.verdict == entrainement.MEILLEUR else "moins bon"
        return (f"{c.nouveau.nom} est {mot} que {c.ancien.nom}.",
                f"Il {' et '.join(constats)}.")  # fmt: skip
    suite = f"Il {' et '.join(constats[1:])}." if constats[1:] else None
    return f"{c.nouveau.nom} {constats[0]}.", suite


def _verdict(c: entrainement.Comparaison) -> None:
    composants.titre(*_titre_du_verdict(c), niveau=2)
    for colonne, m, q, role in zip(
        st.columns(2, gap="large"), (c.ancien, c.nouveau),
        (c.qualite_ancien, c.qualite_nouveau),
        ("En service", f"Entraîné le {_jour(c.nouveau.cree_le)}"), strict=True,
    ):  # fmt: skip
        with colonne:
            composants.titre(m.nom, role, 3)
            composants.nombres(qualite.nombres(q))
    q = c.qualite_nouveau
    combien = (f"{textes.nombre(q.n_avec)} avec ce son, à {textes.emplacements(q.lieux_avec)}, et "
               f"{textes.nombre(q.n_sans)} sans, sur {textes.emplacements(c.lieux)} en "
               "tout")  # fmt: skip
    if c.reservee:
        avant = c.rang - 1  # les comparaisons déjà faites sur ces enregistrements
        composants.texte(
            "Mesuré sur les mêmes enregistrements réservés, que ni l'un ni l'autre n'a appris : "
            f"{combien}."
            + (f" Ils ont déjà servi à choisir {textes.nombre(avant)} fois : le résultat peut "
               "paraître meilleur qu'il n'est." if avant else ""), "second",
        )  # fmt: skip
    else:
        composants.texte(
            f"Estimé sur les écoutes que les deux modèles ont en commun : {combien}. Chacun y est "
            "jugé à des emplacements qu'il n'avait pas appris. Des enregistrements réservés "
            "donneraient une mesure plus sûre.", "second",
        )  # fmt: skip
    for limite in (qualite.fragilite(q), qualite.flatteuse(q)):
        if limite:
            composants.texte(limite)
    with st.expander(textes.typo("Comment le verdict est rendu")):
        composants.texte(
            "Chaque modèle est jugé à son propre réglage : ce qu'il signale à tort, les présences "
            "qu'il retrouve, puis l'ordre dans lequel il classe les enregistrements. Un écart ne "
            "compte que s'il tient quand on change les emplacements tirés. Il faut au moins "
            f"{entrainement.lieux_necessaires()} emplacements avec ce son, et autant sans.",
            "second",
        )  # fmt: skip
        for nom, quoi, cent in (
            (entrainement.ALERTES, "Signalés à tort, sur 100", 100),
            (entrainement.PRESENCES, "Présences signalées, sur 100", 100),
            (entrainement.CLASSEMENT, "Note de classement, de 0 à 1", 1),
        ):
            e = c.ecarts[nom]
            ligne = f"{quoi} : écart de {_signe(e.ecart, cent)}"
            if c.verdict != entrainement.TROP_PEU:
                ligne += f" (entre {_signe(e.bas, cent)} et {_signe(e.haut, cent)})"
            composants.texte(f"{ligne}.", "second")


def _signe(x: float, cent: int = 1) -> str:
    dit = f"{x:+.2f}" if cent == 1 else f"{100 * x:+.0f}"
    return "0" if not float(dit) else dit.replace(".", ",").replace("-", "\u2212")


def _consequences(vue: Vue, m: Modele) -> None:
    r = entrainement.reste(donnees.charger(vue.projet, vue.cible, m))
    composants.titre(f"Si vous mettez {m.nom} en service", niveau=3)
    composants.texte("Vos écoutes et les présences confirmées à l'oreille ne changent pas. "
                     "Vous pourrez revenir en arrière.")  # fmt: skip
    if r.prets:
        composants.texte(
            f"{textes.enregistrements(r.prets)} "
            + ("sera analysé" if r.prets == 1 else "seront analysés")
            + " à nouveau par ce modèle. D'ici là, ils seront en gris sur la carte."
        )
