# blanci

Le paquet Python du projet : un sous-dossier par étape de la chaîne (inventaire, encodage, têtes, fusion, évaluation, annotation, résultats). La commande `blanci` (`lanceur.py`, puis `cli.py`) donne accès à toutes les étapes, pour un détecteur du gabarit (`detecteurs/`, Blanci par défaut).

- `lanceur.py` : le point d'entrée de la commande `blanci` et de `python -m blanci` (`__main__.py`) : lit `--detecteur` avant tout import (les cibles sont lues à l'import), pose `BLANCI_DETECTEUR`, vérifie le détecteur et ses cibles, puis lance `cli.py`.
- `cli.py` : l'interface en ligne de commande `blanci`.
- `pipeline.py` : la chaîne en un clic d'un détecteur (`blanci pipeline [ÉTAPES…] [--dry-run]`, appelée par les lanceurs de `detecteurs/<Nom>/`) : inventaire et contrôles, encodage (un sous-processus par encodeur, relancé s'il plante, machine tenue éveillée), benchmark et entraînement des têtes, scores et activité, visualisation (emplacement) ; réglages dans la section `pipeline` de la config, journal `<reports>/pipeline.md`. Fiche fonction par fonction : `FONCTIONS.md`.
- `service.py` : la couche de service, seul point d'entrée de la CLI et de la future interface graphique.
- `core/` : le socle commun (détecteurs du gabarit, configuration en couches, base SQLite, lecture de l'audio, recherche des enregistrements sur les disques).
- `inputs/` : étape 1, les enregistrements et les annotations (inventaire, contrôle qualité, labels, jeu gelé).
- `embedding/` : étape 2, des enregistrements aux embeddings (grille de fenêtres, encodeurs, stock Parquet, recherche par similarité).
- `heads/` : étape 3, les têtes de détection (embedding ou signal vers score), leurs régularisations et les baselines.
- `combination/` : étape 4, la combinaison de plusieurs modèles (fusion, stacking, ensemble).
- `evaluation/` : étape 5, la mesure (folds groupés, AP, rappel à précision fixée, benchmarks).
- `annotation/` : étape 6, la boucle d'écoute (sélection des candidats, poste d'annotation Streamlit, paquet d'écoute pour les encadrants, tirage au hasard des extraits à faire vérifier hors réannotés : `verification.py`).
- `results/` : étape 7, les sorties écologiques (agrégation fenêtre vers point d'écoute, courbes d'activité).
- `exploration/` : les fonctions et graphiques des notebooks de `notebooks/`.
