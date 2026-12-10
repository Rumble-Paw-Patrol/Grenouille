# BirdNET 2.4 et BirdNET+ V3.0 : notes de recherche documentaire

Notes brutes d'une recherche sur le web faite le 10/12/2026. Chaque fait porte l'adresse de la page où il a été lu et la date de consultation. Les pages ont été lues par un outil de lecture automatique qui en rend un résumé : les chiffres et les courtes citations sont à revérifier sur l'original avant de les mettre sur une diapositive (voir la dernière rubrique). Rien n'est affirmé de mémoire ; ce qui n'a pas été trouvé est dit à la fin.

Sources primaires utilisées : fiches Zenodo des modèles, dépôts GitHub de l'équipe BirdNET (BirdNET-Analyzer, birdnet-V3.0-dev, birdnet), documentation de BirdNET-Analyzer, site birdnet.cornell.edu, métadonnées Crossref et OpenAlex de l'article de 2021. Sources secondaires : page PyPI de bacpipe, carte timm sur Hugging Face, billet de la BOU sur Funosas et al. 2026.

## 1. BirdNET 2.4 (BirdNET_GLOBAL_6K_V2.4)

### 1.1 Éditeur, date, version, publication de référence

- Éditeur : BirdNET est un projet commun du K. Lisa Yang Center for Conservation Bioacoustics (Cornell Lab of Ornithology) et de la chaire d'informatique des médias de l'université technique de Chemnitz (https://birdnet.cornell.edu/about/, consulté le 10/12/2026).
- Version et date : le modèle V2.4 date de juin 2023 ; son modèle d'aire de répartition « V2.4 – V2 » date de janvier 2024 (https://github.com/birdnet-team/BirdNET-Analyzer-Sierra, consulté le 10/12/2026).
- Dépôt des fichiers : fiche Zenodo « BirdNET Model V2.4 », version 1 publiée le 19 mars 2025, DOI 10.5281/zenodo.15050749, auteurs Stefan Kahl, Connor Wood, Holger Klinck ; sept archives (Keras, protobuf, Raven, TFJS, TFLite FP32, FP16, INT8), 548,2 Mo au total (https://zenodo.org/records/15050749, consulté le 10/12/2026).
- Publication de référence demandée par le fournisseur : Kahl, S., Wood, C. M., Eibl, M., Klinck, H. (2021), « BirdNET: A deep learning solution for avian diversity monitoring », Ecological Informatics 61, 101236 (https://github.com/birdnet-team/BirdNET-Analyzer, consulté le 10/12/2026).
- Cet article ne décrit pas le modèle 2.4 : il décrit un modèle de 984 espèces d'oiseaux d'Amérique du Nord et d'Europe, dérivé des réseaux résiduels, de 157 couches et plus de 27 millions de paramètres (mAP 0,791 sur enregistrements mono-espèce, F0,5 de 0,414 sur paysages sonores annotés) (https://api.openalex.org/works/doi:10.1016/j.ecoinf.2021.101236, consulté le 10/12/2026).
- L'article est en accès ouvert sous CC BY 4.0 (https://api.crossref.org/works/10.1016/j.ecoinf.2021.101236, consulté le 10/12/2026).
- L'architecture de la 2.4 n'est décrite que dans la documentation et dans un commentaire GitHub du mainteneur daté du 20 octobre 2023, auquel la documentation renvoie (https://github.com/birdnet-team/BirdNET-Analyzer/issues/177, consulté le 10/12/2026 ; lien donné par https://birdnet-team.github.io/BirdNET-Analyzer/stable/models.html, consulté le 10/12/2026).

### 1.2 Licence

- Code de BirdNET-Analyzer : licence MIT (https://github.com/birdnet-team/BirdNET-Analyzer, consulté le 10/12/2026).
- Poids du modèle 2.4 et des modèles plus anciens : Creative Commons Attribution – Pas d'utilisation commerciale – Partage dans les mêmes conditions 4.0 (CC BY-NC-SA 4.0), selon le README de BirdNET-Analyzer, le README du paquet `birdnet` et la documentation (https://github.com/birdnet-team/BirdNET-Analyzer, https://github.com/birdnet-team/birdnet, https://birdnet-team.github.io/BirdNET-Analyzer/stable/models.html, consultés le 10/12/2026).
- Contradiction : la fiche Zenodo du même modèle affiche CC BY-NC 4.0, sans la clause de partage à l'identique (https://zenodo.org/records/15050749, consulté le 10/12/2026).
- Recherche et enseignement : le fournisseur les range dans l'usage non commercial et dit que les modèles peuvent alors être utilisés librement ; citation du README : « all educational and research purposes are considered non-commercial use » (https://github.com/birdnet-team/BirdNET-Analyzer/blob/main/README.md, consulté le 10/12/2026).
- Usage commercial : aucune définition de ce qui est « commercial » n'est donnée au-delà de cette phrase, et aucune procédure de licence commerciale n'apparaît sur les pages lues ; le seul contact donné est l'adresse générique de l'équipe (ccb-birdnet@cornell.edu), présentée pour l'analyse de gros jeux de données et non pour les licences (https://github.com/birdnet-team/BirdNET-Analyzer/blob/main/README.md, consulté le 10/12/2026).
- Organisme public, ONG : rien d'explicite sur les pages lues (https://github.com/birdnet-team/BirdNET-Analyzer/blob/main/README.md et https://birdnet-team.github.io/BirdNET-Analyzer/stable/faq.html, consultés le 10/12/2026).
- Classifieur dérivé : la FAQ dit qu'un modèle personnalisé entraîné avec BirdNET-Analyzer suit la licence du modèle de base ; citation : « subject to the license terms of the model they were trained with » (https://birdnet-team.github.io/BirdNET-Analyzer/stable/faq.html, consulté le 10/12/2026). Conséquence pour la 2.4 : une tête entraînée sur ses embeddings avec l'outil hérite de CC BY-NC-SA 4.0 selon le fournisseur.
- Sorties (embeddings, détections) : aucune clause propre aux embeddings ni aux détections sur les pages lues ; la page « Embeddings and search » ne dit rien de leur licence ni de leur réutilisation (https://birdnet-team.github.io/BirdNET-Analyzer/stable/best-practices/embeddings.html, consulté le 10/12/2026).
- Redistribution d'un modèle dérivé : rien d'autre que la phrase de la FAQ ci-dessus et les termes de la licence CC (partage à l'identique, attribution, pas d'usage commercial) (https://birdnet-team.github.io/BirdNET-Analyzer/stable/faq.html, consulté le 10/12/2026).
- Licences des données d'entraînement : non mentionnées par le fournisseur sur les pages lues (https://github.com/birdnet-team/BirdNET-Analyzer/issues/177, consulté le 10/12/2026).

### 1.3 Architecture

- Type : réseau convolutif ; chaîne entrée → couche de spectrogramme maison → convolution 2D → pooling → tronc « de type EfficientNetB0 » → moyenne globale (global average pooling) → classifieur linéaire (https://zenodo.org/records/15050749 et https://github.com/birdnet-team/BirdNET-Analyzer/issues/177, consultés le 10/12/2026).
- Blocs : blocs résiduels inversés avec squeeze-and-excitation, comme EfficientNet ; la suite de blocs diffère de celle d'EfficientNetB0, par commodité et non pour la performance selon le mainteneur (https://github.com/birdnet-team/BirdNET-Analyzer/issues/177, consulté le 10/12/2026).
- Embedding : 1 024 dimensions (au lieu de 1 280 dans EfficientNet, pour un modèle plus petit), pris après la moyenne globale, juste avant le classifieur linéaire (https://github.com/birdnet-team/BirdNET-Analyzer/issues/177, consulté le 10/12/2026).
- Coût et taille : 0,826 GFLOPs, 50,5 Mo en FP32 (https://birdnet-team.github.io/BirdNET-Analyzer/stable/models.html, consulté le 10/12/2026).
- Nombre de couches, de blocs et de paramètres : non publiés sur les pages lues (voir rubrique finale).
- Entrée : audio à 48 kHz (les autres fréquences sont rééchantillonnées), fenêtres de 3 s, signal normalisé entre −1 et 1 (https://birdnet-team.github.io/BirdNET-Analyzer/stable/models.html, consulté le 10/12/2026).
- Spectrogrammes : deux spectrogrammes mel de 96 bandes, de taille finale 96 × 511 ; le premier de 0 à 3 000 Hz (FFT 2 048, pas de 278), le second de 500 Hz à 15 kHz (FFT 1 024, pas de 280) ; mise à l'échelle non linéaire des amplitudes d'après Schlüter 2018 (https://birdnet-team.github.io/BirdNET-Analyzer/stable/models.html, consulté le 10/12/2026).
- Détail de la couche de spectrogramme donnée par le mainteneur : STFT à fenêtre de Hann, banc de filtres mel, puissance, puis exposant de compression appris (un scalaire entraînable) (https://github.com/birdnet-team/BirdNET-Analyzer/issues/177, consulté le 10/12/2026).
- Plage utile annoncée : 0 Hz à 15 kHz (https://github.com/birdnet-team/BirdNET-Analyzer-Sierra, consulté le 10/12/2026).

### 1.4 Logits

- Calcul : un classifieur linéaire appliqué à l'embedding issu de la moyenne globale (https://zenodo.org/records/15050749, consulté le 10/12/2026).
- Activation : une sigmoïde, appliquée par l'outil ; le réglage `--sensitivity` (défaut 1,0, plage 0,5 à 1,5) décale cette sigmoïde sur l'axe des x, et `--min_conf` vaut 0,25 par défaut (https://birdnet-team.github.io/BirdNET-Analyzer/stable/usage/cli.html, consulté le 10/12/2026).
- Indice concordant : un classifieur « détaché » entraîné sur la 2.4 sort des logits, alors qu'il sort des probabilités sur la 3.0 (https://birdnet-team.github.io/BirdNET-Analyzer/stable/best-practices/training.html, consulté le 10/12/2026).
- Sens du score : la documentation rappelle, d'après Wood et Kahl 2024, qu'un score de confiance n'est pas la probabilité qu'une détection soit juste (https://birdnet-team.github.io/BirdNET-Analyzer/stable/whats-new.html, consulté le 10/12/2026).
- Perte d'entraînement, têtes auxiliaires : non publiées ; le mainteneur dit que le code d'entraînement est trop complexe pour être publié (https://github.com/birdnet-team/BirdNET-Analyzer/issues/177, consulté le 10/12/2026).
- Métadonnées : le lieu et la semaine n'entrent pas dans le modèle acoustique ; un modèle séparé d'aire de répartition (latitude, longitude, semaine ; trois couches denses, 6 522 sorties ; entraîné sur les fréquences des listes eBird, 48 valeurs hebdomadaires par espèce et par lieu) sert de filtre à seuil et ne change pas les scores acoustiques (https://github.com/birdnet-team/BirdNET-Analyzer/discussions/234, consulté le 10/12/2026).
- Réglages du filtre : semaine de 1 à 48, seuil d'occurrence `--sf_thresh` de 0,03 par défaut (https://birdnet-team.github.io/BirdNET-Analyzer/stable/usage/cli.html, consulté le 10/12/2026).

### 1.5 Classes

- Total : 6 522 classes, dont 6 511 espèces (6 421 oiseaux) et 11 classes hors espèces ; les espèces non aviaires sont donc 90, par soustraction (https://birdnet-team.github.io/BirdNET-Analyzer/stable/models.html, consulté le 10/12/2026).
- Classes hors espèces : Human non-vocal, Human vocal, Human whistle, Noise, Dog, Engine, Environmental, Fireworks, Gun, Power tools, Siren ; Noise et Environmental sont des classes auxiliaires d'entraînement que le modèle ne prédit jamais (https://birdnet-team.github.io/BirdNET-Analyzer/stable/faq.html, consulté le 10/12/2026).
- Variante : un autre dépôt de l'équipe écrit « 10 non-event classes » pour le même total de 6 522 (https://github.com/birdnet-team/BirdNET-Analyzer-Sierra, consulté le 10/12/2026).
- Répartition des 90 espèces non aviaires par groupe, nombre d'amphibiens : non donnés sur les pages lues.
- Couverture géographique annoncée : mondiale, « plus de 6 000 espèces » (https://zenodo.org/records/15050749, consulté le 10/12/2026).

### 1.6 Données d'entraînement

- Volume : environ 10 millions d'extraits de 3 s, au plus 5 000 par espèce ; le jeu d'entraînement est le même depuis la V2.0 (commentaire du mainteneur du 6 décembre 2023, https://github.com/birdnet-team/BirdNET-Analyzer/issues/177, consulté le 10/12/2026). Soit de l'ordre de 8 300 heures, par simple multiplication (calcul fait ici, pas un chiffre du fournisseur).
- Sources : environ 90 % d'enregistrements focaux de Xeno-canto et de la Macaulay Library ; le reste vient des paysages sonores de BirdCLEF et d'une part de données propriétaires, dont celles de l'application BirdNET (commentaire du 20 octobre 2023, https://github.com/birdnet-team/BirdNET-Analyzer/issues/177, consulté le 10/12/2026).
- Biais géographique reconnu par les auteurs : pour le modèle d'aire de répartition, l'Amérique du Nord et du Sud, l'Europe, l'Inde et l'Australie sont bien couvertes, de grandes parties de l'Afrique et de l'Asie sous-représentées (https://github.com/birdnet-team/BirdNET-Analyzer/discussions/234, consulté le 10/12/2026). Pour le modèle acoustique, aucune déclaration de biais sur les pages lues.
- Mesure par région publiée par l'équipe (WABAD, précision moyenne par région, espèces communes aux modèles) : BirdNET 2.4 obtient 0,372 en Amérique du Nord, 0,333 en Europe, 0,346 en Amérique centrale et Caraïbes, 0,311 en Amérique du Sud (17 sites, 394 espèces), 0,269 en Afrique, 0,413 en Asie (2 sites), 0,399 en Océanie (https://raw.githubusercontent.com/birdnet-team/birdnet-V3.0-dev/main/docs/wabad.md, consulté le 10/12/2026).
- Évaluation indépendante (secondaire) : Funosas et al. 2026, Ecological Indicators 182, 114550, trouvent BirdNET meilleur en Europe et dans les Amériques, nettement moins bon en Afrique et en Asie, et relient l'écart au nombre d'enregistrements disponibles dans Xeno-canto et la Macaulay Library ; la version de BirdNET n'est pas dite dans le billet lu (https://bou.org.uk/?p=170077, consulté le 10/12/2026).
- Néotropiques, Amazonie : rien de spécifique dans les sources du fournisseur.

### 1.7 Recommandations pour le transfert

- Quand entraîner : seulement si l'espèce manque ; vérifier d'abord si une classe existante peut servir de substitut (https://birdnet-team.github.io/BirdNET-Analyzer/stable/best-practices/training.html, consulté le 10/12/2026).
- Méthode : un classifieur entraîné sur les embeddings de BirdNET (1 024 valeurs pour la 2.4), un dossier par classe, des fichiers de 3 s de préférence, des conditions variées (heures, météo, lieux) (https://birdnet-team.github.io/BirdNET-Analyzer/stable/best-practices/training.html, consulté le 10/12/2026).
- Classe de fond : un dossier nommé `noise`, `other`, `background` ou `silence` sert de classe négative et n'est pas une sortie du classifieur (https://birdnet-team.github.io/BirdNET-Analyzer/stable/best-practices/training.html, consulté le 10/12/2026).
- Réglages par défaut : taux d'apprentissage de 0,01 pour la 2.4, 50 époques au plus avec arrêt anticipé ; un jeu de test séparé est recommandé (https://birdnet-team.github.io/BirdNET-Analyzer/stable/best-practices/training.html, consulté le 10/12/2026).
- Effectif : une version plus ancienne du README recommandait au moins 100 fichiers audio par espèce (https://github.com/birdnet-team/BirdNET-Analyzer-Sierra, consulté le 10/12/2026) ; la page actuelle ne donne plus de nombre.
- Sons hors plage : filtre passe-bande et changement de vitesse pour ramener des signaux ultrasonores ou infrasonores dans la plage du modèle, à appliquer aussi à l'inférence (https://birdnet-team.github.io/BirdNET-Analyzer/stable/best-practices/training.html, consulté le 10/12/2026).
- Compatibilité : un classifieur ne fonctionne qu'avec le modèle de base sur lequel il a été entraîné ; les résultats de la 2.4 et de la 3.0 ne se mélangent pas (https://birdnet-team.github.io/BirdNET-Analyzer/stable/whats-new.html, consulté le 10/12/2026).
- Recherche par similarité sur les embeddings : cosinus, produit scalaire ou distance euclidienne, pour explorer un jeu et rassembler des données d'entraînement (https://birdnet-team.github.io/BirdNET-Analyzer/stable/best-practices/embeddings.html, consulté le 10/12/2026).
- Dans bacpipe : entrée `birdnet`, 1 024 dimensions, 48 kHz, 3 s, « CNN, EffNetB0 » (https://pypi.org/project/bacpipe/, consulté le 10/12/2026).

## 2. BirdNET+ V3.0 (version finale 3.0.1)

### 2.1 Éditeur, date, version, publication de référence

- Fiche Zenodo « BirdNET+ V3.0 model files », version 3.0.1 publiée le 19 novembre 2026, DOI 10.5281/zenodo.24362980 ; auteurs Mario Lasseck (TU Chemnitz et Museum für Naturkunde Berlin, contact), Maximilian Eibl (TU Chemnitz), Holger Klinck (Cornell Lab of Ornithology), Stefan Kahl (Cornell et TU Chemnitz, chef de projet) ; 18 fichiers, 3,4 Go (https://zenodo.org/records/24362980, consulté le 10/12/2026).
- Historique des versions du même enregistrement : Preview 1 (10/11/2025, modèle « EUNA 1K »), Preview 2 (17/11/2025, « EUNA 1K »), Preview 3 (14/01/2026, « Global 11K »), Preview 3.1 (15/06/2026, « Global 11K »), 3.0 (13/11/2026, « Global 12K »), 3.0.1 (19/11/2026) (https://zenodo.org/api/records/24362980/versions?size=25, consulté le 10/12/2026).
- Ce que change la 3.0.1 : réexport avec corrections de conversion (plus de NaN sur une entrée silencieuse en ONNX et TFLite FP16, ONNX FP16 en précision mixte, seconde sortie renommée « embeddings », spectrogramme sans opérateur STFT) ; poids, classes et étiquettes inchangés par rapport à la 3.0 (https://zenodo.org/records/24362980, consulté le 10/12/2026).
- Publication de référence : aucun article ni preprint décrivant la V3 n'est cité ; la citation demandée est la fiche Zenodo (Lasseck, Eibl, Klinck, Kahl 2026) ; la description technique tient dans `docs/model.md` et `docs/wabad.md` du dépôt (https://raw.githubusercontent.com/birdnet-team/birdnet-V3.0-dev/main/README.md, consulté le 10/12/2026).
- Le README de BirdNET-Analyzer, dont la 3.0 est le modèle par défaut, continue de demander la citation de Kahl et al. 2021 (https://github.com/birdnet-team/BirdNET-Analyzer, consulté le 10/12/2026).

### 2.2 Licence

- Code (dépôt birdnet-V3.0-dev, BirdNET-Analyzer) : licence MIT (https://raw.githubusercontent.com/birdnet-team/birdnet-V3.0-dev/main/README.md, consulté le 10/12/2026).
- Poids de la 3.0 et de la 3.0.1 : Apache License 2.0 (métadonnée Zenodo `apache2.0`) ; le fichier MODEL_LICENSE.txt porte le titre « Apache License 2.0 — Model Weights », un copyright 2026 de « The BirdNET Team », et couvre les modèles audio V3.0 et le Geomodel dans tous leurs formats (https://zenodo.org/records/24362980/files/MODEL_LICENSE.txt?download=1, consulté le 10/12/2026).
- Restrictions : à la lecture, le texte ne contient ni clause non commerciale, ni partage à l'identique, ni restriction sur les sorties ; les obligations sont celles d'Apache 2.0 (conserver la licence et les mentions en cas de redistribution) (https://zenodo.org/records/24362980/files/MODEL_LICENSE.txt?download=1, consulté le 10/12/2026).
- Politique d'usage acceptable (ACCEPTABLE_USE.txt) : l'en-tête de la licence dit qu'elle n'ajoute pas de condition ; citation : « does not add conditions to this license » (https://zenodo.org/records/24362980/files/MODEL_LICENSE.txt?download=1, consulté le 10/12/2026).
- Contenu de cette politique : usages encouragés (recherche sur la biodiversité, conservation, éducation, science participative) ; usages proscrits (braconnage et exploitation illégale de la faune, localisation d'espèces sensibles pour nuire, systèmes d'armes et ciblage ou surveillance militaires visant à nuire, surveillance clandestine de personnes, usage illégal) ; attentes de rigueur (citer BirdNET, dire la version et la précision du modèle, distinguer prédiction et observation vérifiée) (https://zenodo.org/records/24362980/files/ACCEPTABLE_USE.txt?download=1, consulté le 10/12/2026).
- Redistribution et modèles dérivés : la politique demande qu'un dérivé ou une redistribution prenne un nom et une image distincts et n'emploie pas « BirdNET », « BirdNET+ » ou « BirdNET V3.0 » d'une façon qui suggère un aval, sauf permission écrite (https://zenodo.org/records/24362980/files/ACCEPTABLE_USE.txt?download=1, consulté le 10/12/2026).
- Usage commercial, organisme public, ONG, embeddings, classifieur dérivé : aucune règle propre dans la politique d'usage ; seule la FAQ dit qu'un classifieur personnalisé suit la licence de son modèle de base, donc Apache 2.0 pour la 3.0 (https://birdnet-team.github.io/BirdNET-Analyzer/stable/faq.html, consulté le 10/12/2026).
- Licence commerciale : aucune procédure n'est décrite, et la licence Apache 2.0 n'en demande pas ; contact pour signaler un mésusage ou une question d'éthique : l'adresse générique de l'équipe (https://zenodo.org/records/24362980/files/ACCEPTABLE_USE.txt?download=1, consulté le 10/12/2026).
- Point de contrôle source (16 852 classes) : la fiche le présente comme destiné à la recherche (https://zenodo.org/records/24362980, consulté le 10/12/2026).
- Changement de licence, préversions : les quatre préversions sont sous CC BY-SA 4.0 avec un fichier TERMS_OF_USE.txt (https://zenodo.org/api/records/24362980/versions?size=25, consulté le 10/12/2026).
- Termes de la Preview 1 : modèles expérimentaux, fournis pour la recherche et l'évaluation (« Provided solely for research and evaluation »), attribution et partage à l'identique des dérivés, interdiction du braconnage et de tout usage militaire, sans garantie (https://zenodo.org/records/17571190/files/TERMS_OF_USE.txt?download=1, consulté le 10/12/2026).
- Termes de la Preview 3.1 : mêmes clauses ; l'usage commercial y est expressément permis (« You may use (including commercially) »), sous réserve des interdictions de la section 5, qui priment sur la licence (https://zenodo.org/records/20703646/files/TERMS_OF_USE.txt?download=1, consulté le 10/12/2026).
- Résumé du changement : 2.4 non commerciale avec partage à l'identique (CC BY-NC-SA 4.0) ; préversions 3.0 commerciales permises mais partage à l'identique et interdiction militaire contraignante (CC BY-SA 4.0 + termes) ; 3.0 et 3.0.1 finales permissives (Apache 2.0), les interdits passant dans une politique d'usage que la licence dit non contraignante (sources des puces ci-dessus, consultées le 10/12/2026).
- Geomodel et taxonomie : le Geomodel est sous Apache 2.0 avec sa propre politique d'usage ; les noms traduits viennent de la BirdNET+ Taxonomy, sous CC BY-SA 4.0 (https://github.com/birdnet-team/birdnet, consulté le 10/12/2026).
- Licences des données d'entraînement : non mentionnées dans le README ni dans `docs/model.md` (https://raw.githubusercontent.com/birdnet-team/birdnet-V3.0-dev/main/README.md, consulté le 10/12/2026).

### 2.3 Architecture

- Type et famille : réseau convolutif, tronc EfficientNetV2-S initialisé avec des poids ImageNet-21k (modèle timm `tf_efficientnetv2_s_in21k`) (https://raw.githubusercontent.com/birdnet-team/birdnet-V3.0-dev/main/docs/model.md, consulté le 10/12/2026).
- Nombre de couches, de blocs et de paramètres : non donnés par le fournisseur ; coût annoncé de 1,38 GMAC par seconde d'audio ; fichier FP32 de 345 Mo, version élaguée à une tête d'environ 70 Mo (https://raw.githubusercontent.com/birdnet-team/birdnet-V3.0-dev/main/docs/model.md et https://zenodo.org/records/24362980, consultés le 10/12/2026).
- Repère sur le tronc seul : la carte timm du modèle ImageNet-21k annonce environ 48,2 M de paramètres et une carte de caractéristiques finale à 1 280 canaux ; ce n'est pas le compte de BirdNET+ (https://huggingface.co/timm/tf_efficientnetv2_s.in21k, consulté le 10/12/2026).
- Entrée : forme d'onde mono à 32 kHz, en float32 entre −1 et 1, de longueur variable ; l'entraînement a porté sur des extraits de 2 à 12 s environ, les scripts découpent en fenêtres de 3 s ; les formats Core ML et SavedModel exigent 3 s exactement (96 000 échantillons) (https://raw.githubusercontent.com/birdnet-team/birdnet-V3.0-dev/main/README.md, consulté le 10/12/2026).
- Spectrogramme, calculé dans le modèle : FFT de 2 048 points, pas de 512 échantillons (62,5 trames par seconde), 1 025 bins ramenés à 128 bandes mel jusqu'à 15 kHz environ, compression logarithmique, redimensionné à 224 pixels de haut, largeur selon la durée ; fréquence minimale non dite (https://raw.githubusercontent.com/birdnet-team/birdnet-V3.0-dev/main/docs/model.md, consulté le 10/12/2026).
- Embedding : 1 280 dimensions, seconde sortie du modèle (`embeddings`), tirée de la carte de caractéristiques du tronc ; le pooling exact qui donne le vecteur n'est pas précisé (https://raw.githubusercontent.com/birdnet-team/birdnet-V3.0-dev/main/docs/model.md, consulté le 10/12/2026).

### 2.4 Logits

- Trois têtes multi-étiquettes sur la même carte de caractéristiques : pooling global GeM (moyenne généralisée sur le temps et la fréquence) suivi d'un classifieur linéaire ; attention temporelle par classe ; attention fréquentielle par classe (https://raw.githubusercontent.com/birdnet-team/birdnet-V3.0-dev/main/docs/model.md, consulté le 10/12/2026).
- Combinaison : pondération 0,40 (GeM), 0,35 (temporelle), 0,25 (fréquentielle) ; les modèles élagués ne gardent qu'une tête et s'écartent du modèle complet jusqu'à 0,14 environ en score (https://raw.githubusercontent.com/birdnet-team/birdnet-V3.0-dev/main/docs/model.md, consulté le 10/12/2026).
- Activation : une sigmoïde par classe ; les scores sont indépendants, ne somment pas à 1 et ne sont pas des probabilités calibrées ; 0,25 est proposé comme seuil de départ (sur WABAD, 65 % des cris annotés ont une fenêtre à 0,25 ou plus pour la bonne espèce) (https://raw.githubusercontent.com/birdnet-team/birdnet-V3.0-dev/main/README.md, consulté le 10/12/2026).
- Les scores de la 3.0 ne sont pas ceux de la 2.4 pour un même son : les seuils ne se reportent pas d'un modèle à l'autre (https://birdnet-team.github.io/BirdNET-Analyzer/stable/whats-new.html, consulté le 10/12/2026).
- Perte : pour chaque tête, entropie croisée binaire sur les logits plus perte focale sigmoïde ; la perte totale combine les trois têtes ; la perte focale répond au déséquilibre entre classes fréquentes et rares (https://raw.githubusercontent.com/birdnet-team/birdnet-V3.0-dev/main/docs/model.md, consulté le 10/12/2026).
- Entraînement : Adam, taux de 0,001, planification cosinus avec échauffement, lots de 42, 40 époques ; mixup audio et bruit, durées variables, transformations en temps et en fréquence, lissage des étiquettes, pseudo-étiquettes remplaçant les cibles avec une probabilité de 85 % quand elles existent (https://raw.githubusercontent.com/birdnet-team/birdnet-V3.0-dev/main/docs/model.md, consulté le 10/12/2026).
- Métadonnées : aucune mention d'un usage du lieu ou de la date dans le modèle acoustique ; le BirdNET+ Geomodel est un modèle séparé (latitude, longitude, semaine de 1 à 48) qui rend des logits à passer dans une sigmoïde et sert à filtrer les détections (https://zenodo.org/records/24362980, consulté le 10/12/2026).
- Couverture du Geomodel : 11 655 des 11 725 classes ; les classes non couvertes, dont toutes les classes non animales, ne sont jamais filtrées ; seuil recommandé de 0,1 (https://raw.githubusercontent.com/birdnet-team/birdnet-V3.0-dev/main/README.md, consulté le 10/12/2026).

### 2.5 Classes

- Total : 11 725 classes, soit 11 709 espèces animales et 16 classes non animales ; le point de contrôle source a été entraîné sur 16 852 classes (https://zenodo.org/records/24362980, consulté le 10/12/2026).
- Répartition : 9 788 oiseaux, 802 insectes, 649 amphibiens, 419 mammifères (humain compris), 35 poissons, 15 reptiles, 1 arachnide (https://zenodo.org/records/24362980, consulté le 10/12/2026).
- Classes non animales : Aircraft, Boat, Chainsaw, Engine, Explosion, Fire, Fireworks, Gun, Hammer, Motor vehicle, Music, Power tool, Sawing, Siren, Train, Vehicle horn (https://birdnet-team.github.io/BirdNET-Analyzer/stable/faq.html, consulté le 10/12/2026). Ni pluie ni vent dans cette liste, alors que la fiche de la Preview 1 les annonçait parmi les classes à venir (https://zenodo.org/records/17571190, consulté le 10/12/2026).
- Les humains forment une seule classe, « Human », rangée parmi les mammifères, là où la 2.4 avait trois classes de sons humains (https://birdnet-team.github.io/BirdNET-Analyzer/stable/whats-new.html, consulté le 10/12/2026).
- Couverture géographique annoncée : mondiale (« Global 12K ») ; les deux premières préversions ne couvraient qu'un millier d'espèces d'Europe et d'Amérique du Nord (« EUNA 1K ») (https://zenodo.org/api/records/24362980/versions?size=25, consulté le 10/12/2026).
- Variante mobile : le modèle de l'application BirdNET Live a 10 064 classes (10 048 espèces et les 16 classes non animales) (https://zenodo.org/records/24362980, consulté le 10/12/2026).

### 2.6 Données d'entraînement

- Sources et dates de dernière collecte : Macaulay Library (17/03/2026), iNaturalist (12/01/2026), Xeno-canto (06/01/2026), Tierstimmenarchiv de Berlin (23/04/2025), Observation.org (28/12/2024), et des collections non publiques, dont des extraits validés par des collaborateurs (https://zenodo.org/records/24362980, consulté le 10/12/2026).
- Volume : environ 58 000 heures (https://raw.githubusercontent.com/birdnet-team/birdnet-V3.0-dev/main/docs/model.md, consulté le 10/12/2026).

| Groupe | Classes | Audio d'entraînement | Médiane par classe |
|---|---:|---:|---:|
| Oiseaux | 9 788 | 55 200 h | 68 min |
| Insectes | 802 | 860 h | 21 min |
| Amphibiens | 649 | 970 h | 20 min |
| Mammifères | 419 | 960 h | 24 min |
| Autres animaux | 51 | 140 h | 12 min |
| Sons non animaux | 16 | 90 h | 2,3 h |
| Ensemble | 11 725 | 58 200 h | 57 min |

- Source du tableau : https://raw.githubusercontent.com/birdnet-team/birdnet-V3.0-dev/main/docs/model.md, consulté le 10/12/2026.
- Déséquilibre reconnu : la moitié des classes a moins d'une heure d'audio, les plus rares moins d'une minute ; les scores des classes à quelques minutes d'audio sont moins fiables et leurs détections à vérifier de plus près (https://raw.githubusercontent.com/birdnet-team/birdnet-V3.0-dev/main/docs/model.md, consulté le 10/12/2026).
- Données tenues à l'écart de l'entraînement : WABAD et BirdSet (pour BirdSet, n'utiliser que les jeux de test en paysage sonore, sa partie d'entraînement recoupant Xeno-canto) ; l'équipe ne peut pas exclure que des enregistrements de test partagent des sites ou des preneurs de son avec l'entraînement (https://raw.githubusercontent.com/birdnet-team/birdnet-V3.0-dev/main/docs/model.md, consulté le 10/12/2026).
- Biais géographique : pas de déclaration explicite ; la mesure par région sur WABAD (précision moyenne) en tient lieu : Amérique du Nord 0,678, Europe 0,645, Amérique centrale et Caraïbes 0,624, Amérique du Sud 0,556 (17 sites, 394 espèces), Océanie 0,515, Asie 0,504 (2 sites), Afrique 0,452 (4 sites) ; ensemble 0,552 contre 0,272 pour la 2.4 (https://raw.githubusercontent.com/birdnet-team/birdnet-V3.0-dev/main/docs/wabad.md, consulté le 10/12/2026).
- Néotropiques, Amazonie : les termes ne sont pas employés ; l'Amérique du Sud est la région où l'avance de la V3.0 sur le deuxième modèle (BirdCODE, 0,504) est la plus grande ; ces chiffres ne portent que sur des oiseaux (https://raw.githubusercontent.com/birdnet-team/birdnet-V3.0-dev/main/docs/wabad.md, consulté le 10/12/2026).
- Site du projet : le modèle est dit entraîné sur des milliers d'heures de vocalisations issues de grandes collections publiques comme Xeno-canto et la Macaulay Library (https://birdnet.cornell.edu/about/, consulté le 10/12/2026).

### 2.7 Recommandations pour le transfert

- Usages annoncés des embeddings : recherche par similarité, regroupement, entraînement de petits classifieurs pour des sons absents de l'entraînement (https://raw.githubusercontent.com/birdnet-team/birdnet-V3.0-dev/main/README.md, consulté le 10/12/2026).
- Banc d'essai de transfert de l'équipe (probeBench) : 15 tâches publiques, une régression logistique par tâche sur embeddings figés, découpages groupés (aucun enregistrement, site ou individu des deux côtés) ; moyennes : Perch 2.0 0,787, AudioProtoPNet-20 0,774, BirdNET+ V3.0 0,757, BirdNET V2.4 0,752, BirdCODE 0,728, référence log-mel 0,615 (https://raw.githubusercontent.com/birdnet-team/birdnet-V3.0-dev/main/README.md, consulté le 10/12/2026).
- Lecture par tâche : la V3.0 est la meilleure sur les paysages sonores arctiques et les petits rorquals, bonne sur les gibbons, les baleines franches et ESC-50, en retrait sur les chauves-souris et l'identification d'individus ; aucune tâche sur les amphibiens n'est citée ; le fournisseur renvoie à ces résultats par tâche avant d'entraîner un classifieur sur des sons non aviaires (https://raw.githubusercontent.com/birdnet-team/birdnet-V3.0-dev/main/README.md, consulté le 10/12/2026).
- Dans BirdNET-Analyzer : classifieur entraîné sur les embeddings de la 3.0 (1 280 valeurs), taux d'apprentissage de 0,1, 50 époques au plus avec arrêt anticipé ; le réglage automatique (50 combinaisons) a fait jeu égal avec les réglages fixes sur la plupart des jeux, pour un temps bien plus long (https://birdnet-team.github.io/BirdNET-Analyzer/stable/best-practices/training.html, consulté le 10/12/2026).
- Mode « append » ou « replace » : le classifieur ajoute ses classes à celles de BirdNET ou les remplace ; un classifieur détaché prend l'embedding en entrée et sort des probabilités sur la 3.0 (https://birdnet-team.github.io/BirdNET-Analyzer/stable/best-practices/training.html, consulté le 10/12/2026).
- Seuils : des seuils par espèce aident, certaines espèces étant bien classées mais avec des scores bas ; le maximum par espèce sur les fenêtres donne un résumé simple de présence ; le recouvrement des fenêtres aide aux frontières (https://raw.githubusercontent.com/birdnet-team/birdnet-V3.0-dev/main/README.md, consulté le 10/12/2026).
- Entrée silencieuse : les modèles élagués peuvent donner environ 0,25 sur du silence ; sauter ces fenêtres ou monter le seuil (https://raw.githubusercontent.com/birdnet-team/birdnet-V3.0-dev/main/README.md, consulté le 10/12/2026).
- Dans bacpipe : entrée `birdnet_v3`, 1 280 dimensions, 32 kHz, longueur variable (3 s par défaut), « CNN, EffNetv2s » ; à la date de consultation, la page pointe vers les poids de la Preview 3.1 (enregistrement 20703646, sous CC BY-SA 4.0) et non vers la 3.0.1 (https://pypi.org/project/bacpipe/, consulté le 10/12/2026). Article de bacpipe : Kather, Haupert, Ghani, Stowell 2026, arXiv:2604.11560 (https://arxiv.org/abs/2604.11560, consulté le 10/12/2026).

## 3. Non trouvé ou incertain

- Mode de lecture : toutes les pages ont été lues par un outil qui rend un résumé. Les courtes citations entre guillemets et les chiffres sont à recontrôler sur l'original ; les fichiers MODEL_LICENSE.txt, ACCEPTABLE_USE.txt et TERMS_OF_USE.txt en particulier sont à lire en entier avant toute affirmation juridique sur une diapositive.
- Licence de la 2.4, contradiction : CC BY-NC-SA 4.0 dans les README et la documentation, CC BY-NC 4.0 sur la fiche Zenodo 15050749. Laquelle s'applique aux fichiers téléchargés depuis Zenodo n'est pas tranché par les sources.
- Licence commerciale de la 2.4 : aucune procédure ni interlocuteur dédié trouvés ; seule l'adresse générique de l'équipe apparaît. Aucune phrase du fournisseur sur l'usage par un organisme public ou une ONG, ni sur le statut des sorties (embeddings, détections), pour aucun des deux modèles.
- Usage commercial de la 3.0.1 : il découle de l'absence de clause non commerciale dans Apache 2.0 ; aucune page lue ne dit en toutes lettres « usage commercial permis » pour la version finale (la phrase n'existe que dans les termes des préversions).
- Portée de la phrase de la FAQ sur les classifieurs dérivés : elle parle des modèles entraînés « avec BirdNET-Analyzer » ; rien n'est dit d'une tête entraînée hors de l'outil sur des embeddings exportés.
- Nombre de paramètres, de couches et de blocs de la 2.4 : absents des sources primaires. Un résultat de recherche attribue « environ 6,5 M » de paramètres à l'article SEABAD (arXiv:2605.20853), mais le texte du PDF n'a pas pu être lu : non vérifié.
- Nombre de paramètres de la 3.0 : non publié. La taille du fichier FP32 (345 Mo) laisse attendre de l'ordre de 86 M de valeurs à 4 octets, têtes comprises : estimation faite ici, pas un chiffre du fournisseur.
- Perte d'entraînement, augmentation et éventuelles têtes auxiliaires de la 2.4 : non publiées (code d'entraînement non diffusé).
- Fonction d'activation de la 2.4 : la sigmoïde est déduite de la documentation de `--sensitivity` et du fait que le classifieur détaché sort des logits ; aucune page ne l'écrit comme une propriété du modèle, et la formule exacte du décalage n'est pas donnée.
- Amphibiens dans la 2.4 : le nombre n'est donné nulle part ; seul le total de 90 espèces non aviaires se déduit (6 511 − 6 421). Le compter demanderait de croiser le fichier d'étiquettes avec une taxonomie.
- Classes hors espèces de la 2.4 : 11 selon la documentation et la FAQ, 10 selon le README d'un autre dépôt de l'équipe.
- Volume d'entraînement de la 2.4 en heures : non donné ; seul « environ 10 millions d'extraits de 3 s » figure dans un commentaire de 2023. Répartition géographique de ces données : non donnée.
- Biais géographique du modèle acoustique : aucune déclaration explicite des auteurs, ni pour la 2.4 ni pour la 3.0 ; seuls les résultats WABAD par région et l'étude indépendante de Funosas et al. 2026 en parlent. Rien sur l'Amazonie ni sur les Néotropiques en tant que tels, et rien sur les amphibiens par région.
- Couche et pooling de l'embedding de la 3.0 : « tiré de la carte de caractéristiques du tronc », sans précision (moyenne, GeM ou autre).
- Fréquence minimale du spectrogramme de la 3.0 : non dite.
- Versions du Geomodel : la fiche Zenodo parle du Geomodel V3.0.5 (14 057 classes), la documentation de BirdNET-Analyzer du V3.0.4 (14 082 classes), le README de birdnet-V3.0-dev d'un Geomodel V4.0 (17 612 espèces). Les trois existent peut-être côte à côte ; non démêlé.
- Liste complète des 15 tâches de probeBench et scores par tâche : non trouvés dans le README lu ; aucune tâche sur les anoures n'y est mentionnée.
- Article de 2021 : la page de l'éditeur a refusé la lecture automatique (erreur 403) ; les faits viennent des métadonnées Crossref et OpenAlex (résumé), pas du texte intégral.
- Hugging Face : aucun dépôt officiel de l'équipe BirdNET n'a été trouvé ; les dépôts vus sont des miroirs ou conversions de tiers (non utilisés ici comme sources).
- Pages introuvables (erreur 404) : https://birdnet-team.github.io/BirdNET-Analyzer/models.html (remplacée par la version sous `/stable/`), https://birdnet-team.github.io/birdnet/models.html, https://birdnet-team.github.io/birdnet-live-app/terms/.
