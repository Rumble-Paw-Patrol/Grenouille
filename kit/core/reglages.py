"""Écrire un choix dans le `detecteur.yaml` d'un détecteur, sans toucher au reste du fichier.

L'application (DECISIONS n° 225) écrit dans le `detecteur.yaml` du projet ce qu'on valide à
chaque étape (contrôles, encodeurs, têtes), pour qu'un passage se rejoue à l'identique, par
l'application comme par les lanceurs. Ces fichiers sont écrits à la main et commentés (chaque
valeur avec sa source et sa limite) : on ne les relit pas pour les réécrire en entier, ce qui
perdrait les commentaires et la mise en forme (ruamel garde les commentaires, mais remet sur
une ligne ou réindente des listes écrites sur plusieurs, comme `audio.channel_rules`).

Ligne par ligne (`write_settings`) : seule la ligne de la clé change (sa valeur, en style YAML
en ligne : `[birdnet, perch_v2]`), avec son commentaire de fin de ligne ; une ligne
« # Choisi dans l'application le JJ/MM/AAAA : <raison>. » est posée au-dessus, ou remplacée si
elle y est déjà. Une clé absente est ajoutée à la fin de sa section, une section absente à la
fin du fichier. Les fins de ligne (CRLF de Blanci, LF des autres) et une éventuelle marque
d'ordre d'octets sont gardées. Le texte produit est relu avant d'être écrit : il doit donner
les mêmes réglages qu'avant, aux clés écrites près, sinon rien n'est écrit (`ValueError`). Un
fichier que le kit refuse de lire (`config.parse_yaml` : YAML illisible, titre écrit deux fois)
n'est jamais réécrit.

Limites : seules les clés de sections en bloc (`pipeline:` puis des lignes indentées) sont
reconnues ; une section écrite en ligne (`qc: {exclude: []}`) est refusée plutôt que réécrite.
Une valeur écrite sur plusieurs lignes est remplacée par une seule : les lignes de commentaire
qu'elle contenait remontent au-dessus de la clé, les commentaires de fin de ses lignes à elle
sont perdus.
"""

from __future__ import annotations

import copy
import os
import re
from collections.abc import Collection
from datetime import date
from pathlib import Path
from typing import Any

import yaml

from kit.core.config import not_utf8, parse_yaml

MARK = "# Choisi dans l'application le"
_KEY = re.compile(r"^(?P<indent> *)(?P<key>[A-Za-z0-9_][A-Za-z0-9_.\-]*)\s*:(?:\s+|$)(?P<rest>.*)$")


def format_value(value: Any) -> str:
    """Valeur en YAML sur une ligne : `[birdnet, perch_v2]`, `annotated`, `0.9`, `null`,
    `{a: 1}`. Les chaînes qui le demandent sont mises entre guillemets par yaml."""
    text = yaml.safe_dump(
        value, default_flow_style=True, allow_unicode=True, width=10**9, sort_keys=False
    ).strip()
    if text.endswith("\n..."):  # scalaire seul : yaml ajoute une fin de document
        text = text[: -len("\n...")].strip()
    if "\n" in text:
        raise ValueError(f"valeur impossible à écrire sur une ligne : {value!r}")
    return text


def _indent(line: str) -> int:
    return len(line) - len(line.lstrip(" "))


def _content(line: str) -> bool:
    """Ligne qui porte du YAML (ni vide, ni commentaire seul)."""
    stripped = line.strip()
    return bool(stripped) and not stripped.startswith("#")


def _split_comment(rest: str) -> tuple[str, str]:
    """(valeur, commentaire de fin de ligne) : un `#` précédé d'un blanc, hors guillemets. Un
    guillemet n'ouvre une chaîne qu'au début d'une valeur : une apostrophe dans un mot (`note:
    l'aube  # vu`) n'en est pas une."""
    quote = None
    for i, char in enumerate(rest):
        if quote:
            if char == quote:
                quote = None
        elif char in "'\"" and (i == 0 or rest[i - 1] in " \t[{,:"):
            quote = char
        elif char == "#" and (i == 0 or rest[i - 1] in " \t"):
            return rest[:i].rstrip(), rest[i:]
    return rest.rstrip(), ""


def _block_end(lines: list[str], i: int) -> int:
    """Indice qui suit la dernière ligne de contenu du bloc de la clé de la ligne `i` : lignes
    plus indentées qu'elle, ou éléments de liste `- …` à son niveau quand sa valeur est vide
    (YAML les accepte). Les lignes vides et les commentaires de la fin n'en font pas partie."""
    match = _KEY.match(lines[i])
    level = _indent(lines[i])
    empty = match is not None and not _split_comment(match["rest"])[0]
    last = i
    for j in range(i + 1, len(lines)):
        line = lines[j]
        if not _content(line):
            continue
        if _indent(line) > level or (
            empty and _indent(line) == level and line.lstrip(" ").startswith("- ")
        ):
            last = j
            continue
        break
    return last + 1


def _find_key(lines: list[str], start: int, end: int, level: int, key: str) -> int | None:
    """Ligne de la clé `key` parmi les enfants directs (indentation `level`) de `[start, end)`."""
    for i in range(start, end):
        line = lines[i]
        if not _content(line) or _indent(line) != level:
            continue
        match = _KEY.match(line)
        if match and match["key"] == key:
            return i
    return None


def _child_level(lines: list[str], start: int, end: int, parent: int) -> int:
    """Indentation des enfants d'une section : celle de sa première ligne de contenu, sinon
    celle du parent plus deux espaces."""
    for i in range(start, end):
        if _content(lines[i]) and _indent(lines[i]) > parent:
            return _indent(lines[i])
    return parent + 2


def _set(lines: list[str], path: list[str], value: Any, comment: str | None) -> list[str]:
    """`lines` avec la clé pointée `path` à `value` (voir le module)."""
    start, end, level, parent = 0, len(lines), 0, -1
    for depth, key in enumerate(path):
        last = depth == len(path) - 1
        found = _find_key(lines, start, end, level, key)
        if found is None:
            return _insert(lines, path[depth:], value, comment, start, end, level, parent)
        match = _KEY.match(lines[found])
        assert match is not None
        inline, _ = _split_comment(match["rest"])
        if last:
            return _replace(lines, found, value, comment)
        if inline and inline not in ("", "|", ">"):
            raise ValueError(
                f"{'.'.join(path[: depth + 1])} est écrit en ligne ({inline}) : réglage "
                "à changer à la main"
            )
        parent = _indent(lines[found])
        start, end = found + 1, _block_end(lines, found)
        level = _child_level(lines, start, end, parent)
    raise AssertionError("chemin vide")


def _choice_comment(indent: int, comment: str | None) -> list[str]:
    return [] if comment is None else [" " * indent + comment]


def _replace(lines: list[str], i: int, value: Any, comment: str | None) -> list[str]:
    match = _KEY.match(lines[i])
    assert match is not None
    indent = _indent(lines[i])
    _, trailing = _split_comment(match["rest"])
    end = _block_end(lines, i)
    # Commentaires d'une valeur écrite sur plusieurs lignes : remontés au-dessus de la clé.
    inner = [" " * indent + ln.strip() for ln in lines[i + 1 : end] if ln.strip().startswith("#")]
    above = i
    if comment is not None and i > 0 and lines[i - 1].strip().startswith(MARK):
        above = i - 1  # la marque d'un choix précédent est remplacée, pas empilée
    new = f"{' ' * indent}{match['key']}: {format_value(value)}"
    if trailing:
        new += f"  {trailing}"
    return [*lines[:above], *inner, *_choice_comment(indent, comment), new, *lines[end:]]


def _nested(path: list[str], value: Any, level: int, comment: str | None) -> list[str]:
    """Lignes d'une clé absente : sections intermédiaires, puis la clé et sa valeur."""
    out = []
    for depth, key in enumerate(path[:-1]):
        out.append(f"{' ' * (level + 2 * depth)}{key}:")
    indent = level + 2 * (len(path) - 1)
    out += _choice_comment(indent, comment)
    out.append(f"{' ' * indent}{path[-1]}: {format_value(value)}")
    return out


def _insert(
    lines: list[str],
    path: list[str],
    value: Any,
    comment: str | None,
    start: int,
    end: int,
    level: int,
    parent: int,
) -> list[str]:
    """Clé absente : ajoutée après la dernière ligne de contenu de sa section (`[start, end)`),
    ou, à la racine, à la fin du fichier après une ligne vide."""
    new = _nested(path, value, level, comment)
    if parent < 0:
        while lines and not lines[-1].strip():
            lines = lines[:-1]
        return [*lines, *([""] if lines else []), *new]
    return [*lines[:end], *new, *lines[end:]]


def _dotted(data: dict[str, Any], path: list[str], value: Any) -> None:
    for key in path[:-1]:
        child = data.get(key)
        if not isinstance(child, dict):
            child = {}
            data[key] = child
        data = child
    data[path[-1]] = value


def choice_comment(raison: str | None = None, when: date | None = None) -> str:
    """« # Choisi dans l'application le 07/12/2026 : <raison>. » (sans raison : « . »)."""
    text = f"{MARK} {(when or date.today()):%d/%m/%Y}"
    return f"{text} : {raison.rstrip('.')}." if raison else f"{text}."


def updated_text(
    text: str,
    values: dict[str, Any],
    raison: str | None = None,
    when: date | None = None,
    source: str | Path = "detecteur.yaml",
) -> str:
    """`text` (un `detecteur.yaml`) avec chaque clé pointée de `values` (`"pipeline.encoders"`)
    mise à sa valeur. Fins de ligne et marque d'ordre d'octets gardées. `ValueError` si le
    texte est déjà illisible (`source` : le nom qu'en dit l'erreur), si le résultat ne se relit pas
    ou ne donne pas les réglages attendus (ceux d'avant, aux clés écrites près). Une clé écrite
    sous une forme que ce module ne reconnaît pas (`"pipeline":`, entre guillemets) serait
    ajoutée une seconde fois : refusé aussi."""
    bom = "﻿" if text.startswith("﻿") else ""
    body = text[len(bom) :]
    newline = "\r\n" if "\r\n" in body else "\n"
    final = body.endswith(("\n", "\r"))
    lines = body.splitlines()
    before = parse_yaml(source, body)
    if not isinstance(before, dict):
        raise ValueError(f"{source} ne contient pas de sections YAML")
    expected = copy.deepcopy(before)
    comment = choice_comment(raison, when)
    for dotted, value in values.items():
        path = [part for part in str(dotted).split(".") if part]
        if not path:
            raise ValueError(f"clé vide : {dotted!r}")
        lines = _set(lines, path, value, comment)
        _dotted(expected, path, value)
    out = newline.join(lines) + (newline if final or not body else "")
    try:
        after = parse_yaml("texte modifié", out)
    except ValueError as error:
        raise ValueError(
            f"{source} ne peut pas être modifié par l'application, rien n'est écrit : réglage à "
            f"changer à la main ({', '.join(values)}). Une fois modifié, il ne se relirait "
            f"plus ({error})"
        ) from error
    if after != expected:
        raise ValueError(
            "le fichier modifié ne donne pas les réglages attendus : rien n'est écrit "
            f"({', '.join(values)})"
        )
    return bom + out


def write_settings(
    path: str | Path,
    values: dict[str, Any],
    raison: str | None = None,
    when: date | None = None,
    mark: Collection[str] = (),
) -> list[str]:
    """Écrit `values` (clés pointées → valeurs) dans le fichier YAML `path` (un
    `detecteur.yaml`), ligne par ligne (voir le module), et rend une ligne par clé changée
    (« pipeline.encoders : [birdnet] → [birdnet, perch_v2] »), vide si rien ne change (le
    fichier n'est alors pas touché). Écriture par un fichier temporaire remplacé d'un coup :
    un plantage n'en laisse jamais la moitié. Une clé de `mark` reçoit la marque du choix même
    si sa valeur ne change pas : la confirmer est un choix (`chosen_in_application`).
    Fichier illisible, titre écrit deux fois, ou `ValueError` de `updated_text` : rien d'écrit."""
    path = Path(path)
    raw = path.read_bytes() if path.exists() else b""
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as error:
        raise not_utf8(path, error) from error
    current = parse_yaml(path, text)
    changes, changed = [], {}
    for dotted, value in values.items():
        old: Any = current
        for key in str(dotted).split("."):
            old = old.get(key) if isinstance(old, dict) else None
        if old != value:  # une clé déjà à sa valeur n'est pas réécrite (ni marquée)
            changes.append(f"{dotted} : {format_value(old)} → {format_value(value)}")
            changed[dotted] = value
        elif dotted in mark and not chosen_in_application(path, dotted):
            changed[dotted] = value
    if not changed:
        return []
    new = updated_text(text, changed, raison, when, path)
    tmp = path.with_name(path.name + ".tmp")
    try:
        tmp.write_bytes(new.encode("utf-8"))
        os.replace(tmp, path)
    except OSError:  # fichier ouvert ailleurs (Windows), dossier en lecture seule
        tmp.unlink(missing_ok=True)
        raise
    return changes


def chosen_in_application(path: str | Path, dotted: str) -> bool:
    """La clé `dotted` du fichier `path` porte-t-elle la marque d'un choix fait dans
    l'application (`MARK`, ligne au-dessus) ? Distingue un choix validé d'un réglage d'origine,
    pour ce qu'une page coche par défaut."""
    try:
        lines = Path(path).read_text(encoding="utf-8-sig").splitlines()
    except (OSError, UnicodeDecodeError):
        return False
    start, end, level = 0, len(lines), 0
    found = None
    for key in dotted.split("."):
        found = _find_key(lines, start, end, level, key)
        if found is None:
            return False
        start, end = found + 1, _block_end(lines, found)
        level = _child_level(lines, start, end, _indent(lines[found]))
    return bool(found) and lines[found - 1].strip().startswith(MARK)
