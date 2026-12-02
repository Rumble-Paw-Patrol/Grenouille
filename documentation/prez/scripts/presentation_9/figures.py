# ruff: noqa: E501
"""Figures de la présentation n° 9 (v2), tirées de `rapports/presentation_9/chiffres.json`.

    uv run python documentation/prez/scripts/presentation_9/chiffres.py
    uv run python documentation/prez/scripts/presentation_9/figures.py

Sortie : `documentation/prez/figures/presentation_9/*.png`, à la taille où `deck.py` les pose
(police de 15 à 18 pt une fois sur la diapo). Couleurs de la charte : vert, bleu, orange pour les
niveaux 1, 2, 3 ; teal et or pour les deux jeux de données, comme la prez 4."""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402

DEPOT = Path(__file__).resolve().parents[4]
K = json.loads((DEPOT / "rapports" / "presentation_9" / "chiffres.json").read_text(encoding="utf-8"))
OUT = DEPOT / "documentation" / "prez" / "figures" / "presentation_9"
OUT.mkdir(parents=True, exist_ok=True)

INK, MUTED, SAGE, PALE = "#1B2A24", "#5B6B63", "#A7BFB2", "#E4EEE8"
TEAL, GOLD, VERT, BLEU, ORANGE, ROUGE = "#2A7F72", "#E9B44C", "#2E8B57", "#3E7CB1", "#D9822B", "#C0492F"
NOM = {"Molokoi": "Molokoï", "Tresor": "Trésor", "PatawaEst": "Patawa Est", "PatawaOuest": "Patawa Ouest"}

plt.rcParams.update({
    "font.family": "Calibri", "font.size": 17, "axes.edgecolor": SAGE, "axes.labelcolor": MUTED,
    "xtick.color": MUTED, "ytick.color": INK, "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": False, "savefig.dpi": 200, "savefig.bbox": "tight", "savefig.pad_inches": 0.05,
})


def fr(x, d=0):
    return f"{x:,.{d}f}".replace(",", " ").replace(".", ",")


def wilson(k, n, z=1.96):
    p = k / n
    c = (p + z * z / (2 * n)) / (1 + z * z / n)
    h = z * ((p * (1 - p) / n + z * z / (4 * n * n)) ** 0.5) / (1 + z * z / n)
    return max(0.0, c - h), min(1.0, c + h)


# ---------------------------------------------------------------- heures par site
sites = sorted(K["par_site"], key=lambda r: r["hours"])
hors_plan = set(K["hors_plan"])
fig, ax = plt.subplots(figsize=(7.4, 4.9))
for i, r in enumerate(sites):
    c = TEAL if r["dataset"] == "2023" else GOLD
    ax.barh(i, r["hours"], color=c, height=0.72, edgecolor="white", linewidth=2)
    note = f"{fr(r['hours'])} h · {r['recorders']} micros" + ("  (hors plan)" if r["site"] in hors_plan else "")
    ax.text(r["hours"] + 12, i, note, va="center", fontsize=14.5, color=MUTED if r["site"] in hors_plan else INK)
ax.set_yticks(range(len(sites)), [NOM.get(r["site"], r["site"]) for r in sites])
ax.set_xlim(0, 1180)
ax.set_xticks([])
ax.spines["bottom"].set_visible(False)
ax.tick_params(axis="y", length=0)
ax.legend(handles=[Patch(color=TEAL, label="2023 · 3 stations suivies un an"),
                   Patch(color=GOLD, label="2026 · relevés d'une semaine")], loc="lower right", frameon=False, fontsize=15)
fig.savefig(OUT / "sites.png")
plt.close(fig)

# ---------------------------------------------------------------- positifs du test par niveau
T = K["test"]["par_niveau"]
niv = [("niveau 1\nmicro neuf", "niveau1", VERT), ("niveau 2\nRNRT", "niveau2", BLEU), ("niveau 3\nstation, l'année", "niveau3", ORANGE)]
fig, ax = plt.subplots(figsize=(6.6, 4.6))
for i, (_nom, k, c) in enumerate(niv):
    v = T[k]["positifs"]
    ax.bar(i, max(v, 0.25), color=c, width=0.6)
    ax.text(i, max(v, 0.25) + 0.6, f"{v}", ha="center", fontsize=26, fontweight="bold", color=INK)
ax.axhline(20, color=INK, ls=(0, (4, 3)), lw=1.5)
ax.text(-0.32, 20.7, "visé : 20 par niveau", ha="left", fontsize=15, color=INK)
ax.set_xticks(range(3), [f"{n}\n{T[k]['n']} écoutés" for n, k, _ in niv])
ax.tick_params(axis="x", length=0, pad=8)
ax.set_yticks([])
ax.spines["left"].set_visible(False)
ax.set_ylim(0, 26)
fig.savefig(OUT / "test_niveaux.png")
plt.close(fig)

# ---------------------------------------------------------------- intervalle du rappel selon le nombre de positifs
cas = [("niveau 1\n3 positifs", 3, 3, VERT), ("niveau 3\n21 positifs", 21, 19, ORANGE), ("objectif\n60 positifs", 60, 54, MUTED)]
fig, ax = plt.subplots(figsize=(6.6, 4.6))
for i, (_nom, n, k, c) in enumerate(cas):
    lo, hi = wilson(k, n)
    ax.plot([i, i], [lo, hi], color=c, lw=10, solid_capstyle="round", alpha=0.9)
    ax.plot(i, k / n, "o", ms=13, color="white", mec=c, mew=3)
    ax.text(i + 0.12, hi + 0.015, f"{fr(lo, 2)} – {fr(hi, 2)}", fontsize=15, color=INK, ha="left")
ax.set_xticks(range(3), [nom for nom, _, _, _ in cas])
ax.tick_params(axis="x", length=0)
ax.set_xlim(-0.4, 2.8)
ax.set_ylim(0.4, 1.05)
ax.set_yticks([0.5, 0.7, 0.9, 1.0], ["0,5", "0,7", "0,9", "1"])
ax.set_ylabel("rappel mesuré et son IC à 95 %")
ax.yaxis.grid(True, color=PALE)
ax.set_axisbelow(True)
fig.savefig(OUT / "ic_rappel.png")
plt.close(fig)

# ---------------------------------------------------------------- positifs des lots par site
L = sorted(K["lots"]["par_site"].items(), key=lambda kv: kv[1]["positifs"] / kv[1]["ecoutes"])
fig, ax = plt.subplots(figsize=(6.4, 4.6))
for i, (_site, v) in enumerate(L):
    p = v["positifs"] / v["ecoutes"]
    ax.barh(i, max(p, 0.004), color=VERT, height=0.66)
    ax.text(p + 0.01, i, f"{fr(100 * p)} %  ({v['positifs']} / {v['ecoutes']})", va="center", fontsize=15, color=INK)
ax.set_yticks(range(len(L)), [NOM.get(s, s) for s, _ in L])
ax.tick_params(axis="y", length=0)
ax.set_xticks([])
ax.spines["bottom"].set_visible(False)
ax.set_xlim(0, 0.62)
fig.savefig(OUT / "lots_sites.png")
plt.close(fig)

print("figures écrites dans", OUT)
