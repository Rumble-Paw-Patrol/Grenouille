# kit

Le paquet Python du projet : un sous-dossier par étape de la chaîne (inventaire, encodage, têtes, fusion, évaluation, annotation, résultats). La commande `kit <détecteur> <commande>` (`lanceur.py`, puis `cli.py`) donne accès à toutes les étapes, pour un détecteur du template (`detecteurs/`) : `kit blanci qc`, `kit kwata annotate`. Une commande sans détecteur (`kit qc`) est refusée.

Dans les commentaires et les docstrings du code, `kit … qc` désigne la commande `qc` de n'importe quel détecteur, `kit <détecteur> qc` ; l'aide, les messages et les rapports l'écrivent en entier.

- `lanceur.py` : le point d'entrée de la commande `kit` et de `python -m kit` (`__main__.py`) : lit le détecteur, premier argument, avant tout import (les cibles sont lues à l'import), refuse une commande sans détecteur, pose `KIT_DETECTEUR`, vérifie le détecteur et ses cibles, puis lance `cli.py` sur le reste.
- `cli.py` : l'interface en ligne de commande, `kit <détecteur> <commande>`.

- `pipeline.py` : la chaîne en un clic d'un détecteur (`kit <détecteur> pipeline [ÉTAPES…] [--dry-run]`, appelée par les lanceurs de `detecteurs/<Nom>/`) : inventaire et contrôles, encodage (un sous-processus par encodeur, relancé s'il plante, machine tenue éveillée), benchmark et entraînement des têtes, scores et activité, visualisation (l'étape dit ce que montrera le tableau de bord, puis le lanceur l'ouvre dans le navigateur) ; réglages dans la section `pipeline` de la config, journal `<reports>/pipeline.md`. Fiche fonction par fonction : `FONCTIONS.md`.
- `service.py` : la couche de service, seul point d'entrée de la CLI et de la future interface graphique.
- `core/` : le socle commun (détecteurs du template, configuration en couches, base SQLite, lecture de l'audio, recherche des enregistrements sur les disques).
- `inputs/` : étape 1, les enregistrements et les annotations (inventaire, contrôle qualité, labels, jeu gelé).
- `embedding/` : étape 2, des enregistrements aux embeddings (grille de fenêtres, encodeurs, stock Parquet, recherche par similarité).
- `heads/` : étape 3, les têtes de détection (embedding ou signal vers score), leurs régularisations et les baselines.
- `combination/` : étape 4, la combinaison de plusieurs modèles (fusion, stacking, ensemble).
- `evaluation/` : étape 5, la mesure (folds groupés, AP, rappel à précision fixée, benchmarks).
- `annotation/` : étape 6, la boucle d'écoute (sélection des candidats, poste d'annotation Streamlit, paquet d'écoute pour les encadrants, tirage au hasard des extraits à faire vérifier hors réannotés : `verification.py`).
- `results/` : étape 7, les sorties écologiques (agrégation fenêtre vers point d'écoute, courbes d'activité).
- `tableau/` : le tableau de bord des encodeurs et des têtes d'un détecteur (page Streamlit en lecture seule), `kit <détecteur> tableau`.
- `application/` : l'application (prototype) qui déroule la chaîne page par page dans le navigateur, ouverte par `Application.cmd` ou `Application.command` à la racine du dépôt.
- `nouveau.py` : `kit <nom> nouveau`, la création du dossier d'un détecteur, `detecteurs/<Nom>/`.
- `modele/` : les fichiers copiés dans le dossier d'un nouveau détecteur (lanceurs, README, `detecteur.yaml` de départ).
- `exploration/` : les fonctions et graphiques des notebooks de `notebooks/`.
