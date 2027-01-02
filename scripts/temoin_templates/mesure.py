"""Scores par tirage de templates, AP, intervalles et verdict : commun aux atèles et aux tirs."""

from __future__ import annotations

import os
import sqlite3
import sys
from pathlib import Path

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "2")

RACINE = Path(__file__).resolve().parents[2]
_ETUDES = [RACINE / "scripts" / d for d in ("etude_kwata", "signal_tirs", "seuils_projets")]
for _d in (RACINE, *_ETUDES):
    if str(_d) not in sys.path:
        sys.path.insert(0, str(_d))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import temoin as T  # noqa: E402
from commun import logistique  # noqa: E402
from points_savane import vrais_points  # noqa: E402

SORTIE = RACINE / "rapports" / "swarm-janvier" / "temoin-templates"
GRAINE = 20270101
TAILLES = (1, 3, 8, 20)
C_TETE = 0.01


def connecter(base: Path) -> sqlite3.Connection:
    """Base d'un disque en lecture seule : `immutable`, pour ne créer aucun fichier à côté."""
    con = sqlite3.connect(f"file:{Path(base).as_posix()}?mode=ro&immutable=1", uri=True)
    con.row_factory = sqlite3.Row
    return con


def scores_templates(c: np.ndarray, fonds: np.ndarray, poids: np.ndarray, choix: np.ndarray):
    """(scores, scores des fonds) : corrélations à l'échelle de chaque template, puis maximum.
    `c` et `fonds` : sons × templates ; `choix` : colonnes tirées."""
    m, e = T.echelle(fonds[:, choix], poids)
    return ((c[:, choix] - m) / e).max(axis=1), ((fonds[:, choix] - m) / e).max(axis=1)


def unitaires(X: np.ndarray) -> np.ndarray:
    return X / np.maximum(np.linalg.norm(X, axis=1, keepdims=True), 1e-9)


def max_par_fichier(v: np.ndarray, fichier: np.ndarray, n: int) -> np.ndarray:
    """Maximum des lignes (fenêtres) de chaque fichier, numéroté de 0 à n − 1."""
    out = np.full((n, *v.shape[1:]), -np.inf, dtype=v.dtype)
    np.maximum.at(out, fichier, v)
    return out


def tete(X_pos, X_neg, groupes_neg, poids_neg):
    """Logistique apprise avec les exemples tirés et les fonds, à C imposé."""
    X = np.concatenate([X_pos, X_neg])
    y = np.r_[np.ones(len(X_pos)), np.zeros(len(X_neg))]
    g = np.r_[[f"p{i}" for i in range(len(X_pos))], groupes_neg]
    return logistique(X, y, g, np.r_[np.ones(len(X_pos)), poids_neg], c=C_TETE)[0]


def ap_poids(y: np.ndarray, s: np.ndarray, poids: np.ndarray) -> float:
    """Précision moyenne quand un son en représente `poids` (négatifs tirés au hasard dans un jeu) ;
    poids égaux : `commun.ap`. Ex æquo comptés ensemble."""
    ordre = np.argsort(-s, kind="stable")
    y, s, w = np.asarray(y)[ordre], s[ordre], poids[ordre]
    if y.min() == y.max():
        return float("nan")
    fins = np.append(np.flatnonzero(np.diff(s)), len(s) - 1)
    vrais, tous = np.cumsum(w * y)[fins], np.cumsum(w)[fins]
    return float((np.diff(vrais, prepend=0) * vrais / tous).sum() / vrais[-1])


def decision(s: np.ndarray, fonds: np.ndarray, poids: np.ndarray, y: np.ndarray):
    """(rappel, part des négatifs au-dessus) au seuil que 10 % des fonds dépassent."""
    haut = s > T.seuil(fonds, poids)
    return float(haut[y == 1].mean()), float(haut[y == 0].mean())


def points_justes(jeu, points) -> np.ndarray:
    """Points d'écoute, ceux de la savane ramenés à ses deux séances de tir et trois dates d'orage
    (`points_savane`). `jeu` : un nom, ou un par point ; un point s'écrit avec ou sans ce nom."""
    p = pd.Series(np.asarray(points)).astype(str)
    ici = np.broadcast_to(np.asarray(jeu) == "savane", len(p))
    nus = p[ici].str.removeprefix("savane/")
    p[ici] = vrais_points("savane/" + nus)
    return p.to_numpy()


# --- Résumé ---------------------------------------------------------------------------------------


def tirer_points(groupes, y, rng, par_classe: bool) -> np.ndarray:
    """Un tirage avec remise des points ; `par_classe` : points avec et sans positif à part."""
    codes, noms = pd.factorize(np.asarray(groupes))
    avec = np.zeros(len(noms), dtype=bool)
    avec[codes[np.asarray(y) == 1]] = True
    lots = [np.flatnonzero(avec), np.flatnonzero(~avec)] if par_classe else [np.arange(len(noms))]
    n = np.zeros(len(noms), dtype=int)
    for lot in lots:
        if len(lot):
            n += np.bincount(rng.choice(lot, len(lot)), minlength=len(noms))
    return np.repeat(np.arange(len(codes)), n[codes])


class Mesures:
    """Scores de tous les jeux jugés : {jeu : {y, groupe, poids,
    m: {(méthode, k): tirages × sons}}}."""

    def __init__(self, jeux: dict[str, dict], par_classe: bool):
        self.jeux, self.par_classe = jeux, par_classe

    def ap(self, cle) -> np.ndarray:
        """AP, tirages × jeux ; une méthode sans tirage n'a qu'une ligne."""
        cols = [[ap_poids(j["y"], s, j["poids"]) for s in j["m"][cle]] for j in self.jeux.values()]
        n = max(map(len, cols))
        return np.array([np.resize(c, n) for c in cols]).T

    def tirages(self, cles: list, n: int = 1000, par_son: tuple[str, ...] = ()) -> dict:
        """{clé : n AP moyennes des jeux}, points retirés et tirage de templates au hasard ; les
        mêmes points et le même tirage pour toutes les clés d'un passage. NaN si un jeu n'a plus
        qu'une classe. `par_son` : jeux dont on retire les sons, faute de plusieurs points."""
        rng = np.random.default_rng(GRAINE)
        out = {c: np.full(n, np.nan) for c in cles}
        for b in range(n):
            u = rng.random()
            vals = {c: [] for c in cles}
            for nom, j in self.jeux.items():
                g = np.arange(len(j["y"])) if nom in par_son else j["groupe"]
                i = tirer_points(g, j["y"], rng, self.par_classe)
                for c in cles:
                    s = j["m"][c]
                    vals[c].append(ap_poids(j["y"][i], s[int(u * len(s))][i], j["poids"][i]))
            for c in cles:
                out[c][b] = np.mean(vals[c])
        return out


def bornes(v: np.ndarray) -> tuple[float, float]:
    return tuple(np.nanquantile(v, [0.025, 0.975]))


def p_bilateral(d: np.ndarray) -> float:
    d = d[np.isfinite(d)]
    return min(1.0, 2 * (min((d <= 0).sum(), (d >= 0).sum()) + 1) / (len(d) + 1))


def holm(p: list[float]) -> list[float]:
    """p corrigées de Holm (1979), dans l'ordre donné."""
    ordre, out, plus = np.argsort(p), np.zeros(len(p)), 0.0
    for rang, i in enumerate(ordre):
        plus = max(plus, min(1.0, (len(p) - rang) * p[i]))
        out[i] = plus
    return out.tolist()


def enregistrer(chemin: Path, y, groupe, m: dict, poids=None) -> None:
    """Scores d'un jeu jugé, écrits d'un coup (reprise : un fichier présent est complet)."""
    tmp = chemin.with_name(f"{chemin.stem}.{os.getpid()}.tmp.npz")
    np.savez(tmp, y=y, groupe=np.asarray(groupe, dtype=str),
             poids=np.ones(len(y)) if poids is None else np.asarray(poids, float),
             **{f"{a}|{k}": np.asarray(v, np.float32) for (a, k), v in m.items()})  # fmt: skip
    os.replace(tmp, chemin)


def charger(cible: str) -> dict[str, dict]:
    jeux = {}
    for f in sorted(SORTIE.glob(f"{cible}_scores_*.npz")):
        z = np.load(f)
        m = {(c.split("|")[0], int(c.split("|")[1])): z[c] for c in z.files if "|" in c}
        jeu = f.stem.split("_scores_")[1]
        jeux[jeu] = {"y": z["y"], "groupe": points_justes(jeu, z["groupe"]),
                     "poids": z["poids"], "m": m}  # fmt: skip
    return jeux
