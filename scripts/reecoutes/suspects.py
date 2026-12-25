"""Étiquettes d'entraînement à réécouter, d'après des scores hors tour (A. blanci, lot1 et lot2).

    uv run --no-sync python scripts/reecoutes/suspects.py               (5 minutes environ)
    uv run --no-sync python scripts/reecoutes/suspects.py --sans-injection     (1 minute)

Méthode. Pour chaque encodeur, une régression logistique simple (variables centrées et réduites,
C = 0,01, classes équilibrées, aucun réglage choisi sur les données) note chaque point d'écoute
sans l'avoir vu : cinq paquets de points d'écoute, cinq découpages, moyenne des cinq scores. Score
d'un extrait : le plus haut de ses fenêtres. Règle des seuils : celle de l'apprentissage confiant
(« confident learning », Northcutt, Jiang et Chuang, 2021, J. Artif. Intell. Res. 70) :

- négatif suspect : score au moins égal à la moyenne des scores des extraits positifs ;
- positif suspect : score au plus égal à la moyenne des scores des extraits négatifs ;
- retenu si au moins deux encodeurs sur trois le disent.

Un suspect n'est pas une erreur : c'est un désaccord entre l'étiquette et le modèle. Trois
repères, écrits dans attendus.json, disent ce que le modèle produirait seul :

- le nombre attendu si les trois encodeurs se trompaient indépendamment, forêt par forêt (borne
  basse : ils entendent le même son, leurs erreurs vont ensemble) ;
- le taux de négatifs suspects dans des campagnes de repère, où une autre source ne retient pas
  l'espèce, appliqué aux autres points. Leur liste est lue dans contexte.json, à côté des
  sorties : c'est un résultat par lieu, il n'a pas sa place dans un script public ;
- l'injection : des étiquettes justes changées exprès, pour voir combien la règle en retrouve et
  combien d'autres extraits elle signale à tort.

Le jeu test_v1 n'est jamais lu : corriger ses étiquettes d'après un modèle avantagerait ce modèle.
Positifs : dernière version de chaque écoute, intervalle encore valable, A. blanci sûr.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "banc_blanci"))
import banc_commun as C  # noqa: E402

SORTIE = C.ROOT / "rapports" / "autonomie-noel" / "reecoutes"
DECOUPAGES = 5
MIN_ENCODEURS = 2
C_L2 = 0.01
TIRAGES = 8  # injections
PART = 0.08  # part des étiquettes changées à chaque injection


def scores_hors_tour(f: pd.DataFrame, X: np.ndarray, y: np.ndarray, seeds) -> np.ndarray:
    """Probabilité de chaque fenêtre par un modèle qui n'a pas vu son point d'écoute, moyenne des
    découpages. `y` : étiquettes apprises (1, 0, ou -1 : ni apprise ni jugée)."""
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler

    f = f.assign(y=y)
    total = np.zeros(len(f))
    for seed in seeds:
        for train, test in C.tours(f, "point", seed).values():
            if set(f["point"].iloc[train]) & set(f["point"].iloc[test]):
                raise ValueError("un point d'écoute est des deux côtés d'un tour")
            modele = make_pipeline(
                StandardScaler(),
                LogisticRegression(C=C_L2, class_weight="balanced", max_iter=300, tol=1e-3),
            )
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                modele.fit(X[train], y[train])
            total[test] += modele.predict_proba(X[test])[:, 1]
    return total / len(seeds)


def signaler(scores: pd.DataFrame, y: pd.Series) -> pd.DataFrame:
    """Pour chaque extrait (index) et chaque encodeur (colonnes) : vrai si le score contredit
    l'étiquette au sens de la règle des deux moyennes."""
    pos, neg = scores[y == 1].mean(), scores[y == 0].mean()
    haut = scores.ge(pos, axis=1) & scores.gt(neg, axis=1)
    bas = scores.le(neg, axis=1) & scores.lt(pos, axis=1)
    return haut.where(y == 0, bas)


def attendu_si_independant(signaux: pd.DataFrame, strate: pd.Series, au_moins: int) -> float:
    """Nombre d'extraits signalés par `au_moins` encodeurs si, dans chaque strate, les encodeurs
    signalaient indépendamment, chacun à son taux observé."""
    total = 0.0
    for _, part in signaux.groupby(strate.reindex(signaux.index).to_numpy()):
        loi = np.array([1.0])
        for taux in part.mean():
            loi = np.convolve(loi, [1 - taux, taux])
        total += len(part) * loi[au_moins:].sum()
    return float(total)


def intervalle_exact(k: int, n: int, alpha: float = 0.05) -> tuple[float, float]:
    """Intervalle de Clopper et Pearson d'une proportion k/n."""
    from scipy.stats import beta

    if n == 0:
        return 0.0, 1.0
    bas = 0.0 if k == 0 else float(beta.ppf(alpha / 2, k, n - k + 1))
    haut = 1.0 if k == n else float(beta.ppf(1 - alpha / 2, k + 1, n - k))
    return bas, haut


def injecter(f: pd.DataFrame, rng: np.random.Generator, part: float) -> tuple[np.ndarray, set, set]:
    """Étiquettes de fenêtres où une part des extraits a été changée exprès : un positif rendu
    négatif en entier (chant manqué) ; un négatif dont une fenêtre tirée au hasard et ses
    voisines qui la recouvrent deviennent positives (note prise à tort pour A. blanci)."""
    y = f["y"].to_numpy().copy()
    vrai = f.groupby("extrait_id")["y_extrait"].first()
    pos, neg = vrai.index[vrai == 1].to_numpy(), vrai.index[vrai == 0].to_numpy()
    n = max(1, round(part * len(pos)))
    manques, inventes = rng.choice(pos, n, replace=False), rng.choice(neg, n, replace=False)
    ext, debut = f["extrait_id"].to_numpy(), f["offset_s"].to_numpy()
    y[np.isin(ext, manques) & (y >= 0)] = 0
    for e in inventes:
        ici = np.flatnonzero(ext == e)
        centre = debut[rng.choice(ici)]
        y[ici[np.abs(debut[ici] - centre) < f["dur_s"].iloc[0] / 2]] = 1
    return y, set(manques), set(inventes)


def table(donnees: dict, ys: dict, seeds) -> tuple[pd.DataFrame, pd.Series]:
    """(score de chaque extrait par encodeur, étiquette apprise de l'extrait). Colonnes
    « fenetre_<encodeur> » du premier : début, en secondes, de la fenêtre la mieux notée."""
    colonnes, verite = {}, None
    for enc, (f, X) in donnees.items():
        s = pd.Series(scores_hors_tour(f, X, ys[enc], seeds))
        colonnes[enc] = C.scores_extraits(f, s)
        meilleure = s.groupby(f["extrait_id"].to_numpy()).idxmax()
        colonnes[f"fenetre_{enc}"] = f["offset_s"].iloc[meilleure].set_axis(meilleure.index)
        # l'étiquette d'un extrait ne dépend pas de la grille : lue une fois par encodeur
        ici = pd.Series(ys[enc]).groupby(f["extrait_id"].to_numpy()).max().clip(lower=0)
        verite = ici if verite is None else verite.combine(ici.reindex(verite.index), max)
    return pd.DataFrame(colonnes), verite.astype(int)


def lire_contexte(sortie: Path) -> dict:
    """contexte.json : campagnes de repère et phrases qui citent des lieux ({} s'il manque)."""
    chemin = sortie / "contexte.json"
    return json.loads(chemin.read_text(encoding="utf-8")) if chemin.is_file() else {}


def repere(infos: pd.DataFrame, y: pd.Series, retenus: pd.Series, campagnes: list[str]) -> dict:
    """Négatifs suspects dans les campagnes de repère, et nombre attendu ailleurs au même taux."""
    sans, neg = infos["campagne"].str.startswith(tuple(campagnes)), y == 0
    k, n, reste = (int(m.sum()) for m in (retenus & neg & sans, neg & sans, neg & ~sans))
    bas, haut = intervalle_exact(k, n)
    return {
        "negatifs": n, "suspects": k, "taux": round(k / max(n, 1), 4),
        "intervalle_95": [round(bas, 4), round(haut, 4)],
        "autres_negatifs": reste, "autres_suspects": int((retenus & neg & ~sans).sum()),
        "attendus_ailleurs": [round(reste * v, 1) for v in (bas, k / max(n, 1), haut)],
    }  # fmt: skip


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--sans-injection", action="store_true")
    ap.add_argument("--fils", type=int, default=2, help="fils de calcul")
    ap.add_argument("--sortie", type=Path, default=SORTIE)
    args = ap.parse_args()
    from threadpoolctl import threadpool_limits

    t0 = time.time()
    with threadpool_limits(args.fils):
        donnees = {e: C.charger_dev(e) for e in C.ENCODEURS}
        base = {e: f["y"].to_numpy() for e, (f, _) in donnees.items()}
        notes, _ = table(donnees, base, range(DECOUPAGES))
        scores = notes[list(donnees)]
        infos = C.extraits_de(donnees[C.ENCODEURS[0]][0])
        y = infos["y"].reindex(scores.index).astype(int)
        signaux = signaler(scores, y)
        n_enc = signaux.sum(axis=1)
        retenus = n_enc >= MIN_ENCODEURS
        print(f"scores hors tour : {time.time() - t0:.0f} s", flush=True)
        sortie = infos[["recording_id", "point", "campagne", "foret"]].join(notes)
        sortie["y"], sortie["n_encodeurs"], sortie["suspect"] = y, n_enc, retenus
        for e in scores:  # rang parmi les extraits de même étiquette, 1 = le plus suspect
            sortie[f"rang_{e}"] = scores[e].where(y == 0, -scores[e]).groupby(y).rank(
                ascending=False
            ).astype(int)  # fmt: skip
        args.sortie.mkdir(parents=True, exist_ok=True)
        C.ecrire_atomique(args.sortie / "scores_hors_tour.csv", lambda t: sortie.to_csv(t))

        bilan = {
            "extraits": len(y), "positifs": int(y.sum()),
            "ap_par_encodeur": {e: round(C.ap(y, scores[e]), 3) for e in scores},
            "seuil_haut": scores[y == 1].mean().round(3).to_dict(),
            "seuil_bas": scores[y == 0].mean().round(3).to_dict(),
        }  # fmt: skip
        for nom, classe in (("negatifs", 0), ("positifs", 1)):
            s = signaux[y == classe]
            bilan[nom] = {
                "effectif": len(s), "suspects": int((s.sum(axis=1) >= MIN_ENCODEURS).sum()),
                "par_encodeur": s.sum().astype(int).to_dict(),
                "par_les_trois": int((s.sum(axis=1) == 3).sum()),
                "attendus_si_independants": round(
                    attendu_si_independant(s, infos["foret"], MIN_ENCODEURS), 2
                ),
            }  # fmt: skip
        campagnes = lire_contexte(args.sortie).get("campagnes_repere")
        if campagnes:
            bilan["repere"] = repere(infos, y, retenus, campagnes)
        C.ecrire_json(args.sortie / "attendus.json", bilan)

        if not args.sans_injection:
            lignes = []
            for tirage in range(TIRAGES):
                ys, manques, inventes = {}, set(), set()
                for e, (f, _) in donnees.items():
                    # même graine : les mêmes extraits changent pour les trois encodeurs
                    ys[e], manques, inventes = injecter(f, np.random.default_rng(tirage), PART)
                s, yi = table(donnees, ys, range(DECOUPAGES))
                r = signaler(s[list(donnees)], yi).sum(axis=1) >= MIN_ENCODEURS
                autres = ~r.index.isin(manques | inventes)
                lignes.append({
                    "tirage": tirage, "manques": len(manques),
                    "manques_retrouves": int(r[list(manques)].sum()),
                    "inventes": len(inventes), "inventes_retrouves": int(r[list(inventes)].sum()),
                    "autres_negatifs_signales": int((r & autres & (yi == 0)).sum()),
                    "autres_positifs_signales": int((r & autres & (yi == 1)).sum()),
                })  # fmt: skip
                print(lignes[-1], f"{time.time() - t0:.0f} s", flush=True)
            t = pd.DataFrame(lignes)
            somme = t.drop(columns="tirage").sum()
            bilan["injection"] = {
                "tirages": len(t), "part_changee": PART,
                "chants_manques": int(somme["manques"]),
                "chants_manques_retrouves": int(somme["manques_retrouves"]),
                "faux_positifs": int(somme["inventes"]),
                "faux_positifs_retrouves": int(somme["inventes_retrouves"]),
                "autres_negatifs_signales_par_tirage": float(
                    t["autres_negatifs_signales"].mean()
                ),
                "autres_positifs_signales_par_tirage": float(
                    t["autres_positifs_signales"].mean()
                ),
            }  # fmt: skip
            C.ecrire_json(args.sortie / "attendus.json", bilan)
    print(json.dumps(bilan, indent=1, ensure_ascii=False))
    print(sortie[retenus].sort_values(["y", "n_encodeurs"], ascending=[True, False]).to_string())


if __name__ == "__main__":
    main()
