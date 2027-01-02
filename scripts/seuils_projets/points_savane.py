"""Les vrais points d'écoute du jeu Savane : deux séances de tir et trois dates d'orage.

La base en garde 18, une arme à une distance ou un fichier d'orage. Mais les trois armes ont été
tirées dans le même enregistrement, pris à 10 et 50 m, puis à 150 et 350 m, et plusieurs fichiers
d'orage sont de la même nuit (scripts/signal_tirs/PROTOCOLE.md, 2 janvier 2027 ; décision n° 336).
Tirer avec remise les 18 noms compte donc plusieurs fois les mêmes coups : l'intervalle est trop
étroit. Ces cinq points se tirent entiers, même s'ils sont moins de cinq dans une classe : tirer
les fichiers un à un serait pire. La savane seule n'a pas d'intervalle honnête.
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

_INJECTION = Path(__file__).resolve().parents[1] / "injection_fond_guyane"


def en_savane(points) -> np.ndarray:
    """Vrai pour un point écrit « savane/<site>/<micro> »."""
    return pd.Series(np.asarray(points)).astype(str).str.startswith("savane/").to_numpy()


def vrais_points(points) -> np.ndarray:
    """Les mêmes points, ceux de la savane ramenés à leurs cinq vrais points. Lit les noms de la
    base (« AR10m », « orage-firstthundernight23octcloth ») et ceux des corrections (« tirs-pres »,
    « orage-23oct »). Un nom inconnu arrête : il passerait sinon pour un point de plus."""
    p = pd.Series(np.asarray(points)).astype(str)
    ici = en_savane(p)
    if not ici.any():
        return p.to_numpy()
    if str(_INJECTION) not in sys.path:
        sys.path.append(str(_INJECTION))
    from inj_analyser import unites_de_tirage

    nom = p[ici].str.split("/").str[1]
    date = nom.str.extract(r"^orage-.*?(\d+oct)")[0]
    tir = nom.str.extract(r"^(?P<arme>.+?)-?(?P<metres>\d+)m$")
    loin = pd.to_numeric(tir["metres"]).ge(100).map({True: "loin", False: "pres"})
    seance = ("seance/" + tir["arme"] + "/" + loin).where(
        tir["arme"].notna(), nom.where(nom.isin(["tirs-pres", "tirs-loin"]))
        .str.replace("tirs-", "seance/", regex=False))  # fmt: skip
    vrai = ("orage/" + date).where(date.notna(), unites_de_tirage(seance))
    if vrai.isna().any():
        raise ValueError(f"point de savane inconnu : {sorted(nom[vrai.isna()].unique())}")
    p[ici] = "savane/" + vrai
    return p.to_numpy()
