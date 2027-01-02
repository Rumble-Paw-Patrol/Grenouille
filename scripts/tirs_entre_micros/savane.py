"""Savane (Wirén et Nordenram 2025, CC BY 4.0) : instants des tirs, deux appareils réunis.

    uv run --no-sync python scripts/tirs_entre_micros/savane.py        (environ une minute)

Les extraits de 2 s portent dans leur nom leur seconde de début dans l'enregistrement d'origine, et
se recouvrent de 1 s : remis bout à bout, ils donnent des morceaux continus à l'horloge de chaque
appareil. Comme le jeu ne dit pas quel tir est lequel, la référence vient des sons eux-mêmes : deux
débuts brusques qui tombent au même instant à 0,1 s près, une fois l'écart d'horloge ajusté sur
toute la séance. L'essai cache ensuite cet écart (horloge faussée au hasard) et ne laisse que
quelques épisodes à la méthode. Lit `data/external/coups_de_feu/savane/`, écrit dans
`rapports/swarm-janvier/tirs-entre-micros/`.
"""

from __future__ import annotations

import argparse
import re
import wave
from pathlib import Path

import numpy as np
import pandas as pd
import regrouper as R
from scipy.ndimage import maximum_filter1d, uniform_filter1d
from scipy.signal import butter, sosfiltfilt

ROOT = Path(__file__).resolve().parents[2]
SAVANE = ROOT / "data" / "external" / "coups_de_feu" / "savane"
SORTIE = ROOT / "rapports" / "swarm-janvier" / "tirs-entre-micros"
ARMES = ("shotgun", "hunting_rifle_", "AR")
TAUX = 16000


def lire(p: Path) -> np.ndarray:
    with wave.open(str(p)) as w:
        if w.getframerate() != TAUX or w.getnchannels() != 1:
            raise ValueError(f"{p.name} : 16 kHz mono attendu")
        return np.frombuffer(w.readframes(w.getnframes()), "<i2").astype(np.float32) / 32768


def morceaux(dossier: Path) -> list[tuple[int, np.ndarray]]:
    """(seconde de début, son) de chaque suite d'extraits qui se touchent ou se recouvrent."""
    debuts = {int(re.search(r"from_(\d+)s_to", p.name)[1]): p for p in dossier.glob("*.wav")}
    out: list[tuple[int, np.ndarray]] = []
    for s in sorted(debuts):
        x = lire(debuts[s])
        if out and s <= out[-1][0] + len(out[-1][1]) // TAUX:
            d, y = out[-1]
            commun = len(y) - (s - d) * TAUX
            if commun and not np.array_equal(y[-commun:], x[:commun]):
                raise ValueError(f"{debuts[s].name} : ne recouvre pas l'extrait précédent")
            out[-1] = (d, np.concatenate([y, x[commun:]]))
        else:
            out.append((s, x))
    return out


def instants(x: np.ndarray, saut_db: float = 12.0, fond_db: float = 8.0,
             calme_s: float = 0.1) -> tuple[np.ndarray, np.ndarray]:  # fmt: skip
    """Débuts brusques (s) et niveau (dB) : l'énergie de 5 ms monte de `saut_db` en 20 ms.

    Il faut aussi dépasser de `fond_db` le niveau médian du morceau. Un seul instant par `calme_s`.
    """
    y = sosfiltfilt(butter(4, [100, 4000], "bandpass", fs=TAUX, output="sos"), x)
    pas = TAUX // 1000
    e = uniform_filter1d(y**2, 5 * pas)[::pas]
    db = 10 * np.log10(np.maximum(e, 1e-12))
    avant = np.r_[np.full(20, db[0]), db[:-20]]
    monte = db - avant
    sommet = (monte >= saut_db) & (db >= np.median(db) + fond_db)
    sommet &= monte == maximum_filter1d(monte, 41)
    k = np.flatnonzero(sommet)
    garde: list[int] = []
    for i in k:
        if not garde or i - garde[-1] >= calme_s * 1000:
            garde.append(int(i))
    niveau = maximum_filter1d(db, 101)[garde] if garde else np.zeros(0)
    return np.array(garde) / 1000, niveau


def sons(distance: int) -> list[tuple[str, int, np.ndarray]]:
    """(arme, seconde de début, son) ; recopié une fois dans SORTIE, le disque externe est lent."""
    copie = SORTIE / f"savane_{distance}m.npz"
    if not copie.exists():
        SORTIE.mkdir(parents=True, exist_ok=True)
        np.savez(copie, **{f"{a.strip('_')}@{d}": x for a in ARMES
                           for d, x in morceaux(SAVANE / f"{a}{distance}m")})  # fmt: skip
    with np.load(copie) as z:
        return [(k.split("@")[0], int(k.split("@")[1]), z[k]) for k in z.files]


def detections(distance: int, **kw) -> pd.DataFrame:
    lignes = []
    for arme, debut, x in sons(distance):
        for t, n in zip(*instants(x, **kw), strict=True):
            lignes.append({"micro": f"{distance} m", "arme": arme, "t": debut + t, "niveau": n,
                           "morceau": debut})  # fmt: skip
    return pd.DataFrame(lignes).sort_values("t", ignore_index=True)


PAIRES = {"10 et 50 m": (10, 50), "150 et 350 m": (150, 350)}
ACCORD = 0.1  # s


def reference(a: pd.DataFrame, b: pd.DataFrame, trajet_s: float):
    """Numéro de tir de chaque détection (−1 : entendue d'un seul appareil), et le calage."""
    c = R.caler_paire(a["t"], b["t"], trajet_s, R.Reglages(incertitude_s=600))
    attendu = a["t"] + c.decalage + c.derive * (a["t"] - c.origine)
    m = np.abs(b["t"].to_numpy()[None, :] - attendu.to_numpy()[:, None])
    va, vb = np.full(len(a), -1), np.full(len(b), -1)
    ecarts = []
    for i in range(len(a)):
        j = int(np.argmin(m[i]))
        if m[i, j] <= ACCORD and int(np.argmin(m[:, j])) == i:
            va[i] = vb[j] = i
            ecarts.append(b["t"].iloc[j] - attendu.iloc[i])
    return va, vb, c, np.array(ecarts)


def stabilite(a: pd.DataFrame, b: pd.DataFrame, trajet_s: float, c: R.Calage) -> list[float]:
    """Écart (ms), aux deux bouts de la séance, si l'on ne cale que sur une moitié des sons de `a`.

    L'heure vraie est inconnue : c'est un contrôle de stabilité, pas l'erreur du calage.
    """
    out, bouts = [], a["t"].iloc[[0, -1]].to_numpy()
    for x in (a["t"][: len(a) // 2], a["t"][len(a) // 2 :]):
        d = R.caler_paire(x, b["t"], trajet_s, R.Reglages(incertitude_s=600))
        for t in bouts:
            out.append(
                float("nan")
                if d is None
                else 1000
                * abs(
                    d.decalage
                    + d.derive * (t - d.origine)
                    - c.decalage
                    - c.derive * (t - c.origine)
                )
            )
    return out


def juger(numero, echo, va, vb) -> dict[str, int]:
    """Sons communs comptés deux fois ; paires réunies à tort (échos à part)."""
    numero, echo = np.asarray(numero), np.asarray(echo, bool)
    ea, eb = numero[: len(va)], numero[len(va) :]
    pa, pb = ~echo[: len(va)], ~echo[len(va) :]
    la, lb = dict(zip(va[va >= 0], ea[va >= 0], strict=True)), dict(
        zip(vb[vb >= 0], eb[vb >= 0], strict=True))  # fmt: skip
    doubles = sum(la[v] != lb[v] for v in la)
    qui = dict(zip(eb[pb], vb[pb], strict=True))
    fausses = sum(
        e in qui and not (v >= 0 and qui[e] == v) for e, v in zip(ea[pa], va[pa], strict=True)
    )
    return {"communs": len(la), "doubles": int(doubles), "fausses_paires": int(fausses)}


def essai(nom: str, tirages: int, rng: np.random.Generator, det: dict) -> list[dict]:
    pres, loin = PAIRES[nom]
    a, b = det[pres], det[loin]
    va, vb, c, _ = reference(a, b, abs(loin - pres) / R.VITESSE_SON)
    # Le second appareil est remis à l'heure du premier ; les épisodes se comptent à cette heure.
    tb = c.origine + (b["t"].to_numpy() - c.decalage - c.origine) / (1 + c.derive)
    t = np.r_[a["t"].to_numpy(), tb]
    v = np.r_[va, vb]
    micro = np.r_[np.zeros(len(a), int), np.ones(len(b), int)]
    niveau = np.r_[a["niveau"].to_numpy(), b["niveau"].to_numpy()]
    ordre = np.argsort(t)
    ep = np.empty(len(t), int)
    ep[ordre] = R._episodes(t[ordre], 15.0)
    utiles = np.unique(ep[v >= 0])
    dist = pd.DataFrame(abs(loin - pres) * (1 - np.eye(2)), index=["a", "b"], columns=["a", "b"])
    lignes = []
    for k in (1, 2, 3, 5, 10, len(utiles)):
        if k > len(utiles):
            continue
        for _ in range(tirages):
            d0 = rng.integers(0, len(utiles) - k + 1)
            dans = (ep >= utiles[d0]) & (ep <= utiles[d0 + k - 1])
            ia, ib = (np.flatnonzero(dans & (micro == m)) for m in (0, 1))
            ecart, derive = rng.uniform(-60, 60), rng.uniform(-40e-6, 40e-6)
            d = pd.DataFrame({
                "micro": ["a"] * len(ia) + ["b"] * len(ib),
                "t": np.r_[t[ia], t[ib] + ecart + derive * (t[ib] - c.origine)],
                "niveau": np.r_[niveau[ia], niveau[ib]]})  # fmt: skip
            r = R.Reglages()
            cale = R.caler(d, dist, r)
            seul = R.Horloges(dict.fromkeys("ab", 1.0), dict.fromkeys("ab", 0.0),
                              {"a": 0, "b": 1}, {})  # fmt: skip
            rien = np.zeros(len(d), bool)
            numeros = {"sans regrouper": (np.arange(len(d)), rien),
                       "fenêtre de 5 s": (R.fenetre_fixe(d, 5), rien)}  # fmt: skip
            for methode, h in (("rafales, horloges non calées", seul), ("méthode complète", cale)):
                x = R.regrouper(d, dist, h, r).sort_index()
                numeros[methode] = (x["evenement"].to_numpy(), x["echo"].to_numpy())
            for methode, (x, echo) in numeros.items():
                lignes.append({"seance": nom, "episodes": k, "methode": methode,
                               "cale": bool(cale.calages),
                               **juger(x, echo, v[ia], v[ib])})  # fmt: skip
    return lignes


def faux_calages(det: dict, tirages: int, rng: np.random.Generator) -> tuple[int, int]:
    """Calages acceptés à tort : 10 et 150 m (deux séances), le second étant décalé au hasard."""
    a, b = det[10]["t"].to_numpy(), det[150]["t"].to_numpy()
    b = b[b < 3500]
    n = 0
    for _ in range(tirages):
        x = (b - b.min() + rng.uniform(0, np.ptp(b))) % np.ptp(b) + a.min()
        n += R.caler_paire(a, x, 140 / R.VITESSE_SON) is not None
    return n, tirages


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--tirages", type=int, default=200)
    n = p.parse_args().tirages
    det = {d: detections(d) for d in (10, 50, 150, 350)}
    rng = np.random.default_rng(20270101)
    bilan, lignes = [], []
    for nom, (x, y) in PAIRES.items():
        ab = pd.concat([det[x], det[y]], ignore_index=True)
        dist = pd.DataFrame(abs(y - x) * (1 - np.eye(2)), *[[f"{x} m", f"{y} m"]] * 2)
        reg = R.Reglages(incertitude_s=600)
        tout = R.regrouper(ab, dist, R.caler(ab, dist, reg), reg)
        va, vb, c, e = reference(det[x], det[y], abs(y - x) / R.VITESSE_SON)
        bilan.append({"seance": nom, "detections": len(va) + len(vb),
                      "communs": int((va >= 0).sum()),
                      "evenements": tout["evenement"].nunique(),
                      "echos": int(tout["echo"].sum()),
                      "seuls_pres": int((va < 0).sum()), "seuls_loin": int((vb < 0).sum()),
                      "decalage_s": c.decalage, "derive_ppm": c.derive * 1e6,
                      "ecart_median_ms": 1000 * np.median(np.abs(e)),
                      "ecart_p95_ms": 1000 * np.percentile(np.abs(e), 95),
                      "communs_calage": c.communs, "p": c.p,
                      "moities_ms": " ".join(f"{s:.0f}" for s in stabilite(
                          det[x], det[y], abs(y - x) / R.VITESSE_SON, c))})  # fmt: skip
        lignes += essai(nom, n, rng, det)
    bilan = pd.DataFrame(bilan)
    t = pd.DataFrame(lignes)
    g = t.groupby(["seance", "episodes", "methode"], sort=False)[
        ["cale", "communs", "doubles", "fausses_paires"]].sum().reset_index()  # fmt: skip
    g["calage_reussi"] = g.pop("cale") / n
    g["part_doubles"] = g["doubles"] / g["communs"]
    g["part_fausses"] = g["fausses_paires"] / g["communs"]
    faux = faux_calages(det, 5 * n, rng)
    bilan["temoin_faux_calages"] = f"{faux[0]}/{faux[1]}"
    SORTIE.mkdir(parents=True, exist_ok=True)
    bilan.to_csv(SORTIE / "savane_bilan.csv", index=False)
    g.to_csv(SORTIE / "savane_essai.csv", index=False)
    print(bilan.T.to_string(), g.round(3).to_string(), sep="\n\n")


if __name__ == "__main__":
    main()
