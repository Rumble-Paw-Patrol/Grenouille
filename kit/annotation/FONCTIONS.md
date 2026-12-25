# `kit/annotation/` : le code fonction par fonction (partiel)

Fiche commencée le 02/12/2026 avec le template de détecteurs (lot 2-F, poste d'annotation par détecteur), sur l'arbre de travail du commit `7e6f9f3` du dépôt public. Elle ne décrit encore que les fonctions et les globales ajoutées ou changées par ce lot ; le reste du dossier (13 fichiers, environ 10 320 lignes) reste à décrire dans la même forme que [`kit/core/FONCTIONS.md`](../core/FONCTIONS.md). Pour savoir si elle est périmée : `git diff --stat <commit du lot> -- kit/annotation`. Mise à jour le 07/12/2026 au n° 228 (Blanci rangé comme les autres détecteurs, plus aucun détecteur par défaut ; numéros de ligne recalés).

Le poste d'annotation sert un détecteur par processus : celui de `KIT_DETECTEUR`, posé par `kit <Nom> annotate` (lanceur, [`core/detecteurs.py`](../core/detecteurs.py)). Tous ses fichiers partent du dossier d'annotations du détecteur, `detecteurs.annotations_dir()` : `detecteurs/<Nom>/annotations/`, pour tous les détecteurs. Jusqu'au n° 228, Blanci gardait les chemins d'avant le template, `annotations/` à la racine du dépôt ; ce dossier a été déplacé tel quel dans `detecteurs/Blanci/annotations/`, et le code ne fait plus de cas d'aucun détecteur. Tests : [`tests/annotation/test_poste_detecteur.py`](../../tests/annotation/test_poste_detecteur.py), plus un cas dans `test_selection.py` et `test_paquet.py`.

| Fichier | Ce qui a changé |
|---|---|
| [`projets.py`](projets.py) | globales tirées du dossier d'annotations du détecteur ; en-tête de départ de tout détecteur qui n'en a pas (n° 228 : Blanci compris) |
| [`etiquettes.py`](etiquettes.py) | `LABELS_FILE` du détecteur ; une espèce retrouve l'étiquette de sa cible |
| [`bandeau.py`](bandeau.py) | `HEADER_DIR` du détecteur ; en-tête tiré des cibles ; taxons du projet ; `ORIGINAL_HEADER` (n° 228 : l'en-tête d'A. blanci est un fichier du projet de Blanci) |
| [`habillage.py`](habillage.py) | projet actif et styles retenus par détecteur (n° 228 : sous `detecteurs/<Nom>` pour tous) |
| [`workbench.py`](workbench.py) | `ANNOTATORS_FILE` du détecteur ; exclusions du détecteur ; doublons de sens ; bandes des cibles ; base exigée (n° 228 : pour tous, disque débranché signalé) ; noms du filtre de contenu |
| [`selection.py`](selection.py) | files d'écoute dans le dossier d'annotations du détecteur (n° 228 : Blanci compris) ; exclusions ; référence d'activité facultative |
| [`plan.py`](plan.py) | lot 12a de l'audit de portabilité (B1) : les deux jeux du tirage par plan se lisent dans `plan.jeux` (`points` : point site/micro, niveaux 1 et 2 ; `stations` : point station, niveau 3 ; Blanci : « 2026 », « 2023 ») par `plan_datasets(cfg)`, qui lève ValueError sans eux ; plus rien d'écrit en dur. `point_levels` : niveau d'un enregistrement d'après la partition écrite |
| [`app.py`](app.py) | `SEND_FOLDER` du détecteur ; bandes des cibles du projet ; détecteur sans base ; poste lancé seulement comme script (un import ne l'ouvre plus) |
| [`viewer.py`](viewer.py), [`web/poste.html`](web/poste.html), [`paquet.py`](paquet.py) | bande de chaque cible, haut de la vue, calage des couleurs et nom du détecteur passés au visualiseur ; passe-bande retenu par détecteur ; vue bornée à f_e / 2 |

## La chaîne

Lecture : `a → b` veut dire « `a` appelle `b` ».

- **`kit <détecteur> annotate [--port N]`** : `cli.annotate` → `_annotation_db` → `workbench.require_database` → `detecteurs.inside` (code 1 et message si le détecteur n'a pas de base, Blanci compris) ; `core/ports.reserved` (port libre, tenu tant que le poste tourne) ; puis `streamlit run annotation/app.py` avec `KIT_DETECTEUR`. Dans le poste : `app.main` → `projets.ensure_start_project` → `bandeau.detector_header` ; `habillage.read_prefs` → `_section` ; `projets.activate` ; `_setup` → `require_database` ; `bandeau.header_taxa` ; `workbench.project_targets` → `etiquettes.species_code` → `target_named` ; `listening_band`, `label_bands` → `target_bands` → `labels.signals_of` ; `view_top_hz`, `color_floor_hz` ; `viewer.viewer_args` (avec `detector`).
- **Valider un extrait** : `app._save_extract` → `workbench.with_peak_frequencies` (bande de la cible de chaque étiquette) → `save_span`.
- **`kit <détecteur> export-labels`, `import-labels`, `paquet`** : `_annotation_db` d'abord ; `import-labels` → `workbench.register_imported` → `add_annotator(name, <dossier>/annotateurs.txt)`, `etiquettes.add_custom(…, <dossier>/etiquettes.json)`, pour tout détecteur depuis le n° 228 (le clic 1 fait de même pour les fichiers de réponses déposés dans `annotations_recues/`) ; `paquet` → `paquet.build_package` → `listening_band`, `label_bands`, `view_top_hz`, `color_floor_hz`, `detecteurs.detector_name`.

## Les fichiers du poste

#### `ANNOTATIONS_DIR`, `PROJECTS_DIR`, `DEFAULT_TOOLBOX`, `DEFAULT_SETTINGS` — [projets.py:34](projets.py#L34) ; `LABELS_FILE` — [etiquettes.py:31](etiquettes.py#L31) ; `HEADER_DIR` — [bandeau.py:53](bandeau.py#L53) ; `ANNOTATORS_FILE` — [workbench.py:589](workbench.py#L589) ; `SEND_FOLDER` — [app.py:1076](app.py#L1076)

- Quand : calculées à l'import de chaque module, donc pour le détecteur du processus ; les tests les remplacent par `monkeypatch`.
- Valent : `ANNOTATIONS_DIR = detecteurs.annotations_dir()`, puis `projets/`, `boite_a_outils.json`, `projet.json`, `etiquettes.json`, `entete/`, `annotateurs.txt`, `a_envoyer/` dessous. `SEND_FOLDER` est tiré de `projets.ANNOTATIONS_DIR` (même valeur), relu à chaque exécution du script du poste : un test qui remplace `projets.ANNOTATIONS_DIR` par un dossier temporaire y reçoit aussi les copies à envoyer. Avant le 07/12/2026, `SEND_FOLDER` était calculé à part, et les tests lents du poste (`test_app.py`) réécrivaient le vrai `annotations/a_envoyer/Léonard_reponses.json` (aujourd'hui sous `detecteurs/Blanci/`) avec un annotateur « léonard » et un extrait fictif (même fichier sous Windows, qui ne distingue pas la casse).
- Pourquoi : chaque détecteur écrit dans son dossier (ses annotateurs, ses étiquettes, ses envois, ses projets) ; avant le template, tout était dans `annotations/` du dépôt (`project_path("annotations/…")`), resté le dossier de Blanci jusqu'au n° 228. Vérifié par `test_the_station_files_of_blanci_are_in_its_folder` (Blanci, le détecteur de la suite : chaque globale sous `detecteurs/Blanci/annotations/`, en-tête d'origine lu dans son projet) et `test_another_detector_reads_and_writes_in_its_own_folder` (sous-processus lancé sur un détecteur temporaire, dépôt inchangé).
- `.gitignore` : `detecteurs/*/annotations/a_envoyer/` couvre les envois de tous les détecteurs ; l'ancien motif `annotations/a_envoyer/`, ancré à la racine, a été retiré au n° 228.

#### `ensure_start_project()` — [projets.py:242](projets.py#L242)

- Quand : au début de chaque passage de [`app.main`](app.py#L1854), avant `activate`.
- Reçoit : rien (le détecteur du processus). Renvoie : le dossier d'annotations du détecteur.
- Fait : pour tout détecteur, écrit `entete/entete.json` avec `bandeau.detector_header()` si le projet de départ n'a pas d'en-tête ; un en-tête déjà là n'est jamais réécrit. Celui de Blanci est l'en-tête d'origine (A. blanci et sa grenouille, `bandeau.ORIGINAL_HEADER`), versionné dans `detecteurs/Blanci/annotations/entete/entete.json` : rien n'est écrit pour lui. Avant le n° 228 : rien pour Blanci (None), l'en-tête d'origine venant du code. Rien d'autre : sans `etiquettes.json`, `etiquettes.read_set` tire à chaque lecture les étiquettes des cibles (chant, plusieurs et douteux de chaque cible, puis faux ami) ; le fichier n'est écrit qu'au premier changement d'étiquette. Les files d'écoute se créent avec la première file écrite (`selection.write_queue`).
- Pourquoi : un nouveau détecteur ne doit hériter ni de l'en-tête d'A. blanci (chant et sprite de Molokoi) ni de ses étiquettes ; écrire d'avance `etiquettes.json` aurait figé la liste des cibles du premier lancement.
- Limite : une fois `etiquettes.json` écrit (premier changement), une cible ajoutée plus tard à `cibles.yaml` n'entre plus d'office dans la liste proposée ; elle reste connue (schéma) et se remet au crayon ✎ du visualiseur.
- Lot 9 de l'audit de portabilité (21/12/2026) (F33) : `etiquettes.read_set` ajoute, devant les étiquettes ajoutées, les étiquettes du schéma (cibles, faux ami) qu'`etiquettes.json` ne nomme ni dans « etiquettes » ni dans « retirees » : une cible ajoutée à `cibles.yaml` après l'écriture du fichier (premier import d'étiquettes, premier changement au poste) est proposée par le poste comme par le paquet. Blanci, dont le fichier nomme les quatre, est inchangé.

#### `label(name)` — [projets.py:62](projets.py#L62)

- Quand : menu « Projet » du panneau de gauche.
- Fait : nom affiché d'un projet ; sans en-tête, le projet de départ prend le nom d'espèce de `bandeau.start_header()` (la première cible du détecteur, pour tous depuis le n° 228 ; Blanci a son en-tête, A. blanci ; avant le template : `DEFAULT_HEADER` seul).

## Étiquettes

#### `target_named(name)` — [etiquettes.py:205](etiquettes.py#L205)

- Quand : `species_code` (à défaut d'étiquette du même nom) et `workbench.content_filter_names`.
- Reçoit : un nom de taxon. Renvoie : la cible du détecteur (`labels.TARGETS`) dont l'`espece`, le `nom_court` ou le `code` vaut ce nom, à la casse et aux espaces des bords près ; None sinon.
- Pourquoi : l'en-tête tiré des cibles nomme chaque cible par son espèce (« Ateles paniscus », « coup de feu (fusil, carabine) »), que l'étiquette de la cible (« kwata », « coup de feu ») ne porte pas.

#### `species_code(species, path=None)` — [etiquettes.py:220](etiquettes.py#L220)

- Quand : `app.main` (étiquette par défaut des fenêtres), `species_positives`, `add_species`, `workbench.project_targets`.
- Reçoit : un nom d'espèce ; le fichier d'étiquettes (défaut `LABELS_FILE`). Renvoie : le code de l'étiquette connue (proposée, retirée ou du schéma) de même nom, même nom simplifié ou même nom au genre abrégé ; à défaut, l'étiquette de la cible que nomme `target_named` ; None si aucune.
- Changé (lot 2-F) : le dernier repli, sur la cible. Sans lui, `add_species("Ateles paniscus")` dans un sous-projet créait `custom_ateles_paniscus`, qui ne rend jamais une fenêtre positive, et les bandes du projet retombaient sur toutes les cibles. Pour Blanci, rien ne change : « Anomaloglossus blanci » est déjà trouvé par son nom abrégé.

## En-tête

#### `detector_header()` — [bandeau.py:602](bandeau.py#L602)

- Quand : `projets.ensure_start_project`, et `start_header`.
- Renvoie : l'en-tête de départ d'un détecteur (de tout détecteur depuis le n° 228) : `title` « <Nom> · », `species` = `espece` de sa première cible, `taxa` = toutes ses cibles, `subtitle` qui les nomme (`nom_court`), `band_khz` = de la plus basse à la plus haute des bandes données par les blocs `signal` de `cibles.yaml` (None si aucune n'en donne), ni image, ni son, ni sprite.
- Pourquoi : « titre = nom du détecteur, taxons = ses cibles » ; le bandeau affiche alors le titre seul, sans spectrogramme.

#### `start_header()` — [bandeau.py:635](bandeau.py#L635) ; `header(folder=None)` — [bandeau.py:661](bandeau.py#L661)

- Quand : quand un projet n'a pas d'en-tête : `header`, `projets.label`, `app._project_fields`, `app.main`.
- Renvoie : `detector_header()`, pour tous les détecteurs. `header` y retombe (avant le template : toujours `DEFAULT_HEADER` ; du template au n° 228 : `DEFAULT_HEADER` pour Blanci, `detector_header()` pour un autre).

#### `ORIGINAL_HEADER` — [bandeau.py:60](bandeau.py#L60)

- L'en-tête d'origine du poste (l'ancien `DEFAULT_HEADER`) : A. blanci, le chant et le spectrogramme du tableau de bord (3–6 kHz, bande 4,4–5,5 kHz), la grenouille 8-bit (`sprite`, image et son servis depuis `SOURCES`). Depuis le n° 228, c'est le fichier `entete/entete.json` du projet de Blanci, comme l'en-tête de tout projet ; la constante est gardée pour le réécrire et pour les tests (`test_the_station_files_of_blanci_are_in_its_folder` : `read_header() == header() == ORIGINAL_HEADER`).
- Pourquoi : le code ne fait de cas d'aucun détecteur ; la grenouille n'apparaît qu'avec cet en-tête, donc que pour Blanci.

#### `header_taxa(folder=None)` — [bandeau.py:642](bandeau.py#L642)

- Quand : `app.main` (filtre « Ce qui y a été entendu », étiquettes positives, cibles du projet).
- Renvoie : les taxons du projet, sans doublon : l'espèce de l'en-tête, ses `taxa` (cibles d'un en-tête tiré du détecteur), puis les espèces de ses références. Pour Blanci, la même liste qu'avant (`[espèce, *références]`).
- `save_header` ([bandeau.py:678](bandeau.py#L678)) garde les `taxa` d'un en-tête tiré du détecteur quand on lui donne un chant.

## Préférences par détecteur

#### `read_prefs()`, `write_prefs(theme, style, projet)`, `rename_style(old, new)` — [habillage.py:281](habillage.py#L281), [habillage.py:315](habillage.py#L315), [habillage.py:362](habillage.py#L362)

- Quand : `app.main` (projet actif, thème, style), menu « Projet », bandeau.
- Fait : le projet actif et le style de chaque projet sont ceux du détecteur du processus (`_section`, [habillage.py:267](habillage.py#L267)) : sous `detecteurs/<Nom>` de `~/.kit/poste.json` (`~/.blanci/poste.json` avant le lot 6 de l'audit de portabilité, D22 : relu tant que le nouveau fichier n'existe pas, repris à la première écriture, `legacy_prefs_path`) (`DETECTORS_KEY`, [habillage.py:257](habillage.py#L257)), pour tous les détecteurs, Blanci compris. Le thème et les fenêtres « Ne plus afficher » (`confirm_on`, `confirm_off`) restent communs, à la racine du fichier.
- Changé au n° 228 : Blanci gardait son projet actif et ses styles à la racine du fichier (le fichier d'avant le template, ancienne clé `style` à un seul style comprise) ; ces clés ne sont plus lues (`test_project_and_style_at_the_root_of_the_file_are_no_longer_read` : projet `defaut`, style par défaut). Le fichier du PC du stage a été migré le 07/12 (docstring du test) ; un autre poste qui garde l'ancien fichier repart du projet de départ et du style par défaut.
- Pourquoi : les projets d'un détecteur n'existent pas dans un autre (le projet « defaut » de chacun est le sien) ; le thème est une préférence de la personne.
- Réglages d'oreille du visualiseur : gardés par le navigateur, par adresse (donc par port). Le passe-bande y est en plus retenu par détecteur (`S.bandBy`, voir `viewer_args`) ; volume, gain, contraste, pente et zones tampons restent communs à tous les détecteurs d'un même port.

## Habillage (`style.py`)

#### `label_colors()`, `LABEL_COLORS` — [style.py:116](style.py#L116)

- Renvoie : la couleur de chaque étiquette d'intervalle du détecteur du processus. Chaque cible de `cibles.yaml` a trois teintes, dans l'ordre de `TARGET_PALETTE` : le chant (`<code>`), plusieurs (`<code>_chorus`), douteux (`<code>_uncertain`) ; le faux ami est rouge. Au-delà de quatre cibles, les teintes reprennent au début : deux cibles ont alors les mêmes.
- Quand : au premier usage, puis gardé en mémoire (`functools.cache`). `from kit.annotation.style import LABEL_COLORS` marche toujours : `style.__getattr__` ([style.py:135](style.py#L135)) l'appelle. Lue par `app.py` (carte des embeddings), `etiquettes.py` et `viewer.py`.
- Pourquoi : les cibles se lisent à l'import de `kit.inputs.labels`, qui refuse sans détecteur. Calculées à la demande, elles laissent `style.py` s'importer sans détecteur, ce dont la page Projets de l'application a besoin.

## Logique du poste (`workbench.py`)

#### `OTHER_ANSWERS`, `meaning_duplicates(targets=None, others=OTHER_ANSWERS)`, `DUPLICATES`, `ANSWERS` — [workbench.py:74](workbench.py#L74), [workbench.py:93](workbench.py#L93), [workbench.py:114](workbench.py#L114), [workbench.py:148](workbench.py#L148)

- Quand : à l'import (`DUPLICATES`, `ANSWERS`) ; `meaning_duplicates` est aussi appelable pour le README d'un détecteur.
- Reçoit : les cibles (défaut `labels.TARGETS`) et les classes hors cibles. Renvoie : {classe hors cibles : cible} des classes qui disent la même chose qu'une cible : même code ou même nom (code, `espece`, `nom_court` de la cible ; code ou nom affiché de la classe), aux accents, à la casse et aux « _ » près (`_plain`). Ex. la classe `rain` (« pluie ») et la cible `pluie` du détecteur Rain ; aucune pour A. blanci ni pour `coup_de_feu`.
- Fait (`ANSWERS`) : les cibles d'abord (chant, plusieurs, douteux), puis `OTHER_ANSWERS` ; une classe en double de sens garde son code (`LABELS` inchangé, les labels de la base restent lisibles) sous un nom qui la distingue : « pluie (classe rain, hors cibles : voir pluie) ». Pour Blanci, `ANSWERS` est le même qu'avant.
- Limite : un synonyme écrit autrement (« averse ») n'est pas vu. Le doublon est à signaler dans le README du détecteur (lot 3).
- `duplicate_label_notes(con)` ([workbench.py:116](workbench.py#L116)) — Restes des lots 9 et 10 de l'audit de portabilité (22/12/2026) (S100) : une ligne par étiquette de la base qui porte le nom d'une cible sans en être une (« rain » ou `custom_pluie` pour la cible `pluie`), avec son nombre de fenêtres et d'intervalles courants : ils comptent comme négatifs de la cible. Appelée par le clic 1 (`pipeline.step_inventaire`) et `import-annotations`, qui le disent ; rien n'est changé en base.

#### `random_candidates`, `recording_candidates` — [workbench.py:200](workbench.py#L200), [workbench.py:314](workbench.py#L314) ; `flagged_candidates(con, flag, sites=None, seed=0, cfg=None)` — [workbench.py:371](workbench.py#L371)

- Quand : panneau de sélection du poste, `kit <détecteur> candidates`.
- Changé : les drapeaux qui écartent un enregistrement sont ceux du détecteur, `qc.excluding_flags(cfg)` (`qc.exclude`, avec les versions confirmées) ; avant, `EXCLUDING_FLAGS` en dur. `flagged_candidates` reçoit `cfg` en mot-clé (sans lui : les drapeaux par défaut, comme avant).
- Pourquoi : sans `muffled` dans `qc.exclude` (coups de feu, kwata, pluie : cibles basses ou larges), les micros étouffés entrent dans les files. Testé par `test_the_queues_follow_the_exclusions_of_the_detector`.
- Heures de pic (audit de portabilité, B12) : `random_candidates` passe par `embedding/embed.select_recordings`, qui ne filtre plus quand `peak_hours_local` couvre toute la journée (`whole_day`, défaut `[[0, 24]]`) : les enregistrements sans heure sont gardés. Avec de vraies plages, ils sont écartés et `kit <détecteur> candidates --random` le dit (`undated_count`).
- Corpus écouté en partie (F52 du lot 6 de l'audit de portabilité) : les fenêtres déjà écoutées sont retirées **avant** les quotas (`_unheard_offsets` : grille des seuls enregistrements qui ont un label ou un extrait, `annotation_status`) ; un enregistrement tout écouté sort du tirage, compté dans `attrs["heard_skipped"]` (dit par le poste et `select`). Avant : tirage puis retrait, « Aucun extrait » sur un corpus écouté à 72 %. Un enregistrement jamais écouté est tiré exactement comme avant (même graine, même grille). La graine reste fixe (tirage rejouable). Les enregistrements écoutés sont cherchés par la clé des fenêtres de leurs labels (`windows.window_id IN (SELECT window_id FROM labels)`), jamais par une jointure qui parcourt toute la table windows (relecture du lot 6 : 13 M de fenêtres pour Blanci, 9 s par tirage ; 2,5 s maintenant, 1,2 s avant le lot).
- Lot 4 de l'audit de portabilité (20/12/2026) : heure locale au décalage du site de chaque jeu (`core.heures`). `undated_note(con, cfg, sites=None)` ([workbench.py](workbench.py)) : la phrase qui dit combien d'enregistrements sans heure de vraies heures de pic écartent ; dite par `candidates --random` et, reste B12 du lot 1, par le poste (tirage « random » : message sous la file ouverte, ou à côté de « Aucun extrait »).
- Restes du lot 4 repris le 21/12/2026 (S53, fuseau par jeu) : l'heure locale affichée par le poste (liste de la file, extrait en écoute, « Voir mes annotations » : `app.my_tables(con, annotateur, offset_h, by_dataset=None)`) et par le paquet (`paquet.build_package`, `local_time` de chaque extrait), ainsi que le plan de tirage (`plan.eligible_recordings` : jour, tranche, période) lisent le décalage du jeu de chaque enregistrement (`recorder.dataset_utc_offset_h`, sinon `recorder.filename_utc_offset_h`). `recording_offsets(con, recording_ids, utc_offset_h, by_dataset=None)` ([workbench.py](workbench.py)) rend un décalage par enregistrement, sans lire la base quand aucun jeu n'a de fuseau propre (Blanci : rien ne change) ; `local_times` accepte un décalage par ligne. Avant : le jeu du Belize de Gunshot (UTC−6) s'affichait à l'heure de Guyane. Testé par `test_station_tables_show_each_recording_at_the_offset_of_its_dataset`, `test_package_shows_each_recording_at_the_offset_of_its_dataset`, `test_plan_explorer_and_track_sample_read_the_offset_of_the_dataset` (`tests/interfaces/test_heure_fuseau.py`).
- Restes du lot 12b repris le 23/12/2026 : S93, `extract_intervals` ([workbench.py:1381](workbench.py#L1381)) et `extract_history` ([workbench.py:1455](workbench.py#L1455)) ordonnent les envois par date d'écoute puis `span_id` (`_by_version`, sur `dataset.version_rank`), comme `current_intervals` : un envoi plus ancien importé après une réécoute ne revient plus à l'écran. S95, `recording_audio(con, recording_id)` ([workbench.py:1421](workbench.py#L1421)) donne f_e et durée de l'inventaire à `locate` : le poste (extrait affiché, extraits chargés d'avance, dossier collé à la main dans `_missing_recording`) et `paquet.build_package` ne prennent plus une copie rééchantillonnée ni l'enregistrement d'un autre projet au même nom, et nomment le fichier refusé.

#### `default_annotators(path=None, present=None)`, `base_annotators(con)` — [workbench.py:661](workbench.py#L661), [workbench.py:645](workbench.py#L645)

- Quand : nom par défaut de `kit <détecteur> export-labels` et de `paquet --de` (`cli._default_annotators`).
- `default_annotators` : le premier d'`annotateurs.txt` du détecteur ; sans liste, le seul annotateur de la base (`present`) ; avec ses autres noms (`MY_NAMES` pour Léonard, premier de la liste de Blanci : comme avant). Sinon ValueError : le nom est à donner, jamais pris d'un autre détecteur.
- `base_annotators` : annotateurs des extraits de la base, par ordre d'arrivée, casse ignorée, sans les réponses d'outils externes (`externes.SOURCE`) ni les extraits sans nom.
- Pourquoi (audit de portabilité, S13) : « Léonard » était pris d'office ; une utilisatrice qui relançait `export-labels` sans option réécrivait ses CSV versionnés vides, code 0.

#### `require_database(cfg)` — [workbench.py:592](workbench.py#L592)

- Quand : `app._setup` (le poste affiche le message au lieu d'ouvrir une base vide que `connect` créerait), `cli._annotation_db` (annotate, export-labels, import-labels, paquet).
- Reçoit : la configuration. Renvoie : `config_path(cfg, "db")` si la base existe, ou pour une configuration sans détecteur (dictionnaire fait à la main). Base absente, pour tout détecteur : FileNotFoundError, de deux sortes selon `detecteurs.inside`. Base hors du dossier du détecteur (déclarée dans son `local.yaml` : disque externe) : « base du détecteur X introuvable : … (paths.db de son local.yaml) ; disque de données branché ? ». Base dans son dossier : « le détecteur X n'a pas encore de base (…) : lancer d'abord l'inventaire et le contrôle qualité (lanceur 1_inventaire_qc de son dossier, ou `kit X pipeline`), puis relancer. »
- Changé au n° 228 : avant, Blanci recevait le chemin tel quel, même absent ; le message « pas encore de base » valait pour les autres détecteurs seulement.
- Limite : le message nomme la commande `pipeline` et le lanceur `1_inventaire_qc`, écrits au lot 3.

#### `content_filter_names(taxa)` — [workbench.py:787](workbench.py#L787)

- Quand : `app.main`, filtre « Ce qui y a été entendu ».
- Renvoie : `CONTENT_FILTERS` avec les taxons du projet à leur place : le `nom_court` d'une cible (`etiquettes.target_named` : « kwata » pour « Ateles paniscus »), sinon le nom au genre abrégé (`short_name`). Pour Blanci, le même texte qu'avant (« A. blanci »).

#### `with_peak_frequencies(intervals, path, channel=0, default_band=None, n_fft=2048, bands_by_label=None)` — [workbench.py:1035](workbench.py#L1035)

- Quand : `app._save_extract`, avant `save_span`.
- Changé : une fenêtre en temps seulement est mesurée dans la bande de la cible de son étiquette (`bands_by_label`, de `label_bands`), sinon dans `default_band` (la bande d'écoute), sinon sur toute la hauteur ; une boîte garde sa bande. Même règle dans `fmeOf` du visualiseur (`D.bands`).
- Pourquoi : la FME d'un coup de feu (250–2 000 Hz) cherchée dans la bande d'A. blanci serait fausse.

#### `VIEW_TOP_HZ`, `COLOR_FLOOR_HZ`, `target_bands(cfg)`, `project_targets(taxa, path=None)`, `listening_band(cfg, targets=None)`, `label_bands(cfg, targets=None)` — [workbench.py:1077](workbench.py#L1077), [workbench.py:1080](workbench.py#L1080), [workbench.py:1083](workbench.py#L1083), [workbench.py:1092](workbench.py#L1092), [workbench.py:1121](workbench.py#L1121), [workbench.py:1132](workbench.py#L1132)

- Quand : `app.main` et `paquet.build_package`.
- `target_bands` : {cible : (f basse, f haute)} tirée de `labels.signals_of(cfg)` (bloc `signal` de `cibles.yaml`, sinon celui de la config).
- `project_targets` : les cibles que nomment les taxons du projet (`etiquettes.species_code`, qui retrouve une cible par son espèce, puis `labels.target_of`) ; toutes les cibles du détecteur si aucune (projet d'une autre espèce).
- `listening_band` : de la plus basse à la plus haute des bandes de ces cibles. Passe-bande de départ du visualiseur et bande par défaut de la FME. A. blanci : 4 400–5 500 Hz, comme `signal.band_hz` avant. Limite : deux cibles éloignées donnent une bande qui couvre l'entre-deux.
- `label_bands` : {étiquette : bande de sa cible} (chant, plusieurs, solo, douteux de chaque cible).

#### `view_top_hz(bands, floor=VIEW_TOP_HZ)`, `color_floor_hz(bands, floor=COLOR_FLOOR_HZ)` — [workbench.py:1145](workbench.py#L1145), [workbench.py:1154](workbench.py#L1154)

- Quand : `app.main`, `paquet.build_package`.
- `view_top_hz` : haut de la vue à l'ouverture d'un extrait : 10 kHz (la vue d'A. blanci, gardée comme plancher), ou la plus haute borne des bandes + 10 %, arrondie au kHz supérieur (une pluie à 16 kHz : 18 kHz). Le visualiseur la ramène sous la moitié de la fréquence d'échantillonnage dès la piste décodée. Une cible basse (coup de feu, 250–2 000 Hz) reste visible sous 10 kHz.
- `color_floor_hz` : bas de la bande où se cale l'échelle des couleurs : 500 Hz (le vent grave hors calcul, réglage d'avant), ou la borne basse d'une cible plus basse (250 Hz pour un coup de feu), pour que son énergie compte.
- Limite : les 10 % et les 500 Hz sont des choix d'affichage, pas mesurés sur des écoutes d'autres cibles.

#### `queue_track(candidate)`, `default_track(channel)`, `mic_name(track)`, `mic_names(path)` — [workbench.py:565](workbench.py#L565), [workbench.py:578](workbench.py#L578), [workbench.py:1169](workbench.py#L1169), [workbench.py:1175](workbench.py#L1175)

- Renvoient : la piste qu'une file demande pour un extrait (toute piste entière ≥ 0, sinon None) ; la piste où s'ouvre le poste (`audio.channel` s'il est une piste, sinon 0 : « mean » n'est pas un micro) ; le nom d'une piste (« micro k+1 ») ; les noms de toutes les pistes d'un fichier (en-tête GUANO lu à part).
- Pourquoi : B28 de l'audit de portabilité (20/12/2026) : le poste, le paquet d'écoute (`paquet._tracks`, page `poste.html`) et l'import des réponses (`service._channel`, `append_span`) s'arrêtaient à deux pistes ; un enregistreur à 4 pistes montre maintenant ses 4 micros, et une piste que le fichier n'a pas est refusée (`append_span` : « piste d'intervalle inconnue »). `read_clip` lit par `core/audio.pick_channel` (« mean » accepté). Le visualiseur (`viewer.py`) dit le micro montré dès l'ouverture d'un extrait, même sans geste, et le retient par (détecteur, piste réglée de l'extrait) (S57). Le même extrait rouvert ne le redit pas : le paquet garde alors le micro montré (`opened`, reste du lot 5 du 22/12/2026 ; avant, choisir son nom rouvrait le premier extrait et un « rien » partait sans piste, vu dans un navigateur).

#### `listened_extent(source, offset_s, dur_s, duration_s, max_extract)`, `max_extract_s(cfg)`, `audio_duration(path)` — [workbench.py](workbench.py)

- Quand : le poste (`app._extent_args`, extrait ouvert et extraits préparés d'avance), le paquet d'écoute (`paquet.listened_extracts`, `build_package`, `extracts_with_label`, `kit <détecteur> paquet`).
- Fait : l'extrait écouté pour un candidat. File « plan » : le candidat. Autre file : l'enregistrement entier jusqu'à `selection.max_extract_s` (défaut `MAX_EXTRACT_S`, 300 s ; null : toujours entier) ; au-delà, la tranche [k·max, (k+1)·max] qui contient le milieu du candidat, élargie pour le contenir. Toujours bornée à la durée du fichier. Durée inconnue : le candidat.
- Pourquoi : lot 6 de l'audit de portabilité (S18, S19, S22). Un candidat de 3 s validé dans un fichier de 44 min (Kwata) rangeait tout le fichier comme écouté, donc négatif, et chargeait l'audio entier ; le paquet coupait l'audio et nos intervalles aux 3 s du candidat (proposition vide, `--intervalle` ne trouvait rien) alors que le poste range l'enregistrement entier ; un clip de 2 s donnait un extrait 0–3 s. Blanci (120 s) : rien ne change.
- Limite : deux candidats d'un même long fichier dans deux tranches voisines donnent deux extraits qui ne se recouvrent que si l'un déborde de sa tranche.

#### `max_package_mb(cfg)`, `estimated_size(con, queue)` — [paquet.py:123](paquet.py#L123), [paquet.py:131](paquet.py#L131)

- Quand : `kit <détecteur> paquet`, entre le calcul des extraits et l'écriture.
- Fait : `estimated_size` rend la durée d'audio et la taille attendue du .zip et du dossier, d'après la base seule (durée des extraits × `sample_rate` × `channels`, 1 octet par échantillon et par piste, dossier 1,32 fois le .zip), sans lire l'audio ; un extrait à fréquence ou pistes inconnues est compté à part (`unknown`). `max_package_mb` : le plafond, `selection.max_package_mb` (défaut `MAX_PACKAGE_MB`, 4 000 Mo ; null : aucun). La commande dit la taille, puis s'arrête au-delà du plafond, code 1, sans rien écrire ; `--taille-max` (Mo) le remplace. Une limite mal écrite (`max_package_mb` ou `max_extract_s` : un mot, 0, true) est une erreur de commande qui nomme la clé, code 2, avant la lecture de la file ; les deux clés sont lues par `selection_limit(cfg, key, default)` ([workbench.py:1314](workbench.py#L1314)).
- Pourquoi : suite de l'audit de portabilité (S18, S19). Depuis que le paquet envoie l'extrait du poste, un candidat hors file « plan » pèse ≈ 40 fois plus (11,5 Mo pour 120 s en stéréo à 48 kHz), et la taille n'était dite qu'une fois le .zip écrit. 4 000 Mo : au-dessus de la plus grosse file de Blanci (`test_v1`, 2 880 Mo), qu'aucun défaut ne doit refuser.
- Limite : une estimation. Mesuré : 0,995 octet par échantillon sur le paquet « doutes » (terrain) ; un bruit blanc fort peut en demander près de 2, un enregistrement presque muet bien moins.

#### `discard_notice(con, recording_id, comment)` — [workbench.py:1266](workbench.py#L1266)

- Quand : `app._save_extract`, après chaque extrait envoyé ; affiché une fois par `app.main` au passage suivant (`st.toast`, 10 s).
- Fait : si le commentaire dit l'enregistrement inutilisable (`labels.CONDITION_TAGS["discard"]`), dit qu'il est écarté en entier et comment l'annuler (renvoyer l'extrait avec un autre commentaire) ; s'il porte `keep` (cible entendue), dit qu'il reste gardé. None sinon.
- Pourquoi : S21 de l'audit de portabilité. `discard` écarte toujours, sans réglage pour le lever, et un commentaire mal lu (« intervalle à supprimer ») écartait tout l'enregistrement sans un mot. Le poste empaqueté (`web/poste.html`, `discardNote`) le dit à l'encadrant pendant qu'il écrit, avec le même motif, que `build_package` met dans `paquet.js` (clé `discard` ; absente d'un paquet d'avant le 22/12/2026 : aucun message) ; la page ne connaît pas la base et dit « sauf si une cible y a été entendue ». L'import nomme les enregistrements écartés à la personne qui importe (`service.import_warnings`, clé `discarded`).

#### `track_wavs(raw_root, path, offset_s, dur_s)` — [workbench.py:961](workbench.py#L961)

- Quand : `app._build_media`, pour l'extrait ouvert et les extraits préparés d'avance.
- Renvoie : (un WAV 16 bits par piste, f_e, début en s, échantillons par piste). Mêmes octets que `wav_bytes` sur chaque piste de `read_channels`, lus et écrits par blocs de `READ_FRAMES` échantillons.
- Pourquoi : reste de B4 de l'audit de portabilité (22/12/2026). 300 s de stéréo à 384 kHz passaient par 0,9 Go de flottants, plus une copie par piste : pic de 2,1 Go mesuré, 0,5 Go depuis.
- Côté navigateur (`viewer.py`), même extrait au poste (WAV) : pic de 5,6 Go mesuré, 1,5 Go depuis (1,8 Go avec « Bande seule » en FFT). Dans un paquet, plus : le FLAC passe par des flottants avant les entiers, soit environ 2,6 Go au lieu de 5,7 pour les pistes seules, et l'audio y est en base64, soit 3,7 Go mesurés avec un vrai paquet d'un extrait, 6,1 Go quand l'extrait suivant est chargé aussi. Au-dessus du taux de sortie, les échantillons restent en entiers 16 bits, lus sur place dans le WAV (`pcm16`) ou repris du FLAC d'un paquet (`toInt16`). Au-delà de `LONG` échantillons (2^24 : 350 s à 48 kHz, 44 s à 384 kHz), le son filtré se calcule par blocs, seulement quand « Bande seule » le demande (2 min 15 pour 300 s à 384 kHz), et un seul extrait est préparé d'avance, sans son filtré. En deçà, donc pour tout extrait de Blanci (300 s à 48 kHz au plus), rien ne change.
- Limite : les fichiers d'écoute gardés sur le disque (`viewer.KEEP_ASSETS`, 40, dossier temporaire) pèsent chacun 230 Mo à ce taux, soit jusqu'à 9 Go.

#### `register_base_labels(con, own)` — [workbench.py](workbench.py)

- Quand : après `externes.import_external` (`kit <détecteur> import-annotations`, étape `inventaire` du clic 1).
- Fait : inscrit dans `etiquettes.json` du détecteur (comme `register_imported`) les étiquettes `custom_…` des fenêtres de la base qu'il ne connaît pas, sous le nom tiré du code (« Sosie »). Une étiquette retirée n'est pas remise.
- Pourquoi : F55 du lot 6 de l'audit de portabilité : une étiquette reçue inconnue (« sosie ») était rangée en `custom_sosie` sans être inscrite, et le poste l'affichait sous son code. Le poste nomme aussi par `name_of_code` une étiquette jamais inscrite.

## Files d'écoute (`selection.py`)

#### `queue_dir(cfg)` — [selection.py:754](selection.py#L754)

- Quand : tout ce qui lit ou écrit une file (`write_queue`, poste, `kit <détecteur> candidates`, `paquet`).
- Changé : sans `paths.queues`, `files_ecoute/` du dossier d'annotations du détecteur de `cfg["detecteur"]`, pour tous ; une configuration sans détecteur (faite à la main) : `paths.reports/files/`. Avant le n° 228, Blanci gardait `paths.reports/files/` ; ses files du lot 1 sont dans `detecteurs/Blanci/annotations/files_ecoute/`. Les tests ne peuvent plus écrire une file sans `paths.queues` : `tests/conftest.py` refuse un `write_queue` dont le dossier est dans le dépôt.

#### `phenology_candidates`, `negative_mining_candidates` — [selection.py:458](selection.py#L458), [selection.py:352](selection.py#L352)
- Lot 9 de l'audit de portabilité (21/12/2026) (F30) : en mode `false_friends`, un faux ami est tout négatif étiqueté hors du fond (`named_negatives` : tout label hors `NOT_FRIENDS` et des doutes, `custom_…` compris, sauf `custom_fond`) ; avec `target`, les positifs des autres cibles en sont aussi. Avant : six étiquettes figées, et Gunshot, Rain, Kwata (tous leurs négatifs en `custom_…`) étaient refusés.

- Quand : méthodes « phenology » et « negative_mining » du sélecteur.
- `phenology_candidates` : drapeaux du détecteur (`excluding_flags(cfg)`) ; testé par `test_the_phenology_template_follows_the_exclusions_of_the_detector`.
- `phenology_candidates`, enregistrements sans heure (clips d'un jeu public, `start_utc` vide ; audit de portabilité, B12) : une strate « undated » (raison `phenology_undated`), à sa part du corpus ; les strates datées se partagent le reste. Elle est tirée après elles : le hasard d'un corpus tout daté (Blanci) ne change pas. Avant : ces enregistrements n'étaient jamais proposés.
- Lot 4 de l'audit de portabilité (20/12/2026) : S46, en mode `unlikely`, une heure inconnue n'est plus « hors pic » : les enregistrements sans heure n'entrent dans le tri que si aucun daté n'est improbable. S47, à défaut de `selection.phenology` (que `config/default.yaml` ne remplit plus), heures = `peak_hours_local`, mois forts = `activity.reference.high_months` (sinon tous), mois secondaires = aucun, parts 0,6 / 0,2 / 0,2 ; la part d'une strate vide revient aux autres au prorata (Blanci, dont toutes les strates sont remplies, tire comme avant). S48, plages par `core.heures.in_hours` ; S53, décalage du site de chaque jeu.
- Reste du lot 4 repris le 21/12/2026 : `stratum_quotas(n, shares, sizes)` ([selection.py](selection.py)) fait les quotas des strates ; une strate plus petite que son quota est prise en entier et ce qui lui manque revient aux autres au prorata de leurs parts (avant : la file restait plus courte que `n`, 5 extraits sur 10 dans le test). Sans strate trop petite, les quotas d'avant (Blanci). Testé par `test_phenology_gives_what_a_short_stratum_lacks_to_the_others`.
- S44, F26 (lot 3b) : avec `target`, la phénologie et le minage « improbable » lisent le bloc `ecologie` de la cible (`labels.config_for`) ; `positive_mining` interroge les seuls positifs de la cible (`service.similarity_search(…, target)`) ; une méthode hors `READS_TARGET` refuse `--cible`. Au poste (reprise du lot 3b), la liste des cibles s'offre à toute file qui en lit une : `HEAD_MODES` et `TARGET_MODES` (`positive_mining`, `phenology`, avec leur aide) couvrent `READS_TARGET` ; avant, pas à la phénologie.
- S37 (reste du lot 3b, 22/12/2026) : à plusieurs cibles, `label_cluster` refuse un groupe dont une écoute ne cherchait pas une cible (projet d'une seule), ou l'a laissée douteuse, sauf `force` : un label de fenêtre vaut pour toutes les cibles, le groupe entier en devenait un négatif. Le poste affiche le refus.
- S37 (relecture, 23/12/2026) : `_unsearched_in(con, members)` dit ces cibles ; `cluster_proposals` ne propose plus un tel groupe au poste (sa légende le dit) ; `kit … cluster-label` dit un refus en une ligne, code 2 ; `conditions.forced` des labels est vrai dès que `force` a passé outre un refus, celui-ci compris (avant : seulement un groupe non homogène).

#### `gap_candidates(con, cfg, mode="labels", …)`, `_interval_gaps(spans, intervals, min_s, radius)` — [selection.py:603](selection.py#L603), [selection.py:560](selection.py#L560)

- Quand : méthode « trous » du sélecteur, mode `labels`.
- Fait : les négatifs de fenêtre encadrés de positifs, comme avant, et (`_interval_gaps`) les trous entre deux intervalles positifs successifs d'un enregistrement, d'au moins une fenêtre w3, entièrement écoutés (`dataset._within_union` des extraits), qu'aucun intervalle de cible ne touche, encadrés de positifs (`surrounded_by_positives`, rayon `signal_processing.gap_radius_s`).
- Plusieurs cibles (restes du lot 3b, 22/12/2026) (S44, F26) : avec `target`, les trous entre deux positifs de cette cible, au rayon de la cible, le chant d'une autre compris ; un extrait où elle n'était pas cherchée n'en donne pas (avant : `--cible` acceptée en mode `labels` et ignorée, un trou entre strix et pulsatrix proposé). Sans `target` : la réunion, comme avant.
- Pourquoi (audit de portabilité, B2) : sans aucun label de fenêtre (Gunshot, Rain, Kwata, tout détecteur annoté par intervalles), la colonne `positive` d'`annotation_status` était vide et sans type, `~` levait TypeError, et la file ne pouvait de toute façon rien proposer. Le poste attrape aussi TypeError au « Générer la file » (`app._selection_panel`) : un message, pas une trace.
- `negative_mining_candidates` (mode `unlikely`) : `activity.reference.low_months` facultatif ; avec une référence vide (valeur générique), seules les heures hors pic comptent. Testé par `test_negative_mining_without_an_activity_reference`.

#### `suspect_candidates(con, cfg, encoder_id, n=50, version="default", target=None)` — [selection.py:530](selection.py#L530)

- Quand : méthode « suspects » du sélecteur (détections isolées, `status = 'suspect'` de la table `decisions`).
- Changé (correctif du lot 2-D, resserré à l'intégration du lot 2) : seules les décisions dont le `threshold_id` commence exactement par celui de la logistique de la cible (`<enc>:head:<v>[:<cible>]:p`) ou de sa fusion (`<enc>:fusion:<v>[:<cible>]:p`) sont prises, par préfixe exact (`substr`, pas `LIKE`, dont le `_` des noms d'encodeurs serait un joker). Les décisions d'une autre tête de la même version (`<enc>:head-<méthode>:…`, écrites par `service.score_and_decide(..., method=<méthode>)`), d'une autre cible ou sous tout autre identifiant sont écartées, même avec une seule cible (l'ancien motif `%` prenait toute la version). Pourquoi : le noyau de la file (`_head_model`) est la logistique ; avant le registre des têtes, seules la logistique et la fusion écrivaient des décisions, donc rien ne change pour Blanci (sa base réelle n'a d'ailleurs aucune décision au 03/12/2026, relu en lecture seule). Testé par `test_suspects_ignore_the_decisions_of_another_head` et `test_suspects_keep_the_fusion_and_only_the_logistic_thresholds` (`tests/annotation/test_selection.py`).

## Partition des points d'écoute (`plan.py`)

#### `point_levels(rec, partition, cfg)` — [plan.py:187](plan.py#L187)

- Quand : par la garde du jeu de test ([`frozen.reserved_recordings`](../inputs/frozen.py#L131)), donc avant l'entraînement d'un détecteur qui a une partition écrite.
- Reçoit : des enregistrements (`dataset`, `site`, `mic_id`), la partition (`read_partition`), la configuration. Renvoie : pour chacun, `niveau1`, `niveau2`, `niveau3` (point d'écoute de test), `entrainement`, ou None (hors de la partition).
- Un point d'écoute se reconnaît à (jeu, site, micro), jamais au micro seul : un enregistreur reposé dans une autre forêt y fait un autre point. Les enregistreurs successifs d'une station sont dans la colonne `micros` ; un micro ajouté depuis à `plan.stations_2023` suit sa station.
- Site tenu à l'écart en entier (toutes ses lignes au niveau 2) : un point arrivé après le tirage y est aussi de test. Ailleurs, un point absent de la partition n'est pas de test.
- Dans le doute, le test l'emporte : micro présent sur deux points d'un même site, ou micro inconnu sur un site qui a un point de test.
- Partition sans ses colonnes ou avec un niveau inconnu : `ValueError`.
- Limite : un même enregistreur reposé au même site lors d'une autre campagne garde le niveau de son premier point, même s'il a été placé ailleurs dans la forêt (Mataroni, janvier et mai 2026).

## `verification.py` : extraits à faire vérifier par un encadrant

Lit : `spans` et `intervals` (par `dataset.annotated_spans`) et, au besoin, des files déjà envoyées. N'écrit rien : `scripts/verification/tirage_verification.py` écrit la file. Tests : `tests/annotation/test_verification.py`, `test_scripts_detecteurs.py` (F50).

#### `verification_sample(con, annotators, n, seed=0, sources=DEFAULT_SOURCES, exclude=())` — [verification.py:45](verification.py#L45)

- Quand : par `scripts/verification/tirage_verification.py`, avant `kit <détecteur> paquet <nom> --file <file>`.
- Reçoit : les noms de l'annotateur (casse ignorée, pris pour une seule personne ; `None` : tous, chacun ses versions), le nombre d'extraits, les `source` tirables (`None` : toutes sauf `QUICK_SOURCES`, le contrôle rapide « flag »), les files déjà envoyées. Renvoie : la file (`CANDIDATE_COLUMNS`, `source` = « audit », `reason` = `REASON`) et le décompte (extraits écoutés, versions remplacées, déjà envoyés, tirables, tirés).
- Fait : 1. garde la dernière version de chaque extrait (`dataset.add_versions`, `remplace_par` vide) ; 2. retire ceux d'une file déjà envoyée (même enregistrement, mêmes bornes au centième, `_key`) ; 3. tire `n` extraits sans remise parmi ceux qui restent, puis mélange la file.
- Détails : `DEFAULT_SOURCES` = « plan », la méthode de Blanci ; un détecteur sans plan passe `None` (F50 de l'audit de portabilité ; le script le fait hors Blanci). Moins de `n` extraits tirables : tous sont pris.

#### `read_sent(paths)` — [verification.py:111](verification.py#L111)

- Lit les `candidats.csv` déjà envoyés, pour `exclude`.

## Interface

#### `app._setup(config)`, `app._save_extract(…, band_hz=None, bands=None)`, `app.main()` — [app.py:221](app.py#L221), [app.py:934](app.py#L934), [app.py:1854](app.py#L1854)

- `_setup` surveille toutes les couches de la config et ouvre `require_database(cfg)` ; `main` crée l'en-tête de départ (`ensure_start_project`), affiche le message et s'arrête si la base manque, lit les taxons du projet (`header_taxa`), en tire les cibles (`project_targets`), la bande d'écoute, les bandes par étiquette, le haut de la vue et le calage des couleurs, passés au visualiseur et à `_save_extract` (FME).
- `main()` n'est appelé que si le script tourne comme module `__main__` ([app.py:2341](app.py#L2341)) : c'est le cas sous `streamlit run` (`kit <détecteur> annotate`) et sous `AppTest.from_file` (tests lents), pas pour un `import kit.annotation.app`. Avant le 07/12/2026, l'appel était nu : les tests qui importent le poste pour tester ses fonctions (`test_role_mark.py`, `test_send_copy.py`, `test_fenetres.py`) ouvraient la base de la config par défaut, `data/db/blanci.sqlite`, donc le disque externe par la jonction `data/` (une base vide y a été créée le 02/12/2026).

#### `start_state(cfg, names)` — [app.py:1289](app.py#L1289) ; `_masking_panel(names, start=None)` — [app.py:1312](app.py#L1312) ; `_submit_doubts(…, warn_masked=False)` — [app.py:1745](app.py#L1745)

- Quand : à chaque passage de `main`, avant tout affichage de la file ; `_submit_doubts` à chaque « Valider ».
- Lit : la section `poste` de la configuration. `masquer` : noms de `annotateurs.txt` (casse ignorée), choisis dans les deux menus « Masquer » à l'ouverture. `sauter_deja_ecoutes: false` : le filtre « Pas encore écoutés par » s'ouvre vide. Défauts (`[]`, `true`) : le poste d'avant, à l'identique.
- Fait : pose l'état des menus une seule fois par séance (clé absente de l'état de session) ; ce que l'annotateur change ensuite tient jusqu'à la fermeture. Un nom inconnu dans `masquer` arrête la page avec un message, avant tout spectrogramme : une faute de frappe ne masquerait personne sans le dire.
- Avec `masquer`, « Valider » rappelle aussi que l'envoi masqué d'un autre sera remplacé, quel que soit son contenu, seulement si cet envoi est le dernier de l'extrait (sinon il ne compte déjà plus) : `dataset.current_intervals` garde le dernier envoi, qui que soit son auteur, et la question « vos annotations diffèrent de celles de… » ne se pose pas pour un envoi masqué. Un masquage fait à la main, sans réglage, ne pose pas cette question.
- Pourquoi dans la configuration et pas dans la file : une réécoute s'ouvre déjà avec sa propre configuration (`--config`, `paths.queues`), et le nom des menus est commun à toutes les files du poste. Limite : les deux files d'une même configuration ont le même réglage. Exemple : `scripts/reecoutes/preparer.py`.

#### `viewer_args(…, fview_hz=10_000.0, …, bands=None, color_floor_hz=500.0, detector=None)` — [viewer.py:2936](viewer.py#L2936) ; `paquet.build_package` — [paquet.py:199](paquet.py#L199)

- Quand : à chaque passage du poste (`app.main`) ; le paquet écrit les mêmes valeurs dans `paquet.js`, que `web/poste.html` transmet.
- Fait : `viewer_args` passe `bands` (FME par étiquette, `fmeOf`), `fcolor` (bas du calage des couleurs, `reference`) et `detector` (défaut : `detecteurs.detector_name()`) au composant ; sans `bands` ni `fcolor`, le comportement d'avant (bande d'écoute, 500 Hz). Le paquet écrit `band`, `bands`, `fview`, `fcolor` tirés des cibles du détecteur (Blanci : 4,4–5,5 kHz, 10 kHz, 500 Hz, comme avant) et `detector`.
- Côté navigateur : le passe-bande (pointillés, « Bande seule ») est retenu dans `localStorage` par détecteur (`S.bandBy[D.detector]`, `S.bandFor`) ; un détecteur qui n'en a pas encore part de `D.band`, la bande de ses cibles ; le passe-bande gardé avant le template est rangé sous Blanci (migration au premier passage). La vue d'ouverture `D.fview` est ramenée sous `fmax()` dès la piste décodée, et l'extrait suivant est préparé à cette hauteur (`next` : une liste de pistes par extrait suivant ; le paquet donnait une liste simple jusqu'au 22/12/2026, et rien n'y était préparé). `fmax()` (`topHz`) est la moitié du taux **du fichier**, lu dans son en-tête WAV ou FLAC (`nativeRate`), sans dépasser celle du taux décodé (F66 du lot 7 de l'audit de portabilité : avant, `buffers.rate` était le taux de l'`AudioContext`, 48 kHz, et un fichier à 8 kHz s'ouvrait sur 0–10 kHz et se zoomait jusqu'à 24 kHz) ; taux du fichier inconnu (MP3, OGG) : la moitié du taux décodé, 24 kHz au plus. Hauteur minimale de la vue `min(200, fmax/20, 5 × largeur)` Hz et d'une boîte `min(50, fmax/80, largeur/2)` Hz (`minSpanHz`, `minBoxHz`, F67 : un chant de rorqual à 15–25 Hz), largeur = celle de la bande de cible la plus étroite (`targetHz`, de `D.band` et `D.bands`) ; 200 et 50 Hz, comme avant, dès 4 kHz de haut de vue et 100 Hz de cible.
- Restes du lot 7 de l'audit de portabilité (22/12/2026) (F67), vus en exécutant la page dans Edge : un fichier sous 3 kHz (`LOW_RATE`) ne s'affichait ni ne se lisait, Chromium ne le décode pas. Ses échantillons sont lus dans le WAV (`pcm16`, `decodeTrack`), ses lecteurs reçoivent le même son à un multiple de son taux, au moins 8 kHz (`playable`, `sourceURL`, `wavURL`), et les paquets d'écoute portent ces pistes en WAV au lieu de FLAC (`paquet._flac`). Bande d'écoute : 100 Hz de large au moins, champs au dixième de kHz, pas de 10 Hz ; sous 10 kHz de haut de vue ou pour une cible étroite, `min(100, fmax/100, largeur/2)` Hz (`minBandHz`), trois décimales (`digits`) et pas de 1 Hz (`fineHz`, vrai aussi pour une cible qui commence sous 100 Hz) ; avant, 15–25 Hz s'affichait « 0.0 – 0.0 » et y toucher l'élargissait à 100 Hz. La première reprise ne regardait que le taux du fichier : à 16 kHz et plus, le défaut restait. Limite : à 48 kHz, l'image a des raies de 5,9 Hz (8 192 points) et la FME de 23 Hz (2 048 points, `fmeOf` et `workbench.peak_frequency`) : celle d'un chant à 15–25 Hz y est fausse ou vide (15,0 Hz pour un son à 20 Hz ; 19,9 à 16 kHz). Champs bornés à la moitié du taux du fichier au-delà de 24 kHz. Un fichier à 22 kHz ou plus et une cible d'au moins 200 Hz de large au-dessus de 100 Hz gardent les valeurs d'avant (Blanci inchangé).
- Ultrasons (B4 du lot 6 de l'audit de portabilité) : une piste dont le taux d'échantillonnage (lu dans l'en-tête WAV ou FLAC, `nativeRate`) dépasse celui de la sortie audio (48 kHz d'ordinaire) est décodée à son taux (`OfflineAudioContext`, `decodeTrack`), et la vue monte jusqu'à sa moitié (`topHz`) ; avant, `decodeAudioData` la rééchantillonnait à 48 kHz et tout ce qui dépasse 24 kHz disparaissait, à la vue comme à l'écoute. Le bouton « Ralenti ×10 » (expansion de temps, `slow`, `setRate` : lecture dix fois plus lente sans garder la hauteur ; bande d'écoute divisée d'autant) n'apparaît que pour ces fichiers, et la barre dit « fichier à N kHz ». Un taux refusé par le navigateur retombe sur l'ancien décodage. Un fichier à 48 kHz ou moins est décodé comme avant (Blanci inchangé).
- Clés du navigateur (D22) : réglages `kit-viewer-settings`, copie de sauvegarde `kit-viewer-work` ; celles d'avant (`blanci-…`) sont relues tant que les nouvelles n'existent pas. Le paquet efface la copie de sauvegarde d'un extrait envoyé (message `kit:forget`, S20).
- Pourquoi : `localStorage` est propre à l'adresse, donc au port, pas au détecteur : sans cela, un poste de coups de feu ouvert sur le port de Blanci gardait 4,4–5,5 kHz et « Bande seule » filtrait la cible hors de la bande.
- `choose_label` (S33, lot 3b) : projet à plusieurs cibles, aucune étiquette implicite ; tracer est refusé (pastille « Aucune » qui clignote) tant qu'aucune étiquette n'est affichée. `workbench.default_label_of(species, targets, codes)` le décide ; le paquet le passe aussi (`choose_label`, ligne du LISEZ-MOI).

## Commandes (`cli.py`)

#### `annotate(ctx, port=None)`, `export_labels`, `import_labels`, `package`, `_annotation_db(cfg)` — [cli.py:3777](../cli.py#L3777), [cli.py:803](../cli.py#L803), [cli.py:856](../cli.py#L856), [cli.py:977](../cli.py#L977), [cli.py:948](../cli.py#L948)

- Quand : `kit <détecteur> annotate | export-labels | import-labels | paquet`.
- `annotate` ouvre le poste de n'importe quel détecteur ; sans `--port`, le port est 8501 s'il est libre, sinon celui du projet, toujours le même (`core/ports.py`, passé à Streamlit par `--server.port`) : deux postes s'ouvrent en même temps sans se mêler (jusqu'au 24/12/2026, tous deux sur 8501 sous Windows). `--port N` : ce port-là, ou un refus (code 1) s'il est pris. Le nom du détecteur et l'adresse sont écrits dans la fenêtre du lanceur. Un détecteur sans base (inventaire pas encore fait, ou disque de la base débranché), Blanci compris depuis le n° 228 : « Erreur : … », code 1 (`_annotation_db`), avant de lancer Streamlit ; idem pour `export-labels`, `import-labels` et `paquet`.
- `export-labels` et `import-labels` : dossier par défaut `detecteurs.annotations_dir()` (`detecteurs/<Nom>/annotations/`). `import-labels` : un nouvel annotateur et une étiquette ajoutée (`custom_…`) vont dans `annotateurs.txt` et `etiquettes.json` du dossier d'annotations du détecteur, même si `--dossier` lit ailleurs, pour tous les détecteurs (avant le n° 228 : Blanci gardait les fichiers par défaut du poste, ceux d'`annotations/` du dépôt). Depuis le 07/12/2026, ce travail est fait par `workbench.register_imported` (partagé avec le clic 1), et les étiquettes ajoutées se lisent aussi dans les fichiers de réponses (`service.imported_label_codes`), plus seulement dans les CSV ; `MY_NAMES` est passé de `cli.py` à `workbench.py`.
- `paquet` (lot 6 de l'audit de portabilité) : chaque candidat part avec l'extrait que le poste aurait rangé (`paquet.listened_extracts`, `workbench.listened_extent` : enregistrement entier jusqu'à `selection.max_extract_s`, sa tranche au-delà, le candidat pour une file « plan » ; une file sans colonne `source` est lue « active », `workbench.DEFAULT_SOURCE`, comme au poste par `load_candidates`) ; l'audio, nos intervalles (proposition) et la clé de l'extrait suivent ses bornes, le candidat reste surligné (`candidate`). Avant (S19), le paquet coupait aux 3 s du candidat. `--projet P` lit les files du projet P du poste et part avec ses étiquettes ajoutées et ses qualités (F53 ; avant : celles du détecteur, qualités A, B, C en dur) ; projet inconnu : code 2. Chaque paquet a un identifiant tiré au hasard (`id`) : la mémoire du navigateur, la clé de la copie de sauvegarde des intervalles et le dossier de réponses en dépendent, et le fichier de réponses s'appelle `<annotateur>_<détecteur>_<paquet>_reponses.json` (S20, F54 : avant, deux paquets du même nom, même de deux détecteurs, mêlaient leurs réponses). Format des réponses : `kit-reponses-1` (D22 ; `blanci-reponses-1` relu). Un fichier mono n'a qu'une piste ; la piste 1 d'une réponse d'un ancien paquet est rangée en 0 (F51).
- Import des réponses (`service._import_set`, lot 6) : un extrait ou un intervalle qui dépasse la fin du fichier est coupé (`beyond_file`, S22), une étiquette inconnue du détecteur est rangée en `inconnu_<nom>`, écartée de l'apprentissage, et dite (`foreign_labels`, S20 ; S99 : comme dans une table reçue, par le même résolveur `externes.label_resolver`, `annotations.correspondances` comprises, `service._received_labels` ; avant, rangée telle quelle et comptée négative ; un extrait déjà importé n'est pas repris), un enregistrement qu'un commentaire importé écarte en entier est nommé (`discarded`, S21 : `discard` sans `keep`, jugé une fois tous les fichiers lus, `service._still_discarded`) ; `import-labels` et l'étape `inventaire` l'affichent (`import_warnings`).
- S37 (reste, 22/12/2026) : `build_package(…, targets=)` reçoit les cibles que cherche le projet des files (`workbench.project_targets`, donné par `kit … paquet --projet`) ; un sous-ensemble strict va dans `paquet.js` (`searched`), dans le LISEZ-MOI et, par la page, dans la colonne `searched` des réponses.
- Nom par défaut d'`export-labels` (`--annotateur`) et de `paquet` (`--de`) : `workbench.default_annotators` (liste du détecteur, sinon seul annotateur de la base), affiché avec son origine ; sinon l'option est obligatoire, code 2. `export-labels` refuse de réécrire vide un export qui a des lignes quand le nom n'a aucun extrait dans la base (code 1), sauf `--force`. Sans base, le message de `_annotation_db` vient avant toute question de nom.
