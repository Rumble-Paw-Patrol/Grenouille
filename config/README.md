# Config

Les réglages et les chemins d'accès aux données, lus en couches par `kit/core/config.py` (`load_config`), chacune fusionnée clé par clé par-dessus la précédente :

1. `default.yaml` : la configuration par défaut, générique (rien d'un détecteur, d'une région ni d'une machine) ;
2. `detecteurs/<Nom>/detecteur.yaml` : les réglages du détecteur choisi (`kit <Nom>` ; il n'y a pas de détecteur par défaut) ;
3. `machine.yaml`, s'il existe : les réglages de la machine communs à tous les détecteurs (poids des encodeurs partagés `paths.weights`, OpenVINO) ;
4. le fichier passé à `kit <détecteur> --config mon_fichier.yaml <commande>`, sinon le fichier local du détecteur s'il existe (`detecteurs/<Nom>/local.yaml`). `--config` remplace le fichier local, il ne s'y ajoute pas.

Les chemins relatifs de `paths` partent de `paths.root`, elle-même relative au dossier du détecteur (vide : ce dossier), pour tous les détecteurs, Blanci compris (n° 228). Des données rangées ailleurs (disque externe, autre dossier de la machine) se déclarent chemin par chemin, en absolu, dans le `local.yaml` du détecteur. Une racine qui mène à celle du dépôt, ou un chemin écrit (base, stocks, rapports, têtes) qui est celui d'un autre détecteur, est refusé au chargement.

- `default.yaml` : la configuration par défaut, générique.
- `machine.example.yaml` : modèle de `machine.yaml` (ignoré par git).
- `local.example.yaml` : modèle du fichier propre à une machine d'un détecteur (où sont ses données). À copier en `detecteurs/<Nom>/local.yaml`, ignoré par git et pris d'office s'il existe.

Sections lues par la chaîne en un clic (`kit <détecteur> pipeline`, `kit/pipeline.py`) ; chaque détecteur les reprend dans son `detecteur.yaml` :

- `pipeline` : `ingest` (`auto` : chaque sous-dossier de `paths.raw` est un jeu inventorié au clic 1 ; `off` : rien, Blanci), `encoders` (encodés au clic 2 ; un nom absent de `encoders.models` arrête la commande, code 2), `encode` (`annotated`, défaut : les seules fenêtres du benchmark au clic 2, le reste du corpus au clic 3 ; `all` : tout au clic 2, et le clic 3 finit un corpus inachevé, encodage en échec ou interrompu ; dans les deux modes, un encodeur dont le corpus reste incomplet n'est pas scoré), `heads` (têtes COMPARÉES par le benchmark, groupes `classiques` et `toutes` admis ; vide : la liste de `kit <détecteur> heads` ; un groupe demande `benchmark.n_boot` ≈ 10 × 2M/α, Holm sur M comparaisons), `score_heads` (têtes ENTRAÎNÉES et qui scorent, déployables seulement ; défaut `[logistic]`). Ces listes s'écrivent `[a, b]` ; une chaîne `a, b` est découpée aux virgules ; une tête inconnue (faute de frappe) arrête la commande, code 2, `score_encoders` (encodeurs scorés au clic 3 ; vide : `encoders`), `retries` (relances d'un encodeur qui plante, défaut 2 : règle de `scripts/encodage/encode_modele.ps1`, seul compte un échec rapide, essai de moins de 10 min, et un essai plus long remet le compte à zéro ; abandon quand les échecs rapides d'affilée dépassent `retries`, soit 3 comme le .ps1 ; 0 : aucune relance ; plafond de 50 essais). Pendant toute la chaîne (clics 1 à 3 : encodage, benchmark et entraînement des têtes, scores), la machine est tenue éveillée, écran compris (Windows : le PC du stage n'a que la veille moderne S0, où l'écran éteint endort la machine). Les sous-processus d'encodage n'ont pas `HF_HUB_OFFLINE=1`, à la différence de `scripts/encodage/encode_modele.ps1` : un détecteur neuf doit pouvoir télécharger ses poids ; sans réseau, lancer d'abord `kit <détecteur> poids` sur une machine connectée.
- `annotations.correspondances` : étiquettes des tables reçues (`annotations_recues/`) à lire comme une cible ou une classe, en plus des noms des cibles (`kit/inputs/externes.py`) ; vide par défaut.
- `inventaire.datasets` : jeux du rapport d'inventaire (`kit/exploration/inventaire.py`) ; `null` : tous ceux de la base. Blanci : `["2023", "2026"]`.

Les cibles d'un détecteur ne sont plus ici : elles sont dans `detecteurs/<Nom>/cibles.yaml` (celles d'A. blanci dans `detecteurs/Blanci/cibles.yaml`, ex-`config/cible.yaml`).

## Seuil de décision (section `decision`, n° 229)

Chaque tête entraînée (`kit <détecteur> train`, clic 2) et chaque fusion (`kit <détecteur> fusion`) reçoit un seuil, choisi sur ses scores hors-fold : le plus grand rappel dont la précision attendue atteint le plancher. La règle est la même pour tous les encodeurs ; la valeur du seuil est propre à chaque stock et à chaque tête. Chaque `detecteur.yaml` écrit ses valeurs, avec leur justification :

- `min_precision` : le plancher, fixé par l'usage du détecteur. 0,1 quand chaque détection est vérifiée à l'oreille (file hebdomadaire du §6 : Blanci, Essai, les quatre grenouilles, Gunshot, Kwata) ; 0,8 pour Rain, covariable prise telle quelle (précision de hardRain sur un tirage aléatoire).
- `prevalence` : la part de fenêtres positives du stock, un nombre ou une valeur par encodeur (`{birdnet: 0.004, perch_v2: 0.006}` ; `kit <détecteur> prevalence --encoder <stock>` la mesure sur la grille de cet encodeur). `null` (les neuf détecteurs aujourd'hui) : la précision est lue à la part de positifs du jeu annoté, qui dépend de l'effort d'annotation, pas du stock.
- `min_likelihood_ratio` (2) : un plancher sous la prévalence est tenu sans rien trier. Il est relevé jusqu'à ce que le seuil exige un rapport de vraisemblance TPR/FPR d'au moins 2.
- `min_positives` (30) : en dessous de 30 enregistrements positifs, le seuil est dit provisoire ; il l'est aussi quand la précision hors-fold (seuil choisi sans le micro jugé) a sa borne haute sous le plancher. Le seuil reste appliqué.

Le clic 2 affiche, pour chaque tête : le seuil, le plancher effectif et la prévalence lue, le rappel et la précision hors-fold avec leurs intervalles (bootstrap des micros), l'effectif, le statut (fiable, PROVISOIRE, INATTEIGNABLE) et ses raisons. `benchmark.precisions` reste la liste des précisions où les rapports de benchmark lisent le rappel.
