# Atèles, primates, grenouilles, peu d'exemples : vérification des références (01/01/2027)

Chaque chiffre cité sur ces sujets a été comparé à une page publique d'origine quand elle s'ouvrait. Ce texte donne le résultat source par source, puis les corrections prêtes à appliquer. Aucun autre document n'a été modifié.

## L'essentiel

- **L'ampleur de la « chute de 53 % à 5 % » du détecteur d'atèle est incertaine.** Dans Lawson et al. 2023, la méthode décrit les 53 % comme une moyenne de deux classes, le cri et le fond ; la discussion les traite comme la précision du modèle. Notre calcul favorise la seconde lecture, sans la prouver. Les 5 % d'alertes justes en usage réel, eux, sont exacts.
- **« Seul détecteur d'atèle publié » est faux.** Passos et al. 2026 en essaient cinq, et un classifieur BirdNET a été appris sur *A. fusciceps* au Chocó. Notre propre recensement des jeux de données le citait déjà.
- **Ce classifieur du Chocó confirme la consigne d'écoute** : malgré un seuil de 0,99, ses fausses alertes sur l'atèle étaient nombreuses, et les auteurs ont vérifié toutes ses détections.
- **Le rappel de 0,71 sur les duos de titi laisse de côté les 64 duos les plus faibles.** Sur les 81 duos, une première version n'en trouve que 19.
- **Les chants des quatre grenouilles sont justes**, sauf un chiffre toujours sans source : 50 à 100 notes par minute, attribué à Fouquet et al. 2015.
- **Les chiffres de Courtois et al. 2016 sur *P. espedeus* ont été relus dans l'article et sont justes, mais pas l'unité que nous leur donnions.** La chance de détection vaut pour un soir ou un matin d'enregistrement de 2 h, et non pour une session de trois jours. Il manquait aussi deux points : presque rien n'est détecté en juin, et un observateur n'entend pas un mâle à plus de 15 m environ.
- **Peu d'exemples : deux phrases de nos notes disent autre chose que la source** (Tonitz, Jean-Labadye). Les chiffres repris, eux, sont justes. Une première version de cette note mettait aussi en cause la phrase sur les éléphants : à tort, le texte de l'article la confirme.

## Méthode et limites

Documents relus : `biblio.md`, l'état de l'art du 02/12/2026, la veille de janvier 2027, leurs notes sur ces sujets, les fichiers `README.md`, `cibles.yaml` et `detecteur.yaml` de Kwata, Surinamensis, Degranvillei, Dewynteri et Espedeus, et `scripts/etude_kwata/RAPPORT.md`.

Niveaux de lecture. « Texte » : le passage utile a été lu dans le texte intégral en HTML ou XML, pas l'article entier. « Résumé » : résumé de l'éditeur, de Crossref ou d'Europe PMC. « Notice » : auteurs, titre, revue, pages. « Fiche » : page du jeu de données, du code ou de l'organisme.

Verdicts. « Juste » : la source dit la même chose. « À corriger (C…) » : voir la correction de ce numéro. « Invérifiable » : la page ne s'ouvre pas, ou le chiffre n'est que dans un PDF ; cela ne veut pas dire faux. Aucun PDF n'a été ouvert, car en ouvrir un l'enregistre sur la machine.

Dans la colonne « chez nous », B désigne `biblio.md`, EA l'état de l'art, V la veille, J le recensement des jeux, NC `notes/coups-de-feu-pluie-kwata/`, NJ les notes de janvier 2027, K les fichiers de `detecteurs/Kwata/`, RK le rapport de l'étude du kwata.

Colonne « page » : l'adresse de la source. Les pages ont été rouvertes une seconde fois le 01/01/2027 et les principaux chiffres y ont été cherchés par un programme. Trouver un nombre dans une page ne prouve pas son sens : les passages qui portent une correction ont été relus. « Non relue » veut dire que le passage utile n'a pas été relu à ce second tour : le verdict repose sur la première lecture. De même, pour Passos, Nguyen Chi, Jana et Batist, seuls le résumé et la notice ont été rouverts. Les articles de PubMed Central et plusieurs résumés ont été lus par Europe PMC ou Crossref, qui donnent le même texte.

## Les 53 % et les 5 % : ce que l'on peut dire

L'article se contredit. Sa méthode dit que le rappel et la précision du test sont des moyennes non pondérées des valeurs de la classe positive et de la classe négative. Sa discussion écrit que la précision du modèle n'est que de 53 % et en déduit un grand nombre de fausses alertes. Le F1 de 62 % n'est pas décrit comme une moyenne des deux classes : il est égal à la moyenne harmonique de 75 % et 53 % (0,621).

Un calcul fait ici rend la première lecture difficile à tenir pour la précision. Le test a 189 cris et 1 886 fonds (Rizos et al. 2021, partition que Lawson et al. disent reprendre). Avec un rappel moyen de 0,75, la précision moyenne des deux classes ne peut pas descendre sous 0,58 ; avec l'autre partition publiée par la même équipe, 152 cris et 1 426 fonds, pas sous 0,587. La seconde lecture est donc la plus probable : 53 % serait la précision des cris, elle se comparerait bien aux 5 %, et c'est le rappel des cris qui changerait : environ 0,55, et non 0,75. Limite : ce calcul suppose que la partition est la même et que les 75 % sont bien une moyenne des deux classes.

Les corrections disent donc que l'ampleur de la baisse est incertaine, et non que les deux nombres ne se comparent pas. Sous la seconde lecture, la précision est divisée par 9,8 (53 % contre 5,4 %). La rareté du cri fait baisser la précision quelle que soit la lecture : c'est de l'arithmétique.

## Courtois et al. 2016 : un passage n'est pas une session

Chaque point d'écoute a été enregistré 24 fois : 4 sessions, 3 jours, un soir et un matin. Le modèle compte ces passages de 2 h un par un. Avec 0,882 de chance par soir, deux soirs donnent 0,99 et un seul ne suffit pas pour 0,95 ; avec 0,711 par matin, il faut trois matins (calcul de nous, passages supposés indépendants). Le résumé de l'article écrit lui-même « two recording sessions », d'où notre erreur. Une réserve : le texte met « 18.30–18.45 » à côté de 0,882, le quart d'heure le plus favorable ; on ne sait pas si la valeur porte sur ce quart d'heure ou sur les 2 h. Dans les deux cas, il s'agit d'un soir.

Les 15 m viennent d'un autre protocole : des personnes marchent le long de transects et comptent les mâles à l'oreille, 2 minutes par arrêt. L'article ne dit pas comment cette distance a été estimée et ne donne aucune portée pour l'enregistreur.

## Atèles

| Affirmation | Chez nous | Ce que dit la source | Page | Lecture | Verdict |
|---|---|---|---|---|---|
| Lawson et al. 2023 : précision de 53 % au test, 5 % en déploiement | B, EA, V, J, K, NC | 5 % exact ; 53 % décrit comme une moyenne des deux classes dans la méthode, comme la précision du modèle dans la discussion | <https://pmc.ncbi.nlm.nih.gov/articles/PMC10015327/> | texte | à corriger (C1 à C15) |
| Lawson : 2 977 vrais positifs, 52 248 faux, soit 5,4 % | B, EA, K, RK | identique ; le pourcentage est notre calcul | <https://pmc.ncbi.nlm.nih.gov/articles/PMC10015327/> | texte | juste |
| Lawson : 35 805 h, 315 ou 341 sites | B, EA, J, NC | 341 sites, dont 26 en panne ; 35 805 h est la durée prévue, 341 × 105 h. Bevan et al. 2025 comptent 26 411 h | <https://pmc.ncbi.nlm.nih.gov/articles/PMC10015327/> ; <https://doi.org/10.1101/2025.06.02.657416> | texte ; résumé pour Bevan | à corriger (C1, C28, C49, C50) |
| Lawson : plus de 80 % de hennissements, 13 types de cris, trois plages horaires, huit semaines de vérification, absence sous 80 % de couvert et à moins d'1 km des routes | EA, K, NC | identique ; les huit semaines comprennent le passage du détecteur | <https://pmc.ncbi.nlm.nih.gov/articles/PMC10015327/> | texte | juste |
| Seul détecteur publié du genre | B, EA, K, RK, NC | faux : Passos et al. 2026, Hutschenreiter et al. 2022, classifieur BirdNET du Chocó | <https://doi.org/10.1002/ajp.70234> ; <https://pmc.ncbi.nlm.nih.gov/articles/PMC10015327/> ; <https://doi.org/10.6084/m9.figshare.31437241> | texte ; notice ; fiche | à corriger (C16 à C23) |
| Aucun détecteur d'atèle sur BirdNET | V, NJ | il en existe un pour *A. fusciceps* : extraits de 3 s, BirdNET-Analyzer, seuil de 0,99 ; rappel et précision absents de la fiche | <https://doi.org/10.6084/m9.figshare.31437241> | fiche | à corriger (C20, C21) |
| 591 hennissements, seuls positifs pris par des enregistreurs | RK | Passos et al. ont 72 cris d'apprentissage et 71 de test venus d'enregistreurs | <https://doi.org/10.1002/ajp.70234> (non relue) | texte | à corriger (C24) |
| Passos et al. 2026 : 52 minutes, 71 cris, tableau des cinq outils, 170 + 139 exemples | B, V, NJ | identique ; un cri dans chaque minute, groupes d'animaux différents | <https://doi.org/10.1002/ajp.70234> | texte | juste |
| Rizos et al. 2021 : 591 cris, 366 fichiers, 600 h, 13 sites | B, EA, K, RK | repris à l'identique par Lawson et al. ; auteurs et pages 471-475 exacts | <https://www.isca-archive.org/interspeech_2021/rizos21_interspeech.html> (non relue) ; <https://pmc.ncbi.nlm.nih.gov/articles/PMC10015327/> | texte de Lawson, notice | juste |
| Rizos : AU-PR de 0,72 et 0,76, CNN14, VGG16 | B, EA | tableau dans un PDF | <https://www.isca-archive.org/interspeech_2021/rizos21_interspeech.html> (non relue) | – | invérifiable |
| Ordóñez-Gómez et al. 2019 : 566 cris, 35 adultes, moins de 20 m, échanges surtout à moins de 40 m, cris plus graves des isolés | EA, K | identique | <https://journals.plos.org/plosone/article?id=10.1371/journal.pone.0213914> | texte | juste |
| Ordóñez-Gómez : 0,3-5,3 kHz et 0,4-3,5 s | EA, K | valeurs « environ », données pour définir le cri et non comme résultat de mesure | <https://journals.plos.org/plosone/article?id=10.1371/journal.pone.0213914> (non relue) | texte | à préciser (C25) |
| Ordóñez-Gómez : écart de 1,87 ± 1,43 s | K | écart entre débuts de cris, qui sert à définir un échange | <https://journals.plos.org/plosone/article?id=10.1371/journal.pone.0213914> | texte | juste |
| Chapitre de synthèse sur le hennissement | EA | auteur : Ramos-Fernández, 2008, p. 220-235 ; Campbell dirige le livre | <https://doi.org/10.1017/CBO9780511721915.008> | notice | à corriger (C26) |
| Aucun rythme d'émission publié pour le genre | EA, K | vrai pour *A. paniscus* dans nos recherches ; faux pour *A. geoffroyi* | <https://doi.org/10.1002/ajp.70234> (non relue) ; <https://doi.org/10.1007/s10329-025-01227-y> | texte de Passos, résumé de Spaan | à corriger (C27, C31, C32, C47) |
| Spaan et al. 2025 : 66 demi-nuits, activité à toute heure | B, V | identique ; paru dans Primates 67(1) : 77-87, 2026 | <https://doi.org/10.1007/s10329-025-01227-y> | résumé | juste |
| Oliveira et Ades 2004 : cris forts, aucune mesure | EA | la référence existe (Anais da Academia Brasileira de Ciências) ; texte en PDF | <https://www.redalyc.org/pdf/327/32776231.pdf> (non relue) | notice | invérifiable |
| de Thoisy et al. 2009 : 132 prélevés pour 40, 85 à 97 % de femelles, 8,7 % de densité | EA | PDF | <https://kwata.net/wp-content/uploads/2024/05/2009_Impacts-of-subsistence-game-hunting.pdf> (non relue) | – | invérifiable |
| BirdNET+ V3.0 : *A. paniscus*, 2,0 h de sons | V | 2,018 h ; *A. geoffroyi*, 1,758 h | <https://birdnet.cornell.edu/taxonomy/species/Ateles%20paniscus> (non relue) | fiche | juste |
| iNaturalist : 7 sons d'*A. paniscus*, 117 pour le genre | EA | 7 au 01/01/2027, et 120 pour le genre | <https://api.inaturalist.org/v1/observations?taxon_name=Ateles%20paniscus&sounds=true> (non relue) | fiche | juste à sa date |

## Autres primates

| Affirmation | Chez nous | Ce que dit la source | Page | Lecture | Verdict |
|---|---|---|---|---|---|
| van Kuijk et al. 2023 : précision 0,75, rappel 0,71, sur 81 duos | EA, NC | 12 duos sur 17, les 64 plus faibles étant écartés ; 19 sur 81 pour la première version. La discussion donne 0,67 de précision | <https://www.frontiersin.org/journals/ecology-and-evolution/articles/10.3389/fevo.2023.1173722/full> | texte | à corriger (C29, C30, C48, C51, C52) |
| do Nascimento et al. 2021 : rappel 42 %, précision 100 %, 146 séquences, 720 h, 6 enregistreurs | EA | identique | <https://www.mdpi.com/1424-2818/13/11/566> | texte | juste |
| Clink et al. 2023 : F1 de 0,70 avec 40 cris, plateau au-delà de 160 | EA | identique dans le texte ; son tableau écrit 0,68 ± 0,22 | <https://www.frontiersin.org/journals/ecology-and-evolution/articles/10.3389/fevo.2023.1071640/full> | texte | juste |
| Clink et al. 2024, paru en 2026 (AJP 88(3) e70127) : 118 extraits et 5 684 fonds, F1 de 0,83 contre 0,71, seuil de 200 exemples | B, EA, V | identique ; le titre publié diffère de la prépublication | <https://www.biorxiv.org/content/10.1101/2024.08.17.608420> (non relue) ; <https://doi.org/10.1002/ajp.70127> | texte de la prépublication | juste |
| Clink et al. 2025 : F1 de 0,78 et 0,82 sur réseaux étendus | EA | identique ; ce sont des F1 au meilleur seuil | <https://pmc.ncbi.nlm.nih.gov/articles/PMC12259389> | texte | juste |
| Colonna et al. 2025 : rappel 0,31 sur un autre site | EA | identique ; 82 cris d'apprentissage | <https://www.biorxiv.org/content/10.1101/2025.10.11.681843v1.full> | texte | juste |
| Batist et al. 2024 : rappel 0,94, F1 0,70 | NC | identique | <https://doi.org/10.1002/ajp.23599> | résumé | juste |
| Batist : précision de 88-91 % puis 23 % | EA | PDF | <https://jeantetlorene.github.io/assets/pdf/batistetal2024.pdf> (non relue) | – | invérifiable |
| Bowler et al. 2025 : 356 vrais cris sur 100 321, 80 h d'écoute | EA | identique | <https://www.biorxiv.org/content/10.1101/2025.02.10.637398.full> | texte | juste |
| Pérez-Granados et Schuchmann 2021 : 89,2 % | EA | 89 % | <https://doi.org/10.1002/ajp.23241> | résumé | juste |
| Dubus et al. 2026 : AP de Perch v2 de 0,477, 0,515 et 0,117 ; réseau affiné, 0,934 à 0,986 ; 1 200 minutes, 20 enregistreurs, deux ans plus tard | EA | identique | <https://arxiv.org/html/2604.08087> | texte | juste |
| Perch 2.0, gibbons : 0,516, 0,452 et 0,146 | EA | identique (0,515 et 0,406 pour l'autre variante de Perch 2.0) | <https://arxiv.org/html/2508.04665v2> | texte | juste |
| probeBench, gibbons : 0,765, 0,801, 0,919, 0,909 ; moyenne 0,787 | EA | identique | <https://github.com/birdnet-team/probeBench> | fiche | juste |
| NatureLM-audio : F1 de 0,005 et 0,018 | EA | identique | <https://arxiv.org/html/2411.07186v2> | texte | juste |
| Owens et al. 2026, gibbon : précision de 0,24 à 4 h, 0,98 à 6 h, 0,72 à 0,96 selon l'appareil ; 51-52 jours après la pluie | V | identique | <https://doi.org/10.1002/ece3.73717> | texte | juste |
| Ferrario et al. 2026 : BirdNET réentraîné, précision et rappel d'environ 0,90 pour deux lémuriens | NJ | « ∼90 % » pour la précision, le rappel et l'exactitude des deux espèces | <https://doi.org/10.1111/1749-4877.70094> | résumé | juste |
| de Lacerda et al. 2026 : 48 h par mois, 7 mois, 5 sites ; 2 cris sur 4 et 14 sur 31 | NJ | identique ; aussi 8 sur 13 et 6 sur 27 pour les deux autres primates | <https://doi.org/10.1007/s10329-026-01280-1> | résumé | juste |
| Clink et Tasirin 2026 : environ 520 h, toutes les détections relues, modèle d'occupation | NJ | identique | <https://doi.org/10.32942/x2dt0m> | résumé | juste |
| Schneider et al. 2026 : 19 réseaux, quatre jeux, aucun ne gagne partout | NJ | identique ; YOLO26 a le meilleur rang moyen | <https://doi.org/10.32942/x2s98w> | résumé | juste |
| Bevan et al. 2025 : 26 411 h, 341 sites, 2 977 cris d'atèles | NJ | identique | <https://doi.org/10.1101/2025.06.02.657416> | résumé | juste |
| Dufourq et al. 2021 (22 min d'écoute, 72 h) et 2022 (F1 de 0,8 avec 25 exemples) ; Heinicke et al. 2015 | EA, NC | références exactes ; chiffres non retrouvés hors PDF ou accès payant | liens dans `primates_methodes.md`, non relus | notice | invérifiable |

## Grenouilles

| Affirmation | Chez nous | Ce que dit la source | Page | Lecture | Verdict |
|---|---|---|---|---|---|
| Fouquet et al. 2018 : chants d'*A. surinamensis* (n = 20), *A. degranvillei* (n = 2), *A. dewynteri* (n = 3) et *A. blanci* (n = 6) | README et `cibles.yaml` | identique ; l'unité « s » au lieu de « kHz » pour *A. degranvillei* est bien une erreur de la source | <https://zenodo.org/records/5987733> ; <https://zenodo.org/records/5987735> | texte des descriptions (Zenodo) | juste |
| *A. degranvillei* et *A. dewynteri* en danger critique | README | confirmé | <https://api.gbif.org/v1/species/2426230/iucnRedListCategory> ; <https://api.gbif.org/v1/species/9717423/iucnRedListCategory> | fiche GBIF | juste |
| Fouquet et al. 2015 : 50 à 100 notes par minute | `cibles.yaml`, `detecteur.yaml`, README | l'article décrit deux espèces nouvelles du Brésil ; rien sur ces chants dans le résumé. DOI : 10.11646/zootaxa.3926.2.2 | <https://doi.org/10.11646/zootaxa.3926.2.2> | résumé | invérifiable, à préciser (C36, C37, C53) |
| Fouquet, Vidal et Dewynter 2019 : pas de différence nette entre populations | README | identique | <https://zenodo.org/records/3729324> | texte (Zenodo) | juste |
| Fouquet et al. 2013 : chant, heures, saison et altitudes de *P. espedeus* | README, `cibles.yaml` | identique | <https://zenodo.org/records/5621966> | texte (Zenodo) | juste |
| Courtois et al. 2016 : 35 points, quatre sessions de trois jours, 0 à 130 m et 1 au-dessus de 280 m | B, V, NJ, README d'Espedeus | identique | <https://doi.org/10.1017/S0030605315000083> | texte | juste |
| Courtois et al. 2016 : détection de 0,8 « par session », deux « sessions » pour 0,95 | B, V, NJ, README d'Espedeus | erreur d'unité chez nous : l'unité est le passage de 2 h, un soir ou un matin ; les 0,95 viennent de deux soirs à 0,882 | <https://doi.org/10.1017/S0030605315000083> | texte | à corriger (C34, C43 à C45) |
| Courtois et al. 2016 : 0,88 au crépuscule et 0,71 à l'aube | V, NJ, README d'Espedeus | 0,882 et 0,711, de janvier à avril ; presque zéro en juin, ce que nous ne disions pas | <https://doi.org/10.1017/S0030605315000083> | texte | juste, à compléter (C34, C43 à C45) |
| Courtois et al. 2016 : portée | absente | 15 m au plus à l'oreille, pour des comptages à pied ; aucune portée donnée pour l'enregistreur | <https://doi.org/10.1017/S0030605315000083> | texte | à ajouter (C35) |
| Courtois et al. 2013 : détection de 0,07 par passage, treize transects | V, NJ | identique | <https://doi.org/10.1371/journal.pone.0067486> | texte | juste |
| Gratwicke et al. 2026 : 97 % à 35 %, 6 % et 5 %, cinq espèces sans détection juste sur 9 079 | V, NJ | identique | <https://www.frontiersin.org/articles/10.3389/famrs.2025.1736880/full> | texte | juste |
| Six espèces sans nom dans le groupe *degranvillei*, 32 espèces nommées | V, NJ | identique | <https://amphibiansoftheworld.amnh.org/Amphibia/Anura/Dendrobatoidea/Aromobatidae/Anomaloglossinae/Anomaloglossus> | fiche ASW | juste |
| Classes et durées de BirdNET+ V3.0, sons iNaturalist | V | identique : 0,078 h pour *A. surinamensis*, 0,046 h pour *P. espedeus* ; 1, 0, 0 et 2 observations | <https://birdnet.cornell.edu/taxonomy/api/species/> (non relue) | fiche | juste |
| « Transfer learning outperforms other methods… » | B | auteurs et DOI manquaient : Syunkova et al., volume 92, 103427 | <https://doi.org/10.1016/j.ecoinf.2025.103427> | notice | à compléter (C38) |
| Huber et al. 2026 : 3 200 détections, 139 985 enregistrements | NJ | notice exacte ; chiffres non relus | <https://doi.org/10.1016/j.ecoinf.2026.103764> | notice | invérifiable ici |
| Mainardi et al. 2026 : grenouille diurne de ruisseau, chante moins quand il fait chaud | NJ | identique ; l'effet des ultraviolets va dans les deux sens | <https://doi.org/10.6620/zs.2026.65-22> | résumé | juste |
| Ulloa et al. 2019 : la pluie annonce la reproduction explosive ; dix épisodes, tous prédits, 9,6 % de faux positifs | EA, B, NC | identique ; les 9,6 % sont mesurés sur des observations laissées de côté à l'apprentissage (« out-of-the-bag ») ; deux épisodes par mare sur cinq mares. Pluie des 24 h et surtout cumul de 48 à 72 h dans le texte, des 48 h dans le résumé | <https://pmc.ncbi.nlm.nih.gov/articles/PMC6639928/> | texte | juste |

## Peu d'exemples

| Affirmation | Chez nous | Ce que dit la source | Page | Lecture | Verdict |
|---|---|---|---|---|---|
| Allen-Ankins et al. 2025 : 9 sites sur 10, 360 000 h, 63 sites sur 76, 16 classes de grenouilles pour 67 exemples | B, V, NJ | identique ; les 10 h comprennent des écoutes de plus que la seule recherche de présence | <https://www.frontiersin.org/articles/10.3389/fevo.2024.1409407/full> | texte | juste |
| Dumoulin et al. 2025 : 2,5 s contre 109 s, 97 à 100 justes sur 100 | B, V, NJ | identique ; l'écart entre « 0,81 » et 0,826 est bien dans l'article | <https://arxiv.org/html/2505.03071v4> | texte | juste |
| Nguyen Chi et al. 2025 : 31 exemples et 390 fonds, F1 de 0,70 ; 5 à 30 exemples et autant de fonds, insuffisant | B, V, NJ | identique. La comparaison entre 31 et 104 exemples est faite sur la validation, pas sur le test | <https://doi.org/10.1098/rstb.2024.0056> | texte | juste |
| Owens, Wood et al. 2026, perruche : 553 cris, AP de 0,949, 48 points, 60 h | NJ | identique | <https://www.biorxiv.org/content/10.64898/2026.06.01.729442v1.full> | texte | juste |
| Jana et al. 2026 : 36 cris, 7 cris de test, 4 fausses alertes sur 83 | NJ | identique | <https://doi.org/10.1002/ece3.74335> | texte | juste |
| Tonitz et al. 2026 : 0,96 et 0,37 avec un exemple, 0,98 et 0,84 avec dix | B, V, NJ | identique | <https://arxiv.org/html/2610.29572v1> | texte | juste |
| Tonitz : les exemples viennent de l'enregistrement de test | NJ | faux : ils viennent de deux autres enregistrements du même lieu | <https://arxiv.org/html/2610.29572v1> | texte | à corriger (C39) |
| Jean-Labadye et al. 2026 : 0,139 contre 0,062 | NJ | identique | <https://arxiv.org/html/2610.33068> | texte | juste |
| Jean-Labadye : le mélange de niveaux est le meilleur compromis | NJ | gain moyen de 0,022 dans le texte, aucun gain d'ensemble dans le résumé ; pour esp-effnet, 0,105 contre 0,094 sur les cris faibles et 0,382 contre 0,421 sur les forts, face à une tête apprise sur des cris forts ; 0,115 sur les faibles avec une tête apprise sur des faibles | <https://arxiv.org/html/2610.33068> | texte | à corriger (C40) |
| Soltero et al. 2025 : 30 cris, 1 000 paysages, AUC de 0,92 ; 0,85 avec un seul ; arrêt choisi sur le test | NJ | identique | <https://arxiv.org/html/2507.16235v1> | texte | juste |
| DRASDIC : 116 M de paramètres, 8 800 h, F1 de 0,645, 0,593, 0,144 et 0,445 | NJ | identique | <https://arxiv.org/html/2503.00296v2> | texte | juste |
| AnimalCLAP : 21 à 28 % sur 300 espèces | NJ | identique | <https://arxiv.org/html/2603.22053> | texte | juste |
| Marincione et al. 2025 : 0,09 à 0,28 sur des familles jamais vues | NJ | identique | <https://arxiv.org/html/2511.05171> | texte | juste |
| Éléphants : AP de Perch 2.0 nettement sous celle d'un réseau dédié | NJ | le texte dit que ce réseau garde une nette avance en AP ; son tableau ne donne pas cette AP. Les AUC sont proches : 0,849 contre 0,871 et 0,936 contre 0,957 | <https://arxiv.org/html/2605.00225> | texte | juste, à préciser (C41) |
| Orques : 0,958 contre 0,933 | NJ | identique | <https://arxiv.org/html/2609.01792> | texte | juste |
| Leung et al. 2025 | NJ | DOI manquant | <https://doi.org/10.1016/j.ecoinf.2025.103172> | résumé | à compléter (C42) |
| Burns et al. 2025 : Perch 2.0 au-dessus des autres | NJ | « dans la plupart des cas », d'après le résumé | <https://arxiv.org/abs/2512.03219> | résumé, passages | juste |
| Weldy et al. 2026 : utile dès deux exemples par classe, trois jeux d'oiseaux | B, V, NJ | identique | <https://doi.org/10.1111/2041-210X.70089> | résumé | juste |
| Sims et al. 2026 : F1 de 0,655 et 0,641, contre 0,259 au hasard | B, V, NJ | 65,54 %, 64,14 % et 25,9 % | <https://doi.org/10.1111/2041-210x.70384> | résumé | juste |
| De Silva et Banks-Leite 2026 : 3 880 h, quinze sons, cinq rattachés à une espèce | NJ | identique | <https://doi.org/10.32942/x24m5z> | résumé | juste |
| Hoefer et al. 2026 : 300 000 h, 34 grenouilles, 48 % d'espèces de plus, moins sur 28 jours | NJ | identique | <https://doi.org/10.32942/x2b361> | résumé | juste |
| Frey 2026 : 4 761 sons, 148 bandes, de 89 à 49 % et de 97 à 74 %, 69 % pour Perch | B, V, NJ | identique | <https://doi.org/10.32942/x2p68x> | résumé | juste |
| Kimura et al. 2025 : appris sur une île, essayé sur une autre au haut-parleur, une nuit manquée | B, V, NJ | identique | <https://doi.org/10.1007/s10530-025-03553-0> | résumé | juste |
| Fortune et al. 2026 : 995 détections écoutées sur 8 940 h | NJ | identique | <https://doi.org/10.64898/2026.09.06.749699> | résumé | juste |
| O'Malley et al. 2026 : deux grenouilles, onze mares, erreur de 4 à 10 fois | NJ | identique | <https://doi.org/10.22541/authorea.15012464/v1> | résumé | juste |
| Provete et al. 2026 : courbe juste en moyenne, fausse certains mois | NJ | identique | <https://doi.org/10.32942/x2h99s> | résumé | juste |
| Gong et al. 2026 : 0,241, 0,215 et 0,296 ; perte de 0,071 | B | identique | <https://arxiv.org/html/2610.09737v2> | texte | juste |
| Isupova et al. 2026 : AP de 0,556, 0,439 et 0,189 | B | identique | <https://arxiv.org/html/2606.13236> | texte | juste |
| Kumar et al. 2022 : dix jeux, environ 2 points gagnés et 7 perdus | B | identique | <https://arxiv.org/abs/2202.10054> | résumé | juste |
| McEwen et al. 2026, BioDCASE : 0,401, 0,408, 0,464 et 0,507 pour 500 extraits | B | identique | <https://arxiv.org/html/2609.15255> | texte | juste |
| McEwen, Zhang et Stowell 2026 : 164 études ; ces écoutes ne servent ni à valider ni à régler un seuil | B | identique | <https://arxiv.org/html/2609.27409> | texte | juste |
| Kurinchi-Vendhan et Beery 2026 : pour une classe rare, le blocage est de la trouver | B | identique | <https://arxiv.org/abs/2606.03821> | résumé | juste |
| Blanchard, Lee et Scott 2010, JMLR 11 | RK | référence exacte ; formule non relue | <https://www.jmlr.org/papers/v11/blanchard10a.html> | notice | référence juste |
| Wilson 1927, JASA 22 | RK | référence exacte ; formule non relue | <https://doi.org/10.1080/01621459.1927.10502953> | notice | référence juste |
| Kish 1965, *Survey Sampling* | RK | livre non lu, connu par une source secondaire | <https://en.wikipedia.org/wiki/Design_effect> (non relue) | notice | référence juste |
| Donner 1986, corrélation intra-groupe | RK | référence exacte ; formule non relue | <https://doi.org/10.2307/1403259> | notice | référence juste |

## Travaux vus en route et absents de notre bibliographie

Aucun n'a été lu au-delà de la notice ou du résumé. Ils sont à ajouter seulement si Léonard le souhaite.

- Rizos et al. 2024, *Patterns* 5(3), 100932 : suite du détecteur d'Osa.
- Cissello et al. 2026, *Bioacoustics*, <https://doi.org/10.1080/09524622.2026.2751189> : atèles.
- Ordóñez-Gómez et al. 2023, *American Journal of Primatology* 85(8), e23508 : 382 cris de 27 atèles.
- Spaan et al. 2026, *Biodiversity and Conservation* 35(8), 190 : atèles.

## Ce qui n'a pas été contrôlé

- **Morehead et al. 2019 (98 % puis environ 12 %, repris dans C6)** : chiffres jugés invérifiables, car en PDF, par la vérification voisine sur les tirs et la pluie.
- **Textes disponibles seulement en PDF ou en accès payant** : Rizos et al. 2021 (tableau de scores), Oliveira et Ades 2004, de Thoisy et al. 2009, Hutschenreiter et al. 2022, Dufourq et al. 2021 et 2022, Batist et al. 2024 (précision par enregistreur).
- **Pages non ouvertes ou non relues** : Huber et al. 2026 (chiffres), la version parue de Briseño-Jaramillo et al. 2022 (<https://doi.org/10.1098/rstb.2021.0309> : résumé seul, sans rythme chiffré), la bande de 2 à 6 kHz attribuée à Nagle et al. 2023 et l'année de l'évaluation UICN d'*A. degranvillei*.
- **Sources secondaires de `primates_methodes.md`** qui ne sont reprises dans aucun autre document : pas toutes vérifiées.

## Corrections prêtes à appliquer

Il y en a 48, dont 46 ici. Chaque texte actuel a été retrouvé une seule fois dans son fichier le 01/01/2027, et toutes s'appliquent ensemble sans se gêner. Les numéros de ligne sont ceux de ce jour. C14 et C15 portent sur deux documents du dépôt interne et n'apparaissent pas ici.

C7, C17, C18, C34 et C43 ne sont plus à faire : un autre travail du même jour a déjà mis ces passages en accord avec la source, avec d'autres mots. Leurs numéros restent cités dans les tableaux. C12, C13, C16, C19 et C35 ont été récrites sur le nouveau texte.

### Précision de 53 % puis 5 % (Lawson et al. 2023)

**C1.** `documentation/biblio/biblio.md`, ligne 110. Texte actuel, puis texte proposé :

```text
sur 35 805 h : précision de 53 % sur les sites de test, environ 5 % en déploiement (2 977 vrais positifs pour 52 248 faux), tout vérifié à l'oreille. → la précision s'effondre à la prévalence réelle :
```

```text
sur 341 sites, dont 26 en panne (35 805 h prévues ; 26 411 h d'après Bevan et al. 2025, même équipe) : précision de 53 % annoncée sur les sites de test ; en déploiement, environ 5 % des alertes étaient justes (2 977 vrais positifs pour 52 248 faux), tout vérifié à l'oreille. L'ampleur de la baisse est incertaine, car l'article se contredit : sa méthode décrit les 53 % comme une moyenne des deux classes, cri et fond, sa discussion les traite comme la précision du modèle. → une alerte est rarement juste quand le cri est rare :
```

**C2.** `documentation/biblio/etat-de-l-art-coups-de-feu-pluie-kwata.md`, ligne 3. Texte actuel, puis texte proposé :

```text
 ; précision du détecteur de cris d'*Ateles geoffroyi* 53 % sur trois sites de test, environ 5 % en déploiement ; seuils de pluie
```

```text
 ; seuils de pluie
```

**C3.** `documentation/biblio/etat-de-l-art-coups-de-feu-pluie-kwata.md`, ligne 93. Texte actuel, puis texte proposé :

```text
Au seuil de 0,5, il donne sur les trois sites de test un rappel moyen non pondéré de 75 %, une précision de 53 % et un F1 de 62 %, mais en déploiement il a produit
```

```text
Au seuil de 0,5, les auteurs donnent sur les trois sites de test un rappel de 75 % et une précision de 53 %, que leur méthode décrit comme des moyennes non pondérées des deux classes, cri et fond, et un F1 de 62 %. En déploiement, le détecteur a produit
```

**C4.** `documentation/biblio/etat-de-l-art-coups-de-feu-pluie-kwata.md`, ligne 93. Texte actuel, puis texte proposé :

```text
La chute de 53 % à 5 % s'explique par la prévalence : environ 9 % de positifs dans le test, beaucoup moins dans 15 h d'enregistrement quotidien.
```

```text
L'ampleur de la chute de 53 % à 5 % est incertaine, car l'article se contredit : sa méthode décrit une moyenne des deux classes, sa discussion traite 53 % comme la précision du modèle. La seconde lecture est la plus probable d'après un calcul fait ici, si la partition est celle de Rizos et al. 2021 ; le rappel des cris serait alors d'environ 0,55 et non 0,75. Dans tous les cas, la rareté du cri fait baisser la précision : environ 9 % de positifs dans le test, beaucoup moins dans 15 h d'enregistrement quotidien.
```

**C5.** `documentation/biblio/etat-de-l-art-coups-de-feu-pluie-kwata.md`, ligne 165. Texte actuel, puis texte proposé :

```text
| précision 53 % (3 sites de test, 189 positifs) |
```

```text
| précision 53 % (3 sites de test, 189 positifs) ; précision des cris ou moyenne des deux classes, l'article se contredit |
```

**C6.** `documentation/biblio/etat-de-l-art-coups-de-feu-pluie-kwata.md`, ligne 184. Texte actuel, puis texte proposé :

```text
à un facteur dix dans le pire (précision du détecteur de hennissements, 53 % puis 5 %)
```

```text
à un facteur huit à dix dans les pires (rappel des tirs de Morehead et al. 2019, 98 % puis environ 12 % au stand de tir, chiffre non relu à la source ; précision du détecteur de hennissements, 53 % puis 5 %, si 53 % est bien la précision des cris, lecture la plus probable : voir la partie 3)
```

**C8.** `documentation/biblio/veille-janvier-2027-autres-cibles.md`, ligne 49. Texte actuel, puis texte proposé :

```text
donc la précision est optimiste : chez Lawson et al. 2023, elle tombait de 53 % à 5 % en vrai.
```

```text
donc la précision est optimiste : en usage réel, environ 5 % des alertes du détecteur de Lawson et al. 2023 étaient justes.
```

**C9.** `documentation/biblio/jeux-de-donnees-coups-de-feu-pluie-kwata.md`, ligne 127. Texte actuel, puis texte proposé :

```text
Repères de méthode : rappel 75 %, précision 53 %, F1 62 % au seuil 0,5
```

```text
Repères de méthode : rappel 75 % et précision 53 % (moyennes des deux classes d'après la méthode de l'article, que sa discussion contredit pour la précision), F1 62 % au seuil 0,5
```

**C10.** `documentation/biblio/notes/coups-de-feu-pluie-kwata/kwata_ateles.md`, ligne 104. Texte actuel, puis texte proposé :

```text
unweighted average recall 75%, precision 53%, F1 62%. Occupancy-model
```

```text
recall 75% and precision 53%, which the methods section describes as unweighted averages over the positive and negative classes (the discussion treats 53% as the model's precision), and F1 62%. Occupancy-model
```

**C11.** `documentation/biblio/notes/coups-de-feu-pluie-kwata/kwata_ateles.md`, ligne 126. Texte actuel, puis texte proposé :

```text
, against the 53% test-set precision. That is my calculation. It illustrates how test precision collapses once positives become rare in 24-h data.
```

```text
, against a reported 53% test-set precision. That is my calculation. The size of the drop is uncertain because the article contradicts itself: its methods describe the 53% as an average over both classes, its discussion treats it as the model's precision. Rarer positives in 24-h data lower precision in either case.
```

**C12.** `detecteurs/Kwata/README.md`, ligne 83. Texte actuel, puis texte proposé :

```text
Le seul détecteur d'Ateles dont nous connaissons la précision en déploiement, appris sur A. geoffroyi, passe de 53 % sur trois sites de test à environ 5 % sur le terrain (Lawson et al. 2023) : prévoir l'écoute de chaque positif.
```

```text
En déploiement, environ 5 % des alertes du détecteur d'A. geoffroyi de Lawson et al. 2023 étaient justes, et le classifieur BirdNET essayé sur A. fusciceps au Chocó donnait aussi beaucoup de fausses alertes (figshare 31437241) : prévoir l'écoute de chaque positif.
```

**C13.** `detecteurs/Kwata/detecteur.yaml`, ligne 59. Texte actuel, puis texte proposé :

```text
un détecteur d'A. geoffroyi a une
  # précision de 53 % sur des sites de test et d'environ 5 % en déploiement (Lawson et al. 2023).
```

```text
environ 5 % des alertes d'un
  # détecteur d'A. geoffroyi étaient justes en déploiement (Lawson et al. 2023).
```

### « Seul détecteur d'atèle » et détecteurs oubliés

**C16.** `documentation/biblio/biblio.md`, ligne 109. Texte actuel, puis texte proposé :

```text
(autres outils : Passos et al. 2026) ;
```

```text
(autres outils : Passos et al. 2026, et un classifieur BirdNET au Chocó, figshare 31437241) ;
```

**C19.** `documentation/biblio/etat-de-l-art-coups-de-feu-pluie-kwata.md`, ligne 93. Texte actuel, puis texte proposé :

```text
Le détecteur d'*Ateles* le plus étudié vient de l'Imperial College.
```

```text
Le détecteur d'*Ateles* le plus étudié vient de l'Imperial College ; un classifieur BirdNET a aussi été appris pour *A. fusciceps* au Chocó, avec un seuil de 0,99, beaucoup de fausses alertes et une vérification de toutes les détections ([figshare 31437241](https://doi.org/10.6084/m9.figshare.31437241)).
```

**C20.** `documentation/biblio/veille-janvier-2027-autres-cibles.md`, ligne 53. Texte actuel, puis texte proposé :

```text
une description acoustique du kwata, ni un détecteur d'atèle construit sur Perch ou BirdNET.
```

```text
une description acoustique du kwata, ni un détecteur d'atèle construit sur Perch. Un classifieur BirdNET existe pour *A. fusciceps* au Chocó (figshare 31437241, déjà recensé) : ses fausses alertes étaient nombreuses et toutes ses détections ont été vérifiées ; la fiche ne donne ni rappel ni précision.
```

**C21.** `documentation/biblio/notes/kwata-janvier-2027/notes.md`, ligne 47. Texte actuel, puis texte proposé :

```text
un détecteur d'*Ateles* évalué avec Perch ou BirdNET ;
```

```text
un détecteur d'*Ateles* construit sur Perch, ou un classifieur BirdNET dont le rappel et la précision soient publiés (celui du Chocó, figshare 31437241, ne les donne pas sur sa fiche) ;
```

**C22.** `documentation/biblio/notes/coups-de-feu-pluie-kwata/kwata_ateles.md`, ligne 67. Texte actuel, puis texte proposé :

```text
One detector line exists for the genus: the Imperial College whinny detector
```

```text
The most studied detector for the genus (others: Passos et al. 2026; a custom BirdNET classifier for A. fusciceps, figshare 31437241) is the Imperial College whinny detector
```

**C23.** `scripts/etude_kwata/RAPPORT.md`, ligne 118. Texte actuel, puis texte proposé :

```text
pour le seul détecteur d'atèle existant, dont
```

```text
pour le détecteur d'atèle le plus étudié, dont
```

**C24.** `scripts/etude_kwata/RAPPORT.md`, ligne 135. Texte actuel, puis texte proposé :

```text
591 hennissements, seuls positifs d'atèle pris par des enregistreurs automatiques |
```

```text
591 hennissements pris par des enregistreurs automatiques ; Passos et al. 2026 en ont aussi (72 d'apprentissage et 71 de test, sur demande) |
```

### Autres points sur les atèles et les primates

**C25.** `documentation/biblio/etat-de-l-art-coups-de-feu-pluie-kwata.md`, ligne 85. Texte actuel, puis texte proposé :

```text
un cri d'au moins trois modulations de fréquence : sur 566 hennissements de 35 adultes enregistrés à moins de 20 m au Mexique, il couvre environ **0,3 à 5,3 kHz et dure de 0,4 à 3,5 s** ;
```

```text
que les auteurs définissent par au moins trois modulations de fréquence, environ **0,3 à 5,3 kHz et 0,4 à 3,5 s**, et qu'ils ont étudié sur 566 cris de 35 adultes enregistrés à moins de 20 m au Mexique ;
```

**C26.** `documentation/biblio/etat-de-l-art-coups-de-feu-pluie-kwata.md`, ligne 85. Texte actuel, puis texte proposé :

```text
([Campbell, Spider Monkeys](
```

```text
([Ramos-Fernández 2008, dans *Spider Monkeys*, p. 220–235](
```

**C27.** `documentation/biblio/etat-de-l-art-coups-de-feu-pluie-kwata.md`, ligne 85. Texte actuel, puis texte proposé :

```text
et aucun rythme journalier ou saisonnier d'émission n'a été trouvé.
```

```text
et aucun rythme journalier ou saisonnier d'émission n'a été trouvé pour *A. paniscus*. Pour *A. geoffroyi*, Spaan et al. 2025 décrivent une activité à toute heure de la nuit sur un site. Passos et al. 2026 attribuent à Briseño-Jaramillo et al. 2022 un rythme de 1,5 à 18 cris par heure et par individu ; le protocole de suivi du kwata, qui a lu la prépublication de cet article et non la version parue, n'y a pas retrouvé ce rythme et en tire environ 1 cri par heure et par animal (4 240 cris en 548 h, sous-groupes de 8,1 animaux en moyenne).
```

**C28.** `documentation/biblio/etat-de-l-art-coups-de-feu-pluie-kwata.md`, ligne 93. Texte actuel, puis texte proposé :

```text
sur 315 sites selon la note de recherche, 341 selon le résumé de l'article (35 805 h, AudioMoth
```

```text
sur 341 sites, dont 26 exclus pour panne (35 805 h, durée prévue de 105 h par site et non durée mesurée ; 26 411 h d'après Bevan et al. 2025, même équipe ; AudioMoth
```

**C29.** `documentation/biblio/etat-de-l-art-coups-de-feu-pluie-kwata.md`, ligne 89. Texte actuel, puis texte proposé :

```text
un rappel de 0,71 et un F1 de 0,72 sur 1 099 fichiers de 10 min contenant 81 duos ; le rappel vaut 1,0 (10 sur 10) au-dessus de 10 dB de rapport signal sur bruit et 12,6 % (9 sur 71) en dessous,
```

```text
un rappel de 0,71 et un F1 de 0,72 sur 1 099 fichiers de 10 min, mais en écartant les 64 duos les plus faibles (12 trouvés sur 17) ; sur les 81 duos, et sans cette classe de rejet, 19 sont trouvés, soit 23 % (calcul de nous) : 10 sur 10 au-dessus de 10 dB de rapport signal sur bruit, 9 sur 71 en dessous,
```

**C30.** `documentation/biblio/notes/coups-de-feu-pluie-kwata/primates_methodes.md`, ligne 165. Texte actuel, puis texte proposé :

```text
the best pipeline reached precision 0.75, recall 0.71, F1 0.72.
```

```text
the best pipeline reached precision 0.75, recall 0.71, F1 0.72, but only after excluding the 64 faintest duets (12 of 17 found); the first pipeline found 19 of all 81.
```

**C31.** `detecteurs/Kwata/README.md`, ligne 19. Texte actuel, puis texte proposé :

```text
(aucun rythme d'émission publié pour Ateles)
```

```text
(aucun rythme d'émission publié pour A. paniscus ; A. geoffroyi crie à toute heure de la nuit sur un site, Spaan et al. 2025)
```

**C32.** `detecteurs/Kwata/detecteur.yaml`, ligne 38. Texte actuel, puis texte proposé :

```text
aucun rythme journalier d'émission
# n'est publié pour Ateles (le suivi
```

```text
aucun rythme journalier d'émission
# n'est publié pour A. paniscus (A. geoffroyi crie à toute heure de la nuit sur un site, Spaan
# et al. 2025 ; le suivi
```

**C33.** `detecteurs/Kwata/cibles.yaml`, ligne 33. Texte actuel, puis texte proposé :

```text
Santillán-Doherty
```

```text
Santillan-Doherty
```

**C47.** `documentation/biblio/notes/coups-de-feu-pluie-kwata/kwata_ateles.md`, ligne 62. Texte actuel, puis texte proposé :

```text
- No quantitative diel or seasonal calling pattern for Ateles was found.
```

```text
- No quantitative diel or seasonal calling pattern was found for A. paniscus. For A. geoffroyi, Spaan et al. 2025 report calling at all hours of the night at one site (66 half-nights, abstract only).
```

**C48.** `documentation/biblio/notes/coups-de-feu-pluie-kwata/primates_methodes.md`, ligne 194. Texte actuel, puis texte proposé :

```text
for red titi duets gave F1 0.72 —
```

```text
for red titi duets gave F1 0.72, after excluding the 64 faintest of 81 duets —
```

**C49.** `documentation/biblio/notes/coups-de-feu-pluie-kwata/kwata_ateles.md`, ligne 101. Texte actuel, puis texte proposé :

```text
leaving 315; 35,805 h in total (105 h per site).
```

```text
leaving 315; 35,805 h is the planned total (341 sites x 105 h), not a measured one; Bevan et al. 2025 (same team) report 26,411 h.
```

**C50.** `documentation/biblio/jeux-de-donnees-coups-de-feu-pluie-kwata.md`, ligne 127. Texte actuel, puis texte proposé :

```text
(35 805 h sur 341 sites non publiées)
```

```text
(non publié : 35 805 h prévues sur 341 sites, dont 26 en panne ; 26 411 h d'après Bevan et al. 2025)
```

**C51.** `documentation/biblio/notes/coups-de-feu-pluie-kwata/kwata_ateles.md`, ligne 113. Texte actuel, puis texte proposé :

```text
The final pipeline had recall 0.71, precision 0.75, F1 0.72.
```

```text
The final pipeline had recall 0.71, precision 0.75, F1 0.72, but only after excluding the 64 faintest of the 81 duets (12 of 17 found).
```

**C52.** `documentation/biblio/notes/coups-de-feu-pluie-kwata/primates_methodes.md`, ligne 149. Texte actuel, puis texte proposé :

```text
Titi duets reached F1 0.72 with monitoR binary point matching,
```

```text
Titi duets reached F1 0.72 with monitoR binary point matching once the 64 faintest of 81 duets were excluded (the first pipeline found 19 of 81),
```

### Grenouilles

**C35.** `detecteurs/Espedeus/README.md`, ligne 37. Texte actuel, puis texte proposé :

```text
Limites : une seule étude, une seule saison, et une page lue deux fois par un outil de synthèse : l'article ne définit pas clairement l'unité de ces chances, à relire dans le texte avant de les citer.
```

```text
À l'oreille, les auteurs estiment qu'un mâle s'entend à 15 m au plus ; cette valeur vient de leurs comptages à pied, et la portée de l'enregistreur n'est pas donnée. Limites : une seule étude, une seule saison. Chiffres relus dans le texte de l'article le 01/01/2027 : chaque point y compte 24 passages (4 sessions, 3 jours, soir et matin), et la chance vaut pour un passage ; on ne sait pas si 0,88 porte sur les 2 h du soir ou sur le quart d'heure le plus favorable.
```

**C36.** `detecteurs/Surinamensis/cibles.yaml`, ligne 32. Texte actuel, puis texte proposé :

```text
Fouquet et al. 2015, Zootaxa 3926(2) :
# 191-210 (une seule note, 50-100 notes/min). Description originale (Ouboter & Jairam 2012) non
# lue.
```

```text
Fouquet et al. 2015, Zootaxa 3926(2) :
# 191-210, doi 10.11646/zootaxa.3926.2.2 (une seule note, 50-100 notes/min : chiffre non
# retrouvé ; l'article décrit deux autres espèces, du Brésil).
# Description originale (Ouboter & Jairam 2012) non lue.
#
```

**C37.** `detecteurs/Degranvillei/cibles.yaml`, ligne 32. Texte actuel, puis texte proposé :

```text
Fouquet et al. 2015, Zootaxa
# 3926(2), d'après
```

```text
Fouquet et al. 2015, Zootaxa
# 3926(2), doi 10.11646/zootaxa.3926.2.2 (article sur deux autres espèces, du Brésil),
# d'après
```

**C38.** `documentation/biblio/biblio.md`, ligne 39. Texte actuel, puis texte proposé :

```text
- *Transfer learning outperforms other methods of detecting vocalizations of a critically endangered tropical anuran*, Ecological Informatics, 2025. <https://www.sciencedirect.com/science/article/pii/S1574954125004364>
```

```text
- *Transfer learning outperforms other methods of detecting vocalizations of a critically endangered tropical anuran*, Syunkova et al., 2025, Ecological Informatics 92, 103427. <https://doi.org/10.1016/j.ecoinf.2025.103427>
```

**C44.** `documentation/biblio/veille-janvier-2027-autres-cibles.md`, ligne 65. Texte actuel, puis texte proposé :

```text
Détection d'environ 0,8 par session, 0,88 au crépuscule ; deux sessions suffisent pour 0,95.
```

```text
De janvier à avril, détection d'environ 0,8 par passage de 2 h, un soir ou un matin, et 0,88 le soir ; deux soirs suffisent pour 0,95. En juin, presque aucune détection.
```

**C45.** `documentation/biblio/notes/autres-grenouilles-janvier-2027/notes.md`, ligne 27. Texte actuel, puis texte proposé :

```text
environ 0,8 par session, 0,88 au crépuscule et 0,71 à l'aube en saison des pluies. Deux sessions suffisent pour arriver à 0,95.
```

```text
environ 0,8 par passage de 2 h, 0,88 pour un soir et 0,71 pour un matin, de janvier à avril ; presque zéro en juin. Deux soirs suffisent pour arriver à 0,95. Le résumé de l'article écrit « two recording sessions », mais chaque point compte 24 passages (4 sessions, 3 jours, soir et matin) et le calcul part de la chance d'un soir.
```

**C46.** `documentation/biblio/notes/autres-grenouilles-janvier-2027/notes.md`, ligne 27. Texte actuel, puis texte proposé :

```text
**Cette étude n'est pas encore citée dans `detecteurs/Espedeus/`.**
```

```text
Cette étude est citée dans `detecteurs/Espedeus/README.md`.
```

**C53.** `detecteurs/Degranvillei/detecteur.yaml`, ligne 40. Texte actuel, puis texte proposé :

```text
à 50-100 notes/min (Fouquet et al. 2015), 10 s contiennent 8 à 16 notes.
```

```text
à 50-100 notes/min (chiffre attribué à Fouquet et al. 2015,
  # non retrouvé), 10 s contiennent 8 à 16 notes.
```

### Peu d'exemples

**C39.** `documentation/biblio/notes/peu-d-exemples-janvier-2027/notes.md`, ligne 21. Texte actuel, puis texte proposé :

```text
Un seul enregistrement de test, et les exemples en viennent : optimiste.
```

```text
Un seul enregistrement de test ; les exemples viennent de deux autres enregistrements du même hydrophone, donc du même lieu et du même mois.
```

**C40.** `documentation/biblio/notes/peu-d-exemples-janvier-2027/notes.md`, ligne 28. Texte actuel, puis texte proposé :

```text
Apprendre sur un mélange de niveaux est le meilleur compromis. Un seul lieu.
```

```text
Apprendre sur un mélange de niveaux gagne 0,022 d'AP en moyenne d'après le texte, alors que le résumé conclut à aucun gain d'ensemble. Pour un des quatre encodeurs (esp-effnet), face à une tête apprise sur des cris forts, le mélange aide un peu les cris faibles (AP de 0,105 contre 0,094) et perd sur les cris forts (0,382 contre 0,421). Sur les cris faibles, une tête apprise sur des cris faibles fait encore mieux (0,115). Un seul lieu.
```

**C41.** `documentation/biblio/notes/peu-d-exemples-janvier-2027/notes.md`, ligne 50. Texte actuel, puis texte proposé :

```text
Perch 2.0 premier parmi les encodeurs gelés, mais AP moyenne nettement sous celle d'un réseau dédié.
```

```text
Perch 2.0 premier parmi les encodeurs gelés. Son AUC approche celle d'un réseau dédié (0,849 contre 0,871 sur un jeu, 0,936 contre 0,957 sur l'autre). L'AP moyenne de ce réseau reste nettement au-dessus d'après le texte, mais son tableau ne la chiffre pas.
```

**C42.** `documentation/biblio/notes/peu-d-exemples-janvier-2027/notes.md`, ligne 43. Texte actuel, puis texte proposé :

```text
- **Leung et al. 2025**, crapaud buffle, Ecological Informatics (résumé, Europe PMC).
```

```text
- **Leung et al. 2025**, crapaud buffle, Ecological Informatics 89 : 103172, <https://doi.org/10.1016/j.ecoinf.2025.103172> (résumé, Europe PMC).
```
