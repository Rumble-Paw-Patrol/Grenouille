"""Les espèces sans annotation sont-elles dans les classes des encodeurs ? Listes locales seulement.

    uv run --no-sync python scripts/grenouilles_sans_annotation/classes_encodeurs.py \
        --poids C:/Users/<vous>/models_pc

Une classe présente veut dire que l'encodeur a vu des sons rangés sous ce nom, pas qu'il reconnaît
l'espèce en forêt. BirdNET 3.0.1 : les poids locaux (11 725 sorties) ne portent pas leurs noms ; la
liste lue est celle de sa préversion 3.1 (11 560 classes), un indice et non une réponse.
"""

from __future__ import annotations

import argparse
from importlib.util import find_spec
from pathlib import Path

GENRES = ("Anomaloglossus", "Pristimantis")
CIBLES = ("Anomaloglossus surinamensis", "Anomaloglossus degranvillei", "Anomaloglossus dewynteri",
          "Pristimantis espedeus", "Anomaloglossus blanci")  # fmt: skip


def noms(chemin: Path) -> list[str]:
    """Noms scientifiques d'une liste de classes : Perch (un par ligne), BirdNET 2.4
    (« nom_nom courant »), BirdNET 3 (CSV à points-virgules, colonne `sci_name`, à défaut la 3e)."""
    lignes = chemin.read_text(encoding="utf-8-sig").splitlines()
    if chemin.suffix == ".csv":
        entete = lignes[0].split(";")
        i = entete.index("sci_name") if "sci_name" in entete else 2
        return [x.split(";")[i].strip() for x in lignes[1:] if x.strip()]
    return [x.split("_")[0].strip() for x in lignes if x.strip()]


def bilan(liste: list[str]) -> dict:
    """Cibles présentes, autres espèces des mêmes genres, nombre de classes."""
    return {
        "classes": len(liste),
        "cibles": {c: c in set(liste) for c in CIBLES},
        "autres": sorted(x for x in set(liste) if x.split(" ")[0] in GENRES and x not in CIBLES),
    }


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--poids", type=Path, required=True, help="dossier des poids des encodeurs")
    a = p.parse_args(argv)
    bac = Path(find_spec("bacpipe").origin).parent / "model_pipelines" / "model_specific_utils"
    listes = {
        "Perch 2.0": a.poids / "bacpipe" / "perch_v2" / "labels.txt",
        "BirdNET 2.4": bac / "birdnet" / "BirdNET_GLOBAL_6K_V2.4_Labels_en_uk.txt",
        "BirdNET 3.0, préversion 3.1 (pas la 3.0.1)": bac / "birdnet_v3"
        / "BirdNET+_V3.0-preview3.1_Global_11K_Labels.csv",
    }  # fmt: skip
    for nom, chemin in listes.items():
        b = bilan(noms(chemin))
        print(f"{nom} : {b['classes']} classes")
        print(
            "  cibles :", ", ".join(f"{c} {'OUI' if v else 'non'}" for c, v in b["cibles"].items())
        )
        print("  mêmes genres :", ", ".join(b["autres"]) or "aucune")


if __name__ == "__main__":
    main()
