"""Écran « Fiche d'un point », ouvert avec `?point=<identifiant>` : ce que l'on sait du point, le
programme d'enregistrement, les nombres, les courbes et la liste des enregistrements."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from kit.naturaliste import (
    composants,
    contexte,
    courbes,
    dossiers,
    ecoute,
    figures,
    points,
    positions,
    textes,
)
from kit.naturaliste.donnees import Vue, ecoutable
from kit.naturaliste.ecrans import analyser
from kit.naturaliste.erreurs import ErreurClaire

SANS_BARRE = {"displayModeBar": False}
LIGNES = 11  # d'enregistrements, montrées sans défiler


def afficher() -> None:
    if (rid := st.session_state.pop("nat_fiche_renommee", None)) is not None:
        rec = contexte.vue().enregistrements  # le point a changé d'identifiant avec son nom
        contexte.aller("point", point=rec.loc[rec["id"] == rid, "point"].iloc[0])
    vue = contexte.vue()
    p = vue.point(contexte.parametre("point"))
    with composants.page_large():
        composants.retour("carte", "Carte")
        if p is None:
            composants.titre("Ce point n'existe plus")
            composants.texte("Ses enregistrements ont pu être complétés. Choisissez-le de nouveau "
                             "sur la carte.", "second")  # fmt: skip
            return
        _entete(vue, p)
        if p["n_analyses"]:  # « 0 analysé » serait faux pour un point réservé
            composants.filet()
            _nombres(vue, p)
            composants.filet()
            _courbes(vue, p)
        elif p["n_utilisables"] and (raison := courbes.empechement(vue, p["id"])):
            composants.filet()
            composants.texte(raison, "second")
        composants.filet()
        _enregistrements(vue, p)


def _entete(vue: Vue, p: pd.Series) -> None:
    protocole = textes.protocole(points.protocole(vue.du_point(p["id"])))
    periode = textes.majuscule(textes.periode(p["debut"], p["fin"]))
    with st.container(key="nat_fiche_entete"):
        gauche, droite = st.columns([3, 1], gap="large", vertical_alignment="top")
    with gauche:
        with st.container(gap="xxsmall"):
            if len(vue.projet.cibles) == 1:  # à plusieurs, le sélecteur le dit
                composants.texte(textes.majuscule(vue.nom_cible), "second")
            composants.titre(textes.nom_point(p), periode)
        if protocole:
            composants.texte(f"{textes.majuscule(protocole)}. Déduit des fichiers.", "second")
        composants.choix_cible()
        composants.etat(p)
        if nuances := textes.precisions(p, vue.heures):
            composants.texte(" ".join(nuances), "second")
        if p["etat"] == "masquee":
            composants.texte(vue.garde.raison or "", "second")
    with droite:
        if ecoute.a_confirmes(vue, p["id"]):
            if st.button("Écouter les passages confirmés", type="primary", width="stretch",
                         key="nat_fiche_confirmes"):  # fmt: skip
                contexte.aller("ecoute", point=p["id"], objectif="confirmes")
        elif p["n_analyses"] or p["n_douteux"]:
            if st.button(textes.action_ecoute(p), type="primary", width="stretch",
                         key="nat_fiche_ecouter"):  # fmt: skip
                contexte.aller("ecoute", point=p["id"], objectif="confirmer")
        elif textes.a_analyser(p) and contexte.carte_en_retard():
            composants.texte("Ce point attend le passage du nouveau modèle.", "second")
        elif (
            textes.a_analyser(p)
            and vue.modele is not None
            and not vue.projet.lecture_seule
            and st.button("Analyser", type="primary", width="stretch", key="nat_fiche_analyser")
        ):
            analyser.commencer(vue, p["id"])
        if p["n_utilisables"] and not vue.garde.scores_masques and st.button(
            "Autres écoutes", width="stretch", key="nat_fiche_autres"
        ):  # fmt: skip
            contexte.aller("ecoute", point=p["id"])
        with st.container(horizontal=True, gap="medium"):
            if dossiers.se_renomme(vue.projet, vue.garde, vue.du_point(p["id"])) and st.button(
                "Corriger le lieu", type="tertiary", key="nat_fiche_lieu"
            ):  # fmt: skip
                _corriger_le_lieu(vue, p)
            placee = pd.notna(p["latitude"]) and p["position"] != positions.INVENTEE
            if st.button("Position" if placee else "Donner sa position", type="tertiary",
                         key="nat_fiche_position"):  # fmt: skip
                donner_la_position(vue, p)


@st.dialog("Corriger le lieu")
def _corriger_le_lieu(vue: Vue, p: pd.Series) -> None:
    n = int(p["n_enregistrements"])
    quoi = "cet enregistrement" if n < 2 else f"les {textes.nombre(n)} enregistrements de ce point"
    composants.texte(f"Pour {quoi}. Vos écoutes ne changent pas.", "second")
    lieu = st.text_input("Lieu", p["site"], key="nat_lieu_nom", max_chars=80)
    micro = st.text_input("Enregistreur", p["enregistreur"], key="nat_lieu_micro", max_chars=80)
    composants.proposer_noms(dossiers.lieux(vue.projet)[0], "nat_lieu_nom")
    if not st.button("Enregistrer", type="primary", key="nat_lieu_ok"):
        return
    siens = list(vue.du_point(p["id"])["id"])
    try:
        dossiers.renommer(vue.projet, siens, lieu, micro)
    except ErreurClaire as e:
        composants.erreur(e)
        return
    contexte.actualiser()
    st.session_state["nat_fiche_renommee"] = siens[0]
    st.rerun()  # changer d'adresse depuis la fenêtre ferait perdre le clic suivant


@st.dialog("Position du point")
def donner_la_position(vue: Vue, p: pd.Series) -> None:
    placee = pd.notna(p["latitude"]) and p["position"] != positions.INVENTEE
    composants.texte("En degrés, ou comme sur un GPS.", "second")
    if vue.projet.lecture_seule:
        composants.texte("Le projet ne change pas : cette position reste sur cet ordinateur.",
                         "second")  # fmt: skip
    ecrites = [str(p[c]).replace(".", ",") if placee else "" for c in ("latitude", "longitude")]
    a, b = st.columns(2)
    latitude = a.text_input("Latitude", ecrites[0], key="nat_position_lat", max_chars=30,
                            placeholder=textes.typo(positions.EXEMPLES["latitude"]))  # fmt: skip
    longitude = b.text_input("Longitude", ecrites[1], key="nat_position_lon", max_chars=30,
                             placeholder=textes.typo(positions.EXEMPLES["longitude"]))  # fmt: skip
    ecrit = p["id"], latitude, longitude
    if st.button("Enregistrer", type="primary", key="nat_position_ok"):
        st.session_state["nat_position_ecrite"] = ecrit
    elif st.session_state.get("nat_position_ecrite") != ecrit:
        return
    try:
        positions.poser(vue.projet, vue.points, *ecrit,
                        meme_loin=st.session_state.get("nat_position_sur", False))  # fmt: skip
    except positions.PositionLointaine as e:
        composants.erreur(e)
        st.button("Enregistrer quand même", key="nat_position_sur")
        return
    except ErreurClaire as e:
        composants.erreur(e)
        return
    del st.session_state["nat_position_ecrite"]
    contexte.actualiser()
    if not placee:  # comme à l'import : le filtre d'une analyse cacherait les autres points placés
        st.session_state.get("nat_filtres", {}).pop("analyse", None)
    st.rerun()


def _nombres(vue: Vue, p: pd.Series) -> None:
    """Ce que la phrase d'état ne dit pas déjà ; un zéro n'apprend rien, sauf « 0 écouté »."""
    n = int(p["n_analyses"])
    dits = {"confirmee": {"n_entendus"}, "aucune": {"n_ecoutes", "n_ecoutes_partiel"},
            "probable": {"n_detections"}}  # fmt: skip
    if p["etat"] == "a_verifier":
        dits["a_verifier"] = {"n_detections", "n_isoles"}  # l'un dans la phrase, l'autre dessous
    valeurs = []
    if p["etat"] == "confirmee" or n != p["n_enregistrements"]:
        sur = f", sur {textes.nombre(int(p['n_enregistrements']))}" \
            if n != p["n_enregistrements"] else ""  # fmt: skip
        mots = "enregistrement analysé" if n < 2 else "enregistrements analysés"
        valeurs.append((textes.nombre(n), mots + sur))
    valeurs += [
        (textes.nombre(int(p[c])), un if p[c] < 2 else plusieurs)
        for c, un, plusieurs in (
            ("n_ecoutes", "écouté en entier", "écoutés en entier"),
            ("n_ecoutes_partiel", "écouté en partie", "écoutés en partie"),
            ("n_detections", "détection à vérifier", "détections à vérifier"),
            ("n_isoles", "signal isolé", "signaux isolés"),
            ("n_entendus", "confirmé à l'oreille", "confirmés à l'oreille"),
        ) if c not in dits.get(p["etat"], ()) and (p[c] or c == "n_ecoutes")
        and (vue.conclut or c not in ("n_detections", "n_isoles"))
    ]  # fmt: skip
    if notes := int(p["n_notes"]):
        sans = ", sans les détections écartées" if p["n_dementis"] or p["n_isoles_dementis"] else ""
        valeurs += [
            (textes.note(p["score_max"]), f"score le plus haut, sur 10{sans}"),
            (textes.note(p["score_moyen"]),
             f"score moyen, sur {textes.enregistrements(notes)}{sans}"),
        ]  # fmt: skip
    composants.nombres(valeurs)
    if notes:
        composants.texte(textes.explication_score(vue), "petit")


def _courbes(vue: Vue, p: pd.Series) -> None:
    if raison := courbes.empechement(vue, p["id"]):
        composants.texte(raison, "second")
        return
    decoupes = courbes.decoupes(vue, p["id"])
    composants.titre("Détections", textes.AVEC_DETECTION, niveau=2)
    heures = courbes.par_heure(vue, p["id"])
    if not heures["k"].sum():  # des marges sur des zéros passeraient pour des détections
        jours = courbes.par_jour(vue, p["id"])
        composants.texte(courbes.rien(p, heures, jours))
        return
    mois = courbes.par_mois(vue, p["id"])
    niveau = courbes.niveau_fausses_alertes(vue, p["id"])
    jours = courbes.par_jour(vue, p["id"]) if isinstance(mois, str) else None
    par_jour = courbes.niveau_par_jour(vue, p["id"]) if jours is None else None
    haut = None  # la même échelle pour deux courbes qui montrent la même part
    if jours is not None and not decoupes:
        haut = max(figures.sommet(heures, niveau), figures.sommet(jours))
    with st.container(key="nat_fiche_courbes"):
        gauche, droite = st.columns(2, gap="large")
        with gauche:
            quoi = "heures d'enregistrement" if decoupes else "enregistrements"
            composants.titre("Selon l'heure", f"Part des {quoi} avec détection, en "
                             f"{courbes.heures_du_lieu(vue, p['jeu'])}", niveau=3)  # fmt: skip
            favorables = vue.projet.cible(vue.cible).heures
            st.plotly_chart(figures.selon_l_heure(heures, favorables, niveau, haut, decoupes),
                            theme=None, key="nat_courbe_heure", config=SANS_BARRE)  # fmt: skip
        with droite:
            if jours is None:
                composants.titre("Selon la saison", "Part des jours avec au moins une détection",
                                 niveau=3)  # fmt: skip
                figure = figures.selon_le_mois(mois, par_jour)
            else:
                composants.titre("Jour après jour", "Part des enregistrements avec détection",
                                 niveau=3)  # fmt: skip
                figure = figures.selon_le_jour(jours, haut)
            st.plotly_chart(figure, theme=None, key="nat_courbe_saison", config=SANS_BARRE)
    series = pd.concat([heures, mois if jours is None else jours])
    series = series[series["n"] > 0]
    # Le reste se lit sur le dessin même.
    remarques = ["Un long fichier compte à chacune de ses heures."] if decoupes else []
    if series["bas"].isna().any():
        remarques.append("Rond vide : moins de trois jours, pas de marge.")
    if jours is not None:
        remarques.append(str(mois))
    elif courbes.effort_inegal(vue, p["id"]):
        remarques.append("Les jours n'ont pas tous autant d'enregistrements : comparer les mois "
                         "avec prudence.")  # fmt: skip
    if remarques:
        composants.texte(" ".join(remarques), "petit")
    with st.expander("Voir les nombres"):
        calcul = []
        if series["bas"].notna().any():
            calcul.append("La marge d'incertitude est à 95 %, calculée sur les jours.")
        if niveau is not None:
            combien = (f"à ce point, au plus {textes.nombre(int(p['alertes_attendues']))} "
                       f"enregistrements sur {textes.nombre(int(p['n_analyses']))}, soit "
                       f"{figures.au_plus(niveau)}")  # fmt: skip
            if par_jour is not None:  # une seule erreur dans la journée marque le jour
                combien += f" ; donc au plus {figures.au_plus(par_jour)} des jours"
            calcul.append(f"Fausses alertes attendues : {combien}.")
        if calcul:
            composants.texte(" ".join(calcul), "petit")
        a, b = st.columns(2, gap="large")
        a.dataframe(_en_table(heures, [f"{h} h" for h in heures["heure"]], "Heure",
                              "Heures analysées" if decoupes else "Analysés"),
                    hide_index=True, height=300)  # fmt: skip
        serie, colonne = (mois, "mois") if jours is None else (jours, "jour")
        noms = [f"{d:%m/%Y}" if jours is None else f"{d:%d/%m/%Y}" for d in serie[colonne]]
        b.dataframe(_en_table(serie, noms, textes.majuscule(colonne),
                              "Jours analysés" if jours is None else "Analysés"),
                    hide_index=True, height=300)  # fmt: skip


def _en_table(serie: pd.DataFrame, noms: list[str], titre: str, unite: str) -> pd.DataFrame:
    marges = [f"{figures.pourcent(a)} à {figures.pourcent(b)}" if a == a else ""
              for a, b in zip(serie["bas"], serie["haut"], strict=True)]  # fmt: skip
    t = pd.DataFrame({
        titre: noms, "Avec détection": serie["k"], unite: serie["n"],
        "Part": [figures.pourcent(x) if x == x else "" for x in serie["part"]], "Marge": marges,
    })  # fmt: skip
    return t[serie["n"] > 0]


# Ce qui range la table de la fiche, et dans quel sens : les plus hauts scores, les plus longs.
ORDRES = {"note": ("Score", False), "debut_local": ("Date", True), "duree_s": ("Durée", False)}


def _ordre(r: pd.DataFrame) -> str:
    """Ce qui range la table. Choisi au-dessus, et non d'un clic sur un titre, que l'application ne
    voit pas : « Enregistrement suivant » suit ainsi la même liste."""
    utiles = [c for c in ORDRES if r[c].nunique() > 1] or ["debut_local"]
    if len(utiles) < 2:
        return utiles[0]
    retenu = st.session_state.get("nat_fiche_ordonner")
    choisi = st.segmented_control(
        "Ranger par", utiles, format_func=lambda c: ORDRES[c][0], required=True,
        default=retenu if retenu in utiles else utiles[0], key="nat_fiche_par",
    )  # fmt: skip
    st.session_state["nat_fiche_ordonner"] = choisi
    return choisi


def _enregistrements(vue: Vue, p: pd.Series) -> None:
    r = vue.du_point(p["id"])
    aide = "" if r["reserve"].all() else "Cliquez sur une ligne pour l'écouter."
    gauche, droite = st.columns([3, 1], vertical_alignment="bottom")
    with gauche:
        composants.titre("Enregistrements", f"{textes.nombre(len(r))} en tout. {aide}"
                         if len(r) > LIGNES else aide, niveau=2)  # fmt: skip
    with droite.container(horizontal_alignment="right"):
        par = _ordre(r)
    r = r.sort_values([par, "debut_local"], ascending=[ORDRES[par][1], True], kind="stable",
                      na_position="last") if par != "debut_local" else \
        r.sort_values(["debut_local", "chemin"], kind="stable", na_position="last")  # fmt: skip
    remarque = r["ecoute"].map(textes.ECOUTES)
    remarque = remarque.mask(r["ecarte"], "Son inutilisable").mask(r["sourd"], "Son trop aigu")
    remarque = remarque.mask(r["reserve"], "Réservé")
    avec_notes, sans_date = r["note"].notna().any(), r["debut_local"].isna()
    titre_duree, durees = textes.durees(r["duree_s"])
    table = pd.DataFrame({"quand": r["debut_local"], "fichier": r["chemin"].map(
        textes.nom_de_fichier), "score": textes.notes(r["note"]), "ecoute": remarque,
        "duree": durees})  # fmt: skip

    # Une table par point et par ordre : reprise de l'un à l'autre, elle perd le premier clic.
    cle = f"nat_fiche_lignes_{p['id']}_{par}"

    def choisie() -> None:
        rang = composants.ligne_choisie(st.session_state[cle].selection.cells)
        if rang is not None:
            st.session_state["nat_fiche_son"] = r["id"].iloc[rang]
            st.session_state["nat_fiche_ordre"] = (p["id"], list(r.loc[~r["reserve"], "id"]))

    c = st.column_config
    st.dataframe(
        composants.avec_marge(table), key=cle, on_select=choisie,
        selection_mode="single-cell",
        hide_index=True, width="stretch", height=35 * (len(table) + 1) + 3
        if len(table) <= LIGNES else 35 * LIGNES + 55,  # coupée au milieu d'une ligne : ça défile
        placeholder="", column_order=[*composants.MARGE, *([] if sans_date.all() else ["quand"]),
                                      *(["fichier"] if sans_date.any() else []),
                                      *(["score"] if avec_notes else []), "ecoute", "duree"],
        column_config=composants.MARGE | {
            "quand": c.DatetimeColumn("Date et heure", format="DD/MM/YYYY HH:mm",
                                      width=170 if sans_date.any() else 330),
            "fichier": c.TextColumn("Fichier", width=330 if sans_date.all() else 160),
            "duree": c.TextColumn(titre_duree, width=230),
            "score": c.TextColumn("Score", help="Sur 10", width=200),
            "ecoute": c.TextColumn("Écoute", width=317 if avec_notes else 517),
        },
    )  # fmt: skip
    son = st.session_state.pop("nat_fiche_son", None)
    if son is None:
        if (
            st.session_state.get("nat_arrivee")
            and (st.session_state.pop("nat_fiche_ordre", None) or (None,))[0] == p["id"]
        ):  # retour d'un enregistrement : la page se rouvre à sa table
            composants.script("setTimeout(() => document"
                              ".querySelector('[class*=st-key-nat_fiche_lignes]')"
                              "?.scrollIntoView({block: 'center'}), 300)", "table")  # fmt: skip
        return
    if ecoutable(vue, son):
        contexte.aller("ecoute", point=p["id"], enregistrement=son)
    composants.texte("Cet enregistrement sert à évaluer le modèle : il ne s'écoute pas ici.",
                     "second")  # fmt: skip
