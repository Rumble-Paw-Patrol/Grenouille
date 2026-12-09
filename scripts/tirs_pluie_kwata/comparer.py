# ruff: noqa: E501  (textes du rapport sur une ligne)
"""Comparaison des concurrents d'un détecteur tirs, pluie ou kwata sur ses jeux annotés : écrit
`documentation/tirs-pluie-kwata/comparaison/<Détecteur>.md`, sur le modèle de
`documentation/modeles/comparaison.md` (Blancibird, Blanciperch, BlanciNet).

Vérité : les annotations des jeux publics importées dans la base du détecteur
(`scripts/tirs_pluie_kwata/preparer_jeux.py`, puis le clic 1). Concurrents :

1. **logits de Perch 2.0 sans entraînement** : la classe de la cible et sa variante, celles du
   bloc `modeles_fondation` de `cibles.yaml` (`labels.foundation_classes`), lues dans
   `<data>/logits/<stock Perch>/` (`uv run python scripts/lancer.py <Nom> perch_v2 logit`,
   toutes les fenêtres du stock) ;
2. **têtes sur embeddings, validation croisée par point** (site/micro, 5 plis) : les scores hors
   pli que le benchmark du clic 2 a rangés (`<reports>/oof/`), pour la logistique et la
   meilleure tête de chaque encodeur ;
3. **logistique, jeu tenu à l'écart** : calculée ici, un pli par jeu (entraînée sur tous les
   autres jeux, notée sur celui-ci). C'est la mesure « hors site » : un jeu vient d'un autre
   lieu, d'autres micros, d'une autre équipe.

Unités : le **fichier** (score = maximum de ses fenêtres ; positif s'il contient une fenêtre de
la cible), commun à tous les concurrents, seuls les fichiers notés par tous gardés ; et la
**fenêtre native** de chaque encodeur (Perch 5 s au pas de 2,5 s, BirdNET 3 s), qui ne se
compare pas d'un encodeur à l'autre. AP = précision moyenne ; intervalle à 95 % par tirage avec
remise des points (site/micro), `N_BOOT` tirages. Fausses alarmes à rappel égal : pour chaque
concurrent, le seuil qui trouve la part voulue des fichiers positifs, puis le nombre de
fichiers négatifs au-dessus (seuil lu sur ces données : outil de comparaison, pas seuil
d'usage).

    uv run python scripts/tirs_pluie_kwata/comparer.py --detecteur Gunshot
"""

from __future__ import annotations

import argparse
import os
import sqlite3
import sys
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

RACINE = Path(__file__).resolve().parents[2]
SORTIES = RACINE / "documentation" / "tirs-pluie-kwata" / "comparaison"
RAPPELS = (0.5, 0.8, 0.9, 0.95, 1.0)
N_BOOT = 1000
# Jeux qui viennent des sources d'apprentissage de Perch 2.0 (ESC-50 : extraits de Freesound,
# comme FSD50K, d'où un recouvrement possible) : scores de Perch optimistes sur eux.
CONTAMINES = {
    "inaturalist": "iNaturalist",
    "tierstimmenarchiv": "Tierstimmenarchiv",
    "esc50": "ESC-50, tiré de Freesound comme FSD50K",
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


def ap(y: np.ndarray, s: np.ndarray) -> float:
    from sklearn.metrics import average_precision_score

    y = np.asarray(y).astype(int)
    if y.min() == y.max():
        return float("nan")
    return float(average_precision_score(y, s))


def ap_ic(t: pd.DataFrame, rng: np.random.Generator) -> tuple[float, float, float]:
    """AP et intervalle à 95 % par tirage avec remise des points (grappes)."""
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
        return est, float("nan"), float("nan")
    return est, float(np.quantile(vals, 0.025)), float(np.quantile(vals, 0.975))


def fausses_alarmes(y: np.ndarray, s: np.ndarray, rappel: float) -> tuple[int, float]:
    pos = np.sort(s[y == 1])[::-1]
    neg = s[y == 0]
    if not len(pos) or not len(neg):
        return -1, float("nan")
    k = max(int(np.ceil(rappel * len(pos))) - 1, 0)
    n = int((neg >= pos[k]).sum())
    return n, n / len(neg)


def fmt(x: float, d: int = 2) -> str:
    return "—" if x is None or np.isnan(x) else f"{x:.{d}f}".replace(".", ",")


def score_logits(d: pd.DataFrame, formule: str, cols: list[str]) -> pd.Series:
    if formule == "max":
        return d[cols].max(axis=1)
    return d[cols[0]] - d[cols[1:]].max(axis=1)


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--detecteur", required=True, help="Gunshot, Rain ou Kwata")
    p.add_argument("--config", type=Path, help="fichier local (défaut : celui du détecteur)")
    p.add_argument("--sans-hors-jeu", action="store_true", help="sauter la logistique hors jeu")
    a = p.parse_args()
    os.environ["KIT_DETECTEUR"] = a.detecteur  # avant d'importer kit : cibles du détecteur
    sys.path.insert(0, str(RACINE))
    from kit.core.config import config_path, load_config
    from kit.evaluation.head_benchmark import benchmark_data
    from kit.evaluation.oof import load_oof
    from kit.heads.head import oof_scores
    from kit.inputs.labels import TARGET_CODES, foundation_classes

    cfg = load_config(a.config, a.detecteur)
    nom = cfg["detecteur"]["nom"]
    code = TARGET_CODES[0]
    db = config_path(cfg, "db")
    con = sqlite3.connect(f"file:{db.as_posix()}?mode=ro", uri=True, timeout=60)
    con.row_factory = sqlite3.Row
    encodeurs = [
        r[0] for r in con.execute("SELECT model_id FROM models WHERE kind = 'encoder' ORDER BY 1")
    ]
    jeux = pd.read_sql_query("SELECT recording_id, dataset AS jeu FROM recordings", con)
    if not encodeurs:
        raise SystemExit(f"{nom} : aucun stock d'embeddings (clic 2 pas lancé ?)")

    fenetres: dict[str, pd.DataFrame] = {}  # concurrent -> fenêtres natives notées
    evaluation: dict[str, str] = {}
    logits_lus = None
    try:
        oof = load_oof(cfg)
    except FileNotFoundError:
        oof = pd.DataFrame()
    for enc in encodeurs:
        try:
            data, X, _ = benchmark_data(con, cfg, enc)
        except ValueError as e:
            print(f"{enc} : sauté ({e})")
            continue
        data = data.merge(jeux, on="recording_id", how="left").reset_index(drop=True)
        base = data[["window_id", "recording_id", "point", "jeu", "y"]]
        en = nom_encodeur(enc)
        # 2. têtes du benchmark (validation croisée par point)
        if not oof.empty:
            src = oof[(oof["kind"] == "encoder_head") & oof["source"].str.startswith(f"{enc}/")]
            if not src.empty:
                aps = {
                    s: ap(g["y"].to_numpy(), g["score"].to_numpy())
                    for s, g in src.groupby("source")
                }
                garder = {f"{enc}/logistic"} & set(aps)
                meilleure = max(aps, key=lambda s: -1 if np.isnan(aps[s]) else aps[s])
                garder.add(meilleure)
                for s in sorted(garder):
                    tete = s.split("/", 1)[1]
                    c = f"{en} + {tete} (CV par point)"
                    g = src[src["source"] == s][["window_id", "score"]]
                    fenetres[c] = base.merge(g, on="window_id")
                    evaluation[c] = (
                        "tête du benchmark du clic 2, scores hors pli (5 plis groupés par point)"
                        + (" ; meilleure tête de l'encodeur" if s == meilleure else "")
                    )
        # 3. logistique, un jeu tenu à l'écart à la fois
        n_jeux = data["jeu"].nunique()
        if not a.sans_hors_jeu and n_jeux >= 2:
            try:
                h = oof_scores(
                    X,
                    data["y"].to_numpy(),
                    data["jeu"].to_numpy(),
                    n_splits=n_jeux,
                    method="logistic",
                    C_grid=cfg["head"]["C_grid"],
                    seed=cfg["head"]["seed"],
                )
                c = f"{en} + logistic (jeu tenu à l'écart)"
                fenetres[c] = base.assign(score=h.values)
                evaluation[c] = (
                    f"logistique entraînée sur les autres jeux ({n_jeux} plis, un par jeu)"
                )
            except ValueError as e:
                print(f"{enc} : logistique hors jeu impossible ({e})")
        # 1. logits de Perch, sur les fenêtres de son stock
        spec = foundation_classes(enc, code)
        if enc.startswith("perch_v2") and spec:
            dossier = db.parents[1] / "logits" / enc
            lots = sorted(dossier.glob("lot_*.parquet"))
            if lots:
                lg = pd.concat([pd.read_parquet(f) for f in lots], ignore_index=True)
                logits_lus = len(lg)
                d = base.merge(lg.drop(columns=["recording_id"]), on="window_id")
                c = f"{en}, logit {spec['classe']} (sans entraînement)"
                fenetres[c] = d[list(base.columns)].assign(score=d[spec["classe"]])
                evaluation[c] = "sortie du modèle telle quelle"
                if "variante" in spec:
                    formule, cols = spec["variante"]["formule"], spec["variante"]["classes"]
                    quoi = "max" if formule == "max" else "différence"
                    c = f"{en}, {quoi} de {', '.join(cols)} (sans entraînement)"
                    fenetres[c] = d[list(base.columns)].assign(score=score_logits(d, formule, cols))
                    evaluation[c] = "combinaison de sorties du modèle, sans entraînement"
            else:
                print(
                    f"pas de logits dans {dossier} : uv run python scripts/lancer.py {nom} "
                    "perch_v2 logit"
                )
    con.close()
    if not fenetres:
        raise SystemExit(f"{nom} : aucun concurrent à comparer")

    # Fichiers : maximum des fenêtres ; seuls ceux notés par tous les concurrents
    fichiers = {
        c: f.groupby("recording_id").agg(
            score=("score", "max"), y=("y", "max"), point=("point", "first"), jeu=("jeu", "first")
        )
        for c, f in fenetres.items()
    }
    communs = set.intersection(*(set(f.index) for f in fichiers.values()))
    fichiers = {c: f.loc[sorted(communs)].reset_index() for c, f in fichiers.items()}
    ref = next(iter(fichiers.values()))
    rng = np.random.default_rng(20261207)
    resume = []
    for c, f in fichiers.items():
        est, lo, hi = ap_ic(f, rng)
        nf = fenetres[c]
        fa, part = fausses_alarmes(f["y"].to_numpy(), f["score"].to_numpy(), 0.9)
        resume.append((c, est, lo, hi, ap(nf["y"], nf["score"]), len(nf), fa, part))
    resume.sort(key=lambda r: -1 if np.isnan(r[1]) else -r[1])

    n_pos = int(ref["y"].sum())
    lignes = [
        f"# Comparaison des concurrents de {nom} sur ses jeux annotés",
        "",
        f"Généré le {date.today():%d/%m/%Y} par `uv run python scripts/tirs_pluie_kwata/comparer.py --detecteur {nom}` (ne pas éditer). Vérité : les annotations des jeux publics importées dans la base de {nom} (cible `{code}`), jamais celles de nos sites. AP = précision moyenne (aire sous la courbe précision-rappel) : aucune notion de seuil, elle résume le classement des scores ; une AP se compare à la part de positifs (ce qu'obtiendrait un tirage au hasard). Unité commune : le fichier (score = maximum de ses fenêtres), {len(ref)} fichiers notés par tous les concurrents, dont {n_pos} positifs ({n_pos / max(len(ref), 1):.0%}), {ref['point'].nunique()} points, {ref['jeu'].nunique()} jeux.",
        "",
        "**Réserve générale** : ces jeux ne sont pas nos sites. "
        + (
            "La validation croisée par point garde des points du même jeu de part et d'autre (même lieu, même équipe, même protocole) : elle est optimiste. "
            if any("CV par point" in c for c in fenetres)
            else f"Aucune tête n'est encore évaluée en validation croisée par point (`uv run python scripts/lancer.py {nom} <encodeur> logistic`, puis relancer ce script). "
        )
        + "La colonne « jeu tenu à l'écart » est la mesure hors site. Le vrai juge reste les files d'écoute de nos sites (`annotations/projets/`), une fois écoutées.",
        "",
        "## Résumé",
        "",
        "| concurrent | évaluation | AP fichiers [IC 95 %] | AP fenêtres natives (fenêtres) | fausses alarmes à rappel 0,9 (fichiers) |",
        "|---|---|---|---|---|",
    ]
    for c, est, lo, hi, apw, nw, fa, part in resume:
        fa_txt = "—" if fa < 0 else f"{fa} ({part:.1%})".replace(".", ",")
        nw_txt = f"{nw:,}".replace(",", " ")
        lignes.append(
            f"| {c} | {evaluation[c]} | {fmt(est)} [{fmt(lo)} ; {fmt(hi)}] | {fmt(apw)} ({nw_txt}) | {fa_txt} |"
        )
    lignes += [
        "",
        f"Intervalle : tirage avec remise des {ref['point'].nunique()} points, {N_BOOT} tirages ; « — » quand l'AP n'est pas définie (une seule classe). Les fenêtres natives ne se comparent pas d'un encodeur à l'autre (durées différentes).",
        "",
        "## AP par jeu (fichiers)",
        "",
        "Chaque jeu seul : « — » s'il n'a que des positifs ou que des négatifs.",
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
        f = fichiers[c]
        lignes.append(
            f"| {c} | "
            + " | ".join(
                fmt(ap(f.loc[f["jeu"] == j, "y"], f.loc[f["jeu"] == j, "score"])) for j in jeux_l
            )
            + " |"
        )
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
            cases.append("—" if n < 0 else f"{n} ({part:.1%})".replace(".", ","))
        lignes.append(f"| {c} | " + " | ".join(cases) + " |")
    lignes += [
        "",
        "## Limites",
        "",
        "- Les jeux publics ne ressemblent pas à nos enregistrements (micros, distances, forêt) : un bon classement ici ne promet rien sur nos sites.",
        "- Le seuil des fausses alarmes est lu sur les données évaluées : il compare les concurrents, il ne se déploie pas.",
        "- Perch 2.0 a appris sur xeno-canto, iNaturalist, le Tierstimmenarchiv et FSD50K (`protocole.md`) : "
        + (
            f"sur les jeux qui en viennent ({', '.join(contamines)}), ses logits et ses embeddings ont pu entendre ces enregistrements mêmes, et sont optimistes."
            if (contamines := [v for k, v in CONTAMINES.items() if k in set(ref["jeu"])])
            else f"aucun jeu de {nom} n'en vient, à notre connaissance."
        ),
        "- Les doublons entre jeux et les fuites connues sont traités à la préparation (`preparer_jeux.py`, voir `documentation/tirs-pluie-kwata/jeux-importes.md`).",
    ]
    if logits_lus is None:
        lignes.append("- Logits de Perch absents : pas de concurrent sans entraînement.")
    SORTIES.mkdir(parents=True, exist_ok=True)
    sortie = SORTIES / f"{nom}.md"
    sortie.write_text("\n".join(lignes) + "\n", encoding="utf-8")
    scores = config_path(cfg, "reports") / "comparaison"
    scores.mkdir(parents=True, exist_ok=True)
    pd.concat([f.assign(concurrent=c) for c, f in fichiers.items()]).to_parquet(
        scores / "fichiers.parquet", index=False
    )
    print(f"{sortie} : {len(fichiers)} concurrents, {len(ref)} fichiers")


if __name__ == "__main__":
    main()
