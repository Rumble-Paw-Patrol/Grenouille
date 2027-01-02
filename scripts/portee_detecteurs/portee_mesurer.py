"""Filtrer les sons publics comme le ferait la forêt, les mélanger aux fonds, noter avec Perch 2.0.

    uv run --no-sync python scripts/portee_detecteurs/portee_mesurer.py tirs
    uv run --no-sync python scripts/portee_detecteurs/portee_mesurer.py kwata

`--conditions N` s'arrête après N conditions nouvelles. Un fichier par condition dans
`rapports/swarm-janvier/portee-detecteurs/melanges/` : une condition faite n'est pas refaite.
Entrées lues seulement : sorties de `injection_fond_guyane` et poids de Perch.
"""

from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path

os.environ.setdefault("KIT_DETECTEUR", "Blanci")  # lu à l'import de kit ; ne sert qu'aux poids
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "injection_fond_guyane"))

import inj_commun as I  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import portee_modele as M  # noqa: E402

SORTIE = I.ROOT / "rapports" / "swarm-janvier" / "portee-detecteurs"
CASES = {
    "tirs": [(0, 40)] + [(k, r) for k in (8, 16, 32, 48, 64) for r in (0, 10, 20, 30, 40)],
    "kwata": [(k, r) for k in (4, 12) for r in (0, 10, 20, 30)],
}
PAR_JEU = {"tirs": 40, "kwata": 35}


def couples(quoi: str) -> pd.DataFrame:
    """Lignes du plan de l'étude précédente gardées ici ; `rang` est leur place dans les fichiers
    déjà encodés de leur jeu. Les fonds sont les mêmes pour tous les jeux."""
    p = pd.read_parquet(I.SORTIE / f"plan_{quoi}.parquet")
    p["rang"] = p.groupby("jeu").cumcount()
    role = pd.read_parquet(I.SORTIE / "melanges.parquet")["role"].to_numpy()
    fonds = np.unique(p["fond"][role[p["fond"]] == "ecoute"])
    choix = np.random.default_rng(I.GRAINE + 7).permutation(fonds)[: PAR_JEU[quoi]]
    return p[p["fond"].isin(choix)].reset_index(drop=True)


def main(quoi: str, limite: int) -> None:
    genre = "tir" if quoi == "tirs" else "cri"
    p = couples(quoi)
    I.ecrire(SORTIE / f"couples_{quoi}.parquet", p)
    with np.load(I.SORTIE / f"cibles_{quoi}.npz") as z:
        sons = z["x"]
    with np.load(I.SORTIE / "fonds_audio.npz") as z:
        fonds = z["x"]
    c = round(I.CONTEXTE_S * I.SR)
    e_fond = {i: I.energie_fond(fonds[i][c:], I.SR, genre) for i in p["fond"].unique()}
    calcul, faites = I.session_perch(), 0
    for k, r in CASES[quoi]:
        f = SORTIE / "melanges" / f"{quoi}_k{k}_r{r}.npz"
        if f.exists() or faites >= limite:
            continue
        t0, z, borne = time.time(), [], []
        for u in p.itertuples():
            cible = M.filtrer(sons[u.cible], I.SR, k) if k else sons[u.cible]
            gain = I.gain_pour(r, I.energie_cible(cible, I.SR, genre), e_fond[u.fond])
            y, b = I.melanger(fonds[u.fond], cible, gain, c + round(u.debut_s * I.SR))
            z.append(calcul(y[None, c:])[1][0])
            borne.append(b)
        z = np.stack(z)
        s = z[:, 0] if genre == "tir" else z[:, 1:].max(axis=1)
        I.ecrire(f, {"score": s, "borne": np.array(borne)})
        faites += 1
        print(f"{f.stem} : {len(s)} fenêtres en {time.time() - t0:.0f} s", flush=True)


if __name__ == "__main__":
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument("quoi", choices=("tirs", "kwata"))
    a.add_argument("--conditions", type=int, default=99)
    o = a.parse_args()
    main(o.quoi, o.conditions)
