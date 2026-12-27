# Application pour les naturalistes : cahier des charges

Écrit le 26/12/2026 d'après la demande de Léonard. Statut : prototype Streamlit en construction (`kit/naturaliste/`). Il se place à côté de l'application actuelle (`kit/application/`), qui reste l'outil de travail de Léonard.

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
