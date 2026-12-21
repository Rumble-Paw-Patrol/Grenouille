"""`kit <nom> nouveau` : crée le dossier d'un détecteur, `detecteurs/<Nom>/`, prêt pour ses
lanceurs en un clic (DECISIONS n° 228).

Écrit `cibles.yaml` (les cibles données, sinon celles du modèle), `detecteur.yaml` (un départ
commenté, ou celui du modèle `--modele`), les dix lanceurs, `audio/LISEZMOI.md`,
`annotations_recues/LISEZMOI.md` et un `README.md` à réécrire, tirés de `kit/modele/` (les
lanceurs y sont les mêmes, octet pour octet, que dans chaque dossier de `detecteurs/`). Rien
d'autre : ni `local.yaml` (où sont ses données sur cette machine, modèle
`config/local.example.yaml`), ni `data/` (créé par le clic 1), ni `annotations/` (créé par le
poste à son premier lancement). Un modèle ne donne que ses réglages et ses cibles, jamais son
fichier local, ses données ni ses annotations.

Le dossier créé est vérifié comme le lanceur le ferait, dans un sous-processus (les cibles se
lisent à l'import de `kit.inputs.labels`) : cibles lues, configuration chargée (garde des
chemins comprise). En cas d'erreur, il est retiré et l'erreur dite : rien n'est laissé à
moitié. Le lanceur appelle `main` avant d'importer la CLI (le détecteur n'existe pas encore) ;
`create` sert aussi à une interface (application) qui crée un projet.
"""

from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
import unicodedata
from datetime import date
from pathlib import Path
from string import Template

from kit.core import detecteurs

MODEL_DIR = Path(__file__).with_name("modele")
STEPS = ("1_inventaire_qc", "2_encodage_tetes", "3_scores", "4_annoter", "5_visualiser")
LAUNCHERS = tuple(f"{step}.{ext}" for step in STEPS for ext in ("cmd", "command"))
READMES = ("audio/LISEZMOI.md", "annotations_recues/LISEZMOI.md")
NAME_PATTERN = re.compile(r"[A-Za-z][A-Za-z0-9_-]*")


def normalize_name(name: str) -> str:
    """Nom du dossier : une lettre, puis lettres, chiffres, `_` ou `-`, première lettre en
    capitale (« pluie » → « Pluie ») ; ValueError sinon, ou si c'est le nom d'une commande
    (`detecteurs.check_name` : `kit qc pipeline` ne se lirait pas)."""
    text = name.strip()
    if not NAME_PATTERN.fullmatch(text):
        raise ValueError(
            f"nom de détecteur refusé : {name!r} (une lettre, puis des lettres sans accent, "
            "chiffres, _ ou - ; ex. Kwata, Pluie_2027)"
        )
    text = text[0].upper() + text[1:]
    detecteurs.check_name(text)
    return text


def code_from(species: str) -> str:
    """Code de cible tiré du nom (« Ateles paniscus » → « ateles_paniscus ») : minuscules sans
    accent, `_` entre les mots. ValueError s'il n'en reste rien qui commence par une lettre."""
    plain = unicodedata.normalize("NFKD", species).encode("ascii", "ignore").decode()
    code = re.sub(r"[^a-z0-9]+", "_", plain.lower()).strip("_")
    if not code or not code[0].isalpha():
        raise ValueError(f"pas de code tiré de {species!r} : le donner (--code)")
    return code


def targets_from(species: list[str], codes: list[str]) -> list[dict[str, str]]:
    """Cibles {espece, code} de deux listes prises dans l'ordre (l'application : une espèce et
    son code) ; une espèce sans code de même rang reçoit le code tiré de son nom (`code_from`).
    La CLI ne passe pas par là : elle attache chaque `--code` au `--espece` qui le précède
    (`_Pair`, S45 de l'audit de portabilité)."""
    if len(codes) > len(species):
        raise ValueError("chaque --code suit un --espece (une cible = un nom et un code)")
    return _targets([(n, codes[i] if i < len(codes) else None) for i, n in enumerate(species)])


def _targets(pairs: list[tuple[str, str | None]]) -> list[dict[str, str]]:
    """Cibles {espece, code} de paires (espèce, code ou None : tiré du nom)."""
    out = []
    for name, code in pairs:
        if not name.strip():
            raise ValueError("--espece vide")
        code = code.strip() if code is not None and code.strip() else code_from(name)
        out.append({"espece": name.strip(), "code": code})
    return out


class _Pair(argparse.Action):
    """`--espece` ouvre une cible, `--code` donne le code de la dernière ouverte (S45) : un
    `--code` sans `--espece` avant lui, ou un second pour la même espèce, est une erreur."""

    def __call__(self, parser, namespace, value, option_string=None):
        pairs = list(getattr(namespace, "cibles", None) or [])
        if "--espece" in self.option_strings:
            pairs.append([value, None])
        elif not pairs or pairs[-1][1] is not None:
            parser.error(
                f"--code {value} : chaque --code suit le --espece de sa cible "
                '(--espece "Strix virgata" --code strix --espece …)'
            )
        else:
            pairs[-1][1] = value
        namespace.cibles = pairs


def _write_text(path: Path, text: str, crlf: bool = False) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes((text.replace("\n", "\r\n") if crlf else text).encode("utf-8"))


def _copied(source: Path, header: str) -> tuple[str, bool]:
    """Texte de `source` précédé de `header` (lignes de commentaire), fins de ligne gardées."""
    raw = source.read_bytes().decode("utf-8")
    return header + raw.replace("\r\n", "\n"), "\r\n" in raw


# Zones tampons écrites pour une cible neuve (S84 de l'audit de portabilité) : la moitié de la
# plus longue fenêtre d'encodeur (Perch, 5 s). Une fenêtre qui coupe un cri doit en voir la
# moitié, ou la moitié d'elle-même pour un cri plus long qu'elle (`dataset.interval_labels`) ;
# les 0,07 et 0,2 s d'A. blanci (`labels._EDGES_DEFAULT`) feraient positive une fenêtre de 5 s
# qui ne voit que 0,07 s d'un cri long de chouette ou de hurleur.
NEW_TARGET_EDGES_S = {"debut": 2.5, "fin": 2.5}


def _targets_yaml(name: str, targets: list[dict[str, str]], today: str) -> str:
    import yaml

    written = [{**t, "tampons_s": dict(t.get("tampons_s") or NEW_TARGET_EDGES_S)} for t in targets]
    body = yaml.safe_dump({"cibles": written}, allow_unicode=True, sort_keys=False)
    return (
        f"# Cibles du détecteur {name} (`kit {name.lower()} nouveau`, {today}) : une ou plusieurs\n"
        "# espèces ou taxons. code : préfixe des étiquettes en base, choisi une fois pour toutes.\n"
        "# À compléter, avec leurs sources : nom_court, tampons_s, bloc `signal` (band_hz,\n"
        "# note_max_s, note_dur_s, ioi_range_s). Format commenté : detecteurs/Blanci/cibles.yaml.\n"
        "# Classe d'un modèle de fondation (bloc `modeles_fondation`, logits sans entraînement,\n"
        "# scripts/lancer.py <détecteur> perch_v2 logit) : detecteurs/Kwata/cibles.yaml.\n"
        "# tampons_s : durée qu'une fenêtre doit voir d'un cri qu'elle coupe (au plus la moitié\n"
        "# du cri ou de la fenêtre) ; 2,5 s ici, neutre (la moitié d'une fenêtre de 5 s) ; à\n"
        "# régler selon le cri (A. blanci, note de 0,1 s : 0,07 au début, 0,2 à la fin).\n"
        f"{body}"
    )


def _readme(name: str, targets: list[dict[str, str]], model: str | None, today: str) -> str:
    template = Template((MODEL_DIR / "README.md").read_text(encoding="utf-8"))
    return template.substitute(
        nom=name,
        nom_bas=name.lower(),
        especes=", ".join(t["espece"] for t in targets) or name,
        date=today,
        origine=f", réglages et cibles repris de `{model}`" if model else "",
        lignes="\n".join(f"| {t['espece']} | `{t['code']}` |" for t in targets),
    )


def _check(folder: Path) -> None:
    """Lit le détecteur créé comme le lanceur : cibles à l'import, puis configuration (garde des
    chemins comprise), dans un sous-processus. ValueError avec la dernière ligne d'erreur."""
    code = "import kit.inputs.labels\nfrom kit.core.config import load_config\nload_config()\n"
    done = subprocess.run(
        [sys.executable, "-c", code],
        env={**os.environ, detecteurs.ENV_VAR: str(folder), "PYTHONIOENCODING": "utf-8"},
        cwd=detecteurs.PROJECT_ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if done.returncode:
        lines = [line for line in done.stderr.splitlines() if line.strip()]
        last = re.sub(r"^[\w.]+: ", "", lines[-1]) if lines else f"code {done.returncode}"
        raise ValueError(f"détecteur non créé : {last}")


def create(
    name: str,
    targets: list[dict[str, str]] | None = None,
    model: str | Path | None = None,
    parent: Path | None = None,
) -> Path:
    """Crée `<parent>/<Nom>/` (défaut : `detecteurs/`) et renvoie son chemin.

    `targets` : [{espece, code}, …] ; vide, celles du modèle. `model` : un détecteur (nom ou
    dossier) dont reprendre `detecteur.yaml` et, sans `targets`, `cibles.yaml`. ValueError (dont
    `DetecteurInconnu`) : nom refusé ou déjà pris (casse ignorée), modèle inconnu, ni cible ni
    modèle, code de cible refusé, configuration illisible ; le dossier n'est alors pas laissé."""
    parent = Path(parent).resolve() if parent is not None else detecteurs.DETECTORS_DIR
    name = normalize_name(name)
    if parent.is_dir():
        for existing in parent.iterdir():
            if existing.name.lower() == name.lower():
                raise ValueError(
                    f"le détecteur {existing.name} existe déjà ({existing}) : choisir un autre "
                    "nom, ou modifier ses fichiers"
                )
    source = detecteurs.detector_dir(model) if model else None
    if not targets and source is None:
        raise ValueError("il faut au moins une cible (--espece, --code) ou un modèle (--modele)")
    folder = parent / name
    folder.mkdir(parents=True)
    try:
        _fill(folder, name, list(targets or []), source)
        _check(folder)
    except BaseException:
        shutil.rmtree(folder, ignore_errors=True)
        raise
    return folder


def _fill(folder: Path, name: str, targets: list[dict[str, str]], source: Path | None) -> None:
    import yaml

    today = f"{date.today():%d/%m/%Y}"
    origin = f"detecteurs/{source.name}" if source else None
    header = (
        f"# Repris de {origin}/{{}} le {today}\n# (`kit {name.lower()} nouveau --modele "
        f"{source.name.lower()}`) : relire chaque valeur pour {name}.\n#\n"
        if source
        else ""
    )
    if targets:
        _write_text(folder / detecteurs.TARGETS_NAME, _targets_yaml(name, targets, today))
    else:
        text, crlf = _copied(source / detecteurs.TARGETS_NAME, header.format("cibles.yaml"))
        _write_text(folder / detecteurs.TARGETS_NAME, text, crlf)
        data = yaml.safe_load(text) or {}
        targets = [
            {"espece": str(t.get("espece") or t.get("code")), "code": str(t.get("code"))}
            for t in (data.get("cibles") or [])
            if t.get("code")
        ]
    if source is not None and (source / detecteurs.CONFIG_NAME).is_file():
        text, crlf = _copied(source / detecteurs.CONFIG_NAME, header.format("detecteur.yaml"))
    else:
        template = Template((MODEL_DIR / detecteurs.CONFIG_NAME).read_text(encoding="utf-8"))
        text, crlf = template.substitute(nom=name, nom_bas=name.lower(), date=today), False
    _write_text(folder / detecteurs.CONFIG_NAME, text, crlf)
    for launcher in LAUNCHERS:
        shutil.copyfile(MODEL_DIR / launcher, folder / launcher)
        if launcher.endswith(".command"):
            os.chmod(folder / launcher, 0o755)
    for readme in READMES:
        (folder / readme).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(MODEL_DIR / readme, folder / readme)
    _write_text(
        folder / "README.md", _readme(name, targets, source.name if source else None, today)
    )


def _read_codes(folder: Path) -> list[dict[str, str]]:
    """[{espece, code}] du `cibles.yaml` écrit, pour la table affichée après la création."""
    import yaml

    data = yaml.safe_load((folder / detecteurs.TARGETS_NAME).read_text(encoding="utf-8")) or {}
    return [
        {"espece": str(t.get("espece") or t.get("code")), "code": str(t.get("code"))}
        for t in (data.get("cibles") or [])
        if t.get("code")
    ]


def model_warnings(folder: Path) -> list[str]:
    """Réglages repris d'un modèle qui ne valent sans doute pas pour un autre détecteur : jeux
    comptés par l'inventaire (`inventaire.datasets`), inventaire coupé (`pipeline.ingest: off`),
    chemins (`paths`)."""
    import yaml

    path = folder / detecteurs.CONFIG_NAME
    raw = (yaml.safe_load(path.read_text(encoding="utf-8")) or {}) if path.is_file() else {}
    out = []
    if ((raw.get("inventaire") or {}).get("datasets")) is not None:
        out.append(
            "inventaire.datasets repris du modèle : seuls ces jeux seront comptés ; le remettre à "
            "null pour compter tous les jeux de audio/"
        )
    if (raw.get("pipeline") or {}).get("ingest") == "off":
        out.append("pipeline.ingest: off repris du modèle : le clic 1 n'inventoriera rien")
    if raw.get("paths"):
        out.append("section paths reprise du modèle : ses chemins partent de ce dossier")
    return out


def main(name: str, argv: list[str] | None = None) -> int:
    """`kit <nom> nouveau [--espece E [--code C]]… [--modele M]` : crée le détecteur, dit ce qui
    a été écrit (cibles : espèce → code) et la suite ; code 0, ou 2 avec le message d'erreur
    (un `--code` qui ne suit pas son `--espece` : erreur d'argparse, code 2)."""
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):  # console Windows en cp1252 (voir cli.py)
            stream.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(
        prog=f"kit {name} nouveau",
        description="Crée le dossier detecteurs/<Nom>/ d'un détecteur : cibles, réglages, "
        "lanceurs en un clic, README.",
    )
    parser.add_argument(
        "--espece", action=_Pair, dest="cibles", help="espèce ou taxon cible (répétable)"
    )
    parser.add_argument(
        "--code",
        action=_Pair,
        dest="cibles",
        help="code de la cible du --espece qui le précède (préfixe des étiquettes ; défaut : "
        "tiré du nom)",
    )
    parser.add_argument(
        "--modele", help="détecteur dont reprendre detecteur.yaml (et cibles.yaml sans --espece)"
    )
    args = parser.parse_args(argv)
    try:
        targets = _targets([tuple(p) for p in args.cibles]) if args.cibles else None
        folder = create(name, targets, args.modele)
    except ValueError as error:
        print(f"Erreur : {error}", file=sys.stderr)
        return 2
    try:
        shown = folder.relative_to(detecteurs.PROJECT_ROOT).as_posix()
    except ValueError:
        shown = str(folder)
    print(f"Détecteur {folder.name} créé : {shown}/")
    print("  cibles.yaml, detecteur.yaml, README.md, dix lanceurs, audio/, annotations_recues/")
    print("Cibles (espèce → code) :")
    for target in _read_codes(folder):
        print(f"  {target['espece']} → {target['code']}")
    for warning in model_warnings(folder) if args.modele else []:
        print(f"  À revoir : {warning}")
    print("Suite :")
    print("  1. relire cibles.yaml (nom court, bande, durées, sources) et detecteur.yaml ;")
    print(f"  2. déposer l'audio dans {shown}/audio/<jeu>/<site>/<micro>/ ;")
    print("  3. données ailleurs (disque externe) : local.yaml, modèle config/local.example.yaml")
    print(
        f"  4. double-clic sur 1_inventaire_qc (kit {detecteurs.cli_name(folder)} pipeline "
        "inventaire) ;"
    )
    print(f"  5. git : git add {shown} puis git update-index --chmod=+x {shown}/*.command")
    return 0
