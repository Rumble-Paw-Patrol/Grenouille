# `kit/embedding/` : le code fonction par fonction

Fiche vérifiée le 10/11/2026 sur le commit `9473508` du dépôt public (`git log -1 --format=%h`), arbre de travail sans modification dans ce dossier ; mise à jour le 19/11/2026 pour `channels.py` (piste par micro et par période) et ce qu'il change dans `embed.py`. Pour savoir si elle est périmée : `git diff --stat 9473508 -- kit/embedding` ; une sortie vide veut dire que le code de ce dossier n'a pas bougé.

`embedding/` est l'étape 2 : 7 fichiers, 2 727 lignes (recompté le 26/12/2026), plus le sous-dossier `encoders/` (11 fichiers, 1 468 lignes), qui a sa propre fiche : [`encoders/FONCTIONS.md`](encoders/FONCTIONS.md). Ce dossier choisit les enregistrements à encoder, les découpe en fenêtres, les passe dans un encodeur gelé, range les vecteurs (embeddings) dans des fichiers Parquet, et sait y chercher les fenêtres qui ressemblent à un exemple.

| Fichier | Lignes | Rôle |
|---|---|---|
| [`embed.py`](embed.py) | 1 083 | l'encodage : enregistrements → fenêtres → encodeur → stock ; identité d'un stock |
| [`channels.py`](channels.py) | 850 | la piste lue pour chaque enregistrement (règles par micro et par période, repli du son étouffé), et le retrait d'un stock de ce qui est encodé sur une autre |
| [`grid.py`](grid.py) | 88 | la grille de fenêtres d'un enregistrement (décalages, pas, chevauchement) |
| [`store.py`](store.py) | 372 | le stock d'embeddings : fichiers Parquet par encodeur, jeu, site et mois |
| [`index.py`](index.py) | 76 | la recherche par similarité cosinus dans un stock |
| [`poids.py`](poids.py) | 248 | poids des encodeurs présents sur le poste ou à télécharger, débit attendu |
| [`__init__.py`](__init__.py) | 10 | une docstring, aucun code |

## La chaîne

Lecture : `a → b` veut dire « `a` appelle `b` » ; un point-virgule sépare les appels successifs d'une même fonction. Les noms sans préfixe sont dans `embedding/`, les autres portent leur fichier. Chaque ligne a été remontée depuis `cli.py` et `service.py` en cherchant les appelants dans le code.

- **`kit <détecteur> embed`** : `cli.embed` → `overlap_from_cfg` ; `select_recordings` → `inputs/qc.is_excluded`, `inputs/qc.positive_recordings` ; avec `--subset benchmark` : `inputs/dataset.benchmark_subset` ; avec `--recordings` : la liste lue dans un CSV ; `cli.upstream_chain` → `signal_processing.upstream_from_cfg` ; `encoders.get_encoder` (voir la fiche d'`encoders/`) ; `cli._echo_grid` → `hop_for_overlap`, `window_grid`, `overlap_of` ; `embed_recordings`.
- **Dans `embed_recordings`, avant la boucle** : `encoders/base.stock_id` → `encoder_id` ; `resample_mode` ; `channels.channel_rules` ; `stock_identity` ; `check_stock_identity` ; `channels.check_stock_channels` → `channel_plan` → `stock_contents`, `recorded_channels`, `legacy_channels`, `expected_channels` ; `record_channels` ; `inputs/qc.positive_recordings` ; `hop_for_overlap` ; `_register_identity` → `_static_params` → `overlap_of` ; `month_of` ; `core/locate.RecordingFinder`.
- **Pour chaque partition (jeu, site, mois)** : `EmbeddingStore.consolidate` ; `EmbeddingStore.read_meta` ; `core/ahead.ahead` → `prepare` (dans le fil de lecture) → `inputs/qc.parse_flags` ; `find` → `core/locate.variants` ; `channels.recording_channel` → `rule_channel` → `matching_rule` ; `core/audio.load_audio` ; `inputs/qc.qc_indices`, `qc_flags`, `is_excluded` ; `window_grid` ; `encoder_windows` → `core/audio.resample`, `cut_windows`.
- **Pour chaque enregistrement lu, dans le fil principal** : `inputs/qc.merge_audio_flags` ; avec des portes : `signal_processing.load_onsets`, `recording_onsets`, `gate_values`, `Upstream.passes` ; `encoder.embed` ; `core/db.window_id_for` ; `_store_logits` ; la piste lue dans `stock_channels` (`channels.channel_key`) ; tous les 50 enregistrements `_flush` → `EmbeddingStore.append` → `_table`, `_write_atomic`. En fin de partition : `_flush` ; `EmbeddingStore.consolidate`.
- **À la fin du passage** : `inputs/qc.apply_audio_flags` (si un contrôle audio a eu lieu) ; `register_encoder` → `stock_identity`, `_static_params`, `_add_totals`.
- **`kit <détecteur> pistes`** : `cli.pistes` → `cli._stock_dir` ; `channels.channel_rules` ; `channel_plan` ; avec `--apply` : `archive_store` ; `drop_recordings` → `drop_from_partition` → `EmbeddingStore.consolidate` (stock et stock mis de côté).
- **`scripts/encodage/file_pistes.py`** (la file « bonnes pistes ») : `channel_plan`, `expected_channels`, `matching_rule`, `select_recordings`, `window_grid`, sur une base ouverte en lecture seule.
- **`kit <détecteur> tokens`** : `cli.tokens` → `overlap_from_cfg` ; `encoders.get_encoder` ; `service.compute_tokens` → `encoders/base.stock_id` ; `service.store_for` → `EmbeddingStore` ; `inputs/dataset.embedded_training_set` → `EmbeddingStore.load` → `fragments`, `read` ; `encoder_windows` ; `encoder.embed_tokens`. Les jetons eux-mêmes sont rangés par `heads/attentive.TokenStore`, pas par ce dossier.
- **`kit <détecteur> qc`** et **`kit <détecteur> onsets`** : `cli.qc_command` et `cli.onsets` → `select_recordings` seulement (la liste des enregistrements à lire) ; rien d'autre de ce dossier.
- **`kit <détecteur> check-grid`** : `cli.check_grid` → `max_hop_without_cut` ; `window_grid` ; `containing_windows`.
- **`kit <détecteur> select --method positive_mining`** : `cli.select` → `annotation/selection.select_candidates` → `positive_mining_candidates` → `service.similarity_search` → `store_for` ; `inputs/dataset.embedded_training_set` ; `search` → `l2_normalize` ; `EmbeddingStore.fragments`, `read` ; `gated_mask` ; `_top_k`. `--method negative_mining` : `selection.negative_mining_candidates` → `search`. Le poste d'annotation passe par la même `select_candidates` (`annotation/app.py`).
- **Tout ce qui entraîne, note ou évalue une tête** lit le stock sans passer par `embed.py` : `service.store_for` → `EmbeddingStore`, puis `load` (`inputs/dataset.embedded_training_set`, `service.evaluate_frozen`), `fragments` + `read` (`service.score_and_decide`, `combination/stacking.store_rows`, `heads/regularization/`), `sample` (`service.run_clustering`, `service.run_pca_curve`, `annotation/selection.py`).
- **`kit <détecteur> anuraset campaign`** et **`anuraset/encodage/encoder.py`** : `select_recordings(con, exclude_flags=())` (aucun drapeau n'écarte un enregistrement d'AnuraSet) ; `encoders.get_encoder` ; `embed_recordings`, sans contrôle audio ni portes.
- **`kit <détecteur> throughput`** : `evaluation/throughput.measure_by_name` → `encoders.get_encoder` ; `overlap_from_cfg`. Aucun enregistrement n'est lu.
- **Tableau de bord** : `documentation/tableau-de-bord/construire.encodage` → `select_recordings` (le nombre d'enregistrements encodables), et relit les `totals` écrits par `register_encoder`.

## `embed.py` : l'encodage

Passe les enregistrements dans un encodeur et range le résultat. Lit : la table `recordings`, les fichiers audio (sous `paths.raw`, puis sur les disques branchés), la table `onsets` si des portes sont actives, la table `models`. Écrit : le stock Parquet sous `paths.embeddings/<stock>/` ; les tables `windows` (une ligne par fenêtre, `INSERT OR IGNORE`), `models` (une ligne par stock, sorte `encoder`), `scores` (seulement les logits de classes d'un encodeur qui en garde) ; `recordings.qc_flags` quand le contrôle audio se fait au passage. N'écrit jamais sur les disques des enregistrements. Utilisé par `kit <détecteur> embed`, `kit <détecteur> anuraset campaign` et `anuraset/encodage/encoder.py`. Tests : [`tests/embedding/test_embed.py`](../../tests/embedding/test_embed.py), [`tests/embedding/test_embed_identity.py`](../../tests/embedding/test_embed_identity.py), [`tests/embedding/test_upstream.py`](../../tests/embedding/test_upstream.py).
- Lot 11a de l'audit de portabilité (21/12/2026) : `ahead_for(recordings, ahead)` borne la lecture d'avance à `AHEAD_BUDGET` (3 Gio, 16 octets par échantillon du plus long enregistrement ; B9 : 0 pour des fichiers d'1 h à 96 kHz, 2 pour Blanci, 1 pour Kwata) ; une `MemoryError` à la lecture ou à la découpe est comptée (`EmbedReport.memory`, exemples) et fait sortir `kit … embed` en code 1, au lieu d'« illisible ». `missing_logits(con, encoder, stock)` (S112) compte les enregistrements du stock sans le logit d'une classe de `logit_classes` ajoutée depuis leur encodage (`EmbedReport.logits_missing`, dit par `embed`) ; `logit_classes` est rangé dans `params_json`. `stock_identity` range `weights_revision` (S111, révision des poids de Hugging Face, lue aussi sous un passe-bas ou une transformation en amont) ; le refus de `check_stock_identity` conseille un autre nom d'entrée, que l'encodeur porte depuis B8.

#### `select_recordings(con, dataset=None, site=None, peak_hours=None, utc_offset_h=None, exclude_flags=EXCLUDING_FLAGS)` — [embed.py:124](embed.py#L124)

- Quand : pour dresser la liste des enregistrements d'une commande qui lit l'audio ou tire des candidats : [`cli.embed`](../cli.py#L1162), [`cli.qc_command`](../cli.py#L710), [`cli.onsets`](../cli.py#L2326), [`cli.anuraset_campaign`](../cli.py#L3401), `annotation/selection.phenology_candidates`, `annotation/workbench.random_candidates` et `recording_candidates`, `anuraset/encodage/encoder.py`, `documentation/tableau-de-bord/construire.encodage` ; et dans 23 fonctions de tests.
- Reçoit : la connexion et des filtres facultatifs. Renvoie : un tableau pandas, une ligne par enregistrement retenu, toutes les colonnes de `recordings`, trié par chemin.
- Fait : 1. lit toute la table `recordings` ; 2. garde le jeu demandé (égalité stricte) et le site demandé (sans tenir compte de la casse) ; 3. avec `peak_hours` qui ne couvrent pas toute la journée (`whole_day`), garde les enregistrements dont l'heure locale (`start_utc` + `utc_offset_h`) tombe dans une des plages `[début, fin[` ; avec `[[0, 24]]` (défaut de `config/default.yaml`), aucun filtre : les enregistrements sans heure (clips d'un jeu public) sont gardés (audit de portabilité, B12 ; avant, ils ne passaient jamais) ; 4. retire ceux qu'un des drapeaux `exclude_flags` écarte (`is_excluded`, qui laisse passer un enregistrement marqué `keep`), sauf ceux où A. blanci a été entendu (`positive_recordings`).
- Détails : `cli.embed` passe `recorder.filename_utc_offset_h` (−3, la Guyane) et, avec `--peak-hours`, `peak_hours_local` (7–9 h et 15–17 h pour Blanci, dans `detecteurs/Blanci/detecteur.yaml` ; toute la journée dans `config/default.yaml`). Depuis le 02/12/2026, `utc_offset_h` n'a plus de défaut (−3) : `ValueError` avec `peak_hours` sans lui ; `cli.embed` et `cli.qc_command` passent `exclude_flags=inputs/qc.excluding_flags(cfg)` (les drapeaux de `qc.exclude` du détecteur, les mêmes qu'avant pour Blanci). `cli.qc_command` en retire `muffled`, pour relire les enregistrements déjà jugés étouffés. `exclude_flags=()` ne retire rien (AnuraSet). Les commandes, le poste, la chaîne et le tableau de bord (`kit/tableau/`) passent `qc.excluding_flags(cfg)` (sans `muffled` pour le contrôle audio, `()` pour AnuraSet) ; seuls `scripts/encodage/file_pistes.py` et `scripts/encodage/manifeste_corpus.py` gardent le défaut `EXCLUDING_FLAGS`.
- Pourquoi (docstring) : un enregistrement signalé n'est jamais encodé, il ne peut donc devenir ni candidat d'une file de vérification, ni score ; le fichier, lui, n'est pas touché.
- Lot 4 de l'audit de portabilité (20/12/2026) : plages lues par `core.heures.in_hours` (une plage `[19, 5]` passe minuit, bornes décimales) ; `dataset_offsets` (`recorder.dataset_utc_offset_h`, passé par `workbench.random_candidates`, `recording_candidates` et `cli.embed`) donne le décalage du site des jeux d'un autre fuseau.

#### `whole_day(peak_hours)`, `undated_count(con, sites=None)` — [embed.py:167](embed.py#L167), [embed.py:167](embed.py#L167)

- `whole_day` : vrai si les plages, triées, couvrent 0–24 h sans trou (`[[0, 24]]`, `[[0, 12], [12, 24]]`) ; alors `select_recordings` ne filtre pas sur l'heure.
- `undated_count` : nombre d'enregistrements sans `start_utc` (des sites donnés). `kit <détecteur> candidates --random` le dit quand de vraies heures de pic les écartent du tirage.
- Pourquoi (audit de portabilité, B12) : les jeux publics de Gunshot, Rain et Kwata sont des clips sans heure ; le filtre `[[0, 24]]` les écartait tous (comparaison d'une heure absente), sans le dire.
- Lot 4 de l'audit de portabilité (20/12/2026) : `whole_day` vient de `core.heures` (ré-exportée ici) et accepte une plage qui passe minuit.

#### `embed_recordings(con, encoder, recordings, raw_root, store_root, overlap=0.5, flush_every=50, progress_every=100, channel="mean", qc_thresholds=None, gates=None, ahead=2, resample="recording", renamed=None, rules=None, channel_thresholds=None, logits_only=False)` — [embed.py:432](embed.py#L432)

- Quand : c'est le cœur de `kit <détecteur> embed` ([`cli.embed`](../cli.py#L1162)) ; aussi [`cli.anuraset_campaign`](../cli.py#L3401) et `anuraset/encodage/encoder.py` ; 32 fonctions de tests.
- Reçoit : la connexion, l'encodeur (rendu par `get_encoder`), le tableau de `select_recordings`, `paths.raw`, `paths.embeddings`, le chevauchement, le canal (`audio.channel`), les seuils du contrôle audio (`cfg["qc"]`, ou `None` pour ne pas contrôler), les portes du traitement du signal en amont, le mode de rééchantillonnage (`encoders.resample`), la table des dossiers renommés (`audio.renamed`), les règles de piste (`audio.channel_rules`), les seuils qui choisissent la piste (`channel_thresholds` : `cfg["qc"]`, donnés par `cli.embed` même sans contrôle pendant l'encodage, F62 et S66 ; à défaut `qc_thresholds`, puis `channels.DEFAULT_QC`). Renvoie : un `EmbedReport`.
- Fait, avant la boucle : 1. calcule le nom du stock : `stock_id(encoder, overlap)`, suivi de `+<étiquette des portes>` si des portes sont actives (sinon `gates` est mis à `None`) ; 2. refuse de continuer si ce stock existe déjà avec d'autres réglages (`check_stock_identity`), ou s'il contient des enregistrements encodés sur une autre piste que celle de la règle (`channels.check_stock_channels`, qui range au passage la piste des enregistrements encodés avant la table `stock_channels`) ; 3. range l'identité du stock dans `models` tout de suite (`_register_identity`) ; 4. prépare la recherche des fichiers (`core/locate.RecordingFinder` : `raw_root`, puis les disques branchés, listés une fois).
- Fait, pour chaque groupe (jeu, site, mois) : 5. fond dans le fichier de la partition les morceaux laissés par un passage interrompu (`consolidate`) et lit les `recording_id` déjà présents ; ceux-là sont sautés (`skipped`) ; 6. lit les autres en avance dans un fil à part (`core.ahead`, `prepare` ci-dessous) ; 7. un fichier illisible ou introuvable compte dans `errors` (introuvable, absent de tous les disques : aussi dans `not_found`) et n'arrête pas le passage, sauf si le dernier disque qui a donné un fichier n'existe plus : `RuntimeError` « n'est plus accessible ; relancer » ; 8. si le contrôle audio a été fait au passage, range ses drapeaux (`merge_audio_flags`) et saute l'enregistrement s'il est écarté et sans positif (`qc_excluded`) ; 9. avec des portes, calcule leurs valeurs par fenêtre pour chaque cible du détecteur, selon ses réglages du signal (`Upstream.signals` ; débuts de notes de la cible relus de la table `onsets` s'ils ont été calculés sur la piste lue, S60, reprise du lot 5 ; sinon recalculés sans être rangés), et marque les fenêtres arrêtées : le stock est commun aux cibles, une fenêtre passe dès qu'elle passe pour l'une d'elles ; 10. appelle `encoder.embed` sur les seules fenêtres qui passent ; une fenêtre arrêtée garde un embedding nul ; 11. écrit les fenêtres dans `windows`, les logits éventuels dans `scores` (`_store_logits`), la piste lue dans `stock_channels`, et valide tout de suite ; 12. garde les lignes en mémoire et les écrit dans un morceau du stock tous les `flush_every` enregistrements (`_flush`) ; 13. en fin de groupe, écrit le reste et fond les morceaux (`consolidate`).
- Fait, à la fin : si des fichiers sont introuvables et qu'aucun n'a été trouvé, `_check_audio_there` (ci-dessous) ; 14. si un contrôle audio a eu lieu, `apply_audio_flags` rejuge le son étouffé par suites sur toute la base ; 15. `register_encoder` range le débit et le cumul.
- Détails qui ne se voient pas : `encode_s` ne compte que le temps passé dans `encoder.embed` (c'est lui qui donne les fenêtres par seconde), `wall_s` tout le passage. La reprise est guidée par le stock, pas par la base : un enregistrement est « fait » s'il a une ligne dans le fichier de sa partition. Le compteur de `flush_every` est celui du passage entier, pas de la partition. La durée de fenêtre est arrondie au centième avant le calcul du pas.
- Contrôles au choix (02/12/2026) : le contrôle au passage lit dans `qc_thresholds` (section `qc`) les contrôles calculés (`qc.checks` : sans `silent`, pas de drapeau `silent`), les drapeaux qui écartent (`qc.exclude`, `inputs/qc.excluding_flags`) et la coupure du rapport « étouffé » (`qc.muffled_hf_hz`). Pour Blanci, les mêmes qu'avant.
- À savoir : un enregistrement déjà contrôlé (ses drapeaux ont une clé `indices`) n'est pas rejugé ici ; s'il est écarté, c'est `select_recordings` qui l'a retiré avant. Pendant l'encodage, seul `silent` peut écarter un enregistrement fraîchement contrôlé : le candidat `muffled_0` est retiré des drapeaux rangés, le son étouffé se juge sur deux pistes et par suites dans `kit <détecteur> qc` (docstring, DECISIONS n° 194 et 203).
- Pourquoi : la validation après chaque enregistrement ne garde le verrou d'écriture que le temps des insertions, pour que le poste d'annotation puisse écrire pendant un encodage (commentaire) ; l'identité est rangée avant le premier lot pour qu'un premier passage interrompu ne laisse pas un stock sans identité, qu'une reprise avec d'autres réglages compléterait sans refus (commentaire, DECISIONS n° 143) ; les débuts de notes ne se calculent plus ici (DECISIONS n° 178).
- `find(rec)`, fonction interne : `core/locate.RecordingFinder` avec la f_e et la durée de l'enregistrement, et le compte `outside_raw` du rapport. Pourquoi pas `core.locate.locate` : elle reparcourt les disques à chaque fichier absent, ce qui arrête l'encodage quand un disque n'est pas branché.
- `_check_audio_there(con, finder, encoded, lost)` ([embed.py:852](embed.py#L852)) : aucun fichier trouvé pendant le passage. Recherche `AUDIO_PROBES` (5) enregistrements déjà encodés, répartis dans le stock, sous `paths.raw` puis sur les autres disques. Aucun trouvé (ou stock vide) : `RuntimeError` « disque branché ? », qui dit si `paths.raw` est inaccessible. Un seul trouvé : ce sont des fichiers effacés ou abîmés, le passage finit normalement, même si `paths.raw` est absent et que l'audio est lu sur un autre disque (lettre de lecteur changée, copie). Pourquoi (audit du 25/12/2026, commandes-1) : disque débranché, tout était compté illisible, code 0, et la chaîne scorait un stock partiel ; à l'inverse, un fichier effacé ou abîmé revient seul à chaque reprise et ne doit pas empêcher de scorer. Limites : hors de `paths.raw`, un fichier abîmé ne peut pas être comparé à l'inventaire (`same_audio`), il compte donc dans `not_found` ; un corpus réparti sur deux disques dont l'un est débranché n'arrête pas le passage si un enregistrement déjà encodé est trouvé sur l'autre (`not_found` compte ce qui manque).
- `prepare(rec)` ([embed.py:590](embed.py#L590)), fonction interne, tourne dans le fil de lecture : lit le fichier sur le canal de `channels.recording_channel` (règle du micro, piste écoutée, puis repli), gardé dans `_Audio.channel` ; une piste que le fichier n'a pas (`recordings.channels`, ou `core/audio.MissingTrack` à la lecture : parc mixte, S67) rend un `_Audio` marqué `missing`, compté `missing_track` et non illisible ; une erreur de lecture rend un `_Audio` marqué `failed`, et `absent` si le fichier n'est sur aucun disque ; le contrôle au passage ne se fait que si la piste lue est la 0 (ou le fichier mono : S68, les indices rangés sont ceux de la piste 0) ; une piste 0 muette y laisse `silent` (reprise du lot 5) : l'enregistrement est écarté, pas encodé sur sa piste morte, jusqu'à ce que `kit … qc` ait mesuré ses autres pistes, après quoi le repli le lit sur la piste 1 (avant la reprise : `silent` retiré, piste 0 muette encodée) ; si le contrôle reste à faire, calcule `qc_flags(qc_indices(...))` sur la piste lue ; si l'enregistrement sera écarté, s'arrête là ; sinon calcule la grille (`window_grid`) et les fenêtres prêtes pour l'encodeur (`encoder_windows`). Elle ne touche ni à la base ni à l'encodeur.
- `_Audio` ([embed.py:180](embed.py#L180)) : ce que `prepare` rend : signal, fréquence, `failed`, drapeaux audio, grille, fenêtres découpées et leur fréquence, piste lue.
- `_flush(store, con, metas, embs, dataset, site, month)` ([embed.py:301](embed.py#L301)) : écrit le tampon dans un morceau de sa partition (`EmbeddingStore.append`), valide la base, vide le tampon ; sans effet si le tampon est vide.
- `_store_logits(con, encoder, encoder_id, window_ids)` ([embed.py:319](embed.py#L319)) : si l'encodeur a une méthode `pop_logits` et garde des classes (`logit_classes` : `birdnet_v3` dans la configuration par défaut), range un score par (fenêtre, classe) sous le modèle `<stock>:logit:<classe>`, en `INSERT OR REPLACE` ; sans effet sinon, ou si le nombre de lignes ne correspond pas à celui des fenêtres.
- Lot 7 de l'audit de portabilité (20/12/2026) (B37) : un fichier dont la f_e rend impossible le passe-bande en amont (`Upstream.beyond`) est écarté, compté dans `EmbedReport.beyond_band` avec des exemples (`beyond_examples`), et n'est pas rangé : chaque reprise le compte, sans rouvrir le fichier quand la base donne sa f_e (22/12/2026 ; avant, il était décodé en entier à chaque fois) (avant le lot : ValueError « bande impossible », l'encodage s'arrêtait et chaque reprise retombait sur le même fichier). `kit … embed` le dit.
- Lot 8 de l'audit de portabilité (21/12/2026) (S71) : compte les enregistrements sans jeu ou sans site (`EmbedReport.no_site`, cinq exemples dans `no_site_examples`), que le groupement par (jeu, site, mois) écarte ; `kit … embed` les dit avec la commande pour les réinventorier. Les positifs qui protègent d'un drapeau écartant sont ceux écoutés ici (`qc.positive_recordings(heard_only=True)`, S78).
- Lot 12b de l'audit de portabilité (21/12/2026) : avant tout encodage, `check_partitions` refuse un jeu ou un site qui ne peut pas nommer un dossier (`ingest.folder_name_problem`, B32) et, sous Windows sans `LongPathsEnabled` (`long_paths_enabled`), un morceau de partition de plus de 259 caractères (B33) : `PartitionPathError`. Le corps (`_embed`) tourne sous le verrou du stock (`store.stock_lock`, S96 : `StockBusy` si un processus vivant le tient, repris s'il est mort). `store.placed_recordings` : un enregistrement déjà rangé dans une autre partition (mois ou site changé par un réinventaire) n'est pas réencodé, compté `elsewhere` (S92). `find` essaie toujours `paths.raw` d'abord ; une copie ailleurs n'est prise que si sa f_e et sa durée sont celles de l'inventaire (`core/locate.same_audio`), comptée `outside_raw` (S95). `select_recordings` compare jeu et site en Unicode NFC (S106).
- Restes du lot 11a de l'audit de portabilité (22/12/2026), B9 : un enregistrement dont la durée × f_e de l'inventaire dépasse `LONG_BYTES` (3 Gio à 16 octets par échantillon : 70 min à 48 kHz) est lu, rééchantillonné et encodé par tranches de `SLICE_SAMPLES` échantillons au plus (`sliced_windows`, ≈ 0,5 Gio), mêmes fenêtres et mêmes valeurs que la lecture entière ; ses indices de contrôle audio viennent de `qc.stream_indices`. Avec des portes actives (débuts de notes de tout l'enregistrement), lecture entière comme avant. Aucun fichier de Blanci (au plus 0,6 Gio), Gunshot, Rain ou Kwata (1,3 Gio) n'est concerné. Une lecture qui casse au milieu : compté illisible, rien n'est rangé.
- Restes du lot 11a de l'audit de portabilité (22/12/2026), S112 : `logits_only=True` (`kit … embed --logits-only`) passe dans l'encodeur les seuls enregistrements du stock sans le logit d'une classe de `logit_classes` (`without_logits`) et ne range que ces logits ; ni le stock, ni `stock_channels`, ni le débit mesuré ne changent ; `logit_classes` est ajouté aux paramètres du stock. Sans `logit_classes` : `ValueError`.

#### `EmbedReport` — [embed.py:72](embed.py#L72)

- Le compte rendu d'un passage : nom du stock (`encoder_id`), enregistrements encodés, sautés (déjà faits), fenêtres, secondes d'audio, secondes dans l'encodeur, fichiers non lus (`errors`, dont `not_found` introuvables), enregistrements sans la piste à lire (`missing_track` et jusqu'à cinq `missing_examples`, S67 : `cli.embed` sort alors en code 1), contrôles audio faits et écartés, fenêtres arrêtées par les portes, durée réelle.
- Deux valeurs calculées : `windows_per_s` (fenêtres ÷ temps dans l'encodeur) et `realtime_factor` (secondes d'audio ÷ temps dans l'encodeur), toutes deux `nan` si rien n'a été encodé. `cli.embed` les affiche ; `register_encoder` les range dans `models`.

#### `encoder_windows(encoder, wav, sr, windows, mode)` — [embed.py:291](embed.py#L291)

- Quand : pour découper un enregistrement en fenêtres à donner à l'encodeur : `prepare` et `embed_recordings`, et [`service.compute_tokens`](../service.py#L2983), qui relit le mode rangé avec le stock.
- Reçoit : l'encodeur, le signal, sa fréquence, la grille, le mode. Renvoie : `(tableau de fenêtres, fréquence de ces fenêtres)`.
- Fait : en mode `recording`, si la fréquence du fichier n'est pas celle de l'encodeur, rééchantillonne l'enregistrement entier puis découpe ; sinon découpe à la fréquence d'origine (l'encodeur rééchantillonnera chaque fenêtre, voir `BaseEncoder._prepare`).

#### `resample_mode(encoder, mode="recording")` — [embed.py:280](embed.py#L280)

- Quand : une fois au début de `embed_recordings`, seul appelant.
- Reçoit : l'encodeur et la valeur de `encoders.resample`. Renvoie : `"recording"` ou `"window"` ; une autre valeur lève `ValueError`.
- Fait : un encodeur enveloppé (il a un attribut `inner` : passe-bas, transformations en amont) reste toujours à `"window"`, quel que soit le réglage.
- Pourquoi (docstring, DECISIONS n° 176) : en mode `recording`, chaque seconde n'est convertie qu'une fois et le filtre voit le vrai son de part et d'autre de chaque fenêtre ; un encodeur enveloppé transforme le son à sa fréquence d'origine, il faut donc lui donner des fenêtres non rééchantillonnées. `RESAMPLE_MODES` ([embed.py:207](embed.py#L207)) liste les deux valeurs admises.

#### `stock_identity(encoder, channel, resample="window", gates=None, rules=None)` — [embed.py:901](embed.py#L901)

- Quand : au début de `embed_recordings` (pour le contrôle) et dans `register_encoder` (pour le rangement).
- Renvoie : un dictionnaire des réglages qui ne sont pas dans le nom du stock mais qui changent les embeddings : `channel`, `muffled_0_channel` (toujours 1), `channel_rules` (les règles de piste, sous la forme de `channels.channel_rules`), `resample`, `window_s`, `lowpass_hz` (coupure du passe-bas, 0 sans passe-bas), `openvino_precision` (`f32` sans OpenVINO) ; et, s'ils existent : `model` (modèle chargé par bacpipe ou avex), `checkpoint`, `weights_revision` (révision de Hugging Face, ou empreinte du graphe d'un paquet ONNX), `transforms` (transformations en amont, avec tous leurs réglages), `gate_signal` (la section `signal` de la configuration, si des portes sont actives).
- Audit du 25/12/2026 (encodage-1, 2 et 6) : `lowpass_hz` et `openvino_precision` sont toujours rangés, pour que retirer ou ajouter le réglage se voie comme le changer ; avant, un stock `f16` se complétait en `f32` une fois le réglage `openvino` retiré, et une entrée `birdmae_lp8k` passée à 4 kHz complétait l'ancien stock. Modèle, checkpoint, coupure et précision sont lus à travers toutes les enveloppes (`_attr`).
- Détail : le dictionnaire passe par un aller-retour JSON pour ressembler à ce qui sera relu de la base (listes au lieu de tuples) ; sans cela la comparaison de `check_stock_identity` échouerait à tort.

#### `check_stock_identity(con, eid, identity)` — [embed.py:958](embed.py#L958)

- Quand : au début de `embed_recordings`, avant toute lecture d'audio.
- Fait : relit `params_json` du stock dans `models`. Stock inconnu : rien. Sinon, pour chaque clé de l'identité du passage en cours, compare à la valeur rangée ; une différence lève `ValueError` (« les embeddings ne se comparent pas ; reprendre avec le même réglage, ou encoder sous un autre nom »).
- Détails : une clé absente de la base prend la valeur de `LEGACY_IDENTITY` ([embed.py:888](embed.py#L888)) : `resample` = `window`, `openvino_precision` = `f32` (les stocks rangés avant que ces réglages n'existent) ; une clé absente de la base et de `LEGACY_IDENTITY` n'est pas comparée : un stock d'avant une clé nouvelle se reprend, et la range en fin de passage. Un `checkpoint` rangé et absent du passage est refusé (`REFUSED_IF_ABSENT`) ; `weights_revision` non : absente, elle est inconnue, pas différente, et `register_encoder` garde alors la valeur rangée, comme pour `model` (`KEPT_IF_ABSENT` ([embed.py:898](embed.py#L898))) : un passage suivant avec une autre révision reste refusé. Les réglages de piste (`PER_RECORDING_KEYS` ([embed.py:892](embed.py#L892)) : `channel`, `muffled_0_channel`, `channel_rules`) ne sont pas comparés ici : un canal ou une règle changés ne comptent que pour les enregistrements qu'ils touchent, et c'est `channels.check_stock_channels` qui les juge un par un. `channel` y est depuis l'audit du 25/12/2026 (encodage-3) : avant, `kit … pistes --apply` retirait les enregistrements, puis `embed` refusait encore de les réencoder.
- Pourquoi (DECISIONS n° 143) : reprendre `embed` avec un autre checkpoint ou d'autres transformations ajoutait au même stock des embeddings qui ne se comparent pas. Cette décision visait aussi un autre canal : il est refusé désormais par `channels.check_stock_channels`, et seulement si un enregistrement déjà encodé change de piste. Un stock de fichiers mono se complète donc sans refus après un changement de `audio.channel`.

#### `register_encoder(con, encoder, hop_s, report, channel="mean", gates=None, resample="window", rules=None)` — [embed.py:1056](embed.py#L1056)

- Quand : à la fin de `embed_recordings`, seul appelant.
- Écrit : la ligne du stock dans `models` (sorte `encoder`), puis valide. `params_json` contient les paramètres fixes (`_static_params`), `last_run` (le compte rendu du passage, avec `windows_per_s` et `realtime_factor`) et `totals`.
- Détail : si la ligne existe (c'est toujours le cas, `_register_identity` l'a créée), seul `params_json` est remplacé ; le nom, la version et la date de création restent ceux du premier passage. Cette fonction écrit dans `models` avec sa propre requête, sans passer par `core/db.register_model`.
- `_static_params(encoder, hop_s, identity, gates)` ([embed.py:984](embed.py#L984)) : `sample_rate`, `window_s`, `hop_s`, `overlap` (4 décimales), l'identité, `dim`, `has_tokens`, et `gates` (`thresholds` et `combine`, ou `None`). Ce sont ces valeurs que `core/db.encoder_params` rend aux autres étapes.
- `_register_identity(con, encoder, hop_s, identity, gates, eid)` ([embed.py:1002](embed.py#L1002)) : crée la ligne du stock avec les paramètres fixes si elle n'existe pas (`ON CONFLICT DO NOTHING`).
- `_add_totals(con, report)` ([embed.py:1043](embed.py#L1043)) : ajoute ce passage au cumul déjà rangé : durée réelle, enregistrements, fenêtres, nombre de passages. Pourquoi (docstring) : `last_run` ne garde que le dernier passage, et un encodage du corpus se fait en plusieurs ; le cumul donne le temps d'encodage affiché par le tableau de bord.

#### `month_of(start_utc)` — [embed.py:175](embed.py#L175)

- Quand : pour ranger un enregistrement dans sa partition : `embed_recordings`, et `exploration/explore.recording_embeddings`, qui retrouve ainsi le fichier d'un enregistrement.
- Reçoit : l'heure UTC en texte. Renvoie : `AAAAMM` (les 7 premiers caractères sans le tiret), ou `unknown` si l'heure manque.

## `channels.py` : la piste lue

La piste par défaut est `audio.channel` (0 : le micro réglé à 6 dB). Une règle de `audio.channel_rules` la change pour un micro (et, s'ils sont dits, un jeu, un site, une période) ; puis le repli du son étouffé prend l'autre piste si celle-ci est étouffée et pas l'autre (DECISIONS n° 203). Chaque stock range la piste lue de chaque enregistrement (table `stock_channels`, migration 6 de `core/db.py`) ; `embed` refuse un stock qui contient des enregistrements encodés sur une autre piste que celle de la règle, et `kit <détecteur> pistes` les retire.

#### `channel_rules(raw)` — [channels.py:71](channels.py#L71)

- Quand : au début de `embed_recordings`, dans `stock_identity`, dans `cli.pistes` et `file_pistes.py`.
- Reçoit : la liste `audio.channel_rules` (ou `None`). Renvoie : les règles sous une forme fixe : `mic_id` en liste triée, `dataset` et `site` en texte, `from` et `to` en UTC au format de `start_utc` (`_utc` ([channels.py:63](channels.py#L63)) : une heure sans fuseau est lue en UTC), `reason` retirée. Une clé inconnue, une piste qui n'est pas un entier ≥ 0 (`is_track` ; toute piste passe depuis le lot 5 de l'audit de portabilité, B29 : la piste 3 d'un enregistreur à 4 pistes ; celle qu'un fichier n'a pas est refusée à l'encodage, « piste absente »), un `from` qui ne précède pas `to` lèvent `ValueError`.
- Pourquoi : c'est cette forme qui entre dans l'identité du stock ; la fonction est idempotente (une règle relue de la base garde sa forme), et un commentaire changé (`reason`) ne change pas l'identité.

#### `matching_rule(rec, rules)` — [channels.py:112](channels.py#L112)

- Renvoie : le rang de la première règle qui s'applique à l'enregistrement, `None` sinon. Une règle s'applique si `mic_id` est dans sa liste, si `dataset` et `site` (quand la règle les dit) sont ceux de l'enregistrement, et si le début est dans [`from`, `to`[ ; un enregistrement sans date n'est pas touché par une règle datée.
- `rule_channel(rec, rules, default)` ([channels.py:132](channels.py#L132)) : la piste de cette règle, ou `default`.
- Lot 12b de l'audit de portabilité (21/12/2026) (S106) : micro, jeu et site comparés en Unicode NFC (dossier créé sous macOS en NFD) ; la règle rangée dans l'identité du stock ne change pas.

#### `recording_channel(flags, channel, rec=None, rules=None, fallback=True, thresholds=None, listened=None)` — [channels.py:180](channels.py#L180)

- Quand : dans `prepare` (`embed_recordings`), pour chaque enregistrement ; via `expected_channels` et `legacy_channels`, donc `recording_tracks` pour toute relecture d'audio. C'est la seule fonction qui décide de la piste d'un enregistrement (lot 5 de l'audit de portabilité).
- Renvoie : si la règle qui s'applique porte `broken: true` (piste cassée que les filtres ne voient pas : un micro sourd plusieurs semaines, écouté le 20/11/2026), la piste de la règle, même pour un enregistrement annoté. Sinon la piste réglée (celle de la règle, sinon `channel`) : réglée sur « mean », la moyenne de toutes les pistes, toujours (ni la piste écoutée ni le repli ne la changent : S61, S58). Pour un enregistrement annoté (`listened`, `annotation_channels`), la piste écoutée, quelle qu'elle soit (0, 1, 2… : S63), même cassée : le label n'est vrai que pour ce qu'on a entendu (règle du 20/11/2026). Sinon la piste réglée, puis, avec `fallback` et seulement si elle est elle-même cassée (S58 : une piste 2 saine est lue telle quelle, quoi qu'il arrive à la 0), une autre piste si celle-ci est étouffée (`muffled_<k>`) et que l'autre est **lue et saine** (indices rangés, non retenue étouffée, pas muette, `hf_ratio` au-dessus du seuil `muffled_hf_ratio` : une piste sous le seuil sans épisode est douteuse ; `thresholds` = `qc` de la configuration, `DEFAULT_QC` à défaut) : piste 0 étouffée, piste 1 lue (`indices_1`) et saine → `MUFFLED_0_CHANNEL` ([channels.py:46](channels.py#L46)), c'est-à-dire 1 ; piste 1 choisie, étouffée, piste 0 lue et saine → 0 ; au-delà de deux pistes, la première saine dans l'ordre du fichier (`_sound_track`, reste du lot 5 du 22/12/2026 : avant, le repli ne jouait qu'entre 0 et 1, et un 4 pistes aux pistes 0 et 1 mortes, gardé pour sa piste 2, s'encodait sur la 0, muette). Une piste réglée muette (sous `silent_dbfs`, S64) passe à une autre (la saine d'abord) dès que celle-ci est mesurée et pas muette, même étouffée ou douteuse (reprise du lot 5 : une piste morte n'a rien à entendre ; avant, une piste 1 douteuse laissait encoder la piste 0 muette) ; aucune autre mesurée, l'enregistrement reste `silent` et écarté.
- Pourquoi : un enregistrement dont seule la piste lue est étouffée reste dans le corpus et s'encode sur l'autre (n° 203) ; la piste 1 n'est lue que si la piste 0 est candidate, et la carte CUSUM retient aussi des pistes 0 au-dessus du seuil : sans `indices_1`, on ne bascule pas (20/11/2026, 25 enregistrements de CDR étaient comptés « à encoder sur la piste 1 » sans que celle-ci ait été mesurée) ; un micro sourd ou réglé à 18 dB sur la piste 0 (21 points de Patawa Est et RNRT) se lit sur la piste 1.
- Autour : `is_track` ([channels.py:52](channels.py#L52)) dit ce qu'est une piste (entier ≥ 0) ; `track_value` ([channels.py:57](channels.py#L57)) rend une piste rangée (« 2 », « mean ») lisible par `core/audio.load_audio` ; `track_indices` ([channels.py:140](channels.py#L140)) lit les indices rangés d'une piste (`indices`, `indices_<k>`).

#### `channel_key(channel, channels=2)` — [channels.py:239](channels.py#L239)

- Renvoie : la piste telle que rangée dans `stock_channels` : « 0 », « 1 » ou « mean » ; « 0 » pour un fichier mono (`recordings.channels` = 1), qui n'a qu'une piste quel que soit le canal demandé.

#### `expected_channels(recordings, channel, rules, thresholds=None, listened=None)` et `legacy_channels(recordings, stored, channel, thresholds=None)` — [channels.py:276](channels.py#L276), [channels.py:288](channels.py#L288)

- Renvoient : une piste par enregistrement (index : `recording_id`), passée par `channel_key`. `expected_channels` : la piste écoutée d'un enregistrement annoté (`listened`, rendu par `annotation_channels`), sinon celle de la règle d'aujourd'hui, repli compris. `thresholds` : section `qc` de la configuration, pour juger une piste étouffée ou muette (`DEFAULT_QC` à défaut). `legacy_channels` : la piste qu'a lue un enregistrement encodé avant la table `stock_channels`, d'après les réglages rangés avec son stock : son canal, ses règles (aucune avant leur création), le repli du son étouffé seulement si `muffled_0_channel` est rangé (depuis le n° 203).
- Limite : les drapeaux sont ceux d'aujourd'hui ; un `muffled_0` posé après l'encodage d'un enregistrement ancien n'est pas vu. Une fois sa piste rangée (`check_stock_channels`), un drapeau changé se juge contre elle.
- `_channels_of(recordings, channel, rules, fallback)` ([channels.py:249](channels.py#L249)) : le calcul commun.

#### `comment_channel(comment)` — [channels.py:333](channels.py#L333)

- Renvoie : la piste que dit un commentaire d'écoute : 0 ou 1 quand il dit la piste valable (« piste 1 valable », « garder piste 1 », « écouter sur le micro 2 », « annoté via la piste 2 ») ou la piste cassée (« muffled 0 », « seul le micro 1 est étouffé » : l'autre) ; « rule » pour « bascule déjà faite » ; None s'il ne dit rien ou se contredit. Micro n = piste n − 1, tout n ≥ 1, comme les boutons du poste (« micro 3 » : piste 2) ; « piste 0 » et « piste 1 » à la façon de Blanci (piste 1 = la seconde), « piste 2 » ne pouvant être que la seconde ; « piste 3 » et au-delà ignorées (base ambiguë). La piste cassée n'est lue que sur deux pistes.
- Pourquoi : « toujours regarder le commentaire » (Léonard, 20/11/2026) : la piste dite en commentaire passe avant la piste écoutée. S65 de l'audit de portabilité : un annotateur neuf qui écrit « piste 1 » pour le premier micro (comme Raven) serait lu à l'envers ; « piste n » garde la convention de Blanci (17 commentaires de sa base le 20/12), « micro n » est la forme sûre, et `kit … pistes` signale un commentaire qui contredit les intervalles (`listening_warnings`). Vérifié sur les 277 commentaires de la base le 20/11 : 26 enregistrements la disent, aucun faux positif (« micro sain », « deux mâles », « muffled deux pistes » ne disent pas de piste).

#### `listened_channels(con, labels=HEARD_LABELS, thresholds=None)` et `annotation_channels(con, thresholds=None)` — [channels.py:371](channels.py#L371), [channels.py:519](channels.py#L519)

- Renvoie : `listened_channels`, pour chaque enregistrement annoté par extraits (poste, paquet d'écoute), sa piste : d'abord celle que dit le dernier commentaire qui en dit une (`comment_channel` ; « bascule déjà faite » : aucune, la règle et le repli décident) ; sinon la piste écoutée, majorité de ses intervalles de la cible encore valables, toutes pistes confondues (`dataset.current_intervals` ; 0, 1, 2… : S63 ; à égalité, la plus basse), sinon piste du dernier envoi qui la dit ; une piste écoutée cassée (étouffée, une autre lue et saine, comme le repli du n° 203) cède la place à la piste valable. Une piste que le fichier n'a pas (`recordings.channels`) est lue comme inconnue, celle d'un commentaire comprise (« micro 3 valable » sur un stéréo : ignoré, reprise du lot 5 ; avant, piste écoutée 2 et encodage en échec « piste absente »). Colonnes `n_0`, `n_1`, `n_other`, `n_unknown` (intervalles de la cible sur la piste 0, 1, une autre, sans piste), `last`, `comment`, `listened` (« 0 », « 1 », « 2 »… ; vide sans piste connue), `source` (« commentaire », « piste cassée », « intervalles » ou « envoi »), `mixed` (une même cible a des intervalles sûrs sur plusieurs pistes, S70 ; compté cible par cible, un douteux ne compte pas, il est écarté de l'apprentissage), `apart` (sinon, une cible n'a d'intervalles sûrs que hors de la piste de la majorité : deux cibles sur deux pistes), `contradicts` (commentaire contraire à la majorité des intervalles, S65), `comment_beyond` (un commentaire dit une piste que le fichier n'a pas). `annotation_channels` : {recording_id : piste} des pistes connues, aux seuils `thresholds` (`qc` du détecteur, S66), passé à `recording_channel` par `embed_recordings`, `channel_plan` (et donc `kit <détecteur> pistes`), `recording_tracks` et `scripts/encodage/file_pistes.py`. Une règle `broken` (Kaw D) passe encore avant (`recording_channel`).
- Piste d'un intervalle : celle qu'on écoutait en le plaçant (`intervals.channel`, migration 7 du 20/11/2026, rangée par le poste et le paquet d'écoute) ; avant, celle de l'envoi (`spans.conditions.channel_listened`, la piste affichée au clic sur « Valider »). `HEARD_LABELS` : A. blanci, plusieurs, incertain ; faux amis et étiquettes ajoutées ne comptent pas. Les labels par fenêtres (import de Biophonia) ne disent pas de piste.
- Pourquoi : la règle de piste depuis le 20/11/2026 : un enregistrement annoté s'encode sur la piste écoutée ; le reste du corpus sur le micro à 6 dB (piste 0, piste 1 aux points à gain inversé), sur l'autre piste si celle-ci est cassée (sourde, étouffée). Le dernier envoi l'emporte pour les extraits « rien » : réécouter sur l'autre piste y fait passer l'enregistrement. Au 20/11 (tri des files) : 26 enregistrements suivent leur commentaire, 20 passent sur la piste valable parce que la piste écoutée était étouffée, 128 suivent leurs intervalles, 685 leur dernier envoi.
- Limite : une piste par enregistrement, alors qu'on annote des extraits : un enregistrement écouté sur les deux pistes (`mixed`, `apart`) suit la majorité, et ses fenêtres tracées sur l'autre piste restent positives sur la piste encodée (S70 : dit par `listening_warnings`, pas écarté). Juste tant que les pistes d'un enregistreur entendent la même scène : c'est la prémisse du kit, écrite dans `config/default.yaml` et le modèle de `detecteur.yaml`. La piste « écoutée » est la piste affichée ; rien ne dit qu'on a comparé les deux. Une annotation sur l'autre piste d'un enregistrement déjà encodé le rend à retirer (`kit <détecteur> pistes --apply`), et `embed` refuse le stock d'ici là.

#### `listening_warnings(con, thresholds=None, examples=3)` — [channels.py:529](channels.py#L529)

- Quand : `kit <détecteur> pistes` et l'étape `encodage` de la chaîne (`pipeline.step_encodage`), avant tout plan.
- Renvoie : une ligne par problème de piste écoutée, avec le nombre d'enregistrements et quelques identifiants : une même cible tracée sur plusieurs pistes (`mixed`, S70 ; Blanci : 1 enregistrement, 2 quand les douteux comptaient) ; une cible tracée seulement hors de la piste de la majorité (`apart`, S70 : le cas de l'audit, strix sur la piste 0 et otus sur la 1, où aucune cible n'est sur deux pistes ; Blanci : aucun) ; commentaire qui dit une autre piste que la majorité des intervalles (`contradicts`, S65) ; commentaire qui dit une piste que le fichier n'a pas, ignoré (`comment_beyond`, reprise du lot 5).
- Pourquoi : un seul encodage par enregistrement ; ces cas étaient silencieux (`mixed` n'était lu nulle part).

#### `recording_tracks(con, cfg, recording_ids=None, encoder_id=None)` — [channels.py:581](channels.py#L581)

- Quand : toute relecture d'audio hors de l'encodage (S60 de l'audit de portabilité) : `kit … onsets` (`compute_onsets`), la fusion et les portes (`load_onsets`, `service.window_gate_values`), les jetons (`service`, piste rangée du stock), les baselines et les détecteurs sans encodeur (`heads/baselines.with_tracks`), `kit … qc-calibrate`, `kit … clips-export`.
- Renvoie : la piste de chaque enregistrement (index : `recording_id` ; « 0 », « 1 », « 2 »…, « mean ») : celle rangée pour le stock `encoder_id` quand il l'a encodé, sinon celle que lirait `embed` (`expected_channels` : règles, piste écoutée, repli, aux seuils `qc` du détecteur).
- Pourquoi : jetons, débuts de notes, portes, baselines, calibration et extraits relisaient la piste globale `audio.channel` : sur Blanci, 18 % des enregistrements sont encodés sur une autre piste (règle, repli, piste écoutée), et fusion et portes mêlaient deux pistes.

#### `stock_contents(store)` — [channels.py:618](channels.py#L618)

- Renvoie : les enregistrements du stock et leurs fenêtres, partition par partition (morceaux d'un passage interrompu compris) : `recording_id`, `dataset`, `site`, `month`, `windows`. Ne lit que la colonne `recording_id`.

#### `recorded_channels(con, encoder_id)` et `record_channels(con, encoder_id, channels, replace=True)` — [channels.py:634](channels.py#L634), [channels.py:646](channels.py#L646)

- Lisent et écrivent la table `stock_channels`. `recorded_channels` rend une série vide si la table n'existe pas (base ouverte en lecture seule d'avant la migration 6, comme dans `file_pistes.py`). `replace=False` garde une piste déjà rangée.

#### `channel_plan(con, store, channel, rules, contents=None, thresholds=None, listened=None)` — [channels.py:665](channels.py#L665)

- Quand : dans `check_stock_channels`, `cli.pistes` et `file_pistes.py`.
- Renvoie : une ligne par (enregistrement, partition) du stock : `encoded` (la piste rangée, sinon `legacy_channels`), `expected` (`expected_channels`, avec la piste écoutée lue aux seuils `thresholds` quand `listened` n'est pas donné, comme `embed` : S66, reprise du lot 5 ; avant, aux seuils par défaut, `kit … pistes` et `pipeline.stale_tracks` contredisaient `embed` sur un seuil d'étouffement recalibré et la chaîne échouait en boucle), `recorded`, `stale` (les deux diffèrent), avec le micro, la date et les fenêtres. Un enregistrement du stock absent de `recordings` est laissé de côté.
- `_stored_identity(con, encoder_id)` ([channels.py:658](channels.py#L658)) : `params_json` du stock, `{}` s'il n'est pas rangé.

#### `check_stock_channels(con, store, channel, rules, command="kit <détecteur> pistes", thresholds=None, listened=None)` — [channels.py:708](channels.py#L708)

- Quand : au début de `embed_recordings`, après `check_stock_identity`.
- Fait : `ValueError` si le plan a des lignes `stale` (le message dit combien, de quelle piste à quelle piste, combien de fenêtres, et la commande à lancer) ; sinon range la piste des enregistrements encodés avant la table (`record_channels`, sans remplacer). Rend le plan.
- `thresholds` (section `qc`) et `listened` (piste écoutée de chaque enregistrement annoté, lue dans la base s'il n'est pas donné) vont à `channel_plan`, donc à `expected_channels` : `embed_recordings` passe les siens, pour juger le stock comme il choisit la piste.
- Pourquoi : la reprise saute un enregistrement déjà présent dans le stock ; sans ce refus, un stock garderait des embeddings d'une piste et en recevrait de l'autre.

#### `drop_recordings(con, store, plan, keep=None)` — [channels.py:821](channels.py#L821)

- Quand : `kit <détecteur> pistes --apply`, sur les lignes `stale` du plan, avec `keep = archive_store(...)`.
- Fait : avec `keep`, ajoute le plan à `retrait.csv` dans le stock mis de côté (piste encodée et piste de la règle de chaque enregistrement ; un enregistrement retiré deux fois n'y est qu'une fois) ; pour chaque partition, `drop_from_partition` ; puis efface la piste rangée de ces enregistrements dans `stock_channels`. Rend, par partition, les enregistrements et fenêtres retirés.
- Ce qui n'est pas touché : la table `windows`. Ses lignes ne dépendent pas de la piste, servent aux autres stocks de même grille et portent les labels ; la reprise de `embed` les réinsère à l'identique (`INSERT OR IGNORE`). Les scores déjà calculés sur ces fenêtres (table `scores`) ne sont pas touchés non plus.
- `drop_from_partition(store, dataset, site, month, recording_ids, keep=None)` ([channels.py:752](channels.py#L752)) : fond d'abord les morceaux (`consolidate`), recopie la partition groupe de lignes par groupe de lignes sans les fenêtres retirées dans un fichier temporaire ; avec `keep`, les fenêtres retirées sont écrites en même temps dans un morceau de la même partition du stock mis de côté, fondu (`consolidate`) avant que la partition d'origine ne soit remplacée d'un coup. Interrompu, le retrait laisse la partition entière ; refait, il ne double rien (la dernière écriture d'une fenêtre l'emporte). Une partition vidée est supprimée. Rend le nombre de fenêtres retirées.
- `archive_store(store, day)` ([channels.py:744](channels.py#L744)) : le stock mis de côté, `<racine des stocks>/_mis_de_cote/<stock>_pistes_<jour>`. Pourquoi : garder les anciens embeddings pour comparer les scores avant et après le changement de piste (Léonard, 19/11/2026) ; hors des dossiers que lisent `embed`, les têtes et `kit <détecteur> pistes`, il se lit comme un stock (`EmbeddingStore(<racine>/_mis_de_cote, <nom>).load()`).

## `grid.py` : la grille de fenêtres

Des calculs seulement : ne lit et n'écrit rien. Une fenêtre est un couple `(décalage, durée)` en secondes (`Window`, [grid.py:11](grid.py#L11)) ; les décalages sont arrondis au centième, la précision de `window_id`. Utilisé par l'encodage, le poste d'annotation, les baselines, l'exploration, la calibration du contrôle qualité. Tests : [`tests/embedding/test_grid.py`](../../tests/embedding/test_grid.py).

#### `window_grid(duration_s, window_s, hop_s, tol_s=0.05)` — [grid.py:50](grid.py#L50)

- Quand : chaque fois qu'il faut les fenêtres d'un enregistrement : à l'encodage (`prepare`, `embed_recordings`), et dans 8 fonctions hors de ce dossier : [`cli.check_grid`](../cli.py#L1109), [`cli._echo_grid`](../cli.py#L1699), `service.estimate_prevalence`, `annotation/selection.phenology_candidates`, `annotation/workbench.random_candidates`, `evaluation/qc_calibration._span_grid`, `exploration/explore.recording_windows`, `heads/baselines.evaluation_windows` (`explore.paired_for_recording`, qui l'appelait aussi, est retirée au n° 231).
- Reçoit : la durée de l'enregistrement, la durée de fenêtre, le pas. Renvoie : la liste des fenêtres.
- Fait : 1. refuse une durée ou un pas nuls ou négatifs, un pas plus grand que la fenêtre (« la grille aurait des trous »), un pas qui n'est pas un multiple de 0,01 s ; 2. un enregistrement plus court qu'une fenêtre (à `tol_s` près) donne une seule fenêtre à 0 s ; 3. sinon une fenêtre tous les `hop_s`, tant qu'elle ne dépasse pas la fin de plus de `tol_s` (5 centièmes : l'encodeur complétera par des zéros) ; 4. si la fin n'est pas couverte, une dernière fenêtre est collée à la fin (décalage arrondi au centième inférieur).
- Exemple vérifié sur la formule : 120 s, fenêtre de 5 s, pas de 2,5 s → 47 fenêtres.
- À savoir : l'encodage prend la durée de fenêtre de l'encodeur et le pas de `encoders.overlap` ; les autres appelants (poste, baselines, calibration, `check-grid`) prennent `window_s` et `hop_s` dans la section `grids` de la configuration (`w3` : 3 s / 1,5 s ; `w5` : 5 s / 2,5 s).

#### `hop_for_overlap(window_s, overlap)` — [grid.py:17](grid.py#L17)

- Quand : pour passer du chevauchement demandé au pas : `embed_recordings`, [`cli._echo_grid`](../cli.py#L1699), `exploration/explore.recording_windows`.
- Renvoie : `fenêtre × (1 − chevauchement)`, arrondi au centième, jamais moins de 0,01 s. Un chevauchement négatif ou au-dessus de `MAX_OVERLAP` (0,99, [grid.py:14](grid.py#L14)) lève `ValueError`.
- Détail (docstring) : à cause de l'arrondi, le chevauchement réel peut différer un peu du demandé ; à 0 % une note à cheval sur deux fenêtres est coupée, à 99 % il y a 50 fois plus de fenêtres qu'à 50 %.

#### `overlap_of(window_s, hop_s)` — [grid.py:31](grid.py#L31)

- Quand : pour afficher ou ranger le chevauchement réel : [`cli._echo_grid`](../cli.py#L1699) et `embed._static_params`.
- Renvoie : `1 − pas ÷ fenêtre`.

#### `overlap_from_cfg(cfg)` — [grid.py:36](grid.py#L36)

- Quand : quand la commande n'a pas reçu `--overlap` : [`cli.embed`](../cli.py#L1162), [`cli.tokens`](../cli.py#L3135), [`cli.anuraset_campaign`](../cli.py#L3401), `evaluation/throughput.measure_by_name`, `anuraset/encodage/encoder.py`.
- Renvoie : `1 − encoders.grid_hop_ratio` si cet ancien réglage est fixé ; sinon `encoders.overlap` ; sinon `DEFAULT_OVERLAP` (0,5, [grid.py:13](grid.py#L13)).
- Pourquoi (docstring) : `encoders.overlap` est toujours défini dans `config/default.yaml` ; sans cette priorité, un `grid_hop_ratio` mis dans une configuration locale ne serait jamais lu.

#### `containing_windows(start_s, end_s, windows, eps=1e-6)` — [grid.py:75](grid.py#L75)

- Quand : dans [`cli.check_grid`](../cli.py#L1109) seulement.
- Renvoie : les indices des fenêtres qui contiennent en entier l'intervalle `[start_s, end_s]`.

#### `max_hop_without_cut(window_s, note_s)` — [grid.py:86](grid.py#L86)

- Quand : dans [`cli.check_grid`](../cli.py#L1109) seulement.
- Renvoie : `fenêtre − durée de la note` : le plus grand pas pour lequel une note de cette durée tient toujours entière dans au moins une fenêtre.

## `store.py` : le stock d'embeddings

Un stock est un dossier `paths.embeddings/<stock>/<jeu>/<site>/<AAAAMM>.parquet` : un fichier Parquet par partition. Colonnes : `window_id`, `recording_id`, `offset_s`, `emb` (liste de taille fixe, en `float16`), et `gated` (booléen) dans un stock encodé avec des portes. Lit et écrit seulement ces fichiers ; ne touche pas à la base. Écrit par `embed.py` ; lu par presque toutes les étapes suivantes. Tests : dans [`tests/embedding/test_embed.py`](../../tests/embedding/test_embed.py) et [`tests/embedding/test_index.py`](../../tests/embedding/test_index.py) ; il n'y a pas de fichier `test_store.py`.

#### `EmbeddingStore(root, encoder_id)` — [store.py:159](store.py#L159)

- Quand : construit par `embed.embed_recordings`, par [`service.store_for`](../service.py#L187) (dont se servent les fonctions de `service.py`), `annotation/selection._store`, `combination/ensemble.concat_training_set`, `evaluation/anuraset._encoder_windows`, `evaluation/benchmark.benchmark_encoder`, `evaluation/head_benchmark.py`, `exploration/explore.py`, `anuraset/encodage/jetons.py`, `anuraset/calcul/rassembler_global.py` ; et dans 26 fonctions de tests.
- Reçoit : `paths.embeddings` et le nom du stock. Ne lit rien à la construction : c'est une simple paire de valeurs.
- `directory` ([store.py:164](store.py#L164)) : le dossier du stock. `partition_path(dataset, site, month)` ([store.py:167](store.py#L167)) : le fichier d'une partition ; hors tests, appelée seulement depuis ce fichier.

#### `EmbeddingStore.append(meta, emb, dataset, site, month)` — [store.py:190](store.py#L190)

- Quand : pendant l'encodage, par `embed._flush`, tous les 50 enregistrements.
- Reçoit : le tableau des fenêtres et leurs embeddings, alignés ligne à ligne (sinon `ValueError`). Écrit : un nouveau morceau `<AAAAMM>.part-<n>.parquet` à côté du fichier de la partition, `n` sur 6 chiffres, un de plus que le dernier morceau présent. Renvoie son chemin.
- Pourquoi (docstring) : `write` relit et réécrit toute la partition : 42 s et 8 Go de mémoire pour ajouter 50 enregistrements à une partition de 0,9 Go (Mataroni, janvier 2026, à mi-encodage), contre 0,2 s ici.
- `part_paths(dataset, site, month)` ([store.py:185](store.py#L185)) : les morceaux d'une partition, triés par nom, donc dans l'ordre d'écriture.
- `_table(meta, emb)` ([store.py:112](store.py#L112)) : assemble le tableau Arrow, les embeddings en liste de taille fixe `float16`.
- `_insist(action)` ([store.py:123](store.py#L123)), pour `_write_atomic` et `consolidate` : sous Windows, remplacer ou effacer un fichier qu'un autre programme lit (score, tableau de bord) lève `PermissionError` ; nouveaux essais pendant `REPLACE_WAIT_S` (5 s), puis l'erreur. Partition tenue : elle et ses morceaux sont intacts. Morceau tenu : il est déjà fondu et reste, ses fenêtres sont lues en double jusqu'à la fonte suivante, au début de la reprise. La fonte n'est pas reportée : la reprise juge ce qui est fait sur le fichier de la partition, pas sur ses morceaux, et réencoderait.
- `_write_atomic(table, path)` ([store.py:138](store.py#L138)) : écrit dans `<nom>.parquet.tmp` puis renomme, pour ne jamais laisser un fichier à moitié écrit ; crée le dossier au besoin. `WRITE_OPTIONS` ([store.py:34](store.py#L34)) : encodage par dictionnaire pour les deux colonnes d'identifiants seulement ; sur les embeddings il ralentit l'écriture d'un tiers et la lecture d'un facteur 4 sans rien gagner en taille (commentaire).

#### `EmbeddingStore.consolidate(dataset, site, month)` — [store.py:231](store.py#L231)

- Quand : dans `embed_recordings`, au début de chaque partition (morceaux d'un passage interrompu) et à sa fin.
- Fait : sans morceau, rend le chemin de la partition sans rien faire. Sinon lit les `window_id` du fichier et des morceaux : s'ils sont tous distincts et que les fichiers ont le même schéma, recopie les groupes de lignes l'un après l'autre dans un fichier temporaire, sans charger la partition en mémoire ; sinon charge tout et fusionne avec `_merged` (la dernière écriture d'une fenêtre l'emporte). Le fichier est remplacé d'un coup, puis les morceaux sont supprimés.
- Pourquoi (docstring) : interrompue, la fonte se refait à l'identique, puisque les morceaux ne sont supprimés qu'après le remplacement.
- `_merged(old, new)` ([store.py:146](store.py#L146)) : `old` suivi de `new`, sans les fenêtres de `old` reprises dans `new` ; remet la colonne `gated` en booléen (une fenêtre sans valeur vaut `False`).
- Lot 12b de l'audit de portabilité (21/12/2026) (S96) : morceaux effacés avec `missing_ok` ; `append` prend son numéro de morceau par création exclusive d'une réserve `<AAAAMM>.part-<n>.reserve`, un nom que `fragments` et `part_paths` ne lisent pas, puis publie le morceau complet par `_write_atomic` et retire la réserve (relecture : avant, la réserve était un `.parquet` vide, lu par un lecteur concurrent ou laissé par une coupure, et `load_meta` comme `consolidate` échouaient). Verrou d'encodage : `stock_lock(directory)` (fichier `<stock>/.encodage.verrou`, PID et heure).

#### `EmbeddingStore.read_meta(path)` — [store.py:268](store.py#L268)

- Quand : dans `embed_recordings`, pour savoir quels enregistrements d'une partition sont déjà faits.
- Renvoie : les trois colonnes de `META_COLUMNS` ([store.py:28](store.py#L28)), sans charger les embeddings (ni la colonne `gated`).

#### `EmbeddingStore.read(path)` — [store.py:272](store.py#L272)

- Quand : pour lire un fichier du stock : `load`, `sample`, `write`, `consolidate`, [`index.search`](index.py#L28), [`service.score_and_decide`](../service.py#L1149), `combination/stacking.store_rows`, `heads/regularization/selection.sample_pool`, `heads/regularization/windows.store_domain_statistics`.
- Renvoie : `(tableau des colonnes sauf emb, tableau numpy des embeddings)`, en `float16`, une ligne par fenêtre.

#### `EmbeddingStore.fragments(filters=None)` — [store.py:294](store.py#L294)

- Quand : pour parcourir le stock fichier par fichier sans tout charger : `load`, `sample`, `index.search`, `service.score_and_decide`, `combination/stacking.store_rows`, `exploration/explore.recording_embeddings`, `heads/regularization/`.
- Reçoit : des filtres `{dataset, site, month}`, chacun une valeur ou une liste ; une autre clé lève `ValueError`. Rend, un à un et triés, les fichiers `*.parquet` des partitions retenues.
- Détail : un morceau `.part-<n>` est rendu comme sa partition (`PART_MARK`, [store.py:31](store.py#L31)). Un stock en cours d'encodage se lit donc entier, morceaux compris.
- `_as_set(value)` ([store.py:106](store.py#L106)) : une valeur ou une liste → un ensemble ; `None` reste `None` (pas de filtre).

#### `EmbeddingStore.load(filters=None)` — [store.py:338](store.py#L338)

- Quand : pour charger tout un stock, ou une partie, en mémoire : [`inputs/dataset.embedded_training_set`](../inputs/dataset.py#L1035), `service.evaluate_frozen`, `combination/ensemble.concat_training_set`, `evaluation/anuraset._encoder_windows`, `anuraset/encodage/jetons.py`, `anuraset/calcul/rassembler_global.py`.
- Renvoie : `(tableau, embeddings)` de tous les fichiers retenus, mis bout à bout ; un tableau vide et une matrice `(0, 0)` si rien n'est retenu.

#### `EmbeddingStore.sample(n, filters=None, seed=0)` — [store.py:347](store.py#L347)

- Quand : pour le clustering, l'ACP et les candidats tirés d'un grand stock : `service.run_clustering`, `service.run_pca_curve`, `annotation/selection.coverage_candidates`, `cluster_candidates`, `embedding_map`.
- Renvoie : `n` fenêtres tirées au hasard (ou tout le stock s'il en a moins), avec leurs embeddings.
- Fait : lit le nombre de lignes de chaque fichier dans son en-tête Parquet ; répartit `n` au prorata des tailles (partie entière, puis le reste distribué au hasard, les gros fichiers ayant plus de chances) ; lit un fichier à la fois et y tire sa part sans remise.
- Pourquoi (docstring) : une partition à la fois en mémoire, pour que l'échantillon d'un stock de plusieurs millions de fenêtres tienne dans la mémoire du portable.

#### `EmbeddingStore.write(meta, emb, dataset, site, month)` — [store.py:170](store.py#L170)

- Quand : dans les tests seulement (ils fabriquent ainsi leurs stocks) ; `embed.py` passe par `append` et `consolidate`.
- Fait : ajoute des fenêtres au fichier de la partition ; s'il existe, le relit en entier, remplace les fenêtres déjà présentes (`_merged`) et réécrit le tout.

#### `gated_mask(meta)` — [store.py:99](store.py#L99)

- Quand : chaque fois qu'on lit un stock et qu'il faut écarter les fenêtres sans embedding : 14 fonctions, dans `service.py` (5 : `score_and_decide`, `run_clustering`, `run_pca_curve`, `evaluate_frozen`, `fused_scores`), `annotation/selection.py` (3), `combination/stacking.py` (2), `index.search`, `heads/regularization/` (2), `inputs/dataset.embedded_training_set`.
- Reçoit : le tableau d'un stock. Renvoie : un tableau de booléens, vrai pour une fenêtre arrêtée par une porte ; tout à faux si le stock n'a pas de colonne `gated` (`GATED`, [store.py:29](store.py#L29)).
- Pourquoi (docstring du fichier) : une fenêtre arrêtée a un embedding nul, n'est jamais apprise et reçoit le score le plus bas.

## `index.py` : la recherche par similarité

Cherche dans un stock les fenêtres les plus proches d'exemples donnés, en parcourant tout le stock (pas d'index construit d'avance). Lit : les fichiers du stock. N'écrit rien. Utilisé par deux méthodes de sélection de candidats ; `l2_normalize` sert bien au-delà. Tests : [`tests/embedding/test_index.py`](../../tests/embedding/test_index.py).

#### `search(queries, store, k, filters=None, negatives=None, chunk_rows=200_000)` — [index.py:28](index.py#L28)

- Quand : [`service.similarity_search`](../service.py#L2139) (requêtes = embeddings des positifs annotés, négatifs = négatifs annotés, fenêtres écoutées depuis le n° 231 ; `use_negatives=False` les retire) et `annotation/selection.negative_mining_candidates`.
- Reçoit : les embeddings des exemples cherchés, le stock, le nombre de résultats, des filtres de partition, et au besoin des exemples négatifs. Renvoie : un tableau des `k` meilleures fenêtres, colonnes `rank`, `window_id`, `recording_id`, `offset_s`, `score`, `sim_pos`, `sim_neg`, `query`.
- Fait : 1. normalise requêtes et négatifs ; 2. pour chaque fichier du stock, par tranches de 200 000 lignes : similarité cosinus de chaque fenêtre à chaque requête ; `sim_pos` = la plus grande, `query` = le numéro de la requête qui la donne ; `sim_neg` = la plus grande similarité aux négatifs (0 sans négatifs) ; `score` = `sim_pos − sim_neg` ; 3. une fenêtre arrêtée par une porte reçoit `−inf` ; 4. garde les `k` meilleures de la tranche ; 5. à la fin, trie tout, garde `k` lignes, numérote le rang à partir de 1.
- Détail : si la partie du stock retenue a moins de `k` fenêtres ouvertes, des fenêtres arrêtées peuvent sortir, avec un score de `−inf`. Un stock vide rend un tableau vide avec les mêmes colonnes.
- `_top_k(scores, k)` ([index.py:22](index.py#L22)) : les indices des `k` plus grands scores, sans ordre ; tous les indices si `k` dépasse le nombre de scores.

#### `l2_normalize(x, eps=1e-12)` — [index.py:15](index.py#L15)

- Quand : avant tout calcul de similarité cosinus. Appelée par `search`, et par 16 fonctions hors de ce dossier : `heads/head.py` (6), `exploration/explore.py` (3), `annotation/selection.py` (2), `heads/cluster.py` (2), `combination/ensemble.concat_training_set`, `evaluation/benchmark.knn_top1`, `heads/regularization/assembly.Regularizer.window_transform`.
- Reçoit : un vecteur ou une matrice. Renvoie : une matrice `float32` dont chaque ligne est de norme 1 ; un vecteur seul devient une matrice d'une ligne ; une ligne nulle reste nulle (division par `eps`).

## `poids.py` : poids présents ou à télécharger, débit attendu

Pour le plan de la chaîne (`kit <détecteur> pipeline --dry-run`) et le clic 2 (audit de portabilité, F1) : un encodeur dont les poids manquent les télécharge au premier encodage, sans prévenir (AudioProtoPNet : ≈ 525 Mo de Hugging Face) ; un encodeur lent sur le processeur (AudioProtoPNet par torch) coûte des heures. Rien n'est téléchargé ni chargé : le module regarde seulement les dossiers. Tailles et débits : seulement ceux relevés, avec leur source. Test : [`tests/interfaces/test_premier_jour.py`](../../tests/interfaces/test_premier_jour.py).
- Lot 11a de l'audit de portabilité (21/12/2026) : `use_weights_hf_cache(cfg)` (F2) fait de `<paths.weights>/huggingface`, s'il existe, le cache Hugging Face (`HF_HOME`, constantes de huggingface_hub déjà importé comprises) ; appelé par `get_encoder`, jamais créé d'office. `weights_status` y cherche les modèles de `HF_REPOS` et les checkpoints de Bird-MAE. `weights_dir_text(cfg)` (F3) : la ligne du plan qui dit le dossier des poids et, s'il est propre au détecteur (`own_weights_dir` : ni `paths.weights` ni `paths.models` réglé hors de config/default.yaml), que des poids déjà sur la machine y seraient retéléchargés ; reprise après relecture : `paths.models` réglé ailleurs (Blanci : models_pc, le dossier partagé) donne « paths.weights vide : paths.models sert de dossier des poids », sans avertissement ; `kit … poids` de même.

#### `SIZES_MB`, `RATES`, `WINDOW_S`, `HF_REPOS` — [poids.py:25](poids.py#L25)

- `SIZES_MB` : Perch 2.0 ≈ 413 Mo (DECISIONS n° 180), BirdNET 3.0.1 ≈ 345 Mo (`config/default.yaml`), AudioProtoPNet ≈ 525 Mo (audit). `RATES` (fenêtres/s, sans et avec OpenVINO) : Perch 2.0 21,0 sur le processeur (n° 172), BirdNET 3.0.1 34,6 avec OpenVINO (n° 222), AudioProtoPNet 0,7 par torch (audit). `WINDOW_S` : 5 s pour Perch 2.0 et AudioProtoPNet, 3 s pour BirdNET 2.4. `HF_REPOS` : les modèles que bacpipe charge de Hugging Face, avec le dépôt écrit dans leur module : AudioProtoPNet, Bird-MAE (Huge, sans `checkpoint`), ConvNeXt BirdSet, BioLingual ; `test_every_bacpipe_model_loaded_from_hugging_face_is_listed` compare la table aux modules de bacpipe installés.
- Limite : ces chiffres viennent d'autres machines ou d'autres jours ; un débit déjà mesuré sur cette machine (ligne `models` du stock) l'emporte toujours (`pipeline.encoding_plan`).

#### `weights_status(cfg, name)`, `weights_text(cfg, name)` — [poids.py:158](poids.py#L158), [poids.py:218](poids.py#L218)

- `weights_status` : {present, where, size}. Bacpipe : le cache Hugging Face (`huggingface_hub.constants.HF_HUB_CACHE`, un fichier de `HF_WEIGHTS` dans `models--<dépôt>/snapshots/*/` : `_hf_weights_in`, [poids.py:66](poids.py#L66) ; la fiche de configuration seule, téléchargement coupé, ne compte plus depuis l'audit du 25/12/2026) pour un modèle de `HF_REPOS` ou un `checkpoint`, sinon `weights_dir/bacpipe/<model>` ; BirdNET 3.0.1 : `weights_dir/<nom>/<file>` ; encodeur interne : `weights_dir/encoder/<nom>/manifest.json` ; avex : non vérifiable (`present` None, sa bibliothèque range ses poids).
- `weights_text` : la ligne du plan, « poids présents (…) », « poids absents (…) : téléchargés au premier encodage, ≈ X Mo (source) » (ou « taille non relevée »), ou « poids non vérifiés ».

#### `hf_offline(model, checkpoint=None)`, `cached_revision(model, checkpoint=None)` — [poids.py:126](poids.py#L126), [poids.py:108](poids.py#L108)

- Quand : au chargement d'un modèle bacpipe (`bacpipe_encoder._load_cached_first`).
- Fait : `cached_revision` lit dans le cache Hugging Face la révision que tient `refs/main`, si ses poids y sont (`HF_WEIGHTS`) ; `hf_offline`, gestionnaire de contexte, pose alors `HF_HUB_OFFLINE` le temps du chargement (environnement, huggingface_hub et transformers déjà importés), puis remet tout. Un autre modèle, des poids absents ou `HF_HUB_OFFLINE` déjà posée (0 ou 1) : rien n'est changé.
- Pourquoi (S111, restes du lot 11a de l'audit de portabilité (22/12/2026)) : à la reprise d'un encodage de plusieurs jours, une révision publiée entre-temps était téléchargée, puis refusée par `check_stock_identity` ; elle n'est plus cherchée. Pour la vouloir : `HF_HUB_OFFLINE=0`. Vérifié sur ce PC, réseau coupé : AudioProtoPNet se charge sans une connexion. Reprise après relecture : vaut pour tous les modèles de `HF_REPOS` (d'abord AudioProtoPNet et les checkpoints de Bird-MAE seulement) ; pas pour avex, dont la bibliothèque charge elle-même ses poids.

#### `expected_rate(cfg, name)`, `rate_of(cfg, name)`, `window_of(cfg, name)`, `model_of(cfg, name)` — [poids.py:229](poids.py#L229), [poids.py:239](poids.py#L239), [poids.py:245](poids.py#L245), [poids.py:56](poids.py#L56)

- `expected_rate` : (fenêtres/s, source) relevé pour l'encodeur dans son mode (`openvino` de son entrée), ou None. `rate_of` : f_e du modèle, `sample_rate` de l'entrée, sinon `SAMPLE_RATE` (Perch 2.0, AudioProtoPNet et BirdNET 3 : 32 kHz ; BirdNET 2.4 : 48 kHz ; relevés dans les modules de bacpipe et `birdnet3.py`), None ailleurs : le plan de l'encodage juge la bande des cibles contre sa moitié avant tout encodage (`pipeline.band_warnings`, S86). `window_of` : `window_s` de l'entrée, sinon `WINDOW_S`. `model_of` : `model` de l'entrée bacpipe, sinon le nom.

## `__init__.py`

Une docstring qui liste `grid`, `encoders/`, `embed`, `store`, `index`. Aucun code, aucun import.

## Écarts relevés

Signalés, pas corrigés.

1. **Docstring du fichier `embed.py` et son étouffé.** Elle dit qu'un enregistrement « silencieux ou au son étouffé est alors écarté avant d'être encodé », et l'aide de `cli.embed` le répète. La docstring de `embed_recordings` et le code disent l'inverse : pendant l'encodage, seul `silent` écarte ; le candidat `muffled_0` est retiré des drapeaux rangés, et le son étouffé n'est jugé qu'en fin de passage par `apply_audio_flags`, après que les enregistrements ont été encodés.
2. **Lecteurs réseau filtrés deux fois** : réglé le 22/12/2026, `_local_disks` est supprimée.
3. **`embed_recordings` ne cherche pas comme le poste.** `find` passe par `core/locate.RecordingFinder`, commune depuis le 22/12/2026 aux relectures (`tokens`, `onsets`, `baselines`, `qc-calibrate`), et non par `core/locate.locate` : elle ne voit ni les racines collées au poste d'annotation (`racines_audio.txt`), ni les dossiers de premier niveau des disques. Déjà relevé dans la fiche de `core/` (n° 4).
4. **`anuraset/encodage/encoder.py` ne passe pas `renamed`.** `cli.embed` et `cli.anuraset_campaign` passent `audio.renamed` à `embed_recordings` ; ce script ne le passe pas. À reprendre dans la fiche d'`anuraset/encodage/`.
5. **Valeurs par défaut différentes d'une fonction à l'autre.** `embed_recordings` a `resample="recording"` et `channel="mean"` ; `stock_identity` et `register_encoder` ont `resample="window"`. Sans effet aujourd'hui : `embed_recordings` leur passe toujours ses propres valeurs, et les commandes passent `audio.channel` (0) et `encoders.resample`.
6. **`EmbeddingStore.write` n'a plus d'appelant hors tests.** Depuis `append` et `consolidate`, l'encodage n'y passe plus ; les tests s'en servent pour fabriquer leurs stocks (19 appels dans 9 fichiers de `tests/`). `partition_path`, `part_paths` et `read_meta` ne sont appelées que depuis `store.py` et `embed.py`.
7. **Fonctions publiques à un seul usage.** `containing_windows` et `max_hop_without_cut` ne servent qu'à `kit <détecteur> check-grid` ; `resample_mode`, `stock_identity`, `check_stock_identity` et `register_encoder` ne sont appelées que depuis `embed.py` (et ses tests). Aucune fonction de ce dossier n'est sans appelant.
8. **Renvois à d'anciens numéros de section.** `embed.py`, `grid.py` et `index.py` renvoient à « §4 », `store.py` à « §13.3 », `sample` à « §5 bis » : ce sont les sections du cadre repris en tête de `DECISIONS.md` (« §4. Architecture », « 13.3 Schéma SQLite », « §5 bis »), pas des numéros de décision.
9. **Le README dit que l'encodage produit aussi les jetons.** `README.md` range `embed` et `tokens` sous `embedding/`. Le code de `kit <détecteur> tokens` est dans `service.compute_tokens`, et les jetons sont rangés par `heads/attentive.TokenStore` ; de ce dossier, `tokens` n'utilise que `encoder_windows`, `stock_id` et le stock d'embeddings. `service.compute_tokens` lit de plus l'audio sous `paths.raw/<chemin d'origine>`, sans `variants` ni recherche sur les disques (déjà relevé dans la fiche de `core/`, n° 4).
10. **Grille de l'encodage et grilles de la configuration.** `kit <détecteur> check-grid` vérifie les grilles de la section `grids` (`w3`, `w5`), pas la grille réellement encodée, qui vient de la durée de fenêtre de l'encodeur et de `encoders.overlap`. Les deux coïncident pour un encodeur à fenêtre de 3 ou 5 s et un chevauchement de 50 %.
