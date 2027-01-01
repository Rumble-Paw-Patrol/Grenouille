"""Chants de synthèse de grenouilles de Guyane, d'après les mesures publiées.

Aucun son réel : ces chants servent à essayer les RÉGLAGES du kit (bande, durée et rythme des
notes), jamais à mesurer une détection. Ce qui est publié est dans `ESPECES`, avec son effectif.
Ce qui ne l'est pas est une hypothèse, écrite dans `HYPOTHESES` : la vraie note peut différer.

Intervalle publié (« inter-note interval ») : l'article ne dit pas s'il s'agit du silence entre
deux notes ou de l'écart entre deux débuts. `lecture` choisit : « silence » (le sens ordinaire du
mot) ou « debuts ».
"""

from __future__ import annotations

from dataclasses import dataclass, replace

import numpy as np

SR = 24_000  # Hz
DUREE_S = 20.0

HYPOTHESES = {
    "harmonique_db": -20.0,  # second harmonique sous la fondamentale ; « structure harmonique »
    "pulsations_hz": (100.0, 200.0),  # notes dites « pulsées » : cadence non publiée
    "creux_pulsation": 0.6,  # profondeur de la modulation d'amplitude
    "attaque_s": 0.004,  # montée et descente de la note, bornées au quart de sa durée
    "gigue": 0.05,  # écart-type relatif des intervalles d'un même chanteur
    "q10": 2.0,  # rythme et durée des notes : deux fois plus rapides pour 10 °C de plus
}


@dataclass(frozen=True)
class Espece:
    """Bornes publiées d'un chant. `intervalle_s` : entre notes ; `grappe` : notes par grappe."""

    nom: str
    frequence_hz: tuple[float, float]
    note_s: tuple[float, float]
    intervalle_s: tuple[float, float]
    pulsee: bool
    montee_hz: float = 0.0
    grappe: tuple[int, int] | None = None
    entre_grappes_s: tuple[float, float] | None = None
    source: str = ""


F2018 = "Fouquet et al. 2018, Zootaxa 4379(1)"
ESPECES: dict[str, Espece] = {
    "surinamensis": Espece(
        "A. surinamensis", (4550, 5350), (0.028, 0.037), (0.372, 0.825), False,
        source=f"{F2018}, n = 20"),
    # Intervalle déduit de 50 à 100 notes par minute (écart entre débuts de 0,6 à 1,2 s, moins la
    # note), source non revérifiée ; « pulsée » supposé, comme ses deux plus proches parentes.
    "degranvillei": Espece(
        "A. degranvillei", (3600, 3620), (0.157, 0.160), (0.44, 1.04), True,
        source=f"{F2018}, n = 2 ; rythme : Fouquet et al. 2015"),
    "dewynteri": Espece(
        "A. dewynteri", (3450, 3590), (0.221, 0.237), (0.600, 0.883), True, 200.0,
        source=f"{F2018}, n = 3"),
    "blanci": Espece(
        "A. blanci", (4480, 5410), (0.090, 0.103), (1.200, 1.906), True, 100.0,
        source=f"{F2018}, n = 6"),
    "espedeus": Espece(
        "P. espedeus", (2680, 2840), (0.019, 0.025), (0.066, 0.124), False,
        grappe=(3, 5), entre_grappes_s=(1.58, 5.29),
        source="Fouquet et al. 2013, Zootaxa 3750(5), 3 enregistrements"),
    # Voisine commune, pour les fausses alarmes : trilles de 13 à 28 notes, 0,18 à 0,48 par seconde.
    "baeobatrachus": Espece(
        "A. baeobatrachus", (4960, 5590), (0.018, 0.022), (0.043, 0.046), True,
        grappe=(13, 28), entre_grappes_s=(1.0, 4.4),
        source="Fouquet et al. 2019, Zootaxa 4576(3), n = 9"),
}  # fmt: skip


def a_temperature(e: Espece, ecart_c: float, q10: float = HYPOTHESES["q10"]) -> Espece:
    """La même espèce, `ecart_c` degrés au-dessus de la température des mesures publiées : notes et
    silences raccourcis du facteur q10^(ecart/10). Fréquence inchangée. Loi supposée."""
    k = q10 ** (-ecart_c / 10)

    def etirer(bornes):
        return None if bornes is None else (bornes[0] * k, bornes[1] * k)

    return replace(
        e,
        note_s=etirer(e.note_s),
        intervalle_s=etirer(e.intervalle_s),
        entre_grappes_s=etirer(e.entre_grappes_s),
    )


def note(
    f0: float,
    duree_s: float,
    e: Espece,
    pulsation_hz: float,
    sr: int = SR,
    creux: float = HYPOTHESES["creux_pulsation"],
) -> np.ndarray:
    """Une note d'amplitude 1 : fondamentale (montée centrée sur f0), harmonique, pulsations."""
    n = max(8, round(duree_s * sr))
    t = np.arange(n) / sr
    f = f0 + e.montee_hz * (t / duree_s - 0.5)
    phase = 2 * np.pi * np.cumsum(f) / sr
    x = np.sin(phase)
    if 2 * f0 < 0.45 * sr:
        x = x + 10 ** (HYPOTHESES["harmonique_db"] / 20) * np.sin(2 * phase)
    if e.pulsee:
        x = x * (1 - creux / 2 * (1 + np.cos(2 * np.pi * pulsation_hz * t)))
    bord = max(2, min(n // 4, round(HYPOTHESES["attaque_s"] * sr)))
    rampe = 0.5 - 0.5 * np.cos(np.pi * (np.arange(bord) + 0.5) / bord)
    x[:bord] *= rampe
    x[-bord:] *= rampe[::-1]
    return x


def debuts_de_notes(
    e: Espece, rng: np.random.Generator, duree_s: float, note_s: float, lecture: str = "silence"
) -> np.ndarray:
    """Instants de début des notes d'un chanteur, dans ]0 ; duree_s[. Un chanteur a UN intervalle
    moyen, tiré dans les bornes publiées ; ses intervalles varient autour (gigue)."""
    if lecture not in ("silence", "debuts"):
        raise ValueError(f"lecture inconnue : {lecture}")
    ajout = note_s if lecture == "silence" else 0.0
    moyen = rng.uniform(*e.intervalle_s)

    def ecart() -> float:
        return max(note_s * 1.05, ajout + moyen * (1 + HYPOTHESES["gigue"] * rng.normal()))

    temps, t = [], rng.uniform(0.2, 1.0)
    while t < duree_s - note_s:
        reste = 1 if e.grappe is None else int(rng.integers(e.grappe[0], e.grappe[1] + 1))
        for i in range(reste):
            temps.append(t)
            t += ecart() if (e.grappe is None or i < reste - 1) else note_s
        if e.grappe is not None:
            t += rng.uniform(*e.entre_grappes_s)
    return np.array([x for x in temps if x < duree_s - note_s])


def bruit(n: int, rng: np.random.Generator, pente: float = 1.0) -> np.ndarray:
    """Bruit gaussien stationnaire, puissance en 1/f^pente (1 = rose), variance 1. Il n'imite ni la
    pluie, ni les insectes, ni les autres grenouilles."""
    spectre = np.fft.rfft(rng.normal(size=n))
    f = np.arange(len(spectre), dtype=float)
    f[0] = 1.0
    x = np.fft.irfft(spectre * f ** (-pente / 2), n)
    return x / x.std()


def puissance_bande(x: np.ndarray, bande: tuple[float, float], sr: int = SR) -> float:
    """Puissance moyenne de x dans la bande (Parseval sur le périodogramme)."""
    p = np.abs(np.fft.rfft(x)) ** 2
    f = np.fft.rfftfreq(len(x), 1 / sr)
    return float(2 * p[(f >= bande[0]) & (f <= bande[1])].sum() / len(x) ** 2)


def enregistrement(
    code: str | None,
    rsb_db: float,
    rng: np.random.Generator,
    bande_rsb: tuple[float, float] = (4400.0, 5500.0),
    ecart_c: float = 0.0,
    lecture: str = "silence",
    trainee: float = 0.0,
    creux: float = HYPOTHESES["creux_pulsation"],
    duree_s: float = DUREE_S,
    sr: int = SR,
) -> tuple[np.ndarray, np.ndarray]:
    """(son, débuts vrais) : un chanteur de l'espèce `code` dans du bruit rose ; None = bruit seul.

    `rsb_db` : puissance d'une sinusoïde de l'amplitude de la note, sur la puissance du bruit dans
    `bande_rsb` (la bande de la cible). `trainee` : amplitude (relative à la note) du début d'une
    réverbération qui s'éteint de 60 dB en 0,5 s, bruit de même enveloppe ; 0 = champ libre."""
    n = round(duree_s * sr)
    fond = bruit(n, rng)
    if code is None:
        return fond, np.zeros(0)
    e = a_temperature(ESPECES[code], ecart_c)
    d = rng.uniform(*e.note_s)
    f0 = rng.uniform(*e.frequence_hz)
    motif = note(f0, d, e, rng.uniform(*HYPOTHESES["pulsations_hz"]), sr, creux)
    temps = debuts_de_notes(e, rng, duree_s, d, lecture)
    amplitude = np.sqrt(2 * puissance_bande(fond, bande_rsb, sr) * 10 ** (rsb_db / 10))
    chant = np.zeros(n)
    for t in temps:
        i = round(t * sr)
        j = min(n, i + len(motif))
        chant[i:j] += motif[: j - i]
    if trainee > 0:
        k = np.arange(round(0.5 * sr)) / sr
        # Chemins tardifs : bruit blanc décroissant, ramené à `trainee` fois le son direct (RMS).
        reponse = rng.normal(size=len(k)) * 10 ** (-3 * k / 0.5)
        m = n + len(k)
        queue = np.fft.irfft(np.fft.rfft(chant, m) * np.fft.rfft(reponse, m), m)[:n]
        rms = np.sqrt(np.mean(chant[chant != 0] ** 2))
        fort = np.sqrt(np.mean(np.sort(queue**2)[-round(len(temps) * d * sr) :]))
        chant = chant + trainee * queue * rms / max(fort, 1e-12)
    return fond + amplitude * chant, temps
