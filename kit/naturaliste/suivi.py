"""Où en est l'analyse d'un dossier, pour le bandeau et pour l'onglet Analyser.

Le calcul est un processus détaché (`kit.application.calculs`), dans le dossier de verrou de
l'application de travail : un seul calcul à la fois par projet, quelle que soit l'application. Il
écrit `avancement.json` dans le dossier de son analyse, dont le chemin est rangé avec le calcul
(`extra["analyse"]`). Ce module ne fait que lire.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from pathlib import Path

from kit.application import calculs
from kit.application.donnees import jobs_folder
from kit.naturaliste.fichiers import ecrire_json, lire_json
from kit.naturaliste.projet import Projet

AVANCEMENT = "avancement.json"  # {"etape", "fait", "total", "reste_s"}
ENTRAINEMENT = "entrainement"  # le genre des calculs d'`entrainement.py`, qui tient le même verrou
ETAPES = ("preparation", "demarrage", "encodage", "scores", "resume")


@dataclass(frozen=True)
class Suivi:
    etat: str  # calculs.RUNNING, DONE, FAILED, STOPPED, LOST
    titre: str
    dossier: Path | None  # dossier de l'analyse ; None : calcul lancé par l'autre application
    etape: str | None
    fait: int
    total: int
    reste_s: float | None
    journal: Path

    @property
    def en_cours(self) -> bool:
        return self.etat == calculs.RUNNING

    @property
    def pourcent(self) -> int | None:
        """Part faite, None tant que le total n'est pas connu ou hors de l'encodage."""
        if not self.total or self.etape != "encodage":
            return None
        return min(99, int(100 * self.fait / self.total))


def lire(projet: Projet) -> Suivi | None:
    """La dernière analyse du projet, en cours ou finie ; None s'il n'y en a jamais eu."""
    dossier_calculs = jobs_folder(projet.cfg)
    if not (dossier_calculs / f"{calculs.CALCUL}.json").is_file():
        return None
    calcul = calculs.status(dossier_calculs)
    if calcul is None:
        return None
    if calcul.state == calculs.RUNNING:
        # Une analyse coupée net paraît tourner quand un entraînement tient le verrou à sa place.
        autre = calculs.status(dossier_calculs, ENTRAINEMENT)
        if autre is not None and autre.state == calculs.RUNNING:
            calcul = replace(calcul, state=calculs.LOST)
    dossier = Path(calcul.extra["analyse"]) if calcul.extra.get("analyse") else None
    a = lire_json(dossier / AVANCEMENT) if dossier else {}
    return Suivi(
        calcul.state, calcul.title, dossier, a.get("etape"), int(a.get("fait") or 0),
        int(a.get("total") or 0), a.get("reste_s"), calcul.log,
    )  # fmt: skip


def ecrire_avancement(
    dossier: Path, etape: str, fait: int = 0, total: int = 0, reste_s: float | None = None
) -> None:
    """Appelé par le processus de calcul seul."""
    ecrire_json(
        dossier / AVANCEMENT, {"etape": etape, "fait": fait, "total": total, "reste_s": reste_s}
    )
