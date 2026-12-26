# Détecteurs

Le dépôt est un template de détecteurs bioacoustiques : un seul code (le paquet `kit`), un dossier par détecteur ici. A. blanci (`Blanci/`) est le cas d'étude d'origine.

Pour faire et utiliser son détecteur sans écrire de code, de l'installation aux points d'écoute où l'espèce est détectée : [guide de l'utilisateur](../documentation/guide-utilisateur.md), écrit pour un naturaliste.

## Ce qu'est un détecteur

Un détecteur, c'est un dossier `detecteurs/<Nom>/` qui reconnaît une ou plusieurs cibles (espèces, ou taxons au sens large : un genre, les coups de feu, la pluie) dans des enregistrements. Il contient :

- `cibles.yaml` : ses cibles, une liste (`espece`, `code`, `nom_court`, zones tampons, bloc `signal` : bande, durée des notes, rythme ; liste `synonymes` facultative : autres noms de la cible dans les tables reçues ; bloc `ecologie` facultatif : `peak_hours_local`, `activity`, `phenology` propres à la cible, qui remplacent ceux de `detecteur.yaml` pour son activité (courbes et seuil d'alerte `min_correlation` du rapport), sa phénologie (`select --method phenology --cible`, ou la liste des cibles du poste) et son minage « improbable »), au format de `Blanci/cibles.yaml`. Une clé inconnue est refusée. Un code de cible ne doit pas produire une étiquette hors cibles ni un drapeau (`rain`, `muffled`…), ni la pseudo-étiquette `edge`, ni une colonne de comptage déjà prise (`n_positive`, `n_windows`…) : `kit` le refuse et propose un autre code ;
- `detecteur.yaml` : ses réglages, par-dessus `config/default.yaml` (seulement ce qui change, chaque valeur avec sa source et sa limite) ;
- `README.md` : ses cibles et leurs sources, quoi déposer où, les clics, les contrôles retenus, les limites ;
- les cinq lanceurs en un clic (ci-dessous), en `.cmd` (Windows) et en `.command` (macOS, Linux) ;
- `audio/` et `annotations_recues/` : À DÉPOSER, les enregistrements (`audio/<jeu>/<site>/<micro>/*.wav`) et les bases annotées reçues (tables Raven, CSV, fichiers de réponses du poste `…_reponses.json`) ; le `LISEZMOI.md` de chacun dit quoi y mettre ;
- produits par la chaîne : `data/` (base SQLite, stocks d'embeddings, têtes, rapports) et `annotations/` (projet du poste d'annotation : en-tête, étiquettes, files d'écoute) ;
- `local.yaml`, facultatif : ce qui est propre à la machine pour ce détecteur.

Toute commande le nomme, en premier : `kit <détecteur> <commande>`, où `<détecteur>` est le nom de son dossier, casse ignorée (`kit kwata qc`, `kit blanci annotate`), ou un chemin de dossier. Une commande sans détecteur (`kit qc`) est refusée ; `kit --help` liste les détecteurs et les commandes, `kit <détecteur> detecteurs` les détecteurs et leurs cibles. Un dossier ne peut pas porter le nom d'une commande (`Qc`, `Score`…) : il serait refusé au chargement.

## Les huit détecteurs

| Dossier | Cibles (code) | Sources | État |
|---|---|---|---|
| `Blanci/` | Anomaloglossus blanci (`blanci`) | mesures publiées et annotations du stage | cas d'étude : base, stocks et têtes en service ; inventaire à la main ; `detecteur.yaml` et annotations dans le dépôt interne |
| `Surinamensis/` | Anomaloglossus surinamensis (`surinamensis`) | Fouquet et al. 2018 (n = 20) | réglages de départ, sans données |
| `Degranvillei/` | Anomaloglossus degranvillei (`degranvillei`) | Fouquet et al. 2018 (n = 2) | réglages de départ, sans données ; confiance faible |
| `Dewynteri/` | Anomaloglossus dewynteri (`dewynteri`) | Fouquet et al. 2018 (n = 3) | réglages de départ, sans données |
| `Espedeus/` | Pristimantis espedeus (`espedeus`) | Fouquet et al. 2013 (3 enregistrements) | réglages de départ, sans données |
| `Kwata/` | Ateles paniscus, le kwata (`kwata`) | aucune mesure de l'espèce : A. geoffroyi en proxy | jeux publics importés (147 enregistrements), 3 encodeurs passés, comparaison dans `documentation/tirs-pluie-kwata/comparaison/Kwata.md` ; données hors dépôt ; confiance faible |
| `Gunshot/` | coups de feu (`coup_de_feu`) | Katsis et al. 2022, Prince et al. 2019, Hedley et al. 2022 | jeux publics importés (11 487 enregistrements), 3 encodeurs passés, comparaison dans `documentation/tirs-pluie-kwata/comparaison/Gunshot.md` ; données hors dépôt |
| `Rain/` | pluie (`pluie` ; `rain` est déjà une classe et un drapeau) | Metcalf et al. 2020 (hardRain) | jeux publics importés (8 050 enregistrements), 3 encodeurs passés, comparaison dans `documentation/tirs-pluie-kwata/comparaison/Rain.md` ; données hors dépôt |

Contrôle du son étouffé (`muffled`) : il écarte les enregistrements pour les grenouilles (notes au-dessus de 2 kHz) ; il est calculé sans rien écarter pour les cibles basses (coups de feu, pluie, kwata, ce dernier à revoir). Détail et sources : le README et les commentaires de `cibles.yaml` de chaque dossier, et `documentation/biblio/etat-de-l-art-coups-de-feu-pluie-kwata.md` pour les trois cibles qui ne sont pas des grenouilles.

## Les cinq clics

Dans chaque dossier, double-cliquer (Windows : `.cmd` ; macOS : `.command`) :

1. `1_inventaire_qc` : inventaire de `audio/`, import de `annotations_recues/`, contrôles de qualité (`qc.checks`, `qc.exclude`), rapport d'inventaire (`kit <dossier> pipeline inventaire`) ;
2. `2_encodage_tetes` : encodage par les encodeurs de `pipeline.encoders` (Perch 2.0, BirdNET 2.4, BirdNET 3.0 final, AudioProtoPNet), par défaut des seuls enregistrements annotés, dont seules les fenêtres écoutées servent (`pipeline.encode: annotated`, n° 231), un sous-processus par encodeur relancé s'il plante ; puis benchmark des têtes comparées (`pipeline.heads`), avec la meilleure et la façon de la déployer, et entraînement des têtes qui scorent (`pipeline.score_heads`, défaut : logistic) (`pipeline encodage tetes`) ;
3. `3_scores` : encodage de ce qui manque au corpus entier (tout le corpus après un clic 2 en `pipeline.encode: annotated`, le reste d'un encodage inachevé en `all`), puis scores, points classés et activité de chaque tête de `pipeline.score_heads` ; un encodeur dont le corpus reste incomplet n'est pas scoré (`pipeline scores`) ;
4. `4_annoter` : poste d'annotation du détecteur dans le navigateur (`annotate`). Ouvert seul, il est sur http://localhost:8501 ; si une autre page tient déjà ce port (poste ou tableau d'un autre projet), il prend le port propre à son projet, toujours le même, écrit dans la fenêtre du lanceur. Deux projets s'ouvrent donc en même temps sans mêler leurs écoutes. Le navigateur garde le volume et le gain par adresse : ils sont à régler une fois pour chacune. `kit <détecteur> annotate --port N` impose un port, et le refuse s'il est pris. **Fermer l'onglet du navigateur en même temps que le lanceur** : un onglet resté ouvert sur 8501 passe tout seul au projet ouvert ensuite à cette adresse, avec l'annotateur déjà choisi, et les écoutes validées vont alors dans la base de ce second projet ;
5. `5_visualiser` : tableau de bord du détecteur dans le navigateur (`pipeline visualisation`, aussi `kit <détecteur> tableau`) : encodeurs comparés sur les mêmes enregistrements, têtes par encodeur, coût et stocks, licences, logits ; lecture seule ; même règle de port.

Chaque passage s'écrit dans `data/reports/pipeline.md` (réglages lus, résultats, échecs, durée) ; l'encodage de chaque encodeur dans `data/reports/pipeline/encodage_<nom>.log`. Une étape ou un encodeur qui échoue rend le code de sortie 1 sans arrêter les suivants ; un réglage faux (encodeur ou tête inconnus) arrête la commande avant toute étape, code 2. La machine est tenue éveillée de la première étape à la dernière : Windows et macOS, et Linux avec systemd (`systemd-inhibit`) ; ailleurs, une ligne le dit, désactiver alors la mise en veille ou lancer la commande sous `systemd-inhibit` (D21 de l'audit de portabilité). Pour voir ce qu'un clic ferait sans rien lancer : `kit <Nom> pipeline encodage tetes --dry-run`. Pour télécharger les poids des encodeurs une fois, avec un réseau : `kit <Nom> poids`.

Un lanceur retrouve seul son dossier (celui du fichier) et la racine du dépôt (deux niveaux au-dessus ; pour un détecteur copié hors de `detecteurs/`, disque de projet ou dépôt d'un partenaire, la variable d'environnement `KIT_DEPOT`, chemin du dépôt : sans elle, le lanceur le dit et sort en code 2), vérifie que [uv](https://docs.astral.sh/uv/getting-started/installation/) est installé, lance `uv run --project <dépôt> kit <dossier> …`, affiche le code de sortie, « Terminé » ou « Échec », et attend une touche. Les lanceurs sont identiques d'un dossier à l'autre, octet pour octet : aucun nom de détecteur n'y est écrit. Fins de ligne fixées par `.gitattributes` (`.cmd` en CRLF, `.command` en LF). Le bit exécutable des `.command` se pose au commit : `git update-index --chmod=+x detecteurs/<Nom>/*.command`.

## Un encodeur, une tête : le lanceur

Les clics font tous les encodeurs et toutes les têtes de la config. Pour un seul modèle de fondation, `scripts/lancer.py` (depuis la racine du dépôt) :

```powershell
uv run python scripts/lancer.py kwata perch_v2
uv run python scripts/lancer.py kwata perch_v2 logit
uv run python scripts/lancer.py kwata perch_v2 logistic
```

- sans action : encodage des fenêtres du benchmark par cet encodeur (le clic 2, réduit à lui) ;
- `logit` : encodage puis logits du modèle pour la cible, sans entraînement. Il faut que la cible nomme la classe du modèle dans son `cibles.yaml` (bloc `modeles_fondation` : `classe`, `variante`, `voisines`) et qu'un extracteur existe (Perch 2.0 seulement pour l'instant) ; sinon le lanceur refuse et dit pourquoi ;
- une tête (`logistic`, `svm_rbf`, `toutes`…) : ici l'encodeur désigne le stock d'embeddings du détecteur ; refus s'il n'existe pas. Benchmark en validation croisée par point, puis entraînement de la tête.

`--plan` montre ce qui serait fait sans rien lancer. Même journal, mêmes reprises et relances que les clics.

## Créer un détecteur

Une commande crée le dossier : `kit <Nom> nouveau --espece "<espèce>" [--code <code>]` (`--espece` et `--code` répétables, une cible par espèce ou taxon ; le code, préfixe des étiquettes, est tiré du nom s'il manque), ou `kit <Nom> nouveau --modele <détecteur>` pour reprendre les réglages (et, sans `--espece`, les cibles) d'un détecteur proche. Le nom ne peut pas être celui d'une commande (`kit` seul les liste) ni d'un détecteur existant, casse ignorée. La commande écrit `cibles.yaml` (avec le `nom_court` de chaque cible : seul un binôme latin est abrégé, « A. blanci » ; « Coup de feu » reste entier), `detecteur.yaml` (réglages commentés de `kit/modele/detecteur.yaml`, ou copie de ceux du modèle : sa section `paths` mise en commentaire, ses `annotations.correspondances` retirées quand les cibles changent, et ses réglages de terrain, enregistreurs, relevés, pistes, plan, heures de pic, signalés à revoir), `README.md`, les dix lanceurs et les `LISEZMOI.md` de `audio/` et `annotations_recues/`, puis vérifie que la configuration se charge : en cas d'erreur, aucun dossier ne reste. Elle ne copie jamais `data/`, `annotations/` ni `local.yaml`. Ensuite :

1. Relire `cibles.yaml` : nom court, bande et durées de chaque cible, avec leurs sources ; le code est choisi une fois pour toutes (le changer rendrait les étiquettes posées inconnues).
2. Relire `detecteur.yaml` : ce qui diffère de `config/default.yaml` (heure du site, contrôles, heures de pic, agrégation…), chaque valeur justifiée. Avec `--modele`, la commande signale ce qui est propre au modèle (jeux de l'inventaire, chemins, `pipeline.ingest`).
3. Compléter son `README.md` (cibles, sources, contrôles retenus, limites), puis vérifier : `kit <Nom> detecteurs` lit ses cibles, et le clic 1 sur un petit jeu d'essai.
4. Au premier commit : `git add detecteurs/<Nom>` puis `git update-index --chmod=+x detecteurs/<Nom>/*.command`.

Les lanceurs n'ont rien à changer : ils prennent le dossier où ils sont.

## Les couches de configuration

Fusionnées clé par clé, dans l'ordre (`kit/core/config.py`) :

1. `config/default.yaml` : générique, rien d'un détecteur, d'une région ni d'une machine ;
2. `detecteurs/<Nom>/detecteur.yaml` : les réglages du détecteur ;
3. `config/machine.yaml`, s'il existe (modèle `config/machine.example.yaml`) : les réglages de la machine communs à tous les détecteurs, surtout `paths.weights` (poids des encodeurs, partagés) et les options OpenVINO ;
4. le fichier de `--config`, sinon le fichier local du détecteur : `detecteurs/<Nom>/local.yaml` (modèle : `config/local.example.yaml`).

Les chemins relatifs de `paths` partent du dossier du détecteur (`paths.root` vide) : `audio/`, `data/db/detecteur.sqlite`, `data/embeddings/`… Des données rangées ailleurs se déclarent dans `local.yaml`, chemin par chemin, en absolu (Blanci, dont la base et les stocks sont sur les disques du stage), ou toutes d'un coup par une `paths.root` absolue : `audio/`, `data/db/`, `data/embeddings/`, rapports, têtes et logits passent sous elle (Gunshot, Rain et Kwata, sous `F:/data/detecteurs/<Nom>/` sur le PC du stage ; leurs jeux publics se refont ailleurs par `scripts/tirs_pluie_kwata/preparer_jeux.py`, voir `documentation/tirs-pluie-kwata/jeux-importes.md`). Même règle pour tous les détecteurs, sans cas à part (n° 228) : une base déclarée hors du dossier et introuvable (disque débranché) arrête les commandes sans être recréée, et un chemin écrit (base, stocks, rapports, têtes, logits) qui est celui d'un autre détecteur est refusé. Une `paths.root` relative du fichier de `--config` part du dossier de ce fichier (`anuraset/anuraset.yaml` : le data/ du dépôt, sous tout détecteur). Une valeur `null` garde celle d'en dessous ; `{}` la vide (`decision.prevalence: {}`, `openvino: {}`). Les noms de jeux, sites, micros et relevés écrits en chiffres se mettent entre guillemets (`site: "12"`), sinon la configuration est refusée ; les clés retirées (`benchmark.negatives_per_positive`…) et les clés inconnues (faute de frappe, mauvaise section) sont dites à chaque commande.

Pour sauvegarder, déplacer ou donner une base (autre disque, autre poste) : `kit <détecteur> copier-base <fichier ou dossier>`, qui la copie en un seul fichier vérifié, même poste ouvert. À la main : fermer d'abord toute commande du détecteur et le poste d'annotation, puis copier `detecteur.sqlite` avec ses fichiers `detecteur.sqlite-wal` et `detecteur.sqlite-shm` s'ils sont là. Après une commande coupée (fenêtre fermée, courant), les dernières écritures (inventaire, annotations importées, scores) peuvent n'être que dans le `-wal` : la base copiée seule s'ouvre sans erreur mais les perd (D17 de l'audit de portabilité). Une base se garde sur un disque local : sur un partage réseau, le journal de SQLite n'y vaut que pour une machine à la fois, ce que chaque commande rappelle (B35).

Chemins sous Windows : une partition du stock d'embeddings (`<paths.embeddings>/<stock>/<jeu>/<site>/<mois>.parquet`) ne peut dépasser 259 caractères sans `LongPathsEnabled` ; l'encodage le vérifie avant de commencer et demande un `paths.embeddings` plus court. Les noms de jeux et de sites (dossiers de `audio/`) ne peuvent contenir ni `/ \ : * ? " < > |` ni finir par un point ou une espace : l'inventaire les refuse (B32, B33).

## Points d'écoute réservés au test

Un détecteur qui a un plan de tirage (section `plan` de son `detecteur.yaml`) garde des points d'écoute pour le test. La liste est dans le fichier `plan.partition_file`, écrit une fois par `kit <détecteur> candidates --plan`. Dès que ce fichier existe, les commandes qui entraînent ou comparent des têtes à partir des écoutes (`train`, `retrain`, `benchmark`, `heads`, `baselines`, `fusion`, `fusion-bench`, `select`) écartent tous les enregistrements de ces points, même écoutés et même si aucun jeu gelé n'existe. Un message dit combien d'enregistrements écoutés sont écartés. Sans plan, ou tant que la partition n'est pas écrite, rien ne change.

Les autres commandes qui servent à choisir suivent la même règle. `ensemble --sources` refuse les scores rangés dans `data/reports/oof` qui ont utilisé le test, `benchmark-all` et l'onglet « Encodeurs comparés » du tableau les laissent de côté en le disant : il faut relancer leurs benchmarks. `qc-calibrate` et `prevalence` ne comptent pas les points de test. Chaque tête garde une marque de la garde. Sans elle, `score`, les points classés et `activity --sans-annotes` considèrent que la tête a appris le test.

Un point absent de la partition (campagne arrivée après le tirage, son de référence) reste à l'entraînement, sauf dans un site tenu à l'écart en entier. Pour lever la garde, par exemple pour rejouer un ancien modèle, écrire `hold_out_test: false` dans la section `plan` : le message prévient alors que le modèle ne pourra plus être jugé sur ces points. La garde ne crée pas de jeu gelé : pour juger une tête avec `kit <détecteur> evaluate --frozen`, il faut toujours geler (`kit <détecteur> freeze`). Un jeu gelé est relu à chaque `retrain`, qui s'en sert pour adopter ou non la nouvelle tête. Un test qui ne doit servir qu'une fois ne se gèle donc pas avant son jugement.

## Ce qui n'est jamais committé

Dans chaque dossier : `audio/` et `annotations_recues/` (sauf leurs `LISEZMOI.md`), `data/`, `local.yaml`, `annotations/a_envoyer/` (copie de qui annote, envoyée par mail). À la racine : `config/machine.yaml`. Les annotations exportées, la partition du plan, les files d'écoute, les corpus et les projets du poste (`annotations/*_annotes.csv`, `reannotations.csv`, `plan/`, `files_ecoute/`, `corpus_*/`, `projets/`) désignent des enregistrements réels : `.gitignore` les tient hors de ce dépôt public, à garder dans un dépôt privé. Le reste d'un dossier de détecteur (cibles, réglages, lanceurs, README, étiquettes et en-tête du projet d'annotation) se committe avec lui.
