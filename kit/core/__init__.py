"""Socle, utilisé par toutes les étapes.

- `config` : chargement de la configuration en couches (`config/default.yaml`, le
  `detecteur.yaml` du détecteur, la machine, le fichier local) ; racine du projet.
- `detecteurs` : les détecteurs du template (`detecteurs/<Nom>/`) et celui du processus.
- `db` : base SQLite, schéma et migrations.
- `audio` : décodage (mono float32) et rééchantillonnage.
- `ahead` : préparation en avance dans des fils à part (lecture, calculs sur le signal).
"""
