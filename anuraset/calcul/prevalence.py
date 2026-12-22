"""Précision d'un seuil sur un site entier, à partir d'un tirage de ses négatifs.

Les rapports AnuraSet 01 à 06 jugent 20 fenêtres négatives par positive et par site
(`species_rows`), pas toutes celles du site. Une précision mesurée sur ce tirage est celle d'un
site où la cible serait entendue dans une fenêtre sur 21 au moins ; sur le site entier, chaque
faux positif du tirage en vaut `négatives du site / négatives tirées` (X46 de l'audit de
portabilité). Le rappel, lui, ne dépend pas du tirage des négatives.

    precision_site = TP / (TP + FP × négatives du site / négatives tirées)

C'est une estimation : les faux positifs du tirage sont supposés représentatifs du site. Sans
aucun faux positif au tirage, elle reste à 1 et ne dit rien (il peut y en avoir sur le site).

Usage (ajoute `n_neg_site` et `precision_site` à un `donnees/amorcage.csv` déjà écrit, sans
rejouer les têtes ; base du banc ouverte en lecture seule) :
    prevalence.py <dossier du rapport> <durée des fenêtres de l'encodeur, s>
"""

import os
import sqlite3
import sys
from pathlib import Path

import numpy as np
import pandas as pd

os.environ.setdefault("KIT_DETECTEUR", "Blanci")  # détecteur du script (n° 228)
from kit.core.config import config_path, load_config, project_path
from kit.embedding.grid import window_grid
from kit.evaluation.anuraset import (
    campaign_recordings,
    file_key,
    read_strong_labels,
    read_weak_labels,
    weak_only_files,
    window_labels,
)

CONFIG = Path(__file__).resolve().parents[1] / "anuraset.yaml"  # config du banc


def precision_site(precision, n_neg, n_neg_site):
    """Précision ramenée à toutes les négatives du site (scalaires ou séries ; NaN : aucune
    alerte, ou négatives du site inconnues)."""
    return precision / (precision + (1 - precision) * n_neg_site / n_neg)


def negatives_par_site(windows: pd.DataFrame, calls, weak, species: str) -> pd.DataFrame:
    """Fenêtres jugeables de chaque site (`site`, `n_pos`, `n_neg_site`), avant tout tirage.
    `windows` : file_key, site, offset_s, dur_s."""
    y = window_labels(windows, calls, species, unsure_files=weak_only_files(weak, calls, species))
    counts = pd.DataFrame(
        {"site": windows["site"].astype(str).to_numpy(), "n_pos": y == 1, "n_neg_site": y == 0}
    )
    return counts.groupby("site", as_index=False).sum()


def grille(recordings: pd.DataFrame, window_s: float) -> pd.DataFrame:
    """Fenêtres jointives des enregistrements, celles des stocks `@o0` (`window_grid`)."""
    rows = [
        (file_key(r.path), r.site, offset, dur)
        for r in recordings.itertuples()
        for offset, dur in window_grid(r.duration_s, window_s, window_s)
    ]
    return pd.DataFrame(rows, columns=["file_key", "site", "offset_s", "dur_s"])


def completer(amorcage: pd.DataFrame, disponibles: pd.DataFrame, ratio: int) -> pd.DataFrame:
    """`amorcage` et ses deux colonnes ; refuse des effectifs qui ne sont pas ceux du tirage
    (autre grille, autre base)."""
    out = amorcage.drop(columns=["n_neg_site", "precision_site"], errors="ignore").merge(
        disponibles.rename(columns={"n_pos": "n_pos_site"}), on=["species", "site"], how="left"
    )
    drawn = np.minimum(out["n_neg_site"], np.maximum(out["n_pos_site"], 1) * ratio)
    wrong = (out["n_pos"] != out["n_pos_site"]) | (out["n_neg"] != drawn)
    if wrong.any():
        lines = out.loc[wrong, ["species", "site", "n_pos", "n_pos_site", "n_neg", "n_neg_site"]]
        raise ValueError(f"effectifs différents de ceux du rapport :\n{lines.drop_duplicates()}")
    out["n_neg_site"] = out["n_neg_site"].astype(int)
    out["precision_site"] = precision_site(
        out["precision_seuil_ailleurs"], out["n_neg"], out["n_neg_site"]
    )
    return out.drop(columns="n_pos_site")


def main() -> None:
    path = Path(sys.argv[1]) / "donnees" / "amorcage.csv"
    cfg = load_config(CONFIG)
    base = config_path(cfg, "db")
    if not base.is_file():
        raise SystemExit(f"base du banc absente : {base}")
    con = sqlite3.connect(f"{base.as_uri()}?mode=ro", uri=True)
    recordings = pd.read_sql_query("SELECT path, site, duration_s FROM recordings", con)
    con.close()
    calls = read_strong_labels(project_path(cfg["anuraset"]["labels"]))
    weak_path = cfg["anuraset"].get("weak_labels")
    weak = read_weak_labels(weak_path)
    windows = grille(campaign_recordings(recordings, calls, weak_path), float(sys.argv[2]))
    amorcage = pd.read_csv(path, float_precision="round_trip")  # colonnes existantes intactes
    disponibles = pd.concat(
        [
            negatives_par_site(windows, calls, weak, sp).assign(species=sp)
            for sp in amorcage["species"].unique()
        ]
    )
    done = completer(amorcage, disponibles, cfg["anuraset"]["negatives_per_positive"])
    done.to_csv(path, index=False)
    print(f"{path} : {len(done)} lignes, {len(windows)} fenêtres")


if __name__ == "__main__":
    main()
