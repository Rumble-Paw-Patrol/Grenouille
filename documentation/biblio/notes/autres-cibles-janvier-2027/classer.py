"""Classement des cibles suivantes : applique `regle-de-classement.md` à `points.csv`.

Sans argument : écrit le classement de base, les quatre premières cibles quand les poids changent,
le classement quand « bateau » compte comme une classe de la pirogue, puis, pour chaque cible,
combien de fois elle est dans les trois premières quand un seul point change d'une unité.
"""

from __future__ import annotations

import csv
from pathlib import Path

CRITERES = ("utilite", "sons", "classe", "facilite", "preuve", "ecoute")
DEPARTAGE = ("utilite", "sons", "preuve")
PIROGUE = "moteur de pirogue"
POIDS = {"utilite": 3, **dict.fromkeys(CRITERES[1:], 1)}


def lire(chemin: Path) -> list[dict]:
    with open(chemin, encoding="utf-8") as f:
        lignes = list(csv.DictReader(f))
    return [{"cible": r["cible"], **{c: int(r[c]) for c in CRITERES}} for r in lignes]


def total(ligne: dict, poids: dict[str, int]) -> int:
    return sum(p * ligne[c] for c, p in poids.items())


def classer(lignes: list[dict], poids: dict[str, int]) -> list[tuple[int, str]]:
    def cle(ligne: dict) -> tuple[int, ...]:
        return (-total(ligne, poids), *(-ligne[c] for c in DEPARTAGE if poids[c]))

    return [(total(x, poids), x["cible"]) for x in sorted(lignes, key=cle)]


def modifier(lignes: list[dict], cible: str, **points: int) -> list[dict]:
    """Copie des lignes où la cible reçoit d'autres points."""
    if cible not in {x["cible"] for x in lignes}:
        raise ValueError(f"cible absente de points.csv : {cible}")
    return [{**x, **points} if x["cible"] == cible else x for x in lignes]


def un_point_change(lignes: list[dict]) -> list[set[str]]:
    """Les trois premières cibles pour chaque point augmenté ou baissé d'une unité, entre 0 et 3."""
    return [
        {cible for _, cible in classer(modifier(lignes, x["cible"], **{c: x[c] + pas}), POIDS)[:3]}
        for x in lignes
        for c in CRITERES
        for pas in (-1, 1)
        if 0 <= x[c] + pas <= 3
    ]


def main() -> None:
    lignes = lire(Path(__file__).with_name("points.csv"))
    for rang, (points, cible) in enumerate(classer(lignes, POIDS), 1):
        print(rang, points, cible)
    controles = {f"poids de l'utilité : {n}": {**POIDS, "utilite": n} for n in (1, 2)}
    controles |= {f"sans {c}": {**POIDS, c: 0} for c in CRITERES}
    for nom, poids in controles.items():
        print(f"{nom} : " + " ; ".join(f"{c} ({p})" for p, c in classer(lignes, poids)[:4]))
    for classe, ecoute in ((1, 2), (3, 2), (3, 3)):
        essai = classer(modifier(lignes, PIROGUE, classe=classe, ecoute=ecoute), POIDS)[:4]
        print(
            f"pirogue, classe {classe} et écoute {ecoute} : "
            + " ; ".join(f"{c} ({p})" for p, c in essai)
        )
    cas = un_point_change(lignes)
    for x in lignes:
        print(f"un point changé, {x['cible']} : {sum(x['cible'] in t for t in cas)} sur {len(cas)}")


if __name__ == "__main__":
    main()
