# ruff: noqa: E501
"""Figures de la présentation n° 9 (v2), tirées de `rapports/presentation_9/chiffres.json`.

    uv run python documentation/prez/scripts/presentation_9/chiffres.py
    uv run python documentation/prez/scripts/presentation_9/figures.py

Sortie : `documentation/prez/figures/presentation_9/*.png`, à la taille où `deck.py` les pose
(police de 15 à 18 pt une fois sur la diapo). Couleurs de la charte : vert, bleu, orange pour les
niveaux 1, 2, 3 ; carte site × tranche en un seul vert, du clair (0 %) au foncé (35 % et plus)."""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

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


# ---------------------------------------------------------------- positifs par site et tranche horaire
TR = [("aube", "aube\n5–7 h"), ("pic_matin", "pic matin\n7–9 h"), ("journee", "journée\n9–15 h"),
      ("pic_soir", "pic soir\n15–17 h"), ("soir", "soir\n17–20 h")]
ST = {(r["site"], r["tranche"]): r for r in K["site_tranche"]}
sites_23 = ["Molokoi", "Tresor", "Kaw"]
autres = sorted({r["site"] for r in K["site_tranche"]} - set(sites_23),
                key=lambda s: -sum(ST[(s, t)]["positifs"] for t, _ in TR if (s, t) in ST))
rangs = sites_23 + autres
vmax = 0.35
fig, ax = plt.subplots(figsize=(7.6, 5.0))
for i, site in enumerate(rangs):
    y = i + (0.55 if i >= len(sites_23) else 0)
    tot_k = tot_n = 0
    for j, (t, _) in enumerate(TR):
        r = ST.get((site, t), {"ecoutes": 0, "positifs": 0})
        k, n = r["positifs"], r["ecoutes"]
        tot_k, tot_n = tot_k + k, tot_n + n
        p = k / n if n else 0
        ax.add_patch(plt.Rectangle((j + 0.03, y + 0.04), 0.94, 0.92, color=VERT, alpha=0.06 + 0.9 * min(p, vmax) / vmax, lw=0))
        ax.text(j + 0.5, y + 0.5, f"{k} / {n}", ha="center", va="center", fontsize=15,
                color="white" if p > 0.2 else INK)
    ax.text(5.25, y + 0.5, f"{tot_k} / {tot_n}", ha="left", va="center", fontsize=15, fontweight="bold", color=INK)
    ax.text(-0.12, y + 0.5, NOM.get(site, site), ha="right", va="center", fontsize=16, color=INK)
ax.text(-0.12, -0.35, "2023", ha="right", fontsize=14, color=TEAL, fontweight="bold")
ax.text(-0.12, len(sites_23) + 0.42, "2026", va="center", ha="right", fontsize=14, color=GOLD, fontweight="bold")
for j, (_, lab) in enumerate(TR):
    ax.text(j + 0.5, len(rangs) + 0.75, lab, ha="center", va="top", fontsize=14, color=MUTED)
ax.text(5.25, len(rangs) + 0.75, "total", ha="left", va="top", fontsize=14, color=MUTED, fontweight="bold")
ax.set_xlim(-0.1, 6.0)
ax.set_ylim(len(rangs) + 1.65, -0.5)
ax.axis("off")
fig.savefig(OUT / "site_tranche.png")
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

print("figures écrites dans", OUT)
