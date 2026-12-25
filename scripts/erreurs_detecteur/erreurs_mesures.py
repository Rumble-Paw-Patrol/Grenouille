"""Étape 2 des erreurs du détecteur : ce que contient chaque extrait, mesuré sans la tête.

    uv run --no-sync python scripts/erreurs_detecteur/erreurs_mesures.py --logits
    uv run --no-sync python scripts/erreurs_detecteur/erreurs_mesures.py --son

`--logits` : classes de Perch 2.0 déjà rangées sur F: (eau, insectes, grenouilles, oiseaux),
résumées par extrait. `--son` : lit les 30 secondes de chaque extrait, les deux pistes, et reprend
les descripteurs de `scripts/signal_blanci/signal_descripteurs.py` sans les changer. Lecture seule
des disques. Reprise : un extrait déjà mesuré n'est pas relu.

Sorties (rapports/autonomie-noel/erreurs/) : `logits.parquet`, `son.parquet`.
"""

from __future__ import annotations

import argparse
import time

import erreurs_donnees as E  # en premier : borne les fils, pose les chemins du dépôt

# isort: split
import banc_commun as C
import numpy as np
import pandas as pd
import signal_descripteurs as D
from scipy.ndimage import uniform_filter1d
from scipy.signal import spectrogram

FOND_HZ = (3000.0, 7000.0)
# nom : (classes de Perch 2.0, résumé des fenêtres de l'extrait) ; PROTOCOLE.md
LOGITS = {
    "eau": (("Rain",), "mean"),
    "insectes": (("Insect", "Cricket"), "mean"),
    "grenouilles": (("Frog",), "max"),
    "oiseaux": (("Chirp_and_tweet",), "max"),
}
PERCH_S = 5.0


def resumer_logits(fenetres: pd.DataFrame, e: pd.DataFrame) -> pd.DataFrame:
    """Une ligne par extrait de `e`, une colonne par nom de `LOGITS`, sur les fenêtres de Perch
    entières dans l'extrait."""
    m = fenetres.merge(e[["extrait_id", "recording_id", "start_s", "end_s"]], on="recording_id")
    dedans = (m["offset_s"] >= m["start_s"] - 0.01) & (m["offset_s"] + PERCH_S <= m["end_s"] + 0.01)
    m = m[dedans]
    return pd.DataFrame({
        nom: m[list(classes)].max(axis=1).groupby(m["extrait_id"]).agg(resume)
        for nom, (classes, resume) in LOGITS.items()
    })  # fmt: skip


def lire_logits(e: pd.DataFrame) -> pd.DataFrame:
    import pyarrow.parquet as pq

    from kit.core.config import config_path, load_config

    dossier = config_path(load_config(detecteur="Blanci"), "logits") / C.ENCODEURS[1]
    classes = sorted({c for noms, _ in LOGITS.values() for c in noms})
    lots = sorted(dossier.glob("lot_*.parquet"))
    if not lots:
        raise SystemExit(f"aucun logit dans {dossier}")
    ids, parts = set(e["recording_id"]), []
    for lot in lots:
        t = pq.read_table(lot, columns=["recording_id", "offset_s", *classes]).to_pandas()
        parts.append(t[t["recording_id"].isin(ids)])
    return pd.concat(parts, ignore_index=True)


def dans_les_traces(n: int, traces: np.ndarray) -> np.ndarray:
    """Trames (une toutes les `D.HOP` valeurs) dont le milieu tombe dans un tracé, à 50 ms près.
    `traces` : (début, fin) en secondes depuis le début de l'extrait."""
    t = (np.arange(n) * D.HOP + D.NPERSEG / 2) / D.SR
    out = np.zeros(n, dtype=bool)
    for a, b in traces:
        out |= (t >= a - 0.05) & (t <= b + 0.05)
    return out


def pic_du_chant(courbe: np.ndarray, traces: np.ndarray, trames: int) -> tuple[float, float]:
    """(maximum de la courbe lissée dans les tracés, le même au-dessus de la médiane de
    l'extrait) ; nan sans tracé."""
    ici = dans_les_traces(len(courbe), traces)
    if not ici.any():
        return float("nan"), float("nan")
    lisse = uniform_filter1d(courbe, trames)
    haut = float(lisse[ici].max())
    return haut, haut - float(np.median(lisse))


def niveau(x: np.ndarray) -> float:
    """Niveau médian entre 3 et 7 kHz, en dB (0 dB : puissance 1 par Hz)."""
    f, _, p = spectrogram(x, fs=D.SR, nperseg=D.NPERSEG, noverlap=D.NPERSEG - D.HOP)
    bande = p[(f >= FOND_HZ[0]) & (f <= FOND_HZ[1])].mean(axis=0)
    return float(10 * np.log10(np.median(bande) + 1e-16))


def mesurer(x: np.ndarray, autre: np.ndarray | None, traces: np.ndarray, signal: dict) -> dict:
    """Mesures d'un extrait à 24 kHz. `autre` : l'autre piste du fichier. `traces` : tracés
    d'A. blanci sûr, en secondes depuis le début de l'extrait (vide pour un négatif)."""
    trames = max(1, round(signal["note_max_s"] * D.PAR_SECONDE))
    valeurs, courbes = D.decrire(x, signal)
    contraste_chant, _ = pic_du_chant(courbes["contraste"], traces, trames)
    out = {
        "energie": valeurs["energie"], "contraste": valeurs["contraste"],
        "periodicite": valeurs["periodicite"], "niveau": niveau(x),
        "son_continu": float(np.median(courbes["contraste"])),
        "relief_chant": pic_du_chant(courbes["note"], traces, trames)[1],
        "contraste_chant": contraste_chant, "relief_autre_piste": float("nan"),
    }  # fmt: skip
    if autre is not None and len(traces):
        f, _, p = spectrogram(autre, fs=D.SR, nperseg=D.NPERSEG, noverlap=D.NPERSEG - D.HOP)
        bande = tuple(signal["band_hz"])
        note = 10 * np.log10(p[(f >= bande[0]) & (f <= bande[1])].mean(axis=0) + 1e-12)
        out["relief_autre_piste"] = pic_du_chant(note, traces, trames)[1]
    return out


def mesurer_tout(e: pd.DataFrame, traces: pd.DataFrame, minutes: float) -> None:
    from kit.core.config import config_path
    from kit.core.locate import RecordingFinder, inventory_audio
    from kit.embedding.channels import recording_tracks, track_value
    from kit.inputs.labels import signal_of

    sortie = E.SORTIE / "son.parquet"
    faits = pd.read_parquet(sortie) if sortie.exists() else pd.DataFrame(columns=["extrait_id"])
    reste = e[~e["extrait_id"].isin(faits["extrait_id"])]
    if reste.empty:
        return
    cfg, con = E.ouvrir()
    signal = signal_of(cfg, "blanci")
    ids = set(e["recording_id"])
    chemins = dict(con.execute("SELECT recording_id, path FROM recordings").fetchall())
    pistes = recording_tracks(con, cfg, ids, C.ENCODEURS[0])  # le son que l'encodeur a entendu
    trouver = RecordingFinder(
        config_path(cfg, "raw"), cfg["audio"].get("renamed"), inventory_audio(con)
    )
    surs = traces[traces["label"].isin(C.SURS)]
    t0, lignes = time.time(), []

    def ranger() -> None:
        table = pd.concat([faits, pd.DataFrame(lignes)], ignore_index=True)
        C.ecrire_atomique(sortie, lambda t: table.to_parquet(t))

    print(f"{len(reste)} extraits à lire", flush=True)
    for n, x in enumerate(reste.itertuples(), start=1):
        fichier, piste = trouver(chemins[x.recording_id]), track_value(pistes[x.recording_id])
        tr = surs.loc[surs["extrait_id"] == x.extrait_id, ["debut", "fin"]].to_numpy() - x.start_s
        autre = None
        if len(tr) and piste in (0, 1):  # tous les fichiers des lots ont deux pistes
            autre = D.lire_extrait(fichier, x.start_s, x.end_s, 1 - piste)
        son = D.lire_extrait(fichier, x.start_s, x.end_s, piste)
        lignes.append(
            {"extrait_id": x.extrait_id, "piste": str(piste)} | mesurer(son, autre, tr, signal)
        )
        fini = time.time() - t0 > 60 * minutes
        if n % 20 == 0 or n == len(reste) or fini:
            ranger()
            print(f"  {n}/{len(reste)} ({time.time() - t0:.0f} s)", flush=True)
        if fini:
            print("temps écoulé : relancer la même commande pour continuer")
            return


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--logits", action="store_true")
    ap.add_argument("--son", action="store_true")
    ap.add_argument("--minutes", type=float, default=9.0, help="arrêt propre après ce temps")
    args = ap.parse_args()
    e, traces = E.lire_tables()
    if args.logits:
        t = resumer_logits(lire_logits(e), e).reset_index(names="extrait_id")
        C.ecrire_atomique(E.SORTIE / "logits.parquet", lambda p: t.to_parquet(p))
        print(f"logits : {len(t)} extraits sur {len(e)}")
    if args.son:
        mesurer_tout(e, traces, args.minutes)


if __name__ == "__main__":
    main()
