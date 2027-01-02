# `kit/results/` : le code fonction par fonction

Fiche ouverte le 03/12/2026 au lot 3-A2 du template de détecteurs (le dossier n'en avait pas). Elle décrit toutes les fonctions du dossier, et les fonctions de `service.py` qui s'en servent et que le lot a changées. Pour savoir si elle est périmée : `git diff --stat -- kit/results`.

`results/` passe des scores aux résultats : 2 fichiers de code, 690 lignes. Il n'écrit pas dans la base et ne la lit que par `detections_table` (tables `decisions` et `recordings`) et `hourly_detections` (durées, fenêtres et scores) ; `write_activity_report` écrit les sorties d'activité sous `paths.reports`.

| Fichier | Lignes | Rôle |
|---|---|---|
| [`aggregate.py`](aggregate.py) | 129 | fenêtre → enregistrement (statut) → point (classement) |
| [`activity.py`](activity.py) | 561 | courbes d'activité, confrontation aux patrons publiés de la cible, rapport |
| [`__init__.py`](__init__.py) | 5 | une docstring, aucun code |

## La chaîne

- **`kit <détecteur> score`** : `cli.score` → `service.score_and_decide` → `service._decide` → `aggregate_recording` (avec `cfg["aggregate"]` du détecteur) ; puis `service.ranked_points` → `rank_points`.
- **`kit <détecteur> activity`** et l'étape `scores` de `kit <détecteur> pipeline` : `service.activity_curves` → `service.load_head` (tête de la méthode demandée) ; `detections_table` ; `hourly_detections` ; `diel_index`, `daily_probability` → `_with_wilson` ; `reference_checks` → `reference_parts`, `_hours`, `_pooled`, `_ratio` ; `reference_notes` ; `activity_stem` ; `curve_correlation` si des courbes numérisées sont données. Puis `write_activity_report` → `plot_activity`, `_cell`, `_found` ; la CLI affiche `pattern_verdict` par groupe.

## `aggregate.py` : fenêtre → enregistrement → point

#### `aggregate_recording(window_scores, threshold, offsets_s=None, min_positive_windows=1, min_span_s=0.0)` — [aggregate.py:26](aggregate.py#L26)

- Quand : un seul appelant de production, [`service._decide`](../service.py#L1240), qui passe `cfg["aggregate"]` du détecteur (vérifié par recherche dans `kit/`, `scripts/`, `anuraset/` : aucun autre appel ; seuls des tests appellent la fonction sans réglage).
- Reçoit : les scores des fenêtres d'un enregistrement, le seuil, au besoin leurs décalages, et la règle du détecteur. Renvoie : `(fraction de fenêtres ≥ seuil, statut)`.
- Fait : aucune fenêtre positive → `negative` ; moins de `min_positive_windows` → `suspect` ; avec `offsets_s`, des positives étalées sur moins de `min_span_s` secondes → `suspect` ; sinon `positive`.
- Défauts (lot 3-A2) : ceux de `config/default.yaml` (1 fenêtre, 0 s : un son bref comme un coup de feu tient dans une fenêtre et n'est pas « suspect ») ; avant, 3 et 10,0, la règle d'A. blanci, qui vit maintenant dans `detecteurs/Blanci/detecteur.yaml` (chant en épisodes, H20). Aucun résultat de Blanci ne change : l'appelant passait déjà la config.
- Lot 7 de l'audit de portabilité (20/12/2026) (S85) : la règle est bornée par la grille de l'enregistrement : `min(min_positive_windows, nombre de fenêtres)` fenêtres positives et une étendue d'au moins `min(min_span_s, étendue de la grille)` (Rain, 5 fenêtres sur 10 s : un clip de 10 s à 3 fenêtres de Perch toutes positives est « positive » ; avant : toujours « suspect »). Un enregistrement de 120 s (Blanci) garde sa règle entière.

#### `aggregate_rule(aggregate, decision)` — [aggregate.py:122](aggregate.py#L122)

- Quand : `service._decide`, avant `aggregate_recording`.
- Renvoie : les réglages `aggregate` du détecteur, sauf si le seuil de la tête a été choisi par enregistrement ou par extrait (`decision_unit`) : une seule fenêtre au-dessus suffit alors.

#### `rank_points(decisions)` — [aggregate.py:59](aggregate.py#L59)

- Quand : par [`service.ranked_points`](../service.py#L1368) (CSV de points de `kit <détecteur> score` et de la chaîne).
- Reçoit : une ligne par enregistrement décidé (dataset, site, mic_id, recording_id, start_utc, fraction, status). Renvoie : une ligne par point, classée.
- Fait : compte par point les enregistrements, positifs, suspects, vérifiés, jours positifs, fraction maximale ; statut « présence confirmée » seulement avec une validation humaine, « à vérifier » s'il y a un positif ou un suspect, sinon « non détecté » (jamais « absent ») ; tri par statut puis force.
- Lot 4 de l'audit de portabilité (20/12/2026) (S55) : `rank_points(decisions, utc_offset_h=0.0)` compte des jours locaux (décalage du site, un nombre ou une série ; 0 = jours UTC, comme avant) ; `n_days_positive` (entier nullable) ne compte que les positifs datés et reste vide pour un point dont tous les positifs sont sans date. `service.ranked_points(…, cfg)` passe le décalage de chaque jeu ; `cli.score` écrit « jours inconnus (sans date) ».
- Lot 10 de l'audit de portabilité (21/12/2026) : `service.ranked_points(…, cfg, target)` marque « vérifié positif » les enregistrements où la cible a été entendue (`dataset.heard_recordings` : labels et intervalles valables, verdicts du détecteur exclus), d'où « présence confirmée » (S107 ; avant, aucun code n'écrivait ce statut). Avec une colonne `annotated` (enregistrements appris par la tête, `service.learned_recordings`), `rank_points` compte `n_annotated` par point (S108).
- Restes des lots 9 et 10 de l'audit de portabilité (22/12/2026) (S107) : `count_verified_negative=True` (passé par `service.ranked_points` si `points.verified_negative`) ajoute `n_verified_negative` ; un enregistrement « verified_negative » (écouté en entier sans la cible, `dataset.silent_recordings`) n'est ni positif ni à vérifier : un point dont toutes les détections sont démenties devient « non détecté ». Coupé par défaut : les points de Blanci et des autres détecteurs ne changent pas.

## `activity.py` : courbes d'activité et patrons publiés

#### `activity_stem(encoder_id, head_version, target=None, dataset=None, method="logistic", several_targets=False, fusion=False)` — [activity.py:56](activity.py#L56)

- Quand (lot 3-A2) : par `service.activity_curves` (clé `stem` du résultat), que `cli.activity` et l'étape `scores` de `pipeline` (`score_one`) passent tels quels à `write_activity_report`.
- Renvoie : `activite_<enc>_<v>[_<cible>][_<jeu>]` pour la logistique (nom d'avant le registre des têtes, inchangé pour Blanci), `activite_<enc>_<méthode>_<v>…` pour une autre tête, comme `points_<enc>_<méthode>_<v>` : deux têtes d'une version ne s'écrasent pas. La cible n'entre que si le détecteur en a plusieurs.
- Lot 10 de l'audit de portabilité (21/12/2026) (S109) : `fusion=True` donne `activite_<enc>_fusion_<v>…` (avant : le nom de la tête, écrasé, et « tête » dans le titre).
- Détail : seule règle des noms d'activité ; l'ancien doublon `pipeline.activity_stem` (lot 3-A1) a été retiré, la CLI et la chaîne prennent `out["stem"]`.

#### `detections_table(con, encoder_id, head_version, threshold_id, utc_offset_h, dataset=None, include_suspect=False)` — [activity.py:75](activity.py#L75)

- Quand : par `service.activity_curves`.
- Lit : la table `decisions` pour le triplet (encodeur, version, seuil), jointe aux enregistrements. Renvoie : une ligne par enregistrement décidé, avec l'heure, le jour et le mois locaux (décalage `recorder.filename_utc_offset_h`) et `detected` (`positive`, `verified_positive`, et `suspect` si demandé). Aucune décision : `ValueError` « … lancer `kit <détecteur> score` ».
- Le seuil (`threshold_id`) porte la méthode de la tête (`…:head-<méthode>:…`) : les décisions de deux têtes d'une version ne se mêlent pas.
- Lot 4 de l'audit de portabilité (20/12/2026) (S51, S53) : `dataset_offsets` (décalage du site par jeu) et `keep_undated` (garder les décisions sans heure, heure et jour vides, pour les compter). `ActivityUnavailable` (sous-classe de `ValueError`) et `MIN_DATED` (20) : trop peu de décisions datées pour des courbes ; depuis l'audit du 25/12/2026, aussi pour une courbe de référence qui ne va pas avec nos groupes.
- Audit du 25/12/2026 (fusion-resultats-4) : la colonne `mic_id` rendue est le point d'écoute (« site/micro », ou « jeu/site/micro » si le couple revient dans plusieurs jeux), par `dataset.point_of` calculé sur toute la table `recordings`. `--by mic_id` ne mêle donc plus les sites où un même enregistreur a été reposé.

#### `diel_index(detections, by="site")` et `daily_probability(detections, by="site")` — [activity.py:235](activity.py#L235)

- `diel_index` : par groupe et par heure, part des enregistrements détectés, avec l'intervalle de Wilson à 95 % (`_with_wilson`, [activity.py:226](activity.py#L226)).
- `daily_probability` ([activity.py:242](activity.py#L242)) : par groupe et par mois, part des jours enregistrés où au moins un enregistrement est détecté, avec Wilson.
- Lot 7 de l'audit de portabilité (20/12/2026) (S88) : `hourly_detections(con, detections, model_id, threshold, utc_offset_h, dataset_offsets=None, split_s=3600)` remplace chaque enregistrement daté plus long que `activity.split_s` (1 h) par ses tranches de `split_s`, chacune datée à son début et détectée si une de ses fenêtres (scores de la tête ou de la fusion) dépasse le seuil ; rend aussi le nombre d'enregistrements découpés. Un fichier de 24 h ne met plus tout à 0 h ; Blanci (2 min) : inchangé.
- Audit du 25/12/2026 (fusion-resultats-1) : durées et fenêtres se lisent par paquets de 500 identifiants (`_read_batches`, [activity.py:138](activity.py#L138)) ; avant, SQLite refusait la requête dès 32 767 enregistrements décidés, même courts.
- Audit du 25/12/2026 (fusion-resultats-5), règle `SPLIT_RULE` : un reste de fin de fichier plus court qu'une demi-tranche va, avec ses fenêtres, à la tranche précédente ; un fichier de moins d'une tranche et demie reste donc entier, avec sa propre décision, et n'est pas compté comme découpé ; une tranche n'existe que si elle porte une fenêtre scorée (une fenêtre arrêtée par une porte, rangée à -1e6, en est une).

#### `reference_parts(reference)` et `reference_notes(reference)` — [activity.py:272](activity.py#L272)

- Quand (lot 3-A2) : `reference_parts` par `reference_checks` et `reference_notes` ; `reference_notes` ([activity.py:282](activity.py#L282)) par `service.activity_curves` (clé `notes`).
- `reference_parts` rend `(pics jugés, saison jugée)` : les pics demandent `peak_hours` non vide ; la saison, `high_months` et `low_months` non vides tous les deux, parce que le contraste publié est mois forts contre mois creux, jamais contre « le reste ».
- `reference_notes` rend une phrase par patron non jugé (« heures de pic non jugées : pas de `activity.reference.peak_hours` », « saison non jugée : … (absent : low_months) ») ; vide pour une référence complète (Blanci).

#### `reference_checks(diel, seasonal, reference, by="site")` — [activity.py:299](activity.py#L299)

- Quand : par `service.activity_curves`, avec `activity.reference` de la config du détecteur (facultative, partielle, ou absente).
- Renvoie : une ligne par groupe : `recordings`, `index_peak_hours`, `index_other_hours`, `peak_ratio`, `peaks_found`, `prob_high_months`, `prob_low_months`, `season_ratio`, `season_found` (mêmes colonnes, même ordre, mêmes valeurs qu'avant pour une référence complète).
- Fait : pour un patron jugé, proportions regroupées (`_pooled`) et intervalles de Wilson ; le patron est retrouvé si les deux intervalles sont disjoints dans le bon sens (un rapport > 1 se lèverait au hasard sur une activité plate). Un patron non jugé a ses colonnes à `NaN` et son verdict à `None`.
- Avant le lot 3-A2 : `reference["peak_hours"]`, `["high_months"]`, `["low_months"]` lus sans défaut, `KeyError` avec la référence générique `{}`.

#### `pattern_verdict(row)` — [activity.py:356](activity.py#L356)

- Quand (lot 3-A2) : par `cli.activity` (une ligne par groupe).
- Renvoie : « patrons retrouvés » ou « À EXAMINER » sur les patrons jugés, suivi de « (heures seules) » ou « (saison seule) » pour une référence partielle ; « non jugé (pas de référence) » sans référence ; « non jugé (aucune décision datée) » pour un groupe gardé sans décision datée (`recordings` à 0, Reprise après relecture du lot 4 (20/12/2026)), que `write_activity_report` écrit aussi dans ses colonnes pics et saison. Une référence complète rend exactement les deux textes d'avant. Un `NaN` (CSV relu) compte comme non jugé.

#### `curve_correlation(ours, reference, key, value, by="site")` — [activity.py:424](activity.py#L424)

- Quand : par `service.activity_curves`, si des courbes de référence numérisées sont données (`--reference-hours`, `--reference-months`).
- Renvoie : par groupe, la corrélation de Pearson entre notre courbe et la référence (au moins 3 points communs, sinon `NaN`).
- Audit du 25/12/2026 (fusion-resultats-6) : la colonne `cause` dit pourquoi la corrélation est vide (`_no_correlation`, [activity.py:415](activity.py#L415)) : groupe absent de la référence, moins de 3 points communs, notre courbe plate, ou courbe de référence plate.
- Audit du 25/12/2026 (fusion-resultats-4), `_reference_by_group` ([activity.py:376](activity.py#L376)) : par point, la colonne `mic_id` de la référence porte « site/micro » ; un numéro seul est traduit si une colonne `site` l'accompagne, sinon `ActivityUnavailable` (sous-classe de `ValueError`), que la commande `activity` affiche en une phrase, code 1. Une référence donnée par site pour des courbes par point, ou l'inverse, est refusée : avant, elle était appliquée à tous les groupes sans le dire. Une référence sans aucun groupe en commun avec nos courbes est refusée aussi, avec les noms des deux côtés (`_some`, [activity.py:409](activity.py#L409)) : numéro lu en décimal (« 12.0 »), espace en trop, faute de frappe.

#### `plot_activity(diel, seasonal, path, by="site")` — [activity.py:455](activity.py#L455)

- Deux panneaux (indice horaire, probabilité journalière par mois) avec les bandes de Wilson ; demande matplotlib (groupe `app`). Les deux axes vont de -0,04 à 1,04 : un point à 0 ou à 1 n'est pas coupé par le bord (panneau de droite le 26/12/2026, panneau de gauche le 28/12/2026). Dans le second, les groupes d'un même mois sont décalés de part et d'autre de la graduation (0,2 mois entre deux groupes, 0,6 au plus en tout) : deux sites de même valeur se voient tous les deux. Le décalage est un choix de dessin, sans sens de date.

#### `write_activity_report(directory, stem, diel, seasonal, checks, correlations, min_correlation, description, notes=None)` — [activity.py:512](activity.py#L512)

- Quand : par `cli.activity` et l'étape `scores` de `pipeline.py` (`score_one`), qui passent `stem`, `description` et `notes` tels que `service.activity_curves` les rend : le rapport d'un détecteur sans référence dit ce qui n'est pas jugé.
- Écrit : `<stem>_horaire.csv`, `<stem>_mensuel.csv`, `<stem>_controles.csv`, `<stem>.png` (si matplotlib), `<stem>_correlations.csv` (si corrélations), `<stem>.md`.
- Lot 3-A2 : `notes` (ce qui n'est pas jugé, `reference_notes`) s'écrit en puces sous le titre ; un patron non jugé s'écrit « — » et « non jugé » dans le tableau (`_cell`, [activity.py:492](activity.py#L492), et `_found`). Sans `notes` et avec une référence complète, le Markdown est octet pour octet celui d'avant (vérifié sur données synthétiques).
- F29 (lot 3b) : à plusieurs cibles, `activity_curves` ajoute une colonne `target` en dernier aux courbes et aux contrôles (donc aux trois CSV) et nomme la cible dans `description` ; les points classés reçoivent `target` en première colonne (CLI `score`, étape `scores`). Une seule cible : colonnes d'avant.
- S44 (reprise du lot 3b) : `min_correlation` vient de `activity_curves` (`out["min_correlation"]`, celui de la cible : bloc `ecologie.activity` de `cibles.yaml`, sinon `activity.min_correlation`) ; `cli.activity` et l'étape `scores` le passent tel quel (avant : la configuration globale, la cible ignorée).
- Audit du 25/12/2026 : une corrélation vide s'écrit « r non calculable (cause) », avec l'alerte dès 3 points, sans alerte en dessous (`_correlation_line`, [activity.py:501](activity.py#L501)) ; `SPLIT_RULE` s'ajoute aux notes quand l'une d'elles parle de `activity.split_s` ; la figure se trace aussi par point (avant : `KeyError` sur la colonne `site`, et `--by mic_id` s'arrêtait sans rapport Markdown).

## Fonctions de `service.py` changées au lot 3-A2

#### `activity_curves(con, encoder_id, cfg, version="default", fusion=False, dataset=None, by="site", reference=None, include_suspect=False, target=None, method="logistic")` — [service.py:3548](../service.py#L3548)

- Quand : `kit <détecteur> activity` et l'étape `scores` de `kit <détecteur> pipeline` (lot 3-A1).
- Fait : charge la tête de la méthode (`load_head(…, method=method)`), prend son `threshold_id` (ou celui de la fusion, logistique seulement : `fusion=True` avec une autre méthode lève `ValueError` « --fusion : la fusion est enregistrée pour la logistique seulement »), lit les décisions (`detections_table`), trace les courbes, les confronte à `activity.reference` (lue par `cfg.get`, section facultative) et aux courbes numérisées.
- Renvoie : le dictionnaire d'avant (`encoder_id`, `target`, `head_version`, `threshold_id`, `detections`, `diel`, `seasonal`, `checks`, `correlations`), plus `method`, `notes` (`reference_notes`), `stem` (`activity_stem`) et `description` (« <enc> tête <v> » pour la logistique, « <enc> tête <méthode> <v> » sinon, « , jeu <jeu> » au besoin).
- Lot 4 de l'audit de portabilité (20/12/2026) (S51) : les décisions sans heure de début sont comptées (`undated`, `dated`), dites dans `notes` (donc dans le rapport Markdown) et, par groupe, dans la colonne `undated` des contrôles (`controles.csv`), où un site sans décision datée garde sa ligne ; aucune décision datée, ou des décisions sans heure et moins de `activity.min_dated` datées (20 par défaut) : `ActivityUnavailable`, rien n'est écrit (un corpus tout daté, même petit, est tracé comme avant). `cli.activity` le dit (code 1), l'étape `scores` le dit sans échouer, et elle écrit le nombre de décisions sans heure dans le journal.
- Lot 7 de l'audit de portabilité (20/12/2026) (S88) : passe les décisions par `hourly_detections` (modèle et seuil de la tête, ou de la fusion avec `fusion`) ; une note dit combien d'enregistrements ont été découpés et que l'unité est alors la tranche.
- Lot 10 de l'audit de portabilité (21/12/2026) : `activity_curves(…, exclude_learned=False)` compte les enregistrements appris par la tête (`learned`, et une note) et, avec `exclude_learned` (`kit … activity --sans-annotes`), les écarte des courbes (S108) ; avec `fusion`, le nom (`activity_stem(…, fusion=True)`) et la description disent « fusion » (S109).

#### `cluster_flags(cfg)` et `CLUSTER_FLAGS` — [service.py:2450](../service.py#L2450)

- Quand : par `run_clustering`, pour la colonne « signalée » du tableau des groupes.
- Renvoie : `CLUSTER_FLAGS` = `saturation`, `rain`, `muffled` ([service.py:2450](../service.py#L2450)), sans `muffled` si le détecteur garde les micros étouffés (`qc.excluding_flags` sans lui : Kwata, Gunshot, Rain) et sans un drapeau que `annotations.correspondances` lit comme une de ses cibles (Rain : `rain` → `pluie`, qui serait la cible elle-même). Blanci : les trois, comme avant.

#### `run_clustering(con, encoder_id, cfg, mode="c0", n=None, target=None)` — [service.py:2471](../service.py#L2471)

- Lot 3-A2 : en mode `c1`, `cluster.c1_site` vide (générique) ne passe plus `filters={"site": None}` mais aucun filtre : les positifs de tous les sites (avant, `None` ne filtrait déjà rien, mais un `c1_site: ""` aurait cherché un site vide et levé « aucun embedding ») ; la colonne « signalée » suit `cluster_flags(cfg)`.
- C1 à plusieurs cibles (S36, lot 3b) : les positifs d'une cible (`target`, obligatoire en C1), le résumé la nomme ; `cluster --cible`, fichiers `cluster_c1_<stock>_<cible>`. C0 ne lit pas de cible (`--cible` refusée).
