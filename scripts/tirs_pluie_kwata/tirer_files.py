"""Files d'écoute des cibles tirs, pluie et kwata, tirées sur les logits Perch 2.0 par un plan
stratifié à probabilités d'inclusion connues (documentation/tirs-pluie-kwata/protocole.md).

Base de sondage : les fenêtres de 5 s des enregistrements déjà passés par
`scripts/encodage/logits_perch_v2.py`, un préfixe de son ordre aléatoire, donc un échantillon
aléatoire simple de n enregistrements sur les N du corpus. Pour chaque cible (`--plans`, JSON
rendu par le protocole) : un score par fenêtre (une colonne de logits, ou le max, la somme, la
différence de plusieurs), des strates en quantiles de ce score, n_h fenêtres tirées au hasard
sans remise dans chaque strate de N_h fenêtres. Probabilité d'inclusion d'une fenêtre :
π = n/N × n_h/N_h (DECISIONS, repondération de Horvitz–Thompson). En plus, des enregistrements
entiers tirés au hasard parmi les n (π = m/N).

Détecteur : `--detecteur` (nom ou chemin, défaut Blanci) ; sa configuration donne la base
(`paths.db`), le stock Perch 2.0 (celui du manifeste des logits, sinon celui de ses réglages :
chevauchement, amont), le dossier des logits (celui de l'extracteur) et le dossier
d'annotations. Écrit, pour chaque cible, la file `<cible>_<nom>/` dans `--dossier`, sinon dans
le projet du poste que nomme le plan (`<annotations du détecteur>/projets/<projet>/files_ecoute/`),
sinon dans les files du détecteur (`paths.queues`, ou `<annotations>/files_ecoute/`) :
- `candidats.csv` : la file du poste d'annotation (références seulement ; ordre mélangé, sans
  score, strate ni probabilité, pour une écoute à l'aveugle ; colonne `channel` : la piste lue
  par Perch, que le poste fait écouter) ;
- `LISEZMOI.md` : d'où vient la file ;
et, hors du poste pour ne pas lever l'aveugle, `--tirages/<cible>_<nom>/tirage.csv` : le plan,
ligne à ligne (fenêtre tirée, strate, score, N_h, n_h, π) ; défaut :
`documentation/tirs-pluie-kwata/tirages/` pour Blanci, `<rapports du détecteur>/tirages/` sinon.

Enregistrements écartés de la base de sondage (`--exclure` ; défaut : le jeu de test gelé
d'A. blanci, `detecteurs/Blanci/annotations/files_ecoute/test_v1`, pour Blanci, aucun pour un
autre détecteur ; le LISEZMOI nomme les fichiers) : une nouvelle annotation n'y touche pas au
test. N et n sont comptés sans eux : π vaut pour la base de sondage ainsi réduite.

Avec `une_fenetre_par_enregistrement`, une strate tire des fenêtres jusqu'à en avoir n_h
d'enregistrements différents (et différents de ceux des strates déjà tirées, de la plus haute à
la plus basse) : π n'est plus exactement n_h/N_h ; le nombre de fenêtres sautées est écrit
dans `tirage.csv` et le LISEZMOI. Une strate qui n'en trouve pas n_h (peu de longs fichiers :
hydrophone, AudioMoth en continu) arrête le tirage, avec le nombre trouvé : π aurait été
surestimé (S103 de l'audit de portabilité). Le LISEZMOI donne chaque strate du plan, vide
comprise, avec n_h demandé et n tiré.

    uv run python scripts/tirs_pluie_kwata/tirer_files.py --plans plans.json --nom perch_v1
    uv run python scripts/tirs_pluie_kwata/tirer_files.py --detecteur Kwata --plans plans.json
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import sqlite3
import sys
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

REPO = Path(__file__).resolve().parents[2]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))
CLES = ["recording_id", "rang", "window_id", "offset_s"]
FENETRE_S = 5.0  # sans manifeste des logits


def score(d: pd.DataFrame, spec: dict) -> pd.Series:
    cols = spec["colonnes"]
    absentes = [c for c in cols if c not in d.columns]
    if absentes:
        raise SystemExit(f"colonnes absentes des logits : {absentes}")
    f = spec["formule"]
    if f == "colonne":
        return d[cols[0]]
    if f == "max":
        return d[cols].max(axis=1)
    if f == "somme":
        return d[cols].sum(axis=1)
    if f == "difference":
        return d[cols[0]] - d[cols[1:]].max(axis=1)
    raise SystemExit(f"formule inconnue : {f}")


def bornes(strates: list[dict]) -> None:
    """Les strates doivent paver [0, 1] sans trou ni chevauchement."""
    s = sorted(strates, key=lambda x: x["quantile_bas"])
    if abs(s[0]["quantile_bas"]) > 1e-12 or abs(s[-1]["quantile_haut"] - 1) > 1e-12:
        raise SystemExit("les strates ne vont pas de 0 à 1")
    for a, b in zip(s, s[1:], strict=False):
        if abs(a["quantile_haut"] - b["quantile_bas"]) > 1e-12:
            raise SystemExit(f"trou ou chevauchement entre {a['nom']} et {b['nom']}")


def tirer(d: pd.DataFrame, plan: dict, rng: np.random.Generator, n_pref: int, n_corpus: int):
    """Fenêtres tirées (une ligne par fenêtre, avec sa strate et son π)."""
    s = score(d, plan["score"]).to_numpy()
    ordre = np.argsort(s, kind="stable")  # rang croissant du score
    n = len(s)
    lignes = []
    resume = []  # S103 : chaque strate, vide comprise (LISEZMOI)
    pris: set[str] = set()
    strates = sorted(plan["strates"], key=lambda x: -x["quantile_haut"])  # de la plus haute
    for st in strates:
        lo, hi = round(st["quantile_bas"] * n), round(st["quantile_haut"] * n)
        membres = ordre[lo:hi]
        n_h, big_n = int(st["n"]), len(membres)
        if n_h > big_n:
            raise SystemExit(f"{plan['cible']}/{st['nom']} : {n_h} demandés, {big_n} fenêtres")
        sautees = 0
        if plan.get("une_fenetre_par_enregistrement"):
            choix = []
            for i in rng.permutation(membres):
                if len(choix) >= n_h:  # n_h = 0 : rien (avant, toute la strate)
                    break
                rid = d["recording_id"].iat[i]
                if rid in pris:
                    sautees += 1
                    continue
                choix.append(i)
                pris.add(rid)
            if len(choix) < n_h:  # S103 : π = n/N × n_h/N_h serait faux, la strate tronquée
                distincts = d["recording_id"].iloc[membres].nunique()
                raise SystemExit(
                    f"{plan['cible']}/{st['nom']} : {n_h} enregistrements différents demandés, "
                    f"{len(choix)} trouvés ({big_n} fenêtres de {distincts} enregistrements, "
                    "dont ceux déjà pris par les strates plus hautes) : baisser n, ou retirer "
                    "une_fenetre_par_enregistrement (peu de longs fichiers : hydrophone, "
                    "AudioMoth en continu)"
                )
        else:
            choix = list(rng.choice(membres, size=n_h, replace=False))
        resume.append(
            {"strate": st["nom"], "n_h": n_h, "tires": len(choix), "N_h": big_n,
             "sautees": sautees if plan.get("une_fenetre_par_enregistrement") else None}
        )  # fmt: skip
        seuil_bas = float(s[membres[0]]) if big_n else np.nan
        seuil_haut = float(s[membres[-1]]) if big_n else np.nan
        for i in choix:
            lignes.append(
                {
                    "cible": plan["cible"],
                    "unite": "fenetre",
                    "recording_id": d["recording_id"].iat[i],
                    "window_id": d["window_id"].iat[i],
                    "fenetre_offset_s": float(d["offset_s"].iat[i]),
                    "strate": st["nom"],
                    "score": round(float(s[i]), 4),
                    "score_min_strate": round(seuil_bas, 4),
                    "score_max_strate": round(seuil_haut, 4),
                    "N_h": big_n,
                    "n_h": n_h,
                    "sautees_meme_enregistrement": sautees,
                    "prob_tirage": n_pref / n_corpus * n_h / big_n,
                }
            )
    m = int(plan.get("enregistrements_entiers") or 0)
    if m:
        ids = np.sort(d["recording_id"].unique())
        for rid in rng.choice(ids, size=m, replace=False):
            lignes.append(
                {
                    "cible": plan["cible"],
                    "unite": "enregistrement",
                    "recording_id": rid,
                    "strate": "enregistrement_entier",
                    "N_h": len(ids),
                    "n_h": m,
                    "prob_tirage": m / n_corpus,
                }
            )
    t = pd.DataFrame(lignes)
    if m:
        resume.append(
            {"strate": "enregistrement_entier", "n_h": m, "tires": m,
             "N_h": int(d["recording_id"].nunique()), "sautees": None}
        )  # fmt: skip
    t.attrs["strates"] = resume  # S103 : n_h demandé et n tiré de chaque strate du plan
    return t


def table_strates(strates: list[dict]) -> list[str]:
    """Lignes du tableau des strates du LISEZMOI : toutes celles du plan (`tirer`, attribut
    `strates`), vides comprises (S103 : une strate qui ne tirait rien disparaissait du
    LISEZMOI), avec n_h demandé et n tiré."""
    lignes = [
        "| strate | demandés (n_h) | tirés | N_h | fenêtres sautées (même enregistrement) |",
        "|---|---|---|---|---|",
    ]
    for st in strates:
        sautees = "" if st["sautees"] is None else st["sautees"]
        lignes.append(
            f"| {st['strate']} | {st['n_h']} | {st['tires']} | {st['N_h']} | {sautees} |"
        )
    return lignes


def stock_et_logits(a: argparse.Namespace, cfg: dict, db: Path) -> tuple[str, Path, float]:
    """(stock, dossier des logits, durée des fenêtres) : le dossier de `--logits`, sinon celui
    où l'extracteur range les logits du stock Perch 2.0 du détecteur (`--stock`, sinon celui de
    ses réglages, `pipeline.stock_of` : chevauchement, amont). Le stock vient du manifeste des
    logits (clé `encodeur`) quand il y en a un : B26 de l'audit de portabilité, un détecteur au
    chevauchement 0,7 (`perch_v2-bacpipe1.3.5@o70`) ne se joignait à aucune piste."""
    stock = a.stock
    if stock is None and a.logits is None:
        stock = stock_perch_du_detecteur(cfg, db)
    dossier = a.logits
    if dossier is None:  # même dossier que l'extracteur : paths.logits du détecteur (B20)
        from kit.core.config import config_path

        dossier = config_path(cfg, "logits") / stock
    dossier = dossier.resolve()
    manifeste = dossier / "manifeste.json"
    m = json.loads(manifeste.read_text(encoding="utf-8")) if manifeste.exists() else {}
    if m.get("encodeur"):
        if a.stock and a.stock != m["encodeur"]:
            raise SystemExit(
                f"--stock {a.stock} : les logits de {dossier} sont ceux du stock "
                f"{m['encodeur']} (manifeste.json)"
            )
        stock = m["encodeur"]
    if stock is None:
        raise SystemExit(f"{dossier} : pas de manifeste.json qui nomme le stock ; passer --stock")
    return stock, dossier, float(m.get("fenetre_s") or FENETRE_S)


def extracteur():
    """Module de l'extracteur des logits (`scripts/encodage/logits_perch_v2.py`), chargé une
    fois par son chemin (les scripts ne sont pas un paquet)."""
    if "logits_perch_v2" not in sys.modules:
        chemin = REPO / "scripts" / "encodage" / "logits_perch_v2.py"
        spec = importlib.util.spec_from_file_location("logits_perch_v2", chemin)
        module = importlib.util.module_from_spec(spec)
        sys.modules["logits_perch_v2"] = module
        spec.loader.exec_module(module)
    return sys.modules["logits_perch_v2"]


def stock_perch_du_detecteur(cfg: dict, db: Path) -> str:
    """Stock Perch 2.0 aux réglages du détecteur, celui de l'extracteur (`stock_du_detecteur`) :
    sans ligne `models` pour lui, le seul stock `perch_v2…` de la base (relecture du lot 11b :
    le repli sur `perch_v2-bacpipe1.3.5` cherchait les logits d'une autre version de bacpipe
    ailleurs que là où l'extracteur les range)."""
    return extracteur().stock_du_detecteur(cfg, db)


def pistes(con: sqlite3.Connection, stock: str, ids: list[str]) -> pd.DataFrame:
    """Enregistrements tirés et piste lue par le stock (`stock_channels`), indexés par
    `recording_id`. SystemExit qui nomme le stock et ceux de la base si un enregistrement des
    logits n'y a pas de piste (B26 : chemins, durées et pistes valaient NaN, puis TypeError)."""
    rec = pd.read_sql_query(
        "SELECT r.recording_id, r.path, r.site, r.mic_id, r.start_utc, r.duration_s, "
        "s.channel FROM recordings r JOIN stock_channels s USING (recording_id) "
        "WHERE s.encoder_id = ?",
        con,
        params=(stock,),
    ).set_index("recording_id")
    manquants = sorted(set(ids) - set(rec.index))
    if manquants:
        autres = [r[0] for r in con.execute("SELECT DISTINCT encoder_id FROM stock_channels")]
        raise SystemExit(
            f"{len(manquants)} enregistrements des logits sur {len(set(ids))} sans piste du stock "
            f"{stock} dans la base (ex. {manquants[0]}) ; stocks de la base : "
            f"{', '.join(sorted(autres)) or 'aucun'} ; passer --stock ou --logits"
        )
    return rec


def citer(chemin: Path) -> str:
    """Chemin cité dans le LISEZMOI : relatif au dépôt s'il y est, sinon tel quel (B27)."""
    try:
        return chemin.resolve().relative_to(REPO).as_posix()
    except ValueError:
        return chemin.resolve().as_posix()


def ecartes(exclure: list[Path], n_exclus: int) -> str:
    """Ligne des enregistrements écartés du LISEZMOI : les fichiers passés à `--exclure`, ou
    « aucun » (D23 : « test gelé d'A. blanci » était écrit pour tout détecteur)."""
    if not exclure:
        return f"{n_exclus} enregistrements écartés (`--exclure` : aucun fichier)"
    noms = ", ".join(f"`{citer(f)}`" for f in exclure)
    return f"{n_exclus} enregistrements écartés (`--exclure` : {noms})"


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--plans", type=Path, required=True, help="JSON : liste des plans par cible")
    p.add_argument("--nom", default="perch_v1", help="suffixe des files (<cible>_<nom>)")
    p.add_argument("--graine", type=int, default=20261204)
    p.add_argument(
        "--detecteur", default="blanci",
        help="détecteur (nom ou chemin) dont la configuration donne la base, le stock, les "
        "logits et le dossier d'annotations ; défaut : blanci",
    )  # fmt: skip
    p.add_argument("--config", type=Path, help="remplace le local.yaml du détecteur")
    p.add_argument(
        "--stock", help="stock Perch 2.0 des logits ; défaut : celui du manifeste des logits, "
        "sinon celui des réglages du détecteur",
    )  # fmt: skip
    p.add_argument("--logits", type=Path, help="défaut : le dossier de l'extracteur")
    p.add_argument("--db", type=Path, help="défaut : la base du détecteur (paths.db)")
    p.add_argument(
        "--dossier", type=Path,
        help="dossier des files ; défaut : files_ecoute/ du détecteur, ou du projet du poste "
        "que nomme le plan (`projet`) ; donné, il passe avant le projet du plan",
    )  # fmt: skip
    p.add_argument(
        "--tirages", type=Path,
        help="dossier des plans tirés (hors du poste) ; défaut : documentation/tirs-pluie-kwata/"
        "tirages pour Blanci, <rapports du détecteur>/tirages sinon",
    )  # fmt: skip
    p.add_argument(
        "--exclure", type=Path, nargs="*",
        help="CSV à colonne recording_id : enregistrements hors de la base de sondage ; défaut : "
        "le test gelé d'A. blanci pour Blanci, aucun sinon",
    )  # fmt: skip
    a = p.parse_args(argv)
    from kit.core import detecteurs
    from kit.core.config import config_path, load_config

    try:
        dossier_detecteur = detecteurs.detector_dir(a.detecteur)
    except detecteurs.DetecteurInconnu as erreur:
        raise SystemExit(f"--detecteur : {erreur}") from erreur
    # Le détecteur du processus : celui que lisent les modules du poste à leur import.
    os.environ[detecteurs.ENV_VAR] = str(dossier_detecteur)
    from kit.annotation.selection import queue_dir

    cfg = load_config(a.config, dossier_detecteur)
    blanci = cfg["detecteur"]["nom"] == "Blanci"
    db = (a.db or config_path(cfg, "db")).resolve()
    if not db.is_file():
        raise SystemExit(f"base introuvable : {db} (--db, ou paths.db du détecteur)")
    annotations = detecteurs.annotations_dir(cfg["detecteur"]["dossier"])
    dossier_files = a.dossier.resolve() if a.dossier else queue_dir(cfg)
    if a.tirages:
        tirages = a.tirages.resolve()
    elif blanci:
        tirages = REPO / "documentation/tirs-pluie-kwata/tirages"
    else:
        tirages = config_path(cfg, "reports") / "tirages"
    if a.exclure is None:
        test_v1 = annotations / "files_ecoute/test_v1/candidats.csv"
        a.exclure = [test_v1] if blanci else []
    exclure = [f.resolve() for f in a.exclure]
    stock, dossier_logits, fenetre_s = stock_et_logits(a, cfg, db)

    plans = json.loads(a.plans.read_text(encoding="utf-8"))
    plans = plans["plans"] if isinstance(plans, dict) else plans
    for plan in plans:
        bornes(plan["strates"])
    colonnes = list(dict.fromkeys(c for plan in plans for c in plan["score"]["colonnes"]))
    lots = sorted(dossier_logits.glob("lot_*.parquet"))
    if not lots:
        raise SystemExit(f"aucun lot de logits dans {dossier_logits} (--logits)")
    d = pd.concat([pd.read_parquet(f, columns=CLES + colonnes) for f in lots], ignore_index=True)
    ordre = pd.read_csv(dossier_logits / "ordre.csv", dtype={"recording_id": str})
    exclus: set[str] = set()
    for f in exclure:
        exclus |= set(pd.read_csv(f, dtype={"recording_id": str})["recording_id"])
    n_exclus = int(ordre["recording_id"].isin(exclus).sum())
    n_corpus = len(ordre) - n_exclus
    d = d[~d["recording_id"].isin(exclus)].reset_index(drop=True)
    n_pref = d["recording_id"].nunique()
    from kit.core.db import sqlite_uri

    con = sqlite3.connect(sqlite_uri(db, mode="ro"), uri=True, timeout=60)  # B36
    try:
        rec = pistes(con, stock, d["recording_id"].unique().tolist())
    finally:
        con.close()
    print(
        f"base de sondage : {n_pref} enregistrements sur {n_corpus}, {len(d)} fenêtres "
        f"({n_exclus} enregistrements écartés) ; stock {stock}, logits {dossier_logits}"
    )

    for k, plan in enumerate(plans):
        rng = np.random.default_rng(a.graine + k)
        t = tirer(d, plan, rng, n_pref, n_corpus)
        strates = t.attrs["strates"]
        t = t.join(rec, on="recording_id")
        avant, apres = float(plan["contexte_avant_s"]), float(plan["contexte_apres_s"])
        fen = t["unite"] == "fenetre"
        t["offset_s"] = np.where(fen, (t["fenetre_offset_s"] - avant).clip(lower=0), 0.0)
        fin = np.where(fen, t["fenetre_offset_s"] + fenetre_s + apres, t["duration_s"])
        t["dur_s"] = (np.minimum(fin, t["duration_s"]) - t["offset_s"]).round(2)
        t = t.sample(frac=1, random_state=a.graine + k).reset_index(drop=True)  # aveugle
        nom = f"{plan['cible']}_{a.nom}"
        racine = dossier_files
        if plan.get("projet") and not a.dossier:  # F49 : `--dossier` passe avant le projet
            racine = annotations / "projets" / plan["projet"] / "files_ecoute"
        dossier = racine / nom
        plan_dir = tirages / nom
        cand = pd.DataFrame(
            {
                "recording_id": t["recording_id"],
                "path": t["path"],
                "site": t["site"],
                "mic_id": t["mic_id"],
                "start_utc": t["start_utc"],
                "offset_s": t["offset_s"].round(2),
                "dur_s": t["dur_s"],
                "score": np.nan,
                "reason": nom,
                "source": "plan",
                "channel": t["channel"],
            }
        )
        lignes = [
            f"# File d'écoute « {nom} »",
            "",
            f"Écrite le {datetime.now():%d/%m/%Y à %H:%M} par "
            "`scripts/tirs_pluie_kwata/tirer_files.py` selon "
            "`documentation/tirs-pluie-kwata/protocole.md`. "
            f"{len(t)} extraits, {t['recording_id'].nunique()} enregistrements.",
            "",
            "`candidats.csv` ne contient que des références : le poste d'annotation retrouve "
            "l'audio sur les disques branchés, sur la piste lue par Perch (`channel`). Ordre "
            "mélangé, sans score ni strate, pour écouter à l'aveugle. Le plan est hors du "
            f"poste, dans `{citer(plan_dir)}/tirage.csv` (strate, score, "
            "N_h, n_h, probabilité d'inclusion) : ne pas l'ouvrir avant la fin de l'écoute.",
            "",
            "## Plan",
            "",
            f"- score : {plan['score']['formule']} de {', '.join(plan['score']['colonnes'])}",
            f"- logits : stock `{stock}`",
            f"- base de sondage : {n_pref} enregistrements sur {n_corpus} (préfixe de l'ordre "
            f"aléatoire, {n_pref / n_corpus:.1%}), {len(d)} fenêtres de {fenetre_s:g} s ; "
            + ecartes(exclure, n_exclus),
            f"- extrait : fenêtre tirée de {fenetre_s:g} s, plus {avant:g} s avant et "
            f"{apres:g} s après",
            f"- graine : {a.graine + k}",
            f"- justification : {plan.get('justification', '')}",
            "",
            "## Strates",
            "",
            *table_strates(strates),
            "",
            "## Sites",
            "",
            *[f"- {s} : {c}" for s, c in t["site"].value_counts().items()],
            "",
        ]
        # B27 : tout est prêt avant d'écrire ; la file et son LISEZMOI vont ensemble.
        dossier.mkdir(parents=True, exist_ok=True)
        plan_dir.mkdir(parents=True, exist_ok=True)
        cand.to_csv(dossier / "candidats.csv", index=False)
        (dossier / "LISEZMOI.md").write_text("\n".join(lignes), encoding="utf-8")
        t.to_csv(plan_dir / "tirage.csv", index=False)
        print(f"{nom} : {len(t)} extraits -> {dossier}")


if __name__ == "__main__":
    main()
