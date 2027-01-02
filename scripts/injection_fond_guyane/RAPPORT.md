# Retrouver un tir ou un cri d'atèle dans le fond sonore de nos sites

Écrit le 1er janvier 2027, en autonomie. Règles fixées avant les mesures : [PROTOCOLE.md](PROTOCOLE.md), où les écarts sont notés à la fin. Intervalles des tirs refaits le 2 janvier, avec deux séances de tir en savane au lieu de six : aucun niveau mesuré et aucune conclusion ne changent.

## En bref

- **Un tir doit dépasser nettement le fond pour être retrouvé.** Avec la sortie « coup de feu » de Perch 2.0 et un seuil qui laisse une fausse alarme par heure, la moitié des tirs est retrouvée à partir de **25 dB** au-dessus du fond [21 ; 29]. À 10 dB, on n'en retrouve que 1 %.
- **Accepter dix fausses alarmes par heure fait gagner environ 9 dB** : la moitié des tirs est alors retrouvée dès 16 dB [13 ; 19].
- **Aucun coût de la tombée de la nuit n'a été démontré pour les tirs.** À 19 h, les sons de 2 000 à 7 000 Hz montent de 8 dB, mais pas ceux de la bande des tirs (+0,2 dB [−1,2 ; 1,1]). Les mêmes tirs demandent à peu près le même niveau qu'à midi, mais un coût de 5 dB n'est pas exclu. À 19 h, il fait nuit ou encore crépuscule selon la date ; nous n'avons aucun enregistrement entre 20 h et 5 h.
- **Aucun autre détecteur ne fait mieux que Perch en moyenne.** La double fenêtre ne retrouve rien à une fausse alarme par heure.
- **Pour les sons d'atèles**, Perch atteint la moitié vers 16 dB, avec une très grande incertitude [6 ; jamais atteint] et des écarts importants d'un point d'écoute à l'autre (10, 15 et 25 dB). La régression logistique apprise sur les jeux publics est inutilisable dans notre fond (5 % au mieux).

Les tirs et les cris sont publics et ajoutés par calcul : ce n'est pas une mesure sur de vrais tirs de Guyane. Un niveau en décibels n'est pas une distance, et aucune portée en mètres n'est donnée.

## Comment on a mesuré

- **Fonds.** 110 fenêtres de 5 secondes, prises dans 110 extraits déjà écoutés pour A. blanci, sur trois points d'écoute et treize mois, de 5 h à 20 h. Le lot de test et les points de test sont exclus. A. blanci sûr est présent dans 30 de ces extraits (dernière version de l'écoute, intervalle encore valable). S'y ajoutent 24 paires d'enregistrements non écoutés, à 19 h (crépuscule ou début de nuit) et à midi, du même point et du même mois. Personne n'a cherché de tir dans ces sons : il peut y en avoir un vrai.
- **Cibles.** 195 tirs différents : 115 du Belize, 51 de savane, 29 du Vietnam, tous à 25 dB ou plus au-dessus du fond de leur propre clip. 42 sons d'atèles, dont 8 d'*Ateles paniscus* (7 de terrain et 1 de zoo, sons M4A compris) ; on en garde les 3 secondes les plus fortes, sans qu'une oreille ait vérifié que c'est un cri.
- **Niveau d'un tir** : ses 20 ms les plus fortes, entre 50 et 2 000 Hz, comparées au niveau médian du fond dans la même bande. Pour un cri : 500 ms, entre 300 et 5 300 Hz.
- **Fausses alarmes** : comptées sur 30 heures de fond (900 enregistrements de 2 minutes, 300 par point), en fenêtres de 5 secondes. Une fausse alarme par heure correspond donc à 30 fenêtres en tout.
- **Intervalles à 95 %** : 1 000 tirages avec remise des blocs point × mois et des points ou séances d'où viennent les cibles. La savane n'a que deux séances de tir, une de près et une de loin : aucun intervalle n'est donné pour elle seule. Ils disent ce qui changerait avec d'autres jours, pas avec d'autres lieux.

Contrôle : les fonds seuls, encodés ici, redonnent les scores déjà rangés pour tout le corpus (cosinus de 1,000000, écart de score inférieur à 0,00001).

## À partir de quel niveau ?

![Part retrouvée selon le niveau](figures/niveau.png)

Part des tirs retrouvée par la sortie de Perch, moyenne des trois jeux à poids égal :

| Niveau au-dessus du fond | 10 dB | 15 dB | 20 dB | 25 dB | 30 dB | tir seul, sans fond |
|---|---|---|---|---|---|---|
| 1 fausse alarme par heure | 1 % | 9 % | 29 % | 49 % | 66 % | 75 % |
| 10 fausses alarmes par heure | 17 % | 43 % | 73 % | 88 % | 95 % | 98 % |

- **Le mélange n'explique pas tout.** À une fausse alarme par heure, un quart des tirs est raté même sans aucun fond : le seuil qu'impose notre fond est trop haut pour eux. Leurs clips d'origine entiers donnent à peu près la même chose (54 % au Belize, 94 % en savane, 62 % au Vietnam).
- **Le jeu compte autant que le niveau.** À 25 dB, Perch retrouve 82 % des tirs de savane, 37 % de ceux du Vietnam et 27 % de ceux du Belize. Nous ne savons pas auquel ressemble un tir de chasse en Guyane.
- **Le fond des clips ne fausse pas le résultat.** Le morceau calme du même clip, au gain des 30 dB, ne déclenche presque jamais Perch (au plus 1 % à une alarme par heure, 5 % à dix).
- **Les tirs sans aigus sont plus difficiles en savane et au Vietnam, pas au Belize.** Nous avons coupé les tirs à 1 000 Hz, puis remis leur niveau à 20 dB (tableau ci-dessous). La moyenne des trois jeux, 9 % au lieu de 29 % à une fausse alarme par heure, cache cette différence. Une explication possible : la moitié des tirs du Belize ont déjà moins de 10 % de leur énergie au-dessus de 1 000 Hz, contre 48 % en savane et 61 % au Vietnam (médianes). La forêt enlève des aigus avec la distance. Un vrai tir lointain sera donc peut-être plus dur à retrouver que ne le disent les courbes de savane et du Vietnam ; celles du Belize ne le montrent pas.
- **Écrêtage** : à 30 dB, 17 à 27 % des mélanges dépassent le maximum du fichier et sont coupés, comme dans un enregistreur ; à 20 dB, 4 à 7 %.

Part des tirs retrouvée par Perch à 20 dB, entiers puis coupés à 1 000 Hz (110 mélanges par jeu, calcul descriptif, sans intervalle) :

| Jeu | 1 fausse alarme par heure : entiers | coupés | 10 par heure : entiers | coupés |
|---|---|---|---|---|
| Belize | 14 % | 13 % | 57 % | 56 % |
| Savane | 56 % | 15 % | 85 % | 62 % |
| Vietnam | 16 % | 1 % | 75 % | 46 % |

**À une fausse alarme toutes les dix heures**, seuil lu sur 1 138 heures de scores des mêmes points, Perch ne retrouve à 30 dB que 15 % des tirs du Belize, 29 % de ceux du Vietnam et 85 % de ceux de savane.

## Les trois détecteurs de tirs

| Niveau où la moitié des tirs est retrouvée | 1 fausse alarme par heure | 10 par heure |
|---|---|---|
| Sortie de Perch 2.0 | 25 dB [21 ; 29] | 16 dB [13 ; 19] |
| Logistique sur Perch | 28 dB [24 ; jamais] | 22 dB [19 ; 25] |
| Double fenêtre | jamais [29 ; jamais] | 24 dB [23 ; 27] |

« Jamais » veut dire : pas atteint à 30 dB, le plus haut niveau essayé.

Les deux comparaisons prévues, à une fausse alarme par heure (intervalles à 97,5 %) :

- **Logistique contre Perch** : elle demande 2,6 dB de plus, mais l'intervalle va de −1,4 dB à l'infini. L'écart n'est pas démontré. À dix fausses alarmes par heure, calcul descriptif, il est net : 6 dB [3 ; 9]. Au Belize, à l'inverse, la logistique fait mieux à une alarme par heure (22 dB ; Perch n'atteint pas la moitié).
- **Double fenêtre contre Perch** : elle est moins bonne, d'au moins 3 dB.

Le seuil de la double fenêtre est fixé par quelques sons brusques : ses 30 fausses alarmes viennent de 8 enregistrements seulement, et 22 tombent entre 7 h et 8 h. Il monte à 35 dB, plus que les niveaux essayés. Personne n'a écouté ces sons.

## Que coûte la nuit d'insectes ?

![Nuit contre midi, et niveau du fond selon l'heure](figures/nuit.png)

- **Niveau du fond.** À 19 h, il monte de 8,4 dB [6,4 ; 10,6] entre 2 000 et 7 000 Hz, de 3,8 dB [2,2 ; 6,2] dans la bande des cris d'atèles, et de 0,2 dB [−1,2 ; 1,1] dans la bande des tirs. Ces sons aigus sont sans doute surtout des insectes, mais personne ne les a écoutés.
- **Niveau nécessaire.** Sur 24 paires, avec les mêmes tirs au même moment de la fenêtre, Perch demande à 19 h 1,0 dB de plus qu'à midi à une fausse alarme par heure, avec un intervalle de −4,2 à 4,6 dB : cette mesure, prévue comme principale, ne conclut pas. Sa borne haute dépend de quelques tirages où la moitié n'est jamais atteinte ; au premier calcul, elle était infinie. À dix par heure, l'écart est de 0,3 dB [−2,4 ; 4,6].
- **Crépuscule ou nuit.** Le groupe « 19 h » mêle les deux. D'après la hauteur du soleil, calculée pour Cayenne à l'heure inscrite dans le nom du fichier, 5 des 24 fonds du soir tombent pendant le crépuscule civil (soleil à moins de 6° sous l'horizon) ; tous ont commencé à 19 h 00. Les 16 fonds de 19 h 30 ont le soleil à 11° ou plus sous l'horizon. Les sons de 2 000 à 7 000 Hz sont déjà aussi forts à 19 h 00 (+8,6 dB [4,9 ; 12,2], 34 enregistrements) qu'à 19 h 30 (+8,4 dB [6,1 ; 10,9], 37 enregistrements), et la bande des tirs ne monte à aucune des deux heures (+0,4 et −0,1 dB). Avec les seules 16 paires de 19 h 30, l'écart de niveau nécessaire est de 0,4 dB à une fausse alarme par heure, avec un intervalle qui n'a plus de borne basse et monte à 4,4 dB, et de −0,2 dB [−2,9 ; 5,8] à dix. Le mélange des deux ne change donc pas la conclusion. Ce calcul est descriptif, ajouté après les premiers résultats.
- **Total** : environ 1 dB, compatible avec zéro. Un coût de 5 dB n'est pas exclu.
- **Fausses alarmes de Perch** : 2 sur 30 tombent à 19 h, contre 7 à 7 h et 6 à 10 h. Ces 30 alarmes viennent de 14 enregistrements seulement : c'est trop peu pour comparer les heures.

Les atèles n'ont pas été essayés à 19 h. Comme le fond monte de près de 4 dB dans leur bande, un cri de même force y dépasserait moins le fond.

## Les sons d'atèles

- **Perch** (la plus haute de ses six classes *Ateles*) retrouve 42 % des sons à 10 dB et 62 % à 30 dB, pour une fausse alarme par heure ; sans aucun fond, 72 %. À dix fausses alarmes par heure, la moitié est atteinte à 5 dB [0 ; 14]. Ce résultat est optimiste : Perch a sans doute appris une partie de ces sons.
- **Les trois points d'écoute ne se ressemblent pas pour les atèles.** À une fausse alarme par heure, la moitié est atteinte à 10 dB [1 ; jamais], 15 dB [3 ; jamais] et 25 dB [8 ; jamais] selon le point ; à dix, à 3 dB [−2 ; 13], 4 dB [−2 ; 17] et 11 dB [2 ; 24]. L'ordre des points est le même aux deux seuils, mais les intervalles se recouvrent, avec 35 à 39 fonds par point. La moyenne ne vaut donc pour aucun point en particulier.
- **Les résultats des hauts niveaux sont moins sûrs que pour les tirs**, pour deux raisons. L'écrêtage est plus fréquent : 28 % des mélanges d'iNaturalist sont coupés à 20 dB, 39 % à 25 dB et 55 % à 30 dB ; pour les archives de Berlin, 8 %, 22 % et 42 %. Et le fond du clip compte : le morceau calme d'iNaturalist, au gain des 30 dB, déclenche Perch dans 11 % des cas à dix fausses alarmes par heure, contre 2 % pour notre fond seul (1 % à une fausse alarme par heure ; archives de Berlin : 0 % et 2 %). Une petite part des sons comptés comme retrouvés à 30 dB peut donc venir du clip plutôt que du cri, ou d'un cri faible resté dans ce morceau calme, que personne n'a écouté.
- **La logistique apprise sur les jeux publics** ne retrouve en moyenne jamais plus de 5 % des sons à une fausse alarme par heure. Sans aucun fond, elle en retrouve 1 % ou 28 % selon le jeu : elle ne passe pas d'un jeu à l'autre, ce que disait déjà l'étude du kwata.
- De vrais cris de kwata dans le fond de référence rendraient le seuil trop sévère et le résultat trop pessimiste. Personne n'a écouté ce fond pour le savoir.

## Et sur les autres points d'écoute ?

Les mélanges n'ont été faits que sur trois points, mais les scores de Perch existent partout. Au seuil qui donne une alarme par heure sur le fond de référence, les 111 autres points admis donnent en moyenne 1,7 alarme de tir par heure (de 0 à 13 selon le point) et 6,4 alarmes d'atèle par heure (de 0 à 29). Ce ne sont pas forcément de fausses alarmes, puisque personne ne les a écoutées. Un seuil réglé ici ne se transporte donc pas tel quel ailleurs.

## Ce que l'étude ne dit pas

- **Trois points d'écoute seulement**, parce qu'un seul des disques audio est branché. Pour les tirs, ils se ressemblent (moitié retrouvée à 24, 26 et 26 dB), ce qui ne prouve rien pour les autres. Pour les atèles, ils diffèrent beaucoup (10, 15 et 25 dB).
- **Un tir proche affaibli n'est pas un tir lointain** : il garde ses aigus, et l'écho de la forêt lui manque.
- **Un tir à cheval sur deux fenêtres** n'a pas été essayé.
- **Deux séances seulement** pour les tirs de savane.
- **Le nombre de tirs réels** dans nos enregistrements reste inconnu.

## Ce qu'on en tire

- Garder la sortie « coup de feu » de Perch pour trier les sons à écouter, et ne pas ajouter la double fenêtre.
- Pour trouver des tirs, prévoir un **budget d'écoute large** : le nombre d'extraits à écouter règle le tri, pas un nombre d'alarmes par heure ([règle](../seuils_projets/RAPPORT.md)). Dix alarmes par heure est ici une échelle de mesure. Le prix serait lourd : 12 points d'écoute pendant 13 semaines feraient 262 000 alertes, soit environ 730 heures d'écoute à 10 secondes chacune, 4 500 heures à une minute.
- Ne jamais conclure « pas de tir » d'un silence du détecteur : à 10 dB au-dessus du fond, il ne retrouve que 1 à 17 % des tirs, et rien à 0 dB.
- Refaire la mesure quand les files d'écoute donneront de vrais tirs de nos sites.

## Refaire les calculs

Depuis la racine du dépôt, avec `uv run --no-sync python scripts/injection_fond_guyane/` suivi de : `inj_fonds.py choisir`, `inj_fonds.py stock`, `inj_fonds.py audio --minutes 8` (à relancer jusqu'à 900 enregistrements), `inj_cibles.py tirs`, `inj_cibles.py kwata`, `inj_melanger.py tirs`, `inj_melanger.py kwata`, `inj_tetes.py tirs`, `inj_tetes.py kwata`, `inj_analyser.py`, `inj_figures.py`. Les étapes `audio` et `inj_melanger.py` reprennent où elles se sont arrêtées. Il faut le disque audio de 2023-2024, le disque de données, et les sorties des études `signal_tirs` et `etude_kwata`. Sur la machine chargée du 1er janvier, les mélanges de tirs ont pris 41 minutes et ceux du kwata 11. Les tableaux vont dans `rapports/swarm-janvier/injection/`, non versionné.
