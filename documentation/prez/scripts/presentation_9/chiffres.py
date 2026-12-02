# ruff: noqa: E501
"""Chiffres de la présentation n° 9 (point de suivi avec les trois encadrants), tirés des exports
d'annotation versionnés et des files du plan, sans ouvrir la base.

    uv run python documentation/prez/scripts/presentation_9/chiffres.py

Entrées : `config/plan/partition_v1.csv`, `annotations/files_ecoute/{lot1,lot2,test_v1}/candidats.csv`,
`annotations/extraits_annotes.csv`, `annotations/intervalles_annotes.csv` ; corpus figé et inventaire
repris de `rapports/presentation_7/chiffres_pna.json` (prez 7) ; concentration des fenêtres positives
reprise de `rapports/presentation_8/selection.json` (prez 8, `figures_onf.py`).
Sortie : `rapports/presentation_9/chiffres.json` (non versionné), lu par `deck.py`.

Règles : un extrait est positif s'il porte un intervalle encore valable d'A. blanci sûr (`blanci`
ou `blanci_chorus` ; « A. blanci ? » ne compte pas) ; seule la dernière version d'un extrait compte
(`remplace_par` vide) ; un enregistrement du test est positif si un de ses extraits l'est. La
prévalence pondérée vient de `inventaire.weighted_prevalence` (Horvitz-Thompson, bootstrap)."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from blanci.core.config import default_user_config, load_config
from blanci.exploration import inventaire as inv
from blanci.exploration.inventaire import weighted_prevalence

DEPOT = Path(__file__).resolve().parents[4]
ANN = DEPOT / "annotations"
SORTIE = DEPOT / "rapports" / "presentation_9" / "chiffres.json"
SURS = {"blanci", "blanci_chorus"}

extraits = pd.read_csv(ANN / "extraits_annotes.csv")
intervalles = pd.read_csv(ANN / "intervalles_annotes.csv")
courants = extraits[extraits["remplace_par"].isna()].copy()
pos_spans = set(intervalles.loc[intervalles["valable"] & intervalles["label"].isin(SURS), "span_id"])
courants["pos"] = courants["span_id"].isin(pos_spans)


def apparie(file: str) -> pd.DataFrame:
    """Les candidats d'une file du plan et l'écoute de chacun (extrait de même début, à 1 s près)."""
    cand = pd.read_csv(ANN / "files_ecoute" / file / "candidats.csv")
    ecoute = courants[courants["source"] == "plan"][["recording_id", "start_s", "pos"]]
    m = cand.merge(ecoute, on="recording_id", how="left")
    m = m[(m["start_s"] - m["offset_s"]).abs().le(1) | m["start_s"].isna()]
    m = m.sort_values("pos", ascending=False).drop_duplicates(["recording_id", "offset_s"])
    m["ecoute"] = m["start_s"].notna()
    m["pos"] = m["pos"].fillna(False).astype(bool)
    return m


out: dict = {}
part = pd.read_csv(DEPOT / "config" / "plan" / "partition_v1.csv")
out["partition"] = {k: int(v) for k, v in part["niveau"].value_counts().items()}
out["points_plan"] = int(len(part))

lots = pd.concat([apparie("lot1").assign(lot="lot1"), apparie("lot2").assign(lot="lot2")])
out["lots"] = {
    "tires": int(len(lots)), "ecoutes": int(lots["ecoute"].sum()), "positifs": int(lots["pos"].sum()),
    "par_lot": {k: {"ecoutes": int(g["ecoute"].sum()), "positifs": int(g["pos"].sum())} for k, g in lots.groupby("lot")},
    "par_site": {k: {"ecoutes": int(g["ecoute"].sum()), "positifs": int(g["pos"].sum())}
                 for k, g in lots.groupby("site")},
}

test = apparie("test_v1")
par_enr = test.groupby("recording_id").agg(niveau=("niveau", "first"), site=("site", "first"),
                                           pos=("pos", "max"), ecoute=("ecoute", "all"), p=("prob_tirage", "first"))
out["test"] = {
    "enregistrements": int(len(par_enr)), "ecoutes_entiers": int(par_enr["ecoute"].sum()),
    "positifs": int(par_enr["pos"].sum()),
    "par_niveau": {k: {"n": int(len(g)), "positifs": int(g["pos"].sum())} for k, g in par_enr.groupby("niveau")},
    "par_site": {k: {"n": int(len(g)), "positifs": int(g["pos"].sum())} for k, g in par_enr.groupby("site")},
    # Enregistrements tirés par strate (niveau/site/tranche, période en plus au niveau 3).
    "strates": {k: int(v) for k, v in test.drop_duplicates("recording_id")["strate"].value_counts().items()},
}
# Extraits tirés par strate des lots (2026/tranche ; 2023/période/tranche) et par station 2023.
out["lots"]["par_strate"] = {k: int(v) for k, v in lots.drop_duplicates(["recording_id", "offset_s"])["strate"].value_counts().items()}
out["lots"]["points"] = {k: int(g["point"].nunique()) for k, g in lots.groupby("lot")}
# Extraits écoutés et positifs par site et tranche horaire (lots et test réunis) : la tranche est le
# dernier élément de la strate du tirage.
ecoutes = pd.concat([lots, test])
ecoutes = ecoutes[ecoutes["ecoute"]].assign(tranche=lambda d: d["strate"].str.split("/").str[-1])
out["site_tranche"] = [{"site": s, "tranche": t, "ecoutes": int(len(g)), "positifs": int(g["pos"].sum())}
                       for (s, t), g in ecoutes.groupby(["site", "tranche"])]
prev = weighted_prevalence(test[["recording_id", "pos", "prob_tirage", "niveau"]], by="niveau")
out["prevalence"] = {r.niveau: {"n": int(r.n), "pos": int(r.pos), "brute": round(float(r.brute), 4),
                                "ponderee": round(float(r.ponderee), 4), "bas": round(float(r.bas), 4),
                                "haut": round(float(r.haut), 4)} for r in prev.itertuples()}

# Taille d'un test tiré au hasard pour 60 positifs, à la prévalence pondérée du niveau 1.
p1 = out["prevalence"].get("niveau1", {}).get("ponderee", 0)
out["test_pour_60"] = int(np.ceil(60 / p1)) if p1 else None

out["annotation"] = {
    "extraits": int(len(courants)), "plan": int((courants["source"] == "plan").sum()),
    "files_qc": int((courants["source"] == "flag").sum()),
    "extraits_positifs": int(courants["pos"].sum()),
    "intervalles_surs": int((intervalles["valable"] & intervalles["label"].isin(SURS)).sum()),
    "intervalles_incertains": int((intervalles["valable"] & (intervalles["label"] == "blanci_uncertain")).sum()),
    "faux_amis": int((intervalles["valable"] & (intervalles["label"] == "false_friend")).sum()),
    "du": courants["created_at"].min()[:10], "au": courants["created_at"].max()[:10],
    "heures": round(float((courants["end_s"] - courants["start_s"]).sum() / 3600), 1),
}

pna = json.loads((DEPOT / "rapports" / "presentation_7" / "chiffres_pna.json").read_text(encoding="utf-8"))
out["corpus_23_11"] = {"piste_1": pna["corpus"]["piste_1"]}

# La base, en lecture seule : totaux et effectifs par site (`corpus_totals`, `counts_by`).
cfg = load_config(default_user_config())
con = inv.open_database(cfg)
rec = inv.load_recordings(con, cfg)
tot = inv.corpus_totals(rec)
out["base"] = {"empreinte": inv.database_fingerprint(con)["inventory_sha256"][:16],
               **{k: (round(v, 1) if isinstance(v, float) else v) for k, v in tot.items() if k != "by_dataset"}}
par_site = inv.counts_by(rec, ["dataset", "site"])
out["par_site"] = [{**r, "hours": round(r["hours"]), "first_day": str(r["first_day"])[:10],
                    "last_day": str(r["last_day"])[:10]} for r in par_site.to_dict("records")]
plan_sites = set(part["site"])
out["hors_plan"] = [r["site"] for r in out["par_site"] if r["site"] not in plan_sites]
out["points_hors_plan"] = int(rec.loc[rec["site"].isin(out["hors_plan"]), "mic_id"].nunique())
sel = json.loads((DEPOT / "rapports" / "presentation_8" / "selection.json").read_text(encoding="utf-8"))
out["fenetres"] = {"positives": sel["positives"], "points": sel["points_positifs"], "sites": sel["sites_positifs"],
                   "dominant": sel["point_dominant"]}

SORTIE.parent.mkdir(parents=True, exist_ok=True)
SORTIE.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
print(json.dumps(out, ensure_ascii=False, indent=1))
