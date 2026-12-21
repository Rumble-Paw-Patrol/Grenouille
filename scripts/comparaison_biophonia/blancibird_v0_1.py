"""Blancibird V0.1 : la tête de Blancibird V0 (logistique sur BirdNET 2.4, `birdnet-bacpipe1.3.5`)
réentraînée selon le plan d'annotation, puis jugée sur le jeu de test avec BlanciNet.

Entraînement : les seuls extraits du lot 1 (tirage aléatoire stratifié du plan, `lot1/…`),
annotés par Léonard, toutes les fenêtres du stock (pas 1,5 s) qu'ils étiquettent par la règle des
intervalles (`interval_labels`) ; fenêtres incertaines et bords écartés. Aucun négatif présumé,
aucun label de fenêtre (ni les vérifications de BV des Excel BlanciNet, ni les signalements),
aucune écoute ciblée. C choisi par validation croisée groupée par point d'écoute ; seuil à
précision 0,5 sur les scores hors-fold du lot 1 (jamais sur le test).

Test : les extraits de `test_v1/…` (niveau 1 : nouveaux points de sites connus ; niveau 2 : un
site entier tenu à l'écart, RNRT ; niveau 3 : stations 2023-2024), jamais vus. Contrôle : aucun
point ni enregistrement commun avec le lot 1, sinon rien n'est écrit. Fenêtres de la grille de
BlanciNet (débuts 0, 3, 6… s) pour comparer les mêmes fenêtres ; score BlanciNet pris dans
`analyse/fenetres.parquet` (`jeu_analyse.py`) : exporté (≥ 0,1), ou 0 si l'enregistrement est
exporté sans cette fenêtre (sous 0,1 sûr) ou absent d'un relevé traité (sous 0,1 supposé :
Biophonia aurait traité tout le relevé, à confirmer). Blancibird V0 à titre de repère : tête
finale (elle a vu test_v1) et tête hors point.

Écrit `<reports>/comparaison_biophonia/blancibird_v0_1/` : `tete/` (la tête, non enregistrée
en base : `kit blanci score` garde sa tête par défaut), `oof_lot1.parquet`, `test.parquet`,
`resume.json`.

V0.2 (`--bv`) : la même, plus les vérifications de BV (labels `import` des Excel BlanciNet, Benoît)
hors des points de test, fenêtre du stock de même début ; blanci → positive, le reste négatif. Le
lot 1 l'emporte sur une fenêtre commune. Seuil choisi sur les scores hors-fold de tout le jeu
d'entraînement, vérifications comprises. Écrit alors `blancibird_v0_2/`. Le score de la tête
entraînée est la colonne `modele`.

Autre encodeur (`--encodeur`, `--racine` du stock, `--nom`) : même protocole ; si ses fenêtres ne
font pas 3 s, il est jugé sur les fenêtres de 3 s de V0.1 (`blancibird_v0_1/test.parquet`), score
= maximum de ses fenêtres qui en recouvrent au moins 1,5 s. Blanciperch V0 :
`--encodeur perch_v2-bacpipe1.3.5 --racine F:/data/embeddings --nom "Blanciperch V0"`.

    uv run python scripts/comparaison_biophonia/blancibird_v0_1.py [--bv]
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.special import expit
from sklearn.metrics import average_precision_score, roc_auc_score

os.environ.setdefault("KIT_DETECTEUR", "Blanci")  # détecteur du script (n° 228)
from kit.core.config import config_path, default_user_config, load_config
from kit.core.db import connect
from kit.core.detecteurs import detector_name
from kit.embedding.store import EmbeddingStore, gated_mask
from kit.evaluation.evaluate import recall_at_precision
from kit.heads.head import oof_scores, train_head
from kit.heads.signal_processing import apply_gate
from kit.inputs.dataset import (
    EXCLUDED_LABELS,
    POSITIVE_LABELS,
    current_labels,
    interval_labels,
    load_spans,
    recordings_table,
)
from kit.service import encoder_params, store_for

ENCODEUR = "birdnet-bacpipe1.3.5"
ANNOTATEUR = "Léonard"
PRECISION = 0.5
B_BOOT = 1000
GRAINE = 0


def extraits_du_plan(spans: pd.DataFrame, origine: str) -> pd.DataFrame:
    """Extraits d'une origine du plan (`lot1`, `test_v1`) annotés par Léonard, avec niveau."""
    motif = spans["conditions"].map(
        lambda c: (json.loads(c) or {}).get("candidate_reason") if c else None
    )
    out = spans.assign(motif=motif)
    out = out[out["motif"].fillna("").str.startswith(origine + "/")]
    out = out[out["auteur"] == ANNOTATEUR]
    return out.assign(niveau=out["motif"].str.split("/").str[1] if origine == "test_v1" else "")


def fenetres_etiquetees(con, store, plan, tous_spans, intervals, window_s: float):
    """(fenêtres du stock contenues dans les extraits `plan` et étiquetées, embeddings),
    incertaines écartées. L'étiquette suit la règle des intervalles sur toutes les écoutes de
    l'enregistrement (une réécoute plus récente du même passage l'emporte)."""
    rec = recordings_table(con).drop_duplicates("recording_id").set_index("recording_id")
    wanted = rec.loc[rec.index.intersection(plan["recording_id"].unique())]
    paths, meta = store.load_meta(
        {
            "dataset": sorted(wanted["dataset"].astype(str).unique()),
            "site": sorted(wanted["site"].dropna().unique()),
        }
    )
    meta = meta.reset_index(drop=True).assign(row=lambda m: m.index)
    grid = meta[meta["recording_id"].isin(set(plan["recording_id"]))]
    grid = grid[["window_id", "recording_id", "offset_s", "row"]].assign(dur_s=window_s)
    # L'extrait du plan (30 s) qui contient chaque fenêtre.
    m = grid.merge(
        plan[["span_id", "recording_id", "start_s", "end_s", "niveau", "motif"]],
        on="recording_id",
    )
    m = m[(m["offset_s"] >= m["start_s"] - 1e-6) & (m["offset_s"] + window_s <= m["end_s"] + 1e-6)]
    m = m.drop_duplicates("window_id", keep="last")
    autour = tous_spans[tous_spans["recording_id"].isin(set(m["recording_id"]))]
    lab = interval_labels(autour, intervals, m[["window_id", "recording_id", "offset_s", "dur_s"]])
    lab = lab[~lab["label"].isin(EXCLUDED_LABELS)]
    lab = lab.merge(m[["window_id", "row", "span_id", "niveau", "motif"]], on="window_id")
    lab = lab.sort_values("row")
    rows = lab["row"].to_numpy()
    X = store.load_rows(paths, rows)
    lab["gated"] = np.asarray(gated_mask(meta.iloc[rows]))
    lab = lab.merge(rec[["point", "site"]], left_on="recording_id", right_index=True, how="left")
    return lab.reset_index(drop=True), X


def verifications_bv(con, store, exclus: set[str]):
    """V0.2 : les vérifications de BV (labels `import` des Excel BlanciNet), fenêtre du stock de
    même début, hors des points `exclus` (ceux du test) ; blanci → 1, le reste → 0."""
    lab = current_labels(con)
    lab = lab[lab["source"] == "import"]
    rec = recordings_table(con).drop_duplicates("recording_id").set_index("recording_id")
    lab = lab.merge(rec[["point", "site"]], left_on="recording_id", right_index=True)
    lab = lab[~lab["point"].isin(exclus) & ~lab["label"].isin(EXCLUDED_LABELS)]
    wanted = rec.loc[rec.index.intersection(lab["recording_id"].unique())]
    paths, meta = store.load_meta(
        {
            "dataset": sorted(wanted["dataset"].astype(str).unique()),
            "site": sorted(wanted["site"].dropna().unique()),
        }
    )
    meta = meta.reset_index(drop=True)
    meta = meta.assign(row=np.arange(len(meta)), cle=meta["offset_s"].round(2))
    hits = lab.drop(columns="window_id").assign(cle=lab["offset_s"].round(2))
    hits = hits.merge(meta[["recording_id", "cle", "row", "window_id"]], on=["recording_id", "cle"])
    hits = hits.drop_duplicates("window_id").sort_values("row")
    rows = hits["row"].to_numpy()
    hits["y"] = hits["label"].isin(POSITIVE_LABELS).astype(int)
    hits["gated"] = np.asarray(gated_mask(meta.iloc[rows]))
    hits = hits.assign(span_id=np.nan, niveau="", motif="verif_bv")
    cols = ["window_id", "recording_id", "offset_s", "label", "y", "row", "span_id", "niveau",
            "motif", "gated", "point", "site"]  # fmt: skip
    return hits[cols].reset_index(drop=True), store.load_rows(paths, rows)


def sur_grille_3s(con, store, plan, head, grille: pd.DataFrame, window_s: float) -> np.ndarray:
    """Score de chaque fenêtre de 3 s de `grille` : maximum de la tête sur les fenêtres du stock
    (durée `window_s`) du même enregistrement qui la recouvrent d'au moins 1,5 s ; NaN sinon."""
    rec = recordings_table(con).drop_duplicates("recording_id").set_index("recording_id")
    wanted = rec.loc[rec.index.intersection(plan["recording_id"].unique())]
    paths, meta = store.load_meta(
        {
            "dataset": sorted(wanted["dataset"].astype(str).unique()),
            "site": sorted(wanted["site"].dropna().unique()),
        }
    )
    meta = meta.reset_index(drop=True)
    meta = meta.assign(row=np.arange(len(meta)))
    m = meta[meta["recording_id"].isin(set(grille["recording_id"]))]
    rows = m["row"].to_numpy()
    s = apply_gate(head.decision(store.load_rows(paths, rows)), ~gated_mask(m))
    sc = m[["recording_id", "offset_s"]].assign(s=expit(s)).rename(columns={"offset_s": "o"})
    j = grille[["recording_id", "offset_s"]].reset_index().merge(sc, on="recording_id")
    recouvre = np.minimum(j["offset_s"] + 3.0, j["o"] + window_s) - np.maximum(
        j["offset_s"], j["o"]
    )
    j = j[recouvre >= 1.5 - 1e-6]
    best = j.groupby("index")["s"].max()
    return best.reindex(range(len(grille))).to_numpy()


def boot_ap(y, a, b, groups, seed=GRAINE) -> dict:
    """Écart d'AP a − b, bootstrap apparié par point d'écoute (B = 1 000)."""
    rng = np.random.default_rng(seed)
    idx_of = [np.flatnonzero(groups == g) for g in np.unique(groups)]
    d = []
    for _ in range(B_BOOT):
        idx = np.concatenate([idx_of[k] for k in rng.integers(0, len(idx_of), len(idx_of))])
        if 0 < y[idx].sum() < len(idx):
            d.append(
                average_precision_score(y[idx], a[idx]) - average_precision_score(y[idx], b[idx])
            )
    d = np.sort(d)
    p = float(min(1, 2 * min((d <= 0).mean(), (d >= 0).mean())))
    return {
        "ecart": float(average_precision_score(y, a) - average_precision_score(y, b)),
        "ic95": [float(np.quantile(d, 0.025)), float(np.quantile(d, 0.975))],
        "p": p,
    }


def mesures(df: pd.DataFrame, cols: list[str]) -> dict:
    """AP, AUC et effectifs de chaque score sur les fenêtres `df` (y connu)."""
    y = df["y"].to_numpy()
    out = {
        "fenetres": int(len(df)),
        "positives": int(y.sum()),
        "points": int(df["point"].nunique()),
        "extraits": int(df["span_id"].nunique()),
    }
    if 0 < y.sum() < len(y):
        for c in cols:
            out[f"AP {c}"] = float(average_precision_score(y, df[c]))
            out[f"AUC {c}"] = float(roc_auc_score(y, df[c]))
    return out


def main() -> None:
    if (nom := detector_name()).lower() != "blanci":  # X19 de l'audit de portabilité
        raise SystemExit(f"script propre à Blanci (comparaison avec BlanciNet) : refusé pour {nom}")
    ap = argparse.ArgumentParser(description=__doc__.split(chr(10) * 2)[0])
    ap.add_argument("--bv", action="store_true", help="V0.2 : ajoute les vérifications de BV")
    ap.add_argument("--encodeur", default=ENCODEUR)
    ap.add_argument("--racine", help="dossier du stock d'embeddings (défaut : paths.embeddings)")
    ap.add_argument("--nom", help="nom public (défaut : Blancibird V0.1 ou V0.2)")
    args = ap.parse_args()
    version = "0_2" if args.bv else "0_1"
    nom = args.nom or f"Blancibird V{version.replace('_', '.')}"
    dossier = nom.lower().replace(" ", "_").replace(".", "_")
    cfg = load_config(default_user_config())
    con = connect(config_path(cfg, "db"))
    head_cfg = cfg["head"]
    window_s = encoder_params(con, args.encodeur)["window_s"]
    store = (
        EmbeddingStore(Path(args.racine), args.encodeur)
        if args.racine
        else store_for(cfg, args.encodeur)
    )
    spans, intervals = load_spans(con)
    raw = pd.read_sql_query("SELECT span_id, conditions, annotator AS auteur FROM spans", con)
    spans = spans.merge(raw, on="span_id", how="left")
    lot1, test = extraits_du_plan(spans, "lot1"), extraits_du_plan(spans, "test_v1")

    tr, X = fenetres_etiquetees(con, store, lot1, spans, intervals, window_s)
    te, Xt = fenetres_etiquetees(con, store, test, spans, intervals, window_s)
    communs = set(tr["point"]) & set(te["point"])
    if communs or set(tr["recording_id"]) & set(te["recording_id"]):
        raise SystemExit(f"le lot 1 et test_v1 partagent des points : {sorted(communs)[:10]}")
    print(
        f"lot 1 : {len(lot1)} extraits, {len(tr)} fenêtres, {int(tr['y'].sum())} positives, "
        f"{tr['point'].nunique()} points"
    )
    print(
        f"test_v1 : {len(test)} extraits, {len(te)} fenêtres, {int(te['y'].sum())} positives, "
        f"{te['point'].nunique()} points"
    )
    if args.bv:
        bv, Xb = verifications_bv(con, store, set(te["point"]))
        bv = bv[~bv["window_id"].isin(set(tr["window_id"]))]  # le lot 1 l'emporte
        Xb = Xb[bv.index.to_numpy()]
        tr = pd.concat([tr, bv.reset_index(drop=True)], ignore_index=True)
        X = np.concatenate([X, Xb])
        print(f"vérifications de BV ajoutées : {len(bv)} fenêtres, {int(bv['y'].sum())} positives")

    y, groups, gated = (
        tr["y"].to_numpy().astype(int),
        tr["point"].to_numpy(),
        tr["gated"].to_numpy(),
    )
    oof = oof_scores(
        X,
        y,
        groups,
        n_splits=head_cfg["n_splits"],
        C_grid=head_cfg["C_grid"],
        seed=head_cfg["seed"],
        gated=gated,
    )
    finite = np.isfinite(oof.values)
    recall, seuil = recall_at_precision(y[finite], oof.values[finite], PRECISION)
    head = train_head(X, y, groups, head_cfg["C_grid"], seed=head_cfg["seed"], gated=gated)
    ap_oof = average_precision_score(y[finite], oof.values[finite])
    print(
        f"seuil à précision {PRECISION} (hors-fold, lot 1) : logit {seuil:.3f}, "
        f"rappel {recall:.2f} ; AP hors-fold fenêtres {ap_oof:.3f}"
    )

    te["modele"] = expit(apply_gate(head.decision(Xt), ~te["gated"].to_numpy()))

    out = config_path(cfg, "reports") / "comparaison_biophonia" / dossier
    out.mkdir(parents=True, exist_ok=True)
    head.meta |= {
        "nom": nom,
        "encoder_id": args.encodeur,
        "threshold": float(seuil),
        "min_precision": PRECISION,
        "recall_at_threshold": float(recall),
        "entrainement": "lot1 (Léonard), sans négatifs présumés"
        + (" ; + vérifications de BV hors points de test" if args.bv else ""),
        "test": "test_v1",
    }
    head.save(out / "tete")
    # Scores sur les fenêtres natives de l'encodeur (sa propre grille), étiquetées par la même
    # règle des intervalles : la comparaison sans conversion de fenêtres.
    te[["window_id", "recording_id", "offset_s", "label", "y", "span_id", "niveau", "point",
        "site", "modele"]].to_parquet(out / "test_natif.parquet")  # fmt: skip
    tr.assign(oof=oof.values).drop(columns=["gated"]).to_parquet(out / "oof_lot1.parquet")

    # Comparaison sur la grille de BlanciNet (débuts multiples de 3 s).
    an = pd.read_parquet(
        config_path(cfg, "reports") / "comparaison_biophonia" / "analyse" / "fenetres.parquet",
        columns=["window_id", "bn", "v0_final", "v0_hors_point"],
    )
    st = pd.read_parquet(
        config_path(cfg, "reports")
        / "comparaison_biophonia"
        / "analyse"
        / "enregistrements.parquet",
        columns=["recording_id", "statut_bn"],
    )
    if abs(window_s - 3.0) < 1e-9:
        grille = te[(te["offset_s"] / 3.0).round(6) % 1 == 0].copy()
        grille = grille.merge(an, on="window_id", how="left")
        grille = grille.merge(st, on="recording_id", how="left")
        grille["statut_bn"] = grille["statut_bn"].fillna("hors_perimetre")
        grille["blancinet"] = grille["bn"].fillna(0.0)
        for c in ("v0_final", "v0_hors_point"):
            grille[c] = expit(grille[c])
    else:
        # Fenêtres plus longues que 3 s : mêmes fenêtres de 3 s que V0.1 (vérité, BlanciNet),
        # score = maximum des fenêtres de l'encodeur qui en couvrent au moins la moitié.
        ref = config_path(cfg, "reports") / "comparaison_biophonia" / "blancibird_v0_1"
        grille = pd.read_parquet(ref / "test.parquet").drop(columns="modele")
        grille["modele"] = sur_grille_3s(con, store, test, head, grille, window_s)
        manque = int(grille["modele"].isna().sum())
        print(f"fenêtres de 3 s sans fenêtre de l'encodeur : {manque}")
        grille = grille[grille["modele"].notna()].assign(gated=False)
    grille.drop(columns=["gated"]).to_parquet(out / "test.parquet")

    resume = {
        "lot1": {
            "extraits": int(len(lot1)),
            "fenetres": int(len(tr)),
            "positives": int(y.sum()),
            "points": int(tr["point"].nunique()),
            "seuil_logit": float(seuil),
            "seuil_prob": float(expit(seuil)),
            "rappel_au_seuil_hors_fold": float(recall),
            "AP hors-fold": float(ap_oof),
        }
    }
    resume[f"test_v1, {nom} seul"] = {
        n: mesures(g, ["modele"]) for n, g in [("tous", grille), *grille.groupby("niveau")]
    }
    bn = grille[grille["statut_bn"] != "hors_perimetre"]
    cols = ["modele", "blancinet", "v0_hors_point", "v0_final"]
    resume["test_v1, périmètre BlanciNet"] = {
        n: mesures(g, cols) for n, g in [("tous", bn), *bn.groupby("niveau")]
    }
    sur = bn[bn["statut_bn"] == "exporte"]
    resume["test_v1, enregistrements exportés seulement"] = mesures(sur, cols)
    yb, gb = bn["y"].to_numpy(), bn["point"].to_numpy()
    resume[f"écart d'AP {nom} − BlanciNet (fenêtres)"] = boot_ap(
        yb, bn["modele"].to_numpy(), bn["blancinet"].to_numpy(), gb
    )
    ex = bn.groupby("span_id").agg(
        y=("y", "max"),
        modele=("modele", "max"),
        blancinet=("blancinet", "max"),
        point=("point", "first"),
    )
    resume["test_v1, périmètre BlanciNet, extraits"] = mesures(
        ex.reset_index().assign(span_id=ex.index), ["modele", "blancinet"]
    )
    resume[f"écart d'AP {nom} − BlanciNet (extraits)"] = boot_ap(
        ex["y"].to_numpy(),
        ex["modele"].to_numpy(),
        ex["blancinet"].to_numpy(),
        ex["point"].to_numpy(),
    )
    # Faux positifs à rappel égal : au rappel maximal de BlanciNet (positifs ≥ 0,1).
    pos, neg = bn[bn["y"] == 1], bn[bn["y"] == 0]
    if len(pos):
        r_bn = float((pos["blancinet"] > 0).mean())
        k = int(np.ceil(r_bn * len(pos)))
        t = np.sort(pos["modele"].to_numpy())[::-1][k - 1] if k else 1.0
        resume["à rappel égal"] = {
            "rappel BlanciNet au plus (≥ 0,1)": r_bn,
            "positives BlanciNet sous 0,1": int((pos["blancinet"] == 0).sum()),
            "faux positifs BlanciNet ≥ 0,1": int((neg["blancinet"] > 0).sum()),
            f"faux positifs {nom} au même rappel": int((neg["modele"] >= t).sum()),
            f"positives {nom} sous son seuil": int((pos["modele"] < expit(seuil)).sum()),
            f"faux positifs {nom} au seuil": int((neg["modele"] >= expit(seuil)).sum()),
            "faux positifs BlanciNet ≥ 0,5": int((neg["blancinet"] >= 0.5).sum()),
            "positives BlanciNet sous 0,5": int((pos["blancinet"] < 0.5).sum()),
            "négatifs": int(len(neg)),
        }
    (out / "resume.json").write_text(json.dumps(resume, indent=1, ensure_ascii=False), "utf-8")
    print(f"résumé : {out / 'resume.json'}")
    print(f"écrit : {out}")


if __name__ == "__main__":
    main()
