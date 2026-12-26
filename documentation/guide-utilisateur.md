# Guide de l'utilisateur : faire et utiliser son détecteur, sans écrire de code

Ce guide s'adresse à un naturaliste qui a des enregistrements de terrain et une espèce à y chercher. Il va d'un ordinateur neuf à la liste des points d'écoute où l'espèce a été détectée. Presque tout se fait par des doubles-clics et dans le navigateur. Il y a deux exceptions, expliquées pas à pas : une ligne à copier dans une fenêtre de commande, une seule fois, à l'installation ; et quelques réglages à écrire dans un fichier texte.

Le principe tient en une phrase : vous écoutez une partie des sons et vous montrez où est l'espèce, l'ordinateur apprend de vos écoutes, puis il note tous les autres enregistrements.

## Comment ce guide a été vérifié

Chaque étape a été déroulée le 25/12/2026 sur un ordinateur Windows 11, avec un projet fabriqué nommé `Demo`. Il contient 60 fichiers de 30 secondes faits par un programme : du bruit, et dans 26 d'entre eux un sifflet qui joue le rôle de l'espèce. Les textes entre guillemets sont ceux des écrans, et les images viennent de ce projet. Aucun vrai enregistrement n'y figure.

Quelques points ont été vérifiés le même jour par des commandes, sans passer par les écrans : une erreur d'heure à corriger (étapes 2 et 8), la table d'annotations mal reconnue ou renommée (étape 3), et ce qu'affiche le seuil choisi par enregistrement ou par extrait (étape 7). Les fichiers de plus de 5 minutes ont été essayés sur un second projet fabriqué, de 8 fichiers de 5 minutes et demie.

Trois choses n'ont pas été essayées. Elles sont rappelées à leur place :

- l'installation complète sur un ordinateur vraiment neuf, avec ses téléchargements ;
- macOS et Linux (fichiers `.command`) ;
- des sons de terrain. Le sifflet fabriqué est très facile à reconnaître : les notes parfaites des images montrent que la chaîne marche, et ne disent rien de ce que vous obtiendrez.

## Les mots à connaître

| Mot | Sens dans ce guide |
|---|---|
| Projet, ou détecteur | Un dossier pour une recherche : l'espèce, les sons, les écoutes et les résultats |
| Cible | Ce que l'on cherche : une espèce, ou un son comme la pluie |
| Jeu | Un lot d'enregistrements, en général une campagne de pose |
| Micro | Un enregistreur posé à un endroit |
| Point d'écoute | L'endroit où un micro a été posé. Les résultats sont donnés par point d'écoute |
| Fenêtre | Un petit morceau d'enregistrement, de 3 ou 5 secondes. C'est aussi le rectangle que l'on trace autour d'un chant |
| Annoter | Écouter, puis tracer l'endroit où l'on entend la cible |
| Positif, négatif | Écouté avec la cible, écouté sans la cible |
| Encodeur | Un modèle déjà entraîné par d'autres sur des chants d'animaux, qui résume chaque fenêtre en une suite de nombres |
| Tête | La petite partie qui apprend de vos écoutes à reconnaître la cible dans ces nombres |
| Score | La note que la tête donne à une fenêtre. Plus elle est haute, plus la cible est probable |
| Seuil | La note à partir de laquelle on signale la cible |

## 1. Installer sur un ordinateur neuf

À faire une seule fois, avec internet.

1. Installer `uv`, le petit programme qui installe tout le reste. Il n'a pas d'installeur à double-cliquer : il faut copier une ligne dans une fenêtre de commande, comme expliqué juste en dessous.
2. Télécharger le dossier Grenouille depuis [sa page GitHub](https://github.com/Rumble-Paw-Patrol/Grenouille) et le ranger sur le disque de l'ordinateur, dans un chemin court comme `C:\Grenouille`. Si le téléchargement est un fichier `.zip`, l'extraire d'abord. Éviter un dossier synchronisé et un disque réseau.
3. Double-cliquer sur `Application.cmd`, à la racine du dossier. Le premier lancement installe les outils nécessaires, puis ouvre le navigateur.

### Installer `uv` sous Windows

1. Ouvrir le menu Démarrer, taper `PowerShell`, puis cliquer sur « Windows PowerShell ». Une fenêtre de commande s'ouvre.
2. Copier la ligne ci-dessous, la coller dans cette fenêtre (clic droit, ou `Ctrl` et `V`), puis appuyer sur `Entrée`.

```
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
```

3. Attendre que la fenêtre rende la main, puis la fermer.

Cette ligne télécharge l'installeur de `uv` sur le site de son éditeur et le lance. Elle vient de [sa page d'installation](https://docs.astral.sh/uv/getting-started/installation/), en anglais, lue le 25/12/2026. Elle n'a pas été lancée pour ce guide, car `uv` était déjà installé. Si l'ordinateur la refuse, ce qui peut arriver sur un poste géré par un service informatique, demander à ce service d'installer `uv`.

### Le premier lancement

Une fenêtre noire s'ouvre en même temps que le navigateur. **Elle doit rester ouverte** : la fermer arrête l'application. On peut la réduire.

Ce premier lancement est long. Il installe environ 200 outils, qui occupent 4,2 Go sur l'ordinateur d'essai. Le premier calcul télécharge en plus le modèle choisi : 56 Mo pour `birdnet` (107 Mo une fois sur le disque), 413 Mo pour `perch_v2`, 345 Mo pour `birdnet_v3_0`, 525 Mo pour `audioprotopnet`. Ces téléchargements n'ont pas été refaits pour ce guide : les outils et les modèles étaient déjà là.

Sous macOS, le fichier s'appelle `Application.command`, et la page d'installation de `uv` donne une autre ligne, à coller dans l'application Terminal (non essayé).

### Ranger les modèles une seule fois pour tous les projets

Ce réglage est facultatif, et utile dès le deuxième projet. Sans lui, chaque projet télécharge ses modèles dans son propre dossier.

1. Dans le dossier `config`, copier `machine.example.yaml` et nommer la copie `machine.yaml`.
2. L'ouvrir avec le Bloc-notes. À la ligne `weights:`, remplacer `<vous>` par le nom de votre dossier d'utilisateur. Garder les barres `/`.

## 2. Créer un projet

La page « Projets » liste les détecteurs du dossier. Cliquer sur « Créer un projet », en bas.

![La page Projets et le formulaire de création](guide-utilisateur/02-creer-un-projet.png)

- « Partir des réglages de » : laisser « (aucun : réglages génériques) », sauf si un projet proche existe.
- « Nom du projet (celui de son dossier) » : des lettres sans accent, des chiffres, `_` ou `-`, sans espace. Exemple : `Rainette_2027`.
- « Cible : nom scientifique » : l'espèce cherchée.
- « Code de la cible (choisi une fois pour toutes) » : un nom court sans espace. Laissé vide, il est tiré du nom scientifique. Ne plus le changer ensuite : vos écoutes portent ce code.
- « Décalage horaire du site : heure locale moins UTC, en heures » : UTC est l'heure universelle. Écrire `-3` pour la Guyane, `0` pour un site à l'heure universelle. Ce champ est obligatoire : sans lui, un message rouge s'affiche, « le décalage horaire du site est nécessaire », et le projet n'est pas créé. Toutes les heures affichées ensuite en dépendent.

Cliquer sur « Créer et ouvrir ». La page se recharge seule sur « Données et contrôles ». Le menu de gauche suit l'ordre du travail : « Données et contrôles », « Annoter », « Encodage », « Têtes », « Scores », « Visualiser ».

Une bulle en anglais, « Help agents write better apps », peut apparaître et cacher un bouton. C'est une publicité de l'outil d'affichage : la fermer par sa croix.

### Vérifier l'heure

L'heure du site **se vérifie avant le premier inventaire**. Elle est écrite en haut de la page « Données et contrôles » : « Heure du site : UTC-3 ». Si elle est fausse, corriger le champ dessous et cliquer sur « Valider l'heure du site ». Après l'inventaire, ce bouton ne suffit plus : les enregistrements déjà inventoriés gardent leur ancienne heure (étape 8).

Ce réglage suppose que l'horloge des enregistreurs était à l'heure du site. Si elle était à l'heure universelle, il faut le dire dans `detecteur.yaml` (voir « Écrire dans un fichier de réglages », plus bas) :

1. Fermer l'application, ouvrir le fichier avec le Bloc-notes, descendre vers la fin et trouver la ligne `recorder:` qui ne commence pas par `#`. Le même mot apparaît plus haut, dans un exemple dont chaque ligne commence par `#` : ne rien écrire à cet endroit.
2. Sous cette ligne `recorder:` se trouve `filename_utc_offset_h`, avec votre décalage. Ajouter juste dessous une ligne `filename_tz_h: 0`, alignée sur elle. On obtient, pour la Guyane (la ligne d'explication et sa date peuvent différer) :

```yaml
recorder:
  # Choisi dans l'application le 26/12/2026 : décalage horaire du site, donné à la création.
  filename_utc_offset_h: -3
  filename_tz_h: 0
```

### Régler la bande de fréquences

Ce réglage est facultatif et peut attendre : il sert au confort d'écoute. Le poste d'écoute affichera la bande de l'espèce en pointillés. Il se fait dans un fichier texte.

1. Fermer l'application.
2. Ouvrir le dossier `detecteurs`, et dedans celui du projet.
3. Ouvrir `cibles.yaml` avec le Bloc-notes et ajouter à la fin les deux lignes ci-dessous, avec les fréquences basse et haute du chant, en hertz. `signal` doit être aligné sous `tampons_s`.

```yaml
  signal:
    band_hz: [2500, 3500]
```

### Écrire dans un fichier de réglages

Les réglages du projet sont dans `detecteur.yaml`, au même endroit. Ce guide y ajoute quelques lignes, aux étapes 2, 3 et 7. Quatre règles pour ces fichiers :

- **Une ligne qui commence par `#` est une explication : l'application ne la lit pas.** Le début du fichier en est rempli, avec un exemple. Ne rien ajouter au milieu de ces lignes : écrire sous les vrais réglages, à la fin du fichier.
- Les espaces au début des lignes comptent. Mettre des espaces, jamais la touche Tabulation, et une espace après les deux-points.
- **Ne jamais écrire deux fois le même titre de section.** L'application écrit elle-même dans `detecteur.yaml`. Si le fichier contient déjà une ligne `decision:` sans `#` devant, par exemple, ajouter la vôtre dessous. Écrit deux fois, le premier titre est ignoré avec tout son contenu, sans message.
- Une faute dans le nom d'un réglage n'arrête rien : le réglage est ignoré. Relire après avoir écrit.

## 3. Déposer les sons

Copier les enregistrements dans le dossier `audio` du projet, rangés ainsi :

```
detecteurs/Demo/audio/campagne_essai/site_nord/N1/N1_20260302_060000.wav
                      jeu            site      micro  fichier
```

- Les formats lus sont WAV et FLAC. Un MP3 n'est pas pris.
- Le nom du fichier porte la date et l'heure : année, mois, jour, `_`, heure, minutes, secondes. Les AudioMoth et les Song Meter nomment leurs fichiers ainsi.
- Copier, et garder l'original ailleurs. L'application lit les sons et ne les modifie jamais.
- **Ne plus déplacer ni renommer un fichier** après le premier inventaire : vos écoutes sont attachées à son emplacement.

### Si vous avez déjà des annotations

Une étape à sauter si personne n'a encore écouté ces sons. Sinon, **avant d'écouter au poste**, déposer les tables dans le dossier `annotations_recues` du projet. La plus simple est un fichier CSV, avec des points-virgules :

```
fichier;debut;fin;label
campagne_essai/site_nord/N1/N1_20260302_060000.wav;8.5;16.6;Sifflet
campagne_essai/site_nord/N1/N1_20260302_180000.wav;0;30;rien
```

`debut` et `fin` sont en secondes. `label` est le nom de l'espèce donné à la création du projet. Un enregistrement écouté en entier sans l'espèce a aussi sa ligne, sur toute sa durée. Il faut alors dire à l'application ce que veut dire `rien`, à la fin de `detecteur.yaml` :

```yaml
annotations:
  correspondances:
    rien: background
```

**Sans ces lignes, ces enregistrements sans l'espèce ne servent pas**, et aucun message rouge ne le dit. C'est vrai aussi si votre table écrit directement `background` : écrire alors `background: background`.

Un enregistrement cité dans la table est pris comme écouté en entier. Tout ce que la table n'y marque pas compte comme « sans l'espèce », même si la ligne s'arrête au milieu. Ne pas y mettre un enregistrement écouté en partie.

Après l'inventaire, ouvrir « Ce que le calcul a affiché » et chercher la ligne « autres étiquettes reconnues : {"background": 16} », avec votre nombre. Si elle manque, ou si une ligne commence par « étiquettes inconnues » :

1. Ajouter dans `detecteur.yaml` la correspondance du mot cité par cette ligne.
2. **Donner un autre nom à la table**, par exemple `annotations_2.csv` au lieu de `annotations.csv`. Relancer l'inventaire sans la renommer ne répare rien : l'application ne reprend pas une table déjà lue, et le dit par « pas reprises ».
3. Relancer l'inventaire, puis vérifier la ligne de nouveau.

**Ne renommer la table que si vous n'avez pas encore corrigé ses enregistrements au poste** (voir « Une table lue après des écoutes au poste », plus bas). Dans l'essai, renommer la table a suffi : les 16 enregistrements sans le sifflet ont été repris, et les 16 avec le sifflet n'ont pas été comptés deux fois (dernière version de chaque écoute, intervalle encore valable, cible sûre). Le message de l'écran propose à la place une commande, `import-annotations --relire` ; vous n'en avez pas besoin.

Une table corrigée après coup doit, elle aussi, changer de nom pour être relue. Les tables de Raven et d'Audacity sont décrites dans le fichier `LISEZMOI.md` du dossier (non essayées ici).

### Une table lue après des écoutes au poste peut annuler vos corrections

L'application prend une table neuve, ou renommée, pour une écoute plus récente que les vôtres. Si vous aviez retiré au poste un chant marqué à tort dans la table, **ce chant revient et compte de nouveau comme « avec l'espèce »**, sans message d'erreur. Un chant que vous avez ajouté au poste, lui, est gardé (les deux cas ont été essayés).

Avant de déposer ou de renommer une table alors que des écoutes ont été faites au poste :

1. Ouvrir la table avec un tableur ou le Bloc-notes.
2. Supprimer toutes les lignes des enregistrements réécoutés au poste.
3. L'enregistrer en CSV sous son nouveau nom, puis relancer l'inventaire.

Dans l'essai, la correction faite au poste a alors été conservée. Signe à chercher dans « Ce que le calcul a affiché » : une ligne « enregistrements déjà écoutés ailleurs ou importés en partiel » veut dire que la table contient encore des enregistrements déjà écoutés. Si c'est trop tard, réécouter ces enregistrements au poste et les valider de nouveau : la dernière écoute l'emporte (essayé).

## 4. Faire l'inventaire et les contrôles

Page « Données et contrôles ». Laisser les contrôles cochés et cliquer sur « Valider et lancer l'inventaire et les contrôles ».

![La page Données et contrôles avant l'inventaire](guide-utilisateur/03-donnees.png)

Pendant un calcul, un cadre « Calcul en cours » donne la durée et un bouton « Arrêter ». À la fin, un bandeau vert l'annonce : « Dernier calcul : inventaire et contrôles, terminé en 30 s ». Un bandeau rouge dit « échec » et sa cause est écrite dessous.

Lire ensuite « Enregistrements écartés ». Chaque ligne dit combien de fichiers un contrôle a signalés. Un enregistrement coché ici ne sert plus à rien ensuite, mais son fichier reste à sa place. Décocher une ligne si le contrôle se trompe pour votre espèce, puis cliquer sur « Valider ces exclusions ».

![Un enregistrement silencieux écarté sur 47](guide-utilisateur/04-enregistrements-ecartes.png)

Dans l'essai, un fichier muet a été écarté : « 46 sur 47 » sont gardés. Un fichier vide a été refusé. Le volet « Ce que le calcul a affiché » le compte (« 1 erreurs ») et donne le fichier qui le nomme, avec ce message : « fichier vide (0 octet) : copie interrompue ? le recopier ».

Vérifier enfin le tableau « Déjà dans la base » : le nombre d'enregistrements et de micros doit être celui que vous attendez.

## 5. Écouter et annoter

Page « Annoter », bouton « Ouvrir le poste », puis « Aller au poste ». Le poste d'annotation s'ouvre dans un autre onglet.

![Le poste d'annotation à la première ouverture](guide-utilisateur/05-poste-accueil.png)

1. « Annotateur » : choisir « ➕ Ajouter quelqu'un… », taper son nom, puis « Ajouter ». Les fois suivantes, le choisir dans la liste.
2. « Mode de sélection » : choisir « Extraits au hasard » pour commencer.
3. « Extraits (par groupe pour les groupes) » : le nombre d'extraits voulus.
4. Cliquer sur « Générer la file ». Le premier extrait s'affiche.

![Une fenêtre tracée autour du chant](guide-utilisateur/06-poste-fenetre.png)

Pour chaque extrait :

1. Écouter en entier. La barre d'espace lance et arrête la lecture.
2. Si vous entendez l'espèce, tracer un rectangle autour du chant : appuyer sur le bouton gauche, glisser, relâcher. Le rectangle apparaît sous l'image, à la ligne « Vous ».
3. Si vous ne l'entendez pas, ne rien tracer. Le poste écrit « aucune fenêtre (tout l'extrait sera négatif) ».
4. Cliquer sur « Valider ▶ », à droite. C'est le seul geste qui enregistre.

Ne rien tracer est une réponse : elle dit que l'espèce n'est pas dans tout l'extrait. Il faut donc avoir tout écouté, et avoir tracé tous les chants. L'ordinateur a autant besoin des extraits sans l'espèce que des autres.

Commencer le tracé loin des deux lignes pointillées. Un geste qui part d'une de ces lignes déplace la bande au lieu de tracer. Si c'est arrivé, retaper la bonne fréquence dans les cases « Bande ».

Pour supprimer un rectangle, cliquer sur la petite croix de sa ligne. Les autres gestes (zoom, étiquettes, commentaires) sont dans « ❓ Mode d'emploi », en haut à gauche du poste.

À la fin : « File terminée : tous les extraits sont écoutés. » Revenir à l'onglet de l'application et cliquer sur « Fermer le poste ». Fermer aussi l'onglet du poste. Fermer la fenêtre noire de l'application ferme aussi le poste.

![Le bilan des écoutes](guide-utilisateur/08-annoter.png)

La page compte les enregistrements écoutés, avec et sans la cible. Elle ne compte que les fenêtres encore valables, dans la dernière version de chaque écoute, et où l'espèce est sûre. Si vous corrigez une écoute, l'ancienne n'est plus comptée. Attention : une table d'annotations déposée ou renommée ensuite peut annuler cette correction (étape 3).

### Combien écouter ?

- Il faut l'espèce sur deux micros au moins. Avec un seul, rien ne permet de juger si le détecteur marche ailleurs.
- Il faut aussi des extraits écoutés sans l'espèce.
- Si vos fichiers durent plus de 5 minutes, le poste n'en fait écouter que 5 minutes à la fois. Lire d'abord « Fichiers de plus de 5 minutes », à l'étape 7.
- Sous 30 enregistrements avec l'espèce, l'application appelle le seuil « PROVISOIRE ». Ce minimum est une règle du projet, pas une garantie.
- Mieux vaut quelques extraits sur beaucoup de micros que beaucoup sur un seul : le but est de marcher à des endroits nouveaux.

Si l'espèce est rare, le tirage au hasard en trouvera peu. Annoter d'abord des enregistrements où vous savez qu'elle chante, puis utiliser la file de l'étape 9.

### Écouter à plusieurs

Chaque annotateur a un fichier `<nom>_reponses.json` dans `annotations/a_envoyer`. Il se met à jour à chaque validation. Il est prévu pour être envoyé à un collègue, qui le dépose dans son dossier `annotations_recues` et refait l'inventaire. L'écriture du fichier a été vérifiée, pas l'échange entre deux ordinateurs.

## 6. Encoder les enregistrements écoutés

Page « Encodage ». L'ordinateur résume chaque fenêtre de son en nombres. C'est l'étape la plus longue.

![Le choix de l'encodeur](guide-utilisateur/09-encodage.png)

1. Décocher tous les encodeurs sauf un. `birdnet` est le plus léger, et le seul entièrement déroulé pour ce guide.
2. Laisser « les seuls enregistrements annotés : de quoi comparer encodeurs et têtes ».
3. Cliquer sur « Valider et lancer l'encodage ».

La ligne sous les choix dit combien d'enregistrements restent à faire. Dans l'essai, `birdnet` a traité le son environ 31 fois plus vite qu'il ne se joue : à cette vitesse, 100 heures de son demandent un peu plus de 3 heures. C'est une seule mesure, sur un ordinateur occupé à d'autres calculs.

On peut fermer l'onglet et l'application : le calcul continue, et le suivi reprend à la réouverture. L'ordinateur, lui, doit rester allumé.

## 7. Entraîner et choisir le seuil

Page « Têtes ». Laisser `logistic` dans « Têtes comparées » : c'est la plus simple, et celle de ce guide.

« Précision minimale » règle le seuil. C'est la part de vrais chants attendue parmi les fenêtres signalées, **si l'espèce est aussi fréquente sur le terrain que dans vos écoutes**. C'est rarement le cas : on annote surtout là où l'espèce chante.

- 0,10 si chaque détection sera réécoutée. Le détecteur signale beaucoup et manque peu.
- 0,80 pour avoir moins de signalements à réécouter. Il se trompe moins, et manque davantage.

**Aucune valeur ne permet de prendre les signalements tels quels, sans contrôle à l'écoute.** L'aide affichée par l'application le laisse croire pour 0,80. Voici ce que devient cette précision de 0,80 quand l'espèce est plus rare sur le terrain que dans les écoutes de l'essai, où 21 fenêtres sur 100 contenaient le sifflet :

| Fenêtres avec l'espèce sur le terrain | Vrais chants parmi les fenêtres signalées |
|---|---|
| 21 sur 100, comme dans les écoutes | 80 sur 100 |
| 5 sur 100 | 44 sur 100 |
| 1 sur 100 | 13 sur 100 |
| 1 sur 1 000 | 1 ou 2 sur 100 |

Ce tableau est un calcul (règle de Bayes), pas une mesure. Il suppose que le détecteur retrouve les chants et se trompe sur le reste aussi souvent que dans vos écoutes. L'explication est simple : plus l'espèce est rare, plus il y a de fenêtres sans elle, et plus il y a d'occasions de se tromper.

Cliquer sur « Valider et lancer la comparaison ». Ce bouton compare, puis entraîne.

![Les résultats et le seuil](guide-utilisateur/10-tetes.png)

### Lire cette page

- **AP** est une note entre 0 et 1 : le détecteur range-t-il les enregistrements avec l'espèce devant les autres ? 1 veut dire un rangement parfait. Une note au hasard serait égale à la part de positifs, soit 0,50 dans l'essai (23 positifs sur 46).
- **AP, borne basse** et **AP, borne haute** disent à quel point cette note est sûre. Des bornes éloignées veulent dire : trop peu d'écoutes pour conclure. Deux têtes dont les bornes se chevauchent largement ne se départagent pas.
- « positifs » et « négatifs » sont les nombres d'enregistrements écoutés qui ont servi.
- Dans « Seuils de décision des têtes entraînées », lire la ligne « seuil choisi sans le micro jugé ». Le **rappel** est la part des fenêtres avec l'espèce qui sont retrouvées. La **précision** est la part de vrais chants parmi les fenêtres signalées. Ces chiffres sont mesurés sur des micros que le seuil n'a pas vus : ils valent mieux que ceux de la ligne du dessus, calculés sur les écoutes qui ont choisi le seuil. Ils restent mesurés sur vos écoutes, pas sur le terrain.
- « précision lue à la part de positifs du jeu annoté (0.211), pas à celle du stock » rappelle cette limite. Le « stock » est l'ensemble de vos enregistrements. Si l'espèce y est plus rare que dans vos écoutes, la vraie précision est plus basse que celle affichée.
- « plancher relevé de 0.1 à 0.349 » veut dire que l'application a pris une précision plus exigeante que la vôtre. Dans l'essai, 0,10 était moins que la part de fenêtres avec le sifflet (0,21) : tout signaler aurait suffi à l'atteindre.
- « seuil PROVISOIRE » veut dire que le détecteur marche, mais que ces chiffres peuvent beaucoup bouger. Annoter davantage.

### Régler le seuil par enregistrement

Cette règle est plus facile à comprendre : « accepter 5 enregistrements signalés à tort pour 100 sans l'espèce ». Elle ne dépend pas de la fréquence de l'espèce sur le terrain. Mais 5 pour 100 peut faire beaucoup : sur 1 000 enregistrements sans l'espèce, environ 50 seraient signalés à tort. L'écoute reste nécessaire.

**Elle demande des enregistrements sans l'espèce écoutés en entier** (à 95 % au moins). Or le poste ne fait écouter que 5 minutes à la fois d'un enregistrement plus long : il faut alors écouter toutes ses tranches. Si vos fichiers durent plus de 5 minutes, voir « Fichiers de plus de 5 minutes », plus bas.

Elle s'écrit dans `detecteur.yaml`. Si une ligne `decision:` sans `#` devant existe déjà, mettre ces deux réglages dessous.

```yaml
decision:
  unit: recording
  max_false_positives: 5
```

Pour ne manquer presque aucun site, quitte à tout réécouter, remplacer la dernière ligne par `min_recall: 0.9`, qui demande de retrouver 90 % des enregistrements avec l'espèce. Ne jamais mettre les deux.

La page « Têtes » affiche alors la règle à la place du champ. Relancer la comparaison pour l'appliquer.

![La règle par enregistrement affichée par la page Têtes](guide-utilisateur/14-regle-par-enregistrement.png)

Après ce nouveau calcul, **les lignes de « Seuils de décision des têtes entraînées » changent**. « seuil choisi sans le micro jugé » disparaît. La ligne à lire est maintenant, par exemple : « sur des points d'écoute non vus par le seuil : rappel 0.94 [0.81 ; 1.00], faux positifs pour 100 : 0.0 [0.0 ; 0.0] » (essai avec 16 enregistrements avec le sifflet et 16 sans : dernière version de chaque écoute, intervalle encore valable, cible sûre).

- Le **rappel** est ici la part des *enregistrements* avec l'espèce qui sont signalés, et non plus la part des fenêtres. Ne pas le comparer à celui de l'autre règle.
- Les **faux positifs pour 100** sont les enregistrements signalés à tort, sur 100 sans l'espèce. Il n'y a plus de précision.
- Entre crochets, les bornes de chaque chiffre. Un 0 obtenu sur 16 enregistrements ne prouve pas zéro erreur ailleurs : l'écran demande d'en écouter au moins 20 pour une tolérance de 5 pour 100.

### Fichiers de plus de 5 minutes

Le poste coupe ces fichiers en tranches de 5 minutes et n'en fait écouter qu'une à la fois. Un enregistrement compte comme « sans l'espèce » seulement si toutes ses tranches ont été écoutées. Les tranches déjà écoutées servent quand même à entraîner. Tant qu'aucun enregistrement sans l'espèce n'est écouté en entier, deux choses arrivent :

- la note AP ne peut pas être calculée : « AP nan » dans « Ce que le calcul a affiché » ;
- la règle par enregistrement arrête l'entraînement : « seuil par enregistrement : 16 enregistrements avec la cible et 0 sans elle écoutés en entier […] il faut des deux ».

**Le remède le plus simple est d'écouter les autres tranches.**

1. Au poste, une fois la file terminée, choisir de nouveau « Extraits au hasard » et cliquer sur « Générer la file ». Ce mode ne tire que des passages pas encore écoutés : il propose donc les tranches qui manquent.
2. Recommencer jusqu'à ce que les enregistrements voulus soient complets. Le poste compte ceux qui le sont : « 4 enregistrements tout écoutés écartés du tirage ».
3. Relancer la comparaison à la page « Têtes ».

Essai sur 8 fichiers fabriqués de 5 minutes et demie, 4 avec le sifflet et 4 sans (dernière version de chaque écoute, intervalle encore valable, cible sûre). Après une première file, l'écran donnait « 4 positifs, 0 négatifs, AP nan ». Après une seconde file, qui a proposé les quatre fins de fichier manquantes : « 4 positifs, 4 négatifs, AP 1.000 ». La règle par enregistrement marche alors aussi.

Avec des fichiers d'une heure, il faut écouter 12 tranches par enregistrement, et le tirage au hasard ne les donne pas dans l'ordre. Si c'est trop long, garder la « Précision minimale », ou choisir le seuil par extrait : écrire `unit: extract` au lieu de `unit: recording`. Les enregistrements sont alors découpés en extraits de 30 secondes, et la tolérance se compte pour 100 extraits. Un enregistrement de 10 minutes a 20 extraits, donc 20 occasions d'être signalé à tort : demander une tolérance plus basse. Ce choix règle le seuil, mais l'AP reste absente tant qu'aucun enregistrement sans l'espèce n'est écouté en entier.

### Pour en savoir plus

Le choix entre les deux règles, avec un exemple sur de vrais enregistrements, est expliqué dans [seuil-de-decision.md](seuil-de-decision.md).

## 8. Noter tous les enregistrements

Page « Scores ». Vérifier que « Encodeurs » et « Têtes » contiennent ceux que vous venez d'entraîner, puis cliquer sur « Valider et lancer les scores ». L'application encode d'abord ce qui manque : sur une grande campagne, compter des heures ou des jours.

Ne pas lancer cette page avant d'avoir annoté : elle encoderait tout le corpus pour rien.

![Les points d'écoute classés et les courbes d'activité](guide-utilisateur/11-scores.png)

### Lire le tableau « Points classés »

Une ligne par point d'écoute. La colonne la plus utile, `status`, est la dernière : faire défiler le tableau vers la droite.

| Colonne | Sens |
|---|---|
| `dataset`, `site`, `mic_id` | Le jeu, le site, le micro |
| `n_recordings` | Enregistrements notés |
| `n_positive` | Enregistrements où l'espèce est signalée |
| `n_suspect` | Toujours 0 avec les réglages de ce guide : une seule fenêtre au-dessus du seuil suffit à signaler l'enregistrement. **Les signaux brefs ou isolés ne sont donc pas mis à part** ; ils sont dans `n_positive` |
| `n_verified` | Enregistrements où quelqu'un a entendu l'espèce |
| `n_days_positive` | Nombre de jours avec un signalement |
| `max_fraction` | Plus grande part de fenêtres signalées dans un enregistrement |
| `n_annotated` | Enregistrements déjà écoutés |
| `status` | La conclusion, ci-dessous |

| `status` | Ce que l'on peut dire |
|---|---|
| « présence confirmée » | Quelqu'un a entendu l'espèce à ce point d'écoute |
| « à vérifier » | Le détecteur la signale, personne ne l'a encore entendue. **Ce n'est pas une présence** : écouter d'abord |
| « non détecté » | Rien n'est signalé. **Ce n'est pas une absence** : l'espèce a pu ne pas chanter, être trop loin, ou être manquée |

Pour les enregistrements déjà écoutés, le détecteur répète ce que vous lui avez appris. Ce sont les points d'écoute où `n_annotated` vaut 0 qui montrent ce qu'il apporte.

Le tableau est aussi un fichier `points_….csv`, dans `data/reports` du projet. Il s'ouvre avec un tableur. Le fermer avant de relancer les scores.

### Lire les courbes d'activité

À gauche, la part des enregistrements où l'espèce est signalée, selon l'heure du site. À droite, la part des jours avec un signalement, mois par mois. Les zones claires montrent l'incertitude. Une courbe décalée d'un nombre fixe d'heures indique un réglage d'heure oublié ou faux (étape 2). Le corriger ne suffit pas : les enregistrements déjà inventoriés gardent leur ancienne heure, et l'application n'a pas de bouton pour la refaire. La page « Données et contrôles » donne la commande à lancer pour chaque jeu, qui se termine par `--force`. Demander à la personne qui entretient le dépôt de la lancer, puis relancer les scores. Dans l'essai, cette commande a bien corrigé les heures et gardé toutes les écoutes.

La page « Visualiser » sert à comparer plusieurs encodeurs et plusieurs têtes. Avec un seul de chaque, elle n'apprend rien de plus.

## 9. Une nouvelle campagne, puis réentraîner

C'est l'usage courant, une fois le détecteur fait.

1. Copier les nouveaux sons dans `audio`, sous un **nouveau nom de jeu**.
2. « Données et contrôles » : relancer l'inventaire. Les anciens fichiers ne sont pas refaits. Dans l'essai : « 12 ajoutés » pour la nouvelle campagne et « 47 déjà inventoriés » pour l'ancienne.
3. « Scores » : lancer. Seuls les nouveaux sons sont encodés.
4. Lire le tableau. Dans l'essai, le micro E1, où le sifflet avait été mis dans 3 enregistrements sur 6, est sorti « à vérifier » avec 3 signalements. Le micro E2, sans sifflet, est sorti « non détecté ».
5. « Annoter » : ouvrir le poste et choisir le mode « File 60-20-20 (incertains, meilleurs, hasard) ». Il propose surtout les extraits où le détecteur hésite, quelques-uns où il est le plus sûr, et quelques-uns au hasard. Ce sont les écoutes qui lui apprennent le plus.
6. « Têtes » : relancer la comparaison. Le détecteur est réentraîné avec toutes vos écoutes.
7. « Scores » : relancer. Un nouveau tableau s'ajoute, terminé par `_v2`. L'ancien reste.

![Un extrait proposé par la file 60-20-20](guide-utilisateur/13-file-60-20-20.png)

Après ces écoutes, le micro E1 est passé à « présence confirmée ».

![Le tableau après le second entraînement](guide-utilisateur/15-scores-apres.png)

La nouvelle version prend toujours la place de l'ancienne. Comparer avant et après :

- l'AP ;
- la ligne « seuil choisi sans le micro jugé » ou, avec la règle par enregistrement, « sur des points d'écoute non vus par le seuil ».

Ne comparer cette ligne qu'entre deux entraînements faits avec la même règle : d'une règle à l'autre, le rappel ne compte pas la même chose. Si vous venez de changer de règle, ne comparer que l'AP. Si ces chiffres baissent nettement, relire les dernières écoutes. Une petite baisse, à l'intérieur des bornes, ne veut rien dire.

## 10. Reprendre après une coupure

| Ce qui s'est passé | Ce qu'il faut faire |
|---|---|
| L'onglet a été fermé | Ouvrir de nouveau l'application. Un calcul en route a continué |
| La fenêtre noire a été fermée | Double-cliquer de nouveau sur `Application.cmd`. L'encodage a continué, et le suivi reprend |
| Un calcul a été arrêté avec « Arrêter » | Relancer la même étape : « 46 déjà faits », seul le reste est calculé |
| L'ordinateur s'est éteint | Relancer la même étape. L'application est prévue pour dire que le calcul « a été interrompu ». Cette panne n'a pas été provoquée ici |
| L'écoute a été coupée au milieu | Ouvrir le poste et choisir son nom. La file reprend au premier extrait non écouté. Un tracé pas encore validé est perdu |

### Garder une copie de son travail

Les écoutes sont précieuses et ne se recalculent pas. Une fois le poste et l'application fermés, copier sur un autre disque le dossier du projet, sans son dossier `audio` si les originaux sont déjà ailleurs.

## 11. Que faire quand un message apparaît

| Message | Que faire |
|---|---|
| « uv est introuvable » | Installer `uv` (étape 1), fermer la fenêtre noire et relancer |
| « le décalage horaire du site est nécessaire » | Remplir le champ « Décalage horaire du site » : `-3` en Guyane (étape 2) |
| « Les cibles ont changé (cibles.yaml) depuis l'ouverture du projet » | `cibles.yaml` a été modifié pendant que l'application était ouverte. Cliquer sur « Rouvrir le projet » |
| « nom de détecteur refusé » | Enlever les espaces et les accents du nom |
| « le détecteur … existe déjà » | Choisir un autre nom. Les majuscules ne comptent pas |
| « un détecteur ne peut pas s'appeler … nom d'une commande » | Choisir un autre nom |
| « aucun enregistrement dans la base » | Déposer les sons dans `audio/<jeu>/<site>/<micro>/`, puis relancer l'inventaire |
| « fichier vide (0 octet) » | Recopier ce fichier depuis la carte ou l'original |
| « rien d'annoté pour l'encodage » | Annoter d'abord (étape 5) |
| « Rien d'encodé : passer d'abord par la page Encodage » | Faire l'encodage (étape 6). Le bouton de la page « Têtes » reste gris d'ici là |
| « aucun stock (encodage pas encore fait) : sauté » | Un des encodeurs choisis n'est pas encodé : il n'a pas été entraîné, même si le bandeau est vert. Faire son encodage (étape 6) |
| « étiquettes inconnues, rangées en inconnu_… » | Ces lignes de votre table ne servent pas. Ajouter la correspondance, renommer la table, relancer l'inventaire (étape 3). Si des écoutes ont été faites au poste depuis, en retirer d'abord les enregistrements réécoutés |
| « tables déjà importées qui se lisent autrement maintenant […] pas reprises » | Renommer la table, puis relancer l'inventaire (étape 3). Si des écoutes ont été faites au poste depuis, en retirer d'abord les enregistrements réécoutés |
| « seuil par enregistrement : … il faut des deux » | Écouter en entier d'autres enregistrements avec, ou sans, l'espèce. Fichiers de plus de 5 minutes : écouter les tranches qui manquent (étape 7) |
| « AP nan » | Aucun enregistrement sans l'espèce n'a été écouté en entier : écouter les tranches qui manquent (étape 7) |
| « précision lue à la part de positifs du jeu annoté » | Rien n'est cassé : la précision sur le terrain peut être plus basse (étape 7) |
| « seuil PROVISOIRE » | Rien n'est cassé : moins de 30 enregistrements avec l'espèce. Annoter davantage |
| « YAML illisible … cannot start any token » | Une tabulation dans un fichier de réglages : la remplacer par des espaces, à la ligne indiquée |
| « YAML illisible … expected '<document start>' » | Une ligne a été ajoutée au milieu des explications, qui commencent par `#`. La faute est au-dessus de la ligne indiquée. Couper la ligne ajoutée et la coller sous le vrai réglage, à la fin du fichier (étape 2) |
| « YAML illisible … mapping values are not allowed here » | Une ligne ajoutée n'est pas alignée sur celle du dessus : mettre le même nombre d'espaces au début des deux |
| « decision.unit demande une exigence et une seule » | Garder `max_false_positives` ou `min_recall`, pas les deux |
| « Rien n'est écrit, rien n'est lancé : un calcul de ce projet tourne déjà » | Attendre la fin, ou cliquer sur « Arrêter » en haut de la page |
| « Choix déjà écrits dans detecteur.yaml : rien à changer » | Tout va bien : le calcul part quand même |
| Beaucoup de lignes en anglais avec `tensorflow` | Des avertissements sans conséquence pendant l'encodage. Seul le bandeau final compte |

Certains messages parlent des fichiers `1_inventaire_qc`, `2_encodage_tetes`, `3_scores` ou `4_annoter`. Dans l'application, ce sont les pages « Données et contrôles », « Encodage » et « Têtes », « Scores », « Annoter ».

Pour demander de l'aide, envoyer le texte du volet « Ce que le calcul a affiché » et le fichier `data/reports/pipeline.md` du projet, qui garde la trace de tous les calculs.

## Sans l'application : les cinq fichiers à double-cliquer

Chaque dossier de projet contient cinq lanceurs, qui font le même travail avec les réglages déjà écrits. Ils servent surtout à lancer un long calcul sans ouvrir le navigateur. Ne pas en lancer un pendant qu'un calcul de l'application tourne sur le même projet.

| Fichier | Équivalent dans l'application |
|---|---|
| `1_inventaire_qc.cmd` | « Données et contrôles » |
| `2_encodage_tetes.cmd` | « Encodage », puis « Têtes » |
| `3_scores.cmd` | « Scores » |
| `4_annoter.cmd` | Le poste d'annotation |
| `5_visualiser.cmd` | « Visualiser » |

Les trois premiers finissent par « Terminé : code de sortie 0. » et attendent une touche. Un autre nombre que 0 signale un échec, expliqué au-dessus. Les deux derniers restent ouverts tant que l'on s'en sert : fermer la fenêtre noire et l'onglet du navigateur en même temps.

Le poste et le tableau de bord sont aussi joignables par les autres ordinateurs du même réseau, sans mot de passe, si le pare-feu de l'ordinateur le permet. Les fermer quand on ne s'en sert plus, surtout sur un réseau public.

## Refaire l'essai de ce guide

Pour qui entretient le dépôt. Le premier programme fabrique le projet d'essai dans un dossier temporaire, le second déroule les étapes 2 à 9 dans l'application et refait les images. Il faut Windows, Edge, et l'outil Playwright déjà en mémoire sur l'ordinateur. Compter environ 50 minutes sur un ordinateur occupé ; chaque étape se relance seule. Le code essayé est celui du dernier commit ; avec `--travail`, celui du dossier.

```
uv run --no-sync python scripts/guide_utilisateur/fabriquer.py <dossier vide> --poids <dossier des modèles> [--travail]
uv run --no-sync --offline --with playwright python scripts/guide_utilisateur/derouler.py <dossier>
```
