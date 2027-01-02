# Retrouver un tir ou un cri de kwata dans le fond sonore de nos sites : protocole

Écrit le 1er janvier 2027, avant tout mélange et tout score de cette étude. Un changement ultérieur se note à la fin, avec sa date et sa raison.

## La question

Les détecteurs de tirs et de kwata n'ont été jugés que sur des jeux publics, aucun de Guyane, et personne n'a encore écouté nos files. On mélange donc des tirs et des cris publics au fond sonore de nos enregistreurs, à un niveau choisi, et on demande : à partir de quel niveau au-dessus du fond le détecteur les retrouve-t-il, et que coûte la tombée de la nuit ?

## Ce qui était déjà connu

Les rapports `scripts/signal_tirs/RAPPORT.md` et `scripts/etude_kwata/RAPPORT.md`. Sur les jeux publics, la sortie « coup de feu » de Perch 2.0 (précision moyenne de 0,77) fait mieux que la régression logistique apprise sur ses embeddings (0,58) et que la double fenêtre (0,69). Avant d'écrire ce protocole, on a regardé le nombre d'écoutes disponibles, les fréquences d'échantillonnage, le niveau des tirs dans leurs clips et la durée d'un calcul ; aucun score de fond de nos sites.

## Les fonds

- **Extraits écoutés.** Des extraits de 30 secondes déjà écoutés pour A. blanci, dans leur dernière version, sans le lot de test ni les points d'écoute de test de la partition. Seul le disque des enregistrements de 2023-2024 est branché : les fonds viennent donc de trois points d'écoute, sur treize mois, de 5 h à 20 h. Il n'existe aucun enregistrement entre 20 h et 5 h. Au plus 24 extraits par tranche horaire (aube, matin, journée, fin d'après-midi, soir), tirés au hasard ; dans chacun, une fenêtre de 5 secondes tirée au hasard dans la grille du stock.
- **Aucun n'a été écouté pour les tirs ni pour les kwatas** : un vrai tir ou un vrai cri y est possible.
- **Paires nuit et midi.** Les extraits écoutés du soir s'arrêtent surtout avant la nuit. On ajoute 24 paires d'enregistrements, l'un à 19 h (nuit toute l'année), l'autre à midi, du même point et du même mois, tirés au hasard. Personne ne les a écoutés.
- **Fond de référence pour les fausses alarmes.** 300 enregistrements de 2 minutes par point, soit 30 heures, tirés au hasard à parts égales entre mois, hors des enregistrements servant aux mélanges. Le son n'est pas écouté : un vrai tir y compterait comme une fausse alarme, ce qui rend le seuil trop sévère.

## Les cibles

- **Tirs.** Trois jeux : Belize, savane, Vietnam. Sont admis les tirs qui dépassent d'au moins 25 dB le fond de leur clip, avec au moins 60 ms avant le moment fort et 600 ms après. Albufera est écarté des mélanges : un seul enregistreur et trois tirs assez nets. On découpe de 60 ms avant le moment fort à 1 seconde après, avec des fondus de 10 et 100 ms. Chaque fond reçoit un tir de chaque jeu, tiré au hasard en passant d'abord par tous les points (ou séances, en savane, où deux appareils ont pris les mêmes tirs).
- **Cris de kwata.** Sons d'atèles (*Ateles*) d'iNaturalist et des archives de zoo de Berlin, étiquetés par fichier entier. On prend les 3 secondes autour du moment le plus fort entre 300 et 5 300 Hz (1 s avant, 2 s après), si ce moment dépasse d'au moins 20 dB le fond du fichier. Personne n'a vérifié que ce moment est un cri : le score du même morceau sans fond de Guyane est donné comme repère.

## Le mélange

- Tout est ramené à 32 000 Hz, la fréquence de Perch. Les clips n'ont rien au-dessus de la moitié de leur fréquence d'origine (4 000 Hz au Belize, 8 000 Hz en savane et au Vietnam) : rien n'est inventé à la place.
- **Niveau d'un tir** : énergie moyenne de ses 20 ms les plus fortes entre 50 et 2 000 Hz, divisée par l'énergie médiane du fond dans la même bande, par blocs de 5 ms sur la fenêtre de 5 secondes. C'est le « rapport au fond » de l'étude précédente. **Niveau d'un cri** : énergie moyenne de ses 500 ms les plus fortes entre 300 et 5 300 Hz, divisée par l'énergie médiane du fond par blocs de 50 ms.
- Neuf niveaux : −10, −5, 0, 5, 10, 15, 20, 25 et 30 dB, sur les mêmes couples fond et cible. Le moment du tir est tiré au hasard entre 0,25 et 4,25 secondes de la fenêtre, une seule fois par couple.
- **Écrêtage** : la somme est bornée à ±1, comme dans un enregistreur ; la part de mélanges bornés est donnée.
- **Fond déjà présent dans le clip** : il s'ajoute au nôtre. Témoin, à +30 dB : le morceau le plus calme du même clip (400 ms, prolongé par réflexion), au même gain, sans le tir. S'il déclenche le détecteur, le rappel à ce niveau ne veut rien dire.
- **Ce que le mélange ne fait pas** : ni la réverbération de notre forêt, ni la perte des aigus avec la distance. Une variante passe les tirs sous 1 000 Hz (à +10 dB), pour voir si le résultat en dépend.

## Les détecteurs

1. La sortie « coup de feu » de Perch 2.0 (pour le kwata : la plus haute de ses six classes *Ateles*).
2. La régression logistique apprise sur les embeddings de Perch des jeux publics, le jeu d'où vient la cible étant tenu à l'écart.
3. La double fenêtre de `scripts/signal_tirs` (20 ms contre les 500 ms d'avant), pour les tirs seulement.

Chacun lit des fenêtres de 5 secondes qui se suivent sans se recouvrir, comme les scores déjà calculés sur tout le corpus.

## La mesure

- **Seuil** : celui que dépassent en moyenne une fenêtre par heure du fond de référence (mesure principale), puis dix par heure. Pour la sortie de Perch seule, une fenêtre toutes les dix heures, lue sur tous les scores existants des mêmes points. Chaque fenêtre au-dessus du seuil compte pour une fausse alarme, même si deux se suivent.
- **Part retrouvée** à chaque niveau, par jeu, puis moyenne des jeux à poids égal.
- **Niveau de moitié** : le premier niveau où la moyenne atteint 50 %, par interpolation linéaire ; de même à 90 %.
- **Intervalle à 95 %** : 1 000 tirages avec remise, à la fois des blocs point × mois (fonds des mélanges et fond de référence ensemble) et des points ou séances des cibles. Trois points d'écoute ne permettent pas de tirer les points eux-mêmes : l'intervalle dit ce qui changerait avec d'autres jours, pas avec d'autres lieux. Les trois points sont donnés séparément.
- **Deux comparaisons prévues** : niveau de moitié de la logistique, puis de la double fenêtre, contre celui de la sortie de Perch, à une fausse alarme par heure. Intervalles à 97,5 % (Bonferroni, deux comparaisons).
- **La nuit** : écart de niveau de moitié entre 19 h et midi sur les paires, au même seuil ; écart de niveau du fond entre 19 h et midi, dans le même point ; fausses alarmes selon l'heure. Le coût total est la somme des deux écarts, en décibels.

Tout le reste décrit, sans test.

## Limites connues d'avance

- Trois points d'un même secteur : rien ne dit que les autres se comportent pareil.
- Un tir proche affaibli n'est pas un tir lointain : il garde ses aigus et n'a pas l'écho de la forêt.
- Un niveau en décibels n'est pas une distance. Aucune portée en mètres n'est donnée.
- Un tir à cheval sur deux fenêtres n'est pas essayé.
- Perch a pu apprendre une partie des sons d'atèles publics : son résultat sur le kwata est optimiste.

## Changements après les premiers résultats

Le texte ci-dessus est celui d'avant les mesures. Les fonds, les cibles, les niveaux, les seuils et les deux comparaisons prévues n'ont pas changé.

- 1er janvier 2027, erreur de fait : les trois points d'écoute ne sont pas « d'un même secteur », ils sont sur trois sites différents. Trois points restent trop peu pour parler des autres.
- 1er janvier 2027, après les premiers résultats : l'écart de niveau du fond entre les heures se lit autrement. Le premier calcul comparait des heures à l'intérieur d'un point et d'un mois, avec un ou deux enregistrements par case, et donnait par point des écarts de 2 à 8 dB là où la médiane des blocs ne montrait rien. Chaque enregistrement est maintenant comparé à la médiane de son bloc (même point, même mois), puis on prend la médiane par heure. Dans la bande des tirs, à 19 h, le résultat passe de +0,3 à +0,2 dB : la conclusion est la même. Dans la bande de 2 000 à 7 000 Hz, il passe de +10,3 à +8,4 dB.
- 1er janvier 2027, après les premiers résultats : la variante des tirs coupés à 1 000 Hz est refaite à 20 dB. À 10 dB, comme prévu au départ, presque aucun tir n'est retrouvé à une fausse alarme par heure, coupé ou non : la comparaison n'y apprenait rien.
- 1er janvier 2027, après les premiers résultats : trois tableaux descriptifs ajoutés, le score des clips d'origine entiers, le nombre d'enregistrements qui portent les fausses alarmes, et les alarmes sur les points sans mélange.
- 1er janvier 2027 : à une fausse alarme par heure, plusieurs niveaux de moitié dépassent 30 dB. Un écart entre deux niveaux jamais atteints n'est pas défini ; sa part parmi les tirages est écrite dans les tableaux (colonne `indetermines`), et la nuit est aussi donnée à dix fausses alarmes par heure.
- 1er janvier 2027, erreur de fait relevée à la relecture : « 19 h (nuit toute l'année) » est inexact. À 19 h 00, le crépuscule civil (soleil à moins de 6° sous l'horizon) dure encore environ 147 jours par an à Cayenne ; à 19 h 30, il est toujours fini. Parmi les 24 fonds du soir, 5 sont dans ce crépuscule. Le tirage ne change pas. Deux calculs descriptifs s'ajoutent : le niveau du fond par demi-heure, et la comparaison avec midi séparée entre les 8 paires de 19 h 00 et les 16 de 19 h 30.
- 1er janvier 2027, à la relecture : les tirs coupés à 1 000 Hz sont donnés jeu par jeu, avec la part d'énergie de chaque jeu au-dessus de 1 000 Hz ; l'écrêtage, le témoin sans cible et les trois points sont donnés aussi pour les atèles. Aucun chiffre déjà publié ne change.
- 2 janvier 2027, après les résultats, correction d'une erreur : la savane n'a que deux séances de tir (10 et 50 m, puis 150 et 350 m), et non six ; les trois armes sont dans le même enregistrement (preuve : `scripts/sorties_birdnet/RAPPORT.md`). Les intervalles des tirs tirent maintenant ces deux séances, et la savane seule n'a plus d'intervalle. Les six lots, arme et côté, restent la façon dont les tirs à mélanger ont été choisis : les mélanges n'ont donc pas été refaits. Aucun niveau mesuré ne change, les bornes bougent peu, et les deux comparaisons prévues gardent leur lecture.
