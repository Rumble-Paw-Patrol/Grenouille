"""Coût de calcul d'une porte, décidé APRÈS les résultats : le contraste seul, ou les sept mesures.

    uv run --no-sync python scripts/signal_blanci/signal_cout.py          (30 secondes)

Bruit synthétique de 30 s à 24 kHz, un fil ; aucun disque ni base n'est lu. Médiane de 15 passages,
en secondes de calcul par heure de son. La lecture du fichier et le rééchantillonnage ne sont pas
comptés. Sortie : rapports/autonomie-noel/signal/cout.json.
"""

from __future__ import annotations

import time

import signal_descripteurs as D  # en premier : borne les fils, pose les chemins du dépôt

# isort: split
import banc_commun as C
import numpy as np
from scipy.signal import spectrogram

DUREE_S, PASSAGES = 30, 15


def contraste_seul(x: np.ndarray, signal: dict) -> float:
    """Le descripteur `contraste` de `signal_descripteurs.decrire`, sans calculer les six autres."""
    from kit.heads.baselines import contrast_bands

    freqs, _, p = spectrogram(
        np.asarray(x, dtype=np.float64), fs=D.SR, nperseg=D.NPERSEG, noverlap=D.NPERSEG - D.HOP
    )
    p = p + 1e-12
    note = p[D._lignes(freqs, signal["band_hz"])].mean(axis=0)
    voisines = np.mean(
        [p[D._lignes(freqs, b)].mean(axis=0) for b in contrast_bands(signal)[1]], axis=0
    )
    trames = max(1, round(signal["note_max_s"] * D.PAR_SECONDE))
    return D.pic(10 * np.log10(note / voisines), trames)


def main() -> None:
    from kit.core.config import load_config
    from kit.inputs.labels import signal_of

    signal = signal_of(load_config(detecteur="Blanci"), "blanci")
    x = np.random.default_rng(C.SEED).normal(0, 0.01, DUREE_S * D.SR)
    calculs = {"contraste_seul": contraste_seul, "sept_descripteurs": D.decrire}
    durees = {nom: [] for nom in calculs}
    for _ in range(PASSAGES + 1):  # le premier passage chauffe les caches, il est jeté
        for nom, f in calculs.items():  # en alternance : la charge de la machine pèse pareil
            t0 = time.perf_counter()
            f(x, signal)
            durees[nom].append(time.perf_counter() - t0)
    bilan = {n: float(np.median(d[1:]) * 3600 / DUREE_S) for n, d in durees.items()}
    C.ecrire_json(D.SORTIE / "cout.json", {"s_par_heure_de_son": bilan, "passages": PASSAGES})
    print({n: round(v, 1) for n, v in bilan.items()})


if __name__ == "__main__":
    main()
