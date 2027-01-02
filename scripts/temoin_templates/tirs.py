"""Tirs : témoin par templates, Perch et logistique avec les mêmes exemples (PROTOCOLE.md).

    uv run --no-sync python scripts/temoin_templates/tirs.py correlations [jeu]   (reprise par jeu)
    uv run --no-sync python scripts/temoin_templates/tirs.py scores [jeu]

Le template est pris autour du moment le plus fort du fichier (0,4 s). Lecture, recoupage du
Vietnam et embeddings recalculés : `scripts/signal_tirs`. Base, audio et stocks en lecture seule.
Sorties : `tirs_*.npz`, `tirs_*.csv` dans rapports/swarm-janvier/temoin-templates/.
"""

from __future__ import annotations

import os
import sys
import time

import mesure  # noqa: F401  (pose les chemins des autres scripts)

# isort: split
import numpy as np
import pandas as pd
import temoin as T
import tirs_descripteurs as D
from mesure import (
    GRAINE,
    SORTIE,
    TAILLES,
    connecter,
    decision,
    enregistrer,
    points_justes,
    scores_templates,
    tete,
    unitaires,
)  # fmt: skip

REGLAGE = T.Reglage(8_000, 256, 80, (50.0, 2000.0))
SANS_FOND = T.Reglage(8_000, 256, 80, (50.0, 2000.0), fond=False)
AVANT_S, DUREE_S = 0.05, 0.4
RESERVE, TIRAGES, FONDS_TETE, NEGATIFS = 40, 20, 600, 1000
REGLAGES = {"témoin": REGLAGE, "fond non retiré": SANS_FOND}


def son(raw, r) -> np.ndarray:
    from kit.core.audio import resample

    _, x, sr = D.lire(raw / r.path, r.jeu)
    return resample(x, sr, REGLAGE.sr)


def decouper(x: np.ndarray, r: T.Reglage) -> np.ndarray:
    x = np.asarray(x, dtype=np.float64)
    pic = D.moment_fort(D.blocs(D.filtrer(x - x.mean(), D.BANDE))) * D.BLOC / D.SR
    return T.decouper(T.image(x, r), r, pic - AVANT_S, DUREE_S)


def echantillon(f: pd.DataFrame) -> pd.DataFrame:
    """Tous les tirs, et 1 000 négatifs au plus par jeu, au hasard ; `poids` : négatifs du jeu que
    chacun représente, pour que l'AP garde la part de tirs du jeu entier."""
    neg = f[f["y"] == 0]
    rang = pd.Series(np.random.default_rng(GRAINE).random(len(neg)), index=neg.index)
    pris = rang.groupby(neg["jeu"]).rank() <= NEGATIFS
    f = f[(f["y"] == 1) | pris.reindex(f.index, fill_value=False)].copy()
    total = neg.groupby("jeu").size()[f["jeu"]].to_numpy()
    gardes = (f["y"] == 0).groupby(f["jeu"]).transform("sum").to_numpy()
    f["poids"] = np.where(f["y"] == 1, 1.0, total / gardes)
    return f.reset_index(drop=True)


def reserve(f: pd.DataFrame) -> pd.DataFrame:
    """40 tirs par jeu, tirés d'avance, un par point tant qu'il en reste. Les noms de la base
    suffisent ici : en savane, ils donnent 21 tirs d'une séance et 19 de l'autre. Les changer
    changerait les templates, donc toutes les corrélations."""
    rng, out = np.random.default_rng(GRAINE), []
    for j in D.JEUX:
        g = f[(f["jeu"] == j) & (f["y"] == 1)]
        out.append(g.iloc[T.choisir(g["point"].to_numpy(), RESERVE, rng)])
    return pd.concat(out).reset_index(drop=True)


def correler(f: pd.DataFrame, raw, jeux: list[str]) -> None:
    res = reserve(f)
    lots = {v: [] for v in REGLAGES}
    for r in res.itertuples():
        x = son(raw, r)
        for v, reg in REGLAGES.items():
            lots[v].append(decouper(x, reg))
    lots = {v: T.Banque(a) for v, a in lots.items()}
    for j in jeux:
        sortie = SORTIE / f"tirs_correlations_{j}.npz"
        if sortie.exists():
            continue
        debut, c = time.perf_counter(), {v: [] for v in REGLAGES}
        for r in f[f["jeu"] == j].itertuples():
            x = son(raw, r)
            for v, reg in REGLAGES.items():
                c[v].append(T.correlations(T.image(x, reg), lots[v], reg)[0])
        tmp = sortie.with_name(f"{sortie.stem}.{os.getpid()}.tmp.npz")
        np.savez(tmp, **{v: np.stack(a) for v, a in c.items()})
        os.replace(tmp, sortie)
        print(f"{j} : {len(c['témoin'])} sons, {time.perf_counter() - debut:.0f} s", flush=True)


def embeddings(cfg: dict, base, f: pd.DataFrame) -> np.ndarray:
    """Un embedding de Perch par fichier, tirs du Vietnam recalculés sur 3,00 s."""
    from kit.evaluation.head_benchmark import benchmark_data

    con = connecter(base)
    d, X, _ = benchmark_data(con, cfg, D.ENCODEUR, target="coup_de_feu")
    con.close()
    d = d.reset_index(drop=True)
    double = d.loc[d["recording_id"].duplicated(), "recording_id"]
    d = d.drop_duplicates("recording_id")
    ordre = pd.Series(d.index, index=d["recording_id"])[f["recording_id"]].to_numpy()
    X = np.asarray(X, dtype=np.float32)[ordre]
    tirs = f[(f["jeu"] == "vietnam") & (f["y"] == 1)].index
    if not double.isin(f.loc[tirs, "recording_id"]).all():
        raise SystemExit("Deux fenêtres pour un son qui n'est pas un tir recoupé du Vietnam.")
    X[tirs] = np.load(D.SORTIE / "vietnam_recoupe.npz")["X"][: len(tirs)]
    return X


def noter(f: pd.DataFrame, X: np.ndarray, jeux: list[str]) -> None:
    nu, repere = f["logit"].to_numpy(), f["tete"].to_numpy()
    res = reserve(f)
    justes = points_justes(res["jeu"], res["point"])  # exemples : un par séance, puis un deuxième
    src_f = pd.Series(f.index, index=f["recording_id"])[res["recording_id"]].to_numpy()
    lots = [np.load(SORTIE / f"tirs_correlations_{j}.npz") for j in D.JEUX]
    c = {v: np.concatenate([a[v] for a in lots]) for v in REGLAGES}  # `f` est rangé par jeu
    U = unitaires(X)
    c["voisin Perch"] = U @ U[src_f].T
    for juge in jeux:
        sortie = SORTIE / f"tirs_scores_{juge}.npz"
        if sortie.exists():
            continue
        debut = time.perf_counter()
        la, app = (f["jeu"] == juge).to_numpy(), ((f["jeu"] != juge) & (f["y"] == 0)).to_numpy()
        y, src = f.loc[la, "y"].to_numpy(), np.flatnonzero(res["jeu"] != juge)
        poids = T.poids_par_groupe(f.loc[app, "jeu"])
        rng = np.random.default_rng(GRAINE)
        neg = f[app].groupby("jeu").sample(FONDS_TETE, random_state=0, replace=True)
        neg = neg.index.unique().to_numpy()
        h, k = np.nonzero(c["témoin"][np.ix_(la, src)] >= T.COPIE)
        copies = [(juge, f.loc[la, "recording_id"].iloc[a], res["recording_id"][src[b]])
                  for a, b in zip(h, k, strict=True)]  # fmt: skip
        s, regles = {("Perch nu", 0): [nu[la]], ("tous les exemples", 0): [repere[la]]}, []
        regles.append((juge, "Perch nu", 0, *decision(nu[la], nu[app], poids, y)))
        for k in TAILLES:
            for _ in range(TIRAGES):
                choix = src[T.choisir(justes[src], k, rng,
                                      res["jeu"].to_numpy()[src])]  # fmt: skip
                for v in c:
                    a, b = scores_templates(c[v][la], c[v][app], poids, choix)
                    s.setdefault((v, k), []).append(a)
                    if v == "témoin":
                        regles.append((juge, v, k, *decision(a, b, poids, y)))
                t = c["témoin"][np.ix_(la, choix)]
                s.setdefault(("maximum brut", k), []).append(t.max(1))
                mo, e = T.echelle(c["témoin"][np.ix_(app, choix)], poids)
                s.setdefault(("moyenne des templates", k), []).append(((t - mo) / e).mean(1))
                tt = tete(X[src_f[choix]], X[neg], f["point"][neg], np.ones(len(neg)))
                s.setdefault(("logistique", k), []).append(tt.decision_function(X[la]))
        pd.DataFrame(copies, columns=["jeu", "son", "template"]).to_csv(
            SORTIE / f"tirs_copies_{juge}.csv", index=False)  # fmt: skip
        pd.DataFrame(regles, columns=["jeu", "methode", "k", "rappel", "fausses"]).to_csv(
            SORTIE / f"tirs_regle_{juge}.csv", index=False)  # fmt: skip
        enregistrer(sortie, y, f.loc[la, "point"], s, f.loc[la, "poids"])
        print(f"{juge} : {len(copies)} copies, {time.perf_counter() - debut:.0f} s", flush=True)


def main() -> None:
    SORTIE.mkdir(parents=True, exist_ok=True)
    cfg, ch = D.configuration()
    f = pd.read_parquet(D.SORTIE / "fichiers.parquet")  # rangé par chemin, donc par jeu
    if list(f["jeu"].drop_duplicates()) != list(D.JEUX):
        raise SystemExit("fichiers.parquet n'est pas rangé par jeu")
    f = echantillon(f)
    etape, jeux = sys.argv[1], sys.argv[2:] or list(D.JEUX)
    if etape == "correlations":
        correler(f, ch["raw"], jeux)
        return
    s = pd.read_parquet(D.SORTIE / "scores.parquet")[["recording_id", "logit", "tete"]]
    f = f.merge(s, on="recording_id", how="left", validate="one_to_one")
    noter(f, embeddings(cfg, ch["db"], f), jeux)


if __name__ == "__main__":
    main()
