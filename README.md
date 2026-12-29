# Grenouille — template de détecteur bioacoustique, et son cas d'étude : *Anomaloglossus blanci* dans un paysage sonore guyanais

Grenouille est un template de détecteur bioacoustique : un seul code (le paquet `kit`) et un dossier par détecteur sous `detecteurs/`, qui reconnaît une ou plusieurs cibles (espèces, taxons, ou sons comme les coups de feu et la pluie) dans des enregistrements de terrain, de l'inventaire de l'audio jusqu'au score par point d'écoute, avec un poste d'annotation dans le navigateur. Tout ce qui est propre à une cible (bande, durée des notes, rythme, heures de pic, contrôles retenus) se règle dans le dossier de son détecteur ; les valeurs données plus bas entre parenthèses sont celles d'*A. blanci*.

Le cas d'étude, et l'origine du projet : un stage à l'Office National des Forêts de Guyane (15/09/2026 → 14/03/2027). *Anomaloglossus blanci* est une minuscule grenouille micro-endémique du quart Nord-Est de la Guyane et en danger d'extinction. Elle chante une note de 0,09 s environ, en moyenne toutes les 1,4 secondes dans une bande de fréquences saturée par d'autres espèces (4.4 - 5.5 kHz). L'ONF et ses partenaires ont posé des enregistreurs en forêt (107 973 enregistrements de 2 min, environ 3 593 h, multi-sites ; base au 24/11/2026) ; le projet cherche un **détecteur qui fonctionne sur de nouveaux points d'écoute** encore jamais écoutés, qu'un naturaliste utilise **sans écrire de code** et que l'ONF peut réentraîner seul.

Le paquet Python s'appelle `kit`, la commande aussi : `kit <détecteur> <commande>`, le détecteur d'abord (`uv run kit blanci qc`, `uv run kit kwata annotate`) ; `uv run kit --help` liste les détecteurs et les commandes.

## Pour les encadrants : par où commencer

**[Tableau de bord](https://claude.ai/artifact/DLfBZopGjpLyJPBi9ViLi8)** (page claude.ai, accès sur invitation) : c'est le plus utile pour avoir une vision globale du projet et pour suivre mon avancement en temps réel, je mets à jour la page tous les jours avec mes travaux récents.

**Ce README.md** : j'y détaille la structure du projet, à quoi sert chaque dossier etc etc

**Les README.md de chaque dossier** : Plus précis que le readme global du projet, spécifique à chaque dossier.

## Structure du dépôt

```
Grenouille/
├── kit/                  -> le code : un dossier par étape de la chaîne (voir ci-dessous)
├── config/               -> les réglages génériques et chemins d’accès aux données (default.yaml), les modèles des réglages de la machine (machine.example.yaml) et du fichier local d'un détecteur (local.example.yaml)
├── detecteurs/           -> un dossier par détecteur (Blanci : le cas d'étude d'origine) : ses cibles (cibles.yaml : une ou plusieurs espèces ou taxons, code des étiquettes, zones tampons de chacune), ses réglages (detecteur.yaml) et les réglages de son projet d'annotation (annotations/ ; les annotations et les files d'écoute n'y sont pas publiées) ; `kit <détecteur> <commande>` travaille sur l'un d'eux, `kit <nom> nouveau` en crée un
├── scripts/              -> les scripts d'encodage, de contrôle qualité et des études
├── anuraset/             -> tout ce qui concerne le pré-benchmark AnuraSet
└── documentation/
    ├── regularizations/  -> le catalogue exhaustif des régularisations envisageables, 85 au total (R1 à R85)
    ├── biblio/           -> la bibliographie commentée
    ├── prez/             -> les présentations de suivi (.pptx)
    ├── encodeurs/        -> ce qu'il y a à savoir sur les encodeurs du projet
    └── commandes/        -> le glossaire des commandes python du projet
```

### Le code : le paquet `kit/`

La chaîne, telle qu'elle est dessinée sur le tableau de bord : du fichier audio au score par point d'écoute, puis la boucle d'annotation qui revient aux têtes.

```
Inventaire ─> Contrôle qualité ─> Traitement du signal* ─> Encodage
                                                              │
     ┌────────────────────────────────────────────────────────┘
     ▼
   Têtes ──────────> Fusion* ────────> Score et agrégation ─> Évaluation
     ▲                                          │
     │                                          ▼
Réentraînement <─ Poste d'annotation <─ File de vérification

* facultatif : seulement si besoin
```

| Étape | Ce qu'elle fait | Code | Commandes |
|---|---|---|---|
| Inventaire | range chaque enregistrement en base avec sa campagne, son site, son micro et son heure | `inputs/ingest.py` | `ingest`, `flag`, `status` |
| Contrôle qualité | une passe sur tout le corpus avant l'encodage : écarte les fichiers cassés, silencieux, hors relevé, au son étouffé (les contrôles qui écartent se choisissent par détecteur ; un fichier à plusieurs pistes n'est étouffé que si toutes le sont) | `inputs/qc.py` | `qc` |
| Traitement du signal* | filtre la bande de chaque cible (A. blanci : 4,4–5,5 kHz), repère les fenêtres candidates et mesure le rythme du chant (A. blanci : une note de 0,09 s toutes les 1,2 à 1,9 s), sans apprentissage (Gunshot et Rain, cibles sans rythme, le coupent) | `heads/signal_processing.py` | `onsets` |
| Encodage | un encodeur pré-entraîné et gelé (Perch, BirdNET…) résume chaque fenêtre en un vecteur (embedding), et en jetons pour les têtes qui les lisent | `embedding/` | `embed`, `tokens` |
| Têtes | une petite couche posée sur les embeddings donne un score par fenêtre : prototypes, régression logistique, sondes sur les jetons | `heads/` | `train`, `heads`, `heads-curve` |
| Fusion* | combine plusieurs têtes, ou une tête et le traitement du signal | `combination/` | `fusion`, `fusion-bench`, `ensemble` |
| Score et agrégation | passe de la fenêtre à l'enregistrement puis au point d'écoute, avec un seuil par tête (et son stock d'embeddings) et par cible, le même pour tous les sites ; courbes d'activité | `results/` | `score`, `activity` |
| Évaluation | AP et rappel par enregistrement, sur des points d'écoute tenus à l'écart et sur le jeu de test gelé | `evaluation/` | `evaluate`, `freeze`, `benchmark` |
| File de vérification | choisit quoi faire écouter : plan de tirage pour le premier lot, puis apprentissage actif (incertains, meilleurs scores, hasard…) | `annotation/selection.py` | `select`, `candidates` |
| Poste d'annotation | écoute dans le navigateur, spectrogramme zoomable, chant délimité à la souris | `annotation/app.py` | `annotate`, `clips-export` |
| Réentraînement | apprend une nouvelle tête sur tous les labels, l'adopte seulement si elle n'est pas moins bonne sur le jeu gelé | `service.py` | `retrain` |

Hors de la chaîne : `core/` (réglages, base de données, lecture de l'audio), `exploration/` (fonctions et graphiques d'exploration), `tableau/` (tableau de bord), `application/` et `naturaliste/` (les deux applications ci-dessous), `nouveau.py` et `modele/` (création d'un détecteur).

La commande `kit <détecteur> <commande>` (`lanceur.py`, puis `cli.py`) donne accès à toutes les étapes. Quelques emplacements sont réservés pour plus tard : réglage fin des encodeurs, distillation, modèle maison, export ONNX.

## Template de détecteurs

Le dépôt est un template de détecteur bioacoustique, dont *A. blanci* est le cas d'étude : un dossier par détecteur sous `detecteurs/` (cibles, réglages, audio et annotations reçues), et cinq lanceurs en un clic par dossier (inventaire et contrôles, encodage et têtes, scores, annotation, visualisation), qui appellent `uv run kit <dossier du détecteur> …` (la forme de toutes les commandes : `kit <détecteur> <commande>`) : `pipeline <étapes>` pour les clics 1, 2, 3 et 5, `annotate` pour le clic 4. Mode d'emploi, création d'un détecteur et liste des détecteurs : **[detecteurs/README.md](detecteurs/README.md)**. Guide pas à pas pour un naturaliste, sans écrire de code : **[documentation/guide-utilisateur.md](documentation/guide-utilisateur.md)**.

**Application (prototype)** : `Application.cmd` (Windows) ou `Application.command` (macOS, Linux), à la racine du dépôt, ouvre dans le navigateur la même chaîne page par page : projets, données et contrôles, annotation, encodage, têtes, scores, visualisation. Chaque page montre ses choix, attend une validation, les écrit dans le `detecteur.yaml` du projet, puis lance le calcul dans un processus à part qu'on peut suivre et arrêter. Fiche : [kit/application/FONCTIONS.md](kit/application/FONCTIONS.md).

**Application pour les naturalistes (prototype)** : `kit/naturaliste/Ouvrir.cmd` (Windows) ou `Ouvrir.command` (macOS, Linux) ; `Ouvrir les exemples` l'ouvre sur des projets inventés, fabriqués au premier lancement. Trois onglets : la carte des points d'écoute, avec la fiche de chaque point et l'écoute guidée ; l'analyse d'un dossier d'enregistrements, sans réencoder ce qui l'a déjà été ; les modèles, à comparer, nommer et réentraîner. Un projet cherche un ou plusieurs sons : une espèce, des coups de feu, la pluie. Un point sans détection n'est jamais dit « absent », et aucun score des enregistrements réservés à l'évaluation n'est affiché. Guide illustré : [documentation/guide-naturalistes.md](documentation/guide-naturalistes.md) ; cahier des charges, et ce qui s'en écarte : [documentation/application-cahier-des-charges.md](documentation/application-cahier-des-charges.md) ; outil, pour qui entretient le dépôt, qui fabrique un dossier Windows s'ouvrant sans installation (essayé sur un seul ordinateur ; aucun dossier n'est distribué à ce jour) : [scripts/paquet_naturalistes/README.md](scripts/paquet_naturalistes/README.md) ; fiche : [kit/naturaliste/FONCTIONS.md](kit/naturaliste/FONCTIONS.md).

## Données

Celles du cas d'étude, *A. blanci* (les autres détecteurs ont les leurs, voir `detecteurs/README.md`). Inventaire (base au 24/11/2026) : 107 973 enregistrements avant contrôle qualité. 2023 = phénologie sur trois sites (Kaw, Molokoï, Trésor), un an, 66 779 enregistrements ; 2026 = sept sites, neuf campagnes de pose, 41 194 enregistrements.

**Le dépôt ne contient aucun enregistrement de l'ONF.** L'audio, la base de données, les embeddings et les modèles restent en local, sous le `data/` de chaque détecteur ou là où son `local.yaml` les déclare. Seuls quelques extraits courts sont versionnés, pour les présentations et le tableau de bord. Les annotations, les files d'écoute et la partition des points d'écoute, qui situent une espèce en danger, sont gardées dans un dépôt privé : les commandes et scripts qui les lisent ne tournent pas avec ce dépôt seul.

Seules données publiques versionnées : celles d'**AnuraSet** (Cañas et al. 2023, CC BY), qui servent aux benchmarks. Elles sont rangées dans les tags `donnees-anuraset-*` (un par encodeur, hors de `main`) ; `anuraset/encodage/importer_stock.py <encodeur>` les recharge.

## Installation et utilisation

Python 3.11 et [uv](https://docs.astral.sh/uv/).

```sh
uv sync --inexact             # installe tout
uv run kit --help
```

Sous Windows, lancer une fois `setx UV_NO_SYNC 1` : sinon chaque `uv run` peut réinstaller torch au milieu d'un encodage.

**Réglages du poste** (facultatif) : `config/machine.yaml`, copié de `config/machine.example.yaml`, vaut pour tous les détecteurs de l'ordinateur, par exemple pour ranger les poids des encodeurs une seule fois. Deux variables d'environnement changent l'endroit où le kit cherche : `KIT_MACHINE`, le chemin d'un autre fichier de réglages du poste, et `KIT_PROJETS`, le dossier des projets à la place de `detecteurs/`. Donner des chemins complets. Sans elles, rien ne change.

Toutes les commandes sont listées dans **[documentation/commandes/commandes.md](documentation/commandes/commandes.md)** ; `kit <détecteur> --help` les liste aussi, `kit <détecteur> <commande> --help` les détaille. Le banc AnuraSet (archivé) se lance avec le détecteur d'abord et sa configuration : `uv run kit <détecteur> --config anuraset/anuraset.yaml anuraset <commande>` ; ses données (le data/ du dépôt) se refont par `anuraset prepare` et `anuraset/encodage/importer_stock.py`.

## Garanties méthodologiques

- **Pas de fuite entre entraînement et test** : l'évaluation se fait par validation croisée *par point d'écoute* (site/micro ; un détecteur qui n'a qu'un point est jugé par enregistrement, et le dit). Couper au hasard entre fenêtres serait optimiste, car les fenêtres d'un même micro partagent le même fond sonore.
- **Fusion honnête** : les scores qu'on combine sont toujours calculés sur des données que la tête n'a pas vues.
- **Annotations jamais écrasées** : une correction ajoute un nouveau label, l'historique reste intact.
