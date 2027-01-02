# Tirs, pluie, kwata, quatre grenouilles : où en est chaque projet

État au 2 janvier 2027, écrit en autonomie, à relire par Léonard. Cette page résume les études de janvier sur les projets autres qu'*A. blanci*. Chaque chiffre est recopié du rapport indiqué par un lien, sauf les calculs signalés comme faits ici.

## Ce qui vaut pour tous les projets

**Personne n'a encore écouté nos sons pour ces projets.** Trois files d'écoute sont prêtes : 160 extraits pour les tirs, 170 pour la pluie, 160 pour le kwata. [Aucun extrait n'est écouté](../scripts/seuils_projets/RAPPORT.md). On ne sait donc pas si nos enregistrements contiennent un tir ou un kwata, ni combien il y pleut. Les quatre grenouilles n'ont aucun enregistrement.

**Ces files mêlent exprès des notes hautes et basses, dans le désordre**, pour mesurer aussi ce que l'ordinateur rate. Pour les tirs et le kwata, 60 extraits sur 160 viennent de passages moins bien notés que les 1 % du haut, et 10 sont des enregistrements pris au hasard. Beaucoup d'extraits sans le son cherché ne voudront donc pas dire que le tri est mauvais.

**D'où vient un chiffre.** *Public* : des sons de jeux publics, avec l'étiquette de leurs auteurs (dernière version, douteux exclus) ; presque tous viennent d'autres pays. *Guyane* : nos enregistrements, notés par l'ordinateur mais non écoutés pour ce projet. *Mélange* : un son public ajouté par calcul à notre fond sonore. *Calcul* : une simulation à partir d'hypothèses.

**Les mots.**

- **Perch** : un modèle public qui reconnaît environ 15 000 sons et donne une note à chaque passage. Une note haute n'est pas une présence.
- **Modèle entraîné** : un petit modèle que nous ajoutons à Perch, ou à un autre modèle public, BirdNET, et qui apprend sur des exemples.
- **Note de tri** (« AP » dans les rapports) : 1 si tous les bons sons sont classés devant ; le niveau du hasard est donné à côté. Elle est mesurée sur des jeux de sons que nos modèles n'avaient pas appris.
- **Entre crochets** : la fourchette à 95 %, obtenue en retirant au sort les mêmes données de nombreuses fois. Elle ne dit pas ce qui arriverait dans une forêt nouvelle.
- **Fausse alarme** : un passage signalé où le son cherché n'est pas.
- **Point d'écoute** : un enregistreur posé à un endroit.
- **Portée efficace** : le rayon d'un cercle imaginaire où tout serait retrouvé, et qui donnerait autant de sons que la réalité. Elle sert à calculer un plan de suivi. Ce n'est pas la distance jusqu'où l'on retrouve un son : bien avant ce rayon, un son sur deux est déjà perdu, et quelques-uns viennent de plus loin.

**Trois leçons communes.** Perch, sans rien apprendre de plus, est un bon premier tri. Un seuil réglé ailleurs ne tient pas chez nous : pour chercher un son, on choisit plutôt [combien d'extraits écouter](../scripts/seuils_projets/RAPPORT.md), en commençant par les mieux notés. Nos trois files, qui servent à mesurer, s'écoutent au contraire dans leur ordre. Un silence ne prouve jamais une absence. La grande comparaison de modèles pour les tirs, la pluie et le kwata [est encore en cours](../scripts/banc_projets/PROTOCOLE.md) : aucun de ses chiffres n'est donné ici.

## Tirs

**Où il en est.** Perch peut choisir quoi écouter. Rien ne permet encore de dire qu'on a tiré quelque part, ou non.

| Ce qui marche | Chiffre | Origine |
|---|---|---|
| [Trier avec Perch](modeles/projets/Gunshot.md) | note de tri de 0,77 [0,72 ; 0,82], hasard 0,15 ; quatre jeux, 1 088 fichiers avec un tir | public |
| [Trouver des tirs en 50 écoutes](nouvelle-cible.md), quand 5 % des fichiers en ont un | de 5 à 50 tirs selon le jeu, contre 2 ou 3 au hasard | public |
| [Retrouver un tir fort dans notre fond](../scripts/injection_fond_guyane/RAPPORT.md) | la moitié des tirs à 25 décibels au-dessus du fond [21 ; 29], pour une fausse alarme par heure | mélange |
| [Compter une fois un tir capté par quatre micros](../scripts/tirs_entre_micros/RAPPORT.md), après écoute | 1,04 [1,02 ; 1,06] au lieu de 2,1 dans les conditions de départ, où des erreurs se compensent ; jusqu'à 1,45 dans de moins bonnes | calcul |

**Le 0,77 est sans doute un peu trop beau.** Le jeu du Belize fournit 746 des 1 088 fichiers, et [357 de ses tirs viennent de trois jours sans aucun son sans tir](../scripts/signal_tirs/RAPPORT.md). Sans ces trois jours, la note y passe de 0,62 à 0,45, et la moyenne des quatre jeux serait d'environ 0,73 (calcul fait ici, après coup). De plus, 1 088 fichiers ne sont pas 1 088 tirs : un même tir est parfois dans deux fichiers.

**Ce qui ne marche pas**

- **Nos modèles entraînés ne dépassent pas Perch.** Celui du kit obtient [0,56 [0,50 ; 0,61]](modeles/projets/Gunshot.md) ; mieux réglé, [0,74](../scripts/tete_partant_de_perch/RAPPORT.md) (public). [Ajouter des mesures du son](../scripts/signal_tirs/RAPPORT.md) n'apporte aucun gain démontré.
- **Le seuil actuel ne trie pas.** Il signale [96 extraits sur 100](../scripts/seuils_projets/RAPPORT.md) (Guyane). Réglé pour 20 fausses alarmes par heure, un seuil en donne 317 dans un jeu et aucune dans un autre (public).
- **Un tir faible est presque toujours manqué** : à 10 décibels au-dessus du fond, Perch en retrouve [1 à 17 sur 100](../scripts/injection_fond_guyane/RAPPORT.md), selon le nombre de fausses alarmes accepté (mélange).

**Ce qu'on ne sait pas**

- **La part de vrais tirs dans la file.** Parmi les 300 passages les mieux notés de trois points d'écoute, [87 % [81 ; 92]](guides-ecoute/pieges/guide.md) ont la forme d'un claquement très bref, peut-être des gouttes (Guyane, image non écoutée).
- **La distance à laquelle Perch retrouve un tir.** D'après un [calcul non validé](../scripts/portee_detecteurs/RAPPORT.md), il en retrouve un sur deux jusqu'à 155 m [75 ; 295] pour une fausse alarme par heure, et jusqu'à 410 m [215 ; 765] pour dix. La portée efficace est plus grande : 360 m [220 ; 580] et 735 m [445 ; 1 305]. Ici, les crochets donnent l'effet des hypothèses. Le nombre d'enregistreurs en dépend.
- **Combien on chasse en Guyane.** Avec 1,6 tir par semaine et par enregistreur, voir une baisse d'environ la moitié demande [24 à 32 points d'écoute à 1,2 km de portée, mais 64 à 96 à 500 m](../scripts/plan_suivi_tirs/RAPPORT.md), pendant 13 semaines par an. Avec 0,6 tir, on ne verrait plus que les baisses d'environ deux tiers (calcul). Ces nombres supposent un enregistrement sans arrêt, 80 % des tirs retrouvés et toutes les alertes réécoutées. C'est demander beaucoup à Perch, vu le tableau.

**Prochaine action : écouter les 160 extraits**, 57 minutes de son, dans l'ordre, après le [guide des tirs](guides-ecoute/tirs/guide.md) et la page des [pièges](guides-ecoute/pieges/guide.md). Seule cette écoute dira si la note de Perch mène à de vrais tirs chez nous. Ensuite, des tirs d'essai autorisés mesureront la portée. Un modèle local vaut la peine vers [50 tirs confirmés et 200 sons sans tir](../scripts/tete_partant_de_perch/RAPPORT.md) : il gagne alors 0,11 [0,03 ; 0,19] sur Perch, surtout grâce à un seul jeu (public). Ce nombre est optimiste, car les sons appris et les sons jugés ont la même origine : chez nous, il en faudra sans doute plus.

**À ne pas oublier.** Un tir n'est pas une infraction. Les bilans se donnent [par grande zone et par mois](../scripts/tirs_entre_micros/RAPPORT.md), jamais avec un lieu et une date précis.

## Pluie

**Où il en est.** La réponse « pluie » de Perch peut être notée à côté de chaque son, pour comparer des sons d'un même enregistreur. Elle ne dit pas « il pleut », et ne doit écarter aucun son.

| Ce qui marche | Chiffre | Origine |
|---|---|---|
| [Trier avec Perch](modeles/projets/Rain.md) | note de tri de 0,77 [0,69 ; 0,82], hasard 0,44 ; cinq jeux, 4 074 fichiers de pluie | public |
| [Mesurer le niveau sonore grave](../scripts/signal_pluie/RAPPORT.md), entre 0,6 et 1,2 kHz, avec un seuil réglé sur place | 88 à 89 % des fichiers de pluie trouvés, 5 % des fichiers secs pris à tort ; pluviomètre en Amazonie brésilienne | public |
| [Apprendre sur quelques sons du lieu](../scripts/tete_partant_de_perch/RAPPORT.md), en partant de Perch | dès 5 sons de pluie et 20 sans pluie, la note de tri gagne 0,18 sur Perch ; sans le jeu ESC-50, qui porte plus de la moitié du gain, il faut 10 sons de pluie : 0,11 [0,02 ; 0,24] | public |

La dernière ligne est optimiste : les sons appris et les sons jugés viennent des mêmes jeux.

**Ce qui ne marche pas**

- **Retirer les sons pluvieux.** Un seuil de Perch réglé pour garder 90 % de la pluie des jeux publics écarterait aussi [20 % des 69 extraits où *A. blanci* chante](../scripts/signal_pluie/RAPPORT.md) (Guyane ; dernière version de chaque écoute, intervalle encore valable, espèce sûre).
- **Emporter un seuil ailleurs.** En Amazonie, le même seuil porté sur un autre enregistreur trouve [de 77 à 95 % de la pluie et prend de 2 à 23 % des fichiers secs](../scripts/signal_pluie/RAPPORT.md) (public). Chez nous, le seuil actuel signale [85 extraits sur 100](../scripts/seuils_projets/RAPPORT.md) (Guyane).
- **Reconnaître toutes les pluies.** En 50 écoutes, Perch trouve [8 pluies dans le jeu d'Alaska et 37 dans un jeu de forêt tempérée](nouvelle-cible.md) (public).
- **Faire mieux que Perch avec un modèle entraîné, sans son du lieu** : [aucun gain n'est démontré](../scripts/tete_partant_de_perch/RAPPORT.md) pour les quatre essayés (public).

**Ce qu'on ne sait pas**

- **La part du temps où il pleut dans nos enregistrements**, et la note que Perch donne à une pluie fine ou à l'[égouttement des arbres](guides-ecoute/pluie/guide.md), absents ou presque des jeux publics.
- **Si la pluie trompe le tri des tirs.** Quand la réponse « pluie » est haute, la réponse « coup de feu » de Perch, celle de notre file des tirs, [signale 21 % des sons sans tir, contre 5 % sinon](../scripts/covariable_pluie/RAPPORT.md) : 16 points de plus [2 ; 36], dans le même sens dans les trois jeux (public). La cause reste inconnue : les deux réponses sortent du même modèle, et personne n'a écouté ces sons pour la pluie. Pour un modèle entraîné sur BirdNET, l'effet change de sens d'un jeu à l'autre.

**Prochaine action : écouter la file de la pluie**, en commençant par les 50 premiers extraits, après le [guide de la pluie](guides-ecoute/pluie/guide.md). Elle dira si la note de Perch suit la pluie chez nous, servira à régler un premier seuil et donnera les exemples d'un modèle local. D'après une méthode publiée, [environ 200 fichiers de 15 secondes](../scripts/signal_pluie/RAPPORT.md) suffisent à ce réglage.

## Kwata

**Où il en est.** Perch peut proposer des passages à écouter. Aucun modèle ne peut dire qu'il y a des kwatas, ni qu'il n'y en a plus. Le kwata (*Ateles paniscus*) est un singe-araignée ; presque tous les sons publics viennent d'autres espèces de ce groupe.

| Ce qui marche | Chiffre | Origine |
|---|---|---|
| [Trier tous les singes-araignées](modeles/projets/Kwata.md) avec la plus haute de six réponses de Perch | note de tri de 0,81 [0,69 ; 0,90], hasard 0,31 ; deux jeux, 43 fichiers positifs | public |
| [Même tri](modeles/projets/Kwata.md) avec la seule réponse « kwata », **celle de notre file** | 0,51 [0,40 ; 0,66], hasard 0,31 ; mêmes fichiers | public |
| [Séparer le kwata des autres singes](../scripts/etude_kwata/RAPPORT.md) avec cette réponse « kwata » | un kwata passe devant un autre singe 97 fois sur 100 [84 ; 100] ; 8 sons seulement | public |

**La réponse qui a servi à tirer nos 160 extraits ne vaut donc pas 0,81.** Le 0,51 est bas surtout parce que la plupart des sons à trouver sont d'autres espèces ; pour le kwata lui-même, cette réponse est [préférable](modeles/projets/Kwata.md). Étiquettes corrigées, il reste 39 fichiers, dont 7 kwatas, et les deux notes deviennent 0,80 [0,65 ; 0,90] et 0,49 [0,37 ; 0,64]. Ces trois lignes sont trop belles : Perch a sans doute appris sur ces sons.

**Ce qui ne marche pas**

- **Apprendre le kwata sur des singes de zoo.** Le modèle entraîné ainsi classe un kwata de terrain devant un autre singe [53 fois sur 100 [25 ; 78]](../scripts/etude_kwata/RAPPORT.md), comme à pile ou face (public). Dans notre fond sonore, un modèle appris sur les jeux publics ne retrouve [jamais plus de 5 %](../scripts/injection_fond_guyane/RAPPORT.md) des sons, pour une fausse alarme par heure (mélange).
- **Le seuil actuel** : il signale [99 extraits sur 100](../scripts/seuils_projets/RAPPORT.md) (Guyane).

**Ce qu'on ne sait pas**

- **Comment crie le kwata, mesures en main.** [Aucune mesure publiée n'a été trouvée](guides-ecoute/kwata/guide.md) ; le guide s'appuie surtout sur une espèce d'Amérique centrale.
- **À quelle distance Perch retrouve un cri.** Un [calcul](../scripts/portee_detecteurs/RAPPORT.md) sur des cris d'atèles donne un cri sur deux jusqu'à 15 m [0 ; 30] pour une fausse alarme par heure, et 30 m [10 ; 60] pour dix. La portée efficace serait de 85 m [50 ; 145] et 105 m [60 ; 185]. Les crochets donnent encore l'effet des hypothèses. La force du cri est supposée : c'est un ordre de grandeur, pas une distance pour poser les micros. Il ne dit pas non plus jusqu'où une personne l'entend.
- **Si 4 points d'écoute et 14 jours suffisent à confirmer sa présence** sur 255 hectares. Le [calcul](../scripts/plan_suivi_kwata/RAPPORT.md) donne plus de 99 % de réussite, et 83 % si tout est défavorable, avec jusqu'à 560 extraits écoutés. Mais il repose sur la voix d'une autre espèce, l'atèle de Geoffroy, et suppose 75 % des cris retrouvés dans son cas central. Comparé à un vrai suivi au Costa Rica, ce cas donne 5 fois moins de cris que la réalité : ce contrôle est manqué. L'erreur va dans le sens de la prudence, mais ne prouve rien pour la Guyane.
- **La part des cris retrouvés.** Pour la connaître à 10 points près, il faudrait [60 à 93 kwatas de points différents](../scripts/etude_kwata/RAPPORT.md). Nous en avons 8 sons de terrain, de 6 auteurs, en comptant des fichiers décodés depuis.

**Prochaine action : écouter les 160 extraits**, 56 minutes de son, [environ 2 heures de travail](../scripts/etude_kwata/RAPPORT.md) (estimation). Il faut d'abord nommer une personne qui connaît l'espèce : tout premier cri lui est soumis, et reste [« douteux »](guides-ecoute/kwata/guide.md) jusqu'à son accord. Cette écoute dira si le haut du classement contient des kwatas. Ensuite viendra un [essai de 14 jours](../scripts/plan_suivi_kwata/RAPPORT.md) là où la présence est déjà connue, pour remplacer ces hypothèses par des mesures.

**À ne pas oublier.** Le kwata est protégé et pourtant chassé : [ni lieu ni date d'écoute](modeles/projets/Kwata.md) dans un document public.

## Quatre grenouilles sans annotation

**Où elles en sont.** Trois *Anomaloglossus*, proches d'*A. blanci*, et un *Pristimantis*. Les projets sont créés et réglés d'après les mesures publiées, mais [ils n'ont aucun son](../scripts/plan_suivi_grenouilles/RAPPORT.md). Rien n'est donc mesuré sur un animal réel.

| Espèce | Perch a-t-il un nom pour elle ? | Sons publics trouvés, non écoutés | Chance de l'entendre si elle est là (calcul) |
|---|---|---|---|
| [*A. surinamensis*](../detecteurs/Surinamensis/README.md) | oui | 4 | [99,6 % ; 17 % au pire](../scripts/plan_suivi_grenouilles/feuilles/A_surinamensis.md) |
| [*A. degranvillei*](../detecteurs/Degranvillei/README.md) | non | aucun sûr | [99,6 % ; 19 % au pire](../scripts/plan_suivi_grenouilles/feuilles/A_degranvillei.md) |
| [*A. dewynteri*](../detecteurs/Dewynteri/README.md) | non | aucun | [plus de 99 % ; 29 % au pire](../scripts/plan_suivi_grenouilles/feuilles/A_dewynteri.md) |
| [*P. espedeus*](../detecteurs/Espedeus/README.md) | oui | 5 | [88 à 99 % même avec dix fois moins de mâles ; 53 % avec trente fois moins](../scripts/plan_suivi_grenouilles/feuilles/P_espedeus.md) |

Les plans : 8 points d'écoute et deux poses de 10 jours pour les deux premières, 12 points et trois périodes de 14 jours pour *A. dewynteri*, 5 points et 7 jours pour *P. espedeus*. « Au pire » veut dire que toutes les hypothèses sont défavorables à la fois.

**Ce qui marche**

- **Le plan de *P. espedeus* repose sur un vrai suivi, fait en Guyane par d'autres** : là où elle est présente, de janvier à avril, [88 % de chances de l'entendre en un soir et 71 % en un matin](../scripts/plan_suivi_grenouilles/RAPPORT.md).
- **Enregistrer 2 minutes sur 10, de 5 h à 19 h**, est [aussi efficace que sans arrêt](../scripts/plan_suivi_grenouilles/RAPPORT.md) pour les trois *Anomaloglossus*, avec huit fois moins de données (calcul).

**Ce qui ne marche pas**

- **Ajouter des jours quand le chant porte peu.** S'il ne porte qu'à 4 mètres, la chance avec 8 points d'écoute reste à [45 % pour deux espèces et 70 % pour *A. surinamensis*](../scripts/plan_suivi_grenouilles/RAPPORT.md), même en passant de deux poses de 10 jours à trois de 14 jours (calcul). Ce sont les points d'écoute en plus qui aident : avec les 12 points prévus pour *A. dewynteri*, la même formule donne environ 60 %, et 78 % avec 20 points (calcul fait ici).
- **Nommer l'espèce au son seul.** *A. degranvillei* et *A. dewynteri* chantent [à la même hauteur](guides-ecoute/grenouilles/guide.md) ; il faut aussi la durée de la note, la température et le lieu. Ces mesures publiées viennent de 2 et 3 chants.

**Ce qu'on ne sait pas.** La force du chant des trois *Anomaloglossus*, leur nombre, leurs jours et leurs heures de chant sont supposés. Sans la force du chant, [un silence ne permet pas d'écrire « absence probable »](../scripts/plan_suivi_grenouilles/RAPPORT.md).

**Prochaine action : commencer par *P. espedeus***, avec sa [feuille de pose](../scripts/plan_suivi_grenouilles/feuilles/P_espedeus.md) et l'accord des gestionnaires. C'est le plan le plus court et le plus sûr, et sa saison, de janvier à mars, est ouverte. En même temps, écrire aux auteurs des descriptions, qui ont enregistré les quatre espèces. Pour les *Anomaloglossus*, mesurer d'abord la force du chant d'*A. blanci* et d'*A. baeobatrachus*, plus accessibles : c'est la plus grande inconnue du calcul. Le [guide des grenouilles voisines](guides-ecoute/grenouilles/guide.md) aide à reconnaître les premiers chants ; un spécialiste les confirme.

## Limites de cette page

- Presque tous les bons chiffres viennent de sons publics ou de calculs. Ils comparent des méthodes ; ils ne promettent rien chez nous.
- Les étiquettes des sons publics sont celles de leurs auteurs. [180 sur 18 424](../scripts/erreurs_projets/RAPPORT.md) sont contredites par tous nos modèles et restent à réécouter.
- Les études de janvier ont été faites en autonomie. Cette page est à refaire après les premières écoutes et à la fin de la grande comparaison.

Pour ouvrir un autre projet : [le premier jour](demarrer-un-projet.md) et [chercher un son nouveau](nouvelle-cible.md).
