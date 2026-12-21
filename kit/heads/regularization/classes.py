"""R67 : classes des sons de chaque fenêtre, pour la tête multiclasse."""

from __future__ import annotations

import numpy as np

from kit.inputs.labels import TARGET_CODES, target_of

# --- R67 : classes des sons ----------------------------------------------------------------------

# Labels d'annotation → classe de la tête multi-classes. Une fenêtre négative sans label (extrait
# écouté où rien n'a été noté) rejoint le fond (n° 124).
CLASS_OF_LABEL = {
    "bird": "oiseau",
    "amphibian": "amphibien",
    "amphibian_contact_call": "amphibien",
    "false_friend": "faux ami",
    "orthoptera": "orthoptère",
    "rain": "pluie",
    "background": "fond",
    "artefact_muffled": "artefact",
    "artefact_in_bag": "artefact",  # ancien nom (avant le n° 203)
    "other": "autre",
}
# Classes positives : une par cible du détecteur (`cibles.yaml` du détecteur), et « cible » pour un
# positif dont l'étiquette ne dit pas laquelle (benchmark AnuraSet, ancien label de fenêtre).
ANY_TARGET = "cible"
POSITIVE_CLASSES = (*TARGET_CODES, ANY_TARGET)


# Étiquettes ajoutées (poste, import : `custom_<nom>`) : chacune sa classe, « <nom> » ;
# `custom_fond` (fond noté par un partenaire, jeux publics) est le fond (S97 de l'audit de
# portabilité : toutes rangées en « autre », la tête multiclasse de Gunshot, Rain et Kwata,
# dont tous les négatifs sont des `custom_`, n'avait que deux classes).
CUSTOM_PREFIX = "custom_"
CUSTOM_BACKGROUND = "custom_fond"
# Classe hors cibles qui porte le nom d'une classe positive (cible `pluie` de Rain et étiquette
# « rain », `custom_pluie`…) : suffixée, sinon `MulticlassHead.decision` la comptait positive
# (S100 de l'audit de portabilité).
OUTSIDE_SUFFIX = " (hors cible)"


def _positive_classes() -> tuple[str, ...]:
    """Classes positives, lues à l'appel (cibles du détecteur, puis `cible`)."""
    return (*TARGET_CODES, ANY_TARGET)


def outside_class(name: str) -> str:
    """Nom d'une classe hors cibles : `name`, suffixé s'il est celui d'une classe positive."""
    return f"{name}{OUTSIDE_SUFFIX}" if name in _positive_classes() else name


def negative_class(label) -> str:
    """Classe d'une fenêtre négative d'après son label : `CLASS_OF_LABEL`, `<nom>` pour
    `custom_<nom>` (`custom_fond` : le fond), le fond sans label, `autre` pour un label
    inconnu ; jamais une classe positive (`outside_class`)."""
    if label is None or label != label:
        name = "fond"
    elif str(label) in CLASS_OF_LABEL:
        name = CLASS_OF_LABEL[str(label)]
    elif str(label) == CUSTOM_BACKGROUND:
        name = "fond"
    elif str(label).startswith(CUSTOM_PREFIX):
        name = str(label)[len(CUSTOM_PREFIX) :].replace("_", " ").strip() or "autre"
    else:
        name = "autre"
    return outside_class(name)


def window_classes(labels: np.ndarray, y: np.ndarray) -> np.ndarray:
    """R67 : classe de chaque fenêtre — sa cible pour les positifs (`blanci`…, `cible` si son
    label n'en dit pas), sinon celle de son label (`negative_class` : `CLASS_OF_LABEL`,
    `<nom>` pour une étiquette ajoutée `custom_<nom>`, `fond` pour `custom_fond` et les
    labels absents, `autre` pour un label inconnu)."""
    y = np.asarray(y).astype(int)
    out = []
    for i, label in enumerate(np.asarray(labels, dtype=object)):
        if y[i] == 1:
            out.append(target_of(label) or ANY_TARGET)
        else:
            out.append(negative_class(label))
    return np.array(out, dtype=object)


def merge_rare_classes(classes: np.ndarray, min_count: int = 10) -> np.ndarray:
    """R67 : une classe de moins de `min_count` fenêtres (hors cibles) rejoint `autre` ;
    si `autre` reste sous le seuil, elle rejoint `fond`. Une classe de 3 exemples ne s'apprend
    pas, elle ajoute du bruit."""
    background, other = outside_class("fond"), outside_class("autre")
    classes = np.asarray(classes, dtype=object).copy()
    names, counts = np.unique(classes, return_counts=True)
    for name, count in zip(names, counts, strict=True):
        if name not in (*_positive_classes(), background, other) and count < min_count:
            classes[classes == name] = other
    if 0 < (classes == other).sum() < min_count:
        classes[classes == other] = background
    return classes
