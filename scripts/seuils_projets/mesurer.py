"""Ce que promet chaque règle de seuil et ce qu'elle tient dans un jeu écarté (PROTOCOLE.md).

Lit les sorties de scores.py et de guyane.py ; écrit des CSV sous `<sortie>/mesures/<Projet>/` :
`transfert` (règles A, B, C, C'), `budget` (règle D), `rarete` (Bayes), `moities` (seuil réutilisé
d'une moitié des points d'écoute à l'autre), `prediction` et, avec --donnees, `guyane` et
`proposition` (réglages proposés).

    uv run --no-sync python scripts/seuils_projets/mesurer.py --projet Gunshot --donnees <data>
"""

from __future__ import annotations

import argparse
import json
import os
import sqlite3
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ICI = Path(__file__).resolve().parent
for _d in (ICI.parents[1], ICI):  # le kit, puis regles.py
    if str(_d) not in sys.path:
        sys.path.insert(0, str(_d))

import regles as R  # noqa: E402
from points_savane import vrais_points  # noqa: E402

SORTIE = ICI.parents[1] / "rapports" / "swarm-janvier" / "seuils"
SCORES = ("logistique", "perch")
PAR_HEURE = (1, 5, 20)
VISEE = {"Gunshot": 0.1, "Rain": 0.8, "Kwata": 0.1}  # decision.min_precision
PI = {"Gunshot": (1e-3, 1e-4), "Rain": (1e-1, 1e-2), "Kwata": (1e-3, 1e-4)}
PI_TABLE = (None, 1e-1, 1e-2, 1e-3, 1e-4)  # None : la part du jeu annoté
TIRAGES = 1000
PAQUET = 100
MIN_FICHIERS = 10
SANS_INTERVALLE = ("savane",)  # deux séances de tir, trois dates d'orage (points_savane.py)
STOCK = "perch_v2-bacpipe1.3.5"


def regles(projet: str) -> dict[str, tuple]:
    """{nom : (famille, valeur promise, part supposée)}."""
    v = VISEE[projet]
    out = {"A": ("precision", v, None)}
    out |= {f"B, 1 sur {round(1 / p)}": ("precision", v, p) for p in PI[projet]}
    out |= {f"C, {h} par heure": ("fausses", h, None) for h in PAR_HEURE}
    return out | {f"C', {h} par heure": ("pire", h, None) for h in PAR_HEURE}


def choisir(regle: tuple, y, s, source, poids=None) -> np.ndarray:
    """Un seuil par tirage (par ligne de `poids`)."""
    famille, promis, pi = regle
    if famille == "precision":
        return R.seuils_precision(y, s, promis, pi, poids, rapport_min=2.0)
    part = promis / R.PASSAGES_PAR_HEURE

    def sur(ici: np.ndarray) -> np.ndarray:
        return R.seuils_fausses(s[ici], part, None if poids is None else poids[:, ici])

    neg = y == 0
    if famille == "fausses":
        return sur(neg)
    return np.nanmax([sur(neg & (source == j)) for j in np.unique(source[neg])], axis=0)


def _obtenu(regle: tuple, seuils: np.ndarray, y, s, pi_choix: float, poids=None) -> tuple:
    """(valeur obtenue, à comparer à la promesse ; rappel ; part des négatifs signalés), une
    valeur par tirage."""
    w = np.ones((1, len(y))) if poids is None else poids
    r = R.parts_au_dessus(s[y == 1], seuils, w[:, y == 1])
    f = R.parts_au_dessus(s[y == 0], seuils, w[:, y == 0])
    if regle[0] == "precision":
        return R.precision(r, f, regle[2] or pi_choix), r, f
    return f * R.PASSAGES_PAR_HEURE, r, f


def _bornes(v: np.ndarray) -> tuple[float, float]:
    v = v[np.isfinite(v)]
    return tuple(np.quantile(v, [0.025, 0.975])) if len(v) else (np.nan, np.nan)


def transfert(projet: str, t: pd.DataFrame, score: str, tirages: int) -> list[dict]:
    """Chaque règle, sur chaque jeu de la publication écartée."""
    choix, rng, lignes = t[t["role"] == "choix"], np.random.default_rng(0), []
    yc, sc = choix["y"].to_numpy(), choix[score].to_numpy()
    src, pi = choix["source"].to_numpy(), float(yc.mean())
    groupe = (choix["jeu"] + "|" + choix["y"].astype(str)).to_numpy()
    seuils = {nom: choisir(r, yc, sc, src) for nom, r in regles(projet).items()}
    tires: dict[str, list] = {nom: [] for nom in seuils}
    for _ in range(0, tirages, PAQUET):  # mémoire : 100 tirages à la fois
        w = R.poids_tirage(choix["point"], choix["recording_id"], groupe, PAQUET, rng)
        for nom, r in regles(projet).items():
            tires[nom].append(choisir(r, yc, sc, src, w))
    for jeu, g in t[t["role"] == "juge"].groupby("jeu"):
        fichiers = g.groupby("recording_id")["y"].first()
        n_pos, n_neg = int((fichiers == 1).sum()), int((fichiers == 0).sum())
        if n_neg < MIN_FICHIERS:
            continue
        y, s = g["y"].to_numpy(), g[score].to_numpy()
        par_fichier = g[g["y"] == 1].groupby("recording_id")[score].max()
        sur: dict[str, list] = {nom: [] for nom in seuils}
        for i in range(len(tires["A"])):
            w = R.poids_tirage(g["point"], g["recording_id"], y, PAQUET, rng).astype(float)
            for nom, regle in regles(projet).items():
                sur[nom].append(np.array(_obtenu(regle, tires[nom][i], y, s, pi, w)[:2]))
        for nom, regle in regles(projet).items():
            if regle[0] == "precision" and n_pos < MIN_FICHIERS:
                continue
            obtenu, r, f = (float(v[0]) for v in _obtenu(regle, seuils[nom], y, s, pi))
            tous = np.concatenate(sur[nom], axis=1)
            (bas, haut), (r_bas, r_haut) = _bornes(tous[0]), _bornes(tous[1])
            if jeu in SANS_INTERVALLE:
                bas = haut = r_bas = r_haut = np.nan
            k = float(seuils[nom][0])
            lignes.append({
                "projet": projet, "score": score, "publication": g["source"].iloc[0], "jeu": jeu,
                "regle": nom, "promis": regle[1], "obtenu": obtenu, "bas": bas, "haut": haut,
                "rappel": r if n_pos >= MIN_FICHIERS else np.nan, "rappel_bas": r_bas,
                "rappel_haut": r_haut, "rappel_fichiers": (par_fichier >= k).mean(),
                "fausses_par_heure": f * R.PASSAGES_PAR_HEURE, "seuil": k,
                "fichiers_pos": n_pos, "fichiers_neg": n_neg, "passages_neg": int((y == 0).sum()),
            })  # fmt: skip
    return lignes


def budget(projet: str, t: pd.DataFrame, score: str) -> list[dict]:
    """Règle D : rappel quand le lieu lui-même règle le seuil, au même volume d'écoute. Cible
    rare : presque tout ce qui est signalé est sans la cible, le volume est celui des négatifs."""
    lignes = []
    for jeu, g in t[t["role"] == "juge"].groupby("jeu"):
        fichiers = g.groupby("recording_id")["y"].first()
        if min((fichiers == 0).sum(), (fichiers == 1).sum()) < MIN_FICHIERS:
            continue
        pos = g[g["y"] == 1]
        for h in PAR_HEURE:
            k = R.seuil_fausses(g.loc[g["y"] == 0, score], h / R.PASSAGES_PAR_HEURE)
            lignes.append({
                "projet": projet, "score": score, "jeu": jeu, "par_heure": h, "seuil": k,
                "rappel": R.part_au_dessus(pos[score], k),
                "rappel_fichiers": (pos.groupby("recording_id")[score].max() >= k).mean(),
            })  # fmt: skip
    return lignes


def rarete(projet: str, t: pd.DataFrame, score: str) -> list[dict]:
    """Au seuil de la règle A : précision du jeu écarté selon la part de cibles supposée."""
    choix, lignes = t[t["role"] == "choix"], []
    k = choisir(regles(projet)["A"], choix["y"].to_numpy(), choix[score].to_numpy(), None)[0]
    for jeu, g in t[t["role"] == "juge"].groupby("jeu"):
        fichiers = g.groupby("recording_id")["y"].first()
        if min((fichiers == 0).sum(), (fichiers == 1).sum()) < MIN_FICHIERS:
            continue
        r = R.part_au_dessus(g.loc[g["y"] == 1, score], k)
        f = R.part_au_dessus(g.loc[g["y"] == 0, score], k)
        for pi in PI_TABLE:
            p = float(g["y"].mean()) if pi is None else pi
            lignes.append({
                "projet": projet, "score": score, "jeu": jeu, "jeu_annote": pi is None, "pi": p,
                "rappel": r, "fausses": f, "precision": float(R.precision(r, f, p)),
            })  # fmt: skip
    return lignes


def moities(projet: str, t: pd.DataFrame, score: str, partages: int = 200) -> list[dict]:
    """Seuil fixé sur la moitié des points d'écoute sans la cible d'un jeu, réutilisé sur
    l'autre : fausses alarmes obtenues sur promises."""
    rng, lignes = np.random.default_rng(1), []
    for jeu, g in t[(t["role"] == "juge") & (t["y"] == 0)].groupby("jeu"):
        code, noms = pd.factorize(vrais_points(g["point"]))
        if len(noms) < 5:
            continue
        s = g[score].to_numpy()
        for h in PAR_HEURE:
            rapports = []
            for _ in range(partages):
                ici = np.isin(code, rng.permutation(len(noms))[: len(noms) // 2])
                k = R.seuil_fausses(s[ici], h / R.PASSAGES_PAR_HEURE)
                rapports.append(R.part_au_dessus(s[~ici], k) * R.PASSAGES_PAR_HEURE / h)
            q = np.quantile(rapports, [0.025, 0.5, 0.975])
            lignes.append({
                "projet": projet, "score": score, "jeu": jeu, "points": len(noms),
                "passages": len(g), "par_heure": h, "bas": q[0], "median": q[1], "haut": q[2],
            })  # fmt: skip
    return lignes


def seuil_en_service(donnees: Path, projet: str) -> float:
    base = donnees / "detecteurs" / projet / "data" / "db" / "detecteur.sqlite"
    con = sqlite3.connect(f"{base.as_uri()}?mode=ro&immutable=1", uri=True)
    try:
        ligne = con.execute(
            "SELECT params_json FROM models WHERE model_id = ?", (f"{STOCK}:head:v1",)
        ).fetchone()
    finally:
        con.close()
    return float(json.loads(ligne[0])["threshold"])


def guyane(projet: str, publics: pd.DataFrame, donnees: Path, tirages: int = 1000) -> list[dict]:
    """Passages signalés par heure en Guyane (sans étiquette : ni présence, ni fausse alarme).
    `publics` : les jeux publics, une fois chacun, avec la sortie de Perch.

    `obtenu` compte des extraits de 5 s (720 par heure). Les fenêtres des têtes se recouvrent (une
    toutes les 2,5 s) : un extrait est signalé si l'une de ses fenêtres l'est ; `part_fenetres`
    garde la part des fenêtres. Celles de Perch ne se recouvrent pas : fenêtre = extrait."""
    lignes, rng = [], np.random.default_rng(2)
    t = pd.read_parquet(SORTIE / "guyane" / "tetes.parquet")
    k = seuil_en_service(donnees, projet)
    enr, s = R.par_extrait(t["enr"], t["debut_s"], t[projet])
    bloc = t.groupby("enr")["bloc"].first().loc[enr].to_numpy()  # un enregistrement, un bloc
    par_bloc = pd.Series(s >= k).groupby(bloc).agg(["sum", "size"]).to_numpy(float)
    tire = par_bloc[rng.integers(0, len(par_bloc), (tirages, len(par_bloc)))].sum(1)
    bas, haut = np.quantile(tire[:, 0] / tire[:, 1], [0.025, 0.975])
    lignes.append({
        "projet": projet, "mesure": "tête en service, seuil en service", "promis": np.nan,
        "obtenu": 720 * par_bloc[:, 0].sum() / par_bloc[:, 1].sum(), "bas": 720 * bas,
        "haut": 720 * haut, "n": len(s), "seuil": k, "part_fenetres": (t[projet] >= k).mean(),
    })  # fmt: skip
    hors_pli = pd.read_parquet(SORTIE / "scores" / f"{projet}_service.parquet")
    y, s_pub, src = (hors_pli[c].to_numpy() for c in ("y", "logistique", "source"))
    for nom, regle in regles(projet).items():
        k = float(choisir(regle, y, s_pub, src)[0])
        lignes.append({
            "projet": projet, "mesure": f"tête en service, règle {nom}", "promis": regle[1],
            "obtenu": 720 * (s >= k).mean(), "n": len(s), "seuil": k,
            "part_fenetres": (t[projet] >= k).mean(),
        })  # fmt: skip
    for h in PAR_HEURE:
        k = R.seuil_fausses(s, h / R.PASSAGES_PAR_HEURE)
        lignes.append({
            "projet": projet, "mesure": "tête en service, règle D", "promis": h,
            "obtenu": 720 * (s >= k).mean(), "n": len(s), "seuil": k,
        })  # fmt: skip
    g = pd.read_parquet(SORTIE / "guyane" / "perch.parquet", columns=["point", "site", projet])
    s = g[projet].to_numpy()
    neg = publics[publics["y"] == 0]
    for h in PAR_HEURE:
        part = h / R.PASSAGES_PAR_HEURE
        k = R.seuil_fausses(neg["perch"], part)
        lignes.append({
            "projet": projet, "mesure": "Perch, seuil des jeux publics", "promis": h,
            "obtenu": 720 * (s >= k).mean(), "n": len(s), "seuil": k,
        })  # fmt: skip
        k = R.seuil_fausses(s, part)
        lignes.append({
            "projet": projet, "mesure": "Perch, règle D", "promis": h,
            "obtenu": 720 * (s >= k).mean(), "n": len(s), "seuil": k,
        })  # fmt: skip
        # Lieu laissé de côté : quantiles, entre lieux, de signalé sur prévu.
        for unite in ("point", "site"):
            code = g[unite].to_numpy()
            r = []
            for u in np.unique(code):
                dehors = code == u
                seuil = np.quantile(s[~dehors], 1 - part)
                r.append((s[dehors] > seuil).mean() / part)
            q = np.quantile(r, [0.1, 0.5, 0.9])
            lignes.append({
                "projet": projet, "mesure": f"Perch, seuil des autres {unite}s, obtenu/prévu",
                "promis": h, "obtenu": q[1], "bas": q[0], "haut": q[2], "max": max(r),
                "dans_facteur_2": np.mean((np.array(r) >= 0.5) & (np.array(r) <= 2)), "n": len(r),
            })  # fmt: skip
    return lignes


def proposition(projet: str) -> list[dict]:
    """Les réglages proposés pour `decision` (unité : extrait de 5 s), choisis par le code du kit
    sur les scores hors pli des jeux publics, et ce qu'ils signaleraient en Guyane. `enr_regle` et
    `enr_une_fenetre` : enregistrements positifs avec la règle `aggregate` du projet, puis sans
    elle (le kit l'ignore dès que `decision.unit` est écrit)."""
    os.environ["KIT_DETECTEUR"] = projet  # lu par le kit à l'import
    from kit.core.config import load_config
    from kit.evaluation.seuil import choose_unit_threshold, decision_units, unit_rule
    from kit.results.aggregate import aggregate_recording

    regle = load_config(detecteur=projet)["aggregate"]
    regle = {c: regle[c] for c in ("min_positive_windows", "min_span_s")}
    p = pd.read_parquet(SORTIE / "scores" / f"{projet}_service.parquet")
    y, s_pub = p["y"].to_numpy(), p["logistique"].to_numpy()
    unites = decision_units(p, y, s_pub, "extract", R.PASSAGE_S)
    t = pd.read_parquet(SORTIE / "guyane" / "tetes.parquet")
    _, s = R.par_extrait(t["enr"], t["debut_s"], t[projet])
    lignes = []
    for fp in (0.14, 0.7):
        cfg = {"decision": {"unit": "extract", "extract_s": R.PASSAGE_S, "max_false_positives": fp}}
        d = choose_unit_threshold(unites, unit_rule(cfg), n_boot=1)
        k = d["threshold"]
        statuts = [aggregate_recording(g[projet], k, g["debut_s"], **regle)[1]
                   for _, g in t.groupby("enr")]  # fmt: skip
        signale = float((s >= k).mean())
        lignes.append({
            "projet": projet, "max_false_positives": fp, "seuil": k,
            "rappel_extraits": d["recall"], "extraits_pos": d["n_pos_units_decided"],
            "rappel_fenetres": (s_pub[y == 1] >= k).mean(), "fenetres_pos": int((y == 1).sum()),
            "signales_par_heure": R.PASSAGES_PAR_HEURE * signale, "part_extraits": signale,
            "part_fenetres": (t[projet] >= k).mean(),
            # Précision au plus, même si toutes les cibles étaient signalées.
            **{f"plafond_1_sur_{n}": min(1.0, 1 / n / signale) for n in (10, 100)},
            "enr_regle": np.mean([x == "positive" for x in statuts]),
            "enr_une_fenetre": np.mean([x != "negative" for x in statuts]),
        })  # fmt: skip
    return lignes


def predictions(tr: pd.DataFrame) -> pd.DataFrame:
    """Rapport obtenu sur promis attendu dans une publication nouvelle (règles C)."""
    c = tr[tr["regle"].str.startswith("C")].copy()
    c["rapport"] = c["obtenu"] / c["promis"]
    par_pub = c.groupby(["projet", "score", "regle", "publication"])["rapport"].mean()
    lignes = []
    for cle, r in par_pub.groupby(level=[0, 1, 2]):
        m, bas, haut = R.prediction(r.to_numpy())
        lignes.append([*cle, len(r), m, bas, haut, r.min(), r.max()])
    noms = ["projet", "score", "regle", "publications", "moyenne", "bas", "haut", "min", "max"]
    return pd.DataFrame(lignes, columns=noms)


def main(argv: list[str] | None = None) -> int:
    a = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    a.add_argument("--projet", required=True, choices=tuple(VISEE))
    a.add_argument("--donnees", type=Path, help="dossier data, lu seulement ; absent : pas de "
                   "mesure en Guyane")  # fmt: skip
    a.add_argument("--guyane-seule", action="store_true", help="ne refait que guyane.csv "
                   "et proposition.csv")  # fmt: skip
    a.add_argument("--tirages", type=int, default=TIRAGES)
    o = a.parse_args(argv)
    dossier = SORTIE / "mesures" / o.projet
    dossier.mkdir(parents=True, exist_ok=True)
    tables = [pd.read_parquet(f) for f in sorted((SORTIE / "scores" / o.projet).glob("*.parquet"))]
    if not tables:
        raise SystemExit(f"aucun score pour {o.projet} : lancer scores.py d'abord")
    tout: dict[str, list] = {"transfert": [], "budget": [], "rarete": [], "moities": []}
    for t in [] if o.guyane_seule else tables:
        for score in SCORES:
            tout["transfert"] += transfert(o.projet, t, score, o.tirages)
            tout["budget"] += budget(o.projet, t, score)
            tout["rarete"] += rarete(o.projet, t, score)
            tout["moities"] += moities(o.projet, t, score)
    if not o.guyane_seule:
        for nom, lignes in tout.items():
            pd.DataFrame(lignes).to_csv(dossier / f"{nom}.csv", index=False)
        predictions(pd.DataFrame(tout["transfert"])).to_csv(dossier / "prediction.csv", index=False)
    if o.donnees:
        publics = pd.concat([t[t["role"] == "juge"] for t in tables])
        pd.DataFrame(guyane(o.projet, publics, o.donnees)).to_csv(
            dossier / "guyane.csv", index=False
        )
        pd.DataFrame(proposition(o.projet)).to_csv(dossier / "proposition.csv", index=False)
    print(f"{o.projet} : écrit dans {dossier}")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
