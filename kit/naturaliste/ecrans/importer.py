"""La fenêtre « Importer les positions » : une table simple, un bilan, puis l'enregistrement."""

from __future__ import annotations

import io
from collections.abc import Sequence
from dataclasses import replace
from functools import partial

import pandas as pd
import streamlit as st

from kit.naturaliste import composants, contexte, export, positions, textes
from kit.naturaliste.erreurs import ErreurClaire

LIGNES_CITEES = 8
# Le cadre de dépôt de Streamlit est en anglais : ses mots sont remplacés ici.
CSS = """<style>
.st-key-nat_import [data-testid="stFileUploaderDropzoneInstructions"],
.st-key-nat_import [data-testid="stFileUploaderDropzone"]
  [data-testid="stBaseButton-borderlessIcon"]
  {display:none}
.st-key-nat_import [data-testid="stFileUploaderDropzone"] {background:none;border:0;padding:0}
.st-key-nat_import [data-testid="stFileUploaderDropzone"] [data-testid="stBaseButton-secondary"]
  {font-size:0;min-height:40px;padding:0 18px}
.st-key-nat_import [data-testid="stFileUploaderDropzone"] [data-testid="stBaseButton-secondary"] *
  {display:none}
.st-key-nat_import [data-testid="stFileUploaderDropzone"]
  [data-testid="stBaseButton-secondary"]::after {content:"Choisir le fichier";font-size:16px}
</style>"""


def en_csv(contenu: bytes, nom: str) -> bytes:
    """Un classeur Excel devient la table que `positions.lire` sait lire ; le reste ne change pas.
    La feuille lue est celle dont les en-têtes conviennent le mieux ; une date d'Excel redevient un
    jour."""
    if not nom.lower().endswith((".xlsx", ".xlsm")):
        return contenu
    try:
        with pd.ExcelFile(io.BytesIO(contenu)) as classeur:
            # Sans `keep_default_na`, un site nommé « NA » passerait pour une case vide.
            lire = partial(classeur.parse, header=None, dtype=object, keep_default_na=False)
            feuille = max(classeur.sheet_names, key=lambda f: positions.entete(
                _texte(lire(f, nrows=positions.LIGNES_DE_TITRE)))[0])  # fmt: skip
            return _texte(lire(feuille)).encode("utf-8")
    except Exception as error:  # fichier abîmé, chiffré, ou d'un autre genre : même remède
        raise ErreurClaire(
            "Ce classeur ne se lit pas.", "Enregistrez la table au format CSV.", str(error)
        ) from error


def _texte(table: pd.DataFrame) -> str:
    def texte(valeur: object) -> str:
        if pd.isna(valeur):
            return ""
        return f"{valeur:%Y-%m-%d}" if hasattr(valeur, "strftime") else str(valeur)

    return table.map(texte).to_csv(index=False, header=False, sep=";")


@st.dialog("Importer les positions")
def ouvrir() -> None:
    projet, vue = contexte.projet(), contexte.vue()
    st.html(CSS)
    with st.container(key="nat_import", gap="medium"):
        composants.texte("Une table avec une ligne par point : site, enregistreur, latitude "
                         f"({positions.EXEMPLES['latitude']}) et longitude "
                         f"({positions.EXEMPLES['longitude']}). Les dates de début et de fin sont "
                         "facultatives.", "second")  # fmt: skip
        if projet.lecture_seule:
            composants.texte("Le projet ne change pas : ces positions restent sur cet "
                             "ordinateur.", "second")  # fmt: skip
        fichier = st.file_uploader("Table des positions", type=["csv", "txt", "xlsx"],
                                   key="nat_import_fichier",
                                   label_visibility="collapsed")  # fmt: skip
        if fichier is None:
            st.download_button(
                "Télécharger la table à remplir", lambda: positions.a_remplir(vue.points),
                "positions_a_remplir.csv", "text/csv", type="tertiary", on_click="ignore",
                icon=":material/download:", key="nat_import_table",
            )  # fmt: skip
            return
        try:
            lu = positions.lire(en_csv(fichier.getvalue(), fichier.name), vue.points,
                                _origine(fichier.name))  # fmt: skip
        except ErreurClaire as e:
            composants.erreur(e)
            return
        ancienne = positions.charger(projet)
        if len(lu.table):
            if lu.inversees:
                composants.texte("Latitude et longitude semblent inversées.")
            # Une ligne qui dit elle-même son sens interdit d'échanger toute la table.
            if not lu.sens_ecrit and st.toggle(
                    "Échanger latitude et longitude", value=lu.inversees,
                    key=f"nat_import_echanger_{fichier.file_id}"):  # fmt: skip
                lu = positions.echanger(lu)
            premiere = ancienne[ancienne["origine"] != positions.INVENTEE].empty
            # Rien d'enregistré à quoi comparer : seule la personne sait si c'est bien là.
            composants.texte(_etendue(lu.table) + (" Est-ce bien là ?" if premiere else ""),
                             "texte" if premiere else "second")  # fmt: skip
            if lu.inversees:
                composants.texte("Une latitude dépasse 90 degrés : vérifiez les deux colonnes.",
                                 "erreur")  # fmt: skip
                return
            if positions.loin(lu.table, ancienne):
                composants.texte("C'est loin des positions déjà enregistrées. "
                                 + positions.conseil_loin(lu.table, ancienne))  # fmt: skip
            for rang, faute in positions.isolees(lu.table)[:LIGNES_CITEES]:
                composants.texte(f"Ligne {lu.numeros[rang]} : à plus de 1 000 km des autres points."
                                 + (f" À vérifier : {faute}." if faute else ""))  # fmt: skip
        table = positions.completer(ancienne, lu.table)
        lu = replace(lu, a_completer=_encore_sans(lu.a_completer, vue.points, table))
        _bilan(lu, len(table) - len(lu.table))
        if len(lu.table) and st.button("Enregistrer les positions", type="primary",
                                       key="nat_import_ok"):  # fmt: skip
            try:
                positions.ajouter(projet, lu.table)
            except ErreurClaire as e:
                composants.erreur(e)
                return
            contexte.actualiser()
            # Les points d'une analyse étaient seuls à l'écran faute de position : elle est là.
            st.session_state.get("nat_filtres", {}).pop("analyse", None)
            # Un dessin neuf : le point ouvert le reste, et son cercle le suit à sa nouvelle place.
            st.session_state["nat_tour"] = st.session_state.get("nat_tour", 0) + 1
            st.rerun()


def _origine(nom: str) -> str:
    """Un export aux positions inventées le dit dans son nom ; sa colonne a pu se perdre."""
    return positions.INVENTEE if export.INVENTEES.lower() in nom.lower() else positions.GPS


def _encore_sans(noms: tuple[str, ...], points: pd.DataFrame, table: pd.DataFrame) -> tuple:
    """Ceux de ces points qui n'ont toujours pas de position : une ligne laissée vide n'efface pas
    celle qui était enregistrée."""
    sans = points[positions.placer(points, table)["latitude"].isna()]
    connus = {positions.cle(textes.nom_point({"site": s, "enregistreur": m}))
              for s, m in zip(sans["site"], sans["enregistreur"], strict=True)}  # fmt: skip
    return tuple(n for n in noms if positions.cle(n) in connus)


def _etendue(table: pd.DataFrame) -> str:
    """Là où tombent ces positions : le seul moyen de voir deux colonnes échangées, ou un signe
    faux. En toutes lettres : un signe « − » se lit trop vite."""

    def cote(valeurs: pd.Series, moins: str, plus: str) -> str:
        if (valeurs < 0).all() or (valeurs > 0).all():
            return moins if valeurs.iloc[0] < 0 else plus
        return "de part et d'autre"

    def bornes(valeurs: pd.Series) -> str:
        a, b = (f"{v:.2f}".replace(".", ",").replace("-", "\u2212")
                for v in (valeurs.min(), valeurs.max()))  # fmt: skip
        return a if a == b else f"{a} à {b}"

    lat, lon = table["latitude"], table["longitude"]
    return (f"Latitude : {bornes(lat)}, {cote(lat, 'au sud', 'au nord')} de l'équateur. "
            f"Longitude : {bornes(lon)}, "
            f"{cote(lon, 'à l’ouest', 'à l’est')} de Greenwich.")  # fmt: skip


def _bilan(lu: positions.ImportPositions, gardees: int) -> None:
    n = lu.places
    phrase = f"{textes.points(n)} {'placé' if n < 2 else 'placés'}"
    if lu.refusees:
        m = len(lu.refusees)
        phrase += f", {textes.compte(m, 'ligne laissée de côté', 'lignes laissées de côté')}"
    composants.texte(phrase + ".")
    with st.container(gap="xsmall"):
        _details(lu, gardees)


def _suite(noms: Sequence[str]) -> str:
    reste = len(noms) - LIGNES_CITEES
    return f" ; et {textes.nombre(reste)} autres" if reste > 0 else ""


def _details(lu: positions.ImportPositions, gardees: int) -> None:
    if (lu.table["origine"] == positions.INVENTEE).any():
        composants.texte("Cette table dit que des positions sont inventées : elles resteront "
                         "marquées ainsi.", "second")  # fmt: skip
    for numero, raison in lu.refusees[:LIGNES_CITEES]:
        composants.texte(f"Ligne {numero} : {raison}.", "petit")
    for numero in lu.hors_dates[:LIGNES_CITEES]:
        composants.texte(f"Ligne {numero} : aucun enregistrement de ce point à ces dates.", "petit")
    if len(lu.refusees) > LIGNES_CITEES:
        composants.texte(f"Et {textes.nombre(len(lu.refusees) - LIGNES_CITEES)} autres.", "petit")
    # Celles d'un export de l'application n'apprennent rien à personne.
    non_lues = [c for c in lu.non_lues if c not in export.COLONNES]
    if non_lues:
        noms = ", ".join(f"« {c} »" for c in non_lues[:LIGNES_CITEES])
        mot = "Colonne non lue" if len(non_lues) == 1 else "Colonnes non lues"
        composants.texte(f"{mot} : {noms}{_suite(non_lues)}.", "petit")
    if lu.a_completer:
        noms = " ; ".join(lu.a_completer[:LIGNES_CITEES])
        mot = "Position" if len(lu.a_completer) == 1 else "Positions"
        composants.texte(f"{mot} à compléter : {noms}{_suite(lu.a_completer)}.", "petit")
    if gardees and len(lu.table):
        phrase = textes.compte(gardees, "position déjà enregistrée est gardée",
                               "positions déjà enregistrées sont gardées")  # fmt: skip
        composants.texte(phrase + ".", "petit")
