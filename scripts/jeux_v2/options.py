"""Compare les options pour le jeu de test, par simulation (point D du chantier).

    uv run --no-sync python scripts/jeux_v2/options.py [--repetitions 300]     (environ 5 minutes)

On ne peut pas comparer les options sur la vérité : elle n'est connue que pour les enregistrements
écoutés. On fabrique donc 300 vérités plausibles : chaque enregistrement de 2026 reçoit au hasard
« chante » ou « ne chante pas », avec la chance que donne son score (`strates.py`, coefficients
eux-mêmes tirés dans leur incertitude), plus un effet propre à chaque point d'écoute (loi normale,
écart-type `EFFET_POINT`). Dans chaque monde, chaque option tire son échantillon et estime ; on
compare à la vérité de ce monde.

Les extraits de 30 s du lot 1 (options 3a et 4) ont leur propre score, donné par une tête qui n'a
pas vu leur point d'écoute, et leur propre décalage dans la courbe : c'est ainsi qu'elle a été
ajustée. Partir du score de l'enregistrement en prévoyait 12 positifs, là où 29 ont été entendus. Un
extrait positif rend son enregistrement positif. Le rappel de ces deux options se lit sur des
extraits : son écart à celui des enregistrements mêle l'erreur et le changement d'unité.

**Ce qu'on veut estimer** : le rappel et l'AP d'un détecteur sur tous les enregistrements des points
d'écoute que l'option représente, RNRT à part (il a son propre chiffre, les fausses alertes). Pour
« garder » et « compléter », ce sont les 24 points du niveau 1. Détecteurs jugés, à tour de rôle :
les trois encodeurs, chacun au seuil qui trouverait 80 % des positifs dans le monde moyen.
L'intervalle est celui par point d'écoute (« et ailleurs ? »).

Deux témoins au hasard, de même nombre d'écoutes que les strates : « au hasard » mélange tous les
points de test et en met donc moins au niveau 1 ; « même répartition » en met autant que les strates
dans chaque groupe. L'effet des strates de score se lit contre le second.

Limite : un point d'écoute d'entraînement a été appris par la tête qui le note ; ses scores de
2 minutes, dont vient le rappel jugé, sont un peu flatteurs.

Écrit `resultats/options.csv` (une ligne par option ; `ecoutes_niveau1` : enregistrements écoutés
aux 24 points du niveau 1, test_v1 compris ; `*_erreur_type` : précision d'une moyenne sur les
mondes), `options_reel.csv` (les deux options sans nouvelle écoute, sur les vraies étiquettes),
`biais_score.csv` (choisir le test avec un détecteur) et `biais_points.csv` (déplacer des points
parce qu'ils sont positifs).
"""

from __future__ import annotations

import argparse
import time
from concurrent.futures import ProcessPoolExecutor

import commun_jeux as J
import estimateur as E
import numpy as np
import pandas as pd
import strates as T
import tirer_file as F

GRAINE = 20261224
EFFETS_POINT = (1.0, 0.0)
RAPPEL_VISE = 0.8
N_DEPLACES = 8
POINTS_AU_HASARD = 14
HORS_PLAN = {("hors plan", "haut"): 3, ("hors plan", "moyen"): 15, ("hors plan", "bas"): 10}
SUR_EXTRAITS = ("déplacer 8 points positifs", "validation croisée seule")
JUGES = {
    "perch_v2-bacpipe1.3.5": "Perch 2.0",
    "birdnet-bacpipe1.3.5": "BirdNET 2.4",
    "birdnet_v3_0-3.0.1": "BirdNET 3.0.1",
}


def seuil(score: np.ndarray, p: np.ndarray, rappel: float) -> float:
    """Seuil au-dessus duquel se trouvent `rappel` des positifs attendus."""
    ordre = np.argsort(-score)
    cumul = np.cumsum(p[ordre]) / p.sum()
    return float(score[ordre][np.searchsorted(cumul, rappel)])


def monde(m: pd.DataFrame, b, cov, effet: float, rng, extraits: bool = False):
    """Une vérité plausible : vrai si l'espèce chante dans l'enregistrement. `extraits` : rend aussi
    la vérité des extraits de 30 s du lot 1 (faux hors du lot), même point d'écoute et même tirage
    au sort que leur enregistrement, qui est alors positif dès que son extrait l'est."""
    coef = rng.multivariate_normal(b, cov)
    codes = m["code_point"].to_numpy()
    # Centré sur −effet²/2 : pour un événement rare, le nombre moyen de positifs ne change pas.
    u = rng.normal(-(effet**2) / 2, effet, codes.max() + 1)[codes] if effet else 0.0
    eta = T.variables(m["score"].to_numpy()) @ coef + u
    sort = rng.random(len(m))
    y = sort < 1 / (1 + np.exp(-eta))
    if not extraits:
        return y
    eta30 = T.variables(m["score_extrait"].to_numpy(), extrait=1.0) @ coef + u
    y30 = sort < 1 / (1 + np.exp(-eta30))  # score absent (hors du lot) : faux
    return y | y30, y30


def preparer(con, cfg) -> pd.DataFrame:
    """Tous les enregistrements de 2026 (sauf Mataroni de mai) : cadre du test, points
    d'entraînement, Gabaret et Pai. `score_extrait`, `pos_extrait` : score hors point d'écoute et
    vraie étiquette des extraits du lot 1 (`calibration.parquet`, de `strates.py`)."""
    rec = J.enregistrements(con, cfg)
    test = F.cadre(con, cfg, rec)
    autres = rec[rec["niveau"].isin([J.TRAIN, "hors plan"]) & (rec["dataset"] == "2026")]
    autres = autres[~autres["campagne"].isin(F.RESERVEES)].rename(columns={"niveau": "groupe"})
    autres = autres.merge(T.lire_scores(), on="recording_id").assign(pi1=0.0, deja=False)
    autres["strate"] = T.ranger(autres["score"].to_numpy(), autres["groupe"].to_numpy())
    m = pd.concat([test, autres], ignore_index=True)
    m = m[m["score"].notna()].reset_index(drop=True)
    lot = pd.read_parquet(J.SORTIES / "calibration.parquet")
    lot = lot[(lot["jeu"] == J.TRAIN) & (lot["dataset"] == "2026")].set_index("recording_id")
    m["score_extrait"] = m["recording_id"].map(lot["score"])
    m["pos_extrait"] = m["recording_id"].map(lot["y"]).eq(1)
    m["code_point"] = pd.factorize(m["point"])[0]
    m["taille_point"] = m.groupby("point")["recording_id"].transform("size")
    return m


def poids_lot1(m: pd.DataFrame) -> tuple[np.ndarray, np.ndarray]:
    """(écouté dans le lot 1, probabilité approchée : extraits du point / enregistrements du
    point). Le lot 1 favorise l'aube et les soirées : cette probabilité l'ignore."""
    lot = m["score_extrait"].notna().to_numpy()
    n = pd.Series(lot).groupby(m["point"]).transform("sum").to_numpy()
    return lot, np.clip(n / m["taille_point"].to_numpy(), 1e-9, 1)


def tirages(m: pd.DataFrame, y: np.ndarray, y30: np.ndarray, rng) -> dict[str, tuple]:
    """Par option : (lignes écoutées, probabilité retenue, vérité entendue, écoutes en plus,
    population représentée)."""
    graine = int(rng.integers(2**31))
    v1 = rng.random(len(m)) < m["pi1"].to_numpy()
    libre = m.assign(deja=v1)
    test = m["groupe"].isin(["niveau1", "niveau2"]).to_numpy()
    niveau1 = (m["groupe"] == "niveau1").to_numpy()
    out = {"garder test_v1": (v1, m["pi1"].to_numpy(), y, 0, niveau1)}

    def union(t: pd.DataFrame, garde, population) -> tuple:
        pris = (v1 | t["tire"].to_numpy()) & garde
        return pris, t["pi"].to_numpy(), y, int((t["tire"] & garde).sum()), population

    strat = F.tirer(libre, graine=graine)
    # Premier témoin : le même nombre d'écoutes, au hasard simple sur tous les points de test.
    pi2 = strat["tire"].sum() / (test & ~v1).sum()
    hasard = libre.assign(
        tire=(rng.random(len(m)) < pi2) & ~v1,
        pi=E.probabilite_union(m["pi1"].to_numpy(), np.full(len(m), pi2)),
    )
    out["compléter au hasard"] = union(hasard, test, niveau1)
    # Second témoin : autant d'écoutes que les strates dans chaque groupe. Le premier en met moins
    # au niveau 1, où se lisent le rappel et l'AP ; celui-ci isole l'effet des strates de score.
    # Sa propre suite aléatoire : les autres options gardent leurs tirages.
    pi3 = np.zeros(len(m))
    for groupe in ("niveau1", "niveau2"):
        g = (m["groupe"] == groupe).to_numpy()
        pi3[g] = (strat["tire"].to_numpy() & g).sum() / (g & ~v1).sum()
    egal = libre.assign(
        tire=(np.random.default_rng([graine, 1]).random(len(m)) < pi3) & ~v1,
        pi=E.probabilite_union(m["pi1"].to_numpy(), pi3),
    )
    out["compléter au hasard, même répartition"] = union(egal, test, niveau1)
    out["compléter par strates"] = union(strat, test, niveau1)
    double = F.tirer(libre, facteur=2, graine=graine)
    out["compléter par strates, double"] = union(double, test, niveau1)
    neufs = (m["groupe"] == "hors plan").to_numpy()
    avec = F.tirer(libre, plan=F.PLAN | HORS_PLAN, graine=graine)
    out["strates + Gabaret et Pai"] = union(avec, test | neufs, niveau1 | neufs)

    # Points d'entraînement de Mataroni : trois extraits de 30 s déjà écoutés par point.
    lot, pi_lot = poids_lot1(m)
    mat = (m["campagne"] == "Mataroni 2026-01").to_numpy() & (m["groupe"] == J.TRAIN).to_numpy()
    positifs = np.unique(m.loc[lot & mat & y30, "point"])
    choisis = rng.permutation(positifs)[:N_DEPLACES]
    dep = lot & m["point"].isin(choisis).to_numpy()
    out["déplacer 8 points positifs"] = (
        v1 | dep,
        np.where(dep, pi_lot, m["pi1"]),
        np.where(dep, y30, y),
        0,
        niveau1 | mat,
    )
    auhasard = rng.choice(np.unique(m.loc[mat, "point"]), POINTS_AU_HASARD, replace=False)
    d2 = m["point"].isin(auhasard).to_numpy()
    large = libre.assign(groupe=np.where(d2, "niveau1", m["groupe"]))
    large["strate"] = np.where(
        d2, T.ranger(m["score"].to_numpy(), large["groupe"].to_numpy()), m["strate"]
    )
    t = F.tirer(large, graine=graine)
    out["strates + 14 points au hasard"] = union(t, test | d2, niveau1 | d2)
    out["validation croisée seule"] = (lot, pi_lot, y30, 0, (m["groupe"] == J.TRAIN).to_numpy())
    return out


def resumer(t: pd.DataFrame, cles: list[str]) -> pd.DataFrame:
    g = t.groupby(cles, sort=False)
    out = g.mean(numeric_only=True)
    for c in ("positifs", "points_positifs"):
        out[f"{c}_q10"], out[f"{c}_q90"] = g[c].quantile(0.1), g[c].quantile(0.9)
    out["ap_ecart_type"] = g["ap_ecart"].std()
    out["rappel_ecart_type"] = g["rappel_ecart"].std()
    for c in ("rappel_ecart", "ap_ecart"):
        out[f"{c}_erreur_type"] = g[c].sem()
    out["mondes"] = g.size()
    out["sans_positif"] = g["positifs"].agg(lambda s: float((s == 0).mean()))
    return out.reset_index()


def preparer_juges():
    """(enregistrements, coefficients, covariance, seuil de chaque détecteur jugé)."""
    cfg, con = J.ouvrir()
    m = preparer(con, cfg)
    b, cov = T.lire_calibration()
    p = T.chance(m["score"].to_numpy(), b)
    cible = (m["groupe"].isin(["niveau1", J.TRAIN])).to_numpy()  # 116 points d'écoute
    return m, b, cov, {e: seuil(m.loc[cible, e].to_numpy(), p[cible], RAPPEL_VISE) for e in JUGES}


def reel(m: pd.DataFrame) -> pd.DataFrame:
    """Les deux options sans nouvelle écoute, sur les vraies étiquettes : positifs, points d'écoute
    et intervalle du rappel. Détecteur : le score auxiliaire (hors point d'écoute pour le lot 1), au
    seuil qui trouve 80 % des extraits positifs du lot 1. C'est la largeur qui se lit."""
    lot, pi = poids_lot1(m)
    y, s = m["pos_extrait"].to_numpy(), m["score_extrait"].to_numpy()
    coupe = np.quantile(s[y], 1 - RAPPEL_VISE)
    lignes = []
    mataroni = (m["campagne"] == "Mataroni 2026-01").to_numpy()
    for nom, dans in (("lot 1, 2026", lot), ("lot 1, Mataroni de janvier", lot & mataroni)):
        r = E.rappel(y[dans], s[dans] >= coupe, pi[dans], m["point"].to_numpy(str)[dans])
        lignes.append(
            {
                "jeu": nom,
                "extraits": int(dans.sum()),
                "positifs": int(y[dans].sum()),
                "points_positifs": r.blocs,
                "rappel": r.valeur,
                "bas": r.bas,
                "haut": r.haut,
                "largeur": r.haut - r.bas,
            }
        )
    return pd.DataFrame(lignes)


def simuler(effet: float, repetitions: int) -> tuple[list, list, list]:
    """Tous les mondes d'une hypothèse sur l'effet du point d'écoute."""
    t0 = time.time()
    m, b, cov, seuils = preparer_juges()
    niveau1 = (m["groupe"] == "niveau1").to_numpy()
    point = m["point"].to_numpy(str)
    options, score, points = [], [], []
    rng = np.random.default_rng([GRAINE, int(10 * effet)])
    for rep in range(repetitions):
        y, y30 = monde(m, b, cov, effet, rng, extraits=True)
        juge = list(JUGES)[rep % 3]
        s = m[juge].to_numpy()
        det = s > seuils[juge]
        tir = tirages(m, y, y30, rng)
        for nom, (pris, pi, entendu, en_plus, pop) in tir.items():
            # Le rappel se lit sans RNRT, qui a son propre chiffre (les fausses alertes).
            lu = pris & (m["groupe"] != "niveau2").to_numpy()
            r = E.rappel(entendu[lu], det[lu], pi[lu], point[lu])
            pos = pris & entendu
            if not (y & pop).any():
                continue
            vrai = (y & det & pop).sum() / (y & pop).sum()
            ap_vrai = E.ap_ponderee(y[pop], s[pop], np.ones(pop.sum()))
            options.append(
                {
                    "effet_point": effet,
                    "option": nom,
                    "ecoutes_en_plus": en_plus,
                    "ecoutes_niveau1": int((pris & niveau1).sum()),
                    "heures": en_plus * F.MIN_PAR_ENREGISTREMENT / 60,
                    "points_representes": len(np.unique(point[pop])),
                    "positifs": int(pos.sum()),
                    "points_positifs": len(np.unique(point[pos])),
                    "positifs_rnrt": int((pos & ~lu).sum()),
                    "rappel_vrai": vrai,
                    "rappel_ecart": r.valeur - vrai,
                    "largeur": r.haut - r.bas,
                    "couvre": float(r.bas <= vrai <= r.haut),
                    # Des extraits de 30 s n'ont pas le score de l'enregistrement : pas d'AP.
                    "ap_ecart": np.nan
                    if nom in SUR_EXTRAITS
                    else E.ap_ponderee(entendu[lu], s[lu], pi[lu]) - ap_vrai,
                }
            )
        # Biais de choisir le test avec un détecteur, sur le niveau 1 : même nombre d'écoutes.
        i1 = np.flatnonzero(niveau1)
        vrai1 = (y & det)[i1].sum() / max(y[i1].sum(), 1)
        strat = F.tirer(m[niveau1], graine=int(rng.integers(2**31)))
        pris = i1[strat["tire"].to_numpy()]
        n = len(pris)
        uns = np.ones(n)
        tetes = {
            "meilleurs scores du détecteur jugé": i1[np.argsort(-s[i1])[:n]],
            "meilleurs scores du score auxiliaire": i1[np.argsort(-m["score"].to_numpy()[i1])[:n]],
        }
        lignes = {k: (i, uns) for k, i in tetes.items()}
        lignes["strates, sans les probabilités"] = (pris, uns)
        lignes["strates, avec les probabilités"] = (
            pris,
            strat["pi2"].to_numpy()[strat["tire"].to_numpy()],
        )
        for nom, (i, pi) in lignes.items():
            score.append(
                {
                    "effet_point": effet,
                    "tirage": nom,
                    "ecoutes": n,
                    "positifs": int(y[i].sum()),
                    "vrai": vrai1,
                    "estime": E.rapport((y & det)[i], y[i], pi),
                    "prevalence_vraie": y[i1].mean(),
                    "prevalence_estimee": E.rapport(y[i], np.ones(n), pi),
                }
            )
        # Biais de déplacer des points parce qu'ils sont positifs, à Mataroni (janvier).
        mat = (m["campagne"] == "Mataroni 2026-01").to_numpy()
        dep = tir["déplacer 8 points positifs"]
        ids = np.unique(point[dep[0] & (m["groupe"] == J.TRAIN).to_numpy()])
        d = np.isin(point, ids)
        points.append(
            {
                "effet_point": effet,
                "points_deplaces": len(ids),
                "prevalence_vraie": y[mat].mean(),
                "prevalence_points_deplaces": y[d].mean() if d.any() else np.nan,
                "rappel_vrai": (y & det)[mat].sum() / max(y[mat].sum(), 1),
                "rappel_points_deplaces": (y & det)[d].sum() / max(y[d].sum(), 1),
                "positifs_perdus": int((dep[2] & np.isin(point, ids) & dep[0]).sum()),
                "ap_vraie": E.ap_ponderee(y[mat], s[mat], np.ones(mat.sum())),
                "ap_points_deplaces": E.ap_ponderee(y[d], s[d], np.ones(d.sum()))
                if d.any()
                else np.nan,
            }
        )
    print(f"effet du point {effet:g} : {time.time() - t0:.0f} s", flush=True)
    return options, score, points


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--repetitions", type=int, default=300)
    args = ap.parse_args()
    r = reel(preparer_juges()[0])
    J.ecrire(r, "options_reel.csv")
    print(r.round(3).to_string(index=False), flush=True)
    # Une hypothèse par processus : deux graines indépendantes, même résultat qu'à la suite.
    with ProcessPoolExecutor(2) as ex:
        faits = list(ex.map(simuler, EFFETS_POINT, [args.repetitions] * len(EFFETS_POINT)))
    options, score, points = ([x for f in faits for x in f[i]] for i in range(3))
    o = resumer(pd.DataFrame(options), ["effet_point", "option"])
    J.ecrire(o, "options.csv")
    sc = pd.DataFrame(score)
    sc["ecart"] = sc["estime"] - sc["vrai"]
    J.ecrire(
        sc.groupby(["effet_point", "tirage"], sort=False).mean().reset_index(), "biais_score.csv"
    )
    J.ecrire(
        pd.DataFrame(points).groupby("effet_point", sort=False).mean().reset_index(),
        "biais_points.csv",
    )
    print(o.round(3).to_string())


if __name__ == "__main__":
    main()
