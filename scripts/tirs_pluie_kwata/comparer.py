# ruff: noqa: E501  (textes du rapport sur une ligne)
"""Comparaison des concurrents d'un détecteur sur ses jeux annotés importés : écrit `--sortie`,
par défaut `documentation/tirs-pluie-kwata/comparaison/<Détecteur>.md` pour Gunshot, Rain et
Kwata (comparaisons publiées) et `<rapports du détecteur>/comparaison/<Détecteur>.md` pour tout
autre détecteur (F45 : un rapport privé n'atterrit plus dans le dépôt public, une copie nommée
Kwata n'écrase plus celui de Kwata), sur le modèle de `documentation/modeles/comparaison.md`.

Plusieurs cibles : un rapport par cible (`<Détecteur>_<code>.md`), chacune jugée seule, ou celle
de `--cible` ; une cible en échec (sans concurrent, classe absente des logits, fichier illisible)
est dite, les autres sont faites, code 1 à la fin, comme `kit … fusion` (T4).

Vérité : les annotations des jeux importés dans la base du détecteur
(`scripts/tirs_pluie_kwata/preparer_jeux.py`, puis le clic 1). Provenance de chaque jeu : celle
que déclare le détecteur (`annotations.provenances` de son `detecteur.yaml`), sinon les tables
`SOURCES_PERCH` et `PROVENANCES` de ce script (jeux de Gunshot, Rain, Kwata). Concurrents :

1. **logits de Perch 2.0 sans entraînement** : la classe de la cible et sa variante, celles du
   bloc `modeles_fondation` de `cibles.yaml` (`labels.foundation_classes`), lues dans
   `<paths.logits>/<stock Perch>/` (`uv run python scripts/lancer.py <détecteur> perch_v2 logit`,
   toutes les fenêtres du stock) ;
2. **têtes sur embeddings, validation croisée par point** (site/micro) : les scores hors pli
   que le benchmark du clic 2 a rangés (`<reports>/oof/`). La logistique, et une autre tête
   seulement si ce benchmark la dit meilleure que la logistique après correction de Holm
   (`tetes_<stock>_comparaisons.csv`) : garder la meilleure AP sur les scores mêmes qu'on
   publie serait optimiste (S26 de l'audit de portabilité) ;
3. **logistique, jeu tenu à l'écart** : calculée ici, un pli par jeu (entraînée sur tous les
   autres jeux, notée sur celui-ci), chaque pli recalibré (Platt, sur des scores hors pli de
   son entraînement, comme `benchmark.fold_calibration: platt`) avant la mise bout à bout :
   un modèle par jeu, des scores sans échelle commune sinon (S23). C'est la mesure « hors
   site » : un jeu vient d'un autre lieu, d'autres micros, d'une autre équipe. Un seul jeu :
   pas de mesure hors jeu (S102).

Unités : le **fichier** (score = maximum de ses fenêtres ; positif s'il contient une fenêtre de
la cible), commun à tous les concurrents, seuls les fichiers notés par tous gardés, sans
les négatifs écoutés à moins de 95 % (leur maximum ne verrait que la partie écoutée, S4) ; et la
**fenêtre native** de chaque encodeur (Perch 5 s au pas de 2,5 s, BirdNET 3 s), qui ne se
compare pas d'un encodeur à l'autre. AP = précision moyenne ; intervalle à 95 % par tirage avec
remise des points (site/micro), `N_BOOT` tirages, « non interprétable » sous 5 points (S101).
Niveau du hasard de chaque concurrent : AP fichiers de ses scores de fenêtres permutés
(`N_PERMUTATIONS` fois) ; le maximum par fichier avantage les fichiers longs, et ce niveau
dépasse alors la part de positifs (S25). AP moyenne par jeu : chaque jeu évaluable compte
autant, intervalle par tirage avec remise des jeux à partir de 5 jeux (S23). Fausses alarmes à
rappel égal : pour chaque concurrent, le seuil qui trouve la part voulue des fichiers positifs,
puis le nombre de fichiers négatifs au-dessus (seuil lu sur ces données : outil de
comparaison, pas seuil d'usage).

    uv run python scripts/tirs_pluie_kwata/comparer.py --detecteur Gunshot
"""

from __future__ import annotations

import argparse
import os
import re
import sqlite3
import sys
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

RACINE = Path(__file__).resolve().parents[2]
_SEUILS = RACINE / "scripts" / "seuils_projets"
if str(_SEUILS) not in sys.path:
    sys.path.append(str(_SEUILS))
from points_savane import vrais_points  # noqa: E402

SORTIES = RACINE / "documentation" / "tirs-pluie-kwata" / "comparaison"
PUBLIES = ("Gunshot", "Rain", "Kwata")  # comparaisons publiées dans SORTIES (F45)
RAPPELS = (0.5, 0.8, 0.9, 0.95, 1.0)
N_BOOT = 1000
N_PERMUTATIONS = 200
MIN_UNITES = 5  # sous ce nombre de points ou de jeux, un intervalle ne s'interprète pas (S101)
MIN_ECOUTE = 0.95  # part écoutée sous laquelle un fichier négatif n'est pas jugé (S4)
CALIBRATION_SPLITS = 3  # sous-plis de la recalibration de chaque pli hors jeu (S23)
# Sources d'apprentissage de Perch 2.0 (`protocole.md`) et jeux qui en sont tirés (ESC-50 :
# extraits de Freesound, comme FSD50K) : scores de Perch optimistes sur eux. Clés normalisées
# (`cle`), reconnues en tête du nom du jeu : « inaturalist-2024 » est iNaturalist (S24).
SOURCES_PERCH = {
    "xenocanto": "xeno-canto",
    "inaturalist": "iNaturalist",
    "tierstimmenarchiv": "Tierstimmenarchiv",
    "fsd50k": "FSD50K",
    "freesound": "Freesound, d'où vient FSD50K",
    "esc50": "ESC-50, tiré de Freesound comme FSD50K",
}
# Jeux importés dont la provenance est connue et hors de ces sources
# (`documentation/tirs-pluie-kwata/jeux-importes.md`). Un jeu absent des deux listes est dit
# « provenance non déclarée » : jamais compté comme sûr (S24).
PROVENANCES = {
    "belize": "Katsis et al. 2022",
    "savane": "Wirén et Nordenram 2025",
    "vietnam": "Vu et al. 2024",
    "albufera": "EUSIPCO 2023",
    "hardrainbresil": "hardRain, Metcalf et al. 2020",
    "hardrainjava": "hardRain, Metcalf et al. 2020",
    "edansa": "EDANSA",
    "beambient": "CoarseSoundNet",
    "htsforest": "CoarseSoundNet",
    "xavier2024": "Xavier et al. 2024",
    "observationorg": "observation.org",
    "sauim": "Sauim (Manaus)",
}
NOMS_ENCODEURS = {
    "perch_v2": "Perch 2.0",
    "birdnet_v3_0": "BirdNET 3.0.1",
    "birdnet": "BirdNET 2.4",
    "audioprotopnet": "AudioProtoPNet",
}


def nom_encodeur(encoder_id: str) -> str:
    base = encoder_id.split("-")[0].split("@")[0]
    return NOMS_ENCODEURS.get(base, encoder_id)


def noms_encodeurs(encodeurs: list[str]) -> dict[str, str]:
    """Nom lisible de chaque stock. Deux stocks du même encodeur (recouvrement `@o70`, autre
    version de bacpipe) gardent ce qui les distingue : « Perch 2.0 (bacpipe1.3.5@o70) » (S28)."""
    base = {e: nom_encodeur(e) for e in encodeurs}
    doubles = {n for n in base.values() if list(base.values()).count(n) > 1}
    return {e: f"{n} ({e.split('-', 1)[-1]})" if n in doubles else n for e, n in base.items()}


def cle(jeu: str) -> str:
    """Nom de jeu normalisé : minuscules, sans tirets ni ponctuation (« xeno-canto » →
    « xenocanto »)."""
    return re.sub(r"[^0-9a-z]", "", str(jeu).lower())


def provenance(jeu: str, declarees: dict | None = None) -> tuple[str, str]:
    """(« perch », source) si le jeu vient des sources d'apprentissage de Perch 2.0,
    (« hors », source) si sa provenance est connue et ailleurs, (« inconnue », "") sinon.
    `declarees` : `annotations.provenances` du détecteur, `<jeu>: {source: …, perch: bool}` (ou
    `<jeu>: <source>`, hors de Perch), lu avant les tables du script (reste de S24)."""
    k = cle(jeu)
    for nom, decl in (declarees or {}).items():
        if cle(nom) == k:
            if isinstance(decl, dict):
                source = str(decl.get("source") or nom)
                return ("perch" if decl.get("perch") else "hors"), source
            return "hors", str(decl or nom)
    for prefixe, source in SOURCES_PERCH.items():
        if k.startswith(prefixe):
            return "perch", source
    if k in PROVENANCES:
        return "hors", PROVENANCES[k]
    return "inconnue", ""


def ap(y: np.ndarray, s: np.ndarray) -> float:
    from sklearn.metrics import average_precision_score

    y = np.asarray(y).astype(int)
    if not len(y) or y.min() == y.max():
        return float("nan")
    return float(average_precision_score(y, s))


def points_de_tirage(points: pd.Series, savane: np.ndarray) -> np.ndarray:
    """Points tirés avec remise pour l'intervalle. `savane` : lignes du jeu Savane (Gunshot
    publié seulement), dont les 18 noms « site/micro » de la base sont ramenés à cinq vrais
    points (`seuils_projets/points_savane.py`, n° 336), car les mêmes tirs y portent plusieurs
    noms ; ailleurs, et dans un autre détecteur, rien ne change."""
    out = points.astype(str).to_numpy(dtype=object)
    if savane.any():
        out[savane] = vrais_points("savane/" + points[savane].astype(str))
    return out


def ap_ic(t: pd.DataFrame, rng: np.random.Generator) -> tuple[float, float, float, int]:
    """(AP, borne basse, borne haute, tirages valides) : intervalle à 95 % par tirage avec
    remise des points (grappes). Un tirage sans les deux classes est écarté et compté ; moins
    de la moitié de valides : pas d'intervalle."""
    est = ap(t["y"], t["score"])
    groupes = {p: g.index.to_numpy() for p, g in t.groupby("point")}
    cles = list(groupes)
    vals = []
    for _ in range(N_BOOT):
        tir = rng.choice(len(cles), size=len(cles), replace=True)
        idx = np.concatenate([groupes[cles[i]] for i in tir])
        v = ap(t.loc[idx, "y"].to_numpy(), t.loc[idx, "score"].to_numpy())
        if not np.isnan(v):
            vals.append(v)
    if len(vals) < N_BOOT / 2:
        return est, float("nan"), float("nan"), len(vals)
    return est, float(np.quantile(vals, 0.025)), float(np.quantile(vals, 0.975)), len(vals)


def ap_par_jeu(f: pd.DataFrame) -> dict[str, float]:
    """AP fichiers de chaque jeu pris seul (NaN s'il n'a qu'une classe)."""
    return {j: ap(g["y"], g["score"]) for j, g in f.groupby("jeu")}


def moyenne_par_jeu(
    f: pd.DataFrame, rng: np.random.Generator
) -> tuple[float, float, float, int]:
    """(AP moyenne des jeux évaluables, borne basse, borne haute, nombre de jeux) : chaque jeu
    compte autant, quelle que soit sa taille, et ses scores ne sont jamais classés avec ceux
    d'un autre jeu (S23). Intervalle : tirage avec remise des jeux, seulement à partir de
    `MIN_UNITES` jeux évaluables (en dessous, l'intervalle ne dirait rien)."""
    valeurs = np.array([v for v in ap_par_jeu(f).values() if np.isfinite(v)])
    if not len(valeurs):
        return float("nan"), float("nan"), float("nan"), 0
    est = float(valeurs.mean())
    if len(valeurs) < MIN_UNITES:
        return est, float("nan"), float("nan"), len(valeurs)
    tirages = rng.choice(valeurs, size=(N_BOOT, len(valeurs)), replace=True).mean(axis=1)
    lo, hi = np.quantile(tirages, [0.025, 0.975])
    return est, float(lo), float(hi), len(valeurs)


def niveau_hasard(fenetres: pd.DataFrame, rng: np.random.Generator) -> tuple[float, dict]:
    """(AP fichiers d'un score au hasard, la même par jeu) : les scores de fenêtres du
    concurrent permutés entre toutes ses fenêtres, `N_PERMUTATIONS` fois, puis le maximum par
    fichier et l'AP, en moyenne. Un fichier long a plus de fenêtres, donc un maximum plus haut :
    quand les positifs sont plus longs (hardRain de 15 s contre des clips de 5 s), le hasard
    dépasse la part de positifs, à laquelle une AP se compare d'ordinaire (S25)."""
    codes, fichiers = pd.factorize(fenetres["recording_id"])
    ordre = np.argsort(codes, kind="stable")
    debuts = np.searchsorted(codes[ordre], np.arange(len(fichiers)))
    par_fichier = fenetres.groupby("recording_id").agg(y=("y", "max"), jeu=("jeu", "first"))
    par_fichier = par_fichier.loc[fichiers]
    y, jeux = par_fichier["y"].to_numpy(), par_fichier["jeu"].to_numpy()
    scores = fenetres["score"].to_numpy(dtype=float)
    globales, par_jeu = [], {j: [] for j in sorted(set(jeux))}
    for _ in range(N_PERMUTATIONS):
        maxima = np.maximum.reduceat(rng.permutation(scores)[ordre], debuts)
        globales.append(ap(y, maxima))
        for j in par_jeu:
            par_jeu[j].append(ap(y[jeux == j], maxima[jeux == j]))
    return float(np.nanmean(globales)), {
        j: float(np.nanmean(v)) if np.isfinite(v).any() else float("nan")
        for j, v in par_jeu.items()
    }


def fausses_alarmes(y: np.ndarray, s: np.ndarray, rappel: float) -> tuple[int, float]:
    pos = np.sort(s[y == 1])[::-1]
    neg = s[y == 0]
    if not len(pos) or not len(neg):
        return -1, float("nan")
    k = max(int(np.ceil(rappel * len(pos))) - 1, 0)
    n = int((neg >= pos[k]).sum())
    return n, n / len(neg)


def milliers(n: int) -> str:
    """« 1 000 » : espace entre les milliers."""
    return f"{n:,}".replace(",", " ")


def pourcent(x: float, d: int = 1) -> str:
    """« 62,9 % » : virgule décimale, espace avant le signe."""
    return f"{100 * x:.{d}f} %".replace(".", ",")


def fmt(x: float, d: int = 2) -> str:
    return "—" if x is None or np.isnan(x) else f"{x:.{d}f}".replace(".", ",")


def score_logits(d: pd.DataFrame, formule: str, cols: list[str]) -> pd.Series:
    if formule == "max":
        return d[cols].max(axis=1)
    return d[cols[0]] - d[cols[1:]].max(axis=1)


def fenetres_sans_logit(base: pd.DataFrame, logits: pd.DataFrame) -> int:
    """S116 de l'audit de portabilité : fenêtres du stock, dans les enregistrements dont les
    logits sont calculés, qui n'ont pas de logit (autre pas, autre grille) ; 0 si la jointure
    les garde toutes. Les enregistrements sans logits du tout (calcul en cours) ne comptent
    pas ici : ils sortent des fichiers communs, comptés à part (`ecartes_par_concurrent`)."""
    faits = base["recording_id"].isin(set(logits["recording_id"]))
    return int((faits & ~base["window_id"].isin(set(logits["window_id"]))).sum())


def ecartes_par_concurrent(fichiers: dict[str, pd.DataFrame], communs: set) -> dict[str, int]:
    """S110 de l'audit de portabilité : pour chaque concurrent, ses fichiers notés que la
    comparaison écarte parce qu'un autre concurrent ne les note pas (nouvelle campagne sans
    logits, stock incomplet) ; seuls les concurrents qui en perdent."""
    out = {c: len(set(f.index) - communs) for c, f in fichiers.items()}
    return {c: n for c, n in out.items() if n}


def tetes_designees(chemin: Path) -> list[str]:
    """Têtes que le benchmark du clic 2 dit meilleures que sa référence (la logistique) après
    correction de Holm, de la plus grande différence d'AP à la plus petite ; [] sans fichier
    de comparaisons."""
    if not chemin.exists():
        return []
    comp = pd.read_csv(chemin)
    if comp.empty or "significant_holm" not in comp or "head" not in comp:
        return []
    gagnantes = comp[comp["significant_holm"].astype(bool) & (comp["diff"] > 0)]
    return gagnantes.sort_values("diff", ascending=False)["head"].astype(str).tolist()


def main(argv: list[str] | None = None) -> list[Path]:
    """Le rapport de chaque cible comparée (`comparer`), dans l'ordre des cibles."""
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument(
        "--detecteur", required=True, help="nom d'un dossier de detecteurs/ (Gunshot…) ou chemin"
    )
    p.add_argument(
        "--cible", help="code de la cible à juger ; défaut : chacune, un rapport par cible"
    )
    p.add_argument("--config", type=Path, help="fichier local (défaut : celui du détecteur)")
    p.add_argument("--sans-hors-jeu", action="store_true", help="sauter la logistique hors jeu")
    p.add_argument(
        "--sortie", type=Path,
        help="rapport Markdown écrit ; défaut : documentation/tirs-pluie-kwata/comparaison/"
        "<nom>.md pour Gunshot, Rain et Kwata, <rapports du détecteur>/comparaison/<nom>.md sinon "
        "(<nom>_<code>.md à plusieurs cibles, comme pour --sortie sans --cible)",
    )  # fmt: skip
    p.add_argument(
        "--scores", type=Path,
        help="dossier du score de chaque fichier (fichiers.parquet) ; défaut : <rapports du "
        "détecteur>/comparaison, à changer quand ce disque est en lecture seule",
    )  # fmt: skip
    a = p.parse_args(argv)
    sys.path.insert(0, str(RACINE))
    from kit.core import detecteurs

    try:  # nom ou chemin ; le chemin suit dans les commandes suggérées (B25)
        dossier = detecteurs.detector_dir(a.detecteur)
    except detecteurs.DetecteurInconnu as error:
        raise SystemExit(str(error)) from error
    os.environ[detecteurs.ENV_VAR] = str(dossier)  # avant d'importer kit : cibles du détecteur
    from kit.core.config import load_config
    from kit.inputs.labels import TARGET_CODES, resolve_target
    from kit.pipeline import explain

    cfg = load_config(a.config, dossier)
    try:
        cibles = [resolve_target(a.cible)] if a.cible else list(TARGET_CODES)
    except ValueError as error:
        raise SystemExit(f"--cible : {error}") from error
    if len(cibles) == 1:
        return [comparer(a, cfg, dossier, cibles[0], a.sortie)]
    ecrits, echecs = [], []
    for code in cibles:
        print(f"— cible {code}")
        sortie = a.sortie and a.sortie.with_stem(f"{a.sortie.stem}_{code}")
        try:
            ecrits.append(comparer(a, cfg, dossier, code, sortie))
        except SystemExit as error:  # cible sans concurrent, logits à un autre pas…
            print(error)
            echecs.append(code)
        except ValueError as error:  # mêmes erreurs que `kit.cli._per_target` (F25)
            print(f"Erreur (cible {code}) : {explain(error)}")
            echecs.append(code)
        except OSError as error:
            print(
                f"Erreur (cible {code}) : écriture ou lecture impossible ({error}) : fichier "
                "ouvert ailleurs ?"
            )
            echecs.append(code)
        except KeyError as error:
            print(f"Erreur (cible {code}) : clé absente {error}")
            echecs.append(code)
    if echecs:
        raise SystemExit(f"{cfg['detecteur']['nom']} : cibles en échec : {', '.join(echecs)}")
    return ecrits


def comparer(
    a: argparse.Namespace, cfg: dict, dossier: Path, code: str, sortie: Path | None
) -> Path:
    """Compare les concurrents de la cible `code` et rend le rapport écrit (`sortie`, sinon le
    dossier par défaut du détecteur) ; SystemExit s'il n'y a aucun concurrent, ou si les logits
    ne vont pas avec le stock ou avec la cible."""
    from kit.core import detecteurs
    from kit.core.config import config_path
    from kit.evaluation.head_benchmark import benchmark_data
    from kit.evaluation.oof import load_oof
    from kit.heads.head import oof_scores
    from kit.inputs.labels import foundation_classes, target_part

    tp = target_part(code)  # « :<cible> » s'il y a plusieurs cibles : têtes de cette cible (T4)
    suffixe = target_part(code, "_")  # le même, pour un nom de fichier
    nom = cfg["detecteur"]["nom"]
    publie = nom in PUBLIES and dossier.resolve() == (detecteurs.DETECTORS_DIR / nom).resolve()
    if sortie is not None:
        sortie = sortie.resolve()
    elif publie:
        sortie = SORTIES / f"{nom}{suffixe}.md"
    else:
        sortie = config_path(cfg, "reports") / "comparaison" / f"{nom}{suffixe}.md"
    declarees = (cfg.get("annotations") or {}).get("provenances") or {}  # reste de S24
    # Textes du rapport : « nos sites » pour les trois détecteurs du projet (F45) ; `des_sites`
    # après « celles », « files d'écoute », « enregistrements ».
    sites = "nos sites" if publie else f"les sites où {nom} servira"
    des_sites = "de nos sites" if publie else f"des sites où {nom} servira"
    jeux_txt = "jeux publics" if publie else "jeux"
    appel = detecteurs.cli_name(dossier)  # « gunshot », ou le chemin entre guillemets
    db = config_path(cfg, "db")
    from kit.core.db import sqlite_uri

    con = sqlite3.connect(sqlite_uri(db, mode="ro"), uri=True, timeout=60)  # B36
    con.row_factory = sqlite3.Row
    encodeurs = [
        r[0] for r in con.execute("SELECT model_id FROM models WHERE kind = 'encoder' ORDER BY 1")
    ]
    jeux = pd.read_sql_query("SELECT recording_id, dataset AS jeu FROM recordings", con)
    if not encodeurs:
        raise SystemExit(f"{nom} : aucun stock d'embeddings (clic 2 pas lancé ?)")
    noms = noms_encodeurs(encodeurs)

    fenetres: dict[str, pd.DataFrame] = {}  # concurrent -> fenêtres natives notées
    evaluation: dict[str, str] = {}

    def ajouter(c: str, frame: pd.DataFrame, texte: str) -> None:
        if c in fenetres:  # deux stocks au même nom : l'un écraserait l'autre (S28)
            raise SystemExit(f"{nom} : deux concurrents s'appelleraient « {c} »")
        fenetres[c], evaluation[c] = frame, texte

    logits_lus = None
    hors_jeu: str | None = None  # pourquoi il n'y a pas de mesure hors jeu, s'il n'y en a pas
    non_montrees: list[str] = []  # têtes du clic 2 écartées (S26)
    try:
        oof = load_oof(cfg)
    except FileNotFoundError:
        oof = pd.DataFrame()
    for enc in encodeurs:
        try:
            data, X, _ = benchmark_data(con, cfg, enc, target=code)  # y de la cible seule
        except ValueError as e:
            print(f"{enc} : sauté ({e})")
            continue
        data = data.merge(jeux, on="recording_id", how="left").reset_index(drop=True)
        base = data[["window_id", "recording_id", "point", "jeu", "y", "listened"]]
        en = noms[enc]
        stock = f" ; stock `{enc}`"
        # 2. têtes du benchmark (validation croisée par point)
        if not oof.empty:
            src = oof[(oof["kind"] == "encoder_head") & oof["source"].str.startswith(f"{enc}/")
                      & oof["source"].str.endswith(tp)]  # fmt: skip
            if not src.empty:
                rapport = config_path(cfg, "reports") / (
                    f"tetes_{enc}{suffixe}_comparaisons.csv".replace(":", "_")
                )
                designees = [
                    t for t in tetes_designees(rapport) if f"{enc}/{t}{tp}" in set(src["source"])
                ]
                garder = {f"{enc}/logistic{tp}"} & set(src["source"])
                garder |= {f"{enc}/{t}{tp}" for t in designees[:1]}
                autres = sorted(set(src["source"]) - garder)
                if autres:
                    non_montrees.append(f"{en} : {len(autres)}")
                for s in sorted(garder):
                    tete = s.split("/", 1)[1].removesuffix(tp)
                    c = f"{en} + {tete} (CV par point)"
                    g = src[src["source"] == s]
                    plis = int(g.loc[g["fold"] >= 0, "fold"].nunique())
                    ajouter(
                        c,
                        base.merge(g[["window_id", "score"]], on="window_id"),
                        f"tête du benchmark du clic 2, scores hors pli ({plis} plis groupés par point)"
                        + (
                            " ; meilleure que la logistique après Holm (benchmark du clic 2)"
                            if tete != "logistic"
                            else ""
                        )
                        + stock,
                    )
        # 3. logistique, un jeu tenu à l'écart à la fois, chaque pli recalibré (S23)
        n_jeux = data["jeu"].nunique()
        if a.sans_hors_jeu:
            hors_jeu = "logistique hors jeu sautée à la demande (`--sans-hors-jeu`)"
        elif n_jeux < 2:
            hors_jeu = f"un seul jeu, {data['jeu'].iloc[0]} : pas de mesure hors jeu"
            print(f"{enc} : {hors_jeu}")
        else:
            try:
                h = oof_scores(
                    X,
                    data["y"].to_numpy(),
                    data["jeu"].to_numpy(),
                    n_splits=n_jeux,
                    method="logistic",
                    C_grid=cfg["head"]["C_grid"],
                    seed=cfg["head"]["seed"],
                    calibration="platt",
                    calibration_splits=CALIBRATION_SPLITS,
                )
                ajouter(
                    f"{en} + logistic (jeu tenu à l'écart)",
                    base.assign(score=h.values),
                    f"logistique entraînée sur les autres jeux ({len(h.folds)} plis, un par jeu), "
                    "chaque pli recalibré (Platt) avant la mise bout à bout" + stock,
                )
            except ValueError as e:
                hors_jeu = f"logistique hors jeu impossible ({e})"
                print(f"{enc} : {hors_jeu}")
        # 1. logits de Perch, sur les fenêtres de son stock
        spec = foundation_classes(enc, code)
        if enc.startswith("perch_v2") and spec:
            # même dossier que l'extracteur : paths.logits du détecteur (B11, B20)
            dossier_logits = config_path(cfg, "logits") / enc
            lots = sorted(dossier_logits.glob("lot_*.parquet"))
            if lots:
                lg = pd.concat([pd.read_parquet(f) for f in lots], ignore_index=True)
                logits_lus = len(lg)
                voulues = [spec["classe"], *(spec.get("variante") or {}).get("classes", [])]
                absentes = [c for c in dict.fromkeys(voulues) if c not in lg.columns]
                if absentes:  # cible ou classe ajoutée à cibles.yaml après l'extraction (T4)
                    raise SystemExit(
                        f"{nom}, cible {code} : {', '.join(absentes)} absente des logits de "
                        f"{dossier_logits} (classe de cibles.yaml ajoutée après l'extraction ?) ; "
                        "déplacer ou renommer ce dossier, puis les recalculer (uv run python "
                        f"scripts/lancer.py {appel} perch_v2 logit)"
                    )
                perdues = fenetres_sans_logit(base, lg)
                if perdues:  # S116 : jointure partielle, AP publiée sur une partie des fenêtres
                    total = int(base["recording_id"].isin(set(lg["recording_id"])).sum())
                    raise SystemExit(
                        f"{nom} : {perdues} fenêtres de {enc} sur {total} (enregistrements aux "
                        f"logits calculés) sans logit dans {dossier_logits} : logits calculés à "
                        "un autre pas ou sur une autre grille que le stock ; les recalculer sur "
                        f"toutes ses fenêtres (uv run python scripts/lancer.py {appel} perch_v2 "
                        "logit, dossier déplacé d'abord)"
                    )
                d = base.merge(lg.drop(columns=["recording_id"]), on="window_id")
                ajouter(
                    f"{en}, logit {spec['classe']} (sans entraînement)",
                    d[list(base.columns)].assign(score=d[spec["classe"]]),
                    "sortie du modèle telle quelle" + stock,
                )
                if "variante" in spec:
                    formule, cols = spec["variante"]["formule"], spec["variante"]["classes"]
                    quoi = "max" if formule == "max" else "différence"
                    ajouter(
                        f"{en}, {quoi} de {', '.join(cols)} (sans entraînement)",
                        d[list(base.columns)].assign(score=score_logits(d, formule, cols)),
                        "combinaison de sorties du modèle, sans entraînement" + stock,
                    )
            else:
                print(
                    f"pas de logits dans {dossier_logits} : uv run python scripts/lancer.py "
                    f"{appel} perch_v2 logit"
                )
    con.close()
    if not fenetres:
        raise SystemExit(f"{nom} : aucun concurrent à comparer")

    # Fichiers : maximum des fenêtres ; seuls ceux notés par tous les concurrents, sans les
    # négatifs écoutés en partie (leur maximum ne verrait que la partie écoutée, S4)
    fichiers = {
        c: f.groupby("recording_id").agg(
            score=("score", "max"),
            y=("y", "max"),
            point=("point", "first"),
            jeu=("jeu", "first"),
            listened=("listened", "min"),
        )
        for c, f in fenetres.items()
    }
    partiels = set()
    for f in fichiers.values():
        partiels |= set(f.index[(f["y"] == 0) & (f["listened"] < MIN_ECOUTE)])
    communs = set.intersection(*(set(f.index) for f in fichiers.values())) - partiels
    hors_communs = ecartes_par_concurrent(fichiers, communs | partiels)  # S110
    for c, n in hors_communs.items():
        print(f"{c} : {n} fichiers notés écartés, faute d'être notés par tous les concurrents")
    fichiers = {c: f.loc[sorted(communs)].reset_index() for c, f in fichiers.items()}
    ref = next(iter(fichiers.values()))
    savane = (ref["jeu"] == "savane").to_numpy() & (publie and nom == "Gunshot")
    unites = points_de_tirage(ref["point"], savane)
    rng = np.random.default_rng(20261207)
    resume, hasard = [], {}
    for c, f in fichiers.items():  # mêmes fichiers, même ordre : `unites` va avec chacun
        est, lo, hi, valides = ap_ic(f.assign(point=unites), rng)
        moy, mlo, mhi, n_eval = moyenne_par_jeu(f, rng)
        nf = fenetres[c]
        hasard[c] = niveau_hasard(nf[nf["recording_id"].isin(communs)], rng)
        fa, part = fausses_alarmes(f["y"].to_numpy(), f["score"].to_numpy(), 0.9)
        resume.append(
            (c, est, lo, hi, valides, hasard[c][0], moy, mlo, mhi, n_eval,
             ap(nf["y"], nf["score"]), len(nf), fa, part)
        )  # fmt: skip
    # Classement : AP moyenne par jeu, seule comparable entre tous les concurrents (S23)
    resume.sort(key=lambda r: (np.isnan(r[6]), -r[6] if not np.isnan(r[6]) else 0.0))

    n_pos = int(ref["y"].sum())
    ecartes = (
        f" {len(partiels)} fichiers négatifs écoutés à moins de {pourcent(MIN_ECOUTE, 0)} sont écartés : leur score ne verrait que la partie écoutée."
        if partiels
        else ""
    )
    if hors_communs:  # S110 : fichiers d'un concurrent qu'un autre ne note pas, dits
        ecartes += (
            " Fichiers notés mais écartés faute d'être notés par tous les concurrents : "
            + ", ".join(f"{c} {milliers(n)}" for c, n in hors_communs.items())
            + "."
        )
    n_points = pd.Series(unites).nunique()
    detail = ""
    if savane.any():
        noms_savane = ref.loc[savane, "point"].nunique()
        vrais = pd.Series(unites[savane]).nunique()
        detail = (
            f" (les {noms_savane} noms de la savane ramenés à ses {vrais} vrais points : "
            "deux séances de tir et trois dates d'orage)"
        )
    evaluables = sum(np.isfinite(v) for v in ap_par_jeu(ref.assign(score=0.0)).values())
    cv = any("CV par point" in c for c in fenetres)
    jeu_ecarte = any("jeu tenu à l'écart" in c for c in fenetres)
    lignes = [
        f"# Comparaison des concurrents de {nom} sur ses jeux annotés",
        "",
        f"Généré le {date.today():%d/%m/%Y} par `uv run python scripts/tirs_pluie_kwata/comparer.py --detecteur {appel}{f' --cible {code}' if suffixe else ''}` (ne pas éditer).{ecartes} Vérité : les annotations des {jeux_txt} importées dans la base de {nom} (cible `{code}`), jamais celles {des_sites}. AP = précision moyenne (aire sous la courbe précision-rappel) : aucune notion de seuil, elle résume le classement des scores ; une AP se compare au niveau du hasard (colonne « hasard » : l'AP du même concurrent quand ses scores de fenêtres sont permutés), qui s'écarte de la part de positifs quand positifs et négatifs n'ont pas le même nombre de fenêtres par fichier (plus haut si les positifs en ont plus, plus bas sinon). Unité commune : le fichier (score = maximum de ses fenêtres), {len(ref)} fichiers notés par tous les concurrents, dont {n_pos} positifs ({pourcent(n_pos / max(len(ref), 1), 0)}), {n_points} points{detail}, {ref['jeu'].nunique()} jeux, dont {evaluables} évaluables seuls (les deux classes).",
        "",
        f"**Réserve générale** : ces jeux ne sont pas {sites}. "
        + (
            "La validation croisée par point garde des points du même jeu de part et d'autre (même lieu, même équipe, même protocole) : elle est optimiste. "
            if cv
            else f"Aucune tête n'est encore évaluée en validation croisée par point (`uv run python scripts/lancer.py {appel} <encodeur> logistic`, puis relancer ce script). "
        )
        + (
            "La colonne « jeu tenu à l'écart » est la mesure hors site. "
            if jeu_ecarte
            else f"Pas de colonne « jeu tenu à l'écart » ({hors_jeu or 'aucune logistique hors jeu'}). "
        )
        + f"Le vrai juge reste les files d'écoute {des_sites} (`annotations/projets/`), une fois écoutées.",
        "",
        "## Résumé",
        "",
        "Classé par AP moyenne par jeu : chaque jeu évaluable compte autant, et les scores d'un jeu ne sont jamais classés avec ceux d'un autre. C'est la seule colonne comparable entre tous les concurrents : l'AP fichiers met bout à bout des scores de modèles différents quand le concurrent en a un par pli.",
        "",
        "| concurrent | évaluation | AP fichiers [IC 95 %] | hasard | AP moyenne par jeu [IC 95 %] (jeux) | AP fenêtres natives (fenêtres) | fausses alarmes à rappel 0,9 (fichiers) |",
        "|---|---|---|---|---|---|---|",
    ]
    for c, est, lo, hi, _, chance, moy, mlo, mhi, n_eval, apw, nw, fa, part in resume:
        fa_txt = "—" if fa < 0 else f"{milliers(fa)} ({pourcent(part)})"
        nw_txt = milliers(nw)
        lignes.append(
            f"| {c} | {evaluation[c]} | {fmt(est)} [{fmt(lo)} ; {fmt(hi)}] | {fmt(chance)} | {fmt(moy)} [{fmt(mlo)} ; {fmt(mhi)}] ({n_eval}) | {fmt(apw)} ({nw_txt}) | {fa_txt} |"
        )
    valides_min = min(r[4] for r in resume)
    lignes += [
        "",
        f"Intervalle de l'AP fichiers : tirage avec remise des {n_points} points, {milliers(N_BOOT)} tirages"
        + (
            f", dont jusqu'à {N_BOOT - valides_min} écartés (une seule classe dans le tirage)"
            if valides_min < N_BOOT
            else ""
        )
        + (
            f" ; avec moins de {MIN_UNITES} points, il n'est pas interprétable"
            if n_points < MIN_UNITES
            else ""
        )
        + f". Intervalle de l'AP moyenne par jeu : tirage avec remise des jeux évaluables, « — » sous {MIN_UNITES} jeux. Hasard : moyenne de {N_PERMUTATIONS} permutations. « — » quand l'AP n'est pas définie (une seule classe). Les fenêtres natives ne se comparent pas d'un encodeur à l'autre (durées différentes).",
        "",
        "## AP par jeu (fichiers)",
        "",
        "Chaque jeu seul, et entre parenthèses le niveau du hasard du concurrent sur ce jeu : « — » s'il n'a que des positifs ou que des négatifs.",
        "",
    ]
    jeux_l = sorted(ref["jeu"].unique())
    lignes += [
        "| concurrent | " + " | ".join(jeux_l) + " |",
        "|---|" + "---|" * len(jeux_l),
        "| fichiers (positifs) | "
        + " | ".join(
            f"{int((ref['jeu'] == j).sum())} ({int(ref.loc[ref['jeu'] == j, 'y'].sum())})"
            for j in jeux_l
        )
        + " |",
    ]
    for c, *_ in resume:
        par_jeu = ap_par_jeu(fichiers[c])
        cases = []
        for j in jeux_l:
            v = par_jeu.get(j, float("nan"))
            cases.append("—" if np.isnan(v) else f"{fmt(v)} ({fmt(hasard[c][1].get(j, np.nan))})")
        lignes.append(f"| {c} | " + " | ".join(cases) + " |")
    lignes += [
        "",
        "## Fausses alarmes à rappel égal (fichiers)",
        "",
        f"Pour chaque concurrent, seuil qui trouve la part indiquée des {n_pos} fichiers positifs, puis nombre de fichiers négatifs ({len(ref) - n_pos}) au-dessus.",
        "",
        "| concurrent | " + " | ".join(fmt(r) for r in RAPPELS) + " |",
        "|---|" + "---|" * len(RAPPELS),
    ]
    for c, *_ in resume:
        f = fichiers[c]
        cases = []
        for r in RAPPELS:
            n, part = fausses_alarmes(f["y"].to_numpy(), f["score"].to_numpy(), r)
            cases.append("—" if n < 0 else f"{milliers(n)} ({pourcent(part)})")
        lignes.append(f"| {c} | " + " | ".join(cases) + " |")
    sources = {j: provenance(j, declarees) for j in jeux_l}
    contamines = [
        j if cle(s) == cle(j) else f"{j} ({s})"
        for j, (k, s) in sources.items()
        if k == "perch"
    ]
    inconnus = [j for j, (k, _) in sources.items() if k == "inconnue"]
    perch = (
        f"sur les jeux qui en viennent ({', '.join(contamines)}), ses logits et ses embeddings ont pu entendre ces enregistrements mêmes, et sont optimistes."
        if contamines
        else f"aucun jeu de {nom} dont la provenance est connue n'en vient, à notre connaissance."
    )
    if inconnus:
        perch += f" Provenance non déclarée pour {', '.join(inconnus)} : à déclarer (`annotations.provenances` du `detecteur.yaml` de {nom}), un jeu issu de ces sources rendrait Perch optimiste."
    lignes += [
        "",
        "## Limites",
        "",
        (
            "- Les jeux publics ne ressemblent pas à nos enregistrements (micros, distances, forêt) : un bon classement ici ne promet rien sur nos sites."
            if publie
            else f"- Les jeux importés ne ressemblent pas forcément aux enregistrements {des_sites} (micros, distances, milieu) : un bon classement ici ne promet rien sur eux."
        ),
        "- Le seuil des fausses alarmes est lu sur les données évaluées : il compare les concurrents, il ne se déploie pas.",
        "- Perch 2.0 a appris sur xeno-canto, iNaturalist, le Tierstimmenarchiv et FSD50K (`protocole.md`) : " + perch,
        "- Doublons entre jeux : ceux aux mêmes octets, ou aux mêmes échantillons une fois décodés (WAV et FLAC), sont retirés à la préparation (`preparer_jeux.py`, voir `documentation/tirs-pluie-kwata/jeux-importes.md`), comme les fuites connues ; un même son réencodé avec perte (MP3 republié d'un site à l'autre) n'est pas détecté, et peut être appris dans un jeu et noté dans un autre.",
    ]
    if savane.any():
        lignes += [
            "- Savane : trois armes tirées dans le même enregistrement, pris à deux distances à la fois ; la base compte donc plusieurs fois les mêmes coups. L'intervalle tire ses vrais points entiers. Deux séances de tir disent pourtant très peu d'une troisième : aucun intervalle n'est donné pour la savane seule.",
        ]
        if cv:
            lignes.append(
                "- Les lignes « CV par point » viennent de plis faits avec les anciens noms : le même tir de savane y est des deux côtés d'un pli, et leur AP y est trop belle. Pour la logistique sur Perch 2.0, elle passe de 0,95 à 0,74 en savane quand les points sont corrigés (`documentation/tirs-pluie-kwata/jeux-importes.md`) ; les deux têtes BirdNET n'ont pas été recalculées. Les lignes « jeu tenu à l'écart » et « sans entraînement » ne dépendent pas de ces plis."
            )
    if non_montrees:
        lignes.append(
            f"- Têtes du clic 2 non montrées ({'; '.join(non_montrees)}) : seules la logistique et la tête que le benchmark du clic 2 dit meilleure qu'elle après correction de Holm, s'il y en a une, sont montrées. Garder la meilleure AP sur les scores mêmes qu'on publie serait optimiste : 12 têtes au hasard sur 30 fichiers en donnent une à 0,58 pour un hasard à 0,33."
        )
    if hors_jeu and jeu_ecarte:
        lignes.append(f"- Pas de mesure hors jeu pour certains encodeurs : {hors_jeu}.")
    if logits_lus is None:
        lignes.append("- Logits de Perch absents : pas de concurrent sans entraînement.")
    sortie.parent.mkdir(parents=True, exist_ok=True)
    sortie.write_text("\n".join(lignes) + "\n", encoding="utf-8")
    scores = a.scores or config_path(cfg, "reports") / "comparaison"
    scores.mkdir(parents=True, exist_ok=True)
    pd.concat([f.assign(concurrent=c) for c, f in fichiers.items()]).to_parquet(
        scores / f"fichiers{suffixe}.parquet", index=False
    )
    print(f"{sortie} : {len(fichiers)} concurrents, {len(ref)} fichiers")
    return sortie


if __name__ == "__main__":
    main()
