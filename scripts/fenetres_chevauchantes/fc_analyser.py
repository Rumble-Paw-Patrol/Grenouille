"""Étape 2 : seuils, part retrouvée par chaque découpage, gains, coût (PROTOCOLE.md).

    uv run --no-sync python scripts/fenetres_chevauchantes/fc_analyser.py

Sorties (rapports/swarm-janvier/fenetres-chevauchantes/) : `positions.csv` (part retrouvée selon la
place dans la fenêtre), `parts.csv`, `gains.csv` (principal : `regle` = « passages »), `seuils.csv`,
`moitie.csv` (niveau où la moitié est retrouvée), `points.csv`, `controle.csv`. Les unités tirées
avec remise sont celles de l'étude d'injection : la savane ne compte que deux séances.
"""

from __future__ import annotations

import fc_commun as F
import fc_encoder as E
import inj_commun as I
import numpy as np
import pandas as pd
from inj_analyser import SANS_INTERVALLE, bornes, poids_tires, unites_de_tirage

TIRAGES = 1000
DEBITS = (10.0, 1.0)  # alarmes par heure ; le premier est le principal
RELUES = (0.05, 0.01, 0.02, 0.10, 0.20)  # part des fenêtres relues ; la première est la principale
SECONDE = f"seconde passe {RELUES[0]:.0%}"
RIEN = -np.inf


def fond_avec_voisines() -> tuple[pd.DataFrame, pd.DataFrame]:
    """(fenêtres du stock, avec les scores voisins connus ; contrôle du réencodage)."""
    t = E.stock_du_fond()
    lots = []
    for etape in ("fond", "fond_1s"):
        for f in sorted((F.SORTIE / etape).glob("*.npz")):
            with np.load(f) as z:
                lots.append(pd.DataFrame(dict(z)).assign(recording_id=f.stem))
    v = pd.concat(lots).drop_duplicates(["recording_id", "offset_s"])
    vus = v.set_index(["recording_id", "offset_s"])[["tir", "kwata"]]
    c = t.merge(v, on=["recording_id", "offset_s"], suffixes=("_stock", ""))
    for q in F.COLONNE.values():
        t[f"{q}-5.0"] = t.groupby("recording_id")[q].shift(1).fillna(RIEN)
        for e in (-4.0, -3.0, -2.5, -2.0, -1.0, 2.5):
            cle = pd.MultiIndex.from_arrays([t["recording_id"], t["offset_s"] + e])
            t[f"{q}{e:+}"] = vus[q].reindex(cle).to_numpy()
    return t, c


def alarmes(t: pd.DataFrame, quoi: str, relues: dict[str, float]) -> dict:
    """{découpage : (score, plus haut score des 5 s d'avant, poids, rang du bloc, plancher)}. Une
    fenêtre de la grille de 5 s en représente 5 ÷ pas ; la première de l'enregistrement, une."""
    q = F.COLONNE[quoi]
    s, cinq, premier = t[q].to_numpy(float), t[f"{q}-5.0"].to_numpy(float), t["offset_s"] == 0
    bloc, premier = t["code"].to_numpy(), premier.to_numpy()
    un = np.ones(len(t))

    def meilleures(n: int, ecarts: tuple) -> tuple[np.ndarray, float]:
        haut = t[q].nlargest(n).index.to_numpy()
        bon = t["offset_s"].to_numpy()
        for e in ecarts:
            manque = t[f"{q}{e:+}"].isna().to_numpy()[haut]
            dedans = (bon[haut] + e >= 0) & (bon[haut] + e <= 115)
            if (manque & dedans).any():
                raise SystemExit(f"{quoi} : des fenêtres voisines ({e:+} s) ne sont pas encodées")
        return haut, float(s[haut].min())

    out = {"bout à bout": (s, cinq, un, bloc, RIEN)}
    i, bas = meilleures(E.MEILLEURES[quoi], (-2.5, 2.5))
    avant = t[f"{q}-2.5"].fillna(RIEN).to_numpy()
    apres = t[f"{q}+2.5"].fillna(RIEN).to_numpy()
    w = np.where(premier, 1.0, 2.0)
    out["pas de 2,5 s"] = (s[i], np.maximum(cinq, avant)[i], w[i], bloc[i], bas)
    for nom, relire in relues.items():
        # la fenêtre comme fenêtre de la grille, puis comme fenêtre décalée
        avant_a = np.maximum(cinq, np.where(np.maximum(s, cinq) > relire, avant, RIEN))
        active = (np.maximum(avant, apres) > relire) & ~premier
        j = i[active[i]]
        out[nom] = (
            np.concatenate([s[i], s[j]]),
            np.concatenate([avant_a[i], np.maximum(cinq, avant)[j]]),
            np.ones(len(i) + len(j)),
            np.concatenate([bloc[i], bloc[j]]),
            bas,
        )
    i, bas = meilleures(E.MEILLEURES_1S[quoi], (-1.0, -2.0, -3.0, -4.0))
    a = np.maximum(cinq, t[[f"{q}-{e}.0" for e in (1, 2, 3, 4)]].fillna(RIEN).max(axis=1))
    w = np.where(premier, 1.0, 5.0)
    out["pas de 1 s"] = (s[i], a.to_numpy()[i], w[i], bloc[i], bas)
    return out


def part_relue(t: pd.DataFrame, q: str, relire: float) -> float:
    """Fenêtres décalées à encoder, en part des fenêtres de la grille."""
    haut = t[q].to_numpy() > relire
    meme = t["recording_id"].eq(t["recording_id"].shift(1)).to_numpy()
    return float((meme & (haut | np.roll(haut, 1))).sum() / len(t))


def scores(quoi: str) -> tuple[pd.DataFrame, np.ndarray, np.ndarray]:
    """(plan des couples encodés, scores (couples, niveaux, positions), mélanges bornés)."""
    plan, lots = pd.read_parquet(F.SORTIE / f"plan_{quoi}.parquet"), {}
    for f in sorted((F.SORTIE / quoi).glob("*.npz")):
        with np.load(f) as z:
            lots[int(f.stem)] = (z["s"], z["borne"])
    plan = plan[plan["fond"].isin(lots)].reset_index(drop=True)
    rang = plan.groupby("fond").cumcount()
    s = np.stack([lots[f][0][k] for f, k in zip(plan["fond"], rang, strict=True)])
    b = np.stack([lots[f][1][k] for f, k in zip(plan["fond"], rang, strict=True)])
    return plan, s.astype(float), b


def resume(v: np.ndarray, jeu: str = "tous") -> dict:
    """Valeur et intervalle à 95 %, sauf pour la savane seule (deux séances de tir)."""
    bas, haut = (np.nan, np.nan) if jeu in SANS_INTERVALLE else bornes(v[1:])
    return {"valeur": v[0], "bas": bas, "haut": haut}


def etudier(quoi: str, t: pd.DataFrame, blocs: pd.Index, W: np.ndarray, tables: dict) -> None:
    rng = np.random.default_rng(F.GRAINE)
    q, niveaux = F.COLONNE[quoi], F.NIVEAUX[quoi]
    plan, s, borne = scores(quoi)
    fonds = pd.read_parquet(F.SORTIE / "fonds.parquet")
    bloc = blocs.get_indexer(fonds["bloc"])[plan["fond"]]
    point = fonds["point"].to_numpy()[plan["fond"]]
    print(f"{quoi} : {len(plan)} couples, {plan['fond'].nunique()} fonds, {s.size} fenêtres")
    relues = {f"seconde passe {p:.0%}": I.seuil(t[q], p * 3600 / I.FENETRE_S) for p in RELUES}
    M = {"bout à bout": F.reponses(s, 5.0), "pas de 2,5 s": F.reponses(s, 2.5)}
    M |= {nom: F.reponses_seconde_passe(s, r) for nom, r in relues.items()}
    M |= {"pas de 1 s": F.reponses(s, 1.0)}
    cout = {"bout à bout": 1.0, "pas de 2,5 s": 47 / 24, "pas de 1 s": 116 / 24}
    cout |= {nom: 1 + part_relue(t, q, r) for nom, r in relues.items()}

    poids = {}
    for jeu in F.JEUX[quoi]:
        ici = np.flatnonzero(plan["jeu"] == jeu)
        codes = pd.factorize(unites_de_tirage(plan["unite"].iloc[ici]))[0]
        poids[jeu] = ici, W[:, bloc[ici]] * poids_tires(codes, TIRAGES, rng)[:, codes]

    def parts(m: np.ndarray, S: np.ndarray, garder=None) -> np.ndarray:
        """(tirages, jeux, niveaux) : part retrouvée, moyenne des départs de la grille."""
        out = []
        for ici, w in poids.values():
            w = w[: len(S)]
            if garder is not None:
                w, ici = w[:, garder[ici]], ici[garder[ici]]
            oui = np.stack([(m[ici] > u).mean(axis=-1) for u in S])
            out.append(np.einsum("tcn,tc->tn", oui, w) / w.sum(axis=1)[:, None])
        return np.stack(out, axis=1)

    heures = W @ (t.groupby("code").size().reindex(range(len(blocs)), fill_value=0) / 720)
    for regle in ("passages", "fenêtres"):
        for debit in DEBITS:
            S, P = {}, {}
            for nom, (sc, av, w, b, bas) in alarmes(t, quoi, relues).items():
                av = av if regle == "passages" else np.full(len(sc), RIEN)
                bas = bas if np.isfinite(bas) else float(np.sort(sc)[-2000])
                S[nom] = F.seuils_alarmes(sc, av, W[:, b] * w, debit * heures, bas)
                P[nom] = parts(M[nom], S[nom])
                tables["seuils"].append(
                    {
                        "cible": quoi,
                        "regle": regle,
                        "debit": debit,
                        "decoupage": nom,
                        "seuil": S[nom][0],
                        "au_plancher": float((S[nom] <= bas).mean()),
                        "fenetres_encodees": cout[nom],
                    }
                )
            base = P["bout à bout"]
            for nom, p in P.items():
                cle = {"cible": quoi, "regle": regle, "debit": debit, "decoupage": nom}
                moyen = p.mean(axis=1)
                for k, v in enumerate(niveaux):
                    tables["parts"].append(cle | {"niveau": v} | resume(moyen[:, k]))
                tables["parts"].append(cle | {"niveau": "tous"} | resume(moyen.mean(axis=1)))
                g = p - base
                meme = parts(M[nom], S["bout à bout"]) - base
                lignes = {("tous", "tous"): g.mean(axis=(1, 2))}
                lignes |= {("tous", v): g[:, :, k].mean(axis=1) for k, v in enumerate(niveaux)}
                lignes |= {(j, "tous"): g[:, k].mean(axis=1) for k, j in enumerate(poids)}
                lignes["tous", "même seuil"] = meme.mean(axis=(1, 2))
                for (jeu, v), x in lignes.items():
                    tables["gains"].append(cle | {"jeu": jeu, "niveau": v} | resume(x, jeu))
                if nom.startswith("seconde"):
                    plein = (P["pas de 2,5 s"] - base).mean(axis=(1, 2))
                    with np.errstate(divide="ignore", invalid="ignore"):
                        x = np.where(plein > 0, g.mean(axis=(1, 2)) / plein, np.nan)
                    ligne = {"jeu": "tous", "niveau": "part du gain gardée"}
                    tables["gains"].append(cle | ligne | resume(x))
                d = np.array([I.niveau_atteint(x, 0.5, niveaux) for x in moyen])
                tables["moitie"].append(cle | resume(d))
                if regle == "passages":
                    for x in np.unique(point):
                        un = parts(M[nom], S[nom][:1], point == x)
                        un_base = parts(M["bout à bout"], S["bout à bout"][:1], point == x)
                        tables["points"].append(
                            cle | {"point": x, "part": un.mean(), "gain": (un - un_base).mean()}
                        )
            if regle == "passages":
                u = S["bout à bout"][0]
                for k in range(s.shape[-1]):
                    place = F.positions(quoi, F.PAS_S / 2)[k]
                    for n, v in enumerate(niveaux):
                        x = [(s[ici, n, k] > u).mean() for ici, _ in poids.values()]
                        y = [np.median(s[ici, n, k]) for ici, _ in poids.values()]
                        tables["positions"].append(
                            {
                                "cible": quoi,
                                "debit": debit,
                                "niveau": v,
                                "place_s": place,
                                "part": np.mean(x),
                                "score_median": np.mean(y),
                            }
                        )
    for n, v in enumerate(niveaux):
        tables["controle"].append(
            {"cible": quoi, "quoi": f"mélanges bornés à {v} dB", "valeur": borne[:, n].mean()}
        )


def main() -> None:
    t, c = fond_avec_voisines()
    fonds = pd.read_parquet(F.SORTIE / "fonds.parquet")
    blocs = pd.Index(sorted(set(t["bloc"]) | set(fonds["bloc"])))
    t["code"] = blocs.get_indexer(t["bloc"])
    W = poids_tires(np.arange(len(blocs)), TIRAGES, np.random.default_rng(F.GRAINE + 1))
    noms = ("parts", "gains", "moitie", "seuils", "positions", "points", "controle")
    tables: dict = {k: [] for k in noms}
    for quoi, q in F.COLONNE.items():
        ecart = (c[q] - c[f"{q}_stock"]).abs().max()
        ligne = {"cible": quoi, "quoi": f"écart au stock, {len(c)} fenêtres", "valeur": ecart}
        tables["controle"].append(ligne)
        etudier(quoi, t, blocs, W, tables)
    for nom, lignes in tables.items():
        I.ecrire(F.SORTIE / f"{nom}.csv", pd.DataFrame(lignes))
    g = pd.DataFrame(tables["gains"])
    print(g[(g["jeu"] == "tous") & (g["regle"] == "passages")].round(3).to_string())


if __name__ == "__main__":
    main()
