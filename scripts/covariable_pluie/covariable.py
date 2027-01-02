"""Un nombre « pluie » à côté de chaque son d'un projet, sans rien écarter (décision n° 300).

    uv run --no-sync python scripts/covariable_pluie/covariable.py --detecteur <Nom ou dossier> \\
        --sortie <dossier> [--source auto|rain|niveau|deux] [--liste enregistrements.csv]

Deux sources, toujours nommées dans la table :
- `rain` : la réponse « Rain » de Perch 2.0, lue dans le stock de logits du projet
  (`paths.logits`, écrit par scripts/encodage/logits_perch_v2.py) ;
- `niveau` : le niveau entre 0,6 et 1,2 kHz (dB, pleine échelle au carré par hertz), mesuré dans le
  son par les fonctions de scripts/signal_pluie/. Il ne se compare qu'entre enregistreurs du même
  modèle et du même gain.
`auto` prend `rain` pour un enregistrement qui a ses logits, `niveau` pour les autres ; `deux` donne
les deux. Un nombre élevé ne dit pas « il pleut » : personne n'a écouté.

Écrit dans `--sortie`, jamais dans la base, ouverte en lecture seule :
- `fenetres.parquet` : recording_id, offset_s, dur_s, source, valeur ;
- `enregistrements.csv` : par enregistrement et par source, fenêtres, moyenne, maximum, et `rang`,
  la part des autres enregistrements du même point d'écoute dont la moyenne est plus basse (0 à 1),
  parmi les `rang_sur` enregistrements du point présents dans la table (vide sous 20). Avec
  `--liste`, ce sont donc ceux de la liste seulement, pas tous ceux du point ;
- `niveau_*.parquet` : ce qui est déjà mesuré, pour reprendre ; `echecs.csv` : fichiers illisibles,
  ou sans niveau calculable (son trop court, ou qui ne monte pas à 1,2 kHz).
Un fichier introuvable (disque débranché) arrête le calcul.
"""

from __future__ import annotations

import argparse
import json
import os
import sqlite3
import sys
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
for _d in (ROOT, ROOT / "scripts" / "signal_pluie"):
    if str(_d) not in sys.path:
        sys.path.append(str(_d))

import pluie_mesures as M  # noqa: E402

SOURCES = ("rain", "niveau")
CLASSE = "Rain"
FENETRE_S = 5.0  # celle de Perch 2.0, sans recouvrement
MIN_RANG = 20  # enregistrements du point d'écoute et de la source, pour donner un rang
LOT, FILS = 200, 3
COLONNES = ["recording_id", "offset_s", "dur_s", "source", "valeur"]


# --- Les deux sources -----------------------------------------------------------------------------


def dossier_des_logits(logits: Path, stock: str | None = None) -> Path | None:
    """Le stock de logits de Perch 2.0 du projet ; None s'il n'y en a pas."""
    if stock:
        if not any((logits / stock).glob("lot_*.parquet")):
            raise SystemExit(f"{logits / stock} : aucun lot de logits")
        return logits / stock
    trouves = sorted({f.parent for f in logits.glob("perch_v2*/lot_*.parquet")})
    if len(trouves) > 1:
        raise SystemExit(f"plusieurs stocks sous {logits} : choisir avec --stock "
                         f"({', '.join(d.name for d in trouves)})")  # fmt: skip
    return trouves[0] if trouves else None


def lire_rain(dossier: Path, voulus: set[str]) -> pd.DataFrame:
    """Réponse « Rain » de chaque fenêtre des enregistrements `voulus`."""
    import pyarrow.parquet as pq

    parts = []
    for lot in sorted(dossier.glob("lot_*.parquet")):
        noms = pq.read_schema(lot).names
        if CLASSE not in noms:
            raise SystemExit(f"{lot} : pas de colonne « {CLASSE} »")
        duree = ["dur_s"] if "dur_s" in noms else []
        t = pd.read_parquet(lot, columns=["recording_id", "offset_s", *duree, CLASSE])
        t = t[t["recording_id"].isin(voulus)]
        parts.append(t if duree else t.assign(dur_s=FENETRE_S))
    if not parts:
        return pd.DataFrame(columns=COLONNES)
    t = pd.concat(parts, ignore_index=True).rename(columns={CLASSE: "valeur"})
    return t.drop_duplicates(["recording_id", "offset_s"]).assign(source="rain")[COLONNES]


def niveau(x: np.ndarray, sr: int) -> float:
    """Niveau moyen entre 0,6 et 1,2 kHz, en dB ; NaN si le son ne monte pas jusque-là."""
    m = M.moyenne_et_s2n(*M.densite(x, sr), M.BANDES[0])[0]
    return 10 * float(np.log10(max(m, M.PLANCHER))) if np.isfinite(m) else float("nan")


def mesurer_fichier(chemin: Path, piste: int | str) -> list[tuple[float, float, float]]:
    """(début, durée, niveau) par fenêtre de 5 s ; la dernière se cale sur la fin du son."""
    import soundfile as sf

    from kit.core.audio import pick_channel
    from kit.embedding.grid import window_grid

    lignes = []
    with sf.SoundFile(str(chemin)) as s:
        sr = s.samplerate
        if s.frames == 0:
            raise ValueError("fichier vide")
        for debut, duree in window_grid(s.frames / sr, FENETRE_S, FENETRE_S):
            s.seek(round(debut * sr))
            x = s.read(round(duree * sr), dtype="float32", always_2d=True)
            x = x[:, 0] if x.shape[1] == 1 else pick_channel(x, piste)
            lignes.append((debut, len(x) / sr, niveau(x, sr)))
    return lignes


def mesurer_niveaux(
    a_lire: pd.DataFrame, trouver: Callable[[str], Path], sortie: Path, lot: int = LOT
) -> pd.DataFrame:
    """Niveaux des enregistrements `a_lire` (recording_id, path, piste), un fichier rangé tous les
    `lot` enregistrements. Ce qui est déjà rangé, ou noté illisible, n'est pas relu."""
    echecs = sortie / "echecs.csv"
    ranges = sorted(sortie.glob("niveau_*.parquet"))
    parts = [pd.read_parquet(f) for f in ranges]
    faits = {r for p in parts for r in p["recording_id"].unique()}
    if echecs.exists():
        faits |= set(pd.read_csv(echecs, dtype=str)["recording_id"])
    reste = a_lire[~a_lire["recording_id"].isin(faits)].sort_values("path")
    suivant = 1 + max((int(f.stem.split("_")[1]) for f in ranges), default=-1)

    def un(r) -> tuple[str, list | str]:
        chemin = Path(trouver(r.path))
        if not chemin.is_file():
            raise SystemExit(f"introuvable : {chemin} (disque débranché ?) ; relancer pour "
                             "reprendre")  # fmt: skip
        try:
            lignes = mesurer_fichier(chemin, r.piste)
            if not any(np.isfinite(v) for *_, v in lignes):
                return r.recording_id, "niveau incalculable : son trop court ou sans 1,2 kHz"
            return r.recording_id, lignes
        except (RuntimeError, ValueError) as e:  # soundfile : LibsndfileError est une RuntimeError
            return r.recording_id, f"{type(e).__name__} : {e}"

    debut = time.time()
    for i, a in enumerate(range(0, len(reste), lot)):
        with ThreadPoolExecutor(FILS) as fils:
            lus = list(fils.map(un, reste.iloc[a : a + lot].itertuples(index=False)))
        rates = [(r, v) for r, v in lus if isinstance(v, str)]
        if rates:
            pd.DataFrame(rates, columns=["recording_id", "raison"]).to_csv(
                echecs, mode="a", header=not echecs.exists(), index=False, encoding="utf-8"
            )
        t = pd.DataFrame(
            [(r, *v, "niveau") for r, ls in lus if not isinstance(ls, str) for v in ls],
            columns=["recording_id", "offset_s", "dur_s", "valeur", "source"],
        )[COLONNES]
        if len(t):
            ecrire(sortie / f"niveau_{suivant + i:06d}.parquet", t)
            parts.append(t)
        n = min(a + lot, len(reste))
        print(f"niveau : {n}/{len(reste)} enregistrements, {time.time() - debut:.0f} s", flush=True)
    if not parts:
        return pd.DataFrame(columns=COLONNES)
    t = pd.concat(parts, ignore_index=True)
    return t[t["recording_id"].isin(a_lire["recording_id"])]


# --- Tables ---------------------------------------------------------------------------------------


def resumer(fenetres: pd.DataFrame, points: pd.Series) -> pd.DataFrame:
    """Une ligne par enregistrement et par source, s'il a un nombre ; `points` : point d'écoute par
    recording_id."""
    g = fenetres.groupby(["recording_id", "source"])["valeur"]
    t = g.agg(fenetres="size", moyenne="mean", maximum="max").reset_index()
    t = t[t["moyenne"].notna()].reset_index(drop=True)
    t["point"] = t["recording_id"].map(points)
    par = t.groupby(["point", "source"])["moyenne"]
    n = par.transform("count")
    # part des AUTRES enregistrements du point plus bas que lui (ex æquo : une moitié)
    t["rang"] = ((par.rank(method="average") - 1) / (n - 1)).where(n >= MIN_RANG)
    t["rang_sur"] = n.astype("Int64")
    return t.drop(columns="point")


def ecrire(chemin: Path, t: pd.DataFrame) -> None:
    """D'un coup : un calcul arrêté ne laisse pas un fichier à moitié écrit."""
    tmp = chemin.with_name(chemin.name + ".tmp")
    if chemin.suffix == ".csv":
        t.to_csv(tmp, index=False, encoding="utf-8")
    else:
        t.to_parquet(tmp, index=False)
    os.replace(tmp, chemin)


def verifier_sortie(sortie: Path, lus: list[Path]) -> None:
    """Refuse d'écrire parmi les dossiers `lus`, ou dans un dossier qui en contient un (liens
    suivis : data/ peut en être un)."""
    ici = sortie.resolve()
    for d in (d.resolve() for d in lus):
        if ici.is_relative_to(d) or d.is_relative_to(ici):
            raise SystemExit(f"--sortie {ici} touche {d}, qui est seulement lu : prendre un "
                             "dossier hors des données et du détecteur")  # fmt: skip


def dossiers_lus(cfg: dict) -> list[Path]:
    """Tout ce qu'un projet range : son dossier, sa racine, chacun de ses `paths`, et data/ du
    dépôt, qui peut être un lien vers un disque de données."""
    from kit.core.config import config_path, paths_root

    chemins = [config_path(cfg, k) for k, v in cfg["paths"].items()
               if k not in ("root", "db") and v is not None and str(v).strip()]  # fmt: skip
    return [ROOT / "data", Path(cfg["detecteur"]["dossier"]), paths_root(cfg),
            config_path(cfg, "db").parent, *chemins]  # fmt: skip


def verifier_reglages(sortie: Path, reglages: dict) -> None:
    """Un dossier commencé ne se complète qu'avec les mêmes réglages."""
    f = sortie / "manifeste.json"
    if f.exists():
        avant = json.loads(f.read_text(encoding="utf-8"))
        if avant != reglages:
            ecarts = [k for k in reglages if avant.get(k) != reglages[k]]
            raise SystemExit(f"{sortie} : commencé avec d'autres réglages ({', '.join(ecarts)}) ; "
                             "prendre un autre dossier")  # fmt: skip
        return
    f.write_text(json.dumps(reglages, ensure_ascii=False, indent=1), encoding="utf-8")


def calculer(
    rec: pd.DataFrame, source: str, sortie: Path, logits: Path | None,
    pistes: Callable[[set[str]], pd.Series], trouver: Callable[[str], Path],
) -> pd.DataFrame:  # fmt: skip
    """Écrit les deux tables, rend la seconde. `rec` : colonnes recording_id, path, point."""
    voulus = set(rec["recording_id"])
    parts = []
    if source != "niveau":
        if logits is None and source != "auto":
            raise SystemExit("pas de logits de Perch 2.0 dans ce projet : --source niveau, ou "
                             "scripts/encodage/logits_perch_v2.py d'abord")  # fmt: skip
        if logits is not None:
            parts.append(lire_rain(logits, voulus))
    avec_rain = set(parts[0]["recording_id"]) if parts else set()
    if source != "rain":
        reste = rec if source in ("niveau", "deux") else rec[~rec["recording_id"].isin(avec_rain)]
        if len(reste):
            p = pistes(set(reste["recording_id"]))
            reste = reste.assign(piste=reste["recording_id"].map(p))
            parts.append(mesurer_niveaux(reste, trouver, sortie))
    fenetres = pd.concat(parts, ignore_index=True).sort_values(["source", "recording_id",
                                                                "offset_s"])  # fmt: skip
    t = resumer(fenetres, rec.set_index("recording_id")["point"])
    ecrire(sortie / "fenetres.parquet", fenetres)
    ecrire(sortie / "enregistrements.csv", t)
    sans = len(voulus - set(t["recording_id"]))
    comptes = ", ".join(f"{s} : {(t['source'] == s).sum()}" for s in SOURCES)
    print(f"{len(rec)} enregistrements ; {comptes} ; sans aucun nombre : {sans}")
    return t


def main(argv: list[str] | None = None) -> int:
    a = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    a.add_argument("--detecteur", required=True, help="nom ou dossier du détecteur")
    a.add_argument("--config", type=Path, help="fichier local (défaut : celui du détecteur)")
    a.add_argument("--sortie", type=Path, required=True, help="dossier des tables")
    a.add_argument("--source", choices=("auto", *SOURCES, "deux"), default="auto")
    a.add_argument("--stock", help="stock de logits, s'il y en a plusieurs")
    a.add_argument("--liste", type=Path, help="csv avec une colonne recording_id : ceux-là "
                   "seulement (pour écarter un jeu de test, par exemple)")  # fmt: skip
    a.add_argument("--immuable", action="store_true", help="base sur un disque en lecture seule, "
                   "que personne n'écrit : aucun fichier créé à côté d'elle")  # fmt: skip
    o = a.parse_args(argv)
    os.environ["KIT_DETECTEUR"] = o.detecteur
    from kit.core.config import config_path, load_config
    from kit.core.db import sqlite_uri
    from kit.core.locate import RecordingFinder, inventory_audio
    from kit.embedding.channels import recording_tracks, track_value
    from kit.inputs.dataset import point_of

    cfg = load_config(o.config, detecteur=o.detecteur)
    base, audio, racine = (config_path(cfg, k) for k in ("db", "raw", "logits"))
    sortie = o.sortie.resolve()
    verifier_sortie(sortie, dossiers_lus(cfg))
    logits = None if o.source == "niveau" else dossier_des_logits(racine, o.stock)
    params = {"mode": "ro"} | ({"immutable": 1} if o.immuable else {})
    con = sqlite3.connect(sqlite_uri(base, **params), uri=True, timeout=60)
    try:
        rec = pd.read_sql_query(
            "SELECT recording_id, path, dataset, site, mic_id FROM recordings", con
        )
        rec["point"] = point_of(rec).to_numpy()
        if o.liste:
            voulus = set(pd.read_csv(o.liste, dtype=str)["recording_id"])
            inconnus = voulus - set(rec["recording_id"])
            if inconnus:
                raise SystemExit(f"{o.liste} : {len(inconnus)} enregistrements hors de la base")
            rec = rec[rec["recording_id"].isin(voulus)]
        sortie.mkdir(parents=True, exist_ok=True)
        verifier_reglages(sortie, {
            "base": str(base), "source": o.source, "fenetre_s": FENETRE_S,
            "logits": str(logits) if logits else None,
            "bande_hz": list(M.BANDES[0]),
        })  # fmt: skip
        stock = logits.name if logits else None
        calculer(
            rec, o.source, sortie, logits,
            lambda ids: recording_tracks(con, cfg, ids, stock).map(track_value),
            RecordingFinder(audio, cfg["audio"].get("renamed"), inventory_audio(con)),
        )  # fmt: skip
    finally:
        con.close()
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
