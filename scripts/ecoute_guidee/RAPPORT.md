# Les cent premières écoutes d'un nouveau projet

2 janvier 2027. Simulation sur des jeux publics déjà étiquetés : personne n'a écouté de son pour ce rapport, et aucun enregistrement de Guyane n'y entre. La méthode et les règles de conclusion étaient écrites avant les mesures (`PROTOCOLE.md`).

## La réponse

**Pour les cent premières écoutes, prendre 50 extraits parmi les mieux notés par Perch et 50 au hasard dans tout le reste, mélangés.** C'est le meilleur compromis mesuré, pas une règle prouvée : aucune des onze règles essayées ne remplit tous les critères fixés d'avance, et celle-ci en manque un. Elle a été choisie après coup parmi les onze ; ce n'était pas celle proposée d'avance. Deux autres partages ont été essayés ensuite, avec 60 répétitions. 25 mieux notés et 75 au hasard donnent un modèle aussi bon ailleurs en moyenne, mais un peu moins bon sur le terrain écouté (0,02 d'AP de moins en moyenne). 75 mieux notés et 25 au hasard font mieux sur le terrain écouté pour les tirs du Belize (0,03 d'AP de plus à 1 %, 0,05 à 5 %), sans différence nette pour la pluie, mais moins bien ailleurs (0,08 et 0,05 de moins au Belize). Ce partage mesure aussi moins bien la fréquence au Belize et dans EDANSA (au Belize, erreur de 77 % au lieu de 57 % pour une cible à 5 %), mais pas dans CoarseSoundNet à 5 %, où Perch classe presque parfaitement la pluie. 50 et 50 est un compromis entre ces usages.

- **Elle trouve 8 fois plus d'exemples que le hasard en moyenne**, mais seulement 1,7 à 1,8 fois plus dans EDANSA, où Perch reconnaît mal la pluie et où le terrain est petit. Le critère demandait deux fois plus dans cinq cas sur six ; elle y arrive dans quatre.
- **C'est la seule règle qui donne un meilleur modèle que le hasard** selon le critère : au moins 0,02 d'AP de plus dans cinq cas sur six, et aucune perte dans le sixième. L'AP, précision moyenne, note un classement de 0 à 1. **Le gain est petit** : environ 0,06 d'AP pour une cible à 1 % et 0,04 pour une cible à 5 %, si l'on garde la note de Perch quand aucun exemple n'est trouvé. Le chiffre de 0,18 publié d'abord comptait alors un tri au hasard, comme les tableaux plus bas. Ailleurs que sur le terrain écouté, Perch sans apprentissage reste meilleur dans quatre cas sur six.
- **Elle dit la fréquence de la cible sans la fausser**, grâce à la moitié au hasard. Mais avec 50 extraits au hasard, la réponse reste très imprécise, souvent un peu plus qu'avec cent extraits tous pris au hasard.
- **Les files déjà prêtes pour la pluie, les tirs et le kwata n'ont pas à être refaites.** Leurs vrais plans ont été simulés à part (voir « Les files déjà prêtes ») : ils font aussi bien que la recette pour la pluie, et perdent 0,04 à 0,06 d'AP pour les tirs, tout en restant meilleurs que le hasard ou à égalité.
- **Après cent écoutes, le but change la suite.** Pour le terrain écouté, la file du kit est un bon relais. Mais, pour les tirs du Belize, elle rend le modèle moins bon ailleurs : jusqu'à 0,10 d'AP perdu à 400 écoutes. Les deux tiers au moins de cette perte viennent d'un seul des trois jeux qui jugent, savane ; sans lui, elle est de 0,05 au plus. Continuer au hasard l'évite, avec bien moins d'exemples (voir « Après les cent premières »).

![Trois mesures après 100 écoutes, pour onze façons de choisir](resultats/ecoute_guidee.png)

## Ce qui a été fait

On cache les étiquettes d'un jeu public, une règle choisit des extraits, et l'étiquette de l'auteur répond à la place de l'oreille. La cible est rendue rare : 1 % ou 5 % des extraits. Trois terrains comptent pour conclure : les tirs du Belize (environ 5 400 extraits), la pluie de CoarseSoundNet (1 200) et celle d'EDANSA (480). Cela fait six cas, avec 20 répétitions chacun. La tête, le petit modèle appris sur les écoutes, est la régression logistique du kit sur les embeddings de Perch 2.0. Elle est jugée sur les jeux d'autres publications, jamais montrés (« ailleurs »), et sur des points d'écoute mis de côté (« même terrain »).

## Après 100 écoutes

Moyennes des six cas. « Cas réussis » : au moins deux fois plus d'exemples que le hasard ; au moins 0,02 d'AP de plus ailleurs.

| Façon de choisir | Exemples, fois le hasard (cas réussis) | AP ailleurs (cas réussis) | AP, même terrain | Fréquence annoncée, fois la vraie |
|---|---|---|---|---|
| Au hasard | 1 | 0,64 | 0,74 | juste |
| Mieux notés par Perch | 10,6 (6) | 0,68 (3) | 0,85 | 10 fois trop |
| Mieux notés, 2 par point d'écoute | 6,6 (6) | 0,66 (3) | 0,84 | 6 fois trop |
| **Moitié mieux notés, moitié hasard** | **8,2 (4)** | **0,75 (5)** | **0,88** | **juste** |
| Moitié-moitié, 2 par point d'écoute (proposée d'avance) | 5,1 (4) | 0,73 (4) | 0,88 | juste |
| Étalé sur les points d'écoute | 2,0 (2) | 0,67 (3) | 0,78 | juste, avec les poids |
| Sons variés (groupes d'embeddings) | 1,4 (1) | 0,71 (4) | 0,82 | juste, avec les poids |
| Par tranches de note (principe, pas le plan des files prêtes) | 7,1 (4) | 0,72 (4) | 0,89 | juste, avec les poids |
| Là où la tête hésite | 9,6 (6) | 0,71 (3) | 0,90 | 9 fois trop |
| Mieux notés par la tête | 13,7 (6) | 0,72 (3) | 0,90 | 13 fois trop |
| File 60-20-20 du kit | 11,8 (6) | 0,73 (3) | 0,91 | juste avec la bonne formule, mais très imprécise |

« Juste » veut dire : juste en moyenne, à moins de 10 %, sur 1 000 répétitions (100 pour les groupes ; pour la file du kit, 200, trop peu pour le vérifier partout, voir plus bas). Une estimation seule peut être loin, voir plus bas. Pour les règles sans correction possible, le chiffre est la part brute d'écoutes avec la cible.

- **N'écouter que les mieux notés est un piège.** On trouve beaucoup d'exemples, mais presque aucun son ordinaire, et la tête apprend mal. Au Belize à 5 %, son AP ailleurs est de 0,55 contre 0,69 au hasard. Quand les 25 premiers extraits ont tous la cible, il n'y a même pas de quoi apprendre.
- **Le quota de deux par point d'écoute, proposé d'avance, n'a pas aidé.** À 5 % au Belize, il apporte des exemples de plus de lieux (17 points d'écoute au lieu de 10), mais moins d'exemples, sans gain d'AP. Il n'est donc pas dans la recette. Pour A. blanci, il gagnait aussi des lieux, sans gain de modèle certain (`documentation/strategie-d-ecoute.md`).
- **Étaler l'écoute ou varier les sons trouve peu d'exemples.** Ces règles couvrent le terrain, pas la cible. L'avantage de la diversité vu par McEwen et al. (2026, arXiv 2609.15255) ne se retrouve pas ici pour une cible rare, comme il ne se retrouvait pas pour A. blanci.

## Les files déjà prêtes

La règle « par tranches » du tableau reprend leur idée, pas leurs nombres. Voici leurs vrais plans, ramenés à cent écoutes sur les mêmes terrains : 20 répétitions, sans leurs enregistrements entiers. Le plan des tirs et du kwata met 50, 40, 30 et 30 fenêtres dans les tranches 0,1 %, 1 %, 10 % et reste. Celui de la pluie en met 30 dans chacune de ses cinq tranches (1 %, 10 %, 30 %, 70 %, reste).

| Terrain et plan | Cible | Exemples : hasard / recette / plan | AP ailleurs : hasard / recette / plan |
|---|---|---|---|
| Belize, plan des tirs | 1 % | 0,8 / 14 / 16 | 0,43 / 0,70 / 0,64 |
| Belize, plan des tirs | 5 % | 6 / 43 / 51 | 0,69 / 0,75 / 0,70 |
| CoarseSoundNet, plan de la pluie | 1 % | 1,2 / 11 / 10 | 0,67 / 0,82 / 0,83 |
| CoarseSoundNet, plan de la pluie | 5 % | 4 / 48 / 24 | 0,80 / 0,83 / 0,81 |
| EDANSA, plan de la pluie | 1 % | 1,2 / 2,1 / 1,9 | 0,56 / 0,68 / 0,67 |
| EDANSA, plan de la pluie | 5 % | 5 / 9 / 9 | 0,70 / 0,71 / 0,72 |

- **Tirs et kwata** : le plan trouve un peu plus d'exemples que la recette, mais donne un modèle un peu moins bon ailleurs (0,06 et 0,04 d'AP de moins). Il n'est jugé ici que sur des tirs, pas sur le kwata.
- **Pluie** : le plan vaut la recette à 0,02 d'AP près, mais trouve deux fois moins d'exemples quand la pluie est à 5 % et que Perch la reconnaît bien.
- **Pourquoi les garder** : elles sont prêtes, tirées dans tout le corpus, et chaque tranche a sa part au hasard. L'écart mesuré ne justifie pas de les refaire.
- **Ce que la simulation rend mal** : la tranche du haut compte 2 569 fenêtres dans nos files, mais 5 extraits au Belize. Les places en trop passent à la tranche suivante.

## Après les cent premières

Pour comparer les paliers, il faut garder partout les mêmes terrains. Ce tableau ne prend donc que le Belize et CoarseSoundNet, dans les 79 répétitions qui vont jusqu'à 400 écoutes (moyenne de quatre cas). EDANSA, trop petit, s'arrête à 200.

| Écoutes | Exemples : hasard / recette / file du kit | AP ailleurs : hasard / recette / file du kit | AP, même terrain : hasard / recette / file du kit |
|---|---|---|---|
| 25 | 0,7 / 11 / 11 | 0,47 / 0,76 / 0,76 | 0,45 / 0,77 / 0,77 |
| 50 | 1,5 / 17 / 18 | 0,56 / 0,77 / 0,75 | 0,58 / 0,81 / 0,83 |
| 100 | 3 / 29 / 34 | 0,65 / 0,77 / 0,75 | 0,68 / 0,85 / 0,89 |
| 200 | 6 / 41 / 56 | 0,70 / 0,76 / 0,73 | 0,76 / 0,88 / 0,91 |
| 400 | 12 / 53 / 81 | 0,74 / 0,72 / 0,73 | 0,83 / 0,91 / 0,93 |

« Recette » désigne ici la moitié mieux notés, moitié hasard, prolongée telle quelle. Cette file du kit commence après 25 écoutes, pas après 100.

- **Bien choisir compte surtout au début.** Ailleurs, l'avance de la recette sur le hasard passe de 0,29 d'AP à 25 écoutes à 0,13 à 100, 0,05 à 200, puis zéro à 400.
- **Ce n'est pas seulement le hasard qui rattrape : au-delà de 100 écoutes, le modèle de la recette devient moins bon ailleurs.** Il perd 0,05 d'AP entre 100 et 400 écoutes, alors qu'il progresse toujours sur le terrain écouté.
- **Dans chaque terrain, cette baisse tient surtout à un seul des jeux qui jugent.** Au Belize, la recette perd 0,08 d'AP dans ses deux cas, dans les 20 répétitions sur 20. Mais environ les trois quarts viennent de savane : sans ce jeu, elle perd 0,03 à 1 % et 0,02 à 5 %, dans 12 répétitions sur 20 seulement, ce qui est petit et incertain. Dans CoarseSoundNet, la baisse disparaît sans ESC-50. EDANSA ne baisse pas entre 100 et 200. La cause est étudiée [à part](../tete_et_effectif/RAPPORT.md). Au Belize, c'est la composition des sons ajoutés par un score : des négatifs pris au hasard suppriment presque la baisse. Dans CoarseSoundNet, les cent premières écoutes donnent une avance, car elles contiennent surtout les sons de pluie les mieux notés par Perch ; l'AP revient ensuite au niveau d'écoutes prises au hasard.

**L'enchaînement conseillé, simulé à part.** Cent écoutes de la recette, puis soit la file 60-20-20 du kit, soit seulement des extraits au hasard. Mêmes terrains, 20 répétitions. Le risque se voit au Belize :

| Belize | Exemples : puis kit / puis hasard | AP ailleurs : puis kit / puis hasard / tout au hasard | AP, même terrain : puis kit / puis hasard |
|---|---|---|---|
| 1 %, 100 écoutes | 14 | 0,70 / 0,70 / 0,43 | 0,73 |
| 1 %, 200 écoutes | 36 / 15 | 0,67 / 0,73 / 0,54 | 0,84 / 0,75 |
| 1 %, 400 écoutes | 50 / 17 | 0,65 / 0,73 / 0,62 | 0,86 / 0,76 |
| 5 %, 100 écoutes | 43 | 0,75 / 0,75 / 0,69 | 0,69 |
| 5 %, 200 écoutes | 92 / 47 | 0,70 / 0,76 / 0,72 | 0,83 / 0,74 |
| 5 %, 400 écoutes | 194 / 55 | 0,64 / 0,74 / 0,72 | 0,87 / 0,78 |

- **La file du kit reste un bon relais pour le terrain où l'on écoute**, mesuré sur des points d'écoute jamais montrés : au Belize, deux à trois fois et demie plus d'exemples et environ 0,1 d'AP de plus que la suite au hasard.
- **Elle a un prix au Belize : un modèle moins bon ailleurs.** À 5 %, il perd 0,05 d'AP à 200 écoutes et 0,10 à 400, dans les 20 répétitions sur 20, et passe sous le simple hasard. À 1 %, il perd 0,03 puis 0,05 et reste au-dessus.
- **Les terrains de pluie ne départagent pas les deux suites.** Elles s'y valent à 0,02 d'AP près, ici comme ailleurs, mais ces terrains sont trop petits : à 200 écoutes, la file du kit y a déjà trouvé presque tous les exemples (12,3 sur 12,3 et 63,3 sur 63,3 dans CoarseSoundNet, 4,9 sur 5,0 et 24,5 sur 24,9 dans EDANSA). Dans CoarseSoundNet, l'AP sur le même terrain est en plus de 0,97 à 0,99 dès 100 écoutes : il ne reste rien à gagner. Dans un grand corpus, le choix de la suite peut donc compter aussi pour la pluie ; ce n'est pas mesuré.
- **Cet épuisement limite aussi d'autres chiffres** : ceux du Belize à 1 % (50 exemples trouvés sur 53 à 400 écoutes), et les lignes 200 et 400 du premier tableau, où CoarseSoundNet compte pour moitié.

**Le même résultat, jeu par jeu.** L'AP « ailleurs » du Belize est la moyenne de trois jeux. Voici chacun d'eux, puis la moyenne sans savane, avant et après 300 écoutes de plus :

| Belize, jeu qui juge | 100 écoutes de la recette | 400 : recette prolongée | 400 : puis kit | 400 : puis hasard | 400 : tout au hasard |
|---|---|---|---|---|---|
| 1 %, savane | 0,87 | 0,69 | 0,75 | 0,88 | 0,73 |
| 1 %, vietnam | 0,87 | 0,84 | 0,85 | 0,89 | 0,76 |
| 1 %, albufera | 0,38 | 0,35 | 0,36 | 0,41 | 0,37 |
| **1 %, sans savane** | **0,62** | **0,59** | **0,60** | **0,65** | **0,57** |
| 5 %, savane | 0,93 | 0,74 | 0,72 | 0,91 | 0,85 |
| 5 %, vietnam | 0,93 | 0,89 | 0,85 | 0,90 | 0,85 |
| 5 %, albufera | 0,39 | 0,38 | 0,36 | 0,42 | 0,45 |
| **5 %, sans savane** | **0,66** | **0,64** | **0,61** | **0,66** | **0,65** |

- **La perte de la file du kit vient pour les deux tiers au moins de savane.** Sans ce jeu, elle reste nette à 5 %, mais deux fois plus petite : 0,05 d'AP à 400 écoutes, dans 19 répétitions sur 20, et le modèle finit 0,04 sous le simple hasard. À 1 %, elle n'est plus que de 0,02, dans 12 répétitions sur 20 : on ne peut pas conclure.
- **La comparaison entre les deux suites tient sans savane** : à 400 écoutes, la file du kit finit 0,05 (à 1 %) et 0,06 (à 5 %) d'AP sous la suite au hasard, dans 15 et 18 répétitions sur 20. L'avertissement de la recette reste donc, mais il repose sur un terrain écouté et, pour l'essentiel, sur un jeu jugé.
- **Continuer au hasard évite cette perte**, mais ne trouve presque plus d'exemples. C'est le meilleur choix si le modèle doit servir dans des lieux où l'on n'écoutera pas.

## Perch tel quel reste difficile à battre ailleurs

Ailleurs, Perch sans aucun apprentissage fait mieux que la tête apprise sur 100 écoutes, quelle que soit la règle, dans quatre cas sur six : 0,82 contre 0,73 au Belize, 0,77 contre 0,70 avec EDANSA. La tête ne gagne qu'après CoarseSoundNet (0,82 contre 0,70 pour une cible à 1 %). Sur le même terrain, c'est l'inverse : la tête apprise avec la recette dépasse Perch en moyenne dans les six cas. Cent écoutes servent donc à adapter le modèle à nos forêts, pas à fabriquer un détecteur valable partout.

**ESC-50 pèse lourd dans les quatre cas de pluie.** Ce petit jeu (40 extraits de pluie) compte pour un tiers de l'AP « ailleurs », autant que hardRain, et Perch a appris sur des sons d'où il vient. Sans lui, les conclusions tiennent, mais l'avance de la tête fond. Après CoarseSoundNet, elle passe de 0,12 à 0,06 pour une cible à 1 % (0,94 contre 0,88), et de 0,13 à 0,05 à 5 %. Après EDANSA, Perch reste devant (0,99 contre 0,92 et 0,97). La recette reste la seule des onze règles à gagner 0,02 d'AP sur le hasard dans cinq cas sur six ; le cas manqué devient CoarseSoundNet à 5 %, où le gain est nul.

## La fréquence de la cible

Pour la recette, le calcul tient en une ligne : exemples trouvés parmi les mieux notés, plus la part d'exemples dans la moitié au hasard multipliée par tout le reste, le tout divisé par le nombre d'extraits du terrain (Horvitz et Thompson 1952).

Exemple inventé : 100 000 extraits, 30 exemples parmi les 50 mieux notés, 1 parmi les 50 au hasard. La fréquence estimée est (30 + 1/50 × 99 950) / 100 000, soit 2 %. L'intervalle à 95 % (Clopper et Pearson 1934, sur la moitié au hasard) va de 0,1 à 11 %. Avec zéro exemple au hasard, on peut seulement dire « moins de 7 % environ ».

- **Juste en moyenne ne veut pas dire précis.** À 100 écoutes, une estimation se trompe d'environ 45 % de sa valeur pour une cible à 5 %, et de près de 90 % pour une cible à 1 % (moyennes de trois terrains). L'intervalle contient la vérité dans environ 99 % des répétitions : il est prudent, et large.
- **Pour la fréquence seule, cent extraits au hasard font souvent mieux que la recette** : dans quatre cas sur six, tous ceux du Belize et d'EDANSA. L'erreur y est de 104 % contre 123 % et de 88 % contre 107 % pour une cible à 1 %, de 43 % contre 55 % et de 38 % contre 47 % à 5 %. La recette ne gagne que dans CoarseSoundNet (32 % contre 95 %, et 33 % contre 42 %), où Perch classe presque parfaitement la pluie. Si Perch classe mal la cible chez nous, la recette coûtera donc un peu de précision sur la fréquence : c'est le prix des exemples trouvés. En contrepartie, à 1 %, le hasard ne trouve aucun exemple une fois sur trois.
- **La file du kit permet une fréquence juste, à condition de prendre la bonne formule.** Celle du protocole annonçait 1,4 fois trop : l'erreur venait du calcul, pas de la file. Les extraits tirés au hasard dans les premiers lots y comptaient pour des extraits que la tête a choisis ensuite, et le kit tire sa part au hasard à parts égales entre points d'écoute, ce que la formule ignorait. En ne laissant que le hasard du dernier lot représenter le reste, avec la chance de chaque point d'écoute, l'estimation vaut 1,03 fois la vraie en moyenne (200 répétitions ; 0,88 à 1,12 selon le cas, écarts que le bruit peut expliquer). Mais ce dernier lot n'a que 10 extraits au hasard : l'erreur d'une estimation est d'environ 105 % à 5 %, contre 45 % pour la recette. Mieux vaut donc calculer la fréquence sur les cent premières écoutes. Quatre cas sur six tiennent dans les 10 % du critère, au lieu de cinq ; avec plus de répétitions, la file du kit le remplirait sans doute. Le conseil ne changerait pas : elle ne gagne 0,02 d'AP ailleurs que dans trois cas sur six.
- **Les groupes d'embeddings donnent la fréquence la moins imprécise** (22 % d'erreur à 5 %, 63 % à 1 %), avec un poids par groupe, mais trouvent peu d'exemples. C'est une piste si la fréquence est le seul but. Elle dépend de groupes bien séparés, surtout pour la pluie.
- **`scripts/tirs_pluie_kwata/estimer.py` reste le bon outil pour les files en place.** Il repose sur le même principe, avec des tranches plus fines, et donne déjà l'intervalle. Les deux études disent la même chose : 100 écoutes bornent une fréquence, elles ne la mesurent pas.

## La recette

1. **Classer le terrain** avec la classe de Perch de la cible. Ne rien conclure de cette note.
2. **Prendre les 50 mieux notés, et 50 au hasard parmi tous les autres.** Garder pour chacun d'où il vient, dans un fichier qu'on n'ouvre pas avant la fin. Ne prendre qu'un extrait par enregistrement : c'est du bon sens, la simulation ne l'a pas essayé. Le calcul de fréquence suppose alors que le terrain compte un extrait par enregistrement ; sinon, il n'est qu'approché.
3. **Mélanger l'ordre et écouter les cent sans s'arrêter**, sans voir la note. Compter 1 h 45 à 2 h pour des extraits courts (durée reprise de la file des tirs, pas mesurée ici).
4. **Compter.** La moitié au hasard donne la fréquence ; l'autre moitié dit ce que valent les meilleures notes de Perch.
5. **Apprendre la tête sur les cent**, et garder ce modèle. Pour mieux détecter sur les terrains écoutés, continuer avec `kit <détecteur> select --method active`. **Risque** : au Belize, le modèle est alors devenu moins bon ailleurs, surtout sur un des trois jeux qui jugent (savane). C'est un signal, pas une règle établie. Avant de s'en servir dans un lieu nouveau, le comparer à celui des cent premières sur des points d'écoute de ce lieu, tirés sans note. Si le modèle doit surtout servir ailleurs, continuer plutôt au hasard.
6. **Calculer la fréquence avec les cent premières seulement** si l'on continue avec la file du kit : ses lots demandent une autre formule et n'apportent que peu d'extraits au hasard. Si l'on continue au hasard, le calcul en une ligne reste juste et gagne en précision : les nouveaux extraits s'ajoutent à la moitié au hasard.

Pour la pluie, les tirs et le kwata, rien à préparer : écouter les files en place, dans leur ordre.

## Ce que cette recette ne permet pas

- **Juger le détecteur.** Des extraits choisis par une note ne servent ni à valider ni à régler un seuil (McEwen, Zhang et Stowell 2026, arXiv 2609.27409). Il faut des points d'écoute mis de côté et tirés sans note.
- **Mesurer une cible rare.** À 1 % ou moins, cent écoutes donnent une borne haute.
- **Dire que la cible est absente** d'un site, ni comparer deux sites ou deux saisons.
- **Démarrer sans classe de Perch.** Pour les grenouilles que Perch ne connaît pas, il faudrait chercher à partir d'un exemple ; ce n'est pas essayé ici.

## Limites

1. **Trois terrains seulement, dont deux pour la pluie, et aucun de Guyane.** Onze règles sont comparées sur six cas : une différence de 0,02 ou 0,03 d'AP entre deux bonnes règles ne les départage pas. On compte des cas, il n'y a pas de test statistique.
2. **Perch reconnaît bien la pluie et les tirs dans ces jeux.** S'il classe mal la cible chez nous, la moitié « mieux notés » rapportera peu, comme dans EDANSA. La moitié au hasard limite alors la perte.
3. **La cible y est rare partout.** Chez nous, elle est peut-être absente de la plupart des lieux.
4. **L'étiquette publique n'hésite jamais.** Une oreille se trompe et doute, surtout sur les sons faibles.
5. **La réponse dépend peu du réglage de la tête** : avec C = 0,1 au lieu de 0,001 (10 répétitions), la recette reste la seule à donner un meilleur modèle dans cinq cas sur six.
6. **Un critère a été corrigé en route.** Avec 20 répétitions, la fréquence était trop bruitée pour être jugée. Elle a été rejouée 1 000 fois, au même seuil. Cinq contrôles ont été ajoutés après relecture : la formule de la file du kit, les vrais plans des files prêtes, l'AP sans ESC-50, la suite des cent premières écoutes, et cette suite jugée jeu par jeu. Le détail est à la fin de `PROTOCOLE.md`.
7. **La suite des cent premières n'est départagée que par un terrain**, le Belize, et la perte « ailleurs » y vient surtout d'un jeu jugé, savane. Les deux terrains de pluie n'ont presque plus d'exemples à trouver après 200 écoutes. Un seul réglage de la tête a été essayé au-delà de 100 écoutes (C = 0,001).

**Terrains secondaires et kwata.** Dans savane et hardRain, la recette trouve 9 à 15 fois plus d'exemples que le hasard et gagne 0,03 à 0,25 d'AP ailleurs. Pour le kwata, elle en trouve 5 à 20 fois plus, mais ces chiffres ne sont qu'indicatifs : 140 fichiers, des étiquettes posées sur des fichiers entiers, et des sons que Perch a déjà appris. Perch tel quel y reste devant la tête (0,76 et 0,85 contre 0,42 à 0,78).

## Rejouer

```
uv run --no-sync python scripts/ecoute_guidee/simuler.py --terrain belize                      # 40 essais, moins de 9 minutes par terrain
uv run --no-sync python scripts/ecoute_guidee/simuler.py --terrain belize --frequences 1000    # 1 à 4 minutes
uv run --no-sync python scripts/ecoute_guidee/simuler.py --terrain belize --C 0.1 --paliers 100 --repetitions 10
uv run --no-sync python scripts/ecoute_guidee/simuler.py --terrain belize --controle            # plans des files prêtes, AP sans ESC-50
uv run --no-sync python scripts/ecoute_guidee/simuler.py --terrain belize --frequence-kit 200   # 1 à 2 minutes
uv run --no-sync python scripts/ecoute_guidee/simuler.py --terrain belize --suite               # après les cent premières, moins de 9 minutes
uv run --no-sync python scripts/ecoute_guidee/resumer.py
```

Les terrains sont `belize`, `coarsesoundnet`, `edansa`, `savane`, `hardrain`, `tierstimmenarchiv` et `inaturalist` ; les cinq commandes suivantes ne servent qu'aux trois premiers. Il faut avoir lancé `scripts/banc_projets/extraire_projets.py`. Un essai déjà écrit n'est pas refait. Tableaux dans `resultats/` ; `suite.csv` donne la part des exemples déjà trouvés, `suite_par_jeu.csv` l'AP sur chaque jeu jugé et sans lui.
