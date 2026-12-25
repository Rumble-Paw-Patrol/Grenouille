"""Étape 3 des erreurs du détecteur : quelles causes accompagnent les erreurs ?

    uv run --no-sync python scripts/erreurs_detecteur/erreurs_etude.py       (une à deux minutes)

Protocole : PROTOCOLE.md. Lit seulement les tables des deux premières étapes. Positifs : dernière
version de chaque écoute, intervalle encore valable, A. blanci sûr.

Sorties (rapports/autonomie-noel/erreurs/) : `erreurs.parquet`, une ligne par extrait (scores,
seuils, erreurs, causes) ; tableaux sans aucun enregistrement : `campagnes.csv`, `causes.csv`,
`partage.csv`, `position.csv`, `descriptif.csv` (décidé après les résultats, sans test).
"""

from __future__ import annotations

import erreurs_donnees as E  # en premier : borne les fils, pose les chemins du dépôt

# isort: split
import banc_commun as C
import numpy as np
import pandas as pd

TIRAGES = 200_000  # avec 10 000, une p corrigée proche de 0,05 changeait de côté selon la graine
PAQUET = 10_000  # tirages traités ensemble, pour borner la mémoire
PRINCIPAL = 10  # fausses alertes tolérées pour 100 extraits négatifs
TOLERANCES = (5, 10, 20)
MIN_EXTRAITS = 5  # une cause présente, ou absente, dans moins d'extraits n'est pas testée
PICS = ((7, 9), (15, 17))  # heures locales
APPEL_S = 0.6  # un tracé plus court tient une seule note
COURTS = {"birdnet-bacpipe1.3.5": "birdnet", "perch_v2-bacpipe1.3.5": "perch"}
CAUSES = {
    "fausse_alerte": (
        "faux_ami", "contraste", "son_continu", "niveau", "eau", "insectes", "grenouilles",
        "oiseaux", "heure_de_pic", "lieu_habite",
    ),
    "chant_manque": (
        "chant_faible", "chant_couvert", "fond_fort", "peu_de_chant", "un_seul_appel", "choeur",
        "faux_ami", "autre_piste", "hors_pic", "qualite_c",
    ),
}  # fmt: skip


# --- Erreurs --------------------------------------------------------------------------------------


def seuil(negatifs: np.ndarray, pour_cent: float) -> float:
    """Le plus bas qui laisse au plus `pour_cent` % de ces scores strictement au-dessus."""
    s = np.sort(np.asarray(negatifs, dtype=float))[::-1]
    return float(s[min(int(np.floor(pour_cent * len(s) / 100 + 1e-9)), len(s) - 1)])


def erreurs_de(scores: pd.DataFrame, e: pd.DataFrame) -> pd.DataFrame:
    """Par extrait (index de `e`) : `score`, `rang` parmi les négatifs de sa campagne (0 à 1),
    puis `seuil_<t>` et `alerte_<t>` pour chaque tolérance. Le seuil d'une campagne ne lit que les
    scores internes des autres."""
    par = scores.groupby(["campagne", "role", "extrait_id"])["score"].max().reset_index()
    test = par[par["role"] == "test"].set_index("extrait_id")["score"]
    out = pd.DataFrame({"score": test.reindex(e.index)})
    for campagne, ici in e.groupby("campagne"):
        interne = par[(par["campagne"] == campagne) & (par["role"] != "test")]
        if set(interne["extrait_id"]) & set(ici.index):
            raise ValueError(f"{campagne} : le seuil verrait la campagne jugée")
        neg = interne[(e["y_extrait"].reindex(interne["extrait_id"]) == 0).to_numpy()]["score"]
        s = out.loc[ici.index, "score"]
        fond = np.sort(s[ici["y_extrait"] == 0].to_numpy())
        milieu = np.searchsorted(fond, s, "left") + np.searchsorted(fond, s, "right")
        out.loc[ici.index, "rang"] = milieu / (2 * len(fond))
        for t in TOLERANCES:
            out.loc[ici.index, f"seuil_{t}"] = seuil(neg, t)
            out.loc[ici.index, f"alerte_{t}"] = s > out.loc[ici.index, f"seuil_{t}"]
    return out


# --- Causes ---------------------------------------------------------------------------------------


def fort(x: pd.Series, part: float) -> pd.Series:
    """Vrai pour la part supérieure `part` des valeurs."""
    return x > x.quantile(1 - part)


def causes(e: pd.DataFrame, traces: pd.DataFrame) -> pd.DataFrame:
    """Colonnes booléennes `CAUSES`, préfixées par le type d'erreur, sur les seuls extraits que ce
    type concerne (<NA> ailleurs). Aucun score n'est lu."""
    pic = np.logical_or.reduce([(e["heure"] >= a) & (e["heure"] < b) for a, b in PICS])
    pic = pd.Series(pic, index=e.index)
    par_label = traces.groupby("label")["extrait_id"].agg(set)
    faux = pd.Series(e.index.isin(par_label.get("false_friend", set())), index=e.index)
    surs = traces[traces["label"].isin(C.SURS)]
    duree = (surs["fin"] - surs["debut"]).groupby(surs["extrait_id"]).sum().reindex(e.index)
    nombre = surs.groupby("extrait_id").size().reindex(e.index)
    habites = set(e.loc[e["y_extrait"] == 1, "point"])
    n, p = e[e["y_extrait"] == 0], e[e["y_extrait"] == 1]
    tables = {
        "fausse_alerte": pd.DataFrame({
            "faux_ami": faux[n.index],
            **{c: fort(n[c], 1 / 3) for c in ("contraste", "son_continu", "niveau", "eau",
                                              "insectes", "grenouilles", "oiseaux")},
            "heure_de_pic": pic[n.index],
            "lieu_habite": n["point"].isin(habites),
        }),
        "chant_manque": pd.DataFrame({
            "chant_faible": ~fort(p["relief_chant"], 1 / 2),
            "chant_couvert": ~fort(p["contraste_chant"], 1 / 2),
            "fond_fort": fort(p["niveau"], 1 / 2),
            "peu_de_chant": duree[p.index] <= 2,
            "un_seul_appel": (nombre[p.index] == 1) & (duree[p.index] <= APPEL_S),
            "choeur": p.index.isin(par_label.get("blanci_chorus", set())),
            "faux_ami": faux[p.index],
            "autre_piste": p["relief_autre_piste"] - p["relief_chant"] >= 3,
            "hors_pic": ~pic[p.index],
            "qualite_c": p.index.isin(set(surs.loc[surs["quality"] == "C", "extrait_id"])),
        }),
    }  # fmt: skip
    parts = [
        t[list(CAUSES[k])].astype("boolean").add_prefix(f"{k}|").reindex(e.index)
        for k, t in tables.items()
    ]
    return pd.concat(parts, axis=1)


# --- Mesure ---------------------------------------------------------------------------------------


def tirer(e: pd.DataFrame, n: int = TIRAGES, graine: int = C.SEED) -> np.ndarray:
    """Poids de `n` tirages avec remise (fonction du banc), une graine par paquet : `graine`,
    `graine` + 1, et ainsi de suite."""
    from analyser import poids_des_tirages

    return np.concatenate([
        poids_des_tirages(e, min(PAQUET, n - a), graine + k)
        for k, a in enumerate(range(0, n, PAQUET))
    ])  # fmt: skip


def difference(valeur: np.ndarray, cause: np.ndarray, strate: np.ndarray, W: np.ndarray):
    """Moyenne de `valeur` avec la cause moins sans elle, dans chaque strate, réunies par les poids
    de Mantel et Haenszel ; une valeur par ligne de `W` (tirages, extraits). nan si aucune strate
    n'a les deux groupes."""
    W = np.atleast_2d(W)
    if len(W) > PAQUET:
        lots = (W[a : a + PAQUET] for a in range(0, len(W), PAQUET))
        return np.concatenate([difference(valeur, cause, strate, w) for w in lots])
    W = W.astype(np.float32)
    valeur, cause = np.asarray(valeur, dtype=np.float32), np.asarray(cause, dtype=bool)
    haut, bas = np.zeros(len(W)), np.zeros(len(W))
    for s in sorted(set(strate)):
        a, b = (strate == s) & cause, (strate == s) & ~cause
        n1, n0 = W[:, a].sum(axis=1), W[:, b].sum(axis=1)
        total = np.maximum(n1 + n0, 1)
        haut += ((W[:, a] @ valeur[a]) * n0 - (W[:, b] @ valeur[b]) * n1) / total
        bas += n1 * n0 / total
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.where(bas > 0, haut / bas, np.nan)


def bilan(tirages: np.ndarray) -> tuple[float, float, float]:
    """(borne basse, borne haute à 95 %, p des deux côtés contre 0)."""
    t = tirages[np.isfinite(tirages)]
    if len(t) < 0.9 * len(tirages):
        return float("nan"), float("nan"), float("nan")
    p = 2 * (1 + min((t <= 0).sum(), (t >= 0).sum())) / (len(t) + 1)
    return *(float(q) for q in np.percentile(t, (2.5, 97.5))), min(1.0, float(p))


def p_exacte(erreur: np.ndarray, cause: np.ndarray, strate: np.ndarray) -> float:
    """p des deux côtés de `difference`, si la cause était répartie au hasard dans chaque strate.

    Le nombre d'erreurs avec la cause suit alors une loi hypergéométrique par strate ; la loi de
    leur somme se calcule sans tirage. Les extraits d'un même point d'écoute sont pris comme
    indépendants : la p est donc plutôt trop petite."""
    from scipy.stats import hypergeom

    erreur, cause = np.asarray(erreur, dtype=bool), np.asarray(cause, dtype=bool)
    loi, attendu = np.ones(1), 0.0
    for s in sorted(set(strate)):
        k = strate == s
        n, faux, avec = int(k.sum()), int(erreur[k].sum()), int(cause[k].sum())
        loi = np.convolve(loi, hypergeom.pmf(np.arange(min(faux, avec) + 1), n, faux, avec))
        attendu += faux * avec / n
    ecart = np.abs(np.arange(len(loi)) - attendu)
    return min(1.0, float(loi[ecart >= abs((erreur & cause).sum() - attendu) - 1e-9].sum()))


def tableau_causes(e: pd.DataFrame, W: np.ndarray) -> pd.DataFrame:
    """Une ligne par type d'erreur, encodeur, tolérance et cause ; Holm dans chaque groupe.

    Quand un des deux groupes n'a aucune erreur, ou que des erreurs, il ne varie pas d'un tirage à
    l'autre : l'intervalle serait trop étroit et p trop petite. L'intervalle est alors laissé vide
    et `p` est la p exacte (`methode` : « exact »). `p_exacte` est donnée partout, pour contrôle."""
    from kit.evaluation.evaluate import holm

    lignes = []
    for genre, noms in CAUSES.items():
        ici = (e["y_extrait"] == (1 if genre == "chant_manque" else 0)).to_numpy()
        d, w = e[ici], W[:, ici]
        strate = d["campagne"].to_numpy()
        for court in COURTS.values():
            for t in TOLERANCES:
                alerte = d[f"{court}_alerte_{t}"].to_numpy(dtype=bool)
                erreur = ~alerte if genre == "chant_manque" else alerte
                groupe = []
                for nom in noms:
                    c = d[f"{genre}|{nom}"].to_numpy(dtype=bool)
                    ligne = {
                        "erreur": genre, "encodeur": court, "tolerance": t, "cause": nom,
                        "avec": int(c.sum()), "erreurs_avec": int(erreur[c].sum()),
                        "sans": int((~c).sum()), "erreurs_sans": int(erreur[~c].sum()),
                        "difference": np.nan, "bas": np.nan, "haut": np.nan, "p": np.nan,
                        "difference_rang": np.nan, "methode": "", "p_exacte": np.nan,
                    }  # fmt: skip
                    if min(ligne["avec"], ligne["sans"]) >= MIN_EXTRAITS:
                        un = np.ones(len(d))
                        ligne["difference"] = float(difference(erreur, c, strate, un)[0])
                        rang = d[f"{court}_rang"].to_numpy()
                        ligne["difference_rang"] = float(difference(rang, c, strate, un)[0])
                        ligne["p_exacte"] = p_exacte(erreur, c, strate)
                        if any(erreur[g].all() or not erreur[g].any() for g in (c, ~c)):
                            ligne["methode"], ligne["p"] = "exact", ligne["p_exacte"]
                        else:
                            ligne["methode"] = "tirage"
                            ligne["bas"], ligne["haut"], ligne["p"] = bilan(
                                difference(erreur, c, strate, w)
                            )
                    groupe.append(ligne)
                corrigees = holm(np.array([x["p"] for x in groupe]))
                exactes = holm(np.array([x["p_exacte"] for x in groupe]))
                lignes += [
                    x | {"p_holm": q, "p_exacte_holm": r}
                    for x, q, r in zip(groupe, corrigees, exactes, strict=True)
                ]
    return pd.DataFrame(lignes)


def tableau_partage(e: pd.DataFrame, W: np.ndarray) -> pd.DataFrame:
    """Erreurs des deux encodeurs à la fois, et ce qu'on attendrait si elles tombaient
    indépendamment dans chaque campagne. Écart et intervalle par tirage avec remise."""
    lignes = []
    for genre in CAUSES:
        ici = (e["y_extrait"] == (1 if genre == "chant_manque" else 0)).to_numpy()
        d, w = e[ici], W[:, ici]
        for t in TOLERANCES:
            a, b = (
                d[f"{c}_alerte_{t}"].to_numpy(dtype=bool) ^ (genre == "chant_manque")
                for c in COURTS.values()
            )

            def exces(poids: np.ndarray, a=a, b=b, d=d) -> np.ndarray:
                out = np.zeros(len(poids))
                for s in sorted(set(d["campagne"])):
                    k = (d["campagne"] == s).to_numpy()
                    n = np.maximum(poids[:, k].sum(axis=1), 1)
                    na, nb = poids[:, k & a].sum(axis=1), poids[:, k & b].sum(axis=1)
                    out += poids[:, k & a & b].sum(axis=1) - na * nb / n
                return out

            ecart = float(exces(np.ones((1, len(d)), dtype=np.float32))[0])
            bas, haut, p = bilan(exces(w))
            lignes.append({
                "erreur": genre, "tolerance": t, "extraits": len(d),
                "birdnet": int(a.sum()), "perch": int(b.sum()), "les_deux": int((a & b).sum()),
                "attendu_par_hasard": int((a & b).sum()) - ecart, "ecart": ecart,
                "bas": bas, "haut": haut, "p": p,
            })  # fmt: skip
    return pd.DataFrame(lignes)


def tableau_campagnes(e: pd.DataFrame) -> pd.DataFrame:
    lignes = []
    for campagne, g in e.groupby("campagne"):
        n, p = g[g["y_extrait"] == 0], g[g["y_extrait"] == 1]
        ligne = {"campagne": campagne, "points": g["point"].nunique(), "negatifs": len(n),
                 "positifs": len(p), "points_positifs": p["point"].nunique()}  # fmt: skip
        for c in COURTS.values():
            for t in TOLERANCES:
                ligne[f"{c}_fausses_alertes_{t}"] = int(n[f"{c}_alerte_{t}"].sum())
                ligne[f"{c}_manques_{t}"] = int((~p[f"{c}_alerte_{t}"].astype(bool)).sum())
        lignes.append(ligne)
    return pd.DataFrame(lignes)


# --- Après coup : description, hors des causes testées --------------------------------------------

CROISEMENTS = (
    ("fausse_alerte", "faux_ami", "contraste"),
    ("chant_manque", "chant_faible", "peu_de_chant"),
    ("chant_manque", "chant_faible", "qualite_c"),
    ("chant_manque", "chant_faible", "choeur"),
)
TRANCHES = (5, 7, 9, 15, 17, 20)  # heures locales, bornes des tranches du plan d'écoute


def taux(genre: str, coupe: str, groupe: str, d: pd.DataFrame, w: np.ndarray) -> dict:
    """Erreurs d'un groupe d'extraits, par encodeur, et intervalle à 95 % de leur part."""
    ligne = {"erreur": genre, "coupe": coupe, "groupe": groupe, "extraits": len(d),
             "points": d["point"].nunique()}  # fmt: skip
    for c in COURTS.values():
        faux = d[f"{c}_alerte_{PRINCIPAL}"].to_numpy(dtype=bool) ^ (genre == "chant_manque")
        total = w.sum(axis=1)
        parts = np.where(total > 0, w[:, faux].sum(axis=1) / np.maximum(total, 1), np.nan)
        bas, haut, _ = bilan(parts)
        ligne |= {f"{c}": int(faux.sum()), f"{c}_bas": bas, f"{c}_haut": haut}
    return ligne


def tableau_descriptif(e: pd.DataFrame, W: np.ndarray) -> pd.DataFrame:
    """Erreurs par campagne, par tranche horaire et pour quelques causes croisées deux à deux."""
    lignes = []
    tranche = pd.cut(e["heure"], TRANCHES, right=False).map(
        lambda i: f"{i.left:.0f} h à {i.right:.0f} h"
    )
    for genre in CAUSES:
        ici = (e["y_extrait"] == (1 if genre == "chant_manque" else 0)).to_numpy()
        d, w, h = e[ici], W[:, ici], tranche[ici].astype(str)
        coupes = {"ensemble": pd.Series("tous", index=d.index), "campagne": d["campagne"],
                  "tranche": h}  # fmt: skip
        for g, a, b in CROISEMENTS:
            if g == genre:
                ca, cb = (d[f"{g}|{x}"].astype(bool) for x in (a, b))
                coupes[f"{a} x {b}"] = (
                    ca.map({True: a, False: f"sans {a}"})
                    + ", " + cb.map({True: b, False: f"sans {b}"})
                )  # fmt: skip
        for coupe, valeurs in coupes.items():
            for v in sorted(set(valeurs)):
                k = (valeurs == v).to_numpy()
                lignes.append(taux(genre, coupe, v, d[k], w[:, k]))
    return pd.DataFrame(lignes)


# --- Position dans la fenêtre ---------------------------------------------------------------------


def fenetres_a_un_appel(scores: pd.DataFrame, traces: pd.DataFrame) -> pd.DataFrame:
    """Fenêtres jugées qui contiennent en entier un tracé court d'A. blanci sûr et ne touchent
    aucun autre tracé sûr. `distance` : du milieu du tracé au milieu de la fenêtre, 0 au centre et
    1 au bord. `ecart` : score moins la moyenne de ces fenêtres dans l'extrait."""
    surs = traces[traces["label"].isin(C.SURS)]
    f = scores[scores["role"] == "test"].merge(surs, on="extrait_id")
    f["a"], f["b"] = f["offset_s"], f["offset_s"] + f["dur_s"]
    f = f[(f["fin"] > f["a"]) & (f["debut"] < f["b"])]
    f = f[f.groupby("window_id")["window_id"].transform("size") == 1]
    f = f[(f["debut"] >= f["a"]) & (f["fin"] <= f["b"]) & (f["fin"] - f["debut"] <= APPEL_S)]
    milieu = (f["debut"] + f["fin"]) / 2 - (f["a"] + f["b"]) / 2
    f = f.assign(distance=milieu.abs() / (f["dur_s"] / 2))
    f = f[f.groupby("extrait_id")["window_id"].transform("size") >= 2]
    centre = f.groupby("extrait_id")["score"].transform("mean")
    return f.assign(ecart=f["score"] - centre).reset_index(drop=True)


def tableau_position(f: pd.DataFrame, tirages: int = 2000) -> dict:
    """Corrélation de rang entre la distance et l'écart de score ; tirage avec remise des
    extraits."""
    from scipy.stats import spearmanr

    rho = float(spearmanr(f["distance"], f["ecart"]).statistic)
    lignes = list(f.groupby("extrait_id").indices.values())
    d, s = f["distance"].to_numpy(), f["ecart"].to_numpy()
    rng, vals = np.random.default_rng(C.SEED), []
    for _ in range(tirages):
        i = np.concatenate([lignes[k] for k in rng.integers(len(lignes), size=len(lignes))])
        vals.append(spearmanr(d[i], s[i]).statistic)
    bas, haut, p = bilan(np.array(vals))
    return {"fenetres": len(f), "extraits": len(lignes), "rho": rho, "bas": bas, "haut": haut,
            "p": p}  # fmt: skip


# --- Enchaînement ---------------------------------------------------------------------------------


def assembler() -> tuple[pd.DataFrame, pd.DataFrame, dict[str, pd.DataFrame]]:
    """(une ligne par extrait noté par les deux encodeurs, tracés, scores des fenêtres)."""
    e, traces = E.lire_tables()
    e = e.set_index("extrait_id").drop(columns="niveau")  # niveau du plan, pas du son
    scores = {c: pd.read_parquet(E.SORTIE / f"scores_{enc}.parquet") for enc, c in COURTS.items()}
    for nom in ("son", "logits"):
        t = pd.read_parquet(E.SORTIE / f"{nom}.parquet").set_index("extrait_id")
        e = e.join(t, how="left")
    notes = set.intersection(*(set(s["extrait_id"]) for s in scores.values()))
    e = e[e.index.isin(notes)].sort_index()
    if e[["contraste", "eau"]].isna().any().any():
        raise SystemExit("extraits sans mesure : finir erreurs_mesures.py")
    for c, s in scores.items():
        e = e.join(erreurs_de(s, e).add_prefix(f"{c}_"))
    return e.join(causes(e, traces)), traces, scores


def main() -> None:
    e, traces, scores = assembler()
    W = tirer(e)
    C.ecrire_atomique(E.SORTIE / "erreurs.parquet", lambda p: e.to_parquet(p))
    position = pd.DataFrame([
        {"encodeur": c} | tableau_position(fenetres_a_un_appel(s, traces))
        for c, s in scores.items()
    ])  # fmt: skip
    for nom, t in {
        "campagnes": tableau_campagnes(e), "causes": tableau_causes(e, W),
        "partage": tableau_partage(e, W), "position": position,
        "descriptif": tableau_descriptif(e, W),
    }.items():  # fmt: skip
        C.ecrire_atomique(E.SORTIE / f"{nom}.csv", lambda p, t=t: t.to_csv(p, index=False))
        vu = t[t["tolerance"] == PRINCIPAL] if "tolerance" in t else t
        print(f"\n{nom}\n{vu.round(3).to_string(index=False)}")


if __name__ == "__main__":
    main()
