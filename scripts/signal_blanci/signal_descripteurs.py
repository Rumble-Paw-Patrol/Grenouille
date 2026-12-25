"""Étape 1 de l'étude « traitement du signal » : sept descripteurs par extrait écouté.

    uv run --no-sync python scripts/signal_blanci/signal_descripteurs.py       (3 minutes environ)

Protocole : PROTOCOLE.md, écrit avant tout résultat. Lit l'audio des 403 extraits de
développement du banc (lot1, lot2) et rien d'autre, sur la piste de `detecteur.yaml`, en lecture
seule. Un seul processus, un seul fil. Reprise : les extraits déjà rangés ne sont pas relus.

Sorties (rapports/autonomie-noel/signal/, non versionné) : `descripteurs.parquet`, une ligne par
extrait ; `fenetres.parquet`, une ligne par fenêtre de 3 s de BirdNET (portes du kit, pic PCEN).

Ce fichier porte aussi les briques qui manquent au kit : PCEN, seuil à hystérésis, périodicité.
"""

from __future__ import annotations

import os
import sys
import time
from pathlib import Path

for _fil in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_fil, "1")

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "banc_blanci"))

import banc_commun as C  # noqa: E402  (pose KIT_DETECTEUR et le chemin du dépôt)
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from scipy.ndimage import label, uniform_filter1d  # noqa: E402
from scipy.signal import lfilter, spectrogram  # noqa: E402

SORTIE = ROOT / "rapports" / "autonomie-noel" / "signal"
SR, NPERSEG, HOP = 24_000, 512, 256  # comme kit/heads/baselines.py : 21 ms, pas de 10,7 ms
PAR_SECONDE = SR / HOP
BANDE_LARGE = (3000.0, 7000.0)
DESCRIPTEURS = ("energie", "contraste", "pcen", "notes", "notes_hysteresis", "rythme",
                "periodicite")  # fmt: skip
HYSTERESIS = {"haut": 6.0, "bas": 2.0, "duree_s": (0.05, 0.20)}
ECHELLE = 2.0**31  # PCEN : son en [-1, 1] ramené à des entiers de 32 bits (doc. de librosa)


# --- Briques absentes du kit ----------------------------------------------------------------------


def pcen(
    magnitude: np.ndarray, par_seconde: float, constante_s: float = 0.4, gain: float = 0.98,
    biais: float = 2.0, puissance: float = 0.5, eps: float = 1e-6,
) -> np.ndarray:  # fmt: skip
    """Per-Channel Energy Normalization (Wang et al. 2017) d'un spectrogramme (fréquences, temps).

    Chaque fréquence est divisée par sa propre moyenne récente, puis comprimée : un bruit continu
    est effacé, un son bref ressort. Même calcul que `librosa.pcen`, sauf le départ : la moyenne
    part de la médiane de la fréquence (librosa part de 1, ce qui crée un faux pic au début)."""
    e = np.asarray(magnitude, dtype=np.float64)
    t = constante_s * par_seconde
    b = (np.sqrt(1 + 4 * t**2) - 1) / (2 * t**2)
    depart = (1 - b) * np.median(e, axis=-1, keepdims=True)
    moyenne, _ = lfilter([b], [1, b - 1], e, axis=-1, zi=depart)
    return (e / (eps + moyenne) ** gain + biais) ** puissance - biais**puissance


def evenements_hysteresis(serie: np.ndarray, haut: float, bas: float) -> np.ndarray:
    """(n, 2) : début et fin (exclue) des passages au-dessus de `bas` qui dépassent `haut` au
    moins une fois. Deux seuils évitent de couper une note en deux à chaque petit creux."""
    serie = np.asarray(serie, dtype=float)
    numero, n = label(serie >= bas)
    if not n:
        return np.zeros((0, 2), dtype=int)
    forts = np.unique(numero[(serie >= haut) & (numero > 0)])
    bords = [np.flatnonzero(numero == k)[[0, -1]] + (0, 1) for k in forts]
    return np.array(bords, dtype=int).reshape(-1, 2)


def notes_hysteresis(
    serie: np.ndarray, par_seconde: float, haut: float, bas: float, duree_s: tuple[float, float]
) -> int:
    """Nombre d'événements de la durée d'une note ; seuils : médiane + k × MAD de la série."""
    mediane = np.median(serie)
    mad = np.median(np.abs(serie - mediane)) + 1e-9
    ev = evenements_hysteresis(serie, mediane + haut * mad, mediane + bas * mad)
    duree = (ev[:, 1] - ev[:, 0]) / par_seconde
    return int(((duree >= duree_s[0]) & (duree <= duree_s[1])).sum())


def periodicite(
    serie: np.ndarray, par_seconde: float, plage_s: tuple[float, float],
    fond_s: tuple[float, float] = (0.3, 3.0),
) -> float:  # fmt: skip
    """Autocorrélation de la série : maximum aux décalages de `plage_s`, moins la médiane sur
    `fond_s`. Proche de 0 sans rythme, positif quand un son revient à cet intervalle."""
    x = np.asarray(serie, dtype=float) - np.mean(serie)
    n = len(x)
    energie = float(x @ x)
    if energie <= 1e-12 * n or n <= fond_s[1] * par_seconde + 1:
        return 0.0
    spectre = np.fft.rfft(x, 2 * n)
    auto = np.fft.irfft(np.abs(spectre) ** 2)[:n] / energie
    decalage = np.arange(n) / par_seconde
    dedans = (decalage >= plage_s[0]) & (decalage <= plage_s[1])
    fond = (decalage >= fond_s[0]) & (decalage <= fond_s[1])
    return float(auto[dedans].max() - np.median(auto[fond]))


# --- Descripteurs ---------------------------------------------------------------------------------


def _lignes(freqs: np.ndarray, bande) -> np.ndarray:
    return (freqs >= bande[0]) & (freqs <= bande[1])


def pic(serie: np.ndarray, trames: int) -> float:
    """Plus haut point de la série lissée sur une note, au-dessus de sa médiane."""
    lisse = uniform_filter1d(serie, trames)
    return float(lisse.max() - np.median(lisse))


def decrire(x: np.ndarray, signal: dict) -> tuple[dict[str, float], dict[str, np.ndarray]]:
    """(les sept descripteurs d'un extrait à 24 kHz ; ses courbes, une valeur par trame : note et
    contraste en dB, PCEN ; et `debuts`, les débuts de notes en secondes)."""
    from kit.heads.baselines import contrast_bands
    from kit.heads.signal_processing import detect_onsets

    x = np.asarray(x, dtype=np.float64)
    freqs, _, puissance = spectrogram(x, fs=SR, nperseg=NPERSEG, noverlap=NPERSEG - HOP)
    puissance = puissance + 1e-12
    bande = tuple(signal["band_hz"])
    trames = max(1, round(signal["note_max_s"] * PAR_SECONDE))
    note = puissance[_lignes(freqs, bande)].mean(axis=0)
    voisines = np.mean(
        [puissance[_lignes(freqs, b)].mean(axis=0) for b in contrast_bands(signal)[1]], axis=0
    )
    large = puissance[_lignes(freqs, BANDE_LARGE)].mean(axis=0)
    magnitude = np.sqrt(puissance[_lignes(freqs, bande)]) * ECHELLE
    courbe = pcen(magnitude, PAR_SECONDE).mean(axis=0)
    contraste = 10 * np.log10(note / voisines)
    debuts = detect_onsets(
        x, SR, band=bande, note_dur_s=tuple(signal["note_dur_s"]), k_mad=signal["onset_k_mad"]
    )
    ecarts = np.diff(debuts)
    bas, haut = signal["ioi_range_s"]
    valeurs = {
        "energie": pic(10 * np.log10(large), trames),
        "contraste": pic(contraste, trames),
        "pcen": pic(courbe, trames),
        "notes": float(len(debuts)),
        "notes_hysteresis": float(notes_hysteresis(courbe, PAR_SECONDE, **HYSTERESIS)),
        "rythme": float(((ecarts >= bas) & (ecarts <= haut)).sum() + len(debuts) / 100),
        "periodicite": periodicite(courbe, PAR_SECONDE, (bas, haut)),
    }
    courbes = {"note": 10 * np.log10(note), "contraste": contraste, "pcen": courbe}
    return valeurs, courbes | {"debuts": debuts}


def decrire_fenetres(
    courbes: dict[str, np.ndarray], decalages: np.ndarray, duree: float, signal: dict
) -> pd.DataFrame:
    """Portes du kit et pic PCEN de chaque fenêtre, `decalages` en secondes depuis le début de
    l'extrait. Énergie et contraste : le calcul de `baselines.window_features`, sur les trames de
    la fenêtre prises dans le spectrogramme de l'extrait. Notes et rythme : comptés sur les débuts
    de notes de l'extrait, comme la porte du kit les compte sur ceux de l'enregistrement
    (`signal_processing.onset_counts`)."""
    trames = max(1, round(signal["note_max_s"] * PAR_SECONDE))
    lisse = uniform_filter1d(courbes["pcen"], trames)
    lisse = lisse - np.median(lisse)
    bas, haut = signal["ioi_range_s"]
    lignes = []
    for d in decalages:
        i = max(0, round(d * PAR_SECONDE))
        ici = slice(i, i + round(duree * PAR_SECONDE) - 1)
        dedans = courbes["debuts"][(courbes["debuts"] >= d) & (courbes["debuts"] < d + duree)]
        ecarts = np.diff(dedans)
        lignes.append({
            "band_energy": pic(courbes["note"][ici], trames),
            "band_contrast": pic(courbes["contraste"][ici], trames),
            "notes": float(len(dedans)),
            "rhythm": float(((ecarts >= bas) & (ecarts <= haut)).sum()),
            "pcen": float(lisse[ici].max()),
        })  # fmt: skip
    return pd.DataFrame(lignes)


# --- Lecture et reprise ---------------------------------------------------------------------------


def lire_extrait(chemin: Path, debut: float, fin: float, piste) -> np.ndarray:
    """Secondes `debut` à `fin` d'une piste, à 24 kHz ; seules ces secondes sont lues."""
    import soundfile as sf

    from kit.core.audio import load_slice, resample

    sr = sf.info(str(chemin)).samplerate
    wav = load_slice(chemin, round(debut * sr), round(fin * sr), piste)
    if len(wav) < 0.9 * (fin - debut) * sr:
        raise ValueError(f"extrait tronqué : {chemin}")
    return resample(wav, sr, SR)


def priorite_reduite() -> None:
    """Priorité sous la normale : la machine est partagée. Pas « inactive » comme le banc : à 100 %
    de charge, le 25/12/2026, un processus « inactif » n'avançait plus."""
    import psutil

    psutil.Process().nice(psutil.BELOW_NORMAL_PRIORITY_CLASS if sys.platform == "win32" else 10)


def main() -> None:
    from kit.core.config import config_path, load_config
    from kit.core.locate import RecordingFinder, inventory_audio
    from kit.embedding.channels import recording_tracks, track_value
    from kit.inputs.labels import signal_of

    priorite_reduite()
    cfg = load_config(detecteur="Blanci")
    signal = signal_of(cfg, "blanci")
    f, _ = C.charger_dev(C.ENCODEURS[0])
    e = f.groupby("extrait_id")[["recording_id", "start_s", "end_s"]].first()
    con = C.connecter(config_path(cfg, "db"))
    chemins = dict(con.execute("SELECT recording_id, path FROM recordings").fetchall())
    pistes = recording_tracks(con, cfg, set(e["recording_id"]))
    entendues = recording_tracks(con, cfg, set(e["recording_id"]), C.ENCODEURS[0])
    differentes = int((pistes != entendues.reindex(pistes.index)).sum())
    trouver = RecordingFinder(
        config_path(cfg, "raw"), cfg["audio"].get("renamed"), inventory_audio(con)
    )
    con.close()
    sorties = SORTIE / "descripteurs.parquet", SORTIE / "fenetres.parquet"
    faits, fenetres = [], []
    if all(s.exists() for s in sorties):
        fenetres = [pd.read_parquet(sorties[1])]
        faits = [pd.read_parquet(sorties[0])]
        gardes = set(faits[0]["extrait_id"]) & set(fenetres[0]["extrait_id"])
        faits = [faits[0][faits[0]["extrait_id"].isin(gardes)]]
        fenetres = [fenetres[0][fenetres[0]["extrait_id"].isin(gardes)]]
        e = e[~e.index.isin(gardes)]

    def ranger() -> None:
        for chemin, parts in zip(sorties, (faits, fenetres), strict=True):
            table = pd.concat(parts, ignore_index=True)
            C.ecrire_atomique(chemin, lambda t, p=table: p.to_parquet(t))

    print(f"{len(e)} extraits à lire ; pistes autres que l'encodage : {differentes}", flush=True)
    par_extrait = f.groupby("extrait_id")
    for n, x in enumerate(e.itertuples(), start=1):
        t0 = time.perf_counter()
        piste = track_value(pistes[x.recording_id])
        son = lire_extrait(trouver(chemins[x.recording_id]), x.start_s, x.end_s, piste)
        t1 = time.perf_counter()
        valeurs, courbes = decrire(son, signal)
        t2 = time.perf_counter()
        g = par_extrait.get_group(x.Index)
        part = decrire_fenetres(
            courbes, g["offset_s"].to_numpy() - x.start_s, float(g["dur_s"].iloc[0]), signal
        )
        part.insert(0, "window_id", g["window_id"].to_numpy())
        part.insert(1, "extrait_id", x.Index)
        fenetres.append(part)
        faits.append(pd.DataFrame([
            {"extrait_id": x.Index, "piste": str(piste)} | valeurs
            | {"lecture_s": t1 - t0, "calcul_s": t2 - t1}
        ]))  # fmt: skip
        if n % 20 == 0 or n == len(e):
            ranger()
            print(f"  {n}/{len(e)}", flush=True)


if __name__ == "__main__":
    main()
