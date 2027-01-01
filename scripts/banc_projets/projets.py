"""Ce que partagent les scripts du banc encodeurs × têtes de Gunshot, Rain et Kwata : projets,
jeux et sources, lecture des données extraites, apprentissage plafonné, plans de validation.

Protocole : PROTOCOLE.md. Un processus = un projet : le kit lit les cibles du détecteur à son
import, `choisir` passe donc avant tout import de `kit`. Les outils sans rapport avec A. blanci
(écriture d'un coup, AP pondérée, encodeurs mis bout à bout, appel d'une tête) viennent de
scripts/banc_blanci/, sans copie ni modification.
"""

from __future__ import annotations

import hashlib
import json
import os
import sys
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
SORTIE = ROOT / "rapports" / "swarm-janvier" / "banc-projets"  # non versionné
PROJETS = ("Gunshot", "Rain", "Kwata")

os.environ.setdefault("KIT_DETECTEUR", PROJETS[0])  # avant banc_commun, qui mettrait Blanci
for d in (ROOT, ROOT / "scripts" / "banc_blanci"):
    if str(d) not in sys.path:
        sys.path.append(str(d))

import banc as B  # noqa: E402, F401  (rendu aux autres scripts : P.B)
import banc_commun as C  # noqa: E402

ENCODEURS, NOMS = C.ENCODEURS, C.NOMS
PERCH = "perch_v2-bacpipe1.3.5"
SEED = 0

# Jeux d'une même publication : ils sortent ensemble de l'apprentissage. hardRain (Brésil et Java) :
# mêmes auteurs, même tri, mêmes clips de 15 s ; BE-Ambient et HTS-Forest : même compilation,
# CoarseSoundNet (documentation/tirs-pluie-kwata/jeux-importes.md).
SOURCES = {
    "hardrain-bresil": "hardrain", "hardrain-java": "hardrain",
    "beambient": "coarsesoundnet", "htsforest": "coarsesoundnet",
}  # fmt: skip
# Jeux tirés de sources sur lesquelles Perch 2.0 a appris (protocole.md de tirs-pluie-kwata).
CONTAMINES_PERCH = ("esc50", "inaturalist", "tierstimmenarchiv")
# Référence des comparaisons, fixée d'avance : la sortie de Perch sans entraînement dont la
# définition est celle des positifs du jeu (le genre Ateles pour Kwata).
REFERENCES = {"Gunshot": "classe", "Rain": "classe", "Kwata": "variante"}

MIN_FICHIERS = 10  # de chaque classe, pour qu'un jeu soit noté
PLAFOND = 1000  # fenêtres apprises au plus, par jeu et par classe
VOISIN = 0.95  # cosinus de deux fenêtres (Perch) à partir duquel deux fichiers sont « voisins »
PLANS = ("jeu", "point", "imbrique")
PAQUET_FICHIERS = 500  # mémoire seulement : sans effet sur les scores


def choisir(projet: str) -> str:
    """Fixe le détecteur du processus. Refuse si le kit a déjà lu les cibles d'un autre."""
    if projet not in PROJETS:
        raise ValueError(f"projet inconnu : {projet!r} ({', '.join(PROJETS)})")
    lu = "kit.inputs.labels" in sys.modules
    if lu and os.environ.get("KIT_DETECTEUR") != projet:
        raise RuntimeError(f"kit déjà chargé pour {os.environ.get('KIT_DETECTEUR')} : "
                           f"un processus par projet, pas {projet}")  # fmt: skip
    os.environ["KIT_DETECTEUR"] = projet
    return projet


def source_de(jeu: str) -> str:
    return SOURCES.get(jeu, jeu)


def dossier(projet: str, sortie: Path = SORTIE) -> Path:
    return Path(sortie) / projet


def dossier_donnees(projet: str, encodeur: str, sortie: Path = SORTIE) -> Path:
    return dossier(projet, sortie) / "donnees" / encodeur


# --- Données extraites ----------------------------------------------------------------------------

COLONNES = ["window_id", "recording_id", "offset_s", "dur_s", "jeu", "source", "point", "label",
            "y"]  # fmt: skip


def empreinte(f: pd.DataFrame, X: np.ndarray) -> str:
    """Empreinte des fenêtres (identité, lieu, étiquette) et de leurs embeddings."""
    h = hashlib.sha256(f[COLONNES].to_csv(index=False).encode("utf-8"))
    h.update(np.ascontiguousarray(X).tobytes())
    return h.hexdigest()[:12]


def _lire(projet: str, encodeur: str, sortie: Path) -> tuple[pd.DataFrame, np.ndarray]:
    d = dossier_donnees(projet, encodeur, sortie)
    f, X = pd.read_parquet(d / "fenetres.parquet"), np.load(d / "X16.npy", mmap_mode="r")
    meta = json.loads((d / "meta.json").read_text("utf-8"))
    if len(f) != len(X) or empreinte(f, X) != meta["empreinte"]:
        raise ValueError(f"{d} : données et meta.json ne correspondent pas ; réextraire")
    return f, X


def fichiers(projet: str, sortie: Path = SORTIE) -> pd.DataFrame:
    """Une ligne par fichier noté ou appris (index : recording_id, trié) : jeu, source, point,
    y, duree_s, frequence_hz, note (vrai si son jeu a assez de fichiers des deux classes)."""
    return pd.read_parquet(dossier(projet, sortie) / "donnees" / "fichiers.parquet")


def voisins(projet: str, sortie: Path = SORTIE) -> pd.DataFrame:
    """Paires de fichiers de deux points différents dont deux fenêtres se ressemblent presque
    à l'identique (colonnes a, b, cosinus)."""
    return pd.read_parquet(dossier(projet, sortie) / "donnees" / "voisins.parquet")


def _bout_a_bout(parts: list[tuple[pd.DataFrame, np.ndarray]]) -> tuple[pd.DataFrame, np.ndarray]:
    """`banc_commun.concatener`, appelé par paquets de fichiers et rendu en 16 bits : d'un bloc, les
    trois encodeurs de Rain demanderaient plus de 2 Go. Une fenêtre ne se réunit qu'à celles de
    son fichier : le découpage ne change rien."""
    noms = sorted(set(parts[0][0]["recording_id"]))
    tables, blocs = [], []
    for a in range(0, len(noms), PAQUET_FICHIERS):
        paquet = []
        for f, X in parts:
            lignes = np.flatnonzero(f["recording_id"].isin(noms[a : a + PAQUET_FICHIERS]))
            g = f.iloc[lignes].reset_index(drop=True)
            paquet.append((g.assign(extrait_id=g["recording_id"]), X[lignes].astype(np.float32)))
        g, Z = C.concatener(paquet)
        ordre = np.lexsort((g["offset_s"], g["recording_id"]))  # le même quel que soit le paquet
        tables.append(g.iloc[ordre])
        blocs.append(Z[ordre].astype(np.float16))
    return pd.concat(tables, ignore_index=True), np.vstack(blocs)


def charger(projet: str, encodeur: str, sortie: Path = SORTIE) -> tuple[pd.DataFrame, np.ndarray]:
    """(fenêtres, embeddings) ; « A+B » : encodeurs mis bout à bout sur les fenêtres de Perch
    (`banc_commun.concatener`). Les fichiers sont les mêmes pour tous les encodeurs."""
    if "+" not in encodeur:
        f, X = _lire(projet, encodeur, sortie)
    else:
        f, X = _bout_a_bout([_lire(projet, e, sortie) for e in encodeur.split("+")])
    attendus = set(fichiers(projet, sortie).index)
    if set(f["recording_id"]) != attendus:
        raise ValueError(f"{projet}, {encodeur} : les fichiers ne sont pas ceux de la table")
    # repli des folds internes de banc_commun.groupes_internes, quand un seul point a des positifs
    return f.assign(jour=f["recording_id"]).reset_index(drop=True), X


# --- Apprentissage plafonné -----------------------------------------------------------------------


def _hasard(textes: pd.Series) -> np.ndarray:
    """Ordre au hasard, mais toujours le même : empreinte du nom, sans dépendre d'une version de
    bibliothèque ni de l'ordre des lignes."""
    uniques, code = np.unique(textes.astype(str).to_numpy(dtype=str), return_inverse=True)
    h = [int.from_bytes(hashlib.blake2b(f"{SEED}|{t}".encode(), digest_size=7).digest(), "big")
         for t in uniques]  # fmt: skip
    return np.array(h, dtype=np.int64)[code]


def plafonner(f: pd.DataFrame, train: np.ndarray, plafond: int | None = PLAFOND) -> np.ndarray:
    """Au plus `plafond` fenêtres par jeu et par classe, parmi les lignes `train` de `f`.

    Une fenêtre de chaque fichier d'abord, en passant d'un point à l'autre, puis une deuxième de
    chaque fichier, etc. : ni un jeu, ni un point, ni un long fichier ne domine. Tirage fixe, sans
    regarder les embeddings : toutes les têtes apprennent sur les mêmes fenêtres, et les encodeurs
    sur les mêmes fichiers tant qu'un fichier suffit à une fenêtre."""
    if plafond is None or not len(train):
        return np.sort(train)
    t = f.iloc[train][["jeu", "y", "point", "recording_id"]].copy()
    t["ligne"] = train
    t["h_fenetre"] = _hasard(f["recording_id"].iloc[train] + f["offset_s"].iloc[train].astype(str))
    t["h_fichier"], t["h_point"] = _hasard(t["recording_id"]), _hasard(t["point"])
    t["rang_fenetre"] = t.groupby("recording_id")["h_fenetre"].rank(method="first")
    t["rang_fichier"] = t.groupby(["jeu", "y", "point"])["h_fichier"].rank(method="dense")
    t = t.sort_values(["jeu", "y", "rang_fenetre", "rang_fichier", "h_point", "ligne"])
    return np.sort(t.groupby(["jeu", "y"]).head(plafond)["ligne"].to_numpy())


# --- Plans de validation --------------------------------------------------------------------------


def sources_notees(e: pd.DataFrame) -> list[str]:
    return sorted(set(e.loc[e["note"], "source"]))


def tours(
    f: pd.DataFrame, e: pd.DataFrame, plan: str, paires: pd.DataFrame | None = None,
    plafond: int | None = PLAFOND,
) -> dict[str, tuple[np.ndarray, np.ndarray]]:  # fmt: skip
    """{nom du tour : (fenêtres apprises, fenêtres notées)}, indices dans `f`.

    - jeu : une source (publication) écartée à la fois, ses jeux notés ;
    - point : cinq paquets de points d'écoute, les mêmes pour tous les encodeurs ;
    - imbrique : deux sources écartées à la fois, notées toutes deux (pour juger le choix) ;
      aucun tour sous trois sources notées.
    Seuls les jeux à deux classes sont notés ; les autres ne servent qu'à apprendre. Un fichier
    voisin (`paires`) d'un fichier noté sort de l'apprentissage."""
    src, rec = f["source"].to_numpy(), f["recording_id"]
    note = rec.map(e["note"]).to_numpy(dtype=bool)
    notees = sources_notees(e)
    bruts: dict[str, tuple[np.ndarray, np.ndarray]] = {}
    if plan == "jeu":
        for s in notees:
            bruts[f"ecarte={s}"] = src != s, (src == s) & note
    elif plan == "imbrique":
        for i, a in enumerate(notees if len(notees) >= 3 else []):
            for b in notees[i + 1 :]:
                dehors = np.isin(src, (a, b))
                bruts[f"ecarte={a},{b}"] = ~dehors, dehors & note
    elif plan == "point":
        from kit.evaluation.evaluate import fold_assignment

        # signature : positifs de chaque jeu répartis entre les paquets, pas seulement le total
        signature = np.where(e["y"] == 1, 1 + pd.factorize(e["jeu"], sort=True)[0], 0)
        paquets = fold_assignment(e["point"].to_numpy(), signature, 5, SEED)
        k = f["point"].map(paquets).to_numpy()
        for i in sorted(set(k.tolist())):
            bruts[f"paquet={i}"] = k != i, (k == i) & note
    else:
        raise ValueError(f"plan inconnu : {plan!r} ({', '.join(PLANS)})")
    out = {}
    for nom, (appris, notes) in bruts.items():
        if not notes.any():
            continue
        if paires is not None and len(paires):
            juges = set(rec[notes])
            proches = set(paires.loc[paires["a"].isin(juges), "b"])
            proches |= set(paires.loc[paires["b"].isin(juges), "a"])
            appris = appris & ~rec.isin(proches).to_numpy()
        out[nom] = plafonner(f, np.flatnonzero(appris), plafond), np.flatnonzero(notes)
    return out


@lru_cache(maxsize=4)
def configuration(projet: str) -> dict:
    """Réglages du projet, ceux que lisent les têtes ; aucune base ouverte."""
    from kit.core.config import load_config
    from kit.heads.regularization import configure

    cfg = load_config(detecteur=projet)
    configure(cfg)
    return cfg


def console_utf8() -> None:
    """La console de Windows n'écrit pas « ≥ » : sans cela, un calcul fini meurt à l'affichage."""
    for flux in (sys.stdout, sys.stderr):
        if hasattr(flux, "reconfigure"):
            flux.reconfigure(encoding="utf-8", errors="replace")
