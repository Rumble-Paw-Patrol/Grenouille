"""Le projet ouvert : réglages, cibles, base, lecture seule. Et la garde du jeu de test.

Un processus sert un seul projet : ses cibles sont lues à l'import de `kit.inputs.labels`.

**Lecture seule.** Un projet qui déclare une partition d'évaluation (`plan.partition_file`) est un
projet d'étude : il s'ouvre en lecture seule, sauf s'il a été créé par l'application. Un projet
peut aussi le demander (`lecture_seule` dans `preferences.json`). Aucune fonction n'écrit alors
dans son dossier : `Projet.ecrire` lève `ProjetEnLectureSeule`, la base n'est ouverte que par
`pipeline.read_only_database`, et les agrégats vont dans le dossier personnel.

**Garde.** Les enregistrements réservés à l'évaluation d'un modèle ne montrent ni score, ni son :
les voir fausserait le jugement. La garde échoue fermée : si la liste des réservés ne peut pas être
établie, tous les scores du projet sont masqués. Elle est relue à chaque changement de la base, car
un enregistrement ajouté sur un point réservé l'est aussi.
"""

from __future__ import annotations

import copy
import hashlib
import json
import sqlite3
from collections.abc import Iterator
from contextlib import closing, contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from kit.core import detecteurs
from kit.core.config import config_path, detector_path, load_config
from kit.inputs import labels
from kit.naturaliste import preferences
from kit.naturaliste.erreurs import EnregistrementReserve, ErreurClaire, ProjetEnLectureSeule
from kit.naturaliste.fichiers import date_de, lire_json

PREFERENCES = "preferences.json"


@dataclass(frozen=True)
class Cible:
    code: str
    nom: str
    bande_hz: tuple[float, float]
    heures: tuple[tuple[float, float], ...] | None  # heures locales favorables ; None : non dites


@dataclass(frozen=True)
class Garde:
    """`reserves` : enregistrements jamais montrés. `scores_masques` : la liste n'a pas pu être
    établie, aucun score du projet ne se montre ; `raison` le dit pour l'écran."""

    reserves: frozenset[str] = frozenset()
    scores_masques: bool = False
    raison: str | None = None
    detail: str = ""

    @property
    def empreinte(self) -> str:
        texte = "\n".join(sorted(self.reserves)) + f"|{self.scores_masques}"
        return hashlib.sha256(texte.encode()).hexdigest()[:12]

    def verifier(self, enregistrement: str) -> None:
        """À appeler avant de lire un son ou un score : l'identifiant peut venir de l'adresse de
        la page. Lève `EnregistrementReserve` ; quand la garde est fermée, rien n'est lisible."""
        if self.scores_masques or enregistrement in self.reserves:
            raise EnregistrementReserve()


@dataclass(frozen=True)
class Projet:
    dossier: Path
    nom: str
    cfg: dict[str, Any]
    cibles: tuple[Cible, ...]
    lecture_seule: bool
    donnees_app: Path  # dossier de l'application pour ce projet, pas toujours créé
    cree_ici: bool = False  # créé par l'application : ses réglages s'y corrigent

    @property
    def base(self) -> Path:
        return config_path(self.cfg, "db")

    def cible(self, code: str) -> Cible:
        return next(c for c in self.cibles if c.code == code)

    def interdire_ecriture(self) -> None:
        """Première ligne de toute fonction qui écrit, base ou fichier."""
        if self.lecture_seule:
            raise ProjetEnLectureSeule()

    @contextmanager
    def lire(self) -> Iterator[sqlite3.Connection | None]:
        """La base en lecture seule, le temps du bloc ; None si le projet n'en a pas encore. À ne
        pas garder ouverte : une base ouverte ainsi peut ne pas voir un calcul qui démarre."""
        from kit.pipeline import read_only_database

        self.verifier_disque()
        con = read_only_database(self.cfg)
        if con is None:
            yield None
            return
        with closing(con):
            yield con

    @contextmanager
    def ecrire(self) -> Iterator[sqlite3.Connection]:
        """La base en écriture, le temps du bloc."""
        from kit.core.db import connect

        self.interdire_ecriture()
        self.verifier_disque()
        with closing(connect(self.base)) as con:
            yield con

    def verifier_disque(self) -> None:
        """Une base rangée hors du projet, dans un dossier disparu : un disque débranché, pas un
        projet neuf."""
        if self.base.is_file() or detecteurs.inside(self.base, self.dossier):
            return
        if not self.base.parent.is_dir():
            raise ErreurClaire(
                "Le disque qui contient ce projet n'est pas branché.",
                "Branchez-le, puis réessayez.",
                f"base attendue : {self.base}",
            )


def _heures(cfg: dict[str, Any], code: str) -> tuple[tuple[float, float], ...] | None:
    from kit.core.heures import whole_day

    plages = labels.config_for(cfg, code).get("peak_hours_local")
    if not plages or whole_day(plages):
        return None
    return tuple((float(a), float(b)) for a, b in plages)


def _regler_la_decision(cfg: dict[str, Any], dossier: Path) -> None:
    """Un projet créé avant que l'application n'écrive sa règle de décision la suit aussi, dès son
    prochain modèle. En mémoire : rien ne s'écrit, et une règle donnée par le projet l'emporte."""
    from kit.core.config import read_yaml

    for nom in (detecteurs.CONFIG_NAME, detecteurs.LOCAL_NAME):
        if (dossier / nom).is_file() and (read_yaml(dossier / nom) or {}).get("decision"):
            return
    cfg["decision"] = {**(cfg.get("decision") or {}), **preferences.DECISION}


def ouvrir(dossier: Path | str) -> Projet:
    """Le projet de `dossier`, dont ce processus doit servir les cibles (`KIT_DETECTEUR`)."""
    dossier = Path(dossier).resolve()
    if not preferences.est_projet(dossier):
        raise ErreurClaire(
            f"{preferences.nom_affiche(dossier)} n'a pas pu s'ouvrir : le dossier {dossier} est "
            "introuvable.",
            "Branchez le disque qui le contient, puis réessayez.",
        )
    try:
        cfg = load_config(detecteur=dossier)
        lues = labels.read_targets(detecteur=dossier)["cibles"]
        base = config_path(cfg, "db")
        a_cote = base.with_name(f"{base.stem}_naturaliste")
        reglages = lire_json(a_cote / PREFERENCES)
        if reglages.get("cree_par_application"):
            _regler_la_decision(cfg, dossier)
    except (OSError, ValueError, KeyError) as error:
        raise ErreurClaire(
            f"Les réglages de {preferences.nom_affiche(dossier)} ne se lisent pas.",
            "Demandez à la personne qui gère le projet.",
            str(error),
        ) from error
    if tuple(c["code"] for c in lues) != labels.TARGET_CODES:
        raise ErreurClaire(
            f"Les cibles de {preferences.nom_affiche(dossier)} ont changé depuis l'ouverture.",
            "Fermez l'application et rouvrez-la.",
            f"ouvert avec {labels.TARGET_CODES}",
        )
    cibles = tuple(
        Cible(
            c["code"],
            c["nom_court"],
            tuple(sorted(float(f) for f in labels.signal_of(cfg, c["code"])["band_hz"])),
            _heures(cfg, c["code"]),
        )
        for c in lues
    )
    partition = bool((cfg.get("plan") or {}).get("partition_file"))
    # `resolve` suit les liens : une base rangée sur un autre disque n'est pas à l'application.
    dehors = not base.resolve().is_relative_to(dossier)
    lecture_seule = bool(reglages.get("lecture_seule")) or (
        (partition or dehors) and not reglages.get("cree_par_application")
    )
    empreinte = hashlib.sha256(str(dossier).lower().encode()).hexdigest()[:16]
    ailleurs = preferences.maison() / "naturaliste" / empreinte
    return Projet(
        dossier, preferences.nom_affiche(dossier), cfg, cibles, lecture_seule,
        ailleurs if lecture_seule else a_cote, bool(reglages.get("cree_par_application")),
    )  # fmt: skip


# --- Garde du jeu de test -------------------------------------------------------------------------

MASQUES = (
    "La liste des enregistrements réservés à l'évaluation est introuvable. Les scores sont "
    "masqués. Branchez le disque du projet, ou demandez à la personne qui le gère."
)
_LUES: dict[tuple[Path, Path], tuple[tuple, Garde]] = {}
_LIEUX: dict[Path, tuple[tuple, str]] = {}  # base : (ses dates, empreinte des lieux)


def fichier_partition(projet: Projet) -> Path | None:
    fichier = (projet.cfg.get("plan") or {}).get("partition_file")
    return detector_path(projet.cfg, fichier) if fichier else None


def dates_des_reglages(dossier: Path) -> tuple[float, ...]:
    noms = (detecteurs.CONFIG_NAME, detecteurs.LOCAL_NAME, detecteurs.TARGETS_NAME,
            preferences.FICHE)  # fmt: skip
    return tuple(date_de(dossier / nom) for nom in noms)


def dates_de_la_garde(projet: Projet) -> tuple:
    """Les fichiers dont la garde dépend : la partition et les jeux gelés."""
    partition, geles = fichier_partition(projet), config_path(projet.cfg, "frozen_test")
    fichiers = sorted(geles.glob("*.csv")) if geles.is_dir() else []
    return (
        date_de(partition) if partition else None,
        *((f.name, date_de(f)) for f in fichiers),
    )


def _lieux(projet: Projet, con: sqlite3.Connection) -> str:
    """Empreinte de ce qui situe chaque enregistrement : un site corrigé peut le faire entrer dans
    un point réservé sans que leur nombre change. Relue seulement quand la base a bougé."""
    from kit.application.donnees import stamp

    dates = stamp(projet.cfg)
    lue = _LIEUX.get(projet.base)
    if lue is not None and lue[0] == dates:
        return lue[1]
    h = hashlib.sha256()
    for ligne in con.execute("SELECT recording_id, path, dataset, site, mic_id FROM recordings "
                             "ORDER BY rowid"):  # fmt: skip
        h.update(repr(tuple(ligne)).encode())
    _LIEUX[projet.base] = dates, h.hexdigest()
    return h.hexdigest()


def cle_garde(projet: Projet, con: sqlite3.Connection) -> tuple:
    """Ce dont la garde dépend : partition, réglages du plan, jeux gelés, enregistrements et leur
    lieu, modèles."""
    return (
        *dates_de_la_garde(projet),
        json.dumps(projet.cfg.get("plan"), sort_keys=True, default=str),
        _lieux(projet, con),
        *con.execute("SELECT COUNT(*), MAX(rowid) FROM models").fetchone(),
    )


def lire_garde(projet: Projet) -> Garde:
    """La garde du projet, telle que le disque la donne maintenant."""
    with projet.lire() as con:
        if con is None:
            return Garde()
        cle = cle_garde(projet, con)
        lue = _LUES.get((projet.dossier, projet.base))
        if lue is not None and lue[0] == cle:
            return lue[1]
        # Lu par Python : SQLite refuse les NaN que le kit écrit dans ces paramètres, et une ligne
        # sautée ouvrirait la garde.
        demandes = {
            version
            for (texte,) in con.execute("SELECT params_json FROM models WHERE kind != 'encoder'")
            for version in json.loads(texte or "{}").get("frozen_excluded") or ()
        }
    garde = _calculer(projet, demandes)
    _LUES[projet.dossier, projet.base] = cle, garde
    return garde


def _calculer(projet: Projet, geles_demandes: set[str]) -> Garde:
    from kit.annotation.plan import read_partition
    from kit.inputs.frozen import frozen_recordings, frozen_versions

    try:
        partition = fichier_partition(projet)
        if partition is not None:
            if not partition.is_file():
                raise FileNotFoundError(f"partition introuvable : {partition}")
            read_partition(partition)
        if absents := geles_demandes - set(frozen_versions(projet.cfg)):
            raise FileNotFoundError(f"jeux gelés introuvables : {sorted(absents)}")
        # `hold_out_test: false` lève la garde pour entraîner, pas pour montrer.
        cfg = copy.deepcopy(projet.cfg)
        if partition is not None:
            cfg["plan"]["hold_out_test"] = True
        return Garde(frozenset(frozen_recordings(cfg)))
    except Exception as error:  # dans le doute, fermée
        return Garde(scores_masques=True, raison=MASQUES, detail=str(error))
