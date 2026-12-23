"""Têtes de CAMPAIGN_HEADS sur une espèce et un encodeur (un fold par site) ; garde aussi les
scores hors-fold (pour l'amorçage d'un site). Usage : bench.py <encoder_id> <ESPECE> <sortie>"""

import os
import sys
import time
from pathlib import Path

import numpy as np

os.environ.setdefault("KIT_DETECTEUR", "Blanci")  # détecteur du script (n° 228)
from prevalence import negatives_par_site

import kit.heads.head as head
from kit.core.config import config_path, load_config, project_path
from kit.core.db import connect
from kit.evaluation.anuraset import (
    CAMPAIGN_HEADS,
    _encoder_windows,
    read_strong_labels,
    read_weak_labels,
    run_anuraset_heads,
)

enc, sp, out = sys.argv[1], sys.argv[2], Path(sys.argv[3])
out.mkdir(parents=True, exist_ok=True)
cfg = load_config(Path(__file__).resolve().parents[1] / "anuraset.yaml")
cfg["regularization"]["R37"]["glmm_grid"] = [0.3, 1.0, 3.0]  # comme le benchmark 01
captured = []
_orig = head.oof_scores
depth = [0]


def spy(inputs, y, groups, **kw):
    depth[0] += 1
    try:
        r = _orig(inputs, y, groups, **kw)
    finally:
        depth[0] -= 1
    if depth[0] == 0:
        captured.append((np.asarray(y), np.asarray(groups), np.asarray(r.values)))
    return r


head.oof_scores = spy
t = time.time()
con = connect(config_path(cfg, "db"))
calls = read_strong_labels(project_path(cfg["anuraset"]["labels"]))
res = run_anuraset_heads(con, cfg, enc, [sp], calls, CAMPAIGN_HEADS)
for k, v in res.items():
    v.to_csv(out / f"{sp}_{k}.csv", index=False)
names = res["table"][res["table"]["level"] == "window"]["head"].tolist()
assert len(names) == len(captured), (len(names), len(captured))
y, g = captured[0][0], captured[0][1]
np.savez_compressed(
    out / f"{sp}_scores.npz",
    y=y,
    site=g,
    heads=np.array(names),
    scores=np.stack([c[2] for c in captured]),
)
# Négatives du site entier, avant le tirage : la précision d'amorçage y est ramenée (X46).
windows, _ = _encoder_windows(con, cfg, enc)
weak = read_weak_labels(cfg["anuraset"].get("weak_labels"))
negatives_par_site(windows, calls, weak, sp).to_csv(out / f"{sp}_negatives.csv", index=False)
(out / f"{sp}_duree_s.txt").write_text(f"{time.time() - t:.0f}")
print("FINI", sp, f"{time.time() - t:.0f} s")
