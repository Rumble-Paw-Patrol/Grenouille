# Le score des détecteurs bouge-t-il avec le nombre « pluie » ?

1er janvier 2027, fait en autonomie, à relire par Léonard. Protocole écrit avant les calculs : [PROTOCOLE.md](PROTOCOLE.md). Outil : [README.md](README.md).

## En bref

- **L'outil existe.** `covariable.py` note à côté de chaque son d'un projet la réponse « Rain » de Perch 2.0, ou le niveau entre 0,6 et 1,2 kHz. Il n'écrit rien dans la base.
- **Coups de feu, sons sans tir : le score de BirdNET 2.4 va plutôt dans le même sens que ce nombre, mais pas jusqu'au bout.** Au Belize, le jeu le plus fourni, il monte quand le nombre passe de bas à moyen, puis baisse un peu quand il passe de moyen à élevé. Cette forme ne se voit qu'au Belize : avec trois dates d'orage en Savane et trois enregistrements au Vietnam, les deux autres jeux ne permettent ni de la confirmer ni de la contredire. Sur tout le classement, le lien est positif et démontré, mais ce seul chiffre cache la courbe. Il ne faut donc pas lire « plus le nombre est élevé, plus le score est haut ».
- **Au Belize, une partie du lien vient de l'heure et de la saison** : d'un quart à près de la moitié pour BirdNET 2.4, et tout le lien pour la tête sur Perch 2.0 dans le calcul le plus strict.
- **Une partie du lien oppose des groupes de sons entre eux.** À l'intérieur d'un même jour, d'un même orage ou d'un même enregistrement, le lien moyen passe de +0,27 à +0,16. Il ne bouge presque pas au Belize, baisse en Savane et disparaît au Vietnam.
- **Ce que cela fait aux fausses alertes de BirdNET 2.4 dépend du jeu.** Quand le nombre est élevé, il y en a moins au Belize (−4 points) et peut-être plus en Savane (+9 points, sur trois dates d'orage : rien n'est démontré). La moyenne des jeux, proche de zéro, cache ces deux sens contraires.
- **La sortie « coup de feu » de Perch sans entraînement est la plus touchée.** Dans le tiers des sons où le nombre est le plus élevé, 21 % des sons sans tir dépassent le seuil, contre 5 % dans les autres. L'écart va dans le même sens dans les trois jeux, et c'est la seule sortie qui continue de monter quand le nombre est élevé, dans les trois jeux et pour les sons sans tir.
- **Coups de feu, sons avec tir : au Belize, le score monte seulement dans le bas.** Il monte entre un nombre bas et un nombre moyen, puis il ne monte presque plus. Ailleurs, rien n'est assuré : la Savane n'a que deux séances de tir, et au Vietnam rien ne se voit. Au seuil étudié, on ne voit pas plus de tirs manqués quand le nombre est élevé. Mais un tir fait peut-être monter lui-même ce nombre.
- **Kwata : on ne peut rien conclure.** Il y a trop peu de sons, et les deux jeux disent le contraire l'un de l'autre.

Personne n'a écouté ces sons pour la pluie. « Le nombre est élevé » ne veut pas dire « il pleut ».

## La méthode, en clair

Le score vient toujours d'un modèle qui n'a pas appris le jeu noté. Dans chaque jeu, on classe les sons par score et par nombre « pluie », puis on mesure si les deux classements vont ensemble. Le résultat va de −1 (l'un monte, l'autre baisse) à +1 (ils montent ensemble) ; 0,1 est un lien faible, 0,3 un lien moyen, 0,5 un lien fort (Spearman 1904 pour la mesure, Cohen 1988 pour les repères). L'effet de la longueur du son est retiré. Chaque jeu pèse autant.

**Ce qu'on tire au hasard.** Entre crochets : l'intervalle à 95 %, par 5 000 tirages avec remise des groupes de sons que l'import range comme « points d'écoute ». Dans ces jeux publics, ce ne sont pas toujours des lieux. Au Belize, c'est un jour : le jeu ne dit ni le site ni l'enregistreur. En Savane, c'est une séance de tir ou une date d'orage : ces groupes sont trop peu nombreux pour donner un intervalle à ce jeu seul, mais ils sont tirés entiers dans la moyenne des jeux ; au Vietnam, un enregistrement d'origine ; pour Kwata, un auteur ou une bande d'archive. On écrit donc « groupe » ci-dessous.

**Quand on écrit « démontré ».** Un seul couple porte un test, BirdNET 2.4 contre la réponse « Rain » de Perch, parce qu'il compare deux réseaux différents. Les six tests, qui comprennent ceux d'A. blanci, sont corrigés ensemble (Holm, 5 %). Comme l'intervalle est un peu étroit, chaque test est refait par une simulation : 10 000 scores inventés sans aucun lien, sur les vrais nombres et les vrais groupes. « Démontré » demande que les deux calculs passent ; si un seul passe, on écrit « à la limite ». Cette seconde condition a été ajoutée après les premiers résultats et ne peut que durcir le verdict.

**Ce que « démontré » ne dit pas.** Le test porte sur tout le classement : il dit que les deux classements vont plutôt ensemble, pas que le score monte d'un bout à l'autre. La forme du lien est regardée à part, plus bas ; ce calcul a été ajouté après coup, sans test.

## Coups de feu

Trois jeux sur quatre comptent pour les sons sans tir : Belize (471 jours), Savane (3 dates d'orage) et Vietnam (3 enregistrements). Albufera n'a qu'un point d'écoute. Pour les sons avec tir, il en reste deux, Belize et Vietnam : la Savane n'a que deux séances de tir. En Savane, tous les sons sans tir sont des orages, choisis par les auteurs du jeu parce qu'ils ressemblent à des tirs : ce n'est pas un fond ordinaire.

| Lien avec la réponse « Rain » de Perch | 10 193 sons sans tir | 833 sons avec tir |
|---|---|---|
| **BirdNET 2.4 + logistique (testé)** | **+0,27 [0,06 ; 0,35], démontré** | **+0,19 [0,08 ; 0,32], démontré** |
| BirdNET 3.0.1 + logistique | +0,31 [0,10 ; 0,40] | +0,19 [0,08 ; 0,30] |
| Perch 2.0 + logistique | +0,16 [−0,04 ; 0,22] | +0,11 [−0,01 ; 0,23] |
| Perch 2.0, sortie « coup de feu » sans entraînement | +0,53 [0,46 ; 0,61] | +0,37 [0,27 ; 0,49] |

Pour BirdNET 2.4 sans tir, le lien est de +0,32 [0,28 ; 0,35] au Belize, +0,22 en Savane (trois dates, sans intervalle) et +0,26 [−0,31 ; 0,32] au Vietnam, où trois groupes donnent un intervalle peu sûr et probablement trop étroit. Les deux liens testés passent aussi la simulation (p corrigée 0,0006 sans tir, 0,004 avec tir).

**La Savane ne compte que pour cinq groupes, et deux résultats publiés d'abord sont retirés.** La base y garde 18 noms, alors que les mêmes tirs y ont été enregistrés à deux distances : il n'y a que deux séances de tir et trois dates d'orage ([jeux-importes.md](../../documentation/tirs-pluie-kwata/jeux-importes.md)). Une première version tirait ces 18 noms au hasard. Refaits le 2 janvier, les deux tests gardent leur verdict. Mais le lien de la tête sur Perch avec tir n'est plus assuré (+0,11 [−0,01 ; 0,23], au lieu de +0,17 [0,07 ; 0,27]), et la hausse dans la moitié haute en Savane ne l'est plus non plus (plus bas).

### Le score monte-t-il jusqu'au bout ? Non

On coupe les sons de chaque jeu en deux moitiés, nombre « Rain » bas et nombre « Rain » haut, et on refait le calcul dans chacune. Analyse ajoutée après une relecture critique, donc exploratoire : les intervalles décrivent, ils ne sont pas corrigés pour le nombre d'essais.

| BirdNET 2.4 contre « Rain » | Sons (groupes), par moitié | Moitié basse | Moitié haute |
|---|---|---|---|
| **Sans tir**, Belize | 3 735 (455 et 458) | +0,36 [0,33 ; 0,40] | **−0,11 [−0,14 ; −0,07]** |
| Belize, même mois et même tranche de trois heures | 3 735 (455 et 458) | +0,29 [0,26 ; 0,33] | **−0,12 [−0,16 ; −0,08]** |
| Belize, dans le même jour | 3 735 (455 et 458) | +0,34 [0,31 ; 0,38] | **−0,06 [−0,10 ; −0,02]** |
| Savane (trois dates d'orage : pas d'intervalle) | 1 058 | +0,06 | +0,30 |
| Savane, dans le même fichier d'orage | 1 058 | +0,07 | +0,06 |
| Vietnam | 303 et 304 (3) | +0,13 [−0,36 ; 0,18] | +0,12 [0,06 ; 0,24] |
| Vietnam, dans le même enregistrement | 303 et 304 (3) | −0,18 [−0,36 ; −0,07] | +0,10 [0,06 ; 0,16] |
| **Avec tir**, Belize | 373 (62) | +0,16 [0,07 ; 0,36] | +0,02 [−0,11 ; 0,10] |
| Savane (deux séances de tir : intervalle non calculable) | 100 | +0,37 | −0,23 |
| Vietnam | 43 et 44 (35 et 32) | +0,01 [−0,30 ; 0,35] | −0,13 [−0,45 ; 0,22] |
| Avec tir, moyenne du Belize et du Vietnam | 416 et 417 (97 et 94) | +0,08 [−0,08 ; 0,29] | −0,06 [−0,23 ; 0,12] |

Le même résultat au Belize, sans tir, en coupant les 7 470 sons en dix parts égales, du nombre le plus bas au plus haut. Le rang moyen du score va de 0 (le plus bas du jeu) à 1 (le plus haut) ; 0,5 est le milieu.

| Dixième de « Rain » | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 |
|---|---|---|---|---|---|---|---|---|---|---|
| Rang moyen du score | 0,26 | 0,35 | 0,42 | 0,50 | 0,56 | 0,62 | 0,59 | 0,58 | 0,58 | 0,55 |
| Part des sons parmi les 10 % de scores les plus hauts | 2 % | 6 % | 9 % | 12 % | 15 % | 20 % | 15 % | 9 % | 8 % | 3 % |

**Lecture.** Au Belize, le score moyen monte nettement jusqu'au sixième dixième, puis redescend un peu. Les scores très hauts, eux, deviennent bien plus rares tout en haut. L'heure et la saison n'expliquent pas ce retournement. Les deux autres modèles entraînés font de même au Belize (moitié haute : −0,12 [−0,16 ; −0,08] pour BirdNET 3.0.1, −0,18 [−0,22 ; −0,14] pour la tête sur Perch). La sortie de Perch sans entraînement continue de monter (+0,23 [0,19 ; 0,26]).

**En Savane, la hausse de la moitié haute oppose des fichiers d'orage entre eux.** Elle est de +0,30 quand on compare tous les sons, et de +0,06 quand on ne compare que des sons du même fichier. Trois dates ne suffisent pas à donner un intervalle ; en les tirant entières, la hausse de +0,30 n'est pas assurée. Dans cette moitié, un seul des six fichiers monte nettement (+0,33, 228 sons), et c'est celui qui fournit l'essentiel des fausses alertes vues plus bas ; les cinq autres vont de −0,15 à +0,06 (68 à 301 sons). On ne peut donc pas dire que le score y monte avec le nombre dans le haut, ni que la Savane contredit le Belize.

**Avec tir, la hausse du bas n'est assurée qu'au Belize.** La base range les tirs de la Savane en 12 groupes, mais il n'y a que deux séances : on ne peut pas y calculer d'intervalle honnête. Une version précédente de ce tableau comptait ces 12 groupes ; la moyenne des trois jeux donnait alors +0,18 [0,05 ; 0,33] dans le bas et −0,11 [−0,26 ; 0,02] dans le haut. Sans la Savane, la moyenne du bas n'exclut plus zéro, et la différence entre les deux moitiés non plus (−0,14 [−0,40 ; 0,08]).

On ne sait pas quelle forme vaudrait en Guyane, ni pourquoi le score redescend au Belize.

### Est-ce l'heure, la saison ou le lieu ?

La pluie, l'activité des animaux et le bruit changent avec l'heure et la saison. Un lien pourrait donc venir de là. Seul le Belize permet de le vérifier : le nom de chaque clip donne son jour et son heure. On refait le calcul en ne comparant que des sons pris au même moment.

| Lien avec « Rain », Belize, 7 470 sons sans tir | BirdNET 2.4 | BirdNET 3.0.1 | Perch 2.0 + logistique | Perch 2.0 sans entraînement |
|---|---|---|---|---|
| tous les sons ensemble | +0,32 [0,28 ; 0,35] | +0,18 [0,15 ; 0,21] | +0,11 [0,07 ; 0,14] | +0,47 [0,44 ; 0,50] |
| dans la même tranche de trois heures | +0,24 [0,20 ; 0,27] | +0,16 [0,13 ; 0,19] | +0,07 [0,04 ; 0,11] | +0,44 [0,41 ; 0,46] |
| dans le même mois | +0,27 [0,23 ; 0,30] | +0,12 [0,09 ; 0,16] | +0,04 [0,00 ; 0,07] | +0,44 [0,41 ; 0,47] |
| dans le même mois et la même tranche | +0,17 [0,14 ; 0,20] | +0,10 [0,07 ; 0,13] | 0,00 [−0,04 ; 0,03] | +0,39 [0,36 ; 0,42] |
| dans le même jour | +0,31 [0,27 ; 0,34] | +0,15 [0,12 ; 0,18] | +0,08 [0,05 ; 0,12] | +0,43 [0,40 ; 0,46] |
| dans le même jour et la même tranche | +0,22 [0,18 ; 0,26] | +0,18 [0,14 ; 0,21] | +0,08 [0,04 ; 0,12] | +0,35 [0,32 ; 0,38] |

**La réponse dépend du modèle.** Pour BirdNET 2.4, le lien baisse d'un quart à près de la moitié quand on fixe l'heure, mais il demeure : une partie vient du moment de la journée et de l'année, pas tout. Pour BirdNET 3.0.1, il baisse de près de la moitié dans le même mois et la même tranche, et demeure aussi. Pour la tête sur Perch 2.0, il disparaît dans ce même calcul ; il reste faible (+0,08) dans le même jour et la même tranche. Son lien du premier tableau peut donc venir en bonne part de l'heure et de la saison. Attention : un lien nul sur tout le classement n'est pas une absence d'effet, car la hausse du bas et la baisse du haut s'y annulent (dans le même mois et la même tranche, pour cette tête : +0,21 puis −0,20).

Avec tir, le lien de BirdNET 2.4 au Belize (+0,17) reste entre +0,16 et +0,26 dans ces mêmes calculs.

Ce qu'on ne peut pas vérifier : la part du **lieu** au Belize, puisque le jeu ne le donne pas, et la part de l'**heure** et de la **saison** en Savane, au Vietnam et à Albufera, où la base n'a aucune date (les noms donnent trois dates d'orage et trois enregistrements du Vietnam, trop peu pour séparer quoi que ce soit).

**À l'intérieur d'un même groupe.** Le protocole prévoyait de refaire le calcul en ne comparant que des sons du même groupe : un lien qui disparaît alors venait de différences entre groupes. Pour BirdNET 2.4 contre « Rain » :

| | Belize (même jour) | Savane (même fichier) | Vietnam (même enregistrement) | Moyenne |
|---|---|---|---|---|
| Sans tir, tous les sons | +0,32 [0,28 ; 0,35] | +0,22 | +0,26 [−0,31 ; 0,32] | +0,27 [0,06 ; 0,35] |
| Sans tir, dans le même groupe | +0,31 [0,27 ; 0,34] | +0,14 | +0,02 [−0,31 ; 0,11] | +0,16 [0,04 ; 0,27] |
| Avec tir, tous les sons | +0,17 [0,10 ; 0,29] | non compté | +0,21 [0,00 ; 0,44] | +0,19 [0,08 ; 0,32] |
| Avec tir, dans le même groupe | +0,22 [0,16 ; 0,31] | non compté | +0,13 [−0,14 ; 0,59] | +0,18 [0,04 ; 0,41] |

Sans tir, le lien tient donc surtout par le Belize. En Savane il baisse (+0,14), et trois dates d'orage ne permettent pas de dire s'il est assuré ; au Vietnam il tombe à presque zéro. Avec tir, la Savane n'est pas comptée, puisqu'elle n'a que deux séances. Le test prévu porte sur tous les sons ensemble : « démontré » ne veut pas dire que le lien se retrouve à l'intérieur de chaque groupe.

### Ce que cela fait aux alertes

On se place au seuil qui laisse 10 sons sans tir sur 100 au-dessus (seuil lu sur les sons jugés, il sert à comparer et n'annonce pas une performance). Moyenne des jeux à poids égal, trois sans tir et deux avec tir (sans la Savane) :

| Part au-dessus du seuil | Sans tir : tiers où « Rain » est le plus haut / les autres | Écart | Avec tir : tiers haut / les autres | Écart |
|---|---|---|---|---|
| BirdNET 2.4 | 10 % / 10 % | 0 point [−4 ; +9] | 79 % / 68 % | +11 points [+4 ; +19] |
| BirdNET 3.0.1 | 14 % / 8 % | +6 [+1 ; +7] | 78 % / 65 % | +13 [+3 ; +24] |
| Perch 2.0 + logistique | 11 % / 10 % | +1 [−2 ; +9] | 75 % / 71 % | +4 [−5 ; +13] |
| Perch 2.0 sans entraînement | 21 % / 5 % | +16 [+2 ; +36] | 95 % / 86 % | +9 [+7 ; +12] |

**Cette moyenne cache des jeux de sens contraire.** Écart entre le tiers haut et les autres, sons sans tir, en points :

| Modèle | Belize (471 groupes) | Savane (3 dates, sans intervalle) | Vietnam (3) |
|---|---|---|---|
| BirdNET 2.4 | −4 [−6 ; −2] | +9 | −5 [−7 ; +15] |
| BirdNET 3.0.1 | 0 [−2 ; +2] | +4 | +13 [0 ; +15] |
| Perch 2.0 + logistique | −8 [−9 ; −6] | +12 | −2 [−7 ; +20] |
| Perch 2.0 sans entraînement | +8 [+6 ; +10] | +27 | +14 [−8 ; +62] |

Pour BirdNET 2.4, le « 0 point » de la moyenne ne veut donc pas dire « aucun effet ». Au Belize, les fausses alertes sont moins nombreuses quand le nombre est élevé (7 % contre 11 %), ce qui s'accorde avec la courbe ci-dessus : passé le milieu, le score y redescend. En Savane, elles sont plus de deux fois plus nombreuses (16 % contre 7 %), mais trois dates d'orage ne démontrent rien : 79 des 115 alertes du tiers haut viennent d'un seul fichier d'orage. On ne sait donc pas dire si un nombre élevé annoncera plus ou moins de fausses alertes en Guyane.

Avec tir, une première version comptait la Savane avec 12 groupes trop fins. Sans elle, l'écart de BirdNET 3.0.1 descend de +21 à +13 points, et celui de la tête sur Perch, de +9 à +4, n'est plus assuré. Les deux autres ne changent presque pas.

La sortie de Perch sans entraînement est la seule dont l'écart va dans le même sens partout. Une partie de ce lien vient sans doute de la parenté des deux réponses, qui sortent du même réseau : on ne sait pas séparer cette parenté d'un effet du son. L'étude des tirs avait déjà vu des orages parmi les erreurs de Perch en savane.

**À cible présente, la lecture est fragile.** Un tir est un bruit large, et Perch peut lui répondre un peu « Rain ». Un tir fort ferait alors monter à la fois le score et le nombre. Le niveau entre 0,6 et 1,2 kHz ne se lit pas du tout ici, puisque le tir y a de l'énergie.

## Kwata

Deux jeux comptent, iNaturalist (terrain ; 4 sons sur 55 ont une date, l'heure et la saison ne se vérifient donc pas) et le Tierstimmenarchiv (zoos) : 78 sons sans atèle et 39 avec.

**Dix extraits écartés.** Le Tierstimmenarchiv contient onze extraits montés, dont la fiche ne donne pas le lieu. Pour dix d'entre eux, la bande d'origine est déjà dans le jeu : ils répètent le même son, et trois des quatre positifs viennent de bandes à l'espèce douteuse. Le projet a décidé de les écarter (décision n° 301, [jeux-importes.md](../../documentation/tirs-pluie-kwata/jeux-importes.md)), mais la base les contient encore ; le programme les retire donc à la lecture. Le onzième (TSA-1297), dont la bande manque, est gardé et forme un groupe à lui seul. Avant ce retrait, le calcul portait sur 84 et 43 sons, et ces onze extraits, tirés de bandes différentes, formaient à tort un seul groupe. Les conclusions ne changent pas (−0,18 puis −0,16 sans atèle, −0,02 puis −0,01 avec).

| Lien de BirdNET 2.4 avec « Rain » | iNaturalist | Tierstimmenarchiv | Moyenne (testée) |
|---|---|---|---|
| sans atèle | −0,11 [−0,37 ; 0,35] (34 sons) | −0,21 [−0,49 ; 0,10] (44) | −0,16 [−0,35 ; 0,12], non démontré |
| avec atèle | +0,47 [0,06 ; 0,74] (21) | −0,48 [−0,81 ; 0,11] (18) | −0,01 [−0,27 ; 0,32], non démontré |

La moyenne proche de zéro, avec atèle, cache deux jeux de sens contraire : elle ne veut pas dire « aucun effet ». BirdNET 3.0.1 et la tête sur Perch montrent la même opposition. Le calcul à l'intérieur d'un même groupe n'apprend rien ici, car la plupart des groupes n'ont qu'un ou deux sons. Il y a trop peu de sons pour regarder la forme du lien par moitié. Aucun des deux jeux ne vient d'un enregistreur posé en forêt pendant des semaines, et Perch a appris sur des sons de ces deux sources.

## Faut-il en faire quelque chose ?

- **Ne rien corriger et ne rien écarter.** L'effet sur les fausses alertes change de sens d'un jeu à l'autre, et au Belize le lien s'inverse en cours de route : une correction du type « retirer un peu de score quand le nombre monte » ferait du tort. La décision n° 300 tient.
- **Garder le nombre à côté des fausses alertes de tirs.** Si la file d'écoute des tirs montre beaucoup de fausses alertes, le nombre dira si elles se concentrent là où il est élevé.
- **Ne pas se servir du seuil de la sortie brute « coup de feu » de Perch** sans regarder ce nombre : c'est la sortie qui y est la plus liée.

## Comment l'application pourrait le montrer

Proposition, rien n'est fait.

1. **À l'écoute**, une petite ligne grise sous le spectrogramme, seulement quand le `rang` du son dépasse 0,9 : « Bruit de fond de type pluie plus fort que dans 9 enregistrements sur 10 de ce point d'écoute. » Elle ne dit pas qu'il pleut. Elle paraît **après** la réponse, comme le score du modèle, pour ne pas orienter l'oreille.
2. **Au point d'écoute**, dans les précisions : « 12 enregistrements sur 140 ont un bruit de fond de type pluie élevé. Une espèce discrète a pu y passer inaperçue. » Il faudrait d'abord avoir montré, sur des sons écoutés, que l'on manque plus de présences dans ces enregistrements : ce n'est pas le cas aujourd'hui.
3. **Jamais** un filtre, une couleur d'alerte, le nombre brut (« 2,3 » ne veut rien dire pour un naturaliste) ou le mot « pluie » seul.
4. Le rang demande au moins 20 enregistrements du même point d'écoute. En dessous, ne rien afficher.
5. Le rang doit être calculé sur **tous** les enregistrements du point d'écoute. L'outil ne compare que ceux de sa table : avec l'option `--liste`, la phrase du point 1 serait fausse. La colonne `rang_sur` donne le nombre d'enregistrements comparés, à écrire à côté.

Le mot « pluie » ne pourra s'écrire sans précaution qu'après l'écoute de la file `pluie_perch_v1`.

## Limites

- Un lien n'est pas une cause. Pour savoir si la pluie elle-même fait monter le score, il faudrait ajouter de la pluie enregistrée à des sons connus et les encoder de nouveau.
- Une corrélation de rang résume une courbe par un seul chiffre. La forme n'a été regardée qu'après coup, par moitiés et par dixièmes.
- Les jeux publics ne viennent pas de nos sites, et leurs étiquettes n'ont pas été réécoutées.
- L'intervalle est un peu étroit : sur des scores inventés sans lien, avec les vrais nombres et les vrais groupes, il contient zéro 93 fois sur 100 au lieu de 95. C'est pourquoi un verdict demande aussi la simulation. Celle-ci a sa propre limite : avec trois groupes, la ressemblance entre sons d'un même groupe est mal mesurée.
- L'heure et la saison ne sont vérifiées qu'au Belize, le lieu nulle part de façon sûre.
- La réponse « Rain » est la moyenne des fenêtres de 5 secondes du son. Une averse courte dans un long fichier s'y voit peu.

## Refaire

```
uv run --no-sync python scripts/covariable_pluie/covariable.py --detecteur Gunshot --source rain --immuable --sortie rapports/swarm-janvier/covariable-pluie/Gunshot
uv run --no-sync python scripts/covariable_pluie/covariable.py --detecteur Kwata --source deux --immuable --sortie rapports/swarm-janvier/covariable-pluie/Kwata
uv run --no-sync python scripts/covariable_pluie/covariable.py --detecteur Blanci --source rain --liste <liste des extraits de développement> --sortie rapports/swarm-janvier/covariable-pluie/Blanci
uv run --no-sync python scripts/covariable_pluie/covariable_etude.py
```

La dernière commande a pris 16 minutes sur une machine chargée, surtout pour la simulation. Avec `--projets Kwata`, elle ne refait que ce projet et garde les lignes des autres ; avec `--courbe`, elle ne refait que la forme du lien, en moins de deux minutes.

Il faut aussi les niveaux de `scripts/signal_pluie/pluie_mesures.py`, les scores de `scripts/tirs_pluie_kwata/comparer.py` et ceux de `scripts/erreurs_detecteur/`. Les tableaux (`tests.csv`, `liens.csv`, `tiers.csv`, `accord.csv`, `effectifs.csv`, `moities.csv`, `dixiemes.csv` et `par_groupe.csv` pour la forme du lien ; `par_groupe.csv` garde les noms de la base et n'a pas d'intervalle) sont écrits dans `rapports/swarm-janvier/covariable-pluie/etude/`, non versionné.
