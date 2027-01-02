# Commandes

`uv run kit <détecteur> [--config <fichier>] <commande>` : le détecteur d'abord, nom d'un dossier de `detecteurs/` (casse ignorée : `kit blanci qc`, `kit kwata annotate`) ou chemin de dossier ; une commande sans détecteur (`kit qc`) est refusée. `kit --help` liste les détecteurs et les commandes, `kit <détecteur> <commande> --help` les options de chacune. Sans `--config`, un détecteur lit le `local.yaml` de son dossier, Blanci (*A. blanci*) compris (n° 228).

Deux variables d'environnement, lues au démarrage du kit, changent l'endroit où il cherche ; donner des chemins complets :

- `KIT_PROJETS` : le dossier des projets, à la place de `detecteurs/` (il ne s'y ajoute pas ; `nouveau` y crée les siens) ;
- `KIT_MACHINE` : le fichier de réglages du poste, à la place de `config/machine.yaml` ; un fichier absent est ignoré sans message.

## Template de détecteurs

- `nouveau` : crée le dossier d'un détecteur (`kit <Nom> nouveau --espece "<espèce>" [--code <code>]`, ou `--modele <détecteur>`) ; passe avant la recherche du détecteur, qui n'existe pas encore (`kit/lanceur.py`, `kit/nouveau.py`)
- `detecteurs` : les détecteurs de `detecteurs/`, leurs cibles, et celui de la commande
- `pipeline` : la chaîne en un clic (`inventaire`, `encodage`, `tetes`, `scores`, `visualisation` ; aucune étape : toutes), appelée par les lanceurs du dossier du détecteur ; `--dry-run` : le plan, sans rien écrire ni lancer, avec la commande `uv run kit …` de chaque encodage, à copier telle quelle ; journal : `<reports>/pipeline.md`
- `inventaire` : rapport d'inventaire du détecteur (`<reports>/inventaire.md`)
- `tableau` : tableau de bord du détecteur dans le navigateur (encodeurs comparés, têtes, coût et stocks, licences, logits ; lecture seule), comme le lanceur `5_visualiser`
- `import-annotations` : importe les tables Raven ou CSV déposées dans `annotations_recues/` (`--partiel`, `--annotateur`, `--dossier`) ; `--relire` reprend les tables déjà importées qui se lisent autrement depuis (correspondance ou cibles cherchées ajoutées, table corrigée : bornes, bande, piste, ligne ajoutée ou retirée ; le bilan les signale et donne la commande), jamais un enregistrement réécouté au poste ni un enregistrement que la table ne cite plus (dit) ; sans `--annotateur`, une table déjà importée garde celui de son premier import, sinon « externe » ; lit aussi les étiquettes d'Audacity et les CSV en UTF-16 ; une table `fichier,label` sans bornes vaut le fichier entier ; un chemin relatif doit désigner le même dossier qu'en base ; des homonymes se départagent par des colonnes `jeu`, `site`, `micro` ou par le dossier de la table (`annotations_recues/<jeu>/<site>/<micro>/`) ; une table de métadonnées (sans colonne de temps ni d'étiquette) est ignorée et dite ; les exports du poste (`extraits_annotes.csv`, `intervalles_annotes.csv`) posés à la racine sont laissés au clic 1 et à `import-labels` ; étiquettes : une cible notée douteuse (« ? », « douteux », « cf. ») devient `<code>_uncertain`, une étiquette inconnue `inconnu_<nom>`, toutes deux écartées de l'apprentissage ; `annotations.correspondances` peut viser un code de cible, `custom_<nom>` ou une étiquette hors cibles (`background`…) ; une correspondance fausse sort en une ligne, code 2 ; à plusieurs cibles, le bilan dit les cibles cherchées des extraits ajoutés et les clés d'`annotations.cibles_cherchees` qui n'ont servi à aucune table
- `poids` : télécharge les poids des encodeurs de `pipeline.encoders` (`--encoder`), avant un encodage sans réseau ; dit quand le dossier des poids est propre au détecteur (ni `paths.weights` dans `config/machine.yaml`, ni `paths.models` réglé ailleurs ; sinon « paths.models sert de dossier des poids ») et les modèles rangés par Hugging Face hors de ce dossier, avec où les copier (`<paths.weights>/huggingface/hub`, pris comme cache s'il existe) ; les poids de Hugging Face déjà en cache des encodeurs bacpipe (AudioProtoPNet, Bird-MAE, ConvNeXt BirdSet, BioLingual) sont chargés sans interroger le site, une nouvelle révision n'est cherchée qu'avec `HF_HUB_OFFLINE=0`

## Données

- `ingest` : inventaire des enregistrements d'un dossier (`<jeu>/<site>/<micro>/…` ; une carte vidée à plat prend le jeu pour site et pour micro, pas un dossier pris hors de `<racine>/<jeu>` ; dossiers système d'un disque ignorés ; le micro est le dossier <micro>, ou la série GUANO avec `recorder.mic_from: serie`) ; dit les fichiers d'un format à convertir (`convertir`), les fichiers vides, les dossiers <micro> aux séries mêlées, un jeu dont les en-têtes sont à un autre fuseau que celui déclaré et les enregistrements sans site ou sans micro (sans micro : hors du classement des points ; sans site : jamais encodés)
- `convertir` : convertit en WAV les MP3, OGG, AIFF… que l'inventaire ne lit pas (décodage entier, origine gardée dans l'en-tête, drapeau `lossy_source`) ; M4A, AAC et WMA aussi si ffmpeg est sur la machine (dans le PATH, ou `uv run --with imageio-ffmpeg kit <détecteur> convertir …`), sinon comptés ; l'original n'est jamais touché ; sans ffmpeg, Windows sait décoder des M4A : `scripts/etude_kwata/decoder_m4a.ps1` (plus bas) les écrit en WAV dans un autre dossier
- `qc` : contrôle audio de tout le corpus avant l'encodage (`--controles` : d'autres contrôles que `qc.checks`, pour ce passage ; les drapeaux de la base suivent ce passage, un contrôle absent n'y pose plus le sien, jusqu'au prochain `flag`, clic 1 ou `qc` sans option) ; dit les enregistrements étouffés écartés et les micros retenus étouffés à plus de 90 % ; un fichier dont la moitié de la f_e ne dépasse pas `qc.muffled_hf_hz` n'est jamais jugé étouffé ; au-delà de deux pistes, étouffé veut dire toutes ; `qc.muffled_hf_hz` changé : tout est remesuré, une fois
- `qc-calibrate` : mesure les seuils du contrôle qualité, sans les points d'écoute de test du plan (à la coupure `qc.muffled_hf_hz` du détecteur, chaque fenêtre sur la piste de son enregistrement ; un fichier n'est compté étouffé que si toutes ses pistes le sont, hors pistes muettes) ; `--grille` : essaie d'autres réglages du son étouffé (référence et h de la carte CUSUM, coupure du rapport) sur les écoutes du détecteur, dit celui qui retient le plus d'étouffés sans toucher un enregistrement à cibles, à lancer pour un autre enregistreur que les Song Meter de l'ONF (demande des enregistrements étiquetés `artefact_muffled`) ; sans aucune fenêtre étiquetée, dit d'annoter d'abord, code 1 ; les enregistrements introuvables ou illisibles sont comptés
- `flag` : recalcule les drapeaux d'enregistrement
- `status` : résumé de la base (enregistrements, drapeaux, labels). Comme toutes les commandes sauf `ingest` et `anuraset prepare` ou `campaign`, ne crée jamais de base : sans elle (inventaire pas fait, disque de la base débranché, lettre de lecteur absente), un message et le code 1
- `copier-base` : copie la base du détecteur dans un seul fichier (`kit <détecteur> copier-base <fichier .sqlite ou dossier existant>`), pour la sauvegarder, la déplacer ou la donner ; prend les écritures encore dans son `-wal`, même poste ouvert ou encodage en cours, vérifie la copie, ne remplace jamais un fichier
- `rattacher` : dossier de site ou de micro renommé après l'inventaire : rattache ses écoutes, embeddings et scores au nouveau nom et retire les doubles ; essai à blanc sans `--apply` ; `--dossier` et `--vers` pour confirmer un renommage
- `check-grid` : vérifie que les grilles de fenêtres gardent les notes entières
- `onsets` : débuts de notes par traitement du signal, sur la piste de chaque enregistrement (celle de l'encodage ; des débuts calculés sur une autre piste sont recalculés) ; un fichier dont la f_e est trop basse pour la bande de la cible reçoit 0 début de note et est compté à part ; les fichiers sont cherchés comme par `embed`, autres disques branchés compris
- `pistes` : enregistrements d'un stock encodés sur une autre piste que celle à lire (`--apply` : les retire) ; dit aussi les cibles tracées sur plusieurs pistes d'un enregistrement, ou hors de celle qui est encodée par majorité, et les commentaires qui contredisent les intervalles

## Annotation

- `candidates` : file d'écoute (plan, hasard, enregistrements entiers, drapeau), écrite comme celle de `select` dans `<files>/<nom>/candidats.csv` avec son `LISEZMOI.md`, que le poste liste (`<files>` : `annotations/files_ecoute/` du détecteur, ou `paths.queues` ; sans `--name`, `<nom>` vaut `candidats_<AAAAMMJJ>`) ; `--force` ne remplace qu'une file écrite par `candidates`, jamais une file du plan, d'un tirage ou du poste ; `--plan` lit les deux jeux du plan dans `plan.jeux` (`points`, `stations`)
- `annotate` : poste d'annotation dans le navigateur
- `export-labels` : exporte ses annotations en CSV (dont `reannotations.csv`, les extraits réécoutés)
- `import-labels` : recharge des annotations exportées ailleurs (réponses `kit-reponses-1`, et `blanci-reponses-1` d'avant le template) ; dit les extraits coupés à la fin du fichier et les étiquettes inconnues du détecteur, rangées en `inconnu_<nom>` et écartées de l'apprentissage, comme dans une table reçue ; nomme les enregistrements qu'un commentaire reçu (« poubelle », « à supprimer ») écarte en entier ; saute et compte une ligne dont l'identifiant et le chemin ne désignent pas à coup sûr le même enregistrement (dossier renommé ici et ligne écrite sous l'ancien nom, nom resservi) ; compte et annonce « À VÉRIFIER » les extraits dont l'enregistrement est déduit : identifiant absent de la base (d'après le chemin ou l'empreinte), ou rangé ici sous un autre dossier
- `paquet` : paquet d'écoute pour un encadrant sans GitHub ni disques ; chaque candidat part avec l'extrait écouté au poste (l'enregistrement entier jusqu'à `selection.max_extract_s`, sa tranche au-delà, le candidat pour une file « plan ») ; la taille estimée est dite avant l'écriture et, au-delà de `--taille-max` Mo (défaut : `selection.max_package_mb`, 4 000), rien n'est écrit ; une limite mal écrite dans la configuration est une erreur qui nomme la clé ; la page dit à l'encadrant, pendant qu'il l'écrit, quand son commentaire (« poubelle », « à supprimer »…) écarte tout l'enregistrement ; `--projet` : files, étiquettes ajoutées, qualités et (plusieurs cibles) cibles cherchées d'un projet du poste
- `agreement` : accord entre deux annotateurs
- `select` : sélection de candidats (actif, positive mining, clusters, trous, négatifs difficiles ; `--method negative_mining --mode false_friends` part de tout négatif étiqueté hors du fond, `custom_…` compris, et avec `--cible` des positifs des autres cibles)
- `cluster` : clustering HDBSCAN des embeddings ; verdict C1 réussi, échoué, ou indécidable quand les positifs dépassent 1/`c1_min_enrichment` de l'échantillon (5 % : enrichissement hors d'atteinte, la précision du meilleur groupe est donnée) et que le meilleur groupe a une majorité de positifs (sinon échoué)
- `cluster-status` : avancement des groupes
- `cluster-label` : étiquette un groupe en bloc ; refusé, en une ligne, si le groupe n'est pas homogène ou, à plusieurs cibles, si une de ses écoutes ne les cherchait pas toutes ; `--force` passe outre et le note dans chaque label (`forced`)
- `clips-export` : extraits WAV d'une file, à écouter dans un autre logiciel, chacun sur la piste de son enregistrement (colonne `channel` du manifeste)

## Encodage

- `throughput` : débit, mémoire et dimension de chaque encodeur, mesurés à la f_e la plus fréquente du corpus du détecteur et projetés sur ses heures d'audio et sa part aux heures de pic (sans base : ceux d'A. blanci)
- `embed` : extrait les embeddings (reprenable) ; piste de chaque enregistrement aux seuils `qc` du détecteur ; un enregistrement sans la piste à lire (parc mixte) est compté « piste absente » et la commande sort en erreur ; dit aussi les enregistrements écartés par drapeau, les cibles au-dessus de la moitié de la f_e de l'encodeur et les positifs tracés sur des fichiers à f_e trop basse, les fichiers écartés faute de passe-bande possible en amont, les enregistrements sans site (sautés), et le nombre de fenêtres pour la durée médiane des enregistrements ; seuls les positifs écoutés ici (pas ceux d'une table externe) protègent d'un drapeau écartant ; un très long fichier (plus de 70 min à 48 kHz) est lu et encodé par tranches ; `--logits-only` complète les logits d'une classe ajoutée à `logit_classes` pour les enregistrements déjà dans le stock, sans toucher aux embeddings
- `tokens` : jetons pour la sonde attentive (`--upstream`, `--overlap` : ceux du stock d'embeddings, sinon le stock attendu est nommé) ; taille sur disque et mémoire d'une tête à jetons (≈ 3,4 fois le disque ; ≈ 1,6 fois au-delà de 1 Gio, les jetons restant alors sur disque) dites avant le calcul, et au-delà de la mémoire du poste ; écrits par lots ; un enregistrement introuvable, sous `paths.raw` (dossiers de `audio.renamed` compris) comme sur les autres disques branchés, arrête avant le calcul, en le nommant ; un encodeur sans jetons donne la liste de ceux qui en ont ; l'étape `tetes` les calcule quand `pipeline.heads` nomme une tête à jetons (pour un encodeur qui n'en a pas, BirdNET 2.4 ou 3.0.1, les têtes à jetons sont retirées et dites), `heads` et `benchmark` disent les fenêtres qui en manquent
- `pca` : variance perdue selon le nombre de dimensions gardées

## Têtes, détection

- `train` : entraîne la tête logistique et calibre son seuil (`--methods` : d'autres têtes déployables, même version ; `--cible` : une seule cible, sinon celles qui peuvent l'être, les autres sautées et dites) ; dit une cible dont des écoutes précèdent la première annotation : ajoutée depuis, elle demande `cherchee_depuis: AAAA-MM-JJ` dans `cibles.yaml`, sinon ces écoutes comptent comme ses négatifs
- `score` : score toutes les fenêtres, décide par enregistrement (`--method` : une autre tête entraînée) ; dit combien des enregistrements décidés ont été appris par la tête ; points d'écoute dans `points_<stock>[_<méthode>|_fusion]_<v>.csv` (colonne `n_annotated`, « présence confirmée » là où la cible a été entendue ; avec `points: {verified_negative: true}`, un enregistrement écouté en entier sans la cible ne laisse plus son point « à vérifier », colonne `n_verified_negative`) ; une tête apprise pour une autre cible que celle de `cibles.yaml` est refusée
- `retrain` : réentraîne la tête, l'adopte si elle n'est pas moins bonne sur le jeu gelé (plusieurs cibles : jugée et adoptée cible par cible ; après le passage d'une cible à plusieurs, ou l'inverse, comparée à la tête adoptée avant, qui ne score plus ; si la nouvelle n'est pas adoptée, le verdict dit ce que `score` prend) ; chaque tête de `pipeline.score_heads` (ou de `--methods`) est réentraînée, jugée et adoptée pour elle-même
- `fusion` : fusion tête + rythme + persistance ; dit le nombre de micros tirés, et « non jugé » plutôt que « significatif » sous 6 micros ; range le rayon des trous (`signal_processing.gap_radius_s`) et la tête de chaque autre encodeur : `score --fusion` refuse si elle a changé, et dit les enregistrements sans débuts de notes, un rayon des trous changé depuis, et une fusion d'avant ce contrôle qu'il ne peut pas vérifier
- `prevalence` : part de positifs dans le stock, sans les points d'écoute de test du plan (plusieurs cibles : une part par cible, à reporter dans `decision.prevalence: {<code>: …}` ; `--cible`) ; `--sources random,audit,external` pour une campagne tirée au hasard mais annotée ailleurs (prévient : le kit ne sait pas comment elle a été tirée) ; sans `--encoder` (grille de 3 s), nomme les stocks dont la fenêtre est autre
- `freeze` : gèle des enregistrements en jeu de test (bilan par cible, `n_<code>`)
- `seuil` : compromis du seuil par enregistrement ou par extrait (`--unite`), rappel et fausses alertes hors-fold selon l'exigence ; lecture seule, à reporter dans `decision` du detecteur.yaml
- `elusion-tirage` : tire au hasard, par strate de score, des enregistrements ou des points d'écoute-jours que le modèle écarte (`--unite`), et écrit la file avec la règle de décision (`--rappel-min` ou `--manques-max`) ; ne réécrit jamais une file
- `elusion-bilan` : une fois la file écoutée, unités manquées, rappel, intervalle à 95 % et verdict ; écrit `elusion_<nom>.md` et `.csv` dans les rapports

## Benchmarks

- `baselines` : références sans encodeur, sur la piste de chaque enregistrement (`--channels` : d'autres pistes, ex. « 0,1 ») ; le rapport rappelle que les baselines d'énergie supposent une note brève (si elle ne tient pas, son continu ou note longue, `band_level`, le niveau médian en bande, est jugée aussi), et la largeur des templates tient dans la fenêtre ; un enregistrement introuvable arrête avant la lecture, en le nommant (de même pour `upstream-bench` et `detector-bench`)
- `benchmark` : compare les encodeurs
- `heads` : compare les têtes (`--methods classiques` ou `toutes` : les têtes du template, avec `benchmark.n_boot` ≈ 10 × 2M/α pour Holm)
- Un seul point (hydrophone unique, AudioMoth seul, clips vidés à plat) : `train`, `heads`, `benchmark`, `baselines` et l'étape `tetes` jugent par enregistrement et disent « évaluation intra-point, pas hors site » ; `heads` y dit R19, R20, R21 et R37 sans objet (leur « micro » est alors l'enregistrement, ils effacent le signal), et un seul enregistrement annoté demande d'en annoter un autre
- `heads-curve` : performance selon le nombre d'annotations du point ou site jugé (`--by point` ou `--by site` ; il faut au moins deux unités) ; un écart n'est dit significatif (« * ») que par un test de permutation des signes corrigé de Holm sur têtes × k, donc jamais sous 6 unités (le rapport le dit quand il en faut davantage : 11 pour 48 comparaisons) ; la figure ne trace que les k atteints par toutes les unités, le rapport dit les autres
- Plusieurs cibles : `benchmark`, `heads`, `heads-curve`, `evaluate`, `benchmark-all`, `baselines`, `upstream-bench`, `detector-bench` et `ensemble --concat` jugent une cible à la fois (`--cible`, sinon chaque cible l'une après l'autre, rapports suffixés par la cible) ; `ensemble --sources` refuse des sources de cibles différentes ; `cluster --mode c1` prend `--cible`, `select` aussi pour les méthodes qui lisent une cible (dont `gaps`, scores et labels) ; le tableau de bord compare les encodeurs d'une cible choisie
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
- `scripts/tirs_pluie_kwata/preparer_jeux.py` : range des jeux publics annotés (lien dur, empreinte, nom refait, `annotations_recues/<jeu>.csv`, provenance) ; `--projet Gunshot|Rain|Kwata` (recettes), ou `--manifeste <csv> --detecteur <d>` pour une autre cible (colonnes `fichier, jeu, site, micro, label`, et `debut, fin, base`) ; `--ecrire-manifeste <dossier>` écrit celui d'une recette ; `--duree-fixe <jeu>=<secondes>` recoupe à cette durée les clips plus longs d'un jeu dont la durée seule sépare la cible du fond (vietnam : 3) ; M4A, AAC et WMA décodés si ffmpeg est là, sinon `--decodes <dossier>` prend les WAV du même nom déjà décodés (`scripts/etude_kwata/decoder_m4a.ps1`) ; doublons aux étiquettes contraires écartés, noms en collision suffixés, rien d'effacé à blanc
- `scripts/tirs_pluie_kwata/corriger_bases.py` : corrige les points et les étiquettes d'une base de jeux publics déjà importée, sans réencoder ; `produire --projet Gunshot|Rain|Kwata --sortie <dossier>` écrit la table des corrections, `appliquer --projet <Nom> --corrections <table> --copie <base à créer>` les pose sur une copie, jamais sur la base d'origine ; la mise en place se fait à la main, dans l'ordre donné par `documentation/tirs-pluie-kwata/jeux-importes.md`
- `scripts/tirs_pluie_kwata/mesurer_ecart.py --projet <Nom> --copie <base corrigée> --sortie <dossier>` : ce que les corrections de `corriger_bases.py` changent aux mesures de Perch 2.0 ; bases lues seulement
- `scripts/tirs_pluie_kwata/comparer.py --detecteur <d>` : concurrents sur les jeux importés ; plusieurs cibles : un rapport par cible (`<nom>_<code>.md`), ou celle de `--cible` ; une cible en échec est dite, les autres sont faites, code 1 ; `--sortie` (défaut : `<rapports>/comparaison/<nom>.md`, `documentation/tirs-pluie-kwata/comparaison/` pour Gunshot, Rain, Kwata) ; provenance des jeux déclarée dans `annotations.provenances` du `detecteur.yaml`
- `scripts/tirs_pluie_kwata/tirer_files.py --detecteur <d> --plans <json>` : files tirées sur les logits Perch du détecteur (base, stock du manifeste des logits, dossier de l'extracteur, files et plans du détecteur ; `--stock`, `--logits`, `--db`, `--dossier`, `--tirages`, `--exclure` pour les changer)
- `scripts/tirs_pluie_kwata/explorer_logits.py --detecteur <d>` : premier regard sur ces logits (dossier de l'extracteur par défaut)
- `scripts/tirs_pluie_kwata/estimer.py [--cible coup_de_feu|pluie|kwata] [--palier 50|100]` : une fois les files écoutées, prévalence, précision et rappel du score de Perch 2.0, corrigés du tirage, avec intervalles à 95 % (Clopper–Pearson par strate, combinés par simulation) ; base ouverte en lecture seule ; ne conclut rien s'il manque une écoute et dit lesquelles ; `--annotateur`, `--sans-qualite egout` (pluie sans l'égouttement), `--nom`, `--db`, `--tirages`, `--sortie` (défaut : `rapports/tirs-pluie-kwata/estimations/`)
- `scripts/tirs_pluie_kwata/simuler_estimateurs.py` : contrôle du précédent sur des corpus inventés, dont la vérité est connue : combien de fois l'intervalle la contient (`--tirages`, `--n-sim`, `--graine` ; moins d'une minute)
- `scripts/faune_connue/croiser.py cherche "singe hurleur"` : un encodeur a-t-il déjà une classe pour cette espèce de Guyane ? Sans réseau ni poids ; `bilan` : les totaux ; `table --poids <dossier des encodeurs>` : refait la table ; explications dans `documentation/faune-connue-des-encodeurs.md`
- `scripts/faune_connue/recolter.py --sortie <dossier>` : relit les listes publiques d'espèces de Guyane (réseau nécessaire, 20 min)
- `scripts/guides_ecoute/` : images, planches et PDF des guides d'écoute (`documentation/guides-ecoute/`) ; les sons sont lus et jamais copiés ; le PDF demande Edge ; `pieges.py` (formes que Perch note haut) lit les enregistrements et les sorties de Perch de Blanci, en lecture seule
  - `tirs.py choisir|figures|pdf`, et `tirs.py ecouter E3` pour entendre un extrait
  - `pluie.py images|reponses|pdf`, `pluie.py ecouter planche 3`, et `pluie.py choisir --scores <table> --mesures <table>` pour refaire le choix des exemples
  - `kwata.py --sons <dossier des sons>`, puis `kwata.py --pdf`
  - `grenouilles.py textes|images|pdf|marges`, et `grenouilles.py ecouter planche 3` ; chants de synthèse, aucun son réel
- `scripts/modeles/fiches_projets.py --donnees <dossier des bases> [--verifier]` : fiches des modèles de Gunshot, Rain et Kwata (`documentation/modeles/projets/`) ; `--verifier` n'écrit rien et sort en code 1 au premier écart ; `--sans-donnees` : sans le disque des données ; `mesures_projets.py` fait ses calculs
- `scripts/modeles/hors_publication.py --donnees <dossier des bases> [--corrections <dossier>]` : ce que valent ces modèles dans une publication jamais apprise ; à lancer avant le précédent
- `scripts/verification/tirage_verification.py <nom> --n <n> --detecteur <d>` : extraits déjà écoutés à faire vérifier ; hors Blanci, toutes les sources sauf `flag` et tous les annotateurs par défaut
- `scripts/modeles/comparer.py` : propre à Blanci (registre, test_v1, BlanciNet), refusé ailleurs

## Études des autres projets (janvier 2027)

Elles portent sur Gunshot, Rain, Kwata et leurs jeux publics, et sur les quatre grenouilles sans annotation. Certaines lisent aussi des données réelles de Blanci : `pluie_mesures.py --source Blanci`, `etiquettes_base.py`, `inj_fonds.py`, `fc_encoder.py`, `vol_encoder.py`, `bruit_terrain.py`, `guyane.py` et `covariable.py --detecteur blanci` ; les étapes qui les suivent, comme `covariable_etude.py`, relisent les tables qu'ils ont écrites. Leurs sorties détaillées situent des enregistrements réels : elles restent dans `rapports/` et ne se publient pas. Toutes ces études lisent les bases et les stocks sans y écrire ; seul `chercher.py` ajoute une file d'écoute au projet qu'on lui donne. Les tableaux vont dans `rapports/swarm-janvier/` (non versionné) ou dans le dossier `resultats/` de l'étude. Les lancer dans l'ordre, par `uv run --no-sync python scripts/<dossier>/<script>`. Durées relevées les 01 et 02/01/2027 sur un seul ordinateur, souvent chargé.

- `scripts/signal_tirs/` : le traitement du signal aide-t-il Perch 2.0 à trouver les tirs ? (aucun gain démontré) ; `tirs_descripteurs.py` (environ 23 min), `tirs_perch.py` (environ 10 min), `tirs_etude.py`, `tirs_apres_coup.py`, `tirs_figures.py` (quelques minutes en tout) ; résultats dans `RAPPORT.md`
- `scripts/signal_pluie/` : reconnaître la pluie sans réseau de neurones, et le prix d'un filtre ; `pluie_mesures.py --source Rain|Gunshot|Kwata|Blanci` (12, 9, 2 et 2 min), qui calcule aussi le niveau entre 0,6 et 1,2 kHz, puis `pluie_etude.py` (5 à 6 min) et `pluie_figures.py` ; résultats dans `RAPPORT.md`
- `scripts/etude_kwata/` : ce que les sons publics d'atèles permettent de conclure ; `decoder_m4a.ps1 -Source <dossier> -Sortie <dossier>` (M4A en WAV avec Windows seul, sans ffmpeg), `audit.py`, `encoder.py perch|birdnet`, `etiquettes.py`, `confusions.py instants|especes|stocks`, `effectifs.py` ; résultats dans `RAPPORT.md`
- `scripts/grenouilles_sans_annotation/` : réglages des quatre grenouilles sans son, essayés sur des chants de synthèse ; `chants.py` fabrique ces chants d'après les mesures publiées (partie commune, sans commande, reprise par `temoin_templates/` et `guides_ecoute/`) ; `essai_reglages.py confusion|bruit|temperature|reverberation|pulsation|lecture` (1 à 4 min), `classes_encodeurs.py --poids <dossier>` (les espèces que nomment les encodeurs), `etiquettes_base.py --base <base.sqlite>` ; un essai de réglage, pas une mesure de détection
- `scripts/banc_projets/` : encodeurs × têtes sur les jeux publics des trois projets ; règles dans `PROTOCOLE.md`, pas encore de résultats rédigés ; `projets.py` est leur partie commune
  - `extraire_projets.py --projet Gunshot [--bandes]` : range sur le PC les fenêtres étiquetées, les embeddings et les logits ; **à lancer avant la plupart des études qui suivent**
  - `banc_projets.py --projet Gunshot --etat` : ce qui est fait et ce qui reste ; sans `--etat`, calcule (`--projet Tous --processus 4`), très long, avec reprise
  - `analyser_projets.py --projet Gunshot [--tirages 2000]` : tableaux de ce qui est déjà calculé
  - `puissance_projets.py --projet Kwata` : le plus petit écart d'AP que les jeux permettent de voir, par simulation
- `scripts/seuils_projets/` : quel seuil pour les tirs, la pluie et le kwata ; résultats dans `RAPPORT.md` ; `regles.py` est la partie commune ; `points_savane.py` donne les cinq vrais points du jeu savane, à tirer entiers dans toute étude des tirs
  - `seuil_budget.py scores.parquet --colonne score --budget 100 [--liste a_ecouter.csv]` : **utile hors de l'étude** ; donne le seuil qui signale le nombre d'extraits qu'on veut bien écouter, et leur liste ; aucune étiquette nécessaire
  - `scores.py --projet Gunshot` : scores de chaque publication écartée à son tour
  - `guyane.py --donnees <dossier des bases> --base <base de Blanci>` : combien de passages un seuil signalerait dans notre corpus, sans dire s'ils sont justes
  - `mesurer.py --projet Gunshot [--donnees <dossier des bases>]` : ce que chaque règle promet et ce qu'elle tient
  - `figure.py` : la figure du rapport
- `scripts/ecoute_guidee/` : comment choisir les cent premières écoutes d'un projet neuf (simulation) ; résultats dans `RAPPORT.md` ; `regles.py` contient les onze façons de choisir
  - `simuler.py --terrain belize [--controle] [--minutes 8]` : rejoue les premières écoutes, avec reprise
  - `resumer.py` : tableaux et figure ; refuse de conclure s'il manque un essai
- `scripts/nouvelle_cible/` : chercher un son nouveau à partir de quelques exemples ; mode d'emploi dans `documentation/nouvelle-cible.md` ; `recherche.py` est la partie commune
  - `chercher.py <projet> --nom tour1` : **utile hors de l'étude** ; écrit une file d'écoute dans le projet, une part cherchée et une part au hasard ; `chercher.py <projet> bilan --nom tour1` dit ce que l'écoute a donné
  - `rejouer.py premier --projet Gunshot`, puis `rejouer.py second --projet Gunshot --methode <méthode>` : juge la recherche sur des jeux dont on connaît les réponses
  - `resumer.py` : tableaux et décisions, dans `resultats/`
- `scripts/erreurs_projets/` : étiquettes douteuses des jeux publics ; résultats dans `RAPPORT.md` ; aucune étiquette n'est changée
  - `scores_hors_jeu.py --projet Kwata` : scores de dix modèles qui n'ont pas appris le jeu jugé
  - `etiquettes_douteuses.py --projet Kwata` : les étiquettes que tous les modèles contredisent
  - `page_reecoute.py --projet Kwata` : page locale de 40 extraits au plus à réécouter, à ouvrir dans Edge
  - `bilan_reecoute.py --reponses <fichier.json>` : ce que disent les réponses téléchargées de la page ; n'écrit rien
  - `essai_page.py --page <index.html> --images <dossier>` : contrôle automatique de la page ; demande Playwright, qui n'est pas une dépendance du dépôt (`uv run --no-sync --with playwright python …`)
- `scripts/covariable_pluie/` : un nombre « pluie » à côté de chaque son, sans rien écarter ; mode d'emploi dans `README.md`, résultats dans `RAPPORT.md`
  - `covariable.py --detecteur <nom ou dossier> --sortie <dossier> [--source auto|rain|niveau|deux]` : **utile hors de l'étude** ; écrit la table, rien dans la base
  - `covariable_etude.py [--projets Kwata]` : le score des détecteurs bouge-t-il avec ce nombre ?
- `scripts/injection_fond_guyane/` : tirs et cris publics ajoutés par calcul au fond sonore de nos sites ; résultats dans `RAPPORT.md` ; `inj_commun.py` est la partie commune ; dans l'ordre :
  - `inj_fonds.py choisir`, puis `stock`, puis `audio --minutes 8` : choisit et lit les fonds, points d'écoute de test écartés d'abord
  - `inj_cibles.py tirs|kwata` : découpe les sons publics
  - `inj_melanger.py tirs|kwata` : mélange à chaque niveau et encode avec Perch 2.0, avec reprise
  - `inj_tetes.py tirs|kwata` : note les mélanges avec la régression logistique
  - `inj_analyser.py` (3 min) et `inj_figures.py` (20 s) : tableaux et figures
- `scripts/portee_detecteurs/` : à quelle distance un tir ou un cri d'atèle serait retrouvé, en ordre de grandeur ; résultats dans `RAPPORT.md` ; demande les sorties de l'étude précédente ; `portee_modele.py` contient la physique
  - `portee_mesurer.py kwata|tirs` (3 et 13 min) : filtre les sons comme le ferait la forêt et les note, avec reprise
  - `portee_calculer.py` (5 min) : distances, poids de chaque hypothèse, fourchette et figure
- `scripts/fenetres_chevauchantes/` : faut-il des fenêtres qui se chevauchent pour les sorties directes de Perch ? (non) ; résultats dans `RAPPORT.md` ; `fc_commun.py` est la partie commune
  - `fc_encoder.py preparer`, puis `tirs`, `kwata`, `fond` et `fond_1s` (`--minutes 8`) : encode à toutes les positions, avec reprise ; `preparer`, `fond` et `fond_1s` relisent le son d'enregistrements réels de Blanci, et les fichiers écrits portent leurs numéros et leurs points d'écoute
  - `fc_analyser.py` et `fc_figure.py` : tableaux, puis figure
- `scripts/robustesse_enregistreur/` : de combien changent les notes quand l'enregistreur change ; résultats dans `RAPPORT.md` ; `rob_alterations.py` contient les altérations
  - `rob_encoder.py --projet Gunshot [--limite 5]` : altère et encode les sons, avec reprise
  - `rob_analyser.py noter --projet Gunshot`, puis `rob_analyser.py comparer` : notes, puis tableaux et figure
- `scripts/volume_avant_perch/` : faut-il ramener les sons au même volume avant Perch ? (non, le kit ne change pas) ; résultats dans `RAPPORT.md` ; `vol_niveaux.py` contient les façons de régler le volume
  - `vol_encoder.py --lot <lot> [--jumelles] [--minutes 9]` : encode les sons au volume réglé, avec reprise ; un des lots lit des enregistrements réels de Blanci
  - `vol_analyser.py` : tableaux et figure
- `scripts/sorties_birdnet/` : sorties directes de BirdNET comparées à celles de Perch pour un premier tri ; résultats dans `RAPPORT.md`
  - `extraire.py tetes`, puis `controle`, `stock` et `audio --projet Gunshot --minutes 9` : calcule les sorties de BirdNET
  - `comparer.py` : tableaux, sans rien apprendre
- `scripts/temoin_templates/` : détecter en cherchant la ressemblance avec quelques exemples ; résultats dans `RAPPORT.md` ; `mesure.py` est la partie commune
  - `temoin.py --exemples exemples.csv --sons sons.csv --bande 300 5300 --sortie scores.csv` : **utile hors de l'étude** ; note des sons d'après leurs ressemblances avec les exemples
  - `ateles.py`, `tirs.py correlations` puis `tirs.py scores`, `chants_synthese.py` : les trois essais, avec reprise
  - `analyser.py` : tableaux, verdict et figure
- `scripts/tete_partant_de_perch/` : une tête qui part de la réponse de Perch ; résultats dans `RAPPORT.md` ; `tete_perch_modele.py` contient le calcul ; dans l'ordre :
  - `tete_perch_donnees.py --projet Gunshot` : prépare les données et contrôle Perch
  - `tete_perch_etude.py --projet Gunshot`, puis `--bilan` : les candidats, une publication tenue à l'écart à la fois
  - `tete_perch_courbe.py --projet Gunshot [--jeu savane]`, puis `--bilan` : combien de sons du lieu il faut, avec reprise
  - `tete_perch_figure.py` : la figure du rapport
- `scripts/tete_et_effectif/` : pourquoi une tête baisse ailleurs quand on écoute davantage ; résultats dans `RAPPORT.md` ; `tete_effectif_modele.py` contient les réglages essayés
  - `tete_effectif_etude.py --terrain <terrain> [--apres-coup|--echanges|--reserve] [--minutes 9]` : les essais, avec reprise
  - `tete_effectif_bilan.py`, puis `tete_effectif_figure.py` : tableaux, puis figure
- `scripts/plan_suivi_tirs/` : combien d'enregistreurs et de semaines pour suivre la chasse (simulation) ; résultats dans `RAPPORT.md`
  - `plan_tirs.py` (environ 15 min ; `--n 200` pour un essai rapide, `--seulement zeros` pour un seul tableau)
  - `plan_figure.py` : la figure du rapport
- `scripts/plan_suivi_kwata/` : combien de points d'écoute, de jours et d'écoutes pour le kwata (simulation) ; résultats dans `RAPPORT.md` ; `modele.py` et `occupation.py` contiennent les calculs
  - `simuler.py` (environ 20 min ; `--etape` refait un seul tableau)
  - `figure.py` : la figure du rapport
- `scripts/plan_suivi_grenouilles/` : où, quand et combien enregistrer pour les quatre grenouilles sans son ; résultats dans `RAPPORT.md`, une feuille de terrain par espèce dans `feuilles/` ; `modele.py` contient les calculs
  - `bruit_terrain.py --base <base.sqlite> --partition <partition_v1.csv> --audio <racine> --detail <dossier>` : bruit de la forêt dans la bande de chaque chant ; la variable d'environnement `KIT_DETECTEUR=blanci` doit être posée ; `--detail` situe des enregistrements réels et ne se publie pas
  - `calculer.py` (environ une minute) : tableaux et figures
- `scripts/tirs_entre_micros/` : ne compter qu'une fois un tir entendu par plusieurs micros ; résultats dans `RAPPORT.md` ; `regrouper.py` contient la méthode
  - `savane.py` (1 à 3 min) : essai sur de vrais tirs publics
  - `simuler.py [--semaines 5]` (environ 20 min sans l'option) : semaines inventées dont la vérité est connue, avec reprise
  - `figure.py` : la figure du rapport

## AnuraSet (archivé)

- `anuraset prepare`, `anuraset profile`, `anuraset benchmark`, `anuraset heads`, `anuraset campaign` (espèces cherchées près de la bande et de la durée de note de la première cible du détecteur)
