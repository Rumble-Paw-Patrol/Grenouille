# Ramener chaque fenêtre au même volume avant Perch : est-ce que le seuil tient mieux ?

2 janvier 2027. Règles fixées dans `PROTOCOLE.md` avant les calculs ; les vérifications ajoutées après y sont datées. Les tris et les seuils sont mesurés sur des sons de jeux publics, aucun de nos sites : ils comparent des façons de faire, ils ne disent pas combien de tirs ou de pluie on trouvera en Guyane.

## En bref

- **Ce n'est pas déjà fait chez nous, mais les auteurs de Perch le font.** Le kit et bacpipe donnent le son à Perch sans toucher au volume. Le code de Google, lui, met d'abord la crête de chaque fenêtre de 5 s à 0,25. Nos notes ne sont donc pas exactement celles de la recette d'origine.
- **Oui, le seuil devient plus stable quand le volume change.** Avec 20 dB de moins, 19 des 68 tirs signalés sont perdus aujourd'hui, et 0 ou 1 si le volume est ramené sans plafond. Sur quatre altérations de volume et de saturation, la part des sons qui changent de côté du seuil passe de 8,8 % à 2,9-5,1 % pour les tirs et de 6,7 % à 1,9-4,3 % pour la pluie.
- **Le tri change peu.** Pour les tirs, aucune baisse d'AP démontrée. Pour la pluie, ramener la crête coûte un peu (−0,014, intervalle sous zéro) ; ramener le niveau du fond ou la valeur efficace, sans baisse démontrée, mais les quatre écarts sont négatifs.
- **Au seuil de l'étude, aucun silence n'est devenu un tir ou une pluie** : 0 sur 60 silences fabriqués, et aucun des 308 fonds de nos sites n'est nouvellement signalé « tir » ou « pluie ».
- **Mais ce seuil de pluie est très haut (7,7-7,8), et il cache un risque.** Avec un seuil plus bas, chacune des quatre façons peut faire signaler « pluie » nettement plus de fonds de nos sites, de 6 à 9 points de plus dans le pire cas avec un seuil refait. Cela dépend du seuil. Si l'on garde le même seuil qu'aujourd'hui, le niveau du fond est la façon qui fait le moins monter les notes des fonds ; si l'on refait le seuil après avoir ramené le volume, ce qu'il faut faire en pratique, cet avantage ne tient plus.
- **Ce que cela ne règle pas : passer d'un jeu à l'autre.** L'écart de notes entre les jeux publics reste le même. Le volume n'en est donc pas la cause principale.
- **Conclusion par les règles** : « niveau du fond » et « valeur efficace » remplissent les trois conditions pour les tirs et pour la pluie, au seuil de l'étude. La recette des auteurs échoue pour la pluie. Ce résultat ne vaut qu'à ce seuil : à un seuil de pluie plus bas, **aucune façon n'est sûre**, et l'étude ne permet pas d'en préférer une.
- **Conseil** : ne pas changer le kit maintenant, car tous les embeddings, têtes et seuils seraient à refaire. Tant qu'un projet garde un seul modèle d'enregistreur et un seul gain, il n'y a presque rien à gagner. À réexaminer si un projet doit mélanger des appareils ou des gains, ou à l'occasion d'un réencodage complet.

## Ce qui est fait aujourd'hui

| Où | Ce qui arrive au volume |
|---|---|
| `kit/embedding/` | rien : découpe, passage à 32 kHz, puis le modèle |
| bacpipe 1.3.5, module `perch_v2.py` | rien : `preprocess` rend le son tel quel |
| Perch 2.0 lui-même | pas de correction complète : une même fenêtre à −20 dB reçoit une autre note |
| perch-hoplite (code de Google) | moyenne retirée, crête de chaque fenêtre mise à 0,25 avant le modèle |

La dernière ligne vient du code public, lu le 2 janvier 2027 à travers un outil qui résume les pages : [taxonomy_model_tf.py](https://github.com/google-research/perch-hoplite/blob/main/perch_hoplite/zoo/taxonomy_model_tf.py) et [zoo_interface.py](https://github.com/google-research/perch-hoplite/blob/main/perch_hoplite/zoo/zoo_interface.py). Nous n'avons pas exécuté ce code.

## Méthode

Mêmes 523 sons, mêmes fenêtres et mêmes altérations que `scripts/robustesse_enregistreur/` : 240 sons pour les tirs (120 avec, 4 jeux), 180 pour la pluie (90 avec, 5 jeux), 103 pour les atèles (43 avec, 2 jeux). Les positifs sont comptés dans la dernière version de chaque étiquette, intervalle encore valable, douteux exclus. Chaque fenêtre est ramenée à un niveau juste avant Perch 2.0, de quatre façons, et notée par la sortie de Perch sans entraînement.

| Façon | Ce qui est ramené au même niveau |
|---|---|
| crête (auteurs) | la plus forte valeur, à −12 dB |
| crête, 20 dB au plus | la même, sans jamais monter le son de plus de 20 dB |
| valeur efficace | le niveau moyen, à −26 dB |
| niveau du fond | le niveau médian des blocs de 50 ms (quantile à 50 %), à −40 dB |

Le seuil de chaque jeu est réglé sur les sons sans la cible des autres publications (5 % laissés passer), refait pour chaque façon. Intervalles à 95 % : 10 000 tirages avec remise des points d'écoute, les mêmes pour toutes les façons, et correction de Holm sur les quatre façons. Le jeu savane ne compte que pour cinq points, deux séances de tir et trois dates d'orage, tirés entiers. Le seuil reste fixe pendant les tirages : son propre hasard n'est pas dans les intervalles.

Contrôles : 55 sons réencodés sans rien changer redonnent exactement les notes de l'étude précédente. Le niveau −12 dB et les deux écrêtages n'entrent pas dans les moyennes, parce qu'une fois la crête ramenée sans plafond ils redonnent le son d'origine ou le son saturé : l'écart est sous −44 dB dans 95 % des cas pour les écrêtages et sous −24 dB pour le niveau −12 dB (au pire −17 dB, pour des sons très faibles que l'arrondi sur 16 bits abîme). Ce raisonnement ne vaut pas pour la crête plafonnée : ces trois altérations ont donc été encodées à part pour la crête, avec et sans plafond (voir « Le plafond de 20 dB »).

![Stabilité, tri et fonds signalés](figures/volume.png)

Le trait est l'intervalle à 95 %. En haut, moins veut dire plus stable ; au milieu, à droite de zéro veut dire un meilleur tri qu'aujourd'hui.

## Le seuil est-il plus stable ?

Part des sons qui changent de côté du seuil, moyenne des classes, des jeux et de quatre altérations (niveau −20 dB, niveau +12 dB coupé, saturation de 6 et de 20 dB).

| | Tirs | Écart avec « rien » | Pluie | Écart avec « rien » |
|---|---|---|---|---|
| rien (aujourd'hui) | 8,8 % | | 6,7 % | |
| crête (auteurs) | 4,0 % | −4,8 points [−6,8 ; −2,3] | 3,9 % | −2,8 points [−4,5 ; −1,0] |
| crête, 20 dB au plus | 5,1 % | −3,6 [−5,3 ; −1,5] | 3,9 % | −2,8 [−4,5 ; −1,0] |
| valeur efficace | 3,6 % | −5,1 [−7,4 ; −2,3] | 4,3 % | −2,4 [−4,1 ; −0,6] |
| niveau du fond | 2,9 % | −5,8 [−8,3 ; −2,9] | 1,9 % | −4,7 [−7,1 ; −2,5] |

Les huit écarts sont démontrés (p corrigée de 0,01 au plus). Pour les atèles, la part passe de 3,7 % à 1,9 % avec trois façons et ne bouge pas avec le niveau du fond ; rien n'est démontré (p corrigée de 0,11 au mieux, 43 positifs).

- **Une bonne part du gain est acquise d'avance.** Ramener le volume annule par construction un changement de volume. C'est utile, mais ce n'est pas une découverte.
- **Contre la saturation, l'aide est faible pour les tirs et non établie pour la pluie.** En ne gardant que les saturations et en faisant la moyenne sur 81 seuils (pour ne pas dépendre de l'endroit où tombe le seuil), la part renversée des tirs passe de 10,9 % à 8,1 % avec le niveau du fond ; celle de la pluie reste à 10,5 % contre 10,8 à 11,5 %, et elle est même nettement un peu plus haute avec la crête. Un son déformé reste déformé, quel que soit son volume.
- **Le gain de la pluie est donc moins grand que dans le tableau.** Avec cette moyenne sur tous les seuils, les quatre altérations ensemble, il est de 1,2 à 2,0 points sur 8,8, au lieu de 2,4 à 4,7 sur 6,7. Le tableau flatte le niveau du fond, dont le seuil laisse moins de sons de pluie signalés au départ (21 contre 31 sur 90, pour 12 et 14 sons sans pluie) : il y a moins à perdre.

### Le plafond de 20 dB rend le seuil moins stable

Un son qui demande déjà plus de 8 dB de gain ne peut pas être remonté entièrement quand on lui retire 12 dB : c'est le cas de 131 des 240 sons des tirs, de 71 des 180 de la pluie et de 21 des 103 des atèles. Les tirs signalés au départ et perdus après l'altération le montrent :

| Tirs perdus | rien (68 signalés) | crête (72) | crête, 20 dB au plus (72) |
|---|---|---|---|
| niveau −12 dB | 10 | 0 | 4 |
| niveau −20 dB | 19 | 1 | 9 |
| écrêtage de 6 dB | 1 | 0 | 0 |
| écrêtage de 20 dB | 8 | 4 | 7 |

Pour la pluie et les atèles, le plafond ne fait pas perdre plus de sons que la crête seule. Sans plafond, le niveau −12 dB et les écrêtages donnent bien presque la même note que la version qu'ils doivent redonner (écart médian de 0,01 au plus), mais pas toujours : un son sans plafond bouge de 1,1 point au pire à −12 dB. La valeur efficace et le niveau du fond n'ont pas été encodés sur ces trois altérations ; sans plafond, ils appliquent au même son un autre gain, et nous supposons qu'ils se comportent comme la crête.

## Le tri est-il abîmé ?

AP moyenne des jeux, sons d'origine, classes équilibrées exprès (ces AP ne se comparent pas à celles d'autres rapports).

| | Tirs : AP | Écart | Pluie : AP | Écart |
|---|---|---|---|---|
| rien (aujourd'hui) | 0,946 | | 0,912 | |
| crête (auteurs) | 0,940 | −0,006 [−0,017 ; +0,003] | 0,897 | −0,014 [−0,025 ; −0,003] |
| crête, 20 dB au plus | 0,940 | −0,007 [−0,017 ; +0,003] | 0,898 | −0,013 [−0,024 ; −0,002] |
| valeur efficace | 0,935 | −0,011 [−0,024 ; +0,000] | 0,904 | −0,008 [−0,020 ; +0,007] |
| niveau du fond | 0,944 | −0,003 [−0,009 ; +0,004] | 0,899 | −0,012 [−0,027 ; +0,007] |

| AP par jeu | rien | crête | crête, 20 dB | efficace | fond |
|---|---|---|---|---|---|
| tirs, Albufera | 0,87 | 0,84 | 0,84 | 0,85 | 0,87 |
| tirs, Belize | 0,94 | 0,94 | 0,94 | 0,92 | 0,92 |
| tirs, savane | 0,98 | 0,99 | 0,99 | 0,98 | 0,99 |
| tirs, Vietnam | 1,00 | 1,00 | 1,00 | 1,00 | 1,00 |
| pluie, BE-Ambient | 0,95 | 0,94 | 0,95 | 0,94 | 0,95 |
| pluie, EDANSA | 0,84 | 0,82 | 0,82 | 0,83 | 0,85 |
| pluie, ESC-50 | 0,77 | 0,73 | 0,73 | 0,75 | 0,70 |
| pluie, hardRain Brésil et Java | 1,00 | 1,00 | 1,00 | 1,00 | 1,00 |
| atèles, iNaturalist | 0,84 | 0,84 | 0,84 | 0,84 | 0,85 |
| atèles, Tierstimmenarchiv | 0,78 | 0,78 | 0,78 | 0,76 | 0,79 |

- **« Pas de baisse démontrée » n'est pas « pas de baisse ».** Pour la pluie, le niveau du fond pourrait coûter jusqu'à 0,027. Pour les tirs, la valeur efficace passe la règle de très peu : le haut de son intervalle est à 0,0001.
- **La baisse de la pluie vient surtout d'ESC-50**, qui n'a que cinq paquets de fichiers et dont Perch connaît les sources.
- **Où va l'information de volume ?** Une pluie forte est plus bruyante, et le volume retiré ne se voit plus dans la note. Le niveau du son, à lui seul, trie la pluie avec une AP de 0,66 en moyenne (de 0,49 à EDANSA à 1,00 à Java, où les sons de pluie sont simplement plus forts). Parmi les sons de pluie, le lien entre la note et le niveau, déjà faible (corrélation de rang moyenne de 0,21), descend à 0,09 avec le niveau du fond et à 0,14-0,18 avec les autres. Ces jeux ne disent pas si la pluie est fine ou forte : nous n'avons donc pas pu mesurer ce que l'on perd sur l'intensité. Si le volume est un jour ramené, il faut ranger le gain appliqué à côté de la note.

## Un silence amplifié devient-il un tir ou une pluie ?

Un fond très calme peut être monté de 34 dB, et un enregistrement muet de 78 dB. C'était la crainte principale.

| Au seuil de l'étude | Silences signalés (60) | Plus haute note de tir / de pluie d'un silence | Fonds de nos sites signalés (308), tir / pluie |
|---|---|---|---|
| rien | 0 | 0,3 / 1,7 | 3 / 5 |
| crête (auteurs) | 0 | 1,9 / 3,2 | 1 / 3 |
| crête, 20 dB au plus | 0 | 0,9 / 2,6 | 1 / 3 |
| valeur efficace | 0 | 1,6 / 3,1 | 1 / 3 |
| niveau du fond | 0 | 0,9 / 2,5 | 1 / 2 |

- **Les silences montent, mais restent sous le seuil.** Les notes des silences fabriqués (bruit d'un Song Meter Mini 2, d'un AudioMoth, arrondi sur 16 bits) montent, pour un même silence, de 2,3 points au plus pour le tir et de 2,4 pour la pluie avec la crête (1,9 et 2,3 avec la valeur efficace, 1,3 et 1,7 avec le niveau du fond, 1,0 et 1,1 avec la crête plafonnée). Le seuil est à 3,6-4,5 pour le tir et à 7,7-7,8 pour la pluie. Zéro sur 60 laisse encore possible une part de 5 % (règle de trois).
- **Le seuil de la pluie est ici très haut**, à cause des sons sans pluie d'ESC-50. Avec le plus bas seuil du rapport précédent (4,1), aucun silence n'est signalé non plus, mais la marge est mince avec la crête (3,2) et la valeur efficace (3,1). Pour les fonds de nos sites, le résultat change, comme le montre la partie suivante.
- **Ce que sont ces fonds.** 308 fenêtres de trois points d'écoute, tous d'entraînement ; le lot test_v1 et les points d'écoute de test sont écartés. Personne n'y a cherché de tir ni de pluie : une fenêtre signalée n'est ni une présence ni une fausse alerte prouvée. Un fond plus calme que les nôtres (plus faible valeur : −51 dB) n'est représenté que par les silences fabriqués.

### Avec un seuil de pluie plus bas

Ces vérifications ont été ajoutées après coup et ne changent pas le verdict écrit d'avance. Elles comptent pourtant dans notre conseil, parce qu'un projet qui règle son seuil de pluie sur ses propres sons peut très bien tomber près de 4. Elles portent sur les mêmes 308 fonds, avec 10 000 tirages avec remise des blocs point × mois. Il y a deux questions différentes.

**Première question : que se passe-t-il si l'on garde le même seuil ?** Voici les fonds signalés « pluie » à 4,1, seuil réglé dans le rapport précédent sur des notes au volume d'origine :

| Même seuil pour tous : 4,1 | Signalés | Nouveaux | Perdus | Écart avec « rien » |
|---|---|---|---|---|
| rien | 89 | | | |
| crête (auteurs) | 102 | 13 | 0 | +4,2 points [+2,0 ; +6,8] |
| crête, 20 dB au plus | 101 | 13 | 1 | +3,9 [+1,5 ; +6,5] |
| valeur efficace | 108 | 19 | 0 | +6,2 [+3,6 ; +8,9] |
| niveau du fond | 89 | 4 | 4 | 0,0 [−2,1 ; +1,9] |

Le niveau du fond ne fait presque pas monter les notes des fonds, alors que les trois autres façons les font monter. Ce n'est pas propre à 4,1 : sur onze seuils communs, de 2 à 7 par pas de 0,5, la hausse est démontrée à un seul seuil pour le niveau du fond (à 2 : +3,6 points [+1,0 ; +6,4]), à sept pour la crête avec ou sans plafond (de 2 à 5) et à dix pour la valeur efficace.

**Deuxième question : que se passe-t-il si l'on refait le seuil pour chaque façon ?** C'est la règle de cette étude, et ce qu'un projet ferait. Ramener le volume déplace aussi les notes des sons qui servent à régler le seuil. Écart avec « rien », en points de fonds signalés « pluie » ; entre parenthèses, le seuil obtenu ; en gras, les hausses démontrées :

| Sons sans pluie laissés passer | rien : signalés | crête | crête, 20 dB au plus | valeur efficace | niveau du fond |
|---|---|---|---|---|---|
| 5 % (l'étude) | 5 (7,7) | −0,6 (7,8) | −0,6 (7,8) | −0,6 (7,8) | −1,0 (7,8) |
| 10 % | 28 (6,1) | +1,0 (6,2) | +1,0 (6,2) | +1,0 (6,4) | 0,0 (6,0) |
| 15 % | 48 (5,4) | +2,6 (5,3) | +2,6 (5,3) | **+7,8** (5,1) | **+5,2** (4,7) |
| 20 % | 78 (4,4) | **+6,2** (4,3) | **+6,2** (4,3) | **+8,8** (4,2) | **+2,3** (4,2) |
| 25 % | 98 (3,9) | **+3,9** (4,0) | **+6,2** (3,8) | **+5,2** (4,0) | **+8,1** (3,5) |
| 5 %, sans ESC-50 | 77 (4,4) | **+6,5** (4,3) | **+6,5** (4,3) | **+9,1** (4,2) | −0,6 (4,5) |
| 10 %, sans ESC-50 | 98 (3,9) | **+3,9** (4,0) | **+6,2** (3,8) | **+5,2** (4,0) | **+8,1** (3,5) |

- **L'avantage du niveau du fond ne tient plus toujours.** Quand 25 % des sons sans pluie passent, il ajoute même plus de fonds que les trois autres (+8,1 points [+5,1 ; +11,4]). La raison est que son seuil descend davantage (3,5 au lieu de 3,9), parce qu'il fait baisser les notes des sons publics sans pluie situées à cet endroit, et pas celles de nos fonds.
- **Aucune façon ne se détache.** Nous avons refait le calcul en écartant chaque jeu de pluie à son tour, avec les cinq mêmes parts, soit 30 réglages. La règle R3 serait enfreinte dans 13 réglages pour la crête, 14 pour la crête plafonnée, 16 pour la valeur efficace et 13 pour le niveau du fond. Ces réglages se ressemblent beaucoup, et certains donnent le même seuil : ce ne sont pas 30 essais indépendants. L'ordre entre les façons change de l'un à l'autre.
- **Pour les tirs, aucune hausse des fonds signalés n'est démontrée**, ni avec un seuil commun de 2 à 7, ni avec les 25 seuils refaits.
- **Avec des seuils très bas, des silences fabriqués sont signalés**, surtout avec la crête sans plafond : jusqu'à 15 sur 60 pour la pluie à un seuil commun de 2, et jusqu'à 19 sur 60 pour les tirs avec un seuil refait vers 1,1. Aucun ne l'est sans rien faire. Le plafond de 20 dB réduit ce risque (2 et 0 dans les mêmes conditions).

## Est-ce que cela aide à passer d'un jeu à l'autre ?

Non, pas visiblement. Écart entre le jeu le plus haut et le plus bas :

| | rien | crête | efficace | fond |
|---|---|---|---|---|
| note médiane des tirs | 7,6 | 7,2 | 7,7 | 8,0 |
| sons sans tir, 95e centile | 3,5 | 3,4 | 4,0 | 4,1 |
| note médiane de la pluie | 3,6 | 3,5 | 3,7 | 3,0 |
| sons sans pluie, 95e centile | 5,4 | 5,6 | 5,6 | 6,0 |

Les tirs d'Albufera restent tous sous le seuil réglé ailleurs, et les sons sans pluie d'ESC-50 en passent encore 67 à 83 %. La distance, le lieu, le type de son et la qualité du micro pèsent plus que le volume. Ramener le volume ne dispense donc pas de **vérifier le seuil à l'écoute sur chaque site**.

## Ce que les règles concluent, et ce que nous conseillons

| | R1 plus stable | R2 tri abîmé | R3 silence dangereux, au seuil de l'étude | Conseillée par les règles pour | R3 pour la pluie, même seuil de 4,1 (ajouté après) | R3 pour la pluie, seuil refait plus bas (ajouté après) |
|---|---|---|---|---|---|---|
| crête, avec ou sans plafond | tirs et pluie | pluie | non | tirs seulement | enfreinte | enfreinte selon le réglage |
| valeur efficace | tirs et pluie | non (de peu pour les tirs) | non | tirs et pluie | enfreinte | enfreinte selon le réglage |
| niveau du fond | tirs et pluie | non | non | tirs et pluie | respectée | enfreinte selon le réglage |

Les règles écrites d'avance retiennent donc deux façons pour le kit, la valeur efficace et le niveau du fond. Ce verdict tient en partie à un seuil de pluie presque hors d'atteinte : à un seuil plus bas, les deux peuvent enfreindre R3. Le niveau du fond garde un avantage étroit, ne presque pas faire monter les notes de nos fonds quand le seuil ne change pas ; cela ne suffit pas pour le choisir. Les règles ne disaient rien du coût ; voici pourquoi nous ne proposons pas de changer maintenant :

1. **Le coût est total.** Les embeddings changent : stocks, têtes, seuils et comparaisons seraient à refaire pour les quatre projets. Rien n'a été mesuré ici pour A. blanci, ni pour une tête entraînée.
2. **Le bénéfice est nul quand le volume ne bouge pas.** Un seul modèle et un seul gain par projet, le conseil déjà donné, évite le même problème sans rien réencoder.
3. **Ce n'est pas le vrai obstacle** : les écarts entre jeux restent.
4. **Aucune des quatre façons ne se détache** : leur ordre change avec le seuil, et chacune peut faire signaler plus de fonds « pluie ».

**Quand y revenir** : si un projet doit mélanger deux appareils ou deux gains (nos Song Meter ont un micro à 6 dB et un à 18 dB) sans pouvoir régler un seuil pour chacun, ou si tous les stocks sont réencodés pour une autre raison. Il faudrait alors essayer les deux façons retenues par les règles et la crête des auteurs sur A. blanci, avec une tête réentraînée, puis refaire le seuil et compter les fonds signalés à ce seuil-là, avant de choisir.

## Ce que l'étude ne dit pas

- Rien sur la régression logistique ni sur une autre tête entraînée : ses sons d'apprentissage seraient à réencoder.
- Rien sur A. blanci ni sur BirdNET.
- Les seuils sont réglés sur 54 à 90 sons sans la cible (30 pour les atèles) : ils sont moins précis que ceux du rapport précédent, et les deux ne se comparent pas.
- La savane n'a que deux séances de tir et trois dates d'orage : même tirées entières, elles disent peu d'une troisième séance.
- Albufera n'a qu'un point d'écoute, le Vietnam trois points pour les sons sans tir et hardRain un seul par jeu pour les sons sans pluie : les intervalles y sont trop étroits.
- Le niveau est mesuré sur toutes les fréquences. Une mesure limitée à une bande (sans les graves du vent, par exemple) n'a pas été essayée.
- Nous ne remplissons pas les zéros d'un fichier court avec la moyenne retirée, ce que le code des auteurs fait ; l'effet de cette différence n'a pas été mesuré.

## Refaire les calculs

Depuis la racine du dépôt, après `scripts/robustesse_enregistreur/` et `scripts/injection_fond_guyane/` : `uv run --no-sync python scripts/volume_avant_perch/vol_encoder.py --lot Gunshot` (puis `Rain`, `Kwata`, `fonds`, `silences`), puis les trois premiers lots avec `--jumelles`, ensuite `vol_analyser.py`. L'encodage a pris 31 minutes en tout (22 puis 9) sur le processeur graphique du portable ; il s'arrête après `--minutes` et reprend où il en était. Les résultats vont dans `rapports/swarm-janvier/volume-avant-perch/`, non versionné.
