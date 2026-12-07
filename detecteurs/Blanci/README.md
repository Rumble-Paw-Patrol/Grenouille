# Blanci : Anomaloglossus blanci

Le cas d'étude d'origine du template (stage ONF Guyane) : `kit blanci <commande>` travaille sur lui exactement comme `blanci <commande>` avant le paquet `kit` (même configuration, mêmes stocks, têtes, seuils, chemins et rapports). Le code et la bibliothèque le prennent aussi quand aucun détecteur n'est choisi (variable `KIT_DETECTEUR` absente : tests, scripts, notebooks).

## Ce qui est dans ce dossier

- `cibles.yaml` : sa cible, A. blanci (code `blanci`, zones tampons, bloc `signal`), ex-`config/cible.yaml`.
- `detecteur.yaml` : tout ce qui, dans l'ancien `config/default.yaml`, était propre à A. blanci, aux données de l'ONF, à la Guyane ou à ce PC, avec ses justifications d'origine : pistes lues par micro (`audio.channel_rules`), dossiers renommés à la copie (`audio.renamed`), heure des Song Meter (UTC−3) et horloges corrigées, réglages du signal de la note, heures de pic (Courtois et al. 2025), plan de tirage du lot 1, durée attendue des enregistrements (120 s), dates des relevés, patrons d'activité, règle d'agrégation (3 fenêtres sur 10 s), descripteurs de rythme de la fusion, passe-bande et bandes des détecteurs réservés, site de C1, template phénologique, classes de BirdNET v3, base `blanci.sqlite` et `data/raw`. Sa racine des chemins (`paths.root: ../..`) est la racine du dépôt : ses chemins relatifs gardent leur sens d'avant.

## Ce qui reste à sa place, et pourquoi

Les données d'A. blanci restent où elles sont : base, stocks d'embeddings, têtes et rapports sous `data/` (jonction vers le disque de données) et aux chemins de `config/local.yaml`, enregistrements sur les disques externes. Les déplacer changerait leurs chemins pour des centaines d'heures d'encodage, sans rien gagner ; leurs identifiants (enregistrements, stocks, têtes, seuils) ne changent pas.

Restent aussi à la racine : `config/local.yaml` (son fichier local, pris d'office comme avant), `annotations/` (son projet d'annotation et ses files d'écoute), `config/plan/` (sa partition), ainsi que ses scripts (`scripts/`), présentations, benchmarks (`anuraset/`) et notebooks.

## Les lanceurs en un clic

Les cinq lanceurs des détecteurs (`.cmd` pour Windows, `.command` pour macOS et Linux), les mêmes octet pour octet que dans les autres dossiers (mode d'emploi : `detecteurs/README.md`). Ils lancent `kit <ce dossier> …`, c'est-à-dire `kit blanci …`,
 avec sa config de toujours (`config/local.yaml` compris) : **ils travaillent sur la base, les stocks et les têtes réels d'A. blanci**, aux chemins de `config/local.yaml` (disques de données compris).

- `1_inventaire_qc` (`pipeline inventaire`) : n'inventorie aucun fichier, car `pipeline.ingest: off` (un relevé s'inventorie à la main, relevé par relevé : `documentation/commandes.md`) ; le reste de l'étape (contrôles, rapport d'inventaire) porte sur la base réelle.
- `2_encodage_tetes` (`pipeline encodage tetes`) : encode par BirdNET 2.4 seul (`pipeline.encoders: [birdnet]`, l'encodeur de Blancibird ; les autres stocks restent aux scripts de `scripts/encodage/`), et seulement les fenêtres du benchmark (`pipeline.encode: annotated`) : le stock `birdnet-bacpipe1.3.5` les a déjà (plan du 03/12/2026 : 0 enregistrement à encoder sur 38 398), il n'encode que ce qu'une session d'annotation ajoute. Puis le benchmark des têtes, la liste par défaut de `kit blanci heads` (`pipeline.heads: []`, même rapport `tetes_birdnet-bacpipe1.3.5.md`), et l'entraînement d'une nouvelle version de la logistique (`pipeline.score_heads: [logistic]`), enregistrée dans la base réelle. Ne pas lancer pendant un encodage BirdNET 2.4 en cours (`scripts/encodage/`) : deux écrivains sur un même stock. Pour voir ce qu'il ferait : `kit blanci pipeline encodage tetes --dry-run`.
- `3_scores` (`pipeline scores`) : encode d'abord le reste du corpus par BirdNET 2.4 (déjà fait : 0 sur 107 293 au plan du 03/12/2026), puis score tout le corpus réel par la logistique de BirdNET 2.4 (`pipeline.score_heads`, `pipeline.score_encoders: [birdnet]`), version adoptée, sinon la dernière : celle du clic 2 si aucune n'est adoptée ; long, et les scores s'ajoutent à la base réelle.
- `4_annoter` (`annotate`) : le poste d'annotation d'A. blanci, comme `kit blanci annotate` (projet `annotations/` à la racine).
- `5_visualiser` (`pipeline visualisation`) : emplacement du tableau de bord (« pas encore fait ») ; le tableau de bord du stage reste `documentation/tableau-de-bord/`.
