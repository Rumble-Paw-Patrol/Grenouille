# `kit/heads/` : le code fonction par fonction

Fiche vérifiée le 10/11/2026 sur le commit `9473508` du dépôt public (`git log -1 --format=%h`), arbre de travail sans modification dans ce dossier. Pour savoir si elle est périmée : `git diff --stat 9473508 -- kit/heads` ; une sortie vide veut dire que le code de ce dossier n'a pas bougé.

`heads/` est l'étape 3 : 15 fichiers, 5 415 lignes (recompté le 26/12/2026), plus deux sous-dossiers qui ont chacun leur fiche : [`regularization/FONCTIONS.md`](regularization/FONCTIONS.md) (11 fichiers, 2 815 lignes) et [`detectors/FONCTIONS.md`](detectors/FONCTIONS.md) (4 fichiers, 294 lignes). Une « tête » reçoit le vecteur d'une fenêtre (son embedding) et rend un nombre, le score ; plus il est haut, plus la fenêtre ressemble à un chant d'A. blanci. Le dossier contient aussi ce qui se calcule sans encodeur : le traitement du signal (débuts de notes, rythme, portes), les baselines et le clustering.

Vocabulaire commun : `X` est le tableau des embeddings (une ligne par fenêtre), `y` vaut 1 pour un positif et 0 pour un négatif, `groups` donne le micro (ou le site) de chaque fenêtre. Un « fold » est un paquet de micros mis de côté pour être noté par une tête apprise sur les autres. Les « jetons » sont les morceaux temps × fréquence de la fenêtre que certains encodeurs rendent en plus de l'embedding. C est le réglage de la régression logistique : plus il est petit, plus la tête est bridée.

| Fichier | Lignes | Rôle |
|---|---|---|
| [`head.py`](head.py) | 1 004 | les têtes historiques sur embeddings (prototypes, kNN, logistique, LDA, multi-classes, cascade), `fit_and_score` et l'ajustement + score de chaque tête, la validation croisée par micro `oof_scores` |
| [`registre.py`](registre.py) | 476 | registre des têtes : nom → famille, ajustement + score du benchmark, fabrique d'une tête déployable, besoins ; toutes les listes de têtes en dérivent (lot 2-D, template) |
| [`classiques.py`](classiques.py) | 825 | têtes scikit-learn (SVM, ridge, forêts, boosting, QDA, LDA, Bayes naïf, MLP, centroïdes, logistiques L1 et Elastic Net), fabriques des têtes déployables et leurs formats (`ArrayHead` en npz, dont le SVM à noyau, `JoblibHead` vérifiée par sha256) |
| [`pooling.py`](pooling.py) | 127 | résumer les jetons d'une fenêtre en un vecteur |
| [`losses.py`](losses.py) | 146 | la même tête linéaire avec d'autres fonctions de perte |
| [`attentive.py`](attentive.py) | 418 | sonde attentive sur les jetons d'un encodeur, et le stock de jetons `TokenStore` |
| [`disk_tokens.py`](disk_tokens.py) | 136 | jetons laissés sur disque quand ils dépassent 1 Gio |
| [`gated.py`](gated.py) | 179 | sonde à portes sur l'embedding (R85), sauvegardable depuis le lot 2-D |
| [`proto_probe.py`](proto_probe.py) | 111 | sonde à prototypes sur les jetons |
| [`dann.py`](dann.py) | 186 | tête R66 : petit réseau entraîné à ne pas reconnaître le micro |
| [`signal_processing.py`](signal_processing.py) | 843 | débuts de notes, rythme, persistance, et en amont de l'encodeur : transformations du son et portes |
| [`baselines.py`](baselines.py) | 647 | détecteurs sans encodeur (énergie, contraste, notes, rythme, templates), jugés comme les encodeurs |
| [`cluster.py`](cluster.py) | 233 | voie non supervisée : groupes HDBSCAN sur ACP, tests C0 et C1, variance par site et par micro |
| [`finetune.py`](finetune.py) | 63 | emplacement réservé du fine-tuning et du LoRA, pas encore programmé |
| [`__init__.py`](__init__.py) | 21 | une docstring, aucun code |

## La chaîne

Lecture : `a → b` veut dire « `a` appelle `b` » ; un point-virgule sépare les appels successifs d'une même fonction. Les noms sans préfixe sont dans `heads/` ; dans le premier groupe, ceux sans nom de fichier sont dans `head.py`. Chaque ligne a été remontée depuis `cli.py` et `service.py` en cherchant les appelants dans le code.

Premier groupe, les têtes (`head.py`, `pooling.py`, `losses.py`, `gated.py`, `proto_probe.py`) :

- **Toute commande `kit …`** : `cli.main` → `regularization.configure` (pose la règle `head.selection_rule` dont se sert `select_C` par `grouped_search` → `pick`).
- **Dans `oof_scores`, pour la tête `logistic`** : `evaluate.grouped_folds` ; pour chaque fold `fit_and_score` → `_prepared` ; `_fitter` ; `_choose_C` → `select_C` → `regularization.grouped_search` → `usable_folds` → `grouped_folds` ; (pour chaque C et chaque fold interne) `fit_logistic` → `regularization.bias_sigmas`, `group_bias_scale` ; `standardize` ; `_penalty` ; `Head.decision` ; `evaluate.average_precision` ; puis `fit_rows` → `fit_logistic` ; `Head.decision`.
- **`kit <détecteur> train`** : `cli.train` → `service.train_and_register` (`registre.check_deployable` pour chaque méthode demandée, la logistique par défaut) → une tête par cible du détecteur (`cibles.yaml` du détecteur, `labels.TARGET_CODES`) et par méthode, toutes sous la même version : `service._train_target` → `dataset.target_y` (un contre les autres) ; `oof_scores` (tête de la méthode) ; pour `logistic` : `train_head` → `select_C` ; `fit_logistic` ; `Head.save` ; pour une autre méthode : `registre.fit_deployable` → la fabrique `classiques.deploy_*` de la méthode ; `save` de la tête rendue (`Head`, `ArrayHead`, `JoblibHead` ou `GatedHead`) ; `service.write_regularization_path` (relit `head.meta`, si la tête a un chemin `cv_ap`).
- **`kit <détecteur> retrain`** : `cli.retrain` → `service.retrain` → `train_and_register` (comme `train`) ; `evaluate_frozen` → `load_head` → `Head.load` ; `Head.decision`.
- **`kit <détecteur> score`** : `cli.score` → `service.score_and_decide` (toutes les cibles, ou `--cible` ; `method` : la tête du registre, logistique par défaut) → `load_head` (une tête par cible) → `registre.load_saved_head` → `Head.load` (ou `ArrayHead.load`, `JoblibHead.load`, `GatedHead.load` selon le `format` du manifest) ; `service._decide` (décisions de chaque cible, sous son seuil) ; `Head.decision` (un appel par fichier du stock) ; avec `--fusion` : `fused_scores` → pour une entrée `head:<autre encodeur>` : `load_head` → `Head.load` ; `Head.decision`.
- **`kit <détecteur> evaluate`** : `cli.evaluate` → sans `--holdout` : `service.evaluate_holdout` → `oof_scores` (tête `logistic`) ; avec `--holdout` : `evaluate_holdout` → `train_head` → `select_C` ; `fit_logistic` ; puis `Head.decision` ; avec `--frozen` : `service.evaluate_frozen` → `load_head` → `Head.load` ; `Head.decision`.
- **`kit <détecteur> heads`** : `cli.heads` → `head_benchmark.run_head_benchmark` → `benchmark_data` → `load_tokens` → `pooling.as_grid` (si `token_grid`) ; `expand_methods` → `method_groups` (lit `losses.LOSSES`, `registre.CLASSIC_METHODS`, `registre.all_methods`) ou `head_methods` (lit `METHODS`, `registre.available`, `pooling.available_poolings`) ; pour chaque tête : `regularization.regularizer_for` ; `_inputs` → `pooling.pool` → `pooling.gem` ; `calibration_options` ; `oof_scores` → `fit_and_score`, ou `calibrated_fold_scores` → `choose_C` ; `fit_and_score` ; `regularization.usable_folds` ; `fit_and_score` ; `regularization.fold_platt`.
- **Dans `fit_and_score`, selon la tête** : `_scorer` → `registre.resolve` (champ `score` du registre) ; têtes classiques : `classiques.score_classic` → `fit_classic` → `choose_setting` → `regularization.grouped_search` → `_fit_once` ; `_fit_once` ; `decision`. `loss:<nom>` : `_fitter` → `_loss_fitter` → `losses.fit_loss` → `standardize` ; `losses._balanced` ; `losses.loss_and_grad`. `gated` : `regularization.fit_with_options` → `gated.fit_gated` → `import_torch`, `feature_scaling`, `balanced_bce`, `validation_criterion`, `optimise`, `dropout` ; `GatedHead.decision`. `proto_probe` : `pooling.flat_tokens` ; `proto_probe.fit_proto_probe` → `import_torch`, `attentive.standardised_tokens`, `balanced_bce`, `optimise` ; `ProtoProbeHead.decision` → `activations`. `attentive` : `pooling.flat_tokens` ; `fit_with_options` → `attentive.fit_attentive` → `standardised_tokens`. `cascade` : `cascade_scores` → `fit_logistic` ; `pooling.flat_tokens` ; `attentive.fit_attentive`. `multiclass` : `_choose_multiclass_C` → `grouped_search` → `fit_multiclass` ; `fit_multiclass` → `regularization.merge_rare_classes` ; `MulticlassHead.decision`. `dann` : `fit_with_options` → `dann.fit_dann`. `prototype` : `differential_prototype` ; `prototype_scores`. `knn…`, `exemplar…` : `neighbor_options` ; `knn_scores` ou `exemplar_scores` → `regularization.nearest_similarity`.
- **`kit <détecteur> heads-curve`** : `cli.heads_curve` → `head_benchmark.annotation_curve` → `benchmark_data` (→ `load_tokens`) ; `expand_methods` ; `regularizer_for` ; `_inputs` (→ `pooling.pool`) ; `choose_C` → `_fitter` ; `_prepared` ; `_choose_C` ; puis `fit_and_score` avec ce C.
- **`kit <détecteur> benchmark`** : `cli.benchmark` → `evaluation/benchmark.run_benchmark` → `benchmark_encoder` → `calibration_options` ; `probe_table` → `oof_scores` pour `knn`, `simple_prototype`, `prototype`, `logistic`, et `attentive` si le stock a des jetons.
- **`kit <détecteur> upstream-bench --encoder …`** : `cli.upstream_bench_command` → `service.upstream_bench` → `oof_scores` (tête `logistic`), une fois sans porte, une fois avec les portes de la combinaison si elle en a.
- **`kit <détecteur> fusion`** : `cli.fusion` → `service.train_fusion` → `load_head` → `Head.load` (seule la ligne du registre sert) ; `stacking.build_level1` → `_choose_C` ; `fit_logistic` ; `Head.decision` ; `OOFScores` ; pour chaque source `head:<encodeur>` : `stacking._secondary_head_oof` → `_choose_C` ; `fit_logistic` ; `Head.decision` ; puis `stacking.fused_oof` → `_fused` → `calibration_options` ; `fusion.fusion_model_oof` → `fusion._fold_calibration` (lit `FOLD_CALIBRATIONS`).
- **`kit <détecteur> fusion-bench`** : `cli.fusion_bench` → `stacking.fusion_benchmark` → `build_level1` (comme ci-dessus) ; `_fused` → `calibration_options` ; `fusion_model_oof`.
- **`kit <détecteur> ensemble --concat`** : `cli.ensemble` → `ensemble.concat_benchmark` → `oof_scores` (têtes `logistic` et `prototype` par défaut).
- **`kit <détecteur> anuraset heads`** : `cli.anuraset_heads` → `evaluation/anuraset.run_anuraset_heads` → `head_benchmark.expand_methods` ; `regularizer_for` ; `head_benchmark._inputs` ; `calibration_options` ; `oof_scores` (un fold par site).
- **`kit <détecteur> anuraset benchmark`** : `cli.anuraset_benchmark` → `run_anuraset_benchmark` → `calibration_options` ; `benchmark.probe_table` → `oof_scores`.
- **`kit <détecteur> anuraset campaign`** : `cli.anuraset_campaign` → `run_anuraset_campaign` → `run_anuraset_benchmark` ; `run_anuraset_heads`.
- **Programmes d'`anuraset/`** : `anuraset/calcul/global_bench.py` → `choose_C` ; `fit_and_score` (transfert par site ; avec `--tokens`, têtes `attentive`, `logistic:max`, `proto_probe` ; courbe d'amorçage avec `--curve`). `anuraset/calcul/bench.py` remplace `head.oof_scores` par une fonction qui garde les scores, puis appelle `run_anuraset_heads`. `anuraset/benchmarks/2026-09-29_anuraset_birdmae_base/amorcage.py` → `calibration_options` ; `oof_scores`.
- **Notebooks, têtes** : `notebooks/01_explorer_une_fenetre.ipynb` → `explore.corpus_prototypes` → `differential_prototype`. `notebooks/04_attention_jetons.ipynb` → `pooling.flat_tokens` ; `attention_map.attention_grid` → `pooling.as_grid`.

Second groupe, le traitement du signal, les baselines, le clustering, les jetons et la tête DANN :

- **`kit <détecteur> onsets`** : `cli.onsets` → `embedding/embed.select_recordings` ; avec `--subset benchmark` : `inputs/dataset.benchmark_subset` ; `inputs/labels.signals_of` (toutes les cibles) ou, avec `--cible`, `signal_of` ; `signal_processing.compute_onsets` → `core/ahead.ahead` → `prepare` (dans les fils) → `core/audio.load_audio` ; `recording_onsets` → `detect_onsets` → `band_envelope_db`. Puis, dans le fil principal : `store_onsets` → `core/db.utc_now`.
- **`kit <détecteur> embed`, avant la boucle** : `cli.embed` → `cli.upstream_chain` → `signal_processing.upstream_from_cfg` → `_upstream_section` ; `gate_threshold` (ou un `Upstream()` vide si `signal_processing.position` ne contient pas `upstream` et que `--upstream` n'est pas donné) ; `encoders.get_encoder` → `_with_transforms` → `upstream_from_cfg(only=…)` ; `UpstreamEncoder` → `Upstream.transform_tag` ; `embed.embed_recordings` → `Upstream.gate_tag` ; `stock_identity` (qui range `Upstream.gate_signal()`).
- **`kit <détecteur> embed`, pour chaque enregistrement, avec des portes** (une fois par cible, `Upstream.signals`) : `embed_recordings` → `signal_processing.load_onsets` ; à défaut `recording_onsets` → `detect_onsets` ; `gate_values` → `baselines.window_features` → `core/audio.resample`, `detect_onsets` ; `onset_counts` ; `Upstream.passes` → `gate_mask`. Avec des transformations : `UpstreamEncoder.embed` → `Upstream.transform` → `bandpass`, `denoise`.
- **`kit <détecteur> baselines`** : `cli.baselines` → `baselines.run_baselines` → `evaluation_windows` → `inputs/frozen.frozen_recordings` ; `inputs/dataset.benchmark_recordings` ; `embedding/grid.window_grid` ; `core/db.window_id_for` ; `inputs/dataset.training_set` ; `recordings_table`. Puis `read_windows` ; `window_features` → `core/audio.resample`, `_band_rows`, `signal_processing.detect_onsets` ; `inputs/dataset.folds_for` ; `evaluation/oof.labels_fingerprint` ; `oof_template_scores` → `evaluation/evaluate.grouped_folds` ; `note_patch` → `_band_profile` ; `_znorm` ; `template_scores` ; `evaluation/oof.oof_frame`, `save_oof` ; `evaluation/evaluate.evaluate`. Enfin `cli.baselines` → `write_baseline_report` → `evaluation/benchmark.to_markdown`.
- **`kit <détecteur> upstream-bench`, les portes** : `cli.upstream_bench_command` → `signal_processing.upstream_from_cfg` ; `service.upstream_bench` → sans encodeur `baselines.evaluation_windows`, avec `inputs/dataset.embedded_training_set` ; `service.window_gate_values` → `baselines.read_windows` ; `signal_processing.gate_values` ; `load_onsets` ; `onset_counts`. Puis `gate_sweep` → `gate_mask`, `_sweep_row`, `evaluation/evaluate.wilson_interval`. Avec un encodeur : `head.oof_scores` ; `apply_gate` ; `gate_mask` ; et si des portes sont actives : `service.window_gate_values` pour chaque cible de `Upstream.signals`, `Upstream.passes` en OU (la porte du stock, une cible suffit, comme `embed` : X8 du troisième tour de l'audit de portabilité) ; `head.oof_scores(gated=…)` ; `evaluation/evaluate.paired_bootstrap` sur des micros (`cluster_units`, X9) ; `Upstream.gate_tag`. Sans `--cible`, à plusieurs cibles, chaque cible l'une après l'autre (`cli._per_target`, X12) ; le rapport d'une cible dit que le balayage juge la porte de cette cible seule. Enfin le rapport `banc_<…>.md` : `baselines.brief_note_lines(…, gates=True)` puis `evaluation/benchmark.to_markdown`.
- Lot 10 de l'audit de portabilité (21/12/2026) (S8) : le cache des valeurs des portes (`paths.reports/upstream/gate_values[_<cible>].parquet`) porte, pour chaque fenêtre, une colonne `signal` : l'empreinte (12 caractères du SHA-1) des réglages du signal de la cible (`signal_of(cfg, cible)` : bande, flancs, durée des notes…). `service.window_gate_values` ne ressert que les valeurs calculées sous les mêmes réglages et sur la même piste ; un cache d'avant, sans empreinte, est recalculé une fois (avant : clé `window_id` seule, une bande changée resservait l'ancienne énergie).
- Relecture du lot 10 (21/12/2026) (S6) : `service.upstream_bench` pose `note_max_s` et `window_s` dans `sweep.attrs` ; le rapport `banc_<…>.md` commence par l'hypothèse « note brève » des portes `band_energy` et `band_contrast` (`brief_note_lines`), qui font le même calcul que les baselines (pic contre la médiane de la fenêtre) et peuvent arrêter une cible continue (Rain : 98 % de la pluie). La porte elle-même n'est pas changée.
- **`kit <détecteur> detector-bench`** : `cli.detector_bench` → `detectors.get_detector` ; `detectors/base.evaluate_detector` → `read_evaluation_audio` → `baselines.evaluation_windows`, `read_windows` ; pour `band_contrast` : `BandContrastDetector.score` → `baselines.window_features`.
- **`kit <détecteur> fusion`, côté traitement du signal** : `cli.fusion` → `service.train_fusion` → `combination/stacking.build_level1` → `signal_processing.load_onsets` ; `apply_gate` ; `recording_persistence` → `persistence_features` → `surrounded_by_positives` ; `stacking.signal_features` → `window_rhythm` → `rhythm_features` ; `onset_counts`. Puis `stacking.fused_oof` → `_fused` → `design_matrix` (`GATED_SCORE`) ; si l'emplacement contient `upstream` : `upstream_pass` → `onset_gates`, `gate_mask` ; `apply_gate`. Enfin `train_fusion` → `onset_gates` (rangé avec la fusion).
- **`kit <détecteur> fusion-bench`, côté traitement du signal** : `cli.fusion_bench` → `combination/stacking.fusion_benchmark` → `build_level1` (comme ci-dessus) ; `_fused` pour chaque emplacement et chaque méthode.
- **`kit <détecteur> score`, les portes** : `cli.score` → `service.score_and_decide` → `signal_processing.apply_gate` ; avec `--fusion` : `service.fused_scores` → `recording_persistence` ; `load_onsets` ; `stacking.signal_features` → `window_rhythm` ; si la fusion est placée en amont : `onset_counts` ; `gate_mask` ; `apply_gate`.
- **`kit <détecteur> evaluate`, `kit <détecteur> retrain`, les portes** : `service.evaluate_holdout` et `service.evaluate_frozen` → `signal_processing.apply_gate` (`retrain` passe par `evaluate_frozen`).
- **`kit <détecteur> cluster`** : `cli.cluster` → `service.run_clustering` → `cluster.cluster_embeddings` → `embedding/index.l2_normalize` ; `cluster_table` ; en mode `c1` : `c1_verdict` → `cluster_table`, `c0_summary` → `ami` ; en mode `c0` : `c0_summary` → `ami` ; `variance_partition`.
- **`kit <détecteur> pca`** : `cli.pca` → `service.run_pca_curve` → `cluster.pca_information_curve` → `lost` ; `components_for` ; puis `service.write_pca_curve`.
- **`kit <détecteur> select --method cluster`** (et le poste d'annotation, `annotation/app.py`) : `selection.select_candidates` → `cluster_candidates` → `cluster.cluster_embeddings` ; `NOISE`. **`kit <détecteur> cluster-label`** : `cli.cluster_label_command` → `selection.label_cluster` (`NOISE`).
- **`kit <détecteur> select --method gaps`** : `selection.select_candidates` → `gap_candidates` → `signal_processing.surrounded_by_positives` (rayon `signal_processing.gap_radius_s`, repli `GAP_RADIUS_S`).
- **Tout ce qui dresse le jeu d'apprentissage** (`train`, `benchmark`, `heads`, `tokens`, `fusion`, `baselines`…) : `inputs/dataset.training_set` → `suspect_false_negatives` → `signal_processing.surrounded_by_positives`. (L'ancien tirage des négatifs présumés, `paired_negatives` → `draw_same_recording`, est retiré au n° 231.)
- **`kit <détecteur> tokens`** : `cli.tokens` → `service.compute_tokens` → `attentive.TokenStore` ; `TokenStore.read` (fenêtres déjà faites) ; pour chaque enregistrement : `encoder.embed_tokens` ; `TokenStore.write` → `read`.
- **`kit <détecteur> benchmark`, la sonde attentive** : `cli.benchmark` → `evaluation/benchmark.run_benchmark` → `benchmark_encoder` → `attentive.TokenStore.load` → `read` ; `probe_table` → `head.oof_scores(method="attentive")` (seulement si les jetons existent) → `fit_and_score` → `regularization.fit_with_options` → `attentive.fit_attentive` → `regularization.optimise` ; `AttentiveHead.decision` → `_softmax`.
- **`kit <détecteur> heads`, têtes `attentive`, `cascade` et `dann`** : `cli.heads` → `evaluation/head_benchmark.run_head_benchmark` → `benchmark_data` → `load_tokens` → `attentive.TokenStore.load` ; `head.oof_scores` → `fit_and_score` ; tête `attentive` : `fit_with_options` → `fit_attentive` ; tête `cascade` : `head.cascade_scores` → `fit_attentive` ; tête `dann` : `fit_with_options` → `dann.fit_dann` → `regularization.grad_reverse`, `dann_strength`, `optimise` ; `DannHead.decision` → `representation`. **`kit <détecteur> heads-curve`** : `head_benchmark.annotation_curve` → `benchmark_data` ; `head.fit_and_score` (mêmes branches).
- **Notebooks, traitement du signal et jetons** (repérés par une recherche dans le texte des `.ipynb`, non exécutés) : `01_explorer_une_fenetre.ipynb` (`rhythm_features`, `upstream_from_cfg`, et par `exploration/explore.py` : `gate_values`, `Upstream`, `gate_threshold`, `detect_onsets`) ; `03_traitement_du_signal.ipynb` (`evaluation_windows`, `GATES`, `gate_mask`, `gate_sweep`, `gate_threshold`, `service.window_gate_values`) ; `04_attention_jetons.ipynb` (`AttentiveHead.load`, `attention`, `decision`, `fit_attentive`).
- **Rien dans `anuraset/`, `scripts/` ni `documentation/`** n'importe ces sept fichiers (Grep sur `kit.heads` et `signal_processing` dans leurs `.py`).

## `head.py` : les têtes sur embeddings et leur validation croisée

Rassemble les têtes courtes (recherche par l'exemple, prototypes, kNN, logistique, LDA, multi-classes, cascade), la fonction qui apprend n'importe quelle tête sur des fenêtres d'entraînement puis note des fenêtres de test (`fit_and_score`), et la validation croisée par micro bâtie dessus (`oof_scores`). Lit : rien dans la base ni dans le stock ; tout arrive en tableaux numpy. Seule `Head.load` lit deux fichiers. Écrit : seulement `Head.save`, soit `weights.npz` et `manifest.json` dans le dossier qu'on lui donne (pour `kit <détecteur> train` : `paths.models/head/<encodeur>-<version>`, d'après `service.head_directory`). Utilisé par `kit <détecteur> train`, `retrain`, `score`, `evaluate`, `heads`, `heads-curve`, `benchmark`, `upstream-bench`, `fusion`, `fusion-bench`, `ensemble --concat`, `anuraset heads`, `anuraset benchmark`, `anuraset campaign`, et par trois programmes d'`anuraset/`. Tests : [`tests/heads/test_head.py`](../../tests/heads/test_head.py) ; d'autres fichiers passent aussi par ce code : [`test_regularization.py`](../../tests/heads/test_regularization.py), [`test_new_heads.py`](../../tests/heads/test_new_heads.py), [`test_attentive.py`](../../tests/heads/test_attentive.py), [`test_gated.py`](../../tests/heads/test_gated.py), [`test_losses.py`](../../tests/heads/test_losses.py), [`test_proto_probe.py`](../../tests/heads/test_proto_probe.py), et hors de `tests/heads/` : `tests/evaluation/test_head_benchmark.py` (exemplar, médoïde, cascade, tête inconnue), `tests/embedding/test_upstream.py`.

#### `oof_scores(X, y, groups, n_splits=5, method="logistic", C_grid=None, seed=0, gated=None, assignment=None, tokens=None, cascade_fraction=0.2, regularizer=None, calibration=None, calibration_splits=3)` — [head.py:867](head.py#L867)

- Quand : chaque fois qu'il faut noter une tête sur des fenêtres qu'elle n'a pas apprises. 7 fonctions de `kit/` : [`service.train_and_register`](../service.py#L402) (les scores qui fixent le seuil), [`service.evaluate_holdout`](../service.py#L2185) (sans site tenu à l'écart), [`service.upstream_bench`](../service.py#L3668) (deux appels : sans porte, puis avec les portes), [`head_benchmark.run_head_benchmark`](../evaluation/head_benchmark.py#L302), [`benchmark.probe_table`](../evaluation/benchmark.py#L80), [`anuraset.run_anuraset_heads`](../evaluation/anuraset.py#L349), [`ensemble.concat_benchmark`](../combination/ensemble.py#L217). Hors du paquet : `anuraset/benchmarks/2026-09-29_anuraset_birdmae_base/amorcage.py` et `anuraset/calcul/bench.py`. Dans les tests : 24 fonctions de 8 fichiers.
- Reçoit : les embeddings (ou les jetons pour `attentive` et `proto_probe`), les labels, le micro de chaque fenêtre, le nombre de folds, le nom de la tête, la grille de C, les fenêtres arrêtées par une porte (`gated`), l'affectation commune des micros aux folds (`assignment`), les jetons (pour `cascade`), un régularisateur, le mode de recalibration. Renvoie : un `OOFScores`.
- Fait : 1. met `X` en `float32` (des jetons en `float16`, tels que `TokenStore.load` les rend, restent en `float16` : chaque tête ne convertit que les fenêtres de son fold, B6 de l'audit de portabilité), `y` en entiers ; sans `gated`, aucune fenêtre n'est arrêtée ; 2. découpe en folds par micro avec [`evaluate.grouped_folds`](../evaluation/evaluate.py#L31) : avec `assignment`, les folds sont ceux de l'affectation ; sans, un tirage stratifié qui ne coupe jamais un micro en deux ; 3. pour chaque fold, retire de l'entraînement les fenêtres arrêtées, puis appelle `fit_and_score` (ou `calibrated_fold_scores` si `calibration` est donné) et range les scores des fenêtres de test ; 4. à la fin, toute fenêtre arrêtée reçoit `GATED_SCORE` (−1 000 000, défini dans `signal_processing.py`), dans les scores et dans `raw`.
- Détails qui ne se voient pas : une fenêtre arrêtée du fold de test est quand même notée par la tête, puis son score est écrasé à l'étape 4. `n_splits` sert deux fois : pour les folds et pour la validation interne qui choisit C. Il peut valoir `"lomo"` (un fold par micro positif, géré par `grouped_folds`), bien que la signature annonce un entier. Sans `C_grid`, les têtes à C prennent C = 1. Moins de deux micros : `grouped_folds` lève « au moins deux groupes sont nécessaires pour une validation groupée » ; un micro absent de `assignment` : « groupes sans fold dans l'affectation ».
- Pourquoi (docstring) : pour `logistic`, le C est choisi dans chaque fold sur les seules données d'entraînement ; une fenêtre arrêtée n'est jamais apprise.

#### `OOFScores` — [head.py:38](head.py#L38)

- Ce que rend `oof_scores` : `values` (un score par fenêtre), `folds` (les couples entraînement / test), `method` (le nom de la tête), `raw` (les scores d'avant la recalibration par fold, `None` sans recalibration). Objet figé (`frozen=True`).
- Quand : construit par `oof_scores`, par [`stacking.build_level1`](../combination/stacking.py#L200) (scores de la tête logistique, champ `Level1.head`), et dans `combination/fusion.py` par `fusion_oof` et [`fusion_model_oof`](../combination/fusion.py#L420). Ses `folds` sont relus par `regularization.fold_ids` pour savoir dans quel fold chaque fenêtre a été notée.
- Pourquoi (docstring) : chaque score vient d'un modèle entraîné sans le micro de la fenêtre ; « seul type accepté en entrée de la fusion » (voir l'écart n° 5).

#### `fit_and_score(method, X, y, groups, train, test, C=None, C_grid=None, n_splits=5, seed=0, tokens=None, cascade_fraction=0.2, regularizer=None)` — [head.py:663](head.py#L663)

- Quand : c'est la brique commune. Appelée par `oof_scores` (une fois par fold), par `calibrated_fold_scores` (le fold, puis chaque fold interne), par [`head_benchmark.annotation_curve`](../evaluation/head_benchmark.py#L615) (une fois par tête, cible, tirage et k) et par `anuraset/calcul/global_bench.py` (transfert d'un site à l'autre et courbe d'amorçage).
- Reçoit : le nom de la tête, toutes les fenêtres (`X`, `y`, `groups`), les numéros de ligne d'entraînement (`train`) et de test (`test`), un C imposé ou `None`. Renvoie : un score par fenêtre de `test`.
- Fait : 1. `_prepared` applique les régularisations à `X` et rend les poids des fenêtres d'entraînement et les options de la logistique (rien de tout cela sans régularisateur) ; 2. avec un régularisateur, la grille de C passe par `regularizer.grid` (R76 : grille plus fine) ; 3. pour une tête à C (`_fitter` en rend l'ajustement) et sans C imposé, `_choose_C` choisit C sur `train` ; 4. `_scorer` trouve l'ajustement + score de la tête (champ `score` du registre, `score_linear` pour `loss:<nom>`, `score_neighbors` pour les variantes à k voisins) ; il reçoit un `Fold` (tout ce qui précède) et rend les scores de `test`, selon le tableau ci-dessous. Depuis le lot 2-D (registre), la chaîne de `if` est découpée en fonctions `score_*`, code inchangé : scores hors-fold identiques au bit près pour les 22 têtes et variantes vérifiées (avec et sans recalibration par fold), sauf `proto_probe` recalibrée (écart 2 corrigé).

| `method` | Ce qui est fait |
|---|---|
| `logistic`, `logistic_to_prototype`, `loss:<nom>`, têtes à C du registre (`logistic_l1`, `logistic_elasticnet`, `svm_linear`, `ridge`) — `score_linear` | La tête est ajustée au C retenu, avec les poids et les options du régularisateur (`logistic_to_prototype` ne reçoit que les poids). Si le régularisateur porte R81 : `regularization.with_pseudo_labels` (des fenêtres non annotées très bien notées rejoignent l'entraînement) ; sinon, s'il porte R79 : `regularization.bagged` (moyenne de têtes apprises sur des tirages de micros). Score : `decision`. |
| `multiclass` | Demande les classes des fenêtres dans `regularizer.context.classes`, sinon `ValueError` « multiclass : classes des fenêtres manquantes (Context.classes) ». Effectif minimal d'une classe : réglage `min_count` de R67 (10). C choisi par `_choose_multiclass_C` s'il n'est pas imposé, puis `fit_multiclass`. |
| `lda_shrunk` | `lda_shrunk_scores`, sans C ni poids. |
| `gated` | [`fit_with_options`](regularization/torch_training.py#L361) autour de [`gated.fit_gated`](gated.py#L72), avec `regularizer.torch_options()`. |
| `dann` | Sans régularisateur : `ValueError` « dann : micros des fenêtres et réglages R66 manquants… » (avant le registre : `AttributeError`). Sinon `fit_with_options` autour de `dann.fit_dann` ; le « domaine » à effacer est le groupe du contexte (`regularizer.context.groups`). |
| `prototype` | `differential_prototype` sur les positifs et les négatifs de `train`, puis `prototype_scores`. |
| `attentive` | `X` contient les jetons ; `pooling.flat_tokens` les met à plat ; avec R47 (`shrink`), le C de la logistique de départ est choisi par `_choose_C` sur la moyenne des jetons ; puis `fit_with_options` autour de `attentive.fit_attentive`. |
| `proto_probe` | `X` contient les jetons ; [`proto_probe.fit_proto_probe`](proto_probe.py#L55) avec la seule graine, tous ses autres réglages par défaut. |
| `cascade` | Demande `tokens`, sinon `ValueError` « cascade demande les jetons de l'encodeur (kit <détecteur> tokens --encoder …) » (`attentive.TOKENS_HINT`, X4 ; avant : « tokens=… ») ; `cascade_scores`. |
| `exemplar`, `exemplar_medoid`, `simple_prototype` | `exemplar_scores`, `medoid_scores`, `simple_prototype_scores`, avec les seuls positifs de `train`. |
| `knn` | `knn_scores` avec k = 1. |
| `knn:k=5`, `exemplar:k=3`, `knn:k=5:w` | `neighbor_options` lit le nom, puis `knn_scores` ou `exemplar_scores` avec k voisins (`:w` : moyenne pondérée). |
| têtes classiques (`lda`, `qda`, `gaussian_nb`, `nearest_centroid`, `mlp`, `svm_rbf`, `decision_tree`, `random_forest`, `extra_trees`, `gradient_boosting`, `adaboost`) | [`classiques.score_classic`](classiques.py#L449) : réglage choisi sur `train` seul, tête apprise sur `train`, `decision` sur `test`. |
| autre | `ValueError` « méthode inconnue : … (connues : `ALL_METHODS` ; variantes knn:k=5, exemplar:k=3, knn:k=5:w, loss:<perte>) ». |

- Cas limite : par le benchmark, `dann` et `multiclass` reçoivent toujours un régularisateur (`CONTEXT_HEADS` dans `regularization/names.py`) ; appelées sans, elles lèvent chacune un `ValueError` explicite.
- `Fold` ([head.py:614](head.py#L614)) : ce que reçoit l'ajustement + score d'une tête : `method`, `X` (après régularisations), `y`, `groups`, `train`, `test`, `C`, `C_grid`, `n_splits`, `seed`, `tokens`, `cascade_fraction`, `regularizer`, `sw`, `fit_kw`, `fitter` ; `Xtr` et `ytr` en propriétés.
- `_scorer(method)` ([head.py:651](head.py#L651)) : la fonction `score_*` de la tête ; `_unknown(method)` ([head.py:644](head.py#L644)) fabrique le `ValueError` « méthode inconnue ».
- `score_linear`, `score_multiclass`, `score_lda_shrunk`, `score_gated`, `score_dann`, `score_prototype`, `score_attentive`, `score_proto_probe`, `score_cascade`, `score_exemplar`, `score_medoid`, `score_simple_prototype`, `score_knn`, `score_neighbors` ([head.py:714](head.py#L714) à [head.py:859](head.py#L859)) : une par ligne du tableau, nommées dans le champ `score` du registre ; `_torch_options(f)` ([head.py:764](head.py#L764)) : `regularizer.torch_options()` ou `{}`.
- Pourquoi (docstring) : brique commune de la validation croisée et de la courbe selon le nombre d'annotations ; les transformations du régularisateur sont ajustées sur `train` seulement.
- `_prepared(X, y, train, regularizer, seed)` ([head.py:574](head.py#L574)) : sans régularisateur rend `(X, None, {})` ; sinon [`regularizer.prepare`](regularization/assembly.py#L256).
- `_fitter(method)` ([head.py:545](head.py#L545)) : la fonction d'ajustement d'une tête à C : celle de `FITTERS`, ou pour `loss:<nom>` celle que fabrique `_loss_fitter` ; `None` pour une tête sans C.
- `_loss_fitter(name)` ([head.py:536](head.py#L536)) : rend une fonction qui appelle [`losses.fit_loss`](losses.py#L69) avec `loss=name`.
- `_choose_C(X, y, groups, C_grid, n_splits, seed, fitter=None, **fit_kw)` ([head.py:566](head.py#L566)) : si la grille a plusieurs valeurs et l'entraînement au moins deux groupes, le C de `select_C` ; sinon la première valeur de la grille, ou 1 sans grille. Aussi importée par `combination/stacking.py` (`build_level1`, `_secondary_head_oof`).
- `_choose_multiclass_C(X, y, classes, groups, C_grid, n_splits, seed, sw, min_count)` ([head.py:552](head.py#L552)) : même logique pour la tête multi-classes, jugée sur la précision moyenne (AP) d'A. blanci avec `regularization.grouped_search`.
- `fit_rows(rows, weights)` ([head.py:720](head.py#L720)), fonction interne : ajuste la tête sur les lignes données ; c'est elle que `bagged` rappelle à chaque tirage.

#### `METHODS`, `ALL_METHODS` et `FITTERS` — [head.py:533](head.py#L533)

- `METHODS` : `registre.METHODS`, les 14 noms de têtes d'avant le template (champ `default` du registre), dans cet ordre : `exemplar_medoid`, `exemplar`, `knn`, `simple_prototype`, `prototype`, `logistic`, `logistic_to_prototype`, `lda_shrunk`, `gated`, `dann`, `multiclass`, `attentive`, `proto_probe`, `cascade`. Lu par [`head_benchmark.head_methods`](../evaluation/head_benchmark.py#L151) pour dresser la liste par défaut de `kit <détecteur> heads`, inchangée. Les variantes `knn:k=…`, `exemplar:k=…`, `loss:<nom>` et `logistic:<pooling>` n'y figurent pas, ni les têtes classiques.
- `ALL_METHODS` ([head.py:532](head.py#L532)) : tout le registre, têtes classiques comprises ; cité dans le message « méthode inconnue ».
- `FITTERS` ([head.py:533](head.py#L533)) : `registre.FITTERS`, une vue {tête à C : ajustement} résolue à la lecture : `logistic` et `cascade` → `fit_logistic`, `logistic_to_prototype` → `fit_logistic_to_prototype`, `logistic_l1` → `classiques.fit_logistic_l1`, `logistic_elasticnet` → `classiques.fit_logistic_elasticnet`, `svm_linear` → `classiques.fit_svm_linear`, `ridge` → `classiques.fit_ridge`. Lu par `_fitter` seulement.

#### `choose_C(method, X, y, groups, rows, C_grid, n_splits=5, seed=0, regularizer=None)` — [head.py:581](head.py#L581)

- Quand : pour choisir C une fois, avant plusieurs appels à `fit_and_score` avec ce C imposé : `calibrated_fold_scores`, [`head_benchmark.annotation_curve`](../evaluation/head_benchmark.py#L615) (une fois par cible, sur les autres cibles), `anuraset/calcul/global_bench.py`.
- Reçoit : le nom de la tête, toutes les fenêtres et les lignes `rows` sur lesquelles choisir. Renvoie : le C retenu, ou `None` pour une tête sans ajustement à C (prototypes, kNN, `multiclass`, têtes torch…).
- Fait : `_fitter` ; grille de R76 s'il y a un régularisateur ; `_prepared` sur `rows` ; `_choose_C` sur ces lignes, avec les poids et les options du régularisateur.

#### `select_C(X, y, groups, C_grid, n_splits=5, seed=0, fitter=None, sample_weight=None, with_se=False, **fit_kw)` — [head.py:468](head.py#L468)

- Quand : appelée par `train_head` et par `_choose_C`.
- Reçoit : les fenêtres d'entraînement, la grille de C, l'ajustement à utiliser (`fit_logistic` par défaut). Renvoie : `(C retenu, {C: AP moyenne})`, et avec `with_se` aussi `{C: erreur type de cette moyenne}`.
- Fait : [`regularization.grouped_search`](regularization/selection.py#L98) découpe l'entraînement en folds internes par micro (ceux dont l'entraînement et le test ont les deux classes) ; pour chaque C et chaque fold interne, une tête est ajustée sur l'un et sa précision moyenne (AP) mesurée sur l'autre ; `pick` retient ensuite une valeur selon la règle `head.selection_rule`.
- Détails : avec la règle par défaut `one_se`, la valeur retenue est le plus petit C dont l'AP moyenne est à moins d'une erreur type de la meilleure (`regularization/selection.py`). La règle est posée au démarrage de chaque commande par [`cli.main`](../cli.py#L286), qui appelle `regularization.configure`. Si rien n'a pu être jugé (un seul micro, aucun fold interne avec les deux classes), le C rendu est la première valeur de la grille, soit 0,001 avec `config/default.yaml`, et les AP rendues sont `nan`.

#### `fit_logistic(X, y, C, seed=0, sample_weight=None, l1_ratio=0.0, bias_columns=0, bias_scale=1.0, bias_levels=None, glmm_grid=None)` — [head.py:254](head.py#L254)

- Quand : c'est l'ajustement de la tête retenue. Appelée par `train_head` (la tête que `kit <détecteur> train` enregistre), par `select_C` (ajustement par défaut), par `cascade_scores` (premier étage), par `fit_and_score` à travers `FITTERS`, par [`stacking.build_level1`](../combination/stacking.py#L200) et [`stacking._secondary_head_oof`](../combination/stacking.py#L281) (une tête par fold pour la fusion), et par [`torch_training.logistic_start`](regularization/torch_training.py#L326) (point de départ de l'attentive, R47).
- Reçoit : les fenêtres d'entraînement et C (plus C est petit, plus la tête est bridée). Renvoie : un `Head`.
- Fait, cas ordinaire : 1. `standardize` centre et réduit chaque dimension de l'embedding ; 2. une régression logistique de scikit-learn à classes équilibrées (`class_weight="balanced"` : positifs et négatifs pèsent autant malgré leur nombre) est ajustée, avec `sample_weight` s'il est donné ; 3. les poids, le biais, la moyenne et l'échelle sont rangés en `float32` dans un `Head`, avec `meta = {"C": C}`, plus `l1_ratio` s'il n'est pas nul, plus `group_biases` et `bias_scale` s'il y a des colonnes de biais.
- Fait, avec des colonnes de biais (R37) : les `bias_columns` dernières colonnes de `X` sont des indicatrices de micro, ajoutées par le régularisateur ; leur échelle vaut σ / √C (`regularization.bias_sigmas`, `group_bias_scale`). Si un σ vaut `"glmm"`, [`regularization.glmm_scales`](regularization/glmm.py#L63) essaie les σ de `glmm_grid` (à défaut `GLMM_GRID`) en rappelant `fit_logistic` (fonction interne `fit_with`, [head.py:275](head.py#L275)), garde le meilleur, et la tête rendue porte `meta["glmm_evidence"]`.
- `_penalty(l1_ratio)` ([head.py:215](head.py#L215)) : les arguments de pénalité pour scikit-learn. `l1_ratio` nul : la pénalité L2 par défaut, 2 000 itérations au plus. Sinon : solveur `saga`, 5 000 itérations, et `penalty="elasticnet"` seulement avant scikit-learn 1.8, où cet argument devient déprécié (docstring). `_SKLEARN` ([head.py:212](head.py#L212)) : la version de scikit-learn, lue une fois à l'import.

#### `standardize(X, bias_columns=0, bias_scale=1.0)` — [head.py:226](head.py#L226)

- Quand : appelée par `fit_logistic` et par [`losses.fit_loss`](losses.py#L69).
- Reçoit : les fenêtres. Renvoie : `(X standardisé, moyenne, échelle)`, tels que `(X − moyenne) / échelle` redonne la même chose : c'est ce que refait `Head.decision`.
- Fait : calcule la moyenne et l'écart-type de chaque dimension (`StandardScaler`) ; une dimension constante garde l'échelle 1. Les `bias_columns` dernières colonnes ne sont pas standardisées : moyenne 0, échelle `1 / bias_scale`, donc elles sont multipliées par `bias_scale` (une valeur, ou une par colonne).
- Pourquoi (docstring) : avec `bias_scale = σ / √C`, le biais d'un micro est pénalisé comme s'il suivait une loi normale d'écart-type σ, quel que soit C ; σ petit : biais proches de 0 ; σ grand : un biais libre par micro.

#### `Head` — [head.py:177](head.py#L177)

- La tête logistique telle qu'elle sert après l'entraînement : `mean`, `scale` (la standardisation), `coef` (un poids par dimension), `intercept` (le biais), `meta` (un dictionnaire libre). Construite par `fit_logistic`, `fit_logistic_to_prototype`, `losses.fit_loss` et `Head.load`.
- `decision(X)` ([head.py:186](head.py#L186)) : le score, `((X − mean) / scale) · coef + intercept`, en numpy. Appelée sur une tête relue du disque par [`service.score_and_decide`](../service.py#L1149), [`service.evaluate_frozen`](../service.py#L2542) et [`service.fused_scores`](../service.py#L2845) ; sur une tête juste apprise par `service.evaluate_holdout`, `stacking.build_level1`, `stacking._secondary_head_oof`, et dans ce fichier.
- `predict_proba(X)` ([head.py:191](head.py#L191)) : le score ramené entre 0 et 1 par la fonction logistique (`scipy.special.expit`, qui ne déborde pas sur −1 000 000 d'après le commentaire). Aucun appelant hors de `tests/heads/test_head.py`.
- Pourquoi (docstring du fichier) : la tête retenue est rangée sans pickle (JSON et npz) et calculée en numpy : elle se recharge sur n'importe quelle machine, quelle que soit la version de scikit-learn.

#### `Head.save(directory)` — [head.py:196](head.py#L196)

- Quand : une fois par entraînement, dans [`service.train_and_register`](../service.py#L402) ; aucun autre appelant hors tests.
- Écrit : crée le dossier au besoin ; `weights.npz` (`mean`, `scale`, `coef`) ; `manifest.json` (`intercept` puis tout `meta`, indenté, en UTF-8).
- Détail : pour `kit <détecteur> train`, `meta` contient à ce moment `C` (posé par `fit_logistic`), `cv_ap`, `cv_se`, `n_pos`, `n_neg`, `seed` (posés par `train_head`), puis ce qu'ajoute `train_and_register` : `encoder_id`, `version`, `target` (la cible de la tête), `threshold`, `threshold_id`, `min_precision`, `recall_at_threshold`, `crossfit_recall`, `crossfit_precision`, `threshold_benchmark`, `benchmark_prevalence`, `prevalence`, `expected_precision`, `platt`, `trained_at`, `frozen_excluded`.

#### `Head.load(directory)` — [head.py:204](head.py#L204)

- Quand : un seul appelant, [`service.load_head`](../service.py#L874), qui retrouve le dossier dans la table `models`. `load_head` est elle-même appelée par `score_and_decide`, `make_queue`, `evaluate_frozen`, `train_fusion`, `fused_scores`, `adopt_head`, `activity_curves` (toutes dans `service.py`) et par `annotation/selection._head_model`.
- Fait : relit `weights.npz` et `manifest.json` ; `intercept` est retiré du manifeste, tout le reste devient `meta`.

#### `train_head(X, y, groups, C_grid, seed=0, gated=None)` — [head.py:498](head.py#L498)

- Quand : pour la tête qui sera gardée : [`service.train_and_register`](../service.py#L402) (commandes `train` et `retrain`) et [`service.evaluate_holdout`](../service.py#L2185) (tête apprise hors des sites tenus à l'écart).
- Reçoit : toutes les fenêtres étiquetées, leur micro, la grille de C, les fenêtres arrêtées. Renvoie : un `Head`.
- Fait : 1. écarte les fenêtres arrêtées par une porte (embedding nul) ; 2. `select_C` avec `with_se=True` et 5 folds internes (valeur par défaut de `select_C`, voir l'écart n° 4) ; 3. `fit_logistic` sur toutes les fenêtres au C retenu ; 4. ajoute à `meta` : `cv_ap` et `cv_se` (AP moyenne et erreur type pour chaque C, clés en texte), `n_pos`, `n_neg`, `seed`.
- Détail : `cv_ap`, `cv_se` et `C` sont relus par [`service.write_regularization_path`](../service.py#L825), qui en fait le CSV et la figure `chemin_C_<encodeur>_<version>`.

#### `differential_prototype(E_pos, E_neg_paired)` — [head.py:53](head.py#L53)

- Quand : tête `prototype` de `fit_and_score` ; [`explore.corpus_prototypes`](../exploration/explore.py#L600), que seul le notebook `notebooks/01_explorer_une_fenetre.ipynb` appelle.
- Reçoit : les embeddings des positifs et ceux des négatifs (annotés depuis le n° 231 ; le paramètre garde son ancien nom `E_neg_paired`). Renvoie : `(w, b)`.
- Fait : ramène chaque embedding à la norme 1, calcule le vecteur moyen des positifs et celui des négatifs ; `w` est leur différence ; `b` place le score 0 à mi-chemin des deux moyennes.
- Pourquoi (docstring) : avec des négatifs annotés des mêmes micros, la différence retire le fond sonore commun aux deux.

#### `prototype_scores(X, w, b)` — [head.py:132](head.py#L132)

- Quand : dans `fit_and_score`, tête `prototype`, seul appelant hors tests.
- Renvoie : `X` ramené à la norme 1, multiplié par `w`, plus `b`.
- À ne pas confondre : `exploration/explore.py` a sa propre fonction du même nom (`prototype_scores(X, prototypes)`, ligne 633), qui ne passe pas par celle-ci.

#### `simple_prototype_scores(E_pos, X)` — [head.py:64](head.py#L64)

- Quand : tête `simple_prototype` de `fit_and_score`, seul appelant hors tests.
- Renvoie : la similarité cosinus de chaque fenêtre au vecteur moyen des positifs ; aucun négatif n'intervient.
- Pourquoi (docstring) : l'écart avec le prototype différentiel mesure le fond sonore capté par l'embedding : si retrancher la moyenne des négatifs aide beaucoup, les positifs se ressemblent surtout par leur ambiance.

#### `exemplar_scores(E_pos, X, k=1, weighted=False)` — [head.py:74](head.py#L74)

- Quand : têtes `exemplar` et `exemplar:k=…` de `fit_and_score`.
- Renvoie : pour chaque fenêtre, sa similarité cosinus au positif d'entraînement le plus proche (k = 1), ou la moyenne sur les k plus proches ([`regularization.nearest_similarity`](regularization/neighbors.py#L10)), pondérée par l'inverse de la distance avec `weighted`.
- Pourquoi (docstring) : aucun apprentissage, aucun négatif ; c'est ce que donne une requête « trouve-moi des fenêtres comme celles-ci ».

#### `medoid_scores(E_pos, X)` — [head.py:85](head.py#L85)

- Quand : tête `exemplar_medoid` de `fit_and_score`, seul appelant hors tests.
- Fait : choisit le positif le plus central (celui dont la similarité cosinus moyenne à tous les positifs, lui compris, est la plus grande), puis rend la similarité de chaque fenêtre à ce seul exemple.
- Pourquoi (docstring) : ce qu'on a en arrivant sur un nouveau site avec un seul chant validé.

#### `knn_scores(X_train, y_train, X, k=1, weighted=False)` — [head.py:136](head.py#L136)

- Quand : têtes `knn` et `knn:k=…` de `fit_and_score`, seul appelant hors tests.
- Renvoie : pour chaque fenêtre, similarité à ses k positifs les plus proches moins similarité à ses k négatifs les plus proches.
- Fait : `ValueError` « la marge kNN exige des positifs et des négatifs dans l'entraînement » s'il manque une classe ; similarités cosinus ; `nearest_similarity` dans chaque classe.
- Pourquoi (docstring) : les voisins sont pris dans chaque classe séparément, car un vote parmi les k plus proches toutes classes confondues serait écrasé par la vingtaine de négatifs par positif.

#### `neighbor_options(method)` — [head.py:162](head.py#L162)

- Quand : à la fin de `fit_and_score`, pour un nom qui n'est aucune des têtes connues.
- Renvoie : `("knn", 5, True)` pour `knn:k=5:w` ; `None` si le nom n'a pas la forme `knn:k=<n>` ou `exemplar:k=<n>`, suivie ou non de `:w` (expression `_NEIGHBORS`, [head.py:159](head.py#L159)). k = 0 lève « k doit valoir au moins 1 ».

#### `fit_logistic_to_prototype(X, y, C, seed=0, sample_weight=None)` — [head.py:317](head.py#L317)

- Quand : tête `logistic_to_prototype` (R30), par `FITTERS` ; aucun appel direct hors tests.
- Renvoie : un `Head`, avec `meta = {"C", "shrink_to": "differential_prototype", "prototype_scale"}`.
- Fait : 1. standardise `X` ; 2. calcule la direction `u` qui va de la moyenne des négatifs à celle des positifs, ramenée à la norme 1 ; 3. ajuste une logistique à une seule variable (la projection de chaque fenêtre sur `u`) pour obtenir l'ampleur α et le biais de départ ; le point de départ est `w₀ = α·u` ; 4. minimise avec L-BFGS (scipy, 2 000 itérations au plus) la perte logistique à classes équilibrées multipliée par C, plus la moitié du carré de l'écart entre `w` et `w₀`.
- Détails : `seed` n'est pas utilisé dans le corps de la fonction. Le code ne regarde pas si l'optimiseur a convergé (`result.success` n'est pas lu).
- Pourquoi (docstring) : la pénalité ordinaire tire les poids vers 0 ; ici elle les tire vers le prototype différentiel. C petit : la tête est le prototype mis à l'échelle ; C grand : la logistique libre.

#### `lda_shrunk_scores(X_train, y_train, X)` — [head.py:378](head.py#L378)

- Quand : tête `lda_shrunk` (R31) de `fit_and_score`, seul appelant hors tests.
- Fait : analyse discriminante linéaire de scikit-learn (`solver="lsqr"`, `shrinkage="auto"`, rétrécissement de Ledoit-Wolf) ajustée sur l'entraînement ; rend sa `decision_function` sur `X`. Pas de standardisation, pas de C, et les poids des fenêtres du régularisateur ne lui sont pas passés.
- Pourquoi (docstring) : aucun réglage à choisir ; le degré de rétrécissement est calculé sur les données, entre le prototype différentiel et la LDA complète.

#### `fit_multiclass(X, classes, C, seed=0, sample_weight=None, min_count=10)` — [head.py:437](head.py#L437)

- Quand : tête `multiclass` (R67) de `fit_and_score`, et dans `_choose_multiclass_C`.
- Reçoit : les fenêtres et la classe de son de chacune (`blanci`, `amphibien`, `oiseau`, `fond`…). Renvoie : un `MulticlassHead`, avec dans `meta` le C et l'effectif de chaque classe.
- Fait : 1. [`regularization.merge_rare_classes`](regularization/classes.py#L85) verse dans `autre` les classes de moins de `min_count` fenêtres (hors `blanci`), et `autre` dans `fond` si elle reste sous ce seuil ; 2. standardise ; 3. ajuste une régression logistique à plusieurs classes, équilibrées, 2 000 itérations au plus.
- Pourquoi (docstring) : la tête apprend à distinguer toutes les classes de sons, pas seulement « A. blanci ou non », pour que la frontière se place sur ce qui est propre à A. blanci.

#### `MulticlassHead` — [head.py:393](head.py#L393)

- Champs : `mean`, `scale`, `coef` (une ligne par classe, ou une seule ligne à deux classes), `intercept`, `classes`, `meta`. Pas de `save` ni de `load` : cette tête ne vit que le temps d'un benchmark.
- `decision(X)` ([head.py:418](head.py#L418)) : le score d'A. blanci contre toutes les autres classes réunies, calculé sur les logits sans passer par la probabilité. La classe cherchée est le texte `"blanci"` ; son absence de `classes` lève l'erreur `ValueError` de `list.index`.
- `proba(X)` ([head.py:408](head.py#L408)) : la probabilité de chaque classe. Aucun appelant hors de `tests/heads/test_new_heads.py`.
- `_logits(X)` ([head.py:404](head.py#L404)) : embedding standardisé multiplié par les poids, plus les biais, en `float64`.
- Pourquoi (docstring de `decision`) : la probabilité, arrondie à 1 en `float32` dès un logit d'environ 17, donnait un score infini que l'AP refusait.
- À savoir : pour AnuraSet, `run_anuraset_heads` nomme `cible` (`ANY_TARGET`) les positifs de l'espèce étudiée, quelle qu'elle soit, et `fond` le reste (`evaluation/anuraset.py`, ligne 408).

#### `cascade_scores(X_train, y_train, T_train, X_test, T_test, C=1.0, fraction=0.2, seed=0, **fit_kw)` — [head.py:94](head.py#L94)

- Quand : tête `cascade` de `fit_and_score`, seul appelant hors tests ; `fraction` vient de `head.cascade_fraction` (0,2) par `run_head_benchmark` et `annotation_curve`.
- Reçoit : embeddings et jetons des fenêtres d'entraînement et de test. Renvoie : les scores de test.
- Fait : 1. `fit_logistic` sur les embeddings d'entraînement note entraînement et test ; 2. le seuil des candidats est le score au-dessus duquel se trouve la part `fraction` (20 % par défaut) des fenêtres d'entraînement les mieux notées ; 3. `attentive.fit_attentive` est apprise sur les jetons des candidats d'entraînement, ou sur tout l'entraînement si ces candidats n'ont qu'une classe ; 4. les fenêtres de test au-dessus du seuil sont renotées par l'attentive : leur score devient le plus haut score des non-candidats, plus 1, plus le score de l'attentive ramené entre 0 et 1 ; les autres gardent leur score logistique.
- Détail : l'attentive du second étage ne reçoit que la graine : ni les poids des fenêtres ni les options torch du régularisateur.
- Pourquoi (docstring) : seules les fenêtres candidates ont besoin de leurs jetons (mémoire) ; un candidat reste toujours devant un non-candidat : le second étage reclasse, il ne repêche pas.

#### `calibration_options(cfg)` — [head.py:935](head.py#L935)

- Quand : pour passer le réglage de recalibration à `oof_scores` ou à `fusion_model_oof` : [`head_benchmark.run_head_benchmark`](../evaluation/head_benchmark.py#L302), [`benchmark.benchmark_encoder`](../evaluation/benchmark.py#L145), [`anuraset.run_anuraset_heads`](../evaluation/anuraset.py#L349), [`anuraset.run_anuraset_benchmark`](../evaluation/anuraset.py#L555), [`stacking._fused`](../combination/stacking.py#L400), `anuraset/benchmarks/2026-09-29_anuraset_birdmae_base/amorcage.py`.
- Renvoie : `{}` si `benchmark.fold_calibration` vaut `none`, est absent ou faux ; sinon `{"calibration": <valeur>, "calibration_splits": <benchmark.calibration_splits, 3 par défaut>}`.
- À savoir : `config/default.yaml` porte `fold_calibration: none`. Les appels à `oof_scores` de `service.py` (`train_and_register`, `evaluate_holdout`, `upstream_bench`) et de `ensemble.concat_benchmark` ne passent pas par cette fonction : `kit <détecteur> train`, `evaluate`, `upstream-bench` et `ensemble --concat` ne recalibrent jamais.

#### `calibrated_fold_scores(method, X, y, groups, train, test, calibration="platt", splits=3, **options)` — [head.py:946](head.py#L946)

- Quand : dans `oof_scores`, à la place de `fit_and_score`, quand `calibration` est donné ; seul appelant.
- Renvoie : `(scores recalibrés, scores bruts)` des fenêtres de test du fold.
- Fait : 1. refuse un mode absent de `FOLD_CALIBRATIONS` (« recalibration par fold inconnue ») ; 2. pour une tête sans ajustement à C et absente de `TRAINED_METHODS`, rend deux fois les scores de `fit_and_score`, sans rien recalibrer ; 3. sinon `choose_C` choisit C une fois sur l'entraînement du fold ; 4. `fit_and_score` note le test avec ce C : ce sont les scores bruts ; 5. [`regularization.usable_folds`](regularization/selection.py#L42) découpe l'entraînement en `splits` folds internes par micro ; s'il n'y en a pas, les scores restent bruts ; 6. chaque fold interne est noté par une tête apprise sur les autres, au même C ; 7. [`regularization.fold_platt`](regularization/decision.py#L359) ajuste sur ces scores internes une droite `a·score + b` ; 8. rend `a × bruts + b` et les bruts.
- `FOLD_CALIBRATIONS` ([head.py:929](head.py#L929)) : `("platt",)` ; aussi lu par [`fusion._fold_calibration`](../combination/fusion.py#L474). `TRAINED_METHODS` ([head.py:932](head.py#L932)) : `registre.TRAINED_METHODS` (champ `refit` des têtes sans C) : `gated`, `dann`, `multiclass`, `attentive`, `proto_probe` (ajoutée au lot 2-D, écart 2), `mlp`, `svm_rbf`, `decision_tree`, les têtes sans ajustement à C qui choisissent un réglage dans chaque fold et sont donc recalibrées. Les têtes classiques sans réglage (LDA, QDA, Bayes naïf, centroïdes, forêts, boosting) ne le sont pas, comme les têtes par similarité.
- Pourquoi (docstring, DECISIONS n° 133 et 135) : chaque fold choisit son C, et un C petit resserre les scores ; mis bout à bout, des scores d'échelles différentes faussent le classement commun. La droite ramène chaque fold sur une échelle commune sans changer le classement à l'intérieur du fold (a > 0). Les têtes par similarité ne choisissent rien fold par fold : les recalibrer n'ajouterait que le bruit de l'estimation.

## `registre.py` : le registre des têtes

Un dictionnaire `REGISTRY` nom → `HeadSpec` ; toutes les listes de têtes en dérivent, et `kit <détecteur> train` y trouve les têtes qu'il sait entraîner et servir. Lit et écrit : rien (sauf `load_saved_head`, qui lit le dossier d'une tête). Ajouté au lot 2-D du template de détecteurs. Tests : [`tests/heads/test_registre.py`](../../tests/heads/test_registre.py), et pour l'entraînement, le chargement et le score : [`tests/interfaces/test_service.py`](../../tests/interfaces/test_service.py) (têtes au choix).

#### `HeadSpec` — [registre.py:46](registre.py#L46)

- Champs : `family` (similarité, linéaire, discriminante, bayésienne, arbres, noyau, réseau, torch, jetons), `summary`, `score` (« module:fonction » de l'ajustement + score d'un fold, `head.fit_and_score`), `fitter` (ajustement d'une tête à C, ou `None`), `deploy` (fabrique d'une tête déployable, ou `None`), `tokens`, `torch`, `refit` (réglage choisi dans chaque fold : recalibrée par fold), `default` (dans la liste par défaut de `kit <détecteur> heads`), `classic` (groupe « classiques »), `same_as` (nom équivalent déjà présent), `refusal` (pourquoi la tête n'est pas déployable).
- Pourquoi : une seule source pour `METHODS`, `FITTERS`, `TRAINED_METHODS`, `TOKEN_METHODS`, le filtre torch de `head_methods` et les têtes de `train` ; les références « module:fonction » évitent l'import circulaire entre `head.py` et `classiques.py`.

#### `REGISTRY` — [registre.py:65](registre.py#L65)

- Les 14 têtes d'avant le template, dans l'ordre de l'ancien `METHODS` (`default=True`, noms canoniques inchangés), puis les 15 têtes classiques (`classic=True`) : `logistic_l1` (= `logistic+R27`), `logistic_elasticnet` (= `logistic+R28`, l1_ratio 0,5), `svm_linear` (= `loss:hinge`), `ridge` (= `loss:least_squares`), `lda`, `qda`, `gaussian_nb`, `nearest_centroid`, `mlp`, `svm_rbf`, `decision_tree`, `random_forest`, `extra_trees`, `gradient_boosting`, `adaboost`. Les quatre premières calculent exactement la même chose que leur équivalent : les deux noms restent.
- Non déployables (`deploy=None`, avec `refusal`) : `dann`, `multiclass` (classes de sons du contexte, et sa décision somme toutes les cibles), `attentive`, `proto_probe`, `cascade` (jetons, non stockés pour le corpus).

#### `METHODS`, `CLASSIC_METHODS`, `TOKEN_METHODS`, `TORCH_METHODS`, `TRAINED_METHODS`, `FITTERS` — [registre.py:324](registre.py#L324)

- Tuples dérivés des champs `default`, `classic`, `tokens`, `torch`, `refit` (têtes sans C) ; `FITTERS` est une vue `_Fitters` ([registre.py:308](registre.py#L308)) qui résout `fitter` à la lecture.

#### `resolve(ref)` — [registre.py:302](registre.py#L302)

- « module:fonction » → la fonction, importée à la demande, mise en cache.

#### `torch_available()`, `available(methods, torch=None)`, `all_methods(tokens=True)` — [registre.py:345](registre.py#L345)

- `available` retire de `methods` les têtes de `TORCH_METHODS` quand torch n'est pas installé ; `all_methods` : tout le registre, sans les têtes à jetons si `tokens` est faux. Lus par `head_benchmark.head_methods` et `method_groups`.

#### `deployable_methods()` — [registre.py:350](registre.py#L350)

- Renvoie : la liste triée des têtes qui ont une fabrique `deploy`. Pour l'aide de `kit <détecteur> train --methods` (lot 3) et la documentation.

#### `describe_methods(n_splits=5)` — [registre.py:355](registre.py#L355)

- Renvoie : une ligne par tête du registre : `name`, `family`, `summary`, `deployable`, `needs` (jetons, torch, contexte), `hyperparameter` (C, ou le réglage de la grille d'une tête classique, `_hyperparameter`), `default`, `classic`, `same_as`, `refusal`, `cost` (têtes classiques : coût mesuré d'un apprentissage, `classiques.COST_NOTES`, suivi de « train (<n_splits> folds) : ≈ <n> apprentissages », `classiques.train_fits` ; `None` pour les autres têtes). Pour l'aide de la CLI et la documentation (lot 3) : `n_splits` = `head.n_splits` de la config. Avec `head.n_splits: lomo` (R77, un fold par micro à positifs, nombre que seules les données disent) : « train (lomo : un fold par micro positif, plus la tête finale) : ≈ (micros positifs + 1) × <coût d'un fold> apprentissages » (`train_fits(name, 0)`). Avant le correctif du lot 4, `int("lomo")` levait `ValueError` et arrêtait `kit <détecteur> train` (toute tête, même `--methods logistic`) comme les étapes `entrainement` et `scores` de la chaîne, avant tout apprentissage ; la chaîne n'annonce plus un coût qu'elle ne sait pas lire (`pipeline._announce_costs` : « coût non annoncé (…) »).
- Pourquoi `train_fits` (correctif du lot 2-D) : `COST_NOTES` donne un seul apprentissage, alors que `train` en refait un par fold hors-fold plus la tête finale, chacun avec sa grille ; avec 5 folds, `mlp` coûte ≈ 60 apprentissages (≈ 9 h à 790 s chacun, mesure processeur chargé), `gradient_boosting` 6 (≈ 2 h).

#### `check_deployable(method)` — [registre.py:404](registre.py#L404)

- Renvoie la spécification, ou lève `ValueError` : « tête inconnue ou non entraînable par train » (variante ou régularisation : benchmark seulement), « tête non déployable : <nom> (<raison>) », toujours suivis de la liste des têtes déployables ; ou torch absent pour `gated`. Appelée par `service.train_and_register` avant tout calcul.

#### `fit_deployable(method, X, y, groups, C_grid=None, n_splits=5, seed=0)` — [registre.py:423](registre.py#L423)

- Quand : `service._train_target`, pour toute méthode autre que la logistique (qui garde `head.train_head`).
- Fait : `check_deployable` ; appelle la fabrique `deploy` (réglage choisi par validation groupée sur `groups`, `n_splits` folds internes, puis réentraînement sur tout) ; ajoute à `meta` `method`, `n_pos`, `n_neg`, `seed`.

#### `load_saved_head(directory)` et `FORMATS` — [registre.py:447](registre.py#L447)

- Lit `manifest.json` : sans `format`, `head.Head.load` (format d'avant le template, têtes linéaires) ; `array` → `classiques.ArrayHead.load` ; `joblib` → `classiques.JoblibHead.load` (sha256 et version de scikit-learn vérifiées) ; `gated` → `gated.GatedHead.load` ; autre : `ValueError` « format de tête inconnu ». Appelée par `service.load_head`.

## `classiques.py` : têtes scikit-learn et têtes déployables

Adaptateur scikit-learn générique et fabriques de toutes les têtes déployables, avec leurs formats. Lit et écrit : seulement les dossiers des têtes (`save`, `load`). Ajouté au lot 2-D. Tests : [`tests/heads/test_registre.py`](../../tests/heads/test_registre.py).

#### `Classic` et `CLASSIC` — [classiques.py:100](classiques.py#L100), [classiques.py:193](classiques.py#L193)

- `Classic` : fabrique `make(valeur, graine)` → estimateur, réglage `param`, grille `grid`, `more` (la valeur la plus régularisante est la plus petite, « low », ou la plus grande, « high »), `scale` (standardisation), `balance` (`class_weight` dans l'estimateur, `sample_weight` équilibrés, ou `none` pour LDA, QDA, Bayes naïf dont l'a priori ne déplace le score que d'une constante), `export` (format), `max_negatives`, `why` (la justification).
- Réglages (champ `why` de chacun) : `lda` moindres carrés sans rétrécissement ; `qda` Ledoit-Wolf par classe (forme fermée, la QDA de scikit-learn 1.9 refuse n < d sans lui) ; `gaussian_nb` sans réglage ; `nearest_centroid` euclidien standardisé, rendu linéaire ; `mlp` 256 neurones, alpha ∈ {1e-4, 1e-2, 1} ; `svm_rbf` gamma « scale », C ∈ {0,1, 1, 10}, toutes les fenêtres, score recalculé en numpy (libsvm : ~40 fenêtres/s) ; `decision_tree` profondeur ∈ {4, 8, 16} ; forêts 200 arbres sans grille (Probst et al. 2019, « Tunability ») ; `gradient_boosting` défauts, arrêt précoce coupé (sa validation au hasard mêlerait les micros) ; `adaboost` 100 souches exactes sur toutes les dimensions (535 s pour 5 000 fenêtres). Aucune tête n'est bridée (Léonard, 03/12/2026 : le bridage se décidera à la phase d'essai des têtes).
- Constantes : `EPS` = 1e-6 (log-odds bornés), `CHUNK` = 4 096 lignes scorées à la fois, `N_JOBS` = -1, `INNER_SPLITS` = 3 ([classiques.py:69](classiques.py#L69)). `COST_NOTES` ([classiques.py:79](classiques.py#L79)) : coût d'un apprentissage et débit du score de chaque tête classique, mesurés le 02/12/2026 sur 20 000 fenêtres synthétiques de 1 536 dimensions, processeur chargé par d'autres calculs (durées hautes).

#### `fit_classic(name, X, y, groups, n_splits=5, seed=0, sample_weight=None)` — [classiques.py:425](classiques.py#L425)

- Fait : `choose_setting` ([classiques.py:374](classiques.py#L374)) choisit le réglage par `regularization.grouped_search` (folds internes par `groups`, règle `head.selection_rule`, sens `more`) quand la grille a plusieurs valeurs et l'entraînement deux groupes ; `_fit_once` ([classiques.py:280](classiques.py#L280)) apprend la tête à ce réglage et la rend sous sa forme déployable (`head.Head` pour `lda` et `nearest_centroid`, `ArrayHead` pour `qda`, `gaussian_nb`, `mlp`, `svm_rbf` (vecteurs de support, coefficients duaux, γ), `JoblibHead` sinon, avec un `Pipeline` StandardScaler + estimateur si `scale`) ; `meta` : réglage, `param`, chemin `cv_ap` et `cv_se`, `n_negatives_kept` si `_rows` ([classiques.py:269](classiques.py#L269)) a sous-échantillonné (seulement si une tête a un `max_negatives` : aucune aujourd'hui).
- Une seule classe dans les fenêtres d'apprentissage (fold sans positif : positifs sur moins de micros que de folds, cas plausible pour un détecteur neuf peu annoté) : `_fit_once` lève `ValueError` « <tête> : une seule classe dans l'entraînement (… baisser head.n_splits ou annoter d'autres micros) », pour toutes les têtes classiques. Avant le correctif du lot 2-D : « 1 is not in list » (arbres), « shape mismatch » (adaboost), `IndexError` (gaussian_nb), ou des scores rendus sans rien signaler (lda, mlp).
- `train_fits(name, n_splits=5)` ([classiques.py:406](classiques.py#L406)) : nombre d'apprentissages (`_fit_once`) de la tête dans `train` : (`n_splits` + 1) × (taille de la grille × `INNER_SPLITS` + 1), ou `n_splits` + 1 sans grille. Ordre de grandeur seulement : les folds internes apprennent sur ≈ 2/3 des fenêtres. Lu par `registre.describe_methods`. `n_splits` non entier (`lomo`) ou booléen : `None` (lot 4) ; `train_fits(name, 0)` donne alors le coût d'un seul fold.
- `balanced_weights(y, sample_weight=None)` ([classiques.py:255](classiques.py#L255)) : n / (2 n_c) par fenêtre, comme `class_weight="balanced"`.

#### `score_classic(fold)` — [classiques.py:449](classiques.py#L449)

- Benchmark : `fit_classic` sur l'entraînement du fold seul, `decision` sur le test.

#### `fit_logistic_l1`, `fit_logistic_elasticnet`, `fit_svm_linear`, `fit_ridge` — [classiques.py:493](classiques.py#L493)

- Ajustements des têtes à C : `head.fit_logistic` avec `l1_ratio` 1 ou `ELASTICNET_L1_RATIO` (0,5, la valeur de R28) ; `losses.fit_loss` avec `hinge` ou `least_squares`. Rendent une `head.Head`.

#### `deploy_*` — [classiques.py:517](classiques.py#L517) à [classiques.py:601](classiques.py#L601)

- Fabriques nommées par le champ `deploy` du registre, signature `(X, y, groups, *, C_grid, n_splits, seed, method)`. `deploy_logistic` : `head.train_head` (5 folds internes, comme `kit <détecteur> train`). Têtes à C : `_c_head` ([classiques.py:503](classiques.py#L503)) → `head.select_C` (avec `n_splits`) puis l'ajustement, chemin dans `meta`. `deploy_lda_shrunk` : LDA Ledoit-Wolf sous forme `Head`. `deploy_prototype`, `deploy_simple_prototype`, `deploy_medoid`, `deploy_exemplar`, `deploy_knn` : `ArrayHead` (vecteur de référence, ou embeddings d'entraînement normés pour kNN et exemplaires). `deploy_gated` : `fit_with_options(fit_gated)` sans régularisation. `deploy_classic` : `fit_classic`.

#### `ArrayHead` — [classiques.py:705](classiques.py#L705)

- Champs : `kind` (`qda`, `gaussian_nb`, `mlp`, `svm_rbf`, `simple_prototype`, `medoid`, `prototype`, `exemplar`, `knn`), `arrays`, `meta`. `decision(X)` : la fonction de `DECISIONS` ([classiques.py:691](classiques.py#L691)), par paquets de `CHUNK` lignes (`_chunked`) ; QDA, Bayes naïf, MLP et SVM à noyau recalculés en numpy avec les formules de scikit-learn (log-rapport de vraisemblance, logit de sortie, Σ coefficients duaux × noyau gaussien + biais : 1 650 fenêtres/s au lieu de 40 par libsvm). `save` : `weights.npz` + `manifest.json` (`meta`, puis `format: array` et `kind`, écrits après `meta` pour qu'une clé de `meta` du même nom ne les écrase pas), sans pickle ; `load` : l'inverse.

#### `JoblibHead` — [classiques.py:753](classiques.py#L753)

- Champs : `estimator`, `score` (`decision_function`, ou `log_odds` : log-odds de `predict_proba` borné à [EPS, 1 − EPS]), `meta`. `save` : `model.joblib` + `manifest.json` (`meta`, puis `format: joblib`, `file`, `sha256` du fichier, `sklearn` : version, `score` ; ces clés réservées sont écrites après `meta`, qui ne peut donc pas les écraser), `load` : refuse si la somme ou la version diffère (« refus de charger »), ou si `file` sort du dossier de la tête (« hors du dossier »). joblib exécute du code au chargement : ne charger que ses propres têtes. `sha256_of(path)` ([classiques.py:744](classiques.py#L744)).

## Fonctions de têtes de `service.py` (lot 2-D : toute tête au choix)

`service.py` n'a pas de fiche à lui ; ses fonctions de têtes, changées par le registre, sont décrites ici. Tests : [`tests/interfaces/test_service.py`](../../tests/interfaces/test_service.py) (section « Têtes au choix »).
- Lot 11a de l'audit de portabilité (21/12/2026) : `compute_tokens(con, encoder, cfg, overlap, gates=None, echo=None)` : stock de l'encodeur construit comme pour `embed` (transformations en amont, suffixe des portes ; B7), stock attendu nommé s'il manque ; annonce fenêtres, taille sur disque et mémoire de chargement avant le calcul, écrit par lots de `TOKEN_PART_WINDOWS` (B6) ; un encodeur sans jetons donne la liste de `token_encoders()` (D16).

#### `head_id(encoder_id, version, target=None, method="logistic")`, `threshold_id(encoder_id, version, min_precision, target=None, method="logistic")`, `head_directory(cfg, encoder_id, version, target=None, method="logistic")` — [service.py:158](../service.py#L158)

- Logistique (`DEFAULT_HEAD`, [service.py:151](../service.py#L151)) : exactement les identifiants et dossiers d'avant, `<enc>:head:<v>[:<cible>]`, `…:p<précision>`, `models/head/<enc>-<v>[-<cible>]`. Autre méthode : `<enc>:head-<méthode>:<v>[:<cible>]`, `models/head/<enc>-<méthode>-<v>[-<cible>]` (`_method_part`, [service.py:154](../service.py#L154)). Les lecteurs d'identifiants (`annotation/selection._head_model`, `make_queue`, `retrain`, `adopt_head`, `evaluate_frozen`, `train_fusion`, `fused_scores`, `scripts/comparaison_biophonia/fenetres_blancinet.py`) appellent `load_head` sans `method` : ils restent sur la logistique. `activity_curves` passe la sienne (lot 3-A2, logistique par défaut ; voir [`kit/results/FONCTIONS.md`](../results/FONCTIONS.md)).

#### `train_and_register(con, encoder_id, cfg, filters=None, min_precision=None, methods=("logistic",))` — [service.py:402](../service.py#L402)

- Fait : une chaîne seule (`methods="knn"`) vaut `("knn",)` (avant le correctif : découpée lettre par lettre, « tête inconnue … 'k' ») ; `registre.check_deployable` pour chaque méthode (refus avant tout calcul : inconnue, non déployable, torch absent), puis une tête par méthode et par cible sous une seule version (`next_version`, partagée : une version = un entraînement). Renvoie la première tête (première méthode, première cible), les autres dans `others`. `TrainResult` ([service.py:357](../service.py#L357)) gagne le champ `method` (résumé : « tête <méthode> … » hors logistique).

#### `_train_target(con, cfg, encoder_id, version, target, data, X, min_precision, method="logistic")` — [service.py:502](../service.py#L502)

- Fait : scores hors-fold de `method` (`oof_scores`, mêmes folds), seuil (`recall_at_precision`, R73, R74 `cross_fitted_threshold`), métriques ; tête finale : `head.train_head` pour la logistique (inchangée, 5 folds internes), `registre.fit_deployable` sinon (fenêtres arrêtées par une porte écartées, `head.n_splits` folds internes) ; `save` ; lignes `models` `head` et `threshold` (`method` dans les paramètres hors logistique) ; rapports `seuils_<enc>[_<méthode>]_<v>[_<cible>]` et, si la tête a un chemin de réglage, `chemin_<réglage>_…`.

#### `write_regularization_path(cfg, head, stem)` — [service.py:825](../service.py#L825)
- Lot 9 de l'audit de portabilité (21/12/2026) (B23) : aucune AP interne finie (chaque fold interne d'une seule classe : chaque point n'a que des positifs ou que du fond) : le CSV seul, pas de figure (avant : l'axe log levait après l'enregistrement de la tête, chaîne en échec, une version de plus à chaque relance) ; `service.undefined_tuning_notes` met « AP interne indéfinie : C par défaut (…) » dans `TrainResult.notes`, que `summary()` affiche (écran, étape `tetes`).
- Relecture du lot 9 (21/12/2026) (B23) : la note est aussi gardée avec la tête, clé `notes` de `head.meta` (ligne `models`, `manifest.json`) ; avant : seulement à l'écran et dans l'étape `tetes`. Sur un seul point, `service.threshold_lines` dit « l'enregistrement jugé » et « sur un seul micro » (`decision["unit"]`, `_name_units`), pas des enregistrements comptés comme des micros (B22).

- Le réglage tracé est `meta["param"]` (alpha, max_depth, C du SVM à noyau…) pour une tête classique, `C` sinon ; même CSV et même PNG qu'avant pour la logistique.

#### `load_head(con, encoder_id, version, target=None, method="logistic")` — [service.py:874](../service.py#L874)

- Fait : comme avant pour la logistique (paramètres rendus identiques) ; « latest » prend la plus récente tête de la méthode (`_latest_head_version`, [service.py:1076](../service.py#L1076), filtre sur le préfixe `<enc>:head:` ou `<enc>:head-<méthode>:`) ; « default » prend l'adoptée si cette version a une tête de la méthode (`_has_head`, [service.py:1065](../service.py#L1065)), sinon la plus récente ; la tête vient de `registre.load_saved_head` ; hors logistique, les paramètres rendus portent `method`.
- Plusieurs cibles (lot 3a de l'audit de portabilité, F27, B13) : « adopted » et « default » lisent l'adoption de la cible (`adopted_version(con, enc, cible)` : la dernière ligne d'adoption qui la nomme, ou une ligne sans cible, d'avant F27 ou d'un détecteur à une cible, dont la version a une tête de la cible) ; « latest » est la version la plus récente qui a une tête de la cible (`_latest_head_version(…, target)`). Une version sans tête pour la cible : `ValueError` « pas de tête … ; annoter la cible puis train ou retrain », au lieu de « head inconnu dans la table models ».
- Lot 10 de l'audit de portabilité (21/12/2026) : une tête apprise pour une autre cible que `target` (cible remplacée dans `cibles.yaml` depuis l'entraînement) est refusée, en nommant les deux (S10 ; avant : décisions rangées pour la nouvelle cible). Hors logistique, « adopted » et « default » lisent d'abord l'adoption propre à la méthode (`adopted_version(…, method)`, F21) ; sans elle, la règle d'avant, et `never_judged` vrai dans les paramètres rendus : `score` dit que la tête n'a jamais été jugée.
- Lot 12b de l'audit de portabilité (21/12/2026) (B30) : paramètre `cfg` ; le dossier de la tête est cherché sous `paths.models` du détecteur chargé (`service.head_path`), puis au chemin absolu rangé s'il existe encore ; le nom du dossier est lu par `PureWindowsPath`, quel que soit le système qui l'a rangé (relecture du 21/12 : une base remplie sous Windows sert sur un Mac). Passé par `score_and_decide`, `make_queue`, `evaluate_frozen`, `train_fusion`, `fused_scores`, `adopt_head`, `activity_curves` et les files de `annotation/selection.py`.

#### `score_and_decide(con, encoder_id, cfg, version="default", filters=None, fusion=False, target=None, method="logistic")` — [service.py:1149](../service.py#L1149)

- Fait : scores et décisions de la tête `method` (scores sous `head_id(…, method)`, décisions sous son seuil) ; `fusion=True` refusé hors logistique (la fusion est enregistrée pour la logistique).
- Sans `target` (lot 3a, B13 et F25) : une cible sans tête dans la version voulue, ou, avec `fusion`, sans fusion enregistrée, est sautée (`ScoreResult.skipped`, dite par `summary` : « cible <code> : non scorée, … ») ; tout est vérifié avant le premier score écrit ; si aucune cible ne reste, ou pour la cible demandée, l'erreur est levée.

#### `train_and_register(…, target=None)`, `_untrainable(con, cfg, encoder_id, data, target)` — [service.py:402](../service.py#L402)

- Lot 3a (B15, B16) : chaque cible est vérifiée avant tout enregistrement : deux classes (`single_class_error`), et, dans chaque fold commun (`folds_for`), des positifs et des négatifs de la cible à apprendre hors du fold. Sans `target`, une cible qui ne passe pas est sautée (`TrainResult.skipped`, « cible <code> : non entraînée, … ») ; si aucune ne passe, ou pour la cible demandée, l'erreur est levée et rien n'est enregistré. Une seule cible : l'erreur d'avant, sans tête enregistrée.
- Choix fait en autonomie (lot 3a) : le suffixe de cible des identifiants reste absent à une cible (`_target_part`) ; avec `train --cible` et les cibles sautées, retirer une cible de `cibles.yaml` n'est plus nécessaire pour entraîner les autres.

#### `adopted_version(con, encoder_id, target=None, method="logistic")`, `adopt_head(…, target=None, method="logistic")`, `frozen_judgeable(con, encoder_id, cfg, frozen_version)`, `retrain(…)` — [service.py:3105](../service.py#L3105)

- Adoption par (encodeur, cible) (lot 3a, F27) : `adopt_head(…, target=<code>)` range la cible dans la ligne d'adoption ; sans `target`, une ligne pour toutes les cibles, comme avant (détecteur à une cible). `adopted_version` sans cible rend la dernière ligne, comme avant.
- `frozen_judgeable` (B14) : {cible : None, ou pourquoi le jeu gelé ne la juge pas} : fenêtres encodées du gel, positifs et négatifs de la cible (labels, sans tête ni embeddings).
- `retrain` : jeu gelé vérifié cible par cible avant d'entraîner (aucune cible jugeable : refus, rien d'entraîné, sauf `force`) ; puis, cible par cible : non entraînée (sautée par `train_and_register`), non jugée (le gel n'a pas ses deux classes), nouvelle cible non comparée (aucune tête adoptée pour elle, S35 : les autres sont comparées), ou comparée à sa tête adoptée ; adoption cible par cible. Une seule cible : le résultat et les textes d'avant.
- Lot 10 de l'audit de portabilité (21/12/2026) (F21) : `retrain(…, methods=None)` réentraîne, juge (`evaluate_frozen(…, method)`) et adopte chaque tête de `pipeline.score_heads` (défaut ; logistique toujours), chacune contre sa propre adoption ; la ligne d'adoption porte `method` hors logistique (absente : logistique, lignes d'avant comprises). Le résultat de la logistique garde sa forme ; les autres sont sous `methods`. `kit … retrain --methods`, `kit … evaluate --frozen last --method`. Blanci (`score_heads: [logistic]`) : inchangé.
- B13, B16 (relecture, 23/12/2026) : tête adoptée d'avant un changement du nombre de cibles et nouvelle tête non adoptée (moins bonne, sans jeu gelé, non jugée ou non entraînée) : `_unserved` ajoute au verdict que l'ancienne ne score plus et ce que prend `score` (avant : dit seulement pour « moins bonne »). `notes` du résultat, dites par `train` et `retrain` : une cible peut-être ajoutée après des écoutes (`dataset.unsearched_notes`).
- Passer d'une cible à plusieurs, ou l'inverse (restes de B13 et B16, 22/12/2026) : l'identifiant d'une tête change (`:<cible>` à plusieurs seulement), les têtes d'avant ne scorent plus. `_renamed_heads(con, encoder_id, target, method)` ([service.py:975](../service.py#L975)) les retrouve par la cible de leurs paramètres ; `load_head` le dit (« sa tête v1 date d'avant… relancer train puis score »), et `retrain` compare la nouvelle tête à celle qui était adoptée (`_renamed_adopted`, `evaluate_frozen(stored=…)`), au lieu de l'adopter comme « nouvelle cible, non comparée » ; refusée, elle score quand même faute d'adoption, et le verdict le dit. `adopted_version` ne rend plus une version dont la tête n'a pas l'identifiant d'aujourd'hui (retour à une cible : `default` restait bloqué sur elle, même après `train`). Tête jamais adoptée, d'avant le changement (`_renamed_heads`) ou, à plusieurs cibles, sous l'identifiant d'aujourd'hui (`_earlier_head(con, encoder_id, target, new_version, method)`, [service.py:1000](../service.py#L1000)) : `retrain` la nomme (« non comparée : sa tête v1 n'avait pas été adoptée ») au lieu de dire « nouvelle cible », et adopte la nouvelle sans comparaison, comme pour une cible nouvelle.

## `pooling.py` : résumer les jetons en un vecteur

Transforme les jetons d'une fenêtre (un tableau fenêtres × jetons × dimensions, ou fenêtres × temps × fréquence × dimensions) en un seul vecteur par fenêtre, de plusieurs façons, pour que la tête logistique puisse s'en servir ; sait aussi remettre des jetons à plat en grille, et l'inverse. Des calculs seulement : ne lit et n'écrit rien. Utilisé par `kit <détecteur> heads` et `kit <détecteur> heads-curve` (têtes `logistic:<pooling>`, `attentive`, `proto_probe`, `cascade`), par `anuraset/calcul/global_bench.py --tokens`, par `exploration/attention_map.py` et par le notebook `notebooks/04_attention_jetons.ipynb`. Tests : il n'y a pas de `tests/heads/test_pooling.py` ; `pool`, `as_grid`, `available_poolings` et `flat_tokens` sont testées dans `tests/evaluation/test_head_benchmark.py`, `gem` dans [`tests/heads/test_regularization.py`](../../tests/heads/test_regularization.py).

#### `POOLINGS`, `GRID_POOLINGS`, `GEM_P` — [pooling.py:32](pooling.py#L32)

- `POOLINGS` : les 8 résumés connus : `mean`, `max`, `meanmax`, `meanstd`, `topk`, `gem`, `mean_f_max_t`, `max_f_mean_t`. `GRID_POOLINGS` ([pooling.py:34](pooling.py#L34)) : les deux derniers, qui demandent une grille temps × fréquence. `GEM_P` ([pooling.py:33](pooling.py#L33)) : 3, l'exposant par défaut de `gem`.
- Pourquoi (docstring du fichier) : l'embedding par défaut est le plus souvent la moyenne des jetons ; une note de 0,09 s dans une fenêtre de 5 s ne tient que dans un ou deux jetons : la moyenne la dilue, le maximum la garde.

#### `pool(tokens, how, k=2)` — [pooling.py:68](pooling.py#L68)

- Quand : un seul appelant hors tests, [`head_benchmark._inputs`](../evaluation/head_benchmark.py#L239), pour une tête `logistic:<pooling>` : les jetons sont résumés, puis la tête `logistic` ordinaire est apprise sur ce résumé.
- Reçoit : les jetons et le nom du résumé. Renvoie : un vecteur par fenêtre, en `float32`.
- Détail : au-delà de `POOL_BLOCK` (4 096) fenêtres, résumé bloc par bloc (`_pool`) : des jetons `float16` ne sont jamais convertis en `float32` d'un seul tenant (B6 de l'audit de portabilité).
- Fait : sur une grille (4 dimensions), `mean_f_max_t` fait la moyenne sur les fréquences puis le maximum sur le temps, `max_f_mean_t` l'inverse ; pour les autres résumés la grille est mise à plat. Puis : `mean` et `max` sur tous les jetons ; `meanmax` et `meanstd` collent bout à bout moyenne et maximum, ou moyenne et écart-type (dimension doublée) ; `topk` fait, dimension par dimension, la moyenne des `k` plus fortes valeurs (`k` ramené entre 1 et le nombre de jetons) ; un nom qui commence par `gem` appelle `gem`, avec l'exposant écrit après (`gem5` : p = 5), ou `GEM_P`.
- Erreurs : jetons ni en 3 ni en 4 dimensions (« jetons attendus en 3 ou 4 dimensions ») ; résumé de grille sur des jetons à plat (« demande une grille temps × fréquence (jetons 4-D) ») ; nom inconnu (« pooling inconnu »). Un nom comme `gemx` échoue avant, sur la conversion du texte en nombre, avec l'erreur de Python.
- Détail : `_inputs` appelle `pool(tokens, how)` sans `k` : par le benchmark, `topk` vaut toujours k = 2.

#### `gem(tokens, p=GEM_P)` — [pooling.py:117](pooling.py#L117)

- Quand : appelée par `pool` seulement (hors tests).
- Reçoit : des jetons à plat et l'exposant `p`. Renvoie : un vecteur par fenêtre.
- Fait : `p ≤ 0` lève « GeM : p > 0 attendu » ; pour chaque fenêtre et chaque dimension : retranche la plus petite valeur parmi les jetons, divise par la plus grande (1 si tous les jetons sont égaux), élève à la puissance `p`, fait la moyenne, prend la racine `p`-ième, puis remet l'échelle et la valeur retranchée. Calcul en `float64`, résultat en `float32`.
- Pourquoi (docstring du fichier, R22, DECISIONS n° 108) : moyenne généralisée entre la moyenne (p = 1) et le maximum (p très grand) ; comme les jetons ne sont pas positifs, elle est calculée sur l'écart au minimum puis recentrée, de sorte que p = 1 redonne exactement la moyenne. `p` n'est pas appris : `gem2`, `gem5`… se comparent au benchmark.

#### `available_poolings(tokens)` — [pooling.py:56](pooling.py#L56)

- Quand : dans [`head_benchmark.head_methods`](../evaluation/head_benchmark.py#L151), pour ajouter les têtes `logistic:<pooling>` à la liste par défaut de `kit <détecteur> heads`.
- Renvoie : une liste vide sans jetons ; les 8 noms pour des jetons en grille ; les 6 premiers sinon.
- Détail : `gem2`, `gem5`… ne sont pas dans `POOLINGS` : ils n'entrent dans un benchmark que demandés par `--methods logistic:gem5`.

#### `as_grid(tokens, time, freq, order="time_major")` — [pooling.py:37](pooling.py#L37)

- Quand : [`head_benchmark.load_tokens`](../evaluation/head_benchmark.py#L252), si la configuration de l'encodeur porte `token_grid` ; [`attention_map.attention_grid`](../exploration/attention_map.py#L69), que seul le notebook 04 appelle.
- Reçoit : des jetons à plat et la taille de la grille. Renvoie : les mêmes en (fenêtres, temps, fréquence, dimensions).
- Fait : refuse un nombre de jetons différent de `time × freq` ; `time_major` : les jetons d'un même instant se suivent ; `freq_major` : ceux d'une même bande se suivent (remise en forme puis échange des deux axes) ; un autre ordre lève « ordre inconnu ». Des jetons laissés sur disque y restent (`DiskTokens.grid`, B6).

#### `flat_tokens(tokens)` — [pooling.py:109](pooling.py#L109)

- Quand : avant les têtes qui veulent des jetons à plat : `head.cascade_scores`, `head.fit_and_score` (têtes `attentive` et `proto_probe`), et le notebook 04.
- Renvoie : une grille mise à plat en (fenêtres, temps × fréquence, dimensions) ; des jetons déjà à plat sont rendus tels quels.

## `losses.py` : une même tête linéaire, plusieurs fonctions de perte

Ajuste la même tête que la logistique (standardisation, un poids par dimension, classes équilibrées, pénalité L2 réglée par C) en changeant seulement la fonction de perte, c'est-à-dire la façon de compter une erreur. Ne lit et n'écrit rien. Utilisé par les têtes `loss:<nom>` de `head.fit_and_score` : `kit <détecteur> heads --methods losses` les prend toutes, avec `logistic` en référence (`head_benchmark.expand_methods`) ; elles ne sont pas dans la liste par défaut de `kit <détecteur> heads` ; `loss:focal` et `loss:sigmoid` sont dans la liste par défaut de `kit <détecteur> anuraset heads` (`HEADS`), `loss:focal` dans celle de `kit <détecteur> anuraset campaign` (`CAMPAIGN_HEADS`). Tests : [`tests/heads/test_losses.py`](../../tests/heads/test_losses.py).

#### `LOSSES` et `PARAMS` — [losses.py:32](losses.py#L32)

- `LOSSES` : les 7 pertes : `hinge`, `squared_hinge`, `least_squares`, `focal`, `gce`, `sce`, `sigmoid`. Lu par [`head_benchmark.expand_methods`](../evaluation/head_benchmark.py#L178) (le groupe `losses`) et par `fit_loss`.
- `PARAMS` ([losses.py:33](losses.py#L33)) : les réglages par défaut : `focal` γ = 2 ; `gce` q = 0,7 ; `sce` α = 0,1, β = 1, A = −4.
- Ce que chaque perte change, d'après le tableau de la docstring : `hinge` et `squared_hinge` (R34, machine à vecteurs de support) ignorent les exemples bien classés au-delà de la marge ; `least_squares` : moindres carrés sur ±1 ; `focal` (R35) écrase les exemples faciles et insiste sur les durs ; `gce`, `sce` et `sigmoid` (R35) sont robustes à un label faux (`sigmoid` : un label faux ne coûte jamais plus que 1).

#### `fit_loss(X, y, C, seed=0, sample_weight=None, loss="hinge", bias_columns=0, bias_scale=1.0, bias_levels=None, glmm_grid=None, **params)` — [losses.py:69](losses.py#L69)

- Quand : un seul appelant hors tests, la fonction que fabrique [`head._loss_fitter`](head.py#L536) pour une tête `loss:<nom>` ; elle sert à `select_C` (choix de C) puis à `fit_and_score` (ajustement final).
- Reçoit : comme `fit_logistic`, plus le nom de la perte et ses réglages. Renvoie : un `head.Head`, avec `meta = {"C", "loss"}`, plus `group_biases` et `bias_scale` s'il y a des colonnes de biais, plus les réglages de la perte pour les quatre dernières.
- Fait : 1. `head.standardize`, avec les colonnes de biais de R37 si le régularisateur en a ajouté ; 2. selon la perte : `hinge` et `squared_hinge` → `LinearSVC` de scikit-learn (classes équilibrées, 20 000 itérations au plus, graine `seed`) ; `least_squares` → `RidgeClassifier` avec `alpha = 1 / (2C)` ; `focal`, `gce`, `sce`, `sigmoid` → une logistique de même C sert de point de départ, puis L-BFGS (scipy, 2 000 itérations au plus) minimise C × somme des poids × perte + moitié du carré des poids, avec `loss_and_grad` ; 3. un autre nom lève « perte inconnue : … (connues : …) ».
- Détails : `glmm_grid` est accepté mais ignoré (commentaire : le σ estimé de R37 ne vaut que pour la logistique) ; un σ `"glmm"` serait refusé par `regularization.bias_sigmas`. `seed` ne sert qu'à `LinearSVC`. `loss="logistic"` est refusée : `logistic` n'est pas dans `LOSSES`, la référence est la tête `logistic` elle-même. Le code ne regarde pas si L-BFGS a convergé.
- Pourquoi (docstring du fichier, DECISIONS n° 112) : même convention que scikit-learn pour C, choisi par validation groupée comme pour la logistique ; `gce`, `sce` et `sigmoid` ne sont pas convexes, le point de départ compte, d'où le départ depuis la logistique.
- `_balanced(y, sample_weight)` ([losses.py:63](losses.py#L63)) : le poids de chaque fenêtre pour des classes équilibrées (effectif total ÷ deux fois l'effectif de sa classe), multiplié par `sample_weight` s'il est donné.
- `objective(theta)` ([losses.py:123](losses.py#L123)), fonction interne : la valeur à minimiser et son gradient, pour L-BFGS.

#### `loss_and_grad(name, m, **params)` — [losses.py:40](losses.py#L40)

- Quand : dans `objective` de `fit_loss`, à chaque pas de L-BFGS, pour `focal`, `gce`, `sce` et `sigmoid`.
- Reçoit : le nom de la perte et la marge `m` de chaque fenêtre (positive quand la fenêtre est du bon côté, grande quand la tête en est sûre). Renvoie : `(perte, dérivée de la perte par rapport à la marge)`, fenêtre par fenêtre.
- Fait : calcule `p`, la probabilité donnée à la vraie classe, puis : `logistic` → −log p ; `focal` → −(1 − p)^γ · log p ; `gce` → (1 − p^q) / q ; `sce` → α · (−log p) + β · |A| · (1 − p) ; `sigmoid` → 1 − p ; un autre nom lève « perte inconnue ».
- Détail : la branche `logistic` n'est atteinte par aucun appel de `fit_loss` ; hors tests elle ne sert pas.

## `attentive.py` : sonde attentive sur les jetons, et stock de jetons

Deux choses : une tête qui apprend à quels jetons d'une fenêtre (morceaux de temps × fréquence) prêter attention avant de les résumer, et `TokenStore`, le fichier où sont rangés les jetons des fenêtres du benchmark. Lit et écrit : `paths.tokens/<stock>.npz` (`TokenStore`, `data/tokens` dans `config/default.yaml`) ; `weights.npz` et `manifest.json` dans le dossier qu'on donne à `AttentiveHead.save` et `load`. L'entraînement se fait avec torch (groupe `research`), l'application en numpy. Utilisé par `kit <détecteur> tokens` (écriture du stock), `kit <détecteur> benchmark` (sonde « attentive » ajoutée quand les jetons existent), `kit <détecteur> heads` (têtes `attentive` et `cascade`, dans la liste par défaut quand les jetons existent), `kit <détecteur> heads-curve` (si on les demande avec `--methods`), et le notebook `04_attention_jetons.ipynb`. Tests : [`tests/heads/test_attentive.py`](../../tests/heads/test_attentive.py) ; `TokenStore` sert aussi dans `tests/evaluation/test_head_benchmark.py`.
- Lot 11a de l'audit de portabilité (21/12/2026) (B6, F5) : `TokenStore` écrit un fichier par lot (`<tokens>/<stock>/part_<n>.npz`, float16) au lieu de relire et réécrire tout le stock ; un stock d'avant (`<stock>.npz`) est lu comme premier lot ; une fenêtre réécrite est lue dans le lot le plus récent ; `load` remplit lot par lot le float16 rendu (reprise après relecture : float16 gardé jusqu'au fold, `standardised_tokens`, `pooling.pool` par blocs, `tokens_memory_gb` ; avant la reprise, float32) ; `window_ids`, `coverage`. `tokens_note(cfg, stock, fenêtres)` : « jetons : N fenêtres sur M, têtes à jetons retirées » ; `TOKENS_HINT` rappelle `--upstream` et `--overlap` (B7).

#### `TokenStore` — [attentive.py:274](attentive.py#L274)

- Quand : fabriqué par [`service.compute_tokens`](../service.py#L2973) (`kit <détecteur> tokens`), [`benchmark.benchmark_encoder`](../evaluation/benchmark.py#L145) (`kit <détecteur> benchmark`) et [`head_benchmark.load_tokens`](../evaluation/head_benchmark.py#L252) (appelée par `benchmark_data`, donc `kit <détecteur> heads`, `heads-curve`).
- Contient : `root` (le dossier `paths.tokens`) et `encoder_id` (le nom du stock). `path` ([attentive.py:287](attentive.py#L287)) = `<root>/<encoder_id>.npz` : un seul fichier par stock.
- Pourquoi (docstring) : on ne garde que les jetons des fenêtres du benchmark (étiquetées, n° 231), un stock complet serait trop lourd (perch_v2 : 16 × 1 536 valeurs par fenêtre).

#### `TokenStore.write(window_ids, tokens)` — [attentive.py:305](attentive.py#L305)

- Quand : appelée par [`service.compute_tokens`](../service.py#L2973), tous les `TOKEN_PART_WINDOWS` (2 000) fenêtres et à la fin.
- Reçoit : des identifiants de fenêtres et leurs jetons. Renvoie : le chemin du fichier.
- Fait : 1. convertit les jetons en `float16` ; 2. les écrit dans un fichier à eux, `<tokens>/<stock>/part_<n>.npz` (n suivant le plus grand déjà écrit), sans relire ni réécrire les lots précédents (B6 de l'audit de portabilité) ; une fenêtre déjà présente est lue dans le lot le plus récent ; 3. écrit dans `tmp_part_<n>.npz` puis renomme : le fichier n'est jamais à moitié écrit.
- `read()` ([attentive.py:336](attentive.py#L336)) : rend `(liste des identifiants, tableau des jetons)` tels que rangés ; `window_ids()` donne les seules fenêtres (sans lire les jetons), ce dont `compute_tokens` se sert pour savoir lesquelles sont déjà faites.

#### `TokenStore.load(window_ids)` — [attentive.py:355](attentive.py#L355)

- Quand : appelée par `benchmark.benchmark_encoder` et `head_benchmark.load_tokens`.
- Renvoie : les jetons en `float16`, comme sur disque, dans l'ordre de `window_ids` ; `None` si le fichier n'existe pas ou s'il manque une seule des fenêtres demandées. C'est ce `None` qui fait que le benchmark n'ajoute pas la sonde attentive.
- Restes du lot 11a de l'audit de portabilité (22/12/2026), B6 : au-delà de `disk_tokens.DISK_TOKENS_BYTES` (1 Gio de jetons demandés), rend un `DiskTokens` au lieu d'un tableau, sans rien charger.

#### `DiskTokens`, `mapped_member(path, name)`, `as_tokens(x)`, `block_rows(tokens)` — [disk_tokens.py:53](disk_tokens.py#L53), [disk_tokens.py:28](disk_tokens.py#L28), [disk_tokens.py:134](disk_tokens.py#L134), [disk_tokens.py:22](disk_tokens.py#L22)

- `DiskTokens` : les jetons d'un stock laissés dans ses lots `.npz`, projetés en mémoire (`mapped_member` : `np.memmap` sur le tableau non compressé du `.npz`). Une tranche `x[a:b]` lit ces fenêtres ; une sélection par indices ou masque rend un autre `DiskTokens` sans rien lire ; `grid(time, freq, freq_major)` et `flat()` non plus (des jetons rangés par bande sont remis dans l'ordre du temps à la lecture) ; `np.asarray(x)` lit tout.
- `as_tokens` : `np.asarray`, sauf pour un `DiskTokens`. Les têtes à jetons (attentive, sonde à prototypes, cascade), les poolings, `oof_scores` et `fit_with_options` passent par elle.
- `block_rows` : fenêtres converties à la fois, comptées en valeurs (`BLOCK_VALUES`, 2²⁴) et non en fenêtres : 4 096 fenêtres de perch_v2 faisaient 3,2 Go en float64, deux fois, au calcul de l'écart type.
- Pourquoi : Rain (≈ 5,3 Go de jetons) demandait ≈ 18 Go pendant l'apprentissage, pour 15,7 Go de mémoire ; il en demande ≈ 9 (la copie float32 du fold d'apprentissage). Mesuré sur 1,57 Go de jetons synthétiques : pic de 11,2 Go avant, 3,1 Go après, mêmes scores.

#### `fit_attentive(tokens, y, weight_decay=1e-3, epochs=300, lr=5e-2, seed=0, *, optimizer="adam", token_dropout=0.0, entropy=0.0, dim_dropout=0.0, shrink=0.0, shrink_C=1.0, validation=None, patience=20, monitor="loss", warmup=0, clip_norm=None, average=None, ema_decay=0.99, swa_start=0.75)` — [attentive.py:139](attentive.py#L139)

- Quand : appelée par [`head.fit_and_score`](head.py#L663) pour la tête `attentive`, à travers `regularization.fit_with_options` (qui ajoute R40 et R42 autour) ; par [`head.cascade_scores`](head.py#L94) pour le deuxième étage de la cascade, avec les réglages par défaut ; par le notebook `04_attention_jetons.ipynb`. `fit_and_score` est elle-même appelée par `head.oof_scores` (`kit <détecteur> benchmark`, `kit <détecteur> heads`) et `head_benchmark.annotation_curve` (`kit <détecteur> heads-curve`).
- Reçoit : les jetons en `(fenêtres, jetons, dimension)`, les labels 0/1, et des options toutes coupées par défaut. Renvoie : un `AttentiveHead`.
- Fait : 1. charge torch, ou lève `RuntimeError` qui dit quoi installer ; 2. refuse des jetons qui ne sont pas à trois dimensions (`ValueError` « jetons attendus en (fenêtres, jetons, dim) ») ; 3. standardise chaque dimension sur l'ensemble des jetons de toutes les fenêtres (`standardised_tokens` : une seule copie `float32` des jetons reçus, moyenne et écart-type en `float64` par blocs de 4 096 fenêtres, écart nul → 1) ; 4. part d'une requête q nulle (l'attention est alors la moyenne simple des jetons), d'un vecteur w nul et d'un biais nul ; 5. à chaque époque, sur le lot entier : poids d'attention = softmax sur les jetons de `x·q / √d`, résumé z = somme des jetons pondérée, score = `z·w + b`, perte = entropie croisée où les deux classes pèsent autant (`balanced_bce`) ; 6. optimise avec `regularization.optimise` (Adam par défaut, 300 époques, pas 0,05, weight decay 0,001) ; 7. range dans `meta` le weight decay, les époques, le pas, le nombre de jetons et les options qui ne sont pas à leur valeur par défaut.
- Options (docstring) : `optimizer="adamw"` (R41) ; `entropy` (R43 : pénalité d'entropie de l'attention, > 0 piquée, < 0 diffuse) ; `token_dropout` (R45 : jetons masqués avant le softmax, à l'entraînement) ; `dim_dropout` (R46 : dimensions de z éteintes) ; `shrink` λ > 0 (R47 : w part de la logistique apprise sur la moyenne des jetons avec C = `shrink_C`, et ½λ‖w − w₀‖² remplace le weight decay sur w) ; `validation`, `patience`, `monitor` (R42 : arrêt sur des micros tenus à l'écart, critère « loss » ou « ap », courbe rangée dans `meta["validation_curve"]`) ; `warmup`, `clip_norm` (R59) ; `average`, `ema_decay`, `swa_start` (R64).
- Détail : `patience` ne joue que si `validation` est donnée.
- Pourquoi (docstring du fichier, DECISIONS n° 117 pour le tri des régularisations) : une note de 0,1 s dans une fenêtre de 5 s ne tient que dans un ou deux jetons, la moyenne la dilue dans le fond ; la tête n'a que 2·d + 1 paramètres, peu pour 150 à 200 positifs.
- `logits(inputs, train)` ([attentive.py:198](attentive.py#L198)) et `loss_of()` ([attentive.py:208](attentive.py#L208)), fonctions internes : le calcul du score (avec les dropouts à l'entraînement) et la perte d'une époque (avec les pénalités R43 et R47).

#### `standardised_tokens(tokens)` — [attentive.py:55](attentive.py#L55)

- Quand : appelée par `fit_attentive` et `proto_probe.fit_proto_probe`.
- Reçoit : des jetons en `(fenêtres, jetons, dimension)`, en `float16` ou `float32`. Renvoie : (jetons standardisés en `float32`, moyenne, écart-type), les deux derniers en `float32`.
- Fait : 1. remplit une copie `float32` bloc par bloc (`TOKEN_BLOCK`, 4 096 fenêtres) en sommant chaque dimension en `float64` ; 2. second passage par blocs pour l'écart-type ; 3. écart nul → 1 ; 4. retranche la moyenne et divise par l'écart, sur place.
- Pourquoi (B6 de l'audit de portabilité, reprise après relecture) : avant, une copie `float32`, l'écart-type sur une copie de plus, puis deux tableaux de la taille des jetons ; le fold d'apprentissage d'un corpus de clips (Rain) ne tenait pas en mémoire.

#### `tokens_memory_gb(n_windows, values)` — [attentive.py:384](attentive.py#L384)

- Quand : appelée par `service.compute_tokens` pour l'annonce de `kit <détecteur> tokens`.
- Renvoie : la mémoire tenue par une tête à jetons, en Go : stock en `float16` (2 octets par valeur), plus la sélection `float16` et la copie `float32` du fold d'apprentissage (80 % des fenêtres, 6 octets), soit ≈ 3,4 fois les jetons sur disque ; sans torch ni Python.
- Restes du lot 11a de l'audit de portabilité (22/12/2026), B6 : jetons sur disque (plus de 1 Gio) : la seule copie float32 du fold d'apprentissage, ≈ 1,6 fois leur taille (Rain : ≈ 8,5 Go).

#### `AttentiveHead` — [attentive.py:93](attentive.py#L93)

- Quand : rendu par `fit_attentive`. Contient la moyenne et l'écart-type de standardisation, la requête `query`, le vecteur `weight`, le biais, et `meta`.
- `decision(tokens)` ([attentive.py:106](attentive.py#L106)) : le score de chaque fenêtre, en numpy : standardise, calcule les poids d'attention, résume, applique `weight` et `bias`. Appelée par `head.fit_and_score`, `head.cascade_scores` et `regularization.fit_with_options`.
- `attention(tokens)` ([attentive.py:101](attentive.py#L101)) : les poids d'attention `(fenêtres, jetons)`, pour voir quels morceaux de la fenêtre comptent. Appelée par le notebook 04 et par des tests ; aucun appelant dans `kit/`.
- `save(directory)` ([attentive.py:116](attentive.py#L116)) et `load(directory)` ([attentive.py:130](attentive.py#L130)) : `weights.npz` (quatre tableaux) et `manifest.json` (`kind: "attentive"`, biais, `meta`), sans pickle (docstring du fichier, §7). `load` est appelée par le notebook 04 ; `save` par un test seulement.
- `_softmax(x, axis)` ([attentive.py:86](attentive.py#L86)) : softmax numpy, après avoir retranché le maximum pour éviter les débordements.

## `gated.py` : la sonde à portes (R85)

Une tête sur l'embedding où le poids de chaque dimension dépend de la fenêtre : une « porte » entre 0 et 1, calculée à partir de la fenêtre elle-même, laisse passer ou éteint chaque dimension avant le classement. Ne lit et n'écrit rien ; entraînement avec torch, application en numpy. Utilisé par la tête `gated` de `head.fit_and_score` : elle est dans la liste par défaut de `kit <détecteur> heads` quand torch est installé (`head_methods` la retire sinon) ; ailleurs (`heads-curve`, `anuraset heads`, `anuraset campaign`) seulement si on la demande par `--methods` ou par la configuration, car elle n'est ni dans `head.curve.methods` de `config/default.yaml`, ni dans `HEADS`, ni dans `CAMPAIGN_HEADS` (`evaluation/anuraset.py`). Tests : [`tests/heads/test_gated.py`](../../tests/heads/test_gated.py), et un test d'arrêt précoce dans [`test_attentive.py`](../../tests/heads/test_attentive.py).

#### `fit_gated(X, y, rank=8, weight_decay=1e-2, epochs=300, lr=5e-2, seed=0, *, dim_dropout=0.0, validation=None, patience=20, monitor="loss", warmup=0, clip_norm=None, average=None, ema_decay=0.99, swa_start=0.75)` — [gated.py:72](gated.py#L72)

- Quand : un seul appelant hors tests : [`head.fit_and_score`](head.py#L663), qui la donne à [`fit_with_options`](regularization/torch_training.py#L361) ; c'est `fit_with_options` qui l'appelle, une ou plusieurs fois.
- Reçoit : les embeddings d'entraînement et leurs labels ; le rang ; les réglages de l'entraînement. Renvoie : un `GatedHead`.
- Fait : 1. charge torch ; sans torch : `RuntimeError` « R85 s'entraîne avec torch (uv sync --group research) » ; 2. standardise chaque dimension (`feature_scaling`) ; 3. ramène le rang entre 1 et la dimension ; 4. fixe la graine de torch ; départ : `down` au hasard (divisé par la racine de la dimension), `up`, `gate_bias`, `weight` et `bias` à 0 ; 5. le score d'une fenêtre est : embedding standardisé, multiplié dimension par dimension par sa porte, puis par `weight`, plus `bias` ; la porte est la fonction logistique de `(x · down) · up + gate_bias` ; 6. perte : entropie croisée à classes équilibrées (`balanced_bce`) ; 7. si `validation` est donné, ses fenêtres sont standardisées avec la moyenne et l'échelle de l'entraînement et servent de critère ([`validation_criterion`](regularization/torch_training.py#L284) : la perte, ou 1 − AP) ; 8. [`optimise`](regularization/torch_training.py#L70) : tout le lot à chaque pas, optimiseur AdamW, pénalité `weight_decay` sur les cinq paramètres ; 9. rend la tête en `float32`.
- Détails : `meta` contient toujours `rank`, `weight_decay`, `epochs`, `lr` ; `dim_dropout`, `warmup`, `clip_norm`, `average` seulement s'ils sont actifs ; `best_epoch` et `validation_curve` seulement avec `validation`. Sans `validation`, `patience` ne fait rien. Hors tests, `fit_with_options` passe `validation` avec `patience=None` (elle relève la courbe entière de chaque fold interne), puis réentraîne sans validation sur le nombre d'époques retenu.
- Options reçues du régularisateur (`Regularizer.torch_options`, pour `gated` : R40, R42, R46, R59, R64 d'après `regularization/names.py`) : `dim_dropout` (R46 : une part des dimensions éteinte au hasard à l'entraînement), `warmup` et `clip_norm` (R59), `average`, `ema_decay`, `swa_start` (R64), `epochs` et `weight_decay`.
- Pourquoi (docstring du fichier, DECISIONS n° 110) : la logistique donne un poids fixe à chaque dimension ; ici le poids dépend du son entendu. Les deux matrices sont de rang faible (8), sinon il y aurait autant de paramètres que le carré de la dimension pour une cinquantaine d'enregistrements positifs. Au départ `up` et `gate_bias` sont nuls : toutes les portes valent ½, la tête part d'une logistique et la porte ne s'en écarte que si les données le demandent.
- `logits(inputs, train)` ([gated.py:123](gated.py#L123)), fonction interne : le score de l'étape 5, avec le dropout de R46 quand `train` est vrai.
- `numpy(t)` ([gated.py:154](gated.py#L154)), fonction interne : un paramètre torch rendu en tableau `float32`.

#### `GatedHead` — [gated.py:31](gated.py#L31)

- Champs : `mean`, `scale`, `down` (dimension × rang), `up` (rang × dimension), `gate_bias`, `weight`, `bias`, `meta`.
- `save(directory)` ([gated.py:52](gated.py#L52)) : `weights.npz` (les six tableaux de `ARRAYS`) et `manifest.json` (`meta`, puis `format: gated` et `bias`, écrits après `meta` qui ne peut pas les écraser), sans pickle ; ajoutée au lot 2-D pour que `kit <détecteur> train --methods gated` serve la tête. `load(directory)` ([gated.py:61](gated.py#L61)) : l'inverse, refuse un autre `format`.
- `decision(X)` ([gated.py:46](gated.py#L46)) : le score, en numpy. Appelée par `head.fit_and_score` et par `fit_with_options` (choix du weight decay).
- `gates(X)` ([gated.py:41](gated.py#L41)) : la porte de chaque dimension pour chaque fenêtre, « ce que la tête écoute » (docstring). Aucun appelant hors de `tests/heads/test_gated.py`.
- `_sigmoid(x)` ([gated.py:26](gated.py#L26)) : la fonction logistique, écrite `0,5 × (1 + tanh(x / 2))`.

## `proto_probe.py` : la sonde à prototypes sur les jetons

Une tête apprise sur les jetons : 8 « prototypes » de la taille d'un jeton ; chaque jeton de la fenêtre est comparé à chaque prototype, on garde pour chaque prototype sa meilleure ressemblance dans la fenêtre, et une couche linéaire transforme ces 8 nombres en score. Ne lit et n'écrit rien ; s'entraîne avec torch, s'applique en numpy. Utilisé par la tête `proto_probe` de `head.fit_and_score`, donc par `kit <détecteur> heads` quand l'encodeur a des jetons, et par `anuraset/calcul/global_bench.py --tokens`. Tests : [`tests/heads/test_proto_probe.py`](../../tests/heads/test_proto_probe.py).

#### `fit_proto_probe(tokens, y, n_prototypes=8, weight_decay=1e-3, epochs=200, lr=5e-2, seed=0, patience=20)` — [proto_probe.py:55](proto_probe.py#L55)

- Quand : un seul appelant hors tests, [`head.fit_and_score`](head.py#L663), avec `seed` pour tout réglage.
- Reçoit : les jetons à plat des fenêtres d'entraînement et leurs labels. Renvoie : un `ProtoProbeHead`.
- Fait : 1. charge torch (`import_torch`) ; sans torch : `RuntimeError` « la sonde à prototypes s'entraîne avec torch (uv sync --group research) » ; 2. refuse des jetons qui ne sont pas en 3 dimensions ; 3. calcule moyenne et écart-type de chaque dimension sur tous les jetons de toutes les fenêtres et standardise ([`attentive.standardised_tokens`](attentive.py#L55), une seule copie `float32`), puis ramène chaque jeton à la norme 1, sur place ; 4. tire les prototypes de départ : 8 fenêtres positives au hasard (avec remise ; toutes les fenêtres s'il n'y a aucun positif) et, dans chacune, un jeton au hasard ; 5. poids de la couche linéaire et biais à 0 ; 6. perte : entropie croisée où les positifs pèsent `négatifs / positifs` ([`balanced_bce`](regularization/torch_training.py#L32)) ; 7. [`optimise`](regularization/torch_training.py#L70) : descente sur tout le lot à la fois, optimiseur Adam, 200 pas, pénalité `weight_decay` sur le poids et le biais mais pas sur les prototypes ; 8. rend les prototypes ramenés à la norme 1, le poids, le biais, et `meta` (`n_prototypes`, `epochs`, `lr`, `n_tokens`).
- Détail : `optimise` est appelée sans critère de validation ; `patience` ne fait donc rien, les 200 époques sont toujours faites.
- Pourquoi (docstring du fichier, n° 151) : c'est la tête que proposent les auteurs de Bird-MAE ; une note brève dans un seul jeton n'est pas diluée par la moyenne de la fenêtre. Version simplifiée : pas de perte d'orthogonalité entre prototypes.
- `_normalise(x)` ([proto_probe.py:28](proto_probe.py#L28)) : divise chaque vecteur par sa norme (au moins 1e-8).

#### `ProtoProbeHead` — [proto_probe.py:33](proto_probe.py#L33)

- Champs : `mean`, `scale`, `prototypes` (K lignes de norme 1), `weight` (K valeurs), `bias`, `meta`. Pas de `save` ni de `load`.
- `decision(tokens)` ([proto_probe.py:51](proto_probe.py#L51)) : `activations` multipliées par `weight`, plus `bias`. Appelée par `head.fit_and_score`.
- `activations(tokens)` ([proto_probe.py:41](proto_probe.py#L41)) : un tableau (fenêtres, K) : pour chaque prototype, la plus grande similarité cosinus trouvée parmi les jetons de la fenêtre.

## `dann.py` : tête R66, apprentissage adverse contre le micro

Une tête à petit réseau qui apprend à reconnaître le chant tout en rendant le micro méconnaissable dans sa représentation. Ne lit et n'écrit aucun fichier ni aucune table. Entraînement avec torch (groupe `research`), application en numpy. Utilisé par la tête `dann` de [`head.fit_and_score`](head.py#L663), donc par `kit <détecteur> heads` (la tête est dans la liste par défaut quand torch est installé, `head_benchmark.head_methods`). Tests : [`tests/heads/test_new_heads.py`](../../tests/heads/test_new_heads.py).

#### `fit_dann(X, y, seed=0, *, groups, hidden=32, strength=1.0, domain_on="negatives", weight_decay=1e-2, epochs=300, lr=1e-2, dim_dropout=0.0, validation=None, patience=20, monitor="loss", warmup=0, clip_norm=None, average=None, ema_decay=0.99, swa_start=0.75)` — [dann.py:53](dann.py#L53)

- Quand : un seul appelant hors tests, [`head.fit_and_score`](head.py#L663) pour la méthode `dann`, à travers [`regularization.fit_with_options`](regularization/torch_training.py#L361). Les micros viennent de `regularizer.context.groups`, les réglages de `Regularizer.dann_options()` (section `regularization.R66` : `hidden` 32, `strength` 1,0, `domain_on` negatives, `weight_decay` 0,01, `epochs` 300, `lr` 0,01), complétés par les options torch du nom de la tête (`dann+R42`…).
- Reçoit : les embeddings, les labels 0/1, et `groups`, le micro de chaque fenêtre (le « domaine »). Renvoie : un `DannHead`.
- Fait : 1. charge torch ; refuse un `domain_on` autre que `negatives` ou `all` (`ValueError`) ; 2. standardise les embeddings ; 3. numérote les micros ; 4. choisit les fenêtres sur lesquelles le micro est appris : les négatifs seuls (défaut) ou toutes ; 5. crée la représentation h = tanh(A·x̃ + a) à `hidden` dimensions, la sortie A. blanci `w·h + b`, et un classifieur de micro branché sur h ; 6. à chaque époque : perte = entropie croisée A. blanci à classes équilibrées + entropie croisée du micro, calculée derrière une inversion du gradient (`grad_reverse`) dont la force monte de 0 à `strength` au fil des époques (`dann_strength`) ; 7. optimise avec `regularization.optimise`, toujours en AdamW ; 8. rend la tête sans le classifieur de micro, avec dans `meta` les réglages, le nombre de micros et `adversary`.
- Détails : l'adversaire n'est branché que s'il y a au moins deux micros parmi les fenêtres choisies et si `strength` > 0 ; sinon c'est « un petit réseau ordinaire » (docstring), et `meta["adversary"]` vaut faux. Le weight decay s'applique à tous les paramètres, classifieur de micro compris.
- Pourquoi (docstring du fichier, DECISIONS n° 124 et 109) : c'est la version apprise de R21 ; le micro n'est appris que sur les négatifs pour que la représentation rende les fonds indiscernables sans être poussée à cacher le chant : si A. blanci chante surtout sur certains micros, effacer le micro partout effacerait une partie du chant.
- `fit_dann.needs_groups = True` ([dann.py:186](dann.py#L186)) : un attribut posé sur la fonction ; `fit_with_options` le lit pour lui passer les micros (`groups=`), ce qu'elle ne fait pas pour les autres têtes torch.
- `represent(inputs)` ([dann.py:116](dann.py#L116)), `logits(inputs, train)` ([dann.py:119](dann.py#L119)), `loss_of()` ([dann.py:124](dann.py#L124)), `numpy(t)` ([dann.py:160](dann.py#L160)), fonctions internes : la représentation, le score, la perte d'une époque (elle compte les époques pour la force de l'inversion), la conversion des poids en numpy `float32`.

#### `DannHead` — [dann.py:35](dann.py#L35)

- Quand : rendu par `fit_dann`. Contient la standardisation, la matrice `down` (A) et son biais, le vecteur `weight`, le biais, `meta`.
- `representation(X)` ([dann.py:44](dann.py#L44)) : h, « ce que la tête garde de l'embedding, le micro en moins » (docstring) ; appelée par `decision` et par un test.
- `decision(X)` ([dann.py:49](dann.py#L49)) : le score, `representation(X) · weight + bias` ; appelée par `head.fit_and_score` et `fit_with_options`.
- Détail : pas de `save` ni de `load`, à la différence de `AttentiveHead`.

## `signal_processing.py` : traitement du signal sans apprentissage

Calcule, sans encodeur ni apprentissage, ce qui se mesure directement sur le son, pour chaque cible du détecteur selon ses réglages du signal (`inputs/labels.signal_of` : la section `signal` de la configuration, remplacée clé par clé par le bloc `signal` de la cible dans `cibles.yaml` du détecteur) : les débuts de notes dans la bande du chant, le rythme (intervalles entre notes), la persistance (suites de fenêtres positives), et en amont de l'encodeur deux transformations du son (passe-bande, débruitage) et quatre portes qui arrêtent une fenêtre avant l'encodage. Lit : les fichiers audio sous `paths.raw` (`compute_onsets`), la table `onsets` (`load_onsets`), les réglages du signal des cibles et la section `signal_processing.upstream` de la configuration (ou l'ancienne section `prefilter`). Écrit : la table `onsets` seulement (`store_onsets`, en `INSERT OR REPLACE`) ; jamais sur les disques des enregistrements. Utilisé par `kit <détecteur> onsets`, `kit <détecteur> embed` (transformations et portes), `kit <détecteur> upstream-bench`, `kit <détecteur> fusion`, `kit <détecteur> fusion-bench`, `kit <détecteur> score --fusion`, `kit <détecteur> select --method gaps`, par `inputs/dataset.py` (faux négatifs suspects), par `heads/head.py` (`GATED_SCORE`), par `exploration/` et les notebooks `01_explorer_une_fenetre.ipynb` et `03_traitement_du_signal.ipynb`. Tests : [`tests/heads/test_signal_processing.py`](../../tests/heads/test_signal_processing.py) (enveloppe, débuts de notes, rythme, persistance, table `onsets`) et [`tests/embedding/test_upstream.py`](../../tests/embedding/test_upstream.py) (transformations, portes, `Upstream`) ; aussi `tests/combination/test_stacking.py` (`store_onsets`, `onset_counts`), `tests/exploration/test_explore.py`, `tests/embedding/test_embed.py` (`Upstream.transform_tag`), et `tests/interfaces/test_cli_pipeline.py`, seul endroit où `compute_onsets` est exercée (par la commande `onsets`).

#### `compute_onsets(con, recordings, raw_root, signals, channel=0, commit_every=50, workers=1, tracks=None, renamed=None)` — [signal_processing.py:403](signal_processing.py#L403)

- Quand : c'est le cœur de `kit <détecteur> onsets`, seul appelant ([`cli.onsets`](../cli.py#L2326)). La commande lui passe la liste de `embed.select_recordings(con, site=site)` (réduite à `dataset.benchmark_subset` avec `--subset benchmark`), `paths.raw`, les réglages du signal de chaque cible (`labels.signals_of`, ou ceux de `--cible` seule), `cfg["audio"]["channel"]` (0 dans `config/default.yaml`), la piste de chaque enregistrement (`tracks`, `embedding/channels.recording_tracks` : celle que lit l'encodage, S60 de l'audit de portabilité) et `workers` (4 par défaut dans la commande, 1 dans la fonction).
- Reçoit : la connexion, le tableau des enregistrements, la racine de l'audio, `{code de cible : réglages du signal}`, le canal. Renvoie : un dictionnaire `computed`, `skipped`, `errors`, `onsets` (nombre total de débuts de notes trouvés, toutes cibles), `beyond_band`, `outside_raw` (fichiers lus sur un autre disque que `raw_root`).
- Fait : 1. lit les couples (`recording_id`, `target`) déjà présents dans la table `onsets` ; 2. garde les enregistrements à qui manque au moins une des cibles demandées (`skipped` = les autres) ; 3. les lit une fois et calcule les cibles manquantes dans `workers` fils avec `core.ahead.ahead` (avance de `2 * workers`) ; 4. dans le fil principal, pour chaque résultat : `None` compte dans `errors`, sinon `store_onsets` pour chaque cible et les compteurs ; 5. valide la base tous les `commit_every` enregistrements calculés, puis une dernière fois à la fin.
- Détails qui ne se voient pas : la reprise est guidée par la table seule. Un enregistrement qui y a une ligne pour une cible est sauté pour elle, sauf si elle a été calculée sur une autre piste que la sienne (`tracks` : la ligne est alors recalculée et remplacée ; sans `tracks`, `channel` pour tous) ; les réglages du signal ne sont pas suivis : changer le bloc `signal` d'une cible demande d'effacer ses lignes avant de relancer. Le fichier est cherché par `core.locate.RecordingFinder`, comme à l'encodage : sous `raw_root`, son nom en base puis celui du dossier renommé à la copie, puis sur les autres disques branchés, à f_e et durée égales (`renamed`, `audio.renamed` ; X50, lot N-transversal du troisième tour de l'audit de portabilité (22/12/2026)). Absent de tous les disques, il compte dans `errors` (« illisibles » dans le message de la commande).
- Pourquoi : la docstring dit « lecture seule de l'audio » ; la docstring de `cli.onsets` dit que c'est la seule commande qui calcule les débuts de notes et qu'il faut la lancer avant `fusion`.
- `prepare(rec)` ([signal_processing.py:456](signal_processing.py#L456)), fonction interne, tourne dans les fils : `core.audio.load_audio` du fichier rendu par `RecordingFinder`, puis `recording_onsets` pour chaque cible qui manque à l'enregistrement ; toute exception à la lecture rend `None` (commentaire : « fichier illisible : déjà signalé à l'inventaire »).
- Lot 7 de l'audit de portabilité (20/12/2026) (B38) : une cible dont la bande commence au-dessus de la moitié de la f_e du fichier (`band_beyond` : tirs à 5–9 kHz dans un fichier à 8 kHz) range 0 début de note pour ce fichier, compté dans `beyond_band` (« f_e trop basse ») ; lecture et calcul sont dans un même `try`, une erreur est comptée et la commande continue (avant : « Wn[0] must be less than Wn[1] » sortait de `prepare` et arrêtait `kit … onsets`).

#### `recording_onsets(wav, sr, signal_cfg)` — [signal_processing.py:279](signal_processing.py#L279)

- Quand : dans `prepare` de `compute_onsets` ; et dans [`embed.embed_recordings`](../embedding/embed.py#L432), quand des portes sont actives et que l'enregistrement n'a pas de ligne dans `onsets` (les débuts de notes sont alors calculés pour la porte, sans être rangés).
- Reçoit : le signal d'un enregistrement entier, sa fréquence, les réglages du signal d'une cible (`labels.signal_of`). Renvoie : les instants de début de note, en secondes.
- Fait : appelle `detect_onsets` avec `band_hz`, `note_dur_s` et `onset_k_mad` de la cible (A. blanci : 4 400–5 500 Hz, 0,07–0,13 s et 4,0) ; le lissage reste celui par défaut (0,01 s).

#### `detect_onsets(wav, sr, band=None, note_dur_s=None, k_mad=None, smooth_s=0.01, target=None)` — [signal_processing.py:74](signal_processing.py#L74)

- Quand : appelée par `recording_onsets` (enregistrement entier), `note_snr_db`, [`baselines.window_features`](baselines.py#L267) (une fenêtre, à 24 kHz), [`explore.onset_sweep`](../exploration/explore.py#L418) et [`explore_plots.plot_window`](../exploration/explore_plots.py#L150) ; tous passent la bande, les durées et k de la cible.
- Reçoit : un signal mono, sa fréquence, la bande, les durées de note acceptées, le facteur du seuil, le lissage, la cible. Renvoie : un tableau des instants (s) où commence un événement de la durée d'une note.
- Défauts (template, lot 3-A2) : une bande, des durées ou un k non donnés sont ceux de la cible `target` (`default_signal`) ; pour Blanci, les anciennes valeurs écrites en dur (4 400–5 500 Hz, 0,07–0,13 s, 4,0), lues dans son `cibles.yaml`, au bit près.
- Fait : 1. calcule l'enveloppe en dB dans la bande (`band_envelope_db`) ; 2. pose le seuil à médiane + `k_mad` × MAD de cette enveloppe (MAD = médiane des écarts absolus à la médiane, plus 1e-6) ; 3. repère chaque passage continu au-dessus du seuil (un passage qui touche le début ou la fin du signal est fermé au bord) ; 4. garde ceux dont la durée est entre `note_dur_s[0]` et `note_dur_s[1]`, bornes comprises ; 5. rend leurs instants de début.
- Pourquoi (docstring) : le seuil est adaptatif, « robuste au fond de chaque enregistrement ». La docstring ajoute « jamais de filtre amont (bande saturée, §3) », ce que les portes `notes` et `rhythm` contredisent (voir l'écart n° 18).
- Lot 7 de l'audit de portabilité (20/12/2026) (B38) : rend un tableau vide quand `band_beyond(band, sr)` (bande au-dessus de 0,99 × f_e / 2), au lieu de lever.

#### `band_envelope_db(wav, sr, band, smooth_s=0.01)` — [signal_processing.py:59](signal_processing.py#L59)

- Quand : appelée par `detect_onsets`, `note_snr_db` et [`explore_plots.plot_window`](../exploration/explore_plots.py#L150) (pour tracer l'enveloppe et le seuil).
- Reçoit : un signal, sa fréquence, la bande `(bas, haut)` en Hz, la durée du lissage. Renvoie : l'enveloppe en dB, un point par échantillon.
- Fait : 1. ramène la borne haute sous 0,99 × la fréquence de Nyquist ; 2. filtre passe-bande Butterworth d'ordre 4, appliqué dans les deux sens (`sosfiltfilt`, pas de décalage dans le temps) ; 3. prend le module du signal analytique (`hilbert`) : l'amplitude instantanée ; 4. la lisse par une moyenne glissante de `max(1, round(smooth_s × sr))` échantillons ; 5. rend `20 × log10(enveloppe + 1e-10)`.
- Détail : la moyenne glissante passe par `uniform_filter1d(mode="constant")` quand le signal est au moins aussi long que la fenêtre de lissage, sinon par `np.convolve(..., "same")` ; le commentaire dit que c'est le même calcul, sept fois plus vite.

#### `store_onsets(con, recording_id, onsets, channel, target=None)` — [signal_processing.py:291](signal_processing.py#L291)

- Quand : appelée par `compute_onsets` seulement (et par des tests de `test_signal_processing.py` et `test_stacking.py`).
- Écrit : une ligne de la table `onsets` en `INSERT OR REPLACE` : l'enregistrement, la cible (`target`, facultative s'il n'y en a qu'une : `labels.resolve_target`), le canal en texte, les instants en liste JSON arrondis à 4 décimales, la date (`core.db.utc_now`). Ne valide pas : c'est l'appelant qui fait `commit`.
- Détail : la clé de la table est (`recording_id`, `target`) (migration 9 de `core/db.py`, qui donne à la première cible les lignes calculées avant) : une ligne par enregistrement et par cible, quel que soit le canal.

#### `load_onsets(con, recording_ids=None, target=None, tracks=None)` — [signal_processing.py:317](signal_processing.py#L317)

- Quand : appelée par [`embed.embed_recordings`](../embedding/embed.py#L432) (un enregistrement à la fois, si des portes sont actives), [`service.fused_scores`](../service.py#L2845), [`service.window_gate_values`](../service.py#L3603) et [`stacking.build_level1`](../combination/stacking.py#L200).
- Reçoit : la connexion, au besoin des identifiants d'enregistrements, et la cible (facultative s'il n'y en a qu'une ; plusieurs cibles sans cible dite : `ValueError`). Renvoie : un dictionnaire `{recording_id: tableau des débuts de notes (s)}` de cette cible ; un enregistrement jamais traité pour elle n'y figure pas.
- Fait : sans identifiants, lit toute la table ; avec, retire les doublons et interroge par paquets de 500 (commentaire : « sous la limite de paramètres de SQLite »). Avec `tracks` (`embedding/channels.recording_tracks`, passé par la fusion et les portes), un enregistrement dont les débuts ont été calculés sur une autre piste que la sienne est laissé de côté, comme un enregistrement jamais traité (S60 : sur Blanci, ≈ 18 % des enregistrements, à relancer avec `kit blanci onsets`) ; sans `tracks`, la colonne `channel` n'est pas lue.

#### `rhythm_features(onsets, duration_s, ioi_range_s=None, target=None)` — [signal_processing.py:137](signal_processing.py#L137)

- Quand : appelée par `window_rhythm` (une fenêtre) et `signal_features` ; importée par le notebook `01_explorer_une_fenetre.ipynb`.
- Reçoit : des débuts de notes, la durée du segment, la plage d'intervalles de la cible (à défaut, celle de `target` : `default_signal`), la cible (facultative s'il n'y en a qu'une). Renvoie : un dictionnaire de cinq descripteurs.
- Fait : trie les débuts de notes, calcule les intervalles entre notes consécutives (IOI), puis : `onset_rate_hz` (notes par seconde, 0 si la durée est nulle), `ioi_median_s` (`nan` sans intervalle), `ioi_cv` (écart-type ÷ moyenne des intervalles, `nan` s'il y a moins de deux intervalles), `frac_ioi_<code>` (part des intervalles dans la plage, 0 sans intervalle ; nom par `frac_ioi_column`, Blanci : `frac_ioi_blanci`), `frac_ioi_short` (part des intervalles sous `SHORT_IOI_FRACTION` × le bas de la plage, 0 sans intervalle ; Blanci : 0,5 × 1,2 = 0,6 s, le même flottant que l'ancien 0,6 écrit en dur).
- Pourquoi : la docstring du fichier donne la plage d'A. blanci (IOI 1,200–1,906 s, moyenne 1,414 s) et dit que les intervalles courts signalent plusieurs chanteurs (hypothèse H21). Le commentaire de `SHORT_IOI_FRACTION` ([signal_processing.py:134](signal_processing.py#L134)) dit la règle (moitié de l'intervalle minimal d'un chanteur seul, deux chanteurs à peu près en alternance) et sa limite (H21 non vérifiée ; sans rythme, plage générique 0,05–5 s, la colonne ne dit presque rien).

#### `window_rhythm(windows, onsets, ioi_range_s=None, target=None)` — [signal_processing.py:363](signal_processing.py#L363)

- Quand : un seul appelant, [`stacking.signal_features`](../combination/stacking.py#L140), elle-même appelée par `stacking.build_level1` (entraînement de la fusion) et `service.fused_scores` (score avec fusion), qui passent la plage et le code de la cible.
- Reçoit : un tableau de fenêtres (`recording_id`, `offset_s`, `dur_s`), le dictionnaire de `load_onsets`, la plage d'intervalles et la cible (à défaut : `default_signal`). Renvoie : un tableau aligné sur les fenêtres, colonnes `rhythm_columns(target)` (une cible sans rythme, coup de feu ou pluie, a des valeurs définies : 0 ou `nan`, jamais d'erreur).
- Fait : pour chaque fenêtre, garde les débuts de notes de son enregistrement qui tombent dans `[offset, offset + dur[`, les ramène au début de la fenêtre, et appelle `rhythm_features` ; si l'enregistrement n'a pas de débuts de notes calculés, la ligne est `nan`.

#### `persistence_features(window_scores, threshold, offsets_s=None, gap_radius_s=GAP_RADIUS_S)` — [signal_processing.py:187](signal_processing.py#L187)

- Quand : appelée par `recording_persistence` et `signal_features`.
- Reçoit : les scores des fenêtres d'un enregistrement, dans l'ordre du temps, un seuil, et au besoin les décalages des fenêtres. Renvoie : un dictionnaire de six descripteurs.
- Fait : une fenêtre est positive si son score est ≥ `threshold`. Puis : `frac_windows` (part de fenêtres positives), `n_positive`, `longest_run` (plus longue suite de positives), `n_isolated` (suites d'une seule fenêtre : faux positifs suspects), `span` (écart entre la première et la dernière positive, en secondes avec `offsets_s`, en nombre de fenêtres sinon), `n_gaps` (fenêtres négatives encadrées de positives, par `surrounded_by_positives`).
- Détail : pour `n_gaps`, le rayon vaut `gap_radius_s` secondes quand les décalages sont donnés, et 2 fenêtres sinon (docstring).

#### `recording_persistence(scores, threshold=0.0, gap_radius_s=GAP_RADIUS_S)` — [signal_processing.py:388](signal_processing.py#L388)

- Quand : appelée par [`stacking.build_level1`](../combination/stacking.py#L200) (dans chaque fold, sur toutes les fenêtres des enregistrements testés, seuil `PERSISTENCE_THRESHOLD` = 0,0) et par [`service.fused_scores`](../service.py#L2845) (seuil relu de la fusion enregistrée, `persistence_threshold`).
- Reçoit : un tableau (`recording_id`, `offset_s`, `score`) de toutes les fenêtres des enregistrements. Renvoie : un tableau indexé par enregistrement, colonnes `PERSISTENCE_COLUMNS`.
- Fait : trie par décalage, groupe par enregistrement, appelle `persistence_features` avec les décalages.
- Lot 10 de l'audit de portabilité (21/12/2026) (S7) : `gap_radius_s` passé à `persistence_features` (avant : 6 s fixes, quel que soit `signal_processing.gap_radius_s`) ; `build_level1` passe celui du détecteur, `fused_scores` celui rangé avec la fusion (6 s pour une fusion d'avant).
- S44 (reste du lot 3b, 22/12/2026) : `build_level1` et `train_fusion` prennent le rayon de la cible (`dataset.gap_radius_of(cfg, cible)` : bloc `ecologie` de `cibles.yaml`), sinon celui du détecteur ; il est rangé avec sa fusion et comparé au score.

#### `surrounded_by_positives(centers, positive_centers, radius=GAP_RADIUS_S)` et `GAP_RADIUS_S` — [signal_processing.py:165](signal_processing.py#L165)

- Quand : `surrounded_by_positives` est appelée par `persistence_features`, par [`dataset.suspect_false_negatives`](../inputs/dataset.py#L792), [`selection.gap_candidates`](../annotation/selection.py#L758) (`kit <détecteur> select --method gaps`) et [`explore.recording_windows`](../exploration/explore.py#L257).
- Reçoit : les centres (s) des fenêtres à juger, les centres des positifs, un rayon. Renvoie : un tableau de booléens, vrai pour chaque centre qui a un positif strictement avant lui et un strictement après lui, chacun à `radius` secondes au plus.
- Fait : trie les positifs, cherche par dichotomie le dernier positif avant et le premier après chaque centre ; sans positif ou sans centre, tout est faux.
- Pourquoi (docstring, DECISIONS n° 102) : une fenêtre négative ainsi encadrée est un faux négatif suspect, « le miroir » du positif isolé.
- `GAP_RADIUS_S` ([signal_processing.py:165](signal_processing.py#L165)) vaut 6,0 s ; commentaire : « ≈ 4 notes d'A. blanci (intervalle moyen 1,414 s) », valeur d'A. blanci gardée comme générique (un détecteur au rythme différent règle `signal_processing.gap_radius_s`). C'est la valeur de repli de `signal_processing.gap_radius_s` (6,0 aussi dans `config/default.yaml`), lue par [`dataset.gap_radius_of`](../inputs/dataset.py#L160) (depuis le n° 231, à la place de l'ancien `pairing_options`), `selection.gap_candidates` et `explore.recording_windows`, et la valeur par défaut du rayon de trois fonctions de `inputs/dataset.py` (paramètre `gap_radius_s` de `training_set` et `embedded_training_set` ; paramètre `radius` de `suspect_false_negatives`).

#### `frac_ioi_column(target=None)`, `rhythm_columns(target=None)`, `all_rhythm_columns()` et `PERSISTENCE_COLUMNS` — [signal_processing.py:108](signal_processing.py#L108)

- `frac_ioi_column` : `frac_ioi_<code>` de la cible (`labels.resolve_target` : facultative s'il n'y en a qu'une) ; Blanci : `frac_ioi_blanci`, le nom d'avant, lu par sa fusion enregistrée et par `signal_processing.columns` de son detecteur.yaml.
- `rhythm_columns` ([signal_processing.py:116](signal_processing.py#L116)) : les cinq descripteurs de rythme d'une cible, dans l'ordre de `rhythm_features` ; nomme les colonnes de `window_rhythm`.
- `all_rhythm_columns` ([signal_processing.py:121](signal_processing.py#L121)) : ceux de toutes les cibles du détecteur (une `frac_ioi_<code>` par cible), lus à l'appel dans `labels.TARGET_CODES` ; Blanci : exactement l'ancien `RHYTHM_COLUMNS`, remplacé par ces fonctions (lot 3-A2). Sert à [`stacking.seq_columns`](../combination/stacking.py#L156), qui garde les descripteurs de rythme si `signal_processing.position` contient `parallel` et ceux de persistance s'il contient `downstream`.
- `PERSISTENCE_COLUMNS` ([signal_processing.py:353](signal_processing.py#L353)) : les six de persistance ; nomment les colonnes de `recording_persistence`.

#### `default_signal(target=None)` — [signal_processing.py:40](signal_processing.py#L40)

- Quand (lot 3-A2) : par les fonctions de ce fichier et de `baselines.py` appelées sans réglage du signal (`detect_onsets`, `note_snr_db`, `rhythm_features`, `window_rhythm`, `signal_features`, `baselines.note_patch`, `baselines.oof_template_scores`). Les chaînes de production passent toujours les réglages de leur config : seuls des tests et un usage direct s'en servent.
- Reçoit : la cible (facultative s'il n'y en a qu'une). Renvoie : ses réglages du signal, `labels.signal_of(load_config(), target)` : la section `signal` de la config du détecteur courant, remplacée clé par clé par le bloc `signal` de la cible.
- Pourquoi : remplace les valeurs d'A. blanci écrites en dur dans les signatures (4 400–5 500 Hz, 0,07–0,13 s, 1,2–1,906 s) ; pour Blanci elles viennent désormais de son `cibles.yaml`, identiques au bit près (vérifié avant / après sur données synthétiques). Limite : relit la config à chaque appel (quelques millisecondes), d'où son usage hors des boucles de production.

#### `signal_features(onsets, window_scores, threshold=0.5, duration_s=120.0, offsets_s=None, ioi_range_s=None, target=None)` — [signal_processing.py:220](signal_processing.py#L220)

- Quand : aucun appelant hors tests (un test de `test_signal_processing.py`). À ne pas confondre avec [`stacking.signal_features`](../combination/stacking.py#L140), une autre fonction du même nom, qui est celle que la fusion utilise.
- Fait : réunit en un dictionnaire `rhythm_features(onsets, duration_s, ioi_range_s, target)` et `persistence_features(window_scores, threshold, offsets_s)` pour un enregistrement. `duration_s` = 120,0 (durée d'un enregistrement d'A. blanci) reste le défaut : sans appelant de production, il est laissé (voir le rapport du lot 3-A2).

#### `note_snr_db(wav, sr, band=None, note_dur_s=None, k_mad=None, neighbour_s=0.5, target=None)` — [signal_processing.py:236](signal_processing.py#L236)

- Quand : aucun appelant hors tests (un test de `test_signal_processing.py`).
- Reçoit : un signal et les réglages de détection (non donnés : ceux de la cible, `default_signal`). Renvoie : le rapport signal sur bruit du chant en dB, ou `nan` sans note détectée (ou sans voisinage).
- Fait : 1. détecte les notes (`detect_onsets`) ; 2. passe l'enveloppe en puissance ; 3. marque comme « note » les `note_dur_s[1]` secondes qui suivent chaque début (la durée maximale acceptée, pas la durée mesurée), et comme « voisinage » les `neighbour_s` secondes de part et d'autre, notes exclues ; 4. rend `10 × log10(puissance moyenne des notes ÷ puissance moyenne du voisinage)`.
- Pourquoi (docstring) : ventiler le rappel par RSB. Aucun code du projet ne le fait aujourd'hui.

#### `TRANSFORMS`, `GATES`, `ONSET_GATES`, `FEATURES`, `GATE_THRESHOLD_KEY`, `GATE_DEFAULTS`, `GATED_SCORE` — [signal_processing.py:496](signal_processing.py#L496)

- `TRANSFORMS` = `bandpass`, `denoise` : elles changent le son donné à l'encodeur. `GATES` = `band_energy`, `band_contrast`, `notes`, `rhythm` : elles arrêtent une fenêtre. `ONSET_GATES` = `notes`, `rhythm` : les deux portes comptées sur les débuts de notes. `FEATURES` = les six noms, ceux qu'accepte `--upstream`.
- `GATE_THRESHOLD_KEY` ([signal_processing.py:500](signal_processing.py#L500)) dit sous quelle clé de la configuration se lit le seuil (`min_db` pour l'énergie et le contraste, `min_count` pour les notes et le rythme) ; `GATE_DEFAULTS` ([signal_processing.py:506](signal_processing.py#L506)) donne les seuils de repli : 6,0 dB, 3,0 dB, 1 note, 1 intervalle.
- `GATED_SCORE` ([signal_processing.py:507](signal_processing.py#L507)) = −1 000 000, le score d'une fenêtre arrêtée ; commentaire : il est fini parce que « les métriques refusent −inf ». Lu par `apply_gate`, [`head.oof_scores`](head.py#L867) (les fenêtres arrêtées ne sont jamais apprises et reçoivent ce score), [`stacking.design_matrix`](../combination/stacking.py#L348) et [`service.fused_scores`](../service.py#L2845) (un score ≤ `GATED_SCORE` redevient « pas de score de tête »).
- `GATES` est aussi lu par [`service.window_gate_values`](../service.py#L3603), [`explore.gate_report`](../exploration/explore.py#L387), [`explore_plots.plot_indices`](../exploration/explore_plots.py#L134) et le notebook `03_traitement_du_signal.ipynb`.
- Pourquoi (commentaire en tête de section, DECISIONS n° 90 et 103) : le traitement du signal et le seuillage spectral « ne font qu'un » ; une transformation change le son, donc l'encodeur et son stock (`<nom>+<étiquette>`) ; une fenêtre arrêtée n'est pas encodée, n'est jamais apprise, et un positif arrêté compte comme manqué.

#### `upstream_from_cfg(cfg, only=None)` — [signal_processing.py:641](signal_processing.py#L641)

- Quand : appelée par [`cli.upstream_chain`](../cli.py#L1623) (donc par `kit <détecteur> embed`, et par `kit <détecteur> anuraset campaign` avec `"none"`), par [`cli.upstream_bench_command`](../cli.py#L1634) (avec la valeur de `--upstream`), par [`encoders._with_transforms`](../embedding/encoders/__init__.py#L50) (pour compléter les réglages d'une transformation), par `onset_gates` ; aussi par le notebook `01_explorer_une_fenetre.ipynb`.
- Reçoit : la configuration, et au besoin `only`, une liste de noms ou un texte « bandpass,notes » ou « none ». Renvoie : un `Upstream`.
- Fait : 1. lit la section (`_upstream_section`) ; 2. avec `only`, les fonctionnalités actives sont exactement celles nommées (« none » et les noms vides sont ignorés) ; un nom inconnu lève `ValueError` « fonctionnalités inconnues : … (connues : …) » ; sans `only`, ce sont celles dont `enabled` est vrai dans la section ; 3. pour chaque transformation active, part des réglages par défaut (`bandpass` : l'enveloppe des bandes des cibles, `targets_band`, ordre 4 ; `denoise` : force 1,0, plancher 0,1) et pose par-dessus ceux de la configuration (Blanci écrit `band_hz: [3000, 7000]` dans son detecteur.yaml : son étiquette reste `bp3-7k`) ; 4. pour chaque porte active, lit son seuil (`gate_threshold`) ; 5. lit `gates.combine` (`all` par défaut) et les réglages du signal de chaque cible (`labels.signals_of`) ; 6. (lot 3-A2, correction) si la porte `band_contrast` est active, chaque cible doit avoir au moins une bande voisine (`baselines.contrast_bands`), sinon `ValueError` « porte band_contrast : pas de bande voisine pour <codes> … » : son contraste vaudrait NaN, et `gate_mask` laisse passer une valeur manquante.
- Détails : `only` remplace les interrupteurs `enabled` mais pas les réglages, qui restent ceux de la configuration (docstring). Les transformations sortent toujours dans l'ordre `bandpass` puis `denoise`, quel que soit l'ordre des noms donnés. Dans `config/default.yaml`, tout est à `enabled: false`.
- `_upstream_section(cfg)` ([signal_processing.py:635](signal_processing.py#L635)) : rend `signal_processing.upstream`, ou un dictionnaire vide. L'ancienne section `prefilter` n'est plus lue (23/12/2026 : elle ne l'était que sans `signal_processing.upstream`, que `default.yaml` donne toujours) ; `config.config_warnings` la dit.
- Lot 7 de l'audit de portabilité (20/12/2026) (B39) : le message d'erreur d'une bande hors du spectrogramme renvoie à `baselines.work_rate`.

#### `targets_band(cfg)` — [signal_processing.py:689](signal_processing.py#L689)

- Quand (lot 3-A2) : par `upstream_from_cfg`, pour la bande par défaut du passe-bande en amont (avant : 3 000–7 000 Hz écrits en dur, la bande d'A. blanci avec ses marges).
- Reçoit : la configuration. Renvoie : `[plus basse borne basse, plus haute borne haute]` des bandes de toutes les cibles (`labels.signals_of`).
- Pourquoi (docstring) : le stock d'embeddings est commun aux cibles, aucune ne doit perdre sa bande. Limite : un Butterworth d'ordre 4 atténue de 3 dB aux bornes ; une marge s'écrit dans `band_hz` (Blanci : 3–7 kHz autour de 4,4–5,5 kHz).

#### `gate_threshold(cfg, name)` — [signal_processing.py:701](signal_processing.py#L701)

- Quand : appelée par `upstream_from_cfg`, `onset_gates`, [`explore.gate_report`](../exploration/explore.py#L387), [`explore_plots.plot_indices`](../exploration/explore_plots.py#L134) et le notebook `03_traitement_du_signal.ipynb`.
- Reçoit : la configuration et le nom d'une porte. Renvoie : son seuil, lu dans `signal_processing.upstream.gates.<nom>` sous la clé de `GATE_THRESHOLD_KEY`, sinon la valeur de `GATE_DEFAULTS`.

#### `Upstream` — [signal_processing.py:541](signal_processing.py#L541)

- Quand : c'est l'objet qui transporte les fonctionnalités actives en amont. Fabriqué par `upstream_from_cfg`, par [`cli.upstream_chain`](../cli.py#L1623) (un `Upstream()` vide quand `signal_processing.position` ne contient pas `upstream` et que `--upstream` n'est pas donné), par [`encoders._with_transforms`](../embedding/encoders/__init__.py#L50) et par [`explore.upstream_stages`](../exploration/explore.py#L377). Reçu par [`embed.embed_recordings`](../embedding/embed.py#L432) (paramètre `gates`), [`UpstreamEncoder`](../embedding/encoders/upstream.py#L17), [`service.upstream_bench`](../service.py#L3668), `embed.stock_identity` et `embed.register_encoder`.
- Contient : `transforms` (`{nom: réglages}`, dans l'ordre d'application), `gates` (`{nom: seuil}`), `combine` (`"all"` par défaut), `signals` (`{code de cible : réglages du signal}`, dont les portes ont besoin). Le stock d'embeddings est commun aux cibles : `embed_recordings` juge les portes pour chaque cible, sur sa bande et ses débuts de notes, et garde une fenêtre dès qu'elle passe pour l'une d'elles.
- `gate_signal()` : les réglages du signal rangés dans l'identité d'un stock à portes (`embed.stock_identity`) : ceux de la seule cible, tels qu'avant les réglages par cible (un stock déjà encodé reste valable), sinon `{code : réglages}`.
- `active` ([signal_processing.py:556](signal_processing.py#L556)) : vrai s'il y a au moins une transformation ou une porte ; `cli.embed` s'en sert pour afficher la ligne « traitement du signal en amont ».
- `transform_tag()` ([signal_processing.py:574](signal_processing.py#L574)) : l'étiquette ajoutée au nom de l'encodeur par `UpstreamEncoder` : `bp3-7k` pour un passe-bande 3–7 kHz, `dn1` pour un débruitage de force 1, joints par `+`. Un ordre de filtre différent de 4 ou un plancher différent de 0,1 s'ajoutent (`bp3-7k-o6`, `dn1-f0.2`). Pourquoi (docstring, DECISIONS n° 143) : deux réglages, deux stocks.
- `gate_tag()` ([signal_processing.py:592](signal_processing.py#L592)) : l'étiquette des portes, ajoutée au nom du stock par `embed_recordings` (`<stock>+g-notes1-rhythm1-all`) et reprise dans le tableau `comparison` de `service.upstream_bench` ; chaîne vide sans porte.
- `transform(wav, sr)` ([signal_processing.py:606](signal_processing.py#L606)) : applique `bandpass` puis `denoise` selon `transforms` et rend du `float32` ; appelée par `UpstreamEncoder.embed`, `UpstreamEncoder.embed_tokens` et `explore.upstream_stages`. La durée de trame du débruitage n'est pas réglable par là (elle reste à 0,02 s).
- `passes(values)` ([signal_processing.py:616](signal_processing.py#L616)) : `gate_mask(values, self.gates, self.combine)` ; appelée par `embed_recordings` (fenêtres à encoder) et `service.upstream_bench`.
- Lot 7 de l'audit de portabilité (20/12/2026) : `beyond(sr)` vrai quand le passe-bande en amont est impossible à cette f_e (B37 : `embed_recordings` écarte alors le fichier et le compte) ; `gate_signal()` range `work_hz` seulement si la fréquence de travail des baselines n'est pas 24 kHz (B39 : l'identité des stocks de Blanci ne change pas).

#### `bandpass(wav, sr, band_hz, order=4)` — [signal_processing.py:510](signal_processing.py#L510)

- Quand : appelée par `Upstream.transform`, et par [`workbench.wav_bytes`](../annotation/workbench.py#L1010) quand on lui passe `band_hz` (le seul appel du poste d'annotation, dans `annotation/app.py`, ne le passe pas ; un test de `tests/annotation/test_workbench.py` le fait).
- Reçoit : un signal ou un lot de fenêtres, la fréquence, la bande. Renvoie : le signal filtré, en `float32`.
- Fait : filtre Butterworth passe-bande appliqué dans les deux sens (phase nulle) le long du dernier axe ; la borne haute est ramenée sous 0,99 × Nyquist ; une bande vide ou négative lève `ValueError` « bande … impossible à … Hz ».

#### `denoise(wav, sr, strength=1.0, floor=0.1, frame_s=0.02)` — [signal_processing.py:519](signal_processing.py#L519)

- Quand : appelée par `Upstream.transform` seulement.
- Reçoit : un signal ou un lot de fenêtres. Renvoie : le signal débruité, de la même longueur, en `float32`.
- Fait : 1. découpe en trames d'une puissance de 2 proche de `frame_s × sr` échantillons (au moins 16), recouvertes aux trois quarts (`stft`) ; 2. pour chaque fréquence, estime le fond par la médiane de l'amplitude sur la durée du signal reçu ; 3. retranche `strength` × ce fond, sans descendre sous `floor` × l'amplitude d'origine ; 4. garde la phase et revient au signal (`istft`), complété par des zéros ou coupé à la longueur de départ.
- Détails : un signal plus court qu'une trame est rendu tel quel. Le fond est celui de chaque fenêtre prise seule (docstring : « fenêtre par fenêtre »).

#### `gate_values(windows, sr, signal_cfg, offsets_s=None, onsets=None, dur_s=None)` — [signal_processing.py:738](signal_processing.py#L738)

- Quand : appelée par [`embed.embed_recordings`](../embedding/embed.py#L432) (toutes les fenêtres d'un enregistrement, à la fréquence d'origine, avec ses débuts de notes), [`service.window_gate_values`](../service.py#L3603) (une fenêtre à la fois, sans débuts de notes) et [`explore.window_indices`](../exploration/explore.py#L349).
- Reçoit : un lot de fenêtres `(n, échantillons)`, la fréquence, les réglages du signal d'une cible, et au besoin les décalages et la durée des fenêtres avec les débuts de notes de l'enregistrement. Renvoie : un tableau à quatre colonnes (`GATES`), une ligne par fenêtre.
- Fait : 1. pour chaque fenêtre, calcule les scores fixes de [`baselines.window_features`](baselines.py#L267) et en tire `band_energy`, `band_contrast` (contre les bandes voisines de la cible, `baselines.contrast_bands` ; NaN sans elles), `notes` et `rhythm` (la partie entière du score `rhythm` des baselines, qui porte un départage en centièmes) ; 2. si `onsets` et `offsets_s` sont donnés, remplace `notes` et `rhythm` par les comptes de `onset_counts` sur les débuts de notes de l'enregistrement.
- Pourquoi (docstring) : notes et rythme sont « les mêmes que le module en parallèle » ; à défaut de débuts de notes de l'enregistrement, ils sont détectés dans la fenêtre seule. `baselines` est importé dans la fonction, pas en tête de fichier (`baselines.py` importe lui-même `detect_onsets` d'ici).

#### `onset_counts(windows, onsets, ioi_range_s)` — [signal_processing.py:716](signal_processing.py#L716)

- Quand : appelée par `gate_values`, [`service.fused_scores`](../service.py#L2845) (porte de rythme d'une fusion placée en amont), [`service.window_gate_values`](../service.py#L3603) et [`stacking.build_level1`](../combination/stacking.py#L200).
- Reçoit : des fenêtres (`recording_id`, `offset_s`, `dur_s`), le dictionnaire des débuts de notes, la plage d'intervalles d'une cible. Renvoie : un tableau à deux colonnes, `notes` (débuts de notes dans la fenêtre) et `rhythm` (intervalles consécutifs dans la plage de la cible).
- Détail : un enregistrement absent du dictionnaire donne `nan` (une porte laisse alors passer) ; un enregistrement présent mais sans aucune note donne 0, ce qu'une porte `notes ≥ 1` arrête.

#### `gate_mask(values, gates, combine="all")` — [signal_processing.py:621](signal_processing.py#L621)

- Quand : appelée par `Upstream.passes`, `gate_sweep`, [`service.fused_scores`](../service.py#L2845), [`service.upstream_bench`](../service.py#L3668), [`stacking.upstream_pass`](../combination/stacking.py#L127) et le notebook `03_traitement_du_signal.ipynb`.
- Reçoit : le tableau des valeurs, les seuils `{porte: seuil}`, la combinaison. Renvoie : un tableau de booléens, vrai si la fenêtre passe.
- Fait : une porte est passée si la valeur est ≥ au seuil ou si elle manque (`nan`) ; `all` exige toutes les portes, `any` une seule ; sans porte, tout passe ; une autre combinaison lève `ValueError` « combinaison inconnue ».
- Pourquoi (docstring) : une valeur manquante laisse passer, « dans le doute, on encode ».

#### `onset_gates(cfg)` — [signal_processing.py:707](signal_processing.py#L707)

- Quand : appelée par [`service.train_fusion`](../service.py#L2688) (le résultat est rangé avec la fusion, sous la clé `gate`) et par [`stacking.upstream_pass`](../combination/stacking.py#L127) (appelée par `stacking._fused` quand l'emplacement contient `upstream`).
- Renvoie : `(portes, combinaison)` pour la chaîne de décision : parmi les portes activées dans la configuration, celles de `ONSET_GATES` ; s'il n'y en a aucune, la porte `notes` à son seuil.
- Pourquoi (docstring) : un module placé en amont sans porte de rythme activée garde au moins celle-là.

#### `apply_gate(scores, passed)` — [signal_processing.py:839](signal_processing.py#L839)

- Quand : partout où un score est rendu pour des fenêtres dont certaines ont été arrêtées : 8 fonctions, `service.py` (5 : `score_and_decide`, `evaluate_holdout`, `evaluate_frozen`, `fused_scores`, `upstream_bench`) et `combination/stacking.py` (3 : `build_level1`, `_secondary_head_oof`, `_fused`).
- Reçoit : des scores et un tableau de booléens « passe ». Renvoie : une copie des scores où chaque fenêtre arrêtée vaut `GATED_SCORE`.

#### `gate_sweep(values, y, recordings, grids=None)` et `GATE_GRIDS` — [signal_processing.py:780](signal_processing.py#L780)

- Quand : appelée par [`service.upstream_bench`](../service.py#L3668) (`kit <détecteur> upstream-bench`) et par le notebook `03_traitement_du_signal.ipynb`.
- Reçoit : les valeurs des portes, les labels 0/1, l'enregistrement de chaque fenêtre, et au besoin d'autres grilles de seuils. Renvoie : un tableau, une ligne par (porte, seuil).
- Fait : pour chaque porte et chaque seuil de la grille, prise seule : part des négatifs arrêtés (`neg_stopped`, le calcul économisé), fenêtres positives perdues, enregistrements positifs gardés, et `recall_ceiling` = enregistrements positifs gardés ÷ enregistrements positifs ; puis l'intervalle de Wilson de ce rappel plafond (`evaluation.evaluate.wilson_interval`).
- Pourquoi (docstring) : un enregistrement positif n'est perdu que si toutes ses fenêtres positives sont arrêtées ; il ne peut alors plus être détecté, quel que soit l'encodeur.
- `GATE_GRIDS` ([signal_processing.py:780](signal_processing.py#L780)) : les seuils essayés par défaut : énergie 0 à 15 dB par pas de 3, contraste 0 ; 1,5 ; 3 ; 4,5 ; 6 ; 9 dB, notes 1 à 4, rythme 1 à 3 (19 lignes en tout).
- `_sweep_row(name, threshold, passed, y, recordings, positive_recordings)` ([signal_processing.py:821](signal_processing.py#L821)) : calcule la ligne d'un couple (porte, seuil).

## `baselines.py` : détecteurs sans encodeur

Calcule, pour une cible du détecteur (ses positifs, un contre les autres, et ses réglages du signal), six scores par fenêtre sans aucun encodeur (énergie en bande, contraste de bande, nombre de notes, rythme, deux corrélations à un template de note) et les évalue comme une tête d'encodeur : fenêtres annotées (écoutées seulement, n° 231), folds groupés par micro, AP et rappel. Lit : les annotations et les enregistrements de la base (par `inputs/dataset.py`), le jeu gelé, des morceaux des fichiers audio sous `paths.raw` (lecture partielle avec `soundfile`), les réglages du signal de la cible (`labels.signal_of`), les sections `benchmark`, `head` et `grids.w3` de la configuration. Écrit : un fichier de scores hors-fold par baseline et par canal sous `paths.reports/oof/` (source `baseline/<nom>/c<canal>`, suivie de `:<cible>` s'il y a plusieurs cibles), et `baselines.csv` (`baselines_<cible>…` s'il y a plusieurs cibles), `baselines_scores.csv`, `baselines.md` sous `paths.reports` ; jamais sur l'audio. Utilisé par `kit <détecteur> baselines` ; `evaluation_windows` et `read_windows` servent aussi à `kit <détecteur> upstream-bench` et `kit <détecteur> detector-bench`, `window_features` aux portes en amont (`signal_processing.gate_values`) et au détecteur `band_contrast` ; notebook `03_traitement_du_signal.ipynb` (le 02, `02_negatifs_apparies.ipynb`, est supprimé au n° 231). Tests : [`tests/heads/test_baselines.py`](../../tests/heads/test_baselines.py) ; la commande est lancée dans `tests/interfaces/test_cli_pipeline.py`.

#### `run_baselines(con, cfg, raw_root, channels=(TRACK,), progress_every=200, target=None)` — [baselines.py:403](baselines.py#L403)

- Quand : c'est le cœur de `kit <détecteur> baselines`, seul appelant ([`cli.baselines`](../cli.py#L1764)). La commande passe `paths.raw` et les canaux de `--channels`, sinon `TRACK` : la piste de chaque enregistrement, celle de l'encodage (`with_tracks`, F60 et S60 de l'audit de portabilité), rangée sous le nom `baseline/<nom>/c<audio.channel>` (« c0 » pour Blanci, comme avant).
- Reçoit : la connexion, la configuration, la racine de l'audio, les canaux à comparer. Renvoie : `(tableau des métriques par baseline, canal et niveau ; scores par fenêtre)`.
- Fait : 1. dresse les fenêtres (`evaluation_windows`) et y met le `y` de la cible (`dataset.target_y`) ; s'il n'y a qu'une classe, `ValueError` « il faut des positifs et des négatifs pour évaluer les baselines » ; 2. lit chaque fenêtre (`read_windows`) et calcule ses descripteurs sur chaque canal (`window_features`), avec une ligne d'avancement toutes les `progress_every` fenêtres ; 3. fixe la largeur d'un template à deux durées de note : `max(3, round(2 × signal.note_max_s × 24 000 / 256))`, soit 19 trames (≈ 0,2 s) avec `note_max_s` = 0,103 ; 4. relit les folds communs (`dataset.folds_for`) et l'empreinte des labels (`oof.labels_fingerprint`) ; 5. pour chaque canal, prend les quatre scores fixes tels quels et calcule les deux scores de template hors-fold (`oof_template_scores`) ; 6. pour chaque baseline, range ses scores hors-fold (`oof.save_oof`) et calcule les métriques (`evaluation.evaluate.evaluate`) aux niveaux `window` et `recording`, sur les seules fenêtres au score fini, avec le nombre de micros ; une baseline sans aucun score fini (le contraste d'une cible dont la note couvre la bande générique 500–10 000 Hz de `default.yaml`, cible sans `signal.band_hz` : `contrast_bands` ne lui trouve aucune bande voisine) donne deux lignes à AP NaN, `n_mics` 0 et une colonne `note` (« pas de bande voisine (contrast_bands) », ou « aucun score fini »), et les autres baselines sont évaluées ; 7. trie par niveau puis par AP décroissante. Avant le correctif du lot 4, `evaluate` recevait des tableaux vides et arrêtait toute la commande (« need at least one array to concatenate ») ; aucune cible des huit détecteurs actuels n'était touchée (toutes ont leur bande).
- Lot 10 de l'audit de portabilité (21/12/2026) : largeur des templates par `template_width(signal, trames)` (F24) : deux notes si elles tiennent dans la fenêtre, sinon une, bornée à la fenêtre, et une `note` sur les lignes des templates (Kwata, note de 3,5 s : 656 trames demandées pour 282, AP NaN avant) ; Blanci : 19 trames, inchangé. Une baseline brève (`band_energy`, `band_contrast`) sous la part de positifs porte la note `BELOW_CHANCE` (S6), et `table.attrs` garde `note_max_s` et `window_s` pour le rapport. Le rapport de vraisemblance du plancher est `decision.min_likelihood_ratio` (S2).
- Détails qui ne se voient pas : les groupes des folds sont les `point` (site/micro). Un fichier absent ou illisible arrête la commande (pas de `try` autour de la lecture). Les scores des baselines fixes ne dépendent d'aucun apprentissage : le texte du rapport dit qu'ils sont « hors-fold par nature ».
- Pourquoi (docstring du fichier) : répondre au go/no-go de P0 : si aucun encodeur n'atteint AP ≥ 0,5 et rappel ≥ 0,8 à précision ≥ 0,1, le détecteur primaire sera « DSP + template matching ».

#### `evaluation_windows(con, cfg)` — [baselines.py:126](baselines.py#L126)

- Quand : appelée par `run_baselines`, par [`service.upstream_bench`](../service.py#L3668) quand aucun encodeur n'est donné, par [`detectors/base.read_evaluation_audio`](detectors/base.py#L40) (`kit <détecteur> detector-bench`), et par le notebook 03.
- Reçoit : la connexion et la configuration. Renvoie : un tableau de fenêtres : `window_id`, `recording_id`, `path`, `offset_s`, `dur_s`, `label`, `y`, `point`, `site` (docstring) ; plus de colonne `presumed` depuis le n° 231.
- Fait : 1. lit les enregistrements du jeu gelé (`frozen.frozen_recordings`) ; 2. prend les enregistrements du benchmark (`dataset.benchmark_recordings` : les annotés seuls) et retire les gelés ; 3. pose sur chacun la grille `grids.w3` (fenêtre de 3,0 s, pas de 1,5 s dans `config/default.yaml`), avec les identifiants de `core.db.window_id_for` ; 4. appelle `dataset.training_set` sur cette grille, jeu gelé exclu, avec le rayon des faux négatifs suspects (`dataset.gap_radius_of`) : aucune fenêtre non écoutée n'est ajoutée ; 5. ajoute la durée et le chemin du fichier.
- Pourquoi (docstring, DECISIONS n° 182 pour les intervalles) : ce sont les fenêtres des têtes, étiquetées par les labels de fenêtres et par les intervalles, jeu gelé exclu.

#### `read_windows(windows, raw_root, channels, renamed=None, known=None)` et `with_tracks(con, cfg, windows)` — [baselines.py:173](baselines.py#L173), [baselines.py:162](baselines.py#L162)

- Quand : appelée par `run_baselines`, [`service.window_gate_values`](../service.py#L3603) et [`detectors/base.read_evaluation_audio`](detectors/base.py#L40).
- Reçoit : un tableau de fenêtres avec `path`, `offset_s`, `dur_s` (et `track` pour lire `TRACK`), la racine de l'audio, les canaux voulus : 0, 1, 2…, « mean » (moyenne de toutes les pistes, `core/audio.pick_channel`, F60) ou `TRACK` (la piste de chaque fenêtre, colonne `track` que `with_tracks` ajoute d'après `embedding/channels.recording_tracks`). Renvoie : un itérateur de `(indice de ligne, {canal: forme d'onde}, fréquence d'échantillonnage)`.
- Fait : groupe les fenêtres par fichier, ouvre chaque fichier une seule fois (`soundfile.SoundFile`), se place au début de chaque fenêtre et ne lit que sa durée.
- Détails : un fichier mono donne son unique canal pour chaque canal demandé (docstring) ; une piste que le fichier n'a pas lève `core/audio.MissingTrack`. L'« indice de ligne » est l'étiquette d'index du tableau : les trois appelants remettent l'index à 0, 1, 2… avant l'appel et s'en servent comme d'une position. Une fenêtre qui dépasse la fin du fichier rend un signal plus court, sans silence ajouté. Les fichiers sont cherchés avant la première lecture par `core.locate.RecordingFinder` (dossiers de `renamed`, puis autres disques avec `known`, `locate.inventory_audio` ; les trois appelants donnent les deux : X50) ; s'il en manque, `ValueError` qui les compte et nomme le premier, dite sans trace par `baselines`, `upstream-bench` et `detector-bench` (code 2).

#### `window_features(wav, sr, signal_cfg)` et `WindowFeatures` — [baselines.py:267](baselines.py#L267)

- Quand : appelée par `run_baselines`, par [`signal_processing.gate_values`](signal_processing.py#L738) (valeurs des portes en amont), par [`BandContrastDetector.score`](detectors/__init__.py#L44) ; le notebook `02_negatifs_apparies.ipynb`, qui l'appelait aussi, est supprimé au n° 231.
- Reçoit : la forme d'onde mono d'une fenêtre, sa fréquence, les réglages du signal d'une cible (`labels.signal_of`). Renvoie : un `WindowFeatures` ([baselines.py:119](baselines.py#L119)) : `fixed`, les quatre scores fixes, et `spec_db`, le spectrogramme en dB sur la bande conservée de la cible (`contrast_bands` ; Blanci : 3 à 7 kHz), fréquences × temps, gardé pour les templates.
- Fait : 1. rééchantillonne à 24 kHz (`core.audio.resample`) et complète par des zéros un signal de moins de 512 échantillons ; 2. calcule un spectrogramme de puissance (`scipy.signal.spectrogram`, trames de 512 échantillons, pas de 256) ; 3. moyenne la puissance dans la bande de la note (`signal.band_hz`) et dans les bandes voisines de la cible (`contrast_bands` ; Blanci : 3,0–4,2 et 5,7–7,0 kHz) ; 4. lisse en dB sur la durée d'une note (`round(signal.note_max_s × 24 000 / 256)` trames, 10 avec 0,103 s) l'énergie en bande et le contraste bande ÷ voisines ; sans bande voisine, `band_contrast` vaut NaN ; 5. détecte les notes (`detect_onsets` avec les réglages `signal`) et compte les intervalles dans `signal.ioi_range_s` ; 6. rend `band_energy` et `band_contrast` (maximum moins médiane de la courbe lissée, dans la fenêtre), `notes` (nombre de notes) et `rhythm` (nombre d'intervalles dans la plage, plus le nombre de notes divisé par 100, pour départager) ; garde le spectrogramme sur la bande conservée de la cible.
- Pourquoi (docstring du fichier) : le contraste ne compte pas un son large bande (pluie, insecte, cri d'oiseau), qui « monte partout ».
- `_band_rows(freqs, band)` ([baselines.py:213](baselines.py#L213)) : les lignes du spectrogramme dont la fréquence est dans la bande, bornes comprises.

#### `contrast_bands(signal_cfg)` — [baselines.py:229](baselines.py#L229)

- Quand (lot 3-A2, correction) : par `window_features` (bandes voisines du contraste, spectrogramme conservé), `_target_bands` (spectrogramme d'un template), `run_baselines` (spectrogramme passé à `oof_template_scores`) et `signal_processing.upstream_from_cfg` (refus de la porte de contraste sans bande voisine).
- Reçoit : les réglages du signal d'une cible (`labels.signal_of`). Renvoie : `(bande du spectrogramme conservé, bandes voisines)`, en Hz, flottants ; les bandes voisines peuvent être vides.
- Fait : 1. refuse (`ValueError`) une note hors de 0–12 kHz (le spectrogramme est à 24 kHz) ; 2. bandes voisines : `flanks_hz` du bloc `signal` s'il est donné ; sinon, de part et d'autre de la note `[lo, hi]` de largeur `w`, un flanc de `[bord extérieur, lo − 200]` et un de `[hi + 200, bord extérieur]`, bords extérieurs `lo − w` et `hi + w` arrondis au kHz vers l'extérieur et coupés à 0 et 12 kHz ; un flanc qui garde moins de `w / 2` est retiré ; 3. spectrogramme : `spec_band_hz` s'il est donné (refusé s'il ne contient pas la note), sinon de la plus basse à la plus haute borne de la note et de ses flancs.
- Valeurs : Blanci (4 400–5 500 Hz) → 3 000–7 000 Hz, flancs 3 000–4 200 et 5 700–7 000 Hz, les constantes d'avant (`SPEC_BAND_HZ`, `FLANKS_HZ`, supprimées), identiques au bit près ; Surinamensis (4 450–5 450) → 3 000–4 250 et 5 650–7 000 ; Degranvillei → 2 000–3 150 et 4 100–5 000 ; Dewynteri → 2 000–3 050 et 4 000–5 000 ; Espedeus → 2 000–2 350 et 3 150–4 000 ; coup de feu (250–2 000) → 2 200–4 000 seul ; kwata (300–5 300) → 5 500–11 000 seul ; pluie (600–5 600) → 5 800–11 000 seul ; bande générique de `default.yaml` (500–10 000) → aucun flanc, contraste NaN.
- Pourquoi (commentaire de `FLANK_GAP_HZ`) : la règle est calée sur le seul cas mesuré, A. blanci, dont elle redonne les valeurs ; la garde de 200 Hz (≈ 4 cases de 47 Hz) dépasse le lobe principal de la fenêtre de Hann (± 2 cases). Limite : jamais vérifiée hors d'A. blanci ; un flanc peut tomber sur un autre son régulier du site, à régler par `flanks_hz`.
- Lot 7 de l'audit de portabilité (20/12/2026) (B39) : la fréquence de travail (`work_rate(signal_cfg)` = max(24 000, ⌈2,2 × borne haute / 1000⌉ × 1000) Hz, `WORK_FACTOR`) remplace les 24 kHz fixes dans `contrast_bands`, `window_features` (rééchantillonnage) et la largeur des templates de `run_baselines` ; elle n'est pas bornée par la f_e du fichier. Blanci (5,5 kHz) : 24 kHz, inchangé ; orthoptère à 14–18 kHz : 40 kHz (avant : « hors de 0–12000 Hz »). `write_baseline_report` dit « Spectrogramme commun à X Hz » (`table.attrs["work_hz"]`).

#### `FIXED`, `LEARNED`, `BASELINES`, `SR`, `NPERSEG`, `HOP`, `FLANK_GAP_HZ`, `SPAN_ROUND_HZ`, `MIN_FLANK_FRACTION` — [baselines.py:65](baselines.py#L65)

- `FIXED` = `band_energy`, `band_contrast`, `notes`, `rhythm` (rien n'est appris) ; `LEARNED` = `template_mean`, `template_max` (templates appris dans chaque fold) ; `BASELINES` = les six. `LEVEL` = `band_level`, niveau médian en bande de la fenêtre (dB, pleine échelle), hors de `BASELINES` : jugée seulement si l'hypothèse « note brève » ne tient pas sur le canal (AP d'une baseline de `BRIEF` sous la part de positifs, ou note d'au moins une demi-fenêtre), avec la note `LEVEL_NOTE`.
- `SR` = 24 000 Hz ([baselines.py:98](baselines.py#L98)), `NPERSEG` = 512 (21 ms, cases de 47 Hz), `HOP` = 256 (10,7 ms) ; `FLANK_GAP_HZ` = 200 Hz, `SPAN_ROUND_HZ` = 1 000 Hz, `MIN_FLANK_FRACTION` = 0,5 ([baselines.py:115](baselines.py#L115)) : la règle de `contrast_bands`. `SPEC_BAND_HZ` (3 000–7 000 Hz) et `FLANKS_HZ` (3 000–4 200 et 5 700–7 000 Hz), propres à A. blanci, sont supprimées depuis le lot 3-A2 : `contrast_bands` en redonne les valeurs pour Blanci.
- Pourquoi (commentaire) : un rééchantillonnage commun pour que les templates aient les mêmes cases de fréquence quel que soit l'enregistreur ; 24 kHz couvre jusqu'à 12 kHz, une cible plus haute est refusée par `contrast_bands`.

#### `oof_template_scores(specs, y, groups, width, n_splits=5, n_exemplars=30, seed=0, assignment=None, band=None, spec_band=None)` — [baselines.py:367](baselines.py#L367)

- Quand : appelée par `run_baselines`, une fois par canal, avec `head.n_splits`, `head.seed`, les folds communs, la bande de la cible et son spectrogramme conservé (`contrast_bands`) ; sans eux, ceux de la seule cible (`_target_bands`).
- Reçoit : les spectrogrammes des fenêtres, les labels, le micro de chaque fenêtre, la largeur du template (plus de drapeau `presumed` depuis le n° 231). Renvoie : `{"template_mean": scores, "template_max": scores}`, alignés sur les fenêtres.
- Fait, dans chaque fold (`evaluation.evaluate.grouped_folds`) : 1. prend les positifs annotés du côté entraînement ; 2. découpe dans chacun un template centré sur sa trame la plus forte (`note_patch`) et le centre-réduit ; 3. `template_mean` : corrélation des fenêtres testées avec la moyenne de ces templates ; 4. `template_max` : meilleure corrélation avec `n_exemplars` templates tirés au hasard sans remise (tous s'il y en a moins).
- Détails : un fold sans aucun template d'entraînement laisse ses fenêtres testées à `nan`. Le générateur aléatoire est créé une fois avant la boucle des folds.
- Pourquoi (docstring) : les templates sont appris sur les seuls positifs annotés du fold d'entraînement, jamais sur le micro tenu à l'écart.

#### `note_patch(spec_db, width, band=None, spec_band=None)` — [baselines.py:340](baselines.py#L340)

- Quand : appelée par `oof_template_scores`.
- Reçoit : le spectrogramme d'une fenêtre et une largeur en trames. Renvoie : un template aplati (fréquences × `width`), ou `None` si la fenêtre a moins de `width` trames.
- Fait : lisse le profil d'énergie dans la bande de la note, prend la trame la plus forte, et découpe `width` trames centrées dessus (sans sortir de la fenêtre).
- `_target_bands(band, spec_band=None)` ([baselines.py:329](baselines.py#L329)) : `(bande de la note, bande du spectrogramme)` en flottants ; à défaut, la bande de la seule cible (`default_signal` ; Blanci : 4 400–5 500 Hz, l'ancien défaut écrit en dur de `note_patch` et `oof_template_scores`) et le spectrogramme que `contrast_bands` en tire (Blanci : 3 000–7 000 Hz).
- `_band_profile(spec_db, band, spec_band)` ([baselines.py:316](baselines.py#L316)) : l'énergie moyenne par trame dans la bande de la note de la cible ; les fréquences des lignes sont reconstituées par un découpage régulier de `spec_band` (Blanci : 3 000 à 7 000 Hz). Avant la correction du lot 3-A2, ce découpage était toujours 3–7 kHz : pour une cible hors de cette plage (coup de feu), aucune ligne, profil NaN, template calé sur la trame 0 sans erreur.

#### `template_scores(specs, templates, width)` — [baselines.py:354](baselines.py#L354)

- Quand : appelée par `oof_template_scores`, deux fois par fold.
- Reçoit : des spectrogrammes, un ou plusieurs templates aplatis, la largeur. Renvoie : un score par fenêtre, `nan` si la fenêtre est plus courte que le template.
- Fait : fait glisser le template trame par trame sur la fenêtre ; à chaque position, centre-réduit le morceau et le template et calcule leur produit scalaire (corrélation normalisée, entre −1 et 1) ; garde le maximum sur les positions et sur les templates.
- `_znorm(patches)` ([baselines.py:323](baselines.py#L323)) : retire la moyenne de chaque template et le divise par sa norme.

#### `write_baseline_report(table, scores, reports_dir, stem="baselines")` — [baselines.py:602](baselines.py#L602)

Colonnes : `REPORT_COLUMNS`, dont les rappels et planchers de `benchmark.precisions` (`evaluation/benchmark.report_columns`), puis les notes de `report_notes` (unités tirées, planchers relevés, seuils oracle).

- Lot 10 de l'audit de portabilité (21/12/2026) (S6) : un paragraphe « Hypothèse « note brève » » dit que les baselines d'énergie supposent une note brève sur un fond plus calme (une cible continue, pluie, peut les mettre sous le hasard) ; une phrase de plus quand `note_max_s` dépasse la moitié de la fenêtre. Depuis la relecture du lot, ce paragraphe sort de `brief_note_lines(note_max, window, gates=False)`, que le rapport de `kit … upstream-bench` reprend avec `gates=True` (« les portes … peuvent arrêter les positifs ») ; rien sans durée de note.
- Restes des lots 9 et 10 de l'audit de portabilité (22/12/2026) (S6) : quand `band_level` est dans le tableau, un paragraphe dit que c'est un niveau absolu, qui dépend du gain de l'enregistreur. Pourquoi un niveau absolu et pas la médiane de l'enregistrement, que proposait l'audit : un clip tout de pluie n'a pas de fond. Mesuré sur Rain (200 positifs, 200 négatifs, une fenêtre par enregistrement, part 0,50) : 0,79 en absolu, 0,50 rapporté à l'enregistrement, 0,44 pour `band_energy` ; Kwata (43 et 60, part 0,42) : 0,60, 0,40 et 0,47. Pas de porte en amont : un seuil en dB ne passe pas d'un enregistreur à l'autre.
- Quand : appelée par [`cli.baselines`](../cli.py#L1764) juste après `run_baselines`, avec `paths.reports`.
- Écrit : `<stem>.csv` (tout le tableau), `<stem>_scores.csv` (un score par fenêtre, baseline et canal) et `<stem>.md` (le critère du go/no-go, puis un tableau par niveau avec les colonnes de `REPORT_COLUMNS`, [baselines.py:586](baselines.py#L586), présentes dans le tableau ; `note`, ajoutée au lot 4, n'apparaît donc que si une baseline est sans score fini, avec sa raison). Crée le dossier s'il manque. Renvoie : les trois chemins.

## `cluster.py` : la voie non supervisée

Regroupe des fenêtres par ressemblance de leurs embeddings, sans label, et dit ce que valent ces groupes. Ne lit et n'écrit rien lui-même : il reçoit des tableaux et rend des tableaux ; c'est `service.py` qui lit le stock et `cli.py` qui écrit les CSV. Utilisé par `kit <détecteur> cluster` ([`service.run_clustering`](../service.py#L2360)), `kit <détecteur> pca` ([`service.run_pca_curve`](../service.py#L2456)), `kit <détecteur> select --method cluster` et le poste d'annotation ([`selection.cluster_candidates`](../annotation/selection.py#L406)), `kit <détecteur> cluster-label` (`NOISE`). Tests : [`tests/heads/test_cluster.py`](../../tests/heads/test_cluster.py) ; les commandes `cluster` et `pca` sont lancées dans `tests/interfaces/test_cli_pipeline.py`.

#### `cluster_embeddings(X, n_components=50, min_cluster_size=15, min_samples=5, seed=0)` et `NOISE` — [cluster.py:32](cluster.py#L32)

- Quand : appelée par [`service.run_clustering`](../service.py#L2360) (modes `c0` et `c1`) et [`selection.cluster_candidates`](../annotation/selection.py#L406), tous deux avec les réglages de la section `cluster` (`pca_components` 50, `min_cluster_size` 15, `min_samples` 5, `seed` 0 dans `config/default.yaml`).
- Reçoit : les embeddings des fenêtres. Renvoie : le numéro de groupe de chaque fenêtre, −1 pour celles que HDBSCAN laisse hors de tout groupe.
- Fait : 1. ramène chaque embedding à la norme 1 (`embedding.index.l2_normalize`) ; 2. réduit par ACP à `n_components` dimensions (au plus la dimension de l'embedding et le nombre de fenêtres moins une) ; 3. lance HDBSCAN de scikit-learn sur le résultat.
- `NOISE` ([cluster.py:32](cluster.py#L32)) = −1, le « bruit » de HDBSCAN ; lu aussi par `selection.cluster_candidates` (aucun candidat tiré dans le bruit) et `selection.label_cluster` (refus d'étiqueter le bruit en bloc).

#### `cluster_table(labels, mics, y=None, flagged=None)` — [cluster.py:59](cluster.py#L59)

- Quand : appelée par [`service.run_clustering`](../service.py#L2360) (le tableau écrit dans `cluster_<mode>_<encodeur>.csv`) et par `c1_verdict`.
- Reçoit : le groupe et le micro de chaque fenêtre, et au besoin les labels 0/1 et un drapeau « enregistrement signalé ». Renvoie : un tableau, une ligne par groupe (le bruit −1 compris).
- Fait : pour chaque groupe : taille `n`, micro dominant et sa part, nombre de micros ; avec `y` : `n_pos`, `recall` (part des positifs de l'échantillon qui sont dans le groupe), `precision` (part de positifs dans le groupe), `enrichment` (`precision` ÷ part de positifs dans tout l'échantillon) ; avec `flagged` : `flagged_share`. Trié par `n_pos` décroissant s'il y a des labels, par taille sinon.

#### `c0_summary(labels, mics, sites=None)` — [cluster.py:101](cluster.py#L101)

- Quand : appelée par [`service.run_clustering`](../service.py#L2360) en mode `c0` (avec les sites) et par `c1_verdict` (sans).
- Renvoie : `n_windows`, `n_clusters` (hors bruit), `noise_share`, `ami_mic`, et `ami_site` s'il y a plus d'un site. Pas de docstring.
- `ami(labels, groups)` ([cluster.py:50](cluster.py#L50)) : information mutuelle ajustée (scikit-learn) entre les groupes trouvés et une partition connue (micros ou sites), bruit exclu ; `nan` s'il reste moins de deux fenêtres ou moins de deux groupes. Pourquoi (docstring du fichier) : une AMI élevée dit que l'embedding encode surtout le paysage sonore du point.

#### `c1_verdict(labels, y, mics, min_recall=0.5, min_enrichment=20.0, max_ami_mic=0.3, min_precision=0.5)` — [cluster.py:190](cluster.py#L190)

- Quand : appelée par [`service.run_clustering`](../service.py#L2360) en mode `c1`, avec `cluster.c1_min_recall`, `c1_min_enrichment` et `c1_max_ami_mic` (0,5 ; 20 ; 0,3 dans `config/default.yaml`) ; `min_precision` garde son défaut.
- Reçoit : les groupes, les labels, les micros, les trois seuils, et `min_precision` (0,5) qui sépare « indécidable » d'« échoué ». Renvoie : le résumé de `c0_summary` plus `best_cluster`, `best_recall`, `best_enrichment`, `best_precision`, `max_enrichment` (1 / part de positifs de l'échantillon, atteint par un groupe sans négatif), `passed`, `verdict` (« réussi », « échoué » ou « indécidable »).
- Fait : 1. dresse `cluster_table` et retire le bruit ; 2. choisit le groupe au meilleur rappel (puis au meilleur enrichissement) ; sans groupe ou sans positif dans un groupe, le rappel vaut 0 ; 3. C1 est réussi si le rappel et l'enrichissement atteignent leurs seuils et si l'AMI groupe/micro ne dépasse pas le sien (une AMI indéfinie ne fait pas échouer) ; 4. X2 du troisième tour de l'audit de portabilité : si le rappel et l'AMI passent mais que le seuil d'enrichissement dépasse `max_enrichment`, le verdict est « indécidable » et non « échoué » (`passed` reste faux) : à plus de 5 % de positifs dans l'échantillon (Rain, Kwata, Gunshot, Blanci depuis le n° 231), un groupe parfait ne pouvait pas atteindre 20 ; mais seulement si le groupe est enrichi malgré tout, précision (= enrichissement / maximum) d'au moins `min_precision` : un groupe qui mêle les positifs à presque tous les négatifs (un seul paysage sonore, précision ≈ part de positifs) reste « échoué » (relecture du lot N-tetes) ; `kit <détecteur> cluster --mode c1` affiche le maximum et la précision du groupe.
- Pourquoi (docstring du fichier) : un signal bref (chez A. blanci, la note occupe 2–3 % d'une fenêtre) laisse les groupes ressembler d'abord à des paysages sonores ; les seuils sont ceux du §5 bis de la feuille de route, « (jugement) ».

#### `variance_partition(X, sites, mics)` — [cluster.py:116](cluster.py#L116)

- Quand : appelée par [`service.run_clustering`](../service.py#L2360) en mode `c0` seulement ; `cli.cluster` affiche alors la ligne « variance des embeddings ».
- Reçoit : les embeddings, le site et le point (site/micro) de chaque fenêtre. Renvoie : `share_site`, `share_mic`, `share_within` (les trois font 1), `n_sites`, `n_mics`.
- Fait : ramène les embeddings à la norme 1, puis décompose la somme des carrés des écarts à la moyenne générale : écart des moyennes de site à la moyenne générale (site), écart des moyennes de micro à celle de leur site (micro dans son site), le reste (dans un micro : heure, météo, chant, bruit).
- Détail : si la variance totale est nulle, les trois parts valent `nan` et les deux comptes ne sont pas rendus.
- Pourquoi (docstring) : question de Léonard du 27/09 : les micros d'un même site diffèrent-ils autant que deux sites ?

#### `pca_information_curve(X, mics=None)` — [cluster.py:147](cluster.py#L147)

- Quand : appelée par [`service.run_pca_curve`](../service.py#L2456) (`kit <détecteur> pca`).
- Reçoit : les embeddings et, au besoin, le micro de chaque fenêtre. Renvoie : un tableau, une ligne par nombre de composantes k de 1 à la dimension : `components`, `lost_raw` (% de variance perdue en ne gardant que les k premières composantes) et, avec `mics`, `lost_centred` (la même chose après avoir retiré à chaque fenêtre la moyenne de son micro) ; `attrs["mic_share"]` donne la part de la variance brute que ce centrage retire.
- Fait : pour chaque version (brute, centrée par micro), centre les colonnes, calcule les valeurs propres de la matrice des produits croisés, et cumule. Chaque courbe est en % de sa propre variance totale.
- Détail : ici les embeddings ne sont pas ramenés à la norme 1, à la différence de `cluster_embeddings` et de `variance_partition`.
- Pourquoi (docstring) : dire ce que jette l'ACP de R18 et du clustering ; la variance n'est pas l'information utile, une direction de faible variance peut porter le chant.
- `lost(A, name)` ([cluster.py:164](cluster.py#L164)), fonction interne : la courbe d'une matrice ; rend des zéros si la variance totale est nulle.

#### `components_for(curve, column, kept)` — [cluster.py:184](cluster.py#L184)

- Quand : appelée par [`service.run_pca_curve`](../service.py#L2456), pour chaque part de variance de `PCA_KEPT` (80, 90, 95, 99 %).
- Renvoie : le plus petit nombre de composantes qui garde au moins `kept` % de la variance ; le nombre total si aucune ligne n'y suffit.

## `finetune.py` : emplacement réservé

Un emplacement, pas du code qui tourne : la docstring décrit ce que devra faire l'adaptation de l'encodeur lui-même (fine-tuning complet ou LoRA) et dit en toutes lettres « EN ATTENTE — emplacement gardé pour plus tard, volontairement non branché ; ne pas signaler comme code mort à l'audit ». Ne lit et n'écrit rien. Aucune commande ne l'appelle. Test : un test de [`tests/heads/test_baselines.py`](../../tests/heads/test_baselines.py) vérifie que l'emplacement répond « pas encore programmé ».

#### `finetune_encoder(con, cfg, encoder, method="lora", fold=None)` — [finetune.py:52](finetune.py#L52)

- Quand : aucun appelant hors tests.
- Fait : refuse une méthode hors de `METHODS` (`ValueError` « méthode inconnue »), puis lève toujours `NotImplementedError` avec le texte de `PLANNED`. Les paramètres `con`, `cfg`, `encoder` et `fold` ne sont pas lus.
- Pourquoi (docstring du fichier, DECISIONS n° 97, 121, 123) : le contrat prévu est de rendre un encodeur exporté en paquet ONNX sous un nouveau nom (`<encodeur>-ft<version>`), qui se brancherait partout comme les autres ; un encodeur adapté sur tous les labels ne peut pas être jugé sur ces mêmes labels, d'où l'adaptation fold par fold (`finetune.per_fold`) ou le jugement sur le jeu gelé et de nouveaux sites. Les réglages sont réservés dans la section `finetune` de la configuration.
- `PLANNED` ([finetune.py:48](finetune.py#L48)) : le message de l'erreur ; `METHODS` ([finetune.py:49](finetune.py#L49)) = `lora`, `full`.

## `__init__.py`

Une docstring qui présente le dossier (« Étape 3 — les têtes de détection : embedding (ou signal) → score ») et liste ses modules en deux groupes, sur embeddings et sans encodeur. Aucun code, aucun import : on écrit toujours `from kit.heads.cluster import …`. Les treize entrées de la liste correspondent aux fichiers et sous-dossiers présents dans `kit/heads/`.

## Écarts relevés

Signalés, pas corrigés.

1. **Docstrings de `head.py` en retard sur la liste des têtes.** La docstring du fichier et celle de `oof_scores` énumèrent les têtes sans `dann`, `multiclass`, `proto_probe` ni `loss:<nom>`, que `METHODS` et `fit_and_score` connaissent. La docstring de `select_C` ne cite comme ajustement que `fit_logistic` et `fit_logistic_to_prototype`, alors que les têtes `loss:<nom>` y passent aussi. Relevé en passant : le tableau en tête de `evaluation/head_benchmark.py` omet lui aussi `dann`, `multiclass` et `proto_probe`.
2. **Corrigé au lot 2-D (registre).** **`proto_probe` n'était pas dans `TRAINED_METHODS`.** Le commentaire de `TRAINED_METHODS` décrit les « têtes entraînées sans C mais dont l'échelle dépend de l'entraînement du fold (recalibrées) ». `proto_probe` est entraînée dans chaque fold, sans C, mais n'y figure pas : avec `fold_calibration: platt`, `calibrated_fold_scores` la traite comme une tête par similarité et ne la recalibre pas. Oubli ou choix : le code ne le dit pas.
3. **`calibrated_fold_scores` et la tête `multiclass`.** La docstring dit que « le C du fold est choisi une fois ». Pour `multiclass`, `choose_C` rend `None` (la tête n'est pas dans `FITTERS`) : son C est rechoisi par `_choose_multiclass_C` à chaque appel de `fit_and_score`, donc aussi dans chaque fold interne. La docstring liste les réglages rechoisis dans les folds internes (époques, weight decay, σ) sans citer ce C.
4. **`train_head` n'utilise pas `head.n_splits`.** Elle appelle `select_C` sans `n_splits`, donc avec 5 folds internes, alors que dans la même `train_and_register`, `oof_scores` reçoit `head_cfg["n_splits"]`. Sans effet aujourd'hui (`config/default.yaml` : `n_splits: 5`, et aucun autre YAML présent ne le change) ; différent si la configuration passe à `lomo` ou à une autre valeur.
5. **« Seul type accepté en entrée de la fusion ».** La docstring de `OOFScores` le dit. Le contrôle de type n'existe que dans `fusion._check`, appelée par `fit_fusion` et `fusion_oof` ; `fusion_oof` n'a pas d'appelant dans `kit/` hors de son fichier. La fusion utilisée par `stacking._fused` (`fusion_model_oof`) reçoit une matrice numpy, sans contrôle de type.
6. **Méthodes sans appelant hors tests.** `Head.predict_proba`, `MulticlassHead.proba` et `GatedHead.gates` ne sont appelées que par les tests. La branche `logistic` de `losses.loss_and_grad` aussi.
7. **Fonction privée importée ailleurs.** `combination/stacking.py` importe `_choose_C` de `head.py`.
8. **Paramètres sans effet.** `patience` de `fit_proto_probe` (aucune validation n'est passée à `optimise`) ; `seed` de `fit_logistic_to_prototype` (jamais lu) ; `glmm_grid` de `fit_loss` (accepté, ignoré, dit par son commentaire).
9. **Valeurs par défaut différentes pour `monitor`.** `fit_gated` : `"loss"` ; `fit_with_options` et `regularization.R42` dans `config/default.yaml` : `"ap"`. Sans effet par le benchmark : `fit_with_options` passe toujours `monitor` à `fit_gated`.
10. **`gated.py` : docstring et commentaires ne donnent pas les mêmes formes.** La docstring du fichier écrit « A (r × d) et B (d × r) » ; les commentaires de `GatedHead` écrivent `down` « A : (d, r) » et `up` « B : (r, d) », ce que fait le code (`x @ down @ up`). Même calcul, convention transposée.
11. **`token_grid` et `notes.md`.** La docstring de `pooling.py` renvoie à `encoders.models.<nom>.token_grid` et à `notes.md`. Aucun des YAML présents (`config/default.yaml`, `config/local.example.yaml`, les `detecteur.yaml` et `local.yaml` des détecteurs de ce poste, `anuraset/anuraset.yaml`) ne contient `token_grid`, et aucun fichier `notes.md` n'existe dans le dossier du projet : l'appel à `as_grid` dans `load_tokens` n'est déclenché par aucune configuration présente. Les encodeurs du projet rendent déjà leurs jetons en grille (`BacpipeEncoder._model_tokens`, les jetons spatiaux de perch_v2, `AvexEncoder._grid`).
12. **Corrigé au lot 2-D : `ValueError` explicite.** **`dann` sans régularisateur.** `fit_and_score("dann", …)` sans `regularizer` échoue sur un `AttributeError` de Python, là où `multiclass` lève un message explicite.
13. **Tests de `pooling.py` rangés ailleurs.** Pas de `tests/heads/test_pooling.py` : les tests sont dans `tests/evaluation/test_head_benchmark.py` et `tests/heads/test_regularization.py`. De même, `exemplar_scores`, `medoid_scores` et `cascade_scores` sont testées dans `tests/evaluation/test_head_benchmark.py`, pas dans `test_head.py`.
14. **En partie corrigé au lot 2-D : `GatedHead` se sauvegarde, et `kit <détecteur> train` sert toute tête déployable du registre (`registre.deployable_methods`) ; `ProtoProbeHead`, `MulticlassHead` et `DannHead` restent sans sauvegarde (non déployables).** **Têtes torch sans sauvegarde.** `GatedHead`, `ProtoProbeHead` et `MulticlassHead` n'ont ni `save` ni `load` : seule la tête logistique (`Head`) peut être enregistrée par `kit <détecteur> train`. Conforme au commentaire de `config/default.yaml` (« train, benchmark et fusion gardent la logistique L2 tant que rien n'est retenu »), signalé pour mémoire.
15. **`compute_onsets` ne cherchait pas l'audio comme `embed`** : réglé le 22/12/2026 (X50). `compute_onsets` et `baselines.read_windows`, donc aussi `kit <détecteur> baselines`, `upstream-bench` et `detector-bench`, passent par `core/locate.RecordingFinder`, comme l'encodage.
16. **Corrigé (S60 de l'audit de portabilité).** **Canal des débuts de notes.** `compute_onsets` lisait toujours `audio.channel`, même quand l'encodage lisait une autre piste. `cli.onsets` lui passe maintenant la piste de chaque enregistrement, celle de l'encodage (`tracks`, `embedding/channels.recording_tracks`), et des débuts de notes rangés sur une autre piste sont recalculés.
17. **Table `onsets` : les réglages `signal` ne sont pas suivis.** Il y a une ligne par enregistrement et par cible ; `compute_onsets` saute celles qui existent sur la bonne piste (écart 16), sans regarder les réglages `signal`, qui ne sont pas rangés. Changer `signal.onset_k_mad`, `band_hz` ou `note_dur_s` ne recalcule rien, et `cli.onsets` n'a pas d'option pour forcer : il faut effacer les lignes de la cible avant de relancer. À côté, `embed.stock_identity` range bien les réglages `signal` d'un stock à portes (`gate_signal`), mais les débuts de notes relus de la table peuvent dater d'autres réglages.
18. **Docstring de `detect_onsets`.** Elle dit « Sert au traitement du signal, jamais de filtre amont (bande saturée, §3) ». Les portes `notes` et `rhythm` (`GATES`, commentaire de la section « En amont ») arrêtent pourtant des fenêtres avant l'encodeur à partir de ces mêmes débuts de notes.
19. **Fonctions publiques sans appelant hors tests.** `signal_processing.signal_features`, `signal_processing.note_snr_db` (sa docstring dit « Sert à ventiler le rappel par RSB », aucun code ne le fait), `AttentiveHead.save` ; `AttentiveHead.attention` et `AttentiveHead.load` ne servent qu'au notebook 04 ; `finetune.finetune_encoder` (emplacement réservé, annoncé comme tel). `compute_onsets` n'a pas de test dans `tests/heads/` : elle n'est exercée que par la commande dans `tests/interfaces/test_cli_pipeline.py`.
20. **Deux fonctions `signal_features`.** `signal_processing.signal_features` (inutilisée) et `combination/stacking.signal_features` (celle de la fusion) portent le même nom et ne font pas la même chose.
21. **Docstring de `recording_persistence`.** Elle annonce quatre descripteurs (« fraction positive, plus longue série, isolées, étendue ») ; la fonction en rend six (`PERSISTENCE_COLUMNS` : aussi `n_positive` et `n_gaps`).
22. **Aucune tête attentive ni DANN n'est enregistrée.** La docstring d'`attentive.py` parle de « sauvegarde JSON + npz, sans pickle (§7) », mais aucune commande n'appelle `AttentiveHead.save` : `kit <détecteur> train` enregistre une tête logistique (`head.train_head`). `DannHead` n'a ni `save` ni `load`. Ces deux têtes n'existent que dans les benchmarks.
23. **Régularisations de l'attentive : trois listes.** Le tableau de la docstring d'`attentive.py` va de R40 à R47 ; la docstring de `fit_attentive` ajoute R59 et R64 ; `regularization/names.py` (`TORCH_REGULARIZATIONS`) accepte R40, R41, R42, R43, R45, R46, R47, R59, R64 ; le commentaire de `config/default.yaml` (ligne 369) cite « attentive (R40–R42, R45–R47, R59) », sans R43 ni R64.
24. **Baselines « jugées exactement comme les encodeurs ».** La docstring de `baselines.py` le dit (« mêmes métriques »). `run_baselines` appelle `evaluate` sans `clusters` ni `folds` ([baselines.py:501](baselines.py#L501)), alors que `evaluation/benchmark.probe_table` passe `clusters` (le micro) et `folds` pour les encodeurs : l'intervalle de l'AP des baselines est tiré par enregistrement et non par micro (celui de `detector-bench` l'est par micro depuis le lot N-bancs : pour un même détecteur, `band_contrast` par exemple, les deux intervalles ne se comparent pas), il n'y a pas d'`ap_fold_mean`, le rappel à précision plancher n'est pas jugé avec un seuil pris sur les autres folds, et les scores ne sont pas recalibrés par fold. La grille des baselines est toujours `w3` (3 s), alors que les têtes sont jugées sur les fenêtres du stock de leur encodeur (5 s pour perch_v2) : « mêmes fenêtres » ne vaut que face à un stock en fenêtres de 3 s.
25. **Bandes d'A. blanci écrites en dur pour les templates (corrigé, lot 3-A2).** Le défaut 4 400–5 500 Hz de `note_patch` et `oof_template_scores` est devenu la bande de la cible (`_target_bands`). Les constantes `SPEC_BAND_HZ` (3 000–7 000 Hz) et `FLANKS_HZ` (3 000–4 200 et 5 700–7 000 Hz) ont fait place à `contrast_bands` ([baselines.py:229](baselines.py#L229)), qui les tire de la bande de chaque cible et les redonne au bit près pour Blanci. Avant, pour une cible hors de 3–7 kHz (coup de feu), `_band_profile` ([baselines.py:316](baselines.py#L316)) ne trouvait aucune ligne (template calé sur la trame 0, sans erreur) et le contraste, aussi celui de la porte amont `band_contrast` et du détecteur `band_contrast`, était pris contre les flancs d'A. blanci (pour la pluie, 600–5 600 Hz, un flanc était dans sa bande). Reste : les fréquences des lignes sont reconstituées par `np.linspace` sur la bande conservée, pas reprises du spectrogramme (écart de quelques dizaines de Hz au plus) ; la règle des flancs n'est vérifiée que sur A. blanci ; `BandContrastDetector.score` rend NaN pour une cible sans flanc (bande trop large).
26. **Canal par défaut des baselines.** Avec `audio.channel: mean`, `cli.baselines` prend le canal 0, alors que `service.window_gate_values` et `detectors/base.read_evaluation_audio` moyennent les canaux 0 et 1. Sans effet avec la configuration par défaut (`channel: 0`).
27. **`pca_information_curve` et l'ACP du clustering.** Sa docstring dit que le tableau montre ce que jette « l'ACP de R18 et du clustering ». `cluster_embeddings` normalise les embeddings à la norme 1 avant son ACP, la courbe ne le fait pas : elle ne décrit pas exactement l'ACP du clustering.
28. **`variance_partition` à variance nulle.** Elle rend alors trois `nan` sans `n_sites` ni `n_mics` ; `cli.cluster` lit `summary['n_sites']` dès que `share_site` est présent, et lèverait `KeyError`. Cas limite (tous les embeddings identiques).
29. **Drapeaux « signalés » du clustering.** La docstring de `cluster.py` parle de groupes dominés par un enregistrement signalé « (saturation, son étouffé) », et `service._qc_flagged` cherche les drapeaux `saturation`, `rain`, `muffled`. D'après la fiche de `core/` (écart 3) et un Grep sur `saturation` dans `kit/`, aucun code n'écrit de drapeau `saturation` : `flagged_share` ne reflète en pratique que le son étouffé.
30. **README, ligne « Traitement du signal ».** `README.md` (tableau des étapes) dit que l'étape « filtre la bande de chaque cible », « repère les fenêtres candidates et mesure le rythme du chant », commande `onsets`. `kit <détecteur> onsets` ne fait que calculer et ranger les débuts de notes ; rien n'y repère de fenêtre candidate. Les portes qui arrêtent des fenêtres agissent dans `kit <détecteur> embed` et sont toutes coupées dans `config/default.yaml` (`enabled: false`, `position: [downstream]`) ; le passe-bande en amont d'A. blanci est réglé sur 3–7 kHz (`detecteurs/Blanci/detecteur.yaml`), plus large que la bande de la cible (4,4–5,5 kHz).
31. **Renvois à des paragraphes « § ».** Les docstrings renvoient à « §3 », « §4 », « §5 », « §5 bis », « §6 », « §7 », « §9 », « §13.7 » : ce ne sont pas des numéros de décision. Le titre « 5 bis. Voie non supervisée : clustering » se trouve dans `documentation/old/feuille-de-route-V4.md` (et V2, V3), un document rangé dans `old/` ; même constat que l'écart 7 de la fiche de `core/`.
32. **Relevé en passant, hors de ce dossier.** Corrigé pour le message d'erreur de `combination/stacking.build_level1` (`combination/stacking.py`, ligne 230) : il ne cite plus que `kit <détecteur> onsets` (avant, il disait aussi que `embed` calculait les débuts de notes ; `embed` ne les calcule que pour ses portes, sans les ranger). `service.window_gate_values` garde les valeurs d'énergie et de contraste dans `gate_values.parquet` par `window_id` seul, sans les réglages `signal` ni le canal.
