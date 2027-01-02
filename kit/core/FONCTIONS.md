# `kit/core/` : le code fonction par fonction

Fiche vérifiée le 10/11/2026 sur le commit `9473508` du dépôt public (`git log -1 --format=%h`), arbre de travail sans modification. Pour savoir si elle est périmée : `git diff --stat 9473508 -- kit/core` ; une sortie vide veut dire que le code de ce dossier n'a pas bougé.

Mis à jour le 02/12/2026 (template de détecteurs, lot 1) : `config.py` réécrit en couches, `detecteurs.py` ajouté ; les autres fichiers n'ont pas bougé (à part un commentaire de `db.py`). Depuis : `db.py` a gagné `recording_id_mode` et l'identifiant par chemin (lot 2-B), `config.py` `weights_dir` et la garde `_check_own_data` (lot 4) ; lignes recomptées au lot 4. Le 07/12/2026 (n° 228, plus aucun détecteur par défaut, Blanci rangé comme les autres) : `config.py` perd `LOCAL_CONFIG`, étend la garde à tous les détecteurs (`_written_paths`) et gagne `detector_path` ; `detecteurs.py` perd `DEFAULT_DETECTOR` et `is_default`, gagne `ANNOTATIONS_NAME` et `inside`, et `current()` refuse sans `KIT_DETECTEUR` ; lignes recomptées.

`core/` est le socle : 10 fichiers, 2 199 lignes (recompté le 26/12/2026). Aucune commande n'a son code ici, mais toutes y passent : la configuration, la base SQLite, les identifiants, la lecture de l'audio, la recherche des fichiers sur les disques, et la lecture en avance dans des fils à part.

| Fichier | Lignes | Rôle |
|---|---|---|
| [`config.py`](config.py) | 754 | lire la configuration en couches (défaut, détecteur, machine, fichier local), résoudre les chemins, refuser les données d'un autre détecteur |
| [`heures.py`](heures.py) | 156 | plages d'heures locales (passer minuit, bornes décimales), décalage du site jeu par jeu, heures locales (lot 4 de l'audit de portabilité) |
| [`detecteurs.py`](detecteurs.py) | 188 | les détecteurs du template : dossier, cibles, fichier local, dossier d'annotations, détecteur du processus |
| [`db.py`](db.py) | 435 | schéma et migrations de la base, registre des modèles, identifiants des enregistrements et des fenêtres |
| [`locate.py`](locate.py) | 293 | retrouver un enregistrement sur les disques branchés |
| [`audio.py`](audio.py) | 129 | décoder un fichier en mono, rééchantillonner, découper en fenêtres |
| [`ahead.py`](ahead.py) | 33 | préparer les éléments suivants dans des fils à part pendant que le fil principal travaille |
| [`reglages.py`](reglages.py) | 324 | écrire un choix dans un `detecteur.yaml` sans toucher au reste du fichier (application, n° 225) |
| [`ports.py`](ports.py) | 175 | port d'une page Streamlit du kit : jamais celui d'une autre page, le même d'une ouverture à l'autre autant que possible (24/12/2026) |
| [`__init__.py`](__init__.py) | 9 | une docstring, aucun code |

## La chaîne

Lecture : `a → b` veut dire « `a` appelle `b` » ; un point-virgule sépare les appels successifs d'une même fonction. Les noms sans préfixe sont dans `core/`, les autres portent leur fichier. Chaque ligne a été remontée depuis `cli.py` en cherchant les appelants dans le code.

- **Toute commande `kit <détecteur> <commande>`** : `lanceur.main` → `check_first`, puis `detecteurs.detector_dir` → `_find`, `check_name` (le détecteur, premier argument, posé dans `KIT_DETECTEUR` ; `kit <nom> nouveau` passe avant, à `nouveau.main`, voir [`kit/FONCTIONS.md`](../FONCTIONS.md)) ; `cli.main` → `default_user_config` → `detecteurs.local_file` ; `load_config` → `detecteurs.detector_dir`, `_load` → `config_layers`, `_read_layer`, `_merge` ; `_check_own_data` → `paths_root`, `detecteurs.list_detectors`, `_written_paths` → `_load`. Puis la commande elle-même : `config_path` → `paths_root` ; `connect` → `migrate` → `_user_version`. 44 commandes de `cli.py` ouvrent la base ainsi ; `service.py` n'ouvre jamais la base, il reçoit la connexion.
- **`kit <détecteur> ingest`** : `cli.ingest` → `inputs/ingest.ingest` → `recording_id_mode`, `recording_key` ; `describe_recording` → `recording_id_for` → `recording_key`.
- **`kit <détecteur> qc`** : `cli.qc_command` → `inputs/qc.check_recordings` → `_read_tracks` → `ahead` → `prepare` (dans les fils) → `stored_file` → `variants`.
- **`kit <détecteur> embed`** : `cli.embed` → `embedding/embed.embed_recordings` → `_register_identity` → `utc_now` ; `ahead` → `prepare` (dans le fil de lecture) → `find` → `RecordingFinder` → `variants`, `mounted_disks` → `_local_drive_letters`, `same_audio` ; `load_audio` ; `encoder_windows` → `resample` ; `cut_windows`. Puis, dans le fil principal : `encoder.embed` (pour un encodeur bâti sur `BaseEncoder` : `BaseEncoder.embed` → `_prepare` → `resample`) ; `window_id_for` ; `register_encoder` → `utc_now`.
- **`kit <détecteur> onsets`** : `cli.onsets` → `heads/signal_processing.compute_onsets` → `ahead` → `prepare` → `RecordingFinder` ; `load_audio` ; `store_onsets` → `utc_now`.
- **`kit <détecteur> tokens`** : `cli.tokens` → `service.compute_tokens` → `inventory_audio`, `RecordingFinder`, `check_present` ; `model_params` ; `load_audio` ; `encoder_windows` → `resample` ; `cut_windows`.
- **`kit <détecteur> train`** : `cli.train` → `service.train_and_register` → `encoder_params` → `model_params` ; `next_version` ; `utc_now` ; `register_model` (deux fois : la tête, puis son seuil).
- **`kit <détecteur> score`** : `cli.score` → `service.score_and_decide` → `load_head` → `model_params` ; avec `--fusion` : `model_params`, `encoder_params` ; `utc_now`.
- **`kit <détecteur> retrain`** : `cli.retrain` → `service.retrain` → `train_and_register` (voir `train`) ; `adopt_head` → `register_model`.
- **`kit <détecteur> annotate`** : `cli.annotate` → `ports.candidates`, `ports.reserved` (port tenu tant que le poste tourne) lance `streamlit run annotation/app.py`, puis `app.main` → `_config_file` → `default_user_config` ; `_setup` → `_cached_config` → `load_config` ; `connect` ; `_recordings_root` → `remembered_roots` → `remembered_file` ; `locate` → `variants` ; `candidate_roots` → `mounted_disks`, `_children`. Si le fichier est introuvable : `_missing_recording` → `variants` ; `remember_root`. Pour situer les candidats de la file dans les extraits annotés : `window_id_for` (dans `workbench._window_ids`).
- **`blanci package`** : `cli.package` → `annotation/paquet.build_package` → `locate`.
- **Scripts** : `scripts/controle_qualite/echantillon_pistes.py`, `scripts/controle_qualite/verifier_doublons.py` et `scripts/son_etouffe/qc_deux_pistes.py` font `main` → `default_user_config` ; `load_config` ; `config_path`, puis cherchent chaque fichier avec `locate` (depuis `main` pour les deux premiers, depuis `measure` pour le troisième). `qc_deux_pistes.measure` passe aussi par `ahead`.

## `config.py` : la configuration

Lit la configuration en couches, chacune fusionnée clé par clé sur la précédente : `config/default.yaml` (générique), le `detecteur.yaml` du détecteur (`detecteurs.py`), `config/machine.yaml` s'il existe, puis le fichier de `--config` ou, à défaut, le fichier local du détecteur (`detecteurs/<Nom>/local.yaml`, Blanci compris). Résout les chemins de `paths` à partir de la racine du détecteur. N'écrit rien. Utilisé partout : `cli.py`, `service.py`, le poste d'annotation, les scripts, `anuraset/`, le tableau de bord, les tests. Tests : [`tests/core/test_config.py`](../../tests/core/test_config.py).

#### `PROJECT_ROOT`, `DEFAULT_CONFIG`, `MACHINE_CONFIG` — [config.py:40](config.py#L40)

- Constantes calculées à l'import : la racine du projet (deux dossiers au-dessus de `config.py`, donc `Grenouille/`), `config/default.yaml`, `config/machine.yaml` (réglages de la machine communs à tous les détecteurs, ignoré par git, modèle `config/machine.example.yaml` ; un autre fichier si `KIT_MACHINE` en donne le chemin, ce que fait l'application sans installation ; les tests le remplacent). `LOCAL_CONFIG` (`config/local.yaml`, le fichier local de Blanci) a disparu au n° 228 : le fichier local de chaque détecteur, Blanci compris, est `detecteurs/<Nom>/local.yaml` (`detecteurs.local_file`).
- `PROJECT_ROOT` sert aussi à `annotation/bandeau.py` ; `DEFAULT_CONFIG` à `annotation/app._setup`, qui regarde sa date de modification pour savoir s'il faut relire la configuration (`config_layers` donne toutes les couches à surveiller).

#### `default_user_config(detecteur=None)` — [config.py:45](config.py#L45)

- Quand : au tout début de chaque commande, appelée par [`cli.main`](../cli.py#L292), par [`app._config_file`](../annotation/app.py#L210) (poste d'annotation), par `evaluation/throughput.main` et par le `main` d'une quinzaine de scripts et de deux programmes du tableau de bord (`poste.py`, `spectrogramme.py`).
- Reçoit : le détecteur (défaut : celui du processus, `detecteurs.current()`, qui refuse sans `KIT_DETECTEUR`). Renvoie : son fichier local s'il existe (`detecteurs.local_file` : `detecteurs/<Nom>/local.yaml`, pour tous les détecteurs), sinon `None`.
- Détail : dans `cli.main`, l'appel est `load_config(config or default_user_config())`. Un `--config autre.yaml` remplace donc le fichier local, il ne s'y ajoute pas.
- Pourquoi : la commande et le poste prennent le fichier local sans qu'on ait à écrire `--config`. Blanci a gardé `config/local.yaml` (DECISIONS n° 192) jusqu'au n° 228 ; depuis, son fichier local est `detecteurs/Blanci/local.yaml`, comme celui des autres.

#### `config_layers(path=None, detecteur=None)` — [config.py:423](config.py#L423)

- Quand : appelée par `load_config` ; utile à qui veut savoir quels fichiers surveiller avant de relire la configuration (le poste surveille `default.yaml`, le `detecteur.yaml` du détecteur, `machine.yaml` et le fichier local, même absents : `app._setup`).
- Reçoit : le fichier de `--config` (ou `None`) et le détecteur. Renvoie : la liste des fichiers lus, dans l'ordre de fusion : `default.yaml`, `detecteur.yaml` s'il existe, `machine.yaml` s'il existe, puis `path` (qui doit exister) ou le fichier local s'il existe.

#### `load_config(path=None, detecteur=None)` — [config.py:438](config.py#L438)

- Quand : une fois par commande ([`cli.main`](../cli.py#L292)) ; à chaque clic du poste si un des YAML surveillés a changé ([`app._cached_config`](../annotation/app.py#L241), qui garde le résultat en cache sinon) ; dans une vingtaine de fonctions hors tests, et une trentaine de tests.
- Reçoit : le fichier de `--config`, ou `None` ; le détecteur (nom ou dossier ; défaut : celui du processus). Renvoie : un dictionnaire, la configuration complète, avec `cfg["detecteur"] = {"nom", "dossier"}` (dossier en chemin absolu).
- Fait : 1. trouve le dossier du détecteur (`detecteurs.detector_dir`, erreur claire s'il est inconnu) ; 2. `_load` ([config.py:473](config.py#L473)) lit chaque couche de `config_layers` (pas de cache ici) ; dans chacune, une section `sequential` est renommée `signal_processing`, sauf si une section `signal_processing` y est déjà (elle gagne) ; 3. fusionne avec `_merge` dans l'ordre ; 4. pose `cfg["detecteur"]` ; 5. pour tout détecteur, Blanci compris (n° 228), `_check_own_data` ([config.py:672](config.py#L672)) lève ValueError si `paths_root` est la racine du dépôt (son `data/` n'est à aucun détecteur ; le message dit de laisser `paths.root` vide et de déclarer des données rangées ailleurs chemin par chemin, en absolu, dans `detecteurs/<Nom>/local.yaml`), ou si l'un de ses chemins écrits (`WRITTEN_PATHS` : `db`, `embeddings`, `reports`, `models` ; pas `raw`, l'audio n'est que lu et peut être partagé), renseigné dans sa configuration, est celui d'un autre détecteur de `detecteurs/` sur cette machine (`_written_paths`, [config.py:727](config.py#L727) : configuration résolue de l'autre détecteur, son `local.yaml` et `machine.yaml` compris, lue par `_load`, donc sans la garde ni récursion ; gardée en mémoire par dossier tant que la date de ses fichiers ne change pas ; une section fautive n'y est pas refusée ; YAML illisible : {}, sa propre commande dira l'erreur). C'est le cas d'un `local.yaml` copié d'un autre détecteur, ou d'un `--config` repris d'un autre : sans la garde, l'inventaire de l'un réécrirait les drapeaux de la base de l'autre. La garde est symétrique : un `local.yaml` copié tel quel bloque les deux détecteurs, faute de savoir lequel a copié l'autre. Avant le n° 228, Blanci n'était pas gardé, et un autre détecteur n'était comparé qu'à Blanci (`_blanci_paths`) et à `data/db/blanci.sqlite`. Limite : deux chemins différents qui mènent au même dossier par une jonction ou un lecteur `subst` ne sont pas reconnus.
- Changement du 02/12/2026 (template) : sans `path`, le fichier local du détecteur est lu d'office (avant, il fallait passer `default_user_config()`). Les tests neutralisent les fichiers locaux et `machine.yaml` (`tests/conftest.py`). Pour Blanci, la configuration fusionnée est la même qu'avant, aux nouvelles clés près (`paths.root`, `paths.weights`, `detecteur`, `recorder.recording_id`, `qc.checks`, `qc.exclude`, `qc.muffled_hf_hz`, `encoders.models.birdnet_v3_0`, `pipeline`) : contrôle fait clé par clé, sans et avec `config/local.yaml`.
- Changement du 07/12/2026 (n° 228) : `detecteurs/Blanci/detecteur.yaml` n'a plus de section `paths` (plus de `root: ../..`) ; les chemins de Blanci sur le PC du stage (PC et disques externes) sont dans `detecteurs/Blanci/local.yaml`, en absolu, ignoré par git.
- Pourquoi : `sequential` est l'ancien nom de la section (DECISIONS n° 175) ; les couches séparent ce qui est générique, propre au détecteur, propre à la machine.
- `_merge(base, override)` ([config.py:62](config.py#L62)) : pose `override` sur `base`, section par section et en descendant dans les sous-sections. Une liste ou une valeur simple remplace celle d'en dessous en entier. Une section écrite vide dans une couche (`qc:` suivi seulement de commentaires, que YAML lit `None`) garde la section d'en dessous au lieu de la remplacer par `None` (DECISIONS n° 144, 4ᵉ point).
- Audit de fin 2026 (25/12/2026) : `_merge(base, override, where="")` garde aussi le chemin d'en dessous quand une clé de `paths` est laissée vide (`db:`, ou `db: ""`, qui désignait le dossier du détecteur lui-même ; `_is_blank`, aussi lu par `config_path`), sauf `EMPTY_PATHS` (`root`, `weights`, `queues`), où vide a un sens ; ailleurs, `null` remplace toujours une valeur simple (`qc.campaign_gap_days`). Avant, `paths.db` devenait un fichier « None » dans le dossier du détecteur.
- Lot 4 de l'audit de portabilité (20/12/2026) : vérifie aussi les plages d'heures (`heures.check_config_ranges` : `peak_hours_local`, `activity.reference.peak_hours`, `selection.phenology.priority_hours` et `site_hours`) ; une borne hors de [0, 24] ou une plage vide lève `ValueError`, qui nomme la clé.
- Lot 12a de l'audit de portabilité (21/12/2026) : F40, `_merge` remplace la valeur d'en dessous par un `{}` explicite (le seul moyen de retirer `decision.prevalence`, `activity.reference` ou `openvino` d'une couche du dessous ; `null` la garde toujours). B18, `_read_layer(path, own_root)` : une `paths.root` relative du fichier de `--config` part du dossier de ce fichier (`anuraset/anuraset.yaml` : `root: ../data`, le data/ du dépôt sous tout détecteur) ; les autres couches ne changent pas. S16, `check_text_values(cfg)` (appelée par `load_config`) : `survey`, `site`, `dataset`, `mic_id` (`TEXT_KEYS`) d'une entrée de liste, partout dans la configuration, doivent être du texte (une liste de `mic_id` : chaque élément) ; sinon ValueError qui demande des guillemets (`site: 12` ne valait jamais le dossier « 12 », `mic_id: 0012` était lu 10). F39, `RETIRED_KEYS` et `config_warnings(cfg)` : les quatre clés de négatifs présumés de `benchmark` retirées au n° 231, dites « Attention » par `cli.main` à chaque commande. B20 : `WRITTEN_PATHS` compte `logits` (`paths.logits`, défaut `data/logits` ; Blanci : `../../data/logits`).
- Restes des lots 12a et 12b (23/12/2026) : F39, `config_warnings` dit aussi toute clé que `default.yaml` n'a pas (`unknown_keys(cfg)`, [config.py:575](config.py#L575)), avec la plus proche de sa section, sinon la section où ce nom existe ; ne sont pas jugés les clés facultatives (`OPTIONAL_KEYS`, à compléter quand le code en lit une nouvelle sans valeur par défaut), les noms de grilles et d'encodeurs (`FREE_SECTIONS`) et le contenu d'une section vide par défaut (`audio.renamed`…). Un avertissement, pas un refus : la clé d'une autre version du code ne doit pas arrêter les commandes. Reprise après relecture : les options d'un encodeur (et de son `openvino`, de son `token_grid`) sont comparées à `ENCODER_KEYS`, à compléter quand le code en lit une nouvelle ; `regularization` est jugée comme les autres sections, règles et réglages compris ; la section `prefilter`, ignorée depuis longtemps, passe d'`OPTIONAL_KEYS` à `RETIRED_KEYS`. B35 : `config_warnings` dit une base sur un partage réseau (`locate.on_network`). B18 et F56 : `_check_own_data` laisse les rapports du banc AnuraSet (section `anuraset`) sous les rapports d'un détecteur ; toute autre superposition reste refusée.
- Guide de l'utilisateur (26/12/2026) : `_read_layer` ([config.py:323](config.py#L323)) lit avec `_Loader` ([config.py:87](config.py#L87)), qui refuse une clé écrite deux fois dans la même section et dit la clé et les deux lignes (PyYAML gardait la dernière : une section `decision:` ajoutée en double faisait perdre la première sans un mot). Une valeur reprise d'une ancre (`<<`) puis remplacée reste permise, comme deux lignes `<<` dans une section, que PyYAML réunit. `_yaml_error(path, text, error)` ([config.py:248](config.py#L248)) écrit toute erreur de lecture en français simple : le fichier, la ligne, une cause fréquente et quoi faire (`YAML_CAUSES`, cherchée dans `problem` et `context` de l'erreur de PyYAML, jamais dans la ligne du fichier qu'il recopie : un réglage nommé « montage » ou « escape » donnait une cause fausse), puis ce message, que le guide cite. Une date impossible (`2026-13-45`) est dite aussi, avec sa ligne, que PyYAML ne donne pas (`_Loader.construct_object` la note). Limite : les commandes lisent `cibles.yaml` par `inputs/labels.py`, sans la garde (point suivant). Vérifié : les 62 fichiers YAML du dossier de travail se lisent, et les 9 détecteurs se chargent.
- Lecture commune (26/12/2026) : `read_yaml(path)` ([config.py:308](config.py#L308)) lit un fichier YAML écrit à la main (UTF-8 avec ou sans marque, `_Loader`, erreurs en français, suite de clés exigée) ; `parse_yaml(path, text)` ([config.py:298](config.py#L298)) fait de même d'un texte déjà lu, `not_utf8(path, error)` ([config.py:288](config.py#L288)) écrit l'erreur d'encodage. À prendre au lieu de `yaml.safe_load` : `_read_layer`, `reglages.py`, `nouveau.py`, `application/projets.py` et `tableau/donnees.py` y passent. Limite : `inputs/labels.py` (gelé pendant le banc encodeurs × têtes) lit encore `cibles.yaml` par `yaml.safe_load` ; une clé écrite deux fois y est refusée par l'application et par `nouveau --modele`, pas par les commandes.
- Espace oubliée (26/12/2026) : `_glued_setting(text, stop)` ([config.py:219](config.py#L219)) reconnaît `unit:recording` au-dessus de la ligne où PyYAML s'arrête (il y lit du texte, et ne bute que sur le deux-points suivant), ou sur cette ligne même quand la valeur est entre accolades (`Kaw:{C: [x]}`) ; l'erreur donne alors la ligne de la faute et ce qu'il faut écrire (« unit: recording »). La cause n'est donnée que si remettre l'espace fait aller la lecture plus loin (`_stops_at`) : un élément de liste « - S4A:2MA » ou une ligne d'un bloc de texte, corrects, au-dessus d'une ligne mal alignée ne sont pas accusés. Un disque (`D:/x`, une seule lettre) ou une adresse (`http://…`) n'est pas pris pour cette faute ; `root:/data/x` et `root:\\serveur\x` le sont. Le nom peut être entre guillemets (`"Projet A/R1":audio/R1`). Limites : une ligne correcte qui contient un deux-points collé peut encore être accusée si la séparer rend le fichier lisible ; un nom sans guillemets qui contient une espace, ou une liste entre crochets qui continue sur plusieurs lignes, garde une autre cause ; `a:{x: 1}`, premier réglage de sa section, est du YAML valable (un réglage nommé « a:{x »), donc lu sans erreur : dans une section de `default.yaml`, `config_warnings` dit cette clé inconnue.
- Section qui n'en est pas une (26/12/2026) : seul sous son titre, `root:D:/audio` est du YAML valable, lu comme un texte à la place de la section `paths` ; la commande ou la page s'arrêtait en trace, ou ignorait la section. `_check_sections(path, data, known)`, appelée pour chaque couche par `_load`, refuse toute section de `default.yaml` (et `plan`, `anuraset` : `OPTIONAL_SECTIONS`), à toute profondeur, qui n'est ni vide ni une suite de réglages ; `_not_a_section` écrit le fichier, la ligne et, pour une espace oubliée, quoi écrire. Comparée à `default.yaml` seul : `decision.prevalence`, valeur simple par défaut, peut être écrite par cible puis remplacée par un nombre. `read_settings(path)` fait de même d'un fichier seul (le `detecteur.yaml` d'un modèle, `nouveau._read_model`). Deux sections ne sont pas refusées au chargement (`SELF_CHECKED`), pour que l'application s'ouvre et montre la faute dans sa page : `decision` (page Têtes, `seuil.decision_section`) et `recorder.dataset_utc_offset_h` (page Données et contrôles). `deferred_faults(cfg)` les dit avec le fichier, la ligne et quoi écrire (faute dans le fichier de `--config` : sans le fichier ni la ligne) ; une même section correcte dans un fichier lu ensuite (`local.yaml`, `--config`) ne la cache pas (`_keep_faults` garde la valeur fautive dans la configuration, donc la page et l'étape des têtes la voient aussi). La même section fautive dans deux fichiers : le dernier lu est dit d'abord, l'autre une fois celui-ci corrigé ; `config_warnings` les met en tête. `cli.main` les refuse avant toute commande : « Erreur de configuration », code 2, rien n'est lancé (sans cela, `train`, `flag` ou `inventaire` finissaient en `AttributeError`) ; `application/refaire.main`, qui ne passe pas par la CLI (bouton « Refaire l'inventaire »), fait de même, code 1. La garde des bases (`_written_paths`) lit les couches sans ce refus (`_load`, `check=False`) : une section fautive chez un détecteur ne cache pas ses chemins, et sa base reste fermée aux autres ; une section `paths` fautive est passée, ceux des couches du dessous restent gardés. Un modèle qui contient l'une d'elles mal formée est refusé. Limite : une section aux noms libres absente de `default.yaml` n'est pas jugée.

#### `project_path(value)` — [config.py:764](config.py#L764)

- Quand : chaque fois qu'un chemin du code (pas de `paths`, ni un fichier du détecteur) est transformé en vrai chemin : les commandes `anuraset_*` de `cli.py`, `evaluation/anuraset.py`, les programmes de `anuraset/`. Les fichiers d'annotation passent par `detecteurs.annotations_dir` (depuis le template), la partition du plan par `detector_path` (depuis le n° 228).
- Reçoit : un chemin (texte ou `Path`). Renvoie : le même s'il est absolu, sinon ce chemin posé sous `PROJECT_ROOT`.
- Pourquoi : un chemin relatif part de la racine du projet, pas du dossier d'où la commande est lancée. Lancée depuis `D:\`, une commande créait une base vide sur le disque externe (DECISIONS n° 144, 3ᵉ point).

#### `detector_path(cfg, value)` — [config.py:773](config.py#L773)

- Quand : un réglage du détecteur qui désigne un fichier hors de `paths` : `plan.partition_file` (`cli._plan_queues`, tirage par plan de `kit <détecteur> candidates --plan`).
- Reçoit : la configuration et un chemin. Renvoie : le chemin tel quel s'il est absolu, sinon posé sous le dossier du détecteur (`cfg["detecteur"]["dossier"]`) ; une configuration sans détecteur (dictionnaire fait à la main) part de la racine du dépôt.
- Pourquoi (n° 228) : la partition du lot 1 de Blanci est passée de `config/plan/partition_v1.csv` (relative au dépôt, lue par `project_path`) à `detecteurs/Blanci/annotations/plan/partition_v1.csv` ; son `detecteur.yaml` écrit `annotations/plan/partition_v1.csv`, relatif à son dossier.

#### `paths_root(cfg)` — [config.py:785](config.py#L785)

- Reçoit : la configuration. Renvoie : la racine des chemins relatifs de `paths` : `paths.root`, relative au dossier du détecteur (`cfg["detecteur"]["dossier"]`) ; vide, ce dossier ; absolue, telle quelle. Une configuration sans `detecteur` (dictionnaire fait à la main, dans un test) part de la racine du dépôt.
- Pourquoi : un détecteur garde ses produits (`data/`) et son audio (`audio/`) dans son dossier ; des données rangées ailleurs (disque externe) se déclarent chemin par chemin, en absolu, dans son `local.yaml`. Jusqu'au n° 228, Blanci écrivait `paths.root: ../..` (la racine du dépôt, pour garder le sens d'avant le template à ses chemins relatifs) ; `_check_own_data` refuse maintenant cette racine pour tous, et aucun `detecteur.yaml` ne pose plus `paths.root`.

#### `config_path(cfg, key)` — [config.py:799](config.py#L799)

- Quand : partout où le code a besoin d'un dossier ou d'un fichier de la section `paths` (`raw`, `db`, `embeddings`, `tokens`, `models`, `frozen_test`, `reports`…). C'est la fonction la plus appelée du dossier : plus de 150 appels, dont 77 dans `cli.py`. Aucun code de `kit/`, `scripts/` ou `anuraset/` ne lit `cfg["paths"][…]` sans elle (vérifié le 02/12/2026 ; seuls des tests et quelques scripts y écrivent).
- Reçoit : la configuration et une clé de `paths`. Renvoie : le chemin tel quel s'il est absolu, sinon posé sous `paths_root(cfg)`. Une clé absente lève `KeyError`.
- Lot 12b de l'audit de portabilité (21/12/2026) : « ~ » développé (S104, aussi dans `detector_path` et `project_path`) ; un caractère de contrôle (« D:\terrain » entre guillemets doubles, où « \t » est une tabulation) lève une `ValueError` qui dit d'écrire des / ou des guillemets simples (F63). `_read_layer` : fichier hors UTF-8 (ANSI) ou YAML illisible, `ValueError` qui nomme le fichier (F65), affichée sans trace par la CLI (code 2). `WRITTEN_PATHS` compte aussi `tokens`, `frozen_test`, `exports` ; deux chemins se heurtent s'ils sont égaux ou si l'un contient l'autre, résolus par `os.path.realpath` (`_overlap`, F57) ; le message nomme les deux dossiers et leurs `local.yaml` (F59).
- Reste de B20 (23/12/2026) : un chemin qui contient « .. » est réduit (`os.path.normpath`, comme `paths_root`) ; `paths.logits: ../../data/logits` s'affichait `detecteurs\Blanci\..\..\data\logits`.
- Audit de fin 2026 (25/12/2026) : un chemin vide (`None`) lève une `ValueError` qui nomme la clé, au lieu de désigner un fichier « None ».

#### `sqlite_uri(path, **params)` — [db.py](db.py)

- Lot 12b de l'audit de portabilité (21/12/2026), B35, B36 : URI `file:` d'une base pour `sqlite3.connect(…, uri=True)` : chemin absolu sans résoudre les lecteurs (`os.path.abspath` : U: reste U:), caractères cités (« # », « % », espace), chemin UNC en `file:////serveur/partage/…` (la seule forme que SQLite accepte). Appelée par `pipeline.read_only_database`, `explore.open_readonly`, `scripts/encodage/logits_perch_v2.py` et les trois scripts de `scripts/tirs_pluie_kwata/` (avant : `file:{db.as_posix()}`, où « # » coupait le chemin, et `resolve().as_uri()`, autorité refusée sur un partage).

#### `copy_database(source, target)` — [db.py:245](db.py#L245)

- Quand : `kit <détecteur> copier-base <destination>` ([`cli.copy_base`](../cli.py#L717)).
- Reçoit : la base et un fichier à créer, ou un dossier existant. Renvoie : le chemin de la copie, un seul fichier.
- Fait : 1. refuse une source absente, un dossier de destination absent (rien n'est créé sur un disque débranché), une destination prise (ou son `-wal`, son `-shm`), un nom sans `.sqlite`, `.sqlite3` ni `.db` (`DB_SUFFIXES` : `…/sauvegardes` qui n'existe pas est un dossier oublié ; avant la reprise, un fichier de ce nom était créé), un disque sans la place ; 2. ouvre la source en lecture seule et la copie par l'API de sauvegarde de SQLite, `-wal` compris, même pendant une écriture ; 3. passe la copie en journal `DELETE`, la vérifie (`PRAGMA quick_check`) et la renomme de `.partiel` à son nom.
- Pourquoi : reste de D17 de l'audit de portabilité (23/12/2026) ; copier `detecteur.sqlite` seul perdait sans erreur ce que tenait le `-wal`.

#### `weights_dir(cfg)` — [config.py:826](config.py#L826)

- Reçoit : la configuration. Renvoie : `paths.weights` résolu s'il est renseigné, sinon `paths.models`.
- Pourquoi : les poids des encodeurs (bacpipe, paquets ONNX, BirdNET 3.0) se téléchargent une fois et se partagent entre détecteurs (souvent dans `config/machine.yaml`), alors que `paths.models` garde les têtes de chaque détecteur. Pour Blanci, sans `paths.weights`, rien ne bouge. Lue par les encodeurs à partir du lot 2 du chantier.

## `detecteurs.py` : les détecteurs du template

Un détecteur = un dossier `detecteurs/<Nom>/` (`cibles.yaml`, `detecteur.yaml`, `local.yaml` facultatif, `annotations/`, `audio/`, `data/`). Tous suivent les mêmes règles, Blanci compris : aucun détecteur par défaut, aucun cas à part (n° 228). Un processus travaille sur un seul détecteur, choisi par la variable `KIT_DETECTEUR` (posée par le lanceur `kit <détecteur> <commande>`, [`lanceur.py`](../lanceur.py)) avant tout import, car les cibles sont lues à l'import de `inputs/labels.py` ; un script ou un notebook la pose lui-même (`os.environ.setdefault("KIT_DETECTEUR", "Blanci")` avant d'importer `kit`), la suite de tests aussi (`tests/conftest.py`). `kit <nom> nouveau` crée un détecteur ([`nouveau.py`](../nouveau.py)). N'importe pas `config.py` au chargement (`config` l'importe). N'écrit rien. Tests : [`tests/core/test_detecteurs.py`](../../tests/core/test_detecteurs.py).

#### `DETECTORS_DIR`, `ENV_VAR`, `CONFIG_NAME`, `TARGETS_NAME`, `ANNOTATIONS_NAME`, `LOCAL_NAME` — [detecteurs.py:29](detecteurs.py#L29)

- `detecteurs/` à la racine du dépôt (ou le dossier donné par `KIT_PROJETS`, lu à l'import : l'application sans installation y met les projets de la personne), `KIT_DETECTEUR`, et les noms des fichiers et du dossier d'annotations d'un détecteur (`detecteur.yaml`, `cibles.yaml`, `annotations`, `local.yaml` ; les tests remplacent ce dernier par un nom absent). `DEFAULT_DETECTOR` (`Blanci`) a disparu au n° 228.

#### `COMMANDS`, `check_name(name)` — [detecteurs.py:41](detecteurs.py#L41)

- `COMMANDS` : les noms des commandes de `cli.py`, groupes compris, plus `nouveau`, que le lanceur passe à `kit/nouveau.py` sans importer la CLI (un test vérifie qu'elle leur est égale). Un détecteur ne peut pas porter l'un d'eux, casse ignorée, sinon `kit <nom> …` serait ambigu.
- `check_name` ([detecteurs.py:62](detecteurs.py#L62)) : lève `DetecteurInconnu` si `name` est le nom d'une commande (« renommer son dossier »). Appelée par `detector_dir`, donc au chargement de tout détecteur, par `kit <détecteur> detecteurs` pour chaque dossier listé, et par `nouveau.normalize_name` avant de créer un dossier.

#### `current()` — [detecteurs.py:72](detecteurs.py#L72)

- Renvoie : la valeur de `KIT_DETECTEUR` (nom ou chemin de dossier). Absente ou vide : `DetecteurInconnu` « aucun détecteur choisi : lancer `kit <détecteur> <commande>`, ou poser la variable KIT_DETECTEUR (…) avant d'importer kit », avec la liste des détecteurs. Tout ce qui prend le détecteur du processus par défaut (`detector_dir()`, `local_file()`, `annotations_dir()`, `load_config()`…) lève donc la même erreur sans la variable.
- Avant le n° 228 : sans la variable, `Blanci` (`DEFAULT_DETECTOR`) ; un script, un notebook ou un test qui ne nommait pas son détecteur travaillait donc sur Blanci sans le dire.

#### `detector_dir(name=None)`, `detector_name(name=None)`, `list_detectors()` — [detecteurs.py:97](detecteurs.py#L97)

- `detector_dir` : le dossier du détecteur `name` (défaut : `current()`) : un nom de `detecteurs/`, insensible à la casse, ou un chemin de dossier (contient `/` ou `\`, ou un `Path` ; relatif : au dossier courant). Introuvable : `DetecteurInconnu` (une `ValueError`), qui liste les détecteurs connus ; même erreur pour un dossier au nom d'une commande (`check_name`). La recherche elle-même est dans `_find` ([detecteurs.py:115](detecteurs.py#L115)) : un chemin est résolu (liens, jonctions et lecteurs subst suivis), et un chemin vers un dossier de `detecteurs/` reprend le nom exact du dossier, quelle que soit la casse tapée (`./detecteurs/blanci` → « Blanci »).

- `cli_name(folder)` ([detecteurs.py:148](detecteurs.py#L148)) : le nom à taper après `kit` : celui du dossier en minuscules s'il est dans `detecteurs/` (`kit kwata …`), sinon son chemin entre guillemets (`kit "C:/…/Neuf" …`). Utilisé par `pipeline.dashboard_lines`, le bandeau du tableau de bord (`tableau/page.py`) et le message de fin de `nouveau.create`. Pourquoi (audit de portabilité, F44) : `kit neuf tableau` pour un détecteur créé hors de `detecteurs/` est refusé par le lanceur.
- `detector_name` ([detecteurs.py:138](detecteurs.py#L138)) : le nom de son dossier ; `list_detectors` ([detecteurs.py:97](detecteurs.py#L97)) : les dossiers de `detecteurs/` qui ont un `detecteur.yaml` ou un `cibles.yaml`. `is_default` (est-ce `detecteurs/Blanci` ?) a disparu au n° 228 : plus aucun code ne fait de cas d'un détecteur.

#### `targets_file`, `config_file`, `local_file`, `annotations_dir`, `inside` — [detecteurs.py:160](detecteurs.py#L160)

- `targets_file` : `<dossier>/cibles.yaml` (lu par `inputs/labels.py`) ; `config_file` ([detecteurs.py:165](detecteurs.py#L165)) : `<dossier>/detecteur.yaml` (couche 2 de `load_config`).
- `local_file` ([detecteurs.py:170](detecteurs.py#L170)) : `<dossier>/local.yaml` pour tous les détecteurs, Blanci compris : ce qui est propre à cette machine (où sont l'audio, la base, les stocks quand ils ne sont pas dans le dossier du détecteur ; réglages de l'encodeur). Ignoré par git ; il peut ne pas exister. `annotations_dir` ([detecteurs.py:177](detecteurs.py#L177)) : `<dossier>/annotations` (`ANNOTATIONS_NAME`) pour tous : étiquettes, annotateurs, files d'écoute, en-tête du poste, exports d'annotations versionnés.
- `inside(path, name=None)` ([detecteurs.py:183](detecteurs.py#L183)) : `path` est-il le dossier du détecteur ou dedans (chemins rendus absolus, casse normalisée sous Windows, liens non suivis) ? Un chemin hors du dossier vient de son `local.yaml` (disque externe, autre dossier de la machine) : absent, il veut dire un disque non branché plutôt qu'un détecteur neuf. Appelée par `pipeline._unplugged` (base jamais créée sur un disque débranché) et `annotation/workbench.require_database` (message « disque de données branché ? »).
- Pourquoi : jusqu'au n° 228, Blanci gardait son fichier local `config/local.yaml` et ses annotations `annotations/` à la racine du dépôt (chemins d'avant le template). Depuis, l'ancien `annotations/` est `detecteurs/Blanci/annotations/` (la partition `config/plan/partition_v1.csv` y est devenue `plan/partition_v1.csv`) et son fichier local `detecteurs/Blanci/local.yaml` : chaque détecteur a tout dans son dossier.

## `heures.py` : plages d'heures et fuseau (lot 4 de l'audit de portabilité, 20/12/2026)

Une seule source pour les heures locales : plages qui passent minuit, heure inconnue comptée à part, décalage du site jeu par jeu.

#### `in_hours(hours, ranges)`, `split_ranges(ranges)`, `whole_day(ranges)` — [heures.py](heures.py)

- `in_hours` : vrai pour chaque heure locale décimale (18,5 = 18 h 30) dans l'une des plages `[début, fin[` ; une plage `[a, b]` avec `a > b` passe minuit (`[19, 5]`, cible nocturne) ; heure inconnue (NaN) : faux, ni dans les plages ni hors d'elles. Appelée par `embed.select_recordings`, `selection.negative_mining_candidates` et `phenology_candidates`, `results/activity._hours`.
- `whole_day` : vrai si les plages couvrent les 24 h (alors un filtre d'heures n'écarte rien, pas même un enregistrement sans heure) ; ré-exportée par `embedding/embed.py`.

#### `check_ranges(ranges, where)`, `check_config_ranges(cfg)` — [heures.py](heures.py)

- Bornes numériques dans [0, 24], distinctes ; `ValueError` qui nomme la clé. `check_config_ranges` est appelée par `config.load_config`.

#### `dataset_offsets(cfg)`, `utc_offsets(cfg, datasets)`, `row_offsets(datasets, default, by_dataset)`, `local_datetimes(start_utc, offsets)`, `local_hours(start_utc, offsets)` — [heures.py](heures.py)

- `utc_offsets` : décalage de l'heure locale du site de chaque ligne, `recorder.dataset_utc_offset_h[jeu]`, sinon `recorder.filename_utc_offset_h` (un détecteur à UTC−3 qui reçoit un jeu du Belize : `{belize: -6}`). Noms de jeu comparés en Unicode NFC des deux côtés (`nfc_name`, aussi pour `ingest.filename_tz` et `qc.expected_durations` : X52, lot N-transversal du troisième tour de l'audit de portabilité (22/12/2026)) : une clé collée du Finder de macOS est en NFD.
- `local_datetimes` : heures locales naïves au décalage donné (un nombre, ou une série alignée) ; NaT sans `start_utc`. Lues par `inputs/dataset.local_minutes` et `local_days`, `results/activity.detections_table`, `results/aggregate.rank_points`, `exploration/inventaire.load_recordings`, l'onglet Logits du tableau, `scripts/tirs_pluie_kwata/explorer_logits.py`.
- Limite : `annotation/plan.py`, l'heure affichée par le poste et le paquet, `exploration/explore.py` lisent encore le seul `recorder.filename_utc_offset_h`. `qc.metadata_flags` (`off_campaign`, `clock_off`) et `inventaire.clock_offsets` lisent le décalage par jeu depuis la reprise après relecture du lot 4 (20/12/2026).

## `db.py` : la base SQLite

Définit le schéma de la base du détecteur (chemin `paths.db` : `data/db/detecteur.sqlite` dans son dossier par défaut, ou le chemin absolu de son `local.yaml` ; avant le n° 228, `data/db/blanci.sqlite` à la racine du dépôt pour Blanci), l'ouvre, la migre, et fournit les identifiants. Écrit elle-même : le fichier de la base et son dossier (`connect`), les tables à la migration, et la table `models` (`register_model`). Tout le reste de la base est écrit par les autres dossiers avec la connexion qu'elle renvoie. `next_version` et `register_model` sont testées dans `tests/interfaces/test_service.py`, `recording_id_for` dans `tests/inputs/test_real_format.py` et, avec ses deux modes, dans `tests/core/test_db_ids.py`, `window_id_for` dans `tests/annotation/test_workbench.py`, l'ajout seul des labels dans `tests/inputs/test_ingest.py`.

#### `MIGRATIONS` — [db.py:21](db.py#L21)

- Une liste de 5 scripts SQL, un par version du schéma. Le commentaire en tête donne la règle : ne jamais modifier une entrée publiée, en ajouter une.
- Ce que chaque migration crée, et qui écrit ensuite dans la table (d'après une recherche des `INSERT`, `UPDATE` et `DELETE` dans les `.py` hors tests) :

| Table | Migration | Contenu | Écrite par |
|---|---|---|---|
| `recordings` | 1 | un enregistrement : chemin relatif à `paths.raw`, jeu, site, micro, heure UTC, durée, fréquence, canaux, SHA-256, drapeaux de contrôle qualité (JSON) | `inputs/ingest.py` (ajout, mise à jour), `inputs/qc.py` (mise à jour) |
| `windows` | 1 | une fenêtre : enregistrement, décalage, durée | `embedding/embed.py`, `annotation/workbench.py`, `service.py`, `anuraset/encodage/importer_stock.py`, tous en `INSERT OR IGNORE` |
| `labels` | 1 | un label posé sur une fenêtre, avec annotateur, source et date | `service.py` |
| `models` | 1 | le registre : encodeurs, têtes, seuils, fusions, adoptions, avec leurs paramètres en JSON | `core/db.py` (`register_model`), `embedding/embed.py`, `anuraset/encodage/importer_stock.py` |
| `scores` | 1 | un score par (fenêtre, modèle) | `service.py`, `embedding/embed.py` (logits de classes) |
| `decisions` | 1 | la décision par enregistrement pour un triplet (encodeur, tête, seuil) | `service.py` (seule table où le code supprime des lignes) |
| `imports` | 1, supprimée à la 4 | les fichiers d'annotation déjà importés | plus personne (DECISIONS n° 188) |
| `onsets` | 2 ; clé (enregistrement, cible) à la 9 | les débuts de notes d'un enregistrement pour une cible du détecteur, calculés une fois ; la migration 9 donne à la première cible du `cibles.yaml` du détecteur les lignes calculées avant | `heads/signal_processing.py` |
| `spans`, `intervals` | 3 ; colonne `quality` de `intervals` à la 5 | un extrait écouté, et les intervalles où A. blanci chante dedans (DECISIONS n° 182 et 186) | `service.py` |

- Détail qui ne se voit pas : `labels`, `spans` et `intervals` portent des déclencheurs SQL qui refusent toute modification et toute suppression (`labels are append-only`…). C'est la base elle-même, pas le code Python, qui garantit qu'une annotation n'est jamais écrasée : une correction est une nouvelle ligne.

#### `connect(path)` — [db.py:229](db.py#L229)

- Quand : au début de 44 commandes de `cli.py` (`connect(config_path(cfg, "db"))`), dans le poste d'annotation ([`app._setup`](../annotation/app.py#L221) à chaque rafraîchissement, [`app._export_job`](../annotation/app.py#L1099)), dans les programmes de `anuraset/`, et dans 61 fonctions de tests.
- Reçoit : le chemin de la base. Renvoie : une connexion `sqlite3` prête, schéma à jour.
- Fait : 1. crée le dossier de la base s'il manque, et SQLite crée le fichier s'il manque ; 2. ouvre avec une attente du verrou de 30 s ; 3. rend les lignes lisibles par nom de colonne (`row["version"]`) ; 4. active les clés étrangères ; 5. passe le journal en mode WAL ; 6. appelle `migrate`.
- Pourquoi : `embed` et le poste d'annotation écrivent dans la même base ; on attend le verrou d'écriture plutôt que d'échouer au bout des 5 s par défaut (commentaire du code). Le code ne dit pas pourquoi le mode WAL.
- À savoir : même une commande qui ne fait que lire (`status`) passe par l'étape 1. Si `paths.db` pointe au mauvais endroit, une base vide y est créée : c'est le cas décrit au n° 144, que `project_path` évite.

#### `migrate(con)` — [db.py:299](db.py#L299)

- Quand : à chaque `connect`, seul appelant.
- Reçoit : la connexion. Renvoie : rien ; met le schéma à la dernière version.
- Fait : tant que la version de la base (`PRAGMA user_version`) est sous le nombre de migrations, exécute la migration suivante et le nouveau numéro de version dans une seule transaction (`BEGIN IMMEDIATE … COMMIT`). Si SQLite refuse, annule ; si la version a bougé entre-temps (un autre processus a migré), repart de cette version ; sinon l'erreur remonte.
- Pourquoi (docstring) : un échec ne laisse pas de demi-migration, et deux processus qui ouvrent la base en même temps ne migrent pas deux fois.
- `_user_version(con)` ([db.py:315](db.py#L315)) : lit `PRAGMA user_version`.

#### `model_params(con, model_id, kind=None)` — [db.py:319](db.py#L319)

- Quand : pour relire ce qu'on a rangé sur un modèle ; appelée par `encoder_params` et par quatre fonctions de `service.py` : [`load_head`](../service.py#L880) (paramètres de la tête, dont le dossier où elle est sauvée), [`score_and_decide`](../service.py#L1155) (paramètres de la fusion), [`compute_tokens`](../service.py#L3084) (réglage `resample` du stock), `activity_curves`.
- Reçoit : l'identifiant du modèle, et au besoin sa sorte (`kind`). Renvoie : le dictionnaire relu de `params_json`.
- Fait : une requête sur `models` ; aucune ligne lève `ValueError` (« inconnu dans la table models »).

#### `encoder_params(con, encoder_id)` — [db.py:333](db.py#L333)

- Quand : dès qu'une étape a besoin de la durée de fenêtre, du pas ou de la dimension d'un stock d'embeddings : 20 fonctions, dans `service.py` (8, dont `train_and_register`, `score_and_decide`, `evaluate_frozen`), `annotation/selection.py`, `combination/`, `evaluation/`, `exploration/explore.py`.
- Reçoit : l'identifiant du stock. Renvoie : les paramètres rangés par `embed`.
- Fait : `model_params` avec `kind="encoder"` ; si l'encodeur est inconnu, l'erreur dit quoi faire : « lancer `kit <détecteur> embed` ».
- Détail : ces lignes ne sont pas écrites par `register_model` mais par `embedding/embed.py`, avec ses propres requêtes (`_register_identity`, `register_encoder`).

#### `register_model(con, model_id, kind, name, version, params, sha256=None)` — [db.py:343](db.py#L343)

- Quand : à la fin d'un entraînement ou d'une adoption ; appelée par [`service.train_and_register`](../service.py#L405) (sortes `head` puis `threshold`), [`service.train_fusion`](../service.py#L2799) (`fusion`) et [`service.adopt_head`](../service.py#L3238) (`adoption`).
- Reçoit : l'identifiant, la sorte, le nom, la version, les paramètres. Écrit : une ligne de `models`, puis valide (`commit`).
- Détail : si l'identifiant existe déjà, seuls `params_json` et `sha256` sont remplacés ; la sorte, le nom, la version et la date de création restent ceux de la première écriture.

#### `next_version(con, kind, name)` — [db.py:362](db.py#L362)

- Quand : juste avant d'enregistrer une nouvelle tête ; un seul appelant, [`service.train_and_register`](../service.py#L405), avec `kind="head"` et `name` = l'identifiant de l'encodeur. Les têtes sont donc numérotées par encodeur.
- Reçoit : la sorte et le nom. Renvoie : `v1`, `v2`…
- Fait : lit les versions déjà en base pour ce couple, garde celles de la forme `v<nombre>`, renvoie le plus grand numéro plus un. Rien n'est effacé : les versions précédentes restent en base (docstring).

#### `recording_id_for(path, mode="name")` — [db.py:413](db.py#L413)

- Quand : à l'inventaire, pour chaque fichier ([`inputs/ingest.describe_recording`](../inputs/ingest.py#L837)) ; à l'import d'annotations faites sur une autre machine (`service._import_set`), quand le fichier reçu ne donne pas l'identifiant.
- Reçoit : un chemin. Renvoie : 16 caractères hexadécimaux.
- Fait : `recording_key` réduit le chemin au nom du fichier, sans dossier ni extension, en minuscules ; l'identifiant est le début du SHA-256 de ce nom.
- Pourquoi (docstring de `recording_key`) : `<série>_<AAAAMMJJ>_<HHMMSS>` est unique pour un enregistreur et survit à la copie sur un autre disque, à une réorganisation des dossiers et au passage WAV ↔ FLAC. Conséquence : deux fichiers de même nom dans deux dossiers ont le même identifiant ; c'est l'inventaire qui tranche entre déplacement, doublon et conflit.
- `recording_key(path, mode="name")` ([db.py:390](db.py#L390)) : la partie « nom du fichier » ci-dessus ; accepte les `\` de Windows. Appelée par `recording_id_for`, et par `inputs/ingest.ingest` et `inputs/externes` pour comparer des chemins.
- Template (02/12/2026) : `mode` = `recorder.recording_id` (`recording_id_mode(cfg)`, [db.py:380](db.py#L380), `ValueError` hors de `RECORDING_ID_MODES`). `name` (défaut, Blanci) : la règle ci-dessus, inchangée (testé contre les identifiants d'avant). `path` : le chemin relatif à `paths.raw`, sans extension, en minuscules, séparateurs « / », en Unicode NFC, même hachage. Pourquoi : un AudioMoth nomme ses fichiers `AAAAMMJJ_HHMMSS`, le même sur chaque carte ; le NFC rend le même identifiant à un dossier accentué lu sous macOS (NFD) et sous Windows. Limite : en mode `path`, un fichier déplacé de dossier devient un autre enregistrement.

#### `window_id_for(recording_id, offset_s, dur_s=3.0)` — [db.py:424](db.py#L424)

- Quand : chaque fois qu'une fenêtre est créée ou retrouvée : à l'encodage ([`embed.embed_recordings`](../embedding/embed.py#L448)), au poste d'annotation (`workbench._window_ids`, position des candidats de la file), pour les baselines (`heads/baselines.evaluation_windows`), la calibration du contrôle qualité (`evaluation/qc_calibration._span_grid`) et l'exploration (`explore.py`).
- Reçoit : l'identifiant de l'enregistrement, le décalage et la durée en secondes. Renvoie : `<enregistrement>:<décalage>` pour une fenêtre de 3 s, `<enregistrement>:<décalage>/<durée>` pour toute autre durée (deux décimales).
- Pourquoi (DECISIONS n° 65) : sans la durée, une fenêtre de 5 s et une annotation de 3 s au même décalage partageaient une ligne de `windows`, et la seconde héritait de la durée de la première. Les fenêtres de 3 s gardent la forme d'origine pour que les identifiants déjà en base ne changent pas ; c'est le rôle de la constante `LEGACY_WINDOW_S` ([db.py:421](db.py#L421)).

#### `utc_now()` — [db.py:436](db.py#L436)

- Quand : pour dater tout ce qui s'écrit : extraits annotés et labels posés en bloc (`service.append_span`, `service._import_set`, `append_labels_bulk`), modèles (`register_model`, `embed.register_encoder`), décisions (`service.score_and_decide`), débuts de notes (`signal_processing.store_onsets`), jeu gelé (`inputs/frozen.freeze`).
- Renvoie : l'heure UTC en texte, à la seconde, sous la forme `2026-11-10T14:03:00Z`.

## `locate.py` : retrouver un enregistrement sur les disques

La base garde le chemin de chaque enregistrement relatif à la racine du disque utilisée à l'inventaire. Ce fichier essaie ce chemin sous plusieurs racines jusqu'à trouver le fichier (DECISIONS n° 195). Lit : l'existence de fichiers sur les disques, la liste des disques, `racines_audio.txt`. Écrit : seulement `racines_audio.txt`, à côté de la base (`remember_root`) ; jamais sur les disques des enregistrements. Utilisé par le poste d'annotation, le paquet d'écoute, trois scripts et `documentation/tableau-de-bord/poste.py`. Tests : [`tests/core/test_locate.py`](../../tests/core/test_locate.py).

#### `locate(rel, raw, extra=(), renamed=None, audio=None, refused=None)` — [locate.py:263](locate.py#L263)

- Quand : au poste, pour le candidat affiché et pour le suivant, chargé d'avance ([`app.main`](../annotation/app.py#L1858)) ; en fabriquant un paquet d'écoute ([`paquet.build_package`](../annotation/paquet.py#L202)) ; dans les scripts de contrôle qualité.
- Reçoit : le chemin relatif de la base, `paths.raw`, les racines collées à la main (`extra`), la table des dossiers renommés (`audio.renamed`). Renvoie : le chemin complet du fichier, ou `None` s'il n'est nulle part.
- Fait : 1. `variants` donne les noms possibles ; 2. pour chaque racine de `candidate_roots`, dans l'ordre, teste chaque nom ; 3. au premier fichier trouvé, sa racine passe en tête de `_FOUND` et le chemin est renvoyé.
- Détail : `_FOUND` ([locate.py:29](locate.py#L29)) est une liste gardée en mémoire le temps du processus. Après un premier succès, un seul test d'existence suffit pour les fichiers suivants du même disque. À l'inverse, un fichier absent de partout fait parcourir tous les disques à chaque appel.
- `candidate_roots(raw, extra)` ([locate.py:125](locate.py#L125)) : donne les racines une à une, sans doublon : celles qui ont déjà marché, `raw`, `extra`, puis les disques branchés, puis les dossiers de premier niveau de chaque disque. Les disques ne sont listés que si les racines connues n'ont pas suffi.
- `_children(root)` ([locate.py:118](locate.py#L118)) : les sous-dossiers d'un disque, triés, sans ceux qui commencent par un point ; une liste vide si le disque est illisible.
- Lot 12b de l'audit de portabilité (21/12/2026) (S95) : `candidate_roots` donne toujours `raw` en premier, puis les secours dans l'ordre du dernier qui a servi ; `paths.raw` n'entre plus dans `_FOUND` (avant : un seul fichier lu sur une copie la mettait en tête pour tous les suivants).
- Reste de S95 (23/12/2026) : avec `audio` (f_e et durée de l'inventaire, `workbench.recording_audio`), un fichier hors de `raw` n'est pris que si `same_audio` l'accepte, les autres vont dans `refused`, que le poste et le paquet nomment. Sans `audio`, ou f_e ou durée absente de la base : pas de contrôle, comme avant.

#### `stored_file(raw, rel, renamed=None)` — [locate.py:159](locate.py#L159)

- Quand : pour lire l'audio sous `paths.raw` seulement, sans parcourir les disques : `inputs/qc.check_recordings`, `annotation/selection.export_clips`, `exploration/explore.read_recording` et `read_segment`. L'encodage et les relectures des enregistrements encodés passent par `RecordingFinder`.
- Fait : essaie sous `raw` le nom en base, puis ceux de `variants` ; rien de présent (ou aucun dossier renommé) : `raw/<nom en base>`, sans test d'existence. Depuis le lot N-transversal du troisième tour de l'audit de portabilité (22/12/2026), X50 : ces lectures ouvraient `raw/<nom en base>` et échouaient sur un dossier de `audio.renamed` que l'encodage trouvait.

#### `RecordingFinder(raw, renamed=None, known=None)` — [locate.py:192](locate.py#L192)

- Quand : une instance par passage, appelée pour chaque enregistrement par l'encodage (`find` dans `embedding/embed._embed`) et par les relectures : `service.compute_tokens`, `heads/signal_processing.compute_onsets`, `heads/baselines.read_windows` (baselines, portes, détecteurs), `evaluation/qc_calibration.calibration_indices`.
- Reçoit, à l'appel : le chemin en base, sa f_e et sa durée ; sans elles, celles de `known` ; sans `known`, rien n'est pris hors de `raw`. Renvoie : le fichier sous `raw` (nom en base, puis `variants`), sinon à la racine d'un disque branché si `same_audio` l'accepte, sinon `raw/<nom en base>`, dont l'ouverture échouera.
- Détail : les disques sont listés une fois, au premier fichier absent de `raw`, et le dernier qui a servi passe devant. Un verrou protège ce rangement : `compute_onsets` l'appelle depuis plusieurs fils. `outside` compte les lectures hors de `raw` (la commande les dit), `last_root` est la dernière racine qui a servi (`embed` s'arrête si elle a disparu).
- Pourquoi : reprise de X50 après relecture (22/12/2026). La recherche d'`embed` lui était propre ; un corpus réparti sur deux disques s'encodait, puis les relectures ne trouvaient que celui de `paths.raw` (Blanci : 568 des 859 enregistrements écoutés ne sont que sur le second).
- `same_audio(path, sample_rate, duration_s)` ([locate.py:171](locate.py#L171)) : même f_e et même durée, à 0,05 s près, qu'à l'inventaire (S95). `inventory_audio(con)` ([locate.py:185](locate.py#L185)) : `known`, lu dans `recordings`. `check_present(files, raw, consequence)` ([locate.py:249](locate.py#L249)) : `ValueError` qui compte les fichiers absents et nomme le premier, avant un calcul qui les demande tous (`compute_tokens`, `read_windows`).

#### `variants(rel, renamed=None)` — [locate.py:144](locate.py#L144)

- Quand : chaque fois qu'un fichier audio est cherché ; appelée par `locate`, `stored_file`, `RecordingFinder`, par [`app._missing_recording`](../annotation/app.py#L1360) et par `inputs/ingest._vanished`.
- Reçoit : le chemin relatif et `audio.renamed` (ancien dossier → nouveau dossier). Renvoie : une liste, le chemin d'origine d'abord, puis le même chemin sous chaque nouveau nom dont l'ancien est le début du chemin.
- Pourquoi : les dossiers ont été renommés à la copie sur les disques du stage, et la base garde le chemin d'origine (commentaire de `detecteurs/Blanci/detecteur.yaml`, section `audio.renamed`). Les `\` sont remplacés par des `/` avant la comparaison, qui se fait en Unicode NFC (`heures.nfc_name`) : une clé collée du Finder de macOS, en NFD, était ignorée sans un mot.

#### `mounted_disks()` — [locate.py:102](locate.py#L102)

- Quand : appelée par `candidate_roots` et par `RecordingFinder`, qui dresse la liste une fois, au premier fichier absent de `paths.raw`.
- Renvoie : la liste des disques branchés. Sous Windows : `D:/` à `Z:/`, pour les seules lettres que garde `_local_drive_letters`. Ailleurs : les sous-dossiers de `/media/<utilisateur>`, `/run/media/<utilisateur>` et `/mnt`, précédés de ceux de `/Volumes` sur Mac ; un dossier absent est ignoré.
- `_local_drive_letters()` ([locate.py:59](locate.py#L59)) : demande à Windows les lettres attribuées (`GetLogicalDrives`) et ne garde, de D à Z, que les lecteurs amovibles, fixes ou virtuels en mémoire (`GetDriveTypeW` ∈ `_LOCAL_DRIVE_TYPES` = 2, 3, 6). Pourquoi (commentaire) : tester un fichier sur un partage réseau de l'ONF coûte une demi-seconde, et sonder ces lettres prenait 15 s.
- `on_network(path)` ([locate.py:78](locate.py#L78)) : le chemin est-il sur un partage réseau ? Windows : chemin UNC ou lecteur réseau (`GetDriveTypeW`) ; ailleurs : système de fichiers du point de montage (`NETWORK_FILESYSTEMS`, lu par `psutil`). Lit le type du lecteur, jamais le partage ; dans le doute, non. Appelée par `config.config_warnings` (B35).

#### `remembered_roots(db)` et `remember_root(db, root)` — [locate.py:37](locate.py#L37)

- Quand : au poste d'annotation seulement. `remembered_roots` à chaque rafraîchissement ([`app._recordings_root`](../annotation/app.py#L1354)), pour donner `extra` à `locate`. `remember_root` quand l'annotateur colle un dossier dans le champ « Dossier des enregistrements » et que le fichier cherché s'y trouve ([`app._missing_recording`](../annotation/app.py#L1360)).
- Reçoivent : le chemin de la base. `remembered_roots` renvoie la liste des dossiers retenus (vide si le fichier n'existe pas) ; `remember_root` ([locate.py:45](locate.py#L45)) réécrit le fichier avec le nouveau dossier en tête, sans doublon.
- `remembered_file(db)` ([locate.py:32](locate.py#L32)) : le fichier en question, `racines_audio.txt` dans le dossier de la base. Hors git et propre à chaque poste (docstring).

## `audio.py` : décoder, rééchantillonner, découper

Lit des fichiers audio avec `soundfile`. N'écrit rien et ne calcule jamais de spectrogramme : chaque encodeur calcule le sien (docstring). Utilisé par l'encodage, les débuts de notes, les jetons, les baselines et l'exploration. Tests : [`tests/core/test_audio.py`](../../tests/core/test_audio.py) et `tests/inputs/test_flags_and_channel.py`.

#### `load_audio(source, channel="mean")` et `pick_channel(wav, channel)` — [audio.py:68](audio.py#L68), [audio.py:21](audio.py#L21)

- Quand : pour lire un enregistrement entier avant un calcul : `prepare` dans [`embed.embed_recordings`](../embedding/embed.py#L448) (encodage), `prepare` dans [`signal_processing.compute_onsets`](../heads/signal_processing.py#L403) (débuts de notes), [`service.compute_tokens`](../service.py#L3084), `exploration/explore.read_recording`, `anuraset/encodage/jetons.py`.
- Reçoit : un chemin ou un fichier déjà en mémoire, et le canal : `0`, `1`… ou `"mean"`. Renvoie : `(signal, fréquence d'échantillonnage)`, le signal en `float32` à une dimension, à la fréquence du fichier.
- Fait : lit tout le fichier, puis `pick_channel` : `"mean"` renvoie la moyenne de **toutes** les pistes ; un fichier mono est renvoyé tel quel, quel que soit `channel` ; sinon la piste demandée (0, 1, 2…, aussi en texte « 2 »), ou `MissingTrack` (une `ValueError`) si le fichier ne l'a pas : `embed` la compte « piste absente », pas illisible (S67 de l'audit de portabilité).
- `pick_channel` est la lecture partagée d'une piste (F60) : l'encodage, les baselines, les détecteurs sans encodeur et les portes (`heads/baselines.read_windows`), `qc-calibrate`, les extraits exportés (`annotation/workbench.read_clip`) la lisent tous ; avant, la moyenne était celle des pistes 0 et 1 hors de l'encodage, et les baselines sans `--channels` lisaient la piste 0.
- Pourquoi (docstring, DECISIONS n° 50) : les Song Meter du projet enregistrent deux micros, à 6 et 18 dB de gain ; les moyenner « mélange deux points d'écoute » et hérite des saturations du micro le plus amplifié. La configuration lit donc le canal 0 (`audio.channel: 0`). Le n° 54 corrige le n° 50 sur un point : l'écart entre les deux micros est inconnu.
- À savoir : la valeur par défaut de la fonction est `"mean"`, mais les commandes passent `cfg["audio"]["channel"]`, qui vaut `0`.
- Lot 11a de l'audit de portabilité (21/12/2026) (B9) : un fichier à plusieurs pistes est lu par blocs de `BLOCK_FRAMES` trames (`sf.SoundFile.blocks`), dont seule la piste voulue est gardée : un hydrophone à 4 pistes à 96 kHz en fichiers d'1 h ne tient plus les 4 pistes en float32 (5,5 Go) pour n'en garder qu'une. Mêmes valeurs qu'une lecture entière ; un fichier mono est lu d'un bloc, comme avant ; une piste absente lève `MissingTrack` avant toute lecture.
- `load_slice(source, start, stop, channel="mean")` ([audio.py:101](audio.py#L101)) : les trames `start` à `stop` d'une piste, sans lire le reste, mêmes valeurs que `load_audio(…)[0][start:stop]` ; pour l'encodage par tranches des très longs fichiers (`embed.sliced_windows`, B9). Fichier plus court que son en-tête : `SoundFileRuntimeError`.
- Autres projets (01/01/2027) : `finite(wav)` ([audio.py:41](audio.py#L41)) remplace par 0 un échantillon NaN ou infini (WAV en virgule flottante abîmé ou mal exporté) ; `load_audio`, `load_slice` et le contrôle audio (`inputs/qc.py`) y passent tous. Avant, un seul NaN rendait toute la fenêtre NaN dans le stock et scikit-learn refusait d'apprendre sur le projet entier. Un son codé en entiers n'en a jamais : rien ne change pour lui.
- `invalid_fraction(source, channel=0)` ([audio.py:54](audio.py#L54)) : part des échantillons d'une piste qui ne sont pas des nombres (« mean » : moyenne des parts de toutes les pistes), lue par blocs ; 0 sans rien lire pour un son qui n'est pas en virgule flottante. L'encodage s'en sert quand il fait lui-même le contrôle audio, car `load_audio` rend un son déjà corrigé. Remplacer ne veut pas dire accepter : un fichier qui en a trop est écarté par le contrôle audio (`INVALID_MAX`, fiche de `qc_indices` dans `inputs/FONCTIONS.md`).

#### `resample(wav, sr, target_sr)` — [audio.py:124](audio.py#L124)

- Quand : pour amener le son à la fréquence qu'attend un calcul : [`embed.encoder_windows`](../embedding/embed.py#L307) (l'enregistrement entier, avant la découpe), [`BaseEncoder._prepare`](../embedding/encoders/base.py#L68) (un lot de fenêtres, si elles ne sont pas déjà à la fréquence de l'encodeur), `heads/baselines.window_features`, `heads/detectors/base.read_evaluation_audio`, `exploration/explore_plots.listen`.
- Reçoit : un signal ou un lot de fenêtres, sa fréquence, la fréquence voulue. Renvoie : le signal rééchantillonné, en `float32`.
- Fait : si les deux fréquences sont égales, rend le signal sans calcul ; sinon `scipy.signal.resample_poly` avec le rapport réduit par le PGCD (48 000 → 32 000 Hz : facteur 2/3), le long du dernier axe. Le filtre anti-repliement est celui de scipy.
- Détail : dans un lot, chaque fenêtre est traitée comme si elle était seule (docstring, vérifié par un test de `test_audio.py`).

#### `cut_windows(wav, sr, windows)` — [audio.py:133](audio.py#L133)

- Quand : juste après la lecture, pour donner à l'encodeur un tableau de fenêtres : [`embed.encoder_windows`](../embedding/embed.py#L307), `embed.embed_recordings` (fenêtres à la fréquence d'origine pour les portes du traitement du signal), `anuraset/encodage/jetons.py`.
- Reçoit : le signal, sa fréquence, une liste de `(décalage, durée)` en secondes. Renvoie : un tableau `(nombre de fenêtres, échantillons par fenêtre)`.
- Fait : vérifie que toutes les fenêtres ont la même durée (sinon `ValueError`), puis copie chaque morceau dans un tableau de zéros : une fenêtre qui dépasse la fin du fichier est complétée par du silence.
- Détail : une liste vide lève la même `ValueError`, avec le message « fenêtres de durées différentes : [] ».

## `ahead.py` : préparer en avance

Une seule fonction. Ne lit et n'écrit rien elle-même : elle fait tourner la fonction qu'on lui donne dans des fils à part. Utilisée par l'encodage, le contrôle qualité, les débuts de notes et `scripts/son_etouffe/qc_deux_pistes.py`. Test : `test_ahead_keeps_the_order_and_raises_in_turn`, rangé dans `tests/embedding/test_embed.py`.

#### `ahead(items, prepare, ahead=2, workers=1)` — [ahead.py:15](ahead.py#L15)

- Quand : dans les boucles qui lisent beaucoup de fichiers. [`embed.embed_recordings`](../embedding/embed.py#L448) l'importe sous le nom `read_ahead` et garde les valeurs par défaut : un fil, deux enregistrements d'avance. [`inputs/qc._read_tracks`](../inputs/qc.py#L1042), [`signal_processing.compute_onsets`](../heads/signal_processing.py#L403) et `qc_deux_pistes.measure` passent `2 * workers` d'avance et `workers` fils (`kit <détecteur> qc` : 4 fils par défaut, donc 8 d'avance).
- Reçoit : les éléments à traiter, la fonction `prepare` à appliquer à chacun, l'avance, le nombre de fils. Renvoie : un itérateur de `(élément, prepare(élément))`, dans l'ordre de départ.
- Fait : 1. soumet chaque élément à un groupe de fils (nommés `blanci-lecture`) ; 2. dès qu'il y a plus de `ahead` éléments en attente, rend le plus ancien, en attendant son résultat s'il n'est pas prêt ; 3. à la fin, rend ceux qui restent ; 4. si la boucle de l'appelant s'arrête avant la fin, annule ce qui n'a pas commencé et attend ce qui tourne.
- Détails : avec `ahead=0`, chaque élément est préparé à son tour. Une exception de `prepare` ne sort pas du fil : elle remonte dans la boucle de l'appelant au moment où son élément devait être rendu. Les `prepare` du projet attrapent eux-mêmes l'erreur de lecture et renvoient `None` ou un résultat marqué en échec.
- Pourquoi (docstring du fichier) : lire un fichier audio et calculer sur le signal avec numpy ou scipy relâche le verrou de Python ; ces étapes tournent donc vraiment pendant que le fil principal fait tourner l'encodeur ou écrit dans la base.

## `reglages.py` : écrire un choix dans un `detecteur.yaml`

L'application (n° 225) écrit dans le `detecteur.yaml` du projet ce qu'on valide à chaque étape. Ces fichiers sont écrits et commentés à la main : le module change la seule ligne de la clé, sans relire puis réécrire tout le fichier. Appelé par `application/donnees.py` et par `application/projets.create_project`. Tests : [`tests/core/test_reglages.py`](../../tests/core/test_reglages.py).

#### `write_settings(path, values, raison=None, when=None, mark=())` — [reglages.py:264](reglages.py#L264)

- Quand : à chaque « Valider » d'une page de l'application (`donnees.save`, après `check_values`).
- Reçoit : le fichier, les clés pointées et leurs valeurs (`{"pipeline.encoders": ["birdnet"]}`), la raison et la date du choix ; `mark` : les clés à marquer comme choisies même si leur valeur ne change pas. Renvoie : une ligne par clé changée (« pipeline.encoders : [birdnet] → [birdnet, perch_v2] »), liste vide si aucune valeur ne change.
- Écrit : le fichier, par un fichier temporaire à côté remplacé d'un coup (un plantage n'en laisse jamais la moitié). Rien à changer ni à marquer : fichier pas touché.

#### `updated_text(text, values, raison=None, when=None, source="detecteur.yaml")` — [reglages.py:218](reglages.py#L218)

- Renvoie : le texte modifié, sans rien écrire. Pour chaque clé, `_set` descend les sections (`_find_key`, `_child_level`, `_block_end`), puis `_replace` change la ligne (commentaire de fin de ligne gardé) ou `_insert` ajoute la clé à la fin de sa section, ou la section à la fin du fichier. Fins de ligne et marque d'ordre d'octets gardées.
- Garde-fou : le texte produit est relu en YAML et doit donner les réglages d'avant, aux clés écrites près ; sinon `ValueError`, rien n'est écrit. Un fichier que le kit refuse de lire (`config.parse_yaml` : YAML illisible, titre écrit deux fois ; pas en UTF-8) n'est jamais réécrit : l'erreur le nomme (`source`). Une section écrite entre guillemets (`"pipeline":`), que le module ne reconnaît pas, était ajoutée une seconde fois : refusée depuis le 26/12/2026.
- Limites : une section écrite en ligne (`qc: {exclude: []}`) est refusée. Une valeur écrite sur plusieurs lignes est remplacée par une seule : ses lignes de commentaire remontent au-dessus de la clé, les commentaires de fin de ses lignes sont perdus.

#### `MARK`, `choice_comment(raison=None, when=None)`, `chosen_in_application(path, dotted)` — [reglages.py:41](reglages.py#L41), [reglages.py:212](reglages.py#L212), [reglages.py:308](reglages.py#L308)

- `choice_comment` : la ligne posée au-dessus de la clé, « # Choisi dans l'application le JJ/MM/AAAA : <raison>. » ; un nouveau choix la remplace, les lignes ne s'empilent pas.
- `chosen_in_application` : la clé porte-t-elle cette marque ? Distingue un choix validé d'un réglage d'origine, pour ce qu'une page coche d'avance (`donnees.py`). Fichier absent ou illisible : faux.

#### `format_value(value)` — [reglages.py:45](reglages.py#L45)

- Renvoie : la valeur en YAML sur une ligne (`[birdnet, perch_v2]`, `0.9`, `null`) ; `ValueError` si elle ne tient pas sur une ligne.

## `ports.py` : le port d'une page Streamlit

Pourquoi : sous Windows, plusieurs serveurs Streamlit écoutent le même port sans erreur, et le navigateur arrive chez l'un d'eux. Reproduit le 24/12/2026 (Streamlit 1.59.1) avec deux détecteurs synthétiques et les vraies commandes : deux `annotate`, puis un `annotate` et un `tableau`, écoutaient ensemble 8501 ; des écoutes pouvaient aller dans la base de l'autre projet. Utilisé par `cli.annotate`, `tableau/lancement.open_dashboard`, `application/__main__.main` et `application/pages._open_poste`. Tests : [`tests/core/test_ports.py`](../../tests/core/test_ports.py).

#### `reserved(ports, asked=None)`, `PortPris` — [ports.py:144](ports.py#L144), [ports.py:47](ports.py#L47)

- Se lit `with reserved(candidates(dossier), port_demandé) as port:` ; le serveur se lance dans le bloc. Donne le premier port libre de la liste, ou `asked` (`--port`) s'il est donné, et le tient jusqu'à la sortie du bloc.
- `PortPris` : `asked` est tenu (jamais remplacé en silence) ou hors de 1 à 65535, ou aucun port n'est libre. Le port 0 est refusé aussi : le système en choisirait un autre et l'adresse annoncée serait fausse. Les commandes affichent le message et sortent en code 1.
- Deux lancements au même moment : un serveur met plusieurs secondes à écouter, et son port semble libre pendant ce temps. `_claim` ([ports.py:114](ports.py#L114)) prend donc d'abord un verrou de fichier (`~/.kit/ports/<port>.lock`, déplacé par `KIT_PORTS` dans les tests), puis essaie le port. Le système rend le verrou à la mort du lanceur, même tué ; les fichiers, vides, restent. Dossier impossible à écrire : l'essai du port seul, pour ne jamais empêcher d'annoter.
- Limite, reproduite le 25/12/2026 : le verrou est tenu par le lanceur, pas par le serveur. Si le lanceur seul est tué (par exemple dans le Gestionnaire des tâches) pendant les quelques secondes où son serveur démarre, le verrou est rendu alors que personne n'écoute encore ; le projet suivant prend le même port, et les deux serveurs l'écoutent ensemble sans erreur. Cas rare. L'arrêt du poste depuis l'application n'est pas concerné : il arrête aussi le serveur.
- Limite : un programme étranger au kit, ou un autre compte de la machine, ne voit pas ces verrous ; s'il prend le port pendant les quelques secondes où le serveur démarre, rien ne le détecte.

#### `candidates(folder, page="")`, `own_port(folder, page="")` — [ports.py:137](ports.py#L137), [ports.py:130](ports.py#L130)

- `candidates` : 8501, puis le port du projet, puis les 49 suivants. 8501 d'abord, car le navigateur garde les réglages d'écoute (volume, gain) par adresse : un poste ouvert seul retrouve les siens, comme avant.
- `own_port` : entre 20000 et 29999, tiré du chemin du dossier (CRC-32), donc le même à chaque fois ; `page="tableau"` donne un autre port au tableau du même projet. Limite : deux projets peuvent tomber sur le même port (1 chance sur 10 000 par paire) ; le second prend alors le suivant.
- Limite : un projet ouvert tantôt seul (8501), tantôt en second (son port) a deux jeux de réglages d'écoute, un par adresse.
- Limite, observée le 24/12/2026 dans un navigateur : un onglet du projet Un resté ouvert sur 8501 après l'arrêt de son poste passe tout seul au projet Deux, ouvert ensuite sur 8501, sans rechargement et avec l'annotateur déjà choisi. Les écoutes validées ensuite iraient dans la base de Deux. La page montre bien le titre et les extraits de Deux, mais le changement peut passer inaperçu. C'était déjà le cas avant ce module, et cela vient du choix de garder 8501 pour un poste seul : fermer l'onglet avec le lanceur.

#### `is_free(port)` — [ports.py:51](ports.py#L51)

- Vrai si personne n'écoute le port, à aucune adresse. L'essai prend le port en exclusivité et en double pile (« :: » qui couvre aussi l'IPv4), comme Streamlit. Avant le 24/12/2026, l'application essayait l'IPv4 et l'IPv6 séparément : sous Windows, cela disait libre le port d'un vrai poste.
- Un port quitté à l'instant est libre, donc un poste rouvert aussitôt garde son adresse. macOS et Linux : essai de connexion en plus (`_answers`) ; non essayé sur ces systèmes.

#### `free_port(first=APPLICATION_PORT, tries=TRIES)`, `poste_port(folder)` — [ports.py:166](ports.py#L166), [ports.py:172](ports.py#L172)

- Un port libre et non réservé, sans le garder. `poste_port` : celui que l'application annonce avant de lancer `kit <projet> annotate --port <port>`, qui le réserve alors ; jamais 8501.

## `__init__.py`

Une docstring qui présente le dossier, aucun code, aucun import : on écrit toujours `from kit.core.db import connect`, jamais `from kit.core import connect`.

## Écarts relevés

Signalés, pas corrigés.

1. **`__init__.py` ne cite pas `locate`.** Sa docstring liste `config`, `db`, `audio`, `ahead` ; `locate.py` manque. À l'inverse, ni `README.md` ni `kit/README.md` ne citent `ahead.py` (ils parlent de réglages, base, lecture de l'audio, recherche sur les disques).
2. **Sortes de modèles.** Le commentaire de la colonne `models.kind` ([db.py:67](db.py#L67)) dit « encoder, head, fusion, threshold ». `service.adopt_head` y range aussi la sorte `adoption`.
3. **Drapeaux de `recordings.qc_flags`.** Le commentaire du schéma ([db.py:34](db.py#L34)) dit « rain, saturation, muffled, silent, indices ». La docstring de `inputs/qc.py` dit que le contrôle ne signale ni la pluie ni la saturation (DECISIONS n° 174). Confirmé dans la [fiche de `inputs/`](../inputs/FONCTIONS.md) : le code n'écrit jamais de clé `saturation`, et `rain` n'existe que dans la liste `annotated` posée à l'écoute ; cette fiche donne le tableau des clés réellement écrites.
4. **Trois recherches de fichier.** `locate` (poste, paquet d'écoute, scripts) essaie aussi les racines collées à la main et un niveau de dossiers sous chaque disque ; le poste et le paquet lui donnent f_e et durée à contrôler, pas les scripts ni l'exploration. `RecordingFinder` (`embed`, `tokens`, `onsets`, `baselines`, `detector-bench`, `upstream-bench`, `qc-calibrate`) essaie `paths.raw`, puis la racine des disques, avec ce contrôle. `stored_file` (`qc`, `clips-export`, exploration) ne lit que `paths.raw` : une copie sur un autre disque n'y est pas vue.
5. **Lecteurs réseau filtrés deux fois** : réglé le 22/12/2026, `embed._local_disks` est supprimée ; `mounted_disks` les écarte déjà (`_LOCAL_DRIVE_TYPES`).
6. **Docstring de `locate.py` et Linux.** Elle cite `/media/<moi>/*` et `/mnt/*` ; le code essaie aussi `/run/media/<moi>/*`, et essaie ces trois dossiers sur Mac également, après `/Volumes`.
7. **`db.py` renvoie à « §13.3 » et « §13.7 ».** Ces numéros sont ceux de `documentation/old/feuille-de-route-V4.md` (« 13.3 Schéma SQLite », « 13.7 Règles pour l'agent »), un document rangé dans `old/`.
8. **`load_audio` n'est pas le seul lecteur d'audio.** Malgré le rôle annoncé du fichier, le contrôle qualité (`qc.audio_qc`), l'inventaire, le poste (`workbench.py`), le paquet, les baselines, `evaluation/anuraset.py`, `evaluation/qc_calibration.py` et `explore.read_segment` appellent `soundfile` directement (lecture des deux pistes, ou lecture partielle d'un segment).
9. **Fonctions publiques sans appelant extérieur.** `migrate`, `recording_key`, `candidate_roots` et `remembered_file` ne sont appelées que depuis leur propre fichier. Aucune fonction de `core/` n'est sans appelant.
10. **Relevé en passant, à reprendre dans la fiche de `cli.py`.** `kit/README.md` présente `service.py` comme le seul point d'entrée de la CLI ; `cli.py` appelle pourtant directement `connect`, `inputs/ingest.ingest`, `qc.check_recordings`, `embed.embed_recordings` et `signal_processing.compute_onsets`.
