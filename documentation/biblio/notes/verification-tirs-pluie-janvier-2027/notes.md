# Tirs et pluie : vérification des références (01/01/2027)

Les références citées pour les tirs et la pluie ont été comparées à leur page publique d'origine quand elle s'ouvrait et quand elle était en HTML ou XML. Celles qui n'existent qu'en PDF ne l'ont pas été : elles sont nommées plus bas, sous « Ce qui n'a pas été contrôlé ». Ce texte donne le résultat, source par source, puis les corrections prêtes à appliquer. Aucun autre document n'a été modifié.

## L'essentiel

- **Aucune conclusion du dépôt n'est renversée, mais quarante-neuf passages sont à corriger.** La plupart des chiffres vérifiables sont justes. Une même erreur revient souvent à plusieurs endroits, d'où ce nombre.
- **Saripalli et al. 2026 a été jugé sur le jeu du Belize**, le même que le nôtre. Cette étude n'apporte donc pas un second terrain indépendant. Elle est aussi relue, contrairement à ce que nous écrivions.
- **Un réseau de détection de pluie en forêt amazonienne existe** (Cavalcante et al. 2026). Nous écrivions n'en avoir trouvé aucun.
- **Les chiffres de Xavier et al. ne se contredisent pas** : 0,59 et 0,77 sont des r², 0,79 est une corrélation. Il manquait un point : leur jeu en terrain ouvert ne montre aucune corrélation significative.
- **« Tous les détecteurs forestiers travaillent à 8 kHz » est faux** : deux travaillent à 4 kHz, et les réglages de celui de Vu et al. ne sont pas connus.
- **« Tirs fiables à 25 m seulement » est trompeur** : c'était un haut-parleur, moins fort qu'un vrai tir. Ce chiffre n'est pas une portée.
- **Le test de pluie hors site d'Alkhatib et al. surestime les pluies faibles et modérées.** Nous écrivions l'inverse : la sous-estimation des fortes pluies vient du test sur site.
- **Certains chiffres restent sans contrôle**, surtout ceux de hardRain et de Katsis et al. hors résumé : ils ne sont que dans des PDF, qu'il ne fallait pas télécharger.

## Méthode et limites

Documents relus : `biblio.md`, l'état de l'art du 02/12/2026, la veille de janvier 2027, leurs notes sur les tirs et la pluie, et les lignes de références des PROTOCOLE et RAPPORT de `scripts/signal_tirs` et `scripts/signal_pluie`. Leurs liens ont été recensés par un script : 224 adresses différentes dans les sections 1 et 2 de l'état de l'art et dans six fichiers de notes. Toutes n'ont pas pu être lues. Les sources sur le kwata ne sont pas dans ce travail.

Niveaux de lecture. « Texte » : le passage utile a été lu dans le texte intégral en HTML ou XML, pas l'article entier. « Résumé » : résumé de l'éditeur, de Crossref, d'OpenAlex ou du dépôt. « Notice » : auteurs, titre, revue, pages, sans résumé. « Fiche » : page du jeu de données, du code ou de l'organisme. « Page tierce » : un autre article ou un moteur de recherche.

Verdicts. « Juste » : la source dit la même chose. « À corriger (C…) » : voir la correction de ce numéro. « Invérifiable » : la page ne s'ouvre pas ou le chiffre n'est que dans un PDF ; cela ne veut pas dire faux.

Dans la colonne « chez nous », EA désigne l'état de l'art du 02/12/2026, V la veille, B `biblio.md`, NC `notes/coups-de-feu-pluie-kwata/`, NJ les notes de janvier 2027.

## Coups de feu

| Affirmation | Chez nous | Ce que dit la source | Lecture | Verdict |
|---|---|---|---|---|
| Katsis et al. 2022 : 597 tirs et 28 195 fonds d'apprentissage, précision 0,85 à rappel 0,95, 0,57 sur un autre site | EA 3, 5 ; B | mêmes chiffres ; 150 tirs et 7 044 fonds en validation ; le rappel de toute la chaîne est estimé à 0,80, et 0,95 est celui du réseau seul | résumé, fiche | juste |
| Katsis et al. 2022 : 35 alertes sur l'autre site, à plus de 60 km ; précision de 0,05 à 0,10 avec moins de fonds | EA 5 ; B | pas dans le résumé | – | invérifiable (PDF) |
| Jeu du Belize : 749 tirs, 35 239 fonds, 4,09 s, 8 kHz, CC BY 4.0 | EA 1 | identique | fiche | juste |
| Prince et al. 2019 : précision 0,92, rappel 0,64, F1 0,75, 145 faux positifs par heure ; réseau 0,97, 0,80, 0,88 et 80,7 | EA 1 ; B | identique ; 240 faux positifs sur 2 970 fonds | texte | juste |
| Prince et al. 2019 : rappel de 0,84 jusqu'à 500 m, « très faible au-delà de 800 m », « near zero at 800–1000 m » | EA 1 ; B ; NC | 0,84 est imprimé, mais les effectifs du tableau 1 donnent 119 tirs sur 151 jusqu'à 500 m, soit 0,79 (calcul de nous) ; au-delà, 5 sur 18, 14 sur 31, 0 sur 21, 9 sur 13 et 1 sur 18 de 600 à 1 000 m : la baisse n'est pas régulière. **Ce tableau se contredit** : sept de ses dix taux imprimés ne sont pas le rapport de ses effectifs, par exemple 0,94 imprimé pour 29 sur 34 (0,85), 0,54 pour 23 sur 49 (0,47) et 0,25 pour 5 sur 18 (0,28). Nos comptes viennent des effectifs | texte | à corriger (C1, C2, C44) |
| Tous les détecteurs forestiers publiés travaillent à 8 kHz, ou « coupent à 2 kHz » | EA 1 ; NC ; `README.md` et `cibles.yaml` de `detecteurs/Gunshot/` | le détecteur de Cornell a des templates à 4 kHz (Branch et al. 2022) ; celui de Yoh et al. travaille à 4 kHz, de 10 à 1 200 Hz, donc sa coupure n'est pas à 2 kHz ; les réglages de Vu et al. 2024 n'ont pas été lus, et leurs sons publiés sont à 16 kHz selon notre recensement | texte, fiche | à corriger (C3, C32, C43, C45) |
| Branch et al. 2022 : 26 102 détections, 595 tirs, neuf templates, 30 jours de calcul et 30 de vérification | EA 1 | identique ; 2 671 jours d'enregistrement, seuil de 0,53 | texte | juste |
| Wrege et al. 2017 : précision « 0,0003 » | EA 1, 6 | absent du résumé ; chiffre rapporté par Katsis et al. | résumé | invérifiable, déjà signalé chez nous |
| Wrege et al. 2024 : 50 enregistreurs, 1 250 km², vérification à la main | EA 1 | identique ; le texte donne 319 tirs à un endroit et 322 à un autre | texte | juste |
| Astaras et al. 2023 : 62,4 % sur 6 816 tirs, 41,4 % des tirs de contrôle | EA 1 | identique ; 41,4 % correspond à 36 sur 87 ; le « 30 » que nous signalons n'a pas été retrouvé | texte | juste |
| Astaras et al. 2020 : portée de 1,2 km à Korup, moins de tirs quand il pleut | EA 1 | identique ; 766 tirs | texte | juste |
| Dobbins et al. 2020 : 1–2 000 Hz, 0,1–1,5 s, 50 tirs d'essai, 1,25 km | EA 1 | pas dans le résumé | résumé | invérifiable (PDF) |
| Martínez Pardo et al. 2022 : moins de tirs détectés sous forte pluie | EA 1 | identique ; 90 sites, 15 936 h, tirs à 43 sites, capacité prédictive de 82 % | résumé (dépôt de l'INTA) | juste |
| Martínez Pardo et al. 2022 : portée de 1,5 km | EA 1 | pas dans le résumé | résumé | invérifiable (PDF) |
| Vu et al. 2024 : 115 tirs à 30 sites sur 64, F1 supérieur à 0,80, environ 0,52 au Belize | EA 1, 5 | identique ; ResNet18 mauvais | résumé | juste |
| Vu et al. 2024 : 0,93 tir par jour et par site | NC | le chiffre est dans le résumé ; il était marqué « non vérifié » | résumé | à corriger (C4) |
| Dhar 2026 : 935 000 paramètres, 35 980 extraits, 19 tirs et 129 fonds du Vietnam, trois capteurs, 1 000 simulations | EA 1 ; V ; B | identique ; les simulations portent sur le jeu du Vietnam, avec trois copies modifiées de chaque son | résumé | juste |
| Dhar 2026 : précision moyenne (AP) de 0,96 en validation, rappel réduit d'environ 1 % | EA 1 ; V ; B | identique ; 0,96 est bien mesuré sur la partie validation du Belize, et les auteurs disent que l'effet sur le terrain n'en découle pas | résumé | juste |
| Dhar 2025 : F1 de 0,91, taille réduite de 87 % | NC ; NJ | identique | résumé | juste |
| Sethi et al. 2020 : tirs reconnus à 25 m seulement, selon Katsis et al. | EA 1, 4 ; NC | sons joués à 1, 10, 25, 50 et 100 m sur dix sites du Sabah ; tirs et tronçonneuses ressortent jusqu'à 25 m. Le haut-parleur n'atteignait pas le niveau d'un vrai tir (110 dB à 1 m, selon la prépublication) : les auteurs écrivent que la portée réelle sera plus grande | texte | à corriger (C5, C26 à C31) |
| Huang 2025 : réseau sur microcontrôleur, pas de F1 absolu | EA 1 | gain de 2,6 % de F1 ; texte sous embargo jusqu'au 10/10/2027 | fiche | juste |
| ZSL, réserve du Dja : 267 jours, 350 Go, 1 746 détections, trois tirs | EA 1 | identique | fiche | juste |
| Saripalli et al. 2026 : AUC de 0,946 et 0,966, rappel de 0,24, 76,8 et 46,4 fausses alarmes par heure, feux d'artifice 42,5 %, orages 55,0 % | EA 1, 5 ; B | identique ; environ 11,1 h de fond pour les fausses alarmes | texte | juste |
| Saripalli et al. 2026 : lien avec le jeu du Belize « non confirmé » | EA 1, 6 | la déclaration de disponibilité donne l'adresse du jeu de terrain : Mendeley Data, doi 10.17632/x48cwz364j.3, c'est-à-dire le jeu du Belize, version 3 | texte | à corriger (C6, C7, C33, C34) |
| Saripalli et al. 2026 : statut de relecture non visible | EA 1, 6 ; NC | reçu le 09/10/2026, révisé le 31/10, accepté le 04/11, publié le 07/11 | texte | à corriger (C7, C8, C9) |
| Saripalli et al. 2026 : « sous-types de tirs », F1 macro, chute de 0,828 à 0,602 | EA 1, 4 | deux classes, supersonique ou subsonique, déduites du calibre ; 0,828 et 0,602 sont des exactitudes équilibrées, pas des F1 ; avec des calibres jamais vus, 0,59 | texte | à corriger (C10, C11) |
| Saripalli et al. 2026 : l'absence d'AudioSet fait tomber le rappel de 0,834 à 0,283 | EA 1 | chiffres exacts, en zéro-shot et sans seuil réglé ; à 5 % de faux positifs, le rappel passe de 0,917 à 0,726. Les auteurs parlent d'association et non d'effet causal, car la taille de lot et le choix du point de contrôle diffèrent aussi | texte | à corriger (C12) |
| Saripalli et al. 2026 : l'étude « montre » ou « souligne » l'apport d'AudioSet | EA 1, 5 ; NC ; `detecteur.yaml` de `detecteurs/Gunshot/` | même réserve : une association. Pour classer les tirs entre eux, les deux modèles sont à 1,3 point au plus l'un de l'autre, en zéro-shot comme avec une sonde | texte | à corriger (C46 à C49) |
| Morehead et al. 2019 : 98 %, puis 12 % et 46 % au stand | EA 5 | notice juste (IEEE Big Data 2019, p. 3038–3044) | notice | invérifiable (PDF) |
| Yoh et al. 2024 : détecteur « non retrouvé » | NC | réseau Koogu : 426 tirs d'apprentissage, 138 de test dans 131 enregistrements, 110 sites, CC BY-NC 4.0 ; aucune mesure de performance sur la fiche | fiche | à corriger (C13) |
| Yoh et al. 2024 : 9 274 faux positifs | V | 9 274 extraits, et 8 614 annotations de sons qui ne sont pas des tirs | fiche | à corriger (C14) |
| Table Dryad de Yoh et al. : 196 Mo, licence non nommée | NJ | 195 879 680 octets ; licence CC0 1.0 | fiche | à corriger (C15) |
| FASD13, partie « tirs » : 7 fichiers, 85 tirs, 38,33 h ; DRASDIC à 0,593 | V ; B ; NJ | identique ; les autres méthodes vont de 0,002 à 0,500 | texte | juste |
| Oliveira et al. 2026 : 24 parcelles, 1 500 ha, calibre 12 à 900 m | V ; B ; NJ | identique | résumé | juste |
| WCS Congo 2026 : 46 enregistreurs, 36 156 h, aucun tir | V ; NJ | identique ; réseau prévu pour 50 capteurs | fiche | juste |
| Verahrami et al. 2025 : occupation de 0,54 à 0,52 pendant 8 jours | NJ | identique | résumé | juste |
| Wang et al. 2026 : précision 0,869, rappel 0,819, 138 tirs et 140 autres sons, haut-parleur | NJ | identique ; 113 tirs reconnus sur 138 | texte | juste |
| Gurny et Quinn 2026 : environ 22 300 tirs, exactitude de 0,967 | NJ | 22 306 enregistrements, 96,66 % ; le résumé arrondit à 23 000 | texte | juste |
| C3GD : plus de 12 000 tirs, 45 armes, 18 calibres | EA 1 ; NJ | identique | résumé | juste |
| Jeu de Kabealo et al. : licence inconnue | EA 6 ; NC | CC BY 4.0 | fiche | à corriger (C7, C16) |
| UrbanSound8K : licence inconnue | EA 6 ; NC | CC BY-NC 4.0 sur Zenodo | fiche | à corriger (C7, C16) |
| DCASE 2017, VOICe, AudioSet (4 221 vidéos de tirs) | EA 1 ; NJ | identique | fiche | juste |
| Contrôleur de New York : 8 à 20 % d'alertes confirmées | NC | identique | fiche | juste |
| Edgeworth : 97,69 % pour 2019–2022 | NC | 97,69 % pour 2019–2021 et 97,63 % pour 2022 ; chiffres tirés des erreurs signalées par les clients | fiche | à corriger (C24) |
| Inspection générale de Chicago | NC | page inaccessible (certificat en erreur) | – | invérifiable |
| Maher 2007 : directivité, onde de choc | EA 1 ; `signal_tirs` | PDF seulement | – | invérifiable |
| Clavel et al. 2005 : détection de tirs dans le bruit, chiffres de faux rejets et de fausses alarmes | EA 1 ; NC | notice juste (ICME 2005, p. 1306–1309) ; les pourcentages ne sont pas dans le résumé | résumé | chiffres invérifiables (PDF) |
| Gerosa et al. 2007 : précision de 90 % pour 8 % de sons manqués, puis 15 % à 0 dB | EA 1 ; NC | 90 et 8 % sont dans le résumé, pas les 15 % à 0 dB | résumé | juste pour 90 et 8 % ; le reste est invérifiable (PDF) |
| Freire et Apolinário 2010 : corrélation à un template, ballons pris pour des tirs | EA 1 ; NC | le résumé confirme la méthode et l'essai dans le bruit ; « 9 ballons sur 22 » n'y est pas | résumé | chiffre invérifiable (PDF) |
| Maher, rapport NIJ de 2017 : mesures selon l'angle de tir | EA 1 ; NC | micros tous les 15° sur un arc de 3 m, durée et niveau étudiés selon l'angle ; ni l'écart de 20 dB ni les 0,3 à 2,5 ms ne sont dans le résumé | résumé | méthode juste, chiffres invérifiables (PDF) |
| Lynam et al. 2025 : revue des outils de surveillance, RFCx au Guatemala et au Honduras | EA 1 ; NC | identique ; aucune mesure de performance publiée pour RFCx | texte | juste |
| STPP 2022, critique de ShotSpotter | EA 1 ; NC | page refusée (403) | – | invérifiable |
| Ghani et al. 2023 : « les encodeurs appris sur les oiseaux battent ceux d'AudioSet sur toutes les tâches non aviaires » | EA 1 ; NC | vrai de Perch 1 et de BirdNET 2.3. Le troisième modèle d'oiseaux, Sierras, est sous AudioMAE sur les mammifères marins (0,72 contre 0,74). Les auteurs préviennent que leur découpage ne regroupe pas les extraits d'une même source, donc qu'il est optimiste | texte | à corriger (C38) |
| Haupert et al. : forêt néotropicale « peut-être en Guyane » | NC | le résumé le dit : Guyane et Jura ; la distance de détection varie jusqu'à 5 fois selon l'heure et la saison, surtout avec le bruit ambiant | résumé | à corriger (C41) |
| Hill et al. 2018 : tir de fusil reconnaissable jusqu'à 500 m, 1 km en continu | NC | identique | résumé | juste |
| Piña-Covarrubias et al. 2019, Beck et al. 2011, Chacón-Rodríguez et al. 2011, Raponi et al. | NC | moitié moins de capteurs ; notices justes ; six algorithmes comparés ; plus de 90 % sur 3 655 sons | résumé | juste |
| Dobbins et al. 2020 : tirs en hausse de 939 %, 45 emplacements | NC | identique (*Journal of Applied Ecology* 57(11), 2100–2111) | résumé | juste |
| Prépublications arXiv sur les tirs : 1708.03211, 1908.07517, 2108.07377, 2210.05917, 2506.20609, 2606.19568 | NC | chiffres retrouvés, dont F1 de 88,3 % et taux d'erreur de 0,22 pour la première | résumé | juste |
| Richard-Hansen et al. 2019 : titre non vérifié | NC | « Hunting in French Guiana Across Time, Space and Livelihoods », cinq sites, à dix ans d'écart | texte | à corriger (C42) |
| WCS Congo : presque 5 000 fichiers, 6,3 To | NC | la page lue ne donne pas ces chiffres ; elle parle de 50 enregistreurs sur 1 250 km² | fiche | invérifiable |
| Campaign Zero sur ShotSpotter | NC | 89 % est sur la page ; 86 % et 40 000 n'y sont pas | fiche | juste en partie |
| Code et jeux : dépôt de Katsis et al., FSD50K, YAMNet, PANNs, classes de BirdNET 2.4 et 3.0, sorties de Perch 2.0 | EA 1, 4 ; NC | identique ; BirdNET 2.4 a une classe de tir, aucune classe de pluie | fiche | juste |
| Allen 1978, « cité de mémoire » | `signal_tirs/RAPPORT.md` ; B | la référence existe : *Bulletin of the Seismological Society of America* 68(5), 1521–1532 ; `biblio.md` la donne déjà, juste | résumé | à corriger dans le rapport (C17) |

## Pluie

| Affirmation | Chez nous | Ce que dit la source | Lecture | Verdict |
|---|---|---|---|---|
| hardRain : jusqu'à 99 % en forêt tropicale, moins en milieu tempéré, environ 200 fichiers de 15 s | EA 2 ; B ; `signal_pluie` | identique | page tierce (résumé rendu par un moteur de recherche) | juste, à relire |
| hardRain : 99,67 et 99,75 %, 56 à 60 % en zone tempérée, sensibilité 86,27 % et spécificité 99,68 % | EA 2, 5 ; B | pages de Lancaster, de Manchester et de l'éditeur inaccessibles ce jour | – | invérifiable ce jour ; chiffres pris dans le PDF en décembre |
| hardRain : bandes de 0,6–1,2 et 4,4–5,6 kHz, GPL-3.0, jeu sous CC BY 4.0 | EA 2 ; `signal_pluie` | identique ; Brown et al. attribuent à Bedoya et al. la remarque sur 4,4–5,6 kHz | fiche, page tierce | juste |
| Bedoya et al. 2017 : 92,90 à 99,98 % | EA 2 ; B | identique ; 99,98 % ne vaut que pour la pluie modérée ou forte, d'après Brown et al. | page tierce | juste |
| Brown et al. 2019 : AUC de 0,9881, 95,8 %, pluie légère comptée comme absence | EA 2 | identique ; Bedoya réécrit 0,8691, Ferroudj 0,8660 | texte | juste |
| Ferroudj et al. 2014 : 93 % | EA 2 | notice juste (PRICAI, p. 104–116) ; page de QUT inaccessible | notice | invérifiable ce jour |
| Xavier et al. 2026 : 0,79 en Amazonie, 16 % d'événements manqués, 20 % de faux positifs | EA 2 | identique pour l'Amazonie ; 0,79 et ces deux taux viennent de la réponse des auteurs du 03/11/2026, le résumé dit environ 0,7 ; à Abidjan 18 % de faux positifs, en France 34 % d'événements manqués | texte (discussion) | à corriger (C18) |
| Xavier et al. 2026 : résultat en terrain ouvert | absent | aucune corrélation significative ; l'amplitude de la mesure change fortement d'une région à l'autre | résumé | à corriger (C18, C19) |
| Xavier et al. 2026 : 0,59 à 0,77 | NJ | ce sont des r² moyens : 0,59 sans lissage, 0,74 sur 10 minutes, 0,77 sur 15 ; en Amazonie 0,64, 0,77 et 0,81 | texte (discussion) | à corriger (C20) |
| Exposé voisin : corrélation moyenne de 0,7, erreur d'environ 0,02 | NJ | identique ; effectif non donné. Dans la prépublication, les auteurs disent avoir corrigé une erreur de calcul dans leur figure d'erreur : ne pas citer 0,02 | résumé | juste, à ne pas citer |
| Milan et al. 2026 : 92 et 83 %, puis 79 et 72 % | V ; NJ | 92,15 et 83,03 %, 79,14 et 71,57 % ; classes ramenées à effectif égal | résumé | juste |
| Aucun réseau de détection de pluie jugé en forêt tropicale | EA 2 ; NC | Cavalcante et al. 2026 en décrivent un | résumé | à corriger (C21, C39, C40) |
| Aucun jeu de forêt tropicale avec pluviomètre et enregistreur de suivi | EA 2 | celui de Xavier et al. 2024 en est un, avec des spectres et trois sons d'une minute ; il est déjà dans notre recensement | fiche | à corriger (C22) |
| Çoban et al. 2023 : 0,969 et 0,848, puis 0,911 et 0,712 | EA 2 | identique | texte | juste |
| CoarseSoundNet : 0,795 à 0,882 et 0,676 à 0,782 | EA 2 | identique | texte | juste |
| Quinn et al. 2022 : géophonie à 0,809 et 0,959 | EA 2 | le résumé ne donne qu'un F0,75 global de 0,88 | résumé | invérifiable (PDF) |
| Terranova et al. 2024 (vent) : 0,71 et 0,66, puis 0,91 et 0,92 | EA 2 | identique | résumé | juste |
| Alkhatib et al. 2023 : 0,874 sur site, R² de 0,523 hors site, 21 épisodes | EA 2, 5 ; NC | chiffres justes, mais 0,874 est une corrélation et 0,523 un R² : ils ne se comparent pas directement | texte | juste |
| Alkhatib et al. 2023 : hors site, sous-estimation au-delà de 60 mm/h | EA 2 | hors site, le modèle surestime, surtout les pluies faibles et modérées. C'est sur site qu'il prédit mal au-delà de 60 mm/h (erreur de 0,393 contre 0,195 en dessous) et sous-estime les fortes pluies à une minute ; `pluie_mesure_acoustique.md` le dit bien | texte | à corriger (C25) |
| SARID, Wang et al. 2024 : R² de 0,765, découpage 7 pour 3 | EA 2 ; NC | identique ; le résumé appelle ce chiffre une corrélation | texte | juste |
| SARID : licence de l'audio inconnue | EA 2, 6 | le dépôt dit le jeu « sous licence MIT » ; rien de propre à l'audio | fiche | à corriger (C7) |
| Avanzato et Beritelli 2020, Schnepper et al. 2023, Guo et al. 2019 | EA 2 ; NC | 75 et 93 % ; 69,2, 73,2 et 86,8 % ; 92,0 et 93,9 % | texte ou résumé | juste |
| Sánchez-Giraldo et al. 2020 : 18 336 minutes, 2 867 pluvieuses, 28 sites | EA 2 ; NC | identique, sens des effets compris | résumé | juste |
| Ulloa et al. 2019 : dix épisodes, 9,6 % de faux positifs | EA 2 ; B | identique ; le texte met le cumul sur 48 à 72 h devant la pluie des 24 h | texte | juste |
| Rouch et al. 2025 : 3 dB de perte sous la pluie | EA 2 | pas de version HTML | – | invérifiable (PDF) |
| Medwin et al. 1992, Nystuen 2001 : bulles et taille des gouttes | EA 2 | identique | résumé | juste |
| Fiallos-Salguero et al. 2025 : R² de 0,83 à 0,88 | NJ | identique | résumé | juste |
| Chirino et al. 2025, Sung et al. 2026 | V ; NJ | identique | résumé | juste |
| Bradfer-Lawrence et al. 2019 : égouttement après la pluie, sons du milieu gardés | EA 2 ; B ; NC | notice juste (*Methods in Ecology and Evolution* 10(10), 1796–1807) ; ces deux points ne sont pas dans le résumé | résumé | invérifiable (PDF) |
| Brown et al. 2018 : règles de pluie, 96,9 % sur le son brut, 92,9 % après débruitage | EA 2 ; NC | identique ; article paru dans *PLoS ONE* 13(8), e0201542 | texte | juste |
| Règle `RainIndices` de QUT : `Spikes` supérieur à 0,2 et `HiFreqCover` supérieur à 0,24 | EA 2 ; NC | identique ; le code ne dit pas d'où vient la règle | fiche | juste |
| `sonicscrewdriver` : version non calibrée de la règle de Bedoya et al. | EA 2 ; NC | identique (version 0.0.7) ; donne aussi accès à hardRain | fiche | juste |
| Salmi et Ikonen 2005 : capteur piézoélectrique, 5 à 10 % d'erreur | EA 2 ; NC | essais en Finlande et en Malaisie, bons sous pluie modérée à forte ; les 5 à 10 % ne sont pas dans le résumé | résumé | chiffre invérifiable (PDF) |
| « Ovaskainen et al. 2025 » : YAMNet et pluie par minute | EA 2 ; NC | le premier auteur est **Somervuo** ; Ovaskainen est le dernier. Six classes de YAMNet, dont la pluie, en maximum et en moyenne par minute ; seuls les oiseaux ont été contrôlés à l'oreille (615 extraits) | texte | à corriger (C35, C36, C37) |
| Chen et al. 2022, Antonini et al. 2022, Wang Y. et al. 2023 (tonnerre), Ma et Nystuen 2005 | NC | 84,64 % ; erreurs de 0,04 à 0,11 ; 93,18 % et énergie sous 200 Hz ; 90 mois de mesures | texte ou résumé | juste |
| Pape et al. 2018 (EGU), compteur de gouttes : R² de 0,85 et 0,98 | NC | « supérieurs à » ces deux valeurs, pour l'intensité et le cumul | résumé | juste |
| Wang et al. 2023 (*Applied Acoustics* 211, 109581) : 93,4 % | NC | notice juste ; page du résumé refusée (403) | notice | chiffre invérifiable |
| Owens et al. 2026 : justesse de 0,24 à 4 h et 0,98 à 6 h | V ; B ; NJ | 0,238 [0,165 ; 0,329] et 0,982 [0,973 ; 0,988] ; de 0,716 à 0,962 selon l'enregistreur | texte | juste |
| ESC-50 : 0,906 pour Perch 2.0, 0,880, 0,828, 0,809 et 0,453, sur « 50 classes de 40 extraits » | EA 2 | scores exacts ; probeBench retire 680 extraits présents dans d'autres jeux | fiche | à corriger (C23) |
| AudioSet, classes de pluie ; Perch 2.0 ; BirdNET sans classe de pluie | EA 2 | identique ; `Rain` compte 3 392 vidéos, avec une qualité d'étiquette de 80 % | fiche | juste |

### Ce qui n'a pas été contrôlé

- **Textes qui n'existent qu'en PDF, non ouverts.** Tirs : Maher 2007, Routh et Maher, Lim et al., Vesperini et al., article du CDC, trois actes de l'Institute of Acoustics, rapports DHS, DTIC et OTAN, brevet US 11955136. Pluie : thèse de Ferroudj, Napier, Löffler-Mang, Ma, Dushaw et Howe, article d'*Atmospheric Measurement Techniques*, documents LIGO, IRIS et Hopkins, acte de MobiSys, un rapport de TU Delft.
- **Pages refusées ou illisibles ce jour.** DOAJ, STPP, inspection générale de Chicago, DTU, Southampton, UTAS, NTRS, ORNL, Business Wire, Axios, Army Recognition, ADS, deux résumés de l'EGU (2021 et 2024). Les contrôles anti-robot n'ont pas été contournés.
- **Articles lus par leur seule notice ou leur seul résumé** : la colonne « lecture » le dit à chaque ligne. Un chiffre absent du résumé reste alors sans contrôle.
- **Un chiffre qui sert à régler notre détecteur.** Les pics de 370 à 1 642 Hz à 200 m attribués à Hedley et al. 2022 sont absents du résumé, seule partie lue. Ils sont écrits dans `README.md`, `cibles.yaml` (deux fois) et `detecteur.yaml` de `detecteurs/Gunshot/`, où ils appuient la bande de 250 à 2 000 Hz et le choix de garder les micros étouffés. Dans `cibles.yaml`, les armes et les « 30 tirs par distance de 500 à 900 m » cités avec eux ne sont pas contrôlés non plus. Les corrections C43 et C45 touchent deux de ces fichiers sans valider ces valeurs.

## Ce qui contredit ou nuance nos conclusions

- **Un réseau pour la pluie en Amazonie.** Cavalcante et al. 2026 annoncent environ 99 % pour « pluie ou sec », comme leur réseau de comparaison, avec 36,14 % de fausses alarmes en moins. Pour l'intensité, le rappel de la pluie modérée passe de 48,90 à 60,70 %. Le résumé ne donne ni l'effectif ni la façon de séparer apprentissage et test. Il soutient notre prudence : présence facile, intensité difficile.
- **Un détecteur d'énergie préféré à un classifieur.** Hedley et al. 2022 (Alberta, 91 points d'écoute) comparent les deux sur des tirs de chasse. Les observateurs s'accordent à 99 % sur les sons du détecteur d'énergie, et à 37 % sur ceux du classifieur, qui manque en plus des tirs forts sans raison connue. Cela va contre l'idée que le signal simple n'a pas d'usage. Cela ne contredit pas notre mesure : leur classifieur n'est pas Perch, et le détecteur d'énergie manque les tirs faibles, comme chez nous.
- **Un détecteur embarqué annoncé à 91 % en forêt.** Article de 2026 dans *International Journal of Sustainable Engineering* (Inde) : 94,2 % en vue directe, 91 % en forêt. Le résumé ne donne ni effectif ni fausses alarmes par heure : chiffre à ne pas comparer aux nôtres.
- **Une méthode simple pour les tirs faibles, non essayée chez nous.** Sigmund 2024 (*Sensors* 24(15), 4933, <https://doi.org/10.3390/s24154933>) suit l'entropie de l'énergie à court terme. Il annonce une bonne détection jusqu'à −8 dB sous des sons brefs et −6 dB sous un bruit continu. Ce sont des mélanges fabriqués, avec 60 tirs pour le bruit continu et des tirs enregistrés en terrain ouvert, sans écho : le résultat ne dit rien de la forêt.
- **Des modèles de fondation moins favorables qu'écrit.** La sonde de Saripalli et al. tombe de 0,82 à 0,59 quand les calibres de test sont nouveaux. Cela renforce notre règle du jeu tenu à l'écart.
- **L'apport d'AudioSet n'est pas établi pour notre montage.** Saripalli et al. 2026 ne le voient qu'en zéro-shot, pour séparer tir et fond. Avec une sonde, qui ressemble à nos têtes, leurs deux modèles font presque jeu égal (1,3 point d'écart au plus), mais pour classer les tirs entre eux, pas pour les détecter. Leur sonde « tir ou fond » n'est donnée que pour LAION-CLAP appris avec AudioSet, sur UrbanSound8K et non sur les sons de forêt : elle ne dit rien de l'apport d'AudioSet. Ajouter un encodeur généraliste à la comparaison reste un essai raisonnable, pas un gain attendu.
- **hardRain laisse passer la pluie légère.** Howells et al. 2025 l'emploient en Amazonie, puis retrouvent à l'œil des fichiers de pluie légère dans ce qui reste. Une partie des auteurs est celle de hardRain : ce n'est pas un jugement indépendant.
- **Toujours pas trouvé** : un essai de Perch ou de BirdNET suivis d'une tête sur des tirs ou sur la pluie, une comparaison indépendante de hardRain, une étude acoustique des tirs en Guyane. Saha et al. 2025 (SSRN 5510683) comparent des réseaux sur des tirs en forêt, mais aucune page lue ne donne leurs résultats. Une absence dans ces recherches ne prouve pas une absence.

## Corrections prêtes à appliquer

Chaque ancien texte a été retrouvé une seule fois dans son fichier le 01/01/2027. Les chemins partent de `documentation/biblio/`, sauf mention contraire.

**C1**, `etat-de-l-art-coups-de-feu-pluie-kwata.md`

Ancien :

```text
puis devient très faible au-delà, un tir arrivant
```

Nouveau :

```text
puis change fortement avec le terrain (de 600 à 1 000 m, 29 tirs détectés sur 101, dont aucun sur 21 à 800 m et 9 sur 13 à 900 m, d'après les effectifs du tableau 1, qui ne correspondent pas tous aux taux imprimés), un tir arrivant
```

**C2**, `biblio.md`

Ancien :

```text
rappel de 0,84 jusqu'à 500 m, très faible au-delà de 800 m.
```

Nouveau :

```text
rappel de 0,84 jusqu'à 500 m, puis 29 tirs sur 101 entre 600 et 1 000 m, d'après les effectifs du tableau 1, qui ne correspondent pas tous aux taux imprimés ; très variable selon le terrain.
```

**C3**, `etat-de-l-art-coups-de-feu-pluie-kwata.md`

Ancien :

```text
**tous les détecteurs forestiers publiés travaillent à 8 kHz en se limitant à 2 kHz**
```

Nouveau :

```text
**les détecteurs forestiers publiés dont nous connaissons les réglages travaillent à 4 ou 8 kHz et n'utilisent rien au-dessus de 2 kHz** (réglages inconnus pour Vu et al. 2024, dont les sons publiés sont à 16 kHz)
```

**C4**, `notes/coups-de-feu-pluie-kwata/tirs_conservation.md`

Ancien :

```text
- A search summary also gave "≈0.93 shots per site per day" for Vu et al. 2024 (unverified, not found in any fetched text)
```

Nouveau :

```text
- Vu et al. 2024 report 0.93 shots per site per day (confirmed in the abstract on 01/01/2027)
```

**C5**, `etat-de-l-art-coups-de-feu-pluie-kwata.md`

Ancien :

```text
n'a reconnu de façon fiable des tirs diffusés qu'à 25 m, selon Katsis et al.
```

Nouveau :

```text
n'a reconnu des tirs diffusés par haut-parleur que jusqu'à 25 m, mais les auteurs précisent que le haut-parleur n'atteignait pas le niveau d'un vrai tir
```

**C6**, `etat-de-l-art-coups-de-feu-pluie-kwata.md`

Ancien :

```text
un format qui correspond à celui du jeu du Belize (rapprochement non confirmé par la source lue).
```

Nouveau :

```text
c'est-à-dire sur le jeu du Belize de Katsis et al., que l'article cite : ce n'est donc pas un second terrain indépendant.
```

**C7**, `etat-de-l-art-coups-de-feu-pluie-kwata.md`

Ancien :

```text
, la licence de l'audio de SARID, d'UrbanSound8K et du jeu de Kabealo et al., le nombre d'extraits du jeu vietnamien, l'identité entre le jeu de terrain de Saripalli et al. et celui du Belize, et le statut de relecture de Saripalli et al. 2026 et de Xavier et al. 2026 (prépublication en discussion).
```

Nouveau :

```text
 et la licence propre à l'audio de SARID (le dépôt dit le jeu sous licence MIT). Vérifié depuis : Kabealo et al. est sous CC BY 4.0, UrbanSound8K sous CC BY-NC 4.0, le jeu vietnamien est compté dans notre recensement, Saripalli et al. 2026 est un article relu, et Xavier et al. 2026 est une prépublication en discussion.
```

**C8**, `etat-de-l-art-coups-de-feu-pluie-kwata.md`

Ancien :

```text
Les auteurs parlent d'une étude de mesure, pas d'un système déployé, et le statut de relecture n'était pas visible.
```

Nouveau :

```text
Les auteurs parlent d'une étude de mesure, pas d'un système déployé. L'article est relu (accepté le 04/11/2026).
```

**C9**, `notes/coups-de-feu-pluie-kwata/modeles_fondation.md`

Ancien :

```text
peer-review status was not visible in the fetched text.
```

Nouveau :

```text
peer-reviewed (received 9 October, accepted 4 November 2026).
```

**C10**, `etat-de-l-art-coups-de-feu-pluie-kwata.md`

Ancien :

```text
une régression logistique classe des sous-types de tirs avec un F1 macro de 0,468 à un exemple par classe et 0,717 à 50, toujours en hausse, et tombe de 0,828 à 0,602 à 0 dB
```

Nouveau :

```text
une régression logistique sépare les tirs supersoniques des tirs subsoniques (deux classes déduites du calibre) avec un F1 macro de 0,468 à un exemple par classe et 0,717 à 50, toujours en hausse ; son exactitude équilibrée tombe de 0,828 à 0,602 à 0 dB, et à 0,59 sur des calibres jamais vus
```

**C11**, `etat-de-l-art-coups-de-feu-pluie-kwata.md`

Ancien :

```text
Sur embeddings CLAP, les sondes progressent encore à 50 exemples par classe
```

Nouveau :

```text
Sur embeddings CLAP, les sondes qui séparent tirs supersoniques et subsoniques progressent encore à 50 exemples par classe
```

**C12**, `etat-de-l-art-coups-de-feu-pluie-kwata.md`

Ancien :

```text
La présence d'AudioSet dans le pré-entraînement pèse lourd : le même LAION-CLAP passe d'un rappel de 0,834 à 0,283 quand il est appris sans AudioSet.
```

Nouveau :

```text
La présence d'AudioSet dans le pré-entraînement semble peser lourd : LAION-CLAP a un rappel de 0,834 avec AudioSet et de 0,283 sans. Les auteurs parlent d'association, car les deux modèles diffèrent aussi par la taille de lot et par le choix du point de contrôle.
```

**C13**, `notes/coups-de-feu-pluie-kwata/tirs_conservation.md`

Ancien :

```text
- Yoh et al. 2024 (Gabon): gunshot detector and its metrics not retrieved.
```

Nouveau :

```text
- Yoh et al. 2024 (Gabon): the detector is a Koogu CNN (4 kHz, 10–1,200 Hz, 426 training shots, 138 test shots in 131 recordings; Zenodo 11192704, CC BY-NC 4.0); its metrics were not found on the record.
```

**C14**, `veille-janvier-2027-autres-cibles.md`

Ancien :

```text
138 de test et 9 274 faux positifs, 110 sites.
```

Nouveau :

```text
138 de test et 9 274 extraits sans tir (8 614 annotations), 110 sites.
```

**C15**, `notes/coups-de-feu-janvier-2027/notes.md`

Ancien :

```text
Licence non nommée sur la page lue.
```

Nouveau :

```text
Licence CC0 1.0.
```

**C16**, `notes/coups-de-feu-pluie-kwata/tirs_signal_general.md`

Ancien :

```text
- Licences not verified: UrbanSound8K (believed non-commercial Creative Commons, unverified), AudioSet audio (YouTube, labels under a separate licence), FSD50K (per-clip Creative Commons), Kabealo et al. Zenodo record, Cadre/NIJ data.
```

Nouveau :

```text
- Licences verified on 01/01/2027: UrbanSound8K CC BY-NC 4.0, Kabealo et al. CC BY 4.0 (Zenodo records). Not verified: AudioSet audio (YouTube, labels under a separate licence), FSD50K (per-clip Creative Commons), Cadre/NIJ data.
```

**C17**, `scripts/signal_tirs/RAPPORT.md`, chemin depuis la racine du dépôt

Ancien :

```text
Le principe de la double fenêtre vient d'Allen (1978, *Bulletin of the Seismological Society of America*), cité de mémoire et non relu.
```

Nouveau :

```text
Le principe de la double fenêtre vient d'Allen (1978, *Bulletin of the Seismological Society of America* 68(5), 1521–1532, <https://doi.org/10.1785/bssa0680051521>) ; le résumé a été lu, pas l'article.
```

**C18**, `etat-de-l-art-coups-de-feu-pluie-kwata.md`

Ancien :

```text
la corrélation avec l'intensité vaut 0,79 en Amazonie, avec 16 % d'événements manqués et 20 % de faux positifs au niveau de l'événement
```

Nouveau :

```text
la corrélation avec l'intensité vaut environ 0,7 selon le résumé, et 0,79 en Amazonie selon la réponse des auteurs aux relecteurs, avec 16 % d'événements manqués et 20 % de faux positifs au niveau de l'événement ; elle n'est pas significative sur le jeu en terrain ouvert, et l'amplitude de la mesure change beaucoup d'une région à l'autre
```

**C19**, `biblio.md`

Ancien :

```text
comparé à des pluviomètres sur huit jeux : bande de 0,2–0,5 kHz en forêt tropicale.
```

Nouveau :

```text
comparé à des pluviomètres sur huit jeux : corrélation d'environ 0,7 dans la bande de 0,2–0,5 kHz pour les jeux tropicaux, aucune corrélation significative en terrain ouvert.
```

**C20**, `notes/pluie-janvier-2027/notes.md`

Ancien :

```text
L'outil de lecture présente ces deux chiffres comme des r², ce qui s'accorde mal avec une corrélation de 0,7 (r² de 0,49). **À relire dans l'original avant de les citer.**
```

Nouveau :

```text
Ce sont bien des r² moyens (tableau 2 de la réponse aux relecteurs) : 0,59 sans lissage, 0,74 sur 10 minutes, 0,77 sur 15 minutes ; en Amazonie 0,64, 0,77 et 0,81. Ils s'accordent avec la corrélation moyenne de 0,76, calculée en écartant quelques cas particuliers.
```

**C21**, `etat-de-l-art-coups-de-feu-pluie-kwata.md`

Ancien :

```text
**Aucun réseau de détection de pluie entraîné et testé sur des enregistrements de forêt tropicale, avec des métriques par intensité, n'a été trouvé.**
```

Nouveau :

```text
**Un seul réseau de détection de pluie en forêt tropicale, avec une mesure par intensité, a été trouvé** : environ 99 % pour pluie ou sec en Amazonie, mais un rappel de 60,70 % pour la pluie modérée, sans effectif ni découpage dans le résumé, seul lu ([Cavalcante et al. 2026](https://doi.org/10.14209/sbrt.2026.1571300051)).
```

**C22**, `etat-de-l-art-coups-de-feu-pluie-kwata.md`

Ancien :

```text
Aucun n'est un jeu de forêt tropicale étiqueté au pluviomètre avec un enregistreur de suivi.
```

Nouveau :

```text
Un seul vient d'une forêt tropicale avec pluviomètre et enregistreur de suivi, celui de Xavier et al. 2024 à Mamirauá, mais il ne publie que des spectres et trois sons d'une minute ([DataSuds](https://doi.org/10.23708/I0QYNM)).
```

**C23**, `etat-de-l-art-coups-de-feu-pluie-kwata.md`

Ancien :

```text
(50 classes de 40 extraits de 5 s, dont `rain` et `thunderstorm`)
```

Nouveau :

```text
(50 classes, 2 000 extraits de 5 s dont probeBench retire 680 présents dans d'autres jeux, avec `rain` et `thunderstorm`)
```

**C24**, `notes/coups-de-feu-pluie-kwata/tirs_signal_general.md`

Ancien :

```text
97.69 % (2019–2022)
```

Nouveau :

```text
97.69 % (2019–2021, later audit; 97.63 % for 2022)
```

**C25**, `etat-de-l-art-coups-de-feu-pluie-kwata.md`

Ancien :

```text
avec sous-estimation au-delà de 60 mm/h
```

Nouveau :

```text
avec une surestimation des pluies faibles et modérées ; sur site, le modèle prédit mal au-delà de 60 mm/h et sous-estime les fortes pluies à une minute
```

**C26**, `etat-de-l-art-coups-de-feu-pluie-kwata.md`

Ancien :

```text
anomalies : tirs fiables à 25 m seulement
```

Nouveau :

```text
anomalies : tirs joués par haut-parleur reconnus jusqu'à 25 m
```

**C27**, `notes/coups-de-feu-pluie-kwata/tirs_conservation.md`

Ancien :

```text
per Katsis et al. 2022, gunshots were only reliably identified at 25 m, further ones being indistinguishable from background, and no false-positive metrics were published
```

Nouveau :

```text
playbacks were flagged up to 25 m and were not audible beyond, but the loudspeaker was quieter than a real gunshot (110 dB SPL at 1 m in the preprint) and the authors expect larger ranges in real settings; no false-positive metrics were published
```

**C28**, `notes/coups-de-feu-pluie-kwata/tirs_conservation.md`

Ancien :

```text
(PMC page blocked by a bot check, distance not re-verified at source)
```

Nouveau :

```text
(distance verified at source on 01/01/2027)
```

**C29**, `notes/coups-de-feu-pluie-kwata/tirs_conservation.md`

Ancien :

```text
- Anomaly detection on generic embeddings only reliable at 25 m in playback tests
```

Nouveau :

```text
- Anomaly detection on generic embeddings flagged playbacks up to 25 m, with a loudspeaker quieter than a real gunshot (not a real-world range)
```

**C30**, `notes/coups-de-feu-pluie-kwata/tirs_conservation.md`

Ancien :

```text
worked only at very short range (25 m).
```

Nouveau :

```text
flagged playbacks up to 25 m, from a loudspeaker quieter than a real gunshot; its range on real shots is unknown.
```

**C31**, `notes/coups-de-feu-pluie-kwata/tirs_conservation.md`

Ancien :

```text
only reliable at 25 m per Katsis et al. 2022
```

Nouveau :

```text
playbacks flagged up to 25 m, quieter than real gunshots; short range also reported by Katsis et al. 2022
```

**C32**, `notes/coups-de-feu-pluie-kwata/tirs_conservation.md`

Ancien :

```text
- All published forest pipelines work at 8 kHz (or templates at 4 kHz) and restrict analysis to ≤ 2 kHz
```

Nouveau :

```text
- The published forest pipelines whose settings we know work at 4 or 8 kHz and restrict analysis to ≤ 2 kHz; the settings of Vu et al. 2024 are unknown, and their published sounds are at 16 kHz
```

**C33**, `biblio.md`

Ancien :

```text
LAION-CLAP et MS-CLAP en zéro-shot sur 747 tirs de forêt tropicale :
```

Nouveau :

```text
LAION-CLAP et MS-CLAP en zéro-shot sur 747 tirs de forêt tropicale (le jeu du Belize de Katsis et al. 2022) :
```

**C34**, `biblio.md`

Ancien :

```text
→ seule évaluation de terrain d'un modèle de fondation sur les tirs ;
```

Nouveau :

```text
→ seule évaluation de terrain d'un modèle de fondation sur les tirs, mais pas un second terrain indépendant ;
```

**C35**, `etat-de-l-art-coups-de-feu-pluie-kwata.md`

Ancien :

```text
ou comme variable par minute (extrait de moteur de recherche) ([Ovaskainen et al. 2025](https://pub.epsilon.slu.se/id/document/20453627))
```

Nouveau :

```text
ou comme variable par minute, probabilités maximale et moyenne ([Somervuo et al. 2025](https://www.nature.com/articles/s41559-025-02786-5))
```

**C36**, `etat-de-l-art-coups-de-feu-pluie-kwata.md`

Ancien :

```text
- Ovaskainen et al. 2025, notice SLU — https://pub.epsilon.slu.se/id/document/20453627
```

Nouveau :

```text
- Somervuo et al. 2025, Human contributions to global soundscapes are less predictable than the acoustic rhythms of wildlife (Nature Ecology & Evolution 9(9), 1585–1598) — https://doi.org/10.1038/s41559-025-02786-5
```

**C37**, `notes/coups-de-feu-pluie-kwata/pluie_ecoacoustique.md`

Ancien :

```text
- Ovaskainen et al. 2025 (Nature Ecology & Evolution, DOI 10.1038/s41559-025-02786-5) used YAMNet AudioSet classes per 1-min recording, including a "Rain detection, maximum probability" variable (search-result snippet; methods and validation not accessed)
```

Nouveau :

```text
- Somervuo et al. 2025 (Nature Ecology & Evolution, DOI 10.1038/s41559-025-02786-5) used six YAMNet AudioSet classes per 1-min recording, rain included, as maximum and mean probabilities; only the bird detections were checked by ear, no validation of the rain output was found
```

**C38**, `etat-de-l-art-coups-de-feu-pluie-kwata.md`

Ancien :

```text
Les encodeurs appris sur les oiseaux battent ceux d'AudioSet sur toutes les tâches non aviaires de
```

Nouveau :

```text
Perch 1 et BirdNET 2.3, appris sur les oiseaux, battent les encodeurs d'AudioSet sur toutes les tâches non aviaires de
```

**C39**, `notes/coups-de-feu-pluie-kwata/pluie_ecoacoustique.md`

Ancien :

```text
no dedicated, published, benchmarked neural rain detector for tropical-forest PAM was found.
```

Nouveau :

```text
one dedicated neural rain detector for tropical forest was found, Cavalcante et al. 2026 (Amazon, abstract only, doi 10.14209/sbrt.2026.1571300051), with no sample size or data split in the abstract.
```

**C40**, `notes/coups-de-feu-pluie-kwata/pluie_ecoacoustique.md`

Ancien :

```text
- No CNN rain detector trained and tested on tropical-forest PAM data (2018–2026) with published per-intensity metrics was found.
```

Nouveau :

```text
- Only one CNN rain detector for tropical forest with a per-intensity figure was found: Cavalcante et al. 2026 (Amazon), about 99 % for rain or dry, 60.70 % recall for moderate rain (abstract only).
```

**C41**, `notes/coups-de-feu-pluie-kwata/tirs_signal_general.md`

Ancien :

```text
- Whether the Neotropical site of arXiv 2211.16077 is in French Guiana was not verified.
```

Nouveau :

```text
- The Neotropical site of arXiv 2211.16077 is in French Guiana (confirmed in the abstract on 01/01/2027).
```

**C42**, `notes/coups-de-feu-pluie-kwata/tirs_conservation.md`

Ancien :

```text
found only as a search snippet; title not verified
```

Nouveau :

```text
title: "Hunting in French Guiana Across Time, Space and Livelihoods", verified on 01/01/2027
```

**C43**, `detecteurs/Gunshot/README.md`, chemin depuis la racine du dépôt

Ancien :

```text
tous les détecteurs forestiers publiés coupent à 2 kHz
```

Nouveau :

```text
les détecteurs forestiers publiés dont nous connaissons les réglages n'utilisent rien au-dessus de 2 kHz
```

**C44**, `notes/coups-de-feu-pluie-kwata/tirs_conservation.md`

Ancien :

```text
near zero at 800–1000 m at Tapir Mountain;
```

Nouveau :

```text
highly variable beyond 500 m at Tapir Mountain (29 of 101 shots from 600 to 1000 m, from the Table 1 counts, which do not all match the printed rates: 0/21 at 800 m, 9/13 at 900 m, 1/18 at 1000 m);
```

**C45**, `detecteurs/Gunshot/cibles.yaml`, chemin depuis la racine du dépôt (commentaire sur deux lignes)

Ancien :

```text
l'énergie sous 2 kHz ; tous les
# détecteurs forestiers publiés coupent à 2 kHz (Prince et al. 2019, Sensors 19(3) : 553 ; Katsis
```

Nouveau :

```text
l'énergie sous 2 kHz ; les
# détecteurs forestiers publiés dont nous connaissons les réglages n'utilisent rien au-dessus de
# 2 kHz (Prince et al. 2019, Sensors 19(3) : 553 ; Katsis
```

**C46**, `etat-de-l-art-coups-de-feu-pluie-kwata.md`

Ancien :

```text
l'étude CLAP montre de son côté que l'audio généraliste d'AudioSet aide.
```

Nouveau :

```text
l'étude CLAP trouve de son côté de meilleurs résultats en zéro-shot au modèle appris avec AudioSet, sans prouver que c'en est la cause.
```

**C47**, `etat-de-l-art-coups-de-feu-pluie-kwata.md`

Ancien :

```text
la seule preuve positive vient de CLAP et souligne l'apport d'AudioSet
```

Nouveau :

```text
la seule preuve positive vient de CLAP et suggère un apport d'AudioSet, sans le démontrer
```

**C48**, `notes/coups-de-feu-pluie-kwata/modeles_fondation.md`

Ancien :

```text
AudioSet in pretraining matters a lot for LAION-CLAP
```

Nouveau :

```text
AudioSet in pretraining is associated with much better zero-shot recall for LAION-CLAP (not a causal estimate)
```

**C49**, `detecteurs/Gunshot/detecteur.yaml`, chemin depuis la racine du dépôt

Ancien :

```text
Saripalli et al. 2026) montre l'apport
```

Nouveau :

```text
Saripalli et al. 2026) suggère un apport
```

## Entrées à ajouter à `biblio.md`

- **A convolutional neural network for acoustic-based intensity rainfall detection in the Amazon rainforest** — Cavalcante et al., 2026, XLIV Simpósio Brasileiro de Telecomunicações e Processamento de Sinais. <https://doi.org/10.14209/sbrt.2026.1571300051> Réseau appris pour la pluie en forêt amazonienne : environ 99 % pour pluie ou sec, rappel de 60,70 % pour la pluie modérée ; effectif et découpage absents du résumé (résumé lu). → la présence de pluie est facile, son intensité ne l'est pas.
- **Acoustic detection of gunshots to improve measurement and mapping of hunting activity** — Hedley et al., 2022, Wildlife Society Bulletin 46(5), e1370. <https://doi.org/10.1002/wsb.1370> Alberta, 91 points d'écoute : les observateurs s'accordent à 99 % sur les sons d'un détecteur d'énergie, à 37 % sur ceux d'un classifieur ; 249 tirs analysés (résumé lu). → faire écouter les alertes par deux personnes et mesurer leur accord.
- **Impacts of logging, hunting, and conservation on vocalizing biodiversity in Gabon** — Yoh et al., 2024, Biological Conservation 296, 110726. <https://doi.org/10.1016/j.biocon.2024.110726> · <https://zenodo.org/records/11192704> Tirs comptés sur 109 sites ; sons et modèle Koogu (4 kHz, 10 à 1 200 Hz) sous CC BY-NC 4.0, sans mesure de performance sur la fiche. → jeu de tirs de forêt africaine, non commercial.

Allen 1978 n'est pas dans cette liste : `biblio.md` contient déjà cette référence.
