"""Étape 1 du banc : les embeddings des fenêtres écoutées, avec leur vérité et leur lieu.

    uv run --no-sync python scripts/banc_blanci/extraire.py --encodeur perch_v2-bacpipe1.3.5
    uv run --no-sync python scripts/banc_blanci/extraire.py --effectifs     (sans lire les stocks)

Lecture seule de la base (`mode=ro`) et des stocks. Fenêtres écoutées seulement
(`kit.inputs.dataset.training_set`), aucun négatif présumé.

Règle des positifs : dernière version de chaque écoute, intervalle encore valable, A. blanci sûr
(`blanci`, `blanci_chorus`). Un extrait qui ne porte qu'un « A. blanci ? » est douteux : il n'est
ni appris ni jugé. Dans le test, ses fenêtres sont gardées (`y_extrait` = -1) : juger_test.py doit
savoir qu'un enregistrement contient un doute pour ne pas le compter négatif. Une réécoute ne
remplace que ce qu'elle couvre : le reste de l'écoute d'avant est gardé (`restes_non_reecoutes`).

Sorties, dans rapports/autonomie-noel/banc/ (non versionné) :
- donnees/<encodeur>/{fenetres.parquet, X16.npy} : lot1 et lot2, le développement ;
- donnees/<encodeur>/statistiques.npz : moyenne et écart-type des embeddings par point d'écoute et
  par campagne, sans aucune étiquette (arithmétique d'embedding), sur l'échantillon équilibré de
  l'étude de structure acoustique ;
- donnees_hors_banc/<encodeur>/ : file de référence et écoutes « flag », gardées à part ;
- donnees_test_v1/<encodeur>/ : le test, que seul juger_test.py lit ;
- effectifs.json et donnees/<encodeur>/meta.json : effectifs, écarts, commit.

Des enregistrements du stock peuvent venir d'une ancienne piste (`kit blanci pistes`, simulation) :
le même calcul (`channels.channel_plan`) est fait ici sans rien écrire sur F:, et ils sont écartés.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import time
from pathlib import Path

import banc_commun as C
import numpy as np
import pandas as pd
import pyarrow.parquet as pq

from kit.core.config import config_path, load_config
from kit.core.db import encoder_params
from kit.embedding.channels import channel_plan, channel_rules
from kit.embedding.store import META_COLUMNS, PART_MARK, EmbeddingStore
from kit.heads.regularization.windows import domain_statistics
from kit.inputs.dataset import (
    add_versions,
    annotated_spans,
    current_intervals,
    load_spans,
    training_set,
)

ANNOTATIONS = C.ROOT / "detecteurs" / "Blanci" / "annotations"
ANNOTATEUR = "Léonard"
FILES = ("lot1", "lot2", "test_v1", "reference")
TROU_JOURS = 7  # trou qui sépare deux campagnes d'un site (qc.campaign_gap_days de Blanci)
RESTE_MIN = 5.0  # s : la plus longue fenêtre des encodeurs ; en dessous, aucune n'y tient
ECHANTILLON = C.ROOT / "rapports" / "structure_acoustique"


def lieux(con) -> pd.DataFrame:
    """Une ligne par enregistrement de la base (index : recording_id) : forêt, campagne, point
    d'écoute, jour local. Point d'écoute : la station du plan en 2023 (partition_v1.csv, un
    enregistreur y a pu en remplacer un autre), « campagne/enregistreur » en 2026 (un enregistreur
    revenu à une autre période est un autre point)."""
    r = pd.read_sql_query(
        "SELECT recording_id, dataset, site, mic_id, start_utc, duration_s FROM recordings", con
    )
    r["dataset"] = r["dataset"].astype(str)
    r["site"] = r["site"].fillna("inconnu").astype(str)
    local = pd.to_datetime(r["start_utc"], utc=True, errors="coerce", format="mixed")
    local = local - pd.Timedelta(hours=3)  # Guyane : UTC-3 toute l'année
    r["jour"] = local.dt.strftime("%Y-%m-%d").fillna("sans date")
    r["foret"] = r["site"].map(C.FORETS).fillna("autre")
    r["campagne"] = r["dataset"] + "/" + r["site"]
    r.loc[r["dataset"] == "2023", "campagne"] = r["site"] + " 2023"
    for site, part in r[r["dataset"] == "2026"].groupby("site"):
        jours = pd.to_datetime(pd.Series(sorted(set(part["jour"]) - {"sans date"})))
        bloc = (jours.diff().dt.days.fillna(0) > TROU_JOURS).cumsum()
        # nommée par son jour médian : quelques essais d'avant la pose décaleraient le premier
        milieu = jours.groupby(bloc).transform("median").dt.strftime("%Y-%m")
        nom = dict(zip(jours.dt.strftime("%Y-%m-%d"), site + " " + milieu, strict=True))
        r.loc[part.index, "campagne"] = part["jour"].map(nom).fillna(f"{site} sans date")
    r["point"] = r["campagne"] + "/" + r["mic_id"].fillna("?").astype(str)
    plan = pd.read_csv(ANNOTATIONS / "plan" / "partition_v1.csv", dtype=str)
    for p in plan[plan["dataset"] == "2023"].itertuples():
        ici = (r["dataset"] == "2023") & (r["site"] == p.site)
        r.loc[ici & r["mic_id"].isin(p.micros.split()), "point"] = p.point
    return r.set_index("recording_id")


def verite(intervalles: pd.DataFrame, recording_id: str, debut: float, fin: float) -> int:
    """1 (A. blanci sûr), -1 (« A. blanci ? » seul) ou 0, d'après les intervalles valables qui
    touchent ce morceau d'enregistrement (plus de 0,07 s, l'attaque d'une note)."""
    iv = intervalles[intervalles["recording_id"] == recording_id]
    touche = np.minimum(iv["end_s"], fin) - np.maximum(iv["start_s"], debut) > 0.07
    labels = set(iv.loc[touche, "label"])
    return 1 if labels & set(C.SURS) else -1 if "blanci_uncertain" in labels else 0


def restes_non_reecoutes(spans: pd.DataFrame, valables: pd.DataFrame) -> pd.DataFrame:
    """Morceaux des écoutes remplacées qu'aucune version plus récente ne couvre, avec leur vérité.
    Une écoute de 120 s dont seules les secondes 30 à 60 sont réécoutées garde 0-30 et 60-120 :
    leurs intervalles sont encore valables (`current_intervals`). Un seul cas au 24/12/2026, dans
    test_v1. `spans` : toutes les versions (`add_versions`)."""
    restes = []
    anciennes = spans["remplace_par"].notna()
    for rec, vieux in spans[anciennes].groupby("recording_id"):
        actuels = spans[~anciennes & (spans["recording_id"] == rec)]
        couvert = list(zip(actuels["start_s"], actuels["end_s"], strict=True))
        for x in vieux.sort_values("version", ascending=False).to_dict("records"):
            libres = [(x["start_s"], x["end_s"])]
            for a, b in couvert:
                libres = [
                    (u, v)
                    for debut, fin in libres
                    for u, v in ((debut, min(fin, a)), (max(debut, b), fin))
                    if v > u
                ]
            for debut, fin in libres:
                if fin - debut >= RESTE_MIN:
                    y = verite(valables, rec, debut, fin)
                    restes.append(x | {"start_s": debut, "end_s": fin, "y_extrait": y})
            couvert.append((x["start_s"], x["end_s"]))
    return pd.DataFrame(restes, columns=spans.columns).assign(remplace_par=pd.NA)


def extraits(con) -> pd.DataFrame:
    """Une ligne par extrait écouté, dernière version et ce qu'elle ne couvre pas : vérité
    (`y_extrait` : 1, 0, ou -1 pour un « A. blanci ? » seul ou un positif contesté), file, strate,
    probabilité de tirage, lieux."""
    spans, intervalles = annotated_spans(con)
    spans = add_versions(spans)
    recs = spans.set_index("span_id")["recording_id"]
    valables = intervalles[intervalles["valable"]]
    valables = valables.assign(recording_id=valables["span_id"].map(recs))
    surs = set(valables.loc[valables["label"].isin(C.SURS), "span_id"])
    doutes = set(valables.loc[valables["label"] == "blanci_uncertain", "span_id"])
    spans["y_extrait"] = np.select(
        [spans["span_id"].isin(surs), spans["span_id"].isin(doutes)], [1, -1], 0
    )
    spans["file"] = np.where(spans["source"] == "flag", "flag", "autre")
    spans["strate"], spans["prob_tirage"], spans["niveau"] = None, np.nan, None
    for nom in FILES:
        cand = pd.read_csv(ANNOTATIONS / "files_ecoute" / nom / "candidats.csv")
        debut = cand.groupby("recording_id")["offset_s"].apply(lambda s: s.to_numpy(float))
        for i in spans.index[spans["recording_id"].isin(debut.index)]:
            d = debut[spans.at[i, "recording_id"]]
            # même début à 1 s près (règle de presentation_10/chiffres.py)
            if (np.abs(d - spans.at[i, "start_s"]) <= 1).any():
                spans.at[i, "file"] = nom
        if "strate" in cand:
            par_rec = cand.drop_duplicates("recording_id").set_index("recording_id")
            ici = spans["file"] == nom
            for c in ("strate", "prob_tirage", "niveau"):
                spans.loc[ici, c] = spans.loc[ici, "recording_id"].map(par_rec[c])
    spans["prob_tirage"] = spans["prob_tirage"].astype(float)
    # après la file et la strate : un reste ne commence plus là où la file le proposait
    restes = restes_non_reecoutes(spans, valables)
    spans = spans[spans["remplace_par"].isna()]
    if len(restes):
        spans = pd.concat([spans, restes.astype(spans.dtypes)], ignore_index=True)
    spans["extrait_id"] = (
        spans["recording_id"] + "@" + spans["start_s"].map(lambda s: f"{float(s):.2f}")
    )
    # Extraits relus par un second annotateur (Benoît, file « doutes », 12/11/2026) : la dernière
    # écoute l'emporte, comme dans la base. Trois sont positifs dans cette relecture, chaque fois
    # avec un commentaire qui doute : écartés, ni appris ni jugés. Deux portaient déjà un A. blanci
    # sûr de Léonard, repris tel quel par Benoît ; le troisième était « non, faux ami » avant.
    # Sans cette règle, la base donne 29 positifs dans lot1 ; avec elle, les 26 des exports CSV.
    spans["_date"] = pd.to_datetime(spans["created_at"], utc=True, format="mixed")
    spans = spans.sort_values(["_date", "span_id"])
    relu = spans["extrait_id"].duplicated(keep=False)
    second = spans["annotator"].fillna("").str.casefold() != ANNOTATEUR.casefold()
    spans["conteste"] = relu & second & (spans["y_extrait"] == 1)
    spans.loc[spans["conteste"], "y_extrait"] = -1
    spans = spans.drop_duplicates("extrait_id", keep="last")
    lieu = lieux(con)[["dataset", "foret", "campagne", "point", "jour"]]
    spans = spans.join(lieu, on="recording_id")
    # un extrait hors de test_v1 mais pris sur un point ou un enregistrement du test
    test = spans[spans["file"] == "test_v1"]
    spans["touche_test"] = (spans["file"] != "test_v1") & (
        spans["point"].isin(test["point"]) | spans["recording_id"].isin(test["recording_id"])
    )
    keep = ["extrait_id", "recording_id", "start_s", "end_s", "y_extrait", "file", "source",
            "strate", "prob_tirage", "niveau", "dataset", "site", "foret", "campagne", "point",
            "jour", "touche_test", "conteste", "comment"]  # fmt: skip
    return spans[keep].sort_values(["recording_id", "start_s"]).reset_index(drop=True)


def effectifs(e: pd.DataFrame) -> dict:
    """Effectifs par file, puis par file et forêt (positifs : A. blanci sûr, dernière version)."""

    def resume(g: pd.DataFrame) -> dict:
        pos = g[g["y_extrait"] == 1]
        return {
            "extraits": len(g), "positifs": len(pos), "douteux": int((g["y_extrait"] < 0).sum()),
            "dont_contestes": int(g["conteste"].sum()),
            "enregistrements": g["recording_id"].nunique(),
            "enregistrements_positifs": pos["recording_id"].nunique(),
            "points": g["point"].nunique(), "points_positifs": pos["point"].nunique(),
            "touche_test": int(g["touche_test"].sum()),
        }  # fmt: skip

    return {
        "par_file": {k: resume(g) for k, g in e.groupby("file")},
        "par_file_et_foret": {f"{a}/{b}": resume(g) for (a, b), g in e.groupby(["file", "foret"])},
        "par_file_et_campagne": {
            f"{a} | {b}": resume(g) for (a, b), g in e.groupby(["file", "campagne"])
        },
    }


def decouper(e: pd.DataFrame, intervalles: pd.DataFrame, duree: float = 30.0) -> pd.DataFrame:
    """Test : un enregistrement écouté d'un bloc (120 s, 9 cas au 24/12/2026) devient quatre
    extraits de 30 s, sans quoi le maximum sur 120 s avantagerait ces extraits. Vérité de chaque
    morceau : `verite`."""
    long = (e["end_s"] - e["start_s"] > 1.5 * duree) & (e["file"] == "test_v1")
    morceaux = []
    for x in e[long].to_dict("records"):
        for debut in np.arange(x["start_s"], x["end_s"] - duree / 2, duree):
            fin = min(debut + duree, x["end_s"])
            y = verite(intervalles, x["recording_id"], debut, fin)
            morceaux.append(x | {
                "start_s": debut, "end_s": fin, "y_extrait": y,
                "extrait_id": f"{x['recording_id']}@{debut:.2f}",
            })  # fmt: skip
    if not morceaux:
        return e
    return pd.concat([e[~long], pd.DataFrame(morceaux)], ignore_index=True)


def attacher(fenetres: pd.DataFrame, e: pd.DataFrame, tolerance: float = 0.006) -> pd.DataFrame:
    """Chaque fenêtre (recording_id, offset_s, dur_s) et son extrait : celui qui la contient en
    entier (`dedans`), sinon celui qui la couvre le plus s'il en couvre plus de la moitié
    (fenêtre à cheval sur deux extraits qui se touchent, test_v1). Les autres sont écartées."""
    m = fenetres.reset_index(names="ligne").merge(
        e[["extrait_id", "recording_id", "start_s", "end_s"]], on="recording_id"
    )
    fin = m["offset_s"] + m["dur_s"]
    m["commun"] = np.minimum(fin, m["end_s"]) - np.maximum(m["offset_s"], m["start_s"])
    m["dedans"] = m["commun"] >= m["dur_s"] - tolerance
    m = m[m["commun"] > m["dur_s"] / 2 + tolerance]
    m = m.sort_values(["ligne", "commun", "start_s"], ascending=[True, False, True])
    return m.drop_duplicates("ligne").drop(columns=["start_s", "end_s", "commun"])


def lire_stock(store: EmbeddingStore, annotes: set[str]):
    """(fenêtres des enregistrements annotés, leurs embeddings float16, contenu du stock). Seuls
    les groupes de lignes qui contiennent un enregistrement annoté sont lus en entier."""
    metas, embs, contenu = [], [], []
    chemins = list(store.fragments())
    if not chemins:
        raise SystemExit(f"stock vide : {store.directory}")
    t0 = time.time()
    for k, chemin in enumerate(chemins):
        cle = (chemin.parent.parent.name, chemin.parent.name, chemin.stem.split(PART_MARK)[0])
        with pq.ParquetFile(chemin) as source:
            for groupe in range(source.num_row_groups):
                ids = source.read_row_group(groupe, columns=["recording_id"]).to_pandas()
                n = ids["recording_id"].value_counts()
                contenu.append(pd.DataFrame({"recording_id": n.index, "windows": n.to_numpy()})
                               .assign(dataset=cle[0], site=cle[1], month=cle[2]))  # fmt: skip
                ici = np.flatnonzero(ids["recording_id"].isin(annotes))
                if len(ici):
                    lot = source.read_row_group(groupe, columns=[*META_COLUMNS, "emb"])
                    emb = lot.column("emb").combine_chunks().flatten()
                    emb = emb.to_numpy(zero_copy_only=False).reshape(len(ids), -1)
                    metas.append(lot.select(META_COLUMNS).to_pandas().iloc[ici])
                    embs.append(emb[ici].astype(np.float16))
        if (k + 1) % 5 == 0 or k + 1 == len(chemins):
            print(f"  {k + 1}/{len(chemins)} partitions ({time.time() - t0:.0f} s)", flush=True)
    contenu = (
        pd.concat(contenu)
        .groupby(["recording_id", "dataset", "site", "month"], as_index=False)["windows"]
        .sum()
    )
    return pd.concat(metas, ignore_index=True), np.concatenate(embs), contenu


def statistiques_des_lieux(encodeur: str, lieu: pd.DataFrame, perimes: set[str]) -> dict:
    """Moyenne et écart-type des embeddings de chaque point d'écoute et de chaque campagne, sans
    étiquette, sur le tirage de l'étude de structure acoustique : 40 enregistrements par point en
    2026, 30 par point et par mois en 2023, répartis sur les jours et les heures, 4 fenêtres par
    enregistrement (`scripts/structure_acoustique/tirage.py`, graine 2026)."""
    dossier = ECHANTILLON / encodeur
    if not (dossier / "X16_echantillon.npy").exists():
        raise SystemExit(
            f"{dossier} absent : lancer scripts/structure_acoustique/extraire.py "
            f"--encodeur {encodeur}"
        )
    f = pd.read_parquet(dossier / "echantillon.parquet", columns=["recording_id"])
    garde = ~f["recording_id"].isin(perimes).to_numpy()
    X = np.load(dossier / "X16_echantillon.npy", mmap_mode="r")
    if len(f) != len(X):
        raise SystemExit(f"{dossier} : fenêtres et embeddings de longueurs différentes")
    f = f[garde].reset_index(drop=True)
    X = np.asarray(X[garde], dtype=np.float32)
    return {
        par: domain_statistics(X, lieu[par].reindex(f["recording_id"]).fillna("?").to_numpy(), par)
        for par in ("point", "campagne")
    }


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--encodeur", choices=C.ENCODEURS)
    ap.add_argument("--effectifs", action="store_true", help="compter les écoutes, sans stock")
    ap.add_argument("--sortie", type=Path, default=C.SORTIE)
    args = ap.parse_args()
    if not (args.encodeur or args.effectifs):
        ap.error("--encodeur ou --effectifs")
    t0 = time.time()
    cfg = load_config(detecteur="Blanci")
    con = C.connecter(config_path(cfg, "db"))
    e = extraits(con)
    nombres = effectifs(e)
    C.ecrire_json(args.sortie / "effectifs.json", nombres)
    print(pd.DataFrame(nombres["par_file"]).T.to_string(), flush=True)
    if not args.encodeur:
        return

    e = decouper(e, current_intervals(*load_spans(con)))
    params = encoder_params(con, args.encodeur)
    duree = float(params["window_s"])
    store = EmbeddingStore(config_path(cfg, "embeddings"), args.encodeur)
    lieu = lieux(con)
    meta, X, contenu = lire_stock(store, set(e["recording_id"]))
    if meta["window_id"].duplicated().any():
        raise SystemExit("une fenêtre est deux fois dans le stock (partitions à fondre)")

    plan = channel_plan(
        con, store, cfg["audio"]["channel"], channel_rules(cfg["audio"].get("channel_rules")),
        contents=contenu, thresholds=cfg["qc"],
    )  # fmt: skip
    perimes = plan[plan["stale"]]
    garde = ~meta["recording_id"].isin(perimes["recording_id"]).to_numpy()
    meta, X = meta[garde].reset_index(drop=True), X[garde]

    grille = meta.assign(dur_s=duree)
    donnees = training_set(con, grille)  # fenêtres écoutées étiquetées, règle du kit
    etiquette = donnees.set_index("window_id")[["y", "label"]]
    f = attacher(grille[["window_id", "recording_id", "offset_s", "dur_s"]], e)
    f = f.merge(e.drop(columns=["recording_id", "comment"]), on="extrait_id")
    f = f.sort_values("ligne").reset_index(drop=True)
    f["y"] = f["window_id"].map(etiquette["y"]).fillna(-1).astype(int)
    f["label"] = f["window_id"].map(etiquette["label"])

    info = {
        "encodeur": args.encodeur, "stock": store.directory.as_posix(), "dim": int(X.shape[1]),
        "fenetre_s": duree, "fenetres_du_stock": int(contenu["windows"].sum()),
        "enregistrements_du_stock": int(contenu["recording_id"].nunique()),
        "ancienne_piste_ecartes": perimes[
            ["recording_id", "dataset", "site", "month", "windows", "encoded", "expected"]
        ].to_dict("records"),
        "ancienne_piste_extraits": e.loc[
            e["recording_id"].isin(perimes["recording_id"]),
            ["extrait_id", "file", "y_extrait", "point"],
        ].to_dict("records"),
    }  # fmt: skip
    juges = f[(f["y_extrait"] >= 0)]
    dev = juges["file"].isin(C.FILES_DEV) & juges["dedans"] & ~juges["touche_test"]
    parts = {
        "dev": (C.dossier_dev(args.encodeur, args.sortie), juges[dev]),
        "test_v1": (C.dossier_test(args.encodeur, args.sortie), f[f["file"] == "test_v1"]),
        "hors_banc": (
            args.sortie / "donnees_hors_banc" / args.encodeur,
            f[~f["file"].isin([*C.FILES_DEV, "test_v1"])],
        ),
    }
    for nom, (dossier, part) in parts.items():
        dossier.mkdir(parents=True, exist_ok=True)
        lignes = part["ligne"].to_numpy()
        part = part.drop(columns="ligne").reset_index(drop=True)
        Xp = X[lignes]
        C.ecrire_atomique(dossier / "fenetres.parquet", lambda t, p=part: p.to_parquet(t))

        def enregistrer(t: Path, valeurs=Xp) -> None:
            with t.open("wb") as sortie:
                np.save(sortie, valeurs)

        C.ecrire_atomique(dossier / "X16.npy", enregistrer)
        attendus = e[(e["y_extrait"] >= 0) & e["file"].isin(set(part["file"]))]
        ext = part.drop_duplicates("extrait_id")
        info[nom] = {
            "extraits": len(ext), "extraits_positifs": int((ext["y_extrait"] == 1).sum()),
            "extraits_douteux": int((ext["y_extrait"] < 0).sum()),
            "points": int(ext["point"].nunique()), "fenetres": len(part),
            "fenetres_positives": int((part["y"] == 1).sum()),
            "fenetres_negatives": int((part["y"] == 0).sum()),
            "fenetres_non_apprises": int((part["y"] < 0).sum()),
            "extraits_positifs_sans_fenetre_positive": sorted(
                set(ext.loc[ext["y_extrait"] == 1, "extrait_id"])
                - set(part.loc[part["y"] == 1, "extrait_id"])
            ),
            "fenetres_positives_dans_extrait_negatif": int(
                ((part["y"] == 1) & (part["y_extrait"] == 0)).sum()
            ),
            "extraits_absents_du_stock": sorted(
                set(attendus["extrait_id"]) - set(ext["extrait_id"])
            ),
            "empreinte": C.empreinte(part, Xp),
        }  # fmt: skip
    stats = statistiques_des_lieux(args.encodeur, lieu, set(perimes["recording_id"]))
    manquants = set(f["point"][f["file"].isin([*C.FILES_DEV, "test_v1"])]) - set(
        stats["point"].names.tolist()
    )
    if manquants:
        raise SystemExit(f"points d'écoute sans statistiques : {sorted(manquants)[:5]}")
    tableaux = {}
    for par, s in stats.items():
        tableaux |= {
            f"{par}_noms": s.names.astype(str), f"{par}_moyenne": s.mean,
            f"{par}_ecart": s.std, f"{par}_effectif": s.count,
        }  # fmt: skip

    def enregistrer_stats(t: Path) -> None:
        with t.open("wb") as sortie:
            np.savez(sortie, **tableaux)

    C.ecrire_atomique(C.dossier_dev(args.encodeur, args.sortie) / "statistiques.npz",
                      enregistrer_stats)  # fmt: skip
    info["commit"] = subprocess.run(
        ["git", "-C", str(C.ROOT), "rev-parse", "--short", "HEAD"], capture_output=True, text=True
    ).stdout.strip()
    info["duree_s"] = round(time.time() - t0)
    C.ecrire_json(C.dossier_dev(args.encodeur, args.sortie) / "meta.json", info)
    print(json.dumps(info, indent=1, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
