"""Schéma de labels (§5) et analyse des commentaires libres.

Les cibles du détecteur (une ou plusieurs espèces, ou taxons) viennent de `config/cible.yaml` :
code, nom, nom court, zones tampons de l'apprentissage et réglages du signal (bande, durée des
notes, rythme : `signal_of`) de chacune. Les labels qui les disent en dérivent
(`POSITIVE_LABELS`, `CHORUS_LABELS`, `UNCERTAIN_LABELS`, `target_of`). Pour en étudier
d'autres, on change ce fichier et la base annotée, pas le code.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import Any

TARGET_FILE = Path(__file__).resolve().parents[2] / "config" / "cible.yaml"
# Sans fichier : la cible de ce dépôt, A. blanci, et ses zones tampons.
_EDGES_DEFAULT = {"debut": 0.07, "fin": 0.2}
_TARGETS_DEFAULT = [{"espece": "Anomaloglossus blanci", "code": "blanci", "nom_court": "A. blanci"}]


def _short(name: str) -> str:
    """« Anomaloglossus blanci » → « A. blanci » ; un nom d'un mot (un genre) reste tel quel."""
    words = str(name).split()
    return f"{words[0][0]}. {' '.join(words[1:])}" if len(words) > 1 else str(name).strip()


def _default_targets(edges: dict) -> list[dict]:
    return [{**t, "tampons_s": dict(edges), "signal": {}} for t in _TARGETS_DEFAULT]


def read_targets(path: Path | None = None) -> dict:
    """Les cibles du détecteur (`config/cible.yaml`) : {"tampons_s" : par défaut, "cibles" :
    [{espece, code, nom_court, tampons_s, signal}, …]}, chaque cible complétée (nom : son code ;
    nom court : tiré du nom ; tampons : ceux par défaut ; signal : les seules clés qu'elle donne,
    le reste venant de la config, `signal_of`). Fichier manquant ou sans cible : A. blanci.
    L'ancien format, une seule cible à la racine (`code`, `espece`…), est relu."""
    import yaml

    try:
        data = yaml.safe_load((path or TARGET_FILE).read_text(encoding="utf-8")) or {}
    except OSError:
        data = {}
    edges = {**_EDGES_DEFAULT, **(data.get("tampons_s") or {})}
    items = data.get("cibles")
    if items is None and data.get("code"):
        items = [data]
    targets = []
    for item in items or _TARGETS_DEFAULT:
        code = str(item.get("code") or "").strip()
        if not code or code in {t["code"] for t in targets}:
            continue
        name = str(item.get("espece") or code).strip()
        targets.append(
            {
                "code": code,
                "espece": name,
                "nom_court": str(item.get("nom_court") or _short(name)).strip(),
                "tampons_s": {**edges, **(item.get("tampons_s") or {})},
                "signal": dict(item.get("signal") or {}),
            }
        )
    return {"tampons_s": edges, "cibles": targets or _default_targets(edges)}


TARGETS_FILE = read_targets()
TARGETS = TARGETS_FILE["cibles"]
TARGET_CODES = tuple(t["code"] for t in TARGETS)  # (« blanci », …) : le chant de chaque cible
TARGET_NAMES = tuple(t["nom_court"] for t in TARGETS)  # (« A. blanci », …)
# Les cibles en un texte, pour les libellés : « A. blanci », « A. blanci, Kwata »…
TARGETS_TEXT = ", ".join(TARGET_NAMES)
CHORUS_LABELS = tuple(f"{c}_chorus" for c in TARGET_CODES)  # plusieurs individus
UNCERTAIN_LABELS = tuple(f"{c}_uncertain" for c in TARGET_CODES)  # douteux : écartés
POSITIVE_LABELS = tuple(x for c in TARGET_CODES for x in (c, f"{c}_solo", f"{c}_chorus"))
# Intervalles qui disent où une cible a été entendue (les faux amis et autres taxons non).
TARGET_INTERVAL_LABELS = tuple(
    x for c in TARGET_CODES for x in (c, f"{c}_chorus", f"{c}_uncertain")
)
# Zones tampons de l'apprentissage : par défaut, et celles de chaque cible (début, fin), en s.
DEFAULT_EDGES_S = (
    float(TARGETS_FILE["tampons_s"]["debut"]),
    float(TARGETS_FILE["tampons_s"]["fin"]),
)
TARGET_EDGES_S = {
    t["code"]: (float(t["tampons_s"]["debut"]), float(t["tampons_s"]["fin"])) for t in TARGETS
}
# Réglages du signal propres à chaque cible (`cible.yaml`, bloc `signal`) : les seules clés
# données ; les autres viennent de la section `signal` de la config (`signal_of`).
TARGET_SIGNALS = {t["code"]: dict(t["signal"]) for t in TARGETS}
_TARGET_OF = {x: c for c in TARGET_CODES for x in (c, f"{c}_solo", f"{c}_chorus", f"{c}_uncertain")}


def target_of(label) -> str | None:
    """Code de la cible qu'une étiquette dit (« blanci_chorus » → « blanci »), None pour une
    étiquette hors cibles (faux ami, autre taxon, fond…)."""
    return _TARGET_OF.get(str(label)) if label is not None else None


def resolve_target(target: str | None = None) -> str:
    """La cible visée : `target`, ou la seule cible du détecteur s'il n'en a qu'une. ValueError
    si `target` n'est pas une cible, ou si le détecteur en a plusieurs et qu'aucune n'est dite
    (jamais de cible choisie à la place de l'utilisateur)."""
    if target is None:
        if len(TARGET_CODES) == 1:
            return TARGET_CODES[0]
        raise ValueError(f"plusieurs cibles ({', '.join(TARGET_CODES)}) : préciser laquelle")
    if target not in TARGET_CODES:
        raise ValueError(f"cible inconnue : {target} (cibles : {', '.join(TARGET_CODES)})")
    return target


def target_part(target: str | None, sep: str = ":") -> str:
    """Suffixe d'identifiant d'une cible (« :kwata ») : vide s'il n'y a qu'une cible, pour que
    les identifiants d'avant les cibles au pluriel restent valables."""
    return "" if len(TARGET_CODES) == 1 else f"{sep}{resolve_target(target)}"


def signal_of(cfg: dict, target: str | None = None) -> dict:
    """Réglages du signal d'une cible (bande, durée des notes, intervalles entre notes, seuil des
    débuts de notes) : la section `signal` de la config (`config/default.yaml`, valeurs par
    défaut), remplacée clé par clé par le bloc `signal` de la cible dans `config/cible.yaml`.
    `target` facultatif s'il n'y a qu'une cible (`resolve_target`)."""
    code = resolve_target(target)
    return {**(cfg.get("signal") or {}), **TARGET_SIGNALS.get(code, {})}


def signals_of(cfg: dict) -> dict[str, dict]:
    """{code : réglages du signal} de toutes les cibles, dans l'ordre de `cible.yaml`."""
    return {code: signal_of(cfg, code) for code in TARGET_CODES}


def edges_of(label) -> tuple[float, float]:
    """Zones tampons (début, fin) de l'apprentissage pour un intervalle de cette étiquette :
    celles de sa cible, celles par défaut hors cibles."""
    return TARGET_EDGES_S.get(target_of(label), DEFAULT_EDGES_S)


LABELS = (
    POSITIVE_LABELS
    + UNCERTAIN_LABELS
    + (
        "bird",
        "amphibian",
        "orthoptera",
        "amphibian_contact_call",
        "false_friend",
        "rain",
        "artefact_muffled",
        "artefact_in_bag",  # ancien nom de artefact_muffled (n° 203), encore lu
        "background",
        "other",
        "uncertain",
    )
)
QUALITIES = ("A", "B", "C")
# Origine d'un label = méthode de sélection qui a proposé la fenêtre (DECISIONS n° 99) : les
# tours d'annotation se comparent par source (lesquels trouvent des positifs, lesquels des
# négatifs durs). « bulk » : label propagé sans écoute à tout un groupe homogène (étiquetage en
# bloc, `selection.label_cluster`) ; les fenêtres écoutées de ce groupe restent « cluster ».
# « gap » : faux négatif suspect, fenêtre négative encadrée de positives (n° 102).
# « flag » : enregistrement écarté par un drapeau (horloge douteuse…), écouté pour juger
# ce qu'il vaut (n° 154) ; jamais mêlé à l'audit aléatoire, qui mesure le rappel.
# « external » : réponse d'un outil externe (Raven, Audacity, YAPAT…) sur des extraits exportés
# (import retiré, encore lu dans la base).
# « plan » : lot 1 et jeu de test tirés par plan, sans détecteur (`annotation.plan`, n° 196).
SOURCES = (
    "similarity",
    "active",
    "random",
    "audit",
    "mining",
    "phenology",
    "suspect",
    "coverage",
    "cluster",
    "bulk",
    "gap",
    "external",
    "flag",
    "plan",
)


def normalize(text: str) -> str:
    """Minuscules, sans accents ni espaces multiples."""
    text = unicodedata.normalize("NFKD", str(text))
    text = "".join(c for c in text if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", text.lower()).strip()


@dataclass(frozen=True)
class SpeciesRule:
    pattern: str  # sur texte normalisé
    family: str  # label
    name: str
    genus: str | None = None
    generic: bool = False  # « Genre sp. », écarté si une espèce du même genre est citée


# Faux amis relevés lors de l'annotation (H14). Noms d'oiseaux vernaculaires [À VÉRIFIER].
SPECIES_RULES = (
    SpeciesRule(r"fourmilier tachete", "bird", "Fourmilier tacheté"),
    SpeciesRule(r"moucherolle manakin", "bird", "Moucherolle manakin"),
    SpeciesRule(r"tangara mordore", "bird", "Tangara mordoré"),
    SpeciesRule(r"pigeon plombe", "bird", "Pigeon plombé"),
    SpeciesRule(r"eveque de rothschild", "bird", "Évêque de Rothschild"),
    SpeciesRule(r"scleru?r?e a bec court", "bird", "Sclérure à bec court"),
    SpeciesRule(r"scleru?r?e obscure", "bird", "Sclérure obscure"),
    SpeciesRule(r"myrmidon", "bird", "Myrmidon"),
    SpeciesRule(r"psittacide", "bird", "Psittacidae"),
    SpeciesRule(r"pic a cou rouge", "bird", "Pic à cou rouge"),
    SpeciesRule(r"\bmartinet\b", "bird", "Martinet"),
    SpeciesRule(
        r"\bpiau\b", "bird", "Piauhau hurleur"
    ),  # « piau » : Lipaugus vociferans ? [À VÉRIFIER]
    SpeciesRule(r"(?:adenomera |a\. ?)?andreae", "amphibian", "Adenomera andreae"),
    SpeciesRule(
        r"(?:hyalinobatrachium |h\. ?)?cappellei",
        "amphibian",
        "Hyalinobatrachium cappellei",
        "Hyalinobatrachium",
    ),
    SpeciesRule(
        r"(?:hyalinobatrachium |h\. ?)?mondolfii",
        "amphibian",
        "Hyalinobatrachium mondolfii",
        "Hyalinobatrachium",
    ),
    SpeciesRule(
        r"(?:hyalinobatrachium |h\. ?)?iaspidiense",
        "amphibian",
        "Hyalinobatrachium iaspidiense",
        "Hyalinobatrachium",
    ),
    SpeciesRule(
        r"hyalinobatrachium", "amphibian", "Hyalinobatrachium sp.", "Hyalinobatrachium", True
    ),
    # « A. hahneli » : Ameerega hahneli (Dendrobatidae) ; la feuille de route
    # écrit Allobates. [À VÉRIFIER]
    SpeciesRule(r"(?:ameerega |a\. ?)?hahneli", "amphibian", "Ameerega hahneli"),
    SpeciesRule(r"(?:allobates |a\.? ?)?femoralis", "amphibian", "Allobates femoralis"),
    SpeciesRule(r"(?:amazophrynella )?\bteko\b", "amphibian", "Amazophrynella teko"),
    SpeciesRule(r"otophryne", "amphibian", "Otophryne sp."),
)

CONDITION_TAGS = {
    "second_plan": re.compile(r"second plan|arriere[- ]plan"),
    "distant": re.compile(r"lointaine?s?\b"),
    "rain": re.compile(r"\bpluie\b"),
    "noise": re.compile(r"bruits? parasites?|bruite"),
    "uncertain_mention": re.compile(r"\?"),
    # Enregistrement inutilisable dit à l'écoute (« poubelle », « micro dans sac », « muffled
    # sur les deux pistes », « en train d'être posé par l'équipe »…) : écarté du corpus
    # (`qc.CONDITION_FLAGS`), relu à chaque fois dans le commentaire.
    "discard": re.compile(
        r"poubelle|\bdans (?:le |un |la |une )?(?:sac|voiture)\b|"
        r"(?:muffled|etouffee?s?|cassee?s?) (?:sur )?(?:les )?(?:deux|2) (?:pistes|micros)|"
        r"(?:deux|2) (?:pistes|micros) (?:muffled|etouffee?s?|cassee?s?)|"
        r"\ba (?:supprimer|ecarter|degager)\b|en train d.etre pose|en cours de manipulation"
    ),
}


def find_species(norm: str) -> list[SpeciesRule]:
    """Espèces citées, dans l'ordre d'apparition dans le texte."""
    found: list[tuple[int, SpeciesRule]] = []
    taken: list[tuple[int, int]] = []
    for rule in SPECIES_RULES:
        for m in re.finditer(rule.pattern, norm):
            if any(m.start() < end and start < m.end() for start, end in taken):
                continue
            taken.append((m.start(), m.end()))
            found.append((m.start(), rule))
    found.sort(key=lambda item: item[0])
    rules = [rule for _, rule in found]
    specific_genera = {r.genus for r in rules if r.genus and not r.generic}
    rules = [r for r in rules if not (r.generic and r.genus in specific_genera)]
    return list(dict.fromkeys(rules))


def comment_fields(comment: str | None) -> dict[str, Any]:
    """Champs tirés d'un commentaire libre, sans rien décider du label : conditions (pluie,
    lointain, second plan, bruit…) et espèces citées. Sert au poste d'annotation, où le label
    est choisi par l'annotateur et le commentaire écrit à côté."""
    if not comment or not str(comment).strip():
        return {}
    norm = normalize(comment)
    fields: dict[str, Any] = {
        "tags": [tag for tag, pattern in CONDITION_TAGS.items() if pattern.search(norm)]
    }
    species = [rule.name for rule in find_species(norm)]
    if species:
        fields["co_occurring"] = species
    return fields
