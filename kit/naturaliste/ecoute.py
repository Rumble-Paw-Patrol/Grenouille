"""L'écoute : quels passages proposer, le son à jouer, les réponses à ranger.

**Files** (`file`). « confirmer » : ce que le modèle signale et que personne n'a écouté, puis ce qui
touche une écoute déjà faite, puis les « Pas sûr » dits une seule fois ; à défaut, ceux dits deux
fois ou plus, puis les mieux notés. « mieux » : les mieux notés de ce qu'il ne signale pas. Un
par jour et par point d'abord, sinon les dix premiers sont souvent la même averse. « douteux » : les
« Pas sûr » seuls, rejoués tels quels. « aider » : les plus proches du seuil. « hasard » : un tirage
parmi ce que le modèle écarte, rangé sur le disque par `kit.evaluation.elusion` et repris là où on
l'a laissé (`tirer`, `bilan`). « parcourir » : un tirage simple, quand aucun modèle n'est passé,
après les longs enregistrements déjà commencés : seul un enregistrement fini sert d'absence.
« confirmes » : les passages déjà entendus, à réécouter ; on n'y répond pas.
Aucune file ne contient un enregistrement réservé à l'évaluation, ni un écarté par le contrôle des
sons.

**Réponses** (`repondre`, `corriger`). Une réponse nourrira le prochain modèle, donc elle ne dit que
ce que la personne a dit :
- « Entendu » : la cible sur le moment indiqué ; le reste de ce qui a été joué est incertain ;
- « Rien » : tout ce qui a été joué est sans la cible ;
- « Pas sûr » : tout ce qui a été joué est douteux.
À plusieurs cibles, chacune garde sa réponse : l'extrait n'est « cherché » (`conditions.targets`)
que pour celles où l'on n'a rien entendu, et les autres y ont leurs intervalles (`_lignes`).
Rien n'est effacé : une correction s'ajoute, à la même étendue, et l'emporte par sa date.
"""

from __future__ import annotations

import contextlib
import io
import json
import math
import sqlite3
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from itertools import islice
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from kit.naturaliste import donnees, preferences, textes
from kit.naturaliste.donnees import Vue
from kit.naturaliste.erreurs import ErreurClaire
from kit.naturaliste.fichiers import ecrire_json, lire_json
from kit.naturaliste.projet import Cible, Projet, lire_garde

OBJECTIFS = ("confirmer", "mieux", "aider", "hasard", "parcourir", "confirmes", "douteux")
REPONSES = ("entendu", "rien", "pas_sur")
PASSAGE_S = 10.0  # joué autour du passage noté, en écoute rapide
ENTIER_S = 20.0  # un enregistrement aussi court se joue en entier : « Rien » y est une absence
LIMITE_S = 300.0  # un enregistrement plus long se joue par tranches
TAILLE = 20
EFFECTIFS = (30, 60, 150)  # choix de « Vérifier au hasard »
# `source` d'un extrait, lue par l'entraînement et par l'estimation de prévalence : jamais
# « random » ni « audit », qui voudraient dire « tiré au hasard sur tout le projet ».
SOURCES = {
    "confirmer": "positive_mining", "mieux": "positive_mining", "aider": "active",
    "hasard": "plan", "parcourir": "plan", "douteux": "active", "libre": "active",
}  # fmt: skip
COLONNES = [
    "id", "point", "debut_local", "duree_s", "debut_s", "fin_s", "propose_debut_s",
    "propose_fin_s", "note", "objectif", "fichier", "pas_sur", "signale",
]  # fmt: skip
SIGNALE = "signale"  # dans la raison d'un extrait : le modèle y signalait la cible qui suit
PERSONNE = "ecoute.json"
AIGU_HZ = 15_000.0  # au-dessus, l'oreille n'entend plus : le son se joue ralenti
RALENTI = 10
LARGEUR, HAUTEUR = 1600, 256  # image du spectrogramme, en pixels


# --- Ce qui a déjà été écouté ---------------------------------------------------------------------


def _extraits(projet: Projet, cible: str) -> dict[str, list[tuple[float, float]]]:
    """Par enregistrement, les morceaux déjà écoutés en y cherchant `cible`."""
    from kit.inputs.dataset import load_spans

    with projet.lire() as con:
        if con is None:
            return {}
        extraits = donnees.cherches(*load_spans(con), cible)
    sortie: dict[str, list[tuple[float, float]]] = {}
    for rid, a, b in extraits[["recording_id", "start_s", "end_s"]].itertuples(index=False):
        sortie.setdefault(rid, []).append((float(a), float(b)))
    return sortie


# --- Files ----------------------------------------------------------------------------------------


def etendue(debut_s: float, fin_s: float, duree_s: float | None) -> tuple[float, float]:
    """Ce qu'on joue autour d'un passage : `PASSAGE_S`, ou le passage s'il est plus long, sans
    sortir de l'enregistrement ; tout l'enregistrement s'il est court (`ENTIER_S`)."""
    if duree_s and duree_s <= ENTIER_S:
        return 0.0, round(duree_s, 2)
    longueur = max(PASSAGE_S, fin_s - debut_s)
    fin = duree_s if duree_s and math.isfinite(duree_s) else math.inf
    a = max(0.0, (debut_s + fin_s) / 2 - longueur / 2)
    b = min(fin, a + longueur)
    return round(max(0.0, b - longueur), 2), round(b, 2)


def entier(projet: Projet, debut_s: float, fin_s: float, duree_s: float) -> tuple[float, float]:
    """L'enregistrement entier ; trop long, la tranche de cinq minutes qui contient le passage."""
    from kit.annotation.workbench import listened_extent, max_extract_s

    limite = min(max_extract_s(projet.cfg) or LIMITE_S, LIMITE_S)
    return listened_extent("active", debut_s, fin_s - debut_s, duree_s, limite)


def _choisissables(vue: Vue, point: str | None) -> pd.DataFrame:
    """Enregistrements proposables : ni réservé, ni écarté, ni garde fermée."""
    rec = vue.enregistrements if point is None else vue.du_point(point)
    if vue.garde.scores_masques:
        return rec.iloc[:0]
    return rec[~rec["ecarte"] & ~rec["reserve"] & ~rec["id"].isin(vue.garde.reserves)]


def file(vue: Vue, objectif: str, point: str | None = None, n: int = TAILLE) -> pd.DataFrame:
    """Les `n` passages à écouter (`COLONNES`), dans l'ordre. `note` ne se montre qu'après la
    réponse ; `pas_sur` : combien de fois ce passage a déjà reçu « Pas sûr ». « hasard » rend ce qui
    reste du tirage en cours, vide s'il n'y en a pas."""
    from kit.inputs.dataset import heard_recordings

    if objectif not in OBJECTIFS:
        raise ValueError(f"objectif inconnu : {objectif!r}")
    if objectif == "confirmes":
        return _confirmes(vue, point, n)
    if objectif == "hasard":
        tirage = tirage_en_cours(vue, point)
        return _entiers(vue, tirage.a_ecouter if tirage else [], objectif)
    if objectif == "parcourir":
        rec = donnees.relire_ecoutes(vue, _choisissables(vue, point))
        ecoutes = _extraits(vue.projet, vue.cible)
        rec = rec[~rec["ecoute_entiere"]].sample(frac=1, random_state=0)
        # Les longs déjà commencés, puis les jamais écoutés, puis ceux dont il reste un morceau.
        entames = (rec["id"].isin(ecoutes) | (rec["ecoute"] != "")).astype(float)
        entames.update(_commences(rec, ecoutes) - 1)
        rec = rec.loc[entames.sort_values(kind="stable").index]
        trouves: list[pd.DataFrame] = []
        for i in range(0, len(rec), n):  # par lots : un grand projet n'est pas décrit en entier
            if sum(map(len, trouves)) >= n:
                break
            trouves.append(_a_finir(_entiers(vue, rec["id"].iloc[i : i + n], objectif), ecoutes))
        trouves = [t for t in trouves if len(t)]
        if not trouves:
            return pd.DataFrame(columns=COLONNES)
        return pd.concat(trouves, ignore_index=True).head(n)
    # Relu en base, comme plus haut : une présence confirmée pendant une analyse ne revient pas.
    with vue.projet.lire() as con:
        entendus = set() if con is None else heard_recordings(con, vue.cible)
    rec = _choisissables(vue, point)
    rec = rec[~rec["id"].isin(entendus)]
    doutes = _doutes(vue, rec, objectif)
    if objectif == "douteux":
        return pd.DataFrame(doutes[:n], columns=COLONNES)
    seuil = None if vue.modele is None else vue.modele.seuil
    if vue.modele is None or objectif in ("aider", "mieux") and seuil is None:
        return pd.DataFrame(doutes[:n] if objectif == "confirmer" else [], columns=COLONNES)
    reste = _restants(vue, rec)
    if objectif == "mieux":
        reste = reste[(reste["score_max"] < seuil) & ~reste["id"].isin([d["id"] for d in doutes])]
    if objectif == "aider":
        lots = [reste[~reste["touche"]]]
    elif seuil is None or objectif == "mieux":
        lots = [reste]
    else:
        signale = reste["score_max"] >= seuil
        rejoue = reste["id"].isin([d["id"] for d in doutes])
        lots = [reste[signale & ~reste["touche"]], reste[signale & reste["touche"] & ~rejoue]]
    ordre = [r for lot in lots for r in islice(_ordonner(vue, lot, objectif, point), n)]
    lignes = [_ligne(vue, r, objectif) for r in ordre[:n]]
    if objectif == "confirmer":
        lignes += [d for d in doutes if d["pas_sur"] < 2]  # deux fois : on a dit ce qu'on savait
        if not (lignes := lignes or doutes):  # rien de signalé, rien d'incertain
            mieux = islice(_ordonner(vue, reste, objectif, point), n)
            lignes = [_ligne(vue, r, objectif) for r in mieux]
    return pd.DataFrame(lignes[:n], columns=COLONNES)


def suite(vue: Vue, point: str | None = None) -> str | None:
    """L'objectif d'une nouvelle série, après une série de « confirmer » : « confirmer » s'il reste
    à écouter de ce que le modèle signale ; « douteux », des « Pas sûr » dits une seule fois ;
    « mieux », rien que des passages qu'il ne signale pas ; None : plus rien."""
    reste = file(vue, "confirmer", point, 1)
    if reste.empty:
        return None
    fois, note = reste["pas_sur"].iloc[0], reste["note"].iloc[0]
    if fois == 1:
        return "douteux"
    if not fois and not note < 5:  # vide : ce modèle classe sans rien signaler
        return "confirmer"
    return "mieux" if len(file(vue, "mieux", point, 1)) else None


def _restants(vue: Vue, rec: pd.DataFrame) -> pd.DataFrame:
    """Les enregistrements qu'un modèle a notés et dont il reste un passage à écouter. `score_max`
    devient celui de ce passage : sinon un enregistrement déjà écouté là où il est le mieux noté
    resterait en tête de file. `touche` : le passage recouvre en partie une écoute."""
    rec = rec[rec["analyse"].fillna(False).astype(bool) & rec["score_max"].notna()]
    rec = rec[~rec["ecoute_entiere"]].assign(debut_s=np.nan, fin_s=np.nan, touche=False)
    ecoutes = _extraits(vue.projet, vue.cible)
    perdus = []
    for i, r in rec[rec["id"].isin(ecoutes)].iterrows():
        siens = ecoutes[r["id"]]
        # La dernière fenêtre peut dépasser le fichier : l'avoir écouté jusqu'au bout suffit.
        larges = [(a, math.inf if b >= r["duree_s"] - 0.05 else b) for a, b in siens]
        t = donnees.passages(vue.projet, vue.modele, r["id"], 1, sauf=larges)
        if t.empty:
            perdus.append(i)
            continue
        a, b, score = (float(t[c].iloc[0]) for c in ("debut_s", "fin_s", "score"))
        rec.loc[i, ["debut_s", "fin_s", "score_max"]] = a, b, score
        rec.loc[i, "touche"] = any(x < b - 0.05 and a + 0.05 < y for x, y in siens)
    return rec.drop(index=perdus)


def _doutes(vue: Vue, rec: pd.DataFrame, objectif: str) -> list[dict[str, Any]]:
    """Les écoutes restées « Pas sûr », à la même étendue : la nouvelle réponse les remplace. Celles
    qui ne l'ont été qu'une fois d'abord."""
    lignes, fois = [], {}
    with vue.projet.lire() as con:
        if con is not None:
            fois = {(r, a, b): n for r, a, b, n in con.execute(
                "SELECT recording_id, s.start_s, s.end_s, COUNT(DISTINCT span_id) FROM spans s "
                "JOIN intervals i USING (span_id) WHERE i.label = ? GROUP BY 1, 2, 3",
                (f"{vue.cible}_uncertain",))}  # fmt: skip
    for r in rec[rec["ecoute"] == "pas_sur"].itertuples(index=False):
        lignes += [
            {"id": r.id, "point": r.point, "debut_local": r.debut_local, "duree_s": r.duree_s,
             "debut_s": e.debut_s, "fin_s": e.fin_s, "propose_debut_s": None,
             "propose_fin_s": None, "note": r.note, "objectif": objectif,
             "fichier": textes.nom_de_fichier(r.chemin),
             "pas_sur": fois.get((r.id, e.debut_s, e.fin_s), 1),
             "signale": _signale(vue, r._asdict())}
            for e in reponses(vue.projet, r.id) if e.reponses.get(vue.cible) == "pas_sur"
        ]  # fmt: skip
    return sorted(lignes, key=lambda x: x["pas_sur"])


def _signale(vue: Vue, r: Any) -> str | None:
    """La cible de la vue si le modèle en service la signale dans cet enregistrement."""
    return vue.cible if str(r["statut"]) in ("positive", "suspect") else None


def incertaines(vue: Vue, point: str | None = None) -> bool:
    """Reste-t-il ici une écoute « Pas sûr » à reprendre ?"""
    return bool((_choisissables(vue, point)["ecoute"] == "pas_sur").any())


def _ordonner(vue: Vue, rec: pd.DataFrame, objectif: str, point: str | None) -> Iterable[Any]:
    """Les enregistrements dans l'ordre d'écoute, un tour après l'autre. Le tri et le quota sont
    ceux de `selection.build_queue`, qui mélange sa file : on la remet dans l'ordre."""
    from kit.annotation.selection import build_queue

    jour = rec["debut_local"].dt.strftime("%Y-%m-%d").fillna("sans date")
    groupe = rec["point"] if objectif == "aider" and point is None else rec["point"] + "|" + jour
    le_mieux = objectif in ("confirmer", "mieux")
    seuil = 0.0 if le_mieux else float(vue.modele.seuil)
    reste = rec.assign(
        recording_id=rec["id"], score=rec["score_max"], lieu=rec["point"], point=groupe,
        mic_id=rec["enregistreur"], hour=0,
    )  # fmt: skip
    melange = (0.0, 1.0, 0.0) if le_mieux else (1.0, 0.0, 0.0)
    quota = 1 if le_mieux else 2
    vu = pd.DataFrame({"recording_id": pd.Series(dtype=str)})
    while len(reste):
        tour = build_queue(reste, vu, len(reste), melange, seuil, quota_point=quota)
        if le_mieux:
            tour = tour.sort_values("score", ascending=False, kind="stable")
        else:
            tour = tour.iloc[(tour["score"] - seuil).abs().argsort(kind="stable")]
        yield from tour.itertuples(index=False)
        reste = reste[~reste["id"].isin(tour["id"])]


def _ligne(vue: Vue, r: Any, objectif: str) -> dict[str, Any]:
    """Le passage à écouter d'un enregistrement de `_restants` : le mieux noté de ceux qui
    restent."""
    a, fin = float(r.debut_s), float(r.fin_s)
    if a != a:  # jamais écouté : son meilleur passage n'a pas encore été lu
        t = donnees.passages(vue.projet, vue.modele, r.id, 1)
        a, fin = float(t["debut_s"].iloc[0]), float(t["fin_s"].iloc[0])
    if r.duree_s and r.duree_s == r.duree_s and r.duree_s > a:
        fin = min(fin, float(r.duree_s))  # la dernière fenêtre peut dépasser le fichier
    debut_s, fin_s = etendue(a, fin, r.duree_s)
    signale = vue.modele.seuil is not None and r.score_max >= vue.modele.seuil
    return {
        "id": r.id, "point": r.lieu, "debut_local": r.debut_local, "duree_s": r.duree_s,
        "debut_s": debut_s, "fin_s": fin_s, "propose_debut_s": a, "propose_fin_s": fin,
        "note": donnees.note(r.score_max, vue.modele), "objectif": objectif,
        "fichier": textes.nom_de_fichier(r.chemin), "pas_sur": 0,
        "signale": _signale(vue, r._asdict()) if signale else None,
    }  # fmt: skip


def _entiers(vue: Vue, ids: Iterable[str], objectif: str) -> pd.DataFrame:
    """Des enregistrements à écouter en entier, dans l'ordre donné, sans rien proposer."""
    ids = list(ids)
    rec = vue.enregistrements[vue.enregistrements["id"].isin(ids)].set_index("id")
    lignes = []
    for rid in ids:
        if rid not in rec.index or not donnees.ecoutable(vue, rid):
            continue
        r = rec.loc[rid]
        duree = float(r["duree_s"])
        if not duree > 0:  # durée inconnue : on ne saurait dire « en entier »
            continue
        a, b = entier(vue.projet, 0.0, min(duree, LIMITE_S), duree)
        lignes.append({
            "id": rid, "point": r["point"], "debut_local": r["debut_local"], "duree_s": duree,
            "debut_s": a, "fin_s": b, "propose_debut_s": None, "propose_fin_s": None,
            "note": r["note"], "objectif": objectif,
            "fichier": textes.nom_de_fichier(r["chemin"]), "pas_sur": 0,
            "signale": _signale(vue, r),
        })  # fmt: skip
    return pd.DataFrame(lignes, columns=COLONNES)


def _commences(rec: pd.DataFrame, ecoutes: dict[str, list[tuple[float, float]]]) -> pd.Series:
    """Les enregistrements de plus de cinq minutes dont la première tranche a été écoutée sans y
    entendre la cible, et pas la suite : par ligne de `rec`, la part écoutée, en négatif (le plus
    près de la fin d'abord)."""
    rec = rec[(rec["ecoute"] == "partiel") & (rec["duree_s"] > LIMITE_S)]
    parts = {}
    for i, rid, duree in zip(rec.index, rec["id"], rec["duree_s"], strict=True):
        morceaux = donnees.reunir(ecoutes.get(rid, []))
        if donnees.dans(morceaux, 0.0, LIMITE_S):
            parts[i] = -sum(b - a for a, b in morceaux) / duree
    return pd.Series(parts, dtype=float)


def commences(vue: Vue) -> int:
    """Combien de longs enregistrements sont commencés, sans la cible jusqu'ici, et à finir."""
    rec = _choisissables(vue, None)
    rec = rec[rec["duree_s"] > LIMITE_S]
    if rec.empty:
        return 0
    return len(_commences(donnees.relire_ecoutes(vue, rec), _extraits(vue.projet, vue.cible)))


def a_poursuivre(projet: Projet, passage: Mapping[str, Any]) -> tuple[float, float] | None:
    """La tranche à écouter ensuite dans le même enregistrement, après une réponse : la première
    jamais écoutée, tant qu'il y a une cible pour laquelle on n'a répondu que « Rien ». Une fois
    entendue ou douteuse partout, la suite n'apprendrait rien de plus. None aussi à la fin, ou à
    moins de `PASSAGE_S` d'elle : l'enregistrement compte déjà comme écouté en entier (95 %)."""
    dites = reponses(projet, passage["id"])
    for code in {c for r in dites for c in r.reponses}:
        siennes = [r for r in dites if code in r.reponses]
        if any(r.reponses[code] != "rien" for r in siennes):
            continue
        morceaux = donnees.reunir((r.debut_s, r.fin_s) for r in siennes)
        duree = passage["duree_s"]
        tranche = entier(projet, 0.0, min(duree, LIMITE_S), duree)
        while tranche is not None and donnees.dans(morceaux, *tranche):
            tranche = tranche_suivante(tranche[1], duree)
        if tranche is not None and duree - tranche[0] >= PASSAGE_S:
            return tranche
    return None


def _a_finir(file: pd.DataFrame, ecoutes: dict[str, list[tuple[float, float]]]) -> pd.DataFrame:
    """La file, chacun à sa première tranche jamais écoutée ; sans ceux qui n'en ont plus."""
    garde = []
    for i, x in file.iterrows():
        a, b = x["debut_s"], x["fin_s"]
        morceaux = donnees.reunir(ecoutes.get(x["id"], []))
        while donnees.dans(morceaux, a, b):
            if (suite := tranche_suivante(b, x["duree_s"])) is None:
                break
            a, b = suite
        else:
            garde.append(i)
            file.loc[i, ["debut_s", "fin_s"]] = a, b
    return file.loc[garde].reset_index(drop=True)


def a_confirmes(vue: Vue, point: str) -> bool:
    """Ce point a-t-il un passage confirmé qu'on ait le droit d'écouter ?"""
    return bool((_choisissables(vue, point)["ecoute"] == "entendu").any())


def _confirmes(vue: Vue, point: str | None, n: int) -> pd.DataFrame:
    """Les passages où la cible a été entendue, le mieux noté d'abord, un par enregistrement.
    `propose_debut_s` et `propose_fin_s` : le moment entendu ; vides pour une écoute ancienne qui
    ne dit pas quand, jouée en entier."""
    rec = _choisissables(vue, point)
    rec = rec[rec["ecoute"] == "entendu"]
    rec = rec.sort_values(["note", "debut_local"], ascending=[False, True], na_position="last")
    rec = rec.head(n)
    t = donnees.moments_entendus(vue.projet, vue.cible, rec["id"])
    moments = t.drop_duplicates("recording_id").set_index("recording_id")
    sortie = _entiers(vue, rec["id"], "confirmes")
    for i, ligne in sortie.iterrows():
        if ligne["id"] not in moments.index:
            continue
        a, b = (float(moments.at[ligne["id"], c]) for c in ("start_s", "end_s"))
        debut_s, fin_s = etendue(a, b, ligne["duree_s"])
        sortie.loc[i, ["debut_s", "fin_s", "propose_debut_s", "propose_fin_s"]] = (
            debut_s, min(fin_s, debut_s + LIMITE_S), a, b
        )  # fmt: skip
    return sortie


@dataclass(frozen=True)
class Exemple:
    enregistrement: str
    debut_s: float
    fin_s: float
    moment: tuple[float, float]  # là où la cible a été entendue
    personne: str


def exemple(vue: Vue, cible: str, sauf: Iterable[str] = (), personne: str = "") -> Exemple | None:
    """Un passage du projet où une oreille a entendu `cible`, pour se souvenir du son qu'on
    cherche ; None s'il n'y en a pas. Celui d'une autre oreille que `personne` d'abord : la sienne
    ne lui apprend rien si elle s'est trompée. Puis le mieux noté si `cible` est celle de la vue,
    puis le plus ancien. `sauf` : ce qu'on écoute et ce qu'on vient d'y répondre. Jamais un
    réservé."""
    rec = _choisissables(vue, None)
    rec = rec[~rec["id"].isin(set(sauf))].set_index("id")
    t = donnees.moments_entendus(vue.projet, cible, rec.index)
    if t.empty:
        return None
    t = t.assign(
        soi=t["annotator"].fillna("").str.casefold() == personne.casefold(),
        note=-t["recording_id"].map(rec["note"]) if cible == vue.cible else 0.0,
    ).sort_values(["soi", "note", "created_at"], na_position="last", kind="stable")  # fmt: skip
    x = t.iloc[0]
    a, b = etendue(x["start_s"], x["end_s"], float(rec.at[x["recording_id"], "duree_s"]))
    return Exemple(str(x["recording_id"]), a, min(b, a + LIMITE_S),
                   (float(x["start_s"]), float(x["end_s"])), x["annotator"] or "")  # fmt: skip


def tranche_suivante(fin_s: float, duree_s: float) -> tuple[float, float] | None:
    """La suite d'un enregistrement trop long pour être joué d'un coup ; None s'il est fini."""
    if not duree_s or fin_s >= duree_s - 0.05:
        return None
    return fin_s, min(duree_s, fin_s + LIMITE_S)


def un_enregistrement(vue: Vue, identifiant: str) -> dict[str, Any] | None:
    """Un enregistrement choisi dans une liste, joué en entier ; None s'il n'est plus là. Lève
    `EnregistrementReserve` pour un réservé, `ErreurClaire` pour un fichier de durée nulle."""
    vue.garde.verifier(identifiant)
    lignes = _entiers(vue, [identifiant], "libre")
    connu = vue.enregistrements["id"] == identifiant
    if lignes.empty and (connu & ~(vue.enregistrements["duree_s"] > 0)).any():
        raise ErreurClaire("Ce fichier ne contient aucun son", "Il n'y a rien à y écouter.")
    return None if lignes.empty else lignes.iloc[0].to_dict()


def points_suivants(
    vue: Vue, sauf: Iterable[str] = (), points: pd.DataFrame | None = None
) -> list[str]:
    """Ceux de ces points (tous par défaut) où une écoute peut confirmer une présence, le plus
    prometteur d'abord. Un point où le modèle ne signale rien, mais où une écoute laisse un doute,
    passe après les détections."""
    p = vue.points if points is None else points
    p = p[p["etat"].isin(["probable", "a_verifier"])]
    signale = (p["n_detections"] + p["n_isoles"]) > 0
    p = p.loc[(~signale).sort_values(kind="stable").index]
    return [i for i in p["id"] if i not in set(sauf)]


# --- Vérifier au hasard ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Tirage:
    dossier: Path
    date: str  # AAAA-MM-JJ
    total: int  # enregistrements tirés, à écouter jusqu'au bout
    a_ecouter: list[str]  # ce qui reste, dans l'ordre du tirage
    sans_son: int = 0  # écartés par le modèle, mais au son inaccessible ce jour-là : hors tirage

    @property
    def fini(self) -> bool:
        return not self.a_ecouter


@dataclass(frozen=True)
class Bilan:
    """Ce qu'un tirage écouté jusqu'au bout permet de dire de ce que le modèle écarte."""

    ecartes: int
    deja: int  # dont déjà écoutés avant le tirage, hors du hasard
    deja_entendus: int
    ecoutes: int  # tirés parmi les autres, et écoutés
    entendus: int
    douteux: int
    illisibles: int  # tirés, puis laissés de côté : leur son ne se lit pas
    au_plus: int  # enregistrements écartés qui peuvent encore contenir la cible (borne à 95 %)
    au_plus_doutes: int  # la même borne, si chaque « Pas sûr » était une présence


PREFIXE, ABANDON = "hasard", "abandon.json"


def _portee(point: str | None) -> str:
    return "projet" if point is None else "point"


def _tirages(vue: Vue, point: str | None) -> list[Path]:
    """Les tirages de ce modèle pour ce point (ou tout le projet), le plus récent d'abord. Un point
    se reconnaît à ses enregistrements : son identifiant change quand on lui en ajoute."""
    from kit.annotation.selection import queue_dir

    if vue.modele is None:
        return []
    sortie = []
    dossier = queue_dir(vue.projet.cfg)
    for regle in sorted(dossier.glob(f"{PREFIXE}_*/regle.json"), reverse=True):
        if regle.with_name(ABANDON).is_file():
            continue
        r = lire_json(regle)
        memes = (r.get("threshold_id"), r.get("cible")) == (vue.modele.seuil_id, vue.cible)
        if not memes or r.get("portee") != _portee(point):
            continue
        if point is not None:
            premier = pd.read_csv(regle.with_name("cadre.csv"), dtype=str, nrows=1)
            siens = vue.du_point(point)["id"]
            if premier.empty or premier["recording_id"].iloc[0] not in set(siens):
                continue
        sortie.append(regle.parent)
    return sortie


def tirage_en_cours(vue: Vue, point: str | None = None) -> Tirage | None:
    """Le dernier tirage de ce modèle ici, fini ou non."""
    from kit.evaluation.elusion import FLAGGED, read_elusion

    dossiers = _tirages(vue, point)
    if not dossiers or vue.garde.scores_masques:
        return None
    with vue.projet.lire() as con:
        tire, _, reglages = read_elusion(con, dossiers[0])
    voulus = tire[tire["drawn"].astype(bool) & (tire["stratum"] != FLAGGED)]
    attendus = voulus["present"].isna() & ~voulus["unusable"].fillna(False).astype(bool)
    reste = set(voulus.loc[attendus, "unit"]) - vue.garde.reserves
    ordre = pd.read_csv(dossiers[0] / "candidats.csv", dtype={"recording_id": str})
    ordre = ordre["recording_id"].drop_duplicates()
    return Tirage(
        dossiers[0], str(reglages["tire_le"])[:10], len(voulus), [r for r in ordre if r in reste],
        int(reglages.get("sans_son") or 0),
    )  # fmt: skip


def abandonner(projet: Projet, tirage: Tirage) -> None:
    """Le tirage n'est plus proposé, pour pouvoir en faire un autre. Rien n'est effacé, et les
    réponses déjà données restent."""
    projet.interdire_ecriture()
    ecrire_json(tirage.dossier / ABANDON, {"le": f"{datetime.now():%Y-%m-%dT%H:%M:%S}"})


def laisser_de_cote(projet: Projet, enregistrement: str) -> None:
    """Le son ne se lit pas : l'enregistrement est écarté du projet, et le tirage au hasard qui
    l'attendait peut se finir (`elusion` le retire du tirage et le compte)."""
    from kit.inputs.qc import DISCARD_FLAG, merge_audio_flags

    lire_garde(projet).verifier(enregistrement)
    with projet.ecrire() as con, con:
        merge_audio_flags(con, enregistrement, {DISCARD_FLAG: True})


def _cadre(con: sqlite3.Connection, vue: Vue, point: str | None) -> tuple[pd.DataFrame, dict]:
    """Les enregistrements que le modèle a jugés et qu'on a le droit d'écouter, avec les réglages
    du tirage. La garde vient de la vue : celle du kit s'ouvre si le projet l'a levée."""
    from kit.evaluation.elusion import campaign_recordings

    m = vue.modele
    rec, reglages, _ = campaign_recordings(
        con, vue.projet.cfg, m.encodeur, m.version, target=vue.cible, method=m.methode
    )
    rec = rec[rec["recording_id"].isin(set(_choisissables(vue, point)["id"]))]
    joignables = _avec_son(con, vue, rec["recording_id"])
    garde = rec["recording_id"].isin(joignables)
    reglages["sans_son"] = int((~garde & ~rec["flagged"].astype(bool)).sum())
    return rec[garde].reset_index(drop=True), reglages


def _avec_son(
    con: sqlite3.Connection, vue: Vue, ids: Iterable[str], assez: int | None = None
) -> set[str]:
    """Ceux de ces enregistrements dont le fichier est là. Un tirage qui en attendrait un autre ne
    se finirait jamais."""
    from kit.naturaliste.dossiers import accessibles

    voulus = set(ids)
    lignes = con.execute("SELECT recording_id, path FROM recordings")
    chemins = {c: r for r, c in lignes if r in voulus}
    return {chemins[c] for c in accessibles(vue.projet, chemins, assez)}


def tirables(vue: Vue, point: str | None = None) -> int:
    """Combien d'enregistrements un tirage peut proposer ici ; compté jusqu'au plus grand choix."""
    with vue.projet.lire() as con:
        return len(_avec_son(con, vue, _a_tirer(vue, point)["id"], EFFECTIFS[-1]))


def _a_tirer(vue: Vue, point: str | None) -> pd.DataFrame:
    rec = _choisissables(vue, point)
    rec = rec[rec["analyse"].fillna(False).astype(bool) & (rec["statut"] == "negative")]
    return rec[~rec["ecoute_entiere"]]


def hasard_possible(vue: Vue, point: str | None = None, sons: bool = True) -> str | None:
    """None si l'on peut tirer au hasard ici, sinon pourquoi pas. `sons` faux : sans aller voir sur
    le disque si les sons y sont."""
    if vue.modele is None or vue.modele.seuil is None:
        return "Il faut un modèle qui permette de conclure."
    rec = _a_tirer(vue, point)
    if rec["duree_s"].max() > LIMITE_S:
        return "Les enregistrements dépassent cinq minutes : trop longs à écouter en entier."
    if (n := len(rec)) < EFFECTIFS[0]:
        if not n:
            return ("Il ne reste aucun enregistrement écarté par le modèle et pas encore écouté ; "
                    f"il en faut {EFFECTIFS[0]}.")  # fmt: skip
        return (f"Il reste {textes.compte(n, 'enregistrement écarté', 'enregistrements écartés')} "
                f"par le modèle et pas encore {'écouté' if n < 2 else 'écoutés'} ; il en faut "
                f"{EFFECTIFS[0]}.")  # fmt: skip
    if sons and tirables(vue, point) < EFFECTIFS[0]:
        return "Les sons de ces enregistrements sont introuvables. Branchez leur disque."
    return None


def hasard_utile(vue: Vue, point: str | None = None) -> bool:
    """« Vérifier au hasard » mène-t-il ici à quelque chose : un tirage à faire, à reprendre ou à
    relire ?"""
    if hasard_possible(vue, point, sons=False) is None:
        return True
    return tirage_en_cours(vue, point) is not None


def tirer(vue: Vue, point: str | None, n: int, graine: int | None = None) -> Tirage:
    """Tire `n` enregistrements parmi ceux que le modèle écarte et range le tirage ; rend celui qui
    n'est pas fini, s'il y en a un (un double clic). La règle qu'il faut écrire avant d'écouter est
    « au plus un écarté sur dix cache la cible »."""
    from kit.annotation.selection import queue_dir
    from kit.evaluation.elusion import Rule, make_elusion

    projet = vue.projet
    projet.interdire_ecriture()
    ouvert = tirage_en_cours(vue, point)
    if ouvert is not None and not ouvert.fini:
        return ouvert
    if raison := hasard_possible(vue, point):
        raise ErreurClaire(raison)
    maintenant = datetime.now()
    nom = f"{PREFIXE}_{maintenant:%Y%m%d_%H%M%S}_{vue.cible}"
    graine = int(maintenant.timestamp()) % 2**31 if graine is None else graine
    dossier = queue_dir(projet.cfg) / nom
    try:
        with projet.ecrire() as con:
            rec, reglages = _cadre(con, vue, point)
            reglages["portee"] = _portee(point)
            make_elusion(con, projet.cfg, rec, reglages, Rule(max_missed=0.1), n,
                         seed=graine, name=nom)  # fmt: skip
    except (ValueError, OSError, sqlite3.Error) as e:
        raise ErreurClaire("Le tirage n'a pas pu se faire.", "Réessayez.", str(e)) from e
    tirage = tirage_en_cours(vue, point)
    if tirage is None or tirage.dossier != dossier:
        raise ErreurClaire("Le tirage n'a pas pu se relire.", "Réessayez.", str(dossier))
    return tirage


def bilan(projet: Projet, tirage: Tirage) -> Bilan:
    """À n'appeler que sur un tirage fini : avant, s'arrêter quand le chiffre plaît le
    fausserait (`elusion_report` le refuse aussi)."""
    from kit.evaluation.elusion import KNOWN, elusion_report, estimate_elusion, read_elusion

    with projet.lire() as con:
        resultat, _ = elusion_report(con, tirage.dossier)
        tire, _, _ = read_elusion(con, tirage.dossier)
    voulus = tire[tire["drawn"].astype(bool)]
    connus = tire[(tire["stratum"] == KNOWN) & ~tire["flagged"].astype(bool)]
    douteux = tire["drawn"].astype(bool) & tire["doubt"].fillna(False).astype(bool)
    au_pire = tire.assign(present=tire["present"].mask(douteux, 1.0))
    pire = estimate_elusion(au_pire, resultat.rule) if douteux.any() else resultat
    return Bilan(
        resultat.n_discarded, len(connus), int((connus["present"] == 1).sum()),
        resultat.n_heard, resultat.n_found, int(douteux.sum()),
        int((voulus["unusable"].fillna(False).astype(bool) & voulus["present"].isna()).sum()),
        *(math.floor(e.missed[2] + 1e-9) for e in (resultat, pire)),
    )  # fmt: skip


# --- Son ------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Son:
    wav: bytes
    image: bytes  # spectrogramme en PNG, sans axe
    f_e: int
    debut_s: float
    fin_s: float
    haut_hz: float  # haut de l'image
    bandes: tuple[tuple[str, float, float], ...]  # nom et hauteur de chaque cible cherchée ici
    ralenti: int  # 1, ou `RALENTI` pour des sons trop aigus pour l'oreille


INTROUVABLE = "Ce son est introuvable : le disque est peut-être débranché."


def chemin(projet: Projet, enregistrement: str) -> Path:
    """Le fichier de l'enregistrement : là où l'application le sait (`dossiers.fichier_son`), sinon
    sur les autres disques, comme le kit."""
    from kit.annotation.workbench import recording_audio
    from kit.core.config import config_path
    from kit.core.locate import locate
    from kit.naturaliste.dossiers import fichier_son, remplaces

    with projet.lire() as con:
        ligne = None if con is None else con.execute(
            "SELECT path FROM recordings WHERE recording_id = ?", (enregistrement,)
        ).fetchone()  # fmt: skip
        if ligne is None:
            raise ErreurClaire("Cet enregistrement n'est plus dans le projet.")
        audio = recording_audio(con, enregistrement)
    if (ici := fichier_son(projet, ligne[0])) is not None:
        return ici
    if ligne[0] in remplaces(projet):
        raise ErreurClaire(
            "Un autre son a pris la place de ce fichier sur le disque.", "Passez au suivant.",
            ligne[0],
        )  # fmt: skip
    renommes = projet.cfg["audio"].get("renamed")
    trouve = locate(ligne[0], config_path(projet.cfg, "raw"), renamed=renommes, audio=audio)
    if trouve is None:
        raise ErreurClaire(INTROUVABLE, "Branchez-le, puis réessayez.", ligne[0])
    return trouve


def _aigu(cible: Cible) -> bool:
    return cible.bande_hz[0] >= AIGU_HZ


def groupes(projet: Projet, sans: Iterable[str] = ()) -> list[tuple[str, ...]]:
    """Les cibles à chercher d'une même écoute : celles que l'oreille entend, puis celles qu'il faut
    ralentir. Une seule vitesse ne ferait pas entendre les deux. `sans` : celles que cet
    enregistrement ne peut pas contenir (`impossibles`)."""
    cibles = [c for c in projet.cibles if c.code not in sans]
    graves = tuple(c.code for c in cibles if not _aigu(c))
    aigues = tuple(c.code for c in cibles if _aigu(c))
    return [g for g in (graves, aigues) if g]


def impossibles(projet: Projet, enregistrement: str) -> tuple[str, ...]:
    """Les cibles trop aiguës pour cet enregistreur : « Rien » y serait faux, on ne les demande
    pas."""
    with projet.lire() as con:
        ligne = None if con is None else con.execute(
            "SELECT sample_rate FROM recordings WHERE recording_id = ?", (enregistrement,)
        ).fetchone()  # fmt: skip
    if ligne is None or not ligne[0]:
        return ()
    return tuple(c.code for c in projet.cibles if donnees.trop_aigu(c.bande_hz[0], ligne[0]))


def son(
    projet: Projet, enregistrement: str, debut_s: float, fin_s: float,
    cibles: Sequence[str] = (), encodeur: str | None = None,
) -> Son:  # fmt: skip
    """Le son et son image, faits pour y chercher `cibles` (toutes par défaut). `encodeur` : on joue
    alors la piste que le modèle a entendue. Le niveau est relevé, de 30 dB au plus, pour qu'un son
    faible s'entende."""
    from kit.annotation.workbench import read_clip, view_top_hz, wav_bytes
    from kit.embedding.channels import recording_tracks, track_value

    lire_garde(projet).verifier(enregistrement)
    fichier = chemin(projet, enregistrement)
    with projet.lire() as con:
        piste = track_value(
            recording_tracks(con, projet.cfg, [enregistrement], encodeur)[enregistrement]
        )
    try:
        onde, f_e, a = read_clip(
            fichier.parent, fichier.name, debut_s, fin_s - debut_s, 0.0, channel=piste
        )
    except Exception as e:  # noqa: BLE001  (abîmé, format inconnu, disque retiré)
        raise ErreurClaire("Ce son ne se lit pas.", "Passez au suivant.", str(e)) from e
    if len(onde) < 2:
        raise ErreurClaire("Ce son est vide.", "Passez au suivant.", str(fichier))
    cherchees = [c for c in projet.cibles if not cibles or c.code in cibles]
    bandes = [c.bande_hz for c in cherchees]
    haut = min(view_top_hz(bandes, floor=max(4000.0, 2 * max(b[1] for b in bandes))), f_e / 2)
    crete = float(np.quantile(np.abs(onde), 0.999))
    gain = min(30.0, max(0.0, 20 * math.log10(0.7 / crete))) if crete > 0 else 0.0
    ralenti = RALENTI if all(map(_aigu, cherchees)) else 1
    return Son(
        wav_bytes(onde, f_e // ralenti, gain), spectrogramme(onde, f_e, haut), f_e, float(a),
        float(a) + len(onde) / f_e, haut,
        tuple((textes.majuscule(c.nom), *map(float, c.bande_hz)) for c in cherchees), ralenti,
    )  # fmt: skip


def spectrogramme(onde: np.ndarray, f_e: int, haut_hz: float) -> bytes:
    """PNG en gris sur blanc. L'échelle est propre à chaque passage : du bruit de fond (blanc) au
    son le plus fort (noir), par des quantiles. Une image fait au plus `LARGEUR` colonnes ; au-delà
    on garde le plus fort de chaque groupe, pour qu'un son bref ne disparaisse pas."""
    from PIL import Image

    from kit.exploration.explore import spectrogram_db

    fenetre = 2 ** max(6, round(math.log2(f_e * 0.02)))  # environ 20 ms
    freqs, _, db = spectrogram_db(onde, f_e, fenetre)
    db = db[freqs <= haut_hz]
    if db.shape[1] > LARGEUR:
        bornes = np.linspace(0, db.shape[1], LARGEUR + 1).astype(int)[:-1]
        db = np.maximum.reduceat(db, bornes, axis=1)
    bas, haut = np.quantile(db, [0.5, 0.999])
    gris = np.clip((db - bas) / max(haut - bas, 12.0), 0, 1)  # 12 dB : du bruit seul reste pâle
    pixels = (255 - 225 * gris[::-1]).astype(np.uint8)
    image = Image.fromarray(pixels, "L").resize((LARGEUR, HAUTEUR), Image.Resampling.BILINEAR)
    tampon = io.BytesIO()
    image.save(tampon, "PNG", optimize=True)
    return tampon.getvalue()


# --- Réponses -------------------------------------------------------------------------------------

Moments = tuple[float, float] | Mapping[str, tuple[float, float]] | None


def _lignes(
    projet: Projet, reponses: Mapping[str, str], a: float, b: float, moment: Moments,
    sans: Iterable[str] = (),
) -> tuple[list[tuple], list[str], list[str]]:  # fmt: skip
    """(intervalles, classes, cibles cherchées) de l'extrait. Le silence sur une cible serait lu
    comme « Rien » : il faut une réponse pour chacune, sauf celles de `sans`, impossibles ici.

    Hors des intervalles, l'extrait est sans les cibles dites « Rien » et ne dit rien des autres :
    c'est ce que `conditions.targets` permet. Sans aucun « Rien », ce reste est incertain."""
    codes = [c.code for c in projet.cibles if c.code not in sans]
    if set(reponses) != set(codes) or not set(reponses.values()) <= set(REPONSES):
        raise ValueError(f"une réponse par cible attendue ({codes}) : {dict(reponses)}")
    moments = moment if isinstance(moment, Mapping) else dict.fromkeys(codes, moment)
    intervalles = []
    for code in codes:
        if reponses[code] == "pas_sur":
            intervalles.append((a, b, f"{code}_uncertain"))
        elif reponses[code] == "entendu":
            quand = moments.get(code)
            if quand is None:
                raise ValueError(f"« Entendu » sans dire à quel moment ({code})")
            debut, fin = max(a, min(quand)), min(b, max(quand))
            if fin - debut < 0.05:
                raise ValueError(f"moment vide ou hors du passage : {quand}")
            intervalles.append((debut, fin, code))
    rien = [c for c in codes if reponses[c] == "rien"]
    # Une cible impossible n'est pas cherchée : le dire, même quand aucune autre n'est « Rien ».
    return intervalles, [] if rien else ["uncertain"], rien or (codes if sans else [])


def _ranger(
    projet: Projet, enregistrement: str, a: float, b: float, reponses: Mapping[str, str],
    personne: str, moment: Moments, source: str, raison: str,
) -> int:  # fmt: skip
    from kit.annotation.workbench import save_span

    projet.interdire_ecriture()
    lire_garde(projet).verifier(enregistrement)
    personne = " ".join(personne.split())
    if not personne:
        raise ValueError("réponse sans le nom de la personne")
    sans = impossibles(projet, enregistrement)
    intervalles, classes, cherchees = _lignes(projet, reponses, a, b, moment, sans)
    candidat = {"recording_id": enregistrement, "source": source, "reason": raison}
    try:
        with projet.ecrire() as con:
            return save_span(
                con, candidat, a, b, intervalles, classes, personne, targets=cherchees or None
            )
    except sqlite3.Error as e:
        raise ErreurClaire(
            "Votre réponse n'a pas pu être enregistrée.",
            "Un calcul est peut-être en cours. Réessayez dans un instant.",
            str(e),
        ) from e


def repondre(
    projet: Projet, passage: Mapping[str, Any], reponses: Mapping[str, str], personne: str,
    moment: Moments = None,
) -> int:  # fmt: skip
    """Range la réponse à `passage` (une ligne de `file`, où `debut_s` et `fin_s` sont ce qui a été
    joué) et rend le numéro de l'extrait. `reponses` : `{code de cible: réponse}`, toutes les
    cibles. `moment` : `(début, fin)` dans l'enregistrement, ou un par cible entendue."""
    objectif, raison = passage["objectif"], f"application:{passage['objectif']}"
    # Un tirage au sort ne doit rien au modèle, même là où il signale quelque chose.
    if isinstance(cible := passage.get("signale"), str) and SOURCES[objectif] != "plan":
        raison += f":{SIGNALE}:{cible}"
    return _ranger(
        projet, passage["id"], float(passage["debut_s"]), float(passage["fin_s"]), reponses,
        personne, moment, SOURCES[objectif], raison,
    )  # fmt: skip


def trouve_par_un_modele(source: str | None, raison: str | None, cible: str) -> bool:
    """Cet extrait a-t-il été écouté là où un modèle signalait `cible` ? Les écoutes d'avant que
    l'application le note ne le disent que par leur `source`, qu'elles partagent avec « mieux »."""
    dits = (raison or "").split(":")
    if dits[0] == "application" and SIGNALE in dits:
        return dits[-1] == cible
    return source == SOURCES["confirmer"] and "mieux" not in dits


def corriger(
    projet: Projet, extrait: int, reponses: Mapping[str, str], personne: str,
    moment: Moments = None,
) -> int:  # fmt: skip
    """Remplace la réponse de `extrait` : un nouvel extrait de même étendue, car plus court il
    n'annulerait pas l'ancien. L'ancien reste en base."""
    projet.interdire_ecriture()
    with projet.lire() as con:
        ligne = None if con is None else con.execute(
            "SELECT recording_id, start_s, end_s, source, "
            "json_extract(conditions, '$.candidate_reason') FROM spans WHERE span_id = ?",
            (extrait,),
        ).fetchone()  # fmt: skip
    if ligne is None:
        raise ErreurClaire("Cette réponse n'existe plus.")
    # Pourquoi on l'avait écouté se garde : `trouve_par_un_modele` le relit.
    dits = [d for d in str(ligne[4] or "").split(":") if d not in ("", "application", "correction")]
    return _ranger(projet, ligne[0], ligne[1], ligne[2], reponses, personne, moment, ligne[3],
                   ":".join(["application", "correction", *dits]))  # fmt: skip


@dataclass(frozen=True)
class Reponse:
    """La dernière écoute d'un passage."""

    extrait: int
    debut_s: float
    fin_s: float
    reponses: dict[str, str]
    moments: dict[str, tuple[float, float]]
    personne: str
    quand: str  # AAAA-MM-JJ


def reponses(projet: Projet, enregistrement: str) -> list[Reponse]:
    """Les écoutes de cet enregistrement, la plus récente d'abord, sans celles qu'une plus récente
    couvre en entier."""
    lire_garde(projet).verifier(enregistrement)
    sortie: list[Reponse] = []
    with projet.lire() as con:
        if con is None:
            return []
        for ligne in con.execute(
            "SELECT span_id, start_s, end_s, annotator, created_at, "
            "json_extract(conditions, '$.targets'), other_label FROM spans "
            "WHERE recording_id = ? ORDER BY created_at DESC, span_id DESC",
            (enregistrement,),
        ).fetchall():
            if any(r.debut_s <= ligne[1] and r.fin_s >= ligne[2] for r in sortie):
                continue
            intervalles = con.execute(
                "SELECT start_s, end_s, label FROM intervals WHERE span_id = ? ORDER BY start_s",
                (ligne[0],),
            ).fetchall()
            r = _reponse(projet, ligne, intervalles)
            if r.reponses:  # l'écoute d'un autre son ne dit rien de ceux du projet
                sortie.append(r)
    return sortie


def derniere(projet: Projet, enregistrement: str, debut_s: float, fin_s: float) -> Reponse | None:
    """La dernière écoute qui couvre tout ce passage, avec ses intervalles ; None si aucune."""
    return next(
        (r for r in reponses(projet, enregistrement)
         if r.debut_s <= debut_s + 0.05 and r.fin_s >= fin_s - 0.05), None,
    )  # fmt: skip


def _reponse(projet: Projet, ligne: Any, intervalles: list[Any]) -> Reponse:
    from kit.inputs.labels import UNCERTAIN_LABELS, target_of

    cherchees = json.loads(ligne[5]) if ligne[5] else [c.code for c in projet.cibles]
    cherchees += [target_of(etiquette) for _, _, etiquette in intervalles]  # voir `_lignes`
    # « Pas sûr » dit de tout l'extrait, sans intervalle (poste d'annotation) : pas un « Rien ».
    dites = {
        c.code: "pas_sur" if not intervalles and donnees.sans_avis(ligne[6], c.code) else "rien"
        for c in projet.cibles if c.code in cherchees
    }  # fmt: skip
    moments: dict[str, tuple[float, float]] = {}
    for a, b, etiquette in intervalles:
        code = target_of(etiquette)
        if code not in dites:
            continue
        if etiquette in UNCERTAIN_LABELS:
            if dites[code] == "rien":
                dites[code] = "pas_sur"
        else:
            dites[code] = "entendu"
            moments.setdefault(code, (float(a), float(b)))
    return Reponse(int(ligne[0]), float(ligne[1]), float(ligne[2]), dites, moments,
                   ligne[3] or "", textes.date_locale(ligne[4]))  # fmt: skip


def reste_entendu(projet: Projet, enregistrement: str, cible: str) -> bool:
    """La cible compte-t-elle encore comme entendue dans cet enregistrement ? Après une correction
    vers « Rien », oui si une autre écoute, ou une annotation d'avant les intervalles, la dit."""
    from kit.inputs.dataset import heard_recordings

    with projet.lire() as con:
        return con is not None and enregistrement in heard_recordings(con, cible)


# --- La personne qui écoute -----------------------------------------------------------------------


def derniere_personne(projet: Projet) -> str:
    nom = lire_json(projet.donnees_app / PERSONNE).get("personne")
    return nom if isinstance(nom, str) else ""


def retenir_personne(projet: Projet, nom: str) -> None:
    projet.interdire_ecriture()
    preferences.retenir_personne(nom)
    with contextlib.suppress(OSError):  # sans ce souvenir, le nom sera redemandé
        ecrire_json(projet.donnees_app / PERSONNE, {"personne": nom})
