"""Un dossier de sons quelconque : ce qu'il contient, ce qui est nouveau, et son rattachement.

**Le bilan** (`lancer_bilan`, `lecture`, `bilan`) se fait dans un processus à part, sans rien écrire
dans la base du projet. L'inventaire est celui du kit, dans une base à part (`sas.sqlite`) ; chaque
fichier est ensuite comparé à ceux du projet qui portent le même nom.

**Le même nom ne suffit pas** : beaucoup d'enregistreurs nomment leurs fichiers par la date seule,
et deux cartes mémoire se retrouvent avec les mêmes noms, les mêmes durées et les mêmes heures. Un
fichier n'est « déjà connu » que si son contenu l'est : l'application garde pour cela une empreinte
courte de chaque fichier qu'elle ajoute (`empreinte`). Elle reconnaît aussi une copie sous un autre
nom (`_Connus.copie_de`). Dans le doute il est nouveau : une analyse en trop coûte du temps, un son
sauté sans le dire coûte une présence.

**Le rattachement** (`rattacher`), au lancement : un lien vers le dossier choisi, sous un nom
unique, dans `<application>/sons/`. Aucun son n'est copié ni déplacé. Rattacher ne détourne jamais
un lien existant. Un lien dont le dossier a été renommé est refait quand on choisit à nouveau ce
dossier, si tout ce qu'il servait s'y trouve ; sinon seul l'emplacement de chaque son retrouvé est
retenu (`emplacements`), et l'ancien dossier reste servi. Un lien qui mènerait aux sons d'une autre
carte est retiré. Si quelques fichiers seulement ont été remplacés, le lien reste, les
enregistrements remplacés n'ont plus de son (`remplaces`) et les nouveaux fichiers entrent par un
second lien.

**Le lieu** se lit dans les dossiers (`_lieu_et_enregistreur`) : celui qui contient le dossier de
l'enregistreur, quelle que soit la profondeur.

Limites : pas de lien vers un partage réseau (refusé, avec ce qu'il faut faire), ni sur un disque
sans liens (exFAT). Une carte retirée garde ses scores, pas ses sons.
"""

from __future__ import annotations

import contextlib
import copy
import functools
import hashlib
import json
import os
import re
import shutil
import sqlite3
import sys
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path, PurePosixPath
from typing import Any

import pandas as pd

from kit.application import calculs
from kit.application.donnees import jobs_folder
from kit.core.config import config_path
from kit.naturaliste import donnees, machine, modeles, positions, preferences
from kit.naturaliste.erreurs import ErreurClaire
from kit.naturaliste.fichiers import ecrire_json, lire_json, verrou
from kit.naturaliste.modeles import Modele
from kit.naturaliste.points import date_possible
from kit.naturaliste.projet import Garde, Projet, fichier_partition, lire_garde, ouvrir

GENRE = "bilan"  # le verrou du gardien : un bilan n'attend pas une analyse
ANALYSES, SONS, EMPREINTES = "analyses", "sons", "empreintes"
BILAN, DEMANDE, LECTURE, SAS = "bilan.json", "demande.json", "lecture.json", "sas.sqlite"
ILLISIBLES = donnees.ILLISIBLES
DEBITS, REMPLACES = "debits.json", "remplaces.json"
DUREE_MIN_S = 1.0  # dessous, une coupure d'enregistreur : rien à y entendre, ni à y chercher
TROP_COURT = "moins d'une seconde de son"
EMPLACEMENTS = "emplacements.json"
DU_PROJET = "Enregistrements du projet"
# Noms de dossier que les enregistreurs créent d'eux-mêmes : ils ne disent rien du lieu.
# « 100MEDIA », « 101MSDCF », ou une date (« 2030-02 », « 20300214 »).
SANS_NOM = re.compile(
    r"(data|dcim|\d{3}[a-z_]{5}|(19|20)\d\d[-_. ]?[01]\d([-_. ]?[0-3]\d)?)?", re.I
)
SANS_ENCODEUR = (
    "Ce projet n'a pas de modèle, et ce qui sert à en créer un n'est pas sur cet ordinateur.",
    "Demandez à la personne qui gère le projet de l'installer.",
)
CHEMIN_TROP_LONG = "chemin trop long pour Windows"
# Un dossier que l'ordinateur n'ouvre pas : tout ce qu'il contient manque, sans qu'on sache combien.
DOSSIER_TROP_LONG = "dossier au chemin trop long pour Windows"
DOSSIER_MAL_NOMME = "le nom de ce dossier finit par un point ou une espace"
DOSSIER_FERME = "dossier que l'ordinateur n'ouvre pas"
DOSSIERS_FERMES = (DOSSIER_TROP_LONG, DOSSIER_MAL_NOMME, DOSSIER_FERME)
MORCEAU = 65536  # octets lus au début, au milieu et à la fin pour l'empreinte
OCTETS_PAR_SECONDE = 2000  # de son, quand l'encodeur est inconnu : une valeur prudente
OCTETS_PAR_FENETRE = 230  # base : fenêtre, score et index, mesuré sur 4 millions de fenêtres


@dataclass(frozen=True)
class Lecture:
    """Le bilan en cours : fichiers trouvés, puis lus ; `erreur` s'il s'est arrêté."""

    en_cours: bool
    nom: str  # du dossier de sons
    trouves: int
    lus: int
    erreur: ErreurClaire | None = None


@dataclass(frozen=True)
class Bilan:
    dossier: Path
    analyse: Path  # dossier de travail de cette analyse
    trouves: int
    nouveaux: int
    deja_analyses: int
    connus_a_analyser: int  # connus du projet, pas encore passés par les modèles en service
    ecartes: int  # connus, écartés par le contrôle des sons : jamais analysés
    doubles: int  # le même son deux fois dans le dossier
    illisibles: list[tuple[str, str]]  # fichiers, et dossiers (`DOSSIERS_FERMES`), avec la raison
    conflits: list[str]  # autre son au même nom, dans un projet où le nom fait l'identité
    autres_formats: dict[str, int]  # extension : nombre, sons que l'inventaire ne lit pas
    sans_date: int
    points: pd.DataFrame  # nouveaux seulement : site (tel que lu), lieu (proposé), enregistreur…
    secondes_de_son: float
    duree_estimee_s: float | None  # None : aucune vitesse connue
    duree_mesuree_ici: bool  # faux : vitesse tirée des analyses passées du projet
    octets_necessaires: int
    avertissements: list[str]  # amovible, batterie, place

    du_projet: bool = False  # les enregistrements du projet que ce modèle n'a pas vus
    point: str | None = None  # nom du point d'écoute, quand on n'analyse que lui
    moteurs: tuple[str, ...] = ()  # `moteurs` au moment de la lecture
    dates_fausses: int = 0  # d'avant 2000 ou d'après aujourd'hui, en plus de `sans_date`
    # Cible : enregistrements qui ne peuvent pas la contenir, trop aiguë pour l'enregistreur.
    trop_aigus: dict[str, int] = field(default_factory=dict)

    @property
    def a_analyser(self) -> int:
        return self.nouveaux + self.connus_a_analyser

    @property
    def nom(self) -> str:
        if self.du_projet:
            return self.point or DU_PROJET
        return self.dossier.name or str(self.dossier)


# --- Dossiers et liens ----------------------------------------------------------------------------


def dossier_sons(projet: Projet) -> Path:
    """Le dossier des liens : la racine audio des enregistrements ajoutés par l'application."""
    return projet.donnees_app / SONS


def _liens(projet: Projet) -> dict[str, Path]:
    """{nom du lien : dossier visé}, dossiers disparus compris."""
    racine = dossier_sons(projet)
    if not racine.is_dir():
        return {}
    return {nom: Path(os.path.realpath(racine / nom)) for nom in os.listdir(racine)}


def dossiers_d_origine(projet: Projet) -> dict[str, str]:
    """{chemin en base : le vrai dossier du son}, pour les sons ajoutés par l'application."""
    liens, ailleurs = _liens(projet), emplacements(projet)
    if not liens and not ailleurs:
        return {}
    with projet.lire() as con:
        chemins = [c for (c,) in con.execute("SELECT path FROM recordings")]
    sortie = {}
    for chemin in chemins:
        jeu, _, reste = chemin.partition("/")
        if fichier := ailleurs.get(chemin):
            sortie[chemin] = str(Path(fichier).parent)
        elif jeu in liens:
            sortie[chemin] = str((liens[jeu] / reste).parent)
    return sortie


def _retirer_lien(lien: Path) -> None:
    """Retire le lien, jamais ce qu'il vise : `rmdir` et `unlink` échouent sur un vrai dossier
    plein."""
    if os.path.lexists(lien):
        os.rmdir(lien) if sys.platform == "win32" else os.unlink(lien)


def relier(projet: Projet, nom: str, dossier: Path, racine: Path | None = None) -> None:
    """(Re)fait le lien `nom` vers `dossier`, sous `racine` (par défaut `dossier_sons`). Sous
    Windows, une jonction : un lien symbolique y demande des droits d'administrateur."""
    projet.interdire_ecriture()
    lien = (racine or dossier_sons(projet)) / nom
    lien.parent.mkdir(parents=True, exist_ok=True)
    # L'ancien lien ne part qu'une fois le nouveau prêt : un refus le laisse servir.
    neuf = lien.with_name(f"{nom}.neuf")
    try:
        _retirer_lien(neuf)
        if sys.platform == "win32":
            import _winapi

            _winapi.CreateJunction(str(dossier), str(neuf))
        else:
            os.symlink(dossier, neuf, target_is_directory=True)
        _retirer_lien(lien)
        os.rename(neuf, lien)
    except OSError as error:
        with contextlib.suppress(OSError):
            _retirer_lien(neuf)
        raise ErreurClaire(
            "Ce dossier n'a pas pu être relié au projet.",
            "Le disque du projet ne le permet sans doute pas. Placez le projet sur le disque de "
            "l'ordinateur, ou demandez à la personne qui le gère.",
            f"{lien} -> {dossier}\n{error}",
        ) from error


def _meme_dossier(a: Path, b: Path) -> bool:
    return os.path.normcase(os.path.realpath(a)) == os.path.normcase(os.path.realpath(b))


def remplaces(projet: Projet) -> set[str]:
    """Chemins en base dont le fichier est aujourd'hui un autre son, constaté à la lecture du
    dossier : le jouer ou l'analyser sous l'ancien enregistrement serait une erreur."""
    return set(lire_json(projet.donnees_app / REMPLACES).get("chemins") or ())


@functools.lru_cache(maxsize=4)
def _emplacements_lus(fichier: Path, le: int) -> dict[str, str]:
    return lire_json(fichier).get("fichiers") or {}


def emplacements(projet: Projet) -> dict[str, str]:
    """{chemin en base : fichier} des sons retrouvés dans un autre dossier que celui de leur lien,
    quand ce lien sert encore pour d'autres."""
    fichier = projet.donnees_app / EMPLACEMENTS
    try:
        return _emplacements_lus(fichier, fichier.stat().st_mtime_ns)
    except OSError:
        return {}


def fichier_son(projet: Projet, chemin: str) -> Path | None:
    """Le fichier d'un enregistrement d'après son chemin en base, sous la racine audio du projet,
    dans un dossier relié ou là où il a été retrouvé ; None s'il n'est pas accessible, ou si un
    autre son a pris sa place."""
    from kit.core.locate import stored_file

    if chemin in remplaces(projet):
        return None
    renommes = (projet.cfg.get("audio") or {}).get("renamed")
    for racine in (config_path(projet.cfg, "raw"), dossier_sons(projet)):
        fichier = stored_file(racine, chemin, renommes)
        if fichier.is_file():
            return fichier
    ailleurs = emplacements(projet).get(chemin)
    return Path(ailleurs) if ailleurs and Path(ailleurs).is_file() else None


def accessibles(projet: Projet, chemins: Iterable[str], assez: int | None = None) -> set[str]:
    """Ceux de ces chemins en base dont `fichier_son` rendrait le fichier ; `assez` : s'arrêter dès
    qu'on en a autant. Les dossiers sont listés une fois : un disque débranché se voit aussitôt."""
    from kit.core.locate import variants

    renommes = (projet.cfg.get("audio") or {}).get("renamed")
    bases = (config_path(projet.cfg, "raw"), dossier_sons(projet))
    perdus, ailleurs = remplaces(projet), emplacements(projet)
    presents: dict[str, set[str]] = {}
    trouves: set[str] = set()
    for chemin in chemins:
        if assez is not None and len(trouves) >= assez:
            break
        parent, _, nom = chemin.rpartition("/")
        if parent not in presents:
            presents[parent] = set()
            for base in bases:
                for autre in variants(chemin, renommes):
                    with contextlib.suppress(OSError):
                        presents[parent].update(os.listdir((base / autre).parent))
        ici = nom in presents[parent] or chemin in ailleurs and Path(ailleurs[chemin]).is_file()
        if ici and chemin not in perdus:
            trouves.add(chemin)
    return trouves


def racines(projet: Projet, chemins: Iterable[str], travail: Path) -> list[tuple[Path, set[str]]]:
    """De quelles racines audio l'encodage doit lire `chemins` (en base) : celle du projet, celle
    des liens, et une par dossier où des sons ont été retrouvés, reliée dans `travail`. Un son
    introuvable reste avec les liens : l'encodage le dira illisible."""
    brut, liens = config_path(projet.cfg, "raw"), dossier_sons(projet)
    lots: dict[Path, set[str]] = {brut: set(), liens: set()}
    for chemin in chemins:
        if (brut / chemin).is_file():
            lots[brut].add(chemin)
            continue
        ailleurs = None if (liens / chemin).is_file() else fichier_son(projet, chemin)
        nom, _, reste = chemin.partition("/")
        if ailleurs is None or not ailleurs.as_posix().endswith("/" + reste):
            lots[liens].add(chemin)
            continue
        base = Path(ailleurs.as_posix()[: -len(reste)])
        cle = hashlib.sha256(f"{nom}|{base}".encode()).hexdigest()[:8]
        racine = travail / SONS / cle
        if racine not in lots:
            relier(projet, nom, base, racine)
            lots[racine] = set()
        lots[racine].add(chemin)
    return [(racine, lot) for racine, lot in lots.items() if lot]


# --- Empreintes -----------------------------------------------------------------------------------


def empreinte(fichier: Path) -> str:
    """Taille et trois morceaux du fichier : assez pour distinguer deux enregistrements, sans les
    lire en entier (des heures sur une carte pleine)."""
    taille = fichier.stat().st_size
    h = hashlib.sha256(str(taille).encode())
    with fichier.open("rb") as f:
        for debut in (0, taille // 2, max(0, taille - MORCEAU)):
            f.seek(debut)
            h.update(f.read(MORCEAU))
    return h.hexdigest()[:32]


def _empreintes(projet: Projet) -> dict[str, str]:
    dossier = projet.donnees_app / EMPREINTES
    toutes: dict[str, str] = {}
    for f in sorted(dossier.glob("*.json")) if dossier.is_dir() else ():
        toutes |= lire_json(f)
    return toutes


# --- Lancer et suivre le bilan --------------------------------------------------------------------


def _bilans(projet: Projet) -> list[Path]:
    """Dossiers de travail jamais lancés, le plus récent d'abord."""
    racine = projet.donnees_app / ANALYSES
    if not racine.is_dir():
        return []
    return sorted((d for d in racine.iterdir()
                   if (d / LECTURE).is_file() and not (d / DEMANDE).exists()),
                  key=lambda d: d.name, reverse=True)  # fmt: skip


def lancer_bilan(
    projet: Projet, dossier: Path | None, point: tuple[str, list[str]] | None = None
) -> Path:
    """Commence la lecture de `dossier` et rend le dossier de travail de cette analyse. Un bilan
    précédent, jamais lancé, est abandonné. `None` : les enregistrements du projet que les modèles
    en service n'ont pas encore vus (`en_retard`), ou seulement ceux d'un `point` : son nom et ses
    enregistrements."""
    projet.interdire_ecriture()
    if dossier is None:
        suite = {"du_projet": True}
        if point is not None:
            suite |= {"point": point[0], "voulus": point[1]}
        return _commencer(projet, config_path(projet.cfg, "raw"), suite)
    dossier = Path(os.path.abspath(dossier))
    _refuser(projet, dossier)
    return _commencer(projet, dossier)


def _refuser(projet: Projet, dossier: Path) -> None:
    from kit.core.locate import on_network

    if on_network(dossier):
        raise ErreurClaire(
            "Ce dossier est sur le réseau.",
            "Copiez-le d'abord sur cet ordinateur ou sur un disque branché, puis choisissez la "
            "copie.",
        )
    if not dossier.is_dir():
        raise ErreurClaire(
            "Ce dossier est introuvable.", "Vérifiez que le disque est branché.", str(dossier)
        )
    vrai = Path(os.path.realpath(dossier))
    if vrai.is_relative_to(os.path.realpath(projet.donnees_app)):
        raise ErreurClaire(
            "Ce dossier appartient à l'application.", "Choisissez le dossier de vos sons."
        )
    # La lecture y suivrait les liens du projet vers les sons, en rond.
    connus = {p.dossier: p.nom for p in preferences.projets()} | {
        projet.donnees_app: projet.nom, projet.dossier: projet.nom}  # fmt: skip
    for autre, nom in connus.items():
        if Path(os.path.realpath(autre)).is_relative_to(vrai):
            raise ErreurClaire(
                f"Ce dossier contient le projet « {nom} ».",
                "Choisissez seulement le dossier de vos sons.", str(autre),
            )  # fmt: skip


def relire(projet: Projet, bilan: Bilan) -> Path:
    """Refait une lecture faite pour un autre modèle : ce qu'elle dit déjà analysé ne l'est plus."""
    if not bilan.du_projet:
        return lancer_bilan(projet, bilan.dossier)
    voulus = lire_json(bilan.analyse / LECTURE).get("voulus")
    return lancer_bilan(projet, None, None if voulus is None else (bilan.nom, voulus))


def _commencer(projet: Projet, dossier: Path, suite: dict[str, Any] | None = None) -> Path:
    abandonner_bilan(projet)
    nom = "projet" if suite else dossier.name or "disque"
    nom = re.sub(r"[^\w-]+", "_", nom).strip("_")[:40]
    travail = projet.donnees_app / ANALYSES / f"{datetime.now():%Y%m%d_%H%M%S}_{nom}"
    travail.mkdir(parents=True)
    ecrire_json(travail / LECTURE, {"dossier": str(dossier), "trouves": 0, **(suite or {})})
    try:
        calculs.start(
            jobs_folder(projet.cfg),
            [sys.executable, "-X", "utf8", "-m", "kit.naturaliste.dossiers", str(projet.dossier),
             str(travail)],
            f"Lecture de {dossier.name or dossier}", kind=GENRE, extra={"analyse": str(travail)},
        )  # fmt: skip
    except RuntimeError as error:
        shutil.rmtree(travail, ignore_errors=True)
        raise ErreurClaire(
            "La lecture du dossier n'a pas pu commencer.", "Réessayez dans un instant.", str(error)
        ) from error
    return travail


def abandonner_bilan(projet: Projet) -> None:
    """Arrête la lecture en cours et efface les bilans jamais lancés (des fichiers de travail de
    l'application : aucun son, rien de la base)."""
    import time

    projet.interdire_ecriture()
    calculs_ = jobs_folder(projet.cfg)
    if calculs.busy(calculs_, GENRE):
        calculs.stop(calculs_, GENRE)
        limite = time.monotonic() + 10
        while calculs.busy(calculs_, GENRE) and time.monotonic() < limite:
            time.sleep(0.1)
    for travail in _bilans(projet):
        shutil.rmtree(travail, ignore_errors=True)


def lecture(projet: Projet) -> Lecture | None:
    """Le bilan en cours ou arrêté sur une erreur ; None s'il n'y en a pas, ou s'il est prêt."""
    travail = next(iter(_bilans(projet)), None)
    if travail is None or (travail / BILAN).is_file():
        return None
    etat = lire_json(travail / LECTURE)
    calcul = calculs.status(jobs_folder(projet.cfg), GENRE)
    en_cours = calcul is not None and calcul.running
    if not en_cours and (travail / BILAN).is_file():  # fini entre les deux lectures
        return None
    lus, erreur = 0, None
    if en_cours and etat.get("trouves"):
        lignes = re.findall(r"^\s+(\d+) fichiers parcourus", calculs.tail(calcul.log), re.M)
        lus = int(lignes[-1]) if lignes else 0
    elif not en_cours:
        e = etat.get("erreur") or {}
        erreur = ErreurClaire(
            e.get("quoi") or "La lecture du dossier s'est arrêtée avant la fin.",
            e.get("que_faire") or "Choisissez à nouveau le dossier.",
            e.get("detail") or (calculs.tail(calcul.log) if calcul else ""),
        )
    dossier = Path(etat.get("dossier", ""))
    nom = etat.get("point") or DU_PROJET if etat.get("du_projet") else dossier.name or str(dossier)
    return Lecture(en_cours, nom, int(etat.get("trouves") or 0), lus, erreur)


def bilan(projet: Projet) -> Bilan | None:
    """Le bilan prêt, pas encore lancé ; None s'il n'y en a pas."""
    travail = next(iter(_bilans(projet)), None)
    b = lire_json(travail / BILAN) if travail else {}
    if not b:
        return None
    points = pd.DataFrame(b["points"], columns=_POINTS)
    for c in ("debut", "fin"):
        points[c] = pd.to_datetime(points[c])
    return Bilan(
        Path(b["dossier"]), travail, b["trouves"], len(b["nouveaux"]), b["deja_analyses"],
        len(b["connus"]), b["ecartes"], b["doubles"], [tuple(x) for x in b["illisibles"]],
        b["conflits"], b["autres_formats"], b["sans_date"], points, b["secondes_de_son"],
        b["duree_estimee_s"], b["duree_mesuree_ici"], b["octets_necessaires"],
        b["avertissements"], bool(b.get("du_projet")), b.get("point"),
        tuple(b.get("moteurs") or ()), int(b.get("dates_fausses") or 0),
        b.get("trop_aigus") or {},
    )  # fmt: skip


# --- Le bilan lui-même (processus à part) ---------------------------------------------------------

_POINTS = ["site", "lieu", "enregistreur", "debut", "fin", "n"]


def modeles_en_service(projet: Projet) -> list[Modele]:
    """Un modèle par cible du projet, quand elle en a un : une analyse les passe tous."""
    trouves = (modeles.en_service(projet, c.code) for c in projet.cibles)
    return [m for m in trouves if m is not None]


def encodeur_du_projet(projet: Projet) -> str | None:
    """Sans modèle, ce qui prépare les sons pour en apprendre un : parmi les encodeurs des réglages
    (`pipeline.encoders`) installés ici, celui qui en a déjà préparé le plus, sinon le premier. En
    installer un autre ne fait donc rien refaire. None s'il n'y en a pas ; rien n'est
    téléchargé."""
    from kit.pipeline import pipeline_settings, stock_of

    try:
        noms = pipeline_settings(projet.cfg)["encoders"]
    except ValueError:  # réglages à reprendre : même remède que rien d'installé
        return None
    ici = [n for n in noms if machine.encodeur_installe(projet.cfg, n)]
    if len(ici) < 2:
        return next(iter(ici), None)
    with projet.lire() as con:
        if con is None:
            return ici[0]
        faits_ = dict(con.execute("SELECT encoder_id, COUNT(*) FROM stock_channels GROUP BY 1"))
        return max(ici, key=lambda n: faits_.get(stock_of(con, projet.cfg, n), 0))


def stock_du_projet(projet: Projet) -> str | None:
    """Le stock de `encodeur_du_projet` ; None tant que rien n'y est."""
    from kit.pipeline import stock_of

    nom = encodeur_du_projet(projet)
    if nom is None:
        return None
    with projet.lire() as con:
        return stock_of(con, projet.cfg, nom)


def moteurs(projet: Projet) -> list[str]:
    """Ce qui passera sur les sons : les modèles en service, sinon l'encodeur du projet. Une lecture
    faite pour d'autres est à refaire : « déjà analysé » n'y voudrait plus rien dire."""
    servis = modeles_en_service(projet)
    if servis:
        return [m.id for m in servis]
    nom = encodeur_du_projet(projet)
    return [] if nom is None else [nom]


def faits(projet: Projet) -> set[str]:
    """Enregistrements déjà passés par tous les modèles en service ; sans modèle, déjà préparés."""
    from kit.pipeline import stock_recordings

    servis = modeles_en_service(projet)
    if servis:
        return set.intersection(*(donnees.analyses(projet, m) for m in servis))
    return stock_recordings(projet.cfg, stock_du_projet(projet))


def _sans_nom(nom: Any) -> bool:
    return SANS_NOM.fullmatch(str(nom or "").strip()) is not None


def _lieu_et_enregistreur(
    morceaux: list[str], racine: str, enregistreurs: set[str]
) -> tuple[str, str]:
    """(chemin du dossier qui nomme le lieu, nom du dossier de l'enregistreur) d'un sous-dossier de
    sons, `morceaux` sous le dossier choisi (`racine`). Le dossier de l'enregistreur est celui qui
    porte un nom connu (`enregistreurs`, en clés), sinon le dernier quand il y en a deux ; le lieu
    est juste au-dessus. Vides quand rien ne le dit."""
    utiles = [i for i, m in enumerate(morceaux) if not _sans_nom(m)]
    nommes = [i for i in utiles if positions.cle(morceaux[i]) in enregistreurs]
    if nommes or len(utiles) > 1:
        ici = nommes[-1] if nommes else utiles[-1]
        dessus = [i for i in utiles if i < ici]
        if dessus:
            return "/".join(morceaux[: dessus[-1] + 1]), morceaux[ici]
        return "" if _sans_nom(racine) else racine, morceaux[ici]
    return "/".join(morceaux[: utiles[-1] + 1]) if utiles else "", ""


def _jeux_retenus(projet: Projet, dossier: Path) -> set[str]:
    """Noms de lien promis aux analyses déjà lancées sur un **autre** dossier : arrêtées avant leur
    rattachement, elles n'ont encore ni lien ni enregistrement."""
    racine = projet.donnees_app / ANALYSES
    demandes = racine.glob(f"*/{DEMANDE}") if racine.is_dir() else ()
    bilans = [lire_json(d.with_name(BILAN)) for d in demandes]
    return {b["jeu"] for b in bilans if b.get("jeu") and not _meme_dossier(b["dossier"], dossier)}


def _nom_de_jeu(projet: Projet, dossier: Path, pris: set[str]) -> str:
    """Un nom que ni la base, ni les liens, ni la racine audio du projet, ni une analyse lancée ne
    portent déjà."""
    from kit.inputs.ingest import folder_name_problem, nfc

    base = nfc(dossier.name).strip()[:60].rstrip(". ") or "Carte mémoire"
    if folder_name_problem(base):
        base = "Dossier"
    brut = config_path(projet.cfg, "raw")
    pris = pris | set(_liens(projet)) | _jeux_retenus(projet, dossier)
    occupes = {p.casefold() for p in pris}
    if brut.is_dir():
        occupes |= {nfc(n).casefold() for n in os.listdir(brut)}
    nom, k = base, 2
    while nom.casefold() in occupes:
        nom, k = f"{base} ({k})", k + 1
    return nom


class _Connus:
    """Les enregistrements du projet, par nom de fichier, et la question « est-ce le même son »."""

    def __init__(self, projet: Projet, con: sqlite3.Connection) -> None:
        from kit.core.db import recording_id_mode, recording_key

        self.projet, self.mode = projet, recording_id_mode(projet.cfg)
        self.cle = lambda chemin: recording_key(chemin, "name")
        self.empreintes = _empreintes(projet)
        self.verifiees: dict[str, str] = {}  # à garder : la prochaine lecture sera rapide
        self.jeux: set[str] = set()
        self.chemins: set[str] = set()
        self.enregistreurs: set[str] = set()
        self.par_nom: dict[str, list[dict[str, Any]]] = {}
        self.par_id: dict[str, dict[str, Any]] = {}
        for ligne in con.execute(
            "SELECT recording_id, path, dataset, site, mic_id, start_utc, duration_s, sample_rate, "
            "sha256, qc_flags FROM recordings"
        ):
            r = dict(ligne)
            self.jeux.add(str(r["dataset"] or ""))
            self.chemins.add(r["path"])
            self.enregistreurs.add(positions.cle(r["mic_id"] or ""))
            self.par_nom.setdefault(self.cle(r["path"]), []).append(r)
            self.par_id[r["recording_id"]] = r
        self.par_empreinte = {e: rid for rid, e in self.empreintes.items() if rid in self.par_id}
        self.formes = {self._forme(self.par_id[r]) for r in self.par_empreinte.values()}

    @staticmethod
    def _forme(r: dict[str, Any]) -> tuple:
        return round(r["duration_s"] or 0, 2), r["sample_rate"]

    def copie_de(self, fichier: Path, lu: dict[str, Any]) -> dict[str, Any] | None:
        """L'enregistrement dont ce fichier est la copie sous un autre nom. L'empreinte ne se
        calcule que si la durée et l'échantillonnage sont ceux d'un son connu."""
        if self._forme(lu) not in self.formes:
            return None
        rid = self.par_empreinte.get(empreinte(fichier))
        return None if rid is None else self.par_id[rid]

    def homonymes(self, chemin: str) -> list[dict[str, Any]]:
        return self.par_nom.get(self.cle(chemin), [])

    def meme_son(self, fichier: Path, lu: dict[str, Any], connu: dict[str, Any]) -> bool:
        """Dans l'ordre : l'empreinte de l'application, celle de l'inventaire, les sons eux-mêmes
        si l'ancien fichier est accessible, enfin ce que la base en dit (heure et durée comprises ;
        l'enregistreur et le lieu aussi, sauf si le nom du fichier contient déjà le premier)."""
        from kit.inputs.ingest import _sha256, same_recording

        rid = connu["recording_id"]
        meme_format = fichier.suffix.lower() == Path(connu["path"]).suffix.lower()
        if meme_format and rid in self.empreintes:
            return empreinte(fichier) == self.empreintes[rid]
        if meme_format and connu["sha256"]:
            meme = _sha256(fichier, None) == connu["sha256"]
        elif (ancien := fichier_son(self.projet, connu["path"])) is not None:
            try:
                meme = os.path.samefile(ancien, fichier) or same_recording(fichier, ancien)[0]
            except Exception:  # l'ancien fichier ne se lit plus : rien ne prouve que c'est lui
                meme = False
        else:
            meme = (
                abs((connu["duration_s"] or 0) - lu["duration_s"]) < 0.05
                and connu["sample_rate"] == lu["sample_rate"]
                and connu["start_utc"] == lu["start_utc"]
                and (self.mode == "name" or (
                    (connu["mic_id"], connu["site"]) == (lu["mic_id"], lu["site"])))
            )  # fmt: skip
        if meme and meme_format:
            self.verifiees[rid] = empreinte(fichier)
        return meme


def _refaire_liens(projet: Projet, dossier: Path, vus: list[tuple[Path, str]],
                   chemins: set[str]) -> None:  # fmt: skip
    """`vus` : les enregistrements connus reconnus dans `dossier`, fichier et chemin en base. Ceux
    dont le chemin ne mène plus à rien (dossier renommé, déplacé, disque monté ailleurs) se lisent
    désormais ici : par leur lien, refait, si ce dossier contient tout ce que ce lien servait
    (`chemins`, ceux de la base) ; sinon un par un (`emplacements`), et le lien ne bouge pas."""
    avant = emplacements(projet)
    # Un fichier de ce dossier qui n'est plus le son qu'on y avait retrouvé.
    ici = {str(f): c for f, c in vus}
    retenus = {c: f for c, f in avant.items()
               if not Path(f).is_relative_to(dossier) or ici.get(f) == c}  # fmt: skip
    if retenus != avant:
        ecrire_json(projet.donnees_app / EMPLACEMENTS, {"fichiers": retenus})
    perdus = [(f, c) for f, c in vus if fichier_son(projet, c) is None]
    caches = remplaces(projet)
    for nom in {c.partition("/")[0] for _, c in perdus}:
        siens = {c for c in chemins - caches if c.startswith(f"{nom}/")}
        bases: dict[str, set[str]] = {}
        for fichier, chemin in vus:
            reste = chemin[len(nom) :]
            if chemin in siens and fichier.as_posix().endswith(reste):
                bases.setdefault(fichier.as_posix()[: -len(reste)], set()).add(chemin)
        if base := next((b for b, trouves in bases.items() if trouves == siens), None):
            relier(projet, nom, Path(base + "/"))
            continue
        retenus |= {c: str(f) for f, c in perdus if c.startswith(f"{nom}/")}
        ecrire_json(projet.donnees_app / EMPLACEMENTS, {"fichiers": retenus})


def _suivre_les_remplaces(
    projet: Projet, ici: list[str], autres: set[str], reconnus: set[str]
) -> list[str]:
    """`ici` : les liens vers le dossier lu ; `autres` : les chemins où un autre son a pris la place
    de l'enregistrement connu ; `reconnus` : ceux dont le son est bien le leur. Un lien dont plus
    aucun son n'est reconnu mène à une autre carte : il est retiré. Rend les liens gardés."""
    sous = lambda nom, chemins: {c for c in chemins if c.startswith(f"{nom}/")}  # noqa: E731
    gardes = [n for n in ici if sous(n, reconnus) or not sous(n, autres)]
    for nom in set(ici) - set(gardes):
        _retirer_lien(dossier_sons(projet) / nom)
    avant = remplaces(projet)
    # Un lien retiré ne mène à rien : le jour où il est refait, ses sons sont comparés à nouveau.
    apres = (avant - reconnus) | {c for n in gardes for c in sous(n, autres)}
    if apres != avant:
        ecrire_json(projet.donnees_app / REMPLACES, {"chemins": sorted(apres)})
    return gardes


def _dossier_de(chemin: str) -> str:
    return PurePosixPath(chemin).parent.as_posix()


def _morceaux(ici: str) -> list[str]:
    return [] if ici == "." else ici.split("/")


def _inventorier(
    projet: Projet, dossier: Path, travail: Path, jeu: str, enregistreurs: set[str]
) -> tuple[Any, list[dict], dict[str, list]]:
    """Inventaire du kit dans le sas. Le jeu y est vide : une carte ouverte à sa racine (`E:/`)
    passe comme un dossier. Rend (rapport, lignes, lus) ; `lus` : par sous-dossier, les (lieu,
    enregistreur) tels que les dossiers les disent. Le `site` d'une ligne est le nom du dossier du
    lieu (`_lieu_et_enregistreur`), ou son chemin quand deux dossiers portent ce nom.

    L'enregistreur proposé : celui du dossier si le projet le connaît (`enregistreurs`), sinon celui
    que porte le nom du fichier ou de ses voisins, sinon le dossier."""
    from kit.core.db import connect
    from kit.core.heures import dataset_offsets, nfc_name
    from kit.inputs.ingest import ingest, nfc, parse_recording_name

    cfg = copy.deepcopy(projet.cfg)
    decalage = dataset_offsets(cfg).get(nfc_name(jeu))
    cfg["recorder"]["dataset_utc_offset_h"] = {} if decalage is None else {"": decalage}
    con = connect(travail / SAS)
    try:
        rapport = ingest(con, dossier, "", cfg, run_qc=False, hash_file=False, tree_layout=True,
                         progress_every=50)  # fmt: skip
        lignes = [dict(x) for x in con.execute("SELECT * FROM recordings ORDER BY path")]
    finally:
        con.close()
    motifs = cfg["recorder"].get("filename_patterns")
    lus: dict[str, list] = {}
    signatures: list[str | None] = []
    voisins: dict[str, Counter] = {}
    for x in lignes:
        ici, lu = _dossier_de(x["path"]), [x["site"] or "", x["mic_id"] or ""]
        if lu not in lus.setdefault(ici, []):
            lus[ici].append(lu)
        nom = parse_recording_name(Path(x["path"]).stem, motifs)
        signatures.append(nom[0] if nom and nom[0] else None)
        voisins.setdefault(ici, Counter()).update(filter(None, signatures[-1:]))
    combien = Counter(_dossier_de(x["path"]) for x in lignes)
    connus = (enregistreurs | {positions.cle(n) for v in voisins.values() for n in v}) - {""}
    dits = {ici: _lieu_et_enregistreur(_morceaux(ici), dossier.name, connus) for ici in lus}
    homonymes = Counter(lieu.rpartition("/")[2] for lieu in {lieu for lieu, _ in dits.values()})
    for x, signe in zip(lignes, signatures, strict=True):
        ici = _dossier_de(x["path"])
        lieu, micro = dits[ici]
        nom = lieu.rpartition("/")[2]
        x["site"] = nfc(lieu if homonymes[nom] > 1 else nom)
        if positions.cle(micro) in enregistreurs - {""}:
            x["mic_id"] = micro
        if positions.cle(x["mic_id"] or "") in enregistreurs - {""}:
            continue
        # Un nom écrit en tête des fichiers n'est celui de l'enregistreur que si la moitié du
        # dossier le porte : un seul fichier rapporté d'ailleurs renommerait tous les autres.
        commun = [n for n, k in voisins[ici].most_common(1) if 2 * k >= combien[ici]]
        # Ce que le kit n'a lu que dans les dossiers, il l'a lu à une profondeur fixe.
        lu = "" if x["mic_id"] in _morceaux(ici) else x["mic_id"]
        du_dossier = next((n for n in (lu, micro, nom, dossier.name) if not _sans_nom(n)), "")
        x["mic_id"] = nfc(signe or (commun[0] if commun else du_dossier))
    return rapport, lignes, lus


def en_retard(projet: Projet) -> set[str]:
    """Enregistrements du projet que les modèles en service n'ont pas tous vus (sans modèle : pas
    encore préparés), hors de ceux que le contrôle des sons écarte ou qui ne se lisent pas."""
    from kit.inputs.qc import excluding_flags, is_excluded

    drapeaux = excluding_flags(projet.cfg)
    with projet.lire() as con:
        if con is None or not moteurs(projet):
            return set()
        tous = con.execute("SELECT recording_id, qc_flags FROM recordings").fetchall()
    deja = faits(projet)
    rates = lire_json(projet.donnees_app / ILLISIBLES)
    return {r for r, qc in tous
            if r not in deja and r not in rates and not is_excluded(qc, drapeaux)}  # fmt: skip


def promis(projet: Projet, travaux: Iterable[Path]) -> set[str]:
    """Les enregistrements, déjà dans le projet, dont ces analyses se chargeront."""
    ids: set[str] = set()
    for travail in travaux:
        ids |= set(lire_json(travail / BILAN).get("connus") or ())
        ids |= set(lire_json(projet.donnees_app / EMPREINTES / f"{travail.name}.json"))
    return ids


def _faire_du_projet(projet: Projet, travail: Path) -> None:
    etat = lire_json(travail / LECTURE)
    voulus = en_retard(projet)
    if "voulus" in etat:
        voulus &= set(etat["voulus"])
    with projet.lire() as con:
        lignes = [dict(x, id=x["recording_id"]) for x in con.execute(
            "SELECT recording_id, path, duration_s, sample_rate FROM recordings")
            if x[0] in voulus]  # fmt: skip
    ecrire_json(travail / LECTURE, etat | {"trouves": len(lignes)})
    a_faire = [x for x in lignes if fichier_son(projet, x["path"]) is not None]
    duree, mesuree_ici, octets = _estimer(projet, a_faire)
    ecrire_json(travail / BILAN, {
        "dossier": etat["dossier"], "du_projet": True, "point": etat.get("point"), "jeu": None,
        "moteurs": moteurs(projet), "trouves": len(lignes),
        "nouveaux": [], "connus": [x["id"] for x in a_faire], "deja_analyses": 0, "ecartes": 0,
        "doubles": 0, "conflits": [], "autres_formats": {}, "sans_date": 0, "points": [],
        "trop_aigus": _trop_aigus(projet, a_faire),
        "illisibles": [(x["path"], "fichier introuvable") for x in lignes if x not in a_faire],
        "secondes_de_son": sum(x["duration_s"] or 0 for x in a_faire),
        "duree_estimee_s": duree, "duree_mesuree_ici": mesuree_ici, "octets_necessaires": octets,
        "avertissements": ["place"] if manque(projet, octets) else [],
    })  # fmt: skip


def _faire(projet: Projet, travail: Path) -> None:
    from kit.core.db import connect
    from kit.inputs.ingest import AUDIO_SUFFIXES, iter_audio_files, long_path_note
    from kit.inputs.qc import excluding_flags, is_excluded

    dossier = Path(lire_json(travail / LECTURE)["dossier"])
    suffixes = (projet.cfg.get("audio") or {}).get("suffixes", AUDIO_SUFFIXES)
    fermes: list[tuple[str, str]] = []
    trouves = sum(1 for _ in iter_audio_files(dossier, suffixes, True, fermes))
    ecrire_json(travail / LECTURE, {"dossier": str(dossier), "trouves": trouves})

    with projet.lire() as con:
        if con is None:
            con = connect(":memory:")  # un projet sans base n'a rien de connu
        connus = _Connus(projet, con)
    ici = [n for n, vise in _liens(projet).items() if _meme_dossier(vise, dossier)]
    jeu = ici[0] if ici else _nom_de_jeu(projet, dossier, connus.jeux)
    rapport, lignes, lus = _inventorier(projet, dossier, travail, jeu, connus.enregistreurs)

    deja_faits = faits(projet)
    drapeaux = excluding_flags(projet.cfg)
    rates = lire_json(projet.donnees_app / ILLISIBLES)

    nouveaux, a_refaire, trouves_ici = [], [], []
    reconnus: set[str] = set()
    repris: set[str] = set()  # identifiants de `a_refaire`
    copies = 0
    autres: set[str] = set()
    # Le parcours du dossier dit deux fois ceux qui ne s'ouvrent pas : ici, puis à l'inventaire.
    illisibles = [(f, _pourquoi_ferme(dossier / f)) for f in dict(fermes)]
    illisibles += [(str(f), str(dit)) for f, dit in rapport.errors if f not in dict(fermes)]
    conflits = [str(c[0]) for c in rapport.conflicts]
    lieux: dict[str, Counter] = {}
    deja, ecartes = 0, 0
    for x in lignes:
        fichier = dossier / x["path"]
        homonymes = connus.homonymes(x["path"])
        connu = next((c for c in homonymes if connus.meme_son(fichier, x, c)), None)
        copie = connu is None
        if copie:
            connu = connus.copie_de(fichier, x)
            # Pas encore analysé et l'original est perdu : l'encodage ne saurait pas le lire ici.
            if connu is not None and connu["recording_id"] not in deja_faits \
                    and fichier_son(projet, connu["path"]) is None:  # fmt: skip
                connu = None
        if connu is None:
            ici_meme = {f"{nom}/{x['path']}" for nom in ici}
            autres |= {c["path"] for c in homonymes} & ici_meme
            if homonymes and connus.mode == "name":
                conflits.append(x["path"])
            else:
                nouveaux.append(x)
            continue
        rid = connu["recording_id"]
        if not copie:
            lieux.setdefault(x["site"], Counter())[str(connu["site"] or "")] += 1
            reconnus.add(connu["path"])
        trouves_ici.append((fichier, connu["path"]))
        # Le nouveau son d'une place reprise : l'ancien enregistrement y reste remplacé.
        autres |= {
            c["path"] for c in homonymes
            if c is not connu and c["path"] in {f"{nom}/{x['path']}" for nom in ici}
        }  # fmt: skip
        if rid in deja_faits:
            deja += 1
        elif rid in repris:
            copies += 1
        elif is_excluded(connu["qc_flags"], drapeaux):
            ecartes += 1
        elif rates.get(rid) == fichier.stat().st_size:
            illisibles.append((x["path"], "le son ne se décode pas"))
        else:
            repris.add(rid)
            a_refaire.append({**x, "id": rid})
    ici = _suivre_les_remplaces(projet, ici, autres, reconnus)
    _refaire_liens(projet, dossier, trouves_ici, connus.chemins)
    dataset = ici[0] if ici else None
    jeu = next(
        (n for n in ici if not any(f"{n}/{x['path']}" in connus.chemins for x in nouveaux)), None
    ) or _nom_de_jeu(projet, dossier, connus.jeux)
    # Le kit lira ces sons par le lien, plus long que leur propre chemin.
    trop_longs = {x["path"] for x in (*nouveaux, *a_refaire) if long_path_note(
        dossier_sons(projet) / (connus.par_id[x["id"]]["path"] if "id" in x else
                                f"{jeu}/{x['path']}"))}  # fmt: skip
    illisibles = [(f, CHEMIN_TROP_LONG if "caractères, au-delà" in pourquoi else pourquoi)
                  for f, pourquoi in illisibles]  # fmt: skip
    courts = {x["path"] for x in (*nouveaux, *a_refaire)
              if x["duration_s"] is not None and x["duration_s"] < DUREE_MIN_S}  # fmt: skip
    illisibles += [(f, CHEMIN_TROP_LONG) for f in sorted(trop_longs - courts)]
    illisibles += [(f, TROP_COURT) for f in sorted(courts)]
    nouveaux, a_refaire = ([x for x in lot if x["path"] not in trop_longs | courts]
                           for lot in (nouveaux, a_refaire))  # fmt: skip
    if connus.verifiees:
        connues = projet.donnees_app / EMPREINTES / "verifiees.json"
        ecrire_json(connues, lire_json(connues) | connus.verifiees)

    a_faire = nouveaux + a_refaire
    duree, mesuree_ici, octets = _estimer(projet, a_faire)
    avertir = []
    if machine.amovible(dossier):
        avertir.append("amovible")
    if manque(projet, octets):
        avertir.append("place")
    ecrire_json(travail / BILAN, {
        "dossier": str(dossier), "jeu": jeu, "dataset": dataset or jeu, "trouves": trouves,
        "moteurs": moteurs(projet), "lus": lus,
        "nouveaux": [x["path"] for x in nouveaux], "connus": [x["id"] for x in a_refaire],
        "deja_analyses": deja, "ecartes": ecartes, "doubles": len(rapport.duplicates) + copies,
        "illisibles": illisibles, "conflits": conflits, "autres_formats": rapport.other_formats,
        "sans_date": sum(not x["start_utc"] for x in nouveaux),
        "dates_fausses": _dates_fausses(nouveaux), "trop_aigus": _trop_aigus(projet, a_faire),
        "points": _points(projet, nouveaux, lieux, dataset or jeu),
        "secondes_de_son": sum(x["duration_s"] or 0 for x in a_faire),
        "duree_estimee_s": duree, "duree_mesuree_ici": mesuree_ici, "octets_necessaires": octets,
        "avertissements": avertir,
    })  # fmt: skip
    _ranger_sas(travail, nouveaux)


def _pourquoi_ferme(ferme: Path) -> str:
    """Pourquoi le parcours n'a pas pu ouvrir ce dossier."""
    from kit.inputs.ingest import long_path_note

    if ferme.name[-1:] in (".", " "):
        return DOSSIER_MAL_NOMME
    # Windows compte aussi ce qu'il ajoute pour lire la liste du dossier.
    return DOSSIER_TROP_LONG if long_path_note(f"{ferme}/*.*") else DOSSIER_FERME


def _ranger_sas(travail: Path, nouveaux: list[dict]) -> None:
    """Le sas ne garde que les nouveaux, avec le lieu et l'enregistreur tels que montrés."""
    from kit.core.db import connect

    con = connect(travail / SAS)
    with con:
        con.execute("CREATE TEMP TABLE garde (path TEXT PRIMARY KEY)")
        con.executemany("INSERT INTO garde VALUES (?)", [(x["path"],) for x in nouveaux])
        con.execute("DELETE FROM recordings WHERE path NOT IN (SELECT path FROM garde)")
        con.executemany("UPDATE recordings SET site = ?, mic_id = ? WHERE path = ?",
                        [(x["site"], x["mic_id"], x["path"]) for x in nouveaux])  # fmt: skip
    con.close()


def _trop_aigus(projet: Projet, a_faire: list[dict]) -> dict[str, int]:
    """Par cible, combien de ces enregistrements ne peuvent pas la contenir."""
    comptes = {c.code: sum(bool(x["sample_rate"]) and donnees.trop_aigu(
        c.bande_hz[0], x["sample_rate"]) for x in a_faire) for c in projet.cibles}  # fmt: skip
    return {code: n for code, n in comptes.items() if n}


def _dates_fausses(nouveaux: list[dict]) -> int:
    dates = pd.Series([x["start_utc"] for x in nouveaux if x["start_utc"]], dtype=object)
    instants = pd.to_datetime(dates, utc=True, errors="coerce", format="ISO8601")
    return int((~date_possible(instants.dt.tz_localize(None))).sum()) if len(dates) else 0


def _points(projet: Projet, nouveaux: list[dict], lieux: dict[str, Counter], jeu: str) -> list:
    """Une ligne par lieu et enregistreur. `lieu` : le nom proposé, celui qu'ont déjà dans le projet
    les autres enregistrements du même sous-dossier (un nom corrigé une fois le reste)."""
    from kit.core.heures import local_datetimes, utc_offsets

    if not nouveaux:
        return []
    t = pd.DataFrame(nouveaux)
    t["debut"] = local_datetimes(
        t["start_utc"], utc_offsets(projet.cfg, pd.Series(jeu, index=t.index))
    )
    t["debut"] = t["debut"].where(date_possible(t["debut"]))
    table = t.groupby(["site", "mic_id"], sort=True)["debut"].agg(["min", "max", "size"])
    ecrit = lambda d: None if pd.isna(d) else pd.Timestamp(d).isoformat()  # noqa: E731
    connu = {site: vus.most_common(1)[0][0] for site, vus in lieux.items()}
    return [
        [site, connu.get(site, site.rpartition("/")[2]), micro, ecrit(r["min"]), ecrit(r["max"]),
         int(r["size"])]
        for (site, micro), r in sorted(table.iterrows(),
                                       key=lambda x: [*map(positions.sans_accent, x[0])])
    ]  # fmt: skip


def cle_machine() -> str:
    import platform

    return hashlib.sha256(platform.node().encode()).hexdigest()[:12]


def _estimer(projet: Projet, a_faire: list[dict]) -> tuple[float | None, bool, int]:
    """(secondes de calcul, vitesse mesurée sur cet ordinateur ?, octets à écrire). La vitesse est
    celle des analyses déjà faites, jamais une valeur relevée ailleurs."""
    from kit.core.db import encoder_params
    from kit.embedding.grid import window_grid
    from kit.pipeline import stock_recordings

    if not a_faire:
        return None, False, 0
    servis = modeles_en_service(projet)
    stocks = {m.encodeur for m in servis} or {stock_du_projet(projet)}
    debits = lire_json(projet.donnees_app / DEBITS).get(cle_machine()) or {}
    total, ici, octets = 0.0, True, 0
    for stock in stocks:
        try:
            if stock is None:
                raise KeyError(stock)
            with projet.lire() as con:
                params = encoder_params(con, stock)
            fenetre, pas = params["window_s"], params["hop_s"]
        except (ValueError, KeyError):  # rien encore encodé ainsi : durée inconnue
            total, ici = None, False
            octets += int(sum(x["duration_s"] or 0 for x in a_faire) * OCTETS_PAR_SECONDE)
            continue
        prets = stock_recordings(projet.cfg, stock)
        durees = Counter(
            round(x["duration_s"], 2) for x in a_faire if x["duration_s"] and x.get("id") not in
            prets
        )  # fmt: skip
        n = sum(k * len(window_grid(d, fenetre, pas)) for d, k in durees.items())
        octets += n * (2 * int(params.get("dim") or 1024) + OCTETS_PAR_FENETRE * len(servis))
        if not n or total is None:
            continue
        mesure = debits.get(stock)
        if mesure:
            total += mesure["demarrage_s"] + n * mesure["secondes"] / mesure["fenetres"]
        else:
            cumul, ici = params.get("totals") or {}, False
            ok = cumul.get("windows") and cumul.get("wall_s")
            total = total + n * cumul["wall_s"] / cumul["windows"] if ok else None
    return total, ici, octets


def duree_mesuree(projet: Projet, stock: str | None, durees: Iterable[float]) -> float | None:
    """Secondes de calcul pour des sons de ces durées, l'encodeur une fois chargé, à la vitesse
    déjà mesurée sur cet ordinateur ; None sans mesure."""
    from kit.core.db import encoder_params
    from kit.embedding.grid import window_grid

    debits = lire_json(projet.donnees_app / DEBITS).get(cle_machine()) or {}
    if (mesure := debits.get(stock)) is None:
        return None
    with projet.lire() as con:
        params = encoder_params(con, stock)
    compte = Counter(round(d, 2) for d in durees if d > 0)
    n = sum(k * len(window_grid(d, params["window_s"], params["hop_s"])) for d, k in compte.items())
    return n * mesure["secondes"] / mesure["fenetres"]


def manque(projet: Projet, octets: int) -> int:
    """Octets à libérer avant d'écrire `octets` (il en faut le double, par prudence, et un peu de
    marge) ; 0 si la place suffit."""
    besoin = 2 * octets + 200 * 2**20
    dossiers = (projet.base.parent, config_path(projet.cfg, "embeddings"))
    return max(0, besoin - min(machine.place_libre(d) for d in dossiers))


# --- Le rattachement (au lancement, dans le processus de calcul) ----------------------------------


class _PointsReserves:
    """Reconnaît un point réservé à l'évaluation dans ce qu'on ajoute. La garde du kit compare des
    noms exacts (jeu, site, enregistreur) : de nouveaux sons entrent donc sous ceux de la partition,
    sans quoi leurs scores se verraient. On lit la partition elle-même, car un point peut y être
    avant d'avoir le moindre enregistrement."""

    def __init__(self, projet: Projet, con: sqlite3.Connection) -> None:
        from kit.annotation.plan import read_partition

        self.cfg, self.vus = projet.cfg, {}
        self.lieux: dict[str, dict[tuple[str, str], None]] = {}  # dans l'ordre, sans doublon
        self.enregistreurs: dict[str, set[str]] = {}
        fichier = fichier_partition(projet)
        self.partition = None if fichier is None else read_partition(fichier)
        if self.partition is None:
            return
        colonnes = self.partition[["dataset", "site", "micros"]].astype(str)
        connus = [(d, s, m) for d, s, tous in colonnes.itertuples(index=False)
                  for m in tous.split()]  # fmt: skip
        connus += con.execute("SELECT DISTINCT dataset, site, mic_id FROM recordings "
                              "WHERE site IS NOT NULL").fetchall()  # fmt: skip
        for jeu, site, micro in connus:
            cle = positions.cle(site)
            self.lieux.setdefault(cle, {})[str(jeu), site] = None
            self.enregistreurs.setdefault(cle, set()).add(str(micro or ""))

    def nom(self, site: str, micro: str) -> tuple[str, str, str | None] | None:
        """(jeu, site, enregistreur) du point réservé que ces noms désignent, à la casse et aux
        espaces près ; None s'ils n'en désignent pas. `micro` vide : inconnu."""
        cle = positions.cle(site), positions.cle(micro)
        if cle not in self.vus:
            self.vus[cle] = self._chercher(*cle, micro)
        return self.vus[cle]

    def _chercher(self, site: str, cle: str, micro: str) -> tuple[str, str, str | None] | None:
        from kit.annotation.plan import LEVELS, point_levels

        if site not in self.lieux:
            return None
        siens = sorted(m for m in self.enregistreurs[site] if m and positions.cle(m) == cle)
        essais = pd.DataFrame(
            [(d, s, m) for d, s in self.lieux[site] for m in [*siens, micro.strip() or None]],
            columns=["dataset", "site", "mic_id"], dtype=object,
        )  # fmt: skip
        reserves = essais[point_levels(essais, self.partition, self.cfg).isin(LEVELS).to_numpy()]
        return None if reserves.empty else tuple(reserves.iloc[0])


def noms_reserves(projet: Projet, noms: list[tuple[str, str]]) -> list[bool]:
    """Ces (lieu, enregistreur) désignent-ils un point réservé à l'évaluation ?"""
    if fichier_partition(projet) is None:
        return [False] * len(noms)
    with projet.lire() as con:
        reserves = _PointsReserves(projet, con)
        return [reserves.nom(site, micro) is not None for site, micro in noms]


def _place(
    reserves: _PointsReserves, voulus: tuple[str, str], lus: list, dossiers: list[str]
) -> tuple[str, str, str | None] | None:
    """Le point réservé d'un nouveau son, d'après le nom retenu à l'écran **et** ceux que disaient
    ses dossiers (`dossiers` : le dossier choisi, puis ceux qui mènent au son) : corriger un nom ne
    sort pas un point de la réserve. Un enregistreur qui n'a que le nom du lieu ou du dossier est
    inconnu : dans le doute, le kit réserve."""
    sites = dict.fromkeys([voulus[0], *(s for s, _ in lus)])
    micros = dict.fromkeys([voulus[1], *(m for _, m in lus)])
    vagues = {positions.cle(n) for n in (*sites, dossiers[0])}
    if any(positions.cle(m) in vagues for m in micros):
        micros[""] = None
    sites |= dict.fromkeys(dossiers)
    trouves = (reserves.nom(s, m) for s in sites for m in micros if s)
    return next((p for p in trouves if p is not None), None)


def _signer(lignes: list[dict], dossier: Path) -> dict[str, str]:
    """{chemin sous `dossier` : empreinte}, sans les fichiers effacés depuis le bilan."""
    signes = {}
    for x in lignes:
        try:
            signes[x["path"]] = empreinte(dossier / x["path"])
        except OSError as error:
            if not dossier.is_dir():
                raise dossier_perdu(dossier) from error
    return signes


def _jeu_libre(projet: Projet, travail: Path, b: dict[str, Any], voulus: list[str],
               con: sqlite3.Connection) -> str:  # fmt: skip
    """Le nom sous lequel relier le dossier du bilan `b`. Entre le bilan et une reprise, un autre
    dossier a pu prendre ce nom, ou des enregistrements ces chemins (`voulus` : ceux à ajouter) :
    on en choisit alors un autre, gardé dans le bilan. Un lien existant n'est jamais détourné."""
    dossier, jeu = Path(b["dossier"]), b["jeu"]
    vise = _liens(projet).get(jeu)
    pris = {p for (p,) in con.execute("SELECT path FROM recordings")}
    if (vise is None or _meme_dossier(vise, dossier)) and not any(
        f"{jeu}/{chemin}" in pris for chemin in voulus
    ):
        return jeu
    jeux = {str(j or "") for (j,) in con.execute("SELECT DISTINCT dataset FROM recordings")}
    nouveau = _nom_de_jeu(projet, dossier, jeux | {jeu})
    if b.get("dataset") == jeu:
        b["dataset"] = nouveau
    b["jeu"] = nouveau
    ecrire_json(travail / BILAN, b)
    return nouveau


def rattacher(
    projet: Projet, travail: Path, noms: dict[tuple[str, str], tuple[str, str]]
) -> list[str]:
    """Ajoute au projet les nouveaux enregistrements du bilan et rend leurs identifiants. Reprend
    sans rien doubler : un son déjà ajouté, sous ce nom de dossier ou un autre, est seulement rendu.
    `noms` : pour chaque ligne du bilan (`Bilan.points`, site et enregistreur), ceux choisis à
    l'écran."""
    from kit.core.db import connect, recording_id_for, recording_id_mode, recording_key
    from kit.core.locate import remember_root
    from kit.inputs.ingest import _free_id, _retired, metadata_offsets
    from kit.inputs.qc import apply_metadata_flags

    b = lire_json(travail / BILAN)
    dossier = Path(b["dossier"])
    if not b["nouveaux"]:
        return []
    if not dossier.is_dir():
        raise dossier_perdu(dossier)
    sas = connect(travail / SAS)
    lignes = [dict(x) for x in sas.execute("SELECT * FROM recordings ORDER BY path")]
    sas.close()
    signes = _signer(lignes, dossier)
    with projet.ecrire() as con:
        chemin_de = dict(con.execute("SELECT recording_id, path FROM recordings"))
        connues = _empreintes(projet)
        ajoutes = {(recording_key(p, "name"), connues[r]): r
                   for r, p in chemin_de.items() if r in connues}  # fmt: skip
        id_de = {x["path"]: ajoutes.get((recording_key(x["path"], "name"), signes.get(x["path"])))
                 for x in lignes}  # fmt: skip
        fichier = projet.donnees_app / EMPREINTES / f"{travail.name}.json"
        # Ajoutés par cette même analyse, puis effacés du disque : ils restent à elle.
        par_chemin = {chemin_de[r]: r for r in lire_json(fichier) if r in chemin_de}
        id_de |= {c: par_chemin.get(f"{b['jeu']}/{c}") for c in id_de if c not in signes}
        manquants = [c for c in signes if id_de[c] is None]
        siens = [r for r in id_de.values() if r is not None]
        if not manquants:
            return siens
        jeu = _jeu_libre(projet, travail, b, manquants, con)
        if jeu not in _liens(projet):
            relier(projet, jeu, dossier)
        remember_root(projet.base, dossier_sons(projet))  # le poste d'annotation les trouve aussi

        reserves, retires = _PointsReserves(projet, con), _retired(con)
        mode = recording_id_mode(projet.cfg)
        a_ecrire, empreintes = [], {}
        for x in lignes:
            relatif, x["path"] = x["path"], f"{jeu}/{x['path']}"
            if relatif not in signes or id_de[relatif] is not None:
                continue
            propose = x["site"], x["mic_id"] or ""
            defaut = propose[0].rpartition("/")[2], propose[1]
            site, micro = (n.strip() for n in noms.get(propose, defaut))
            ici = _dossier_de(relatif)
            lus = [defaut, *(b.get("lus") or {}).get(ici, [])]
            # Le jeu du lien d'origine : un fichier remplacé reste au même point d'écoute.
            x["dataset"], x["site"], x["mic_id"] = _place(
                reserves, (site, micro), lus, [dossier.name, *_morceaux(ici)]
            ) or (b.get("dataset") or jeu, site, micro or site)
            rid = _free_id(
                recording_id_for(x["path"], mode), recording_key(x["path"], mode), None, chemin_de,
                retires,
            )  # fmt: skip
            empreintes[rid] = signes[relatif]
            x["recording_id"], chemin_de[rid] = rid, x["path"]
            siens.append(rid)
            a_ecrire.append(x)
        # L'empreinte d'abord : un enregistrement ajouté sans elle se reconnaîtrait moins bien.
        if empreintes:
            ecrire_json(fichier, lire_json(fichier) | empreintes)
        if a_ecrire:
            colonnes = list(a_ecrire[0])
            with con:
                con.executemany(
                    f"INSERT INTO recordings ({', '.join(colonnes)}) VALUES "
                    f"({', '.join('?' * len(colonnes))})", [list(x.values()) for x in a_ecrire],
                )  # fmt: skip
            apply_metadata_flags(con, projet.cfg["qc"], **metadata_offsets(projet.cfg["recorder"]))
    return siens


# --- Les noms des lieux ---------------------------------------------------------------------------


def lieux(projet: Projet) -> tuple[list[str], list[str]]:
    """Les lieux et les enregistreurs déjà connus du projet, tels qu'ils y sont écrits."""
    with projet.lire() as con:
        if con is None:
            return [], []
        return tuple(
            sorted({str(x) for (x,) in con.execute(f"SELECT DISTINCT {c} FROM recordings") if x},
                   key=positions.sans_accent)
            for c in ("site", "mic_id")
        )  # fmt: skip


def comme_connu(nom: str, connus: Iterable[str]) -> str:
    """`nom` comme le projet l'écrit déjà, quand seuls la casse ou les accents changent : « parcelle
    a » n'est pas un autre lieu que « Parcelle A »."""
    connus = list(connus)
    for forme in (positions.cle, positions.sans_accent):
        if nom in connus:
            break
        if trouve := next((c for c in connus if forme(c) == forme(nom)), None):
            return trouve
    return nom


def noms_choisis(projet: Projet, lieu: str, micro: str) -> tuple[str, str]:
    """Un lieu et un enregistreur écrits à l'écran, prêts à entrer dans le projet ; `ErreurClaire`
    s'ils ne peuvent pas servir de nom."""
    from kit.inputs.ingest import check_folder_name, nfc

    choisis = []
    for nom, connus, quoi in zip((lieu, micro), lieux(projet), ("de lieu", "d'enregistreur"),
                                 strict=True):  # fmt: skip
        nom = comme_connu(nfc(" ".join(nom.split())), connus)
        try:
            check_folder_name(nom, "site")
        except ValueError as error:
            raise ErreurClaire(
                f"« {nom} » ne peut pas servir de nom {quoi}.",
                'Évitez les signes < > : " / \\ | ? * et le point final.', str(error),
            ) from error  # fmt: skip
        choisis.append(nom)
    if not choisis[0]:
        raise ErreurClaire("Il manque le nom d'un lieu.", "Écrivez-le, puis recommencez.")
    return choisis[0], choisis[1]


RESERVE_AU_NOM = "Ce nom est celui d'un point réservé à l'évaluation."


def se_renomme(projet: Projet, garde: Garde, rec: pd.DataFrame) -> bool:
    """Ces enregistrements (lignes de `Vue.enregistrements`) peuvent-ils changer de lieu ? Pas s'ils
    sont réservés à l'évaluation, ou si leur nom est celui d'un point qui l'est : la réserve les
    reconnaît à lui."""
    if projet.lecture_seule or garde.scores_masques or rec["reserve"].any():
        return False
    if fichier_partition(projet) is None:
        return True
    with projet.lire() as con:
        reserves = _PointsReserves(projet, con)
        noms = rec[["site", "enregistreur"]].drop_duplicates()
        return all(reserves.nom(s, m) is None for s, m in noms.itertuples(index=False))


def renommer(projet: Projet, ids: Iterable[str], lieu: str, micro: str) -> None:
    """Corrige le lieu et l'enregistreur de ces enregistrements, et de leur position. Les écoutes et
    les scores tiennent à l'enregistrement : ils ne bougent pas. Rien n'entre dans la réserve
    d'évaluation ni n'en sort : ses points gardent leur nom, et aucun autre ne le prend."""
    projet.interdire_ecriture()
    voulus, garde = set(ids), lire_garde(projet)
    if garde.scores_masques or voulus & garde.reserves:
        raise ErreurClaire("Ces enregistrements sont réservés à l'évaluation : leur nom ne se "
                           "change pas ici.")  # fmt: skip
    if any(calculs.busy(jobs_folder(projet.cfg), g) for g in (calculs.CALCUL, GENRE)):
        raise ErreurClaire("Un calcul est en cours dans ce projet.", "Attendez qu'il finisse.")
    lieu, micro = noms_choisis(projet, lieu, micro)
    with projet.ecrire() as con:
        reserves = _PointsReserves(projet, con)
        siens = [tuple(x) for x in con.execute("SELECT recording_id, dataset, site, mic_id FROM "
                                               "recordings") if x[0] in voulus]  # fmt: skip
        if any(reserves.nom(str(s or ""), str(m or "")) for _, _, s, m in siens):
            raise ErreurClaire(RESERVE_AU_NOM, "Il ne se change pas ici.")
        if reserves.nom(lieu, micro or lieu):
            raise ErreurClaire(RESERVE_AU_NOM, "Choisissez-en un autre.")
        with con:  # la table des positions refuse de s'écrire : le nom ne change pas non plus
            con.executemany("UPDATE recordings SET site = ?, mic_id = ? WHERE recording_id = ?",
                            [(lieu, micro or lieu, rid) for rid, *_ in siens])  # fmt: skip
            restes = {tuple(map(positions.cle, x)) for x in con.execute(
                "SELECT DISTINCT site, COALESCE(mic_id, '') FROM recordings")}  # fmt: skip
            _deplacer_positions(projet, {(s or "", m or "") for _, _, s, m in siens}, restes,
                                (lieu, micro or lieu))  # fmt: skip


def _deplacer_positions(
    projet: Projet, avant: set[tuple[str, str]], restes: set[tuple[str, str]],
    apres: tuple[str, str],
) -> None:  # fmt: skip
    """La position suit le nouveau nom. Si l'ancien sert encore (le même enregistreur, au même lieu,
    à d'autres dates), sa ligne reste et le nouveau en reçoit une copie."""
    with verrou(positions.fichier(projet)):  # un autre onglet pose peut-être une position
        table = positions.charger(projet)
        lieux_ = pd.Series(list(zip(table["site"].map(positions.cle),
                                    table["enregistreur"].map(positions.cle), strict=True)),
                           index=table.index, dtype=object)  # fmt: skip
        siennes = lieux_.isin({(positions.cle(s), positions.cle(m)) for s, m in avant})
        if not siennes.any():
            return
        ici = positions.cle(apres[0]), positions.cle(apres[1])
        neuves = table[siennes].assign(site=apres[0], enregistreur=apres[1])
        # À la fin de la table : une position que le nouveau nom avait déjà l'emporte.
        table = pd.concat([table[~siennes | lieux_.isin(restes - {ici})], neuves],
                          ignore_index=True)  # fmt: skip
        positions.enregistrer(projet, table.drop_duplicates(["jeu", "site", "enregistreur",
                                                             "debut", "fin"]))  # fmt: skip


def dossier_perdu(dossier: Path) -> ErreurClaire:
    return ErreurClaire(
        "Le dossier des sons n'est plus accessible.", "Rebranchez le disque, puis reprenez.",
        str(dossier),
    )  # fmt: skip


def main(argv: list[str]) -> int:
    import traceback

    projet, travail = ouvrir(argv[0]), Path(argv[1])
    projet.interdire_ecriture()
    try:
        if lire_json(travail / LECTURE).get("du_projet"):
            _faire_du_projet(projet, travail)
        else:
            _faire(projet, travail)
    except Exception as e:
        etat = lire_json(travail / LECTURE)
        if not isinstance(e, ErreurClaire):
            perdu = not Path(etat.get("dossier", "")).is_dir()
            e = ErreurClaire(
                "Le dossier n'est plus accessible." if perdu else "Ce dossier n'a pas pu être lu.",
                "Rebranchez le disque, puis choisissez à nouveau le dossier." if perdu else "",
                traceback.format_exc(limit=-4),
            )
        erreur = {"quoi": e.quoi, "que_faire": e.que_faire, "detail": e.detail}
        ecrire_json(travail / LECTURE, etat | {"erreur": erreur})
        print(json.dumps(erreur, ensure_ascii=False))
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
