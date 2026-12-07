# `kit/` (racine) : le code fonction par fonction (partiel)

Fiche ouverte le 03/12/2026 au lot 3-A1 du template de détecteurs, mise à jour au lot 4 (corrections de la revue ; arbre de travail non committé). Elle décrit [`pipeline.py`](pipeline.py) et [`lanceur.py`](lanceur.py) en entier, et dans [`cli.py`](cli.py) les seules commandes et fonctions ajoutées ou changées par le template ; les autres commandes de `cli.py` et `service.py` sont décrites, quand elles le sont, dans la fiche du dossier dont elles appellent le code (`core/`, `inputs/`, `evaluation/`…). `__main__.py` (6 lignes) appelle `lanceur.main`. Pour savoir si elle est périmée : `git diff --stat -- kit/pipeline.py kit/lanceur.py kit/cli.py` après le commit du lot.

| Fichier | Lignes | Rôle |
|---|---|---|
| [`pipeline.py`](pipeline.py) | 1487 | la chaîne en un clic d'un détecteur : réglages, plan (`--dry-run`), cinq étapes, encodage en sous-processus relancé, journal |
| [`lanceur.py`](lanceur.py) | 138 | le point d'entrée de la commande `kit <détecteur> <commande>` (et de `python -m kit`) : détecteur lu en premier argument, choisi avant tout import |
| [`cli.py`](cli.py) | 2571 | les commandes `kit …` (Typer) ; ici, celles du template |

## La chaîne

Lecture : `a → b` veut dire « `a` appelle `b` » ; un point-virgule sépare les appels successifs d'une même fonction.

- **Les lanceurs** : chaque `detecteurs/<Nom>/<clic>.cmd` (Windows) ou `.command` (macOS) lance `uv run --project <dépôt> kit <dossier> <arguments>` (la commande `kit` est `lanceur.main`, qui pose le détecteur avant d'importer `cli.py`) ; les arguments sont ceux de `LAUNCHERS` (contrôlés par `tests/interfaces/test_pipeline.py`) : 1 `pipeline inventaire`, 2 `pipeline encodage tetes`, 3 `pipeline scores`, 4 `annotate`, 5 `pipeline visualisation`.
- **`kit <détecteur> pipeline [ÉTAPES…]`** : `cli.pipeline_command` → `run_pipeline` → `ordered_steps`, `pipeline_settings` (→ `_names`, `unknown_heads` → `evaluation/head_benchmark.expand_methods`) ; avec `--dry-run` : `plan` → `read_only_database`, `_unchecked`, `_plan_line` → `encoding_plan`, `plan_text` ; `embed_command`, `stock_of`, et rien d'autre. Sans : `_awake` → `keep_awake`, une fois pour toute la chaîne ; dans ce bloc, pour chaque étape, `STEP_FUNCTIONS[étape]` (qui pose `Chain.current` par `Chain.start`), puis `write_journal`.
- **Étape `inventaire`** : `step_inventaire` → `open_database(create=True)` ; `inputs/ingest.ingest_tree` (si `pipeline.ingest: auto`) ; `inputs/externes.import_external` (si `annotations_recues/` a des tables) ; `_import_received_answers` → `service.import_answers`, `annotation/workbench.register_imported` (si `annotations_recues/` a des fichiers de réponses du poste) ; `inputs/qc.check_recordings` ; `apply_clock_corrections`, `apply_metadata_flags` → `flags_text`, `survey_rule_lines` ; `apply_audio_flags` ; `apply_annotation_flags` → `annotated_text` ; `write_inventory_report` → `exploration/inventaire.inventory_report`.
- **Étape `encodage`** : `step_encodage` → `_subset` (si `encode: annotated`) ; `encoding_plan` → `stock_of`, `stock_recordings` ; `encode_with_retries` → `embed_command`, puis le lanceur de sous-processus (`run_subprocess` par défaut) → `python -m kit … embed`, chaque essai chronométré par `Chain.clock`.
- **Étape `tetes`** : `step_tetes` → `_usable_stock` ; `head_benchmark_report` → `evaluation/head_benchmark.run_head_benchmark` ; `best_head`, `ap_line` ; `train_heads` → `_announce_costs`, `service.train_and_register(methods=…)`, `explain`.
- **Étape `scores`** : `step_scores` → `encoding_plan`, `encode_with_retries` sur tout le corpus, quel que soit `pipeline.encode` (un encodeur dont le corpus reste incomplet n'est pas scoré) ; `_has_trained_head`, `train_heads` (têtes manquantes) ; `score_one` → `service.score_and_decide(method=…)`, `service.ranked_points`, `points_filename` ; `service.activity_curves(method=…)` (qui rend `stem`, `description` et `notes`), `results/activity.write_activity_report(notes=…)`.
- **Étape `visualisation`** : `step_visualisation` → `dashboard_dir` (emplacement seulement).
- **`kit <détecteur> heads`** : `cli.heads` → `head_benchmark_report` (même code que l'étape `tetes`).

## `pipeline.py` : la chaîne en un clic

Lit la section `pipeline` de la configuration du détecteur et enchaîne les étapes. Chaque étape rend un `StepResult` (réglages lus, résultats, échecs, durée), écrit au journal `<reports>/pipeline.md`. Une étape qui échoue rend le code de sortie 1 sans arrêter les suivantes. L'encodage passe par un sous-processus par encodeur, comme `scripts/encodage/encode_modele.ps1` : une fuite de mémoire ou un plantage natif du moteur n'emporte pas la chaîne, et la reprise d'`embed` (fichiers déjà encodés sautés) rend les relances sûres.

#### `STEPS`, `LAUNCHERS`, `INGEST_MODES`, `ENCODE_MODES` — [pipeline.py:70](pipeline.py#L70)

- `STEPS` : les cinq étapes dans l'ordre de la chaîne (`inventaire`, `encodage`, `tetes`, `scores`, `visualisation`).
- `LAUNCHERS` : les arguments de chaque lanceur (`1_inventaire_qc` … `5_visualiser`) ; le contrat que les lanceurs du lot 3-C doivent tenir, contrôlé par un test qui lit les `.cmd` et `.command` de `detecteurs/Blanci/`.
- `INGEST_MODES` (`auto`, `off`) et `ENCODE_MODES` (`all`, `annotated`) : les valeurs admises de `pipeline.ingest` et `pipeline.encode`.

#### `RETRY_PAUSE_S`, `RAPID_FAILURE_S`, `MAX_ATTEMPTS`, `COSTLY_HEADS`, `JOURNAL_NAME`, `DASHBOARD_DIR`, `NOTHING_ANNOTATED` — [pipeline.py:93](pipeline.py#L93)

- `RETRY_PAUSE_S = 30` : pause avant de relancer un encodeur sorti en erreur, le temps que la mémoire se libère ; celle de `encode_modele.ps1` (`Start-Sleep 30`), choisie à l'usage, jamais mesurée.
- `RAPID_FAILURE_S = 600` : un essai plus court est un échec « rapide », le seul qui compte pour abandonner (règle et seuil de `encode_modele.ps1`, jamais mesurés) ; un essai plus long remet le compte à zéro : un encodage de plusieurs jours peut planter ponctuellement (mémoire) après des heures de travail utile, que la reprise garde.
- `MAX_ATTEMPTS = 50` : plafond d'essais d'un encodeur, quelle que soit leur durée (le .ps1 n'en a pas ; une chaîne lancée d'un clic doit finir) ; 50 essais longs, c'est au moins 8 h de plantages espacés.
- `COSTLY_HEADS` : mlp et gradient_boosting, les deux têtes que `registre.describe_methods` dit chères (heures d'apprentissage sur un gros stock, mesure du lot 2-D) ; annoncées avant l'entraînement et dans le plan.
- `JOURNAL_NAME` (`pipeline.md`), `DASHBOARD_DIR` (`tableau-de-bord`) : noms sous `paths.reports`.
- `NOTHING_ANNOTATED` : le message quand `encode: annotated` ne trouve aucune fenêtre du benchmark (rien d'annoté) : annoter (lanceur 4) ou déposer des bases annotées, puis relancer le lanceur 1.

#### `pipeline_settings(cfg)` — [pipeline.py:107](pipeline.py#L107)

- Quand : au début de chaque étape, du plan et de `run_pipeline` (une erreur de réglage arrête la commande avant toute étape, code 2).
- Reçoit : la configuration. Renvoie : `ingest`, `encoders`, `encode`, `heads`, `score_heads`, `score_encoders` (vide : `encoders`), `retries` (défaut 2 : relances après des échecs rapides d'affilée, voir `encode_with_retries`).
- Détail : `off` sans guillemets est lu `False` par YAML, et compris comme `off` ; une valeur hors liste ou des relances négatives lèvent `ValueError` (`pipeline.<clé> : …`). Les listes passent par `_names` ; un encodeur de `encoders` ou `score_encoders` absent de `encoders.models`, une tête de `heads` inconnue du benchmark (`unknown_heads`), une tête de `score_heads` absente du registre lèvent aussi `ValueError` : avant le lot 4, `score_heads: lda` était découpé en `l`, `d`, `a`, trois têtes « non déployables » ignorées, et la chaîne finissait en code 0 sans rien scorer. Une tête connue mais non déployable dans `score_heads` reste dite et ignorée (`deployable_heads`).

#### `_names(section, key)`, `unknown_heads(heads)` — [pipeline.py:168](pipeline.py#L168), [pipeline.py:182](pipeline.py#L182)

- `_names` : les noms d'une clé de liste de `pipeline` : absente ou null → [] ; liste → ses éléments ; chaîne → découpée aux virgules, espaces retirés (comme `train --methods`) ; tout autre type → `ValueError`. Aussi pour `kit <détecteur> poids` sans `--encoder`.
- `unknown_heads` : les têtes de `pipeline.heads` que le benchmark ne connaît pas, groupes développés (`expand_methods`) : connue = une base du registre, `loss:<perte>` (`heads/losses.LOSSES`), `logistic:<pooling>` (`heads/pooling.POOLINGS`) ou une variante à k voisins (`heads/head.neighbor_options`), avec des suffixes `+R<n>` programmés pour elle (`regularization/names.validate`). Liste vide : rien n'est importé.

#### `ordered_steps(steps)` — [pipeline.py:216](pipeline.py#L216)

- Reçoit : les étapes demandées (ou rien : toutes). Renvoie : les étapes sans doublon, dans l'ordre de `STEPS` quel que soit l'ordre donné. Étape inconnue : `ValueError` qui liste les étapes.
- Pourquoi : `pipeline tetes encodage` ne doit pas entraîner avant d'encoder.

#### `deployable_heads(methods)` — [pipeline.py:229](pipeline.py#L229)

- Renvoie : (têtes déployables, sans doublon, dans l'ordre ; têtes refusées) d'après `heads/registre.deployable_methods`. Une tête refusée (ex. `dann`, benchmark seulement) est dite et ignorée, pas une erreur.

#### `StepResult` — [pipeline.py:244](pipeline.py#L244)

- Ce qu'une étape a lu (`settings`), fait (`results`) et raté (`failures`), et sa durée ; `ok` est vrai sans échec. La matière d'une entrée du journal.

#### `Chain` — [pipeline.py:259](pipeline.py#L259)

- Le contexte d'un passage : la configuration, l'affichage (`echo`), le lanceur de sous-processus (`runner`, défaut `run_subprocess`), le fichier de `--config` (repassé aux sous-processus), la mise en éveil (`awake`, défaut `keep_awake`, posée par `run_pipeline` pour toute la chaîne), la pause entre relances, l'horloge qui chronomètre un essai (`clock`, défaut `time.monotonic`) et l'étape en cours (`current`). Les tests remplacent `runner` (appel en processus), `awake`, `pause_s` et `clock`.
- `start(step)` : le `StepResult` neuf d'une étape, gardé dans `current` : si l'étape lève une erreur inattendue, `run_pipeline` écrit au journal ses réglages et résultats déjà obtenus (avant le lot 4, une entrée vide : les décisions déjà rangées en base n'y figuraient pas). `say` affiche et garde un résultat ; `fail` affiche `ÉCHEC : …` et garde l'échec.

#### `write_journal(cfg, result, when=None)`, `journal_path(cfg)` — [pipeline.py:293](pipeline.py#L293)

- Quand : après chaque étape (`run_pipeline`), jamais au `--dry-run`.
- Fait : ajoute à `<reports>/pipeline.md` (créé avec un titre au premier passage) `## AAAA-MM-JJ HH:MM — <détecteur> — <étape>`, une puce par réglage lu, par résultat, la durée, puis « Échecs : aucun » ou une puce « ÉCHEC : … » par échec. Renvoie le chemin.
- Pourquoi : garder la trace de ce qui a tourné et avec quels réglages, sans relire la console ; le plus récent en bas, comme un journal.

#### `open_database(cfg, create=False)`, `read_only_database(cfg)` — [pipeline.py:360](pipeline.py#L360)

- `open_database` : la base du détecteur (`paths.db`) en écriture, ou None si elle n'existe pas ; créée seulement si `create` (étape `inventaire`) et jamais pour Blanci, dont la base absente veut dire un disque non branché, pas un détecteur neuf.
- `read_only_database` ([pipeline.py:360](pipeline.py#L360)) : la base en lecture seule pour le plan, ou None si elle n'existe pas. Base fermée (pas de `<base>-wal` à côté) : ouverte `mode=ro&immutable=1`, SQLite n'y crée ni `-wal` ni `-shm` (en `mode=ro` seul, il les crée à côté d'une base en WAL et les laisse : le plan, qui promet de ne rien écrire, en laissait deux). Base ouverte par un écrivain (`-wal` présent, ex. un encodage en cours) : `exploration/explore.open_readonly` (`mode=ro`), qui lit les pages pas encore reportées. Limite : en `immutable`, un écrivain qui démarrerait pendant le plan n'est pas vu, les décomptes peuvent être faux ; rien n'est jamais écrit.

#### `stock_of(con, cfg, name)` — [pipeline.py:413](pipeline.py#L413)

- Quand : plan, étapes `encodage`, `tetes`, `scores`.
- Reçoit : le nom d'un encodeur de `encoders.models`. Renvoie : l'identifiant de son stock aux réglages de la configuration (`<nom>-<version>[@o<%>][+<portes>]`), lu dans la table `models` (ligne `encoder` qu'`embed` range au premier passage), la plus récente s'il y en a plusieurs ; None s'il n'a jamais été encodé.
- Pourquoi : connaître le stock sans instancier l'encodeur (`cli._stock_dir` le fait, mais charge les poids). Limite : les `transforms` propres au modèle (`encoders.models.<nom>.transforms`) ne sont pas suivies ; seuls le chevauchement et le traitement du signal en amont de la config le sont (`_stock_tags`, [pipeline.py:392](pipeline.py#L392)).

#### `stock_recordings(cfg, stock)` — [pipeline.py:438](pipeline.py#L438)

- Renvoie : les `recording_id` déjà dans le stock (colonne des fichiers Parquet, lecture seule) : ceux que la reprise d'`embed` sauterait.

#### `encoding_plan(con, cfg, name, subset)`, `plan_text(plan, subset)` — [pipeline.py:514](pipeline.py#L514)

- Renvoie : `stock`, `selected` (enregistrements gardés par les drapeaux qui écartent, et pour `subset` ceux du benchmark, `dataset.benchmark_subset`), `todo` (pas encore dans le stock), `hours` d'audio, `windows` estimées (fenêtre et pas du stock, sinon de la config) et `eta_h` (au débit cumulé du stock, `totals` de sa ligne `models` ; None pour un stock neuf).
- Limite : `embed` contrôle au passage les enregistrements pas encore contrôlés et peut en écarter : `todo` est un maximum.
- `plan_text` ([pipeline.py:514](pipeline.py#L514)) : la ligne affichée (« stock à jour » si rien à faire).

#### `embed_command(cfg, name, subset, config_file=None)` — [pipeline.py:533](pipeline.py#L533)

- Renvoie : `[sys.executable, -m, kit, <dossier>, (--config <fichier>), embed, --encoder <nom>, (--subset benchmark)]`. Le détecteur est le premier argument, par son dossier (le lanceur le pose avant tout import, les cibles en dépendent).

#### `run_subprocess(argv, log, echo)` — [pipeline.py:546](pipeline.py#L546)

- Fait : lance `argv` depuis la racine du dépôt (`PYTHONIOENCODING=utf-8`), affiche chaque ligne en direct et l'ajoute au journal de l'encodeur (`<reports>/pipeline/encodage_<nom>.log`), avec la commande en tête et le code de sortie à la fin. Renvoie le code de sortie (1 si le lancement est impossible).

#### `keep_awake()` — [pipeline.py:596](pipeline.py#L596)

- Gestionnaire de contexte : Windows, `SetThreadExecutionState(ES_CONTINUOUS | ES_SYSTEM_REQUIRED | ES_DISPLAY_REQUIRED)` (0x80000003) puis `ES_CONTINUOUS` à la fin ; macOS, `caffeinate -i -w <pid>` arrêté à la fin ; ailleurs, rien.
- Quand : une seule fois, par `run_pipeline`, autour de toutes les étapes (`_awake` : `Chain.awake` ou `keep_awake`). Sous Windows, l'état est celui du dernier appel du fil : un bloc imbriqué (l'encodage dans la chaîne, avant le lot 4) rendait la main au premier `finally`, et le benchmark et l'entraînement des têtes, des heures eux aussi, tournaient sans protection.
- Pourquoi : un encodage, un benchmark ou un entraînement de plusieurs heures ne doit pas être coupé par la veille. L'écran compte : le PC du stage n'a que la veille moderne (`powercfg /a` le 03/12/2026 : « Veille (Mode faible consommation S0) » seule, ni S1, ni S2, ni S3), où l'écran qui s'éteint endort la machine ; d'où les mêmes drapeaux qu'`encode_modele.ps1` (« système + écran, contre la veille moderne »). Limite : n'empêche pas une veille demandée (capot fermé, bouton).

#### `encode_with_retries(chain, result, name, subset)` — [pipeline.py:624](pipeline.py#L624)

- Fait : lance le sous-processus d'`embed_command`, chronomètre chaque essai (`Chain.clock`) et relance après `pause_s` tant qu'il sort en erreur ; renvoie vrai au premier code 0. Règle d'`encode_modele.ps1` : seuls comptent les échecs rapides d'affilée (moins de `RAPID_FAILURE_S`, 10 min) ; un essai plus long remet le compte à zéro. Abandon quand ce compte dépasse `pipeline.retries` (défaut 2, soit 3 échecs rapides comme le .ps1 ; 0 : aucune relance, même après un essai long) ou après `MAX_ATTEMPTS` essais. Échec final : `ÉCHEC : <nom> : encodage en échec après N essais, <raison> ; journal <log>`, et l'encodeur suivant est lancé quand même.
- Pourquoi : la reprise d'`embed` rend la relance sûre ; un plantage mémoire ponctuel au bout de plusieurs heures (corpus entier, clic 3) ne doit pas arrêter un encodage de plusieurs jours, une erreur qui revient tout de suite (config, poids, disque) si. Limite : le seuil de 10 min vient du .ps1, jamais mesuré.

#### `explain(error)` — [pipeline.py:680](pipeline.py#L680)

- Renvoie : le message d'une erreur attendue de l'apprentissage, complété d'une consigne : cible sans positif ou sans négatif (« annoter d'abord… lanceur 4 ») ; trop peu de micros pour la validation croisée groupée par micro (`head.n_splits`). Les autres messages passent tels quels. Jamais de trace.

#### `flags_text(flagged, cfg=None)`, `annotated_text(counts, cfg=None)`, `survey_rule_lines(con, cfg)` — [pipeline.py:723](pipeline.py#L723)

- Textes de `kit <détecteur> flag` et `ingest`, partagés avec l'étape `inventaire`. `flags_text` range chaque drapeau d'inventaire en « jamais encodés » ou « remarque » selon `qc.exclude` du détecteur : pour Blanci, le texte d'avant le template, au caractère près (test).
- `annotated_text` ([pipeline.py:714](pipeline.py#L714)) : le son étouffé n'est « jamais encodé » que si `muffled` écarte.
- `survey_rule_lines` ([pipeline.py:723](pipeline.py#L723)) : relevés aux dates déclarées, relevés à la règle de repli ; avec `qc.campaign_gap_days` vide, « pas de règle de repli », au lieu d'une ligne fausse (reste du lot 2).

#### `head_benchmark_report(con, cfg, encoder, methods=None, filters=None)`, `ap_line(row)`, `best_head(table)` — [pipeline.py:826](pipeline.py#L826)

- `head_benchmark_report` : le corps de `kit <détecteur> heads`, sorti de `cli.py` pour l'étape `tetes` : `run_head_benchmark`, puis `tetes_<stock>.csv`, `tetes_<stock>_comparaisons.csv` et `tetes_<stock>.md` sous `paths.reports` (noms inchangés). Renvoie (sortie du benchmark, rapport, lignes à afficher).
- `ap_line` ([pipeline.py:753](pipeline.py#L753)) : « AP x [bas ; haut] ; par fold … ; avant recalibration … ».
- `best_head` ([pipeline.py:826](pipeline.py#L826)) : la tête à la meilleure AP par enregistrement. Le journal la donne avec son intervalle et dit comment la déployer ; limite : l'écart entre têtes est souvent dans l'intervalle, la « meilleure » n'est pas une preuve (la sélection honnête R74 est affichée à côté).

#### `points_filename(encoder, version, target="", method="logistic", several=False)` — [pipeline.py:836](pipeline.py#L836)

- Nom des CSV de points : inchangé pour la logistique (`points_<stock>_<v>[_<cible>].csv`) ; une autre tête ajoute `_<méthode>` après le stock (`points_<stock>_lda_v1.csv`). La cible n'apparaît que pour un détecteur à plusieurs cibles.
- Les rapports d'activité prennent le nom rendu par `service.activity_curves` (`stem`, fait par `results/activity.activity_stem`, même règle : `activite_<stock>[_<méthode>]_<v>[_<cible>][_<jeu>]`) : `pipeline.py` n'en fabrique aucun.

#### `step_inventaire(chain)`, `_import_received_answers(…)`, `write_inventory_report(cfg)` — [pipeline.py:879](pipeline.py#L879), [pipeline.py:850](pipeline.py#L850)

- Clic 1. `pipeline.ingest: auto` : `ingest_tree` (chaque sous-dossier de `paths.raw` est un jeu) et CSV d'erreurs, doublons, conflits par jeu (`ingest_<type>_<jeu>.csv`, comme `kit <détecteur> ingest`) ; `off` (Blanci) : rien n'est inventorié, et c'est dit. Puis l'import des tables d'`annotations_recues/` (`externes.import_external`, idempotent), le contrôle audio des enregistrements pas encore contrôlés (comme `kit <détecteur> qc` ; `muffled` ne retient pas un fichier, il se rejuge), les drapeaux (comme `kit <détecteur> flag`) et le rapport `<reports>/inventaire.md` (`write_inventory_report`, [pipeline.py:1014](pipeline.py#L1014)).
- Fichiers de réponses du poste (`<nom>_reponses.json`) déposés dans `annotations_recues/` : importés après les tables (`_import_received_answers` → `service.import_answers`, comme `kit <détecteur> import-labels` : ajout seul, sans doublon), leurs annotateurs et étiquettes ajoutées inscrits dans le projet d'annotation du détecteur (`workbench.register_imported`). Avant le 07/12/2026, un `.json` déposé là était ignoré sans rien dire (`externes.TABLE_SUFFIXES` : `.txt`, `.tsv`, `.csv`). Le plan (`--dry-run`) compte ces fichiers. Vérifié par `test_the_inventory_imports_the_answers_files_of_the_station`.
- Base absente : créée pour un détecteur du template, jamais pour Blanci. Dossier audio absent ou base vide : échec avec la consigne.

#### `step_encodage(chain)` — [pipeline.py:995](pipeline.py#L995)

- Clic 2, première moitié. Pour chaque encodeur de `pipeline.encoders` : plan (`encoding_plan`), puis `encode_with_retries` s'il reste à encoder (la machine est tenue éveillée par `run_pipeline`, pour toute la chaîne). `encode: annotated` : seules les fenêtres du benchmark (`--subset benchmark`), et rien d'annoté arrête l'étape sur `NOTHING_ANNOTATED`.
- La base est fermée pendant les sous-processus (ils y écrivent).

#### `step_tetes(chain)`, `train_heads(chain, result, con, stock, methods)` — [pipeline.py:1061](pipeline.py#L1061)

- Clic 2, seconde moitié. Décision du lot : `pipeline.heads` = têtes COMPARÉES (benchmark, groupes `classiques` et `toutes` développés ; liste vide : celle de `kit <détecteur> heads`) ; `pipeline.score_heads` = têtes ENTRAÎNÉES et qui scorent. Pour chaque encodeur de `pipeline.encoders`, benchmark et meilleure tête ; puis, pour chaque encodeur de `pipeline.score_encoders`, `train_heads` ([pipeline.py:1061](pipeline.py#L1061)) : coût annoncé (`_announce_costs`, [pipeline.py:1043](pipeline.py#L1043) : `registre.describe_methods(head.n_splits)`, `lomo` compris, coût par micro positif ; une annonce qui échoue est dite, « coût non annoncé », et n'empêche jamais l'apprentissage), `service.train_and_register(methods=…)`, erreurs attendues expliquées.
- Pourquoi deux listes : comparer 26 têtes coûte un benchmark ; en déployer 26 coûterait 26 scores du corpus.
- Seuil (n° 229) : les réglages `decision.min_precision`, `decision.prevalence`, `decision.min_likelihood_ratio`, `decision.min_positives` du détecteur sont écrits dans le journal de l'étape ([pipeline.py:1146](pipeline.py#L1146)) ; chaque tête entraînée affiche son seuil en clair (`service.threshold_lines` : plancher effectif, prévalence lue, rappel et précision hors-fold avec intervalles, statut fiable, PROVISOIRE ou INATTEIGNABLE et ses raisons).

#### `step_scores(chain)`, `score_one(chain, result, con, stock, method)` — [pipeline.py:1238](pipeline.py#L1238)

- Clic 3. Encode d'abord ce qui manque au corpus entier, quel que soit `pipeline.encode` : tout le corpus après un clic 2 en `annotated`, le reste d'un encodage en échec ou interrompu en `all` (avant le lot 4, `all` sautait ce contrôle et scorait un stock partiel) ; un stock complet n'a rien à encoder (aucun sous-processus). Un encodeur dont cet encodage a échoué (relances épuisées) n'est pas scoré : échec « corpus incomplet », parce qu'un stock partiel donnerait des courbes d'activité biaisées (des mois entiers peuvent manquer) sans que le rapport le dise. Limite : `todo` compte les enregistrements retenus absents du stock ; un stock où ne manquent que des fichiers écartés au passage par `embed` passe pour complet. Puis, pour chaque encodeur de `score_encoders`, entraîne les têtes de `score_heads` qui manquent (`_has_trained_head`, [pipeline.py:1032](pipeline.py#L1032)) et, pour chacune, `score_one` ([pipeline.py:1238](pipeline.py#L1238)) : `score_and_decide(method=…)` (version « default » : l'adoptée, sinon la dernière), CSV des points (`points_filename`), courbes d'activité (`activity_curves(method=…)`, sans référence si `activity.reference` est vide) et leur rapport, nommé et titré par `activity_curves` (`stem`, `description`), avec ses `notes` : ce qui n'est pas jugé faute de référence.
- `score_one` : un fichier qui ne s'écrit pas (CSV de points ouvert dans Excel, verrouillé sous Windows ; dossier des rapports inaccessible : `OSError`) est un échec dit, « écriture impossible (…) : fichier ouvert ailleurs ? », pas une erreur qui arrête l'étape : les décisions sont déjà en base, l'activité, les têtes et les encodeurs suivants sont traités (avant le lot 4, l'erreur sortait de l'étape et plus aucun encodeur n'était scoré).

#### `step_visualisation(chain)`, `dashboard_dir(cfg)` — [pipeline.py:1313](pipeline.py#L1313)

- Clic 5 : un message « pas encore fait » avec l'emplacement prévu (`<reports>/tableau-de-bord`), code 0 (demande de Léonard : le tableau de bord du détecteur viendra plus tard).

#### `plan(cfg, steps=None)` — [pipeline.py:1351](pipeline.py#L1351)

- `--dry-run` : ce que chaque étape ferait, base ouverte en lecture seule, aucun sous-processus, aucun journal, aucun dossier créé : jeux à inventorier, tables reçues, contrôles et exclusions, enregistrements pas encore contrôlés (`_unchecked` : ceux que l'étape contrôlerait, avec ses exclusions) ; par encodeur, stock et enregistrements à encoder (`_plan_line` ; base absente : « décompte après 1_inventaire_qc », rien n'étant inventorié) et la commande du sous-processus ; têtes comparées et entraînées, têtes chères ; scores ; emplacement du tableau de bord.
- `[scores]` : pour chaque encodeur, « corpus entier d'abord » dans les deux modes de `pipeline.encode` : avec l'étape `encodage` dans le même plan et `encode: all`, ce que cette étape n'aura pas fini ; sinon la ligne de `_plan_line` sur tout le corpus.
- Rien n'est écrit, pas même les fichiers `-wal`/`-shm` de SQLite (`read_only_database`) ; le test « rien n'est écrit » les compte.

#### `_unchecked(con, cfg)`, `_plan_line(con, cfg, name, subset)` — [pipeline.py:1342](pipeline.py#L1342)

- `_unchecked` : nombre d'enregistrements que l'étape `inventaire` contrôlerait : ceux que `select_recordings` garde avec les exclusions de l'étape (`qc.excluding_flags` sans `muffled`), sans `indices` dans leurs drapeaux (comme `qc.check_recordings`). Avant, le plan comptait aussi les enregistrements écartés, que l'étape ne lit pas (Blanci : 172, un maximum).
- `_plan_line` : la ligne du plan d'un encodeur (`plan_text`) ; base absente : « base absente, décompte après 1_inventaire_qc », au lieu d'un « 0 enregistrements… stock à jour » faux pour un détecteur neuf.

#### `run_pipeline(cfg, steps=None, *, dry_run=False, echo=print, runner=None, config_file=None, awake=None, pause_s=RETRY_PAUSE_S)` — [pipeline.py:1438](pipeline.py#L1438)

- Quand : `kit <détecteur> pipeline` (`cli.pipeline_command`), donc les lanceurs 1, 2, 3 et 5.
- Fait : `ordered_steps`, `pipeline_settings` (erreur : `ValueError`, avant toute étape) ; `--dry-run` : `plan` affiché (pas de mise en éveil). Sinon, machine tenue éveillée une fois de la première étape à la dernière (`keep_awake`), chaque étape dans l'ordre ; une erreur inattendue d'une étape est dite (type et message, pas de trace), écrite au journal avec ce que l'étape avait déjà lu et fait (`Chain.current`), et les étapes suivantes tournent. Renvoie 0 si aucune n'a échoué, 1 sinon.

## `lanceur.py` : le point d'entrée de la commande `kit`

Forme de toute commande : `kit <détecteur> <commande> [options]`, le détecteur en premier (DECISIONS n° 224). Les cibles du détecteur sont lues à l'import de `inputs/labels.py`, que `cli.py` importe : le détecteur doit être choisi avant. `pyproject.toml` fait de `lanceur.main` la commande `kit` ; `__main__.py` la fait tourner pour `python -m kit`.

#### `main(argv=None)` — [lanceur.py:103](lanceur.py#L103)

- Reçoit : les arguments de la ligne de commande ; le premier est le détecteur (nom d'un dossier de `detecteurs/`, casse ignorée, ou chemin de dossier), le reste va à la CLI (`--config`, la commande et ses options).
- Fait : sans argument ou avec `--help` / `-h`, affiche `help_text` (code 2 sans argument, 0 pour l'aide). Sinon `check_first` ; `core/detecteurs.detector_dir` (détecteur introuvable, ou dossier au nom d'une commande : `_stop`) ; pose `KIT_DETECTEUR` au chemin absolu du dossier (un sous-processus lancé d'un autre dossier courant trouve le même détecteur) ; vérifie que ses cibles se lisent (import de `inputs/labels`) ; puis `_run_cli` ([lanceur.py:95](lanceur.py#L95)) sur le reste des arguments, avec pour nom de programme `kit <nom du dossier en minuscules>` (ou le chemin tapé, pour un dossier hors de `detecteurs/`) : l'aide dit « Usage: kit kwata qc [OPTIONS] ».
- Erreurs : premier argument refusé (`check_first`), détecteur introuvable ou au nom d'une commande, `cibles.yaml` absent ou illisible : `_stop`.

#### `check_first(argument)` — [lanceur.py:71](lanceur.py#L71)

- Refuse, par `_stop`, un premier argument qui n'est pas un détecteur : l'ancienne option `--detecteur` / `-d` (le message donne la forme nouvelle), `--config` placé avant le détecteur, toute autre option, un nom de commande (`kit qc` : « la commande qc demande un détecteur : kit <détecteur> qc », avec la liste des détecteurs), un argument vide (`kit "%DET%"` d'un lanceur sans dossier).

#### `help_text()` — [lanceur.py:44](lanceur.py#L44)

- Renvoie : l'aide de `kit` sans détecteur : la forme, des exemples, les détecteurs de `detecteurs/` (en minuscules) et les commandes (`core/detecteurs.COMMANDS`), sans importer la CLI.

#### `_stop(message)` — [lanceur.py:25](lanceur.py#L25)

- Écrit `Erreur : <message>` sur la sortie d'erreur (en UTF-8 : console Windows en cp1252) et sort en code 2, au lieu d'une trace Python.

## `cli.py` : les commandes du template

#### `pipeline_command(ctx, etapes=None, dry_run=False)` — [cli.py:198](cli.py#L198)

- C'est `kit <détecteur> [--config F] pipeline [ÉTAPES…] [--dry-run]` → `pipeline.run_pipeline`
, avec le fichier de `--config` repassé aux sous-processus. Code de sortie : celui de la chaîne ; 2 pour une étape inconnue ou un réglage invalide.

#### `inventory_command(ctx)` — [cli.py:238](cli.py#L238)

- `kit <détecteur> inventaire` : `pipeline.write_inventory_report` (base en lecture seule), affiche le rapport hors tableaux. Base absente : code 1, « inventorier d'abord ».

#### `import_annotations_command(ctx, dossier=None, annotateur="externe", partiel=False)` — [cli.py:259](cli.py#L259)

- `kit <détecteur> import-annotations [--dossier D] [--annotateur NOM] [--partiel]` : `externes.import_external(complete_files=not partiel)`, `format_import_report`, puis `qc.apply_annotation_flags`. Base absente : code 1 (`_annotation_db`) ; tables en erreur : code 1.
- `--partiel` : les tables ne relèvent pas tout ; un extrait par groupe d'intervalles, sans fond (sinon chaque fichier annoté l'est en entier et le reste est du fond).

#### `weights_command(ctx, encoder=None)` — [cli.py:297](cli.py#L297)

- `kit <détecteur> poids [--encoder a,b]` : instancie chaque encodeur de `pipeline.encoders` (lu par `pipeline._names` : une chaîne « a, b » est découpée aux virgules ; autre type : code 2) ou de `--encoder` comme `kit <détecteur> embed`, ce qui télécharge ses poids dans `core.config.weights_dir` s'ils manquent. Un encodeur en échec est dit et les suivants sont chargés ; code 1 s'il y en a un. À lancer avec un réseau avant un encodage sans réseau.

#### `_deployable()` — [cli.py:128](cli.py#L128)

- La liste de `registre.deployable_methods`, pour l'aide de `train --methods`.

#### `_echo_flags(flagged, cfg=None)`, `_echo_survey_rule(con, cfg)`, `_echo_annotated(counts, cfg=None)` — [cli.py:406](cli.py#L406)

- Affichent `pipeline.flags_text`, `survey_rule_lines` et `annotated_text` (textes partagés avec l'étape `inventaire`) ; `ingest` et `flag` passent la configuration du détecteur.

#### `qc_command(…, controles=None)` — [cli.py:411](cli.py#L411)

- `--controles silent,clock_off` remplace `qc.checks` pour ce passage, contrôlé par `qc.effective_checks` (contrôle inconnu : code 2) ; les contrôles du passage sont affichés.

#### `heads(…)`, `_ap_line(row)` — [cli.py:941](cli.py#L941)

- Corps déplacé dans `pipeline.head_benchmark_report` (mêmes rapports). L'aide décrit les groupes `classiques` (16 têtes) et `toutes` (26) et le nombre de tirages : `benchmark.n_boot` ≥ 2M/α au strict minimum pour M comparaisons corrigées par Holm (600 pour classiques, 1 000 pour toutes ; en dessous, la plus petite p-valeur que le bootstrap peut donner, 2/(n + 1), ne passe pas le seuil de Holm, et à ce minimum un seul tirage contraire fait perdre l'écart), ≈ 10 × 2M/α conseillé (6 000, 10 000).

#### `train(…, methods="logistic")` — [cli.py:1120](cli.py#L1120)

- `--methods logistic,lda,…` : têtes déployables entraînées sous une même version (`service.train_and_register(methods=…)`) ; une tête non déployable ou inconnue : code 2 avant tout calcul ; le coût annoncé de chaque tête (`registre.describe_methods(head.n_splits)` ; `lomo` : par micro positif) est affiché ; une annonce qui échoue est dite (« coût non annoncé ») et l'apprentissage suit.
- `--min-precision` : plancher du seuil pour ce passage ; défaut `decision.min_precision` du détecteur (n° 229 ; avant : `benchmark.precisions[0]`). Le seuil est choisi par `regularization/decision.choose_threshold` et affiché en clair (`service.threshold_lines`).

#### `fusion(…)`, `prevalence(…, encoder=None)` — [cli.py:1492](cli.py#L1492), [cli.py:2009](cli.py#L2009)

- `fusion` : le seuil de la fusion suit la règle de la tête (`choose_threshold`, n° 229) et s'affiche par `service.threshold_lines`.
- `prevalence --encoder <stock>` : compte les fenêtres sur la grille de cet encodeur (fenêtre et pas rangés par `embed`, `db.encoder_params`) au lieu de la grille w3 ; la grille est affichée. Une fenêtre de 5 s contient plus souvent la cible qu'une de 3 s : la valeur se reporte par encodeur dans `decision.prevalence` (`{perch_v2: …}`).

#### `score(…, method="logistic")` — [cli.py:1190](cli.py#L1190)

- `--method lda` : `service.score_and_decide(method=…)` ; `--head` reste la version. Points : `pipeline.points_filename` (nom inchangé pour la logistique). Une méthode refusée par le service : code 2.

#### `activity(…, method="logistic")` — [cli.py:1293](cli.py#L1293)

- `--method` passé à `service.activity_curves` ; rapport nommé et titré par ce qu'il rend (`stem`, `description` : ceux d'avant le template pour la logistique), avec ses `notes` (patrons non jugés faute de référence) ; verdict de chaque site par `results/activity.pattern_verdict` (« non jugé » sans référence).

#### `onsets(…)`, `candidates(…)` — [cli.py:2356](cli.py#L2356)

- Restes du lot 2 : `onsets` écarte selon `qc.excluding_flags` du détecteur ; `candidates --drapeau` passe la configuration à `flagged_candidates` ([cli.py:2410](cli.py#L2410)).

## Hors de ce dossier : `embedding/encoders/__init__.py` (exception du lot 3-A1)

Changement du lot 3-A1, reporté dans la fiche de ce dossier ([`embedding/encoders/FONCTIONS.md`](embedding/encoders/FONCTIONS.md)) au lot 4 ; gardé ici pour mémoire.

#### `get_encoder(name, cfg, upstream=None)`, `_get_encoder(name, cfg)` — [embedding/encoders/\_\_init\_\_.py:13](embedding/encoders/__init__.py#L13)

- Les poids (bacpipe sous `<poids>/bacpipe`, BirdNET 3.0, paquets ONNX sous `<poids>/encoder/<nom>`) sont cherchés sous `core.config.weights_dir(cfg)` : `paths.weights` s'il est donné (dossier partagé entre détecteurs), sinon `paths.models`, comme avant le template. Blanci n'a pas de `paths.weights` : mêmes chemins qu'avant (contrôlé par `verif_blanci_lot1.py`). `_get_encoder` est maintenant à la ligne [44](embedding/encoders/__init__.py#L44).
