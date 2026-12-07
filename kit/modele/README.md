# $nom : $especes

Détecteur créé le $date par `kit $nom_bas nouveau`$origine. Ce README est un départ : le réécrire (cibles, sources, contrôles retenus, limites) sur le modèle des autres dossiers de `detecteurs/`.

## Cibles

| Espèce ou taxon | Code |
|---|---|
$lignes

Le code se choisit au début : le changer rendrait les étiquettes déjà posées inconnues. À compléter dans `cibles.yaml`, avec leurs sources : nom court, bande, durée des notes, rythme (bloc `signal`), zones tampons.

## À faire avant le premier clic

1. Relire `cibles.yaml` et `detecteur.yaml` : ce qui diffère de `config/default.yaml` (heure des noms de fichiers, contrôles de qualité, heures de pic, agrégation, encodeurs), chaque valeur justifiée.
2. Déposer les enregistrements dans `audio/<jeu>/<site>/<micro>/` (voir `audio/LISEZMOI.md`) et les bases annotées reçues dans `annotations_recues/`.
3. Données rangées ailleurs (disque externe) : les déclarer chemin par chemin, en absolu, dans `local.yaml` (modèle `config/local.example.yaml`, ignoré par git). Sans lui, tout est dans ce dossier.
4. Double-cliquer `1_inventaire_qc` (`.cmd` sous Windows, `.command` sous macOS et Linux), puis lire le rapport d'inventaire.

Mode d'emploi des cinq clics et des couches de configuration : `detecteurs/README.md`.

## Ce qui n'est jamais committé

`audio/` et `annotations_recues/` (sauf leurs `LISEZMOI.md`), `data/` (base, embeddings, têtes, rapports), `local.yaml`, `annotations/a_envoyer/`. Le reste du dossier se committe avec lui ; au premier commit, poser le bit exécutable des lanceurs macOS et Linux : `git update-index --chmod=+x detecteurs/$nom/*.command`.
