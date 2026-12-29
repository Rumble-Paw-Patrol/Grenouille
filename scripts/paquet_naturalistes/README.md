# Paquet des naturalistes

Fabrique, à partir de ce dépôt, un dossier à copier sur une clé USB ou un dossier partagé : l'application pour les naturalistes (`kit/naturaliste`) s'y ouvre d'un double-clic sous Windows, sans installation, sans droits d'administrateur et sans internet.

**Aucun paquet n'est distribué à ce jour (28/12/2026).** Avant d'en donner un, il faut un essai sur un poste de l'ONF, l'accord du service informatique, la lecture des licences et l'accord de Léonard.

## Fabriquer, puis essayer

```bash
uv run --no-sync python scripts/paquet_naturalistes/fabriquer.py "D:/Paquets/Application naturalistes"
uv run --no-sync python scripts/paquet_naturalistes/essayer.py "D:/Paquets/Application naturalistes"
```

La fabrication a pris 15 minutes le 28/12/2026 avec Perch 2.0 seul (592 Mo) et 18 avec deux encodeurs, sur un poste chargé ; l'essai, une dizaine à une quinzaine. Avec deux encodeurs, le paquet pèse 617 Mo, dont 49 pour Perch 2.0 et 26 pour BirdNET 2.4.

`--encodeurs perch_v2,birdnet` choisit les encodeurs (par défaut Perch 2.0 seul). L'application se sert du premier de la liste ; un autre ne sert qu'à un projet dont le `detecteur.yaml` le nomme dans `pipeline.encoders`. La licence de BirdNET 2.4 interdit l'usage commercial : la lire avant de donner ce paquet-là.

Rien n'est téléchargé. Python est celui que gère uv, les bibliothèques celles de `.venv`, les encodeurs sont faits des poids déjà présents, qui ne sont que lus. Il faut 3 Go libres pendant la fabrication, et un environnement qui a TensorFlow et bacpipe (`uv sync` complet) : l'outil y compare chaque encodeur du paquet à l'original.

## Ce qu'il y a dans le paquet

| Endroit | Contenu |
|---|---|
| `Ouvrir l'application.cmd`, `Ouvrir les exemples.cmd`, `LISEZMOI.txt` | ce que voit la personne |
| `moteur/python/` | Python et les bibliothèques utiles |
| `moteur/code/` | les modules que l'application peut importer, sans commentaires, et les réglages par défaut |
| `moteur/encodeurs/` | les encodeurs, en ONNX |
| `moteur/LICENCES.txt`, `moteur/CONTENU.csv`, `moteur/VERSION.json` | licences déclarées, origine et empreinte de chaque fichier, version |

Les projets de la personne sont dans `Projets acoustiques`, dans son dossier personnel, et la mémoire de l'application dans `.kit-naturaliste`. Au démarrage, `modele/demarrer.py` le dit au kit par deux variables d'environnement : `KIT_PROJETS` pour le dossier des projets (déjà posée sur l'ordinateur, elle est respectée) et `KIT_MACHINE` pour le fichier de réglages qui donne l'emplacement des encodeurs, réécrit à chaque ouverture dans `.kit-naturaliste/installations`. Le dossier de l'application n'est jamais modifié : une mise à jour consiste à le supprimer et à copier le nouveau.

## Les fichiers de cet outil

| Fichier | Rôle |
|---|---|
| `fabriquer.py` | la commande : assemble, compile, contrôle |
| `code_utile.py` | choisit les modules, retire commentaires et docstrings, fait les retouches (`RETOUCHES`, `RETOUR_CIBLES`) |
| `bibliotheques.py` | Python, bibliothèques et DLL de Microsoft |
| `encodeurs.py` | fait les graphes ONNX et vérifie qu'ils rendent les mêmes nombres |
| `controle.py` | cherche ce qui viendrait du projet ou de ce poste ; un écart fait échouer la fabrication. Se lance aussi seul, sur un paquet déjà fait |
| `contenus.py` | extrait le texte d'une base SQLite, d'une table Parquet, d'une archive NumPy ou d'un graphe ONNX, pour y chercher aussi les noms courts |
| `essayer.py`, `scenario.py` | l'essai dans un dossier et un compte neufs |
| `modele/` | les fichiers copiés tels quels |

## Ce que le contrôle garantit, et ce qu'il tolère

Il refuse, dans les fichiers écrits ou modifiés par nous (fiches et graphes des encodeurs compris), tout nom de site, d'enregistreur ou de personne connu des tables d'annotation et des bases de ce poste, et dans tous les fichiers le nom de l'utilisateur, celui du poste et ses chemins. Il ne connaît que les noms qu'il a pu lire : les sources absentes sont affichées. Dans un graphe d'encodeur, il lit tous les textes, pas les poids, qui sont des nombres.

Le paquet n'est en revanche pas exempt de tout nom d'espèce. Quelques modules publics du kit citent en exemple une espèce étudiée, la Guyane ou l'ONF dans un message, ou gardent un nom interne formé sur une espèce (`TOLERES` dans `controle.py`). La fabrication affiche chaque endroit, avec ses lignes. Ces noms sont refusés partout ailleurs, et rien de cela ne s'écrit dans les projets de la personne : `essayer.py` le vérifie, sur ce qu'écrit son scénario. Il y cherche tous les noms, en mot entier, jusque dans les bases, les tables et les modèles. Une image ou un son n'a pas de texte lisible : seuls les noms d'au moins six lettres sont cherchés dans ses octets, et un nom dessiné sur une figure ne serait pas vu. L'essai affiche le nombre de ces fichiers, par genre.

## Quand l'outil refuse

- « aucun nom à chercher (site) » : ce poste n'a ni les tables d'annotation du dépôt interne, ni la base. Le contrôle ne prouverait rien ; fabriquer sur un poste qui les a.
- « ligne introuvable » : un module retouché a changé dans le dépôt ; revoir `RETOUCHES` dans `code_utile.py`.
- « ÉCART … » ou « Le paquet contient ce qu'il ne doit pas contenir » : un nom de lieu, d'enregistreur ou de personne est entré dans une chaîne du code. Le corriger dans le module nommé, pas dans le contrôle.
- « n'est plus celui de la version publiée » : une bibliothèque de `.venv` a été modifiée ; la réinstaller.
- Empreinte d'un encodeur différente : les poids ou la conversion ont changé. Donner alors à l'encodeur une nouvelle version dans `encodeurs.py`, car le kit refuse de mêler des analyses faites par deux graphes sous une même version.

## Limites

L'application ne va sur internet que si la personne choisit « Plan en ligne (IGN) » comme fond de carte ; la notice le dit. Essayé sur un seul ordinateur, sous Windows 11, avec un compte simulé. Un poste où l'antivirus ou une stratégie interdit les programmes copiés ne l'ouvrira pas sans l'accord du service informatique. Les programmes du paquet ne portent pas notre signature. Rien n'est prévu pour Mac.
