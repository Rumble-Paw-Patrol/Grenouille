# Combien d'enregistreurs et d'heures pour suivre les tirs de chasse ? Protocole

Écrit le 1er janvier 2027, avant la première simulation. Un changement de règle se note à la fin, avec sa raison. Les valeurs publiées ont été lues avant d'écrire ce protocole : les hypothèses en viennent.

## Les trois questions

1. Quelle est la chance de ne détecter aucun tir alors que l'on chasse ?
2. À quelle précision connaît-on le nombre de tirs par semaine ?
3. Quelle est la plus petite baisse, ou hausse, que l'on verrait quatre fois sur cinq (80 %) entre deux années ?

La grandeur suivie est le **nombre de tirs par semaine audibles d'un enregistreur**, en moyenne sur les points d'écoute d'une zone. Ce n'est ni un nombre de chasseurs, ni un nombre d'animaux tués.

## Les valeurs publiées

| Lieu | Valeur retenue | Comment elle est obtenue | Niveau de lecture |
|---|---|---|---|
| Nord du Congo, 50 enregistreurs, 2017-2021 ([Wrege et al. 2024](https://doi.org/10.1371/journal.pone.0306932)) | environ 0,04 à 0,08 tir par semaine ; 322 tirs (319 ailleurs dans l'article) en 86 groupes de moins de 30 minutes, soit 3,7 tirs par groupe. Précisions ajoutées après relecture : moyenne de deux périodes très différentes, et tirs d'armes automatiques compris (voir les changements, à la fin) | calcul fait ici. Le nombre de jours enregistrés n'est pas donné : il est compris entre 28 786 (jours vérifiés pour les éléphants) et environ 61 000 (50 enregistreurs sans panne pendant 1 229 jours) | page de l'article, par l'outil |
| Belize, réserve de Tapir Mountain, 10 emplacements, mars 2018 à mars 2019 ([Katsis et al. 2022](https://doi.org/10.1016/j.ecolind.2022.109128)) | environ 0,6 tir par semaine : 325 tirs | calcul fait ici, en supposant aucune panne. C'est un plancher : le détecteur de l'enregistreur en rate | notes du 02/12/2026, texte |
| Bioko, Guinée équatoriale, 10 enregistreurs, 2018-2019 ([Branch et al. 2022](https://doi.org/10.3389/fcosc.2022.780162)) | 1,62 tir par semaine en moyenne, de 0,06 à 4,07 selon le point | tableau 1 de l'article : 596 tirs, 64 124 heures. Tirs détectés puis vérifiés à l'oreille, sans correction du rappel, que l'article ne donne pas : c'est donc aussi un plancher (précision ajoutée après relecture) | page de l'article, par l'outil ; totaux recalculés ici |
| Cameroun, parc de Korup, 12 enregistreurs ([Astaras et al. 2020](https://doi.org/10.1017/S0376892920000193)) | 766 tirs pour la saison 2015-2016, soit environ 3,7 par semaine s'ils ont été comptés de novembre à février, comme les patrouilles, et 1,2 sur une année entière ; l'article ne dit pas quelle période ils couvrent ; deux tiers des tirs la nuit, pour les deux saisons précédentes | calcul fait ici, sans compter de panne : la page lue ne donne pas le nombre de jours écoutés | page de l'article, par l'outil, relue le 02/01/2027 |
| Vietnam, parc de Chu Mom Ray, 64 points ([Vu et al. 2024](https://doi.org/10.1016/j.ecolind.2024.112501)) | environ 0,93 tir par jour, soit 6,5 par semaine ; 30 points sur 64 avec un tir ; surtout de 10 h à 14 h, aucun de 22 h à 4 h | téléphones, environ deux jours par point | extrait du résumé, page non ouverte |
| Gabon, 110 points ([Yoh et al. 2024](https://doi.org/10.1016/j.biocon.2024.110726)) | pas de fréquence publiée trouvée. 138 tirs dans la partie test du jeu de sons, 5,8 jours complets par point : au moins 1,5 tir par semaine | calcul fait ici ; plancher seulement | fiches Zenodo et Dryad, par l'outil |
| Costa Rica | **aucune fréquence de tirs trouvée**, en quatre recherches | rien n'est inventé à la place | résultats de recherche |
| Nord du Congo, 2025-2026 ([WCS](https://congo.wcs.org/Newsroom/ID/26415/36156-hours-spent-listening-to-the-forest-without-a-single-gunshot)) | aucun tir en 36 156 heures, 46 enregistreurs | rappel du détecteur non donné | notes du 01/01/2027 |

Portée : 1,2 km à Korup, soit 4,5 km² (tirs d'essai), 1,25 km au plus au Belize ([Dobbins et al. 2020](https://doi.org/10.1111/1365-2664.13750)), 1,5 km en forêt atlantique d'après nos notes ([Martínez Pardo et al. 2022](https://doi.org/10.1016/j.biocon.2022.109600) ; absent du résumé, non vérifié dans l'article), 500 m seulement pour une détection sûre par AudioMoth ([Prince et al. 2019](https://doi.org/10.3390/s19030553)). Lues dans les notes du 02/12/2026.

Détecteur : rappel de 0,84 à moins de 500 m, 0,80 pour la chaîne entière, estimé et non mesuré (Katsis et al. 2022) ; 0,62 en Grèce ([Astaras et al. 2023](https://doi.org/10.3390/ani13040687), vérifié dans le texte : 62,4 % sur 6 816 tirs).

## Les hypothèses

| Hypothèse | Cas central | Autres valeurs essayées | D'où elle vient |
|---|---|---|---|
| Fréquence, tirs par semaine et par enregistreur | quatre cas : 0,08 (très rare), 0,6 (rare), 1,6 (moyenne), 4 (fréquente) | | Congo, Belize, Bioko, point le plus chassé de Bioko et Korup |
| Tirs par sortie de chasse | 3,7 en moyenne, loi géométrique | 1 (loi de Poisson), 8 | Congo, où il s'agit de groupes de tirs à moins de 30 minutes dans une étude du braconnage d'éléphants, pas de sorties de chasse observées ; la forme géométrique est un choix. Voir les changements, à la fin |
| Écart durable entre points | loi gamma, coefficient de variation de 0,7 | 0 ; 1,5 | 0,65 à Bioko |
| Variation propre à chaque point d'une année à l'autre | loi log-normale de moyenne 1, écart-type du logarithme de 0,5 | 0 ; 0,9 | choix. L'estimation tirée de Bioko se calcule dans l'étude ; elle est gonflée, car les deux années n'y couvrent pas les mêmes mois |
| Variation commune à tous les points, d'une semaine à l'autre (lune, pluie, fêtes) | 0 | coefficient de variation de 0,3 ; 0,6 | aucune source chiffrée |
| Rappel | 0,8, tir par tir | 0,5 ; 1 ; 0,8 mais par sortie entière | Katsis, Grèce |
| Fausses alarmes | 0 : chaque alerte est réécoutée | 0,1 ; 1 ; 10 par jour d'écoute, sans réécoute | choix |
| Part des tirs faits la nuit | 2/3 | 1/2 ; 1/10 | Korup ; Bioko, où la différence n'est pas démontrée ; Vietnam |
| Portée | celle des études, environ 1,2 km | 500 m : la fréquence est multipliée par (0,5/1,2)², soit 0,17 | Prince |

Les tirs d'une même sortie tombent au hasard dans une fenêtre de 30 minutes. Une minute enregistrée sur dix garde donc chaque tir avec une chance de 1 sur 10. Les points d'écoute sont assez éloignés pour ne pas entendre les mêmes tirs (2,4 km). Une semaine veut dire sept jours d'enregistrement réussi.

## Ce qui est simulé

Façons d'enregistrer : en continu ; une minute sur dix, jour et nuit ; la nuit seulement (12 h) ; le jour seulement (12 h). Nombre de points : 3, 4, 6, 8, 12, 16, 24, 32. Durée par an : 2, 4, 8, 13, 26, 52 semaines. L'année suivante, les mêmes points sont réécoutés aux mêmes dates.

## Les calculs

- **Chance de tout manquer** : formule exacte pour le modèle ci-dessus, contrôlée par la simulation.
- **Intervalle** : moyenne des points, intervalle de Student à 95 % entre points, corrigé du rappel et de la part du temps enregistrée, supposés connus. On rend sa largeur médiane, et la part des simulations où il contient la vraie valeur : il n'est honnête que si elle est proche de 95 %.
- **Changement** : test de Student sur les différences, point par point, des racines carrées des nombres de tirs, bilatéral à 5 %. La racine carrée rend la dispersion des comptages presque indépendante de leur moyenne et accepte les zéros. La puissance ne compte que les résultats dans le bon sens. Le taux de faux changements est mesuré sans changement : il doit rester près de 5 %.
- **Plus petit changement visible** : baisses de 10 à 95 %, hausses de 1,25 à 10 fois ; le seuil de 80 % est lu par interpolation. S'il n'est jamais atteint, on écrit « rien ».
- 4 000 simulations par cas : une puissance de 80 % est connue à 1,2 point près (à 95 %).
- Contrôle sur des données réelles : le même test sur les dix points de Bioko, 2018 contre 2019.

## Ce qui est attendu

Une minute sur dix devrait coûter cher pour les tirs rares ; les tirs groupés devraient élargir les intervalles ; au-delà de quelques mois, ajouter des points devrait servir plus qu'ajouter des semaines.

## Limites connues d'avance

Aucune valeur ne vient de Guyane. Les études n'ont pas les mêmes appareils, portées ni façons de compter. Les pièges, les chiens et les armes silencieuses ne s'entendent pas. Une fréquence de tirs n'est pas une preuve d'illégalité.

## Changements après l'écriture du protocole

- 1er janvier 2027, avant le calcul complet mais après un essai sur le cas central : la grille entière des points et des durées ne couvre que l'enregistrement en continu et une minute sur dix. La nuit seule et le jour seul sont comparés pour 12 points et 13 semaines. Raison : le temps de calcul.
- 1er janvier 2027 : une comparaison à effort égal (104 enregistreurs-semaines par an) a été ajoutée, pour répondre à la dernière attente ci-dessus.
- 1er janvier 2027, après une relecture critique, donc **une fois les premiers résultats connus** :
  - **Tirs par sortie.** La table publiée des 86 groupes du Congo (licence CC0, déjà dans les données du projet) montre que la moyenne de 3,7 ne décrit aucun groupe habituel : 65 groupes n'ont qu'un tir, et 10 groupes de 6 à 56 tirs réunissent 230 des 319 tirs. L'article précise que ses tirs comprennent des rafales d'armes automatiques, et que les tirs isolés pourraient être de la chasse pour la viande. Sans ces 10 groupes, la moyenne est de 1,2. Le cas central reste à 3,7, pour ne pas changer la règle après coup ; deux cas sont ajoutés : 1,2 tir par sortie, et les 86 groupes tels quels, tirés avec remise.
  - **Fréquence au Congo.** 313 des 319 tirs de la table tombent dans les deux premières années de l'étude (98 % dans l'article) : environ 0,06 à 0,13 tir par semaine pendant ces deux années, puis moins de 0,01. Le niveau « très rare » (0,08) est proche du début, pas de la fin.
  - **Fréquence à Bioko.** Un cas à 2,0 tirs par semaine est ajouté : c'est ce que vaudrait 1,62 si le détecteur de l'étude avait aussi un rappel de 0,8.
  - **Chance de tout manquer.** Elle est maintenant donnée pour chaque hypothèse, et la formule tient compte de la variation commune à tous les points.
  - **Variation commune.** Les plans conseillés et la comparaison à effort égal sont aussi simulés avec une variation commune de 0,3 et 0,6. La rotation (trois groupes de 8 points écoutés à des dates différentes) est simulée. Comme le test annonce alors trop de faux changements, une « baisse visible corrigée » est ajoutée : celle que verrait le même test avec une limite plus sévère, qui ramène les faux changements à 5 %. Cette limite se calcule dans la simulation ; sur le terrain, on ne la connaîtrait pas.
- 2 janvier 2027, après les résultats, pour mettre les rapports d'accord : deux tableaux s'ajoutent, sans changer un seul calcul déjà fait. `portee` refait les plans du rapport, et de plus grands (48, 64 et 96 points), à 500 m, 735 m et 1,2 km ; le texte d'origine ne comptait la portée de 500 m que comme une variante, le rapport la présente maintenant à égalité avec 1,2 km. `rappels` descend de 80 % à 1 %, parce que l'étude d'injection dans notre fond sonore a mesuré des rappels très bas. Le temps d'écoute est aussi donné à 62 secondes par alerte, et les piles et les cartes sont comptées.
- 2 janvier 2027, tous les résultats étant connus : l'article sur Korup est relu. Il donne la période de novembre à février pour les patrouilles, pas pour les tirs : la fréquence reste donc 3,7 ou 1,2 tirs par semaine. Le tableau `korup` est ajouté pour 3,7, comme un cas sous cette hypothèse. Les niveaux simulés (0,08, 0,6, 1,6 et 4,0) et le cas moyen ne changent pas.
