"""Étape 5 : seuils, part retrouvée selon le niveau, niveau de moitié, coût de la nuit.

    uv run --no-sync python scripts/injection_fond_guyane/inj_analyser.py   (3 minutes environ)

Règles : PROTOCOLE.md. Intervalles : 1 000 tirages avec remise des blocs point × mois (fonds des
mélanges et fond de référence ensemble) et des unités des cibles (point ou séance). La savane n'a
que deux séances de tir : pas d'intervalle pour elle seule (`SANS_INTERVALLE`).

Sorties (rapports/swarm-janvier/injection/) : `courbes.csv`, `niveaux.csv`, `ecarts.csv`,
`nuit.csv`, `heures.csv`, `temoins.csv`, `points.csv`, `grand_fond.csv`, `debit_rare.csv`,
`concentration.csv`, `clips_entiers.csv`, `fond_par_heure.csv`, `fond_par_demi_heure.csv`,
`soleil.csv` (hauteur du soleil des enregistrements de 19 h), `aigus.csv`.
"""

from __future__ import annotations

import inj_commun as I
import numpy as np
import pandas as pd

TIRAGES = 1000
DEBITS = (1.0, 10.0)  # fausses alarmes par heure
METHODES = {"tirs": ("perch", "logistique", "double_fenetre"), "kwata": ("perch", "logistique")}
JEUX = {"tirs": I.JEUX_TIRS, "kwata": I.JEUX_KWATA}
SANS_INTERVALLE = ("savane",)


def charger_fond() -> tuple[pd.DataFrame, pd.DataFrame]:
    """(fenêtres du fond de référence avec tous leurs scores, fonds des mélanges)."""
    m = pd.read_parquet(I.SORTIE / "melanges.parquet")
    ref = pd.read_parquet(I.SORTIE / "reference.parquet")
    with np.load(I.SORTIE / "reference_stock.npz") as z:
        t = pd.DataFrame({k: z[k] for k in ("recording_id", "offset_s", "tir", "kwata")})
    t["rang"] = np.arange(len(t))
    lots = []
    for rid in ref["recording_id"]:
        with np.load(I.SORTIE / "audio" / f"{rid}.npz") as z:
            lots.append(
                pd.DataFrame({k: z[k] for k in z.files}).assign(
                    recording_id=rid, offset_s=lambda d: d.index * I.FENETRE_S
                )
            )
    t = t.merge(pd.concat(lots), on=["recording_id", "offset_s"], validate="one_to_one")
    debut = I.instant(ref["path"])
    ref["demi_heure"] = debut.dt.hour + debut.dt.minute / 60
    cols = ["recording_id", "bloc", "point", "heure", "demi_heure", "tranche"]
    return t.merge(ref[cols], on="recording_id"), m


def scores_du_fond(quoi: str, t: pd.DataFrame, tete: pd.DataFrame) -> dict:
    """{(méthode, jeu) : scores des fenêtres du fond}."""
    out = {}
    for jeu in JEUX[quoi]:
        out["perch", jeu] = t["tir" if quoi == "tirs" else "kwata"].to_numpy(float)
        out["double_fenetre", jeu] = t["double_fenetre"].to_numpy(float)
        s = tete[(tete["source"] == "fond") & (tete["tour"] == jeu)].set_index("rang")["score"]
        out["logistique", jeu] = s.loc[t["rang"]].to_numpy()
    return {k: v for k, v in out.items() if k[0] in METHODES[quoi]}


def scores_melanges(quoi: str, jeu: str, condition: str, tete: pd.DataFrame) -> dict:
    """{méthode : scores}, dans l'ordre du plan."""
    nom = f"{quoi}_{jeu}_{condition}"
    with np.load(I.SORTIE / "melanges" / f"{nom}.npz") as z:
        out = {
            "perch": z["tir"] if quoi == "tirs" else z["ateles"].max(axis=1),
            "double_fenetre": z["double_fenetre"],
            "borne": z["borne"],
        }
    tour = "belize" if jeu == "tous" else jeu
    s = tete[(tete["source"] == nom) & (tete["tour"] == tour)].sort_values("rang")
    return out | {"logistique": s["score"].to_numpy()}


def poids_tires(codes: np.ndarray, n: int, rng: np.random.Generator) -> np.ndarray:
    """(n + 1, unités) : la première ligne vaut 1 partout (la mesure), puis les tirages."""
    k = codes.max() + 1
    return np.vstack([np.ones(k), rng.multinomial(k, np.full(k, 1 / k), size=n)])


def parts(trouve: np.ndarray, w: np.ndarray) -> np.ndarray:
    """Part retrouvée pondérée, par tirage et par niveau. `trouve` : (tirages, niveaux, couples)."""
    total = w.sum(axis=1)
    with np.errstate(invalid="ignore"):
        return np.einsum("tnc,tc->tn", trouve, w) / total[:, None]


def bornes(v: np.ndarray, part: float = 0.95) -> tuple[float, float]:
    """Quantiles sans interpolation : des niveaux infinis (jamais atteints) restent possibles."""
    v = v[~np.isnan(v)]
    q = [(1 - part) / 2, (1 + part) / 2]
    return tuple(np.quantile(v, q, method="nearest").tolist()) if len(v) else (np.nan, np.nan)


def bornes_du_jeu(jeu: str, v: np.ndarray) -> tuple[float, float]:
    """Bornes des tirages (tout sauf la mesure, en tête) ; rien pour un jeu de deux séances."""
    return (np.nan, np.nan) if jeu in SANS_INTERVALLE else bornes(v[1:])


def unites_de_tirage(unite: pd.Series) -> pd.Series:
    """Les unités à tirer avec remise : en savane, les trois armes ont été tirées dans le même
    enregistrement, donc « seance/AR/proche » et « seance/shotgun/proche » n'en font qu'une."""
    return unite.str.replace(r"^seance/.+/", "seance/", regex=True)


def etudier(quoi: str, t: pd.DataFrame, m: pd.DataFrame, tables: dict) -> None:
    tete = pd.read_parquet(I.SORTIE / f"tete_{quoi}.parquet")
    plan = pd.read_parquet(I.SORTIE / f"plan_{quoi}.parquet")
    cibles = pd.read_parquet(I.SORTIE / f"cibles_{quoi}.parquet")
    fond = scores_du_fond(quoi, t, tete)
    rng = np.random.default_rng(I.GRAINE)
    blocs = pd.Index(sorted(set(t["bloc"]) | set(m["bloc"])))
    W = poids_tires(np.arange(len(blocs)), TIRAGES, rng)
    w_fond = W[:, blocs.get_indexer(t["bloc"])]
    w_cible, mel = {}, {}
    for jeu in JEUX[quoi]:
        g = plan[plan["jeu"] == jeu]
        codes = pd.factorize(unites_de_tirage(cibles["unite"]))[0][g["cible"]]
        codes = pd.factorize(codes)[0]
        w_cible[jeu] = poids_tires(codes, TIRAGES, rng)[:, codes]
        mel[jeu] = {str(v): scores_melanges(quoi, jeu, str(v), tete) for v in I.NIVEAUX}
    role, tranche = m["role"].to_numpy(), m["tranche"].to_numpy()
    point, bloc = m["point"].to_numpy(), blocs.get_indexer(m["bloc"])
    groupes = {"ecoute": role == "ecoute"}
    if quoi == "tirs":
        groupes |= {"nuit": role == "nuit", "midi": role == "midi"}
        minute = I.instant(m["path"]).dt.minute
        for x in (0, 30):  # paires dont le fond du soir commence à 19 h 00, puis à 19 h 30
            paires = m.loc[(m["role"] == "nuit") & (minute == x), "paire"]
            ici = m["paire"].isin(paires).to_numpy()
            groupes |= {f"{r} 19 h {x:02d}": ici & (role == r) for r in ("nuit", "midi")}
    groupes |= {f"tranche:{x}": groupes["ecoute"] & (tranche == x) for x in pd.unique(tranche)}
    groupes |= {f"point:{x}": groupes["ecoute"] & (point == x) for x in pd.unique(point)}

    moitie = {}
    for debit in DEBITS:
        for methode in METHODES[quoi]:
            S = {j: I.seuils(fond[methode, j], debit, w_fond) for j in JEUX[quoi]}
            for groupe, ici in groupes.items():
                par_jeu = {}
                for jeu in JEUX[quoi]:
                    g = plan[plan["jeu"] == jeu]
                    oui = ici[g["fond"]]
                    s = np.stack([mel[jeu][str(v)][methode][oui] for v in I.NIVEAUX])
                    w = (W[:, bloc[g["fond"]]] * w_cible[jeu])[:, oui]
                    par_jeu[jeu] = parts(s[None] > S[jeu][:, None, None], w)
                    for k, v in enumerate(I.NIVEAUX):
                        p = par_jeu[jeu][:, k]
                        tables["courbes"].append(
                            {
                                "cible": quoi,
                                "debit": debit,
                                "methode": methode,
                                "groupe": groupe,
                                "jeu": jeu,
                                "niveau": v,
                                "part": p[0],
                                "couples": int(oui.sum()),
                                **dict(zip(("bas", "haut"), bornes_du_jeu(jeu, p), strict=True)),
                            }
                        )
                moyenne = np.mean(list(par_jeu.values()), axis=0)
                for k, v in enumerate(I.NIVEAUX):
                    tables["courbes"].append(
                        {
                            "cible": quoi,
                            "debit": debit,
                            "methode": methode,
                            "groupe": groupe,
                            "jeu": "moyenne",
                            "niveau": v,
                            "part": moyenne[0, k],
                            "couples": int(oui.sum()),
                            **dict(zip(("bas", "haut"), bornes(moyenne[1:, k]), strict=True)),
                        }
                    )
                for jeu, p in (par_jeu | {"moyenne": moyenne}).items():
                    for but in (0.5, 0.9):
                        v = np.array([I.niveau_atteint(x, but) for x in p])
                        moitie[debit, methode, groupe, jeu, but] = v
                        tables["niveaux"].append(
                            {
                                "cible": quoi,
                                "debit": debit,
                                "methode": methode,
                                "groupe": groupe,
                                "jeu": jeu,
                                "part": but,
                                "niveau": v[0],
                                **dict(zip(("bas", "haut"), bornes_du_jeu(jeu, v), strict=True)),
                            }
                        )
            for jeu in JEUX[quoi]:
                for cond in (
                    "aucun",
                    "calme",
                    "seul",
                    *(["grave", "grave20"] if quoi == "tirs" else []),
                ):
                    s = scores_melanges(quoi, "tous" if cond == "aucun" else jeu, cond, tete)
                    if cond == "aucun" and methode == "logistique":
                        nom = f"{quoi}_tous_aucun"
                        ok = (tete["source"] == nom) & (tete["tour"] == jeu)
                        s["logistique"] = tete[ok].sort_values("rang")["score"].to_numpy()
                    tables["temoins"].append(
                        {
                            "cible": quoi,
                            "debit": debit,
                            "methode": methode,
                            "jeu": jeu,
                            "condition": cond,
                            "n": len(s[methode]),
                            "part": float(np.mean(s[methode] > S[jeu][0])),
                        }
                    )
            if quoi == "tirs" and debit == 1.0:
                for jeu in JEUX[quoi]:
                    au_dessus = fond[methode, jeu] > S[jeu][0]
                    for h, g in pd.Series(au_dessus).groupby(t["heure"].to_numpy()):
                        tables["heures"].append(
                            {
                                "methode": methode,
                                "jeu": jeu,
                                "heure": h,
                                "fenetres": len(g),
                                "alarmes": int(g.sum()),
                            }
                        )
    for (debit, methode, groupe, jeu, but), v in moitie.items():
        if methode != "perch" and groupe == "ecoute" and jeu == "moyenne":
            e = v - moitie[debit, "perch", groupe, jeu, but]
            a, b = bornes(e[1:], 0.975)
            tables["ecarts"].append(
                {
                    "cible": quoi,
                    "debit": debit,
                    "part": but,
                    "methode": methode,
                    "face_a": "perch",
                    "ecart": e[0],
                    "bas": a,
                    "haut": b,
                    "indetermines": float(np.isnan(e[1:]).mean()),
                }
            )
        if groupe.startswith("nuit"):
            e = v - moitie[debit, methode, groupe.replace("nuit", "midi"), jeu, but]
            a, b = bornes_du_jeu(jeu, e)
            tables["nuit"].append(
                {
                    "debit": debit,
                    "part": but,
                    "methode": methode,
                    "jeu": jeu,
                    "groupe": groupe,
                    "nuit": v[0],
                    "ecart": e[0],
                    "bas": a,
                    "haut": b,
                    "indetermines": float(np.isnan(e[1:]).mean()),
                }
            )
    for jeu in JEUX[quoi]:
        for v in I.NIVEAUX:
            tables["temoins"].append(
                {
                    "cible": quoi,
                    "jeu": jeu,
                    "condition": f"bornes à {v} dB",
                    "part": float(mel[jeu][str(v)]["borne"].mean()),
                }
            )


def niveau_des_heures(t: pd.DataFrame) -> pd.DataFrame:
    """Écart du niveau du fond à celui de midi (11 h à 14 h), par heure et par bande. Chaque
    enregistrement est d'abord comparé à la médiane de son bloc (même point, même mois : même
    réglage du micro), puis on prend la médiane par heure ; intervalle par tirage des blocs."""
    rng, lignes = np.random.default_rng(I.GRAINE), []
    for bande in ("fond_tir", "fond_cri", "fond_insectes"):
        r = t.groupby(["recording_id", "bloc", "point", "heure"])[bande].median().reset_index()
        r["e"] = r[bande] - r.groupby("bloc")[bande].transform("median")
        code, noms = pd.factorize(r["bloc"])
        rangs = [np.flatnonzero(code == k) for k in range(len(noms))]

        def ecarts(g: pd.DataFrame) -> pd.Series:
            return (
                g.groupby("heure")["e"].median() - g.loc[g["heure"].between(11, 13.5), "e"].median()
            )

        mesure = ecarts(r)
        tires = [
            ecarts(
                r.iloc[np.concatenate([rangs[k] for k in rng.integers(0, len(noms), len(noms))])]
            )
            for _ in range(TIRAGES)
        ]
        tires = pd.DataFrame(tires)[mesure.index]
        par_point = pd.DataFrame({p: ecarts(g) for p, g in r.groupby("point")})
        for h in mesure.index:
            bas, haut = bornes(tires[h].to_numpy())
            lignes.append(
                {
                    "bande": bande,
                    "heure": h,
                    "enregistrements": int((r["heure"] == h).sum()),
                    "ecart": mesure[h],
                    "bas": bas,
                    "haut": haut,
                    "point_min": par_point.loc[h].min(),
                    "point_max": par_point.loc[h].max(),
                }
            )
    return pd.DataFrame(lignes)


def soleil(m: pd.DataFrame) -> pd.DataFrame:
    """Hauteur du soleil au début des enregistrements de 19 h, mélanges et fond de référence."""
    ref = pd.read_parquet(I.SORTIE / "reference.parquet").assign(role="reference")
    t = pd.concat([m[m["role"] == "nuit"], ref[ref["heure"] == 19]], ignore_index=True)
    debut = I.instant(t["path"])
    return t[["recording_id", "role", "bloc"]].assign(
        minute=debut.dt.minute, soleil=I.hauteur_soleil(debut)
    )


def aigus() -> pd.DataFrame:
    """Part de l'énergie des tirs employés (au-dessus de 50 Hz) qui dépasse 1 000 Hz, par jeu."""
    c = pd.read_parquet(I.SORTIE / "cibles_tirs.parquet")
    pris = np.unique(pd.read_parquet(I.SORTIE / "plan_tirs.parquet")["cible"])
    with np.load(I.SORTIE / "cibles_tirs.npz") as z:
        x = z["x"][pris]
    f = np.fft.rfftfreq(x.shape[1], 1 / I.SR)
    e = np.array([np.abs(np.fft.rfft(y)) ** 2 for y in x])
    part = pd.Series(e[:, f > 1000].sum(axis=1) / e[:, f > 50].sum(axis=1))
    return part.groupby(c["jeu"].to_numpy()[pris]).describe().rename_axis("jeu").reset_index()


def concentration(t: pd.DataFrame) -> pd.DataFrame:
    """Combien d'enregistrements portent les fausses alarmes du fond de référence."""
    lignes = []
    for quoi, jeux in JEUX.items():
        tete = pd.read_parquet(I.SORTIE / f"tete_{quoi}.parquet")
        for (methode, jeu), s in scores_du_fond(quoi, t, tete).items():
            if methode != "logistique" and jeu != jeux[0]:
                continue  # même score pour tous les jeux
            for debit in DEBITS:
                s0 = I.seuil(s, debit)
                n = t.loc[s > s0, "recording_id"].value_counts()
                lignes.append(
                    {
                        "cible": quoi,
                        "methode": methode,
                        "jeu": jeu if methode == "logistique" else "tous",
                        "debit": debit,
                        "seuil": s0,
                        "alarmes": int(n.sum()),
                        "enregistrements": len(n),
                        "plus_charge": int(n.max()),
                    }
                )
    return pd.DataFrame(lignes)


def clips_entiers(t: pd.DataFrame) -> pd.DataFrame:
    """Part des tirs employés que la sortie de Perch retrouve dans leur clip d'origine, entier et
    sans notre fond, aux mêmes seuils (scores de l'étude `signal_tirs`)."""
    c = pd.read_parquet(I.SORTIE / "cibles_tirs.parquet")
    plan = pd.read_parquet(I.SORTIE / "plan_tirs.parquet")
    logit = pd.read_parquet(I.D.SORTIE / "logit.parquet").set_index("recording_id")["logit"]
    s = logit.loc[c["recording_id"].iloc[plan["cible"]]].to_numpy()
    return pd.DataFrame(
        {"debit": d, "jeu": j, "part": float((s[plan["jeu"] == j] > I.seuil(t["tir"], d)).mean())}
        for d in DEBITS
        for j in I.JEUX_TIRS
    )


def tous_les_scores(m: pd.DataFrame, t: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Sortie de Perch sur tout le fond admis : seuils à 1 et 0,1 fausse alarme par heure, et
    alarmes par point au seuil du fond de référence."""
    lg = pd.read_parquet(I.SORTIE / "logits_fond.parquet")
    lg = lg.merge(pd.read_parquet(I.SORTIE / "grand_fond.parquet"), on="recording_id")
    lg["ici"] = lg["point"].isin(m["point"].unique())
    lignes, points = [], []
    for quoi, col in (("tirs", "tir"), ("kwata", "kwata")):
        s1 = I.seuil(t[col], 1.0)
        for nom, g in (("les 3 points", lg[lg["ici"]]), ("les autres points", lg[~lg["ici"]])):
            for d in (1.0, 0.1):
                lignes.append(
                    {
                        "cible": quoi,
                        "fond": nom,
                        "debit": d,
                        "heures": len(g) / 720,
                        "points": g["point"].nunique(),
                        "seuil": I.seuil(g[col], d),
                        "seuil_reference": s1,
                    }
                )
        p = lg.assign(alarme=lg[col] > s1).groupby(["ici", "point"])["alarme"].agg(["size", "sum"])
        points.append(p.assign(cible=quoi, par_heure=p["sum"] / p["size"] * 720).reset_index())
    return pd.DataFrame(lignes), pd.concat(points)


def a_debit_rare(grand: pd.DataFrame) -> pd.DataFrame:
    """Part retrouvée par la sortie de Perch au seuil d'une fausse alarme toutes les dix heures, lu
    sur tous les scores des trois points des mélanges."""
    m, lignes = pd.read_parquet(I.SORTIE / "melanges.parquet"), []
    for quoi in ("tirs", "kwata"):
        ok = (grand["cible"] == quoi) & (grand["fond"] == "les 3 points") & (grand["debit"] == 0.1)
        s0 = float(grand.loc[ok, "seuil"].iloc[0])
        plan = pd.read_parquet(I.SORTIE / f"plan_{quoi}.parquet")
        for jeu in JEUX[quoi]:
            oui = (m["role"].to_numpy() == "ecoute")[plan.loc[plan["jeu"] == jeu, "fond"]]
            for v in I.NIVEAUX:
                with np.load(I.SORTIE / "melanges" / f"{quoi}_{jeu}_{v}.npz") as z:
                    s = z["tir"] if quoi == "tirs" else z["ateles"].max(axis=1)
                lignes.append(
                    {"cible": quoi, "jeu": jeu, "niveau": v, "part": float((s[oui] > s0).mean())}
                )
    return pd.DataFrame(lignes)


def main() -> None:
    t, m = charger_fond()
    print(
        f"fond de référence : {t['recording_id'].nunique()} enregistrements, "
        f"{len(t) / 720:.1f} h, {t['bloc'].nunique()} blocs"
    )
    noms = ("courbes", "niveaux", "ecarts", "nuit", "heures", "temoins")
    tables: dict = {k: [] for k in noms}
    for quoi in ("tirs", "kwata"):
        etudier(quoi, t, m, tables)
    for nom, lignes in tables.items():
        I.ecrire(I.SORTIE / f"{nom}.csv", pd.DataFrame(lignes))
    I.ecrire(I.SORTIE / "fond_par_heure.csv", niveau_des_heures(t))
    demi = niveau_des_heures(t.assign(heure=t["demi_heure"]))
    I.ecrire(I.SORTIE / "fond_par_demi_heure.csv", demi)
    I.ecrire(I.SORTIE / "soleil.csv", soleil(m))
    I.ecrire(I.SORTIE / "aigus.csv", aigus())
    I.ecrire(I.SORTIE / "concentration.csv", concentration(t))
    I.ecrire(I.SORTIE / "clips_entiers.csv", clips_entiers(t))
    grand, points = tous_les_scores(m, t)
    I.ecrire(I.SORTIE / "grand_fond.csv", grand)
    I.ecrire(I.SORTIE / "points.csv", points)
    I.ecrire(I.SORTIE / "debit_rare.csv", a_debit_rare(grand))


if __name__ == "__main__":
    main()
