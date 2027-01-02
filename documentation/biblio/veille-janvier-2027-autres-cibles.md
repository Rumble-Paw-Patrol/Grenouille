# Veille de janvier 2027 : tirs, pluie, kwata, autres grenouilles, peu d'exemples

Écrit le 01/01/2027. Ce texte complète l'état de l'art du 02/12/2026 (`etat-de-l-art-coups-de-feu-pluie-kwata.md`) et le recensement des jeux (`jeux-de-donnees-coups-de-feu-pluie-kwata.md`), sans les remplacer : ce qui s'y trouve n'est pas répété. Il ajoute deux sujets, les autres grenouilles du dépôt et le démarrage avec très peu d'exemples. Aucun essai n'a été lancé sur nos données et aucun jeu, son ou modèle n'a été téléchargé.

## L'essentiel

- **Kwata : une première comparaison d'outils sur le genre *Ateles*, avec peu d'exemples.** Une recherche par corrélation avec huit templates par type de cri trouve 59 % des cris, un réseau de neurones appris de zéro 31 % (Passos et al. 2026, 71 cris de test, autre espèce que le kwata). Ni Perch ni BirdNET n'y sont essayés. Il nous faut donc ce témoin à templates à côté de nos têtes.
- **Tirs : toujours aucun essai publié de notre méthode, un encodeur gelé suivi d'une tête, sur des tirs en forêt.** Aucun jeu de sons nouveau non plus : la partie « tirs » de FASD13 est un extrait du test de Yoh et al. 2024, déjà dans notre recensement. Une seule prise, celle de Yoh, suffit.
- **Pluie : un enregistreur sous les arbres n'est pas un pluviomètre.** Les auteurs de la méthode la plus proche de la nôtre l'ont admis en relecture. L'effet de la pluie sur les chants dépend aussi du délai et de l'heure.
- **Autres grenouilles : la question des classes de BirdNET 3.0 est presque fermée.** *Anomaloglossus surinamensis* n'est pas une classe. *Pristimantis espedeus* en est une, mais apprise sur moins de 3 minutes de son. *A. degranvillei* et *A. dewynteri* sont introuvables dans la taxonomie officielle, comme *A. blanci*.
- **Peu d'exemples : compter au moins 30 bons exemples et plusieurs centaines de sons de fond** pour un premier détecteur. Avec 5 à 30 exemples et autant de fonds, une étude juge le résultat inacceptable. En dessous, chercher par l'exemple et écouter.

**Limite générale.** Aucune étude trouvée ne réunit nos conditions : forêt de Guyane, cible rare, lieu jamais vu, moins de 100 exemples. Un chiffre mesuré à l'intérieur d'un même jeu est optimiste ; il est signalé comme tel.

**Une précision sur les espèces.** La commande parlait de « quatre autres Anomaloglossus ». Le dépôt en a trois (*A. degranvillei*, *A. dewynteri*, *A. surinamensis*) ; la quatrième grenouille, *espedeus*, est un *Pristimantis*.

## Ce que cela change, sujet par sujet

### Coups de feu

| Référence | Effectif et conditions | Résultat | Ce que cela change |
|---|---|---|---|
| Dhar 2026 | Belize : 35 980 extraits pour apprendre et valider ensemble, dont environ 7 190 en validation (150 tirs et 7 040 fonds, si l'auteur a gardé le découpage fourni avec le jeu) ; test : 19 tirs et 129 fonds du Vietnam | AP de 0,96 sur la seule partie validation, donc dans le même jeu | confirmer une alerte par trois capteurs est une idée à garder ; elle n'est essayée qu'en simulation |
| Oliveira et al. 2026 | Brésil, 24 enregistreurs, 1 500 ha, nombre de tirs d'essai non dit | calibre 12 détectable jusqu'à 900 m | une portée au mieux, pas un rappel ; base de sons annoncée, à surveiller |
| WCS Congo 2026 | 46 enregistreurs, 36 156 h | aucun tir | un zéro ne se lit qu'avec le rappel du détecteur |
| DRASDIC, partie « tirs » de FASD13 | 7 fichiers, 85 tirs, 38,33 h, Gabon ; un fichier réunit les enregistrements d'un même site | F1 de 0,593 avec cinq exemples du même fichier, donc du même site | pas un test hors site ; ces sons viennent du test de Yoh et al. 2024 |

Pour le zéro du Congo : avec un détecteur parfait, zéro tir en 36 156 h laisse possible, à 95 %, un tir toutes les 12 000 h d'enregistreur environ (règle de trois, tirs supposés indépendants). Avec un rappel de 0,5, la borne double. Le calcul est de nous, pas de la source.

### Pluie

- **Xavier et al. 2026**, toujours en prépublication : l'écart au « temps sec » dans la bande 0,2–0,5 kHz suit la pluie mesurée en forêt tropicale. En réponse aux relecteurs (03/11/2026), les auteurs parlent d'un capteur de la pluie « dans son milieu » et ajoutent des erreurs sur le début et la fin des averses. **Pour nous** : annoncer « pluie entendue au point d'écoute », pas des millimètres, et juger aussi le début et la fin des averses.
- **Milan et al. 2026** : exactitude de 0,92 pour trois classes de pluie en forêt amazonienne, classes ramenées à effectif égal. Chaque son est décrit par 149 mesures acoustiques, dont une partie seulement est gardée ; le nombre d'enregistrements n'est pas donné. La séparation entre apprentissage et test n'est pas donnée : chiffre à ne pas comparer aux nôtres.
- **Effet sur les animaux.** Une grenouille arboricole chante plus après la pluie des 24 h (Chirino et al. 2025). Chez la rainette de Romer, la pluie n'aide la détection qu'aux heures de chant (Sung et al. 2026). Chez un gibbon, le maximum vient 51 à 52 jours après (Owens et al. 2026). **Pour nous** : garder la pluie en cours, mais aussi son cumul sur les heures et les jours d'avant.
- **La justesse d'un détecteur change avec l'heure et l'appareil.** Chez ce même gibbon, elle va de 0,24 à 4 h à 0,98 à 6 h, et de 0,72 à 0,96 selon l'enregistreur. Une courbe d'activité peut donc montrer le détecteur autant que l'animal.

### Kwata

Passos et al. 2026, *American Journal of Primatology*. Atèle de Geoffroy au Mexique, groupes différents entre apprentissage et test.

| Outil | Exemples | Rappel | Précision |
|---|---|---|---|
| monitoR, corrélation | 8 templates par type de cri | 0,59 | 0,59 |
| Kaleidoscope Pro, groupes | 170 + 139 cris | 0,56 | 0,14 |
| Raven Pro, énergie dans une bande | aucun | 0,38 | 0,06 |
| Arbimon, corrélation | 1 template par type | 0,33 | 0,08 |
| DAS, réseau appris de zéro | 170 + 139 cris | 0,31 | 0,28 |

- **Limites.** Chaque minute du test contient un cri, donc la précision est optimiste : en usage réel, environ 5 % des alertes du détecteur de Lawson et al. 2023 étaient justes. Avec 71 cris, l'intervalle exact à 95 % du rappel de monitoR va de 0,47 à 0,71, et il est encore trop étroit, car les cris d'une même minute se ressemblent (calcul de nous).
- **Pour nous.** Ajouter un témoin à plusieurs templates, comparé aux têtes sur les mêmes lieux tenus à l'écart. Viser la présence, pas le nombre d'animaux. Des exemples pris de près n'expliquent pas bien les échecs : d'après le résumé, l'écart acoustique entre apprentissage et test est une explication faible. Les auteurs l'évoquent seulement pour DAS ; Kaleidoscope, appris sur les mêmes sons, n'est pas significativement moins bon que monitoR, et les templates de monitoR viennent eux aussi de prises de près. Des exemples publics pris de près peuvent donc servir de templates ; c'est à mesurer sur nos lieux.
- **Enregistrer aussi la nuit** : l'atèle de Geoffroy crie à toute heure (Spaan et al. 2025, 66 demi-nuits, un seul site).
- **BirdNET+ V3.0** a la classe *Ateles paniscus*, apprise sur 2,0 h. Nos exemples publics en font sans doute partie : ils ne peuvent pas juger ce modèle.
- **Pas trouvé** : une description acoustique du kwata, ni un détecteur d'atèle construit sur Perch. Un classifieur BirdNET existe pour *A. fusciceps* au Chocó (figshare 31437241, déjà recensé) : ses fausses alertes étaient nombreuses et toutes ses détections ont été vérifiées ; la fiche ne donne ni rappel ni précision.

### Autres grenouilles

| Espèce | Classe de BirdNET+ V3.0 | Son d'apprentissage | Observations sonores iNaturalist |
|---|---|---|---|
| *A. degranvillei* | espèce absente de la taxonomie | – | 0 |
| *A. dewynteri* | espèce absente de la taxonomie | – | 0 |
| *A. surinamensis* | non | 0,078 h | 1 |
| *P. espedeus* | oui | 0,046 h | 2 |

- **Le template : un premier essai, pas une solution acquise pour une espèce rare.** Au Panama (Gratwicke et al. 2026, 19 enregistreurs), la part de détections justes va de 97 % à 35 % pour sept grenouilles diurnes du même grand groupe que les *Anomaloglossus* (les Dendrobatoidea). Pour les autres espèces cherchées, le résultat est mauvais : 6 % et 5 % pour deux d'entre elles, et aucune détection juste pour cinq autres, sur 9 079 détections toutes fausses. L'une de ces cinq, *Agalychnis lemur*, a pourtant été vue sur place. Les auteurs l'expliquent par des cris simples, d'une seule note non répétée, qui demandent selon eux un modèle appris. **Pour nous** : un chant à notes répétées est un cas plus favorable, mais il faut écouter les détections avant de conclure, et un silence du template ne prouve pas l'absence. L'article ne mesure pas les chants manqués.
- **Plan de pose pour *P. espedeus*.** Courtois et al. 2016 : 35 points d'écoute, quatre sessions de trois jours. De janvier à avril, détection d'environ 0,8 par passage de 2 h, un soir ou un matin, et 0,88 le soir ; deux soirs suffisent pour 0,95. En juin, presque aucune détection. Réserve : l'article ne dit pas clairement si 0,88 porte sur les 2 h du soir ou sur le quart d'heure le plus favorable. Présence presque nulle à 130 m d'altitude, presque certaine au-dessus de 280 m.
- **Un seul passage silencieux hors saison ne prouve rien.** Entre mars et juillet, un passage d'écoute n'avait que 0,07 de chance de détecter *A. baeobatrachus* là où il était (Courtois et al. 2013, treize transects). En répétant, la chance monte : environ 0,73 à 0,80 sur les 18 à 22 passages de l'étude, si les passages sont indépendants (calcul de nous, 1 − 0,93 puissance n). Les auteurs pensent d'ailleurs avoir détecté les espèces dans la plupart des sites occupés. L'étendre aux trois autres *Anomaloglossus* est une supposition.
- **Prudence sur les noms.** Le groupe *degranvillei* compte six espèces encore sans nom : garder le lieu et l'auteur de chaque identification.

### Démarrer avec très peu d'exemples

| Exemples disponibles | Ce que disent les études | Ce que je propose |
|---|---|---|
| 1 à 5 | un seul exemple suffit à retrouver une perruche sur 9 sites sur 10, en 10 h d'écoute (Allen-Ankins et al. 2025) | recherche par l'exemple, puis écoute ; pas de chiffre de détecteur |
| 5 à 30 | résultat jugé non acceptable avec autant de fonds que d'exemples (Nguyen Chi et al. 2025) | continuer à chercher ; template comme témoin |
| environ 30, bien choisis | F1 de 0,70 avec 31 bons exemples et 390 fonds ; 104 exemples de qualité inégale font moins bien (même étude, petit test) | première tête ; trier les exemples, ajouter des fonds de nos lieux |
| plus de 200 | les réseaux affinés commencent à rattraper l'encodeur gelé (Clink et al. 2026, gibbons) | rouvrir la question, pas avant |

- **Quelques exemples lancent la recherche ; la tête, elle, est apprise sur bien plus.** Chez Dumoulin et al. 2025, un ou deux sons par classe servent à chercher, mais les têtes d'Hawaï visent 500 ou 1 000 positifs. Appliquées à d'autres années dans la même réserve, elles ont de 97 à 100 sons justes parmi les 100 meilleurs scores de chaque classe. Le rappel n'est pas mesuré, et ce n'est pas une autre région.
- **Mélanger les rares chants à des fonds variés** avant l'encodeur aide dès deux exemples par classe (Weldy et al. 2026, trois jeux d'oiseaux, résumé seul). C'est l'essai le moins cher, mais seul un test hors du lieu d'origine le jugera.
- **Ne pas se fier à l'AUC.** Avec un seul exemple, Tonitz et al. 2026 obtiennent une AUC de 0,96 et une AP de 0,37 ; avec dix, 0,98 et 0,84. L'AUC cache presque tout le progrès.
- **Découper par lieu ou par enregistrement.** Chez Frey 2026 (4 761 sons de mammifères marins, 148 bandes, prépublication, résumé seul), un tirage au hasard gonfle l'exactitude équilibrée par espèce, c'est-à-dire la moyenne des exactitudes de chaque espèce, de 26 points pour une tête sur Perch 2.0 et de 40 points pour une forêt aléatoire sur 90 descripteurs (89 % au hasard, 49 % sur des bandes jamais vues). La tête sur Perch perd donc moins et reste la meilleure sur les bandes jamais vues (69 %), mais son score au hasard trompe aussi.

## Trois essais proposés, dans l'ordre

1. **Le témoin à templates.** Le kit a déjà une corrélation avec plusieurs templates (`kit/heads/baselines.py`, `template_max`). La comparer aux têtes sur le kwata, lieux tenus à l'écart. Sans écoute nouvelle.
2. **Les tirs manqués et les fausses alarmes, hors de nos sites**, sur le test de Yoh et al. 2024 (131 enregistrements de 30 minutes, soit environ 65 h, et 138 tirs). Demande un téléchargement d'environ 3,84 Go, donc un accord. Limite importante : ces enregistrements sont tous associés à un tir, donc choisis. Le nombre de fausses alarmes par heure y décrit ces heures-là, pas une forêt ordinaire, et la précision y serait optimiste, avec environ deux tirs par heure. Pour une valeur d'usage, il faut aussi des heures tirées au hasard sur nos lieux, et écoutées.
3. **Les mélanges avec des fonds variés**, sur une cible qui a assez de lieux pour un vrai test.

Plus tard, un essai sur le terrain : rejouer un chant au haut-parleur mesure ce que le détecteur manque là où l'espèce est absente (Kimura et al. 2025). Un haut-parleur n'est pas un animal, et rejouer un chant près d'une population protégée demande un avis et peut-être une autorisation.

## Jeux qui vaudraient un téléchargement

Aucun jeu n'a été téléchargé. Un seul est conseillé ; l'autre en est un extrait :

| Jeu | Adresse | Taille | Licence | Utilité |
|---|---|---|---|---|
| Gabon, Yoh et al. 2024 (déjà recensé) | <https://zenodo.org/records/11192704> | 8,4 Go ; prise partielle d'environ 3,84 Go avec le test, voir le recensement | CC BY-NC 4.0 | **Conseillé.** 426 tirs d'apprentissage, 138 de test et 9 274 extraits sans tir (8 614 annotations), 110 sites. Tirs, test et modèle Koogu viennent de la même campagne : ce modèle ne peut pas y être jugé hors de ses sites |
| FASD13, partie « tirs » (`GS.zip`) | <https://zenodo.org/records/15843741> | 1,9 Go | CC BY-NC 4.0 | **Inutile si l'on prend le précédent** : 85 tirs et 38,33 h tirés de son test. Seuls les sites à sept tirs ou plus y sont gardés, et leurs enregistrements (environ 77 de 30 minutes) sont mis bout à bout. Ne jamais compter les deux jeux ensemble |

- **À demander plutôt qu'à télécharger** : les sons d'atèles de Passos et al. (sur demande aux auteurs, d'après l'article) ; la base de tirs du Brésil, annoncée et pas encore trouvée.
- **Pas utiles** : VOICe (44,1 Go de mélanges fabriqués, ville) ; la table Dryad de Yoh et al. (196 Mo, sans son) ; la partie gibbons de FASD13 (8,1 Go, non commerciale).

## Encodeurs

Rien qui change le choix. BirdNET+ V3.0.1 reste la dernière version trouvée, aucun successeur de Perch 2.0 n'est apparu, et les poids de MetaPerch restent introuvables au 01/01/2027. Reconnaître une grenouille sans aucun exemple progresse, mais reste trop faible pour décider seul : F1 de 0,655 sur des grenouilles d'Australie, contre 0,259 au hasard (Sims et al. 2026, résumé seul).

## Ce qui a été lu

- **Texte même, en grande partie** : Passos et al. 2026 (méthodes, résultats, presque toute la discussion). Aucun autre article n'a été lu en entier mot à mot.
- **Passages du texte** : Nguyen Chi et al. 2025, Jana et al. 2026, Owens et al. 2026 (gibbon), Lacerda et al. 2026, Courtois et al. 2013, Gratwicke et al. 2026, Dumoulin et al. 2025, et le fichier de licences de FASD13.
- **Page lue par un outil de synthèse, qui peut mal recopier un chiffre** : Xavier et al. 2026, DRASDIC, Allen-Ankins et al. 2025, Courtois et al. 2016, Tonitz et al. 2026, Soltero et al. 2025, Jean-Labadye et al. 2026, WCS Congo, fiches Zenodo et Dryad.
- **Résumé seul** : Dhar 2026, Oliveira et al. 2026, Milan et al. 2026, Sims et al. 2026, Weldy et al. 2026, Clink et al. 2026, Spaan et al. 2025, Sung et al. 2026, Chirino et al. 2025, Frey 2026, Kimura et al. 2025, Huber et al. 2026.
- **Pas pu ouvrir** : la page de l'éditeur pour Sims et al. et le texte de Chirino et al. Le protocole de suivi d'*A. blanci* mis en ligne en mai 2026 n'a été vu que dans un résultat de recherche : c'est un PDF, et il a été décidé de n'en télécharger aucun. Une exception involontaire : l'outil de lecture a enregistré une copie d'un autre PDF public, effacée aussitôt.

Le détail, source par source, est dans les notes : [tirs](notes/coups-de-feu-janvier-2027/notes.md), [pluie](notes/pluie-janvier-2027/notes.md), [kwata](notes/kwata-janvier-2027/notes.md), [autres grenouilles](notes/autres-grenouilles-janvier-2027/notes.md), [peu d'exemples](notes/peu-d-exemples-janvier-2027/notes.md).

## Méthode et limites

- Recherche du 01/01/2027, en anglais surtout, sur le moteur web, Europe PMC, Crossref, arXiv, et les interfaces de données d'iNaturalist et de BirdNET. « Pas trouvé » veut dire pas trouvé dans ces recherches.
- Plusieurs sources sont des prépublications ou des résumés de congrès, sans relecture : Xavier, Milan, Oliveira, Frey, Tonitz, Soltero, Jean-Labadye, Dumoulin.
- La taxonomie de BirdNET lue est la version « v0.6-Dec2026 ». Elle dit « V3.0 » sans préciser 3.0.1.
- Les jeux publics ne viennent pas de nos lieux. Seule une écoute humaine dira ce que valent ces méthodes en Guyane.
