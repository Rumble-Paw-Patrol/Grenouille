# Reconnaître la pluie par le traitement du signal : protocole

Écrit le 1er janvier 2027, avant le calcul du moindre descripteur et du moindre score de cette étude. Si une règle change ensuite, le changement se note à la fin de ce fichier, avec sa raison.

## Ce qui était déjà connu

Le rapport `documentation/tirs-pluie-kwata/comparaison/Rain.md` (11 décembre 2026) a été lu : on y trouve les scores de Perch 2.0 et de BirdNET sur les mêmes fichiers, dont la réponse « Rain » de Perch et une régression logistique qui note chaque jeu sans l'avoir appris. Ces scores sont repris tels quels, pas recalculés. Les étiquettes, les durées et les lieux des fichiers ont aussi été regardés. Aucun niveau sonore ni aucune densité spectrale n'a été regardé, sauf deux lignes des tables de Xavier et al. ouvertes pour lire leurs colonnes.

## La question

Une règle de traitement du signal, sans réseau de neurones, suffit-elle à dire « il pleut » dans un lieu nouveau ? Et que coûte-t-elle si on s'en sert pour écarter des sons dans les autres projets ?

## La méthode hardRain, réécrite

Source : Metcalf et al. 2020, Ecological Indicators 109, 105793, d'après les notes du dépôt (`documentation/biblio/notes/coups-de-feu-pluie-kwata/pluie_ecoacoustique.md`) et les pages d'aide publiques du paquet R. Ni le paquet ni son code source n'ont été téléchargés ou lus.

- Le son est lu par morceaux de 15 secondes (un fichier plus court est un seul morceau). On calcule sa densité spectrale de puissance avec une seule fenêtre, longue comme le morceau.
- Dans deux bandes, 0,6 à 1,2 kHz et 4,4 à 5,6 kHz, on retient deux nombres : la moyenne de la densité, et le « rapport signal sur bruit », c'est-à-dire la moyenne divisée par l'écart-type de la densité entre les fréquences de la bande. Cela fait quatre mesures par fichier.
- Les seuils s'apprennent sur des fichiers de pluie seulement : pour chaque mesure, la plus petite valeur (« min ») ou la médiane (« Q2 ») des fichiers de pluie.
- Combinaison : les sources lues se contredisent ou se taisent. La règle principale est « ET » : pluie si les quatre mesures atteignent leur seuil. La règle « OU » (une seule suffit, ce que disent nos notes) est donnée à côté.

Pour classer les fichiers, et pas seulement dire oui ou non, la règle ET devient un score : l'écart au seuil « min » de chaque mesure, en logarithme, divisé par l'écart-type de cette mesure sur les fichiers de pluie appris ; le score est le plus petit des quatre écarts. Il est positif ou nul exactement quand la règle dit « pluie ». Pour la règle OU, c'est le plus grand des quatre.

Choix faits ici, non vérifiés contre le paquet : fenêtre de Hann, moyenne du son retirée, densité en unités de pleine échelle au carré par hertz, sans normaliser chaque fichier par son maximum.

## Les données

Les fichiers de Rain notés par tous les concurrents du rapport du 11 décembre : 7 799 fichiers, 4 076 de pluie, 117 points d'écoute, 7 jeux publics. Les 8 050 fichiers sont tous mesurés ; ceux qui manquent à la comparaison sont 222 fichiers muets de BE-Ambient et des négatifs d'EDANSA écoutés en partie.

Trois groupes, jamais mélangés dans un chiffre :

1. **Mesure principale** : BE-Ambient, EDANSA et ESC-50, les trois jeux qui ont assez de fichiers des deux sortes et que les auteurs de hardRain n'ont pas faits.
2. **hardRain Brésil et Java** : ce sont les données de la méthode elle-même. Donnés à part. De plus leurs fichiers sans pluie viennent de très peu d'enregistreurs (un seul à Java, un matin ; trois au Brésil) : reconnaître l'enregistreur suffit.
3. HTS-Forest n'a pas de pluie : il ne sert qu'à compter les fausses alertes. Les trois minutes de Xavier et al. 2024 sont citées une à une.

Un jeu est noté par une règle apprise sur les autres jeux seulement (« jeu tenu à l'écart »). Une seconde mesure donne à hardRain son usage publié, des seuils appris sur place : seuils appris sur les fichiers de pluie des autres points d'écoute du même jeu (cinq paquets de points). Elle est optimiste pour un lieu nouveau.

## Les concurrents

Sans apprentissage : chacune des quatre mesures seule ; la réponse « Rain » de Perch 2.0. Appris, jeu tenu à l'écart : hardRain ET, hardRain OU, une régression logistique sur les quatre mesures (C = 1, classes équilibrées, chaque jeu pesant autant), la même avec deux mesures de constance dans le temps, une logistique sur les embeddings de Perch 2.0 et une sur ceux de BirdNET 3.0.1.

La constance, ajoutée par nous : dans chaque bande, l'énergie par tranche de 0,1 seconde, son dixième centile rapporté à sa moyenne, en décibels. Une averse est continue ; un oiseau, un pas ou une goutte isolée ne l'est pas.

## Les mesures

- Mesure principale : la précision moyenne (AP) par fichier, dans chacun des trois jeux, puis la moyenne des trois à poids égal. Le niveau du hasard (scores permutés) est donné à côté.
- Intervalle à 95 % : 5 000 tirages avec remise des points d'écoute, à l'intérieur de chaque jeu. Les écarts entre deux méthodes se calculent sur les mêmes tirages.
- Deux comparaisons seulement portent un test, corrigées ensemble par la méthode de Holm (α = 0,05) : hardRain ET contre la réponse « Rain » de Perch, et hardRain ET contre la logistique sur Perch. Tout le reste décrit.
- Limite connue d'avance : trois jeux seulement, et ESC-50 n'a que cinq paquets. L'intervalle dit ce que donneraient d'autres points des mêmes jeux, pas un quatrième jeu.

## Le prix d'un filtre

Un seuil se règle sur les autres jeux pour y garder 50, 80, 90 ou 95 % de la pluie (chaque jeu pesant autant), puis s'applique au jeu écarté. On lit deux nombres : la part de pluie vraiment trouvée, et la part de sons sans pluie écartés à tort.

Les mêmes seuils, réglés sur tous les jeux de pluie, sont ensuite appliqués à des sons utiles des autres projets : les tirs et le fond de Gunshot, les fichiers de Kwata, et les 403 extraits de développement d'A. blanci. Personne n'a noté la pluie sur ces sons : on compte ce que le filtre ferait perdre, pas ses erreurs. Le jeu test_v1 d'A. blanci n'est pas lu.

Règle de décision, fixée d'avance. On prend les candidats du plus simple au plus compliqué : une mesure seule, hardRain ET, la logistique sur les mesures, la réponse « Rain » de Perch, la logistique sur Perch. Le premier qui, réglé à 90 % ailleurs, trouve au moins 80 % de la pluie et écarte au plus 5 % des sons sans pluie dans chacun des trois jeux, et perd au plus 5 % des sons utiles des autres projets, peut servir de filtre. Si aucun n'y arrive, la pluie reste une covariable (un nombre noté à côté de chaque son) et rien n'est écarté.

## Les sosies et la pluie faible

- Sosies : pour chaque étiquette sans pluie (eau, vent, insectes, gouttes, feu, vagues…), la probabilité qu'un fichier de pluie du même jeu ait un score plus haut que le sosie (aire sous la courbe ROC), et la part de sosies pris pour de la pluie au seuil réglé ailleurs.
- Pluie mesurée : les tables de Xavier et al. 2024 (Mamirauá, Amazonie, CC BY 4.0) donnent la densité spectrale de milliers de fichiers avec la pluie d'un pluviomètre. On y calcule la moyenne et le rapport signal sur bruit des deux bandes, et on donne l'AP et l'aire sous la courbe ROC par classe de pluie (faible, modérée, forte), par site, avec des tirages de jours entiers. Les seuils ne s'y transportent pas : l'unité de ces tables n'est pas la nôtre. Perch ne peut pas y être jugé, l'audio n'est pas publié.
- Pluie affaiblie : des fichiers de pluie forte de hardRain, baissés de 0 à 40 décibels et ajoutés à des fichiers sans pluie du même pays. C'est une imitation : une vraie pluie faible a d'autres gouttes, pas seulement moins de niveau.

## Les raccourcis

Pour chaque jeu, ce qu'on devine sans écouter la pluie : l'AP du niveau sonore total, de la fréquence de coupure, de la part d'échantillons écrêtés, et celle du lieu seul (part de pluie des autres fichiers du même point d'écoute). Un raccourci fort veut dire qu'un bon score sur ce jeu ne prouve pas que la pluie est reconnue.

## Changements

Le 1er janvier 2027, avant tout score :

- Les trois minutes de Xavier et al. 2024 ne servent à régler aucun seuil ni aucun modèle : avec « chaque jeu pesant autant », deux fichiers de pluie auraient pesé autant que 1 500.

Le 1er janvier 2027, après lecture des premiers résultats (donc à titre d'exploration, sans test) :

- Ajout de la règle « PSD », les deux densités sans les rapports signal sur bruit, pour chercher pourquoi le seuil « Q2 » des auteurs n'est pas retrouvé.
- Ajout du tableau « relatif » : un seuil réglé sur un enregistreur de Xavier et al., appliqué aux deux autres, en niveau brut ou au-dessus de la médiane de l'enregistreur. La règle de décision n'en dépend pas.
- Pour Blanci, l'accord de rang entre le niveau à 0,6-1,2 kHz et la réponse « Rain » de Perch sur les 403 extraits est donné : personne n'y a noté la pluie, il ne dit pas lequel a raison.
- Ajout du tableau « centiles » : le prix de hardRain ET quand le seuil « min » est remplacé par le 1er, le 5e ou le 10e centile des fichiers de pluie, pour savoir si un fichier extrême explique l'échec du transport. La règle de décision n'en dépend pas.
- Correction après relecture : les 500 fichiers secs de hardRain Brésil avaient pour point d'écoute « Clear », leur classe. Leur enregistreur est maintenant relu dans le nom du fichier (trois enregistreurs ; le total reste de 117 points). Cela change le raccourci « lieu », les plis par points et les intervalles de ce seul jeu, pas la mesure principale.
- Après une seconde relecture : le tableau « relatif » porte aussi le seuil qui prend 5 % des fichiers secs d'un enregistreur, sur place et sur les deux autres ; le tableau « raccourcis » donne aussi l'aire sous la courbe ROC et la part de fichiers qui ont au moins un échantillon écrêté. La règle de décision n'en dépend pas.
- La logistique sur Perch n'a pas été appliquée aux sons des autres projets : elle échoue déjà à la règle de décision sur les jeux de pluie.
