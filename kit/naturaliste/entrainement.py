"""L'atelier d'un modèle : où en sont les écoutes, entraîner, comparer, mettre en service, revenir.

**Rien ne se remplace seul.** Entraîner ajoute un modèle, jamais en service. Le kit, lui, prend le
plus récent quand aucune adoption n'est inscrite : avant tout entraînement, celle du modèle en
service l'est donc (`_garder`). Un modèle n'est jamais effacé, revenir en arrière est une mise en
service de plus, et l'historique garde les deux.

**À la fin d'un entraînement**, le modèle est mesuré enregistrement par enregistrement, sur des
points d'écoute qu'il n'avait pas appris (`_unites_croisees`), quelle que soit la façon dont le kit
a choisi son seuil : sans le taux de fausses alertes par enregistrement, aucun point ne pourrait
passer de « à vérifier » à « probable ».

**Le jeu réservé s'use.** Une comparaison mesure les deux modèles sur les enregistrements réservés
(jeux gelés). Elle ne se fait que sur demande, son résultat est rangé et relu, et la page dit
combien de fois ce jeu a servi. Sans jeu réservé, ou quand il couvre trop peu de points d'écoute,
elle se fait sur les écoutes que les deux modèles ont apprises, chacun jugé là où il ne les avait
pas apprises. Dans un projet en lecture seule, elle ne se fait pas.

**Les calculs** (entraîner, passer un modèle sur les enregistrements déjà préparés) tournent dans
leur processus, `python -m kit.naturaliste.entrainement`, sous le gardien du kit et sous un genre à
part : leur suivi ne se mélange pas à celui d'une analyse. Ils tiennent aussi le verrou des
analyses, pour qu'un seul calcul écrive à la fois dans la base.
"""

from __future__ import annotations

import argparse
import json
import sqlite3
import sys
import time
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from kit.application import calculs
from kit.application.donnees import jobs_folder
from kit.core.config import config_path
from kit.naturaliste import modeles, qualite, suivi
from kit.naturaliste.donnees import Vue, en_vigueur, sans_avis
from kit.naturaliste.erreurs import ErreurClaire
from kit.naturaliste.fichiers import (
    date_de,
    ecrire,
    ecrire_json,
    lire_json,
    modifier_json,
    verrou,
)
from kit.naturaliste.modeles import Modele
from kit.naturaliste.projet import Projet, lire_garde, ouvrir
from kit.naturaliste.qualite import CROISEE, RESERVEE, Qualite

GENRE = suivi.ENTRAINEMENT  # nom du calcul pour `kit.application.calculs`
ENTRAINER, PASSER, MESURER = "entrainer", "passer", "mesurer"
MOTS = {ENTRAINER: "Entraînement", PASSER: "Mise à jour", MESURER: "Mesure"}
ATTENTE_S = 3.0  # le temps qu'un calcul lancé par un double clic se déclare
INTACTS = "Vos écoutes et vos modèles sont intacts."
COMPARAISONS = "comparaisons.json"
MEILLEUR, MOINS_BON, INDECIS, TROP_PEU = "meilleur", "moins_bon", "indecis", "trop_peu"
PARTAGE = "partage"  # mieux d'un côté, moins bien de l'autre
ALERTES, PRESENCES, CLASSEMENT = "alertes", "presences", "classement"


def _maintenant() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _parametres(con: sqlite3.Connection, modele: Modele) -> dict[str, Any]:
    from kit.core.db import model_params

    return model_params(con, modele.id, kind="head")


# --- Où en sont les écoutes -----------------------------------------------------------------------


@dataclass(frozen=True)
class Ecoutes:
    """Ce que le prochain entraînement peut apprendre, réservés et écartés exclus."""

    avec: int  # enregistrements où la cible a été entendue
    sans: int  # écoutés en entier sans l'entendre
    lieux: int  # emplacements (site, enregistreur) où elle a été entendue
    nouvelles: int  # préparés, et dont le dernier modèle n'a pas pu apprendre l'écoute
    a_preparer: int  # écoutés, mais jamais analysés : l'entraînement ne les verra pas
    dernier: Modele | None  # le modèle le plus récent, en service ou non
    reserves: int = 0  # enregistrements réservés, qu'aucun de ces nombres ne compte
    lieux_reserves: int = 0  # leurs emplacements
    commences: int = 0  # longs enregistrements commencés, à finir (`ecoute.commences`)


def ecoutes(vue: Vue) -> Ecoutes:
    from kit.naturaliste.ecoute import commences

    projet, connus = vue.projet, modeles.lister(vue.projet, vue.cible)
    tous = vue.enregistrements
    rec = tous[~tous["reserve"] & ~tous["ecarte"]]
    avec = rec[rec["ecoute"] == "entendu"]
    dernier = max(connus, key=lambda m: m.cree_le, default=None)
    nouvelles: set[str] = set()
    prepares: set[str] = set()
    with projet.lire() as con:
        if con is not None:
            nouvelles = _ecoutes_depuis(con, projet, dernier)
            encodeur = _encodeur(con, vue.modele or dernier)
            if encodeur is not None:
                prepares = _prepares(projet, encodeur)
    if dernier is not None:  # les autres sont dans `a_preparer` : ils ne s'apprennent pas
        nouvelles &= prepares
    touches = rec[rec["ecoute"] != ""]
    return Ecoutes(
        len(avec), int((rec["ecoute"] == "rien").sum()),
        len(avec[["site", "enregistreur"]].drop_duplicates()),
        int(rec["id"].isin(nouvelles).sum()),
        int((~touches["id"].isin(prepares)).sum()), dernier,
        int(tous["reserve"].sum()), 
        len(tous.loc[tous["reserve"], ["site", "enregistreur"]].drop_duplicates()),
        commences(vue),
    )  # fmt: skip


def _derniere_ecoute(con: sqlite3.Connection) -> int:
    return con.execute("SELECT MAX(span_id) FROM spans").fetchone()[0] or 0


def _ecoutes_depuis(con: sqlite3.Connection, projet: Projet, dernier: Modele | None) -> set[str]:
    """Les enregistrements dont l'écoute est nouvelle pour `dernier`. L'entraînement note la
    dernière écoute qu'il a lue : une réponse donnée pendant qu'il tournait est nouvelle. À défaut
    (modèle entraîné sans l'application), la date du modèle. Il note aussi les enregistrements
    écoutés qui n'étaient pas préparés : une fois préparés, leur écoute est nouvelle aussi."""
    notes = lire_json(modeles.fichier_mesures(projet, dernier.id)) if dernier else {}
    lue = notes.get("derniere_ecoute")
    if lue is not None:
        lignes = con.execute("SELECT DISTINCT recording_id FROM spans WHERE span_id > ?", (lue,))
    else:
        depuis = dernier.cree_le if dernier else ""
        lignes = con.execute("SELECT DISTINCT recording_id FROM spans WHERE created_at > ?",
                             (depuis,))  # fmt: skip
    nouvelles = {r for (r,) in lignes}
    if attendaient := notes.get("a_preparer"):
        nouvelles |= set(attendaient) & _prepares(projet, dernier.encodeur)
    return nouvelles


def _encodeur(con: sqlite3.Connection, modele: Modele | None) -> str | None:
    """Le stock sur lequel apprendre : celui du modèle, sinon le plus rempli."""
    if modele is not None:
        return modele.encodeur
    ligne = con.execute(
        "SELECT encoder_id FROM stock_channels GROUP BY encoder_id ORDER BY COUNT(*) DESC LIMIT 1"
    ).fetchone()
    return None if ligne is None else ligne[0]


_STOCKS: dict[Path, tuple[tuple, set[str]]] = {}  # stock : (dates de ses fichiers, contenu)


def _prepares(projet: Projet, encodeur: str) -> set[str]:
    """Enregistrements que le stock de l'encodeur contient vraiment. La base (`stock_channels`) en
    compte aussi qu'un arrêt a fait perdre. Relu seulement quand ses fichiers ont changé."""
    from kit.embedding.store import EmbeddingStore
    from kit.pipeline import stock_recordings

    stock = EmbeddingStore(config_path(projet.cfg, "embeddings"), encodeur)
    dates = tuple((str(f), date_de(f)) for f in stock.fragments())
    lu = _STOCKS.get(stock.directory, ((), set()))
    if lu[0] != dates:
        try:
            lu = dates, stock_recordings(projet.cfg, encodeur)
        except OSError:  # une analyse range ses fichiers en ce moment : au prochain affichage
            return lu[1]
        _STOCKS[stock.directory] = lu
    return lu[1]


def refus(vue: Vue, e: Ecoutes) -> str | None:
    """Pourquoi un entraînement est impossible ou inutile, en une phrase ; None s'il peut partir.
    Le kit vérifie encore tout lui-même avant d'écrire."""
    if vue.garde.scores_masques:
        return vue.garde.raison
    emplacements = vue.enregistrements[["site", "enregistreur"]].drop_duplicates()
    manque = []  # tout d'un coup : une condition dite après l'autre ferait revenir pour rien
    if len(emplacements) < 2 and e.avec < 2:
        manque.append("deux enregistrements où ce son est entendu")
    elif e.avec < 2 or (len(emplacements) > 1 and e.lieux < 2):
        manque.append("une présence entendue à deux emplacements différents")
    if not e.sans:
        manque.append("un enregistrement écouté en entier sans entendre ce son")
    if manque:
        return f"Il faut d'abord au moins {', et au moins '.join(manque)}."
    if e.dernier and not e.nouvelles and not reglages_changes(vue.projet, e.dernier):
        return (
            "Aucune écoute nouvelle pour le prochain modèle : un nouvel entraînement donnerait le "
            "même."
        )
    return None


def reglages_changes(projet: Projet, modele: Modele) -> bool:
    """Le seuil du projet se règle-t-il autrement que lors de l'entraînement de ce modèle ?"""
    from kit.evaluation.seuil import unit_rule

    try:
        regle = unit_rule(projet.cfg)
    except ValueError:  # réglage illisible : l'entraînement le dira
        return False
    if regle is None:
        return modele.unite is not None
    return modele.unite is None or not modele.seuil_id.endswith(f":{regle.tag}")


# Présences à partir desquelles on conseille un premier modèle plutôt que d'écouter encore au
# hasard. Il sera fragile, et le dira ; mais ses détections font trouver bien plus vite la suite.
PREMIER_MODELE = 10


@dataclass(frozen=True)
class Conseil:
    raison: str
    action: str
    objectif: str | None  # confirmer, aider, hasard, parcourir ; None : ouvrir `page`
    point: str | None = None
    page: str = "carte"
    entrainer: bool = False  # c'est d'abord l'entraînement qu'on conseille


def conseil(vue: Vue, e: Ecoutes) -> Conseil:
    """Ce qu'il y a de plus utile à faire maintenant : une écoute (`_ecoute_conseillee`), ou, quand
    tout est déjà écouté en entier, d'autres enregistrements. Jamais une écoute dont la file serait
    vide : elle menait à un écran « Rien à écouter »."""
    from kit.naturaliste.ecoute import file

    rec = vue.enregistrements
    libres = rec[~rec["ecarte"].astype(bool) & ~rec["reserve"].astype(bool)]
    if len(rec) and libres.empty:
        return _rien_d_ecoutable(vue, e)
    c = _ecoute_conseillee(vue, e)
    if c.page == "analyser":
        return c
    restent = libres[~libres["ecoute_entiere"].astype(bool)]
    if c.objectif in ("confirmer", "aider", None):  # elles ne prennent que ce que le modèle a noté
        notes = restent["analyse"].fillna(False).astype(bool) & restent["score_max"].notna()
        if (notes & (restent["ecoute"] != "entendu")).any():
            return c
        # Un « Pas sûr » se réécoute, même dans un enregistrement écouté en entier.
        if c.objectif == "confirmer" and len(file(vue, "confirmer", c.point, 1)):
            return c
        if len(restent):
            return Conseil(
                "Le plus utile maintenant : écouter d'autres enregistrements en entier, avec et "
                "sans ce son.", "Écouter quelques enregistrements", "parcourir",
            )  # fmt: skip
    if len(restent):
        return c
    if c.entrainer:
        raison = c.raison
    elif vue.modele is None and e.dernier:
        raison = ("Mettez d'abord un modèle en service, plus haut. Tout ce que contient le projet "
                  "est déjà écouté : il servira sur d'autres enregistrements.")  # fmt: skip
    else:
        raison = ("Tout ce que contient le projet est déjà écouté. Le plus utile maintenant : "
                  "ajouter des enregistrements, si possible d'autres lieux.")  # fmt: skip
    return Conseil(raison, "Analyser un dossier", None, page="analyser", entrainer=c.entrainer)


def _rien_d_ecoutable(vue: Vue, e: Ecoutes) -> Conseil:
    """Aucun enregistrement ne peut être écouté : on dit pourquoi, et rien sur les présences."""
    if vue.garde.scores_masques:  # analyser serait refusé aussi
        return Conseil(vue.garde.raison or "", "Voir la carte", None)
    rec = vue.enregistrements
    if rec["reserve"].all():
        pourquoi = "tous sont réservés à l'évaluation du modèle"
    elif rec["ecarte"].all():
        pourquoi = "tous sont inutilisables"
    else:
        pourquoi = "les uns sont réservés à l'évaluation du modèle, les autres inutilisables"
    debut = ("Mettez d'abord un modèle en service, plus haut. " if vue.modele is None and e.dernier
             else "")  # fmt: skip
    return Conseil(
        f"{debut}Aucun enregistrement du projet ne peut être écouté : {pourquoi}. Le plus utile "
        "maintenant : en ajouter d'autres.", "Analyser un dossier", None, page="analyser",
    )  # fmt: skip


def _ecoute_conseillee(vue: Vue, e: Ecoutes) -> Conseil:
    """L'écoute la plus utile maintenant. D'abord des présences, à des endroits variés : une mesure
    avec moins de 30 présences ou de 10 endroits est fragile, quel que soit le modèle. Les
    enregistrements où le modèle hésite viennent ensuite. Jamais une écoute que ce modèle ne permet
    pas : sans seuil, ni hésitation, ni tirage parmi ce qu'il écarte."""
    from kit.naturaliste.ecoute import hasard_possible, points_suivants
    from kit.naturaliste.textes import action_ecoute

    if vue.enregistrements.empty:
        return Conseil("Le projet n'a pas encore d'enregistrement.", "Ajouter des enregistrements",
                       None, page="analyser")  # fmt: skip
    if vue.modele is None:
        if not e.dernier and e.avec >= PREMIER_MODELE and refus(vue, e) is None:
            return Conseil("Entraînez un premier modèle : il dira ensuite quoi écouter.",
                           "Écouter quelques enregistrements", "parcourir",
                           entrainer=True)  # fmt: skip
        if not e.dernier and not e.sans and (n := e.commences):
            combien = "Un enregistrement est commencé" if n < 2 else \
                f"{n} enregistrements sont commencés"  # fmt: skip
            return Conseil(
                f"{combien}, aucun n'est écouté en entier. Le plus utile maintenant : en finir un.",
                "Finir un enregistrement commencé", "parcourir",
            )  # fmt: skip
        ou = ", à des points d'écoute variés" if len(vue.points) > 1 else ""
        return Conseil(
            "Mettez d'abord un modèle en service, plus haut : il dira ensuite quelles écoutes lui "
            "sont utiles." if e.dernier else
            f"Le plus utile maintenant : écouter des enregistrements, avec et sans ce son{ou}.",
            "Écouter quelques enregistrements", "parcourir",
        )  # fmt: skip
    a_voir = vue.points[vue.points["etat"].isin(("probable", "a_verifier"))]
    if e.avec and not e.sans:
        raison = "Le plus utile maintenant : des enregistrements sans ce son."
        if hasard_possible(vue) is None:
            return Conseil(raison, "Vérifier au hasard", "hasard")
        return Conseil(raison, "Écouter quelques enregistrements", "parcourir")
    if vue.modele.seuil is None:  # il ne signale rien et n'hésite sur rien : il classe, c'est tout
        if e.avec < qualite.MIN_AVEC or e.lieux < qualite.MIN_LIEUX:
            return Conseil(
                "Le plus utile maintenant : trouver d'autres présences. Le modèle ne signale rien, "
                "mais il classe les enregistrements.", action_ecoute(vue.points), "confirmer",
            )  # fmt: skip
        return Conseil(
            "Le plus utile maintenant : écouter d'autres enregistrements en entier, avec et sans "
            "ce son.", "Écouter quelques enregistrements", "parcourir",
        )  # fmt: skip
    if e.avec < qualite.MIN_AVEC or e.lieux < qualite.MIN_LIEUX:
        manque = (
            "confirmer d'autres présences"
            if e.avec < qualite.MIN_AVEC
            else "confirmer des présences à d'autres emplacements"
        )
        raison = f"Le plus utile maintenant : {manque}."
        ouverts = vue.points[vue.points["n_utilisables"] > 0]
        restent = ouverts.sort_values("n_detections", ascending=False)
        if a_voir.empty and e.avec < qualite.MIN_AVEC and restent["n_detections"].any():
            return Conseil(
                f"{raison} Des détections restent à écouter là où la présence est déjà confirmée.",
                action_ecoute(ouverts), "confirmer", restent["id"].iloc[0],
            )  # fmt: skip
        if (ouverts["etat"] == "confirmee").all():  # plus aucun point d'écoute à confirmer
            if e.lieux >= qualite.MIN_LIEUX:
                return Conseil(raison, action_ecoute(vue.points), "confirmer")
            tous = "du projet" if len(ouverts) == len(vue.points) else "où l'on peut écouter"
            return Conseil(
                "Le plus utile maintenant : ajouter des enregistrements d'autres lieux. La "
                f"présence est déjà confirmée à tous ceux {tous}.", "Analyser un dossier", None,
                page="analyser",
            )  # fmt: skip
        if a_voir.empty:
            return Conseil(raison, "Choisir un point sur la carte", None)
        # « À vérifier » vient aussi d'un seul doute : ce qui attend une écoute se dit à part.
        if n := int((a_voir["n_detections"] > 0).sum()):
            raison += (" Un point d'écoute a des détections à écouter." if n == 1 else
                       f" {n} points d'écoute ont des détections à écouter.")  # fmt: skip
        else:
            n = len(a_voir)
            raison += (" Un point d'écoute est à vérifier à l'oreille." if n == 1 else
                       f" {n} points d'écoute sont à vérifier à l'oreille.")  # fmt: skip
        return Conseil(raison, action_ecoute(vue.points), "confirmer", points_suivants(vue)[0])
    return Conseil(
        "Le plus utile maintenant : écouter les passages où le modèle hésite.",
        "Aider le modèle", "aider",
    )  # fmt: skip


# --- Ce qu'on sait d'un modèle --------------------------------------------------------------------


def _ranger_mesures(projet: Projet, modele: Modele, **nouvelles: Any) -> None:
    fichier = modeles.fichier_mesures(projet, modele.id)
    modifier_json(fichier, lambda avant: {**avant, "modele": modele.id, **nouvelles})


@dataclass(frozen=True)
class Fiche:
    """Un modèle et ce qu'on en sait. `reglages` : les conditions, pour le détail replié."""

    modele: Modele
    qualite: Qualite | None  # celle qu'on montre
    autre: Qualite | None  # l'autre mesure, s'il y en a deux
    fausses_alertes_max: float | None  # tolérance demandée, pour 100
    presences_min: float | None  # part de présences demandée
    precision_min: float | None  # part demandée de passages justes, parmi ceux qui sont signalés
    precision_tenue: float | None  # celle qui a fixé le seuil, si le kit l'a relevée
    rapport_min: float | None  # … pour signaler au moins tant de fois plus avec ce son que sans
    reglages_changes: bool


def fiche(projet: Projet, modele: Modele) -> Fiche:
    """Ne mesure rien : lit ce que l'entraînement et les comparaisons ont rangé."""
    with projet.lire() as con:
        parametres = _parametres(con, modele)
        ligne = con.execute(
            "SELECT params_json FROM models WHERE model_id = ? AND kind = 'encoder'",
            (modele.encodeur,),
        ).fetchone()
    fenetre = json.loads(ligne[0] or "{}").get("window_s") if ligne else None
    rangees = lire_json(modeles.fichier_mesures(projet, modele.id))
    q, autre = qualite.mesures(modele, parametres, rangees, fenetre)
    d = parametres.get("decision") or {}
    return Fiche(
        modele, q, autre, d.get("max_false_positives"), d.get("min_recall"),
        d.get("min_precision"), *((d.get("floor"), d.get("min_likelihood_ratio"))
                                  if d.get("raised") else (None, None)),
        reglages_changes(projet, modele),
    )  # fmt: skip


@dataclass(frozen=True)
class MiseEnService:
    le: str
    modele: Modele
    avant: Modele | None
    par: str | None


def historique(projet: Projet, cible: str) -> list[MiseEnService]:
    """Les mises en service de la cible, la plus ancienne d'abord, d'après les adoptions inscrites
    dans la base ; deux de suite du même modèle n'en font qu'une."""
    par_version = {
        (m.encodeur, m.version, m.methode): m for m in modeles.lister(projet, cible)
    }  # fmt: skip
    sortie: list[MiseEnService] = []
    with projet.lire() as con:
        if con is None:
            return []
        lignes = con.execute(
            "SELECT name, version, params_json, created_at FROM models WHERE kind = 'adoption' "
            "ORDER BY rowid"
        ).fetchall()
    for encodeur, version, texte, cree_le in lignes:
        p = json.loads(texte or "{}")
        modele = par_version.get((encodeur, version, p.get("method") or modeles.LOGISTIQUE))
        if modele is None or p.get("target") not in (None, cible):
            continue
        avant = sortie[-1].modele if sortie else None
        if avant is None or avant.id != modele.id:
            sortie.append(
                MiseEnService(p.get("adopted_at") or cree_le, modele, avant, p.get("par"))
            )
    return sortie


# --- Comparer -------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Comparaison:
    """Les deux modèles sur les mêmes enregistrements. `verdict` porte sur le nouveau. Trois écarts
    sont jugés, chacun par le même tirage avec remise des points d'écoute : les fausses alertes et
    les présences signalées, au réglage de chaque modèle, et le classement (les enregistrements avec
    la cible passent-ils devant les autres ?), qui ne dit rien du réglage."""

    ancien: Modele
    nouveau: Modele
    qualite_ancien: Qualite
    qualite_nouveau: Qualite
    verdict: str
    ecarts: dict[str, Ecart]  # ALERTES, PRESENCES, CLASSEMENT
    lieux: int  # emplacements comparés
    lieux_avec: int  # ceux où la cible est entendue
    lieux_sans: int  # ceux où un enregistrement est sans elle
    rang: int  # combien de paires de modèles ce jeu a déjà départagées, celle-ci comprise

    @property
    def reservee(self) -> bool:
        """Sur des enregistrements réservés, sinon sur les écoutes que les deux ont apprises."""
        return self.qualite_nouveau.source == RESERVEE


@dataclass(frozen=True)
class Ecart:
    """Nouveau moins ancien, de 0 à 1. `sens` : 1, le nouveau fait mieux ; -1, moins bien ; 0, rien
    n'est démontré."""

    ecart: float
    bas: float
    haut: float
    sens: int


def lieux_necessaires() -> int:
    """Emplacements avec la cible, et sans elle, sous lesquels aucun verdict n'est rendu : les
    présences signalées ne varient qu'entre les premiers, les fausses alertes qu'entre les autres.
    """
    from kit.evaluation.evaluate import MIN_PAIRED_UNITS

    return MIN_PAIRED_UNITS


def _jeu_commun(projet: Projet, ancien: Modele, nouveau: Modele) -> tuple[str, set[str]]:
    """Le jeu gelé le plus récent qu'aucun des deux n'a pu apprendre."""
    from kit.inputs.frozen import frozen_versions, latest_frozen

    geles = frozen_versions(projet.cfg)
    if not geles:
        raise ErreurClaire(
            "Comparaison impossible : ce projet n'a pas d'enregistrements réservés.",
            "Il en faut que les modèles n'ont jamais appris. Demandez à la personne qui gère le "
            "projet d'en mettre de côté.",
        )
    partition = bool((projet.cfg.get("plan") or {}).get("partition_file"))
    permis = []
    with projet.lire() as con:
        for m in (ancien, nouveau):
            p = _parametres(con, m)
            exclus = set(p.get("frozen_excluded") or ()) & set(geles)
            # Garde levée à l'entraînement : les points d'écoute de test ont pu être appris.
            if not exclus or (partition and p.get("test_points_excluded") is None):
                raise ErreurClaire(
                    f"Comparaison impossible : {m.nom} a pu apprendre les enregistrements "
                    "réservés.",
                    "Il ne peut pas être jugé dessus.",
                )
            permis.append(exclus)
    communs = permis[0] & permis[1]
    if not communs:
        raise ErreurClaire(
            "Comparaison impossible : aucun enregistrement réservé n'est inconnu des deux modèles."
        )
    jeu = latest_frozen({v: geles[v] for v in communs})
    return jeu, set(geles[jeu]["recording_id"])


def _etat_du_jeu(con: sqlite3.Connection, ids: set[str]) -> list[Any]:
    """Change si les écoutes du jeu réservé changent : une vieille mesure est alors refaite."""
    lignes = [s for s, r in con.execute("SELECT span_id, recording_id FROM spans") if r in ids]
    return [len(ids), len(lignes), max(lignes, default=0)]


def _doutes(con: sqlite3.Connection, cible: str) -> pd.DataFrame:
    """`open_questions` du kit, sans les écoutes qu'une plus récente a remplacées : il lit aussi
    l'étiquette de celles-ci, et un « Pas sûr » corrigé en « Rien » resterait hors de la mesure."""
    from kit.evaluation.seuil import open_questions
    from kit.inputs.dataset import current_intervals, load_spans
    from kit.inputs.labels import is_unknown

    doutes, (extraits, intervalles) = open_questions(con, cible), load_spans(con)
    valables = en_vigueur(extraits)
    ouvertes = valables["other_label"].map(lambda e: sans_avis(e, cible) or is_unknown(e))
    lieu = ["recording_id", "start_s", "end_s"]
    encore = pd.concat([valables.loc[ouvertes.astype(bool), lieu],
                        current_intervals(extraits, intervalles)[lieu]])  # fmt: skip
    perimees = set(extraits.loc[~extraits["span_id"].isin(valables["span_id"]), lieu]
                   .itertuples(index=False, name=None))  # fmt: skip
    perimees -= set(encore.itertuples(index=False, name=None))
    garde = [x not in perimees for x in doutes[lieu].itertuples(index=False, name=None)]
    return doutes[pd.Series(garde, index=doutes.index, dtype=bool)]


def _unites_reservees(
    con: sqlite3.Connection, projet: Projet, modele: Modele, ids: set[str]
) -> pd.DataFrame:
    """Une ligne par enregistrement réservé jugeable : `recording_id, score, y, group, signale,
    site, duree_s, qualite`. Mêmes règles que `service.evaluate_frozen`, qui ne rend que des
    totaux."""
    from kit.embedding.store import gated_mask
    from kit.evaluation.seuil import decision_units
    from kit.heads.signal_processing import apply_gate
    from kit.inputs.dataset import recording_durations, select_target, target_y, training_set
    from kit.service import encoder_params, load_head, store_for

    try:
        tete, p = load_head(
            con, modele.encodeur, modele.version, modele.cible, modele.methode, cfg=projet.cfg
        )
        stock = store_for(projet.cfg, modele.encodeur)
        chemins, meta = stock.load_meta()
    except (OSError, ValueError) as error:
        raise ErreurClaire(
            f"Le fichier de {modele.nom} ne se lit pas.",
            "Branchez le disque du projet, puis réessayez.",
            str(error),
        ) from error
    rangs = np.flatnonzero(meta["recording_id"].isin(ids).to_numpy())
    grille = meta.iloc[rangs].reset_index(drop=True)
    grille["dur_s"] = encoder_params(con, modele.encodeur)["window_s"]
    data = training_set(con, grille) if len(grille) else pd.DataFrame()
    if len(data):
        data = select_target(data, modele.cible)[0]
    if data.empty:
        raise ErreurClaire(
            f"Comparaison impossible : {modele.nom} n'a pas analysé les enregistrements réservés.",
            "Il faut d'abord les passer par ce modèle.",
        )
    lignes = rangs[data["row"].to_numpy()]
    x = stock.load_rows(chemins, lignes).astype(np.float32)
    scores = apply_gate(tete.decision(x), ~gated_mask(meta.iloc[lignes]))
    data = data.assign(score=scores, y=target_y(data, modele.cible),
                       duration_s=data["recording_id"].map(recording_durations(con)))  # fmt: skip
    unites = decision_units(
        data, data["y"].to_numpy(), scores, "recording", groups=data["point"].to_numpy(),
        doubts=_doutes(con, modele.cible),
    )  # fmt: skip
    unites["par_modele"] = _trouves_par_un_modele(con, modele.cible, unites["recording_id"])
    seuils = pd.Series(float(p["threshold"]), index=unites["recording_id"])
    return _decrire(projet, data, unites, seuils, p.get("decision"))


def _decrire(
    projet: Projet, data: pd.DataFrame, unites: pd.DataFrame, seuils: pd.Series,
    decision: dict[str, Any] | None,
) -> pd.DataFrame:  # fmt: skip
    """`unites`, une ligne par enregistrement, avec `signale` (la décision du kit, au seuil de
    `seuils`, par enregistrement), `site` et `qualite`. `data` : ses passages et leur `score`."""
    from kit.results.aggregate import aggregate_recording, aggregate_rule

    regle = aggregate_rule(projet.cfg["aggregate"], decision)
    siens = data[data["recording_id"].isin(seuils.index)].sort_values("offset_s")
    signales = {
        rid: aggregate_recording(
            g["score"].to_numpy(), float(seuils[rid]), g["offset_s"].to_numpy(), **regle
        )[1] == "positive"
        for rid, g in siens.groupby("recording_id")
    }  # fmt: skip
    fini = np.isfinite(unites["score"])
    plancher = unites.loc[fini, "score"].min() - 1 if fini.any() else 0.0
    return unites.assign(
        score=unites["score"].where(fini, plancher),
        signale=unites["recording_id"].map(signales).astype(bool),
        **_descriptions(data, unites["recording_id"]),
    )


def _trouves_par_un_modele(
    con: sqlite3.Connection, cible: str, enregistrements: pd.Series
) -> pd.Series:
    """La présence n'y est-elle connue que par des écoutes de ce qu'un modèle signalait ? Ce qu'il
    a manqué ne s'y trouve pas : un modèle semble y retrouver plus qu'en réalité."""
    from kit.inputs.dataset import current_intervals, load_spans
    from kit.inputs.labels import UNCERTAIN_LABELS, target_of
    from kit.naturaliste.ecoute import trouve_par_un_modele

    t = current_intervals(*load_spans(con))
    t = t[(t["label"].map(target_of) == cible) & ~t["label"].isin(UNCERTAIN_LABELS)]
    extraits = {
        n: trouve_par_un_modele(source, raison, cible)
        for n, source, raison in con.execute(
            "SELECT span_id, source, json_extract(conditions, '$.candidate_reason') FROM spans"
        )
    }
    signales = t["span_id"].map(extraits).astype(bool)
    connus = signales.groupby(t["recording_id"]).all()
    return enregistrements.isin(connus.index[connus])


def _descriptions(data: pd.DataFrame, enregistrements: pd.Series) -> dict[str, pd.Series]:
    """Site, durée et meilleure qualité de son des passages avec la cible, par enregistrement."""
    premiers = data.groupby("recording_id")[["site", "duration_s"]].first()
    sortie = {"site": enregistrements.map(premiers["site"]),
              "duree_s": enregistrements.map(premiers["duration_s"])}  # fmt: skip
    if "quality" in data:
        avec = data[(data["y"] == 1) & data["quality"].notna()]
        sortie["qualite"] = enregistrements.map(
            avec.groupby("recording_id")["quality"].agg(lambda q: min(map(str, q)))
        )
    return sortie


def _comparaisons(projet: Projet) -> list[dict[str, Any]]:
    return list(lire_json(projet.donnees_app / COMPARAISONS).get("faites") or [])


def deja_comparees(projet: Projet, modele: Modele) -> bool:
    """Une comparaison de ce modèle a-t-elle conclu ? Sans verdict, ou sans différence démontrée, il
    attend toujours : d'autres écoutes peuvent encore le départager."""
    return any(modele.id in (c["ancien"], c["nouveau"]) and c["verdict"] not in (INDECIS, TROP_PEU)
               for c in _comparaisons(projet))  # fmt: skip


def _lieux(unites: pd.DataFrame) -> dict[int, int]:
    """Nombre d'emplacements avec la cible (1) et sans elle (0)."""
    n = unites.groupby("y")["group"].nunique()
    return {y: int(n.get(y, 0)) for y in (1, 0)}


def _assez(unites: pd.DataFrame) -> bool:
    return min(_lieux(unites).values()) >= lieux_necessaires()


def _lieux_ecoutes(con: sqlite3.Connection, ids: set[str]) -> int:
    """Points d'écoute (au sens du kit) des enregistrements `ids` déjà écoutés."""
    return len({tuple(lieu) for r, *lieu in con.execute(
        "SELECT DISTINCT recording_id, dataset, site, mic_id FROM recordings "
        "JOIN spans USING (recording_id)") if r in ids})  # fmt: skip


def _rangee(
    projet: Projet, ancien: Modele, nouveau: Modele, jeu: str | None, etat: list[Any]
) -> dict[str, Any] | None:
    return next(
        (c for c in _comparaisons(projet) if "lieux_avec" in c  # sinon, verdict d'avant à refaire
         and not any(qualite.depuis_json(q).d_un_seul_point for q in c["mesures"])
         and (c["ancien"], c["nouveau"], c["jeu"], c["etat"])
         == (ancien.id, nouveau.id, jeu, etat)), None,
    )  # fmt: skip


def _en_commun(tables: list[pd.DataFrame]) -> tuple[pd.DataFrame, pd.DataFrame] | None:
    """Les deux tables sur les mêmes enregistrements, dans le même ordre, avec les écoutes que
    connaît la seconde (une réponse a pu être corrigée entre deux entraînements). None s'il n'y en
    a pas avec la cible et sans elle."""
    communs = set(tables[0]["recording_id"]) & set(tables[1]["recording_id"])
    a, b = (
        t[t["recording_id"].isin(communs)].sort_values("recording_id").reset_index(drop=True)
        for t in tables
    )
    if b["y"].nunique() < 2:
        return None
    return a.assign(y=b["y"], group=b["group"]), b


def _paire_apprise(
    projet: Projet, ancien: Modele, nouveau: Modele, faute_de_mieux: bool
) -> tuple[pd.DataFrame, pd.DataFrame] | None:
    """Les deux modèles sur les écoutes que chacun a apprises, jugées à l'entraînement sans leur
    point d'écoute. None si l'un a été entraîné sans l'application, ou, sauf `faute_de_mieux`, si
    trop peu de points d'écoute y sont pour conclure."""
    tables = [_unites_apprises(projet, m) for m in (ancien, nouveau)]
    if any(t is None for t in tables):
        return None
    paire = _en_commun(tables)
    if paire is None or faute_de_mieux:
        return paire
    return paire if _assez(paire[1]) else None


def _sur_quoi(
    projet: Projet, ancien: Modele, nouveau: Modele
) -> tuple[str | None, set[str], list[Any], tuple[pd.DataFrame, pd.DataFrame] | None, bool]:
    """(jeu réservé, ses enregistrements, leur état, ou la paire des écoutes apprises ; y a-t-il
    assez d'emplacements pour conclure ?). Le choix ne dépend que des effectifs. Lève une
    `ErreurClaire` qui commence par « Comparaison impossible » quand rien ne permet de juger."""
    from kit.inputs.dataset import heard_recordings

    garde = lire_garde(projet)
    if garde.scores_masques:
        raise ErreurClaire(garde.raison or "", detail=garde.detail)
    jeu, ids, etat, impossible, assez = None, set(), [], None, False
    try:
        jeu, ids = _jeu_commun(projet, ancien, nouveau)
        with projet.lire() as con:
            etat = _etat_du_jeu(con, ids)
            entendus = ids & set(heard_recordings(con, nouveau.cible))
            assez = min(_lieux_ecoutes(con, entendus), _lieux_ecoutes(con, ids - entendus)) \
                >= lieux_necessaires()  # fmt: skip
    except ErreurClaire as e:
        impossible = e
    paire = None if assez else _paire_apprise(projet, ancien, nouveau, impossible is not None)
    if paire is not None:
        return None, set(), ["ecoutes", len(paire[1])], paire, _assez(paire[1])
    if impossible is not None:
        raise impossible
    return jeu, ids, etat, None, assez


def sans_recours(projet: Projet, ancien: Modele, nouveau: Modele) -> bool:
    """Aucune écoute de plus ne permettra-t-elle de départager ces deux modèles ? C'est le cas d'un
    projet sans enregistrements réservés, quand l'un des deux, ou les deux, n'ont pas la mesure que
    l'application fait à l'entraînement : on ne sait pas ce qu'ils ont répondu aux emplacements
    qu'ils n'avaient pas appris. Une mesure coupée qui peut se refaire est un recours
    (`a_mesurer_d_abord`)."""
    from kit.inputs.frozen import frozen_versions

    return not frozen_versions(projet.cfg) and bool(_sans_mesure(projet, ancien, nouveau)) \
        and a_mesurer_d_abord(projet, ancien, nouveau) is None  # fmt: skip


def _sans_mesure(projet: Projet, *deux: Modele) -> list[Modele]:
    return [m for m in deux if not _fichier_apprises(projet, m).is_file()]


def a_mesurer_d_abord(projet: Projet, ancien: Modele, nouveau: Modele) -> Modele | None:
    """Le seul des deux sans mesure, quand elle a été coupée et que la page propose de la
    refaire : ensuite, les deux pourront se comparer."""
    manquent = _sans_mesure(projet, ancien, nouveau)
    dernier = travail(projet)
    laisse = dernier.a_mesurer if dernier is not None and not dernier.en_cours else None
    return laisse if laisse is not None and [m.id for m in manquent] == [laisse.id] else None


def departageables(projet: Projet, ancien: Modele, nouveau: Modele) -> bool:
    """Y a-t-il assez d'emplacements écoutés pour qu'une comparaison conclue ? Ne mesure rien."""
    try:
        return _sur_quoi(projet, ancien, nouveau)[-1]
    except ErreurClaire:
        return False


def comparer(projet: Projet, ancien: Modele, nouveau: Modele) -> Comparaison:
    """Compare les deux modèles sur les mêmes enregistrements, ou relit la comparaison déjà faite :
    sur le jeu réservé ; à défaut, ou s'il couvre trop peu d'emplacements, sur les écoutes que les
    deux ont apprises (`_sur_quoi`). Un jeu réservé où ce son ne vient que d'un point ne donne aucun
    nombre : ce serait le résultat de ce point, qui doit rester caché."""
    projet.interdire_ecriture()
    jeu, ids, etat, paire, _ = _sur_quoi(projet, ancien, nouveau)
    faites = _comparaisons(projet)
    deja = _rangee(projet, ancien, nouveau, jeu, etat)
    if deja is None and paire is None:
        with projet.lire() as con:
            tables = [_unites_reservees(con, projet, m, ids) for m in (ancien, nouveau)]
        paire = _en_commun(tables)
        if paire is None:
            raise ErreurClaire("Comparaison impossible : il faut des enregistrements réservés où "
                               "ce son est entendu, et d'autres sans lui.")  # fmt: skip
        if paire[1].groupby("y")["group"].nunique().min() < 2:
            paire = _paire_apprise(projet, ancien, nouveau, True)
            if paire is None:
                raise ErreurClaire("Trop peu de points d'écoute réservés avec ce son, ou sans lui, "
                                   "pour donner un résultat.")  # fmt: skip
            jeu, etat = None, ["ecoutes", len(paire[1])]
            deja = _rangee(projet, ancien, nouveau, jeu, etat)
    if deja is None:
        deja = _juger(projet, ancien, nouveau, *paire, jeu, etat)
        # Relues au moment d'écrire : un autre onglet a pu en finir une pendant ce calcul.
        modifier_json(projet.donnees_app / COMPARAISONS,
                      lambda d: {"faites": [*(d.get("faites") or []), deja]})  # fmt: skip
        faites = _comparaisons(projet)
    qa, qb = (qualite.depuis_json(q) for q in deja["mesures"])
    return Comparaison(
        ancien, nouveau, qa, qb, deja["verdict"],
        {nom: Ecart(**e) for nom, e in deja["ecarts"].items()}, deja["lieux"],
        deja["lieux_avec"], deja["lieux_sans"], _rang(projet, faites, deja) if jeu else 0,
    )  # fmt: skip


def _part_signalee(classe: int) -> Any:
    """La part signalée des enregistrements avec la cible (1) ou sans elle (0), en métrique du
    kit : elle reçoit la réponse vraie et la décision."""

    def metrique(y: np.ndarray, signale: np.ndarray) -> float:
        siens = signale[y == classe]
        return float(siens.mean()) if len(siens) else float("nan")

    return metrique


def _juger(
    projet: Projet, ancien: Modele, nouveau: Modele, a: pd.DataFrame, b: pd.DataFrame,
    jeu: str | None, etat: list[Any],
) -> dict[str, Any]:  # fmt: skip
    """Mesure et départage. Trois écarts regardés, donc trois occasions de se tromper : chacun se
    juge à 5 % / 3 (Bonferroni)."""
    from kit.evaluation.evaluate import average_precision, paired_bootstrap

    y, points = b["y"].to_numpy(int), b["group"].to_numpy()
    tirages, graine = projet.cfg["benchmark"]["n_boot"], projet.cfg["head"]["seed"]
    ecarts = {}
    for nom, colonne, metrique, mieux in (
        (ALERTES, "signale", _part_signalee(0), -1),
        (PRESENCES, "signale", _part_signalee(1), 1),
        (CLASSEMENT, "score", average_precision, 1),
    ):
        e = paired_bootstrap(
            y, b[colonne].to_numpy(float), a[colonne].to_numpy(float), points, metrique,
            n_boot=tirages, seed=graine, alpha=0.05 / 3,
        )  # fmt: skip
        sens = 0 if not e["significant"] else mieux if e["lo"] > 0 else -mieux
        ecarts[nom] = {"ecart": e["diff"], "bas": e["lo"], "haut": e["hi"], "sens": sens}
    sens = {e["sens"] for e in ecarts.values()}
    if not _assez(b):
        verdict = TROP_PEU
    elif -1 in sens:
        verdict = PARTAGE if 1 in sens else MOINS_BON
    else:
        verdict = MEILLEUR if 1 in sens else INDECIS
    quand, mesures = _maintenant(), []
    for modele, table in ((ancien, a), (nouveau, b)):
        q = qualite.mesurer(
            table, quand, jeu, average_precision(y, table["score"].to_numpy()), tirages, graine,
            RESERVEE if jeu else CROISEE,
        )  # fmt: skip
        mesures.append(q.en_json())
        if jeu:
            fichier = modeles.fichier_mesures(projet, modele.id)
            with verrou(fichier):
                rangees = lire_json(fichier).get("reservees") or {}
                _ranger_mesures(projet, modele, reservees={**rangees, jeu: q.en_json()})
    return {
        "ancien": ancien.id, "nouveau": nouveau.id, "jeu": jeu, "etat": etat, "le": quand,
        "verdict": verdict, "ecarts": ecarts, "lieux": len(np.unique(points)),
        "lieux_avec": _lieux(b)[1], "lieux_sans": _lieux(b)[0], "mesures": mesures,
    }  # fmt: skip


def _rang(projet: Projet, faites: list[dict[str, Any]], celle_ci: dict[str, Any]) -> int:
    """Le rang de cette comparaison parmi celles qu'on sait avoir faites sur ce jeu : celles de
    l'application, et les réentraînements jugés par l'autre application."""
    paires = list(
        dict.fromkeys(frozenset((c["ancien"], c["nouveau"])) for c in faites
                      if c["jeu"] == celle_ci["jeu"])
    )  # fmt: skip
    with projet.lire() as con:
        textes = con.execute("SELECT params_json FROM models WHERE kind = 'adoption'").fetchall()
    ailleurs = sum(bool(json.loads(t or "{}").get("frozen_new")) for (t,) in textes)
    return ailleurs + 1 + paires.index(frozenset((celle_ci["ancien"], celle_ci["nouveau"])))


# --- Mettre en service ----------------------------------------------------------------------------


def _inscrire(
    con: sqlite3.Connection, projet: Projet, modele: Modele, raison: str, preuves: dict[str, Any]
) -> None:
    from kit.service import adopt_head

    adopt_head(
        con, modele.encodeur, modele.version, raison, preuves, target=modele.cible,
        method=modele.methode, cfg=projet.cfg,
    )  # fmt: skip


def mettre_en_service(projet: Projet, modele: Modele, personne: str | None = None) -> None:
    """Fait servir `modele`, dans la base (une ligne d'historique) puis dans l'application. Les
    écoutes et les présences confirmées n'en dépendent pas. Revenir en arrière : la même fonction
    sur l'ancien modèle."""
    projet.interdire_ecriture()
    servi = modeles.en_service(projet, modele.cible)  # relu : `modele` peut dater
    if servi is not None and servi.id == modele.id:
        return
    preuves: dict[str, Any] = {"par": personne} if personne else {}
    faites = [c for c in _comparaisons(projet) if modele.id in (c["ancien"], c["nouveau"])]
    if faites:
        cles = ("ancien", "nouveau", "jeu", "le", "verdict", "ecarts", "lieux")
        preuves["comparaison"] = {k: faites[-1].get(k) for k in cles}
    try:
        with projet.ecrire() as con:
            _inscrire(con, projet, modele, "mis en service dans l'application", preuves)
    except (OSError, ValueError) as error:
        raise ErreurClaire(
            f"{modele.nom} ne peut pas être mis en service : son fichier ne se lit pas.",
            "Le modèle en service n'a pas changé.",
            str(error),
        ) from error
    modeles.retenir_en_service(projet, modele)


def _garder(con: sqlite3.Connection, projet: Projet, cible: str) -> Modele | None:
    """Avant un entraînement : inscrit le modèle en service s'il ne l'est nulle part. Sinon le kit
    prendrait le nouveau, le plus récent, sans que personne l'ait choisi."""
    from kit.service import adopted_version

    servi = modeles.en_service(projet, cible)
    if servi is None:
        return None
    if adopted_version(con, servi.encodeur, cible, servi.methode) is None:
        try:
            _inscrire(con, projet, servi, "en service avant le réentraînement", {})
        except (OSError, ValueError) as error:  # fichier perdu : l'application, elle, s'en souvient
            print(f"adoption non inscrite : {error}", flush=True)
    modeles.retenir_en_service(projet, servi)
    return servi


@dataclass(frozen=True)
class Reste:
    """Enregistrements montrables que ce modèle n'a pas encore vus."""

    prets: int  # déjà préparés : le modèle peut les passer tout de suite
    a_analyser: int  # à faire par l'onglet Analyser


def reste(vue: Vue) -> Reste:
    """D'après la vue de ce modèle (`donnees.charger` pour un modèle qui n'est pas en service)."""
    if vue.modele is None or vue.garde.scores_masques:
        return Reste(0, 0)
    rec = vue.enregistrements
    rec = rec[~rec["reserve"] & ~rec["ecarte"]]
    a_faire = rec.loc[~rec["analyse"].fillna(False).astype(bool), "id"]
    if a_faire.empty:
        return Reste(0, 0)
    prets = int(a_faire.isin(_prepares(vue.projet, vue.modele.encodeur)).sum())
    return Reste(prets, len(a_faire) - prets)


# --- Les calculs détachés -------------------------------------------------------------------------


@dataclass(frozen=True)
class Travail:
    """Le dernier entraînement, ou le dernier passage d'un modèle sur les enregistrements."""

    genre: str  # ENTRAINER, PASSER, MESURER
    cible: str
    etat: str  # calculs.RUNNING, DONE, FAILED, STOPPED, LOST
    secondes: float
    modele: str | None  # le modèle entraîné, ou celui qu'on passe
    erreur: ErreurClaire | None
    a_mesurer: Modele | None = None  # entraîné, mais coupé avant sa mesure, qui peut se refaire

    @property
    def en_cours(self) -> bool:
        return self.etat == calculs.RUNNING


def travail(projet: Projet) -> Travail | None:
    """None aussi pour un projet en lecture seule, où l'on ne calcule rien."""
    if projet.lecture_seule:
        return None
    dossier = jobs_folder(projet.cfg)
    if not (dossier / f"{GENRE}.json").is_file():
        return None
    calcul = calculs.status(dossier, GENRE)
    if calcul is None:
        return None
    genre, cible = calcul.extra.get("genre", ""), calcul.extra.get("cible", "")
    rendu = lire_json(Path(calcul.extra.get("sortie", "")))
    erreur = None
    if calcul.state in (calculs.FAILED, calculs.LOST):
        dite = rendu.get("erreur")
        erreur = ErreurClaire(*dite) if dite else ErreurClaire(
            "Le calcul s'est interrompu.", INTACTS, calculs.tail(calcul.log)
        )  # fmt: skip
    modele = rendu.get("modele") or calcul.extra.get("modele")
    coupe = calcul.state in (calculs.FAILED, calculs.LOST, calculs.STOPPED)
    if not coupe or genre == PASSER:
        return Travail(genre, cible, calcul.state, calcul.seconds, modele, erreur)
    connus = modeles.lister(projet, cible)
    if genre == ENTRAINER:  # le modèle s'inscrit avant sa mesure : coupé entre les deux, il est là
        lance = datetime.fromisoformat(calcul.started).astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%S")
        laisse = next((m for m in connus if m.cree_le[:19] >= lance), None)
        if laisse is None:
            return Travail(genre, cible, calcul.state, calcul.seconds, modele, erreur)
        etat, erreur = calculs.DONE, None
    else:
        laisse, etat = next((m for m in connus if m.id == modele), None), calcul.state
    a_mesurer = laisse if laisse is not None and _mesure_a_refaire(projet, laisse) else None
    return Travail(genre, cible, etat, calcul.seconds, laisse and laisse.id, erreur, a_mesurer)


def _mesure_a_refaire(projet: Projet, modele: Modele) -> bool:
    """Seulement sur les écoutes qu'il a apprises : avec d'autres, les scores refaits ne seraient
    plus ceux de son entraînement, et le prochain modèle les apprendra."""
    if "croisee" in lire_json(modeles.fichier_mesures(projet, modele.id)):
        return False
    with projet.lire() as con:
        return con is not None and not _ecoutes_depuis(con, projet, modele)


def _lancer(projet: Projet, genre: str, cible: str, modele: Modele | None, titre: str) -> None:
    projet.interdire_ecriture()

    def parti() -> bool:
        """Un second clic : ce calcul vient d'être lancé, il n'y a rien à refaire ni à dire."""
        en_cours = travail(projet)
        return en_cours is not None and en_cours.en_cours and (en_cours.genre, en_cours.cible) == (
            genre, cible) and (modele is None or en_cours.modele == modele.id)  # fmt: skip

    if parti():
        return
    dossier = jobs_folder(projet.cfg)
    if calculs.busy(dossier, calculs.CALCUL):
        raise ErreurClaire("Une analyse est en cours.", "Attendez qu'elle finisse, puis réessayez.")
    sortie = projet.donnees_app / "entrainements" / f"{datetime.now():%Y%m%d_%H%M%S_%f}.json"
    argv = [sys.executable, "-X", "utf8", "-m", "kit.naturaliste.entrainement", genre,
            str(projet.dossier), cible, str(sortie)]  # fmt: skip
    if modele is not None:
        argv += ["--modele", modele.id]
    extra = {"genre": genre, "cible": cible, "sortie": str(sortie),
             "modele": modele.id if modele else None}  # fmt: skip
    try:
        calculs.start(dossier, argv, titre, kind=GENRE, extra=extra)
    except RuntimeError as error:
        limite = time.monotonic() + ATTENTE_S  # le premier clic n'a pas fini de l'annoncer
        while time.monotonic() < limite:
            if parti():
                return
            time.sleep(0.1)
        raise ErreurClaire(
            "Le calcul n'a pas pu démarrer.",
            "Un autre est peut-être en cours : attendez un instant, puis réessayez.",
            str(error),
        ) from error


def entrainer(projet: Projet, cible: str) -> None:
    """Lance l'entraînement d'un nouveau modèle de `cible`, qui n'est pas mis en service."""
    _lancer(projet, ENTRAINER, cible, None, "Entraînement d'un modèle")


def passer(projet: Projet, modele: Modele) -> None:
    """Lance `modele` sur tous les enregistrements déjà préparés pour lui, sans relire les sons."""
    _lancer(projet, PASSER, modele.cible, modele, f"Mise à jour de la carte avec {modele.nom}")


def mesurer(projet: Projet, modele: Modele) -> None:
    """Refait la mesure d'un modèle dont l'entraînement a été coupé juste avant elle."""
    _lancer(projet, MESURER, modele.cible, modele, f"Mesure de {modele.nom}")


def arreter(projet: Projet) -> None:
    calculs.stop(jobs_folder(projet.cfg), GENRE)


# --- Dans le processus du calcul ------------------------------------------------------------------


def _apprendre(projet: Projet, cible: str) -> str:
    """Entraîne, range les points forts et faibles, et rend l'identifiant du nouveau modèle."""
    from kit.inputs.qc import apply_annotation_flags
    from kit.service import train_and_register

    garde = lire_garde(projet)  # la liste des réservés a pu disparaître depuis l'affichage
    if garde.scores_masques:
        raise ErreurClaire(garde.raison or "", "", garde.detail)
    with projet.ecrire() as con:
        servi = _garder(con, projet, cible)
        connus = modeles.lister(projet, cible)
        repere = servi or max(connus, key=lambda m: m.cree_le, default=None)
        encodeur = _encodeur(con, repere)
        if encodeur is None:
            raise ErreurClaire(
                "Aucun son n'est encore préparé : il n'y a rien à apprendre.",
                "Choisissez d'abord un dossier dans l'onglet Analyser.",
            )
        methode = repere.methode if repere else modeles.LOGISTIQUE
        apply_annotation_flags(con)  # comme `service.retrain`
        lue = _derniere_ecoute(con)  # ce qui se répond pendant le calcul ne sera pas appris
        try:
            fait = train_and_register(con, encodeur, projet.cfg, methods=(methode,), target=cible)
        except ValueError as error:
            raise ErreurClaire(
                "Les écoutes ne suffisent pas encore pour entraîner un modèle.",
                "Confirmez des présences à d'autres points d'écoute, et écoutez aussi des "
                "enregistrements sans ce son.",
                str(error),
            ) from error
        print(fait.summary(), flush=True)
        nouveau = next(m for m in modeles.lister(projet, cible) if m.id == fait.model_id)
        try:
            mesurer_a_l_entrainement(con, projet, nouveau, lue)
        except Exception as error:  # le modèle est là : sa mesure ne doit pas le faire perdre
            print(f"modèle non mesuré par enregistrement : {error!r}", flush=True)
    return nouveau.id


def _fichier_apprises(projet: Projet, modele: Modele) -> Path:
    return modeles.fichier_mesures(projet, modele.id).with_suffix(".csv")


def _unites_apprises(projet: Projet, modele: Modele) -> pd.DataFrame | None:
    """Ce que `mesurer_a_l_entrainement` a rangé ; None pour un modèle entraîné sans
    l'application."""
    fichier = _fichier_apprises(projet, modele)
    if not fichier.is_file():
        return None
    return pd.read_csv(fichier, dtype={c: str for c in ("recording_id", "group", "site")})


def mesurer_a_l_entrainement(
    con: sqlite3.Connection, projet: Projet, modele: Modele, lue: int | None = None
) -> None:
    """Range la qualité du modèle tout juste entraîné, par enregistrement, et la table dont elle
    vient, qui servira à le comparer au suivant. `lue` : la dernière écoute qu'il a apprise."""
    ecoutes_ = {r for (r,) in con.execute("SELECT DISTINCT recording_id FROM spans")}
    _ranger_mesures(
        projet, modele, derniere_ecoute=_derniere_ecoute(con) if lue is None else lue,
        a_preparer=sorted(ecoutes_ - _prepares(projet, modele.encodeur)),
    )  # fmt: skip
    unites = _unites_croisees(con, projet, modele)
    if not unites["y"].any():
        return
    fichier = _fichier_apprises(projet, modele)
    colonnes = ["recording_id", "group", "site", "qualite", "y", "score", "signale",
                "par_modele", "duree_s"]  # fmt: skip
    table = unites[[c for c in colonnes if c in unites]]
    ecrire(fichier, table.to_csv(index=False).encode("utf-8"))
    q = qualite.mesurer(
        unites, _maintenant(), None, None, projet.cfg["benchmark"]["n_boot"],
        projet.cfg["head"]["seed"], CROISEE,
    )  # fmt: skip
    un_lieu = _parametres(con, modele)["decision"].get("unit") is not None
    _ranger_mesures(projet, modele, croisee=q.en_json() | {"un_seul_lieu": un_lieu})


def _unites_croisees(con: sqlite3.Connection, projet: Projet, modele: Modele) -> pd.DataFrame:
    """Une ligne par enregistrement appris, jugé par un modèle et un seuil qui n'avaient pas vu son
    point d'écoute (`_decrire`). Le kit ne range pas les scores dont il a tiré le seuil : ils sont
    refaits ici, mêmes écoutes, même tirage, donc les mêmes. Un seuil choisi par passage décide
    aussi par enregistrement, par la règle du projet (`aggregate`)."""
    from kit.evaluation.seuil import decision_units
    from kit.heads.head import oof_scores
    from kit.inputs.dataset import (
        embedded_training_set,
        folds_for,
        gap_radius_of,
        recording_durations,
        select_target,
        target_y,
    )
    from kit.inputs.frozen import frozen_recordings
    from kit.service import encoder_params, fold_ids, store_for

    cfg, tete = projet.cfg, projet.cfg["head"]
    fenetre = encoder_params(con, modele.encodeur)["window_s"]
    data, x = embedded_training_set(
        con, store_for(cfg, modele.encodeur), fenetre,
        exclude_recordings=frozen_recordings(cfg), gap_radius_s=gap_radius_of(cfg),
    )  # fmt: skip
    data, x = select_target(data, modele.cible, x)
    y, points = target_y(data, modele.cible), data["point"].to_numpy()
    hors = oof_scores(
        x, y, points, n_splits=tete["n_splits"], method=modele.methode, C_grid=tete["C_grid"],
        seed=tete["seed"], gated=data["gated"].to_numpy(), assignment=folds_for(con, cfg),
    )  # fmt: skip
    data = data.assign(
        y=y, score=hors.values, dur_s=fenetre,
        duration_s=data["recording_id"].map(recording_durations(con)),
    )  # fmt: skip
    unites = decision_units(
        data, y, hors.values, "recording", folds=fold_ids(len(y), hors.folds), groups=points,
        doubts=_doutes(con, modele.cible),
    )  # fmt: skip
    unites["par_modele"] = _trouves_par_un_modele(con, modele.cible, unites["recording_id"])
    decision = _parametres(con, modele)["decision"]
    par_tour = {int(f): float(s) for f, s in decision["crossfit_thresholds"].items()}
    seuils = unites.set_index("recording_id")["fold"].map(par_tour).dropna()
    unites = unites[unites["recording_id"].isin(seuils.index)].reset_index(drop=True)
    return _decrire(projet, data, unites, seuils, decision)


def _retrouver(projet: Projet, cible: str, identifiant: str | None) -> Modele:
    modele = next((m for m in modeles.lister(projet, cible) if m.id == identifiant), None)
    if modele is None:
        raise ErreurClaire("Ce modèle n'existe plus.")
    return modele


def _faire_passer(projet: Projet, cible: str, identifiant: str | None) -> str:
    from kit.service import score_and_decide

    modele = _retrouver(projet, cible, identifiant)
    with projet.ecrire() as con:
        fait = score_and_decide(
            con, modele.encodeur, projet.cfg, modele.version, target=cible, method=modele.methode
        )
    print(f"{len(fait.decisions)} enregistrements passés par {modele.id}", flush=True)
    return modele.id


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m kit.naturaliste.entrainement")
    parser.add_argument("genre", choices=(ENTRAINER, PASSER, MESURER))
    parser.add_argument("projet", type=Path)
    parser.add_argument("cible")
    parser.add_argument("sortie", type=Path)
    parser.add_argument("--modele")
    args = parser.parse_args(argv)
    from kit.pipeline import keep_awake

    projet = ouvrir(args.projet)
    try:
        projet.interdire_ecriture()
        # Le verrou des analyses, sans toucher à leur fichier d'état : une analyse lancée pendant ce
        # temps est refusée, dans cette application comme dans l'autre.
        verrou = jobs_folder(projet.cfg) / f"{calculs.CALCUL}.lock"
        with calculs._locked(verrou, wait_s=5) as libre, keep_awake():
            if not libre:
                raise ErreurClaire("Une analyse est en cours.", "Attendez qu'elle finisse, puis "
                                   "réessayez.")  # fmt: skip
            if args.genre == ENTRAINER:
                modele = _apprendre(projet, args.cible)
            elif args.genre == MESURER:
                modele = args.modele
                with projet.ecrire() as con:
                    mesurer_a_l_entrainement(con, projet, _retrouver(projet, args.cible, modele))
            else:
                modele = _faire_passer(projet, args.cible, args.modele)
    except ErreurClaire as e:
        print(f"Erreur : {e}\n{e.detail}", flush=True)
        ecrire_json(args.sortie, {"erreur": [e.quoi, e.que_faire, e.detail]})
        return 1
    ecrire_json(args.sortie, {"modele": modele})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
