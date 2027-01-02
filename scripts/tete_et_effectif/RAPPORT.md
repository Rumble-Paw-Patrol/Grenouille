# Pourquoi la tête devient moins bonne ailleurs quand on écoute plus, et comment la régler

2 janvier 2027, fait en autonomie. Simulation sur des jeux publics déjà étiquetés : personne n'a écouté de son pour ce rapport, et aucun enregistrement de Guyane n'y entre. Les règles de conclusion étaient écrites avant les mesures ([PROTOCOLE.md](PROTOCOLE.md)) ; les changements y sont notés à la fin.

## La réponse

- **Pour les tirs (Belize), la cause principale est la composition des écoutes choisies par un score, pas leur nombre.** La baisse vient des nouveaux sons avec tir et des nouveaux sons sans tir ajoutés ensemble. En moyenne, les nouveaux sons avec tir pèsent le plus, mais surtout à cause de savane. Le remède, lui, passe par les sons sans tir : si l'on remplace ceux que le score a choisis par d'autres pris au hasard, la baisse entre 100 et 400 écoutes passe de 0,08 à 0,02 de précision moyenne (AP), et les nouveaux sons avec tir ne nuisent presque plus.
- **Pour la pluie, la cause est différente, et ce remède ne marche pas.** Dans CoarseSoundNet, quand la cible est à 5 %, l'AP ailleurs baisse aussi, de 0,83 à 0,79. Mais 0,79 est le niveau que donnent des écoutes prises au hasard, sans aucun score. C'est le départ qui est favorable : les cent premières écoutes contiennent surtout les sons de pluie les mieux notés par Perch. Quand les autres sons de pluie du terrain arrivent, l'avance disparaît. Elle ne se voyait que sur un petit jeu, ESC-50 (40 extraits de pluie).
- **Le réglage fixe aggrave la perte, mais ne l'explique pas seul.** Diviser C par l'effectif en regagne 59 à 78 %. Mais 100 écoutes tirées parmi les 400, avec le réglage d'origine, ne font pas mieux que les 400.
- **Aucun des neuf réglages ne gagne selon la règle fixée d'avance.** Ceux qui aident ailleurs coûtent sur le terrain écouté, ou échouent pour la pluie. Le réglage général reste donc C = 0,001.
- **Pour les tirs, la tête qui part de la sortie de Perch est la meilleure piste** : au Belize, 0,13 d'AP de plus ailleurs à 400 écoutes, et rien de perdu sur place. C'est un seul terrain. Pour la pluie, elle perd 0,06 ailleurs dans un terrain sur deux.
- **À éviter pour un modèle qui doit servir ailleurs : choisir C en écartant des points d'écoute du même terrain.** C'est le pire réglage mesuré au Belize : 0,12 d'AP de moins ailleurs.

L'AP note un classement : 1 si tous les sons cherchés sont devant. C règle la liberté de la tête : plus il est grand, plus elle colle aux sons appris.

![Précision moyenne au Belize selon le nombre d'écoutes et le réglage](resultats/tete_et_effectif.png)

*Belize, moyenne de quatre cas : cible à 1 % et 5 %, recette prolongée ou suivie de la file du kit, 12 répétitions chacun.*

## Ce qui a été fait

Les écoutes sont celles de `scripts/ecoute_guidee/` : mêmes jeux, mêmes tirages, mêmes sons écoutés pour tous les réglages. Trois terrains : Belize (tirs), CoarseSoundNet et EDANSA (pluie). Chaque tête est jugée sur les jeux d'autres publications (« ailleurs », la mesure principale) et sur 30 % de points d'écoute mis de côté (« sur place », plus favorable : mêmes micros, mêmes auteurs). Il y a 12 répétitions par cas pour les deux premiers terrains et 8 pour EDANSA, au lieu des 20 prévues, à cause du temps de calcul ; ce choix a été fait avant de lire les résultats. Une exception : dans CoarseSoundNet à 1 %, une répétition (la graine 4) a un terrain trop petit et s'arrête à 200 écoutes ; il n'en reste que 11 à 400.

**Contrôle.** Avec C = 0,001, on retrouve les AP déjà publiées à 0,0025 près, sauf une valeur sur ESC-50, à 0,0086, au-delà de la limite de 0,005 fixée. Elle a été vérifiée : scikit-learn s'arrête un peu avant la solution exacte ; avec une tolérance plus fine, il donne la même valeur que cette étude.

## La cause

Au Belize, avec C fixe, l'AP ailleurs passe de 0,74 à 100 écoutes à 0,66 à 400. « Part regagnée » : ce que chaque essai récupère de cette perte, du plus petit au plus grand des quatre cas.

| Hypothèse | Essai | Part regagnée | La même, sans savane | Conclusion |
|---|---|---|---|---|
| H1, le frein s'affaiblit | C divisé par l'effectif | 59 à 78 % | 65 à 83 % | premier essai réussi |
| | 100 écoutes tirées parmi les 400, C fixe | −64 à 46 % | −203 à −44 % | second essai manqué : **non retenue seule** |
| H2, la part de positifs change | 100 écoutes, part de positifs d'origine | −9 à 36 % | −27 à 59 % | non retenue |
| H3, peu de points d'écoute | même poids à chaque point d'écoute | 12 à 56 % | 75 à 160 % | non retenue, sauf sans savane |
| H4, négatifs qui se ressemblent | moitié des négatifs, les plus variés | 19 à 43 % | −45 à 35 % | contribue, mais seulement par savane |
| H5, négatifs choisis par un score, trop proches de la cible | négatifs pris au hasard | 102 à 134 % | 171 à 200 % | **retenue** |

Sans savane, l'un des quatre cas perd moins de 0,02 : sa part n'est pas calculée, et la colonne porte sur trois cas.

- **H5 est la seule hypothèse retenue par la règle fixée d'avance.** Le gain est présent dans les 12 répétitions sur 12 des quatre cas. Elle a été ajoutée à la liste demandée, avant les mesures. Cette règle mesure ce qu'un essai regagne : elle désigne un remède, et ne dit pas à elle seule quels sons ont fait baisser l'AP. Les deux contrôles qui suivent, décidés après coup, répondent à cette question.
- **Avec des négatifs au hasard, la baisse disparaît presque.** Ils aident déjà un peu à 100 écoutes (0,78 au lieu de 0,74). On a donc refait l'essai aux deux paliers. La perte restante est de 0,02, 0,03, −0,01 et 0,01, contre 0,10, 0,06, 0,07 et 0,10 : moins de la moitié dans trois cas sur quatre, un peu plus (52 %) à 1 % avec la file du kit.
- **Les nouveaux positifs pèsent plus que les nouveaux négatifs, en moyenne.** C'est le résultat de l'essai croisé, détaillé dans le tableau ci-dessous. Ajouter aux cent premières écoutes les seuls nouveaux positifs fait tomber l'AP de 0,74 à 0,67 ; les seuls nouveaux négatifs, à 0,70 ; les deux, à 0,66. Les positifs pèsent le plus dans trois cas sur quatre. À nombre égal (cent écoutes, mêmes nombres de positifs et de négatifs), l'écart est plus net en moyenne, 0,68 contre 0,72, mais il vient des deux cas à 1 % : à 5 %, les négatifs pèsent plus avec la recette prolongée, et on ne départage pas les deux avec la file du kit.
- **Ce poids des positifs tient à savane.** À nombre égal, les nouveaux positifs font passer ce jeu de 0,90 à 0,74, et les nouveaux négatifs le laissent à 0,90. Sans savane, l'ordre s'inverse quand on ajoute tous les nouveaux sons (0,65 avec les positifs, 0,61 avec les négatifs, contre 0,66 au départ), et l'écart est trop petit pour conclure à nombre égal (0,64 et 0,63). Comme savane ne contient que deux séances de tir, le Belize seul ne dit pas laquelle des deux classes pèserait le plus dans un autre lieu. Pour la pluie, ce sont aussi les positifs, mais pour une autre raison (section suivante).
- **Les deux classes agissent l'une sur l'autre.** Avec des négatifs pris au hasard, changer les positifs ne change presque rien : 0,77 avec ceux des cent premières comme avec ceux des 400. Les nouveaux positifs ne nuisent que face à des négatifs choisis par un score.
- **Les négatifs les plus proches de la cible sont bien ceux qui nuisent ailleurs.** Garder seulement la moitié des négatifs la plus éloignée des positifs donne 0,79, contre 0,67 pour une moitié au hasard : 130 à 185 % de la perte, dans 12 répétitions sur 12 des quatre cas. Ce sont aussi les plus utiles sur place, où l'AP tombe de 0,82 à 0,64. Ce n'est donc pas un réglage à conseiller.
- **Mais ils ne deviennent pas plus proches quand on écoute plus.** La ressemblance moyenne (cosinus) entre positifs et négatifs passe de 0,36 à 0,34 ou 0,36 à 1 %, où la perte est pourtant de 0,10 et 0,06. Elle ne monte qu'à 5 %, de 0,30 à 0,33 ou 0,35. Ces sons sont là dès les cent premières écoutes ; leur proximité explique pourquoi le remède marche, pas à elle seule la baisse de 100 à 400.
- **La répartition entre points d'écoute n'explique pas le remède.** Des négatifs au hasard, mais pris en même nombre dans chaque point d'écoute que ceux du score, regagnent encore 73 à 99 % de la perte. Une confusion demeure : les négatifs au hasard, comme les plus éloignés de la cible, se ressemblent aussi moins entre eux (cosinus de 0,22 à 0,25, contre 0,30). L'essai H4, qui ne vise que cette variété, regagne beaucoup moins (19 à 43 %), mais aucun essai ne sépare complètement les deux.

AP ailleurs au Belize, C fixe. « Nouveaux » veut dire : ceux des 400 écoutes, cent premières comprises.

| Ce qu'apprend la tête | 1 %, recette prolongée | 1 %, file du kit | 5 %, recette prolongée | 5 %, file du kit | Moyenne | Sans savane |
|---|---|---|---|---|---|---|
| Les cent premières écoutes | 0,73 | 0,73 | 0,75 | 0,75 | 0,74 | 0,66 |
| *Tous les nouveaux sons ajoutés* | | | | | | |
| Nouveaux positifs seulement | 0,67 | 0,60 | 0,75 | 0,67 | 0,67 | 0,65 |
| Nouveaux négatifs seulement | 0,70 | 0,70 | 0,71 | 0,70 | 0,70 | 0,61 |
| Les deux : les 400 écoutes | 0,63 | 0,66 | 0,68 | 0,65 | 0,66 | 0,63 |
| *Cent écoutes, à nombre égal* | | | | | | |
| Positifs tirés parmi ceux des 400 | 0,66 | 0,57 | 0,76 | 0,72 | 0,68 | 0,64 |
| Négatifs tirés parmi ceux des 400 | 0,72 | 0,72 | 0,73 | 0,71 | 0,72 | 0,63 |
| Les deux | 0,67 | 0,66 | 0,72 | 0,66 | 0,67 | 0,62 |
| Négatifs pris au hasard | 0,78 | 0,78 | 0,77 | 0,76 | 0,77 | 0,70 |
| Positifs des 400, négatifs au hasard | 0,77 | 0,75 | 0,78 | 0,76 | 0,77 | 0,70 |

- **Le frein et la composition agissent ensemble.** Avec un C presque nul, la perte disparaît : 0,77 à 100, 200 et 400 écoutes. La tête se réduit alors à l'écart entre le positif moyen et le négatif moyen, trop simple pour apprendre les détails du terrain. Plus C est grand, plus la perte est forte : avec C = 10, l'AP passe de 0,62 à 0,45.
- **Pourquoi H1 échoue à son second essai.** Passer de 400 à 100 écoutes resserre le frein, mais retire aussi des exemples. Les deux effets s'annulent à peu près. Avec C fixe et cent écoutes dans les deux cas, les cent premières (0,74) battent cent sons tirés des 400, même avec la part de positifs d'origine (0,67) : à nombre égal, c'est bien leur composition qui change tout.
- **Le cas de H3 reste ouvert.** Donner le même poids à chaque point d'écoute aide surtout Albufera (de 0,35 à 0,47), mais fait baisser savane (de 0,72 à 0,68).

La même règle appliquée avec un frein constant pour tous les essais garde H5 (64 à 103 %) et écarte H4.

### Pour la pluie, une avance de départ qui disparaît

La règle fixée d'avance ne porte que sur le Belize. Cette lecture a été ajoutée après deux relectures du rapport. Elle porte sur CoarseSoundNet à 5 % de cible, seul cas de pluie où la perte dépasse 0,02. AP avec C fixe, 12 répétitions ; les deux chiffres sont la recette prolongée, puis la file du kit.

| Ce qu'apprend la tête | Ailleurs | ESC-50 seul | EDANSA seul |
|---|---|---|---|
| Les cent premières écoutes | 0,83 et 0,83 | 0,64 et 0,64 | 0,86 et 0,86 |
| Les 400 écoutes | 0,79 et 0,79 | 0,47 et 0,47 | 0,90 et 0,90 |
| Les 400, négatifs pris au hasard (H5) | 0,78 et 0,78 | 0,45 et 0,45 | 0,89 et 0,89 |
| Les 400, même poids à chaque point d'écoute (H3) | 0,76 et 0,76 | 0,37 et 0,37 | 0,90 et 0,90 |
| Les 400 négatifs, positifs des cent premières | 0,83 et 0,84 | 0,63 et 0,64 | 0,87 et 0,87 |
| *Cent écoutes, à nombre égal* | | | |
| Positifs tirés parmi ceux des 400 | 0,80 et 0,80 | 0,52 et 0,52 | 0,88 et 0,88 |
| Négatifs tirés parmi ceux des 400 | 0,83 et 0,83 | 0,63 et 0,63 | 0,86 et 0,86 |
| Négatifs pris au hasard | 0,82 et 0,82 | 0,60 et 0,60 | 0,85 et 0,86 |
| Positifs des 400, négatifs au hasard | 0,79 et 0,79 | 0,49 et 0,49 | 0,87 et 0,87 |
| *Sans aucun score* | | | |
| Cent écoutes, les deux classes prises au hasard, mêmes nombres | 0,79 et 0,79 | 0,49 et 0,50 | 0,87 et 0,87 |
| 400 écoutes : tous les positifs du terrain, négatifs au hasard | 0,78 et 0,78 | 0,46 et 0,45 | 0,89 et 0,89 |

Dans les deux dernières lignes, seul le tirage change d'une colonne à l'autre. AP ailleurs selon la façon d'écouter :

| Façon d'écouter | 100 écoutes | 200 | 400 |
|---|---|---|---|
| Tout au hasard | 0,79 | 0,79 | 0,79 |
| Recette, puis du hasard | 0,83 | 0,83 | 0,81 |
| Recette prolongée | 0,83 | 0,81 | 0,79 |
| Recette, puis file du kit | 0,83 | 0,80 | 0,79 |

- **À 400 écoutes, le score n'a rien choisi parmi les positifs : il les a tous pris.** Le terrain contient 64 sons de pluie en moyenne ; les cent premières écoutes en trouvent 47, et les 400 écoutes les trouvent à peu près tous. La composition des positifs à 400 est donc celle du terrain, pas celle d'un score.
- **C'est le départ qui est favorable.** Les 47 premiers sont surtout les mieux notés par Perch : leur logit médian est de 7,6, contre 5,3 pour les nouveaux, et l'écart va dans ce sens dans les 12 répétitions. Cent écoutes de mêmes nombres, prises au hasard dans chaque classe, donnent 0,79 au lieu de 0,83, et font moins bien dans 12 répétitions sur 12. L'AP revient donc au niveau du hasard ; elle ne tombe pas en dessous. Continuer au hasard après la recette la fait baisser aussi, à 0,81, avec quatre sons de pluie de plus seulement.
- **Au Belize, c'est l'inverse.** Le même tirage au hasard dans chaque classe y donne 0,74 à 0,76, autant que les cent premières écoutes ; tous les positifs du terrain, ou 200 s'il y en a plus, avec des négatifs au hasard donnent 0,75 à 0,76 à 400 écoutes. Continuer au hasard ne fait pas baisser l'AP (0,73 puis 0,74 à 1 %, 0,75 puis 0,75 à 5 %). Les 400 écoutes choisies par un score, entre 0,63 et 0,68, tombent bien sous le niveau du hasard.
- **Les nouveaux positifs portent toute la perte.** Elle est de 0,05 avec la recette prolongée et de 0,04 avec la file du kit, dans 10 répétitions sur 12. Retirer les nouveaux positifs, seize en moyenne, la regagne en entier, dans 12 répétitions sur 12. À nombre égal, les échanger coûte 0,03, et échanger les négatifs moins de 0,01 : c'est leur nature qui compte, pas seulement leur nombre. Ce sont les sons de pluie moins bien notés par Perch.
- **Des négatifs au hasard n'aident pas** : l'AP baisse de 0,01 de plus, et ils ne gagnent que dans 3 et 1 répétitions sur 12. Donner le même poids à chaque point d'écoute aggrave la perte de 0,03.
- **La perte vient d'ESC-50 seul.** Sur EDANSA, écouter plus aide, et ces mêmes nouveaux positifs y sont utiles ; hardRain reste à 1,00. Un seul petit jeu, sur lequel Perch a appris en partie, ne suffit pas pour conclure sur la pluie en général. Pourquoi les sons de pluie moins bien notés éloignent la tête de ce jeu n'a pas été cherché.
- **Les autres cas ne se jugent pas.** À 1 % de cible dans CoarseSoundNet, et dans EDANSA, la perte est sous 0,02, ou l'AP monte.

Les deux terrains n'ont donc pas la même cause. Au Belize, le score ajoute des sons qui nuisent ailleurs, et des négatifs au hasard y remédient. Dans CoarseSoundNet, une avance due aux premiers sons choisis se perd quand on a trouvé toute la pluie du terrain ; il n'y a pas de remède à conseiller.

## Les réglages comparés

Écart à C fixe au dernier palier (400 écoutes, ou 200 dans les petits terrains), moyenne des deux fréquences et des trois suites de la recette. La répétition de CoarseSoundNet arrêtée à 200 écoutes y entre avec ce palier, à côté des autres à 400. Sans elle, un seul critère change : la tête partant de Perch avec C fixe ne perd plus que 0,01 sur place dans CoarseSoundNet (comme celle avec C divisé, qui échoue encore au Belize). Elle échoue toujours pour ses 0,06 perdus ailleurs, et le conseil reste le même. En gras, ce qui fait échouer le réglage.

| Réglage | Ailleurs : Belize | CoarseSoundNet | EDANSA | Sur place : Belize | CoarseSoundNet | EDANSA |
|---|---|---|---|---|---|---|
| C divisé par l'effectif | +0,05 | **+0,01** | **0,00** | **−0,03** | 0,00 | 0,00 |
| C choisi par points d'écoute | **−0,12** | −0,01 | 0,00 | −0,01 | 0,00 | 0,00 |
| Part de Perch, C fixe | +0,13 | **−0,06** | +0,04 | +0,01 | **−0,02** | 0,00 |
| Part de Perch, C divisé | +0,13 | **−0,09** | +0,04 | **−0,06** | **−0,03** | −0,01 |
| Part de Perch, C choisi | **−0,01** | **−0,01** | +0,02 | +0,02 | 0,00 | 0,00 |
| Rangs avec Perch, C fixe | +0,12 | +0,02 | +0,06 | **−0,05** | −0,01 | **−0,04** |
| Rangs avec Perch, C divisé | +0,14 | +0,02 | +0,06 | **−0,07** | −0,01 | **−0,04** |
| Rangs avec Perch, C choisi | +0,07 | +0,02 | +0,07 | −0,01 | −0,01 | **−0,04** |
| *Perch seul (repère)* | +0,13 | −0,11 | +0,07 | −0,24 | −0,04 | −0,23 |

Jeu par jeu au Belize, 400 écoutes, moyenne des mêmes quatre cas que la figure :

| Réglage | Savane | Vietnam | Albufera | Moyenne | Sans savane | Sur place |
|---|---|---|---|---|---|---|
| C fixe, 100 écoutes | 0,90 | 0,94 | 0,38 | 0,74 | 0,66 | 0,70 |
| C fixe | 0,72 | 0,91 | 0,35 | 0,66 | 0,63 | 0,84 |
| C divisé par l'effectif | 0,82 | 0,93 | 0,39 | 0,71 | 0,66 | 0,81 |
| C choisi par points d'écoute | 0,43 | 0,78 | 0,34 | 0,52 | 0,56 | 0,82 |
| Part de Perch, C fixe | 0,89 | 0,99 | 0,55 | 0,81 | 0,77 | 0,85 |
| Rangs avec Perch, C fixe | 0,87 | 0,97 | 0,55 | 0,80 | 0,76 | 0,79 |
| Négatifs au hasard, C fixe (diagnostic) | 0,88 | 0,94 | 0,47 | 0,76 | 0,70 | 0,78 |
| *Perch seul* | 0,91 | 0,99 | 0,55 | 0,82 | 0,77 | 0,57 |

- **C divisé par l'effectif bride la tête.** Il lui interdit de profiter de ses nouveaux exemples. Il aide ailleurs au Belize dans toutes les répétitions, mais coûte 0,03 sur place et ne change presque rien pour la pluie. Le gain ne justifie pas le bridage.
- **C choisi en écartant des points d'écoute ne bride rien, et c'est ce qui le perd.** Il juge la tête sur le même terrain, où les détails locaux servent. Il choisit donc, le plus souvent, un C dix à mille fois plus grand qu'aujourd'hui, sans même y gagner sur place. L'étude `scripts/tete_partant_de_perch/` avait vu la même chose entre publications.
- **La tête qui part de Perch garde les deux avantages pour les tirs.** Elle ne perd que 0,02 entre 100 et 400 écoutes, et gagne sur C fixe dans toutes les répétitions. Ailleurs, elle ne dépasse pourtant pas Perch seul (0,81 contre 0,82) : tout son intérêt est de gagner 0,29 sur place sans rien casser ailleurs. Aucun frein n'est ajouté sur les poids ; seul le poids du logit de Perch est tenu positif.
- **Pour la pluie, partir de Perch hérite de ses faiblesses.** Après CoarseSoundNet, l'AP tombe de 0,52 à 0,38 sur ESC-50 et de 0,89 à 0,84 sur EDANSA, deux jeux où Perch est faible.

## Le conseil pour un projet qui grandit

1. **Décider d'abord où le modèle servira.** Une même tête ne peut pas être la meilleure partout. Pour les lieux écoutés, écouter plus aide : au Belize, avec C = 0,001, l'AP sur place monte à chaque palier, dans tous les cas mesurés. C'est vrai de quatre réglages sur neuf : C fixe, C choisi par points d'écoute, et la part de Perch avec l'un ou l'autre. Les cinq autres montent en moyenne des quatre cas de la figure, mais pas à chaque palier dans chaque cas. Si l'on continue au hasard après les cent premières écoutes, avec une cible à 1 %, ces cinq réglages finissent à 400 écoutes un peu sous leur valeur de 100 : C divisé, les trois moyennes de rangs, et la part de Perch avec C divisé.
2. **Garder C = 0,001 quel que soit le nombre d'écoutes**, jusqu'à 400. Ne pas le diviser par l'effectif, ne pas le choisir sur les points d'écoute du même terrain si le modèle doit voyager.
3. **Pour les tirs, essayer la tête qui part de Perch dès que l'on aura des écoutes**, et la comparer à la tête actuelle sur des points d'écoute mis de côté et tirés sans score. Pour la pluie, ne pas changer.
4. **Continuer d'écouter une part au hasard, et noter quelle écoute en vient.** Pour un modèle qui servira ailleurs, une tête apprise avec tous les positifs et les seuls négatifs de cette part garde 0,77 d'AP de 100 à 400 écoutes, au lieu de tomber à 0,66. Elle perd 0,09 sur place. C'est un contrôle ajouté après coup, au Belize seulement : une piste pour les tirs, pas une règle. Pour la pluie, rien ne la soutient : des négatifs au hasard n'y regagnent rien. La part au hasard y reste utile pour juger un modèle sans biais.
5. **Pour classer un lot venu d'un lieu nouveau**, la moyenne des rangs avec Perch est le choix le plus régulier : +0,02 à +0,12 ailleurs selon le terrain. Elle coûte 0,01 à 0,05 sur place, et ne donne qu'un ordre, pas une probabilité ni un seuil.

## Le changement à faire plus tard dans le kit

`kit/heads` est gelé et n'a pas été modifié. Si l'essai du point 3 réussit sur nos sons : ajouter à `fit_logistic` une colonne facultative, le logit de la classe de l'encodeur, réduite comme les autres mais presque sans pénalité et de coefficient positif ou nul. Il faut ce logit pour chaque fenêtre, à l'apprentissage comme à l'usage. Le calcul existe dans `scripts/tete_partant_de_perch/tete_perch_modele.py`. Il ne concerne que les cibles qui ont une classe dans l'encodeur : les tirs, la pluie, peut-être le kwata, mais pas une espèce que Perch ne connaît pas.

## Limites

1. **Un seul terrain de tirs, et la cause change d'un terrain à l'autre.** H5 vaut pour le Belize et ses trois jeux jugés, et la part des positifs y repose sur savane. Elle échoue dans CoarseSoundNet à 5 %, où l'AP revient au niveau d'écoutes au hasard, sur ESC-50 seulement : ce terrain n'a plus de positifs à trouver, il ne dit rien d'un projet de pluie plus grand. Dans EDANSA, la perte est trop petite pour juger. Les contrôles sur la cause et la lecture de CoarseSoundNet ont été décidés après lecture des résultats.
2. **Savane ne contient que deux séances de tir.** Elle porte la plus grande part de la perte. Aucun intervalle n'est donné ; les 12 répétitions disent le hasard des écoutes, pas celui d'un autre lieu.
3. **Aucun son de Guyane**, et des étiquettes publiques qui n'hésitent jamais. Le conseil est à vérifier sur nos écoutes.
4. **La file du kit a été choisie avec C = 0,001 pour tous les réglages.** Un projet qui utiliserait une autre tête aurait écouté d'autres sons.
5. **Les jeux jugés ont déjà servi à plusieurs études de janvier**, et Perch a appris sur des sons d'où vient ESC-50.
6. **Neuf réglages sur trois terrains** : un écart de 0,02 ou 0,03 entre deux réglages ne les départage pas. Conseiller la tête partant de Perch pour les tirs seuls est une lecture faite après coup, terrain par terrain : la règle d'avance, qui demande de réussir aussi pour la pluie, ne la retient pas.
7. **Au-delà de 400 écoutes, rien n'est mesuré.**

## Rejouer

```
uv run --no-sync python scripts/tete_et_effectif/tete_effectif_etude.py --terrain belize    # puis coarsesoundnet, edansa ; 9 minutes chacun
uv run --no-sync python scripts/tete_et_effectif/tete_effectif_etude.py --terrain belize --apres-coup    # 1 à 2 minutes ; puis --echanges, 2 minutes
uv run --no-sync python scripts/tete_et_effectif/tete_effectif_etude.py --terrain coarsesoundnet --echanges    # 2 minutes
uv run --no-sync python scripts/tete_et_effectif/tete_effectif_etude.py --terrain coarsesoundnet --reserve    # 1 minute ; puis belize
uv run --no-sync python scripts/tete_et_effectif/tete_effectif_bilan.py
uv run --no-sync python scripts/tete_et_effectif/tete_effectif_figure.py
```

Il faut avoir lancé `scripts/banc_projets/extraire_projets.py`, `scripts/signal_tirs/tirs_perch.py` et `scripts/ecoute_guidee/simuler.py --suite`. `--repetitions 20 --minutes 30` complète l'étude : un essai déjà écrit n'est pas refait. Tableaux dans `resultats/` : `cause.csv` et `cause_resume.csv` (hypothèses), `conseil.csv` (critères), `reglages.csv` (chaque réglage, palier et jeu), `grille.csv` (toute la grille de C), `essais.csv`, `essai_croise.csv` (perte et gains jeu par jeu, avec le nombre de répétitions), `apres_coup.csv` et `echanges.csv` (les deux premiers contrôles sur la cause), `reserve.csv` (positifs du terrain, leur note, tirages sans score), `ecoutes.csv`, `controle.csv`.
