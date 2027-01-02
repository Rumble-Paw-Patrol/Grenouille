"""Les altérations qu'un enregistreur peut causer (PROTOCOLE.md). Fonctions pures : un son mono
entre −1 et 1 et sa fréquence d'échantillonnage en entrée, un son de même longueur en sortie.
"""

from __future__ import annotations

import io

import numpy as np
from scipy.signal import butter, correlate, resample_poly, sosfilt

# Notice du Song Meter Mini 2 : densité de bruit en dBFS/√Hz à deux fréquences.
MINI2 = ((200.0, -95.0), (20_000.0, -115.0))
# Rapports signal sur bruit annoncés, dB(A) : Song Meter Mini 78, micro de l'AudioMoth Dev 63.
ECART_AUDIOMOTH_DB = 78.0 - 63.0
BLOC_S = 0.05


def seize_bits(x: np.ndarray) -> np.ndarray:
    """Coupe à la pleine échelle et arrondit, comme un fichier WAV 16 bits."""
    return (np.clip(np.round(x * 32768), -32768, 32767) / 32768).astype(np.float32)


def niveau(x, sr, rng, db):
    return x * 10 ** (db / 20)


def ecreter(x, sr, rng, db):
    """Coupe net à `db` décibels sous le pic, sans remonter le volume : le son faiblit aussi."""
    haut = np.abs(x).max() * 10 ** (-db / 20)
    return np.clip(x, -haut, haut)


def saturer(x, sr, rng, db):
    """Coupe net à `db` décibels sous le pic, puis rend au son son pic d'origine : la déformation
    d'un enregistreur saturé, sans la baisse de volume d'`ecreter`."""
    return ecreter(x, sr, rng, db) * 10 ** (db / 20)


def aller_retour(x, sr, rng, hz):
    g = np.gcd(sr, hz)
    bas = resample_poly(x, hz // g, sr // g)
    return ajuster(resample_poly(bas, sr // g, hz // g), len(x))


def filtrer(x, sr, rng, hz, sens):
    return sosfilt(butter(4, hz, sens, fs=sr, output="sos"), x)


def ajuster(x: np.ndarray, n: int) -> np.ndarray:
    """Coupe ou complète par des zéros, pour rendre `n` échantillons."""
    return np.pad(x[:n], (0, max(0, n - len(x))))


def recaler(y: np.ndarray, x: np.ndarray, sr: int) -> np.ndarray:
    """Retire le retard (0,1 s au plus) qu'un codec ajoute, puis rend la longueur de `x`."""
    marge = round(0.1 * sr)
    if not np.any(y) or not np.any(x):
        return ajuster(y, len(x))
    c = correlate(y, x, mode="full", method="fft")
    zero = len(x) - 1
    retard = int(np.argmax(c[zero - marge : zero + marge + 1])) - marge
    y = y[retard:] if retard >= 0 else np.pad(y, (-retard, 0))
    return ajuster(y, len(x))


def compresser(x, sr, rng, forme):
    """Aller-retour par libsndfile, réglages par défaut, à la fréquence du fichier."""
    import soundfile as sf

    flux = io.BytesIO()
    sf.write(flux, x, sr, format=forme, subtype=None if forme == "MP3" else "VORBIS")
    flux.seek(0)
    y, lu = sf.read(flux, dtype="float32")
    if lu != sr:
        raise ValueError(f"{forme} : {lu} Hz relus au lieu de {sr}")
    return recaler(y, x, sr)


def densite_db(hz: np.ndarray) -> np.ndarray:
    """Densité de bruit du Mini 2 (dBFS/√Hz), droite en log de la fréquence et constante
    au-delà des deux points de la notice."""
    (f0, d0), (f1, d1) = MINI2
    return np.interp(np.log10(np.maximum(hz, 1.0)), np.log10([f0, f1]), [d0, d1])


def bruit(n: int, sr: int, rng: np.random.Generator) -> np.ndarray:
    """`n` échantillons de bruit gaussien à la densité du Mini 2 (0 dBFS : amplitude efficace 1)."""
    hz = np.fft.rfftfreq(n, 1 / sr)
    blanc = np.fft.rfft(rng.standard_normal(n))  # variance 1, répartie sur sr / 2 hertz
    return np.fft.irfft(blanc * 10 ** (densite_db(hz) / 20) * np.sqrt(sr / 2), n)


def puissance_fond(x: np.ndarray, sr: int) -> float:
    """Puissance du bloc de 50 ms médian."""
    b = max(1, round(BLOC_S * sr))
    if len(x) < b:
        return float(np.mean(x**2))
    return float(np.median((x[: len(x) // b * b].reshape(-1, b) ** 2).mean(1)))


def ajouter_bruit(x, sr, rng, plus_db=0.0):
    return x + bruit(len(x), sr, rng) * 10 ** (plus_db / 20)


def bruit_au_fond(x, sr, rng):
    b = bruit(len(x), sr, rng)
    return x + b * np.sqrt(puissance_fond(x, sr) / np.mean(b**2))


# nom : (fonction, arguments). Les décalages changent la découpe, pas le son (`decalage_s`).
ALTERATIONS = {
    "niveau_-20dB": (niveau, {"db": -20}),
    "niveau_-12dB": (niveau, {"db": -12}),
    "niveau_+12dB": (niveau, {"db": 12}),
    "ecretage_6dB": (ecreter, {"db": 6}),
    "ecretage_20dB": (ecreter, {"db": 20}),
    "saturation_6dB": (saturer, {"db": 6}),
    "saturation_20dB": (saturer, {"db": 20}),
    "retour_32kHz": (aller_retour, {"hz": 32_000}),
    "retour_8kHz": (aller_retour, {"hz": 8_000}),
    "retour_16kHz": (aller_retour, {"hz": 16_000}),
    "retour_24kHz": (aller_retour, {"hz": 24_000}),
    "aigus_2kHz": (filtrer, {"hz": 2_000, "sens": "lowpass"}),
    "graves_220Hz": (filtrer, {"hz": 220, "sens": "highpass"}),
    "graves_1kHz": (filtrer, {"hz": 1_000, "sens": "highpass"}),
    "mp3": (compresser, {"forme": "MP3"}),
    "vorbis": (compresser, {"forme": "OGG"}),
    "bruit_mini2": (ajouter_bruit, {}),
    "bruit_audiomoth": (ajouter_bruit, {"plus_db": ECART_AUDIOMOTH_DB}),
    "bruit_egal_fond": (bruit_au_fond, {}),
}
DECALAGES = {"decalage_0.5s": 0.5, "decalage_1.25s": 1.25}
# Témoin des retours : passage à 32 kHz, la fréquence que Perch reçoit. Il n'est pas sans perte : si
# le fichier est à 44,1 ou 48 kHz, le filtre de `resample_poly` passe trois fois au lieu d'une et
# affaiblit le haut de la bande (rien jusqu'à 13 kHz, −1 dB vers 14 kHz, −6 dB vers 16 kHz).
TEMOIN = "retour_32kHz"
NOMS = ("origine", *ALTERATIONS, *DECALAGES)


def sans_objet(nom: str, sr: int) -> bool:
    """Passer par une fréquence au moins égale à celle du fichier ne retire rien ; le témoin se
    fait toujours, pour que chaque jeu en ait un."""
    return nom.startswith("retour_") and nom != TEMOIN and ALTERATIONS[nom][1]["hz"] >= sr


def alterer(nom: str, x: np.ndarray, sr: int, rng: np.random.Generator) -> np.ndarray:
    """Le son altéré, sur 16 bits ; l'origine et les décalages rendent le son tel quel."""
    if nom not in ALTERATIONS:
        return x
    f, arguments = ALTERATIONS[nom]
    y = f(np.asarray(x, dtype=np.float64), sr, rng, **arguments)
    return seize_bits(y)


def debut_decale(nom: str, debut_s: float, duree_s: float, fenetre_s: float = 5.0) -> float:
    """Début de la fenêtre : plus tard si le fichier le permet, sinon plus tôt. Un début négatif
    veut dire que du silence précède le son."""
    d = DECALAGES.get(nom, 0.0)
    return debut_s + d if debut_s + d + fenetre_s <= duree_s else debut_s - d


def couper(x: np.ndarray, sr: int, debut_s: float, fenetre_s: float = 5.0) -> np.ndarray:
    """Fenêtre de `fenetre_s`, complétée par des zéros avant et après."""
    n, d = round(fenetre_s * sr), round(debut_s * sr)
    avant = min(max(-d, 0), n)
    return ajuster(np.concatenate([np.zeros(avant, x.dtype), x[max(d, 0) :][: n - avant]]), n)
