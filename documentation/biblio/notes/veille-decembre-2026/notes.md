# Veille de fin 2026 : notes de recherche (25/12/2026)

Recherche web faite par un agent le 25/12/2026, sur des mots généraux seulement : aucun nom de projet, de personne, de site ni d'espèce suivie n'a été écrit dans une recherche. La synthèse est dans `documentation/biblio/veille-decembre-2026.md`, les entrées proposées pour la bibliographie dans `biblio-proposee.md`, à côté de ce fichier.

**Niveaux de lecture.** « Texte » : le texte extrait du PDF a été lu par l'agent, au moins l'introduction, les résultats et les limites. « Texte par l'outil » : la page entière a été lue par un outil de synthèse, qui répond à des questions ; un chiffre peut y être mal recopié. « Résumé » : le résumé seul, par ce même outil. « Repéré » : vu dans des résultats de recherche, jamais ouvert. Une prépublication (arXiv) n'a pas été relue par des pairs, sauf mention contraire.

## 1. Encodeurs publiés ou mis à jour en 2026

| Encodeur | Date et source | f_e | Taille | Poids | Licence | Lecture |
|---|---|---|---|---|---|---|
| BirdNET+ V3.0.1 | 19/11/2026, <https://zenodo.org/records/24362980> | 32 kHz | ONNX : 345 Mo (FP32), 174 Mo (FP16), 72 Mo (FP16 élagué) | oui | Apache-2.0 et règles d'usage | fiche et règles d'usage, par l'outil |
| MetaPerch | 15/07/2026, ICML 2026, <https://arxiv.org/abs/2607.14072> | non relue ici | ≈ 12 M de paramètres (relevé du 29/09) | **introuvables** | inconnue | résumé ; dépôt vérifié |
| BioME | 10/02/2026, <https://arxiv.org/abs/2602.09970> | 16 kHz | 6, 26 et 76 M de paramètres | oui, <https://huggingface.co/collections/Hguimaraes/biome> | CC BY-NC-SA 4.0 (fiche du modèle « small » lue, pas les deux autres) | texte par l'outil |
| ESP-AVES2 et bibliothèque AVEX | article ICLR 2026, déjà en bibliographie | 16 kHz | voir `encodeurs-bacpipe.md` | oui | CC BY-NC-SA 4.0 (relevé du 29/09) | pas relu ; étude de sondage ci-dessous |
| MAST | 14/09/2026, <https://arxiv.org/abs/2609.15221> | 16 kHz | ViT-B/16, nombre de paramètres non donné | non dit | non dite | texte par l'outil, 100 000 premiers caractères sur 161 000 |
| PULSE (orthoptères) | juin 2026, version 2 du 28/11/2026, <https://arxiv.org/abs/2606.13236> | non donnée | VGGish modifié, taille non donnée | non dit | non dite | texte par l'outil |

- **BirdNET+ V3.0.1.** 11 725 sorties : 11 709 espèces (9 788 oiseaux, 802 insectes, 649 amphibiens, 419 mammifères, 35 poissons, 15 reptiles, 1 arachnide) et 16 sons non animaux. Règles d'usage (`ACCEPTABLE_USE.txt`) : recherche et conservation permises ; interdits : braconnage, usage militaire, surveillance cachée de personnes, localisation d'espèces menacées pour leur nuire. Elles demandent de vérifier les prédictions avant une décision de gestion, de séparer prédictions et observations vérifiées, de donner la version et la précision du modèle, et de ne pas donner à un modèle dérivé un nom qui laisse croire à une caution de BirdNET. La fiche ne donne pas la taille de l'embedding (1 280 d'après nos mesures déjà notées).
- **MetaPerch.** L'adresse `github.com/google-research/perch/tree/main/metaperch` répond « introuvable » (404) le 25/12/2026 ; l'accueil du dépôt ne parle pas de MetaPerch ; deux recherches n'ont trouvé de poids ni sur Kaggle ni sur Hugging Face. Le 30/09, un dossier avec un simple README était signalé. Conclusion : rien d'utilisable à cette date. On ne peut pas exclure un autre emplacement.
- **BioME.** Élève de BEATs, appris par distillation couche par couche. Moyenne sur BEANS : 62,6 (76 M), 62,0 (26 M), 57,2 (6 M), contre 61,7 pour BEATs (90 M). Donc un BEATs plus petit, pas un meilleur modèle. Une seule exécution par modèle. Pas de comparaison avec Perch 2.0 relevée.
- **MAST.** Détecte « un son animal », sans l'espèce. En forêt tropicale (Kalimantan), dans un autre lieu : F1 de 0,335 (AudioMAE), 0,447 (MAST), 0,572 avec auto-apprentissage. L'auto-apprentissage ne rattrape pas ce que le premier détecteur manque toujours, disent les auteurs.
- **Pas trouvé** : un encodeur libre de 2026 mesuré au-dessus de Perch 2.0 sur des anoures. Une absence dans quelques recherches n'est pas une preuve d'absence.

### Multi-layer attentive probing (Miron et al., 11/05/2026)

<https://arxiv.org/abs/2605.10494> — texte par l'outil. Lire toutes les couches d'un encodeur gelé, au lieu de la dernière, gagne environ 0,08 sur BEANS et 0,03 de mAP sur BirdSet pour les transformers, environ 0,09 et 0,02 pour un EfficientNet. La tête à attention aide les transformers, pas l'EfficientNet. Les chiffres par modèle ne sont que dans une figure, non lue. Perch et BirdNET sont exclus, parce que leurs couches internes ne sont pas accessibles. Ne démontre rien pour nos trois encodeurs, ni pour très peu de positifs : une tête sur toutes les couches a beaucoup plus de paramètres.

## 2. Très peu de positifs, lieux jamais vus

### Gong et al., moustiques dans des conditions d'enregistrement jamais vues (octobre 2026, version 2 du 01/11/2026)

<https://arxiv.org/abs/2610.09737> — texte (version 2). Neuf espèces, cinq conditions d'enregistrement, 271 380 clips dont 97,9 % dans une seule condition. On juge chaque espèce dans une condition où elle n'a pas été apprise. Mesure : exactitude moyenne des neuf classes (hasard : 0,11).

| Méthode, sur Perch 2.0 gelé sauf mention | Condition jamais vue |
|---|---|
| réseau de référence du concours | 0,175 |
| Perch 2.0 réglé en entier (fine-tuning) | 0,215 ± 0,022 |
| petite tête à 1,45 M de paramètres, sans alignement | 0,232 ± 0,009 |
| **tête linéaire** | 0,241 |
| petite tête + une pénalité d'alignement (MMD) | 0,296 ± 0,013 |
| la même + les cinq autres pénalités | 0,305 ± 0,008 |
| les six pénalités, sans la MMD | 0,213 ± 0,008 |

- La MMD (« maximum mean discrepancy ») mesure à quel point deux lieux donnent des nuages de points différents ; la pénalité pousse la tête à lire des directions communes aux lieux.
- Sans elle, une tête plus riche ne bat pas la tête linéaire. CORAL et les autres pénalités n'ajoutent rien.
- Donner le même poids à chaque condition **nuit** avec Perch 2.0 (−0,071) et BEATs (−0,056), et aide deux encodeurs faibles. Ajouter Bird-MAE au vote fait perdre 0,015.
- La confiance du modèle ne dit presque pas quand il se trompe dans un lieu nouveau (AUC 0,671 pour l'espèce).
- **Limites** : un seul corpus ; des moustiques en cage ou en gobelet, pas une grenouille en forêt ; écarts jugés sur 3 à 5 graines ; le niveau atteint reste faible. Entre la version 1 et la version 2, les auteurs ont retiré leur « loi » sur l'alignement : elle ne se reproduisait pas sur BirdSet. Le seul résultat gardé sur la MMD est celui du tableau, avec un seul encodeur.
- **À rapprocher de nos propres essais** (Perch 2.0 sur AnuraSet, un site tenu à l'écart à la fois, `anuraset/benchmarks/2026-09-28_anuraset_perch_v2/donnees/comparaisons.csv`). Écart d'AP par enregistrement avec la tête logistique ; l'astérisque marque un écart significatif après correction de Holm.

| Tête | DENMIN | BOAFAB | PHYCUV | PITAZU | LEPLAT |
|---|---|---|---|---|---|
| DANN (même but que la MMD, autre méthode) | −0,007 | −0,005 | −0,041* | −0,011 | −0,050 |
| R13 (même poids pour chaque site) | +0,006 | 0,000 | +0,002 | −0,123* | −0,080* |

DANN ne gagne nulle part ; R13 perd nettement sur deux espèces, comme l'équilibrage de Gong et al. Limites : 2 ou 3 sites par espèce, tirage avec remise par enregistrement et non par site, donc des intervalles trop étroits. La MMD elle-même n'a pas été essayée.

### Kumar et al., 2022 (ICLR, oral)

<https://arxiv.org/abs/2202.10054> — résumé. Sur dix jeux d'images avec changement de domaine, régler tout le réseau gagne environ 2 points d'exactitude dans le domaine connu et en perd environ 7 hors domaine, face à une tête linéaire. Une tête linéaire d'abord, puis le réglage du réseau, fait mieux que les deux. Ne parle pas de son.

### PULSE (Isupova et al., 2026)

Trois sites sur dix tenus entièrement à l'écart. Leur modèle avec étiquettes de terrain : AP moyenne de 0,556 ; tête linéaire sur Perch : 0,439 ; Perch sans étiquette de terrain : 0,189. Le F1 est presque à égalité avec la tête linéaire (0,338 contre 0,329), et l'AUC aussi (0,838 contre 0,832) : le gain est dans l'AP. Le « mieux sur toutes les mesures » de l'abrégé porte sur une autre comparaison, sans étiquette de terrain des deux côtés, et il est exact : F1 de 0,212 contre 0,071, AUC de 0,742 contre 0,454, AP de 0,322 contre 0,189. L'abrégé ne donne pas la comparaison avec la tête linéaire. Petits effectifs : 197 enregistrements de test, une espèce n'y est qu'une fois. Leçon utile : ce sont les 552 étiquettes de terrain qui font l'essentiel du gain.

### Vu en chemin

- Burns et al., « Perch 2.0 transfers "whale" to underwater tasks », atelier de NeurIPS 2025, <https://arxiv.org/abs/2512.03219> — résumé. Têtes linéaires à peu d'exemples sur des taxons absents de l'apprentissage : Perch 2.0 est le plus souvent premier. Rien sur des lieux nouveaux.
- Mammadli et al., IJCAI 2026 (démonstration), <https://doi.org/10.24963/ijcai.2026/979> — résumé. Apprendre sur des archives étiquetées par fichier, puis transférer au suivi de terrain ; évaluation préliminaire.
- « AnuraPAM », classifieur d'anoures d'Europe centrale fondé sur BirdNET et comparé à Perch v2, revue *Salamandra* 62(4), 2026 — **repéré** seulement : le site de la revue a refusé l'accès. À lire, c'est la seule comparaison BirdNET contre Perch sur des anoures vue en 2026.

## 3. Choisir quoi écouter

### McEwen et al., concours BioDCASE 2026, tâche 4 (14/09/2026)

<https://arxiv.org/abs/2609.15255> — texte. Quatre jeux déjà étiquetés, embeddings Perch 2.0 gelés, 500 étiquettes au plus, lots de 50, cinq répétitions. Note : aire sous la courbe d'apprentissage (mAP).

| Façon de choisir | Note moyenne |
|---|---|
| meilleure soumission (incertitude + distance + tri des doublons) | 0,507 |
| deuxième (écart au premier dans le bruit, disent les auteurs) | 0,505 |
| diversité seule (CoreSet, k-centres) | 0,464 |
| incertitude seule (marge) | 0,408 |
| hasard | 0,401 |

- L'incertitude seule vaut à peine mieux que le hasard. La diversité d'abord, puis l'incertitude, fait mieux. Le gain sur le hasard va de 8 à 67 % selon le jeu ; il est le plus grand sur le jeu où les sons d'intérêt sont les plus rares.
- **Limites** : les fenêtres d'un même enregistrement peuvent être des deux côtés, et rien ne teste un lieu nouveau (les auteurs le disent) ; 7 à 41 classes, pas une seule espèce rare ; étiquettes supposées parfaites.

### Le même choix, déjà rejoué sur nos données (25/12/2026)

L'étude `documentation/strategie-d-ecoute.md` compare neuf façons de choisir sur les 420 extraits des lots 1 et 2, dont la diversité (même principe des k-centres que CoreSet), l'hésitation et la file 60-20-20 du kit. Chiffres relus dans `scripts/strategie_ecoute/resultats/recolte.csv` et `ecart.csv`, BirdNET 2.4 / Perch 2.0. Positifs : dernière version de chaque écoute, intervalle encore valable, A. blanci sûr. Moyennes de 18 départs, départ compris.

| Vivier et nombre d'écoutes | hasard | diversité | hésitation | file 60-20-20 | meilleurs scores |
|---|---|---|---|---|---|
| 2026, 120 | 10,8 / 10,8 | 11,3 / 10,9 | 17,3 / 16,4 | 20,9 / 22,3 | 22,3 / 23,6 |
| 2026, 160 | 13,9 / 13,9 | 15,9 / 14,9 | 20,8 / 19,7 | 24,6 / 24,6 | 25,2 / 25,1 |
| 2026 raréfié, 120 | 7,6 / 7,6 | 7,4 / 7,6 | 11,9 / 12,5 | 12,6 / 15,2 | 13,8 / 15,2 |
| 2026 raréfié, 160 | 11,0 / 11,0 | 11,1 / 10,7 | 14,7 / 13,9 | 15,9 / 16,3 | 16,3 / 16,5 |
| lots 1 et 2, 120 | 20,7 / 20,7 | 24,6 / 22,6 | 20,9 / 23,4 | 31,0 / 34,3 | 49,8 / 53,4 |
| lots 1 et 2, 160 | 26,3 / 26,3 | 33,7 / 33,7 | 26,8 / 27,7 | 41,4 / 45,8 | 57,6 / 59,6 |
| 200 déjà écoutés, 280 | 45,5 / 45,5 | 50,2 / 47,4 | 41,1 / 42,8 | 52,6 / 54,6 | 65,5 / 64,9 |

AP moyenne sur une campagne tenue à l'écart (quatre campagnes, 11 départs), écart avec le hasard : après 120 écoutes, diversité −0,013 / +0,006, hésitation +0,015 / +0,010, file 60-20-20 +0,013 / +0,016 ; après 160, diversité +0,003 / +0,002, hésitation +0,019 / +0,010, file 60-20-20 +0,013 / +0,028. Ces écarts changent de signe selon la campagne.

**Lecture.** Le classement du concours (diversité devant hésitation) ne se retrouve pas chez nous quand la classe cherchée est une seule espèce rare. Exception : sur les lots 1 et 2 ensemble, et quand on a déjà beaucoup écouté, la diversité trouve plus que le hasard, mais toujours moins que la file 60-20-20. La file « diversité, puis hésitation » n'a pas été jouée. **Limites** : petit vivier, positifs concentrés dans peu de lieux, mêmes extraits rejoués à chaque départ.

### McEwen, Zhang et Stowell, revue de 164 études (23/09/2026)

<https://arxiv.org/abs/2609.27409> — texte (introduction, méthode, évaluation, section 5). Les écoutes choisies par le modèle servent à apprendre, pas à valider ni à régler un seuil : elles ne ressemblent pas à la campagne. La correction par poids est fragile. Conseil : deux budgets, l'un choisi par le modèle, l'autre tiré au hasard ou avec des probabilités connues, et noter comment chaque extrait a été choisi. Les amphibiens sont sous-représentés. C'est une revue : elle ne mesure rien elle-même. Le projet interdit déjà ces extraits dans l'évaluation ; seule l'interdiction pour régler un seuil serait nouvelle.

### Kurinchi-Vendhan et Beery, « Finding Needles in the Haystack » (version 2, 30/06/2026)

<https://arxiv.org/abs/2606.03821> — texte par l'outil. Pour une classe rare, le blocage est de la **trouver**, pas de la reconnaître ensuite. Les cas difficiles sont des sons rares noyés dans une zone dense de sons courants. Leur mesure de difficulté demande les vraies étiquettes : c'est un diagnostic, pas une règle de choix.

### DISCount (Perez, Maji et Sheldon, AAAI 2024)

<https://doi.org/10.1609/aaai.v38i20.30235> · <https://arxiv.org/abs/2306.03151> — texte (méthode, résultats). Tirer les images à vérifier avec une probabilité proportionnelle au compte donné par le détecteur, puis corriger par ces probabilités : le total estimé est sans biais, et un seul tirage sert pour plusieurs périodes. 9 à 12 fois moins d'étiquettes que le tri simple, à erreur égale. **Limite importante** : leurs intervalles à 95 % ne contiennent la vérité que dans 80 % des cas environ, au mieux. Une unité de score nul ne peut pas être tirée : il faut un plancher.

### Poms et al., « Low-Shot Validation » (ICCV 2021)

<https://arxiv.org/abs/2109.05720> — résumé. Même principe pour le F1 d'une classe rare, avec moins de 300 étiquettes ; jusqu'à dix fois moins que d'autres méthodes. Images seulement.

## 4. Des scores à une présence ou une activité

### Katsis et al., 2025, Scientific Reports 15 : 14700

<https://doi.org/10.1038/s41598-025-95207-3> — texte par l'outil, puis méthodes, résultats et discussion relus dans le texte intégral (Europe PMC, PMC12034756). Singe hurleur, Belize, 58 points, 28 jours, classifieur bon (rappel 0,85, précision 0,92). Référence : 32 points occupés sur 58, soit 0,55.

| Ce qu'on écoute (un jour sur trois) | Fichiers | Modèle d'occupation simple |
|---|---|---|
| le fichier au meilleur score du jour | 580 | 0,57 [0,39 ; 0,73] |
| tous ceux au-dessus du seuil | 759 | 0,54 [0,37 ; 0,70] |
| le premier du jour | 580 | 0,51 [0,27 ; 0,75] |
| un fichier au hasard | 580 | 0,26 [0,09 ; 0,54] |

Modèles avec faux positifs, sans aucune écoute dans le modèle (référence : 0,55) :

| Modèle | Ce qu'il lit | Présence estimée |
|---|---|---|
| Royle-Link | les jours où un score dépasse 0,77 | **0,56 [0,42 ; 0,69]** |
| nombre de détections | le nombre de fichiers au-dessus de 0,77 | 0,30 [0,19 ; 0,42] |
| Rhinehart | les scores continus | 0,72 [0,60 ; 0,83] |
| Kéry | les scores continus | 0,91 [0,82 ; 0,97] |

- **Royle-Link** tombe aussi juste que l'écoute du meilleur score du jour, avec un intervalle plus étroit. Réserves : il reste à 0,14 au plus de la référence tant que le seuil dépasse 0,25, puis surestime jusqu'à 0,45 en dessous ; il faut des valeurs de départ choisies (0,7 et 0,1) pour imposer plus de vraies que de fausses détections ; le seuil de 0,77 vient de fichiers écoutés ; le taux de fausses détections est supposé le même partout. Les auteurs jugent ces modèles justes « sous conditions » et préfèrent le modèle simple avec quelques écoutes.
- **Avec les dix meilleurs scores écoutés** : 0,58 (Royle-Link étendu, multi-method), 0,68 (multi-state), 0,53 (Rhinehart). Les modèles de Kéry et du nombre de détections n'aboutissent pas quand on ajoute des écoutes.

**Des sons déjà triés.** Un détecteur de coups de feu embarqué déclenchait chaque clip de 4 secondes (« triggered a 4-s recording whenever it detected a gunshot-like sound »), et les cris du hurleur le déclenchaient souvent. L'appareil s'arrêtait jusqu'à la fin de l'heure après 100 clips, ce qui arrivait environ une fois sur quatre ; il restait en moyenne 69 minutes de son par appareil et par jour. Ni les estimations avec écoutes (0,57 ; 0,26 au hasard) ni celles sans écoute (0,56 pour Royle-Link) ne se transposent donc directement à des enregistrements programmés de 30 secondes ou d'une minute. L'article ne permet pas de dire dans quel sens irait l'écart.

**Limites** : ce déclenchement, une espèce qui s'entend de loin, un seul classifieur, une vérité elle-même partielle ; les auteurs écrivent que ce n'est pas entièrement généralisable. L'article donne deux nombres de fichiers vérifiés : 4 829 en tout, et 4 249 parmi les données utilisées dans les modèles ; il n'explique pas l'écart de 580.

### Haucke et al., ACORN (version 2, 01/12/2026)

<https://arxiv.org/abs/2609.25657> · <https://github.com/timmh/acorn> (MIT) — texte. Modèle d'occupation qui lit les scores comme un indice, calibré à part, et choisit l'écoute qui réduit le plus l'incertitude sur les présences. Son : 50 oiseaux courants, 104 points, 1 302 enregistrements d'environ 10 minutes. Nombre médian d'écoutes pour retrouver les conclusions d'une écoute complète : 60 au plus selon la mesure, contre 175 en écoutant les meilleurs scores. Écouter les meilleurs scores reste une référence « étonnamment forte ».
**Limites** : les espèces les plus rares ont été écartées (la plus rare a 20 détections) ; le classifieur connaît déjà l'espèce ; présence supposée constante pendant la saison ; une espèce à la fois ; la vérité est un modèle ajusté sur toutes les étiquettes. Le code dépend de données satellitaires et d'outils de calcul lourds : on reprendrait l'idée, pas le programme.

### Navine et al., « All Thresholds Barred » (Frontiers in Bird Science 3 : 1380636, 2024)

<https://doi.org/10.3389/fbirs.2024.1380636> · <https://arxiv.org/abs/2402.15360> — prépublication, texte par l'outil et passages vérifiés dans le texte. Estimer directement la part de fenêtres qui contiennent le chant : ranger les scores en quatre classes (50 %, 25 %, 12,5 %, 12,5 %), écouter 50 fenêtres au hasard dans chacune, puis pondérer. Au-dessus d'une AUC de 0,75, ces classes inégales font mieux que des classes égales. **Report d'un site à l'autre** (section 4 et tableau 2, trois espèces, cinq sites) : la première façon annonce l'espèce dans des sites vides ; la deuxième reconnaît le plus souvent les sites vides, mais surestime souvent les sites occupés ; leur moyenne géométrique équilibre les deux « étonnamment » bien, disent les auteurs. **Limites** : la moyenne reste parfois loin (0,089 pour 0,180 mesuré dans un site) ; pour l'espèce rare, un pétrel, 800 écoutes ont été utilisées, tous les positifs étaient dans la classe du haut, et c'est la seule espèce pour laquelle les deux dernières façons annoncent une présence dans des sites vides (0,062 et 0,049 avec la moyenne).

### Clapp et al., 2026, Ecology and Evolution 16(2) : e73020

<https://doi.org/10.1002/ece3.73020> — texte par l'outil, passages vérifiés dans le texte. Phénologie de 25 oiseaux, 185 sites, BirdNET 2.4. Pour chaque espèce : 200 clips de 3 s vérifiés (environ 5 h 30 de travail), seuil où 95 % des détections sont justes, puis part quotidienne de fenêtres détectées, et courbe lissée par saison avec un effet par enregistreur. Pour 8 espèces sur 29, la justesse des détections changeait avec le jour de l'année ; le seuil strict a effacé l'essentiel de cet effet. **Limite** : le rappel n'est pas mesuré, et les auteurs disent qu'un rappel qui varie peut cacher un pic.

### Autres

- Oram et al., 2025, *Annals of Applied Statistics*, <https://doi.org/10.1214/25-AOAS2096> — résumé. Traiter les étiquettes du modèle comme vraies biaise les résultats ; un modèle qui réunit étiquettes humaines et automatiques corrige, plus vite et avec moins d'erreur quand peu d'écoutes sont vérifiées.
- Stratton et al., 2022, *Methods in Ecology and Evolution* 13(6) : 1288–1303, <https://doi.org/10.1111/2041-210X.13831> — résumé. Vérifier des sons de l'étude elle-même vaut mieux qu'un jeu de calibration venu d'ailleurs. Chauves-souris.
- Rhinehart, Turek et Kitzes, 2022, *Methods in Ecology and Evolution*, <https://doi.org/10.1111/2041-210X.13905> — résumé, par la recherche. Le modèle d'occupation à scores continus que Katsis et Haucke mettent à l'épreuve.
- Schwinger et al., version 2 du 24/02/2026, <https://arxiv.org/abs/2511.08261> — texte par l'outil, puis passages sur les espèces rares et la calibration relus dans le PDF. Perch 2.0 est trop prudent presque partout, plus ou moins selon le jeu. Une calibration apprise ailleurs aide de façon irrégulière ; dix minutes étiquetées sur place, espèce par espèce, aident le plus souvent. Espèces rares : ce qui peut être instable avec peu de positifs, disent les auteurs, c'est la **mesure** de l'erreur de calibration (ECE et scores voisins), pas la calibration elle-même. Ils proposent au contraire de donner la priorité aux espèces rares pour cette calibration légère (section 4.3). Leur résumé note que la calibration semble meilleure pour les classes peu fréquentes, avec une réserve en conclusion : ce peut être un biais dû aux petits effectifs.
- Sajja et al., 25/09/2026, <https://arxiv.org/abs/2609.35863> — résumé. Calibration de Perch et de BirdNET avec une carte de présence a priori.
- Cohen et al., 13/05/2026, <https://arxiv.org/abs/2605.13660> — texte par l'outil. Pièges photo : réunir confiances du modèle et annotations humaines donne les effets les mieux estimés en simulation ; il faut une forte part d'annotations pour que cela se voie.
- Kitzes et al., 2026, *Methods in Ecology and Evolution* 17(2) : 257–271, <https://doi.org/10.1111/2041-210X.70133> — résumé. Le modèle n'est qu'une étape sur six ; appel à travailler entre apprentissage et statistique.

## Ce qui n'a pas marché ou n'a pas été fait

- Accès refusé (erreur 403) : dépôt de Southampton pour l'article de Katsis (lu sur PubMed Central à la place), site de *Salamandra*, notice de l'USGS pour Stratton (Crossref à la place). Crossref a refusé (429) la notice de Navine et al. : le numéro d'article vient de la bibliographie de Clapp et al. et de l'adresse de l'éditeur.
- Aucun modèle n'a été exécuté, aucun poids téléchargé. Cette veille n'a essayé aucune idée sur nos données ; l'étude `documentation/strategie-d-ecoute.md`, faite le même jour par ailleurs, a déjà joué la diversité seule et l'hésitation seule (section 3).
- Pas cherché : thèses, littérature francophone, actes de BioDCASE rapport par rapport.
- Aucune étude trouvée sur ces trois conditions réunies : un anoure tropical, moins de 100 positifs, un lieu jamais vu.
