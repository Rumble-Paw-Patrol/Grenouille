"""Jeu d'analyse du comparatif BlanciNet (Biophonia) contre Blancibird V0 (le nôtre).

Blancibird V0 : tête logistique sur les embeddings BirdNET 2.4 (`birdnet-bacpipe1.3.5`, tête v1
en base), prototype avant l'étude des encodeurs et des têtes.

Une ligne par fenêtre de 3 s, sur la grille de BlanciNet (débuts 0, 3, 6… s) :
- toutes les fenêtres des enregistrements présents dans les exports BlanciNet (dataset1 et
  dataset2) : avec son score (`bn`), ou sans, et alors BlanciNet est sûrement sous 0,1 (les
  exports gardent toutes les fenêtres à 0,1 ou plus d'un enregistrement traité) ;
- les fenêtres **annotées** des enregistrements absents des exports mais d'un relevé traité
  (même dossier de relevé qu'un enregistrement exporté) : BlanciNet y est sous 0,1 *si*
  Biophonia a traité tout le relevé (hypothèse, filtre dans la page).
Colonnes de score de Blancibird V0 (logits) : `v0_final` (tête finale, en-échantillon sur ce
qu'elle a vu) et `v0_hors_point` (tête de validation croisée qui n'a vu aucune fenêtre du point
d'écoute ; la tête finale pour un point jamais vu à l'entraînement : `oof_blancibird.py`).
Drapeaux : fenêtre du jeu d'entraînement (étiquetée ou négatif présumé), fenêtre qui en
chevauche une, point vu à l'entraînement. Vérité : notre annotation (`interval_labels`, la règle
de l'entraînement) et la vérification de Biophonia, chacune dans sa colonne.

Écrit `<reports>/comparaison_biophonia/analyse/` : `fenetres.parquet`, `enregistrements.parquet`,
`extraits.parquet`. Contrôle : sur les fenêtres de l'entraînement, `v0_hors_point` doit être le
score hors-fold de `oof_blancibird_v0.parquet` ; sinon rien n'est écrit.

    uv run python scripts/comparaison_biophonia/jeu_analyse.py
"""

from __future__ import annotations

import json
import os
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

os.environ.setdefault("KIT_DETECTEUR", "Blanci")  # détecteur du script (n° 228)
from kit.core.config import config_path, default_user_config, load_config
from kit.core.db import connect, window_id_for
from kit.core.detecteurs import detector_name
from kit.embedding.store import gated_mask
from kit.heads.head import Head
from kit.heads.signal_processing import apply_gate
from kit.inputs.dataset import current_labels, interval_labels, load_spans, recordings_table
from kit.inputs.qc import is_excluded
from kit.service import load_head, store_for

ENCODEUR, VERSION, NOM = "birdnet-bacpipe1.3.5", "v1", "Blancibird V0"
PAS_S = 3.0
UTC_OFFSET_H = -3
TOL = 1e-6


def releve(path: str) -> str:
    """Dossier de relevé d'un enregistrement (deuxième élément du chemin)."""
    parts = str(path).replace("\\", "/").split("/")
    return parts[1] if len(parts) > 1 else parts[0]


def grille(rec: pd.DataFrame, fin_bn: pd.Series) -> pd.DataFrame:
    """Fenêtres de 3 s aux débuts 0, 3, 6… s de chaque enregistrement (durée de l'inventaire,
    à défaut la dernière fenêtre BlanciNet)."""
    rows = []
    for rid, dur in zip(rec["recording_id"], rec["duration_s"], strict=True):
        if not np.isfinite(dur):
            dur = fin_bn.get(rid, PAS_S)
        n = int(np.floor((dur - PAS_S) / PAS_S + TOL)) + 1
        rows.append(pd.DataFrame({"recording_id": rid, "offset_s": np.arange(max(n, 0)) * PAS_S}))
    g = pd.concat(rows, ignore_index=True)
    g["window_id"] = [
        window_id_for(r, o) for r, o in zip(g["recording_id"], g["offset_s"], strict=True)
    ]
    return g.assign(dur_s=PAS_S)


def scores_v0(cfg, con, g: pd.DataFrame, out_dir: Path) -> pd.DataFrame:
    """Logits de la tête finale et de la tête hors point de chaque fenêtre de `g` trouvée dans
    le stock (même enregistrement, même début), lus par groupes de lignes (mémoire bornée)."""
    final, _ = load_head(con, ENCODEUR, VERSION)
    plis = out_dir / "plis_blancibird_v0"
    points = pd.read_csv(plis / "points.csv")
    folds = sorted(points["fold"].unique())
    heads = [final] + [Head.load(plis / f"fold_{k}") for k in folds]

    store = store_for(cfg, ENCODEUR)
    rec = recordings_table(con).drop_duplicates("recording_id").set_index("recording_id")
    wanted = rec.loc[g["recording_id"].unique()]
    paths, meta = store.load_meta({"dataset": sorted(wanted["dataset"].astype(str).unique()),
                                   "site": sorted(wanted["site"].unique())})  # fmt: skip
    meta = meta.assign(row=np.arange(len(meta)), cle=meta["offset_s"].round(2))
    hits = g.assign(cle=g["offset_s"].round(2)).merge(
        meta[["recording_id", "cle", "row"]], on=["recording_id", "cle"], how="inner"
    )
    hits = hits.drop_duplicates("window_id").sort_values("row")
    rows = hits["row"].to_numpy()
    passed = ~gated_mask(meta.iloc[rows])
    logits = np.full((len(rows), len(heads)), np.nan, dtype=np.float64)
    start = 0
    for path in paths:
        pf = pq.ParquetFile(path)
        for rg in range(pf.num_row_groups):
            n = pf.metadata.row_group(rg).num_rows
            lo, hi = np.searchsorted(rows, [start, start + n])
            if hi > lo:
                col = pf.read_row_group(rg, columns=["emb"]).column("emb").combine_chunks()
                emb = col.flatten().to_numpy(zero_copy_only=False).reshape(-1, col.type.list_size)
                E = emb[rows[lo:hi] - start]
                for j, h in enumerate(heads):
                    logits[lo:hi, j] = h.decision(E)
            start += n
    for j in range(len(heads)):
        logits[:, j] = apply_gate(logits[:, j], passed)
    fold_of = (
        hits[["recording_id"]]
        .merge(rec[["point"]], left_on="recording_id", right_index=True, how="left")["point"]
        .map(dict(zip(points["point"], points["fold"], strict=True)))
    )
    col_of = fold_of.map({k: j + 1 for j, k in enumerate(folds)}).fillna(0).astype(int).to_numpy()
    hors_point = logits[np.arange(len(rows)), col_of]
    return pd.DataFrame({
        "window_id": hits["window_id"].to_numpy(),
        "v0_final": logits[:, 0],
        "v0_hors_point": hors_point,
        "point_vu": col_of > 0,
    })  # fmt: skip


def extraits(con) -> pd.DataFrame:
    """Les extraits écoutés (30 s), avec leur origine (file ou tirage du plan)."""
    raw = pd.read_sql_query(
        "SELECT span_id, recording_id, start_s, end_s, annotator, source, conditions FROM spans",
        con,
    )
    motif = raw["conditions"].map(
        lambda c: (json.loads(c) or {}).get("candidate_reason") if c else None
    )
    origine = motif.fillna("").str.split("/").str[0].replace("", "sans motif")
    return raw.drop(columns="conditions").assign(motif=motif, origine=origine)


def main() -> None:
    if (nom := detector_name()).lower() != "blanci":  # X19 de l'audit de portabilité
        raise SystemExit(f"script propre à Blanci (comparaison avec BlanciNet) : refusé pour {nom}")
    cfg = load_config(default_user_config())
    con = connect(config_path(cfg, "db"))
    out_dir = config_path(cfg, "reports") / "comparaison_biophonia"
    dest = out_dir / "analyse"
    dest.mkdir(parents=True, exist_ok=True)

    bn = pd.read_sql_query(
        "SELECT w.window_id, w.recording_id, w.offset_s, s.score AS bn FROM scores s "
        "JOIN windows w USING (window_id) WHERE s.model_id = 'blancinet'",
        con,
    )
    print(f"BlanciNet : {len(bn)} fenêtres, {bn['recording_id'].nunique()} enregistrements")
    rec = recordings_table(con).drop_duplicates("recording_id").reset_index(drop=True)
    rec["releve"] = rec["path"].map(releve)
    exportes = set(bn["recording_id"])
    releves = set(rec.loc[rec["recording_id"].isin(exportes), "releve"])
    sp = extraits(con)
    rec["statut_bn"] = np.where(
        rec["recording_id"].isin(exportes),
        "exporte",
        np.where(rec["releve"].isin(releves), "releve_traite_absent", "hors_perimetre"),
    )
    absents_annotes = rec[
        (rec["statut_bn"] == "releve_traite_absent") & rec["recording_id"].isin(sp["recording_id"])
    ]
    perimetre = rec[rec["recording_id"].isin(exportes) | rec.index.isin(absents_annotes.index)]
    g = grille(perimetre, bn.groupby("recording_id")["offset_s"].max() + PAS_S)
    print(f"grille : {len(g)} fenêtres sur {g['recording_id'].nunique()} enregistrements")

    # Notre annotation (règle de l'entraînement) et l'extrait qui contient chaque fenêtre.
    spans, intervals = load_spans(con)
    ann = interval_labels(spans, intervals, g[["window_id", "recording_id", "offset_s", "dur_s"]])
    ann = ann[["window_id", "label", "quality"]].rename(
        columns={"label": "annotation", "quality": "annotation_qualite"}
    )
    m = g[["window_id", "recording_id", "offset_s"]].merge(
        sp[["span_id", "recording_id", "start_s", "end_s"]], on="recording_id"
    )
    # L'extrait qui recouvre le plus la fenêtre, le plus récent à égalité (comme la règle des
    # labels pour une fenêtre à cheval sur deux extraits voisins).
    m["recouvre"] = np.minimum(m["offset_s"] + PAS_S, m["end_s"]) - np.maximum(
        m["offset_s"], m["start_s"]
    )
    m = m[m["recouvre"] > 0.01].sort_values(["recouvre", "span_id"])
    m = m.drop_duplicates("window_id", keep="last")
    g = g.merge(ann, on="window_id", how="left").merge(
        m[["window_id", "span_id"]], on="window_id", how="left"
    )
    # Les fenêtres annotées seulement, pour les enregistrements absents des exports.
    absent = g["recording_id"].isin(absents_annotes["recording_id"])
    g = g[~absent | g["annotation"].notna()].reset_index(drop=True)

    # Vérifications de Biophonia (labels importés avec les exports).
    lab = current_labels(con)
    bio = lab[lab["source"] == "import"][["window_id", "label", "species"]].rename(
        columns={"label": "verif_biophonia", "species": "verif_biophonia_espece"}
    )
    g = g.merge(bn[["window_id", "bn"]], on="window_id", how="left").merge(
        bio, on="window_id", how="left"
    )

    # Scores de Blancibird V0 et place de chaque fenêtre dans son entraînement.
    v0 = scores_v0(cfg, con, g, out_dir)
    g = g.merge(v0, on="window_id", how="left")
    oof = pd.read_parquet(out_dir / "oof_blancibird_v0.parquet")
    commun = g.merge(oof[["window_id", "score_oof"]], on="window_id")
    ecart = np.nanmax(np.abs(commun["v0_hors_point"] - commun["score_oof"]))
    print(f"contrôle hors point = hors-fold sur {len(commun)} fenêtres : écart max {ecart:.2e}")
    if not ecart < 1e-3:
        raise SystemExit("les têtes de fold ne redonnent pas les scores hors-fold : rien écrit")
    vus = oof.set_index("window_id")
    g["entrainement"] = g["window_id"].map(
        lambda w: ("presume" if vus.at[w, "presumed"] else "etiquete") if w in vus.index else ""
    )
    cles = set(zip(oof["recording_id"], oof["offset_s"].round(2), strict=True))
    voisine = [
        any((r, round(o + d, 2)) in cles for d in (-1.5, 0.0, 1.5))
        for r, o in zip(g["recording_id"], g["offset_s"], strict=True)
    ]
    g["chevauche_entrainement"] = np.array(voisine) & (g["entrainement"] == "")

    # Enregistrements : lieu, heure locale, drapeaux.
    r = perimetre.copy()
    debut = pd.to_datetime(r["start_utc"], utc=True) + pd.Timedelta(hours=UTC_OFFSET_H)
    r = r.assign(
        debut_local=debut.dt.tz_localize(None),
        fichier=r["path"].map(lambda p: Path(str(p).replace("\\", "/")).name),
        ecarte_qc=r["qc_flags"].map(is_excluded),
    )[["recording_id", "fichier", "releve", "dataset", "site", "mic_id", "point",
       "debut_local", "duration_s", "ecarte_qc", "statut_bn"]]  # fmt: skip

    g.to_parquet(dest / "fenetres.parquet", index=False)
    r.to_parquet(dest / "enregistrements.parquet", index=False)
    sp[sp["recording_id"].isin(r["recording_id"])].to_parquet(
        dest / "extraits.parquet", index=False
    )
    n_ann = g["annotation"].notna().sum()
    print(
        f"écrit : {dest} — {len(g)} fenêtres ({g['bn'].notna().sum()} avec score BlanciNet, "
        f"{g['v0_final'].notna().sum()} avec score {NOM}, {n_ann} annotées, "
        f"{g['verif_biophonia'].notna().sum()} vérifiées par Biophonia), {len(r)} enregistrements"
    )


if __name__ == "__main__":
    main()
