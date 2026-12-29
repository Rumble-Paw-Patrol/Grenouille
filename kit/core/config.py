"""Chargement de la configuration YAML, en couches.

Dans l'ordre, chacune fusionnée clé par clé par-dessus la précédente (`_merge`) :
1. `config/default.yaml` : générique, rien d'un détecteur ni d'une machine ;
2. `detecteurs/<Nom>/detecteur.yaml` du détecteur (`kit.core.detecteurs`) ;
3. `config/machine.yaml` s'il existe (ignoré par git) : réglages de la machine communs à tous
   les détecteurs (poids des encodeurs, OpenVINO…) ;
4. le fichier passé à `--config`, sinon le fichier local du détecteur s'il existe
   (`detecteurs/<Nom>/local.yaml`) : `--config` le remplace, il ne s'y ajoute pas.

Fusion : une valeur `null` d'une couche garde celle d'en dessous pour une section (vide,
commentée) et pour un chemin de `paths` (`db:` laissé vide, ou `db: ""`), sauf `root`, `weights` et
`queues`, où vide a un sens ; ailleurs, `null` remplace la valeur simple d'en dessous
(`campaign_gap_days`). Un dictionnaire vide `{}` explicite la remplace, et retire donc ce qu'une
couche du dessous y avait mis (F40 de l'audit de portabilité : `decision.prevalence: {}`,
`openvino: {}`).

Chemins : un chemin relatif de `paths` part de `paths.root`, elle-même relative au dossier du
détecteur (vide : ce dossier, le cas de tous les détecteurs). Des données rangées ailleurs
(disque externe) se déclarent chemin par chemin, en absolu, dans le fichier local. Seule
exception : une `paths.root` relative écrite dans le fichier de `--config` part du dossier de ce
fichier (B18 : `anuraset/anuraset.yaml` a sa propre racine, quel que soit le détecteur lancé).
"""

from __future__ import annotations

import difflib
import os
import re
import sys
from pathlib import Path
from typing import Any

import yaml

from kit.core import detecteurs
from kit.core.heures import check_config_ranges
from kit.core.locate import on_network

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CONFIG = PROJECT_ROOT / "config" / "default.yaml"
MACHINE_CONFIG = Path(os.environ.get("KIT_MACHINE") or PROJECT_ROOT / "config" / "machine.yaml")


def default_user_config(detecteur: str | Path | None = None) -> Path | None:
    """Fichier local du détecteur s'il existe (`detecteurs/<Nom>/local.yaml`) : la commande et
    le poste le prennent sans `--config`."""
    local = detecteurs.local_file(detecteur)
    return local if local.is_file() else None


# Chemins de `paths` où vide a un sens : dossier du détecteur, `models`, files du détecteur.
EMPTY_PATHS = ("root", "weights", "queues")


def _is_blank(value: Any) -> bool:
    """Chemin laissé vide : `null`, ou un texte sans rien (`db: ""`), qui désignait le dossier du
    détecteur lui-même."""
    return value is None or (isinstance(value, str) and not value.strip())


def _merge(base: dict[str, Any], override: dict[str, Any], where: str = "") -> dict[str, Any]:
    """`override` par-dessus `base`, section par section. Une section vide dans le fichier
    utilisateur (`qc:` suivi de commentaires seulement, lue None) garde celle par défaut au
    lieu de la remplacer par None. Un dictionnaire vide `{}` écrit remplace celui d'en dessous
    (F40 : le seul moyen de retirer `decision.prevalence` ou `openvino` d'une couche du
    dessous). Un chemin de `paths` laissé vide (`null` ou "") garde aussi celui d'en dessous, sauf
    `EMPTY_PATHS` ; les autres valeurs simples prennent le `null` écrit. `where` : section où
    l'on est (« paths. »)."""
    out = dict(base)
    for key, value in override.items():
        if value is None and isinstance(out.get(key), dict):
            continue
        if where == "paths." and key in out and key not in EMPTY_PATHS and _is_blank(value):
            continue
        if isinstance(value, dict) and value and isinstance(out.get(key), dict):
            out[key] = _merge(out[key], value, f"{where}{key}.")
        else:
            out[key] = value
    return out


class _DuplicateKey(yaml.MarkedYAMLError):
    """Une clé écrite deux fois dans la même section."""


class _Loader(yaml.SafeLoader):
    """`SafeLoader` qui refuse une clé écrite deux fois dans une même section : PyYAML garde la
    dernière et perd la première avec tout son contenu, sans un mot. Jugé à la lecture du texte,
    avant les reprises d'ancre (`<<`), qui, elles, ont le droit de remplacer une valeur."""

    def compose_mapping_node(self, anchor: str | None) -> yaml.MappingNode:
        node = super().compose_mapping_node(anchor)
        seen: dict[tuple[str, str], int] = {}
        for key, _ in node.value:
            if not isinstance(key, yaml.ScalarNode) or key.tag == "tag:yaml.org,2002:merge":
                continue  # deux « << » : PyYAML les réunit, rien n'est perdu
            line = key.start_mark.line + 1
            first = seen.get((key.tag, key.value))
            seen[key.tag, key.value] = line
            if first is not None:
                raise _DuplicateKey(
                    problem=f"« {key.value} » est écrit deux fois, lignes {first} et {line}",
                    problem_mark=key.start_mark,
                )
        return node

    def construct_object(self, node: yaml.Node, deep: bool = False) -> Any:
        """Une valeur impossible (date 2026-13-45) : PyYAML ne dit pas où, on le note."""
        try:
            return super().construct_object(node, deep)
        except ValueError as error:
            if getattr(error, "problem_mark", None) is None:
                error.problem_mark = node.start_mark
            raise


# (fragment du message de PyYAML, cause fréquente et quoi faire), le premier qui convient. Cherché
# dans `problem` et `context`, jamais dans la ligne du fichier que PyYAML recopie ; un fragment
# compte plusieurs mots, car `problem` cite parfois une étiquette du fichier (« stage »).
_BLOCK_START = "les lignes d'une même section commencent par le même nombre d'espaces"
YAML_CAUSES = (
    (
        "'\\t' that cannot start any token",
        "une touche Tabulation au début de la ligne. La remplacer par des espaces",
    ),
    (
        "cannot start any token",
        "une valeur qui commence par un signe réservé (%, @, `). La mettre entre guillemets "
        "simples : 'valeur'",
    ),
    (
        ("escape character", "escape sequence"),
        "un chemin Windows entre guillemets doubles. L'écrire avec des / (D:/terrain/audio) ou "
        "entre guillemets simples ('D:\\terrain\\audio') : entre guillemets doubles, "
        "l'antislash commence un caractère spécial",
    ),
    (
        "mapping values are not allowed",
        f"une ligne mal alignée sur celle du dessus ({_BLOCK_START}), un deux-points oublié sur "
        "la ligne du dessus, ou une valeur qui contient « : » et demande des guillemets",
    ),
    (
        "expected '<document start>'",
        "une ligne ajoutée au mauvais endroit, au-dessus de celle-ci : souvent un réglage en "
        "retrait, sans le titre de sa section, au milieu des explications qui commencent par #. "
        "Le déplacer sous le titre de sa section",
    ),
    (
        "could not find expected ':'",
        "une ligne sans deux-points au-dessus de celle-ci. Un réglage s'écrit « nom: valeur », "
        "avec une espace après les deux-points",
    ),
    ("while scanning a quoted scalar", "un guillemet ouvert et jamais fermé"),
    (
        "expected ',' or",
        "un crochet [ ou une accolade { jamais fermés, une virgule oubliée, ou une apostrophe "
        "dans une valeur entre guillemets simples ('l'eau' : écrire \"l'eau\")",
    ),
    (
        "expected <block end>, but found '<scalar>'",
        "du texte après un guillemet ou un crochet fermant, souvent à cause d'une apostrophe dans "
        "une valeur entre guillemets simples ('l'eau'). Mettre toute la valeur entre guillemets "
        "doubles (\"l'eau\"), et rien après. Ou une ligne sans deux-points, à compléter",
    ),
    ("expected <block end>", f"une ligne mal alignée : {_BLOCK_START}"),
    (
        "special characters are not allowed",
        "un caractère invisible, venu d'un copier-coller. Effacer la ligne et la retaper",
    ),
    (
        "unhashable key",
        "une valeur qui commence par {. La mettre entre guillemets simples : '{{site}}'",
    ),
    (
        "expected a single document",
        "une ligne faite de trois tirets (---) au milieu du fichier. L'effacer",
    ),
    (
        ("scanning an alias", "scanning an anchor", "undefined alias"),
        "une valeur qui commence par * ou &. La mettre entre guillemets simples : '*'",
    ),
    (
        ("scanning a tag", "undefined tag handle", "constructor for the tag"),
        "une valeur qui commence par !. La mettre entre guillemets simples : '!'",
    ),
)


# « unit:recording » : un nom, un deux-points et la valeur collée. Ni un disque (D:/terrain, D:\\x :
# une seule lettre) ni une adresse (http://…). Le nom peut être entre guillemets (dossiers).
_GLUED = re.compile(
    r"\s*(?:- +)?(?![^\W\d]:[/\\])"
    r"(?P<key>[^\W\d][\w.\-]*|\"[^\"]*\"|'[^']*'):(?!//)(?P<value>[^\s:].*)"
)
_GLUED_ERRORS = (
    "mapping values are not allowed", "could not find expected ':'", "expected <block end>"
)  # fmt: skip


def _written_apart(match: re.Match[str]) -> str:
    return f"« {match['key']}: {match['value'].rstrip()} »"


def _forgotten_space(match: re.Match[str]) -> str:
    return f"une espace oubliée après le deux-points. Écrire {_written_apart(match)}"


def _stops_at(text: str) -> tuple[int, int] | None:
    """(ligne, colonne), depuis 0, où la lecture de `text` s'arrête ; None s'il se lit."""
    try:
        yaml.compose(text, Loader=_Loader)
    except yaml.MarkedYAMLError as error:
        mark = error.problem_mark or error.context_mark
        return (mark.line, mark.column) if mark else (0, 0)
    return None


def _glued_setting(text: str, stop: tuple[int, int]) -> tuple[int, str] | None:
    """(ligne, cause) si l'erreur trouvée en `stop` (`_stops_at`) vient d'un réglage écrit sans
    espace après son deux-points. YAML y lit du texte, et ne s'arrête qu'au deux-points suivant :
    sur la même ligne si la valeur est entre accolades (« Kaw:{C: [x]} »), sinon au réglage
    d'après, dont la ligne est juste, elle. Vérifié en remettant l'espace : la lecture doit aller
    plus loin ; sinon la ligne essayée est correcte (« - S4A:2MA », texte sous « note: | ») et la
    faute est ailleurs. Plusieurs lignes collées de suite : la première."""
    lines = text.splitlines()
    own = _GLUED.fullmatch(lines[stop[0]]) if stop[0] < len(lines) else None
    if own is not None:
        lines[stop[0]] = f"{lines[stop[0]][: own.start('value')]} {own['value']}"
        stop = (stop[0], stop[1] + 1)  # l'espace remise décale la même erreur d'une colonne
        now = _stops_at("\n".join(lines))
        if now is None or now > stop:
            return stop[0] + 1, _forgotten_space(own)
    for index in range(min(stop[0], len(lines)) - 1, -1, -1):
        content = lines[index].strip()
        if not content or content.startswith("#"):
            continue
        match = _GLUED.fullmatch(lines[index])
        if match is None:
            return None
        lines[index] = f"{lines[index][: match.start('value')]} {match['value']}"
        now = _stops_at("\n".join(lines))
        if now is None or now > stop:
            return index + 1, _forgotten_space(match)
    return None


def _yaml_error(path: Path, text: str, error: Exception) -> ValueError:
    """L'erreur de lecture en français simple : le fichier, la ligne, une cause fréquente et quoi
    faire, puis le message de PyYAML (cité par le guide, étape 11). Une clé en double n'a pas
    besoin de cause : elle est dite, avec ses deux lignes."""
    if isinstance(error, _DuplicateKey):
        return ValueError(
            f"{path} : {error.problem}. Seule la dernière serait lue, et la première perdue avec "
            "tout son contenu : réunir les deux sous un seul titre"
        )
    original = " ".join(str(error).split())
    mark = getattr(error, "problem_mark", None)
    line = None if mark is None else mark.line + 1
    # Les mots de PyYAML seulement : `original` recopie aussi la ligne fautive du fichier.
    said = " ".join(
        str(part)
        for part in (getattr(error, name, None) for name in ("context", "problem", "reason"))
        if part
    )
    if "while scanning a quoted scalar" in said and "end of stream" in said:
        line = error.context_mark.line + 1  # où le guillemet s'ouvre, pas la fin du fichier
    if isinstance(error, yaml.reader.ReaderError):
        line = text.count("\n", 0, error.position) + 1
    if isinstance(error, yaml.YAMLError):
        cause = next(
            (
                why
                for parts, why in YAML_CAUSES
                if any(part in said for part in ((parts,) if isinstance(parts, str) else parts))
            ),
            None,
        )
        if mark is not None and any(part in said for part in _GLUED_ERRORS):
            line, cause = _glued_setting(text, (mark.line, mark.column)) or (line, cause)
    else:  # PyYAML lit « 2026-13-45 » comme une date
        cause = "une date ou un nombre impossible. L'écrire entre guillemets si c'est du texte"
    where = "" if line is None else f", ligne {line}"
    why = f". Cause fréquente : {cause}" if cause else ""
    return ValueError(f"{path} : YAML illisible{where}{why}. Message d'origine : {original}")


def not_utf8(path: Path, error: UnicodeDecodeError) -> ValueError:
    """Fichier qui n'est pas en UTF-8 (réenregistré en ANSI par un vieil éditeur ou `Set-Content`
    de Windows PowerShell 5.1) : l'erreur qui le nomme et dit quoi faire (F65)."""
    return ValueError(
        f"{path} n'est pas en UTF-8 (octet {error.object[error.start]:#x} à la position "
        f"{error.start}, souvent un accent enregistré en ANSI) : le rouvrir et l'enregistrer "
        "en UTF-8 (Bloc-notes : Enregistrer sous, Encodage UTF-8)"
    )


def parse_yaml(path: Path | str, text: str) -> Any:
    """`text`, le contenu de `path` (nommé dans l'erreur), lu en YAML ; {} s'il est vide. YAML
    invalide (chemin Windows entre guillemets doubles, « \\U ») ou clé écrite deux fois :
    ValueError qui nomme le fichier, la ligne et dit quoi faire (`_yaml_error`)."""
    try:
        return yaml.load(text, Loader=_Loader) or {}
    except (yaml.YAMLError, ValueError) as error:
        raise _yaml_error(path, text, error) from error


def read_yaml(path: Path | str) -> dict[str, Any]:
    """Un fichier YAML écrit à la main (réglages, cibles, registre) : la lecture commune du kit,
    à prendre au lieu de `yaml.safe_load`, qui garde sans un mot la dernière de deux clés de même
    nom. ValueError qui nomme le fichier s'il ne se lit pas (`not_utf8`, `parse_yaml`) ou n'est
    pas une suite de clés ; OSError s'il manque."""
    try:
        text = Path(path).read_text(encoding="utf-8-sig")
    except UnicodeDecodeError as error:
        raise not_utf8(path, error) from error
    data = parse_yaml(path, text)
    if not isinstance(data, dict):
        raise ValueError(f"{path} : une suite de clés « nom: valeur » est attendue")
    return data


def _read_layer(path: Path, own_root: bool = False) -> dict[str, Any]:
    """Une couche, lue par `read_yaml`. `own_root` (le fichier de `--config`) : une `paths.root`
    relative y part du dossier du fichier, pas de celui du détecteur (B18 de l'audit de
    portabilité)."""
    data = read_yaml(path)
    if "sequential" in data:  # ancien nom de la section signal_processing (n° 175)
        data.setdefault("signal_processing", data.pop("sequential"))
    root = (data.get("paths") or {}).get("root") if isinstance(data.get("paths"), dict) else None
    if own_root and root and not Path(root).expanduser().is_absolute():
        resolved = Path(os.path.normpath(Path(path).resolve().parent / Path(root).expanduser()))
        data["paths"] = {**data["paths"], "root": str(resolved)}
    return data


# Sections que `default.yaml` n'a pas (`OPTIONAL_KEYS`), lues comme les autres.
OPTIONAL_SECTIONS = ("plan", "anuraset")
# Laissées par `load_config` : l'application s'ouvre, et sa page (Têtes, Données et contrôles) dit
# la faute. Toute commande s'arrête avant de commencer, code 2 (`deferred_faults`, `cli.main`),
# et le bouton « Refaire l'inventaire » de même, code 1 (`application/refaire.main`).
SELF_CHECKED = ("decision", "recorder.dataset_utc_offset_h")


def _value_in(node: Any, keys: tuple[str, ...]) -> Any:
    """Ce qui est écrit sous `keys` (section, sous-section…) dans `node` ; None si rien."""
    for key in keys:
        node = node.get(key) if isinstance(node, dict) else None
    return node


def _keep_faults(below: dict[str, Any], merged: dict[str, Any]) -> None:
    """Remet dans `merged` les sections de `SELF_CHECKED` fautives dans `below` (les couches du
    dessous) et qu'une couche du dessus, correcte, vient de remplacer : la faute se perdrait sans
    un mot, avec les valeurs par défaut de la section. Comme pour les autres sections, chaque
    fichier doit être correct."""
    for dotted in SELF_CHECKED:
        *parents, last = dotted.split(".")
        fault = _value_in(below, (*parents, last))
        now = _value_in(merged, (*parents, last))
        if fault is None or isinstance(fault, dict) or not (now is None or isinstance(now, dict)):
            continue
        node = merged
        for key in parents:
            node = node.setdefault(key, {})
        node[last] = fault


def _check_sections(
    path: Path | str, data: dict[str, Any], known: dict[str, Any], skip: tuple[str, ...] = ()
) -> None:
    """ValueError si une section de réglages de `known` (un dictionnaire, à toute profondeur) est
    dans `data`, lue de `path`, autre chose qu'une suite de réglages : « paths: » suivi du seul
    « root:D:/audio » est du YAML valable, lu comme un texte, et le code qui y cherche un réglage
    s'arrêtait en trace. Vide (null) : laissée, `_merge` garde celle d'en dessous. `skip` :
    sections non jugées (`SELF_CHECKED`)."""

    def walk(node: dict[str, Any], below: dict[str, Any], parents: tuple[str, ...]) -> None:
        for key, value in node.items():
            if value is None or not isinstance(below.get(key), dict):
                continue
            if not isinstance(value, dict):
                if ".".join((*parents, key)) in skip:
                    continue
                raise _not_a_section(path, (*parents, key), value)
            walk(value, below[key], (*parents, key))

    walk(data, {**{name: {} for name in OPTIONAL_SECTIONS}, **known}, ())


def _not_a_section(path: Path | str, keys: tuple[str, ...], value: Any) -> ValueError:
    """L'erreur de `_check_sections` : le fichier, la ligne de la section `keys` et quoi écrire."""
    text = Path(path).read_text(encoding="utf-8-sig")
    lines = text.splitlines()
    name = ".".join(str(key) for key in keys)
    node = yaml.compose(text, Loader=_Loader)
    for key in keys:  # la section, puis sa sous-section… ; introuvable (ancre) : sans ligne
        pairs = node.value if isinstance(node, yaml.MappingNode) else []
        node = next((v for k, v in pairs if k.value == str(key)), None)
    where = "" if node is None else f", ligne {node.start_mark.line + 1}"
    if node is not None and isinstance(node, yaml.ScalarNode):
        match = _GLUED.fullmatch(lines[node.start_mark.line])
        # Seule sur sa ligne : « paths: D:/x » (la valeur suit le titre) n'est pas cette faute.
        if match and match["key"] != keys[-1] and node.value.startswith(f"{match['key']}:"):
            return ValueError(
                f"{path}{where} : une espace oubliée après le deux-points, dans la section "
                f"« {name} ». Écrire {_written_apart(match)}"
            )
    return ValueError(
        f"{path}{where} : « {name} » est une section, elle attend des réglages « nom: valeur », "
        f"un par ligne sous son titre, en retrait ; lu : {str(value)[:80]!r}"
    )


def read_settings(path: Path | str) -> dict[str, Any]:
    """Les réglages d'un fichier seul (le `detecteur.yaml` d'un modèle), refusés comme le ferait
    `load_config` s'il ne se lit pas ou si une section n'en est pas une (`SELF_CHECKED` aussi)."""
    data = _read_layer(Path(path))
    _check_sections(path, data, _read_layer(DEFAULT_CONFIG))
    return data


def config_layers(path: Path | None = None, detecteur: str | Path | None = None) -> list[Path]:
    """Fichiers lus par `load_config`, dans l'ordre de fusion (seulement ceux qui existent, sauf
    `path`, qui doit exister) : pour savoir quoi surveiller avant de relire la configuration."""
    layers = [DEFAULT_CONFIG]
    own = detecteurs.config_file(detecteur)
    if own.is_file():
        layers.append(own)
    if MACHINE_CONFIG.is_file():
        layers.append(MACHINE_CONFIG)
    user = Path(path) if path is not None else default_user_config(detecteur)
    if user is not None:
        layers.append(user)
    return layers


def load_config(path: Path | None = None, detecteur: str | Path | None = None) -> dict[str, Any]:
    """Configuration complète du détecteur `detecteur` (défaut : celui du processus,
    `detecteurs.current()`), couche par couche (docstring du module). `path` (`--config`)
    remplace le fichier local du détecteur. Le résultat porte `cfg["detecteur"]` : son nom et
    son dossier (chemin absolu), d'où partent les chemins relatifs (`config_path`)."""
    folder = detecteurs.detector_dir(detecteur)
    cfg = _load(path, folder)
    _check_own_data(cfg)
    check_config_ranges(cfg)  # plages d'heures : bornes dans [0, 24] (`core.heures`)
    check_text_values(cfg)  # S16 : site, micro, jeu, relevé écrits en nombres
    return cfg


_SAID: set[str] = set()  # dossiers déjà signalés par ce processus


def _say_missing_settings(folder: Path) -> None:
    """Un détecteur en service sur ce poste (`local.yaml`, `cibles.yaml`) sans `detecteur.yaml` :
    le dire une fois, sur la sortie d'erreur. Sans ce fichier, il tournerait avec les réglages
    génériques (heure, identifiants, pistes, points d'écoute de test) sans que rien ne le montre.
    Cas réel : un fichier gardé dans un dépôt privé, pas encore récupéré sur ce poste."""
    if detecteurs.config_file(folder).is_file() or str(folder) in _SAID:
        return
    if not (detecteurs.local_file(folder).is_file() and detecteurs.targets_file(folder).is_file()):
        return
    _SAID.add(str(folder))
    print(
        f"Attention : {detecteurs.config_file(folder)} est absent. {folder.name} tourne avec les "
        "réglages génériques, et aucun point d'écoute n'est réservé au test. Le récupérer avant "
        "tout calcul (scripts/depots.sh pull si un dépôt privé le garde)",
        file=sys.stderr,
        flush=True,
    )


def _load(path: Path | None, folder: Path, check: bool = True) -> dict[str, Any]:
    """Les couches fusionnées du détecteur du dossier `folder`, sans la garde ; une section qui
    n'en est pas une est refusée (`_check_sections`, sauf `SELF_CHECKED`, dont la faute reste
    dans le résultat même si une couche du dessus est correcte : `_keep_faults`). `check=False`
    (`_written_paths`) : rien n'est refusé, pour que les chemins restent connus malgré une faute
    ailleurs ; une section `paths` fautive est passée, ceux des couches du dessous restent."""
    _say_missing_settings(folder)
    cfg: dict[str, Any] = {}
    generic: dict[str, Any] = {}
    explicit = Path(path).resolve() if path is not None else None
    for layer in config_layers(path, folder):
        own = explicit is not None and Path(layer).resolve() == explicit
        data = _read_layer(layer, own_root=own)
        # Comparé à default.yaml seul : `decision.prevalence` y est une valeur simple, qu'un
        # détecteur peut écrire par cible et son `local.yaml` remplacer par un nombre.
        generic = generic or data
        if check:
            _check_sections(layer, data, generic, SELF_CHECKED)
        elif not isinstance(data.get("paths"), dict):
            data.pop("paths", None)
        below, cfg = cfg, _merge(cfg, data)
        if check:
            _keep_faults(below, cfg)
    cfg["detecteur"] = {"nom": folder.name, "dossier": str(folder)}
    return cfg


# Clés comparées aux dossiers de audio/<jeu>/<site>/<micro>/ ou au relevé : du texte. YAML lit
# `site: 12` en entier et `mic_id: 0012` en 10 (octal) ; ils ne valent alors jamais « 12 » ni
# « 0012 » (S16 de l'audit de portabilité : hors relevé, horloge, piste, sans un message).
TEXT_KEYS = ("survey", "site", "dataset", "mic_id")


def check_text_values(cfg: dict[str, Any]) -> None:
    """ValueError si une clé de `TEXT_KEYS` d'une entrée de liste (`qc.surveys`,
    `recorder.clock_corrections`, `audio.channel_rules`…, partout dans la configuration) n'est
    pas du texte (nombre, booléen, date ; une liste de `mic_id` : chacun de ses éléments) : le
    message demande des guillemets. Vide (null) : laissé."""

    def walk(node: Any, where: str) -> None:
        if isinstance(node, dict):
            for key, value in node.items():
                walk(value, f"{where}.{key}" if where else str(key))
        elif isinstance(node, list):
            for i, item in enumerate(node):
                if isinstance(item, dict):
                    for key in TEXT_KEYS:
                        values = item.get(key)
                        for value in values if isinstance(values, list) else [values]:
                            if value is not None and not isinstance(value, str):
                                raise ValueError(
                                    f"{where}[{i}].{key} : {value!r} est lu comme un "
                                    f"{type(value).__name__}, pas comme un nom de dossier ; "
                                    f'l\'écrire entre guillemets ({key}: "…", ex. site: "12", '
                                    'mic_id: "0012" : sans guillemets, 0012 est lu 10)'
                                )
                walk(item, f"{where}[{i}]")

    walk({k: v for k, v in cfg.items() if k != "detecteur"}, "")


# Clés retirées : (section, clé) → ce qu'elles sont devenues. Une configuration d'avant qui les
# porte encore (local.yaml repris d'un README) est avertie au chargement de la CLI, au lieu de les
# ignorer sans un mot (F39 de l'audit de portabilité).
RETIRED_KEYS = {
    ("benchmark", key): (
        "retirée le 09/12/2026 (DECISIONS n° 231) : plus de négatifs présumés tirés près des "
        "positifs, le benchmark ne juge que les fenêtres écoutées ; la clé est ignorée"
    )
    for key in ("negatives_per_positive", "pairing", "slot_tolerance_min", "same_day_min_gap_min")
} | {
    ("", "prefilter"): (
        "ancienne section (DECISIONS n° 103), ignorée : ses réglages s'écrivent sous "
        "signal_processing.upstream"
    )
}


# Clés lues par le code mais absentes de `default.yaml` (facultatives, sans valeur par défaut) :
# chemin de la section → clés. `detecteur` est posée par `load_config`.
OPTIONAL_KEYS = {
    "": ("detecteur", "plan", "anuraset"),
    "recorder": ("filename_tz_h",),
    "signal": ("flanks_hz", "spec_band_hz"),
    "signal_processing.upstream.bandpass": ("band_hz",),
}
# Options d'une entrée de `encoders.models` lues par le code (`embedding/encoders/`, `poids.py`,
# `head_benchmark.load_tokens`) ; un dictionnaire : ses propres clés, vide : libres. À compléter
# avec le code qui en lit une nouvelle.
ENCODER_KEYS: dict[str, Any] = {
    **dict.fromkeys(("backend", "model", "checkpoint", "version", "file", "url", "md5")),
    **dict.fromkeys(("batch_size", "window_s", "sample_rate", "lowpass_hz", "logit_classes")),
    "transforms": {},
    "openvino": dict.fromkeys(("device", "batch_size", "precision", "requests")),
    "token_grid": dict.fromkeys(("time", "freq", "order")),
}
# Sections aux noms libres : grilles et encodeurs (les options d'un encodeur : `ENCODER_KEYS`).
FREE_SECTIONS = ("grids", "encoders.models")
# Leurs clés ne servent pas d'indice pour une clé mal placée : noms courts (C, p, weight…).
NOT_HINTS = (*FREE_SECTIONS, "regularization")


def unknown_keys(cfg: dict[str, Any]) -> list[tuple[str, str]]:
    """[(chemin, clé la plus proche ou vide)] des clés de `cfg` que `default.yaml` n'a pas :
    faute de frappe, clé mise dans la mauvaise section ou d'une autre version ; le code ne les
    lit pas (F39 de l'audit de portabilité). Hors `OPTIONAL_KEYS`, `RETIRED_KEYS` (dites à
    part), noms de `FREE_SECTIONS`, et contenu d'une section vide par défaut (`audio.renamed`,
    `selection.phenology`… : clés choisies par le détecteur). Les options d'un encodeur sont
    comparées à `ENCODER_KEYS`."""
    default = _read_layer(DEFAULT_CONFIG)
    places: dict[str, list[str]] = {}

    def index(node: dict[str, Any], where: str) -> None:
        for key, value in node.items():
            path = f"{where}.{key}" if where else str(key)
            places.setdefault(str(key), []).append(path)
            if isinstance(value, dict) and path not in NOT_HINTS:
                index(value, path)

    index(default, "")
    out = []

    def walk(node: dict[str, Any], known: dict[str, Any], where: str) -> None:
        for key, value in node.items():
            path = f"{where}.{key}" if where else str(key)
            if key in OPTIONAL_KEYS.get(where, ()) or (where, key) in RETIRED_KEYS:
                continue
            if key not in known:
                close = difflib.get_close_matches(str(key), [str(k) for k in known], n=1)
                elsewhere = places.get(str(key), [])
                near = f"{where}.{close[0]}".lstrip(".") if close else ""
                out.append((path, near or (elsewhere[0] if len(elsewhere) == 1 else "")))
            elif path not in FREE_SECTIONS and isinstance(value, dict) and known[key]:
                if isinstance(known[key], dict):
                    walk(value, known[key], path)

    walk(cfg, default, "")
    models = (cfg.get("encoders") or {}).get("models") or {}
    for name, spec in models.items():
        if isinstance(spec, dict):
            walk(spec, ENCODER_KEYS, f"encoders.models.{name}")
    return out


def deferred_faults(cfg: dict[str, Any]) -> list[str]:
    """Les sections de `SELF_CHECKED` qui n'en sont pas une dans `cfg`, une ligne chacune : le
    fichier, la ligne et quoi écrire (`_not_a_section`). Fichier donné à `--config`, que `cfg` ne
    nomme pas : la section et ce qui y est lu. Une faute que recouvre un fichier lu ensuite y est
    encore (`_keep_faults`) ; la même section fautive dans deux fichiers : le dernier lu."""
    owner = (cfg.get("detecteur") or {}).get("dossier")
    out = []
    for dotted in SELF_CHECKED:
        keys = tuple(dotted.split("."))
        value = _value_in(cfg, keys)
        if value is None or isinstance(value, dict):
            continue
        layers = reversed(config_layers(None, owner)) if owner else ()
        layer = next((p for p in layers if _value_in(_read_layer(p), keys) == value), None)
        if layer is not None:
            out.append(str(_not_a_section(layer, keys, value)))
        else:
            out.append(
                f"{dotted} : cette section attend des réglages « nom: valeur » (une espace après "
                f"le deux-points), un par ligne ; lu : {str(value)[:80]!r}"
            )
    return out


def config_warnings(cfg: dict[str, Any]) -> list[str]:
    """Avertissements sur la configuration chargée, une ligne chacun : sections laissées au
    chargement et illisibles (`deferred_faults`), clés retirées encore écrites (`RETIRED_KEYS`),
    clés inconnues (`unknown_keys`), base sur un partage réseau (reste de B35 :
    `locate.on_network`)."""
    out = deferred_faults(cfg)
    for (section, key), why in RETIRED_KEYS.items():
        if key in ((cfg.get(section) or {}) if section else cfg):
            out.append(f"{section}.{key} : {why}".lstrip("."))
    for path, near in unknown_keys(cfg):
        hint = f" ; peut-être {near} ?" if near else ""
        out.append(f"{path} : clé inconnue de config/default.yaml, ignorée{hint}")
    if (cfg.get("paths") or {}).get("db") and on_network(config_path(cfg, "db")):
        out.append(
            f"paths.db ({config_path(cfg, 'db')}) est sur un partage réseau : le journal de "
            "SQLite (WAL) n'y vaut que pour une seule machine à la fois ; deux postes ouverts "
            "sur cette base peuvent l'abîmer. La garder sur un disque local, et en donner une "
            "copie (kit <détecteur> copier-base <destination>)"
        )
    return out


# Chemins où un détecteur écrit : ils ne doivent être ceux d'aucun autre détecteur, ni contenus
# dans les siens, ni les contenir (F57 de l'audit de portabilité : jetons, jeu gelé et extraits
# compris). `raw` n'y est pas : l'audio n'est que lu, et deux détecteurs (Rain, Gunshot) peuvent
# partager un corpus ; ni `weights`, les poids des encodeurs, partagés exprès.
WRITTEN_PATHS = (
    "db", "embeddings", "reports", "models", "logits", "tokens", "frozen_test", "exports"
)


def _check_own_data(cfg: dict[str, Any]) -> None:
    """ValueError si le détecteur écrirait dans les données d'un autre : sa racine des chemins
    est la racine du dépôt (`paths.root: ../..` : le `data/` du dépôt n'est à aucun détecteur),
    ou l'un de ses chemins écrits (`WRITTEN_PATHS` : base, stocks, rapports, têtes) est celui
    d'un autre détecteur de `detecteurs/` sur cette machine (`_written_paths` : sa configuration
    résolue, son `local.yaml` et `config/machine.yaml` compris). C'est le cas d'un `local.yaml`
    copié d'un autre détecteur, ou d'un `--config` repris d'un autre : sans la garde,
    l'inventaire de l'un réécrirait les drapeaux de la base de l'autre. La même règle vaut pour
    tous les détecteurs. Deux chemins se heurtent s'ils sont égaux ou si l'un contient l'autre,
    comparés résolus (`os.path.realpath`, qui suit liens et jonctions ; F57). Le message nomme
    les deux dossiers et leurs fichiers locaux (F59 : une copie de dossier emporte son
    local.yaml, à effacer ou corriger dans la copie). Exception : le banc AnuraSet (section
    `anuraset`) range ses rapports dans un sous-dossier à son nom, qui peut être sous les
    rapports d'un détecteur (data/ du dépôt relié à ceux de Blanci : sans elle, le banc était
    refusé sous tout autre détecteur, reste de B18 et F56). Limite : un lecteur `subst` n'est
    pas résolu."""
    name = cfg["detecteur"]["nom"]
    if _same_path(paths_root(cfg), PROJECT_ROOT):
        raise ValueError(
            f"détecteur {name} : paths.root mène à la racine du dépôt, dont le data/ n'est à "
            "aucun détecteur. Vide : le dossier du détecteur ; des données rangées ailleurs se "
            f"déclarent chemin par chemin, en absolu, dans detecteurs/{name}/local.yaml."
        )
    own = cfg["detecteur"]["dossier"]
    bench = "anuraset" in cfg
    mine = {
        key: config_path(cfg, key) for key in WRITTEN_PATHS if (cfg.get("paths") or {}).get(key)
    }
    for other in detecteurs.list_detectors():
        folder = detecteurs.DETECTORS_DIR / other
        if _same_path(folder, own):
            continue
        for key, theirs in _written_paths(folder).items():
            for my_key, path in mine.items():
                if not _overlap(path, theirs):
                    continue
                same = _real(path) == _real(theirs)
                if bench and my_key == key == "reports" and not same:
                    continue
                how = "est celui" if same else f"recouvre paths.{key} ({theirs})"
                raise ValueError(
                    f"détecteur {name} : paths.{my_key} ({path}) {how} du "
                    f"détecteur {other} sur cette machine ({folder}). L'un des deux a repris "
                    "le local.yaml de l'autre (une copie de dossier l'emporte avec elle) : "
                    f"corriger ou effacer celui de la copie ({Path(own) / 'local.yaml'} ou "
                    f"{folder / 'local.yaml'}). Ne pas reprendre le local.yaml d'un "
                    f"autre détecteur, ni en copier `paths` : ceux de {name} vont dans "
                    f"detecteurs/{name}/local.yaml, et un chemin vide part de son dossier."
                )


# Chemins écrits de chaque détecteur, par dossier, avec la date des fichiers lus.
_WRITTEN: dict[str, tuple[tuple, dict[str, Path]]] = {}


def _written_paths(folder: Path) -> dict[str, Path]:
    """Chemins écrits (`WRITTEN_PATHS`) de la configuration résolue du détecteur de `folder` sur
    cette machine (default.yaml, son detecteur.yaml, machine.yaml, son local.yaml ; sans la
    garde : pas de récursion), gardés tant que ces fichiers ne changent pas. Une section fautive
    ne les cache pas (`_load`, `check=False`) : sa base resterait sinon ouverte à un autre
    détecteur. YAML illisible : {} (sa propre commande dira l'erreur)."""
    try:
        layers = config_layers(None, folder)
        stamp = tuple((str(p), p.stat().st_mtime_ns) for p in layers)
        known = _WRITTEN.get(str(folder))
        if known is not None and known[0] == stamp:
            return known[1]
        cfg = _load(None, folder, check=False)
        paths = {key: config_path(cfg, key) for key in WRITTEN_PATHS if cfg["paths"].get(key)}
    except (OSError, ValueError, KeyError, TypeError, yaml.YAMLError):
        return {}
    _WRITTEN[str(folder)] = (stamp, paths)
    return paths


def _same_path(a: Path, b: Path) -> bool:
    return os.path.normcase(os.path.abspath(a)) == os.path.normcase(os.path.abspath(b))


def _real(path: Path) -> Path:
    """Chemin résolu (liens, jonctions), casse normalisée sous Windows."""
    return Path(os.path.normcase(os.path.realpath(path)))


def _overlap(a: Path, b: Path) -> bool:
    """`a` et `b` sont le même chemin, ou l'un contient l'autre, une fois résolus (F57)."""
    if _same_path(a, b):
        return True
    ra, rb = _real(a), _real(b)
    return ra == rb or ra in rb.parents or rb in ra.parents


def project_path(value: str | Path) -> Path:
    """Chemin du code : un chemin relatif (« config/default.yaml ») part de la racine du
    dépôt, pas du dossier d'où la commande est lancée ; lancée depuis D:\\, elle écrirait sinon
    sur le disque externe (DECISIONS n° 144). Les chemins de `paths` passent par
    `config_path`, qui part de la racine du détecteur. « ~ » est développé (S104)."""
    path = Path(value).expanduser()
    return path if path.is_absolute() else PROJECT_ROOT / path


def detector_path(cfg: dict[str, Any], value: str | Path) -> Path:
    """Fichier d'un réglage du détecteur hors de `paths` (ex. `plan.partition_file`) : tel quel
    s'il est absolu, sinon relatif au dossier du détecteur (`cfg["detecteur"]["dossier"]`) ; une
    config sans détecteur (dictionnaire fait à la main) part de la racine du dépôt. « ~ » est
    développé (S104)."""
    path = Path(value).expanduser()
    if path.is_absolute():
        return path
    owner = (cfg.get("detecteur") or {}).get("dossier")
    return (Path(owner) if owner else PROJECT_ROOT) / path


def paths_root(cfg: dict[str, Any]) -> Path:
    """Racine des chemins relatifs de `paths` : `paths.root`, relative au dossier du détecteur
    (`cfg["detecteur"]["dossier"]`) ; vide, ce dossier. Une config sans détecteur (dictionnaire
    fait à la main, dans les tests) part de la racine du dépôt."""

    owner = (cfg.get("detecteur") or {}).get("dossier")
    base = Path(owner) if owner else PROJECT_ROOT
    root = (cfg.get("paths") or {}).get("root")
    if not root:
        return base
    root = Path(root).expanduser()
    return root if root.is_absolute() else Path(os.path.normpath(base / root))


def config_path(cfg: dict[str, Any], key: str) -> Path:
    """Chemin `paths.<key>` : tel quel s'il est absolu, sinon sous `paths_root(cfg)`. « ~ »
    (dossier de l'utilisateur, macOS et Linux) est développé, comme pour `paths.root` (S104 :
    sinon un dossier « ~ » était créé dans le détecteur). Un caractère de contrôle (tabulation,
    BEL… : « D:\\terrain » entre guillemets doubles, où « \\t » est une tabulation) :
    ValueError qui dit d'écrire des / ou des guillemets simples (F63). Les « .. » sont réduits,
    comme pour `paths.root` (`paths.logits: ../../data/logits` s'affichait
    « detecteurs/Blanci/../../data/logits » : reste de B20). Un chemin vide (None ou "") :
    ValueError, jamais un fichier nommé « None » ni le dossier du détecteur."""
    if _is_blank(cfg["paths"][key]):
        raise ValueError(
            f"paths.{key} est vide : écrire un chemin dans le local.yaml du détecteur (ou le "
            "fichier de --config), ou y retirer la ligne pour garder le chemin par défaut"
        )
    value = str(cfg["paths"][key])
    if any(ord(c) < 32 for c in value):
        shown = value.encode("unicode_escape").decode("ascii")
        raise ValueError(
            f"paths.{key} : {shown!r} contient un caractère de contrôle ; un chemin Windows "
            "entre guillemets doubles lit « \\t », « \\a »… comme des caractères spéciaux. "
            "Écrire des / (D:/terrain/audio) ou des guillemets simples ('D:\\terrain\\audio')"
        )
    path = Path(value).expanduser()
    path = path if path.is_absolute() else paths_root(cfg) / path
    return Path(os.path.normpath(path)) if ".." in path.parts else path


def weights_dir(cfg: dict[str, Any]) -> Path:
    """Dossier des poids des encodeurs (bacpipe, paquets ONNX, BirdNET 3.0) : `paths.weights`,
    partagé entre détecteurs (souvent dans `config/machine.yaml`) ; vide, `paths.models` (les
    têtes du détecteur), comme avant le template."""
    if (cfg.get("paths") or {}).get("weights"):
        return config_path(cfg, "weights")
    return config_path(cfg, "models")
