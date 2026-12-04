"""Registre des têtes (gabarit de détecteurs, lot 2-D) : un nom → une spécification.

Toutes les listes de têtes en dérivent : `head.METHODS` (liste historique du benchmark,
inchangée), `head.FITTERS` (têtes à C), `head.TRAINED_METHODS` (recalibrées par fold),
`head_benchmark.TOKEN_METHODS`, le filtre torch de `head_benchmark.head_methods`, les groupes
`classiques` et `toutes` de `head_benchmark.expand_methods`, et les têtes que `blanci train`
sait entraîner et servir (`deployable_methods`).

Une spécification dit :
- `family` : famille (similarité, linéaire, discriminante, bayésienne, arbres, noyau, réseau,
  torch, jetons) ;
- `score` : ajustement sur l'entraînement d'un fold + score des fenêtres testées (benchmark,
  `head.fit_and_score`), « module:fonction » résolu à l'appel (pas d'import circulaire) ;
- `fitter` : pour une tête à C, l'ajustement (X, y, C, seed, sample_weight) → tête ; son C est
  choisi par validation groupée (`head.select_C`, règle `head.selection_rule`) ;
- `deploy` : fabrique d'une tête déployable (X, y, groups, C_grid, n_splits, seed) → objet à
  `decision`, `save`, `load`, ou None (alors `refusal` dit pourquoi) ;
- `tokens`, `torch` : besoins (jetons de l'encodeur, torch installé) ;
- `refit` : réglage choisi dans chaque fold (époques, weight decay, alpha, profondeur, C d'un
  SVM à noyau) : l'échelle des scores dépend de l'entraînement du fold, ils sont recalibrés par
  fold quand `benchmark.fold_calibration` le demande (`head.calibrated_fold_scores`) ; les
  têtes à C le sont toutes ; les têtes qui ne choisissent rien (prototypes, kNN, LDA, QDA à
  rétrécissement fermé, Bayes naïf, forêts et boosting à réglages fixes) ne le sont pas, comme
  avant (n° 135 : la recalibration n'y ajouterait que le bruit de son estimation) ;
- `default` : dans la liste par défaut de `blanci heads` (les 14 têtes d'avant le gabarit ;
  la liste ne change pas : reproductibilité des benchmarks passés, et Holm sur M comparaisons
  demande n_boot ≥ 2M/α au strict minimum, ≈ 10 × 2M/α conseillé, voir `benchmark.n_boot`) ;
- `classic` : dans le groupe « classiques » (têtes scikit-learn ajoutées par le gabarit) ;
- `same_as` : nom d'une tête ou variante existante qui calcule la même chose (gardée aussi).
"""

from __future__ import annotations

import importlib
import importlib.util
from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from functools import cache
from pathlib import Path
from typing import Any

import numpy as np


@dataclass(frozen=True)
class HeadSpec:
    family: str
    summary: str
    score: str
    fitter: str | None = None
    deploy: str | None = None
    tokens: bool = False
    torch: bool = False
    refit: bool = False
    default: bool = False
    classic: bool = False
    same_as: str | None = None
    refusal: str | None = None


_H = "blanci.heads.head"
_K = "blanci.heads.classiques"
_TOKENS = "les jetons de l'encodeur ne sont pas stockés pour tout le corpus (score lit le stock)"

REGISTRY: dict[str, HeadSpec] = {
    # --- Les 14 têtes d'avant le gabarit, dans l'ordre de l'ancien `METHODS` -----------------
    "exemplar_medoid": HeadSpec(
        "similarité",
        "cosinus à un seul positif de référence, le médoïde",
        f"{_H}:score_medoid",
        deploy=f"{_K}:deploy_medoid",
        default=True,
    ),
    "exemplar": HeadSpec(
        "similarité",
        "cosinus au positif d'entraînement le plus proche",
        f"{_H}:score_exemplar",
        deploy=f"{_K}:deploy_exemplar",
        default=True,
    ),
    "knn": HeadSpec(
        "similarité",
        "plus proche positif − plus proche négatif (cosinus)",
        f"{_H}:score_knn",
        deploy=f"{_K}:deploy_knn",
        default=True,
    ),
    "simple_prototype": HeadSpec(
        "similarité",
        "cosinus au centroïde des positifs",
        f"{_H}:score_simple_prototype",
        deploy=f"{_K}:deploy_simple_prototype",
        default=True,
    ),
    "prototype": HeadSpec(
        "similarité",
        "prototype différentiel μ₊ − μ₋",
        f"{_H}:score_prototype",
        deploy=f"{_K}:deploy_prototype",
        default=True,
    ),
    "logistic": HeadSpec(
        "linéaire",
        "régression logistique L2, C par validation groupée",
        f"{_H}:score_linear",
        fitter=f"{_H}:fit_logistic",
        deploy=f"{_K}:deploy_logistic",
        default=True,
    ),
    "logistic_to_prototype": HeadSpec(
        "linéaire",
        "R30 : logistique tirée vers le prototype différentiel",
        f"{_H}:score_linear",
        fitter=f"{_H}:fit_logistic_to_prototype",
        deploy=f"{_K}:deploy_logistic_to_prototype",
        default=True,
    ),
    "lda_shrunk": HeadSpec(
        "discriminante",
        "R31 : LDA à covariance rétrécie (Ledoit-Wolf)",
        f"{_H}:score_lda_shrunk",
        deploy=f"{_K}:deploy_lda_shrunk",
        default=True,
    ),
    "gated": HeadSpec(
        "torch",
        "R85 : sonde à portes par dimension",
        f"{_H}:score_gated",
        deploy=f"{_K}:deploy_gated",
        torch=True,
        refit=True,
        default=True,
    ),
    "dann": HeadSpec(
        "torch",
        "R66 : représentation adverse contre le micro",
        f"{_H}:score_dann",
        torch=True,
        refit=True,
        default=True,
        refusal="tête de recherche (micros du contexte, réglages R66), sans format de sauvegarde",
    ),
    "multiclass": HeadSpec(
        "linéaire",
        "R67 : logistique multinomiale sur les classes de sons",
        f"{_H}:score_multiclass",
        refit=True,
        default=True,
        refusal="demande les classes de sons de chaque fenêtre et somme toutes les cibles",
    ),
    "attentive": HeadSpec(
        "jetons",
        "sonde attentive sur les jetons",
        f"{_H}:score_attentive",
        tokens=True,
        torch=True,
        refit=True,
        default=True,
        refusal=_TOKENS,
    ),
    "proto_probe": HeadSpec(
        "jetons",
        "n° 151 : prototypes sur les jetons",
        f"{_H}:score_proto_probe",
        tokens=True,
        torch=True,
        refit=True,  # corrigé (lot 2-D) : absente de TRAINED_METHODS, jamais recalibrée
        default=True,
        refusal=_TOKENS,
    ),
    "cascade": HeadSpec(
        "jetons",
        "logistique, puis attentive sur les meilleurs candidats",
        f"{_H}:score_cascade",
        fitter=f"{_H}:fit_logistic",
        tokens=True,
        torch=True,
        default=True,
        refusal=_TOKENS,
    ),
    # --- Têtes classiques (scikit-learn), lot 2-D ----------------------------------------------
    "logistic_l1": HeadSpec(
        "linéaire",
        "logistique L1 (lasso), C par validation groupée",
        f"{_H}:score_linear",
        fitter=f"{_K}:fit_logistic_l1",
        deploy=f"{_K}:deploy_logistic_l1",
        classic=True,
        same_as="logistic+R27",
    ),
    "logistic_elasticnet": HeadSpec(
        "linéaire",
        "logistique Elastic Net (l1_ratio 0,5), C par validation groupée",
        f"{_H}:score_linear",
        fitter=f"{_K}:fit_logistic_elasticnet",
        deploy=f"{_K}:deploy_logistic_elasticnet",
        classic=True,
        same_as="logistic+R28",
    ),
    "svm_linear": HeadSpec(
        "linéaire",
        "SVM linéaire (perte charnière), C par validation groupée",
        f"{_H}:score_linear",
        fitter=f"{_K}:fit_svm_linear",
        deploy=f"{_K}:deploy_svm_linear",
        classic=True,
        same_as="loss:hinge",
    ),
    "ridge": HeadSpec(
        "linéaire",
        "classifieur ridge (moindres carrés sur ±1), α = 1/2C par validation groupée",
        f"{_H}:score_linear",
        fitter=f"{_K}:fit_ridge",
        deploy=f"{_K}:deploy_ridge",
        classic=True,
        same_as="loss:least_squares",
    ),
    "lda": HeadSpec(
        "discriminante",
        "LDA sans rétrécissement (moindres carrés, pseudo-inverse si n < d)",
        f"{_K}:score_classic",
        deploy=f"{_K}:deploy_classic",
        classic=True,
    ),
    "qda": HeadSpec(
        "discriminante",
        "QDA, covariance de chaque classe rétrécie (Ledoit-Wolf)",
        f"{_K}:score_classic",
        deploy=f"{_K}:deploy_classic",
        classic=True,
    ),
    "gaussian_nb": HeadSpec(
        "bayésienne",
        "Bayes naïf gaussien (dimensions indépendantes)",
        f"{_K}:score_classic",
        deploy=f"{_K}:deploy_classic",
        classic=True,
    ),
    "nearest_centroid": HeadSpec(
        "similarité",
        "centroïde le plus proche (euclidien, embedding standardisé)",
        f"{_K}:score_classic",
        deploy=f"{_K}:deploy_classic",
        classic=True,
    ),
    "mlp": HeadSpec(
        "réseau",
        "perceptron à une couche cachée de 256, L2 (alpha) par validation groupée",
        f"{_K}:score_classic",
        deploy=f"{_K}:deploy_classic",
        refit=True,
        classic=True,
    ),
    "svm_rbf": HeadSpec(
        "noyau",
        "SVM à noyau gaussien, C par validation groupée, négatifs sous-échantillonnés",
        f"{_K}:score_classic",
        deploy=f"{_K}:deploy_classic",
        refit=True,
        classic=True,
    ),
    "decision_tree": HeadSpec(
        "arbres",
        "arbre de décision, profondeur par validation groupée",
        f"{_K}:score_classic",
        deploy=f"{_K}:deploy_classic",
        refit=True,
        classic=True,
    ),
    "random_forest": HeadSpec(
        "arbres",
        "forêt aléatoire (200 arbres)",
        f"{_K}:score_classic",
        deploy=f"{_K}:deploy_classic",
        classic=True,
    ),
    "extra_trees": HeadSpec(
        "arbres",
        "arbres extrêmement aléatoires (200 arbres)",
        f"{_K}:score_classic",
        deploy=f"{_K}:deploy_classic",
        classic=True,
    ),
    "gradient_boosting": HeadSpec(
        "arbres",
        "gradient boosting par histogrammes (HistGradientBoosting)",
        f"{_K}:score_classic",
        deploy=f"{_K}:deploy_classic",
        classic=True,
    ),
    "adaboost": HeadSpec(
        "arbres",
        "AdaBoost sur souches (100 souches, √d dimensions par souche)",
        f"{_K}:score_classic",
        deploy=f"{_K}:deploy_classic",
        classic=True,
    ),
}


@cache
def resolve(ref: str):
    """« module:fonction » → la fonction (import à la demande)."""
    module, name = ref.split(":")
    return getattr(importlib.import_module(module), name)


class _Fitters(Mapping):
    """{tête à C: ajustement}, résolu à la lecture (`head.FITTERS`)."""

    def __getitem__(self, name: str):
        spec = REGISTRY[name]
        if spec.fitter is None:
            raise KeyError(name)
        return resolve(spec.fitter)

    def __iter__(self) -> Iterator[str]:
        return (name for name, spec in REGISTRY.items() if spec.fitter)

    def __len__(self) -> int:
        return sum(1 for _ in self)


FITTERS = _Fitters()
METHODS = tuple(name for name, spec in REGISTRY.items() if spec.default)
CLASSIC_METHODS = tuple(name for name, spec in REGISTRY.items() if spec.classic)
TOKEN_METHODS = tuple(name for name, spec in REGISTRY.items() if spec.tokens)
TORCH_METHODS = tuple(name for name, spec in REGISTRY.items() if spec.torch)
# Recalibrées par fold sans être des têtes à C (les têtes à C le sont toutes).
TRAINED_METHODS = tuple(
    name for name, spec in REGISTRY.items() if spec.refit and spec.fitter is None
)


def torch_available() -> bool:
    return importlib.util.find_spec("torch") is not None


def available(methods, torch: bool | None = None) -> list[str]:
    """`methods` sans les têtes qui demandent torch quand torch n'est pas installé."""
    torch = torch_available() if torch is None else torch
    return [m for m in methods if torch or m not in TORCH_METHODS]


def all_methods(tokens: bool = True) -> list[str]:
    """Toutes les têtes du registre (sans celles des jetons si `tokens` est faux)."""
    return [name for name, spec in REGISTRY.items() if tokens or not spec.tokens]


def deployable_methods() -> list[str]:
    """Têtes que `blanci train` sait entraîner, sauvegarder et servir à `blanci score`, triées."""
    return sorted(name for name, spec in REGISTRY.items() if spec.deploy)


def describe_methods(n_splits: int | str = 5) -> list[dict[str, Any]]:
    """Une ligne par tête du registre : nom, famille, résumé, déployable, besoins (jetons,
    torch, contexte), équivalent, raison du refus, coût mesuré (têtes classiques,
    `classiques.COST_NOTES`, suivi du nombre d'apprentissages de `train` avec `n_splits` folds
    hors-fold, `classiques.train_fits` ; `lomo`, R77 : par micro à positifs, nombre connu des
    seules données). Aide de la CLI et documentation."""
    from blanci.heads.classiques import COST_NOTES, train_fits

    def cost(name: str) -> str | None:
        if name not in COST_NOTES:
            return None
        fits = train_fits(name, n_splits)
        if fits is None:  # `lomo` : un fold par micro à positifs
            return (
                f"{COST_NOTES[name]} ; train ({n_splits} : un fold par micro positif, plus la "
                f"tête finale) : ≈ (micros positifs + 1) × {train_fits(name, 0)} apprentissages"
            )
        return f"{COST_NOTES[name]} ; train ({n_splits} folds) : ≈ {fits} apprentissages"

    rows = []
    for name, spec in REGISTRY.items():
        needs = [n for n, on in (("jetons", spec.tokens), ("torch", spec.torch)) if on]
        if name in ("dann", "multiclass"):
            needs.append("contexte")
        rows.append(
            {
                "name": name,
                "family": spec.family,
                "summary": spec.summary,
                "deployable": spec.deploy is not None,
                "needs": needs,
                "hyperparameter": "C" if spec.fitter else _hyperparameter(name),
                "default": spec.default,
                "classic": spec.classic,
                "same_as": spec.same_as,
                "refusal": spec.refusal,
                "cost": cost(name),
            }
        )
    return rows


def _hyperparameter(name: str) -> str | None:
    from blanci.heads.classiques import CLASSIC

    entry = CLASSIC.get(name)
    return entry.param if entry is not None and len(entry.grid) > 1 else None


def check_deployable(method: str) -> HeadSpec:
    """La spécification d'une tête que `train` peut entraîner, ou une erreur qui dit pourquoi
    et liste les têtes possibles."""
    possible = ", ".join(deployable_methods())
    spec = REGISTRY.get(method)
    if spec is None:
        raise ValueError(
            f"tête inconnue ou non entraînable par train : {method!r} (variantes et "
            f"régularisations : benchmark seulement ; têtes déployables : {possible})"
        )
    if spec.deploy is None:
        raise ValueError(
            f"tête non déployable : {method} ({spec.refusal}) ; têtes déployables : {possible}"
        )
    if spec.torch and not torch_available():
        raise ValueError(f"{method} s'entraîne avec torch, absent (groupe research)")
    return spec


def fit_deployable(
    method: str,
    X: np.ndarray,
    y: np.ndarray,
    groups: np.ndarray,
    C_grid: list[float] | None = None,
    n_splits: int | str = 5,
    seed: int = 0,
):
    """Tête `method` entraînée sur toutes les fenêtres données, prête à être sauvegardée
    (`save`) et servie (`decision`). Réglage (C, profondeur, alpha…) choisi par validation
    groupée sur `groups` (`n_splits` folds internes), puis réentraînement sur tout ; la
    logistique de `blanci train` passe par `head.train_head`, inchangée."""
    spec = check_deployable(method)
    X = np.asarray(X, dtype=np.float32)
    y = np.asarray(y).astype(int)
    head = resolve(spec.deploy)(
        X, y, np.asarray(groups), C_grid=C_grid, n_splits=n_splits, seed=seed, method=method
    )
    head.meta |= {"method": method, "n_pos": int(y.sum()), "n_neg": int(len(y) - y.sum())}
    head.meta.setdefault("seed", seed)
    return head


FORMATS = ("array", "joblib", "gated")  # « format » de manifest.json ; absent : `head.Head`


def load_saved_head(directory: Path):
    """Tête sauvegardée dans `directory`, d'après le `format` de son manifest.json : absent
    (têtes linéaires, `head.Head`, format d'avant le gabarit), `array` (npz, `ArrayHead`),
    `joblib` (arbres, forêts, boosting : somme sha256 et version de scikit-learn vérifiées,
    `JoblibHead`), `gated` (`gated.GatedHead`)."""
    import json

    directory = Path(directory)
    manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
    kind = manifest.get("format")
    if kind is None:
        from blanci.heads.head import Head

        return Head.load(directory)
    if kind == "array":
        from blanci.heads.classiques import ArrayHead

        return ArrayHead.load(directory)
    if kind == "joblib":
        from blanci.heads.classiques import JoblibHead

        return JoblibHead.load(directory)
    if kind == "gated":
        from blanci.heads.gated import GatedHead

        return GatedHead.load(directory)
    raise ValueError(f"{directory} : format de tête inconnu {kind!r} (connus : {FORMATS})")
