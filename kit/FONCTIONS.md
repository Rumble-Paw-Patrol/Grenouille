# `kit/` (racine) : le code fonction par fonction (partiel)

Fiche ouverte le 03/12/2026 au lot 3-A1 du template de détecteurs, mise à jour au lot 4 (corrections de la revue ; arbre de travail non committé), puis le 07/12/2026 au n° 228 (plus aucun détecteur par défaut, `nouveau.py` ajouté ; numéros de ligne recalés). Elle décrit [`pipeline.py`](pipeline.py), [`lanceur.py`](lanceur.py) et [`nouveau.py`](nouveau.py) en entier, et dans [`cli.py`](cli.py) les seules commandes et fonctions ajoutées ou changées par le template ; les autres commandes de `cli.py` et `service.py` sont décrites, quand elles le sont, dans la fiche du dossier dont elles appellent le code (`core/`, `inputs/`, `evaluation/`…). `__main__.py` (6 lignes) appelle `lanceur.main`. Pour savoir si elle est périmée : `git diff --stat -- kit/pipeline.py kit/lanceur.py kit/nouveau.py kit/modele kit/cli.py` après le commit du lot. Après tout changement de code sous `kit/`, lancer `uv run python scripts/verification/liens_fonctions.py --corriger` avant le commit : les liens `fichier.py#L<n>` des fiches glissent avec le code, et le test qui les vérifie (`tests/interfaces/test_documentation.py`) tourne dans la suite rapide, pas dans les tests ciblés d'un dossier de `kit/`.

| Fichier | Lignes | Rôle |
|---|---|---|
| [`pipeline.py`](pipeline.py) | 2 104 | la chaîne en un clic d'un détecteur : réglages, plan (`--dry-run`), cinq étapes, encodage en sous-processus relancé, journal |
| [`lanceur.py`](lanceur.py) | 147 | le point d'entrée de la commande `kit <détecteur> <commande>` (et de `python -m kit`) : détecteur lu en premier argument, choisi avant tout import ; `kit <nom> nouveau` passé à `nouveau.py` |
| [`nouveau.py`](nouveau.py) | 565 | `kit <nom> nouveau` : crée le dossier `detecteurs/<Nom>/` d'un détecteur à partir de `kit/modele/` |
| [`modele/`](modele/) | 10 lanceurs, 4 textes | les fichiers que `nouveau.py` copie ou remplit : les dix lanceurs (les mêmes, octet pour octet, que dans chaque dossier de `detecteurs/`), `detecteur.yaml` et `README.md` (modèles `string.Template`), `audio/LISEZMOI.md`, `annotations_recues/LISEZMOI.md` |
| [`cli.py`](cli.py) | 4 304 | les commandes `kit …` (Typer) ; ici, celles du template |

## La chaîne

Lecture : `a → b` veut dire « `a` appelle `b` » ; un point-virgule sépare les appels successifs d'une même fonction.

- **Les lanceurs** : chaque `detecteurs/<Nom>/<clic>.cmd` (Windows) ou `.command` (macOS) lance `uv run --project <dépôt> kit <dossier> <arguments>` (la commande `kit` est `lanceur.main`, qui pose le détecteur avant d'importer `cli.py`) ; les arguments sont ceux de `LAUNCHERS` (contrôlés par `tests/interfaces/test_pipeline.py`) : 1 `pipeline inventaire`, 2 `pipeline encodage tetes`, 3 `pipeline scores`, 4 `annotate`, 5 `pipeline visualisation`. Leur original est dans `kit/modele/`, que `kit <nom> nouveau` copie (`tests/core/test_detecteurs_dossiers.py` vérifie que chaque dossier a les mêmes, octet pour octet).
- **`kit <nom> nouveau [--espece E [--code C]]… [--modele M]`** : `lanceur.main` → `check_first`, puis, avant toute recherche du dossier et sans importer la CLI, `nouveau.main` → `targets_from` → `code_from` ; `create` → `normalize_name` → `core/detecteurs.check_name` ; `core/detecteurs.detector_dir` (le modèle) ; `_fill` → `_targets_yaml` ou `_copied`, `_write_text`, `_readme` ; `_check` (sous-processus : import de `inputs/labels`, `core/config.load_config`) ; puis `model_warnings` (avec `--modele`).
- **`kit <détecteur> pipeline [ÉTAPES…]`** : `cli.pipeline_command` → `run_pipeline` → `ordered_steps`, `pipeline_settings` (→ `_names`, `unknown_heads` → `evaluation/head_benchmark.expand_methods`) ; avec `--dry-run` : `plan` → `read_only_database`, `_unchecked`, `_plan_line` → `encoding_plan`, `plan_text` ; `embed_command` → `shown_command`, `stock_of`, et rien d'autre. Sans : `_awake` → `keep_awake`, une fois pour toute la chaîne ; dans ce bloc, pour chaque étape, `STEP_FUNCTIONS[étape]` (qui pose `Chain.current` par `Chain.start`), puis `write_journal`.
- **Étape `inventaire`** : `step_inventaire` → `open_database(create=True)` → `_unplugged` → `core/detecteurs.inside` ; `inputs/ingest.ingest_tree` (si `pipeline.ingest: auto`) ; `inputs/externes.import_external` (si `annotations_recues/` a des tables) ; `_import_received_answers` → `service.import_answers`, `annotation/workbench.register_imported` (si `annotations_recues/` a des fichiers de réponses du poste) ; `inputs/qc.check_recordings` ; `apply_clock_corrections`, `apply_metadata_flags` → `flags_text`, `survey_rule_lines` ; `apply_audio_flags` ; `apply_annotation_flags` → `annotated_text` ; `write_inventory_report` → `exploration/inventaire.inventory_report`.
- **Étape `encodage`** : `step_encodage` → `_subset` (si `encode: annotated`) ; `listened_text` → `annotation/workbench.annotated_recordings` ; `encoding_plan` → `stock_of`, `stock_recordings`, `embedding/poids.window_of`, `rate_of`, `expected_rate`, `_beyond_band` → `embedding/encoders.encoder_upstream` ; `band_warnings` ; `embedding/poids.weights_text` ; `encode_with_retries` → `embed_command`, puis le lanceur de sous-processus (`run_subprocess` par défaut) → `python -m kit … embed`, chaque essai chronométré par `Chain.clock`.
- **Étape `tetes`** : `step_tetes` → `_usable_stock` ; `head_benchmark_report` → `evaluation/head_benchmark.run_head_benchmark` ; `best_head`, `ap_line` ; `train_heads` → `_announce_costs`, `service.train_and_register(methods=…)`, `explain`.
- **Étape `scores`** : `step_scores` → `encoding_plan`, `encode_with_retries` sur tout le corpus, quel que soit `pipeline.encode` (un encodeur dont le corpus reste incomplet n'est pas scoré) ; `_has_trained_head`, `train_heads` (têtes manquantes) ; `score_one` → `service.score_and_decide(method=…)`, `service.ranked_points`, `points_filename` ; `service.activity_curves(method=…)` (qui rend `stem`, `description` et `notes`), `results/activity.write_activity_report(notes=…)`.
- **Étape `visualisation`** : `step_visualisation` → `dashboard_lines` → `tableau/donnees.head_report_stocks` ; puis, demandée par son nom, `cli.pipeline_command` → `tableau/lancement.open_dashboard` (le tableau de bord : fiche [`tableau/FONCTIONS.md`](tableau/FONCTIONS.md)).
- **`kit <détecteur> heads`** : `cli.heads` → `head_benchmark_report` (même code que l'étape `tetes`).

## `pipeline.py` : la chaîne en un clic

Lit la section `pipeline` de la configuration du détecteur et enchaîne les étapes. Chaque étape rend un `StepResult` (réglages lus, résultats, échecs, durée), écrit au journal `<reports>/pipeline.md`. Une étape qui échoue rend le code de sortie 1 sans arrêter les suivantes. L'encodage passe par un sous-processus par encodeur, comme `scripts/encodage/encode_modele.ps1` : une fuite de mémoire ou un plantage natif du moteur n'emporte pas la chaîne, et la reprise d'`embed` (fichiers déjà encodés sautés) rend les relances sûres.

#### `STEPS`, `LAUNCHERS`, `INGEST_MODES`, `ENCODE_MODES` — [pipeline.py:73](pipeline.py#L73)

- `STEPS` : les cinq étapes dans l'ordre de la chaîne (`inventaire`, `encodage`, `tetes`, `scores`, `visualisation`).
- `LAUNCHERS` : les arguments de chaque lanceur (`1_inventaire_qc` … `5_visualiser`) ; le contrat que les lanceurs du lot 3-C doivent tenir, contrôlé par un test qui lit les `.cmd` et `.command` de `detecteurs/Blanci/`.
- `INGEST_MODES` (`auto`, `off`) et `ENCODE_MODES` (`all`, `annotated`) : les valeurs admises de `pipeline.ingest` et `pipeline.encode`.

#### `RETRY_PAUSE_S`, `RAPID_FAILURE_S`, `MAX_ATTEMPTS`, `COSTLY_HEADS`, `JOURNAL_NAME`, `NOTHING_ANNOTATED` — [pipeline.py:97](pipeline.py#L97)

- `RETRY_PAUSE_S = 30` : pause avant de relancer un encodeur sorti en erreur, le temps que la mémoire se libère ; celle de `encode_modele.ps1` (`Start-Sleep 30`), choisie à l'usage, jamais mesurée.
- `RAPID_FAILURE_S = 600` : un essai plus court est un échec « rapide », le seul qui compte pour abandonner (règle et seuil de `encode_modele.ps1`, jamais mesurés) ; un essai plus long remet le compte à zéro : un encodage de plusieurs jours peut planter ponctuellement (mémoire) après des heures de travail utile, que la reprise garde.
- `MAX_ATTEMPTS = 50` : plafond d'essais d'un encodeur, quelle que soit leur durée (le .ps1 n'en a pas ; une chaîne lancée d'un clic doit finir) ; 50 essais longs, c'est au moins 8 h de plantages espacés.
- `COSTLY_HEADS` : mlp et gradient_boosting, les deux têtes que `registre.describe_methods` dit chères (heures d'apprentissage sur un gros stock, mesure du lot 2-D) ; annoncées avant l'entraînement et dans le plan.
- `JOURNAL_NAME` (`pipeline.md`) : nom sous `paths.reports`. `DASHBOARD_DIR` (`tableau-de-bord`), emplacement prévu du tableau de bord, a disparu au n° 230 : le tableau n'écrit rien.
- `NOTHING_ANNOTATED` : le message quand `encode: annotated` ne trouve aucune fenêtre du benchmark (rien d'annoté) : annoter (page Annoter de l'application, ou lanceur 4) ou déposer des bases annotées, puis refaire l'inventaire (page Données et contrôles, ou lanceur 1). Le même texte sert à la chaîne et à la page Encodage de l'application.

#### `pipeline_settings(cfg)` — [pipeline.py:117](pipeline.py#L117)

- Quand : au début de chaque étape, du plan et de `run_pipeline` (une erreur de réglage arrête la commande avant toute étape, code 2).
- Reçoit : la configuration. Renvoie : `ingest`, `encoders`, `encode`, `heads`, `score_heads`, `score_encoders` (vide : `encoders`), `retries` (défaut 2 : relances après des échecs rapides d'affilée, voir `encode_with_retries`).
- Détail : `off` sans guillemets est lu `False` par YAML, et compris comme `off` ; une valeur hors liste ou des relances négatives lèvent `ValueError` (`pipeline.<clé> : …`). Les listes passent par `_names` ; un encodeur de `encoders` ou `score_encoders` absent de `encoders.models`, une tête de `heads` inconnue du benchmark (`unknown_heads`), une tête de `score_heads` absente du registre lèvent aussi `ValueError` : avant le lot 4, `score_heads: lda` était découpé en `l`, `d`, `a`, trois têtes « non déployables » ignorées, et la chaîne finissait en code 0 sans rien scorer. Une tête connue mais non déployable dans `score_heads` reste dite et ignorée (`deployable_heads`).
- Lot 11a de l'audit de portabilité (21/12/2026) : un paquet ONNX `<poids>/encoder/<nom>/manifest.json` est un encodeur connu (F10) ; une entrée sans backend ou à backend inconnu est refusée avec la liste des backends (`_check_backend`, F6).

#### `_names(section, key)`, `unknown_heads(heads)` — [pipeline.py:214](pipeline.py#L214), [pipeline.py:228](pipeline.py#L228)

- `_names` : les noms d'une clé de liste de `pipeline` : absente ou null → [] ; liste → ses éléments ; chaîne → découpée aux virgules, espaces retirés (comme `train --methods`) ; tout autre type → `ValueError`. Aussi pour `kit <détecteur> poids` sans `--encoder`.
- `unknown_heads` : les têtes de `pipeline.heads` que le benchmark ne connaît pas, groupes développés (`expand_methods`) : connue = une base du registre, `loss:<perte>` (`heads/losses.LOSSES`), `logistic:<pooling>` (`heads/pooling.POOLINGS`) ou une variante à k voisins (`heads/head.neighbor_options`), avec des suffixes `+R<n>` programmés pour elle (`regularization/names.validate`). Liste vide : rien n'est importé.

#### `ordered_steps(steps)` — [pipeline.py:262](pipeline.py#L262)

- Reçoit : les étapes demandées (ou rien : toutes). Renvoie : les étapes sans doublon, dans l'ordre de `STEPS` quel que soit l'ordre donné. Étape inconnue : `ValueError` qui liste les étapes.
- Pourquoi : `pipeline tetes encodage` ne doit pas entraîner avant d'encoder.

#### `deployable_heads(methods)` — [pipeline.py:275](pipeline.py#L275)

- Renvoie : (têtes déployables, sans doublon, dans l'ordre ; têtes refusées) d'après `heads/registre.deployable_methods`. Une tête refusée (ex. `dann`, benchmark seulement) est dite et ignorée, pas une erreur.

#### `StepResult` — [pipeline.py:290](pipeline.py#L290)

- Ce qu'une étape a lu (`settings`), fait (`results`) et raté (`failures`), et sa durée ; `ok` est vrai sans échec. `unmeasured` : les comparaisons finies sans note par enregistrement (`no_measure_text`) ; ce n'est pas un échec, mais la dernière ligne (`done`) dit « terminé, SANS NOTE PAR ENREGISTREMENT », suivi de « pour 1 comparaison sur 2 » si d'autres (`compared`) ont une note. `nothing_compared` : étape des têtes finie sans échec et sans rien comparer (« terminé, AUCUNE TÊTE COMPARÉE »). `unread` : enregistrements qu'un inventaire refait n'a pas relus (« terminé, 8 enregistrements PAS RELUS »). La matière d'une entrée du journal.

#### `Chain` — [pipeline.py:329](pipeline.py#L329)

- Le contexte d'un passage : la configuration, l'affichage (`echo`), le lanceur de sous-processus (`runner`, défaut `run_subprocess`), le fichier de `--config` (repassé aux sous-processus), la mise en éveil (`awake`, défaut `keep_awake`, posée par `run_pipeline` pour toute la chaîne), la pause entre relances, l'horloge qui chronomètre un essai (`clock`, défaut `time.monotonic`) et l'étape en cours (`current`). `reingest` : l'étape `inventaire` relit aussi les fichiers déjà inventoriés (équivalent de `ingest --force`, pour tous les jeux). Les tests remplacent `runner` (appel en processus), `awake`, `pause_s` et `clock`.
- `start(step)` : le `StepResult` neuf d'une étape, gardé dans `current` : si l'étape lève une erreur inattendue, `run_pipeline` écrit au journal ses réglages et résultats déjà obtenus (avant le lot 4, une entrée vide : les décisions déjà rangées en base n'y figuraient pas). `say` affiche et garde un résultat ; `fail` affiche `ÉCHEC : …` et garde l'échec.

#### `write_journal(cfg, result, when=None)`, `journal_path(cfg)` — [pipeline.py:369](pipeline.py#L369)

- Quand : après chaque étape (`run_pipeline`), jamais au `--dry-run`.
- Fait : ajoute à `<reports>/pipeline.md` (créé avec un titre au premier passage) `## AAAA-MM-JJ HH:MM — <détecteur> — <étape>`, une puce par réglage lu, par résultat, la durée, puis « Échecs : aucun » ou une puce « ÉCHEC : … » par échec. Renvoie le chemin.
- Pourquoi : garder la trace de ce qui a tourné et avec quels réglages, sans relire la console ; le plus récent en bas, comme un journal.

#### `open_database(cfg, create=False)`, `read_only_database(cfg)`, `_unplugged(cfg)`, `_missing_database(cfg)` — [pipeline.py:416](pipeline.py#L416)

- `open_database` : la base du détecteur (`paths.db`) en écriture, ou None si elle n'existe pas ; créée seulement si `create` (étape `inventaire`) et jamais sur un disque non branché (`_unplugged`). Limite (docstring) : une base hors du dossier du détecteur dont le dossier existe mais qui a été déplacée est recréée vide par l'inventaire.
- `_unplugged` ([pipeline.py:416](pipeline.py#L416)) : vrai si `paths.db` est hors du dossier du détecteur (`core/detecteurs.inside` : chemin déclaré dans son `local.yaml`, disque externe ou autre dossier) et que le dossier de la base n'existe pas : un disque non branché, pas un détecteur neuf. Même règle pour tous les détecteurs depuis le n° 228 ; avant, `_is_default` : jamais de base créée pour Blanci, toujours pour un autre. Sert aussi au message de `_missing_database` ([pipeline.py:468](pipeline.py#L468) : « base introuvable : … ; lancer d'abord 1_inventaire_qc », suivi de « ; disque de données branché ? » dans ce cas) et au plan (« absente : disque branché ? » au lieu de « absente : créée par l'inventaire »).
- `read_only_database` ([pipeline.py:442](pipeline.py#L442)) : la base en lecture seule pour le plan, ou None si elle n'existe pas. Base fermée (pas de `<base>-wal` à côté) : ouverte `mode=ro&immutable=1`, SQLite n'y crée ni `-wal` ni `-shm` (en `mode=ro` seul, il les crée à côté d'une base en WAL et les laisse : le plan, qui promet de ne rien écrire, en laissait deux). Base ouverte par un écrivain (`-wal` présent, ex. un encodage en cours) : `exploration/explore.open_readonly` (`mode=ro`), qui lit les pages pas encore reportées. Limite : en `immutable`, un écrivain qui démarrerait pendant le plan n'est pas vu, les décomptes peuvent être faux ; rien n'est jamais écrit.
- Lot 12b de l'audit de portabilité (21/12/2026) (B35) : `read_only_database` ouvre par `core/db.sqlite_uri` (lecteur réseau, partage UNC, « # » dans le chemin).

#### `stock_of(con, cfg, name)` — [pipeline.py:500](pipeline.py#L500)

- Quand : plan, étapes `encodage`, `tetes`, `scores`.
- Reçoit : le nom d'un encodeur de `encoders.models`. Renvoie : l'identifiant de son stock aux réglages de la configuration (`<nom>-<version>[@o<%>][+<portes>]`), lu dans la table `models` (ligne `encoder` qu'`embed` range au premier passage), la plus récente s'il y en a plusieurs ; None s'il n'a jamais été encodé.
- Pourquoi : connaître le stock sans instancier l'encodeur (`cli._stock_dir` le fait, mais charge les poids). Limite : les `transforms` propres au modèle (`encoders.models.<nom>.transforms`) ne sont pas suivies ; seuls le chevauchement et le traitement du signal en amont de la config le sont (`_stock_tags`, [pipeline.py:476](pipeline.py#L476)).
- Lot 11a de l'audit de portabilité (21/12/2026) (B8, S113) : le nom cherché est `encoders.stored_name` (nom de l'entrée, passe-bas compris).

#### `stock_recordings(cfg, stock)` — [pipeline.py:525](pipeline.py#L525)

- Renvoie : les `recording_id` déjà dans le stock (colonne des fichiers Parquet, lecture seule) : ceux que la reprise d'`embed` sauterait.

#### `encoding_plan(con, cfg, name, subset)`, `plan_text(plan, subset)`, `stale_tracks(con, cfg, stock)` — [pipeline.py:553](pipeline.py#L553), [pipeline.py:580](pipeline.py#L580)

- Renvoie : `stock`, `selected` (enregistrements gardés par les drapeaux qui écartent, et pour `subset` ceux du benchmark, `dataset.benchmark_subset`), `todo` (pas encore dans le stock), `hours` d'audio, `windows` estimées (fenêtre et pas du stock, sinon de la config) et `eta_h` (au débit cumulé du stock, `totals` de sa ligne `models` ; None pour un stock neuf). Stock neuf : fenêtre lue dans la config, sinon `embedding/poids.window_of` (Perch 2.0 et AudioProtoPNet 5 s, BirdNET 2.4 3 s ; avant, aucune fenêtre estimée sans `window_s` dans `encoders.models`), et `expected_h`, `expected` : durée au débit relevé ailleurs (`poids.expected_rate`, avec sa source), None s'il n'y en a pas (audit de portabilité, F1 : AudioProtoPNet par torch, 0,7 fenêtre/s, coûte des heures sans que le plan le dise).
- `stale` (S59 de l'audit de portabilité) : enregistrements du stock encodés sur une autre piste que celle que lirait `embed` aujourd'hui (`stale_tracks`, `embedding/channels.channel_plan` aux seuils `qc` du détecteur) ; `plan_text` ne dit plus « stock à jour » quand il y en a.
- `rate` et `beyond` (reprise du lot 7 de l'audit de portabilité) : f_e de l'encodeur (rangée avec son stock, sinon `poids.rate_of` : `sample_rate` de son entrée ou `poids.SAMPLE_RATE` ; None si inconnue), pour `band_warnings` ; enregistrements à encoder que le passe-bande en amont de l'encodeur (`transforms` de son entrée, `encoders.encoder_upstream`) écartera faute de f_e suffisante (`_beyond_band`, `Upstream.beyond`, B37), dits par `plan_text` (« dont n que le passe-bande en amont écartera »).
- Limite : `embed` contrôle au passage les enregistrements pas encore contrôlés et peut en écarter : `todo` est un maximum.
- `plan_text` ([pipeline.py:661](pipeline.py#L661)) : la ligne affichée (« stock à jour » si rien à faire) ; sans débit mesuré, « ≈ X au débit relevé ailleurs (… fenêtres/s, source), jamais mesuré sur cette machine ».
- Lot 11a de l'audit de portabilité (21/12/2026) (F9) : fenêtres comptées par `window_grid` sur les durées distinctes, fenêtre alignée sur la fin comprise (Gunshot, clips de 4 s sous BirdNET 3 s : 2 par clip au lieu de 1). `step_encodage` et le plan disent le dossier des poids (`weights_dir_text`, F3).

#### `embed_command(cfg, name, subset, config_file=None)` — [pipeline.py:692](pipeline.py#L692)

- Renvoie : `[sys.executable, -m, kit, <dossier>, (--config <fichier>), embed, --encoder <nom>, (--subset benchmark)]`. Le détecteur est le premier argument, par son dossier (le lanceur le pose avant tout import, les cibles en dépendent).
- Lot 7 de l'audit de portabilité (20/12/2026) : `kit … embed` dit aussi les enregistrements écartés par drapeau (`qc.excluded_counts`, S82), les cibles et positifs que l'encodeur entend mal (`pipeline.band_warnings(con, cfg, model.sample_rate)` : bande au-dessus de la moitié de la f_e de l'encodeur ; intervalles certains tracés sur des fichiers dont la moitié de la f_e, ou de celle de l'encodeur, est sous la borne haute de la bande ; S86), les fichiers écartés faute de passe-bande possible (B37), et le nombre de fenêtres pour la durée médiane des enregistrements à traiter (`_echo_grid(..., median=True)`, D18 ; avant : 120 s en dur).

#### `run_subprocess(argv, log, echo)` — [pipeline.py:782](pipeline.py#L782)

- Fait : lance `argv` depuis la racine du dépôt (`PYTHONIOENCODING=utf-8`), affiche chaque ligne en direct et l'ajoute au journal de l'encodeur (`<reports>/pipeline/encodage_<nom>.log`), avec la commande en tête et le code de sortie à la fin. Renvoie le code de sortie (1 si le lancement est impossible).

#### `keep_awake()` — [pipeline.py:832](pipeline.py#L832)

- Gestionnaire de contexte : Windows, `SetThreadExecutionState(ES_CONTINUOUS | ES_SYSTEM_REQUIRED | ES_DISPLAY_REQUIRED)` (0x80000003) puis `ES_CONTINUOUS` à la fin ; macOS, `caffeinate -i -w <pid>` arrêté à la fin ; ailleurs, rien.
- Quand : une seule fois, par `run_pipeline`, autour de toutes les étapes (`_awake` : `Chain.awake` ou `keep_awake`). Sous Windows, l'état est celui du dernier appel du fil : un bloc imbriqué (l'encodage dans la chaîne, avant le lot 4) rendait la main au premier `finally`, et le benchmark et l'entraînement des têtes, des heures eux aussi, tournaient sans protection.
- Pourquoi : un encodage, un benchmark ou un entraînement de plusieurs heures ne doit pas être coupé par la veille. L'écran compte : le PC du stage n'a que la veille moderne (`powercfg /a` le 03/12/2026 : « Veille (Mode faible consommation S0) » seule, ni S1, ni S2, ni S3), où l'écran qui s'éteint endort la machine ; d'où les mêmes drapeaux qu'`encode_modele.ps1` (« système + écran, contre la veille moderne »). Limite : n'empêche pas une veille demandée (capot fermé, bouton).
- Lot 12b de l'audit de portabilité (21/12/2026) (D21) : Linux, `systemd-inhibit --what=idle:sleep … tail --pid=<pid> -f /dev/null` ; rien de posé (pas de systemd, autre système) : une ligne le dit.

#### `encode_with_retries(chain, result, name, subset)` — [pipeline.py:879](pipeline.py#L879)

- Fait : lance le sous-processus d'`embed_command`, chronomètre chaque essai (`Chain.clock`) et relance après `pause_s` tant qu'il sort en erreur ; renvoie vrai au premier code 0. Règle d'`encode_modele.ps1` : seuls comptent les échecs rapides d'affilée (moins de `RAPID_FAILURE_S`, 10 min) ; un essai plus long remet le compte à zéro. Abandon quand ce compte dépasse `pipeline.retries` (défaut 2, soit 3 échecs rapides comme le .ps1 ; 0 : aucune relance, même après un essai long) ou après `MAX_ATTEMPTS` essais. Échec final : `ÉCHEC : <nom> : encodage en échec après N essais, <raison> ; journal <log>`, et l'encodeur suivant est lancé quand même.
- Pourquoi : la reprise d'`embed` rend la relance sûre ; un plantage mémoire ponctuel au bout de plusieurs heures (corpus entier, clic 3) ne doit pas arrêter un encodage de plusieurs jours, une erreur qui revient tout de suite (config, poids, disque) si. Limite : le seuil de 10 min vient du .ps1, jamais mesuré.

#### `explain(error)` — [pipeline.py:935](pipeline.py#L935)
- Lot 9 de l'audit de portabilité (21/12/2026) (B22) : « au moins deux groupes » (annotations sur un seul des points d'un détecteur qui en a plusieurs) devient « annoter au moins un autre point » ; « positifs sur un seul point » d'un détecteur jugé par enregistrement (groupe « <point>#<enregistrement> ») dit d'annoter un autre enregistrement.
- Relecture du lot 9 (21/12/2026) (B22) : « au moins deux groupes » qui nomme un groupe « <point>#<enregistrement> » (`evaluate.single_group_error`) : un seul enregistrement annoté d'un détecteur à un seul point, « annoter au moins un autre enregistrement » (avant : « le détecteur en a plusieurs… annoter au moins un autre point », faux).

- Renvoie : le message d'une erreur attendue de l'apprentissage, complété d'une consigne : cible sans positif (« annoter d'abord… lanceur 4 ») ; aucun négatif écouté (`inputs/dataset.NO_LISTENED_NEGATIVE`, rendu tel quel : il dit déjà quoi faire, table « fond » ou file du poste) ; positifs sur un seul point (`evaluation/evaluate.fold_assignment` : « annoter des positifs sur au moins un autre point ») ; trop peu de micros pour la validation croisée groupée par micro (`head.n_splits`) ; identifiant de tête brut « head inconnu dans la table models » (B13 du lot 3a : version sans tête pour cette cible, « annoter la cible puis train ou retrain »). Les autres messages passent tels quels. Jamais de trace.
- Lot 13 de l'audit de portabilité (21/12/2026) (D3) : branche « positives sont nécessaires » retirée (message de l'ancien appariement des négatifs, que plus aucun code ne lève depuis le n° 231).
- Pourquoi (audit de portabilité, B21 et F31) : un détecteur dont les positifs sont sur un seul point (Kwata) ou qui n'a pas de négatif écouté (jeux publics de clips, n° 231) s'arrêtait sur une erreur de scikit-learn ou sur « une seule classe dans le jeu étiqueté », sans dire quoi faire.

#### `track_warnings(con, cfg)` — [pipeline.py:988](pipeline.py#L988)

- Renvoie : les avertissements de `embedding/channels.listening_warnings` aux seuils `qc` du détecteur (`cfg['qc']`), une ligne par problème de piste écoutée : cible tracée sur plusieurs pistes d'un enregistrement, ou seulement hors de celle de la majorité (S70), commentaire qui contredit les intervalles (S65), commentaire qui dit une piste que le fichier n'a pas, ignoré (« micro 3 » sur un stéréo, reprise du lot 5) ; liste vide sinon.
- Quand : au début de l'étape `encodage` (`step_encodage`), après `listened_text` ; `kit … pistes` dit les mêmes. Pourquoi (lot 5 de l'audit de portabilité) : un seul encodage par enregistrement, sur une seule piste ; ces cas y mettent des fenêtres positives sur une piste où la cible n'a pas été entendue, sans erreur. Limite : ils sont dits, rien n'est corrigé (majorité par cible : reste du lot 5).

#### `received_only(con)`, `listened_text(con, received=True)` — [pipeline.py:1046](pipeline.py#L1046), [pipeline.py:1058](pipeline.py#L1058)

- Renvoie : « annotations : N enregistrements écoutés, P avec une cible, K sans », d'après `annotation/workbench.annotated_recordings` ; sans aucun écouté sans cible, l'avertissement que seules les parties écoutées autour des chants donneront des négatifs et la consigne (table « fond » dans `annotations_recues/`, ou une file du poste).
- `received_only` : parmi eux, les enregistrements dont tous les extraits viennent d'une table reçue d'un autre outil, sans label de fenêtre : personne ne les a écoutés dans ce projet. La phrase dit leur nombre s'il n'est pas nul (28/12/2026) ; le compte ne change pas, car les tables reçues servent bien à l'apprentissage. `received=False` : sans cette précision, pour la page Annoter, qui la donne avec les cibles notées seulement dans une table (`application/donnees.received_text`).
- Quand : au début de l'étape `encodage`, avant tout sous-processus. Pourquoi (F31) : depuis le n° 231, un clip non listé ne donne plus de négatif ; un jeu public importé sans ses clips négatifs ne le montre qu'à l'entraînement, des heures d'encodage plus tard.

#### `flags_text(flagged, cfg=None)`, `annotated_text(counts, cfg=None)`, `survey_rule_lines(con, cfg)` — [pipeline.py:1088](pipeline.py#L1088)

- Textes de `kit <détecteur> flag` et `ingest`, partagés avec l'étape `inventaire`. `flags_text` range chaque drapeau d'inventaire en « jamais encodés » ou « remarque » selon `qc.exclude` du détecteur : pour Blanci, le texte d'avant le template, au caractère près (test).
- `annotated_text` ([pipeline.py:1104](pipeline.py#L1104)) : le son étouffé n'est « jamais encodé » que si `muffled` écarte.
- `survey_rule_lines` ([pipeline.py:1116](pipeline.py#L1116)) : relevés aux dates déclarées, relevés à la règle de repli ; avec `qc.campaign_gap_days` vide, « pas de règle de repli », au lieu d'une ligne fausse (reste du lot 2).
- Lot 8 de l'audit de portabilité (21/12/2026) (S77) : `survey_rule_lines` dit les relevés déclarés qui ne couvrent aucun enregistrement (`qc.empty_surveys`).

#### `head_benchmark_report(con, cfg, encoder, methods=None, filters=None)`, `ap_line(row)`, `best_head(table)` — [pipeline.py:1153](pipeline.py#L1153)

- `head_benchmark_report` : le corps de `kit <détecteur> heads`, sorti de `cli.py` pour l'étape `tetes` : `run_head_benchmark`, puis `tetes_<stock>.csv`, `tetes_<stock>_comparaisons.csv` et `tetes_<stock>.md` sous `paths.reports` (noms inchangés). Renvoie (sortie du benchmark, rapport, lignes à afficher). Le rapport dit le nombre de points (micros) du jeu, unité des plis et du tirage, et se termine par `evaluation/benchmark.report_notes` ; les lignes à afficher préviennent sous 5 points (intervalles non interprétables) et quand Holm ne peut rien conclure au nombre de tirages configuré (`evaluate.holm_reach`, S1 et S101 de l'audit de portabilité), même si un seul niveau est hors de portée, comme `cli._warn_holm`.
- `NO_MEASURE`, `no_measure_text(table, stock, target=None)` : la phrase « SANS NOTE PAR ENREGISTREMENT : … » quand aucune AP par enregistrement n'est calculée, None sinon. Elle dit pourquoi (aucun enregistrement sans la cible écouté en entier, et combien le sont en partie : `n_neg_partial`) et quoi faire (mode « Extraits au hasard » du poste, puis relancer). À plusieurs cibles, elle nomme celle qui n'a pas de note. Si l'AP par fenêtre existe, elle le dit, avec sa limite (passages écoutés seulement). Écrite au terminal, au journal et dans le rapport ; montrée en jaune par l'application. Limite : le code de sortie reste 0, car la tête est entraînée et les étapes suivantes peuvent tourner.
- `NO_COMPARISON`, `no_comparison_text(skipped)` : la phrase « AUCUNE TÊTE COMPARÉE : … » d'une étape des têtes finie sans rien comparer, par exemple avec des têtes à jetons seulement et un encodeur qui n'en donne pas (BirdNET). Elle dit pourquoi (jetons, encodeur pas encodé, aucun encodeur choisi) et quoi faire. Dernière ligne de l'étape, code de sortie 0 : les têtes qui scorent ont pu être entraînées.
- `ap_line` ([pipeline.py:1153](pipeline.py#L1153)) : « AP x [bas ; haut] ; par fold … ; avant recalibration … ».
- `best_head` ([pipeline.py:1350](pipeline.py#L1350)) : la tête à la meilleure AP par enregistrement. Le journal la donne avec son intervalle et dit comment la déployer ; limite : l'écart entre têtes est souvent dans l'intervalle, la « meilleure » n'est pas une preuve (la sélection honnête R74 est affichée à côté).
- `target` (S43, lot 3b) : passé à `run_head_benchmark` ; rapports `tetes_<stock>_<cible>` à plusieurs cibles, titre « (cible …) ». L'étape `tetes` lance un benchmark par cible et par stock.

#### `points_filename(encoder, version, target="", method="logistic", several=False, fusion=False)` — [pipeline.py:1360](pipeline.py#L1360)

- Nom des CSV de points : inchangé pour la logistique (`points_<stock>_<v>[_<cible>].csv`) ; une autre tête ajoute `_<méthode>` après le stock (`points_<stock>_lda_v1.csv`). La cible n'apparaît que pour un détecteur à plusieurs cibles.
- Lot 10 de l'audit de portabilité (21/12/2026) (S109) : `fusion=True` (`score --fusion`) écrit `points_<stock>_fusion_<v>[_<cible>].csv` : la fusion n'écrase plus les points de la tête. Les points ont une colonne `n_annotated` (S108) et un point où la cible a été entendue est « présence confirmée » (S107 ; `service.ranked_points(…, cfg, target)`).
- Les rapports d'activité prennent le nom rendu par `service.activity_curves` (`stem`, fait par `results/activity.activity_stem`, même règle : `activite_<stock>[_<méthode>]_<v>[_<cible>][_<jeu>]`) : `pipeline.py` n'en fabrique aucun.

#### `step_inventaire(chain)`, `received_answers(received)`, `_import_received_answers(…)`, `write_inventory_report(cfg)` — [pipeline.py:1705](pipeline.py#L1705), [pipeline.py:1389](pipeline.py#L1389), [pipeline.py:1400](pipeline.py#L1400)

- Clic 1. `pipeline.ingest: auto` : `ingest_tree` (chaque sous-dossier de `paths.raw` est un jeu) et CSV d'erreurs, doublons, conflits par jeu (`ingest_<type>_<jeu>.csv`, comme `kit <détecteur> ingest`) ; `off` (Blanci) : rien n'est inventorié, et c'est dit. Puis l'import des tables d'`annotations_recues/` (`externes.import_external`, idempotent), le contrôle audio des enregistrements pas encore contrôlés (comme `kit <détecteur> qc` ; `muffled` ne retient pas un fichier, il se rejuge), les drapeaux (comme `kit <détecteur> flag`) et le rapport `<reports>/inventaire.md` (`write_inventory_report`, [pipeline.py:1948](pipeline.py#L1948)).
- Fichiers de réponses du poste (`…_reponses.json`, `<annotateur>_<détecteur>_<paquet>_reponses.json` pour un paquet d'écoute) déposés dans `annotations_recues/` : importés après les tables (`_import_received_answers` → `service.import_answers`, comme `kit <détecteur> import-labels` : ajout seul, sans doublon), leurs annotateurs et étiquettes ajoutées inscrits dans le projet d'annotation du détecteur (`workbench.register_imported`). Avant le 07/12/2026, un `.json` déposé là était ignoré sans rien dire (`externes.TABLE_SUFFIXES` : `.txt`, `.tsv`, `.csv`). `received_answers` rend ces fichiers et les exports CSV du poste (`externes.kit_exports`) : l'étape et le plan (`--dry-run`) lisent la même liste (avant le 25/12/2026, le plan ne comptait pas les exports). Vérifié par `test_the_inventory_imports_the_answers_files_of_the_station`. Lot 6 de l'audit de portabilité : les annotateurs et étiquettes sont inscrits dans le dossier d'annotations du détecteur (`_labels_owner`), et l'import dit les extraits coupés à la fin du fichier et les étiquettes hors du schéma (`service.import_warnings`).
- `redo_marker(cfg)`, `redo_state(marker)`, `redo_notice(cfg)`, `_reingest(con, cfg, before, read_files=None, scope=None)`, `_came_back(raw, state, cfg)`, `_reads_now(raw, path, cfg)`, `_blocking(reports, unread, cfg)` : un inventaire refait (`Chain.reingest`) ne laisse pas deux heures mêlées sans le dire. Le fichier `<reports>/inventaire_a_finir.json` est posé vide (`{}`) avant la première écriture (`ingest` range par paquets de 500 fichiers), puis ôté si tous les enregistrements de la base ont été relus. Sinon il garde les chemins pas relus (fichier absent, illisible ou écarté comme double), leur taille et leur date, les fichiers et dossiers dont l'erreur a empêché la lecture (`blocked`), et les réglages d'horloge du passage.
- Le passage suivant, même ordinaire (les lanceurs aussi), relit tout si le fichier est vide (arrêt en route) ou si un des fichiers pas relus est revenu, a changé, ou se lit de nouveau sans avoir changé (fichier tenu par un autre programme, droit refusé : `_reads_now` refait la lecture de l'inventaire sur les seuls `blocked`). Sinon il ne relit rien et le redit (`UNREAD`) : un fichier abîmé pour de bon ne fait pas relire tout le corpus chaque fois. Le plan à blanc, l'étape `scores` et les pages de l'application le disent (`redo_notice`).
- Relu : la ligne de la base a été réécrite, noté par un déclencheur SQLite temporaire, propre à la connexion. Aux mêmes réglages d'horloge, un enregistrement absent de la liste précédente était déjà à jour et ne compte pas (doubles laissés par un dossier renommé puis rétabli).
- `kit <détecteur> ingest --force` (26/12/2026) passe aussi par `_reingest`, avec `scope`, le dossier relu : le fichier porte alors tous les enregistrements de ce dossier (`stopped`) pendant la relecture, puis ce qu'elle n'a pas relu. Ce qui restait à finir ailleurs est gardé : relire un jeu n'efface pas l'avertissement d'un autre. `ingest_again(con, cfg, scope, force)` : l'inventaire suivant du même dossier, sans `--force`, reprend une relecture arrêtée ou dont les fichiers sont revenus. Un dossier mal écrit ne laisse pas de fichier. Avant, le mélange d'heures passait sans avertissement par ce chemin.
- Un enregistrement d'un dossier déclaré dans `audio.renamed` est cherché sous ses deux noms (`_file_of`, `_in_folder`) : relu, il ne compte plus (26/12/2026). `relinked(cfg, paths)` ôte de la liste les anciens chemins rattachés par `ingest.apply_relink`.
- `pipeline.ingest: off` : l'étape, le plan et l'avis donnent la commande `ingest --dataset <jeu> --force`, puisque rien n'y est inventorié en un clic.
- Limites : la liste dit « peuvent », sans vérifier que l'heure aurait changé ; un seul jeu relu après un changement d'horloge ne dit rien des autres jeux, que le kit ne sait pas concernés.
- Dossier où ces noms sont inscrits (`own` de `register_imported`) : `annotations_dir` du détecteur de la configuration ; None (les fichiers du poste, `workbench.ANNOTATORS_FILE` et `etiquettes.LABELS_FILE`, déjà ceux de ce dossier) quand c'est le détecteur du processus. Avant le n° 228 : None pour Blanci (fichiers d'`annotations/` à la racine du dépôt), son dossier pour un autre.
- Base absente : créée par l'inventaire, sauf si `paths.db` est hors du dossier du détecteur, dans un dossier absent (disque débranché : `_unplugged`, échec « disque de données branché ? »). Même règle pour tous depuis le n° 228 ; avant : créée pour un détecteur du template, jamais pour Blanci. Dossier audio absent ou base vide : échec avec la consigne.
- Lot 4 de l'audit de portabilité (20/12/2026) (S54) : `undated_text(con)` ([pipeline.py](pipeline.py)) : les enregistrements sans heure de début, jeu par jeu, dits au journal du clic 1 ; le rapport d'inventaire (`exploration/inventaire`) les compte aussi (`inventory_totals["undated"]`, colonne `undated` par jeu, « dont N sans heure de début ») et dit que `off_campaign` et `clock_off` ne les jugent pas et que `muffled` les suit dans l'ordre des chemins (`undated_checks_lines`, S49).
- Lot 7 de l'audit de portabilité (20/12/2026) (S87) : `duration_warnings(con)` dit, au clic 1, les jeux où la durée des enregistrements écoutés sépare les classes (AP de la durée au-delà de la part de positifs + 0,2, `DURATION_AP_MARGIN` ; jeux d'au moins 10 écoutés, `DURATION_MIN_RECORDINGS`) : Gunshot, jeu vietnam (bruits de 3,00 s, tirs de 3,36 à 6,85 s). Rien n'est retiré. Le rapport d'inventaire a une section « Formats audio » qui croise f_e, pistes et enregistrements avec la cible (S86).
- Lot 8 de l'audit de portabilité (21/12/2026) : chaque jeu inventorié dit aussi ses fichiers d'un format à convertir, ses sons issus d'un format avec perte, ses dossiers <micro> aux séries mêlées et un fuseau d'en-têtes autre que celui déclaré (`ingest.ingest_notes`, S75, S76, F16, S53) ; les exports du poste en CSV posés à la racine d'`annotations_recues/` (`externes.kit_exports`) sont importés avec les fichiers de réponses (`service.import_answers`, S73) ; une table sans colonne de temps ni d'étiquette (`esc50.csv` de métadonnées) est ignorée et dite, l'étape ne sort plus en échec (F13).

#### `step_encodage(chain)` — [pipeline.py:1960](pipeline.py#L1960)

- Clic 2, première moitié. Les annotations écoutées (`listened_text`), les problèmes de piste écoutée (`track_warnings` : cible tracée sur plusieurs pistes, commentaire contraire ou qui dit une piste absente, S65 et S70), les cibles et positifs que chaque encodeur entend mal (`band_warnings` à la f_e de son plan, S86 : dans le bilan de l'étape, une fois chacun, même quand le stock est à jour ; avant la reprise, seulement dans la sortie défilante de `embed`, à chaque essai), puis, pour chaque encodeur de `pipeline.encoders` : plan (`encoding_plan`) et, s'il reste à encoder, l'état de ses poids (`embedding/poids.weights_text` : présents, ou téléchargés au premier encodage avec leur taille relevée) puis `encode_with_retries` (la machine est tenue éveillée par `run_pipeline`, pour toute la chaîne). `encode: annotated` : seules les fenêtres du benchmark (`--subset benchmark`), et rien d'annoté arrête l'étape sur `NOTHING_ANNOTATED`.
- Stock à pistes périmées (S59) : l'encodeur est mis en échec avec la commande à lancer (`stale_text` : `kit <détecteur> pistes --apply`, puis le clic 2), sans lancer `embed`, qui refuserait le stock. Un encodeur en échec dans ce passage (pistes périmées, ou `encode_with_retries` en erreur) entre dans `Chain.failed_encoders` : `_usable_stock` ([pipeline.py:2182](pipeline.py#L2182)) n'entraîne pas de têtes sur son stock, pas plus que sur un stock à pistes périmées. Il en sort si l'étape `scores` du même passage finit son encodage.
- La base est fermée pendant les sous-processus (ils y écrivent).

#### `step_tetes(chain)`, `train_heads(chain, result, con, stock, methods)` — [pipeline.py:2043](pipeline.py#L2043)

- Clic 2, seconde moitié. Décision du lot : `pipeline.heads` = têtes COMPARÉES (benchmark, groupes `classiques` et `toutes` développés ; liste vide : celle de `kit <détecteur> heads`) ; `pipeline.score_heads` = têtes ENTRAÎNÉES et qui scorent. Pour chaque encodeur de `pipeline.encoders`, benchmark et meilleure tête ; puis, pour chaque encodeur de `pipeline.score_encoders`, `train_heads` ([pipeline.py:2043](pipeline.py#L2043)) : coût annoncé (`_announce_costs`, [pipeline.py:2025](pipeline.py#L2025) : `registre.describe_methods(head.n_splits)`, `lomo` compris, coût par micro positif ; une annonce qui échoue est dite, « coût non annoncé », et n'empêche jamais l'apprentissage), `service.train_and_register(methods=…)`, erreurs attendues expliquées.
- `_decision_readable` : la section `decision` est relue (`seuil.unit_rule`) avant tout calcul, ici et à l'étape `scores` ; « unit:recording » sans espace arrête l'étape avec la correction à faire.
- Pourquoi deux listes : comparer 26 têtes coûte un benchmark ; en déployer 26 coûterait 26 scores du corpus.
- Seuil (n° 229) : les réglages `decision.min_precision`, `decision.prevalence`, `decision.min_likelihood_ratio`, `decision.min_positives` du détecteur sont écrits dans le journal de l'étape ([pipeline.py:2112](pipeline.py#L2112)) ; chaque tête entraînée affiche son seuil en clair (`service.threshold_lines` : plancher effectif, prévalence lue, rappel et précision hors-fold avec intervalles, statut fiable, PROVISOIRE ou INATTEIGNABLE et ses raisons).
- Lot 11a de l'audit de portabilité (21/12/2026) (F5) : `ensure_tokens` lance `kit … tokens --encoder <nom>` (`tokens_command`, sous-processus) avant le benchmark quand `pipeline.heads` nomme une tête à jetons ; jamais pour la liste par défaut ; un échec est dit, le benchmark suit. Reprise après relecture : `has_token_model(cfg, nom)` (faux pour le backend birdnet3 et pour un modèle bacpipe hors de `service.token_encoders()`) ; pour un tel encodeur, `ensure_tokens` ne lance rien, dit « têtes à jetons sans objet » et rend les têtes sans celles à jetons, que `step_tetes` compare (encodeur sauté s'il n'en reste aucune ; si rien n'a été comparé du tout, l'étape le dit : `no_comparison_text`) ; avant, BirdNET 2.4 et BirdNET 3.0.1 faisaient échouer l'étape deux fois.

#### `step_scores(chain)`, `score_one(chain, result, con, stock, method)` — [pipeline.py:2209](pipeline.py#L2209)

- Clic 3. Encode d'abord ce qui manque au corpus entier, quel que soit `pipeline.encode` : tout le corpus après un clic 2 en `annotated`, le reste d'un encodage en échec ou interrompu en `all` (avant le lot 4, `all` sautait ce contrôle et scorait un stock partiel) ; un stock complet n'a rien à encoder (aucun sous-processus). Un encodeur dont cet encodage a échoué (relances épuisées) n'est pas scoré : échec « corpus incomplet », parce qu'un stock partiel donnerait des courbes d'activité biaisées (des mois entiers peuvent manquer) sans que le rapport le dise. Après un encodage réussi, le plan est refait et l'étape dit combien d'enregistrements manquent encore au stock (fichiers introuvables ou abîmés, qui reviennent à chaque reprise), sans bloquer le score ; si tout l'audio manque (disque débranché), `embed` sort en erreur et l'encodeur n'est pas scoré. Puis, pour chaque encodeur de `score_encoders`, entraîne les têtes de `score_heads` qui manquent (`_has_trained_head`, [pipeline.py:2014](pipeline.py#L2014)) et, pour chacune, `score_one` ([pipeline.py:2297](pipeline.py#L2297)) : `score_and_decide(method=…)` (version « default » : l'adoptée, sinon la dernière), CSV des points (`points_filename`), courbes d'activité (`activity_curves(method=…)`, sans référence si `activity.reference` est vide) et leur rapport, nommé et titré par `activity_curves` (`stem`, `description`), avec ses `notes` : ce qui n'est pas jugé faute de référence.
- `score_one` : un fichier qui ne s'écrit pas (CSV de points ouvert dans Excel, verrouillé sous Windows ; dossier des rapports inaccessible : `OSError`) est un échec dit, « écriture impossible (…) : fichier ouvert ailleurs ? », pas une erreur qui arrête l'étape : les décisions sont déjà en base, l'activité, les têtes et les encodeurs suivants sont traités (avant le lot 4, l'erreur sortait de l'étape et plus aucun encodeur n'était scoré).

#### `step_visualisation(chain)`, `dashboard_lines(cfg)` — [pipeline.py:2372](pipeline.py#L2372)

- Clic 5 (DECISIONS n° 230) : l'étape dit ce que montrera le tableau de bord du détecteur (`kit/tableau/`, fiche [`tableau/FONCTIONS.md`](tableau/FONCTIONS.md)) : les rapports de têtes lisibles et les sources hors fold trouvés sous les rapports (`dashboard_lines` : en-têtes et noms de fichiers seulement), et la commande qui l'ouvre, au nom tapé par `core/detecteurs.cli_name` (`kit kwata tableau` ; hors de `detecteurs/`, le chemin entre guillemets : avant, `kit neuf tableau` pour un détecteur créé ailleurs, refusé par le lanceur ; audit de portabilité, F44) ; code 0, rien d'écrit. Avant le n° 230 : un message « pas encore fait » et un emplacement prévu, `<reports>/tableau-de-bord`, supprimé (le tableau n'écrit rien).
- Le tableau s'ouvre ensuite, journal écrit, quand l'étape est demandée par son nom (`kit <détecteur> pipeline visualisation`, lanceur 5_visualiser : `cli.pipeline_command` → `tableau/lancement.open_dashboard`). La chaîne entière (`pipeline` sans étape) et le plan à blanc ne l'ouvrent pas : la chaîne ne reste jamais bloquée sur Streamlit.

#### `plan(cfg, steps=None, config_file=None)` — [pipeline.py:2433](pipeline.py#L2433)

- `--dry-run` : ce que chaque étape ferait, base ouverte en lecture seule, aucun sous-processus, aucun journal, aucun dossier créé : la base (absente : « disque branché ? » si `_unplugged`, sinon « créée par l'inventaire ») ; jeux à inventorier, tables reçues, contrôles et exclusions, enregistrements pas encore contrôlés (`_unchecked` : ceux que l'étape contrôlerait, avec ses exclusions) ; par encodeur, stock et enregistrements à encoder (`_plan_line` ; base absente : « décompte après 1_inventaire_qc », rien n'étant inventorié), l'état de ses poids (`embedding/poids.weights_text` : présents, à télécharger et leur taille, ou non vérifiables ; F1) et sa commande d'encodage, à copier telle quelle (`shown_command` : `uv run kit "<dossier>" [--config F] embed --encoder …` ; X53 du troisième tour de l'audit de portabilité : elle s'affichait « -m kit … », sans interpréteur) ; têtes comparées et entraînées, têtes chères ; scores ; ce que montrera le tableau de bord (`dashboard_lines`).
- `config_file` : le fichier de `--config`, repris dans la commande d'encodage affichée.
- `[scores]` : pour chaque encodeur, « corpus entier d'abord » dans les deux modes de `pipeline.encode` : avec l'étape `encodage` dans le même plan et `encode: all`, ce que cette étape n'aura pas fini ; sinon la ligne de `_plan_line` sur tout le corpus.
- Rien n'est écrit, pas même les fichiers `-wal`/`-shm` de SQLite (`read_only_database`) ; le test « rien n'est écrit » les compte.

#### `_unchecked(con, cfg)`, `_plan_line(con, cfg, name, subset)` — [pipeline.py:2410](pipeline.py#L2410)

- `_unchecked` : nombre d'enregistrements que l'étape `inventaire` contrôlerait : ceux que `select_recordings` garde avec les exclusions de l'étape (`qc.excluding_flags` sans `muffled`), et que `qc.recordings_to_check` désigne, la même règle que `qc.check_recordings` : pas encore d'`indices`, mesurés à une autre coupure que `qc.muffled_hf_hz` (F61 ; avant, le plan annonçait 0 alors que l'étape relisait tout l'audio), ou autres pistes à lire ; les voisins d'un épisode étouffé, lus ensuite, ne sont pas comptés. Avant, le plan comptait aussi les enregistrements écartés, que l'étape ne lit pas (Blanci : 172, un maximum).
- `_plan_line` : la ligne du plan d'un encodeur (`plan_text`) ; base absente : « base absente, décompte après 1_inventaire_qc », au lieu d'un « 0 enregistrements… stock à jour » faux pour un détecteur neuf.

#### `run_pipeline(cfg, steps=None, *, dry_run=False, echo=print, runner=None, config_file=None, awake=None, pause_s=RETRY_PAUSE_S, reingest=False)` — [pipeline.py:2536](pipeline.py#L2536)

- Quand : `kit <détecteur> pipeline` (`cli.pipeline_command`), donc les lanceurs 1, 2, 3 et 5.
- Fait : `ordered_steps`, `pipeline_settings` (erreur : `ValueError`, avant toute étape) ; `--dry-run` : `plan` affiché (pas de mise en éveil). Sinon, machine tenue éveillée une fois de la première étape à la dernière (`keep_awake`), chaque étape dans l'ordre ; une erreur inattendue d'une étape est dite (type et message, pas de trace), écrite au journal avec ce que l'étape avait déjà lu et fait (`Chain.current`), et les étapes suivantes tournent. Renvoie 0 si aucune n'a échoué, 1 sinon.

## `lanceur.py` : le point d'entrée de la commande `kit`

Forme de toute commande : `kit <détecteur> <commande> [options]`, le détecteur en premier (DECISIONS n° 224). Les cibles du détecteur sont lues à l'import de `inputs/labels.py`, que `cli.py` importe : le détecteur doit être choisi avant. `pyproject.toml` fait de `lanceur.main` la commande `kit` ; `__main__.py` la fait tourner pour `python -m kit`.

#### `main(argv=None)` — [lanceur.py:108](lanceur.py#L108)

- Reçoit : les arguments de la ligne de commande ; le premier est le détecteur (nom d'un dossier de `detecteurs/`, casse ignorée, ou chemin de dossier), le reste va à la CLI (`--config`, la commande et ses options).
- Fait : sans argument ou avec `--help` / `-h`, affiche `help_text` (code 2 sans argument, 0 pour l'aide). Sinon `check_first` ; si la commande est `nouveau`, `nouveau.main(<premier argument>, <options>)` et son code de sortie, avant la recherche du dossier (il n'existe pas encore) et sans importer la CLI (n° 228). Sinon `core/detecteurs.detector_dir` (détecteur introuvable, ou dossier au nom d'une commande : `_stop`) ; pose `KIT_DETECTEUR` au chemin absolu du dossier (un sous-processus lancé d'un autre dossier courant trouve le même détecteur) ; vérifie que ses cibles se lisent (import de `inputs/labels`) ; puis `_run_cli` ([lanceur.py:102](lanceur.py#L102)) sur le reste des arguments, avec pour nom de programme `kit <nom du dossier en minuscules>` (ou le chemin tapé, pour un dossier hors de `detecteurs/`) : l'aide dit « Usage: kit kwata qc [OPTIONS] ».
- Erreurs : premier argument refusé (`check_first`), détecteur introuvable ou au nom d'une commande, `cibles.yaml` absent ou illisible : `_stop`.

#### `check_first(argument)` — [lanceur.py:76](lanceur.py#L76)

- Refuse, par `_stop`, un premier argument qui n'est pas un détecteur : l'ancienne option `--detecteur` / `-d` (le message donne la forme nouvelle), `--config` placé avant le détecteur, toute autre option, un nom de commande (`kit qc` : « la commande qc demande un détecteur : kit <détecteur> qc », avec la liste des détecteurs ; de même `kit nouveau`, `nouveau` étant dans `COMMANDS`), un argument vide (`kit "%DET%"` d'un lanceur sans dossier).

#### `help_text()` — [lanceur.py:47](lanceur.py#L47)

- Renvoie : l'aide de `kit` sans détecteur : la forme, des exemples, les détecteurs de `detecteurs/` (en minuscules) et les commandes (`core/detecteurs.COMMANDS`), sans importer la CLI ; en dernière ligne, la forme de `kit <nom> nouveau --espece <espèce> [--code <code>] [--modele <détecteur>]`.

#### `_stop(message)` — [lanceur.py:28](lanceur.py#L28)

- Écrit `Erreur : <message>` sur la sortie d'erreur (en UTF-8 : console Windows en cp1252) et sort en code 2, au lieu d'une trace Python.

## `nouveau.py` : créer un détecteur

`kit <nom> nouveau` (n° 228) crée `detecteurs/<Nom>/`, prêt pour ses lanceurs en un clic : `cibles.yaml`, `detecteur.yaml`, les dix lanceurs, `audio/LISEZMOI.md`, `annotations_recues/LISEZMOI.md` et un `README.md` à réécrire, tirés de [`modele/`](modele/). Rien d'autre : ni `local.yaml` (modèle `config/local.example.yaml`), ni `data/` (créé par le clic 1), ni `annotations/` (créé par le poste à son premier lancement) ; un modèle ne donne que ses réglages et ses cibles, jamais son fichier local, ses données ni ses annotations. Le lanceur appelle `main` sans importer la CLI ; `create` sert aussi à une interface qui crée un projet. Tests : [`tests/interfaces/test_nouveau.py`](../tests/interfaces/test_nouveau.py).

#### `MODEL_DIR`, `STEPS`, `LAUNCHERS`, `READMES`, `NAME_PATTERN` — [nouveau.py:35](nouveau.py#L35)

- `kit/modele/` ; les cinq étapes des lanceurs (`1_inventaire_qc` … `5_visualiser`) et leurs dix fichiers (`.cmd`, `.command`) ; les deux LISEZMOI copiés ; la forme d'un nom de détecteur (une lettre, puis lettres sans accent, chiffres, `_` ou `-`).

#### `normalize_name(name)`, `code_from(species)`, `targets_from(species, codes)` — [nouveau.py:42](nouveau.py#L42), [nouveau.py:57](nouveau.py#L57), [nouveau.py:98](nouveau.py#L98)

- `normalize_name` : le nom du dossier, espaces des bords retirés et première lettre en capitale (« pluie » → « Pluie ») ; ValueError s'il ne suit pas `NAME_PATTERN` (accent, espace, chiffre en tête, `../x`), ou si c'est le nom d'une commande (`core/detecteurs.check_name`, casse ignorée : `qc`, `Pipeline`).
- `code_from` : le code de cible tiré d'un nom (« Ateles paniscus » → `ateles_paniscus`, « Coup de feu (fusil) » → `coup_de_feu_fusil`) : minuscules sans accent, `_` entre les mots ; ValueError (« le donner (--code) ») s'il ne commence pas par une lettre.
- `targets_from` : les cibles `{espece, code}` des options répétées `--espece` et `--code`, prises dans l'ordre ; un `--espece` sans `--code` reçoit `code_from` de son nom ; plus de `--code` que de `--espece`, ou un `--espece` vide : ValueError.
- S45 (lot 3b) : `targets_from` garde son contrat (codes dans l'ordre, pour l'application) et passe par `_targets(pairs)` ; la ligne de commande lie chaque `--code` au `--espece` qui le précède (action `_Pair`), refuse un `--code` sans son `--espece` et affiche la table espèce → code après la création.

#### `create(name, targets=None, model=None, parent=None)` — [nouveau.py:240](nouveau.py#L240)

- Reçoit : le nom ; les cibles (`[{espece, code}, …]`) ; un détecteur modèle (nom ou dossier) ; le dossier parent (défaut `detecteurs/`, un `tmp_path` dans les tests). Renvoie : le chemin du dossier créé.
- Fait : `normalize_name` ; refuse un nom déjà pris dans le parent, casse ignorée (« existe déjà ») ; trouve le modèle (`detector_dir` : `DetecteurInconnu` s'il est inconnu) ; refuse l'absence de cible et de modèle (« au moins une cible ») ; crée le dossier, le remplit (`_fill`) et le vérifie (`_check`). Une erreur, quelle qu'elle soit, retire le dossier avant d'être relancée : rien n'est laissé à moitié.
- Modèle illisible (26/12/2026) : `_read_model` ([nouveau.py:279](nouveau.py#L279)) lit d'abord les fichiers du modèle (`config.read_settings` pour `detecteur.yaml`, `_read_codes` pour `cibles.yaml`, tous deux par `config.read_yaml`). Illisibles, avec un titre écrit deux fois ou une section qui n'en est pas une : l'erreur nomme le fichier du modèle, la ligne et la cause, et aucun dossier n'est créé.
- `_fill` ([nouveau.py:290](nouveau.py#L290)) : `cibles.yaml` écrit des cibles données (`_targets_yaml` : commentaire d'en-tête qui renvoie au format de `detecteurs/Blanci/cibles.yaml`), sinon copié du modèle ; `detecteur.yaml` copié du modèle s'il y en a un, sinon tiré de `modele/detecteur.yaml` (`string.Template` : nom, nom en minuscules, date). Une copie garde les fins de ligne de l'original et reçoit un en-tête « # Repris de detecteurs/<Modèle>/<fichier> le <date> … : relire chaque valeur pour <Nom> » (`_copied`). Les dix lanceurs et les deux LISEZMOI sont copiés tels quels (bit exécutable posé sur les `.command`) ; `README.md` est rempli d'après `modele/README.md` (`_readme` : titre, espèces, date, origine, une ligne de tableau par cible).
- `_check` ([nouveau.py:215](nouveau.py#L215)) : lit le détecteur créé comme le lanceur, dans un sous-processus lancé depuis la racine du dépôt avec `KIT_DETECTEUR` posé sur le dossier : import de `kit.inputs.labels` (cibles, codes vérifiés par `check_target_code`), puis `load_config()` (garde des chemins comprise). Échec : ValueError « détecteur non créé : <dernière ligne d'erreur> » (ex. « code de cible 'rain' refusé »).
- Pourquoi un sous-processus : les cibles se lisent à l'import de `inputs/labels.py`, une fois par processus ; le processus qui crée n'a pas, ou pas encore, ce détecteur.
- Lot 7 de l'audit de portabilité (20/12/2026) (S84) : `cibles.yaml` d'un détecteur neuf écrit `tampons_s` pour chaque cible, {debut: 2.5, fin: 2.5} (`NEW_TARGET_EDGES_S`, la moitié d'une fenêtre de 5 s), avec trois lignes d'explication ; sans quoi la cible prenait les 0,07 et 0,2 s d'A. blanci (`labels._EDGES_DEFAULT`, inchangé pour Blanci).

#### `model_warnings(folder, model=None)` — [nouveau.py:479](nouveau.py#L479)

- Renvoie : les réglages repris d'un modèle qui ne valent sans doute pas pour le nouveau détecteur : `inventaire.datasets` (seuls ces jeux seraient comptés ; le remettre à null), `pipeline.ingest: off` (le clic 1 n'inventorierait rien), une section `paths` (ses chemins partent du nouveau dossier). Les deux premiers sont ceux de Blanci.
- Lot 12a de l'audit de portabilité (21/12/2026) : F36, aussi les réglages de terrain du modèle (`FIELD_SETTINGS` : `recorder.recording_id`, `filename_utc_offset_h`, `filename_tz_h`, `dataset_utc_offset_h`, `clock_corrections`, `mic_from`, `qc.surveys`, `qc.expected_duration_s`, `audio.channel_rules`, `audio.channel`, `plan`, `peak_hours_local`), la section `paths` mise en commentaire et les correspondances retirées. Ailleurs dans `nouveau.py` : B17, `_drop_correspondences` remplace `annotations.correspondances` du `detecteur.yaml` copié par `{}` quand des cibles sont données (celles du modèle visaient ses cibles), et `_check` les passe à `externes.label_resolver` s'il y en a ; `_comment_out_paths` met en commentaire la section `paths` d'un modèle (Blanci : `paths.logits`, refusé sinon par la garde des chemins écrits) ; S17, `_targets` refuse un `--code` vide ; F43, `short_name(name)` (n'abrège qu'un binôme latin : « Coup de feu », « Pluie forte », « Hyla sp. » restent entiers ; une épithète en -e seulement avec une terminaison latine de `_LATIN_E`, -ae, -ense, -ale, -ile, -are, depuis la relecture ; `labels._short` l'appelle) et `_targets_yaml` écrit `nom_court`.
- Audit du 25/12/2026 : `FIELD_SETTINGS` compte aussi les réglages propres à l'espèce du modèle (`TARGET_SETTINGS` : `activity.reference`, `signal`, `signal_processing.columns`, `upstream` et `gap_radius_s`, `aggregate`, `cluster`, `selection.phenology`), dits « à refaire pour cette cible » seulement si les cibles diffèrent de celles de `model` (`_same_targets` ; un `cibles.yaml` absent ou mal formé compte comme différent, sans erreur) ; signalés, jamais mis en commentaire. `_drop_choice_marks` retire du `detecteur.yaml` copié les lignes « # Choisi dans l'application le … » : les valeurs restent, mais ne passent plus pour validées dans le nouveau projet.

#### `main(name, argv=None)` — [nouveau.py:532](nouveau.py#L532)

- `kit <nom> nouveau [--espece E [--code C]]… [--modele M]` (argparse, sorties en UTF-8) : `targets_from`, `create` ; une ValueError s'affiche « Erreur : … » sur la sortie d'erreur, code 2. Réussite, code 0 : le dossier créé, les fichiers écrits, les avertissements du modèle (« À revoir : … »), puis la suite : relire `cibles.yaml` et `detecteur.yaml`, déposer l'audio dans `audio/<jeu>/<site>/<micro>/`, écrire `local.yaml` pour des données rangées ailleurs, double-clic sur `1_inventaire_qc`, et au commit `git add` puis `git update-index --chmod=+x` des `.command`.
- Limite : le bit exécutable posé par `_fill` sur les `.command` n'entre pas de lui-même dans git (un dépôt sous Windows ne le voit pas) : il faut `git update-index --chmod=+x`, que la sortie rappelle.

## `cli.py` : les commandes du template

#### `pipeline_command(ctx, etapes=None, dry_run=False)` — [cli.py:350](cli.py#L350)

- C'est `kit <détecteur> [--config F] pipeline [ÉTAPES…] [--dry-run]` → `pipeline.run_pipeline`
, avec le fichier de `--config` repassé aux sous-processus. Code de sortie : celui de la chaîne ; 2 pour une étape inconnue ou un réglage invalide.

#### `inventory_command(ctx)` — [cli.py:401](cli.py#L401)

- `kit <détecteur> inventaire` : `pipeline.write_inventory_report` (base en lecture seule), affiche le rapport hors tableaux. Base absente : code 1, « inventorier d'abord ».

#### `import_annotations_command(ctx, dossier=None, annotateur=None, partiel=False, relire=False)` — [cli.py:422](cli.py#L422)

- `kit <détecteur> import-annotations [--dossier D] [--annotateur NOM] [--partiel] [--relire]` : `externes.import_external(complete_files=not partiel, reread=relire)` (sans `--annotateur` : celui du premier import de la table, sinon « externe »), `format_import_report`, puis `qc.apply_annotation_flags`. Base absente : code 1 (`_annotation_db`) ; tables en erreur : code 1.
- `--partiel` : les tables ne relèvent pas tout ; un extrait par groupe d'intervalles, sans fond (sinon chaque fichier annoté l'est en entier et le reste est du fond).
- Après l'import, `workbench.register_base_labels` inscrit dans `etiquettes.json` du détecteur les étiquettes `custom_…` reçues qu'il ne connaît pas (F55 du lot 6 de l'audit de portabilité), comme le fait aussi l'étape `inventaire`.
- Lot 8 de l'audit de portabilité (21/12/2026) : le rapport dit en plus les fichiers présents sous `audio/` mais pas en base, ceux d'un autre dossier que celui en base, les tables ignorées et les exports du poste laissés à `import-labels` (`externes.format_import_report`).

#### `weights_command(ctx, encoder=None)` — [cli.py:480](cli.py#L480)

- `kit <détecteur> poids [--encoder a,b]` : instancie chaque encodeur de `pipeline.encoders` (lu par `pipeline._names` : une chaîne « a, b » est découpée aux virgules ; autre type : code 2) ou de `--encoder` comme `kit <détecteur> embed`, ce qui télécharge ses poids dans `core.config.weights_dir` s'ils manquent. Un encodeur en échec est dit et les suivants sont chargés ; code 1 s'il y en a un. À lancer avec un réseau avant un encodage sans réseau.
- Lot 11a de l'audit de portabilité (21/12/2026) : dit le dossier des poids propre au détecteur sans `paths.weights` (F3) et les modèles rangés par Hugging Face hors du dossier des poids, avec où les copier pour une machine sans réseau (F2). `kit … tokens` prend `--upstream` (B7), sort en code 2 avec un message pour un encodeur sans jetons (D16).

#### `_deployable()` — [cli.py:168](cli.py#L168)

- Lot 12a de l'audit de portabilité (21/12/2026) : S15, `_db(cfg, create=False)`, la base de toutes les commandes : sans base, le message de `workbench.require_database` (via `_annotation_db`) et le code 1 ; `create` (`ingest`, `anuraset prepare`, `anuraset campaign`) : `connect(path)`, dossiers créés comme avant, sauf sur un lecteur absent (`path.anchor`) et, hors du banc AnuraSet, sur un disque non branché (`pipeline._unplugged`, comme `pipeline inventaire` ; relecture) ; `OSError` ou `sqlite3.Error` : message, code 1. F35 : `candidates` sans `--plan` écrit par `selection.write_queue` (`<files>/<nom>/candidats.csv`, `LISEZMOI.md`) et refuse une file existante sans `--force` ; depuis la relecture, nom par défaut `candidats_<AAAAMMJJ>` (avant : `lot1`, la file du plan) et `--force` ne remplace qu'une file écrite par `candidates` (`_written_by_candidates`, lu dans son LISEZMOI). B1 : `candidates --plan` sans `plan.jeux` : message, code 2. F38 : `anuraset_benchmark` et `anuraset_profile` ont la garde `"anuraset" not in cfg`. F41 : `qc_calibrate` sans fenêtre étiquetée : « annoter d'abord », code 1. F39 : `main` affiche `config.config_warnings`.

- La liste de `registre.deployable_methods`, pour l'aide de `train --methods`.

#### `_echo_flags(flagged, cfg=None)`, `_echo_survey_rule(con, cfg)`, `_echo_annotated(counts, cfg=None)` — [cli.py:789](cli.py#L789)

- Affichent `pipeline.flags_text`, `survey_rule_lines` et `annotated_text` (textes partagés avec l'étape `inventaire`) ; `ingest` et `flag` passent la configuration du détecteur.

#### `relink(ctx, apply=False, dossier=None, vers=None)` — [cli.py:655](cli.py#L655)

- `kit <détecteur> rattacher [--dossier ANCIEN [--vers NOUVEAU]] [--apply]` (26/12/2026) : `ingest.plan_relink` et `relink_lines` ; sans `--apply`, base ouverte en lecture seule et rien d'écrit. Avec : `ingest.apply_relink`, puis `pipeline.relinked`. Stock en cours d'encodage, base changée entre-temps, disque débranché, partition du plan illisible : une ligne, code 1. Des refus seuls ne donnent pas de code d'erreur : ils sont listés.

#### `copy_base(ctx, destination)` — [cli.py:717](cli.py#L717)

- `kit <détecteur> copier-base <destination>` (reste de D17 de l'audit de portabilité, 23/12/2026) : `core/db.copy_database`, puis le chemin et la taille de la copie. Base absente, destination prise ou dossier absent, place insuffisante, copie invalide : une ligne, code 1.

#### `qc_command(…, controles=None)` — [cli.py:808](cli.py#L808)

- `--controles silent,clock_off` remplace `qc.checks` pour ce passage, contrôlé par `qc.effective_checks` (contrôle inconnu : code 2) ; les contrôles du passage sont affichés.
- Lot 7 de l'audit de portabilité (20/12/2026) (S82) : dit les enregistrements étouffés écartés et les micros retenus étouffés à plus de 90 % (`qc.muffled_mics`), avec la coupure à revoir (`qc.muffled_hf_hz`).

#### `heads(…)`, `_ap_line(row)` — [cli.py:1592](cli.py#L1592), [cli.py:1632](cli.py#L1632)

- Corps déplacé dans `pipeline.head_benchmark_report` (mêmes rapports). L'aide décrit les groupes `classiques` (16 têtes) et `toutes` (26) et le nombre de tirages : `benchmark.n_boot` ≥ 2M/α au strict minimum pour M comparaisons corrigées par Holm (600 pour classiques, 1 000 pour toutes ; en dessous, la plus petite p-valeur que le tirage avec remise peut donner, 2/(n + 1), ne passe pas le seuil de Holm, et à ce minimum un seul tirage contraire fait perdre l'écart), ≈ 10 × 2M/α conseillé (6 000, 10 000).

#### `_targets(cible)`, `_per_target(cible, run)` — [cli.py:208](cli.py#L208)

- `_targets` : `[cible]` validée (`labels.resolve_target` ; inconnue : `typer.BadParameter` sur `--cible`, code 2), ou toutes les cibles du détecteur.
- `_per_target` : `run(cible)` pour la cible dite ou pour chacune (`fusion`, `fusion-bench`, `activity`, `evaluate --frozen`). Plusieurs cibles : « — cible <code> » avant chacune ; une `ValueError` est dite par `pipeline.explain`, une `OSError` (rapport ouvert dans Excel) ou une `KeyError` par son texte, sans arrêter les suivantes (comme le clic 3), code 1 à la fin. Une seule cible : l'erreur sort telle quelle, comme avant.
- Pourquoi (F25 de l'audit de portabilité) : sans `--cible`, ces commandes finissaient sur une trace « plusieurs cibles … : préciser laquelle », alors que `score` bouclait.

#### `_learning(function, *args, **kwargs)` — [cli.py:181](cli.py#L181)
- Lot 9 de l'audit de portabilité (21/12/2026) (B22) : `baselines` passe aussi par elle ; `benchmark` et `baselines` disent « évaluation intra-point, pas hors site » pour un détecteur à un seul point (`_warn_intra_point`, `dataset.intra_point_note`) ; `import-annotations` sort en une ligne, code 2, sur une correspondance fausse (F34).

- Enveloppe `train`, `heads`, `heads-curve`, `benchmark` et `retrain` (lot 3a : un jeu gelé qui ne juge aucune cible) : une `ValueError` attendue de l'apprentissage est affichée par `pipeline.explain` (« Erreur : … »), code 2, sans trace (audit de portabilité, B21 et F31 : positifs sur un seul point, aucun négatif écouté).

#### `train(…, methods="logistic")` — [cli.py:1910](cli.py#L1910)

- `--methods logistic,lda,…` : têtes déployables entraînées sous une même version (`service.train_and_register(methods=…)`) ; une tête non déployable ou inconnue : code 2 avant tout calcul ; le coût annoncé de chaque tête (`registre.describe_methods(head.n_splits)` ; `lomo` : par micro positif) est affiché ; une annonce qui échoue est dite (« coût non annoncé ») et l'apprentissage suit.
- `--cible` (lot 3a de l'audit de portabilité, B16) : une seule cible (`_targets` : une cible inconnue est une erreur d'option, code 2). Sans `--cible`, `service.train_and_register` entraîne les cibles qui peuvent l'être et dit les autres « non entraînée » (une seule classe, ou un fold commun sans positif de la cible, B15) ; si aucune ne le peut, erreur expliquée, rien n'est enregistré.
- `--min-precision` : plancher du seuil pour ce passage ; défaut `decision.min_precision` du détecteur (n° 229 ; avant : `benchmark.precisions[0]`). Le seuil est choisi par `regularization/decision.choose_threshold` et affiché en clair (`service.threshold_lines`).

#### `fusion(…)`, `prevalence(…, encoder=None)` — [cli.py:2475](cli.py#L2475), [cli.py:3291](cli.py#L3291)

- `fusion` et `fusion-bench` sans `--cible` : chaque cible du détecteur l'une après l'autre (`_per_target`, F25 du lot 3a) ; une cible en échec (`ValueError`, `OSError`, `KeyError`) est dite et les suivantes sont faites, code 1 à la fin. Une seule cible : comme avant.
- `fusion` : le seuil de la fusion suit la règle de la tête (`choose_threshold`, n° 229) et s'affiche par `service.threshold_lines`.
- `prevalence --encoder <stock>` : compte les fenêtres sur la grille de cet encodeur (fenêtre et pas rangés par `embed`, `db.encoder_params`) au lieu de la grille w3 ; la grille est affichée. Une fenêtre de 5 s contient plus souvent la cible qu'une de 3 s : la valeur se reporte par encodeur dans `decision.prevalence` (`{perch_v2: …}`).

#### `score(…, method="logistic")` — [cli.py:1979](cli.py#L1979)

- `--method lda` : `service.score_and_decide(method=…)` ; `--head` reste la version. Points : `pipeline.points_filename` (nom inchangé pour la logistique). Une méthode refusée par le service : code 2. `--cible` inconnue : erreur d'option. Sans `--cible`, une cible sans tête dans la version voulue (cible ajoutée depuis, ou sautée par `train`) ou, avec `--fusion`, sans fusion enregistrée est dite « non scorée » et les autres sont scorées ; tout est vérifié avant le premier score écrit (B13, F25 du lot 3a).

#### `embed(…)`, `select(…)`, `_read_options(method, options)` — [cli.py](cli.py)

- `embed` : les fichiers introuvables (`EmbedReport.not_found`) sont dits à part des illisibles. Audio entier absent (disque débranché, dossier renommé) : l'erreur d'`embed_recordings` est rendue en un message court, code 1 ; elle est reconnue à son texte (`AUDIO_GONE`), et toute autre `RuntimeError` (panne d'un encodeur) garde sa trace.
- `select` : une option donnée que la méthode ne lit pas est refusée (code 2, avec les méthodes qui la lisent), comme `--cible`. `_read_options` compare les options aux paramètres de la fonction de la méthode (`selection._DISPATCH`) ; `--site` est lue sous le nom `site` ou `sites` ; la graine n'est jamais refusée. Le LISEZMOI de la file ne cite que les options lues. Avant le 25/12/2026, `--method active --site tresor` rendait des candidats de tous les sites, sous un LISEZMOI qui disait « site : tresor ». Les enregistrements des points d'écoute de test écartés du choix sont dits à l'écran (`selection.test_points_note`), même quand il ne reste aucun candidat.

#### `activity(…, method="logistic")` — [cli.py:2123](cli.py#L2123)

- Sans `--cible` : chaque cible l'une après l'autre (`_per_target`, F25 du lot 3a), comme `evaluate --frozen`.
- `--method` passé à `service.activity_curves` ; rapport nommé et titré par ce qu'il rend (`stem`, `description` : ceux d'avant le template pour la logistique), avec ses `notes` (patrons non jugés faute de référence) ; verdict de chaque site par `results/activity.pattern_verdict` (« non jugé » sans référence).
- `--by mic_id` : une courbe par point d'écoute (jeu, site et micro), un même enregistreur ayant pu être posé sur plusieurs sites.
- Courbes de référence (`--reference-hours`, `--reference-months`) : un CSV `[site,] hour, value` (ou `month`) ; avec `--by mic_id`, `[mic_id,] hour, value`, `mic_id` écrit « site/micro ».
- Rien à tracer (`ActivityUnavailable` : décisions sans heure, courbe de référence donnée pour d'autres groupes que `--by`) : message court, code 1. Autre `ValueError` attendue (aucune tête, `--fusion` avec une autre tête que la logistique) : message court, code 2.
- Lot 7 de l'audit de portabilité (20/12/2026) (S88) : les fichiers plus longs que `activity.split_s` (3 600 s) sont comptés par tranches datées (`activity.hourly_detections`), dit dans les notes du rapport.

#### `onsets(…)`, `candidates(…)` — [cli.py:2424](cli.py#L2424), [cli.py:3802](cli.py#L3802)

- `onsets --subset` n'accepte que `benchmark` et `--cible` qu'une cible du détecteur : sinon erreur d'option (code 2), avant d'ouvrir la base ; sans `--cible`, toutes les cibles.
- Restes du lot 2 : `onsets` écarte selon `qc.excluding_flags` du détecteur ; `candidates --drapeau` passe la configuration à `flagged_candidates` ([cli.py:3893](cli.py#L3893)).
- `candidates --plan` sans section `plan` dans la config du détecteur (tout détecteur sauf Blanci) : « Erreur : pas de section `plan`… », code 2, avant d'ouvrir la base ; avant, une `KeyError` (audit de portabilité, B1). Les jeux « 2023 » et « 2026 » restent écrits en dur dans `annotation/plan.py` (reste).
- `candidates --random` et `--entiers` écartent du tirage les points d'écoute de test du plan (`inputs/frozen.reserved_recordings`, 25/12/2026), sauf `--entiers` pour un jeu gelé (`--reason` qui commence par « jeu_gele », qui se tire là). `--drapeau`, qui fait vérifier un contrôle, les garde ; `--plan` suit sa partition. Testé par `test_candidates_leaves_the_test_points_out_except_for_a_frozen_set`.
- `candidates --random` : quand `peak_hours_local` ne couvre pas toute la journée, le nombre d'enregistrements sans heure écartés du tirage est affiché (`embedding/embed.undated_count`) ; avec `[[0, 24]]`, ils sont gardés (`embed.whole_day`, B12).
- Lot 4 de l'audit de portabilité (20/12/2026) : la phrase vient de `annotation/workbench.undated_note`, que le poste dit aussi.

#### `export_labels(…, annotateur=None, dossier=None, force=False)`, `package(…, de=None)`, `_default_annotators(option, con, empty_ok=False)` — [cli.py:914](cli.py#L914), [cli.py:1088](cli.py#L1088), [cli.py:994](cli.py#L994)

- Nom par défaut (audit de portabilité, S13) : le premier d'`annotateurs.txt` du détecteur, sinon le seul annotateur de la base (`annotation/workbench.base_annotators`, réponses d'outils externes exclues) ; le nom pris et son origine sont affichés. Sinon (plusieurs annotateurs sans liste) : `--annotateur` ou `--de` obligatoire, code 2. `export-labels` sans liste ni annotation dans la base : export vide (en-têtes seuls). Pour Blanci, Léonard est le premier de la liste : `MY_NAMES`, comme avant. Avant : « Léonard » d'office pour tout détecteur.
- `export-labels` ne réécrit jamais vide un `extraits_annotes.csv` qui a des lignes quand le nom n'a aucun extrait dans cette base (mauvais nom, autre base) : erreur, code 1, sauf `--force`. Avant : CSV réduits à l'en-tête, code 0, prêts à partir sur GitHub. Sans base, « pas encore de base » vient avant toute question de nom.

#### `check_grid(…)`, `status(…)` — [cli.py:1207](cli.py#L1207), [cli.py:4074](cli.py#L4074)

- Lisent aussi les intervalles (poste, imports), pas seulement la table `labels` d'avant le poste (audit de portabilité, S14). `check-grid` : « N fenêtres positives annotées (table labels…) ; M intervalles de cible valables (poste, imports) », puis, par grille, les annotations hors de toute fenêtre et celles plus longues que la fenêtre (positives par recouvrement). `status` : extraits écoutés par source, intervalles valables par étiquette, labels de fenêtre (« aucun » pour un détecteur neuf). Avant : « 0 fenêtres positives » pour Gunshot, Rain ou Kwata, tout annotés par intervalles.

#### `_plan_queues(con, cfg, force=False)` — [cli.py:3948](cli.py#L3948)

- `kit <détecteur> candidates --plan` (tirage par plan du lot 1) : la partition `plan.partition_file` est lue par `core/config.detector_path`, relative au dossier du détecteur ; avant le n° 228, par `project_path`, relative au dépôt (`config/plan/partition_v1.csv`). Celle de Blanci est `detecteurs/Blanci/annotations/plan/partition_v1.csv`.
- Les files écrites vont dans `selection.queue_dir(cfg)` : `paths.queues`, sinon `files_ecoute/` du dossier d'annotations du détecteur, pour Blanci aussi depuis le n° 228 (avant : `paths.reports/files/` pour Blanci).

#### `unit_threshold_command`, `elusion_draw_command`, `elusion_report_command` — [cli.py:4128](cli.py#L4128), [cli.py:4186](cli.py#L4186), [cli.py:4251](cli.py#L4251)

- Commandes `seuil`, `elusion-tirage` et `elusion-bilan` (n° 263, 25/12/2026 ; méthode : [`documentation/seuil-de-decision.md`](../documentation/seuil-de-decision.md)). `seuil` appelle `service.unit_thresholds` et n'écrit rien ; `elusion-tirage` et `elusion-bilan` appellent `evaluation/elusion.py`. Fiches du calcul : [`evaluation/FONCTIONS.md`](evaluation/FONCTIONS.md).
- `decision.unit` absent : `service._unit_decision` ([service.py:260](service.py#L260)) rend None, `train` et `fusion` gardent le seuil par fenêtre. Réglé avec `--min-precision` : refusé (`ValueError`), les deux règles se contredisent.

#### `public_help(text)`, `_INTERNAL_REF` — [cli.py:4280](cli.py#L4280)

- Lot 13 de l'audit de portabilité (21/12/2026) (D4) : appliquée en fin de module à l'aide de chaque commande (`app` et `anuraset_app`, `CommandInfo.help` tiré de la docstring). Retire de l'aide `--help` les renvois à des documents internes au stage (« DECISIONS n° 92 », « n° 229 », « §5 bis », « S36 de l'audit de portabilité »), vide et retire les parenthèses qui n'avaient que cela, recolle la ponctuation (sans toucher à l'espace avant « ; » et « : »). Les docstrings gardent leurs renvois pour qui lit le code.
- Les aides des options (`typer.Option(help=…)`) ne passent pas par elle (annotations relues par Typer à chaque construction) : leurs exemples sont neutres à la source (« site_a,site_b », « campagne_2024 », « <code>_uncertain »). `tests/interfaces/test_documentation.py` lit l'aide de toutes les commandes sur un détecteur synthétique et y refuse renvois internes et exemples du stage.

## `service.py` : ajouts du 25/12/2026

Les autres fonctions de `service.py` sont décrites dans les fiches des dossiers qui les appellent.

#### `make_queue(…)` — [service.py:1425](service.py#L1425)

- Quand : `kit <détecteur> select --method active`, et la même méthode au poste (`selection.select_candidates`).
- Garde du jeu de test : les enregistrements des points d'écoute de test (`inputs/frozen.reserved_recordings`) sont retirés avant le choix, et la file garde sa taille ; `plan.hold_out_test: false` lève la garde ; si tous les enregistrements scorés sont réservés au test, une erreur le dit.
- `quota_point` (défaut : aucun) : enregistrements au plus par point d'écoute parmi ceux qu'un score choisit ; `attrs["quota_short"]` si la file en est plus courte.

#### `_refuse_stale_tracks(con, cfg, encoder_id, sources)` — [service.py:2774](service.py#L2774)

- Quand : `train_fusion` et `score_and_decide(fusion=True)`, avant tout calcul.
- Fait : refuse (`ValueError`) un stock dont des enregistrements sont encodés sur une autre piste que celle à lire (`pipeline.stale_tracks`, message de `pipeline.stale_text`), pour la fusion comme pour ses autres sources. Le stock entier est contrôlé, même avec `--site` ou `--dataset`, et quel que soit l'emplacement du traitement du signal (`downstream` compris), comme la chaîne (S59).
- À côté : `fused_scores` reçoit l'encodeur et ne lit que les débuts de notes de la piste encodée, comme `stacking.build_level1`.

## Hors de ce dossier : `embedding/encoders/__init__.py` (exception du lot 3-A1)

Changement du lot 3-A1, reporté dans la fiche de ce dossier ([`embedding/encoders/FONCTIONS.md`](embedding/encoders/FONCTIONS.md)) au lot 4 ; gardé ici pour mémoire.

#### `get_encoder(name, cfg, upstream=None)`, `_get_encoder(name, cfg)` — [embedding/encoders/\_\_init\_\_.py:13](embedding/encoders/__init__.py#L13)

- Les poids (bacpipe sous `<poids>/bacpipe`, BirdNET 3.0, paquets ONNX sous `<poids>/encoder/<nom>`) sont cherchés sous `core.config.weights_dir(cfg)` : `paths.weights` s'il est donné (dossier partagé entre détecteurs), sinon `paths.models`, comme avant le template. Blanci n'a pas de `paths.weights` : mêmes chemins qu'avant (contrôlé par `verif_blanci_lot1.py`). `_get_encoder` est maintenant à la ligne [44](embedding/encoders/__init__.py#L76).
