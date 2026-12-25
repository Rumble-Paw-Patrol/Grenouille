"""Rejoue l'écoute des lots 1 et 2, tour par tour, avec neuf façons de choisir le lot suivant.

    uv run --no-sync python scripts/strategie_ecoute/simuler.py --partie recolte
    uv run --no-sync python scripts/strategie_ecoute/simuler.py --partie ecart

Chaque répétition part d'extraits tirés au hasard, les mêmes pour toutes les façons de choisir. À
chaque tour : la tête du kit (`heads.head.fit_logistic`) apprend sur les extraits « écoutés »,
note le reste du vivier, et le lot suivant (40 extraits) est choisi. L'étiquette d'un extrait n'est
lue qu'une fois choisi.

- `recolte` : combien de positifs, de points d'écoute et de campagnes positifs sont trouvés. Quatre
  viviers : `tout`, `2026`, `2026_rare` (des positifs retirés au hasard pour retomber sur la
  présence estimée par les poids de tirage) et `tard` (tout, mais 200 extraits déjà écoutés) ;
- `ecart` : le vivier perd une campagne entière, et la tête de chaque tour est jugée dessus (AP par
  extrait, douteux écartés). Une campagne n'est jugée que si elle a au moins 10 positifs.

Réglage C : 0,001. C'est ce que choisit la règle du kit (`train_head`, validation croisée par point
d'écoute) dans 7 essais sur 8 (40, 120, 240 et 420 extraits, deux encodeurs). Le rechercher
à chaque tour multiplierait la durée par trente.

Deux processus. Un fichier par (encodeur, vivier, graine) dans
`rapports/autonomie-noel/strategie/<partie>/` : relancer la commande reprend où elle s'est arrêtée,
et `--minutes` arrête proprement (9 par défaut). Une façon de choisir ajoutée à `strategies.py` est
jouée seule et ajoutée aux fichiers déjà écrits.
"""

from __future__ import annotations

import argparse
import os
import time
from concurrent.futures import ProcessPoolExecutor

for cle in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(cle, "2")

import commun_strategie as C  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import strategies as S  # noqa: E402

from kit.evaluation.evaluate import average_precision  # noqa: E402
from kit.heads.head import fit_logistic  # noqa: E402

REGLAGE_C = 0.001
LOT = 40
# vivier : (extraits de départ, tours)
RECOLTE = {"tout": (40, 4), "2026": (40, 3), "2026_rare": (40, 3), "tard": (200, 3)}
ECART = (40, 3)
POSITIFS_MIN = 10
_CACHE: dict = {}


def eclaircir(ext: pd.DataFrame, rng: np.random.Generator) -> pd.DataFrame:
    """Retire des positifs jusqu'à la présence pondérée par les poids de tirage ; ceux qui restent
    sont tirés sans remise, avec une chance proportionnelle à leur poids."""
    connu = ext[ext["y"] >= 0]
    p = np.average(connu["y"] == 1, weights=connu["poids"])
    pos = ext.index[ext["y"] == 1]
    k = min(len(pos), round(p * (ext["y"] == 0).sum() / (1 - p)))
    w = ext.loc[pos, "poids"].to_numpy()
    garde = rng.choice(pos, k, replace=False, p=w / w.sum())
    return ext[(ext["y"] != 1) | ext.index.isin(garde)]


def scores_extraits(head, X: np.ndarray, extrait: np.ndarray, n: int) -> np.ndarray:
    out = np.full(n, -np.inf)
    np.maximum.at(out, extrait, head.decision(X))
    return out


def jouer(ext, fen_ext, fen_y, X, proche, juge, depart, tours, graine, noms) -> list[dict]:
    """Une répétition. `ext` : vivier numéroté de 0 à n − 1 ; `fen_ext`, `fen_y`, `X`,
    `proche` : ses fenêtres ; `juge` : (embeddings, extrait, y des extraits) de la campagne tenue à
    l'écart, ou None. Une ligne par façon de choisir et par tour."""
    n, y = len(ext), ext["y"].to_numpy()
    premier = np.random.default_rng([graine, 0]).permutation(n)[:depart]
    recent = (ext["dataset"] == "2026").to_numpy()
    tete_depart = None
    lignes = []

    def apprendre(ecoute):
        k = ecoute[fen_ext] & (fen_y >= 0)
        if len(np.unique(fen_y[k])) < 2:
            return None  # aucun positif écouté : pas de tête, le tour se tire au hasard
        return fit_logistic(X[k], fen_y[k], REGLAGE_C)

    for nom in noms:
        rng = np.random.default_rng([graine, 1, list(S.STRATEGIES).index(nom)])
        ecoute = np.zeros(n, dtype=bool)
        ecoute[premier] = True
        for tour in range(tours + 1):
            trouve = ecoute & (y == 1)
            ligne = {
                "strategie": nom, "tour": tour, "ecoutes": int(ecoute.sum()),
                "positifs": int(trouve.sum()),
                "points": ext["point"][trouve].nunique(),
                "campagnes": ext["campagne"][trouve].nunique(),
                "positifs_2026": int((trouve & recent).sum()),
                "points_2026": ext["point"][trouve & recent].nunique(),
            }  # fmt: skip
            fin = tour == tours
            tete = None
            if juge is not None or not (fin or nom in S.SANS_SCORE):
                if tour == 0:
                    tete_depart = tete_depart or apprendre(ecoute)
                    tete = tete_depart
                else:
                    tete = apprendre(ecoute)
            if juge is not None and tete is not None:
                Xj, ej, yj = juge
                s = scores_extraits(tete, Xj, ej, len(yj))
                ligne["ap"] = average_precision(yj[yj >= 0], s[yj >= 0])
            lignes.append(ligne)
            if fin:
                break
            scores = None if tete is None else scores_extraits(tete, X, fen_ext, n)
            choisir = S.hasard if scores is None and nom not in S.SANS_SCORE else S.STRATEGIES[nom]
            pris = choisir(S.Etat(ext, ecoute, scores, proche, fen_ext), LOT, rng)
            if len(set(pris)) != min(LOT, int((~ecoute).sum())) or ecoute[pris].any():
                raise RuntimeError(f"{nom} : lot incomplet, ou extrait choisi deux fois")
            ecoute[pris] = True
    return lignes


def preparer(encodeur: str, vivier: str, graine: int):
    """Vivier de la répétition, ses fenêtres, et la campagne jugée (partie `ecart`)."""
    if encodeur not in _CACHE:
        ext, fen, X = C.charger(encodeur)
        _CACHE[encodeur] = ext, fen, X, S.plus_proches(X, fen["extrait"].to_numpy())
    ext, fen, X, proche = _CACHE[encodeur]
    juge = None
    if vivier.startswith("sans "):
        campagne = vivier.removeprefix("sans ")
        dehors = ext.index[ext["campagne"] == campagne]
        k = fen["extrait"].isin(dehors).to_numpy()
        ej = np.searchsorted(dehors, fen["extrait"].to_numpy()[k])
        juge = (X[k], ej, ext.loc[dehors, "y"].to_numpy())
        garde = ext[ext["campagne"] != campagne]
    elif vivier.startswith("2026"):
        garde = ext[ext["dataset"] == "2026"]
        if vivier == "2026_rare":
            garde = eclaircir(garde, np.random.default_rng([graine, 2]))
    else:
        garde = ext
    k = fen["extrait"].isin(garde.index).to_numpy()
    fen_ext = np.searchsorted(garde.index.to_numpy(), fen["extrait"].to_numpy()[k])
    proche = proche[np.ix_(k, garde.index)]
    return garde.reset_index(drop=True), fen_ext, fen["y"].to_numpy()[k], X[k], proche, juge


def tache(arg) -> str:
    partie, encodeur, vivier, graine = arg
    cible = C.SORTIES / partie / f"{encodeur}_{vivier.replace(' ', '_')}_{graine}.parquet"
    ext, fen_ext, fen_y, X, proche, juge = preparer(encodeur, vivier, graine)
    depart, tours = ECART if juge is not None else RECOLTE[vivier]
    avant = pd.read_parquet(cible) if cible.exists() else None
    noms = [s for s in S.STRATEGIES if avant is None or s not in set(avant["strategie"])]
    t = pd.DataFrame(jouer(ext, fen_ext, fen_y, X, proche, juge, depart, tours, graine, noms))
    t = t.assign(encodeur=encodeur, vivier=vivier, graine=graine)
    if juge is not None and graine == 0 and avant is None:  # repère : tout le vivier écouté
        k = fen_y >= 0
        s = scores_extraits(fit_logistic(X[k], fen_y[k], REGLAGE_C), juge[0], juge[1], len(juge[2]))
        ok = juge[2] >= 0
        t["ap_plafond"] = average_precision(juge[2][ok], s[ok])
    if avant is not None:
        t = pd.concat([avant, t], ignore_index=True)
    provisoire = cible.with_suffix(".tmp")
    t.to_parquet(provisoire, index=False)
    provisoire.replace(cible)
    return cible.name


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--partie", required=True, choices=("recolte", "ecart"))
    ap.add_argument("--graines", type=int, default=20)
    ap.add_argument("--minutes", type=float, default=9.0)
    args = ap.parse_args()
    t0 = time.time()
    if args.partie == "recolte":
        viviers = list(RECOLTE)
    else:
        ext = pd.read_parquet(C.SORTIES / "vivier.parquet")
        n = (ext["y"] == 1).groupby(ext["campagne"]).sum()
        viviers = [f"sans {c}" for c in n.index[n >= POSITIFS_MIN]]
    dossier = C.SORTIES / args.partie
    dossier.mkdir(parents=True, exist_ok=True)
    taches = [
        (args.partie, e, v, g) for g in range(args.graines) for v in viviers for e in C.ENCODEURS
    ]
    faits = {
        p.name
        for p in dossier.glob("*.parquet")
        if set(S.STRATEGIES) <= set(pd.read_parquet(p, columns=["strategie"])["strategie"])
    }
    a_faire = [t for t in taches if f"{t[1]}_{t[2].replace(' ', '_')}_{t[3]}.parquet" not in faits]
    print(f"{len(taches)} combinaisons, {len(a_faire)} à faire", flush=True)
    faites = 0
    with ProcessPoolExecutor(2) as ex:
        attente = iter(a_faire)
        en_cours = [ex.submit(tache, t) for t in (next(attente, None), next(attente, None)) if t]
        while en_cours:
            en_cours[0].result()
            en_cours.pop(0)
            faites += 1
            if (time.time() - t0) / 60 < args.minutes and (suite := next(attente, None)):
                en_cours.append(ex.submit(tache, suite))
            if faites % 10 == 0:
                print(f"  {faites}/{len(a_faire)} ({time.time() - t0:.0f} s)", flush=True)
    print(f"{faites} faites, {len(a_faire) - faites} restantes, {time.time() - t0:.0f} s")


if __name__ == "__main__":
    main()
