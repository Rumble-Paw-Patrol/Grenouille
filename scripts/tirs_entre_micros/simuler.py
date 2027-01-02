"""Semaines simulées où la vérité est connue : tirs comptés en double, tirs fusionnés à tort.

    uv run --no-sync python scripts/tirs_entre_micros/simuler.py                (toutes les mesures)
    uv run --no-sync python scripts/tirs_entre_micros/simuler.py --semaines 5   (essai)

Quatre enregistreurs en carré pendant une semaine. Chaque semaine tire au hasard les lieux des tirs,
les rafales, ce que chaque micro entend, les échos, les fausses détections et les horloges. Rien ici
n'est mesuré en Guyane : les hypothèses sont dans `Monde`. Un résultat par scénario est écrit dans
`rapports/swarm-janvier/tirs-entre-micros/` ; un scénario déjà fait n'est pas refait.
"""

from __future__ import annotations

import argparse
import time
from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np
import pandas as pd
import regrouper as R

ROOT = Path(__file__).resolve().parents[2]
SORTIE = ROOT / "rapports" / "swarm-janvier" / "tirs-entre-micros"
SEMAINE = 7 * 86400.0


@dataclass(frozen=True)
class Monde:
    espacement_m: float = 500.0
    episodes: float = 10.0  # épisodes de tir par semaine (moyenne d'une loi de Poisson)
    tirs_en_plus: float = 1.0  # tirs après le premier, en moyenne
    part_doubles: float = 0.5  # part de ces tirs qui suivent de 0,25 à 1 s
    portee_m: float = 500.0  # un tir y est entendu une fois sur deux
    fausses_par_jour: float = 2.0  # par micro
    reperes: float = 20.0  # autres sons forts communs (tonnerre, arbres) par semaine
    part_echos: float = 0.2  # par tir et par micro
    echo_retard_s: tuple[float, float] = (0.15, 1.2)  # la méthode reconnaît un écho jusqu'à 1,5 s
    echo_baisse_db: tuple[float, float] = (3.0, 20.0)  # et à partir de 6 dB de moins
    horloge_s: float = 30.0  # erreur de mise à l'heure, entre − et + cette valeur
    borne_s: float = 60.0  # décalage entre deux micros que la méthode croit possible
    derive_ppm: float = 20.0
    bruit_s: float = 0.01  # erreur sur l'instant d'un début de tir
    ecoute_s: float = 0.0  # durée enregistrée toutes les 30 minutes ; 0 : en continu
    fenetre_s: float = 0.0  # détection par fenêtres entières ; 0 : instant précis


def semaine(w: Monde, rng: np.random.Generator):
    """Détections (`vrai` : numéro du tir, −1 pour une fausse), repères, distances, horloges."""
    s = w.espacement_m
    lieux = np.array([[0, 0], [s, 0], [0, s], [s, s]], float)
    noms = list("ABCD")
    dist = pd.DataFrame(np.linalg.norm(lieux[:, None] - lieux[None], axis=2), noms, noms)
    a = 1 + rng.uniform(-w.derive_ppm, w.derive_ppm, 4) * 1e-6
    b = rng.uniform(-w.horloge_s, w.horloge_s, 4)
    lignes, marques, heures, n = [], [], [], 0
    for debut in np.sort(rng.uniform(0, SEMAINE, rng.poisson(w.episodes))):
        # Uniforme à moins de `portee_m` du carré ; le tireur ne bouge pas pendant l'épisode.
        o = rng.uniform(-w.portee_m, s + w.portee_m, 2)
        t = debut
        for k in range(1 + rng.poisson(w.tirs_en_plus)):
            if k:
                t += (rng.uniform(0.25, 1) if rng.random() < w.part_doubles
                      else rng.uniform(1, 120))  # fmt: skip
            heures.append(t)
            d = np.linalg.norm(lieux - o, axis=1)
            entendu = rng.random(4) < 1 / (1 + np.exp((d - w.portee_m) / (w.portee_m / 5)))
            for m in np.flatnonzero(entendu):
                niveau = -20 * np.log10(max(d[m], 10) / 10) + rng.normal(0, 2)
                lignes.append((m, t + d[m] / R.VITESSE_SON, niveau, n, False))
                if rng.random() < w.part_echos:
                    retard, baisse = rng.uniform(*w.echo_retard_s), rng.uniform(*w.echo_baisse_db)
                    lignes.append((m, t + d[m] / R.VITESSE_SON + retard, niveau - baisse, n, True))
            n += 1
    for m in range(4):
        for t in rng.uniform(0, SEMAINE, rng.poisson(7 * w.fausses_par_jour)):
            lignes.append((m, t, rng.uniform(-45, -20), -1, False))
    for t in rng.uniform(0, SEMAINE, rng.poisson(w.reperes)):
        angle, loin = rng.uniform(0, 2 * np.pi), rng.uniform(0, 3000)
        d = np.linalg.norm(lieux - s / 2 - loin * np.array([np.cos(angle), np.sin(angle)]), axis=1)
        marques += [(m, t + d[m] / R.VITESSE_SON) for m in range(4) if rng.random() < 0.8]
    det = pd.DataFrame(lignes, columns=["m", "t", "niveau", "vrai", "est_echo"])
    rep = pd.DataFrame(marques, columns=["m", "t"]).astype({"m": int, "t": float})
    for x in (det, rep):
        m = x["m"].to_numpy(int)
        x["t"] = a[m] * (x["t"] + rng.normal(0, w.bruit_s, len(x))) + b[m]
        x["micro"] = np.array(noms)[m]
    if w.ecoute_s:  # chaque enregistreur suit le programme à sa propre horloge
        det, rep = (x[x["t"] % 1800 < w.ecoute_s] for x in (det, rep))
    if w.fenetre_s:
        det = det.assign(t=(det["t"] // w.fenetre_s + 0.5) * w.fenetre_s)
        det = det.sort_values("niveau", ascending=False).drop_duplicates(["micro", "t"])
    h = R.Horloges(dict(zip(noms, a, strict=True)), dict(zip(noms, b, strict=True)),
                   dict.fromkeys(noms, 0), {})  # fmt: skip
    return det.reset_index(drop=True), rep, dist, h, np.array(heures)


def reglages(w: Monde) -> R.Reglages:
    r = R.Reglages(incertitude_s=w.borne_s)
    return replace(r, precision_s=w.fenetre_s, echo_s=0.0) if w.fenetre_s else r


def compter(w: Monde, rng: np.random.Generator) -> list[dict]:
    """Une ligne par méthode.

    `comptes`, `doubles`, `fusions`, `episodes_comptes` : sans les événements faits seulement de
    fausses détections, que la vérité permet d'ôter (une écoute parfaite). `rendus`,
    `episodes_rendus` : tout ce que la méthode rend, fausses détections comprises.
    """
    det, rep, dist, vraies, heures = semaine(w, rng)
    r = reglages(w)
    noms = list(dist.index)
    neuves = R.Horloges(dict.fromkeys(noms, 1.0), dict.fromkeys(noms, 0.0),
                        {m: k for k, m in enumerate(noms)}, {})  # fmt: skip
    cale = R.caler(pd.concat([det[["micro", "t"]], rep[["micro", "t"]]]), dist, r)
    a_l_heure = det.assign(t=[float(cale.heure_commune(m, t)) for m, t in
                              zip(det["micro"], det["t"], strict=True)])  # fmt: skip

    def evenements(h, reg=r):
        return R.regrouper(det, dist, h, reg)["evenement"].sort_index().to_numpy()

    numeros = {
        "somme des micros": np.arange(len(det)),
        "fenêtre de 5 s, sans calage": R.fenetre_fixe(det, 5.0),
        "calage, puis fenêtre de 5 s": R.fenetre_fixe(a_l_heure, 5.0),
        "rafales, sans calage": evenements(neuves),
        "méthode complète": evenements(cale),
        "méthode sans tri des échos": evenements(cale, replace(r, echo_s=0.0)),
        "méthode, horloges parfaites": evenements(vraies),
    }
    vrai = det["vrai"].to_numpy()
    entendus = np.unique(vrai[vrai >= 0])
    paires = len(noms) * (len(noms) - 1) // 2
    justes = [abs(float(vraies.heure_commune(n, c.decalage + c.origine + c.derive * x + x))
                  - float(vraies.heure_commune(m, c.origine + x))) <= dist.loc[m, n] / R.VITESSE_SON
              + r.calage_s + w.fenetre_s for (m, n), c in cale.calages.items()
              for x in (0.0, SEMAINE)]  # fmt: skip
    commun = {"tires": len(heures), "paires": paires, "calees": len(cale.calages),
              "bouts_justes": int(sum(justes)), "groupes": len(set(cale.groupe.values())),
              "episodes_vrais": R.episodes(heures[entendus])}  # fmt: skip
    out = []
    for methode, x in numeros.items():
        g = det.assign(e=x)[vrai >= 0].groupby("e")["t"].min()
        out.append({"methode": methode, **commun, **R.erreurs(x, vrai),
                    "episodes_comptes": R.episodes(g), "rendus": len(np.unique(x)),
                    "episodes_rendus": R.episodes(det["t"].groupby(x).min())})  # fmt: skip
    un_seul = det[vrai >= 0].groupby("micro")["vrai"].nunique()
    out.append({"methode": "le micro qui en entend le plus", **commun, "audibles": len(entendus),
                "comptes": int(un_seul.max()) if len(un_seul) else 0, "doubles": 0,
                "fusions": 0})  # fmt: skip
    return out


def scenarios() -> dict[str, Monde]:
    b = Monde()
    return {
        "depart": b,
        **{f"espacement_{e}": replace(b, espacement_m=e) for e in (100, 250, 1000, 2000)},
        "sans_repere": replace(b, reperes=0),
        "peu_de_tirs": replace(b, episodes=3),
        "beaucoup_de_tirs": replace(b, episodes=50),
        "fausses_0": replace(b, fausses_par_jour=0),
        "fausses_20": replace(b, fausses_par_jour=20),
        "fausses_100": replace(b, fausses_par_jour=100),
        "echos_0": replace(b, part_echos=0),
        "echos_50": replace(b, part_echos=0.5),
        # Échos hors des seuils de la méthode (1,5 s et 6 dB).
        "echos_tardifs": replace(b, echo_retard_s=(0.15, 3)),
        "echos_forts": replace(b, echo_baisse_db=(1, 10)),
        "echos_durs": replace(b, part_echos=0.5, echo_retard_s=(0.15, 3), echo_baisse_db=(1, 10)),
        # Horloges plus fausses que la méthode ne le croit, puis borne exacte, puis trop large.
        "horloge_2min_ignoree": replace(b, horloge_s=120),
        "horloge_5min_ignoree": replace(b, horloge_s=300),
        "horloge_5min": replace(b, horloge_s=300, borne_s=600),
        "borne_10min": replace(b, borne_s=600),
        "borne_10min_sans_repere": replace(b, borne_s=600, reperes=0),
        "borne_10min_peu_de_sons": replace(b, borne_s=600, reperes=0, episodes=5),
        "programme_2min": replace(b, ecoute_s=120),
        "fenetres_5s": replace(b, fenetre_s=5),
    }


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--semaines", type=int, default=40)
    p.add_argument("--refaire", action="store_true", help="recalcule les scénarios déjà faits")
    p.add_argument("--seulement", nargs="+", choices=scenarios(), help="quelques scénarios")
    o = p.parse_args()
    dossier = SORTIE / f"simulation_{o.semaines}"
    dossier.mkdir(parents=True, exist_ok=True)
    debut = time.time()
    for nom, w in scenarios().items():
        sortie = dossier / f"{nom}.csv"
        if o.seulement and nom not in o.seulement:
            continue
        if sortie.exists() and not o.refaire:
            continue
        rng = np.random.default_rng([20270101, *nom.encode()])
        t = pd.DataFrame(
            [
                x | {"semaine": k}
                for k in range(o.semaines * (10 if w.ecoute_s else 1))
                for x in compter(w, rng)
            ]
        )
        t.to_csv(sortie, index=False)
        print(nom, f"{time.time() - debut:.0f} s", flush=True)
    bilan = []
    for nom in scenarios():
        if not (dossier / f"{nom}.csv").exists():
            continue
        t = pd.read_csv(dossier / f"{nom}.csv")
        for m, g in t.groupby("methode", sort=False):
            n, calees = g["audibles"].sum(), g["calees"].sum()
            # Intervalle à 95 % par tirage avec remise des semaines.
            k = np.random.default_rng(0).integers(0, len(g), (2000, len(g)))
            x = g[["comptes", "audibles"]].to_numpy()[k].sum(axis=1)
            x = x[x[:, 1] > 0]
            bas, haut = np.percentile(x[:, 0] / x[:, 1], [2.5, 97.5])
            bilan.append({"scenario": nom, "methode": m, "tirs_audibles": n,
                          "rapport": g["comptes"].sum() / n, "bas": bas, "haut": haut,
                          "doubles": g["doubles"].sum() / n, "fusions": g["fusions"].sum() / n,
                          "audibles_sur_tires": n / g["tires"].sum(),
                          "paires_calees": calees / g["paires"].sum(),
                          "calages_justes": g["bouts_justes"].sum() / max(1, 2 * calees),
                          "episodes": g["episodes_comptes"].sum(min_count=1)
                          / g["episodes_vrais"].sum(),
                          "rendus": g["rendus"].sum(min_count=1) / n,
                          "episodes_rendus": g["episodes_rendus"].sum(min_count=1)
                          / g["episodes_vrais"].sum(),
                          "semaines_exactes": (g["comptes"] == g["audibles"]).mean(),
                          "ecart_max": (g["comptes"] - g["audibles"]).abs().max(),
                          "semaines_sans_tir": (g["audibles"] == 0).mean()})  # fmt: skip
    bilan = pd.DataFrame(bilan)
    bilan.to_csv(dossier / "bilan.csv", index=False)
    print(bilan.round(3).to_string())


if __name__ == "__main__":
    main()
