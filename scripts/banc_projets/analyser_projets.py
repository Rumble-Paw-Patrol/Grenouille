"""Étape 3 du banc des projets : tableaux de ce qui est déjà calculé, à tout moment.

    uv run --no-sync python scripts/banc_projets/analyser_projets.py --projet Gunshot --publier
    uv run --no-sync python scripts/banc_projets/analyser_projets.py --projet Gunshot --tirages 2000

Mesures, comparaisons et règle du choix : PROTOCOLE.md, écrit avant tout résultat de ce banc ; ses
notes du 2 janvier 2027 disent ce qui a changé depuis. Les résultats partiels se lisent : ce qui
manque est nommé, et seules des combinaisons notées sur les mêmes fichiers sont comparées.

Sorties dans rapports/swarm-janvier/banc-projets-analyse/<Projet>/ : tableau.csv (une ligne par
combinaison), jeux.csv (par jeu), comparaisons.csv, encodeurs.csv, manques.csv, optimisme.json et
RESUME.md. Avec `--publier`, les mêmes tables vont aussi dans resultats/<Projet>/, et le résumé
remplace la partie du projet dans RAPPORT.md. Le dossier du calcul n'est que lu.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import re
import time
from dataclasses import dataclass
from pathlib import Path

import banc_projets as R
import lecture_projets as L
import numpy as np
import pandas as pd
import projets as P

B, C = P.B, P.C

TIRAGES = 32_000  # Holm sur 79 comparaisons : dix fois le minimum 2M/α
ENTIERS = ("savane",)  # points toujours tirés entiers, même à deux : séances de tir, dates d'orage
MIN_POINTS = 5  # sous ce nombre de points dans une strate, on tire ses fichiers
PERMUTATIONS = 200  # niveau du hasard
MARQUE = 0.9  # AUC d'un indice (durée, fréquence d'échantillonnage) qui « marque » un jeu
PAQUET = 1000
FAMILLES = ("sans entraînement", "similarité", "discriminante", "linéaire", "bayésienne", "arbres",
            "noyau", "réseau", "torch")  # fmt: skip
LOGITS = "logits:perch"
ANALYSE = P.ROOT / "rapports" / "swarm-janvier" / "banc-projets-analyse"  # non versionné
ICI = Path(__file__).resolve().parent


def _outils_blanci():
    """`analyser.py` du banc d'A. blanci, sous un nom à lui : ses fonctions de choix servent ici
    telles quelles."""
    chemin = P.ROOT / "scripts" / "banc_blanci" / "analyser.py"
    spec = importlib.util.spec_from_file_location("banc_blanci_analyser", chemin)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


A = _outils_blanci()


def fr(x, chiffres: int = 2) -> str:
    """Nombre à la française, avec un vrai signe moins et sans « −0,00 »."""
    texte = A.fr(x, chiffres)
    return texte[1:] if re.fullmatch(r"-0,0+", texte) else texte.replace("-", "−")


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


def tirer(e: pd.DataFrame, n: int, seed: int = P.SEED, entiers: tuple[str, ...] = ()) -> Tirages:
    """Dans chaque jeu, les points d'écoute sont tirés avec remise, ceux qui ont des positifs à
    part de ceux qui n'en ont pas. Les négatifs d'un jeu de `negatifs_un_a_un` forment une strate
    à eux, même sur un point qui a aussi des positifs : sinon un tirage sur trois de hardrain-java
    n'en aurait aucun. Une strate de moins de `MIN_POINTS` points : ses fichiers sont tirés un à
    un, ce qui donne un intervalle trop étroit, à dire. Les jeux de `entiers` font exception : leurs
    points sont tirés entiers dès qu'il y en a deux (l'intervalle reste trop étroit, mais moins)."""
    rng = np.random.default_rng(seed)
    positif = e.groupby("point")["y"].transform("max").astype(str)
    a_part = (e["y"] == 0) & e["jeu"].isin(negatifs_un_a_un(e))
    strate = (e["jeu"] + "|" + positif.mask(a_part, "negatifs")).to_numpy()
    point, rec = e["point"].to_numpy(), e.index.to_numpy()
    unite = np.empty(len(e), dtype=int)
    fois, debut = [], 0
    for s in sorted(set(strate)):
        ici = np.flatnonzero(strate == s)
        assez = 2 if s.partition("|")[0] in entiers else MIN_POINTS
        noms = point[ici] if len(set(point[ici])) >= assez else rec[ici]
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


def tirages_gardes(
    y: np.ndarray, s: np.ndarray, jeu: np.ndarray, jeux: list[str], t: Tirages,
    dossier: Path | None,
) -> tuple[np.ndarray, np.ndarray]:  # fmt: skip
    """(AP principale sur les fichiers tirés, sur les fichiers laissés), relues dans `dossier` si
    elles y sont. Le nom du fichier est l'empreinte de tout ce qui les décide : scores, vérité,
    jeux et tirages. Une analyse arrêtée reprend, et une combinaison refaite est recalculée."""
    h = hashlib.sha256(np.asarray(s, dtype=float).tobytes() + np.asarray(y, dtype=int).tobytes())
    h.update("|".join([*jeu, *jeux]).encode())
    h.update(t.unite.astype(int).tobytes() + t.fois.tobytes())
    chemin = dossier / f"{h.hexdigest()[:20]}.npy" if dossier else None
    if chemin and chemin.exists():
        dans, dehors = np.load(chemin)
        return dans, dehors
    dans, dehors = (
        principale(ap_tirees(y, s, jeu, jeux, t, hors), jeux).astype(np.float32)
        for hors in (False, True)
    )
    if chemin:

        def garder(tmp: Path) -> None:
            with tmp.open("wb") as flux:
                np.save(flux, np.stack([dans, dehors]))

        C.ecrire_atomique(chemin, garder)
    return dans, dehors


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
                out[j] = (out[j] + " ; " if j in out else "") + f"{nom} (AUC {fr(a)})"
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


def memes_sons(r: pd.DataFrame, e: pd.DataFrame) -> bool:
    """Vrai si ce résultat note une fois, et une seule, chaque fichier de `e` ; plan imbriqué :
    chaque fichier des deux publications écartées, à chaque tour. Des fichiers en plus (passés en
    douteux depuis) ne gênent pas. Sans cela, deux AP ne se comparent pas."""
    if r["recording_id"].isin(e.index).sum() == 0:
        return False
    for tour, g in r.groupby("tour") if r["plan"].eq("imbrique").all() else [("", r)]:
        attendus = e.index
        if tour:
            attendus = e.index[e["source"].isin(tour.removeprefix("ecarte=").split(",")).to_numpy()]
        vus = g.loc[g["recording_id"].isin(e.index), "recording_id"]
        if vus.duplicated().any() or len(vus) != len(attendus):
            return False
    return True


def logits_par_fichier(projet: str, sortie: Path) -> dict[str, pd.DataFrame]:
    lg = pd.read_parquet(P.dossier(projet, sortie) / "donnees" / "logits.parquet")
    g = lg.groupby("recording_id")
    return {
        c: pd.DataFrame({"score": g[c].max(), "score_moyen": g[c].mean()}).reset_index()
        for c in ("classe", "variante") if c in lg
    }  # fmt: skip


def holm_prevu(g: pd.DataFrame, prevues: int, with_holm) -> pd.DataFrame:
    """Correction de Holm sur toute la famille annoncée, même si elle n'est pas finie : chaque
    comparaison qui manque compte comme p = 1. Un écart significatif aujourd'hui le reste donc quand
    les autres arrivent."""
    famille = np.append(g["p"].to_numpy(dtype=float), np.ones(max(0, prevues - len(g))))
    h = with_holm(pd.DataFrame({"p": famille})).iloc[: len(g)]
    # seules ces deux colonnes reviennent : allonger `g` ferait des décimaux de ses entiers
    return g.assign(**{c: h[c].to_numpy() for c in ("p_holm", "significant_holm")})


def au_seuil(k: pd.DataFrame) -> pd.Series:
    """Vrai si le verdict de Holm peut changer avec la graine du tirage. Une p de n tirages repose
    sur c = p (n + 1) / 2 tirages défavorables, un compte dont l'écart type est √c (Poisson) : le
    verdict est au seuil si α = 0,05 tombe à moins de deux écarts types de la p corrigée."""
    c = k["p"] * (k["tirages_valides"] + 1) / 2
    return (k["p_holm"] - 0.05).abs() < 2 * k["p_holm"] / np.sqrt(c)


def encodeurs_a_egalite(table: pd.DataFrame, tirees: dict[str, np.ndarray]) -> dict:
    """Les trois encodeurs sur les seules têtes de la première vague finies pour les trois : AP
    moyenne, et écarts appariés. Descriptif : ces écarts n'étaient pas prévus au protocole."""
    t = table[(table["vague"] == 1) & table["encodeur"].isin(P.ENCODEURS)]
    large = t.pivot(index="tete", columns="encodeur", values="ap").reindex(columns=P.ENCODEURS)
    large = large.dropna()
    if not len(large):
        return {"tetes": 0, "lignes": []}
    moyenne = {
        x: np.mean([tirees[f"{x} | {h}"] for h in large.index], axis=0, dtype=float)
        for x in P.ENCODEURS
    }
    lignes = []
    for x in P.ENCODEURS:
        bas, haut, _ = A.intervalle(moyenne[x])
        lignes.append(
            {
                "encodeur": x,
                "moins": "",
                "valeur": float(large[x].mean()),
                "bas": bas,
                "haut": haut,
                "tetes_premieres": int((large.idxmax(axis=1) == x).sum()),
            }
        )
    for i, x in enumerate(P.ENCODEURS):
        for z in P.ENCODEURS[i + 1 :]:
            bas, haut, _ = A.intervalle(moyenne[z] - moyenne[x])
            lignes.append(
                {
                    "encodeur": z,
                    "moins": x,
                    "bas": bas,
                    "haut": haut,
                    "valeur": float((large[z] - large[x]).mean()),
                    "tetes_premieres": int((large[z] > large[x]).sum()),
                }
            )
    return {"tetes": len(large), "lignes": lignes}


def deja_entendus(
    e: pd.DataFrame, statut: pd.Series, scores: dict[str, np.ndarray], tirages: int
) -> dict:
    """Sur iNaturalist, AUC des positifs que Perch a pu apprendre et de ceux qu'il n'a sans doute
    pas appris, chacun contre les mêmes négatifs, et leur écart ; tirage avec remise des points."""
    ici = np.flatnonzero((e["jeu"] == "inaturalist").to_numpy())
    g = e.iloc[ici]
    y, neuf = g["y"].to_numpy(), (statut.reindex(g.index) != "possible").to_numpy()
    t = tirer(g, tirages)
    W = t.fois[:, t.unite].astype(float)
    groupes = {"possible": (y == 1) & ~neuf, "neuf": (y == 1) & neuf, "negatif": y == 0}
    out = {
        "effectifs": {k: int(v.sum()) for k, v in groupes.items()},
        "apres": int((statut.reindex(g.index)[y == 1] == "après").sum()),
        "points": {k: int(g["point"][v].nunique()) for k, v in groupes.items()},
        "lignes": [],
    }
    if not all(out["effectifs"].values()):
        return out
    for nom, s in scores.items():
        s = s[ici]
        gagne = (s[:, None] > s[None, :]) + 0.5 * (s[:, None] == s[None, :])
        ligne, tire = {"combinaison": nom}, {}
        for k in ("possible", "neuf"):
            bloc = gagne[np.ix_(groupes[k], groupes["negatif"])]
            wp, wn = W[:, groupes[k]], W[:, groupes["negatif"]]
            with np.errstate(invalid="ignore", divide="ignore"):
                tire[k] = ((wp @ bloc) * wn).sum(axis=1) / (wp.sum(axis=1) * wn.sum(axis=1))
            ligne[k] = float(bloc.mean())
            ligne[f"{k}_bas"], ligne[f"{k}_haut"], _ = A.intervalle(tire[k])
        ligne["ecart"] = ligne["possible"] - ligne["neuf"]
        ligne["bas"], ligne["haut"], _ = A.intervalle(tire["possible"] - tire["neuf"])
        out["lignes"].append(ligne)
    return out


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
    taches: list[R.Tache] | None = None, corrections: pd.DataFrame | None = None,
    fiches: Path | None = None, reprise: Path | None = None,
) -> dict:  # fmt: skip
    """Toutes les tables, pour ce qui est fini. `corrections` : vrais points d'écoute et fichiers
    passés en douteux (`lecture_projets.corriger`) ; `fiches` : table des sons d'iNaturalist ;
    `reprise` : dossier où garder les tirages de chaque combinaison."""
    P.choisir(projet)
    from kit.evaluation.evaluate import bootstrap_p, with_holm
    from kit.heads.registre import REGISTRY

    tous = L.corriger(P.fichiers(projet, sortie), corrections)
    e = tous[tous["note"] & ~tous["ecarte"]]
    jeux = sorted(set(e["jeu"]))
    y, jeu = e["y"].to_numpy(), e["jeu"].to_numpy()
    t = tirer(e, tirages, entiers=ENTIERS)
    marques = jeux_marques(e, jeux)
    surs = [j for j in jeux if j not in marques]
    niveaux = {enc: hasard(projet, enc, e, jeux, sortie) for enc in P.ENCODEURS}
    lignes, detail, tirees, dehors, scores = [], [], {}, {}, {}
    fuites: dict[str, dict[str, int]] = {}
    autres_sons: list[str] = []  # combinaisons qui n'ont pas noté les mêmes fichiers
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
        scores[nom] = s
        aps = ap_jeux(s)
        base = [x for x in B.composants(enc) if x in niveaux] or [P.PERCH]
        niveau = np.mean([niveaux[x] for x in base], axis=0)
        tirees[nom], dehors[nom] = tirages_gardes(y, s, jeu, jeux, t, reprise)
        tire = tirees[nom].astype(float)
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
            fuites.update(L.fuites(tous, lus["point"]))  # les mêmes paquets pour toutes
            sains = [j for j in jeux if not fuites[j]["fuite"]]
            if sains:
                v = ap_jeux(sp)[[jeux.index(j) for j in sains]]
                ligne["ap_point"] = float(principale(v, sains))
        if lus.get("imbrique") is not None:
            for tour, g in lus["imbrique"].groupby("tour"):
                a, b = tour.removeprefix("ecarte=").split(",")
                g = g[g["recording_id"].isin(e.index)]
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
        for p, r in lus.items():
            if r is not None and not memes_sons(r, e):
                autres_sons.append(f"{enc} | {tete} | {p}")
                lus[p] = None
        if lus["jeu"] is not None:
            ajouter(vague, enc, tete, lus)
    table = pd.DataFrame(lignes).set_index("combinaison").sort_values("ap", ascending=False)

    # Écarts appariés. Première vague : à la sortie de Perch sans entraînement. Seconde : à la même
    # tête sans l'ajout (ou, pour plusieurs encodeurs, au meilleur d'entre eux seul).
    reference = f"{LOGITS} | {P.REFERENCES[projet]}"
    comparaisons, sans_base = [], []
    for nom in tirees:
        x = table.loc[nom]
        corps = x["tete"].partition("|")[0]
        if x["vague"] == 1:
            bases = [reference]
        elif len(B.composants(x["encodeur"])) > 1:
            bases = [f"{c} | {x['tete']}" for c in B.composants(x["encodeur"])]
            # le meilleur encodeur seul ne se connaît que si tous sont finis
            finis = all(b in tirees for b in bases)
            bases = sorted(bases, key=lambda b: -table.at[b, "ap"]) if finis else []
        else:
            nue = corps if "|" in x["tete"] else corps.split("+")[0].split(":")[0]
            bases = [f"{x['encodeur']} | {nue}"]
        face = next((b for b in bases if b in tirees and b != nom), None)
        if face is None:
            if nom != reference:
                sans_base.append(nom)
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
    # vague 1 : les têtes prévues et l'autre sortie de Perch ; vague 2 : ses combinaisons
    prevues = {v: sum(c[0] == v for c in combos) + (v == 1) for v in (1, 2)}
    if len(comparaisons):
        comparaisons = pd.concat(
            [holm_prevu(g, prevues[v], with_holm) for v, g in comparaisons.groupby("vague")],
            ignore_index=True,
        )
        comparaisons["au_seuil"] = au_seuil(comparaisons)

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
    statut = L.lire_fiches(fiches, e) if fiches else None
    temoins = [f"{LOGITS} | {c}" for c in ("variante", "classe")]
    temoins += [f"{x} | logistic" for x in P.ENCODEURS]
    entendus = None
    if statut is not None:
        entendus = deja_entendus(e, statut, {n: scores[n] for n in temoins if n in scores}, tirages)
    familles = {k: v.family for k, v in REGISTRY.items()}
    optimisme["retenue_par_la_regle"] = retenir(table, familles)
    return {
        "projet": projet, "fichiers": e, "table": table, "jeux": pd.DataFrame(detail),
        "comparaisons": comparaisons, "optimisme": optimisme, "marques": marques,
        "reference": reference, "tirages": tirages, "attendues": len(combos) + 2,
        "sources": noms_sources, "ecartes": tous[tous["note"] & tous["ecarte"]], "fuites": fuites,
        "etats": L.etats(projet, taches, sortie), "prevues": prevues, "sans_base": sans_base,
        "autres_sons": autres_sons, "encodeurs": encodeurs_a_egalite(table, tirees),
        "entendus": entendus,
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
        f"- {texte} : AP affichée {fr(o[cle]['ap_affichee'])}, AP honnête "
        f"{fr(o[cle]['ap_honnete'])}."
        for cle, texte in textes.items()
        if "ap_honnete" in o.get(cle, {})
    ]
    if o.get("choix_par_tirage", {}).get("tirages_valides") == 0:
        lignes.append(f"- {textes['choix_par_tirage']} : impossible, aucun tirage ne laisse des "
                      "positifs et des négatifs de chaque jeu des deux côtés.")  # fmt: skip
    return lignes


def _manques(a: dict, reste: pd.DataFrame) -> list[str]:
    """Ce qui n'est pas calculé, nommé."""
    if not len(reste) and not a["autres_sons"]:
        return ["**Rien ne manque** : tous les plans de toutes les combinaisons sont finis.", ""]
    total = a["etats"].groupby("plan").size()
    lignes = [
        "**Résultats partiels.** Il manque "
        + ", ".join(
            f"{n} combinaisons sur {total[p]} au plan « {p} »"
            for p, n in reste.groupby("plan").size().items()
        )
        + ". Liste complète : `manques.csv`. Le classement ne porte que sur les combinaisons "
        "finies au plan « jeu » ; toutes ont noté les mêmes fichiers.",
        "",
    ]
    for p, g in reste.groupby("plan"):
        noms = [
            f"{t} ({', '.join(nommer(x) for x in h['encodeur'])})" for t, h in g.groupby("tete")
        ]
        lignes.append(f"- Plan « {p} » : " + " ; ".join(noms).replace("|", "·") + ".")
    for x in reste[reste["etat"] == "erreur"].itertuples():
        lignes.append(
            f"- En erreur : {nommer(x.encodeur)} · {x.tete}, plan « {x.plan} » : `{x.detail}`"
        )
    if a["autres_sons"]:
        lignes.append(
            "- Laissées de côté, car elles n'ont pas noté les mêmes fichiers : "
            + " ; ".join(nommer(x).replace("|", "·") for x in a["autres_sons"])
            + "."
        )
    return [*lignes, ""]


def _corrections(a: dict) -> list[str]:
    """Fichiers retirés, points tirés entiers, et ce que vaut le plan « point »."""
    lignes, x, e = [], a["ecartes"], a["fichiers"]
    if len(x):
        lignes += [
            f"**Fichiers retirés de la mesure** : {len(x)}, dont {int(x['y'].sum())} "
            "positifs, passés en douteux par la correction des jeux. Les modèles les ont "
            "appris quand leur publication n'était pas écartée.",
            "",
        ]
    for j in (j for j in ENTIERS if j in set(e["jeu"])):
        g = e[e["jeu"] == j]
        pos, neg = (g.loc[g["y"] == c, "point"].nunique() for c in (1, 0))
        lignes += [
            f"**{j}** : {pos} points d'écoute avec positifs et {neg} sans, tirés entiers. "
            "Avec si peu de points, l'intervalle reste trop étroit et aucun n'est donné "
            "pour ce jeu seul.",
            "",
        ]
    mauvais = {j: f for j, f in a["fuites"].items() if f["fuite"]}
    if mauvais:
        d = " ; ".join(
            f"{j}, {f['fuite']} fichiers sur {f['fichiers']}, dont "
            f"{f['fuite_positifs']} positifs sur {f['positifs']}"
            for j, f in mauvais.items()
        )
        sains = [j for j in a["fuites"] if j not in mauvais]
        lignes += [
            "**Plan « point » non valable** là où un vrai point d'écoute était à la fois "
            f"appris et noté : {d}. L'AP par point d'écoute "
            + ("ne porte que sur " + ", ".join(sains) if sains else "n'est donc pas donnée")
            + ".",
            "",
        ]
    return lignes


def _tetes(a: dict) -> list[str]:
    """AP de chaque tête de la première vague, par encodeur ; ce qui se départage de Perch."""
    t, k = a["table"], a["comparaisons"]
    t = t[(t["vague"] == 1) & (t["encodeur"] != LOGITS)]
    if not len(t):
        return []
    signe = {}
    for r in k[k["significant_holm"]].itertuples():
        signe[r.combinaison] = (" +" if r.ecart > 0 else " −") + ("?" if r.au_seuil else "")
    lignes = [
        "",
        "### Chaque tête, par encodeur",
        "",
        f"AP de la première vague. « − » : moins bonne que {nommer(a['reference'])}".replace(
            "|", "·"
        )
        + ", « + » : meilleure, après correction de Holm ; « ? » : verdict au seuil, qui peut "
        "changer avec le hasard du tirage ; sans signe : "
        "l'écart n'est pas démontré. « — » : pas encore calculée.",
        "",
        "| Tête | " + " | ".join(nommer(x) for x in P.ENCODEURS) + " |",
        "|---|---|---|---|",
    ]
    ordre = t.groupby("tete")["ap"].max().sort_values(ascending=False).index
    for h in ordre:
        cases = [f"{x} | {h}" for x in P.ENCODEURS]
        lignes.append(
            f"| {h} | "
            + " | ".join(
                fr(float(t.at[c, "ap"])) + signe.get(c, "") if c in t.index else "—" for c in cases
            )
            + " |"
        )
    return lignes


def _encodeurs(a: dict) -> list[str]:
    x = a["encodeurs"]
    if not x["tetes"]:
        return []
    lignes = [
        "",
        "### Les encodeurs, à têtes égales",
        "",
        f"Moyenne des {x['tetes']} têtes de la première vague finies pour les trois "
        "encodeurs. Lecture ajoutée après les résultats, sans correction pour le nombre de "
        "comparaisons : elle décrit, elle ne démontre pas.",
        "",
        "| | AP ou écart | Intervalle | Têtes en sa faveur |",
        "|---|---|---|---|",
    ]
    for r in x["lignes"]:
        nom = nommer(r["encodeur"]) + (f" moins {nommer(r['moins'])}" if r["moins"] else "")
        lignes.append(
            f"| {nom} | {fr(r['valeur'])} | [{fr(r['bas'])} ; {fr(r['haut'])}] | "
            f"{r['tetes_premieres']} sur {x['tetes']} |"
        )
    return lignes


def _entendus(a: dict) -> list[str]:
    x = a["entendus"]
    if not x or not x["lignes"]:
        return []
    n, p = x["effectifs"], x["points"]
    lignes = [
        "",
        "### Perch a-t-il déjà entendu ces sons ?",
        "",
        f"Sur iNaturalist, {n['possible']} positifs ({p['possible']} points d'écoute) ont pu "
        f"être appris par Perch 2.0, et {n['neuf']} ({p['neuf']} points) ne l'ont sans doute "
        f"pas été : {x['apres']} mis en ligne après sa copie de mars 2025, d'autres sans "
        "la qualité « recherche », seule prise. AUC : chance qu'un positif passe devant un des "
        f"{n['negatif']} négatifs du jeu ; 0,5 = hasard.",
        "",
        "| Score | Positifs peut-être appris | Positifs sans doute jamais appris | Écart |",
        "|---|---|---|---|",
    ]
    for r in x["lignes"]:
        lignes.append(
            f"| {nommer(r['combinaison']).replace('|', '·')} | {fr(r['possible'])} "
            f"[{fr(r['possible_bas'])} ; {fr(r['possible_haut'])}] | {fr(r['neuf'])} "
            f"[{fr(r['neuf_bas'])} ; {fr(r['neuf_haut'])}] | {fr(r['ecart'])} "
            f"[{fr(r['bas'])} ; {fr(r['haut'])}] |"
        )
    return lignes


def resume(a: dict) -> str:
    """RESUME.md : ce que les chiffres disent, avec la méthode et les limites."""
    e, t, o = a["fichiers"], a["table"], a["optimisme"]
    reste = a["etats"][a["etats"]["etat"] != "fini"]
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
        *_manques(a, reste), *_corrections(a),
        f"**Limite** : {len(a['sources'])} publications seulement ; l'intervalle ne dit pas ce que "
        "donnerait une autre, ni une forêt de Guyane.", "",
    ]  # fmt: skip
    if un_a_un := [j for j in negatifs_un_a_un(e) if j not in ENTIERS]:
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
               + ("Provisoire : toutes ne sont pas finies." if len(reste) else
                  "Toutes les combinaisons prévues sont finies."),
               "", "## Écarts appariés", ""]  # fmt: skip
    k = a["comparaisons"]
    for vague, g in k.groupby("vague") if len(k) else []:
        sig = g[g["significant_holm"]].sort_values("ecart", ascending=False)
        face = f"à {nommer(a['reference'])}" if vague == 1 else "à la même tête sans l'ajout"
        mieux, moins = sig[sig["ecart"] > 0], sig[sig["ecart"] < 0]
        texte = (f"- Vague {int(vague)} : {len(g)} comparaisons {face}, sur "
                 f"{a['prevues'][int(vague)]} prévues ; après correction de Holm sur toutes celles "
                 "prévues (α = 0,05), "
                 f"{len(mieux)} meilleures et {len(moins)} moins bonnes")  # fmt: skip
        if n := int(sig["au_seuil"].sum()):
            texte += f", dont {n} au seuil"
        if len(mieux):
            texte += " ; meilleures : " + "; ".join(
                f"{nommer(r.combinaison)} (+{fr(r.ecart)}, {r.publications_gagnees} "
                f"publications sur {r.publications})" for r in mieux.head(10).itertuples()
            )  # fmt: skip
        lignes.append(texte + ".")
        if (seuil := g[g["au_seuil"]].sort_values("p_holm")).shape[0]:
            lignes.append(
                "  - Verdict au seuil, qui peut changer avec le hasard du tirage ; à ne pas "
                "compter comme démontré : "
                + " ; ".join(
                    f"{nommer(r.combinaison).replace('|', '·')} ({fr(r.ecart)}, p corrigée "
                    f"{fr(r.p_holm, 3)})" for r in seuil.itertuples()
                )
                + "."
            )  # fmt: skip
    if a["sans_base"]:
        lignes.append("- Sans comparaison, car la tête seule, ou l'un des encodeurs seuls, n'est "
                      f"pas finie ({len(a['sans_base'])}) : "
                      + " ; ".join(nommer(x).replace("|", "·") for x in a["sans_base"])
                      + ".")  # fmt: skip
    lignes += [*_tetes(a), *_encodeurs(a), *_entendus(a)]
    return "\n".join(lignes) + "\n"


def ecrire(a: dict, dossier: Path, texte: bool = True) -> None:
    dossier.mkdir(parents=True, exist_ok=True)
    tables = {
        "tableau": a["table"].reset_index(), "jeux": a["jeux"], "comparaisons": a["comparaisons"],
        "encodeurs": pd.DataFrame(a["encodeurs"]["lignes"]),
        "manques": a["etats"][a["etats"]["etat"] != "fini"],
    }  # fmt: skip
    for nom, d in tables.items():
        C.ecrire_atomique(dossier / f"{nom}.csv",
                          lambda p, d=d: d.to_csv(p, index=False, float_format="%.5g"))  # fmt: skip
    C.ecrire_json(dossier / "optimisme.json", a["optimisme"] | {
        "jeux_marques": a["marques"], "fuites_du_plan_point": a["fuites"],
        "deja_entendus": a["entendus"], "tirages": a["tirages"],
    })  # fmt: skip
    if texte:
        C.ecrire_atomique(dossier / "RESUME.md",
                          lambda p: p.write_text(resume(a), encoding="utf-8"))  # fmt: skip


def publier(a: dict, rapport: Path, tables: Path) -> None:
    """Tables dans `tables`/<Projet>/, et résumé à la place de la partie calculée du projet dans
    `rapport`, entre ses deux repères ; le reste du rapport, écrit à la main, n'est pas touché."""
    texte = rapport.read_text("utf-8")
    debut, fin = (f"<!-- {m} {a['projet']} : calculé, ne pas éditer -->" for m in ("début", "fin"))
    if texte.count(debut) != 1 or texte.count(fin) != 1:
        raise SystemExit(f"{rapport} : repères de {a['projet']} absents ou en double")
    avant, suite = texte.split(debut)
    apres = suite.split(fin)[1]
    bloc = "\n".join("#" + x if x.startswith("#") else x for x in resume(a).splitlines()[2:])
    ecrire(a, tables / a["projet"], texte=False)
    neuf = f"{avant}{debut}\n\n{bloc}\n\n{fin}{apres}"
    C.ecrire_atomique(rapport, lambda p: p.write_text(neuf, encoding="utf-8"))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--projet", required=True, choices=P.PROJETS)
    ap.add_argument("--tirages", type=int, default=TIRAGES)
    ap.add_argument("--sortie", type=Path, default=P.SORTIE, help="dossier du calcul, lu")
    ap.add_argument("--analyse", type=Path, default=ANALYSE, help="dossier des tables, écrit")
    ap.add_argument("--corrections", type=Path, default=L.CORRECTIONS,
                    help="dossier des corrections_<Projet>.csv")  # fmt: skip
    ap.add_argument("--fiches", type=Path, default=L.FICHES, help="fiches des sons d'iNaturalist")
    ap.add_argument(
        "--publier",
        action="store_true",
        help="écrire aussi resultats/<Projet>/ et la partie du projet de RAPPORT.md",
    )
    args = ap.parse_args()
    P.console_utf8()
    t0 = time.time()
    corrections = L.lire_corrections(args.corrections, args.projet)
    a = analyser(args.projet, args.sortie, args.tirages, corrections=corrections,
                 fiches=args.fiches, reprise=args.analyse / args.projet / "tirages")  # fmt: skip
    d = args.analyse / args.projet
    ecrire(a, d)
    if args.publier:
        publier(a, ICI / "RAPPORT.md", ICI / "resultats")
    print(f"{len(a['table'])} combinaisons, {time.time() - t0:.0f} s : {d}")


if __name__ == "__main__":
    main()
