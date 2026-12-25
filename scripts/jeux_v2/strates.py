"""Score auxiliaire, chance de chant et strates : ce qui range les enregistrements avant le tirage.

    uv run --no-sync python scripts/jeux_v2/strates.py      (calibration, environ 2 minutes)

- **Score auxiliaire** : moyenne des trois scores de `noter.py` (Perch 2.0, BirdNET 2.4,
  BirdNET 3.0.1), chacun donné par une tête apprise sur l'entraînement seul. Trois encodeurs et
  non un seul, pour que le tirage ne favorise pas celui qu'on jugera ensuite.
- **Chance de chant** : probabilité qu'un enregistrement soit positif sachant son score, courbe
  logistique avec un décalage pour 2023 et un autre pour les extraits de 30 s. Ajustée sur les
  extraits de l'entraînement, notés par une tête qui n'a pas vu leur point d'écoute (10 paquets de
  points), et sur les enregistrements de test_v1. Sans le second décalage, elle annonçait 11
  positifs de 2026 dans test_v1 au lieu de 3 : sur 2 minutes, la meilleure fenêtre a un score plus
  haut que sur 30 s. Elle sert à prévoir le nombre de positifs d'un tirage et à simuler, jamais à
  mesurer.
- **Strates** : dans chaque groupe (niveau 1, niveau 2), les 5 % de scores les plus hauts, les
  20 % suivants, le reste.
"""

from __future__ import annotations

import json

import commun_jeux as J
import numpy as np
import pandas as pd

S = J.structure()
BORNES = (0.05, 0.25)  # part du groupe au-dessus de la strate haute, puis de la moyenne
STRATES = ("haut", "moyen", "bas")
CALIBRATION = J.RESULTATS / "calibration.json"
A_PRIORI = 1 / 3.0**2  # retrait léger des coefficients vers 0 (loi normale d'écart-type 3)
PLIS = 10


def lire_scores() -> pd.DataFrame:
    """`recording_id`, un score par encodeur, et `score`, leur moyenne."""
    tables = [
        pd.read_parquet(J.SORTIES / "scores" / f"{e}.parquet", columns=["recording_id", "score"])
        .set_index("recording_id")["score"]
        .rename(e)
        for e in S.ENCODEURS
    ]
    out = pd.concat(tables, axis=1)
    out["score"] = out[list(S.ENCODEURS)].mean(axis=1, skipna=False)
    return out.reset_index()


def ranger(score: np.ndarray, groupe: np.ndarray, bornes=BORNES) -> np.ndarray:
    """Strate de chaque enregistrement (`haut`, `moyen`, `bas`), par rang dans son groupe."""
    rang = pd.Series(score).groupby(np.asarray(groupe)).rank(ascending=False, pct=True).to_numpy()
    return np.where(rang <= bornes[0], "haut", np.where(rang <= bornes[1], "moyen", "bas"))


def ajuster(X: np.ndarray, y: np.ndarray, a_priori: float = A_PRIORI):
    """Régression logistique (coefficients, matrice de covariance) par la méthode de Newton."""
    X, y = np.asarray(X, float), np.asarray(y, float)
    pen = a_priori * np.eye(X.shape[1])
    b = np.zeros(X.shape[1])
    for _ in range(100):
        p = 1 / (1 + np.exp(-X @ b))
        H = X.T @ (X * (p * (1 - p))[:, None]) + pen
        pas = np.linalg.solve(H, X.T @ (y - p) - pen @ b)
        b = b + pas
        if np.abs(pas).max() < 1e-9:
            break
    return b, np.linalg.inv(H)


def variables(score: np.ndarray, est_2023=0.0, extrait=0.0) -> np.ndarray:
    """Constante, score, 2023, extrait de 30 s de l'entraînement (0 : enregistrement entier)."""
    n = len(score)
    return np.column_stack(
        [np.ones(n), score, np.broadcast_to(est_2023, n), np.broadcast_to(extrait, n)]
    ).astype(float)


def chance(score: np.ndarray, b: np.ndarray, est_2023=0.0, extrait=0.0) -> np.ndarray:
    return 1 / (1 + np.exp(-np.clip(variables(score, est_2023, extrait) @ b, -30, 30)))


def lire_calibration() -> tuple[np.ndarray, np.ndarray]:
    c = json.loads(CALIBRATION.read_text(encoding="utf-8"))
    return np.array(c["coefficients"]), np.array(c["covariance"])


def scores_hors_point(con, rec: pd.DataFrame) -> pd.DataFrame:
    """Extraits de l'entraînement : `score` moyen des trois encodeurs, chacun donné par une tête
    qui n'a appris sur aucun extrait du même point d'écoute, et `y`."""
    from sklearn.model_selection import GroupKFold

    from kit.heads.head import fit_logistic

    morceaux = []
    for e in S.ENCODEURS:
        d, X = J.fenetres_etiquetees(con, e, rec)
        tr = (d["jeu"] == J.TRAIN).to_numpy()
        d, X = d[tr].reset_index(drop=True), X[tr]
        y = d["y"].to_numpy().astype(int)
        score = np.empty(len(d))
        for a, b in GroupKFold(PLIS).split(X, y, d["point"]):
            score[b] = fit_logistic(X[a], y[a], 0.001, 0).decision(X[b])
        d["score"] = score
        morceaux.append(
            d.groupby("recording_id").agg(
                score=("score", "max"),
                y=("y", "max"),
                point=("point", "first"),
                dataset=("dataset", "first"),
            )
        )
        print(f"{S.NOMS[e]} : {len(morceaux[-1])} extraits", flush=True)
    out = morceaux[0].copy()
    out["score"] = pd.concat([m["score"] for m in morceaux], axis=1).mean(axis=1, skipna=False)
    out["y"] = pd.concat([m["y"] for m in morceaux], axis=1).max(axis=1)
    return out[out["score"].notna()].reset_index()


def main() -> None:
    cfg, con = J.ouvrir()
    rec = J.enregistrements(con, cfg)
    train = scores_hors_point(con, rec)
    test = J.verite_test(con, rec).merge(lire_scores(), on="recording_id")
    test["y"] = test["pos"].astype(int)
    cols = ["recording_id", "point", "dataset", "score", "y"]
    d = pd.concat([train[cols].assign(jeu=J.TRAIN), test[cols].assign(jeu="test")])
    J.SORTIES.mkdir(parents=True, exist_ok=True)
    d.to_parquet(J.SORTIES / "calibration.parquet", index=False)
    a23 = (d["dataset"] == "2023").to_numpy()
    court = (d["jeu"] == J.TRAIN).to_numpy()
    b, cov = ajuster(variables(d["score"].to_numpy(), a23, court), d["y"].to_numpy())
    J.RESULTATS.mkdir(parents=True, exist_ok=True)
    info = {
        "coefficients": [float(x) for x in b],
        "covariance": cov.tolist(),
        "ordre": ["constante", "score", "2023", "extrait"],
        "extraits_entrainement": len(train),
        "positifs_entrainement": int(train["y"].sum()),
        "enregistrements_test": len(test),
        "positifs_test": int(test["y"].sum()),
        "positifs_2026": int(d.loc[~a23, "y"].sum()),
        "regle": "dernière version de chaque écoute, A. blanci sûr",
        "commit": S.git_commit(),
    }
    CALIBRATION.write_text(json.dumps(info, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    d["p"] = chance(d["score"].to_numpy(), b, a23, court)
    d["tranche"] = pd.cut(d["score"], [-99, -2, -1, 0, 1, 2, 3, 5, 99]).astype(str)
    tab = d.groupby(["dataset", "jeu", "tranche"]).agg(
        n=("y", "size"), positifs=("y", "sum"), prevus=("p", "sum"), score=("score", "mean")
    )
    J.ecrire(tab.reset_index().sort_values(["dataset", "jeu", "score"]), "calibration.csv")
    print(json.dumps(info, ensure_ascii=False))


if __name__ == "__main__":
    main()
