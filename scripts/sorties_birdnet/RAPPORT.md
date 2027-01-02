# Sorties directes de BirdNET : faut-il les préférer à Perch pour un premier tri ?

Écrit le 1er janvier 2027, en autonomie. « Sortie directe » : le score que le modèle donne déjà à une de ses classes, sans rien apprendre. Sons de jeux publics seulement : aucun ne vient de Guyane, et personne du projet ne les a réécoutés.

## En bref

| cible | premier tri conseillé | pourquoi |
|---|---|---|
| coup de feu | **Perch 2.0, `Gunshot_and_gunfire`** ; BirdNET 3.0.1, `Gun`, comme second avis | AP moyenne de 0,77 et 0,78 sur les mêmes 1 704 fichiers, 0,70 et 0,73 sans le jeu du Vietnam, où la durée des fichiers fausse la comparaison : pas d'écart démontré. Perch est déjà calculé partout ; BirdNET 3.0.1 demande de relire les sons |
| pluie | **Perch 2.0, `Rain`** | AP moyenne de 0,81. Aucune version de BirdNET n'a de classe de pluie, et les classes essayées faute de mieux font moins bien (0,52 à 0,75) |
| kwata (tout atèle) | **Perch 2.0, maximum des six *Ateles***, ou BirdNET 3.0.1, maximum de ses quatre *Ateles* | 0,78 et 0,81 : pas d'écart démontré. Pour *A. paniscus* seul, l'étude du kwata conseille sa propre classe (voir plus bas) |

BirdNET 2.4 n'est à prendre pour aucune cible : il est moins bon que Perch sur les tirs (0,64 contre 0,77), n'a ni pluie ni atèle, et sa licence interdit l'usage commercial.

Ces chiffres classent des fichiers de jeux publics. Ils ne disent pas combien de fausses alarmes on aurait chez nous, et un score haut n'est pas une présence : seule une écoute le dit.

## Ce qui manquait, et ce qui a été calculé

- **Listes de classes.** Celles de Perch 2.0 et de BirdNET 2.4 sont sur le poste. Celle de BirdNET 3.0.1 n'y est pas : seule la liste de sa préversion 3.1 y est, qui n'a pas les mêmes classes. Les rangs utilisés ici viennent des notes de recherche du projet (`Gun` 11709, `Ateles paniscus` 1107) ; ceux des trois autres *Ateles* sont déduits de l'ordre alphabétique. Les résultats vont dans le même sens : `Gun` ressort sur les tirs et pas sur les atèles, les *Ateles* l'inverse.
- **`scripts/etude_kwata/encoder.py`** ne calculait que les quatre *Ateles* de BirdNET 3.0.1, sur six fenêtres par son au plus, et rien pour Gunshot ni Rain.
- **BirdNET 2.4 : fait pour tous les fichiers.** Sa dernière étape est une simple couche linéaire sur l'embedding, et les embeddings sont déjà rangés. La sortie s'en déduit en moins de deux minutes par projet, sans relire un son. Contrôle sur de vrais sons : sur 84 fichiers tirés au hasard des trois projets, l'écart entre la valeur livrée et le modèle entier qui relit le son est de 0,0005 à 0,0009 sur un logit (médiane par projet du plus grand écart de chaque fichier) et de 0,0015 au plus. C'est trop peu pour changer un classement.
- **BirdNET 3.0.1 : fait en partie.** Sa sortie ajoute à une couche linéaire deux blocs qui relisent le son. La partie linéaire est calculée pour tous les fichiers ; la sortie entière l'est pour 1 704 fichiers de Gunshot, 625 de Rain et 17 de Kwata, tirés au hasard jeu par jeu. Pour tous les sons du kwata, la sortie entière existait déjà sur six fenêtres par son.
- **La partie linéaire est un bon raccourci** : elle range les fenêtres presque comme la sortie entière (corrélation des rangs de 0,95 à 0,96), et l'AP moyenne perd 0,03 sur les tirs, 0,01 ou moins sur la pluie.

## Méthode

Le score d'un fichier est le maximum de ses fenêtres (5 s pour Perch, 3 s pour BirdNET). L'AP (précision moyenne) résume le classement : 1 si tous les vrais passent devant. Elle se lit à côté du **hasard**, l'AP des mêmes scores de fenêtres mélangés 200 fois ; ce hasard tient compte du nombre de fenêtres, qu'une simple part de positifs ignore. Entre crochets, l'intervalle à 95 % par 2 000 tirages avec remise des points, jeu par jeu. Les écarts sont calculés sur les mêmes tirages. La moyenne donne le même poids à chaque jeu. Seuls les jeux d'au moins dix fichiers de chaque classe sont notés. Un positif est un fichier dont l'étiquette du jeu public, dernière version et encore valable, dit la cible ; les douteux sont exclus.

**Un « point » n'est pas toujours un point d'écoute**, et cela limite les intervalles :

- Belize : le point est un **jour**, car le jeu ne donne ni site ni enregistreur (474 jours). Deux jours au même endroit y comptent comme indépendants, sans qu'on puisse le vérifier.
- Vietnam : un **enregistrement** ; les 607 bruits ne viennent que de trois.
- Savane : une **séance de tir**, ou une date d'orage. Il n'y a que **deux séances de tir** et trois dates d'orage. D'après les secondes inscrites dans les noms de fichiers, les trois armes ont été tirées pendant le même enregistrement, pris à 10 et 50 m à la fois (139 extraits, dont 29 parmi les 1 704 fichiers relus plus bas), puis pendant un autre, pris à 150 et 350 m (61 extraits, dont 11 relus) : le décalage entre les deux distances est le même pour les trois armes, environ 240 s dans le premier cas et 125 s dans le second (`documentation/tirs-pluie-kwata/jeux-importes.md`). Personne n'a réécouté pour le confirmer. **Avec deux points de tir, l'intervalle de la savane seule ne vaut plus rien** : aucun n'est donné ici, et ceux des moyennes, qui comptent ce jeu, en sont plus fragiles.
- Albufera : un seul enregistreur. On tire des fichiers, l'intervalle est donc trop étroit.

Les classes comparées ont été choisies avant de lire les résultats. Rien n'est appris, donc il n'y a pas de validation croisée ici. Aucune correction n'est faite pour le nombre de comparaisons. Trois choses ont été ajoutées après une première lecture : les séances de la savane (six d'abord, ramenées à deux sur relecture : les bornes publiées bougent de 0,01 au plus, aucune conclusion ne change), les deux lectures sans l'effet de la durée au Vietnam, et le tableau de toutes les classes (`toutes_classes.csv`).

## Coups de feu

Tous les fichiers (11 452, dont 1 088 avec un tir, 539 points) :

| AP (hasard) | Albufera | Belize | savane | Vietnam | moyenne |
|---|---|---|---|---|---|
| fichiers (positifs) | 226 (55) | 8 216 (746) | 2 316 (200) | 694 (87) | |
| Perch 2.0, `Gunshot_and_gunfire` | 0,55 (0,26) | 0,62 (0,09) | 0,91 (0,09) | 1,00 (0,14) | **0,77** [0,72 ; 0,82] |
| Perch 2.0, le plus haut de tir et `Explosion` | 0,58 (0,26) | 0,64 (0,09) | 0,84 (0,09) | 0,99 (0,14) | 0,76 [0,71 ; 0,81] |
| BirdNET 2.4, `Gun` | 0,39 (0,26) | 0,28 (0,09) | 0,93 (0,09) | 0,94 (0,21) | 0,64 [0,58 ; 0,70] |
| BirdNET 3.0.1, `Gun`, partie linéaire | 0,44 (0,26) | 0,73 (0,09) | 0,93 (0,09) | 0,88 (0,22) | 0,74 [0,70 ; 0,80] |

Les 1 704 fichiers relus (205 avec un tir) :

| AP (hasard) | Albufera | Belize | savane | Vietnam | moyenne |
|---|---|---|---|---|---|
| fichiers (positifs) | 226 (55) | 493 (48) | 493 (40) | 492 (62) | |
| Perch 2.0, `Gunshot_and_gunfire` | 0,55 (0,26) | 0,63 (0,11) | 0,91 (0,09) | 1,00 (0,14) | 0,77 [0,71 ; 0,83] |
| BirdNET 3.0.1, `Gun`, sortie entière | 0,51 (0,26) | 0,78 (0,11) | 0,88 (0,09) | 0,93 (0,22) | 0,78 [0,74 ; 0,83] |

**Au Vietnam, la durée fausse la comparaison.** Tous les bruits y durent 3,00 s et tous les tirs de 3,36 à 6,85 s : la durée seule, sans écouter, donne une AP de 1,00. BirdNET voit donc une fenêtre pour un bruit et 2,2 en moyenne pour un tir, et le maximum avantage les tirs ; Perch n'en voit presque toujours qu'une. Dans les trois autres jeux, tirs et bruits ont le même nombre de fenêtres. Voici les mêmes moyennes sans cet avantage, sur les 1 704 fichiers relus :

| AP | Vietnam | moyenne des quatre jeux | moyenne sans le Vietnam |
|---|---|---|---|
| Perch 2.0, `Gunshot_and_gunfire` | 1,00 | 0,77 [0,71 ; 0,83] | 0,70 [0,62 ; 0,77] |
| BirdNET 3.0.1, `Gun`, toutes les fenêtres | 0,93 | 0,78 [0,74 ; 0,83] | 0,73 [0,67 ; 0,80] |
| BirdNET 3.0.1, `Gun`, une seule fenêtre au Vietnam (0 à 3 s) | 0,88 | 0,76 [0,72 ; 0,82] | sans objet |

- **L'écart moyen entre les deux reste non démontré dans les trois lectures** (BirdNET 3.0.1 moins Perch) : 0,00 [−0,04 ; 0,07] avec toutes les fenêtres, −0,01 [−0,06 ; 0,06] avec une seule fenêtre au Vietnam, +0,03 [−0,04 ; 0,11] sans le Vietnam.
- **Au Vietnam, BirdNET 3.0.1 est moins bon** : −0,07 [−0,12 ; −0,003] avec toutes les fenêtres, −0,12 [−0,18 ; −0,01] avec une seule. Pour la seule partie linéaire, sur les 694 fichiers : −0,12 [−0,19 ; −0,002] et −0,17 [−0,25 ; −0,01]. La borne haute est chaque fois tout près de zéro. Et Perch peut profiter de la durée lui aussi : sa fenêtre de 5 s contient 2 s de silence ajouté pour un bruit, moins pour un tir. Cet effet n'est pas mesuré ; la moyenne sans le Vietnam est donc la plus sûre. La recette d'import recoupe désormais ces clips à 3 s (`documentation/tirs-pluie-kwata/jeux-importes.md`) : ce jeu sera à remesurer une fois importé de nouveau.
- **Au Belize, BirdNET 3.0.1 est meilleur** : +0,15 [0,04 ; 0,32] sur les fichiers relus, +0,11 [0,06 ; 0,22] pour la seule partie linéaire sur les 8 216. C'est le seul de ces jeux enregistré en forêt tropicale d'Amérique, et le plus grand : une raison de garder BirdNET 3.0.1 en second avis. Mais une partie des scores y vient d'un raccourci propre au jeu (`scripts/signal_tirs/RAPPORT.md`) ; son effet sur BirdNET n'a pas été mesuré.
- BirdNET 2.4 reste derrière Perch sans le Vietnam : 0,53 contre 0,70 sur les 10 758 autres fichiers, écart −0,16 [−0,21 ; −0,11].
- Dans les 10 % de fichiers les mieux notés, 74 % contiennent un tir avec Perch et 64 % avec BirdNET 2.4 (moyenne des jeux).

## Pluie

6 845 fichiers notés, dont 4 074 avec de la pluie, 111 points.

| AP (hasard) | BE-Ambient | EDANSA | ESC-50 | hardRain Brésil | hardRain Java | moyenne des cinq jeux |
|---|---|---|---|---|---|---|
| fichiers (positifs) | 1 196 (408) | 1 368 (705) | 360 (40) | 1 921 (1 421) | 2 000 (1 500) | |
| Perch 2.0, `Rain` | 0,98 (0,34) | 0,75 (0,52) | 0,34 (0,13) | 1,00 (0,74) | 1,00 (0,75) | **0,81** [0,75 ; 0,86] |
| Perch 2.0, `Rain` moins `Stream` | 0,31 (0,35) | 0,48 (0,52) | 0,12 (0,12) | 0,67 (0,74) | 0,70 (0,75) | 0,46 [0,35 ; 0,51] |
| BirdNET 2.4, `Noise` | 0,52 (0,35) | 0,46 (0,52) | 0,12 (0,12) | 0,89 (0,74) | 0,60 (0,75) | 0,52 [0,41 ; 0,58] |
| BirdNET 2.4, `Environmental` | 0,68 (0,35) | 0,48 (0,52) | 0,14 (0,12) | 0,91 (0,74) | 0,69 (0,75) | 0,58 [0,46 ; 0,64] |
| BirdNET 3.0.1, `Fire`, partie linéaire | 0,85 (0,35) | 0,86 (0,52) | 0,14 (0,12) | 0,90 (0,74) | 0,99 (0,75) | 0,75 [0,66 ; 0,78] |

- Les trois lignes BirdNET sont **exploratoires** : aucune de ces classes ne veut dire « pluie ».
- **`Noise` et `Environmental` ne sont pas de vraies sorties.** L'équipe de BirdNET les décrit comme des classes auxiliaires, utiles à l'entraînement, que le modèle ne prédit jamais (notes du projet, `documentation/biblio/notes/encodeurs/birdnet.md`). Leur score n'est donc pas fait pour être lu. Je les avais choisies pour leur nom, et ce ne sont même pas celles de BirdNET 2.4 qui trient le mieux la pluie : après coup, `Fireworks` (0,66) et `Power tools` (0,63) font mieux, toujours loin des 0,81 de Perch.
- `Fire` (le feu) réagit sans doute au crépitement. Elle dépasse Perch sur EDANSA (+0,10 [0,02 ; 0,24]) mais perd en moyenne (−0,07 [−0,14 ; −0,03]), et ne vaut guère mieux que le hasard sur ESC-50. À ne pas employer comme détecteur de pluie.
- La variante `Rain` moins `Stream` ne fait pas mieux que le hasard. Elle ne sert pas à trier.

## Kwata

Les positifs sont des atèles de toutes espèces, sans les dix extraits d'archive en double. Sortie entière des deux modèles, six fenêtres par son au plus, aux mêmes instants, sons M4A compris :

| AP (hasard) | iNaturalist, terrain | Tierstimmenarchiv, zoos | moyenne |
|---|---|---|---|
| sons (positifs) | 127 (67) | 62 (18) | |
| Perch 2.0, maximum des six *Ateles* | 0,89 (0,54) | 0,68 (0,34) | 0,78 [0,66 ; 0,87] |
| BirdNET 3.0.1, maximum des quatre *Ateles* | 0,96 (0,54) | 0,66 (0,34) | 0,81 [0,70 ; 0,91] |
| Perch 2.0, *A. paniscus* seul | 0,80 (0,54) | 0,38 (0,34) | 0,59 [0,51 ; 0,75] |
| BirdNET 3.0.1, *A. paniscus* seul | 0,70 (0,54) | 0,30 (0,33) | 0,50 [0,43 ; 0,63] |

- Écart moyen de BirdNET 3.0.1 à Perch : +0,03 [−0,05 ; 0,12], non démontré. Sur le terrain seul : +0,07 [0,02 ; 0,15].
- **Ces scores sont optimistes** : les deux modèles ont appris sur iNaturalist et sur les archives de Berlin, sans doute sur ces sons mêmes.
- La cible est ici le genre entier, et 60 des 85 positifs sont des *A. geoffroyi* d'Amérique centrale. Pour *A. paniscus*, seule espèce visée en Guyane, sa propre classe trie mieux que le maximum (0,97 contre 0,90 d'AUC pour Perch, 0,97 pour BirdNET 3.0.1, sur 8 sons seulement : `scripts/etude_kwata/RAPPORT.md`). La file déjà tirée sur cette classe reste donc bien conçue.
- BirdNET 2.4 n'a qu'un primate, *Alouatta pigra* : 0,32 pour un hasard à 0,31.

## Licences

D'après les notes du projet (`documentation/biblio/notes/encodeurs/birdnet.md`, pages lues le 10/12/2026), à relire sur l'original avant toute diffusion.

| modèle | licence des poids | usage |
|---|---|---|
| Perch 2.0 | Apache 2.0 | libre, avec mention de la licence |
| BirdNET 2.4 | CC BY-NC-SA 4.0 (la fiche Zenodo dit CC BY-NC 4.0) | non commercial ; référence de comparaison, pas dans un outil livré |
| BirdNET 3.0.1 | Apache 2.0, avec une politique d'usage que la licence dit non contraignante | libre ; la politique proscrit le braconnage, la localisation d'espèces sensibles pour nuire et la surveillance clandestine de personnes, à avoir en tête pour un détecteur de tirs |

## Limites

- ESC-50 pour Perch, iNaturalist et le Tierstimmenarchiv pour les deux modèles sont des sources d'apprentissage probables. Pour les classes de bruits de BirdNET, l'origine des sons appris n'est pas connue de nous.
- Les sorties entières de BirdNET 3.0.1 portent sur un échantillon : 48 tirs seulement au Belize, 11 pluies à ESC-50.
- En regardant toutes les classes après coup, `Fireworks` trie aussi les tirs. Avec BirdNET 3.0.1, elle fait à peu près comme `Gun` (0,75 contre 0,74 pour la partie linéaire, 0,76 contre 0,78 pour la sortie entière). Avec BirdNET 2.4, elle fait mieux que `Gun` (0,70 contre 0,64), sans rattraper Perch (0,77). Choisie après avoir vu le résultat, elle n'est pas proposée ; elle serait à juger sur un jeu neuf.

## Refaire ou finir

```
uv run --no-sync python scripts/sorties_birdnet/extraire.py tetes
uv run --no-sync python scripts/sorties_birdnet/extraire.py stock
uv run --no-sync python scripts/sorties_birdnet/extraire.py audio --projet Gunshot --minutes 90
uv run --no-sync python scripts/sorties_birdnet/comparer.py
```

La troisième ligne finit la sortie entière de BirdNET 3.0.1 et reprend où elle s'est arrêtée. Aux vitesses mesurées sur une machine très chargée, il reste environ 60 min pour Gunshot (17 501 fenêtres à 4,9 par seconde), 65 min pour Rain (47 772 à 12,3) et 10 min pour Kwata (13 946 à 23,9). Cela resserrerait surtout l'intervalle du Belize ; pour la pluie, rien à en attendre. `comparer.py` lit aussi les données extraites par `scripts/banc_projets/` et `scripts/etude_kwata/`, et ses tableaux vont dans `rapports/swarm-janvier/sorties-birdnet/`.
