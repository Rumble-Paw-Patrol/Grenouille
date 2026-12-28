"""Mesure de vitesse sur un grand projet fabriqué, sans sons :

    python -m kit.naturaliste.vitesse <dossier> [--enregistrements 100000] [--fenetres 40]

Fabrique le projet dans `<dossier>/Mesure de vitesse/` s'il n'y est pas (100 000 enregistrements,
4 millions de scores : quelques minutes et près de 1 Go), puis chronomètre ce qu'attend un écran.
Le dossier est à effacer après usage. Le projet s'ouvre aussi dans l'application (`--projet`).
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from collections.abc import Callable
from pathlib import Path

import numpy as np

from kit.core import detecteurs
from kit.naturaliste.demo import GRENOUILLE, _reglages

NOM = "Mesure de vitesse"
SITES, MICROS = 40, 5
VERSION, STOCK = "v1", "essai-1"
SEUIL_ID = f"{STOCK}:head:{VERSION}:enr-fp2"


def fabriquer(dossier: Path, n: int, fenetres: int) -> None:
    from kit.core.config import config_path, load_config
    from kit.core.db import connect

    rng = np.random.default_rng(0)
    con = connect(config_path(load_config(detecteur=dossier), "db"))
    quand = "2026-06-01T12:00:00Z"
    ids = np.array(sorted({f"{x:016x}" for x in rng.integers(0, 2**62, n + 100)})[:n])
    lieux = rng.permutation(n) % (SITES * MICROS)
    rangs = np.empty(n, dtype=int)
    for lieu in range(SITES * MICROS):
        siens = np.flatnonzero(lieux == lieu)
        rangs[siens] = np.arange(len(siens))
    premier = np.datetime64("2026-01-01T03:00:00")
    # Une période par lieu, un enregistrement tous les quarts d'heure ; un lieu sur dix revient.
    dates = premier + rangs * np.timedelta64(900, "s")
    dates += np.where((lieux % 10 == 0) & (rangs > 200), 90, 0) * np.timedelta64(1, "D")
    sites = [f"Site {i:02d}" for i in range(SITES)]
    lignes = []
    for i in range(n):
        s, m = divmod(int(lieux[i]), MICROS)
        micro = f"M{lieux[i]:03d}"
        lignes.append((
            ids[i], f"essai/{sites[s]}/{micro}/{rangs[i]}.wav", "essai", sites[s], micro,
            f"{dates[i]}Z", 60.0, 16000, 1, None, "{}",
        ))  # fmt: skip
    with con:
        con.executemany(f"INSERT INTO recordings VALUES ({','.join('?' * 11)})", lignes)
        parametres = {
            "target": GRENOUILLE.cibles[0]["code"], "threshold": 0.0, "threshold_id": SEUIL_ID,
            "threshold_status": "ok", "platt": [1.0, 0.0],
            "decision": {"decision_unit": "recording", "crossfit_false_positives_hi": 2.0,
                         "n_neg_units_decided": 300, "status": "ok"},
        }  # fmt: skip
        tete = f"{STOCK}:head:{VERSION}"
        for identifiant, genre, p in (
            (tete, "head", parametres), (f"{STOCK}:adoption:1", "adoption",
                                         {"target": parametres["target"]}),
        ):  # fmt: skip
            con.execute("INSERT INTO models VALUES (?, ?, ?, ?, NULL, ?, ?)",
                        (identifiant, genre, STOCK, VERSION, json.dumps(p), quand))  # fmt: skip
        fond = rng.normal(-5 + 2 * (lieux % 3 == 0), 1, n)
        for a in range(0, n, 2000):
            lot = range(a, min(a + 2000, n))
            scores = rng.normal(fond[a : a + 2000, None], 1.0, (len(lot), fenetres))
            noms = [[f"{ids[i]}:{1.5 * k:.2f}" for k in range(fenetres)] for i in lot]
            con.executemany("INSERT INTO windows VALUES (?, ?, ?, 3.0)", (
                (nom, ids[i], 1.5 * k)
                for i, siennes in zip(lot, noms, strict=True) for k, nom in enumerate(siennes)
            ))  # fmt: skip
            con.executemany("INSERT INTO scores VALUES (?, ?, ?)", (
                (nom, tete, float(x))
                for siennes, s in zip(noms, scores, strict=True)
                for nom, x in zip(siennes, s, strict=True)
            ))  # fmt: skip
            con.executemany("INSERT INTO decisions VALUES (?, ?, ?, ?, 0, ?, ?)", (
                (ids[i], STOCK, VERSION, SEUIL_ID,
                 "positive" if s.max() >= 0 else "negative", quand)
                for i, s in zip(lot, scores, strict=True)
            ))  # fmt: skip
        con.executemany(
            "INSERT INTO spans (recording_id, start_s, end_s, other_label, source, created_at) "
            "VALUES (?, 0, 60, 'background', 'plan', ?)",
            [(ids[i], quand) for i in rng.choice(n, min(3000, n // 10), replace=False)],
        )
    con.close()


def _chrono(quoi: str, geste: Callable) -> object:
    t = time.perf_counter()
    rendu = geste()
    print(f"{quoi} : {time.perf_counter() - t:.2f} s", flush=True)
    return rendu


def mesurer(dossier: Path) -> None:
    from kit.annotation.selection import listening_points  # noqa: F401  (import compté à part)
    from kit.core.db import connect
    from kit.naturaliste import donnees, points
    from kit.naturaliste.projet import ouvrir
    from kit.service import append_span

    projet = ouvrir(dossier)
    cible = projet.cibles[0].code
    for ancien in (projet.donnees_app / donnees.AGREGATS).glob("*.parquet"):
        ancien.unlink()
    vue = _chrono(
        "première ouverture (lit tous les scores)", lambda: donnees.charger(projet, cible)
    )
    vue = _chrono("ouverture suivante (agrégats gardés)", lambda: donnees.charger(projet, cible))
    _chrono("clé de la vue, à chaque geste", lambda: donnees.cle(projet, cible))
    signale = vue.enregistrements.query("statut == 'positive'").iloc[0]
    _chrono("passages d'un enregistrement",
            lambda: donnees.passages(projet, vue.modele, signale["id"]))  # fmt: skip
    _chrono("protocole d'un point", lambda: points.protocole(vue.du_point(signale["point"])))
    con = connect(projet.base)
    append_span(con, signale["id"], 0, 60, [], "background", "plan", annotator="mesure")
    con.close()
    _chrono("après une écoute", lambda: donnees.charger(projet, cible))
    print(f"{len(vue.enregistrements)} enregistrements, {len(vue.points)} points, "
          f"base {projet.base.stat().st_size / 1e6:.0f} Mo")  # fmt: skip


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("dossier", type=Path)
    parser.add_argument("--enregistrements", type=int, default=100_000)
    parser.add_argument("--fenetres", type=int, default=40)
    args = parser.parse_args()
    dossier = (args.dossier / NOM).resolve()
    if dossier.is_relative_to(detecteurs.PROJECT_ROOT):
        raise SystemExit(f"Erreur : {dossier} est dans le dépôt, choisir un autre dossier")
    neuf = not (dossier / detecteurs.TARGETS_NAME).is_file()
    if neuf:
        dossier.mkdir(parents=True, exist_ok=True)
        _reglages(GRENOUILLE, dossier)
        (dossier / "data" / "db" / "detecteur_naturaliste").mkdir(parents=True)
        (dossier / "data" / "db" / "detecteur_naturaliste" / "preferences.json").write_text(
            '{"cree_par_application": true}', encoding="utf-8"
        )
    os.environ[detecteurs.ENV_VAR] = str(dossier)  # avant tout import de cible
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if neuf:
        _chrono("fabrication", lambda: fabriquer(dossier, args.enregistrements, args.fenetres))
    mesurer(dossier)


if __name__ == "__main__":
    main()
