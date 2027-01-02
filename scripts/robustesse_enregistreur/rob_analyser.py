"""Étape 2 : notes des sons altérés, comparées à leur version d'origine (PROTOCOLE.md).

    uv run --no-sync python scripts/robustesse_enregistreur/rob_analyser.py noter --projet Gunshot
    uv run --no-sync python scripts/robustesse_enregistreur/rob_analyser.py comparer

`noter` (un processus par projet) apprend la logistique sur les autres publications et range
`<sortie>/<Projet>/scores.parquet` et `seuils.csv`. `comparer` lit ces tables et écrit
`notes.csv`, `ap.csv`, `ap_ecart.csv`, `bascules.csv`, `pertes.csv`, `pertes_ecart.csv`,
`etendues.csv`, `etendues_jeu.csv` et `figures/alterations.png`.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import rob_encoder as E

for _d in (E.ROOT / "scripts" / "seuils_projets",):
    if str(_d) not in sys.path:
        sys.path.append(str(_d))

SEUILS = E.ROOT / "rapports" / "swarm-janvier" / "seuils" / "scores"
FAUSSES = 0.05  # part des fenêtres négatives des autres publications que le seuil laisse passer
TIRAGES = 10_000
MESURES = ("perch", "logistique")
# Repères comparés entre jeux : (classe, quantile) des notes.
PARTS = {"positifs": (1, 0.5), "negatifs": (0, 0.95)}
TEMOIN = E.A.TEMOIN
SANS_INTERVALLE = ("savane",)  # deux séances de tir, trois dates d'orage : aucun intervalle seul


# --- Notes ----------------------------------------------------------------------------------------


def rassembler(dossier: Path) -> tuple[pd.DataFrame, np.ndarray]:
    """Une ligne par son et par altération (`perch` : sortie sans entraînement), et les
    embeddings dans le même ordre."""
    t = pd.read_csv(dossier / "echantillon.csv", index_col="recording_id")
    colonnes = E.COLONNES[dossier.name]
    lignes, blocs = [], []
    for i, s in t.iterrows():
        fichier = dossier / "sons" / f"{i}.npz"
        if not fichier.exists():
            continue
        with np.load(fichier) as z:
            g = pd.DataFrame({"alteration": z["noms"], "perch": z["z"][:, colonnes].max(1)})
            blocs.append(z["X"])
            m = json.loads(str(z["mesures"]))
        lignes.append(g.assign(recording_id=i, jeu=s["jeu"], source=s["source"], y=int(s["y"]),
                               point=s["point"], **m))  # fmt: skip
    if not lignes:
        raise SystemExit(f"{dossier} : aucun son encodé")
    return pd.concat(lignes, ignore_index=True), np.vstack(blocs)


def noter(projet: str, sortie: Path) -> None:
    import banc_projets as BP
    import projets as P
    import scores as S

    P.choisir(projet)
    t, Z = rassembler(sortie / projet)
    f, X = P.charger(projet, P.PERCH)
    paires, cfg = P.voisins(projet), P.configuration(projet)
    t["logistique"], t["stock_perch"], t["stock_logistique"], t["cosinus"] = [np.nan] * 4
    lignes_stock = pd.Series(np.arange(len(f)), index=[f["recording_id"], f["offset_s"]])
    logits = pd.read_parquet(P.dossier(projet) / "donnees" / "logits.parquet")
    brut = f["window_id"].map(logits.set_index("window_id")[P.REFERENCES[projet]]).to_numpy(float)
    seuils = []
    for source in sorted(t["source"].unique()):
        ici = np.flatnonzero(t["source"] == source)
        appris = np.flatnonzero((f["source"] != source).to_numpy())
        juges = np.flatnonzero((f["source"] == source).to_numpy())
        appris = P.plafonner(f, S.sans_voisins(f, appris, juges, paires))
        origine = ici[(t["alteration"].iloc[ici] == "origine").to_numpy()]
        stock = lignes_stock.loc[
            pd.MultiIndex.from_frame(t.iloc[origine][["recording_id", "debut_s"]])
        ].to_numpy()
        # fausses fenêtres de `f` : les sons altérés, puis les mêmes fenêtres lues dans le stock
        alteres = t.iloc[ici].assign(offset_s=0.0, dur_s=5.0, window_id="", label="", jour="")
        g = pd.concat([f.iloc[appris], alteres[f.columns], f.iloc[stock]], ignore_index=True)
        M = np.vstack([np.asarray(X[appris], np.float32), Z[ici], np.asarray(X[stock], np.float32)])
        n = len(appris)
        s, _ = BP.noter_tour(g, M, "logistic", np.arange(n), np.arange(n, len(g)), cfg)
        t.loc[t.index[ici], "logistique"] = s[: len(ici)]
        a, b = Z[origine], np.asarray(X[stock], np.float32)
        cos = (a * b).sum(1) / np.linalg.norm(a, axis=1) / np.linalg.norm(b, axis=1)
        t.loc[t.index[origine], ["stock_perch", "stock_logistique", "cosinus"]] = np.column_stack(
            [brut[stock], s[len(ici) :], cos])  # fmt: skip
        c = pd.read_parquet(SEUILS / projet / f"{source}.parquet")
        c = c[(c["role"] == "choix") & (c["y"] == 0)]
        seuils.append({"source": source, "negatifs": len(c)}
                      | {m: seuil_fausses(c[m].to_numpy(), FAUSSES) for m in MESURES})  # fmt: skip
        print(f"{projet} sans {source} : {len(ici)} sons altérés notés", flush=True)
    pd.DataFrame(seuils).to_csv(sortie / projet / "seuils.csv", index=False)
    t.to_parquet(sortie / projet / "scores.parquet", index=False)
    controler(t)


def controler(t: pd.DataFrame) -> None:
    """Les sons de 5 s au plus, hors Vietnam recoupé, doivent retrouver le stock. `E` les lit
    depuis le début, sans rien autour : mêmes échantillons."""
    o = t[(t["alteration"] == "origine") & (t["jeu"] != "vietnam")]
    for nom, g in o.groupby("jeu"):
        print(f"  {nom} : cosinus au stock {g['cosinus'].min():.5f} au moins, écart de sortie "
              f"{(g['perch'] - g['stock_perch']).abs().max():.4f} au plus")  # fmt: skip


def seuil_fausses(negatifs: np.ndarray, part: float) -> float:
    import regles

    return float(regles.seuil_fausses(negatifs, part))


# --- Comparaison ----------------------------------------------------------------------------------


def ap(y: np.ndarray, s: np.ndarray, poids: np.ndarray) -> np.ndarray:
    """Précision moyenne pondérée, une par ligne de `poids` ; égale à celle de scikit-learn,
    ex æquo compris. NaN si un tirage n'a aucun positif."""
    ordre = np.argsort(-s, kind="stable")
    y, s, w = y[ordre], s[ordre], np.atleast_2d(poids)[:, ordre].astype(float)
    fin = np.append(np.flatnonzero(np.diff(s)), len(s) - 1)
    vp = np.cumsum(w * (y == 1), axis=1)[:, fin]
    tous = np.cumsum(w, axis=1)[:, fin]
    with np.errstate(invalid="ignore", divide="ignore"):
        precision = np.where(tous > 0, vp / tous, 0.0)
        return (np.diff(vp, axis=1, prepend=0.0) * precision).sum(1) / vp[:, -1]


def p_bilaterale(ecarts: np.ndarray) -> float:
    """p d'un écart nul d'après ses tirages avec remise, (k + 1) / (n + 1) de chaque côté."""
    n = len(ecarts)
    return min(1.0, 2 * (1 + min((ecarts <= 0).sum(), (ecarts >= 0).sum())) / (n + 1))


def quantile_tire(s: np.ndarray, poids: np.ndarray, part: float) -> np.ndarray:
    """Quantile pondéré, un par ligne de `poids` : la plus petite note qui atteint `part`."""
    ordre = np.argsort(s)
    cumul = np.cumsum(poids[:, ordre], axis=1)
    return s[ordre][(cumul >= part * cumul[:, -1:] - 1e-9).argmax(1)]


def pertes(avant: np.ndarray, apres: np.ndarray, poids: np.ndarray) -> dict[str, float]:
    """Parmi les sons signalés avant, la part qui ne l'est plus, et son intervalle à 95 %. NaN si
    aucun ne l'était ; les tirages sans aucun son signalé avant sont écartés."""
    perdus = avant & ~apres
    rendu = {"n": len(avant), "detectes": int(avant.sum()), "perdus": int(perdus.sum()),
             "gagnes": int((~avant & apres).sum())}  # fmt: skip
    if not avant.any():
        return rendu | {"part": np.nan, "bas": np.nan, "haut": np.nan}
    sur = poids[:, avant].sum(1)
    parts = poids[:, perdus].sum(1)[sur > 0] / sur[sur > 0]
    bas, haut = np.percentile(parts, [2.5, 97.5])
    return rendu | {"part": perdus.sum() / avant.sum(), "bas": bas, "haut": haut}


def ecart_pertes(
    a: tuple[np.ndarray, np.ndarray], b: tuple[np.ndarray, np.ndarray], poids: np.ndarray
) -> dict[str, float]:
    """Part de sons perdus de `b` moins celle de `a`, chacune parmi ses propres sons signalés, et
    son intervalle à 95 % sur les mêmes tirages. `a` et `b` : (signalés avant, signalés après)."""
    parts, tires = [], []
    for avant, apres in (a, b):
        perdus, sur = avant & ~apres, poids[:, avant].sum(1)
        parts.append(perdus.sum() / avant.sum() if avant.any() else np.nan)
        tires.append(poids[:, perdus].sum(1) / np.where(sur > 0, sur, np.nan))
    d = tires[1] - tires[0]
    d = d[np.isfinite(d)]
    bas, haut = np.percentile(d, [2.5, 97.5]) if len(d) else (np.nan, np.nan)
    return {"detectes_a": int(a[0].sum()), "detectes_b": int(b[0].sum()), "part_a": parts[0],
            "part_b": parts[1], "ecart": parts[1] - parts[0], "bas": bas, "haut": haut}  # fmt: skip


def comparer_pertes(
    vus: dict[str, tuple[pd.DataFrame, np.ndarray]], noms: list[str], poids: np.ndarray
) -> list[dict]:
    """Pertes de la logistique (b) contre celles de Perch (a), parmi les sons avec la cible.
    `sons` : « propres », chaque note sur les sons qu'elle signale ; « communs », les deux sur les
    sons que toutes deux signalent, ce qui écarte l'effet du choix des sons."""
    avant, apres = {}, {}
    for m, (w, limite) in vus.items():
        avant[m] = (w["y"] == 1).to_numpy() & (w["origine"].to_numpy() >= limite)
        apres[m] = {n: w[n].to_numpy() >= limite for n in noms}
    communs = avant["perch"] & avant["logistique"]
    lignes = []
    for n in noms:
        w = vus["perch"][0]  # les jeux où l'altération a un objet pour tous les sons
        la = w[n].notna().groupby(w["jeu"]).transform("all").to_numpy()
        for sons, garde in (("propres", la), ("communs", la & communs)):
            a, b = ((avant[m] & garde, apres[m][n]) for m in ("perch", "logistique"))
            lignes.append({"alteration": n, "sons": sons} | ecart_pertes(a, b, poids))
    return lignes


def comparer_ap(aps: dict[str, dict[str, dict[str, tuple[float, np.ndarray]]]]) -> list[dict]:
    """AP de la logistique (b) contre celle de Perch (a), sur les mêmes tirages. `aps` : mesure,
    altération, jeu → (AP, AP tirées). Par jeu, puis en moyenne des jeux : `ecart`, l'AP de b moins
    celle de a (qui trie le mieux) ; `tenue`, le changement d'AP de b moins celui de a (qui résiste
    le mieux à l'altération). Positif : en faveur de la logistique."""
    lignes = []
    for nom, jeux in aps["perch"].items():
        groupes = {j: [j] for j in jeux} | {"moyenne": list(jeux)}
        for j, liste in groupes.items():
            (a, ta), (b, tb), (a0, ta0), (b0, tb0) = (
                tuple(np.mean([aps[m][n][k][i] for k in liste], axis=0) for i in (0, 1))
                for n in (nom, "origine") for m in MESURES)  # fmt: skip
            ligne = {"alteration": nom, "jeu": j, "jeux": len(liste), "ap_a": a, "ap_b": b}
            for k, e, d in (("ecart", b - a, tb - ta),
                            ("tenue", (b - b0) - (a - a0), (tb - tb0) - (ta - ta0))):  # fmt: skip
                bas, haut = np.percentile(d, [2.5, 97.5])
                ligne |= {k: e, f"{k}_bas": bas, f"{k}_haut": haut}
            lignes.append(ligne)
    return lignes


def par_jeu(ecarts: dict[str, float], tires: dict[str, np.ndarray], bases: dict[str, float]):
    """L'effet d'une altération dans chaque jeu, rapporté à l'étendue des `bases`. `comble` :
    subie par le seul jeu le plus haut (ou l'un d'eux), elle le ramène au niveau du plus bas."""
    etendue = ecart_max(list(bases.values()))
    plus_haut = max(bases.values())
    for j, e in ecarts.items():
        bas, haut = np.percentile(tires[j], [2.5, 97.5])
        yield {"jeu": j, "ecart": e, "bas": bas, "haut": haut, "etendue": etendue,
               "part": abs(e) / etendue if etendue else np.nan,
               "comble": bool(etendue and bases[j] == plus_haut and -e >= etendue)}  # fmt: skip


def holm(p: np.ndarray) -> np.ndarray:
    ordre = np.argsort(p)
    corrige = np.maximum.accumulate(np.asarray(p)[ordre] * np.arange(len(p), 0, -1))
    rendu = np.empty(len(p))
    rendu[ordre] = np.minimum(corrige, 1.0)
    return rendu


def large(t: pd.DataFrame, mesure: str) -> pd.DataFrame:
    """Une ligne par son, une colonne par altération (NaN : sans objet)."""
    w = t.pivot(index="recording_id", columns="alteration", values=mesure)
    infos = t.drop_duplicates("recording_id").set_index("recording_id")
    return infos[["jeu", "source", "point", "y"]].join(w)


def comparer_projet(
    t: pd.DataFrame, seuils: pd.DataFrame, tirages: int = TIRAGES, graine: int = E.GRAINE
) -> dict[str, pd.DataFrame]:
    """Les tables d'un projet : notes (écart médian), ap, bascules (par jeu, sur tous les sons),
    pertes (jeux réunis, sur les seuls sons signalés avant), ap_ecart et pertes_ecart (logistique
    contre Perch), etendues (effet moyen des jeux) et etendues_jeu (effet dans chaque jeu)."""
    import regles

    noms = [n for n in E.A.NOMS if n != "origine" and n in set(t["alteration"])]
    notes, aps, bascules, etendues, perdus, etendues_jeu = [], [], [], [], [], []
    vus, tries = {}, {}
    for mesure in MESURES:
        w = large(t, mesure)
        rng = np.random.default_rng(graine)  # mêmes tirages pour les deux mesures
        poids = regles.poids_tirage(
            w["point"].to_numpy(),
            w.index.to_numpy(),
            (w["jeu"] + "|" + w["y"].astype(str)).to_numpy(),
            tirages,
            rng,
        )
        un = np.ones((1, len(w)))
        y, jeux = w["y"].to_numpy(), sorted(w["jeu"].unique())
        lieu = {j: np.flatnonzero((w["jeu"] == j).to_numpy()) for j in jeux}
        base = w["origine"].to_numpy()
        ap0 = {j: (ap(y[i], base[i], un[:, i])[0], ap(y[i], base[i], poids[:, i]))
               for j, i in lieu.items()}  # fmt: skip
        tries[mesure] = {"origine": ap0}
        quantiles = {j: reperes(y[i], base[i]) for j, i in lieu.items()}
        bases = {"ap": {j: a for j, (a, _) in ap0.items()}}
        bases |= {k: {j: q[k] for j, q in quantiles.items()} for k in PARTS}
        tires0 = {(k, j): quantile_tire(base[i[y[i] == c]], poids[:, i[y[i] == c]], part)
                  for k, (c, part) in PARTS.items() for j, i in lieu.items()}  # fmt: skip
        ligne = {"mesure": mesure, "ap": ecart_max([a for a, _ in ap0.values()])}
        ligne |= {
            k: ecart_max([q[k] for q in quantiles.values()]) for k in ("positifs", "negatifs")
        }
        etendues.append({"alteration": "étendue entre jeux", **ligne})
        limite = w["source"].map(seuils.set_index("source")[mesure]).to_numpy(float)
        vus[mesure] = (w, limite)
        for j, i in lieu.items():
            aps.append({"mesure": mesure, "alteration": "origine", "jeu": j, "ap": ap0[j][0]})
            for c in (0, 1):
                k = i[y[i] == c]
                bascules.append(
                    {
                        "mesure": mesure,
                        "alteration": "origine",
                        "jeu": j,
                        "y": c,
                        "n": len(k),
                        "signales": (base[k] >= limite[k]).mean(),
                    }
                )
        for nom in noms:
            s = w[nom].to_numpy()
            la = [j for j in jeux if np.isfinite(s[lieu[j]]).all()]
            if not la:
                continue
            ecarts, tirs, glisse = [], [], []
            tries[mesure][nom] = {}
            for j in la:
                i = lieu[j]
                a, b = ap(y[i], s[i], un[:, i])[0], ap(y[i], s[i], poids[:, i])
                tries[mesure][nom][j] = (a, b)
                ecarts.append(a - ap0[j][0])
                tirs.append(b - ap0[j][1])
                q = reperes(y[i], s[i])
                glisse.append({k: q[k] - quantiles[j][k] for k in q})
                bas, haut = np.percentile(tirs[-1], [2.5, 97.5])
                aps.append({"mesure": mesure, "alteration": nom, "jeu": j, "ap": a,
                            "ecart": ecarts[-1], "bas": bas, "haut": haut})  # fmt: skip
                for c in (0, 1):
                    k = i[y[i] == c]
                    avant, apres = base[k] >= limite[k], s[k] >= limite[k]
                    bascules.append({
                        "mesure": mesure, "alteration": nom, "jeu": j, "y": c, "n": len(k),
                        "signales": apres.mean(), "perdus": (avant & ~apres).mean(),
                        "gagnes": (~avant & apres).mean(), "renverses": (avant != apres).mean(),
                    })  # fmt: skip
                    d = s[k] - base[k]
                    notes.append(
                        {
                            "mesure": mesure,
                            "alteration": nom,
                            "jeu": j,
                            "y": c,
                            "n": len(k),
                            "ecart_median": np.median(d),
                            "q25": np.percentile(d, 25),
                            "q75": np.percentile(d, 75),
                        }
                    )
            effets = {"ap": (dict(zip(la, ecarts, strict=True)), dict(zip(la, tirs, strict=True)))}
            for k, (c, part) in PARTS.items():
                ici = {j: lieu[j][y[lieu[j]] == c] for j in la}
                effets[k] = (
                    {j: g[k] for j, g in zip(la, glisse, strict=True)},
                    {j: quantile_tire(s[i], poids[:, i], part) - tires0[k, j]
                     for j, i in ici.items()})  # fmt: skip
            for k, (e, tires) in effets.items():
                etendues_jeu += [{"mesure": mesure, "alteration": nom, "repere": k} | d
                                 for d in par_jeu(e, tires, bases[k])]  # fmt: skip
            # Les retours se lisent aussi contre leur témoin.
            references = {"origine": base}
            if nom.startswith("retour_") and nom != TEMOIN and TEMOIN in w:
                references[TEMOIN] = w[TEMOIN].to_numpy()
            tous = np.sort(np.concatenate([lieu[j] for j in la]))
            for ref, r0 in references.items():
                for c in (0, 1):
                    k = tous[y[tous] == c]
                    perdus.append({"mesure": mesure, "alteration": nom, "reference": ref, "y": c,
                                   "jeux": len(la),
                                   "ecart_median": np.mean([np.median((s - r0)[i[y[i] == c]])
                                                            for i in (lieu[j] for j in la)])}
                                  | pertes(r0[k] >= limite[k], s[k] >= limite[k], poids[:, k])
                                  )  # fmt: skip
            moyenne = np.mean(tirs, axis=0)
            bas, haut = np.percentile(moyenne, [2.5, 97.5])
            aps.append({"mesure": mesure, "alteration": nom, "jeu": "moyenne", "jeux": len(la),
                        "ecart": np.mean(ecarts), "bas": bas, "haut": haut,
                        "p": p_bilaterale(moyenne)})  # fmt: skip
            etendues.append({"mesure": mesure, "alteration": nom,
                             "ap": np.mean(np.abs(ecarts)),
                             **{k: np.mean([abs(g[k]) for g in glisse])
                                for k in ("positifs", "negatifs")}})  # fmt: skip
    tables = {"notes": notes, "ap": aps, "bascules": bascules, "etendues": etendues,
              "pertes": perdus, "etendues_jeu": etendues_jeu,
              "pertes_ecart": comparer_pertes(vus, noms, poids),
              "ap_ecart": comparer_ap(tries)}  # fmt: skip
    tables = {k: pd.DataFrame(v) for k, v in tables.items()}
    for v in tables.values():
        if "jeu" in v:
            bornes = [c for c in v if c in ("bas", "haut") or c.endswith(("_bas", "_haut"))]
            v.loc[v["jeu"].isin(SANS_INTERVALLE), bornes] = np.nan
    a = tables["ap"]
    testes = (a["mesure"] == "perch") & a["p"].notna()
    a.loc[testes, "p_holm"] = holm(a.loc[testes, "p"].to_numpy())
    return tables


def reperes(y: np.ndarray, s: np.ndarray) -> dict[str, float]:
    return {k: float(np.percentile(s[y == c], 100 * part)) for k, (c, part) in PARTS.items()}


def ecart_max(valeurs: list[float]) -> float:
    return float(np.max(valeurs) - np.min(valeurs))


def comparer(sortie: Path, tirages: int = TIRAGES) -> None:
    parts: dict[str, list[pd.DataFrame]] = {}
    for projet in E.COLONNES:
        d = sortie / projet
        if not (d / "scores.parquet").exists():
            print(f"{projet} : pas encore noté")
            continue
        t = pd.read_parquet(d / "scores.parquet")
        for k, v in comparer_projet(t, pd.read_csv(d / "seuils.csv"), tirages).items():
            v.insert(0, "projet", projet)
            parts.setdefault(k, []).append(v)
    for k, v in parts.items():
        pd.concat(v).to_csv(sortie / f"{k}.csv", index=False)
    if parts:
        figure(pd.concat(parts["ap"]), pd.concat(parts["pertes"]),
               Path(__file__).with_name("figures") / "alterations.png")  # fmt: skip


# --- Figure ---------------------------------------------------------------------------------------

LIBELLES = {
    "niveau_-20dB": "niveau −20 dB", "niveau_-12dB": "niveau −12 dB",
    "niveau_+12dB": "niveau +12 dB", "ecretage_6dB": "écrêtage 6 dB",
    "ecretage_20dB": "écrêtage 20 dB",
    "saturation_6dB": "saturation 6 dB", "saturation_20dB": "saturation 20 dB",
    "retour_32kHz": "témoin : retour de 32 kHz", "retour_8kHz": "retour de 8 kHz",
    "retour_16kHz": "retour de 16 kHz", "retour_24kHz": "retour de 24 kHz",
    "aigus_2kHz": "aigus coupés à 2 kHz", "graves_220Hz": "graves coupés à 220 Hz",
    "graves_1kHz": "graves coupés à 1 kHz", "mp3": "MP3", "vorbis": "Vorbis",
    "bruit_mini2": "bruit d'un Mini 2", "bruit_audiomoth": "bruit d'un AudioMoth",
    "bruit_egal_fond": "bruit égal au fond", "decalage_0.5s": "décalage 0,5 s",
    "decalage_1.25s": "décalage 1,25 s",
}  # fmt: skip
TITRES = {"Gunshot": "Coups de feu", "Rain": "Pluie", "Kwata": "Atèles"}
COULEURS = {"perch": "#2a78d6", "logistique": "#eb6834"}
NOMS_MESURES = {"perch": "sortie de Perch 2.0", "logistique": "logistique apprise ailleurs"}


def figure(aps: pd.DataFrame, pertes: pd.DataFrame, chemin: Path) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    projets = [p for p in TITRES if p in set(aps["projet"])]
    fig, axes = plt.subplots(2, len(projets), figsize=(4 * len(projets) + 1.5, 12),
                             sharey=True, sharex="row", squeeze=False)  # fmt: skip
    places = {n: len(LIBELLES) - i for i, n in enumerate(LIBELLES)}
    for c, projet in enumerate(projets):
        haut, bas = axes[0, c], axes[1, c]
        for k, mesure in enumerate(MESURES):
            a = aps[(aps["projet"] == projet) & (aps["mesure"] == mesure)
                    & (aps["jeu"] == "moyenne")]  # fmt: skip
            y = a["alteration"].map(places) + 0.17 - 0.34 * k
            haut.hlines(y, a["bas"], a["haut"], color=COULEURS[mesure], lw=2)
            haut.plot(a["ecart"], y, "o", ms=5, color=COULEURS[mesure], label=NOMS_MESURES[mesure])
            b = pertes[(pertes["projet"] == projet) & (pertes["mesure"] == mesure)
                       & (pertes["y"] == 1) & (pertes["reference"] == "origine")]  # fmt: skip
            y = b["alteration"].map(places) + 0.17 - 0.34 * k
            bas.hlines(y, 100 * b["bas"], 100 * b["haut"], color=COULEURS[mesure], lw=2)
            bas.plot(100 * b["part"], y, "o", ms=5, color=COULEURS[mesure])
            for nom in b.loc[b["detectes"] == 0, "alteration"] if k == 0 else ():
                bas.text(0.5, places[nom], "aucun son signalé avant", va="center", fontsize=8,
                         color="#52514e")  # fmt: skip
        haut.axvline(0, color="#52514e", lw=1)
        bas.axvline(0, color="#52514e", lw=1)
        for nom in sorted(set(LIBELLES) - set(a["alteration"])):
            for ax, x in ((haut, 0.005), (bas, 0.5)):
                ax.text(x, places[nom], "sans objet", va="center", fontsize=8, color="#52514e")
        haut.set_title(TITRES[projet])
        for ax in (haut, bas):
            ax.set_yticks(list(places.values()), list(LIBELLES.values()))
            ax.grid(axis="x", color="#e1e0d9", lw=0.8)
            ax.set_axisbelow(True)
            ax.tick_params(length=0)
            for cote in ("top", "right", "left"):
                ax.spines[cote].set_visible(False)
        haut.set_xlabel("changement de précision moyenne (AP)")
        bas.set_xlabel("sons perdus, parmi les signalés à l'origine (%)")
    fig.legend(*axes[0, 0].get_legend_handles_labels(), loc="upper center", ncol=2, frameon=False)
    fig.tight_layout(rect=(0, 0, 1, 0.97))
    chemin.parent.mkdir(exist_ok=True)
    fig.savefig(chemin, dpi=130)
    plt.close(fig)


def main(argv: list[str] | None = None) -> int:
    a = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    a.add_argument("etape", choices=("noter", "comparer"))
    a.add_argument("--projet", choices=sorted(E.COLONNES))
    a.add_argument("--sortie", type=Path, default=E.SORTIE)
    a.add_argument("--tirages", type=int, default=TIRAGES)
    args = a.parse_args(argv)
    for flux in (sys.stdout, sys.stderr):
        flux.reconfigure(encoding="utf-8", errors="replace")
    if args.etape == "comparer":
        comparer(args.sortie, args.tirages)
    elif args.projet:
        noter(args.projet, args.sortie)
    else:
        a.error("noter demande --projet")
    return 0


if __name__ == "__main__":
    sys.exit(main())
