# Reconnaître la pluie sans réseau de neurones : résultats

1er janvier 2027. Règles fixées avant les mesures dans `PROTOCOLE.md`. Les sons viennent de jeux publics, aucun de nos sites : ces chiffres comparent des méthodes, ils ne disent pas combien il pleut en Guyane.

## En bref

- **Aucune règle n'est assez sûre pour écarter des sons dans les autres projets.** Un seuil de pluie réglé ailleurs ne se transporte pas d'un enregistreur à l'autre : soit il rate la pluie, soit il écarte presque tout.
- **La méthode hardRain marche quand ses seuils sont réglés sur place, sur les données de ses auteurs**, comme ils l'ont publié (exactitude équilibrée, la moyenne de la part de pluie trouvée et de la part de sons secs reconnus : 99,9 à 100 % ici, 99,7 à 99,8 % chez eux). Mais ce test est trop facile : les fichiers sans pluie y viennent d'un seul enregistreur à Java et de trois au Brésil.
- **En Amazonie, avec un pluviomètre et un même type d'enregistreur, une seule mesure suffit presque** : le niveau sonore entre 0,6 et 1,2 kHz. Il retrouve 88 à 89 % des fichiers de pluie, et presque toute la pluie modérée ou forte, en prenant à tort 5 % des fichiers secs. C'est un réglage sur place : le seuil est fixé sur les fichiers secs du site noté lui-même. Le même seuil porté sur un autre enregistreur de la même étude trouve de 77 à 95 % de la pluie et prend de 2 à 23 % des fichiers secs. Le niveau entre 4,4 et 5,6 kHz, la bande d'A. blanci et de nombreux insectes, y sert peu.
- **Proposition** : garder la pluie comme covariable, un nombre noté à côté de chaque son, sans rien écarter. Ce nombre est la réponse « Rain » de Perch 2.0 quand le son est déjà encodé, sinon le niveau entre 0,6 et 1,2 kHz.

## La méthode réécrite, et ce qui n'est pas vérifié

hardRain (Metcalf et al. 2020, Ecological Indicators 109, 105793) calcule dans deux bandes, 0,6-1,2 et 4,4-5,6 kHz, la densité spectrale de puissance (le niveau) et un « rapport signal sur bruit » (moyenne de cette densité divisée par son écart-type). Les seuils sont appris sur des fichiers de pluie seulement. Le code a été réécrit d'après les notes du dépôt et l'aide publique du paquet R. Le paquet n'a été ni téléchargé, ni lu, ni exécuté.

Seule vérification possible : le partage entraînement / test des auteurs, avec leurs propres fichiers (976 au Brésil après retrait des doublons, 1 000 à Java ; eux apprennent les seuils sur 500 fichiers, nous sur tous ceux de leur partie d'entraînement).

| Exactitude équilibrée | Brésil, ici | Brésil, publié | Java, ici | Java, publié |
|---|---|---|---|---|
| seuil « min », règle ET (les quatre mesures) | 100,0 % | 99,67 % | 99,9 % | 99,75 % |
| seuil « min », règle OU (une seule suffit) | 51,0 % | | 50,1 % | |
| seuil « Q2 », règle ET | 55,6 % | 69,36 % | 56,5 % | 71,31 % |
| seuil « Q2 », les deux niveaux seulement | 66,5 % | | 74,0 % | |

- Nos notes disaient « pluie si une valeur dépasse son seuil » (règle OU). Cette lecture est incompatible avec les chiffres publiés : elle prend presque tout pour de la pluie. La règle ET les retrouve au seuil « min ».
- Le seuil « Q2 » n'est pas retrouvé. Il s'en approche quand on retire les rapports signal sur bruit : notre calcul de ce rapport diffère donc peut-être du leur.
- Restent non vérifiés : la forme de la fenêtre, une éventuelle normalisation de chaque fichier, le calcul exact du rapport signal sur bruit, la façon de combiner les quatre réponses, et les jeux de Manchester et de Nouvelle-Zélande, que nous n'avons pas.

## Dans un lieu jamais appris

Trois jeux comptent, parce qu'ils ont les deux sortes de fichiers et ne viennent pas des auteurs de hardRain : BE-Ambient (1 196 fichiers, 408 de pluie, 21 points d'écoute), EDANSA (1 368, 705 de pluie, 61 points d'écoute) et ESC-50 (360, 40 de pluie, 5 paquets). Chaque jeu est noté par une règle apprise sur les autres. Perch et BirdNET : scores du rapport `documentation/tirs-pluie-kwata/comparaison/Rain.md`, mêmes fichiers.

![Précision moyenne](figures/ap.png)

| Précision moyenne (AP) | BE-Ambient | EDANSA | ESC-50 | Moyenne des trois jeux [intervalle à 95 %] |
|---|---|---|---|---|
| hasard | 0,35 | 0,52 | 0,13 | 0,33 |
| niveau 0,6-1,2 kHz | 0,61 | 0,55 | 0,16 | 0,44 [0,26 ; 0,55] |
| niveau 4,4-5,6 kHz | 0,93 | 0,75 | 0,29 | 0,66 [0,47 ; 0,73] |
| hardRain, règle ET | 0,94 | 0,71 | 0,33 | 0,66 [0,47 ; 0,73] |
| Perch 2.0, réponse « Rain » | 0,98 | 0,75 | 0,34 | 0,69 [0,58 ; 0,77] |
| logistique sur Perch 2.0 | 1,00 | 0,90 | 0,31 | 0,74 [0,66 ; 0,76] |
| logistique sur BirdNET 3.0.1 | 0,99 | 0,88 | 0,54 | 0,80 [0,70 ; 0,87] |

La réponse « Rain » de Perch a d'autres moyennes ailleurs, avec les mêmes valeurs par jeu : 0,81 sur cinq jeux, avec les deux de hardRain ([sorties directes](../sorties_birdnet/RAPPORT.md)), et 0,77 sur quatre publications, où ces deux jeux ne comptent qu'une fois ([têtes](../tete_partant_de_perch/RAPPORT.md)). Une moyenne ne se compare qu'à une autre faite sur les mêmes jeux.

Les intervalles viennent de 5 000 tirages avec remise des points d'écoute dans chaque jeu. Comparaisons appariées, corrigées par la méthode de Holm :

- hardRain contre la réponse « Rain » de Perch : écart de −0,03 [−0,16 ; +0,04], p = 0,34. On ne peut pas les départager ; cela ne prouve pas qu'ils se valent.
- hardRain contre la logistique sur Perch : écart de −0,08 [−0,24 ; −0,02], p = 0,015. La logistique est meilleure avec ce réglage ; sans passer le rapport signal sur bruit en décibels, hardRain monte à 0,71 en moyenne et l'écart se réduit à environ 0,02, sans test refait.

Une moyenne de trois jeux reste fragile. ESC-50 vient du même site que des sons appris par Perch, ce qui peut l'avantager. À BE-Ambient, la pluie ne vient que de 7 points d'écoute, et une simple mesure de la forme du spectre, la fréquence de coupure, y fait aussi bien que hardRain (0,94 ; voir « Les raccourcis »). Le bon score de hardRain sur ce jeu ne prouve donc pas qu'il reconnaît la pluie.

**Les données de hardRain, à part.** Sur le Brésil (1 921 fichiers, 1 421 de pluie) et Java (2 000 et 1 500), hardRain, Perch et même le seul niveau à 0,6-1,2 kHz ont tous une AP de 1,00. Ces deux jeux ne départagent donc personne.

## Le prix d'un filtre

Un seuil réglé pour garder 90 % de la pluie des autres jeux, puis appliqué tel quel au jeu écarté :

![Prix du filtre](figures/prix.png)

| Pluie trouvée / sons sans pluie écartés à tort | BE-Ambient | EDANSA | ESC-50 |
|---|---|---|---|
| niveau 4,4-5,6 kHz | 75 % / 4 % | 38 % / 8 % | 100 % / 95 % |
| hardRain, règle ET | 100 % / 100 % | 100 % / 100 % | 98 % / 91 % |
| Perch 2.0, réponse « Rain » | 96 % / 7 % | 23 % / 6 % | 95 % / 73 % |

Pour hardRain, la pluie qui sert à régler le seuil est notée par une règle qui n'a pas appris son propre jeu ; les deux autres lignes n'apprennent rien, la question ne s'y pose pas. Si on réglait le seuil sur la pluie même qui a servi à l'apprentissage, hardRain paraîtrait meilleur (75 % / 3 %, 35 % / 8 % et 98 % / 89 %), mais ce réglage est optimiste : il ne garde pas 90 % de la pluie d'un jeu nouveau. La règle publiée, au seuil « min », écarte 96 à 100 % des sons sans pluie de ces trois jeux.

Le classement est bon à l'intérieur d'un jeu, mais l'échelle change avec l'enregistreur, son gain et la distance. hardRain y est très sensible, et ce n'est pas la faute d'un fichier de pluie extrême : en remplaçant la valeur la plus basse par le 1er, le 5e ou le 10e centile des fichiers de pluie, toujours avec un réglage à 90 %, on écarte encore 97 à 99,6 % des sons sans pluie de BE-Ambient et 82 à 89 % de ceux d'ESC-50 ; à EDANSA, au 10e centile, on trouve 61 % de la pluie et on écarte 36 % des sons sans pluie (essai ajouté après les résultats). Régler hardRain sur les autres points d'écoute du même jeu aide à BE-Ambient (67 % des sons sans pluie gardés) et à ESC-50 (69 %), pas à EDANSA (0,3 %).

Les mêmes seuils, réglés cette fois sur tous les jeux de pluie, appliqués aux sons utiles des autres projets. Personne n'y a noté la pluie : ce sont des sons perdus, pas des erreurs.

| Sons utiles écartés | Perch « Rain », seuil à 50 % de la pluie | Perch « Rain », seuil à 90 % | hardRain ET, seuil à 90 % |
|---|---|---|---|
| extraits de 30 s avec A. blanci (69) | 0 % | 20 % | 87 % |
| tirs du Belize (746) | 0,1 % | 11 % | impossible |
| tirs de Savane (200) | 0,5 % | 37 % | 89 % |
| tirs du Vietnam (87) | 0 % | 8 % | 78 % |
| tirs d'Albufera (55) | 0 % | 15 % | 100 % |
| kwata : 1 274 fenêtres de Perch, ou 227 morceaux de 15 s | 0 % | 6 % | 94 % |

Les 69 extraits avec A. blanci sont comptés dans la dernière version de chaque écoute, avec un intervalle encore valable et une espèce sûre (`blanci` ou `blanci_chorus`) ; test_v1 n'est pas lu. Le jeu du Belize est à 8 kHz : la bande de 4,4 à 5,6 kHz n'y existe pas, donc hardRain n'y est pas applicable.

**Décision, selon la règle écrite d'avance** (au moins 80 % de la pluie trouvée, au plus 5 % de sons perdus partout) : aucun candidat ne passe. Au réglage prudent (50 %), Perch ne perd presque aucun son utile des autres projets (0,5 % au plus, tableau ci-dessus). Mais il ne trouve que 39 % de la pluie à BE-Ambient, 2 % à EDANSA et 55 % à ESC-50. Et s'il n'écarte aucun son sans pluie dans les deux premiers jeux, il en écarte 11,6 % à ESC-50 (37 sur 320), plus du double de la limite de 5 %.

## La pluie mesurée, en Amazonie

Xavier et al. 2024 (Mamirauá, CC BY 4.0) publient la densité spectrale de milliers de fichiers avec la pluie d'un pluviomètre. Deux sites de test : 6 308 fichiers sur 25 jours, et 3 027 sur 12 jours. Environ 4 % sont pluvieux.

![Pluie mesurée](figures/pluie_mesuree.png)

- Le niveau à 0,6-1,2 kHz a une AP de 0,71 [0,56 ; 0,81] et 0,73 [0,30 ; 0,85], pour un hasard à 0,04 (tirages de jours entiers ; le second site n'a que 10 jours de pluie). Le niveau à 4,4-5,6 kHz tombe à 0,14 et 0,04.
- Pluie faible : 76 % et 73 % des fichiers sont trouvés (114 et 48 fichiers), contre 97 à 100 % pour la pluie modérée ou forte, avec 5 % des fichiers secs pris à tort. Toutes classes réunies : 89 % et 88 %. Le seuil est le 95e centile des fichiers secs du site noté lui-même : ces chiffres décrivent un réglage sur place, avec les réponses connues, pas un seuil à appliquer ailleurs.
- Ajout après les premiers résultats, à titre d'exploration : le même seuil (5 % des fichiers secs), réglé sur un enregistreur puis appliqué tel quel à un autre, donne le tableau ci-dessous. Réglé pour garder 90 % de la pluie, il en trouve ailleurs de 83 à 96 % et prend de 3 à 29 % des fichiers secs. Rapporter le niveau à la médiane de chaque enregistreur n'améliore pas ce transport.
- Même bien réglé, le seuil se trompe souvent quand la pluie est rare : à 90 % de pluie trouvée, réglage fait sur l'enregistreur lui-même, 4 alertes sur 10 sont justes sur les deux sites de test, et 2 sur 10 sur le site d'entraînement des auteurs.

| Pluie trouvée / fichiers secs pris à tort | noté sur le site d'entraînement (48 208 fichiers) | noté sur le site 1 (6 308) | noté sur le site 2 (3 027) |
|---|---|---|---|
| seuil réglé sur le site d'entraînement | 86 % / 5 % (sur place) | 82 % / 3 % | 77 % / 2 % |
| seuil réglé sur le site 1 | 93 % / 17 % | 89 % / 5 % (sur place) | 87 % / 4 % |
| seuil réglé sur le site 2 | 95 % / 23 % | 92 % / 6 % | 88 % / 5 % (sur place) |

Cette source contredit les jeux d'Europe et d'Alaska, où la bande haute est la meilleure. L'explication probable est le chœur des insectes en forêt tropicale, mais l'audio n'est pas publié : on ne peut pas l'écouter, ni y juger Perch. Le pluviomètre cumule 5 minutes et l'égouttement après l'averse compte comme sec.

Pluie forte affaiblie et ajoutée à un son sans pluie (60 mélanges par pays, seuils réglés sur place) : hardRain la trouve encore à 65 % (Brésil) et 87 % (Java) quand elle est baissée de 10 décibels, à 15 % et 55 % à −20, presque plus à −30. C'est une imitation : une vraie pluie faible a aussi d'autres gouttes.

## Les sosies

Probabilité qu'un fichier de pluie ait un score plus haut que le sosie, dans le même jeu (0,5 : hasard) :

| Sosie (effectif) | hardRain ET | Perch « Rain » |
|---|---|---|
| vent, BE-Ambient (190) | 0,94 | 0,98 |
| vent, EDANSA (279) | 0,64 | 0,71 |
| eau courante, EDANSA (90) | 0,74 | 0,84 |
| insectes, EDANSA (294) | 0,80 | 0,81 |
| vagues, ESC-50 (40) | 0,61 | 0,76 |
| chasse d'eau, ESC-50 (40) | 0,47 | 0,75 |
| eau versée, ESC-50 (40) | 0,87 | 0,82 |
| gouttes, ESC-50 (40) | 0,94 | 0,44 |
| feu qui crépite, ESC-50 (40) | 0,92 | 0,72 |

Les deux méthodes ne se trompent pas au même endroit. hardRain confond surtout la pluie avec le vent d'Alaska, les vagues et la chasse d'eau, des bruits forts et continus. Perch appelle « pluie » des gouttes isolées. L'égouttement après l'averse serait donc compté comme pluie par Perch : à écouter sur nos sites.

## Les raccourcis

Ce qu'on devine avec un indice qui n'est pas fait pour reconnaître la pluie (AP ; la part de pluie, entre parenthèses, est le niveau du hasard). La fréquence de coupure est celle sous laquelle se trouvent 95 % de l'énergie du son. L'écrêtage est la part d'échantillons saturés. Pour le niveau, la coupure et l'écrêtage, le sens le plus favorable est gardé, ce qui avantage un peu l'indice.

| Jeu | Lieu seul | Niveau sonore total | Fréquence de coupure | Écrêtage |
|---|---|---|---|---|
| hardRain Brésil (0,74) | 0,99 | 0,79 | 0,74 | 0,85 |
| hardRain Java (0,75) | 0,98 | 1,00 | 0,92 | 0,89 |
| BE-Ambient (0,34) | 0,92 | 0,38 | 0,94 | 0,34 |
| EDANSA (0,52) | 0,87 | 0,52 | 0,61 | 0,53 |
| ESC-50 (0,11) | 0,11 | 0,15 | 0,18 | 0,13 |

- **Le lieu.** Dans quatre jeux sur cinq, savoir d'où vient le fichier suffit presque. Les validations croisées à l'intérieur de ces jeux sont donc trop optimistes. C'est vrai même par point d'écoute pour hardRain, dont les fichiers secs viennent de très peu d'enregistreurs : un seul à Java (B01, 500 fichiers) ; trois au Brésil (291, 190 et 19 fichiers), dont le premier n'a aucune pluie. La base range ces fichiers secs du Brésil sous un point « Clear », qui est leur classe et non un lieu : ici, l'enregistreur est relu dans le nom du fichier.
- **La fréquence de coupure, à BE-Ambient.** Elle vaut 7 250 Hz en médiane pour la pluie et 1 130 Hz pour le reste. Seule, elle donne une AP de 0,94, autant que hardRain (0,94) et que le niveau à 4,4-5,6 kHz (0,93). Une pluie a réellement plus d'aigus que du vent, ce n'est donc pas un défaut d'enregistrement. Mais ce jeu oppose surtout la pluie à des sons graves : y réussir montre qu'on sépare l'aigu du grave, pas la pluie d'un autre bruit aigu comme un chœur d'insectes. Seuls Perch et BirdNET font nettement mieux (0,98 à 1,00).
- **L'écrêtage et la coupure, chez hardRain.** Ces AP se lisent face à un hasard de 0,75 et 0,74, car la pluie y est majoritaire. L'écrêtage trahit environ la moitié de la pluie, presque sans erreur : 58 % des fichiers de pluie ont au moins un échantillon saturé à Java, contre aucun fichier sec ; 46 % contre 0,4 % au Brésil. Il ne suffit pas à bien classer, car l'autre moitié de la pluie n'a aucun échantillon saturé, comme les fichiers secs. La probabilité qu'un fichier de pluie dépasse un fichier sec (0,5 : hasard) est de 0,79 à Java et 0,72 au Brésil pour l'écrêtage, de 0,85 et 0,67 pour la coupure. Ce sont des indices partiels, et une raison de plus de tenir ces deux jeux à part.
- **Dans un même point d'écoute, à EDANSA.** Contrôle fait après coup (1 368 fichiers, 34 points ayant les deux sortes de sons) : l'AUC de hardRain est de 0,60 [0,42 ; 0,74], celle de « Rain » de 0,81 [0,73 ; 0,86].

## Ce que je propose

1. **Ne rien écarter à cause de la pluie**, dans aucun projet.
2. **Noter la pluie à côté de chaque son.** Si Perch 2.0 est déjà passé : le maximum de sa réponse « Rain ». Sinon : le niveau entre 0,6 et 1,2 kHz, en décibels, calculé par `pluie_mesures.py` sur des morceaux de 15 secondes. Sur les 403 extraits de développement d'A. blanci, ces deux nombres classent les sons à peu près pareil (corrélation de rang 0,82), sans qu'on sache lequel a raison.
3. **Pour dire « il pleut » chez nous, régler le seuil chez nous.** Metcalf et al. indiquent qu'environ 200 fichiers de 15 secondes suffisent. La file `pluie_perch_v1`, déjà prête, est le bon endroit pour commencer. Ne comparer des niveaux qu'entre enregistreurs du même modèle et du même gain.

## Limites

- Aucun son de Guyane n'a été écouté pour la pluie dans cette étude.
- Un seul jeu d'Amazonie a un pluviomètre, et il ne donne que des spectres.
- Les jeux étiquettent le fichier entier ; la pluie faible n'est presque jamais étiquetée à part, et « Clear » chez hardRain veut dire « sans pluie forte ».
- Le score d'un fichier est le maximum de ses morceaux : un enregistrement long a plus de chances de dépasser un seuil.
- Pour les scores de Perch et de BirdNET repris, le réglage des seuils est un peu optimiste : le modèle qui note un autre jeu a pu apprendre le jeu écarté.

## Refaire

```powershell
uv run --no-sync python scripts/signal_pluie/pluie_mesures.py --source Rain     # 12 min, disque F:
uv run --no-sync python scripts/signal_pluie/pluie_mesures.py --source Gunshot  # 9 min
uv run --no-sync python scripts/signal_pluie/pluie_mesures.py --source Kwata    # 2 min
uv run --no-sync python scripts/signal_pluie/pluie_mesures.py --source Blanci   # 2 min
uv run --no-sync python scripts/signal_pluie/pluie_etude.py                     # 5 à 6 min
uv run --no-sync python scripts/signal_pluie/pluie_figures.py
```

Les mesures reprennent où elles se sont arrêtées. Tableaux complets : `rapports/swarm-janvier/signal-pluie/` (non versionné).
