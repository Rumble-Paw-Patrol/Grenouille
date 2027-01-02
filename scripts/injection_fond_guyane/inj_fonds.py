"""Étape 1 : choisir les fonds, puis les lire (base, stocks et audio de Blanci en lecture seule).

    uv run --no-sync python scripts/injection_fond_guyane/inj_fonds.py choisir
    uv run --no-sync python scripts/injection_fond_guyane/inj_fonds.py stock
    uv run --no-sync python scripts/injection_fond_guyane/inj_fonds.py audio --minutes 8

`choisir` écarte le lot de test et les points de test de la partition AVANT toute autre lecture,
puis tire les extraits écoutés, les paires nuit et midi et le fond de référence. `stock` lit les
scores et les embeddings déjà calculés ; `audio` lit le son des mélanges, puis celui du fond de
référence (double fenêtre et niveaux), et reprend où il s'était arrêté.

Sorties (rapports/swarm-janvier/injection/) : `melanges.parquet`, `reference.parquet`,
`grand_fond.parquet`, `reference_stock.npz`, `fonds_audio.npz`, `audio/<enregistrement>.npz`.
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

import inj_commun as I
import numpy as np
import pandas as pd

sys.path.insert(0, str(I.ROOT / "scripts" / "jeux_v2"))

JEU = "2023"  # seul jeu dont le disque audio est branché
PAR_TRANCHE, PAIRES_PAR_POINT, REFERENCE_PAR_POINT = 24, 8, 300
NUIT, MIDI = 19, 12


def permis() -> tuple[dict, pd.DataFrame, pd.DataFrame]:
    """(réglages, enregistrements admis, leurs extraits écoutés, dernière version). Ni test_v1, ni
    jeu gelé, ni point de test."""
    import commun_jeux as C

    from kit.inputs.frozen import frozen_recordings

    cfg, con = C.ouvrir()
    rec = C.enregistrements(con, cfg)
    interdits = set(C.lire_file("test_v1")["recording_id"]) | frozen_recordings(cfg)
    rec = rec[rec["niveau"].isin([C.TRAIN, "hors plan"]) & ~rec["recording_id"].isin(interdits)]
    lus = C.ecoutes(con)
    lus = lus[lus["recording_id"].isin(rec["recording_id"])]
    pistes = pd.read_sql_query(
        "SELECT recording_id, channel FROM stock_channels WHERE encoder_id = ?",
        con,
        params=[I.ENCODEUR],
    )
    con.close()
    return cfg, rec.merge(pistes, on="recording_id", validate="one_to_one"), lus


def fenetre_au_hasard(debut: float, fin: float, rng: np.random.Generator) -> float:
    """Début d'une fenêtre de 5 s de la grille, tout entière dans l'extrait ; jamais la première de
    l'enregistrement, pour garder une seconde de contexte."""
    k = np.arange(1, 25) * I.FENETRE_S
    return float(rng.choice(k[(k >= debut) & (k + I.FENETRE_S <= fin)]))


def choisir() -> None:
    rng = np.random.default_rng(I.GRAINE)
    _, tous, lus = permis()
    rec = tous[tous["dataset"] == JEU]
    rec = rec.assign(bloc=rec["point"] + "|" + rec["mois"])
    cols = ["recording_id", "path", "channel", "point", "mois", "bloc", "heure", "tranche"]
    e = lus[["recording_id", "start_s", "end_s", "pos"]].merge(rec[cols], on="recording_id")
    e = e.sample(frac=1, random_state=I.GRAINE).drop_duplicates("recording_id")
    ecoutes = e.groupby("tranche").head(PAR_TRANCHE).sort_values("recording_id")
    ecoutes = ecoutes.assign(
        role="ecoute",
        paire=-1,
        offset_s=[
            fenetre_au_hasard(a, b, rng)
            for a, b in zip(ecoutes["start_s"], ecoutes["end_s"], strict=True)
        ],
    )
    libres = rec[~rec["recording_id"].isin(lus["recording_id"])]
    lots, numero = [ecoutes], 0
    for _, g in libres.groupby("point"):
        for mois in rng.permutation(sorted(g["mois"].unique()))[:PAIRES_PAR_POINT]:
            for role, heure in (("nuit", NUIT), ("midi", MIDI)):
                ici = g[(g["mois"] == mois) & (g["heure"] == heure)]
                un = ici.iloc[[rng.integers(len(ici))]][cols]
                lots.append(
                    un.assign(
                        role=role, paire=numero, pos=False, offset_s=fenetre_au_hasard(0, 120, rng)
                    )
                )
            numero += 1
    m = pd.concat(lots, ignore_index=True)
    I.ecrire(I.SORTIE / "melanges.parquet", m)

    libres = libres[~libres["recording_id"].isin(m["recording_id"])]
    libres = libres.assign(hasard=rng.random(len(libres)))
    libres["rang"] = libres.groupby("bloc")["hasard"].rank()  # parts égales entre mois
    ref = libres.sort_values(["rang", "hasard"]).groupby("point").head(REFERENCE_PAR_POINT)
    ref = ref.sort_values(["rang", "recording_id"])
    I.ecrire(I.SORTIE / "reference.parquet", ref[[*cols, "rang"]])
    grand = tous[~tous["recording_id"].isin(m["recording_id"])]
    I.ecrire(
        I.SORTIE / "grand_fond.parquet",
        grand[["recording_id", "dataset", "point", "mois", "heure", "tranche"]],
    )
    print(
        m.groupby(["role", "tranche"]).agg(
            n=("pos", "size"),
            points=("point", "nunique"),
            mois=("mois", "nunique"),
            blanci=("pos", "sum"),
        )
    )
    print(
        f"référence : {len(ref)} enregistrements, {ref['bloc'].nunique()} blocs ; "
        f"tous scores : {len(grand)}, {grand['point'].nunique()} points"
    )


def stock() -> None:
    """Scores de Perch sur tout le fond admis, embeddings du fond de référence et des mélanges."""
    import commun_jeux as C
    import pyarrow.parquet as pq

    from kit.core.config import config_path

    cfg, con = C.ouvrir()
    con.close()
    grand = pd.read_parquet(I.SORTIE / "grand_fond.parquet")
    m = pd.read_parquet(I.SORTIE / "melanges.parquet")
    voulus = set(grand["recording_id"]) | set(m["recording_id"])
    cols = ["recording_id", "window_id", "offset_s", I.TIR, *I.ATELES]
    lots = sorted((Path(config_path(cfg, "logits")) / I.ENCODEUR).glob("lot_*.parquet"))
    parts = []
    for f in lots:
        t = pd.read_parquet(f, columns=cols)
        parts.append(t[t["recording_id"].isin(voulus)])
    lg = pd.concat(parts, ignore_index=True)
    lg["kwata"] = lg[I.ATELES].max(axis=1).astype(np.float32)
    lg = lg.rename(columns={I.TIR: "tir"}).drop(columns=I.ATELES)
    I.ecrire(I.SORTIE / "logits_fond.parquet", lg)
    print(f"{len(lg)} fenêtres, {lg['recording_id'].nunique()} enregistrements", flush=True)

    ref = pd.read_parquet(I.SORTIE / "reference.parquet")
    garder = lg[
        lg["recording_id"].isin(ref["recording_id"]) | lg["recording_id"].isin(m["recording_id"])
    ]
    rang = pd.Series(np.arange(len(garder)), index=garder["window_id"])
    X, vus = np.zeros((len(garder), 1536), np.float16), np.zeros(len(garder), bool)
    racine = Path(config_path(cfg, "embeddings")) / I.ENCODEUR / JEU
    for f in sorted(racine.glob("*/*.parquet")):
        pf = pq.ParquetFile(f)
        for g in range(pf.num_row_groups):
            ids = pf.read_row_group(g, columns=["window_id"]).column(0).to_pandas()
            i = rang.reindex(ids).to_numpy()
            ici = np.flatnonzero(~np.isnan(i))
            if len(ici):
                emb = pf.read_row_group(g, columns=["emb"]).column(0).combine_chunks()
                v = emb.flatten().to_numpy(zero_copy_only=False).reshape(-1, 1536)
                X[i[ici].astype(int)], vus[i[ici].astype(int)] = v[ici], True
    if not vus.all():
        raise SystemExit(f"{(~vus).sum()} fenêtres sans embedding dans le stock")
    I.ecrire(
        I.SORTIE / "reference_stock.npz",
        {
            "X": X,
            "recording_id": garder["recording_id"].to_numpy(str),
            "offset_s": garder["offset_s"].to_numpy(),
            "tir": garder["tir"].to_numpy(),
            "kwata": garder["kwata"].to_numpy(),
        },
    )
    print(f"embeddings : {X.shape}")


def decrire_reference(x: np.ndarray, sr: int) -> dict[str, np.ndarray]:
    """Par fenêtre de 5 s d'un enregistrement : double fenêtre la plus haute et niveau médian (dB)
    dans la bande des tirs, celle des cris et celle des insectes (2 à 7 kHz)."""
    from kit.core.audio import resample

    n = int(len(x) / sr // I.FENETRE_S)
    huit, seize = resample(x, sr, I.D.SR), resample(x, sr, 16_000)
    d = I.double_fenetre(huit)[: n * 1000]
    d = np.append(d, np.full(n * 1000 - len(d), -np.inf))
    out = {"double_fenetre": d.reshape(n, -1).max(axis=1)}
    for nom, y, f, bande, bloc in (
        ("fond_tir", huit, I.D.SR, I.D.BANDE, 0.005),
        ("fond_cri", seize, 16_000, I.BANDE_CRI, 0.05),
        ("fond_insectes", seize, 16_000, (2000.0, 7000.0), 0.05),
    ):
        e = I.energie_par_bloc(y, f, bande, bloc)
        par = round(I.FENETRE_S / bloc)
        e = np.append(e, np.full(max(0, n * par - len(e)), np.nan))[: n * par]
        out[nom] = I.D.db(np.nanmedian(e.reshape(n, par), axis=1))
    return out


def audio(minutes: float) -> None:
    import commun_jeux as C

    from kit.core.audio import load_audio, resample
    from kit.core.config import config_path
    from kit.core.locate import stored_file

    fin = time.time() + 60 * minutes
    cfg, con = C.ouvrir()
    con.close()
    racine, renomme = Path(config_path(cfg, "raw")), cfg["audio"]["renamed"]

    def lire(r):
        piste = r.channel if r.channel == "mean" else int(r.channel)
        return load_audio(stored_file(racine, r.path, renomme), piste)

    sortie = I.SORTIE / "fonds_audio.npz"
    if not sortie.exists():
        m, sons = pd.read_parquet(I.SORTIE / "melanges.parquet"), []
        for r in m.itertuples():
            x, sr = lire(r)
            a = round((r.offset_s - I.CONTEXTE_S) * sr)
            y = resample(x[a : a + round((I.CONTEXTE_S + I.FENETRE_S) * sr)], sr, I.SR)
            sons.append(y)
        I.ecrire(sortie, {"x": np.stack(sons), "recording_id": m["recording_id"].to_numpy(str)})
        print(f"{len(m)} fonds de mélange lus", flush=True)
    ref = pd.read_parquet(I.SORTIE / "reference.parquet")
    faits = 0
    for r in ref.itertuples():
        f = I.SORTIE / "audio" / f"{r.recording_id}.npz"
        if f.exists():
            faits += 1
            continue
        if time.time() > fin:
            break
        I.ecrire(f, decrire_reference(*lire(r)))
        faits += 1
    print(f"fond de référence : {faits} enregistrements sur {len(ref)}")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("etape", choices=("choisir", "stock", "audio"))
    p.add_argument("--minutes", type=float, default=8.0)
    a = p.parse_args()
    {"choisir": choisir, "stock": stock}.get(a.etape, lambda: audio(a.minutes))()
