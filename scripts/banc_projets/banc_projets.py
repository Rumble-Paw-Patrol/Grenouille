"""Étape 2 du banc des projets : toutes les têtes × trois encodeurs × plans de validation croisée.

    uv run --no-sync python scripts/banc_projets/banc_projets.py --projet Gunshot --etat
    uv run --no-sync python scripts/banc_projets/banc_projets.py --projet Tous --processus 4

Protocole : PROTOCOLE.md. Données : extraire_projets.py d'abord. Aucune tête n'est modifiée ni
bridée : chacune est appelée par `noter` du banc d'A. blanci, qui appelle le kit.

- Première vague : les têtes de `kit/heads/registre.py` qui ne demandent pas de jetons, sur chaque
  encodeur. Seconde vague : régularisations, voisins, encodeurs réunis, et quatre suffixes après
  « | » : `centre-jeu` et `reduit-jeu` (moyenne, et écart-type, du jeu retirés, sans étiquette :
  méthode transductive), `sans-plafond` (toutes les fenêtres apprises), `reglage-par-jeu` (réglages
  internes choisis en écartant des publications entières, pas des points).
- Les concurrents sans entraînement (logits de Perch) ne se calculent pas ici : analyser_projets.py
  les lit.
- Reprise : un fichier par combinaison et par plan (`resultats/`), un par tour (`tours/`), écrits
  d'un coup, sous l'empreinte des données. Une erreur est rangée dans `erreurs/`, n'arrête pas le
  reste et est retentée au lancement suivant. `fige.json` garde les réglages, le code et les
  versions du premier lancement : s'ils changent, le banc refuse de mélanger (`--refiger` met les
  anciens résultats de côté).
- Machine : un fil de calcul par processus, du plus rapide au plus lent. `--priorite basse` (par
  défaut) ne prend que le temps laissé libre : sur une machine saturée, rien n'avance. Il faut alors
  `--priorite normale`. Le banc écrit une alerte quand ses processus n'ont presque pas de cœur.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib
import json
import os
import subprocess
import sys
import time
import traceback
from concurrent.futures import FIRST_COMPLETED, ProcessPoolExecutor, wait
from concurrent.futures.process import BrokenProcessPool
from functools import lru_cache
from importlib.metadata import version
from pathlib import Path

import numpy as np
import pandas as pd
import projets as P

B, C = P.B, P.C
Tache = B.Tache
B2, PERCH, B3 = P.ENCODEURS
ENSEMBLES = ((B2, PERCH), (PERCH, B3), (B2, B3), (B2, PERCH, B3))

# --- Seconde vague, fixée d'avance (raisons : PROTOCOLE.md) ---------------------------------------
REGULARISEES = (
    "logistic+R13", "logistic+R17", "logistic+R18", "logistic+R21", "logistic+R36=0.5",
    "logistic+R79", "gated+R42", "knn:k=5", "exemplar:k=5",
)  # fmt: skip
ADAPTEES = ("logistic", "lda_shrunk", "prototype", "svm_linear", "knn:k=5")
SANS_PLAFOND = ("logistic", "lda_shrunk", "prototype", "knn")
PAR_JEU = ("logistic", "logistic_to_prototype", "svm_linear")
BOUT_A_BOUT = ("logistic", "lda_shrunk", "prototype", "svm_linear", "logistic_to_prototype")
RANGS = ("logistic", "lda_shrunk", "prototype", "svm_linear")
VOISINAGE = ("knn", "exemplar")  # notées par paquets, avec ou sans « :k=… »
SIMILARITES = 16_000_000  # cases de la matrice notées × apprises d'un paquet (64 Mo en 32 bits)
SUFFIXES = ("centre-jeu", "reduit-jeu", "sans-plafond", "reglage-par-jeu")

COUTS = Path(__file__).with_name("couts.json")


def taches(
    projet: str, sortie: Path = P.SORTIE, vagues=(1, 2), plans=P.PLANS, encodeurs=None, tetes=None,
    sans_tetes=None,
) -> list[Tache]:  # fmt: skip
    """Toutes les combinaisons annoncées, filtrées. Sous trois sources notées (Kwata), le plan
    imbriqué n'existe pas. Sous trois sources à positifs (Kwata), `reglage-par-jeu` non plus : une
    source écartée, il n'en reste qu'une, et les scores seraient ceux de la tête nue."""
    par_jeu = PAR_JEU if len(_sources(projet, str(sortie))[1]) >= 3 else ()
    combos = [(1, e, t) for e in P.ENCODEURS for t in B.tetes_du_registre()]
    for e in P.ENCODEURS:
        combos += [(2, e, t) for t in REGULARISEES]
        combos += [(2, e, f"{t}|{a}") for t in ADAPTEES for a in ("centre-jeu", "reduit-jeu")]
        combos += [(2, e, f"{t}|sans-plafond") for t in SANS_PLAFOND]
        combos += [(2, e, f"{t}|reglage-par-jeu") for t in par_jeu]
    combos += [(2, "+".join(s), t) for s in ENSEMBLES for t in BOUT_A_BOUT]
    combos += [(2, "rang:" + ",".join(s), t) for s in ENSEMBLES for t in RANGS]
    possibles = [
        p for p in P.PLANS
        if p in plans and (p != "imbrique" or len(_sources(projet, str(sortie))[0]) >= 3)
    ]  # fmt: skip
    return [
        Tache(v, e, t, p)
        for v, e, t in combos
        for p in possibles
        if v in vagues
        and (not encodeurs or e in encodeurs)
        and (not tetes or t in tetes)
        and t not in (sans_tetes or ())
    ]


@lru_cache(maxsize=8)
def _sources(projet: str, sortie: str) -> tuple[list[str], list[str]]:
    """(sources notées, sources qui ont des positifs)."""
    e = P.fichiers(projet, Path(sortie))
    return P.sources_notees(e), sorted(set(e.loc[e["y"] == 1, "source"]))


# --- Fichiers -------------------------------------------------------------------------------------


@lru_cache(maxsize=32)
def empreinte_donnees(projet: str, encodeur: str, sortie: str) -> str:
    """Empreinte de ce qui décide d'un score hors du code : embeddings et fenêtres de chaque
    encodeur, table des fichiers (jeux notés), paires voisines."""
    h = hashlib.sha256(encodeur.encode())
    for e in B.composants(encodeur):
        meta = P.dossier_donnees(projet, e, Path(sortie)) / "meta.json"
        h.update(json.loads(meta.read_text("utf-8"))["empreinte"].encode())
    h.update(P.fichiers(projet, Path(sortie)).to_csv().encode("utf-8"))
    h.update(P.voisins(projet, Path(sortie))[["a", "b"]].to_csv(index=False).encode("utf-8"))
    return h.hexdigest()[:12]


def chemin_resultat(projet: str, t: Tache, sortie: Path) -> Path:
    d = f"{B.propre(t.encodeur)}@{empreinte_donnees(projet, t.encodeur, str(sortie))}"
    return P.dossier(projet, sortie) / "resultats" / d / f"{B.propre(t.tete)}__{t.plan}.parquet"


def chemin_erreur(projet: str, t: Tache, sortie: Path) -> Path:
    return P.dossier(projet, sortie) / "erreurs" / (B.propre(t.nom) + ".txt")


# --- Réglages et code figés -----------------------------------------------------------------------

CODE_ICI = {
    "projets.py": ("source_de", "charger", "_lire", "_bout_a_bout", "_hasard", "plafonner",
                   "sources_notees", "tours"),
    "banc_projets.py": ("adapter", "paquets", "noter_tour", "_noter_bloc",
                        "scores_fichiers", "moyenne_de_rangs"),
}  # fmt: skip


def signature(projet: str) -> dict[str, str]:
    """Tout ce qui, hors des données, change un score."""
    cfg = P.configuration(projet)
    d = {f"réglage head.{c}": json.dumps(cfg["head"].get(c)) for c in B.REGLAGES_HEAD}
    for c, v in cfg["regularization"].items():
        d[f"réglage regularization.{c}"] = json.dumps(v, sort_keys=True, default=str)
    for c in ("PLAFOND", "VOISIN", "MIN_FICHIERS", "SOURCES", "SEED"):
        d[f"réglage {c}"] = json.dumps(getattr(P, c), sort_keys=True)
    d["réglage SIMILARITES"] = json.dumps(SIMILARITES)
    sources = dict(B._sources())
    sources |= {Path("scripts/banc_projets") / f: noms for f, noms in CODE_ICI.items()}
    for f, noms in sources.items():
        d[f"code {f.as_posix()}"] = B.empreinte_code((P.ROOT / f).read_text("utf-8"), noms)
    return d | {f"version {b}": version(b) for b in B.BIBLIOTHEQUES}


def figer(projet: str, sortie: Path) -> dict[str, str]:
    racine = P.dossier(projet, sortie)
    chemin, vu = racine / "fige.json", signature(projet)
    if not chemin.exists():
        if any(any((racine / d).rglob("*.*")) for d in ("resultats", "tours")):
            raise SystemExit(f"{racine} : des résultats sans fige.json ; --refiger les met de côté")
        C.ecrire_json(chemin, vu)
        return vu
    changes = B.ecarts(json.loads(chemin.read_text("utf-8")), vu)
    if changes:
        raise SystemExit(
            f"{projet}, réglages ou code changés depuis le premier lancement :\n  "
            + "\n  ".join(changes) + "\nRemettre l'état d'avant, ou --refiger pour tout refaire."
        )  # fmt: skip
    return vu


# --- Calcul d'un tour -----------------------------------------------------------------------------


@lru_cache(maxsize=1)
def _donnees(projet: str, encodeur: str, sortie: str):
    f, X = P.charger(projet, encodeur, Path(sortie))
    return f, X, P.fichiers(projet, Path(sortie)), P.voisins(projet, Path(sortie))


def adapter(f: pd.DataFrame, X: np.ndarray, comment: str) -> np.ndarray:
    """X moins la moyenne de son jeu (« centre-jeu »), divisé en plus par l'écart-type du jeu
    (« reduit-jeu »). Chaque fichier pèse autant, long ou court. Aucune étiquette n'est lue, mais
    le jeu noté doit déjà être enregistré en entier."""
    out = X.astype(np.float32)
    poids = 1.0 / f.groupby("recording_id")["offset_s"].transform("size").to_numpy(dtype=float)
    for lignes in f.groupby("jeu").indices.values():
        w = (poids[lignes] / poids[lignes].sum()).astype(np.float32)
        bloc = out[lignes]
        bloc -= w @ bloc
        if comment == "reduit-jeu":
            bloc /= np.sqrt(w @ bloc**2) + 1e-6
        out[lignes] = bloc
    return out


def paquets(tete: str, train: np.ndarray, test: np.ndarray) -> list[np.ndarray]:
    """`test` en un bloc, sauf pour les têtes à voisins : le kit y calcule toute la matrice
    notées × apprises (4,7 Go pour hardRain sans plafond). Elles n'apprennent rien et notent chaque
    fenêtre seule : la découpe ne change pas leurs scores, à l'arrondi en 32 bits près."""
    if tete.partition("|")[0].partition(":")[0] not in VOISINAGE:
        return [test]
    n = max(1, SIMILARITES // max(1, len(train)))
    return [test[a : a + n] for a in range(0, len(test), n)]


def noter_tour(
    f: pd.DataFrame, X: np.ndarray, tete: str, train: np.ndarray, test: np.ndarray, cfg: dict
) -> tuple[np.ndarray, str]:
    """(scores des fenêtres `test`, unité des folds internes). Seules les lignes utiles passent en
    32 bits. `banc.noter` masque les étiquettes de `test` avant d'appeler la tête."""
    parts = [_noter_bloc(f, X, tete, train, bloc, cfg) for bloc in paquets(tete, train, test)]
    return np.concatenate([s for s, _ in parts]), parts[0][1]


def _noter_bloc(
    f: pd.DataFrame, X: np.ndarray, tete: str, train: np.ndarray, test: np.ndarray, cfg: dict
) -> tuple[np.ndarray, str]:
    corps, _, suffixe = tete.partition("|")
    lignes = np.concatenate([train, test])
    g, unite = f.iloc[lignes].reset_index(drop=True), None
    n = len(train)
    if suffixe == "reglage-par-jeu":
        positives = g["source"].iloc[:n][g["y"].iloc[:n] == 1]
        if positives.nunique() >= 2:  # sinon aucun fold interne n'aurait de quoi apprendre
            g, unite = g.assign(point=g["source"]), "publication"
    scores, interne = B.noter(
        g, X[lignes].astype(np.float32), corps, np.arange(n), np.arange(n, len(lignes)), cfg
    )
    return scores, unite or {"jour": "fichier"}.get(interne, interne)


def scores_fichiers(f: pd.DataFrame, test: np.ndarray, scores: np.ndarray) -> pd.DataFrame:
    """Par fichier noté : le plus haut de ses fenêtres (`score`) et leur moyenne."""
    g = pd.Series(scores).groupby(f["recording_id"].to_numpy()[test])
    return pd.DataFrame({"score": g.max(), "score_moyen": g.mean()}).rename_axis("recording_id")


def _plafond(tete: str) -> int | None:
    return None if tete.endswith("|sans-plafond") else P.PLAFOND


def calculer(projet: str, t: Tache, sortie: Path) -> dict:
    """Une combinaison : ses tours (repris s'ils sont faits), puis son fichier de résultat."""
    debut = time.time()
    f, X, e, paires = _donnees(projet, t.encodeur, str(sortie))
    suffixe = t.tete.partition("|")[2]
    if suffixe and suffixe not in SUFFIXES:
        raise ValueError(f"suffixe inconnu : {suffixe!r}")
    if suffixe in ("centre-jeu", "reduit-jeu"):
        X = adapter(f, X, suffixe)
    cible = chemin_resultat(projet, t, sortie)
    cache = P.dossier(projet, sortie) / "tours" / cible.parent.name / B.propre(t.tete)
    parts, calcules, secondes = [], 0, 0.0
    for nom, (train, test) in P.tours(f, e, t.plan, paires, _plafond(t.tete)).items():
        fichier = cache / f"{B._cle_tour(f, train, test)}.npz"
        if fichier.exists():
            with np.load(fichier, allow_pickle=False) as z:
                scores, unite, duree = z["scores"], str(z["unite"]), float(z["duree_s"])
        else:
            t0 = time.time()
            scores, unite = noter_tour(f, X, t.tete, train, test, P.configuration(projet))
            duree = time.time() - t0
            calcules, secondes = calcules + 1, secondes + duree

            def enregistrer(tmp: Path, s=scores, u=unite, d=duree) -> None:
                with tmp.open("wb") as flux:
                    np.savez(flux, scores=s, unite=u, duree_s=d)

            C.ecrire_atomique(fichier, enregistrer)
        r = scores_fichiers(f, test, scores).reset_index()
        parts.append(r.assign(tour=nom, appris=len(train), unite_interne=unite, duree_s=duree))
    _ecrire(t, pd.concat(parts, ignore_index=True), cible)
    return {"tours_calcules": calcules, "secondes_calcul": round(secondes, 2),
            "duree_s": round(time.time() - debut, 1), "memoire_mo": memoire_max()}  # fmt: skip


def _ecrire(t: Tache, r: pd.DataFrame, cible: Path) -> None:
    r = r.assign(vague=t.vague, encodeur=t.encodeur, tete=t.tete, plan=t.plan)
    C.ecrire_atomique(cible, lambda tmp: r.to_parquet(tmp, index=False))


def moyenne_de_rangs(parts: list[pd.DataFrame], jeu: pd.Series) -> pd.DataFrame:
    """Score d'un fichier = moyenne, sur les encodeurs, de son rang (0 à 1) parmi les fichiers du
    même jeu notés au même tour ; sans étiquette."""
    colonnes = ["score", "score_moyen"]
    rangs = []
    for p in parts:
        cles = [p["tour"], p["recording_id"].map(jeu)]
        r = p.groupby(cles)[colonnes].rank(pct=True)
        rangs.append(r.set_index([p["tour"], p["recording_id"]]).sort_index())
    if any(not r.index.equals(rangs[0].index) for r in rangs):
        raise ValueError("les encodeurs n'ont pas noté les mêmes fichiers")
    return (sum(rangs) / len(rangs)).reset_index()


def fusionner(projet: str, t: Tache, sortie: Path) -> dict | None:
    """Moyenne de rangs, dès que ses composants sont finis ; None sinon."""
    sources = [
        chemin_resultat(projet, Tache(1, e, t.tete, t.plan), sortie)
        for e in B.composants(t.encodeur)
    ]
    if not all(s.exists() for s in sources):
        return None
    jeu = P.fichiers(projet, sortie)["jeu"]
    r = moyenne_de_rangs([pd.read_parquet(s) for s in sources], jeu)
    _ecrire(t, r.assign(appris=0, unite_interne="", duree_s=0.0),
            chemin_resultat(projet, t, sortie))  # fmt: skip
    return {"tours_calcules": 0, "secondes_calcul": 0.0, "duree_s": 0.0}


# --- Durées ---------------------------------------------------------------------------------------


def memoire_max() -> int:
    """Plus haute mémoire de ce processus depuis son démarrage, en Mo."""
    import psutil

    m = psutil.Process().memory_info()
    return int(getattr(m, "peak_wset", m.rss) / 2**20)


@lru_cache(maxsize=64)
def _tailles(projet: str, encodeur: str, plan: str, plafond: int | None, sortie: str):
    """Nombre de fenêtres apprises de chaque tour, sans charger les embeddings."""
    base = B.composants(encodeur)
    base = PERCH if PERCH in base and len(base) > 1 else base[0]
    f = pd.read_parquet(P.dossier_donnees(projet, base, Path(sortie)) / "fenetres.parquet")
    e, v = P.fichiers(projet, Path(sortie)), P.voisins(projet, Path(sortie))
    return [len(a) for a, _ in P.tours(f, e, plan, v, plafond).values()]


DIMENSIONS = {B2: 1024, PERCH: 1536, B3: 1280}


def lire_mesures(projet: str, sortie: Path) -> dict[str, dict]:
    """{« encodeur|tête » : {secondes, fenetres, dimensions}} : couts.json."""
    return json.loads(COUTS.read_text("utf-8"))["mesures"] if COUTS.exists() else {}


def estimer(projet: str, t: Tache, mesures: dict[str, dict], sortie: Path) -> float:
    """Secondes de calcul d'une combinaison : la mesure de la même tête, en proportion du nombre
    de fenêtres apprises et de dimensions. Mesure du même encodeur si elle existe, sinon la plus
    longue des autres ; tête jamais mesurée : sa forme nue × 1,5, sinon 600 s par tour."""
    if t.encodeur.startswith("rang:"):
        return 0.0
    dims = sum(DIMENSIONS[e] for e in B.composants(t.encodeur))
    corps = t.tete.partition("|")[0]
    nue = corps.split("+")[0].split(":")[0]
    total = None
    for nom, facteur in ((corps, 1.0), (nue, 1.5)):
        candidats = {k: m for k, m in mesures.items() if k.partition("|")[2] == nom}
        if candidats:
            m = candidats.get(f"{t.encodeur}|{nom}") or max(
                candidats.values(), key=lambda m: m["secondes"] / (m["fenetres"] * m["dimensions"])
            )
            par_unite = facteur * m["secondes"] / (m["fenetres"] * m["dimensions"])
            tailles = _tailles(projet, t.encodeur, t.plan, _plafond(t.tete), str(sortie))
            total = par_unite * dims * sum(tailles)
            break
    if total is None:
        n = len(_tailles(projet, t.encodeur, t.plan, P.PLAFOND, str(sortie)))
        total = 600.0 * n
    return total


def etat(projet: str, liste: list[Tache], sortie: Path, processus: int) -> pd.DataFrame:
    mesures = lire_mesures(projet, sortie)
    d = pd.DataFrame([
        {"vague": t.vague, "encodeur": t.encodeur, "tete": t.tete, "plan": t.plan,
         "fini": chemin_resultat(projet, t, sortie).exists(),
         "erreur": chemin_erreur(projet, t, sortie).exists(),
         "heures": estimer(projet, t, mesures, sortie) / 3600}
        for t in liste
    ])  # fmt: skip
    reste = d[~d["fini"]]
    h = reste["heures"].sum()
    print(f"{projet} : {len(d)} combinaisons × plans, {int(d['fini'].sum())} finies, "
          f"{int(d['erreur'].sum())} en erreur ; reste estimé {h:.1f} h de processus, "
          f"{h / processus:.1f} h à {processus} processus")  # fmt: skip
    print("  par plan :", reste.groupby("plan")["heures"].sum().round(1).to_dict())
    print("  têtes les plus longues :",
          reste.groupby("tete")["heures"].sum().nlargest(8).round(1).to_dict())  # fmt: skip
    return d


def mesurer(projet: str, encodeurs: list[str], tetes: list[str], sortie: Path) -> None:
    """Durée d'un tour du plan principal (le premier) de chaque tête, ajoutée à couts.json.
    Aucun score n'est écrit ni affiché."""
    from threadpoolctl import threadpool_limits

    B.borner_les_fils(1)
    for enc in encodeurs:
        f, X, e, paires = _donnees(projet, enc, str(sortie))
        # à blanc : les bibliothèques se chargent au premier appel, hors de la mesure
        train, test = next(iter(P.tours(f, e, "jeu", paires).values()))
        noter_tour(f, X, "prototype", train, test, P.configuration(projet))
        for tete in tetes:
            tours = P.tours(f, e, "jeu", paires, _plafond(tete))
            nom, (train, test) = next(iter(tours.items()))
            with threadpool_limits(1):
                t0 = time.time()
                noter_tour(f, X, tete, train, test, P.configuration(projet))
                s = time.time() - t0
            # relu à chaque écriture : deux mesures peuvent tourner ensemble
            tout = json.loads(COUTS.read_text("utf-8")) if COUTS.exists() else {
                "note": "secondes d'un tour du plan principal, réglages internes compris, un fil "
                "de calcul, machine partagée avec d'autres calculs au moment de la mesure",
                "mesures": {},
            }  # fmt: skip
            tout["mesures"][f"{enc}|{tete}"] = {
                "secondes": round(s, 2), "fenetres": len(train), "dimensions": X.shape[1],
                "projet": projet, "tour": nom, "memoire_mo": memoire_max(),
            }  # fmt: skip
            C.ecrire_json(COUTS, tout)
            print(f"{projet} {enc} {tete} : {s:.1f} s, {len(train)} fenêtres apprises, "
                  f"{len(test)} notées, {memoire_max()} Mo au plus", flush=True)  # fmt: skip


# --- Processus ------------------------------------------------------------------------------------

_ECARTS: list[str] = []
PRIORITES = ("basse", "normale")
VEILLE = 300.0  # secondes entre deux relevés du temps de calcul reçu
PART_MIN = 0.25  # part d'un cœur, par processus occupé, sous laquelle le banc alerte


def _demarrer(projet: str, fige: dict[str, str], priorite: str = "basse") -> None:
    import warnings

    P.choisir(projet)
    if priorite == "basse":
        B.priorite_basse()
    B.borner_les_fils(1)
    for f in B._sources():
        if f.parts[0] == "kit":
            importlib.import_module(".".join(f.with_suffix("").parts).removesuffix(".__init__"))
    _ECARTS[:] = B.ecarts(fige, signature(projet))
    warnings.filterwarnings("ignore")


def _travailler(projet: str, t: Tache, sortie: str) -> dict:
    if _ECARTS:
        return {"etat": "changé", "ecarts": list(_ECARTS)}
    try:
        return {"etat": "fini"} | calculer(projet, t, Path(sortie))
    except Exception:  # noqa: BLE001 - une combinaison en erreur n'arrête pas le banc
        return {"etat": "erreur", "trace": traceback.format_exc()}


def secondes_de_calcul() -> float:
    """Temps processeur reçu jusqu'ici par les processus lancés par celui-ci."""
    import psutil

    total = 0.0
    for p in psutil.Process().children(recursive=True):
        try:
            total += sum(p.cpu_times()[:2])
        except psutil.Error:  # fini entre-temps
            pass
    return total


def verrou(projet: str, sortie: Path) -> Path:
    """Un seul banc par projet à la fois."""
    import psutil

    chemin = P.dossier(projet, sortie) / "banc.pid"
    if chemin.exists():
        pid = int(chemin.read_text() or 0)
        if pid != os.getpid() and psutil.pid_exists(pid):
            try:
                ligne = " ".join(psutil.Process(pid).cmdline())
            except psutil.Error:
                ligne = ""
            if "banc_projets.py" in ligne:
                raise SystemExit(f"{projet} : un banc tourne déjà (processus {pid})")
    chemin.parent.mkdir(parents=True, exist_ok=True)
    chemin.write_text(str(os.getpid()))
    return chemin


def lancer(
    projet: str, liste: list[Tache], sortie: Path, processus: int, minutes: float | None = None,
    priorite: str = "basse",
) -> int:  # fmt: skip
    """Fait ce qui manque, `processus` combinaisons à la fois. Rend le nombre d'erreurs.

    Un processus tué (mémoire) casse tout le bassin sans dire quelle combinaison est en cause :
    celles qui tournaient repassent une par une. Celle qui tombe seule part en erreur."""
    for v in B.FILS:
        os.environ[v] = "1"  # hérité par les processus de calcul, avant leurs imports
    cle = verrou(projet, sortie)
    journal = B.Journal(P.dossier(projet, sortie))
    erreurs, fin = 0, None if minutes is None else time.time() + 60 * minutes
    try:
        fige = figer(projet, sortie)
        mesures = lire_mesures(projet, sortie)
        cout = {t: estimer(projet, t, mesures, sortie) for t in liste}
        a_faire = [t for t in sorted(liste, key=lambda t: (cout[t], P.PLANS.index(t.plan), t.nom))
                   if not chemin_resultat(projet, t, sortie).exists()]  # fmt: skip
        rangs = [t for t in a_faire if t.encodeur.startswith("rang:")]
        file = [t for t in a_faire if not t.encodeur.startswith("rang:")]
        journal.ecrire(etat="début", a_faire=len(a_faire), processus=processus,
                       priorite=priorite)  # fmt: skip

        def conclure(t: Tache, r: dict, reste: int) -> int:
            trace = r.pop("trace", None)
            infos = {"erreur": trace.strip().splitlines()[-1]} if trace else {}
            journal.ecrire(vague=t.vague, encodeur=t.encodeur, tete=t.tete, plan=t.plan,
                           **r, **infos)  # fmt: skip
            rapport = chemin_erreur(projet, t, sortie)
            if trace:
                texte = f"{t.nom}\n\n{trace}"
                C.ecrire_atomique(rapport, lambda tmp: tmp.write_text(texte, "utf-8"))
            else:
                rapport.unlink(missing_ok=True)
            print(f"{time.strftime('%d/%m %H:%M')} {projet} {r['etat']} {t.nom} "
                  f"({r.get('duree_s', '-')} s), reste {reste}", flush=True)  # fmt: skip
            return int(bool(trace))

        def fusionner_les_pretes() -> int:
            n = 0
            for t in list(rangs):
                try:
                    r = fusionner(projet, t, sortie)
                    r = r and {"etat": "fini"} | r
                except Exception:  # noqa: BLE001
                    r = {"etat": "erreur", "trace": traceback.format_exc()}
                if r:
                    rangs.remove(t)
                    n += conclure(t, r, len(file))
            return n

        def veiller(depuis: float, recu: float, occupes: int) -> tuple[float, float]:
            """Alerte si les processus occupés n'ont presque pas reçu de temps de calcul."""
            la, total = time.time(), secondes_de_calcul()
            part = (total - recu) / max(la - depuis, 1e-9) / occupes
            if part < PART_MIN:
                journal.ecrire(etat="ralenti", part_de_coeur=round(part, 3), occupes=occupes)
                conseil = " ; relancer avec --priorite normale ?" if priorite == "basse" else ""
                print(f"{time.strftime('%d/%m %H:%M')} {projet} ALERTE : chaque processus n'a reçu "
                      f"que {100 * part:.1f} % d'un cœur, la machine est prise{conseil}",
                      flush=True)  # fmt: skip
            return la, total

        def passe(source: list[Tache], places: int) -> list[Tache]:
            """Vide `source` avec un bassin neuf ; rend les combinaisons perdues s'il casse."""
            nonlocal erreurs
            en_cours: dict = {}
            bassin = ProcessPoolExecutor(places, initializer=_demarrer,
                                         initargs=(projet, fige, priorite))  # fmt: skip
            releve = time.time(), secondes_de_calcul()
            try:
                while source or en_cours:
                    if fin is not None and time.time() >= fin:
                        source.clear()  # finit ce qui tourne ; le reste attendra
                    while source and len(en_cours) < places:
                        t = source[0]
                        en_cours[bassin.submit(_travailler, projet, t, str(sortie))] = t
                        source.pop(0)
                    if not en_cours:
                        break
                    occupes = len(en_cours)
                    finies = wait(en_cours, timeout=VEILLE, return_when=FIRST_COMPLETED)[0]
                    if time.time() - releve[0] >= VEILLE:
                        releve = veiller(*releve, occupes)
                    for x in finies:
                        r = x.result()
                        t = en_cours.pop(x)
                        if r["etat"] == "changé":
                            raise SystemExit("arrêté, réglages ou code changés pendant le calcul "
                                             ":\n  " + "\n  ".join(r["ecarts"]))  # fmt: skip
                        erreurs += conclure(t, r, len(source) + len(en_cours))
                    erreurs += fusionner_les_pretes()
            except BrokenProcessPool:
                return list(en_cours.values())
            finally:
                bassin.shutdown(wait=True, cancel_futures=True)
            return []

        erreurs += fusionner_les_pretes()
        while file:
            for t in passe(file, processus):
                if passe([t], 1):
                    trace = "processus de calcul tué deux fois, la seconde en tournant seul"
                    erreurs += conclure(t, {"etat": "erreur", "trace": trace}, len(file))
        journal.ecrire(etat="fin", erreurs=erreurs, reste=len(manquantes(projet, liste, sortie)))
    finally:
        cle.unlink(missing_ok=True)
    return erreurs


def manquantes(projet: str, liste: list[Tache], sortie: Path) -> list[Tache]:
    return [t for t in liste if not chemin_resultat(projet, t, sortie).exists()]


def bilan(projet: str, liste: list[Tache], sortie: Path, erreurs: int) -> str:
    """La dernière ligne : « terminé » seulement si rien ne manque."""
    reste = len(manquantes(projet, liste, sortie))
    if not reste:
        return f"{projet} terminé, {erreurs} erreur(s)"
    return (f"{projet} ARRÊTÉ AVANT LA FIN : il manque {reste} combinaisons × plans sur "
            f"{len(liste)}, {erreurs} erreur(s) ; la même commande reprend")  # fmt: skip


def mettre_de_cote(projet: str, sortie: Path) -> Path | None:
    """--refiger : déplace résultats, tours, erreurs et fige.json dans ancien_<date>/."""
    return B.mettre_de_cote(P.dossier(projet, sortie))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--projet", required=True, choices=(*P.PROJETS, "Tous"))
    ap.add_argument("--processus", type=int, default=4, choices=(1, 2, 3, 4))
    ap.add_argument("--priorite", default="basse", choices=PRIORITES,
                    help="basse : seulement le temps laissé libre par les autres programmes, "
                    "presque rien si tous les cœurs sont pris ; normale : à égalité avec eux")
    ap.add_argument("--vagues", type=int, nargs="+", default=[1, 2])
    ap.add_argument("--plans", nargs="+", default=list(P.PLANS), choices=P.PLANS)
    ap.add_argument("--encodeurs", nargs="+", default=None)
    ap.add_argument("--tetes", nargs="+", default=None)
    ap.add_argument("--sans-tetes", nargs="+", default=None, help="têtes laissées pour plus tard")
    ap.add_argument("--etat", action="store_true", help="montrer le plan sans rien lancer")
    ap.add_argument("--refiger", action="store_true", help="mettre les résultats de côté")
    ap.add_argument("--minutes", type=float, default=None,
                    help="ne plus rien lancer après ce délai, commun aux projets avec Tous ; ce "
                    "qui tourne se finit")
    ap.add_argument("--mesurer", nargs="+", default=None, metavar="TETE",
                    help="mesurer la durée d'un tour de ces têtes")  # fmt: skip
    ap.add_argument("--sortie", type=Path, default=P.SORTIE)
    argv = sys.argv[1:] if argv is None else argv
    a = ap.parse_args(argv)
    P.console_utf8()
    if a.projet == "Tous":  # un processus par projet : le kit ne lit qu'un détecteur
        fin, codes = time.time() + 60 * (a.minutes or 0), []
        for p in P.PROJETS:
            # ajoutés à la fin : argparse garde la dernière valeur d'une option répétée
            args = [*argv, "--projet", p]
            if a.minutes is not None:
                args += ["--minutes", f"{max(0.0, (fin - time.time()) / 60):.4f}"]
            codes.append(subprocess.run([sys.executable, __file__, *args]).returncode)
        return max(abs(c) for c in codes)
    P.choisir(a.projet)
    if a.mesurer:
        mesurer(a.projet, a.encodeurs or [PERCH], a.mesurer, a.sortie)
        return 0
    liste = taches(a.projet, a.sortie, tuple(a.vagues), tuple(a.plans), a.encodeurs, a.tetes,
                   a.sans_tetes)  # fmt: skip
    if not liste:
        raise SystemExit("aucune combinaison ne correspond aux filtres")
    if a.etat:
        etat(a.projet, liste, a.sortie, a.processus)
        return 0
    if a.refiger:
        cle = verrou(a.projet, a.sortie)
        print("anciens résultats :", mettre_de_cote(a.projet, a.sortie))
        cle.unlink(missing_ok=True)
    from kit.pipeline import keep_awake

    with keep_awake():
        erreurs = lancer(a.projet, liste, a.sortie, a.processus, a.minutes, a.priorite)
    print(bilan(a.projet, liste, a.sortie, erreurs))
    return int(erreurs > 0)


if __name__ == "__main__":
    sys.exit(main())
