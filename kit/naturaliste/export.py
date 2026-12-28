"""Les exports : GeoPackage et GeoJSON pour QGIS, classeur pour Excel. Une ligne par point d'écoute,
avec les mêmes nombres et les mêmes phrases qu'à l'écran, puisque tout part de la `Vue`.

- Ce qui n'a pas été mesuré est une case **vide**, jamais un zéro : un point réservé n'a pas « 0
  enregistrement analysé », un point pas encore analysé n'a pas « 0 détection ».
- Une position inventée se lit dans la colonne `position`, dans le nom de la couche et dans celui du
  fichier : une colonne se perd dans QGIS, un nom de couche non.

Le GeoPackage est écrit avec la bibliothèque standard (norme OGC 12-128r15, version 1.3) : aucune
dépendance de géomatique n'est présente dans le projet.
"""

from __future__ import annotations

import json
import re
import sqlite3
import struct
import tempfile
import unicodedata
from contextlib import closing
from datetime import UTC, datetime
from html import escape
from pathlib import Path
from typing import Any

import pandas as pd

from kit.naturaliste import exploration, positions, style, textes
from kit.naturaliste.donnees import Vue
from kit.naturaliste.erreurs import ErreurClaire
from kit.naturaliste.points import JOURS_PEU, NOMBRE_PEU

# Nom de colonne → type GeoPackage. Noms sans accent ni espace : QGIS les reprend tels quels.
COLONNES = {
    "projet": "TEXT", "cible": "TEXT", "point": "TEXT", "jeu": "TEXT", "site": "TEXT",
    "enregistreur": "TEXT", "debut": "TEXT", "fin": "TEXT", "etat": "TEXT", "etat_texte": "TEXT",
    "n_enregistrements": "INTEGER", "n_analyses": "INTEGER", "n_jours_analyses": "INTEGER",
    "n_detections": "INTEGER", "n_signaux_isoles": "INTEGER",
    "n_ecartes_a_l_ecoute": "INTEGER", "n_isoles_ecartes_a_l_ecoute": "INTEGER",
    "n_ecoutes": "INTEGER", "n_ecoutes_en_partie": "INTEGER", "n_entendus": "INTEGER",
    "score_max_sur_10": "REAL", "score_moyen_sur_10": "REAL", "peu_de_donnees": "TEXT",
    "modele": "TEXT", "modele_date": "TEXT", "position": "TEXT",
}  # fmt: skip
# Sans seuil, un modèle classe les passages mais ne signale rien : la case reste vide.
DU_MODELE = ["n_detections", "n_signaux_isoles", "n_ecartes_a_l_ecoute",
             "n_isoles_ecartes_a_l_ecoute"]  # fmt: skip
DE_L_ANALYSE = [*DU_MODELE, "score_max_sur_10", "score_moyen_sur_10", "peu_de_donnees",
                "n_jours_analyses"]  # fmt: skip
EXPLICATIONS = {
    "point": "Identifiant du point d'écoute : un emplacement pendant une période.",
    "etat": "Ce que l'on sait du point. Aucune détection ne veut pas dire que rien n'y était.",
    "n_analyses": "Enregistrements passés par le modèle. Vide : rien ne peut en être montré.",
    "n_detections": "Enregistrements signalés par le modèle, ni confirmés, ni écartés à "
                    "l'écoute.",
    "n_signaux_isoles": "Enregistrements où le modèle reconnaît quelque chose, sans assez de "
                        "passages pour une détection.",
    "n_ecartes_a_l_ecoute": "Enregistrements que le modèle signalait, et où l'écoute n'a rien "
                            "trouvé.",
    "n_isoles_ecartes_a_l_ecoute": "Signaux isolés où l'écoute n'a rien trouvé.",
    "n_ecoutes": "Enregistrements écoutés en entier. Vide : aucun, même en partie. La colonne "
                 "« Écoutés » de l'application y ajoute les suivants.",
    "n_ecoutes_en_partie": "Enregistrements dont un passage seulement a été écouté.",
    "n_entendus": "Enregistrements où la cible a été entendue, y compris ceux réservés à "
                  "l'évaluation, dont le détail n'est pas montré. Vide : rien n'a été écouté.",
    "score_max_sur_10": "Score le plus haut du point, sans les détections écartées à l'écoute.",
    "score_moyen_sur_10": "Moyenne, sur les enregistrements analysés, de leur score le plus haut, "
                          "sans les détections écartées à l'écoute.",
    "n_jours_analyses": "Jours avec un enregistrement analysé. Vide : enregistrements sans date.",
    "peu_de_donnees": f"oui : moins de {JOURS_PEU} jours analysés, ou moins de {JOURS_PEU} aux "
                      "heures les plus favorables ; pour des sons sans date, moins de "
                      f"{NOMBRE_PEU} enregistrements. Une présence a pu passer inaperçue.",
    "position": "GPS, inventée ou inconnue. Ne pas se fier à une position inventée.",
    "fichier": "Feuille « Enregistrements » : le nom du fichier son.",
    "dossier": "Feuille « Enregistrements » : où le retrouver, sur le disque si le projet le sait, "
               "sinon dans le projet.",
}  # fmt: skip
LIGNES_EXCEL = 1_048_575
INVENTEES = "POSITIONS_INVENTEES"  # dans les noms ; l'import des positions le relit

WGS84 = (
    'GEOGCS["WGS 84",DATUM["WGS_1984",SPHEROID["WGS 84",6378137,298.257223563,'
    'AUTHORITY["EPSG","7030"]],AUTHORITY["EPSG","6326"]],PRIMEM["Greenwich",0,'
    'AUTHORITY["EPSG","8901"]],UNIT["degree",0.0174532925199433,AUTHORITY["EPSG","9122"]],'
    'AUTHORITY["EPSG","4326"]]'
)
TABLES_GPKG = """
PRAGMA application_id = 0x47504B47; PRAGMA user_version = 10300;
CREATE TABLE gpkg_spatial_ref_sys (srs_name TEXT NOT NULL, srs_id INTEGER NOT NULL PRIMARY KEY,
  organization TEXT NOT NULL, organization_coordsys_id INTEGER NOT NULL,
  definition TEXT NOT NULL, description TEXT);
CREATE TABLE gpkg_contents (table_name TEXT NOT NULL PRIMARY KEY, data_type TEXT NOT NULL,
  identifier TEXT UNIQUE, description TEXT DEFAULT '', last_change DATETIME NOT NULL
  DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')), min_x DOUBLE, min_y DOUBLE, max_x DOUBLE,
  max_y DOUBLE, srs_id INTEGER, CONSTRAINT fk_gc_r_srs_id FOREIGN KEY (srs_id)
  REFERENCES gpkg_spatial_ref_sys(srs_id));
CREATE TABLE gpkg_geometry_columns (table_name TEXT NOT NULL, column_name TEXT NOT NULL,
  geometry_type_name TEXT NOT NULL, srs_id INTEGER NOT NULL, z TINYINT NOT NULL,
  m TINYINT NOT NULL, CONSTRAINT pk_geom_cols PRIMARY KEY (table_name, column_name),
  CONSTRAINT uk_gc_table_name UNIQUE (table_name), CONSTRAINT fk_gc_tn FOREIGN KEY (table_name)
  REFERENCES gpkg_contents(table_name), CONSTRAINT fk_gc_srs FOREIGN KEY (srs_id)
  REFERENCES gpkg_spatial_ref_sys(srs_id));
CREATE TABLE layer_styles (id INTEGER PRIMARY KEY AUTOINCREMENT, f_table_catalog TEXT(256),
  f_table_schema TEXT(256), f_table_name TEXT(256), f_geometry_column TEXT(256),
  styleName TEXT(30), styleQML TEXT, styleSLD TEXT, useAsDefault BOOLEAN, description TEXT,
  owner TEXT(30), ui TEXT(30),
  update_time DATETIME DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')));
"""


def table(vue: Vue, points: pd.DataFrame | None = None) -> pd.DataFrame:
    """Les colonnes d'export (`COLONNES`), puis `latitude` et `longitude`. `points` : les lignes de
    `Vue.points` à garder, toutes par défaut."""
    p = vue.points if points is None else points
    # Rien ne se dit de l'analyse d'un point dont tous les enregistrements sont réservés.
    muets = (p["n_utilisables"] == 0) & (p["n_reserves"] > 0) | vue.garde.scores_masques
    sans_analyse = muets | (p["n_analyses"] == 0)
    sans_ecoute = muets | ~p[["n_ecoutes", "n_ecoutes_partiel"]].gt(0).any(axis=1)
    modele = vue.modele
    sortie = pd.DataFrame({
        "projet": vue.projet.nom, "cible": vue.nom_cible, "point": p["id"], "jeu": p["jeu"],
        "site": p["site"], "enregistreur": p["enregistreur"],
        "debut": _jours(p["debut"]), "fin": _jours(p["fin"]),
        "etat": textes.libelles(p),
        "etat_texte": [" ".join([textes.phrase_etat(x), *textes.precisions(x, vue.heures)])
                       for _, x in p.iterrows()],
        "n_enregistrements": p["n_enregistrements"], "n_analyses": p["n_analyses"],
        "n_jours_analyses": p["n_jours_analyses"], "n_detections": p["n_detections"],
        "n_signaux_isoles": p["n_isoles"], "n_ecartes_a_l_ecoute": p["n_dementis"],
        "n_isoles_ecartes_a_l_ecoute": p["n_isoles_dementis"],
        "n_ecoutes": p["n_ecoutes"], "n_ecoutes_en_partie": p["n_ecoutes_partiel"],
        "n_entendus": p["n_entendus"],
        "score_max_sur_10": _notes(p["score_max"]), "score_moyen_sur_10": _notes(p["score_moyen"]),
        "peu_de_donnees": p["peu_de_donnees"].map({True: "oui", False: "non"}),
        "modele": None if modele is None else modele.nom,
        "modele_date": None if modele is None else textes.date_locale(modele.cree_le),
        "position": p["position"].replace(positions.ABSENTE, "inconnue"),
        "latitude": p["latitude"], "longitude": p["longitude"],
    }, index=p.index).astype(object)  # fmt: skip
    sortie.loc[sans_analyse, DE_L_ANALYSE] = None
    sortie.loc[muets, "n_analyses"] = None
    sortie.loc[sans_ecoute, ["n_ecoutes", "n_ecoutes_en_partie"]] = None
    sortie.loc[p["debut"].isna(), "n_jours_analyses"] = None
    sortie.loc[~exploration.entendu_connu(p), "n_entendus"] = None
    if not vue.conclut:
        sortie[DU_MODELE] = None
    return sortie.where(sortie.notna(), None).reset_index(drop=True)


def _jours(dates: pd.Series) -> pd.Series:
    return pd.to_datetime(dates).dt.strftime("%Y-%m-%d")


def _notes(notes: pd.Series) -> pd.Series:
    """À deux décimales, sans qu'une note sous 5 devienne 5 : 5 veut dire « signalé »."""
    n = notes.astype(float)
    return n.round(2).mask((n < 5) & (n.round(2) >= 5), 4.99)


def _inventees(t: pd.DataFrame) -> bool:
    return bool((t["position"] == positions.INVENTEE).any())


def couche(t: pd.DataFrame) -> str:
    return f"points_{INVENTEES}" if _inventees(t) else "points_ecoute"


def nom_fichier(vue: Vue, extension: str, points: pd.DataFrame | None = None) -> str:
    """« Projet_cible_2030-01-31.gpkg », sans caractère qu'un disque refuse."""
    p = vue.points if points is None else points
    parts = [vue.projet.nom, vue.nom_cible, f"{datetime.now():%Y-%m-%d}"]
    if (p["position"] == positions.INVENTEE).any():
        parts.append(INVENTEES)
    plat = unicodedata.normalize("NFKD", "_".join(parts)).encode("ascii", "ignore").decode()
    return re.sub(r"[^\w.-]+", "_", plat).strip("_") + extension


def _places(vue: Vue, points: pd.DataFrame | None) -> pd.DataFrame:
    t = table(vue, points)
    t = t[t["latitude"].notna() & t["longitude"].notna()]
    if t.empty:
        raise ErreurClaire("Aucun de ces points n'a de position.", "Importez les positions.")
    return t


def geojson(vue: Vue, chemin: Path, points: pd.DataFrame | None = None) -> Path:
    t = _places(vue, points)
    traits = [
        {"type": "Feature",
         "geometry": {"type": "Point", "coordinates": [ligne["longitude"], ligne["latitude"]]},
         "properties": {c: ligne[c] for c in COLONNES}}
        for ligne in t.to_dict("records")
    ]  # fmt: skip
    collection = {"type": "FeatureCollection", "name": couche(t), "features": traits}
    texte = json.dumps(collection, ensure_ascii=False, allow_nan=False, indent=1, default=_simple)
    Path(chemin).write_text(texte, encoding="utf-8")
    return Path(chemin)


def _simple(valeur: Any) -> Any:
    """Un nombre de numpy, en nombre de Python."""
    return valeur.item()


def _point(lon: float, lat: float) -> bytes:
    """En-tête GeoPackage (petit-boutiste, sans enveloppe, EPSG:4326), puis le point en WKB."""
    return b"GP" + struct.pack("<BBi", 0, 1, 4326) + struct.pack("<BIdd", 1, 1, lon, lat)


def geopackage(vue: Vue, chemin: Path, points: pd.DataFrame | None = None) -> Path:
    t = _places(vue, points)
    nom, chemin = couche(t), Path(chemin)
    chemin.unlink(missing_ok=True)
    description = textes.POSITIONS_INVENTEES if _inventees(t) else ""
    x, y = t["longitude"].astype(float), t["latitude"].astype(float)
    with closing(sqlite3.connect(chemin)) as con:
        con.executescript(TABLES_GPKG)
        con.executemany("INSERT INTO gpkg_spatial_ref_sys VALUES (?,?,?,?,?,?)", [
            ("WGS 84 geodetic", 4326, "EPSG", 4326, WGS84, "longitude/latitude"),
            ("Undefined cartesian SRS", -1, "NONE", -1, "undefined", None),
            ("Undefined geographic SRS", 0, "NONE", 0, "undefined", None),
        ])  # fmt: skip
        con.execute(
            "INSERT INTO gpkg_contents VALUES (?,'features',?,?,?,?,?,?,?,4326)",
            (nom, nom, description, f"{datetime.now(UTC):%Y-%m-%dT%H:%M:%S.000Z}",
             x.min(), y.min(), x.max(), y.max()),
        )  # fmt: skip
        con.execute("INSERT INTO gpkg_geometry_columns VALUES (?,'geom','POINT',4326,0,0)", (nom,))
        champs = ", ".join(f'"{c}" {genre}' for c, genre in COLONNES.items())
        con.execute(f'CREATE TABLE "{nom}" (fid INTEGER PRIMARY KEY AUTOINCREMENT NOT NULL, '
                    f"geom POINT, {champs})")  # fmt: skip
        places = ", ".join("?" * (len(COLONNES) + 1))
        noms = ", ".join(f'"{c}"' for c in COLONNES)
        con.executemany(
            f'INSERT INTO "{nom}" (geom, {noms}) VALUES ({places})',
            [(_point(ligne["longitude"], ligne["latitude"]),
              *(_python(ligne[c]) for c in COLONNES)) for ligne in t.to_dict("records")],
        )  # fmt: skip
        con.execute("INSERT INTO gpkg_contents (table_name, data_type, identifier) "
                    "VALUES ('layer_styles', 'attributes', 'layer_styles')")  # fmt: skip
        con.execute(
            "INSERT INTO layer_styles (f_table_catalog, f_table_schema, f_table_name, "
            "f_geometry_column, styleName, styleQML, useAsDefault) VALUES ('','',?,'geom',?,?,1)",
            (nom, nom, _style_qgis()),
        )
        con.commit()
    return chemin


def _style_qgis() -> str:
    """Les signes de la carte, pour QGIS : une catégorie par valeur de la colonne « etat »."""
    formes = {"circle": "circle", "circle-x": "circle", "diamond": "diamond", "square": "square",
              "square-x": "square", "x-thin": "cross2"}  # fmt: skip

    def rvb(couleur: str) -> str:
        return ",".join(str(int(couleur[i : i + 2], 16)) for i in (1, 3, 5)) + ",255"

    categories, symboles = "", ""
    for i, (etat, code) in enumerate(textes.NOMS.items()):
        nom, s = escape(etat, quote=True), style.SIGNES[code]
        categories += f'<category value="{nom}" label="{nom}" symbol="{i}" render="true"/>'
        options = {
            "name": formes[s.forme], "color": rvb(s.fond), "outline_color": rvb(s.contour),
            "outline_style": "solid" if s.trait else "no", "outline_width": s.trait * 0.26,
            "outline_width_unit": "MM", "size": round(s.taille * 0.26, 1), "size_unit": "MM",
        }  # fmt: skip
        couches = [options]
        if s.forme.endswith("-x"):  # la croix par-dessus : QGIS n'a pas de rond barré
            couches.append(options | {"name": "cross2", "size": round(s.taille * 0.18, 1)})
        siennes = "".join(
            '<layer class="SimpleMarker" enabled="1" pass="0"><Option type="Map">'
            + "".join(f'<Option name="{k}" type="QString" value="{v}"/>' for k, v in c.items())
            + "</Option></layer>" for c in couches
        )  # fmt: skip
        symboles += f'<symbol name="{i}" type="marker" alpha="1">{siennes}</symbol>'
    return ('<!DOCTYPE qgis PUBLIC "http://mrcc.com/qgis.dtd" "SYSTEM">'
            '<qgis version="3.28" styleCategories="Symbology"><renderer-v2 '
            f'type="categorizedSymbol" attr="etat"><categories>{categories}</categories>'
            f"<symbols>{symboles}</symbols></renderer-v2></qgis>")  # fmt: skip


def _python(valeur: Any) -> Any:
    return valeur.item() if hasattr(valeur, "item") else valeur


def excel(vue: Vue, chemin: Path, points: pd.DataFrame | None = None) -> Path:
    """Trois feuilles : « Points », « Enregistrements » (réservés compris, sans score) et « À
    lire », le sens des colonnes."""
    from openpyxl import Workbook

    t = table(vue, points)
    classeur = Workbook(write_only=True)
    _feuille(classeur, "Points", t, {"etat": 30, "etat_texte": 60, "site": 20, "projet": 24})
    r = vue.enregistrements
    if points is not None:
        r = r[r["point"].isin(points["id"])]
    r = r.sort_values(["site", "enregistreur", "debut_local"], kind="stable").head(LIGNES_EXCEL)
    ecarte = r["ecarte"].map({True: "écarté : son inutilisable", False: None})
    ecarte = ecarte.mask(r["sourd"], f"écarté : {textes.TROP_AIGU}".replace(": il", ": ce son"))
    enregistrements = pd.DataFrame({
        "point": r["point"], "site": r["site"], "enregistreur": r["enregistreur"],
        "fichier": r["chemin"].map(textes.nom_de_fichier), "dossier": _dossiers(vue, r["chemin"]),
        "debut": r["debut_local"], "duree_s": r["duree_s"],
        "score_sur_10": _notes(r["note"]),
        "signale": r["statut"].map({"positive": "oui", "suspect": "signal isolé",
                                    "negative": "non"} if vue.conclut else {}),
        "ecoute": r["ecoute"].map(textes.ECOUTES).replace("", None),
        "remarque": ecarte.where(~r["reserve"], "réservé à l'évaluation du modèle"),
    }).astype(object)  # fmt: skip
    enregistrements = enregistrements.where(enregistrements.notna(), None)
    _feuille(classeur, "Enregistrements", enregistrements,
             {"fichier": 34, "dossier": 60, "debut": 18})  # fmt: skip
    lire = [("Projet", vue.projet.nom), ("Cible", vue.nom_cible),
            ("Modèle", "aucun" if vue.modele is None else
             f"{vue.modele.nom}, du {textes.jour(textes.date_locale(vue.modele.cree_le))} "
             f"(identifiant : {vue.modele.id})"),
            ("Exporté le", textes.jour(datetime.now()))]  # fmt: skip
    if _inventees(t):
        lire.append(("Attention", textes.POSITIONS_INVENTEES))
    lire += [("", ""), *EXPLICATIONS.items(), ("debut", _heure(vue, r))]
    lire = [(nom, f"{sens} {textes.explication_score(vue)}" if nom == "score_max_sur_10" else sens)
            for nom, sens in lire]  # fmt: skip
    _feuille(classeur, "À lire", pd.DataFrame(lire, columns=["colonne", "sens"]),
             {"colonne": 24, "sens": 100})  # fmt: skip
    classeur.save(chemin)
    return Path(chemin)


def _heure(vue: Vue, rec: pd.DataFrame) -> str:
    """Dans quelle heure sont écrits les débuts ; par jeu quand le projet en règle plusieurs."""
    from kit.naturaliste.courbes import heures_du_lieu

    par_heure: dict[str, list[str]] = {}
    for jeu in sorted(rec["jeu"].unique()):
        par_heure.setdefault(heures_du_lieu(vue, jeu), []).append(jeu)
    dites = [h if len(par_heure) == 1 else f"{h} pour {', '.join(jeux)}"
             for h, jeux in par_heure.items()]  # fmt: skip
    return f"Feuille « Enregistrements » : début du son, en {' ; '.join(dites)}."


def _dossiers(vue: Vue, chemins: pd.Series) -> pd.Series:
    """Le dossier de chaque son : celui d'où l'application l'a ajouté, sinon celui du projet."""
    from kit.naturaliste.dossiers import dossiers_d_origine

    ailleurs = dossiers_d_origine(vue.projet)
    dedans = chemins.map(lambda c: c.rpartition("/")[0])
    return pd.Series([ailleurs.get(c, d) for c, d in zip(chemins, dedans, strict=True)],
                     index=chemins.index, dtype=object)  # fmt: skip


def _feuille(classeur: Any, nom: str, t: pd.DataFrame, largeurs: dict[str, int]) -> None:
    from openpyxl.cell import WriteOnlyCell
    from openpyxl.styles import Font
    from openpyxl.utils import get_column_letter

    feuille = classeur.create_sheet(nom)
    feuille.freeze_panes = "A2"
    for i, colonne in enumerate(t.columns, 1):
        largeur = largeurs.get(colonne, max(12, len(colonne) + 2))
        feuille.column_dimensions[get_column_letter(i)].width = largeur

    def case(valeur: Any) -> Any:
        if isinstance(valeur, str) and valeur.startswith("="):
            # Un nom de site n'est pas une formule.
            cellule = WriteOnlyCell(feuille, value=valeur)
            cellule.data_type = "s"
            return cellule
        return valeur

    entete = []
    for colonne in t.columns:
        cellule = WriteOnlyCell(feuille, value=colonne)
        cellule.font = Font(bold=True)
        entete.append(cellule)
    feuille.append(entete)
    for ligne in t.itertuples(index=False, name=None):
        feuille.append([case(v) for v in ligne])
    feuille.auto_filter.ref = f"A1:{get_column_letter(len(t.columns))}{len(t) + 1}"


FORMATS = {"gpkg": geopackage, "geojson": geojson, "xlsx": excel}


def octets(vue: Vue, extension: str, points: pd.DataFrame | None = None) -> bytes:
    """Le contenu du fichier, pour un bouton de téléchargement."""
    with tempfile.TemporaryDirectory() as dossier:
        return FORMATS[extension](vue, Path(dossier) / f"export.{extension}", points).read_bytes()
