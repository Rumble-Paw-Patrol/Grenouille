"""Mesures des fiches de Gunshot, Rain et Kwata : tout ce que `fiches_projets.py` écrit vient d'ici.

Lecture seule : bases, têtes, scores hors pli et comparaison de chaque projet, plus les scores de
`hors_publication.py`. Aucune de ces sources n'est versionnée ; le résultat (`mesures.json`) l'est.

- Positif : intervalle encore valable (`dataset.current_intervals`) dont l'étiquette dit la cible
  sans doute (`<code>`, `<code>_chorus`, `<code>_solo`). Un `<code>_uncertain` est compté à part.
- Unité : le fichier, score = maximum de ses fenêtres.
- AP hors site : dans chaque jeu noté (au moins MIN_FICHIERS fichiers des deux classes), moyenne des
  jeux d'une publication, puis des publications. Intervalle à 95 % : tirage avec remise des points
  d'écoute de chaque jeu, ceux qui ont un positif à part ; des fichiers quand une classe a moins de
  MIN_POINTS points. Exception : la savane n'a que deux séances de tir et trois dates d'orage ; ces
  cinq vrais points sont toujours tirés entiers, et elle seule n'a pas d'intervalle (`ic` vide).
  Hasard : scores tirés au sort par fenêtre, maximum par fichier.
"""

from __future__ import annotations

import hashlib
import json
import math
import sqlite3
import sys
from pathlib import Path

import numpy as np
import pandas as pd

_SEUILS = Path(__file__).resolve().parents[1] / "seuils_projets"
if str(_SEUILS) not in sys.path:
    sys.path.append(str(_SEUILS))
from points_savane import en_savane, vrais_points  # noqa: E402

PERCH = "perch_v2-bacpipe1.3.5"
ENCODEURS = (PERCH, "birdnet-bacpipe1.3.5", "birdnet_v3_0-3.0.1")
CIBLES = {"Gunshot": "coup_de_feu", "Rain": "pluie", "Kwata": "kwata"}
# Jeux d'une même publication (`scripts/banc_projets/projets.py`, SOURCES)
PUBLICATIONS = {"hardrain-bresil": "hardrain", "hardrain-java": "hardrain",
                "beambient": "coarsesoundnet", "htsforest": "coarsesoundnet"}  # fmt: skip
MIN_FICHIERS, MIN_POINTS, TIRAGES, HASARDS, GRAINE = 10, 5, 1000, 200, 20270101
SANS_INTERVALLE = ("savane",)
PARTS = (0.1, 0.01, 0.001)  # part de passages avec la cible : hypothèses de calcul


def sha256(chemin: Path) -> str:
    h = hashlib.sha256()
    with open(chemin, "rb") as f:
        while bloc := f.read(1 << 22):
            h.update(bloc)
    return h.hexdigest()


def ouvrir(base: Path) -> sqlite3.Connection:
    """Base en lecture, sans créer de fichier à côté. `immutable` ignore le journal : refusé s'il
    n'est pas vide, car la fin des écritures manquerait."""
    wal = base.with_name(base.name + "-wal")
    if wal.exists() and wal.stat().st_size:
        raise SystemExit(f"{wal} n'est pas vide : la base est en cours d'écriture, attendre")
    return sqlite3.connect(f"{base.resolve().as_uri()}?mode=ro&immutable=1", uri=True)


# --- Données annotées -----------------------------------------------------------------------------


def annotes(con: sqlite3.Connection, code: str) -> pd.DataFrame:
    """Enregistrements écoutés, avec pos et doute (dernière version, intervalle valable)."""
    from kit.inputs.dataset import current_intervals

    spans = pd.read_sql_query("SELECT * FROM spans", con)
    intervalles = "SELECT i.*, s.recording_id FROM intervals i JOIN spans s USING (span_id)"
    valables = current_intervals(spans, pd.read_sql_query(intervalles, con))
    rec = pd.read_sql_query(
        "SELECT recording_id, dataset, site, mic_id, duration_s FROM recordings", con)
    surs = valables["label"].isin([code, f"{code}_chorus", f"{code}_solo"])
    positifs = set(valables.loc[surs, "recording_id"])
    douteux = set(valables.loc[valables["label"] == f"{code}_uncertain", "recording_id"]) - positifs
    rec = rec[rec["recording_id"].isin(spans["recording_id"])].copy()
    rec["pos"], rec["doute"] = (rec["recording_id"].isin(s) for s in (positifs, douteux))
    rec["point"] = rec["site"].fillna("") + "/" + rec["mic_id"].fillna("")
    return rec


def compter(rec: pd.DataFrame) -> dict[str, dict]:
    """Par jeu : fichiers, positifs, douteux, points, points avec un positif, heures."""
    return {
        str(jeu): {
            "fichiers": len(g), "positifs": int(g["pos"].sum()), "douteux": int(g["doute"].sum()),
            "points": g["point"].nunique(), "points_positifs": g.loc[g["pos"], "point"].nunique(),
            "heures": round(float(g["duration_s"].sum()) / 3600, 2),
        }
        for jeu, g in rec.groupby("dataset")
    }  # fmt: skip


# --- AP, intervalle, hasard -----------------------------------------------------------------------


def ap_ponderees(y: np.ndarray, s: np.ndarray, W: np.ndarray) -> np.ndarray:
    """AP (celle de scikit-learn, égalités comprises) pour chaque colonne de poids de `W`."""
    ordre = np.argsort(-s, kind="stable")
    y, s, W = y[ordre].astype(bool), s[ordre], W[ordre]
    fins = np.r_[np.flatnonzero(np.diff(s)), len(s) - 1]  # dernière ligne de chaque score
    vrais = np.cumsum(W * y[:, None], axis=0)[fins]
    tous = np.cumsum(W, axis=0)[fins]
    gain = np.diff(vrais, axis=0, prepend=0)
    with np.errstate(invalid="ignore", divide="ignore"):
        precision = np.where(tous > 0, vrais / tous, 0.0)
        return (precision * gain).sum(axis=0) / vrais[-1]


def ap(y: np.ndarray, s: np.ndarray) -> float:
    return float(ap_ponderees(np.asarray(y), np.asarray(s, float), np.ones((len(y), 1)))[0])


def poids(f: pd.DataFrame, rng: np.random.Generator, tirages: int = TIRAGES) -> np.ndarray:
    """Poids (fichiers × tirages) d'un tirage avec remise des points d'écoute d'un jeu. En savane,
    les vrais points sont tirés entiers, même à deux."""
    f = f.assign(point=vrais_points(f["point"]))
    avec = f.groupby("point")["y"].transform("max").to_numpy().astype(int)
    n_points = [f.loc[f["y"] == c, "point"].nunique() for c in (0, 1)]
    if min(n_points) < MIN_POINTS and not en_savane(f["point"]).all():
        unites, strates = np.arange(len(f)), f["y"].to_numpy().astype(int)
    else:
        unites, strates = pd.factorize(f["point"])[0], avec
    W = np.zeros((len(f), tirages), dtype=np.float32)
    for strate in np.unique(strates):
        ou = np.flatnonzero(strates == strate)
        codes, noms = pd.factorize(unites[ou])
        n = len(noms)
        tires = rng.multinomial(n, np.full(n, 1 / n), size=tirages).T
        W[ou] = tires[codes]
    return W


def hasard(f: pd.DataFrame, rng: np.random.Generator, tirages: int = HASARDS) -> float:
    """AP d'un score tiré au sort par fenêtre : le maximum de n scores uniformes vaut u^(1/n)."""
    y, n = f["y"].to_numpy(), f["fenetres"].to_numpy(float)
    return float(np.mean([ap(y, rng.random(len(f)) ** (1 / n)) for _ in range(tirages)]))


def fausses(f: pd.DataFrame, rappel: float) -> float:
    """Part des négatifs au-dessus du seuil qui trouve `rappel` des positifs de ce même jeu."""
    pos = np.sort(f.loc[f["y"] == 1, "score"])[::-1]
    return float((f.loc[f["y"] == 0, "score"] >= pos[math.ceil(rappel * len(pos)) - 1]).mean())


def moyenne(valeurs: dict[str, np.ndarray | float]) -> np.ndarray | float:
    """Moyenne des jeux d'une publication, puis des publications."""
    par: dict[str, list] = {}
    for jeu, v in valeurs.items():
        par.setdefault(PUBLICATIONS.get(jeu, jeu), []).append(v)
    return np.mean([np.mean(v, axis=0) for v in par.values()], axis=0)


def juger(f: pd.DataFrame, seuil: float | None = None) -> dict:
    """AP par jeu noté et moyenne, avec intervalle et hasard. `f` : un score par fichier, avec y,
    jeu, point, fenetres. `seuil` : ce que signalerait ce seuil, dans chaque jeu noté."""
    rng = np.random.default_rng(GRAINE)
    jeux, tirees, hasards = {}, {}, {}
    for jeu, g in f.groupby("jeu"):
        g = g.sort_values("recording_id").reset_index(drop=True)
        if min((g["y"] == c).sum() for c in (0, 1)) < MIN_FICHIERS:
            continue
        y, s = g["y"].to_numpy(), g["score"].to_numpy(float)
        W = poids(g, rng)  # par paquets de tirages : la mémoire reste petite
        v = np.concatenate([ap_ponderees(y, s, W[:, a:a + 100]) for a in range(0, TIRAGES, 100)])
        tirees[jeu], hasards[jeu] = v, hasard(g, rng)
        jeux[jeu] = {
            "fichiers": len(g), "positifs": int(y.sum()), "ap": ap(y, s),
            "ic": None if jeu in SANS_INTERVALLE
            else [float(x) for x in np.quantile(v, [0.025, 0.975])],
            "hasard": hasards[jeu],
            "fausses_rappel_08": fausses(g, 0.8),
        }  # fmt: skip
        if seuil is not None:
            jeux[jeu]["au_seuil"] = {"rappel": float((s[y == 1] >= seuil).mean()),
                                     "fausses": float((s[y == 0] >= seuil).mean())}  # fmt: skip
    return {
        "ap": float(moyenne({j: d["ap"] for j, d in jeux.items()})),
        "ic": [float(x) for x in np.quantile(moyenne(tirees), [0.025, 0.975])],
        "hasard": float(moyenne(hasards)),
        "publications": len({PUBLICATIONS.get(j, j) for j in jeux}),
        "jeux": jeux,
    }


def precision_rare(rappel: float, fausses_: float, part: float) -> float:
    """Bayes : part de passages signalés qui contiennent la cible, si `part` des passages l'ont."""
    vrais = part * rappel
    return vrais / (vrais + (1 - part) * fausses_) if vrais + fausses_ else float("nan")


def signales(f: pd.DataFrame, seuil: float) -> dict[str, dict]:
    """Part des fichiers positifs et négatifs au-dessus du seuil, dans chaque jeu noté."""
    return {
        str(jeu): {"rappel": float((g.loc[g["y"] == 1, "score"] >= seuil).mean()),
                   "fausses": float((g.loc[g["y"] == 0, "score"] >= seuil).mean())}
        for jeu, g in f.groupby("jeu")
        if min((g["y"] == c).sum() for c in (0, 1)) >= MIN_FICHIERS
    }  # fmt: skip


# --- Tables d'accord avec la base et la tête d'aujourd'hui ----------------------------------------


def perimees(h: pd.DataFrame, oof: pd.DataFrame, communs: pd.Series, tete: dict) -> list[str]:
    """Ce qui montre que les tables hors publication `h` ne vont plus avec le reste. `oof` : par
    fichier, y et fenetres des scores hors pli ; `communs` : y des fichiers du rapport publié ;
    `tete` : C, graine, sha256_poids et trained_at de la tête rangée."""
    voulues = ("C", "graine", "sha256_poids", "extrait_le", "fenetres")
    if manque := [c for c in voulues if c not in h]:
        return [f"tables hors publication sans {', '.join(manque)} : relancer hors_publication.py"]
    out = []
    for c in ("C", "graine", "sha256_poids"):
        if set(h[c]) != {tete[c]}:
            out.append(f"tables hors publication faites pour une autre tête ({c})")
    if pd.to_datetime(h["extrait_le"]).min() < pd.Timestamp(tete["trained_at"]):
        out.append("données extraites avant l'apprentissage de la tête : refaire l'extraction")
    if h["recording_id"].duplicated().any():
        out.append("un fichier est dans deux tables hors publication")
    t = h.drop_duplicates("recording_id").set_index("recording_id")
    if n := len(set(t.index) ^ set(communs.index)):
        out.append(f"{n} fichiers de différence entre tables hors publication et rapport publié")
    if n := len(set(t.index) - set(oof.index)):
        out.append(f"{n} fichiers des tables hors publication sans score hors pli")
    # Un négatif écouté en partie est écarté du rapport et des tables ; un positif, jamais
    if n := len(set(oof.index[oof["y"] == 1]) - set(t.index)):
        out.append(f"{n} fichiers positifs absents des tables hors publication")
    for autre, quoi in ((communs, "rapport publié"), (oof["y"], "scores hors pli")):
        ici = t.index.intersection(autre.index)
        if n := int((t.loc[ici, "y"] != autre.loc[ici]).sum()):
            out.append(f"{n} étiquettes différentes entre tables hors publication et {quoi}")
    ici = t.index.intersection(oof.index)
    if n := int((t.loc[ici, "fenetres"] != oof.loc[ici, "fenetres"]).sum()):
        out.append(f"{n} fichiers dont le nombre de fenêtres a changé")
    return out


def depassees(rec: pd.DataFrame, derniere: str, oof: pd.DataFrame, appris_le: str) -> list[str]:
    """Ce qui montre que la base a changé depuis l'apprentissage de la tête."""
    out = []
    if pd.Timestamp(derniere) > pd.Timestamp(appris_le):
        out.append(f"annotations du {derniere[:10]}, postérieures à la tête : la réapprendre")
    positifs = set(rec.loc[rec["pos"], "recording_id"])
    if n := len(positifs ^ set(oof.index[oof["y"] == 1])):
        out.append(f"{n} fichiers positifs d'un seul côté, entre la base et les scores hors pli")
    if n := len(set(oof.index) - set(rec["recording_id"])):
        out.append(f"{n} fichiers notés par la tête et absents de la base")
    return out


def points_changes(rec: pd.DataFrame, h: pd.DataFrame) -> list[str]:
    """Fichiers rangés dans la base sous un autre jeu ou un autre point d'écoute que dans les tables
    hors publication : leurs intervalles viennent de ces points, et le tableau des jeux de la base.
    Une telle correction ne crée pas de nouvelle écoute : `depassees` ne la voit pas."""
    base = rec.set_index("recording_id")
    ici = h.drop_duplicates("recording_id").set_index("recording_id")["point"]
    ici = ici[ici.index.isin(base.index)]
    b = base.loc[ici.index]
    # `extraire_projets.py` écrit le point : jeu/site/micro
    if n := int((ici != b["dataset"] + "/" + b["point"]).sum()):
        return [f"{n} fichiers ont changé de point d'écoute ou de jeu dans la base : refaire "
                "l'extraction, puis hors_publication.py"]
    return []


# --- Effet des corrections faites depuis dans les jeux --------------------------------------------


def lire_corrections(fichier: Path) -> tuple[pd.DataFrame, set[str]]:
    """Corrections de `scripts/tirs_pluie_kwata/corriger_bases.py`, et fichiers qu'elles passent en
    douteux. Toute autre nouvelle étiquette arrête : son effet ne serait pas calculé."""
    c = pd.read_csv(fichier, dtype=str, keep_default_na=False)
    e = c[c["champ"] == "etiquette"]
    if not e["nouvelle"].str.endswith("_uncertain").all() or c["champ"].isin(
            ["site", "mic_id", "etiquette"]).sum() != len(c):  # fmt: skip
        raise SystemExit(f"{fichier} : correction d'un genre inconnu, effet non calculable")
    return c, set(e["recording_id"])


def points_corriges(rec: pd.DataFrame, c: pd.DataFrame) -> pd.Series:
    """Point d'écoute (jeu/site/micro) de chaque enregistrement, une fois corrigé."""
    b = rec.set_index("recording_id")[["dataset", "site", "mic_id"]].fillna("")
    for champ, g in c[c["champ"] != "etiquette"].groupby("champ"):
        g = g.set_index("recording_id")
        if (b.loc[g.index, champ] != g["ancienne"]).any():
            raise SystemExit(f"{champ} : corrections déjà faites dans la base, ou d'une autre base")
        b.loc[g.index, champ] = g["nouvelle"]
    return b["dataset"] + "/" + b["site"] + "/" + b["mic_id"]


def juger_corrige(f: pd.DataFrame, retires: set[str], points: pd.Series) -> dict:
    """`juger` sans les fichiers passés en douteux, avec les points d'écoute corrigés."""
    f = f[~f["recording_id"].isin(retires)]
    r = juger(f.assign(point=f["recording_id"].map(points)))
    return {"ap": r["ap"], "ic": r["ic"], "hasard": r["hasard"],
            "jeux": {j: {k: v[k] for k in ("fichiers", "positifs", "ap")}
                     for j, v in r["jeux"].items()}}  # fmt: skip


def perimees_corrigees(h: pd.DataFrame, avant: pd.DataFrame, retires: set[str],
                       sha: str) -> list[str]:  # fmt: skip
    """Ce qui montre que les tables corrigées `h` ne vont pas avec celles d'`avant`."""
    out = []
    if set(h.get("sha256_corrections", [])) != {sha}:
        out.append("tables corrigées faites avec d'autres corrections")
    for c in ("C", "graine", "sha256_poids", "sha256_fenetres", "sha256_embeddings"):
        if set(h[c]) != set(avant[c]):
            out.append(f"tables corrigées et tables d'origine de provenances différentes ({c})")
    if sorted(h["recording_id"]) != sorted(set(avant["recording_id"]) - retires):
        out.append("tables corrigées : les fichiers ne sont pas ceux d'origine moins les douteux")
    return [f"{x} : relancer hors_publication.py --corrections" for x in out]


# --- Un projet ------------------------------------------------------------------------------------


def _oof(rapports: Path, enc: str) -> pd.DataFrame:
    lus = sorted((rapports / "oof").glob(f"{enc}_logistic-*.parquet"))
    if len(lus) != 1:
        raise SystemExit(f"{rapports / 'oof'} : {len(lus)} tables de scores pour {enc}, une voulue")
    return pd.read_parquet(lus[0])


def mesurer(projet: str, donnees: Path, hors: Path, encodeurs: dict[str, str],
            corrections: Path | None = None) -> dict:  # fmt: skip
    """Toutes les mesures d'un projet, et les sources lues pour les contrôles (`controles`).
    `corrections` : dossier des corrections pas encore passées dans la base ; leur effet sur l'AP
    hors site est alors mesuré pour chaque modèle (`corrige`)."""
    racine, code = donnees / projet / "data", CIBLES[projet]
    con = ouvrir(racine / "db" / "detecteur.sqlite")
    try:
        rec = annotes(con, code)
        derniere = con.execute("SELECT max(created_at) FROM spans").fetchone()[0]
        modeles = {r[0]: json.loads(r[1] or "{}") for r in con.execute(
            "SELECT model_id, params_json FROM models")}  # fmt: skip
    finally:
        con.close()
    comparaison = pd.read_parquet(racine / "reports" / "comparaison" / "fichiers.parquet")
    sortie = {"cible": code, "jeux": compter(rec), "modeles": {}}
    jeu_de = rec.set_index("recording_id")["dataset"]
    publies = comparaison.groupby("recording_id")["y"].max()
    fenetres = {}
    if corrections:
        fichier = corrections / f"corrections_{projet}.csv"
        corr, retires = lire_corrections(fichier)
        points, sha_corr = points_corriges(rec, corr), sha256(fichier)
        sortie["corrections"] = {"etiquettes": len(retires), "points_changes": int(
            corr.loc[corr["champ"] != "etiquette", "recording_id"].nunique())}  # fmt: skip
    for enc in ENCODEURS:
        oof = _oof(racine / "reports", enc)
        tete = racine / "models" / "head" / f"{enc}-v1"
        m = json.loads((tete / "manifest.json").read_text("utf-8"))
        d, base = m["decision"], modeles[f"{enc}:head:v1"]
        seuil = float(m["threshold"])
        par_fichier = oof.groupby("recording_id").agg(score=("score", "max"), y=("y", "max"),
                                                      fenetres=("y", "size"))  # fmt: skip
        n = fenetres[enc] = par_fichier["fenetres"]
        y, s = oof["y"].to_numpy(), oof["score"].to_numpy(float)
        R, F = float((s[y == 1] >= seuil).mean()), float((s[y == 0] >= seuil).mean())
        ecartees = sorted((hors / projet).glob(f"{enc}__*.parquet"))
        if not ecartees:
            raise SystemExit(f"{hors / projet} : rien pour {enc} ; lancer hors_publication.py")
        h = pd.concat([pd.read_parquet(p) for p in ecartees], ignore_index=True)
        params, poids_ = modeles[enc], sha256(tete / "weights.npz")
        hors_site = h[["recording_id", "jeu", "point", "y", "score"]].merge(
            n, left_on="recording_id", right_index=True)  # fmt: skip
        rangee = {"C": float(m["C"]), "graine": int(m["seed"]), "sha256_poids": poids_,
                  "trained_at": m["trained_at"]}  # fmt: skip
        sortie["modeles"][f"{enc}:head:v1"] = {
            "genre": "tete", "encodeur": enc, "encodeur_sha256": encodeurs.get(enc),
            "fenetre_s": params["window_s"], "pas_s": params["hop_s"],
            "echantillonnage_hz": params["sample_rate"], "dimension": params["dim"],
            "entraine_le": m["trained_at"][:10], "C": m["C"], "graine": m["seed"],
            "fenetres_positives": m["n_pos"], "fenetres_negatives": m["n_neg"],
            "fichiers_positifs": int(par_fichier["y"].sum()),
            "fichiers_negatifs": int((par_fichier["y"] == 0).sum()),
            "sha256_poids": poids_,
            "sha256_manifeste": sha256(tete / "manifest.json"),
            "seuil": {
                "valeur": seuil, "statut": d["status"], "precision_demandee": m["min_precision"],
                "plancher": d["floor"], "part_du_jeu": d["annotated_prevalence"],
                "rappel_passages": R, "fausses_passages": F,
                "rappel_croise": d["crossfit_recall"], "precision_croisee": d["crossfit_precision"],
                "precision_croisee_ic": [d["crossfit_precision_lo"], d["crossfit_precision_hi"]],
                "precision_si_rare": {str(p): precision_rare(R, F, p) for p in PARTS},
            },
            "dans_les_jeux": {"ap_fichiers": ap(par_fichier["y"], par_fichier["score"]),
                              "au_seuil": signales(par_fichier.assign(
                                  jeu=jeu_de.reindex(par_fichier.index)), seuil)},
            "hors_site": juger(hors_site, seuil),
            "_controles": {"seuil_base": base.get("threshold"), "ap_base": base["metrics"]["ap"],
                           "positifs_manifeste": d["n_pos_recordings"],
                           "rappel_manifeste": d["recall"],
                           "perimes": perimees(h, par_fichier, publies, rangee)
                           + depassees(rec, derniere, par_fichier, m["trained_at"])
                           + points_changes(rec, h)},
        }  # fmt: skip
        if corrections:
            apres = h
            if retires:
                lues = sorted((hors.with_name(hors.name + "_corrigee") / projet).glob(
                    f"{enc}__*.parquet"))  # fmt: skip
                if not lues:
                    raise SystemExit(f"{projet}, {enc} : lancer hors_publication.py --corrections")
                apres = pd.concat([pd.read_parquet(p) for p in lues], ignore_index=True)
                sortie["modeles"][f"{enc}:head:v1"]["_controles"]["perimes"] += (
                    perimees_corrigees(apres, h, retires, sha_corr))  # fmt: skip
            sortie["modeles"][f"{enc}:head:v1"]["corrige"] = juger_corrige(apres, retires, points)
    for nom, g in comparaison.groupby("concurrent"):
        if "sans entraînement" not in nom:
            continue
        cle = "perch:classe" if ", logit " in nom else "perch:variante"
        g = g.merge(fenetres[PERCH], left_on="recording_id", right_index=True)
        sortie["modeles"][cle] = {
            "genre": "sortie", "encodeur": PERCH, "encodeur_sha256": encodeurs.get(PERCH),
            "sortie": nom.split(", ", 1)[1].removesuffix(" (sans entraînement)"),
            "hors_site": juger(g), "_controles": {},
        }  # fmt: skip
        if corrections:
            sortie["modeles"][cle]["corrige"] = juger_corrige(g, retires, points)
    sortie["comparaison"] = {  # AP par jeu de chaque concurrent du rapport publié
        c: {j: ap(x["y"], x["score"]) for j, x in g.groupby("jeu") if x["y"].nunique() == 2}
        for c, g in comparaison.groupby("concurrent")
    }
    manifeste = racine / "logits" / PERCH / "manifeste.json"
    sortie["sha256_perch_des_sorties"] = json.loads(manifeste.read_text("utf-8"))["sha256_modele"]
    return sortie
