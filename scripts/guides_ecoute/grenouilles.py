"""Guide d'écoute des grenouilles voisines d'A. blanci : tableaux, dessins de synthèse, PDF.

    uv run --no-sync python scripts/guides_ecoute/grenouilles.py textes     # tableaux du guide
    uv run --no-sync python scripts/guides_ecoute/grenouilles.py images     # environ 2 minutes
    uv run --no-sync python scripts/guides_ecoute/grenouilles.py pdf        # deux pages, avec Edge
    uv run --no-sync python scripts/guides_ecoute/grenouilles.py marges     # ce qui sépare ou non
    uv run --no-sync python scripts/guides_ecoute/grenouilles.py ecouter planche 3
    uv run --no-sync python scripts/guides_ecoute/grenouilles.py ecouter guide blanci

AUCUN SON RÉEL. Chaque chant est calculé d'après les mesures publiées (`FICHES`, et `ESPECES` de
scripts/grenouilles_sans_annotation/chants.py). Ces dessins apprennent à lire une hauteur, une durée
et un rythme ; ils ne montrent pas le timbre d'un animal, ne servent jamais d'étiquette ni
d'exemple d'apprentissage, et ne sont écrits nulle part comme fichiers son.

Ce qui n'est pas publié et que le dessin suppose est dans `SUPPOSE`, dans `HYPOTHESES` de chants.py
et, pour une pente de note non trouvée, dans `PENTE_NON_TROUVEE` ; valeurs.csv réunit le tout.
"""

from __future__ import annotations

import argparse
import csv
import math
import re
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np

RACINE = Path(__file__).resolve().parents[2]
GUIDE = RACINE / "documentation" / "guides-ecoute" / "grenouilles"
sys.path[:0] = [str(Path(__file__).parent), str(RACINE / "scripts/grenouilles_sans_annotation")]

from chants import ESPECES, HYPOTHESES, SR, Espece, bruit, note, puissance_bande  # noqa: E402

GRAINE = 20270101
VUE_S = 10.0  # vue large, pour le rythme
LOUPE_S = 0.6  # vue serrée, pour la durée d'une note
BAS, HAUT = 1500, 7000  # Hz, les mêmes sur toutes les images
RSB_DB = 20.0  # note au-dessus du bruit de sa bande : un chant proche et net
PLAGE = 38.0  # dB montrés sous le plus fort
MENTION = "chant de synthèse,\npas un enregistrement"
MENTION_BRUIT = "son de synthèse,\npas un enregistrement"

SUPPOSE = {
    "pulsation_hz": 150.0,  # notes « pulsées » : cadence non publiée
    "cadence_degranvillei": 75.0,  # notes par minute, milieu de 50-100 (source ancienne, non revue)
    "grillon_ecart_s": 0.5,  # entre deux stridulations : inventé
    "grillon_impulsion_s": 0.0035,  # durée d'une impulsion : non trouvée
    "q10": 2.0,  # note deux fois plus courte pour 10 °C de plus : aucune mesure sur ces espèces
}


@dataclass(frozen=True)
class Fiche:
    """Ce qu'on dessine (valeurs moyennes publiées) et ce qu'on écrit dans les tableaux."""

    espece: Espece
    frequence_hz: float
    note_s: float
    silence_s: float
    n: str
    heure: str
    milieu: str
    sources: str
    notes: int = 1  # par chant ; 1 = notes isolées, répétées
    entre_chants_s: float = 0.0
    rythme: str = ""


MITARAKA = Espece(
    "A. mitaraka", (4130, 4760), (0.028, 0.036), (0.051, 0.068), False, 200.0,
    grappe=(8, 16), entre_grappes_s=(0.7, 2.4),
    source="Fouquet et al. 2019, Zootaxa 4576(3), n = 6")  # fmt: skip
# La page publiée donne une montée d'environ 0,2 kHz, absente de chants.py.
BAEOBATRACHUS = replace(ESPECES["baeobatrachus"], montee_hz=200.0)
# Dessinées plates, faute de mesure : la platitude n'est pas un caractère de l'espèce.
PENTE_NON_TROUVEE = ("surinamensis", "degranvillei", "espedeus")

FICHES: dict[str, Fiche] = {
    "surinamensis": Fiche(
        ESPECES["surinamensis"], 4890, 0.032, 0.573, "20",
        "non publiée ; 4 sons publics, tous entre 13 h et 16 h [7]",
        "têtes de criques, à l'ouest de l'Approuague [3]", "[1] [2]"),
    "blanci": Fiche(
        ESPECES["blanci"], 4750, 0.094, 1.414, "6",
        "jour ; pics 6–7 h et 16–17 h [1], ou 7–9 h et 15–17 h [6]",
        "litière ou berge, à 1–3 m d'un petit ruisseau, 50–200 m d'altitude [1]", "[1]"),
    "degranvillei": Fiche(
        ESPECES["degranvillei"], 3610, 0.158,
        60 / SUPPOSE["cadence_degranvillei"] - 0.158, "2",
        "non publiée ; de jour par analogie", "criques rocheuses, non sableuses [8]", "[1]",
        rythme="50 à 100 notes par minute, peu sûr [9]"),
    "dewynteri": Fiche(
        ESPECES["dewynteri"], 3520, 0.228, 0.761, "3",
        "jour, davantage après la pluie [2]",
        "berges de deux criques rocheuses d'Itoupé, vers 600 m [2]", "[2]"),
    "espedeus": Fiche(
        ESPECES["espedeus"], 2700, 0.020, 0.090, "3 sons",
        "crépuscule et aube seulement : 18–19 h et 5 h 30–6 h 30 [4]",
        "troncs, 0,5–2 m de haut, massifs de 200–700 m [4]", "[4]",
        notes=4, entre_chants_s=3.21),
    "baeobatrachus": Fiche(
        BAEOBATRACHUS, 5390, 0.019, 0.045, "9",
        "jour ; 8–11 h et surtout 15–18 h [5]",
        "litière, près ou loin de l'eau, 10–800 m [5]", "[5]",
        notes=18, entre_chants_s=1 / 0.33 - 1.12),
    "mitaraka": Fiche(
        MITARAKA, 4440, 0.030, 0.060, "6", "toute la journée par temps de pluie [5]",
        "litière, souvent près de l'eau, 150–500 m, sud-ouest de la Guyane [5]", "[5]",
        notes=12, entre_chants_s=1 / 0.43 - 1.04),
}  # fmt: skip
STEPHENI = {"frequence_hz": (4300, 4850), "chant_s": (0.18, 0.29), "par_s": (1.10, 1.89),
            "moyennes": (4480, 0.25, 1.40)}  # fmt: skip

# Paroecanthus podagrosus [10] : (dessiné, minimum, maximum) ; écart-type pour les deux moyennes.
GRILLON = {"frequence_hz": (3800, 3600, 4000), "impulsions": (5, 4, 6), "par_s": (205, 188, 222)}

CINQ = ("surinamensis", "blanci", "degranvillei", "dewynteri", "espedeus")
DUREE_CHANT = {  # secondes, publiées : un tirage qui en sort est refait
    "espedeus": (0.24, 0.50), "baeobatrachus": (0.84, 1.33), "mitaraka": (0.74, 1.23),
}  # fmt: skip
LOUPE_LARGE = 1024  # points de la transformée de Fourier (bourrage de zéros : image lisse)


# --- Chants dessinés -----------------------------------------------------------------------------


def poser(onde: np.ndarray, motif: np.ndarray, t: float) -> None:
    i = round(t * SR)
    j = min(len(onde), i + len(motif))
    if 0 <= i < len(onde):
        onde[i:j] += motif[: j - i]


def debuts(f: Fiche, duree_s: float, depart: float = 0.5) -> np.ndarray:
    """Débuts de notes, réguliers. Un intervalle publié est lu comme un silence entre notes."""
    pas, temps, t = f.note_s + f.silence_s, [], depart
    while t < duree_s:
        temps += [t + k * pas for k in range(f.notes)]
        t += f.notes * pas if f.notes == 1 else f.notes * pas - f.silence_s + f.entre_chants_s
    return np.array([x for x in temps if x < duree_s - f.note_s])


def chant(f: Fiche, temps: np.ndarray, duree_s: float = VUE_S) -> np.ndarray:
    onde = np.zeros(round(duree_s * SR))
    motif = note(f.frequence_hz, f.note_s, f.espece, SUPPOSE["pulsation_hz"])
    for t in temps:
        poser(onde, motif, t)
    return onde


def grillon(temps: np.ndarray, duree_s: float = VUE_S) -> np.ndarray:
    """Stridulation de cinq impulsions à 205 par seconde, 3,8 kHz : Paroecanthus podagrosus [10]."""
    onde = np.zeros(round(duree_s * SR))
    f_hz, impulsions, par_s = (v[0] for v in GRILLON.values())
    impulsion = note(f_hz, SUPPOSE["grillon_impulsion_s"], ESPECES["surinamensis"], 1.0)
    for t in temps:
        for k in range(impulsions):
            poser(onde, impulsion, t + k / par_s)
    return onde


def cigales(rng: np.random.Generator, duree_s: float = VUE_S) -> np.ndarray:
    """Chœur : bruit continu entre 2,7 et 6,5 kHz [11]. L'intérieur de la bande est supposé plat."""
    x = np.fft.rfft(rng.normal(size=round(duree_s * SR)))
    f = np.fft.rfftfreq(round(duree_s * SR), 1 / SR)
    x[(f < 2700) | (f > 6500)] = 0
    x = np.fft.irfft(x, round(duree_s * SR))
    return x / x.std() * 0.25


def dans_le_bruit(onde: np.ndarray, bande: tuple[float, float], rng) -> np.ndarray:
    """Chant (amplitude 1) RSB_DB au-dessus du bruit rose, dans la bande donnée."""
    fond = bruit(len(onde), rng)
    return fond * math.sqrt(0.5 / puissance_bande(fond, bande) / 10 ** (RSB_DB / 10)) + onde


def bande(f_hz: float) -> tuple[float, float]:
    return f_hz - 500, f_hz + 500


def sons_du_guide() -> dict[str, tuple[np.ndarray, float]]:
    """{nom: (son, début de la loupe)} : valeurs moyennes publiées, sans hasard dans le chant."""
    sortie = {}
    for k, (nom, f) in enumerate(FICHES.items()):
        rng = np.random.default_rng([GRAINE, k])
        t = debuts(f, VUE_S)
        sortie[nom] = dans_le_bruit(chant(f, t), bande(f.frequence_hz), rng), t[0] - 0.1
    rng = np.random.default_rng([GRAINE, 90])
    t = np.arange(0.5, VUE_S, SUPPOSE["grillon_ecart_s"])
    sortie["grillon"] = dans_le_bruit(grillon(t), bande(3800), rng), 0.4
    sortie["cigales"] = dans_le_bruit(cigales(rng), (2700, 6500), rng), 4.0
    return sortie


# --- Planche d'essai -----------------------------------------------------------------------------


def au_hasard(nom: str, rng: np.random.Generator) -> Fiche:
    """Un chanteur tiré dans les bornes publiées de l'espèce (loi uniforme : choix, pas mesure)."""
    e = FICHES[nom].espece
    while True:
        f = replace(
            FICHES[nom],
            frequence_hz=rng.uniform(*e.frequence_hz),
            note_s=rng.uniform(*e.note_s),
            silence_s=rng.uniform(*e.intervalle_s),
            notes=1 if e.grappe is None else int(rng.integers(e.grappe[0], e.grappe[1] + 1)),
        )
        total = f.notes * (f.note_s + f.silence_s) - f.silence_s
        mini, maxi = DUREE_CHANT.get(nom, (0, math.inf))
        if mini <= total <= maxi:
            return f


def entre_deux(grave: str, autre: str, note_s: float) -> Fiche:
    """Chanteur inventé, dont la note dure entre celles de deux espèces de même hauteur."""
    a, b = FICHES[grave], FICHES[autre]
    return replace(a, note_s=note_s, frequence_hz=(a.frequence_hz + b.frequence_hz) / 2,
                   silence_s=(a.silence_s + b.silence_s) / 2)  # fmt: skip


# (cas, heure inventée, réponse attendue, pourquoi) ; l'ordre est tiré au hasard par `planche`.
CAS = [
    ("blanci", "7 h 30", "A. blanci, à faire confirmer",
     "de jour, notes isolées, vers 4,5–5,4 kHz, d'environ 0,1 s, espacées de plus d'une seconde"),
    ("surinamensis", "14 h", "A. surinamensis, à faire confirmer",
     "de jour, même hauteur qu'A. blanci, mais note trois fois plus courte. Une note sur deux a été"
     " effacée exprès, comme si elle était couverte par un bruit : le rythme imite alors celui"
     " d'A. blanci, et seule la durée de la note tranche"),
    ("degranvillei", "10 h", "congénère, impossible à dire (dessiné : A. degranvillei)",
     "vers 3,6 kHz, note d'environ 0,16 s ; c'est la durée d'A. degranvillei, mais sans température"
     " ni lieu, A. dewynteri par temps chaud reste possible"),
    ("dewynteri", "11 h", "congénère, impossible à dire (dessiné : A. dewynteri)",
     "vers 3,5 kHz, note de plus de 0,22 s ; c'est la durée d'A. dewynteri, mais sans température"
     " ni lieu, A. degranvillei par temps frais reste possible. La note monte un peu, ce qui ne"
     " tranche pas : on ne sait pas si celle d'A. degranvillei monte aussi"),
    ("espedeus", "18 h 20", "P. espedeus, à faire confirmer",
     "petites grappes de 3 à 5 notes très brèves, séparées d'environ 0,1 s, vers 2,7 kHz, au"
     " crépuscule ; un grillon reste possible à cette heure"),
    ("baeobatrachus", "16 h", "A. baeobatrachus (faux ami)",
     "trille de 13 notes ou plus, à environ 16 par seconde, vers 5–5,6 kHz"),
    ("mitaraka", "9 h", "A. mitaraka (faux ami)",
     "trille plus lent, environ 11 notes par seconde, entre 4,1 et 4,8 kHz"),
    ("entre_deux", "10 h 30", "congénère, impossible à dire",
     "vers 3,6 kHz, mais la note dure 0,19 s, entre A. degranvillei (0,16 s au plus) et"
     " A. dewynteri (0,22 s au moins)"),
    ("deux_males", "7 h", "A. blanci, deux mâles, à faire confirmer",
     "de jour, deux hauteurs qui alternent : l'écart entre notes ne veut plus rien dire, chaque"
     " mâle se lit à part ; chaque note garde la bonne durée"),
    ("grillon", "20 h", "impossible à dire, sans doute un insecte",
     "vers 3,8 kHz, la hauteur d'A. degranvillei et d'A. dewynteri, mais la bouffée dure environ"
     " 0,02 s, bien moins que 0,10 s : aucune des deux. Bouffées très régulières, la nuit"),
]  # fmt: skip


def planche() -> list[tuple[int, tuple, np.ndarray, float]]:
    """[(numéro, cas, son, début de la loupe)], toujours la même (graine GRAINE)."""
    rng = np.random.default_rng([GRAINE, 1000])
    sortie = []
    for numero, k in enumerate(rng.permutation(len(CAS)), 1):
        cas, r = CAS[k], np.random.default_rng([GRAINE, 1000, int(k)])
        depart = r.uniform(0.3, 0.9)
        if cas[0] == "grillon":
            t = np.arange(depart, VUE_S, r.uniform(0.35, 0.6))
            onde, hauteur = grillon(t), 3800.0
        elif cas[0] == "deux_males":
            a, b = au_hasard("blanci", r), au_hasard("blanci", r)
            # Deux hauteurs bien séparées, dans les bornes publiées, pour que le cas soit lisible.
            a, b = replace(a, frequence_hz=4600.0), replace(b, frequence_hz=5200.0)
            t = debuts(a, VUE_S, depart)
            onde, hauteur = chant(a, t) + chant(b, debuts(b, VUE_S, depart + 0.75)), 4900.0
        else:
            f = (entre_deux("degranvillei", "dewynteri", 0.190) if cas[0] == "entre_deux"
                 else au_hasard(cas[0], r))  # fmt: skip
            t = debuts(f, VUE_S, depart)
            t = t[::2] if cas[0] == "surinamensis" else t
            onde, hauteur = chant(f, t), f.frequence_hz
        sortie.append((numero, cas, dans_le_bruit(onde, bande(hauteur), r), t[0] - 0.1))
    return sortie


# --- Images ---------------------------------------------------------------------------------------


def spectre_db(onde: np.ndarray, fenetre: int, pas: int):
    from scipy.signal import spectrogram

    f, t, p = spectrogram(onde, SR, window="hann", nperseg=fenetre, noverlap=fenetre - pas,
                          nfft=LOUPE_LARGE, scaling="spectrum")  # fmt: skip
    garde = (f >= BAS - 100) & (f <= HAUT + 100)
    return f[garde] / 1000, t, 10 * np.log10(p[garde] + 1e-12)


def tracer(ax, onde: np.ndarray, debut: float, duree: float) -> None:
    """Image noire sur blanc. Fenêtre de 11 ms en vue large, 5 ms à la loupe (durées justes)."""
    large = duree > 2
    f, t, db = spectre_db(onde, 256 if large else 128, 64 if large else 24)
    if large:  # le plus fort de chaque bloc de 21 ms : sans cela, des notes brèves disparaissent
        n = len(t) // 8 * 8
        t, db = t[:n].reshape(-1, 8).mean(1), db[:, :n].reshape(len(f), -1, 8).max(2)
    garde = (t >= debut - 0.05) & (t <= debut + duree + 0.05)
    ax.pcolormesh(t[garde] - debut, f, db[:, garde] - db.max(), cmap="Greys", vmin=-PLAGE, vmax=0,
                  shading="nearest", rasterized=True)  # fmt: skip
    ax.set(xlim=(0, duree), ylim=(BAS / 1000, HAUT / 1000), yticks=range(2, 8))
    ax.set_xticks(range(0, 11, 2) if large else [0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6])
    if not large:
        ax.set_xticklabels(["0", "", "0,2", "", "0,4", "", "0,6"])
    ax.grid(color="#2B6CB0", lw=0.4, alpha=0.45)
    ax.tick_params(labelsize=8)


def mentionner(ax, texte: str) -> None:
    ax.text(0.5, 0.985, texte, transform=ax.transAxes, ha="center", va="top", fontsize=7.4,
            color="#9B1C1C", fontweight="bold",
            bbox={"fc": "white", "ec": "#9B1C1C", "lw": 0.6, "pad": 1.6})  # fmt: skip


def titre_de(nom: str) -> tuple[str, str]:
    if nom == "grillon":
        return "Un grillon", "3,8 kHz ; environ 23 ms\n(rythme inventé)"
    if nom == "cigales":
        return "Chœur de cigales", "2,7 à 6,5 kHz, sans pause\n(bande supposée pleine)"
    f = FICHES[nom]
    duree = f"{virgule(f.frequence_hz / 1000, 2)} kHz ; note {virgule(f.note_s, 3)} s"
    suite = (f"{f.notes} notes d'affilée" if f.notes > 1
             else f"silence {virgule(f.silence_s, 2)} s")  # fmt: skip
    if nom == "degranvillei":
        suite = "rythme peu sûr, pente inconnue"
    return f.espece.nom, f"{duree}\n{suite}"


def enregistrer(fig, sortie: Path, dpi: int) -> None:
    """PNG réduit à des gris, des rouges et des bleus : trois fois plus léger."""
    import io

    import matplotlib.pyplot as plt
    from PIL import Image

    tampon = io.BytesIO()
    fig.savefig(tampon, dpi=dpi, facecolor="white")
    plt.close(fig)
    rampes = [np.linspace(a, b, n) for a, b, n in (
        ((0, 0, 0), (255, 255, 255), 32), ((155, 28, 28), (255, 255, 255), 8),
        ((43, 108, 176), (255, 255, 255), 8))]  # fmt: skip
    palette = Image.new("P", (1, 1))
    palette.putpalette(np.concatenate(rampes).round().astype(np.uint8).tobytes())
    image = Image.open(tampon).convert("RGB")
    image.quantize(palette=palette, dither=Image.Dither.NONE).save(sortie, optimize=True)


def figure_guide(noms: list[str], sortie: Path) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    sons = sons_du_guide()
    fig, axes = plt.subplots(2, len(noms), figsize=(11.6, 5.0), sharey=True,
                             layout="constrained")  # fmt: skip
    for (haut, bas), nom in zip(axes.T, noms, strict=True):
        mention = MENTION_BRUIT if nom in ("grillon", "cigales") else MENTION
        titre, detail = titre_de(nom) if nom != "stepheni" else (
            "A. stepheni", "4,48 kHz ; chant 0,25 s\nnotes non décrites : cadre")  # fmt: skip
        haut.set_title(titre, fontsize=10.5, fontweight="bold",
                       fontstyle="normal" if nom in ("grillon", "cigales") else "italic",
                       pad=26)  # fmt: skip
        haut.text(0.5, 1.015, detail, transform=haut.transAxes, ha="center", va="bottom",
                  fontsize=8)  # fmt: skip
        if nom == "stepheni":
            cadres(haut, bas)
        else:
            onde, loupe = sons[nom]
            tracer(haut, onde, 0.0, VUE_S)
            tracer(bas, onde, loupe, LOUPE_S)
        for ax in (haut, bas):
            mentionner(ax, "dessin d'après mesures,\npas un enregistrement"
                       if nom == "stepheni" else mention)  # fmt: skip
        haut.set_xlabel("secondes (vue de 10 s)", fontsize=8)
        bas.set_xlabel("secondes (loupe de 0,6 s)", fontsize=8)
    for ax in axes[:, 0]:
        ax.set_ylabel("fréquence (kHz)", fontsize=9)
    enregistrer(fig, sortie, 200)


def cadres(haut, bas) -> None:
    """A. stepheni : durée, cadence et bande publiées, notes non lues. Des cadres, pas un chant."""
    from matplotlib.patches import Rectangle

    f0, duree, par_s = STEPHENI["moyennes"]
    b, h = (x / 1000 for x in STEPHENI["frequence_hz"])
    vues = ((haut, VUE_S, np.arange(0.5, VUE_S, 1 / par_s)), (bas, LOUPE_S, [0.1]))
    for ax, large, temps in vues:
        for t in temps:
            ax.add_patch(Rectangle((t, b), duree, h - b, fc="none", ec="black", hatch="////",
                                   lw=0.8))  # fmt: skip
        ax.set(xlim=(0, large), ylim=(BAS / 1000, HAUT / 1000), yticks=range(2, 8))
        ax.set_xticks(range(0, 11, 2) if large > 2 else [0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6])
        ax.grid(color="#2B6CB0", lw=0.4, alpha=0.45)
        ax.tick_params(labelsize=8)
    bas.set_xticklabels(["0", "", "0,2", "", "0,4", "", "0,6"])


def figure_planche(sortie: Path) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, axes = plt.subplots(5, 4, figsize=(11.6, 13), sharey=True, layout="constrained",
                             width_ratios=[1.5, 1, 1.5, 1])  # fmt: skip
    for (numero, cas, onde, loupe), k in zip(planche(), range(10), strict=True):
        grand, petit = axes[k // 2, 2 * (k % 2) : 2 * (k % 2) + 2]
        tracer(grand, onde, 0.0, VUE_S)
        tracer(petit, onde, loupe, LOUPE_S)
        grand.set_title(f"Extrait {numero}  ({cas[1]})", loc="left", fontsize=11,
                        fontweight="bold")  # fmt: skip
        petit.set_title("loupe de 0,6 s", loc="left", fontsize=9)
        for ax in (grand, petit):
            mentionner(ax, MENTION_BRUIT)  # « son », pour ne pas dire grenouille ou insecte
            ax.set_xlabel("secondes", fontsize=8)
    for ax in axes[:, 0]:
        ax.set_ylabel("fréquence (kHz)", fontsize=9)
    enregistrer(fig, sortie, 150)


# --- Ce qui sépare deux espèces -------------------------------------------------------------------


def marge_note(courte: str, longue: str) -> dict[str, float]:
    """Vide entre les durées de note publiées de deux espèces, et l'écart de température qui le
    comble si la note raccourcit de q10 pour 10 °C (loi supposée)."""
    a, b = FICHES[courte].espece.note_s[1], FICHES[longue].espece.note_s[0]
    rapport = b / a
    return {"fin_courte": a, "debut_longue": b, "milieu": math.sqrt(a * b), "rapport": rapport,
            "degres": 10 * math.log(rapport) / math.log(SUPPOSE["q10"])}  # fmt: skip


def commande_marges() -> None:
    for courte, longue in (("surinamensis", "blanci"), ("degranvillei", "dewynteri")):
        m = marge_note(courte, longue)
        print(f"{courte} -> {longue} : " + ", ".join(f"{k} {v:.3f}" for k, v in m.items()))


def repondre(hauteur_khz: float, note_s: float, notes: int, heure: float, par_s: float = 0) -> str:
    """Le tableau de réponse du guide, pour un extrait SANS température ni lieu (la planche).

    `heure` est décimale (18.5 = 18 h 30), `par_s` la cadence d'une grappe ou d'un trille en
    notes par seconde (0 : pas mesurée). Le nom rendu reste à faire confirmer, comme dans le guide.
    Seules les notes isolées, les grappes et les trilles y sont ; tout le reste est indécidable."""
    silence_s = 1 / par_s - note_s if par_s else 0
    if 3 <= notes <= 5 and 2.5 <= hauteur_khz <= 3 and note_s < 0.05 and 0.05 <= silence_s <= 0.15:
        if 5 <= heure <= 7 or 17.5 <= heure <= 19.5:
            return "P. espedeus"
    if not 6 <= heure < 18:  # un grillon peut donner l'image de chacune des lignes suivantes
        return "impossible à dire"
    if notes >= 8 and 4.1 <= hauteur_khz <= 5.7 and 9 <= par_s <= 17:
        if hauteur_khz >= 4.9 and par_s >= 14:
            return "A. baeobatrachus"
        return "A. mitaraka" if hauteur_khz <= 4.8 and par_s <= 13 else "congénère"
    if notes == 1 and 4.4 <= hauteur_khz <= 5.5:
        if 0.02 <= note_s < 0.05:
            return "A. surinamensis"
        if 0.08 <= note_s <= 0.12:
            return "A. blanci"
        if 0.05 <= note_s <= 0.15:
            return "congénère"
    if notes == 1 and 3.3 <= hauteur_khz <= 3.9 and 0.10 <= note_s <= 0.35:
        return "congénère"
    return "impossible à dire"


# --- Tableaux -------------------------------------------------------------------------------------


def virgule(x: float, chiffres: int) -> str:
    return f"{x:.{chiffres}f}".replace(".", ",")


def bornes(b: tuple[float, float], chiffres: int, facteur: float = 1.0) -> str:
    return f"{virgule(b[0] * facteur, chiffres)}–{virgule(b[1] * facteur, chiffres)}"


def ligne(nom: str) -> str:
    f = FICHES[nom]
    e = f.espece
    forme = ", pulsée" if e.pulsee and nom != "degranvillei" else ""
    forme = ", pure" if nom == "surinamensis" else forme
    if e.grappe is None:
        rythme = f.rythme or (f"notes isolées ; silence de {virgule(f.silence_s, 3)} s"
                              f" ({bornes(e.intervalle_s, 3)})")  # fmt: skip
    else:
        rythme = (f"**{e.grappe[0]} à {e.grappe[1]} notes d'affilée**, silence de"
                  f" {virgule(f.silence_s, 3)} s ({bornes(e.intervalle_s, 3)})")  # fmt: skip
        if nom == "espedeus":
            rythme += f" ; puis {virgule(f.entre_chants_s, 1)} s de silence (1,6–5,3)"
    return (f"| *{e.nom}* | {virgule(f.frequence_hz / 1000, 2)}"
            f" ({bornes(e.frequence_hz, 2, 1e-3)}) | {virgule(f.note_s, 3)}"
            f" ({bornes(e.note_s, 3)}){forme} | {rythme} | {f.heure} | {f.milieu} |"
            f" {f.n} {f.sources} |")  # fmt: skip


TETE = ("| Espèce | Hauteur (kHz) | Une note (s) | Rythme | Heure | Milieu | Effectif, source |\n"
        "|---|---|---|---|---|---|---|")  # fmt: skip


def tableau(noms: tuple[str, ...]) -> str:
    return "\n".join([TETE, *(ligne(n) for n in noms)])


def tableau_faux_amis() -> str:
    f0, duree, par_s = STEPHENI["moyennes"]
    return "\n".join([
        tableau(("baeobatrachus", "mitaraka")),
        f"| *A. stepheni* | {virgule(f0 / 1000, 2)} ({bornes(STEPHENI['frequence_hz'], 2, 1e-3)})"
        f" | non trouvée ; le chant entier dure {virgule(duree, 2)}"
        f" ({bornes(STEPHENI['chant_s'], 2)})"
        f" | {virgule(par_s, 1)} chant par seconde ({bornes(STEPHENI['par_s'], 1)}) | non trouvée |"
        " Brésil et sud du Suriname, pas confirmée en Guyane [12] | 4 [5] |",
        "| Grillons | environ 1,5 à 9 selon l'espèce [10] | bouffées d'impulsions, son assez pur |"
        " en série, de quelques secondes à 2 minutes | étudiés la nuit | non trouvé | 1 espèce du"
        " Panama, et une revue [10] |",
        "| Cigales | 2,7–6,5 (une espèce) | continu | un voile sans pause | dès le milieu de la"
        " matinée | non trouvé | 21 fichiers, Costa Rica [11] |",
    ])  # fmt: skip


def remplacer(texte: str, repere: str, contenu: str) -> str:
    """Remplace ce qui suit `<!-- repere -->` jusqu'à la première ligne vide."""
    motif = re.compile(rf"(<!-- {repere} -->\n\n)(?:\|.*\n)*")
    if len(motif.findall(texte)) != 1:
        raise ValueError(f"repère absent ou répété : {repere}")
    return motif.sub(lambda m: m[1] + contenu + "\n", texte)


def texte_guide(texte: str) -> str:
    texte = remplacer(texte, "tableau des cinq espèces", tableau(CINQ))
    return remplacer(texte, "tableau des faux amis", tableau_faux_amis())


def texte_reponses() -> str:
    lignes = [
        "# Planche d'essai : réponses",
        "",
        "À ouvrir après avoir répondu aux dix extraits de [planche.md](planche.md). Les dix sons"
        " sont calculés par un programme : la « bonne réponse » est l'espèce dont les mesures"
        " publiées ont servi au calcul. Réussir cette planche prouve qu'on sait lire une image,"
        " pas qu'on sait reconnaître l'animal en forêt. Dix extraits ne donnent pas de note :"
        " dix bonnes réponses sur dix laissent encore possible plus d'une erreur sur quatre (borne"
        " basse de l'intervalle de Wilson à 95 % : 72 %). Aucune ligne de ce tableau n'est une"
        " étiquette.",
        "",
        "| Extrait | Réponse | Ce qui tranche |",
        "|---|---|---|",
    ]
    lignes += [f"| {numero} | {cas[2]} | {cas[3]} |" for numero, cas, *_ in planche()]
    return "\n".join(lignes) + "\n"


def ecrire_valeurs(sortie: Path) -> None:
    """Chaque nombre dessiné, sa source, et ce qui est supposé."""
    with sortie.open("w", encoding="utf-8", newline="") as h:
        w = csv.writer(h, lineterminator="\n")
        w.writerow(["espece", "grandeur", "moyenne_dessinee", "min", "max", "statut", "source"])
        for f in FICHES.values():
            e, rythme_suppose = f.espece, f.espece.nom == "A. degranvillei"
            w.writerow([e.nom, "frequence_hz", f.frequence_hz, *e.frequence_hz, "publie", e.source])
            w.writerow([e.nom, "note_s", f.note_s, *e.note_s, "publie", e.source])
            w.writerow([e.nom, "silence_s", round(f.silence_s, 3), *e.intervalle_s,
                        "peu sur" if rythme_suppose else "publie", e.source])  # fmt: skip
            if e.grappe:
                w.writerow([e.nom, "notes_par_chant", f.notes, *e.grappe, "publie", e.source])
                w.writerow([e.nom, "silence_entre_chants_s", round(f.entre_chants_s, 2),
                            *e.entre_grappes_s, "publie" if "espedeus" in e.nom
                            else "deduit de la cadence et de la duree", e.source])  # fmt: skip
        for nom, f in FICHES.items():
            inconnue = nom in PENTE_NON_TROUVEE
            w.writerow([f.espece.nom, "montee_hz", f.espece.montee_hz, "", "",
                        "non trouvee, dessinee plate" if inconnue else "publie",
                        "" if inconnue else f.espece.source])  # fmt: skip
        for grandeur, valeurs in STEPHENI.items():
            if grandeur != "moyennes":
                moyenne = STEPHENI["moyennes"][list(STEPHENI).index(grandeur)]
                w.writerow(["A. stepheni", grandeur, moyenne, *valeurs, "publie", "guide [5]"])
        for grandeur, valeurs in GRILLON.items():
            w.writerow(["Paroecanthus podagrosus", grandeur, *valeurs, "publie", "guide [10]"])
        w.writerow(["cigales", "frequence_hz", "", 2700, 6500, "publie", "guide [11]"])
        synthese = {k: HYPOTHESES[k] for k in ("harmonique_db", "creux_pulsation", "attaque_s")}
        for grandeur, valeur in {**SUPPOSE, **synthese, "chant_sur_bruit_db": RSB_DB}.items():
            w.writerow(["toutes", grandeur, valeur, "", "", "suppose", ""])


# --- PDF et commandes -----------------------------------------------------------------------------


def commande_pdf() -> int:
    """guide.md -> guide.pdf par Edge ou Chrome sans fenêtre. Refuse un guide de plus de 2 pages."""
    import markdown
    from pluie import compter_pages

    fixes = [Path(p) / "Microsoft/Edge/Application/msedge.exe"
             for p in ("C:/Program Files (x86)", "C:/Program Files")]  # fmt: skip
    trouves = [shutil.which(n) for n in ("msedge", "google-chrome", "chromium", "chrome")]
    navigateur = next((t for t in [*trouves, *(str(p) for p in fixes if p.exists())] if t), None)
    if navigateur is None:
        print("Ni Edge ni Chrome : le PDF n'est pas refait.")
        return 1
    corps = markdown.markdown((GUIDE / "guide.md").read_text("utf-8"), extensions=["tables"])
    corps = corps.replace("<h2>Les faux amis", '<h2 class="page">Les faux amis')
    # Un lien relatif deviendrait dans le PDF un chemin de ce poste : on n'en garde que le texte.
    corps = re.sub(r'<a href="(?!http)[^"]*">(.*?)</a>', r"\1", corps)
    page = (f'<!doctype html><html lang="fr"><meta charset="utf-8"><base href="{GUIDE.as_uri()}/">'
            f"<title>Reconnaître les grenouilles voisines</title><style>{STYLE}</style>"
            f"{corps}</html>")  # fmt: skip
    dossier = Path(tempfile.mkdtemp(prefix="guide_grenouilles_"))
    try:
        (dossier / "guide.html").write_text(page, encoding="utf-8")
        pdf = dossier / "guide.pdf"
        subprocess.run([navigateur, "--headless", "--disable-gpu", "--no-pdf-header-footer",
                        f"--user-data-dir={dossier / 'profil'}", f"--print-to-pdf={pdf}",
                        (dossier / "guide.html").as_uri()],
                       check=True, timeout=400, capture_output=True)  # fmt: skip
        n = compter_pages(pdf.read_bytes())
        print(f"{n} pages")
        if n != 2:  # à regarder dans rapports/, jamais versionné
            shutil.copyfile(pdf, RACINE / "rapports/swarm-janvier/guide-grenouilles/trop-long.pdf")
            return 1
        shutil.copyfile(pdf, GUIDE / "guide.pdf")
    finally:
        shutil.rmtree(dossier, ignore_errors=True)
    return 0


STYLE = """@page{size:A4;margin:8mm 10mm}body{font:8.5pt/1.24 "Segoe UI",Arial,sans-serif;
color:#1F2933;margin:0}h1{font-size:14.5pt;margin:0 0 2pt}h2{font-size:10.6pt;margin:5pt 0 1pt}
p{margin:2.5pt 0}ul,ol{margin:2pt 0;padding-left:14pt}li{margin:1pt 0}
table{border-collapse:collapse;width:100%;margin:3pt 0;font-size:7.9pt;line-height:1.18}
td,th{border-bottom:.5pt solid #CBD2D9;padding:1.4pt 3pt;text-align:left;vertical-align:top}
th{background:#F0F3F5}img{width:100%;display:block;margin:2pt auto}
code{font-size:7.8pt;background:#F0F3F5;padding:0 2pt}h2.page{break-before:page}
table:last-of-type th:first-child{width:51%}h2,tr,img{break-inside:avoid}"""


def commande_ecouter(usage: str, quoi: str) -> int:
    from pluie import jouer

    if usage == "guide":
        sons = {nom: son for nom, (son, _) in sons_du_guide().items()}
    else:
        sons = {str(numero): son for numero, _, son, _ in planche()}
    if quoi not in sons:
        print(f"« {quoi} » inconnu. Possible : {', '.join(sons)}")
        return 2
    print("Son de synthèse, pas un enregistrement.")
    jouer(0.3 * sons[quoi] / np.abs(sons[quoi]).max(), SR)
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    s = p.add_subparsers(dest="quoi", required=True)
    for nom in ("textes", "images", "pdf", "marges"):
        s.add_parser(nom)
    e = s.add_parser("ecouter")
    e.add_argument("usage", choices=["guide", "planche"])
    e.add_argument("numero", help="numéro de la planche, ou nom du guide (blanci, grillon…)")
    a = p.parse_args(argv)
    if a.quoi == "textes":
        guide = GUIDE / "guide.md"
        guide.write_text(texte_guide(guide.read_text("utf-8")), "utf-8", newline="\n")
        (GUIDE / "reponses.md").write_text(texte_reponses(), "utf-8", newline="\n")
        ecrire_valeurs(GUIDE / "valeurs.csv")
    elif a.quoi == "images":
        figure_guide(list(CINQ), GUIDE / "cinq-especes.png")
        figure_guide(["baeobatrachus", "mitaraka", "stepheni", "grillon", "cigales"],
                     GUIDE / "faux-amis.png")  # fmt: skip
        figure_planche(GUIDE / "planche.png")
    elif a.quoi == "pdf":
        return commande_pdf()
    elif a.quoi == "marges":
        commande_marges()
    else:
        return commande_ecouter(a.usage, a.numero)
    return 0


if __name__ == "__main__":
    sys.exit(main())
