"""Étape 1 : données des trois projets et classe de Perch 2.0, sans rien apprendre.

    uv run --no-sync python scripts/tete_partant_de_perch/tete_perch_donnees.py --projet Gunshot

Relit les fenêtres, embeddings et logits déjà extraits par scripts/banc_projets/ (lecture seule),
remplace les 87 tirs du Vietnam par leur version recoupée à 3 s (scripts/signal_tirs/ : sans cela
la durée du fichier trahit la classe) et extrait de Perch les prototypes de la classe cible.

Contrôle écrit dans `controle_<Projet>.json` : sur quelques sons relus, l'embedding et le logit
recalculés (jetons puis tête à prototypes) doivent redonner le stock. Aucune étiquette n'y sert.
"""

from __future__ import annotations

import argparse
import json
import os
import sqlite3
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
SORTIE = Path(
    os.environ.get("TETE_PERCH_SORTIE")  # pour refaire une étape sans toucher aux résultats rangés
    or ROOT / "rapports" / "swarm-janvier" / "tete-partant-de-perch"  # non versionné
)
SIGNAL_TIRS = ROOT / "rapports" / "swarm-janvier" / "signal-tirs"
CONTROLES = 24  # sons relus par projet

os.environ.setdefault("KIT_DETECTEUR", "Gunshot")
for d in ("", "scripts/banc_projets", "scripts/encodage", "scripts/injection_fond_guyane"):
    if str(ROOT / d) not in sys.path:
        sys.path.append(str(ROOT / d))

import projets as P  # noqa: E402

ATELES = ["Ateles paniscus", "Ateles belzebuth", "Ateles chamek", "Ateles fusciceps",
          "Ateles geoffroyi", "Ateles marginatus"]  # fmt: skip
CLASSES = {"Gunshot": ["Gunshot_and_gunfire"], "Rain": ["Rain"], "Kwata": ATELES}


def tete_de_perch(projet: str, sortie: Path = SORTIE):
    """Tête à prototypes réduite aux classes du projet, et graphe coupé aux jetons. Tout est gardé
    sous `sortie` : le cache des autres scripts n'est ni lu ni écrit."""
    import logits_perch_v2 as L

    from kit.core.config import weights_dir

    onnx = weights_dir(P.configuration(projet)) / "bacpipe/perch_v2/perch_v2_no_dft.onnx"
    noms = [c for cs in CLASSES.values() for c in cs]  # une seule tête pour les trois projets
    coupe, tete = L.preparer_modele(onnx, sortie / "perch", noms)
    ici = [noms.index(c) for c in CLASSES[projet]]
    colonnes = [c * L.N_PROTOS + k for c in ici for k in range(L.N_PROTOS)]
    return coupe, L.Tete(
        CLASSES[projet], tete.protos[:, colonnes], tete.poids[ici], tete.biais[ici]
    )


def classe_sur_moyenne(tete, X: np.ndarray) -> np.ndarray:
    """La classe de Perch appliquée à l'embedding moyen au lieu des 64 jetons : le stock ne garde
    que la moyenne. Linéaire en l'embedding normé ; la plus haute si plusieurs classes."""
    X = np.asarray(X, dtype=np.float32)
    X = X / (np.linalg.norm(X, axis=1, keepdims=True) + 1e-5)
    s = (X @ tete.protos).reshape(len(X), len(tete.noms), -1)
    return ((s * tete.poids).sum(-1) + tete.biais).max(axis=1)


def recouper_vietnam(
    f: pd.DataFrame, X: np.ndarray, z: np.ndarray, source: Path = SIGNAL_TIRS
) -> tuple[pd.DataFrame, np.ndarray, np.ndarray]:
    """Une seule fenêtre, recalculée sur 3 s, pour chaque tir du Vietnam."""
    t = pd.read_parquet(source / "fichiers.parquet")
    tirs = t[(t["jeu"] == "vietnam") & (t["y"] == 1)]["recording_id"].to_numpy()
    n = len(tirs)
    lus = np.load(source / "vietnam_recoupe.npz")
    Xn, zn = lus["X"][:n], lus["z"][:n]
    attendu = pd.read_parquet(source / "logit.parquet").set_index("recording_id")["logit"]
    if not np.allclose(attendu.loc[tirs], zn, atol=1e-6):
        raise ValueError("vietnam_recoupe.npz n'est pas dans l'ordre de fichiers.parquet")
    cible = ((f["jeu"] == "vietnam") & (f["y"] == 1)).to_numpy()
    if set(f.loc[cible, "recording_id"]) != set(tirs):
        raise ValueError("les tirs du Vietnam ne sont pas ceux de l'étude signal-tirs")
    premieres = f[cible].drop_duplicates("recording_id").set_index("recording_id").loc[tirs]
    f2 = pd.concat([f[~cible], premieres.reset_index()[f.columns]], ignore_index=True)
    return f2, np.vstack([X[~cible], Xn]), np.concatenate([z[~cible], zn])


def charger(projet: str) -> tuple[pd.DataFrame, np.ndarray, np.ndarray, pd.DataFrame]:
    """(fenêtres, embeddings en 32 bits, logit de Perch par fenêtre, fichiers)."""
    f, X = P.charger(projet, P.PERCH)
    lg = pd.read_parquet(P.dossier(projet) / "donnees" / "logits.parquet")
    if not (lg["window_id"].to_numpy() == f["window_id"].to_numpy()).all():
        raise ValueError(f"{projet} : logits et fenêtres dans un ordre différent")
    z = lg[P.REFERENCES[projet]].to_numpy(dtype=np.float64)
    X = np.asarray(X, dtype=np.float32)
    if projet == "Gunshot":
        f, X, z = recouper_vietnam(f, X, z)
    return f, X, z, P.fichiers(projet)


def controler(projet: str) -> dict:
    """Relit `CONTROLES` sons tirés au hasard et compare au stock."""
    import logits_perch_v2 as L

    from kit.core.audio import cut_windows, load_audio, resample
    from kit.core.config import config_path

    cfg = P.configuration(projet)
    coupe, tete = tete_de_perch(projet)
    f, X, z, _ = charger(projet)
    db = config_path(cfg, "db")
    con = sqlite3.connect(f"file:{db.as_posix()}?mode=ro&immutable=1", uri=True)
    r = pd.read_sql_query(
        "SELECT r.recording_id, r.path, s.channel FROM recordings r JOIN stock_channels s "
        "USING (recording_id) WHERE s.encoder_id = ?", con, params=(P.PERCH,),
    ).set_index("recording_id")  # fmt: skip
    con.close()
    # les tirs recoupés ne sont pas dans les sons d'origine : hors contrôle (déjà fait là-bas)
    possibles = np.flatnonzero(~((f["jeu"] == "vietnam") & (f["y"] == 1)))
    lignes = np.random.default_rng(0).choice(possibles, CONTROLES, replace=False)
    passer, _ = L.session(coupe, "ort-cpu", 2, SORTIE / "perch")
    cos, ecarts = [], []
    for i in lignes:
        ligne = r.loc[f["recording_id"].iloc[i]]
        canal = ligne["channel"]
        canal = int(canal) if str(canal).isdigit() else canal
        x, sr = load_audio(config_path(cfg, "raw") / ligne["path"], canal)
        fenetre = [(float(f["offset_s"].iloc[i]), L.FENETRE_S)]
        jetons = passer(cut_windows(resample(x, sr, L.SR), L.SR, fenetre))
        m = jetons.reshape(L.N_JETONS, L.DIM).mean(0)
        cos.append(float(m @ X[i] / np.linalg.norm(m) / np.linalg.norm(X[i])))
        ecarts.append(abs(float(tete(jetons).max()) - z[i]))
    g = classe_sur_moyenne(tete, X)
    par_jeu = {j: float(pd.Series(g[k]).corr(pd.Series(z[k]), method="spearman"))
               for j, k in f.groupby("jeu").indices.items() if len(k) > 20}  # fmt: skip
    out = {"projet": projet, "sons_relus": len(lignes), "cosinus_embedding_min": min(cos),
           "ecart_logit_max": max(ecarts),
           "spearman_classe_sur_moyenne_et_logit": par_jeu}  # fmt: skip
    (SORTIE / f"controle_{projet}.json").write_text(
        json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8"
    )
    if min(cos) < 0.999 or max(ecarts) > 0.01:
        raise SystemExit(f"la reconstruction ne redonne pas le stock : {out}")
    return out


def main() -> None:
    a = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    a.add_argument("--projet", choices=P.PROJETS, required=True)
    projet = P.choisir(a.parse_args().projet)
    P.console_utf8()
    SORTIE.mkdir(parents=True, exist_ok=True)
    print(json.dumps(controler(projet), indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
