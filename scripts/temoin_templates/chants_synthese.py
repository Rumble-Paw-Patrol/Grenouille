"""Un template tiré d'une note d'un seul chant fabriqué retrouve-t-il l'espèce ailleurs ?

    uv run --no-sync python scripts/temoin_templates/chants_synthese.py      (reprise par espèce)

ESSAI DE RÉGLAGE SUR SONS DE SYNTHÈSE, PAS UNE MESURE DE DÉTECTION : chants de
`scripts/grenouilles_sans_annotation/chants.py`, bruit parfaitement régulier. Règles : PROTOCOLE.md.
Sortie : `chants_<espèce>.csv` (une ligne par son, template et variante) dans
rapports/swarm-janvier/temoin-templates/, puis le résumé `chants_resume.csv`.
"""

from __future__ import annotations

import sys
import time
import zlib
from pathlib import Path

import mesure  # noqa: F401  (pose les chemins des autres scripts)

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "grenouilles_sans_annotation"))

# isort: split
import numpy as np
import pandas as pd
import temoin as T
from chants import ESPECES, SR, enregistrement
from mesure import GRAINE, SORTIE

CIBLES = ("surinamensis", "degranvillei", "dewynteri", "espedeus", "blanci")
TEMPLATES, CHANTS, BRUITS = 10, 20, 200
ECARTS, NIVEAUX = (-6.0, -3.0, 0.0, 3.0, 6.0), (-5.0, 0.0, 5.0, 10.0, 15.0, 20.0, 30.0)
ETIREMENTS = (0.81, 1.0, 1.23)
MARGE_S = 0.05


def reglage(code: str, tolerance: int = 5) -> T.Reglage:
    bas, haut = ESPECES[code].frequence_hz
    return T.Reglage(SR, 512, 240, (bas - 500, haut + 500), groupe=2, tolerance=tolerance)


def generateur(*cle) -> np.random.Generator:
    return np.random.default_rng([GRAINE, zlib.crc32("|".join(map(str, cle)).encode())])


def template(code: str, numero: int, r: T.Reglage) -> np.ndarray:
    """Une note du milieu d'un chant à 0 °C d'écart et 20 dB, avec 50 ms de chaque côté."""
    rng = generateur("template", code, numero)
    x, debuts = enregistrement(code, 20.0, rng, bande_rsb=ESPECES[code].frequence_hz)
    t = debuts[len(debuts) // 2]
    duree = float(np.mean(ESPECES[code].note_s))
    return T.decouper(T.image(x, r), r, t - MARGE_S, duree + 2 * MARGE_S)


def cas(cible: str) -> list[tuple]:
    """(essai, qui chante, écart de température, niveau, numéro) des sons passés à la cible."""
    out = [("bruit", None, 0.0, 20.0, i) for i in range(BRUITS)]
    out += [("temperature", cible, e, 20.0, i) for e in ECARTS for i in range(CHANTS)]
    out += [("niveau", cible, 0.0, n, i) for n in NIVEAUX for i in range(CHANTS)]
    autres = [c for c in ESPECES if c != cible]
    return out + [("autre", c, 0.0, 20.0, i) for c in autres for i in range(CHANTS)]


def une_espece(cible: str) -> pd.DataFrame:
    """Plus forte corrélation de chaque template, selon trois variantes, avec chaque son."""
    regles = {"tolérance 470 Hz": reglage(cible), "sans tolérance": reglage(cible, 0)}
    lots = {v: [template(cible, i, r) for i in range(TEMPLATES)] for v, r in regles.items()}
    etires = {v: T.Banque([T.etirer(t, k) for k in ETIREMENTS for t in lots[v]])
              for v, r in regles.items() if r.tolerance}  # fmt: skip
    lots = {v: T.Banque(a) for v, a in lots.items()}
    lignes = []
    for essai, qui, ecart, niveau, i in cas(cible):
        rng = generateur(essai, qui, ecart, niveau, i)
        bande = ESPECES[qui or cible].frequence_hz
        x, _ = enregistrement(qui, niveau, rng, bande_rsb=bande, ecart_c=ecart)
        c = {}
        for v, r in regles.items():
            s = T.image(x, r)
            c[v] = T.correlations(s, lots[v], r)[0]
            if v in etires:
                e = T.correlations(s, etires[v], r)[0].reshape(len(ETIREMENTS), TEMPLATES)
                c["tolérance et étirement"] = e.max(axis=0)
        lignes += [(cible, essai, qui or "bruit seul", ecart, niveau, i, v, k, float(x))
                   for v, a in c.items() for k, x in enumerate(a)]  # fmt: skip
    return pd.DataFrame(lignes, columns=["cible", "essai", "chante", "ecart_c", "niveau_db",
                                         "numero", "variante", "template", "corr"])  # fmt: skip


def resumer(d: pd.DataFrame) -> pd.DataFrame:
    """Part de chants au-dessus du niveau que 5 % des bruits seuls dépassent, par template ; puis
    moyenne, plus bas et plus haut des dix templates."""
    cles = ["cible", "variante", "template"]
    fond = d[d["essai"] == "bruit"].groupby(cles)["corr"].quantile(0.95).rename("seuil")
    d = d[d["essai"] != "bruit"].join(fond, on=cles)
    d["trouve"] = d["corr"] > d["seuil"]
    cas_ = ["cible", "variante", "essai", "chante", "ecart_c", "niveau_db"]
    par = d.groupby([*cas_, "template"])["trouve"].mean()
    return par.groupby(cas_).agg(part="mean", pire="min", mieux="max").reset_index()


def main() -> None:
    SORTIE.mkdir(parents=True, exist_ok=True)
    for c in sys.argv[1:] or CIBLES:
        f = SORTIE / f"chants_{c}.csv"
        if not f.exists():
            debut = time.perf_counter()
            d = une_espece(c)
            tmp = f.with_suffix(".tmp")
            d.to_csv(tmp, index=False)
            tmp.replace(f)
            print(f"{c} : {time.perf_counter() - debut:.0f} s", flush=True)
    faits = [SORTIE / f"chants_{c}.csv" for c in CIBLES]
    if all(f.exists() for f in faits):
        r = resumer(pd.concat([pd.read_csv(f) for f in faits]))
        r.to_csv(SORTIE / "chants_resume.csv", index=False)
        v = r.set_index(["cible", "variante"])
        for essai, col in (("temperature", "ecart_c"), ("niveau", "niveau_db"),
                           ("autre", "chante")):  # fmt: skip
            g = v[v["essai"] == essai].reset_index()
            print(essai, g.pivot_table(index=["cible", "variante"], columns=col, values="part")
                  .round(2).to_string(), sep="\n")  # fmt: skip


if __name__ == "__main__":
    main()
