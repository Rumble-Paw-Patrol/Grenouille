"""Lanceur du template : un phénomène, un modèle de fondation, une action.

    uv run python scripts/lancer.py <phénomène> <encodeur>            encodage
    uv run python scripts/lancer.py <phénomène> <encodeur> logit      encodage, puis logits
    uv run python scripts/lancer.py <phénomène> <encodeur> <tête>     tête sur le stock

Exemples : `kwata perch_v2 logit`, `blanci birdnet_v3_0`, `kwata perch_v2 logistic`.

- **phénomène** : un détecteur, nom d'un dossier de `detecteurs/` (casse ignorée) ;
- **encodeur** : un nom de `encoders.models` de la configuration (perch_v2, birdnet,
  birdnet_v3_0, audioprotopnet…). Pour une tête, le même mot désigne le **stock d'embeddings**
  du phénomène sur cet encodeur : refus s'il n'existe pas encore ;
- **logit** : les sorties du modèle pour la cible, sans entraînement. Il faut que la cible
  nomme la classe du modèle (`cibles.yaml`, bloc `modeles_fondation`) et qu'un extracteur existe
  pour ce modèle (`EXTRACTEURS`) ;
- **tête** : un nom du registre des têtes (logistic, svm_rbf…) ou un groupe (toutes) : benchmark
  en validation croisée par point (scores hors pli rangés, lus par la comparaison), puis
  entraînement de la tête si elle se déploie.

Le lanceur passe par la chaîne de `kit` (`kit/pipeline.py`) avec une configuration réduite à cet
encodeur et à cette tête : mêmes commandes que le clic 2, reprise d'un encodage interrompu,
relances, journal `<reports>/pipeline.md`, machine tenue éveillée. `--plan` : ce qui serait fait,
sans rien écrire.
"""

from __future__ import annotations

import argparse
import copy
import os
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
LOGIT = "logit"
# Extracteurs des logits, par modèle : script et ses arguments. Un modèle dont la cible nomme une
# classe mais qui n'a pas d'extracteur (BirdNET 2.4 et 3.0.1 pour l'instant) est refusé.
EXTRACTEURS = {"perch_v2": "scripts/encodage/logits_perch_v2.py"}
FENETRE_S = {"perch_v2": 5.0}  # fenêtre du modèle, pour le pas de la grille des logits


def arguments(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description=__doc__.splitlines()[0], formatter_class=argparse.RawDescriptionHelpFormatter
    )
    p.add_argument("phenomene", help="détecteur (dossier de detecteurs/), ex. kwata")
    p.add_argument("encodeur", help="nom de encoders.models, ex. perch_v2")
    p.add_argument("action", nargs="?", help="rien (encodage), logit, ou une tête (logistic…)")
    p.add_argument("--plan", action="store_true", help="ce qui serait fait, rien d'écrit")
    p.add_argument(
        "--appareil", default="ov-gpu", help="logits : ov-gpu (Iris Xe), ov-cpu ou ort-cpu"
    )
    return p.parse_args(argv)


def reduite(cfg: dict, encodeur: str, tete: str | None) -> dict:
    """Configuration dont la section `pipeline` ne garde que cet encodeur et cette tête."""
    from kit.heads.registre import REGISTRY

    out = copy.deepcopy(cfg)
    section = dict(out.get("pipeline") or {})
    section.update(encoders=[encodeur], score_encoders=[encodeur])
    if tete is not None:
        section.update(heads=[tete], score_heads=[tete] if tete in REGISTRY else [])
    out["pipeline"] = section
    return out


def classes_du_modele(encodeur: str) -> dict[str, dict]:
    """{cible : classes du modèle} pour les cibles du phénomène qui en ont (`cibles.yaml`)."""
    from kit.inputs.labels import TARGET_CODES, foundation_classes

    found = {code: foundation_classes(encodeur, code) for code in TARGET_CODES}
    return {code: spec for code, spec in found.items() if spec}


def verifier_logits(encodeur: str) -> str:
    """Chemin de l'extracteur, ou SystemExit qui dit pourquoi ces logits n'existent pas."""
    from kit.inputs.labels import TARGET_CODES, TARGET_FOUNDATION

    if not classes_du_modele(encodeur):
        avec = sorted({e for spec in TARGET_FOUNDATION.values() for e in spec})
        raise SystemExit(
            f"{encodeur} n'a aucune classe pour {', '.join(TARGET_CODES)} (cibles.yaml, bloc "
            f"modeles_fondation) : pas de logits. Modèles qui en ont une : "
            f"{', '.join(avec) or 'aucun'}."
        )
    if encodeur not in EXTRACTEURS:
        raise SystemExit(
            f"{encodeur} a une classe pour la cible, mais aucun extracteur de ses logits n'est "
            f"écrit (existants : {', '.join(EXTRACTEURS)}). Une tête reste possible : "
            f"lancer.py <phénomène> {encodeur} logistic."
        )
    return EXTRACTEURS[encodeur]


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    a = arguments(argv)
    os.environ["KIT_DETECTEUR"] = a.phenomene  # avant d'importer kit : cibles du détecteur
    sys.path.insert(0, str(REPO))
    from kit.core.config import load_config
    from kit.embedding.grid import overlap_from_cfg
    from kit.pipeline import open_database, pipeline_settings, run_pipeline, stock_of

    cfg = load_config(None, a.phenomene)
    nom = cfg["detecteur"]["nom"]
    modeles = sorted((cfg.get("encoders") or {}).get("models") or {})
    if a.encodeur not in modeles:
        raise SystemExit(
            f"encodeur inconnu : {a.encodeur} (encoders.models : {', '.join(modeles)})"
        )
    tete = None if a.action in (None, LOGIT) else a.action

    if tete is not None:
        reglage = reduite(cfg, a.encodeur, tete)
        try:
            pipeline_settings(reglage)  # tête inconnue : dite avant de chercher le stock
        except ValueError as error:
            raise SystemExit(f"{error} ; ou « logit » pour les sorties du modèle") from error
        con = open_database(cfg)
        stock = stock_of(con, cfg, a.encodeur)
        if con is not None:
            con.close()
        if stock is None:
            raise SystemExit(
                f"pas de stock d'embeddings de {nom} sur {a.encodeur} : l'encoder d'abord "
                f"(uv run python scripts/lancer.py {a.phenomene} {a.encodeur})"
            )
        print(f"{nom} : tête {tete} sur le stock {stock}")
        return run_pipeline(reglage, ["tetes"], dry_run=a.plan)

    script = verifier_logits(a.encodeur) if a.action == LOGIT else None
    code = run_pipeline(reduite(cfg, a.encodeur, None), ["encodage"], dry_run=a.plan)
    if script is None or code != 0:
        return code
    pas = round(FENETRE_S[a.encodeur] * (1 - overlap_from_cfg(cfg)), 4)
    commande = [
        sys.executable, str(REPO / script), "--detecteur", nom,
        "--pas", f"{pas:g}", "--appareil", a.appareil,
    ]  # fmt: skip
    cibles = ", ".join(f"{c} : {s['classe']}" for c, s in classes_du_modele(a.encodeur).items())
    print(f"=== logits ({cibles}) ===\n{' '.join(commande)}")
    if a.plan:
        return 0
    return subprocess.run(commande, cwd=REPO, check=False).returncode


if __name__ == "__main__":
    sys.exit(main())
