# Quatre grenouilles sans aucun son : où, quand et combien enregistrer, et ce que vaut un silence

Étude du 01/01/2027, faite en autonomie, pour *Anomaloglossus surinamensis*, *A. degranvillei*, *A. dewynteri* et *Pristimantis espedeus*. Les hypothèses ont été écrites avant le calcul ([HYPOTHESES.md](HYPOTHESES.md)). Une feuille d'une page par espèce est prête à emporter : [*A. surinamensis*](feuilles/A_surinamensis.md), [*A. degranvillei*](feuilles/A_degranvillei.md), [*A. dewynteri*](feuilles/A_dewynteri.md), [*P. espedeus*](feuilles/P_espedeus.md). Aucun lieu n'est plus précis ici que dans les fiches du dépôt.

## Ce qu'il faut retenir

1. **Pour *P. espedeus*, le plan est presque sûr.** Un suivi publié donne 88 % de chances de l'entendre en un seul soir et 71 % en un seul matin. Cinq points d'écoute pendant sept jours suffisent, de janvier à mars, à l'aube et au crépuscule.
2. **Pour les trois *Anomaloglossus*, la question n'est pas « combien de jours » mais « à combien de mètres ».** Si seule la portée change, tout le reste restant au cas central, huit points et deux poses de dix jours donnent 98 à 99,6 % de chances de l'entendre à 20 mètres, mais 45 à 70 % à 4 mètres, et passer à trois poses de 14 jours n'y ajoute même pas un point. Pour *A. dewynteri*, c'est [sa feuille de pose](feuilles/A_dewynteri.md) qui prime : elle demande plus, 12 points et trois périodes de 14 jours, car l'espèce n'est connue que d'un seul massif, loin de tout. Le plan ne tombe à 17-19 % que si tout va mal à la fois : portée courte, mâles rares, jours et heures de chant rares.
3. **Un endroit calme vaut mieux que dix jours de plus.** Le bruit mesuré dans la bande du chant change d'environ 30 dB d'un point d'écoute à l'autre. Le micro se pose à 5 m de l'eau, calme ou vive, à 3 m si l'endroit est bruyant, et jamais près d'une petite chute. Reculer à 10 ou 15 m serait un pari sur un chant fort **et** un endroit calme : si l'un des deux manque, la chance baisse dès 10 m et tombe à zéro à 15 m.
4. **Enregistrer 2 minutes sur 10, de 5 h à 19 h.** C'est aussi efficace que d'enregistrer sans arrêt, avec huit fois moins de données. Un programme ciblé sur des heures de pic serait un pari, puisque ces heures sont inconnues.
5. **Un silence ne permet pas d'écrire « l'espèce est absente ».** Il permet d'écrire « moins de tant de mâles chanteurs par 100 m de crique », à condition d'avoir mesuré la portée sur place, de connaître la force du chant et d'avoir fait trois poses de 14 jours en saison. Aujourd'hui la force du chant n'est pas connue : aucune pose ne permettrait donc d'écrire « absence probable » pour un *Anomaloglossus*.

Ces pourcentages reposent sur des hypothèses, pas sur des animaux observés. Les seuls chiffres mesurés sont le bruit, la consommation des appareils et le suivi publié de *P. espedeus*.

## Méthode

On calcule la chance qu'un chant soit enregistré puis remarqué **si l'espèce est là**. Il faut qu'un mâle soit à portée d'un micro, que ce soit un jour de chant, que le mâle chante pendant une minute relue, et que le lecteur reconnaisse le chant.

- **Portée.** Le son perd 6 dB quand la distance double, plus 0,018 dB par kHz et par mètre à cause de la forêt, valeur mesurée au sonomètre en Guyane ([Haupert et al. 2023](https://doi.org/10.1111/2041-210X.14020)), la même que dans l'[étude de portée](../portee_detecteurs/RAPPORT.md). La portée est la distance où le chant descend au niveau du bruit.
- **Bruit.** Il est mesuré ici sur 1 243 enregistrements de Guyane : un par point d'écoute et par heure, pour 92 points, 20 secondes chacun. Seuls les points d'écoute d'entraînement du projet *A. blanci* ont été lus, sans aucune étiquette. Le niveau vient de la sensibilité écrite dans la notice du Song Meter Mini 2, à ± 4 dB. Une partie des appareils est du modèle précédent, supposé identique.
- **Mâles.** Ils sont répartis au hasard le long de la berge (loi de Poisson), à 2 m de l'eau et du même côté que le micro. Sauf mention contraire, le micro est à 5 m de l'eau, donc à 3 m du mâle le plus proche. La berge entendue est le bout de berge à portée : 2 × racine carrée de (portée² − (distance à l'eau − 2)²), et zéro si la portée ne dépasse pas la distance à l'eau moins 2 m.
- **Jours.** Les jours d'une même pose se ressemblent : on utilise une loi bêta-binomiale avec une corrélation de 0,3. Deux poses séparées de plusieurs semaines sont traitées comme indépendantes.
- **Heures.** Le chant vient par séances de 5 minutes en moyenne. L'horaire étant inconnu, on fait la moyenne de trois horaires possibles : deux pics, milieu de journée, régulier.
- **Trois scénarios.** Défavorable, central et favorable : toutes les hypothèses y changent ensemble.

| Hypothèse | Défavorable | Central | Favorable |
|---|---|---|---|
| Niveau du chant à un mètre | 60 dB | 70 dB | 80 dB |
| Mâles chanteurs par 100 m, *A. surinamensis* | 1 | 3 | 10 |
| Mâles chanteurs par 100 m, les deux autres | 0,5 | 1,5 | 5 |
| Jours de chant, parmi les jours de pluie de janvier à avril | 30 % | 60 % | 90 % |
| Part du temps chantée aux heures fortes | 10 % | 25 % | 50 % |
| Bruit de l'endroit | quart le plus bruyant | médian | quart le plus calme |

**Deux contrôles, sur des espèces suivies ailleurs.** Avec le programme de [Courtois et al. 2025](https://www.reserve-tresor.fr/wp-content/uploads/2025/05/20250324_Rapport_etude_Pheno_Blanci.pdf) pour *A. blanci*, qui trouvait qu'un à cinq jours suffisent selon l'endroit, le modèle donne 79 % en un jour et 97 % en cinq jours au cas favorable ; au cas central, il est plus sévère (plus de 80 % en cinq jours). Pour *A. baeobatrachus*, [Courtois et al. 2013](https://journals.plos.org/plosone/article?id=10.1371/journal.pone.0067486) ont trouvé 7 % de chances par passage de 30 minutes, de mars à juillet ; le modèle donne en mai entre 3 % (défavorable) et 11 % (central). Les ordres de grandeur sont donc bons. Ce sont des vérifications grossières, pas une validation.

## Résultats pour les trois *Anomaloglossus*

### Le bruit décide de la portée

![Bruit dans la bande de chaque chant](figures/bruit_par_heure.png)

Le bruit médian est de 31 à 41 dB entre 6 h et 18 h pour les trois espèces au chant grave, et de 41 à 50 dB pour *A. surinamensis*, dont la bande est aussi celle de beaucoup d'insectes. Autour de 9 h à 12 h, la forêt est un peu plus calme. À 5 h et à 19 h, elle est bien plus bruyante, mais ces deux heures ne viennent que de 27 points. Le plus frappant est l'écart entre endroits : vers 10 h, un point sur dix est sous 23 dB et un sur dix au-dessus de 50 dB pour *A. degranvillei*. Environ 60 % de cette variation tient au point d'écoute lui-même, le reste au moment (41 % pour *A. surinamensis*).

| Espèce | Portée, cas défavorable | Cas central | Cas favorable |
|---|---|---|---|
| *A. surinamensis* | 3 m | 19 m | 63 m |
| *A. degranvillei* | 4 m | 44 m | 152 m |
| *A. dewynteri* | 4 m | 43 m | 154 m |

Ces portées sont celles d'une personne devant le spectrogramme. Le compteur automatique de notes du dépôt demande un chant plus fort que le bruit (10 dB dans ce calcul) : sa portée tombe à 7 m pour *A. surinamensis* et 16 à 17 m pour les deux autres au cas central. Un indice faible invite à la prudence. Courtois et al. 2016 estiment qu'un **observateur** qui compte les mâles à pied n'entend plus *P. espedeus* au-delà de 15 m ; ils ne donnent aucune portée pour leurs enregistreurs. Si l'oreille et le micro s'arrêtaient au même niveau de bruit, ce qui n'est pas vérifié, un chant d'environ 60 dB à un mètre suffirait à l'expliquer, soit notre cas défavorable. C'est une autre espèce et une autre façon d'écouter : cela ne mesure pas le niveau du chant des *Anomaloglossus*.

### La distance au ruisseau

![Berge à portée selon la distance à l'eau](figures/distance_ruisseau.png)

La figure suppose des mâles à 2 m de l'eau et un endroit calme par ailleurs. Reculer a deux effets contraires : le bruit de l'eau baisse, mais le micro s'éloigne aussi des mâles. **Le résultat dépend donc de la force du chant, que personne n'a mesurée.** Le tableau donne la chance de l'entendre près de l'eau vive, avec 8 points, deux poses de 10 jours, et les mâles, les jours et les heures au cas central.

| Espèce, niveau du chant, bruit de la forêt | 3 m de l'eau | 5 m | 10 m | 15 m |
|---|---|---|---|---|
| *A. degranvillei*, 70 dB, médian | 96 % | 98 % | 99 % | 99 % |
| *A. degranvillei*, 70 dB, quart le plus bruyant | 90 % | 91 % | 86 % | 0 % |
| *A. degranvillei*, 60 dB, médian | 68 % | 72 % | 44 % | 0 % |
| *A. degranvillei*, 60 dB, quart le plus bruyant | 52 % | 40 % | 0 % | 0 % |
| *A. surinamensis*, 70 dB, médian | 99 % | 99 % | 99 % | 99 % |
| *A. surinamensis*, 70 dB, quart le plus bruyant | 97 % | 97 % | 89 % | 0 % |
| *A. surinamensis*, 60 dB, médian | 84 % | 82 % | 0 % | 0 % |
| *A. surinamensis*, 60 dB, quart le plus bruyant | 70 % | 13 % | 0 % | 0 % |

*A. dewynteri* donne presque les mêmes chiffres qu'*A. degranvillei*. Si le chant est fort et que l'endroit n'est pas bruyant, reculer de 5 à 15 m fait gagner environ un point pour ces deux espèces, et rien pour *A. surinamensis*. Si le chant est faible, ou si l'endroit est bruyant même avec un chant fort, ce recul fait tout perdre. D'où la règle des feuilles :

- **5 m de l'eau, calme ou vive.** C'est la distance de tous les autres calculs du rapport.
- **3 m si l'endroit est bruyant**, c'est-à-dire si le son pur à 70 dB n'est plus visible à 20 m. Le chant, s'il fait 60 dB, ne porterait alors qu'à 6 m environ. Se mettre à l'abri d'une crue.
- **Jamais près d'une petite chute.** Même avec un chant à 70 dB, le micro n'y entend que 5 m de berge environ, et rien dès 10 m de l'eau. Avec un chant à 60 dB, il n'entend rien à aucune distance. Il faut changer d'endroit.
- **Reculer à 10 ou 15 m de l'eau vive** ne se défend que si deux conditions sont réunies : un chant mesuré un jour à 70 dB au moins, et un endroit qui n'est pas bruyant. Même alors, cela ne vaut que pour *A. degranvillei* ou *A. dewynteri*, et pour un point de chance environ.

Le niveau de l'eau est supposé, pas mesuré : c'est la forme des courbes qui compte. Un mâle installé sur l'autre berge est plus loin que dans ce calcul, de toute la largeur de la crique.

### Le nombre de jours et de points

![Chance selon le nombre de jours](figures/chance_par_jours.png)

Chance d'entendre *A. degranvillei* en février, avec 8 points d'écoute (les deux autres espèces sont à deux points près) :

| Pose | Défavorable | Central | Favorable |
|---|---|---|---|
| 1 jour | 4 % | 53 % | 79 % |
| 7 jours | 12 % | 91 % | 99 % |
| 10 jours | 14 % | 94 % | 99 % |
| Deux fois 10 jours | 19 % | 99,6 % | plus de 99,9 % |

- **Deux poses de 10 jours valent mieux qu'une de 21 jours** (99,6 % contre 97 % au cas central), parce qu'une mauvaise semaine touche tous les jours à la fois.
- **Un seul point plafonne** à 70 % au cas central, quel que soit le nombre de jours : il faut un mâle à portée (73 % de chances) et un appareil qui marche (95 %). Une pose de 10 jours donne déjà 65 %, et deux poses de 21 jours 70 %. Le plafond est de 69 % pour *A. dewynteri* et de 65 % pour *A. surinamensis*.
- **Ce qui pèse le plus.** À partir du cas central, avec deux poses de 10 jours et 8 points, rendre défavorables les jours et les heures de chant fait passer la chance de 99,6 à 91 %. Rendre défavorables le niveau du chant et le bruit la fait tomber à 52 %.
- **La portée seule.** Le tableau garde tout au cas central et ne change que la portée, avec 8 points et deux poses de 10 jours. Entre parenthèses, trois poses de 14 jours : à courte portée, le temps n'aide pas.

| Portée du chant | *A. surinamensis* | *A. degranvillei* et *A. dewynteri* |
|---|---|---|
| 4 m | 70 % (70 %) | 45 % (45 %) |
| 10 m | 98 % (99 %) | 88 % (88 %) |
| 20 m | 99,6 % (plus de 99,9 %) | 98 % (99 %) |
| 30 m | 99,6 % (plus de 99,9 %) | 99,4 % (99,9 %) |

- **L'écart entre les points.** Le modèle compte une berge différente à chaque point. À 50 m d'écart, avec une portée de 44 m, les huit points d'*A. degranvillei* n'entendent que 438 m de berge au lieu des 707 m comptés. Pour trouver l'espèce, cela ne change presque rien (99,4 % au lieu de 99,6 %, sur 20 000 tirages simulés). Pour conclure à une absence, cela compte : voir la condition 5.

### La saison, la pluie et l'heure

Ces effets sont **mis dans le modèle**, pas découverts par lui. Il dit seulement ce qu'ils coûteraient. Au cas central, avec 8 points et 10 jours : 94 % de janvier à avril, 71 % en mai, juin et décembre, environ 16 % d'août à octobre. En saison forte, dix jours sans une goutte donneraient 76 %, et dix jours pluvieux 96 %. La pluie couvre aussi le chant pendant qu'elle tombe : le bon moment est donc plutôt après l'averse, ce que le modèle ne sépare pas.

### Sans arrêt ou ciblé ?

Chance d'attraper un chant un jour où un mâle à portée chante, au cas central, si l'on relit 30 minutes par jour :

| Programme | Heures par jour | Deux pics | Milieu de journée | Données par jour | AudioMoth | Song Meter Mini 2 |
|---|---|---|---|---|---|---|
| Jour et nuit, sans arrêt | 24 | 93 % | 89 % | 8,3 Go | 5 jours | 12 jours |
| 5 h à 19 h, sans arrêt | 14 | 99 % | 98 % | 4,8 Go | 9 jours | 20 jours |
| **5 h à 19 h, 2 min sur 10** | 2,8 | 99,5 % | 98 % | 1,0 Go | 40 jours | 85 jours |
| 5 h à 19 h, 2 min sur 30 | 0,9 | 99 % | 98 % | 0,3 Go | 96 jours | 191 jours |
| Ciblé 6 h-9 h et 15 h-17 h | 5 | 100 % | 92 % | 1,7 Go | 24 jours | 52 jours |

Le vrai goulot est la relecture, pas l'enregistrement. Enregistrer la nuit ne gêne que si l'on relit aussi la nuit. Cibler gagne très peu si l'on devine les bonnes heures et perd plus si l'on se trompe. Le programme « 2 minutes sur 10 » garde de quoi relire plus finement plus tard et laisse une vraie marge de piles. « 2 minutes sur 30 », le programme déjà employé pour *A. blanci*, ferait presque aussi bien ici et reste un bon choix si la pose dure toute la saison.

**D'où viennent les autonomies.** Song Meter Mini 2 : la notice donne 84 mW à 48 kHz et 2 mW en veille ([consommation](https://answers.wildlifeacoustics.com/r/en-US/Song-Meter-Mini-2-User-Guide/Acoustic-Recording-Power-Consumption), [veille](https://answers.wildlifeacoustics.com/r/en-US/Song-Meter-Mini-2-User-Guide/Inactive-Power-Consumption)), avec huit piles AA alcalines dont l'énergie est tirée de ses 530 h annoncées à 24 kHz ; six accus lithium-ion donnent 2,5 fois plus. AudioMoth : 161 h mesurées à 48 kHz avec trois piles AA alcalines, à 21 °C ([Lapp et al. 2023](https://mdpi.com/1424-8220/23/11/5254)) ; sa veille n'a pas été trouvée et est supposée à 1 mW. Partout, on ne compte que 80 % des piles. Les données sont en un canal, 16 bits, sans compression.

**Travail de relecture.** Une minute par heure, c'est 14 minutes par point et par jour, soit 37 heures pour huit points et deux fois dix jours. On s'arrête au premier chant confirmé : le but est un premier son, pas un relevé complet. Commencer par les points les plus calmes et les jours qui suivent une pluie.

## Résultats pour *P. espedeus*

[Courtois et al. 2016](https://www.cambridge.org/core/journals/oryx/article/taking-the-lead-on-climate-change-modelling-and-monitoring-the-fate-of-an-amazonian-frog/8BB9E432BCC20CCB82AEB546025F233C) ont enregistré 35 points, 24 fois chacun. De janvier à avril, la chance de l'entendre là où elle est présente était de 0,882 par soir et de 0,711 par matin. Le texte de l'article fait comprendre qu'il s'agit d'**un** soir ou d'**un** matin, et non d'une session de trois jours ; il ne dit pas clairement si 0,882 porte sur les deux heures du soir ou sur le quart d'heure le plus favorable.

| Chance, de janvier à avril, soirs et matins | 1 point, 1 jour | 1 point, 3 jours | 1 point, 7 jours | 5 points, 7 jours | 5 points, deux fois 7 jours |
|---|---|---|---|---|---|
| Autant de mâles que dans l'étude | 97 % | plus de 99 % | plus de 99 % | plus de 99 % | plus de 99 % |
| Dix fois moins de mâles | 29 % | 59 % | 83 % | 99 % (plus de 99,9 %) | plus de 99,9 % (idem) |
| Dix fois moins, jours très liés | 29 % | 52 % | 68 % | 88 % (99,7 %) | 98,6 % (plus de 99,9 %) |
| Trente fois moins de mâles | 11 % | 22 % | 33 % | 53 % (87 %) | 78 % (98 %) |

**Deux valeurs à cinq points.** La première suppose, comme pour les *Anomaloglossus*, qu'une bonne ou une mauvaise semaine vaut pour tous les points à la fois. C'est la plus prudente et celle que nous retenons. La valeur entre parenthèses suppose que chaque point a ses propres bons et mauvais jours. La vérité est sans doute entre les deux ; aucune donnée lue ne permet de choisir. La corrélation entre les jours est de 0,1 dans les deux premières lignes et de 0,3 dans les deux dernières.

Les trois dernières lignes sont des calculs, sous l'idée que les mâles chantent indépendamment les uns des autres. Le soir vaut mieux que le matin : si l'on ne peut lire qu'une plage, c'est celle du crépuscule. En novembre, décembre ou mai, si un jour sur deux seulement est un jour de chant, trois jours sur un point donnent encore 82 % là où l'espèce est abondante.

## Ce que vaut un silence

### Pourquoi on ne peut pas dire « absente »

Supposons qu'on ait au départ une chance sur deux que l'espèce soit là. Après 8 points et deux poses de 10 jours sans rien entendre, la règle de Bayes donne 0,4 % au cas central, mais encore 45 % au cas défavorable, et 21 % si l'on accorde autant de crédit à chacun des trois cas. Passer à 20 points et trois poses de 14 jours ne ramène ce dernier chiffre qu'à 16 %. Tant que la portée du chant n'est pas connue, un silence ne dit presque rien.

### La règle proposée pour les *Anomaloglossus*

« Absence probable » ne s'écrit que si les **cinq** conditions sont remplies :

1. **La saison est la bonne** : trois poses de 14 jours entre janvier et avril, séparées d'au moins trois semaines. Avec deux poses de 10 jours, on peut trouver l'espèce, mais pas conclure si elle chante rarement.
2. **La portée est mesurée** à chaque point, avec un son pur à la hauteur du chant, réglé à 70 dB à un mètre. Les points où ce son porte à moins de 10 m ne comptent pas. Ce test mesure le bruit et la forêt, **pas la force du chant** : 70 dB n'est que notre hypothèse centrale. Il faut donc aussi un niveau de chant **mesuré**, sur l'espèce ou, à défaut, sur *A. blanci* et *A. baeobatrachus* (prendre la plus faible des valeurs). Puis on corrige la portée : la garder si le chant fait 70 dB ou plus, la diviser par 1,8 à 65 dB, par 3,2 à 60 dB. **Un point ne compte que si la portée corrigée dépasse la distance aux mâles**, soit la distance à l'eau moins 2 m : 1 m pour un micro à 3 m de l'eau, 3 m à 5 m, 8 m à 10 m, 13 m à 15 m. Sinon le micro n'entend pas la berge, et son silence ne veut rien dire.
3. **Les enregistrements sont bons et relus** : au moins 9 jours sur 10 exploitables, une minute par heure relue.
4. **Un témoin a parlé** : pendant les mêmes semaines, l'espèce (ou, à défaut, une autre *Anomaloglossus* diurne comme *A. baeobatrachus*) a été entendue sur un point où on la sait présente. Si le témoin se tait aussi, on ne conclut pas.
5. **Assez de berge est couverte** : on additionne la berge entendue par chaque point qui compte, puis on divise 370 par ce total, en mètres. Le résultat est le nombre de mâles par 100 m que le silence permet d'exclure, à 95 %, avec des jours et des heures de chant défavorables. L'absence est dite probable sous 0,5 mâle par 100 m pour *A. degranvillei* et *A. dewynteri*, et sous 1 pour *A. surinamensis*.

Berge entendue par **un** point, selon la portée corrigée et la distance du micro à l'eau :

| Portée du chant, corrigée | Micro à 3 m de l'eau | 5 m | 10 m | 15 m |
|---|---|---|---|---|
| 5 m | 10 m | 8 m | 0 | 0 |
| 6,3 m (son lu à 20 m, chant à 60 dB) | 12 m | 11 m | 0 | 0 |
| 10 m | 20 m | 19 m | 12 m | 0 |
| 12,6 m (son lu à 40 m, chant à 60 dB) | 25 m | 25 m | 20 m | 0 |
| 20 m | 40 m | 40 m | 37 m | 30 m |
| 40 m | 80 m | 80 m | 78 m | 76 m |

Mâles par 100 m exclus, **pour des micros à 5 m de l'eau seulement** :

| Portée du chant, corrigée | 4 points | 8 points | 12 points | 20 points |
|---|---|---|---|---|
| 5 m | 11,8 | 5,7 | 3,8 | 2,3 |
| 10 m | 4,9 | 2,4 | 1,6 | 1,0 |
| 20 m | 2,4 | 1,2 | 0,8 | 0,5 |
| 40 m | 1,2 | 0,6 | 0,4 | 0,2 |

Plus loin de l'eau, ce second tableau est trop optimiste. Avec 8 points et une portée de 10 m, on exclut 2,4 mâles par 100 m à 5 m de l'eau, 3,8 à 10 m, et rien du tout à 15 m. Avec une portée de 20 m, l'écart est plus faible : 1,2, puis 1,3 et 1,5. Il suppose aussi des points espacés d'au moins deux fois la portée corrigée. S'ils sont plus serrés, ne pas le lire : compter pour chaque point au plus l'écart avec le suivant, puis diviser 370 par ce total. Le nombre 370 résume le calcul pour trois poses de 14 jours entre janvier et avril ; il ne vaut pas pour une pose plus courte.

**Tant que le niveau du chant n'est pas mesuré**, on ne peut pas écrire « absence probable ». On fait le calcul avec 60 dB, notre cas défavorable, donc en divisant la portée par 3,2, et on écrit la condition dans la phrase. Garder 70 dB par défaut serait trompeur : si le chant ne fait que 60 dB, la portée d'*A. degranvillei* au bruit central tombe de 44 à 17 m, celle d'*A. surinamensis* de 19 à 7 m, et la densité dite exclue serait près de trois fois trop basse. Le prix de cette prudence est lourd, comme le montre le nombre de points qu'il faudrait, avec des micros à 5 m de l'eau :

| Portée lue avec le son à 70 dB | Chant à 70 dB ou plus, exclure 1 mâle par 100 m | Exclure 0,5 | Chant à 60 dB, exclure 1 | Exclure 0,5 |
|---|---|---|---|---|
| 10 m | 19 points | 38 | 180 | 359 |
| 20 m | 10 points | 19 | 33 | 65 |
| 40 m | 5 points | 10 | 15 | 30 |

À 10 m de l'eau, avec un chant à 60 dB, il faudrait 37 points au lieu de 30 quand le son porte à 40 m, et aucun nombre de points ne suffirait quand il porte à 20 m ou moins. À 15 m de l'eau, aucun nombre ne suffirait, même avec un son lu à 40 m.

Deux réserves : rien ne prouve que 60 dB soit un minimum, et un son pur de 20 secondes se voit mieux sur un spectrogramme qu'une note de moins d'un quart de seconde. La portée lue est donc plutôt trop longue.

**La phrase à écrire** est alors : « Sur les *tant* de mètres de berge couverts, entre telle et telle date, il y avait probablement moins de *tant* de mâles chanteurs par 100 m ». Sans niveau mesuré, ajouter : « si leur chant fait au moins 60 dB à un mètre, ce qui n'a pas été vérifié ». Elle ne vaut ni pour la crique voisine, ni pour une autre année. Dans tous les autres cas, écrire : « non entendue, l'effort ne permet pas de conclure ».

### La règle pour *P. espedeus*

Absence probable sur un massif, à l'altitude étudiée, après deux poses de 7 jours entre janvier et mars, trois semaines d'écart, soirs et matins, sur 5 points à plus de 280 m, sans rien entendre. Cela vaut pour une population jusqu'à dix fois moins dense que celle de l'étude : même si les jours sont très liés et communs à tous les points, ces deux poses ne la manquent qu'une fois sur cent environ (1,4 %). Une seule pose ne suffit pas, car elle peut la manquer 12 fois sur cent. À trente fois moins, on ne peut pas conclure : une pose laisse 47 % de chances de la manquer et deux poses 22 % (13 % et 2 % si chaque point avait ses propres jours). Entre 130 et 280 m, l'espèce peut manquer naturellement d'un point : ne conclure que pour l'altitude suivie.

## Ce qui ferait le plus avancer

1. **Mesurer le niveau à un mètre du chant d'*A. blanci* et d'*A. baeobatrachus***, qui sont accessibles. Une dizaine de mâles, un sonomètre ou un enregistreur de sensibilité connue, sans les toucher. Sans ce chiffre, aucun silence ne peut devenir une absence probable. C'est la plus grande inconnue du calcul, et elle se lève en quelques jours de terrain.
2. **Écrire aux auteurs des descriptions.** Ils ont enregistré les quatre espèces : leurs fichiers donnent l'heure, la date et la température, et coûtent moins cher que n'importe quelle pose.
3. **Commencer par *P. espedeus*** : c'est le plan le plus court et le plus sûr. La saison est ouverte.

## Limites

- **Le niveau du chant, le nombre de mâles, les jours et les heures de chant des trois *Anomaloglossus* sont supposés.** Les pourcentages comparent des plans entre eux ; aucun n'est une promesse.
- Le calendrier est repris d'*A. blanci*. Si une espèce chante à un autre moment de l'année, tout le plan est à refaire. Un enregistreur laissé toute l'année sur un point connu lèverait ce doute.
- Le bruit vient d'autres forêts de Guyane, à basse altitude, sur des points choisis pour *A. blanci*, et surtout entre fin décembre et mai. Le bruit d'un massif à 600 m n'est pas mesuré. La moyenne par scénario suppose aussi que les huit points d'une pose sont tous bruyants ou tous calmes, alors qu'une vraie pose mélange les deux : les cas extrêmes sont donc trop extrêmes.
- Les points d'une pose sont comptés comme s'ils entendaient des bouts de berge différents. Posés à 50 m les uns des autres, ils se recouvrent dès que le chant porte à plus de 25 m.
- La portée est un nombre net, alors qu'en vrai la détection baisse peu à peu. Le relief, les feuilles et l'orientation du mâle ne sont pas comptés.
- Les mâles sont tous placés à 2 m de l'eau, du côté du micro. Quand la portée est courte, quelques mètres de plus changent tout : la berge entendue est alors un ordre de grandeur, à arrondir vers le bas.
- Pour *P. espedeus*, le calcul à dix ou trente fois moins de mâles baisse la chance de chaque jour, mais ne compte pas à part les points où il n'y aurait aucun mâle. Quand l'espèce est très rare, les chances données sont donc plutôt trop hautes.
- La pluie qui couvre le chant n'est pas séparée de la pluie qui le déclenche.
- Les jours de pluie par mois viennent de pages grand public pour Cayenne, pas de normales officielles.
- Les articles ont été lus par un outil de synthèse ou en extraits : Haupert et al. 2023 (extraits), Courtois et al. 2016 et 2013, Lapp et al. 2023 (pages). Le rapport de 2025 sur *A. blanci* est cité d'après la bibliographie du dépôt. Relire les chiffres avant de les citer ailleurs. Le protocole officiel de suivi d'*A. blanci* et le plan national d'actions n'ont pas été lus.
- Toutes ces espèces demandent de passer par les gestionnaires avant une visite. Cette étude n'a pas vérifié les autorisations nécessaires.

## Refaire les calculs

Le bruit, une dizaine de minutes, disque externe branché, lecture seule : `KIT_DETECTEUR=blanci uv run --no-sync python scripts/plan_suivi_grenouilles/bruit_terrain.py --base <base.sqlite> --partition <partition_v1.csv> --audio <racine de l'audio> --detail <dossier non versionné>`. Les tableaux et les figures, environ une minute : `uv run --no-sync python scripts/plan_suivi_grenouilles/calculer.py`. Tous les chiffres sont dans `resultats/` : `bruit_par_heure.csv`, `portee.csv`, `distance_ruisseau.csv`, `chances.csv`, `saison.csv`, `programmes.csv`, `sensibilite.csv`, `portee_seule.csv`, `points_pour_conclure.csv`, `absence.csv`, `densite_exclue.csv`, `espedeus.csv`.
