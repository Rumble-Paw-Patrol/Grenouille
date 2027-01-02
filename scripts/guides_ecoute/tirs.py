"""Images et sons du guide d'écoute des coups de feu (documentation/guides-ecoute/tirs/).

    uv run --no-sync python scripts/guides_ecoute/tirs.py choisir     (10 min, puis 1)
    uv run --no-sync python scripts/guides_ecoute/tirs.py figures     (1 à 2 min)
    uv run --no-sync python scripts/guides_ecoute/tirs.py ecouter E3  (joue un extrait, Windows)
    uv run --no-sync python scripts/guides_ecoute/tirs.py pdf         (2 à 3 min, Edge ou Chrome)

`choisir` applique la règle écrite dans `sources.md` et range les choix dans `sources.csv` ;
`figures` et `ecouter` ne lisent que ce tableau. Les sons sont lus dans `data/external/` (ou
`--donnees`), jamais copiés ni modifiés. Les étiquettes sont celles des auteurs des jeux : personne
ne les a réécoutées ici.
"""

from __future__ import annotations

import argparse
import csv
import io
import re
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.signal import butter, resample_poly, sosfilt, spectrogram

ROOT = Path(__file__).resolve().parents[2]
GUIDE = ROOT / "documentation" / "guides-ecoute" / "tirs"
DONNEES = ROOT / "data" / "external"
CACHE = ROOT / "rapports" / "swarm-janvier" / "guide-tirs" / "mesures.csv"
GRAINE = 20270101
DUREE, AVANT = 4.0, 1.0  # extrait montré : 4 s, à partir d'une seconde avant le moment fort
DUREE_PLANCHE = 2.0  # le plus court fichier de la planche : la durée n'y trahit pas la réponse
BANDE = (50.0, 2000.0)
PLANCHER = (2.0**-15) ** 2 / 12  # bruit de quantification d'un fichier 16 bits
MUET = -70.0  # dBFS : en dessous, rien à montrer
TIRAGE = 300  # au plus tant de fichiers mesurés par famille
CHAMPS = ("code", "titre", "reponse", "chemin", "debut_s", "rapport_db", "regle", "jeu", "licence",
          "auteur", "pluie", "pluie_debut_s", "pluie_ecart_db")  # fmt: skip

BELIZE = "coups_de_feu/belize/x48cwz364j-3"
VIETNAM = "coups_de_feu/vietnam/clipsforzenodo/imagesvietnamunbalanced_clips"
SAVANE = "coups_de_feu/savane"
ESC = "pluie/esc50/ESC-50-master"
JEUX = {  # préfixe du chemin : (nom du jeu, licence)
    BELIZE: ("Belize, Katsis et al. 2022", "CC BY 4.0"),
    VIETNAM: ("Vietnam, Vu et al. 2024", "CC BY 4.0"),
    SAVANE: ("Savane, Wirén et Nordenram 2025", "CC BY 4.0"),
    "coups_de_feu/philippines": ("Philippines, Villame et Guirnaldo 2024", "CC BY 4.0"),
    ESC: ("ESC-50, Piczak 2015", "CC BY-NC 3.0"),
    "pluie/hardrain": ("hardRain, Metcalf et al. 2020", "CC BY 4.0"),
}
REPERE = "<!-- tableau écrit par tirs.py choisir -->"
# Choix de la règle refusés après avoir regardé l'image, avec la raison : le rang suivant est pris.
REFUS = {
    f"{SAVANE}/hunting_rifle_10m/10meters_722_hunting_rifle_from_2096s_to_2098s.wav":
        "le fichier commence après l'attaque : seule la queue du tir s'y trouve",
}
CONTINUS = ("S8", "S9")  # pas d'attaque à montrer par une flèche


# --- Mesure ---------------------------------------------------------------------------------------


def lire(chemin: Path) -> tuple[np.ndarray, int]:
    """Premier canal, sans composante continue."""
    x, sr = sf.read(chemin, dtype="float64", always_2d=True)
    x = x[:, 0]
    return (x - x.mean() if len(x) else x), sr


def db(x: np.ndarray | float) -> np.ndarray:
    return 10 * np.log10(np.maximum(x, PLANCHER))


def energie(x: np.ndarray, sr: int) -> np.ndarray:
    """Énergie de 50 à 2 000 Hz par bloc de 5 ms ; filtre causal, qui n'avance pas l'attaque."""
    y = sosfilt(butter(4, BANDE, "bandpass", fs=sr, output="sos"), x)
    n = round(0.005 * sr)
    return (y[: len(y) // n * n].reshape(-1, n) ** 2).mean(axis=1)


def mesurer(x: np.ndarray, sr: int) -> tuple[float, float, float]:
    """(moment fort en s, niveau des 20 ms les plus fortes au-dessus du fond médian, RMS) en dB."""
    if len(x) < 0.1 * sr:
        return 0.0, 0.0, -999.0
    e = energie(x, sr)
    court = np.convolve(e, np.ones(4) / 4, "valid")
    i = int(court.argmax())
    return i * 0.005, float(db(court[i]) - db(np.median(e))), float(db((x**2).mean()))


def montree(code: str) -> float:
    """Durée montrée et jouée : la même pour les dix extraits de la planche."""
    return DUREE_PLANCHE if code.startswith("E") else DUREE


def debut(fort: float, duree: float, vue: float = DUREE) -> float:
    """Début de l'extrait montré, sans sortir du fichier."""
    return round(max(0.0, min(fort - AVANT, duree - vue)), 3)


def rang(valeurs: list[float], quantile: float) -> list[int]:
    """Indices du plus proche au plus éloigné du rang demandé (0 : le plus faible)."""
    ordre = sorted(range(len(valeurs)), key=lambda i: (valeurs[i], i))
    vise = quantile * (len(ordre) - 1)
    places = sorted(range(len(ordre)), key=lambda r: (abs(r - vise), r))
    return [ordre[r] for r in places]


class Mesures:
    """Mesures gardées d'un passage à l'autre : relire 1 500 fichiers prend des minutes."""

    def __init__(self, donnees: Path, cache: Path):
        self.donnees, self.cache, self.lignes = donnees, cache, {}
        if cache.exists():
            with cache.open(encoding="utf-8", newline="") as f:
                self.lignes = {r[0]: tuple(map(float, r[1:])) for r in csv.reader(f)}

    def __call__(self, chemin: str) -> tuple[float, float, float, float]:
        if chemin not in self.lignes:
            try:
                x, sr = lire(self.donnees / chemin)
                self.lignes[chemin] = (*mesurer(x, sr), len(x) / sr)
            except sf.LibsndfileError:  # deux fonds du Belize sont vides dès la source
                self.lignes[chemin] = (0.0, 0.0, -999.0, 0.0)
            if len(self.lignes) % 50 == 0:
                self.ecrire()
        return self.lignes[chemin]

    def ecrire(self) -> None:
        self.cache.parent.mkdir(parents=True, exist_ok=True)
        with self.cache.open("w", encoding="utf-8", newline="") as f:
            csv.writer(f).writerows([k, *v] for k, v in self.lignes.items())


# --- Choix ----------------------------------------------------------------------------------------


def fichiers(donnees: Path, *dossiers: str) -> list[str]:
    """WAV de ces dossiers, triés, tirés au hasard (graine fixe) au-delà de TIRAGE."""
    noms = sorted(f"{d}/{p.name}" for d in dossiers for p in (donnees / d).iterdir()
                  if p.suffix.lower() == ".wav")  # fmt: skip
    if len(noms) > TIRAGE:
        noms = sorted(np.random.default_rng(GRAINE).choice(noms, TIRAGE, replace=False).tolist())
    return noms


def esc(donnees: Path, classe: str) -> list[str]:
    with (donnees / ESC / "meta" / "esc50.csv").open(encoding="utf-8", newline="") as f:
        return sorted(f"{ESC}/audio/{r['filename']}" for r in csv.DictReader(f)
                      if r["category"] == classe)  # fmt: skip


def groupe(chemin: str) -> str:
    """Ce qui relie deux fichiers : jour, enregistrement, séance ou son d'origine."""
    nom = Path(chemin).stem
    if chemin.startswith(BELIZE):
        return f"belize {datetime.fromtimestamp(int(nom[:8], 16), UTC):%Y-%m-%d}"
    if chemin.startswith(VIETNAM):
        return "vietnam " + "_".join(nom.split("_")[1:3])
    if chemin.startswith(ESC):
        return "esc " + nom.split("-")[1]
    if chemin.startswith(SAVANE):
        dossier = chemin.split("/")[2]
        if dossier == "storm":
            return "savane " + nom.split("_")[0]
        # Mêmes tirs captés à 10 et 50 m, puis à 150 et 350 m (scripts/signal_tirs/RAPPORT.md).
        arme, metres = re.fullmatch(r"(\D+?)_?(\d+)m", dossier).groups()
        return f"savane {arme} {'près' if int(metres) <= 50 else 'loin'}"
    return chemin


def provenance(donnees: Path, chemin: str) -> dict[str, str]:
    jeu, licence = next(v for k, v in JEUX.items() if chemin.startswith(k))
    auteur = ""
    if chemin.startswith(ESC):  # chaque clip a son auteur Freesound et sa propre licence
        cle = f"[{Path(chemin).stem.rsplit('-', 1)[0]}.ogg]"  # sans le numéro de classe
        texte = (donnees / ESC / "LICENSE").read_text(encoding="utf-8")
        ligne = next(li for li in texte.splitlines() if cle in li)
        adresse, nom, propre = re.search(r"\((http\S+)\) by (.+) \[(.+?)\]", ligne).groups()
        auteur = f"{nom}, Freesound n° {adresse.rstrip('/').split('/')[-1]}, {propre}"
    return {"jeu": jeu, "licence": licence, "auteur": auteur}


def nette(m: tuple[float, float, float, float]) -> bool:
    return m[2] > MUET


def entiere(m: tuple[float, float, float, float]) -> bool:
    """Un tir se montre avec 0,2 s avant et 0,8 s après : l'attaque et la queue sont visibles."""
    return nette(m) and 0.2 <= m[0] <= m[3] - 0.8


def choisir(donnees: Path, cache: Path) -> list[dict]:
    mesure, choix, pris = Mesures(donnees, cache), [], set()

    def prendre(code: str, titre: str, reponse: str, noms: list[str], quantile: float | None,
                permis: Callable = nette, neuf: bool = True) -> dict:  # fmt: skip
        """`quantile` : rang visé ; None : au hasard. `neuf` : rien d'un groupe déjà montré."""
        bons = [n for n in noms if permis(mesure(n))]
        if quantile is None:
            graine = [GRAINE, int(code[1:])]
            ordre = np.random.default_rng(graine).permutation(len(bons)).tolist()
            regle = f"au hasard parmi {len(bons)}"
        else:
            ordre = rang([mesure(n)[1] for n in bons], quantile)
            regle = f"rang {quantile:.0%} parmi {len(bons)}".replace("%", " %")
        nom = next(bons[i] for i in ordre if bons[i] not in REFUS
                   and not (neuf and groupe(bons[i]) in pris))  # fmt: skip
        fort, rapport, _, duree = mesure(nom)
        ligne = dict.fromkeys(CHAMPS, "") | provenance(donnees, nom) | {
            "code": code, "titre": titre, "reponse": reponse, "chemin": nom,
            "debut_s": debut(fort, duree, montree(code)), "rapport_db": round(rapport, 1),
            "regle": regle,
        }  # fmt: skip
        choix.append(ligne)
        pris.add(groupe(nom))
        mesure.ecrire()
        print(code, regle, nom, ligne["rapport_db"], flush=True)
        return ligne

    tirs_belize = fichiers(donnees, f"{BELIZE}/Training data/Gunshot",
                           f"{BELIZE}/Validation data/Gunshot")  # fmt: skip
    tirs_vietnam = fichiers(donnees, *(f"{VIETNAM}/{p}/gunshot"
                                       for p in ("train", "valid", "test")))
    fonds_belize = fichiers(donnees, f"{BELIZE}/Validation data/Background")
    orages = fichiers(donnees, f"{SAVANE}/storm")
    petards = fichiers(donnees, "coups_de_feu/philippines/firecracker")
    tir, autre = "coup de feu", "autre son"

    for i, m in enumerate((10, 50, 150, 350), 1):
        noms = fichiers(donnees, f"{SAVANE}/shotgun{m}m")
        prendre(f"T{i}", f"{m} m", tir, noms, 0.5, entiere, neuf=False)
    foret = prendre("T5", "Vietnam, moyen", tir, tirs_vietnam, 0.5, entiere)
    for code, nom, q in (("T6", "fort", 0.9), ("T7", "moyen", 0.5), ("T8", "faible", 0.1)):
        prendre(code, f"Belize, {nom}", tir, tirs_belize, q, entiere)

    averses = [n for n in fichiers(donnees, "pluie/hardrain/Brazil/Test Data")
               if "clear" not in n.lower()]  # fmt: skip
    averses = [n for n in averses if nette(mesure(n))]
    averse = averses[rang([mesure(n)[2] for n in averses], 0.5)[0]]
    for i, ecart in enumerate((20, 10, 0), 1):
        choix.append(foret | {
            "code": f"P{i}", "titre": f"tir à {ecart} dB au-dessus de la pluie", "pluie": averse,
            "pluie_debut_s": 0.0, "pluie_ecart_db": ecart, "regle": "montage : T5 et une averse",
        })  # fmt: skip

    for code, nom, noms, q in (
        ("S1", "tonnerre", esc(donnees, "thunderstorm"), 0.5),
        ("S2", "orage et pluie", orages, 0.9),
        ("S3", "Belize, classé sans tir", fonds_belize, 0.9),
        ("S4", "pétards", petards, 0.5),
        ("S5", "feu d'artifice", esc(donnees, "fireworks"), 0.5),
        ("S6", "coups sur du bois", esc(donnees, "door_wood_knock"), 0.5),
        ("S7", "gouttes", esc(donnees, "water_drops"), 0.5),
        ("S8", "moteur", esc(donnees, "engine"), 0.5),
        ("S9", "hélicoptère", esc(donnees, "helicopter"), 0.5),
    ):
        prendre(code, nom, autre, noms, q)

    # Planche : dix familles fixées d'avance, un fichier au hasard dans chacune, ordre tiré au sort.
    faibles = [n for n in tirs_belize if entiere(mesure(n))]
    faibles = [faibles[i] for i in rang([mesure(n)[1] for n in faibles], 0.0)]
    familles = [
        ("carabine à 10 m (savane)", tir, fichiers(donnees, f"{SAVANE}/hunting_rifle_10m"),
         entiere),
        ("carabine à 150 m (savane)", tir, fichiers(donnees, f"{SAVANE}/hunting_rifle_150m"),
         entiere),
        ("tir en forêt (Vietnam)", tir, tirs_vietnam, entiere),
        ("tir en forêt (Belize)", tir, tirs_belize, entiere),
        ("tir faible en forêt (Belize)", tir, faibles[: len(faibles) // 4], entiere),
        ("classé sans tir (Belize)", autre, fonds_belize, nette),
        ("orage (ESC-50)", autre, esc(donnees, "thunderstorm"), nette),
        ("feu d'artifice (ESC-50)", autre, esc(donnees, "fireworks"), nette),
        ("coups sur du bois (ESC-50)", autre, esc(donnees, "door_wood_knock"), nette),
        ("gouttes (ESC-50)", autre, esc(donnees, "water_drops"), nette),
    ]  # fmt: skip
    for place, i in enumerate(np.random.default_rng(GRAINE).permutation(len(familles)), 1):
        titre, reponse, noms, permis = familles[i]
        prendre(f"E{place}", titre, reponse, noms, None, permis)
    return choix


def lire_choix() -> dict[str, dict]:
    with (GUIDE / "sources.csv").open(encoding="utf-8", newline="") as f:
        return {r["code"]: r for r in csv.DictReader(f)}


def ecrire_choix(choix: list[dict]) -> None:
    with (GUIDE / "sources.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, CHAMPS, lineterminator="\n")
        w.writeheader()
        w.writerows(choix)


def ecrire_tableaux() -> None:
    """Recopie `sources.csv` dans les pages, entre deux repères ; la planche va aux réponses."""
    lignes = lire_choix().values()
    for page, planche in (("sources.md", False), ("reponses.md", True)):
        corps = ["| Extrait | Contenu, selon les auteurs | Fichier, sous `data/external/` | "
                 "Début montré | Au-dessus du fond | Choix | Source et licence |", "|" + "---|" * 7]
        for r in lignes:
            if r["code"].startswith("E") != planche:
                continue
            pluie = f" ; pluie : `{r['pluie']}`, hardRain, CC BY 4.0" if r["pluie"] else ""
            auteur = f" ; {r['auteur']}" if r["auteur"] else ""
            debut_s, rapport = (str(r[c]).replace(".", ",") for c in ("debut_s", "rapport_db"))
            corps.append(f"| {r['code']} | {r['titre']} | `{r['chemin']}`{pluie} | {debut_s} s | "
                         f"{rapport} dB | {r['regle']} | {r['jeu']}, {r['licence']}{auteur} |")
        avant, _, reste = (GUIDE / page).read_text(encoding="utf-8").partition(REPERE)
        apres = reste.partition(REPERE)[2]
        texte = avant + REPERE + "\n\n" + "\n".join(corps) + "\n\n" + REPERE + apres
        (GUIDE / page).write_text(texte, encoding="utf-8", newline="\n")


# --- Extrait --------------------------------------------------------------------------------------


def meler(tir: np.ndarray, pluie: np.ndarray, sr: int, ecart: float) -> np.ndarray:
    """Ajoute la pluie : les 20 ms fortes du tir la dépassent de `ecart` dB, de 50 à 2 000 Hz."""
    pic = np.convolve(energie(tir, sr), np.ones(4) / 4, "valid").max()
    gain = np.sqrt(pic / energie(pluie, sr).mean() / 10 ** (ecart / 10))
    return tir + gain * pluie[: len(tir)]


def extrait(ligne: dict, donnees: Path) -> tuple[np.ndarray, int]:
    x, sr = lire(donnees / ligne["chemin"])
    d = round(float(ligne["debut_s"]) * sr)
    x = x[d : d + round(montree(ligne["code"]) * sr)]
    if ligne["pluie"]:
        y, sy = lire(donnees / ligne["pluie"])
        y = resample_poly(y, sr, sy)[round(float(ligne["pluie_debut_s"]) * sr) :]
        x = meler(x, y, sr, float(ligne["pluie_ecart_db"]))
    return x, sr


def en_wav(x: np.ndarray, sr: int) -> bytes:
    """WAV 16 bits en mémoire, ramené au même maximum : un tir proche n'agresse pas l'oreille."""
    tampon = io.BytesIO()
    sf.write(tampon, 0.5 * x / max(np.abs(x).max(), 1e-9), sr, format="WAV", subtype="PCM_16")
    return tampon.getvalue()


def ecouter(code: str, donnees: Path) -> None:
    """Joue un extrait sans rien afficher qui donne la réponse."""
    lignes = lire_choix()
    if code.upper() not in lignes:
        raise SystemExit(f"{code} : code inconnu (T1 à T8, P1 à P3, S1 à S9, E1 à E10).")
    code = code.upper()
    try:
        import winsound
    except ImportError:
        raise SystemExit("Lecture directe : Windows seulement.") from None
    try:
        son = en_wav(*extrait(lignes[code], donnees))
    except (sf.LibsndfileError, OSError):  # leur message montre le chemin, donc la réponse
        raise SystemExit(f"{code} : son introuvable ou illisible. Branchez le disque des jeux "
                         "publics, ou donnez leur dossier avec --donnees.") from None
    print(f"{code} : lecture, {montree(code):.0f} secondes au plus.")
    winsound.PlaySound(son, winsound.SND_MEMORY)


# --- Figures --------------------------------------------------------------------------------------

ENCRE, GRIS = "#1F2933", "#52606D"
HAUT, DYNAMIQUE = 8.0, 50.0  # kHz, dB


def image(x: np.ndarray, sr: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Temps (s), fréquences (kHz), niveau (dB sous le maximum de l'extrait) ; trames de 16 ms."""
    n = round(0.016 * sr)
    f, t, p = spectrogram(x, fs=sr, nperseg=n, noverlap=n - round(0.004 * sr), nfft=4 * n)
    garde = f <= HAUT * 1000
    p = 10 * np.log10(np.maximum(p[garde], 1e-20))
    return t, f[garde] / 1000, p - p.max()


def panneau(ax, x: np.ndarray, sr: int, duree: float, fleche: bool) -> object:
    t, f, p = image(x, sr)
    trace = ax.pcolormesh(t, f, p, cmap="gray_r", vmin=-DYNAMIQUE, vmax=0, shading="nearest",
                          rasterized=True)  # fmt: skip
    hachure = {"facecolor": "#EEF1F4", "edgecolor": "#AAB4BF", "hatch": "////", "linewidth": 0}
    if sr / 2000 < HAUT:
        ax.axhspan(sr / 2000, HAUT, **hachure)
        ax.text(duree / 2, (sr / 2000 + HAUT) / 2, "non enregistré", ha="center", va="center",
                fontsize=7, color=GRIS, backgroundcolor="white")  # fmt: skip
    if len(x) / sr < duree - 0.05:
        ax.axvspan(len(x) / sr, duree, **hachure)
    if fleche:
        fort = mesurer(x, sr)[0]
        ax.annotate("", (fort, HAUT), (fort, HAUT * 1.11), annotation_clip=False,
                    arrowprops={"arrowstyle": "-|>", "color": "#C2571A", "lw": 1.5})  # fmt: skip
    ax.set(xlim=(0, duree), ylim=(0, HAUT), yticks=(0, 2, 4, 6, 8),
           xticks=np.arange(0, duree + 0.1, 1))  # fmt: skip
    ax.tick_params(length=2, labelsize=7, colors=GRIS)
    return trace


def figure(nom: str, rangees: list[list[str]], donnees: Path, titres: bool = True,
           fleche: bool = True, hauteur: float = 1.45) -> None:  # fmt: skip
    """Une rangée par liste de codes ; une seconde a partout la même largeur dans la figure."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    lignes = lire_choix()
    durees = [[2.0 if lignes[c]["chemin"].startswith(SAVANE) and "storm" not in lignes[c]["chemin"]
               else montree(c) for c in r] for r in rangees]  # fmt: skip
    fig = plt.figure(figsize=(7.3, hauteur * len(rangees) + 0.35), layout="constrained")
    fig.get_layout_engine().set(w_pad=0.03, h_pad=0.05)
    axes = []
    for sous, codes, largeurs in zip(
        np.atleast_1d(fig.subfigures(len(rangees), 1)), rangees, durees, strict=True
    ):
        cases = np.atleast_1d(sous.subplots(1, len(codes), width_ratios=largeurs))
        for i, (ax, code, duree) in enumerate(zip(cases, codes, largeurs, strict=True)):
            trace = panneau(ax, *extrait(lignes[code], donnees), duree,
                            fleche and code not in CONTINUS)
            titre = f"{code}  {lignes[code]['titre']}" if titres else code
            ax.set_title(titre, fontsize=8, color=ENCRE, loc="left", pad=11 if fleche else 4)
            ax.set_xlabel("secondes", fontsize=7, color=GRIS, labelpad=1)
            if i:
                ax.set_yticklabels([])
            else:
                ax.set_ylabel("fréquence (kHz)", fontsize=7, color=GRIS)
        barre = sous.colorbar(trace, ax=list(cases), pad=0.01, aspect=14, ticks=(0, -25, -50))
        barre.set_label("dB sous le maximum", fontsize=7, color=GRIS)
        barre.ax.tick_params(labelsize=7, colors=GRIS, length=2)
        axes += list(cases)
    fig.savefig(GUIDE / nom, dpi=200)
    plt.close(fig)


def figures(donnees: Path) -> None:
    figure("tirs.png", [["T1", "T2", "T3", "T4", "T5"], ["T6", "T7", "T8"]], donnees)
    figure("pluie.png", [["P1", "P2", "P3"]], donnees)
    figure("sosies.png", [[f"S{i + j}" for j in range(3)] for i in (1, 4, 7)], donnees,
           hauteur=1.36)  # fmt: skip
    planche = [["E1", "E2"], ["E3", "E4"], ["E5", "E6"], ["E7", "E8"], ["E9", "E10"]]
    figure("planche.png", planche, donnees, titres=False, fleche=False, hauteur=1.32)


# --- PDF ------------------------------------------------------------------------------------------

STYLE = """@page { size: A4; margin: 9mm 13mm }
body { font: 9pt/1.27 "Segoe UI", Arial, sans-serif; color: #1F2933 }
h1 { font-size: 15pt; margin: 0 0 4pt } h2 { font-size: 11pt; margin: 7pt 0 2pt }
p, ul, ol { margin: 2pt 0 } h2 { break-after: avoid }
tr, img { break-inside: avoid } ul, ol { padding-left: 16pt } img { width: 100%; display: block }
table { border-collapse: collapse; width: 100%; margin: 3pt 0 }
td, th { border: 0.5pt solid #AAB4BF; padding: 1.5pt 4pt; text-align: left; vertical-align: top;
  font-size: 8.5pt }
td:last-child { white-space: nowrap }
code { font-family: Consolas, monospace; font-size: 8.5pt } a { color: inherit }"""


def navigateur() -> str:
    """Edge ou Chrome, seuls imprimeurs de PDF présents sans rien installer."""
    places = [Path(b) / s for b in ("C:/Program Files (x86)", "C:/Program Files")
              for s in ("Microsoft/Edge/Application/msedge.exe",
                        "Google/Chrome/Application/chrome.exe")]  # fmt: skip
    trouve = next((str(p) for p in places if p.exists()), None)
    trouve = trouve or next(filter(None, map(shutil.which, ("google-chrome", "chromium"))), None)
    if not trouve:
        raise SystemExit("Il faut Edge ou Chrome pour fabriquer le PDF.")
    return trouve


def nombre_de_pages(pdf: bytes) -> int:
    return len(re.findall(rb"/Type\s*/Page\b", pdf))


def imprimer(texte: Path, sortie: Path) -> int:
    """Met un fichier Markdown en PDF A4 ; rend le nombre de pages."""
    from markdown_it import MarkdownIt

    corps = MarkdownIt().enable("table").render(texte.read_text(encoding="utf-8"))
    corps = re.sub(r"</?a\b[^>]*>", "", corps)  # un lien graverait le chemin du poste dans le PDF
    corps = re.sub(r" (?=[:;?!»])|(?<=«) ", "\N{NO-BREAK SPACE}", corps)
    html = (f'<!DOCTYPE html><html lang="fr"><head><meta charset="utf-8"><base '
            f'href="{texte.parent.as_uri()}/"><style>{STYLE}</style></head><body>{corps}</body>'
            "</html>")  # fmt: skip
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        page, brut = Path(d) / "page.html", Path(d) / "page.pdf"
        page.write_text(html, encoding="utf-8")
        subprocess.run([navigateur(), "--headless", "--disable-gpu", "--no-pdf-header-footer",
                        f"--user-data-dir={d}/profil", "--allow-file-access-from-files",
                        f"--print-to-pdf={brut}", page.as_uri()],
                       check=True, capture_output=True, timeout=300)  # fmt: skip
        contenu = brut.read_bytes()
    sortie.write_bytes(contenu)
    return nombre_de_pages(contenu)


def main(args: list[str] | None = None) -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("etape", choices=("choisir", "figures", "ecouter", "pdf"))
    p.add_argument("code", nargs="?", help="extrait à écouter, par exemple E3")
    p.add_argument("--donnees", type=Path, default=DONNEES, help="dossier des jeux publics")
    a = p.parse_args(args)
    if a.etape == "choisir":
        ecrire_choix(choisir(a.donnees, CACHE))
        ecrire_tableaux()
    elif a.etape == "figures":
        figures(a.donnees)
    elif a.etape == "ecouter":
        if not a.code:
            p.error("quel extrait ? Par exemple : ecouter E3")
        ecouter(a.code, a.donnees)
    else:
        for nom in ("guide", "planche"):
            print(nom, imprimer(GUIDE / f"{nom}.md", GUIDE / f"{nom}.pdf"), "page(s)")


if __name__ == "__main__":
    main()
