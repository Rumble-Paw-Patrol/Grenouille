"""Garde une seule diapo d'une présentation, pour la coller dans une autre.

    uv run --with python-pptx python documentation/prez/scripts/presentation_10/extraire_diapo.py \
        <entrée.pptx> <sortie.pptx> "<début du titre>"

La diapo gardée est la première dont un texte commence par le titre donné. Les autres sont
retirées (leur relation aussi, pour qu'elles ne soient pas écrites dans le fichier).
"""

from __future__ import annotations

import sys

from pptx import Presentation


def main(entree: str, sortie: str, titre: str) -> int:
    prs = Presentation(entree)
    ids = list(prs.slides._sldIdLst)
    garde = None
    for sld_id, slide in zip(ids, prs.slides, strict=True):
        textes = [sh.text_frame.text for sh in slide.shapes if sh.has_text_frame]
        if garde is None and any(t.replace(" ", " ").startswith(titre) for t in textes):
            garde = sld_id
    if garde is None:
        print(f"aucune diapo dont un texte commence par « {titre} »")
        return 1
    for sld_id in ids:
        if sld_id is not garde:
            prs.part.drop_rel(sld_id.rId)
            prs.slides._sldIdLst.remove(sld_id)
    prs.save(sortie)
    print(f"{sortie} : {len(prs.slides)} diapo")
    return 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:4]))
