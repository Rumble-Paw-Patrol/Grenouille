"""Corrections des bases Gunshot, Rain et Kwata déjà importées, sans refaire inventaire ni encodage.

`produire` compare ce que la base d'un détecteur contient à ce que les recettes corrigées de
`preparer_jeux.py` donnent aujourd'hui pour les mêmes sources (colonne `source` de la
provenance), et écrit une table : une ligne par valeur à changer (`COLONNES`). La base est ouverte
en lecture seule.

`appliquer` copie la base, puis corrige **la copie**, jamais la base d'origine :
- `site`, `mic_id` : la ligne de `recordings` est changée. Chemin du fichier, identifiant et
  embeddings restent ; un nouvel inventaire saute les fichiers déjà connus et garde donc la
  correction (sauf réinventaire forcé, `--force`) ;
- `etiquette` : la base est en ajout seul, une nouvelle version de l'extrait est ajoutée
  (annotateur `correction-jeux`, raison en commentaire) ; l'ancienne reste lisible.
Chaque ancienne valeur est vérifiée avant : une seule qui ne correspond pas, et rien n'est gardé.

Ce que la table ne peut pas corriger, parce qu'il faut ranger d'autres sons, est dit par
`produire` : les M4A jamais importés et les clips du Vietnam à recouper à 3 s
(`documentation/tirs-pluie-kwata/jeux-importes.md`).

    uv run python scripts/tirs_pluie_kwata/corriger_bases.py produire --projet Kwata --sortie <d>
    uv run python scripts/tirs_pluie_kwata/corriger_bases.py appliquer --projet Kwata \\
        --corrections <d>/corrections_Kwata.csv --copie <d>/Kwata_corrigee.sqlite
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import shutil
import sqlite3
import sys
from collections.abc import Iterable
from pathlib import Path

import pandas as pd

REPO = Path(__file__).resolve().parents[2]
COLONNES = [
    "projet", "recording_id", "jeu", "champ", "ancienne", "nouvelle", "raison", "source",
]  # fmt: skip
CHAMPS = ("site", "mic_id", "etiquette")
ANNOTATEUR = "correction-jeux"
# (jeu, champ) : (raison, d'où on le sait). Un écart sans explication arrête `produire` : une
# recette changée par erreur ne doit pas devenir une correction.
_AUTEUR = (
    "point = pays / auteur : le numéro de l'AudioMoth n'est pas un auteur, et deux comptes qui "
    "partagent un même appareil font un seul point",
    "observations.csv (auteur) et numéro de série dans l'en-tête des WAV",
)
_SANS_LIEU = (
    "fiche sans lieu rangée sous « nan » : point de la bande d'origine si elle est dans le jeu, "
    "sinon lieu inconnu et auteur",
    "fiches.csv (lieu, author, notes)",
)
_SAUIM = (
    "lieu d'enregistrement : Sauim.wav vient du Bosque da Ciência, celui de Background.wav "
    "n'est pas donné",
    "README.md du dépôt Sauim, dossier records",
)
_HARDRAIN = (
    "« Clear » est la classe, pas un lieu : enregistreur relu dans le nom ; B261T8 et B261T9 "
    "sont un même enregistreur (79 fichiers identiques aux mêmes heures)",
    "manifeste.tsv (chemin, sha256)",
)
_HTS = (
    "un paquet est un lot d'annotation, pas un lieu (mêmes minutes dans plusieurs paquets) ; "
    "enregistreur inconnu",
    "noms des fichiers de train.csv, dev.csv, test.csv",
)
_SAVANE = (
    "point = séance : 10 et 50 m (150 et 350 m) sont deux prises des mêmes tirs, à décalage "
    "constant ; orages réunis par date",
    "secondes et dates écrites dans les noms de fichiers",
)
EXPLICATIONS = {
    ("inaturalist", "mic_id"): _AUTEUR,
    ("tierstimmenarchiv", "site"): _SANS_LIEU,
    ("tierstimmenarchiv", "mic_id"): _SANS_LIEU,
    ("tierstimmenarchiv", "etiquette"): (
        "extrait monté d'une bande déjà dans le jeu : compté deux fois, mis de côté (douteux)",
        "fiches.csv, notes « Mastered Recording - Original »",
    ),
    ("sauim", "site"): _SAUIM,
    ("hardrain-bresil", "site"): _HARDRAIN,
    ("hardrain-bresil", "mic_id"): _HARDRAIN,
    ("htsforest", "site"): _HTS,
    ("htsforest", "mic_id"): _HTS,
    ("savane", "site"): _SAVANE,
    ("savane", "mic_id"): _SAVANE,
    ("belize", "etiquette"): (
        "fond daté de la même seconde qu'un tir d'un autre enregistreur : douteux",
        "horodatage en hexadécimal au début du nom",
    ),
}


def charger_recettes():
    """Le module `preparer_jeux.py`, à côté de ce script."""
    if "tpk_preparer_jeux" in sys.modules:
        return sys.modules["tpk_preparer_jeux"]
    chemin = Path(__file__).with_name("preparer_jeux.py")
    spec = importlib.util.spec_from_file_location("tpk_preparer_jeux", chemin)
    module = importlib.util.module_from_spec(spec)
    sys.modules["tpk_preparer_jeux"] = module  # avant l'exécution : dataclass en a besoin
    spec.loader.exec_module(module)
    return module


def _journal_vide(base: Path) -> bool:
    wal = base.with_name(base.name + "-wal")
    return not wal.exists() or wal.stat().st_size == 0


def ouvrir(base: Path) -> sqlite3.Connection:
    """Base en lecture seule ; `immutable` quand son journal est vide, pour ne créer aucun
    fichier à côté d'elle."""
    from kit.core.db import sqlite_uri

    if not base.is_file():
        raise SystemExit(f"base introuvable : {base}")
    params: dict[str, str | int] = {"mode": "ro"}
    if _journal_vide(base):
        params["immutable"] = 1
    con = sqlite3.connect(sqlite_uri(base, **params), uri=True, timeout=60)
    con.row_factory = sqlite3.Row
    return con


def etat(con: sqlite3.Connection) -> pd.DataFrame:
    """Une ligne par enregistrement : recording_id, path, jeu, site, mic_id, duree_s, etiquette
    (celles encore valables, dernière version de chaque extrait, triées et jointes par « + »)."""
    from kit.inputs.dataset import current_intervals

    t = pd.read_sql_query(
        "SELECT recording_id, path, dataset AS jeu, site, mic_id, duration_s AS duree_s "
        "FROM recordings",
        con,
    )
    spans = pd.read_sql_query(
        "SELECT span_id, recording_id, start_s, end_s, created_at FROM spans", con
    )
    iv = pd.read_sql_query(
        "SELECT i.interval_id, i.span_id, i.start_s, i.end_s, i.label, s.recording_id "
        "FROM intervals i JOIN spans s USING (span_id)",
        con,
    )
    # Une seule version d'écoute (presque tous) : rien à départager
    revus = spans["recording_id"][spans["recording_id"].duplicated()].unique()
    revu = iv["recording_id"].isin(revus)
    valables = pd.concat(
        [iv[~revu], current_intervals(spans[spans["recording_id"].isin(revus)], iv[revu])]
    )
    labels = valables.groupby("recording_id")["label"].agg(lambda s: "+".join(sorted(set(s))))
    return t.assign(etiquette=t["recording_id"].map(labels).fillna(""))


def attendus(recettes, fichiers: Iterable) -> dict[str, object]:
    """{source citée à la provenance : `Fichier` de la recette}."""
    return {recettes.source_citee(f.src): f for f in fichiers}


def _etiquette(f, duree: float) -> str:
    """Étiquettes qu'un import de `f` donnerait, sans les intervalles vides ou d'un centième de
    seconde que l'import n'a pas rangés (fin d'un clip que son étiquette couvre déjà)."""
    garde = {lab for debut, fin, lab in f.lignes
             if (duree if fin is None else min(fin, duree)) - debut > 0.02}  # fmt: skip
    return "+".join(sorted(garde))


def comparer_base(
    projet: str, base: pd.DataFrame, provenance: pd.DataFrame, recettes, fichiers: Iterable
) -> tuple[pd.DataFrame, list[str]]:
    """(table des corrections, `COLONNES` ; ce qu'elle ne corrige pas). `base` : `etat` ;
    `provenance` : fichier, source. `SystemExit` pour un écart sans explication
    (`EXPLICATIONS`) : il se regarde à la main."""
    voulus = attendus(recettes, fichiers)
    source = dict(zip(provenance["fichier"].str.lower(), provenance["source"], strict=True))
    lignes, inconnus, restes = [], [], []
    vus = set()
    for r in base.itertuples():
        src = source.get(r.path.lower())
        f = voulus.get(src)
        if f is None:
            inconnus.append(r.path)
            continue
        vus.add(src)
        nouveau = {
            "site": recettes.slug(f.site),
            "mic_id": recettes.slug(f.micro),
            "etiquette": _etiquette(f, r.duree_s),
        }
        for champ in CHAMPS:
            ancien = getattr(r, champ)
            ancien = "" if ancien is None else str(ancien)
            if ancien == nouveau[champ]:
                continue
            if (r.jeu, champ) not in EXPLICATIONS:
                raise SystemExit(
                    f"{projet} : écart sans explication, {r.path}, {champ} : {ancien!r} en base, "
                    f"{nouveau[champ]!r} d'après la recette ; rien n'est écrit"
                )
            lignes.append(
                (projet, r.recording_id, r.jeu, champ, ancien, nouveau[champ],
                 *EXPLICATIONS[r.jeu, champ])
            )  # fmt: skip
    if inconnus:
        restes.append(
            f"{len(inconnus)} enregistrements de la base que la recette ne cite pas "
            f"(ex. {inconnus[0]})"
        )
    m4a = [s for s, f in voulus.items() if s not in vus and recettes.par_ffmpeg(f.src)]
    if m4a:
        restes.append(f"{len(m4a)} sons M4A jamais importés : à ranger (`--decodes`), puis clic 1")
    for jeu, duree in recettes.DUREES_FIXES.get(projet, {}).items():
        n = int(((base["jeu"] == jeu) & (base["duree_s"] > duree + 1e-3)).sum())
        if n:
            restes.append(f"{jeu} : {n} clips de plus de {duree:g} s, à recouper par un réimport")
    return pd.DataFrame(lignes, columns=COLONNES), restes


def corriger_copie(con: sqlite3.Connection, corrections: pd.DataFrame) -> dict[str, int]:
    """Corrige la base ouverte par `con`. `ValueError`, avant toute écriture, si un
    enregistrement manque ou si une ancienne valeur n'est pas celle de la base. Rend le nombre
    de valeurs changées par champ ; une valeur déjà corrigée est sautée (`deja_faites`)."""
    from kit.service import append_span

    avant = etat(con).set_index("recording_id")
    bilan = {c: 0 for c in CHAMPS} | {"deja_faites": 0}
    faire, refus = [], []
    for r in corrections.itertuples():
        if r.champ not in CHAMPS:
            refus.append(f"champ inconnu : {r.champ}")
        elif r.recording_id not in avant.index:
            refus.append(f"{r.recording_id} : absent de la base")
        elif (valeur := str(avant.at[r.recording_id, r.champ] or "")) == r.nouvelle:
            bilan["deja_faites"] += 1
        elif valeur != r.ancienne:
            refus.append(f"{r.recording_id}, {r.champ} : {valeur!r} en base, pas {r.ancienne!r}")
        else:
            faire.append(r)
    if refus:
        raise ValueError(f"{len(refus)} corrections refusées, rien d'écrit : {refus[0]}")
    for r in faire:
        if r.champ == "etiquette":
            span = con.execute(
                "SELECT MIN(start_s) AS a, MAX(end_s) AS b, MAX(other_label) AS autre, "
                "MAX(source) AS source FROM spans WHERE recording_id = ?",
                (r.recording_id,),
            ).fetchone()
            # Un seul intervalle d'un bout à l'autre : toutes les étiquettes corrigées ici sont
            # celles d'un fichier entier.
            append_span(
                con, r.recording_id, span["a"], span["b"],
                [(span["a"], span["b"], r.nouvelle)], span["autre"], span["source"],
                conditions={"comment": r.raison, "correction": "jeux-importes"},
                annotator=ANNOTATEUR,
            )  # fmt: skip
        else:
            con.execute(
                f"UPDATE recordings SET {r.champ} = ? WHERE recording_id = ?",  # champ de CHAMPS
                (r.nouvelle, r.recording_id),
            )
        bilan[r.champ] += 1
    con.commit()
    apres = etat(con).set_index("recording_id")
    for r in corrections.itertuples():
        if str(apres.at[r.recording_id, r.champ]) != r.nouvelle:
            raise ValueError(f"{r.recording_id}, {r.champ} : correction sans effet")
    return bilan


def appliquer(base: Path, corrections: pd.DataFrame, copie: Path) -> dict[str, int]:
    """Copie `base` en `copie`, puis corrige la copie (`corriger_copie`). `SystemExit` si `copie`
    existe ou est dans le dossier de la base ; en cas d'échec, la copie est effacée."""
    from kit.core.db import copy_database

    base, copie = Path(base).resolve(), Path(copie).resolve()
    if not base.is_file():
        raise SystemExit(f"base introuvable : {base}")
    if copie.parent == base.parent:
        raise SystemExit(f"{copie} : dans le dossier de la base d'origine ; en choisir un autre")
    if not copie.parent.is_dir():
        raise SystemExit(f"dossier de destination absent : {copie.parent}")
    if any(copie.with_name(copie.name + fin).exists() for fin in ("", "-wal", "-shm")):
        raise SystemExit(f"{copie} existe déjà : rien n'est écrit")
    try:
        if _journal_vide(base):
            shutil.copyfile(base, copie)
        else:  # base ouverte ailleurs : son journal compris
            copy_database(base, copie)
        con = sqlite3.connect(copie, timeout=30)
        con.row_factory = sqlite3.Row
        try:
            con.execute("PRAGMA journal_mode = DELETE")  # un seul fichier, facile à recopier
            con.execute("PRAGMA foreign_keys = ON")
            bilan = corriger_copie(con, corrections)
            sain = con.execute("PRAGMA quick_check").fetchone()[0]
            if sain != "ok":
                raise ValueError(f"copie abîmée : {sain}")
        finally:
            con.close()
    except BaseException:
        copie.unlink(missing_ok=True)
        raise
    return bilan


def lire_corrections(chemin: Path, projet: str) -> pd.DataFrame:
    t = pd.read_csv(chemin, dtype=str, keep_default_na=False)  # « nan » est une ancienne valeur
    manquent = [c for c in COLONNES if c not in t.columns]
    if manquent:
        raise SystemExit(f"{chemin} : colonnes absentes : {', '.join(manquent)}")
    autres = sorted(set(t["projet"]) - {projet})
    if autres:
        raise SystemExit(f"{chemin} : table du projet {', '.join(autres)}, pas de {projet}")
    return t


def configurer(projet: str) -> dict:
    """Configuration du détecteur ; fixe `KIT_DETECTEUR` avant que le kit ne lise ses cibles."""
    sys.path.insert(0, str(REPO))
    from kit.core import detecteurs

    dossier = detecteurs.detector_dir(projet)
    os.environ[detecteurs.ENV_VAR] = str(dossier)
    from kit.core.config import load_config

    return load_config(None, dossier)


def main(argv: list[str] | None = None) -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sous = ap.add_subparsers(dest="action", required=True)
    for nom, aide in (("produire", "écrire la table des corrections"),
                      ("appliquer", "corriger une copie de la base")):  # fmt: skip
        p = sous.add_parser(nom, help=aide)
        p.add_argument("--projet", required=True, choices=["Gunshot", "Rain", "Kwata"])
        p.add_argument("--base", type=Path, help="base lue ; défaut : celle du détecteur")
        if nom == "produire":
            p.add_argument("--sortie", type=Path, required=True, help="dossier de la table")
        else:
            p.add_argument("--corrections", type=Path, required=True)
            p.add_argument("--copie", type=Path, required=True, help="base corrigée, à créer")
    a = ap.parse_args(argv)
    cfg = configurer(a.projet)
    from kit.core.config import config_path, paths_root

    base = a.base or config_path(cfg, "db")
    if a.action == "appliquer":
        try:
            bilan = appliquer(base, lire_corrections(a.corrections, a.projet), a.copie)
        except ValueError as erreur:
            raise SystemExit(f"{a.projet} : {erreur}") from erreur
        print(f"{a.copie} : {json.dumps(bilan, ensure_ascii=False)} ; base d'origine intacte")
        return
    if not a.sortie.is_dir():
        raise SystemExit(f"dossier introuvable : {a.sortie}")
    recettes = charger_recettes()
    prov = pd.concat(
        [pd.read_csv(f) for f in sorted((paths_root(cfg) / "provenance").glob("*.csv"))]
    )
    con = ouvrir(base)
    try:
        table, restes = comparer_base(
            a.projet, etat(con), prov, recettes,
            (f for recette in recettes.PROJETS[a.projet] for f in recette()),
        )  # fmt: skip
    finally:
        con.close()
    chemin = a.sortie / f"corrections_{a.projet}.csv"
    table.to_csv(chemin, index=False, encoding="utf-8")
    print(f"{chemin} : {len(table)} valeurs, {table['recording_id'].nunique()} enregistrements")
    for (jeu, champ), n in table.groupby(["jeu", "champ"]).size().items():
        print(f"  {jeu}, {champ} : {n}")
    for reste in restes:
        print(f"  non corrigé par la table : {reste}")


if __name__ == "__main__":
    main()
