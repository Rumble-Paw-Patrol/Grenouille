"""Lanceur du template : un phénomène, un modèle de fondation, une action.

    uv run python scripts/lancer.py <phénomène> <encodeur>            encodage
    uv run python scripts/lancer.py <phénomène> <encodeur> logit      encodage, puis logits
    uv run python scripts/lancer.py <phénomène> <encodeur> <tête>     tête sur le stock

Exemples : `kwata perch_v2 logit`, `blanci birdnet_v3_0`, `kwata perch_v2 logistic`.

- **phénomène** : un détecteur, nom d'un dossier de `detecteurs/` (casse ignorée) ou chemin
  de son dossier (un détecteur gardé ailleurs) ;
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
sans rien écrire. `--config <fichier>` remplace le `local.yaml` du détecteur (autre base, autre
chevauchement), comme `kit <détecteur> --config` : passé à la chaîne et à l'extracteur des
logits (F47 de l'audit de portabilité).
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
# Liste des classes du modèle, sous le dossier des poids : les classes que nomment les cibles y
# sont cherchées avant le calcul (une faute de frappe de cibles.yaml s'arrête là).
ETIQUETTES = {"perch_v2": "bacpipe/perch_v2/labels.txt"}


def arguments(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description=__doc__.splitlines()[0], formatter_class=argparse.RawDescriptionHelpFormatter
    )
    p.add_argument(
        "phenomene", help="détecteur : nom d'un dossier de detecteurs/ (ex. kwata) ou chemin"
    )
    p.add_argument("encodeur", help="nom de encoders.models, ex. perch_v2")
    p.add_argument("action", nargs="?", help="rien (encodage), logit, ou une tête (logistic…)")
    p.add_argument("--plan", action="store_true", help="ce qui serait fait, rien d'écrit")
    p.add_argument(
        "--config", type=Path, help="fichier local (défaut : le local.yaml du détecteur)"
    )
    p.add_argument(
        "--appareil",
        default="auto",
        help="logits : auto (ov-gpu s'il est vu, sinon ort-cpu ; F64), ov-gpu, ov-cpu, ort-cpu",
    )
    nouveaux = p.add_mutually_exclusive_group()
    nouveaux.add_argument(
        "--etendre",
        action="store_true",
        help="logits : enregistrements entrés au stock depuis le premier passage ajoutés à la "
        "fin de l'ordre (S110)",
    )
    nouveaux.add_argument(
        "--sans-nouveaux", action="store_true", help="logits : les laisser de côté"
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


def classes_nommees(spec: dict) -> list[str]:
    """Classes du modèle qu'une cible nomme (`labels.foundation_classes`) : sa classe, celles
    de sa variante et ses voisines."""
    variante = (spec.get("variante") or {}).get("classes", [])
    return [spec["classe"], *variante, *spec["voisines"]]


def verifier_logits(encodeur: str, etiquettes: Path | None = None) -> str:
    """Chemin de l'extracteur, ou SystemExit qui dit pourquoi ces logits n'existent pas.
    `etiquettes` : liste des classes du modèle (`ETIQUETTES`, sous le dossier des poids) ; si
    elle est là, chaque classe que nomment les cibles (classe, variante, voisines) doit y être.
    Absente (poids pas encore téléchargés), le contrôle est sauté."""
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
    if etiquettes is not None and etiquettes.is_file():
        connues = {x.strip() for x in etiquettes.read_text(encoding="utf-8").splitlines()}
        nommees = [classes_nommees(spec) for spec in classes_du_modele(encodeur).values()]
        inconnues = [nom for noms in nommees for nom in noms if nom not in connues]
        if inconnues:
            raise SystemExit(
                f"classes absentes de {etiquettes} : {', '.join(dict.fromkeys(inconnues))} "
                "(cibles.yaml, bloc modeles_fondation : faute de frappe ?)"
            )
    return EXTRACTEURS[encodeur]


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    a = arguments(argv)
    sys.path.insert(0, str(REPO))
    from kit.core import detecteurs

    try:  # nom ou chemin ; le chemin absolu suit dans les sous-processus
        dossier = detecteurs.detector_dir(a.phenomene)
    except detecteurs.DetecteurInconnu as error:
        raise SystemExit(str(error)) from error
    os.environ[detecteurs.ENV_VAR] = str(dossier)  # avant d'importer kit : cibles du détecteur
    from kit.core.config import load_config, weights_dir
    from kit.embedding.grid import hop_for_overlap, overlap_from_cfg
    from kit.pipeline import open_database, pipeline_settings, run_pipeline, stock_of

    config = a.config.resolve() if a.config else None  # F47 : suit dans les sous-processus
    cfg = load_config(config, dossier)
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
        if stock is None:  # B8 : le stock porte le nom de l'entrée, même pour un alias
            raise SystemExit(
                f"pas de stock d'embeddings de {nom} sur {a.encodeur} aux réglages actuels "
                f"(chevauchement, traitement en amont) : l'encoder d'abord "
                f"(uv run python scripts/lancer.py {a.phenomene} {a.encodeur})"
            )
        print(f"{nom} : tête {tete} sur le stock {stock}")
        return run_pipeline(reglage, ["tetes"], dry_run=a.plan, config_file=config)

    etiquettes = weights_dir(cfg) / ETIQUETTES[a.encodeur] if a.encodeur in ETIQUETTES else None
    script = verifier_logits(a.encodeur, etiquettes) if a.action == LOGIT else None
    code = run_pipeline(
        reduite(cfg, a.encodeur, None), ["encodage"], dry_run=a.plan, config_file=config
    )
    if script is None or code != 0:
        return code
    # S116 : le pas de la grille du stock, comme `embed` (`grid.hop_for_overlap`)
    pas = hop_for_overlap(FENETRE_S[a.encodeur], overlap_from_cfg(cfg))
    # Le dossier, pas le nom : un détecteur gardé hors de detecteurs/ (ou une copie qui porte le
    # nom d'un autre) serait sinon cherché dans detecteurs/.
    commande = [
        sys.executable, str(REPO / script), "--detecteur", str(dossier),
        "--pas", f"{pas:g}", "--appareil", a.appareil,
    ]  # fmt: skip
    commande += ["--etendre"] if a.etendre else ["--sans-nouveaux"] if a.sans_nouveaux else []
    commande += ["--config", str(config)] if config else []
    cibles = ", ".join(f"{c} : {s['classe']}" for c, s in classes_du_modele(a.encodeur).items())
    print(f"=== logits ({cibles}) ===\n{' '.join(commande)}")
    if a.plan:
        return 0
    return subprocess.run(commande, cwd=REPO, check=False).returncode


if __name__ == "__main__":
    sys.exit(main())
