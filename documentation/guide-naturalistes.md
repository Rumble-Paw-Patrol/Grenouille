# Guide de l'application pour les naturalistes

Ce guide s'adresse aux personnes qui posent des enregistreurs et qui veulent savoir où un son a été entendu : le chant d'une espèce, un coup de feu, la pluie. Il ne demande aucune connaissance en informatique ni en statistique. Les mots entre guillemets sont ceux que vous lirez à l'écran.

Quatre mots reviennent partout. Un **enregistreur** est le boîtier posé sur le terrain. Un **enregistrement** est un fichier de son. Un **point d'écoute** est un endroit où un enregistreur a été posé. Un **modèle** est un programme qui a appris à reconnaître un son à partir d'écoutes : il propose, et c'est votre oreille qui confirme.

Toutes les images viennent de projets d'exemple : leurs sons, leurs lieux, leurs positions et leurs écoutes sont inventés.

1. [Ouvrir l'application et ses exemples](#1-ouvrir-lapplication-et-ses-exemples)
2. [Lire la carte](#2-lire-la-carte)
3. [Ouvrir la fiche d'un point](#3-ouvrir-la-fiche-dun-point)
4. [Écouter et répondre](#4-écouter-et-répondre)
5. [Revenir du terrain et analyser un dossier](#5-revenir-du-terrain-et-analyser-un-dossier)
6. [Donner les positions GPS](#6-donner-les-positions-gps)
7. [Exporter vers QGIS et Excel](#7-exporter-vers-qgis-et-excel)
8. [Créer un projet pour un autre son](#8-créer-un-projet-pour-un-autre-son)
9. [Améliorer un modèle et le comparer](#9-améliorer-un-modèle-et-le-comparer)
10. [Quand ça ne marche pas](#10-quand-ça-ne-marche-pas)

## 1. Ouvrir l'application et ses exemples

<!-- Lancement : paragraphe à remplacer quand l'installation en un clic sera prête. -->
Aujourd'hui, l'application s'ouvre depuis le dossier du projet Grenouille, une fois qu'une personne à l'aise avec l'informatique l'a installé sur votre ordinateur. Dans ce dossier, ouvrez `kit`, puis `naturaliste`, et double-cliquez sur `Ouvrir les exemples.cmd` pour vous entraîner, ou sur `Ouvrir.cmd` pour travailler. Windows cache souvent la fin des noms : vous lirez alors seulement `Ouvrir les exemples` ou `Ouvrir`. Les fichiers aux mêmes noms qui finissent par `.command` sont pour les Mac : ne les prenez pas. Une fenêtre noire apparaît, puis l'application s'ouvre dans votre navigateur internet. Gardez la fenêtre noire ouverte : la fermer arrête l'application. L'application tient aussi dans une fenêtre étroite, à côté de QGIS par exemple : quand la largeur manque, les nombres passent sous la carte.

Commencez par les exemples : vous pouvez tout y essayer sans rien abîmer. La première fois, l'ordinateur les fabrique, ce qui peut demander un quart d'heure. Les fois suivantes, ils s'ouvrent directement.

![Le menu des projets d'exemple, ouvert en haut à droite](guide-naturalistes/01-exemples.png)

En haut à gauche, trois onglets : « Carte » montre les résultats, « Analyser » ajoute des enregistrements, « Modèles » montre ce que vaut le modèle. En haut à droite, le nom du projet ouvre un menu qui permet d'en changer. Ce guide suit le projet « Exemple grenouille ».

## 2. Lire la carte

![La carte des points d'écoute et sa légende](guide-naturalistes/02-carte.png)

Chaque signe est un point d'écoute. La légende, à droite, compte les points de chaque sorte.

| Signe | Mots de la légende | Ce que cela veut dire |
|---|---|---|
| Rond vert foncé, coché | « Présence confirmée à l'oreille » | Une personne a entendu le son ici. |
| Losange vert clair | « Détection probable » | Le modèle signale plus d'enregistrements que ses erreurs habituelles n'en expliquent. Personne n'a encore confirmé. |
| Losange blanc au bord vert | « À vérifier à l'oreille » | Le modèle signale quelque chose, mais cela ne suffit pas : ce sont peut-être ses erreurs habituelles, il s'est déjà trompé ici, ou une écoute a laissé un doute. |
| Rond beige | « Aucune détection » | Le modèle n'a rien signalé. Plus le beige est foncé, plus un enregistrement est passé près d'être signalé. |
| Rond beige barré d'une croix | « Détections écartées » | Le modèle avait signalé quelque chose ; à l'écoute, ce n'était pas le son cherché. |
| Carré gris | « Pas encore analysé » | Le modèle n'a pas encore lu ces enregistrements. |
| Carré vide | « Réservé à l'évaluation du modèle » | Ce point sert à contrôler le modèle. Ses résultats restent cachés pour que le contrôle soit honnête. |

D'autres signes sont plus rares, et la légende les nomme quand ils apparaissent. Un chiffre en gras à côté d'un signe indique que plusieurs points sont au même endroit : cliquez dessus pour en voir la liste.

**Pourquoi l'application ne parle jamais d'absence.** Un enregistreur n'entend que ce qui se produit près de lui, pendant qu'il enregistre. L'animal a pu se taire, chanter plus loin ou être couvert par la pluie, et le modèle a pu le manquer. « Aucune détection » veut donc dire que rien n'a été signalé dans ces enregistrements, et non que l'animal n'est pas là. Quand un point compte moins de 5 jours analysés, l'application le rappelle : « Une présence a pu passer inaperçue. »

Cliquez sur un signe pour lire le résumé du point.

![Le résumé d'un point d'écoute, à droite de la carte](guide-naturalistes/03-point.png)

Au-dessus de la carte, « Liste » montre les mêmes points en lignes, « Arborescence » les range par lieu, et « Tableau » compte les détections par mois ou par heure. « Filtrer » n'en garde qu'une partie. Sous la carte, « Fond de carte » permet d'afficher le « Plan en ligne (IGN) » : il demande internet, et le site qui le fournit saura quelle zone vous regardez. Vos sons et vos résultats ne sont pas envoyés.

## 3. Ouvrir la fiche d'un point

Cliquez sur un point de la carte, puis sur « Voir la fiche du point ». Pour suivre ce guide, choisissez le rond vert foncé de la Parcelle E (l'enregistreur E11) : c'est celui des images, et le seul de l'exemple suivi assez longtemps pour montrer des saisons.

![Le haut de la fiche d'un point d'écoute](guide-naturalistes/04-fiche.png)

Le haut de la fiche résume ce qui a été analysé et écouté. Le **score** est la note que le modèle donne à un enregistrement : « Le score va de 0 à 10. À partir de 5, le modèle signale. » Ce n'est pas une probabilité : une note de 8 ne veut pas dire 8 chances sur 10 que le son soit là. Elle sert à choisir quoi écouter d'abord.

Descendez jusqu'à « Détections ».

![Les courbes selon l'heure et selon la saison](guide-naturalistes/05-courbes.png)

- À gauche, « Selon l'heure » montre à quels moments de la journée le son est signalé. Un rond à 40 % veut dire que, parmi les enregistrements faits à cette heure, 40 sur 100 ont une détection.
- À droite, « Selon la saison » montre la part des jours où le son est signalé au moins une fois, mois par mois. Si le suivi est trop court pour parler de saison, « Jour après jour » prend sa place.
- Le trait vertical gris est la **marge d'incertitude** : la vraie valeur s'y trouve probablement. Plus il est long, moins on en sait. Si les traits de deux mois se recouvrent largement, ne concluez pas que ces mois sont différents.
- La ligne en tirets est le niveau que les erreurs du modèle pourraient atteindre à elles seules. Sous cette ligne, les détections du modèle ne prouvent rien à elles seules. Mais les courbes comptent aussi les présences entendues à l'oreille : un son confirmé par une écoute reste une preuve, même sous la ligne.
- Les barres grises du bas comptent ce qui a été analysé. Une valeur tirée de peu d'enregistrements est fragile.

**Tous les points n'ont pas de courbes**, et ce n'est pas une panne. Si le modèle n'a rien signalé, ou si ses détections ont été écartées à l'écoute, une phrase le dit à la place des courbes, avec le nombre d'enregistrements analysés. Si le point n'est pas encore analysé, ou s'il est réservé au contrôle du modèle, la fiche le dit aussi.

« Voir les nombres », sous les courbes, donne les valeurs exactes. Plus bas, la partie « Enregistrements » en donne la liste : « Cliquez sur une ligne pour l'écouter. »

## 4. Écouter et répondre

Revenez à l'onglet « Carte » et cliquez sur un losange vert clair, par exemple celui de la Parcelle F (l'enregistreur E13), puis sur « Écouter les détections ». Choisissez bien un losange pour commencer, car le nom du bouton vert change selon le point :

- Un losange propose le plus souvent « Écouter les détections » : c'est là que vos réponses sont le plus utiles.
- Un rond vert foncé propose le plus souvent « Écouter les passages confirmés ». Il vous fait réentendre le son là où il a déjà été reconnu, ce qui aide à se former l'oreille. On n'y donne pas de nouvelle réponse : on peut seulement changer l'ancienne, avec « Corriger ». Si ses enregistrements servent à évaluer le modèle, ils ne s'écoutent pas, et le point le dit.
- Un rond beige propose « Écouter les mieux notés » : ce sont des enregistrements que le modèle n'a pas signalés, en commençant par les meilleures notes. Vous y répondez de la même façon.
- Un carré gris propose « Analyser » : le modèle doit d'abord lire ces enregistrements.

La première fois que vous écoutez, l'application demande « Qui écoute ? » : écrivez votre nom, puis cliquez sur « Commencer ». Votre nom reste avec vos réponses, ce qui permet de savoir qui a entendu quoi. Mettez un casque si vous en avez un.

![L'écran d'écoute](guide-naturalistes/06-ecoute.png)

L'image montre le son : le temps va de gauche à droite, les sons graves sont en bas et les aigus en haut. Plus une tache est sombre, plus le son est fort. Le petit trait vert, sur le bord gauche, indique la hauteur du son cherché. Cliquez sur le bouton rond pour lancer le son, puis répondez.

- « Entendu » : vous avez reconnu le son.
- « Rien » : vous ne l'avez pas entendu. Le bouton ne s'active qu'une fois le son écouté jusqu'au bout. Si le modèle avait signalé ce son, il s'est trompé : un point en « Détection probable » passe alors en « À vérifier à l'oreille », même s'il lui reste beaucoup de détections. C'est normal, et d'autres écoutes trancheront.
- « Pas sûr » : vous hésitez. C'est une vraie réponse, bien plus utile qu'une réponse au hasard.

Les touches 1, 2 et 3 du clavier donnent ces trois réponses, et la barre d'espace lance ou arrête le son. « Écouter un exemple » vous fait entendre un son déjà confirmé. « Passer » mène au suivant sans répondre.

Après « Entendu », l'application demande à quel moment.

![Le choix du moment où le son est entendu](guide-naturalistes/07-moment.png)

La zone verte est la proposition de l'application. Déplacez ses deux bords si besoin, puis cliquez sur « C'est là ».

**S'il n'y a pas de zone verte**, l'application n'a rien à proposer, et c'est à vous de montrer le moment. Cliquez sur l'image, là où vous entendez le son : la zone verte apparaît à cet endroit.

Ne choisissez « Du début à la fin » que si le son dure vraiment tout ce temps. Sinon, le modèle apprendrait que les silences et les autres bruits du passage sont aussi le son cherché.

Vos réponses sont enregistrées au fur et à mesure : vous pouvez vous arrêter quand vous voulez. Pour revenir sur la dernière réponse, cliquez sur « Corriger ».

Une seule écoute sûre suffit à confirmer la présence. L'application le dit, et vous propose alors de passer au point suivant ou de continuer.

## 5. Revenir du terrain et analyser un dossier

**Avant de commencer.** Copiez le contenu de la carte mémoire sur l'ordinateur ou sur un disque dur, dans un dossier par lieu, avec un sous-dossier par enregistreur. Ne déplacez plus ce dossier ensuite : l'application ne copie pas les sons, elle va les relire là où ils sont. Elle lit les fichiers `.wav` et `.flac`.

Ouvrez l'onglet « Analyser » et cliquez sur « Choisir un dossier ». Une fenêtre de l'ordinateur s'ouvre, parfois derrière le navigateur. Si l'écran annonce aussi des enregistrements du projet pas encore analysés, un clic sur « Les analyser » suffit.

![L'onglet Analyser](guide-naturalistes/08-analyser.png)

Pour vous entraîner, choisissez le dossier `Sons à analyser`, puis `Exemple grenouille`. Il se trouve dans votre dossier personnel, dans `.kit`, puis `demonstration`.

![Ce que l'application a trouvé dans le dossier](guide-naturalistes/09-verifier.png)

L'application compte les enregistrements à analyser, ceux qu'elle connaît déjà et ceux qu'elle ne peut pas lire. Vérifiez surtout « Où ont-ils été enregistrés ? » : le lieu et l'enregistreur sont devinés d'après les noms des dossiers et des fichiers. Corrigez-les si besoin, puis cliquez sur « Lancer l'analyse ».

![L'analyse en cours](guide-naturalistes/10-en-cours.png)

**Pendant le calcul, laissez l'ordinateur allumé, branché au secteur et clapet ouvert.** Une longue campagne peut demander plusieurs heures ; le mieux est de la lancer le soir. Vous pouvez fermer la page du navigateur, le calcul continue.

**Pour arrêter**, cliquez sur « Arrêter », puis confirmez. Ce qui est fait est gardé, sauf les tout derniers enregistrements, qui seront refaits. **Pour continuer**, revenez dans l'onglet « Analyser » et cliquez sur « Reprendre ». Faites de même si l'ordinateur s'est éteint : l'analyse ne repart pas de zéro.

![Le résultat de l'analyse](guide-naturalistes/11-resultat.png)

Un fichier illisible est souvent un enregistrement coupé quand la pile s'est vidée : les autres sont analysés quand même. Cliquez sur « Voir sur la carte » pour retrouver les points de ce dossier.

![Le point d'un lieu nouveau, ouvert à côté de la carte des autres points](guide-naturalistes/12-lieu-nouveau.png)

Si le lieu est nouveau, l'application ne sait pas encore où il se trouve : son point s'ouvre à côté de la carte, et n'y sera dessiné qu'une fois sa position donnée. Tant qu'aucun point du projet n'a de position, une liste des points de ce dossier remplace la carte ; « Tout afficher » ramène les autres. Donner les positions est l'étape suivante.

## 6. Donner les positions GPS

Cliquez sur « Importer les positions », sous la carte (ou au-dessus de la liste, quand aucun des points affichés n'a de position), puis sur « Télécharger la table à remplir ». Le fichier `positions_a_remplir.csv` s'ouvre avec Excel. Il contient déjà une ligne par point : il reste à remplir la latitude et la longitude.

| site | enregistreur | debut | fin | latitude | longitude |
|---|---|---|---|---|---|
| Parcelle A | E01 | | | 2,0100 | -33,0100 |
| Parcelle A | E02 | | | 2°01'48" N | 32°57'36" O |
| Parcelle B | E04 | 20/01/2026 | 26/01/2026 | 2,1100 | -32,8500 |
| Parcelle B | E04 | 12/05/2026 | 17/05/2026 | 2,1100 | -32,8500 |

Les deux premières lignes montrent les deux écritures possibles. À l'ouest de Greenwich, la longitude porte un signe moins ou la lettre O. L'application n'écrit des dates que si un même enregistreur a servi plusieurs fois au même lieu, comme E04 à la Parcelle B : il a alors une ligne par période. Laissez ces dates telles quelles, et donnez une position à chaque ligne, la même s'il a retrouvé sa place. Ne changez pas les noms de la première ligne.

Enregistrez la table, fermez Excel, puis donnez le fichier à l'application avec « Choisir le fichier ».

![La vérification des positions avant de les enregistrer](guide-naturalistes/13-positions.png)

L'application résume la zone et demande si c'est bien là. Si les deux colonnes ont été inversées, activez « Échanger latitude et longitude ». Cliquez enfin sur « Enregistrer les positions ». Pour un seul point, le plus simple est d'ouvrir sa fiche et de cliquer sur « Donner sa position ».

Tant qu'un projet d'exemple garde ses positions d'origine, la carte affiche « Positions inventées : ne pas s'y fier. »

## 7. Exporter vers QGIS et Excel

Au-dessus de la carte, cliquez sur « Exporter ».

![Le menu Exporter](guide-naturalistes/14-exporter.png)

« Pour QGIS » donne un fichier `.gpkg`, à glisser dans la fenêtre de QGIS. « Pour Excel » donne un classeur avec une feuille pour les points, une feuille pour les enregistrements et une feuille qui explique chaque colonne. Le fichier arrive dans votre dossier de téléchargements.

L'export ne contient que les points affichés, et le menu dit combien. Si un nombre suit le mot « Filtrer », comme dans « Filtrer (1) », une partie des points est cachée : ouvrez ce menu et cliquez sur « Tout afficher » pour tout exporter. Un point sans position ne va que dans le fichier Excel, et « Pour QGIS » n'apparaît que si au moins un des points affichés a une position. Avant d'envoyer un export, demandez-vous qui le lira : il contient les positions exactes de vos points.

## 8. Créer un projet pour un autre son

Un projet réunit un ou plusieurs sons cherchés et leurs enregistrements. Cette étape n'est pas proposée dans les exemples : ouvrez l'application avec `Ouvrir.cmd`. Cliquez ensuite sur « Nouveau projet », sur la page d'accueil ou dans le menu en haut à droite.

![La création d'un projet](guide-naturalistes/15-nouveau-projet.png)

Donnez un nom au projet et décrivez le son cherché en quelques mots. « Préciser la hauteur du son » est facultatif ; dans le doute, laissez tel quel. « Chercher un autre son » en ajoute un, jusqu'à 6. Pour un premier projet, gardez un seul son : c'est plus simple. Vérifiez l'heure du lieu, car elle ne se change plus une fois des enregistrements ajoutés. Cliquez sur « Créer le projet ».

Un projet neuf n'a pas encore de modèle : c'est vous qui allez lui apprendre le son, en cinq temps.

1. Ajoutez un dossier d'enregistrements, comme à l'étape 5. Le bouton s'appelle ici « Préparer les sons ».
2. Cliquez sur « Écouter quelques enregistrements » et répondez, comme à l'étape 4. Sans modèle, l'application ne propose pas de zone verte : après « Entendu », **cliquez sur l'image là où vous entendez le son**.
3. Continuez jusqu'à avoir entendu le son dans une dizaine d'enregistrements, à deux endroits au moins. Entre 5 et 30, le modèle aide seulement à trier ; à partir de 30, sur 5 points d'écoute au moins, on peut le juger. Il faut aussi des enregistrements écoutés en entier où il n'est pas : le modèle apprend par comparaison.
4. Dans l'onglet « Modèles », cliquez sur « Entraîner le modèle » et attendez la fin du calcul.
5. **Cliquez sur « Mettre en service »**, à côté du nouveau modèle. Sans ce clic, il ne sert à rien : la carte dit « Modèle 1 est prêt, mais pas encore en service. » et les points que personne n'a confirmés à l'oreille restent des carrés gris. Le modèle lit alors les sons déjà préparés. Quand il a fini, revenez à l'onglet « Carte » : les points préparés y ont pris un autre signe. Si le modèle a signalé des sons, « Écouter les détections » vous y mène.

Ce premier modèle est fragile, mais il vous aide à choisir quoi écouter ensuite.

Si le son est rare, commencez par des enregistrements où vous savez qu'il se trouve.

**Si vos enregistrements durent plus de cinq minutes**, l'application les joue par morceaux de cinq minutes, et votre réponse ne vaut que pour le morceau joué. Après « Rien », la suite du même enregistrement arrive d'elle-même, jusqu'au dernier morceau : c'est ainsi qu'il est écouté en entier. « Autre enregistrement » permet de le laisser ; il reviendra en premier la prochaine fois. Si vous le pouvez, réglez plutôt vos enregistreurs pour qu'ils fassent des fichiers de cinq minutes au plus.

**Si le projet cherche plusieurs sons**, l'écran d'écoute demande « Qu'entendez-vous ? » et montre une ligne par son. Répondez sur chaque ligne, puis cliquez sur « Enregistrer » : tant qu'il manque une réponse, rien n'est gardé. L'application demande ensuite le moment de chaque son entendu, l'un après l'autre. Si vous n'avez entendu aucun des sons, un seul clic sur « Rien de tout cela » suffit. Chaque son a son propre modèle : choisissez le son en haut de l'onglet « Modèles », et refaites les étapes 3 à 5 pour chacun.

## 9. Améliorer un modèle et le comparer

![L'onglet Modèles](guide-naturalistes/16-modeles.png)

Deux nombres disent ce que vaut le modèle. Le premier compte, sur 100 enregistrements où le son est présent, ceux que le modèle signale : plus il est grand, mieux c'est. Le second compte, sur 100 enregistrements sans ce son, ceux qu'il signale à tort : plus il est petit, mieux c'est. Entre parenthèses, l'application donne la marge d'incertitude. Quand la mesure est dite fragile, c'est que ces nombres reposent sur trop peu d'écoutes, moins de 30 enregistrements avec le son ou moins de 10 endroits. Un modèle entraîné en dehors de l'application compte en passages de quelques secondes et non en enregistrements : ses nombres ne se comparent pas à ceux des autres. Un long enregistrement contient beaucoup de passages, et un seul signalé à tort suffit à le signaler : la part d'enregistrements que vous aurez à écouter pour rien est donc plus grande que le nombre affiché.

**Pour l'améliorer**, suivez le conseil écrit sous « Améliorer le modèle » et cliquez sur le bouton vert. Les écoutes les plus utiles sont celles faites à de nouveaux endroits : dix réponses à dix endroits apprennent plus au modèle que dix réponses au même endroit. Quand tout est déjà écouté en entier, le bouton propose d'analyser un nouveau dossier, sauf s'il reste une réponse « Pas sûr » à réécouter pour confirmer une présence. Il le propose aussi quand aucun enregistrement ne peut être écouté, parce que tous sont réservés à l'évaluation du modèle ou inutilisables. Cliquez ensuite sur « Entraîner un nouveau modèle ». Ce bouton n'apparaît que s'il y a de nouvelles écoutes, car sans elles le nouveau modèle serait le même que l'ancien. L'apprentissage dure quelques minutes, et le modèle en service ne change pas pendant ce temps.

**Pour le comparer**, cliquez sur « Comparer », à côté du nouveau modèle.

![La comparaison de deux modèles](guide-naturalistes/17-comparer.png)

L'image met face à face le modèle en service et un modèle plus ancien ; l'écran est le même pour un nouveau. Lisez d'abord la phrase en gras, et non les nombres : deux modèles peuvent afficher des nombres différents par simple hasard.

- Si l'application écrit que le nouveau modèle est meilleur, cliquez sur « Mettre en service ».
- Si elle écrit qu'il est moins bon, cliquez sur « Garder Modèle 2 », c'est-à-dire l'ancien.
- Si elle cite un défaut puis un avantage, le choix vous revient : préférez-vous manquer moins de sons, ou écouter moins d'erreurs ?
- « Pas de différence démontrée. » : gardez l'ancien, rien ne justifie d'en changer.
- « Trop peu d'emplacements pour les départager. » : gardez l'ancien et écoutez ailleurs. Il faut le son entendu à 6 emplacements, et des enregistrements sans lui à 6 emplacements.
- « Il manque à l'un de ces modèles, ou aux deux, la mesure que l'application fait à l'entraînement » : c'est le cas des modèles entraînés en dehors de l'application, et écouter davantage ne les départagera pas. La personne qui gère le projet peut mettre des enregistrements de côté avant les prochains entraînements ; sinon, comparez entre eux des modèles entraînés dans l'application.

Changer de modèle change les résultats de la carte, mais jamais vos réponses. Vous pouvez revenir au modèle précédent dans « Historique ».

## 10. Quand ça ne marche pas

| Ce que vous lisez | Ce qu'il faut faire |
|---|---|
| « Ce dossier est introuvable. » | Vérifiez que le disque est branché, puis choisissez à nouveau le dossier. |
| « Une partie du modèle n'est pas sur cet ordinateur. » | Demandez à la personne qui gère le projet de l'installer. Vous pouvez consulter et écouter le reste en attendant. |
| « Ce son est introuvable : le disque est peut-être débranché. » | Branchez le disque où sont les sons. Si vous avez déplacé leur dossier, choisissez-le à nouveau dans l'onglet « Analyser ». |
| « Le dossier des sons n'est plus accessible. » | Rebranchez le disque, puis cliquez sur « Reprendre ». |
| « Le disque qui contient ce projet n'est pas branché. » | Branchez-le, puis cliquez sur « Réessayer ». |
| « Ce dossier est sur le réseau. » | Copiez-le sur l'ordinateur ou sur un disque branché, puis choisissez la copie. |
| « Aucun enregistrement dans ce dossier. » | Vérifiez que vous avez choisi le bon dossier, et que les fichiers finissent par `.wav` ou `.flac`. |
| « Le disque est plein. » | Libérez de la place, puis cliquez sur « Reprendre ». |
| « Un calcul est déjà en cours dans ce projet. » | Attendez qu'il finisse. |
| « L'analyse s'est arrêtée sur une erreur. » | Cliquez sur « Reprendre » une fois. Si elle s'arrête encore, transmettez le détail (voir plus bas). |
| « Votre réponse n'a pas pu être enregistrée. » | Attendez un instant, puis répondez à nouveau. |
| « Il manque des colonnes », dans les positions | Remettez les noms de la première ligne : site, enregistreur, latitude, longitude. |
| « La table des positions est ouverte dans un autre programme. » | Fermez Excel, puis enregistrez à nouveau. |
| « Le plan en ligne ne répond pas. » | La carte reste utilisable sans lui. Vérifiez votre connexion à internet. |
| « Aucun modèle n'est en service, et ce qui prépare les sons n'est pas sur cet ordinateur. » | Demandez à la personne qui gère le projet de l'installer. |

**La page ne répond plus, ou ne s'ouvre pas.** Regardez si la fenêtre noire est encore ouverte. Sinon, double-cliquez à nouveau sur `Ouvrir.cmd`. Une analyse interrompue se reprend avec « Reprendre ».

**Des enregistrements sont annoncés sans date, ou datés d'avant 2000.** L'horloge de l'enregistreur n'était sans doute pas réglée. Ils sont analysés, mais n'entrent pas dans les courbes.

**Demander de l'aide.** Sous beaucoup de messages, « Détail à transmettre » cache un texte technique. Ouvrez-le, copiez-le et envoyez-le à la personne qui gère le projet, en disant ce que vous étiez en train de faire. Relisez-le avant l'envoi : il peut contenir des noms de dossiers.
