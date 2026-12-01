# ruff: noqa: E501
"""Grilles de spectrogrammes de la prez ONF (lecture seule), dans `rapports/presentation_8/`.

    uv run python documentation/prez/scripts/presentation_8/figures_onf.py

Trois grilles de 9 fenêtres de 3 s de la grille BirdNET (pas de 1,5 s), toutes tirées des fenêtres
annotées de `rapports/presentation_7/birdnet_annotees.npz` (extraire_birdnet.py de la prez 7) :

- `meme_fond` : 9 fenêtres positives d'un seul enregistrement (Molokoï, point F, 26/02/2024, celui des
  diapos 3 et 12), sans recouvrement si possible, une ou deux notes isolées ;
- `fonds_varies` : 9 fenêtres positives de 9 points d'écoute différents (une ou deux notes) ;
- `test` : 2 positives et 7 négatives de 9 autres points d'écoute (dont le point TEST-BLANCI, sans
  le chant, un faux ami, de la pluie, une autre grenouille). Chacune reçoit le score d'une tête de
  classification (régression logistique, C = 1, classes équilibrées, signatures normées : celle de
  la prez 7) entraînée sur toutes les fenêtres annotées SAUF celles de ces 9 points : des micros
  jamais entendus. Les 9 fenêtres sont tirées (graine fixe) parmi celles que la tête classe bien
  avec de la marge (score ≥ 0,7 pour une positive, ≤ 0,3 pour une négative) ;
  `selection.json` donne aussi le taux de bonnes réponses sur toutes les fenêtres annotées de ces
  points, pour dire ce que le choix cache.

Notes repérées (triangle doré) : intervalles « blanci » valables de moins de 1 s de
`annotations/intervalles_annotes.csv`. Audio : disque externe (`paths.raw`), piste du corpus du
23/11 (`annotations/corpus_20261123/corpus.csv`). Spectrogramme zoomé sur 3,5-6,5 kHz (la note, 4,4-5,5 kHz, y occupe le tiers de la hauteur ; sur 0-12 kHz elle était écrasée) ; couleurs de la médiane (noir) au 99,9e centile de la bande : le bruit de fond s'assombrit, la note ressort.
"""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd
from scipy.signal import spectrogram
from sklearn.linear_model import LogisticRegression

from blanci.core.audio import load_audio
from blanci.core.config import LOCAL_CONFIG, load_config
from blanci.core.locate import locate

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).resolve().parents[4]
P7 = ROOT / "rapports" / "presentation_7"
ICI = ROOT / "rapports" / "presentation_8"
(ICI / "tuiles").mkdir(parents=True, exist_ok=True)
OR = "#E9B44C"
FMIN, FMAX, W = 3500, 6500, 3.0  # bande affichée : la note d'A. blanci est à 4,4-5,5 kHz
cfg = load_config(LOCAL_CONFIG)
rng = np.random.default_rng(0)

a = np.load(P7 / "birdnet_annotees.npz")
df = pd.DataFrame({k: a[k] for k in ["y", "site", "point", "label", "recording_id", "offset_s"]})
con = sqlite3.connect(f"file:{Path(cfg['paths']['db']).as_posix()}?mode=ro", uri=True)
recs = pd.read_sql_query("SELECT recording_id, path, start_utc FROM recordings", con).set_index("recording_id")
df = df.join(recs, on="recording_id")
piste = pd.read_csv(ROOT / "annotations" / "corpus_20261123" / "corpus.csv", usecols=["recording_id", "piste"]).set_index("recording_id")["piste"]
X = a["X"].astype(np.float32)
X /= np.linalg.norm(X, axis=1, keepdims=True)

iv = pd.read_csv(ROOT / "annotations" / "intervalles_annotes.csv")
iv = iv[(iv.valable == True) & (iv.label == "blanci") & ((iv.end_s - iv.start_s) < 1.0)]  # noqa: E712
tout_iv = pd.read_csv(ROOT / "annotations" / "intervalles_annotes.csv")
blanci_iv = tout_iv[tout_iv.label.isin(["blanci", "blanci_chorus", "blanci_uncertain"])]
NOTES = {p: list(zip(g.start_s, g.end_s, strict=True)) for p, g in iv.groupby("path")}
TOUT_B = {p: list(zip(g.start_s, g.end_s, strict=True)) for p, g in blanci_iv.groupby("path")}


def notes_dans(path, o, marge=0.25):
    """Notes isolées entièrement dans [o + marge, o + 3 − marge] ; None si une note annotée (quelle
    qu'elle soit) chevauche le bord de la fenêtre : la tuile ne montrerait qu'un bout de chant."""
    for s, e in TOUT_B.get(path, []):
        if (s < o + marge < e) or (s < o + W - marge < e):
            return None
    return [(s - o, e - o) for s, e in NOTES.get(path, []) if s >= o + marge and e <= o + W - marge]


def heure_locale(i):
    t = pd.Timestamp(df.start_utc[i]) - pd.Timedelta(hours=3) + pd.Timedelta(seconds=float(df.offset_s[i]))
    return t


MOIS = ["janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc."]
NOM = {"Tresor": "Trésor", "Molokoi": "Molokoï", "PatawaEst": "Patawa Est", "PatawaOuest": "Patawa Ouest", "RNRT": "Trésor (RNRT)"}


def legende(i):
    t = heure_locale(i)
    return f"{NOM.get(df.site[i], df.site[i])} · {t.day} {MOIS[t.month - 1]} {t.year} · {t.hour} h {t.minute:02d}"


_AUDIO: dict = {}


def tuile(i, nom, notes=None):
    path = df.path[i]
    if path not in _AUDIO:
        chemin = locate(path, Path(cfg["paths"]["raw"]), renamed=cfg["audio"]["renamed"])
        if chemin is None:
            raise FileNotFoundError(path)
        _AUDIO[path] = load_audio(chemin, int(piste.get(df.recording_id[i], 0)))
    wav, sr = _AUDIO[path]
    o = float(df.offset_s[i])
    f, t, S = spectrogram(wav[int(o * sr): int((o + W) * sr)], fs=sr, nperseg=1024, noverlap=896)
    S = 10 * np.log10(S + 1e-12)
    g = (f >= FMIN) & (f <= FMAX)
    fig = plt.figure(figsize=(3.0, 1.5), dpi=220)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.pcolormesh(t, f[g] / 1000, S[g], shading="auto", cmap="magma", vmin=np.percentile(S[g], 50), vmax=np.percentile(S[g], 99.9), rasterized=True)
    for s, e in notes or []:
        ax.plot([(s + e) / 2], [5.85], marker="v", ms=9, color=OR, mec="white", mew=1.0)
    ax.set_xlim(0, W)
    ax.set_ylim(FMIN / 1000, FMAX / 1000)
    ax.set_axis_off()
    fig.savefig(ICI / "tuiles" / f"{nom}.png")
    plt.close(fig)


def fiche(i, nom, notes=None, score=None):
    return {"tuile": f"{nom}.png", "legende": legende(i), "site": str(df.site[i]), "point": str(df.point[i]), "label": str(df.label[i]),
            "y": int(df.y[i]), "path": str(df.path[i]), "offset_s": float(df.offset_s[i]), "notes": [[round(s, 2), round(e, 2)] for s, e in notes or []],
            "score": None if score is None else round(float(score), 3)}


OUT: dict = {}
pos = df.y == 1
OUT["positives"] = int(pos.sum())
OUT["points_positifs"] = int(df.point[pos].nunique())
OUT["sites_positifs"] = int(df.site[pos].nunique())
part = df.point[pos].value_counts()
OUT["point_dominant"] = {"point": str(part.index[0]), "fenetres": int(part.iloc[0]), "part": round(float(part.iloc[0] / pos.sum()), 3),
                          "jours": int(df.start_utc[pos & (df.point == part.index[0])].str[:10].nunique())}

# --------------------------------------------------------------- 1. même fond
DOM = "Tresor/TEST-BLANCI"  # le point dominant : sa fenêtre sans chant sert dans le test
# La grille « même fond » prend l'enregistrement de Molokoï des diapos 3 et 12 : ses notes dépassent
# le fond de 30 dB (médiane), contre 15 à 19 dB pour le meilleur enregistrement de TEST-BLANCI,
# illisible une fois réduit à une tuile.
rec_dom = "Projet Phénologie blanci/Troisième relevé_avril 2024/Molokoi 11042024/SM F_SMA14163/Data/SMA14163_20240226_163000.wav"
cand = df[pos & (df.path == rec_dom)]
for ecart in (W, W / 2):  # sans recouvrement si possible, sinon fenêtres voisines de la grille (pas de 1,5 s)
    elus, dernier = [], -9.0
    for i in cand.sort_values("offset_s").index:
        n = notes_dans(rec_dom, df.offset_s[i])
        if n and 1 <= len(n) <= 2 and df.offset_s[i] >= dernier + ecart:
            elus.append((i, n))
            dernier = df.offset_s[i]
    if len(elus) >= 9:
        break
else:
    raise SystemExit(f"même fond : {len(elus)} fenêtres seulement")
OUT["meme_fond_ecart_s"] = ecart
pick = np.linspace(0, len(elus) - 1, 9).round().astype(int)
OUT["meme_fond"] = []
for k, j in enumerate(pick):
    i, n = elus[j]
    tuile(i, f"meme_{k}", n)
    OUT["meme_fond"].append(fiche(i, f"meme_{k}", n))
print("même fond :", rec_dom, [round(df.offset_s[elus[j][0]], 1) for j in pick])

# --------------------------------------------------------------- 2. fonds variés
VARIES = ["Kaw/SMA13599", "Molokoi/SMA14163", "Mataroni/2LA04468", "Tresor/SMA13417", "CDR/2LA04115",
          "Molokoi/SMA14636", "Mataroni/2LA03771", "Kaw/SMA15429", "Tresor/SMA13496"]
OUT["fonds_varies"] = []
for k, pt in enumerate(VARIES):
    cands = []
    for i in df[pos & (df.point == pt)].index:
        n = notes_dans(df.path[i], df.offset_s[i])
        if n and 1 <= len(n) <= 2:
            cands.append((i, n))
    if not cands:
        raise SystemExit(f"fonds variés : rien pour {pt}")
    # une fenêtre au hasard (graine fixe) parmi celles qui ont une ou deux notes entières
    i, n = cands[rng.integers(len(cands))]
    tuile(i, f"varie_{k}", n)
    OUT["fonds_varies"].append(fiche(i, f"varie_{k}", n))
    print("varié :", legende(i))

# --------------------------------------------------------------- 3. le test : micros jamais entendus
TEST_POS = ["Kaw/SMA14079", "Mataroni/2LA04522"]
deja = set(VARIES) | set(TEST_POS) | {DOM}
neg = df[df.y == 0]


def un_point(masque):
    """Le point le plus fourni en fenêtres de `masque`, hors points déjà pris."""
    vc = df.point[masque & ~df.point.isin(deja)].value_counts()
    return str(vc.index[0])


TEST_NEG = {"fond du même micro, sans le chant": DOM}
for lib, m in [("faux ami", df.label == "false_friend"), ("pluie", df.label == "rain"), ("autre amphibien", df.label == "amphibian")]:
    TEST_NEG[lib] = un_point(m & (df.y == 0))
    deja.add(TEST_NEG[lib])
for site in ["RNRT", "PatawaOuest", "CDR"]:
    TEST_NEG[f"fond {site}"] = un_point((df.site == site) & (df.y == 0) & (df.label == "background"))
    deja.add(TEST_NEG[f"fond {site}"])
points_test = set(TEST_POS) | set(TEST_NEG.values())
hors = df.point.isin(points_test).to_numpy()
tete = LogisticRegression(C=1.0, class_weight="balanced", max_iter=3000).fit(X[~hors], df.y.to_numpy()[~hors])
sc = tete.predict_proba(X[hors])[:, 1]
yt = df.y.to_numpy()[hors]
OUT["test_global"] = {"points": sorted(points_test), "fenetres": int(hors.sum()), "positives": int(yt.sum()),
                      "positives_trouvees": round(float((sc[yt == 1] >= 0.5).mean()), 3),
                      "negatives_ecartees": round(float((sc[yt == 0] < 0.5).mean()), 3),
                      "entrainement_fenetres": int((~hors).sum()), "entrainement_positives": int(df.y[~hors].sum())}
for pt in sorted(points_test):
    m = df.point[hors].to_numpy() == pt
    print(f"  {pt:24s} {m.sum():5d} fenêtres, {int(yt[m].sum()):4d} positives, bien classées {((sc[m] >= 0.5) == (yt[m] == 1)).mean():.2f}")
SCORE = pd.Series(sc, index=df.index[hors])
OUT["test"] = []
choix = [("pos", pt, (df.y == 1) & (df.point == pt)) for pt in TEST_POS]
choix += [("neg", pt, (df.y == 0) & (df.point == pt) & (df.label == {"faux ami": "false_friend", "pluie": "rain", "autre amphibien": "amphibian"}.get(lib, "background")))
          for lib, pt in TEST_NEG.items()]
for k, (genre, pt, m) in enumerate(choix):
    idx = [i for i in df.index[m] if (SCORE[i] >= 0.7 if genre == "pos" else SCORE[i] <= 0.3)]  # bien classées, avec de la marge
    if genre == "pos":
        idx = [i for i in idx if (n := notes_dans(df.path[i], df.offset_s[i])) and 1 <= len(n) <= 2]
    if not idx:
        raise SystemExit(f"test : aucune fenêtre bien classée pour {pt}")
    i = idx[rng.integers(len(idx))]
    n = notes_dans(df.path[i], df.offset_s[i]) if genre == "pos" else None
    tuile(i, f"test_{k}", n)  # triangles sur les deux chants
    OUT["test"].append(fiche(i, f"test_{k}", n, SCORE[i]) | {"role": genre, "pourquoi": "" if genre == "pos" else list(TEST_NEG)[k - 2]})
    print("test :", genre, legende(i), round(float(SCORE[i]), 3), df.label[i])

# ordre d'affichage : les 2 positives au milieu de la grille, pas côte à côte
ordre = [2, 3, 0, 4, 5, 6, 7, 1, 8]
OUT["test"] = [OUT["test"][j] for j in ordre]
(ICI / "selection.json").write_text(json.dumps(OUT, ensure_ascii=False, indent=1), encoding="utf-8")
print(json.dumps({k: v for k, v in OUT.items() if k not in ("meme_fond", "fonds_varies", "test")}, ensure_ascii=False, indent=1))

# --------------------------------------------------------------- axes « temps → / aigu ↑ »
# Les deux spectrogrammes de la prez 7 (diapo 3 : figures_v4.py ; diapo de la dilution :
# figures_pna.py), redessinés à l'identique, sauf les noms d'axes, lisibles sans rien connaître
# au spectrogramme.
import matplotlib.patches  # noqa: E402
import matplotlib.ticker  # noqa: E402

REL = "Projet Phénologie blanci/Troisième relevé_avril 2024/Molokoi 11042024/SM F_SMA14163/Data/SMA14163_20240226_163000.wav"
virgule = matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:g}".replace(".", ","))
plt.rcParams.update({"font.family": ["Calibri", "DejaVu Sans"], "font.size": 13, "axes.edgecolor": "#A7BFB2", "xtick.color": "#5B6B63",
                     "ytick.color": "#5B6B63", "axes.labelcolor": "#1B2A24", "axes.spines.top": False, "axes.spines.right": False})
wav, sr = load_audio(locate(REL, Path(cfg["paths"]["raw"]), renamed=cfg["audio"]["renamed"]), 0)
ivh = pd.read_csv(ROOT / "annotations" / "intervalles_annotes.csv")
ivh = ivh[(ivh.valable == True) & (ivh.path == REL) & ivh.label.isin(["blanci", "blanci_chorus"])]  # noqa: E712
X_LAB, Y_LAB = "temps (s)  →", "grave  ←  fréquence (kHz)  →  aigu"


def spectro(ax, t0, t1, fmax, haut):
    f, t, S = spectrogram(wav[int(t0 * sr): int(t1 * sr)], fs=sr, nperseg=1024, noverlap=896)
    S = 10 * np.log10(S + 1e-12)
    g = f <= fmax
    ax.pcolormesh(t, f[g] / 1000, S[g], shading="auto", cmap="magma", vmin=np.percentile(S[g], 20), vmax=np.percentile(S[g], haut), rasterized=True)


def axes(ax, x_lab):
    ax.set_ylabel(Y_LAB, fontsize=14, fontweight="bold")
    ax.set_xlabel(x_lab, fontsize=14, fontweight="bold")
    ax.xaxis.set_major_formatter(virgule)
    for s in ax.spines.values():
        s.set_visible(False)


fig, ax = plt.subplots(figsize=(12.1, 4.7), dpi=170)
spectro(ax, 24.0, 34.0, 12000, 99.7)
n10 = ivh[(ivh.start_s >= 24) & (ivh.end_s <= 34)]
for s_, e_ in zip(n10.start_s - 24, n10.end_s - 24, strict=True):
    ax.plot([(s_ + e_) / 2], [5.95], marker="v", ms=13, color=OR, mec="white", mew=1.2, clip_on=False)
ax.text(0.02, 6.3, "A. blanci", color=OR, fontsize=15, fontweight="bold", va="bottom", style="italic")
axes(ax, X_LAB)
ax.yaxis.label.set_size(12)
fig.tight_layout()
fig.savefig(ICI / "spectro_grand_axes.png", transparent=True)
plt.close(fig)

fig, ax = plt.subplots(figsize=(6.0, 4.4), dpi=200)
spectro(ax, 24.0, 27.0, 15000, 99.8)
for s_, e_ in zip(ivh.start_s, ivh.end_s, strict=True):
    if s_ >= 24.0 and e_ <= 27.0:
        ax.add_patch(matplotlib.patches.Rectangle((s_ - 24 - 0.04, 4.4 - 0.25), e_ - s_ + 0.08, 1.1 + 0.5, fill=False, ec=OR, lw=2.5))
axes(ax, "temps dans la fenêtre (s)  →")
ax.yaxis.label.set_size(12)
fig.tight_layout()
fig.savefig(ICI / "fenetre_spectro_axes.png", transparent=True)
plt.close(fig)
print("axes : spectro_grand_axes.png, fenetre_spectro_axes.png")
