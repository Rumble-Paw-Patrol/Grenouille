"""Fichier brut du comparatif BlanciNet (Biophonia) contre notre détecteur : une ligne par fenêtre
scorée par BlanciNet.

Fenêtres : toutes celles du modèle `blancinet` en base (imports de
`All_detections_blancinet_v0.1.0_dataset1BV.xlsx` et `…_dataset2_verifBV.xlsx` par
`importer_blancinet.py`, fenêtres de 3 s, scores ≥ 0,1 seulement).
Colonnes :
- la fenêtre : `window_id`, `recording_id`, `fichier`, `chemin`, `dataset`, `site`, `mic_id`,
  `point`, `debut_enregistrement_utc`, `duree_enregistrement_s`, `qc_flags`, `debut_s`,
  `fin_s`, `heure_locale` (UTC−3) ;
- `score_blancinet` et la vérification de Biophonia importée avec (`verif_biophonia`,
  `verif_biophonia_commentaire`) ;
- `score_modele` : probabilité de la tête (`--encodeur`, `--tete`) sur la fenêtre de même
  début et de même durée du stock (grille 3 s au pas de 1,5 s pour BirdNET : elle contient
  celle de BlanciNet) ; vide si le stock n'a pas la fenêtre ;
- notre annotation, par la règle de l'entraînement (`interval_labels`) : `annotation`
  (vide = fenêtre jamais écoutée), `annotation_y`, `annotation_qualite`,
  `annotation_commentaire`, et l'extrait qui la contient (`extrait_id`, `extrait_file`,
  le motif de tirage `extrait_motif`).

Aucun filtre ni choix d'analyse : la question des fenêtres vues à l'entraînement vient après.
Lecture seule de la base et du stock ; écrit `<reports>/comparaison_biophonia/`.

    uv run python scripts/comparaison_biophonia/fenetres_blancinet.py
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

import pandas as pd
from scipy.special import expit

os.environ.setdefault("KIT_DETECTEUR", "Blanci")  # détecteur du script (n° 228)
from kit.core.config import config_path, default_user_config, load_config
from kit.core.db import connect
from kit.core.detecteurs import detector_name
from kit.embedding.store import gated_mask
from kit.heads.signal_processing import apply_gate
from kit.inputs.dataset import current_labels, interval_labels, load_spans, recordings_table
from kit.service import load_head, store_for

UTC_OFFSET_H = -3
# Noms publics des modèles du projet (encodeur, version interne de la tête) → nom de fichier.
NOMS = {("birdnet-bacpipe1.3.5", "v1"): "blancibird_v0"}


def fenetres_blancinet(con) -> pd.DataFrame:
    """Les fenêtres scorées par BlanciNet, avec leur score."""
    return pd.read_sql_query(
        "SELECT w.window_id, w.recording_id, w.offset_s, w.dur_s, s.score AS score_blancinet "
        "FROM scores s JOIN windows w USING (window_id) WHERE s.model_id = 'blancinet'",
        con,
    )


def verifications_biophonia(con, window_ids: set[str]) -> pd.DataFrame:
    """Les vérifications de Biophonia importées avec l'Excel (labels `source = 'import'`)."""
    lab = current_labels(con)
    lab = lab[(lab["source"] == "import") & lab["window_id"].isin(window_ids)]
    return lab[["window_id", "label", "comment"]].rename(
        columns={"label": "verif_biophonia", "comment": "verif_biophonia_commentaire"}
    )


def scores_modele(cfg, con, fen: pd.DataFrame, encodeur: str, tete: str) -> pd.DataFrame:
    """Probabilité de la tête sur les fenêtres du stock de même début et de même durée."""
    head, params = load_head(con, encodeur, tete)
    store = store_for(cfg, encodeur)
    rec = recordings_table(con).set_index("recording_id")
    wanted = rec.loc[rec.index.intersection(fen["recording_id"].unique())]
    filters = {
        "dataset": sorted(wanted["dataset"].astype(str).unique()),
        "site": sorted(wanted["site"].dropna().unique()),
    }
    paths, meta = store.load_meta(filters)
    meta = meta.reset_index(drop=True).assign(row=lambda m: m.index)
    meta["cle"] = meta["offset_s"].round(2)
    fen = fen.assign(cle=fen["offset_s"].round(2))
    hits = fen.merge(meta[["recording_id", "cle", "row"]], on=["recording_id", "cle"], how="inner")
    hits = hits.drop_duplicates("window_id")
    emb = store.load_rows(paths, hits["row"].to_numpy())
    passed = ~gated_mask(meta.iloc[hits["row"].to_numpy()])
    scores = apply_gate(head.decision(emb), passed)
    out = pd.DataFrame(
        {
            "window_id": hits["window_id"].to_numpy(),
            "score_modele": expit(scores),
            "score_modele_logit": scores,
        }
    )
    out.attrs["tete"] = f"{encodeur} {params['version']}"
    return out


def annotations(con, fen: pd.DataFrame) -> pd.DataFrame:
    """Notre annotation de chaque fenêtre écoutée, par la règle de l'entraînement."""
    spans, intervals = load_spans(con)
    lab = interval_labels(spans, intervals, fen[["window_id", "recording_id", "offset_s", "dur_s"]])
    lab = lab.rename(
        columns={
            "label": "annotation",
            "y": "annotation_y",
            "quality": "annotation_qualite",
            "comment": "annotation_commentaire",
        }
    )
    # L'extrait (30 s) qui contient la fenêtre : le plus récent.
    raw = pd.read_sql_query(
        "SELECT span_id, recording_id, start_s, end_s, conditions FROM spans", con
    )
    motif = raw["conditions"].map(
        lambda c: (json.loads(c) or {}).get("candidate_reason") if c else None
    )
    raw = raw.assign(extrait_motif=motif, extrait_file=motif.str.split("/").str[0]).drop(
        columns="conditions"
    )
    m = fen[["window_id", "recording_id", "offset_s", "dur_s"]].merge(raw, on="recording_id")
    m = m[(m["offset_s"] < m["end_s"]) & (m["offset_s"] + m["dur_s"] > m["start_s"])]
    m = m.sort_values("span_id").drop_duplicates("window_id", keep="last")
    m = m[["window_id", "span_id", "extrait_file", "extrait_motif"]].rename(
        columns={"span_id": "extrait_id"}
    )
    return lab.drop(columns=["recording_id", "offset_s"]).merge(m, on="window_id", how="outer")


def main() -> None:
    if (nom := detector_name()).lower() != "blanci":  # X19 de l'audit de portabilité
        raise SystemExit(f"script propre à Blanci (comparaison avec BlanciNet) : refusé pour {nom}")
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--encodeur", default="birdnet-bacpipe1.3.5")
    ap.add_argument("--tete", default="v1", help="version de tête (défaut v1 : Blancibird V0)")
    args = ap.parse_args()
    cfg = load_config(default_user_config())
    con = connect(config_path(cfg, "db"))

    fen = fenetres_blancinet(con)
    print(f"{len(fen)} fenêtres BlanciNet, {fen['recording_id'].nunique()} enregistrements")
    rec = recordings_table(con)
    rec = rec.rename(
        columns={
            "path": "chemin",
            "start_utc": "debut_enregistrement_utc",
            "duration_s": "duree_enregistrement_s",
        }
    )
    rec["fichier"] = rec["chemin"].map(lambda p: Path(p).name if p else None)
    modele = scores_modele(cfg, con, fen, args.encodeur, args.tete)
    print(f"tête {modele.attrs['tete']} : {len(modele)} fenêtres scorées")
    ann = annotations(con, fen)

    df = (
        fen.merge(rec, on="recording_id", how="left")
        .merge(verifications_biophonia(con, set(fen["window_id"])), on="window_id", how="left")
        .merge(modele, on="window_id", how="left")
        .merge(ann, on="window_id", how="left")
    )
    debut = pd.to_datetime(df["debut_enregistrement_utc"], utc=True)
    df["heure_locale"] = (
        debut + pd.to_timedelta(df["offset_s"], unit="s") + pd.Timedelta(hours=UTC_OFFSET_H)
    ).dt.tz_localize(None)
    df = df.rename(columns={"offset_s": "debut_s"}).assign(
        fin_s=lambda d: d["debut_s"] + d["dur_s"]
    )
    colonnes = [
        "window_id",
        "recording_id",
        "fichier",
        "chemin",
        "dataset",
        "site",
        "mic_id",
        "point",
        "debut_enregistrement_utc",
        "duree_enregistrement_s",
        "qc_flags",
        "debut_s",
        "fin_s",
        "heure_locale",
        "score_blancinet",
        "verif_biophonia",
        "verif_biophonia_commentaire",
        "score_modele",
        "score_modele_logit",
        "annotation",
        "annotation_y",
        "annotation_qualite",
        "annotation_commentaire",
        "extrait_id",
        "extrait_file",
        "extrait_motif",
    ]
    df = df[colonnes].sort_values(["site", "mic_id", "debut_enregistrement_utc", "debut_s"])

    out = config_path(cfg, "reports") / "comparaison_biophonia"
    out.mkdir(parents=True, exist_ok=True)
    version = modele.attrs["tete"].split()[-1]
    nom = "fenetres_blancinet_" + NOMS.get((args.encodeur, version), f"{args.encodeur}_{version}")
    df.to_parquet(out / f"{nom}.parquet", index=False)
    df.to_excel(out / f"{nom}.xlsx", index=False, freeze_panes=(1, 0))
    print(
        f"{len(df)} lignes ; score modèle : {df['score_modele'].notna().sum()} ; "
        f"annotées : {df['annotation'].notna().sum()} "
        f"(dont positives {int((df['annotation_y'] == 1).sum())}) ; "
        f"vérifiées par Biophonia : {df['verif_biophonia'].notna().sum()}"
    )
    print(f"écrit : {out / nom}.parquet et .xlsx")
    assert df["window_id"].is_unique and len(df) == len(fen), "une ligne par fenêtre BlanciNet"


if __name__ == "__main__":
    main()
