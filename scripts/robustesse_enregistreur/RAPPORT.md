# Quand l'enregistreur change, de combien changent les notes ?

1er janvier 2027. Règles fixées dans `PROTOCOLE.md` ; les ajouts faits après une relecture y sont datés. Sons de jeux publics, aucun de nos sites : ces chiffres disent ce qui dérègle un modèle, pas combien de tirs ou de kwatas il trouvera en Guyane.

## En bref

- **Le tri résiste souvent mieux que le seuil.** Un enregistreur différent change souvent peu l'ordre des sons (la précision moyenne, AP), mais il déplace toutes les notes. Un seuil réglé sur un autre appareil laisse alors passer moins de vrais sons. Exemple : baisser le volume de 12 dB ne change pas l'AP des tirs de façon démontrée (−0,003), mais 11 des 57 tirs signalés (19 %) repassent sous le seuil de Perch. Un seuil refait pour chaque appareil corrige une baisse de volume de 12 dB. Pour les tirs, il ne corrige pas le bruit d'un AudioMoth, un coupe-bas de 1 kHz ni une forte saturation ; pour la pluie, il corrige les deux premiers, mais pas la forte saturation ni la perte des aigus. Ce contrôle a été fait après coup, sur 120 tirs et 90 pluies, sans intervalle.
- **La pluie craint surtout la perte des aigus et le bruit.** Un passage à 8 kHz, des aigus coupés à 2 kHz ou un bruit égal au fond font perdre 71 à 75 % de la pluie signalée par la sortie de Perch ; un passage à 16 kHz, 41 %. Une régression logistique apprise sur d'autres jeux en perd nettement moins : 36 à 57 %, et 13 % à 16 kHz.
- **Les tirs craignent surtout la perte des graves, le bruit et la baisse du volume** : couper sous 1 kHz perd 49 % des tirs signalés, 20 dB de moins 30 %, le bruit attendu d'un AudioMoth 28 %. **La forte saturation ajoute des fausses alertes** : de 3 à 17 sons sans tir signalés, sur 120.
- **Atèles : aucun changement d'AP démontré**, mais 43 sons positifs, dont 24 signalés. Cela ne prouve pas que le modèle est robuste.
- **Un écart entre deux jeux peut venir de l'appareil.** En moyenne des jeux, aucune altération n'atteint l'écart observé avec la sortie de Perch. Mais dans un jeu donné, plusieurs l'atteignent ou le dépassent : si un seul des deux jeux les a subies, elles suffisent à créer un écart aussi grand.
- **Ces pertes dépendent du modèle.** Sauf mention contraire, les chiffres sont ceux de la sortie de Perch sans entraînement. La logistique perd moins de sons signalés dans six altérations pour la pluie et deux pour les tirs, mais son AP ne résiste pas mieux.
- **Perdre moins de sons ne veut pas dire mieux trier.** Sur les sons d'origine, la logistique trie nettement moins bien les tirs que la sortie de Perch (AP de 0,86 contre 0,95). Pour la pluie, elle trie au moins aussi bien (0,95 contre 0,91, écart non démontré).
- **Conseil** : un seul modèle d'enregistreur et un seul gain par projet, au moins 32 kHz, pas de coupe-bas au-dessus de 220 Hz, fichiers sans perte, et un seuil vérifié à l'écoute pour chaque appareil.

## Méthode

Chaque son est comparé à lui-même après altération. Une fenêtre de 5 s par fichier, encodée par Perch 2.0, notée de deux façons : la sortie de Perch sans entraînement, et une régression logistique apprise sur les autres publications (jeu tenu à l'écart).

| | Jeux | Sons avec la cible | dont signalés à l'origine (Perch) | Sons sans | dont signalés à l'origine |
|---|---|---|---|---|---|
| coups de feu | 4 | 120 | 57 (48 %) | 120 | 3 (2 %) |
| pluie | 5 | 90 | 69 (77 %) | 90 | 18 (20 %) |
| atèles | 2 | 43 | 24 (56 %) | 60 | 12 (20 %) |

Les positifs sont comptés dans la dernière version de chaque étiquette, intervalle encore valable, douteux exclus. « Signalé » : au-dessus du seuil, qui laisse passer 5 % des fenêtres négatives des autres publications. Intervalles à 95 % : 10 000 tirages avec remise des points d'écoute. Le jeu savane ne compte que pour cinq points, deux séances de tir et trois dates d'orage, tirés entiers ; il n'a donc pas d'intervalle à lui seul. Correction de Holm sur les 20 ou 21 altérations d'une cible. Les classes sont équilibrées exprès : un tri au hasard aurait une AP d'environ 0,5, et ces AP ne se comparent pas à celles des autres rapports.

Contrôle : les 463 sons d'origine hors Vietnam (dont les tirs sont recoupés) redonnent les embeddings du stock (cosinus de 1,00000).

![Changement d'AP et sons perdus](figures/alterations.png)

Le trait est l'intervalle à 95 %. En haut, chaque note est comparée à elle-même avant altération : cela ne dit pas laquelle des deux trie le mieux. En bas, la part des sons avec la cible, signalés à l'origine, qui ne le sont plus. « Retour de 16 kHz » pour les tirs ne repose que sur Albufera, où aucun tir ne dépasse le seuil.

## Les résultats, sortie de Perch 2.0

« Perdus » : parmi les sons avec la cible signalés à l'origine, jeux réunis, part qui repasse sous le seuil, et son intervalle. Cette part ne compte pas les sons qui passent au-dessus du seuil : pour les tirs, 20 dB de saturation en font perdre 6 et gagner 10. Un astérisque marque les changements d'AP démontrés (p corrigée < 0,05).

| Altération | Tirs : AP | perdus | Pluie : AP | perdus | Atèles : AP | perdus |
|---|---|---|---|---|---|---|
| niveau −12 dB | 0,00 | 19 % [4 ; 34] | −0,01 | 14 % [6 ; 24] | 0,00 | 8 % [0 ; 21] |
| niveau −20 dB | −0,03 | 30 % [12 ; 47] | −0,03 | 22 % [13 ; 31] | 0,00 | 8 % [0 ; 21] |
| niveau +12 dB, coupé à la pleine échelle | −0,01 | 0 % [0 ; 0] | +0,02 | 7 % [2 ; 14] | +0,01 | 0 % [0 ; 0] |
| saturation 6 dB (volume remonté) | −0,01 | 2 % [0 ; 6] | −0,01 | 3 % [0 ; 7] | +0,01 | 0 % [0 ; 0] |
| saturation 20 dB (volume remonté) | −0,12 * | 11 % [4 ; 18] | −0,06 | 29 % [19 ; 39] | +0,03 | 12 % [0 ; 32] |
| écrêtage 6 dB (volume non remonté) | −0,01 | 4 % [0 ; 9] | −0,01 | 1 % [0 ; 5] | +0,01 | 0 % [0 ; 0] |
| écrêtage 20 dB (volume non remonté) | −0,10 * | 12 % [5 ; 20] | −0,09 * | 41 % [30 ; 51] | +0,03 | 8 % [0 ; 20] |
| témoin : retour de 32 kHz | 0,00 | 0 % [0 ; 0] | +0,01 | 0 % [0 ; 0] | −0,01 | 0 % [0 ; 0] |
| retour de 24 kHz | sans objet |  | +0,01 | 16 % [7 ; 26] | +0,01 (un jeu) | 11 % [0 ; 29] |
| retour de 16 kHz | −0,02 (un jeu) | aucun signalé | +0,01 | 41 % [32 ; 49] | +0,02 | 8 % [0 ; 20] |
| retour de 8 kHz | −0,02 | 7 % [0 ; 15] | −0,12 * | 75 % [68 ; 82] | 0,00 | 29 % [10 ; 45] |
| aigus coupés à 2 kHz | −0,03 * | 9 % [4 ; 15] | −0,11 * | 71 % [63 ; 80] | −0,03 | 33 % [16 ; 55] |
| graves coupés à 220 Hz | −0,01 | 4 % [0 ; 9] | −0,03 | 9 % [3 ; 15] | 0,00 | 8 % [0 ; 21] |
| graves coupés à 1 kHz | −0,06 * | 49 % [35 ; 62] | −0,02 | 32 % [22 ; 43] | −0,01 | 8 % [0 ; 24] |
| MP3 | 0,00 | 5 % [0 ; 12] | −0,01 | 19 % [10 ; 29] | −0,01 | 8 % [0 ; 20] |
| Vorbis | −0,01 | 4 % [0 ; 9] | 0,00 | 9 % [3 ; 15] | 0,00 | 0 % [0 ; 0] |
| bruit d'un Mini 2 | −0,02 | 18 % [2 ; 33] | +0,01 | 13 % [6 ; 21] | 0,00 | 0 % [0 ; 0] |
| bruit d'un AudioMoth | −0,09 * | 28 % [10 ; 45] | −0,01 | 26 % [17 ; 35] | +0,01 | 4 % [0 ; 13] |
| bruit égal au fond | −0,07 * | 28 % [18 ; 38] | −0,14 * | 74 % [67 ; 80] | +0,01 | 17 % [0 ; 33] |
| décalage 0,5 s | −0,04 | 5 % [0 ; 12] | 0,00 | 4 % [0 ; 10] | −0,01 | 0 % [0 ; 0] |
| décalage 1,25 s | −0,02 | 4 % [0 ; 9] | +0,01 | 3 % [0 ; 7] | 0,00 | 0 % [0 ; 0] |

Un intervalle [0 ; 0] veut seulement dire qu'aucun son n'a été perdu. Avec 24 atèles signalés, la vraie part peut encore monter à 12 % environ, avec 57 tirs à 5 % (règle de trois).

- **Perch n'est pas indifférent au volume.** À −20 dB, la note médiane des tirs baisse de 1,0 point et celle des négatifs de 0,4 (moyennes des jeux).
- **Quelle cible est la plus fragile ? Cela dépend de l'altération.** La pluie perd bien plus que les tirs quand les aigus manquent ou quand le bruit vaut le fond. Les tirs perdent davantage sous un coupe-bas à 1 kHz (49 % contre 32 %), mais les intervalles se touchent. Pour le volume et le bruit d'AudioMoth, l'écart entre les deux n'est pas démontré.
- **Le témoin n'est pas tout à fait neutre pour la pluie.** Un aller-retour par 32 kHz fait monter sa note médiane de 0,07 à 0,35 selon le jeu, ne perd aucun son et en gagne 5. Contre ce témoin, les pertes de la pluie sont de 22 % à 24 kHz, 43 % à 16 kHz et 77 % à 8 kHz, un peu plus que dans le tableau. Ce témoin n'est pas sans perte : pour un fichier à 44,1 ou 48 kHz, comme toute la pluie, le filtre qui ramène à 32 kHz passe trois fois au lieu d'une et affaiblit le haut de ce que Perch reçoit (rien jusqu'à 13 kHz, −1 dB vers 14 kHz, −6 dB juste sous 16 kHz, mesuré sur du bruit blanc). La hausse de la note peut venir de là ; nous ne l'avons pas vérifié. Pour les tirs et les atèles, le témoin ne change presque rien.
- **Saturation.** Un enregistreur saturé donne un son déformé et fort. Quand le volume est remonté, 20 dB de saturation font monter la note des tirs (+0,6), mais encore plus celle des sons sans tir (+1,6) : l'AP perd 0,12. Pour la pluie, la baisse d'AP (−0,06) n'est pas démontrée après correction, mais 29 % des sons signalés sont perdus. Les lignes « écrêtage » ajoutent une baisse de volume : elles ne décrivent pas une vraie saturation.
- **Bruit égal au fond** : 3 des 18 sons sans pluie d'ESC-50 sont muets plus de la moitié du temps. Leur fond est nul, ils ne reçoivent donc aucun bruit et gardent une note haute. Sans eux, l'AP d'ESC-50 baisse de 0,16 au lieu de 0,22 : l'effet moyen du tableau est un peu exagéré.
- **Décisions renversées** (sons avec et sans la cible, moyenne des classes et des jeux) : au plus 34 % pour la pluie (8 kHz), 16 % pour les atèles (aigus coupés à 2 kHz, retour de 8 kHz), 13 % pour les tirs (graves coupés à 1 kHz, saturation de 20 dB).
- **Logistique apprise ailleurs** : voir la partie suivante.
- **Compression** : aux réglages par défaut, le MP3 et le Vorbis divisent le débit par 9 à 10 à 44,1 et 48 kHz (mesuré sur du bruit blanc), et moins aux fréquences plus basses (7 et 4 à 8 kHz).

## La logistique perd moins de sons ; la qualité de son tri dépend de la cible

La régression logistique signale à l'origine 70 tirs, 76 pluies et 19 atèles, contre 57, 69 et 24 pour la sortie de Perch. Le tableau donne les altérations où les pertes des deux diffèrent nettement : l'intervalle à 95 % de la différence, calculé sur les mêmes tirages avec remise, exclut zéro.

| Altération | Cible | Perdus, sortie de Perch | Perdus, logistique | Différence, en points |
|---|---|---|---|---|
| retour de 8 kHz | pluie | 75 % | 36 % | −40 [−51 ; −29] |
| bruit égal au fond | pluie | 74 % | 46 % | −28 [−40 ; −16] |
| retour de 16 kHz | pluie | 41 % | 13 % | −27 [−38 ; −17] |
| graves coupés à 1 kHz | pluie | 32 % | 7 % | −25 [−37 ; −15] |
| retour de 24 kHz | pluie | 16 % | 0 % | −16 [−26 ; −7] |
| aigus coupés à 2 kHz | pluie | 71 % | 57 % | −14 [−28 ; −1] |
| graves coupés à 1 kHz | tirs | 49 % | 33 % | −16 [−31 ; −0,4] |
| bruit d'un AudioMoth | tirs | 28 % | 14 % | −14 [−24 ; −3] |

- **Aucune altération ne montre nettement l'inverse**, pour aucune cible. Pour les atèles, aucune différence nette, mais 19 et 24 sons signalés ne permettent pas d'en voir une.
- **Le choix des sons n'explique pas ces écarts** : sur les seuls sons signalés par les deux (52 tirs, 66 pluies), les huit restent nets.
- **Ce n'est pas un test.** Ces intervalles ne sont pas corrigés pour les 20 ou 21 altérations regardées par cible ; ceux qui frôlent zéro (aigus coupés, graves coupés pour les tirs) sont fragiles. Pour les tirs, la logistique signale aussi plus de sons sans tir à l'origine (18 sur 120, contre 3) ; pour la pluie, moins (8 sur 90, contre 18).

**Laquelle trie le mieux ?** L'AP des deux notes, en moyenne des jeux, sur les mêmes sons et les mêmes tirages :

| Cible | Sons | AP, sortie de Perch | AP, logistique | Différence |
|---|---|---|---|---|
| tirs | d'origine | 0,946 | 0,859 | −0,087 [−0,126 ; −0,044] |
| tirs | graves coupés à 1 kHz | 0,889 | 0,772 | −0,117 [−0,166 ; −0,056] |
| tirs | bruit d'un AudioMoth | 0,859 | 0,794 | −0,065 [−0,120 ; −0,004] |
| pluie | d'origine | 0,912 | 0,952 | +0,041 [−0,005 ; +0,083] |
| pluie | retour de 8 kHz | 0,794 | 0,888 | +0,094 [+0,025 ; +0,155] |
| pluie | aigus coupés à 2 kHz | 0,803 | 0,880 | +0,076 [+0,009 ; +0,152] |
| pluie | retour de 16 kHz | 0,921 | 0,910 | −0,011 [−0,054 ; +0,047] |
| atèles | d'origine | 0,808 | 0,760 | −0,047 [−0,154 ; +0,070] |

- **Tirs : la logistique trie nettement moins bien**, sur les sons d'origine comme sous 18 des 20 altérations (les deux autres sont la saturation et l'écrêtage de 20 dB). L'écart vient surtout d'Albufera (0,65 contre 0,87). Elle perd donc moins de tirs signalés sous deux altérations, mais elle les sépare moins bien des autres sons : ce n'est pas une raison de la préférer.
- **Pluie : elle trie au moins aussi bien.** Son AP est plus haute à l'origine et sous 18 des 21 altérations. L'écart n'est net que pour quatre : retour de 8 kHz, aigus coupés à 2 kHz, graves coupés à 220 Hz (+0,068) et écrêtage de 6 dB (+0,043, qui frôle zéro). Il ne vient que de trois jeux : sur les deux hardRain, les deux notes trient déjà sans erreur.
- **Atèles : on ne peut pas trancher** avec 43 sons positifs. L'AP de la logistique est plus basse partout, mais nettement dans un seul cas (retour de 8 kHz, −0,130).
- **L'AP de la logistique ne résiste pas mieux aux altérations.** C'est une autre question : on compare ici la baisse de chaque note depuis son propre point de départ. Sur 62 comparaisons, trois intervalles seulement excluent zéro, à peu près ce que donnerait le hasard, et pas tous dans le même sens : pour elle avec 20 dB de saturation (tirs) et avec le témoin (atèles), contre elle à +12 dB (pluie). Pour la pluie, elle semble baisser plus à 16 kHz (−0,04, contre +0,01 pour la sortie de Perch) et moins à 8 kHz (−0,06 contre −0,12), sans que ce soit net.
- Comme pour les sons perdus, cette comparaison a été décidée après coup, sans correction pour le nombre d'altérations.

## Est-ce que cela explique l'écart entre les jeux ?

Étendue : écart entre le jeu le plus haut et le plus bas, sur les sons d'origine. Un écart entre deux jeux peut venir d'une altération qu'un seul a subie ; on regarde donc l'effet dans chaque jeu, et pas seulement la moyenne. Le tableau donne, pour la sortie de Perch, ce qui atteint l'étendue dans un jeu au moins.

| | Étendue | Plus fort effet moyen des jeux | Altérations qui atteignent l'étendue dans un jeu au moins |
|---|---|---|---|
| tirs, AP | 0,13 | 95 % (saturation 20 dB) | saturation 20 dB (Albufera 251 %, Belize 105 %), écrêtage 20 dB (Albufera 211 %), graves coupés à 1 kHz (Albufera 111 %), bruit d'AudioMoth (Vietnam 106 %), bruit égal au fond (Belize 105 %) |
| tirs, note médiane des tirs | 7,6 | 28 % | aucune (au plus 43 %, graves coupés à 1 kHz, Belize) |
| tirs, 95e centile des négatifs | 3,5 | 56 % | aucune (au plus 82 %, saturation 20 dB, Albufera) |
| pluie, AP | 0,23 | 58 % (bruit égal au fond) | retour de 8 kHz (ESC-50 140 %), bruit égal au fond (EDANSA 127 %) |
| pluie, note médiane de la pluie | 3,6 | 77 % (bruit égal au fond) | retour de 8 kHz et aigus coupés à 2 kHz (hardRain Brésil 122 et 118 %, Java 103 et 114 %), bruit égal au fond (beambient 109 %), bruit d'AudioMoth (beambient 104 %) |
| pluie, 95e centile des négatifs | 5,4 | 21 % | aucune (au plus 53 %, bruit d'AudioMoth, beambient) |
| atèles, AP | 0,06 | 56 % | aucune (au plus 92 %, aigus coupés à 2 kHz, iNaturalist) |
| atèles, les deux notes | 1,4 | 86 % (aigus coupés à 2 kHz) | aigus coupés à 2 kHz et retour de 8 kHz (Tierstimmenarchiv, 103 à 117 %) |

- **Ce qui est solide et ce qui ne l'est pas.** Retenir le plus fort de plusieurs jeux choisit en partie le hasard. L'intervalle entier ne dépasse l'étendue que pour l'écrêtage et la saturation de 20 dB sur Albufera et, pour la note de la pluie, pour le retour de 8 kHz et les aigus coupés sur hardRain Brésil. Ailleurs, la taille de l'écart est atteinte, sans plus. L'étendue elle-même est incertaine.
- **Ce qui va dans le bon sens.** Subis par le seul jeu le plus haut, le bruit d'AudioMoth ramène l'AP des tirs du Vietnam au niveau du jeu le plus bas, et le retour de 8 kHz ou les aigus coupés à 2 kHz ramènent les deux notes des atèles de Tierstimmenarchiv à celles d'iNaturalist.
- **Ce que l'appareil n'explique pas, seul.** Aucune altération n'approche l'écart de note entre les tirs d'Albufera, dont aucun ne dépasse le seuil, et ceux de la savane. La distance, l'arme, le lieu ou la façon de découper les sons sont d'autres pistes, non départagées ici.
- **Avec la logistique**, l'étendue de l'AP de la pluie est plus petite (0,12) et six altérations l'atteignent dans un jeu au moins, jusqu'à 316 % (bruit égal au fond, EDANSA). Ses notes de pluie sont déplacées d'autant que l'étendue (101 %) par les bruits d'AudioMoth et égal au fond sur beambient. Pour les atèles (étendue de 0,08), le retour de 8 kHz et le bruit égal au fond l'atteignent. Pour les tirs, rien n'y arrive (étendue de 0,33).
- Une altération qui imite un écart n'en est pas forcément la cause, et plusieurs peuvent s'ajouter. On ne connaît pas l'appareil de chaque jeu.

## Quel réglage pour nos sites

1. **Un seul modèle et un seul gain par projet.** Nos Song Meter ont deux micros, à 6 et 18 dB : toujours lire le même. Douze décibels de moins font passer sous le seuil 19 % des tirs et 14 % de la pluie signalés.
2. **Au moins 32 kHz.** Perch 2.0 reçoit du 32 kHz : au-dessus, il ne gagne rien, en dessous sa sortie perd de la pluie (16 % à 24 kHz, 41 % à 16 kHz). Avec la logistique, la raison est plus faible : rien de perdu à 24 kHz, 13 % à 16 kHz [6 ; 21], et une AP qui y passe de 0,95 à 0,91. Le conseil reste le même, car on ne sait pas encore quel modèle servira et des aigus non enregistrés ne se retrouvent pas. Les 48 kHz actuels conviennent et servent aussi à BirdNET. Garder la même fréquence partout : passer de 48 à 24, 16 ou 8 kHz déplace les notes. L'effet d'un enregistreur réglé directement à 32 kHz n'a pas été mesuré.
3. **Pas de coupe-bas au-dessus de 220 Hz.** À 1 kHz, la sortie de Perch perd 49 % des tirs et 32 % de la pluie signalés ; la logistique perd 33 % des tirs, mais seulement 7 % de la pluie. Avec elle, ce conseil tient donc surtout pour les tirs. Entre 220 Hz et 1 kHz, rien n'a été mesuré.
4. **Un gain qui évite la forte saturation.** Une saturation de 6 dB ne se voit presque pas ; 20 dB multiplient les fausses alertes de tir et font perdre de la pluie. Ces mesures ne départagent pas 6 et 18 dB de gain : +12 dB font signaler 4 tirs de plus sur 120, et 5 négatifs de plus sur 120.
5. **Pour les tirs lointains, un appareil peu bruyant**, donc plutôt un Song Meter Mini 2 (18 % des tirs signalés perdus, 7 % avec la logistique) qu'un AudioMoth (28 % et 14 %). Le bruit de l'AudioMoth vient ici d'une fiche de micro, pas d'une mesure de l'appareil : à vérifier avant un achat.
6. **WAV ou FLAC, pas de MP3**, au moins pour la pluie (19 % de perdus, 9 % avec la logistique).
7. **Si deux appareils doivent cohabiter**, les poser côte à côte quelques jours et régler un seuil pour chacun. Ramener tous les sons au même volume avant Perch ne suffit pas à s'en passer : voir [l'essai fait ensuite](../volume_avant_perch/RAPPORT.md).

## Ce que l'étude ne dit pas

- Rien sur le vent, une membrane mouillée ou un boîtier : ils ne se simulent pas ainsi.
- Les sons ont déjà subi un premier enregistreur. Le Belize est à 8 kHz, la savane et le Vietnam à 16 : l'effet d'une fréquence basse sur les tirs n'est mesuré que sur trois jeux à 8 kHz et un seul à 16.
- Les bruits d'appareil sont au niveau attendu pour 18 dB de gain ; le volume des fichiers publics n'étant pas calibré, leur poids relatif change d'un jeu à l'autre.
- La savane n'a que deux séances de tir et trois dates d'orage, et elle fournit 27 des 57 tirs signalés. Les premiers intervalles y tiraient 12 points ; refaits le 2 janvier par séance, ils s'élargissent un peu (19 % [4 ; 34] à −12 dB au lieu de [7 ; 34]) et les six baisses d'AP des tirs restent démontrées. Deux séances disent pourtant peu d'une troisième.
- Albufera n'a qu'un point d'écoute, le Vietnam trois points de négatifs, les deux jeux de hardRain un seul pour les négatifs : les tirages s'y font par fichier, et les intervalles sont trop étroits.
- Les sons perdus réunissent tous les jeux : ceux où beaucoup de sons sont signalés pèsent plus. Albufera n'y compte pas.
- Perch a appris sur les sources d'ESC-50 et des deux jeux d'atèles. Ses notes d'origine y sont sans doute trop bonnes.

## Refaire les calculs

Depuis la racine du dépôt, avec `uv run --no-sync python` : `scripts/robustesse_enregistreur/rob_encoder.py --projet Gunshot` (puis `Rain`, `Kwata`), `rob_analyser.py noter --projet …` pour chacun, puis `rob_analyser.py comparer`. L'encodage complet demande environ 15, 21 et 16 minutes sur une machine chargée ; il reprend où il s'est arrêté, et une altération nouvelle s'ajoute aux sons déjà faits. Il faut d'abord les tables de `scripts/banc_projets/` et les seuils de `scripts/seuils_projets/`. Les résultats vont dans `rapports/swarm-janvier/robustesse-enregistreur/`, non versionné : `pertes.csv` pour les sons perdus, `pertes_ecart.csv` et `ap_ecart.csv` pour la logistique contre la sortie de Perch (sons perdus, puis AP), `etendues_jeu.csv` pour l'effet dans chaque jeu.

Références : Turgeon et al. 2017 (dégradation des micros) est dans `documentation/biblio/biblio.md` ; les sources des bruits d'appareil sont dans `PROTOCOLE.md`.
