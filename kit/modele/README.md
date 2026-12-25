# $nom : $especes

Détecteur créé le $date par `kit $nom_bas nouveau`$origine. Ce README est un départ : le réécrire (cibles, sources, contrôles retenus, limites) sur le modèle des autres dossiers de `detecteurs/`.

## Cibles

| Espèce ou taxon | Code |
|---|---|
$lignes

Le code se choisit au début : le changer rendrait les étiquettes déjà posées inconnues. À compléter dans `cibles.yaml`, avec leurs sources : nom court, bande, durée des notes, rythme (bloc `signal`), zones tampons.

## À faire avant le premier clic

1. Relire `cibles.yaml` et `detecteur.yaml` : ce qui diffère de `config/default.yaml`, chaque valeur justifiée. D'abord le fuseau : `recorder.filename_utc_offset_h` est l'heure locale du site − UTC (elle donne toutes les heures locales) ; `recorder.filename_tz_h`, l'heure de l'horloge de l'enregistreur − UTC quand elle diffère (AudioMoth réglé en UTC : 0) ; `recorder.dataset_utc_offset_h`, le décalage des jeux d'un autre fuseau. Puis `audio.channel` (piste lue d'un enregistreur à plusieurs pistes), les contrôles de qualité, les heures de pic (`peak_hours_local`, qui, avec les mois forts de `activity.reference.high_months`, font aussi les strates de `select --method phenology` à défaut de `selection.phenology`), l'agrégation et les encodeurs.
2. Déposer les enregistrements dans `audio/<jeu>/<site>/<micro>/` (voir `audio/LISEZMOI.md`) et les bases annotées reçues dans `annotations_recues/`.
3. Données rangées ailleurs (disque externe) : les déclarer dans `local.yaml`, chemin par chemin, en absolu, ou toutes d'un coup par une `paths.root` absolue (`audio/`, base, stocks, rapports et têtes passent sous elle) (modèle `config/local.example.yaml`, ignoré par git). Sans lui, tout est dans ce dossier.
4. Double-cliquer `1_inventaire_qc` (`.cmd` sous Windows, `.command` sous macOS et Linux), puis lire le rapport d'inventaire.

Mode d'emploi des cinq clics et des couches de configuration : `detecteurs/README.md`.

Un modèle de fondation, un encodeur ou une tête à la fois, sans les clics : `uv run python scripts/lancer.py <nom ou chemin du détecteur> <encodeur> [logit | <tête>]` (`logit` : les sorties du modèle pour la cible, si `cibles.yaml` nomme sa classe dans un bloc `modeles_fondation`, modèle commenté dans `detecteurs/Kwata/cibles.yaml`).

## Étiquettes reçues

Les tables déposées dans `annotations_recues/` (Raven, Audacity, CSV d'un partenaire) sont importées au clic `1_inventaire_qc`. Leurs étiquettes sont lues ainsi (`kit/inputs/externes.py`) :

- reconnues d'office : le code, le nom d'espèce, le nom court et les `synonymes` d'une cible (`cibles.yaml`), à la casse, aux accents et à la ponctuation près, et les étiquettes du poste (`<code>_chorus`, `<code>_uncertain`, `false_friend`, `custom_<nom>`) ;
- une cible notée douteuse (« ? », « douteux », « incertain », « cf. ») devient `<code>_uncertain` : écartée de l'apprentissage ;
- plusieurs cibles : une table où l'on n'en cherchait qu'une se déclare dans `annotations.cibles_cherchees` (`{dossier_ou_table: code}`), sinon ce qu'elle n'annote pas devient un négatif des autres ;
- cible ajoutée à un détecteur déjà écouté : écrire sous elle, dans `cibles.yaml`, `cherchee_depuis: AAAA-MM-JJ` (le premier jour où les écoutes l'ont cherchée), sinon toutes les écoutes d'avant deviennent ses négatifs ;
- toute autre étiquette (nom vernaculaire, faute de frappe, autre taxon) est rangée en `inconnu_<nom>` : ses fenêtres sont écartées de l'apprentissage, ni positives ni négatives, et le bilan de l'import la compte.

Pour rattacher une étiquette, l'ajouter à `annotations.correspondances` dans `detecteur.yaml` : vers un code de cible (positif), vers `custom_<nom>` (négatif nommé : un autre son), ou vers une étiquette hors cibles du schéma (`background` pour du fond, `bird`, `rain`…). Puis `uv run kit $nom_bas import-annotations --relire` : une table déjà lue n'est pas relue d'elle-même, le clic 1 dit seulement ce qui se lirait autrement (la renommer la réimporte aussi). Exemple :

```yaml
annotations:
  correspondances:
    "kwata noir": kwata
    "singe hurleur": custom_hurleur
    noise: background
```

Règles complètes : `annotations` de `config/default.yaml` et `annotations_recues/LISEZMOI.md`.

## Ce qui n'est jamais committé

`audio/` et `annotations_recues/` (sauf leurs `LISEZMOI.md`), `data/` (base, embeddings, têtes, rapports), `local.yaml`, `annotations/a_envoyer/`, ni les annotations, la partition et les files d'écoute (`annotations/*_annotes.csv`, `plan/`, `files_ecoute/`), qui situent l'espèce et se gardent dans un dépôt privé. Le reste du dossier se committe avec lui ; au premier commit, poser le bit exécutable des lanceurs macOS et Linux : `git update-index --chmod=+x detecteurs/$nom/*.command`.
