# Banc encodeurs × têtes de Gunshot, Rain et Kwata : rapport

Ce rapport dit quelle façon de reconnaître un coup de feu, la pluie ou un singe-araignée (kwata, genre *Ateles*) marche le mieux sur des sons publics, dans un jeu que le modèle n'a pas appris. Le protocole a été écrit avant les résultats (`PROTOCOLE.md`) ; sa note du 2 janvier 2027 dit ce qui a été corrigé. Les parties « calculé » sont refaites par une commande ; le reste est écrit à la main et porte sa date.

Trois mots reviennent. Un **encodeur** est le réseau déjà appris qui transforme un son en une liste de nombres (BirdNET 2.4, Perch 2.0, BirdNET 3.0.1). Une **tête** est le petit modèle appris sur ces nombres pour répondre « cible » ou non. L'**AP** (précision moyenne) résume un classement : 1 si tous les sons avec la cible passent devant les autres, et à peu près la part de positifs si l'ordre est tiré au hasard.

**Aucun de ces sons ne vient de nos sites.** Le rapport ne dit donc rien de la présence du kwata, de la pluie ou de tirs en Guyane, ni de ce que vaudrait un détecteur sur nos enregistreurs.

## Refaire les tableaux

Une commande par projet, que le calcul soit fini ou non :

```
uv run --no-sync python scripts/banc_projets/analyser_projets.py --projet Gunshot --publier
uv run --no-sync python scripts/banc_projets/analyser_projets.py --projet Rain --publier
uv run --no-sync python scripts/banc_projets/analyser_projets.py --projet Kwata --publier
```

Chacune réécrit `resultats/<Projet>/` et la partie calculée du projet ci-dessous, et nomme ce qui manque. Sans `--publier`, rien de versionné n'est touché. Le premier passage est long (≈ 13 s par combinaison pour Gunshot, mesuré sur une machine chargée, soit ≈ 40 min) ; les suivants ne refont que les combinaisons nouvelles.

## Kwata

### Ce qu'il faut retenir (écrit le 2 janvier 2027, 179 têtes et combinaisons finies sur 183)

Effectif : 117 fichiers de deux jeux publics, iNaturalist (terrain, 55 fichiers dont 21 positifs) et le Tierstimmenarchiv de Berlin (zoos, 62 fichiers dont 18 positifs), soit 39 positifs sur 30 points d'écoute. La base en compte 43 ; quatre sont des extraits montés de bandes déjà présentes et ne sont plus notés. Un positif est un fichier que sa fiche dit être un *Ateles*, dernière version de l'étiquette, encore valable, douteux exclus. Sept seulement sont des *Ateles paniscus*, l'espèce de Guyane.

1. **Garder Perch 2.0 tel quel, sans tête.** La plus haute de ses six sorties *Ateles* a la meilleure AP : 0,80 [0,65 ; 0,90], pour 0,31 au hasard. C'est aussi ce que donne la règle écrite d'avance. Cette AP était connue depuis le 11 décembre : ce n'est pas une découverte du banc.
2. **Aucune tête ne fait mieux, mais on ne peut pas dire que les meilleures font moins bien.** Les 74 têtes de la première vague déjà calculées ont toutes une AP plus basse. La meilleure (tête `gated` sur Perch) est à 0,69, soit −0,11 [−0,23 ; 0,05] : l'intervalle contient zéro. Il est large de ± 0,16 pour une comparaison ordinaire, à cause du petit nombre de points d'écoute.
3. **Ce qui se départage vraiment tient en quatre têtes**, nettement moins bonnes que Perch tel quel après correction de Holm pour 79 comparaisons : l'arbre de décision sur les trois encodeurs (−0,46 à −0,47) et `exemplar_medoid` sur BirdNET 3.0.1 (−0,41). Quatre autres sont **au seuil** : `simple_prototype` sur BirdNET 2.4 (−0,33) et sur BirdNET 3.0.1 (−0,34), `exemplar` sur Perch (−0,25) et `lda` sur BirdNET 2.4 (−0,39). Elles sont sans doute moins bonnes, mais leur verdict dépend du hasard du calcul. En refaisant 20 fois les 32 000 tirages avec une autre graine, les quatre premières têtes sont démontrées moins bonnes 20 fois sur 20, et ces quatre-là 7, 11, 0 et 4 fois. Le tableau calculé en compte donc cinq, dont une marquée « ? » : il ne faut pas la compter comme démontrée. Prises une à une, sans correction, 64 comparaisons sur 75 sembleraient perdues ; c'est justement le nombre qui oblige à corriger.
4. **Ce qui ne se départage pas : tout le reste.** L'ordre des têtes entre 0,60 et 0,69 ne veut rien dire. Aucun des 105 ajouts de la seconde vague (régularisations, encodeurs réunis, moyenne du jeu retirée…) ne change l'AP de façon démontrée, ni en bien ni en mal.
5. **Une tête choisie ici parce qu'elle est première serait décevante.** Choisie sur un jeu et jugée sur l'autre, l'AP du « meilleur » passe de 0,80 à 0,59. Avec deux jeux seulement, ce n'est qu'un ordre de grandeur.
6. **Perch semble meilleur encodeur que les deux BirdNET, sans que cela se conclue.** À têtes égales, il gagne 0,11 [0,04 ; 0,17] sur BirdNET 2.4 et 0,06 [0,01 ; 0,11] sur BirdNET 3.0.1. Cette lecture a été ajoutée au protocole et n'est pas corrigée pour le nombre de comparaisons. Surtout, Perch a appris une partie de ces sons, et nous ne savons pas lesquels les BirdNET ont appris.

### Perch a-t-il déjà entendu ces sons ?

**Oui, sans doute, pour une grande partie, mais pas pour tous.** D'après l'article qui le décrit (van Merriënboer et al. 2025, arXiv 2508.04665), Perch 2.0 a appris sur iNaturalist, copié en mars 2025 et limité aux fiches de qualité « recherche », et sur le Tierstimmenarchiv, pris en avril 2025.

- **Zoos** : les 18 positifs viennent de cette archive. Rien ne permet d'en mettre un seul à part ; il faut les supposer tous appris.
- **Terrain** : 10 des 21 positifs n'ont sans doute pas été appris. Six ont été mis en ligne après la copie (leur numéro de fiche dépasse celui d'un son enregistré en avril 2025), et quatre n'ont pas la qualité « recherche ». Les 11 autres ont pu l'être.

Sur le terrain, la sortie de Perch retenue classe aussi bien les deux groupes : un positif passe devant un négatif 90 fois sur 100 s'il a pu être appris, 87 fois sur 100 sinon, soit un écart de 0,02 [−0,16 ; 0,21]. Son bon score ne vient donc pas seulement de sons appris par cœur. L'intervalle est large : un avantage de 0,2 dû à la mémoire reste possible. Autres limites : la qualité « recherche » est lue aujourd'hui et non en mars 2025, et les deux groupes n'ont ni les mêmes espèces ni la même qualité de son. Le score de 0,74 sur les zoos reste, lui, impossible à vérifier.

### Ce que ce jeu ne dira jamais

Le nombre de positifs bloque, pas le nombre de têtes essayées. D'après l'étude du kwata, il faudrait environ 280 positifs de 160 points d'écoute pour départager deux modèles à 0,05 d'AP (`scripts/etude_kwata/RAPPORT.md`). Les positifs sont surtout des *A. geoffroyi* d'Amérique centrale (23 sur 39). Essayer d'autres têtes sur ces 117 fichiers n'apporterait rien ; écouter la file de kwata déjà tirée, si.

### Résultats de Kwata

<!-- début Kwata : calculé, ne pas éditer -->

Écrit le 02/01/2027 à 06:40 par `scripts/banc_projets/analyser_projets.py` (ne pas éditer). 181 combinaisons finies sur 185 prévues.

**Données** : 117 fichiers de 2 jeux publics (2 publications), dont 39 positifs sur 30 points d'écoute. Un fichier est positif si son auteur l'a étiqueté ainsi en entier ; aucun ne vient de nos sites.

**Mesure principale** : précision moyenne (AP) par fichier dans chaque jeu, avec un modèle qui n'a rien appris de la publication de ce jeu ; moyenne des publications, à poids égal. Un score au hasard donnerait 0,31. Intervalle à 95 % : 32000 tirages avec remise des points d'écoute dans chaque jeu.

**Résultats partiels.** Il manque 4 combinaisons sur 183 au plan « jeu », 6 combinaisons sur 183 au plan « point ». Liste complète : `manques.csv`. Le classement ne porte que sur les combinaisons finies au plan « jeu » ; toutes ont noté les mêmes fichiers.

- Plan « jeu » : logistic_elasticnet (BirdNET 2.4, Perch 2.0, BirdNET 3.0.1) ; logistic_l1 (Perch 2.0).
- Plan « point » : logistic_elasticnet (BirdNET 2.4, Perch 2.0, BirdNET 3.0.1) ; logistic_l1 (BirdNET 2.4, Perch 2.0, BirdNET 3.0.1).

**Fichiers retirés de la mesure** : 10, dont 4 positifs, passés en douteux par la correction des jeux. Les modèles les ont appris quand leur publication n'était pas écartée.

**Plan « point » non valable** là où un vrai point d'écoute était à la fois appris et noté : inaturalist, 6 fichiers sur 55, dont 1 positifs sur 21 ; tierstimmenarchiv, 9 fichiers sur 62, dont 2 positifs sur 18. L'AP par point d'écoute n'est donc pas donnée.

**Limite** : 2 publications seulement ; l'intervalle ne dit pas ce que donnerait une autre, ni une forêt de Guyane.

**Perch 2.0 a appris sur les sources de** : inaturalist, tierstimmenarchiv. Ses scores y sont optimistes ; l'écart entre Perch et BirdNET ne s'y interprète pas.

### Les vingt premières

| Combinaison | AP | Intervalle | Pire jeu | Hors jeux marqués | Moyenne des fenêtres | Rappel à 10 % de fausses alertes | AP par point d'écoute (secondaire) |
|---|---|---|---|---|---|---|---|
| Perch 2.0 sans entraînement · variante | 0,80 | [0,65 ; 0,90] | 0,74 (tierstimmenarchiv) | 0,80 | 0,80 | 0,57 | — |
| Perch 2.0 · gated | 0,69 | [0,56 ; 0,82] | 0,60 (tierstimmenarchiv) | 0,69 | 0,75 | 0,43 | — |
| Perch 2.0 · multiclass | 0,67 | [0,54 ; 0,80] | 0,53 (tierstimmenarchiv) | 0,67 | 0,74 | 0,44 | — |
| Perch 2.0 · logistic+R13 | 0,67 | [0,53 ; 0,80] | 0,58 (tierstimmenarchiv) | 0,67 | 0,77 | 0,40 | — |
| Perch 2.0 · logistic·sans-plafond | 0,67 | [0,53 ; 0,80] | 0,62 (tierstimmenarchiv) | 0,67 | 0,72 | 0,46 | — |
| Perch 2.0 · logistic | 0,66 | [0,53 ; 0,80] | 0,58 (tierstimmenarchiv) | 0,66 | 0,74 | 0,43 | — |
| Perch 2.0 · gated+R42 | 0,66 | [0,55 ; 0,79] | 0,46 (tierstimmenarchiv) | 0,66 | 0,72 | 0,46 | — |
| Perch 2.0 · logistic+R36=0.5 | 0,66 | [0,53 ; 0,80] | 0,58 (tierstimmenarchiv) | 0,66 | 0,74 | 0,43 | — |
| Perch 2.0 · knn:k=5 | 0,66 | [0,54 ; 0,80] | 0,50 (tierstimmenarchiv) | 0,66 | 0,79 | 0,42 | — |
| Perch 2.0 · knn:k=5·centre-jeu | 0,66 | [0,53 ; 0,83] | 0,54 (tierstimmenarchiv) | 0,66 | 0,76 | 0,59 | — |
| Perch 2.0+BirdNET 3.0.1 · logistic | 0,66 | [0,53 ; 0,79] | 0,52 (tierstimmenarchiv) | 0,66 | 0,76 | 0,44 | — |
| Perch 2.0 · knn | 0,66 | [0,52 ; 0,80] | 0,54 (tierstimmenarchiv) | 0,66 | 0,81 | 0,44 | — |
| Perch 2.0 · knn:k=5·reduit-jeu | 0,65 | [0,52 ; 0,82] | 0,51 (tierstimmenarchiv) | 0,65 | 0,76 | 0,59 | — |
| Perch 2.0 · svm_rbf | 0,65 | [0,52 ; 0,79] | 0,48 (tierstimmenarchiv) | 0,65 | 0,73 | 0,40 | — |
| Perch 2.0 · logistic+R17 | 0,65 | [0,51 ; 0,78] | 0,55 (tierstimmenarchiv) | 0,65 | 0,74 | 0,40 | — |
| Perch 2.0 · nearest_centroid | 0,65 | [0,53 ; 0,78] | 0,45 (tierstimmenarchiv) | 0,65 | 0,69 | 0,46 | — |
| Perch 2.0 · logistic_to_prototype | 0,65 | [0,52 ; 0,78] | 0,52 (tierstimmenarchiv) | 0,65 | 0,73 | 0,42 | — |
| Perch 2.0+BirdNET 3.0.1 · logistic_to_prototype | 0,64 | [0,52 ; 0,78] | 0,47 (tierstimmenarchiv) | 0,64 | 0,74 | 0,50 | — |
| Perch 2.0 · knn·sans-plafond | 0,64 | [0,53 ; 0,78] | 0,47 (tierstimmenarchiv) | 0,64 | 0,78 | 0,39 | — |
| Perch 2.0 · prototype·sans-plafond | 0,64 | [0,53 ; 0,77] | 0,44 (tierstimmenarchiv) | 0,64 | 0,68 | 0,49 | — |

L'AP par point d'écoute se lit à part, sans la soustraire à la mesure principale : le modèle y a souvent entendu d'autres points du même jeu, ce qui la monte, mais elle classe ensemble les scores de cinq modèles, ce qui peut la baisser.

### Le meilleur parmi beaucoup : combien doit-il à la chance ?

- Choisi sur toutes les publications sauf une, jugé sur elle : AP affichée 0,80, AP honnête 0,59.
- Tirage avec remise (choisi sur les fichiers tirés, jugé sur les autres) : AP affichée 0,80, AP honnête 0,73.
- Deux publications seulement : pas de validation imbriquée stricte ; le choix croisé se fait sur une seule et ne donne qu'un ordre de grandeur.

Combinaison retenue par la règle écrite d'avance (la plus simple à moins d'une erreur type de la meilleure) : **Perch 2.0 sans entraînement | variante**. Provisoire : toutes ne sont pas finies.

### Écarts appariés

- Vague 1 : 75 comparaisons à Perch 2.0 sans entraînement | variante, sur 79 prévues ; après correction de Holm sur toutes celles prévues (α = 0,05), 0 meilleures et 5 moins bonnes, dont 1 au seuil.
  - Verdict au seuil, qui peut changer avec le hasard du tirage ; à ne pas compter comme démontré : BirdNET 2.4 · simple_prototype (−0,33, p corrigée 0,047) ; BirdNET 3.0.1 · simple_prototype (−0,34, p corrigée 0,051) ; Perch 2.0 · exemplar (−0,25, p corrigée 0,059) ; BirdNET 2.4 · lda (−0,39, p corrigée 0,063).
- Vague 2 : 105 comparaisons à la même tête sans l'ajout, sur 105 prévues ; après correction de Holm sur toutes celles prévues (α = 0,05), 0 meilleures et 0 moins bonnes.

#### Chaque tête, par encodeur

AP de la première vague. « − » : moins bonne que Perch 2.0 sans entraînement · variante, « + » : meilleure, après correction de Holm ; « ? » : verdict au seuil, qui peut changer avec le hasard du tirage ; sans signe : l'écart n'est pas démontré. « — » : pas encore calculée.

| Tête | BirdNET 2.4 | Perch 2.0 | BirdNET 3.0.1 |
|---|---|---|---|
| gated | 0,48 | 0,69 | 0,52 |
| multiclass | 0,57 | 0,67 | 0,57 |
| logistic | 0,51 | 0,66 | 0,57 |
| knn | 0,42 | 0,66 | 0,54 |
| svm_rbf | 0,53 | 0,65 | 0,55 |
| nearest_centroid | 0,51 | 0,65 | 0,59 |
| logistic_to_prototype | 0,50 | 0,65 | 0,57 |
| prototype | 0,51 | 0,64 | 0,50 |
| gaussian_nb | 0,43 | 0,62 | 0,59 |
| mlp | 0,51 | 0,62 | 0,57 |
| extra_trees | 0,50 | 0,62 | 0,57 |
| qda | 0,46 | 0,62 | 0,61 |
| random_forest | 0,51 | 0,60 | 0,57 |
| gradient_boosting | 0,47 | 0,55 | 0,60 |
| ridge | 0,45 | 0,60 | 0,57 |
| logistic_l1 | 0,51 | — | 0,58 |
| dann | 0,43 | 0,58 | 0,44 |
| simple_prototype | 0,47 −? | 0,58 | 0,46 |
| lda_shrunk | 0,44 | 0,54 | 0,57 |
| exemplar_medoid | 0,48 | 0,57 | 0,38 − |
| exemplar | 0,48 | 0,55 | 0,51 |
| svm_linear | 0,50 | 0,55 | 0,55 |
| adaboost | 0,50 | 0,53 | 0,52 |
| lda | 0,41 | 0,44 | 0,44 |
| decision_tree | 0,33 − | 0,34 − | 0,34 − |

#### Les encodeurs, à têtes égales

Moyenne des 24 têtes de la première vague finies pour les trois encodeurs. Lecture ajoutée après les résultats, sans correction pour le nombre de comparaisons : elle décrit, elle ne démontre pas.

| | AP ou écart | Intervalle | Têtes en sa faveur |
|---|---|---|---|
| BirdNET 2.4 | 0,48 | [0,37 ; 0,64] | 0 sur 24 |
| Perch 2.0 | 0,59 | [0,49 ; 0,72] | 20 sur 24 |
| BirdNET 3.0.1 | 0,53 | [0,42 ; 0,67] | 4 sur 24 |
| Perch 2.0 moins BirdNET 2.4 | 0,11 | [0,04 ; 0,17] | 24 sur 24 |
| BirdNET 3.0.1 moins BirdNET 2.4 | 0,05 | [0,00 ; 0,09] | 21 sur 24 |
| BirdNET 3.0.1 moins Perch 2.0 | −0,06 | [−0,11 ; −0,01] | 4 sur 24 |

#### Perch a-t-il déjà entendu ces sons ?

Sur iNaturalist, 11 positifs (9 points d'écoute) ont pu être appris par Perch 2.0, et 10 (10 points) ne l'ont sans doute pas été : 6 mis en ligne après sa copie de mars 2025, d'autres sans la qualité « recherche », seule prise. AUC : chance qu'un positif passe devant un des 34 négatifs du jeu ; 0,5 = hasard.

| Score | Positifs peut-être appris | Positifs sans doute jamais appris | Écart |
|---|---|---|---|
| Perch 2.0 sans entraînement · variante | 0,90 [0,71 ; 1,00] | 0,87 [0,71 ; 0,96] | 0,02 [−0,16 ; 0,21] |
| Perch 2.0 sans entraînement · classe | 0,61 [0,34 ; 0,88] | 0,81 [0,65 ; 0,95] | −0,20 [−0,49 ; 0,06] |
| BirdNET 2.4 · logistic | 0,64 [0,40 ; 0,89] | 0,59 [0,34 ; 0,85] | 0,05 [−0,24 ; 0,37] |
| Perch 2.0 · logistic | 0,79 [0,59 ; 0,96] | 0,70 [0,46 ; 0,90] | 0,09 [−0,18 ; 0,38] |
| BirdNET 3.0.1 · logistic | 0,80 [0,59 ; 0,98] | 0,66 [0,42 ; 0,89] | 0,14 [−0,11 ; 0,42] |

<!-- fin Kwata : calculé, ne pas éditer -->

## Gunshot

Le calcul n'est pas fini le 2 janvier 2027 : aucune conclusion n'est écrite. La commande ci-dessus remplira cette partie. À lire avec la note du protocole : le jeu de Savane ne compte que deux séances de tir et trois dates d'orage, et `qda` sur BirdNET 3.0.1 restera absente de la validation imbriquée.

<!-- début Gunshot : calculé, ne pas éditer -->
<!-- fin Gunshot : calculé, ne pas éditer -->

## Rain

Le calcul n'est pas fini le 2 janvier 2027 : aucune conclusion n'est écrite. La commande ci-dessus remplira cette partie. Perch 2.0 a appris sur la source d'esc50, et les deux jeux de hardRain sont presque parfaitement classés par sa sortie : ils ne départageront sans doute rien.

<!-- début Rain : calculé, ne pas éditer -->
<!-- fin Rain : calculé, ne pas éditer -->
