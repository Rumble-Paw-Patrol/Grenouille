"""Étape 2 : fidélité géométrique et effet sur la tête logistique, format par format.

Lit ce qu'`extraire.py` a écrit (`--travail/<encodeur>`) et écrit dans `--resultats/<encodeur>` :

- `fidelite.csv` : cosinus original / reconstruction (minimum, centiles 1, 5, 50) et écart
  relatif de norme (médiane, centile 99, maximum) sur l'échantillon aléatoire du stock (pour
  l'ACP : sur sa moitié impaire, jamais vue par l'ajustement), cosinus minimal sur les fenêtres
  étiquetées, et conservation des 10 plus proches voisins (part des 10 voisins cosinus de
  l'original retrouvés parmi les 10 de la reconstruction ; 2 000 requêtes contre 18 000) ;
- `tetes.csv` : métriques et différences appariées avec le float16, par format, cas et jeu ;
- `scores.parquet` (dans `--travail`, hors du dépôt) : scores de chaque fenêtre (hors-fold
  pour `cv`, tête apprise sur tout `train` pour `test`), par format et cas ;
- `C.json` : C choisi dans chaque fold et pour la tête du test ;
- `fenetres.parquet` : liste des fenêtres utilisées (window_id, split, fold, y, point) ;
- `tailles.csv`, `partitions.csv`, `extraction.json` : copiés de l'étape 1.

Tête : la logistique du kit (`head.fit_logistic` : standardisation, classes équilibrées), C
choisi dans chaque fold sur les seules fenêtres d'entraînement par la validation groupée
interne du kit (`head.choose_C`, grille et règle de la config). C'est `oof_scores(method=
"logistic")` déroulé à la main, pour pouvoir appliquer la tête apprise sur le float16 aux
fenêtres réduites ; l'égalité avec `oof_scores` est vérifiée sur le float16 (`--verifier`).

Cas :
- `reduit` : tête apprise et évaluée sur le format réduit (une tête dédiée au format) ;
- `transfert` : tête apprise sur le float16 et appliquée au format réduit (une tête existante
  appliquée à la copie de secours).

Jeux : `cv` (validation croisée groupée par micro, folds du kit sans le jeu gelé ni `test_v1`)
et `test` (fenêtres de la file `test_v1`, tête apprise sur toutes les fenêtres `train`).

Métriques : AP par fenêtre (poolée, et moyenne des folds pour `cv`), AP par enregistrement
(maximum des fenêtres, négatifs écoutés à moins de 95 % retirés, `evaluate.to_recordings`),
rappel à précision plancher (seuil choisi hors du fold jugé : `cross_fitted_recall` pour `cv` ;
pour `test`, seuil choisi sur les scores hors-fold de `train` du même format et du même cas).
Différence avec le float16 : `evaluate.paired_bootstrap`, tirage avec remise des micros.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))
os.environ.setdefault("KIT_DETECTEUR", "Blanci")  # lu à l'import de kit

import formats as F  # noqa: E402

from kit.core.config import load_config  # noqa: E402
from kit.evaluation.evaluate import (  # noqa: E402
    average_precision,
    cross_fitted_recall,
    fold_mean_ap,
    paired_bootstrap,
    recall_at_precision,
    to_recordings,
)
from kit.heads.head import choose_C, fit_logistic, oof_scores  # noqa: E402

KNN_QUERIES, KNN_BASE, KNN_K = 2_000, 18_000, 10


def reconstructions(name, X16, part, lo, hi, pca) -> np.ndarray:
    """Reconstruction float32 de fenêtres de partitions diverses : échelles de leur partition."""
    if name.endswith("_dim"):
        out = np.empty(X16.shape, dtype=np.float32)
        for p in np.unique(part):
            sel = part == p
            out[sel] = F.reconstruct(name, X16[sel], lo[p], hi[p])
        return out
    return F.reconstruct(name, X16, pca=pca)


def knn_overlap(A: np.ndarray, B: np.ndarray, seed: int) -> float:
    """Part des KNN_K voisins cosinus de A retrouvés dans ceux de B (mêmes requêtes et base)."""
    rng = np.random.default_rng(seed)
    idx = rng.permutation(len(A))[: KNN_QUERIES + KNN_BASE]
    q, b = idx[:KNN_QUERIES], idx[KNN_QUERIES:]

    def top(M):
        M = M / np.linalg.norm(M, axis=1, keepdims=True)
        S = M[q] @ M[b].T
        return np.argpartition(-S, KNN_K, axis=1)[:, :KNN_K]

    ta, tb = top(A.astype(np.float32)), top(B.astype(np.float32))
    return float(np.mean([len(set(x) & set(y)) / KNN_K for x, y in zip(ta, tb, strict=True)]))


def fidelity(name, smp, lab_X16, lab_part, lo, hi, pca, seed) -> dict:
    X16, part = smp["X16"], smp["part"]
    rows = ~smp["fit_half"] if name.startswith("pca") else np.ones(len(X16), dtype=bool)
    orig = X16[rows].astype(np.float32)
    rec = reconstructions(name, X16[rows], part[rows], lo, hi, pca)
    cos = F.cosine(orig, rec)
    nerr = F.relative_norm_error(orig, rec)
    rec_lab = reconstructions(name, lab_X16, lab_part, lo, hi, pca)
    out = {
        "format": name,
        "n_echantillon": int(rows.sum()),
        "cos_min": float(np.nanmin(cos)),
        "cos_p1": float(np.nanquantile(cos, 0.01)),
        "cos_p5": float(np.nanquantile(cos, 0.05)),
        "cos_p50": float(np.nanquantile(cos, 0.50)),
        "norme_err_p50": float(np.nanquantile(nerr, 0.50)),
        "norme_err_p99": float(np.nanquantile(nerr, 0.99)),
        "norme_err_max": float(np.nanmax(nerr)),
        "cos_min_etiquetees": float(np.nanmin(F.cosine(lab_X16.astype(np.float32), rec_lab))),
        "knn10": knn_overlap(orig, rec, seed),
    }
    if name.startswith("pca"):
        out["variance_gardee"] = pca.explained(orig, int(name[3:]))
    return out


class Heads:
    """Têtes logistiques de chaque fold (et de tout `train`) apprises sur un X donné."""

    def __init__(self, X, y, groups, folds, train_all, cfg, seed):
        head = cfg["head"]
        self.models, self.C = [], {}
        for f, (tr, _) in enumerate(folds):
            C = choose_C("logistic", X, y, groups, tr, head["C_grid"], head["n_splits"], seed)
            self.models.append(fit_logistic(X[tr], y[tr], C, seed))
            self.C[f"fold{f}"] = C
        C = choose_C("logistic", X, y, groups, train_all, head["C_grid"], head["n_splits"], seed)
        self.full = fit_logistic(X[train_all], y[train_all], C, seed)
        self.C["train"] = C

    def oof(self, X, folds, n) -> np.ndarray:
        out = np.full(n, np.nan)
        for model, (_, te) in zip(self.models, folds, strict=True):
            out[te] = model.decision(X[te])
        return out


def metrics(y, s, rec, listened, folds_of, units_rec, min_p, threshold=None) -> dict:
    """Métriques d'un jeu de scores ; `threshold` : seuil donné (test), sinon croisé (cv)."""
    out = {"ap_fenetre": average_precision(y, s)}
    if threshold is None:
        out["ap_fenetre_moy_folds"] = fold_mean_ap(y, s, folds_of)[0]
        r = cross_fitted_recall(y, s, folds_of, min_p)
        out["rappel"], decided = r["recall"], r["decided"]
    else:
        decided = s >= threshold
        out["rappel"] = float(decided[y == 1].mean()) if (y == 1).any() else float("nan")
    by_rec = to_recordings(s, y, rec, listened=listened)
    out["ap_enregistrement"] = average_precision(by_rec["y"], by_rec["score"])
    return out, decided, by_rec


def recall_metric(y, d) -> float:
    y = np.asarray(y)
    return float(np.asarray(d)[y == 1].mean()) if (y == 1).any() else float("nan")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--encodeur", required=True)
    ap.add_argument("--travail", required=True, type=Path)
    ap.add_argument("--resultats", required=True, type=Path)
    ap.add_argument("--formats", nargs="*", default=list(F.FORMATS))
    ap.add_argument("--n-boot", type=int, default=None, help="défaut : benchmark.n_boot")
    ap.add_argument("--verifier", action="store_true", help="égalité avec oof_scores (f16)")
    args = ap.parse_args()
    t0 = time.time()
    cfg = load_config(detecteur="Blanci")
    seed = int(cfg["head"]["seed"])
    n_boot = args.n_boot or int(cfg["benchmark"]["n_boot"])
    min_p = max(cfg["benchmark"]["precisions"])  # plancher le plus exigeant des benchmarks
    work = args.travail / args.encodeur
    out = args.resultats / args.encodeur
    out.mkdir(parents=True, exist_ok=True)

    data = pd.read_parquet(work / "fenetres.parquet")
    X16 = np.load(work / "X16_fenetres.npy")
    mm = np.load(work / "minmax.npz")
    lo, hi = mm["lo"], mm["hi"]
    pz = np.load(work / "pca.npz")
    pca = F.Pca(pz["mean"], pz["components"])
    smp = dict(np.load(work / "echantillon.npz"))
    info = json.loads((work / "meta.json").read_text("utf-8"))
    for name in ("tailles.csv", "partitions.csv", "meta.json"):  # petits : gardés au dépôt
        shutil.copy(work / name, out / ("extraction.json" if name == "meta.json" else name))
    data[["window_id", "recording_id", "split", "fold", "y", "point", "gated"]].to_parquet(
        out / "fenetres.parquet", index=False
    )

    # --- Jeux ------------------------------------------------------------------------------------
    y = data["y"].to_numpy().astype(int)
    groups = data["point"].astype(str).to_numpy()
    rec = data["recording_id"].astype(str).to_numpy()
    listened = data["listened"].to_numpy(dtype=float)
    gated = data["gated"].to_numpy(dtype=bool)
    is_train = (data["split"] == "train").to_numpy()
    is_test = (data["split"] == "test").to_numpy()
    fold_of = data["fold"].to_numpy()
    folds = [
        (np.flatnonzero(is_train & (fold_of != f) & ~gated), np.flatnonzero(fold_of == f))
        for f in sorted(set(fold_of[is_train].tolist()))
    ]
    train_all = np.flatnonzero(is_train & ~gated)
    tr_idx, te_idx = np.flatnonzero(is_train), np.flatnonzero(is_test)
    print(
        f"{args.encodeur} : {len(tr_idx)} fenêtres cv ({int(y[tr_idx].sum())} positives, "
        f"{len(set(groups[tr_idx]))} micros), {len(te_idx)} test ({int(y[te_idx].sum())} "
        f"positives, {len(set(groups[te_idx]))} micros), {len(folds)} folds",
        flush=True,
    )

    # --- Fidélité --------------------------------------------------------------------------------
    fid = [fidelity(n, smp, X16, data["part"].to_numpy(), lo, hi, pca, seed) for n in args.formats]
    pd.DataFrame(fid).to_csv(out / "fidelite.csv", index=False)
    print(f"fidélité écrite ({time.time() - t0:.0f} s)", flush=True)

    # --- Têtes -----------------------------------------------------------------------------------
    X = {"f16": X16.astype(np.float32)}
    heads16 = Heads(X["f16"], y, groups, folds, train_all, cfg, seed)
    if args.verifier:
        ref = oof_scores(
            X["f16"][tr_idx],
            y[tr_idx],
            groups[tr_idx],
            cfg["head"]["n_splits"],
            "logistic",
            cfg["head"]["C_grid"],
            seed,
            gated=gated[tr_idx],
            assignment={
                str(g): int(f) for g, f in zip(groups[tr_idx], fold_of[tr_idx], strict=True)
            },
        ).values
        mine = heads16.oof(X["f16"], folds, len(y))[tr_idx]
        open_ = ~gated[tr_idx]  # fenêtres arrêtées : GATED_SCORE dans oof_scores
        gap = float(np.max(np.abs(ref[open_] - mine[open_])))
        print(
            f"vérification oof_scores : écart maximal {gap:.2e}, {int(gated.sum())} arrêtées",
            flush=True,
        )
        if gap > 1e-4:
            raise SystemExit("la boucle des folds ne redonne pas oof_scores")

    scores, C_all, rows = {}, {"f16": heads16.C}, []
    ref_cv = heads16.oof(X["f16"], folds, len(y))
    ref_test = heads16.full.decision(X["f16"][te_idx])
    for name in args.formats:
        if name == "f16":
            Xr, cases = X["f16"], {"reduit": heads16}
        else:
            Xr = reconstructions(name, X16, data["part"].to_numpy(), lo, hi, pca)
            hr = Heads(Xr, y, groups, folds, train_all, cfg, seed)
            C_all[name] = hr.C
            cases = {"reduit": hr}
            if not name.startswith("pca"):  # une tête float16 ne s'applique pas à k < dim
                cases["transfert"] = heads16
        for case, h in cases.items():
            s_cv = h.oof(Xr, folds, len(y))
            s_te = h.full.decision(Xr[te_idx])
            scores[(name, case)] = (s_cv, s_te)
            for split, idx, s, s_ref in (
                ("cv", tr_idx, s_cv[tr_idx], ref_cv[tr_idx]),
                ("test", te_idx, s_te, ref_test),
            ):
                th = th_ref = None
                if split == "test":  # seuil lu sur les scores hors-fold de train
                    th = recall_at_precision(y[tr_idx], s_cv[tr_idx], min_p)[1]
                    th_ref = recall_at_precision(y[tr_idx], ref_cv[tr_idx], min_p)[1]
                yy, gg, rr, ll, ff = y[idx], groups[idx], rec[idx], listened[idx], fold_of[idx]
                m, dec, by_rec = metrics(yy, s, rr, ll, ff, None, min_p, th)
                m_ref, dec_ref, by_rec_ref = metrics(yy, s_ref, rr, ll, ff, None, min_p, th_ref)
                pts = pd.Series(gg, index=rr)
                pts = pts[~pts.index.duplicated()]
                comps = {
                    "ap_fenetre": paired_bootstrap(yy, s, s_ref, gg, n_boot=n_boot, seed=seed),
                    "ap_enregistrement": paired_bootstrap(
                        by_rec["y"].to_numpy(),
                        by_rec["score"].to_numpy(),
                        by_rec_ref.set_index("recording_id")
                        .loc[by_rec["recording_id"], "score"]
                        .to_numpy(),
                        pts.loc[by_rec["recording_id"]].to_numpy(),
                        n_boot=n_boot,
                        seed=seed,
                    ),
                    "rappel": paired_bootstrap(
                        yy,
                        dec.astype(float),
                        dec_ref.astype(float),
                        gg,
                        recall_metric,
                        n_boot=n_boot,
                        seed=seed,
                    ),
                }
                for metric, value in m.items():
                    row = {
                        "format": name,
                        "cas": case,
                        "jeu": split,
                        "metrique": metric,
                        "valeur": value,
                        "f16": m_ref[metric],
                    }
                    if metric in comps:
                        c = comps[metric]
                        row |= {
                            "diff": c["diff"],
                            "lo": c["lo"],
                            "hi": c["hi"],
                            "p": c["p"],
                            "n_micros": c["n_units"],
                            "n_valid": c["n_valid"],
                        }
                    rows.append(row)
                if split == "cv":  # décisions changées au seuil (même seuil par fold : cv)
                    changed = int((dec != dec_ref).sum())
                    rows.append(
                        {
                            "format": name,
                            "cas": case,
                            "jeu": split,
                            "metrique": "decisions_changees",
                            "valeur": changed,
                            "f16": 0,
                        }
                    )
        pd.DataFrame(rows).to_csv(out / "tetes.csv", index=False)
        print(f"  {name} fait ({time.time() - t0:.0f} s)", flush=True)

    frame = data[["window_id", "split"]].copy()
    for (name, case), (s_cv, s_te) in scores.items():
        col = np.full(len(y), np.nan)
        col[tr_idx] = s_cv[tr_idx]
        col[te_idx] = s_te
        frame[f"{name}/{case}"] = col
    frame.to_parquet(work / "scores.parquet", index=False)  # gros : reste hors du dépôt
    (out / "C.json").write_text(json.dumps(C_all, indent=2), "utf-8")
    run = {
        "n_boot": n_boot,
        "precision_plancher": min_p,
        "graine": seed,
        "C_grid": cfg["head"]["C_grid"],
        "selection_rule": cfg["head"].get("selection_rule"),
        "extraction": info,
        "duree_s": round(time.time() - t0),
    }
    (out / "execution.json").write_text(json.dumps(run, indent=2, ensure_ascii=False), "utf-8")
    print(f"fini en {time.time() - t0:.0f} s → {out}", flush=True)


if __name__ == "__main__":
    main()
