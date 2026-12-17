# Plan de la présentation n° 11 : mi-parcours, plan d'attaque (jeudi 17 décembre 2026)

Brouillon du 14/12/2026, issu de la session de compte rendu de la présentation n° 10. Validé le 17/12/2026 ; présentation fabriquée par `scripts/presentation_11/deck.py` (`presentation_11_suivi.pptx`), dont les titres sont un peu plus courts. Mes notes de départ sont dans `plan-prez-11-reannotation-et-bench-tetes.md`.

- **Public** : les encadrants. Pas de résultat à présenter : montrer la direction prise pour les prochains jalons.
- **Durée** : à confirmer. Le plan ci-dessous fait 13 diapos, soit environ 20 minutes.
- **Suite du calendrier** : congés du 18/12/2026 au 04/01/2027, fin du stage le 14/03/2027, soit dix semaines de travail au retour.
- **Règles de rédaction** : phrases complètes, « point d'écoute » en toutes lettres, un terme technique défini une fois puis réutilisé, une ligne « méthode » par sujet (effectif, référence, limite), chiffres recalculés par script et jamais recopiés.

## Fil de la présentation

| N° | Rubrique | Titre de la diapo (l'idée) |
|---|---|---|
| 1 | Titre | Suivi n° 6 : mi-parcours, le plan d'attaque |
| 2 | Bilan | À mi-parcours, la chaîne existe de bout en bout, et il manque un jeu de test qui mesure quelque chose |
| 3 | Retour d'expérience | Quatre erreurs dans mon premier plan d'annotation, et deux règles pour ne pas les refaire |
| 4 | Généraliser | Le mot « site » avait deux sens : un lieu sur la carte, et un groupe de données |
| 5 | Généraliser | Un bon jeu de test ressemble au terrain qui nous attend, il n'a pas à être parfaitement indépendant |
| 6 | Étude en cours | Avant de redécouper, je mesure ce qui fait que deux enregistrements se ressemblent |
| 7 | Plan d'annotation v2 | Le plan v2 garde la répartition des points d'écoute et change la façon de choisir les écoutes |
| 8 | Plan d'annotation v2 | Pour trouver des positifs sans fausser la mesure, on tire au sort dans des strates de score |
| 9 | Évaluation | Deux instruments : la validation croisée choisit la méthode, un petit test final juge le modèle |
| 10 | Évaluation | Le seuil de décision ne se règle pas une fois pour toutes |
| 11 | Pistes | Arithmétique d'embedding : retirer le fond sonore d'un point d'écoute pour ne garder que le chant |
| 12 | Pistes | Augmentation : montrer le même chant sur d'autres fonds sonores |
| 13 | Suite | Dix semaines au retour : les jalons, et ce que j'attends de vous |

## Détail par diapo

### 1. Titre

Suivi n° 6, « Mi-parcours : le plan d'attaque », Léonard Laplace-Palette, 17 décembre 2026. Même charte que la présentation n° 10.

### 2. À mi-parcours, la chaîne existe de bout en bout, et il manque un jeu de test qui mesure quelque chose

- Ce qui est acquis : inventaire et contrôle qualité du corpus, corpus encodé par trois encodeurs (Perch 2.0, BirdNET 2.4, BirdNET+ 3.0.1), poste d'annotation, 424 extraits de 30 secondes et 250 enregistrements de 2 minutes écoutés, trois prototypes comparés à BlanciNet.
- Ce qui manque : un jeu de test avec assez de positifs en 2026 (3 sur 167 enregistrements hors stations de 2023).
- Figure : la carte « Où sont les positifs ? » du tableau de bord (c'est la diapo 7 de la présentation n° 10, recomptée).
- Méthode : chiffres de `presentation_10/chiffres.py`, règle « dernière version de chaque écoute ».

### 3. Quatre erreurs dans mon premier plan d'annotation, et deux règles pour ne pas les refaire

- Les quatre erreurs : (1) je n'ai pas cherché ce qu'on savait déjà de chaque jeu de données ; (2) je n'ai pas planifié le découpage entraînement / test avec rigueur ; (3) j'ai tenu à l'écart RNRT comme un site nouveau alors qu'il touche la réserve Trésor, enregistrée en 2023 ; (4) la prospection de RNRT était connue pour n'avoir trouvé aucune présence.
- Ce que ma propre règle disait déjà : « un site 2026 entier, choisi avec Élodie, présence connue, au moins 10 points ». Elle n'a pas été appliquée.
- Les deux règles : une fiche par site (ce que dit la base, ce que disent les documents, ce que vous savez du terrain), tenue avec l'inventaire ; chaque choix de méthode est justifié par écrit avant d'être exécuté.
- Ce qui n'est pas perdu : RNRT devient le « site sans l'espèce », où l'on compte les fausses alertes.

### 4. Le mot « site » avait deux sens : un lieu sur la carte, et un groupe de données

- Sur la carte : Trésor est une enclave dans Kaw ; Kaw, Trésor, RNRT, Patawa Est, Patawa Ouest et CDR forment un continuum.
- Dans les données : l'unité réelle est la **campagne de pose** (des enregistreurs posés en masse une semaine dans une forêt). Un site peut recevoir plusieurs campagnes à des périodes différentes (Mataroni : janvier puis mai 2026).
- Le **point d'écoute** est un enregistreur à un endroit pendant une campagne.
- Figure : schéma site > campagne > point d'écoute > enregistrement de 2 minutes > fenêtre de quelques secondes.
- À demander : une carte ou les coordonnées de pose des points de 2026.

### 5. Un bon jeu de test ressemble au terrain qui nous attend, il n'a pas à être parfaitement indépendant

- Généraliser, c'est bien marcher sur les données qu'on recevra. Deux questions distinctes : « une nouvelle campagne à Mataroni » (le cœur du stage) et « une nouvelle forêt » (plus tard).
- On tolère entre l'entraînement et le test une ressemblance du même ordre qu'entre l'entraînement et le terrain. Cette ressemblance se mesure sur les embeddings du corpus entier (plus de 100 000 enregistrements).
- L'ambiance sonore (pluie, heure, chœur d'insectes) ne définit pas le découpage. Elle sert de second axe, pour mesurer la robustesse.
- Méthode : validation croisée par blocs pour des données structurées (Roberts et al. 2017, Ecography 40, 913-929) ; limite : notre corpus n'est qu'un échantillon du terrain futur.

### 6. Avant de redécouper, je mesure ce qui fait que deux enregistrements se ressemblent

- Étude en cours, sans résultat à montrer. Sept questions, dont trois décisives : à quelle échelle les enregistrements se ressemblent (campagne, point d'écoute, jour, enregistrement) ; de combien le score baisse quand on tient à l'écart un point d'écoute puis une campagne entière ; le test est-il aussi loin de l'entraînement que le terrain l'est.
- Exemple parlant : un enregistrement sous la pluie ressemble-t-il plus au même point d'écoute trente minutes plus tard, ou à un autre site sous la pluie ?
- Méthode : environ 9 700 enregistrements tirés au sort, le même nombre par point d'écoute, sur les trois encodeurs. Limite : 12 campagnes seulement.

### 7. Le plan v2 garde la répartition des points d'écoute et change la façon de choisir les écoutes

- Ce qui est gardé : la répartition des points d'écoute tirée au sort avant toute écoute (aucun point d'écoute des deux côtés), et les 674 écoutes déjà faites.
- Ce qui a échoué : le choix des écoutes. Un tirage au hasard à 1,8 % de prévalence ne donne presque aucun positif (3 sur 84 enregistrements au niveau 1), et un tiers du test est allé à RNRT.
- Ce qui change : on sait d'abord où l'espèce chante (fiches de site, puis une « carte de présence » par positive mining), ensuite on tire les écoutes du test dans des strates.
- Tableau (6 lignes au plus) : étape, ce qu'on fait, pourquoi.

### 8. Pour trouver des positifs sans fausser la mesure, on tire au sort dans des strates de score

- Le problème : choisir les écoutes du test avec un détecteur fausse le rappel, parce qu'on ne voit jamais les chants que ce détecteur rate.
- La solution : un détecteur auxiliaire, figé d'avance, range les enregistrements en strates (score haut, moyen, bas). On tire au sort dans les trois, beaucoup dans la strate haute, un peu dans la basse, et on note la probabilité de tirage de chaque enregistrement. Les positifs de la strate basse comptent plus lourd dans le calcul : le rappel reste juste.
- Objectif : au moins 60 enregistrements positifs sur le plus de points d'écoute possible. Avec 60 positifs et un rappel de 0,9, l'intervalle de confiance va de 0,80 à 0,95 ; avec 30, de 0,74 à 0,97.
- Méthode : sondage stratifié à probabilités inégales (estimateur de Horvitz-Thompson) ; intervalle de Wilson. Limite : si l'espèce ne chante qu'à deux ou trois points d'écoute du test, l'intervalle par point d'écoute sera bien plus large. Une écoute pilote de 20 enregistrements fixera la taille du tirage.
- Option à présenter avec son défaut : le second passage à Mataroni (mai 2026, 15 points d'écoute, jamais écouté) comme contrôle final. Défaut : 12 de ces 15 points d'écoute sont déjà à l'entraînement, et rien ne dit que l'espèce y chante en mai.

### 9. Deux instruments : la validation croisée choisit la méthode, un petit test final juge le modèle

- Validation croisée : toutes les campagnes sont dans l'entraînement, on en écarte une à tour de rôle, et les scores sur la campagne écartée disent la capacité à généraliser. Elle sert à choisir l'encodeur, la tête et les réglages. Le modèle final est appris sur tout.
- Test final : petit, gelé, lu une seule fois, pour le modèle retenu. Il corrige l'optimisme d'avoir choisi le meilleur parmi beaucoup d'essais.
- Lecture : campagne par campagne, jamais tout mélangé, parce que la prévalence change d'une campagne à l'autre.
- Un tableau d'analyse par modèle (par site, par point d'écoute, cas particuliers), fait pour resservir à d'autres espèces.
- Limite à dire : seules quatre campagnes ont assez de positifs, dont une seule (Mataroni) ressemble aux campagnes futures.

### 10. Le seuil de décision ne se règle pas une fois pour toutes

- Un score n'est pas une probabilité : il dépend du site, de l'enregistreur, de la saison, du bruit. Un seuil réglé sur une campagne peut perdre du rappel sur la suivante (Wood et Kahl 2024, Journal of Ornithology 165, 777-782).
- Ce qu'on mesurera : le rappel avec le seuil réglé sur les autres campagnes, face au rappel avec le meilleur seuil possible. L'écart est le coût du transfert du seuil.
- Ce que cela change à l'usage : une prospection peut se passer de seuil. On écoute les meilleures fenêtres de chaque point d'écoute ; un point d'écoute qui n'a que des scores bas se confirme en quelques écoutes.

### 11. Arithmétique d'embedding : retirer le fond sonore d'un point d'écoute pour ne garder que le chant

- L'idée : l'embedding d'une fenêtre mélange le chant et le fond sonore du lieu. On retire à chaque fenêtre l'embedding moyen de son point d'écoute, ou de sa campagne.
- Pourquoi pas la moyenne de l'enregistrement, de la journée ou de l'heure : l'espèce chante en continu sur 2 minutes et à heures fixes, on retirerait le chant avec le fond.
- Le cas difficile : un point d'écoute où elle chante beaucoup. La méthode classique reste en parallèle, et on y revient avec un centre robuste une fois la prévalence estimée.
- Où dans la chaîne : entre le stock d'embeddings et la tête. Le stock n'est jamais modifié, et la tête est réentraînée sur les embeddings transformés (le modèle de base ne classerait pas mieux).
- Variantes gardées en tête : soustraction simple, division par l'écart-type, retrait de directions de « nuisance », moyenne du point d'écoute donnée à la tête.
- Figure : schéma « fenêtre − moyenne du point d'écoute = ce qui change ».
- Méthode : jugée par la validation croisée entre campagnes. Limite : gain non mesuré à ce jour.

### 12. Augmentation : montrer le même chant sur d'autres fonds sonores

- Le problème : 93 enregistrements positifs, venus de peu de points d'écoute.
- Deux façons : dans les embeddings (retirer le fond du point d'écoute A, ajouter celui du point d'écoute B, gratuit mais approximatif) ; dans le son (superposer un chant propre à un enregistrement sans chant d'une autre campagne, puis encoder).
- La matière : les chants dirigés du jeu de référence.
- Règle : seulement pour l'entraînement, jamais pour le test ; gardée seulement si elle améliore le score sur la campagne écartée.

### 13. Dix semaines au retour : les jalons, et ce que j'attends de vous

Jalons proposés (à ajuster) :

| Semaines | Jalon |
|---|---|
| 04/01 au 08/01 | fiches de site complétées, étude de structure acoustique lue, protocole d'évaluation et plan v2 figés (tirages faits) |
| 11/01 au 22/01 | écoute du test v2, vérification à l'aveugle par Élodie et Benoît |
| 18/01 au 05/02 | lots d'entraînement : positive mining, apprentissage actif |
| 01/02 au 19/02 | banc des encodeurs et des têtes en validation croisée, arithmétique d'embedding et augmentation, tableau d'analyse |
| 22/02 au 26/02 | modèle gelé, test final lu une seule fois |
| 01/03 au 12/03 | rapport, soutenance, application pour l'ONF |

Ce que j'attends des encadrants :

1. Où seront posées les prochaines campagnes (Mataroni d'abord, quelles autres forêts ensuite) ?
2. Sur quels sites et quels points d'écoute de 2026 l'espèce est-elle connue ? Pai et Gabaret en font-ils partie ?
3. Où trouver les coordonnées de pose des points d'écoute de 2026 ?
4. Le second passage à Mataroni (mai 2026) : l'espèce y chantait-elle encore ?
5. Combien d'écoutes Élodie et Benoît peuvent-ils vérifier en janvier ?

## Annexe : protocole d'annotation et de découpage proposé (à discuter)

1. **Avant tout tirage, savoir.** Une fiche par site. Aucun site ni point d'écoute n'est tenu à l'écart pour mesurer un rappel sans présence connue.
2. **Garder la répartition v1 des points d'écoute.** Test : 14 points d'écoute à Mataroni, 6 à CDR, 2 à Patawa Est, 2 à Patawa Ouest, tout RNRT, une station par site de 2023. Un point d'écoute peut passer de l'entraînement au test (ses labels quittent alors l'entraînement), jamais l'inverse.
3. **Carte de présence.** Positive mining et scores d'un prototype sur tout le corpus, quelques écoutes par point d'écoute. Elle dit où chercher. Ses labels vont à l'entraînement, jamais au test.
4. **Test v2 = test v1 gardé + un complément stratifié.** Les 250 enregistrements de 2 minutes déjà écoutés restent (c'est la strate tirée au hasard). On ajoute environ 150 enregistrements sur les points d'écoute de 2026 tenus à l'écart, tirés dans des strates de score d'un détecteur auxiliaire figé, avec la probabilité de tirage de chacun. Taille fixée après une écoute pilote de 20 enregistrements.
5. **Entraînement libre.** Positive mining, negative mining, apprentissage actif, extraits de 30 secondes. Chaque point d'écoute et chaque tranche horaire qui donne des positifs donne aussi des négatifs.
6. **Choix de la méthode par validation croisée entre campagnes**, dans l'entraînement seulement : seuil, réglages et transformations appris dans chaque fold.
7. **Un modèle gelé, un test lu une fois.** AP et rappel au plancher de précision, pondérés par les probabilités de tirage, intervalles par tirage avec remise des points d'écoute ; fausses alertes par heure à RNRT ; distance du test à l'entraînement face à celle du terrain.
8. **Vérification.** Élodie et Benoît écoutent 10 % à l'aveugle ; les « A. blanci ? » du test sont tranchés avant le gel.
9. **Contrôle prospectif, si le temps le permet.** Second passage à Mataroni (mai 2026), écouté après le gel du modèle.
10. **Garde-fous.** Tirages par script à graine fixée, listes versionnées avant écoute ; effectifs comptés par la règle « intervalle encore valable, dernière version ».
