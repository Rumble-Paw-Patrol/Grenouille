"""Les réglages des `cibles.yaml` trouvent-ils, et séparent-ils, des chants inventés ?

    uv run --no-sync python scripts/grenouilles_sans_annotation/essai_reglages.py confusion
    … essai_reglages.py bruit | temperature | reverberation | lecture | pulsation   (1 à 4 minutes)

ESSAI DE RÉGLAGE SUR SONS DE SYNTHÈSE, PAS UNE MESURE DE DÉTECTION : les chants sont fabriqués avec
les mêmes chiffres publiés que les réglages (`chants.py`). Un échec ici est un défaut des réglages ;
un succès ne dit rien du terrain.

Chaîne essayée, celle du kit : `recording_onsets` (bande, enveloppe, durée des notes), puis
`rhythm_features` (part des intervalles dans la plage). Le kit ne dit pas « espèce trouvée » à
partir de là (il donne des descripteurs à la fusion) ; la règle ci-dessous, fixée avant de voir un
résultat, le fait pour cet essai : au moins 5 débuts de notes en 20 s, et au moins la moitié des
intervalles dans la plage de l'espèce.

Sorties : rapports/swarm-janvier/grenouilles-sans-son/<essai>.csv. Même graine, mêmes chiffres.
"""

from __future__ import annotations

import argparse
import math
import os
import zlib
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "1")
# Le kit veut un détecteur pour nommer ses colonnes ; les réglages essayés sont donnés à l'appel.
os.environ.setdefault("KIT_DETECTEUR", "surinamensis")

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import yaml  # noqa: E402
from chants import DUREE_S, ESPECES, SR, enregistrement  # noqa: E402

RACINE = Path(__file__).resolve().parents[2]
SORTIE = RACINE / "rapports" / "swarm-janvier" / "grenouilles-sans-son"
DOSSIERS = ("Surinamensis", "Degranvillei", "Dewynteri", "Espedeus", "Blanci")
# Bornes PROPOSÉES, à l'essai (option --propositions) : bornes publiées élargies du facteur de
# 3 °C d'écart (Q10 = 2 supposé : × 0,81 et × 1,23), intervalles lus comme des silences. Blanci
# n'est pas touché.
PROPOSITIONS = {
    "surinamensis": {"ioi_range_s": [0.30, 1.06]},
    "degranvillei": {"note_dur_s": [0.12, 0.21], "ioi_range_s": [0.48, 1.48]},
    "dewynteri": {"note_dur_s": [0.17, 0.31], "ioi_range_s": [0.48, 1.38]},
    "espedeus": {"ioi_range_s": [0.05, 0.18]},
}
MIN_NOTES = 5
MIN_PART = 0.5
GRAINE = 20270101
TRAVAILLEURS = 2
# Même bande : l'espèce dont les réglages pourraient prendre ce chant pour le leur.
RIVALE = {"surinamensis": "blanci", "blanci": "surinamensis", "degranvillei": "dewynteri",
          "dewynteri": "degranvillei", "espedeus": None}  # fmt: skip


def reglages() -> dict[str, dict]:
    """{code : bloc `signal`} lu dans les cibles.yaml du dépôt."""
    out = {}
    for d in DOSSIERS:
        texte = (RACINE / "detecteurs" / d / "cibles.yaml").read_text(encoding="utf-8")
        for c in yaml.safe_load(texte)["cibles"]:
            out[c["code"]] = c["signal"]
    return out


def juger(x: np.ndarray, signal: dict, duree_s: float = DUREE_S) -> dict:
    """Notes trouvées par le kit avec les réglages `signal`, part des intervalles dans la plage, et
    verdict de la règle de l'essai."""
    from kit.heads.signal_processing import recording_onsets, rhythm_features

    temps = recording_onsets(x, SR, signal)
    r = rhythm_features(temps, duree_s, tuple(signal["ioi_range_s"]), target=None)
    part = next(v for k, v in r.items() if k.startswith("frac_ioi_") and k != "frac_ioi_short")
    return {
        "debuts": temps,
        "n": len(temps),
        "part": part,
        "trouve": bool(len(temps) >= MIN_NOTES and part >= MIN_PART),
    }


def part_retrouvee(vrais: np.ndarray, trouves: np.ndarray, tol_s: float = 0.03) -> float:
    """Part des notes chantées qui ont un début trouvé à moins de `tol_s`."""
    if not len(vrais):
        return float("nan")
    if not len(trouves):
        return 0.0
    return float(np.mean(np.abs(vrais[:, None] - trouves[None, :]).min(axis=1) <= tol_s))


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """Intervalle de confiance à 95 % d'une proportion (Wilson 1927)."""
    if n == 0:
        return float("nan"), float("nan")
    p = k / n
    c = (p + z * z / (2 * n)) / (1 + z * z / n)
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return max(0.0, c - h), min(1.0, c + h)


def une_case(case: tuple) -> dict:
    """Un enregistrement de synthèse, jugé par les réglages demandés."""
    chante, regles, rsb, options, numero, signaux = case
    cle = f"{chante}|{rsb}|{sorted(options.items())}|{numero}"
    rng = np.random.default_rng([GRAINE, zlib.crc32(cle.encode())])
    bande = signaux[chante]["band_hz"] if chante in signaux else (4400, 5500)
    x, vrais = enregistrement(chante, rsb, rng, bande_rsb=tuple(bande), **options)
    ligne = {"chante": chante or "bruit seul", "rsb_db": rsb, **options, "numero": numero}
    for code in regles:
        j = juger(x, signaux[code])
        ligne |= {f"trouve_{code}": j["trouve"], f"n_{code}": j["n"]}
        if code == chante:
            ligne["part_notes"] = part_retrouvee(vrais, j["debuts"])
    return ligne


def lancer(cases: list[tuple]) -> pd.DataFrame:
    with ProcessPoolExecutor(TRAVAILLEURS) as ex:
        return pd.DataFrame(list(ex.map(une_case, cases, chunksize=8)))


def resumer(d: pd.DataFrame, par: list[str], code: str | None = None) -> pd.DataFrame:
    """Part d'enregistrements trouvés, avec son intervalle de confiance, par les réglages de
    l'espèce qui chante (`code` None) ou par ceux de `code`."""
    lignes = []
    for cle, g in d.groupby(par, sort=False):
        c = code or g["chante"].iloc[0]
        k, n = int(g[f"trouve_{c}"].sum()), len(g)
        bas, haut = wilson(k, n)
        lignes.append(dict(zip(par, cle, strict=True)) | {
            "reglages": c, "n": n, "trouves": k, "part": k / n, "ic_bas": bas, "ic_haut": haut,
            "part_notes": g["part_notes"].mean() if "part_notes" in g else float("nan"),
        })  # fmt: skip
        rivale = RIVALE.get(c) if code is None else None
        if rivale and f"trouve_{rivale}" in g and g[f"trouve_{rivale}"].notna().all():
            lignes[-1] |= {"rivale": rivale, "pris_par_la_rivale": g[f"trouve_{rivale}"].mean()}
    return pd.DataFrame(lignes)


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("essai", choices=["confusion", "bruit", "temperature", "reverberation",
                                     "lecture", "pulsation"])  # fmt: skip
    p.add_argument("--n", type=int, help="enregistrements par case")
    p.add_argument("--propositions", action="store_true", help="bornes proposées, pas le dépôt")
    p.add_argument("--sortie", type=Path, default=SORTIE)
    a = p.parse_args(argv)
    s = reglages()
    if a.propositions:
        s = {c: v | PROPOSITIONS.get(c, {}) for c, v in s.items()}
    codes = list(s)
    cases, par = [], ["chante", "rsb_db"]
    if a.essai == "confusion":
        n = a.n or 30
        for c in [*ESPECES, None]:
            cases += [(c, codes, 20.0, {}, i, s) for i in range(n)]
    elif a.essai == "bruit":
        for c in codes:
            for rsb in (-5.0, 0.0, 5.0, 10.0, 15.0, 20.0, 30.0, 40.0):
                cases += [(c, [c], rsb, {}, i, s) for i in range(a.n or 20)]
    else:
        nom, valeurs = {
            "temperature": ("ecart_c", (-6.0, -3.0, 0.0, 3.0, 6.0)),
            "reverberation": ("trainee", (0.0, 0.03, 0.1, 0.3)),
            "lecture": ("lecture", ("silence", "debuts")),
            "pulsation": ("creux", (0.0, 0.6, 0.9)),
        }[a.essai]
        par.append(nom)
        # Les pulsations se jugent près du bruit, là où une note se coupe en morceaux.
        rsb = 10.0 if a.essai == "pulsation" else 20.0
        for c in codes:
            if a.essai == "pulsation" and not ESPECES[c].pulsee:
                continue
            # Le rythme d'A. degranvillei vient d'un nombre de notes par minute : rien à lire.
            if a.essai == "lecture" and c == "degranvillei":
                continue
            essayes = [c] + ([RIVALE[c]] if RIVALE[c] else [])
            for v in valeurs:
                cases += [(c, essayes, rsb, {nom: v}, i, s) for i in range(a.n or 20)]
    d = lancer(cases)
    a.sortie.mkdir(parents=True, exist_ok=True)
    if a.essai == "confusion":
        r = pd.concat([resumer(d, par, c) for c in codes])
        vue = r.pivot(index="chante", columns="reglages", values="part")
        vue = vue.reindex(index=list(dict.fromkeys(d["chante"])), columns=codes)
    else:
        r = resumer(d, par)
        vue = r
    r.to_csv(a.sortie / f"{a.essai}{'_propositions' * a.propositions}.csv", index=False)
    print(vue.round(2).to_string())


if __name__ == "__main__":
    main()
