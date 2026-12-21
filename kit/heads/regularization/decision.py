"""R73 : courbe d'exploitation, seuil pour la précision du stock, calibration de Platt, changement
de prévalence ; recalibration de chaque fold avant la mise bout à bout (`fold_platt`, n° 135) ;
plancher relevé selon la prévalence et seuil de décision d'un détecteur (`choose_threshold`,
n° 229)."""

from __future__ import annotations

from typing import Any

import numpy as np

# --- R73 : le seuil pour la précision du stock, pas celle du benchmark ---------------------------


def operating_curve(y: np.ndarray, scores: np.ndarray) -> dict[str, np.ndarray]:
    """Pour chaque seuil possible (scores distincts, du plus haut au plus bas) : rappel (TPR),
    taux de fausses alertes (FPR) et précision **dans cet échantillon**. TPR et FPR ne dépendent
    pas de la proportion de positifs ; la précision, si (`precision_at_prevalence`)."""
    y, scores = np.asarray(y).astype(int), np.asarray(scores, dtype=float)
    thresholds = np.unique(scores)[::-1]
    pos, neg = np.sort(scores[y == 1]), np.sort(scores[y == 0])
    tp = len(pos) - np.searchsorted(pos, thresholds, side="left")
    fp = len(neg) - np.searchsorted(neg, thresholds, side="left")
    tpr = tp / max(len(pos), 1)
    fpr = fp / max(len(neg), 1)
    precision = np.where(tp + fp > 0, tp / np.maximum(tp + fp, 1), np.nan)
    return {"threshold": thresholds, "tpr": tpr, "fpr": fpr, "precision": precision}


def precision_at_prevalence(tpr, fpr, prevalence: float):
    """Précision attendue là où la part de positifs vaut `prevalence` :
    π·TPR / (π·TPR + (1 − π)·FPR). Hypothèse forte : les négatifs jugés ressemblent à ceux du
    stock (le benchmark tire ses négatifs près des positifs : mêmes micros, mêmes heures)."""
    tpr, fpr = np.asarray(tpr, dtype=float), np.asarray(fpr, dtype=float)
    num = prevalence * tpr
    den = num + (1.0 - prevalence) * fpr
    return np.where(den > 0, num / np.where(den > 0, den, 1.0), np.nan)


def threshold_at_prevalence(
    y: np.ndarray, scores: np.ndarray, min_precision: float, prevalence: float
) -> dict[str, float]:
    """R73 : le seuil au plus grand rappel dont la précision **à la prévalence du stock**
    atteint `min_precision` (à rappel égal, le seuil le plus haut). Rappel 0 et seuil +inf si
    aucun seuil n'y arrive."""
    curve = operating_curve(y, scores)
    precision = precision_at_prevalence(curve["tpr"], curve["fpr"], prevalence)
    ok = np.flatnonzero(np.nan_to_num(precision) >= min_precision)
    if not len(ok):
        return {"recall": 0.0, "threshold": float("inf"), "precision": float("nan")}
    # Seuils décroissants : le premier maximum du rappel est le seuil le plus haut.
    best = ok[np.argmax(curve["tpr"][ok])]
    return {
        "recall": float(curve["tpr"][best]),
        "threshold": float(curve["threshold"][best]),
        "precision": float(precision[best]),
    }


# --- n° 229 : le seuil de décision d'un détecteur ------------------------------------------------

# Rapport de vraisemblance minimal du seuil, TPR/FPR : en deçà de 2, un résultat positif ne change
# la probabilité que d'un rien (échelle de Jaeschke et al. 1994, tranche 1–2). Défaut de
# `decision.min_likelihood_ratio`.
MIN_LIKELIHOOD_RATIO = 2.0
# Enregistrements positifs en dessous desquels le seuil est provisoire : avec 30 positifs
# indépendants, l'intervalle de Wilson d'un rappel de 0,9 va de 0,74 à 0,97 (± 0,11) ; avec 10,
# de 0,60 à 0,98. Défaut de `decision.min_positives`.
MIN_POSITIVES = 30


def _odds(p: float) -> float:
    return p / (1.0 - p)


def floor_at_prevalence(
    min_precision: float, prevalence: float, min_likelihood_ratio: float = MIN_LIKELIHOOD_RATIO
) -> dict[str, Any]:
    """Plancher effectif de la précision là où la part de positifs vaut `prevalence` (n° 229).

    Tout signaler (le seuil le plus bas) a pour précision la prévalence π : un plancher sous π
    est tenu sans rien trier. Plus généralement, une précision ≥ p à la prévalence π revient à
    exiger du seuil un rapport de vraisemblance TPR/FPR ≥ cote(p)/cote(π), cote(x) = x/(1 − x) ;
    rapport qui ne dépend ni de π ni de l'encodeur. Le plancher est relevé, s'il le faut, à la
    précision d'un seuil de rapport L = `min_likelihood_ratio` : L·π / (L·π + 1 − π).

    Renvoie `floor` (plancher effectif), `raised` (relevé ou non), `configured_lr` (rapport
    qu'exige le plancher demandé), `required_lr` (celui qu'exige le plancher effectif).
    Lève `ValueError` hors de 0 < p < 1, 0 < π < 1 ou L < 1."""
    p, pi, lr = float(min_precision), float(prevalence), float(min_likelihood_ratio)
    if not 0.0 < p < 1.0:
        raise ValueError(f"précision plancher {p} : attendue entre 0 et 1 exclus")
    if not 0.0 < pi < 1.0:
        raise ValueError(f"prévalence {pi} : attendue entre 0 et 1 exclus")
    if lr < 1.0:
        raise ValueError(f"rapport de vraisemblance minimal {lr} : attendu ≥ 1")
    floor = max(p, lr * pi / (lr * pi + 1.0 - pi))
    return {
        "floor": floor,
        "raised": floor > p,
        "configured_lr": _odds(p) / _odds(pi),
        "required_lr": _odds(floor) / _odds(pi),
    }


def check_prevalence(value: Any) -> float:
    """Une prévalence de la config : nombre strictement entre 0 et 1, sinon `ValueError`."""
    try:
        pi = float(value)
    except (TypeError, ValueError) as error:
        raise ValueError(f"decision.prevalence {value!r} : un nombre entre 0 et 1") from error
    if not 0.0 < pi < 1.0:
        raise ValueError(f"decision.prevalence {value!r} : un nombre entre 0 et 1 exclus")
    return pi


def prevalence_for(
    decision: dict | None, encoder_id: str, target: str | None = None
) -> float | None:
    """Prévalence du stock pour l'encodeur `encoder_id` (`decision.prevalence`), ou None.

    Un nombre vaut pour tous les encodeurs ; un dictionnaire donne une valeur par encodeur, par
    nom (`birdnet`, `perch_v2` : le stock `birdnet-bacpipe1.3.5` est celui de `birdnet`) ou par
    identifiant de stock. La prévalence est une part de FENÊTRES : une fenêtre de 5 s (Perch 2.0)
    contient plus souvent la cible qu'une fenêtre de 3 s (BirdNET), d'où une valeur par
    encodeur, mesurée sur sa grille (`kit … prevalence --encoder`). Un encodeur absent du
    dictionnaire : None (part de positifs du jeu annoté).

    Plusieurs cibles (S40 de l'audit de portabilité) : une valeur par cible, {code : nombre ou
    {encodeur : nombre}}, lue pour `target` (absente : None) ; un nombre commun, ou un
    dictionnaire sans code de cible, est refusé (ValueError) : il mesure la réunion des cibles,
    et le seuil d'une cible rare serait choisi à la prévalence d'une fréquente."""
    value = (decision or {}).get("prevalence")
    if value is None or value == {}:  # `{}` : retirée par une couche du dessus (F40)
        return None
    from kit.inputs.labels import TARGET_CODES, resolve_target

    if len(TARGET_CODES) > 1:
        if not isinstance(value, dict) or not {str(k) for k in value} & set(TARGET_CODES):
            raise ValueError(
                f"decision.prevalence {value!r} : à plusieurs cibles, une valeur par cible "
                f"({{{', '.join(f'{c}: …' for c in TARGET_CODES)}}}, chacune un nombre ou "
                "{encodeur: nombre}) ; un nombre commun mesure la réunion des cibles. "
                "`kit <détecteur> prevalence` les mesure cible par cible"
            )
        value = {str(k): v for k, v in value.items()}.get(resolve_target(target))
        if value is None:
            return None
    if not isinstance(value, dict):
        return check_prevalence(value)
    for key, pi in value.items():
        key = str(key)
        if encoder_id == key or encoder_id.startswith((f"{key}-", f"{key}+")):
            return None if pi is None else check_prevalence(pi)
    return None


def _usable(threshold: float) -> bool:
    """Un seuil qui décide : ni NaN (aucun positif), ni +inf (plancher jamais atteint)."""
    return not np.isnan(threshold) and threshold < np.inf


def _precision(pi: float, tpr: float, fpr: float) -> float:
    num, den = pi * tpr, pi * tpr + (1.0 - pi) * fpr
    return num / den if den > 0 else float("nan")


def _unit_counts(y: np.ndarray, decided: np.ndarray, units: np.ndarray) -> tuple[np.ndarray, ...]:
    """Par unité (micro) : positifs, positifs signalés, négatifs, négatifs signalés."""
    import pandas as pd

    codes, _ = pd.factorize(units)
    size = int(codes.max()) + 1 if len(codes) else 0

    def count(mask: np.ndarray) -> np.ndarray:
        return np.bincount(codes[mask], minlength=size).astype(float)

    pos, neg = y == 1, y == 0
    return count(pos), count(pos & decided), count(neg), count(neg & decided)


def choose_threshold(
    y: np.ndarray,
    scores: np.ndarray,
    min_precision: float,
    prevalence: float | None = None,
    min_likelihood_ratio: float = MIN_LIKELIHOOD_RATIO,
    folds: np.ndarray | None = None,
    units: np.ndarray | None = None,
    recordings: np.ndarray | None = None,
    min_positives: int = MIN_POSITIVES,
    n_boot: int = 1000,
    seed: int = 0,
) -> dict[str, Any]:
    """Seuil de décision d'une tête ou d'une fusion sur ses scores hors-fold (R73, R74, n° 229).

    1. Prévalence π : celle du stock si elle est donnée (`decision.prevalence`), sinon la part
       de positifs du jeu annoté (`prevalence_source` « annotated » : la précision est alors
       celle du jeu annoté, pas du stock, comme avant le n° 229).
    2. Plancher effectif : `floor_at_prevalence` (relevé si `min_precision` ne trie rien à π).
    3. Seuil : le plus grand rappel dont la précision à π atteint le plancher effectif, à rappel
       égal le plus haut ; `recall_at_precision` à la part du jeu annoté, `threshold_at_prevalence`
       à celle du stock.
    4. Hors-fold (R74, si `folds`) : dans chaque fold, le seuil choisi par la même règle sur les
       autres folds ; rappel et précision à π des fenêtres ainsi signalées, ce que le seuil fera
       sur des micros qu'il n'a pas vus, avec un intervalle à 95 % par bootstrap des `units`
       (micros, n° 139 ; `n_boot` tirages).
    5. Statut : « unreachable » si aucun seuil n'atteint le plancher (la tête ne signalera rien),
       « provisional » si moins de `min_positives` enregistrements positifs (`recordings` ;
       fenêtres sans eux) ou si la borne haute de la précision hors-fold reste sous le plancher
       (seuil optimiste), « ok » sinon. `notes` : les raisons, en clair.

    Limite : les négatifs du jeu annoté (fenêtres écoutées, choisies) ressemblent-ils à ceux du
    stock ? Toute la lecture « à π » en dépend (n° 128)."""
    from kit.evaluation.evaluate import recall_at_precision

    y = np.asarray(y).astype(int)
    scores = np.asarray(scores, dtype=float)
    n_pos = int(y.sum())
    if n_pos == 0 or n_pos == len(y):
        raise ValueError("une seule classe dans le jeu annoté : pas de seuil")
    annotated = n_pos / len(y)
    stock = prevalence is not None
    pi = check_prevalence(prevalence) if stock else annotated
    bound = floor_at_prevalence(min_precision, pi, min_likelihood_ratio)
    floor = bound["floor"]

    def pick(yy: np.ndarray, ss: np.ndarray) -> float:
        if not yy.any():
            return float("nan")
        if stock:
            return threshold_at_prevalence(yy, ss, floor, pi)["threshold"]
        return recall_at_precision(yy, ss, floor)[1]

    threshold = pick(y, scores)
    flagged = scores >= threshold if _usable(threshold) else np.zeros(len(y), dtype=bool)
    tpr = float(flagged[y == 1].mean())
    fpr = float(flagged[y == 0].mean())
    out: dict[str, Any] = {
        "threshold": float(threshold),
        "recall": tpr,
        "precision": _precision(pi, tpr, fpr) if flagged.any() else float("nan"),
        "likelihood_ratio": tpr / fpr if fpr > 0 else float("inf"),
        "prevalence": pi,
        "prevalence_source": "stock" if stock else "annotated",
        "annotated_prevalence": annotated,
        "min_precision": float(min_precision),
        "min_likelihood_ratio": float(min_likelihood_ratio),
        **bound,
        "n_pos_windows": n_pos,
        "n_neg_windows": int(len(y) - n_pos),
    }
    rec = recordings if recordings is not None else np.arange(len(y))
    out["n_pos_recordings"] = int(_unique_count(np.asarray(rec)[y == 1]))
    unit = np.asarray(units) if units is not None else np.asarray(rec)
    out["n_pos_units"] = int(_unique_count(unit[y == 1]))

    nan = float("nan")
    out |= {k: nan for k in ("crossfit_recall", "crossfit_recall_lo", "crossfit_recall_hi",
                             "crossfit_precision", "crossfit_precision_lo",
                             "crossfit_precision_hi")}  # fmt: skip
    out["crossfit_thresholds"] = {}
    known = np.asarray(folds) >= 0 if folds is not None else np.zeros(len(y), dtype=bool)
    if known.any():
        folds = np.asarray(folds)
        decided = np.zeros(len(y), dtype=bool)
        for f in np.unique(folds[known]):
            other, this = known & (folds != f), folds == f
            t = pick(y[other], scores[other])
            out["crossfit_thresholds"][int(f)] = float(t)
            if _usable(t):  # NaN : aucun positif ailleurs ; +inf : plancher jamais atteint
                decided[this] = scores[this] >= t
        yk, dk = y[known], decided[known]
        if yk.any() and (yk == 0).any():
            c_tpr, c_fpr = float(dk[yk == 1].mean()), float(dk[yk == 0].mean())
            out["crossfit_recall"] = c_tpr
            out["crossfit_precision"] = _precision(pi, c_tpr, c_fpr)
            n1, d1, n0, d0 = _unit_counts(yk, dk, unit[known])
            rng = np.random.default_rng(seed)
            draw = rng.integers(0, len(n1), size=(n_boot, len(n1)))
            with np.errstate(invalid="ignore", divide="ignore"):
                b_tpr = d1[draw].sum(1) / n1[draw].sum(1)
                b_fpr = d0[draw].sum(1) / n0[draw].sum(1)
                num = pi * b_tpr
                b_prec = num / (num + (1.0 - pi) * b_fpr)
            for name, values in (("recall", b_tpr), ("precision", b_prec)):
                values = values[np.isfinite(values)]
                if len(values):
                    lo, hi = np.quantile(values, [0.025, 0.975])
                    out[f"crossfit_{name}_lo"], out[f"crossfit_{name}_hi"] = float(lo), float(hi)

    notes: list[str] = []
    if not stock:
        notes.append(
            f"précision lue à la part de positifs du jeu annoté ({annotated:.3f}), pas à celle du "
            "stock : decision.prevalence vide"
        )
    if bound["raised"]:
        notes.append(
            f"plancher relevé de {min_precision:g} à {floor:.3f} : à une prévalence de {pi:.3f}, "
            f"{min_precision:g} n'exige qu'un rapport de vraisemblance de "
            f"{bound['configured_lr']:.2f}, moins que {min_likelihood_ratio:g}"
        )
    status = "ok"
    if not _usable(threshold):
        status = "unreachable"
        notes.append(f"aucun seuil n'atteint la précision {floor:.3f} : la tête ne signalera rien")
    else:
        if out["n_pos_recordings"] < min_positives:
            status = "provisional"
            notes.append(
                f"{out['n_pos_recordings']} enregistrements positifs (moins de {min_positives}) : "
                "rappel et précision trop incertains, seuil provisoire"
            )
        if out["crossfit_precision_hi"] < floor:  # NaN : faux
            status = "provisional"
            notes.append(
                f"hors des micros d'entraînement, précision {out['crossfit_precision']:.3f} "
                f"[{out['crossfit_precision_lo']:.3f} ; {out['crossfit_precision_hi']:.3f}], "
                f"sous le plancher {floor:.3f} : seuil optimiste"
            )
    out["status"], out["notes"] = status, notes
    return out


def _unique_count(values: np.ndarray) -> int:
    """Nombre de valeurs distinctes (NaN compris comme une valeur)."""
    import pandas as pd

    return int(pd.Series(values).nunique(dropna=False))


def platt(scores: np.ndarray, y: np.ndarray) -> tuple[float, float]:
    """R73, calibration de Platt : (a, b) tels que σ(a·score + b) soit la probabilité d'être un
    positif **à la proportion de positifs de l'échantillon** (à corriger par `prior_shift`).
    Deux paramètres : stable avec peu de positifs, à la différence de l'isotonique."""
    from sklearn.linear_model import LogisticRegression

    model = LogisticRegression(C=1e6, max_iter=1000).fit(
        np.asarray(scores, dtype=float)[:, None], np.asarray(y).astype(int)
    )
    return float(model.coef_[0, 0]), float(model.intercept_[0])


def prior_shift(p, source_prevalence: float, target_prevalence: float):
    """Probabilité ramenée d'une proportion de positifs à une autre (règle de Bayes sur les
    cotes : cote × [π'/(1 − π')] / [π/(1 − π)])."""
    p = np.clip(np.asarray(p, dtype=float), 1e-12, 1 - 1e-12)
    ratio = (target_prevalence / (1 - target_prevalence)) / (
        source_prevalence / (1 - source_prevalence)
    )
    odds = p / (1 - p) * ratio
    return odds / (1 + odds)


# --- Recalibration par fold (DECISIONS n° 133, 135) ----------------------------------------------


def fold_platt(scores: np.ndarray, y: np.ndarray) -> tuple[float, float]:
    """(a, b) : a·score + b est la cote (logit) « A. blanci contre fond » à **classes
    équilibrées**, donc indépendante de la part de positifs, apprise sur des scores hors-fold.
    Sert à mettre les folds sur une même échelle avant de les mettre bout à bout
    (`head.calibrated_fold_scores`, `fusion.fusion_model_oof`).

    Scores centrés-réduits d'abord, puis logistique à une variable faiblement pénalisée (C =
    100) : stable même quand les scores séparent parfaitement les classes. Sans les deux
    classes, ou si la pente sort négative (scores à l'envers), repli sur le seul centrage-
    réduction : l'échelle reste commune, le classement du fold n'est jamais retourné."""
    from sklearn.linear_model import LogisticRegression

    scores, y = np.asarray(scores, dtype=float), np.asarray(y).astype(int)
    mean = float(scores.mean()) if len(scores) else 0.0
    std = float(scores.std()) if len(scores) else 0.0
    std = std if std > 0 else 1.0
    fallback = (1.0 / std, -mean / std)
    if len(np.unique(y)) < 2:
        return fallback
    z = ((scores - mean) / std)[:, None]
    model = LogisticRegression(C=100.0, class_weight="balanced", max_iter=1000).fit(z, y)
    slope, intercept = float(model.coef_[0, 0]), float(model.intercept_[0])
    if not (np.isfinite(slope) and slope > 0):
        return fallback
    return slope / std, intercept - slope * mean / std
