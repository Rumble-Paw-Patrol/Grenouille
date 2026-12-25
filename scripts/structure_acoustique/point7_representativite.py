"""Point 7 : le test est-il aussi loin de l'entraînement que le terrain l'est ?

    uv run --no-sync python scripts/structure_acoustique/point7_representativite.py

Entrées : l'extraction du 14/12 (`rapports/structure_acoustique/<encodeur>/`), la base et la
partition des points en lecture seule, les logits de pluie de Perch 2.0. Environ 4 minutes.

- **Entraînement** : les fenêtres écoutées des lots 1 et 2.
- **Test** : les fenêtres écoutées de test_v1, 8 par enregistrement au plus (au hasard), chacune
  pesant 1 / probabilité de tirage de son enregistrement, puis sans poids.
- **Corpus** : l'échantillon équilibré du point 1 (4 fenêtres par enregistrement), sans les
  enregistrements écoutés, repondéré pour redonner à chaque point, mois et tranche horaire son
  poids réel. Deux lectures : tout le corpus, et le corpus des seuls points d'écoute absents de
  l'entraînement (la situation d'une nouvelle campagne).

Mesures : distance (1 − cosinus) à la plus proche fenêtre d'entraînement, et aux 10 plus proches en
contrôle ; probabilité qu'une fenêtre du corpus soit plus loin qu'une fenêtre du test (50 % : même
éloignement), intervalle à 95 % par tirage avec remise des points d'écoute (500 tirages).
Couverture : une fenêtre du corpus est « non couverte » par le test quand sa plus proche voisine
dans le test est plus loin que ne le sont 95 % des fenêtres du test de leur voisine d'un autre
point. Écrit `resultats/point7_*.csv`.
"""

from __future__ import annotations

import sys
import time

import commun as C
import distances as D
import numpy as np
import pandas as pd

sys.path.insert(0, str(C.ROOT / "scripts" / "jeux_v2"))
import commun_jeux as J  # noqa: E402

GRAINE = 20261224
PAR_ENREGISTREMENT = 8
TIRAGES = 500
SAISONS = {
    12: "déc.-avril",
    1: "déc.-avril",
    2: "déc.-avril",
    3: "déc.-avril",
    4: "déc.-avril",
    5: "mai-juin, nov.",
    6: "mai-juin, nov.",
    11: "mai-juin, nov.",
}


def pluie(rec: pd.DataFrame, cfg) -> pd.Series:
    """Classe de pluie de chaque enregistrement, règle de `tirage.py` (logit « Rain » de Perch,
    relatif au point d'écoute de la campagne). Médianes gardées en cache."""
    import tirage as T

    from kit.core.config import config_path

    cache = C.TRAVAIL / "pluie_enregistrements.parquet"
    if cache.exists():
        med = pd.read_parquet(cache)["Rain"]
    else:
        med = T.rain_table(config_path(cfg, "logits") / C.ENCODEURS[0])
        med = med.groupby("recording_id")["Rain"].median()
        med.to_frame().to_parquet(cache)
    m = rec["recording_id"].map(med)
    habituel = m.groupby(rec["campagne"] + "/" + rec["mic_id"]).transform("median")
    haut = m >= np.quantile(m.dropna(), 0.95)
    return pd.Series(
        np.where(haut & (m - habituel >= 1.5), "pluie", np.where(m <= habituel, "calme", "entre")),
        index=rec.index,
    )


def resume(d: np.ndarray, w: np.ndarray) -> dict:
    q = D.quantile_pondere(d, [0.25, 0.5, 0.75, 0.95], w)
    return dict(zip(("q25", "mediane", "q75", "q95"), q, strict=True))


def comparer(corpus, test, col: str, rng) -> tuple[float, float, float]:
    """(probabilité que le corpus soit plus loin que le test, bas, haut)."""
    a, wa, b, wb = (
        corpus[col].to_numpy(),
        corpus["poids"].to_numpy(),
        test[col].to_numpy(),
        test["poids"].to_numpy(),
    )
    centre = D.plus_loin(a, wa, b, wb)
    tirs = [
        D.plus_loin(a[fa > 0], (wa * fa)[fa > 0], b[fb > 0], (wb * fb)[fb > 0])
        for fa, fb in zip(
            D.tirages_par_point(corpus["point"], TIRAGES, rng),
            D.tirages_par_point(test["point"], TIRAGES, rng),
            strict=True,
        )
    ]
    return centre, *np.quantile(tirs, [0.025, 0.975])


def composition(rec: pd.DataFrame, test: pd.DataFrame, train_ids: set[str]) -> pd.DataFrame:
    """Part des enregistrements par modalité : corpus, test brut, test pondéré, entraînement."""
    lignes = []
    train = rec[rec["recording_id"].isin(train_ids)]
    for facteur in ("campagne", "tranche", "saison", "pluie"):
        for valeur in sorted(rec[facteur].dropna().unique()):
            t = test[facteur] == valeur
            lignes.append(
                {
                    "facteur": facteur,
                    "valeur": valeur,
                    "corpus_n": int((rec[facteur] == valeur).sum()),
                    "corpus": float((rec[facteur] == valeur).mean()),
                    "test_n": int(t.sum()),
                    "test": float(t.mean()),
                    "test_pondere": float(test["poids"][t].sum() / test["poids"].sum()),
                    "test_positifs": int(test["pos"][t].sum()),
                    "entrainement_n": int((train[facteur] == valeur).sum()),
                    "entrainement": float((train[facteur] == valeur).mean()),
                }
            )
    return pd.DataFrame(lignes)


def main() -> None:
    t0 = time.time()
    cfg, con = J.ouvrir()
    rec = J.enregistrements(con, cfg)
    rec["saison"] = rec["mois"].str[-2:].astype(int).map(SAISONS).fillna("juil.-oct.")
    rec["pluie"] = pluie(rec, cfg)
    test_rec = J.verite_test(con, rec.drop(columns=["saison", "pluie"]))
    test_rec = test_rec.merge(rec[["recording_id", "saison", "pluie"]], on="recording_id")
    test_rec["poids"] = 1 / test_rec["prob_tirage"]
    train_ids = {r for f in J.FILES_TRAIN for r in J.lire_file(f)["recording_id"]}
    composition(rec, test_rec, train_ids).to_csv(
        C.RESULTATS / "point7_composition.csv", index=False, float_format="%.4g"
    )
    lus = set(J.ecoutes(con)["recording_id"])
    infos = rec.set_index("recording_id")
    poids_test = test_rec.set_index("recording_id")["poids"]

    tirage = pd.read_parquet(C.RESULTATS / "tirage.parquet", columns=["recording_id", "equilibre"])
    equilibre = set(tirage.loc[tirage["equilibre"], "recording_id"])

    eloignement, couverture = [], []
    for encodeur in C.ENCODEURS:
        rng = np.random.default_rng(GRAINE)
        data, X = J.fenetres_etiquetees(con, encodeur, rec)
        X = D.unitaires(X)
        est_train = (data["jeu"] == J.TRAIN).to_numpy()
        train, Xtr = data[est_train].reset_index(drop=True), X[est_train]
        ordre = rng.permutation(np.flatnonzero(~est_train))
        rang = data.iloc[ordre].groupby("recording_id").cumcount().to_numpy()
        garde = np.sort(ordre[rang < PAR_ENREGISTREMENT])
        test, Xte = data.iloc[garde].reset_index(drop=True), X[garde]
        parts = test.groupby("recording_id")["y"].transform("size")
        test["poids"] = test["recording_id"].map(poids_test) / parts

        ech = pd.read_parquet(
            C.TRAVAIL / encodeur / "echantillon.parquet", columns=["recording_id"]
        )
        ligne = np.flatnonzero(
            ech["recording_id"].isin(equilibre & set(rec["recording_id"])).to_numpy()
        )
        corpus = ech.iloc[ligne][["recording_id"]].reset_index(drop=True)
        for c in ("point", "niveau", "campagne", "mois", "tranche", "saison", "pluie", "mic_id"):
            corpus[c] = corpus["recording_id"].map(infos[c])
        par_rec = corpus.drop_duplicates("recording_id").set_index("recording_id")
        poids = D.poids_corpus(par_rec, rec, ["campagne", "mic_id", "mois", "tranche"])
        corpus["poids"] = corpus["recording_id"].map(poids)
        perdu = poids.attrs["poids_perdu"]
        neuf = ~corpus["recording_id"].isin(lus).to_numpy()
        corpus = corpus[neuf].reset_index(drop=True)
        Xco = np.load(C.TRAVAIL / encodeur / "X16_echantillon.npy", mmap_mode="r")[ligne[neuf]]
        Xco = D.unitaires(Xco)

        for k in (1, 10):
            train_pts = train["point"].to_numpy(str)
            corpus[f"d{k}"] = D.distances(Xco, Xtr, k)
            test[f"d{k}"] = D.distances(Xte, Xtr, k)
            train[f"d{k}"] = D.distances(Xtr, Xtr, k, train_pts, train_pts)
        ailleurs = corpus[corpus["niveau"] != J.TRAIN]
        t2026 = test["niveau"].isin(["niveau1", "niveau2"])
        paires = {
            "tout le corpus": (corpus, test),
            "points absents de l'entraînement": (ailleurs, test),
            "points absents, 2026": (
                ailleurs[~ailleurs["campagne"].str.endswith("2023")],
                test[t2026],
            ),
            "points absents, 2023": (
                ailleurs[ailleurs["campagne"].str.endswith("2023")],
                test[~t2026],
            ),
            "test sans poids, tout le corpus": (corpus, test.assign(poids=1.0)),
        }
        for nom, (a, b) in paires.items():
            for k in (1, 10):
                p, bas, haut = comparer(a, b, f"d{k}", rng)
                eloignement.append(
                    {
                        "encodeur": encodeur,
                        "comparaison": nom,
                        "k": k,
                        "corpus_fenetres": len(a),
                        "corpus_points": a["point"].nunique(),
                        "test_fenetres": len(b),
                        "test_points": b["point"].nunique(),
                        **{f"corpus_{c}": v for c, v in resume(a[f"d{k}"], a["poids"]).items()},
                        **{f"test_{c}": v for c, v in resume(b[f"d{k}"], b["poids"]).items()},
                        "corpus_plus_loin": p,
                        "bas": bas,
                        "haut": haut,
                        "poids_perdu": perdu,
                    }
                )

        # Couverture : le test a-t-il une fenêtre semblable à chaque fenêtre du corpus ?
        pts = test["point"].to_numpy(str)
        entre_points = D.distances(Xte, Xte, 1, pts, pts)
        seuil = float(D.quantile_pondere(entre_points, 0.95, test["poids"].to_numpy())[0])
        # Les points du test lui-même sont écartés des voisines, pour que le corpus des points de
        # test ne paraisse pas couvert par sa propre ambiance.
        d_test = D.distances(Xco, Xte, 1, corpus["point"].to_numpy(str), pts)
        corpus["loin"] = d_test > seuil
        for facteur in ("ensemble", "campagne", "tranche", "saison", "pluie"):
            groupes = [("tout", corpus)] if facteur == "ensemble" else corpus.groupby(facteur)
            for valeur, g in groupes:
                couverture.append(
                    {
                        "encodeur": encodeur,
                        "facteur": facteur,
                        "valeur": valeur,
                        "seuil": seuil,
                        "fenetres": len(g),
                        "part_corpus": g["poids"].sum() / corpus["poids"].sum(),
                        "non_couvert": float(np.average(g["loin"], weights=g["poids"])),
                    }
                )
        print(
            f"{C.NOMS[encodeur]} : {len(train)} / {len(test)} / {len(corpus)} fenêtres "
            f"({time.time() - t0:.0f} s)",
            flush=True,
        )
        d = pd.concat(
            [
                t.assign(jeu=n)[["jeu", "d1", "poids", "niveau", "campagne"]]
                for n, t in (("corpus", corpus), ("test", test), ("train", train.assign(poids=1.0)))
            ]
        )
        d.to_parquet(C.TRAVAIL / encodeur / "point7_distances.parquet", index=False)
    for nom, table in (("eloignement", eloignement), ("couverture", couverture)):
        pd.DataFrame(table).to_csv(
            C.RESULTATS / f"point7_{nom}.csv", index=False, float_format="%.4g"
        )


if __name__ == "__main__":
    main()
