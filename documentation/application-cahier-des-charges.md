# Application pour les naturalistes : cahier des charges

Écrit le 26/12/2026 d'après la demande de Léonard. Statut au 28/12/2026 : le prototype est fait (`kit/naturaliste/`), et aucun naturaliste ne l'a encore essayé. Il se place à côté de l'application actuelle (`kit/application/`), qui reste l'outil de travail de Léonard.

Pour s'en servir : [guide-naturalistes.md](guide-naturalistes.md). Pour fabriquer un dossier qui s'ouvre sans installation : [scripts/paquet_naturalistes/README.md](../scripts/paquet_naturalistes/README.md) ; ce dossier n'est distribué à personne, il attend l'accord de Léonard. Pour le code : [kit/naturaliste/FONCTIONS.md](../kit/naturaliste/FONCTIONS.md).

Les parties qui suivent sont la demande du 26/12/2026, laissée telle quelle. La dernière, « Ce qui existe au 28/12/2026 », dit en quoi le prototype s'en écarte.

## À qui et pour quoi

Des naturalistes de l'ONF, peu à l'aise avec l'informatique, parfois sans ordinateur personnel. La question à laquelle l'application répond en premier : **a-t-on entendu l'espèce à ce point d'écoute ?** Elle sert à plusieurs projets : une grenouille, un oiseau, des coups de feu, la pluie. Aucun nom d'espèce, de site ou de bande de fréquence n'est écrit dans le code : tout vient du projet ouvert.

## Principes

1. Trois onglets, pas plus : **Carte**, **Analyser**, **Modèles**. Le projet ouvert se choisit en haut.
2. Sobre et clair, dans l'esprit d'Apple : beaucoup de blanc, une seule couleur d'accent, une action principale par écran, réglages rares repliés. Pas d'illustration, de dégradé décoratif, d'émoji ni de texte de remplissage. Pas l'habillage du poste d'annotation.
3. Aucun mot technique à l'écran principal : ni « embedding », ni « tête », ni « logit », ni « fold ». « Modèle » et « score » sont expliqués une fois, en une phrase.
4. Toujours une issue : un message d'erreur dit ce qui s'est passé et quoi faire.
5. Rien n'est perdu : une écoute enregistrée n'est jamais effacée, elle peut être corrigée.

## Onglet Carte

- Les points d'écoute sur une carte. État de chaque point : présence confirmée à l'oreille (vert foncé) ; détection probable, pas encore écoutée (vert clair) ; puis un dégradé selon le score ; pas encore analysé (gris). L'état est aussi écrit et porté par la forme, pour les daltoniens.
- Une absence ne s'affirme pas : l'application écrit « non détectée, après N enregistrements analysés et M écoutés ».
- La couleur porte sur les points. Elle ne s'étale pas entre deux micros : rien n'y a été mesuré.
- Un point d'écoute est un emplacement pendant une période, pas un numéro d'enregistreur : le même enregistreur sert à plusieurs endroits.
- Clic sur un point : sa fiche (enregistrements, période, protocole déduit des fichiers, écoutes et positifs, score moyen et maximal, courbe selon l'heure et selon la saison, avec l'effort d'écoute affiché) et l'écoute des enregistrements.
- Écoute guidée, par objectif : « Confirmer la présence » (meilleurs scores), « Aider le modèle » (scores proches du seuil), « Vérifier au hasard » (tirage au hasard, seul objectif qui permette d'estimer ce que le modèle rate).
- Autres vues des mêmes données : liste triable, arborescence site puis point puis enregistrement, tableau croisé.
- Export pour QGIS (GeoPackage ou GeoJSON) et pour Excel.
- Positions : import d'une table simple. En attendant les vraies positions GPS, des positions inventées, marquées comme telles à l'écran et dans tout export.

## Onglet Analyser

- Un bouton « Choisir un dossier » ouvre l'explorateur du système (Windows, Mac). Les sous-dossiers sont parcourus.
- Avant de lancer : nombre d'enregistrements trouvés, nouveaux, déjà analysés, illisibles, et durée estimée. Rien n'est analysé deux fois par le même modèle.
- Pendant : barre d'avancement, temps restant, consigne (laisser l'ordinateur allumé, branché, capot ouvert), veille empêchée, bouton d'arrêt. Une interruption ne perd pas ce qui est fait.
- Après : un résumé en une phrase et un bouton vers la carte.

## Onglet Modèles

- Le modèle en service, et les autres en fiches : nom modifiable, date, qualité mesurée et son incertitude, points forts, points faibles, conditions de la mesure.
- Historique, choix du modèle en service, retour en arrière.
- « Améliorer le modèle » : où en sont les écoutes, ce qui aiderait le plus, réentraînement, comparaison avec l'ancien avant tout remplacement.

## Hors du prototype

Installeur Windows et Mac sans ligne de commande, plusieurs utilisateurs en même temps sur la même base, vraies positions GPS.

## Ce qui existe au 28/12/2026

Cette partie a été écrite en relisant le code et les décisions du projet, pas en refaisant un essai. Les trois onglets demandés existent. Ce qui n'est pas cité ci-dessous n'a pas montré d'écart à cette relecture.

### Ce qui diffère de la demande

| Demandé | Ce que fait le prototype | Pourquoi |
|---|---|---|
| Trois états, puis un dégradé selon le score | « Détection probable » est réservée aux points qui ont plus de détections que les erreurs habituelles du modèle n'en expliquent. Les autres points signalés sont « À vérifier à l'oreille ». S'ajoutent « Détections écartées » (démenties à l'écoute) et « Réservé à l'évaluation du modèle ». Le dégradé, en beige, ne porte que sur les points sans détection | Un modèle qui se trompe 2 fois sur 100 signale souvent quelque chose sur un point qui a des centaines d'enregistrements, même sans le son : environ deux fois sur trois pour 300 enregistrements, avec la loi décrite sous ce tableau |
| Écrire « non détectée, après N enregistrements analysés et M écoutés » | « Aucune détection après N enregistrements analysés et M écoutés » | La phrase ne s'accorde plus avec ce qui est cherché : une espèce, des coups de feu, la pluie |
| Un point est un emplacement pendant une période | Sans dates écrites, la période est coupée après plus de 14 jours sans enregistrement, ou après un jour si l'enregistreur a servi ailleurs entre-temps | Les fichiers ne disent pas quand l'enregistreur a été déplacé. Les 14 jours sont une convention |
| Écoute guidée par trois objectifs | Les trois existent. « Confirmer la présence » s'appelle à l'écran « Écouter les détections ». S'ajoutent les mieux notés sans détection, les écoutes incertaines, les passages confirmés et, sans modèle, des enregistrements tirés au sort | Un point sans détection, ou un projet sans modèle, n'avait rien à faire écouter |
| Export GeoPackage ou GeoJSON, et Excel | Les trois. Un point sans position ne va que dans le fichier Excel | |
| Hors du prototype : un installeur | Il n'y a pas d'installeur, mais un outil fabrique un dossier Windows à copier, qui s'ouvre d'un double-clic. Rien n'est prévu pour Mac | Un dossier à copier ne demande pas de droits d'administrateur |

La règle de « Détection probable » compare le nombre de détections au 97,5e centile d'une loi bêta-binomiale, c'est-à-dire au nombre de fausses alertes qu'un point sans le son ne dépasserait qu'environ 2,5 fois sur 100. Elle suppose que les enregistrements d'un même point se ressemblent un peu (corrélation de 0,05) : cette valeur est une convention, elle n'a pas été mesurée. Le « deux fois sur trois » du tableau en dépend : la même loi donne 61 % des points pour 200 enregistrements et 72 % pour 500, et si les enregistrements étaient indépendants (loi binomiale), ce serait presque toujours (98 % dès 200).

### Ce qui a été ajouté

- Créer un projet dans l'application, jusqu'à six sons cherchés, et entraîner son premier modèle.
- Des projets d'exemple inventés, pour s'entraîner sans risque.
- La garde du jeu d'évaluation : les enregistrements réservés à l'évaluation, quand le projet en a, n'ont ni score ni écoute à l'écran. Un projet créé dans l'application n'en a pas : ses modèles y sont jugés sur les écoutes qui ont servi à les entraîner, chacun à des emplacements qu'il n'avait pas appris, et ces enregistrements montrent leur score et s'écoutent. L'écran dit alors que des enregistrements réservés donneraient une mesure plus sûre. Un projet d'étude qui déclare un tel jeu s'ouvre en lecture seule.
- Un plan en ligne de l'IGN, à choisir à chaque ouverture. Le fond par défaut n'utilise pas internet.

### Ce qui manque

- **Un essai par un naturaliste**, et un essai sur un vrai projet de terrain : tout a été vérifié sur des projets inventés et des sons fabriqués, sur un seul ordinateur.
- **Mac** : les lanceurs existent et n'ont jamais été essayés.
- **Excel et QGIS** : les fichiers exportés n'ont pas été ouverts dans ces logiciels.
- **Les vraies positions GPS** : l'import est prêt, les positions ne sont pas là.
- **Plusieurs personnes en même temps** sur la même base : pas fait, comme prévu.
- **Le dossier sans installation** : avant de le donner, il faut un essai sur un poste de l'ONF, l'accord du service informatique, la lecture des licences et l'accord de Léonard.
