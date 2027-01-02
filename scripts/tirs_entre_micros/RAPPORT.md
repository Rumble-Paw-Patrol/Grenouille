# Un tir, plusieurs micros : ne le compter qu'une fois

Écrit le 1er janvier 2027, en autonomie. Sons publics et semaines simulées seulement : rien n'a été mesuré en Guyane. La méthode compte des tirs ; elle ne cherche pas où est le tireur.

## En bref

- **Additionner les détections de tous les micros gonfle le compte.** Dans la simulation de départ (quatre micros en carré de 500 m), on compte 2,1 tirs pour un tir audible ; avec des micros à 100 m, 3,2 ; à 1 km, 1,3.
- **Réunir les sons à moins de 5 secondes ne suffit pas si les horloges ne sont pas à la même heure.** Le compte reste à 1,9.
- **La méthode proposée ramène le compte à 1,04 [1,02 ; 1,06], dans les conditions de départ.** Ce total presque juste cache des erreurs qui se compensent : pour 100 tirs audibles, 13 événements en trop et 9 tirs perdus dans l'événement d'un autre. Il monte à 1,13 ou 1,15 si les échos sont plus tardifs ou plus forts que prévu, à 1,45 si les deux s'ajoutent, et à 1,38 si les horloges sont bien plus fausses que prévu.
- **Ces chiffres valent après une écoute qui retire toutes les fausses détections.** Sans cette écoute, avec seulement 2 fausses détections par micro et par jour, la méthode rend 4 événements pour un tir audible. Elle ne remplace donc pas l'écoute.
- **Sur de vrais tirs de savane, les sons communs s'alignent à 5 ou 8 millisecondes près, trajet du son compris.** Aux deux appareils les plus proches, pour 100 sons communs, 6 restent comptés deux fois et 12 réunions se font à tort ; aux deux plus éloignés, 0 et 3.
- **Après l'écoute, le nombre d'épisodes de tir est plus sûr que le nombre de tirs.** Un épisode réunit les tirs séparés de moins de 10 minutes : même l'addition brute le compte alors juste à 1 % près. Sans écoute, il est faux lui aussi (6,4 fois trop au départ).
- **Décision proposée** : écouter d'abord, puis donner les deux chiffres par semaine, les épisodes en premier, et ne jamais additionner les micros. **La semaine est une unité de calcul interne** : tout ce qui sort du projet se donne par grande zone et par mois, sans position ni date précise ([cadre légal](../../documentation/cadre-legal-des-sons.md)).

![Tirs comptés selon la méthode](figures/comptes.png)

À gauche, la bande est l'intervalle à 95 %, et les événements faits seulement de fausses détections sont retirés. Au milieu et à droite, les deux sens de l'erreur en savane : des sons comptés deux fois, et des sons différents réunis. Chaque point vient de 40 essais, tirés des mêmes 66 sons communs.

## La méthode

1. **Remettre les horloges d'accord.** Deux micros entendent des sons communs : des tirs, mais aussi le tonnerre ou la chute d'un arbre. On cherche le décalage et la dérive qui en font coïncider le plus. Une rafale ne compte que pour un indice. Un réglage que le hasard donnerait plus d'une fois sur cent (loi de Poisson, corrigée du nombre de décalages essayés) est refusé.
2. **Fixer une fenêtre selon la distance.** Le son parcourt 347 m par seconde à 26 °C. La fenêtre vaut deux trajets entre les micros, parce que le réglage contient déjà le trajet des sons qui l'ont donné, plus une marge d'au plus 1 seconde. Pour deux micros à 500 m, cela fait de 3 à 4 secondes. Si les horloges n'ont pas pu être réglées, on ajoute l'erreur de mise à l'heure jugée possible (60 secondes ici) et la dérive accumulée depuis le premier son (60 millionièmes, soit 36 secondes au bout d'une semaine). Ces deux bornes sont des choix : si une horloge est plus fausse que cela, la méthode se trompe (plus bas). Si les horloges sont réglées mais que les sons communs ne couvrent qu'une partie de la semaine, la fenêtre s'élargit aussi : hors de cette partie, l'heure est prolongée avec une dérive mal connue, et on ajoute l'erreur qu'elle peut causer.
3. **Traiter une rafale d'un bloc.** Les tirs d'une même rafale partent du même endroit : l'écart entre deux micros est le même pour tous. On cherche donc un seul écart par rafale, au lieu d'associer chaque son au plus proche.
4. **Écarter les échos.** Un son qui suit un tir de moins de 1,5 seconde et qui est plus faible d'au moins 6 décibels est un écho, sauf si un autre micro donne le même intervalle à 0,05 seconde près : c'est alors un second tir.

## Essai sur de vrais tirs

Le jeu de savane (Wirén et Nordenram 2025, CC BY 4.0) donne 331 extraits de 2 secondes, avec leur seconde de début dans l'enregistrement d'origine. Les extraits qui se recouvrent sont identiques à l'échantillon près, ce qui confirme ces secondes. Un détecteur simple y relève les débuts brusques : tirs, mais aussi bruits de manipulation de l'arme, qu'un appareil à 10 m entend et pas l'autre. **Ce sont donc des sons, pas des tirs validés par une écoute.**

| | 10 et 50 m | 150 et 350 m |
|---|---|---|
| Sons relevés, les deux appareils additionnés | 267 | 99 |
| Sons entendus par les deux | 66 | 32 |
| Événements après regroupement, échos retirés | 156 | 57 |
| Écart entre les horloges | 240,1 s | 124,2 s |
| Dérive entre les horloges | 3 millionièmes | 36 millionièmes |
| Écart des sons communs à la droite ajustée, médiane | 5 ms | 8 ms |

L'écart de 5 ou 8 ms n'est pas l'erreur sur l'heure, que personne ne connaît : il est mesuré sur les sons qui ont servi au réglage, gardés parce qu'ils tombent à moins de 0,1 seconde de la droite. Cette droite contient aussi le trajet du son d'un appareil à l'autre (jusqu'à 0,12 et 0,58 seconde), qu'on ne peut pas séparer de l'horloge. Un contrôle de stabilité : en ne réglant que sur la première ou la seconde moitié des sons, la droite s'écarte de 5 à 41 ms à 10 et 50 m, et de 4 à 497 ms à 150 et 350 m, où il ne reste que quelques sons par moitié.

Une dérive de 36 millionièmes ferait 3 secondes par jour et 22 par semaine. Elle est mesurée sur un quart d'heure seulement, et une partie peut venir d'un déplacement du tireur : c'est un ordre de grandeur.

L'essai cache ensuite l'heure vraie : il fausse une horloge au hasard (60 secondes au plus, 40 millionièmes de dérive) et ne laisse à la méthode que quelques épisodes qui se suivent. Il est répété 40 fois par ligne.

Pour 100 sons communs, méthode complète :

| Épisodes disponibles | 10 et 50 m : horloges réglées | Comptés deux fois | Réunis à tort | 150 et 350 m : horloges réglées | Comptés deux fois | Réunis à tort |
|---|---|---|---|---|---|---|
| 1 | 0 % | 32 | 44 | 0 % | 10 | 14 |
| 2 | 0 % | 29 | 56 | 0 % | 2 | 6 |
| 3 | 38 % | 17 | 35 | 25 % | 1 | 6 |
| 5 | 88 % | 8 | 15 | 60 % | 0 | 3 |
| 10 | 100 % | 6 | 12 | 100 % | 0 | 3 |
| tous (29 et 14) | 100 % | 6 | 12 | 100 % | 0 | 3 |

- **Il faut environ cinq à dix épisodes communs pour régler deux horloges.**
- **Réunir à tort est l'erreur la plus fréquente**, surtout quand les horloges ne sont pas réglées : la fenêtre est alors large, et la méthode réunit deux sons différents pour environ la moitié des sons communs à 10 et 50 m.
- **Témoin** : entre les appareils à 10 et 150 m, qui viennent de deux séances différentes, 200 décalages au hasard n'ont donné aucun réglage accepté (au plus 1,5 % à 95 %, règle de trois).

## Essai sur des semaines simulées

Chaque scénario compte 40 semaines (400 pour le programme de 2 minutes). Au départ : 10 épisodes par semaine, 2 tirs par épisode en moyenne, dont une partie à moins d'une seconde l'un de l'autre ; un tir est entendu une fois sur deux à 500 m (ordre de grandeur de Prince et al. 2019 en forêt du Belize : 23 tirs détectés sur 49 à 500 m, soit 47 %) ; 20 autres sons communs par semaine ; un écho pour un tir sur cinq et par micro, qui arrive 0,15 à 1,2 seconde après le tir et 3 à 20 décibels plus bas (tirage uniforme) ; 2 fausses détections par micro et par jour ; des horloges fausses de 30 secondes au plus, qui dérivent de 20 millionièmes au plus. **Un tir audible est un tir entendu par au moins un micro.** Le tableau donne le nombre de tirs comptés pour un tir audible : 1 est le compte juste. **Les colonnes de 3 à 7 retirent, grâce à la vérité simulée, les événements faits seulement de fausses détections**, comme le ferait une écoute parfaite ; la dernière colonne donne tout ce que la méthode rend, sans écoute.

| Scénario | Tirs audibles | Somme des micros | Fenêtre de 5 s, sans réglage | Méthode [95 %] | En trop | Perdus | Méthode, sans écoute |
|---|---|---|---|---|---|---|---|
| Départ, carré de 500 m | 741 | 2,09 | 1,91 | 1,04 [1,02 ; 1,06] | 0,13 | 0,09 | 3,98 |
| Carré de 100 m | 788 | 3,23 | 2,69 | 1,08 [1,06 ; 1,11] | 0,18 | 0,10 | 3,85 |
| Carré de 1 km | 601 | 1,27 | 1,25 | 1,01 [1,00 ; 1,03] | 0,07 | 0,05 | 4,74 |
| Aucun autre son commun | 638 | 2,00 | 1,85 | 1,04 [1,02 ; 1,06] | 0,14 | 0,10 | 4,63 |
| Aucune fausse détection | 646 | 2,20 | 1,97 | 1,06 [1,05 ; 1,08] | 0,20 | 0,13 | 1,06 |
| 20 fausses détections par micro et par jour | 697 | 1,95 | 1,80 | 1,03 [1,02 ; 1,05] | 0,14 | 0,10 | 33,0 |
| 100 fausses détections par micro et par jour | 585 | 1,99 | 1,82 | 1,06 [1,04 ; 1,08] | 0,15 | 0,09 | 187 |
| Détecteur par fenêtres de 5 s | 542 | 1,68 | 1,42 | 0,96 [0,92 ; 0,99] | 0,08 | 0,13 | 5,03 |

L'intervalle vient d'un tirage avec remise des semaines : il ne dit que le hasard du tirage, pas l'erreur sur les hypothèses. Les deux tableaux suivants changent les hypothèses que la méthode suppose justes.

**Échos.** La méthode les cherche jusqu'à 1,5 seconde après le tir et à partir de 6 décibels de moins. Dans les conditions de départ, tous les échos simulés arrivent avant cette limite : c'est un cas favorable.

| Échos simulés | Tirs audibles | Méthode [95 %] | En trop | Perdus |
|---|---|---|---|---|
| Aucun | 637 | 0,98 [0,97 ; 0,99] | 0,05 | 0,07 |
| Un sur cinq, 0,15 à 1,2 s, 3 à 20 dB (départ) | 741 | 1,04 [1,02 ; 1,06] | 0,13 | 0,09 |
| Un sur deux, mêmes retards et niveaux | 617 | 1,12 [1,09 ; 1,14] | 0,28 | 0,16 |
| Un sur cinq, retard jusqu'à 3 s | 651 | 1,13 [1,11 ; 1,16] | 0,25 | 0,12 |
| Un sur cinq, 1 à 10 dB plus bas | 703 | 1,15 [1,12 ; 1,17] | 0,25 | 0,10 |
| Un sur deux, jusqu'à 3 s, 1 à 10 dB plus bas | 604 | 1,45 [1,40 ; 1,49] | 0,57 | 0,13 |

**Horloges.** La méthode suppose au plus 60 secondes d'écart entre deux micros au départ. Dans les conditions de départ, c'est exactement la borne des horloges simulées ; sur le terrain, personne ne la donne.

| Erreur de chaque horloge, au plus | Écart supposé par la méthode | Paires réglées | Tirs audibles | Méthode [95 %] | En trop | Perdus |
|---|---|---|---|---|---|---|
| 30 s (départ) | 60 s | 100 % | 741 | 1,04 [1,02 ; 1,06] | 0,13 | 0,09 |
| 30 s | 600 s, trop large | 100 % | 651 | 1,04 [1,02 ; 1,06] | 0,13 | 0,09 |
| 2 min | 60 s, trop étroit | 58 % | 686 | 1,19 [1,13 ; 1,25] | 0,31 | 0,12 |
| 5 min | 60 s, trop étroit | 27 % | 666 | 1,38 [1,31 ; 1,45] | 0,50 | 0,12 |
| 5 min | 600 s, borne exacte | 100 % | 606 | 1,04 [1,02 ; 1,07] | 0,16 | 0,11 |
| 30 s, aucun autre son commun | 600 s, trop large | 30 % | 693 | 1,03 [1,01 ; 1,05] | 0,13 | 0,10 |
| 30 s, aucun autre son commun, 5 épisodes par semaine | 600 s, trop large | 8 % | 348 | 1,04 [1,01 ; 1,07] | 0,19 | 0,15 |

- **Mieux vaut supposer les horloges trop fausses que pas assez** : une borne trop courte gonfle le compte, alors qu'une borne de 10 minutes ne change pas le total ici, même sans autre son commun que les tirs. Les erreurs qui se compensent augmentent quand il y a peu de sons communs. Cela vaut pour des tirs rares (5 à 10 épisodes par semaine) : avec des épisodes plus serrés, une fenêtre de 10 minutes en réunirait davantage à tort, ce qui n'a pas été essayé.
- **Une borne large fait accepter des réglages fondés sur trois sons seulement.** Une première version remplaçait alors la dérive par zéro et gardait une fenêtre étroite : avec trois sons communs répartis sur la semaine, environ un tir sur deux tombait hors de la fenêtre (100 tirages). La dérive trouvée est maintenant gardée et la fenêtre s'élargit hors de la période couverte ; un test le vérifie pour trois, quatre et huit sons, même serrés sur un dixième de la semaine.
- **Une paire de micros non réglée, ou réglée sur moins de cinq sons, est un signal à regarder.**
- **Les échos sont la première source d'erreur.** Sans aucun écho, les tirs en trop tombent de 13 à 5 pour 100 ; avec des échos fréquents, tardifs et forts, ils montent à 57. Sans l'étape 4, le compte de départ remonte à 1,29.
- **Hors échos, traiter la rafale d'un bloc change peu le total** quand les horloges sont réglées : une simple fenêtre de 5 secondes donne aussi 1,29. L'étape 3 sert surtout quand elles ne le sont pas : sans autre son commun, la fenêtre simple monte à 1,66, la méthode reste à 1,04.
- **Régler les horloges n'améliore pas le total quand les tirs sont rares.** Sans réglage, avec la fenêtre large, le compte est de 1,02 ; le réglage réduit les erreurs qui se compensent (16 en trop et 14 perdus sans lui, 13 et 9 avec).
- **Prendre le micro qui en entend le plus** ne compte que 61 % des tirs audibles à 500 m.

## Ce que cela change pour le compte par semaine

- **Aucun des deux comptes n'est comparable entre deux sites dont les micros sont écartés différemment.** Additionner les micros compte 3,2 fois les tirs audibles à 100 m et 1,3 fois à 1 km. Le regroupement retire ces doublons, mais pas la différence de couverture : des micros plus écartés laissent passer plus de tirs. Le tableau suivant rapporte les comptes aux tirs réellement tirés, audibles ou non. Comparer deux sites demande donc le même écartement et le même programme, ou une correction de la part audible, que l'on ne connaît pas en Guyane.

| Côté du carré | Part des tirs audibles | Somme des micros, pour un tir tiré | Méthode, pour un tir tiré |
|---|---|---|---|
| 100 m | 91 % | 2,92 | 0,98 |
| 250 m | 86 % | 2,32 | 0,90 |
| 500 m | 85 % | 1,78 | 0,89 |
| 1 km | 71 % | 0,90 | 0,72 |
| 2 km | 34 % | 0,42 | 0,35 |

Dans la simulation, les tirs sont tirés au hasard jusqu'à 500 m autour du carré : la zone s'agrandit donc avec lui, et ces parts ne valent que pour cette règle.

- **Semaine par semaine, l'erreur reste petite mais réelle** : dans la simulation de départ (18,5 tirs audibles par semaine, fausses détections retirées), le compte est exact 40 % des semaines et l'écart le plus grand est de 4 tirs.
- **Le programme d'enregistrement pèse plus que les doublons.** Avec 2 minutes enregistrées toutes les 30 minutes, 6 % des tirs seulement sont audibles et 48 % des semaines n'en montrent aucun (400 semaines simulées, 20 tirs par semaine en moyenne). Les horloges ne se règlent alors presque jamais en une semaine (moins de 1 % des paires), et la méthode passe par la fenêtre large : elle compte 1,02 [0,99 ; 1,05]. Zéro tir entendu ne voudrait donc pas dire zéro tir.
- **Avec Perch**, qui note des fenêtres de 5 secondes, deux tirs dans la même fenêtre n'en font qu'un pour chaque micro. Le chiffre est un nombre de moments de tir ; séparer les tirs demande de retrouver le début exact de chacun.

## Limites

- **La simulation ne vaut que par ses hypothèses.** La part d'échos, leur retard et leur niveau en forêt guyanaise ne sont pas connus, et le tri des échos en dépend : selon les cas essayés, le compte va de 0,98 à 1,45, bien au-delà de l'intervalle [1,02 ; 1,06]. L'écart réel des horloges n'est pas connu non plus. Dans la simulation, les retards d'écho diffèrent toujours d'un micro à l'autre ; un grand relief commun à deux micros proches pourrait donner le même retard, donc un faux second tir.
- **Les épisodes simulés sont bien séparés**, avec au plus 2 minutes entre deux tirs : le bon résultat du compte d'épisodes en profite.
- **L'écart de 10 minutes est la règle proposée pour tous nos comptes d'épisodes.** Les 3,7 tirs par groupe du [plan de suivi](../plan_suivi_tirs/RAPPORT.md) suivent une autre règle, celle d'une étude publiée au Congo (moins de 30 minutes) : ce nombre ne se compare ni à nos épisodes, ni aux 2 tirs par épisode supposés ici.
- **La savane a servi à mettre la méthode au point** : la dérive permise est passée de 40 à 60 millionièmes et la marge d'un bon réglage a été resserrée après lecture des premiers résultats. Ses taux d'erreur sont donc un peu optimistes. De même, le tri des échos a été réécrit après un premier essai de la simulation sur 5 semaines par scénario ; les chiffres donnés ici viennent des 40 semaines recalculées ensuite, avec les mêmes hypothèses.
- **Deux paires d'appareils seulement**, en savane, à 40 et 200 m l'un de l'autre et en ligne avec le tireur : rien sur des micros à plusieurs centaines de mètres en forêt.
- **La dérive est supposée constante** sur la période réglée, et la fenêtre élargie l'est pour toute la semaine, y compris là où les sons communs sont nombreux. Régler semaine par semaine : avec la température, elle peut changer d'un mois à l'autre.
- **La méthode ne trie pas les fausses détections** : elle regroupe ce qu'on lui donne. Tous les comptes de ce rapport, épisodes compris, supposent une écoute qui les a toutes retirées, sauf la colonne « sans écoute » ; une écoute réelle en laisse passer et retire des tirs, ce qui n'est pas simulé.

## Refaire les calculs

Depuis la racine du dépôt, avec `uv run --no-sync python` : `scripts/tirs_entre_micros/savane.py` (2 à 3 minutes), `simuler.py` (environ 20 minutes ; un scénario déjà calculé n'est pas refait, `--seulement` en choisit quelques-uns), puis `figure.py`. Les tableaux vont dans `rapports/swarm-janvier/tirs-entre-micros/`, non versionné. La méthode est dans `regrouper.py` : `caler`, puis `regrouper`.

Prince et al. 2019 est cité d'après `documentation/biblio/notes/coups-de-feu-pluie-kwata/tirs_conservation.md`, sans relecture de l'article ; la note signale que certains taux imprimés ne correspondent pas aux effectifs par distance. Aucune dérive d'horloge publiée par le fabricant des Song Meter n'a été trouvée : les 20 millionièmes sont la valeur courante d'un quartz.
