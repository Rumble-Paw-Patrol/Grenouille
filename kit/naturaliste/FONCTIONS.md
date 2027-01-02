# `kit/naturaliste/` : le code fonction par fonction

Fiche ouverte le 27/12/2026 avec le premier état de l'application, écrite d'après le code et ses docstrings ; aucun fichier de ce dossier n'était encore committé (`main` était à ea973a7). Pour savoir si elle est périmée : `git log -1 --format=%h -- kit/naturaliste/FONCTIONS.md`, puis `git diff --stat <commit> -- kit/naturaliste`.

L'application s'adresse à un naturaliste qui ne connaît ni l'apprentissage automatique ni la statistique : trois onglets (Carte, Analyser, Modèles), un projet par son ou groupe de sons cherché, qu'il s'agisse d'un animal, de coups de feu ou de la pluie. Elle ne réécrit aucun calcul : encodage, têtes, évaluation, base et écoutes sont ceux du kit, importés. Ce qui est demandé : `documentation/application-cahier-des-charges.md`. L'application des détecteurs, pour qui règle la chaîne étape par étape, reste [`kit/application/`](../application/FONCTIONS.md).

| Fichier | Rôle |
|---|---|
| [`Ouvrir.cmd`](Ouvrir.cmd), [`Ouvrir.command`](Ouvrir.command) | lanceurs à double-cliquer, Windows et macOS ou Linux ; les options passent à l'application |
| [`Ouvrir les exemples.cmd`](<Ouvrir les exemples.cmd>), [`Ouvrir les exemples.command`](<Ouvrir les exemples.command>) | les mêmes, avec `--demo` : quatre projets inventés, fabriqués au premier lancement, jusqu'à un quart d'heure (8 à 14 minutes mesurées le 28/12/2026 sur une machine chargée) |
| [`.gitattributes`](.gitattributes) | fins de ligne des lanceurs : CRLF pour Windows, LF pour les autres |
| [`__main__.py`](__main__.py) | le superviseur, `python -m kit.naturaliste` : lance Streamlit sur le dernier projet et le relance quand on en change |
| [`app.py`](app.py) | la page servie : bandeau, trois onglets, menu des projets, premier lancement |
| [`ecrans/carte.py`](ecrans/carte.py) | l'onglet Carte : la carte, la réponse en une phrase, le panneau d'un point, filtres et exports |
| [`ecrans/exploration.py`](ecrans/exploration.py) | les autres vues de la carte : liste, arborescence, tableau croisé |
| [`ecrans/point.py`](ecrans/point.py) | la fiche d'un point : état, nombres, courbes, enregistrements |
| [`ecrans/ecoute.py`](ecrans/ecoute.py) | l'écoute guidée, une réponse à la fois ; « Vérifier au hasard » ; réécoute des passages confirmés |
| [`ecrans/importer.py`](ecrans/importer.py) | la fenêtre « Importer les positions » |
| [`ecrans/analyser.py`](ecrans/analyser.py) | l'onglet Analyser : choisir un dossier, vérifier, attendre, lire le résultat |
| [`ecrans/modeles.py`](ecrans/modeles.py) | l'onglet Modèles : qualité, amélioration, comparaison, mise en service, historique |
| [`projet.py`](projet.py) | le projet ouvert, la lecture seule, la garde des enregistrements réservés |
| [`donnees.py`](donnees.py) | la seule porte vers les scores et les décisions : la `Vue` |
| [`points.py`](points.py) | les points d'écoute : période, état, protocole |
| [`courbes.py`](courbes.py) | part des enregistrements avec détection, par heure, jour et mois |
| [`exploration.py`](exploration.py) | les tables de la liste, de l'arborescence et du tableau |
| [`positions.py`](positions.py) | la table des positions : la lire, la confronter aux points, l'enregistrer |
| [`export.py`](export.py) | GeoPackage, GeoJSON, classeur Excel |
| [`ecoute.py`](ecoute.py) | les files d'écoute, le son et son image, les réponses à ranger |
| [`lecteur.py`](lecteur.py) | le composant qui joue le son et fait choisir le moment |
| [`dossiers.py`](dossiers.py) | un dossier de sons : son bilan, ce qui est nouveau, le rattachement au projet |
| [`analyse.py`](analyse.py) | l'analyse d'un dossier, dans son propre processus |
| [`suivi.py`](suivi.py) | où en est l'analyse |
| [`machine.py`](machine.py) | la fenêtre de choix d'un dossier, le secteur, la place libre |
| [`modeles.py`](modeles.py) | les modèles d'un projet : liste, noms, modèle en service |
| [`qualite.py`](qualite.py) | la mesure d'un modèle, son incertitude, et comment la dire |
| [`entrainement.py`](entrainement.py) | entraîner, comparer, mettre en service, revenir |
| [`contexte.py`](contexte.py) | ce que les écrans partagent pendant une session ; la navigation |
| [`composants.py`](composants.py) | les éléments communs à l'écran |
| [`morceaux.py`](morceaux.py) | dire une erreur, les scripts de la page, et ses morceaux qui se relisent seuls, sans import de cible |
| [`figures.py`](figures.py) | la carte sans réseau, la carte sur plan en ligne, les courbes |
| [`style.py`](style.py) | couleurs, signes, feuille de style, thème |
| [`textes.py`](textes.py) | les mots communs, les nombres, les dates, les phrases d'état |
| [`creation.py`](creation.py) | les fenêtres « Nouveau projet » et « Réglages du projet » : le nom, les sons cherchés, l'heure du lieu |
| [`preferences.py`](preferences.py) | le dossier personnel, les projets connus, le dernier ouvert, la relance |
| [`fichiers.py`](fichiers.py) | petits fichiers écrits d'un coup ou pas du tout |
| [`erreurs.py`](erreurs.py) | les erreurs prévues : ce qui s'est passé, quoi faire |
| [`demo.py`](demo.py) | les projets d'exemple, tout y est inventé |
| [`exemple.py`](exemple.py) | la page qui les prépare |
| [`capture.py`](capture.py) | captures d'écran, pour juger les écrans sur l'image |
| [`vitesse.py`](vitesse.py) | mesure de vitesse sur un grand projet fabriqué |
| [`ecrans/__init__.py`](ecrans/__init__.py) | une docstring, aucun code |
| [`__init__.py`](__init__.py) | une docstring, aucun code |

## Trois règles

- **Une seule porte vers les scores.** Aucun écran ne lit la base : tout passe par `donnees.charger`, qui rend une `Vue`. Un enregistrement réservé à l'évaluation d'un modèle n'y a ni score, ni statut ; `Garde.verifier` protège le son, car un identifiant peut venir de l'adresse de la page. Si la liste des réservés ne peut pas être établie, tous les scores du projet sont masqués. Deux tests le contrôlent dans le code même (`test_une_seule_porte_vers_les_scores`, `test_les_ecrans_ne_touchent_pas_la_base`).
- **La lecture seule.** Un projet qui déclare une partition d'évaluation (`plan.partition_file`) et que l'application n'a pas créé s'ouvre en lecture seule : ni écoute, ni analyse, ni entraînement, et rien n'est écrit dans son dossier.
- **Dire ce qu'on sait, pas plus.** Un score n'est pas une probabilité, une moyenne porte son effectif, « aucune détection » n'est jamais dit comme une absence. Aucun mot ne s'accorde avec la cible, et aucun nom de projet, de lieu ou de bande de fréquences n'est dans le code.

## La chaîne

Lecture : `a → b` veut dire « `a` appelle `b` ».

- **Lancement** : `Ouvrir.cmd` ou `Ouvrir.command` → `uv run --project <dépôt> python -m kit.naturaliste` → `__main__.main` → `preferences.dernier` ; `core/ports.reserved` ; `superviser` → `commande`, `environnement` (→ `style.theme`) → `streamlit run app.py`, avec `KIT_DETECTEUR` posée sur le dossier du projet.
- **Premier lancement** : `app.sans_projet` → `lignes_projets`, « Nouveau projet » → `creation.demander` → `creer`, `autre_dossier`, ou « Essayer avec un exemple » → `exemple.demander`, `exemple.afficher` → `python -m kit.naturaliste.demo` dans un processus à part, puis ouverture du premier exemple. Avec `--demo`, la même page prépare les exemples, puis mène au choix du projet.
- **Changer de projet** : `app.ouvrir_projet` → `preferences.demander_ouverture` → sortie avec le code `RELANCE` ; `superviser` relance le serveur sur le même port, l'onglet se recharge seul. Un calcul en cours continue : il est détaché.
- **Chaque affichage** : `app.avec_projet` → `st.navigation` ; `choix_projet` → `_bandeau_calcul` ; `composants.protegee` autour de l'écran, `morceaux.morceau` autour de ce qui se relit seul : une erreur se dit en français, sans trace Python.
- **Carte** : `ecrans/carte.afficher` → `contexte.vue` → `donnees.charger` → `projet.lire_garde`, `positions.charger`, `points.resumer` (→ `positions.placer`) ; `filtrer` ; `figures.etendue`, `figures.carte` ; `textes.phrase_presence`, `composants.legende` ; `_exporter` → `export.octets`.
- **Fiche d'un point** : `ecrans/point.afficher` → `points.protocole` ; `courbes.par_heure`, `par_jour`, `par_mois` → `figures.selon_l_heure`, `selon_le_jour`, `selon_le_mois`.
- **Écouter** : `ecrans/ecoute.afficher` → `ecoute.file` ; `ecoute.son` → `Garde.verifier` ; `lecteur.afficher` ; `ecoute.repondre` ou `corriger` → `service.append_span`. Une présence confirmée arrête la file du point et propose le suivant, parmi ceux que la carte affichait.
- **Analyser un dossier** : `ecrans/analyser` → `machine.choisir_dossier` ; `dossiers.lancer_bilan` (processus) → `dossiers.bilan` ; `analyse.lancer` → `application/calculs.start` → `python -m kit.naturaliste.analyse` → `executer` → `dossiers.rattacher`, encodage, scores ; `suivi.lire` pour l'avancement ; « Voir sur la carte » → `analyse.points`, `ecrans/carte.limiter`. Une analyse demandée d'un bouton (« Les analyser », ou depuis la carte et la fiche) se lance dès sa lecture finie, sans second clic, sauf s'il y a quelque chose à lire avant : un fichier introuvable, un son trop aigu.
- **Changer de modèle** : `ecrans/modeles` → `entrainement.ecoutes`, `refus`, `conseil` ; `entrainer` (processus) ; `comparer` → `qualite.mesurer` sur les enregistrements réservés, sinon sur les écoutes que les deux modèles ont apprises ; `mettre_en_service` → `modeles.retenir_en_service`, puis `passer` (processus) ; `historique` pour revenir.

L'analyse et l'entraînement tiennent le même verrou : un seul calcul à la fois par projet.

## `__main__.py` : le superviseur, `python -m kit.naturaliste`

Superviseur : `python -m kit.naturaliste [--projet DOSSIER] [--demo] [--port N]`.

Lance le serveur Streamlit sur le projet retenu et le relance sur le même port quand il sort avec `preferences.RELANCE` (changement de projet) : l'onglet du navigateur se reconnecte seul. Le projet passe par `KIT_DETECTEUR`, posé sur son dossier absolu avant tout import, car les cibles sont lues à l'import de `kit.inputs.labels`. Un calcul en cours survit à la relance : il est détaché.

Rien ne sort de la machine : le serveur n'écoute que l'adresse locale et la mesure d'audience de Streamlit est coupée.

Tests : [`tests/naturaliste/test_socle.py`](../../tests/naturaliste/test_socle.py).

#### `commande(port, ouvrir_navigateur)` — [__main__.py:28](__main__.py#L28)

- La ligne `streamlit run app.py` : adresse locale seulement, mesure d'audience coupée, pas de surveillance des fichiers (relancer après un changement de code), navigateur ouvert au premier lancement seulement.

#### `environnement(projet, demo=False)` — [__main__.py:40](__main__.py#L40)

- Variables du serveur. `KIT_DETECTEUR` y est posée sur le projet, ou retirée sans projet.

#### `superviser(projet, port, demo=False, navigateur=True, lancer=None)` — [__main__.py:54](__main__.py#L54)

- Lance le serveur, et recommence tant qu'il le demande. Rend le code de sa dernière sortie. `lancer` (arguments, environnement → code) se remplace dans les tests.

#### `main(argv=None)` — [__main__.py:73](__main__.py#L73)

- Options : `--projet` (un dossier, ou un nom dans `detecteurs/`), `--demo` (les exemples seulement), `--port`, `--sans-navigateur`. Sans `--projet` : le dernier ouvert, sinon le seul projet connu, sinon la page de choix. Avec `--demo`, la page des exemples d'abord, s'ils sont à fabriquer ou si elle doit dire où est un ancien gardé (`demo.gardes`). Le port est réservé tant que l'application tourne.

## `app.py` : la page servie

La page servie par Streamlit : bandeau, trois onglets, choix du projet. Lancée par `python -m kit.naturaliste` (`__main__.py`), qui pose le projet et le thème avant tout import.

Tests : [`tests/naturaliste/test_socle.py`](../../tests/naturaliste/test_socle.py).

#### `attente(texte)` — [app.py:42](app.py#L42)

- « Ouverture de … », en gris, pendant une relance ou la première lecture.

#### `ouverture(dossier)` — [app.py:46](app.py#L46)

- `attente`, avec le nom du projet qui s'ouvre.

#### `ouvrir_projet(dossier)` — [app.py:50](app.py#L50)

- Remplace la page par « Ouverture de … », puis relance le serveur sur ce projet.

#### `lignes_projets(ouvert)` — [app.py:56](app.py#L56)

- Le menu des projets, une ligne cliquable chacun : nom, cible en gris, coche sur celui qui est ouvert, en tête ; les exemples à la fin. Sans projet ouvert, une flèche.

#### `autre_dossier()` — [app.py:90](app.py#L90)

- Ouvrir un projet rangé hors de `detecteurs/`, par la fenêtre du système (`machine.choisir_dossier`) ; son chemin s'écrit à la main si elle ne peut pas s'ouvrir.

#### `sans_projet()` — [app.py:136](app.py#L136)

- Premier lancement, ou dernier projet disparu.

#### `choix_projet(page)` — [app.py:206](app.py#L206)

- À droite du bandeau : le calcul en cours ou fini (`_bandeau_calcul`, relu toutes les 5 s par `morceaux.morceau` : une panne s'y dit et laisse le menu) et le menu des projets.

#### `premier_chargement()` — [app.py:234](app.py#L234)

- Les bibliothèques et la première lecture du projet prennent quelques secondes : on le dit au lieu d'une page blanche. Une erreur sera montrée par la page elle-même.

#### `avec_projet()` — [app.py:252](app.py#L252)

- La navigation d'un projet ouvert : trois onglets, plus la fiche et l'écoute, sans onglet.

## `ecrans/carte.py` : l'onglet Carte

Écran « Carte » : les points d'écoute, ce que l'on sait de chacun, et les mêmes données en liste, en arborescence ou en tableau (`exploration`). À droite de la carte, la réponse en une phrase et la légende ; le point choisi prend leur place. Les trois autres vues prennent toute la largeur, et un point choisi y ouvre sa fiche.

La carte n'appelle pas le réseau. Le plan en ligne se choisit à chaque ouverture, il n'est jamais retenu : la zone regardée part chez un tiers, et un collègue a pu cocher la case la veille.

Tests : [`tests/naturaliste/test_carte_et_fiche.py`](../../tests/naturaliste/test_carte_et_fiche.py), [`tests/naturaliste/test_assemblage.py`](../../tests/naturaliste/test_assemblage.py).

#### `choisir(ids)` — [ecrans/carte.py:73](ecrans/carte.py#L73)

- Le point choisi, montré dans le panneau de droite.

#### `filtrer(points, filtres)` — [ecrans/carte.py:96](ecrans/carte.py#L96)

- Les points gardés. `etats` (des `textes.NOMS`), `sites` : listes, vides = tout ; `periode` : (début, fin), un point reste s'il a enregistré pendant une partie de ces dates ; `analyse` : (nom, points).

#### `limiter(nom, points, tous)` — [ecrans/carte.py:113](ecrans/carte.py#L113)

- Ne montrer que les points d'une analyse ; appelé par l'écran « Analyser ». Quand aucun d'eux n'a de position et que d'autres en ont (`tous` : la table des points), la carte reste entière et ils s'ouvrent à côté : limitée à eux, elle serait vide. Importer des positions, ou donner la sienne à un point, lève aussi ce filtre.

#### `afficher()` — [ecrans/carte.py:621](ecrans/carte.py#L621)

- L'écran. Sans aucune position, la carte s'ouvre sur la liste ; si les points affichés n'en ont pas, elle montre la liste à la place d'un fond vide (`_sans_positions`). Quand des sons attendent, un seul bouton : « Mettre la carte à jour » s'ils sont préparés, « Reprendre l'analyse » si une analyse arrêtée s'en charge, sinon « Analyser un dossier ».

## `ecrans/exploration.py` : les autres vues de la carte

Les autres vues de la carte : `liste`, `arborescence`, `tableau`. Chacune reçoit la vue et les points à montrer (ceux que les filtres laissent), et rend l'identifiant du point qu'on vient de choisir, ou None : l'écran « Carte » en fait ce qu'il fait d'un clic sur la carte. Un clic sur un enregistrement, lui, ouvre l'écoute.

`afficher` les réunit avec leur sélecteur, pour les montrer sans la carte.

Tests : [`tests/naturaliste/test_ecoute.py`](../../tests/naturaliste/test_ecoute.py).

#### `afficher()` — [ecrans/exploration.py:37](ecrans/exploration.py#L37)

- La vue demandée.

#### `liste(vue, points=None, etroite=False)` — [ecrans/exploration.py:80](ecrans/exploration.py#L80)

- Tous les points, triables par colonne. C'est aussi la voie du clavier. `etroite` : à côté du panneau de la carte, sans ce que le panneau dit déjà ; le début y reste, car un même enregistreur posé deux fois fait deux points.

#### `arborescence(vue, points=None)` — [ecrans/exploration.py:169](ecrans/exploration.py#L169)

- Site, point, jour, enregistrement. Rien n'est lu ni dessiné sous une ligne fermée. Un site de plus de 100 points (`POINTS_D_UN_SITE`) s'ouvre par morceaux : chaque ligne est un bouton, et neuf cents prenaient cinq secondes par clic.

#### `tableau(vue, points=None)` — [ecrans/exploration.py:276](ecrans/exploration.py#L276)

- Sites en lignes, mois ou heures en colonnes. Il se lit, il ne se clique pas.

## `ecrans/point.py` : la fiche d'un point

Écran « Fiche d'un point », ouvert avec `?point=<identifiant>` : ce que l'on sait du point, le programme d'enregistrement, les nombres, les courbes et la liste des enregistrements.

Tests : [`tests/naturaliste/test_carte_et_fiche.py`](../../tests/naturaliste/test_carte_et_fiche.py), [`tests/naturaliste/test_assemblage.py`](../../tests/naturaliste/test_assemblage.py).

#### `afficher()` — [ecrans/point.py:28](ecrans/point.py#L28)

- L'écran. Un point réservé n'a ni nombre, ni courbe, ni score, et le dit ; un point pas encore analysé dit pourquoi il n'a pas de courbe (`courbes.empechement`).

#### `donner_la_position(vue, p)` — [ecrans/point.py:127](ecrans/point.py#L127)

- La fenêtre « Donner sa position » d'un point : latitude et longitude écrites à la main, rangées par `positions.poser`. Une première position lève le filtre d'une analyse (`carte.limiter`) ; en corriger une le laisse. Ouverte par la carte et par la fiche.

## `ecrans/ecoute.py` : l'écoute guidée, une réponse à la fois

Écran « Écoute ». Paramètres de l'adresse, tous facultatifs :

- `point` : le point d'écoute ; sans lui, tout le projet ;
- `objectif` : un de `ecoute.OBJECTIFS` ; sans lui, on choisit ;
- `enregistrement` : écouter celui-là, en entier, sans file.

La file se prépare une fois et reste dans la session : redemander la vue après chaque réponse relirait tout le projet. La carte se refait au retour. Rien de ce que le modèle pense ne se montre avant la réponse.

Tests : [`tests/naturaliste/test_ecoute.py`](../../tests/naturaliste/test_ecoute.py), [`tests/naturaliste/test_assemblage.py`](../../tests/naturaliste/test_assemblage.py).

#### `afficher()` — [ecrans/ecoute.py:57](ecrans/ecoute.py#L57)

- L'écran. Le retour mène là d'où l'on vient (`_origine`) : carte, modèles ou fiche.

## `ecrans/importer.py` : la fenêtre « Importer les positions »

La fenêtre « Importer les positions » : une table simple, un bilan, puis l'enregistrement.

Tests : [`tests/naturaliste/test_carte_et_fiche.py`](../../tests/naturaliste/test_carte_et_fiche.py).

#### `en_csv(contenu, nom)` — [ecrans/importer.py:33](ecrans/importer.py#L33)

- Un classeur Excel devient la table que `positions.lire` sait lire ; le reste ne change pas. La feuille lue est celle dont les en-têtes conviennent le mieux (`positions.entete`) ; une date d'Excel redevient un jour.

#### `ouvrir()` — [ecrans/importer.py:62](ecrans/importer.py#L62)

- La fenêtre.

## `ecrans/analyser.py` : l'onglet Analyser

Écran « Analyser » : choisir un dossier, vérifier, attendre, lire le résultat. Un seul de ces quatre moments est à l'écran, et il se déduit de ce qui est sur le disque : fermer la page ou l'application ne perd rien.

Tests : [`tests/naturaliste/test_analyser.py`](../../tests/naturaliste/test_analyser.py).

#### `afficher()` — [ecrans/analyser.py:37](ecrans/analyser.py#L37)

- L'écran. `_sur_la_carte` mène à la carte limitée aux points de l'analyse.

#### `commencer(vue, point=None)` — [ecrans/analyser.py:92](ecrans/analyser.py#L92)

- Depuis la carte ou une fiche : analyse ce seul point, ou, sans `point`, tout ce qui attend dans le projet (`restants`). Pendant une analyse, y mène.

#### `inachevees(projet)` — [ecrans/analyser.py:117](ecrans/analyser.py#L117)

- Les dossiers de travail des analyses qui n'ont pas de résultat : en cours, ou à reprendre.

#### `restants(projet)` — [ecrans/analyser.py:111](ecrans/analyser.py#L111)

- Les enregistrements du projet qui attendent le modèle en service (après un changement de modèle, par exemple). Pas ceux d'une analyse inachevée : « Reprendre » s'en charge.

## `ecrans/modeles.py` : l'onglet Modèles

Écran « Modèles » : le modèle en service, comment l'améliorer, les autres, l'historique.

Trois vues sous la même adresse : l'atelier ; `?modele=ID`, la fiche d'un modèle ; `?comparer=ID`, ce modèle face à celui en service. Un identifiant périmé ramène à l'atelier. Rien n'est mesuré sur le jeu réservé tant qu'on n'a pas ouvert une comparaison.

Tests : [`tests/naturaliste/test_modeles.py`](../../tests/naturaliste/test_modeles.py).

#### `afficher()` — [ecrans/modeles.py:24](ecrans/modeles.py#L24)

- L'écran, ou la comparaison de deux modèles. Ouvrir la page ne mesure rien.

## `projet.py` : le projet ouvert, la lecture seule, la garde des enregistrements réservés

Le projet ouvert : réglages, cibles, base, lecture seule. Et la garde du jeu de test.

Un processus sert un seul projet : ses cibles sont lues à l'import de `kit.inputs.labels`.

**Lecture seule.** Un projet qui déclare une partition d'évaluation (`plan.partition_file`) est un projet d'étude : il s'ouvre en lecture seule, sauf s'il a été créé par l'application. Un projet peut aussi le demander (`lecture_seule` dans `preferences.json`). Aucune fonction n'écrit alors dans son dossier : `Projet.ecrire` lève `ProjetEnLectureSeule`, la base n'est ouverte que par `pipeline.read_only_database`, et les agrégats vont dans le dossier personnel.

**Garde.** Les enregistrements réservés à l'évaluation d'un modèle ne montrent ni score, ni son : les voir fausserait le jugement. La garde échoue fermée : si la liste des réservés ne peut pas être établie, tous les scores du projet sont masqués. Elle est relue à chaque changement de la base, car un enregistrement ajouté sur un point réservé l'est aussi.

Tests : [`tests/naturaliste/test_points_et_garde.py`](../../tests/naturaliste/test_points_et_garde.py).

#### `Cible` — [projet.py:40](projet.py#L40)

- Code, nom, bande de fréquences, heures favorables.

#### `Garde` — [projet.py:48](projet.py#L48)

- `reserves` : enregistrements jamais montrés. `scores_masques` : la liste n'a pas pu être établie, aucun score du projet ne se montre ; `raison` le dit pour l'écran.
- `verifier` : À appeler avant de lire un son ou un score : l'identifiant peut venir de l'adresse de la page. Lève `EnregistrementReserve` ; quand la garde est fermée, rien n'est lisible.

#### `Projet` — [projet.py:70](projet.py#L70)

- Dossier, réglages, cibles, lecture seule. `ecrire` et `interdire_ecriture` refusent un projet en lecture seule ; `lire` ouvre la base sans droit d'écrire.
- `interdire_ecriture` : Première ligne de toute fonction qui écrit, base ou fichier.
- `lire` : La base en lecture seule, le temps du bloc ; None si le projet n'en a pas encore. À ne pas garder ouverte : une base ouverte ainsi peut ne pas voir un calcul qui démarre.
- `ecrire` : La base en écriture, le temps du bloc.
- `verifier_disque` : Une base rangée hors du projet, dans un dossier disparu : un disque débranché, pas un projet neuf.

#### `ouvrir(dossier)` — [projet.py:148](projet.py#L148)

- Le projet de `dossier`, dont ce processus doit servir les cibles (`KIT_DETECTEUR`).

#### `fichier_partition(projet)` — [projet.py:210](projet.py#L210)

- La liste des points réservés que déclare `plan.partition_file` ; None sans partition.

#### `dates_des_reglages(dossier)` — [projet.py:215](projet.py#L215)

- Dates de `detecteur.yaml`, `local.yaml` et `cibles.yaml` : un réglage changé à la main se voit sans relancer l'application.

#### `dates_de_la_garde(projet)` — [projet.py:221](projet.py#L221)

- Les fichiers dont la garde dépend : la partition et les jeux gelés.

#### `cle_garde(projet, con)` — [projet.py:248](projet.py#L248)

- Ce dont la garde dépend : `dates_de_la_garde`, les réglages du plan (`plan`), les enregistrements et leur lieu (un site corrigé en base peut faire entrer un enregistrement dans un point réservé sans que leur nombre change), les modèles.

#### `lire_garde(projet)` — [projet.py:259](projet.py#L259)

- La garde du projet, telle que le disque la donne maintenant.

## `donnees.py` : la seule porte vers les scores et les décisions

La seule porte vers les scores et les décisions d'un projet.

Aucun autre module de `kit/naturaliste/` ne lit ces deux tables (un test le vérifie) : la garde du jeu de test est appliquée ici, à la source, et aucun écran ne peut l'oublier. Un enregistrement réservé n'a ni score, ni statut, ni note dans ce que ce module rend : des cases vides, pas des zéros.

**Vitesse.** Relire des millions de scores prend des secondes. Le meilleur score de chaque enregistrement est donc gardé dans `agregats/scores_<empreinte>.parquet`, effaçable sans perte. Son empreinte change avec le modèle, les réservés et les décisions, pas avec les écoutes : une réponse ne fait relire aucun score. Le reste (points, états, écoutes) se refait en mémoire.

Tests : [`tests/naturaliste/test_points_et_garde.py`](../../tests/naturaliste/test_points_et_garde.py).

#### `Vue` — [donnees.py:54](donnees.py#L54)

- Tout ce qu'un écran de lecture reçoit, pour une cible et le modèle en service. Partagée entre les écrans : ne jamais modifier ses tables, en prendre une copie. `conclut` : le modèle en service a un seuil ; sans lui, ni détection ni « aucune détection » ne se montre.
- `point` : La ligne d'un point ; None s'il n'existe plus (une adresse peut être vieille).

#### `note(scores, modele)` — [donnees.py:101](donnees.py#L101)

- La note sur 10 : 5 au seuil, indépendante de l'échelle du modèle. Ce n'est pas une probabilité. Vide si le modèle n'a pas de pente ou pas de seuil.

#### `cle(projet, cible)` — [donnees.py:110](donnees.py#L110)

- Change dès que quelque chose d'affiché a pu changer : base, positions, modèle, réglages, liste des réservés.

#### `charger(projet, cible, modele=None)` — [donnees.py:124](donnees.py#L124)

- La vue d'un projet pour une cible, avec `modele` ou celui en service.

#### `trop_aigu(bas_hz, f_e)` — [donnees.py:154](donnees.py#L154)

- Un son qui commence à `bas_hz` est-il au-dessus de tout ce que garde un enregistrement échantillonné à `f_e` (la moitié de `f_e`) ? Un enregistreur qui ne peut pas le capter ne prouve pas son silence. Non quand `f_e` n'est pas connue. `f_e` : un nombre ou une colonne.

#### `ecoutable(vue, enregistrement)` — [donnees.py:200](donnees.py#L200)

- Le son peut-il être joué ? Non pour un réservé, ni tant que la garde est fermée.

#### `derniere_decision(con, seuils)` — [donnees.py:208](donnees.py#L208)

- Parmi `seuils`, le `threshold_id` des décisions les plus récentes.

#### `analyses(projet, modele)` — [donnees.py:219](donnees.py#L219)

- Enregistrements déjà passés par ce modèle : ceux qui ont une décision à son seuil. C'est la seule preuve : `stock_channels` compte aussi des enregistrements perdus lors d'un arrêt net. Réservés compris : sert au calcul (« rien n'est analysé deux fois »), jamais à l'écran.

#### `passages(projet, modele, enregistrement, n=5, sauf=())` — [donnees.py:308](donnees.py#L308)

- Les `n` meilleurs passages d'un enregistrement, sans recouvrement, le mieux noté d'abord : `debut_s, fin_s, score, note, signale`. `sauf` : des morceaux déjà écoutés, dont les passages ne comptent plus. Lève `EnregistrementReserve` pour un réservé.

#### `signales_restants(projet, modele, cible, ids)` — [donnees.py:438](donnees.py#L438)

- `recording_id, start_s` des passages signalés, sans ceux où une écoute n'a rien entendu. Lit des scores : à n'appeler que sur des enregistrements que la garde laisse montrer.

#### `cherches(extraits, intervalles, cible)` — [donnees.py:464](donnees.py#L464)

- Les extraits où cette cible a été cherchée : ceux qui la nomment dans `conditions.targets` (ou ne nomment rien), et ceux qui portent un de ses intervalles.

#### `en_vigueur(extraits)` — [donnees.py:476](donnees.py#L476)

- Sans les extraits qu'un plus récent couvre en entier : une correction les a remplacés. C'est la règle de `dataset.current_intervals`, appliquée à l'extrait lui-même.

#### `sans_avis(etiquette, cible)` — [donnees.py:495](donnees.py#L495)

- Un extrait sans intervalle dont l'étiquette ne tranche pas sur la cible (« pas sûr ») : il ne vaut pas « rien entendu ».

#### `relire_ecoutes(vue, rec)` — [donnees.py:422](donnees.py#L422)

- Ces enregistrements de la vue, avec leurs écoutes relues en base : pendant un calcul, la `Vue` de l'écran date d'avant les dernières.

#### `moments_entendus(projet, cible, ids)` — [donnees.py:504](donnees.py#L504)

- `recording_id, start_s, end_s, annotator, created_at` : là où la cible a été entendue, sans doute et sans correction depuis, dans ces enregistrements, par qui et quand. Une annotation d'avant les intervalles ne dit pas à quel moment : elle n'y est pas.

#### `reunir(morceaux)` — [donnees.py:535](donnees.py#L535)

- Les mêmes morceaux d'enregistrement, ceux qui se touchent n'en faisant qu'un.

#### `dans(morceaux, a, b)` — [donnees.py:546](donnees.py#L546)

- Un de ces morceaux couvre-t-il tout le passage, à 0,05 s près ?

## `points.py` : les points d'écoute

Les points d'écoute : période de pose, état, protocole.

Point = (jeu, site, enregistreur, période). Le même enregistreur sert à plusieurs endroits, et au même endroit à plusieurs dates.

**Période**, dans l'ordre : les dates de la table des positions ; celles du relevé (`qc.surveys`) ; sinon on coupe la suite des enregistrements d'un même lieu

- après plus de `TROU_J` jours sans enregistrement (convention : plus long qu'une carte pleine, plus court que l'écart entre deux campagnes) ;
- après plus d'un jour si l'enregistreur a servi ailleurs entre-temps. Un jour, parce que beaucoup de projets nomment « M1 » le premier micro de chaque site : deux homonymes qui tournent en même temps s'entrelacent à l'heure, et couperaient sinon à chaque enregistrement.

**État**, pour une cible et un modèle : `etats`, règles lues de haut en bas, la première vraie l'emporte (`ETATS`). Seule une oreille confirme. Le mot « absent » n'existe pas ici.

Tests : [`tests/naturaliste/test_points_et_garde.py`](../../tests/naturaliste/test_points_et_garde.py), [`tests/naturaliste/test_assemblage.py`](../../tests/naturaliste/test_assemblage.py).

#### `maintenant()` — [points.py:70](points.py#L70)

- L'heure de l'ordinateur ; les tests la remplacent, leurs enregistrements inventés sont datés de 2030.

#### `date_possible(dates)` — [points.py:74](points.py#L74)

- Faux pour une date d'avant 2000 ou d'après aujourd'hui (un jour de marge pour le décalage horaire) : un enregistreur dont l'horloge s'est remise à zéro. Son heure ne vaut rien non plus, et l'enregistrement compte partout comme s'il n'avait pas de date.

#### `attribuer(rec, positions, releves=None)` — [points.py:134](points.py#L134)

- Identifiant du point de chaque enregistrement. `rec` : `jeu, site, enregistreur, lieu, debut_local` (heure locale, NaT sans date) et `releve` si `releves` est donné. L'identifiant vient du lieu et du premier jour : il change si l'on ajoute des enregistrements plus anciens, donc rien de durable ne s'y accroche. Sans date, deux dossiers (jeux) d'un même enregistreur au même site ne se distinguent par rien à l'écran : ils font un seul point.

#### `alertes_attendues(n, taux)` — [points.py:185](points.py#L185)

- Nombre de détections que des fausses alertes seules peuvent donner sur `n` enregistrements : 97,5e centile d'une loi bêta-binomiale, plus large que la binomiale parce que le taux change d'un point à l'autre (`RESSEMBLANCE`). None : taux non mesuré par enregistrement.

#### `taux_par_enregistrement(modele, duree_s)` — [points.py:199](points.py#L199)

- Fausses alertes par enregistrement, borne haute ; None si le modèle n'a pas été mesuré ainsi (seuil choisi par fenêtre, le réglage par défaut du kit).

#### `mesure_trop_courte(modele, duree_s)` — [points.py:243](points.py#L243)

- Ces enregistrements durent-ils bien plus que ceux où les fausses alertes ont été comptées ? Non quand l'une des deux durées n'est pas connue (modèle mesuré avant qu'elle soit gardée).

#### `etat(ligne, modele, masque)` — [points.py:251](points.py#L251)

- Le code d'état d'un point d'après ses nombres ; règles dans l'ordre de la conception.

#### `resumer(rec, positions, modele, heures, entendus, masque)` — [points.py:283](points.py#L283)

- Une ligne par point (`COLONNES_POINTS`), l'état le plus fort d'abord. `rec` : la table des enregistrements de `donnees.charger`, sans aucun score de réservé. `entendus` : entendus à l'oreille sur tout le projet, réservés compris : l'oreille suffit. `n_dementis` : enregistrements signalés par le modèle, puis écartés à l'écoute.

#### `protocole(rec)` — [points.py:420](points.py#L420)

- Ce que les fichiers d'un point disent du programme d'enregistrement ; `rec` : ses lignes de `Vue.enregistrements`, réservés et écartés compris (le programme ne dépend pas de l'analyse). None sous 20 enregistrements datés. Sinon : `regulier`, `duree_s` et `intervalle_s` (None s'ils varient), `continu`, `jour_et_nuit`, `plages` (heures couvertes au moins un jour sur deux : `[(18, 6)]`), `pas_jours` (4 : un jour sur quatre, ou une nuit si `par_nuit`), `n_manquants` (créneaux sans fichier, ces jours-là seulement), `duree_min_s`, `duree_max_s`. Le premier et le dernier jour, souvent incomplets, ne comptent pas quand il y en a au moins trois. La phrase est `textes.protocole`.

## `courbes.py` : part des enregistrements avec détection, par heure, jour et mois

Les séries d'un point d'écoute : par heure, par mois, par jour. Aucune lecture de scores ici, sauf par `activity.hourly_detections` pour les fichiers de plus d'une heure et demie, et seulement pour des enregistrements que la garde laisse montrer : tout part de `Vue.enregistrements`, où un réservé n'a déjà plus ni statut, ni note.

Un enregistrement compte comme « avec détection » s'il est signalé et non démenti, ou si la cible y a été entendue. Une heure ou un mois sans enregistrement est un blanc, jamais un zéro.

L'intervalle est celui de Wilson à 95 %, sur les **jours** et non sur les enregistrements : deux fichiers de la même heure du même jour ne sont pas deux preuves. C'est un choix prudent.

Tests : [`tests/naturaliste/test_carte_et_fiche.py`](../../tests/naturaliste/test_carte_et_fiche.py).

#### `decoupes(vue, point)` — [courbes.py:45](courbes.py#L45)

- Des fichiers de ce point comptent-ils à chacune de leurs heures ? `par_heure` compte alors des heures d'enregistrement, et non des enregistrements.

#### `tranches(vue, t)` — [courbes.py:51](courbes.py#L51)

- Découpe un fichier de plusieurs heures à chacune de ses heures. Le kit marque une heure dès un passage signalé ; ici, seules comptent celles où reste un passage signalé qu'aucune écoute n'a démenti, ou une présence entendue. Sert aux courbes et au tableau par heure.

#### `empechement(vue, point)` — [courbes.py:110](courbes.py#L110)

- Pourquoi ce point n'a pas de courbe, en une phrase ; None s'il peut en avoir une.

#### `rien(p, heures, jours)` — [courbes.py:130](courbes.py#L130)

- La phrase qui remplace des courbes nulles, avec l'effort.

#### `par_heure(vue, point)` — [courbes.py:145](courbes.py#L145)

- `heure, k, n, jours, part, bas, haut`, 24 lignes. `part` = k / n ; NaN sans enregistrement ; `bas` et `haut` NaN sous `MIN_JOURS` jours.

#### `par_jour(vue, point)` — [courbes.py:155](courbes.py#L155)

- `jour, k, n, jours, part, bas, haut`, du premier au dernier jour, sans intervalle : un jour seul ne se répète pas.

#### `par_mois(vue, point)` — [courbes.py:167](courbes.py#L167)

- `mois, k, n, jours, part, bas, haut` : part des **jours** avec au moins une détection (`n` = `jours`), mois du calendrier dans l'ordre. Une phrase quand la période est trop courte.

#### `effort_inegal(vue, point)` — [courbes.py:183](courbes.py#L183)

- Le nombre d'enregistrements par jour varie-t-il du simple au double d'un mois à l'autre ? Un jour très échantillonné a plus de chances d'avoir une détection.

#### `niveau_fausses_alertes(vue, point)` — [courbes.py:194](courbes.py#L194)

- Part des enregistrements que des fausses alertes seules peuvent signaler : le nombre de la phrase d'état (`alertes_attendues`) rapporté aux enregistrements analysés ; None si le modèle n'a pas été mesuré ainsi, ou si les fichiers sont découpés par heure.

#### `niveau_par_jour(vue, point)` — [courbes.py:204](courbes.py#L204)

- Part des jours que des fausses alertes seules peuvent marquer : il suffit d'une dans la journée. Pour un jour ordinaire du point (nombre médian d'enregistrements), en supposant les fausses alertes sans lien entre elles.

#### `heures_du_lieu(vue, jeu)` — [courbes.py:213](courbes.py#L213)

- « heure locale (UTC−3) », ou l'aveu que le décalage du lieu n'est pas réglé.

## `exploration.py` : les tables de la liste, de l'arborescence et du tableau

Les tables des autres vues de la carte : liste des points, jours et enregistrements d'un point, tableau croisé. Tout part de la `Vue`, où un réservé n'a ni score ni statut : rien ici ne peut le montrer, et les comptes le laissent de côté.

Tests : [`tests/naturaliste/test_ecoute.py`](../../tests/naturaliste/test_ecoute.py).

#### `analyses(rec)` — [exploration.py:17](exploration.py#L17)

- Vrai pour un enregistrement analysé et montrable. La colonne a trois valeurs : vide pour un réservé.

#### `detectes(rec)` — [exploration.py:23](exploration.py#L23)

- Avec détection : la cible y a été entendue, ou le modèle le signale et aucune écoute ne l'a démenti.

#### `entendu_connu(points)` — [exploration.py:30](exploration.py#L30)

- Le nombre d'enregistrements où la cible a été entendue veut-il dire quelque chose ? Seulement si l'on a écouté ici, ou si elle y est confirmée (réservés compris).

#### `liste(points)` — [exploration.py:36](exploration.py#L36)

- Une ligne par point, dans l'ordre de `points` (l'état le plus fort d'abord). Ce qui n'a pas été cherché, ou qu'on n'a pas le droit de montrer, est vide, pas nul.

#### `jours(rec)` — [exploration.py:61](exploration.py#L61)

- Les jours d'un point, dans l'ordre : `jour` (AAAA-MM-JJ ou « sans date »), `n`, `analyses`, `detections`, `reserves`.

#### `du_jour(rec, jour, conclut=True)` — [exploration.py:75](exploration.py#L75)

- Les enregistrements d'un jour, par heure : leur heure, leur durée, leur score, leur écoute et ce qu'en dit le modèle ou pourquoi un score manque. `conclut` : le modèle a-t-il un seuil ?

#### `croiser(vue, points, colonnes='mois')` — [exploration.py:98](exploration.py#L98)

- Le tableau croisé, au format long : `site, colonne, n, analyses, detections`. Une case sans enregistrement n'a pas de ligne : rien n'y a été cherché, ce n'est pas un zéro. Les réservés, les écartés et les sans date n'y sont pas (`hors_tableau` les compte).

#### `hors_tableau(vue, points)` — [exploration.py:124](exploration.py#L124)

- Ce que le tableau croisé laisse de côté : `reserves`, `ecartes`, `sans_date`, et `a_analyser`, ceux qui attendent d'être analysés.

#### `teinte_de(part)` — [exploration.py:139](exploration.py#L139)

- Fond d'une case du tableau croisé, selon la part des enregistrements avec détection. Zéro reste blanc.

## `positions.py` : la table des positions

La table des positions des points d'écoute, `positions.csv` dans le dossier de l'application.

Colonnes : `jeu, site, enregistreur, debut, fin, latitude, longitude, origine`. `origine` vaut `GPS` ou `inventée` : une position inventée est marquée à l'écran et dans tout export. Les dates (jours locaux, inclus) disent pendant quelle période l'enregistreur était à cet endroit ; vides, la ligne vaut pour toutes. Une ligne se rattache par (jeu, site, enregistreur, dates), jamais par l'identifiant d'un point, qui change si l'on ajoute des enregistrements plus anciens.

`lire` accepte ce que produit un Excel français : `;` ou `,`, virgule décimale, UTF-8, UTF-16, Windows-1252 ou codage du Mac, titre au-dessus des en-têtes ; et ce qu'affiche un GPS (`_un_degre`). Chaque import garde le précédent à côté, daté.

Tests : [`tests/naturaliste/test_carte_et_fiche.py`](../../tests/naturaliste/test_carte_et_fiche.py).

#### `ImportPositions` — [positions.py:66](positions.py#L66)

- Le bilan d'une table, avant de l'enregistrer. `table` : lignes reconnues ; `refusees` : (numéro de ligne du fichier, raison) ; `places` : points d'écoute qui auront une position ; `a_completer` : points écrits sans latitude ni longitude, ce qui n'est pas une faute ; `inversees` : latitude et longitude semblent échangées dans toute la table (`echanger` les remet) ; `sens_ecrit` : une ligne au moins dit sans doute possible laquelle est laquelle ; `hors_dates` : lignes gardées, mais dont les dates ne sont celles d'aucun enregistrement du point ; `numeros` : le numéro, dans le fichier, de chaque ligne de `table` ; `non_lues` : les colonnes remplies dont le nom ne dit rien ici, telles qu'elles sont écrites.

#### `fichier(projet)` — [positions.py:87](positions.py#L87)

- `positions.csv`.

#### `charger(projet)` — [positions.py:91](positions.py#L91)

- La table enregistrée ; vide (avec ses colonnes) s'il n'y en a pas, ou si elle ne se lit plus (`illisible`). Quelqu'un a pu l'ouvrir dans Excel et l'enregistrer : séparateur, virgule décimale, dates et accents d'Excel se lisent aussi.

#### `illisible(projet)` — [positions.py:98](positions.py#L98)

- La table est là, mais ne se lit pas : la carte doit le dire. Elle n'est pas perdue, `enregistrer` la garde à côté.

#### `entete(texte)` — [positions.py:147](positions.py#L147)

- (combien de colonnes voulues la meilleure ligne d'en-têtes nomme, son séparateur, son rang), dans les dix premières lignes : un titre, ou « sep=; » écrit pour Excel, peut la précéder.

#### `cle(valeur)` — [positions.py:227](positions.py#L227)

- Un nom de site ou d'enregistreur, pour les comparer : NFC, sans casse ni espace autour.

#### `sans_accent(nom)` — [positions.py:232](positions.py#L232)

- Un nom sans accent, ni casse, ni espace de trop : « prés du bas » vaut « Pres du Bas ». C'est aussi l'ordre de toutes les listes de lieux.

#### `rattacher(table, points)` — [positions.py:239](positions.py#L239)

- `table`, où un nom qu'Excel a pris pour un nombre (« 001 » devenu « 1 ») retrouve celui du projet, si un seul site et enregistreur peut être le sien.

#### `lire(source, points, origine=GPS)` — [positions.py:265](positions.py#L265)

- Lit une table et la confronte aux points du projet (`Vue.points`). N'enregistre rien. Rend un `ImportPositions` ; `ErreurClaire` si le fichier n'est pas une telle table. Une colonne vide en trop est ignorée ; une ligne qui a trop de valeurs (virgules décimales dans un fichier à virgules) est refusée et nommée. Deux positions différentes (plus de 20 m environ) pour un même enregistreur au même moment : les deux lignes sont laissées de côté et nommées, l'application ne choisit pas. Une position inventée relue à l'identique reste inventée ; la colonne « position » d'un export se lit aussi. `origine` : celle des lignes qui ne disent pas la leur. Un fichier à virgules où tous les degrés sont entiers, et une autre colonne aussi, est refusé avec le remède : ce sont des virgules décimales.

#### `echanger(lu)` — [positions.py:444](positions.py#L444)

- La table avec latitude et longitude échangées, quand elles paraissent inversées.

#### `loin(table, ancienne)` — [positions.py:449](positions.py#L449)

- Une position lue est-elle à plus de `LOIN_DEGRES` de toutes celles relevées avant ? Deux colonnes échangées ne se voient pas autrement quand les deux nombres restent sous 90.

#### `conseil_loin(table, ancienne)` — [positions.py:462](positions.py#L462)

- D'une table trop loin (`loin`) : la faute qui l'explique, si l'une des deux courantes le fait. Vide sinon.

#### `PositionLointaine` — [positions.py:497](positions.py#L497)

- Peut-être juste, sans doute une faute de frappe : à la personne de le dire.

#### `enregistrer(projet, table)` — [positions.py:501](positions.py#L501)

- Remplace la table du projet ; l'ancienne est gardée à côté (`positions_<date>.csv`, à la microseconde). Sous `fichiers.verrou`, comme `ajouter`, `poser` et `dossiers.renommer`, qui la lisent puis la réécrivent. Permis en lecture seule : la table est alors dans le dossier personnel.

#### `ajouter(projet, nouvelle)` — [positions.py:524](positions.py#L524)

- Enregistre une table importée, avec les lignes qu'elle ne remplace pas (`completer`), telles qu'elles sont maintenant : un autre onglet a pu en poser une depuis que le bilan s'affiche.

#### `completer(ancienne, nouvelle)` — [positions.py:531](positions.py#L531)

- La table neuve, plus les lignes d'avant qu'elle ne remplace pas : importer deux points ne doit pas effacer les autres. Remplacée : même site, même enregistreur, même jeu (ou aucun dans la ligne neuve), dates qui se touchent (une date vide vaut toujours). Une ligne neuve datée ne remplace pas une ligne sans date : celle-ci vaut encore pour les autres périodes.

#### `isolees(table)` — [positions.py:474](positions.py#L474)

- (rang, faute probable) des lignes à l'écart des autres dans une table, dès le premier import, quand rien d'enregistré ne permet encore de comparer. Vide sous trois lignes, ou si la moitié est à l'écart : les points sont alors vraiment dispersés.

#### `poser(projet, points, point, latitude, longitude, meme_loin=False)` — [positions.py:572](positions.py#L572)

- Enregistre la position d'un seul point, écrite à la main. Lue comme une table d'une ligne : mêmes refus, mêmes formes acceptées. Un autre point du même enregistreur, à d'autres dates, garde la sienne. `ErreurClaire` si elle ne se lit pas ; `PositionLointaine` si elle est loin de toutes les autres, sauf avec `meme_loin`.

#### `a_remplir(points)` — [positions.py:623](positions.py#L623)

- Table à compléter, avec les points du projet, qu'un Excel français ouvre bien. Une position inventée y est à écrire : recopiée, elle reviendrait comme une position relevée. Le jeu et les dates seulement là où ils séparent deux points d'un même endroit : ailleurs, ils priveraient de position les enregistrements ajoutés plus tard. Une colonne sans rien à dire n'y est pas. Les points sans position viennent d'abord, puis par site et enregistreur.

#### `placer(points, table)` — [positions.py:651](positions.py#L651)

- `latitude`, `longitude` et `position` (GPS, inventée, absente) de chaque point, même index que `points`. Une ligne s'applique si site et enregistreur sont les mêmes, le jeu aussi s'il est dit, et si ses dates recouvrent celles du point ; la plus précise l'emporte (le plus de jours communs, puis une ligne datée, puis une ligne qui dit le jeu).

## `export.py` : GeoPackage, GeoJSON, classeur Excel

Les exports : GeoPackage et GeoJSON pour QGIS, classeur pour Excel. Une ligne par point d'écoute, avec les mêmes nombres et les mêmes phrases qu'à l'écran, puisque tout part de la `Vue`.

- Ce qui n'a pas été mesuré est une case **vide**, jamais un zéro : un point réservé n'a pas « 0 enregistrement analysé », un point pas encore analysé n'a pas « 0 détection ».
- Une position inventée se lit dans la colonne `position`, dans le nom de la couche et dans celui du fichier : une colonne se perd dans QGIS, un nom de couche non.

Le GeoPackage est écrit avec la bibliothèque standard (norme OGC 12-128r15, version 1.3) : aucune dépendance de géomatique n'est présente dans le projet.

Tests : [`tests/naturaliste/test_carte_et_fiche.py`](../../tests/naturaliste/test_carte_et_fiche.py).

#### `table(vue, points=None)` — [export.py:111](export.py#L111)

- Les colonnes d'export (`COLONNES`), puis `latitude` et `longitude`. Le nombre de détections reste vide si le modèle ne conclut pas. `points` : les lignes de `Vue.points` à garder, toutes par défaut.

#### `couche(t)` — [export.py:164](export.py#L164)

- Le nom de la couche ; il dit les positions inventées (`INVENTEES`, que l'import des positions relit dans le nom d'un fichier).

#### `nom_fichier(vue, extension, points=None)` — [export.py:168](export.py#L168)

- « Projet_cible_2030-01-31.gpkg », sans caractère qu'un disque refuse.

#### `geojson(vue, chemin, points=None)` — [export.py:186](export.py#L186)

- La couche en GeoJSON.

#### `geopackage(vue, chemin, points=None)` — [export.py:210](export.py#L210)

- La couche en GeoPackage, écrite avec `sqlite3` : aucune dépendance de plus.

#### `excel(vue, chemin, points=None)` — [export.py:286](export.py#L286)

- Trois feuilles : « Points », « Enregistrements » (réservés compris, sans score) et « À lire », le sens des colonnes.

#### `octets(vue, extension, points=None)` — [export.py:384](export.py#L384)

- Le contenu du fichier, pour un bouton de téléchargement.

## `ecoute.py` : les files d'écoute, le son et son image, les réponses à ranger

L'écoute : quels passages proposer, le son à jouer, les réponses à ranger.

**Files** (`file`). « confirmer » : ce que le modèle signale et que personne n'a écouté, puis ce qui touche une écoute déjà faite, puis les « Pas sûr » dits une seule fois ; à défaut, ceux dits deux fois ou plus, puis les mieux notés. « mieux » : les mieux notés de ce qu'il ne signale pas. Un par jour et par point d'abord, sinon les dix premiers sont souvent la même averse. « aider » : les plus proches du seuil. « hasard » : un tirage parmi ce que le modèle écarte, rangé sur le disque par `kit.evaluation.elusion` et repris là où on l'a laissé (`tirer`, `bilan`). « parcourir » : un tirage simple, quand aucun modèle n'est passé, après les longs enregistrements déjà commencés : seul un enregistrement fini sert d'absence. « confirmes » : les passages déjà entendus, à réécouter ; on n'y répond pas. Aucune file ne contient un enregistrement réservé à l'évaluation, ni un écarté par le contrôle des sons.

**Réponses** (`repondre`, `corriger`). Une réponse nourrira le prochain modèle, donc elle ne dit que ce que la personne a dit :

- « Entendu » : la cible sur le moment indiqué ; le reste de ce qui a été joué est incertain ;
- « Rien » : tout ce qui a été joué est sans la cible ;
- « Pas sûr » : tout ce qui a été joué est douteux.

À plusieurs cibles, chacune garde sa réponse : l'extrait n'est « cherché » (`conditions.targets`) que pour celles où l'on n'a rien entendu, et les autres y ont leurs intervalles. Rien n'est effacé : une correction s'ajoute, à la même étendue, et l'emporte par sa date.

Tests : [`tests/naturaliste/test_ecoute.py`](../../tests/naturaliste/test_ecoute.py), [`tests/naturaliste/test_assemblage.py`](../../tests/naturaliste/test_assemblage.py).

#### `etendue(debut_s, fin_s, duree_s)` — [ecoute.py:92](ecoute.py#L92)

- Ce qu'on joue autour d'un passage : `PASSAGE_S`, ou le passage s'il est plus long, sans sortir de l'enregistrement ; tout l'enregistrement s'il est court (`ENTIER_S`).

#### `entier(projet, debut_s, fin_s, duree_s)` — [ecoute.py:104](ecoute.py#L104)

- L'enregistrement entier ; trop long, la tranche de cinq minutes qui contient le passage.

#### `file(vue, objectif, point=None, n=TAILLE)` — [ecoute.py:120](ecoute.py#L120)

- Les `n` passages à écouter (`COLONNES`), dans l'ordre. `note` ne se montre qu'après la réponse ; `pas_sur` : combien de fois ce passage a déjà reçu « Pas sûr ». « hasard » rend ce qui reste du tirage en cours, vide s'il n'y en a pas. « parcourir » relit les écoutes dans la base : la `Vue` est figée pendant une analyse ; les longs enregistrements commencés sans rien entendre viennent d'abord, le plus près de la fin en tête, puis les jamais écoutés, puis les autres ; chacun à sa première tranche jamais écoutée.

#### `suite(vue, point=None)` — [ecoute.py:182](ecoute.py#L182)

- L'objectif d'une nouvelle série, après une série de « confirmer » : « confirmer » s'il reste à écouter de ce que le modèle signale ; « douteux », des « Pas sûr » dits une seule fois ; « mieux », rien que des passages qu'il ne signale pas ; None : plus rien.

#### `incertaines(vue, point=None)` — [ecoute.py:247](ecoute.py#L247)

- Reste-t-il ici une écoute « Pas sûr » à reprendre ?

#### `commences(vue)` — [ecoute.py:334](ecoute.py#L334)

- Combien d'enregistrements de plus de cinq minutes sont commencés, sans la cible jusqu'ici, et à finir. Relu dans la base, comme la file. L'onglet « Modèles » le dit tant qu'aucun n'est écouté en entier.

#### `a_poursuivre(projet, passage)` — [ecoute.py:343](ecoute.py#L343)

- La tranche à écouter ensuite dans le même enregistrement, après une réponse : la première jamais écoutée, tant qu'il y a une cible pour laquelle on n'a répondu que « Rien ». Entendue ou douteuse, la suite n'apprendrait rien de plus : None, comme à la fin. None aussi quand il reste moins de `PASSAGE_S` (10 s) : l'enregistrement compte déjà comme écouté en entier (95 % de sa durée). L'écran l'insère dans la file de « parcourir », et l'en retire si une réponse corrigée la rend inutile.

#### `a_confirmes(vue, point)` — [ecoute.py:379](ecoute.py#L379)

- Ce point a-t-il un passage confirmé qu'on ait le droit d'écouter ?

#### `Exemple` — [ecoute.py:407](ecoute.py#L407)

- Un passage à montrer dans la fenêtre « Exemple » : où il commence et finit, le moment où la cible y est entendue, et qui l'a entendue.

#### `exemple(vue, cible, sauf=(), personne='')` — [ecoute.py:415](ecoute.py#L415)

- Un passage du projet où une oreille a entendu `cible`, pour se souvenir du son qu'on cherche ; None s'il n'y en a pas. Celui d'une autre oreille que `personne` d'abord : la sienne ne lui apprend rien si elle s'est trompée. Puis le mieux noté si `cible` est celle de la vue, puis le plus ancien. `sauf` : ce qu'on écoute et ce qu'on vient d'y répondre. Jamais un réservé.

#### `tranche_suivante(fin_s, duree_s)` — [ecoute.py:436](ecoute.py#L436)

- La suite d'un enregistrement trop long pour être joué d'un coup ; None s'il est fini.

#### `un_enregistrement(vue, identifiant)` — [ecoute.py:443](ecoute.py#L443)

- Un enregistrement choisi dans une liste, joué en entier ; None s'il n'est plus là. Lève `EnregistrementReserve` pour un réservé.

#### `points_suivants(vue, sauf=(), points=None)` — [ecoute.py:454](ecoute.py#L454)

- Ceux de ces points (tous par défaut) où une écoute peut confirmer une présence, le plus prometteur d'abord. Un point où le modèle ne signale rien, mais où une écoute laisse un doute, passe après les détections.

#### `Tirage` — [ecoute.py:471](ecoute.py#L471)

- Un tirage de « Vérifier au hasard », rangé sur le disque.

#### `Bilan` — [ecoute.py:484](ecoute.py#L484)

- Ce qu'un tirage écouté jusqu'au bout permet de dire de ce que le modèle écarte.

#### `tirage_en_cours(vue, point=None)` — [ecoute.py:530](ecoute.py#L530)

- Le dernier tirage de ce modèle ici, fini ou non.

#### `abandonner(projet, tirage)` — [ecoute.py:550](ecoute.py#L550)

- Le tirage n'est plus proposé, pour pouvoir en faire un autre. Rien n'est effacé, et les réponses déjà données restent.

#### `laisser_de_cote(projet, enregistrement)` — [ecoute.py:557](ecoute.py#L557)

- Le son ne se lit pas : l'enregistrement est écarté du projet, et le tirage au hasard qui l'attendait peut se finir (`elusion` le retire du tirage et le compte).

#### `tirables(vue, point=None)` — [ecoute.py:596](ecoute.py#L596)

- Combien d'enregistrements un tirage peut proposer ici ; compté jusqu'au plus grand choix.

#### `hasard_possible(vue, point=None, sons=True)` — [ecoute.py:608](ecoute.py#L608)

- None si l'on peut tirer au hasard ici, sinon pourquoi pas. `sons=False` : sans aller voir sur le disque si les sons y sont.

#### `hasard_utile(vue, point=None)` — [ecoute.py:628](ecoute.py#L628)

- « Vérifier au hasard » mène-t-il ici à quelque chose : un tirage à faire, à reprendre ou à relire ? Sinon les écrans ne le proposent pas.

#### `tirer(vue, point, n, graine=None)` — [ecoute.py:636](ecoute.py#L636)

- Tire `n` enregistrements parmi ceux que le modèle écarte et range le tirage ; rend celui qui n'est pas fini, s'il y en a un (un double clic). La règle qu'il faut écrire avant d'écouter est « au plus un écarté sur dix cache la cible ».

#### `bilan(projet, tirage)` — [ecoute.py:668](ecoute.py#L668)

- À n'appeler que sur un tirage fini : avant, s'arrêter quand le chiffre plaît le fausserait (`elusion_report` le refuse aussi).

#### `Son` — [ecoute.py:693](ecoute.py#L693)

- Le son, son image, la bande de la cible, le ralenti éventuel.

#### `chemin(projet, enregistrement)` — [ecoute.py:707](ecoute.py#L707)

- Le fichier de l'enregistrement : là où l'application le sait (`dossiers.fichier_son`), sinon sur les autres disques, comme le kit.

#### `groupes(projet, sans=())` — [ecoute.py:740](ecoute.py#L740)

- Les cibles à chercher d'une même écoute : celles que l'oreille entend, puis celles qu'il faut ralentir. Une seule vitesse ne ferait pas entendre les deux.

#### `impossibles(projet, enregistrement)` — [ecoute.py:750](ecoute.py#L750)

- Les cibles trop aiguës pour cet enregistreur : « Rien » y serait faux, on ne les demande pas.

#### `son(projet, enregistrement, debut_s, fin_s, cibles=(), encodeur=None)` — [ecoute.py:762](ecoute.py#L762)

- Le son et son image, faits pour y chercher `cibles` (toutes par défaut). `encodeur` : on joue alors la piste que le modèle a entendue. Le niveau est relevé, de 30 dB au plus, pour qu'un son faible s'entende.

#### `spectrogramme(onde, f_e, haut_hz)` — [ecoute.py:799](ecoute.py#L799)

- PNG en gris sur blanc. L'échelle est propre à chaque passage : du bruit de fond (blanc) au son le plus fort (noir), par des quantiles. Une image fait au plus `LARGEUR` colonnes ; au-delà on garde le plus fort de chaque groupe, pour qu'un son bref ne disparaisse pas.

#### `repondre(projet, passage, reponses, personne, moment=None)` — [ecoute.py:884](ecoute.py#L884)

- Range la réponse à `passage` (une ligne de `file`, où `debut_s` et `fin_s` sont ce qui a été joué) et rend le numéro de l'extrait. `reponses` : `{code de cible: réponse}`, toutes les cibles. `moment` : `(début, fin)` dans l'enregistrement, ou un par cible entendue.

#### `trouve_par_un_modele(source, raison, cible)` — [ecoute.py:901](ecoute.py#L901)

- Cet extrait a-t-il été écouté là où un modèle signalait `cible` ? Les écoutes d'avant que l'application le note ne le disent que par leur `source`, qu'elles partagent avec « mieux ».

#### `corriger(projet, extrait, reponses, personne, moment=None)` — [ecoute.py:910](ecoute.py#L910)

- Remplace la réponse de `extrait` : un nouvel extrait de même étendue, car plus court il n'annulerait pas l'ancien. L'ancien reste en base.

#### `Reponse` — [ecoute.py:932](ecoute.py#L932)

- La dernière écoute d'un passage.

#### `reponses(projet, enregistrement)` — [ecoute.py:944](ecoute.py#L944)

- Les écoutes de cet enregistrement, la plus récente d'abord, sans celles qu'une plus récente couvre en entier.

#### `derniere(projet, enregistrement, debut_s, fin_s)` — [ecoute.py:970](ecoute.py#L970)

- La dernière écoute qui couvre tout ce passage, avec ses intervalles ; None si aucune. Un « pas sûr » sans intervalle est rendu comme tel, pas comme « rien ».

#### `reste_entendu(projet, enregistrement, cible)` — [ecoute.py:1003](ecoute.py#L1003)

- La cible compte-t-elle encore comme entendue dans cet enregistrement ? Après une correction vers « Rien », oui si une autre écoute, ou une annotation d'avant les intervalles, la dit.

#### `derniere_personne(projet)` — [ecoute.py:1015](ecoute.py#L1015)

- Le nom proposé à « Qui écoute ? ».

#### `retenir_personne(projet, nom)` — [ecoute.py:1020](ecoute.py#L1020)

- Le garde pour la fois suivante.

## `lecteur.py` : le composant qui joue le son et fait choisir le moment

Le lecteur de l'écoute : le spectrogramme, une ligne qui avance avec le son, et la zone « À quel moment ? ». Un composant de Streamlit, car `st.audio` et `st.image` ne disent rien à Python. Rien n'est chargé d'ailleurs : le son et l'image viennent du serveur local.

Tests : [`tests/naturaliste/test_ecoute.py`](../../tests/naturaliste/test_ecoute.py).

#### `joue(marque)` — [lecteur.py:367](lecteur.py#L367)

- Ce son a-t-il été lancé pendant cette séance ? Lancé, et non joué jusqu'au bout : son image montre tout le passage.

#### `tout_joue(marque)` — [lecteur.py:372](lecteur.py#L372)

- Ce son a-t-il été joué du début à la fin (à une demi-seconde ou 2 % près, sauts exclus) ? « Rien » attend ce moment : il vaut une absence sur toute la durée, et l'entraînement l'apprend.

#### `afficher(son, cle, etape=None, propose=None, reperes=(), signale=False, demarrer=True, aide='', vue='', marque='', attend=False, lancer='', consigne='')` — [lecteur.py:377](lecteur.py#L377)

- Montre et joue `son`. `cle` change avec le passage. `etape` : on demande le moment, et ce nom change à chaque demande ; rend alors la zone choisie, en secondes de l'enregistrement (`propose` tant qu'on n'y a pas touché). `reperes` : en trait vert, là où une oreille a entendu la cible ; en tirets gris (`signale`), là où le modèle la signale. `vue` : les cibles dont on montre la hauteur ; en changer refait l'image sans relancer le son. `lancer` et `consigne` : ce qui se dit avant le premier son, puis jusqu'à ce que tout ait été joué ; la page les efface elle-même, sans attendre le serveur.

## `dossiers.py` : un dossier de sons

Un dossier de sons quelconque : ce qu'il contient, ce qui est nouveau, et son rattachement.

**Le bilan** (`lancer_bilan`, `lecture`, `bilan`) se fait dans un processus à part, sans rien écrire dans la base du projet. L'inventaire est celui du kit, dans une base à part (`sas.sqlite`) ; chaque fichier est ensuite comparé à ceux du projet qui portent le même nom.

**Le même nom ne suffit pas** : beaucoup d'enregistreurs nomment leurs fichiers par la date seule, et deux cartes mémoire se retrouvent avec les mêmes noms, les mêmes durées et les mêmes heures. Un fichier n'est « déjà connu » que si son contenu l'est : l'application garde pour cela une empreinte courte de chaque fichier qu'elle ajoute (`empreinte`). Dans le doute il est nouveau : une analyse en trop coûte du temps, un son sauté sans le dire coûte une présence.

**Le rattachement** (`rattacher`), au lancement : un lien vers le dossier choisi, sous un nom unique, dans `<application>/sons/`. Aucun son n'est copié ni déplacé. Un lien dont le dossier a été renommé est refait quand on choisit à nouveau ce dossier ; un lien qui mènerait aux sons d'une autre carte est retiré. Si quelques fichiers seulement ont été remplacés, le lien reste, les enregistrements remplacés n'ont plus de son (`remplaces`) et les nouveaux fichiers entrent par un second lien, au même point d'écoute.

Limites : pas de lien vers un partage réseau (refusé, avec ce qu'il faut faire), ni sur un disque sans liens (exFAT). Une carte retirée garde ses scores, pas ses sons.

Tests : [`tests/naturaliste/test_analyser.py`](../../tests/naturaliste/test_analyser.py).

#### `Lecture` — [dossiers.py:91](dossiers.py#L91)

- Le bilan en cours : fichiers trouvés, puis lus ; `erreur` s'il s'est arrêté.

#### `Bilan` — [dossiers.py:102](dossiers.py#L102)

- Ce qu'un dossier contient : trouvés, nouveaux, déjà analysés, écartés, en double, illisibles, sans date, lieux lus dans les noms de dossiers, durée estimée. `illisibles` nomme aussi les dossiers que l'ordinateur n'ouvre pas, avec une des raisons de `DOSSIERS_FERMES` : l'écran les compte à part, car tous leurs sons manquent. `point` : le nom du point quand on n'analyse que lui ; `moteurs` : les modèles pour lesquels il a été lu, un changement de modèle le périme.

#### `dossier_sons(projet)` — [dossiers.py:143](dossiers.py#L143)

- Le dossier des liens : la racine audio des enregistrements ajoutés par l'application.

#### `dossiers_d_origine(projet)` — [dossiers.py:156](dossiers.py#L156)

- {chemin en base : le vrai dossier du son}, pour les sons ajoutés par l'application.

#### `relier(projet, nom, dossier, racine=None)` — [dossiers.py:180](dossiers.py#L180)

- (Re)fait le lien `nom` vers `dossier`, sous `racine` (par défaut `dossier_sons`). Sous Windows, une jonction : un lien symbolique y demande des droits d'administrateur. Le nouveau lien naît sous un nom provisoire, puis prend la place de l'ancien : un refus laisse l'ancien en service.

#### `remplaces(projet)` — [dossiers.py:213](dossiers.py#L213)

- Les chemins en base dont le fichier, sur le disque, est devenu un autre son (`remplaces.json`) : ils ne se jouent plus et ne s'analysent plus.

#### `emplacements(projet)` — [dossiers.py:224](dossiers.py#L224)

- {chemin en base : fichier} des sons retrouvés dans un autre dossier que celui de leur lien, quand ce lien sert encore pour d'autres.

#### `fichier_son(projet, chemin)` — [dossiers.py:234](dossiers.py#L234)

- Le fichier d'un enregistrement d'après son chemin en base, sous la racine audio du projet ou dans un dossier relié ; None s'il n'est pas accessible.

#### `accessibles(projet, chemins, assez=None)` — [dossiers.py:251](dossiers.py#L251)

- Ceux de ces chemins en base dont `fichier_son` rendrait le fichier ; `assez` : s'arrêter dès qu'on en a autant. Les dossiers sont listés une fois : un disque débranché se voit aussitôt.

#### `racines(projet, chemins, travail)` — [dossiers.py:277](dossiers.py#L277)

- De quelles racines audio l'encodage doit lire `chemins` (en base) : celle du projet, celle des liens, et une par dossier où des sons ont été retrouvés, reliée dans `travail`. Un son introuvable reste avec les liens : l'encodage le dira illisible.

#### `empreinte(fichier)` — [dossiers.py:305](dossiers.py#L305)

- Taille et trois morceaux du fichier : assez pour distinguer deux enregistrements, sans les lire en entier (des heures sur une carte pleine).

#### `lancer_bilan(projet, dossier, point=None)` — [dossiers.py:338](dossiers.py#L338)

- Commence la lecture de `dossier` et rend le dossier de travail de cette analyse. Un bilan précédent, jamais lancé, est abandonné. `None` : les enregistrements du projet que les modèles en service n'ont pas encore vus (`en_retard`), après un changement de modèle. `point` (nom, identifiants) : ce seul point.

#### `relire(projet, bilan)` — [dossiers.py:385](dossiers.py#L385)

- Relit le même dossier : le modèle en service a changé depuis le bilan, ses comptes ne valent plus.

#### `abandonner_bilan(projet)` — [dossiers.py:415](dossiers.py#L415)

- Arrête la lecture en cours et efface les bilans jamais lancés (des fichiers de travail de l'application : aucun son, rien de la base).

#### `lecture(projet)` — [dossiers.py:431](dossiers.py#L431)

- Le bilan en cours ou arrêté sur une erreur ; None s'il n'y en a pas, ou s'il est prêt.

#### `bilan(projet)` — [dossiers.py:457](dossiers.py#L457)

- Le bilan prêt, pas encore lancé ; None s'il n'y en a pas.

#### `modeles_en_service(projet)` — [dossiers.py:482](dossiers.py#L482)

- Un modèle par cible du projet, quand elle en a un : une analyse les passe tous.

#### `encodeur_du_projet(projet)` — [dossiers.py:488](dossiers.py#L488)

- Sans modèle, ce qui prépare les sons pour en apprendre un : parmi les encodeurs des réglages installés ici, celui qui en a déjà préparé le plus, sinon le premier. En installer un autre ne fait donc rien refaire. None s'il n'y en a pas ; rien n'est téléchargé.

#### `stock_du_projet(projet)` — [dossiers.py:509](dossiers.py#L509)

- Le stock d'embeddings de cet encodeur ; None s'il n'a encore rien calculé.

#### `moteurs(projet)` — [dossiers.py:520](dossiers.py#L520)

- Ce qui fera l'analyse : les modèles en service, ou l'encodeur seul. Comparé à `Bilan.moteurs`.

#### `faits(projet)` — [dossiers.py:530](dossiers.py#L530)

- Les enregistrements déjà analysés par tous les modèles en service ou, sans modèle, déjà préparés.

#### `en_retard(projet)` — [dossiers.py:776](dossiers.py#L776)

- Enregistrements du projet que les modèles en service n'ont pas tous vus, hors de ceux que le contrôle des sons écarte ou qui ne se lisent pas. Sans modèle : ceux que l'encodeur n'a pas encore préparés.

#### `promis(projet, travaux)` — [dossiers.py:792](dossiers.py#L792)

- Les enregistrements, déjà dans le projet, dont ces analyses se chargeront.

#### `cle_machine()` — [dossiers.py:1005](dossiers.py#L1005)

- Ce qui distingue cet ordinateur, pour ne reprendre une vitesse mesurée que sur la même machine.

#### `manque(projet, octets)` — [dossiers.py:1070](dossiers.py#L1070)

- Octets à libérer avant d'écrire `octets` (il en faut le double, par prudence, et un peu de marge) ; 0 si la place suffit.

#### `duree_mesuree(projet, stock, durees)` — [dossiers.py:1054](dossiers.py#L1054)

- Secondes de calcul pour des sons de ces durées, l'encodeur une fois chargé, à la vitesse déjà mesurée sur cet ordinateur ; None sans mesure.

#### `noms_reserves(projet, noms)` — [dossiers.py:1129](dossiers.py#L1129)

- Ces (lieu, enregistreur) désignent-ils un point réservé à l'évaluation ?

#### `rattacher(projet, travail, noms)` — [dossiers.py:1188](dossiers.py#L1188)

- Ajoute au projet les nouveaux enregistrements du bilan et rend leurs identifiants. Reprend sans rien doubler : un son déjà ajouté, sous ce nom de dossier ou un autre, est seulement rendu. `noms` : pour chaque ligne du bilan (`Bilan.points`, site et enregistreur), ceux choisis à l'écran.

#### `lieux(projet)` — [dossiers.py:1271](dossiers.py#L1271)

- Les lieux et les enregistreurs déjà connus du projet, tels qu'ils y sont écrits.

#### `comme_connu(nom, connus)` — [dossiers.py:1283](dossiers.py#L1283)

- `nom` comme le projet l'écrit déjà, quand seuls la casse ou les accents changent : « parcelle a » n'est pas un autre lieu que « Parcelle A ».

#### `noms_choisis(projet, lieu, micro)` — [dossiers.py:1295](dossiers.py#L1295)

- Un lieu et un enregistreur écrits à l'écran, prêts à entrer dans le projet ; `ErreurClaire` s'ils ne peuvent pas servir de nom.

#### `se_renomme(projet, garde, rec)` — [dossiers.py:1320](dossiers.py#L1320)

- Ces enregistrements (lignes de `Vue.enregistrements`) peuvent-ils changer de lieu ? Pas s'ils sont réservés à l'évaluation, ou si leur nom est celui d'un point qui l'est : la réserve les reconnaît à lui.

#### `renommer(projet, ids, lieu, micro)` — [dossiers.py:1334](dossiers.py#L1334)

- Corrige le lieu et l'enregistreur de ces enregistrements, et de leur position. Les écoutes et les scores tiennent à l'enregistrement : ils ne bougent pas. Rien n'entre dans la réserve d'évaluation ni n'en sort : ses points gardent leur nom, et aucun autre ne le prend. Le nom et la table des positions changent ensemble : si la table ne peut pas s'écrire, le nom ne change pas ; une position posée au même moment dans un autre onglet est gardée (`_deplacer_positions`, sous verrou).

#### `dossier_perdu(dossier)` — [dossiers.py:1386](dossiers.py#L1386)

- L'erreur « ce dossier n'est plus accessible » (carte retirée, disque débranché).

#### `main(argv)` — [dossiers.py:1393](dossiers.py#L1393)

- Le bilan, dans son processus.

## `analyse.py` : l'analyse d'un dossier, dans son propre processus

L'analyse d'un dossier : `python -m kit.naturaliste.analyse <projet> <dossier de travail>`, lancé par `lancer` dans un processus détaché (`kit.application.calculs`), qui survit à la page.

Quatre étapes, dites dans `avancement.json` (`suivi.ecrire_avancement`) :

1. `preparation` : les nouveaux enregistrements entrent dans le projet (`dossiers.rattacher`) ; 2. `encodage` : la commande `embed` du kit, dans son propre processus, sur les seuls enregistrements à faire. C'est l'étape longue ; 3. `scores` : le ou les modèles en service, et leurs décisions ; 4. `resume` : le compte de ce qui a été trouvé, sans les enregistrements réservés.

**Reprise.** Chaque étape saute ce qui est fait : « Reprendre » relance la même commande sur le même dossier de travail. Un arrêt net fait perdre les derniers enregistrements, que l'encodage garde en mémoire avant de les écrire : une vingtaine de minutes de son, ou un seul enregistrement plus long (`_lot_a_ecrire`, 50 au plus). La commande `embed` n'offre pas ce réglage : `python -m kit.naturaliste.analyse encoder <n> …` le pose, puis la lance (`_commande_embed`).

**Temps restant.** En secondes de son, car les durées varient, à la vitesse des dix dernières minutes. Avant 20 enregistrements ou 2 minutes, à la vitesse déjà mesurée sur cet ordinateur (`dossiers.duree_mesuree`) ; sans elle, rien n'est annoncé.

Tests : [`tests/naturaliste/test_analyser.py`](../../tests/naturaliste/test_analyser.py).

#### `Analyse` — [analyse.py:73](analyse.py#L73)

- Une analyse lancée. `etat` : `calculs.RUNNING`, `STOPPED`, `FAILED`, `LOST`, ou `FINIE`. `mot` : « Analyse », ou « Préparation » sans modèle.

#### `analyses(projet)` — [analyse.py:135](analyse.py#L135)

- Les analyses lancées dans ce projet, la plus récente d'abord.

#### `a_rappeler(projet)` — [analyse.py:146](analyse.py#L146)

- Les analyses que l'écran rappelle : toutes les inachevées, si anciennes soient-elles, puis les cinq dernières finies.

#### `achever(projet)` — [analyse.py:153](analyse.py#L153)

- Une analyse arrêtée dont une autre a fait le reste est finie : lui écrit son résultat, pour qu'on ne propose plus de la reprendre.

#### `a_montrer(projet)` — [analyse.py:170](analyse.py#L170)

- L'analyse en cours, sinon la dernière, tant que son résultat n'a pas été refermé. Des sons préparés pour créer un modèle n'attendent plus rien une fois qu'il est là.

#### `faits(projet, analyse)` — [analyse.py:184](analyse.py#L184)

- Combien d'enregistrements d'une analyse arrêtée sont vraiment gardés : l'avancement compte aussi ceux que l'encodage n'avait pas encore écrits. Ne demande pas l'encodeur : ses fichiers peuvent manquer, c'est « Reprendre » qui le dira.

#### `laisses(analyse)` — [analyse.py:204](analyse.py#L204)

- (chemin, raison) des fichiers qu'une analyse n'a pas pu traiter : ceux que la lecture du dossier avait écartés (illisibles, chemin trop long, moins d'une seconde de son, dossiers non ouverts), puis ceux que l'encodage n'a pas su lire. La page de fin les compte et les liste.

#### `montre(analyse)` — [analyse.py:212](analyse.py#L212)

- Cette analyse a-t-elle un résultat à voir sur la carte ?

#### `points(vue, analyse)` — [analyse.py:218](analyse.py#L218)

- Les points d'écoute où cette analyse montre un résultat, pour y mener la carte.

#### `montrer(analyse)` — [analyse.py:226](analyse.py#L226)

- Son résultat est à l'écran : le bandeau des autres pages n'a plus à l'annoncer. L'onglet Analyser le garde jusqu'à `refermer`.

#### `montree(analyse)` — [analyse.py:232](analyse.py#L232)

- A-t-il été montré ?

#### `refermer(projet, analyse)` — [analyse.py:240](analyse.py#L240)

- Le résultat a été vu : l'onglet revient au choix d'un dossier.

#### `lancer(projet, bilan, noms=None)` — [analyse.py:246](analyse.py#L246)

- Lance l'analyse du dossier de `bilan`. `noms` : le lieu et l'enregistreur à écrire pour chaque ligne de `Bilan.points` (site et enregistreur lus) ; par défaut, ceux proposés. Un lieu sans nom en demande un. Deux fenêtres au même instant : la seconde s'arrête sans défaire la demande de la première.

#### `reprendre(projet, analyse)` — [analyse.py:288](analyse.py#L288)

- Continue une analyse arrêtée, interrompue ou en échec.

#### `arreter(projet)` — [analyse.py:295](analyse.py#L295)

- Demande l'arrêt ; ce qui est déjà analysé est gardé.

#### `moteurs_presents(projet)` — [analyse.py:354](analyse.py#L354)

- Lève une `ErreurClaire` s'il manque une partie d'un modèle en service : elle se dit avant de choisir un dossier, pas après l'avoir lu et avoir nommé chaque lieu.

#### `Avance` — [analyse.py:432](analyse.py#L432)

- Suit un encodage par les lignes que `embed` ajoute à `stock_channels`, et tient `avancement.json`. L'enregistrement le plus récent dit où l'on en est dans la liste : ceux écartés ou illisibles avant lui sont passés aussi.
- `prevu_s` : le calcul de toute la liste à la vitesse déjà mesurée ici. `reste` : secondes restantes de cet encodage, ou None tant que rien ne le dit.

#### `executer(projet, travail)` — [analyse.py:722](analyse.py#L722)

- Le travail lui-même, dans le processus de calcul : rattacher, encoder, noter avec chaque modèle en service, résumer. Sans modèle : ni note ni décision, `cibles` est vide et `n_prets` dit combien s'écoutent.

#### `main(argv)` — [analyse.py:744](analyse.py#L744)

- Appelle `executer` ; une panne est rangée en clair à côté de l'analyse, code de sortie 1. `encoder <n> …` : la commande `embed`, qui écrit tous les `n` enregistrements.

## `suivi.py` : où en est l'analyse

Où en est l'analyse d'un dossier, pour le bandeau et pour l'onglet Analyser.

Le calcul est un processus détaché (`kit.application.calculs`), dans le dossier de verrou de l'application de travail : un seul calcul à la fois par projet, quelle que soit l'application. Il écrit `avancement.json` dans le dossier de son analyse, dont le chemin est rangé avec le calcul (`extra["analyse"]`). Ce module ne fait que lire.

Tests : [`tests/naturaliste/test_assemblage.py`](../../tests/naturaliste/test_assemblage.py).

#### `Suivi` — [suivi.py:25](suivi.py#L25)

- État, étape, part faite, temps restant.
- `pourcent` : Part faite, None tant que le total n'est pas connu ou hors de l'encodage.

#### `lire(projet)` — [suivi.py:47](suivi.py#L47)

- La dernière analyse du projet, en cours ou finie ; None s'il n'y en a jamais eu.

#### `ecrire_avancement(dossier, etape, fait=0, total=0, reste_s=None)` — [suivi.py:68](suivi.py#L68)

- Appelé par le processus de calcul seul. `etape` : une de `ETAPES` ; `demarrage`, pendant que l'encodeur se charge, vient avant `encodage`.

## `machine.py` : la fenêtre de choix d'un dossier, le secteur, la place libre

L'ordinateur : choisir un dossier avec la fenêtre du système, savoir s'il est branché au secteur, où est rangé un dossier et combien de place il reste. N'importe ni Streamlit ni les cibles.

La fenêtre de choix s'ouvre dans un petit processus à part (`python -m kit.naturaliste.machine`) : la page n'est jamais bloquée, elle regarde `Choix.etat` de temps en temps. Il se ferme avec le serveur qui l'a ouvert (`_partir_avec`). Windows et Linux passent par Tk, qui ouvre sous Windows la fenêtre habituelle du système ; macOS par `osascript`, car Tk manque à certains Python. **macOS et Linux n'ont pas été essayés.**

Tests : [`tests/naturaliste/test_analyser.py`](../../tests/naturaliste/test_analyser.py).

#### `Choix` — [machine.py:32](machine.py#L32)

- Une fenêtre de choix, ouverte ou refermée. `etat` : `attend`, `choisi` (`dossier` est alors donné), `annule`, `echec` (la fenêtre n'a pas pu s'ouvrir : proposer un champ de texte).
- `annuler` : Ferme la fenêtre. Sous Windows, le Python d'un environnement virtuel n'est qu'un relais : la fenêtre appartient à son enfant, il faut fermer les deux.

#### `main(argv)` — [machine.py:186](machine.py#L186)

- Le petit processus : le titre de la fenêtre et le numéro du serveur qui l'attend.

#### `encodeur_installe(cfg, nom)` — [machine.py:80](machine.py#L80)

- L'encodeur est-il sur cet ordinateur, là où ces réglages le cherchent ? Rien n'est téléchargé.

#### `choisir_dossier(titre=TITRE)` — [machine.py:90](machine.py#L90)

- Ouvre la fenêtre du système, sous ce titre, et rend la main aussitôt. Une fenêtre déjà ouverte est fermée : elle est peut-être cachée derrière le navigateur.

#### `Secteur` — [machine.py:149](machine.py#L149)

- `branche` : vrai aussi pour un ordinateur sans batterie. `pourcent` : charge, ou None.

#### `secteur()` — [machine.py:156](machine.py#L156)

- L'état de l'alimentation ; « branché » quand le système ne le dit pas.

#### `amovible(dossier)` — [machine.py:168](machine.py#L168)

- Carte mémoire ou clé : Windows seulement. Un disque externe se dit fixe le plus souvent.

#### `place_libre(dossier)` — [machine.py:178](machine.py#L178)

- Octets libres sur le disque de `dossier`, qui n'existe pas forcément encore.

## `modeles.py` : les modèles d'un projet

Les modèles d'un projet : liste, noms affichés, modèle en service.

Un modèle est une tête du kit (`models`, `kind = 'head'`), pour une cible. Son identifiant (`Modele.id`) ne change jamais ; son nom affiché est à nous (`modeles.json`).

**En service**, par cible, dans l'ordre : le choix fait dans l'application (`modeles.json`) ; la dernière adoption inscrite dans la base, tous encodeurs confondus ; le modèle des décisions les plus récentes ; sinon aucun. Le kit range une adoption par encodeur, il ne dit donc pas à lui seul quel modèle sert.

Le seuil est celui rangé avec le modèle, jamais celui des réglages du projet, qui ont pu changer depuis et serviront au prochain entraînement.

Tests : [`tests/naturaliste/test_points_et_garde.py`](../../tests/naturaliste/test_points_et_garde.py), [`tests/naturaliste/test_modeles.py`](../../tests/naturaliste/test_modeles.py).

#### `Modele` — [modeles.py:35](modeles.py#L35)

- Un modèle, son nom affiché, son seuil, ses mesures.

#### `fichier_mesures(projet, identifiant)` — [modeles.py:77](modeles.py#L77)

- Ce que l'application a mesuré d'un modèle (`entrainement`) : `croisee`, `reservees`, la `derniere_ecoute` qu'il a lue, et `a_preparer`, les enregistrements écoutés qu'il n'a pas pu apprendre faute d'être préparés.

#### `lister(projet, cible)` — [modeles.py:129](modeles.py#L129)

- Les modèles de `cible`, le plus ancien d'abord ; au plus un `en_service`. Un modèle sans nom s'appelle « Modèle » et son rang, ou le premier nombre suivant qu'aucun autre ne porte.

#### `en_service(projet, cible)` — [modeles.py:170](modeles.py#L170)

- Le modèle de cette cible que l'application affiche, ou None.

#### `fichier(projet)` — [modeles.py:174](modeles.py#L174)

- Où sont rangés les noms et le modèle en service.

#### `renommer(projet, modele, nom)` — [modeles.py:184](modeles.py#L184)

- Change le nom affiché ; l'identifiant du kit, dont tout dépend, ne bouge pas.

#### `refuser(projet, modele)` — [modeles.py:190](modeles.py#L190)

- « Garder l'autre » : ce modèle reste dans la liste, mais ne se propose plus de lui-même. La liste se lit et s'écrit sous `fichiers.verrou`.

#### `refuse(projet, modele)` — [modeles.py:198](modeles.py#L198)

- Ce modèle a-t-il été écarté par « Garder l'autre » ?

#### `retenir_en_service(projet, modele)` — [modeles.py:206](modeles.py#L206)

- Écrit le choix de l'application. `entrainement.mettre_en_service`, qui l'appelle, l'inscrit aussi dans l'historique de la base.

## `qualite.py` : la mesure d'un modèle, son incertitude, et comment la dire

Ce qu'on sait de la qualité d'un modèle : la mesure, son incertitude, et comment la dire.

Deux mesures. La réservée l'emporte, sauf si elle repose sur moins d'enregistrements avec la cible que l'autre et reste fragile (`retenir`) ; la page nomme celle qu'elle montre, et cite l'autre :

1. **réservée** : sur les enregistrements réservés, que le modèle n'a jamais appris. Elle ne se fait que sur demande, par une comparaison (`entrainement.comparer`), jamais en ouvrant une page : chaque regard sur ce jeu l'use. Elle se compte toujours par enregistrement ; 2. **croisée** : rangée par le kit à l'entraînement (`decision["crossfit_*"]`), sur des points d'écoute que ni le modèle, ni son seuil n'avaient vus. Le rappel des écoutes qui ont choisi le seuil (`decision["recall"]`) est flatteur : il n'est jamais lu ici.

Un intervalle est l'union du tirage avec remise des points d'écoute et de l'intervalle de Wilson. Le premier seul est trop étroit avec peu de points, et nul quand tout est juste (100 % de réussite ne prouve pas 100 %) ; le second seul ignore que les enregistrements d'un point se ressemblent.

Tests : [`tests/naturaliste/test_modeles.py`](../../tests/naturaliste/test_modeles.py).

#### `Groupe` — [qualite.py:41](qualite.py#L41)

- Un site, ou une qualité de son, où le modèle retrouve nettement plus ou moins qu'ailleurs.

#### `Qualite` — [qualite.py:52](qualite.py#L52)

- Parts de 0 à 1. `erreurs` None : pas mesurées (seuil choisi passage par passage).

#### `depuis_json(valeurs)` — [qualite.py:92](qualite.py#L92)

- Une mesure rangée. D'une réservée, seuls les totaux se lisent, même d'un fichier qui en garde plus : le résultat d'un site peut être celui d'un seul point réservé.

#### `retenir(reservee, croisee_)` — [qualite.py:101](qualite.py#L101)

- La mesure à montrer. Le choix ne dépend que des effectifs, jamais des valeurs.

#### `mesures(modele, parametres, rangees, fenetre_s=None)` — [qualite.py:109](qualite.py#L109)

- (celle qu'on montre, l'autre). `rangees` : le fichier de mesures du modèle ; à défaut d'une mesure faite par l'application, celle du kit.

#### `borne_alertes(q, autre)` — [qualite.py:126](qualite.py#L126)

- (borne haute des fausses alertes que la page montre, son unité, durée des enregistrements où elles ont été comptées) : celles de `q`, sinon celles de l'autre mesure (`fausses_alertes_ailleurs`) ; None si aucune ne les compte.

#### `croisee(modele, parametres, fenetre_s)` — [qualite.py:182](qualite.py#L182)

- La mesure faite à l'entraînement ; None s'il n'y en a pas, ou si le modèle ne signale jamais rien. `parametres` : ceux rangés avec le modèle. Le kit ne range pas les fausses alertes d'un seuil choisi passage par passage, mais sa précision p, à la part de positifs π : elles s'en déduisent, f = πr(1 − p) / (p(1 − π)), où r est la part des présences signalées (`_alertes_du_kit`). Leur borne haute n'est jamais plus basse que celle de Wilson : aucune fausse alerte vue ne prouve pas qu'il n'y en a pas. Elles restent comptées par passage, donc sans effet sur l'état des points (`borne_alertes`).

#### `mesurer(unites, le, jeu, classement, n_tirages=1000, graine=0, source_=RESERVEE)` — [qualite.py:214](qualite.py#L214)

- La mesure d'un modèle sur `unites` : une ligne par enregistrement, `y` (1 avec la cible, il en faut), `signale`, `group` (point d'écoute), et ce que lit `reperer`.

#### `reperer(unites)` — [qualite.py:248](qualite.py#L248)

- (groupes qui se distinguent, nombre de groupes jugés). Un groupe est un site ou une qualité de son. Il est jugé s'il a au moins `MIN_GROUPE` unités avec la cible, et cité si son intervalle ne contient pas la part retrouvée d'ensemble. Plus on en juge, plus l'un s'écarte par hasard : l'intervalle s'élargit avec leur nombre (Bonferroni). Les points d'un site se ressemblent : c'est un repère, pas un test.

#### `unites(q)` — [qualite.py:286](qualite.py#L286)

- « enregistrements », « extraits de 30 s », « passages de 3 s ».

#### `nom_unites(unite, duree_s)` — [qualite.py:291](qualite.py#L291)

- « enregistrements », « extraits de 60 s » ou « passages de 3 s » : ce que la mesure compte.

#### `sur_cent(part)` — [qualite.py:296](qualite.py#L296)

- « 72 sur 100 », sans jamais arrondir à une certitude.

#### `nombres(q)` — [qualite.py:309](qualite.py#L309)

- Les deux nombres d'une fiche, avec leur intervalle : (« 72 sur 100 », ce que c'est).

#### `fausses_alertes_ailleurs(q, autre)` — [qualite.py:327](qualite.py#L327)

- Ce qu'il faut dire des fausses alertes quand la mesure montrée `q` n'en a pas : celles de l'autre mesure, avec leur effectif, sinon qu'elles ne sont pas mesurées. Des présences sans fausses alertes feraient croire qu'il n'y en a pas.

#### `source(q)` — [qualite.py:340](qualite.py#L340)

- D'où vient la mesure, et sur combien.

#### `flatteuse(q)` — [qualite.py:352](qualite.py#L352)

- Des présences trouvées là où un modèle signalait ne disent rien de celles qu'il a manquées. Dit dès qu'elles font la moitié du total.

#### `fragilite(q)` — [qualite.py:362](qualite.py#L362)

- Pourquoi se méfier de cette mesure (trop peu d'enregistrements ou de lieux), en une phrase ; None sinon.

#### `points_forts(q)` — [qualite.py:372](qualite.py#L372)

- (points forts, points faibles), une phrase chacun, sans cause avancée ; None si personne ne les a mesurés. Deux listes vides : mesurés, et rien ne s'écarte nettement.

## `entrainement.py` : entraîner, comparer, mettre en service, revenir

L'atelier d'un modèle : où en sont les écoutes, entraîner, comparer, mettre en service, revenir.

**Rien ne se remplace seul.** Entraîner ajoute un modèle, jamais en service. Le kit, lui, prend le plus récent quand aucune adoption n'est inscrite : avant tout entraînement, celle du modèle en service l'est donc (`_garder`). Un modèle n'est jamais effacé, revenir en arrière est une mise en service de plus, et l'historique garde les deux.

**Le jeu réservé s'use.** Une comparaison mesure les deux modèles sur les enregistrements réservés (jeux gelés) ou, sans assez de points d'écoute réservés, sur les écoutes que les deux ont apprises, chacun jugé sur des points qu'il n'avait pas appris. Elle ne se fait que sur demande, son résultat est rangé et relu, et la page dit combien de fois ce jeu a servi. Dans un projet en lecture seule, elle ne se fait pas.

**Les calculs** (entraîner, passer un modèle sur les enregistrements déjà préparés) tournent dans leur processus, `python -m kit.naturaliste.entrainement` (`_apprendre` relit d'abord la garde, et refuse sans la liste des réservés), sous le gardien du kit et sous un genre à part : leur suivi ne se mélange pas à celui d'une analyse. Ils tiennent aussi le verrou des analyses, pour qu'un seul calcul écrive à la fois dans la base.

Tests : [`tests/naturaliste/test_modeles.py`](../../tests/naturaliste/test_modeles.py).

#### `Ecoutes` — [entrainement.py:83](entrainement.py#L83)

- Ce que le prochain entraînement peut apprendre, réservés et écartés exclus. `nouvelles` : préparés, et dont le dernier modèle n'a pas pu apprendre l'écoute ; sans modèle, tout ce qui est écouté. `a_preparer` : écoutés, mais pas préparés, donc hors de `nouvelles`.

#### `ecoutes(vue)` — [entrainement.py:97](entrainement.py#L97)

- Compte les écoutes utilisables, dernière version de chacune. Est « préparé » ce que le stock de l'encodeur contient vraiment (`_prepares`), pas ce que la base en dit : un arrêt a pu en perdre. Un enregistrement écouté avant un modèle et préparé après lui est une écoute nouvelle (`_ecoutes_depuis`).

#### `refus(vue, e)` — [entrainement.py:181](entrainement.py#L181)

- Pourquoi un entraînement est impossible ou inutile, en une phrase ; None s'il peut partir. Le kit vérifie encore tout lui-même avant d'écrire.

#### `reglages_changes(projet, modele)` — [entrainement.py:204](entrainement.py#L204)

- Le seuil du projet se règle-t-il autrement que lors de l'entraînement de ce modèle ?

#### `Conseil` — [entrainement.py:223](entrainement.py#L223)

- Une phrase, et le bouton qui y mène : une écoute (`objectif`), sinon `page`. `entrainer` : il est temps d'entraîner, et ce bouton-là est le vert.

#### `conseil(vue, e)` — [entrainement.py:232](entrainement.py#L232)

- Ce qu'il y a de plus utile à faire maintenant. Une écoute (`_ecoute_conseillee`) : d'abord des présences, à des endroits variés : une mesure avec moins de 30 présences ou de 10 endroits est fragile, quel que soit le modèle. Les enregistrements où le modèle hésite viennent ensuite. Quand la présence est déjà confirmée partout, il conseille d'ajouter des enregistrements d'autres endroits. Un projet vide renvoie à l'onglet Analyser ; un projet sans modèle, à l'écoute de quelques enregistrements. Il ne mène jamais à une file vide : quand tout est déjà écouté en entier, il conseille d'analyser un dossier, sauf si un « Pas sûr » reste à réécouter là où il demandait de confirmer ; quand rien de ce que le modèle a noté ne reste à écouter, il conseille d'écouter en entier les enregistrements restants. Quand aucun enregistrement ne peut être écouté (tous réservés ou inutilisables), il le dit et conseille d'analyser un dossier, sans rien affirmer sur les présences ; quand la liste des réservés est introuvable, il répète cette raison et mène à la carte.

#### `Fiche` — [entrainement.py:385](entrainement.py#L385)

- Un modèle et ce qu'on en sait. `reglages` : les conditions, pour le détail replié.

#### `fiche(projet, modele)` — [entrainement.py:399](entrainement.py#L399)

- Ne mesure rien : lit ce que l'entraînement et les comparaisons ont rangé.

#### `MiseEnService` — [entrainement.py:420](entrainement.py#L420)

- Une ligne de l'historique.

#### `historique(projet, cible)` — [entrainement.py:427](entrainement.py#L427)

- Les mises en service de la cible, la plus ancienne d'abord, d'après les adoptions inscrites dans la base ; deux de suite du même modèle n'en font qu'une.

#### `Comparaison` — [entrainement.py:458](entrainement.py#L458)

- Les deux modèles sur les mêmes enregistrements. `verdict` porte sur le nouveau. Trois écarts sont jugés, chacun par le même tirage avec remise des points d'écoute : les fausses alertes et les présences signalées, au réglage de chaque modèle, et le classement (les enregistrements avec la cible passent-ils devant les autres ?), qui ne dit rien du réglage.

#### `Ecart` — [entrainement.py:482](entrainement.py#L482)

- Nouveau moins ancien, de 0 à 1. `sens` : 1, le nouveau fait mieux ; -1, moins bien ; 0, rien n'est démontré.

#### `lieux_necessaires()` — [entrainement.py:492](entrainement.py#L492)

- Emplacements avec la cible, et sans elle, sous lesquels aucun verdict n'est rendu : les présences signalées ne varient qu'entre les premiers, les fausses alertes qu'entre les autres.

#### `deja_comparees(projet, modele)` — [entrainement.py:674](entrainement.py#L674)

- Une comparaison de ce modèle a-t-elle conclu ? Sans verdict, ou sans différence démontrée, il attend toujours : d'autres écoutes peuvent encore le départager.

#### `sans_recours(projet, ancien, nouveau)` — [entrainement.py:767](entrainement.py#L767)

- Aucune écoute de plus ne permettra-t-elle de départager ces deux modèles ? Projet sans enregistrements réservés, et l'un des deux, ou les deux, sans la mesure que l'application fait à l'entraînement ; sauf si elle a été coupée et peut se refaire.

#### `a_mesurer_d_abord(projet, ancien, nouveau)` — [entrainement.py:783](entrainement.py#L783)

- Le seul des deux sans mesure, quand elle a été coupée et que la page propose de la refaire ; None sinon.

#### `departageables(projet, ancien, nouveau)` — [entrainement.py:792](entrainement.py#L792)

- Y a-t-il assez d'emplacements écoutés pour qu'une comparaison conclue ? Ne mesure rien.

#### `comparer(projet, ancien, nouveau)` — [entrainement.py:800](entrainement.py#L800)

- Compare les deux modèles sur les mêmes enregistrements, ou relit la comparaison déjà faite : sur le jeu réservé ; à défaut, ou s'il couvre trop peu d'emplacements, sur les écoutes que les deux ont apprises (`_sur_quoi`). Un jeu réservé où ce son ne vient que d'un point ne donne aucun nombre : ce serait le résultat de ce point, qui doit rester caché. Le résultat s'ajoute à la liste relue au moment d'écrire : une autre page a pu en finir une entre-temps.

#### `mettre_en_service(projet, modele, personne=None)` — [entrainement.py:923](entrainement.py#L923)

- Fait servir `modele`, dans la base (une ligne d'historique) puis dans l'application. Les écoutes et les présences confirmées n'en dépendent pas. Revenir en arrière : la même fonction sur l'ancien modèle.

#### `Reste` — [entrainement.py:966](entrainement.py#L966)

- Enregistrements montrables que ce modèle n'a pas encore vus.

#### `reste(vue)` — [entrainement.py:973](entrainement.py#L973)

- D'après la vue de ce modèle (`donnees.charger` pour un modèle qui n'est pas en service). `prets` : ceux que le stock contient vraiment (`_prepares`).

#### `Travail` — [entrainement.py:990](entrainement.py#L990)

- Le dernier entraînement, ou le dernier passage d'un modèle sur les enregistrements.

#### `travail(projet)` — [entrainement.py:1006](entrainement.py#L1006)

- None aussi pour un projet en lecture seule, où l'on ne calcule rien.

#### `entrainer(projet, cible)` — [entrainement.py:1086](entrainement.py#L1086)

- Lance l'entraînement d'un nouveau modèle de `cible`, qui n'est pas mis en service.

#### `passer(projet, modele)` — [entrainement.py:1091](entrainement.py#L1091)

- Lance `modele` sur tous les enregistrements déjà préparés pour lui, sans relire les sons.

#### `mesurer(projet, modele)` — [entrainement.py:1096](entrainement.py#L1096)

- Refait, dans son propre processus, la mesure d'un modèle dont l'entraînement a été coupé après son inscription et avant sa mesure. Proposé seulement si aucune écoute n'est venue depuis : avec d'autres, les scores refaits ne seraient plus ceux de son entraînement.

#### `arreter(projet)` — [entrainement.py:1101](entrainement.py#L1101)

- Demande l'arrêt du calcul en cours.

#### `mesurer_a_l_entrainement(con, projet, modele, lue=None)` — [entrainement.py:1160](entrainement.py#L1160)

- Range la qualité du modèle tout juste entraîné, par enregistrement, et la table dont elle vient, qui servira à le comparer au suivant. `lue` : la dernière écoute qu'il a apprise.

#### `main(argv=None)` — [entrainement.py:1251](entrainement.py#L1251)

- Le calcul, dans son processus.

## `contexte.py` : ce que les écrans partagent pendant une session

Ce que les écrans partagent pendant une session : projet, cible, vue des données, navigation.

Un écran commence par `vue = contexte.vue()`. La vue est gardée en mémoire et partagée entre les écrans et les onglets du navigateur ; elle est refaite quand la base, les positions ou le modèle en service changent. Pendant une analyse la base change sans cesse : la vue ouverte reste, et `nouveautes()` dit qu'il y a mieux à montrer. La carte ne bouge pas toute seule sous la souris.

#### `projet()` — [contexte.py:30](contexte.py#L30)

- Le projet de ce serveur.

#### `cible()` — [contexte.py:36](contexte.py#L36)

- Le code de la cible choisie, le même d'un écran à l'autre.

#### `analyse()` — [contexte.py:48](contexte.py#L48)

- La dernière analyse du projet ; None aussi pour un projet en lecture seule, où l'on ne calcule rien (et où lire le verrou d'un calcul l'ouvrirait en écriture).

#### `vue()` — [contexte.py:54](contexte.py#L54)

- Les données de la cible choisie.

#### `carte_en_retard()` — [contexte.py:66](contexte.py#L66)

- Un modèle tout juste mis en service passe-t-il en ce moment sur ce qui est déjà préparé ? Ce qui est en gris sur la carte n'attend alors rien de la personne.

#### `nouveautes()` — [contexte.py:75](contexte.py#L75)

- Des données plus récentes que celles de l'écran existent-elles ? Vrai seulement pendant une analyse : le reste du temps, la vue se refait d'elle-même.

#### `actualiser()` — [contexte.py:82](contexte.py#L82)

- Fait lire les données les plus récentes au prochain affichage.

#### `aller(page, **parametres)` — [contexte.py:87](contexte.py#L87)

- Ouvre un écran (`carte`, `analyser`, `modeles`, `point`, `ecoute`) avec ses paramètres dans l'adresse, pour que le bouton Retour du navigateur marche. N'en revient pas.

#### `passes()` — [contexte.py:97](contexte.py#L97)

- Les points déjà vus dans la série d'écoutes de cette session, pour cette cible : dix passages sans rien ne changent pas l'état d'un point, qui reviendrait sinon sans fin.

#### `parametre(nom)` — [contexte.py:103](contexte.py#L103)

- Un paramètre de l'adresse. Il peut être faux ou périmé : toujours le vérifier.

## `composants.py` : les éléments communs à l'écran

Les éléments communs à l'écran. Un écran ne pose pas de style lui-même : il prend ici, ou ajoute ici. Tout texte passe par `textes.typo`, et tout ce qui vient d'un projet par `html.escape`.

Tests : [`tests/naturaliste/test_socle.py`](../../tests/naturaliste/test_socle.py), [`tests/naturaliste/test_assemblage.py`](../../tests/naturaliste/test_assemblage.py).

#### `titre(texte, sous=None, niveau=1)` — [composants.py:35](composants.py#L35)

- Un titre, et la phrase grise qui le suit.

#### `texte(contenu, genre='texte')` — [composants.py:41](composants.py#L41)

- Un paragraphe. `genre` : `texte`, `second` (gris), `petit` (gris, 13 px), `erreur`.

#### `filet()` — [composants.py:46](composants.py#L46)

- Un trait gris entre deux parties.

#### `etat(ligne, phrase=None)` — [composants.py:50](composants.py#L50)

- La phrase d'état d'un point, avec son signe.

#### `signes(cles)` — [composants.py:62](composants.py#L62)

- Met le signe de l'état devant le texte de boutons : Streamlit n'accepte pas d'image dans leur libellé. `cles` : clé du bouton → ligne de `Vue.points`.

#### `legende(points)` — [composants.py:73](composants.py#L73)

- Signe, nom et nombre de points de chaque état. Un état vide ne s'affiche pas, sauf la présence confirmée : zéro est alors une réponse.

#### `nombres(valeurs)` — [composants.py:91](composants.py#L91)

- Une rangée de grands nombres : (« 1 240 », « enregistrements analysés »).

#### `remonter(cle)` — [composants.py:97](composants.py#L97)

- Remet la page en haut quand `cle` change : une nouvelle vue à la même adresse s'ouvrait à mi-hauteur.

#### `donner_la_main(cle, vers=BOUTON_VERT)` — [composants.py:107](composants.py#L107)

- Le bouton vert de la page, ou l'élément `vers` (sélecteur CSS), prend la main : après une réponse au clavier, Entrée continue.

#### `retour_du_navigateur()` — [composants.py:149](composants.py#L149)

- Le bouton Retour du navigateur, là où Streamlit s'arrête en chemin. Il refait la page avec les paramètres d'avant (`?modele=`, `?point=`) : on lui rend ceux de l'adresse. Et pour ouvrir un autre écran il ajoute deux étapes à l'historique, dont une fausse (l'ancien écran, les nouveaux paramètres) : la seconde prend la place de la première.

#### `clavier_des_tables()` — [composants.py:160](composants.py#L160)

- Dans une table, Tab changeait de case, donc ouvrait une ligne. Tab en sort désormais, les flèches haut et bas choisissent la ligne depuis la marge, et Entrée l'ouvre.

#### `proposer_noms(noms, *cles)` — [composants.py:177](composants.py#L177)

- Ces noms se proposent pendant la frappe dans les champs de clé `cles`, par la liste du navigateur : celle de Streamlit écrirait « Add: » devant un nom nouveau.

#### `ecoutes(p)` — [composants.py:197](composants.py#L197)

- Ce qu'on a déjà écouté d'un point analysé, en une phrase ; vide si la phrase d'état l'a dit.

#### `colonne()` — [composants.py:208](composants.py#L208)

- La colonne centrée de 640 px (Analyser, messages).

#### `page_large()` — [composants.py:213](composants.py#L213)

- La page centrée de 1 100 px (fiche d'un point, Modèles).

#### `retour(vers, libelle, **parametres)` — [composants.py:218](composants.py#L218)

- « ‹ Carte », en haut à gauche d'un écran de second niveau.

#### `choix_cible()` — [composants.py:225](composants.py#L225)

- Le sélecteur de cible, seulement si le projet en a plusieurs : boutons accolés jusqu'à trois, liste au-delà.

#### `bandeau_lecture_seule()` — [composants.py:247](composants.py#L247)

- La phrase en tête des écrans d'un projet en lecture seule.

#### `protegee(afficher)` — [composants.py:252](composants.py#L252)

- L'écran, entouré : une erreur prévue se dit, une erreur imprévue aussi, sans trace Python, avec « Réessayer ». Dans son propre conteneur (`nat_erreur`) : l'écran a pu ouvrir déjà sa colonne.

#### `avec_marge(table)` — [composants.py:278](composants.py#L278)

- La table, avec une colonne vide en tête (`MARGE`). La grille choisit d'elle-même la case du coin au premier clic sur un titre et à l'arrivée du clavier : sans cette marge, trier ouvrait la première ligne.

#### `ligne_choisie(cases)` — [composants.py:283](composants.py#L283)

- Le rang de la ligne cliquée ; None pour la marge.

## `morceaux.py` : dire une erreur, les scripts de la page, et ses morceaux qui se relisent seuls

À part de `composants.py`, qui les reprend : aucun import de cible, pour que les pages sans projet (`app.py`, `exemple.py`) s'en servent aussi. Aucun autre fichier n'appelle `st.fragment` ; un test le vérifie.

Tests : [`tests/naturaliste/test_retours_10.py`](../../tests/naturaliste/test_retours_10.py), [`tests/naturaliste/test_retours_13.py`](../../tests/naturaliste/test_retours_13.py).

#### `erreur(e)` — [morceaux.py:22](morceaux.py#L22)

- Ce qui s'est passé, quoi faire, et le détail replié, à copier.

#### `claire(e)` — [morceaux.py:32](morceaux.py#L32)

- Une erreur prévue telle quelle ; une erreur imprévue, avec sa trace à transmettre.

#### `morceau(run_every)` — [morceaux.py:42](morceaux.py#L42)

- `st.fragment` pour un écran : relancé seul, il n'est plus sous `composants.protegee`, et son erreur s'afficherait en trace Python. Elle se dit à sa place, jusqu'au prochain passage.

#### `script(code, cle='haut')` — [morceaux.py:59](morceaux.py#L59)

- Un script de la page. Son conteneur vide ne prend pas de place : il décalait les titres. Entre accolades : rejoué, il redéclarerait ses constantes.

#### `acces()` — [morceaux.py:66](morceaux.py#L66)

- Ce que Streamlit laisse de côté pour qui n'a pas de souris ou n'y voit pas : un menu ouvert au clavier donne la main à son premier élément, les icônes sont tues au lecteur d'écran, la croix des fenêtres et la flèche des listes portent un nom français.

## `figures.py` : la carte sans réseau, la carte sur plan en ligne, les courbes

Les dessins : la carte sans réseau (Plotly), la carte sur le plan en ligne (pydeck), les courbes d'un point. Aucune de ces figures n'appelle le réseau, sauf `en_ligne`, que l'écran ne construit qu'après un choix de l'utilisateur.

**Points superposés.** Un endroit porte souvent plusieurs périodes, et les enregistreurs d'un site sont proches : à l'échelle d'un territoire, leurs signes se couvrent, et un clic se trompe de point. Les points à moins de `PROCHES` pixels les uns des autres forment donc un seul signe, celui de l'état le plus fort, avec leur nombre à côté. Le regroupement dépend de l'étendue montrée : agrandir un endroit les sépare.

Tests : [`tests/naturaliste/test_carte_et_fiche.py`](../../tests/naturaliste/test_carte_et_fiche.py), [`tests/naturaliste/test_assemblage.py`](../../tests/naturaliste/test_assemblage.py).

#### `Etendue` — [figures.py:53](figures.py#L53)

- Le rectangle montré, en degrés, marges comprises.
- `degres_par_pixel` : Degrés de latitude pour un pixel, sur la carte supposée.

#### `etendue(points, marge=0.12)` — [figures.py:73](figures.py#L73)

- Le rectangle qui contient `points`, jamais plus étroit que 400 m.

#### `grouper(points, vue)` — [figures.py:83](figures.py#L83)

- Un signe par endroit : `ids` (tuple), `n`, `latitude`, `longitude`, `etat`, `teinte`, ceux du point le plus fort. `points` suit l'ordre de `Vue.points`, le plus fort d'abord.

#### `survol(point)` — [figures.py:104](figures.py#L104)

- Ce que dit un signe quand on passe dessus, lignes séparées par `<br>`, noms échappés.

#### `carte(points, vue, depuis=())` — [figures.py:187](figures.py#L187)

- La carte sans réseau. `points` : lignes de `Vue.points` qui ont une position. `depuis` : points choisis ailleurs que sur ce dessin, à entourer. `customdata` : identifiants du signe, séparés par des virgules. La hauteur montrée est fixée, la largeur suit la fenêtre : Plotly garde sinon la plus grande des tailles traversées à l'ouverture, et le cadrage changeait d'une fois à l'autre.

#### `en_ligne(points, vue, choisis=())` — [figures.py:272](figures.py#L272)

- La même carte sur le plan en ligne. Le style voyage dans une adresse `data:` : laissé à `None`, pydeck appellerait un autre fournisseur, sans le dire. Noms des sites et échelle y sont comme sur la carte sans réseau.

#### `pourcent(part)` — [figures.py:345](figures.py#L345)

- « 12 % », « moins de 1 % » : un arrondi à zéro ne dit pas zéro.

#### `au_plus(part)` — [figures.py:352](figures.py#L352)

- « 7 % » : une borne haute s'arrondit vers le haut, comme dans « Modèles » (`qualite`).

#### `sommet(serie, niveau=None)` — [figures.py:371](figures.py#L371)

- Le haut de l'axe : le palier au-dessus de tout ce qui se dessine.

#### `courbe(serie, noms, reperes, unite, effort, niveau=None, haut=None, hauteur=320)` — [figures.py:382](figures.py#L382)

- La part avec détection (point, marge d'incertitude) et, dessous, l'effort en barres grises : deux graphiques alignés, jamais deux échelles sur un seul. La marge est un trait fin et gris, avec ou sans détection. `serie` : `k, n, jours, part, bas, haut`, une ligne par position ; `reperes` : position → texte de l'axe.

#### `ordre_des_heures(heures)` — [figures.py:455](figures.py#L455)

- De midi à midi si les heures favorables de la cible passent minuit, de 0 h à 24 h sinon.

#### `selon_l_heure(serie, heures, niveau=None, haut=None, decoupes=False)` — [figures.py:462](figures.py#L462)

- `courbe` sur 24 heures. `haut` : le haut de l'axe, commun avec la courbe des jours ; `decoupes` : de longs fichiers comptent à chacune de leurs heures (`courbes.decoupes`), et l'effort se dit alors en heures d'enregistrement.

#### `selon_le_mois(serie, niveau=None)` — [figures.py:478](figures.py#L478)

- La part des jours avec détection, mois par mois ; `niveau` : le trait de ce que des fausses alertes seules peuvent marquer (`courbes.niveau_par_jour`).

#### `selon_le_jour(serie, haut=None)` — [figures.py:489](figures.py#L489)

- `courbe` par jour.

## `style.py` : couleurs, signes, feuille de style, thème

Couleurs, signes et feuille de style. Le vert dit deux choses proches et rien d'autre : ce qu'on peut faire (bouton plein) et la présence (points). La forme d'un signe dit d'où vient l'information, la couleur la précise : rond à coche, une oreille ; losange, le modèle signale ; rond simple, il ne signale rien ; carré, on ne sait pas.

Aucune police n'est téléchargée, aucune image extérieure : la page marche sans internet.

Tests : [`tests/naturaliste/test_socle.py`](../../tests/naturaliste/test_socle.py).

#### `Signe` — [style.py:31](style.py#L31)

- `forme` : nom de symbole Plotly. `taille` : diamètre sur la carte, en pixels.

#### `teinte(rang)` — [style.py:56](style.py#L56)

- Couleur d'un point « aucune détection » (`teinte` de la table des points) ; -1 : pas de note, une seule teinte.

#### `onglet(page, origine)` — [style.py:62](style.py#L62)

- Sur une page sans onglet (`point`, `ecoute`), marque « Modèles » ou « Carte » comme Streamlit marque celui de la page. Une feuille vide ailleurs : elle garde sa place.

#### `fond(signe, rang)` — [style.py:74](style.py#L74)

- La couleur d'un signe ; `rang` : la `teinte` du point.

#### `image(signe, rang=-1)` — [style.py:79](style.py#L79)

- L'adresse `data:` d'un signe, pour une table ou une feuille de style.

#### `svg(etat, rang=-1, cote=20)` — [style.py:84](style.py#L84)

- Le signe d'un état, à mettre dans une phrase ou une légende. Une image dans la page : Streamlit retire les balises `<svg>` de `st.html`.

#### `theme()` — [style.py:122](style.py#L122)

- Le thème, en variables d'environnement de Streamlit : clair seulement dans le prototype.

## `textes.py` : les mots communs, les nombres, les dates, les phrases d'état

Les mots communs à tous les écrans. Aucun ne s'accorde avec la cible : une grenouille, un coup de feu ou la pluie passent dans les mêmes phrases, et les réglages d'un projet ne donnent ni genre, ni nature. On écrit « détection », « présence », « enregistrements avec détection », jamais « chant », « activité », « espèce » ni « absent ».

Tests : [`tests/naturaliste/test_socle.py`](../../tests/naturaliste/test_socle.py).

#### `explication_score(vue)` — [textes.py:71](textes.py#L71)

- Ce que veut dire un score, selon que le modèle signale sur un passage ou sur plusieurs.

#### `positions_inventees(points_)` — [textes.py:89](textes.py#L89)

- L'avis d'une carte dont des positions sont inventées ; combien, si ce n'est pas toutes.

#### `typo(texte)` — [textes.py:99](textes.py#L99)

- L'apostrophe courbe et les espaces insécables de la typographie française. À passer sur tout texte affiché ; les composants le font.

#### `litteral(texte)` — [textes.py:108](textes.py#L108)

- Un nom donné par la personne, tel quel dans un libellé que Streamlit lit comme du Markdown.

#### `majuscule(texte)` — [textes.py:114](textes.py#L114)

- Majuscule en tête de phrase seulement : le nom de la cible garde sa casse ailleurs.

#### `nombre(n)` — [textes.py:119](textes.py#L119)

- « 1 240 », « 3,5 » : espace fine tous les trois chiffres, virgule décimale.

#### `compte(n, singulier, pluriel=None)` — [textes.py:126](textes.py#L126)

- « 1 point d'écoute », « 12 points d'écoute » ; zéro prend le singulier.

#### `points(n)` — [textes.py:131](textes.py#L131)

- « 12 points d'écoute ».

#### `emplacements(n)` — [textes.py:135](textes.py#L135)

- Un site et un enregistreur, quelles que soient les périodes de pose : ce que compte un modèle, quand la carte montre un point par période.

#### `enregistrements(n)` — [textes.py:141](textes.py#L141)

- « 48 enregistrements ».

#### `durees(secondes)` — [textes.py:145](textes.py#L145)

- (titre, valeurs) d'une colonne de durées : « 00:45 », ou « 01:20:00 » dès qu'une atteint une heure. Du texte de même largeur : trié comme du texte, il l'est aussi comme une durée.

#### `note(valeur)` — [textes.py:162](textes.py#L162)

- « 8,2 », ou un tiret long quand il n'y a pas de note. Arrondie vers le bas entre 4,95 et 5 : « 5,0 » veut toujours dire « signalé ».

#### `notes(valeurs)` — [textes.py:173](textes.py#L173)

- `note` pour une colonne, « 10,0 » aligné et triable comme texte ; vide sans note.

#### `jour(date)` — [textes.py:179](textes.py#L179)

- « 12 mars 2026 », « 1er mai 2026 ».

#### `importee(personne)` — [textes.py:185](textes.py#L185)

- Une annotation reçue sans nom : l'import la signe « externe », qui n'est pas quelqu'un.

#### `auteur(personne)` — [textes.py:192](textes.py#L192)

- « , par Léa », après une réponse ; « , annotation importée » quand personne n'est nommé.

#### `date_locale(instant)` — [textes.py:199](textes.py#L199)

- « 2026-03-12 » : le jour, à l'heure de cet ordinateur, d'un instant que le kit a écrit en UTC. Une réponse donnée le soir porte déjà la date du lendemain en UTC.

#### `nom_de_fichier(chemin)` — [textes.py:207](textes.py#L207)

- Le nom du fichier son, d'après son chemin dans le projet.

#### `moment(date)` — [textes.py:212](textes.py#L212)

- « 12 mars 2026 à 06:12 ».

#### `periode(debut, fin)` — [textes.py:219](textes.py#L219)

- « du 3 au 10 janvier 2030 », « le 3 janvier 2030 », « sans date ».

#### `duree(secondes)` — [textes.py:234](textes.py#L234)

- « 45 s », « 2 min », « 2 min 30 », « 1 h 20 ».

#### `duree_estimee(secondes)` — [textes.py:246](textes.py#L246)

- Une durée de calcul, arrondie à ce qu'elle vaut : la minute sous dix, cinq minutes sous une heure, le quart d'heure au-delà. Jusqu'à une minute et demie, « 1 min ».

#### `heures(plages)` — [textes.py:257](textes.py#L257)

- « 18 h à 6 h », « 5 h à 8 h et 17 h à 20 h 30 ».

#### `nom_point(point)` — [textes.py:267](textes.py#L267)

- « Site, enregistreur » ; le nom seul quand les deux sont les mêmes.

#### `libelle(p)` — [textes.py:277](textes.py#L277)

- Le nom de l'état d'un point. « Aucune détection » serait faux quand le modèle en a donné et que l'écoute les a toutes écartées. À vérifier sans rien que le modèle signale : c'est une écoute qui laisse un doute, pas une détection.

#### `signe(p)` — [textes.py:288](textes.py#L288)

- Le signe d'un point (`style.SIGNES`) : celui de son état, sauf pour des détections toutes écartées à l'écoute, qui ne se lisent pas comme « rien de signalé ».

#### `libelles(points_)` — [textes.py:294](textes.py#L294)

- `libelle` de chaque point : ce que la légende compte et ce que le filtre propose.

#### `phrase_presence(points_, total=None)` — [textes.py:299](textes.py#L299)

- La réponse de la carte. `total` : nombre de points du projet, si `points_` est filtrée.

#### `phrase_etat(p)` — [textes.py:319](textes.py#L319)

- Ce qu'on sait d'un point, en une phrase, toujours avec les nombres (`p` : une ligne de `Vue.points`).

#### `inutilisables(p)` — [textes.py:377](textes.py#L377)

- « 6 enregistrements inutilisables : 2 illisibles, 4 écartés par le contrôle des sons ».

#### `ecartes_a_l_ecoute(p)` — [textes.py:394](textes.py#L394)

- Ce que l'écoute a écarté d'un point : « 1 détection et 6 signaux isolés écartés à l'écoute ». Vide si rien ne l'a été.

#### `peu_de_donnees(p, heures_favorables=None)` — [textes.py:407](textes.py#L407)

- La raison qui a compté (`points._peu`) : trop peu d'enregistrements, de jours, ou de jours aux heures où la cible s'entend le plus.

#### `action_ecoute(points)` — [textes.py:421](textes.py#L421)

- Le nom de l'écoute guidée ici, le même sur tous les écrans : il dit ce que la file contient (`ecoute.file`). `points` : un point, ou la table de plusieurs.

#### `erreurs_possibles(p)` — [textes.py:435](textes.py#L435)

- Combien des détections d'un point à vérifier peuvent n'être que des erreurs du modèle ; vide s'il n'y a rien à en dire.

#### `reserve_en_entier(p)` — [textes.py:472](textes.py#L472)

- Pourquoi rien n'est proposé à un point confirmé dont tout sert à évaluer le modèle ; vide pour les autres.

#### `a_analyser(p)` — [textes.py:481](textes.py#L481)

- Le point a des enregistrements que le modèle peut voir et n'a pas vus. Il peut être confirmé, par l'écoute d'enregistrements réservés.

#### `essentiel(p, heures_favorables=None)` — [textes.py:488](textes.py#L488)

- La seule de ces précisions qui tienne dans le panneau de la carte : celle qui change le plus la lecture de l'état. La fiche les dit toutes (`precisions`).

#### `precisions(p, heures_favorables=None)` — [textes.py:495](textes.py#L495)

- Ce qui nuance l'état sans le changer, une phrase chacune. `heures_favorables` : celles de la cible (`Vue.heures`).

#### `sans_modele(vue)` — [textes.py:532](textes.py#L532)

- « Pas encore de modèle » ; à plusieurs cibles, la phrase nomme la sienne, car une autre peut avoir le sien.

#### `modeles_prets(connus)` — [textes.py:539](textes.py#L539)

- Il y a des modèles, mais aucun n'est en service : la même phrase sur la carte et dans l'onglet Analyser.

#### `protocole(p)` — [textes.py:546](textes.py#L546)

- La ligne de protocole, d'après `points.protocole` ; None si l'on ne peut rien en dire. La période du point s'écrit à côté (`periode`).

## `creation.py` : créer un projet depuis l'application

La page sans projet et le menu des projets y mènent. Le dossier est celui que fait `kit.nouveau.create` ; l'application y note qu'il est à elle, ce qui l'ouvre en écriture.

Tests : [`tests/naturaliste/test_retours_3.py`](../../tests/naturaliste/test_retours_3.py), [`tests/naturaliste/test_retours_4.py`](../../tests/naturaliste/test_retours_4.py).

#### `SonCherche` — [creation.py:36](creation.py#L36)

- Un son à reconnaître, et sa hauteur du plus grave au plus aigu.

#### `nom_de_dossier(nom)` — [creation.py:42](creation.py#L42)

- Le nom donné, sans accent, avec un tiret bas entre les mots : c'est aussi un dossier.

#### `creer(nom, sons, decalage_h, parent=None)` — [creation.py:94](creation.py#L94)

- Crée le projet et rend son dossier ; `ErreurClaire` si une réponse ne convient pas, et rien n'est alors laissé. `parent` : `detecteurs/` par défaut. Le nom écrit est gardé dans `application.json` (`preferences.FICHE`), celui du dossier n'en est que la version sans accent ni espace. Deux espèces au même nom abrégé gardent leur nom entier. Si un autre projet de l'ordinateur a plus d'encodeurs installés, son dossier de poids va dans `local.yaml`.

#### `decalage_d_ici()` — [creation.py:192](creation.py#L192)

- Le décalage de cet ordinateur par rapport à l'heure universelle, proposé pour le lieu.

#### `corriger(projet, nom, sons, decalage_h=None)` — [creation.py:200](creation.py#L200)

- Change ce qui a été répondu à la création : le nom affiché, le nom et la hauteur de chaque son. Ni le dossier ni le code des cibles ne bougent. L'heure du lieu est refusée dès qu'un enregistrement est daté, car il l'a été avec elle ; tout est refusé pendant un calcul et pour un projet que l'application n'a pas créé.

#### `proposer(ouvrir)` — [creation.py:347](creation.py#L347)

- Ouvre la fenêtre « Nouveau projet » avec un seul son : ceux d'une fenêtre refermée ne reviennent pas.

#### `demander(ouvrir)` — [creation.py:355](creation.py#L355)

- La fenêtre « Nouveau projet » : le nom, un à six sons cherchés avec leur hauteur, le décalage horaire du lieu. `ouvrir` reçoit le dossier créé. Un refus s'affiche au-dessus du bouton et garde ce qui est écrit ; un son laissé sans nom est ignoré s'il y en a un autre. Le nom du projet, ou le son qu'on vient d'ajouter, prend la main au clavier, une seule fois : reprise au milieu d'un mot, elle en écrivait la fin dans un autre champ.

#### `regler(projet, ouvrir)` — [creation.py:383](creation.py#L383)

- La fenêtre « Réglages du projet » : les mêmes questions, déjà remplies (`corriger`). Le serveur est relancé ensuite, car les cibles sont lues à son démarrage. Comme « Nouveau projet », elle ferme le menu des projets, d'où elle s'ouvre, et donne la main au nom : sans cela, Échap ne la fermait pas quand on l'ouvrait au clavier.

## `preferences.py` : le dossier personnel, les projets connus, le dernier ouvert, la relance

Projets connus de l'application et dernier projet ouvert. Aucun import de cible : ce module sert au superviseur (`__main__.py`) et à la page qui s'affiche sans projet.

Tout est sous `~/.kit/` (`KIT_NATURALISTE_MAISON` le déplace, pour les tests) :

- `naturaliste.json` : `{"dernier": dossier, "autres": [dossiers hors de detecteurs/]}` ;
- `naturaliste/<empreinte>/` : ce que l'application range pour un projet en lecture seule ;
- `demonstration/<Projet>/` : les projets d'exemple.

Ces préférences ne sont pas celles de l'application de travail (`~/.kit/application.json`) : ouvrir un projet ici ne change pas celui que l'autre ouvrira.

Tests : [`tests/naturaliste/test_socle.py`](../../tests/naturaliste/test_socle.py).

#### `ProjetConnu` — [preferences.py:51](preferences.py#L51)

- Une ligne du menu des projets, lue sans ouvrir la base. `probleme` : pourquoi il ne peut pas s'ouvrir, None sinon.

#### `maison()` — [preferences.py:62](preferences.py#L62)

- `~/.kit/naturaliste/`, ou `KIT_NATURALISTE_MAISON`.

#### `dossier_demo()` — [preferences.py:67](preferences.py#L67)

- Où sont les exemples.

#### `en_demo()` — [preferences.py:71](preferences.py#L71)

- Lancé avec `--demo` ?

#### `dernier()` — [preferences.py:98](preferences.py#L98)

- Dossier du dernier projet ouvert, s'il existe encore et si le menu le propose.

#### `retenir(dossier)` — [preferences.py:108](preferences.py#L108)

- Retient `dossier` comme dernier projet ; hors de `detecteurs/`, l'ajoute au menu.

#### `oublier(dossier)` — [preferences.py:128](preferences.py#L128)

- Retire du menu un projet ouvert hors de `detecteurs/`. Rien n'est effacé : le rouvrir l'y remet.

#### `personnes()` — [preferences.py:134](preferences.py#L134)

- Les noms de qui a écouté sur cet ordinateur, le dernier d'abord.

#### `retenir_personne(nom)` — [preferences.py:144](preferences.py#L144)

- Met ce nom en tête de ceux que « Qui écoute ? » propose ; cinq au plus, sans doublon de casse.

#### `est_projet(dossier)` — [preferences.py:152](preferences.py#L152)

- A-t-il un `cibles.yaml` ?

#### `nom_affiche(dossier)` — [preferences.py:156](preferences.py#L156)

- Le nom donné au projet dans l'application (`application.json`) ; à défaut, celui de son dossier.

#### `decrire(dossier)` — [preferences.py:162](preferences.py#L162)

- Nom et cibles du projet, lus dans son `cibles.yaml` ; une faute est dite, jamais levée : un projet abîmé n'empêche pas d'ouvrir les autres.

#### `projets()` — [preferences.py:182](preferences.py#L182)

- Les projets du menu : ceux de `detecteurs/`, ceux ouverts ailleurs, puis les exemples déjà fabriqués ; avec `--demo`, les exemples seulement. Un exemple en cours de fabrication n'y est pas.

#### `supervise()` — [preferences.py:200](preferences.py#L200)

- Le serveur sera-t-il relancé s'il sort ? Faux quand Streamlit a été lancé à la main.

#### `a_ouvrir()` — [preferences.py:209](preferences.py#L209)

- Le projet demandé par `demander_ouverture`, sinon le dernier ouvert. La demande est à part et ne sert qu'une fois : une autre page encore ouverte ne peut pas l'écraser.

#### `demander_ouverture(dossier, sortir=os._exit)` — [preferences.py:220](preferences.py#L220)

- Retient `dossier` et arrête le serveur, que le superviseur relance sur ce projet : les cibles sont lues à l'import, un même processus ne peut pas en servir deux. `os._exit`, car un `SystemExit` levé dans un fil de Streamlit n'arrêterait que la page.

## `fichiers.py` : petits fichiers écrits d'un coup ou pas du tout

Petits fichiers de l'application : JSON et tables, écrits d'un coup ou pas du tout.

#### `verrou(chemin)` — [fichiers.py:27](fichiers.py#L27)

- Tient `chemin` le temps de le lire, de le changer et de le réécrire : ni un autre onglet, ni un second serveur du même ordinateur n'écrit entre-temps (deux ordinateurs sur un disque partagé, si). Le fichier verrouillé est dans le dossier temporaire. Repris par qui le tient déjà ; `ErreurClaire` après `ATTENTE_S` secondes.

#### `ecrire(chemin, contenu)` — [fichiers.py:59](fichiers.py#L59)

- Écrit `chemin` par un fichier temporaire, puis le remplace : jamais de fichier à moitié.

#### `illisible(chemin)` — [fichiers.py:71](fichiers.py#L71)

- Le fichier existe et ne se lit pas : à dire à l'écran, au lieu de faire comme s'il était vide.

#### `ecrire_json(chemin, valeur)` — [fichiers.py:81](fichiers.py#L81)

- `ecrire`, pour un dictionnaire. Un fichier présent mais illisible est d'abord mis de côté (`<nom>.illisible-<date>`), jamais écrasé.

#### `lire_json(chemin)` — [fichiers.py:91](fichiers.py#L91)

- Le dictionnaire de `chemin` ; vide s'il manque, ne se lit pas ou n'en est pas un.

#### `modifier_json(chemin, changer)` — [fichiers.py:100](fichiers.py#L100)

- Lit, change et réécrit sous `verrou` : personne d'autre ne peut écrire entre les deux.

#### `date_de(chemin)` — [fichiers.py:106](fichiers.py#L106)

- Date de modification, 0 si le fichier manque : une part des clés de cache.

## `erreurs.py` : les erreurs prévues

Les erreurs prévues : ce qui s'est passé, puis quoi faire. `app.py` les affiche telles quelles.

N'importe rien du kit : le superviseur et la page sans projet s'en servent aussi.

#### `ErreurClaire` — [erreurs.py:9](erreurs.py#L9)

- Une erreur attendue. `quoi`, `que_faire` : deux phrases pour l'écran ; `detail` : ce qu'une personne qui dépanne voudra lire, replié sous « Détail à transmettre ».

#### `ProjetEnLectureSeule` — [erreurs.py:18](erreurs.py#L18)

- Levée par toute fonction qui écrirait dans un projet en lecture seule. Un écran ne la montre jamais en usage normal : il retire ses boutons d'écriture (`Projet.lecture_seule`).

#### `EnregistrementReserve` — [erreurs.py:29](erreurs.py#L29)

- Levée quand on demande le son ou les scores d'un enregistrement réservé à l'évaluation.

## `demo.py` : les projets d'exemple, tout y est inventé

Projets d'exemple : `python -m kit.naturaliste.demo <dossier> [--projet NOM]`.

Tout y est inventé : sons de synthèse, sites, dates, écoutes, et positions placées en plein océan et marquées « inventée ». Le moteur, lui, est le vrai : base au schéma du kit, inventaire, encodage, entraînement, seuil et décisions passent par les fonctions du dépôt. L'encodeur est un petit graphe ONNX fabriqué ici (énergie par bande de fréquences) : un dossier de sons s'analyse donc vraiment dans ces projets, sans rien télécharger. Les qualités mesurées n'ont aucun sens hors de l'exemple.

Quatre projets, pour voir l'application avec des cibles qui n'ont rien en commun :

- « Exemple grenouille » : tous les états d'un point, un point réservé à l'évaluation, le même enregistreur à deux endroits, un suivi de six mois, trois modèles ;
- « Exemple coups de feu » : un son rare, un jeu réservé réparti sur huit points ;
- « Exemple pluie et vent » : deux cibles, dont une au modèle qui ne permet pas de conclure ;
- « Exemple en lecture seule » : un projet d'étude, que l'application n'a pas créé.

À côté, `Sons à analyser/` : une carte mémoire par projet, à donner à l'onglet Analyser.

Un processus par projet, car les cibles se lisent à l'import. Un même son de fond sert à plusieurs enregistrements (liens vers un fichier), pour tenir en une centaine de mégaoctets ; un peu de bruit ajouté à l'encodage évite que leurs scores soient identiques.

Tests : [`tests/naturaliste/test_socle.py`](../../tests/naturaliste/test_socle.py).

#### `Pose` — [demo.py:61](demo.py#L61)

- Un enregistreur à un endroit pendant une période, et ce qu'on y fait.

#### `Exemple` — [demo.py:82](demo.py#L82)

- Un projet d'exemple : ses cibles, ses poses, ses modèles.

#### `son(genre, graine)` — [demo.py:242](demo.py#L242)

- Un enregistrement et les moments où la cible s'y entend. `genre` : code d'une cible, ou `fond`, ou `leurre_<code>` (un son qui ressemble à la cible), ou `jumeau_<code>` (le même son que la cible, venu d'autre chose).

#### `encodeur(poids)` — [demo.py:287](demo.py#L287)

- Paquet ONNX dans `<poids>/encoder/essai/` : la forme d'onde passe par 32 filtres accordés, puis on garde, par bande, la moyenne, le maximum et l'écart type du niveau en décibels.

#### `pret(racine, nom)` — [demo.py:686](demo.py#L686)

- L'exemple est-il fabriqué jusqu'au bout ?

#### `tout_pret(racine)` — [demo.py:690](demo.py#L690)

- Tous le sont-ils ?

#### `gardes(racine)` — [demo.py:694](demo.py#L694)

- Les anciens exemples mis de côté par la dernière fabrication, tant que personne ne l'a lu : dans `fabrication.json` et non dans la session, qu'une page rechargée perd.

#### `etapes(e)` — [demo.py:783](demo.py#L783)

- Combien d'étapes `fabriquer` dira pour ce projet, pour une barre d'avancement juste.

#### `fabriquer(racine, noms=None)` — [demo.py:788](demo.py#L788)

- Fabrique ce qui manque sous `racine`, un processus par projet, et tient `fabrication.json` à jour : `{"fait", "total", "projet", "etape", "erreur", "pid", "gardes"}`. Un exemple périmé est effacé et refait ; si quelqu'un y a travaillé, il est mis de côté sous « … (ancien) » (`_mettre_de_cote`), et `gardes` donne son nom. « Sons à analyser » est complété, jamais effacé ni réécrit.

#### `main()` — [demo.py:840](demo.py#L840)

- La commande.

## `exemple.py` : la page qui les prépare

La page qui prépare les projets d'exemple, la première fois. Le travail est celui de `demo.py`, dans un processus à part ; cette page ne fait qu'en lire l'avancement. Aucun import de cible.

#### `demander()` — [exemple.py:51](exemple.py#L51)

- « Essayer avec un exemple » : la page suivante prépare les exemples, puis en ouvre un.

#### `a_montrer()` — [exemple.py:56](exemple.py#L56)

- Faut-il montrer cette page plutôt que le choix d'un projet ? Aussi, avec `--demo`, tant que personne n'a lu où est l'ancien exemple gardé (`gardes`, dans `fabrication.json`).

#### `afficher(ouvrir)` — [exemple.py:66](exemple.py#L66)

- L'avancement de la fabrication, puis l'ouverture du premier exemple. Si d'anciens exemples ont été gardés, elle dit où et attend un clic, une seule fois.

## `capture.py` : captures d'écran, pour juger les écrans sur l'image

Captures d'écran de l'application, pour juger les écrans sur l'image et non sur le code :

uv run --offline --no-sync --with playwright python -m kit.naturaliste.capture --port 8765 --sortie <dossier> carte modeles "carte > clic:Exemple grenouille"

Playwright n'est pas une dépendance du dépôt : `--offline` le prend dans le cache de uv, et il pilote l'Edge de Windows. Un écran s'écrit `page?param=valeur`, puis des gestes séparés par ` > ` : `clic:<texte>`, `survol:<texte>`, `touche:<nom>`, `attendre:<secondes>`, `bas` (page entière), et `nom:<fichier>` pour nommer l'image. Chaque écran est pris à chaque taille. L'application doit tourner ; les pages en cours de calcul sont attendues.

Contrôlés au passage, et dits à la fin : toute requête qui sort de la machine (code de sortie 1), les erreurs de la console, le débordement horizontal.

#### `capturer(port, sortie, ecrans, tailles=TAILLES, delai_s=60)` — [capture.py:60](capture.py#L60)

- Prend les images et rend (images, requêtes sorties de la machine, remarques).

#### `main()` — [capture.py:115](capture.py#L115)

- La commande.

## `vitesse.py` : mesure de vitesse sur un grand projet fabriqué

Mesure de vitesse sur un grand projet fabriqué, sans sons :

python -m kit.naturaliste.vitesse <dossier> [--enregistrements 100000] [--fenetres 40]

Fabrique le projet dans `<dossier>/Mesure de vitesse/` s'il n'y est pas (100 000 enregistrements, 4 millions de scores : quelques minutes et près de 1 Go), puis chronomètre ce qu'attend un écran. Le dossier est à effacer après usage. Le projet s'ouvre aussi dans l'application (`--projet`).

#### `fabriquer(dossier, n, fenetres)` — [vitesse.py:31](vitesse.py#L31)

- Le grand projet : `n` enregistrements, `fenetres` scores chacun.

#### `mesurer(dossier)` — [vitesse.py:106](vitesse.py#L106)

- Le temps de chaque lecture, affiché.

#### `main()` — [vitesse.py:134](vitesse.py#L134)

- La commande ; refuse un dossier du dépôt.
