"""Étape 3, décidée APRÈS les résultats : pourquoi le compteur de notes du kit en rate autant ?

    uv run --no-sync python scripts/signal_blanci/signal_diagnostic.py          (5 minutes)

Pour chaque note tracée une à une (intervalle encore valable d'A. blanci sûr, 0,07 à 0,5 s) des
extraits de développement : sa hauteur au-dessus du fond, et sa durée mesurée de deux façons, sur
l'enveloppe du kit (`band_envelope_db`) : au-dessus du seuil du kit (médiane + 4 écarts absolus
médians), et à 10 dB sous le sommet de la note. Description, pas un test. Rien n'est appris.

Sortie : rapports/autonomie-noel/signal/notes_tracees.csv.
"""

from __future__ import annotations

import signal_descripteurs as D  # en premier : borne les fils, pose les chemins du dépôt

# isort: split
import banc_commun as C
import numpy as np
import pandas as pd

SOUS_LE_SOMMET_DB = 10.0
DUREE_TRACEE_S = (0.07, 0.5)  # au-delà, l'intervalle couvre plusieurs notes


def passage(env: np.ndarray, sommet: int, seuil: float) -> int:
    """Longueur du passage au-dessus de `seuil` autour de `sommet` (0 s'il est dessous)."""
    if env[sommet] <= seuil:
        return 0
    dessous = env <= seuil
    apres = np.flatnonzero(dessous[sommet:])
    avant = np.flatnonzero(dessous[:sommet][::-1])
    fin = sommet + (apres[0] if len(apres) else len(env) - sommet)
    debut = sommet - (avant[0] if len(avant) else sommet)
    return int(fin - debut)


def mesurer_notes(x: np.ndarray, notes: list[tuple[float, float]], signal: dict) -> pd.DataFrame:
    """Une ligne par note tracée (début, fin en secondes dans l'extrait `x`, à 24 kHz)."""
    from kit.heads.signal_processing import band_envelope_db

    env = band_envelope_db(np.asarray(x, dtype=np.float64), D.SR, tuple(signal["band_hz"]))
    mediane = np.median(env)
    mad = np.median(np.abs(env - mediane)) + 1e-6
    lignes = []
    for a, b in notes:
        i, j = max(0, round(a * D.SR)), min(len(env), round(b * D.SR))
        if j <= i:
            continue
        sommet = i + int(np.argmax(env[i:j]))
        lignes.append({
            "hauteur_db": float(env[sommet] - mediane),
            "duree_seuil_kit_s": passage(env, sommet, mediane + signal["onset_k_mad"] * mad) / D.SR,
            "duree_10db_s": passage(env, sommet, env[sommet] - SOUS_LE_SOMMET_DB) / D.SR,
        })  # fmt: skip
    return pd.DataFrame(lignes)


def main() -> None:
    from kit.core.config import config_path, load_config
    from kit.core.locate import RecordingFinder, inventory_audio
    from kit.embedding.channels import recording_tracks, track_value
    from kit.inputs.dataset import current_intervals, load_spans
    from kit.inputs.labels import signal_of

    D.priorite_reduite()
    cfg = load_config(detecteur="Blanci")
    signal = signal_of(cfg, "blanci")
    f, _ = C.charger_dev(C.ENCODEURS[0])
    colonnes = ["recording_id", "start_s", "end_s", "foret", "point", "y_extrait"]
    e = f.groupby("extrait_id")[colonnes].first()
    e = e[e["y_extrait"] == 1]
    con = C.connecter(config_path(cfg, "db"))
    iv = current_intervals(*load_spans(con))
    iv = iv[iv["label"].isin(C.SURS)]
    duree = iv["end_s"] - iv["start_s"]
    iv = iv[(duree >= DUREE_TRACEE_S[0]) & (duree <= DUREE_TRACEE_S[1])]
    chemins = dict(con.execute("SELECT recording_id, path FROM recordings").fetchall())
    pistes = recording_tracks(con, cfg, set(e["recording_id"]))
    trouver = RecordingFinder(
        config_path(cfg, "raw"), cfg["audio"].get("renamed"), inventory_audio(con)
    )
    con.close()
    parts = []
    for r in e.itertuples():
        ici = iv[
            (iv["recording_id"] == r.recording_id)
            & (iv["start_s"] >= r.start_s)
            & (iv["end_s"] <= r.end_s)
        ]
        if not len(ici):
            continue
        piste = track_value(pistes[r.recording_id])
        x = D.lire_extrait(trouver(chemins[r.recording_id]), r.start_s, r.end_s, piste)
        notes = list(zip(ici["start_s"] - r.start_s, ici["end_s"] - r.start_s, strict=True))
        parts.append(
            mesurer_notes(x, notes, signal).assign(extrait_id=r.Index, foret=r.foret, point=r.point)
        )
    t = pd.concat(parts, ignore_index=True)
    bas, haut = signal["note_dur_s"]
    for nom in ("duree_seuil_kit_s", "duree_10db_s"):
        t[nom.replace("duree", "acceptee").removesuffix("_s")] = t[nom].between(bas, haut)
    C.ecrire_atomique(D.SORTIE / "notes_tracees.csv", lambda p: t.to_csv(p, index=False))
    t["tranche"] = pd.cut(t["hauteur_db"], [-np.inf, 10, 20, np.inf],
                          labels=["< 10 dB", "10-20 dB", "> 20 dB"])  # fmt: skip
    print(f"{len(t)} notes tracées, {t['extrait_id'].nunique()} extraits, "
          f"{t['point'].nunique()} points d'écoute")  # fmt: skip
    print(t.groupby("tranche", observed=False).agg(
        notes=("hauteur_db", "size"), extraits=("extrait_id", "nunique"),
        points=("point", "nunique"), duree_kit=("duree_seuil_kit_s", "median"),
        accepte_kit=("acceptee_seuil_kit", "mean"), duree_10db=("duree_10db_s", "median"),
        accepte_10db=("acceptee_10db", "mean")).round(2).to_string())  # fmt: skip
    print(t[["acceptee_seuil_kit", "acceptee_10db"]].mean().round(2).to_dict())


if __name__ == "__main__":
    main()
