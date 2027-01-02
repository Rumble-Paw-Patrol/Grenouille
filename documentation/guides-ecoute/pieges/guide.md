# Ce qui trompe Perch dans nos forêts

À lire après le guide des [tirs](../tirs/guide.md) ou du [kwata](../kwata/guide.md), avant d'ouvrir la file d'écoute. Perch est le programme qui note les sons et choisit ceux qu'on écoute. Cette page montre les formes qu'il note le plus haut dans nos enregistrements de Guyane. **Personne n'a écouté ces sons** : une famille est une forme vue sur l'image, pas une cause. Les causes citées sont seulement possibles. Une forme fréquente ici n'est pas pour autant un piège : certaines sont aussi celles des vrais sons, et la dernière colonne de chaque tableau le dit.

![Huit dessins de sons : tir et hennissement dessinés, et six formes que Perch note haut](formes.png)

*Huit sons de synthèse, calculés par ordinateur : aucun n'est un enregistrement. Le temps va de gauche à droite, le grave est en bas, le plus noir est le plus fort. Les deux « repères » rappellent ce qu'on cherche ; le hennissement est celui d'un autre atèle, aucune mesure publiée n'existant pour le kwata. Pour entendre le deuxième dessin : `uv run --no-sync python scripts/guides_ecoute/pieges.py ecouter claquement` (autres noms : `tir`, `serie`, `bouffee`, `hennissement`, `arche`, `froissement`, `traits`).*

## File des tirs

**Attendez-vous à des claquements très brefs : 87 fenêtres sur 100** parmi les mieux notées [81 à 92]. Un trait vertical fin, du grave jusqu'en haut de l'image, qui dure environ 0,05 seconde.

| Ce qu'on voit | Part des 300 fenêtres | Causes possibles, autres qu'un tir | Mélanges de tirs publics qui ont cette forme, à 20 puis à 30 décibels (entre parenthèses : du jeu public le plus bas au plus haut) |
|---|---|---|---|
| **Claquement isolé** : un à trois traits fins, le plus souvent dans un souffle continu et fort | 64 % [52 ; 73] | goutte tombée sur le boîtier ou près du micro, sous la pluie ou après ; l'eau qui goutte trompe déjà les détecteurs de tirs [1] | 9 % (4 à 16), puis 0 % (0 à 1) |
| **Claquements en série** : quatre traits ou plus en 5 secondes, sans rythme régulier | 23 % [15 ; 33] | gouttes ; insecte ; choc répété sur le boîtier ; craquement de branche, s'il s'étale sur une seconde ou plus | 4 % (1 à 9), puis 1 % (0 à 2) |
| **Bouffée** : bandes larges de plus de 0,2 seconde, souvent plusieurs, parfois très graves | 5 % [2 ; 10] | vent ; animal ou personne près du micro | 18 % (8 à 36), puis **80 %** (55 à 95) : c'est la forme d'un tir fort, dans les trois jeux |
| **Froissement** : une bande d'environ 0,15 seconde | 5 % [2 ; 9] | feuillage, aile | **47 %** (29 à 71), puis 16 % (4 à 35) : c'est la forme la plus fréquente d'un tir moyen dans deux jeux sur trois |
| **Rien de net** dans un fond très fort | 3 % [1 ; 5] | pluie forte | 11 % (0 à 30), puis 1 % (0 à 2) |

La dernière colonne porte sur 330 mélanges, faits par ordinateur avec **183 tirs publics différents** et nos fonds, à 20 puis à 30 décibels au-dessus du bruit. Un même tir y revient jusqu'à 18 fois. Les tirs viennent de trois jeux (Belize, savane, Vietnam), 110 mélanges chacun, et les parts changent beaucoup d'un jeu à l'autre : retenez l'ordre de grandeur, pas le chiffre. Le reste (11 %, puis 2 %) tombe dans deux formes de la file du kwata, arches et traits fins. **Une bouffée ou un froissement n'est donc jamais un piège par sa seule forme : écoutez-les comme des tirs possibles.** Ces deux familles sont rares dans la file (31 fenêtres sur 300), mais ce sont celles à écouter avec le plus de soin.

**Ce qui fait pencher vers un vrai tir**

- Un coup net, **puis un grave qui traîne** sous 1 000 Hz. Placés dans nos fonds à 20 décibels au-dessus du bruit, la moitié des mélanges de tirs publics gardent ce grave au moins 0,18 seconde (59 % au Belize, 61 % en savane, mais 32 % au Vietnam) : **son absence n'écarte pas un tir**. À l'inverse, neuf claquements de notre file sur dix le perdent en moins de 0,13 seconde.
- **Une bande large et longue qui commence d'un coup, avec du grave dessous**, même si elle ressemble à une bouffée de vent : à 30 décibels, 96 mélanges de tirs publics sur 100 de cette forme (95 à 98 selon le jeu) gardent un grave au moins 0,18 seconde. C'est aussi le cas de 8 des 16 bouffées de notre file : l'image seule ne tranche pas.
- Un son plus long que le trait d'un clic : 0,2 à 0,3 seconde pour un tir public ordinaire à 20 décibels, 0,05 pour un claquement.
- Un seul coup, ou deux, dans un extrait sans pluie. C'est un indice faible : on peut tirer entre deux averses.

**Ce qui fait pencher vers un piège** : plusieurs traits fins semblables dans l'extrait, un souffle de pluie, aucun grave après le coup. La largeur ou la durée d'une bande n'en fait pas partie.

**Ce qui oblige à répondre « coup de feu douteux »**

- Un claquement seul, bref, sans queue, dont vous ne reconnaissez pas la cause. **Être bref ne suffit pas pour dire non** : à 20 décibels, 9 mélanges de tirs publics sur 100 prennent cette même forme (4 à 16 selon le jeu), et 13 sur 100 (5 à 25) si l'on ajoute les claquements en série.
- Une bouffée ou un froissement isolé, quand vous n'entendez ni clairement un tir, ni clairement le vent, un animal ou du feuillage.
- Un coup suivi d'un grave, mais couvert par la pluie ou le vent.
- Une attaque coupée par le début ou la fin de l'extrait.

Si vous reconnaissez la cause, répondez « faux ami » avec son code : `gouttes`, `branche`, `insecte`, `vent`, `equipe`. Il faut l'avoir **entendue** : une image de bouffée ne suffit pas pour écrire `vent`. Gardez `branche` pour ce que décrit le guide des tirs, un craquement et du feuillage étalés sur une à plusieurs secondes, pas pour un trait seul de 0,05 seconde.

## File du kwata

**Ici, aucune forme ne domine, et la note de Perch aide peu** : les fenêtres les mieux notées ressemblent beaucoup à des fenêtres prises au hasard, au même endroit et à la même heure (colonne « Au hasard »).

| Ce qu'on voit | Part des 300 fenêtres | Causes possibles | Au hasard | Mélanges de sons d'atèles publics qui ont cette forme, à 10 puis à 20 décibels (entre parenthèses : les deux jeux publics) |
|---|---|---|---|---|
| **Rien de net** : des bandes continues, de petits traits faibles | 29 % [24 ; 34] | cri trop faible pour se voir, ou rien | 51 % | 5 % (2 et 7), puis 0 % |
| **Arches nettes** : un sifflement, souvent fort, qui monte de 1,5 à 5 kHz et redescend, souvent deux fois de suite, en une seconde environ | 15 % [9 ; 22] | piauhau hurleur (*Lipaugus vociferans*) : ses deux notes glissent jusqu'à 5 kHz, dans un cri d'environ 1,5 seconde [2], l'un des plus forts connus chez les oiseaux [3] | 13 % | voir la ligne suivante |
| **Autres sons entre 1,5 et 5 kHz**, que notre règle range avec les arches : notes, bandes, **parfois des traits empilés répétés** | 6 % | oiseaux, insectes, **ou cri** : 4 de ces 19 images ont la forme à écouter avec soin | 2 % | 31 % (27 et 35), puis 27 % (24 et 31), arches et autres sons ensemble |
| **Froissements** : une bande verticale floue de 0,1 à 0,2 seconde, sans hauteur | 14 % [10 ; 18] | feuillage, aile, animal près du micro | 1 % | 18 % (12 et 24), puis 21 % (17 et 25) |
| **Traits fins** : lignes courtes, souvent répétées | 13 % [8 ; 19] | oiseau, grenouille, insecte | 24 % | 28 % (25 et 31), puis 6 % (1 et 12) |
| **Claquements**, isolés ou en série | 15 % [12 ; 19] | comme pour les tirs | 9 % | 15 % (13 et 17), puis 13 % (6 et 19) |
| **Bouffées**, de plus de 0,2 seconde | 7 % [4 ; 10] | vent, chocs, **ou cri rauque** : quelques images montrent des traits empilés | 0 % | 3 % (2 et 5), puis **33 %** (26 et 39) |

La dernière colonne porte sur 220 mélanges, faits par ordinateur avec **42 sons d'atèles publics seulement** et nos fonds. Un même son y revient jusqu'à 12 fois ; 8 des 42 sont des kwatas (*Ateles paniscus*), les autres surtout des atèles d'autres espèces. Ces parts sont donc peu précises. Les arches nettes ne sont guère plus fréquentes parmi les fenêtres bien notées qu'au hasard : elles sont surtout communes à nos trois points d'écoute.

**Ce qui fait pencher vers un vrai cri** : une voix, avec des traits empilés à intervalles égaux ; au moins trois montées ou descentes, qu'on peut compter ; entre 0,4 et 3,5 secondes ; l'essentiel sous 5,3 kHz. C'est la règle du guide du kwata, rien n'y est ajouté.

**Ce qui fait pencher vers un piège** : une arche nette et lisse, un seul trait qui monte puis descend, toujours à la même hauteur ; une note simple répétée. Une bande sans hauteur est un indice faible : à 20 décibels, la moitié des mélanges d'atèles publics (51 et 56 % selon le jeu) ont la forme d'un froissement ou d'une bouffée.

**Ce qui oblige à répondre « kwata douteux »**

- Un cri rauque à traits empilés, sans montées et descentes qu'on puisse compter. Perroquet, caracara, toucan, singe : l'image ne tranche pas.
- Une voix faible sous une arche, un chœur d'insectes ou la pluie. **Écoutez aussi derrière l'arche** : ce sifflement est souvent si fort qu'il attire l'œil, et un autre animal peut crier au même moment.
- Tout premier cri que vous croyez être d'un kwata, même net : il attend la réécoute prévue par le guide.

Les sons d'atèles publics se répartissent dans presque toutes ces familles. **La forme seule n'écarte donc jamais un kwata.**

## Quand, et combien de fois

- **Heures.** Ces formes viennent à toute heure entre 5 h et 20 h. Les files n'ont rien entre 20 h et 5 h : nos micros n'enregistraient pas.
- **Dans un même enregistrement de 2 minutes**, une autre fenêtre est aussi bien notée une fois sur cinq pour les tirs, et 13 fois sur 100 pour le kwata.
- **Dans une même journée**, les autres enregistrements sont aussi bien notés trois à quatre fois plus souvent que d'ordinaire (environ 3 % contre 0,9 %). Une journée pluvieuse peut donc remplir plusieurs lignes de la file. Jugez chaque extrait seul.

## Comment on a mesuré

- **Sons.** 34 145 enregistrements de 2 minutes que personne n'a écoutés, sur trois points d'écoute et treize mois ; le lot de test et les points d'écoute de test sont écartés d'abord. Pour chaque projet, les 100 enregistrements les mieux notés de chaque point, une fenêtre de 5 secondes chacun, soit 300 fenêtres. En face, 300 fenêtres prises au hasard, au même point, le même mois et à la même heure.
- **Familles.** Des règles sur l'image, réglées en regardant une fenêtre sur deux. Sur l'autre moitié, jamais regardée avant, chaque part change de 7 points au plus. Une fenêtre n'a qu'une famille, même si elle contient plusieurs sons.
- **Arches.** La règle range 65 fenêtres bien notées et 45 au hasard avec les arches. Leurs 110 images, mêlées et sans indication d'origine, ont été relues à l'œil par le programme d'IA qui a fait l'étude, pas par un naturaliste : 46 et 40 montrent une arche nette. Aucun seuil simple ne sépare bien les autres, la règle est donc restée telle quelle.
- **Accord avec Perch.** On a regardé si les cinq sons que Perch juge les plus proches, un autre jour, sont de la même famille, et on a comparé à 1 000 mélanges au hasard des familles. L'accord est net pour les claquements isolés de la file des tirs (85 %, 64 % par hasard), les séries (57 %, 23 %) et les bouffées (48 %, 5 %) de cette file, et pour les arches (67 %, 21 %) et les froissements (31 %, 14 %) de celle du kwata. Il est faible pour les traits fins (22 %, 13 %) et les séries (12 %, 5 %) du kwata. Il ne se distingue pas du hasard pour les froissements des tirs (11 %, 5 %, mais 15 fenêtres seulement), ni pour les claquements isolés (14 %, 10 %) et les bouffées (8 %, 7 %) du kwata : pour ces trois-là, nos données ne permettent pas de dire si ce sont de vraies familles.
- **Pluie.** Le fond des claquements de la file des tirs est, en médiane, 11 décibels plus fort que celui des fenêtres prises au hasard au même point, et la sortie « goutte » de Perch y est bien plus haute. Cela va avec la pluie, sans la prouver : c'est le même programme qui parle deux fois.
- **Intervalles** entre crochets, pour les parts de nos fenêtres : à 95 %, par 1 000 tirages avec remise des blocs point d'écoute et mois.
- **Sons publics.** Comme les mêmes sons reviennent, la précision dépend du nombre de séances d'enregistrement (83 pour les tirs, 28 pour les atèles), pas du nombre de mélanges. À 95 %, par 1 000 tirages avec remise des séances dans chaque jeu : claquement isolé à 20 décibels, 9 % [2 ; 17] ; bouffée à 20 décibels, 18 % [5 ; 31], et à 30 décibels, 80 % [75 ; 85] ; bouffée d'atèle à 20 décibels, 33 % [19 ; 49]. Pour les tirs, ces intervalles sont sans doute trop étroits : la savane n'a que deux séances, et ils ne disent rien d'un quatrième jeu. L'écart entre les jeux, dans les tableaux, est le meilleur avertissement.

**Limites.** Trois points d'écoute seulement, qui diffèrent déjà : les claquements isolés font 33 % des fenêtres de l'un et 83 % d'un autre. Vos files viennent aussi d'autres points. Il peut y avoir de vrais tirs ou de vrais cris parmi ces fenêtres : personne n'a vérifié, et aucune part d'erreur de Perch ne peut en être tirée. Aucun tir public ne vient de Guyane, et 3 seulement des 42 sons d'atèles en viennent ; 20 ou 30 décibels ne sont pas une distance. Les conseils de tri n'ont pas été essayés sur des auditeurs.

**Références.** [1] [Acoustical Society of America, 2 décembre 2025](https://acoustics.org/neural-network-helps-detect-gunshots-from-illegal-rainforest-poaching/), communiqué sur les travaux de N. Dhar. [2] [Titze et Johnson 2026](https://ncvs.org/can-you-scream-like-a-piha-bird-at-a-ballgame/), lettre du National Center for Voice and Speech. [3] [Németh 2004](https://doi.org/10.1080/09524622.2004.9753527), *Bioacoustics* 14(3) : 225–228 ; titre et citations lus, article non lu. Les autres causes sont de bon sens, sans source.
