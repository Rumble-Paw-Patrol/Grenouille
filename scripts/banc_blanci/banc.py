"""Étape 3 du banc : toutes les têtes × trois encodeurs × quatre plans de validation croisée.

    uv run --no-sync python scripts/banc_blanci/banc.py --etat            (plan et durée estimée)
    uv run --no-sync python scripts/banc_blanci/banc.py --processus 4     (lance ou reprend)

Protocole : PROTOCOLE.md, écrit avant tout résultat. Développement seulement (lot1 + lot2).

- Première vague : les têtes de `kit/heads/registre.py` qui ne demandent pas de jetons, sans
  bridage, sur chaque encodeur. Seconde vague : régularisations, voisins, arithmétique
  d'embedding, encodeurs mis bout à bout, moyenne de rangs.
- Nom d'une tête : celui du kit (« logistic+R13 »), suivi pour l'arithmétique d'embedding de
  « |centre-point », « |centre-campagne », « |reduit-point », « |reduit-campagne » : moyenne (et
  écart-type) d'un échantillon des fenêtres du point d'écoute ou de la campagne, sans étiquette. Le
  groupe testé y a la sienne : méthode transductive, qui demande les enregistrements du lieu
  avant de noter.
- Encodeur « A+B » : embeddings mis bout à bout ; « rang:A,B » : moyenne des rangs des extraits
  notés par la même tête sur A et sur B.
- Reprise : un fichier par combinaison et par plan (`resultats/`), un par tour (`tours/`), écrits
  d'un coup. Le dossier porte l'empreinte des données (et des moyennes par lieu, pour les têtes
  « |centre… » et « |reduit… ») : d'autres données donnent un autre dossier, jamais un mélange.
  Une erreur est rangée dans `erreurs/` et n'arrête pas le reste ; elle est retentée au lancement
  suivant.
- Réglages et code : le premier lancement écrit `fige.json` (réglages des têtes, code qui calcule
  un score, versions des bibliothèques). Un lancement qui trouve autre chose refuse de continuer et
  dit quoi ; commentaires et docstrings ne comptent pas. `--refiger` met les anciens résultats de
  côté (`ancien_<date>/`) et repart de zéro.
- Machine : 4 cœurs au total (`--processus` × fils BLAS), priorité basse. Quatre processus d'un
  fil valent mieux que deux de deux : la L1 va aussi vite avec un fil qu'avec deux (mesuré).
  Ordre : du plus rapide au plus lent. Ctrl+C arrête ; relancer la même commande reprend.
"""

from __future__ import annotations

import argparse
import ast
import hashlib
import importlib
import json
import os
import re
import sys
import time
import traceback
from concurrent.futures import FIRST_COMPLETED, ProcessPoolExecutor, wait
from concurrent.futures.process import BrokenProcessPool
from dataclasses import asdict, dataclass
from functools import lru_cache
from importlib.metadata import version
from pathlib import Path

COEURS = 4
FILS = ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS")

import banc_commun as C  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

B2, PERCH, B3 = C.ENCODEURS
ENSEMBLES = ((B2, PERCH), (PERCH, B3), (B2, B3), (B2, PERCH, B3))

# --- Seconde vague, fixée d'avance (raisons : PROTOCOLE.md) ---------------------------------------
REGULARISEES = (
    "logistic+R13", "logistic+R15", "logistic+R17", "logistic+R18", "logistic+R21",
    "logistic+R36=0.5", "logistic+R37=glmm", "logistic+R76", "logistic+R79", "gated+R42",
    "knn:k=5", "exemplar:k=5",
)  # fmt: skip
ARITHMETIQUE = ("logistic", "lda_shrunk", "prototype", "svm_linear", "knn:k=5")
ADAPTATIONS = ("centre-point", "centre-campagne", "reduit-point", "reduit-campagne")
BOUT_A_BOUT = ("logistic", "lda_shrunk", "prototype", "svm_linear", "logistic_to_prototype")
RANGS = ("logistic", "lda_shrunk", "prototype", "svm_linear")

# Secondes d'un tour du plan principal (réglages internes compris), mesurées par --mesurer sur les
# vraies données ; sert à ordonner et à estimer. Le journal prend le relais dès qu'il existe.
COUTS_FICHIER = Path(__file__).with_name("couts.json")
COUT_INCONNU = 600.0


@dataclass(frozen=True)
class Tache:
    vague: int
    encodeur: str
    tete: str
    plan: str

    @property
    def nom(self) -> str:
        return f"{self.encodeur} | {self.tete} | {self.plan}"


def tetes_du_registre() -> list[str]:
    from kit.heads import registre

    return registre.available(registre.all_methods(tokens=False))


def taches(vagues=(1, 2), plans=C.PLANS, encodeurs=None, tetes=None) -> list[Tache]:
    """Toutes les combinaisons annoncées, filtrées."""
    combos = [(1, e, t) for e in C.ENCODEURS for t in tetes_du_registre()]
    for e in C.ENCODEURS:
        combos += [(2, e, t) for t in REGULARISEES]
        combos += [(2, e, f"{t}|{a}") for t in ARITHMETIQUE for a in ADAPTATIONS]
    combos += [(2, "+".join(s), t) for s in ENSEMBLES for t in BOUT_A_BOUT]
    combos += [(2, "rang:" + ",".join(s), t) for s in ENSEMBLES for t in RANGS]
    return [
        Tache(v, e, t, p)
        for v, e, t in combos
        for p in C.PLANS
        if v in vagues and p in plans
        and (not encodeurs or e in encodeurs) and (not tetes or t in tetes)
    ]  # fmt: skip


# --- Fichiers -------------------------------------------------------------------------------------


def propre(nom: str) -> str:
    """Nom de fichier lisible et unique (Windows refuse « | », « : »)."""
    tag = hashlib.sha256(nom.encode("utf-8")).hexdigest()[:6]
    return re.sub(r"[^A-Za-z0-9_.=-]", "_", nom)[:80] + "-" + tag


def composants(encodeur: str) -> list[str]:
    return re.split(r"[+,]", encodeur.removeprefix("rang:"))


def empreinte_encodeur(encodeur: str, sortie: Path) -> str:
    """Empreinte des données de l'encodeur (meta.json) ; d'une combinaison, celle de ses parts."""
    parts = [
        json.loads((C.dossier_dev(e, sortie) / "meta.json").read_text("utf-8"))["dev"]["empreinte"]
        for e in composants(encodeur)
    ]
    if len(parts) == 1:
        return parts[0]
    return hashlib.sha256("|".join([encodeur, *parts]).encode()).hexdigest()[:12]


@lru_cache(maxsize=16)
def _empreinte_fichier_npz(chemin: str, _date: int) -> str:
    h = hashlib.sha256()
    with np.load(chemin, allow_pickle=False) as z:
        for nom in sorted(z.files):
            h.update(f"{nom}{z[nom].dtype}{z[nom].shape}".encode() + z[nom].tobytes())
    return h.hexdigest()[:12]


def empreinte_banc(encodeur: str, sortie: Path, adaptation: str = "") -> str:
    """Empreinte de ce que le banc apprend vraiment : les données de l'encodeur, réduites aux
    extraits communs aux trois, et, pour une tête adaptée au lieu, les statistiques des lieux.
    Nomme le dossier des résultats."""
    communs = "|".join(sorted(C.extraits_communs(sortie)))
    texte = empreinte_encodeur(encodeur, sortie) + "|" + communs
    if adaptation:
        npz = C.dossier_dev(encodeur, sortie) / "statistiques.npz"
        texte += "|" + _empreinte_fichier_npz(str(npz), npz.stat().st_mtime_ns)
    return hashlib.sha256(texte.encode()).hexdigest()[:12]


def chemin_resultat(t: Tache, sortie: Path) -> Path:
    adaptation = t.tete.partition("|")[2]
    dossier = propre(t.encodeur) + "@" + empreinte_banc(t.encodeur, sortie, adaptation)
    return sortie / "resultats" / dossier / f"{propre(t.tete)}__{t.plan}.parquet"


def chemin_erreur(t: Tache, sortie: Path) -> Path:
    return sortie / "erreurs" / (propre(t.nom) + ".txt")


# --- Réglages et code figés ----------------------------------------------------------------------

REGLAGES_HEAD = ("C_grid", "n_splits", "seed", "selection_rule")
# Fichiers du kit qui calculent un score (None : en entier ; sinon les fonctions qui servent).
CODE_DU_KIT = {
    "kit/heads/head.py": None, "kit/heads/registre.py": None, "kit/heads/classiques.py": None,
    "kit/heads/gated.py": None, "kit/heads/dann.py": None, "kit/heads/losses.py": None,
    "kit/heads/disk_tokens.py": None, "kit/inputs/labels.py": None,
    "kit/embedding/index.py": ("l2_normalize",),
    "kit/evaluation/evaluate.py": (
        "grouped_folds", "lomo_assignment", "fold_assignment", "average_precision",
        "fold_mean_ap",
    ),
}  # fmt: skip
CODE_DU_BANC = {
    "banc.py": ("adapter", "noter", "moyenne_de_rangs"),
    "banc_commun.py": ("concatener", "garder", "tours", "groupes_internes", "extraits_de"),
}
BIBLIOTHEQUES = ("numpy", "scipy", "scikit-learn", "torch")


def _sources() -> dict[Path, tuple[str, ...] | None]:
    dossier = Path("kit/heads/regularization")
    d = {dossier / f.name: None for f in sorted((C.ROOT / dossier).glob("*.py"))}
    d |= {Path(f): noms for f, noms in CODE_DU_KIT.items()}
    ici = Path(__file__).resolve().parent.relative_to(C.ROOT)
    return d | {ici / f: noms for f, noms in CODE_DU_BANC.items()}


def empreinte_code(texte: str, noms: tuple[str, ...] | None = None) -> str:
    """Empreinte d'un fichier Python (ou de ces fonctions), sans commentaires, docstrings ni mise
    en page : seul un changement de ce qui s'exécute la change."""
    arbre = ast.parse(texte)
    if noms is not None:
        gardes = [n for n in arbre.body if getattr(n, "name", None) in noms]
        if len(gardes) != len(noms):
            raise ValueError(f"fonctions introuvables : {set(noms) - {n.name for n in gardes}}")
        arbre.body = gardes
    for n in ast.walk(arbre):
        corps = getattr(n, "body", None)
        if isinstance(n, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) and (
            corps and isinstance(corps[0], ast.Expr) and isinstance(corps[0].value, ast.Constant)
        ):
            n.body = corps[1:]
    return hashlib.sha256(ast.dump(arbre).encode()).hexdigest()[:12]


def signature() -> dict[str, str]:
    """Tout ce qui, hors des données, change un score : réglages lus par les têtes, code,
    versions des bibliothèques."""
    cfg = _config()
    d = {f"réglage head.{c}": json.dumps(cfg["head"].get(c)) for c in REGLAGES_HEAD}
    for c, v in cfg["regularization"].items():
        d[f"réglage regularization.{c}"] = json.dumps(v, sort_keys=True, default=str)
    for f, noms in _sources().items():
        d[f"code {f.as_posix()}"] = empreinte_code((C.ROOT / f).read_text("utf-8"), noms)
    return d | {f"version {b}": version(b) for b in BIBLIOTHEQUES}


def ecarts(fige: dict[str, str], vu: dict[str, str]) -> list[str]:
    return [
        f"{c} : {fige.get(c, 'absent')} -> {vu.get(c, 'absent')}"
        for c in sorted(set(fige) | set(vu))
        if fige.get(c) != vu.get(c)
    ]


def ecarts_au_fige(sortie: Path) -> list[str] | None:
    """Ce qui a changé depuis le premier lancement ; None si rien n'est encore figé."""
    chemin = sortie / "fige.json"
    if not chemin.exists():
        return None
    return ecarts(json.loads(chemin.read_text("utf-8")), signature())


def figer(sortie: Path) -> dict[str, str]:
    """Écrit fige.json au premier lancement ; ensuite, refuse de continuer si quoi que ce soit a
    changé : des tours de deux configurations finiraient dans le même résultat."""
    changes = ecarts_au_fige(sortie)
    if changes is None:
        if any(any((sortie / d).rglob("*.*")) for d in ("resultats", "tours")):
            raise SystemExit(f"{sortie} : des résultats sans fige.json, d'origine inconnue ; "
                             "--refiger les met de côté")  # fmt: skip
        C.ecrire_json(sortie / "fige.json", signature())
    elif changes:
        raise SystemExit(
            "réglages ou code changés depuis le premier lancement :\n  " + "\n  ".join(changes)
            + "\nRemettre l'état d'avant, ou --refiger pour tout recalculer (les résultats déjà "
            "écrits sont mis de côté, pas effacés)."
        )  # fmt: skip
    return json.loads((sortie / "fige.json").read_text("utf-8"))


def mettre_de_cote(sortie: Path) -> Path | None:
    """--refiger : déplace résultats, tours, erreurs et fige.json dans ancien_<date>/."""
    presents = [sortie / d for d in ("resultats", "tours", "erreurs", "fige.json")]
    presents = [p for p in presents if p.exists()]
    if not presents:
        return None
    ancien = sortie / time.strftime("ancien_%Y%m%d_%H%M%S")
    ancien.mkdir()
    for p in presents:
        p.rename(ancien / p.name)
    return ancien


# --- Calcul d'un tour -----------------------------------------------------------------------------


@lru_cache(maxsize=2)
def _donnees(encodeur: str, sortie: str):
    for e in composants(encodeur):
        f, X = C._lire(C.dossier_dev(e, Path(sortie)))
        if C.empreinte(f, X.astype(np.float16)) != empreinte_encodeur(e, Path(sortie)):
            raise ValueError(f"{e} : données et meta.json ne correspondent pas ; réextraire")
    return C.charger_dev(encodeur, Path(sortie))


@lru_cache(maxsize=1)
def _config() -> dict:
    from kit.core.config import load_config
    from kit.heads.regularization import configure

    cfg = load_config(detecteur="Blanci")
    configure(cfg)
    return cfg


def adapter(f: pd.DataFrame, X: np.ndarray, statistiques: dict, adaptation: str) -> np.ndarray:
    """X moins la moyenne de son point d'écoute ou de sa campagne (« centre »), divisé en plus
    par l'écart-type (« reduit »). Statistiques d'un échantillon du lieu, sans étiquette."""
    comment, par = adaptation.split("-")
    if comment not in ("centre", "reduit"):
        raise ValueError(f"adaptation inconnue : {adaptation!r}")
    noms, moyenne, ecart, _ = statistiques[par]
    rang = {n: i for i, n in enumerate(noms.tolist())}
    lignes = f[par].map(rang)
    if lignes.isna().any():
        raise ValueError(f"pas de statistiques pour {sorted(set(f[par][lignes.isna()]))[:3]}")
    lignes = lignes.to_numpy(dtype=int)
    Z = X - moyenne[lignes]
    return (Z / (ecart[lignes] + 1e-6) if comment == "reduit" else Z).astype(np.float32)


def noter(
    f: pd.DataFrame, X: np.ndarray, tete: str, train: np.ndarray, test: np.ndarray, cfg: dict
) -> tuple[np.ndarray, str]:
    """(scores des fenêtres `test`, unité des folds internes) de la tête apprise sur `train`.

    Tous les réglages (C, profondeur, alpha, époques) sont choisis dans `train`, folds internes
    groupés par point d'écoute. Les étiquettes de `test` sont masquées avant l'appel : aucune
    tête ne peut les lire."""
    from kit.heads.head import fit_and_score
    from kit.heads.regularization import Context, outside_class, regularizer_for, window_classes

    hors_train = np.ones(len(f), dtype=bool)
    hors_train[train] = False
    y = f["y"].to_numpy().astype(int).copy()
    if (y[train] < 0).any():
        raise ValueError("fenêtre sans étiquette sûre dans l'entraînement")
    y[hors_train] = 0
    labels = f["label"].to_numpy(dtype=object).copy()
    labels[hors_train | f["label"].isna().to_numpy()] = None
    classes = window_classes(labels, y)
    classes[hors_train] = outside_class("fond")
    contexte = Context(
        f["point"].astype(str).to_numpy(),
        (y == 0) & (classes != outside_class("fond")),
        classes=classes,
    )
    groupes, unite = C.groupes_internes(f, train)
    _, base, regularisation = regularizer_for(tete, cfg, contexte)
    scores = fit_and_score(
        base, X, y, groupes, train, test,
        C_grid=cfg["head"]["C_grid"], n_splits=cfg["head"]["n_splits"], seed=cfg["head"]["seed"],
        regularizer=regularisation,
    )  # fmt: skip
    scores = np.asarray(scores, dtype=np.float64)
    if scores.shape != (len(test),) or not np.isfinite(scores).all():
        raise ValueError(f"{tete} : scores non finis ou de mauvaise taille")
    return scores, unite


def _cle_tour(f: pd.DataFrame, train: np.ndarray, test: np.ndarray) -> str:
    """Même entraînement et même test : même clé, quel que soit le plan (la campagne « Molokoi
    2023 » et la forêt Molokoï ne se calculent qu'une fois)."""
    return hashlib.sha256(train.tobytes() + b"|" + test.tobytes()).hexdigest()[:12]


def calculer(t: Tache, sortie: Path) -> dict:
    """Une combinaison : ses tours (repris s'ils sont faits), puis son fichier de résultat."""
    debut = time.time()
    tete, _, adaptation = t.tete.partition("|")
    f, X = _donnees(t.encodeur, str(sortie))
    if adaptation:
        X = adapter(f, X, C.statistiques(t.encodeur, sortie), adaptation)
    cible = chemin_resultat(t, sortie)
    cache = sortie / "tours" / cible.parent.name / propre(t.tete)
    parts, calcules, secondes = [], 0, 0.0
    for nom, (train, test) in C.tours(f, t.plan).items():
        fichier = cache / f"{_cle_tour(f, train, test)}.npz"
        if fichier.exists():
            with np.load(fichier, allow_pickle=False) as z:
                scores, unite, duree = z["scores"], str(z["unite"]), float(z["duree_s"])
        else:
            t0 = time.time()
            scores, unite = noter(f, X, tete, train, test, _config())
            duree = time.time() - t0
            calcules += 1
            secondes += duree

            def enregistrer(tmp: Path, s=scores, u=unite, d=duree) -> None:
                with tmp.open("wb") as flux:
                    np.savez(flux, scores=s, unite=u, duree_s=d)

            C.ecrire_atomique(fichier, enregistrer)
        parts.append(
            f.iloc[test][["window_id", "extrait_id", "offset_s", "y"]].assign(
                score=scores, tour=nom, unite_interne=unite, duree_s=duree
            )
        )
    _ecrire_resultat(t, pd.concat(parts, ignore_index=True), cible)
    return {"tours_calcules": calcules, "secondes_calcul": round(secondes, 2),
            "duree_s": round(time.time() - debut, 1)}  # fmt: skip


def _ecrire_resultat(t: Tache, r: pd.DataFrame, cible: Path) -> None:
    r = r.assign(vague=t.vague, encodeur=t.encodeur, tete=t.tete, plan=t.plan)
    C.ecrire_atomique(cible, lambda tmp: r.to_parquet(tmp, index=False))


def moyenne_de_rangs(parts: list[pd.DataFrame], foret: pd.Series) -> pd.DataFrame:
    """Score d'un extrait = moyenne, sur les encodeurs, de son rang (0 à 1) parmi les extraits de
    la même forêt notés au même tour. Une ligne par extrait et par tour ; sans étiquette."""
    rangs = []
    for p in parts:
        s = p.groupby(["tour", "extrait_id"])["score"].max().reset_index()
        s["foret"] = s["extrait_id"].map(foret)
        s["rang"] = s.groupby(["tour", "foret"])["score"].rank(pct=True)
        rangs.append(s.set_index(["tour", "extrait_id"])["rang"])
    m = pd.concat(rangs, axis=1, join="inner").mean(axis=1).rename("score").reset_index()
    if any(len(r) != len(m) for r in rangs):
        raise ValueError("les encodeurs n'ont pas noté les mêmes extraits")
    return m.assign(window_id=m["extrait_id"], offset_s=np.nan, y=-1, unite_interne="",
                    duree_s=0.0)  # fmt: skip


def fusionner(t: Tache, sortie: Path) -> dict | None:
    """Moyenne de rangs, dès que ses composants sont finis ; None sinon."""
    sources = [chemin_resultat(Tache(1, e, t.tete, t.plan), sortie) for e in composants(t.encodeur)]
    if not all(s.exists() for s in sources):
        return None
    t0 = time.time()
    f = pd.read_parquet(C.dossier_dev(composants(t.encodeur)[0], sortie) / "fenetres.parquet",
                        columns=["extrait_id", "foret"])  # fmt: skip
    foret = f.drop_duplicates("extrait_id").set_index("extrait_id")["foret"]
    r = moyenne_de_rangs([pd.read_parquet(s) for s in sources], foret)
    _ecrire_resultat(t, r, chemin_resultat(t, sortie))
    return {"tours_calcules": 0, "secondes_calcul": 0.0, "duree_s": round(time.time() - t0, 1)}


# --- Processus ------------------------------------------------------------------------------------


def priorite_basse() -> None:
    import psutil

    basse = psutil.IDLE_PRIORITY_CLASS if sys.platform == "win32" else 15
    psutil.Process().nice(basse)


def borner_les_fils(fils: int) -> None:
    """Fils de calcul d'un processus : BLAS et OpenMP (variables lues à l'import, posées par le
    parent), torch, et les forêts du kit (`N_JOBS` = -1 par défaut : tous les cœurs)."""
    from kit.heads import classiques

    classiques.N_JOBS = fils
    try:
        import torch

        torch.set_num_threads(fils)
    except ImportError:
        pass


_ECARTS: list[str] = []  # dans un processus de calcul : ce qui diffère du figé à son démarrage


def _demarrer(fils: int, fige: dict[str, str]) -> None:
    """Tout le code est importé ici, puis comparé au figé : une modification du dépôt pendant le
    calcul ne touche ni un processus déjà parti, ni (sans être vue) un processus relancé."""
    import warnings

    priorite_basse()
    borner_les_fils(fils)
    for f in _sources():
        if f.parts[0] == "kit":
            importlib.import_module(".".join(f.with_suffix("").parts).removesuffix(".__init__"))
    _ECARTS[:] = ecarts(fige, signature())
    warnings.filterwarnings("ignore")  # convergence, classes rares : le journal garde les erreurs


def _travailler(t: Tache, sortie: str) -> dict:
    if _ECARTS:
        return {"etat": "changé", "ecarts": list(_ECARTS)}
    try:
        return {"etat": "fini"} | calculer(t, Path(sortie))
    except Exception:  # noqa: BLE001 - une combinaison en erreur n'arrête pas le banc
        return {"etat": "erreur", "trace": traceback.format_exc()}


class Journal:
    def __init__(self, sortie: Path):
        self.chemin = sortie / "journal.jsonl"
        self.chemin.parent.mkdir(parents=True, exist_ok=True)

    def ecrire(self, **ligne) -> None:
        ligne = {"quand": time.strftime("%Y-%m-%d %H:%M:%S")} | ligne
        with self.chemin.open("a", encoding="utf-8") as f:
            f.write(json.dumps(ligne, ensure_ascii=False) + "\n")


def verrou(sortie: Path):
    """Un seul banc à la fois : deux lancements écriraient les mêmes fichiers."""
    import psutil

    chemin = sortie / "banc.pid"
    if chemin.exists():
        pid = int(chemin.read_text() or 0)
        if pid != os.getpid() and psutil.pid_exists(pid):
            noms = " ".join(psutil.Process(pid).cmdline())
            if "banc.py" in noms:
                raise SystemExit(f"un banc tourne déjà (processus {pid})")
    chemin.parent.mkdir(parents=True, exist_ok=True)
    chemin.write_text(str(os.getpid()))
    return chemin


# --- Durées ---------------------------------------------------------------------------------------

# Part des fenêtres apprises et nombre de tours, face à un tour du plan principal : au premier
# ordre, le plan imbriqué apprend sur un tiers des données, les deux autres sur presque tout.
POIDS_PLAN = {"foret": 3.0, "imbrique": 1.5, "campagne": 6.0, "point": 6.0}


def couts(sortie: Path) -> dict[str, float]:
    """{« encodeur|tête » : secondes d'un tour du plan principal} : mesures de couts.json, puis
    durées réelles du journal (plan principal calculé en entier), qui les remplacent."""
    mesures = {}
    if COUTS_FICHIER.exists():
        mesures = json.loads(COUTS_FICHIER.read_text("utf-8"))["secondes_par_tour"]
    chemin = sortie / "journal.jsonl"
    for ligne in chemin.read_text("utf-8").splitlines() if chemin.exists() else []:
        try:
            r = json.loads(ligne)
        except json.JSONDecodeError:  # dernière ligne coupée par un arrêt
            continue
        if r.get("etat") == "fini" and r.get("plan") == "foret" and r.get("tours_calcules") == 3:
            mesures[f"{r['encodeur']}|{r['tete']}"] = r["secondes_calcul"] / 3
    return mesures


def cout_dun_tour(encodeur: str, tete: str, mesures: dict[str, float]) -> float:
    """Secondes d'un tour pour un encodeur seul : la mesure ; sinon celle d'un autre encodeur,
    au rapport médian des têtes mesurées sur les deux ; sinon `COUT_INCONNU`."""
    if f"{encodeur}|{tete}" in mesures:
        return mesures[f"{encodeur}|{tete}"]
    transposes = []
    for autre in C.ENCODEURS:
        if f"{autre}|{tete}" not in mesures:
            continue
        rapports = [
            mesures[f"{encodeur}|{t}"] / max(v, 0.01)
            for e, _, t in (k.partition("|") for k in mesures)
            if e == autre and f"{encodeur}|{t}" in mesures
            for v in [mesures[f"{autre}|{t}"]]
        ]
        rapport = float(np.median(rapports)) if rapports else 1.0
        transposes.append(mesures[f"{autre}|{tete}"] * rapport)
    return float(np.mean(transposes)) if transposes else COUT_INCONNU


def estimer(t: Tache, mesures: dict[str, float]) -> float:
    """Durée estimée d'une combinaison sur un processus, en secondes."""
    if t.encodeur.startswith("rang:"):
        return 0.0
    parts = composants(t.encodeur)
    tete = t.tete.split("|")[0]
    base = re.split(r"[+:]", tete)[0]
    # mises bout à bout : dimensions additionnées, coût des têtes linéaires en proportion
    connues = {k.partition("|")[2] for k in mesures}
    if t.tete in connues:
        return POIDS_PLAN[t.plan] * sum(cout_dun_tour(e, t.tete, mesures) for e in parts)
    total = sum(cout_dun_tour(e, tete if tete in connues else base, mesures) for e in parts)
    if tete not in connues:  # régularisation non mesurée
        total *= {"logistic+R76": 13 / 5, "logistic+R79": 2.0}.get(tete, 1.2)
    return total * POIDS_PLAN[t.plan]


def ordonner(liste: list[Tache], mesures: dict[str, float]) -> list[Tache]:
    """Du plus rapide au plus lent ; à durée égale, le plan principal d'abord."""
    return sorted(liste, key=lambda t: (estimer(t, mesures), C.PLANS.index(t.plan), t.nom))


def etat(liste: list[Tache], sortie: Path, processus: int) -> pd.DataFrame:
    mesures = couts(sortie)
    d = pd.DataFrame([asdict(t) for t in liste])
    d["fini"] = [chemin_resultat(t, sortie).exists() for t in liste]
    d["erreur"] = [chemin_erreur(t, sortie).exists() for t in liste]
    d["heures"] = [estimer(t, mesures) / 3600 for t in liste]
    reste = d[~d["fini"]]
    print(f"{len(d)} combinaisons × plans : {int(d['fini'].sum())} finies, "
          f"{int(d['erreur'].sum())} en erreur, {len(reste)} à faire")  # fmt: skip
    print(f"durée estimée du reste : {reste['heures'].sum():.1f} h de processus, "
          f"soit {reste['heures'].sum() / processus:.1f} h à {processus} processus")  # fmt: skip
    print(reste.groupby("plan")["heures"].sum().round(1).to_string())
    par_tete = reste.assign(tete=reste["tete"].str.split(r"[|]").str[0])
    print(par_tete.groupby("tete")["heures"].sum().sort_values().tail(12).round(2).to_string())
    return d


def lancer(liste: list[Tache], sortie: Path, processus: int, minutes: float | None = None) -> int:
    """Fait ce qui manque, `processus` combinaisons à la fois. Rend le nombre d'erreurs.

    Un processus tué (mémoire) casse tout le bassin sans dire quelle combinaison est en cause :
    celles qui tournaient sont suspectes et repassent une par une, seules. Celle qui tombe seule est
    la coupable et part en erreur ; les autres finissent normalement."""
    fils = max(1, COEURS // processus)
    for v in FILS:
        os.environ[v] = str(fils)  # hérité par les processus de calcul, avant leurs imports
    fichier_verrou = verrou(sortie)
    try:
        fige = figer(sortie)
    except BaseException:
        fichier_verrou.unlink(missing_ok=True)
        raise
    priorite_basse()
    journal = Journal(sortie)
    a_faire = [t for t in ordonner(liste, couts(sortie)) if not chemin_resultat(t, sortie).exists()]
    rangs = [t for t in a_faire if t.encodeur.startswith("rang:")]
    file = [t for t in a_faire if not t.encodeur.startswith("rang:")]
    journal.ecrire(etat="début", a_faire=len(a_faire), processus=processus, fils=fils)
    erreurs, fin = 0, None if minutes is None else time.time() + 60 * minutes
    suspectes: list[Tache] = []
    change: list[str] = []

    def conclure(t: Tache, r: dict) -> int:
        trace = r.pop("trace", None)
        journal.ecrire(**asdict(t), **r, **({"erreur": trace.strip().splitlines()[-1]}
                                            if trace else {}))  # fmt: skip
        if trace:
            texte = f"{t.nom}\n\n{trace}"
            C.ecrire_atomique(chemin_erreur(t, sortie), lambda tmp: tmp.write_text(texte, "utf-8"))
        else:
            chemin_erreur(t, sortie).unlink(missing_ok=True)
        print(f"{time.strftime('%d/%m %H:%M')} {r['etat']} {t.nom} ({r.get('duree_s', '-')} s), "
              f"reste {len(file) + len(suspectes) + len(en_cours)}", flush=True)  # fmt: skip
        return int(bool(trace))

    def fusionner_les_pretes() -> int:
        n = 0
        for t in list(rangs):
            try:
                r = fusionner(t, sortie)
                r = r and {"etat": "fini"} | r
            except Exception:  # noqa: BLE001
                r = {"etat": "erreur", "trace": traceback.format_exc()}
            if r:
                rangs.remove(t)
                n += conclure(t, r)
        return n

    en_cours: dict = {}

    def bassin() -> ProcessPoolExecutor:
        return ProcessPoolExecutor(processus, initializer=_demarrer, initargs=(fils, fige))

    executeur = bassin()
    try:
        erreurs += fusionner_les_pretes()
        while file or suspectes or en_cours:
            if change or (fin is not None and time.time() > fin):
                file.clear()  # laisse finir ce qui tourne ; le reste attend le prochain lancement
                suspectes.clear()
            isolee = bool(suspectes)
            source, places = (suspectes, 1) if isolee else (file, processus)
            while source and len(en_cours) < places:
                t = source.pop(0)
                try:
                    en_cours[executeur.submit(_travailler, t, str(sortie))] = t
                except BrokenProcessPool:  # mort entre deux soumissions : rien n'est perdu
                    source.insert(0, t)
                    break
            if not en_cours:
                if not (file or suspectes):
                    break
                executeur.shutdown(wait=False, cancel_futures=True)
                executeur = bassin()
                continue
            finis, _ = wait(en_cours, return_when=FIRST_COMPLETED)
            casse = []
            for x in finis:
                t = en_cours.pop(x)
                try:
                    r = x.result()
                except BrokenProcessPool:
                    casse.append(t)
                    continue
                if r["etat"] == "changé":
                    change = r["ecarts"]
                    continue
                erreurs += conclure(t, r)
            if casse:
                casse += en_cours.values()  # le bassin entier est perdu
                en_cours.clear()
                if isolee:
                    trace = "processus de calcul tué deux fois, la seconde en tournant seule"
                    erreurs += conclure(casse[0], {"etat": "erreur", "trace": trace})
                else:
                    suspectes += casse
                executeur.shutdown(wait=False, cancel_futures=True)
                executeur = bassin()
            erreurs += fusionner_les_pretes()
    finally:
        executeur.shutdown(wait=True, cancel_futures=True)
        journal.ecrire(etat="fin", erreurs=erreurs)
        fichier_verrou.unlink(missing_ok=True)
    if change:
        raise SystemExit("arrêté, réglages ou code changés pendant le calcul :\n  "
                         + "\n  ".join(change))  # fmt: skip
    return erreurs


def mesurer(tetes: list[str], encodeur: str, sortie: Path, fils: int) -> None:
    """Durée d'un tour du plan principal (Mataroni écartée) pour chaque tête, ajoutée à couts.json.
    Aucun score n'est écrit ni affiché : seule la durée sort."""
    for v in FILS:
        os.environ[v] = str(fils)
    from threadpoolctl import threadpool_limits

    borner_les_fils(fils)
    f, X = _donnees(encodeur, str(sortie))
    train, test = C.tours(f, "foret")["ecarte=mataroni"]
    connus = json.loads(COUTS_FICHIER.read_text("utf-8")) if COUTS_FICHIER.exists() else {
        "note": "secondes d'un tour du plan principal (Mataroni écartée), réglages internes "
        "compris ; machine partagée au moment de la mesure", "secondes_par_tour": {},
    }  # fmt: skip
    with threadpool_limits(fils):
        for tete in tetes:
            t0 = time.time()
            noter(f, X, tete, train, test, _config())
            connus["secondes_par_tour"][f"{encodeur}|{tete}"] = round(time.time() - t0, 2)
            connus["fils"] = fils
            C.ecrire_json(COUTS_FICHIER, connus)
            print(f"{encodeur} {tete} : {time.time() - t0:.1f} s", flush=True)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--processus", type=int, default=4, choices=(1, 2, 4))
    ap.add_argument("--vagues", type=int, nargs="+", default=[1, 2])
    ap.add_argument("--plans", nargs="+", default=list(C.PLANS), choices=C.PLANS)
    ap.add_argument("--encodeurs", nargs="+", default=None)
    ap.add_argument("--tetes", nargs="+", default=None)
    ap.add_argument("--etat", action="store_true", help="montrer le plan sans rien lancer")
    aide = "réglages ou code changés : mettre les résultats de côté, tout refaire"
    ap.add_argument("--refiger", action="store_true", help=aide)
    ap.add_argument("--minutes", type=float, default=None, help="ne plus rien lancer après")
    ap.add_argument("--mesurer", nargs="+", default=None, metavar="TETE",
                    help="mesurer la durée d'un tour de ces têtes")  # fmt: skip
    ap.add_argument("--sortie", type=Path, default=C.SORTIE)
    args = ap.parse_args()
    if args.mesurer:
        for e in args.encodeurs or [PERCH]:
            mesurer(args.mesurer, e, args.sortie, COEURS // args.processus)
        return
    liste = taches(tuple(args.vagues), tuple(args.plans), args.encodeurs, args.tetes)
    if not liste:
        raise SystemExit("aucune combinaison ne correspond aux filtres")
    if args.etat:
        etat(liste, args.sortie, args.processus)
        changes = ecarts_au_fige(args.sortie)
        if changes:
            print("ATTENTION, changé depuis le premier lancement :\n  " + "\n  ".join(changes))
        return
    if args.refiger:
        fichier_verrou = verrou(args.sortie)  # refusé si un banc tourne
        ancien = mettre_de_cote(args.sortie)
        fichier_verrou.unlink(missing_ok=True)
        print(f"anciens résultats : {ancien}" if ancien else "rien à mettre de côté")
    from kit.pipeline import keep_awake  # PC tenu éveillé pendant le calcul, rendu à la fin

    with keep_awake():
        erreurs = lancer(liste, args.sortie, args.processus, args.minutes)
    print(f"terminé, {erreurs} erreur(s)")


if __name__ == "__main__":
    main()
