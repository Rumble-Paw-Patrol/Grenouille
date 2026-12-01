"""Schéma de labels (§5) et analyse des commentaires libres.

L'espèce cible du détecteur vient de `config/cible.yaml` (espèce, code, nom court, zones
tampons de l'apprentissage) : les labels qui la disent (`POSITIVE_LABELS`, `CHORUS_LABEL`,
`UNCERTAIN_LABEL`) en dérivent. Pour une autre espèce, on change ce fichier et la base annotée,
pas le code.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import Any

TARGET_FILE = Path(__file__).resolve().parents[2] / "config" / "cible.yaml"
_TARGET_DEFAULT = {
    "espece": "Anomaloglossus blanci",
    "code": "blanci",
    "nom_court": "A. blanci",
    "tampons_s": {"debut": 0.07, "fin": 0.2},
}


def read_target(path: Path | None = None) -> dict:
    """L'espèce cible (`config/cible.yaml`), complétée par les valeurs d'A. blanci pour une
    clé absente (fichier manquant : tout A. blanci)."""
    import yaml

    try:
        data = yaml.safe_load((path or TARGET_FILE).read_text(encoding="utf-8")) or {}
    except OSError:
        data = {}
    out = {**_TARGET_DEFAULT, **{k: v for k, v in data.items() if v is not None}}
    out["tampons_s"] = {**_TARGET_DEFAULT["tampons_s"], **(data.get("tampons_s") or {})}
    out["code"] = str(out["code"]).strip()
    return out


TARGET = read_target()
TARGET_CODE = TARGET["code"]  # « blanci » : le chant de l'espèce cible
TARGET_SPECIES = str(TARGET["espece"])
TARGET_SHORT = str(TARGET["nom_court"])
CHORUS_LABEL = f"{TARGET_CODE}_chorus"  # plusieurs individus
UNCERTAIN_LABEL = f"{TARGET_CODE}_uncertain"  # douteux : écarté de l'apprentissage
POSITIVE_LABELS = (TARGET_CODE, f"{TARGET_CODE}_solo", CHORUS_LABEL)
# Intervalles qui disent où l'espèce cible a été entendue (les faux amis non).
TARGET_INTERVAL_LABELS = (TARGET_CODE, CHORUS_LABEL, UNCERTAIN_LABEL)
LABELS = POSITIVE_LABELS + (
    UNCERTAIN_LABEL,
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
