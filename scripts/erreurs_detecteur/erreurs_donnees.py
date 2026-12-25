"""Étape 1 des erreurs du détecteur : extraits de lot1 et lot2, et scores par campagne écartée.

    uv run --no-sync python scripts/erreurs_detecteur/erreurs_donnees.py --extraits
    uv run --no-sync python scripts/erreurs_detecteur/erreurs_donnees.py --embeddings <encodeur>
    uv run --no-sync python scripts/erreurs_detecteur/erreurs_donnees.py --scores <encodeur>

Protocole : PROTOCOLE.md. Lecture seule de la base et des stocks. Le jeu test_v1 n'est pas lu :
`base_des_lots` masque les tables d'annotation par des tables temporaires, en mémoire, qui ne
contiennent que les enregistrements de lot1 et lot2 pris sur un point d'écoute d'entraînement. Les
fonctions du kit et du banc appelées ensuite ne peuvent donc pas voir autre chose. Rien n'est lu
dans rapports/autonomie-noel/banc/.

Sorties (rapports/autonomie-noel/erreurs/, non versionné) : `extraits.parquet`,
`traces.parquet`, `donnees/<encodeur>/` (fenêtres et embeddings), `scores/<encodeur>/`, un fichier
par campagne écartée et par pli interne, ce qui permet la reprise.
"""

from __future__ import annotations

import argparse
import hashlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "signal_blanci"))

import signal_descripteurs  # noqa: E402, F401  (borne les fils, pose les chemins du dépôt)

# isort: split
import banc_commun as C  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

SORTIE = ROOT / "rapports" / "autonomie-noel" / "erreurs"
ENCODEURS = C.ENCODEURS[:2]  # BirdNET 2.4 et Perch 2.0
TOUCHE_S = 0.07  # s : durée commune qui fait compter un tracé dans l'extrait (l'attaque d'une note)


def base_des_lots(con, permis: set[str]):
    """La même connexion, où `spans`, `intervals` et `labels` ne montrent que `permis`."""
    con.execute("PRAGMA temp_store=MEMORY")
    con.execute("CREATE TEMP TABLE permis(recording_id TEXT PRIMARY KEY)")
    con.executemany("INSERT INTO permis VALUES (?)", [(i,) for i in sorted(permis)])
    con.execute(
        "CREATE TEMP TABLE spans AS SELECT * FROM main.spans "
        "WHERE recording_id IN (SELECT recording_id FROM permis)"
    )
    con.execute(
        "CREATE TEMP TABLE intervals AS SELECT * FROM main.intervals "
        "WHERE span_id IN (SELECT span_id FROM temp.spans)"
    )
    con.execute(
        "CREATE TEMP TABLE labels AS SELECT l.* FROM main.labels l CROSS JOIN main.windows w "
        "WHERE w.window_id = l.window_id AND w.recording_id IN (SELECT recording_id FROM permis)"
    )
    return con


def enregistrements_permis(con, cfg: dict) -> set[str]:
    """Ceux de lot1 et lot2, sur un point d'écoute d'entraînement ; erreur sinon."""
    import extraire as X

    from kit.annotation.plan import TRAIN, point_levels, read_partition

    lots = {
        r
        for nom in C.FILES_DEV
        for r in pd.read_csv(X.ANNOTATIONS / "files_ecoute" / nom / "candidats.csv")["recording_id"]
    }
    rec = pd.read_sql_query("SELECT recording_id, dataset, site, mic_id FROM recordings", con)
    rec = rec[rec["recording_id"].isin(lots)].reset_index(drop=True)
    niveau = point_levels(rec, read_partition(X.ANNOTATIONS / "plan" / "partition_v1.csv"), cfg)
    dehors = set(rec.loc[(niveau != TRAIN).to_numpy(), "recording_id"])
    if dehors:
        raise SystemExit(f"{len(dehors)} enregistrements des lots sur un point de test : arrêt")
    return lots


def ouvrir():
    """(configuration, base limitée aux lots)."""
    from kit.core.config import config_path, load_config

    cfg = load_config(detecteur="Blanci")
    con = C.connecter(config_path(cfg, "db"))
    return cfg, base_des_lots(con, enregistrements_permis(con, cfg))


def tables(con) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(extraits jugés, tracés encore valables qui les touchent), positions en secondes de
    l'enregistrement, bornées à l'extrait. Même vérité que `banc_blanci/extraire.py`."""
    import extraire as X

    X.FILES = C.FILES_DEV  # la file de test n'est pas ouverte, même pour ses seuls noms
    e = X.extraits(con)
    e = e[(e["y_extrait"] >= 0) & e["file"].isin(C.FILES_DEV)].reset_index(drop=True)
    rec = pd.read_sql_query("SELECT recording_id, mic_id, start_utc FROM recordings", con)
    e = e.merge(rec, on="recording_id")
    local = pd.to_datetime(e["start_utc"], utc=True, format="mixed") - pd.Timedelta(hours=3)
    e["heure"] = local.dt.hour + local.dt.minute / 60
    spans, iv = X.annotated_spans(con)
    iv = iv[iv["valable"]].merge(spans[["span_id", "recording_id"]], on="span_id")
    t = iv[["recording_id", "start_s", "end_s", "label", "quality"]].merge(
        e[["extrait_id", "recording_id", "start_s", "end_s"]].rename(
            columns={"start_s": "a", "end_s": "b"}
        ),
        on="recording_id",
    )
    t["debut"], t["fin"] = t[["start_s", "a"]].max(axis=1), t[["end_s", "b"]].min(axis=1)
    t = t[t["fin"] - t["debut"] > TOUCHE_S]
    colonnes = ["extrait_id", "debut", "fin", "label", "quality"]
    return e, t[colonnes].drop_duplicates().reset_index(drop=True)


def lire_tables() -> tuple[pd.DataFrame, pd.DataFrame]:
    return tuple(pd.read_parquet(SORTIE / f"{n}.parquet") for n in ("extraits", "traces"))


NOMS_CHERCHES = {
    "congénère": "cong[ée]n[èe]re",
    "Hyalinobatrachium": "hyalino|verre",
    "Adenomera": "adenom",
    "oiseau": "oiseau",
    "coléoptère": "col[ée]opt[èe]re",
}


def noms_des_faux_amis(spans: pd.DataFrame, iv: pd.DataFrame, e: pd.DataFrame) -> pd.DataFrame:
    """Une ligne par nom cherché : extraits de `e` à faux ami encore valable dont l'écoute porte ce
    nom, dans le champ espèce ou dans le commentaire. `iv` : intervalles encore valables."""
    f = iv.loc[iv["label"] == "false_friend", ["span_id", "start_s", "end_s"]].merge(
        spans[["span_id", "recording_id", "species", "comment"]], on="span_id"
    )
    f = f.merge(e[["extrait_id", "recording_id", "start_s", "end_s"]], on="recording_id",
                suffixes=("", "_e"))  # fmt: skip
    commun = f[["end_s", "end_s_e"]].min(axis=1) - f[["start_s", "start_s_e"]].max(axis=1)
    f = f[commun > TOUCHE_S]
    lignes = [
        {
            "nom": "tous les extraits à faux ami",
            "espece": f["extrait_id"].nunique(),
            "commentaire": f["extrait_id"].nunique(),
            "un_des_deux": f["extrait_id"].nunique(),
        }
    ]
    for nom, motif in NOMS_CHERCHES.items():
        a, b = (
            f[c].fillna("").astype(str).str.contains(motif, case=False)
            for c in ("species", "comment")
        )
        lignes.append({"nom": nom, **{
            k: f.loc[m, "extrait_id"].nunique()
            for k, m in (("espece", a), ("commentaire", b), ("un_des_deux", a | b))
        }})  # fmt: skip
    return pd.DataFrame(lignes)


# --- Embeddings -----------------------------------------------------------------------------------


def extraire(encodeur: str) -> None:
    """Fenêtres écoutées des extraits et leurs embeddings, mêmes règles que le banc : fenêtre
    entière dans l'extrait, étiquette de `kit.inputs.dataset.training_set`, enregistrements restés
    sur une ancienne piste écartés."""
    import extraire as X

    from kit.core.config import config_path
    from kit.core.db import encoder_params
    from kit.embedding.channels import channel_plan, channel_rules
    from kit.embedding.store import EmbeddingStore
    from kit.inputs.dataset import training_set

    dossier = SORTIE / "donnees" / encodeur
    if (dossier / "fenetres.parquet").exists() and (dossier / "X16.npy").exists():
        return
    cfg, con = ouvrir()
    e, _ = lire_tables()
    store = EmbeddingStore(config_path(cfg, "embeddings"), encodeur)
    duree = float(encoder_params(con, encodeur)["window_s"])
    meta, emb, contenu = X.lire_stock(store, set(e["recording_id"]))
    contenu = contenu[contenu["recording_id"].isin(set(e["recording_id"]))]
    plan = channel_plan(
        con, store, cfg["audio"]["channel"], channel_rules(cfg["audio"].get("channel_rules")),
        contents=contenu, thresholds=cfg["qc"],
    )  # fmt: skip
    garde = ~meta["recording_id"].isin(plan.loc[plan["stale"], "recording_id"]).to_numpy()
    meta, emb = meta[garde].reset_index(drop=True), emb[garde]
    grille = meta.assign(dur_s=duree)
    etiquette = training_set(con, grille).set_index("window_id")[["y", "label"]]
    f = X.attacher(grille[["window_id", "recording_id", "offset_s", "dur_s"]], e)
    f = f[f["dedans"]]
    lieux = ["extrait_id", "y_extrait", "foret", "campagne", "point", "jour"]
    f = f.merge(e[lieux], on="extrait_id").sort_values("ligne").reset_index(drop=True)
    f["y"] = f["window_id"].map(etiquette["y"]).fillna(-1).astype(int)
    f["label"] = f["window_id"].map(etiquette["label"])
    emb = emb[f.pop("ligne").to_numpy()]

    def enregistrer(t: Path) -> None:
        with t.open("wb") as sortie:
            np.save(sortie, emb)

    C.ecrire_atomique(dossier / "X16.npy", enregistrer)
    C.ecrire_atomique(dossier / "fenetres.parquet", lambda t: f.to_parquet(t))
    print(f"{encodeur} : {f['extrait_id'].nunique()} extraits, {len(f)} fenêtres", flush=True)


def charger(encodeur: str) -> tuple[pd.DataFrame, np.ndarray]:
    """Fenêtres et embeddings des extraits que les deux stocks contiennent."""
    dossiers = [SORTIE / "donnees" / e for e in ENCODEURS]
    communs = set.intersection(
        *(set(pd.read_parquet(d / "fenetres.parquet")["extrait_id"]) for d in dossiers)
    )
    f = pd.read_parquet(SORTIE / "donnees" / encodeur / "fenetres.parquet")
    X = np.load(SORTIE / "donnees" / encodeur / "X16.npy").astype(np.float32)
    return C.garder(f, X, communs)


# --- Scores ---------------------------------------------------------------------------------------


def morceaux(f: pd.DataFrame) -> list[tuple[str, str, np.ndarray, np.ndarray]]:
    """(campagne écartée, rôle, fenêtres apprises, fenêtres notées). Rôle « test » : la campagne
    écartée, notée par la tête apprise sur toutes les autres. « interne<k> » : un pli des autres
    campagnes, noté par la tête apprise sur leurs autres plis ; ces scores ne servent qu'au
    seuil."""
    import signal_etude as S

    e = C.extraits_de(f)
    out = []
    for tour, (train, test) in C.tours(f, "campagne").items():
        campagne = tour.split("=", 1)[1]
        out.append((campagne, "test", train, test))
        ext = e[e["campagne"] != campagne]
        plis = S.plis_internes(*(ext[c].to_numpy() for c in ("point", "jour", "y")))
        pli = f["extrait_id"].map(dict(zip(ext.index, plis, strict=True)))
        for k in sorted(set(plis)):
            dedans = train[(pli.iloc[train] != k).to_numpy()]
            out.append((campagne, f"interne{k}", dedans, np.flatnonzero(pli == k)))
    return out


def noter(encodeur: str) -> pd.DataFrame:
    """Une ligne par (campagne écartée, rôle, fenêtre) : `score`, d'une tête qui n'a pas appris la
    fenêtre. Le réglage C se choisit une fois par campagne écartée, sur les autres campagnes ; ses
    têtes internes le reprennent. Un fichier par morceau, sous l'empreinte des données."""
    from kit.core.config import load_config
    from kit.heads.head import choose_C, fit_and_score

    f, X = charger(encodeur)
    tete = load_config(detecteur="Blanci")["head"]
    dossier = SORTIE / "scores" / encodeur / C.empreinte(f, X)
    parts = []
    for campagne, role, train, test in morceaux(f):
        cle = hashlib.sha256(campagne.encode()).hexdigest()[:8]
        chemin = dossier / f"{cle}_{role}.parquet"
        if not chemin.exists():
            y = np.zeros(len(f), dtype=int)  # les étiquettes notées restent masquées
            y[train] = f["y"].to_numpy()[train]
            groupes, _ = C.groupes_internes(f, train)
            if role == "test":  # premier morceau de chaque campagne
                reglage = choose_C(
                    "logistic", X, y, groupes, train, tete["C_grid"], tete["n_splits"], tete["seed"]
                )
            else:
                reglage = float(pd.read_parquet(dossier / f"{cle}_test.parquet")["C"].iloc[0])
            s = fit_and_score(
                "logistic", X, y, groupes, train, test, C=reglage, seed=tete["seed"]
            )  # fmt: skip
            t = f.iloc[test][["window_id", "extrait_id", "offset_s", "dur_s"]].assign(
                campagne=campagne, role=role, score=np.asarray(s, dtype=float), C=reglage
            )
            C.ecrire_atomique(chemin, lambda p, t=t: t.to_parquet(p))
            print(f"  {encodeur}, {campagne}, {role} : fait", flush=True)
        parts.append(pd.read_parquet(chemin))
    table = pd.concat(parts, ignore_index=True)
    C.ecrire_atomique(SORTIE / f"scores_{encodeur}.parquet", lambda p: table.to_parquet(p))
    return table


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--extraits", action="store_true", help="écrire extraits et tracés")
    ap.add_argument("--noms", action="store_true", help="compter les noms notés aux faux amis")
    ap.add_argument("--embeddings", choices=ENCODEURS)
    ap.add_argument("--scores", choices=ENCODEURS, help="après --embeddings des deux encodeurs")
    args = ap.parse_args()
    if args.extraits:
        _, con = ouvrir()
        for nom, t in zip(("extraits", "traces"), tables(con), strict=True):
            C.ecrire_atomique(SORTIE / f"{nom}.parquet", lambda p, t=t: t.to_parquet(p))
            print(f"{nom} : {len(t)}")
    if args.noms:
        import extraire as X

        spans, iv = X.annotated_spans(ouvrir()[1])
        t = noms_des_faux_amis(spans, iv[iv["valable"]], lire_tables()[0])
        C.ecrire_atomique(SORTIE / "noms_faux_amis.csv", lambda p: t.to_csv(p, index=False))
        print(t.to_string(index=False))
    if args.embeddings:
        extraire(args.embeddings)
    if args.scores:
        noter(args.scores)


if __name__ == "__main__":
    main()
