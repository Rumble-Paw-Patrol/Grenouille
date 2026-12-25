# Combien d'annotations de plus faut-il pour A. blanci, et de quelle sorte ?

Étude du 25/12/2026, pour planifier les écoutes de janvier. Aucun modèle n'est choisi ici, et le jeu de test n'a pas servi.

## La réponse

**Pour la tête logistique actuelle, rien ne montre qu'il soit urgent d'annoter plus d'entraînement. En janvier, écouter d'abord le complément du jeu de test.** Nos données ne prouvent pas non plus qu'annoter plus serait inutile : elles ne jugent que quatre campagnes, et un gain de plusieurs points peut leur échapper.

- **Les premiers positifs font gagner ; pour les suivants, nous ne savons pas.** Passer de 10 à 20 extraits positifs rapporte 3 à 4 points en moyenne, avec un gain dans chacune des quatre campagnes. De 20 à 40, le gain moyen est de moins d'un point, mais son intervalle va de − 3 à + 4 points avec BirdNET 2.4 et de − 1 à + 2,5 avec Perch 2.0 : un gain utile reste possible. Quand on apprend sur Mataroni seulement, BirdNET 2.4 gagne d'ailleurs encore 6,7 points entre 8 et 16 points d'écoute positifs, soit de 13,5 à 25 positifs ; ce n'est qu'un indice, qui disparaît avec le second réglage. L'entraînement en a 72.
- **Aucun gain démontré avec plus de négatifs.** Passer de 80 à 160 rapporte environ un point, sans certitude. De 80 à tous (278 en moyenne), le gain est de + 0,2 point avec BirdNET 2.4 et + 2,0 avec Perch 2.0, avec un intervalle qui monte à + 3 et + 5 points. L'entraînement en a 339. Il n'est pas utile d'écouter exprès pour en chercher : ils viennent d'eux-mêmes avec les positifs.
- **Une campagne écoutée de plus rapporte peut-être un peu.** Apprendre toutes les écoutes de deux campagnes au lieu d'une rapporte environ 1,5 point avec les deux encodeurs. Ce gain est net avec Perch 2.0, mais pas avec BirdNET 2.4, ni avec le second réglage. Il ne prouve pas un effet du lieu, car la campagne ajoutée apporte aussi deux fois plus de positifs et de négatifs.
- **« Des endroits nouveaux » ou « plus au même endroit » : à nombre de positifs égal, nos données ne montrent pas de différence.** Deux campagnes ne font pas mieux qu'une (− 0,9 et − 0,6 point), et 6 points d'écoute ne font pas mieux que 3 (− 1,0 et + 0,8 point). Cela ne prouve pas que les deux se valent : avec BirdNET 2.4, même un écart de 5 points entre une et deux campagnes passerait inaperçu une fois sur deux. Entre 3 et 6 points d'écoute, c'est plus incertain encore : l'intervalle va de − 8,5 à + 6,7 points.
- **Ce qui manque le plus, ce sont des campagnes à juger.** D'une campagne à l'autre, le score change de 36 points avec BirdNET 2.4 et de 15 points avec Perch 2.0. Une partie de cet écart vient de la part de positifs, qui n'est pas la même partout. C'est cette différence entre campagnes qui rend les gains si incertains. Une seule campagne de 2026 a assez de positifs pour être jugée.

### Pour janvier

1. **Écouter le complément du jeu de test** : 181 enregistrements, en commençant par le pilote de 20 ([jeux-entrainement-test-v2.md](jeux-entrainement-test-v2.md)). C'est l'usage le plus sûr du temps d'écoute.
2. **Ensuite seulement, si du temps reste, écouter une campagne de 2026 jamais écoutée** (Gabaret ou Pai), plutôt que retourner sur des points d'écoute déjà appris. La raison principale n'est pas le gain de score, faible et incertain (environ 1,5 point) : c'est qu'une campagne de plus se juge, si elle donne au moins 10 extraits positifs. Prévoir environ 100 extraits de 30 secondes, soit 40 minutes au rythme de test_v1 (23 secondes par extrait), puis compter. Le lot 1 a donné 29 positifs pour 270 extraits de 2026, donc 11 pour 100 en moyenne, mais 15 pour 100 à Mataroni et 3 pour 100 à CDR : le compte peut tomber loin de 10.
3. **Ne pas écouter Mataroni en mai** : cette campagne est gardée pour un contrôle après le choix du modèle.

**Une décision à prendre avant le point 2.** Gabaret et Pai peuvent aussi rejoindre le test (option 2d du document sur les jeux). Une campagne ne peut pas servir aux deux : c'est à Léonard et à son tuteur de choisir.

## Les mots employés

- **Extrait positif** : dernière version de l'écoute, avec un intervalle encore valable d'A. blanci sûr (`blanci` ou `blanci_chorus`). Tous les effectifs de positifs de ce document suivent cette règle, avec les écoutes de Léonard et de Benoît. **Les autres études des mêmes lots comptent 69 positifs, et non 72** ([strategie-d-ecoute.md](strategie-d-ecoute.md), [erreurs-du-detecteur.md](erreurs-du-detecteur.md), banc) : dans trois extraits du lot 1 (un à Mataroni, un à CDR, un à Patawa Est), seul Benoît a entendu un A. blanci sûr. Ces études les classent « douteux » tant que Léonard ne les a pas réécoutés. Celle-ci les garde comme positifs, comme le fait l'entraînement du kit. L'effet de ces trois extraits sur les gains n'a pas été mesuré.
- **Campagne de pose** : des enregistreurs posés en même temps sur un site. Les trois sites de 2023 comptent pour une campagne chacun.
- **Point d'écoute** : un enregistreur à un endroit.
- **AP** (précision moyenne) : une note entre 0 et 1, haute quand les extraits avec l'espèce sont classés devant les autres. Un « point » vaut 0,01.
- **Tête logistique** : la petite formule apprise au-dessus de l'encodeur, qui transforme un embedding en score.

## Les données

Les écoutes des lots 1 et 2, un extrait de 30 secondes par enregistrement. Le tableau compte les 411 extraits utilisables sur 420 ; les 9 autres sont entièrement douteux. Perch 2.0 en a 410, un négatif de Mataroni manque dans son extraction.

| Campagne | Extraits | Positifs | Points d'écoute | Dont positifs | Jugée |
|---|---|---|---|---|---|
| Mataroni, janvier 2026 | 170 | 25 | 57 | 16 | oui |
| Kaw 2023 | 49 | 13 | 1 | 1 | oui |
| Molokoï 2023 | 45 | 20 | 1 | 1 | oui |
| Trésor 2023 | 48 | 10 | 1 | 1 | oui |
| CDR, décembre 2025 | 62 | 2 | 22 | 2 | non |
| Patawa Est 2026 | 21 | 2 | 7 | 1 | non |
| Patawa Ouest 2025 | 16 | 0 | 6 | 0 | non |
| Total | 411 | 72 | 95 | 22 | |

Les points d'écoute réservés au test sont retirés avant tout calcul par la garde du kit (`kit/inputs/frozen.py`), et le script s'arrête s'il en reste un.

## La méthode

On écarte une campagne entière, on apprend sur des écoutes tirées des autres, et on juge les extraits de la campagne écartée. On recommence pour les quatre campagnes qui ont au moins 10 positifs. C'est la question du terrain : que vaudra le détecteur dans une campagne nouvelle ? Écarter des blocs entiers est recommandé quand les données voisines se ressemblent (Roberts et al., 2017).

- **Tête** : la régression logistique du kit, avec ses réglages. La régularisation est C = 0,001, la valeur que le kit retient déjà sur tout l'entraînement. Un contrôle avec C = 0,01 est donné plus bas.
- **Encodeurs** : BirdNET 2.4 et Perch 2.0, embeddings déjà calculés.
- **Score d'un extrait** : sa meilleure fenêtre. Cinq extraits en partie douteux sont appris comme le fait le kit, mais jamais jugés.
- **Tirages** : 10 par taille, emboîtés (le grand jeu contient le petit).
- **Séparer les deux effets** : on compare 5 positifs de plus dans la même campagne et 5 positifs de plus dans une autre, avec toujours 24 négatifs. Le nombre de négatifs ne change pas, mais leur origine change : avec deux campagnes, 12 des 24 négatifs de la première sont remplacés par 12 négatifs de la seconde. Sans cela, la tête pourrait apprendre à reconnaître la seconde campagne, vue seulement en positif, au lieu de l'espèce. Ces comparaisons mesurent donc l'effet du lieu pour les positifs et les négatifs ensemble, pas pour les positifs seuls. On fait de même entre points d'écoute de Mataroni, la seule campagne qui a plus de deux points d'écoute positifs, avec cette fois tous les négatifs de Mataroni, toujours les mêmes ; on juge alors sur les trois campagnes de 2023.
- **Deux intervalles à 95 %**. Le premier vient de 2 000 tirages avec remise des campagnes jugées, puis des extraits dans chacune. Avec 3 ou 4 campagnes, il est trop étroit, défaut connu quand les groupes sont peu nombreux (Cameron, Gelbach et Miller, 2008). Le second applique la loi de Student aux valeurs des campagnes ; il est plus large et plus prudent.
- **Le hasard du tirage des points d'écoute**. Dans les comparaisons entre points d'écoute de Mataroni, une même tête est jugée sur les trois campagnes de 2023. Si le tirage tombe sur de mauvais exemples, les trois notes baissent ensemble, et l'écart entre campagnes ne le montre pas. Les deux intervalles de ces comparaisons ajoutent donc ce hasard : le premier tire aussi, avec remise, les 10 tirages, les mêmes pour les trois campagnes ; le second ajoute la variance entre tirages à celle entre campagnes (degrés de liberté de Satterthwaite, jamais plus étroit que sans cet ajout). Cette correction a été faite à la relecture, après avoir vu les résultats ; elle a seulement rendu des lectures plus prudentes, jamais plus affirmatives. Pour les comparaisons de positifs ou de négatifs tirés « au hasard », les tirages changent avec la campagne écartée et leurs effets se ressemblent peu d'une campagne à l'autre : l'écart entre campagnes contient déjà l'essentiel de ce hasard. Pour les comparaisons entre une et deux campagnes (« 5 positifs de plus », « 10 positifs : 2 campagnes au lieu d'une »), ce n'est vrai qu'en partie : les positifs tirés sont souvent les mêmes d'une campagne écartée à l'autre (tous entre Molokoï et Trésor, la moitié environ quand Mataroni est l'une des deux). Leurs intervalles n'ajoutent pas ce hasard et peuvent donc être un peu trop étroits ; l'essai de prudence, plus bas, dit ce que cela change.
- **Règle de lecture, écrite avant les résultats** : un gain est « net » si les deux intervalles excluent zéro, « indice » si seul le premier l'exclut et que toutes les campagnes vont dans le même sens, « non conclu » sinon.

## Les résultats

![AP selon la quantité apprise](effort-d-annotation/courbes.png)

Traits verticaux : intervalle par tirage avec remise. Ils sont larges parce que les campagnes diffèrent beaucoup entre elles. Les écarts ci-dessous comparent les mêmes campagnes, et sont donc mieux connus que les niveaux.

![Gain de chaque sorte d'annotation](effort-d-annotation/ecarts.png)

Gains d'AP en points, intervalle par tirage avec remise entre crochets. Les lignes « 1 à 3 », « 1 à 6 », « 20 à tous » et « 80 à tous » ont été ajoutées à la relecture, après avoir vu les premiers résultats :

| Ce qu'on ajoute | BirdNET 2.4 | Lecture | Perch 2.0 | Lecture |
|---|---|---|---|---|
| Toutes les écoutes d'une 2e campagne (1 à 2) | + 1,5 [− 1,1 ; 3,9] | non conclu | + 1,6 [0,1 ; 2,8] | net |
| Toutes les écoutes de 2 campagnes de plus (1 à 3) | + 1,1 [− 3,6 ; 5,5] | non conclu | + 3,9 [0,6 ; 7,5] | indice |
| Toutes les écoutes des 5 autres campagnes (1 à 6) | + 2,3 [− 4,4 ; 8,5] | non conclu | + 6,7 [0,2 ; 14,6] | indice |
| Positifs, 10 à 20, au hasard | + 4,3 [1,9 ; 7,6] | net | + 2,7 [0,8 ; 4,7] | indice |
| Positifs, 20 à 40, au hasard | + 0,5 [− 3,3 ; 4,0] | non conclu | + 0,7 [− 0,9 ; 2,5] | non conclu |
| Positifs, 20 à tous (55 en moyenne) | + 1,3 [− 3,3 ; 6,1] | non conclu | + 1,1 [− 1,2 ; 2,9] | non conclu |
| Négatifs, 40 à 80, au hasard | + 1,4 [0,2 ; 2,9] | indice | + 0,5 [− 0,2 ; 1,3] | non conclu |
| Négatifs, 80 à 160, au hasard | + 0,7 [− 0,8 ; 2,6] | non conclu | + 1,1 [− 0,3 ; 2,9] | non conclu |
| Négatifs, 80 à tous (278 en moyenne) | + 0,2 [− 3,0 ; 2,8] | non conclu | + 2,0 [− 0,6 ; 4,8] | non conclu |
| 5 positifs de plus, même campagne | + 3,4 [1,9 ; 4,8] | net | + 1,0 [0,0 ; 2,1] | indice |
| 5 positifs de plus, dans une 2e campagne | + 2,5 [− 0,6 ; 5,4] | non conclu | + 0,4 [− 0,9 ; 1,8] | non conclu |
| 10 positifs : 2 campagnes au lieu d'une | − 0,9 [− 4,1 ; 2,1] | non conclu | − 0,6 [− 2,6 ; 1,2] | non conclu |
| 6 positifs : 6 points d'écoute au lieu de 3 | − 1,0 [− 8,5 ; 6,7] | non conclu | + 0,8 [− 2,1 ; 4,5] | non conclu |
| Points d'écoute positifs de Mataroni, 2 à 4 | + 11,8 [2,2 ; 21,6] | net | + 5,7 [− 3,4 ; 16,6] | non conclu |
| Points d'écoute positifs de Mataroni, 4 à 8 | + 7,3 [0,9 ; 15,1] | indice | + 1,2 [− 2,6 ; 7,9] | non conclu |
| Points d'écoute positifs de Mataroni, 8 à 16 | + 6,7 [0,9 ; 14,3] | indice | + 0,3 [− 2,1 ; 2,7] | non conclu |

- **Des campagnes entières de plus : un gain possible, surtout avec Perch 2.0.** C'est ce que rapporte en pratique une campagne écoutée de plus, tout compris : le lieu, ses positifs et ses négatifs (de 17 à 34 positifs en moyenne quand on passe d'une à deux campagnes). Avec Perch 2.0, les quatre campagnes jugées gagnent. Mais le passage d'une à six campagnes doit beaucoup à Mataroni (+ 18,0 points) et à Trésor (+ 7,5) ; Kaw et Molokoï gagnent moins d'un point. Avec C = 0,01, aucun de ces trois gains n'est conclu.
- **Le gain de 10 à 20 positifs est le plus régulier, celui d'après est mal connu.** Un gain qui diminue est la forme habituelle d'une courbe d'apprentissage, même si elle n'est pas garantie (Viering et Loog, 2023). Ici, la baisse se voit en moyenne, mais les intervalles après 20 positifs sont trop larges pour la confirmer.
- **BirdNET 2.4 a plus besoin d'annotations que Perch 2.0.** Avec 5 positifs, Perch 2.0 atteint 0,80 ; avec tous, BirdNET 2.4 atteint 0,77. Perch 2.0 finit à 0,87. Ce n'est pas un choix d'encodeur : c'est le rôle du banc.
- **Appris sur Mataroni seulement, BirdNET 2.4 gagne encore entre 8 et 16 points d'écoute positifs.** Mais chaque point ajouté apporte aussi ses positifs (de 13,5 à 25 en moyenne) : ce gain ne dit pas si c'est le lieu ou le nombre qui compte.
- **De 2 à 4 points d'écoute (de 3,4 à 6,9 positifs en moyenne), le gain dépend surtout de la chance du tirage.** Avec Perch 2.0, le gain moyen est de 5,7 points, mais la moitié des tirages gagnent moins de 1 point et un seul tirage sur dix en gagne 41 ; sans lui, la moyenne tombe à 1,7. Avec BirdNET 2.4, 7 tirages sur 10 gagnent. Avec très peu de points d'écoute, le résultat dépend donc beaucoup de ceux que l'on a.
- **Les campagnes jugées ne se ressemblent pas.** Avec tout l'entraînement disponible, Perch 2.0 va de 0,80 à Mataroni à 0,95 à Molokoï, et BirdNET 2.4 de 0,59 à 0,95 sur les mêmes. Une partie de l'écart vient de la part de positifs, qui n'est pas la même (15 % à Mataroni, 45 % à Molokoï).
- **Une piste, sur un seul cas.** Quand Mataroni est jugée, ajouter CDR et les deux Patawa à l'entraînement fait gagner 9 points (BirdNET 2.4) et 10 points (Perch 2.0), presque sans positifs nouveaux (4). Les trois campagnes de 2023, elles, ne bougent pas nettement (de − 2 à + 3 points). Des écoutes récentes aident peut-être à juger une campagne récente ; il faudrait une deuxième campagne de 2026 pour le vérifier.

**Deux écarts à ne pas lire comme un effet des lieux.** Ils sont dans `ecarts.csv`, mais pas dans la figure.

- « 20 positifs : 2 campagnes au lieu d'une » donne − 5,0 points pour BirdNET 2.4. Seules Mataroni et Molokoï ont 20 positifs, et les compléter par Trésor ou Kaw change aussi la qualité des exemples. Quand on ne mélange que Mataroni et Molokoï, l'écart à leur moyenne disparaît (entre − 2 et + 0,5 point, sur Kaw et Trésor).
- « 12 positifs : 12 points d'écoute au lieu de 6 » donne − 4,5 points pour BirdNET 2.4 (non conclu). Les 6 points d'écoute de départ sont ceux où l'on a trouvé au moins deux positifs, donc sans doute ceux où l'espèce s'entend le mieux. La même réserve vaut pour la ligne « points d'écoute nouveaux » de la figure.

**Contrôle avec C = 0,01.** Les gains moyens gardent presque tous leur sens : + 3,6 et + 2,5 points de 10 à 20 positifs, + 0,5 et + 1,2 de 20 à 40, − 0,6 et − 0,5 pour deux campagnes au lieu d'une. Les lectures, elles, sont fragiles : 9 des 32 lectures du tableau changent, 6 avec BirdNET 2.4 et 3 avec Perch 2.0.

| Ce qu'on ajoute | Encodeur | C = 0,001 | C = 0,01 |
|---|---|---|---|
| Positifs, 10 à 20 | BirdNET 2.4 | net (+ 4,3) | indice (+ 3,6) |
| Négatifs, 40 à 80 | BirdNET 2.4 | indice (+ 1,4) | non conclu (+ 1,3) |
| 5 positifs de plus, dans une 2e campagne | BirdNET 2.4 | non conclu (+ 2,5) | indice (+ 2,4) |
| Points d'écoute positifs de Mataroni, 2 à 4 | BirdNET 2.4 | net (+ 11,8) | indice (+ 9,8) |
| Points d'écoute positifs de Mataroni, 4 à 8 | BirdNET 2.4 | indice (+ 7,3) | non conclu (+ 4,5) |
| Points d'écoute positifs de Mataroni, 8 à 16 | BirdNET 2.4 | indice (+ 6,7) | non conclu (+ 6,2) |
| Toutes les écoutes d'une 2e campagne (1 à 2) | Perch 2.0 | net (+ 1,6) | non conclu (+ 0,9) |
| Toutes les écoutes de 2 campagnes de plus (1 à 3) | Perch 2.0 | indice (+ 3,9) | non conclu (+ 2,9) |
| Toutes les écoutes des 5 autres campagnes (1 à 6) | Perch 2.0 | indice (+ 6,7) | non conclu (+ 6,3) |

**Essai de prudence : ajouter partout le hasard des tirages.** Nous l'avons ajouté, comme pour les points d'écoute, à toutes les comparaisons qui reposent sur un tirage de positifs ou de négatifs. Le hasard est alors compté en partie deux fois, donc l'essai est sévère. Aucun gain « net » ne perd sa lecture, mais la plupart des « indices » du tableau des résultats, lus à l'un ou l'autre réglage, deviennent « non conclu » :

- 5 positifs de plus dans une 2e campagne, BirdNET 2.4, C = 0,01 : l'intervalle passe de [0,1 ; 4,7] à [− 0,7 ; 5,4]. L'« indice » du tableau ci-dessus ne tient donc pas, et cette comparaison n'est conclue avec aucun encodeur ni aucun réglage ;
- 5 positifs de plus dans la même campagne, Perch 2.0, aux deux réglages ;
- positifs de 10 à 20, C = 0,01, avec les deux encodeurs ; avec Perch 2.0 et C = 0,001, l'« indice » reste ;
- négatifs de 40 à 80, BirdNET 2.4, C = 0,001 : le bas de l'intervalle tombe à zéro, et la lecture hésite selon la graine (« non conclu » 4 fois sur 5).

Sans cet ajout, le gain de 10 à 20 positifs n'est « net » que dans un cas sur quatre (deux encodeurs, deux réglages), et « indice » dans les trois autres. Il reste positif dans les quatre campagnes à chaque fois.

## Ce que l'effectif ne permet pas de dire

- **Que les endroits nouveaux n'apportent rien.** Prenons la comparaison « 10 positifs : 2 campagnes au lieu d'une », et supposons que les campagnes diffèrent autant qu'observé ici. Avec nos 4 campagnes et la loi de Student, un vrai écart de 5 points serait vu environ une fois sur deux avec BirdNET 2.4 (52 %) et neuf fois sur dix avec Perch 2.0 (88 %). Un écart de 2 points ne le serait que 13 et 27 fois sur 100. Pour voir 5 points huit fois sur dix, il faudrait 6 campagnes jugées avec BirdNET 2.4 et 4 avec Perch 2.0 ; pour 2 points, 25 et 11. Ces nombres sont eux-mêmes incertains, car la dispersion n'est estimée que sur 4 valeurs.
- **Que les positifs après 20, ou les négatifs après 80, ne servent à rien.** Un gain « non conclu » n'est pas un gain nul. Avec l'intervalle de Student, le passage de 20 à 40 positifs va de − 4,7 à + 5,8 points avec BirdNET 2.4, et celui de 80 négatifs à tous va de − 2,6 à + 6,6 points avec Perch 2.0.
- **Ce que rapporterait un entraînement deux fois plus grand.** Les courbes s'arrêtent à 55 positifs en moyenne, puisqu'une campagne est toujours écartée. Prolonger leur pente serait un pari.
- **Ce qui vaut pour les campagnes futures.** Trois des quatre campagnes jugées datent de 2023 et n'ont qu'un point d'écoute d'entraînement chacune. Pour elles, « la campagne » et « le point d'écoute » sont la même chose.
- **Ce qui vaut pour un autre modèle.** Une tête plus souple, ou un encodeur réentraîné, a souvent besoin de plus d'exemples.
- **Que chaque gain « net » est sûr.** Il y a 23 comparaisons par encodeur et par réglage : une ou deux peuvent paraître nettes par hasard. Aucune n'est nette avec les deux encodeurs et les deux réglages. Deux le sont aux deux réglages, avec BirdNET 2.4 seulement : 5 positifs de plus dans la même campagne, et 6 positifs de plus aux mêmes points d'écoute. Le gain de 10 à 20 positifs, et celui de 5 positifs de plus dans la même campagne, gardent le même sens partout, mais leur lecture hésite entre « net » et « indice ». L'essai de prudence ci-dessus fait passer quatre de leurs cinq « indices » à « non conclu ».
- **Ce que donneraient d'autres points d'écoute que ceux de Mataroni.** Les 10 tirages puisent tous dans les mêmes 16 points d'écoute positifs. Les intervalles tiennent compte du choix parmi ces 16, pas de ce que donneraient des points d'écoute vraiment nouveaux.
- **Que Kaw, Trésor, CDR et les Patawa sont indépendants** : leurs forêts se touchent. Le réglage C = 0,001 a aussi été choisi sur tout l'entraînement, campagnes jugées comprises ; avec C = 0,01, les gains moyens changent peu, mais neuf lectures du tableau changent.

## Rejouer

```
uv run --no-sync python scripts/courbe_annotation/calculer.py --encodeur birdnet     # 8 minutes par encodeur, machine chargée
uv run --no-sync python scripts/courbe_annotation/calculer.py --encodeur perch
uv run --no-sync python scripts/courbe_annotation/calculer.py --encodeur birdnet --c 0.01
uv run --no-sync python scripts/courbe_annotation/calculer.py --encodeur perch --c 0.01
uv run --no-sync python scripts/courbe_annotation/resumer_courbe.py     # 2 à 4 minutes
uv run --no-sync python scripts/courbe_annotation/figures.py
```

Le calcul s'arrête de lui-même après 8 minutes environ et reprend si l'on relance la même commande. Après de nouvelles écoutes, effacer d'abord `rapports/autonomie-noel/courbe/`, sinon les anciennes sont relues ; il faut aussi refaire l'extraction de `scripts/structure_acoustique/extraire.py`, d'où viennent les embeddings. Les tableaux sont dans `scripts/courbe_annotation/resultats/` ; ils ne contiennent que des agrégats, sans micro, date ni enregistrement. La base et les stocks sont lus sans être modifiés.

## Références

- Cameron, Gelbach et Miller, 2008, *Review of Economics and Statistics* 90(3), 414-427, <https://doi.org/10.1162/rest.90.3.414> : avec peu de groupes, les intervalles usuels sont trop étroits. Résumé lu, pas l'article.
- Roberts et al., 2017, *Ecography* 40, 913-929 : écarter des blocs entiers quand les données voisines se ressemblent (déjà dans la bibliographie du projet).
- Viering et Loog, 2023, *IEEE Transactions on Pattern Analysis and Machine Intelligence* 45(6), 7799-7819, <https://doi.org/10.1109/TPAMI.2022.3220744> : revue sur la forme des courbes d'apprentissage. Référence vérifiée en ligne, article non lu ; ce qui en est dit ici vient de la connaissance générale du sujet.
