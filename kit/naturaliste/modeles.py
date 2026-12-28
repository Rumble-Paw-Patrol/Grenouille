"""Les modèles d'un projet : liste, noms affichés, modèle en service.

Un modèle est une tête du kit (`models`, `kind = 'head'`), pour une cible. Son identifiant
(`Modele.id`) ne change jamais ; son nom affiché est à nous (`modeles.json`).

**En service**, par cible, dans l'ordre : le choix fait dans l'application (`modeles.json`) ; la
dernière adoption inscrite dans la base, tous encodeurs confondus ; le modèle des décisions les
plus récentes ; sinon aucun. Le kit range une adoption par encodeur, il ne dit donc pas à lui seul
quel modèle sert.

Le seuil est celui rangé avec le modèle, jamais celui des réglages du projet, qui ont pu changer
depuis et serviront au prochain entraînement.
"""

from __future__ import annotations

import hashlib
import json
import math
import sqlite3
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

from kit.inputs.labels import TARGET_CODES
from kit.naturaliste.fichiers import lire_json, modifier_json, verrou
from kit.naturaliste.projet import Projet

# {"en_service": {cible: id}, "noms": {id: nom}, "refuses": {cible: [id]}}
FICHIER, MESURES = "modeles.json", "mesures"
LOGISTIQUE = "logistic"  # la méthode que le kit n'écrit pas dans ses identifiants


@dataclass(frozen=True)
class Modele:
    id: str  # identifiant du kit (`service.head_id`)
    nom: str  # nom affiché, modifiable
    cible: str
    encodeur: str  # identifiant du stock
    methode: str
    version: str
    cree_le: str  # ISO, UTC
    en_service: bool
    seuil: float | None  # None : inatteignable, le modèle ne signale jamais rien
    seuil_id: str
    seuil_etat: str  # ok, provisional, unreachable
    pente: float | None  # pente de la note sur 10 ; None : pas de note
    unite: str | None  # recording, extract ; None : seuil par fenêtre
    extrait_s: float | None
    # Part des unités sans la cible signalées à tort, borne haute : celle que l'onglet Modèles
    # montre (`qualite.borne_alertes`), et la seule que les états et les courbes utilisent.
    fausses_alertes: float | None
    unite_alertes: str | None  # recording ou extract
    # Durée ordinaire des enregistrements où ces fausses alertes ont été comptées ; None : inconnue.
    mesure_s: float | None = None


def _fini(valeur: Any) -> float | None:
    try:
        nombre = float(valeur)
    except (TypeError, ValueError):
        return None
    return nombre if math.isfinite(nombre) else None


def _fausses_alertes(decision: dict[str, Any]) -> float | None:
    """Borne haute de la part d'unités sans la cible signalées à tort, mesurée sur des points
    d'écoute que le seuil n'a pas vus. Quand le tirage avec remise n'a vu aucune fausse alerte, il
    rend 0, ce qui ne prouve rien : la borne est alors celle de la règle de trois, 3 / n."""
    haut = _fini(decision.get("crossfit_false_positives_hi"))
    if haut is None or decision.get("decision_unit") not in ("recording", "extract"):
        return None
    sans = _fini(decision.get("n_neg_units_decided"))
    return min(1.0, max(haut / 100, 3 / sans if sans else 0.0))


def fichier_mesures(projet: Projet, identifiant: str) -> Path:
    """Ce que l'application a mesuré d'un modèle (`entrainement`) : `croisee`, `reservees`, et la
    `derniere_ecoute` qu'il a lue."""
    nom = hashlib.sha256(identifiant.encode()).hexdigest()[:12]
    return projet.donnees_app / MESURES / f"{nom}.json"


def _modele(ligne: sqlite3.Row, nom: str, cible: str, projet: Projet) -> Modele:
    p = json.loads(ligne["params_json"] or "{}")
    decision = p.get("decision") or {}
    pente = _fini((p.get("platt") or [None])[0])
    modele = Modele(
        id=ligne["model_id"],
        nom=nom,
        cible=cible,
        encodeur=ligne["name"],
        methode=p.get("method") or LOGISTIQUE,
        version=ligne["version"],
        cree_le=p.get("trained_at") or ligne["created_at"],
        en_service=False,
        seuil=_fini(p.get("threshold")),
        seuil_id=str(p.get("threshold_id") or ""),
        seuil_etat=str(decision.get("status") or p.get("threshold_status") or "ok"),
        pente=pente if pente and pente > 0 else None,
        unite=decision.get("decision_unit"),
        extrait_s=_fini(decision.get("extract_s")),
        fausses_alertes=_fausses_alertes(decision),
        unite_alertes=decision.get("decision_unit"),
    )
    from kit.naturaliste import qualite  # qui part d'un `Modele`

    rangees = lire_json(fichier_mesures(projet, modele.id))
    borne = qualite.borne_alertes(*qualite.mesures(modele, p, rangees))
    if borne is None:  # à défaut, ce que le kit a compté
        return modele
    return replace(modele, fausses_alertes=borne[0], unite_alertes=borne[1], mesure_s=borne[2])


def _nommer(ids: list[str], donnes: dict[str, str]) -> list[str]:
    """Le nom donné à chaque modèle, sinon « Modèle » et son rang, ou le premier nombre suivant
    qu'aucun autre ne porte."""
    pris = {donnes[i].casefold() for i in ids if donnes.get(i)}
    noms = []
    for rang, i in enumerate(ids, 1):
        nom = donnes.get(i)
        while not nom or (i not in donnes and nom.casefold() in pris):
            nom, rang = f"Modèle {rang}", rang + 1
        pris.add(nom.casefold())
        noms.append(nom)
    return noms


def lister(projet: Projet, cible: str) -> list[Modele]:
    """Les modèles de `cible`, le plus ancien d'abord ; au plus un `en_service`."""
    with projet.lire() as con:
        if con is None:
            return []
        lignes = con.execute(
            "SELECT model_id, name, version, params_json, created_at FROM models "
            "WHERE kind = 'head' ORDER BY created_at, rowid"
        ).fetchall()
        seule = TARGET_CODES[0] if len(TARGET_CODES) == 1 else None
        choix = lire_json(projet.donnees_app / FICHIER)
        siennes = [
            ligne for ligne in lignes
            if (json.loads(ligne["params_json"] or "{}").get("target") or seule) == cible
        ]  # fmt: skip
        noms = _nommer([ligne["model_id"] for ligne in siennes], choix.get("noms") or {})
        modeles = [_modele(ligne, nom, cible, projet)
                   for ligne, nom in zip(siennes, noms, strict=True)]  # fmt: skip
        servi = _en_service(con, modeles, (choix.get("en_service") or {}).get(cible), cible)
    return [replace(m, en_service=m.id == servi) for m in modeles]


def _en_service(
    con: sqlite3.Connection, modeles: list[Modele], choisi: str | None, cible: str
) -> str | None:
    if any(m.id == choisi for m in modeles):
        return choisi
    par_version = {(m.encodeur, m.version, m.methode): m.id for m in modeles}
    for ligne in con.execute(
        "SELECT name, version, params_json FROM models WHERE kind = 'adoption' ORDER BY rowid DESC"
    ):
        p = json.loads(ligne["params_json"] or "{}")
        cle = (ligne["name"], ligne["version"], p.get("method") or LOGISTIQUE)
        if p.get("target") in (None, cible) and cle in par_version:
            return par_version[cle]
    from kit.naturaliste.donnees import derniere_decision

    par_seuil = {m.seuil_id: m.id for m in modeles}
    return par_seuil.get(derniere_decision(con, list(par_seuil)))


def en_service(projet: Projet, cible: str) -> Modele | None:
    return next((m for m in lister(projet, cible) if m.en_service), None)


def fichier(projet: Projet) -> Path:
    return projet.donnees_app / FICHIER


def _changer(projet: Projet, cle: str, sous_cle: str, valeur: Any) -> None:
    projet.interdire_ecriture()
    modifier_json(fichier(projet), lambda choix: {
        **choix, cle: {**(choix.get(cle) or {}), sous_cle: valeur}})  # fmt: skip


def renommer(projet: Projet, modele: Modele, nom: str) -> None:
    """Change le nom affiché ; l'identifiant du kit, dont tout dépend, ne bouge pas."""
    if nom.strip():
        _changer(projet, "noms", modele.id, nom.strip())


def refuser(projet: Projet, modele: Modele) -> None:
    """« Garder l'autre » : ce modèle reste dans la liste, mais ne se propose plus de lui-même."""
    with verrou(fichier(projet)):
        deja = _refuses(projet, modele.cible)
        if modele.id not in deja:
            _changer(projet, "refuses", modele.cible, [*deja, modele.id])


def refuse(projet: Projet, modele: Modele) -> bool:
    return modele.id in _refuses(projet, modele.cible)


def _refuses(projet: Projet, cible: str) -> list[str]:
    return list((lire_json(fichier(projet)).get("refuses") or {}).get(cible) or [])


def retenir_en_service(projet: Projet, modele: Modele) -> None:
    """Écrit le choix de l'application. `entrainement.mettre_en_service`, qui l'appelle, l'inscrit
    aussi dans l'historique de la base."""
    _changer(projet, "en_service", modele.cible, modele.id)
