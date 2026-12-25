"""Tableaux de l'étude : AP de chaque taille d'entraînement et écarts, avec leurs intervalles.

    uv run --no-sync python scripts/courbe_annotation/resumer_courbe.py

Mesure : AP des extraits de 30 s d'une campagne écartée, moyenne des tirages d'entraînement, puis
moyenne des campagnes jugées, chacune pour autant.

Deux intervalles à 95 % :

- `bas`, `haut` : tirage avec remise des campagnes jugées, puis des extraits dans chaque campagne
  tirée (positifs et négatifs à part). Avec 3 ou 4 campagnes, cet intervalle est trop étroit
  (Cameron, Gelbach et Miller 2008) ;
- `t_bas`, `t_haut` : loi de Student sur les valeurs des campagnes, 2 ou 3 degrés de liberté. Plus
  large, et plus honnête pour « une autre campagne ».

`points` et `lieux` : les mêmes tirages de points d'écoute, donc les mêmes têtes, sont jugés sur les
trois campagnes. Un tirage malchanceux les fait bouger ensemble, et l'écart entre campagnes ne le
montre pas. Les deux intervalles y ajoutent donc le hasard des tirages (`erreur_tirages`, son
erreur type) : voir `bilan`.

Ailleurs, les intervalles ne l'ajoutent pas. Pour `positifs` et `negatifs`, les tirages changent
avec la campagne écartée : l'écart entre campagnes contient déjà l'essentiel de leur hasard. Pour
`grille`, ce n'est vrai qu'en partie : la graine et l'ordre des campagnes étant les mêmes, une bonne
part des positifs tirés se retrouve d'une campagne écartée à l'autre. Une lecture `indice` y est
donc fragile ; le document donne les cas qui changent si ce hasard est ajouté.

Un écart est dit `net` si les deux intervalles excluent zéro ; `indice` si le premier seul
l'exclut et que toutes les campagnes vont dans le même sens ; sinon `non conclu`. Règle écrite avant
de voir les résultats. `chance_de_voir_5_points` : probabilité que l'intervalle de Student exclue
zéro si le vrai écart est de 5 points d'AP et si les campagnes diffèrent autant qu'ici (loi de
Student décentrée). `campagnes_pour_voir_5_points` : nombre de campagnes jugées pour que cette
probabilité atteigne 0,8. De même pour 2 points. « Net » demande aussi le premier intervalle : ces
chances sont donc des maximums, et l'écart type n'est estimé que sur 3 ou 4 valeurs. Vides pour
`points` et `lieux`, où ajouter des campagnes jugées ne réduit pas le hasard des tirages.

Écrit dans `resultats/` des agrégats seulement : aucun enregistrement, micro ni jour.
"""

from __future__ import annotations

import argparse

import calculer as K
import commun_courbe as C
import numpy as np
import pandas as pd
from scipy import stats

TIRAGES = 2000
CLES = ["experience", "k", "p", "n"]
MEMES_TETES = ("lieux", "points")  # une tête jugée sur plusieurs campagnes


def poids_extraits(y: np.ndarray, tirages: int, rng) -> np.ndarray:
    """Tirages avec remise des extraits d'une campagne, positifs et négatifs à part. La première
    ligne vaut 1 partout : c'est l'échantillon observé."""
    w = np.ones((tirages + 1, len(y)))
    for classe in (0, 1):
        i = np.flatnonzero(y == classe)
        w[1:, i] = rng.multinomial(len(i), np.full(len(i), 1 / len(i)), size=tirages)
    return w


def ap_par_entrainement(g: pd.DataFrame, poids: np.ndarray, y: pd.Series) -> dict:
    """{(experience, k, p, n, sources, rep) : AP observée puis AP de chaque tirage}."""
    large = g.pivot(index="extrait", columns=[*CLES, "sources", "rep"], values="score")
    large = large.loc[y.index]
    if large.isna().any().any():
        raise ValueError("un extrait n'a pas de score")
    v = large.to_numpy()
    return {
        cle: C.ap_ponderees(y.to_numpy(), v[:, i], poids).astype(np.float32)
        for i, cle in enumerate(large.columns)
    }


def bilan(par_campagne: dict[str, np.ndarray], rng, rng_tetes=None) -> dict:
    """Valeur et intervalles d'une mesure, d'après {campagne : observé puis tirages}.

    Avec `rng_tetes`, chaque campagne donne un tableau (répétitions × valeurs) et la répétition r
    est la même tête partout. Le tirage avec remise tire alors aussi les répétitions, les mêmes pour
    toutes les campagnes. Pour Student, la variance entre répétitions s'ajoute à celle entre
    campagnes, avec les degrés de liberté de Satterthwaite ; l'intervalle n'est jamais plus étroit
    que sans elle. La part propre à chaque couple campagne et répétition est comptée deux fois :
    c'est prudent."""
    m = np.stack(list(par_campagne.values()))
    if rng_tetes is None:
        m = m[:, None]
    n, reps, tirages = m.shape[0], m.shape[1], m.shape[2] - 1
    observe = m[:, :, 0].astype(float)
    vues = observe.mean(axis=1)
    qui = rng.integers(0, n, size=(tirages, n))
    lequel = rng.integers(0, tirages, size=(tirages, n))
    tires = m[:, :, 1:].transpose(0, 2, 1)[qui, lequel].mean(axis=1)  # tirages × répétitions
    if rng_tetes is not None:
        tires = tires * rng_tetes.multinomial(reps, np.full(reps, 1 / reps), size=tirages)
    bas, haut = np.quantile(tires.mean(axis=1), [0.025, 0.975])
    sd = vues.std(ddof=1) if n > 1 else np.nan
    detail = [f"{c} {100 * v:.1f}" for c, v in zip(par_campagne, vues, strict=True)]
    demi = stats.t.ppf(0.975, n - 1) * sd / np.sqrt(n) if n > 1 else np.nan
    erreur, hausses = np.nan, None
    if rng_tetes is not None:
        par_tete = observe.mean(axis=0)
        erreur, hausses = par_tete.std(ddof=1) / np.sqrt(reps), int((par_tete > 0).sum())
        if erreur > 0:
            v_c, v_t = sd**2 / n, erreur**2
            dl = (v_c + v_t) ** 2 / (v_c**2 / (n - 1) + v_t**2 / (reps - 1))
            demi = max(demi, stats.t.ppf(0.975, dl) * np.sqrt(v_c + v_t))
    return {
        "valeur": vues.mean(),
        "bas": bas,
        "haut": haut,
        "t_bas": vues.mean() - demi,
        "t_haut": vues.mean() + demi,
        "campagnes": n,
        "campagnes_en_hausse": int((vues > 0).sum()),
        "ecart_type": sd,
        "par_campagne": " ; ".join(detail),
        "erreur_tirages": erreur,
        "tirages_en_hausse": hausses,
    }


def chance_de_voir(ecart: float, ecart_type: float, n: int) -> float:
    """Puissance du test de Student bilatéral à 5 % sur `n` campagnes, pour un vrai `ecart` > 0.

    Conclure dans le mauvais sens ne compte pas ; scipy rend d'ailleurs NaN pour ce côté quand
    l'écart est grand."""
    seuil, centre = stats.t.ppf(0.975, n - 1), ecart / ecart_type * np.sqrt(n)
    chance = float(stats.nct.sf(seuil, n - 1, centre))
    if np.isnan(chance):
        raise ValueError("puissance non calculable")
    return chance


def campagnes_pour_voir(ecart: float, ecart_type: float) -> int:
    """Plus petit nombre de campagnes jugées qui voit `ecart` huit fois sur dix."""
    n = 2
    while chance_de_voir(ecart, ecart_type, n) < 0.8:
        n += 1
    return n


def lecture(b: dict) -> str:
    hors = b["bas"] > 0 or b["haut"] < 0
    if hors and (b["t_bas"] > 0 or b["t_haut"] < 0):
        return "net"
    if hors and b["campagnes_en_hausse"] in (0, b["campagnes"]):
        return "indice"
    return "non conclu"


def moyenne(ap: dict, filtre) -> np.ndarray | None:
    """Moyenne des entraînements retenus par `filtre(experience, k, p, n, sources)`."""
    v = [a for cle, a in ap.items() if filtre(*cle[:5])]
    return np.mean(v, axis=0) if v else None


def par_repetition(ap: dict, filtre) -> np.ndarray | None:
    """Comme `moyenne`, sans mélanger les répétitions : une ligne par répétition. Un entraînement
    unique (tous les points d'écoute) donne une seule ligne."""
    reps = sorted({cle[5] for cle in ap if filtre(*cle[:5])})
    if not reps:
        return None
    return np.stack([moyenne({c: a for c, a in ap.items() if c[5] == r}, filtre) for r in reps])


def contrastes() -> dict[str, tuple]:
    """{nom : (grand, petit)} : deux filtres d'entraînements, ou une fonction de `ap` pour ceux
    qui s'apparient source par source."""

    def f(exp, **voulu):
        return lambda e, k, p, n, s: (
            e == exp and all({"k": k, "p": p, "n": n}[c] == v for c, v in voulu.items())
        )

    return {
        "campagnes : 1 → 2 campagnes riches": (f("campagnes", k=2), f("campagnes", k=1)),
        "campagnes : 2 → 3 campagnes riches": (f("campagnes", k=3), f("campagnes", k=2)),
        "campagnes : 3 riches → les 6": (f("campagnes", k=6), f("campagnes", k=3)),
        "positifs : 10 → 20": (f("positifs", n=20), f("positifs", n=10)),
        "positifs : 20 → 40": (f("positifs", n=40), f("positifs", n=20)),
        "négatifs : 20 → 40": (f("negatifs", n=40), f("negatifs", n=20)),
        "négatifs : 40 → 80": (f("negatifs", n=80), f("negatifs", n=40)),
        "négatifs : 80 → 160": (f("negatifs", n=160), f("negatifs", n=80)),
        "grille : 5 → 10 positifs, même campagne": (f("grille", k=1, p=10), f("grille", k=1, p=5)),
        "grille : 5 → 5 + 5 dans une 2e campagne": (f("grille", k=2, p=5), f("grille", k=1, p=5)),
        "grille : 10 positifs, 2 campagnes contre 1": (
            f("grille", k=2, p=5),
            f("grille", k=1, p=10),
        ),
        "grille : 20 positifs, 2 campagnes contre 1": (vingt_ailleurs, vingt_ensemble),
        "points d'écoute : 2 → 4": (f("points", k=4), f("points", k=2)),
        "points d'écoute : 4 → 8": (f("points", k=8), f("points", k=4)),
        "points d'écoute : 8 → 16": (f("points", k=16), f("points", k=8)),
        "lieux : 6 points, 1 → 2 positifs par point": (f("lieux", k=6, p=2), f("lieux", k=6, p=1)),
        "lieux : 6 → 12 points, 1 positif par point": (f("lieux", k=12, p=1), f("lieux", k=6, p=1)),
        "lieux : 6 positifs, 6 points contre 3": (f("lieux", k=6, p=1), f("lieux", k=3, p=2)),
        "lieux : 12 positifs, 12 points contre 6": (f("lieux", k=12, p=1), f("lieux", k=6, p=2)),
        # Ajoutés après la relecture, en dernier : les tirages des lignes du dessus ne changent pas.
        "campagnes : 1 → 3 campagnes riches": (f("campagnes", k=3), f("campagnes", k=1)),
        "campagnes : 1 riche → les 6": (f("campagnes", k=6), f("campagnes", k=1)),
        "positifs : 20 → tous": (f("positifs", n=-1), f("positifs", n=20)),
        "négatifs : 80 → tous": (f("negatifs", n=-1), f("negatifs", n=80)),
    }


def _sources_a_vingt(ap: dict) -> list[str]:
    return sorted({c[4] for c in ap if c[0] == "grille" and c[2] == 20})


def vingt_ensemble(ap: dict) -> np.ndarray:
    """20 positifs dans une campagne, moyenne des campagnes qui en ont assez."""
    return moyenne(ap, lambda e, k, p, n, s: e == "grille" and p == 20)


def vingt_ailleurs(ap: dict) -> np.ndarray:
    """10 positifs dans chacune de ces mêmes campagnes et 10 dans une autre : même poids à chaque
    campagne source que dans `vingt_ensemble`."""
    return np.mean(
        [
            moyenne(
                ap,
                lambda e, k, p, n, s, x=x: (
                    e == "grille" and k == 2 and p == 10 and x in s.split("+")
                ),
            )
            for x in _sources_a_vingt(ap)
        ],
        axis=0,
    )


def valeur(ap: dict, quoi) -> np.ndarray | None:
    return quoi(ap) if quoi in (vingt_ailleurs, vingt_ensemble) else moyenne(ap, quoi)


def inachevees(t: pd.DataFrame) -> list[str]:
    """Expériences auxquelles il manque une campagne jugée (calcul arrêté avant la fin)."""
    vues = t.groupby("experience")["campagne"].unique()
    return [
        x
        for x in K.EXPERIENCES
        if set(C.JUGEES[1 if x in ("lieux", "points") else 0 :]) - set(vues.get(x, []))
    ]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--repetitions", type=int, default=10)
    parser.add_argument("--tirages", type=int, default=TIRAGES)
    a = parser.parse_args()
    fichiers = sorted((C.SORTIES / "parties").glob(f"*_r{a.repetitions}_*.parquet"))
    tout = pd.concat([pd.read_parquet(p) for p in fichiers], ignore_index=True)
    courbes, ecarts = [], []
    for (cle, c_reg), t in tout.groupby(["encodeur", "C"]):
        if manque := inachevees(t):
            print(f"{cle}, C = {c_reg:g} : calcul inachevé, laissé de côté ({', '.join(manque)})")
            continue
        rng = np.random.default_rng(C.GRAINE)
        rng_tetes = np.random.default_rng([C.GRAINE, 1])  # à part : le reste ne change pas
        ap = {}
        for campagne in C.JUGEES:
            g = t[t["campagne"] == campagne]
            y = g.drop_duplicates("extrait").set_index("extrait")["y"].sort_index()
            ap[campagne] = ap_par_entrainement(g, poids_extraits(y.to_numpy(), a.tirages, rng), y)
        base = {"encodeur": C.NOMS[cle], "C": c_reg}
        tailles = t.groupby([*CLES, "campagne"])[["appris_pos", "appris_neg", "appris_points"]]
        tailles = tailles.mean().groupby(CLES).mean()
        for config, taille in tailles.iterrows():
            par, tirs = {}, []
            for c, v in ap.items():
                choisis = [x for k, x in v.items() if k[:4] == config]
                if choisis:
                    par[c] = np.stack(choisis)
                    tirs.append(np.std([x[0] for x in choisis]))
            memes = config[0] in MEMES_TETES and len(next(iter(par.values()))) > 1
            if not memes:
                par = {c: x.mean(axis=0) for c, x in par.items()}
            b = bilan(par, rng, rng_tetes if memes else None)
            del b["campagnes_en_hausse"], b["tirages_en_hausse"]
            ligne = base | dict(zip(CLES, config, strict=True)) | taille.to_dict() | b
            courbes.append(ligne | {"ecart_type_entre_tirages": np.mean(tirs)})
        for nom, (grand, petit) in contrastes().items():
            par, memes = {}, nom.startswith(("lieux", "points"))
            lire = par_repetition if memes else valeur
            for c, v in ap.items():
                x, z = lire(v, grand), lire(v, petit)
                if x is not None and z is not None:
                    par[c] = x - z
            if not par:
                continue
            b = bilan(par, rng, rng_tetes if memes else None)
            sd = b["ecart_type"]
            if not memes:
                for x in (2, 5):
                    b[f"chance_de_voir_{x}_points"] = chance_de_voir(x / 100, sd, b["campagnes"])
                for x in (2, 5):
                    b[f"campagnes_pour_voir_{x}_points"] = campagnes_pour_voir(x / 100, sd)
            ecarts.append(base | {"ecart": nom, "lecture": lecture(b)} | b)
    C.RESULTATS.mkdir(parents=True, exist_ok=True)
    for nom, table in (("courbes", courbes), ("ecarts", ecarts)):
        pd.DataFrame(table).to_csv(
            C.RESULTATS / f"{nom}.csv", index=False, float_format="%.4g", lineterminator="\n"
        )
    effectifs()
    sources(tout)


def sources(tout: pd.DataFrame) -> None:
    """AP selon la seule campagne apprise, à effectif égal (10 positifs, 24 négatifs)."""
    g = tout[(tout["experience"] == "grille") & (tout["k"] == 1) & (tout["p"] == 10)]
    un = np.ones((1, 1))
    lignes = [
        dict(zip(("encodeur", "C", "apprise", "jugee"), cle, strict=True))
        | {
            "ap": np.mean(
                [
                    C.ap_ponderees(r["y"].to_numpy(), r["score"].to_numpy(), un.repeat(len(r), 1))
                    for _, r in t.groupby("rep")
                ]
            )
        }
        for cle, t in g.groupby(["encodeur", "C", "sources", "campagne"])
    ]
    t = pd.DataFrame(lignes).replace({"encodeur": C.NOMS})
    t.to_csv(C.RESULTATS / "sources.csv", index=False, float_format="%.3g", lineterminator="\n")


def effectifs() -> None:
    """Effectifs appris et jugés par campagne (`resultats/effectifs.csv`)."""
    e = C.extraits(C.preparer("birdnet")[0])
    t = e.groupby("campagne").agg(
        extraits=("extrait", "size"),
        positifs=("pos", "sum"),
        douteux=("douteux", "sum"),
        points=("lieu", "nunique"),
    )
    t["points_positifs"] = e[e["pos"] == 1].groupby("campagne")["lieu"].nunique()
    t = t.fillna({"points_positifs": 0}).astype(int).reset_index()
    t["jugee"] = np.where(t["campagne"].isin(C.JUGEES), "oui", "non")
    t.to_csv(C.RESULTATS / "effectifs.csv", index=False, lineterminator="\n")


if __name__ == "__main__":
    main()
