"""Point 5 : de combien le score baisse-t-il quand on écarte de plus en plus de l'entraînement ?

    uv run --no-sync python scripts/structure_acoustique/point5_ecart.py --encodeur <encodeur>
    uv run --no-sync python scripts/structure_acoustique/point5_ecart.py --resume

On juge toujours les mêmes extraits de 30 s, campagne par campagne, avec la même tête (régression
logistique du kit, C fixe). Seul change ce que l'entraînement a le droit de contenir :

1. `enregistrement` : tout, sauf l'enregistrement jugé (validation croisée par enregistrement) ;
2. `point` : rien du point d'écoute jugé ;
3. `campagne` : rien de la campagne jugée ;
4. `foret` : rien de la forêt jugée. Trois forêts : Mataroni, Molokoï, et le continuum de Kaw (Kaw,
   Trésor, RNRT, Patawa Est, Patawa Ouest, CDR), qui se touchent sur la carte.

Écarter plus, c'est aussi apprendre sur moins. Les lignes `temoin_*` séparent les deux effets : on
écarte seulement le point d'écoute, mais on retire au hasard autant d'extraits positifs et négatifs,
pris sur les autres campagnes, que le niveau en retire. L'écart « témoin − niveau » est ce que coûte
l'éloignement lui-même.

Les plis et les retraits au hasard sont refaits 5 fois ; l'AP d'un niveau est la moyenne des 5.

Données : les extraits écoutés des lots 1, 2 et de test_v1 (dernière version, A. blanci sûr),
réunis : c'est une étude de méthode, aucun modèle n'en sort et aucun réglage n'est choisi ici.
Campagnes jugées : les quatre qui ont assez de positifs. Mesure : AP des extraits de 30 s (score =
meilleure fenêtre). Une fenêtre sur deux (sans chevauchement) pour l'entraînement. Reprise : un
fichier par encodeur, campagne et niveau dans `rapports/structure_acoustique/point5/`. Environ 3
minutes par encodeur. `--resume` écrit `resultats/point5_*.csv` (intervalles par tirage avec remise
des enregistrements, appariés d'un niveau à l'autre : ils ne disent rien d'autres points d'écoute).
"""

from __future__ import annotations

import argparse
import sys
import time

import commun as C
import numpy as np
import pandas as pd

sys.path.insert(0, str(C.ROOT / "scripts" / "jeux_v2"))
import commun_jeux as J  # noqa: E402

CAMPAGNES = ("Mataroni 2026-01", "Kaw 2023", "Molokoi 2023", "Tresor 2023")
FORETS = {"Mataroni": "Mataroni", "Molokoi": "Molokoi"}  # le reste : continuum de Kaw
NIVEAUX = ("enregistrement", "point", "temoin_campagne", "campagne", "temoin_foret", "foret")
PLIS = 5
GRAINE = 20261224
REPETITIONS = 5
TIRAGES = 300


def plis(unites: np.ndarray, positif: np.ndarray, k: int, rng) -> np.ndarray:
    """Pli de chaque ligne : les unités (enregistrements ou points) sont réparties au hasard en `k`
    plis au plus, celles qui ont des positifs d'abord, pour que chaque pli en ait."""
    noms, codes = np.unique(unites, return_inverse=True)
    a_pos = np.bincount(codes, weights=positif) > 0
    ordre = np.concatenate(
        [rng.permutation(np.flatnonzero(a_pos)), rng.permutation(np.flatnonzero(~a_pos))]
    )
    pli = np.empty(len(noms), dtype=int)
    pli[ordre] = np.arange(len(noms)) % min(k, len(noms))
    return pli[codes]


def alleger(garde, d: pd.DataFrame, cible: np.ndarray, campagne: str, rng) -> np.ndarray:
    """Retire au hasard de `garde` des enregistrements des autres campagnes, jusqu'à avoir autant
    d'enregistrements positifs et négatifs que `cible`."""
    garde = garde.copy()
    par = d.groupby("recording_id").agg(pos=("y", "max"), campagne=("campagne", "first"))
    for pos in (0, 1):
        ids = set(par.index[par["pos"] == pos])
        present = ids & set(d.loc[garde, "recording_id"])
        voulu = len(ids & set(d.loc[cible, "recording_id"]))
        autres = sorted(r for r in present if par["campagne"][r] != campagne)
        n = min(max(len(present) - voulu, 0), len(autres))
        dehors = set(rng.choice(autres, size=n, replace=False)) if n else set()
        garde &= ~d["recording_id"].isin(dehors).to_numpy()
    return garde


def masques(d: pd.DataFrame, campagne: str, niveau: str, rng):
    """(lignes d'entraînement, lignes jugées) de chaque ajustement d'un niveau."""
    camp = (d["campagne"] == campagne).to_numpy()
    foret = d["foret"].to_numpy()
    meme_foret = foret == foret[camp][0]
    if niveau in ("campagne", "foret"):
        yield ~(camp if niveau == "campagne" else meme_foret), camp
        return
    unite = "recording_id" if niveau == "enregistrement" else "point"
    pli = np.full(len(d), -1)
    pli[camp] = plis(d.loc[camp, unite].to_numpy(str), d.loc[camp, "y"].to_numpy(), PLIS, rng)
    for p in range(pli.max() + 1):
        garde = pli != p
        if niveau == "temoin_campagne":
            garde = alleger(garde, d, ~camp, campagne, rng)
        elif niveau == "temoin_foret":
            garde = alleger(garde, d, ~meme_foret, campagne, rng)
        yield garde, pli == p


def calculer(encodeur: str, c_reg: float) -> None:
    from kit.heads.head import fit_logistic

    cfg, con = J.ouvrir()
    rec = J.enregistrements(con, cfg)
    d, X = J.fenetres_etiquetees(con, encodeur, rec)
    d["foret"] = d["site"].map(FORETS).fillna("Kaw")
    d["extrait"] = (
        d["recording_id"]
        + "#"
        + np.where(d["jeu"] == "test", (d["offset_s"] // 30).astype(int).astype(str), "0")
    )
    rang = d.groupby("recording_id").cumcount().to_numpy()
    y = d["y"].to_numpy().astype(int)
    sortie = C.TRAVAIL / "point5"
    sortie.mkdir(parents=True, exist_ok=True)
    for campagne in CAMPAGNES:
        for niveau in NIVEAUX:
            cible = sortie / f"{encodeur}_C{c_reg:g}_{campagne.replace(' ', '_')}_{niveau}.parquet"
            if cible.exists():
                continue
            t0 = time.time()
            n_pos, n_neg, morceaux = [], [], []
            # Rien n'est tiré au hasard quand toute la campagne ou la forêt est écartée.
            for rep in range(1 if niveau in ("campagne", "foret") else REPETITIONS):
                rng = np.random.default_rng([GRAINE, CAMPAGNES.index(campagne), rep])
                score = np.full(len(d), np.nan)
                for garde, juge in masques(d, campagne, niveau, rng):
                    appris = garde & (rang % 2 == 0)
                    score[juge] = fit_logistic(X[appris], y[appris], c_reg, 0).decision(X[juge])
                    par = d[garde].groupby("recording_id")["y"].max()
                    n_pos.append(int(par.sum()))
                    n_neg.append(int((par == 0).sum()))
                vus = d[np.isfinite(score)].assign(score=score[np.isfinite(score)])
                morceaux.append(
                    vus.groupby("extrait")
                    .agg(
                        recording_id=("recording_id", "first"),
                        point=("point", "first"),
                        y=("y", "max"),
                        score=("score", "max"),
                    )
                    .reset_index()
                    .assign(rep=rep)
                )
            out = pd.concat(morceaux, ignore_index=True)
            out = out.assign(
                encodeur=encodeur,
                campagne=campagne,
                niveau=niveau,
                C=c_reg,
                train_pos=np.mean(n_pos),
                train_neg=np.mean(n_neg),
            )
            out.to_parquet(cible, index=False)
            print(f"{C.NOMS[encodeur]} {campagne} {niveau} ({time.time() - t0:.0f} s)", flush=True)


def ap_par_niveau(d: pd.DataFrame, poids: np.ndarray) -> dict[str, float]:
    from sklearn.metrics import average_precision_score

    garde = poids > 0
    y = d["y"].to_numpy()[garde]
    if y.sum() == 0:
        return dict.fromkeys(NIVEAUX, np.nan)
    w = poids[garde]
    return {
        n: float(
            np.mean(
                [
                    average_precision_score(y, d[c].to_numpy()[garde], sample_weight=w)
                    for c in d.columns
                    if isinstance(c, tuple) and c[0] == n
                ]
            )
        )
        for n in NIVEAUX
    }


def resumer() -> None:
    tout = pd.concat([pd.read_parquet(p) for p in sorted((C.TRAVAIL / "point5").glob("*.parquet"))])
    ecarts = {
        "point − enregistrement": ("point", "enregistrement"),
        "campagne − point": ("campagne", "point"),
        "campagne − témoin de même taille": ("campagne", "temoin_campagne"),
        "forêt − campagne": ("foret", "campagne"),
        "forêt − témoin de même taille": ("foret", "temoin_foret"),
        "forêt − enregistrement": ("foret", "enregistrement"),
    }
    niveaux, diffs = [], []
    for (encodeur, c_reg), e in tout.groupby(["encodeur", "C"]):
        rng = np.random.default_rng(GRAINE)
        tirs = {}
        for campagne, g in e.groupby("campagne"):
            g = g.rename(columns={"point": "lieu"})  # « point » est aussi un niveau
            large = g.pivot(
                index=["extrait", "recording_id", "lieu", "y"],
                columns=["niveau", "rep"],
                values="score",
            )
            large.columns = pd.Index(list(large.columns), tupleize_cols=False)
            large = large.reset_index()
            taille = g.groupby("niveau")[["train_pos", "train_neg"]].first()
            _, codes = np.unique(large["recording_id"], return_inverse=True)
            n = codes.max() + 1
            centre = ap_par_niveau(large, np.ones(len(large)))
            tirs[campagne] = (
                centre,
                pd.DataFrame(
                    [
                        ap_par_niveau(large, np.bincount(rng.integers(0, n, n), minlength=n)[codes])
                        for _ in range(TIRAGES)
                    ]
                ),
            )
            for niv in NIVEAUX:
                niveaux.append(
                    {
                        "encodeur": encodeur,
                        "C": c_reg,
                        "campagne": campagne,
                        "niveau": niv,
                        "extraits": len(large),
                        "positifs": int(large["y"].sum()),
                        "enregistrements_positifs": large.loc[
                            large["y"] == 1, "recording_id"
                        ].nunique(),
                        "points_positifs": large.loc[large["y"] == 1, "lieu"].nunique(),
                        "train_pos": taille.loc[niv, "train_pos"],
                        "train_neg": taille.loc[niv, "train_neg"],
                        "ap": centre[niv],
                        "bas": tirs[campagne][1][niv].quantile(0.025),
                        "haut": tirs[campagne][1][niv].quantile(0.975),
                    }
                )
        # La moyenne des quatre campagnes, chacune pour autant.
        moyenne = (
            {n: np.mean([t[0][n] for t in tirs.values()]) for n in NIVEAUX},
            sum(t[1] for t in tirs.values()) / len(tirs),
        )
        for niv in NIVEAUX:
            niveaux.append(
                {
                    "encodeur": encodeur,
                    "C": c_reg,
                    "campagne": "moyenne",
                    "niveau": niv,
                    "ap": moyenne[0][niv],
                    "bas": moyenne[1][niv].quantile(0.025),
                    "haut": moyenne[1][niv].quantile(0.975),
                }
            )
        for campagne, (centre, t) in {**tirs, "moyenne": moyenne}.items():
            for nom, (a, b) in ecarts.items():
                q = (t[a] - t[b]).quantile([0.025, 0.975])
                diffs.append(
                    {
                        "encodeur": encodeur,
                        "C": c_reg,
                        "campagne": campagne,
                        "ecart": nom,
                        "valeur": centre[a] - centre[b],
                        "bas": q.iloc[0],
                        "haut": q.iloc[1],
                    }
                )
    for nom, table in (("niveaux", niveaux), ("ecarts", diffs)):
        pd.DataFrame(table).to_csv(
            C.RESULTATS / f"point5_{nom}.csv", index=False, float_format="%.4g"
        )


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--encodeur", choices=C.ENCODEURS)
    ap.add_argument(
        "--c",
        type=float,
        default=0.001,
        help="régularisation ; 0,001 : choisie sur l'entraînement par noter.py",
    )
    ap.add_argument("--resume", action="store_true", help="tableaux de résultats")
    args = ap.parse_args()
    if args.encodeur:
        calculer(args.encodeur, args.c)
    if args.resume:
        resumer()


if __name__ == "__main__":
    main()
