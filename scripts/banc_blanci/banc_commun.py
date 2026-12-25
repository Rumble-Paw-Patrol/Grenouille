"""Ce que partagent les scripts du banc encodeurs × têtes d'A. blanci : dossiers, lieux, plans de
validation croisée, lecture des données de développement, mesures.

Règle du banc : rien ici ne donne le chemin du jeu test_v1, sauf `dossier_test`, que seuls
`extraire.py` (qui l'écrit) et `juger_test.py` (qui le lit une fois) appellent.
"""

from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import sys
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("KIT_DETECTEUR", "Blanci")  # lu à l'import de kit

SORTIE = ROOT / "rapports" / "autonomie-noel" / "banc"  # non versionné
ENCODEURS = ("birdnet-bacpipe1.3.5", "perch_v2-bacpipe1.3.5", "birdnet_v3_0-3.0.1")
NOMS = {
    "perch_v2-bacpipe1.3.5": "Perch 2.0",
    "birdnet-bacpipe1.3.5": "BirdNET 2.4",
    "birdnet_v3_0-3.0.1": "BirdNET 3.0.1",
}
SURS = ("blanci", "blanci_chorus")  # A. blanci sûr ; blanci_uncertain ne compte pas
# Continuum de Kaw : Trésor est une enclave dans Kaw ; CDR, Patawa et RNRT le prolongent
# (documentation/prez/plan-prez-11-mi-parcours.md, diapo 4).
FORETS = dict.fromkeys(
    ("Kaw", "Tresor", "CDR", "PatawaEst", "PatawaOuest", "RNRT"), "continuum_kaw"
) | {"Molokoi": "molokoi", "Mataroni": "mataroni"}
NOMS_FORETS = {"continuum_kaw": "continuum de Kaw", "molokoi": "Molokoï", "mataroni": "Mataroni"}
FILES_DEV = ("lot1", "lot2")
PLANS = ("foret", "campagne", "point", "imbrique")
MIN_POSITIFS = 10  # campagne jugée par son AP à partir de ce nombre d'extraits positifs
SEED = 0


def dossier_dev(encodeur: str, sortie: Path = SORTIE) -> Path:
    return Path(sortie) / "donnees" / encodeur


def dossier_test(encodeur: str, sortie: Path = SORTIE) -> Path:
    """Données de test_v1 : écrites par extraire.py, lues par juger_test.py seulement."""
    return Path(sortie) / "donnees_test_v1" / encodeur


def connecter(db: Path | str) -> sqlite3.Connection:
    """La base en lecture seule, jamais copiée."""
    con = sqlite3.connect(f"file:{Path(db).as_posix()}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    return con


def ecrire_atomique(chemin: Path, ecrire) -> None:
    """`ecrire(temporaire)` puis remplacement d'un coup : jamais de fichier à moitié écrit."""
    chemin = Path(chemin)
    chemin.parent.mkdir(parents=True, exist_ok=True)
    tmp = chemin.with_name(f"{chemin.name}.{os.getpid()}.tmp")
    try:
        ecrire(tmp)
        os.replace(tmp, chemin)
    finally:
        tmp.unlink(missing_ok=True)


def ecrire_json(chemin: Path, valeur) -> None:
    texte = json.dumps(valeur, indent=1, ensure_ascii=False, default=str)
    ecrire_atomique(chemin, lambda t: t.write_text(texte, encoding="utf-8"))


# --- Données de développement --------------------------------------------------------------------


def empreinte(f: pd.DataFrame, X: np.ndarray) -> str:
    """Empreinte des fenêtres (identité, extrait, étiquette), des groupes et des embeddings."""
    h = hashlib.sha256()
    cols = ["window_id", "extrait_id", "y", "y_extrait", "point", "campagne", "foret"]
    h.update(f[cols].to_csv(index=False).encode("utf-8"))
    h.update(np.ascontiguousarray(X).tobytes())
    return h.hexdigest()[:12]


def _lire(dossier: Path) -> tuple[pd.DataFrame, np.ndarray]:
    f = pd.read_parquet(dossier / "fenetres.parquet")
    X = np.load(dossier / "X16.npy").astype(np.float32)
    if len(f) != len(X):
        raise ValueError(f"{dossier} : {len(f)} fenêtres et {len(X)} embeddings")
    return f, X


def concatener(parts: list[tuple[pd.DataFrame, np.ndarray]]) -> tuple[pd.DataFrame, np.ndarray]:
    """Embeddings de plusieurs encodeurs mis bout à bout, sur les fenêtres du plus large.

    La grille retenue est celle de l'encodeur aux fenêtres les plus longues (Perch 2.0, 5 s) ;
    l'embedding d'un autre encodeur y est la moyenne de ses fenêtres entièrement contenues
    dans la fenêtre longue (une ou deux de 3 s dans 5 s). Une fenêtre longue qui n'en contient
    aucune est écartée. Chaque bloc est ramené à la norme 1 avant la mise bout à bout, pour
    qu'aucun encodeur ne pèse plus par sa seule échelle."""
    ordre = sorted(range(len(parts)), key=lambda i: -float(parts[i][0]["dur_s"].iloc[0]))
    base, Xb = parts[ordre[0]]
    base = base.reset_index(drop=True)
    blocs = {ordre[0]: Xb}
    garde = np.ones(len(base), dtype=bool)
    for i in ordre[1:]:
        f, X = parts[i]
        lignes = f.reset_index(drop=True).groupby("extrait_id").indices
        bloc = np.zeros((len(base), X.shape[1]), dtype=np.float32)
        t0, t1 = f["offset_s"].to_numpy(), (f["offset_s"] + f["dur_s"]).to_numpy()
        colonnes = base["extrait_id"], base["offset_s"], base["dur_s"]
        for k, (ext, a, d) in enumerate(zip(*colonnes, strict=True)):
            at = lignes.get(ext, np.zeros(0, dtype=int))
            at = at[(t0[at] >= a - 1e-3) & (t1[at] <= a + d + 1e-3)]
            if len(at):
                bloc[k] = X[at].mean(axis=0)
            else:
                garde[k] = False
        blocs[i] = bloc
    normes = [
        blocs[i] / np.maximum(np.linalg.norm(blocs[i], axis=1, keepdims=True), 1e-9)
        for i in range(len(parts))
    ]
    return base[garde].reset_index(drop=True), np.hstack(normes)[garde]


def extraits_communs(sortie: Path = SORTIE, dossier=dossier_dev) -> frozenset[str]:
    """Extraits présents dans les données des trois encodeurs. Un stock peut manquer de quelques
    enregistrements : sans cette règle, un encodeur apprendrait sur d'autres extraits que les
    autres, le plan par point d'écoute ne serait pas découpé pareil et les rangs ne se
    moyenneraient pas. `dossier` : `dossier_test` pour test_v1 (juger_test.py seulement)."""
    chemins = [dossier(e, sortie) / "fenetres.parquet" for e in ENCODEURS]
    return _communs(tuple((str(c), c.stat().st_mtime_ns) for c in chemins))


@lru_cache(maxsize=8)
def _communs(fichiers: tuple[tuple[str, int], ...]) -> frozenset[str]:
    tables = (pd.read_parquet(c, columns=["extrait_id"])["extrait_id"] for c, _ in fichiers)
    return frozenset.intersection(*(frozenset(t) for t in tables))


def garder(f: pd.DataFrame, X: np.ndarray, extraits) -> tuple[pd.DataFrame, np.ndarray]:
    """Les fenêtres de ces extraits seulement ; une erreur si l'un n'a aucune fenêtre."""
    ici = f["extrait_id"].isin(extraits).to_numpy()
    f = f[ici].reset_index(drop=True)
    if f["extrait_id"].nunique() != len(extraits):
        raise ValueError(f"{len(extraits) - f['extrait_id'].nunique()} extraits sans fenêtre")
    return f, X[ici]


def charger_dev(encodeur: str, sortie: Path = SORTIE) -> tuple[pd.DataFrame, np.ndarray]:
    """(fenêtres, embeddings float32) de lot1 + lot2, extraits communs aux trois encodeurs ;
    « A+B » : encodeurs mis bout à bout.

    `y` : étiquette de la fenêtre (1, 0, ou -1 : bord, doute ; jamais apprise, mais notée,
    comme en service) ; `y_extrait` : vérité de l'extrait de 30 s, la même pour tout encodeur."""
    f, X = (
        concatener([_lire(dossier_dev(e, sortie)) for e in encodeur.split("+")])
        if ("+" in encodeur)
        else _lire(dossier_dev(encodeur, sortie))
    )
    interdits = set(f["file"]) - set(FILES_DEV)
    if interdits:
        raise ValueError(f"{encodeur} : files hors du développement {sorted(interdits)}")
    return garder(f, X, extraits_communs(sortie))


def statistiques(encodeur: str, sortie: Path = SORTIE) -> dict[str, tuple]:
    """{« point » | « campagne » : (noms, moyennes, écarts-types, effectifs)}, sans étiquette."""
    with np.load(dossier_dev(encodeur, sortie) / "statistiques.npz", allow_pickle=False) as z:
        return {
            par: tuple(z[f"{par}_{c}"] for c in ("noms", "moyenne", "ecart", "effectif"))
            for par in ("point", "campagne")
        }


# --- Plans de validation croisée -----------------------------------------------------------------


def tours(f: pd.DataFrame, plan: str, seed: int = SEED) -> dict[str, tuple[np.ndarray, np.ndarray]]:
    """{nom du tour : (fenêtres d'entraînement, fenêtres notées)}, indices dans `f`.

    L'entraînement ne garde que les fenêtres étiquetées (y de 0 ou 1) ; toutes les fenêtres du
    groupe écarté sont notées. Un groupe n'est jamais des deux côtés.
    - foret : une forêt écartée à la fois (plan principal, trois tours) ;
    - campagne : une campagne de pose écartée à la fois (sept tours) ;
    - point : cinq paquets de points d'écoute, tirés à graine fixe et équilibrés en positifs ;
    - imbrique : appris sur UNE forêt, noté sur les deux autres (sert à choisir une méthode pour
      la forêt f sans qu'aucun modèle consulté n'ait vu f)."""
    etiquetee = f["y"].to_numpy() >= 0
    if plan in ("foret", "campagne", "imbrique"):
        g = f["foret" if plan != "campagne" else "campagne"].astype(str).to_numpy()
        out = {}
        for nom in sorted(set(g)):
            dedans = g == nom
            train, test = (dedans, ~dedans) if plan == "imbrique" else (~dedans, dedans)
            cle = f"appris={nom}" if plan == "imbrique" else f"ecarte={nom}"
            out[cle] = np.flatnonzero(train & etiquetee), np.flatnonzero(test)
        return out
    if plan == "point":
        from kit.evaluation.evaluate import fold_assignment

        e = extraits_de(f)
        paquets = fold_assignment(e["point"].to_numpy(), e["y"].to_numpy() == 1, 5, seed)
        k = f["point"].map(paquets).to_numpy()
        return {
            f"paquet={i}": (np.flatnonzero((k != i) & etiquetee), np.flatnonzero(k == i))
            for i in sorted(set(k.tolist()))
        }
    raise ValueError(f"plan inconnu : {plan!r} ({', '.join(PLANS)})")


def groupes_internes(f: pd.DataFrame, train: np.ndarray) -> tuple[np.ndarray, str]:
    """(groupe de chaque fenêtre pour les folds internes, unité) : le point d'écoute. Si moins de
    deux points d'écoute de l'entraînement ont des positifs, aucun réglage ne pourrait se
    choisir : l'unité devient le jour d'enregistrement au point (seul cas : plan imbriqué,
    appris sur Molokoï, un seul point d'écoute)."""
    point = f["point"].astype(str)
    positifs = point.iloc[train][f["y"].to_numpy()[train] == 1]
    if positifs.nunique() >= 2:
        return point.to_numpy(), "point"
    return (point + "|" + f["jour"].astype(str)).to_numpy(), "jour"


# --- De la fenêtre à l'extrait -------------------------------------------------------------------

COLONNES_EXTRAIT = ["point", "campagne", "foret", "jour", "recording_id"]


def extraits_de(f: pd.DataFrame) -> pd.DataFrame:
    """Une ligne par extrait : vérité et lieux (index : extrait_id, trié)."""
    g = f.groupby("extrait_id")
    return g[COLONNES_EXTRAIT].first().assign(y=g["y_extrait"].first())


def scores_extraits(f: pd.DataFrame, scores: np.ndarray, unite: str = "extrait_id") -> pd.Series:
    """Score d'un extrait (ou d'un enregistrement) : le plus haut de ses fenêtres."""
    return pd.Series(np.asarray(scores, dtype=float)).groupby(f[unite].to_numpy()).max()


# --- Mesures -------------------------------------------------------------------------------------


def ap_ponderee(y: np.ndarray, scores: np.ndarray, poids: np.ndarray) -> np.ndarray:
    """Précision moyenne pour chaque ligne de `poids` (tirages, unités) ; ex æquo pris ensemble,
    comme `sklearn.metrics.average_precision_score(sample_weight=…)`. NaN sans positif ou sans
    négatif dans le tirage."""
    y, scores = np.asarray(y).astype(float), np.asarray(scores, dtype=float)
    W = np.atleast_2d(np.asarray(poids, dtype=float))
    ordre = np.argsort(-scores, kind="stable")
    s, W = scores[ordre], W[:, ordre]
    fin = np.append(np.flatnonzero(np.diff(s)), len(s) - 1)  # dernier rang de chaque ex æquo
    vrais = np.cumsum(W * y[ordre], axis=1)[:, fin]
    tous = np.cumsum(W, axis=1)[:, fin]
    total = vrais[:, -1:]
    with np.errstate(invalid="ignore", divide="ignore"):
        precision = np.where(tous > 0, vrais / tous, 0.0)
        gain = np.diff(vrais, axis=1, prepend=0.0) / total
        ap = (precision * gain).sum(axis=1)
    defini = (total[:, 0] > 0) & (tous[:, -1] > total[:, 0])
    return np.where(defini, ap, np.nan)


def ap(y: np.ndarray, scores: np.ndarray, poids: np.ndarray | None = None) -> float:
    w = np.ones(len(np.asarray(y))) if poids is None else poids
    return float(ap_ponderee(y, scores, w)[0])


def rappel_a_fausses_alertes(y: np.ndarray, scores: np.ndarray, part: float) -> float:
    """Part des extraits positifs au-dessus du seuil le plus bas qui laisse passer au plus
    `part` des extraits négatifs (nombre arrondi à l'entier inférieur)."""
    y, s = np.asarray(y), np.asarray(scores, dtype=float)
    neg = np.sort(s[y == 0])[::-1]
    if not len(neg) or not (y == 1).any():
        return float("nan")
    permis = int(np.floor(part * len(neg) + 1e-9))
    if permis >= len(neg):
        return 1.0
    return float((s[y == 1] > neg[permis]).mean())


def precision_au_rappel(y: np.ndarray, scores: np.ndarray, rappel: float) -> float:
    """Précision au seuil le plus haut qui retrouve au moins `rappel` des positifs."""
    y, s = np.asarray(y), np.asarray(scores, dtype=float)
    pos = np.sort(s[y == 1])[::-1]
    if not len(pos):
        return float("nan")
    seuil = pos[int(np.ceil(rappel * len(pos) - 1e-9)) - 1]
    return float((y[s >= seuil] == 1).mean())
