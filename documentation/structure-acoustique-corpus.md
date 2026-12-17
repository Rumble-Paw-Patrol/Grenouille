# Structure acoustique du corpus d'A. blanci

Étude ouverte le 14/12/2026, à la demande de Léonard. État : **points 1 et 2 faits ; points 3 à 7 à venir.**

## Pourquoi cette étude

Le premier plan d'annotation tenait le site RNRT à l'écart pour vérifier que le détecteur marche sur un site jamais vu. RNRT n'a donné aucun positif (83 enregistrements écoutés sur 32 points d'écoute) : rien n'a été mesuré. Avant de refaire un plan, on veut savoir ce qui fait que deux enregistrements se ressemblent pour l'encodeur. Si deux enregistrements qui se ressemblent sont l'un dans l'entraînement et l'autre dans le test, le test est trop facile et le score est flatteur.

Sept questions :

1. À quelle échelle les fenêtres se ressemblent-elles : la campagne de pose, le point d'écoute, le jour, l'enregistrement ? **(fait)**
2. Les plus proches voisines d'une fenêtre viennent-elles du même enregistrement, du même point, du même site ? Avec le cas d'école de la pluie. **(fait)**
3. Peut-on deviner le site d'un point d'écoute jamais vu ? RNRT se confond-il avec Trésor ?
4. L'enregistreur laisse-t-il une trace, indépendamment du lieu ?
5. De combien le score du détecteur baisse-t-il quand on tient à l'écart un enregistrement, puis un point, puis une campagne entière ?
6. Les cartes, pour illustrer seulement.
7. Le test est-il aussi loin de l'entraînement que le terrain l'est ?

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

Nos données montrent qu'il ne mesure pas que la pluie. Son niveau habituel change d'une campagne à l'autre : médiane de 1,1 à Gabaret en février, 1,4 à Pai, 5,5 à RNRT, alors que ces trois campagnes sont enregistrées les mêmes jours. La règle est donc relative au point d'écoute : un enregistrement est « sous la pluie » si son logit médian dépasse le quantile 95 % du corpus (6,88) et dépasse d'au moins 1,5 la médiane de son point ; il est « au calme » s'il est à la médiane de son point ou en dessous ; « entre les deux » sinon. Avec cette règle, 3 % des fenêtres de l'échantillon sont sous la pluie (1 252 sur 39 684).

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
- **Ce qui, dans une campagne, vient du lieu ou de la période.** Chaque campagne a son site et ses dates ; c'est la forme des données, et les points 2 à 4 chercheront à séparer les deux là où le corpus le permet (trois campagnes aux mêmes dates en février, deux passages à Mataroni et à Gabaret).
- **Rien de solide sur 2023 seul.** Avec 3 sites et 8 points, les parts de 2023 ont des intervalles qui couvrent zéro (campagne : 1 % [−13 ; 14] pour Perch 2.0) ; elles sont dans `resultats/point1_parts.csv` et ne sont pas commentées. De plus, en 2023 le « jour » contient la saison : la variance expliquée par le mois y est de 9 à 12 %.
- **Que la pluie compte peu.** Sa part est faible d'abord parce qu'elle est rare (3 % des fenêtres) : un facteur rare explique peu de variance même s'il déplace beaucoup les fenêtres concernées. Le cas d'école du point 2 mesure ce déplacement. Le marqueur lui-même n'est pas validé, et pour Perch 2.0 il vient du même réseau que les embeddings.
- **Que le « jour » est bien séparé de l'« enregistrement » avec les poses de 2023.** En 2023, l'échantillon a environ un enregistrement par jour et par point ; les deux niveaux s'y distinguent mal. Le tableau de 2026 seul est le plus sûr.

### Pour le découpage entraînement / test (provisoire, en attendant le point 5)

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

Sites visités deux fois, part des voisines (même point écarté) qui viennent de l'autre passage, en % (`resultats/point2_controles.csv`) :

| Campagne | Perch 2.0 | BirdNET 2.4 | BirdNET 3.0.1 | Au hasard |
|---|---|---|---|---|
| Mataroni, janvier (71 points) | 10 [9 ; 11] | 7 [6 ; 8] | 11 [10 ; 12] | 8 |
| Mataroni, mai (15 points) | 43 [39 ; 48] | 42 [38 ; 46] | 50 [47 ; 54] | 38 |
| Gabaret, février (7 points) | 1,5 [0,8 ; 2,0] | 1,5 [0,8 ; 2,1] | 1,3 [0,8 ; 1,8] | 1,6 |
| Gabaret, mars-avril (3 points) | 6 [5 ; 7] | 5 [4 ; 6] | 4 [2 ; 6] | 4 |

### Résultats : le cas d'école de la pluie

![Cas d'école de la pluie](structure-acoustique/figures/point2_pluie.png)

Probabilité que le même point d'écoute ressemble plus à la pluie qu'un autre site sous la pluie, en % :

| Même point d'écoute… | Paires | Perch 2.0 | BirdNET 2.4 | BirdNET 3.0.1 |
|---|---|---|---|---|
| au calme, tous délais | 303 | 11 [8 ; 14] | 17 [13 ; 21] | 4 [3 ; 6] |
| au calme, 30 min après | 43 | 20 [12 ; 29] | 31 [23 ; 39] | 8 [5 ; 11] |
| sous la pluie, 30 à 60 min avant ou après | 669 | 99 [98 ; 99] | 99 [99 ; 99] | 82 [80 ; 84] |
| sous la pluie, un autre jour | 1 441 | 92 [90 ; 94] | 92 [89 ; 95] | 74 [72 ; 77] |

À tranche horaire égale, les chiffres bougent d'un point au plus. Face à un autre site **au calme**, le même point au calme ne gagne que 61 %, 60 % et 50 % du temps : une fois la pluie retirée, presque plus rien ne relie l'enregistrement pluvieux à son point.

### Ce qu'on peut dire

- **La pluie l'emporte sur le lieu.** Une pluie ressemble plus à une pluie d'un autre site qu'au même point au calme, dans 83 à 96 % des cas selon l'encodeur.
- **Le lieu ne disparaît pas sous la pluie.** À météo égale, même un autre jour, le même point gagne dans 92 % des cas (74 % pour BirdNET 3.0.1). Les deux effets existent ; la pluie est le plus fort.
- **Le point d'écoute attire bien plus que la campagne.** Il fournit 45 à 49 % des voisines pour Perch 2.0 et BirdNET 2.4, 17 % pour BirdNET 3.0.1, alors que le hasard en donnerait 0,5 %. Tirer les folds par enregistrement laisse donc dans l'entraînement des fenêtres très proches de celles du test.
- **La campagne attire encore quand le point est écarté** : 3 à 4 fois plus que le hasard. Tirer les folds par point laisse une ressemblance, moins forte, entre entraînement et test.
- **Revenir sur un site ne redonne presque pas la même ambiance.** Les voisines venues de l'autre passage sont à peine plus nombreuses qu'au hasard (0,8 à 1,7 fois). Dans nos données, une seconde campagne sur un site est presque aussi étrangère à la première qu'une campagne sur un autre site.
- **BirdNET 3.0.1 retient moins le lieu que les deux autres**, et réagit plus fortement à la pluie.

### Ce qu'on ne peut pas dire

- **Que ce sont de vraies pluies.** Le marqueur est le logit « Rain » de Perch 2.0, jamais validé à l'oreille ici. Pour Perch 2.0 le résultat est en partie circulaire : le tri et les embeddings viennent du même réseau. Les deux BirdNET, qui n'ont pas servi au tri, donnent le même sens.
- **Ce que donne le cas exact demandé (30 min après) avec précision.** Il n'y a que 43 paires, sur 25 points et 7 campagnes ; le sens est le même, l'intervalle est large.
- **Que le lieu ne compte pas d'un passage à l'autre.** Deux sites seulement sont revisités, et on ne sait pas si les enregistreurs sont revenus aux mêmes emplacements.
- **Que ces proportions valent pour le corpus entier.** L'échantillon a 4 fenêtres par enregistrement et 40 enregistrements par point : avec tout le corpus, les voisines du même point seraient plus nombreuses encore. C'est l'écart au hasard qui se lit, pas la part elle-même.
- **Ce que cela coûte au détecteur.** C'est le point 5.

## Rejouer

```
uv run python scripts/structure_acoustique/tirage.py
uv run python scripts/structure_acoustique/extraire.py --encodeur perch_v2-bacpipe1.3.5
uv run python scripts/structure_acoustique/extraire.py --encodeur birdnet-bacpipe1.3.5
uv run python scripts/structure_acoustique/extraire.py --encodeur birdnet_v3_0-3.0.1
uv run python scripts/structure_acoustique/point1_variance.py
uv run python scripts/structure_acoustique/point2_voisins.py
uv run python scripts/structure_acoustique/figures.py
```

Le disque des stocks (BLANCI_2025-26) doit être branché. La base et les stocks sont lus sans être modifiés. Le point 2 prend environ 25 minutes. L'extraction prend 3 à 8 minutes par encodeur et écrit dans `rapports/structure_acoustique/` (non versionné) ; les résultats sont dans `scripts/structure_acoustique/resultats/`.
