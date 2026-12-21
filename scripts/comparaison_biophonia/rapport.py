"""Page d'analyse du comparatif BlanciNet (Biophonia) contre Blancibird V0 (le nôtre).

Lit le jeu d'analyse (`jeu_analyse.py`), l'encode en tableaux compacts et remplit le template
`page_analyse.html` : un fichier HTML autonome, sans bibliothèque externe, dont les filtres
recalculent tout dans le navigateur. Les chiffres de deux préréglages (« tout » et « le plus
propre ») sont aussi calculés ici, avec scikit-learn et SciPy, sur les mêmes tableaux encodés :
la page les compare aux siens (section « Contrôle »), et le texte « En bref » les cite.

Écrit `<reports>/comparaison_biophonia/comparatif_blancinet_blancibird_v0.html` et
`<reports>/comparaison_biophonia/analyse/chiffres.json`.

    uv run python scripts/comparaison_biophonia/rapport.py
"""

from __future__ import annotations

import base64
import json
import os
import subprocess
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import spearmanr
from sklearn.metrics import average_precision_score, roc_auc_score
from textes import bref, methode, reserves  # à côté de ce script

os.environ.setdefault("KIT_DETECTEUR", "Blanci")  # détecteur du script (n° 228)
from kit.core.config import config_path, default_user_config, load_config
from kit.core.db import connect, model_params
from kit.core.detecteurs import detector_name

ICI = Path(__file__).parent
POSITIFS = ["blanci", "blanci_chorus", "blanci_solo"]
INCERTAINS = ["blanci_uncertain", "edge", "uncertain"]
ORIGINES_PLAN = ["lot1", "test_v1"]
MANQUANT, PORTE = -32768, -32767
SEUIL_BN = 0.5
B_BOOT = 1000

PRESETS = {
    "tout": dict(score="h", et=True, pr=True, vo=True, ss=True, sp=True, nous=True, bio=True,
                 inc="x", qc=True, orig=None),
    "propre": dict(score="h", et=True, pr=True, vo=True, ss=True, sp=False, nous=True, bio=False,
                   inc="x", qc=False, orig=ORIGINES_PLAN),
}  # fmt: skip


def b64(a: np.ndarray) -> str:
    return base64.b64encode(
        np.ascontiguousarray(a).astype(a.dtype.newbyteorder("<")).tobytes()
    ).decode()


def codes(values: pd.Series, first: str = "") -> tuple[np.ndarray, list[str]]:
    """Codes entiers (0 = vide) et leur dictionnaire."""
    vocab = [first] + sorted(v for v in values.dropna().unique() if v != "")
    index = {v: i for i, v in enumerate(vocab)}
    return values.map(lambda v: index.get(v, 0) if isinstance(v, str) else 0).to_numpy(), vocab


def logit_i16(x: pd.Series) -> np.ndarray:
    v = np.round(x.to_numpy(dtype=float) * 100)
    out = np.clip(v, -32000, 32000)
    out[x.to_numpy(dtype=float) <= -1e5] = PORTE
    out[~np.isfinite(x.to_numpy(dtype=float))] = MANQUANT
    return out.astype(np.int16)


def encoder(g: pd.DataFrame, r: pd.DataFrame, sp: pd.DataFrame) -> dict:
    """Tableaux compacts de la page (et des calculs de contrôle)."""
    r = r.reset_index(drop=True)
    sp = sp.reset_index(drop=True)
    rec_idx = pd.Series(np.arange(len(r)), index=r["recording_id"])
    sp_idx = pd.Series(np.arange(1, len(sp) + 1), index=sp["span_id"])
    bn = np.where(g["bn"].notna(), np.round(g["bn"].fillna(0) * 100), 0)
    statut = g["recording_id"].map(r.set_index("recording_id")["statut_bn"])
    bn = np.where(g["bn"].isna() & (statut != "exporte"), 1, bn).astype(np.uint8)
    lab, labels = codes(g["annotation"])
    bio, bio_labels = codes(g["verif_biophonia"])
    fl = (
        (g["entrainement"] == "etiquete").to_numpy() * 1
        + (g["entrainement"] == "presume").to_numpy() * 2
        + g["chevauche_entrainement"].astype("boolean").fillna(False).to_numpy(dtype=bool) * 4
        + g["point_vu"].astype("boolean").fillna(False).to_numpy(dtype=bool) * 8
    ).astype(np.uint8)
    sites = sorted(r["site"].unique())
    points = sorted(r["point"].unique())
    origines = sorted(sp["origine"].unique())
    debut = pd.to_datetime(r["debut_local"])
    w = {
        "rec": g["recording_id"].map(rec_idx).to_numpy().astype(np.uint16),
        "off": np.round(g["offset_s"].to_numpy() / 3).astype(np.uint8),
        "bn": bn,
        "vf": logit_i16(g["v0_final"]),
        "vh": logit_i16(g["v0_hors_point"]),
        "lab": lab.astype(np.uint8),
        "bio": bio.astype(np.uint8),
        "fl": fl,
        "sp": g["span_id"].map(sp_idx).fillna(0).to_numpy().astype(np.uint16),
    }
    page = {
        "w": {k: b64(v) for k, v in w.items()},
        "r": {
            "fichier": r["fichier"].tolist(),
            "site": r["site"].map({s: i for i, s in enumerate(sites)}).tolist(),
            "point": r["point"].map({p: i for i, p in enumerate(points)}).tolist(),
            "qc": r["ecarte_qc"].astype(int).tolist(),
            "minute": (debut.dt.hour * 60 + debut.dt.minute).astype(int).tolist(),
            "debut": debut.dt.strftime("%d/%m/%Y %H:%M").tolist(),
        },
        "s": {"origine": sp["origine"].map({o: i for i, o in enumerate(origines)}).tolist()},
        "labels": labels, "bio_labels": bio_labels, "sites": sites, "points": points,
        "origines": origines, "origines_plan": [o for o in ORIGINES_PLAN if o in origines],
        "pos": POSITIFS, "inc": INCERTAINS,
    }  # fmt: skip
    return w, page


def selection(w: dict, page: dict, p: dict) -> pd.DataFrame:
    """Même sélection que `select()` dans la page, sur les mêmes tableaux encodés."""
    r = page["r"]
    logit = w["vh"] if p["score"] == "h" else w["vf"]
    rec = w["rec"].astype(int)
    keep = logit != MANQUANT
    if not p["qc"]:
        keep &= np.asarray(r["qc"])[rec] == 0
    if not p["ss"]:
        keep &= w["bn"] != 0
    if not p["sp"]:
        keep &= w["bn"] != 1
    for bit, on in ((1, p["et"]), (2, p["pr"]), (4, p["vo"])):
        if not on:
            keep &= (w["fl"] & bit) == 0
    orig_ok = np.array(
        [p["orig"] is None or page["origines"][o] in p["orig"] for o in page["s"]["origine"]]
    )
    sp = w["sp"].astype(int)
    ours = p["nous"] & (w["lab"] > 0) & (sp > 0)
    ours &= np.where(sp > 0, orig_ok[np.maximum(sp - 1, 0)], False)
    theirs = ~ours & p["bio"] & (w["bio"] > 0)
    nous = np.array(page["labels"], dtype=object)[w["lab"]]
    eux = np.array(page["bio_labels"], dtype=object)[w["bio"]]
    lab = np.where(ours, nous, np.where(theirs, eux, None))
    y = np.full(len(lab), -1)
    has = lab != None  # noqa: E711
    y[has] = 0
    y[has & pd.Series(lab).isin(POSITIFS).to_numpy()] = 1
    inc = has & pd.Series(lab).isin(INCERTAINS).to_numpy()
    y[inc] = -2 if p["inc"] == "x" else int(p["inc"])
    v0 = np.where(logit == PORTE, 0.0, 1 / (1 + np.exp(-logit / 100.0)))
    bn = np.where(w["bn"] >= 10, w["bn"] / 100.0, 0.0)
    df = pd.DataFrame({
        "i": np.arange(len(rec)), "v0": v0, "bn": bn, "y": y,
        "src": np.where(ours, 1, np.where(theirs, 2, 0)),
        "sp": sp, "point": np.asarray(r["point"])[rec], "a_score": w["bn"] >= 10,
    })  # fmt: skip
    return df[keep].reset_index(drop=True)


def boot_diff(df: pd.DataFrame, seed: int = 0) -> dict:
    """Écart d'AP V0 − BlanciNet, bootstrap apparié par point d'écoute."""
    rng = np.random.default_rng(seed)
    groups = [g.index.to_numpy() for _, g in df.groupby("point")]
    diffs = []
    for _ in range(B_BOOT):
        idx = np.concatenate([groups[k] for k in rng.integers(0, len(groups), len(groups))])
        y = df["y"].to_numpy()[idx]
        if 0 < y.sum() < len(y):
            diffs.append(
                average_precision_score(y, df["v0"].to_numpy()[idx])
                - average_precision_score(y, df["bn"].to_numpy()[idx])
            )
    d = np.sort(diffs)
    return {"lo": float(np.quantile(d, 0.025)), "hi": float(np.quantile(d, 0.975)),
            "p": float(min(1, 2 * min((d <= 0).mean(), (d >= 0).mean())))}  # fmt: skip


def chiffres(sel: pd.DataFrame) -> tuple[dict, dict]:
    """Chiffres de contrôle (mêmes clés que la page) et chiffres du texte."""
    a = sel[sel["y"] >= 0]
    ex = a[a["src"] == 1].groupby("sp").agg(y=("y", "max"), v0=("v0", "max"), bn=("bn", "max"),
                                             point=("point", "first"))  # fmt: skip
    sc = sel[sel["a_score"]]
    ctrl = {
        "AP V0 fenêtres": average_precision_score(a["y"], a["v0"]),
        "AP BlanciNet fenêtres": average_precision_score(a["y"], a["bn"]),
        "AUC V0 fenêtres": roc_auc_score(a["y"], a["v0"]),
        "AUC BlanciNet fenêtres": roc_auc_score(a["y"], a["bn"]),
        "AP V0 extraits": average_precision_score(ex["y"], ex["v0"]),
        "AP BlanciNet extraits": average_precision_score(ex["y"], ex["bn"]),
        "fenêtres annotées": int(len(a)),
        "positives": int(a["y"].sum()),
        "extraits": int(len(ex)),
        "fenêtres (accord général)": int(len(sel)),
        "ρ BlanciNet ≥ 0,1": float(spearmanr(sc["v0"], sc["bn"]).statistic),
        "ρ avec sous 0,1": float(spearmanr(sel["v0"], sel["bn"]).statistic),
    }
    texte = dict(ctrl)
    texte["boot fenêtres"] = boot_diff(a.reset_index(drop=True))
    texte["boot extraits"] = boot_diff(ex.reset_index(drop=True))
    texte["points"] = int(a["point"].nunique())
    texte["positifs extraits"] = int(ex["y"].sum())
    return {k: float(v) if isinstance(v, float) else v for k, v in ctrl.items()}, texte


def complements(w: dict, page: dict, tv0: float) -> dict:
    """Chiffres de la lecture : V0 en-échantillon, erreurs aux seuils, vérifications seules."""
    out = {}
    for name, p in PRESETS.items():
        f = selection(w, page, dict(p, score="f"))
        f = f[f["y"] >= 0]
        h = selection(w, page, p)
        h = h[h["y"] >= 0]
        pos, neg = h[h["y"] == 1], h[h["y"] == 0]
        out[name] = {
            "AP V0 final fenêtres": float(average_precision_score(f["y"], f["v0"])),
            "positifs BlanciNet sous 0,1": int((pos["bn"] == 0).sum()),
            "positifs V0 sous son seuil": int((pos["v0"] < tv0).sum()),
            "positifs BlanciNet sous 0,5": int((pos["bn"] < SEUIL_BN).sum()),
            "négatifs V0 au-dessus": int((neg["v0"] >= tv0).sum()),
            "négatifs BlanciNet au-dessus": int((neg["bn"] >= SEUIL_BN).sum()),
            "négatifs": int(len(neg)),
        }
    b = selection(w, page, dict(PRESETS["tout"], nous=False))
    b = b[b["y"] >= 0]
    out["biophonia"] = {
        "n": int(len(b)),
        "positives": int(b["y"].sum()),
        "AP V0": float(average_precision_score(b["y"], b["v0"])),
        "AP BlanciNet": float(average_precision_score(b["y"], b["bn"])),
    }
    return out


def commit() -> str:
    try:
        return subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True,
                              text=True, cwd=ICI, check=True).stdout.strip()  # fmt: skip
    except (OSError, subprocess.CalledProcessError):
        return "?"


def fr(x: float, d: int = 2) -> str:
    return f"{x:.{d}f}".replace(".", ",").replace("-", "−")


def main() -> None:
    if (nom := detector_name()).lower() != "blanci":  # X19 de l'audit de portabilité
        raise SystemExit(f"script propre à Blanci (comparaison avec BlanciNet) : refusé pour {nom}")
    cfg = load_config(default_user_config())
    con = connect(config_path(cfg, "db"))
    base = config_path(cfg, "reports") / "comparaison_biophonia"
    src = base / "analyse"
    g = pd.read_parquet(src / "fenetres.parquet")
    r = pd.read_parquet(src / "enregistrements.parquet")
    sp = pd.read_parquet(src / "extraits.parquet")
    w, page = encoder(g, r, sp)

    controle, texte = {}, {}
    for name, p in PRESETS.items():
        controle[name], texte[name] = chiffres(selection(w, page, p))
    params = model_params(con, "birdnet-bacpipe1.3.5:head:v1", kind="head")
    tv0 = 1 / (1 + np.exp(-params["metrics"]["threshold@p0.5"]))
    faits = {
        "plus": complements(w, page, tv0),
        "sans_v0": int(g["v0_final"].isna().sum()),
        "fenetres": int(len(g)),
        "avec_bn": int(g["bn"].notna().sum()),
        "tv0": float(tv0),
    }
    # La lecture (`textes.lecture`) est écrite pour BlanciNet devant hors point, V0 devant en
    # en-échantillon : si l'un des deux change, la réécrire avant de publier.
    p, final = texte["propre"], faits["plus"]["propre"]["AP V0 final fenêtres"]
    if not p["AP V0 fenêtres"] < p["AP BlanciNet fenêtres"] < final:
        raise SystemExit("le sens des écarts a changé : réécrire textes.lecture avant de publier")
    (src / "chiffres.json").write_text(
        json.dumps({"controle": controle, "texte": texte, "faits": faits}, ensure_ascii=False,
                   indent=2), encoding="utf-8")  # fmt: skip

    html = (ICI / "page_analyse.html").read_text(encoding="utf-8")
    remplacements = {
        "__DATE__": date.today().strftime("%d/%m/%Y"),
        "__COMMIT__": commit(),
        "__TV0__": f"{round(tv0, 2):.2f}",
        "__BREF__": bref(texte, faits),
        "__RESERVES__": reserves(texte, faits, g, r),
        "__METHODE__": methode(texte, faits),
        "__DONNEES__": json.dumps(page, ensure_ascii=False, separators=(",", ":")),
        "__CONTROLE__": json.dumps(controle, ensure_ascii=False),
    }
    for k, v in remplacements.items():
        html = html.replace(k, v)
    out = base / "comparatif_blancinet_blancibird_v0.html"
    out.write_text(html, encoding="utf-8")
    print(f"écrit : {out} ({out.stat().st_size / 1e6:.1f} Mo)")
    for name, t in texte.items():
        print(f"[{name}] " + " ; ".join(
            f"{k} {fr(v, 3) if isinstance(v, float) else v}" for k, v in t.items()
            if not isinstance(v, dict)))  # fmt: skip
        for lvl in ("boot fenêtres", "boot extraits"):
            b = t[lvl]
            print(f"   {lvl} : IC [{fr(b['lo'], 3)} ; {fr(b['hi'], 3)}], p {fr(b['p'], 3)}")


if __name__ == "__main__":
    main()
