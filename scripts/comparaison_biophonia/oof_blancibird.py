"""Têtes de validation croisée de Blancibird V0 (tête logistique sur BirdNET,
`birdnet-bacpipe1.3.5` tête v1 en base), pour noter chaque fenêtre sans en-échantillon.

Blancibird V0 a été entraîné sur toutes les fenêtres étiquetées (il n'y a pas de jeu gelé) et
sur des négatifs présumés : son score final sur ces fenêtres, et sur leurs voisines qui les
chevauchent, est en-échantillon, donc optimiste. On rejoue ici, à l'identique, la validation
croisée que `kit blanci train` a faite avant d'entraîner la tête finale (`service._train_target`,
`head.oof_scores`) : même jeu (`embedded_training_set`, mêmes réglages), mêmes folds groupés
par point d'écoute (`folds_for`), même choix du C dans chaque fold. On garde, en plus des
scores hors-fold, **les cinq têtes de fold** : la tête du fold k n'a vu aucune fenêtre des
points du fold k, elle peut noter n'importe quelle fenêtre de ces points.

Les labels ajoutés à la base après l'entraînement de V0 sont ignorés dès la constitution du
jeu (avant le tirage des négatifs présumés), pour retrouver exactement le sien.
Contrôle : l'AP par enregistrement des scores hors-fold doit retomber sur
celle que `kit blanci train` a enregistrée pour V0 ; sinon rien n'est écrit.

Écrit dans `<reports>/comparaison_biophonia/` :
- `oof_blancibird_v0.parquet` : une ligne par fenêtre du jeu d'entraînement (`window_id`,
  `recording_id`, `offset_s`, `label`, `y`, `presumed`, `point`, `fold`, `score_oof` (logit),
  `source_biophonia`) ;
- `plis_blancibird_v0/fold_<k>/` : les têtes de fold (`Head.save`) ;
- `plis_blancibird_v0/points.csv` : le fold de chaque point d'écoute du jeu d'entraînement.

    uv run python scripts/comparaison_biophonia/oof_blancibird.py

Depuis le n° 231 (plus aucun négatif présumé dans le jeu d'entraînement), le rejeu à l'identique
est impossible : le script s'arrête au démarrage. Ses sorties déjà écrites restent la référence
de la comparaison avec BlanciNet ; une tête réentraînée sans négatifs présumés aura ses propres
scores hors-fold.
"""

from __future__ import annotations

import os

import numpy as np

os.environ.setdefault("KIT_DETECTEUR", "Blanci")  # détecteur du script (n° 228)
from kit.core.config import config_path, default_user_config, load_config
from kit.core.db import connect, encoder_params, model_params
from kit.core.detecteurs import detector_name
from kit.evaluation.evaluate import evaluate, grouped_folds
from kit.heads.head import _choose_C, fit_logistic
from kit.heads.signal_processing import GATED_SCORE
from kit.inputs import dataset
from kit.inputs.dataset import (
    embedded_training_set,
    folds_for,
    gap_radius_of,
    target_y,
)
from kit.inputs.frozen import frozen_recordings
from kit.inputs.labels import TARGET_CODES
from kit.service import head_id, store_for

ENCODEUR = "birdnet-bacpipe1.3.5"
VERSION = "v1"  # Blancibird V0


def main() -> None:
    if (nom := detector_name()).lower() != "blanci":  # X19 de l'audit de portabilité
        raise SystemExit(f"script propre à Blanci (comparaison avec BlanciNet) : refusé pour {nom}")
    raise SystemExit(
        "rejeu de Blancibird V0 impossible depuis le n° 231 : V0 apprenait des négatifs présumés, "
        "retirés du jeu d'entraînement ; les sorties déjà écrites restent valables"
    )
    cfg = load_config(default_user_config())
    con = connect(config_path(cfg, "db"))
    bench, head_cfg = cfg["benchmark"], cfg["head"]
    target = TARGET_CODES[0]
    params = model_params(con, head_id(ENCODEUR, VERSION, target), kind="head")

    # La base telle que V0 l'a vue : les labels ajoutés depuis sont retirés *avant* le tirage
    # des négatifs présumés (ils en changent le vivier : les micros de RNRT sont aussi ceux de
    # Mataroni). Aucun extrait n'a été ajouté depuis (vérifié ci-dessous).
    avant = params["trained_at"]
    nouveaux = con.execute("SELECT COUNT(*) FROM spans WHERE created_at > ?", (avant,)).fetchone()
    if nouveaux[0]:
        raise SystemExit(f"{nouveaux[0]} extraits ajoutés depuis V0 : rejeu impossible ainsi")
    remplace = con.execute(
        "SELECT COUNT(*) FROM labels n WHERE n.created_at > ? AND EXISTS (SELECT 1 FROM labels o "
        "WHERE o.window_id = n.window_id AND o.created_at <= ?)",
        (avant, avant),
    ).fetchone()
    if remplace[0]:
        raise SystemExit("un label récent en remplace un ancien : rejeu impossible ainsi")
    tous = dataset.current_labels
    ids = {r[0] for r in con.execute("SELECT label_id FROM labels WHERE created_at > ?", (avant,))}

    def labels_de_v0(c):
        lab = tous(c)
        return lab[~lab["label_id"].isin(ids)]

    dataset.current_labels = labels_de_v0
    data, X = embedded_training_set(
        con,
        store_for(cfg, ENCODEUR),
        encoder_params(con, ENCODEUR)["window_s"],
        exclude_recordings=frozen_recordings(cfg),
        detector_verdicts=True,  # V0 apprenait aussi les vérifications de Biophonia
        gap_radius_s=gap_radius_of(cfg),
    )
    # Les folds aussi dépendent des labels de la base.
    assignment = folds_for(con, cfg, detector_verdicts=True)
    dataset.current_labels = tous
    labels = tous(con)
    print(f"jeu rejoué : {len(data)} fenêtres ({len(ids)} labels postérieurs à V0 ignorés)")

    # La boucle de `oof_scores` (méthode logistic, sans régularisation), en gardant les têtes.
    y = target_y(data, target)
    groups = data["point"].to_numpy()
    gated = data["gated"].to_numpy(dtype=bool)
    folds = grouped_folds(y, groups, head_cfg["n_splits"], head_cfg["seed"], assignment)
    oof = np.full(len(y), np.nan)
    fold = np.full(len(y), -1)
    heads = []
    for k, (train, test) in enumerate(folds):
        train = train[~gated[train]]
        C = _choose_C(
            X[train], y[train], groups[train], head_cfg["C_grid"], head_cfg["n_splits"],
            head_cfg["seed"], fit_logistic, sample_weight=None,
        )  # fmt: skip
        head = fit_logistic(X[train], y[train], C, head_cfg["seed"], sample_weight=None)
        head.meta |= {"fold": k, "C": C, "base": f"{ENCODEUR} {VERSION} (Blancibird V0)"}
        oof[test], fold[test] = head.decision(X[test]), k
        heads.append(head)
        print(f"fold {k} : C = {C}, {len(train)} fenêtres d'entraînement, {len(test)} notées")
    oof[gated] = GATED_SCORE

    metrics = evaluate(
        oof,
        y,
        data["recording_id"].to_numpy(),
        level="recording",
        precisions=tuple(bench["precisions"]),
        n_boot=bench["n_boot"],
        seed=head_cfg["seed"],
    )
    ap_v0 = params["metrics"]["ap"]
    print(f"AP enregistrement rejouée {metrics['ap']:.6f} ; enregistrée pour V0 {ap_v0:.6f}")
    if abs(metrics["ap"] - ap_v0) > 1e-9:
        raise SystemExit("le jeu rejoué n'est pas celui de V0 : rien n'est écrit")

    out_dir = config_path(cfg, "reports") / "comparaison_biophonia"
    plis = out_dir / "plis_blancibird_v0"
    for k, head in enumerate(heads):
        head.save(plis / f"fold_{k}")
    points = data[["point"]].assign(fold=fold).drop_duplicates()
    assert points["point"].is_unique, "un point dans deux folds"
    points.to_csv(plis / "points.csv", index=False)

    biophonia = set(labels.loc[labels["source"] == "import", "window_id"])
    cols = ["window_id", "recording_id", "offset_s", "label", "y", "point"]
    out = data[cols].assign(
        y=y, fold=fold, score_oof=oof, source_biophonia=data["window_id"].isin(biophonia)
    )
    out.to_parquet(out_dir / "oof_blancibird_v0.parquet", index=False)
    print(
        f"écrit : {out_dir} ({len(out)} fenêtres, {int(out['y'].sum())} positives, "
        f"{int(out['source_biophonia'].sum())} vérifications Biophonia ; "
        f"{len(points)} points en {len(heads)} folds)"
    )


if __name__ == "__main__":
    main()
