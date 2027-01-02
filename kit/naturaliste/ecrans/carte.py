"""Écran « Carte » : les points d'écoute, ce que l'on sait de chacun, et les mêmes données en liste,
en arborescence ou en tableau (`exploration`). À droite de la carte, la réponse en une phrase et la
légende ; le point choisi prend leur place. Les trois autres vues prennent toute la largeur, et un
point choisi y ouvre sa fiche.

La carte n'appelle pas le réseau. Le plan en ligne se choisit à chaque ouverture, il n'est jamais
retenu : la zone regardée part chez un tiers, et un collègue a pu cocher la case la veille.
"""

from __future__ import annotations

import urllib.request
from collections.abc import Sequence

import pandas as pd
import streamlit as st

from kit.naturaliste import (
    composants,
    contexte,
    dossiers,
    ecoute,
    entrainement,
    export,
    figures,
    modeles,
    positions,
    textes,
)
from kit.naturaliste.donnees import Vue
from kit.naturaliste.ecrans import analyser, exploration, importer, point
from kit.naturaliste.erreurs import ErreurClaire

ILLISIBLE = "La table des positions ne se lit plus : importez-la de nouveau."
CARTE, LISTE, ARBRE, TABLEAU = "Carte", "Liste", "Arborescence", "Tableau"
CSS = """<style>
/* Ce qui entoure la carte, en hauteur ; les phrases au-dessus d'elle prennent leur place. */
body {--nat-avis:0px;--nat-lecture:0px}
body:has(.st-key-nat_avis) {--nat-avis:48px}
body:has(.nat-ligne) {--nat-lecture:52px}
.st-key-nat_fond_carte {min-height:340px;flex:none!important;
  height:calc(100vh - 252px - var(--nat-avis) - var(--nat-lecture))!important}
/* Jamais plus étroite que `figures.PLUS_ETROITE` : des points en sortaient. */
.st-key-nat_fond_carte {max-height:calc((100vw - 128px)*.7/ETROITE)}
@media (max-width:900px) {  /* la réponse est alors sous la carte : `style.CSS` */
  .st-key-nat_fond_carte {min-height:0;max-height:min(52vh,calc((100vw - 64px)/ETROITE))}
}
.st-key-nat_fond_carte>div, .st-key-nat_fond_carte [data-testid="stFullScreenFrame"],
.st-key-nat_fond_carte [data-testid="stFullScreenFrame"]>div,
.st-key-nat_fond_carte [data-testid="stPlotlyChart"],
.st-key-nat_fond_carte [data-testid="stDeckGlJsonChart"] {height:100%!important}
.st-key-nat_fond_carte {border-radius:10px;overflow:hidden;position:relative}
.st-key-nat_fond_carte>div:has(.st-key-nat_mention),
.st-key-nat_fond_carte>div:has(.st-key-nat_script_echelle),
.st-key-nat_fond_carte>div:has(.st-key-nat_script_taille) {height:0!important;position:absolute}
.st-key-nat_mention {position:absolute!important;white-space:nowrap;top:10px;left:12px;z-index:10;
  background:#fff;
  border:1px solid #D2D2D7;padding:4px 8px;width:auto!important}
.st-key-nat_fond_carte>div:has(.st-key-nat_echelle) {position:absolute;left:16px;bottom:14px;
  width:auto!important;height:auto!important;z-index:10;pointer-events:none}
.st-key-nat_echelle div[aria-hidden] {box-sizing:border-box;border-bottom:2px solid #6E6E73;
  color:#6E6E73;font-size:13px;line-height:18px;white-space:nowrap}
.st-key-nat_choix_fond {width:320px}
.st-key-nat_cases_sites {max-height:168px;overflow-y:auto;flex-wrap:nowrap}
/* Streamlit donne le même rang au volet et aux listes qu'il contient, qui passaient dessous. */
[data-testid="stPopoverBody"] {z-index:1000050!important}
</style>""".replace("ETROITE", str(figures.PLUS_ETROITE))


# --- Choix d'un point -----------------------------------------------------------------------------


def choisir(ids: tuple[str, ...]) -> None:
    st.session_state["nat_choix"] = tuple(ids)


def _choisis(points: pd.DataFrame) -> pd.DataFrame:
    """Les lignes du choix en cours, s'il est encore à l'écran."""
    return points[points["id"].isin(st.session_state.get("nat_choix", ()))]


def _fermer() -> None:
    choisir(())
    st.session_state["nat_depuis"] = ()
    # Une clé neuve : le dessin oublie le signe agrandi.
    st.session_state["nat_tour"] = st.session_state.get("nat_tour", 0) + 1


# --- Filtres --------------------------------------------------------------------------------------


def _filtres() -> dict:
    return st.session_state.setdefault("nat_filtres", {})


def filtrer(points: pd.DataFrame, filtres: dict) -> pd.DataFrame:
    """Les points gardés. `etats` (des `textes.NOMS`), `sites` : listes, vides = tout ;
    `periode` : (début, fin), un point reste s'il a enregistré pendant une partie de ces dates ;
    `analyse` : (nom, points)."""
    garde = pd.Series(True, index=points.index)
    if analyse := filtres.get("analyse"):
        garde &= points["id"].isin(analyse[1])
    if etats := filtres.get("etats"):
        garde &= textes.libelles(points).isin(etats)
    if sites := filtres.get("sites"):
        garde &= points["site"].isin(sites)
    if len(filtres.get("periode") or ()) == 2:
        debut, fin = map(pd.Timestamp, filtres["periode"])
        garde &= (points["fin"] >= debut) & (points["debut"] <= fin)
    return points[garde]


def limiter(nom: str, points: Sequence[str], tous: pd.DataFrame) -> None:
    """Ne montrer que les points d'une analyse ; appelé par l'écran « Analyser ». Quand aucun d'eux
    n'a de position et que d'autres en ont (`tous` : la table des points), la carte reste entière et
    ils s'ouvrent à côté : limitée à eux, elle serait vide."""
    _tout_afficher()
    _fermer()
    places = tous["latitude"].notna()
    if points and places.any() and not (places & tous["id"].isin(points)).any():
        st.session_state["nat_vue_voulue"] = CARTE
        choisir(tuple(points))
        return
    if points:
        _filtres()["analyse"] = (nom, tuple(points))
    if len(points) == 1:
        choisir(tuple(points))


def _retenir(nom: str, options: Sequence) -> None:
    """Rien de coché ne filtre rien ; tout coché non plus."""
    coches = [o for o in options if st.session_state.get(f"nat_f_{nom}_{o}")]
    _filtres()[nom] = [] if len(coches) == len(options) else coches


def _retenir_periode(tout: tuple) -> None:
    valeur = (st.session_state["nat_f_du"], st.session_state["nat_f_au"])
    _filtres()["periode"] = () if valeur == tout else valeur


def _cases(titre: str, nom: str, options: Sequence[str], libelles: Sequence[str]) -> None:
    """Des cases plutôt qu'une liste déroulante : la liste de Streamlit s'ouvre hors du volet, et y
    cliquer le refermait à chaque choix."""
    composants.texte(titre, "petit")
    retenus = _filtres().get(nom, [])
    with st.container(key=f"nat_cases_{nom}", gap=None):
        for option, libelle in zip(options, libelles, strict=True):
            st.checkbox(textes.litteral(libelle), option in retenus, key=f"nat_f_{nom}_{option}",
                        on_change=_retenir, args=(nom, options))  # fmt: skip


def _tout_afficher() -> None:
    st.session_state["nat_filtres"] = {}
    for cle in [c for c in st.session_state if str(c).startswith("nat_f_")]:
        del st.session_state[cle]


def _filtrer(points: pd.DataFrame) -> None:
    """Seulement les filtres qui changeraient quelque chose. Les valeurs vivent hors des éléments de
    Streamlit, qui les oublient dès qu'on ouvre un autre écran."""
    filtres = _filtres()
    presents = set(textes.libelles(points))
    etats = [nom for nom in textes.NOMS if nom in presents]
    sites = sorted(points["site"].unique(), key=positions.sans_accent)
    debut, fin = points["debut"].min(), points["fin"].max()
    periodes = pd.notna(debut) and points[["debut", "fin"]].dropna().drop_duplicates().shape[0] > 1
    if len(etats) < 2 and len(sites) < 2 and not periodes:
        return
    n = sum(bool(v) for v in filtres.values())
    with st.popover(f"Filtrer ({n})" if n else "Filtrer", type="tertiary",
                    key="nat_filtrer", width="content"):  # fmt: skip
        if len(etats) > 1:
            _cases("État", "etats", etats, etats)
        if len(sites) > 1:
            _cases("Site", "sites", sites, sites)
        if periodes:
            a, b = debut.date(), fin.date()
            du, au = (min(max(d, a), b) for d in filtres.get("periode") or (a, b))
            # Deux dates et non un intervalle : le calendrier aussi referme le volet au clic,
            # et l'intervalle restait à moitié choisi.
            for colonne, nom, *bornes in zip(st.columns(2), ("Du", "Au"), (du, au), (a, du),
                                             (au, b), strict=True):  # fmt: skip
                colonne.date_input(nom, *bornes, format="DD/MM/YYYY", on_change=_retenir_periode,
                                   key=f"nat_f_{nom.lower()}", args=((a, b),))  # fmt: skip
        if n:
            st.button("Tout afficher", key="nat_f_tout", on_click=_tout_afficher)


# --- Exports --------------------------------------------------------------------------------------


def _exporter(vue: Vue, points: pd.DataFrame) -> None:
    formats = [("Pour Excel", "xlsx")]
    if points["latitude"].notna().any():
        formats = [("Pour QGIS", "gpkg"), *formats]

    def telecharger(nom: str, extension: str) -> None:
        st.download_button(
            nom, lambda: export.octets(vue, extension, points),
            export.nom_fichier(vue, f".{extension}", points), type="tertiary",
            on_click="ignore", key=f"nat_export_{extension}", icon=":material/download:",
        )  # fmt: skip

    with st.popover("Exporter", type="tertiary", key="nat_exporter", width="content"):
        composants.texte(f"{textes.points(len(points))}, ceux qui sont affichés.", "petit")
        for format_ in formats:
            telecharger(*format_)
        if len(formats) > 1:
            with st.expander("Autre format"):
                telecharger("GeoJSON", "geojson")
        else:
            composants.texte("Importez les positions pour exporter vers QGIS.", "petit")
        if len(formats) > 1 and (sans := int(points["latitude"].isna().sum())) > 0:
            composants.texte(f"{textes.points(sans)} sans position : dans le fichier Excel "
                             "seulement.", "petit")  # fmt: skip
        if (points["position"] == positions.INVENTEE).any():
            composants.texte("Le fichier porte la mention « positions inventées ».", "petit")


# --- La carte -------------------------------------------------------------------------------------


def _plan_repond() -> bool:
    """Le fournisseur du plan répond-il ? Une image du monde entier : rien n'est dit de la zone."""
    adresse = figures.TUILES.format(x=0, y=0, z=0)
    try:
        with urllib.request.urlopen(adresse, timeout=4) as reponse:
            return reponse.status == 200
    except (OSError, ValueError):
        return False


def _changer_de_fond() -> None:
    en_ligne = st.session_state["nat_fond"] == "ligne"
    st.session_state["nat_en_ligne"] = en_ligne
    st.session_state["nat_plan_muet"] = en_ligne and not _plan_repond()
    st.session_state["nat_depuis"] = st.session_state.get("nat_choix", ())


def _dessin(points: pd.DataFrame, tous: pd.DataFrame) -> None:
    """La carte, sur le fond choisi, et ce qui la règle dessous."""
    etat = st.session_state
    cadre = etat.get("nat_cadre")
    autour = points[points["id"].isin(cadre)] if cadre else points
    etendue = figures.etendue(autour if len(autour) else points)
    choix = etat.get("nat_choix", ())
    en_ligne = etat.get("nat_en_ligne", False)
    with st.container(key="nat_fond_carte", height="stretch"):
        if en_ligne:
            if (points["position"] == positions.INVENTEE).any():
                with st.container(key="nat_mention"):
                    composants.texte(textes.positions_inventees(points), "petit")
            cle = f"nat_carte_en_ligne_{etat.get('nat_tour', 0)}"

            def choisi_en_ligne() -> None:
                objets = etat[cle].selection.objects.get("points", [])
                choisir(tuple(objets[0]["ids"].split(",")) if objets else ())

            st.pydeck_chart(figures.en_ligne(points, etendue, choix), key=cle, height="stretch",
                            on_select=choisi_en_ligne, selection_mode="single-object")  # fmt: skip
        else:
            cle = f"nat_carte_{etat.get('nat_tour', 0)}"
            # Le dessin ne change pas quand on clique : un dessin neuf perdrait le zoom. L'anneau ne
            # sert donc qu'au point choisi avant que la carte s'affiche.
            if cle not in etat:
                etat["nat_depuis"] = choix

            def choisi() -> None:
                signes = etat[cle].selection.points
                ids = tuple(signes[0]["customdata"].split(",")) if signes else ()
                choisir(ids)
                if etat.get("nat_depuis"):
                    etat["nat_depuis"] = ids

            st.plotly_chart(
                figures.carte(points, etendue, etat.get("nat_depuis", ())), key=cle, theme=None,
                height="stretch", on_select=choisi, selection_mode="points",
                config={"displayModeBar": False, "scrollZoom": True, "doubleClick": "reset"},
            )  # fmt: skip
            _echelle(cle)
            _suivre_la_taille(cle)
    _sous_la_carte(tous, en_ligne)


def _echelle(cle: str) -> None:
    """La barre d'échelle, au coin de la carte quel que soit le cadrage. Tracée dans le dessin, elle
    partait avec lui quand on le déplaçait, et restait à « 10 km » après un zoom."""
    with st.container(key="nat_echelle"):
        st.html('<div aria-hidden="true"><span></span></div>')
    composants.script(
        f"/* {cle} */ const KM = {figures.KM_PAR_DEGRE};"
        + """
      const boite = document.querySelector('.st-key-nat_fond_carte');
      const barre = () => boite.querySelector('.st-key-nat_echelle div[aria-hidden]');
      const mesurer = () => {
        const dessin = boite.querySelector('.js-plotly-plot'), b = barre();
        const y = dessin?._fullLayout?.yaxis;
        if (!b) return;
        // Le premier dessin est plus haut que son cadre : pas d'échelle avant qu'il soit ajusté.
        const pret = y?._length && Math.abs(y._length - dessin.clientHeight) < 2;
        const km = pret ? Math.abs(y.range[1] - y.range[0]) * KM / y._length : 0;
        b.hidden = !(km > 0);
        if (b.hidden) return;
        const p = 10 ** Math.floor(Math.log10(120 * km));
        const long = [5, 2, 1].map(f => f * p).find(l => l <= 120 * km);
        const mots = long >= 1 ? `${long.toLocaleString('fr-FR')} km`
          : `${Math.round(1000 * long)} m`;
        if (b.firstElementChild.textContent !== mots) b.firstElementChild.textContent = mots;
        b.style.width = `${long / km}px`;
      };
      if (boite) {
        boite.natEchelle?.abort();
        const fin = boite.natEchelle = new AbortController();
        for (const quoi of ['wheel', 'pointermove', 'dblclick'])
          boite.addEventListener(quoi, () => requestAnimationFrame(mesurer),
                                 { capture: true, passive: true, signal: fin.signal });
        const suivre = setInterval(() => {  // le dessin arrive et se refait quand Plotly le veut
          if (fin.signal.aborted || !boite.isConnected) clearInterval(suivre); else mesurer();
        }, 250);
      }""",
        "echelle",
    )


def _suivre_la_taille(cle: str) -> None:
    """Fenêtre redimensionnée : Plotly resserre les points et ne revient pas en arrière. Tant que
    personne n'a déplacé ni zoomé la carte, on appuie sur « Recadrer »."""
    if st.session_state.get("nat_cadre"):
        return
    composants.script(
        f"/* {cle} */"
        + """
      const boite = document.querySelector('.st-key-nat_fond_carte');
      if (boite) {
        boite.nat?.fin.abort();
        const fin = new AbortController(), moi = boite.nat = { fin, touchee: false };
        const ecouter = (quoi, faire) =>
          boite.addEventListener(quoi, faire, { capture: true, passive: true, signal: fin.signal });
        ecouter('wheel', () => { moi.touchee = true; });
        ecouter('pointerdown', e => { moi.x = e.clientX; moi.y = e.clientY; });
        ecouter('pointermove', e => {
          if (e.buttons && Math.hypot(e.clientX - moi.x, e.clientY - moi.y) > 4) moi.touchee = true;
        });
        ecouter('dblclick', () => { moi.touchee = false; });
        let taille = innerWidth + 'x' + innerHeight, attente;
        addEventListener('resize', () => {
          clearTimeout(attente);
          attente = setTimeout(() => {
            const neuve = innerWidth + 'x' + innerHeight;
            if (neuve === taille || !boite.isConnected) return;
            taille = neuve;
            if (!moi.touchee) document.querySelector('.st-key-nat_tout_voir button')?.click();
          }, 400);
        }, { signal: fin.signal });
      }""",
        "taille",
    )


def _tout_voir() -> None:
    st.session_state.pop("nat_cadre", None)
    st.session_state["nat_tour"] = st.session_state.get("nat_tour", 0) + 1


def _sous_la_carte(points: pd.DataFrame, en_ligne: bool) -> None:
    with st.container(horizontal=True, vertical_alignment="center", gap="medium"):
        with st.popover("Fond de carte", type="tertiary", key="nat_menu_fond", width="content"):
            with st.container(key="nat_choix_fond"):
                st.radio("Fond de carte", ["local", "ligne"], index=int(en_ligne), key="nat_fond",
                         format_func={"local": "Sans internet", "ligne": "Plan en ligne (IGN)"}.get,
                         label_visibility="collapsed", on_change=_changer_de_fond)  # fmt: skip
                composants.texte("Le plan en ligne vient d'un site extérieur, qui saura quelle "
                                 "zone vous regardez. Vos sons et vos résultats ne sont pas "
                                 "envoyés.", "petit")  # fmt: skip
        if st.button("Importer les positions", type="tertiary", key="nat_importer"):
            importer.ouvrir()
        st.button("Recadrer", type="tertiary", key="nat_tout_voir", on_click=_tout_voir)
        _sans_position(points)
        if en_ligne:
            composants.texte(figures.TUILES_SOURCE, "petit")
    if en_ligne and st.session_state.get("nat_plan_muet"):
        composants.texte("Le plan en ligne ne répond pas. La carte reste utilisable sans lui.",
                         "second")  # fmt: skip


def _sans_position(points: pd.DataFrame) -> None:
    sans = points[points["latitude"].isna()]
    if len(sans):
        st.button(textes.typo(f"{textes.points(len(sans))} sans position"), type="tertiary",
                  key="nat_sans_position", on_click=_choisir_hors_carte,
                  args=(tuple(sans["id"]),))  # fmt: skip


def _choisir_hors_carte(ids: tuple[str, ...]) -> None:
    """Un point que la carte ne montre pas : le cercle du point d'avant s'efface."""
    _fermer()
    choisir(ids)


# --- Le panneau -----------------------------------------------------------------------------------


def _reponse(vue: Vue, points: pd.DataFrame) -> None:
    """La réponse en une phrase, sous le nom de la cible. Avec plusieurs cibles, le sélecteur le dit
    déjà."""
    with st.container(gap="xxsmall"):
        if len(vue.projet.cibles) == 1:
            composants.texte(textes.majuscule(vue.nom_cible), "second")
        composants.titre(textes.phrase_presence(points, len(vue.points)), niveau=2)


def _sans_modele(vue: Vue) -> None:
    connus = modeles.lister(vue.projet, vue.cible)
    if vue.projet.lecture_seule:
        composants.texte(textes.modeles_prets(connus) if connus else textes.sans_modele(vue),
                         "second")  # fmt: skip
        return
    if connus:
        composants.texte(textes.modeles_prets(connus))
        if st.button("Voir le modèle" if len(connus) == 1 else "Voir les modèles",
                     type="primary", key="nat_voir_modele"):  # fmt: skip
            contexte.aller("modeles", modele=connus[0].id if len(connus) == 1 else None)
        return
    composants.texte(f"{textes.sans_modele(vue)} Écoutez des enregistrements : vos réponses "
                     "serviront à en créer un.", "second")  # fmt: skip
    if vue.points["n_utilisables"].sum() and st.button(
        "Écouter quelques enregistrements", type="primary", key="nat_parcourir"
    ):
        contexte.aller("ecoute", objectif="parcourir")


def _panneau_general(vue: Vue, points: pd.DataFrame) -> None:
    _reponse(vue, points)
    _action(vue, points, "stretch")
    composants.legende(points)
    if vue.modele is not None:
        cree_le = textes.jour(textes.date_locale(vue.modele.cree_le))
        composants.texte(f"{vue.modele.nom}, du {cree_le}", "petit")


def _a_passer(vue: Vue, points: pd.DataFrame) -> int:
    """Combien d'enregistrements déjà préparés le modèle en service n'a pas encore vus. Un point
    peut n'être vu qu'en partie : sa couleur ne le dit pas."""
    if vue.modele is None or vue.projet.lecture_seule or not (
        points["n_analyses"] < points["n_utilisables"]
    ).any():  # fmt: skip
        return 0
    calcul = contexte.analyse()
    if contexte.carte_en_retard() or (calcul is not None and calcul.en_cours):
        return 0
    return entrainement.reste(vue).prets


def _action(vue: Vue, points: pd.DataFrame, largeur: str = "content") -> None:
    """Ce qu'il y a de plus utile à faire, le même bouton sur la carte et dans les autres vues."""
    lecture_seule = vue.projet.lecture_seule
    prets = _a_passer(vue, points)
    a_ecouter = ecoute.points_suivants(vue, points=points)
    if vue.modele is None:
        _sans_modele(vue)
        return
    if prets:
        # Déjà préparés pour ce modèle : il lui suffit de passer dessus, sans relire les sons.
        pluriel = "n'ont pas encore été analysés" if prets > 1 else "n'a pas encore été analysé"
        composants.texte(f"{textes.enregistrements(prets)} {pluriel} par {vue.modele.nom}.",
                         "second")  # fmt: skip
        if st.button("Mettre la carte à jour", type="primary", width=largeur, key="nat_passer"):
            entrainement.passer(vue.projet, vue.modele)
            st.rerun()
    if a_ecouter:
        if st.button(textes.action_ecoute(points), key="nat_ecouter", width=largeur,
                     type="secondary" if prets else "primary"):  # fmt: skip
            reste = [i for i in a_ecouter if i not in contexte.passes()]
            if not reste:  # tous vus : on recommence au premier
                contexte.passes().clear()
                reste = a_ecouter
            contexte.aller("ecoute", objectif="confirmer", point=reste[0])
    elif (points["etat"] == "non_analysee").any() and contexte.carte_en_retard():
        composants.texte("Les points en gris attendent le passage du nouveau modèle.", "second")
    elif prets:
        return
    elif (points["etat"] == "non_analysee").any() and not lecture_seule:
        # Ses sons sont déjà là : l'écran Analyser s'ouvre sur eux, pas sur le choix d'un dossier.
        n = len(analyser.restants(vue.projet))
        # Une analyse arrêtée se charge d'eux : son bouton « Reprendre » est dans l'écran Analyser.
        rien = "Reprendre l'analyse" if analyser.inachevees(vue.projet) else "Analyser un dossier"
        mots = rien if not n else "Analyser l'enregistrement restant" if n < 2 \
            else f"Analyser les {textes.nombre(n)} enregistrements restants"  # fmt: skip
        if st.button(textes.typo(mots), type="primary", width=largeur, key="nat_analyser"):
            if n:
                analyser.commencer(vue)
            contexte.aller("analyser")
    elif not lecture_seule and points["n_analyses"].sum():
        # D'autres présences aident le modèle, même là où l'on sait déjà qu'il y en a.
        encore = points[(points["etat"] == "confirmee") & (points["n_detections"] > 0)]
        if len(encore) and st.button(textes.action_ecoute(encore), width=largeur,
                                     key="nat_encore"):  # fmt: skip
            premier = encore.loc[encore["n_detections"].idxmax(), "id"]
            contexte.aller("ecoute", objectif="confirmer", point=premier)
        if (points["etat"] == "sans_seuil").any():  # le hasard demande un modèle qui conclut
            if st.button(textes.action_ecoute(points), width=largeur, key="nat_ecouter"):
                contexte.aller("ecoute", objectif="confirmer")
        else:  # le tirage porte sur un point ou sur tout le projet, jamais sur un filtre
            un = str(points["id"].iloc[0]) if len(points) == 1 else None
            tout = un is None and len(points) < len(vue.points)
            if not ecoute.hasard_utile(vue, un):  # trop peu de sons écartés pour en tirer
                if st.button("Analyser un dossier", width=largeur, key="nat_analyser"):
                    contexte.aller("analyser")
            elif st.button("Vérifier tout le projet au hasard" if tout else "Vérifier au hasard",
                         width=largeur, key="nat_hasard"):  # fmt: skip
                contexte.aller("ecoute", point=un, objectif="hasard")


def _panneau_endroit(points: pd.DataFrame) -> None:
    """Plusieurs points au même endroit de la carte : on choisit lequel."""
    st.button("Fermer", type="tertiary", icon=":material/close:", key="nat_fermer",
              on_click=_fermer)  # fmt: skip
    places = points["latitude"].notna().all()
    composants.titre(f"{textes.points(len(points))} {'ici' if places else 'sans position'}",
                     niveau=2)  # fmt: skip
    composants.signes({f"nat_ici_{p['id']}": p for _, p in points.iterrows()})
    with st.container(height=380 if len(points) > 5 else "content", border=False, gap=None,
                      key="nat_lignes_ici"):  # fmt: skip
        for _, p in points.iterrows():
            detail = f"{textes.libelle(p)}, {textes.periode(p['debut'], p['fin'])}"
            st.button(f"{textes.litteral(textes.nom_point(p))} :small[{textes.litteral(detail)}]",
                      type="tertiary", key=f"nat_ici_{p['id']}", on_click=choisir,
                      args=((p["id"],),), width="stretch", icon=":material/chevron_right:",
                      icon_position="right")  # fmt: skip
    ecart = points[["latitude", "longitude"]].max() - points[["latitude", "longitude"]].min()
    if places and ecart.max() > 2e-5:  # deux mètres : en dessous, rien à séparer
        st.button("Agrandir cet endroit", key="nat_agrandir", on_click=_agrandir,
                  args=(tuple(points["id"]),), width="stretch")  # fmt: skip


def _agrandir(ids: tuple[str, ...]) -> None:
    _fermer()
    st.session_state["nat_cadre"] = ids


def _panneau_point(vue: Vue, p: pd.Series) -> None:
    st.button("Fermer", type="tertiary", icon=":material/close:", key="nat_fermer",
              on_click=_fermer)  # fmt: skip
    composants.titre(textes.nom_point(p), textes.majuscule(textes.periode(p["debut"], p["fin"])),
                     niveau=2)  # fmt: skip
    composants.etat(p)
    nuances = [composants.ecoutes(p) if p["n_analyses"] else "",
               textes.essentiel(p, vue.heures), textes.reserve_en_entier(p)]  # fmt: skip
    if p["position"] == positions.INVENTEE:
        nuances.append("Sa position est inventée.")
    if p["position"] == positions.ABSENTE:
        nuances.append("Sans position : ce point n'est pas sur la carte.")
    if dites := " ".join(filter(None, nuances)):
        composants.texte(dites, "second")
    if ecoute.a_confirmes(vue, p["id"]):
        if st.button("Écouter les passages confirmés", type="primary", width="stretch",
                     key="nat_point_confirmes"):  # fmt: skip
            contexte.aller("ecoute", point=p["id"], objectif="confirmes")
    elif p["n_analyses"] or p["n_douteux"]:
        if st.button(textes.action_ecoute(p), type="primary", width="stretch",
                     key="nat_point_ecouter"):  # fmt: skip
            contexte.aller("ecoute", point=p["id"], objectif="confirmer")
    elif textes.a_analyser(p) and contexte.carte_en_retard():
        composants.texte("Ce point attend le passage du nouveau modèle.", "second")
    elif textes.a_analyser(p) and vue.modele is not None and not vue.projet.lecture_seule:
        if st.button("Analyser", type="primary", width="stretch", key="nat_point_analyser"):
            analyser.commencer(vue, p["id"])
    if st.button("Voir la fiche du point", width="stretch", key="nat_point_fiche"):
        contexte.aller("point", point=p["id"])
    if p["position"] == positions.ABSENTE and st.button(
        "Donner sa position", type="tertiary", key="nat_point_position"
    ):  # fmt: skip
        point.donner_la_position(vue, p)


# --- L'écran --------------------------------------------------------------------------------------


def _avis(vue: Vue) -> None:
    """Ce qui change la lecture de tout l'écran, et seulement cela."""
    if vue.garde.scores_masques:
        composants.texte(vue.garde.raison or "Les scores de ce projet sont masqués.", "second")
    if (analyse := _filtres().get("analyse")) and len(filtrer(vue.points, _filtres())):
        with st.container(horizontal=True, vertical_alignment="center", key="nat_avis"):
            un = len(analyse[1]) == 1
            composants.texte(
                f"{'Seul le point' if un else 'Seuls les points'} de l'analyse "
                f"« {analyse[0]} » {'est affiché' if un else 'sont affichés'}."
            )
            st.button("Tout afficher", type="tertiary", key="nat_analyse_tout",
                      on_click=_tout_afficher)  # fmt: skip
    if contexte.nouveautes():
        with st.container(horizontal=True, vertical_alignment="center"):
            composants.texte("De nouveaux résultats sont arrivés.")
            if st.button("Actualiser", type="tertiary", key="nat_actualiser"):
                contexte.actualiser()
                st.rerun()


def _barre(vue: Vue) -> tuple[str, pd.DataFrame]:
    """La vue choisie et les points filtrés."""
    aucune = vue.points["latitude"].isna().all()
    depart = st.session_state.get("nat_vue_choisie", LISTE if aucune else CARTE)
    with st.container(horizontal=True, vertical_alignment="center", gap="medium"):
        composants.choix_cible()
        if voulue := st.session_state.pop("nat_vue_voulue", None):  # depuis le tableau
            st.session_state["nat_vue"] = voulue
        choisie = st.segmented_control(
            "Vue", [CARTE, LISTE, ARBRE, TABLEAU], default=None if voulue else depart,
            required=True, key="nat_vue", label_visibility="collapsed",
        )  # fmt: skip
        st.session_state["nat_vue_choisie"] = choisie
        points = filtrer(vue.points, _filtres())
        st.space("stretch")
        _filtrer(vue.points)
        if len(points):
            _exporter(vue, points)
    return choisie, points


def afficher() -> None:
    vue = contexte.vue()
    if vue.points.empty:
        with composants.colonne():
            composants.titre("Aucun enregistrement pour l'instant.")
            if not vue.projet.lecture_seule and not dossiers.moteurs(vue.projet):
                composants.erreur(ErreurClaire(*dossiers.SANS_ENCODEUR))  # avant tout dossier
            elif not vue.projet.lecture_seule and st.button("Analyser un dossier", type="primary",
                                                          key="nat_vide_analyser"):  # fmt: skip
                contexte.aller("analyser")
        return
    st.html(CSS)
    if st.session_state.get("nat_arrivee"):
        # Une clé neuve : Streamlit rendrait le dessin d'avant, cadré autrement.
        st.session_state["nat_tour"] = st.session_state.get("nat_tour", 0) + 1
    choisie, points = _barre(vue)
    # L'écoute guidée enchaîne sur les points affichés, pas sur ceux qu'on a écartés.
    st.session_state["nat_affiches"] = tuple(points["id"]) if len(points) < len(vue.points) else ()
    _avis(vue)
    if points.empty:
        with composants.colonne():
            composants.texte("Aucun point d'écoute ne répond à ces filtres.")
            st.button("Tout afficher", key="nat_vide_tout", on_click=_tout_afficher)
        return
    if choisie != CARTE:
        _reponse(vue, points)
        _action(vue, points)
        if vue.points["latitude"].isna().all():
            _sans_positions(vue, vue.points)
        montrer = {LISTE: exploration.liste, ARBRE: exploration.arborescence,
                   TABLEAU: exploration.tableau}[choisie]  # fmt: skip
        if choisi := montrer(vue, points):
            contexte.aller("point", point=choisi)
        if (site := st.session_state.pop(exploration.SITE_VOULU, None)) is not None:
            _voir_le_site(site)
        return
    with st.container(key="nat_deux"):
        principal, cote = st.columns([7, 3], gap="large")
    with principal:
        if points["latitude"].isna().all():  # le cas d'un lieu tout juste analysé
            _sans_positions(vue, points)
            if choisi := exploration.liste(vue, points, etroite=True):
                choisir((choisi,))
                st.rerun()
        else:
            places = points[points["latitude"].notna() & points["longitude"].notna()]
            _dessin(places, points)
    with cote:
        choix = _choisis(points)
        if choix.empty:
            _panneau_general(vue, points)
        elif len(choix) == 1:
            _panneau_point(vue, choix.iloc[0])
        else:
            _panneau_endroit(choix)


def _voir_le_site(site: str) -> None:
    """La liste des points d'un site ; « Filtrer » le montre coché, et le décoche."""
    for cle in [c for c in st.session_state if str(c).startswith("nat_f_sites_")]:
        del st.session_state[cle]
    _filtres()["sites"] = [site]
    st.session_state["nat_vue_voulue"] = LISTE
    st.rerun()


def _sans_positions(vue: Vue, points: pd.DataFrame) -> None:
    with st.container(horizontal=True, vertical_alignment="center"):
        composants.texte(
            ILLISIBLE if positions.illisible(vue.projet) else
            "La position de ce point d'écoute n'est pas connue." if len(points) == 1 else
            "Les positions de ces points d'écoute ne sont pas connues.", "second",
        )  # fmt: skip
        if st.button("Importer les positions", type="tertiary", key="nat_importer_vide"):
            importer.ouvrir()
