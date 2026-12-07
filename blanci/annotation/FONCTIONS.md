# `blanci/annotation/` : le code fonction par fonction (partiel)

Fiche commencée le 02/12/2026 avec le gabarit de détecteurs (lot 2-F, poste d'annotation par détecteur), sur l'arbre de travail du commit `7e6f9f3` du dépôt public. Elle ne décrit encore que les fonctions et les globales ajoutées ou changées par ce lot ; le reste du dossier (13 fichiers, environ 10 320 lignes) reste à décrire dans la même forme que [`blanci/core/FONCTIONS.md`](../core/FONCTIONS.md). Pour savoir si elle est périmée : `git diff --stat <commit du lot> -- blanci/annotation`.

Le poste d'annotation sert un détecteur par processus : celui de `BLANCI_DETECTEUR`, posé par `blanci --detecteur <Nom> annotate` (lanceur, [`core/detecteurs.py`](../core/detecteurs.py)). Tous ses fichiers partent du dossier d'annotations du détecteur, `detecteurs.annotations_dir()` : `annotations/` à la racine du dépôt pour Blanci (chemins d'avant le gabarit, au caractère près), `detecteurs/<Nom>/annotations/` pour un autre. Tests : [`tests/annotation/test_poste_detecteur.py`](../../tests/annotation/test_poste_detecteur.py), plus un cas dans `test_selection.py` et `test_paquet.py`.

| Fichier | Ce qui a changé |
|---|---|
| [`projets.py`](projets.py) | globales tirées du dossier d'annotations du détecteur ; en-tête de départ d'un nouveau détecteur |
| [`etiquettes.py`](etiquettes.py) | `LABELS_FILE` du détecteur ; une espèce retrouve l'étiquette de sa cible |
| [`bandeau.py`](bandeau.py) | `HEADER_DIR` du détecteur ; en-tête tiré des cibles ; taxons du projet |
| [`habillage.py`](habillage.py) | projet actif et styles retenus par détecteur |
| [`workbench.py`](workbench.py) | `ANNOTATORS_FILE` du détecteur ; exclusions du détecteur ; doublons de sens ; bandes des cibles ; base exigée ; noms du filtre de contenu |
| [`selection.py`](selection.py) | files d'écoute d'un autre détecteur ; exclusions ; référence d'activité facultative |
| [`app.py`](app.py) | `SEND_FOLDER` du détecteur ; bandes des cibles du projet ; détecteur sans base ; poste lancé seulement comme script (un import ne l'ouvre plus) |
| [`viewer.py`](viewer.py), [`web/poste.html`](web/poste.html), [`paquet.py`](paquet.py) | bande de chaque cible, haut de la vue, calage des couleurs et nom du détecteur passés au visualiseur ; passe-bande retenu par détecteur ; vue bornée à f_e / 2 |

## La chaîne

Lecture : `a → b` veut dire « `a` appelle `b` ».

- **`blanci [--detecteur X] annotate [--port N]`** : `cli.annotate` → `_annotation_db` → `workbench.require_database` (code 1 et message si un autre détecteur n'a pas de base) ; puis `streamlit run annotation/app.py` avec `BLANCI_DETECTEUR`. Dans le poste : `app.main` → `projets.ensure_start_project` → `bandeau.detector_header` ; `habillage.read_prefs` → `_section` ; `projets.activate` ; `_setup` → `require_database` ; `bandeau.header_taxa` ; `workbench.project_targets` → `etiquettes.species_code` → `target_named` ; `listening_band`, `label_bands` → `target_bands` → `labels.signals_of` ; `view_top_hz`, `color_floor_hz` ; `viewer.viewer_args` (avec `detector`).
- **Valider un extrait** : `app._save_extract` → `workbench.with_peak_frequencies` (bande de la cible de chaque étiquette) → `save_span`.
- **`blanci export-labels`, `import-labels`, `paquet`** : `_annotation_db` d'abord ; `import-labels` → `workbench.register_imported` → `add_annotator(name, <dossier>/annotateurs.txt)`, `etiquettes.add_custom(…, <dossier>/etiquettes.json)` pour un autre détecteur (le clic 1 fait de même pour les fichiers de réponses déposés dans `annotations_recues/`) ; `paquet` → `paquet.build_package` → `listening_band`, `label_bands`, `view_top_hz`, `color_floor_hz`, `detecteurs.detector_name`.

## Les fichiers du poste

#### `ANNOTATIONS_DIR`, `PROJECTS_DIR`, `DEFAULT_TOOLBOX`, `DEFAULT_SETTINGS` — [projets.py:34](projets.py#L34) ; `LABELS_FILE` — [etiquettes.py:32](etiquettes.py#L32) ; `HEADER_DIR` — [bandeau.py:52](bandeau.py#L52) ; `ANNOTATORS_FILE` — [workbench.py:461](workbench.py#L461) ; `SEND_FOLDER` — [app.py:1001](app.py#L1001)

- Quand : calculées à l'import de chaque module, donc pour le détecteur du processus ; les tests les remplacent par `monkeypatch`.
- Valent : `ANNOTATIONS_DIR = detecteurs.annotations_dir()`, puis `projets/`, `boite_a_outils.json`, `projet.json`, `etiquettes.json`, `entete/`, `annotateurs.txt`, `a_envoyer/` dessous. `SEND_FOLDER` est tiré de `projets.ANNOTATIONS_DIR` (même valeur), relu à chaque exécution du script du poste : un test qui remplace `projets.ANNOTATIONS_DIR` par un dossier temporaire y reçoit aussi les copies à envoyer. Avant le 07/12/2026, `SEND_FOLDER` était calculé à part, et les tests lents du poste (`test_app.py`) réécrivaient le vrai `annotations/a_envoyer/Léonard_reponses.json` avec un annotateur « léonard » et un extrait fictif (même fichier sous Windows, qui ne distingue pas la casse).
- Pourquoi : chaque détecteur écrit dans son dossier (ses annotateurs, ses étiquettes, ses envois, ses projets) ; avant le gabarit, tout était dans `annotations/` du dépôt (`project_path("annotations/…")`), qui reste le dossier de Blanci. Vérifié par `test_the_station_files_of_blanci_are_those_of_before` (mêmes chaînes qu'avant) et `test_another_detector_reads_and_writes_in_its_own_folder` (sous-processus lancé sur un détecteur temporaire, dépôt inchangé).
- Limite : `a_envoyer/` d'un autre détecteur (`detecteurs/<Nom>/annotations/a_envoyer/`) n'est pas couvert par le motif `annotations/a_envoyer/` de `.gitignore`, ancré à la racine (à ajouter au lot 3).

#### `ensure_start_project()` — [projets.py:242](projets.py#L242)

- Quand : au début de chaque passage de [`app.main`](app.py#L1706), avant `activate`.
- Reçoit : rien (le détecteur du processus). Renvoie : le dossier d'annotations du détecteur, ou None pour Blanci (rien n'est créé).
- Fait : pour un détecteur autre que Blanci, écrit `entete/entete.json` avec `bandeau.detector_header()` si le projet de départ n'a pas d'en-tête ; un en-tête déjà là n'est jamais réécrit. Rien d'autre : sans `etiquettes.json`, `etiquettes.read_set` tire à chaque lecture les étiquettes des cibles (chant, plusieurs et douteux de chaque cible, puis faux ami) ; le fichier n'est écrit qu'au premier changement d'étiquette. Les files d'écoute se créent avec la première file écrite (`selection.write_queue`).
- Pourquoi : un nouveau détecteur ne doit hériter ni de l'en-tête d'A. blanci (chant et sprite de Molokoi) ni de ses étiquettes ; écrire d'avance `etiquettes.json` aurait figé la liste des cibles du premier lancement.
- Limite : une fois `etiquettes.json` écrit (premier changement), une cible ajoutée plus tard à `cibles.yaml` n'entre plus d'office dans la liste proposée ; elle reste connue (schéma) et se remet au crayon ✎ du visualiseur.

#### `label(name)` — [projets.py:62](projets.py#L62)

- Quand : menu « Projet » du panneau de gauche.
- Fait : nom affiché d'un projet ; sans en-tête, le projet de départ prend le nom d'espèce de `bandeau.start_header()` (A. blanci pour Blanci, la première cible pour un autre détecteur ; avant : `DEFAULT_HEADER` seul).

## Étiquettes

#### `target_named(name)` — [etiquettes.py:198](etiquettes.py#L198)

- Quand : `species_code` (à défaut d'étiquette du même nom) et `workbench.content_filter_names`.
- Reçoit : un nom de taxon. Renvoie : la cible du détecteur (`labels.TARGETS`) dont l'`espece`, le `nom_court` ou le `code` vaut ce nom, à la casse et aux espaces des bords près ; None sinon.
- Pourquoi : l'en-tête tiré des cibles nomme chaque cible par son espèce (« Ateles paniscus », « coup de feu (fusil, carabine) »), que l'étiquette de la cible (« kwata », « coup de feu ») ne porte pas.

#### `species_code(species, path=None)` — [etiquettes.py:213](etiquettes.py#L213)

- Quand : `app.main` (étiquette par défaut des fenêtres), `species_positives`, `add_species`, `workbench.project_targets`.
- Reçoit : un nom d'espèce ; le fichier d'étiquettes (défaut `LABELS_FILE`). Renvoie : le code de l'étiquette connue (proposée, retirée ou du schéma) de même nom, même nom simplifié ou même nom au genre abrégé ; à défaut, l'étiquette de la cible que nomme `target_named` ; None si aucune.
- Changé (lot 2-F) : le dernier repli, sur la cible. Sans lui, `add_species("Ateles paniscus")` dans un sous-projet créait `custom_ateles_paniscus`, qui ne rend jamais une fenêtre positive, et les bandes du projet retombaient sur toutes les cibles. Pour Blanci, rien ne change : « Anomaloglossus blanci » est déjà trouvé par son nom abrégé.

## En-tête

#### `detector_header()` — [bandeau.py:599](bandeau.py#L599)

- Quand : `projets.ensure_start_project`, et `start_header` pour un autre détecteur.
- Renvoie : l'en-tête de départ d'un détecteur autre que Blanci : `title` « <Nom> · », `species` = `espece` de sa première cible, `taxa` = toutes ses cibles, `subtitle` qui les nomme (`nom_court`), `band_khz` = de la plus basse à la plus haute des bandes données par les blocs `signal` de `cibles.yaml` (None si aucune n'en donne), ni image, ni son, ni sprite.
- Pourquoi : « titre = nom du détecteur, taxons = ses cibles » ; le bandeau affiche alors le titre seul, sans spectrogramme.

#### `start_header()` — [bandeau.py:632](bandeau.py#L632) ; `header(folder=None)` — [bandeau.py:657](bandeau.py#L657)

- Quand : quand un projet n'a pas d'en-tête : `header`, `projets.label`, `app._project_fields`, `app.main`.
- Renvoie : `DEFAULT_HEADER` pour Blanci, `detector_header()` pour un autre détecteur. `header` y retombe (avant : toujours `DEFAULT_HEADER`).

#### `header_taxa(folder=None)` — [bandeau.py:638](bandeau.py#L638)

- Quand : `app.main` (filtre « Ce qui y a été entendu », étiquettes positives, cibles du projet).
- Renvoie : les taxons du projet, sans doublon : l'espèce de l'en-tête, ses `taxa` (cibles d'un en-tête tiré du détecteur), puis les espèces de ses références. Pour Blanci, la même liste qu'avant (`[espèce, *références]`).
- `save_header` ([bandeau.py:667](bandeau.py#L667)) garde les `taxa` d'un en-tête tiré du détecteur quand on lui donne un chant.

## Préférences par détecteur

#### `read_prefs()`, `write_prefs(theme, style, projet)`, `rename_style(old, new)` — [habillage.py:279](habillage.py#L279), [habillage.py:317](habillage.py#L317), [habillage.py:367](habillage.py#L367)

- Quand : `app.main` (projet actif, thème, style), menu « Projet », bandeau.
- Fait : le projet actif et le style de chaque projet sont ceux du détecteur du processus (`_section`, [habillage.py:259](habillage.py#L259)) : à la racine de `~/.blanci/poste.json` pour Blanci (le fichier d'avant le gabarit, relu tel quel, ancienne clé `style` comprise), sous `detecteurs/<Nom>` pour un autre (`DETECTORS_KEY`, [habillage.py:248](habillage.py#L248)). Le thème et les fenêtres « Ne plus afficher » (`confirm_on`, `confirm_off`) restent communs.
- Pourquoi : les projets d'un détecteur n'existent pas dans un autre (le projet « defaut » de chacun est le sien) ; le thème est une préférence de la personne.
- Réglages d'oreille du visualiseur : gardés par le navigateur, par adresse (donc par port). Le passe-bande y est en plus retenu par détecteur (`S.bandBy`, voir `viewer_args`) ; volume, gain, contraste, pente et zones tampons restent communs à tous les détecteurs d'un même port.

## Logique du poste (`workbench.py`)

#### `OTHER_ANSWERS`, `meaning_duplicates(targets=None, others=OTHER_ANSWERS)`, `DUPLICATES`, `ANSWERS` — [workbench.py:72](workbench.py#L72), [workbench.py:91](workbench.py#L91), [workbench.py:112](workbench.py#L112), [workbench.py:115](workbench.py#L115)

- Quand : à l'import (`DUPLICATES`, `ANSWERS`) ; `meaning_duplicates` est aussi appelable pour le README d'un détecteur.
- Reçoit : les cibles (défaut `labels.TARGETS`) et les classes hors cibles. Renvoie : {classe hors cibles : cible} des classes qui disent la même chose qu'une cible : même code ou même nom (code, `espece`, `nom_court` de la cible ; code ou nom affiché de la classe), aux accents, à la casse et aux « _ » près (`_plain`). Ex. la classe `rain` (« pluie ») et la cible `pluie` du détecteur Rain ; aucune pour A. blanci ni pour `coup_de_feu`.
- Fait (`ANSWERS`) : les cibles d'abord (chant, plusieurs, douteux), puis `OTHER_ANSWERS` ; une classe en double de sens garde son code (`LABELS` inchangé, les labels de la base restent lisibles) sous un nom qui la distingue : « pluie (classe rain, hors cibles : voir pluie) ». Pour Blanci, `ANSWERS` est le même qu'avant.
- Limite : un synonyme écrit autrement (« averse ») n'est pas vu. Le doublon est à signaler dans le README du détecteur (lot 3).

#### `random_candidates`, `recording_candidates` — [workbench.py:167](workbench.py#L167), [workbench.py:167](workbench.py#L167) ; `flagged_candidates(con, flag, sites=None, seed=0, cfg=None)` — [workbench.py:266](workbench.py#L266)

- Quand : panneau de sélection du poste, `blanci candidates`.
- Changé : les drapeaux qui écartent un enregistrement sont ceux du détecteur, `qc.excluding_flags(cfg)` (`qc.exclude`, avec les versions confirmées) ; avant, `EXCLUDING_FLAGS` en dur. `flagged_candidates` reçoit `cfg` en mot-clé (sans lui : les drapeaux par défaut, comme avant).
- Pourquoi : sans `muffled` dans `qc.exclude` (coups de feu, kwata, pluie : cibles basses ou larges), les micros étouffés entrent dans les files. Testé par `test_the_queues_follow_the_exclusions_of_the_detector`.

#### `require_database(cfg)` — [workbench.py:464](workbench.py#L464)

- Quand : `app._setup` (le poste affiche le message au lieu d'ouvrir une base vide que `connect` créerait), `cli._annotation_db` (annotate, export-labels, import-labels, paquet).
- Reçoit : la configuration. Renvoie : `config_path(cfg, "db")`. Pour un détecteur autre que Blanci dont la base n'existe pas encore : FileNotFoundError « le détecteur X n'a pas encore de base (…) : lancer d'abord l'inventaire et le contrôle qualité (lanceur 1_inventaire_qc de son dossier, ou `blanci --detecteur X pipeline`), puis relancer. » Pour Blanci, le chemin tel quel, même absent (rien ne change).
- Limite : le message nomme la commande `pipeline` et le lanceur `1_inventaire_qc`, écrits au lot 3.

#### `content_filter_names(taxa)` — [workbench.py:569](workbench.py#L569)

- Quand : `app.main`, filtre « Ce qui y a été entendu ».
- Renvoie : `CONTENT_FILTERS` avec les taxons du projet à leur place : le `nom_court` d'une cible (`etiquettes.target_named` : « kwata » pour « Ateles paniscus »), sinon le nom au genre abrégé (`short_name`). Pour Blanci, le même texte qu'avant (« A. blanci »).

#### `with_peak_frequencies(intervals, path, channel=0, default_band=None, n_fft=2048, bands_by_label=None)` — [workbench.py:784](workbench.py#L784)

- Quand : `app._save_extract`, avant `save_span`.
- Changé : une fenêtre en temps seulement est mesurée dans la bande de la cible de son étiquette (`bands_by_label`, de `label_bands`), sinon dans `default_band` (la bande d'écoute), sinon sur toute la hauteur ; une boîte garde sa bande. Même règle dans `fmeOf` du visualiseur (`D.bands`).
- Pourquoi : la FME d'un coup de feu (250–2 000 Hz) cherchée dans la bande d'A. blanci serait fausse.

#### `VIEW_TOP_HZ`, `COLOR_FLOOR_HZ`, `target_bands(cfg)`, `project_targets(taxa, path=None)`, `listening_band(cfg, targets=None)`, `label_bands(cfg, targets=None)` — [workbench.py:826](workbench.py#L826), [workbench.py:826](workbench.py#L826), [workbench.py:826](workbench.py#L826), [workbench.py:826](workbench.py#L826), [workbench.py:826](workbench.py#L826)

- Quand : `app.main` et `paquet.build_package`.
- `target_bands` : {cible : (f basse, f haute)} tirée de `labels.signals_of(cfg)` (bloc `signal` de `cibles.yaml`, sinon celui de la config).
- `project_targets` : les cibles que nomment les taxons du projet (`etiquettes.species_code`, qui retrouve une cible par son espèce, puis `labels.target_of`) ; toutes les cibles du détecteur si aucune (projet d'une autre espèce).
- `listening_band` : de la plus basse à la plus haute des bandes de ces cibles. Passe-bande de départ du visualiseur et bande par défaut de la FME. A. blanci : 4 400–5 500 Hz, comme `signal.band_hz` avant. Limite : deux cibles éloignées donnent une bande qui couvre l'entre-deux.
- `label_bands` : {étiquette : bande de sa cible} (chant, plusieurs, solo, douteux de chaque cible).

#### `view_top_hz(bands, floor=VIEW_TOP_HZ)`, `color_floor_hz(bands, floor=COLOR_FLOOR_HZ)` — [workbench.py:877](workbench.py#L877), [workbench.py:886](workbench.py#L886)

- Quand : `app.main`, `paquet.build_package`.
- `view_top_hz` : haut de la vue à l'ouverture d'un extrait : 10 kHz (la vue d'A. blanci, gardée comme plancher), ou la plus haute borne des bandes + 10 %, arrondie au kHz supérieur (une pluie à 16 kHz : 18 kHz). Le visualiseur la ramène sous la moitié de la fréquence d'échantillonnage dès la piste décodée. Une cible basse (coup de feu, 250–2 000 Hz) reste visible sous 10 kHz.
- `color_floor_hz` : bas de la bande où se cale l'échelle des couleurs : 500 Hz (le vent grave hors calcul, réglage d'avant), ou la borne basse d'une cible plus basse (250 Hz pour un coup de feu), pour que son énergie compte.
- Limite : les 10 % et les 500 Hz sont des choix d'affichage, pas mesurés sur des écoutes d'autres cibles.

## Files d'écoute (`selection.py`)

#### `queue_dir(cfg)` — [selection.py:575](selection.py#L575)

- Quand : tout ce qui lit ou écrit une file (`write_queue`, poste, `blanci candidates`, `paquet`).
- Changé : sans `paths.queues`, `files_ecoute/` du dossier d'annotations pour un détecteur autre que Blanci (le détecteur de `cfg["detecteur"]`) ; `paths.reports/files/` pour Blanci, comme avant.

#### `phenology_candidates`, `negative_mining_candidates` — [selection.py:384](selection.py#L384), [selection.py:317](selection.py#L317)

- Quand : méthodes « phenology » et « negative_mining » du sélecteur.
- `phenology_candidates` : drapeaux du détecteur (`excluding_flags(cfg)`) ; testé par `test_the_phenology_template_follows_the_exclusions_of_the_detector`.
- `negative_mining_candidates` (mode `unlikely`) : `activity.reference.low_months` facultatif ; avec une référence vide (valeur générique), seules les heures hors pic comptent. Testé par `test_negative_mining_without_an_activity_reference`.

#### `suspect_candidates(con, cfg, encoder_id, n=50, version="default", target=None)` — [selection.py:433](selection.py#L433)

- Quand : méthode « suspects » du sélecteur (détections isolées, `status = 'suspect'` de la table `decisions`).
- Changé (correctif du lot 2-D, resserré à l'intégration du lot 2) : seules les décisions dont le `threshold_id` commence exactement par celui de la logistique de la cible (`<enc>:head:<v>[:<cible>]:p`) ou de sa fusion (`<enc>:fusion:<v>[:<cible>]:p`) sont prises, par préfixe exact (`substr`, pas `LIKE`, dont le `_` des noms d'encodeurs serait un joker). Les décisions d'une autre tête de la même version (`<enc>:head-<méthode>:…`, écrites par `service.score_and_decide(..., method=<méthode>)`), d'une autre cible ou sous tout autre identifiant sont écartées, même avec une seule cible (l'ancien motif `%` prenait toute la version). Pourquoi : le noyau de la file (`_head_model`) est la logistique ; avant le registre des têtes, seules la logistique et la fusion écrivaient des décisions, donc rien ne change pour Blanci (sa base réelle n'a d'ailleurs aucune décision au 03/12/2026, relu en lecture seule). Testé par `test_suspects_ignore_the_decisions_of_another_head` et `test_suspects_keep_the_fusion_and_only_the_logistic_thresholds` (`tests/annotation/test_selection.py`).

## Interface

#### `app._setup(config)`, `app._save_extract(…, band_hz=None, bands=None)`, `app.main()` — [app.py:192](app.py#L192), [app.py:865](app.py#L865), [app.py:1706](app.py#L1706)

- `_setup` surveille toutes les couches de la config et ouvre `require_database(cfg)` ; `main` crée l'en-tête de départ (`ensure_start_project`), affiche le message et s'arrête si la base manque, lit les taxons du projet (`header_taxa`), en tire les cibles (`project_targets`), la bande d'écoute, les bandes par étiquette, le haut de la vue et le calage des couleurs, passés au visualiseur et à `_save_extract` (FME).
- `main()` n'est appelé que si le script tourne comme module `__main__` ([app.py:2171](app.py#L2171)) : c'est le cas sous `streamlit run` (`blanci annotate`) et sous `AppTest.from_file` (tests lents), pas pour un `import blanci.annotation.app`. Avant le 07/12/2026, l'appel était nu : les tests qui importent le poste pour tester ses fonctions (`test_role_mark.py`, `test_send_copy.py`, `test_fenetres.py`) ouvraient la base de la config par défaut, `data/db/blanci.sqlite`, donc le disque externe par la jonction `data/` (une base vide y a été créée le 02/12/2026).

#### `viewer_args(…, fview_hz=10_000.0, …, bands=None, color_floor_hz=500.0, detector=None)` — [viewer.py:2739](viewer.py#L2739) ; `paquet.build_package` — [paquet.py:96](paquet.py#L96)

- Quand : à chaque passage du poste (`app.main`) ; le paquet écrit les mêmes valeurs dans `paquet.js`, que `web/poste.html` transmet.
- Fait : `viewer_args` passe `bands` (FME par étiquette, `fmeOf`), `fcolor` (bas du calage des couleurs, `reference`) et `detector` (défaut : `detecteurs.detector_name()`) au composant ; sans `bands` ni `fcolor`, le comportement d'avant (bande d'écoute, 500 Hz). Le paquet écrit `band`, `bands`, `fview`, `fcolor` tirés des cibles du détecteur (Blanci : 4,4–5,5 kHz, 10 kHz, 500 Hz, comme avant) et `detector`.
- Côté navigateur : le passe-bande (pointillés, « Bande seule ») est retenu dans `localStorage` par détecteur (`S.bandBy[D.detector]`, `S.bandFor`) ; un détecteur qui n'en a pas encore part de `D.band`, la bande de ses cibles ; le passe-bande gardé avant le gabarit est rangé sous Blanci (migration au premier passage). La vue d'ouverture `D.fview` est ramenée sous `fmax()` (moitié de la fréquence d'échantillonnage, 24 kHz au plus) dès la piste décodée, et l'extrait suivant est préparé à cette hauteur.
- Pourquoi : `localStorage` est propre à l'adresse, donc au port, pas au détecteur : sans cela, un poste de coups de feu ouvert sur le port de Blanci gardait 4,4–5,5 kHz et « Bande seule » filtrait la cible hors de la bande.

## Commandes (`cli.py`)

#### `annotate(ctx, port=None)`, `export_labels`, `import_labels`, `package`, `_annotation_db(cfg)` — [cli.py:2492](../cli.py#L2492), [cli.py:526](../cli.py#L526), [cli.py:556](../cli.py#L556), [cli.py:629](../cli.py#L629), [cli.py:602](../cli.py#L602)

- Quand : `blanci [--detecteur X] annotate | export-labels | import-labels | paquet`.
- `annotate` ouvre le poste de n'importe quel détecteur ; `--port N` le place sur un port donné (`--server.port N` de Streamlit, avant le `--`), pour deux postes en même temps. Un détecteur sans base : « Erreur : … pas encore de base … », code 1 (`_annotation_db`), avant de lancer Streamlit ; idem pour `export-labels`, `import-labels` et `paquet`.
- `export-labels` et `import-labels` : dossier par défaut `detecteurs.annotations_dir()`. `import-labels` : un nouvel annotateur et une étiquette ajoutée (`custom_…`) vont dans `annotateurs.txt` et `etiquettes.json` du dossier d'annotations du détecteur ; Blanci garde les fichiers par défaut du poste (`annotations/` du dépôt). Depuis le 07/12/2026, ce travail est fait par `workbench.register_imported` (partagé avec le clic 1), et les étiquettes ajoutées se lisent aussi dans les fichiers de réponses (`service.imported_label_codes`), plus seulement dans les CSV ; `MY_NAMES` est passé de `cli.py` à `workbench.py`.
