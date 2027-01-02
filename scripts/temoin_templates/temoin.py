"""Témoin par templates : corrélation de spectrogrammes, en numpy et scipy, sans apprentissage.

Protocole : PROTOCOLE.md. Un template est un morceau de spectrogramme d'un cri annoté ; le score
d'un son est sa plus forte corrélation de Pearson avec un template, sur tous les décalages en temps
et quelques décalages en fréquence.

Usage direct, sur des extraits annotés (CSV : chemin, debut_s, fin_s, et si possible point) :

    uv run --no-sync python scripts/temoin_templates/temoin.py --exemples exemples.csv \
        --sons sons.csv --bande 300 5300 --sortie scores.csv [--fonds fonds.csv]

`sons.csv` et `fonds.csv` ont une colonne `chemin` (et `point` si on le connaît). `fonds.csv` : des
sons du lieu où la cible n'est pas ; ils donnent l'échelle de chaque template et le seuil que 10 %
des fenêtres de fond dépassent. Sans eux, les scores sont des corrélations brutes, sans seuil.

Une ligne par fenêtre de 5 s : score, template, instant, et « copie » si la corrélation atteint
0,95 : peut-être le même enregistrement sous un autre nom. Cette alerte en manque la plupart : 3
copies d'archive sur 10 seulement l'atteignent. La vraie protection est la colonne `point` : un son
du même point qu'un template, ou du même fichier, n'est jamais comparé à lui. Une copie sous un
autre nom et sans point n'est pas reconnue. `--garder-fond` : ne pas retirer le fond, ce qui a mieux
marché pour les tirs (RAPPORT.md). `--pas` : 20 ms pour les atèles de l'étude, 10 ms (par défaut)
pour un cri bref ; les réglages mesurés sont dans PROTOCOLE.md. Un cri à moins de 50 ms de la fin du
fichier perd une partie de son score, car la marge du template n'y tient plus.

Garder du son sans le cri autour de chaque exemple : au moins 0,1 s de chaque côté, mieux 1 s. Un
extrait coupé au ras est refusé, sauf avec `--garder-fond`. Un son à juger à peine plus long qu'un
template a le même défaut, s'il est rempli par une note tenue : le programme les compte et prévient.

Un score haut n'est pas une présence : il dit quoi écouter.
"""

from __future__ import annotations

import argparse
import os
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.fft import irfft, next_fast_len, rfft
from scipy.signal import spectrogram

PLANCHER = 1e-12  # −120 dB : un silence numérique n'a pas un niveau infini
COPIE = 0.95
CENTILE_FOND = 20


@dataclass(frozen=True)
class Reglage:
    """Spectrogramme et tolérance. `groupe` : cases de fréquence réunies ; `tolerance` : décalage
    permis en fréquence, en cases réunies ; `fond` : retirer le fond de l'extrait."""

    sr: int
    nperseg: int
    pas: int
    bande: tuple[float, float]
    groupe: int = 1
    tolerance: int = 0
    fond: bool = True

    @property
    def pas_s(self) -> float:
        return self.pas / self.sr

    def trames(self, duree_s: float) -> int:
        return max(1, round(duree_s / self.pas_s))

    def lignes(self) -> tuple[int, int, int]:
        """(première case de l'image, nombre de cases du template, nombre de cases de l'image) ;
        l'image déborde de la bande de `tolerance` cases de chaque côté."""
        case = self.sr / self.nperseg
        bas = int(np.ceil(self.bande[0] / case))
        n = int((np.floor(self.bande[1] / case) - bas + 1) // self.groupe)
        debut = bas - self.tolerance * self.groupe
        total = n + 2 * self.tolerance
        if n < 1 or debut < 0 or debut + total * self.groupe > self.nperseg // 2 + 1:
            raise ValueError(f"bande {self.bande} et tolérance hors du spectrogramme")
        return debut, n, total


def retirer_fond(s: np.ndarray) -> np.ndarray:
    """Décibels au-dessus du fond de chaque fréquence (centile 20 dans le temps), zéro dessous."""
    return np.maximum(s - np.percentile(s, CENTILE_FOND, axis=0), 0.0)


def image(x: np.ndarray, r: Reglage) -> np.ndarray:
    """(trames, cases) en dB ; un son plus court qu'une trame est complété par des zéros."""
    x = np.asarray(x, dtype=np.float64)
    if len(x) < r.nperseg:
        x = np.pad(x, (0, r.nperseg - len(x)))
    debut, _, total = r.lignes()
    _, _, p = spectrogram(x - x.mean(), fs=r.sr, nperseg=r.nperseg, noverlap=r.nperseg - r.pas)
    p = p[debut : debut + total * r.groupe] * (r.sr / r.nperseg)
    p = p.reshape(total, r.groupe, -1).mean(axis=1).T
    s = 10 * np.log10(np.maximum(p, PLANCHER))
    return (retirer_fond(s) if r.fond else s).astype(np.float32)


def normer(a: np.ndarray) -> np.ndarray:
    """Centre et réduit le dernier axe ; un morceau plat donne zéro, pas une fausse ressemblance."""
    a = a - a.mean(axis=-1, keepdims=True)
    n = np.linalg.norm(a, axis=-1, keepdims=True)
    return np.where(n > 1e-3, a / np.maximum(n, 1e-3), 0.0)


def decouper(s: np.ndarray, r: Reglage, debut_s: float, duree_s: float) -> np.ndarray:
    """Template (trames, cases de la bande) pris dans une image, calé pour y tenir entier."""
    _, n, _ = r.lignes()
    w = r.trames(duree_s)
    if len(s) < w:
        s = np.pad(s, ((0, w - len(s)), (0, 0)), constant_values=s.min())
    i = int(np.clip(round(debut_s / r.pas_s), 0, len(s) - w))
    return s[i : i + w, r.tolerance : r.tolerance + n].copy()


def etirer(t: np.ndarray, facteur: float) -> np.ndarray:
    """Le même template, `facteur` fois plus long (interpolation entre trames)."""
    n = max(2, round(len(t) * facteur))
    place = np.linspace(0, len(t) - 1, n)
    i = np.minimum(place.astype(int), len(t) - 2)
    f = (place - i)[:, None]
    return (t[i] * (1 - f) + t[i + 1] * f).astype(np.float32)


def normes(s: np.ndarray, w: int, n: int) -> np.ndarray:
    """Norme, une fois centré, de chaque morceau de `w` trames et `n` cases (sommes cumulées)."""

    def sommes(v):
        c = np.pad(v.cumsum(0).cumsum(1), ((1, 0), (1, 0)))
        return c[w:, n:] - c[:-w, n:] - c[w:, :-n] + c[:-w, :-n]

    s = s.astype(np.float64)
    return np.sqrt(np.maximum(sommes(s * s) - sommes(s) ** 2 / (w * n), 0.0))


class Banque:
    """Templates prêts à être comparés à beaucoup de sons : centrés, réduits, rangés par durée, et
    leur transformée de Fourier gardée pour chaque longueur d'image."""

    def __init__(self, templates: list[np.ndarray]):
        self.n, self.cases = len(templates), templates[0].shape[1]
        self.lots = []
        for w in sorted({len(t) for t in templates}):
            rangs = np.array([i for i, t in enumerate(templates) if len(t) == w])
            mots = normer(np.stack([templates[i].ravel() for i in rangs]).astype(np.float32))
            self.lots.append((w, rangs, mots.reshape(len(rangs), w, self.cases)))
        self._ondes: dict[tuple[int, int], np.ndarray] = {}

    def ondes(self, lot: int, long: int) -> np.ndarray:
        """(ondes, cases, templates), conjuguées ; les huit dernières longueurs sont gardées."""
        if (lot, long) not in self._ondes:
            if len(self._ondes) >= 8:
                self._ondes.pop(next(iter(self._ondes)))
            mots = self.lots[lot][2].transpose(1, 2, 0)
            self._ondes[lot, long] = np.conj(rfft(mots, long, axis=0))
        return self._ondes[lot, long]


def correlations(
    s: np.ndarray, templates: list[np.ndarray] | Banque, r: Reglage
) -> tuple[np.ndarray, np.ndarray]:
    """(plus forte corrélation, trame où elle commence) de chaque template avec l'image `s`.

    Une image plus courte que le template est complétée par sa valeur la plus basse. Le produit se
    fait par transformée de Fourier dans le temps ; les tests le comparent au calcul direct."""
    b = templates if isinstance(templates, Banque) else Banque(templates)
    n = b.cases
    haut, ou = np.full(b.n, -np.inf, dtype=np.float32), np.zeros(b.n, dtype=int)
    for lot, (w, rangs, _) in enumerate(b.lots):
        img = s
        if len(img) < w:
            img = np.pad(img, ((0, w - len(img)), (0, 0)), constant_values=img.min())
        img = img - img.mean()
        long, places = next_fast_len(len(img), real=True), len(img) - w + 1
        cote = normes(img, w, n)
        si = rfft(img, long, axis=0)[:, None, :]  # (ondes, 1, cases)
        mots = b.ondes(lot, long)
        for k in range(2 * r.tolerance + 1):
            c = irfft((si[:, :, k : k + n] @ mots)[:, 0], long, axis=0)[:places]
            plat = cote[:, k] <= 1e-3
            c = np.where(plat[:, None], 0.0, c / np.where(plat, 1.0, cote[:, k])[:, None])
            place = c.argmax(axis=0)
            vals = c[place, np.arange(len(rangs))]
            mieux = vals > haut[rangs]
            haut[rangs[mieux]] = vals[mieux]
            ou[rangs[mieux]] = place[mieux]
    return haut, ou


# --- Du template au score -------------------------------------------------------------------------


def poids_par_groupe(groupes: np.ndarray) -> np.ndarray:
    """Un poids par ligne : même total pour chaque groupe, somme 1."""
    _, code, n = np.unique(np.asarray(groupes), return_inverse=True, return_counts=True)
    return 1 / n[code] / len(n)


def echelle(c: np.ndarray, poids: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """(moyenne, écart-type) de chaque template (colonnes) sur des sons sans la cible."""
    w = poids / poids.sum()
    m = w @ c
    return m, np.sqrt(np.maximum(w @ (c - m) ** 2, 1e-12))


def seuil(scores: np.ndarray, poids: np.ndarray, part: float = 0.10) -> float:
    """Plus petit score de fond que dépasse au plus `part` du poids des sons de fond."""
    ordre = np.argsort(scores)
    cumul = np.cumsum(poids[ordre]) / poids.sum()
    return float(scores[ordre][min(np.searchsorted(cumul, 1 - part - 1e-12), len(scores) - 1)])


def choisir(
    points: np.ndarray, k: int, rng: np.random.Generator, jeux: np.ndarray | None = None
) -> np.ndarray:
    """Rangs de `k` exemples au hasard : à parts égales (à un près) entre les jeux, et dans un jeu
    un exemple par point avant d'en prendre un deuxième. Moins de `k` exemples : tous."""
    points = np.asarray(points)
    jeux = np.zeros(len(points), dtype=int) if jeux is None else np.asarray(jeux)
    files = []
    for j in rng.permutation(np.unique(jeux)):
        rangs = rng.permutation(np.flatnonzero(jeux == j))
        tour = pd.Series(points[rangs]).groupby(points[rangs]).cumcount().to_numpy()
        files.append(list(rangs[np.argsort(tour, kind="stable")]))
    out: list[int] = []
    while len(out) < k and any(files):
        for f in files:
            if f and len(out) < k:
                out.append(int(f.pop(0)))
    return np.array(out, dtype=int)


# --- Usage direct ---------------------------------------------------------------------------------


def fenetres(
    chemin: str | Path, r: Reglage, fenetre_s: float, suite_s: float
) -> Iterator[tuple[float, np.ndarray]]:
    """(début, son à la fréquence de travail) par fenêtre, prolongée de `suite_s` pour qu'un cri à
    cheval soit entier. Une fin plus courte que le dixième d'une fenêtre est lue avec la fenêtre
    d'avant : seule, elle ne suffirait pas à mesurer le fond. Lecture par morceaux, première
    piste."""
    import soundfile as sf

    from kit.core.audio import resample

    with sf.SoundFile(str(chemin)) as f:
        pas = round(fenetre_s * f.samplerate)
        for debut in range(0, max(f.frames, 1), pas):
            if debut and f.frames - debut < 0.1 * pas:  # fin courte, lue avec la précédente
                break
            f.seek(debut)
            suite = max(round(suite_s * f.samplerate), int(np.ceil(0.1 * pas)))
            x = f.read(pas + suite, dtype="float32", always_2d=True)
            yield debut / f.samplerate, resample(x[:, 0], f.samplerate, r.sr)


def templates_annotes(
    exemples: pd.DataFrame, r: Reglage, marge_s: float = 0.05, contexte_s: float = 5.0
) -> list[np.ndarray]:
    """Un template par extrait annoté : l'intervalle et `marge_s` de chaque côté. Le fond se mesure
    sur `contexte_s` autour du cri, ou deux fois sa durée s'il est long, et sur tout le fichier s'il
    est plus court. Refusé si le cri touche plus de 80 % des trames lues : le centile 20 tomberait
    dans le cri, et retirer le fond effacerait une note tenue."""
    import soundfile as sf

    from kit.core.audio import resample

    out, serres = [], []
    for e in exemples.itertuples():
        a, duree = e.debut_s - marge_s, e.fin_s - e.debut_s + 2 * marge_s
        if e.fin_s <= e.debut_s:
            raise ValueError(f"{e.chemin} : la fin du cri n'est pas après son début")
        with sf.SoundFile(str(e.chemin)) as f:
            total = f.frames / f.samplerate
            if e.debut_s >= total:
                raise ValueError(f"{e.chemin} : le cri commence après la fin du son")
            long = max(contexte_s, 2 * duree)
            t0 = max(0.0, min(a + duree / 2 - long / 2, total - long))
            f.seek(round(t0 * f.samplerate))
            x = f.read(round(long * f.samplerate), dtype="float32", always_2d=True)[:, 0]
        x = resample(x, f.samplerate, r.sr)
        t = np.arange(max(1, (len(x) - r.nperseg) // r.pas + 1)) * r.pas_s + t0
        sans_cri = (t + r.nperseg / r.sr <= e.debut_s + 1e-6) | (t >= e.fin_s - 1e-6)
        if r.fond and sans_cri.mean() < CENTILE_FOND / 100:
            serres.append(str(e.chemin))
        out.append(decouper(image(x, r), r, a - t0, duree))
    if serres:
        raise ValueError(
            "Le cri remplit presque tout l'extrait, le fond ne peut pas y être mesuré : "
            + ", ".join(serres)
            + ". Recouper en laissant du son sans le cri autour (au moins 0,1 s de chaque côté, "
            "mieux 1 s, et plus pour un cri long), ou garder le fond (--garder-fond)."
        )
    return out


def trop_courts(sons: pd.DataFrame, templates: list[np.ndarray], r: Reglage) -> int:
    """Sons qu'un cri long comme le plus long template remplirait à 80 % : si c'est une note tenue,
    le retrait du fond l'effacerait."""
    import soundfile as sf

    limite = max(len(t) for t in templates) * r.pas_s / (1 - CENTILE_FOND / 100)
    return sum(sf.info(str(c)).duration < limite for c in sons["chemin"]) if r.fond else 0


def cle_chemin(chemin: str | Path) -> str:
    """Le même texte pour toutes les écritures d'un même fichier (barres, majuscules, relatif)."""
    return os.path.normcase(Path(str(chemin)).resolve())


def cle_point(point) -> str | None:
    """Un point en texte : 12, 12.0 et « 12 » sont le même ; None s'il n'est pas donné."""
    if pd.isna(point) or not str(point).strip():
        return None
    return str(point).strip().removesuffix(".0")


def noter(
    sons: pd.DataFrame, templates: list[np.ndarray], points: list, r: Reglage, fenetre_s: float
) -> tuple[pd.DataFrame, np.ndarray]:
    """(fenêtres, corrélations fenêtre × template) ; NaN entre un son et un template du même
    point ou du même fichier. `points` : (chemin, point) de l'exemple de chaque template."""
    suite = max(len(t) for t in templates) * r.pas_s
    banque = Banque(templates)
    exemples = [(cle_chemin(c), cle_point(q)) for c, q in points]
    lignes, valeurs = [], []
    for e in sons.itertuples():
        ici, point = cle_chemin(e.chemin), cle_point(getattr(e, "point", None))
        meme = np.array([c == ici or (point is not None and q == point) for c, q in exemples])
        for debut, x in fenetres(e.chemin, r, fenetre_s, suite):
            c, ou = correlations(image(x, r), banque, r)
            valeurs.append(np.where(meme, np.nan, c))
            lignes.append({"chemin": e.chemin, "debut_s": debut, "ou": ou * r.pas_s + debut})
    return pd.DataFrame(lignes), np.array(valeurs).reshape(len(lignes), len(templates))


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--exemples", type=Path, required=True)
    p.add_argument("--sons", type=Path, required=True)
    p.add_argument("--fonds", type=Path)
    p.add_argument("--bande", type=float, nargs=2, required=True, metavar=("BAS", "HAUT"))
    p.add_argument("--tolerance", type=int, default=2, help="cases d'environ 94 Hz")
    p.add_argument("--garder-fond", action="store_true", help="ne pas retirer le fond")
    p.add_argument("--pas", type=float, default=10.0,
                   help="ms entre deux trames ; 20 pour les atèles de l'étude")  # fmt: skip
    p.add_argument("--fenetre", type=float, default=5.0, help="secondes")
    p.add_argument("--sortie", type=Path, required=True)
    a = p.parse_args(argv)
    haut = a.bande[1] + 100 * (a.tolerance + 1)
    sr = 16_000 if haut < 7_500 else 24_000
    r = Reglage(sr, 512, round(sr * a.pas / 1000), tuple(a.bande),
                3 if sr == 16_000 else 2, a.tolerance, not a.garder_fond)  # fmt: skip
    if not 1 <= r.pas <= r.nperseg:
        p.error(f"--pas : de 1 à {1000 * r.nperseg / sr:.0f} ms")
    texte = {"point": str}  # « 12 » lu comme nombre ici et comme texte là serait un autre point
    exemples = pd.read_csv(a.exemples, dtype=texte)
    points = [(str(e.chemin), getattr(e, "point", None)) for e in exemples.itertuples()]
    try:
        templates = templates_annotes(exemples, r)
    except ValueError as e:
        raise SystemExit(str(e)) from e
    sons = pd.read_csv(a.sons, dtype=texte)
    if n := trop_courts(sons, templates, r):
        print(f"Attention : {n} sons à peine plus longs qu'un template ; une note tenue qui les "
              "remplit y serait effacée avec le fond (voir --garder-fond).")  # fmt: skip
    t, c = noter(sons, templates, points, r, a.fenetre)
    limite = None
    brut = c.copy()
    if a.fonds:
        _, f = noter(pd.read_csv(a.fonds, dtype=texte), templates, points, r, a.fenetre)
        if np.isnan(f).any():
            raise SystemExit("Un fond vient du point d'un exemple : prendre d'autres fonds.")
        m, e = echelle(f, np.ones(len(f)))
        c = (c - m) / e
        limite = seuil(((f - m) / e).max(axis=1), np.ones(len(f)))
    juge = ~np.isnan(c).all(axis=1)
    quel = np.where(juge, np.nan_to_num(c, nan=-np.inf).argmax(axis=1), 0)
    lieux = np.stack(t.pop("ou").to_list())
    t["score"] = np.where(juge, c[np.arange(len(c)), quel], np.nan)
    t["template"], t["instant_s"] = quel, lieux[np.arange(len(c)), quel]
    t["copie"] = np.nan_to_num(brut, nan=-1.0).max(axis=1) >= COPIE
    if limite is not None:
        t["au_dessus"] = t["score"] > limite
    t.sort_values("score", ascending=False).to_csv(a.sortie, index=False)
    print(f"{len(templates)} templates, {len(t)} fenêtres, {int(t['copie'].sum())} copies"
          + (f", {int(t['au_dessus'].sum())} au-dessus du seuil {limite:.2f}"
             if limite is not None else ", sans seuil (pas de fonds)"))  # fmt: skip


if __name__ == "__main__":
    import sys

    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    main()
