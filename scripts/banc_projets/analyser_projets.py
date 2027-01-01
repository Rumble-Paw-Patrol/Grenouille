"""Étape 3 du banc des projets : tableaux de ce qui est déjà calculé, à tout moment.

    uv run --no-sync python scripts/banc_projets/analyser_projets.py --projet Gunshot
    uv run --no-sync python scripts/banc_projets/analyser_projets.py --projet Gunshot --tirages 2000

Mesures, comparaisons et règle du choix : PROTOCOLE.md, écrit avant tout résultat de ce banc.
Sorties dans rapports/swarm-janvier/banc-projets/<Projet>/analyse/ : tableau.csv (une ligne par
combinaison), jeux.csv (par jeu), comparaisons.csv, optimisme.json et RESUME.md.
"""

from __future__ import annotations

import argparse
import importlib.util
import time
from dataclasses import dataclass
from pathlib import Path

import banc_projets as R
import numpy as np
import pandas as pd
import projets as P

B, C = P.B, P.C

TIRAGES = 32_000  # Holm sur 79 comparaisons : dix fois le minimum 2M/α
MIN_POINTS = 5  # sous ce nombre de points dans une strate, on tire ses fichiers
PERMUTATIONS = 200  # niveau du hasard
MARQUE = 0.9  # AUC d'un indice (durée, fréquence d'échantillonnage) qui « marque » un jeu
PAQUET = 1000
FAMILLES = ("sans entraînement", "similarité", "discriminante", "linéaire", "bayésienne", "arbres",
            "noyau", "réseau", "torch")  # fmt: skip
LOGITS = "logits:perch"


def _outils_blanci():
    """`analyser.py` du banc d'A. blanci, sous un nom à lui : ses fonctions de choix servent ici
    telles quelles."""
    chemin = P.ROOT / "scripts" / "banc_blanci" / "analyser.py"
    spec = importlib.util.spec_from_file_location("banc_blanci_analyser", chemin)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


A = _outils_blanci()


# --- Tirage avec remise ---------------------------------------------------------------------------


@dataclass
class Tirages:
    """`fois[t, u]` : combien de fois l'unité u est prise au tirage t ; `unite[i]` : l'unité du
    fichier i. Les mêmes tirages servent à toutes les combinaisons : écarts appariés."""

    fois: np.ndarray
    unite: np.ndarray


def negatifs_un_a_un(e: pd.DataFrame) -> list[str]:
    """Jeux dont tous les négatifs tiennent sur moins de `MIN_POINTS` points, que ces points aient
    aussi des positifs (hardrain-java, vietnam, albufera) ou non (hardrain-bresil)."""
    n = e[e["y"] == 0].groupby("jeu")["point"].nunique()
    return sorted(n.index[n < MIN_POINTS])


def tirer(e: pd.DataFrame, n: int, seed: int = P.SEED) -> Tirages:
    """Dans chaque jeu, les points d'écoute sont tirés avec remise, ceux qui ont des positifs à
    part de ceux qui n'en ont pas. Les négatifs d'un jeu de `negatifs_un_a_un` forment une strate
    à eux, même sur un point qui a aussi des positifs : sinon un tirage sur trois de hardrain-java
    n'en aurait aucun. Une strate de moins de `MIN_POINTS` points : ses fichiers sont tirés un à
    un, ce qui donne un intervalle trop étroit, à dire."""
    rng = np.random.default_rng(seed)
    positif = e.groupby("point")["y"].transform("max").astype(str)
    a_part = (e["y"] == 0) & e["jeu"].isin(negatifs_un_a_un(e))
    strate = (e["jeu"] + "|" + positif.mask(a_part, "negatifs")).to_numpy()
    point, rec = e["point"].to_numpy(), e.index.to_numpy()
    unite = np.empty(len(e), dtype=int)
    fois, debut = [], 0
    for s in sorted(set(strate)):
        ici = np.flatnonzero(strate == s)
        noms = point[ici] if len(set(point[ici])) >= MIN_POINTS else rec[ici]
        uniques, code = np.unique(noms, return_inverse=True)
        k = len(uniques)
        unite[ici] = debut + code
        fois.append(rng.multinomial(k, np.full(k, 1 / k), size=n).astype(np.uint8))
        debut += k
    return Tirages(np.hstack(fois), unite)


def _ap_par_unite(y: np.ndarray, s: np.ndarray, unite: np.ndarray, W: np.ndarray) -> np.ndarray:
    """Comme `banc_commun.ap_ponderee` (ex æquo pris ensemble), avec `W[t, u]` le poids d'une
    unité entière. L'AP ne change qu'aux scores des positifs : il suffit de compter, pour chaque
    unité, ses fichiers au-dessus de chacun d'eux. Entiers sous 2^24 : exacts en 32 bits."""
    seuils, rang = np.unique(-s[y == 1], return_inverse=True)  # du plus haut au plus bas
    k, n = len(seuils), W.shape[1]
    vrais = np.zeros((n, k), dtype=np.float32)
    np.add.at(vrais, (unite[y == 1], rang), 1)
    tous = np.zeros((n, k + 1), dtype=np.float32)
    np.add.at(tous, (unite, np.searchsorted(seuils, -s)), 1)
    tous = np.cumsum(tous, axis=1)  # dernière colonne : tous les fichiers de l'unité
    W = W.astype(np.float32)
    gain, total = (W @ vrais).astype(float), (W @ tous).astype(float)
    cumul = np.cumsum(gain, axis=1)
    positifs = cumul[:, -1]
    with np.errstate(invalid="ignore", divide="ignore"):
        ap = np.where(total[:, :-1] > 0, cumul / total[:, :-1], 0.0) * gain / positifs[:, None]
    return np.where((positifs > 0) & (total[:, -1] > positifs), ap.sum(axis=1), np.nan)


def ap_tirees(
    y: np.ndarray, s: np.ndarray, jeu: np.ndarray, jeux: list[str], t: Tirages,
    dehors: bool = False,
) -> np.ndarray:  # fmt: skip
    """(tirages, jeux) : AP de chaque jeu à chaque tirage ; `dehors` : sur les fichiers que le
    tirage a laissés."""
    out = np.full((len(t.fois), len(jeux)), np.nan)
    for j, nom in enumerate(jeux):
        ici = jeu == nom
        unites, code = np.unique(t.unite[ici], return_inverse=True)
        for a in range(0, len(t.fois), PAQUET):
            W = t.fois[a : a + PAQUET][:, unites]
            out[a : a + PAQUET, j] = _ap_par_unite(y[ici], s[ici], code, W == 0 if dehors else W)
    return out


def par_source(valeurs: np.ndarray, jeux: list[str]) -> tuple[np.ndarray, list[str]]:
    """Moyenne des jeux d'une même publication ; dernier axe de `valeurs` : les jeux."""
    src = np.array([P.source_de(j) for j in jeux])
    noms = sorted(set(src))
    return np.stack([valeurs[..., src == s].mean(axis=-1) for s in noms], axis=-1), noms


def principale(valeurs: np.ndarray, jeux: list[str]) -> np.ndarray:
    """La mesure du protocole : moyenne des publications, à poids égal."""
    return par_source(valeurs, jeux)[0].mean(axis=-1)


# --- Témoins --------------------------------------------------------------------------------------


def hasard(
    projet: str, encodeur: str, e: pd.DataFrame, jeux: list[str], sortie: Path
) -> np.ndarray:
    """AP par jeu d'un score tiré au hasard par fenêtre, puis le maximum par fichier : un fichier
    long a plus de chances d'avoir un score haut, ce que la part de positifs ne dit pas."""
    f = pd.read_parquet(
        P.dossier_donnees(projet, encodeur, sortie) / "fenetres.parquet", columns=["recording_id"]
    )
    n = f["recording_id"].value_counts().reindex(e.index).to_numpy()
    rng = np.random.default_rng(P.SEED)
    # maximum de n tirages uniformes : U^(1/n)
    s = rng.random((PERMUTATIONS, len(e))) ** (1 / n)
    y, jeu = e["y"].to_numpy(), e["jeu"].to_numpy()
    return np.array([
        np.mean([C.ap(y[jeu == j], ligne[jeu == j]) for ligne in s]) for j in jeux
    ])  # fmt: skip


def jeux_marques(e: pd.DataFrame, jeux: list[str]) -> dict[str, str]:
    """Jeux où la durée du fichier (au dixième de seconde) ou sa fréquence d'échantillonnage
    suffit presque à séparer les classes : {jeu : raison}. La bande de fréquences réelle
    (bandes.csv) n'y entre pas : la pluie elle-même la change."""
    import extraire_projets as X

    out = {}
    for j in jeux:
        g = e[e["jeu"] == j]
        for nom, s in (("durée des fichiers", g["duree_s"].round(1)),
                       ("fréquence d'échantillonnage", g["frequence_hz"])):  # fmt: skip
            a = X.auc(g["y"].to_numpy(), s.to_numpy())
            if a >= MARQUE:
                out[j] = (out[j] + " ; " if j in out else "") + f"{nom} (AUC {A.fr(a)})"
    return out


# --- Lecture --------------------------------------------------------------------------------------


def lire(projet: str, t: R.Tache, sortie: Path) -> pd.DataFrame | None:
    chemin = R.chemin_resultat(projet, t, sortie)
    return pd.read_parquet(chemin) if chemin.exists() else None


def aligner(r: pd.DataFrame, e: pd.DataFrame) -> pd.DataFrame:
    """Une ligne par fichier de `e`, dans son ordre ; erreur si un fichier manque ou est noté
    deux fois."""
    r = r.set_index("recording_id")
    if r.index.has_duplicates or not e.index.isin(r.index).all():
        raise ValueError("fichiers notés deux fois ou manquants")
    return r.loc[e.index]


def logits_par_fichier(projet: str, sortie: Path) -> dict[str, pd.DataFrame]:
    lg = pd.read_parquet(P.dossier(projet, sortie) / "donnees" / "logits.parquet")
    g = lg.groupby("recording_id")
    return {
        c: pd.DataFrame({"score": g[c].max(), "score_moyen": g[c].mean()}).reset_index()
        for c in ("classe", "variante") if c in lg
    }  # fmt: skip


# --- Règle du choix -------------------------------------------------------------------------------


def complexite(encodeur: str, tete: str, familles: dict[str, str]) -> tuple:
    """Rang de simplicité : sans entraînement d'abord, puis moins d'encodeurs, pas d'adaptation au
    jeu, pas de régularisation ajoutée, puis la famille de la tête."""
    if encodeur == LOGITS:
        return (0, 0, False, False, 0)
    corps, _, suffixe = tete.partition("|")
    famille = familles.get(corps.split("+")[0].split(":")[0], "torch")
    return (1, len(B.composants(encodeur)), suffixe in ("centre-jeu", "reduit-jeu"),
            "+" in corps, FAMILLES.index(famille))  # fmt: skip


def retenir(table: pd.DataFrame, familles: dict[str, str]) -> str:
    """Parmi les combinaisons à moins d'une erreur type de la meilleure, la plus simple ; à
    égalité, la meilleure AP."""
    m = table.loc[table["ap"].idxmax()]
    proches = table[table["ap"] >= m["ap"] - m["erreur_type"]]
    cle = [(*complexite(r.encodeur, r.tete, familles), -r.ap) for r in proches.itertuples()]
    return proches.index[min(range(len(cle)), key=cle.__getitem__)]


# --- Tout ensemble --------------------------------------------------------------------------------


def analyser(
    projet: str, sortie: Path = P.SORTIE, tirages: int = TIRAGES,
    taches: list[R.Tache] | None = None,
) -> dict:  # fmt: skip
    """Toutes les tables, pour ce qui est fini."""
    P.choisir(projet)
    from kit.evaluation.evaluate import bootstrap_p, with_holm
    from kit.heads.registre import REGISTRY

    tous = P.fichiers(projet, sortie)
    e = tous[tous["note"]]
    jeux = sorted(set(e["jeu"]))
    y, jeu = e["y"].to_numpy(), e["jeu"].to_numpy()
    t = tirer(e, tirages)
    marques = jeux_marques(e, jeux)
    surs = [j for j in jeux if j not in marques]
    niveaux = {enc: hasard(projet, enc, e, jeux, sortie) for enc in P.ENCODEURS}
    lignes, detail, tirees, dehors = [], [], {}, {}
    sources: dict[str, np.ndarray] = {}
    internes: dict[str, dict[str, dict[str, float]]] = {}
    noms_sources = par_source(np.zeros(len(jeux)), jeux)[1]

    def ap_jeux(s: np.ndarray, ou: np.ndarray | None = None) -> np.ndarray:
        ou = np.ones(len(e), dtype=bool) if ou is None else ou
        return np.array([C.ap(y[ou & (jeu == j)], s[ou & (jeu == j)]) for j in jeux])

    def ajouter(vague: int, enc: str, tete: str, lus: dict[str, pd.DataFrame]) -> None:
        nom = f"{enc} | {tete}"
        r = aligner(lus["jeu"], e)
        s = r["score"].to_numpy(dtype=float)
        aps = ap_jeux(s)
        base = [x for x in B.composants(enc) if x in niveaux] or [P.PERCH]
        niveau = np.mean([niveaux[x] for x in base], axis=0)
        tire = principale(ap_tirees(y, s, jeu, jeux, t), jeux)
        tirees[nom] = tire.astype(np.float32)
        dehors[nom] = principale(ap_tirees(y, s, jeu, jeux, t, True), jeux).astype(np.float32)
        sources[nom] = par_source(aps, jeux)[0]
        bas, haut, valides = A.intervalle(tire)
        garde = [jeux.index(j) for j in surs]
        rappels = np.array([C.rappel_a_fausses_alertes(y[jeu == j], s[jeu == j], 0.1)
                            for j in jeux])  # fmt: skip
        ligne = {
            "combinaison": nom, "vague": vague, "encodeur": enc, "tete": tete,
            "ap": float(principale(aps, jeux)), "bas": bas, "haut": haut,
            "erreur_type": float(np.nanstd(tire, ddof=1)), "tirages_valides": valides,
            "hasard": float(principale(niveau, jeux)),
            "pire_jeu": jeux[int(np.argmin(aps))], "ap_pire_jeu": float(aps.min()),
            "ap_hors_jeux_marques": float(principale(aps[garde], surs)) if surs else np.nan,
            "ap_moyenne_des_fenetres": float(
                principale(ap_jeux(r["score_moyen"].to_numpy(dtype=float)), jeux)
            ),
            "rappel_10pc_fa": float(principale(rappels, jeux)),
        }  # fmt: skip
        if lus.get("point") is not None:
            sp = aligner(lus["point"], e)["score"].to_numpy(dtype=float)
            ligne["ap_point"] = float(principale(ap_jeux(sp), jeux))
        if lus.get("imbrique") is not None:
            for tour, g in lus["imbrique"].groupby("tour"):
                a, b = tour.removeprefix("ecarte=").split(",")
                g = g.assign(y=g["recording_id"].map(e["y"]), jeu=g["recording_id"].map(e["jeu"]))
                par_jeu = {j: C.ap(h["y"], h["score"]) for j, h in g.groupby("jeu")}
                v, qui = par_source(np.array(list(par_jeu.values())), list(par_jeu))
                v = dict(zip(qui, v.tolist(), strict=True))
                # aucun modèle de ce tour n'a vu `a` : son AP sur `b` sert à choisir pour `a`
                internes.setdefault(a, {}).setdefault(nom, {})[b] = v[b]
                internes.setdefault(b, {}).setdefault(nom, {})[a] = v[a]
        lignes.append(ligne)
        for j, v, h in zip(jeux, aps, niveau, strict=True):
            g = e[e["jeu"] == j]
            detail.append({"combinaison": nom, "jeu": j, "source": P.source_de(j), "ap": v,
                           "hasard": h, "fichiers": len(g), "positifs": int(g["y"].sum()),
                           "marque": marques.get(j, "")})  # fmt: skip

    for c, r in logits_par_fichier(projet, sortie).items():
        ajouter(1, LOGITS, c, {"jeu": r})
    taches = R.taches(projet, sortie) if taches is None else taches
    combos = sorted({(x.vague, x.encodeur, x.tete) for x in taches})
    for vague, enc, tete in combos:
        lus = {p: lire(projet, R.Tache(vague, enc, tete, p), sortie) for p in P.PLANS}
        if lus["jeu"] is not None:
            ajouter(vague, enc, tete, lus)
    table = pd.DataFrame(lignes).set_index("combinaison").sort_values("ap", ascending=False)

    # Écarts appariés. Première vague : à la sortie de Perch sans entraînement. Seconde : à la même
    # tête sans l'ajout (ou, pour plusieurs encodeurs, au meilleur d'entre eux seul).
    reference = f"{LOGITS} | {P.REFERENCES[projet]}"
    comparaisons = []
    for nom in tirees:
        x = table.loc[nom]
        corps = x["tete"].partition("|")[0]
        if x["vague"] == 1:
            bases = [reference]
        elif len(B.composants(x["encodeur"])) > 1:
            bases = [f"{c} | {x['tete']}" for c in B.composants(x["encodeur"])]
            bases = sorted((b for b in bases if b in tirees), key=lambda b: -table.at[b, "ap"])
        else:
            nue = corps if "|" in x["tete"] else corps.split("+")[0].split(":")[0]
            bases = [f"{x['encodeur']} | {nue}"]
        face = next((b for b in bases if b in tirees and b != nom), None)
        if face is None:
            continue
        d = tirees[nom].astype(float) - tirees[face].astype(float)
        bas, haut, n = A.intervalle(d)
        comparaisons.append({
            "vague": x["vague"], "combinaison": nom, "face_a": face,
            "ecart": x["ap"] - table.at[face, "ap"], "bas": bas, "haut": haut,
            "publications_gagnees": int((sources[nom] > sources[face]).sum()),
            "publications": len(noms_sources),
            "p": bootstrap_p(d) if n else np.nan, "tirages_valides": n,
        })  # fmt: skip
    comparaisons = pd.DataFrame(comparaisons)
    if len(comparaisons):
        comparaisons = pd.concat(
            [with_holm(g.reset_index(drop=True)) for _, g in comparaisons.groupby("vague")],
            ignore_index=True,
        )

    optimisme: dict = {"combinaisons": len(table)}
    noms = list(tirees)
    if len(noms) > 1:
        ap_sources = pd.DataFrame(sources, index=noms_sources).T
        optimisme["choix_croise"] = A.choix_croise(ap_sources)
        if internes:
            for s in internes:  # les logits n'apprennent rien : même AP quel que soit le tour
                for n in (n for n in noms if n.startswith(LOGITS)):
                    internes[s][n] = ap_sources.loc[n].drop(s).to_dict()
            complet = {s: pd.DataFrame(v).T.dropna() for s, v in internes.items()}
            communs = set.intersection(*(set(v.index) for v in complet.values()))
            if len(communs) > 1 and set(complet) == set(noms_sources):
                ranges = [n for n in noms if n in communs]
                optimisme["choix_imbrique"] = {"combinaisons": len(ranges)} | A.choix_imbrique(
                    ap_sources.loc[ranges], {s: v.loc[ranges] for s, v in complet.items()}
                )
        c = A.choix_par_tirage(np.column_stack([tirees[n] for n in noms]),
                               np.column_stack([dehors[n] for n in noms]))  # fmt: skip
        if "frequence_de_choix" in c:
            table["frequence_de_choix"] = pd.Series(c.pop("frequence_de_choix"), index=noms)
        optimisme["choix_par_tirage"] = c
    familles = {k: v.family for k, v in REGISTRY.items()}
    optimisme["retenue_par_la_regle"] = retenir(table, familles)
    return {
        "projet": projet, "fichiers": e, "table": table, "jeux": pd.DataFrame(detail),
        "comparaisons": comparaisons, "optimisme": optimisme, "marques": marques,
        "reference": reference, "tirages": tirages, "attendues": len(combos) + 2,
        "sources": noms_sources,
    }  # fmt: skip


# --- Sorties --------------------------------------------------------------------------------------


def nommer(combinaison: str) -> str:
    return A.nommer(combinaison).replace(LOGITS, "Perch 2.0 sans entraînement")


def _honnete(o: dict) -> list[str]:
    textes = {
        "choix_croise": "Choisi sur toutes les publications sauf une, jugé sur elle",
        "choix_imbrique": "Validation imbriquée stricte (aucun modèle consulté n'a vu la "
        "publication jugée)",
        "choix_par_tirage": "Tirage avec remise (choisi sur les fichiers tirés, jugé sur les "
        "autres)",
    }
    lignes = [
        f"- {texte} : AP affichée {A.fr(o[cle]['ap_affichee'])}, AP honnête "
        f"{A.fr(o[cle]['ap_honnete'])}."
        for cle, texte in textes.items()
        if "ap_honnete" in o.get(cle, {})
    ]
    if o.get("choix_par_tirage", {}).get("tirages_valides") == 0:
        lignes.append(f"- {textes['choix_par_tirage']} : impossible, aucun tirage ne laisse des "
                      "positifs et des négatifs de chaque jeu des deux côtés.")  # fmt: skip
    return lignes


def resume(a: dict) -> str:
    """RESUME.md : ce que les chiffres disent, avec la méthode et les limites."""
    e, t, o, fr = a["fichiers"], a["table"], a["optimisme"], A.fr
    n_points = e.loc[e["y"] == 1, "point"].nunique()
    lignes = [
        f"# Banc encodeurs × têtes de {a['projet']} : état des résultats", "",
        f"Écrit le {time.strftime('%d/%m/%Y à %H:%M')} par `scripts/banc_projets/"
        f"analyser_projets.py` (ne pas éditer). {len(t)} combinaisons finies sur "
        f"{a['attendues']} prévues.", "",
        f"**Données** : {len(e)} fichiers de {e['jeu'].nunique()} jeux publics "
        f"({len(a['sources'])} publications), dont {int(e['y'].sum())} positifs sur {n_points} "
        "points d'écoute. Un fichier est positif si son auteur l'a étiqueté ainsi en entier ; "
        "aucun ne vient de nos sites.", "",
        "**Mesure principale** : précision moyenne (AP) par fichier dans chaque jeu, avec un "
        "modèle qui n'a rien appris de la publication de ce jeu ; moyenne des publications, à "
        f"poids égal. Un score au hasard donnerait {fr(float(t['hasard'].iloc[0]))}. Intervalle à "
        f"95 % : {a['tirages']} tirages avec remise des points d'écoute dans chaque jeu.", "",
        f"**Limite** : {len(a['sources'])} publications seulement ; l'intervalle ne dit pas ce que "
        "donnerait une autre, ni une forêt de Guyane.", "",
    ]  # fmt: skip
    if un_a_un := negatifs_un_a_un(e):
        lignes += [f"**Intervalle trop étroit** pour {', '.join(un_a_un)} : les négatifs y "
                   f"tiennent sur moins de {MIN_POINTS} points d'écoute ; ils sont donc tirés un à "
                   "un, comme s'ils venaient de lieux différents.", ""]  # fmt: skip
    if a["marques"]:
        m = " ; ".join(f"{j} : {r}" for j, r in a["marques"].items())
        lignes += [f"**Jeux où un indice sans rapport avec la cible sépare les classes** : {m}. "
                   "La colonne « hors jeux marqués » les retire.", ""]  # fmt: skip
    if any(j in P.CONTAMINES_PERCH for j in set(e["jeu"])):
        lignes += ["**Perch 2.0 a appris sur les sources de** : "
                   + ", ".join(sorted(set(e["jeu"]) & set(P.CONTAMINES_PERCH)))
                   + ". Ses scores y sont optimistes ; l'écart entre Perch et BirdNET ne s'y "
                   "interprète pas.", ""]  # fmt: skip
    lignes += [
        "## Les vingt premières", "",
        "| Combinaison | AP | Intervalle | Pire jeu | Hors jeux marqués | Moyenne des fenêtres | "
        "Rappel à 10 % de fausses alertes | AP par point d'écoute (secondaire) |",
        "|---|---|---|---|---|---|---|---|",
    ]  # fmt: skip
    montrees = t.head(20)
    if a["reference"] not in montrees.index:
        montrees = pd.concat([montrees, t.loc[[a["reference"]]]])
    for nom, r in montrees.iterrows():
        lignes.append(
            f"| {nommer(nom).replace('|', '·')} | {fr(r['ap'])} | [{fr(r['bas'])} ; "
            f"{fr(r['haut'])}] | {fr(r['ap_pire_jeu'])} ({r['pire_jeu']}) | "
            f"{fr(r['ap_hors_jeux_marques'])} | {fr(r['ap_moyenne_des_fenetres'])} | "
            f"{fr(r['rappel_10pc_fa'])} | {fr(r.get('ap_point', np.nan))} |"
        )
    lignes += ["", "L'AP par point d'écoute se lit à part, sans la soustraire à la mesure "
               "principale : le modèle y a souvent entendu d'autres points du même jeu, ce qui la "
               "monte, mais elle classe ensemble les scores de cinq modèles, ce qui peut la "
               "baisser."]  # fmt: skip
    lignes += ["", "## Le meilleur parmi beaucoup : combien doit-il à la chance ?", ""]
    lignes += _honnete(o) or ["- Pas encore assez de combinaisons finies."]
    if len(a["sources"]) < 3:
        lignes.append("- Deux publications seulement : pas de validation imbriquée stricte ; le "
                      "choix croisé se fait sur une seule et ne donne qu'un ordre de "
                      "grandeur.")  # fmt: skip
    lignes += ["", "Combinaison retenue par la règle écrite d'avance (la plus simple à moins d'une "
               f"erreur type de la meilleure) : **{nommer(o['retenue_par_la_regle'])}**. "
               "Provisoire tant que toutes ne sont pas finies.",
               "", "## Écarts appariés", ""]  # fmt: skip
    k = a["comparaisons"]
    for vague, g in k.groupby("vague") if len(k) else []:
        sig = g[g["significant_holm"]].sort_values("ecart", ascending=False)
        face = f"à {nommer(a['reference'])}" if vague == 1 else "à la même tête sans l'ajout"
        mieux, moins = sig[sig["ecart"] > 0], sig[sig["ecart"] < 0]
        texte = (f"- Vague {vague} : {len(g)} comparaisons {face} ; après correction de Holm "
                 f"(α = 0,05), {len(mieux)} meilleures et {len(moins)} moins bonnes")  # fmt: skip
        if len(mieux):
            texte += " ; meilleures : " + "; ".join(
                f"{nommer(r.combinaison)} (+{fr(r.ecart)}, {r.publications_gagnees} "
                f"publications sur {r.publications})" for r in mieux.head(10).itertuples()
            )  # fmt: skip
        lignes.append(texte + ".")
    return "\n".join(lignes) + "\n"


def ecrire(a: dict, dossier: Path) -> None:
    for cle, nom in (("table", "tableau"), ("jeux", "jeux"), ("comparaisons", "comparaisons")):
        C.ecrire_atomique(dossier / f"{nom}.csv",
                          lambda p, d=a[cle], i=cle == "table": d.to_csv(p, index=i))  # fmt: skip
    C.ecrire_json(dossier / "optimisme.json", a["optimisme"] | {"jeux_marques": a["marques"]})
    C.ecrire_atomique(dossier / "RESUME.md", lambda p: p.write_text(resume(a), encoding="utf-8"))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--projet", required=True, choices=P.PROJETS)
    ap.add_argument("--tirages", type=int, default=TIRAGES)
    ap.add_argument("--sortie", type=Path, default=P.SORTIE)
    args = ap.parse_args()
    P.console_utf8()
    t0 = time.time()
    a = analyser(args.projet, args.sortie, args.tirages)
    d = P.dossier(args.projet, args.sortie) / "analyse"
    ecrire(a, d)
    print(f"{len(a['table'])} combinaisons, {time.time() - t0:.0f} s : {d}")


if __name__ == "__main__":
    main()
