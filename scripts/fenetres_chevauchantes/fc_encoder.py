"""Étape 1 : lire les fonds, mélanger, encoder avec Perch 2.0 à toutes les positions (PROTOCOLE.md).

    uv run --no-sync python scripts/fenetres_chevauchantes/fc_encoder.py preparer
    uv run --no-sync python scripts/fenetres_chevauchantes/fc_encoder.py tirs --minutes 8
    uv run --no-sync python scripts/fenetres_chevauchantes/fc_encoder.py kwata --minutes 8
    uv run --no-sync python scripts/fenetres_chevauchantes/fc_encoder.py fond --minutes 8
    uv run --no-sync python scripts/fenetres_chevauchantes/fc_encoder.py fond_1s --minutes 8

Reprise : un fichier par fond (mélanges) ou par enregistrement (fond de référence) ; ce qui est
fait n'est pas refait, et une fenêtre de plus s'ajoute au fichier de son enregistrement. Audio, base
et stocks sont lus seulement. Environ 1 Go de mémoire.
`fond` encode les fenêtres voisines, à 2,5 s, des fenêtres les mieux notées du fond de référence ;
`fond_1s`, celles de 1, 2, 3 et 4 s avant, pour le pas de 1 s.
"""

from __future__ import annotations

import argparse
import time
from pathlib import Path

import fc_commun as F
import inj_commun as I
import numpy as np
import pandas as pd

FONDS_PAR_POINT = 10
MEILLEURES = {"tirs": 1000, "kwata": 500}  # fenêtres du fond dont on encode les voisines
MEILLEURES_1S = {"tirs": 700, "kwata": 250}
ECARTS = {"fond": (-2.5, 0.0, 2.5), "fond_1s": (-1.0, -2.0, -3.0, -4.0)}


def perch():
    """lot (n, 160 000) à 32 kHz -> (n, 7) : sortie « coup de feu » et six sorties d'atèles."""
    from kit.core.config import load_config, weights_dir
    from kit.embedding.encoders.openvino_session import OpenVinoSession
    from scripts.encodage.logits_perch_v2 import Tete

    poids = weights_dir(load_config(detecteur="Blanci")) / "bacpipe" / ".cache" / "pruned"
    graphe = next(poids.glob("perch_v2_no_dft-embedding+spatial_embedding-[0-9]*.onnx"))
    with np.load(I.SORTIE / "tete_perch.npz") as z:
        tete = Tete([I.TIR, *I.ATELES], np.ascontiguousarray(z["protos"]), z["poids"], z["biais"])
    try:  # processeur graphique Intel : lot fixe de 4, 32 bits
        s = OpenVinoSession(graphe, batch=4, requests=2, cache_dir=F.SORTIE / "openvino")
    except (ImportError, RuntimeError) as erreur:
        print(f"processeur graphique non utilisé ({erreur})", flush=True)
        calcul = I.session_perch(2)
        return lambda x: calcul(x)[1]
    rang = s.output_names.index("spatial_embedding")
    print(s.device, flush=True)
    return lambda x: tete(s.run(None, {"inputs": x})[rang])


def lecteur():
    """Fonction (chemin en base, piste) -> son entier à 32 kHz."""
    from kit.core.audio import load_audio, resample
    from kit.core.config import config_path, load_config
    from kit.core.locate import stored_file

    cfg = load_config(detecteur="Blanci")
    racine, renomme = Path(config_path(cfg, "raw")), cfg["audio"]["renamed"]

    def lire(chemin: str, piste) -> np.ndarray:
        x, sr = load_audio(
            stored_file(racine, chemin, renomme), piste if piste == "mean" else int(piste)
        )
        return resample(x, sr, I.SR)

    return lire


def preparer() -> None:
    """Fonds (un par bloc, dix par point), leur son, et le plan des couples."""
    rng = np.random.default_rng(F.GRAINE)
    m = pd.read_parquet(I.SORTIE / "melanges.parquet")
    m = m[m["role"] == "ecoute"]
    m = m.iloc[rng.permutation(len(m))].drop_duplicates("bloc")
    m = m.groupby("point").head(FONDS_PAR_POINT)
    m = m.assign(tour=m.groupby("point").cumcount()).sort_values(["tour", "point"])
    m = m.reset_index(drop=True)  # un arrêt en route laisse les points à parts égales
    lire, sons = lecteur(), []
    for r in m.itertuples():
        x = lire(r.path, r.channel)
        n = round(F.SEGMENT_S * I.SR)
        a = int(np.clip(round((r.offset_s - 4.0) * I.SR), 0, len(x) - n))
        sons.append(x[a : a + n])
    I.ecrire(F.SORTIE / "fonds.npz", {"x": np.stack(sons).astype(np.float32)})
    I.ecrire(F.SORTIE / "fonds.parquet", m[["recording_id", "point", "mois", "bloc", "pos"]])
    for quoi, jeux in F.JEUX.items():
        c, lots = pd.read_parquet(I.SORTIE / f"cibles_{quoi}.parquet"), []
        for jeu in jeux:
            ici = np.flatnonzero(c["jeu"] == jeu)
            choix = ici[I.attribuer(c["unite"].iloc[ici], len(m), rng)]
            lots.append(
                pd.DataFrame(
                    {
                        "fond": np.arange(len(m)),
                        "jeu": jeu,
                        "cible": choix,
                        "unite": c["unite"].to_numpy()[choix],
                        "energie": c["energie"].to_numpy()[choix],
                        "decalage": rng.uniform(0, F.PAS_S, len(m)),
                    }
                )
            )
        I.ecrire(F.SORTIE / f"plan_{quoi}.parquet", pd.concat(lots, ignore_index=True))
    print(m.groupby("point").agg(fonds=("bloc", "nunique"), blanci=("pos", "sum")))


def melanges(quoi: str, fin: float) -> None:
    genre, avant = ("tir", 0.06) if quoi == "tirs" else ("cri", 0.0)
    plan = pd.read_parquet(F.SORTIE / f"plan_{quoi}.parquet")
    with np.load(F.SORTIE / "fonds.npz") as z:
        fonds = z["x"]
    with np.load(I.SORTIE / f"cibles_{quoi}.npz") as z:
        sons = z["x"]
    calcul, t0, n, large = None, time.time(), 0, round(I.FENETRE_S * I.SR)
    for k, g in plan.groupby("fond"):
        fichier = F.SORTIE / quoi / f"{k:02d}.npz"
        if fichier.exists():
            continue
        if time.time() > fin:
            break
        if calcul is None:
            calcul = perch()
            t0 = time.time()
        e_fond, lot, bornes = I.energie_fond(fonds[k], I.SR, genre), [], []
        for r in g.itertuples():
            debuts = [round((F.PLACE_S - p) * I.SR) for p in F.positions(quoi, r.decalage)]
            for v in F.NIVEAUX[quoi]:
                y, borne = I.melanger(
                    fonds[k],
                    sons[r.cible],
                    I.gain_pour(v, r.energie, e_fond),
                    round((F.PLACE_S - avant) * I.SR),
                )
                lot += [y[d : d + large] for d in debuts]
                bornes.append(borne)
        z = calcul(np.stack(lot))
        s = z[:, 0] if quoi == "tirs" else z[:, 1:].max(axis=1)
        forme = (len(g), len(F.NIVEAUX[quoi]), -1)
        I.ecrire(fichier, {"s": s.reshape(forme), "borne": np.reshape(bornes, forme[:2])})
        n += len(lot)
        print(f"{quoi}, fond {k} : {n} fenêtres, {time.time() - t0:.0f} s", flush=True)


def stock_du_fond() -> pd.DataFrame:
    """Les 30 h du fond de référence au pas de 5 s, scores du stock, par enregistrement et début."""
    ref = pd.read_parquet(I.SORTIE / "reference.parquet")
    with np.load(I.SORTIE / "reference_stock.npz") as z:
        t = pd.DataFrame({k: z[k] for k in ("recording_id", "offset_s", "tir", "kwata")})
    t = t.merge(ref[["recording_id", "path", "channel", "bloc"]], on="recording_id")
    return t.sort_values(["recording_id", "offset_s"], ignore_index=True)


def voisines(t: pd.DataFrame, etape: str) -> pd.DataFrame:
    """Fenêtres à encoder : (enregistrement, début) autour des fenêtres les mieux notées. Étape
    `fond` : les 24 meilleures sont aussi réencodées, pour contrôler le stock."""
    nombre, lots = MEILLEURES if etape == "fond" else MEILLEURES_1S, []
    for quoi, n in nombre.items():
        haut = t.nlargest(n, F.COLONNE[quoi])
        for e in ECARTS[etape]:
            g = haut.head(24) if e == 0 else haut
            lots.append(g.assign(offset_s=g["offset_s"] + e))
    v = pd.concat(lots)[["recording_id", "path", "channel", "offset_s"]].drop_duplicates()
    return v[(v["offset_s"] >= 0) & (v["offset_s"] <= 115)]


def fond(etape: str, fin: float) -> None:
    v = voisines(stock_du_fond(), etape)
    lire, calcul, t0, n = lecteur(), None, time.time(), 0
    groupes, faits = v.groupby("recording_id"), 0
    print(f"{len(v)} fenêtres, {len(groupes)} enregistrements", flush=True)
    for rid, g in groupes:
        fichier, deja = F.SORTIE / etape / f"{rid}.npz", {}
        if fichier.exists():
            with np.load(fichier) as z:
                deja = dict(z)
        r = np.setdiff1d(g["offset_s"], deja.get("offset_s", []))
        if len(r):
            if time.time() > fin:
                break
            calcul = calcul or perch()
            x, large = lire(g["path"].iloc[0], g["channel"].iloc[0]), round(I.FENETRE_S * I.SR)
            lot = [x[round(a * I.SR) :][:large] for a in r]
            lot = [np.pad(y, (0, large - len(y))) for y in lot]
            z = calcul(np.stack(lot).astype(np.float32))
            neuf = {"offset_s": r, "tir": z[:, 0], "kwata": z[:, 1:].max(axis=1)}
            if deja:
                neuf = {k: np.concatenate([deja[k], v]) for k, v in neuf.items()}
            I.ecrire(fichier, neuf)
            n += len(lot)
            if n // 200 > (n - len(lot)) // 200:
                print(f"{etape} : {n} fenêtres, {time.time() - t0:.0f} s", flush=True)
        faits += 1
    print(f"{etape} : {faits} enregistrements sur {len(groupes)}")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("etape", choices=("preparer", "tirs", "kwata", "fond", "fond_1s"))
    p.add_argument("--minutes", type=float, default=8.0)
    a = p.parse_args()
    fin = time.time() + 60 * a.minutes
    if a.etape == "preparer":
        preparer()
    elif a.etape in F.JEUX:
        melanges(a.etape, fin)
    else:
        fond(a.etape, fin)
