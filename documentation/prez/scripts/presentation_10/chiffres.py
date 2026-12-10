# ruff: noqa: E501
"""Chiffres de la présentation n° 10 (11 décembre 2026), tirés des exports d'annotation versionnés,
des files du plan et des fichiers d'étiquettes des encodeurs, sans ouvrir la base.

    uv run python documentation/prez/scripts/presentation_10/chiffres.py

Entrées : `detecteurs/Blanci/annotations/{extraits_annotes,intervalles_annotes}.csv`,
`…/files_ecoute/{lot1,lot2,test_v1}/candidats.csv` ; étiquettes de BirdNET 2.4, de la préversion
de BirdNET+ 3.0 et de Perch 2.0 livrées avec bacpipe (dossier du paquet installé).
Sortie : `rapports/presentation_10/chiffres.json` (non versionné), avec l'empreinte SHA-256 de
chaque fichier lu.

Règles d'annotation (celles de la prez n° 9) : un extrait est positif s'il porte un intervalle
encore valable d'A. blanci sûr (`blanci` ou `blanci_chorus` ; « A. blanci ? » ne compte pas) ;
seule la dernière version d'un extrait compte (`remplace_par` vide) ; un enregistrement est positif
si un de ses extraits l'est. Prévalence : `inventaire.weighted_prevalence` (poids 1/π), intervalle
par tirage avec remise des enregistrements (`ic_enregistrements`) et des points (`ic_points`).
Indépendance : `inventaire.intra_cluster_correlation`, grappe = point d'écoute.

Règle des étiquettes : la classe taxonomique d'une espèce vient du fichier de BirdNET+ 3.0
(colonne `class`), le seul qui la donne ; une espèce de BirdNET 2.4 ou de Perch 2.0 absente de ce
fichier prend la classe de son genre s'il n'y a qu'une classe pour ce genre, sinon elle est
comptée « non classée ». Une étiquette qui n'a pas la forme « Genre espèce » est comptée « autre »
(sons non biologiques, codes). Les amphibiens de Perch 2.0 et de BirdNET 2.4 sont donc un minimum.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import re
from pathlib import Path

import pandas as pd

os.environ.setdefault("KIT_DETECTEUR", "Blanci")  # détecteur du script, avant d'importer kit
from kit.exploration.inventaire import intra_cluster_correlation, weighted_prevalence
from kit.inputs.labels import SPECIES_RULES

DEPOT = Path(__file__).resolve().parents[4]
ANN = DEPOT / "detecteurs" / "Blanci" / "annotations"
SORTIE = DEPOT / "rapports" / "presentation_10" / "chiffres.json"
SURS = {"blanci", "blanci_chorus"}
SITES_2023 = {"Kaw", "Molokoi", "Tresor"}
lus: dict[str, str] = {}


def lire(path: Path, **kwargs) -> pd.DataFrame:
    """Lit un CSV et garde son empreinte (16 premiers caractères du SHA-256)."""
    lus[path.relative_to(ANN).as_posix() if path.is_relative_to(ANN) else path.name] = (
        hashlib.sha256(path.read_bytes()).hexdigest()[:16])
    return pd.read_csv(path, **kwargs)


# ------------------------------------------------------------------------------ annotations
extraits = lire(ANN / "extraits_annotes.csv")
intervalles = lire(ANN / "intervalles_annotes.csv")
courants = extraits[extraits["remplace_par"].isna()].copy()
pos_spans = set(intervalles.loc[intervalles["valable"] & intervalles["label"].isin(SURS), "span_id"])
courants["pos"] = courants["span_id"].isin(pos_spans)


def apparie(file: str) -> pd.DataFrame:
    """Les candidats d'une file du plan et l'écoute de chacun (extrait de même début, à 1 s près)."""
    cand = lire(ANN / "files_ecoute" / file / "candidats.csv")
    ecoute = courants[courants["source"] == "plan"][["recording_id", "start_s", "pos"]]
    m = cand.merge(ecoute, on="recording_id", how="left")
    m = m[(m["start_s"] - m["offset_s"]).abs().le(1) | m["start_s"].isna()]
    m = m.sort_values("pos", ascending=False).drop_duplicates(["recording_id", "offset_s"])
    m["ecoute"] = m["start_s"].notna()
    m["pos"] = m["pos"].fillna(False).astype(bool)
    return m.assign(tranche=m["strate"].str.split("/").str[-1],
                    jeu=m["site"].map(lambda s: "2023" if s in SITES_2023 else "2026"))


def prevalences(drawn: pd.DataFrame, by: str) -> list[dict]:
    """Prévalence pondérée par valeur de `by`, avec les deux intervalles (enregistrements, points)."""
    cols = ["recording_id", "pos", "prob_tirage", "point", by]
    plain = weighted_prevalence(drawn[cols], by=by)
    points = weighted_prevalence(drawn[cols], by=by, cluster="point").set_index(by)
    return [{by: r[by], "n": int(r["n"]), "pos": int(r["pos"]), "points": int(points.loc[r[by], "grappes"]),
             "brute": round(r["brute"], 4), "ponderee": round(r["ponderee"], 4),
             "ic_enregistrements": [round(r["bas"], 4), round(r["haut"], 4)],
             "ic_points": [round(points.loc[r[by], "bas"], 4), round(points.loc[r[by], "haut"], 4)]}
            for r in plain.to_dict("records")]


def correlations(drawn: pd.DataFrame, by: str) -> list[dict]:
    out = intra_cluster_correlation(drawn, cluster="point", by=by)
    return json.loads(out.round(3).to_json(orient="records"))


out: dict = {}
test = apparie("test_v1")
test = test[test["ecoute"]]
test = test.assign(jeu_tranche=test["jeu"] + "/" + test["tranche"])
# Jamais tous niveaux confondus : chaque niveau est une population à part (points et années).
out["test_prevalence"] = {by: prevalences(test, by) for by in ("niveau", "site", "jeu_tranche")}
out["test_independance"] = {"niveau": correlations(test, "niveau"), "jeu": correlations(test, "jeu")}

# Les lots d'entraînement : quotas par point, sans probabilité d'inclusion ; comptes bruts par
# extrait (un extrait de 30 s par enregistrement).
lots = pd.concat([apparie("lot1").assign(lot="lot1"), apparie("lot2").assign(lot="lot2")])
lots = lots[lots["ecoute"]]
out["lots_bruts"] = {
    by: [{by: k, "extraits": int(len(g)), "pos": int(g["pos"].sum()), "points": int(g["point"].nunique()),
          "points_pos": int(g.groupby("point")["pos"].any().sum())}
         for k, g in lots.assign(jeu_tranche=lots["jeu"] + "/" + lots["tranche"]).groupby(by)]
    for by in ("lot", "site", "jeu_tranche")}
out["lots_independance"] = {"lot": correlations(lots, "lot"), "site": correlations(lots, "site")}

# ------------------------------------------------------------------------------ étiquettes
UTILS = Path(importlib.util.find_spec("bacpipe").origin).parent / "model_pipelines" / "model_specific_utils"
ESPECE = re.compile(r"^[A-Z][a-z]+ [a-z][a-z-]+$")

b3 = lire(UTILS / "birdnet_v3" / "BirdNET+_V3.0-preview3.1_Global_11K_Labels.csv", sep=";", encoding="utf-8-sig")
classe_espece = dict(zip(b3["sci_name"], b3["class"], strict=True))
par_genre = b3.assign(genre=b3["sci_name"].str.split().str[0]).groupby("genre")["class"].unique()
classe_genre = {g: c[0] for g, c in par_genre.items() if len(c) == 1}


def classe(nom: str) -> str:
    if nom in classe_espece:
        return classe_espece[nom]
    if not ESPECE.match(nom):
        return "autre"
    return classe_genre.get(nom.split()[0], "non classée")


def lignes(path: Path) -> list[str]:
    lus[path.name if path.parent.name != "perch_v2" else "perch_v2/labels.txt"] = (
        hashlib.sha256(path.read_bytes()).hexdigest()[:16])
    return [x.strip() for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]


modeles = {
    "birdnet_2.4": [x.split("_")[0] for x in lignes(UTILS / "birdnet" / "BirdNET_GLOBAL_6K_V2.4_Labels_en_uk.txt")],
    "birdnet+_3.0_preversion": b3["sci_name"].tolist(),
    "perch_2.0": lignes(UTILS / "perch_v2" / "labels.txt"),
}
# Espèces que le projet nomme dans ses annotations (faux amis et voisines, `labels.SPECIES_RULES`).
voisines = sorted({r.name for r in SPECIES_RULES if r.family == "amphibian" and not r.generic})
out["etiquettes"] = {}
for nom, noms in modeles.items():
    classes = pd.Series([classe(x) for x in noms]).value_counts()
    presents = set(noms)
    out["etiquettes"][nom] = {
        "classes": int(len(noms)), "par_classe": {k: int(v) for k, v in classes.items()},
        "anomaloglossus": sorted(x for x in presents if x.startswith("Anomaloglossus ")),
        "allobates": sorted(x for x in presents if x.startswith("Allobates ")),
        "voisines_presentes": [x for x in voisines if x in presents],
        "voisines_absentes": [x for x in voisines if x not in presents],
    }

out["fichiers"] = lus
SORTIE.parent.mkdir(parents=True, exist_ok=True)
SORTIE.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
print(json.dumps(out, ensure_ascii=False, indent=1))
