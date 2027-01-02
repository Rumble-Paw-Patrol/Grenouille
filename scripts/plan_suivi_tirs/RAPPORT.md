# Combien d'enregistreurs et d'heures pour suivre les tirs de chasse ?

Écrit le 1er janvier 2027, en autonomie. Hypothèses fixées avant les simulations, puis complétées après une relecture critique, ce que signale la fin du [PROTOCOLE.md](PROTOCOLE.md). Complété le 2 janvier : deux portées présentées à égalité, rappels plus bas, piles, cartes et temps d'écoute. Tout est simulé à partir de fréquences publiées ailleurs. Aucune ne vient de Guyane, et aucun lieu réel de Guyane n'est utilisé.

## En bref

- **Le nombre de points dépend d'abord de la portée, que nous ne connaissons pas.** Les portées publiées vont d'environ 500 m, pour une détection sûre, à 1,5 km au plus ; nous comparons 500 m et 1,2 km (Korup, tirs d'essai). À 500 m, un enregistreur entend six fois moins de surface, donc six fois moins de tirs. Les deux cas ont le même poids ici. Les chiffres des points suivants valent pour 1,2 km ; le tableau « Selon la portée » donne les deux.
- **À 500 m, il faut environ trois fois plus de points.** Pour voir une baisse d'environ la moitié avec une chasse moyenne, pendant 13 semaines par an, 64 à 96 points au lieu de 24 à 32. Avec 24 points pendant 13 semaines, seule une baisse de 80 % se voit, au lieu de 54 %.
- **Savoir si l'on chasse est plus facile que mesurer un changement.** Quatre points d'écoute pendant 13 semaines en continu laissent moins de 1 % de chances de tout manquer, si l'on tire en moyenne au moins 0,6 fois par semaine autour de chaque point. Cette chance monte à 6 % si les tirs viennent par groupes de 8, ou si la chasse se concentre sur quelques points, et à 15 % si les deux sont vrais. À 500 m de portée, la même chance est de 30 % au lieu de moins de 1 %, et de 59 % au lieu de 15 % si les deux sont vrais. Le même plan ne montre aucune baisse de façon fiable, même de 95 %.
- **Pour voir une baisse de moitié, il faut environ 24 à 32 points d'écoute pendant 13 semaines par an**, quand la chasse est moyenne (1,6 tir par semaine et par enregistreur, comme à Bioko). Avec 12 points, seule une baisse de 71 % se voit quatre fois sur cinq (de 58 à 83 % selon que l'on tire 1,2 ou 8 fois par sortie).
- **Plus de points ou plus de semaines ? Cela dépend d'une chose que personne n'a mesurée.** Si rien ne fait varier tous les points ensemble, à effort égal il vaut mieux plus de points : 26 points pendant 4 semaines montrent une baisse de 68 %, 8 points pendant 13 semaines une baisse de 83 %. Si la pluie, la lune ou une fête agissent partout à la fois, cet avantage disparaît, et beaucoup de points sur peu de semaines font croire à des changements qui n'existent pas. Le choix prudent est donc d'augmenter le nombre de points **sans** raccourcir l'écoute.
- **Enregistrer une minute sur dix coûte cher.** Avec 12 points et une chasse moyenne, 13 semaines à une minute sur dix valent environ 4 semaines en continu.
- **Chaque alerte doit être réécoutée.** Une seule fausse alarme par jour laissée dans les comptes fait passer l'estimation de 1,6 à 10,4 tirs par semaine et cache toute baisse. Cette écoute n'est abordable qu'avec peu de fausses alarmes : voir « Piles, cartes et temps d'écoute ».

## Le tableau à montrer

**Il se montre avec le suivant, qui donne aussi la portée de 500 m.** Ici, portée de 1,2 km, enregistrement en continu, détecteur qui retrouve 80 % des tirs, alertes toutes réécoutées, mêmes points aux mêmes dates chaque année. « Visible » veut dire vue quatre fois sur cinq par le test. « Rien » veut dire que même une baisse de 95 %, ou une multiplication par 10, ne se voit pas à ce niveau.

| Points d'écoute × semaines par an | Chance de ne rien détecter, chasse très rare (0,08) | Chance de ne rien détecter, chasse rare (0,6) | Intervalle sur le nombre de tirs par semaine, vraie valeur 1,6 | Baisse visible, chasse moyenne (1,6) | Hausse visible, chasse moyenne (1,6) | Baisse visible, chasse rare (0,6) |
|---|---|---|---|---|---|---|
| 4 × 4 | 73 % (45 à 86) | 14 % (1 à 43) | 0 à 3,8 | rien | rien | rien |
| 4 × 13 | 39 % (10 à 65) | moins de 1 % (0 à 15) | 0 à 3,3 | rien | rien | rien |
| 8 × 13 | 15 % (1 à 42) | moins de 1 % (0 à 2) | 0,3 à 2,7 | 83 % | × 3,5 | rien |
| 12 × 13 | 6 % (0 à 28) | moins de 1 % | 0,6 à 2,5 | 71 % | × 2,6 | 86 % |
| 24 × 4 | 15 % (1 à 42) | moins de 1 % | 0,7 à 2,4 | 70 % | × 2,4 | 88 % |
| 24 × 13 | moins de 1 % (0 à 8) | moins de 1 % | 0,9 à 2,3 | 54 % | × 1,9 | 67 % |
| 32 × 26 | moins de 1 % | moins de 1 % | 1,0 à 2,1 | 41 % | × 1,7 | 51 % |

**Ces chiffres valent pour le cas central : 3,7 tirs par sortie, points moyennement inégaux, et rien qui fasse varier tous les points ensemble.** Entre parenthèses, la chance de ne rien détecter va du cas le plus favorable essayé (1,2 tir par sortie) au plus défavorable (8 tirs par sortie et points très inégaux). Les baisses et les hausses visibles changent aussi, voir « Si les hypothèses sont fausses ».

Les fréquences sont des tirs par semaine audibles d'un enregistreur. L'intervalle est annoncé à 95 %, mais il ne contient la vraie valeur que dans 85 à 93 % des simulations de ces sept plans : il est un peu trop étroit. Quand la chasse est très rare, il tombe souvent bien plus bas et ne doit pas être utilisé.

![Chance de ne détecter aucun tir et plus petite baisse visible](figures/plan.png)

*Cas central, portée de 1,2 km. À droite, l'absence de point veut dire que même une baisse de 95 % n'est pas vue quatre fois sur cinq. C'est toujours le cas avec 3 ou 4 points d'écoute, et pour la chasse très rare.*

## Selon la portée : 500 m ou 1,2 km

| Points × semaines | Ne rien détecter, chasse très rare (0,08) : 500 m | 1,2 km | Ne rien détecter, chasse rare (0,6) : 500 m | 1,2 km | Baisse visible, chasse moyenne (1,6) : 500 m | 1,2 km | Baisse visible, chasse rare (0,6) : 500 m | 1,2 km |
|---|---|---|---|---|---|---|---|---|
| 4 × 13 | 84 % | 39 % | 30 % | moins de 1 % | rien | rien | rien | rien |
| 8 × 13 | 70 % | 15 % | 9 % | moins de 1 % | rien | 83 % | rien | rien |
| 12 × 13 | 58 % | 6 % | 3 % | moins de 1 % | rien | 71 % | rien | 86 % |
| 24 × 4 | 72 % | 15 % | 9 % | moins de 1 % | rien | 70 % | rien | 88 % |
| 24 × 13 | 34 % | moins de 1 % | moins de 1 % | moins de 1 % | 80 % | 54 % | rien | 67 % |
| 32 × 26 | 6 % | moins de 1 % | moins de 1 % | moins de 1 % | 61 % | 41 % | 78 % | 51 % |
| 48 × 13 | 12 % | moins de 1 % | moins de 1 % | moins de 1 % | 63 % | 40 % | 82 % | 50 % |
| 64 × 13 | 6 % | moins de 1 % | moins de 1 % | moins de 1 % | 56 % | 36 % | 75 % | 45 % |
| 96 × 13 | 1 % | moins de 1 % | moins de 1 % | moins de 1 % | 48 % | 30 % | 64 % | 38 % |

**Comment lire.** Les deux colonnes décrivent la même chasse dans la forêt. Nous supposons que les fréquences publiées valent pour un enregistreur qui entend à 1,2 km ; à 500 m, il entend (0,5 / 1,2)² = 17 % de ces tirs, soit 0,28 par semaine au lieu de 1,6. Si les études publiées entendaient en réalité à 500 m, leurs fréquences vaudraient telles quelles à cette portée : la colonne de 500 m est donc un cas prudent, pas une certitude. Le tableau donne le cas central. À 500 m, avec 12 points pendant 13 semaines et des tirs par groupes de 8, la chance de ne rien détecter monte de 3 à 16 % pour une chasse rare (20 % si les points sont aussi très inégaux), et de 58 à 77 % pour une chasse très rare (78 %).

**Aucune des deux portées n'est la bonne par défaut.** Un [calcul fait depuis](../portee_detecteurs/RAPPORT.md), non validé par une mesure, place la portée efficace entre 445 et 1 305 m (735 m au centre) si l'on accepte dix fausses alarmes par heure, et entre 220 et 580 m avec une seule. À 735 m, 24 points pendant 13 semaines montreraient une baisse de 67 %. La portée dépend donc aussi du temps d'écoute accepté. Des tirs d'essai sur place trancheraient.

## D'où viennent les fréquences

| Lieu | Tirs par semaine et par enregistreur | Lecture |
|---|---|---|
| Nord du Congo ([Wrege et al. 2024](https://doi.org/10.1371/journal.pone.0306932)) | 0,04 à 0,08 en moyenne sur toute l'étude, calculé ici ; 98 % des tirs dans les deux premières années, soit environ 0,06 à 0,13 au début, puis moins de 0,01 | page de l'article et table publiée des tirs |
| Belize ([Katsis et al. 2022](https://doi.org/10.1016/j.ecolind.2022.109128)) | environ 0,6, plancher calculé ici | notes du dépôt |
| Bioko ([Branch et al. 2022](https://doi.org/10.3389/fcosc.2022.780162)) | au moins 1,62 ; de 0,06 à 4,07 selon le point. Tirs détectés et vérifiés, sans correction de ceux que le détecteur a ratés | tableau de l'article |
| Cameroun, Korup ([Astaras et al. 2020](https://doi.org/10.1017/S0376892920000193)) | environ 3,7 si les 766 tirs de la saison 2015-2016 ont été comptés de novembre à février, environ 1,2 s'ils couvrent une année entière ; calculé ici pour 12 enregistreurs, sans compter de panne. L'article ne dit pas quelle période ils couvrent | page de l'article, relue le 2 janvier |
| Vietnam ([Vu et al. 2024](https://doi.org/10.1016/j.ecolind.2024.112501)) | environ 6,5, sur deux jours par point | extrait du résumé |
| Gabon ([Yoh et al. 2024](https://doi.org/10.1016/j.biocon.2024.110726)) | au moins 1,5, plancher calculé ici | fiches des jeux de données |
| Costa Rica | aucune fréquence trouvée | recherches seulement |

Les pages ont été lues par un outil de synthèse, qui peut mal recopier un chiffre. Le tableau de Bioko a été contrôlé : ses dix lignes redonnent les 596 tirs, les 2 671 jours et la moyenne de 1,62 annoncés dans l'article.

**La fréquence moyenne choisie, 1,6, est donc plutôt basse pour Bioko.** L'article ne donne pas le rappel de son détecteur. S'il valait 0,8 comme dans notre cas central, la vraie fréquence serait d'environ 2,0 tirs par semaine ; la baisse visible avec 12 points et 13 semaines passerait de 71 à 68 %. L'effet est petit.

**Korup est un lieu de chasse moyenne ou fréquente : nous ne pouvons pas trancher.** Les micros ont été posés en mai 2013 et enregistraient en continu. L'article annonce 766 tirs pour 2015-2016, sans dire sur combien de semaines. Il compare les patrouilles de novembre à février : si les tirs ont été comptés sur ces mêmes mois, cela fait 3,7 tirs par semaine ; sur une année entière, 1,2. Ces mois contiennent aussi le pic de tirs de Noël et du Nouvel An, donc 3,7 ne vaudrait pas pour le reste de l'année. Notre cas moyen reste 1,6 (Bioko), entre ces deux valeurs : les conseils ne changent pas. Le tableau suivant, calculé le 2 janvier avec les mêmes hypothèses, montre ce que verrait un suivi à Korup **si la valeur de 3,7 est la bonne**. Avec 1,2, il verrait un peu moins bien que notre cas moyen :

| Points × semaines, à 3,7 tirs par semaine | Baisse visible à 500 m | Baisse visible à 1,2 km | Hausse visible à 500 m | Hausse visible à 1,2 km |
|---|---|---|---|---|
| 4 × 13 | rien | rien | rien | rien |
| 8 × 13 | rien | 74 % | × 4,6 | × 2,9 |
| 12 × 13 | 84 % | 61 % | × 3,2 | × 2,3 |
| 24 × 4 | 86 % | 58 % | × 3,0 | × 2,0 |
| 24 × 13 | 66 % | 46 % | × 2,3 | × 1,8 |
| 32 × 26 | 50 % | 37 % | × 1,9 | × 1,6 |

À cette fréquence, la chance de ne rien détecter est de moins de 1 % pour tous ces plans, aux deux portées. Avec 24 points pendant 13 semaines, une baisse de moitié se verrait donc à 1,2 km, mais pas à 500 m.

**Le Congo montre une forte baisse réelle.** Les auteurs la publient (corrélation de -0,70 avec l'année, p = 0,02). Le niveau « très rare » (0,08) ressemble au début de leur étude, pas à la fin, où il n'y a presque plus de tirs.

## Ce qui change le résultat

Cas central : 12 points, 13 semaines, 1,6 tir par semaine, en continu. Une seule hypothèse change à chaque ligne.

| Hypothèse changée | Baisse visible | Hausse visible |
|---|---|---|
| aucune (cas central) | 71 % | × 2,6 |
| tirs isolés, loi de Poisson | 56 % | × 2,2 |
| 1,2 tir par sortie | 58 % | × 2,2 |
| 8 tirs par sortie au lieu de 3,7 | 83 % | × 3,0 |
| les 86 groupes de tirs du Congo, tels quels | 83 % | × 3,5 |
| points stables d'une année à l'autre | 61 % | × 1,9 |
| points très instables (0,9 au lieu de 0,5) | 84 % | × 4,2 |
| points très inégaux entre eux | 84 % | × 3,4 |
| détecteur qui retrouve 50 % des tirs | 73 % | × 2,6 |
| détecteur parfait | 70 % | × 2,5 |
| 0,1 fausse alarme par jour, sans réécoute | 88 % | × 2,8 |
| 1 fausse alarme par jour, sans réécoute | rien | × 6,9 |
| portée de 500 m au lieu de 1,2 km | rien | × 4,3 |
| la nuit seulement, si 2/3 des tirs y tombent | 77 % | × 2,8 |
| la nuit seulement, si 1/10 des tirs y tombent | rien | × 5,4 |
| le jour seulement, si 1/3 des tirs y tombent | 87 % | × 3,4 |
| une minute sur dix | 89 % | × 3,5 |

**Les tirs groupés comptent beaucoup, et nous ne savons pas combien un chasseur tire par sortie.** La loi de Poisson suppose des tirs indépendants. Avec elle, 12 points montrent une baisse de 56 % ; avec 3,7 tirs par sortie, de 71 %. Or ce 3,7 vient d'une étude du braconnage d'éléphants au Congo : ce sont des tirs séparés de moins de 30 minutes, rafales d'armes automatiques comprises, pas des sorties de chasse observées. La table publiée le montre : sur 86 groupes, 65 n'ont qu'un seul tir, et 10 groupes de 6 à 56 tirs réunissent 230 des 319 tirs. Sans ces 10 groupes, la moyenne est de 1,2. Pour une chasse au fusil, la réalité est peut-être plus proche de 1,2 que de 3,7, et nos baisses visibles seraient alors trop pessimistes. Pour nos propres comptes, la règle sera différente : des tirs séparés de moins de 10 minutes ([compte à plusieurs micros](../tirs_entre_micros/RAPPORT.md)). Nous gardons 3,7 parce que c'était la règle écrite et qu'elle est prudente, non parce qu'elle décrit un chasseur.

**Un rappel moyen gêne peu, s'il est connu et stable, et jusqu'à environ 30 %.** Douze points, 13 semaines, portée de 1,2 km :

| Part des tirs retrouvée | Baisse visible, chasse moyenne (1,6) | Chance de ne rien détecter, chasse très rare (0,08) |
|---|---|---|
| 80 % (cas central) | 71 % | 6 % |
| 50 % | 73 % | 9 % |
| 30 % | 76 % | 15 % |
| 17 % | 80 % | 25 % |
| 10 % | 86 % | 39 % |
| 1 % | rien | 89 % (41 % si la chasse est rare, 0,6) |

Ces rappels bas ne sont pas théoriques : dans le [fond sonore de nos sites](../injection_fond_guyane/RAPPORT.md), Perch retrouve 49 % des tirs publics à 25 dB au-dessus du fond et 1 % à 10 dB, pour une fausse alarme par heure (88 % et 17 % pour dix). Le rappel à prendre dépend donc de la distance des chasseurs, et seuls des tirs d'essai sur place le diront. Rappel bas et portée courte décrivent en partie la même chose : ne pas les cumuler.

À ce niveau de chasse, l'incertitude vient surtout des sorties de chasse et des différences entre points. Un détecteur dont le rappel changerait d'une année à l'autre (autre appareil, pluie, feuillage) fabriquerait en revanche un faux changement : passer de 80 % à 50 % ressemble à une baisse de 38 %.

**La réécoute n'est abordable qu'avec quelques fausses alarmes par jour.** Les heures sont données plus bas, dans « Piles, cartes et temps d'écoute ».

**Une nuit ou un jour seuls sont risqués.** Les tirs tombent pour deux tiers la nuit à Korup (saisons 2013-2014 et 2014-2015), mais surtout de 10 h à 14 h au Vietnam. Si les chasseurs changent d'horaire, un suivi de nuit y verrait une baisse qui n'existe pas.

## Si les hypothèses sont fausses

Deux hypothèses changent nos conseils eux-mêmes, et aucune n'a de source pour la chasse en Guyane.

**Le nombre de tirs par sortie et l'inégalité entre points changent le sens d'un silence.** Chance de ne détecter aucun tir, en continu :

| Hypothèse changée | 12 points × 13 semaines, 0,08 tir par semaine | 24 points × 13 semaines, 0,08 tir | 4 points × 13 semaines, 0,6 tir |
|---|---|---|---|
| aucune (cas central) | 6 % | moins de 1 % | moins de 1 % |
| 1,2 tir par sortie | moins de 1 % | moins de 1 % | moins de 1 % |
| les 86 groupes du Congo, tels quels | 8 % | moins de 1 % | 1 % |
| détecteur qui retrouve 50 % des tirs | 9 % | moins de 1 % | 1 % |
| points très inégaux | 10 % | moins de 1 % | 6 % |
| 8 tirs par sortie | 24 % | 6 % | 6 % |
| 8 tirs par sortie et points très inégaux | 28 % | 8 % | 15 % |

**Une variation commune à tous les points trompe le test.** La pluie, la lune ou une fête peuvent faire varier la chasse partout à la fois. Le test compare les points entre eux : il ne voit pas cet écart commun et le prend pour un vrai changement. Plus il y a de points et moins il y a de semaines, plus il se trompe. Le tableau donne les faux changements annoncés alors que rien n'a changé (5 % attendus), pour une variation commune de 0, 0,3 et 0,6 d'une semaine à l'autre (coefficient de variation, valeurs supposées). Les trois dernières colonnes donnent la baisse visible une fois le test rendu plus sévère, pour revenir à 5 % de faux changements.

| Plan, 1,6 tir par semaine | Faux changements : 0 | 0,3 | 0,6 | Baisse visible corrigée : 0 | 0,3 | 0,6 |
|---|---|---|---|---|---|---|
| **Plans discutés ici** | | | | | | |
| 12 points × 13 semaines | 6 % | 6 % | 10 % | 72 % | 74 % | 81 % |
| 24 × 4, tous en même temps | 5 % | 10 % | 21 % | 70 % | 77 % | 91 % |
| 24 × 4, en trois groupes de 8 à des dates différentes | 5 % | 6 % | 10 % | 70 % | 72 % | 79 % |
| 24 × 13 | 5 % | 8 % | 16 % | 54 % | 58 % | 68 % |
| 32 × 26 | 5 % | 7 % | 15 % | 41 % | 45 % | 52 % |
| **Même effort, 104 enregistreurs-semaines** | | | | | | |
| 4 × 26 | 5 % | 5 % | 5 % | rien | rien | rien |
| 8 × 13 | 5 % | 6 % | 8 % | 83 % | 85 % | 90 % |
| 13 × 8 | 5 % | 7 % | 11 % | 74 % | 80 % | 87 % |
| 26 × 4 | 5 % | 10 % | 23 % | 68 % | 77 % | 90 % |
| 52 × 2 | 5 % | 17 % | 38 % | 62 % | 80 % | rien |

Trois leçons. À effort égal, l'avantage des points sur les semaines est net sans variation commune, et disparaît avec une variation de 0,6. À 13 semaines, passer de 12 à 24 points reste utile dans tous les cas, mais avec une variation commune le test annonce plus souvent un faux changement : une baisse juste sous le seuil ne doit pas être crue sans autre indice. Enfin, la rotation protège : trois groupes à des dates différentes se trompent deux fois moins que 24 points écoutés en même temps. La limite plus sévère se calcule ici parce que la variation est connue ; sur le terrain, il faudrait plusieurs années pour l'estimer.

## Piles, cartes et temps d'écoute

**Temps d'écoute**, pour 12 points pendant 13 semaines, soit 1 092 jours d'enregistrement :

| Fausses alarmes, par enregistreur | Alertes à écouter | À 10 secondes l'alerte | À 62 secondes l'alerte |
|---|---|---|---|
| 1 par jour | 1 100 | 3 h | 19 h |
| 10 par jour | 10 900 | 30 h | 190 h |
| 1 par heure | 26 200 | 73 h | 450 h |
| 10 par heure | 262 000 | 730 h | 4 500 h |

Dix secondes est une durée posée. Soixante-deux secondes est la seule durée mesurée dans ce projet, entre deux réponses (1 112 écarts), mais pour *A. blanci* et des extraits de 30 s : un tir se reconnaît sans doute plus vite. Or les rappels de Perch mesurés dans notre fond sonore le sont à une ou dix fausses alarmes **par heure**, pas par jour : tout écouter est alors hors de portée, et un seuil plus sévère retrouve encore moins de tirs. On fixe donc un budget d'écoute par lot, les extraits les mieux notés ([règle](../seuils_projets/RAPPORT.md)). Un tel budget trouve des tirs, mais les comptes ne sont comparables d'une année à l'autre que si le seuil et la part de tirs manqués restent les mêmes, ce qui reste à vérifier.

**Piles et cartes**, par point, pour 13 semaines en continu (mêmes calculs que pour les [grenouilles](../plan_suivi_grenouilles/RAPPORT.md), à 80 % de la durée annoncée par les fabricants) :

| Appareil | Autonomie | Jeux de piles pour 13 semaines |
|---|---|---|
| Song Meter Mini 2, 8 piles AA alcalines | environ 12 jours | 8 |
| Song Meter Mini 2, 6 accus lithium-ion | environ 29 jours | 4 |
| AudioMoth, 3 piles AA alcalines | environ 5 jours à 48 kHz, 6 à 32 kHz | 17 à 48 kHz, 15 à 32 kHz |

Le son pèse 8,3 Go par jour à 48 kHz, soit **755 Go par point** ; à 32 kHz, la fréquence que Perch utilise, 5,5 Go par jour et 503 Go. Passer à 32 kHz soulage les cartes, presque pas les piles. Avec 12 points et des piles alcalines, il faut donc une visite par point tous les 11 jours environ, ou une batterie extérieure, dont la durée n'a pas été calculée ici. La rotation (trois groupes, 4 semaines chacun) demande 3 jeux de piles alcalines, ou 1 jeu d'accus, et 232 Go par point à 48 kHz. Ces autonomies n'ont pas été vérifiées sur le terrain : chaleur et humidité peuvent les réduire.

## Ce que nous proposons

1. **Pour une première campagne, chercher la fréquence locale** : au moins 12 points d'écoute, 13 semaines, en continu et jour et nuit. Si aucun tir n'est détecté, on ne pourra pas conclure que l'on ne chasse pas. Une fréquence moyenne de 0,08 tir par semaine donnerait ce silence dans 6 % des cas avec nos hypothèses centrales, mais dans 24 à 28 % des cas si les tirs viennent par groupes de 8, et dans 58 % des cas si la portée n'est que de 500 m. En revanche, si la portée est de 1,2 km, une fréquence moyenne de 0,6 ou plus deviendrait très peu probable : elle donnerait ce silence dans moins de 1 % des cas, quelle que soit l'hypothèse essayée. À 500 m, on ne peut pas l'écarter ainsi : 3 % dans le cas central, mais 16 % si les tirs viennent par groupes de 8, et 20 % si les points sont en plus très inégaux. Cela suppose un détecteur dont le rappel a été vérifié sur place.
2. **Pour suivre une évolution, viser 24 points pendant 13 semaines si la portée est de 1,2 km, et plutôt 64 points ou plus si elle est de 500 m**, réécoutés aux mêmes dates chaque année. Ne pas gagner des points en raccourcissant l'écoute. S'il n'y a que 8 enregistreurs, les déplacer deux fois : trois groupes de 8 points, 4 semaines chacun, en 12 semaines. Cette rotation, simulée, vaut à peu près 12 enregistreurs laissés 13 semaines (à 1,2 km de portée, baisse visible de 70 % contre 71 %, et 10 % de faux changements chacun si la variation commune est de 0,6). Elle est meilleure que 24 enregistreurs posés ensemble pendant 4 semaines.
3. **Mesurer d'abord la portée et le rappel sur place**, car ils décident du nombre de points, par des tirs d'essai autorisés à des distances connues. Entre 500 m et 1,2 km, la surface écoutée par 24 points passe de 19 à 109 km².
4. **Refaire ce calcul avec les fréquences mesurées** : deux commandes, données en tête de `plan_tirs.py` et de `plan_figure.py`.

## Limites

- **Aucune fréquence ne vient de Guyane.** Les quatre niveaux de chasse sont des exemples, pas une estimation pour nos forêts.
- **La variation propre à chaque point d'une année à l'autre est l'hypothèse la plus fragile.** À Bioko, elle vaut 0,8 si les tirs sont isolés (de 0,2 à 1,2 d'après un tirage avec remise des dix points), et devient nulle si l'on y suppose des groupes de 3,7 tirs. Dix points ne permettent pas de trancher ; 0,5 est un choix.
- **Bioko : l'article conclut déjà à une baisse entre 2018 et 2019** (test de Wilcoxon apparié, V = 55, p < 0,001). Ce test porte sur les tirs par semaine d'écoute, comme le nôtre, qui compte en tirs par heure : c'est la même grandeur, à l'unité près. Cette fréquence baisse aux dix points, de 64 % au total, et notre test trouve aussi une baisse (p = 0,003). Ce n'est pas une confirmation indépendante : ce sont les mêmes données. Les comptes bruts, eux, ne montrent pas de baisse démontrée : 348 tirs puis 248, soit 29 % de moins, mais cinq points sur dix augmentent (même test de Wilcoxon, refait ici : p = 0,56). La baisse vient donc en grande partie de la correction par la durée d'écoute, qui double entre les deux années (21 559 heures puis 42 566). Comme l'article ne détaille pas les mois couverts par chaque point, la taille de la baisse reste incertaine.
- Le nombre de tirs par sortie vient d'une seule étude, qui porte sur le braconnage d'éléphants et compte des rafales d'armes automatiques. Rien ne montre qu'il vaut pour la chasse au fusil. Sa loi géométrique est un choix.
- La variation commune à tous les points n'a aucune source chiffrée : 0,3 et 0,6 sont des exemples.
- Les points sont supposés assez éloignés pour ne pas entendre les mêmes tirs, et placés sans viser les endroits les plus chassés. Des points choisis près des pistes décriraient les pistes, pas la zone.
- Les semaines sont supposées complètes : pannes et changements de piles ou de cartes oubliés s'ajoutent.
- Les pièges, les chiens et les armes silencieuses ne s'entendent pas. Un tir n'est pas une preuve d'illégalité, et un nombre de tirs n'est pas un nombre d'animaux tués.

Méthode : 4 000 simulations par cas, soit 1,2 point d'incertitude sur une puissance de 80 %. Intervalle de Student entre points. Changement jugé par un test de Student apparié sur la racine carrée des comptes ; sans variation commune entre les points, il annonce un faux changement dans 6 % des cas au plus ; avec elle, jusqu'à 38 % (52 points, 2 semaines). La chance de ne rien détecter vient d'une formule exacte ; la simulation s'en écarte de 1,8 point au plus sur la grille.
