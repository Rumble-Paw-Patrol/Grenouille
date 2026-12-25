"""Importe un Excel de détections BlanciNet (Biophonia) dans la base, sous le modèle `blancinet`.

Même forme que l'import de `All_detections_blancinet_v0.1.0_dataset1BV.xlsx` (22/09/2026) :
- une fenêtre de 3 s par ligne (`windows`, identifiant `<enregistrement>:<début>`), créée si
  elle n'existe pas ; l'enregistrement est celui dont le nom de fichier, sans le préfixe
  numérique de Biophonia (`1234567-2la00001_20260101_070000.flac`), donne le `recording_id`
  (`recording_id_for`) ; il doit être inventorié, sinon l'import s'arrête ;
- son score dans `scores` (`model_id = 'blancinet'`) ; une fenêtre déjà scorée par
  `blancinet` est laissée telle quelle (le fichier peut être relu sans doublon) ;
- la vérification à l'écoute de Biophonia, s'il y en a une, en label `source = 'import'`,
  annotateur « Biophonia » : vrai → `blanci`, faux → la classe de la remarque (`FAUX`), la
  remarque en espèce et en commentaire, `previous_model_score` = le score BlanciNet. Les labels
  ne s'écrasent jamais : une vérification déjà importée pour la fenêtre n'est pas reprise.
- la fiche du modèle `blancinet` garde la liste des fichiers importés et le total de fenêtres.

Tout se fait dans une transaction ; `--essai` montre ce qui serait écrit sans rien écrire.

    uv run python scripts/comparaison_biophonia/importer_blancinet.py <fichier.xlsx> [--essai]
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

import pandas as pd

os.environ.setdefault("KIT_DETECTEUR", "Blanci")  # détecteur du script (n° 228)
from kit.core.config import config_path, default_user_config, load_config
from kit.core.db import connect, model_params, recording_id_for, utc_now, window_id_for
from kit.core.detecteurs import detector_name

MODELE = "blancinet"
# Remarque d'une fenêtre fausse → (classe, espèce), comme à l'import de dataset1.
FAUX = {
    "fourmilier tacheté": ("bird", "Fourmilier tacheté"),
    "allobates femoralis": ("amphibian", "Allobates femoralis"),
    "adenomera andreae": ("amphibian", "Adenomera andreae"),
}
VRAI = {"true", "1", "1.0", "v", "vrai"}
FAUX_VALEURS = {"false", "0", "0.0", "f", "faux"}


def lire(fichier: Path) -> pd.DataFrame:
    """Les lignes de l'Excel, avec `recording_id`, `window_id`, `verif` (True, False, None) et
    `remarque`."""
    d = pd.read_excel(fichier)
    verif = next((c for c in d.columns if str(c).lower() in ("v/f", "vérification")), None)
    remarque = next((c for c in d.columns if str(c).lower() in ("remarques", "colonne1")), None)
    nom = d["file_s3_key"].str.split("-", n=1).str[1]
    d["recording_id"] = nom.map(recording_id_for)
    d["window_id"] = [
        window_id_for(r, float(s), float(e - s))
        for r, s, e in zip(d["recording_id"], d["start_time"], d["end_time"], strict=True)
    ]
    v = d[verif].astype(str).str.strip().str.lower() if verif else pd.Series("nan", d.index)
    d["verif"] = v.map(lambda x: True if x in VRAI else False if x in FAUX_VALEURS else None)
    d["remarque"] = d[remarque].where(d[remarque].notna(), None) if remarque else None
    return d


def label_de(ligne) -> tuple[str, str | None]:
    """(label, espèce) d'une fenêtre vérifiée."""
    if ligne.verif:
        return "blanci", "Anomaloglossus blanci"
    cle = str(ligne.remarque or "").strip().lower()
    return FAUX.get(cle, ("other", ligne.remarque))


def main() -> None:
    if (nom := detector_name()).lower() != "blanci":  # X19 de l'audit de portabilité
        raise SystemExit(f"script propre à Blanci (comparaison avec BlanciNet) : refusé pour {nom}")
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("fichier", type=Path)
    ap.add_argument("--essai", action="store_true", help="n'écrit rien")
    args = ap.parse_args()
    cfg = load_config(default_user_config())
    con = connect(config_path(cfg, "db"))

    d = lire(args.fichier)
    assert d["window_id"].is_unique, "deux lignes pour la même fenêtre"
    connus = {r[0] for r in con.execute("SELECT recording_id FROM recordings")}
    absents = d.loc[~d["recording_id"].isin(connus), "file_s3_key"]
    if len(absents):
        raise SystemExit(f"{absents.nunique()} enregistrements hors inventaire : {absents.iloc[0]}")
    deja = {r[0] for r in con.execute("SELECT window_id FROM scores WHERE model_id = ?", (MODELE,))}
    con.execute("CREATE TEMP TABLE voulues (window_id TEXT PRIMARY KEY)")
    con.executemany("INSERT INTO voulues VALUES (?)", [(w,) for w in d["window_id"]])
    fen_existantes = {
        r[0] for r in con.execute("SELECT window_id FROM windows JOIN voulues USING (window_id)")
    }
    verifiees = {r[0] for r in con.execute("SELECT window_id FROM labels WHERE source = 'import'")}
    nouv = d[~d["window_id"].isin(deja)]
    a_creer = nouv[~nouv["window_id"].isin(fen_existantes)]
    v = d[d["verif"].notna() & ~d["window_id"].isin(verifiees)]
    print(
        f"{args.fichier.name} : {len(d)} fenêtres, {d['recording_id'].nunique()} enregistrements ;"
        f" déjà scorées {len(d) - len(nouv)} ; scores à écrire {len(nouv)} ; fenêtres à créer "
        f"{len(a_creer)} ; vérifications à importer {len(v)} "
        f"({int(v['verif'].sum())} vraies, {int((~v['verif'].astype(bool)).sum())} fausses)"
    )
    if args.essai:
        return

    maintenant = utc_now()
    with con:
        con.executemany(
            "INSERT INTO windows (window_id, recording_id, offset_s, dur_s) VALUES (?, ?, ?, ?)",
            [
                (w, r, float(s), float(e - s))
                for w, r, s, e in a_creer[
                    ["window_id", "recording_id", "start_time", "end_time"]
                ].itertuples(index=False)
            ],
        )
        con.executemany(
            "INSERT INTO scores (window_id, model_id, score) VALUES (?, ?, ?)",
            [(w, MODELE, float(s)) for w, s in zip(nouv["window_id"], nouv["score"], strict=True)],
        )
        lignes = []
        for ligne in v.itertuples(index=False):
            label, espece = label_de(ligne)
            cond = {"tags": [], "comment": ligne.remarque or "",
                    "previous_model_score": float(ligne.score)}  # fmt: skip
            lignes.append((ligne.window_id, label, None, espece,
                           json.dumps(cond, ensure_ascii=False), "Biophonia", "import",
                           maintenant))  # fmt: skip
        con.executemany(
            "INSERT INTO labels (window_id, label, quality, species, conditions, annotator, "
            "source, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            lignes,
        )
        params = model_params(con, MODELE)
        sources = params.get("sources") or [params.get("source")]
        if args.fichier.name not in sources:
            sources.append(args.fichier.name)
        total = con.execute("SELECT COUNT(*) FROM scores WHERE model_id = ?", (MODELE,)).fetchone()
        params |= {"sources": sources, "windows": total[0]}
        con.execute(
            "UPDATE models SET params_json = ? WHERE model_id = ?",
            (json.dumps(params, ensure_ascii=False), MODELE),
        )
    print(f"importé ; le modèle {MODELE} a maintenant {params['windows']} fenêtres")


if __name__ == "__main__":
    main()
