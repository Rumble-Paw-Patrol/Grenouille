"""Rejoue les premières écoutes d'un projet neuf sur les jeux publics étiquetés (PROTOCOLE.md).

Lit les données de scripts/banc_projets/extraire_projets.py, sans rien ouvrir d'autre. Écrit un
fichier par terrain, fréquence et répétition dans `<sortie>/essais[_C…]/` ; un fichier déjà écrit
n'est pas refait, et le programme s'arrête de lui-même après `--minutes`.

    uv run --no-sync python scripts/ecoute_guidee/simuler.py --terrain belize
    uv run --no-sync python scripts/ecoute_guidee/simuler.py --terrain belize --C 0.1 --paliers 100
    uv run --no-sync python scripts/ecoute_guidee/simuler.py --terrain belize --frequences 1000
    uv run --no-sync python scripts/ecoute_guidee/simuler.py --terrain belize --controle
    uv run --no-sync python scripts/ecoute_guidee/simuler.py --terrain belize --frequence-kit 200
    uv run --no-sync python scripts/ecoute_guidee/simuler.py --terrain belize --suite
"""

from __future__ import annotations

import argparse
import os
import sys
import time
from dataclasses import dataclass
from pathlib import Path

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "2")  # machine partagée ; avant numpy

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

ICI = Path(__file__).resolve().parent
ROOT = ICI.parents[1]
for _d in (ROOT, ICI, ROOT / "scripts" / "banc_projets"):
    if str(_d) not in sys.path:
        sys.path.append(str(_d))

import regles as R  # noqa: E402

SORTIE = ROOT / "rapports" / "swarm-janvier" / "ecoute-guidee"  # non versionné
# terrain : (projet, publication, rôle)
TERRAINS = {
    "belize": ("Gunshot", "belize", "principal"),
    "coarsesoundnet": ("Rain", "coarsesoundnet", "principal"),
    "edansa": ("Rain", "edansa", "principal"),
    "savane": ("Gunshot", "savane", "secondaire"),
    "hardrain": ("Rain", "hardrain", "secondaire"),
    "tierstimmenarchiv": ("Kwata", "tierstimmenarchiv", "exploratoire"),
    "inaturalist": ("Kwata", "inaturalist", "exploratoire"),
}
FREQUENCES = (0.01, 0.05)
PALIERS = (25, 50, 100, 200, 400)
REPETITIONS = 20
C = 0.001
SUITE = ("hasard", "melange", "file_kit", *R.SUITES)  # règles comparées après cent écoutes
MIS_DE_COTE = 0.30  # part des points d'écoute gardés pour juger, terrains principaux
JUGES_MAX = 1500  # fichiers jugés au plus, par jeu


@dataclass
class Extraits:
    """Des extraits (fichiers, ou fenêtres pour Kwata) et leurs fenêtres, rangées extrait par
    extrait : `debut[i]` est la première ligne de `X` de l'extrait i."""

    table: pd.DataFrame  # jeu, source, point, y, perch, fichier
    X: np.ndarray
    debut: np.ndarray

    def __post_init__(self) -> None:
        self.nombre = np.diff(np.append(self.debut, len(self.X)))

    def lignes(self, i: np.ndarray) -> np.ndarray:
        n = self.nombre[i]
        decale = np.arange(n.sum()) - np.repeat(np.cumsum(n) - n, n)
        return np.repeat(self.debut[i], n) + decale

    def prendre(self, i: np.ndarray) -> Extraits:
        n = self.nombre[i]
        return Extraits(self.table.iloc[i].reset_index(drop=True), self.X[self.lignes(i)],
                        np.cumsum(n) - n)  # fmt: skip

    def noter(self, tete) -> np.ndarray:
        """Note d'un extrait : la plus haute de ses fenêtres."""
        w = tete.coef / tete.scale
        return np.maximum.reduceat(self.X @ w + (tete.intercept - tete.mean @ w), self.debut)

    def resumer(self) -> np.ndarray:
        """Embedding moyen de chaque extrait, normé puis réduit à quelques composantes."""
        from sklearn.decomposition import PCA

        M = np.add.reduceat(self.X, self.debut) / self.nombre[:, None]
        M /= np.linalg.norm(M, axis=1, keepdims=True)
        k = min(R.COMPOSANTES, *M.shape)
        return PCA(k, svd_solver="randomized", random_state=0).fit_transform(M)


def assembler(f: pd.DataFrame, X: np.ndarray, note: np.ndarray, par_fenetre: bool) -> Extraits:
    f = f.reset_index(drop=True).assign(perch=note, fichier=f["recording_id"].to_numpy())
    cle = np.arange(len(f)) if par_fenetre else pd.factorize(f["recording_id"])[0]
    o = np.argsort(cle, kind="stable")
    f, cle = f.iloc[o], cle[o]
    debut = np.flatnonzero(np.r_[True, np.diff(cle) != 0])
    t = f.groupby(cle, sort=True).agg(
        jeu=("jeu", "first"), source=("source", "first"), point=("point", "first"),
        y=("y", "first"), perch=("perch", "max"), fichier=("fichier", "first"),
    )  # fmt: skip
    return Extraits(t.reset_index(drop=True), np.asarray(X[o], dtype=np.float32), debut)


def charger(nom: str) -> tuple[Extraits, Extraits, pd.DataFrame]:
    """(terrain, jeux d'ailleurs où juger, paires de fichiers presque identiques)."""
    import projets as P

    projet, source, _ = TERRAINS[nom]
    P.choisir(projet)
    f, X = P.charger(projet, P.PERCH)
    logits = pd.read_parquet(P.dossier(projet) / "donnees" / "logits.parquet")
    note = f["window_id"].map(logits.set_index("window_id")[P.REFERENCES[projet]]).to_numpy(float)
    if not np.isfinite(note).all():
        raise ValueError(f"{projet} : des fenêtres sans note de Perch")
    dedans = np.flatnonzero((f["source"] == source).to_numpy())
    terrain = assembler(f.iloc[dedans], X[dedans], note[dedans], projet == "Kwata")
    e = P.fichiers(projet)
    e = e[e["note"] & (e["source"] != source)]
    gardes = e.groupby("jeu", group_keys=False)[["y"]].apply(
        lambda g: g.sample(min(JUGES_MAX, len(g)), random_state=0)).index  # fmt: skip
    dehors = np.flatnonzero(f["recording_id"].isin(gardes).to_numpy())
    ailleurs = assembler(f.iloc[dehors], X[dehors], note[dehors], False)
    return terrain, ailleurs, P.voisins(projet)


def rarefier(y: np.ndarray, part: float, rng) -> np.ndarray:
    """Lignes gardées (triées) : tous les extraits sans la cible, et assez d'extraits avec, tirés
    au hasard, pour qu'elle occupe `part` du terrain."""
    sans, avec = np.flatnonzero(y == 0), np.flatnonzero(y == 1)
    n = round(len(sans) * part / (1 - part))
    if not 1 <= n <= len(avec):
        raise ValueError(f"{n} extraits avec la cible demandés, {len(avec)} disponibles")
    return np.sort(np.concatenate([sans, rng.choice(avec, n, replace=False)]))


def ap(y: np.ndarray, notes: np.ndarray) -> float:
    """Précision moyenne, ex æquo comptés ensemble : `average_precision_score` de scikit-learn, sans
    ses contrôles d'entrée, qui prenaient le tiers du temps."""
    o = np.argsort(-notes, kind="stable")
    fin = np.flatnonzero(np.r_[np.diff(notes[o]) != 0, True])
    trouves = np.cumsum(y[o])[fin]
    return float(np.sum(np.diff(trouves, prepend=0) * trouves / (fin + 1)) / trouves[-1])


def precision_par_publication(table: pd.DataFrame, notes: np.ndarray | None) -> dict[str, float]:
    """AP par jeu, puis moyenne par publication. Sans modèle (`notes` None) : celle du hasard, la
    part de positifs."""
    y, par_source = table["y"].to_numpy(), {}
    for (source, _), i in table.groupby(["source", "jeu"]).indices.items():
        if 0 < y[i].sum() < len(i):
            v = y[i].mean() if notes is None else ap(y[i], np.asarray(notes)[i])
            par_source.setdefault(source, []).append(v)
    return {s: float(np.mean(v)) for s, v in par_source.items()}


def precision_moyenne(table: pd.DataFrame, notes: np.ndarray | None, sans=()) -> float:
    """Moyenne à poids égal entre publications, sauf celles de `sans`."""
    v = [v for s, v in precision_par_publication(table, notes).items() if s not in sans]
    return float(np.mean(v)) if v else np.nan


def apprendre(e: Extraits, pris: np.ndarray, reglage: float):
    from kit.heads.head import fit_logistic

    y = e.table["y"].to_numpy()[pris]
    if y.min() == y.max():
        return None
    return fit_logistic(e.X[e.lignes(pris)], np.repeat(y, e.nombre[pris]), reglage)


def separer(complet: Extraits, part: float, rng) -> tuple[np.ndarray, np.ndarray]:
    """(terrain, mis de côté) : des points d'écoute entiers mis de côté, tels qu'il reste assez de
    positifs pour la fréquence `part` et des deux classes à juger."""
    t = complet.table
    points = np.sort(t["point"].unique())
    for _ in range(200):
        cote = t["point"].isin(rng.permutation(points)[: round(MIS_DE_COTE * len(points))])
        reste, juge = t["y"][~cote], t["y"][cote]
        besoin = round((reste == 0).sum() * part / (1 - part))
        if 1 <= besoin <= reste.sum() and 10 <= juge.sum() <= len(juge) - 10:
            return np.flatnonzero(~cote), np.flatnonzero(cote)
    raise ValueError("aucune séparation des points d'écoute ne convient")


def une_repetition(
    nom: str, complet: Extraits, ailleurs: Extraits, voisins: pd.DataFrame, reduit: np.ndarray,
    part: float, graine: int, paliers, reglage: float = C, plans: bool = False,
    seules: tuple[str, ...] | None = None,
) -> pd.DataFrame:  # fmt: skip
    """Une ligne par règle et par palier, sur un même terrain tiré au hasard. `seules` : ces règles
    seulement, avec les graines qu'elles auraient parmi toutes."""
    role = TERRAINS[nom][2]
    rng = np.random.default_rng([graine, round(1000 * part)])
    garde, cote = np.arange(len(complet.table)), np.array([], dtype=int)
    if role == "principal":
        garde, cote = separer(complet, part, rng)
    garde = garde[rarefier(complet.table["y"].to_numpy()[garde], part, rng)]
    e = complet.prendre(garde)
    meme = None
    if len(cote):  # un fichier presque identique à un du terrain ne sert pas à juger
        noms = set(e.table["fichier"])
        proches = set(voisins.loc[voisins["a"].isin(noms), "b"])
        proches |= set(voisins.loc[voisins["b"].isin(noms), "a"])
        meme = complet.prendre(cote[~complet.table["fichier"].iloc[cote].isin(proches)])
    y, point = e.table["y"].to_numpy(), e.table["point"].to_numpy()

    def noter(pris: np.ndarray) -> np.ndarray | None:
        tete = apprendre(e, pris, reglage)
        return None if tete is None else e.noter(tete)

    terrain = R.Terrain(e.table["perch"].to_numpy(), point, reduit[garde],
                        rng.permutation(len(y)), noter)  # fmt: skip
    utiles = [n for n in paliers if n <= len(y) / 2]
    regles = [r for r in R.REGLES if role == "principal" or r not in R.PAR_POINT]
    # à la fin : les graines des autres ne bougent pas
    regles += list(R.PLANS) if plans else []
    regles += list(R.SUITES) if seules else []
    import projets as P

    propre = {"sans": P.CONTAMINES_PERCH}  # sons que Perch a appris, écartés du second jugement
    lignes = []
    for i, regle in enumerate(regles):
        if seules and regle not in seules:
            continue
        tirages = R.derouler(regle, terrain, utiles, np.random.default_rng([graine, i, 7]))
        for n, tirage in tirages.items():
            pris = tirage.pris
            if len(np.unique(pris)) != n:
                raise RuntimeError(f"{regle} : {len(np.unique(pris))} extraits au lieu de {n}")
            tete = apprendre(e, pris, reglage)
            dehors = None if tete is None else ailleurs.noter(tete)
            bas, haut = (R.intervalle(tirage, y, len(y)) if regle in
                         ("hasard", "melange", "recette") else (np.nan, np.nan))  # fmt: skip
            lignes.append({
                "terrain": nom, "part": part, "graine": graine, "C": reglage, "regle": regle,
                "ecoutes": n, "extraits": len(y), "vrai": y.mean(), "positifs": int(y[pris].sum()),
                "points_positifs": len(set(point[pris][y[pris] == 1])),
                "naive": y[pris].mean(), "corrigee": R.frequence(tirage, y),
                "bas": bas, "haut": haut,
                "ap_ailleurs": precision_moyenne(ailleurs.table, dehors),
                "ap_propre": precision_moyenne(ailleurs.table, dehors, **propre),
                "perch_propre": precision_moyenne(
                    ailleurs.table, ailleurs.table["perch"], **propre),
                "ap_meme": np.nan if meme is None else precision_moyenne(
                    meme.table, None if tete is None else meme.noter(tete)),
                "perch_ailleurs": precision_moyenne(ailleurs.table, ailleurs.table["perch"]),
                "perch_meme": np.nan if meme is None else precision_moyenne(
                    meme.table, meme.table["perch"]),
                "chance_ailleurs": precision_moyenne(ailleurs.table, None),
                "chance_meme": np.nan if meme is None else precision_moyenne(meme.table, None),
                **{f"ap_chez_{s}": v
                   for s, v in precision_par_publication(ailleurs.table, dehors).items()},
            })  # fmt: skip
    return pd.DataFrame(lignes)


def frequences(
    nom: str, complet: Extraits, reduit: np.ndarray, part: float, repetitions: int,
    paliers=(50, 100, 200), varie: int = 100,
) -> pd.DataFrame:  # fmt: skip
    """La fréquence estimée, seule : sans tête à apprendre, elle se refait des centaines de fois.
    Mêmes terrains au hasard que `une_repetition`, autres graines. Les groupes de `varie` sont longs
    à faire : `varie` répétitions seulement."""
    lignes = []
    y_tous, perch = complet.table["y"].to_numpy(), complet.table["perch"].to_numpy()
    point = complet.table["point"].to_numpy()
    for graine in range(repetitions):
        rng = np.random.default_rng([graine, round(1000 * part), 11])
        garde = separer(complet, part, rng)[0]
        garde = garde[rarefier(y_tous[garde], part, rng)]
        y = y_tous[garde]
        t = R.Terrain(perch[garde], point[garde], reduit[garde], rng.permutation(len(y)))
        for regle in ("hasard", "melange", "recette", "etale", "strates", "varie"):
            if regle == "varie" and graine >= varie:
                continue
            for n in paliers:
                if n > len(y) / 2:
                    continue
                tirage = R.STATIQUES[regle](t, n, rng)
                bas, haut = (R.intervalle(tirage, y, len(y))
                             if regle in ("hasard", "melange", "recette") else (np.nan, np.nan))
                lignes.append((nom, part, graine, regle, n, y.mean(), R.frequence(tirage, y),
                               bas, haut))  # fmt: skip
    return pd.DataFrame(lignes, columns=["terrain", "part", "graine", "regle", "ecoutes", "vrai",
                                         "corrigee", "bas", "haut"])  # fmt: skip


def frequence_kit(
    nom: str, complet: Extraits, part: float, repetitions: int, n: int = 100, fin: float = np.inf,
) -> pd.DataFrame:  # fmt: skip
    """La fréquence tirée de la file du kit, selon la formule : celle du protocole, puis avec la
    seule part au hasard du dernier lot, puis avec en plus la chance de chaque point d'écoute.
    `file_simple` est la même file, sa part au hasard tirée sans regarder les points."""
    lignes = []
    for graine in range(repetitions):
        if time.time() > fin:
            raise SystemExit(f"{nom} {part:g} : temps écoulé à la répétition {graine}")
        rng = np.random.default_rng([graine, round(1000 * part), 13])
        garde = separer(complet, part, rng)[0]
        e = complet.prendre(garde[rarefier(complet.table["y"].to_numpy()[garde], part, rng)])
        y = e.table["y"].to_numpy()

        def noter(pris, e=e):
            tete = apprendre(e, pris, C)
            return None if tete is None else e.noter(tete)

        t = R.Terrain(e.table["perch"].to_numpy(), e.table["point"].to_numpy(), None,
                      rng.permutation(len(y)), noter)  # fmt: skip
        for i, regle in enumerate(("file_kit", "file_simple")):
            tir = R.derouler(regle, t, (n,), np.random.default_rng([graine, i, 17]))[n]
            lot, point = R.frequence_lots(tir, y, len(y))
            lignes.append((nom, part, graine, regle, n, y.mean(), R.frequence(tir, y), lot, point))
    return pd.DataFrame(lignes, columns=["terrain", "part", "graine", "regle", "ecoutes", "vrai",
                                         "protocole", "dernier_lot", "dernier_lot_points"])


def main(argv: list[str] | None = None) -> int:
    a = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    a.add_argument("--terrain", required=True, choices=TERRAINS)
    a.add_argument("--repetitions", type=int, default=REPETITIONS)
    a.add_argument("--C", type=float, default=C)
    a.add_argument("--paliers", type=int, nargs="+", default=list(PALIERS))
    a.add_argument("--minutes", type=float, default=9.0)
    a.add_argument("--frequences", type=int, default=0, metavar="N",
                   help="N répétitions de la seule fréquence estimée, sans tête")  # fmt: skip
    a.add_argument("--frequence-kit", type=int, default=0, metavar="N",
                   help="N répétitions de la fréquence tirée de la file du kit")  # fmt: skip
    a.add_argument("--controle", action="store_true",
                   help="à 100 écoutes : plans des files prêtes, AP sans ESC-50")  # fmt: skip
    a.add_argument("--suite", action="store_true",
                   help="de 100 à 400 écoutes : la suite des cent premières")  # fmt: skip
    a.add_argument("--sortie", type=Path, default=SORTIE)
    o = a.parse_args(argv)
    debut = time.time()
    if o.frequences:
        complet = charger(o.terrain)[0]
        reduit, dossier = complet.resumer(), o.sortie / "frequences"
        dossier.mkdir(parents=True, exist_ok=True)
        pd.concat([frequences(o.terrain, complet, reduit, p, o.frequences) for p in FREQUENCES]
                  ).to_parquet(dossier / f"{o.terrain}.parquet", index=False)  # fmt: skip
        print(f"{o.terrain} : fréquences, {time.time() - debut:.0f} s", flush=True)
        return 0
    if o.frequence_kit:
        complet, dossier = charger(o.terrain)[0], o.sortie / "frequences_kit"
        dossier.mkdir(parents=True, exist_ok=True)
        fin = debut + 60 * o.minutes
        for p in FREQUENCES:
            cible = dossier / f"{o.terrain}_{p:g}.csv"
            if not cible.exists():
                frequence_kit(o.terrain, complet, p, o.frequence_kit, fin=fin).to_csv(
                    cible, index=False)  # fmt: skip
            print(f"{o.terrain} {p:g} : file du kit, {time.time() - debut:.0f} s", flush=True)
        return 0
    if o.controle:
        o.paliers = [100]
    if o.suite:
        o.paliers = [100, 200, 400]
    dossier = o.sortie / ("essais" if o.C == C else f"essais_C{o.C:g}")
    dossier = o.sortie / "controle" if o.controle else dossier
    dossier = o.sortie / "suite" if o.suite else dossier
    dossier.mkdir(parents=True, exist_ok=True)
    faits = {(p, g): dossier / f"{o.terrain}_{p:g}_{g:02d}.csv"
             for g in range(o.repetitions) for p in FREQUENCES}  # fmt: skip
    reste = {c: f for c, f in faits.items() if not f.exists()}
    if reste:
        complet, ailleurs, voisins = charger(o.terrain)
        reduit = complet.resumer()
        print(f"{o.terrain} : données lues en {time.time() - debut:.0f} s", flush=True)
    for (part, graine), cible in reste.items():
        if time.time() - debut > 60 * o.minutes:
            break
        t0 = time.time()
        t = une_repetition(o.terrain, complet, ailleurs, voisins, reduit, part, graine, o.paliers,
                           o.C, o.controle, SUITE if o.suite else None)
        t.to_csv(cible.with_suffix(".tmp"), index=False)
        cible.with_suffix(".tmp").replace(cible)
        print(f"{o.terrain} {part:g} n°{graine} : {time.time() - t0:.0f} s", flush=True)
    manquent = sum(not f.exists() for f in faits.values())
    print(f"{o.terrain} : {len(faits) - manquent} sur {len(faits)} ; "
          + ("terminé" if not manquent else "relancer la même commande"), flush=True)  # fmt: skip
    return 0 if not manquent else 3


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
