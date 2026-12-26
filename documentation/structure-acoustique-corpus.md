# Structure acoustique du corpus d'A. blanci

Étude ouverte le 14/12/2026, à la demande de Léonard. État : **points 1, 2, 5 et 7 faits (5 et 7 le 24/12/2026) ; points 3, 4 et 6 à venir.**

## Pourquoi cette étude

Le premier plan d'annotation tenait le site RNRT à l'écart pour vérifier que le détecteur marche sur un site jamais vu. RNRT n'a donné aucun positif (83 enregistrements écoutés sur 32 points d'écoute) : rien n'a été mesuré. Avant de refaire un plan, on veut savoir ce qui fait que deux enregistrements se ressemblent pour l'encodeur. Si deux enregistrements qui se ressemblent sont l'un dans l'entraînement et l'autre dans le test, le test est trop facile et le score est flatteur.

Sept questions :

1. À quelle échelle les fenêtres se ressemblent-elles : la campagne de pose, le point d'écoute, le jour, l'enregistrement ? **(fait)**
2. Les plus proches voisines d'une fenêtre viennent-elles du même enregistrement, du même point, du même site ? Avec le cas d'école de la pluie. **(fait)**
3. Peut-on deviner le site d'un point d'écoute jamais vu ? RNRT se confond-il avec Trésor ?
4. L'enregistreur laisse-t-il une trace, indépendamment du lieu ?
5. De combien le score du détecteur baisse-t-il quand on tient à l'écart un enregistrement, puis un point, puis une campagne entière ? **(fait)**
6. Les cartes, pour illustrer seulement.
7. Le test est-il aussi loin de l'entraînement que le terrain l'est ? **(fait)**

## Vocabulaire

- **Campagne de pose** : un lot d'enregistreurs posés en même temps sur un site, une semaine environ en 2026. C'est la forme des données futures (Léonard, 14/12) et l'unité qu'on tiendra à l'écart. Les trois sites de 2023, enregistrés un an chacun, comptent pour une campagne chacun.
- **Point d'écoute** : un enregistreur dans une campagne. Un enregistreur revenu sur le même site à une autre période compte pour un autre point, parce que rien ne dit qu'il est au même emplacement.
- **Fenêtre** : le morceau de son que l'encodeur transforme en un vecteur, l'embedding (5 s pour Perch 2.0, 3 s pour BirdNET).
- **Variance** : la dispersion des embeddings autour de leur moyenne. Tous les embeddings sont ramenés à la norme 1 avant le calcul.

## Données

Population : les enregistrements de 2023 et de 2026 gardés par le contrôle qualité et présents dans les trois stocks d'embeddings, soit 107 266 enregistrements, 199 points d'écoute, 12 campagnes (`resultats/campagnes.csv`).

| Campagne | Dates | Points d'écoute | Enregistrements |
|---|---|---|---|
| CDR | 21 au 28/12/2025 | 28 | 4 862 |
| Patawa Ouest | 30/12/2025 au 04/01/2026 | 8 | 1 098 |
| Mataroni, janvier | 06 au 13/01/2026 | 71 | 12 974 |
| RNRT | 09 au 16/02/2026 | 40 | 7 279 |
| Pai | 11 au 26/02/2026 | 10 | 3 963 |
| Gabaret, février | 12 au 26/02/2026 | 7 | 2 542 |
| Patawa Est | 20/02 au 03/03/2026 | 9 | 2 621 |
| Gabaret, mars-avril | 25/03 au 15/04/2026 | 3 | 1 624 |
| Mataroni, mai | 19 au 28/05/2026 | 15 | 3 549 |
| Kaw 2023 | 13/11/2023 au 27/11/2024 | 3 | 22 651 |
| Molokoï 2023 | 14/11/2023 au 26/11/2024 | 3 | 20 998 |
| Trésor 2023 | 08/11/2023 au 27/11/2024 | 2 | 23 105 |

Échantillon (`scripts/structure_acoustique/tirage.py`, graine 2026) : 40 enregistrements par point d'écoute en 2026, 30 par point et par mois en 2023, répartis sur les jours et les tranches horaires ; 4 fenêtres par enregistrement, à 5 s au moins l'une de l'autre pour qu'elles ne se chevauchent pas. Soit 9 921 enregistrements et 39 684 fenêtres, les mêmes pour les trois encodeurs.

- **Pourquoi le même nombre par point** : 62 % des enregistrements viennent de 8 points de 2023 ; un tirage proportionnel mesurerait surtout 2023.
- **Pourquoi pas plus** : la précision est bornée par le nombre de points (199) et de campagnes (12), pas par le nombre de fenêtres.
- **Encodeurs** : Perch 2.0 (`perch_v2-bacpipe1.3.5`), BirdNET 2.4 (`birdnet-bacpipe1.3.5`), BirdNET 3.0.1 (`birdnet_v3_0-3.0.1`).

### Le marqueur de pluie

La base n'a aucun drapeau de pluie. Le marqueur est le logit « Rain » de Perch 2.0, calculé sur tout le corpus. Ce qu'on sait de sa fiabilité est dans `documentation/biblio/notes/logit-pluie-perch/notes.md` : personne ne l'a évalué, ni ses auteurs ni des tiers.

Nos données montrent qu'il ne mesure pas que la pluie. Son niveau habituel change d'une campagne à l'autre : médiane de 1,1 à Gabaret en février, 1,4 à Pai, 5,5 à RNRT, alors que ces trois campagnes se recouvrent en février. Sur leurs cinq jours communs, les médianes sont de 1,2, 1,4 et 5,2 (1 260 enregistrements de l'échantillon équilibré : 104 à Gabaret, 132 à Pai, 1 024 à RNRT) : les dates n'expliquent donc pas l'écart. La règle est donc relative au point d'écoute : un enregistrement est « sous la pluie » si son logit médian dépasse le quantile 95 % du corpus (6,88) et dépasse d'au moins 1,5 la médiane de son point ; il est « au calme » s'il est à la médiane de son point ou en dessous ; « entre les deux » sinon. Avec cette règle, 3 % des fenêtres de l'échantillon sont sous la pluie (1 252 sur 39 684).

## Point 1 : à quelle échelle les fenêtres se ressemblent-elles ?

### Méthode

Les fenêtres sont rangées dans des boîtes emboîtées : une campagne contient des points d'écoute, un point contient des jours, un jour contient des enregistrements, un enregistrement contient des fenêtres. On partage la variance totale en cinq parts, une par niveau, qui font 100 %.

- **Calcul** (`partition.py`, fonctions `point_statistics` et `components`) : pour chaque niveau, on mesure l'écart moyen entre deux fenêtres qui partagent ce niveau sans partager le suivant (par exemple même point, jours différents). Les différences de proche en proche donnent la part de chaque niveau. C'est l'estimateur des moments d'un modèle emboîté à effets aléatoires (Searle, Casella et McCulloch, *Variance Components*, 1992).
- **Pourquoi pas la somme des carrés de `variance_partition`** : elle gonfle les niveaux fins, parce que la moyenne de 4 fenêtres garde un quart de leur dispersion. Elle est donnée à côté (`part_brute` dans `resultats/point1_parts.csv`) pour comparer avec les chiffres d'avant.
- **Poids** : chaque campagne pèse autant, et chaque point autant dans sa campagne.
- **Intervalles à 95 %** : tirage avec remise des points d'écoute dans chaque campagne, 1 000 tirages. Les campagnes, elles, sont fixes : l'intervalle ne dit pas ce que donneraient d'autres campagnes.
- **Heure et pluie** : part de la variance expliquée par la tranche horaire (5 tranches de 3 h) et par la pluie (3 classes), sur tout l'échantillon puis à point d'écoute égal (`factor_share`).
- **Tests** : `tests/structure_acoustique/test_partition.py`, sur des données simulées dont on connaît les parts.

### Résultats

![Part de la variance des embeddings à chaque niveau](structure-acoustique/figures/point1_partition.png)

Campagnes de 2026 (9 campagnes, 191 points d'écoute, 7 611 enregistrements, 30 444 fenêtres). Part de la variance en %, intervalle à 95 % entre crochets :

| Niveau | Perch 2.0 | BirdNET 2.4 | BirdNET 3.0.1 |
|---|---|---|---|
| Campagne | 15 [12 ; 18] | 14 [12 ; 16] | 15 [12 ; 18] |
| Point d'écoute | 14 [11 ; 18] | 9 [4 ; 14] | 7 [2 ; 11] |
| Jour | 8 [5 ; 11] | 16 [10 ; 23] | 7 [4 ; 10] |
| Enregistrement | 34 [28 ; 38] | 28 [22 ; 34] | 26 [21 ; 30] |
| Fenêtre | 29 [28 ; 31] | 33 [31 ; 35] | 46 [43 ; 49] |

Avec les trois poses de 2023 (12 campagnes, 199 points, 39 684 fenêtres) :

| Niveau | Perch 2.0 | BirdNET 2.4 | BirdNET 3.0.1 |
|---|---|---|---|
| Campagne | 13 [11 ; 17] | 12 [11 ; 17] | 12 [11 ; 16] |
| Point d'écoute | 9 [4 ; 15] | 5 [−2 ; 9] | 4 [−4 ; 11] |
| Jour | 16 [12 ; 21] | 20 [11 ; 29] | 15 [9 ; 20] |
| Enregistrement | 34 [30 ; 38] | 30 [23 ; 36] | 25 [21 ; 30] |
| Fenêtre | 28 [23 ; 31] | 33 [31 ; 35] | 44 [37 ; 48] |

Part de la variance expliquée par l'heure et par la pluie, campagnes de 2026, en % :

| Facteur | Perch 2.0 | BirdNET 2.4 | BirdNET 3.0.1 |
|---|---|---|---|
| Tranche horaire, sur tout l'échantillon | 2,7 [2,5 ; 3,2] | 3,1 [2,9 ; 3,5] | 1,9 [1,7 ; 2,3] |
| Tranche horaire, à point égal | 3,9 [3,7 ; 4,4] | 4,2 [4,0 ; 4,5] | 2,6 [2,3 ; 2,9] |
| Pluie, sur tout l'échantillon | 3,1 [2,7 ; 3,6] | 2,2 [2,0 ; 2,6] | 3,0 [2,6 ; 3,5] |
| Pluie, à point égal | 4,2 [3,9 ; 4,6] | 2,9 [2,6 ; 3,4] | 3,7 [3,3 ; 4,2] |

Sans une campagne, à tour de rôle (`resultats/point1_sans_campagne.csv`, tout le corpus) : la part « campagne » reste entre 11 % et 14 % pour les trois encodeurs. Aucune campagne ne la porte à elle seule.

### Ce qu'on peut dire

- **La campagne pèse 12 à 15 % de la variance, pour les trois encodeurs.** Deux fenêtres de deux campagnes différentes sont en moyenne plus éloignées que deux fenêtres d'une même campagne. Tenir une campagne à l'écart retire donc une ressemblance réelle entre l'entraînement et le test.
- **Le point d'écoute ajoute 7 à 14 % en 2026, selon l'encodeur.** Pour Perch 2.0, le point pèse autant que la campagne (14 % et 15 %). Pour les deux BirdNET, il pèse moins (9 % et 7 %), avec des intervalles larges.
- **Campagne et point font ensemble 21 à 29 % de la variance en 2026.** Les 71 à 79 % restants sont à l'intérieur d'un point d'écoute : d'un jour à l'autre, d'un enregistrement à l'autre, d'une fenêtre à l'autre.
- **L'enregistrement est un niveau fort : 26 à 34 %.** Deux fenêtres d'un même enregistrement de 2 min se ressemblent plus que deux fenêtres du même point prises à deux moments de la journée. Elles ne sont pas des doublons pour autant : la part « fenêtre » (29 à 46 %) est ce qui les sépare encore.
- **L'heure et la pluie expliquent peu de variance : 2 à 4 % chacune,** même à point égal.
- **Ce qui dépend de l'encodeur** : la part « fenêtre » (29 % pour Perch 2.0, 46 % pour BirdNET 3.0.1) et la part « point ». La part « campagne » n'en dépend pas.

### Ce qu'on ne peut pas dire

- **Que la campagne suffit comme découpage, ou qu'elle est nécessaire.** Ce partage décrit le paysage sonore, pas le chant d'A. blanci, qui occupe 2 à 3 % d'une fenêtre. Il dit où est la ressemblance, pas ce qu'elle coûte au détecteur : c'est le point 5.
- **Ce que vaut une campagne « en général ».** Neuf campagnes en 2026, douze en tout : l'intervalle est calculé à campagnes fixes.
- **Ce qui, dans une campagne, vient du lieu ou de la période.** Chaque campagne a son site et ses dates ; c'est la forme des données, et les points 2 à 4 chercheront à séparer les deux là où le corpus le permet (trois campagnes qui se recouvrent en février, deux passages à Mataroni et à Gabaret).
- **Rien de solide sur 2023 seul.** Avec 3 sites et 8 points, les parts de 2023 ont des intervalles qui couvrent zéro (campagne : 1 % [−13 ; 14] pour Perch 2.0) ; elles sont dans `resultats/point1_parts.csv` et ne sont pas commentées. De plus, en 2023 le « jour » contient la saison : la variance expliquée par le mois y est de 9 à 12 %.
- **Que la pluie compte peu.** Sa part est faible d'abord parce qu'elle est rare (3 % des fenêtres) : un facteur rare explique peu de variance même s'il déplace beaucoup les fenêtres concernées. Le cas d'école du point 2 mesure ce déplacement. Le marqueur lui-même n'est pas validé, et pour Perch 2.0 il vient du même réseau que les embeddings.
- **Que le « jour » est bien séparé de l'« enregistrement » avec les poses de 2023.** En 2023, l'échantillon a environ un enregistrement par jour et par point ; les deux niveaux s'y distinguent mal. Le tableau de 2026 seul est le plus sûr.

### Pour le découpage entraînement / test (à lire avec le point 5)

Ce que deux fenêtres séparées entre entraînement et test ont encore en commun, en % de la variance de 2026 (somme des niveaux qu'elles partagent) :

| Folds tirés par | Elles peuvent partager | Perch 2.0 | BirdNET 2.4 | BirdNET 3.0.1 |
|---|---|---|---|---|
| fenêtre | le même enregistrement | 71 | 67 | 54 |
| enregistrement | le même jour au même point | 37 | 38 | 28 |
| point d'écoute | la même campagne | 15 | 14 | 15 |
| campagne | rien de mesuré ici | 0 | 0 | 0 |

- Ne pas tirer les folds par fenêtre ni par enregistrement.
- Tirer par point retire plus de la moitié de ce qui reste avec des folds par enregistrement pour Perch 2.0 et BirdNET 2.4, et près de la moitié pour BirdNET 3.0.1 ; tirer par campagne retire les 14 à 15 % restants.

Correction du 17/12/2026 : la première version de cette section disait que les 62 à 72 % des niveaux « enregistrement » et « fenêtre » étaient partagés par les fenêtres d'un même enregistrement. C'était faux : la part « fenêtre » est justement ce qui n'est pas partagé. La conclusion sur les folds ne change pas, le tableau ci-dessus donne les bons chiffres.

## Point 2 : d'où viennent les plus proches voisines d'une fenêtre ?

### Méthode

Pour chaque fenêtre de l'échantillon équilibré, on cherche les 10 fenêtres les plus ressemblantes (cosinus, dans l'espace d'origine de l'encodeur, sans réduction) et on regarde d'où elles viennent. On compare à ce que donnerait le hasard : la part de chaque origine parmi toutes les fenêtres candidates.

- **Effectif** : toutes les fenêtres servent de requête, 30 444 pour 2026 et 39 684 avec 2023 (le plan en prévoyait 2 000 ; le calcul complet supprime l'aléa de ce tirage).
- **Candidates écartées** : aucune, puis celles du même enregistrement, puis toutes celles du même point d'écoute. On voit ainsi quel niveau attire encore quand le précédent n'est plus disponible.
- **Moyenne et intervalle** : comme au point 1, chaque campagne pèse autant et chaque point autant dans sa campagne ; intervalle à 95 % par tirage avec remise des points, 1 000 tirages, campagnes fixes.
- **Contrôle** : k = 1 et k = 50 donnent le même ordre des origines (`resultats/point2_voisins.csv`).

**Cas d'école de la pluie.** On prend un enregistrement sous la pluie et on demande à quoi il ressemble le plus : au même point d'écoute au calme, ou à un autre site sous la pluie ? La ressemblance de deux enregistrements est le cosinus moyen de leurs 4 fenêtres. Le résultat est une probabilité : 100 % veut dire que le même point gagne toujours, 0 % que l'autre site gagne toujours, 50 % qu'on ne peut pas les départager.

- **Effectif** : 303 paires « pluie, puis calme au même point », sur 90 points et 12 campagnes. 43 sont à 30 min après la pluie, 199 à 30 min avant, 61 à 60 min après. La pluie retombe rarement au niveau habituel en 30 min, il a fallu élargir.
- **Concurrents** : 1 530 enregistrements sous la pluie, 200 au plus par campagne, pris sur les autres sites ; chaque autre site pèse autant.

### Résultats : les voisines

![Origine des 10 plus proches voisines](structure-acoustique/figures/point2_voisins.png)

Part des 10 plus proches voisines, campagnes de 2026, même enregistrement écarté, en % :

| Origine | Perch 2.0 | BirdNET 2.4 | BirdNET 3.0.1 | Au hasard |
|---|---|---|---|---|
| Même point, même jour | 11 [10 ; 12] | 12 [11 ; 13] | 3 [3 ; 4] | 0,05 |
| Même point, autre jour | 35 [33 ; 36] | 37 [35 ; 39] | 14 [13 ; 15] | 0,5 |
| Même campagne, autre point | 21 [20 ; 22] | 20 [20 ; 21] | 24 [23 ; 25] | 11 |
| Même site, autre campagne | 5 [4 ; 5] | 4 [4 ; 5] | 6 [6 ; 7] | 6 |
| Autre site | 29 [27 ; 31] | 27 [25 ; 28] | 52 [50 ; 54] | 83 |

Quand tout le même point d'écoute est écarté, la même campagne fournit 40 % des voisines pour Perch 2.0 et BirdNET 2.4 et 30 % pour BirdNET 3.0.1, contre 11 % au hasard.

Sites visités deux fois, part des voisines qui viennent de l'autre passage, en %, la campagne de la fenêtre écartée (`resultats/point2_controles.csv`) :

| Campagne | Perch 2.0 | BirdNET 2.4 | BirdNET 3.0.1 | Au hasard |
|---|---|---|---|---|
| Mataroni, janvier (71 points) | 40 [37 ; 43] | 36 [34 ; 38] | 32 [29 ; 35] | 13 |
| Mataroni, mai (15 points) | 82 [79 ; 85] | 79 [75 ; 83] | 76 [74 ; 79] | 41 |
| Gabaret, février (7 points) | 1,8 [1,0 ; 2,4] | 1,7 [0,9 ; 2,5] | 1,4 [0,9 ; 1,9] | 1,6 |
| Gabaret, mars-avril (3 points) | 7,7 [6,9 ; 8,2] | 6,0 [5,0 ; 7,1] | 3,8 [2,2 ; 5,8] | 3,7 |

Ce tableau remplace, depuis le 25/12/2026, celui du 17/12/2026 : la campagne de la fenêtre y restait candidate et cachait la différence entre les autres campagnes. Elle prenait de 5 à 82 % des voisines selon la campagne et l'encodeur, et 67 à 82 % pour Mataroni de janvier. Le hasard est maintenant calculé sur les mêmes candidates que les voisines. La ligne « Même site, autre campagne » du tableau précédent garde ce défaut : elle ne dit pas si l'autre passage attire.

Combien de fois plus souvent qu'au hasard chaque autre campagne est choisie, Perch 2.0 / BirdNET 2.4 / BirdNET 3.0.1 (1 : comme au hasard ; en gras, l'autre passage sur le même site) :

| Voisines venues de… | Mataroni, janvier | Mataroni, mai | Gabaret, février | Gabaret, mars-avril |
|---|---|---|---|---|
| Mataroni, janvier | écartée | **2,0 / 1,9 / 1,9** | 1,6 / 1,6 / 1,7 | 0,9 / 1,0 / 1,3 |
| Mataroni, mai | **3,2 / 2,9 / 2,6** | écartée | 1,6 / 1,3 / 1,7 | 2,6 / 2,4 / 2,0 |
| Gabaret, février | 3,8 / 3,8 / 3,5 | 1,5 / 1,2 / 1,7 | écartée | **2,1 / 1,6 / 1,0** |
| Gabaret, mars-avril | 1,0 / 0,7 / 1,7 | 1,5 / 2,1 / 1,7 | **1,1 / 1,1 / 0,9** | écartée |
| Pai | 2,9 / 3,2 / 2,5 | 1,4 / 1,5 / 1,6 | 4,0 / 4,6 / 2,6 | 6,1 / 6,0 / 2,4 |
| CDR | 0,1 / 0,2 / 0,2 | 0,0 / 0,1 / 0,1 | 0,0 / 0,1 / 0,1 | 0,1 / 0,1 / 0,4 |
| RNRT | 0,2 / 0,2 / 0,3 | 0,0 / 0,1 / 0,1 | 0,0 / 0,0 / 0,1 | 0,1 / 0,1 / 0,3 |
| Patawa Est | 0,2 / 0,3 / 0,5 | 0,0 / 0,0 / 0,1 | 0,0 / 0,1 / 0,1 | 0,1 / 0,1 / 0,6 |
| Patawa Ouest | 0,1 / 0,1 / 0,3 | 0,1 / 0,1 / 0,1 | 0,0 / 0,0 / 0,1 | 0,0 / 0,0 / 0,5 |

### Résultats : le cas d'école de la pluie

![Cas d'école de la pluie](structure-acoustique/figures/point2_pluie.png)

Probabilité que le même point d'écoute ressemble plus à la pluie qu'un autre site sous la pluie, en % :

| Même point d'écoute… | Paires | Perch 2.0 | BirdNET 2.4 | BirdNET 3.0.1 |
|---|---|---|---|---|
| au calme, tous délais | 303 | 11 [8 ; 14] | 17 [13 ; 21] | 4 [3 ; 6] |
| au calme, 30 min après | 43 | 20 [12 ; 29] | 31 [23 ; 39] | 8 [5 ; 11] |
| sous la pluie, 30 à 60 min avant ou après | 669 | 99 [98 ; 99] | 99 [99 ; 99] | 82 [80 ; 84] |
| sous la pluie, un autre jour | 1 441 | 92 [90 ; 94] | 92 [89 ; 95] | 74 [72 ; 77] |

À tranche horaire égale, les chiffres bougent d'un point au plus. Face à un autre site **au calme**, le même point au calme ne gagne que 60 %, 60 % et 50 % du temps : une fois la pluie retirée, presque plus rien ne relie l'enregistrement pluvieux à son point.

### Ce qu'on peut dire

- **La pluie l'emporte sur le lieu.** Une pluie ressemble plus à une pluie d'un autre site qu'au même point au calme, dans 83 à 96 % des cas selon l'encodeur.
- **Le lieu ne disparaît pas sous la pluie.** À météo égale, même un autre jour, le même point gagne dans 92 % des cas (74 % pour BirdNET 3.0.1). Les deux effets existent ; la pluie est le plus fort.
- **Le point d'écoute attire bien plus que la campagne.** Il fournit 45 à 49 % des voisines pour Perch 2.0 et BirdNET 2.4, 17 % pour BirdNET 3.0.1, alors que le hasard en donnerait 0,5 %. Tirer les folds par enregistrement laisse donc dans l'entraînement des fenêtres très proches de celles du test.
- **La campagne attire encore quand le point est écarté** : 3 à 4 fois plus que le hasard. Tirer les folds par point laisse une ressemblance, moins forte, entre entraînement et test.
- **À Mataroni, l'autre passage est choisi 2 à 3 fois plus que le hasard.** Mais pour Mataroni de janvier, Gabaret de février et Pai le sont autant (2,5 à 3,8 fois) : on ne peut pas dire que c'est le lieu lui-même qui se retrouve. À Gabaret, rien de clair (7 et 3 points d'écoute) : c'est Pai qui attire le plus.
- **Les deux passages de Mataroni ne sont pas indépendants.** Il ne faut pas en mettre un dans l'entraînement et l'autre dans le test comme s'ils étaient étrangers l'un à l'autre.
- **Les campagnes revisitées ressemblent surtout à un même groupe** : Mataroni, Gabaret et Pai d'un côté ; CDR, RNRT et les deux Patawa de l'autre, choisis au plus 0,6 fois ce que donnerait le hasard.
- **BirdNET 3.0.1 retient moins le lieu que les deux autres**, et réagit plus fortement à la pluie.

### Ce qu'on ne peut pas dire

- **Que ce sont de vraies pluies.** Le marqueur est le logit « Rain » de Perch 2.0, jamais validé à l'oreille ici. Pour Perch 2.0 le résultat est en partie circulaire : le tri et les embeddings viennent du même réseau. Les deux BirdNET, qui n'ont pas servi au tri, donnent le même sens.
- **Ce que donne le cas exact demandé (30 min après) avec précision.** Il n'y a que 43 paires, sur 25 points et 7 campagnes ; le sens est le même, l'intervalle est large.
- **Que le lieu compte, ou qu'il ne compte pas, d'un passage à l'autre.** Deux sites seulement sont revisités, et on ne sait pas si les enregistreurs sont revenus aux mêmes emplacements.
- **Que ces proportions valent pour le corpus entier.** L'échantillon a 4 fenêtres par enregistrement et 40 enregistrements par point : avec tout le corpus, les voisines du même point seraient plus nombreuses encore. C'est l'écart au hasard qui se lit, pas la part elle-même.
- **Ce que cela coûte au détecteur.** C'est le point 5.

## Point 5 : de combien le score baisse-t-il quand on écarte plus de l'entraînement ?

### Méthode

On juge toujours les mêmes extraits de 30 s, avec la même tête (régression logistique du kit, C = 0,001). Seul change ce que l'entraînement a le droit de contenir : tout sauf l'enregistrement jugé, puis rien de son point d'écoute, puis rien de sa campagne, puis rien de sa forêt.

- **Données** : les extraits écoutés des lots 1, 2 et de test_v1, réunis (dernière version de chaque écoute, A. blanci sûr). C'est une étude de méthode : aucun modèle n'en sort, aucun réglage n'y est choisi.
- **Campagnes jugées** : les quatre qui ont assez de positifs. Mataroni de janvier (35 extraits positifs, 28 enregistrements, 18 points d'écoute), Kaw 2023 (20, 17 et 2), Molokoï 2023 (41, 29 et 2), Trésor 2023 (39 ou 40 selon l'encodeur, 19 et 2).
- **Forêts** : Mataroni, Molokoï, et le continuum de Kaw (Kaw, Trésor, RNRT, Patawa Est, Patawa Ouest, CDR).
- **Témoin** : écarter plus, c'est aussi apprendre sur moins. Le témoin écarte seulement le point d'écoute, mais retire au hasard autant d'enregistrements positifs et négatifs que le niveau comparé. L'écart au témoin est ce que coûte l'éloignement lui-même.
- **Mesure** : AP des extraits, moyenne des quatre campagnes. Plis et retraits au hasard refaits 5 fois. Intervalles à 95 % par 300 tirages avec remise des enregistrements, les mêmes pour tous les niveaux.

### Résultats

![AP selon ce qu'on écarte de l'entraînement](structure-acoustique/figures/point5_ecart.png)

Écarts d'AP, en points (100 points = 1), intervalle à 95 % entre crochets (`resultats/point5_ecarts.csv`) :

| Écart | Perch 2.0 | BirdNET 2.4 | BirdNET 3.0.1 |
|---|---|---|---|
| Point d'écoute contre enregistrement | −0,4 [−2,3 ; 1,6] | −1,1 [−3,3 ; 0,8] | 0,0 [−0,8 ; 0,7] |
| Campagne contre point d'écoute | −2,1 [−4,4 ; −0,4] | −5,7 [−11,0 ; −1,4] | 0,1 [−1,3 ; 1,9] |
| Campagne contre témoin de même taille | −1,2 [−3,8 ; 1,0] | −5,7 [−11,4 ; −0,9] | 0,2 [−1,5 ; 2,2] |
| Forêt contre campagne | −1,0 [−2,3 ; 0,4] | −1,3 [−3,7 ; 0,7] | −1,1 [−3,6 ; 0,8] |
| Forêt contre enregistrement | −3,5 [−6,3 ; −0,8] | −8,1 [−14,4 ; −2,6] | −1,0 [−3,7 ; 1,0] |

Le même écart, campagne contre point d'écoute, campagne par campagne :

| Campagne jugée | Points d'écoute positifs | Perch 2.0 | BirdNET 2.4 | BirdNET 3.0.1 |
|---|---|---|---|---|
| Mataroni, janvier 2026 | 18 | −3,6 [−7,7 ; 0,5] | −21,8 [−40,2 ; −6,9] | 2,4 [−0,8 ; 6,9] |
| Trésor 2023 | 2 | −0,6 [−7,6 ; 3,6] | −3,4 [−12,8 ; 1,4] | −0,3 [−4,0 ; 4,9] |
| Kaw 2023 | 2 | −2,9 [−5,9 ; −0,1] | 2,0 [−1,8 ; 6,3] | −0,2 [−1,8 ; 1,0] |
| Molokoï 2023 | 2 | −1,2 [−3,3 ; 0,4] | 0,3 [−1,6 ; 2,2] | −1,4 [−3,8 ; 0,7] |

Pour BirdNET 2.4, la baisse moyenne de 6 points tient à Mataroni (−22, l'AP passe de 0,74 à 0,52) ; elle est de −3 à Trésor et nulle ou positive à Kaw et Molokoï. Sans Mataroni, la moyenne est de −0,4.

### Ce qu'on peut dire

- **Écarter le point d'écoute ne coûte presque rien** (1 point au plus, aucun écart net), alors que le point 2 montrait que le point d'écoute fournit beaucoup de voisines. Les fenêtres se ressemblent par leur fond sonore, et la tête ne s'appuie pas beaucoup dessus.
- **La campagne peut compter, selon l'encodeur.** Pour BirdNET 2.4, l'écart est net à Mataroni, même à taille d'entraînement égale : là, c'est bien l'éloignement qui coûte. Une seule campagne sur quatre montre l'effet : on ne sait pas s'il se reproduira. L'écart est petit pour Perch 2.0, et une partie vient du nombre d'exemples. Il n'est pas visible pour BirdNET 3.0.1.
- **Pour choisir un encodeur, il faut donc écarter des campagnes entières.** Des folds par point d'écoute cacheraient la baisse de BirdNET 2.4 à Mataroni.

### Ce qu'on ne peut pas dire

- **Que BirdNET 3.0.1 ne perdra rien dans une forêt nouvelle.** Quatre campagnes seulement, dont trois de 2023. Les intervalles retirent au sort des enregistrements, pas des lieux : ils ne disent rien d'autres points d'écoute ni d'autres campagnes, et sont donc trop étroits pour cette question.
- **Que BirdNET 2.4 perd 6 points sur toute campagne nouvelle, ni qu'il ne perd rien ailleurs qu'à Mataroni.** Mataroni est la seule campagne de 2026 jugée, et la seule qui a plus de 2 points d'écoute positifs (18). Avec 2 points positifs par campagne, l'écart est mal mesuré à Kaw, Molokoï et Trésor.
- **La différence entre campagne et forêt** repose sur Kaw et Trésor seulement : pour Mataroni et Molokoï, aucune autre campagne écoutée n'est dans la même forêt.
- **Que l'ordre vaut pour une autre tête.** Avec une régularisation dix fois plus faible (C = 0,01, Perch 2.0 seulement), le sens est le même : −2,9 pour la campagne, −5,6 de l'enregistrement à la forêt.

## Point 7 : le test est-il aussi loin de l'entraînement que le terrain l'est ?

### Méthode

La distance d'une fenêtre à l'entraînement est 1 − cosinus avec sa plus proche voisine parmi les fenêtres écoutées des lots 1 et 2. On compare les distances du test et du corpus non annoté.

- **Test** : 8 fenêtres au plus par enregistrement de test_v1, soit 1 941 à 1 944 fenêtres sur 59 points d'écoute. Chacune compte à l'inverse de sa probabilité de tirage.
- **Corpus** : l'échantillon équilibré du point 1, sans les enregistrements écoutés (39 184 fenêtres, 181 points d'écoute), repondéré pour redonner à chaque point d'écoute, mois et tranche horaire son poids réel. 0,5 % du corpus est dans une cellule sans tirage, donc perdu. Un point d'écoute est ici celui de la partition : un micro revenu au même site compte pour un seul point, d'où 181 et non 199.
- **Résultat** : la chance qu'une fenêtre du corpus soit plus loin de l'entraînement qu'une fenêtre du test. 50 % : même éloignement. Au-dessus : le test est trop facile. Intervalle à 95 % par 500 tirages avec remise des points d'écoute.
- **Couverture** : une fenêtre du corpus n'est « pas couverte » si sa plus proche voisine dans le test est plus loin que pour 95 % des fenêtres du test entre elles, d'un point d'écoute à l'autre. Par construction, 5 % est la valeur attendue pour un corpus semblable au test.
- **Contrôle** : la moyenne des 10 plus proches voisines donne les mêmes résultats (`resultats/point7_eloignement.csv`).

### Résultats

![Le terrain est-il plus loin de l'entraînement que le test ?](structure-acoustique/figures/point7_eloignement.png)

| Terrain comparé au test | Perch 2.0 | BirdNET 2.4 | BirdNET 3.0.1 |
|---|---|---|---|
| Tout le corpus | 40 [34 ; 52] | 42 [29 ; 61] | 49 [39 ; 66] |
| Points d'écoute jamais appris, 2026 | 50 [45 ; 56] | 58 [51 ; 65] | 61 [53 ; 68] |
| Points d'écoute jamais appris, 2023 | 50 [41 ; 60] | 51 [32 ; 69] | 53 [39 ; 68] |

Part du corpus que le test ne couvre pas, en % (`resultats/point7_couverture.csv`) :

| Partie du corpus | Perch 2.0 | BirdNET 2.4 | BirdNET 3.0.1 |
|---|---|---|---|
| Tout | 4,3 | 6,6 | 6,7 |
| Trésor 2023 (la plus mal couverte pour les deux BirdNET) | 7,7 | 11,3 | 10,4 |
| CDR (la plus mal couverte pour Perch 2.0) | 10,5 | 5,1 | 7,4 |
| Juillet à octobre | 5,9 | 10,2 | 9,8 |
| Sous la pluie | 1,2 | 0,9 | 1,1 |

Composition, en % des enregistrements (`resultats/point7_composition.csv`) :

| | Corpus | Test, brut | Test, corrigé du tirage | Entraînement |
|---|---|---|---|---|
| Campagnes sans aucune écoute de test (Gabaret deux fois, Pai, Mataroni en mai) | 10,9 | 0 | 0 | 0 |
| Sous la pluie | 3,7 | 0,8 | 1,1 | 2,6 |
| Milieu de journée (9 h à 15 h) | 42 | 15 | 41 | 13 |
| Juillet à octobre | 20 | 9 | 25 | 11 |

### Ce qu'on peut dire

- **Dans l'ensemble, aucun écart n'est démontré entre le test et le terrain.** Les intervalles contiennent 50 % pour les trois encodeurs, mais ils sont trop larges (29 à 66 %) pour conclure à l'égalité.
- **En 2026, le test est un peu trop facile pour les deux BirdNET.** Les points d'écoute jamais appris sont plus loin de l'entraînement que ceux du test. Ils comprennent Gabaret et Pai, absents des deux jeux.
- **Peu d'ambiances manquent au test.** La part non couverte (4 à 7 %) est proche des 5 % attendus.
- **Les heures et les saisons sont là, une fois corrigées du tirage.** Les manques réels sont les quatre campagnes sans écoute.

### Ce qu'on ne peut pas dire

- **Que le test mesure bien le détecteur.** Une fenêtre qui ressemble au terrain par son fond sonore peut ne contenir aucun chant : le test manque de positifs, et c'est son vrai défaut ([jeux-entrainement-test-v2.md](jeux-entrainement-test-v2.md)).
- **Que la pluie est bien couverte.** Ses fenêtres ont une voisine dans le test, mais celui-ci n'a que 2 enregistrements marqués « pluie », et le marqueur n'est pas validé.
- **Ce que vaut une forêt nouvelle** : elle peut être plus loin que tout ce que contient ce corpus.

## Rejouer

```
uv run python scripts/structure_acoustique/tirage.py
uv run python scripts/structure_acoustique/extraire.py --encodeur perch_v2-bacpipe1.3.5
uv run python scripts/structure_acoustique/extraire.py --encodeur birdnet-bacpipe1.3.5
uv run python scripts/structure_acoustique/extraire.py --encodeur birdnet_v3_0-3.0.1
uv run python scripts/structure_acoustique/point1_variance.py
uv run python scripts/structure_acoustique/point2_voisins.py
uv run python scripts/structure_acoustique/figures.py
uv run python scripts/structure_acoustique/point5_ecart.py --encodeur perch_v2-bacpipe1.3.5
uv run python scripts/structure_acoustique/point5_ecart.py --encodeur birdnet-bacpipe1.3.5
uv run python scripts/structure_acoustique/point5_ecart.py --encodeur birdnet_v3_0-3.0.1
uv run python scripts/structure_acoustique/point5_ecart.py --encodeur perch_v2-bacpipe1.3.5 --c 0.01
uv run python scripts/structure_acoustique/point5_ecart.py --resume
uv run python scripts/structure_acoustique/point7_representativite.py
uv run python scripts/structure_acoustique/figures_points_5_7.py
```

Le disque des stocks (BLANCI_2025-26) doit être branché. La base et les stocks sont lus sans être modifiés. Le point 2 prend environ 25 minutes (3 minutes avec `--controles-seuls`, qui ne refait que `point2_controles.csv`), le point 5 environ 3 minutes par encodeur puis 6 minutes de résumé, le point 7 environ 4 minutes. L'extraction prend 3 à 8 minutes par encodeur et écrit dans `rapports/structure_acoustique/` (non versionné) ; les résultats sont dans `scripts/structure_acoustique/resultats/`.
