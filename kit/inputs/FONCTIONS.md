# `kit/inputs/` : le code fonction par fonction

Fiche vérifiée le 10/11/2026 sur le commit `9473508` du dépôt public (`git log -1 --format=%h`), arbre de travail sans modification dans ce dossier (`qc.py` et `ingest.py` relus juste avant d'écrire). Pour savoir si elle est périmée : `git diff --stat 9473508 -- kit/inputs` ; une sortie vide veut dire que le code de ce dossier n'a pas bougé.

`inputs/` est l'étape 1 : 7 fichiers, 3 954 lignes. Il range les enregistrements en base, pose les drapeaux de contrôle qualité, définit les labels, et fabrique les jeux d'apprentissage à partir des annotations.

| Fichier | Lignes | Rôle |
|---|---|---|
| [`ingest.py`](ingest.py) | 633 | l'inventaire : un fichier audio → une ligne de `recordings` ; l'arborescence d'un détecteur du template en un clic |
| [`qc.py`](qc.py) | 1 070 | les drapeaux : qui est écarté du corpus, et pourquoi ; contrôles au choix de chaque détecteur |
| [`externes.py`](externes.py) | 728 | les bases annotées reçues (tables Raven, CSV) rangées comme des extraits écoutés |
| [`labels.py`](labels.py) | 413 | la liste des labels, la lecture des commentaires, les tableaux d'un outil externe |
| [`dataset.py`](dataset.py) | 743 | des annotations aux fenêtres étiquetées (écoutées seulement), folds |
| [`frozen.py`](frozen.py) | 97 | le jeu gelé (jeu de test) |
| [`__init__.py`](__init__.py) | 8 | une docstring, aucun code |

## La chaîne

Lecture : `a → b` veut dire « `a` appelle `b` » ; un point-virgule sépare les appels successifs d'une même fonction. Les noms sans préfixe sont dans `inputs/`.

- **`kit <détecteur> ingest`** : `cli.ingest` → `ingest` → `iter_audio_files` → `natural_key` ; pour un nom déjà inventorié ailleurs : `same_recording` → `audio_signature` → `read_guano` ; sinon `describe_recording` → `read_guano`, `parse_songmeter_name`, `audio_qc` (→ `qc_indices` → `_welch` ; `qc_flags` → `muffled_candidate`), `clock_corrected`, `core.recording_id_for`, `start_utc` (→ `parse_guano_timestamp`, `parse_songmeter_name`). Une fois tous les fichiers passés : `apply_clock_corrections` ; `apply_metadata_flags` → `metadata_flags` ; `apply_audio_flags` → `qc_flags`, `_track_hf`, `cusum_settings`, `muffled_cusum` (→ `_programme_ranks`, `_segments`, `_cusum_episodes` → `_cusum`, `_alarmed`), `_write_flags` ; `apply_annotation_flags` → `annotation_flags` → `_current_spans`.
- **`kit <détecteur> qc`** : `cli.qc_command` → `embed.select_recordings` → `is_excluded`, `positive_recordings` ; `check_recordings` → `positive_recordings` ; `_unread_neighbours` (→ `muffled_cusum`, `_programme_ranks`, `_segments`) ; `_read_tracks` → `core.ahead` → `prepare` (dans les fils) → `core.variants`, `audio_qc` ; puis dans le fil principal `merge_audio_flags` → `parse_flags`, `_write_flags` ; `is_excluded`. Enfin `apply_audio_flags`.
- **Inventaire d'un détecteur du template** (lanceur `1_inventaire_qc`, `pipeline.step_inventaire`) : `ingest_tree` → `ingest(…, tree_layout=True)` pour chaque sous-dossier de `paths.raw` (même chaîne que `kit <détecteur> ingest`, avec `parse_recording_name`, `read_wav_comment`, `audiomoth_timestamp`, `filename_tz`) ; puis `externes.received_tables`, `externes.import_external` → `read_external_annotations`, `label_resolver`, `match_recording`, `_history`, `_already`, `service.append_span`. Aussi `kit <détecteur> import-annotations` (`cli.import_annotations_command`).
- **`kit <détecteur> flag`** : `cli.flag` → `apply_clock_corrections` → `clock_corrected`, `start_utc`, `parse_flags` ; `apply_metadata_flags` (→ `survey_windows`, `position_in_survey`) ; `_echo_survey_rule` (→ `declared_surveys`, `undeclared_surveys`) ; `apply_audio_flags` ; `apply_annotation_flags`. Aucune lecture d'audio.
- **`kit <détecteur> embed`** : `cli.embed` → `embed.select_recordings` → `is_excluded`, `positive_recordings` ; avec `--subset benchmark` : `benchmark_subset` → `benchmark_recordings` → `recordings_table`, `current_labels`, `load_spans`. Pendant l'encodage, `embed.embed_recordings` → `parse_flags`, `qc_indices`, `qc_flags`, `is_excluded`, `merge_audio_flags`, et à la fin `apply_audio_flags`.
- **`kit <détecteur> train`** (et tout ce qui entraîne ou évalue une tête) : `service.train_and_register` → `frozen_recordings` → `frozen_versions` → `frozen_directory` ; `gap_radius_of` ; `embedded_training_set` → `training_set` → `current_labels` ; `load_spans` → `annotator_filter` ; `interval_labels` → `current_intervals`, `_within_union` ; `transfer_labels` ; `_merge_labelled` ; `positive_annotations` ; `_positive_intervals` ; `suspect_false_negatives` ; `recordings_table`. Puis `folds_for` → `benchmark_folds`.
- **Poste d'annotation** : `workbench.save_span` → `comment_fields` → `normalize`, `find_species` ; puis `service.append_span` → `apply_annotation_flags`.
- **`kit <détecteur> export-labels`** : `cli.export_labels` → `service.export_annotations` → `annotation_tables` → `annotated_spans` (→ `recordings_info`, `load_spans`, `current_intervals`) ; `add_versions` → `_last_version` ; `reannotations`.
- **Poste d'annotation, après chaque validation et dans « Voir mes annotations »** : `app._send_copy` → `service.write_answers` → `answers_json` → `annotation_tables` (même chaîne que `export-labels`, un seul fichier « Nom_reponses.json ») ; `app.my_tables` → `annotation_tables`.
- **`kit <détecteur> freeze`** : `cli.freeze` → `freeze` → `frozen_directory`, `recordings_table`, `current_labels`, `load_spans`, `current_intervals`, `frozen_recordings`.
- **`kit <détecteur> status`** : `cli.status` → `parse_flags`.
- **Script `scripts/son_etouffe/confirmer_drapeaux.py`** : `main` → `positive_recordings`, `parse_flags`, `flag_raised`, `confirm_flags`, `keep_flags`.

## `ingest.py` : l'inventaire

Parcourt un dossier d'enregistrements et écrit une ligne par fichier dans `recordings`. Lit : les fichiers audio sous `paths.raw` (en-tête, bloc GUANO, et tout le fichier si le contrôle qualité ou l'empreinte sont demandés). Écrit : la table `recordings` seulement ; la docstring du fichier le dit, la racine audio n'est jamais modifiée. Utilisé par `kit <détecteur> ingest`, `kit <détecteur> flag`, `evaluation/anuraset.prepare` et `scripts/controle_qualite/verifier_doublons.py`.

#### `ingest(con, root, dataset, cfg, run_qc=True, hash_file=True, force=False, progress_every=500, scan=None, site=None, tree_layout=False)` — [ingest.py:816](ingest.py#L816)

- Quand : c'est la commande `kit <détecteur> ingest` ([`cli.ingest`](../cli.py#L498), sous le nom `run_ingest`) ; aussi `evaluation/anuraset.prepare` pour AnuraSet.
- Reçoit : la connexion, `paths.raw`, le nom du jeu (`2023`, `2026`), la configuration, et au besoin le dossier à parcourir (`scan`, par défaut `<racine>/<jeu>`) et le site. Renvoie : un `IngestReport` (ajoutés, sautés, déplacés, doublons, conflits, erreurs, drapeaux).
- Fait : 1. refuse un dossier qui n'est pas sous `paths.raw` (les chemins rangés lui sont relatifs) ; 2. charge les chemins déjà en base et un index par nom de fichier en minuscules ; 3. pour chaque fichier de `iter_audio_files` : un chemin déjà connu est sauté (sauf `force`) ; un nom déjà connu sous un autre chemin passe par les trois cas ci-dessous ; sinon `describe_recording` puis écriture ; 4. valide environ tous les 500 fichiers parcourus ; 5. à la fin, recalcule tous les drapeaux (`apply_clock_corrections`, `apply_metadata_flags`, `apply_audio_flags` si le contrôle audio a tourné, `apply_annotation_flags`).
- Les trois cas d'un nom déjà connu : l'autre fichier existe encore et `same_recording` dit que le contenu concorde → **doublon**, écarté ; il existe encore et le contenu diffère (ou il est illisible) → **conflit**, écarté et signalé avec la raison ; il n'existe plus sous la racine → **déplacement**, la ligne prend le nouveau chemin, sauf si le site a changé, auquel cas c'est un doublon (DECISIONS n° 144).
- Détail qui ne se voit pas : l'écriture est un `INSERT … ON CONFLICT DO UPDATE` où `sha256` et `qc_flags` gardent leur ancienne valeur si la nouvelle est vide. Un réinventaire lancé sans contrôle qualité ni empreinte n'efface donc pas ceux déjà calculés.
- Pourquoi (docstring) : les cartes SD rapportées d'un relevé contiennent encore les fichiers du relevé précédent, qui compteraient deux fois sous deux sites. Le premier inventorié l'emporte : il faut inventorier les relevés dans l'ordre chronologique. Un déplacement garde labels, fenêtres et embeddings parce que l'identifiant ne dépend que du nom du fichier.
- Template (02/12/2026) : « même nom » se lit selon `recorder.recording_id` (`core.db.recording_key`) : en mode `name` (Blanci), le nom du fichier, comme avant ; en mode `path`, le chemin sans extension. Un WAV et son FLAC dans le même dossier restent un doublon. En mode `path`, un chemin nouveau dont le nom existe déjà ailleurs est comparé à chaque homonyme encore présent (`_identical_homonym` → `audio_signature`, `same_signature`) : même contenu → **doublon** de carte SD, écarté comme en mode `name` (DECISIONS n° 144) ; contenu différent (deux AudioMoth au même `AAAAMMJJ_HHMMSS`, que le commentaire de l'en-tête départage) → deux enregistrements, sans conflit (correctif du 02/12/2026 : sans cette comparaison, une copie laissée sur la carte d'un relevé suivant comptait deux fois). Coût : une seconde d'audio lue par homonyme présent. `tree_layout` (passé par `ingest_tree`) : dossiers cachés ignorés, site et micro jamais vides. Les drapeaux d'inventaire reçoivent le décalage des noms (`filename_tz`).
- `IngestReport` ([ingest.py:77](ingest.py#L77)) : le bilan rendu, une simple structure de compteurs et de listes ; `dataset` (ajouté le 02/12/2026) dit le jeu, pour la liste de rapports d'`ingest_tree`.
- Lot 8 de l'audit de portabilité (21/12/2026) (S71, S76) : `kit … ingest` passe aussi `tree_layout=True` (jamais de site ni de micro vide : une carte vidée à plat sous `<jeu>/` prend site = micro = jeu ; dossiers cachés ou système ignorés) et dit le nombre d'enregistrements du jeu restés sans site ou sans micro (inventoriés avant). `report.mixed_series` : dossiers <micro> dont les fichiers portent plusieurs séries GUANO (`recorder.mic_from: dossier`). `ingest_notes(report, cfg)` : lignes à afficher (sons issus d'un format avec perte, formats à convertir, séries mêlées), lues par `kit … ingest` et le clic 1 (qui ne disait pas les MP3 ignorés : S75, F16).
- Lot 12a de l'audit de portabilité (21/12/2026) (F36) : `ingest_notes` dit aussi, au conflit de noms en `recorder.recording_id: name`, de passer à `path` (deux cartes AudioMoth aux mêmes noms).
- Reprise du lot 8 après relecture (21/12/2026) : un fichier pris hors de `<racine>/<jeu>` (`kit … ingest --site` sur un autre dossier, jeu `reference` de Blanci) n'est pas rempli par `fill_missing` : son micro reste vide, comme avant le lot ; `kit … ingest` dit à part, parmi les enregistrements sans site ou sans micro (hors du classement des points), ceux sans site (qu'`embed` n'encode pas), et les couples site/micro de son jeu présents dans un autre jeu (S81 : leurs points changent de nom, folds et jeux gelés à refaire).

#### `ingest_tree(con, cfg, *, run_qc=False, hash_file=True, force=False)` — [ingest.py:986](ingest.py#L986)

- Quand : l'inventaire en un clic d'un détecteur du template (lanceur `1_inventaire_qc`, `pipeline.step_inventaire` avec `pipeline.ingest: auto`).
- Reçoit : la connexion et la configuration (`paths.raw` = le dossier `audio/` du détecteur). Renvoie : un `IngestReport` par jeu, dans l'ordre naturel des dossiers ; d'abord un rapport « (racine) » si des fichiers audio sont posés directement dans `paths.raw` (non inventoriés, listés dans ses erreurs).
- Fait : chaque sous-dossier non caché de `paths.raw` est un jeu, à son nom, inventorié par `ingest(…, tree_layout=True)`.
- Pourquoi : on dépose `audio/<jeu>/<site>/<micro>/` et on clique ; une arborescence moins profonde est acceptée avec repli (`describe_recording`), jamais avec un site ou un micro vide, parce que `embed` groupe par (jeu, site, mois) et sauterait sans le dire un enregistrement sans site. Lecture seule de l'audio (test : dates de modification inchangées).
- Lot 8 de l'audit de portabilité (21/12/2026) (F11) : ignore les dossiers système d'un disque ou d'une carte SD (`is_system_dir` : nom commençant par « $ » ou « . », `System Volume Information`, `lost+found`, `RECYCLER`, `FOUND.000`), qui devenaient des jeux ; l'exemple de `config/local.example.yaml` pointe `D:/audio`, plus la racine du disque.

#### `iter_audio_files(directory, suffixes=(".wav", ".flac"), skip_hidden_dirs=False)` — [ingest.py:279](ingest.py#L279)

- Quand : au début de `ingest` ; aussi `repeated_names` dans `scripts/controle_qualite/verifier_doublons.py`.
- Reçoit : un dossier. Renvoie : un par un, les fichiers audio de ce dossier et de ses sous-dossiers.
- Fait : trie dans l'ordre naturel (« RELEVE 2 » avant « RELEVE 10 »), ne garde que les extensions voulues, ignore les fichiers cachés, dont les `._*` que macOS sème sur un disque externe ; avec `skip_hidden_dirs` (`ingest_tree`), aussi tout ce qui est sous un dossier caché (`.Trashes`…).
- Pourquoi (docstring) : pour que la règle « le premier inventorié l'emporte » suive l'ordre des relevés (DECISIONS n° 144, 2ᵉ point).
- `natural_key(path)` ([ingest.py:317](ingest.py#L317)) : la clé de tri ; découpe le chemin en morceaux de texte et de chiffres, et compare les chiffres comme des nombres.
- Lot 12b de l'audit de portabilité (21/12/2026) : parcours par `os.walk` (`_walk_audio`) ; un dossier qui ne s'ouvre pas (« Site B. » venu d'un Mac, chemin trop long) va dans `errors` avec sa raison et le parcours continue (B34) ; le type d'une entrée est celui de la liste du dossier, sans nouvel accès : un fichier au chemin trop long est rendu, échoue à la lecture et compte en erreur avec le conseil `LongPathsEnabled` (`long_path_note`, S105). `ingest` refuse un jeu ou un site impossible comme nom de dossier (`folder_name_problem`, `check_folder_name`, B32), range jeu, site et micro en NFC (`describe_recording`, S106), et compte les enregistrements du jeu introuvables sous la racine, avec ceux de même sha256 inventoriés ailleurs (`IngestReport.missing`, `moved_like`, `_vanished` ; `ingest_tree` ajoute un rapport pour un jeu dont le dossier a disparu ; S94). Rien n'est migré ni effacé.

#### `describe_recording(path, root, dataset, cfg, run_qc, hash_file, site=None, fill_missing=False)` — [ingest.py:671](ingest.py#L671)

- Quand : pour chaque fichier nouveau ou déplacé ; un seul appelant, `ingest`.
- Reçoit : le fichier, la racine, le jeu, la configuration, deux interrupteurs. Renvoie : un dictionnaire, la ligne de `recordings` (identifiant, chemin relatif, jeu, site, micro, heure UTC, durée, fréquence, canaux, SHA-256, drapeaux).
- Fait : 1. si le contrôle qualité ou l'empreinte sont demandés, lit tout le fichier une seule fois en mémoire et tout le reste travaille sur cette copie ; sinon n'ouvre que l'en-tête ; 2. lit le bloc GUANO et le nom du fichier ; 3. micro = numéro de série GUANO, sinon préfixe du nom, sinon dossier ; site = celui donné, sinon le dossier sous `<racine>/<jeu>/` ; 4. lance `audio_qc` si demandé ; 5. si l'horloge de ce micro est corrigée dans la configuration, oublie l'heure GUANO pour que le nom fasse foi ; 6. calcule l'identifiant et l'heure UTC.
- Pourquoi : sans contrôle qualité ni empreinte, l'en-tête suffit et l'inventaire d'un disque entier prend des minutes (commentaire : un fichier pèse 23 Mo). Le numéro de série est préféré parce que le même enregistreur s'appelle « SM4 A », « SM A_SMA13417 » ou « SMA13417 » selon le relevé (docstring).
- Template (02/12/2026) : l'identifiant suit `recorder.recording_id` (`core.db.recording_id_for(rel, mode)`) ; le nom se lit aussi au format AudioMoth (`parse_recording_name`) ; sans horodatage GUANO, le commentaire WAV d'un AudioMoth est lu (`read_wav_comment`) ; l'heure du nom est au décalage `filename_tz`. `fill_missing` : repli <jeu>/<site>/fichier → micro = site, <jeu>/fichier → site = micro = jeu (le numéro GUANO ou le préfixe du nom passent toujours devant).
- Lot 8 de l'audit de portabilité (21/12/2026) (S76) : micro selon `recorder.mic_from` (`mic_from(cfg)`, `MIC_FROM`) : `dossier` (défaut du template) prend le dossier <micro> dès que le fichier est à <jeu>/<site>/<micro>/ ; `serie` (Blanci) garde série GUANO, préfixe du nom, puis dossier. Rend la série GUANO sous `_serial`, retirée par `ingest`. (S75) : un fichier de 0 octet lève « fichier vide (0 octet) » au lieu de l'erreur de libsndfile.
- Restes du lot 11a de l'audit de portabilité (22/12/2026), B9 : au-delà de `LONG_FILE_BYTES` (512 Mio), le fichier n'est plus lu en mémoire : empreinte par blocs (`_sha256`), contrôle audio par `audio_qc` sur le chemin.

#### `read_guano(source)` — [ingest.py:322](ingest.py#L322)

- Quand : dans `describe_recording` et `audio_signature` ; aussi `guano_fields` dans `scripts/controle_qualite/echantillon_pistes.py`.
- Reçoit : un chemin ou un fichier ouvert. Renvoie : les métadonnées GUANO en dictionnaire (`Serial`, `Timestamp`…), ou `{}`.
- Fait : vérifie l'en-tête `RIFF … WAVE`, puis saute de bloc en bloc avec `seek` jusqu'au bloc `guan`, sans lire le son. Un FLAC, ou un WAV sans ce bloc, rend `{}`.
- Détail : c'est ce saut qui rend l'inventaire rapide quand on ne demande ni contrôle qualité ni empreinte. La première ligne du bloc (la version GUANO) est ignorée ; chaque ligne suivante est coupée au premier `:`.

#### `start_utc(guano, stem, utc_offset_h, comment=None)` — [ingest.py:517](ingest.py#L517)

- Quand : dans `describe_recording` et `apply_clock_corrections`.
- Reçoit : le GUANO, le nom du fichier sans extension, le décalage des noms de fichiers (`filename_tz` : `recorder.filename_tz_h`, par défaut `recorder.filename_utc_offset_h`, −3 en Guyane), le commentaire WAV. Renvoie : l'heure de début en UTC, en texte, ou `None`.
- Fait : prend l'horodatage GUANO s'il est lisible, puis celui du commentaire d'un AudioMoth (fuseau écrit, `audiomoth_timestamp`), sinon celui du nom du fichier (Song Meter ou AudioMoth) ; un horodatage sans fuseau est supposé au décalage des noms ; convertit en UTC.
- `filename_tz(recorder)` ([ingest.py:472](ingest.py#L472)) : `recorder.filename_tz_h`, par défaut `recorder.filename_utc_offset_h`. Pourquoi : un AudioMoth réglé en UTC (son réglage recommandé) sur un site à UTC−3 a des noms en UTC et des heures locales à −3 ; une seule clé décalait les heures locales de 3 h. Blanci n'a pas la clé : même valeur qu'avant.
- `parse_recording_name(stem)` ([ingest.py:363](ingest.py#L363)) : Song Meter (`parse_songmeter_name`), sinon AudioMoth `AAAAMMJJ_HHMMSS` (préfixe `None`).
- `read_wav_comment(source)` ([ingest.py:426](ingest.py#L426)) et `audiomoth_timestamp(comment)` ([ingest.py:457](ingest.py#L457)) : le champ `ICMT` du bloc `LIST`/`INFO`, et l'heure qu'y écrit un AudioMoth (« Recorded at 10:00:00 01/02/2024 (UTC-3) by AudioMoth … », fuseau `UTC`, `UTC±H` ou `UTC±H:MM`).
- `parse_guano_timestamp(value)` ([ingest.py:504](ingest.py#L504)) : lit « 2025-12-27 15:30:00-3:00 » en ajoutant le zéro que le Song Meter omet dans « -3:00 », que Python refuse sinon. Pourquoi (docstring) : le fuseau varie d'un enregistreur à l'autre ; le perdre fausse l'heure de 3 h sans le dire.
- `parse_songmeter_name(stem)` ([ingest.py:351](ingest.py#L351)) : `<préfixe>_<AAAAMMJJ>_<HHMMSS>` → (préfixe, date et heure sans fuseau), ou `None`.
- Lot 4 de l'audit de portabilité (20/12/2026) (S54) : `parse_recording_name(stem, patterns=None)` lit aussi les motifs du détecteur (`recorder.filename_patterns`, expressions à groupes nommés year, month, day, hour, minute [, second, tz, prefix]) puis ceux du kit (`NAME_PATTERNS` : BAR-LT « 20190403T000000+1000_REC », fuseau écrit dans le nom ; SoundTrap « 5815.180103120000 », préfixe = numéro de série ; date ISO à tirets « 2024-01-01_12-00-00 »), après Song Meter et AudioMoth (Blanci inchangé) ; `start_utc`, `clock_corrected` et `describe_recording` les passent. `filename_tz(recorder, dataset=None)` : sans `filename_tz_h`, le décalage du site du jeu (`recorder.dataset_utc_offset_h`), sinon `filename_utc_offset_h`. `metadata_offsets(recorder)` (Reprise après relecture du lot 4 (20/12/2026)) : les décalages de `qc.apply_metadata_flags` et `qc.metadata_flags`, pour que `clock_off` lise les noms au décalage de l'ingestion.

#### `same_recording(a, b)` — [ingest.py:575](ingest.py#L575)

- Quand : dans `ingest`, quand un nom de fichier est déjà inventorié sous un autre chemin encore présent ; aussi dans `scripts/controle_qualite/verifier_doublons.py`.
- Reçoit : deux fichiers. Renvoie : (même enregistrement ou non, raison du désaccord).
- Fait : compare le nombre d'échantillons, la fréquence, les pistes, le numéro de série et l'horodatage GUANO, le commentaire d'en-tête d'un AudioMoth (heure et numéro de série ; ajouté le 02/12/2026, lu seulement sans numéro GUANO) (ces trois derniers seulement s'ils sont présents des deux côtés), puis trois secondes de son (début, milieu et fin, depuis le lot 8 de l'audit de portabilité, S79 ; avant : la première seconde), échantillon par échantillon, à quelques pas de quantification près (`SIGNATURE_TOLERANCE`).
- Pourquoi : un doublon se reconnaît au contenu, pas au seul nom. Le son est comparé décodé, pas en octets : un WAV et le FLAC tiré du même enregistrement donnent le même son à un pas d'arrondi près (docstring de `audio_signature`).
- `audio_signature(path)` ([ingest.py:546](ingest.py#L546)) : ce qui est comparé, pour un fichier.
- `same_signature(sa, sb)` ([ingest.py:588](ingest.py#L588)) : la comparaison sur deux signatures déjà lues (ajoutée le 02/12/2026 : `ingest` en mode `path` lit une fois la signature du nouveau fichier et la compare à chaque homonyme).
- `_identical_homonym(path, root, homonyms)` ([ingest.py:795](ingest.py#L795)) : mode `path`, le premier homonyme encore présent de même contenu, sinon None (un fichier illisible n'est le double de rien).
- Lot 8 de l'audit de portabilité (21/12/2026) (S79) : `audio_signature` décode trois secondes (la première, celle du milieu, la dernière : `head`, `middle`, `tail`) et `same_signature` les compare toutes ; deux clips de même nom et de même durée qui commencent par du silence ne sont plus un doublon. Une seconde de plus à lire par homonyme : deux lectures de plus par comparaison.

#### `apply_clock_corrections(con, recorder)` — [ingest.py:621](ingest.py#L621)

- Quand : à la fin de `ingest`, et au début de `kit <détecteur> flag` ([`cli.flag`](../cli.py#L726)).
- Reçoit : la connexion et la section `recorder` de la configuration. Écrit : `start_utc` et `qc_flags` des enregistrements concernés. Renvoie : leur nombre.
- Fait : pour chaque micro cité dans `recorder.clock_corrections`, recalcule l'heure de début depuis le nom du fichier (au décalage `filename_tz` de son jeu, comme l'ingestion : Reprise après relecture du lot 4 (20/12/2026)) et pose la remarque `clock_corrected`. Un enregistrement qui n'est plus dans la période perd la remarque, pas l'heure corrigée.
- Détail : la fonction peut tourner autant de fois qu'on veut, l'heure est toujours recalculée depuis le nom, jamais depuis l'heure déjà rangée (docstring).
- `clock_corrected(stem, mic_id, corrections)` ([ingest.py:605](ingest.py#L605)) : vrai si ce micro a une correction dont la période `[from, to[` contient l'horodatage du nom.

## `qc.py` : les drapeaux

Un drapeau est une remarque rangée dans la colonne `recordings.qc_flags` (du JSON) ; le fichier audio n'est jamais touché. Lit : l'audio (les deux pistes) pour les drapeaux audio, les tables `recordings`, `labels`, `windows`, `spans`. Écrit : seulement `recordings.qc_flags`. Utilisé par l'inventaire, `kit <détecteur> qc`, `kit <détecteur> flag`, l'encodage, le poste d'annotation, les scripts de `scripts/son_etouffe/`.

Les clés que ce code écrit dans `qc_flags` :

| Clé | Posée par | Écarte du corpus |
|---|---|---|
| `silent` | `qc_flags` (niveau sous `silent_dbfs`) | oui |
| `muffled_0`, `muffled_1` | `qc_flags` (candidat), confirmés par `apply_audio_flags` | non |
| `muffled` | `apply_audio_flags` (les deux pistes) | oui |
| `indices`, `indices_1` | `qc_flags` (les mesures de chaque piste) | non |
| `duration_off`, `off_campaign` | `apply_metadata_flags` | oui |
| `clock_off` | `apply_metadata_flags` | non (une remarque, DECISIONS n° 191) |
| `survey_edge` | `apply_metadata_flags` | non (une remarque : fichier dans la zone tampon de 24 h autour des dates d'un relevé déclaré) |
| `clock_corrected` | `ingest.apply_clock_corrections` | non |
| `annotated` (liste : `muffled`, `rain`, `discard`) | `apply_annotation_flags` : label (micro étouffé et son ancien nom « dans sac » : `muffled` ; pluie) ou commentaire relu à chaque fois (« pluie » : `rain` ; « poubelle », « dans sac », « deux pistes muffled », « en train d'être posé », « en cours de manipulation », étiquette `discard` du 20/11/2026 : `discard`, depuis le lot 6 de l'audit de portabilité, S21 ; avant : `muffled`) | `muffled` oui, `rain` non, `discard` toujours |
| `confirmed_muffled`, `confirmed_duration_off`, `confirmed_off_campaign` | `confirm_flags` | oui |
| `keep` | `keep_flags` | non : annule tous les autres |

#### `parse_flags(qc)` — [qc.py:68](qc.py#L68)

- Quand : partout où `qc_flags` est lu : `is_excluded`, `apply_audio_flags`, `embed.embed_recordings`, `cli.status`, `workbench.flagged_candidates`, quatre scripts.
- Reçoit : le texte JSON de la base, un dictionnaire déjà lu, ou rien. Renvoie : un dictionnaire.
- Détail : l'ancien nom `in_bag` est lu comme `muffled`, dans les clés et dans la liste `annotated` (`LEGACY_FLAGS`, [qc.py:65](qc.py#L65)). Pourquoi (commentaire) : tant que `kit <détecteur> qc` n'a pas recalculé la base, l'enregistrement reste écarté.

#### `excluding_flags(cfg)`, `enabled_checks(cfg)`, `effective_checks(cfg)` — [qc.py:158](qc.py#L158)

- Quand : partout où un détecteur choisit ses contrôles : `select_recordings` (commandes `qc` et `embed`), `embed_recordings`, `check_recordings`, `apply_audio_flags`, `apply_metadata_flags`, `benchmark_subset`, `plan.eligible_recordings`, `explore.py`, `exploration/inventaire.py`.
- Reçoit : la configuration (ou `{"qc": thresholds}` dans ce module, qui ne reçoit que la section `qc`). Renvoie : `excluding_flags` : les drapeaux de `qc.exclude`, chacun suivi de sa version confirmée à l'écoute s'il en a une (défaut `EXCLUDING_FLAGS`, même ordre) ; `enabled_checks` : `qc.checks` (défaut `CHECKS` : `silent`, `muffled`, `duration_off`, `off_campaign`, `clock_off`) ; `effective_checks` : les mêmes, sans `duration_off` si `qc.expected_duration_s` est vide. `ValueError` pour un nom inconnu, dans `qc.checks` comme dans `qc.exclude` (hors `labels.FLAG_NAMES`, ou `keep`, `annotated`) : une faute de frappe (« mufled ») n'écarterait plus rien sans le dire. `ValueError` aussi pour une ligne `exclude:` ou `checks:` laissée vide dans un detecteur.yaml (`_vide`) : lue None, elle remplace la liste générique (`config._merge`), et passait pour le défaut ; le message dit d'écrire `[]` (`exclude` : n'écarter que les enregistrements dits inutilisables à l'écoute, `discard` ; `checks` : ne rien contrôler) ou de retirer la ligne.
- Pourquoi : une cible basse (coups de feu, pluie, kwata) ne doit pas perdre les micros « étouffés » (peu d'énergie au-dessus de 2 kHz : c'est là qu'elle est) ; un détecteur sans programme connu n'a pas de durée attendue. Pour Blanci, la configuration donne exactement l'ancien comportement (test `test_blanci_keeps_every_check_and_the_flags_of_before`).
- `discard` (S21 du lot 6 de l'audit de portabilité, `DISCARD_FLAG`) : un enregistrement dit inutilisable à l'écoute (micro dans le sac, en cours de pose) écarte toujours, même absent de `qc.exclude` (`excluding_flags` l'ajoute) ; avant, il passait pour `muffled`, et un détecteur qui garde les sons étouffés (coups de feu, cibles basses) encodait ces enregistrements. Compté à part (« inutilisables (jamais encodés) », étape `inventaire`) ; l'inventaire dit « inutilisable (noté à l'écoute) ». Blanci, qui écarte `muffled` : mêmes enregistrements écartés.
- `CHECK_FLAGS` ([qc.py:96](qc.py#L96)) : les drapeaux de chaque contrôle (`muffled` → `muffled`, `muffled_0`, `muffled_1` ; `off_campaign` → `off_campaign`, `survey_edge`). Un contrôle absent ne pose aucun d'eux et retire ceux d'un calcul d'avant (`_off_flags`) ; sans `muffled_0`/`muffled_1`, pas de repli de piste (`embedding.channels.recording_channel`).
- `muffled_hf_hz(thresholds)` ([qc.py:216](qc.py#L216)) : la coupure du rapport « étouffé », `qc.muffled_hf_hz`, défaut `MUFFLED_HF_HZ` = 2 000 Hz (valeur d'avant, en dur ; mêmes indices au bit près, testé).

#### `is_excluded(qc, keys=EXCLUDING_FLAGS)` — [qc.py:248](qc.py#L248)

- Quand : chaque fois qu'on décide si un enregistrement est dans le corpus : [`embed.select_recordings`](../embedding/embed.py#L122) (ce qui sera encodé), `embed.embed_recordings`, `_read_tracks`, `benchmark_recordings`, `annotation/plan.eligible_recordings`, `workbench.flagged_candidates`, `service._qc_flagged`, `explore.py`.
- Reçoit : les drapeaux, et la liste des clés qui écartent (`excluding_flags(cfg)` du détecteur ; le défaut, `EXCLUDING_FLAGS`, est celui d'A. blanci). Renvoie : vrai si l'enregistrement est écarté.
- Fait : si `keep` est posé, rend faux ; sinon vrai dès qu'une des clés est levée.
- `flag_raised(flags, key)` ([qc.py:86](qc.py#L86)) : un drapeau est levé s'il est vrai, ou s'il figure dans la liste `annotated` (posé à l'écoute).
- `EXCLUDING_FLAGS` ([qc.py:59](qc.py#L59)) : `muffled`, `silent`, `duration_off`, `off_campaign` et les trois `confirmed_…`. Le commentaire donne la conséquence : jamais encodé, donc ni candidat à écouter, ni score.

#### `positive_recordings(con)` — [qc.py:297](qc.py#L297)

- Quand : avant tout tri par drapeaux : `embed.select_recordings`, `embed.embed_recordings`, `check_recordings`, deux scripts de `scripts/son_etouffe/`.
- Renvoie : l'ensemble des enregistrements où A. blanci a été entendu : le dernier label d'une de leurs fenêtres est positif, ou un intervalle positif y est encore valable.
- Pourquoi (docstring du fichier) : un enregistrement où A. blanci a été entendu n'est jamais écarté, l'écoute prime sur le calcul.
- Lot 8 de l'audit de portabilité (21/12/2026) (S78) : `positive_recordings(con, heard_only=False)` ; avec `heard_only`, sans les intervalles d'un extrait `source = 'external'` (table d'un autre outil, personne ne les a écoutés ici). La protection des positifs (`apply_annotation_flags` et son `keep`, `embed`, `select_recordings`, `check_recordings`, `excluded_counts`, le rapport d'inventaire) passe `heard_only=True`. Un `keep` déjà posé n'est jamais retiré.

#### `audio_qc(source, thresholds)` — [qc.py:510](qc.py#L510)

- Quand : à l'inventaire (`ingest.describe_recording`) et dans `kit <détecteur> qc` (`prepare` de `check_recordings`).
- Reçoit : un chemin ou un fichier en mémoire, et la section `qc` de la configuration. Renvoie : les drapeaux audio et les indices de toutes les pistes (`indices`, `indices_1`, `indices_2`… : S64).
- Fait : lit tout le fichier, toutes ses pistes en une fois, mesure chaque piste avec `qc_indices` à la coupure `qc.muffled_hf_hz` (`muffled_hf_hz`), puis `qc_flags`.
- Restes du lot 11a de l'audit de portabilité (22/12/2026), B9 : un fichier dont les pistes décodées dépassent `LONG_QC_BYTES` (512 Mio ; `is_long_file`) est mesuré par `stream_indices(source, hf_hz, tracks=None)` ([qc.py:403](qc.py#L403)), par blocs, toutes pistes à la fois : mêmes segments que `_welch`, écart relatif sous 1e-5. Aucun fichier des détecteurs du dépôt n'y passe (au plus 323 Mio).

#### `qc_indices(wav, sr, hf_hz=MUFFLED_HF_HZ)` — [qc.py:357](qc.py#L357)

- Quand : dans `audio_qc` ; pendant l'encodage sur la piste lue (`embed.embed_recordings`) ; dans `evaluation/qc_calibration.py` et deux scripts.
- Reçoit : une piste, sa fréquence, la coupure (`qc.muffled_hf_hz`, 2 000 Hz par défaut). Renvoie : cinq mesures : `rms_dbfs` (niveau moyen), `peak`, `clip_fraction` (part d'échantillons au maximum), `hf_ratio` (part de l'énergie au-dessus de la coupure, sur l'énergie au-dessus de 100 Hz), `flatness_1_10k` (platitude du spectre entre 1 et 10 kHz). Limite : changer la coupure ne recalcule pas les indices déjà rangés.
- `_welch(x, sr, nperseg=2048)` ([qc.py:326](qc.py#L326)) : le spectre moyen, comme `scipy.signal.welch` mais calculé par paquets de 256 segments. Pourquoi (docstring) : trois à quatre fois plus vite sur un enregistrement de 2 min, pour un écart relatif de 1e-7.
- Lot 7 de l'audit de portabilité (20/12/2026) (S82) : range aussi la f_e lue (`sr`). `hf_measurable(indices, thresholds)` est faux quand f_e / 2 ≤ `qc.muffled_hf_hz` (AudioMoth à 4 kHz, hydrophone à 2 kHz : `hf_ratio` ≈ 0 par construction) ; `muffled_candidate` et `_track_hf` ne jugent alors pas la piste (NaN).

#### `qc_flags(indices, thresholds, indices_1=None, others=None)` — [qc.py:471](qc.py#L471)

- Quand : dans `audio_qc`, dans `apply_audio_flags` (sur les indices déjà rangés), pendant l'encodage, dans `evaluation/qc_calibration.current_flags`.
- Reçoit : les indices de la piste 0, les seuils, les indices de la piste 1 d'un fichier stéréo et ceux des pistes 2 et au-delà (`others`, {2: …}). Renvoie : `silent` (**toutes** les pistes mesurées muettes : S64 de l'audit de portabilité, une piste 0 morte n'écarte plus un enregistrement dont une autre piste est saine, lue alors par le repli de `channels.recording_channel`), `muffled_0`, `indices`, et `muffled_1`, `indices_1` s'il y a une seconde piste, `indices_<k>` des autres ; `other_indices(flags)` relit ces dernières ; sans `silent` dans `qc.checks`, pas de clé `silent`, sans `muffled`, ni `muffled_0` ni `muffled_1` (les indices restent).
- Détail : les indices sont gardés avec les drapeaux ; un seuil changé se réapplique sans relire l'audio. Tous les indices mesurés sont rangés, y compris ceux qu'aucun drapeau ne lit (saturation, platitude). `muffled_0` et `muffled_1` ne sont ici que des candidats.
- `muffled_candidate(indices, thresholds)` ([qc.py:449](qc.py#L449)) : une piste est candidate si elle n'est pas silencieuse et si `hf_ratio` est sous `muffled_hf_ratio` (0,05 dans `default.yaml`).

#### `check_recordings(con, recordings, raw_root, thresholds, workers=4, commit_every=100, progress_every=1000, renamed=None)` — [qc.py:822](qc.py#L822)

- Quand : c'est `kit <détecteur> qc` ([`cli.qc_command`](../cli.py#L650)), à lancer avant le premier encodage.
- Reçoit : les enregistrements retenus, `paths.raw`, les seuils, le nombre de fils, `audio.renamed`. Renvoie : un bilan (contrôlés, écartés, déjà faits, illisibles). Écrit : `qc_flags`.
- Fait : 1. saute ce qui est déjà mesuré (un stéréo dont la piste 0 est muette et la piste 1 jamais lue est relu : S64) ; 2. lit le reste dans `workers` fils (`_read_tracks`) ; 3. recommence avec les pistes 1 non lues qu'il faut lire (`_unread_neighbours` : piste 0 retenue par la carte CUSUM, voisins au programme d'un candidat piste 1), de proche en proche, jusqu'à ce qu'il n'y en ait plus.
- Contrôles au choix (02/12/2026) : sans `silent` ni `muffled` dans `qc.checks`, rien n'est lu (tout compte `skipped`) ; sans `muffled`, la piste 1 n'est jamais lue (`_unread_neighbours` rend une liste vide). « Écartés » se compte avec `excluding_flags`.
- Détail : « déjà mesuré » veut dire que les indices de la piste 0 sont rangés, et que la piste 1 l'est aussi, ou que le fichier est mono, ou que la piste 0 n'est pas candidate. Le commentaire donne la raison : sans piste 0 candidate, l'enregistrement ne peut pas être `muffled`. Le fichier est cherché sous `paths.raw` seulement, sous son nom d'origine puis sous les noms renommés.
- `_read_tracks(…)` ([qc.py:953](qc.py#L953)) : la boucle de lecture : range les drapeaux avec `merge_audio_flags`, valide tous les 100, affiche l'avancement tous les 1 000 ; si un fichier est illisible et que `paths.raw` n'existe plus, s'arrête avec « n'est plus accessible ; relancer » au lieu de compter tout le disque en erreur.
- `_unread_neighbours(con, known, thresholds)` ([qc.py:903](qc.py#L903)) : les enregistrements stéréo dont la piste 1 n'est pas lue et dont la piste 0 est retenue par la carte CUSUM (sans être candidate : au milieu d'un épisode), ou qui précèdent ou suivent au programme (créneau voisin, nuit sautée, `_programme_ranks`) un candidat piste 1 du même micro. La série est lue dans toute la base, comme dans `apply_audio_flags`.

#### `merge_audio_flags(con, recording_id, audio)` — [qc.py:810](qc.py#L810)

- Quand : pour chaque enregistrement contrôlé, dans `_read_tracks` et dans `embed.embed_recordings`.
- Fait : relit les drapeaux de la ligne, pose les drapeaux audio par-dessus sans effacer les autres, écrit, renvoie le tout.
- `_write_flags(con, updates)` ([qc.py:804](qc.py#L804)) : l'écriture groupée de `qc_flags`, dans une transaction ; ne fait rien si la liste est vide.

#### `apply_audio_flags(con, thresholds)` — [qc.py:1167](qc.py#L1167)

- Quand : à la fin de `kit <détecteur> qc`, de `kit <détecteur> ingest` et d'un encodage qui a contrôlé des fichiers ; dans `kit <détecteur> flag`.
- Reçoit : les seuils. Écrit : `silent`, `muffled_0`, `muffled_1`, `muffled`. Renvoie : le nombre d'enregistrements par drapeau.
- Fait : 1. relit `hf_ratio` de chaque piste depuis les indices déjà rangés, sans relire l'audio (piste muette ou non lue : hors série) ; 2. retient les pistes des épisodes de la carte CUSUM de leur micro (`muffled_cusum`) ; 3. lève `muffled` si les deux pistes sont retenues ; pour un fichier mono, la piste 0 compte pour les deux.
- Contrôles au choix (02/12/2026) : sans `muffled` dans `qc.checks`, pas de carte et `muffled`, `muffled_0`, `muffled_1` sont retirés s'ils étaient rangés ; sans `silent`, la clé `silent` est retirée. Les indices restent : remettre le contrôle les réutilise sans relire l'audio.
- Détails : un enregistrement sans indices ne change pas. Un fichier stéréo dont la piste 1 n'a pas été lue et dont la piste 0 est candidate ou retenue garde son `muffled` d'avant, sans `muffled_1` (un `False` rangé avant est retiré : la piste n'a pas été lue). Une ligne n'est réécrite que si un drapeau a changé.
- Pourquoi : la carte CUSUM remplace le 19/11/2026 la règle des suites (n° 194), que la nuit coupait ; la règle des deux pistes est le n° 203 (docstrings). Réglage et effet : `data/reports/son_etouffe/cusum.md`.
- `muffled_cusum(series, ref_ratio=0.05, h=4.0, max_missed=1)` ([qc.py:1101](qc.py#L1101)) : carte CUSUM de Page (1954) sur la série d'une piste, micro par micro, dans l'ordre du programme. Chaque enregistrement apporte log10(`ref_ratio` / `hf_ratio`) décades (plancher `HF_FLOOR` = 1e-4) ; la statistique S = max(0, S + apport) alarme à `h`. Pourquoi (docstring) : la référence 0,05 est le milieu, en log, entre une piste saine (0,75) et une piste dans un sac (0,0035) ; à h = 4 un sac typique est retenu au 4e enregistrement, un enregistrement seul jamais (au plus 2,7). Aussi appelée par `evaluation/qc_calibration.py` et `scripts/son_etouffe/qc_deux_pistes.py`.
- `cusum_settings(thresholds)` ([qc.py:1009](qc.py#L1009)) : le réglage lu dans `qc` : `muffled_hf_ratio` (référence), `muffled_cusum_h`, `muffled_max_missed_slots`. `_track_hf` ([qc.py:1020](qc.py#L1020)) : `hf_ratio` d'une piste, NaN si elle n'est pas lue ou muette.
- `_programme_ranks(t)` ([qc.py:1031](qc.py#L1031)) : le rang de chaque enregistrement d'un micro dans son programme, lu dans les données (créneaux présents au moins un jour sur deux, grille au pas médian, jour commencé après le plus grand écart : la nuit) ; le dernier créneau du soir et le premier du lendemain ont des rangs voisins. `_segments` ([qc.py:1061](qc.py#L1061)) coupe la série après plus de `max_missed` créneaux manqués.
- `_cusum`, `_alarmed`, `_cusum_episodes` ([qc.py:1068](qc.py#L1068), [1081](qc.py#L1081), [1091](qc.py#L1091)) : la statistique, les excursions qui atteignent `h`, et les points retenus : le cœur de l'épisode (excursion qui alarme lue dans le sens du temps et à l'envers) en entier, la traîne d'un seul sens seulement sous la référence.
- Lot 4 de l'audit de portabilité (20/12/2026) (S49) : `muffled_cusum` suit aussi les enregistrements sans heure de début : micro par micro, une série à part, d'un seul tenant, dans l'ordre naturel de leur identifiant (le chemin en mode `path`) ; avant, un micro dans un sac aux noms sans heure n'était jamais retenu. Reprise après relecture du lot 4 (20/12/2026) : l'identifiant est un hachage dans les deux modes (`core.db.recording_id_for`), l'ordre était donc arbitraire et un micro aux fichiers sains puis étouffés était retenu en entier ; la série suit maintenant le chemin (colonne facultative `path` de la série, que `apply_audio_flags` lit), l'identifiant seulement à défaut. Vérifié en lecture seule sur Blanci : drapeaux `muffled` inchangés.
- Lot 7 de l'audit de portabilité (20/12/2026) (S82) : lit `sample_rate` et l'injecte (`sr`) dans les indices rangés avant ce lot ; un fichier dont la f_e ne permet pas de mesurer la coupure n'est jamais retenu étouffé. `muffled_mics(con, share=0.9, min_recordings=5)` liste les micros retenus étouffés à plus de 90 % (`MUFFLED_MIC_WARNING`), dits par `kit … qc` ; `excluded_counts(con, keys)` compte les enregistrements écartés par drapeau, dits par `kit … embed`.

#### `apply_metadata_flags(con, thresholds, utc_offset_h, filename_tz_h=None, dataset_utc_offset_h=None)` — [qc.py](qc.py)

- Quand : à la fin de `ingest`, et dans `kit <détecteur> flag`.
- Écrit : `duration_off`, `off_campaign`, `clock_off`, `survey_edge` de tous les enregistrements, sans toucher aux autres clés ; le drapeau d'un contrôle non calculé (`effective_checks`) n'est pas rangé et celui d'un calcul d'avant est retiré. Renvoie : le nombre d'enregistrements par drapeau (0 pour un contrôle non calculé).
- Template (02/12/2026) : le décalage n'a plus de valeur par défaut (−3 : celui de la Guyane) ; les appelants passent `recorder.filename_utc_offset_h` et `ingest.filename_tz(recorder)`.
- Reprise après relecture du lot 4 (20/12/2026) (S53) : les appelants (`ingest`, `kit … flag`, l'étape d'inventaire de la pipeline, `inventaire.stale_flags`, `scripts/reference/ranger.py`) passent `**ingest.metadata_offsets(recorder)` : `utc_offset_h`, `filename_tz_h` (vide sans la clé) et `dataset_utc_offset_h`. Pourquoi : l'ingestion lit les noms d'un jeu de `recorder.dataset_utc_offset_h` à son décalage, le contrôle les comparait au décalage unique : tout un jeu daté par ses noms était `clock_off`. Blanci (sans la clé) : drapeaux identiques, vérifiés en lecture seule.
- Pourquoi (commentaire de `ingest`) : ces drapeaux dépendent de toute la série d'un micro (règle de repli), ils sont donc recalculés sur toute la base à chaque fois.
- Aides de `metadata_flags` (ajoutées le 20/11/2026, numéros de ligne de la fiche non revérifiés) : `survey_of(path)` (les deux premiers dossiers du chemin, en NFC, jamais le nom du fichier : un jeu à plat `<jeu>/fichier` est un seul relevé, `<jeu>` ; None sans dossier ; inchangé pour A. blanci, dont tous les chemins ont au moins quatre parties), `declared_surveys(thresholds)` (la table `qc.surveys` lue et contrôlée : `ValueError` sur une clé manquante, une relève avant la pose ou un relevé déclaré deux fois), `survey_windows(recordings, thresholds)` (pose et relève de chaque enregistrement, `NaT` hors table), `position_in_survey(local, first, last, buffer_h)` (`dans`, `bordure avant`/`après`, `avant la pose`, `après la relève`), `undeclared_surveys(recordings, thresholds)` (les relevés qui passent encore par la règle de repli : `kit <détecteur> flag` les liste dans son journal ; vide sans règle de repli, `campaign_gap_days` vide, ou sans contrôle `off_campaign`).
- `metadata_flags(recordings, thresholds, utc_offset_h, filename_tz_h=None, dataset_utc_offset_h=None)` ([qc.py](qc.py)) : le calcul. `dataset_utc_offset_h` ({jeu : décalage}) remplace `utc_offset_h` pour les jeux qu'il nomme, aux jours locaux des relevés et, sans `filename_tz_h`, à l'heure des noms (Reprise après relecture du lot 4 (20/12/2026)). Template : `expected_duration_s` vide → pas de `duration_off` ; `campaign_gap_days` vide (défaut générique ; 7 pour Blanci) → pas de règle de repli ; un contrôle absent de `qc.checks` → colonne fausse ; `clock_off` lit l'heure du nom au décalage `filename_tz_h` (défaut `utc_offset_h`). `duration_off` : durée à plus de `duration_tolerance_s` (1 s) de `expected_duration_s` (120 s). `off_campaign` : un relevé déclaré dans `qc.surveys` (dossier d'origine = `survey_of(path)`, jour de pose, jour de relève, jours locaux inclus, `site` facultatif) écarte tout fichier daté hors de ses dates et de la zone tampon `survey_buffer_h` (24 h) ; `survey_edge` : fichier dans cette zone tampon, gardé et signalé (micro récupéré le lendemain de la relève) ; un relevé sans dates garde l'ancienne règle de repli : pour chaque (jeu, site, micro) hors relevés déclarés, les dates sont coupées en blocs là où un trou dépasse `campaign_gap_days` (7 jours), le plus gros bloc est le relevé, les autres en sortent (elle devine la pose : essais de Mataroni à 5,8-6,9 jours laissés passer, relevé 7 écarté). `clock_off` : l'heure du nom de fichier (`<préfixe>_AAAAMMJJ_HHMMSS` ou, depuis le 02/12/2026, `AAAAMMJJ_HHMMSS` d'un AudioMoth) et celle de l'en-tête diffèrent de plus de `clock_tolerance_min` (5 min) ; un `filename_tz_h` faux lève donc `clock_off` sur un AudioMoth dont le commentaire porte le fuseau.
- Lot 7 de l'audit de portabilité (20/12/2026) (F69) : `qc.expected_duration_s` accepte un nombre, une liste de durées admises (la plus proche compte) ou un dictionnaire {jeu : nombre ou liste} ; un jeu absent du dictionnaire n'est pas contrôlé (noms comparés en NFC, X52). `expected_durations(datasets, durations, expected)` rend la durée attendue de chaque enregistrement (NaN = pas de contrôle), `duration_off_mask(datasets, durations, thresholds)` le drapeau ; `metadata_flags` et l'inventaire (`load_recordings`, `duration_classes`, dernier jour) les utilisent.
- Lot 8 de l'audit de portabilité (21/12/2026) (S77) : un relevé déclaré (`qc.surveys`) est un préfixe de dossiers du chemin en base (`_survey_rows` : « 2025 » couvre 2025/<site>/<micro>/…, le plus profond l'emporte ; avant : égal aux deux premiers dossiers) ; `site` se compare en texte (`site: 12`). `empty_surveys(recordings, thresholds)` : relevés déclarés qui ne couvrent aucun enregistrement, dits par `pipeline.survey_rule_lines` (clic 1, `kit … ingest`, `kit … flag`). Blanci : mêmes enregistrements couverts.

#### `apply_annotation_flags(con, recording_ids=None)` — [qc.py:1373](qc.py#L1373)

- Quand : après chaque annotation ([`service.append_span`](../service.py#L1253), `append_labels_bulk` (étiquetage en bloc d'un groupe), `_import_set`), au début de `service.retrain`, à la fin de `ingest`, dans `kit <détecteur> flag`.
- Écrit : la clé `annotated` des enregistrements donnés (ou de tous). Renvoie : le nombre d'enregistrements annotés et, par drapeau, le nombre de signalés.
- Fait : réécrit `annotated` d'après les derniers labels et les extraits encore valables ; un enregistrement qui n'est plus annoté perd la clé. Un label corrigé ou un extrait réécouté retire donc le drapeau qu'il avait posé.
- `annotation_flags(con, recording_ids=None)` ([qc.py:1349](qc.py#L1349)) : le calcul : le label `artefact_muffled` (ou l'ancien `artefact_in_bag`) pose `muffled`, le label `rain` ou une mention de pluie dans le commentaire pose `rain`. Un enregistrement annoté sans rien de tel a une liste vide.
- `_current_spans(con)` ([qc.py:1316](qc.py#L1316)) : les extraits encore valables, c'est-à-dire non recouverts en entier par un extrait plus récent.

#### `confirm_flags(con, recording_ids, flags)` et `keep_flags(con, recording_ids)` — [qc.py:256](qc.py#L256)

- Quand : aucune commande `kit` ne les appelle ; seul `scripts/son_etouffe/confirmer_drapeaux.py` le fait, après écoute.
- `confirm_flags` pose `confirmed_<drapeau>` (un des trois de `CONFIRMED_FLAGS`, sinon `ValueError`). `keep_flags` ([qc.py:280](qc.py#L280)) pose `keep`. Les deux renvoient le nombre d'enregistrements modifiés et lèvent `KeyError` pour un enregistrement absent de la base.
- Pourquoi (commentaires) : ce sont des clés propres, que ni l'inventaire ni le contrôle audio ne réécrivent. `keep` veut dire « écouté et gardé malgré un drapeau » et l'emporte sur tous les autres.

## `externes.py` : les bases annotées reçues

Range dans la base les annotations faites ailleurs (Raven Pro, tableur d'un partenaire), déposées dans `<dossier du détecteur>/annotations_recues/`. Lit : ces tables et la table `recordings`. Écrit : `spans` et `intervals`, seulement par `service.append_span` (source `external`), donc aussi `qc_flags.annotated`. Créé le 02/12/2026 (template de détecteurs) ; appelé par l'étape `inventaire` de la chaîne et par `kit <détecteur> import-annotations`.

#### `import_external(con, cfg, folder=None, *, annotator="externe", complete_files=True, margin_s=MARGIN_S)` — [externes.py:708](externes.py#L708)

- Quand : le lanceur `1_inventaire_qc` d'un détecteur, après l'inventaire (`pipeline.step_inventaire`), et `kit <détecteur> import-annotations` (`--partiel` : `complete_files=False`).
- Reçoit : la connexion, la configuration, le dossier (défaut `received_dir(cfg)`), le nom de l'annotateur, le mode. Renvoie : un rapport : `fichiers`, `lignes`, `extraits`, `deja_importes`, `intervalles`, `n_<code>` par cible, `autres`, `inconnus`, `introuvables`, `ambigus`, `lignes_ecartees`, `doublons`, `deja_annotes`, `chevauchements`, `erreurs`. Lève `FileNotFoundError` si le dossier n'existe pas ; une table illisible est comptée dans `erreurs`, jamais en silence.
- Fait : 1. lit toutes les tables (`.txt`, `.tsv`, `.csv`, sous-dossiers compris, cachés exclus) et regroupe leurs lignes par enregistrement (`match_recording`) : deux tables sur le même fichier (une par cible, par annotateur), ou un fichier écrit de deux façons (nom seul, chemin complet), vont dans le même extrait ; 2. par enregistrement : traduit les étiquettes (`label_resolver`), écarte les lignes aux bornes vides ou hors de l'enregistrement, ne garde qu'une fois un intervalle reçu deux fois (`doublons`), puis range un extrait du fichier entier (`complete_files` : le reste est du fond, `background`) ou un extrait par groupe d'intervalles élargis de `margin_s`. Un enregistrement déjà écouté hors de cette famille d'imports (poste, autre annotateur), ou déjà importé en extraits partiels (`--partiel` d'avant), n'a jamais d'extrait entier : il passe en extraits partiels (`deja_annotes`, `_history`). En extraits partiels, un intervalle d'une table déjà importée sur cet enregistrement (citée dans `fichiers_source` d'un extrait de la famille qui le couvre) n'est pas repris (l'extrait compte dans `deja_importes`) ; un extrait qui couvrirait entièrement un intervalle tracé ailleurs, ou, en extraits partiels, un intervalle encore valable d'un import d'avant dont il ne reprend pas les bornes, n'est pas rangé (`chevauchements`). La bande (Hz) et la piste de Raven suivent l'intervalle ; l'étiquette reçue, si elle diffère, va dans son commentaire. `conditions` : `fichiers_source` (liste triée des tables de l'extrait) et `import` = `annotations_recues`.
- Pourquoi : `dataset.current_intervals` invalide tout intervalle couvert par un extrait plus récent ; un extrait par table (version d'avant le correctif du 02/12/2026) faisait perdre, sur le même fichier, les intervalles de la première table, et un import « fichier entier » effaçait les intervalles du poste. Idempotent (clé : enregistrement, bornes au centième, annotateur, liste des tables), on peut relancer le lanceur. `MARGIN_S` = 0,5 s : la précision d'un cadre tracé à la main, et moins de la moitié d'une fenêtre de 3 s, donc un import partiel n'ajoute que des chants, jamais de fond (testé). Corrigé au lot 4 : relancer le clic 1 après une correction au poste (extrait entier sans chant) faisait revivre l'intervalle importé (un extrait partiel neuf, plus récent, le rétablissait) ; un `--partiel` suivi du clic 1 recouvrait l'import partiel d'un extrait entier, qui changeait en fond tout le reste du fichier, jamais écouté. Limites : une table modifiée sous le même nom n'est pas relue (la renommer : une table renommée est une table neuve ; c'est ce que dit le rapport pour rattacher une étiquette inconnue) ; une table ajoutée plus tard sur un enregistrement déjà importé en entier donne un nouvel extrait qui reprend aussi les intervalles d'avant (recomptés dans `intervalles`) ; une table retirée du dossier n'est plus reprise par l'extrait suivant.
- `_history(con, rid, annotator, length)` ([externes.py:626](externes.py#L626)) : ce que la base sait de l'enregistrement : `listened` (un extrait hors de la famille, ou un extrait de la famille qui ne couvre pas tout le fichier), `foreign` (bornes des intervalles hors de la famille), `imported` (bornes et tables de chaque extrait de la famille, `_source_tables`), `ours` (intervalles de la famille encore valables, `dataset.current_intervals`) ; famille : `_ours` (source `external`, même annotateur, `conditions.import`). Limite : sans durée en base, un extrait de la famille ne passe pour partiel que s'il commence après 0. `_covers(s0, s1, a, b)` : l'extrait couvre l'intervalle, au centième près (`_ROUNDING_S`, bornes rangées au centième par `append_span`). `_already(…, tables)` ([externes.py:691](externes.py#L691)) : la clé d'idempotence. `_channel(value)` : piste 0, 1 ou None, jamais NaN.
- `format_import_report(report)` ([externes.py:1004](externes.py#L1004)) : le rapport en quelques lignes, à afficher. Étiquettes inconnues : dit de les ajouter à `annotations.correspondances`, puis de renommer la table pour la réimporter (une table déjà lue n'est pas relue ; avant le lot 4, le message laissait croire qu'ajouter la correspondance suffisait).
- `received_tables(folder)` ([externes.py:434](externes.py#L434)) : les tables d'un dossier (`.txt`, `.tsv`, `.csv`, sous-dossiers compris, cachés exclus), triées ; publique depuis le lot 4 (ancien `_tables`), l'étape `inventaire` et le plan la comptent.
- `received_dir(cfg)` ([externes.py:423](externes.py#L423)) : `<cfg.detecteur.dossier>/annotations_recues`.
- Lot 8 de l'audit de portabilité (21/12/2026) (S72 à S75, F13 à F15) : exports du poste posés à la racine (`kit_exports`) laissés à `service.import_answers` et dits (`exports_du_poste`) ; lignes groupées par fichier et colonnes `jeu`, `site`, `micro` ; `match_recording` reçoit ces colonnes et le dossier de la table ; nouvelles clés `non_inventories` (fichier cité présent sous `paths.raw` mais pas en base : `_on_disk`), `dossiers_differents`, `ignorees` (`NotAnAnnotationTable`, pas une erreur) ; `doublons` compte aussi les sélections Raven en double ; une ligne sans début ni fin vaut le fichier entier (écartée sans durée en base).

#### `read_external_annotations(path)` — [externes.py:196](externes.py#L196)

- Quand : dans `import_external`, une table à la fois.
- Reçoit : une table de sélection Raven ou un CSV. Renvoie : une ligne par sélection : `file`, `start_s`, `end_s`, `label`, `f_min_hz`, `f_max_hz`, `channel` (0, 1, 2… ou None, colonne objet : une table Raven, colonnes `Selection` et `View` ou nom `….Table.n.selections`, numérote à partir de 1, un CSV générique à partir de 0, comme le poste (S69) ; toute piste gardée (S63), celle que le fichier n'a pas est rangée sans piste à l'import, `pistes_hors_fichier` ; jamais NaN, que `append_span` refuserait en perdant tout l'extrait), `line`. `ValueError` si le début, la fin, l'étiquette ou le fichier manquent (le message nomme les colonnes attendues et lues).
- Fait : texte en UTF-8, sinon Windows-1252 ; séparateur le plus fréquent de l'en-tête (tabulation, « ; », « , ») ; virgule décimale acceptée ; colonnes reconnues sans casse, accents, unités ni tirets bas (`COLUMNS`, `_column_key`) ; une seule ligne par sélection Raven (vue `Spectrogram`, `Selection` unique) ; `File Offset (s)` remplace le début d'une sélection d'une suite de fichiers ; sans colonne de fichier, le nom de la table `<audio>.Table.1.selections.txt`.
- Lot 8 de l'audit de portabilité (21/12/2026) : sélections Raven dédoublonnées sur (fichier, numéro), sinon (numéro, bornes, piste) (S72 : tables réunies, numérotées chacune depuis 1), lignes retirées dans `attrs['doublons']` ; étiquettes d'Audacity sans en-tête (`_audacity_labels`, fichier au nom de la table, bande des lignes « \ ») et texte UTF-16 (F13) ; table sans colonne de temps ni d'étiquette : `NotAnAnnotationTable` (F13) ; sans colonnes de début ni de fin, chaque ligne vaut le fichier entier (0, +inf, F15) ; colonnes `dataset`, `site`, `mic` (F14) ; export du poste (colonne `span_id`, `is_kit_export`) refusé avec la marche à suivre (S73).

#### `label_resolver(cfg=None)` — [externes.py:348](externes.py#L348)
- Lot 9 de l'audit de portabilité (21/12/2026) : S98, une cible notée douteuse (« ? » n'importe où, « douteux », « incertain », « prob. », « cf. »… : `DOUBT_WORDS`, `_doubt`) donne `<code>_uncertain`, écartée (avant : `_label_key` effaçait le « ? », cible certaine) ; S99, une étiquette inconnue devient `inconnu_<nom>` (`labels.UNKNOWN_PREFIX`), vide `inconnu_sans_etiquette` : écartée de l'apprentissage (avant : `custom_…`, négatif dur) ; les `synonymes` d'une cible (`cibles.yaml`) sont reconnus ; F34, une correspondance peut viser une étiquette hors cibles du schéma (`background`, `bird`, `rain`… : `labels.OTHER_LABELS`), pas une étiquette reçue telle quelle.
- Relecture du lot 9 (21/12/2026) (S98) : le doute est lu avant `annotations.correspondances` : « tir ? » d'une correspondance `tir: coup_de_feu` (Gunshot) donne `coup_de_feu_uncertain` (avant : cible certaine, le « ? » effacé par `_label_key`) ; une correspondance écrite avec son mot de doute (« strix probable » → strix) fait foi.

- Quand : une fois par import.
- Renvoie : une fonction étiquette reçue → (étiquette d'intervalle, reconnue ?). Reconnues : code, nom d'espèce, nom court de `cibles.yaml` (sans casse, accents ni ponctuation : « A. blanci » = « a blanci »), étiquettes du poste (`<code>_chorus`, `false_friend`, `custom_…`), clés de `annotations.correspondances`. Inconnue : `custom_<nom simplifié>` (`annotation.etiquettes.slug`, comme le poste), vide : `custom_sans_etiquette`. `ValueError` si une valeur de la table de correspondance n'est pas reconnue.

#### `match_recording(index, file)` — [externes.py:486](externes.py#L486)

- Quand : pour chaque fichier cité par une table.
- Renvoie : ((recording_id, durée) ou None, « ok » / « introuvable » / « ambigu »). Règle : même nom sans extension ; plusieurs (AudioMoth), les dossiers donnés départagent, du plus proche au plus lointain (un chemin complet de Raven convient). Fonctionne dans les deux modes d'identifiant, car il compare les chemins rangés, pas les identifiants.
- Lot 8 de l'audit de portabilité (21/12/2026) : `match_recording(index, file, *, where=None, folder=None)`. S74 : un chemin relatif (celui d'un CSV) doit correspondre en entier au chemin en base, sinon « dossier différent » (avant : l'unique homonyme d'une autre carte était pris) ; un chemin absolu (Raven `Begin Path`) ne départage que des homonymes. F14 : encore ambigu, `where` (jeu, site, micro de la table) puis `folder` (dossier de la table sous `annotations_recues/`, devant un nom sans dossier) départagent. L'index porte (jeu, site, micro) en quatrième élément.
- Reprise du lot 8 après relecture (21/12/2026) : les parties « . » d'un chemin cité (`./bois/m1/…`) sont ignorées (avant : « dossier différent » à tort) ; un chemin absolu qui nomme un dossier du chemin en base (le plus haut trouvé fait ancre) puis, sous cette ancre, un dossier que ce chemin n'a pas est « dossier différent » (`_anchored_conflict` : `E:/jeu1/lisiere/m1/enreg_008` ne désigne plus l'unique `jeu1/bois/m1/enreg_008`) ; un chemin sans ancre (copie sur le Bureau, carte renommée) reste départagé comme avant ; le dossier de la table départage aussi un chemin absolu (`Begin Path` de Raven), plus seulement un nom seul.

## `labels.py` : les labels et les commentaires

Des listes de référence et des fonctions de lecture de texte. Ne lit pas la base, n'écrit rien. Utilisé par `service.py` (contrôle de ce qu'on enregistre), le poste d'annotation, `qc.py`, `dataset.py`.

#### `read_targets`, `check_target_code`, `TARGET_CODES`, `target_of`, `edges_of`, `signal_of`, `POSITIVE_LABELS`, `LABELS`, `QUALITIES`, `SOURCES` — [labels.py:274](labels.py#L274)

- `read_targets(path=None, detecteur=None)` ([labels.py:274](labels.py#L274)) : les cibles du détecteur, une ou plusieurs espèces ou taxons, lues à l'import dans le `cibles.yaml` du détecteur du processus (`TARGET_FILE = detecteurs.targets_file()`, [labels.py:22](labels.py#L22) ; Blanci : `detecteurs/Blanci/cibles.yaml`, ex-`config/cible.yaml`) : code, nom, nom court, zones tampons et bloc `signal` de chacune, tampons par défaut ; l'ancien format à une cible est relu. Fichier manquant ou sans cible : `FileNotFoundError` (« cibles du détecteur X introuvables : … ; `kit <nom> nouveau` en écrit une ») ou `ValueError` (« aucune cible », ou aucune cible avec un code), pour tout détecteur, jamais une cible d'emprunt. Avant le n° 228, le détecteur par défaut (Blanci) retombait sur A. blanci (`_TARGETS_DEFAULT`, supprimée) ; un `cibles.yaml` absent arrête maintenant Blanci comme les autres. Chaque code passe par `check_target_code`. Pourquoi (docstring) : pour en étudier d'autres, on change ce fichier et la base annotée, pas le code ; le détecteur doit être connu avant l'import (lanceur `kit <détecteur> <commande>`).
- `check_target_code(code, taken)` ([labels.py:138](labels.py#L138)) et `target_labels(code)` ([labels.py:125](labels.py#L125)) : refusent (`ValueError`) un code dont une étiquette (`<code>`, `_solo`, `_chorus`, `_uncertain`) est déjà une étiquette hors cibles (`OTHER_LABELS`, [labels.py:28](labels.py#L28) : `rain`, `uncertain`…), un drapeau (`FLAG_NAMES`, [labels.py:92](labels.py#L92) : `muffled`, `keep`…) ou une étiquette d'une autre cible ; le message propose un autre code (`rain` → `pluie`, sinon `<code>_cible`). `FLAG_NAMES` est tenue ici parce que `qc.py` importe `labels.py` ; un test vérifie qu'elle contient tous les drapeaux de `qc.py`. Pourquoi : un détecteur Rain de code `rain` aurait mêlé son chant au drapeau de pluie posé à l'écoute et à la classe négative `rain`.
- Lot 12a de l'audit de portabilité (21/12/2026) : F42, `check_target_code` impose `CODE_PATTERN` (`[a-z][a-z0-9_]*` : le code entre dans le nom du dossier de tête, « a:b » échouait à l'enregistrement sous Windows, « x/y » faisait un sous-dossier) et refuse les préfixes `RESERVED_PREFIXES` (`custom_`, `inconnu_`), avec `nouveau.code_from(code)` proposé. S17 : `read_targets` lève ValueError pour une cible sans code ou un code déjà pris (casse ignorée), avec le numéro de l'entrée (avant : sautée sans un mot). F43 : `_short` n'abrège qu'un binôme latin (`nouveau.short_name`).
- Dérivés des codes (`TARGET_CODES`, `("blanci",)` aujourd'hui) : `CHORUS_LABELS`, `UNCERTAIN_LABELS`, `TARGET_INTERVAL_LABELS` (intervalles qui disent une cible : `service.INTERVAL_LABELS`, `channels.HEARD_LABELS`), `TARGET_NAMES` et `TARGETS_TEXT` (libellés). `target_of(label)` ([labels.py:384](labels.py#L384)) : la cible d'une étiquette (« blanci_chorus » → « blanci »), None hors cibles ; `edges_of(label)` ([labels.py:452](labels.py#L452)) : ses tampons, ceux par défaut hors cibles (`dataset.interval_labels` s'en sert intervalle par intervalle). `signal_of(cfg, target)` : les réglages du signal d'une cible (bande, durée des notes, intervalles entre notes, seuil des débuts de notes), la section `signal` de la configuration remplacée clé par clé par le bloc `signal` de la cible (`TARGET_SIGNALS`) ; `signals_of(cfg)` : ceux de toutes les cibles ; lus par le traitement du signal, les portes en amont, la fusion et les baselines. `target_part(target, sep)` : le suffixe d'identifiant d'une cible (« :kwata »), vide s'il n'y en a qu'une. L'export compte les fenêtres de chaque cible (`n_<code>`).
- `foundation_classes(encoder, target)` ([labels.py:418](labels.py#L418)) : les classes d'un modèle de fondation qui disent la cible, lues dans le bloc `modeles_fondation` de son `cibles.yaml` (`TARGET_FOUNDATION`, contrôlé par `_foundation_block`, [labels.py:189](labels.py#L189)) : `classe` (la sortie du modèle), `variante` facultative (`max` ou `difference` sur au moins 2 classes), `voisines` pour mémoire ; None si le modèle n'en a aucune. Un identifiant de stock compte comme le nom de son encodeur (« perch_v2-…@o70 » → « perch_v2 »). Une forme inattendue est refusée (`ValueError`) : une faute de frappe ne doit pas faire lire un autre logit. Lu par `scripts/lancer.py` (refus de `logit` sans classe ni extracteur) et `scripts/tirs_pluie_kwata/comparer.py` (concurrents sans entraînement). Pourquoi par cible : la classe dépend de ce qu'on détecte, pas du détecteur ; un détecteur à plusieurs cibles en a une par cible.
- `POSITIVE_LABELS` : `blanci`, `blanci_solo`, `blanci_chorus`, tirés du code. C'est la définition de « positif » pour tout le projet (19 fonctions hors tests y font référence) ; le filtre de contenu du poste prend, lui, les espèces du projet (`etiquettes.species_positives`).
- `LABELS` ([labels.py:458](labels.py#L458)) : les 15 labels acceptés, `POSITIVE_LABELS` + `UNCERTAIN_LABELS` + `OTHER_LABELS`. `service.append_span` et `append_labels_bulk` s'en servent pour vérifier ce qu'ils reçoivent ; les labels de fenêtre d'avant le poste (table `labels`) sont lus avec les mêmes. `artefact_in_bag` est l'ancien nom de `artefact_muffled`, encore lu.
- `QUALITIES` : `A`, `B`, `C`. `SOURCES` : les 14 origines possibles d'un label, c'est-à-dire la méthode qui a proposé la fenêtre (DECISIONS n° 99). Le commentaire explique les moins évidentes : `bulk`, `gap`, `flag`, `external`, `plan`.
- S44 (lot 3b) : une clé de cible inconnue est refusée (`TARGET_KEYS`) ; le bloc `ecologie` d'une cible (`peak_hours_local`, `activity`, `phenology`, plages vérifiées) va dans `TARGET_ECOLOGY`, et `config_for(cfg, target)` ([labels.py:428](labels.py#L428)) le pose sur la configuration (heures de pic remplacées, `activity` fusionnée, `selection.phenology` remplacée ; sans bloc : `cfg` lui-même) pour l'activité, la phénologie et le minage « improbable ».
- Lot 9 de l'audit de portabilité (21/12/2026) : S99, clé de cible `synonymes` (liste, ou un nom seul : `_synonyms`), autres noms de la cible dans les tables reçues ; `UNKNOWN_PREFIX` (`inconnu_`) et `is_unknown` : étiquette reçue non reconnue, écartée (`dataset.interval_labels`). F32 : `service.append_labels_bulk` accepte aussi une étiquette ajoutée (`custom_…`), comme `append_span` ; `append_span` accepte `inconnu_…` et les étiquettes hors cibles (`OTHER_LABELS`) visées par une correspondance (F34, `service.interval_label_allowed`). S100 : `check_target_code` est inchangé (refuser `pluie` aurait cassé le `cibles.yaml` de Rain) ; la collision est réglée dans les classes de la tête multiclasse (`regularization.outside_class`).

#### `comment_fields(comment)` — [labels.py:586](labels.py#L586)

- Quand : à chaque réponse du poste qui porte un commentaire ([`workbench.save_span`](../annotation/workbench.py#L1139)), et à l'import d'annotations (`service._import_set`).
- Reçoit : le commentaire libre. Renvoie : `{"tags": […], "co_occurring": […]}`, ou `{}` pour un commentaire vide.
- Fait : normalise le texte, cherche les mots de `CONDITION_TAGS` (second plan, lointain, pluie, bruit, point d'interrogation) et les espèces citées. Ne décide jamais du label (docstring).
- `normalize(text)` ([labels.py:488](labels.py#L488)) : minuscules, sans accents ni espaces multiples.
- `find_species(norm)` ([labels.py:569](labels.py#L569)) : les espèces de `SPECIES_RULES` citées, dans l'ordre du texte ; un « Hyalinobatrachium sp. » est retiré si une espèce de ce genre est citée.
- `SpeciesRule`, `SPECIES_RULES` ([labels.py:505](labels.py#L505)) : 21 règles (12 oiseaux, 9 amphibiens), chacune un motif, une famille et un nom. Le commentaire les présente comme les faux amis relevés à l'annotation ; les commentaires y portent trois mentions « [À VÉRIFIER] » (les noms d'oiseaux, « piau », « A. hahneli »).

## `dataset.py` : des annotations aux fenêtres étiquetées

Le plus gros fichier du dossier. Lit : les tables `labels`, `windows`, `spans`, `intervals`, `recordings`, et un stock d'embeddings (`embedded_training_set`). N'écrit rien. Depuis le n° 231 (09/12/2026), le jeu ne contient que des fenêtres écoutées : plus de négatif présumé (fenêtre jamais écoutée tirée près des positifs, ancien `paired_negatives`, retiré). Utilisé par `service.py`, `evaluation/`, `combination/`, `annotation/`, `heads/baselines.py`, `exploration/`. La docstring en tête du fichier donne les règles en détail ; ce qui suit dit qui fait quoi.

### Lire les annotations

#### `current_labels(con)` — [dataset.py:176](dataset.py#L176)

- Quand : dès qu'on a besoin des labels de fenêtres : `training_set`, `benchmark_recordings`, `benchmark_folds`, `frozen.freeze`, `workbench.annotation_status`, `service.export_annotations`, `explore.py`, le tableau de bord.
- Renvoie : un tableau, le dernier label de chaque fenêtre annotée (une correction est une ligne plus récente), avec l'enregistrement, le décalage, la durée, la qualité, la source et le commentaire.

#### `load_spans(con, annotator=None)` — [dataset.py:206](dataset.py#L206)

- Quand : dès qu'on a besoin de l'annotation par intervalles : mêmes appelants que `current_labels`, plus `qc.positive_recordings` et `evaluation/qc_calibration.labelled_windows`.
- Renvoie : deux tableaux, les extraits écoutés et les intervalles ; au besoin ceux d'un seul annotateur ou d'une liste.
- `annotator_filter(annotator, column="annotator")` ([dataset.py:190](dataset.py#L190)) : la condition SQL correspondante ; `None` dans la liste veut dire « les lignes sans annotateur ». Aussi appelée par trois fonctions de `workbench.py`.
- S37 (lot 3b) : à plusieurs cibles, colonne `searched` : les cibles cherchées dans l'extrait (`conditions.targets` du poste ; absent : toutes).

#### `current_intervals(spans, intervals)` — [dataset.py:411](dataset.py#L411)

- Quand : avant d'utiliser des intervalles : `interval_labels`, `_positive_intervals`, `annotated_spans`, `frozen.freeze`, `selection.gap_candidates`, `workbench.annotated_recordings`.
- Renvoie : les intervalles encore valables. Un intervalle est remplacé dès qu'un extrait plus récent le couvre en entier : c'est la correction en ajout seul, comme pour les labels.
- Lot 12b de l'audit de portabilité (21/12/2026) (S93) : « plus récent » par date d'écoute puis `span_id` (`version_rank` ; sans `created_at`, l'ordre des `span_id`), de même dans `interval_labels`, `qc._current_spans` et `externes._history` ; `load_spans` rend `created_at`. Un import plus ancien qu'une écoute qui le recouvre est compté (`older`, `service.import_warnings`).

#### `heard_recordings(con, target)` — [dataset.py:980](dataset.py#L980)

- Lot 10 de l'audit de portabilité (21/12/2026) (S107) : nouvelle fonction.
- Quand : `service.ranked_points`, pour le statut « vérifié positif » des points (« présence confirmée » dans `results/aggregate.rank_points`).
- Reçoit : la base et un code de cible. Renvoie : les enregistrements où une écoute a entendu la cible, sûre (ni douteuse ni de bord) : label courant d'une fenêtre (`current_labels`), hors verdicts d'un autre détecteur (`DETECTOR_VERDICT_SOURCES`), ou intervalle encore valable de la dernière version d'un extrait (`current_intervals`, règle de comptage des positifs de CLAUDE.md).
- Pourquoi : aucun code n'écrivait `verified_positive` ; un point dont tous les positifs étaient annotés restait « à vérifier » (Kwata : aucun de ses 83 points ne pouvait être confirmé).

### Donner un label à chaque fenêtre de la grille

#### `interval_labels(spans, intervals, grid, min_overlap=0.5, start_s=0.07, end_s=0.2)` — [dataset.py:472](dataset.py#L472)
- Lot 9 de l'audit de portabilité (21/12/2026) (S99) : un intervalle `inconnu_…` est un doute sur toutes les cibles : une fenêtre qui le touche sans cible certaine prend le label `uncertain` (`UNKNOWN_EXCLUDED`, dans `EXCLUDED_LABELS`), écartée ; à plusieurs cibles, toutes les cibles non certaines de la fenêtre passent dans `targets_excluded`.

- Quand : dans `training_set` ; au poste, pour dire ce qui est déjà écouté (`workbench.annotation_status`, `workbench.progress`) ; dans `evaluation/qc_calibration.labelled_windows`.
- Reçoit : les extraits, les intervalles, et une grille de fenêtres (identifiant, enregistrement, décalage, durée), quelle que soit sa durée de fenêtre. Renvoie : un tableau avec le label de chaque fenêtre, `y` (1 ou 0), la qualité, le commentaire.
- Fait, pour chaque fenêtre, dans cet ordre : 1. **positive** (`blanci`, ou `blanci_chorus` si un des intervalles l'est) si elle recouvre assez un intervalle sûr ; 2. sinon `blanci_uncertain` si elle touche un intervalle « A. blanci ? » ; 3. sinon `edge` si elle ne fait qu'effleurer un intervalle ; 4. sinon `false_friend` si elle recouvre assez un intervalle « faux ami » ; 5. sinon le label du reste de l'extrait (`other_label`) si elle est entièrement écoutée ; 6. sinon pas de ligne.
- « Recouvrir assez » : la durée commune atteint le plus petit de trois seuils : la moitié de l'intervalle, la moitié de la fenêtre, et 0,07 s si la fenêtre contient le début de l'intervalle, 0,2 s sinon.
- Pourquoi (commentaire, DECISIONS n° 182, 183, 201) : avec des fenêtres qui se recouvrent de moitié, la règle de la moitié garantit au moins une fenêtre positive par intervalle. Les deux seuils de bord suivent la précision du tracé : le début d'un intervalle est posé sur l'attaque de la note, la fin dans sa décroissance, bien moins nette.
- Détail : la qualité est celle de l'intervalle s'il en porte une, sinon celle de son extrait. Les fenêtres `blanci_uncertain` et `edge` sortent avec `y = 0` : c'est à l'appelant de les écarter (`EXCLUDED_LABELS`, [dataset.py:63](dataset.py#L63)).
- `_within_union(w0, w1, s0, s1)` ([dataset.py:440](dataset.py#L440)) : dit si une fenêtre est entièrement couverte par la réunion des extraits ; deux extraits qui se touchent (4 × 30 s d'un enregistrement) comptent pour une seule plage.
- Plusieurs cibles (S41, S37, lot 3b) : colonnes `targets_present` (cibles sûres de la fenêtre, jointes par « | ») et `targets_excluded` (douteuses, de bord ou non cherchées dans l'extrait, sans une sûre) ; `target_y` lit `targets_present`, `target_mask(data, target)` ([dataset.py:116](dataset.py#L116)) et `select_target(data, target, X=None)` ([dataset.py:125](dataset.py#L125)) gardent les fenêtres qui jugent la cible. Une fenêtre douteuse ou de bord sans cible sûre reste écartée pour toutes. Une seule cible : rien ne change.
- Lot 7 de l'audit de portabilité (20/12/2026) (S83) : `durations` ({recording_id : durée}, facultatif) borne la fenêtre à la fin du fichier avant de juger qu'un extrait la couvre : un clip de 2,5 s écouté en entier donne un négatif pour sa fenêtre nominale de 3 ou 5 s (complétée de zéros par l'encodeur ; avant : sautée, 99,8 % des négatifs de Gunshot perdus). `training_set` passe `recording_durations(con)` ; `workbench` et `qc_calibration` aussi.

#### `transfer_labels(annotations, grid)` — [dataset.py:721](dataset.py#L721)

- Quand : dans `training_set`, pour les annotations par fenêtres (celles d'avant les intervalles) ; aussi `explore.recording_windows`.
- Reçoit : les annotations (enregistrement, décalage, durée, label) et la grille. Renvoie : les fenêtres de la grille qui héritent d'un label, avec `y`.
- Fait : une fenêtre hérite si elle contient l'annotation (annotation courte de 3 s) ou si elle y est contenue (annotation d'enregistrement entier) ; celles qui ne font que chevaucher sont écartées (DECISIONS n° 4). Une fenêtre qui hérite à la fois d'un positif et d'un négatif est retirée.

### Les faux négatifs suspects

L'ancienne section « négatifs appariés » (`paired_negatives`, `pairing_options`, `_pairing_pools`, `PAIRING_STRATEGIES`, `_overlapping_windows`) a disparu au n° 231 : un négatif est désormais une fenêtre entièrement écoutée sans la cible.

#### `gap_radius_of(cfg)` — [dataset.py:156](dataset.py#L156)

- Quand : chez chaque appelant de `embedded_training_set` ou de `training_set` qui a la configuration (`service.py`, `evaluation/`, `combination/stacking.py`, `heads/baselines.py`, `annotation/selection.py`, `explore.py`, `scripts/comparaison_biophonia/oof_blancibird.py`).
- Renvoie : le rayon des faux négatifs suspects (n° 102), `signal_processing.gap_radius_s` de la configuration, `GAP_RADIUS_S` par défaut.

#### `suspect_false_negatives(windows, grid, positive_windows, radius)` — [dataset.py:754](dataset.py#L754)

- Quand : dans `training_set`, seul appelant.
- Renvoie : pour chaque fenêtre négative, vrai si des annotations positives l'encadrent à moins de `radius` dans le même enregistrement. La fenêtre reste négative ; la colonne `suspect_fn` sert à la proposer à la réécoute (docstring de `training_set`, n° 85 et 102).
- `positive_annotations(labels, exclude_recordings=None)` ([dataset.py:744](dataset.py#L744)) : les annotations positives courantes (enregistrement, décalage, durée), jeu gelé exclu.

### Assembler le jeu

#### `NO_LISTENED_NEGATIVE`, `single_class_error(encoder_id, y, which="")` — [dataset.py:139](dataset.py#L139), [dataset.py:147](dataset.py#L147)

- `single_class_error` : la `ValueError` « <stock> : une seule classe dans le jeu étiqueté (<cause>) » ; sans aucun négatif, la cause est `NO_LISTENED_NEGATIVE` : seules les fenêtres écoutées comptent (DECISIONS n° 231), et la consigne (déclarer les clips écoutés sans la cible : table « fond » dans `annotations_recues/`, ou une file du poste, lanceur 4_annoter). Levée par `service.train_and_register`, `evaluation/benchmark.benchmark_encoder` et `evaluation/head_benchmark.benchmark_data`.
- Pourquoi (audit de portabilité, F31) : un jeu public importé sans ses clips négatifs (Gunshot, Rain, Kwata) n'avait plus aucun négatif depuis le n° 231, et l'entraînement s'arrêtait sur « une seule classe » sans dire pourquoi.

#### `training_set(con, grid, exclude_recordings=None, gap_radius_s=GAP_RADIUS_S, detector_verdicts=False)` — [dataset.py:863](dataset.py#L863)

- Quand : dans `embedded_training_set` ; directement dans [`service.evaluate_frozen`](../service.py#L2217) et `heads/baselines.evaluation_windows`.
- Reçoit : la connexion, la grille d'un stock, les enregistrements à exclure (le jeu gelé), le rayon des faux négatifs suspects, et `detector_verdicts` (prendre ou non comme labels les vérifications de BlanciNet importées, `DETECTOR_VERDICT_SOURCES`). Renvoie : un tableau de fenêtres étiquetées, toutes écoutées, avec `y`, `suspect_fn`, `row` (le rang dans la grille), `listened` (part écoutée de l'enregistrement), `point` (le groupe des folds) et `site`.
- Fait : 1. retire le jeu gelé de la grille, des labels et des extraits ; 2. calcule les labels venus des intervalles et ceux venus des annotations par fenêtres, et les réunit ; 3. met de côté les fenêtres douteuses (`EXCLUDED_LABELS`) ; 4. marque les faux négatifs suspects (les verdicts de BlanciNet comptent ici comme positifs, même quand ils ne sont pas des labels). Aucune fenêtre non écoutée n'est ajoutée (n° 231).
- `listened_share(grid, heard)` ([dataset.py:805](dataset.py#L805)) : la part écoutée de chaque enregistrement, ses fenêtres de la grille couvertes en entier par le temps écouté (`heard` : fenêtres étiquetées, doutes compris, et extraits, réunis par `_union_by_recording`) sur toutes ses fenêtres de la grille ; ≈ 0,25 pour un extrait de 30 s d'un enregistrement de 2 min. Le temps et non les labels de la grille : des labels sur des fenêtres de 3 s sans chevauchement couvrent aussi les fenêtres au pas de 1,5 s qui les chevauchent. Au niveau enregistrement, un négatif écouté à moins de 95 % n'est pas jugé (`evaluation/evaluate.to_recordings`, S4 de l'audit de portabilité).
- `_union_by_recording(intervals)` ([dataset.py:842](dataset.py#L842)) : les intervalles écoutés d'un même enregistrement qui se touchent ou se chevauchent, réunis en un seul.
- `_merge_labelled(*parts)` ([dataset.py:780](dataset.py#L780)) : la réunion de l'étape 2 ; une fenêtre que les deux sources étiquettent en désaccord est écartée.
- `_positive_intervals(spans, intervals)` ([dataset.py:792](dataset.py#L792)) : les intervalles positifs valables, au même format que `positive_annotations`. Aussi appelée par `qc.positive_recordings`.

#### `embedded_training_set(con, store, window_s, filters=None, exclude_recordings=None, gap_radius_s=GAP_RADIUS_S, detector_verdicts=False)` — [dataset.py:935](dataset.py#L935)

- Quand : avant tout entraînement ou toute évaluation sur un stock : [`service.train_and_register`](../service.py#L289), `evaluate_holdout`, `similarity_search`, `run_clustering`, `compute_tokens`, `upstream_bench`, `evaluation/benchmark.benchmark_encoder`, `evaluation/head_benchmark.benchmark_data`, `combination/stacking.py`, `annotation/selection.py`, `explore.corpus_prototypes` (13 fonctions).
- Reçoit : la connexion, le stock d'embeddings, la durée de fenêtre. Renvoie : `(data, X)` : le tableau de `training_set` avec une colonne `gated`, et les embeddings alignés ligne à ligne.
- Pourquoi (docstring) : c'est le point d'entrée commun du benchmark et de l'entraînement, pour que les deux voient exactement les mêmes labels.

### Pour le benchmark

#### `benchmark_recordings(con)` et `benchmark_subset(con, cfg)` — [dataset.py:967](dataset.py#L967)

- Quand : `benchmark_subset` ([dataset.py:994](dataset.py#L994)) dans `kit <détecteur> embed --subset benchmark` et `kit <détecteur> onsets --subset benchmark` ; `benchmark_recordings` aussi dans `heads/baselines.evaluation_windows`.
- Renvoie : les enregistrements dont le benchmark a besoin : les annotés (labels de fenêtres hors `EXCLUDED_LABELS`, ou extraits écoutés), et eux seuls, triés par chemin ; plus de colonne `role` ni de paramètre.
- Détail : `benchmark_subset` renvoie `benchmark_recordings(con)` ; `cfg` n'est gardé que pour la forme des appels. Avant le n° 231, il ajoutait les candidats aux négatifs présumés (stratégie `mixed`, drapeaux du détecteur) : retiré.

#### `benchmark_folds(con, n_splits=5, seed=0, exclude_recordings=None)` et `folds_for(con, cfg)` — [dataset.py:1001](dataset.py#L1001)
- Lot 9 de l'audit de portabilité (21/12/2026) (B22) : le groupe de chaque enregistrement est `fold_groups(recordings_table(con))` : son point, ou, quand tout le détecteur tient sur un seul point (hydrophone unique, AudioMoth seul, clips vidés à plat), l'enregistrement (« <point>#<recording_id> ») ; `training_set` rend ce même groupe dans `point`, `recording_groups(con, by)` le donne aux statistiques de stock (R19, R20), au réservoir R81 et au tirage avec remise de `run_benchmark`. `intra_point_note(con)` rend `INTRA_POINT` (« évaluation intra-point, pas hors site… ») pour un tel détecteur : `train`, `heads`, `benchmark`, `baselines` et l'étape `tetes` le disent. Avant : « au moins deux groupes sont nécessaires », le détecteur ne scorait jamais.

- Quand : `folds_for` ([dataset.py:1067](dataset.py#L1067)) avant toute validation croisée : `service.train_and_register`, `evaluate_holdout`, `upstream_bench`, `evaluation/benchmark.py`, `evaluation/head_benchmark.py`, `combination/`, `heads/baselines.run_baselines`, `heads/detectors/base.evaluate_detector` (9 fonctions).
- Renvoie : un dictionnaire point d'écoute → numéro de fold.
- Pourquoi (docstring, DECISIONS n° 91) : les folds sont calculés sur les enregistrements annotés, jamais sur les fenêtres d'un encodeur. Deux encodeurs, une baseline ou une fusion voient donc exactement les mêmes micros tenus à l'écart dans chaque fold.
- Détail : `folds_for` lit le nombre de folds et la graine dans `cfg["head"]` et exclut le jeu gelé. Le calcul lui-même est dans `evaluation/evaluate.fold_assignment`.
- Plusieurs cibles (B15 du lot 3a de l'audit de portabilité) : la strate d'un enregistrement est la signature de ses cibles (`_target_signatures` : somme des 2**i des cibles i entendues, label positif ou intervalle positif valable ; 0 sans cible), pas l'union. Sur l'union, les deux points d'une cible rare tombaient souvent dans le même fold (7 graines sur 20 dans le test à 15 points), et la tête de cette cible n'avait alors aucun positif à apprendre. Une seule cible : strates 0 et 1, folds inchangés.

### Tables et export

#### `recordings_table(con)` — [dataset.py:645](dataset.py#L645)

- Quand : dès qu'on a besoin de la table des enregistrements : 25 fonctions hors tests.
- Renvoie : toute la table `recordings`, avec une colonne `point` = `site/micro`. C'est ce `point` qui sert de groupe aux folds.
- `recordings_info(con, recording_ids)` ([dataset.py:633](dataset.py#L633)) : la même chose pour quelques enregistrements seulement. Pourquoi (docstring) : lire toute la table coûtait 0,7 s à chaque export du poste.
- `local_minutes(start_utc, utc_offset_h)` ([dataset.py:709](dataset.py#L709)) et `local_days` ([dataset.py:716](dataset.py#L716)) : minute du jour et jour calendaire en heure locale ; appelées par `annotation/plan.py`, `annotation/workbench.py` et `service.py`.
- Lot 4 de l'audit de portabilité (20/12/2026) : `local_minutes` et `local_days` acceptent un décalage par ligne (`core.heures.utc_offsets`) ; NaN sans `start_utc`.
- Lot 8 de l'audit de portabilité (21/12/2026) (S81) : le point est `point_of(recordings)` : « site/micro », et « jeu/site/micro » pour un couple site/micro présent dans plusieurs jeux (deux partenaires aux dossiers S1/M1). Blanci : aucun couple partagé, points et folds inchangés. Limite (reprise après relecture) : le nom dépend de toute la table ; un jeu ajouté qui reprend un couple site/micro d'un jeu déjà là renomme aussi les points de ce jeu-là (folds, jeux gelés et empreintes hors-fold à refaire, ce que `kit … ingest` dit), et un même enregistreur reposé au même site dans deux jeux-campagnes fait deux points.

#### `annotated_spans(con)`, `add_versions(extracts)`, `reannotations(extracts)` — [dataset.py:309](dataset.py#L309)

- Quand : dans [`service.annotation_tables`](../service.py#L1439), d'où `kit <détecteur> export-labels` (`export_annotations`), le fichier à envoyer du poste (`write_answers`) et sa fenêtre « Voir mes annotations » (`app.my_tables`) ; les deux premières aussi dans `annotation/verification.verification_sample`.
- `annotated_spans` renvoie deux tableaux lisibles (un extrait par ligne, un intervalle par ligne), avec le fichier, le site, le micro, l'heure, et `valable` faux pour un intervalle remplacé.
- `add_versions` ([dataset.py:309](dataset.py#L309)) repère les versions successives d'un même extrait : même enregistrement, même annotateur (casse ignorée), recouvrement d'au moins la moitié du plus court (`SAME_EXTRACT_OVERLAP`). Ajoute `version`, `n_versions`, `remplace_par`. Versions ordonnées par date d'écoute puis `span_id` (`version_rank`, comme `current_intervals` ; lot 12b de l'audit de portabilité, S93, relecture du 21/12/2026) ; `reannotations` aussi.
- `reannotations` ([dataset.py:346](dataset.py#L346)) met côte à côte la première et la dernière version de chaque extrait réécouté.
- `_last_version(i, replaced_by)` ([dataset.py:303](dataset.py#L303)) : suit la chaîne des remplacements jusqu'à la dernière version.

## `frozen.py` : le jeu gelé

Le jeu de test : une liste d'enregistrements figée, versionnée, qui ne sert jamais à entraîner ni à régler. Lit : les fichiers `jeu_gele_<version>.csv` de `paths.frozen_test`, et la base pour le bilan d'un gel. Écrit : un nouveau fichier `jeu_gele_<version>.csv`, mis en lecture seule. Utilisé par `service.py`, `evaluation/`, `combination/`, `annotation/selection.py`, `heads/baselines.py`, `exploration/`, le tableau de bord.

#### `frozen_recordings(cfg, versions=None)` — [frozen.py:52](frozen.py#L52)

- Quand : avant tout entraînement, benchmark ou sélection, pour exclure le jeu gelé : 18 fonctions, dont `service.train_and_register`, `evaluate_holdout`, `dataset.folds_for`.
- Renvoie : l'ensemble des identifiants gelés, toutes versions confondues par défaut ; une version inconnue lève `ValueError`.
- `frozen_versions(cfg)` ([frozen.py:41](frozen.py#L41)) : `{version: tableau}` de tous les gels, relus du disque à chaque appel. `frozen_directory(cfg)` ([frozen.py:37](frozen.py#L37)) : le dossier `paths.frozen_test`.

#### `freeze(con, cfg, source, version, by_point=False)` — [frozen.py:62](frozen.py#L62)

- Quand : c'est `kit <détecteur> freeze` ([`cli.freeze`](../cli.py#L2168), sous le nom `freeze_recordings`).
- Reçoit : une file CSV qui a une colonne `recording_id`, un nom de version, et `by_point` (`--par-point`). Renvoie : le chemin du fichier écrit et un bilan.
- Fait : 1. refuse d'écraser une version existante ; 2. refuse un enregistrement inconnu de l'inventaire ; 3. avec `by_point`, ajoute tous les enregistrements de l'inventaire des points (site/micro) déjà touchés ; 4. écrit la liste avec chemin, site, micro, heure et date du gel ; 5. met le fichier en lecture seule.
- Le bilan compte ce qui sort de l'entraînement : labels, labels positifs, extraits, intervalles valables, intervalles positifs, et les enregistrements déjà gelés ailleurs ; et les points : `n_points`, `shared_points` (points gelés qui gardent des enregistrements annotés à l'entraînement), `shared_recordings` (ces enregistrements), `added_by_point`. Par cible (F28 du lot 3a, règle `n_<code>`) : `n_<code>_labels` et `n_<code>_intervals` (labels et intervalles positifs de la cible retirés), `n_<code>_recordings` (enregistrements gelés où elle est tracée), `n_<code>_left` (enregistrements où elle est tracée qui restent à l'entraînement, hors de tous les gels et hors verdicts d'un autre détecteur) ; `cli.freeze` en fait une ligne par cible (plusieurs cibles) et avertit quand le gel retire les derniers positifs d'une cible.
- Points partagés (S5 de l'audit de portabilité) : un enregistrement gelé dont le micro a d'autres enregistrements à l'entraînement n'est pas jugé hors site, son fond et sa faune ont été appris (Gunshot, gel au hasard de 20 % : 99,7 % des gelés partagent leur point). `cli.freeze` le dit ; `--par-point` gèle les points entiers. Le jugement sur le gel (`service.evaluate_frozen`) tire des points, pas des enregistrements.
- Pourquoi (docstring du fichier) : sans jeu gelé, chaque mesure se fait sur des données qui ont aidé à construire le modèle, directement ou en guidant les choix ; elle est optimiste, de plus en plus à mesure que les tours d'annotation s'enchaînent.

## `__init__.py`

Une docstring qui présente les cinq fichiers, aucun code.

## Écarts relevés

Signalés, pas corrigés.

1. **`__init__.py` décrit `labels` comme « import des annotations reçues ».** `labels.py` ne fait plus cet import (retiré, DECISIONS n° 188) ; sa propre docstring dit : schéma de labels, analyse des commentaires, lecture des tableaux d'un outil externe.
2. **Aucune clé `saturation` ni `rain` calculée.** Le commentaire du schéma (`core/db.py`, colonne `qc_flags`) cite « rain, saturation, muffled, silent, indices ». Le code n'écrit jamais de clé `saturation` ; `rain` n'existe que dans la liste `annotated`, posée à l'écoute. La docstring d'`apply_metadata_flags` parle aussi d'« indices audio déjà calculés (pluie, saturation…) » : il n'y a pas d'indice de pluie parmi les cinq de `qc_indices`. `service._qc_flagged` garde `("saturation", "rain", "muffled")` comme clés par défaut.
3. **`kit/README.md` ne cite pas `dataset.py`.** Il décrit `inputs/` par « inventaire, contrôle qualité, labels, jeu gelé » ; le plus gros fichier du dossier (743 lignes : jeux d'apprentissage, folds) n'y est pas.
4. **`README.md` range `flag` avec l'inventaire.** Le tableau des étapes donne `ingest`, `flag`, `status` pour `inputs/ingest.py` et `qc` pour `inputs/qc.py`. `kit <détecteur> flag` appelle une fonction d'`ingest.py` (`apply_clock_corrections`) et trois de `qc.py`.
5. **L'étape 1 dépend des étapes suivantes.** `dataset.py` importe `kit.embedding.store` (étape 2) et `kit.heads.signal_processing` (étape 3) ; `benchmark_folds` importe `kit.evaluation.evaluate` (étape 5). `qc.positive_recordings` importe `dataset.py` à l'intérieur de la fonction, `dataset.py` important déjà `qc.py`.
6. **Chiffre daté dans une docstring.** `benchmark_recordings` parle d'éviter de « passer les 29 000 enregistrements dans chaque encodeur » ; `README.md` en compte 96 292 (29 513 pour 2026 seul).
7. **`confirm_flags` et `keep_flags` n'ont pas de commande.** Elles ne sont appelées que par `scripts/son_etouffe/confirmer_drapeaux.py`. Aucune fonction du dossier n'est sans appelant.
