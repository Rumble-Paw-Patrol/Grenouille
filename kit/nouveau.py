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


# Binôme latin abrégé par `short_name` : un genre (capitale puis minuscules), une épithète en
# minuscules sans accent ni point (« sp. » exclu), qui ne finit pas par le « e » d'un mot
# français (« Pluie forte ») ; « ae » latin admis.
_GENUS = re.compile(r"[A-Z][a-z]+")
_EPITHET = re.compile(r"[a-z]+(-[a-z]+)?")
# Terminaisons latines d'une épithète en -e (génitif féminin, neutres de la 3e déclinaison) ;
# toute autre fin en -e (« forte ») est prise pour un adjectif français et le nom reste entier.
_LATIN_E = ("ae", "ense", "ale", "ile", "are")


def short_name(name: str) -> str:
    """Nom court d'une cible (`nom_court` par défaut, `labels._short`) : « Anomaloglossus
    blanci » → « A. blanci ». Seul un binôme latin est abrégé ; tout autre nom reste entier :
    un genre seul, « Hyla sp. », « Coup de feu », « Pluie forte », « Rainette à ventre jaune »
    (F43 de l'audit de portabilité ; avant : « C. de feu », « P. forte »). Une épithète en -e
    n'est abrégée qu'avec une terminaison latine (`_LATIN_E`, relecture du lot 12a : -ae,
    -ense, -ale, -ile, -are : « Hyalinobatrachium iaspidiense » → « H. iaspidiense ») ; les
    autres (« forte ») passent pour un adjectif français. Limites : un trinôme (« Hyla boans
    boans ») reste entier ; un nom français en -ile ou -ale (« Grenouille agile ») est abrégé
    (`nom_court` se corrige à la main dans cibles.yaml)."""
    words = str(name).split()
    if (
        len(words) == 2
        and _GENUS.fullmatch(words[0])
        and _EPITHET.fullmatch(words[1])
        and (not words[1].endswith("e") or words[1].endswith(_LATIN_E))
    ):
        return f"{words[0][0]}. {words[1]}"
    return " ".join(words)


def targets_from(species: list[str], codes: list[str]) -> list[dict[str, str]]:
    """Cibles {espece, code} de deux listes prises dans l'ordre (l'application : une espèce et
    son code) ; une espèce sans code de même rang reçoit le code tiré de son nom (`code_from`).
    La CLI ne passe pas par là : elle attache chaque `--code` au `--espece` qui le précède
    (`_Pair`, S45 de l'audit de portabilité)."""
    if len(codes) > len(species):
        raise ValueError("chaque --code suit un --espece (une cible = un nom et un code)")
    return _targets([(n, codes[i] if i < len(codes) else None) for i, n in enumerate(species)])


def _targets(pairs: list[tuple[str, str | None]]) -> list[dict[str, str]]:
    """Cibles {espece, code} de paires (espèce, code ou None : tiré du nom). Un code donné vide
    (`--code ''`) est refusé (S17 de l'audit de portabilité) : ne pas donner `--code` pour qu'il
    soit tiré du nom."""
    out = []
    for name, code in pairs:
        if not name.strip():
            raise ValueError("--espece vide")
        if code is not None and not code.strip():
            raise ValueError(
                f"--code vide pour {name.strip()!r} : donner un code, ou retirer --code pour "
                f"le tirer du nom ({code_from(name)!r})"
            )
        code = code.strip() if code is not None else code_from(name)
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
    """Texte de `source` précédé de `header` (lignes de commentaire), fins de ligne gardées ; la
    marque d'ordre d'octets du Bloc-notes, elle, ne se copie pas au milieu du texte."""
    raw = source.read_bytes().decode("utf-8-sig")
    return header + raw.replace("\r\n", "\n"), "\r\n" in raw


# Zones tampons écrites pour une cible neuve (S84 de l'audit de portabilité) : la moitié de la
# plus longue fenêtre d'encodeur (Perch, 5 s). Une fenêtre qui coupe un cri doit en voir la
# moitié, ou la moitié d'elle-même pour un cri plus long qu'elle (`dataset.interval_labels`) ;
# les 0,07 et 0,2 s d'A. blanci (`labels._EDGES_DEFAULT`) feraient positive une fenêtre de 5 s
# qui ne voit que 0,07 s d'un cri long de chouette ou de hurleur.
NEW_TARGET_EDGES_S = {"debut": 2.5, "fin": 2.5}


def _targets_yaml(name: str, targets: list[dict[str, str]], today: str) -> str:
    import yaml

    written = [
        {
            "espece": t["espece"],
            "code": t["code"],
            # F43 : écrit, pour qu'il se relise (avant : « C. de feu » tiré au chargement)
            "nom_court": t.get("nom_court") or short_name(t["espece"]),
            **{k: v for k, v in t.items() if k not in ("espece", "code", "nom_court")},
            "tampons_s": dict(t.get("tampons_s") or NEW_TARGET_EDGES_S),
        }
        for t in targets
    ]
    body = yaml.safe_dump({"cibles": written}, allow_unicode=True, sort_keys=False)
    return (
        f"# Cibles du détecteur {name} (`kit {name.lower()} nouveau`, {today}) : une ou plusieurs\n"
        "# espèces ou taxons. code : préfixe des étiquettes en base, choisi une fois pour toutes.\n"
        "# nom_court : celui des boutons du poste et des rapports (seul un binôme latin est\n"
        "# abrégé : « A. blanci » ; « Coup de feu » reste entier ; à corriger à la main au\n"
        "# besoin : trinôme gardé entier, nom français en -ile ou -ale abrégé).\n"
        "# À compléter, avec leurs sources : nom_court, tampons_s, bloc `signal` (band_hz,\n"
        "# note_max_s, note_dur_s, ioi_range_s). Format commenté : detecteurs/Blanci/cibles.yaml.\n"
        "# Classe d'un modèle de fondation (bloc `modeles_fondation`, logits sans entraînement,\n"
        "# scripts/lancer.py <détecteur> perch_v2 logit) : detecteurs/Kwata/cibles.yaml.\n"
        "# Plusieurs cibles aux heures ou aux rythmes différents : bloc `ecologie` de chacune\n"
        "# (peak_hours_local, activity, phenology, gap_radius_s), à la place de la configuration.\n"
        "# Passer d'une cible à plusieurs, ou l'inverse, change l'identifiant des têtes :\n"
        "# relancer train (ou retrain, qui compare à la tête adoptée avant) puis score.\n"
        "# Cible ajoutée à un détecteur déjà écouté : écrire sous elle, en plus d'espece et code,\n"
        "# `cherchee_depuis: AAAA-MM-JJ`, le premier jour où les écoutes l'ont cherchée ; sans\n"
        "# cette date, toutes les écoutes d'avant comptent comme ses négatifs.\n"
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
    chemins comprise), puis `annotations.correspondances` s'il y en a (`externes.label_resolver` :
    B17 de l'audit de portabilité, une correspondance vers une cible absente arrêtait le premier
    clic 1), dans un sous-processus. ValueError avec la dernière ligne d'erreur."""
    code = (
        "import kit.inputs.labels\nfrom kit.core.config import load_config\ncfg = load_config()\n"
        "if (cfg.get('annotations') or {}).get('correspondances'):\n"
        "    from kit.inputs.externes import label_resolver\n    label_resolver(cfg)\n"
    )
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
    modèle, code de cible refusé, configuration illisible ; le dossier n'est alors pas laissé. Un
    fichier du modèle illisible est nommé avant toute copie (dans la copie, retirée aussitôt, ni
    le chemin ni la ligne ne diraient quoi corriger)."""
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
    if source is not None:
        _read_model(source, with_targets=not targets)
    folder = parent / name
    folder.mkdir(parents=True)
    try:
        _fill(folder, name, list(targets or []), source)
        _check(folder)
    except BaseException:
        shutil.rmtree(folder, ignore_errors=True)
        raise
    return folder


def _read_model(source: Path, with_targets: bool) -> None:
    """Lit les fichiers du modèle qui seront copiés, pour l'erreur seulement : fichier, ligne,
    cause (`config.read_settings`, `_read_codes`)."""
    from kit.core.config import read_settings

    if (source / detecteurs.CONFIG_NAME).is_file():
        read_settings(source / detecteurs.CONFIG_NAME)
    if with_targets:
        _read_codes(source)


def _fill(folder: Path, name: str, targets: list[dict[str, str]], source: Path | None) -> None:
    today = f"{date.today():%d/%m/%Y}"
    origin = f"detecteurs/{source.name}" if source else None
    header = (
        f"# Repris de {origin}/{{}} le {today}\n# (`kit {name.lower()} nouveau --modele "
        f"{source.name.lower()}`) : relire chaque valeur pour {name}.\n#\n"
        if source
        else ""
    )
    given = bool(targets)
    if targets:
        _write_text(folder / detecteurs.TARGETS_NAME, _targets_yaml(name, targets, today))
    else:
        text, crlf = _copied(source / detecteurs.TARGETS_NAME, header.format("cibles.yaml"))
        _write_text(folder / detecteurs.TARGETS_NAME, text, crlf)
        targets = _read_codes(folder)
    if source is not None and (source / detecteurs.CONFIG_NAME).is_file():
        text, crlf = _copied(source / detecteurs.CONFIG_NAME, header.format("detecteur.yaml"))
        text = _drop_choice_marks(text)
        if given:  # B17 : les correspondances du modèle visent ses cibles, pas celles données
            text = _drop_correspondences(text, source.name)
        text = _comment_out_paths(text, source.name)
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


DROPPED_CORRESPONDENCES = "correspondances retirées"
COMMENTED_PATHS = "chemins du modèle mis en commentaire"


def _drop_choice_marks(text: str) -> str:
    """Le `detecteur.yaml` copié sans les lignes « # Choisi dans l'application le … »
    (`reglages.MARK`) : les valeurs du modèle restent, mais personne ne les a validées pour ce
    détecteur. Gardées, la page Scores cochait la tête du modèle au lieu de la meilleure du
    projet (`reglages.chosen_in_application`)."""
    from kit.core.reglages import MARK

    return "\n".join(line for line in text.split("\n") if not line.strip().startswith(MARK))


def _comment_out_paths(text: str, model: str) -> str:
    """Section `paths` (à la racine) du `detecteur.yaml` copié, mise en commentaire : ses chemins
    mènent aux données du modèle (Blanci : `paths.logits`, ses logits dans le data/ du dépôt,
    lot 12a), et un modèle ne donne jamais ses données ; repris, ils seraient refusés par la
    garde des chemins écrits (`config._check_own_data`). Rien d'autre n'est touché."""
    lines = text.split("\n")
    out: list[str] = []
    inside = False
    for line in lines:
        if re.match(r"^paths:", line):
            inside = True
            out.append(
                f"# {COMMENTED_PATHS} ({model}) : ceux de ce détecteur partent de son dossier"
            )
            out.append(f"# {line}")
            continue
        if inside and line.strip() and not line[0].isspace() and not line.startswith("#"):
            inside = False
        out.append(f"# {line}" if inside and line.strip() else line)
    return "\n".join(out)


def _drop_correspondences(text: str, model: str) -> str:
    """`annotations.correspondances` (et `cibles_cherchees`, S37, des codes de cible aussi) du
    `detecteur.yaml` copié, remplacées par `{}` avec un
    commentaire (B17 de l'audit de portabilité) : elles mènent aux cibles du modèle (Gunshot :
    gunshot, gun, tir → coup_de_feu), que le détecteur créé avec d'autres cibles n'a pas, et
    `label_resolver` refusait la première table reçue. Forme d'un bloc (lignes plus indentées)
    ou d'une ligne (`{…}`). Rien d'autre n'est touché."""
    lines = text.split("\n")

    def inside(k: int, indent: str) -> bool:  # ligne du bloc : plus indentée, ou vide avant elle
        while k < len(lines) and not lines[k].strip():
            k += 1
        return k < len(lines) and len(lines[k]) - len(lines[k].lstrip()) > len(indent)

    out: list[str] = []
    i = 0
    while i < len(lines):
        match = re.match(r"^(\s+)(correspondances|cibles_cherchees):(.*)$", lines[i])
        if not match:
            out.append(lines[i])
            i += 1
            continue
        indent, rest = match.group(1), match.group(3).split("#")[0].strip()
        depth = rest.count("{") - rest.count("}")
        i += 1
        while i < len(lines) and (depth > 0 or (not rest and inside(i, indent))):
            depth += lines[i].count("{") - lines[i].count("}")
            i += 1
        out.append(
            f"{indent}{match.group(2)}: {{}}  # {DROPPED_CORRESPONDENCES} : celles de {model} "
            "visaient ses cibles"
        )
    return "\n".join(out)


def _read_codes(folder: Path) -> list[dict[str, str]]:
    """[{espece, code}] du `cibles.yaml` de `folder` : table du README et de la fin de la
    création, comparaison au modèle. ValueError qui nomme le fichier si une cible n'en est pas
    une (« - blanci » au lieu de « - {code: blanci} »)."""
    from kit.core.config import read_yaml

    path = folder / detecteurs.TARGETS_NAME
    found = read_yaml(path).get("cibles") or []
    if not isinstance(found, list) or not all(isinstance(t, dict) for t in found):
        raise ValueError(
            f"{path} : mal formé ; attendu, sous `cibles:`, une ligne "
            "« - {code: …, espece: …} » par cible"
        )
    return [
        {"espece": str(t.get("espece") or t.get("code")), "code": str(t.get("code"))}
        for t in found
        if t.get("code")
    ]


# Réglages de terrain d'un modèle (F36 de l'audit de portabilité) : (section, clé) → ce qu'ils
# fixent. Repris tels quels, ils valent pour les enregistreurs, les relevés et la région du
# modèle (Blanci : Song Meter de 2 min, UTC−3, 26 relevés datés) : deux cartes AudioMoth de
# fichiers de 60 s y perdaient tout à l'inventaire (conflits de noms, durée anormale).
FIELD_SETTINGS = {
    ("recorder", "recording_id"): "identifiant des enregistrements (name : le nom du fichier ; "
    "deux cartes aux mêmes noms entrent en conflit ; path, le défaut, les distingue)",
    ("recorder", "filename_utc_offset_h"): "fuseau des noms de fichiers",
    ("recorder", "filename_tz_h"): "horloge des enregistreurs, si elle n'est pas à l'heure du site",
    ("recorder", "dataset_utc_offset_h"): "fuseau par jeu",
    ("recorder", "clock_corrections"): "corrections d'horloge de micros du modèle",
    ("recorder", "mic_from"): "d'où vient le micro (série GUANO ou dossier)",
    ("qc", "surveys"): "relevés datés du modèle (hors relevé = écarté)",
    ("qc", "expected_duration_s"): "durée attendue des enregistrements (durée anormale = écarté)",
    ("audio", "channel_rules"): "règles de piste de micros du modèle",
    ("audio", "channel"): "piste lue",
    ("plan", None): "plan de tirage du modèle (jeux, stations, sites)",
    ("peak_hours_local", None): "heures de pic de la cible du modèle",
    ("activity", "reference"): "activité attendue de la cible du modèle (heures de pic, mois "
    "forts et faibles), à laquelle les courbes sont comparées",
    ("signal", None): "bande, durée et rythme du chant de la cible du modèle",
    ("signal_processing", "columns"): "descripteurs choisis pour le chant du modèle",
    ("signal_processing", "upstream"): "filtre appliqué au son avant l'encodeur",
    ("signal_processing", "gap_radius_s"): "rayon des chants manqués suspects",
    ("aggregate", None): "règle qui dit un enregistrement positif",
    ("cluster", None): "regroupement réglé sur les sites du modèle",
    ("selection", "phenology"): "heures et mois où choisir les écoutes",
}
# Ceux qui tiennent à l'espèce du modèle : à revoir seulement si les cibles ne sont pas les
# siennes. Signalés, jamais mis en commentaire : un projet peut partir exprès d'une espèce proche.
TARGET_SETTINGS = frozenset(
    {
        ("activity", "reference"),
        ("signal", None),
        ("signal_processing", "columns"),
        ("signal_processing", "upstream"),
        ("signal_processing", "gap_radius_s"),
        ("aggregate", None),
        ("cluster", None),
        ("selection", "phenology"),
    }
)


def _same_targets(folder: Path, model: str | Path | None) -> bool:
    """Le détecteur a-t-il les cibles de `model` (mêmes espèces, mêmes codes) ? Sans modèle donné :
    non, ses réglages d'espèce sont alors à revoir. Un `cibles.yaml` absent ou mal formé : non
    aussi, sans erreur (le détecteur est déjà créé, et ne reprend pas ces cibles)."""
    if model is None:
        return False

    def read(where: Path) -> set[tuple[str, str]]:
        return {(t["espece"].strip().lower(), t["code"].lower()) for t in _read_codes(where)}

    try:
        return read(folder) == read(detecteurs.detector_dir(model))
    except (OSError, ValueError, AttributeError, TypeError):
        return False


def model_warnings(folder: Path, model: str | Path | None = None) -> list[str]:
    """Réglages repris d'un modèle qui ne valent sans doute pas pour un autre détecteur : jeux
    comptés par l'inventaire (`inventaire.datasets`), inventaire coupé (`pipeline.ingest: off`),
    chemins (`paths`), réglages de terrain (`FIELD_SETTINGS` : enregistreurs, relevés, pistes,
    plan, heures de pic ; F36 de l'audit de portabilité), correspondances retirées (B17). Les
    réglages propres à l'espèce (`TARGET_SETTINGS` : activité, signal, descripteurs, agrégation…)
    ne sont dits que si les cibles diffèrent de celles de `model`."""
    from kit.core.config import parse_yaml

    path = folder / detecteurs.CONFIG_NAME
    text = path.read_text(encoding="utf-8") if path.is_file() else ""
    raw = parse_yaml(path, text)

    def setting(section: str, key: str) -> object:  # section mal formée (un mot) : rien à en dire
        value = raw.get(section)
        return value.get(key) if isinstance(value, dict) else None

    out = []
    if setting("inventaire", "datasets") is not None:
        out.append(
            "inventaire.datasets repris du modèle : seuls ces jeux seront comptés ; le remettre à "
            "null pour compter tous les jeux de audio/"
        )
    if setting("pipeline", "ingest") == "off":
        out.append("pipeline.ingest: off repris du modèle : le clic 1 n'inventoriera rien")
    if raw.get("paths"):
        out.append("section paths reprise du modèle : ses chemins partent de ce dossier")
    if COMMENTED_PATHS in text:
        out.append(
            "section paths du modèle mise en commentaire : ses chemins menaient à ses données ; "
            "ceux de ce détecteur partent de son dossier (local.yaml pour des données ailleurs)"
        )
    same = _same_targets(folder, model)
    for (section, key), what in FIELD_SETTINGS.items():
        of_target = (section, key) in TARGET_SETTINGS
        if of_target and same:
            continue
        value = raw.get(section) if key is None else setting(section, key)
        if value not in (None, [], {}):
            name = section if key is None else f"{section}.{key}"
            scope = "cette cible" if of_target else "ces enregistreurs et ces relevés"
            out.append(
                f"{name} repris du modèle : {what} ; à refaire pour {scope}, ou retirer (valeur "
                "générique de config/default.yaml)"
            )
    if DROPPED_CORRESPONDENCES in text:
        out.append(
            "annotations.correspondances : celles du modèle visaient ses cibles, retirées ; à "
            "refaire pour les étiquettes des tables reçues"
        )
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
    for warning in model_warnings(folder, args.modele) if args.modele else []:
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
