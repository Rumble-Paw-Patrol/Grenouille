# ruff: noqa: E501
"""Chiffres de la présentation n° 10 (11 décembre 2026), tirés des exports d'annotation versionnés,
des files du plan et des fichiers d'étiquettes des encodeurs, sans ouvrir la base.

    uv run python documentation/prez/scripts/presentation_10/chiffres.py

Entrées : `detecteurs/Blanci/annotations/{extraits_annotes,intervalles_annotes}.csv`,
`…/files_ecoute/{lot1,lot2,test_v1}/candidats.csv` ; étiquettes de BirdNET 2.4, de la préversion
de BirdNET+ 3.0 et de Perch 2.0 livrées avec bacpipe (dossier du paquet installé).
Lit aussi la base en lecture seule (totaux, empreinte), `paths.reports/son_etouffe/cusum.md`,
`documentation/modeles/comparaison.md` et `registre.yaml`.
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
import yaml

os.environ.setdefault("KIT_DETECTEUR", "Blanci")  # détecteur du script, avant d'importer kit
from kit.core.config import config_path, default_user_config, load_config
from kit.exploration import inventaire as inv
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

# ------------------------------------------------------------------------------ pour les diapos
# Niveau 1 du test, point par point (diapo de l'indépendance) : enregistrements écoutés et positifs.
n1 = test[test["niveau"] == "niveau1"].groupby("recording_id").agg(point=("point", "first"), pos=("pos", "max"))
out["niveau1_points"] = [{"point": k, "n": int(len(g)), "pos": int(g["pos"].sum())}
                         for k, g in sorted(n1.groupby("point"), key=lambda kv: (-kv[1]["pos"].sum(), -len(kv[1])))]
# Taille d'un tirage aléatoire simple pour 60 positifs, à la prévalence pondérée du niveau 1.
p1 = weighted_prevalence(test[["recording_id", "pos", "prob_tirage", "niveau"]]).set_index("niveau").loc["niveau1", "ponderee"]
out["aleatoire_simple_pour_60"] = int(-(-60 // p1))

# La base, en lecture seule : totaux, et ce que le disque du 23/11/2026 a ajouté (dossier du relevé).
cfg = load_config(default_user_config())
con = inv.open_database(cfg)
rec = inv.load_recordings(con, cfg)
tot = inv.corpus_totals(rec)
releve = rec["path"].str.split("/").str[1]
out["base"] = {"empreinte": inv.database_fingerprint(con)["inventory_sha256"][:16],
               **{k: (round(v, 1) if isinstance(v, float) else v) for k, v in tot.items() if k != "by_dataset"},
               "disque_23_11": {f"{site} ({dossier})": int(n) for (site, dossier), n in
                                rec[releve.isin(["R4_2026-02_RHOZACE", "R7_2026-05_Mataroni"])]
                                .groupby(["site", releve]).size().items()}}

# La partition des points (tirée une fois, versionnée) et les points hors plan (Gabaret, Pai).
part = lire(ANN / "plan" / "partition_v1.csv")
hors_plan = sorted(set(rec["site"]) - set(part["site"]))
out["partition"] = {"points": int(len(part)), "par_niveau": {k: int(v) for k, v in part["niveau"].value_counts().items()},
                    "points_mataroni": int((part["site"] == "Mataroni").sum()), "sites_hors_plan": hors_plan,
                    "points_hors_plan": int(rec.loc[rec["site"].isin(hors_plan), "mic_id"].nunique())}

# Calibration de la somme cumulée : la ligne du réglage retenu (référence 0,05, h = 4) de cusum.md.
cusum = config_path(cfg, "reports") / "son_etouffe" / "cusum.md"
lus["son_etouffe/cusum.md"] = hashlib.sha256(cusum.read_bytes()).hexdigest()[:16]
texte_cusum = cusum.read_text(encoding="utf-8")
ligne = next(x for x in texte_cusum.splitlines() if x.startswith("| 0.05 | 4 |"))
cases = [c.strip() for c in ligne.strip("|").split("|")]
sans_episode = re.search(r"Micros sans épisode connu : (\d+) \((\d+) enregistrements\)", texte_cusum)
out["cusum"] = {
    "reference": 0.05, "h": 4, "piste0_retenues": int(cases[2]), "deux_pistes": int(cases[3]),
    "etouffes_oreille": [int(x) for x in cases[4].split("/")], "tirage_etouffes": [int(x) for x in cases[6].split("/")],
    "tirage_bons": [int(x) for x in cases[7].split("/")], "micros_sans_episode_retenus": int(cases[9]),
    "micros_sans_episode": int(sans_episode.group(1)), "enregistrements_sans_episode": int(sans_episode.group(2))}


def tableaux(md: str, titre: str) -> list[pd.DataFrame]:
    """Les tableaux Markdown de la section `titre` (jusqu'au prochain titre de même rang)."""
    rang = titre.split(" ")[0]
    bloc = md.split(titre + "\n", 1)[1]
    bloc = re.split(rf"\n{rang} ", bloc)[0]
    sortie, courant = [], []
    for x in [*bloc.splitlines(), ""]:
        if x.startswith("|"):
            courant.append([c.strip() for c in x.strip("|").split("|")])
        elif courant:
            sortie.append(pd.DataFrame(courant[2:], columns=courant[0]))
            courant = []
    return sortie


def nombre(x: str) -> float | None:
    """« 0,86 » → 0.86 ; « 22 (0,7 %) » → 22 ; « impossible » ou « — » → None."""
    m = re.match(r"^(\d+(?:,\d+)?)", x.replace(" ", "").replace(" ", ""))
    return float(m.group(1).replace(",", ".")) if m else None


# Comparaison des modèles sur test_v1 : relue dans le rapport généré par scripts/modeles/comparer.py.
comp = DEPOT / "documentation" / "modeles" / "comparaison.md"
lus["modeles/comparaison.md"] = hashlib.sha256(comp.read_bytes()).hexdigest()[:16]
md = comp.read_text(encoding="utf-8")
out["modeles"] = {"genere": re.search(r"Généré le (\S+)", md).group(1)}
for cle, titre in (("fenetres_3s", "## Fenêtres de 3 s"), ("extraits_30s", "## Extraits de 30 s"),
                   ("enregistrements_2min", "## Enregistrements de 2 min")):
    t = tableaux(md, titre)
    ap = t[0].assign(cle=t[0]["jeu"] + " | " + t[0]["niveau"]).set_index("cle")
    bloc = {"ap": {k: {c.removeprefix("AP "): nombre(v) for c, v in r.items() if c.startswith("AP ")}
                   | {"unites": nombre(r["unités"]), "chantees": nombre(r["chantées"]),
                      "points_chantes": nombre(r["points chantés"])}
                   for k, r in ap.to_dict("index").items()}}
    if len(t) > 1:  # fausses alarmes à RNRT à rappel égal, périmètre de BlanciNet
        fa = t[1].set_index("rappel")
        bloc["fausses_alarmes_rnrt"] = {k: {c: nombre(v) for c, v in r.items()} for k, r in fa.to_dict("index").items()}
        bloc["unites_rnrt"] = int(re.search(r"(\d+) unités à RNRT", md.split(titre, 1)[1]).group(1))
    out["modeles"][cle] = bloc

# Jeu d'entraînement commun aux prototypes (fiche de Blancibird V0.1 au registre des modèles).
registre = DEPOT / "documentation" / "modeles" / "registre.yaml"
lus["modeles/registre.yaml"] = hashlib.sha256(registre.read_bytes()).hexdigest()[:16]
fiches = yaml.safe_load(registre.read_text(encoding="utf-8"))
fiches = fiches["modeles"] if isinstance(fiches, dict) and "modeles" in fiches else fiches
v01 = next(f for f in (fiches.values() if isinstance(fiches, dict) else fiches)
           if isinstance(f, dict) and f.get("nom") == "Blancibird V0.1")
out["entrainement_prototypes"] = {k: v01["entrainement"][k] for k in ("jeu", "extraits", "fenetres", "positives", "points")}

out["fichiers"] = lus
SORTIE.parent.mkdir(parents=True, exist_ok=True)
SORTIE.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
print(json.dumps(out, ensure_ascii=False, indent=1))
