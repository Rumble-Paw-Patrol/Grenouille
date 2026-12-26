# `kit/evaluation/` : le code fonction par fonction

Fiche vérifiée le 10/11/2026 sur le commit `9473508` du dépôt public (`git log -1 --format=%h`), arbre de travail sans modification dans ce dossier. Pour savoir si elle est périmée : `git diff --stat 9473508 -- kit/evaluation` ; une sortie vide veut dire que le code de ce dossier n'a pas bougé.

`evaluation/` est l'étape 5, la mesure : 11 fichiers, 5 697 lignes (recompté le 26/12/2026). Il découpe les données en folds sans mélanger les micros, calcule les métriques et leurs intervalles, range les scores de chaque benchmark dans un format commun, et contient les benchmarks eux-mêmes (encodeurs, têtes, tout ensemble, AnuraSet), la calibration du contrôle qualité et la mesure du débit des encodeurs. Vocabulaire : un score « hors-fold » (`oof`) est le score d'une fenêtre donné par un modèle entraîné sans le micro de cette fenêtre ; l'AP (précision moyenne) résume un classement, 1 étant parfait ; le « rappel à précision plancher » est la part des positifs retrouvés quand on exige qu'au moins 10 % (ou 50 %) des fenêtres signalées soient de vrais positifs.

| Fichier | Lignes | Rôle |
|---|---|---|
| [`evaluate.py`](evaluate.py) | 731 | folds groupés, AP, rappel à précision plancher, tirage avec remise, Wilson, Holm |
| [`oof.py`](oof.py) | 268 | le stock des scores hors-fold : format commun de tous les benchmarks |
| [`benchmark.py`](benchmark.py) | 433 | benchmark des encodeurs (`kit <détecteur> benchmark`), tableaux markdown |
| [`head_benchmark.py`](head_benchmark.py) | 973 | benchmark des têtes (`kit <détecteur> heads`), courbe selon le nombre d'annotations (`kit <détecteur> heads-curve`) |
| [`full_benchmark.py`](full_benchmark.py) | 243 | benchmark complet de toutes les sources (`kit <détecteur> benchmark-all`) |
| [`anuraset.py`](anuraset.py) | 894 | pré-benchmark sur le jeu public AnuraSet (`kit <détecteur> anuraset …`) |
| [`qc_calibration.py`](qc_calibration.py) | 550 | calibration des seuils du contrôle qualité (`kit <détecteur> qc-calibrate`) |
| [`throughput.py`](throughput.py) | 316 | débit, mémoire et dimension des encodeurs (`kit <détecteur> throughput`) |
| [`seuil.py`](seuil.py) | 467 | seuil par enregistrement ou par extrait (`decision.unit`, `kit <détecteur> seuil`) |
| [`elusion.py`](elusion.py) | 811 | test d'élusion (`kit <détecteur> elusion-tirage`, `elusion-bilan`) |
| [`__init__.py`](__init__.py) | 11 | une docstring, aucun code |

## La chaîne

Lecture : `a → b` veut dire « `a` appelle `b` » ; un point-virgule sépare les appels successifs d'une même fonction. Les noms sans préfixe sont dans `evaluation/`, les autres portent leur fichier. Chaque ligne a été remontée depuis `cli.py` et `service.py` en cherchant les appelants dans le code.

- **Les folds communs** : toute commande qui évalue → `inputs/dataset.folds_for` → `benchmark_folds` → `fold_assignment` (→ `lomo_assignment` si `head.n_splits: lomo`) ; puis, dans chaque calcul hors-fold (`heads/head.oof_scores`, `combination/fusion.fusion_model_oof`, `combination/stacking.build_level1`, `heads/baselines.oof_template_scores`, `heads/detectors/base.evaluate_detector`), `grouped_folds` avec cette affectation.
- **`kit <détecteur> train`** : `cli.train` → `service.train_and_register` → `heads/head.oof_scores` → `grouped_folds` ; `recall_at_precision` ; `regularization.cross_fitted_threshold` → `cross_fitted_recall` ; `evaluate` → `to_recordings`, `average_precision`, `bootstrap_ci` → `_unit_index`, `recall_at_precision`, `wilson_interval`.
- **`kit <détecteur> evaluate`** : `cli.evaluate` → `service.evaluate_holdout` → `heads/head.oof_scores` (validation croisée par point, ou scores hors-fold de l'entraînement pour choisir le seuil des sites tenus à l'écart) et `train_head` ; `evaluate` (→ `effective_floor`, `bootstrap_interval`) ; `cross_fitted_recall` ; `recall_by_group` → `wilson_interval` ; `interval_note`. Avec `--frozen` : `service.evaluate_frozen` → `evaluate` (deux niveaux, points tirés) ; `false_alarms_per_hour` ; `recall_by_group`.
- **`kit <détecteur> benchmark`** : `cli.benchmark` → `run_benchmark` → par encodeur `benchmark_encoder` → `inputs/dataset.embedded_training_set`, `folds_for` ; `probe_table` → `heads/head.oof_scores`, `evaluate` (avec `regularization.fold_ids`) ; `labels_fingerprint` ; `oof_frame`, `save_oof` → `source_path` ; `knn_top1`. Puis `compare_encoders` → `to_recordings`, `paired_bootstrap` → `bootstrap_p` ; `with_holm` → `holm`. Enfin `cli.benchmark` → `write_report` → `to_markdown`.
- **`kit <détecteur> heads`** : `cli.heads` → `run_head_benchmark` → `benchmark_data` (→ `embedded_training_set`, `load_tokens` → `heads/attentive.TokenStore.load`, `heads/pooling.as_grid`) ; `expand_methods` ou `head_methods` ; `regularization_context` ; `folds_for` ; `labels_fingerprint` ; par tête : `regularization.regularizer_for`, `_inputs` (→ `heads/pooling.pool`), `heads/head.oof_scores`, `oof_frame`, `save_oof`, `level_rows` → `evaluate` ; puis `compare_to_reference` → `_pair`, `cluster_units`, `paired_bootstrap`, `with_holm` ; `regularization.selection_estimate` ; `by_positive_type` ; `background_diagnostic`.
- **`kit <détecteur> heads-curve`** : `cli.heads_curve` → `annotation_curve` → `benchmark_data` ; `regularization_context` ; `regularizer_for` ; par cible `heads/head.choose_C` ; par tirage `_half`, `heads/head.fit_and_score`, `_ap` ; `_curve_summary` ; `_curve_gaps` → `_flip_draws`, `_sign_flip_p`, `with_holm`. Puis `plot_curve`, `curve_k_note` et `curve_reach_note`.
- **`kit <détecteur> benchmark-all`** : `cli.benchmark_all` → `run_full_benchmark` → `load_oof` ; `recording_scores` ; `labels_fingerprint` ; `_encoder_costs` ; par source : `bootstrap_ci`, `average_precision`, `fold_mean_ap`, `recall_at_precision`, `cross_fitted_recall`, `wilson_interval` ; par source comparée : `paired_bootstrap` ; `with_holm`.
- **`kit <détecteur> sources`** : `cli.sources` → `list_sources` → `load_oof`.
- **`kit <détecteur> fusion`, `fusion-bench`, `ensemble`, `baselines`, `detector-bench`, `upstream-bench`** : leurs fonctions (`service.train_fusion`, `combination/stacking.fusion_benchmark`, `combination/ensemble.run_ensemble` et `concat_benchmark`, `heads/baselines.run_baselines`, `heads/detectors/base.evaluate_detector`, `service.upstream_bench`) appellent `evaluate`, `paired_bootstrap`, `to_recordings`, et rangent leurs scores par `oof_frame` et `save_oof`.
- **`kit <détecteur> qc-calibrate`** : `cli.qc_calibrate` → `labelled_windows` (→ `_group`, `inputs/dataset.load_spans`, `_span_grid` → `embedding/grid.window_grid`, `inputs/dataset.interval_labels`, `_stored_indices`) ; `calibration_indices` → `inputs/qc.qc_indices` ; `suggest_thresholds` → `bagged_recordings` (→ `inputs/qc.muffled_cusum`), `_suggest`, `_flagged_now`, `_flagged_suggested` ; `current_flags` → `bagged_recordings`, `inputs/qc.qc_flags`.
- **`kit <détecteur> throughput`** : `cli.throughput` → `measure_in_subprocess` → lance `python -m kit.evaluation.throughput <encodeur>` → `main` → `core/config.default_user_config`, `load_config` ; `measure_by_name` → `encoders.get_encoder`, `embedding/grid.overlap_from_cfg`, `measure_encoder` → `peak_memory_mb`. Puis `machine_description` ; `write_throughput_report` → `to_markdown`.
- **`kit <détecteur> anuraset prepare`** : `cli.anuraset_prepare` → `prepare` → `extract_raw` ; `inputs/ingest.ingest`.
- **`kit <détecteur> anuraset profile`** : `cli.anuraset_profile` → `read_strong_labels` ; `species_profile` ; avec `--audio` : `dominant_frequencies`, `suggest_species`.
- **`kit <détecteur> anuraset benchmark`** : `cli.anuraset_benchmark` → `read_strong_labels` ; `run_anuraset_benchmark` → `read_weak_labels` ; par espèce et encodeur : `_encoder_windows`, `window_labels`, `weak_only_files`, `species_rows`, `probe_table` ; `compare_encoders` ; `with_holm`. Puis `write_anuraset_report`.
- **`kit <détecteur> anuraset heads`** : `cli.anuraset_heads` → `read_strong_labels` ; `run_anuraset_heads` → `expand_methods` ; `read_weak_labels` ; `_encoder_windows` ; `regularization.domain_statistics` ; par espèce : `window_labels`, `species_rows`, puis par tête `regularizer_for`, `_inputs`, `heads/head.oof_scores`, `level_rows` ; `compare_to_reference` ; `window_comparisons` ; `selection_estimate` ; `_holm_by_level`. Puis `write_anuraset_heads_report`.
- **`kit <détecteur> anuraset campaign`** : `cli.anuraset_campaign` → `prepare` ; `read_strong_labels` ; `species_profile` ; `dominant_frequencies` ; `choose_species` ; `embedding/embed.select_recordings` ; `campaign_recordings` ; par encodeur `embed.embed_recordings` ; `run_anuraset_campaign` → `run_anuraset_benchmark`, `rank_encoders`, `run_anuraset_heads`, `rank_heads` ; `write_campaign_report` → `write_anuraset_report`, `write_anuraset_heads_report`.
- **Scripts d'`anuraset/`** : `anuraset/encodage/encoder.py` (`read_strong_labels`, `campaign_recordings`), `anuraset/calcul/bench.py` (`read_strong_labels`, `run_anuraset_heads`, `CAMPAIGN_HEADS`), `anuraset/calcul/global_bench.py`, `rassembler*.py`, `apparie.py` et `anuraset/benchmarks/2026-09-29_anuraset_birdmae_base/amorcage.py` (`average_precision`, `recall_at_precision`, `holm`, `bootstrap_p`, `to_recordings`, `window_labels`, `read_weak_labels`, `weak_only_files`, `_encoder_windows`, `species_rows`, `_inputs`, `_holm_by_level`) ; `documentation/tableau-de-bord/durees_chants.py` (`read_strong_labels`).

## `evaluate.py` : folds, métriques, intervalles

Des calculs sur des tableaux : ne lit ni la base ni les fichiers, n'écrit rien. C'est le fichier le plus appelé du dossier : presque tout ce qui évalue y passe. Tests : [`tests/evaluation/test_evaluate.py`](../../tests/evaluation/test_evaluate.py).

#### `grouped_folds(y, groups, n_splits=5, seed=0, assignment=None)` — [evaluate.py:31](evaluate.py#L31)
- Relecture du lot 9 (21/12/2026) (B22) : un seul groupe lève `single_group_error(groups)`, « au moins deux groupes … (un seul : <groupe>) », que `pipeline.explain` lit (aussi `fold_assignment`).

- Quand : au début de tout calcul hors-fold : 8 fonctions, `heads/head.oof_scores`, `combination/fusion.fusion_oof` et `fusion_model_oof`, `combination/stacking.build_level1` et `fusion_benchmark`, `heads/baselines.oof_template_scores`, `heads/detectors/base.evaluate_detector`, `heads/regularization/selection.usable_folds`.
- Reçoit : les labels, le groupe de chaque exemple (le point d'écoute, ou le site), le nombre de folds, et au besoin une affectation `{groupe: fold}`. Renvoie : une liste de couples `(indices d'entraînement, indices de test)`.
- Fait : 1. refuse l'absence de groupes ou un seul groupe (`ValueError`) ; 2. avec `n_splits="lomo"` et sans affectation, en calcule une par `lomo_assignment` ; 3. avec une affectation, les folds sont exactement ceux-là ; un groupe absent de l'affectation lève `ValueError` ; 4. sans affectation, `StratifiedGroupKFold` de scikit-learn, avec au plus autant de folds que de groupes.
- Pourquoi (docstring, DECISIONS n° 91) : un groupe n'est jamais des deux côtés d'un fold, et avec l'affectation tous les modèles d'un benchmark sont jugés sur exactement les mêmes folds.

#### `fold_assignment(groups, has_positive, n_splits=5, seed=0)` — [evaluate.py:86](evaluate.py#L86)
- Lot 9 de l'audit de portabilité (21/12/2026) (B22) : pas plus de folds que d'exemples de la classe la plus nombreuse (scikit-learn refusait sinon : petit détecteur, un seul point jugé par enregistrement) ; Blanci, aux classes de plus de 5 enregistrements, garde ses folds.

- Quand : une fois par commande d'évaluation, dans `inputs/dataset.benchmark_folds` (appelée par `folds_for`).
- Reçoit : une ligne par enregistrement annoté : son groupe (micro) et s'il contient A. blanci (0 ou 1), ou, à plusieurs cibles, la signature de ses cibles (entier > 0 par ensemble de cibles, `inputs/dataset.benchmark_folds`, B15 du lot 3a) : la stratification se fait alors sur ces classes. Renvoie : `{groupe: numéro de fold}`.
- Pourquoi (docstring, DECISIONS n° 91) : calculée sur les enregistrements, elle ne dépend ni de la grille ni des négatifs tirés pour chaque encodeur ; tous les modèles partagent donc ces folds.
- Positifs sur un seul point (groupe) : `ValueError` « positifs sur un seul point (<point>, parmi N points) : la validation croisée par point tient ce point à l'écart dans un fold, qui n'aurait alors aucun positif à apprendre », que `pipeline.explain` complète d'une consigne (annoter un autre point). Avant : une erreur de scikit-learn au milieu de l'apprentissage (audit de portabilité, B21 ; Kwata).
- `lomo_assignment(groups, y, seed=0)` ([evaluate.py:69](evaluate.py#L69)) : R77, un fold par micro qui a des positifs ; les micros sans positif sont répartis au hasard entre ces folds, à parts égales. Moins de deux micros positifs : `ValueError`. `LOMO` ([evaluate.py:66](evaluate.py#L66)) est le texte `"lomo"`, la valeur de `head.n_splits` qui le demande.

#### `average_precision(y, scores)` — [evaluate.py:127](evaluate.py#L127)

- Quand : partout où une AP est calculée : dans ce fichier (`evaluate`, `fold_mean_ap`, `bootstrap_ci`, `paired_bootstrap`), dans les benchmarks, dans le choix de C des têtes et des fusions (`heads/head.select_C`, `regularization.choose_fusion_C`, `selection_estimate`, `torch_training`), dans `combination/fusion.fit_fusion_model`, dans les scripts d'`anuraset/calcul/` ; 35 fonctions de tests.
- Renvoie : l'AP de scikit-learn, ou `nan` s'il n'y a qu'une classe.

#### `evaluate(scores, labels, groups, level, precisions=(0.1, 0.5), n_boot=1000, seed=0, how="max", folds=None, clusters=None, choose_on=None, min_likelihood_ratio=2.0, listened=None)` — [evaluate.py:567](evaluate.py#L567)

- Quand : pour produire la ligne de métriques d'un modèle : 12 fonctions, dans `service.py` (5 : `train_and_register`, `evaluate_holdout`, `evaluate_frozen`, `train_fusion`, `upstream_bench`), `combination/` (3), `benchmark.probe_table`, `head_benchmark.level_rows`, `heads/baselines.run_baselines`, `heads/detectors/base.evaluate_detector`.
- Reçoit : les scores, les labels, l'enregistrement de chaque fenêtre (`groups`), le niveau (`"window"` ou `"recording"`), les précisions plancher, le nombre de tirages avec remise, et au besoin le fold de test de chaque fenêtre (`folds`), son point (`clusters`), ou les scores hors-fold de l'entraînement `(scores, labels, enregistrements[, part écoutée])` sur lesquels choisir le seuil (`choose_on`, ramenés aux enregistrements au niveau enregistrement), et la part écoutée de l'enregistrement de chaque fenêtre (`listened`). Renvoie : un dictionnaire : `level`, `n_pos`, `n_neg`, `n_neg_partial` (négatifs écoutés en partie, écartés), `ap`, `ap_lo`, `ap_hi`, `n_units` (unités tirées), `n_boot_valid` (tirages où l'AP est définie), `recall_source` (`folds`, `training` ou `oracle`), et pour chaque précision `recall@p…`, ses bornes de Wilson, `threshold@p…` et `floor@p…` (plancher appliqué) ; avec `folds` ou `choose_on`, aussi `precision@p…` (précision obtenue) et `recall@p…_oracle`.
- Fait : 1. au niveau enregistrement, ramène d'abord les scores à un score par enregistrement (`to_recordings`), sans les négatifs écoutés à moins de 95 % (`listened`, S4) ; 2. AP et son intervalle par tirage avec remise (`bootstrap_interval`) ; l'unité tirée est l'enregistrement, ou le point si `clusters` est donné ; 3. avec `folds`, ajoute `ap_fold_mean` et `n_folds_ap` ; 4. pour chaque précision, le plancher est relevé par la part de positifs des scores jugés (`effective_floor`) ; le rappel est lu au seuil choisi sur les autres folds (`folds`, `cross_fitted_recall`), sinon sur l'entraînement (`choose_on`), sinon sur ces mêmes scores (`recall_source = "oracle"`) ; le rappel au seuil choisi sur les scores jugés est gardé sous `recall@p…_oracle` ; 5. intervalle de Wilson du rappel, compté en positifs retrouvés.
- Pourquoi (docstring, DECISIONS n° 139, 140 ; S2, S3 de l'audit de portabilité) : les enregistrements d'un même micro partagent fond et faune, les tirer un à un rend l'intervalle trop étroit ; un seuil choisi et jugé sur les mêmes scores connaît les labels qu'il mesure, son rappel est optimiste ; à 66 % de positifs (Rain), un score au hasard tenait les précisions 0,1 et 0,5 en signalant tout (rappel 1).
- `to_recordings(scores, labels, recordings, how="max", listened=None)` ([evaluate.py:489](evaluate.py#L489)) : un score par enregistrement (le maximum de ses fenêtres, ou avec `how="top3"` la moyenne des trois meilleures) et un label (positif si une fenêtre l'est). Avec `listened`, les négatifs écoutés à moins de `MIN_LISTENED` = 0,95 ([evaluate.py:465](evaluate.py#L465)) sont retirés (`partial_negatives`, [evaluate.py:468](evaluate.py#L468)) : leur score serait le maximum des seules fenêtres écoutées (30 s sur 2 min pour la strate aléatoire de Blanci) quand le détecteur en service lit tout l'enregistrement ; ils paraîtraient trop calmes (AP 0,94 au lieu de 0,57 dans l'essai de l'audit, S4 ; option retenue par Léonard le 11/12). Les positifs restent tous : étiquette sûre, score prudent. Le niveau fenêtre ne change pas. `listened_of(data)` ([evaluate.py:483](evaluate.py#L483)) lit la colonne `listened` d'un jeu ou d'un tableau hors-fold, None sans elle ; c'est ainsi que les appelants la passent : `service` (entraînement, sites tenus à l'écart, jeu gelé, fusion, seuillage en amont), `benchmark`, `head_benchmark` (tableau, comparaisons, sélection R74, diagnostic du fond, courbe d'annotation), `combination/stacking`, `combination/ensemble.concat_benchmark`, `heads/baselines`, `heads/detectors/base`. Appelée aussi par `service.train_fusion`, `service._recording_pair`, `combination/stacking.fusion_benchmark`, `benchmark.compare_encoders`, `head_benchmark._pair` et `_ap`, `regularization.selection_estimate`, `anuraset/calcul/global_bench.py`.
- `cluster_units(units, recordings, clusters)` ([evaluate.py:451](evaluate.py#L451)) : le micro de chaque enregistrement quand `clusters` est donné, sinon les enregistrements eux-mêmes ; c'est l'unité du tirage avec remise.

#### `effective_floor(min_precision, prevalence, min_likelihood_ratio=2.0)` — [evaluate.py:540](evaluate.py#L540)

- Quand : dans `evaluate`, `full_benchmark.run_full_benchmark` et `service.evaluate_holdout` (rappel par strate).
- Renvoie : le plancher relevé par `heads/regularization.floor_at_prevalence` : max(p, Lπ / (Lπ + 1 − π)) avec L = 2, soit 2π / (π + 1) ; inchangé si p ou π n'est pas dans ]0, 1[.
- Pourquoi (S2 de l'audit de portabilité, option retenue par Léonard le 11/12) : un plancher sous la part de positifs se tient en signalant tout. Avec L = 2, une détection doit au moins doubler la cote d'avant écoute. Rain (π = 0,66) : 0,79 ; Gunshot (π ≈ 0,09) : 0,17 au lieu de 0,1 ; Blanci (π ≈ 0,02) : inchangé.
- Lot 10 de l'audit de portabilité (21/12/2026) (reste de S2) : L n'est plus fixé à 2 dans les rapports ; chaque appelant passe `likelihood_ratio_of(cfg)`, le `decision.min_likelihood_ratio` du détecteur (2 par défaut), le même que pour le seuil déployé.

#### `likelihood_ratio_of(cfg)` — [evaluate.py:556](evaluate.py#L556)

- Lot 10 de l'audit de portabilité (21/12/2026) (reste de S2 du lot 2) : nouvelle fonction ; avant, le plancher des rapports prenait L = 2 quel que soit le détecteur.
- Quand : partout où un rapport écrit `floor@p…` : `evaluate` par ses appelants (`service` : `train_and_register`, `evaluate_holdout`, `evaluate_frozen`, `train_fusion`, `upstream_bench`…), `benchmark`, `full_benchmark`, `head_benchmark`, `anuraset`, `heads/baselines.run_baselines`, `heads/detectors/base.evaluate_detector`, `combination/ensemble` et `combination/stacking`.
- Reçoit : la configuration du détecteur. Renvoie : `decision.min_likelihood_ratio` en flottant, ou `heads/regularization/decision.MIN_LIKELIHOOD_RATIO` (2) s'il est absent ou vide.
- Pourquoi : un détecteur qui règle son seuil déployé à L = 9 lisait dans ses rapports un rappel au plancher de L = 2, plus bas que celui du seuil réellement posé (test : `test_S2_report_floor_reads_the_detector_likelihood_ratio`).

#### `recall_columns(source)` — [evaluate.py:524](evaluate.py#L524)

- Quand : partout où un rapport liste les rappels : `benchmark.report_columns`, `combination/ensemble.run_ensemble`.
- Reçoit : une configuration (`benchmark.precisions`), une liste de précisions ou un tableau (ses colonnes `recall@p…`). Renvoie : `recall@p…` et `floor@p…` de chaque précision, dans l'ordre.
- Pourquoi (B31 de l'audit de portabilité) : `recall@p0.1` et `recall@p0.5` étaient écrits en dur ; un détecteur à d'autres précisions perdait ses colonnes, et `ensemble` levait `KeyError`.

#### `recall_at_precision(y, scores, min_precision)` — [evaluate.py:151](evaluate.py#L151)

- Quand : pour fixer le seuil d'une tête ou d'une fusion ([`service.train_and_register`](../service.py#L402), [`service.train_fusion`](../service.py#L2698), [`service.evaluate_holdout`](../service.py#L2195)), et dans `evaluate`, `cross_fitted_recall`, `full_benchmark.run_full_benchmark`, des scripts d'`anuraset/`.
- Renvoie : `(rappel, seuil)` : le plus grand rappel parmi les seuils qui gardent la précision au-dessus du plancher. `(nan, nan)` sans positif ; `(0, +inf)` si aucun seuil n'atteint le plancher.
- Détail (docstring) : à rappel égal, le seuil le plus élevé est retenu : même rappel, moins de candidats à vérifier.

#### `cross_fitted_recall(y, scores, folds, min_precision)` — [evaluate.py:172](evaluate.py#L172)

- Quand : dans `evaluate` (avec `folds`), `full_benchmark.run_full_benchmark`, `service.evaluate_holdout` (seuils de chaque fold, appliqués aux strates), et `heads/regularization/selection.cross_fitted_threshold` (appelée par `service.train_and_register`).
- Fait : pour chaque fold, choisit le seuil sur les scores des autres folds, puis l'applique à ce fold. Les fenêtres sans fold (`-1`) sont ignorées.
- Renvoie : `recall`, `k` (positifs retrouvés), `n_pos`, `precision` obtenue, `thresholds` (un seuil par fold) et `decided` (chaque exemple au-dessus du seuil de son fold).
- Pourquoi (docstring, R74, DECISIONS n° 140) : c'est ce que le seuil fera sur des micros qu'il n'a pas vus.

#### `fold_mean_ap(y, scores, folds)` — [evaluate.py:134](evaluate.py#L134)

- Quand : dans `evaluate` et `full_benchmark.run_full_benchmark`.
- Renvoie : `(moyenne des AP de chaque fold, nombre de folds comptés)` ; un fold sans les deux classes n'est pas compté.
- Pourquoi (docstring, DECISIONS n° 133, 135) : l'AP « poolée » met bout à bout les scores de modèles différents, un par fold ; s'ils n'ont pas retenu les mêmes réglages, leurs scores ne sont pas sur la même échelle et le classement commun se dégrade. L'AP par fold ne compare jamais deux modèles ; plus bruitée, elle se lit à côté de l'AP poolée, pas à sa place.

#### `bootstrap_interval(y, scores, units, metric=average_precision, n_boot=1000, seed=0, alpha=0.05)` — [evaluate.py:236](evaluate.py#L236)

- Quand : dans `evaluate` et `full_benchmark.run_full_benchmark`.
- Fait : tire `n_boot` fois, avec remise, autant d'unités entières qu'il y en a (enregistrements ou points), recalcule la métrique, et rend les quantiles 2,5 % et 97,5 % ; les tirages où la métrique est indéfinie sont écartés.
- Renvoie : `{lo, hi, n_units, n_valid}` : les bornes, le nombre d'unités tirées et de tirages gardés, que les rapports affichent (S101 de l'audit de portabilité : un intervalle sur deux points, tiré dans 9 tirages valides sur 1 000, s'affichait comme les autres).
- `bootstrap_ci(...)` ([evaluate.py:265](evaluate.py#L265)) : les seules bornes `(lo, hi)`, pour les appelants d'avant.
- `interval_note(n_units, n_valid, n_boot, unit="points")` ([evaluate.py:279](evaluate.py#L279)) : la phrase des rapports : unités tirées, tirages écartés, « intervalle non interprétable » sous `MIN_UNITS` = 5 unités ([evaluate.py:226](evaluate.py#L226)). Appelée par `benchmark.report_notes` et `cli.evaluate`.
- `_unit_index(units)` ([evaluate.py:216](evaluate.py#L216)) : la liste des lignes de chaque unité, calculée une fois.

#### `paired_bootstrap(y, scores_a, scores_b, units, metric=average_precision, n_boot=1000, seed=0, alpha=0.05)` — [evaluate.py:290](evaluate.py#L290)

- Quand : pour dire si un modèle A fait mieux qu'un modèle B sur les mêmes exemples : `service.train_fusion`, `service.upstream_bench`, `combination/ensemble.run_ensemble`, `combination/stacking.fusion_benchmark`, `benchmark.compare_encoders`, `full_benchmark.run_full_benchmark`, `head_benchmark.compare_to_reference` et `background_diagnostic`, `anuraset.window_comparisons`.
- Renvoie : `diff` (métrique de A moins métrique de B), `lo`, `hi` (intervalle de la différence sur les mêmes tirages), `significant` (l'intervalle exclut zéro), `p`, `n_valid` (tirages où la métrique est définie, ≤ `n_boot` ; 0 si aucun, avec `p` NaN), `n_units` (unités tirées). Sous `MIN_PAIRED_UNITS` = 6 unités ([evaluate.py:233](evaluate.py#L233)), l'intervalle est gardé, descriptif, mais `significant` est faux et `p` NaN : par micros entiers, il exclut zéro dès que les quelques micros ont le même signe, une fois sur deux à 2 micros sans écart réel (X9, relecture du lot N-bancs ; avant, sous 2 unités seulement, S101). `n_valid` arrive dans chaque tableau de comparaisons qui étale ce dictionnaire (`_comparaisons.csv` du benchmark des têtes, fusion, benchmark complet).
- Détail (docstring) : la p-valeur n'est jamais nulle, sa plus petite valeur est 2/(n + 1) sur n tirages valides ; avec la correction de Holm sur M comparaisons, il faut donc au strict minimum 2M/α tirages pour qu'une différence puisse rester significative, et à ce minimum un seul tirage contraire ou indéfini la fait perdre (config/default.yaml conseille ≈ 10 × 2M/α).
- `few_units_note(comparisons)` ([evaluate.py:377](evaluate.py#L377)) : la phrase des rapports quand aucun écart d'un tableau n'est jugé faute d'unités (« Écarts appariés non jugés : 3 unités tirées… »), None sinon. Appelée par `holm_reach` et `cli.upstream_bench_command` ; `cli.fusion` écrit de même le nombre de micros et « non jugé ».
- `bootstrap_p(diffs)` ([evaluate.py:345](evaluate.py#L345)) : la p-valeur bilatérale, `2 × (min(nombre de Δ ≤ 0, nombre de Δ ≥ 0) + 1) / (n + 1)`, plafonnée à 1. Appelée aussi par `anuraset/calcul/apparie.py`.

#### `with_holm(comparisons, alpha=0.05)` — [evaluate.py:367](evaluate.py#L367)

- Quand : à la fin de tout tableau de comparaisons : `benchmark.compare_encoders`, `full_benchmark.run_full_benchmark`, `head_benchmark.compare_to_reference`, `anuraset._holm_by_level` et `run_anuraset_benchmark`.
- Fait : ajoute `p_holm` et `significant_holm` au tableau (colonne `p`) ; la colonne `significant`, calculée comparaison par comparaison, reste pour mémoire.
- Pourquoi (docstring, DECISIONS n° 139) : vingt têtes comparées à 5 % donnent une « victoire » par hasard.
- `holm(p_values)` ([evaluate.py:353](evaluate.py#L353)) : les p-valeurs ajustées de Holm ; les valeurs manquantes restent manquantes et ne comptent pas dans la famille. Appelée aussi par deux scripts d'`anuraset/calcul/`.

#### `holm_reach(comparisons, n_boot, alpha=0.05)` — [evaluate.py:391](evaluate.py#L391)

- Quand : sous tout tableau de comparaisons : `benchmark.report_notes`, `pipeline.head_benchmark_report`, `anuraset.write_campaign_report`, et `cli._warn_holm` (benchmark des encodeurs, commandes AnuraSet).
- Renvoie : `None` sans comparaison ; `few_units_note` et faux quand aucune n'a de p, faute d'unités ; sinon `(texte, atteignable)` : la plus petite p atteignable, 2/(n + 1), n étant les tirages valides de la comparaison qui en a le plus, face au seuil α/M de Holm sur M comparaisons ; si elle ne passe pas, le texte dit qu'aucune comparaison ne peut être significative et donne `benchmark.n_boot` ≥ ⌈2M/α⌉ (dix fois plus pour de la marge). Si elle passe mais que d'autres comparaisons ont trop peu de tirages valides pour être un jour significatives, le texte les compte.
- Niveaux : avec une colonne `level` (têtes AnuraSet, où `anuraset._holm_by_level` corrige fenêtres et enregistrements à part), M et la portée se calculent niveau par niveau (`_holm_reach_family`), le texte nomme chaque niveau, et `atteignable` est vrai si un niveau l'est. Un niveau sans aucune p chiffrée est nommé aussi : trop peu d'unités (`few_units_note`), ou métrique indéfinie, par exemple l'AP par enregistrement d'une espèce présente partout. Un niveau hors de portée à côté d'un niveau atteignable se lit donc dans le texte, pas dans le booléen ; `cli._warn_holm` lit les deux et prévient aussi dans ce cas (25/12/2026).
- Pourquoi (S1 de l'audit de portabilité) : la campagne AnuraSet, 39 comparaisons à 1 000 tirages, ne pouvait conclure à aucune différence et le rapport la lisait comme une égalité ; `anuraset/anuraset.yaml` passe à 20 000 tirages.

#### `wilson_interval(k, n, z=1.96)` — [evaluate.py:205](evaluate.py#L205)

- Quand : pour l'intervalle d'une proportion : `evaluate`, `recall_by_group`, `full_benchmark.run_full_benchmark`, [`service.estimate_prevalence`](../service.py#L762), `heads/signal_processing.gate_sweep`, `results/activity.py`.
- Renvoie : les bornes de l'intervalle de Wilson de `k/n` ; `(nan, nan)` si `n` vaut 0.

#### `recall_by_group(scores, labels, strata, threshold)` — [evaluate.py:691](evaluate.py#L691)

- Quand : dans [`service.evaluate_holdout`](../service.py#L2195) et [`service.evaluate_frozen`](../service.py#L2552), par qualité du chant (A, B, C) et par site. `threshold` : un seuil, ou un seuil par exemple (celui de son fold, en validation croisée).
- Renvoie : un tableau par strate : nombre de positifs, rappel au seuil, intervalle de Wilson. Les négatifs sont ignorés ; une strate non renseignée apparaît comme `?`.

#### `false_alarms_per_hour(scores, labels, threshold, audio_hours)` — [evaluate.py:720](evaluate.py#L720)

- Quand : dans [`service.evaluate_frozen`](../service.py#L2552) seulement.
- Renvoie : le nombre de négatifs au-dessus du seuil par heure d'audio ; `nan` si la durée est nulle.
- Pourquoi (docstring) : n'a de sens que sur des enregistrements écoutés en entier (jeu gelé) ; sur des négatifs tirés, le dénominateur ne représente pas l'audio réel.

## `oof.py` : le stock des scores hors-fold

Chaque benchmark range ses scores dans `paths.reports/oof/<source>-<empreinte>.parquet`, une ligne par fenêtre évaluée. Lit et écrit ces fichiers ; lit la base pour l'empreinte des labels. Utilisé par tous les benchmarks, par `kit <détecteur> sources`, `kit <détecteur> ensemble` et `kit <détecteur> benchmark-all`. Tests : dans [`tests/evaluation/test_benchmark.py`](../../tests/evaluation/test_benchmark.py).

Colonnes (`OOF_COLUMNS`, [oof.py:34](oof.py#L34)) : `source`, `kind`, `window_id`, `recording_id`, `offset_s`, `dur_s`, `point`, `site`, `y`, `score`, `fold`, `fingerprint` (colonne `presumed` retirée au n° 231). Sortes de sources (`KINDS`, [oof.py:53](oof.py#L53)) : `encoder_head`, `baseline`, `fusion`, `ensemble`, `detector`.

#### `labels_fingerprint(con, cfg)` — [oof.py:56](oof.py#L56)

- Quand : une fois par benchmark, avant d'enregistrer ses scores : `benchmark.benchmark_encoder`, `head_benchmark.run_head_benchmark`, `full_benchmark.run_full_benchmark`, `combination/ensemble.py` (2), `combination/stacking.fusion_benchmark`, `heads/baselines.run_baselines`, `heads/detectors/base.evaluate_detector`.
- Renvoie : 12 caractères hexadécimaux, le début du SHA-256 de ce qui définit un benchmark : les labels courants, les jeux gelés, `"negatives": "annotated"`, `head.n_splits`, `head.seed`. Depuis le n° 231, les réglages d'appariement et `negatives_per_positive` n'y sont plus : les scores d'avant, avec négatifs présumés, gardent une autre empreinte.
- Pourquoi (docstring du fichier) : deux sources d'empreintes différentes n'ont pas vu les mêmes données ; le benchmark complet le signale au lieu de les comparer en silence. L'empreinte change dès qu'un label est ajouté.

#### `oof_frame(source, kind, data, scores, assignment, fingerprint, dur_s=None, target=None)` — [oof.py:85](oof.py#L85)

- Quand : juste avant `save_oof`, par les mêmes appelants.
- Reçoit : le nom de la source (`<stock>/<tête>`, `baseline/…`, `<stock>/fusion:…`, `ensemble:…`), sa sorte, le tableau des fenêtres évaluées, leurs scores, l'affectation des points aux folds, l'empreinte. Renvoie : le tableau au format du stock.
- Détail : une sorte hors de `KINDS` ou un nombre de scores différent du nombre de fenêtres lève `ValueError` ; sans affectation, le fold vaut −1. Si le jeu a la colonne `listened` (part écoutée de l'enregistrement, `dataset.training_set`), elle est rangée aussi : colonne facultative (`OPTIONAL_COLUMNS`, [oof.py:52](oof.py#L52)), que `save_oof` écrit quand elle est là ; les sources rangées avant ne l'ont pas et gardent tous leurs enregistrements.
- Plusieurs cibles (S34, S39 de l'audit de portabilité, lot 3b) : `target` range la cible dont `y` est la vérité dans la colonne facultative `target` (`OPTIONAL_COLUMNS`), à plusieurs cibles seulement. `source_targets(table)` ([oof.py:134](oof.py#L134)) rend la cible de chaque source (la colonne, sinon le suffixe `:<code>` du nom ; None : jugée sur la réunion des cibles) ; `same_target(table)` ([oof.py:159](oof.py#L159)) lève si des sources n'ont pas de cible connue ou en ont plusieurs. Une seule cible : rien ne change.

#### `save_oof(cfg, frame)` — [oof.py:186](oof.py#L186)

- Écrit, en le remplaçant, le fichier d'une seule source ; plusieurs sources dans le tableau lèvent `ValueError`.
- `source_path(cfg, source)` ([oof.py:77](oof.py#L77)) : le nom du fichier : le nom de la source, les caractères interdits remplacés par `_`, suivi de 6 caractères de l'empreinte du nom exact, pour que deux sources ne tombent jamais sur le même fichier.

#### `load_oof(cfg, sources=None)` — [oof.py:200](oof.py#L200)

- Quand : [`combination/ensemble.recording_table`](../combination/ensemble.py#L56), `full_benchmark.run_full_benchmark`, `list_sources`.
- Renvoie : le tableau de toutes les sources enregistrées, ou de celles demandées ; une source demandée sans fichier lève `ValueError`.
- Détail : sans liste, les fichiers d'une sorte qui n'est plus dans `KINDS` sont ignorés, avec un message une seule fois par processus (`_IGNORED`, [oof.py:197](oof.py#L197)) ; d'après la docstring, ce sont d'anciennes sources `external/…` qu'aucune commande ne sait relancer.

#### `list_sources(cfg)` — [oof.py:225](oof.py#L225)

- Quand : c'est la commande `kit <détecteur> sources` ([`cli.sources`](../cli.py#L2593)).
- Renvoie : une ligne par source : sorte, nombre de fenêtres, d'enregistrements, de positifs, empreinte.

#### `recording_scores(table, drop_partial=True)` — [oof.py:245](oof.py#L245)

- Quand : `combination/ensemble.recording_table` et `full_benchmark.run_full_benchmark`.
- Renvoie : par source et par enregistrement : le score maximal de ses fenêtres, son label, son point d'écoute, son fold (−1 s'il n'en a pas) et sa part écoutée (`listened`, NaN pour une source rangée avant S4). `drop_partial` : les négatifs écoutés à moins de 95 % sont retirés, comme dans `evaluate.to_recordings` ; `run_full_benchmark` les compte (`n_neg_partial`) par différence avec `drop_partial=False`.
- Pourquoi (docstring du fichier) : une fenêtre de 3 s et une de 5 s ne se comparent pas, deux scores maximaux par enregistrement si.

## `benchmark.py` : le benchmark des encodeurs

Compare des encodeurs avec les mêmes labels, les mêmes folds et quatre têtes légères appelées sondes (`PROBES`, [benchmark.py:55](benchmark.py#L55)) : `knn`, `simple_prototype`, `prototype`, `logistic` ; plus `attentive` si des jetons existent. Lit : la base, les stocks d'embeddings, le stock de jetons. Écrit : les scores hors-fold de chaque sonde (`oof/`), et les rapports `benchmark.csv`, `benchmark_comparaisons.csv`, `benchmark.md` sous `paths.reports`. Tests : [`tests/evaluation/test_benchmark.py`](../../tests/evaluation/test_benchmark.py).

#### `run_benchmark(con, encoder_ids, store_root, cfg, filters=None, target=None)` — [benchmark.py:232](benchmark.py#L232)

- Quand : c'est la commande `kit <détecteur> benchmark` ([`cli.benchmark`](../cli.py#L1723)).
- Renvoie : `(tableau par encodeur, sonde et niveau, trié par AP décroissante ; comparaisons appariées entre encodeurs)`.
- Plusieurs cibles (S43, lot 3b) : une cible à la fois (`target`, obligatoire à plusieurs cibles), passée à `benchmark_encoder` ; la commande `benchmark` passe chaque cible sans `--cible` et écrit `benchmark_<cible>`.

#### `benchmark_encoder(con, encoder_id, store_root, cfg, filters=None, target=None)` — [benchmark.py:145](benchmark.py#L145)

- Quand : une fois par encodeur dans `run_benchmark`.
- Renvoie : `(tableau, scores hors-fold de la sonde logistique, labels, enregistrements)` ; les trois derniers servent aux comparaisons entre encodeurs.
- Fait : 1. charge les fenêtres étiquetées (écoutées seulement, n° 231) et leurs embeddings, jeu gelé exclu ; une seule classe lève `ValueError` ; 2. `probe_table` avec les folds communs, les jetons s'il y en a, et le micro comme unité du tirage avec remise ; 3. range les scores hors-fold de chaque sonde sous `<stock>/<sonde>` ; 4. ajoute au tableau la dimension, la durée de fenêtre, `knn_top1`, le débit du dernier passage d'`embed` (`last_run`) et le nombre de micros.
- Plusieurs cibles (S43, lot 3b) : `dataset.select_target` garde les fenêtres qui jugent la cible, `y` le sien (avant : la réunion des cibles, portée par la cible fréquente) ; colonne `target` et sources `<stock>/<sonde>:<cible>`.

#### `probe_table(X, y, groups, recordings, n_splits=5, C_grid=None, precisions=(0.1, 0.5), n_boot=1000, seed=0, tokens=None, gated=None, assignment=None, calibration=None, clusters=None, listened=None, min_likelihood_ratio=2.0)` — [benchmark.py:80](benchmark.py#L80)

- Quand : `benchmark_encoder` et [`anuraset.run_anuraset_benchmark`](anuraset.py#L555).
- Renvoie : `(une ligne par sonde et par niveau, les scores hors-fold de chaque sonde)`.
- Détail : avec une recalibration par fold (`benchmark.fold_calibration`), ajoute `ap_raw`, l'AP poolée des scores d'avant recalibration (DECISIONS n° 133, 135).
- `listened` : part écoutée de l'enregistrement de chaque fenêtre ; au niveau enregistrement, les négatifs écoutés à moins de 95 % ne sont pas jugés (S4). `min_likelihood_ratio` : de combien signaler doit multiplier les chances qu'il y ait un chant ; relève le plancher de précision quand les positifs sont nombreux (`effective_floor`, S2).

#### `compare_encoders(per_encoder, cfg, clusters=None)` — [benchmark.py:253](benchmark.py#L253)

- Quand : `run_benchmark` et `anuraset.run_anuraset_benchmark`.
- Fait : pour chaque paire d'encodeurs, comparaison appariée par tirage avec remise de la sonde logistique sur leurs enregistrements communs, en tirant des micros entiers si `clusters` est donné ; p-valeurs corrigées de Holm sur toutes les paires.
- Pourquoi (docstring) : le niveau enregistrement est le seul comparable, deux encodeurs de fenêtres différentes n'ayant pas la même grille.

#### `knn_top1(X, y, recordings, chunk_rows=4096)` — [benchmark.py:59](benchmark.py#L59)

- Renvoie : la part des positifs dont le plus proche voisin (cosinus) est lui aussi positif ; `nan` sans positif.
- Détail (docstring) : les fenêtres du même enregistrement sont exclues du voisinage ; voisines dans le temps, elles partagent le fond sonore et donneraient un score de fuite.

#### `write_report(results, comparisons, reports_dir, stem="benchmark", n_boot=None)` — [benchmark.py:396](benchmark.py#L396)

- Quand : à la fin de `kit <détecteur> benchmark`.
- Écrit : `<stem>.csv` (complet), `<stem>_comparaisons.csv`, `<stem>.md` (colonnes de `REPORT_COLUMNS`, [benchmark.py:307](benchmark.py#L307), où `RECALLS` = `recall@p…` est remplacé par les rappels et planchers du tableau), suivi des lignes de `report_notes`. Renvoie les trois chemins.
- `report_columns(columns, table)` ([benchmark.py:345](benchmark.py#L345)) : les colonnes à montrer, `RECALLS` remplacé par `recall_columns(table)` ; les absentes du tableau sont sautées. Appelée par tous les rapports markdown de benchmark : `cli` (`fusion-bench`, `benchmark-all`), `pipeline.head_benchmark_report`, `heads/baselines.write_baseline_report`, `anuraset.py` (3).
- `report_notes(table, comparisons, n_boot)` ([benchmark.py:354](benchmark.py#L354)) : les lignes sous le tableau : unités tirées et intervalles non interprétables (S101), planchers relevés par la part de positifs (S2), lignes au seuil oracle (S3), portée de Holm (`holm_reach`, S1).

#### `to_markdown(df, floatfmt="{:.3f}")` — [benchmark.py:328](benchmark.py#L328)

- Quand : pour tous les rapports markdown du projet : 6 commandes de `cli.py` (`heads`, `heads_curve`, `upstream_bench_command`, `fusion_bench`, `ensemble`, `benchmark_all`), `anuraset.py` (3), `write_report`, `throughput.write_throughput_report`, `heads/baselines.write_baseline_report`.
- Renvoie : un tableau markdown ; les nombres à virgule sont mis au format donné, une valeur manquante devient `—`, un tableau vide `_(vide)_`.
- Pourquoi (docstring) : `pandas.to_markdown` exige le paquet `tabulate`.

## `head_benchmark.py` : le benchmark des têtes

Compare toutes les têtes sur les embeddings d'un même encodeur. Lit : la base, le stock d'embeddings, le stock de jetons. Écrit : les scores hors-fold de chaque tête (`oof/`) ; les rapports sont écrits par `cli.heads` et `cli.heads_curve`. Tests : [`tests/evaluation/test_head_benchmark.py`](../../tests/evaluation/test_head_benchmark.py).

#### `run_head_benchmark(con, cfg, encoder_id, methods=None, filters=None, target=None)` — [head_benchmark.py:302](head_benchmark.py#L302)
- Relecture du lot 9 (21/12/2026) (B22) : sur un détecteur à un seul point (`intra_point_note`), une tête à R19, R20, R21 ou R37 ajoute aux `notes` « R19, R20 sans objet ici… » (`intra_point_domain_note`, `DOMAIN_REGULARIZATIONS`) : le « micro » de ces réglages y est l'enregistrement, ils effacent l'écart qui porte le signal (sonde : logistic AP 1,0, +R19 et +R20 0,5).

- Quand : c'est la commande `kit <détecteur> heads` ([`cli.heads`](../cli.py#L1494)).
- Renvoie : un dictionnaire : `table` (une ligne par tête et par niveau), `comparisons` (chaque tête contre la référence `head.reference`, `logistic` par défaut), `selection`, `by_positive`, `background`, `scores`, `n_mics`.
- Fait : 1. `benchmark_data` ; 2. liste des têtes : celles demandées (`expand_methods`), sinon toutes (`head_methods`) ; 3. `regularization_context` ; 4. pour chaque tête : `regularizer_for` sépare le nom de la tête et ses régularisations, `_inputs` choisit l'entrée (embedding ou jetons), `oof_scores` donne les scores hors-fold sur les folds communs, rangés sous `<stock>/<tête>`, puis `level_rows` ; 5. comparaisons à la référence ; 6. `selection_estimate` (R74, R80) : la tête gagnante doit-elle sa place à la chance ; 7. AP par type de positif ; 8. diagnostic du fond capté.
- Plusieurs cibles (S43, lot 3b) : une cible (`labels.resolve_target`, obligatoire à plusieurs cibles), ses positifs contre tout le reste ; colonne `target`, sources `<stock>/<tête>:<cible>`, `out["target"]`. `pipeline.head_benchmark_report` écrit `tetes_<stock>_<cible>` ; l'étape `tetes` et `heads` sans `--cible` passent chaque cible.
- Lot 11a de l'audit de portabilité (21/12/2026) (F5) : sans jetons alors qu'une partie des fenêtres en a, la note `tokens_note` est ajoutée aux notes du benchmark ; `benchmark_encoder` l'affiche aussi. `is_token_method(spec)` ; le refus de `_inputs` rappelle `--upstream` (B7).
- X1, X4 du troisième tour de l'audit de portabilité : avant la première tête, `check_head(spec, tokens)` ([head_benchmark.py:229](head_benchmark.py#L229)) passe chaque tête demandée à `validate` et refuse une tête à jetons (`is_token_method`, cascade comprise) sans jetons, avec `TOKENS_HINT` ; avant, `proto_probe+R18` (R19, R21) plantait dans l'ACP ou le centrage et `cascade` sans jetons s'arrêtait sur « tokens=… », une fois les têtes précédentes calculées et perdues.

#### `benchmark_data(con, cfg, encoder_id, filters=None, target=None)` — [head_benchmark.py:268](head_benchmark.py#L268)

- Quand : `run_head_benchmark`, `annotation_curve`, [`combination/ensemble.concat_training_set`](../combination/ensemble.py#L184).
- Renvoie : `(fenêtres évaluées, embeddings, jetons ou None)` : les mêmes fenêtres que le benchmark des encodeurs ; une seule classe lève `ValueError` (`inputs/dataset.single_class_error` : sans négatif écouté, le message dit quoi faire ; de même dans `benchmark.benchmark_encoder` et `service.train_and_register`).
- `load_tokens(con, cfg, encoder_id, window_ids)` ([head_benchmark.py:252](head_benchmark.py#L252)) : les jetons de ces fenêtres, relus du stock de jetons, et remis en grille temps × fréquence si l'entrée de l'encodeur dans la configuration a un réglage `token_grid`.
- `target` (S43, lot 3b) : `dataset.select_target` ; « une seule classe » nomme la cible à plusieurs cibles. Sans `target` : toutes les fenêtres, `y` = une cible ou non.

#### `head_methods(tokens, variants=None)` — [head_benchmark.py:151](head_benchmark.py#L151)

- Renvoie : la liste des têtes par défaut, inchangée par le registre (lot 2-D) : celles de `heads/head.METHODS` (les 14 têtes d'avant le template) qui ne demandent pas de jetons, sans les têtes qui demandent torch (`registre.TORCH_METHODS` : `gated`, `dann`) s'il n'est pas installé (`registre.available`), avec `knn:k=3` et `knn:k=5` juste après `knn` (`NEIGHBOR_DEFAULTS`) ; avec des jetons, `logistic:<pooling>` pour chaque pooling possible et les têtes de `TOKEN_METHODS` ([head_benchmark.py:123](head_benchmark.py#L123), dérivé du registre : `attentive`, `proto_probe`, `cascade`), elles aussi retirées sans torch (avant le registre, elles restaient et plantaient à l'entraînement) ; puis les variantes de `regularization.variants`. Les têtes classiques n'y sont jamais : elles s'ajoutent par `--methods classiques` (Holm : `benchmark.n_boot` ≥ 2M/α au strict minimum, ≈ 10 × 2M/α conseillé).

#### `method_groups()` — [head_benchmark.py:166](head_benchmark.py#L166)

- Renvoie : `{groupe: têtes}` : `losses` (logistique + `loss:<nom>`), `neighbors` (`NEIGHBORS`), `classiques` (logistique de référence + `registre.CLASSIC_METHODS` : `logistic_l1`, `logistic_elasticnet`, `svm_linear`, `ridge`, `lda`, `qda`, `gaussian_nb`, `nearest_centroid`, `mlp`, `svm_rbf`, `decision_tree`, `random_forest`, `extra_trees`, `gradient_boosting`, `adaboost`), `toutes` (tout le registre sans les têtes à jetons, sans les têtes torch si torch manque). Ajoutée au lot 2-D ; le lot 3 peut en tirer l'aide de `--methods`.

#### `expand_methods(methods)` — [head_benchmark.py:178](head_benchmark.py#L178)

- Quand : `run_head_benchmark`, `annotation_curve`, `anuraset.run_anuraset_heads`, `pipeline.unknown_heads` (contrôle de `pipeline.heads` avant la chaîne).
- Fait : remplace chaque nom de groupe de `method_groups` par ses têtes, sans doublon, dans l'ordre ; `None` reste `None`.
- Détail (docstring) : un groupe demande `benchmark.n_boot` ≥ 2M/α au strict minimum (Holm sur M comparaisons) ; à 1 000 tirages et M = 25 (`toutes`), la meilleure tête ne passe qu'avec zéro tirage contraire ou indéfini, plus aucune dès M = 26 ; viser ≈ 10 × 2M/α (10 000 pour `toutes`, valeur des detecteur.yaml du template).

#### `regularization_context(con, cfg, encoder_id, data, specs, filters=None)` — [head_benchmark.py:197](head_benchmark.py#L197)

- Quand : `run_head_benchmark` et `annotation_curve`.
- Renvoie : un `regularization.Context` : le groupe de chaque fenêtre (`regularization.by`, le point d'écoute par défaut), les négatifs « durs » de R15 (`hard` : négatifs nommés, de classe autre que « fond », face au fond écouté ; avant le n° 231, les annotés face aux présumés), la classe de chaque fenêtre (`window_classes`) ; et seulement si une tête de la liste le demande, les statistiques du stock par groupe (`store_domain_statistics`) et un réservoir de fenêtres non annotées (`sample_pool`, 20 000 par défaut, réglage `regularization.R81.pool`).

#### `level_rows(oof, y, recordings, cfg, labels, clusters=None, listened=None)` — [head_benchmark.py:433](head_benchmark.py#L433)

- Quand : `run_head_benchmark` et `anuraset.run_anuraset_heads`.
- Renvoie : deux lignes de métriques (fenêtres, enregistrements) pour des scores hors-fold, par `evaluate` avec les folds ; ajoute `ap_raw` si les folds ont été recalibrés. `listened` : part écoutée de l'enregistrement de chaque fenêtre, comme dans `evaluate` ; les négatifs écoutés à moins de 95 % sortent du niveau enregistrement.

#### `compare_to_reference(scores, reference, y, recordings, cfg, clusters=None, listened=None)` — [head_benchmark.py:509](head_benchmark.py#L509)

- Renvoie : chaque tête contre la référence, au niveau enregistrement, par comparaison appariée et tirage avec remise (micros entiers avec `clusters`), p-valeurs corrigées de Holm ; un tableau vide, mais avec ses colonnes (`COMPARISON_COLUMNS`), si la référence n'est pas dans la liste ou si elle est seule. `listened` : comme dans `level_rows`.
- Pourquoi les colonnes (audit de portabilité, B10) : `pipeline.heads: [logistic]`, le défaut d'un détecteur neuf, n'a rien à comparer ; le `_comparaisons.csv` vide écrit alors (2 octets, sans en-tête) faisait planter le tableau de bord (`EmptyDataError`).
- `_pair(a, b, y, recordings)` ([head_benchmark.py:579](head_benchmark.py#L579)) : les scores par enregistrement de deux têtes, alignés.

#### `background_diagnostic(scores, y, recordings, cfg, clusters=None, listened=None)` — [head_benchmark.py:542](head_benchmark.py#L542)

- Renvoie : la comparaison appariée du prototype différentiel (`prototype`) au prototype simple, avec un verdict en une phrase : si le différentiel fait nettement mieux, « le fond sonore pollue l'embedding » ; si le simple fait mieux, « le différentiel retire aussi du chant » ; sinon « pas d'écart net » ; sous 6 micros, « non jugé » (X9, relecture du lot N-bancs). Un dictionnaire vide si l'une des deux têtes manque. `listened` : comme dans `level_rows`.

#### `by_positive_type(scores, data, min_windows=5)` — [head_benchmark.py:473](head_benchmark.py#L473)

- Renvoie : l'AP de chaque tête par type de positif (`blanci_solo`, `blanci_chorus`, `blanci`) : les positifs de ce type contre tous les négatifs, au niveau fenêtre ; les types de moins de 5 fenêtres sont omis.

#### `annotation_curve(con, cfg, encoder_id, methods=None, k_grid=None, repeats=None, by=None, level="recording", target=None)` — [head_benchmark.py:615](head_benchmark.py#L615)

- Quand : c'est la commande `kit <détecteur> heads-curve` ([`cli.heads_curve`](../cli.py#L1541)).
- Renvoie : `runs` (une ligne par tête, unité jugée, tirage et k), `summary` (moyenne par tête et k, `n_units`, `all_units` ; `attrs` : `by`, `k_grid`, `n_units_total`), `gaps` (écart de chaque tête à la référence, par k, intervalle, `p`, `p_holm`, `significant`).
- Fait : 1. réglages par défaut dans `head.curve` (têtes `prototype` et `logistic`, k = 0, 1, 2, 5, 10, 20, 5 tirages, cible = point d'écoute) ; 2. écarte les fenêtres arrêtées par une porte ; 3. pour chaque cible ayant au moins deux enregistrements positifs : choisit le C de chaque tête une fois, sur les autres cibles (`choose_C`) ; 4. pour chaque tirage : coupe en deux moitiés au hasard les enregistrements positifs et les enregistrements négatifs de la cible ; une moitié sert de test, fixe pour tous les k, l'autre de réserve ; 5. pour chaque k : entraînement = toutes les autres cibles + k enregistrements positifs de la réserve et une part proportionnelle de ses négatifs annotés (plus de sorte « presumed » depuis le n° 231) ; chaque tête est entraînée et notée sur le test (`fit_and_score`) ; 6. résumé et écarts.
- X3 du troisième tour de l'audit de portabilité : avec `by=point` sur un détecteur à un seul point (`intra_point_note`, folds par enregistrement depuis B22), les unités sont lues dans `recordings_table` (le point), pas dans les groupes des folds ; moins de deux unités lève « la courbe juge le transfert vers une unité (…) non vue : il en faut au moins deux, ce détecteur n'en a qu'une (…) ». Sans unité jugée, le message compte les unités sautées par raison (`_curve_skipped` : sans deux enregistrements positifs ; autres unités sans positifs et négatifs) ; avant : toujours « aucune unité n'a au moins deux enregistrements positifs ». X11 (avec X3) : `by` hors de `CURVE_UNITS` (`point`, `site`) est refusé avant tout calcul, le message proposant `--by point` ; avant, `--by micro`, que l'aide suggérait, finissait en `KeyError 'micro'`.
- Pourquoi (docstring du fichier, DECISIONS n° 93) : tester si le prototype différentiel fait mieux que la régression logistique sur un site peu annoté. k = 0 est le transfert pur ; les k sont emboîtés (k = 2 contient k = 1).
- `_half(items, rng)` ([head_benchmark.py:607](head_benchmark.py#L607)) : `(test, réserve)`, moitié au hasard, le test prenant l'élément impair. `_stable_id(text)` ([head_benchmark.py:602](head_benchmark.py#L602)) : un entier stable tiré du nom de la cible, pour la graine (le `hash()` de Python change à chaque lancement). `_ap(scores, y, recordings, level)` ([head_benchmark.py:778](head_benchmark.py#L778)) : l'AP au niveau demandé. `_curve_summary(runs)` ([head_benchmark.py:791](head_benchmark.py#L791)) : moyenne, écart-type et effectifs par tête et k, et `all_units` (toutes les unités jugées présentes à ce k). `_curve_gaps(runs, reference, n_boot, seed)` ([head_benchmark.py:878](head_benchmark.py#L878)) : écart moyen à la référence par k, apparié par unité et tirage ; intervalle par tirage avec remise des unités, descriptif ; `p` du test de permutation des signes des écarts par unité (`_sign_flip_p`, exact jusqu'à `EXACT_UNITS` = 20 unités, sinon `_flip_draws` tirages au hasard : 100 × M/0,05 pour M comparaisons, au moins 10 000, sans rapport avec `benchmark.n_boot`), `p_holm` sur toutes les (tête, k), `significant` = `p_holm` < 0,05. `curve_k_note(summary)` : phrase du rapport sur les k sautés et les k jugés sur une partie des unités. `curve_reach_note(gaps)` : phrase du rapport quand il y a trop peu d'unités pour qu'un écart soit significatif après Holm (plus petite p, `_flip_p_min`, × M ≥ 0,05 : 2/2^n × M jusqu'à 20 unités ; à M = 48, il faut 11 unités), None sinon.
- X7 du troisième tour de l'audit de portabilité : « significatif » reposait sur l'intervalle seul, sans Holm ; avec n unités il tombe vers [min ; max], d'où un « * » dès que toutes les unités ont le même signe (56 % des cas à 2 unités sans écart réel, 30 % à 3). La p minimale du test des signes est 2/2^n : jamais significatif sous 6 unités, puis Holm sur têtes × k (48 comparaisons par défaut). X10 : une unité n'atteint que les k que sa réserve permet ; la moyenne d'un grand k ne portait que sur les unités riches. `all_units` les marque, la figure ne trace que les k complets, le rapport dit les autres. X14 : titre, axes et docstring disent l'unité réelle (`by`), plus « site jugé » ni Mataroni.
- D20, S43 (lot 3b) : l'unité tenue à l'écart est un point ou un site jugé (colonnes `unit` et `n_units`, plus `target` et `n_targets`) : « cible » est réservé à `cibles.yaml`. La courbe porte sur une cible (`target`, obligatoire à plusieurs cibles) ; `heads-curve --cible`, rapport `courbe_annotations_<stock>_<cible>`.

#### `plot_curve(summary, path)` — [head_benchmark.py:947](head_benchmark.py#L947)

- Écrit : un PNG de l'AP moyenne selon k, une ligne par tête, sur les seuls k où toutes les unités jugées sont présentes (`all_units`, X10) ; axes « de l'unité jugée (point) » et « AP moyenne sur n unités (point) » (`summary.attrs['by']`, X14) ; rend `False` si matplotlib n'est pas installé.

#### Fonctions privées du fichier

- `_inputs(method, X, tokens)` ([head_benchmark.py:239](head_benchmark.py#L239)) : `logistic:<pooling>` devient `logistic` sur les jetons résumés par ce pooling ; `attentive` et `proto_probe` reçoivent les jetons ; les autres l'embedding. Sans jetons, les deux premiers cas lèvent `ValueError` (« demande les jetons de l'encodeur (kit <détecteur> tokens) »). Appelée aussi par `anuraset.run_anuraset_heads` et deux scripts d'`anuraset/`.

## `full_benchmark.py` : le benchmark complet

Classe tout ce que le stock hors-fold contient. Lit : `paths.reports/oof/`, la base (empreinte des labels, table `models`). N'écrit rien : `cli.benchmark_all` écrit `benchmark_complet.csv`, `benchmark_complet_comparaisons.csv`, `benchmark_complet.md`. Test : dans `tests/combination/test_stacking.py`.

#### `run_full_benchmark(con, cfg, sources=None, reference=None, common=True, target=None)` — [full_benchmark.py:84](full_benchmark.py#L84)

- Quand : c'est la commande `kit <détecteur> benchmark-all` ([`cli.benchmark_all`](../cli.py#L2643)).
- Renvoie : `table` (une ligne par source), `comparisons` (chaque source contre la référence), `by_site` (rappel par site), `reference`, `reference_post_hoc`, `n_common_recordings`.
- Fait : 1. charge les sources, les ramène à un score par enregistrement ; 2. par défaut (`common`), ne garde que les enregistrements évalués par toutes les sources ; s'il n'y en a aucun, `ValueError` ; 3. pour chaque source : AP et intervalle (tirage avec remise des micros), AP moyenne par fold, rappel aux précisions plancher avec un seuil choisi sur les autres folds, rappel par site à la précision la plus basse, coût de l'encodeur (`_encoder_costs`), et `up_to_date` (son empreinte est celle des labels d'aujourd'hui) ; 4. référence : celle donnée, sinon `benchmark.reference`, sinon la meilleure AP, alors marquée `reference_post_hoc` ; 5. comparaison appariée de chaque source à la référence, p-valeurs corrigées de Holm.
- Pourquoi (docstring du fichier) : une référence choisie après coup doit une part de sa place à la chance ; « meilleur » seulement si la p-valeur corrigée de Holm est sous 5 %.
- `_encoder_costs(con)` ([full_benchmark.py:65](full_benchmark.py#L65)) : dimension, fenêtre et débit du dernier passage de chaque stock, relus de la table `models`.
- Plusieurs cibles (S39, lot 3b) : seules les sources de `target` (obligatoire) sont comparées, référence et Holm compris ; les autres et celles de la réunion des cibles vont dans `excluded` ({source : cible}) ; une comparaison dont les `y` diffèrent de la référence sur les enregistrements communs n'est pas faite (`not_compared`, `n_y_discordant`). Une `benchmark.reference` sans suffixe prend celui de la cible. `benchmark-all` sans `--cible` écrit `benchmark_complet_<cible>` pour chacune. Une seule cible : comme avant.
- Garde du jeu de test (`inputs/frozen.reserved_sources`) : une source dont les scores rangés ont utilisé des points d'écoute de test est écartée et rendue dans `reserved` ({source : nombre d'enregistrements}) ; `benchmark-all` l'écrit à l'écran et dans son rapport. `ValueError` si c'est la référence, ou s'il ne reste aucune source.

## `anuraset.py` : le pré-benchmark AnuraSet

AnuraSet est un jeu public de 1 612 enregistrements d'une minute, 4 sites du Brésil, 42 espèces, chaque chant daté. Le fichier y juge les encodeurs et les têtes comme sur les données de l'ONF, sur des espèces à note brève. Tout vit à part : la configuration `anuraset/anuraset.yaml` donne une base, des stocks et des rapports séparés. Lit : `raw_data.zip`, `strong_labels.zip`, `weak_labels.csv`, l'audio extrait, la base et les stocks d'AnuraSet. Écrit : l'audio extrait sous `paths.raw/anuraset/<site>/`, la table `recordings` (par `ingest`), les rapports `anuraset_*.csv` et `.md`. Tests : [`tests/evaluation/test_anuraset.py`](../../tests/evaluation/test_anuraset.py).

#### `prepare(con, cfg)` — [anuraset.py:80](anuraset.py#L80)

- Quand : `kit <détecteur> anuraset prepare` ([`cli.anuraset_prepare`](../cli.py#L3178)) et au début de `kit <détecteur> anuraset campaign`.
- Fait : extrait l'audio de l'archive (`anuraset.archive`) puis lance l'inventaire sans contrôle qualité ni empreinte de fichier. Renvoie : fichiers extraits, enregistrements ajoutés, erreurs.
- `extract_raw(archive, root)` ([anuraset.py:53](anuraset.py#L53)) : copie les `.wav` et `.flac` de l'archive sous `<racine>/anuraset/<site>/` ; un fichier déjà extrait et de même taille est sauté. `file_key(name)` ([anuraset.py:46](anuraset.py#L46)) : le nom du fichier sans dossier ni extension, en minuscules ; c'est la clé qui relie audio, chants datés et labels faibles.

#### `read_strong_labels(source)` — [anuraset.py:92](anuraset.py#L92)

- Quand : au début de toutes les commandes `kit <détecteur> anuraset …` sauf `prepare`, dans quatre scripts d'`anuraset/` et dans `documentation/tableau-de-bord/durees_chants.py`.
- Reçoit : `strong_labels.zip` ou son dossier extrait. Renvoie : un tableau, un chant par ligne : `file_key`, `site`, `start_s`, `end_s`, `species`, `quality` (`low`, `medium`, `high`).

#### `species_profile(calls, max_call_s=5.0)` — [anuraset.py:133](anuraset.py#L133)

- Renvoie : par espèce : nombre de chants, d'enregistrements, de sites, durée médiane et 90ᵉ centile. Les annotations de plus de `max_call_s` sont des chœurs continus : comptées à part (`n_long`), exclues des durées.

#### `dominant_frequencies(calls, raw_root, recordings, per_species=30, max_call_s=1.0, fmin_hz=500.0, seed=0, channel=0)` — [anuraset.py:152](anuraset.py#L152)

- Fait : pour chaque espèce, lit jusqu'à 30 chants brefs de qualité moyenne ou haute dans l'audio, prend le pic du spectre au-dessus de 500 Hz, et rend la médiane de ces fréquences.
- Lot 7 de l'audit de portabilité (20/12/2026) (S89) : `channel` (0 par défaut) : la piste lue (`core/audio.pick_channel`), celle de `audio.channel` du détecteur ; `kit … anuraset profile` et `assign` passent `fmin_hz` (`profile_fmin_hz`, 100 Hz par défaut, avant 500 Hz en dur : une espèce grave comme L. labyrinthicus, ≈ 360 Hz, prenait son harmonique) et `max_call_s` (`profile_max_call_s`) d'`anuraset.yaml` (`cli._profile_args`).

#### `suggest_species(profile, band_hz=(3000.0, 6000.0), max_duration_s=0.3, min_calls=300, min_sites=2)`, `choose_species(profile, n=3, levels=None)` et `species_levels(signal, name)` — [anuraset.py:700](anuraset.py#L700)

- `suggest_species` (pour `kit <détecteur> anuraset profile --audio`) : les espèces proches d'A. blanci : note brève, dominante entre 3 et 6 kHz, au moins 300 chants, sur au moins deux sites.
- `choose_species` ([anuraset.py:727](anuraset.py#L727), pour `campaign`) : jusqu'à `n` espèces, par niveaux du plus strict au plus large (`SPECIES_LEVELS`, [anuraset.py:682](anuraset.py#L682)) : proche d'A. blanci, puis note ≤ 0,5 s en 2–7 kHz et ≥ 150 chants, puis note ≤ 1 s et ≥ 100 chants sans condition de fréquence ; toujours au moins deux sites. La colonne `criterion` dit quel niveau a retenu l'espèce.
- Lot 10 de l'audit de portabilité (21/12/2026) (F20) : `species_levels(signal, name)` met les niveaux d'A. blanci à l'échelle de la première cible du détecteur (bandes multipliées par le rapport des fréquences centrales, durées par celui des `note_max_s`, référence 4 950 Hz et 0,103 s) ; A. blanci garde exactement `SPECIES_LEVELS`. `kit … anuraset profile` et `campaign` les passent (`cli._species_levels`) et disent quand le premier niveau est vide.

#### `window_labels(windows, calls, species, eps=1e-6, unsure_files=frozenset())` — [anuraset.py:215](anuraset.py#L215)

- Quand : `run_anuraset_heads`, `run_anuraset_benchmark`, et deux scripts d'`anuraset/`.
- Renvoie : pour chaque fenêtre, 1 si elle contient un chant entier de l'espèce (ou tient tout entière dans un chœur annoté), 0 si aucun chant de l'espèce ne la touche, `NaN` si elle coupe un chant (fenêtre écartée).
- Détails : un chant qu'aucune fenêtre ne contient entier rend positive la fenêtre qui en porte la plus grande part (DECISIONS n° 138) ; toutes les fenêtres des fichiers de `unsure_files` sont écartées.
- `weak_only_files(weak, calls, species)` ([anuraset.py:276](anuraset.py#L276)) : les fichiers où les labels faibles signalent l'espèce sans aucun chant daté : ses chants y sont peut-être, non datés. `read_weak_labels(path)` ([anuraset.py:259](anuraset.py#L259)) : lit `weak_labels.csv` ; `None` sans chemin ; un chemin donné mais absent lève `FileNotFoundError`.

#### `run_anuraset_benchmark(con, cfg, encoder_ids, species, calls)` — [anuraset.py:555](anuraset.py#L555)

- Quand : `kit <détecteur> anuraset benchmark` ([`cli.anuraset_benchmark`](../cli.py#L3493)) et `run_anuraset_campaign`.
- Renvoie : `(tableau encodeur × espèce × sonde × niveau, comparaisons appariées par espèce)`.
- Fait : pour chaque espèce et chaque encodeur : labels des fenêtres, tirage des fenêtres jugées (`species_rows`), puis `probe_table` avec le site comme groupe ; ensuite `compare_encoders` par espèce et correction de Holm sur toutes les paires de toutes les espèces.
- `_encoder_windows(con, cfg, encoder_id)` ([anuraset.py:291](anuraset.py#L291)) : tout le stock de l'encodeur, avec la clé de fichier, le site et la durée de fenêtre. `species_rows(meta, y, species, negatives_per_positive, rng, encoder_id="")` ([anuraset.py:308](anuraset.py#L308)) : tous les positifs de l'espèce, et dans chaque site `negatives_per_positive` négatifs par positif du site ; moins de 10 fenêtres positives lève `ValueError`.
- `write_anuraset_report(results, comparisons, reports_dir, n_boot=None)` ([anuraset.py:606](anuraset.py#L606)) : `anuraset_benchmark.csv`, `anuraset_comparaisons.csv`, `anuraset_benchmark.md`.

#### `run_anuraset_heads(con, cfg, encoder_id, species, calls, methods=None)` — [anuraset.py:349](anuraset.py#L349)

- Quand : `kit <détecteur> anuraset heads` ([`cli.anuraset_heads`](../cli.py#L3299)), `run_anuraset_campaign`, `anuraset/calcul/bench.py`.
- Renvoie : `table` (espèce × tête × niveau), `sites` (AP de chaque tête sur chaque site tenu à l'écart), `comparisons` (contre la référence, aux niveaux enregistrement et fenêtre), `selection`.
- Fait : têtes par défaut `anuraset.heads`, sinon `HEADS` ([anuraset.py:333](anuraset.py#L333), 12 têtes), sans `dann` ni `gated` si torch manque ; pour chaque espèce, chaque tête est évaluée avec un fold par site (`n_splits` = nombre de sites) ; le groupe des régularisations est le site.
- Pourquoi (docstring, R78) : en attendant des positifs hors de Mataroni, c'est là qu'on juge ce qui généralise d'un site à l'autre.
- `window_comparisons(scores, reference, y, recordings, cfg)` ([anuraset.py:478](anuraset.py#L478)) : chaque tête contre la référence au niveau fenêtre, en tirant des enregistrements entiers. Pourquoi (docstring, DECISIONS n° 136) : une espèce commune chante dans presque chaque enregistrement d'une minute, l'AP par enregistrement n'y est plus définie.
- `_holm_by_level(comparisons)` ([anuraset.py:468](anuraset.py#L468)) : la correction de Holm sur toutes les têtes et toutes les espèces d'un même niveau.
- `write_anuraset_heads_report(out, encoder_id, reports_dir, n_boot=None)` ([anuraset.py:509](anuraset.py#L509)) : `anuraset_tetes_<encodeur>_<clé>.csv` pour chaque tableau, et `anuraset_tetes_<encodeur>.md`.

#### `run_anuraset_campaign(con, cfg, encoder_ids, calls, species, methods=None)` — [anuraset.py:801](anuraset.py#L801)

- Quand : `kit <détecteur> anuraset campaign` ([`cli.anuraset_campaign`](../cli.py#L3401)).
- Fait : benchmark des encodeurs sur les espèces choisies, classement (`rank_encoders`), puis toutes les têtes de `CAMPAIGN_HEADS` ([anuraset.py:662](anuraset.py#L662), 14 têtes) sur le meilleur encodeur, et leur classement (`rank_heads`).
- `rank_encoders(results, level="window")` ([anuraset.py:757](anuraset.py#L757)) : encodeurs classés par l'AP moyenne de la sonde logistique sur les espèces, au niveau fenêtre. `rank_heads(table, level="window")` ([anuraset.py:768](anuraset.py#L768)) : têtes classées par leur rang moyen sur les espèces, puis par leur AP moyenne.
- `campaign_recordings(recordings, calls, weak_labels=None)` ([anuraset.py:780](anuraset.py#L780)) : les enregistrements à encoder : ceux qui ont au moins un chant daté, et ceux que les labels faibles disent sans aucune espèce (vrais négatifs) ; d'après la docstring, 13 enregistrements sur 1 612 sont écartés. Appelée par `cli.anuraset_campaign` et `anuraset/encodage/encoder.py`.
- `write_campaign_report(out, reports_dir, n_boot=None)` ([anuraset.py:828](anuraset.py#L828)) : `anuraset_campagne.md`, et les deux rapports détaillés.

## `qc_calibration.py` : calibrer les seuils du contrôle qualité

Regarde ce que les seuils du contrôle audio (`qc.muffled_hf_ratio`, `qc.silent_dbfs`) feraient aux enregistrements déjà étiquetés, et propose un seuil. Lit : les tables `labels`, `windows`, `recordings`, `spans`, `intervals` ; l'audio des enregistrements étiquetés, sous `paths.raw`. N'écrit rien, ni dans la base ni dans la configuration (le seuil proposé se reporte à la main dans le `local.yaml` du détecteur) : `cli.qc_calibrate` écrit `qc_indices.csv`, `qc_calibration.csv` et `qc_drapeaux_actuels.csv` sous `paths.reports`, et avec `--grille` `qc_grille_etouffe.csv` et `qc_grille_coupures.csv`. Tests : [`tests/evaluation/test_qc_calibration.py`](../../tests/evaluation/test_qc_calibration.py) et `tests/interfaces/test_restes_pistes.py` (grille).

#### `labelled_windows(con)` — [qc_calibration.py:92](qc_calibration.py#L92)

- Quand : première étape de `kit <détecteur> qc-calibrate` ([`cli.qc_calibrate`](../cli.py#L3000)).
- Renvoie : une ligne par fenêtre étiquetée (son dernier label), avec le chemin, le jeu, le site, le micro, l'heure, et un groupe : `muffled` (label `artefact_muffled` ou l'ancien `artefact_in_bag`), `cible` (label positif, à protéger), `rain` (label `rain`, ou mention de pluie dans les conditions), `other`. Le premier qui convient l'emporte, dans cet ordre : un chant entendu sous la pluie reste `cible`, son enregistrement est à protéger.
- Fait : ajoute les fenêtres de la grille de 3 s couvertes par un extrait écouté (annotation par intervalles), étiquetées par `inputs/dataset.interval_labels` ; une fenêtre que son label et un intervalle étiquettent en désaccord est écartée ; d'accord, le label de fenêtre prime. Attache au tableau (`attrs["series"]`) les indices déjà rangés par le contrôle audio pour tous les enregistrements.
- `_group(label, tags)` ([qc_calibration.py:78](qc_calibration.py#L78)) : le groupe ci-dessus. `_span_grid(con, window_s=3.0, hop_s=1.5)` ([qc_calibration.py:137](qc_calibration.py#L137)) : la grille des enregistrements qui ont un extrait écouté, calculée sans la table `windows`, qu'un extrait ne remplit pas. `_stored_indices(con)` ([qc_calibration.py:160](qc_calibration.py#L160)) : `hf_ratio` et `rms_dbfs` de chaque piste rangés dans `recordings.qc_flags` (un mono : la piste 1 est la 0).

#### `calibration_indices(windows, raw_root, channel=0, tracks=None, hf_hz=MUFFLED_HF_HZ, renamed=None, cutoffs=(), known=None, silent_dbfs=-70.0)` — [qc_calibration.py:199](qc_calibration.py#L199)

- Fait : lit chaque enregistrement une fois, en entier ; calcule les indices du contrôle audio à la coupure `hf_hz` (`qc.muffled_hf_hz` du détecteur, passée par `kit … qc-calibrate` : F61 de l'audit de portabilité) sur chaque fenêtre étiquetée, sur la piste de son enregistrement (colonnes `w_…` ; `tracks`, `embedding/channels.recording_tracks`, sinon `channel`), et sur l'enregistrement, piste par piste (colonnes `r0_…`, `r1_…`, `r2_…`), `r_…` gardant la plus forte (`rms_dbfs`) et la plus aiguë (`hf_ratio`, hors pistes sous `silent_dbfs`, `qc.silent_dbfs` du détecteur : le souffle d'une entrée sans micro est aigu), et `r_sr` sa f_e ; une colonne `hf_<Hz>` par coupure de `cutoffs` (`inputs/qc.hf_ratios`, pour `cutoff_table`). Fichier cherché par `core/locate.RecordingFinder` (`paths.raw`, dossiers de `renamed` compris, puis autres disques branchés si `known` donne sa f_e et sa durée ; ces lectures sont comptées dans `attrs["outside_raw"]`) ; absent ou illisible, il est sauté et son chemin rangé dans `attrs["unread"]`, que `kit … qc-calibrate` compte et nomme (code 1 si rien n'a pu être lu ; X50 du troisième tour de l'audit de portabilité).
- `bagged_recordings` ([qc_calibration.py:293](qc_calibration.py#L293)) juge `muffled` comme `inputs/qc.apply_audio_flags` : un fichier n'est retenu que si toutes ses pistes, hors pistes muettes, le sont par la carte CUSUM (S62 : il comptait signalés des stéréo à une seule piste étouffée, que la base garde).

#### `muffled_grid(indices, thresholds, references=None, hs=None)` et `cutoff_table(indices, thresholds, cutoffs)` — [qc_calibration.py:387](qc_calibration.py#L387), [qc_calibration.py:442](qc_calibration.py#L442)

- Quand : `kit <détecteur> qc-calibrate --grille`, pour un enregistreur autre que les Song Meter de l'ONF (F61 de l'audit de portabilité, reste du lot 5 repris le 22/12/2026).
- `muffled_grid` renvoie une ligne par réglage de la carte : référence (la moitié, 1, 1,5 et 2 fois celle du détecteur : `REFERENCE_FACTORS`) et h (2, 3, 4, 5 : `CUSUM_H`), le réglage actuel compris (`current`). Pour chacun, par la règle même du drapeau (`bagged_recordings`) : étouffés à l'oreille retenus, enregistrements à cibles retenus (à ne pas toucher), autres écoutés retenus, et retenus dans tout le corpus mesuré. `best` : aucun enregistrement à cibles retenu, le plus d'étouffés, puis le moins d'autres, puis le moins de corpus ; à égalité le réglage actuel. Aucun `best` sans étouffé écouté.
- `cutoff_table` renvoie, par coupure (le quart, la moitié, 1 et 2 fois `qc.muffled_hf_hz` : `default_cutoffs`), la séparation des étouffés à l'oreille et des autres écoutés, enregistrement par enregistrement : effectifs, médianes, `auc` et `reference` (milieu des médianes en log, la valeur de Page).
- Limites : réglages choisis et jugés sur les mêmes écoutes, donc optimistes. La coupure est jugée sans la carte : les voisins d'une série n'ont d'indices qu'à la coupure actuelle. Changer la coupure fait remesurer le corpus par `kit … qc` ; refaire alors la grille. Sur la base de Blanci (108 000 enregistrements), les 16 réglages prennent ≈ 100 s, après la lecture de l'audio écouté.
- `_judged(indices, thresholds)` : un enregistrement écouté par ligne, et s'il est une cible du drapeau ou à protéger, comme `suggest_thresholds`. `_track_numbers(columns)` : les pistes d'un tableau d'indices.

#### `suggest_thresholds(indices, thresholds)` — [qc_calibration.py:476](qc_calibration.py#L476)

- Renvoie : une ligne par drapeau de `FLAGS` ([qc_calibration.py:66](qc_calibration.py#L66) : `muffled` sur `hf_ratio`, `silent` sur `rms_dbfs`, tous deux levés quand l'indice est sous le seuil) : le seuil actuel, le nombre de cibles et d'enregistrements à A. blanci, combien sont signalés au seuil actuel, le seuil proposé, combien de cibles il signalerait (`targets_flagged_suggested`), combien d'enregistrements à A. blanci (`species_flagged_suggested`), et la raison.
- Fait : tout se juge au niveau de l'enregistrement. Un enregistrement est « à protéger » s'il contient une fenêtre A. blanci ; « cible » de `muffled` s'il contient une fenêtre de ce groupe et aucun chant. Le seuil proposé est celui qui signale le plus de cibles en restant sous l'indice de chaque enregistrement protégé.
- Limite : le seuil est choisi enregistrement par enregistrement, alors que `muffled` retient des suites entières (carte CUSUM). Un enregistrement protégé au milieu d'une longue suite étouffée peut donc être retenu quand même : `species_flagged_suggested` dépasse alors 0, et la raison renvoie à `--grille` (`muffled_grid`), qui ne marque `best` aucun réglage qui en retient.
- `_suggest(targets, protected, direction)` ([qc_calibration.py:269](qc_calibration.py#L269)) : si cibles et protégés sont séparés, le milieu entre les deux ; s'ils se chevauchent, juste sous le protégé le plus bas ; sans cible ou sans protégé, `nan` et la raison.
- `bagged_recordings(indices, thresholds)` ([qc_calibration.py:293](qc_calibration.py#L293)) : les enregistrements que `muffled` retient vraiment : toutes les pistes, hors pistes muettes, retenues par la carte CUSUM de leur micro (`inputs/qc.muffled_cusum`, réglage `cusum_settings`), et au moins une, voisins non étiquetés compris. Un enregistrement dont la f_e est trop basse pour juger le son étouffé n'est jamais retenu et sort de la série (`hf_measurable_mask`, règle de `inputs/qc.hf_measurable`, S82 de l'audit de portabilité : f_e `r_sr`, celle des indices rangés, sinon `recordings.sample_rate` pour les voisins), comme pour `apply_audio_flags`.
- `hf_measurable_mask(rates, thresholds)` : par enregistrement, vrai si f_e / 2 dépasse `qc.muffled_hf_hz` ou si la f_e est inconnue. `suggest_thresholds` ne lit, pour `muffled`, que les cibles et protégés qu'il peut juger : un `hf_ratio` ≈ 0 par construction (AudioMoth à 4 kHz) tirerait le seuil proposé.
- `_flagged_now` ([qc_calibration.py:345](qc_calibration.py#L345)), `_flagged_suggested` ([qc_calibration.py:354](qc_calibration.py#L354)), `_raised` ([qc_calibration.py:286](qc_calibration.py#L286)) : comptent les enregistrements signalés au seuil actuel et au seuil proposé (pour ce dernier : cibles, puis enregistrements à protéger), par la carte CUSUM pour `muffled` (le seuil proposé sert de référence).

#### `current_flags(indices, thresholds)` — [qc_calibration.py:535](qc_calibration.py#L535)

- Renvoie : par enregistrement étiqueté : ses groupes, et les drapeaux `silent` et `muffled` que lèveraient les seuils actuels.

## `throughput.py` : le débit des encodeurs

Mesure la vitesse d'un encodeur sur du bruit synthétique à 48 kHz : aucun enregistrement n'est lu. Écrit : `debit.csv` et `debit.md` sous `paths.reports`. Tests : [`tests/evaluation/test_throughput.py`](../../tests/evaluation/test_throughput.py).

#### `measure_in_subprocess(name, config, n_windows=64, timeout_s=3600, profile=None)` — [throughput.py:185](throughput.py#L185)

- Quand : une fois par encodeur dans `kit <détecteur> throughput` ([`cli.throughput`](../cli.py#L3655)).
- Fait : lance `python -m kit.evaluation.throughput <nom>` dans un processus neuf et relit la dernière ligne JSON de sa sortie ; en cas d'échec ou au-delà d'une heure, rend une ligne avec l'erreur.
- Pourquoi (docstring du fichier) : le pic de mémoire est alors celui de cet encodeur seul, et un modèle qui échoue n'arrête pas les autres.
- `main(argv=None)` ([throughput.py:296](throughput.py#L296)) : le point d'entrée du sous-processus ; charge la configuration (`--config`, sinon le fichier local du détecteur, `detecteurs/<Nom>/local.yaml`, par `default_user_config` ; `config/local.yaml` pour Blanci avant le n° 228) et imprime le résultat de `measure_by_name`. `measure_by_name(name, cfg, n_windows=64)` ([throughput.py:162](throughput.py#L162)) : charge l'encodeur par `get_encoder`, chronomètre le chargement, puis `measure_encoder` avec le pas de `encoders.overlap`.
- Lot 7 de l'audit de portabilité (20/12/2026) (F68) : `profile` (dict de `corpus_profile`) est passé au sous-processus (`--profile`, JSON) puis à `measure_encoder`.

#### `measure_encoder(encoder, n_windows=64, hop_ratio=0.5, seed=0, load_s=nan, sample_rate=RECORDER_SR, campaign_hours=CAMPAIGN_HOURS, peak_share=PEAK_HOURS_SHARE)` — [throughput.py:115](throughput.py#L115)

- Fait : fabrique `n_windows` fenêtres de bruit à 48 kHz, fait un tour à vide sur deux fenêtres, puis chronomètre `encoder.embed` (rééchantillonnage compris).
- Renvoie : le nom, la version, la fréquence, la fenêtre, la dimension, `has_tokens`, le temps de chargement, les fenêtres par seconde, le facteur temps réel (secondes d'audio couvertes par seconde de calcul), les minutes par heure d'audio, la durée projetée d'une campagne de 575 h (`CAMPAIGN_HOURS`, [throughput.py:32](throughput.py#L32)) et de ses seules heures de pic (÷ 3,6), le pic de mémoire, et si toutes les sorties sont finies.
- `peak_memory_mb()` ([throughput.py:37](throughput.py#L37)) : le pic de mémoire résidente du processus, en Mo, par l'API de Windows ou par `resource` ailleurs.
- Lot 7 de l'audit de portabilité (20/12/2026) (F68) : `sample_rate`, `campaign_hours` et `peak_share` (par défaut ceux d'A. blanci : 48 kHz, 575 h, ÷ 3,6) ; colonnes `input_rate` et `audio_h`. `corpus_profile(con, cfg)` les mesure sur la base du détecteur : f_e la plus fréquente, heures d'audio, part de l'audio daté dans `peak_hours_local` ; `kit … throughput` les passe (avant : bruit à 48 kHz et campagne d'A. blanci pour tout détecteur).

#### `write_throughput_report(rows, reports_dir, machine, profile=None)` — [throughput.py:231](throughput.py#L231)

- Écrit : `debit.csv` et `debit.md`. Si `debit.csv` existe, la mesure d'un encodeur remplace sa ligne et les autres encodeurs restent.
- `machine_description()` ([throughput.py:287](throughput.py#L287)) : processeur, nombre de fils, système, pour l'en-tête du rapport.
- Lot 7 de l'audit de portabilité (20/12/2026) (F68) : `profile` : le rapport dit sur quelle base le débit est projeté (f_e, heures d'audio, part aux heures de pic).

## `seuil.py` : seuil par enregistrement ou par extrait

Ajouté le 24/12/2026. Méthode, exemple et limites : [`documentation/seuil-de-decision.md`](../../documentation/seuil-de-decision.md). Sans `decision.unit`, rien de ce fichier ne sert.

#### `UnitRule` — [seuil.py:39](seuil.py#L39)

- L'unité et une seule exigence (`max_false_positives` pour 100, ou `min_recall`), sinon `ValueError`. `tag` : fin de l'identifiant du seuil (`enr-fp5`, `ext30-r0.95`).

#### `unit_rule(cfg)` — [seuil.py:105](seuil.py#L105)

- Lit la section `decision` ; renvoie None sans `decision.unit` : seuil par fenêtre, comme avant.
- `decision_section` et `_number` refusent en clair une section illisible (`unit:recording` sans espace, que YAML lit comme un mot) et un nombre écrit en lettres, en nommant la clé et la bonne écriture.

#### `open_questions(con, target)` — [seuil.py:133](seuil.py#L133)

- Quand : `service._unit_decision` et `service.unit_thresholds`, avant `decision_units`.
- Renvoie : les passages (enregistrement, début, fin) où l'on ne peut pas dire que l'espèce est absente : présence sûre ou douteuse, étiquette incertaine ou inconnue, son étouffé, dans la dernière version des écoutes. Mêmes critères que `dataset.silent_recordings`, avec la place dans l'enregistrement.

#### `decision_units(…)` — [seuil.py:159](seuil.py#L159)

- Fenêtres → unités : note de la meilleure fenêtre, étiquette, fold, point d'écoute. Un négatif n'est gardé qu'écouté à 95 % au moins, et sans doute : avec `doubts` (`open_questions`), une unité négative qui touche un passage douteux n'est pas jugée ; une fenêtre va à l'extrait qui contient son milieu. Avec `duration_s`, les extraits sont ceux des files d'écoute (`plan.split_extracts`) : le dernier va jusqu'au bout, un clip de 20 s est un extrait de 20 s. Une unité dont toutes les fenêtres sont arrêtées par une porte (`GATED_SCORE`, −1e6) prend le score −inf (`_reachable`) : jamais signalée, mais comptée dans le rappel.

#### `pick_threshold(y, scores, rule)` — [seuil.py:242](seuil.py#L242)

- Le seuil qui retrouve le plus d'unités sans dépasser la tolérance, ou le plus haut qui atteint le rappel. +inf si aucun n'y arrive, par exemple quand une porte arrête trop d'unités positives : le score d'une fenêtre arrêtée n'est jamais un seuil.

#### `choose_unit_threshold(units, rule, min_positives=30, n_boot=1000, seed=0)` — [seuil.py:278](seuil.py#L278)

- Quand : `service._unit_decision` (entraînement, fusion).
- Renvoie : le seuil, puis `crossfit_*`, rappel et fausses alertes au seuil choisi sans le point d'écoute jugé, intervalle à 95 % par tirage avec remise des points d'écoute ; `status` : `ok`, `provisional`, `unreachable`.

#### `unit_threshold_lines(decision, status)` — [seuil.py:408](seuil.py#L408)

- Les phrases affichées par `train`.

#### `threshold_table(…)` — [seuil.py:444](seuil.py#L444)

- Le tableau des compromis de `kit <détecteur> seuil`, par `service.unit_thresholds`. Une unité sans positif ou sans négatif écouté en entier y est sautée et dite, l'autre est montrée.

#### `write_unit_curve(units, path)` — [seuil.py:477](seuil.py#L477)

- Écrit `seuils_unites_<tête>.csv` dans les rapports.

## `elusion.py` : test d'élusion

Ajouté le 24/12/2026. Deux temps : `kit <détecteur> elusion-tirage`, puis `elusion-bilan`. Même document.

#### `Rule` — [elusion.py:64](elusion.py#L64)

- Critère fixé avant l'écoute, un seul : `min_recall` ou `max_missed`.

#### `draw_elusion(units, n, n_flagged=0, seed=0, strata=STRATA)` — [elusion.py:111](elusion.py#L111)

- Tirage au hasard sans remise dans trois strates de note, même part dans chacune ; ajoute `stratum`, `drawn`, `prob`. Une unité déjà connue n'est pas tirée et compte pour elle-même. L'ordre des lignes ne change rien.

#### `zero_bound(drawn)` — [elusion.py:159](elusion.py#L159)

- Unités manquées encore possibles si l'écoute ne trouve rien, y compris celles que l'on connaît déjà avant le tirage (`known_missed`) : la même borne que le bilan ; `confirmed_needed` en tire les positifs confirmés nécessaires.

#### `hypergeometric_limits(x, n, size, level=LEVEL)` — [elusion.py:193](elusion.py#L193)

- Bornes exactes d'un tirage sans remise, par dichotomie.

#### `strata_limits(parts, level=LEVEL)` — [elusion.py:212](elusion.py#L212)

- Bornes du total de positifs de plusieurs strates tirées en partie, d'après le nombre total trouvé et une inégalité de Hoeffding (1956) : au plus 2,5 % de risque de chaque côté, où que soient les positifs. Sert à : `stratified_total`.

#### `stratified_total(parts, level=LEVEL)` — [elusion.py:252](elusion.py#L252)

- Total estimé (Horvitz et Thompson) et ses bornes : exactes pour une seule strate tirée en partie (`hypergeometric_limits`), `strata_limits` pour plusieurs. Une strate écoutée en entier est connue.

#### `recall_limits(found, missed)` — [elusion.py:274](elusion.py#L274)

- Rappel = trouvés / (trouvés + manqués), et ses bornes. `found` : unités signalées où l'espèce chante ; `missed` : unités écartées où elle chante ; chacun est un triplet (estimation, borne basse, borne haute). Ne pas passer le nombre de présents (trouvés + manqués) à la place de `found` : le rappel serait trop haut, sans erreur. Au plus bas, le moins de trouvés et le plus de manqués ; au plus haut, l'inverse.

#### `estimate_elusion(drawn, rule, unit="enregistrement", level=LEVEL)` — [elusion.py:374](elusion.py#L374)

- Manqués, rappel, règle de trois, verdict. `counted` dit quelles écoutes comptent : unités tirées, unités déjà connues, et toutes les signalées si aucune n'a été tirée au sort. Refuse une file inachevée. Une unité écartée écoutée depuis pour une autre raison ne compte pas. Signalées pas toutes écoutées : pas de rappel. Signalées tirées au sort elles aussi : le risque de 5 % est partagé entre les trouvés et les manqués.
- Règle de trois (rien trouvé) : manqués déjà connus + 3 / la plus petite probabilité de tirage. Une strate dont tous les sons tirés sont inutilisables n'a jamais été entendue : toute sa taille s'ajoute à la borne, et une note la nomme (`_unheard_strata`).

#### `campaign_recordings(…)` — [elusion.py:459](elusion.py#L459)

- Enregistrements de la campagne, notés et décidés par la tête, et remarques (sans décision, exclus, déjà appris).
- `peak_hours` (`--heures-pic`) : ne garde que les plages `peak_hours_local`, celles de la cible si son bloc `ecologie` en donne (`inputs/labels.config_for`). Une plage peut passer minuit (`[19, 5]`, `core/heures.in_hours`). Les enregistrements sans heure sont écartés et comptés dans les remarques ; si les plages couvrent 24 h, rien n'est filtré.

#### `recording_truth(con, ids, target)` — [elusion.py:587](elusion.py#L587)

- Ce que la dernière version des écoutes dit de chaque enregistrement : présent (sûr), écouté en entier, douteux, inutilisable.

#### `campaign_units(recordings, truth, unit)` — [elusion.py:628](elusion.py#L628)

- Regroupe par enregistrement ou par point d'écoute-jour.

#### `make_elusion(…)` — [elusion.py:657](elusion.py#L657)

- Écrit la file : `candidats.csv` (sans note ni strate), `LISEZMOI.md`, `tirage.csv`, `cadre.csv`, `regle.json`. Refuse un dossier qui existe.

#### `elusion_report(con, folder)` — [elusion.py:791](elusion.py#L791)

- Relit la file (`read_elusion`) et estime ; ajoute le résultat si les présences douteuses comptaient, écartées et signalées comptées à part.

## `__init__.py`

Une docstring qui liste les huit fichiers et dit du pré-benchmark AnuraSet qu'il est « terminé (outils et config dans `anuraset/`) ». Aucun code, aucun import.

## Écarts relevés

Signalés, pas corrigés.

1. **`README.md` range `evaluate` et `freeze` sous `evaluation/`.** Le code de `kit <détecteur> evaluate` est dans `service.evaluate_holdout` et `service.evaluate_frozen` ; celui de `kit <détecteur> freeze` dans `inputs/frozen.py`. De ce dossier, seule `kit <détecteur> benchmark` y a son code, avec `heads`, `heads-curve`, `benchmark-all`, `sources`, `qc-calibrate`, `throughput` et les commandes `anuraset`, que le README ne cite pas à cette ligne.
2. **La docstring d'`evaluate.py` dit que « toute évaluation passe par ici ».** C'est vrai des métriques. Mais `full_benchmark.run_full_benchmark` refait à la main l'assemblage que fait `evaluate` (AP, intervalle, AP par fold, rappels, Wilson) au lieu de l'appeler.
3. **`how="top3"` n'est jamais demandé.** `to_recordings` et `evaluate` acceptent la moyenne des trois meilleures fenêtres ; aucun appelant ne passe autre chose que le défaut `"max"`.
4. **`head_benchmark.py` renvoie à `notes.md`.** Deux docstrings (« Hypothèse à tester (notes.md) », « §3, notes.md ») citent un fichier qui n'existe ni à la racine ni dans `documentation/`.
5. **(Lot 2-D : la docstring renvoie désormais au registre, `heads/registre.py`, pour la liste complète.)** **Le tableau des têtes de la docstring de `head_benchmark.py` est incomplet.** Il ne cite ni `dann` ni `proto_probe`, que `head_methods` et `TOKEN_METHODS` connaissent. À recouper avec la fiche de `heads/`.
6. **`qc_calibration.py` : le groupe `rain` ne sert à aucun seuil.** La docstring annonce des cibles « `artefact_muffled`, `rain` ou mention de pluie » ; `FLAGS` n'a que `muffled` et `silent`, et pour `silent` la liste des cibles est toujours vide : sa ligne dit toujours « aucune cible étiquetée ». Le nom `bagged_recordings` garde l'ancien nom du drapeau (« micro dans sac »).
7. **`calibration_indices` lisait l'audio sous `paths.raw` seulement** : réglé le 22/12/2026 (`core/locate.RecordingFinder`, X50) ; ce qui n'est pas lu est compté.
8. **Texte figé dans le rapport de débit.** `write_throughput_report` écrit « CPU seul » et « grille au pas d'une demi-fenêtre » ; le pas mesuré vient de `encoders.overlap`, et un encodeur réglé avec `openvino` calcule sur le processeur graphique.
9. **`anuraset.py` : « un fold par site » dépend de `head.n_splits`.** `run_anuraset_heads` impose un fold par site ; `run_anuraset_benchmark` passe `head.n_splits` (5 par défaut), qui ne donne un fold par site que parce qu'AnuraSet a 4 sites, moins que 5. Les rapports de campagne écrivent « un fold par site » pour les deux.
10. **`anuraset.py` : chiffres et titres.** La docstring de `_holm_by_level` parle de « 13 têtes × 4 espèces » ; `HEADS` en a 12 et `CAMPAIGN_HEADS` 14. Le rapport des têtes titre « Contre la référence (enregistrements) » un tableau qui contient aussi les comparaisons au niveau fenêtre.
11. **Commentaire sur des sources « externes ».** `run_full_benchmark` garde un cas « source sans folds (externe) » ; `load_oof` ignore pourtant les sources d'une sorte hors de `KINDS` quand aucune liste n'est donnée. Le cas ne sert plus qu'à une source dont le fold vaut −1.
12. **`cli.py` appelle ce dossier sans passer par `service.py`.** `run_benchmark`, `run_head_benchmark`, `annotation_curve`, `run_full_benchmark`, `list_sources`, les fonctions de `qc_calibration.py`, de `throughput.py` et d'`anuraset.py` sont appelées directement par `cli.py`. Déjà relevé dans la fiche de `core/` (n° 10).
13. **Fonctions publiques à un seul usage.** `lomo_assignment`, `cluster_units`, `bootstrap_ci`, `fold_mean_ap`, `source_path`, `knn_top1`, `head_methods`, `load_tokens`, `by_positive_type`, `background_diagnostic`, `suggest_species`, `rank_encoders`, `rank_heads`, `window_comparisons`, `bagged_recordings`, `measure_by_name`, `measure_encoder` n'ont, hors tests, qu'un ou deux appelants, dans leur propre fichier ou dans `full_benchmark.py`. Aucune fonction du dossier n'est sans appelant.
