"""Têtes classiques (scikit-learn) et têtes déployables (gabarit de détecteurs, lot 2-D).

Deux rôles :

1. **Adaptateur scikit-learn** (`CLASSIC`, `fit_classic`, `score_classic`) : une tête binaire
   (cible contre le reste) par estimateur. Standardisation quand l'estimateur y est sensible
   (QDA, MLP, SVM à noyau, centroïdes) ; classes équilibrées par `class_weight="balanced"` quand
   l'estimateur le prend, sinon par `sample_weight` (MLP, AdaBoost), comme la logistique de
   référence ; LDA, QDA et Bayes naïf gardent leurs a priori (ils ne déplacent le score que
   d'une constante : le classement et le seuil choisi hors-fold n'en dépendent pas). Score =
   `decision_function` (log-rapport de vraisemblance ou marge) quand elle existe, sinon le
   log-odds de `predict_proba` borné à [ε, 1 − ε] (`EPS`). Réglage principal choisi par la
   validation groupée existante (`regularization.grouped_search`, règle `head.selection_rule`,
   one_se par défaut : la valeur la plus régularisante à moins d'une erreur type de la
   meilleure) sur une petite grille ; les grilles et réglages fixes sont justifiés dans
   `CLASSIC`.
2. **Têtes déployables** (`deploy_*`, appelées par `registre.fit_deployable`) et leurs formats :
   `head.Head` (npz + manifest.json, têtes linéaires : logistique, SVM linéaire, ridge, LDA,
   centroïde le plus proche), `ArrayHead` (npz + manifest.json : prototypes, exemplaires et kNN
   = embeddings d'entraînement, QDA, Bayes naïf, MLP, SVM à noyau = vecteurs de support),
   `JoblibHead` (arbres, forêts, boosting : joblib, c'est-à-dire pickle, avec somme sha256 et
   version de scikit-learn dans manifest.json, vérifiées au chargement : refus clair si elles
   diffèrent). joblib exécute du code au chargement : **ne charger que ses propres têtes** (la
   somme protège d'un fichier abîmé ou remplacé par erreur, pas d'un fichier piégé avec son
   manifest).

Coût mesuré : `COST_NOTES`. Aucune tête n'est bridée (Léonard, 03/12/2026 : le bridage se
décidera à la phase d'essai des têtes) : chacune apprend sur toutes les fenêtres d'entraînement.
Le SVM à noyau a donc un coût d'apprentissage en ~n² ; son score coûte (vecteurs de support ×
dimensions) par fenêtre, et un kNN déployé garde tous les embeddings d'entraînement : scorer
tout un corpus (≈ 10⁷ fenêtres) avec eux est long.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, ClassVar

import numpy as np

from blanci.embedding.index import l2_normalize

# Bornes du log-odds tiré de predict_proba : les probabilités d'une forêt de 200 arbres sont des
# multiples de 1/200 et valent souvent 0 ou 1 ; ε = 1e-6, bien en dessous de cette résolution,
# rend des scores finis (|score| ≤ 13,8) pour l'AP, Platt et le seuil, sans changer l'ordre des
# fenêtres non saturées. Limite : les fenêtres à 0 ou 1 restent ex aequo entre elles.
EPS = 1e-6
# Lignes scorées à la fois : un kNN déployé compare chaque fenêtre à tous les embeddings
# d'entraînement ; 4 096 × 20 000 similarités en float32 = 330 Mo au plus ; un SVM à noyau
# 4 096 × ~6 000 vecteurs de support en float64, distances puis noyau : ≈ 400 Mo.
CHUNK = 4096
# Pas de bridage (Léonard, 03/12/2026) : chaque tête apprend sur toutes les fenêtres
# d'entraînement, même le SVM à noyau, dont l'apprentissage est en ~n² (mémoire du noyau et
# temps de libsvm : des heures au-delà de 10⁴ fenêtres). `Classic.max_negatives` (tous les
# positifs et au plus ce nombre de négatifs tirés au hasard, graine `head.seed`) reste
# disponible pour la phase d'essai des têtes, où le bridage se décidera ; aucune tête ne s'en
# sert aujourd'hui.
# Forêts : n_jobs = -1 (tous les cœurs) à l'apprentissage et au score.
N_JOBS = -1
# Folds internes du choix d'un réglage (alpha du MLP, C du SVM à noyau, profondeur de l'arbre) :
# au plus 3, comme R40 et R42 pour les têtes torch (`regularization.R40.n_splits`) : chaque
# valeur de la grille coûte un apprentissage par fold interne, et un MLP ou un SVM à noyau prend
# des minutes sur 10⁴ fenêtres de 1 536 dimensions (`COST_NOTES`). Limite : choix plus bruité
# qu'avec 5 folds (moins de micros jugés par valeur).
INNER_SPLITS = 3

# Coût d'un apprentissage au réglage du milieu de la grille (forme déployée, `_fit_once`) et
# débit du score, mesurés le 02/12/2026 sur données synthétiques : 20 000 fenêtres de 1 536
# dimensions dont 952 positives (1/21, `benchmark.negatives_per_positive` = 20), 20 micros ;
# PC du stage, 8 cœurs, 16 Go, processeur occupé à 100 % par d'autres calculs pendant la mesure
# (les durées sont donc hautes ; script lot2d_cout.py du lot 2-D, hors dépôt). Une tête à
# grille coûte, dans `fit_classic`, ≈ (taille de la grille × INNER_SPLITS × 2/3 + 1) fois
# l'apprentissage ; le benchmark le refait dans chaque fold. Limite : une seule mesure, sur
# du bruit gaussien (les arbres et le boosting dépendent de la structure des données).
COST_NOTES: dict[str, str] = {
    "lda": "apprentissage 30 s, score 55 000 fenêtres/s",
    "qda": "apprentissage 18 s, score 2 900 fenêtres/s",
    "gaussian_nb": "apprentissage 1,4 s, score 6 500 fenêtres/s",
    "nearest_centroid": "apprentissage 4 s, score 74 000 fenêtres/s",
    "mlp": "apprentissage 790 s (alpha 1e-2, 200 époques) ; grille 3 × 3 folds : ≈ 1 h 30 ; "
    "score 18 000 fenêtres/s",
    "svm_rbf": "apprentissage 77 s sur 5 952 fenêtres (mesuré quand les négatifs étaient tirés "
    "à 5 000 ; sur toutes les fenêtres, coût en ~n², non mesuré) ; score 1 650 fenêtres/s en "
    "numpy, contre 40 par libsvm (plus lent avec plus de vecteurs de support)",
    "decision_tree": "apprentissage 108 s (profondeur 8) ; score 250 000 fenêtres/s",
    "random_forest": "apprentissage 68 s, score 7 500 fenêtres/s",
    "extra_trees": "apprentissage 41 s, score 5 000 fenêtres/s",
    "gradient_boosting": "apprentissage 1 270 s, score 3 000 fenêtres/s",
    "adaboost": "souches exactes sur les 1 536 dimensions : apprentissage 535 s sur 5 000 "
    "fenêtres, plus de 16 min sur 20 000 (mesure interrompue) ; score 2 100 fenêtres/s (mesuré "
    "avec des souches sur √d dimensions, 67 s d'apprentissage)",
}


@dataclass(frozen=True)
class Classic:
    """Une tête scikit-learn : fabrique (valeur du réglage, graine) → estimateur, réglage et
    grille (`more`: la valeur la plus régularisante est la plus petite « low » ou la plus
    grande « high »), standardisation, équilibrage des classes, format de sauvegarde."""

    make: Callable[[Any, int], Any]
    param: str | None = None
    grid: tuple = (None,)
    more: str = "low"
    scale: bool = False
    balance: str = "class_weight"  # class_weight (dans make) | sample_weight | none
    export: str = "joblib"  # linear | qda | gaussian_nb | mlp | svm_rbf | joblib
    max_negatives: int | None = None
    why: str = ""


def _lda(_value, _seed):
    from sklearn.discriminant_analysis import LinearDiscriminantAnalysis

    return LinearDiscriminantAnalysis(solver="lsqr")


def _qda(_value, _seed):
    from sklearn.discriminant_analysis import QuadraticDiscriminantAnalysis

    return QuadraticDiscriminantAnalysis(solver="eigen", shrinkage="auto")


def _gaussian_nb(_value, _seed):
    from sklearn.naive_bayes import GaussianNB

    return GaussianNB()


def _nearest_centroid(_value, _seed):
    from sklearn.neighbors import NearestCentroid

    return NearestCentroid()


def _mlp(alpha, seed):
    from sklearn.neural_network import MLPClassifier

    return MLPClassifier(
        hidden_layer_sizes=(256,), alpha=alpha, max_iter=200, early_stopping=False,
        random_state=seed,
    )  # fmt: skip


def _svm_rbf(C, seed):
    from sklearn.svm import SVC

    return SVC(C=C, kernel="rbf", gamma="scale", class_weight="balanced", random_state=seed)


def _decision_tree(depth, seed):
    from sklearn.tree import DecisionTreeClassifier

    return DecisionTreeClassifier(max_depth=depth, class_weight="balanced", random_state=seed)


def _random_forest(_value, seed):
    from sklearn.ensemble import RandomForestClassifier

    return RandomForestClassifier(
        n_estimators=200, class_weight="balanced_subsample", n_jobs=N_JOBS, random_state=seed
    )


def _extra_trees(_value, seed):
    from sklearn.ensemble import ExtraTreesClassifier

    return ExtraTreesClassifier(
        n_estimators=200, class_weight="balanced_subsample", n_jobs=N_JOBS, random_state=seed
    )


def _gradient_boosting(_value, seed):
    from sklearn.ensemble import HistGradientBoostingClassifier

    return HistGradientBoostingClassifier(
        class_weight="balanced", early_stopping=False, random_state=seed
    )


def _adaboost(_value, seed):
    from sklearn.ensemble import AdaBoostClassifier
    from sklearn.tree import DecisionTreeClassifier

    stump = DecisionTreeClassifier(max_depth=1, random_state=seed)
    return AdaBoostClassifier(stump, n_estimators=100, random_state=seed)


CLASSIC: dict[str, Classic] = {
    "lda": Classic(
        _lda, export="linear", balance="none",
        why="aucun réglage ; moindres carrés (pseudo-inverse) : la covariance est singulière dès "
        "que les fenêtres sont moins nombreuses que les dimensions (lda_shrunk la rétrécit)",
    ),
    "qda": Classic(
        _qda, scale=True, export="qda", balance="none",
        why="rétrécissement de Ledoit-Wolf de chaque covariance, forme fermée comme lda_shrunk "
        "(R31) : pas de grille ; sans lui la QDA refuse n < d (scikit-learn 1.9)",
    ),
    "gaussian_nb": Classic(
        _gaussian_nb, export="gaussian_nb", balance="none",
        why="aucun réglage (var_smoothing 1e-9 par défaut) ; suppose les dimensions "
        "indépendantes, ce que les embeddings ne sont pas : base de comparaison",
    ),
    "nearest_centroid": Classic(
        _nearest_centroid, scale=True, export="linear", balance="none",
        why="aucun réglage ; euclidien sur l'embedding standardisé (prototype : cosinus brut)",
    ),
    "mlp": Classic(
        _mlp, "alpha", (1e-4, 1e-2, 1.0), "high", scale=True, balance="sample_weight",
        export="mlp",
        why="une couche de 256 (même ordre que la sonde à portes, ≈ 4·10⁵ paramètres à 1 536 "
        "dimensions) ; alpha, la L2, sur trois décades autour du défaut 1e-4 ; 200 époques "
        "Adam ; pas d'arrêt précoce interne (sa validation tirée au hasard mêlerait les micros)",
    ),
    "svm_rbf": Classic(
        _svm_rbf, "C", (0.1, 1.0, 10.0), "low", scale=True, export="svm_rbf",
        why="gamma='scale' (1 / (d · variance), défaut de scikit-learn) ; C sur trois décades "
        "autour de 1 ; toutes les fenêtres (pas de bridage : coût en ~n²) ; score recalculé en "
        "numpy (vecteurs de support en npz) : libsvm score ~40 fenêtres/s (COST_NOTES)",
    ),
    "decision_tree": Classic(
        _decision_tree, "max_depth", (4, 8, 16), "low",
        why="profondeur 4 à 16 : un arbre plus profond isole des fenêtres une à une",
    ),
    "random_forest": Classic(
        _random_forest,
        why="200 arbres, max_features √d, feuilles de 1 : réglages par défaut, peu sensibles "
        "(Probst et al. 2019, « Tunability », JMLR 20:53) ; pas de grille, le coût serait ×3 à ×5",
    ),
    "extra_trees": Classic(_extra_trees, why="comme random_forest, seuils de coupe au hasard"),
    "gradient_boosting": Classic(
        _gradient_boosting,
        why="défauts de HistGradientBoosting (100 itérations, pas 0,1, 31 feuilles) ; arrêt "
        "précoce coupé : sa validation interne tirée au hasard mêlerait les micros",
    ),
    "adaboost": Classic(
        _adaboost, balance="sample_weight",
        why="100 souches (arbres de profondeur 1), pas 1 ; souches exactes sur toutes les "
        "dimensions (pas de bridage : 535 s pour 5 000 fenêtres de 1 536 dimensions, "
        "COST_NOTES) ; une coupe cherchée dans √d dimensions tirées au hasard (max_features "
        "« sqrt », comme une forêt) le rendrait ≈ 20 fois plus rapide : à décider à la phase "
        "d'essai des têtes",
    ),
}


# --- Adaptateur -----------------------------------------------------------------------------------


def balanced_weights(y: np.ndarray, sample_weight: np.ndarray | None = None) -> np.ndarray:
    """Poids de classes équilibrées (n / 2 n_c, class_weight="balanced"), × `sample_weight`."""
    y = np.asarray(y).astype(int)
    counts = np.bincount(y, minlength=2)
    w = (len(y) / (2.0 * np.maximum(counts, 1)))[y]
    return w if sample_weight is None else w * np.asarray(sample_weight, dtype=np.float64)


def _standardization(X: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    mean = X.mean(axis=0, dtype=np.float64)
    scale = X.std(axis=0, dtype=np.float64)
    return mean.astype(np.float32), np.where(scale > 0, scale, 1.0).astype(np.float32)


def _rows(entry: Classic, y: np.ndarray, seed: int) -> np.ndarray:
    """Fenêtres d'apprentissage : toutes, ou tous les positifs et au plus `max_negatives`
    négatifs tirés au hasard (aucune tête aujourd'hui : pas de bridage)."""
    rows = np.arange(len(y))
    negatives = np.flatnonzero(y == 0)
    if entry.max_negatives is None or len(negatives) <= entry.max_negatives:
        return rows
    kept = np.random.default_rng(seed).choice(negatives, entry.max_negatives, replace=False)
    return np.sort(np.concatenate([np.flatnonzero(y == 1), kept]))


def _fit_once(
    name: str,
    X: np.ndarray,
    y: np.ndarray,
    value: Any,
    seed: int,
    sample_weight: np.ndarray | None = None,
):
    """La tête `name` au réglage `value`, apprise sur (X, y), sous sa forme déployable."""
    from blanci.heads.head import Head

    entry = CLASSIC[name]
    if len(np.unique(y)) < 2:
        # Sans ce garde-fou : « 1 is not in list » (arbres), « shape mismatch » (adaboost),
        # IndexError (gaussian_nb), ou des scores sans avertissement (lda, mlp).
        raise ValueError(
            f"{name} : une seule classe dans l'entraînement (fold sans positif : positifs sur "
            "moins de micros que de folds ; baisser head.n_splits ou annoter d'autres micros)"
        )
    rows = _rows(entry, y, seed)
    Xf = np.asarray(X, dtype=np.float32)[rows]
    yf = np.asarray(y).astype(int)[rows]
    sw = None if sample_weight is None else np.asarray(sample_weight)[rows]
    if entry.balance == "sample_weight":
        sw = balanced_weights(yf, sw)
    estimator = entry.make(value, seed)
    meta: dict[str, Any] = {} if entry.param is None else {entry.param: value, "param": entry.param}
    if len(rows) < len(y):
        meta["n_negatives_kept"] = int((yf == 0).sum())

    if entry.export == "joblib":
        from sklearn.pipeline import Pipeline
        from sklearn.preprocessing import StandardScaler

        steps = [("scale", StandardScaler())] if entry.scale else []
        model = Pipeline([*steps, ("model", estimator)])
        model.fit(Xf, yf, **({} if sw is None else {"model__sample_weight": sw}))
        score = "decision_function" if hasattr(estimator, "decision_function") else "log_odds"
        return JoblibHead(model, score, meta)

    if entry.scale:
        mean, scale = _standardization(Xf)
        Z = (Xf - mean) / scale
    else:
        mean, scale = np.zeros(Xf.shape[1], np.float32), np.ones(Xf.shape[1], np.float32)
        Z = Xf
    if sw is not None:
        estimator.fit(Z, yf, sample_weight=sw)
    else:
        estimator.fit(Z, yf)
    if entry.export == "linear" and name == "nearest_centroid":
        # ‖z − μ₀‖² − ‖z − μ₁‖² = 2 z·(μ₁ − μ₀) + ‖μ₀‖² − ‖μ₁‖² : une tête linéaire.
        c0, c1 = (estimator.centroids_[i].astype(np.float64) for i in (0, 1))
        coef, intercept = 2.0 * (c1 - c0), float(c0 @ c0 - c1 @ c1)
        return Head(mean, scale, coef.astype(np.float32), intercept, meta)
    if entry.export == "linear":
        coef = np.ravel(estimator.coef_).astype(np.float32)
        return Head(mean, scale, coef, float(np.ravel(estimator.intercept_)[0]), meta)
    arrays: dict[str, np.ndarray] = {"mean": mean, "scale": scale}
    if entry.export == "qda":
        arrays |= {
            "means": estimator.means_.astype(np.float64),
            "log_prior": np.log(estimator.priors_).astype(np.float64),
        }
        for i in (0, 1):
            arrays[f"rotation{i}"] = np.asarray(estimator.rotations_[i], dtype=np.float64)
            arrays[f"scaling{i}"] = np.asarray(estimator.scalings_[i], dtype=np.float64)
    elif entry.export == "gaussian_nb":
        arrays |= {
            "theta": estimator.theta_.astype(np.float64),
            "var": estimator.var_.astype(np.float64),
            "log_prior": np.log(estimator.class_prior_).astype(np.float64),
        }
    elif entry.export == "svm_rbf":
        # decision_function de SVC (binaire) = Σ dual_coef · exp(−γ‖z − sv‖²) + intercept :
        # vecteurs de support en npz, calcul en numpy par blocs (BLAS) au lieu de libsvm.
        # γ appris (gamma="scale" : 1 / (d · variance de Z)) ; `_gamma` est l'attribut où
        # scikit-learn le range, recalculé ici s'il disparaissait d'une version future.
        gamma = float(getattr(estimator, "_gamma", 1.0 / (Z.shape[1] * float(Z.var()))))
        arrays |= {
            "support": estimator.support_vectors_.astype(np.float32),
            "dual_coef": np.ravel(estimator.dual_coef_).astype(np.float64),
            "intercept": np.ravel(estimator.intercept_).astype(np.float64),
        }
        meta["gamma"] = gamma
    elif entry.export == "mlp":
        if estimator.out_activation_ != "logistic" or estimator.activation != "relu":
            raise ValueError(f"mlp : sortie {estimator.out_activation_} non prévue")
        for i, (W, b) in enumerate(zip(estimator.coefs_, estimator.intercepts_, strict=True)):
            arrays[f"W{i}"], arrays[f"b{i}"] = W, b
        meta["layers"] = len(estimator.coefs_)
    return ArrayHead(entry.export, arrays, meta)


def choose_setting(
    name: str,
    X: np.ndarray,
    y: np.ndarray,
    groups: np.ndarray,
    n_splits: int | str = 5,
    seed: int = 0,
    sample_weight: np.ndarray | None = None,
) -> tuple[Any, dict, dict]:
    """(valeur retenue, {valeur: AP moyenne}, {valeur: erreur type}) du réglage de la tête
    `name`, par validation groupée interne (`grouped_search`, au plus `INNER_SPLITS` folds par
    `groups`) ; la première
    valeur de la grille, sans chemin, s'il n'y a rien à choisir ou pas deux groupes."""
    from blanci.evaluation.evaluate import average_precision
    from blanci.heads.regularization import grouped_search

    entry = CLASSIC[name]
    if len(entry.grid) < 2 or len(np.unique(groups)) < 2:
        return entry.grid[0], {}, {}

    def score(value, train, test):
        sw = None if sample_weight is None else sample_weight[train]
        head = _fit_once(name, X[train], y[train], value, seed, sw)
        return average_precision(y[test], head.decision(X[test]))

    inner = min(n_splits, INNER_SPLITS) if isinstance(n_splits, int) else INNER_SPLITS
    best, means, ses = grouped_search(
        score, list(entry.grid), y, groups, inner, seed, more_regularized=entry.more
    )
    return (entry.grid[0] if best is None else best), means, ses


def train_fits(name: str, n_splits: int | str = 5) -> int | None:
    """Apprentissages (`_fit_once`) que coûte la tête classique `name` dans `train` : un
    `fit_classic` par fold hors-fold (`head.n_splits`) plus la tête finale ; chacun = la grille
    × `INNER_SPLITS` folds internes (sur ≈ 2/3 des fenêtres) + l'apprentissage retenu, ou un
    seul sans grille. À multiplier par la durée d'un apprentissage (`COST_NOTES`) : ordre de
    grandeur seulement (les folds apprennent sur moins de fenêtres que la tête finale).
    `n_splits` non entier (`lomo`, R77 : un fold par micro à positifs, nombre que seules les
    données disent) : None ; `train_fits(name, 0)` donne alors le coût d'un fold."""
    entry = CLASSIC[name]
    per_fit = len(entry.grid) * INNER_SPLITS + 1 if len(entry.grid) > 1 else 1
    if isinstance(n_splits, bool):
        return None
    try:
        folds = int(n_splits)
    except (TypeError, ValueError):
        return None
    return (folds + 1) * per_fit


def fit_classic(
    name: str,
    X: np.ndarray,
    y: np.ndarray,
    groups: np.ndarray,
    n_splits: int | str = 5,
    seed: int = 0,
    sample_weight: np.ndarray | None = None,
):
    """Tête classique `name` : réglage choisi par validation groupée (`choose_setting`), puis
    apprise sur toutes les fenêtres données. `meta` : réglage, chemin (`cv_ap`, `cv_se`)."""
    X = np.asarray(X, dtype=np.float32)
    y = np.asarray(y).astype(int)
    groups = np.asarray(groups)
    value, means, ses = choose_setting(name, X, y, groups, n_splits, seed, sample_weight)
    head = _fit_once(name, X, y, value, seed, sample_weight)
    if means:
        head.meta |= {
            "cv_ap": {str(k): v for k, v in means.items()},
            "cv_se": {str(k): v for k, v in ses.items()},
        }
    return head


def score_classic(fold) -> np.ndarray:
    """Benchmark (`head.fit_and_score`) : la tête classique apprise sur l'entraînement du fold
    (réglage choisi sur lui seul), scores des fenêtres testées."""
    head = fit_classic(
        fold.method,
        fold.X[fold.train],
        fold.y[fold.train],
        fold.groups[fold.train],
        fold.n_splits,
        fold.seed,
        fold.sw,
    )
    return head.decision(fold.X[fold.test])


# --- Têtes linéaires à C (benchmark : `head.score_linear` ; C par `head.select_C`) ------------


def fit_logistic_l1(X, y, C, seed=0, sample_weight=None, **fit_kw):
    """Logistique L1 (lasso) = `logistic+R27` sous un nom de tête."""
    from blanci.heads.head import fit_logistic

    return fit_logistic(X, y, C, seed, sample_weight, **(fit_kw | {"l1_ratio": 1.0}))


# l1_ratio 0,5 : valeur de R28 dans config/default.yaml, mi-chemin entre L2 et L1.
ELASTICNET_L1_RATIO = 0.5


def fit_logistic_elasticnet(X, y, C, seed=0, sample_weight=None, **fit_kw):
    """Logistique Elastic Net = `logistic+R28` (l1_ratio 0,5) sous un nom de tête."""
    from blanci.heads.head import fit_logistic

    kw = fit_kw | {"l1_ratio": ELASTICNET_L1_RATIO}
    return fit_logistic(X, y, C, seed, sample_weight, **kw)


def fit_svm_linear(X, y, C, seed=0, sample_weight=None, **fit_kw):
    """SVM linéaire (LinearSVC, perte charnière) = `loss:hinge` sous un nom de tête."""
    from blanci.heads.losses import fit_loss

    return fit_loss(X, y, C, seed, sample_weight, loss="hinge", **fit_kw)


def fit_ridge(X, y, C, seed=0, sample_weight=None, **fit_kw):
    """Classifieur ridge (α = 1/2C) = `loss:least_squares` sous un nom de tête."""
    from blanci.heads.losses import fit_loss

    return fit_loss(X, y, C, seed, sample_weight, loss="least_squares", **fit_kw)


# --- Fabriques des têtes déployables (`registre.fit_deployable`) -------------------------------


def _c_head(fitter, X, y, groups, C_grid, n_splits, seed):
    from blanci.heads.head import select_C

    grid = list(C_grid or [1.0])
    C, cv_ap, cv_se = select_C(X, y, groups, grid, n_splits, seed, fitter, with_se=True)
    head = fitter(X, y, C, seed)
    head.meta |= {
        "C": C,
        "cv_ap": {str(k): v for k, v in cv_ap.items()},
        "cv_se": {str(k): v for k, v in cv_se.items()},
    }
    return head


def deploy_logistic(X, y, groups, *, C_grid=None, n_splits=5, seed=0, method="logistic"):
    """La logistique de `blanci train` (`head.train_head` : 5 folds internes, `n_splits`
    ignoré, comme avant le gabarit)."""
    from blanci.heads.head import train_head

    return train_head(X, y, groups, list(C_grid or [1.0]), seed=seed)


def deploy_logistic_to_prototype(X, y, groups, *, C_grid=None, n_splits=5, seed=0, method=""):
    from blanci.heads.head import fit_logistic_to_prototype

    return _c_head(fit_logistic_to_prototype, X, y, groups, C_grid, n_splits, seed)


def deploy_logistic_l1(X, y, groups, *, C_grid=None, n_splits=5, seed=0, method=""):
    return _c_head(fit_logistic_l1, X, y, groups, C_grid, n_splits, seed)


def deploy_logistic_elasticnet(X, y, groups, *, C_grid=None, n_splits=5, seed=0, method=""):
    return _c_head(fit_logistic_elasticnet, X, y, groups, C_grid, n_splits, seed)


def deploy_svm_linear(X, y, groups, *, C_grid=None, n_splits=5, seed=0, method=""):
    return _c_head(fit_svm_linear, X, y, groups, C_grid, n_splits, seed)


def deploy_ridge(X, y, groups, *, C_grid=None, n_splits=5, seed=0, method=""):
    return _c_head(fit_ridge, X, y, groups, C_grid, n_splits, seed)


def deploy_lda_shrunk(X, y, groups, *, C_grid=None, n_splits=5, seed=0, method=""):
    """R31 sous forme linéaire : w·x + b (`decision_function` de la LDA, en float32)."""
    from sklearn.discriminant_analysis import LinearDiscriminantAnalysis

    from blanci.heads.head import Head

    lda = LinearDiscriminantAnalysis(solver="lsqr", shrinkage="auto").fit(X, y)
    d = X.shape[1]
    return Head(
        np.zeros(d, np.float32),
        np.ones(d, np.float32),
        np.ravel(lda.coef_).astype(np.float32),
        float(np.ravel(lda.intercept_)[0]),
        {},
    )


def deploy_prototype(X, y, groups, *, C_grid=None, n_splits=5, seed=0, method=""):
    from blanci.heads.head import differential_prototype

    w, b = differential_prototype(X[y == 1], X[y == 0])
    arrays = {"w": np.asarray(w, np.float32), "b": np.array(b, np.float32)}
    return ArrayHead("prototype", arrays, {})


def deploy_simple_prototype(X, y, groups, *, C_grid=None, n_splits=5, seed=0, method=""):
    centroid = l2_normalize(l2_normalize(X[y == 1]).mean(axis=0, keepdims=True))[0]
    return ArrayHead("simple_prototype", {"reference": centroid}, {})


def deploy_medoid(X, y, groups, *, C_grid=None, n_splits=5, seed=0, method=""):
    P = l2_normalize(X[y == 1])
    return ArrayHead("medoid", {"reference": P[(P @ P.T).mean(axis=1).argmax()]}, {})


def deploy_exemplar(X, y, groups, *, C_grid=None, n_splits=5, seed=0, method=""):
    return ArrayHead("exemplar", {"positives": l2_normalize(X[y == 1])}, {"k": 1})


def deploy_knn(X, y, groups, *, C_grid=None, n_splits=5, seed=0, method=""):
    if not y.any() or y.all():
        raise ValueError("la marge kNN exige des positifs et des négatifs dans l'entraînement")
    arrays = {"positives": l2_normalize(X[y == 1]), "negatives": l2_normalize(X[y == 0])}
    return ArrayHead("knn", arrays, {"k": 1})


def deploy_gated(X, y, groups, *, C_grid=None, n_splits=5, seed=0, method=""):
    """R85 sans régularisation (`fit_gated` par défaut, comme `gated` dans le benchmark)."""
    from blanci.heads.gated import fit_gated
    from blanci.heads.regularization import fit_with_options

    return fit_with_options(fit_gated, X, y, groups, seed)


def deploy_classic(X, y, groups, *, C_grid=None, n_splits=5, seed=0, method=""):
    return fit_classic(method, X, y, groups, n_splits, seed)


# --- Formats ----------------------------------------------------------------------------------


def _chunked(function, X: np.ndarray) -> np.ndarray:
    X = np.asarray(X, dtype=np.float32)
    if len(X) <= CHUNK:
        return np.asarray(function(X), dtype=np.float64)
    return np.concatenate(
        [np.asarray(function(X[i : i + CHUNK]), dtype=np.float64) for i in range(0, len(X), CHUNK)]
    )


def _standardized(a: dict, X: np.ndarray) -> np.ndarray:
    return (X - a["mean"]) / a["scale"]


def _qda_decision(a: dict, X: np.ndarray, meta: dict) -> np.ndarray:
    """log p(cible | x) − log p(autre | x), formule de `QuadraticDiscriminantAnalysis`."""
    Z = _standardized(a, X).astype(np.float64)
    out = []
    for i in (0, 1):
        R, S = a[f"rotation{i}"], a[f"scaling{i}"]
        Z2 = (Z - a["means"][i]) @ (R * S**-0.5)
        out.append(-0.5 * (np.sum(Z2**2, axis=1) + np.sum(np.log(S))) + a["log_prior"][i])
    return out[1] - out[0]


def _gaussian_nb_decision(a: dict, X: np.ndarray, meta: dict) -> np.ndarray:
    """Log-vraisemblance jointe de chaque classe (formule de `GaussianNB`), cible − autre."""
    Z = _standardized(a, X).astype(np.float64)
    out = []
    for i in (0, 1):
        var = a["var"][i]
        n_ij = -0.5 * np.sum(np.log(2.0 * np.pi * var)) - 0.5 * np.sum(
            (Z - a["theta"][i]) ** 2 / var, axis=1
        )
        out.append(a["log_prior"][i] + n_ij)
    return out[1] - out[0]


def _mlp_decision(a: dict, X: np.ndarray, meta: dict) -> np.ndarray:
    """Passe avant du MLP (ReLU), logit de la sortie logistique."""
    h = _standardized(a, X)
    layers = int(meta["layers"])
    for i in range(layers):
        h = h @ a[f"W{i}"] + a[f"b{i}"]
        if i < layers - 1:
            h = np.maximum(h, 0)
    return h[:, 0]


def _svm_rbf_decision(a: dict, X: np.ndarray, meta: dict) -> np.ndarray:
    """decision_function d'un SVC à noyau gaussien : Σ dual_coef · exp(−γ‖z − sv‖²) + b, la
    distance par ‖z‖² + ‖sv‖² − 2 z·sv (produit matriciel en float64)."""
    Z = _standardized(a, X).astype(np.float64)
    S = a["support"].astype(np.float64)
    d2 = (Z**2).sum(axis=1)[:, None] + (S**2).sum(axis=1)[None, :] - 2.0 * (Z @ S.T)
    K = np.exp(-float(meta["gamma"]) * np.maximum(d2, 0.0))
    return K @ a["dual_coef"] + a["intercept"][0]


def _cosine_decision(a: dict, X: np.ndarray, meta: dict) -> np.ndarray:
    return l2_normalize(X) @ a["reference"]


def _prototype_decision(a: dict, X: np.ndarray, meta: dict) -> np.ndarray:
    return l2_normalize(X) @ a["w"] + a["b"]


def _exemplar_decision(a: dict, X: np.ndarray, meta: dict) -> np.ndarray:
    from blanci.heads.regularization import nearest_similarity

    k, weighted = int(meta.get("k", 1)), bool(meta.get("weighted", False))
    return nearest_similarity(l2_normalize(X) @ a["positives"].T, k, weighted)


def _knn_decision(a: dict, X: np.ndarray, meta: dict) -> np.ndarray:
    from blanci.heads.regularization import nearest_similarity

    k, weighted = int(meta.get("k", 1)), bool(meta.get("weighted", False))
    Xn = l2_normalize(X)
    return nearest_similarity(Xn @ a["positives"].T, k, weighted) - nearest_similarity(
        Xn @ a["negatives"].T, k, weighted
    )


DECISIONS: dict[str, Callable[[dict, np.ndarray, dict], np.ndarray]] = {
    "qda": _qda_decision,
    "gaussian_nb": _gaussian_nb_decision,
    "mlp": _mlp_decision,
    "svm_rbf": _svm_rbf_decision,
    "simple_prototype": _cosine_decision,
    "medoid": _cosine_decision,
    "prototype": _prototype_decision,
    "exemplar": _exemplar_decision,
    "knn": _knn_decision,
}


@dataclass
class ArrayHead:
    """Tête stockée en tableaux numpy (npz) + manifest.json, calculée en numpy pur : se recharge
    quelle que soit la version de scikit-learn. `kind` choisit le calcul (`DECISIONS`)."""

    kind: str
    arrays: dict[str, np.ndarray]
    meta: dict[str, Any] = field(default_factory=dict)

    def decision(self, X: np.ndarray) -> np.ndarray:
        function = DECISIONS[self.kind]
        return _chunked(lambda part: function(self.arrays, part, self.meta), X)

    def predict_proba(self, X: np.ndarray) -> np.ndarray:
        from scipy.special import expit

        return expit(self.decision(X))

    def save(self, directory: Path) -> None:
        directory = Path(directory)
        directory.mkdir(parents=True, exist_ok=True)
        np.savez(directory / "weights.npz", **self.arrays)
        # Clés réservées après `meta` : une clé de `meta` du même nom ne les écrase pas.
        manifest = {**self.meta, "format": "array", "kind": self.kind}
        (directory / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    @classmethod
    def load(cls, directory: Path) -> ArrayHead:
        directory = Path(directory)
        meta = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
        if meta.pop("format", None) != "array":
            raise ValueError(f"{directory} : pas une tête en tableaux (format array)")
        kind = meta.pop("kind")
        if kind not in DECISIONS:
            raise ValueError(f"{directory} : sorte de tête inconnue {kind!r}")
        with np.load(directory / "weights.npz") as weights:
            arrays = {name: weights[name] for name in weights.files}
        return cls(kind, arrays, meta)


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


@dataclass
class JoblibHead:
    """Tête scikit-learn sauvegardée par joblib (arbres, forêts, boosting). Score :
    `decision_function`, ou log-odds de `predict_proba` borné à [EPS, 1 − EPS]."""

    estimator: Any
    score: str = "decision_function"
    meta: dict[str, Any] = field(default_factory=dict)
    FILE: ClassVar[str] = "model.joblib"

    def _one(self, X: np.ndarray) -> np.ndarray:
        if self.score == "decision_function":
            return self.estimator.decision_function(X)
        column = list(self.estimator.classes_).index(1)
        p = np.clip(self.estimator.predict_proba(X)[:, column], EPS, 1.0 - EPS)
        return np.log(p) - np.log1p(-p)

    def decision(self, X: np.ndarray) -> np.ndarray:
        return _chunked(self._one, X)

    def predict_proba(self, X: np.ndarray) -> np.ndarray:
        from scipy.special import expit

        return expit(self.decision(X))

    def save(self, directory: Path) -> None:
        import joblib
        import sklearn

        directory = Path(directory)
        directory.mkdir(parents=True, exist_ok=True)
        path = directory / self.FILE
        joblib.dump(self.estimator, path)
        manifest = {  # clés réservées après `meta` : elle ne peut pas les écraser
            **self.meta,
            "format": "joblib",
            "file": self.FILE,
            "sha256": sha256_of(path),
            "sklearn": sklearn.__version__,
            "score": self.score,
        }
        (directory / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    @classmethod
    def load(cls, directory: Path) -> JoblibHead:
        """Recharge la tête après avoir vérifié la somme sha256 du fichier et la version de
        scikit-learn notées dans manifest.json ; refus clair sinon. joblib exécute du code au
        chargement : ne charger que ses propres têtes."""
        import joblib
        import sklearn

        directory = Path(directory)
        meta = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
        if meta.pop("format", None) != "joblib":
            raise ValueError(f"{directory} : pas une tête joblib")
        name = str(meta.pop("file", cls.FILE))
        if Path(name).name != name:  # le fichier est dans le dossier de la tête, jamais ailleurs
            raise ValueError(f"{directory} : fichier de tête hors du dossier : {name!r}")
        path = directory / name
        expected = meta.pop("sha256", None)
        if expected is None or sha256_of(path) != expected:
            raise ValueError(
                f"{path} : somme sha256 différente de celle de manifest.json (fichier abîmé ou "
                "remplacé) : refus de charger"
            )
        version = meta.pop("sklearn", None)
        if version != sklearn.__version__:
            raise ValueError(
                f"{path} : tête enregistrée avec scikit-learn {version}, installé "
                f"{sklearn.__version__} : refus de charger (réentraîner la tête avec blanci "
                "train)"
            )
        score = meta.pop("score", "decision_function")
        return cls(joblib.load(path), score, meta)
