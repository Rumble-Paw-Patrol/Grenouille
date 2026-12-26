# `kit/tableau/` : le code fonction par fonction

Fiche ouverte le 07/12/2026 avec le module (DECISIONS n° 230). Pour savoir si elle est périmée : `git diff --stat <commit du n° 230> -- kit/tableau`.

Le tableau de bord des encodeurs et des têtes d'un détecteur : l'étape 5 (`5_visualiser`). Une page Streamlit en six onglets, lancée seule par `kit <détecteur> tableau` ou incluse comme page « Visualiser » de l'application (`kit/application/`). Trois règles : chaque chiffre affiché sort d'un fichier ou d'une fonction du dépôt, jamais recopié à la main ; chaque comparaison dit son effectif et son incertitude (IC par tirage avec remise des micros, Holm, Wilson) ; tout est lu en lecture seule (la base par `pipeline.read_only_database`, aucun fichier écrit nulle part).

| Fichier | Lignes | Rôle |
|---|---|---|
| [`donnees.py`](donnees.py) | 781 | ce que montre chaque onglet, sans Streamlit : rapports de têtes, comparaison des encodeurs, débit et stocks, licences, logits |
| [`graphiques.py`](graphiques.py) | 269 | les graphiques Altair (forêt d'intervalles, écarts appariés, barres classées, part par heure), aux couleurs du poste |
| [`page.py`](page.py) | 878 | la page : `render(cfg)`, les six onglets, les calculs gardés en mémoire |
| [`app.py`](app.py) | 41 | le script Streamlit autonome : configuration de page, puis `render` |
| [`lancement.py`](lancement.py) | 68 | la ligne de commande Streamlit et son environnement (`kit <détecteur> tableau`) |
| [`licences.yaml`](licences.yaml) | 157 | le registre des licences des encodeurs : une entrée par encodeur de `encoders.models`, avec la source et la date du relevé |
| [`__init__.py`](__init__.py) | 14 | une docstring, aucun code |

## La chaîne

Lecture : `a → b` veut dire « `a` appelle `b` » ; un point-virgule sépare les appels successifs d'une même fonction. Les noms sans préfixe sont dans `tableau/`.

- **`kit <détecteur> tableau`** et le lanceur `5_visualiser` (`kit <détecteur> pipeline visualisation`) : `cli.tableau` (ou `cli.pipeline_command`, après `pipeline.run_pipeline`) → `lancement.open_dashboard` → `core/ports.reserved`, `command`, `environment` (→ `annotation/style.theme_env`) ; `python -m streamlit run app.py` → `app.main` → `config_file`, `core/config.load_config`, `page.render`.
- **Chaque affichage** : `page.render` → `annotation/style.css` (si `habiller`) ; `donnees.places` ; `st.tabs` ; la fonction de l'onglet ouvert, et elle seule.
- **Vue d'ensemble** : `_overview` → `_stocks` (→ `donnees.stocks`, sans disque) ; `used_encoders` ; `head_report_stocks` ; `_oof_sources` → `oof_sources` → `evaluation/oof.list_sources` ; `licence_table` → `read_licences` ; `_head_report` → `head_report` → `_section` ; `graphiques.forest`.
- **Encodeurs comparés** : `_encoders` → `_comparison` → `open_database` → `pipeline.read_only_database` ; `compare_encoders` → `evaluation/oof.list_sources`, `reference_sources`, `encoder_names`, `reference_source` (→ `_name_of`), `evaluation/full_benchmark.run_full_benchmark`, `holm_needs` ; `graphiques.forest`, `graphiques.difference`, `_verdicts`.
- **Têtes par encodeur** : `_heads` → `head_report_stocks` ; `_head_report` → `head_report` ; `graphiques.forest`, `graphiques.difference`.
- **Coût et stocks** : `_cost` → `throughput` ; `graphiques.ranked_bars` ; `_stocks` → `encodable_durations` (→ `embedding/embed.select_recordings`, `inputs/qc.excluding_flags`, et en mode `annotated` `inputs/dataset.benchmark_subset`), `encode_mode`, `stocks` → `stock_files` (→ `embedding/store.EmbeddingStore.fragments`), `expected_windows` → `embedding/grid.window_grid`, `gauge_reference` ; `_meters`. Sur demande : `_stock_count` → `stock_recording_count` → `pipeline.stock_recordings`.
- **Licences** : `_licences` → `licence_table` → `read_licences`, `used_encoders`.
- **Logits** : `_logit_tab` → `logit_stocks` → `places` ; `_logit_stock` → `logit_classes`, `logit_lots`, `_logits` → `read_logits` ; `logit_summary` ; `_context` → `recording_context` ; `logit_share_by` → `evaluation/evaluate.wilson_interval` ; `graphiques.share_by_hour`, `graphiques.forest`. Sur demande : `_classifiers` → `classifier_logits`.

## `donnees.py` : ce qui est montré

Aucun import de Streamlit : chaque fonction se teste seule. Tests : [`tests/tableau/test_donnees.py`](../../tests/tableau/test_donnees.py), sur le petit détecteur de [`tests/tableau/conftest.py`](../../tests/tableau/conftest.py).

#### Constantes — [donnees.py:42](donnees.py#L42)

- `LICENCES_FILE` : `licences.yaml`, à côté. `COMMERCIAL_USES` : les valeurs permises de `usage_commercial` (`oui`, `sous_reserve`, `non`, `non_relevee`) et leur libellé, symbole et texte (le symbole ne porte jamais seul le sens). `LICENCE_FIELDS` : les cinq champs obligatoires d'une entrée.
- `HEAD_PREFIX = "tetes_"`, `HEAD_COLUMNS` : un rapport de têtes est un `tetes_<stock>.csv` qui a au moins ces colonnes. `LEVELS` : niveaux enregistrement et fenêtre. `THROUGHPUT_FILE = "debit.csv"`.
- `LOGIT_KEYS`, `LOGIT_LOTS` : colonnes de clé et fichiers d'un stock de logits (scripts/encodage/logits_perch_v2.py) ; le reste des colonnes est une classe par colonne. `LOGIT_QUANTILES`, `LOGIT_THRESHOLDS` : ce que dit le résumé des logits. `ALPHA = 0.05`.

#### `Places`, `places(cfg)` — [donnees.py:68](donnees.py#L68)

- Renvoie : les chemins où lit le tableau : rapports, stocks d'embeddings, base, et les dossiers de logits possibles, dans l'ordre (`<embeddings>/../logits`, puis le dossier au-dessus de celui de la base ; sans doublon). Pour Blanci, les deux donnent `data/logits/` sur le disque externe.
- Lot 10 de l'audit de portabilité (21/12/2026) (B11) : une base à la racine d'un disque (`E:/detecteur.sqlite`) prend le dossier de la base (avant : `IndexError`, tout le tableau tombait) ; même garde dans `scripts/encodage/logits_perch_v2.py`. `default_logit_classes(stock, classes)` (F71) : la classe que `cibles.yaml` déclare pour chaque cible (`foundation`), présente dans le stock, est cochée dans l'onglet Logits (avant : la première colonne).

#### `open_database(cfg)`, `modified(path)` — [donnees.py:93](donnees.py#L93)

- `open_database` : la base en lecture seule (`pipeline.read_only_database` : `mode=ro&immutable=1`, ni `-wal` ni `-shm` créés à côté d'une base fermée), ou None si elle n'existe pas.
- `modified` : la date de modification d'un fichier (0 s'il manque) ; clé de cache, pour qu'un rapport réécrit soit relu.

#### `read_licences(path=LICENCES_FILE)` — [donnees.py:113](donnees.py#L113)

- Renvoie : le registre, contrôlé. Une entrée sans l'un des `LICENCE_FIELDS`, ou un `usage_commercial` hors de `COMMERCIAL_USES` : `ValueError`. Pourquoi : une faute de frappe ne doit pas afficher un encodeur libre par erreur. Lu par `core/config.read_yaml` (26/12/2026) : un encodeur écrit deux fois est refusé aussi, avec ses deux lignes.

#### `used_encoders(cfg, stock_names=None)` — [donnees.py:133](donnees.py#L133)

- Renvoie : les encodeurs du détecteur : `pipeline.encoders`, `pipeline.score_encoders`, puis ceux qui ont un stock en base, sans doublon, dans cet ordre.

#### `licence_table(cfg, licences=None, stock_names=None)` — [donnees.py:145](donnees.py#L145)

- Renvoie : une ligne par encodeur de `encoders.models`, ceux du détecteur d'abord : licence, usage commercial (code et libellé), conditions, source, date du relevé, et `detecteur` (vrai s'il sert à ce détecteur). Un encodeur absent du registre est « non relevée », jamais libre.

#### `HeadReport`, `head_report_stocks(reports)` — [donnees.py:181](donnees.py#L181)

- `HeadReport` : le rapport du benchmark des têtes d'un stock (`kit … heads`, étape `tetes`) : tableau, comparaisons à la tête de référence, verdict de la sélection honnête, date du fichier.
- `head_report_stocks` : les stocks qui ont un `tetes_<stock>.csv` lisible (colonnes `HEAD_COLUMNS`) ; le fichier `_comparaisons.csv` et un rapport d'un ancien format sont laissés de côté.
- `report_label(stock)` ([donnees.py:208](donnees.py#L208)) : nom affiché d'un rapport ; à plusieurs cibles, « <stock> (cible strix) » pour `tetes_<stock>_strix.csv` (avant : un stock « <stock>_strix »).

#### `head_report(reports, stock)` — [donnees.py:241](donnees.py#L241)

- Renvoie : le `HeadReport` du stock : CSV des têtes trié par niveau puis AP décroissante, CSV des comparaisons (vide s'il manque ou s'il n'a pas d'en-tête : `_comparisons`), section « Sélection honnête (R74, R80) » du Markdown (`_section`).
- `_comparisons(path)` ([donnees.py:228](donnees.py#L228)) : un benchmark d'une seule tête (défaut d'un détecteur neuf) écrivait, avant le correctif de `compare_to_reference`, un `_comparaisons.csv` de 2 octets que `pandas.read_csv` refuse (`EmptyDataError`) : lu comme un tableau vide (audit de portabilité, B10).
- Piège : les noms de fichier sont écrits en entier, sans `Path.with_suffix` : `birdnet-bacpipe1.3.5` a des points, et `with_suffix` aurait cherché `tetes_birdnet-bacpipe1.3.csv`.

#### `encoder_names(con)`, `_name_of(stock, names)` — [donnees.py:267](donnees.py#L267)

- Stock → nom de l'encodeur : `models.name` en base, sinon le début du nom du stock (`perch_v2-bacpipe1.3.5`, `perch_v2@o70` → `perch_v2`).

#### `reference_sources(sources, head)`, `reference_source(cfg, candidates, names)` — [donnees.py:284](donnees.py#L284)

- `reference_sources` : les sources hors fold `<stock>/<tête>` de la sorte `encoder_head` dont la tête est `head` : la tête de référence de chaque stock qui en a une. Une seule tête par encodeur, fixée d'avance (`head.reference`) : comparer la meilleure tête de chacun serait un choix après coup.
- `reference_source` : l'encodeur de référence, fixé d'avance : `benchmark.reference` s'il est parmi les candidates, sinon le premier encodeur de `pipeline.score_encoders`, puis de `pipeline.encoders`, qui a une source. None : rien de fixé ; `run_full_benchmark` prend alors la meilleure AP, et la page dit qu'elle est choisie après coup.

#### `holm_needs(n_comparisons, alpha=ALPHA)` — [donnees.py:314](donnees.py#L314)

- Renvoie : le nombre minimal de tirages avec remise pour que Holm puisse conclure sur `n_comparisons` comparaisons : la plus petite p atteignable, 2/(n + 1), doit passer sous α/M, d'où n ≥ 2M/α. Sous ce nombre, la page avertit que Holm ne peut rien conclure.

#### `compare_encoders(con, cfg, target=None)` — [donnees.py:321](donnees.py#L321)

- Fait : compare les encodeurs sur les MÊMES enregistrements, chacun avec sa tête de référence, à partir des scores hors fold déjà écrits (`<reports>/oof/`) : `run_full_benchmark(…, common=True)`, niveau enregistrement, AP [IC par tirage avec remise des micros], rappel aux précisions plancher [Wilson], écart apparié à l'encodeur de référence avec Holm, rappel par site. Rien n'est réentraîné.
- Renvoie : la sortie de `run_full_benchmark`, plus la tête, les noms d'encodeurs, `n_boot`, `n_boot_holm` (`holm_needs`), le nombre de comparaisons et la plus petite p atteignable. None s'il y a moins de deux stocks à comparer.
- Garde du jeu de test : une source dont les scores rangés ont utilisé des points d'écoute de test n'est pas comparée ; `reserved` les donne et l'onglet les nomme. S'il reste moins de deux encodeurs, ou si la référence est écartée, `ValueError` qui dit la raison.
- Plusieurs cibles (S39, reste du lot 3b, 22/12/2026) : une cible à la fois, `target` obligatoire (`resolve_target`), choisie dans l'onglet ; ses seules sources `<stock>/<tête>:<cible>`, comme `benchmark-all` ; `benchmark.reference` écrite sans cible vaut pour chacune (avant : `ValueError` qui renvoyait à `benchmark-all`).
- Coût : ≈ 40 s sur Blanci (959 enregistrements communs, 1 000 tirages), une fois par version des scores et de la base (cache de la page).

#### `oof_sources(cfg)` — [donnees.py:366](donnees.py#L366)

- Renvoie : les sources du stock de scores hors fold (`oof.list_sources`), vide s'il n'y en a pas ou s'il est illisible.

#### `throughput(reports)` — [donnees.py:379](donnees.py#L379)

- Renvoie : le débit mesuré (`debit.csv` de `kit … throughput`), trié par fenêtres par seconde, et la ligne « Machine : » de `debit.md` (la machine et les conditions de la mesure). Vide si la mesure n'a pas été faite.

#### `stock_files(root, stock)` — [donnees.py:398](donnees.py#L398)

- Renvoie : (partitions, fenêtres, Go) d'un stock sur disque. Les fenêtres sont lues dans les métadonnées des fichiers Parquet, sans lire les données ; les morceaux pas encore fondus comptent. (0, 0, 0) si le dossier manque. Quelques secondes par stock sur un disque externe.

#### `encodable_durations(con, cfg, *, annotated=False)`, `expected_windows(durations, window_s, hop_s)` — [donnees.py:422](donnees.py#L422)

- `encodable_durations` : les durées des enregistrements encodables, comme `kit … embed` les choisit : l'inventaire moins ceux que les drapeaux du détecteur écartent (`embed.select_recordings`, `qc.excluding_flags`). Avec `annotated`, les seuls annotés (`dataset.benchmark_subset`), ceux qu'encode le clic 2 en `pipeline.encode: annotated` (`encode_mode`).
- `expected_windows` : les fenêtres que la grille d'un stock (`grid.window_grid`, fenêtre et pas) donne pour ces durées, calculées une fois par durée distincte (arrondie au centième). C'est le dénominateur de la jauge des stocks.
- Lot 10 de l'audit de portabilité (21/12/2026) (F70) : en `pipeline.encode: annotated`, la jauge rapportait tout stock aux seuls annotés ; Blanci, dont les stocks couvrent le corpus (clic 3 et scripts d'encodage), affichait ≈ 11 800 %, et son stock incomplet `birdnet_v3-bacpipe1.3.5` (98,7 % du corpus) ne se distinguait plus. Corrigé le même jour : chaque stock choisit sa référence (`gauge_reference`, fiche suivante).

#### `gauge_reference(on_disk, corpus, annotated)` — [donnees.py:453](donnees.py#L453)

- Renvoie : « annotés » ou « corpus », ce à quoi la jauge d'un stock se rapporte. « annotés » (ce qu'encode le clic 2 en `pipeline.encode: annotated`) tant que les fenêtres du stock sur disque restent sous la moyenne géométrique des fenêtres attendues des annotés et du corpus ; « corpus » au-delà (stock étendu par le clic 3 ou un script), sans annotés attendus, ou en mode `all` (`annotated` None).
- Pourquoi la moyenne géométrique : le stock est jugé contre la plus proche des deux références, en rapport. Quelques fenêtres gardées d'enregistrements écartés depuis ne font pas passer au corpus un stock des seuls annotés (un seuil « dès que le stock dépasse les annotés » l'aurait fait, et la jauge serait retombée à la part des annotés dans le corpus, 0,8 % pour Blanci) ; un stock du corpus presque complet ne passe pas aux annotés. Limite : un clic 3 à peine commencé (moins de la moyenne géométrique) se lit encore contre les annotés, au-delà de 100 % (jauge arrêtée à 100 %, le chiffre dit « des annotés »).
- Blanci (lecture seule, 21/12/2026 ; 905 enregistrements annotés encodables sur 107 293) : `birdnet-bacpipe1.3.5`, `birdnet_v3_0-3.0.1` et `perch_v2-bacpipe1.3.5` à 100 % du corpus, `birdnet_v3-bacpipe1.3.5` à 98,7 % du corpus, `audioprotopnet-bacpipe1.3.5` à 11,1 % des annotés (4 747 fenêtres sur 42 736).

#### `stocks(con, cfg, *, disk=True, durations=None, annotated=None)` — [donnees.py:468](donnees.py#L468)

- Renvoie : une ligne par stock d'encodeur de la table `models` : fenêtre, pas, dimension, débit du dernier passage, cumul des passages (`totals` : enregistrements, fenêtres, heures de calcul ; absent pour un stock encodé avant le cumul) ; avec `disk`, partitions, fenêtres et Go sur disque (`stock_files`) ; avec `durations` (le corpus), le nombre d'encodables et les fenêtres attendues à la grille de chaque stock (`fenetres_corpus`) ; avec `annotated` (les seuls annotés), `encodables_annotes` et `fenetres_annotes`. `reference` (`gauge_reference`) dit à quoi la jauge se rapporte, `fenetres_attendues` est le sien.
- Pourquoi la jauge compare le disque à la grille et pas au cumul : le cumul ne compte que les passages de `kit … embed`, pas les encodages faits par script ; sur Blanci, BirdNET y paraissait encodé à 7 % alors que son stock est complet (8 476 479 fenêtres sur 8 476 479 attendues).

#### `stock_recording_count(cfg, stock)` — [donnees.py:539](donnees.py#L539)

- Renvoie : le nombre d'enregistrements distincts d'un stock (`pipeline.stock_recordings` : la colonne recording_id de toutes les partitions). Lent sur un gros stock : la page ne le calcule que sur demande.

#### `logit_stocks(cfg)`, `logit_lots(stock)`, `logit_classes(stock)` — [donnees.py:551](donnees.py#L551)

- `logit_stocks` : les dossiers `<data>/logits/<stock>/` qui ont des `lot_*.parquet`, dans le premier dossier de `Places.logits` qui en a. `logit_lots` : les lots d'un stock. `logit_classes` : les classes, colonnes du premier lot moins les clés.

#### `read_logits(stock, classes)` — [donnees.py:590](donnees.py#L590)

- Renvoie : une ligne par fenêtre : recording_id (catégoriel), offset_s, puis une colonne par classe demandée. Seules ces colonnes sont lues (`pyarrow.dataset`) : ≈ 50 s par classe pour les 2,6 millions de fenêtres de Blanci sur le disque externe.

#### `logit_summary(frame, classes, quantiles, thresholds)` — [donnees.py:606](donnees.py#L606)

- Renvoie : par classe, fenêtres, enregistrements, minimum, moyenne, quantiles (`LOGIT_QUANTILES`), maximum, part des fenêtres au-dessus de chaque seuil (`LOGIT_THRESHOLDS`). Un logit n'est pas une probabilité : un quantile dit où une fenêtre se range dans le stock, pas si la classe y est.

#### `recording_context(con, recording_ids=None)` — [donnees.py:636](donnees.py#L636)

- Renvoie : le site et le début (UTC) des enregistrements, lus dans `recordings`.
- Lot 4 de l'audit de portabilité (20/12/2026) : rend aussi `dataset`, pour le décalage du site de chaque jeu.

#### `logit_share_by(frame, name, context, by, quantile=0.999, utc_offset_h=0.0)` — [donnees.py:650](donnees.py#L650)

- Renvoie : par heure locale (`by="heure"`, décalage `recorder.filename_utc_offset_h`) ou par site (`by="site"`), la part des ENREGISTREMENTS dont au moins une fenêtre atteint le quantile `quantile` de la classe (calculé sur tout le stock), avec l'intervalle de Wilson à 95 % (`evaluate.wilson_interval`). Colonnes : groupe, enregistrements, au_dessus, part, part_lo, part_hi, seuil.
- Pourquoi l'enregistrement : les fenêtres d'un même enregistrement ne sont pas indépendantes ; une part de fenêtres aurait un intervalle trop étroit. Un enregistrement à cheval sur deux heures compte dans chacune ; un enregistrement absent de la base est laissé de côté.
- Calcul sur les codes de la catégorie recording_id : 1,7 s pour les 2,6 millions de fenêtres de Blanci, contre 25 s par une jointure sur le texte.
- Lot 4 de l'audit de portabilité (20/12/2026) (S52, F72) : une colonne `utc_offset_h` de `context` (`core.heures.utc_offsets`) l'emporte sur `utc_offset_h`. `logit_hours_coverage(frame, context)` ([donnees.py](donnees.py)) : enregistrements du stock, en base, datés. L'onglet Logits sépare « absents de la base » (rien) et « sans heure de début » : il écrit « N sur M ont une heure de début », ne trace pas la lecture par heure sous `page.LOGIT_MIN_DATED` (20) enregistrements datés, et garde la forêt par site et la table. Reprise après relecture du lot 4 (20/12/2026) : `logit_hours_shown(coverage, minimum)` ne cache la lecture par heure que si des enregistrements sans heure laissent moins de `minimum` datés (ou si aucun n'est daté), comme `activity.min_dated` : un petit stock tout daté se trace comme avant le lot ; `logit_zone(frame, context, default)` écrit le décalage des seuls enregistrements du stock (« UTC-6 » pour le seul jeu du Belize), et non celui du détecteur.

#### `classifier_logits(con)` — [donnees.py:767](donnees.py#L767)

- Renvoie : les classifieurs d'origine gardés à l'encodage (`encoders.models.<nom>.logit_classes`, rangés dans `scores` sous `<stock>:logit:<classe>`) : une ligne par classe, fenêtres, min, moyenne, max.
- Coût : la table `scores` n'a pas d'index sur `model_id` (clé primaire `window_id, model_id`) : la requête la parcourt en entier, ≈ 2 min sur Blanci. La page ne la lance que sur demande (interrupteur de l'onglet Logits).

## `graphiques.py` : les graphiques

Altair, rendu par `st.altair_chart(theme=None)` : les couleurs sont celles du poste d'annotation, pas celles de Streamlit. Règles de la compétence dataviz : une couleur d'accent pour ce qui est mis en avant (la référence, un écart significatif), du gris pour le reste ; traits de 2 px, points de 8 px cerclés de la couleur du fond, barres de 16 px aux bouts arrondis ; une infobulle sur chaque marque ; un tableau sous chaque graphique (en clair, le gris du contexte est sous 3:1 de contraste). Tests : [`tests/tableau/test_graphiques.py`](../../tests/tableau/test_graphiques.py).

#### `PALETTES`, constantes de taille — [graphiques.py:25](graphiques.py#L25)

- `PALETTES` : sombre (par défaut, comme le poste) et clair : surface, encre, texte atténué, grille, axes, accent, contexte, et trois teintes de série vérifiées par le validateur de la compétence dataviz (`validate_palette.py --pairs all`, dans les deux modes).
- `ROW_PX = 38` (hauteur d'une ligne de forêt), `BAR_PX = 16`, `MIN_HEIGHT = 110`, `PADDING` (64 px à droite pour la valeur écrite au bout du trait), `AXIS` (6 graduations au plus).

#### `palette(theme)`, `_configure(chart, theme)` — [graphiques.py:60](graphiques.py#L60)

- `palette` : la palette du thème, sombre pour tout autre valeur que « light ». `_configure` : fond transparent, police, couleurs des axes et de la grille, taille des libellés.

#### `forest(frame, label, value, lo, hi, *, emphasis, title, domain, tooltip, fmt, theme)` — [graphiques.py:104](graphiques.py#L104)

- Dessine : une ligne par élément, point (valeur) et trait (intervalle), triées par valeur décroissante, la valeur écrite au bout du trait. `emphasis` : colonne booléenne des lignes en couleur d'accent. `fmt` : formats d3 de l'axe et de la valeur (AP : `.2f`, `.3f` ; part : `.1%`, `.2%`). Sans intervalle (NaN), la valeur s'écrit à côté du point.

#### `FLAT_PAD`, `_domain(frame, columns, within=True)` — [graphiques.py:86](graphiques.py#L86)

- Domaine de l'axe quand toutes les valeurs dessinées sont égales, None sinon. Une AP de 1 à l'intervalle [1 ; 1] donnait un axe de longueur nulle et un graphique vide ; l'axe va maintenant de 0,95 à 1.

#### `difference(frame, label, diff, lo, hi, *, significant, title, tooltip, theme)` — [graphiques.py:149](graphiques.py#L149)

- Dessine : les écarts appariés à la référence, leur intervalle et la ligne du zéro en pointillé ; en accent ceux qui restent significatifs après Holm. Le tableau sous le graphique le dit en toutes lettres (« ✓ oui », « ✗ non »).

#### `ranked_bars(frame, label, value, *, emphasis, title, fmt, tooltip, theme)` — [graphiques.py:195](graphiques.py#L195)

- Dessine : des barres horizontales classées, une teinte (accent pour `emphasis`), la valeur au bout. Sert au débit des encodeurs, ceux du détecteur en accent.

#### `share_by_hour(frame, *, x, part, lo, hi, title, theme)` — [graphiques.py:228](graphiques.py#L228)

- Dessine : une part par heure locale (0 à 23), ligne de 2 px, bande de l'intervalle à 10 % d'opacité, marqueurs. Une seule série : le titre de la section la nomme, pas de légende.

#### `_tip(frame, column)` — [graphiques.py:263](graphiques.py#L263)

- L'infobulle d'une colonne : nombres à trois décimales, entiers tels quels, texte sinon.

## `page.py` : la page

`render(cfg)` dessine la page dans l'application qui l'appelle : `app.py`, ou la page « Visualiser » de l'application (`kit/application/`). Contrat avec l'application (note de la session application-streamlit, 07/12) : ni `st.set_page_config` ni `st.navigation` ; rien dans la barre latérale ; clés de widgets préfixées `tenc-` ; habillage du poste posé par l'hôte quand il passe `habiller=False`. Tests : [`tests/tableau/test_rendu.py`](../../tests/tableau/test_rendu.py) (lents : AppTest, ≈ 3 s par rendu).

#### `TABS`, `PAGE_TITLE`, `CSS` — [page.py:38](page.py#L38)

- Les six onglets, le titre, la feuille propre à la page (tuiles, jauges, classes `gt-…`), aux variables de l'habillage du poste (`--surface`, `--line`, `--muted`, `--accent`).

#### Petits morceaux — [page.py:76](page.py#L76)

- `_theme` : clair ou sombre, d'après Streamlit (`st.context.theme.type`), pour les couleurs des graphiques. `_chart` : un graphique Altair sur toute la largeur, sans le thème de Streamlit. `_kpis` : une rangée de tuiles (libellé, valeur, note). `_meters` : une liste de jauges (nom, part, chiffre), la part arrêtée à 100 %. `_num`, `_int` : nombres à la française (virgule décimale, espace des milliers), « — » pour une valeur manquante. `_verdicts` : les colonnes de significativité en toutes lettres. `_oof_stamp` : la date du plus récent fichier de scores hors fold.

#### `COLUMN_TEXTS`, `column_text(name)`, `_columns(frame, fmt, **formats)` — [page.py:146](page.py#L146)

- Les en-têtes des tableaux en français ; les données gardent le nom du fichier, rappelé en infobulle. `column_text` compose aussi « rappel à la précision 0.1, borne basse » (`recall@p0.1_lo`). Une colonne inconnue garde son nom.

#### `NO_AP` — [page.py:48](page.py#L48)

- Le texte montré à la place du graphique quand aucune AP n'a pu être calculée.

#### `_key(cfg)` — [page.py:242](page.py#L242)

- La clé de cache d'un détecteur : son dossier et ses chemins (`donnees.places`). Deux détecteurs, ou le même avec une autre `--config`, n'ont jamais le même cache ; la config elle-même n'est pas hachée (argument `_cfg` des fonctions gardées en mémoire).

#### Calculs gardés en mémoire — [page.py:149](page.py#L149)

- `_head_report`, `_comparison`, `_oof_sources`, `_stocks`, `_stock_count`, `_logits`, `_context`, `_classifiers` : les fonctions de `donnees.py` sous `st.cache_data`, clées par le détecteur et la date des fichiers qu'elles lisent (rapport, scores hors fold, base, lots de logits). Un fichier réécrit est relu ; sinon, l'onglet s'ouvre sans recalcul.

#### `render(cfg, habiller=True)` — [page.py:323](page.py#L323)

- Fait : pose la feuille (l'habillage du poste en plus si `habiller`), le surtitre `kit <dossier> tableau · 5_visualiser`, le titre, les chemins lus (rapports, base en lecture seule, stocks), puis les onglets. Seul l'onglet ouvert est calculé (`st.tabs(on_change="rerun")` et `.open`) : la comparaison des encodeurs ou la lecture des logits ne se lancent pas à l'ouverture de la page.

#### `_overview` — [page.py:358](page.py#L358)

- Tuiles : encodeurs du détecteur, rapports de têtes, sources hors fold, encodeurs libres d'usage commercial. Puis, au niveau choisi, l'AP de chaque encodeur avec sa tête de référence (en accent) et sa meilleure tête (en gris, choisie après coup), lue dans les rapports. Chaque encodeur y est jugé sur ses propres enregistrements : l'écart apparié est dans l'onglet suivant.

#### `_encoders` — [page.py:450](page.py#L450)

- Tuiles : enregistrements communs, positifs, référence (fixée par la config ou choisie après coup), tirages avec remise et minimum pour Holm. Avertissements : référence choisie après coup ; trop peu de tirages pour que Holm conclue ; sources calculées sur d'autres labels qu'aujourd'hui (empreinte changée : chiffres à relancer). Puis la forêt des AP, les écarts appariés avec Holm, le rappel aux précisions plancher et par site.

#### `_heads` — [page.py:571](page.py#L571)

- Le rapport de têtes d'un stock (sans les numéros R74 et R80 du titre du rapport) : tuiles (têtes comparées, positifs, négatifs, date du rapport), forêt des AP (la référence en accent), verdict de la sélection honnête, écarts à la référence avec Holm, tableau complet.

#### `_cost` — [page.py:634](page.py#L634)

- Le débit mesuré (barres, la machine de la mesure ; une mesure par encodeur, sans répétition : pas d'intervalle, et la page le dit), puis les stocks : une jauge par stock, fenêtres sur disque sur fenêtres attendues (en mode `annotated`, du corpus ou des annotés selon `gauge_reference`, et le chiffre dit lequel), et le tableau. Le compte des enregistrements distincts d'un stock se lance sur demande.

#### `_licences` — [page.py:729](page.py#L729)

- La règle du projet (DECISIONS n° 156 : poids publics et licence qui permet l'usage par l'ONF, EPIC), les tuiles par usage commercial, le registre ; par défaut les seuls encodeurs du détecteur.

#### `_logit_tab`, `_logit_stock` — [page.py:754](page.py#L754)

- Un stock de logits, trois classes au plus (chaque classe lue coûte de l'ordre d'une minute sur le disque externe) : tuiles, distribution des logits, puis pour une classe et un quantile (q99, q99,9, q99,99) la part des enregistrements au-dessus du seuil par heure locale et par site, avec Wilson. En bas, les classifieurs d'origine gardés à l'encodage, lus seulement si on le demande.

## `app.py`, `lancement.py` : lancer la page seule

Même mécanique que le poste d'annotation (`kit … annotate`). Tests : [`tests/tableau/test_graphiques.py`](../../tests/tableau/test_graphiques.py) (lancement) et [`tests/tableau/test_rendu.py`](../../tests/tableau/test_rendu.py) (application).

#### `app.config_file(argv=None)`, `app.main()` — [app.py:23](app.py#L23)

- `config_file` : le `--config` passé après `--`, sinon `$KIT_CONFIG`, sinon None (la config du détecteur). `main` : charge la config du détecteur de `KIT_DETECTEUR`, pose la page (titre « Encodeurs et têtes · <détecteur> », pleine largeur) et appelle `render`. Appelée à l'import : c'est le script que lance Streamlit.

#### `lancement.command(config_file=None, port=None)` — [lancement.py:34](lancement.py#L34)

- Renvoie : `python -m streamlit run app.py [--server.port <port>] -- [--config <fichier absolu>]`.

#### `lancement.QUIET_ENV` — [lancement.py:27](lancement.py#L27)

- Variables d'environnement qui retirent ce que Streamlit ajoute de lui-même : question sur l'adresse mail, bouton « Deploy », bulle « Help agents write better apps ». Reprises par l'application.

#### `lancement.environment(cfg, base=None)` — [lancement.py:45](lancement.py#L45)

- Renvoie : l'environnement de Streamlit : le thème du poste (`style.theme_env`) sous l'environnement existant (une variable `STREAMLIT_THEME_…` déjà posée garde la main), pas de question sur l'adresse mail au premier lancement, et `KIT_DETECTEUR` sur le dossier du détecteur de la commande, qui l'emporte sur une valeur héritée.

#### `lancement.open_dashboard(cfg, config_file=None, port=None)` — [lancement.py:54](lancement.py#L54)

- Fait : choisit et réserve le port (`core/ports.py` : 8501 s'il est libre, sinon celui du tableau de ce projet), écrit l'adresse, lance Streamlit et attend qu'il s'arrête (Ctrl+C, fenêtre fermée) ; renvoie son code de sortie. Un `port` demandé et déjà pris : message, code 1, rien n'est lancé. N'importe pas Streamlit : la CLI reste légère.

## `licences.yaml` : le registre

Une entrée par encodeur de `config/default.yaml` (`encoders.models`) : `licence`, `usage_commercial` (`oui`, `sous_reserve`, `non`, `non_relevee`), `conditions`, `source` (où la licence a été lue : DECISIONS, documentation du dépôt, page du modèle) et `releve` (date du relevé). Rien n'y est vérifié à nouveau par le code : une licence qui change se corrige à la main, avec sa nouvelle source et sa date. Un test vérifie que chaque encodeur déclaré a son entrée et que le fichier se relit sans erreur.
