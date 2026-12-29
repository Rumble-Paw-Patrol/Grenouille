# Guide de l'utilisateur : faire et utiliser son détecteur, sans écrire de code

Ce guide s'adresse à un naturaliste qui a des enregistrements de terrain et une espèce à y chercher. Il va d'un ordinateur neuf à la liste des points d'écoute où l'espèce a été détectée. Presque tout se fait par des doubles-clics et dans le navigateur. Il y a deux exceptions, expliquées pas à pas : une ligne à copier dans une fenêtre de commande, une seule fois, à l'installation ; et quelques réglages à écrire dans un fichier texte.

**Une application plus simple existe pour les naturalistes**, encore à l'état de prototype : une carte des points d'écoute, l'écoute guidée, l'analyse d'un dossier et le choix du modèle, sans réglage technique. Choisissez-la, avec [son propre guide](guide-naturalistes.md), si vous voulez surtout savoir où un son a été entendu. Gardez l'application décrite ici si vous voulez régler chaque étape vous-même : les contrôles, l'encodeur, la tête et le seuil. Les deux demandent aujourd'hui la même installation (étape 1).

Le principe tient en une phrase : vous écoutez une partie des sons et vous montrez où est l'espèce, l'ordinateur apprend de vos écoutes, puis il note tous les autres enregistrements.

## Comment ce guide a été vérifié

Chaque étape a été déroulée le 25/12/2026 sur un ordinateur Windows 11, avec un projet fabriqué nommé `Demo`. Les étapes 2 à 9 ont été déroulées de nouveau le 26/12/2026 puis le 28/12/2026, sauf le bouton « Refaire l'inventaire » de l'étape 2, essayé à part sur un projet plus petit (voir plus bas). L'étape 10, reprendre après une coupure, n'a pas été refaite ces jours-là. Le projet `Demo` contient 60 fichiers de 30 secondes faits par un programme : du bruit, et dans 26 d'entre eux un sifflet qui joue le rôle de l'espèce. Les textes entre guillemets sont ceux des écrans, et les images viennent de ce projet. Aucun vrai enregistrement n'y figure.

Quelques points ont été vérifiés le 25/12/2026 par des commandes, sans passer par les écrans : une erreur d'heure à corriger (étapes 2 et 8), la table d'annotations mal reconnue ou renommée (étape 3), et ce qu'affiche le seuil choisi par enregistrement ou par extrait (étape 7). Les fichiers de plus de 5 minutes ont été essayés sur un second projet fabriqué, de 8 fichiers de 5 minutes et demie.

**Les images datent du 28/12/2026.** Elles ont toutes été refaites ce jour-là, avec le même projet fabriqué, car les écrans avaient changé depuis le 26/12/2026. Sur ces images, le vrai dossier de l'essai est remplacé par `C:\Grenouille` et celui de l'utilisateur par `C:\Users\vous` ; rien d'autre n'est retouché. Deux volets de la page « Données et contrôles » n'y sont vus que fermés : « Refaire l'inventaire des fichiers déjà lus », essayé sur un petit projet fabriqué de 20 fichiers de 12 secondes, et « Dossier renommé après l'inventaire », essayé sur ce petit projet puis sur le projet `Demo`.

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

### Vérifier l'heure

L'heure du site **se vérifie avant le premier inventaire**. Elle est écrite en haut de la page « Données et contrôles » : « Heure du site : UTC-3 » (image de l'étape 4). Deux réglages comptent :

1. **Le décalage du site** : l'heure locale moins l'heure universelle (UTC). C'est -3 en Guyane.
2. **L'horloge des enregistreurs** : à quelle heure étaient-ils réglés pendant la pose ? Un enregistreur écrit dans le nom de chaque fichier l'heure de sa propre horloge. Elle peut être à l'heure du site, ou à l'heure universelle, le réglage conseillé des AudioMoth. Un troisième choix, « à une autre heure », sert aux autres cas.

Un exemple, sous ces deux choix, dit ce qu'ils donnent. Le fichier `N1_20260302_060000.wav` porte 06:00 dans son nom. Si l'enregistreur était à l'heure du site, il commence à 06:00. S'il était à l'heure universelle, en Guyane, il commence à 03:00. Choisir ce qui correspond à la pose, puis cliquer sur « Valider l'heure du site ». Certains fichiers portent aussi leur fuseau à l'intérieur : c'est alors lui qui compte, et le second réglage ne change rien.

L'application écrit ces choix elle-même dans `detecteur.yaml`. Pour la Guyane et des enregistreurs à l'heure universelle, on y trouve (la ligne d'explication et sa date peuvent différer) :

```yaml
recorder:
  # Choisi dans l'application le 26/12/2026 : heure du site et des enregistreurs.
  filename_utc_offset_h: -3
  filename_tz_h: 0
```

Après l'inventaire, valider ne suffit plus : les enregistrements déjà inventoriés gardent leur ancienne heure. Il faut ensuite ouvrir « Refaire l'inventaire des fichiers déjà lus », plus bas sur la même page, et cliquer sur « Refaire l'inventaire ». Tous les fichiers sont relus, ce qui dure aussi longtemps que la première fois. Les heures et les durées sont corrigées. Les écoutes, les sons encodés et le détecteur sont gardés. Relancer ensuite la page « Scores ».

Laisser ce calcul finir. Arrêté en route, il laisse une partie des enregistrements à la nouvelle heure et le reste à l'ancienne. L'application le dit alors sur chaque page (« Inventaire à finir »). Il suffit de relancer l'inventaire, avec l'un ou l'autre bouton : il relit tous les fichiers, depuis le début.

Vérifier avant de cliquer que tous les sons sont là : disque branché, dossiers à leur place. Un fichier absent ou abîmé ne peut pas être relu, et garde l'ancienne heure alors que les autres ont la nouvelle. Le bandeau de fin est alors jaune (« des enregistrements déjà inventoriés n'ont pas été relus »), et chaque page affiche « Inventaire à finir » avec des exemples de ces fichiers. Remettre les fichiers à leur place, les réparer, ou fermer le programme qui les tenait ouverts, puis cliquer sur « Valider et lancer l'inventaire et les contrôles » : l'application voit qu'ils se lisent de nouveau et relit tout. Si le message revient alors que les fichiers sont bons, cliquer sur « Refaire l'inventaire » : ce bouton relit tout dans tous les cas. Si ces fichiers sont perdus pour de bon, le message reste, car leurs heures sont douteuses. Pour ne plus le voir, supprimer le fichier `inventaire_a_finir.json` du dossier `data/reports` du projet.

Ce bouton ne corrige pas un site ou un micro mal rangé : leur nom vient des dossiers. Pour cela, il y a un autre outil, « Dossier renommé après l'inventaire » (étape 3).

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

Les réglages du projet sont dans `detecteur.yaml`, au même endroit. Ce guide y ajoute quelques lignes, aux étapes 3 et 7. Quatre règles pour ces fichiers :

- **Une ligne qui commence par `#` est une explication : l'application ne la lit pas.** Le début du fichier en est rempli, avec un exemple. Ne rien ajouter au milieu de ces lignes : écrire sous les vrais réglages, à la fin du fichier.
- Les espaces au début des lignes comptent. Mettre des espaces, jamais la touche Tabulation, et une espace après les deux-points.
- **Ne jamais écrire deux fois le même titre de section.** L'application écrit elle-même dans `detecteur.yaml`. Si le fichier contient déjà une ligne `decision:` sans `#` devant, par exemple, ajouter la vôtre dessous. Écrit deux fois, le fichier est refusé : le message donne le titre et ses deux lignes. Réunir alors les deux sous un seul titre.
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
- **Ne plus déplacer ni renommer un fichier** après le premier inventaire : vos écoutes sont attachées à son emplacement. Cela vaut aussi pour les dossiers de site et de micro : les vérifier avant l'inventaire. Un dossier renommé ensuite est compté une seconde fois, ou écarté comme doublon, et ses écoutes restent sur l'ancien nom. Le bandeau de fin est alors jaune et parle de fichiers « introuvables ». Deux façons de réparer : si le nouveau nom est le bon, suivre la partie suivante ; si c'était une erreur, redonner au dossier son ancien nom, relancer l'inventaire, puis suivre aussi la partie suivante, qui retire les enregistrements restés au nom abandonné.

### Si un dossier a été renommé après l'inventaire

La page « Données et contrôles » a un volet « Dossier renommé après l'inventaire ». Il rattache les écoutes au nouveau nom et retire les enregistrements comptés deux fois.

1. Fermer le poste d'annotation, et copier le dossier `data` du projet sur un autre disque. Le rattachement ne s'annule pas d'un clic. Si un collègue doit encore renvoyer des écoutes, attendre son fichier et l'importer avant.
2. Cliquer sur « 1. Voir ce qui serait rattaché ». Rien n'est changé. La page liste chaque dossier, avec son ancien et son nouveau nom, et le nombre d'enregistrements écoutés.
3. Lire cette liste. Si elle est juste, cliquer sur « 2. Rattacher », dans le même volet. Ce bouton reste gris tant que l'essai n'a rien trouvé, et se referme si la base a changé depuis.
4. Relancer la page « Scores » : le tableau et les courbes portent encore les anciens noms.

Le même son se reconnaît à l'empreinte de son fichier, un nombre calculé sur tout son contenu : deux fichiers identiques ont la même, un fichier modifié ou converti en a une autre. Les écoutes, les drapeaux posés à la main, les sons encodés et les scores sont gardés. Les fichiers de son ne sont pas touchés. Dans l'essai, sur un projet fabriqué de 20 fichiers dont 8 dans le dossier renommé, les 8 ont été rattachés, et la page « Annoter » comptait les mêmes écoutes avant et après. Un second essai, sur le projet `Demo`, a donné la même chose : 8 enregistrements rattachés, et 58 écoutés avant comme après, dont 26 avec le sifflet (dernière version de chaque écoute, intervalle encore valable, cible sûre).

Les cas douteux sont refusés et listés en jaune, avec leur raison. Rien ne change pour eux :

- le son a été écouté sous ses deux noms ;
- il existe en plusieurs copies ;
- son empreinte n'est pas dans la base ;
- il a été mis de côté pour le test (jeu gelé) sous un de ses noms, et écouté sous l'autre ;
- son point d'écoute est réservé au test dans le plan du projet, et le plan ne connaît pas le nouveau nom. Le détecteur apprendrait alors des sons gardés pour le juger. La ligne dit ce qu'il faut ajouter au fichier de partition. Un projet sans plan n'est pas concerné ;
- le nouveau dossier contient aussi d'autres sons. Ce peut être une copie laissée sur la carte mémoire d'un autre relevé. Si c'est bien un renommage, la ligne donne ce qu'il faut ajouter à la commande `kit <projet> rattacher` pour le dire.

Si vous partagez vos écoutes avec un autre ordinateur, lire la ligne « À VÉRIFIER » qui parle de l'identifiant de l'ancien nom. Dans un projet créé avec les réglages d'origine, un son écouté avant le renommage garde son ancien numéro. Sur votre ordinateur, rien ne manque. Un autre ordinateur, qui n'a vu que le nouveau nom, ne connaît pas ce numéro : l'import de vos écoutes y range alors l'écoute d'après l'emplacement du son, et dit combien il en a rangé ainsi. C'est juste si chaque nom de dossier désigne les mêmes sons sur les deux ordinateurs. Quand le numéro et l'emplacement ne s'accordent pas, ou que l'import ne peut pas savoir quel son a été écouté, il saute la ligne et dit combien. C'est ce qui arrive aux écoutes d'un ordinateur où le dossier porte encore l'ancien nom : y renommer le dossier de la même façon, lancer `kit <projet> rattacher`, puis renvoyer les écoutes. Il reste un cas qu'il ne peut pas voir, car le fichier d'écoutes ne contient pas l'empreinte des sons : si deux dossiers ont échangé leurs noms, ou si un nom a resservi à d'autres sons, une écoute peut aller sur le mauvais son, parfois sans aucun avertissement (quand les deux ordinateurs ont donné le même nom de dossier à des sons différents). Dans ce cas, donner à cet ordinateur la base entière (`kit <projet> copier-base`) et non les fichiers d'écoutes. Les sons jamais écoutés prennent le numéro du nouveau nom et ne sont pas concernés, sauf ceux qui attendent dans une file d'écoute ou dont un long calcul est déjà rangé sous l'ancien numéro : ils le gardent, pour que rien ne soit perdu, et la page les compte sur une ligne à part.

Limite : l'outil ne voit pas deux dossiers dont on a échangé les noms. Ne jamais donner à un dossier le nom d'un autre dossier déjà inventorié.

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

Dans l'essai, renommer la table a suffi : les 16 enregistrements sans le sifflet ont été repris, et les 16 avec le sifflet n'ont pas été comptés deux fois (dernière version de chaque écoute, intervalle encore valable, cible sûre). Le message de l'écran propose à la place une commande, `import-annotations --relire` ; vous n'en avez pas besoin.

Une table corrigée après coup doit, elle aussi, changer de nom pour être relue. Les tables de Raven et d'Audacity sont décrites dans le fichier `LISEZMOI.md` du dossier (non essayées ici).

### Une table lue après des écoutes au poste ne change pas vos corrections

Une table neuve, ou renommée, peut être déposée même après des écoutes au poste : **votre écoute l'emporte**. Un chant que vous avez retiré ne revient pas, un chant que vous avez raccourci garde vos bornes, et un chant que vous avez ajouté est gardé, même si la table dit que l'enregistrement est sans l'espèce (cas essayés). Il n'y a aucune ligne à retirer de la table.

Chaque désaccord est compté dans « Ce que le calcul a affiché », sur une ligne qui commence par « attention » : « … chants reçus sont contredits par une écoute au poste », ou « … chants reçus débordent des bornes d'un chant tracé au poste ». Elle revient à chaque inventaire. L'application ne sait pas quand la table a été écrite : si c'est la table qui a raison, réécouter le passage en entier au poste et y tracer le chant.

## 4. Faire l'inventaire et les contrôles

Page « Données et contrôles ». Laisser les contrôles cochés et cliquer sur « Valider et lancer l'inventaire et les contrôles ».

![La page Données et contrôles avant l'inventaire](guide-utilisateur/03-donnees.png)

Pendant un calcul, un cadre « Calcul en cours » donne la durée et un bouton « Arrêter ». À la fin, un bandeau l'annonce, par exemple : « Dernier calcul : inventaire et contrôles, terminé en 9 s ». Il est vert si tout s'est bien passé. Un bandeau rouge dit « échec » et sa cause est écrite dessous. Un bandeau jaune demande de lire la suite : le calcul est allé au bout, mais quelque chose manque. Le bandeau reste en haut des autres pages jusqu'au calcul suivant : c'est pourquoi on le voit sur les images des étapes 5 et 6.

Lire ensuite « Enregistrements écartés ». Chaque ligne dit combien de fichiers un contrôle a signalés. Un enregistrement coché ici ne sert plus à rien ensuite, mais son fichier reste à sa place. Décocher une ligne si le contrôle se trompe pour votre espèce, puis cliquer sur « Valider ces exclusions ».

Un enregistrement où l'espèce a été entendue dans ce projet n'est jamais écarté par ces cases. Une espèce notée seulement dans une table d'annotations reçue ne suffit pas : tant que personne ne l'a entendue ici, l'enregistrement peut être écarté. La page dit combien sont dans ce cas.

![Un enregistrement silencieux écarté sur 47](guide-utilisateur/04-enregistrements-ecartes.png)

Dans l'essai, un fichier muet a été écarté : « 46 sur 47 » sont gardés. Un fichier vide a été refusé : le bandeau de fin est alors jaune (« des fichiers n'ont pas pu être lus »). Un second bandeau, dessous, dit combien de fichiers sont en erreur et en nomme un, avec la cause : « fichier vide (0 octet) : copie interrompue ? le recopier ». Le volet « Ce que le calcul a affiché » donne en plus l'emplacement de la liste complète, à la ligne « détail ».

Vérifier enfin le tableau « Déjà dans la base », plus haut sur la page : le nombre d'enregistrements et de micros doit être celui que vous attendez.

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

La page compte les enregistrements écoutés, avec et sans la cible. Elle ne compte que les fenêtres encore valables, dans la dernière version de chaque écoute, et où l'espèce est sûre. Si vous corrigez une écoute, l'ancienne n'est plus comptée. Une table d'annotations déposée ou renommée ensuite n'annule pas cette correction (étape 3).

Ce compte comprend aussi les tables d'annotations reçues. S'il y en a, une ligne dit combien d'enregistrements n'ont pas encore été écoutés dans ce projet, et combien n'ont l'espèce que dans une table.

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

La ligne sous les choix dit combien d'enregistrements restent à faire. Dans les essais, `birdnet` a traité le son de 18 à 46 fois plus vite qu'il ne se joue : à cette vitesse, 100 heures de son demandent de 2 heures et quart à 5 heures et demie. Ce sont cinq mesures, quatre sur 23 minutes de son et une sur 6 minutes, sur un seul ordinateur. Les plus lentes ont été faites pendant que d'autres calculs l'occupaient.

On peut fermer l'onglet et l'application : le calcul continue, et le suivi reprend à la réouverture. L'ordinateur, lui, doit rester allumé.

## 7. Entraîner et choisir le seuil

Page « Têtes ». Laisser `logistic` dans « Têtes comparées » : c'est la plus simple, et celle de ce guide.

« Précision minimale » règle le seuil. C'est la part de vrais chants attendue parmi les fenêtres signalées, **si l'espèce est aussi fréquente sur le terrain que dans vos écoutes**. C'est rarement le cas : on annote surtout là où l'espèce chante.

- 0,10 si chaque détection sera réécoutée. Le détecteur signale beaucoup et manque peu.
- 0,80 pour avoir moins de signalements à réécouter. Il se trompe moins, et manque davantage.

**Aucune valeur ne permet de prendre les signalements tels quels, sans contrôle à l'écoute.** L'aide du champ, sous le point d'interrogation, le rappelle avec un exemple. Voici ce que devient cette précision de 0,80 quand l'espèce est plus rare sur le terrain que dans les écoutes de l'essai, où 21 fenêtres sur 100 contenaient le sifflet :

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

- la note AP ne peut pas être calculée. Le bandeau de fin est jaune, avec une ligne « SANS NOTE PAR ENREGISTREMENT » qui dit ce qui manque et quoi faire. Si le projet cherche plusieurs espèces, cette ligne nomme celle qui n'a pas de note. Le détecteur est entraîné, et des mesures par fenêtre existent : une AP par fenêtre dans le rapport, et, avec la règle par fenêtre, le rappel et la précision du seuil dans « Ce que le calcul a affiché ». Elles ne portent que sur les passages écoutés, et ne disent pas ce que le détecteur vaut sur des enregistrements entiers ;
- la règle par enregistrement arrête l'entraînement : « seuil par enregistrement : 16 enregistrements avec la cible et 0 sans elle écoutés en entier […] il faut des deux ».

**Le remède le plus simple est d'écouter les autres tranches.**

1. Au poste, une fois la file terminée, choisir de nouveau « Extraits au hasard » et cliquer sur « Générer la file ». Ce mode ne tire que des passages pas encore écoutés : il propose donc les tranches qui manquent.
2. Recommencer jusqu'à ce que les enregistrements voulus soient complets. Le poste compte ceux qui le sont : « 4 enregistrements tout écoutés écartés du tirage ».
3. Relancer la comparaison à la page « Têtes ».

Essai sur 8 fichiers fabriqués de 5 minutes et demie, 4 avec le sifflet et 4 sans (dernière version de chaque écoute, intervalle encore valable, cible sûre). Après une première file, l'écran donnait « 4 positifs, 0 négatifs, AP nan » (le bandeau jaune a été ajouté après cet essai). Après une seconde file, qui a proposé les quatre fins de fichier manquantes : « 4 positifs, 4 négatifs, AP 1.000 ». La règle par enregistrement marche alors aussi.

Avec des fichiers d'une heure, il faut écouter 12 tranches par enregistrement, et le tirage au hasard ne les donne pas dans l'ordre. Si c'est trop long, garder la « Précision minimale », ou choisir le seuil par extrait : écrire `unit: extract` au lieu de `unit: recording`. Les enregistrements sont alors découpés en extraits de 30 secondes, et la tolérance se compte pour 100 extraits. Un enregistrement de 10 minutes a 20 extraits, donc 20 occasions d'être signalé à tort : demander une tolérance plus basse. Ce choix règle le seuil, mais l'AP reste absente tant qu'aucun enregistrement sans l'espèce n'est écouté en entier.

### Pour en savoir plus

Le choix entre les deux règles, avec un exemple sur de vrais enregistrements, est expliqué dans [seuil-de-decision.md](seuil-de-decision.md).

## 8. Noter tous les enregistrements

Page « Scores ». Vérifier que « Encodeurs » et « Têtes » contiennent ceux que vous venez d'entraîner, puis cliquer sur « Valider et lancer les scores ». L'application encode d'abord ce qui manque : sur une grande campagne, compter des heures ou des jours.

Ne pas lancer cette page avant d'avoir annoté : elle encoderait tout le corpus pour rien.

![Les points d'écoute classés et les courbes d'activité](guide-utilisateur/11-scores.png)

### Lire le tableau « Points classés »

Une ligne par point d'écoute. La colonne la plus utile, « conclusion », vient juste après le micro. Laisser la souris sur un titre de colonne affiche son explication. Les deux dernières colonnes, « suspects » et « part de fenêtres, au plus », sont coupées ou cachées sur l'image : faire défiler le tableau vers la droite pour les lire.

| Colonne à l'écran | Nom dans le fichier | Sens |
|---|---|---|
| jeu, site, micro | `dataset`, `site`, `mic_id` | Le jeu, le site, le micro |
| conclusion | `status` | Ce que l'on peut dire, ci-dessous |
| signalés | `n_positive` | Enregistrements où l'espèce est signalée |
| entendus | `n_verified` | Enregistrements où quelqu'un a entendu l'espèce |
| déjà écoutés | `n_annotated` | Enregistrements déjà écoutés |
| enregistrements | `n_recordings` | Enregistrements notés |
| jours signalés | `n_days_positive` | Nombre de jours avec un signalement |
| suspects | `n_suspect` | Toujours 0 avec les réglages de ce guide : une seule fenêtre au-dessus du seuil suffit à signaler l'enregistrement. **Les signaux brefs ou isolés ne sont donc pas mis à part** ; ils sont dans « signalés » |
| part de fenêtres, au plus | `max_fraction` | Plus grande part de fenêtres signalées dans un enregistrement |

| Conclusion | Ce que l'on peut dire |
|---|---|
| « présence confirmée » | Quelqu'un a entendu l'espèce à ce point d'écoute |
| « à vérifier » | Le détecteur la signale, personne ne l'a encore entendue. **Ce n'est pas une présence** : écouter d'abord |
| « non détecté » | Rien n'est signalé. **Ce n'est pas une absence** : l'espèce a pu ne pas chanter, être trop loin, ou être manquée |

Pour les enregistrements déjà écoutés, le détecteur répète ce que vous lui avez appris. Ce sont les points d'écoute où « déjà écoutés » vaut 0 qui montrent ce qu'il apporte.

Le tableau est aussi un fichier `points_….csv`, dans `data/reports` du projet. Il s'ouvre avec un tableur. Le fermer avant de relancer les scores.

### Lire les courbes d'activité

À gauche, la part des enregistrements où l'espèce est signalée, selon l'heure du site. À droite, la part des jours avec un signalement, mois par mois. Les zones claires montrent l'incertitude. Quand un site n'a qu'un mois d'enregistrements, comme dans l'essai, le graphique de droite se réduit à un point par site, avec un trait vertical pour l'incertitude. Les sites d'un même mois y sont écartés les uns des autres pour rester visibles, comme `site_nord` et `site_sud` ici, tous deux en mars : cet écart est un choix de dessin et ne dit rien de la date. Une courbe décalée d'un nombre fixe d'heures indique un réglage d'heure oublié ou faux (étape 2). Le corriger ne suffit pas : il faut aussi refaire l'inventaire, avec le bouton de la page « Données et contrôles » (étape 2), puis relancer les scores. Dans un essai sur 20 fichiers fabriqués, ce bouton a bien corrigé les heures et gardé toutes les écoutes.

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
| Un calcul a été arrêté avec « Arrêter » | Relancer la même étape : « 46 déjà faits », seul le reste est calculé. Exception : « Refaire l'inventaire » arrêté en route repart du début (étape 2) |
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
| « Les têtes choisies ont toutes besoin de jetons », ou « AUCUNE TÊTE COMPARÉE » | Certaines têtes (`attentive`, `proto_probe`, `cascade`) lisent des « jetons », le détail que certains encodeurs donnent à l'intérieur d'une fenêtre. BirdNET n'en donne pas. Ajouter `logistic` dans « Têtes comparées », puis relancer. La ligne « AUCUNE TÊTE COMPARÉE » apparaît aussi, avec sa raison, quand l'encodeur choisi n'a encore rien encodé |
| « aucun stock (encodage pas encore fait) : sauté » | Un des encodeurs choisis n'est pas encodé : il n'a pas été entraîné, même si le bandeau est vert. Faire son encodage (étape 6) |
| « enregistrements du jeu en base sont introuvables » | Disque débranché, ou dossier renommé après l'inventaire : brancher le disque, ou ouvrir le volet « Dossier renommé après l'inventaire » (étape 3) |
| « étiquettes inconnues, rangées en inconnu_… » | Ces lignes de votre table ne servent pas. Ajouter la correspondance, renommer la table, relancer l'inventaire (étape 3). |
| « tables déjà importées qui se lisent autrement maintenant […] pas reprises » | Renommer la table, puis relancer l'inventaire (étape 3). |
| « seuil par enregistrement : … il faut des deux » | Écouter en entier d'autres enregistrements avec, ou sans, l'espèce. Fichiers de plus de 5 minutes : écouter les tranches qui manquent (étape 7) |
| « SANS NOTE PAR ENREGISTREMENT », ou « AP nan » | Aucun enregistrement sans l'espèce n'a été écouté en entier : écouter les tranches qui manquent (étape 7) |
| « précision lue à la part de positifs du jeu annoté » | Rien n'est cassé : la précision sur le terrain peut être plus basse (étape 7) |
| « seuil PROVISOIRE » | Rien n'est cassé : moins de 30 enregistrements avec l'espèce. Annoter davantage |
| « YAML illisible … cannot start any token » | Une tabulation dans un fichier de réglages : la remplacer par des espaces, à la ligne indiquée |
| « YAML illisible … expected '<document start>' » | Une ligne a été ajoutée au milieu des explications, qui commencent par `#`. La faute est au-dessus de la ligne indiquée. Couper la ligne ajoutée et la coller sous le vrai réglage, à la fin du fichier (étape 2) |
| « YAML illisible … mapping values are not allowed here » | Une ligne ajoutée n'est pas alignée sur celle du dessus : mettre le même nombre d'espaces au début des deux |
| « … est écrit deux fois, lignes … et … » | Un titre de section est présent deux fois dans un fichier de réglages : réunir les deux contenus sous un seul titre (étape 2) |
| « section decision illisible dans detecteur.yaml » | Il manque une espace après un deux-points : écrire `unit: recording`, et non `unit:recording` |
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

Pour qui entretient le dépôt. Le premier programme fabrique le projet d'essai dans un dossier temporaire, le second déroule les étapes 2 à 9 dans l'application et refait les images. Il faut Windows, Edge, et l'outil Playwright déjà en mémoire sur l'ordinateur. Compter 10 à 15 minutes sur un ordinateur libre, et de 25 à 50 sur un ordinateur occupé ; chaque étape se relance seule. Si quelqu'un se sert de l'application sur le même ordinateur, ajouter `--port` avec un numéro libre, par exemple 31870 : l'essai n'occupe alors pas le port habituel de l'application. Le code essayé est celui du dernier commit ; avec `--travail`, celui du dossier.

```
uv run --no-sync python scripts/guide_utilisateur/fabriquer.py <dossier vide> --poids <dossier des modèles> [--travail]
uv run --no-sync --offline --with playwright python scripts/guide_utilisateur/derouler.py <dossier> [--port <numéro>]
```
