"""Les erreurs prévues : ce qui s'est passé, puis quoi faire. `app.py` les affiche telles quelles.

N'importe rien du kit : le superviseur et la page sans projet s'en servent aussi.
"""

from __future__ import annotations


class ErreurClaire(Exception):
    """Une erreur attendue. `quoi`, `que_faire` : deux phrases pour l'écran ; `detail` : ce qu'une
    personne qui dépanne voudra lire, replié sous « Détail à transmettre »."""

    def __init__(self, quoi: str, que_faire: str = "", detail: str = "") -> None:
        super().__init__(" ".join(filter(None, (quoi, que_faire))))
        self.quoi, self.que_faire, self.detail = quoi, que_faire, detail


class ProjetEnLectureSeule(ErreurClaire):
    """Levée par toute fonction qui écrirait dans un projet en lecture seule. Un écran ne la
    montre jamais en usage normal : il retire ses boutons d'écriture (`Projet.lecture_seule`)."""

    def __init__(self) -> None:
        super().__init__(
            "Ce projet est ouvert en lecture seule.", "Vous pouvez tout consulter ; rien n'est "
            "enregistré."
        )  # fmt: skip


class EnregistrementReserve(ErreurClaire):
    """Levée quand on demande le son ou les scores d'un enregistrement réservé à l'évaluation."""

    def __init__(self) -> None:
        super().__init__(
            "Cet enregistrement sert à évaluer le modèle.",
            "Ni son score ni son contenu ne sont montrés.",
        )
