"""Étape 1 : chaque fenêtre, ramenée au même niveau de quatre façons, passe dans Perch 2.0.

    uv run --no-sync python scripts/volume_avant_perch/vol_encoder.py --lot Gunshot --minutes 9

Lots : Gunshot, Rain, Kwata (sons de scripts/robustesse_enregistreur, dont les résultats doivent
être là), fonds (fenêtres de nos sites choisies par scripts/injection_fond_guyane) et silences
(fabriqués). Un .npz par son ; la reprise saute ceux qui sont rangés. Audio et bases lus seulement,
tout est écrit sous `<sortie>/<lot>/`. `--jumelles` encode à part le niveau −12 dB et les écrêtages,
crête ramenée avec et sans plafond. Une place de calcul, environ 1 Go de mémoire.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
for _d in (ROOT, ROOT / "scripts" / "robustesse_enregistreur"):
    if str(_d) not in sys.path:
        sys.path.append(str(_d))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import rob_encoder as E  # noqa: E402  (limite les fils de calcul avant numpy)
import vol_niveaux as N  # noqa: E402

SORTIE = ROOT / "rapports" / "swarm-janvier" / "volume-avant-perch"  # non versionné
INJECTION = ROOT / "rapports" / "swarm-janvier" / "injection"
ALTERATIONS = ("origine", "niveau_-20dB", "niveau_+12dB", "saturation_6dB", "saturation_20dB")
# Redonnent une autre version une fois le volume ramené, vérifié sur le son ; sauf si le plafond de
# 20 dB empêche de remonter : ces versions s'encodent à part, par --jumelles.
JUMELLES = {"niveau_-12dB": "origine", "ecretage_6dB": "saturation_6dB",
            "ecretage_20dB": "saturation_20dB"}  # fmt: skip
FACONS_JUMELLES = ("crete", "crete_20dB")
NOTES = tuple(f for f in N.FACONS if f != "rien")
LOTS = ("Gunshot", "Rain", "Kwata", "fonds", "silences")
PAR_POINT = 50  # fenêtres tirées dans le fond de référence, par point d'écoute
PAR_SILENCE = 20


def encoder_lot(fenetres: np.ndarray, calcul) -> np.ndarray:
    """Notes d'un lot, sans encoder deux fois la même fenêtre."""
    cles = [f.tobytes() for f in fenetres]
    uniques = list(dict.fromkeys(cles))
    premiers = [cles.index(c) for c in uniques]
    z = calcul(fenetres[premiers])[1]
    if not np.isfinite(z).all():
        raise ValueError("sortie de Perch qui n'est pas un nombre")
    return z[[uniques.index(c) for c in cles]]


def ranger(fichier: Path, **contenu) -> None:
    tmp = fichier.with_suffix(".tmp")
    with tmp.open("wb") as flux:
        np.savez(flux, **contenu)
    tmp.replace(fichier)


def mesures_son(x: np.ndarray) -> dict[str, float]:
    p = N.puissances(x, E.SR_PERCH)
    return {"efficace_db": float(10 * np.log10(p.mean())) if len(p) else -200.0,
            "crete_db": float(20 * np.log10(max(np.abs(x).max(), 1e-10)))}  # fmt: skip


def decrire(versions: dict[str, np.ndarray], calcul, facons) -> dict:
    """Notes et gains de chaque version (altération) et de chaque façon."""
    noms, blocs, tous_gains = [], [], []
    for alteration, x in versions.items():
        lot, g = N.ramener(x, E.SR_PERCH, facons)
        noms += [(alteration, f) for f in facons]
        blocs.append(lot)
        tous_gains += [g[f] for f in facons]
    return {"alteration": np.array([a for a, _ in noms]), "facon": np.array([f for _, f in noms]),
            "z": encoder_lot(np.concatenate(blocs), calcul).astype(np.float32),
            "gain_db": 20 * np.log10(np.array(tous_gains))}  # fmt: skip


def sons_publics(projet: str, sortie: Path, jumelles: bool = False):
    """(liste des sons, fonction qui lit un son et rend ses versions et ses mesures, poids)."""
    t, r = E.preparer(projet, sortie / projet)
    t["tour"] = t.groupby(["jeu", "y"]).cumcount()
    t = t.sort_values("tour", kind="stable")

    def lire(i: str):
        s = t.loc[i]
        with np.load(E.SORTIE / projet / "sons" / f"{i}.npz") as z:
            debut = json.loads(str(z["mesures"]))["debut_s"]
        x, sr, a_s, d, duree = E.lire_extrait(
            r["audio"] / s["path"], r["canal"], s["jeu"], s["y"], projet, [debut])  # fmt: skip
        noms, lot = E.versions(x, sr, a_s, d, duree, i, (*ALTERATIONS, *JUMELLES))
        v = dict(zip(noms, lot, strict=True))
        m = mesures_son(v["origine"])
        if jumelles:
            return {n: v[n] for n in JUMELLES}, m, FACONS_JUMELLES
        for jumelle, modele in JUMELLES.items():
            a, b = (N.ramener(v[n], E.SR_PERCH, ("crete",))[0][0] for n in (modele, jumelle))
            m[f"residu_{jumelle}"] = N.residu_db(a, b)
        # Contrôle : un son sur dix est aussi réencodé sans rien changer.
        facons = N.FACONS if E.hasard(i) % 10 == 0 else NOTES
        return {n: v[n] for n in ALTERATIONS}, m, facons

    return list(t.index), lire, r["poids"]


def sons_fonds():
    """Fenêtres de nos sites, déjà débarrassées du lot et des points d'écoute de test."""
    from kit.core.audio import load_audio, resample
    from kit.core.config import config_path, load_config, weights_dir
    from kit.core.locate import stored_file

    cfg = load_config(detecteur="Blanci")
    m = pd.read_parquet(INJECTION / "melanges.parquet")
    ref = pd.read_parquet(INJECTION / "reference.parquet")
    ref = ref.groupby("point").sample(PAR_POINT, random_state=E.GRAINE)
    pas = [5.0 * (1 + E.hasard(i) % 23) for i in ref["recording_id"]]
    ref = ref.assign(role="reference", offset_s=pas)
    cols = ["recording_id", "path", "channel", "point", "bloc", "heure", "role", "offset_s"]
    t = pd.concat([m[cols], ref[cols]], ignore_index=True)
    with np.load(INJECTION / "fonds_audio.npz") as z:
        deja = dict(zip(z["recording_id"], z["x"], strict=True))

    def lire(i: str):
        s = t.iloc[int(i)]
        if s["recording_id"] in deja:  # une seconde de contexte avant la fenêtre
            y = deja[s["recording_id"]][E.SR_PERCH :]
        else:
            piste = s["channel"] if s["channel"] == "mean" else int(s["channel"])
            chemin = stored_file(Path(config_path(cfg, "raw")), s["path"], cfg["audio"]["renamed"])
            x, sr = load_audio(chemin, piste)
            a = round(s["offset_s"] * sr)
            y = resample(x[a : a + round(E.FENETRE_S * sr)], sr, E.SR_PERCH)
        y = E.A.ajuster(np.asarray(y), round(E.FENETRE_S * E.SR_PERCH))
        return {"origine": y}, mesures_son(y), N.FACONS

    liste = t.drop(columns="path").assign(id=[f"{k:03d}" for k in range(len(t))])
    # Parts égales de chaque rôle et point si l'on s'arrête en route.
    tour = liste.groupby(["role", "point"]).cumcount().sort_values(kind="stable").index
    return liste, list(liste.loc[tour, "id"]), lire, Path(weights_dir(cfg))


def silence(genre: str, rng: np.random.Generator) -> np.ndarray:
    """Cinq secondes sans aucun son : bruit d'un appareil, ou arrondi seul, sur 16 bits."""
    n, sr = round(E.FENETRE_S * E.SR_PERCH), E.SR_PERCH
    if genre == "arrondi":
        return (rng.integers(-1, 2, n) / 32768).astype(np.float32)
    plus = E.A.ECART_AUDIOMOTH_DB if genre == "audiomoth" else 0.0
    return E.A.seize_bits(E.A.ajouter_bruit(np.zeros(n), sr, rng, plus))


def sons_silences():
    from kit.core.config import load_config, weights_dir

    def lire(i: str):
        y = silence(i.split("_")[0], np.random.default_rng(E.hasard(i)))
        return {"origine": y}, mesures_son(y), N.FACONS

    ids = [f"{g}_{k:02d}" for k in range(PAR_SILENCE) for g in ("mini2", "audiomoth", "arrondi")]
    return ids, lire, Path(weights_dir(load_config(detecteur="Blanci")))


def main(argv: list[str] | None = None) -> int:
    a = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    a.add_argument("--lot", required=True, choices=LOTS)
    a.add_argument("--jumelles", action="store_true", help="niveau −12 dB et écrêtages (PROTOCOLE)")
    a.add_argument("--minutes", type=float, default=9.0)
    a.add_argument("--limite", type=int, help="nombre de sons à encoder au plus")
    a.add_argument("--sortie", type=Path, default=SORTIE)
    args = a.parse_args(argv)
    if args.jumelles and args.lot in ("fonds", "silences"):
        a.error("--jumelles ne vaut que pour les sons publics")
    for flux in (sys.stdout, sys.stderr):
        flux.reconfigure(encoding="utf-8", errors="replace")
    if args.lot in ("fonds", "silences"):
        os.environ["KIT_DETECTEUR"] = "Blanci"  # lu à l'import du kit ; les projets le posent
    dossier = args.sortie / args.lot
    sons = dossier / ("jumelles" if args.jumelles else "sons")
    sons.mkdir(parents=True, exist_ok=True)
    if args.lot == "fonds":
        liste, ids, lire, poids = sons_fonds()
        liste.to_csv(dossier / "echantillon.csv", index=False)
    elif args.lot == "silences":
        ids, lire, poids = sons_silences()
    else:
        ids, lire, poids = sons_publics(args.lot, args.sortie, args.jumelles)
    a_faire = [i for i in ids if not (sons / f"{i}.npz").exists()][: args.limite]
    print(f"{args.lot} : {len(ids)} sons, {len(a_faire)} à faire", flush=True)
    if not a_faire:
        return 0
    tete = args.sortie / "tete_classes.npz"
    if not tete.exists() and (E.SORTIE / tete.name).exists():
        shutil.copyfile(E.SORTIE / tete.name, tete)
    calcul, appareil = E.moteur(poids, args.sortie)
    print(f"moteur : {appareil}", flush=True)
    debut, n = time.time(), 0
    for k, i in enumerate(a_faire, 1):
        versions, mesures, facons = lire(i)
        d = decrire(versions, calcul, facons)
        n += len(d["z"])
        ranger(sons / f"{i}.npz", mesures=json.dumps(mesures), **d)
        passe = time.time() - debut
        if k % 20 == 0 or k == len(a_faire):
            print(f"{k}/{len(a_faire)} sons, {passe:.0f} s, {n / passe:.1f} notes/s", flush=True)
        if passe > 60 * args.minutes:
            print(f"arrêt après {k} sons ; relancer la même commande pour la suite", flush=True)
            break
    return 0


if __name__ == "__main__":
    sys.exit(main())
