# Règle de classement des cibles suivantes

Écrite le 01/01/2027, avant la recherche sur les usages, les jeux de sons et les résultats publiés, et avant toute note. Deux choses étaient déjà connues à ce moment : la présence ou non de la plupart des cibles dans la liste de classes de Perch 2.0, et trois premières recherches web sans résultat précis (tronçonneuse, orpaillage, bateau). La règle n'est donc pas aveugle sur le critère « classe dans les modèles ».

## Deux conditions pour être classée

1. Une source publique montre un usage pour la gestion des forêts ou des espèces en Guyane.
2. La cible fait un son qui lui est propre, et au moins dix enregistrements publics existent, ou une classe de Perch 2.0 ou de BirdNET 3.0 la nomme.

Une cible qui échoue reste dans le tableau, avec la raison, mais sans rang.

## Six critères, de 0 à 3

| Critère | Poids | 3 | 2 | 1 | 0 |
|---|---|---|---|---|---|
| Utilité | 3 | mission ou décision de l'ONF en Guyane, nommée par une source publique, que le son renseigne directement | thème documenté en Guyane, porté par un autre organisme ou renseigné en partie par le son | lien indirect | aucun |
| Sons publics | 1 | au moins 100 enregistrements pris par des enregistreurs fixes en forêt tropicale | au moins 100 de toute origine | 10 à 99 | moins de 10 |
| Classe dans les modèles | 1 | nommée dans Perch 2.0 et dans BirdNET 3.0 | nommée dans un seul | seulement une classe plus large | aucune |
| Facilité acoustique | 1 | son long et fort, peu de sons voisins | une difficulté nette | deux difficultés nettes | son bref, faible et confondu |
| Preuve hors site | 1 | précision et rappel publiés sur des lieux jamais vus, en forêt tropicale | l'un des deux, ou un autre milieu, lieux jamais vus | résultat publié, mais mêmes lieux ou laboratoire | rien trouvé |
| Effort d'écoute | 1 | environ 6 h | environ 16 h | environ 67 h | plus, ou impossible à estimer |

Total sur 24. À égalité : d'abord l'utilité, puis les sons publics, puis la preuve hors site.

## Estimation de l'effort d'écoute

But : 100 extraits positifs pris dans au moins dix points d'écoute, plus 500 extraits tirés au hasard pour juger. Un extrait de 30 secondes demande 23 secondes, le rythme mesuré dans ce projet sur un lot d'A. blanci ; une autre cible peut aller plus ou moins vite. Le nombre d'extraits à écouter dépend de la part de bons parmi les extraits les mieux notés, qui est une hypothèse, pas une mesure : 1 sur 4 (400 extraits), 1 sur 20 (2 000) ou 1 sur 100 (10 000). Avec les 500 du hasard (3,2 h), cela fait 5,8 h, 16,0 h et 67,1 h, pour une seule personne.

## Contrôle

Le classement est refait avec un poids de 1, puis de 2, pour l'utilité, et en retirant chaque critère à son tour. Une cible n'est dite « solide » dans les trois premières que si elle y reste dans tous les cas.

**Ajout du 01/01/2027, après le premier calcul.** Ces contrôles ne changent que les poids. `classer.py` change maintenant aussi les points : chaque point d'une unité à la fois, puis la note de la pirogue si « bateau » compte comme sa classe. Les critères, les poids et la définition de « solide » n'ont pas changé.
