# Commandes

`uv run kit <détecteur> [--config <fichier>] <commande>` : le détecteur d'abord, nom d'un dossier de `detecteurs/` (casse ignorée : `kit blanci qc`, `kit kwata annotate`) ou chemin de dossier ; une commande sans détecteur (`kit qc`) est refusée. `kit --help` liste les détecteurs et les commandes, `kit <détecteur> <commande> --help` les options de chacune. Sans `--config`, un détecteur lit le `local.yaml` de son dossier, Blanci (*A. blanci*) compris (n° 228).

## Template de détecteurs

- `nouveau` : crée le dossier d'un détecteur (`kit <Nom> nouveau --espece "<espèce>" [--code <code>]`, ou `--modele <détecteur>`) ; passe avant la recherche du détecteur, qui n'existe pas encore (`kit/lanceur.py`, `kit/nouveau.py`)
- `detecteurs` : les détecteurs de `detecteurs/`, leurs cibles, et celui de la commande
- `pipeline` : la chaîne en un clic (`inventaire`, `encodage`, `tetes`, `scores`, `visualisation` ; aucune étape : toutes), appelée par les lanceurs du dossier du détecteur ; `--dry-run` : le plan, sans rien écrire ni lancer, avec la commande `uv run kit …` de chaque encodage, à copier telle quelle ; journal : `<reports>/pipeline.md`
- `inventaire` : rapport d'inventaire du détecteur (`<reports>/inventaire.md`)
- `tableau` : tableau de bord du détecteur dans le navigateur (encodeurs comparés, têtes, coût et stocks, licences, logits ; lecture seule), comme le lanceur `5_visualiser`
- `import-annotations` : importe les tables Raven ou CSV déposées dans `annotations_recues/` (`--partiel`, `--annotateur`, `--dossier`) ; lit aussi les étiquettes d'Audacity et les CSV en UTF-16 ; une table `fichier,label` sans bornes vaut le fichier entier ; un chemin relatif doit désigner le même dossier qu'en base ; des homonymes se départagent par des colonnes `jeu`, `site`, `micro` ou par le dossier de la table (`annotations_recues/<jeu>/<site>/<micro>/`) ; une table de métadonnées (sans colonne de temps ni d'étiquette) est ignorée et dite ; les exports du poste (`extraits_annotes.csv`, `intervalles_annotes.csv`) posés à la racine sont laissés au clic 1 et à `import-labels` ; étiquettes : une cible notée douteuse (« ? », « douteux », « cf. ») devient `<code>_uncertain`, une étiquette inconnue `inconnu_<nom>`, toutes deux écartées de l'apprentissage ; `annotations.correspondances` peut viser un code de cible, `custom_<nom>` ou une étiquette hors cibles (`background`…) ; une correspondance fausse sort en une ligne, code 2
- `poids` : télécharge les poids des encodeurs de `pipeline.encoders` (`--encoder`), avant un encodage sans réseau ; dit quand le dossier des poids est propre au détecteur (ni `paths.weights` dans `config/machine.yaml`, ni `paths.models` réglé ailleurs ; sinon « paths.models sert de dossier des poids ») et les modèles rangés par Hugging Face hors de ce dossier, avec où les copier (`<paths.weights>/huggingface/hub`, pris comme cache s'il existe) ; les poids de Hugging Face déjà en cache des encodeurs bacpipe (AudioProtoPNet, Bird-MAE, ConvNeXt BirdSet, BioLingual) sont chargés sans interroger le site, une nouvelle révision n'est cherchée qu'avec `HF_HUB_OFFLINE=0`

## Données

- `ingest` : inventaire des enregistrements d'un dossier (`<jeu>/<site>/<micro>/…` ; une carte vidée à plat prend le jeu pour site et pour micro, pas un dossier pris hors de `<racine>/<jeu>` ; dossiers système d'un disque ignorés ; le micro est le dossier <micro>, ou la série GUANO avec `recorder.mic_from: serie`) ; dit les fichiers d'un format à convertir (`convertir`), les fichiers vides, les dossiers <micro> aux séries mêlées et les enregistrements sans site ou sans micro (sans micro : hors du classement des points ; sans site : jamais encodés)
- `convertir` : convertit en WAV les MP3, OGG, AIFF… que l'inventaire ne lit pas (décodage entier, origine gardée dans l'en-tête, drapeau `lossy_source`) ; l'original n'est jamais touché
- `qc` : contrôle audio de tout le corpus avant l'encodage (`--controles` : d'autres contrôles que `qc.checks`, pour ce passage ; les drapeaux de la base suivent ce passage, un contrôle absent n'y pose plus le sien, jusqu'au prochain `flag`, clic 1 ou `qc` sans option) ; dit les enregistrements étouffés écartés et les micros retenus étouffés à plus de 90 % ; un fichier dont la moitié de la f_e ne dépasse pas `qc.muffled_hf_hz` n'est jamais jugé étouffé
- `qc-calibrate` : mesure les seuils du contrôle qualité (à la coupure `qc.muffled_hf_hz` du détecteur, chaque fenêtre sur la piste de son enregistrement ; un stéréo n'est compté étouffé que si ses deux pistes le sont) ; sans aucune fenêtre étiquetée, dit d'annoter d'abord, code 1 ; les enregistrements introuvables ou illisibles sont comptés
- `flag` : recalcule les drapeaux d'enregistrement
- `status` : résumé de la base (enregistrements, drapeaux, labels). Comme toutes les commandes sauf `ingest` et `anuraset prepare` ou `campaign`, ne crée jamais de base : sans elle (inventaire pas fait, disque de la base débranché, lettre de lecteur absente), un message et le code 1
- `check-grid` : vérifie que les grilles de fenêtres gardent les notes entières
- `onsets` : débuts de notes par traitement du signal, sur la piste de chaque enregistrement (celle de l'encodage ; des débuts calculés sur une autre piste sont recalculés) ; un fichier dont la f_e est trop basse pour la bande de la cible reçoit 0 début de note et est compté à part
- `pistes` : enregistrements d'un stock encodés sur une autre piste que celle à lire (`--apply` : les retire) ; dit aussi les cibles tracées sur plusieurs pistes d'un enregistrement et les commentaires qui contredisent les intervalles

## Annotation

- `candidates` : file d'écoute (plan, hasard, enregistrements entiers, drapeau), écrite comme celle de `select` dans `<files>/<nom>/candidats.csv` avec son `LISEZMOI.md`, que le poste liste (`<files>` : `annotations/files_ecoute/` du détecteur, ou `paths.queues` ; sans `--name`, `<nom>` vaut `candidats_<AAAAMMJJ>`) ; `--force` ne remplace qu'une file écrite par `candidates`, jamais une file du plan, d'un tirage ou du poste ; `--plan` lit les deux jeux du plan dans `plan.jeux` (`points`, `stations`)
- `annotate` : poste d'annotation dans le navigateur
- `export-labels` : exporte ses annotations en CSV (dont `reannotations.csv`, les extraits réécoutés)
- `import-labels` : recharge des annotations exportées ailleurs (réponses `kit-reponses-1`, et `blanci-reponses-1` d'avant le template) ; dit les extraits coupés à la fin du fichier et les étiquettes inconnues du détecteur, rangées en `inconnu_<nom>` et écartées de l'apprentissage, comme dans une table reçue ; nomme les enregistrements qu'un commentaire reçu (« poubelle », « à supprimer ») écarte en entier
- `paquet` : paquet d'écoute pour un encadrant sans GitHub ni disques ; chaque candidat part avec l'extrait écouté au poste (l'enregistrement entier jusqu'à `selection.max_extract_s`, sa tranche au-delà, le candidat pour une file « plan ») ; la taille estimée est dite avant l'écriture et, au-delà de `--taille-max` Mo (défaut : `selection.max_package_mb`, 4 000), rien n'est écrit ; une limite mal écrite dans la configuration est une erreur qui nomme la clé ; `--projet` : files, étiquettes ajoutées et qualités d'un projet du poste
- `agreement` : accord entre deux annotateurs
- `select` : sélection de candidats (actif, positive mining, clusters, trous, négatifs difficiles ; `--method negative_mining --mode false_friends` part de tout négatif étiqueté hors du fond, `custom_…` compris, et avec `--cible` des positifs des autres cibles)
- `cluster` : clustering HDBSCAN des embeddings ; verdict C1 réussi, échoué, ou indécidable quand les positifs dépassent 1/`c1_min_enrichment` de l'échantillon (5 % : enrichissement hors d'atteinte, la précision du meilleur groupe est donnée) et que le meilleur groupe a une majorité de positifs (sinon échoué)
- `cluster-status` : avancement des groupes
- `cluster-label` : étiquette un groupe en bloc
- `clips-export` : extraits WAV d'une file, à écouter dans un autre logiciel, chacun sur la piste de son enregistrement (colonne `channel` du manifeste)

## Encodage

- `throughput` : débit, mémoire et dimension de chaque encodeur, mesurés à la f_e la plus fréquente du corpus du détecteur et projetés sur ses heures d'audio et sa part aux heures de pic (sans base : ceux d'A. blanci)
- `embed` : extrait les embeddings (reprenable) ; piste de chaque enregistrement aux seuils `qc` du détecteur ; un enregistrement sans la piste à lire (parc mixte) est compté « piste absente » et la commande sort en erreur ; dit aussi les enregistrements écartés par drapeau, les cibles au-dessus de la moitié de la f_e de l'encodeur et les positifs tracés sur des fichiers à f_e trop basse, les fichiers écartés faute de passe-bande possible en amont, les enregistrements sans site (sautés), et le nombre de fenêtres pour la durée médiane des enregistrements ; seuls les positifs écoutés ici (pas ceux d'une table externe) protègent d'un drapeau écartant ; un très long fichier (plus de 70 min à 48 kHz) est lu et encodé par tranches ; `--logits-only` complète les logits d'une classe ajoutée à `logit_classes` pour les enregistrements déjà dans le stock, sans toucher aux embeddings
- `tokens` : jetons pour la sonde attentive (`--upstream`, `--overlap` : ceux du stock d'embeddings, sinon le stock attendu est nommé) ; taille sur disque et mémoire d'une tête à jetons (≈ 3,4 fois le disque ; ≈ 1,6 fois au-delà de 1 Gio, les jetons restant alors sur disque) dites avant le calcul, et au-delà de la mémoire du poste ; écrits par lots ; un enregistrement introuvable sous `paths.raw` (dossiers de `audio.renamed` compris) arrête avant le calcul, en le nommant ; un encodeur sans jetons donne la liste de ceux qui en ont ; l'étape `tetes` les calcule quand `pipeline.heads` nomme une tête à jetons (pour un encodeur qui n'en a pas, BirdNET 2.4 ou 3.0.1, les têtes à jetons sont retirées et dites), `heads` et `benchmark` disent les fenêtres qui en manquent
- `pca` : variance perdue selon le nombre de dimensions gardées

## Têtes, détection

- `train` : entraîne la tête logistique et calibre son seuil (`--methods` : d'autres têtes déployables, même version ; `--cible` : une seule cible, sinon celles qui peuvent l'être, les autres sautées et dites)
- `score` : score toutes les fenêtres, décide par enregistrement (`--method` : une autre tête entraînée) ; dit combien des enregistrements décidés ont été appris par la tête ; points d'écoute dans `points_<stock>[_<méthode>|_fusion]_<v>.csv` (colonne `n_annotated`, « présence confirmée » là où la cible a été entendue) ; une tête apprise pour une autre cible que celle de `cibles.yaml` est refusée
- `retrain` : réentraîne la tête, l'adopte si elle n'est pas moins bonne sur le jeu gelé (plusieurs cibles : jugée et adoptée cible par cible) ; chaque tête de `pipeline.score_heads` (ou de `--methods`) est réentraînée, jugée et adoptée pour elle-même
- `fusion` : fusion tête + rythme + persistance ; dit le nombre de micros tirés, et « non jugé » plutôt que « significatif » sous 6 micros ; range le rayon des trous (`signal_processing.gap_radius_s`) et la tête de chaque autre encodeur : `score --fusion` refuse si elle a changé, et dit les enregistrements sans débuts de notes
- `prevalence` : part de positifs dans le stock (plusieurs cibles : une part par cible, à reporter dans `decision.prevalence: {<code>: …}` ; `--cible`) ; `--sources random,audit,external` pour une campagne tirée au hasard mais annotée ailleurs (prévient : le kit ne sait pas comment elle a été tirée)
- `freeze` : gèle des enregistrements en jeu de test (bilan par cible, `n_<code>`)

## Benchmarks

- `baselines` : références sans encodeur, sur la piste de chaque enregistrement (`--channels` : d'autres pistes, ex. « 0,1 ») ; le rapport rappelle que les baselines d'énergie supposent une note brève, et la largeur des templates tient dans la fenêtre
- `benchmark` : compare les encodeurs
- `heads` : compare les têtes (`--methods classiques` ou `toutes` : les têtes du template, avec `benchmark.n_boot` ≈ 10 × 2M/α pour Holm)
- Un seul point (hydrophone unique, AudioMoth seul, clips vidés à plat) : `train`, `heads`, `benchmark`, `baselines` et l'étape `tetes` jugent par enregistrement et disent « évaluation intra-point, pas hors site » ; `heads` y dit R19, R20, R21 et R37 sans objet (leur « micro » est alors l'enregistrement, ils effacent le signal), et un seul enregistrement annoté demande d'en annoter un autre
- `heads-curve` : performance selon le nombre d'annotations du point ou site jugé (`--by point` ou `--by site` ; il faut au moins deux unités) ; un écart n'est dit significatif (« * ») que par un test de permutation des signes corrigé de Holm sur têtes × k, donc jamais sous 6 unités (le rapport le dit quand il en faut davantage : 11 pour 48 comparaisons) ; la figure ne trace que les k atteints par toutes les unités, le rapport dit les autres
- Plusieurs cibles : `benchmark`, `heads`, `heads-curve`, `evaluate`, `benchmark-all`, `baselines`, `upstream-bench`, `detector-bench` et `ensemble --concat` jugent une cible à la fois (`--cible`, sinon chaque cible l'une après l'autre, rapports suffixés par la cible) ; `ensemble --sources` refuse des sources de cibles différentes ; `cluster --mode c1` prend `--cible`
- `fusion-bench` : compare les fusions (intervalles par micro, comme `fusion`) ; sans débuts de notes (`onsets` jamais lancé), saute upstream et parallel et le dit
- `ensemble` : combine plusieurs modèles ; rapport `ensemble[_<cible>]_<empreinte des sources>` (deux ensembles ne s'écrasent plus)
- `sources` : contenu du stock de scores hors-fold
- `upstream-bench` : portes du traitement du signal en amont ; le rapport dit l'hypothèse « note brève » des portes en bande ; la comparaison réentraînée juge la porte du stock (à plusieurs cibles, une cible suffit) et tire des micros
- `detector-bench` : détecteurs audio (intervalles par micro ; seuil choisi sur les autres folds pour un détecteur qui apprend)
- `benchmark-all` : tout, sur les mêmes enregistrements
- `evaluate` : évaluation par sites tenus à l'écart (`--holdout kaw`, ou `2026/kaw` pour le site d'un seul jeu) ou folds par point (site/micro, préfixé du jeu quand le même couple revient dans plusieurs jeux) ; `--frozen last --method <tête>` juge une autre tête que la logistique sur le jeu gelé
- `activity` : courbes d'activité journalières et saisonnières (`--method` : celles d'une autre tête) ; les décisions sans heure de début sont comptées à part, et, s'il y en a, sous `activity.min_dated` décisions datées rien n'est tracé ; un fichier plus long que `activity.split_s` (1 h) compte par tranches d'une heure datées ; `--sans-annotes` écarte les enregistrements appris par la tête ; `--fusion` écrit `activite_<stock>_fusion_<v>`

## Scripts (tout détecteur)

- `scripts/lancer.py <détecteur> <encodeur> [logit|<tête>]` : un encodeur, ses logits ou une tête par la chaîne ; `--config <fichier>` remplace le `local.yaml` du détecteur (autre base, autre chevauchement), passé à la chaîne et à l'extracteur des logits
- `scripts/tirs_pluie_kwata/preparer_jeux.py` : range des jeux publics annotés (lien dur, empreinte, nom refait, `annotations_recues/<jeu>.csv`, provenance) ; `--projet Gunshot|Rain|Kwata` (recettes), ou `--manifeste <csv> --detecteur <d>` pour une autre cible (colonnes `fichier, jeu, site, micro, label`, et `debut, fin, base`) ; `--ecrire-manifeste <dossier>` écrit celui d'une recette ; doublons aux étiquettes contraires écartés, noms en collision suffixés, rien d'effacé à blanc
- `scripts/tirs_pluie_kwata/comparer.py --detecteur <d>` : concurrents sur les jeux importés ; plusieurs cibles : un rapport par cible (`<nom>_<code>.md`), ou celle de `--cible` ; `--sortie` (défaut : `<rapports>/comparaison/<nom>.md`, `documentation/tirs-pluie-kwata/comparaison/` pour Gunshot, Rain, Kwata) ; provenance des jeux déclarée dans `annotations.provenances` du `detecteur.yaml`
- `scripts/tirs_pluie_kwata/tirer_files.py --detecteur <d> --plans <json>` : files tirées sur les logits Perch du détecteur (base, stock du manifeste des logits, dossier de l'extracteur, files et plans du détecteur ; `--stock`, `--logits`, `--db`, `--dossier`, `--tirages`, `--exclure` pour les changer)
- `scripts/tirs_pluie_kwata/explorer_logits.py --detecteur <d>` : premier regard sur ces logits (dossier de l'extracteur par défaut)
- `scripts/verification/tirage_verification.py <nom> --n <n> --detecteur <d>` : extraits déjà écoutés à faire vérifier ; hors Blanci, toutes les sources sauf `flag` et tous les annotateurs par défaut
- `scripts/modeles/comparer.py` : propre à Blanci (registre, test_v1, BlanciNet), refusé ailleurs

## AnuraSet (archivé)

- `anuraset prepare`, `anuraset profile`, `anuraset benchmark`, `anuraset heads`, `anuraset campaign` (espèces cherchées près de la bande et de la durée de note de la première cible du détecteur)
