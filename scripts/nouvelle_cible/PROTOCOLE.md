# Chercher un son nouveau à partir de quelques exemples : protocole

Écrit le 1er janvier 2027 à 15 h 30, avant le premier score de cette étude. Tout changement fait après se note à la fin, avec sa raison.

## La question

Un collègue veut trouver une espèce ou un bruit nouveau. Il a de 1 à 30 exemples et un grand nombre d'enregistrements jamais écoutés. Le programme classe les enregistrements et lui en propose 50. Combien contiennent le son cherché ? Nous rejouons cette histoire sur les coups de feu, la pluie et les singes-araignées (genre *Ateles*), où les réponses sont connues.

## Ce qui était déjà connu

- `scripts/temoin_templates/RAPPORT.md` (même jour) : sur les tirs et les atèles, jeu tenu à l'écart, Perch 2.0 sans exemple fait 0,77 et 0,78 de précision moyenne (AP) ; la ressemblance avec huit exemples fait 0,58 et 0,59. Nous nous attendons donc à ce que la sortie de Perch batte les exemples quand la classe existe.
- `documentation/biblio/veille-janvier-2027-autres-cibles.md` : un seul exemple suffit souvent à trouver une espèce (Allen-Ankins et al. 2025) ; une tête demande environ 30 bons exemples et des centaines de fonds (Nguyen Chi et al. 2025).
- Les effectifs des jeux ont été comptés avant d'écrire ces lignes. Aucun score n'a été calculé.

Ce qui est nouveau ici : le nombre de sons trouvés en 50 écoutes (ce que vit le collègue), la pluie, des fonds tirés au hasard sans étiquette, la variété de la file, et un second tour d'écoute.

## Les données

Embeddings de Perch 2.0 (fenêtres de 5 s) déjà extraits par `scripts/banc_projets/`. Un fichier est positif ou négatif en entier, d'après son auteur ; les fichiers douteux sont écartés, corrections du 1er janvier comprises (`scripts/tirs_pluie_kwata/corriger_bases.py`). Personne du projet n'a réécouté ces sons. Pour le kwata, on prend les sons de `scripts/etude_kwata/`, M4A décodés compris, sans les doublons d'archive, et six fenêtres au plus par fichier, réparties régulièrement, pour qu'un long fichier n'ait pas plus de chances.

| Projet | Jeux où l'on cherche | D'où viennent les exemples |
|---|---|---|
| Gunshot | albufera, belize, savane, vietnam | les trois autres |
| Rain | beambient, edansa, esc50, hardrain-bresil, hardrain-java | les autres publications (les deux hardrain n'en font qu'une) |
| Kwata | iNaturalist, zoos (Tierstimmenarchiv) | l'autre |

**Un exemple** est un fichier positif d'un autre jeu. À chaque tirage, une publication est tirée au hasard, puis un jeu de cette publication, puis 30 fichiers positifs au hasard : les 1, 3, 5, 10 et 30 premiers servent. Les exemples d'un collègue viennent souvent d'une seule source : c'est le cas imité. Les zoos n'ont que 18 positifs : « 30 » n'est pas mesuré quand ils donnent les exemples.

## Trois situations

1. **Tel quel** : le jeu entier. La part de positifs va de 9 % à 75 % : le hasard trouve déjà beaucoup.
2. **Cas rare (principale)** : tous les négatifs, et juste assez de positifs, tirés au hasard à chaque tirage, pour faire 5 % des fichiers. Le hasard trouve alors 2,5 sons sur 50 dans chaque jeu. Kwata n'y est pas : il reste 3 ou 4 positifs.
3. **Cas très rare** : pareil à 1 %, dans belize et savane seulement (les autres n'ont plus dix positifs).

## Les façons de classer

Les vecteurs sont ramenés à la longueur 1. Le score d'un fichier est le plus haut de ses fenêtres. Une seule fenêtre est proposée par fichier.

- **proche** : ressemblance (cosinus) avec l'exemple le plus proche ; c'est `positive_mining` du kit, sans négatif.
- **tour** : chaque exemple propose son voisin le plus proche, puis chacun son deuxième, etc. ; un fichier proposé par deux exemples ne compte qu'une fois. Aucun exemple ne peut remplir la file à lui seul.
- **moyenne** : ressemblance avec la moyenne des exemples.
- **proche centré, tour centré, moyenne centrée** : les mêmes, après avoir retiré à tous les vecteurs la moyenne du corpus où l'on cherche. Cela retire ce que tous les sons du lieu ont en commun (micro, fond). Il ne faut aucune étiquette.
- **logistique** : les exemples contre 500 fenêtres du corpus tirées au hasard et supposées négatives, classes équilibrées, C = 1 imposé (trop peu d'exemples pour le choisir). Les fonds contiennent parfois le son cherché, comme en vrai. Les fichiers sont coupés en deux moitiés au hasard : chaque moitié est notée par le modèle dont les fonds viennent de l'autre, sinon une fenêtre prise comme fond serait notée par un modèle qui a appris à la refuser. Si une moitié a moins de 500 fenêtres, elle les donne toutes.

Comparées à :

- **hasard** : des scores tirés au hasard pour chaque fenêtre, mêmes fichiers, même maximum ;
- **Perch sans exemple** : la sortie de la classe (« Gunshot_and_gunfire », « Rain », le plus haut des six *Ateles*), la référence de `scripts/banc_projets/PROTOCOLE.md`.

## La mesure

Le nombre de fichiers positifs parmi les 50 premiers, et parmi les 10 premiers. 100 tirages des exemples (et des positifs gardés). On donne la moyenne et l'étendue de huit tirages sur dix (centiles 10 et 90) : c'est ce qu'un collègue peut attendre selon les exemples qu'il a. Cette étendue ne dit rien d'un jeu nouveau. Pour cela, on donne le pire et le meilleur jeu, et pour les écarts entre méthodes un intervalle de Student à 95 % sur les publications (4 pour Gunshot, 4 pour Rain, soit 8 ; les deux hardrain sont moyennés avant). Huit est peu, et les publications ne sont pas un échantillon au hasard : l'intervalle est indicatif. Kwata est décrit seul, sur les 10 premiers : il n'a que deux jeux, et 50 fichiers sur 62 ne mesurent rien.

## Les décisions, fixées d'avance

1. **Méthode par défaut du programme** : celle qui a la plus haute moyenne de positifs sur 50, cas rare, moyenne des huit publications de Gunshot et Rain puis de k = 3, 5 et 10. Si une méthode plus simple est à moins d'un positif de la meilleure, elle est préférée (ordre de simplicité : proche, tour, moyenne, les mêmes centrées, logistique).
2. **Exemples ou sortie de Perch** : Perch est conseillé quand la classe existe s'il est devant la méthode par défaut à k = 10 et que l'intervalle de l'écart ne contient pas zéro ; sinon les deux sont conseillés ensemble.
3. **Variété** : la file limite les extraits d'un même point d'écoute à max(2, 2 × 50 / nombre de points), puis complète sans limite. Jugée à k = 5, cas rare, dans belize, edansa et beambient : les seuls jeux où les mêmes points ont des positifs et des négatifs. Ailleurs, le point trahit la réponse. Gardée si elle perd moins de 10 % des positifs et gagne des points d'écoute avec positif.
4. **Second tour** : à k = 5, cas rare, jeux d'au moins 500 fichiers. Les 50 premiers sont écoutés (leur réponse est connue), puis 50 autres sont choisis de quatre façons : la suite de la première file ; la même méthode avec les exemples trouvés en plus ; la ressemblance aux positifs moins celle aux négatifs (`positive_mining` du kit) ; la logistique avec positifs trouvés, négatifs écoutés et fonds au hasard. Conseil : la façon qui trouve le plus en moyenne.

Mesures qui décrivent, sans décider : les exemples pris dans le jeu même (k = 5, leurs points d'écoute retirés du corpus : belize, savane, edansa, beambient, vietnam) ; BirdNET 2.4 et 3.0.1 à la place de Perch.

## Limites connues d'avance

- Aucun son de nos sites, aucune grenouille. Un cri court, faible ou noyé dans un chœur peut se comporter tout autrement.
- Dans vietnam, tous les bruits durent 3,0 s et les tirs davantage ; les bandes de fréquences diffèrent parfois entre classes. Ces défauts aident toutes les méthodes.
- Perch a appris sur les sources d'esc50 et des deux jeux de kwata : sa sortie et ses embeddings y sont optimistes.
- Un exemple public long contient des silences : pour le kwata, une fenêtre d'exemple peut ne pas contenir le cri. Un collègue découperait autour du cri.
- 5 % est encore fréquent : une espèce rare occupe parfois moins d'un enregistrement sur mille.

## Changements

- 01/01/2027, avant d'avoir regardé un seul résultat : 100 tirages au lieu de 200, parce qu'un tirage prend environ deux secondes sur la machine partagée.
- Même moment : pas de logistique avec les deux BirdNET, pour la même raison. Ces encodeurs ne servent qu'à décrire.
- 01/01/2027, **après** les résultats du premier tour : la limite par point d'écoute prévue (décision 3) fait perdre près de la moitié des sons, elle est refusée. Un essai ajouté mesure des limites plus larges (2, 5, 10, 15 et 25 extraits sur 50 par point d'écoute), sur les mêmes jeux et les mêmes tirages. La plus petite qui perd moins de 10 % des sons et gagne des points d'écoute est gardée. Comme elle est choisie et mesurée sur les mêmes données, la perte annoncée est un peu optimiste.
- Même jour, **après** les résultats du premier et du second tour, avant le premier score de cet essai : le jeu d'où viennent les exemples change bien plus le résultat que leur nombre (dans belize, 0 son avec des exemples d'albufera, 33 avec ceux de savane, 5 exemples à chaque fois). Essai ajouté, qui décrit sans décider de la méthode : six exemples d'une seule publication, tirée au hasard, contre six exemples de trois publications, deux de chacune. Cas rare, 100 tirages, les mêmes fichiers cherchés des deux côtés, méthodes proche, tour, moyenne. On regarde la moyenne, et la part des tirages presque ratés (deux sons ou moins sur 50, ce que fait le hasard).
- Même jour, **après** une relecture qui a vu que l'essai précédent compare des publications (autres pays, autres matériels, autres auteurs) et non des endroits d'une même collecte, alors que la page conseillait de varier les endroits. Essai ajouté, écrit avant de le lancer, mais en sachant que la relecture avait trouvé un écart moyen nul sur 40 tirages : six exemples d'un seul point, contre deux de chacun de trois points du même jeu donneur. Les points des deux côtés sont tirés parmi ceux d'au moins six positifs ; un jeu qui en a moins de trois ne donne pas d'exemples ici (albufera, vietnam). Méthode moyenne, cas rare, 100 tirages par couple (jeu donneur, jeu où l'on cherche), toujours entre publications différentes. Un « point » est un vrai lieu ou un enregistreur dans savane, beambient, edansa et les deux hardrain ; c'est une date dans belize et un pli de découpage dans esc50, donnés à part. Règle : la page ne conseille de varier les seuls points d'écoute que si l'écart dépasse un son et que son intervalle (Student, une valeur par publication donneuse) ne contient pas zéro.
- 02/01/2027, **tous les résultats étant connus** : la savane est retirée des jeux donneurs de l'essai « un point ou trois ». Ses « points » sont des morceaux de deux séances de tir, pas des lieux. L'écart passe de 0,7 à 0,6 son pour tous les donneurs (5 publications) et de 0,6 à 0,5 pour les vrais lieux (3 publications) ; zéro est maintenant dans les deux intervalles. La règle écrite plus haut, un écart de plus d'un son, n'était déjà pas remplie : le conseil ne change pas.
