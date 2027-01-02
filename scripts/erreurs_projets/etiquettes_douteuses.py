"""Étape 2 : erreurs du détecteur, étiquettes douteuses, et nombre d'étiquettes fausses qui
changeraient le classement (PROTOCOLE.md).

Écrit sous rapports/swarm-janvier/erreurs-projets/<Projet>/ : fichiers.parquet (un fichier jugé par
ligne), sortes.csv (erreurs par sorte de son), classement.csv et bilan.json. Aucune étiquette n'est
changée.

    uv run --no-sync python scripts/erreurs_projets/etiquettes_douteuses.py --projet Kwata
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
import scores_hors_jeu as S

P = S.P
sys.path.append(str(S.ROOT / "scripts" / "reecoutes"))
from suspects import intervalle_exact  # noqa: E402

PART_ALERTES = 0.10
PART_INJECTEE = 0.05
VOIX_MIN = 8  # modèles sur dix, pour qu'une étiquette puisse être douteuse
TIRAGES = 200
TAUX = (0.005, 0.01, 0.02, 0.033, 0.05, 0.10, 0.20)
INVERSIONS_MAX = 400  # au-delà, le pire cas s'arrête : « plus de 400 »
MODELES = list(S.MODELES)


# --- Étiquettes douteuses -------------------------------------------------------------------------


def voix(S: np.ndarray, y: np.ndarray, jeux: list[np.ndarray]) -> tuple[np.ndarray, np.ndarray]:
    """(modèles qui contredisent `y`, modèles qui ont une voix), par fichier. Un modèle contredit
    une étiquette si son score est plus proche de la médiane de la classe opposée que de celle de
    la classe affichée, dans le même jeu (lignes de `jeux`). Il n'a pas de voix dans un jeu où il
    ne met pas les positifs plus haut que les négatifs."""
    contre, votants = np.zeros(len(y), dtype=int), np.zeros(len(y), dtype=int)
    for ici in jeux:
        s, v = S[ici], y[ici] == 1
        pos, neg = np.median(s[v], axis=0), np.median(s[~v], axis=0)
        milieu, sense = (pos + neg) / 2, pos > neg
        contre[ici] = (np.where(v[:, None], s < milieu, s > milieu) & sense).sum(axis=1)
        votants[ici] = sense.sum()
    return contre, votants


def voix_strictes(S: np.ndarray, y: np.ndarray, jeux: list[np.ndarray]):
    """Comme `voix`, avec la règle d'origine (Northcutt et al. 2021) : le score atteint la moyenne
    de la classe opposée ; même calcul que `signaler` de scripts/reecoutes/suspects.py."""
    contre = np.zeros(len(y), dtype=int)
    for ici in jeux:
        s, v = S[ici], y[ici] == 1
        pos, neg = s[v].mean(axis=0), s[~v].mean(axis=0)
        haut, bas = (s >= pos) & (s > neg), (s <= neg) & (s < pos)
        contre[ici] = np.where(v[:, None], bas, haut).sum(axis=1)
    return contre, np.full(len(y), S.shape[1])


def unanimes(contre: np.ndarray, votants: np.ndarray) -> np.ndarray:
    return (contre == votants) & (votants >= VOIX_MIN)


def contredire(e: pd.DataFrame, regle=voix) -> tuple[np.ndarray, np.ndarray]:
    jeux = list(e.groupby("jeu").indices.values())
    return regle(e[MODELES].to_numpy(), e["y"].to_numpy(), jeux)


def nettete(e: pd.DataFrame, modeles: list[str]) -> pd.Series:
    """Rang (0 à 1) du fichier parmi la classe opposée de son jeu, du côté de la contradiction :
    1 pour un négatif plus haut que tous les positifs. Le plus petit des modèles."""
    out = pd.DataFrame(index=e.index, columns=modeles, dtype=float)
    for _, g in e.groupby("jeu"):
        for m in modeles:
            pos = np.sort(g.loc[g["y"] == 1, m])
            neg = np.sort(g.loc[g["y"] == 0, m])
            haut = np.searchsorted(pos, g[m], side="right") / len(pos)
            bas = 1 - np.searchsorted(neg, g[m], side="left") / len(neg)
            out.loc[g.index, m] = np.where(g["y"] == 0, haut, bas)
    return out.min(axis=1)


def injection(
    e: pd.DataFrame, tirages: int = TIRAGES, part: float = PART_INJECTEE, regle=voix
) -> dict:
    """Part des étiquettes inversées exprès que la règle retrouve, par jeu et par sens. Un
    fichier douteux dès le départ n'est pas inversé : on ne sait pas s'il est juste."""
    rng = np.random.default_rng(P.SEED)
    net, y, jeu = ~e["douteux"].to_numpy(), e["y"].to_numpy(), e["jeu"].to_numpy()
    S, jeux = e[MODELES].to_numpy(), e.groupby("jeu").indices
    compte: dict[str, list[int]] = {}
    for _ in range(tirages):
        change = (rng.random(len(e)) < part) & net
        inverse = np.where(change, 1 - y, y)
        vu = unanimes(*regle(S, inverse, list(jeux.values())))
        for j in jeux:
            for vrai, sens in ((1, "positif perdu"), (0, "négatif devenu positif")):
                ici = change & (jeu == j) & (y == vrai)
                k = compte.setdefault(f"{j} | {sens}", [0, 0])
                k[0] += int(vu[ici].sum())
                k[1] += int(ici.sum())
    return {c: {"retrouvees": a, "inversees": n, "part": round(a / max(n, 1), 3)}
            for c, (a, n) in sorted(compte.items())}  # fmt: skip


# --- Erreurs du détecteur -------------------------------------------------------------------------


def seuil(negatifs: np.ndarray, part: float = PART_ALERTES) -> float:
    """Le plus bas qui laisse au plus `part` des négatifs strictement au-dessus."""
    n = np.sort(negatifs)[::-1]
    return float(n[int(part * len(n))])


def alertes(e: pd.DataFrame, modele: str) -> pd.Series:
    s = {j: seuil(g.loc[g["y"] == 0, modele].to_numpy()) for j, g in e.groupby("jeu")}
    return e[modele] > e["jeu"].map(s)


def sorte(chemin: str, label: str, jeu: str) -> str:
    """Ce que le jeu dit du son : distance du tir, genre du primate, sorte de négatif."""
    nom = Path(chemin).name
    if label.startswith("custom_"):
        return label.removeprefix("custom_").replace("_", " ")
    if jeu == "savane" and (m := re.search(r"(\d+)\s*meters?", nom)):
        return f"tir à {m[1]} m"
    if m := re.search(r"Ateles-([a-z]+)", nom):
        return "Ateles sans espèce" if m[1].startswith("spec") else f"Ateles {m[1]}"
    return "Ateles sans espèce" if label == "kwata" else label.replace("_", " ")


def decrire(projet: str, e: pd.DataFrame) -> pd.DataFrame:
    """Chemin, sorte et niveau sonore de chaque fichier, lus dans la base du projet."""
    import extraire_projets as X

    from kit.core.config import config_path

    con = X.connecter(config_path(P.configuration(projet), "db"))
    r = pd.read_sql_query(
        """SELECT r.recording_id, r.path, r.qc_flags, i.label FROM recordings r
        JOIN (SELECT recording_id, MAX(span_id) AS span_id FROM spans GROUP BY recording_id)
        USING (recording_id) JOIN intervals i USING (span_id)""", con,
    )  # fmt: skip
    con.close()
    r = r.drop_duplicates("recording_id").set_index("recording_id").reindex(e.index)
    if r["path"].isna().any():
        raise ValueError(f"{projet} : des fichiers absents de la base")
    indices = [json.loads(q or "{}").get("indices", {}) for q in r["qc_flags"]]
    return e.assign(
        chemin=r["path"],
        sorte=[sorte(c, lb, j) for c, lb, j in zip(r["path"], r["label"], e["jeu"], strict=True)],
        niveau_db=[i.get("rms_dbfs", np.nan) for i in indices],
    )


def niveau_relatif(e: pd.DataFrame) -> pd.Series:
    """Tiers de niveau sonore parmi les fichiers de même classe du jeu."""
    rang = e.groupby(["jeu", "y"])["niveau_db"].rank(pct=True)
    return pd.cut(rang, [0, 1 / 3, 2 / 3, 1], labels=["faible", "moyen", "fort"])


def par_sorte(e: pd.DataFrame) -> pd.DataFrame:
    """Erreurs par jeu, classe et sorte, puis par tiers de niveau sonore."""
    d = e.assign(niveau=niveau_relatif(e).astype(str).radd("niveau "))
    parts = []
    for colonne in ("sorte", "niveau"):
        g = d.groupby(["jeu", "y", colonne])
        t = g.agg(fichiers=("y", "size"), points=("point", "nunique"),
                  erreurs=("erreur", "sum"), erreurs_perch_seul=("erreur_perch", "sum"),
                  douteuses=("douteux", "sum"))  # fmt: skip
        parts.append(t.reset_index().rename(columns={colonne: "groupe"}))
    t = pd.concat(parts, ignore_index=True)
    bornes = [intervalle_exact(int(k), int(n)) for k, n in zip(t["erreurs"], t["fichiers"],
                                                              strict=True)]  # fmt: skip
    t["part"] = (t["erreurs"] / t["fichiers"]).round(3)
    t["part_bas"], t["part_haut"] = (np.round([b[i] for b in bornes], 3) for i in (0, 1))
    return t


# --- Classement -----------------------------------------------------------------------------------


def ap_lot(Y: np.ndarray, s: np.ndarray) -> np.ndarray:
    """AP de chaque ligne de `Y` (étiquettes 0 ou 1) pour les scores `s` ; ex æquo ensemble."""
    ordre = np.argsort(-s, kind="stable")
    t = s[ordre]
    fin = np.flatnonzero(np.r_[t[1:] != t[:-1], True])  # dernier rang de chaque groupe d'ex æquo
    vrais = np.cumsum(Y[:, ordre], axis=1, dtype=np.int64)[:, fin]
    gain = np.diff(vrais, axis=1, prepend=0)
    with np.errstate(invalid="ignore"):
        return (gain * (vrais / (fin + 1))).sum(axis=1) / vrais[:, -1]


def mesure(e: pd.DataFrame, Y: np.ndarray) -> np.ndarray:
    """(lignes de Y, modèles) : AP par jeu, moyennée par publication, puis entre publications."""
    out = []
    for _, source in e.reset_index(drop=True).groupby("source"):
        jeux = [
            np.column_stack([ap_lot(Y[:, g.index], g[m].to_numpy()) for m in MODELES])
            for _, g in source.groupby("jeu")
        ]
        out.append(np.mean(jeux, axis=0))
    return np.mean(out, axis=0)


def au_hasard(e: pd.DataFrame, tirages: int = TIRAGES) -> list[dict]:
    """Part des tirages où le premier change, quand chaque étiquette s'inverse au taux donné."""
    rng, y = np.random.default_rng(P.SEED), e["y"].to_numpy()
    premier = int(np.argmax(mesure(e, y[None])[0]))
    lignes = []
    for taux in TAUX:
        change = rng.random((tirages, len(y))) < taux
        m = mesure(e, np.where(change, 1 - y, y))
        k = int((np.argmax(m, axis=1) != premier).sum())
        bas, haut = intervalle_exact(k, tirages)
        lignes.append({"taux": taux, "inversees": round(float(change.sum(axis=1).mean()), 1),
                       "premier_change": k / tirages, "intervalle_95": [round(bas, 3),
                       round(haut, 3)]})  # fmt: skip
    return lignes


def _effet(y: np.ndarray, rang: np.ndarray) -> np.ndarray:
    """AP après l'inversion de chaque étiquette, une à la fois (`rang` : 0 pour le plus haut
    score, sans ex æquo)."""
    o = np.empty(len(y))
    t = np.empty(len(y), dtype=int)
    t[rang] = y
    k = np.arange(1, len(y) + 1)
    vrais = np.cumsum(t)
    somme, total = float((t * vrais / k).sum()), int(vrais[-1])
    suite = np.cumsum((t / k)[::-1])[::-1] - t / k  # Σ 1/k des positifs plus bas
    ajout = (somme + suite + (vrais + 1) / k) / (total + 1)
    retrait = (somme - suite - vrais / k) / max(total - 1, 1)
    o[:] = np.where(t == 1, retrait, ajout)
    if total <= 1:
        o[t == 1] = np.nan
    return o[rang]


def pire_cas(e: pd.DataFrame, premier: str, autre: str, permis: np.ndarray,
             plafond: int = INVERSIONS_MAX) -> int | None:  # fmt: skip
    """Étiquettes à inverser, une à une et au mieux, pour que `autre` passe devant `premier` ;
    None si cela ne suffit pas. Majorant du plus petit nombre."""
    y = e["y"].to_numpy().copy()
    jeux, source = e["jeu"].to_numpy(), e["source"].to_numpy()
    blocs, poids, rangs = [], [], []
    for j in sorted(set(jeux)):
        ici = np.flatnonzero(jeux == j)
        blocs.append(ici)
        poids.append(1 / len(set(source)) / len(set(jeux[source == source[ici[0]]])))
        r = []
        for m in (premier, autre):
            rang = np.empty(len(ici), dtype=int)
            rang[np.argsort(-e[m].to_numpy()[ici], kind="stable")] = np.arange(len(ici))
            r.append(rang)
        rangs.append(r)
    libre = permis.copy()

    def ecart(i: int) -> float:
        ici = blocs[i]
        a, b = (ap_lot(y[ici][None], e[m].to_numpy()[ici])[0] for m in (premier, autre))
        return poids[i] * (a - b)

    def gains(i: int) -> np.ndarray:
        """Baisse de l'écart promise par chaque inversion. Les ex æquo sont départagés par
        l'ordre des fichiers, pour choisir seulement ; `ecart`, lui, les prend ensemble."""
        ici, (a, b) = blocs[i], rangs[i]
        g = -poids[i] * (_effet(y[ici], a) - _effet(y[ici], b))
        g += poids[i] * (ap_lot(y[ici][None], -a)[0] - ap_lot(y[ici][None], -b)[0])
        return np.where(libre[ici], np.nan_to_num(g, nan=-np.inf), -np.inf)

    g, ecarts = [gains(i) for i in range(len(blocs))], [ecart(i) for i in range(len(blocs))]
    for n in range(plafond + 1):
        if sum(ecarts) < 0:
            return n
        i = int(np.argmax([x.max() for x in g]))
        if n == plafond or g[i].max() <= 0:
            return None
        k = blocs[i][int(np.argmax(g[i]))]
        y[k], libre[k] = 1 - y[k], False
        g[i], ecarts[i] = gains(i), ecart(i)
    return None


def classement(e: pd.DataFrame) -> pd.DataFrame:
    """AP de chaque modèle : étiquettes des auteurs, puis toutes les douteuses inversées ; et le
    nombre d'inversions qui le ferait passer devant le premier."""
    y = e["y"].to_numpy()
    autre = np.where(e["douteux"], 1 - y, y)
    avant, apres = mesure(e, np.stack([y, autre]))
    t = pd.DataFrame({"modele": MODELES, "ap": avant, "ap_douteuses_inversees": apres})
    t = t.sort_values("ap", ascending=False, ignore_index=True)
    t["rang"] = np.arange(1, len(t) + 1)
    t["rang_apres"] = t["ap_douteuses_inversees"].rank(ascending=False).astype(int)
    premier = t["modele"].iloc[0]
    for colonne, permis in (("inversions_douteuses", e["douteux"].to_numpy()),
                            ("inversions_toutes", np.ones(len(e), dtype=bool))):  # fmt: skip
        t[colonne] = pd.array([0, *(pire_cas(e, premier, m, permis)
                                    for m in t["modele"].iloc[1:])], dtype="Int64")  # fmt: skip
    return t


# --- Ensemble -------------------------------------------------------------------------------------


def juger(e: pd.DataFrame) -> pd.DataFrame:
    contre, votants = contredire(e)
    e = e.assign(contredit=contre, voix=votants, douteux=unanimes(contre, votants))
    e["douteux_strict"] = unanimes(*contredire(e, voix_strictes))
    e["nettete"] = nettete(e, MODELES)
    e["nettete_detecteur"] = nettete(e, [S.DETECTEUR])
    e["erreur"] = alertes(e, S.DETECTEUR) != (e["y"] == 1)
    e["erreur_perch"] = alertes(e, S.SANS) != (e["y"] == 1)
    return e


def main(argv: list[str] | None = None) -> int:
    a = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    a.add_argument("--projet", required=True, choices=P.PROJETS)
    projet = a.parse_args(argv).projet
    P.console_utf8()
    P.choisir(projet)
    debut, dossier = time.time(), S.SORTIE / projet
    e = juger(decrire(projet, S.lire(projet)))
    sortes, rang = par_sorte(e), classement(e)
    parts = e.groupby(["jeu", "y"]).agg(
        fichiers=("y", "size"), douteuses=("douteux", "sum"),
        douteuses_strictes=("douteux_strict", "sum"), erreurs=("erreur", "sum"),
        erreurs_perch_seul=("erreur_perch", "sum"),
    )  # fmt: skip
    votes = e.groupby("y")["contredit"].value_counts().unstack(fill_value=0)
    bilan = {
        "projet": projet, "fichiers": len(e), "douteuses": int(e["douteux"].sum()),
        "par_jeu": parts.reset_index().to_dict("records"),
        "voix_par_jeu": e.groupby("jeu")["voix"].first().to_dict(),
        "fichiers_par_nombre_de_modeles_qui_contredisent": {
            str(y): {str(k): int(v) for k, v in r.items()} for y, r in votes.iterrows()},
        "injection": injection(e), "injection_stricte": injection(e, regle=voix_strictes),
        "au_hasard": au_hasard(e),
    }  # fmt: skip
    dossier.mkdir(parents=True, exist_ok=True)
    P.C.ecrire_atomique(dossier / "fichiers.parquet", lambda p: e.to_parquet(p))
    P.C.ecrire_atomique(dossier / "sortes.csv", lambda p: sortes.to_csv(p, index=False))
    P.C.ecrire_atomique(dossier / "classement.csv", lambda p: rang.to_csv(p, index=False))
    P.C.ecrire_json(dossier / "bilan.json", bilan)
    print(json.dumps(bilan, indent=1, ensure_ascii=False))
    print(sortes.to_string(), rang.to_string(), f"{time.time() - debut:.0f} s", sep="\n\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
