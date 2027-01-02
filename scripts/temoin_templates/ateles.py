"""Atèles : témoin par templates, Perch et logistique avec les mêmes exemples (PROTOCOLE.md).

    uv run --no-sync python scripts/temoin_templates/ateles.py            (reprend les corrélations)
    uv run --no-sync python scripts/temoin_templates/ateles.py copies     (extraits d'archive)

Aucun cri n'est daté : le template est la seconde la plus forte du fichier, que personne n'a
écoutée. Base, audio et stocks en lecture seule ; sons M4A et tables de `etude-kwata`.
Sorties (rapports/swarm-janvier/temoin-templates/, non versionné) : `ateles_*.npz`, `ateles_*.csv`.
"""

from __future__ import annotations

import sys
import time

import mesure  # noqa: F401  (pose les chemins des autres scripts)

# isort: split
import commun as K
import numpy as np
import pandas as pd
import soundfile as sf
import temoin as T
from etiquettes import TRAME_S, niveau_bande
from mesure import (
    GRAINE,
    RACINE,
    SORTIE,
    TAILLES,
    connecter,
    decision,
    enregistrer,
    max_par_fichier,
    scores_templates,
    tete,
    unitaires,
)  # fmt: skip

BANDE = (300.0, 5300.0)
REGLAGE = T.Reglage(16_000, 512, 320, BANDE, groupe=3, tolerance=2)
SANS_FOND = T.Reglage(16_000, 512, 320, BANDE, groupe=3, tolerance=2, fond=False)
TIRAGES, FENETRE_S, DUREE_S = 30, 5.0, 1.0
JUGES = ("inaturalist", "tierstimmenarchiv")
VARIANTES = {  # nom : (réglage, durée du template, où le prendre)
    "témoin": (REGLAGE, DUREE_S, "fort"),
    "fond non retiré": (SANS_FOND, DUREE_S, "fort"),
    "template de 0,5 s": (REGLAGE, 0.5, "fort"),
    "template de 2 s": (REGLAGE, 2.0, "fort"),
    "découpé où Perch est sûr": (REGLAGE, DUREE_S, "perch"),
}


def moment_fort(niveau_db: np.ndarray, duree_s: float, entre=(0.0, np.inf)) -> tuple[float, float]:
    """(début, dB au-dessus du fond) des `duree_s` les plus fortes du son, dans `entre`."""
    w = max(1, min(len(niveau_db), round(duree_s / TRAME_S)))
    moy = np.convolve(10 ** (niveau_db / 10), np.ones(w) / w, "valid")
    t = np.arange(len(moy)) * TRAME_S
    permis = (t >= entre[0] - 1e-9) & (t <= max(entre[0], entre[1] - duree_s) + 1e-9)
    if not permis.any():
        permis[:] = True
    i = int(np.where(permis, moy, -np.inf).argmax())
    return float(t[i]), float(10 * np.log10(moy[i] + 1e-12) - np.percentile(niveau_db, 20))


def lire(chemin: str, debut_s: float, duree_s: float = FENETRE_S) -> np.ndarray:
    from kit.core.audio import resample

    with sf.SoundFile(chemin) as f:
        f.seek(min(max(0, round(debut_s * f.samplerate)), f.frames))
        x = f.read(round(duree_s * f.samplerate), dtype="float32", always_2d=True)[:, 0]
        return resample(x, f.samplerate, REGLAGE.sr)


def decouper_dans(chemin: str, debut_s: float, duree_s: float, total_s: float, r: T.Reglage):
    """Template à `debut_s`, le fond mesuré sur les 5 s autour."""
    t0 = max(0.0, min(debut_s + duree_s / 2 - FENETRE_S / 2, total_s - FENETRE_S))
    return T.decouper(T.image(lire(chemin, t0), r), r, debut_s - t0, duree_s)


def donnees() -> tuple[pd.DataFrame, pd.DataFrame, np.ndarray]:
    """(sons, fenêtres de Perch, embeddings), par le chemin de `scripts/etude_kwata`, la base étant
    ouverte sans rien écrire à côté."""
    K.choisir_kwata()
    from kit.core.config import load_config
    from kit.evaluation.head_benchmark import benchmark_data

    def stock(encodeur):
        con = connecter(K.BASE)
        d, X, _ = benchmark_data(con, load_config(None, RACINE / "detecteurs" / "Kwata"),
                                 encodeur, target="kwata")  # fmt: skip
        con.close()
        d = d.reset_index(drop=True)
        d["offset_s"] = [float(w.rsplit(":", 1)[1].split("/")[0]) for w in d["window_id"]]
        o = np.lexsort((d["offset_s"], d["recording_id"]))
        return d.iloc[o].reset_index(drop=True), np.asarray(X)[o]

    K.charger_stock = stock
    t = pd.read_csv(K.SORTIE / "fichiers.csv", low_memory=False)
    w, X = K.fenetres_perch(t)
    f = t[t["fid"].isin(w["fid"])].sort_values("fid").reset_index(drop=True)
    f["y"] = f["y_corrige"].astype(int)
    return f, w, X


def templates(f: pd.DataFrame, w: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, list]]:
    """(une ligne par positif : place des templates, dB, fenêtre de Perch ; templates)."""
    pos = f[f["y"] == 1].reset_index(drop=True)
    lignes, lots = [], {v: [] for v in VARIANTES}
    for r in pos.itertuples():
        n = niveau_bande(r.chemin)
        g = w[w["fid"] == r.fid]
        sur = float(g.loc[g["logit"].idxmax(), "offset_s"])
        places = {}
        for nom, (reg, duree, ou) in VARIANTES.items():
            entre = (sur, sur + FENETRE_S) if ou == "perch" else (0.0, np.inf)
            places[nom], exces = moment_fort(n, duree, entre)
            if nom == "témoin":
                debut, force = places[nom], exces
            lots[nom].append(decouper_dans(r.chemin, places[nom], duree, r.duree_s, reg))
        ecart = (g["offset_s"] + FENETRE_S / 2 - debut - DUREE_S / 2).abs()
        lignes.append({"fid": r.fid, "jeu": r.jeu, "groupe": r.groupe, "debut_s": debut,
                       "exces_db": force, "fenetre": int(ecart.idxmin()), "debut_perch_s": sur,
                       "logit_ici": float(g.loc[ecart.idxmin(), "logit"]),
                       "logit_max": float(g["logit"].max())})  # fmt: skip
    return pd.DataFrame(lignes), lots


def correlations(f: pd.DataFrame, jugees: pd.DataFrame, lots: dict) -> dict[str, np.ndarray]:
    """{variante : fenêtres × templates} sur les six fenêtres au plus de chaque son."""
    chemins = f.set_index("fid")["chemin"]
    lots = {v: T.Banque(a) for v, a in lots.items()}
    out = {v: [] for v in VARIANTES}
    for r in jugees.itertuples():
        x = lire(chemins[r.fid], r.offset_s)
        images = {reg: T.image(x, reg) for reg in (REGLAGE, SANS_FOND)}
        for v, (reg, _, _) in VARIANTES.items():
            out[v].append(T.correlations(images[reg], lots[v], reg)[0])
    return {v: np.stack(c) for v, c in out.items()}


def copies_d_archive() -> None:
    """Ce que vaudrait un template tiré d'un extrait d'archive contre la bande dont il vient, et
    contre les autres bandes : le défaut que le retrait des doublons évite."""
    t = pd.read_csv(K.SORTIE / "fichiers.csv", low_memory=False)
    par_uid = t.dropna(subset=["uid"]).drop_duplicates("uid").set_index("uid")
    ex = t[t["original"].isin(par_uid.index)]
    lots = []
    for r in ex.itertuples():
        debut, _ = moment_fort(niveau_bande(r.chemin), DUREE_S)
        lots.append(decouper_dans(r.chemin, debut, DUREE_S, r.duree_s, REGLAGE))
    banque, lignes = T.Banque(lots), []
    for uid in ex["original"].unique():
        sons = T.fenetres(par_uid.at[uid, "chemin"], REGLAGE, FENETRE_S, DUREE_S)
        c = np.max([T.correlations(T.image(x, REGLAGE), banque, REGLAGE)[0] for _, x in sons], 0)
        lignes += [(e, uid, uid == o, v) for e, o, v in zip(ex["uid"], ex["original"], c,
                                                            strict=True)]  # fmt: skip
    d = pd.DataFrame(lignes, columns=["extrait", "bande", "la_sienne", "corr"])
    d.to_csv(SORTIE / "ateles_extraits_archive.csv", index=False)
    print(d.groupby("la_sienne")["corr"].describe().round(2).to_string())
    print(d[d["la_sienne"]].round(2).to_string())


def main() -> None:
    SORTIE.mkdir(parents=True, exist_ok=True)
    if sys.argv[1:] == ["copies"]:
        copies_d_archive()
        return
    f, w, X = donnees()
    from encoder import instants

    garde = {r.fid: {round(o, 3) for o in instants(r.duree_s)} for r in f.itertuples()}
    vue = np.array([round(o, 3) in garde[i] for i, o in zip(w["fid"], w["offset_s"], strict=True)])
    jugees = w[vue]
    print(len(f), "sons,", len(jugees), "fenêtres jugées,", jugees["fid"].nunique(), "sons vus")
    cache = SORTIE / "ateles_correlations.npz"
    debut = time.perf_counter()
    if not cache.exists():
        m, lots = templates(f, w)
        m.to_csv(SORTIE / "ateles_templates.csv", index=False)
        print(f"templates : {time.perf_counter() - debut:.0f} s", flush=True)
        np.savez(cache, **correlations(f, jugees, lots))
        print(f"corrélations : {time.perf_counter() - debut:.0f} s", flush=True)
    m = pd.read_csv(SORTIE / "ateles_templates.csv")
    rang = pd.Series(f.index, index=f["fid"])
    fichier = rang[jugees["fid"]].to_numpy()
    c = {v: max_par_fichier(a, fichier, len(f)) for v, a in np.load(cache).items()}
    U = unitaires(X)
    c["voisin Perch"] = max_par_fichier(U[vue] @ U[m["fenetre"]].T, fichier, len(f))
    nu = jugees.groupby("fid")["logit"].max()[f["fid"]].to_numpy()

    repere = pd.read_parquet(K.SORTIE / "scores_instants.parquet").set_index("fid")
    repere = repere["Perch 5 s | jeu"][f["fid"]].to_numpy()

    copies, regles = [], []
    for juge in JUGES:
        la, app = (f["jeu"] == juge).to_numpy(), ((f["jeu"] != juge) & (f["y"] == 0)).to_numpy()
        y, src = f.loc[la, "y"].to_numpy(), np.flatnonzero(m["jeu"] != juge)
        poids = np.ones(app.sum())
        neg_w = jugees.index[app[fichier]].to_numpy()
        poids_w = (1 / w.loc[neg_w].groupby("fid")["fid"].transform("size")).to_numpy()
        h, k = np.nonzero(c["témoin"][np.ix_(la, src)] >= T.COPIE)
        copies += [(juge, f.loc[la, "fid"].iloc[a], m["fid"][src[b]]) for a, b in
                   zip(h, k, strict=True)]  # fmt: skip
        s = {("Perch nu", 0): [nu[la]], ("tous les exemples", 0): [repere[la]]}
        regles.append((juge, "Perch nu", 0, *decision(nu[la], nu[app], poids, y)))
        rng = np.random.default_rng(GRAINE)
        for k in TAILLES:
            fois = TIRAGES if k < len(src) else 1
            for _ in range(fois):
                choix = src[T.choisir(m["groupe"].to_numpy()[src], k, rng)]
                for v in c:
                    a, b = scores_templates(c[v][la], c[v][app], poids, choix)
                    s.setdefault((v, k), []).append(a)
                    if v == "témoin":
                        regles.append((juge, v, k, *decision(a, b, poids, y)))
                t = c["témoin"][np.ix_(la, choix)]
                s.setdefault(("maximum brut", k), []).append(t.max(1))
                mo, e = T.echelle(c["témoin"][np.ix_(app, choix)], poids)
                s.setdefault(("moyenne des templates", k), []).append(((t - mo) / e).mean(1))
                tt = tete(X[m["fenetre"].to_numpy()[choix]], X[neg_w], w.loc[neg_w, "groupe"],
                          poids_w)  # fmt: skip
                d = np.full(len(w), -np.inf)
                d[vue] = tt.decision_function(X[vue])
                s.setdefault(("logistique", k), []).append(
                    max_par_fichier(d[vue], fichier, len(f))[la])  # fmt: skip
            # Sources fortes : au moins 12 dB au-dessus du fond
            forts = src[m["exces_db"].to_numpy()[src] >= 12]
            r2 = np.random.default_rng([GRAINE, k])
            for _ in range(TIRAGES if k < len(forts) else 1):
                choix = forts[T.choisir(m["groupe"].to_numpy()[forts], k, r2)]
                a, _ = scores_templates(c["témoin"][la], c["témoin"][app], poids, choix)
                s.setdefault(("sources fortes", k), []).append(a)
        enregistrer(SORTIE / f"ateles_scores_{juge}.npz", y, f.loc[la, "groupe"], s)
        print(juge, len(src), "sources,", len(forts), "fortes", flush=True)
    pd.DataFrame(copies, columns=["jeu", "son", "template"]).to_csv(
        SORTIE / "ateles_copies.csv", index=False)  # fmt: skip
    pd.DataFrame(regles, columns=["jeu", "methode", "k", "rappel", "fausses"]).to_csv(
        SORTIE / "ateles_regle.csv", index=False)  # fmt: skip
    f.assign(nu=nu).to_csv(SORTIE / "ateles_sons.csv", index=False)
    print(f"{len(copies)} corrélations d'au moins {T.COPIE} ; {time.perf_counter() - debut:.0f} s")


if __name__ == "__main__":
    main()
