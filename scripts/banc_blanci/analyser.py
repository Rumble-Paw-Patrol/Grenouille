"""Étape 4 du banc : tableaux et figures de ce qui est déjà calculé, à tout moment.

    uv run --no-sync python scripts/banc_blanci/analyser.py                 (32 000 tirages, 6 min)
    uv run --no-sync python scripts/banc_blanci/analyser.py --tirages 2000  (coup d'œil)

Ne lit que le développement (lot1 + lot2). Les mesures et la règle de choix sont celles de
PROTOCOLE.md, écrites avant tout résultat. Sorties dans rapports/autonomie-noel/banc/analyse/ :
tableau.csv (une ligne par combinaison), forets.csv, campagnes.csv, comparaisons.csv,
optimisme.json, RESUME.md et figures/*.png.
"""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import banc as B
import banc_commun as C
import numpy as np
import pandas as pd

TIRAGES = 32_000  # Holm sur ≈ 78 comparaisons : dix fois le minimum 2M/α (PROTOCOLE.md)
REFERENCE = (C.ENCODEURS[0], "logistic")  # la tête en service : BirdNET 2.4, logistique
GRANDE_STATION = 20  # extraits à partir desquels les jours d'un point sont tirés aussi
PLANCHER = 0.5  # précision visée par le seuil dont on mesure le transfert
FORETS = ("continuum_kaw", "mataroni", "molokoi")
PAQUET = 2000
# Ordre de simplicité, fixé d'avance, pour départager les combinaisons indiscernables.
FAMILLES = ("similarité", "discriminante", "linéaire", "bayésienne", "arbres", "noyau", "réseau",
            "torch")  # fmt: skip


# --- Lecture --------------------------------------------------------------------------------------


def lire_resultat(t: B.Tache, sortie: Path) -> pd.DataFrame | None:
    chemin = B.chemin_resultat(t, sortie)
    return pd.read_parquet(chemin) if chemin.exists() else None


def table_extraits(sortie: Path) -> pd.DataFrame:
    """Vérité et lieu des extraits présents chez les trois encodeurs (index : extrait_id)."""
    tables = [
        C.extraits_de(pd.read_parquet(C.dossier_dev(e, sortie) / "fenetres.parquet"))
        for e in C.ENCODEURS
    ]
    communs = sorted(set.intersection(*(set(t.index) for t in tables)))
    ref = tables[0].loc[communs]
    for t in tables[1:]:
        if not t.loc[communs, "y"].equals(ref["y"]):
            raise ValueError("la vérité d'un extrait dépend de l'encodeur")
    return ref


def score_par_extrait(r: pd.DataFrame, e: pd.DataFrame) -> pd.DataFrame:
    """(extrait, tour) → score, le maximum des fenêtres ; extraits communs seulement."""
    s = r.groupby(["tour", "extrait_id"])["score"].max().reset_index()
    return s[s["extrait_id"].isin(e.index)]


def vecteur(r: pd.DataFrame, e: pd.DataFrame) -> np.ndarray:
    """Scores hors tour des extraits, dans l'ordre de `e` (plans où chacun est noté une fois)."""
    s = score_par_extrait(r, e)
    if s["extrait_id"].duplicated().any():
        raise ValueError("un extrait est noté par plusieurs tours : plan imbriqué ?")
    v = s.set_index("extrait_id")["score"].reindex(e.index)
    if v.isna().any():
        raise ValueError(f"{int(v.isna().sum())} extraits sans score")
    return v.to_numpy(dtype=float)


# --- Tirage avec remise ---------------------------------------------------------------------------


def poids_des_tirages(e: pd.DataFrame, n: int, seed: int = C.SEED) -> np.ndarray:
    """(n, extraits) : combien de fois chaque extrait est pris à chaque tirage.

    Dans chaque forêt, ses points d'écoute sont tirés avec remise. Une station de 2023 (au moins
    `GRANDE_STATION` extraits, un an d'écoute) est un point à elle seule : ses jours sont tirés
    avec remise en plus, sinon Molokoï (un seul point) n'aurait aucune incertitude."""
    rng = np.random.default_rng(seed)
    W = np.zeros((n, len(e)), dtype=np.uint8)
    foret, point = e["foret"].to_numpy(), e["point"].to_numpy()
    jour = e["jour"].to_numpy()
    for f in sorted(set(foret)):
        points = sorted(set(point[foret == f]))
        fois = rng.multinomial(len(points), np.full(len(points), 1 / len(points)), size=n)
        for j, p in enumerate(points):
            lignes = np.flatnonzero((foret == f) & (point == p))
            if len(lignes) < GRANDE_STATION:
                W[:, lignes] = fois[:, j, None]
                continue
            jours, code = np.unique(jour[lignes], return_inverse=True)
            tire = rng.multinomial(fois[:, j] * len(jours), np.full(len(jours), 1 / len(jours)))
            W[:, lignes] = tire[:, code]
    return W


def ap_par_foret(y: np.ndarray, s: np.ndarray, foret: np.ndarray, W: np.ndarray) -> np.ndarray:
    """(tirages, forêts) : AP de chaque forêt pour chaque ligne de poids."""
    out = np.full((len(W), len(FORETS)), np.nan)
    for j, f in enumerate(FORETS):
        ici = foret == f
        for a in range(0, len(W), PAQUET):
            out[a : a + PAQUET, j] = C.ap_ponderee(y[ici], s[ici], W[a : a + PAQUET][:, ici])
    return out


def intervalle(valeurs: np.ndarray) -> tuple[float, float, int]:
    v = valeurs[np.isfinite(valeurs)]
    if not len(v):
        return np.nan, np.nan, 0
    return (*np.quantile(v, [0.025, 0.975]).tolist(), len(v))


# --- Mesures d'une combinaison --------------------------------------------------------------------


def seuil_a_precision(y: np.ndarray, s: np.ndarray, plancher: float) -> float:
    from kit.evaluation.evaluate import recall_at_precision

    return recall_at_precision(y, s, plancher)[1]


def transfert(y: np.ndarray, s: np.ndarray, foret: np.ndarray) -> list[dict]:
    """Pour chaque forêt : rappel et précision avec le seuil réglé sur les deux autres (précision
    visée `PLANCHER`), rappel avec le meilleur seuil possible sur elle, et l'écart des deux."""
    lignes = []
    for f in FORETS:
        ici = foret == f
        seuil = seuil_a_precision(y[~ici], s[~ici], PLANCHER)
        meilleur = seuil_a_precision(y[ici], s[ici], PLANCHER)
        pos = y[ici] == 1
        signale = s[ici] >= seuil
        rappel = float(signale[pos].mean())
        ideal = float((s[ici] >= meilleur)[pos].mean())
        lignes.append({
            "foret": f, "rappel_seuil_transfere": rappel, "rappel_meilleur_seuil": ideal,
            "cout_du_transfert": ideal - rappel,
            "precision_seuil_transfere": float(pos[signale].mean()) if signale.any() else np.nan,
        })  # fmt: skip
    return lignes


def mesures_par_foret(y: np.ndarray, s: np.ndarray, foret: np.ndarray) -> pd.DataFrame:
    lignes = []
    for f, t in zip(FORETS, transfert(y, s, foret), strict=True):
        ici = foret == f
        lignes.append(t | {
            "extraits": int(ici.sum()), "positifs": int(y[ici].sum()),
            "hasard": float(y[ici].mean()), "ap": C.ap(y[ici], s[ici]),
            "rappel_5pc_fa": C.rappel_a_fausses_alertes(y[ici], s[ici], 0.05),
            "rappel_10pc_fa": C.rappel_a_fausses_alertes(y[ici], s[ici], 0.10),
            "precision_rappel_80": C.precision_au_rappel(y[ici], s[ici], 0.8),
        })  # fmt: skip
    return pd.DataFrame(lignes)


def ap_fenetres(r: pd.DataFrame, e: pd.DataFrame) -> float:
    """AP des fenêtres étiquetées, moyennée sur les forêts (complément : la fenêtre n'a pas la
    même durée d'un encodeur à l'autre, ce chiffre ne les compare pas)."""
    r = r[(r["y"] >= 0) & r["extrait_id"].isin(e.index)]
    foret = r["extrait_id"].map(e["foret"]).to_numpy()
    y, s = r["y"].to_numpy(), r["score"].to_numpy()
    vals = [C.ap(y[foret == f], s[foret == f]) for f in FORETS if (foret == f).any()]
    return float(np.mean(vals)) if len(vals) == len(FORETS) else np.nan


def ap_par_campagne(y: np.ndarray, s: np.ndarray, campagne: np.ndarray) -> pd.DataFrame:
    lignes = []
    for c in sorted(set(campagne)):
        ici = campagne == c
        n = int(y[ici].sum())
        lignes.append({"campagne": c, "extraits": int(ici.sum()), "positifs": n,
                       "jugee": n >= C.MIN_POSITIFS,
                       "ap": C.ap(y[ici], s[ici]) if n else np.nan})  # fmt: skip
    return pd.DataFrame(lignes)


# --- Optimisme du choix ---------------------------------------------------------------------------


def choix_croise(ap_forets: pd.DataFrame) -> dict:
    """Choix sur deux forêts, jugement sur la troisième. `ap_forets` : combinaisons × forêts, AP du
    plan principal. Limite : les modèles qui notent les deux forêts du choix ont vu la troisième
    à l'entraînement ; `choix_imbrique` n'a pas ce défaut."""
    gagnant = ap_forets.mean(axis=1).idxmax()
    choisis = {f: ap_forets.drop(columns=f).mean(axis=1).idxmax() for f in ap_forets}
    return {
        "gagnant": gagnant, "ap_affichee": float(ap_forets.mean(axis=1).max()),
        "ap_honnete": float(np.mean([ap_forets.at[c, f] for f, c in choisis.items()])),
        "choisis": choisis,
    }  # fmt: skip


def choix_imbrique(ap_forets: pd.DataFrame, ap_internes: dict[str, pd.DataFrame]) -> dict:
    """Validation imbriquée du choix : pour la forêt f, la combinaison est choisie sur des modèles
    qui n'ont jamais vu f (appris sur une des deux autres, notés sur l'autre ; `ap_internes[f]` :
    combinaisons × deux forêts), puis jugée sur f avec le modèle du plan principal."""
    choisis = {}
    for f, internes in ap_internes.items():
        choisis[f] = internes.mean(axis=1).idxmax()
    honnete = [ap_forets.at[c, f] for f, c in choisis.items()]
    return {"ap_affichee": float(ap_forets.mean(axis=1).max()),
            "ap_honnete": float(np.mean(honnete)), "choisis": choisis}  # fmt: skip


def choix_par_tirage(dans: np.ndarray, dehors: np.ndarray) -> dict:
    """Tirage avec remise des prédictions hors tour (« BBC-CV », Tsamardinos, Greasidou et
    Borboudakis 2018, Machine Learning 107, 1895-1922) : à chaque tirage, la combinaison est
    choisie sur les extraits tirés (`dans` : tirages × combinaisons) et jugée sur les extraits
    laissés dehors (`dehors`). Les modèles ne sont pas réappris."""
    ok = np.isfinite(dans).all(axis=1) & np.isfinite(dehors).all(axis=1)
    dans, dehors = dans[ok], dehors[ok]
    if not len(dans):
        return {"tirages_valides": 0}
    choisi = dans.argmax(axis=1)
    lignes = np.arange(len(dans))
    honnete, affiche = dehors[lignes, choisi], dans[lignes, choisi]
    frequence = np.bincount(choisi, minlength=dans.shape[1]) / len(dans)
    return {
        "tirages_valides": int(len(dans)), "ap_affichee": float(affiche.mean()),
        "ap_honnete": float(honnete.mean()), "optimisme": float((affiche - honnete).mean()),
        "intervalle_ap_honnete": np.quantile(honnete, [0.025, 0.975]).tolist(),
        "frequence_de_choix": frequence,
    }  # fmt: skip


def complexite(encodeur: str, tete: str, familles: dict[str, str]) -> tuple:
    """Rang de simplicité : moins d'encodeurs, pas d'adaptation au lieu, pas de régularisation
    ajoutée, puis la famille de la tête."""
    corps, _, adaptation = tete.partition("|")
    base = corps.split("+")[0]
    famille = familles.get(base.split(":")[0], "torch")
    return (len(B.composants(encodeur)), bool(adaptation), "+" in corps, FAMILLES.index(famille))


def retenir(table: pd.DataFrame, familles: dict[str, str]) -> str:
    """Règle du choix (PROTOCOLE.md) : parmi les combinaisons dont l'AP principale est à moins
    d'une erreur type de la meilleure, la plus simple ; à égalité, la meilleure AP."""
    m = table.loc[table["ap_foret"].idxmax()]
    proches = table[table["ap_foret"] >= m["ap_foret"] - m["erreur_type"]]
    cle = [
        (*complexite(e, t, familles), -a)
        for e, t, a in zip(proches["encodeur"], proches["tete"], proches["ap_foret"], strict=True)
    ]
    return proches.index[min(range(len(cle)), key=cle.__getitem__)]


# --- Tout ensemble --------------------------------------------------------------------------------


def analyser(sortie: Path, tirages: int = TIRAGES, taches: list[B.Tache] | None = None) -> dict:
    """Toutes les tables, pour ce qui est fini. Rend {nom : tableau ou dictionnaire}."""
    from kit.evaluation.evaluate import bootstrap_p, with_holm
    from kit.heads.registre import REGISTRY

    e = table_extraits(sortie)
    y, foret = e["y"].to_numpy(), e["foret"].to_numpy()
    campagne = e["campagne"].to_numpy()
    if set(foret) != set(FORETS):
        raise ValueError(f"forêts attendues {FORETS}, trouvées {sorted(set(foret))}")
    taches = B.taches() if taches is None else taches
    combos = sorted({(t.vague, t.encodeur, t.tete) for t in taches})
    W = poids_des_tirages(e, tirages)
    lignes, forets, campagnes, tirees, dehors, internes = [], [], [], {}, {}, {}
    for vague, enc, tete in combos:
        lus = {p: lire_resultat(B.Tache(vague, enc, tete, p), sortie) for p in C.PLANS}
        if lus["foret"] is None:
            continue
        nom = f"{enc} | {tete}"
        s = vecteur(lus["foret"], e)
        tab = mesures_par_foret(y, s, foret).assign(combinaison=nom)
        forets.append(tab)
        tire = ap_par_foret(y, s, foret, W).mean(axis=1)
        tirees[nom] = tire.astype(np.float32)
        dehors[nom] = ap_par_foret(y, s, foret, W == 0).mean(axis=1).astype(np.float32)
        bas, haut, valides = intervalle(tire)
        moyennes = ["ap", "hasard", "rappel_5pc_fa", "rappel_10pc_fa", "precision_rappel_80",
                    "rappel_seuil_transfere", "rappel_meilleur_seuil",
                    "cout_du_transfert"]  # fmt: skip
        ligne = {"combinaison": nom, "vague": vague, "encodeur": enc, "tete": tete}
        ligne |= tab[moyennes].mean().rename({"ap": "ap_foret"}).to_dict()
        ligne |= {"bas": bas, "haut": haut, "erreur_type": float(np.nanstd(tire, ddof=1)),
                  "tirages_valides": valides,
                  "ap_fenetres": ap_fenetres(lus["foret"], e)}  # fmt: skip
        if lus["campagne"] is not None:
            c = ap_par_campagne(y, vecteur(lus["campagne"], e), campagne).assign(combinaison=nom)
            campagnes.append(c)
            ligne["ap_campagne"] = c.loc[c["jugee"], "ap"].mean()
        if lus["point"] is not None:
            sp = vecteur(lus["point"], e)
            ligne["ap_point"] = np.mean([C.ap(y[foret == f], sp[foret == f]) for f in FORETS])
        if lus["imbrique"] is not None:
            r = score_par_extrait(lus["imbrique"], e)
            r = r.assign(y=r["extrait_id"].map(e["y"]), foret=r["extrait_id"].map(e["foret"]))
            for (tour, f), g in r.groupby(["tour", "foret"]):
                appris = tour.removeprefix("appris=")
                # appris sur `appris`, noté sur `f` : consulté pour choisir face à la troisième
                tiers = next(x for x in FORETS if x not in (appris, f))
                internes.setdefault(tiers, {}).setdefault(nom, {})[f] = C.ap(g["y"], g["score"])
        lignes.append(ligne)
    if not lignes:
        raise SystemExit("aucune combinaison finie sur le plan principal")
    table = pd.DataFrame(lignes).set_index("combinaison")
    table = table.sort_values("ap_foret", ascending=False)
    forets, noms = pd.concat(forets, ignore_index=True), list(tirees)
    ap_forets = forets.pivot(index="combinaison", columns="foret", values="ap")
    ap_forets.columns.name = None

    # Comparaisons appariées. Première vague : à la référence. Seconde : à la même tête sans
    # l'ajout (ou, pour plusieurs encodeurs, à la meilleure de leurs parts). Holm par famille.
    comparaisons = []
    for nom in noms:
        t = table.loc[nom]
        if t["vague"] == 1:
            bases = [f"{REFERENCE[0]} | {REFERENCE[1]}"]
        elif len(B.composants(t["encodeur"])) > 1:
            parts = [f"{x} | {t['tete']}" for x in B.composants(t["encodeur"])]
            parts = [x for x in parts if x in tirees]
            bases = sorted(parts, key=lambda x: -table.at[x, "ap_foret"])
        else:
            corps = t["tete"].split("|")[0]
            sans = corps if "|" in t["tete"] else corps.split("+")[0].split(":")[0]
            bases = [f"{t['encodeur']} | {sans}"]
        base = next((x for x in bases if x in tirees and x != nom), None)
        if base is None:
            continue
        d = tirees[nom].astype(float) - tirees[base].astype(float)
        bas, haut, n = intervalle(d)
        comparaisons.append({
            "vague": t["vague"], "combinaison": nom, "face_a": base,
            "ecart": t["ap_foret"] - table.at[base, "ap_foret"], "bas": bas, "haut": haut,
            "p": bootstrap_p(d) if n else np.nan, "tirages_valides": n,
        })  # fmt: skip
    comparaisons = pd.DataFrame(comparaisons)
    if len(comparaisons):
        comparaisons = pd.concat(
            [with_holm(g.reset_index(drop=True)) for _, g in comparaisons.groupby("vague")],
            ignore_index=True,
        )

    optimisme = {"combinaisons": len(table)}
    if len(table) > 1:
        optimisme["choix_croise"] = choix_croise(ap_forets)
        complet = {f: pd.DataFrame(v).T.dropna() for f, v in internes.items()}
        communs = set(ap_forets.index).intersection(*(set(v.index) for v in complet.values()))
        if len(complet) == len(FORETS) and len(communs) > 1:
            rangees = [n for n in noms if n in communs]
            optimisme["choix_imbrique"] = {"combinaisons": len(rangees)} | choix_imbrique(
                ap_forets.loc[rangees], {f: v.loc[rangees] for f, v in complet.items()}
            )
        r = choix_par_tirage(
            np.column_stack([tirees[n] for n in noms]), np.column_stack([dehors[n] for n in noms])
        )
        if "frequence_de_choix" in r:
            table["frequence_de_choix"] = pd.Series(r.pop("frequence_de_choix"), index=noms)
        optimisme["choix_par_tirage"] = r
    familles = {k: v.family for k, v in REGISTRY.items()}
    optimisme["retenue_par_la_regle"] = retenir(table, familles)
    return {
        "extraits": e, "table": table, "forets": forets,
        "campagnes": pd.concat(campagnes, ignore_index=True) if campagnes else pd.DataFrame(),
        "comparaisons": comparaisons, "optimisme": optimisme, "tirages": tirages,
        "attendues": len(combos),
    }  # fmt: skip


# --- Sorties --------------------------------------------------------------------------------------


def nommer(combinaison: str) -> str:
    for code, nom in C.NOMS.items():
        combinaison = combinaison.replace(code, nom)
    return combinaison


def fr(x, chiffres: int = 2) -> str:
    if x is None or (isinstance(x, float) and not np.isfinite(x)):
        return "—"
    return f"{x:.{chiffres}f}".replace(".", ",") if isinstance(x, float) else str(x)


def resume(a: dict) -> str:
    """RESUME.md : ce que les chiffres disent, avec la méthode et les limites."""
    e, t, o = a["extraits"], a["table"], a["optimisme"]
    lignes = [
        "# Banc encodeurs × têtes d'A. blanci : état des résultats", "",
        f"Écrit le {time.strftime('%d/%m/%Y à %H:%M')} par `scripts/banc_blanci/analyser.py` "
        f"(ne pas éditer). {len(t)} combinaisons finies sur {a['attendues']} prévues.", "",
        f"**Données** : {len(e)} extraits de 30 s de lot1 et lot2, dont {int(e['y'].sum())} "
        f"positifs sur {e.loc[e['y'] == 1, 'point'].nunique()} points d'écoute (dernière version "
        "de chaque écoute, intervalle encore valable, A. blanci sûr). test_v1 n'est pas lu.", "",
        "**Mesure principale** : précision moyenne (AP) par extrait, calculée dans chaque forêt "
        "écartée de l'entraînement, puis moyennée sur les trois forêts. Un score au hasard "
        f"donnerait {fr(float(t['hasard'].iloc[0]))}. Intervalle à 95 % : {a['tirages']} tirages "
        "avec remise des points d'écoute (et des jours dans les stations de 2023).", "",
        "**Limite** : trois forêts seulement, et une seule station à Molokoï. L'intervalle ne dit "
        "pas ce que donnerait une quatrième forêt.", "",
        "## Les vingt premières", "",
        "| Combinaison | AP moyenne | Intervalle | Rappel à 10 % de fausses alertes | Coût du "
        "transfert du seuil | AP par campagne | AP par point d'écoute |",
        "|---|---|---|---|---|---|---|",
    ]  # fmt: skip
    for nom, r in t.head(20).iterrows():
        lignes.append(
            f"| {nommer(nom).replace('|', '·')} | {fr(r['ap_foret'])} | [{fr(r['bas'])} ; "
            f"{fr(r['haut'])}] | {fr(r['rappel_10pc_fa'])} | {fr(r['cout_du_transfert'])} | "
            f"{fr(r.get('ap_campagne', np.nan))} | {fr(r.get('ap_point', np.nan))} |"
        )
    lignes += ["", "## Le meilleur parmi beaucoup : combien doit-il à la chance ?", ""]
    noms = {
        "choix_croise": "Choisi sur deux forêts, jugé sur la troisième",
        "choix_imbrique": "Validation imbriquée stricte (aucun modèle consulté n'a vu la forêt "
        "jugée)",
        "choix_par_tirage": "Tirage avec remise (choisi sur les extraits tirés, jugé sur les "
        "autres)",
    }
    for cle, texte in noms.items():
        r = o.get(cle)
        if r and "ap_honnete" in r:
            lignes.append(
                f"- {texte} : AP affichée {fr(r['ap_affichee'])}, AP honnête "
                f"{fr(r['ap_honnete'])}, optimisme {fr(r['ap_affichee'] - r['ap_honnete'])}."
            )
    lignes += [
        "",
        f"Combinaison retenue par la règle écrite d'avance (la plus simple à moins d'une erreur "
        f"type de la meilleure) : **{nommer(o['retenue_par_la_regle'])}**. Provisoire tant que "
        "toutes les combinaisons ne sont pas finies.",
        "", "## Écarts appariés", "",
    ]  # fmt: skip
    k = a["comparaisons"]
    for vague, g in k.groupby("vague") if len(k) else []:
        sig = g[g["significant_holm"]]
        face = "à la référence (BirdNET 2.4, logistique)" if vague == 1 else "à la même tête nue"
        lignes.append(
            f"- Vague {vague} : {len(g)} comparaisons {face}, {len(sig)} significatives après "
            f"correction de Holm (α = 0,05)"
            + (" : " + "; ".join(f"{nommer(r.combinaison)} ({fr(r.ecart)})"
                                 for r in sig.itertuples()) if len(sig) else "") + "."
        )  # fmt: skip
    return "\n".join(lignes) + "\n"


def figures(a: dict, dossier: Path) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    dossier.mkdir(parents=True, exist_ok=True)
    t = a["table"]
    couleurs = dict(zip(C.ENCODEURS, ("#0072B2", "#D55E00", "#009E73"), strict=True))
    haut = t.head(30).iloc[::-1]
    fig, ax = plt.subplots(figsize=(9, max(3.0, 0.27 * len(haut) + 1.6)))
    for i, (_, r) in enumerate(haut.iterrows()):
        c = couleurs.get(r["encodeur"], "#666666")
        ax.plot([r["bas"], r["haut"]], [i, i], color=c, lw=1.5)
        ax.plot(r["ap_foret"], i, "o", color=c, ms=5)
    ax.set_yticks(range(len(haut)), [nommer(n) for n in haut.index], fontsize=7)
    ax.axvline(float(t["hasard"].iloc[0]), color="#999999", ls="--", lw=1)
    ax.text(float(t["hasard"].iloc[0]), len(haut) - 0.3, " hasard", fontsize=7, color="#666666")
    ax.set_xlim(0, 1)
    ax.set_xlabel("AP par extrait, moyenne des trois forêts écartées (intervalle à 95 %)")
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    C.ecrire_atomique(dossier / "classement.png", lambda p: fig.savefig(p, dpi=150, format="png"))
    plt.close(fig)

    un = t[t["vague"] == 1].pivot(index="tete", columns="encodeur", values="ap_foret")
    un = un.reindex(columns=[x for x in C.ENCODEURS if x in un])
    un = un.loc[un.mean(axis=1).sort_values(ascending=False).index]
    fig, ax = plt.subplots(figsize=(5.5, max(3.0, 0.3 * len(un) + 1.4)))
    image = ax.imshow(un.to_numpy(), cmap="Blues", vmin=0, vmax=1, aspect="auto")
    ax.set_xticks(range(un.shape[1]), [C.NOMS[x] for x in un.columns], fontsize=8)
    ax.set_yticks(range(len(un)), un.index, fontsize=7)
    for (i, j), v in np.ndenumerate(un.to_numpy()):
        if np.isfinite(v):
            ax.text(j, i, fr(float(v)), ha="center", va="center", fontsize=7,
                    color="white" if v > 0.6 else "black")  # fmt: skip
    fig.colorbar(image, ax=ax, label="AP par extrait, moyenne des trois forêts")
    fig.tight_layout()
    C.ecrire_atomique(dossier / "encodeurs_tetes.png",
                      lambda p: fig.savefig(p, dpi=150, format="png"))  # fmt: skip
    plt.close(fig)


def ecrire(a: dict, dossier: Path) -> None:
    for nom in ("table", "forets", "campagnes", "comparaisons"):
        fichier = {"table": "tableau"}.get(nom, nom)
        C.ecrire_atomique(dossier / f"{fichier}.csv",
                          lambda t, d=a[nom], i=nom == "table": d.to_csv(t, index=i))  # fmt: skip
    C.ecrire_json(dossier / "optimisme.json", a["optimisme"])
    C.ecrire_atomique(dossier / "RESUME.md", lambda t: t.write_text(resume(a), encoding="utf-8"))
    figures(a, dossier / "figures")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--tirages", type=int, default=TIRAGES)
    ap.add_argument("--sortie", type=Path, default=C.SORTIE)
    args = ap.parse_args()
    t0 = time.time()
    a = analyser(args.sortie, args.tirages)
    ecrire(a, args.sortie / "analyse")
    print(json.dumps(a["optimisme"], indent=1, ensure_ascii=False, default=str))
    print(f"{len(a['table'])} combinaisons, {time.time() - t0:.0f} s : {args.sortie / 'analyse'}")


if __name__ == "__main__":
    main()
