"""Projets d'exemple : `python -m kit.naturaliste.demo <dossier> [--projet NOM]`.

Tout y est inventé : sons de synthèse, sites, dates, écoutes, et positions placées en plein océan
et marquées « inventée ». Le moteur, lui, est le vrai : base au schéma du kit, inventaire, encodage,
entraînement, seuil et décisions passent par les fonctions du dépôt. L'encodeur est un petit graphe
ONNX fabriqué ici (énergie par bande de fréquences) : un dossier de sons s'analyse donc vraiment
dans ces projets, sans rien télécharger. Les qualités mesurées n'ont aucun sens hors de l'exemple.

Quatre projets, pour voir l'application avec des cibles qui n'ont rien en commun :

- « Exemple grenouille » : tous les états d'un point, un point réservé à l'évaluation, le même
  enregistreur à deux endroits, un suivi de six mois, trois modèles ;
- « Exemple coups de feu » : un son rare, un jeu réservé réparti sur huit points ;
- « Exemple pluie et vent » : deux cibles, dont une au modèle qui ne permet pas de conclure ;
- « Exemple en lecture seule » : un projet d'étude, que l'application n'a pas créé.

À côté, `Sons à analyser/` : une carte mémoire par projet, à donner à l'onglet Analyser.

Un processus par projet, car les cibles se lisent à l'import. Un même son de fond sert à plusieurs
enregistrements (liens vers un fichier), pour tenir en une centaine de mégaoctets ; un peu de bruit
ajouté à l'encodage évite que leurs scores soient identiques.
"""

from __future__ import annotations

import argparse
import itertools
import json
import os
import shutil
import sqlite3
import stat
import subprocess
import sys
from collections.abc import Callable, Iterator
from contextlib import closing, contextmanager
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import numpy as np

from kit.core import detecteurs
from kit.naturaliste import preferences
from kit.naturaliste.fichiers import ecrire_json, lire_json

# À changer avec le contenu : les anciens exemples sont alors refaits, et ceux où quelqu'un a
# travaillé gardés à côté.
VERSION = 4
MARQUE = preferences.MARQUE_EXEMPLE
AVANCEMENT = "fabrication.json"
CARTES = "Sons à analyser"
ENCODEUR = "essai"
F_E, DUREE_S, FENETRE_S = 16_000, 12.0, 3.0
DECALAGE_H = -3
AUTEUR = "Exemple"


@dataclass(frozen=True)
class Pose:
    """Un enregistreur à un endroit pendant une période, et ce qu'on y fait."""

    site: str
    micro: str
    debut: str  # AAAA-MM-JJ
    jours: int
    presence: float = 0.0  # part des enregistrements avec la première cible, aux heures favorables
    leurres: float = 0.1  # part des autres enregistrements avec un son qui ressemble
    ecoutes: int = 0  # enregistrements écoutés en entier, avant les modèles
    heures: tuple[int, ...] = tuple(range(24))
    pas_jours: int = 1
    encode: float = 1.0  # part passée par les modèles ; 0 : pas encore analysé
    test: bool = False  # réservé à l'évaluation, par la partition
    seconde: float = 0.0  # part avec la seconde cible
    trompeur: bool = False  # ses leurres sont pris pour la cible : le modèle se trompe
    apres: str = ""  # écoutes faites sur les détections du modèle : confirmer, dementir, douter
    lieu: tuple[float, float] = (0.0, 0.0)  # écart inventé, en degrés, autour d'un point de l'océan


@dataclass(frozen=True)
class Exemple:
    nom: str
    cibles: tuple[dict[str, Any], ...]
    poses: tuple[Pose, ...]
    creneau: Callable[[int], bool]  # heures favorables à la première cible
    origine: tuple[float, float]
    partition: bool = False
    gel_disperse: int = 0  # enregistrements réservés, répartis sur les points écoutés
    cree_par_application: bool = True
    sans_conclusion: tuple[str, ...] = ()  # cibles dont le seuil est rendu inatteignable
    modeles: int = 3
    # Passages au-dessus du seuil pour une détection ; au-delà d'un, un passage seul est un signal
    # isolé, et le seuil se règle par passage.
    passages: int = 1
    carte: Pose = field(default_factory=lambda: Pose("Parcelle Z", "E99", "2026-08-03", 2))


JOUR, NUIT = tuple(range(6, 19)), (*range(18, 24), *range(0, 6))
_QUART = tuple(range(0, 24, 2))

GRENOUILLE = Exemple(
    nom="Exemple grenouille",
    cibles=({
        "espece": "grenouille d'essai", "code": "grenouille", "nom_court": "grenouille d'essai",
        "signal": {"band_hz": [2500, 3500], "note_max_s": 0.2},
        "ecologie": {"peak_hours_local": [[18, 6]]},
    },),
    creneau=lambda h: h in NUIT,
    origine=(2.0, -33.0),
    partition=True,
    poses=(
        Pose("Parcelle A", "E01", "2026-01-10", 7, 0.5, 0.1, 60, lieu=(0.00, 0.00)),
        Pose("Parcelle A", "E02", "2026-01-10", 7, 0.35, 0.1, 60, lieu=(0.02, 0.05)),
        Pose("Parcelle A", "E03", "2026-01-10", 7, 0, 0.15, 60, lieu=(-0.03, 0.03)),
        Pose("Parcelle B", "E04", "2026-01-20", 7, 0.45, 0.1, 60, lieu=(0.10, 0.16)),
        Pose("Parcelle B", "E05", "2026-01-20", 7, 0, 0.2, 60, lieu=(0.13, 0.20)),
        Pose("Parcelle B", "E06", "2026-01-20", 7, 0.4, 0.1, 60, test=True, lieu=(0.07, 0.21)),
        Pose("Parcelle F", "E16", "2026-05-02", 7, 0, 0.1, 40, test=True, lieu=(-0.24, 0.43)),
        # Le même endroit, plus tard : deux points superposés sur la carte.
        Pose("Parcelle B", "E04", "2026-05-12", 6, 0.45, 0.1, lieu=(0.10, 0.16)),
        # Les enregistreurs E01 et E02 ont changé de parcelle.
        Pose("Parcelle C", "E01", "2026-03-03", 7, 0.5, 0.1, lieu=(-0.12, 0.17)),
        Pose("Parcelle C", "E02", "2026-03-03", 7, 0.05, 0.1, lieu=(-0.15, 0.22)),
        Pose("Parcelle C", "E07", "2026-03-03", 7, 0, 0.0, lieu=(-0.10, 0.23)),
        Pose("Parcelle D", "E08", "2026-04-06", 3, 0, 0, lieu=(0.01, 0.34)),
        Pose("Parcelle D", "E09", "2026-04-06", 7, 0.3, 0.1, encode=0, lieu=(0.04, 0.38)),
        Pose("Parcelle D", "E10", "2026-04-06", 7, 0, 0.1, encode=0, lieu=(-0.03, 0.40)),
        Pose("Parcelle E", "E11", "2026-01-08", 172, 0.4, 0.05, 0, (0, 6, 12, 18), 4,
             apres="confirmer", lieu=(0.18, 0.41)),
        Pose("Parcelle E", "E12", "2026-04-20", 7, 0, 0.03, trompeur=True, apres="dementir",
             lieu=(0.21, 0.36)),
        Pose("Parcelle F", "E13", "2026-05-02", 7, 0.3, 0.1, lieu=(-0.17, 0.42)),
        Pose("Parcelle F", "E14", "2026-05-02", 7, 0.02, 0.1, encode=0.4, apres="douter",
             lieu=(-0.20, 0.47)),
    ),
    carte=Pose("Parcelle G", "E15", "2026-08-03", 2, 0.5, 0.1),
)  # fmt: skip

COUPS_DE_FEU = Exemple(
    nom="Exemple coups de feu",
    cibles=({
        "espece": "coup de feu", "code": "coup_de_feu", "nom_court": "coup de feu",
        "signal": {"band_hz": [100, 2000], "note_max_s": 0.4},
    },),
    creneau=lambda h: h in JOUR,
    origine=(-3.0, -28.0),
    gel_disperse=64,
    poses=(
        *(Pose(f"Secteur {s}", f"P{i}", "2026-02-02", 6, p, 0.15, 36, _QUART, lieu=(x, y))
          for i, (s, p, x, y) in enumerate([
              ("nord", 0.5, 0.0, 0.0), ("nord", 0.0, 0.05, 0.06), ("nord", 0.4, 0.09, -0.03),
              ("est", 0.45, -0.02, 0.2), ("est", 0.0, 0.04, 0.25), ("est", 0.5, -0.07, 0.27),
              ("sud", 0.35, -0.16, 0.1), ("sud", 0.0, -0.2, 0.05)], 1)),
        Pose("Secteur ouest", "P9", "2026-02-20", 6, 0.3, 0.1, 0, _QUART, lieu=(-0.05, -0.16)),
        Pose("Secteur ouest", "P10", "2026-02-20", 6, 0.03, 0.1, 0, _QUART, lieu=(0.02, -0.2)),
        Pose("Secteur ouest", "P11", "2026-02-20", 6, 0, 0, 0, _QUART, lieu=(-0.1, -0.24)),
        Pose("Secteur ouest", "P12", "2026-02-20", 6, 0, 0, 0, _QUART, encode=0,
             lieu=(-0.13, -0.18)),
    ),
    carte=Pose("Secteur centre", "P13", "2026-08-03", 2, 0.4, 0.1),
)  # fmt: skip

PLUIE_ET_VENT = Exemple(
    nom="Exemple pluie et vent",
    cibles=(
        {"espece": "pluie", "code": "pluie", "nom_court": "pluie",
         "signal": {"band_hz": [600, 7000], "note_max_s": 5}},
        {"espece": "vent", "code": "vent_fort", "nom_court": "vent fort",
         "signal": {"band_hz": [50, 500], "note_max_s": 5}},
    ),
    creneau=lambda h: 13 <= h < 20,
    origine=(6.0, -38.0),
    sans_conclusion=("vent_fort",),
    modeles=1,
    passages=2,
    poses=(
        *(Pose(f"Station {i}", f"S{i}", "2026-03-10", 6, p, 0.1, 36, _QUART, seconde=v,
               lieu=(x, y))
          for i, (p, v, x, y) in enumerate([
              (0.5, 0.2, 0.0, 0.0), (0.4, 0.0, 0.06, 0.12), (0.0, 0.2, -0.05, 0.15),
              (0.45, 0.2, -0.12, 0.04), (0.0, 0.0, 0.1, 0.27)], 1)),
        Pose("Station 6", "S6", "2026-04-02", 6, 0.4, 0.1, 0, _QUART, seconde=0.1,
             lieu=(-0.03, 0.31)),
        Pose("Station 7", "S7", "2026-04-02", 6, 0, 0, 0, _QUART, lieu=(-0.14, 0.24)),
    ),
    carte=Pose("Station 8", "S8", "2026-08-03", 2, 0.4, 0.1),
)  # fmt: skip

LECTURE_SEULE = replace(
    GRENOUILLE,
    nom="Exemple en lecture seule",
    cree_par_application=False,
    modeles=1,
    poses=tuple(
        replace(p, jours=min(p.jours, 5), heures=_QUART, ecoutes=min(p.ecoutes, 30), apres="")
        for p in GRENOUILLE.poses[:8]
    ),
)
EXEMPLES = (GRENOUILLE, COUPS_DE_FEU, PLUIE_ET_VENT, LECTURE_SEULE)


# --- Sons -----------------------------------------------------------------------------------------


def _bruit(rng: np.random.Generator, niveau: float = 0.012) -> np.ndarray:
    x = rng.normal(0, 1, int(F_E * DUREE_S))
    return niveau * (0.6 * x + np.convolve(x, np.ones(12) / 4, mode="same"))


def _note(x: np.ndarray, t: float, duree: float, f0: float, f1: float, force: float) -> None:
    a, b = int(t * F_E), min(int((t + duree) * F_E), len(x))
    u = np.arange(b - a) / F_E
    phase = 2 * np.pi * (f0 * u + (f1 - f0) * u**2 / (2 * duree))
    x[a:b] += force * np.sin(phase) * np.hanning(b - a)


def _souffle(x: np.ndarray, a: float, b: float, bas: float, haut: float, force: float,
             rng: np.random.Generator) -> None:  # fmt: skip
    """Bruit entre deux fréquences, avec une montée et une descente d'une demi-seconde."""
    i, j = int(a * F_E), int(b * F_E)
    spectre = np.fft.rfft(rng.normal(0, 1, j - i))
    f = np.fft.rfftfreq(j - i, 1 / F_E)
    spectre[(f < bas) | (f > haut)] = 0
    y = np.fft.irfft(spectre, j - i)
    rampe = np.minimum(1, np.minimum(np.arange(j - i), np.arange(j - i)[::-1]) / (0.5 * F_E))
    x[i:j] += force * rampe * y / (y.std() + 1e-9)


def _declic(x: np.ndarray, t: float, bas: float, haut: float, chute: float, force: float,
            rng: np.random.Generator) -> None:  # fmt: skip
    n = int(0.6 * F_E)
    i = int(t * F_E)
    spectre = np.fft.rfft(rng.normal(0, 1, n))
    f = np.fft.rfftfreq(n, 1 / F_E)
    spectre[(f < bas) | (f > haut)] = 0
    y = np.fft.irfft(spectre, n)
    y = y / np.abs(y).max() * np.exp(-np.arange(n) / F_E / chute)
    x[i : i + n] += force * y[: len(x) - i]


def son(genre: str, graine: int) -> tuple[np.ndarray, list[tuple[float, float]]]:
    """Un enregistrement et les moments où la cible s'y entend. `genre` : code d'une cible, ou
    `fond`, ou `leurre_<code>` (un son qui ressemble à la cible), ou `jumeau_<code>` (le même son
    que la cible, venu d'autre chose)."""
    rng = np.random.default_rng(graine)
    x = _bruit(rng, rng.uniform(0.009, 0.016))
    leurre, code = (
        genre.startswith("leurre_"),
        genre.split("_", 1)[-1] if (genre.startswith(("leurre_", "jumeau_"))) else genre,
    )
    force = float(np.exp(rng.normal(-2.2, 0.45)))  # du chant proche au chant à peine audible
    debut = float(rng.uniform(0.5, 6))
    if code == "grenouille":
        fin = min(debut + float(rng.uniform(3, 5.5)), DUREE_S - 0.4)
        f = rng.uniform(3150, 3700) if leurre else rng.uniform(2850, 3050)
        pas = 0.35 if leurre else 0.7
        for t in np.arange(debut, fin - 0.15, pas):
            _note(x, float(t), 0.09 if leurre else 0.15, f * 1.02, f * 0.98, force)
    elif code == "coup_de_feu":
        fin = debut + 1.0
        if leurre:  # une branche qui casse : plus aigu, plus sec
            _declic(x, debut, 900, 5000, 0.03, 1.8 * force, rng)
        else:
            _declic(x, debut, 60, 1800, 0.12, 3 * force, rng)
            _declic(x, debut + 0.25, 60, 700, 0.2, force, rng)  # l'écho
    elif code == "pluie":
        fin = min(debut + float(rng.uniform(5, 8)), DUREE_S - 0.1)
        if leurre:  # des insectes : une bande étroite et continue
            _souffle(x, debut, fin, 4500, 6200, 0.35 * force, rng)
        else:
            _souffle(x, debut, fin, 500, 7000, 0.4 * force, rng)
            for t in rng.uniform(debut, fin - 0.6, 25):
                _declic(x, float(t), 600, 3000, 0.01, 0.8 * force, rng)
    elif code == "vent_fort":
        fin = min(debut + float(rng.uniform(5, 8)), DUREE_S - 0.1)
        _souffle(x, debut, fin, 30, 350, 0.25 * force, rng)
    else:
        return np.clip(x, -1, 1), []
    moments = [] if genre != code else [(round(debut, 2), round(fin, 2))]
    return np.clip(x, -1, 1), moments


# --- Encodeur d'essai -----------------------------------------------------------------------------


def encodeur(poids: Path) -> Path:
    """Paquet ONNX dans `<poids>/encoder/essai/` : la forme d'onde passe par 32 filtres accordés,
    puis on garde, par bande, la moyenne, le maximum et l'écart type du niveau en décibels."""
    import onnx
    from onnx import TensorProto, helper, numpy_helper

    from kit.embedding.encoders.onnx_encoder import EncoderManifest, file_sha256

    dossier = poids / "encoder" / ENCODEUR
    dossier.mkdir(parents=True, exist_ok=True)
    n, bandes = 512, 32
    t = np.arange(n) / F_E
    f = np.geomspace(60, 7600, bandes)[:, None]
    fenetre = np.hanning(n) / n
    filtres = np.concatenate([np.cos(2 * np.pi * f * t), np.sin(2 * np.pi * f * t)]) * fenetre
    constantes = {
        "filtres": filtres[:, None, :].astype(np.float32),
        "forme": np.array([0, 2, bandes, -1], np.int64),
        "axe_un": np.array([1], np.int64), "axe_deux": np.array([2], np.int64),
        "petit": np.array(1e-10, np.float32), "gain": np.array(1.0, np.float32),
    }  # fmt: skip
    n_ = helper.make_node
    noeuds = [
        n_("Unsqueeze", ["waveform", "axe_un"], ["onde"]),
        n_("Conv", ["onde", "filtres"], ["reponse"], strides=[256]),
        n_("Mul", ["reponse", "reponse"], ["carre"]),
        n_("Reshape", ["carre", "forme"], ["paires"]),
        n_("ReduceSum", ["paires", "axe_un"], ["energie"], keepdims=0),
        n_("Add", ["energie", "petit"], ["positive"]),
        n_("Log", ["positive"], ["niveau"]),
        n_("ReduceMean", ["niveau"], ["moyenne"], axes=[2], keepdims=1),
        n_("ReduceMax", ["niveau"], ["maximum"], axes=[2], keepdims=0),
        n_("Sub", ["niveau", "moyenne"], ["ecart"]),
        n_("ReduceL2", ["ecart"], ["etendue"], axes=[2], keepdims=0),
        n_("Squeeze", ["moyenne", "axe_deux"], ["plate"]),
        n_("Concat", ["plate", "maximum", "etendue"], ["embedding"], axis=1),
    ]
    entree = helper.make_tensor_value_info(
        "waveform", TensorProto.FLOAT, ["lot", int(F_E * FENETRE_S)]
    )
    sortie = helper.make_tensor_value_info("embedding", TensorProto.FLOAT, ["lot", 3 * bandes])
    graphe = helper.make_graph(
        noeuds, "essai", [entree], [sortie],
        [numpy_helper.from_array(v, k) for k, v in constantes.items()],
    )  # fmt: skip
    modele = helper.make_model(graphe, opset_imports=[helper.make_opsetid("", 13)])
    modele.ir_version = 8
    onnx.save(modele, str(dossier / "model.onnx"))
    EncoderManifest(
        name=ENCODEUR, version="1", sha256=file_sha256(dossier / "model.onnx"),
        license="fabriqué pour l'exemple", sample_rate=F_E, window_s=FENETRE_S, dim=3 * bandes,
    ).write(dossier)  # fmt: skip
    return dossier


# --- Un projet, dans son propre processus ---------------------------------------------------------


@contextmanager
def _a_la_date(quand: str) -> Iterator[None]:
    """Date ce que le kit écrit : sans cela, tout l'historique de l'exemple serait d'aujourd'hui."""
    import kit.core.db
    import kit.inputs.frozen
    import kit.service

    modules = (kit.core.db, kit.inputs.frozen, kit.service)
    avant = [m.utc_now for m in modules]
    try:
        for m in modules:
            m.utc_now = lambda: f"{quand}T12:00:00Z"
        yield
    finally:
        for m, f in zip(modules, avant, strict=True):
            m.utc_now = f


def _ecrire_yaml(fichier: Path, valeur: dict) -> None:
    import yaml

    texte = yaml.safe_dump(valeur, allow_unicode=True, sort_keys=False)
    fichier.write_text("# Projet d'exemple : tout y est inventé.\n" + texte, encoding="utf-8")


def _reglages(e: Exemple, dossier: Path) -> None:
    _ecrire_yaml(dossier / "cibles.yaml", {"cibles": [dict(c) for c in e.cibles]})
    reglages: dict[str, Any] = {
        "recorder": {"filename_utc_offset_h": DECALAGE_H},
        "qc": {"checks": ["silent"], "exclude": ["silent"]},
        "encoders": {"models": {ENCODEUR: {"backend": "onnx"}}},
        "pipeline": {"encoders": [ENCODEUR]},
        "decision": {"unit": "recording", "max_false_positives": 2},
        "head": {"n_splits": 4, "C_grid": [0.01, 0.1, 1.0]},
        "benchmark": {"n_boot": 200},
    }
    if e.passages > 1:
        reglages["decision"] = {"min_precision": 0.5}
        reglages["aggregate"] = {"min_positive_windows": e.passages}
    if e.partition:
        reglages["plan"] = {"partition_file": "annotations/partition.csv"}
        lignes = ["dataset,site,point,micros,niveau"]
        vus = {(p.site, p.micro): "niveau1" if p.test else "entrainement" for p in e.poses}
        lignes += [f"essai,{s},{s}/{m},{m},{n}" for (s, m), n in vus.items()]
        (dossier / "annotations").mkdir(exist_ok=True)
        texte = "\n".join(lignes) + "\n"
        (dossier / "annotations" / "partition.csv").write_text(texte, encoding="utf-8")
    _ecrire_yaml(dossier / "detecteur.yaml", reglages)
    _ecrire_yaml(
        dossier / "local.yaml",
        {"paths": {"weights": (dossier / "data" / "poids").as_posix()}},
    )


def _instants(pose: Pose) -> list[datetime]:
    premier = datetime.fromisoformat(pose.debut)
    return [premier + timedelta(days=j, hours=h)
            for j in range(0, pose.jours, pose.pas_jours) for h in pose.heures]  # fmt: skip


class _Sons:
    """Une réserve de fichiers par genre de son, posés par lien dans l'arborescence."""

    TAILLES = {"fond": 24, "leurre": 24}

    def __init__(self, reserve: Path, graine: int) -> None:
        self.reserve, self.graine = reserve, graine
        self.faits: dict[tuple[str, int], tuple[Path, list[tuple[float, float]]]] = {}
        reserve.mkdir(parents=True, exist_ok=True)

    def poser(self, genre: str, rang: int, cible: Path) -> list[tuple[float, float]]:
        import soundfile as sf

        rang %= self.TAILLES.get(genre.split("_")[0], 72)
        cle = (genre, rang)
        if cle not in self.faits:
            base = sum(ord(c) for c in genre) * 1000 + self.graine
            x, moments = son(genre, base + rang) if genre != "muet" else (
                np.zeros(int(F_E * DUREE_S)), [])  # fmt: skip
            fichier = self.reserve / f"{genre}_{rang}.flac"
            sf.write(fichier, x.astype(np.float32), F_E, subtype="PCM_16")
            self.faits[cle] = fichier, moments
        fichier, moments = self.faits[cle]
        cible.parent.mkdir(parents=True, exist_ok=True)
        try:
            os.link(fichier, cible)
        except OSError:  # disque sans liens (exFAT)
            shutil.copyfile(fichier, cible)
        return moments


def _genres(e: Exemple, pose: Pose, instants: list[datetime], rng: np.random.Generator) -> list:
    premiere = e.cibles[0]["code"]
    sortie = []
    for t in instants:
        u, v, w = rng.random(3)
        if u < pose.presence * (1.0 if e.creneau(t.hour) else 0.12):
            sortie.append(premiere)
        elif v < pose.seconde:
            sortie.append(e.cibles[1]["code"])
        elif w < pose.leurres:
            sortie.append(f"{'jumeau' if pose.trompeur else 'leurre'}_{premiere}")
        else:
            sortie.append("fond")
    return sortie


def _construire(e: Exemple, racine: Path, dire: Callable[[str], None]) -> None:
    """Le projet `e`, dans un processus dont `KIT_DETECTEUR` est son dossier."""
    from kit.core.config import config_path, load_config
    from kit.core.db import connect
    from kit.embedding.embed import embed_recordings, select_recordings
    from kit.embedding.encoders import get_encoder
    from kit.inputs.frozen import freeze
    from kit.inputs.ingest import ingest_tree
    from kit.naturaliste import entrainement, modeles
    from kit.naturaliste.projet import PREFERENCES, ouvrir
    from kit.service import adopt_head, append_span, score_and_decide, train_and_register

    dossier = racine / e.nom
    cfg = load_config(detecteur=dossier)
    graine = sum(ord(c) for c in e.nom)
    rng = np.random.default_rng(graine)
    encodeur(dossier / "data" / "poids")

    dire("Fabrication des sons")
    sons = _Sons(racine / ".sons" / e.nom, graine)
    verite: dict[str, tuple[str, list[tuple[float, float]], Pose]] = {}
    rangs: dict[str, int] = {}
    brut = config_path(cfg, "raw")
    for pose in e.poses:
        instants = _instants(pose)
        for i, (t, genre) in enumerate(zip(instants, _genres(e, pose, instants, rng), strict=True)):
            if pose.micro.endswith("3") and i in (5, 6):
                genre = "muet"  # écarté par le contrôle des sons
            chemin = f"essai/{pose.site}/{pose.micro}/{pose.micro}_{t:%Y%m%d_%H%M%S}.flac"
            rangs[genre] = rangs.get(genre, -1) + 1
            verite[chemin] = genre, sons.poser(genre, rangs[genre], brut / chemin), pose

    dire("Lecture des fichiers")
    con = connect(config_path(cfg, "db"))
    ingest_tree(con, cfg, hash_file=False)
    identifiants = {c: r for r, c in con.execute("SELECT recording_id, path FROM recordings")}

    dire("Préparation des sons")

    class Bruite:
        """L'encodeur d'essai, avec un peu de bruit : deux enregistrements qui partagent un fichier
        n'auront pas le même score."""

        def __init__(self, interieur: Any) -> None:
            self._interieur = interieur

        def __getattr__(self, nom: str) -> Any:
            return getattr(self._interieur, nom)

        def embed(self, wav: np.ndarray, sr: int) -> np.ndarray:
            x = self._interieur.embed(wav, sr)
            return x + rng.normal(0, 0.22, x.shape).astype(x.dtype)

    a_encoder = set()
    for chemin, (_, _, pose) in verite.items():
        if rng.random() < pose.encode:
            a_encoder.add(identifiants[chemin])
    rec = select_recordings(con, exclude_flags=())
    rapport = embed_recordings(
        con, Bruite(get_encoder(ENCODEUR, cfg)), rec[rec["recording_id"].isin(a_encoder)], brut,
        config_path(cfg, "embeddings"), channel=0, qc_thresholds=cfg["qc"], progress_every=10**6,
    )  # fmt: skip
    stock = rapport.encoder_id

    def ecouter(chemin: str, date: str) -> None:
        """Une écoute entière et juste, comme au poste d'annotation."""
        genre, moments, _ = verite[chemin]
        intervalles = [(a, b, genre) for a, b in moments]
        with _a_la_date(date):
            append_span(con, identifiants[chemin], 0, DUREE_S, intervalles, "background", "plan",
                        annotator=AUTEUR)  # fmt: skip

    dire("Écoutes inventées")
    premier_tour, second_tour, reserves = [], [], []
    for pose in e.poses:
        siens = [c for c, (g, _, p) in verite.items() if p is pose and g != "muet"]
        choisis = list(rng.permutation(siens)[: pose.ecoutes])
        if pose.test:
            reserves += choisis
        else:
            moitie = len(choisis) // 2
            premier_tour += choisis[:moitie]
            second_tour += choisis[moitie:]
    if e.gel_disperse:
        reserves = [str(c) for c in rng.permutation(second_tour)[: e.gel_disperse]]
        second_tour = [c for c in second_tour if c not in set(reserves)]
    for chemin in premier_tour + reserves:
        ecouter(chemin, "2026-05-15")
    if reserves:
        liste = dossier / "data" / "reserve.csv"
        lignes = ["recording_id", *(identifiants[c] for c in reserves)]
        liste.write_text("\n".join(lignes) + "\n", encoding="utf-8")
        with _a_la_date("2026-05-16"):
            freeze(con, cfg, liste, "v1")

    if e.cree_par_application:
        ecrire_json(
            config_path(cfg, "db").with_name("detecteur_naturaliste") / PREFERENCES,
            {"cree_par_application": True},
        )
    projet = ouvrir(dossier)
    codes = [c["code"] for c in e.cibles]
    versions = []

    def modele(date: str, adopter: bool, filtres: dict | None = None) -> None:
        dire(f"Entraînement du modèle {len(versions) + 1}")
        with _a_la_date(date):
            fait = train_and_register(con, stock, cfg)
            versions.append(fait.version)
            if not projet.lecture_seule:  # comme `entrainement._apprendre`
                for m in (m for code in codes for m in modeles.lister(projet, code)):
                    if m.version == fait.version:
                        entrainement.mesurer_a_l_entrainement(con, projet, m)
            for code in e.sans_conclusion:
                _sans_seuil(con, fait.version, code)
            if adopter:
                for code in codes:
                    adopt_head(con, stock, fait.version, "exemple", {}, target=code, cfg=cfg)
            score_and_decide(con, stock, cfg, fait.version, filters=filtres)

    if e.modeles > 1:
        modele("2026-05-20", True)
    for chemin in second_tour:
        ecouter(chemin, "2026-06-10")
    modele("2026-06-12", True)

    dire("Vérification des détections")
    for pose in e.poses:
        if pose.apres:
            _verifier(con, append_span, stock, versions[-1], codes[0], pose, verite, identifiants)
    if e.modeles > 2:  # entraîné, comparable, pas en service, et pas encore passé partout
        modele("2026-07-02", False, {"site": sorted({p.site for p in e.poses})[:3]})

    _positions(e, config_path(cfg, "db").with_name("detecteur_naturaliste"))
    con.close()
    dire("Une carte mémoire à analyser")
    _carte_memoire(e, racine, dossier, sons, verite, rng)
    ecrire_json(dossier / MARQUE, {"version": VERSION})


def _sans_seuil(con: Any, version: str, code: str) -> None:
    """Rend le seuil d'un modèle inatteignable, ce que l'entraînement fait quand aucun seuil ne
    tient les fausses alertes demandées."""
    for rid, texte in con.execute(
        "SELECT model_id, params_json FROM models WHERE kind = 'head' AND version = ?", (version,)
    ).fetchall():
        p = json.loads(texte)
        if p.get("target") == code:
            p["threshold"] = float("inf")
            p["decision"]["status"] = p["threshold_status"] = "unreachable"
            con.execute("UPDATE models SET params_json = ? WHERE model_id = ?",
                        (json.dumps(p), rid))  # fmt: skip
    con.commit()


def _verifier(con: Any, append_span: Callable, stock: str, version: str, code: str, pose: Pose,
              verite: dict, identifiants: dict[str, str]) -> None:  # fmt: skip
    """Des écoutes rapides sur les passages que le modèle signale, comme le fera l'application :
    « Entendu » (le passage, le reste incertain), « Rien », ou « Pas sûr »."""
    from kit.inputs.labels import TARGET_CODES, target_part

    siens = {identifiants[c]: v for c, v in verite.items() if v[2] is pose}
    tete = f"{stock}:head:{version}{target_part(code)}"
    signales = con.execute(
        "SELECT d.recording_id, MAX(s.score), w.offset_s FROM decisions d "
        "JOIN windows w USING (recording_id) JOIN scores s USING (window_id) "
        "WHERE d.head_version = ? AND d.encoder_id = ? AND d.status = 'positive' "
        "AND s.model_id = ? GROUP BY d.recording_id ORDER BY 2 DESC",
        (version, stock, tete),
    ).fetchall()
    signales = [s for s in signales if s[0] in siens]
    if pose.apres == "douter" and not signales:
        signales = [(next(iter(siens)), 0.0, 3.0)]
    combien = {"confirmer": 6, "dementir": len(signales), "douter": 1}[pose.apres]
    for rid, _, decalage in signales[:combien]:
        genre, moments, _ = siens[rid]
        a, b = max(0.0, decalage - 5), min(DUREE_S, decalage + 8)
        vus = [(max(a, m), min(b, n)) for m, n in moments if n > a and m < b]
        # Comme `ecoute._lignes` : le reste du passage est sans les autres cibles.
        autres = [c for c in TARGET_CODES if c != code]
        reste, cherchees = ("background", {"targets": autres}) if autres else ("uncertain", None)
        with _a_la_date("2026-06-20"):
            if pose.apres == "douter":
                append_span(con, rid, a, b, [(a, b, f"{code}_uncertain")], reste,
                            "positive_mining", conditions=cherchees, annotator=AUTEUR)  # fmt: skip
            elif genre == code and vus:
                append_span(con, rid, a, b, [(m, n, code) for m, n in vus], reste,
                            "positive_mining", conditions=cherchees, annotator=AUTEUR)  # fmt: skip
            else:
                append_span(con, rid, a, b, [], "background", "positive_mining",
                            annotator=AUTEUR)  # fmt: skip


def _positions(e: Exemple, a_cote: Path) -> None:
    """Des positions en plein océan, marquées « inventée ». Le projet en lecture seule n'en a pas :
    il montre l'écran d'un projet sans position."""
    if not e.cree_par_application:
        return
    lignes = ["jeu,site,enregistreur,debut,fin,latitude,longitude,origine"]
    for p in e.poses:
        debut = datetime.fromisoformat(p.debut)
        fin = debut + timedelta(days=p.jours - 1)
        lat, lon = e.origine[0] + p.lieu[0], e.origine[1] + p.lieu[1]
        lignes.append(f"essai,{p.site},{p.micro},{debut:%Y-%m-%d},{fin:%Y-%m-%d},"
                      f"{lat:.4f},{lon:.4f},inventée")  # fmt: skip
    a_cote.mkdir(parents=True, exist_ok=True)
    (a_cote / "positions.csv").write_text("\n".join(lignes) + "\n", encoding="utf-8")


def _carte_memoire(e: Exemple, racine: Path, dossier: Path, sons: _Sons, verite: dict,
                   rng: np.random.Generator) -> None:  # fmt: skip
    """Un dossier à analyser : des enregistrements neufs, quelques-uns déjà connus du projet, un
    fichier abîmé. Une carte déjà là est complétée, jamais effacée ni réécrite : la personne a pu y
    mettre des sons, et un ancien exemple gardé lit encore les siens."""
    carte = racine / CARTES / e.nom
    instants = _instants(e.carte)
    for i, (t, genre) in enumerate(zip(instants, _genres(e, e.carte, instants, rng), strict=True)):
        nom = f"{e.carte.micro}_{t:%Y%m%d_%H%M%S}.flac"
        cible = carte / e.carte.site / e.carte.micro / nom
        if not cible.exists():
            sons.poser(genre, 1000 + i, cible)
    for chemin in list(verite)[:12]:
        cible = carte / Path(chemin).relative_to("essai")
        cible.parent.mkdir(parents=True, exist_ok=True)
        if not cible.exists():
            shutil.copyfile(dossier / "audio" / chemin, cible)
    abime = carte / e.carte.site / e.carte.micro / f"{e.carte.micro}_20260805_000000.flac"
    if not abime.exists():
        abime.write_bytes(b"fichier coupe")


# --- Tous les projets -----------------------------------------------------------------------------


def pret(racine: Path, nom: str) -> bool:
    return lire_json(racine / nom / MARQUE).get("version") == VERSION


def tout_pret(racine: Path) -> bool:
    return all(pret(racine, e.nom) for e in EXEMPLES)


def gardes(racine: Path) -> list[str]:
    """Les anciens exemples mis de côté par la dernière fabrication, tant que personne ne l'a lu :
    dans le fichier et non dans la session, qu'une page rechargée perd."""
    return lire_json(racine / AVANCEMENT).get("gardes") or []


def _travail_ajoute(dossier: Path) -> bool:
    """Quelqu'un a-t-il changé cet exemple depuis sa fabrication ? Sa marque est écrite en dernier :
    tout fichier plus récent, ou tout dossier de sons relié, vient d'ailleurs. Les scores rangés
    pour la carte ne comptent pas : ouvrir l'exemple suffit à les écrire. Dans le doute, oui."""
    marque = dossier / MARQUE
    if not marque.is_file():  # resté à moitié : seules les écoutes disent de qui elles sont
        base = dossier / "data" / "db" / "detecteur.sqlite"
        if not base.is_file():
            return False
        try:
            with closing(sqlite3.connect(f"{base.as_uri()}?mode=ro", uri=True)) as con:
                return con.execute("SELECT 1 FROM spans WHERE annotator IS NOT ? LIMIT 1",
                                   (AUTEUR,)).fetchone() is not None  # fmt: skip
        except sqlite3.Error:
            return True
    limite = marque.stat().st_mtime + 2  # exFAT date à deux secondes près
    for racine, dossiers, noms in os.walk(dossier):
        ici = Path(racine)
        dossiers[:] = [d for d in dossiers if d != "agregats"]
        if any(_est_un_lien(ici / d) for d in dossiers):
            return True
        for nom in noms:
            fichier = ici / nom
            if not nom.endswith(("-shm", "-wal")) or fichier.stat().st_size:
                if fichier.stat().st_mtime > limite:
                    return True
    # Un son copié à la main garde sa date : c'est son dossier qui change.
    return any(d.stat().st_mtime > limite for d in (dossier / "audio").rglob("*") if d.is_dir())


def _est_un_lien(chemin: Path) -> bool:
    """Un lien de dossier, jonction de Windows comprise."""
    try:
        os.readlink(chemin)
    except OSError:
        return False
    return True


def _mettre_de_cote(dossier: Path) -> Path:
    """« Exemple grenouille (ancien) » : le même projet, qui s'ouvre et s'analyse toujours."""
    from kit.core.config import read_yaml

    rangs = itertools.chain([""], (f" {i}" for i in itertools.count(2)))
    libres = (dossier.with_name(f"{dossier.name} (ancien{rang})") for rang in rangs)
    garde = next(d for d in libres if not d.exists())
    dossier.rename(garde)
    local = garde / "local.yaml"
    reglages = read_yaml(local) if local.is_file() else {}
    if (reglages.get("paths") or {}).get("weights") == (dossier / "data" / "poids").as_posix():
        reglages["paths"]["weights"] = (garde / "data" / "poids").as_posix()
        _ecrire_yaml(local, reglages)
    return garde


def _effacer(racine: Path, nom: str) -> Path | None:
    """Libère la place d'un exemple périmé ou resté à moitié : jamais un dossier que ce module n'a
    pas créé (sa marque, ou la première ligne de ses réglages). Un exemple où quelqu'un a travaillé
    n'est pas effacé, mais mis de côté : rend alors son nouveau dossier."""
    dossier = racine / nom
    if not dossier.exists():
        return None
    reglages = dossier / "cibles.yaml"
    a_nous = (dossier / MARQUE).is_file() or not any(dossier.iterdir()) or (
        reglages.is_file()
        and reglages.read_text(encoding="utf-8").startswith("# Projet d'exemple")
    )  # fmt: skip
    if not a_nous:
        raise SystemExit(f"Erreur : {dossier} existe et n'est pas un exemple de l'application")
    if _travail_ajoute(dossier):
        return _mettre_de_cote(dossier)

    def liberer(retirer: Callable[[str], Any], chemin: str, erreur: tuple) -> None:
        """Le kit gèle un jeu d'évaluation en lecture seule : Windows refuse alors de l'effacer."""
        if os.path.islink(chemin) or not os.path.isfile(chemin):
            raise erreur[1]
        os.chmod(chemin, stat.S_IWRITE | stat.S_IREAD)
        retirer(chemin)

    shutil.rmtree(dossier, onerror=liberer)
    return None


def etapes(e: Exemple) -> int:
    """Combien de fois `_construire` dit où il en est : six étapes, et une par modèle."""
    return 6 + e.modeles


def fabriquer(racine: Path, noms: list[str] | None = None) -> None:
    """Fabrique ce qui manque sous `racine`, un processus par projet, et tient `fabrication.json` à
    jour : `{"fait", "total", "projet", "etape", "erreur", "pid", "gardes"}`, en étapes. `gardes` :
    les anciens exemples mis de côté, par leur nom."""
    racine = Path(racine).resolve()
    if racine.is_relative_to(detecteurs.PROJECT_ROOT):
        raise SystemExit(f"Erreur : {racine} est dans le dépôt, choisir un autre dossier")
    voulus = [e for e in EXEMPLES if noms is None or e.nom in noms]
    racine.mkdir(parents=True, exist_ok=True)
    # Les sons d'une fabrication coupée sont aussi, par lien, ceux d'exemples finis : les refaire
    # sur place les changerait.
    shutil.rmtree(racine / ".sons", ignore_errors=True)
    anciens = gardes(racine)  # d'une fabrication arrêtée, dont personne n'a lu le message
    env = {**os.environ, "PYTHONIOENCODING": "utf-8", "OMP_NUM_THREADS": "2"}
    total = sum(map(etapes, voulus))
    for i, e in enumerate(voulus):
        etat = {
            "fait": sum(map(etapes, voulus[:i])),
            "total": total,
            "projet": e.nom,
            "etape": "",
            "erreur": None,
            "pid": os.getpid(),
            "gardes": anciens,
        }
        ecrire_json(racine / AVANCEMENT, etat)
        if pret(racine, e.nom):
            continue
        try:
            if garde := _effacer(racine, e.nom):
                anciens.append(preferences.nom_affiche(garde))
                ecrire_json(racine / AVANCEMENT, etat)
            (racine / e.nom).mkdir()
            _reglages(e, racine / e.nom)
        except (OSError, SystemExit) as erreur:  # la page n'a que ce fichier pour le dire
            ecrire_json(racine / AVANCEMENT, {**etat, "erreur": str(erreur)})
            raise SystemExit(f"Erreur : {e.nom}\n{erreur}") from erreur
        fait = subprocess.run(
            [sys.executable, "-X", "utf8", "-m", "kit.naturaliste.demo", str(racine), "--un",
             e.nom],
            cwd=detecteurs.PROJECT_ROOT, capture_output=True, text=True, encoding="utf-8",
            errors="replace", env={**env, detecteurs.ENV_VAR: str(racine / e.nom)}, check=False,
        )  # fmt: skip
        if fait.returncode:
            ecrire_json(racine / AVANCEMENT, {**etat, "erreur": fait.stderr[-4000:]})
            raise SystemExit(f"Erreur : {e.nom}\n{fait.stderr[-4000:]}")
    shutil.rmtree(racine / ".sons", ignore_errors=True)
    ecrire_json(racine / AVANCEMENT,
                {"fait": total, "total": total, "projet": "", "etape": "",
                 "erreur": None, "gardes": anciens})  # fmt: skip


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("dossier", type=Path)
    parser.add_argument("--projet", action="append", help="un seul exemple, par son nom")
    parser.add_argument("--un", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.un:
        racine = args.dossier.resolve()
        etat, dites = lire_json(racine / AVANCEMENT), itertools.count()
        exemple = next(e for e in EXEMPLES if e.nom == args.un)

        def dire(etape: str) -> None:
            ecrire_json(racine / AVANCEMENT, {
                **etat, "etape": etape, "fait": (etat.get("fait") or 0) + next(dites),
            })  # fmt: skip

        _construire(exemple, racine, dire)
        return
    fabriquer(args.dossier, args.projet)
    print(f"Exemples prêts dans {args.dossier.resolve()}")


if __name__ == "__main__":
    main()
