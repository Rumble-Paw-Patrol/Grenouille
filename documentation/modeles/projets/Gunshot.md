# Modèles de Gunshot : les coups de feu

Page générée par `scripts/modeles/fiches_projets.py` depuis [fiches.yaml](fiches.yaml) et [mesures.json](mesures.json) : ne pas l'éditer. Plan et mots expliqués : [README](README.md).

**Un naturaliste peut-il s'en servir aujourd'hui ? Non pour dire qu'on a chassé quelque part, ni qu'on n'y a pas chassé. Oui, avec la sortie directe de Perch 2.0, pour choisir quels passages écouter en premier.**

| Modèle | Usage possible aujourd'hui | AP hors site [95 %] | Hasard | Du pire au meilleur jeu |
| --- | --- | --- | --- | --- |
| [Sortie « coup de feu » de Perch 2.0](#sortie--coup-de-feu--de-perch-20) | choisir quoi écouter | 0,77 [0,72 ; 0,82] | 0,15 | 0,55 (albufera) à 1,00 (vietnam) |
| [Plus haute des sorties « coup de feu » et « explosion » de Perch 2.0](#plus-haute-des-sorties--coup-de-feu--et--explosion--de-perch-20) | aucun (pas mieux que la précédente) | 0,76 [0,71 ; 0,81] | 0,15 | 0,58 (albufera) à 0,99 (vietnam) |
| [Tête sur BirdNET 2.4 (Gunshot, v1)](#tête-sur-birdnet-24-gunshot-v1) | non | 0,62 [0,57 ; 0,68] | 0,16 | 0,39 (belize) à 0,90 (vietnam) |
| [Tête sur Perch 2.0 (Gunshot, v1)](#tête-sur-perch-20-gunshot-v1) | non | 0,56 [0,49 ; 0,62] | 0,15 | 0,37 (albufera) à 0,86 (vietnam) |
| [Tête sur BirdNET 3.0.1 (Gunshot, v1)](#tête-sur-birdnet-301-gunshot-v1) | non | 0,53 [0,48 ; 0,58] | 0,16 | 0,22 (albufera) à 0,73 (belize) |

L'AP (précision moyenne) résume le classement : 1 si tous les sons avec la cible passent devant, le hasard si l'ordre ne vaut rien. « Hors site » : mesurée sur des jeux publics que nos têtes n'avaient pas appris ; Perch 2.0, lui, a sans doute déjà entendu ceux que marque la dernière colonne des données, et y est avantagé ; ce qu'on sait de BirdNET est écrit sous ce tableau. Aucun de ces sons ne vient de nos sites. L'intervalle dit ce que donneraient d'autres points d'écoute des mêmes jeux, pas ce qui se passerait dans un lieu nouveau ; pour cela, regarder la dernière colonne.

## Données communes

| Jeu | Provenance | Licence | Fichiers | Positifs | Douteux | Points d'écoute (avec positif) | Heures | Sert à mesurer | Déjà entendu par Perch |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| albufera | García-de-la-Puente et al., EUSIPCO 2023 (lagune, Espagne) | aucune : usage interne | 226 | 55 | 0 | 1 (1) | 0,2 | oui | non, à notre connaissance |
| belize | Katsis et al. 2022 (forêt, Belize) | CC BY 4.0 | 8 216 | 746 | 0 | 474 (94) | 9,1 | oui | non, à notre connaissance |
| savane | Wirén et Nordenram 2025 (savane, Afrique du Sud) | CC BY 4.0 | 2 316 | 200 | 0 | 18 (12) | 1,3 | oui | non, à notre connaissance |
| vietnam | Vu et al. 2024 (forêt, Vietnam) | CC BY 4.0 | 729 | 87 | 0 | 59 (59) | 0,6 | oui | non, à notre connaissance |
| **total** |  |  | 11 487 | 1 088 | 0 |  | 11,2 |  |  |

Un fichier est positif si son étiquette dit un coup de feu et n'est pas rangée « douteuse », dans la dernière version de l'écoute et sur un intervalle encore valable. Les étiquettes sont celles des auteurs des jeux : personne du projet ne les a réécoutées. Les douteux ne servent ni à apprendre ni à mesurer. Un jeu sert à mesurer s'il a au moins 10 fichiers avec la cible et autant sans. Quelques fichiers du tableau, muets ou trop douteux, n'ont pas été encodés : les effectifs des mesures peuvent être un peu plus bas.

- **Sensible.** Un tir relié à un lieu et à une date peut mettre en cause quelqu'un. Une alerte du modèle n'est pas une preuve : on n'en parle qu'après une écoute, et jamais dans un document public avec le lieu.
- À notre connaissance, Perch 2.0 n'a appris aucun de ces quatre jeux. Pour BirdNET 2.4 et BirdNET 3.0.1, nous ne savons pas : ce n'est pas vérifié.
- Albufera n'a pas de licence : ses sons ne se redistribuent pas. L'accord de ses auteurs reste à demander avant de diffuser une tête qui les a appris.
- **Le jeu Vietnam se lit à part** : la durée seule y sépare les tirs des bruits. Recoupé à 3 secondes, il donne presque la même AP à la sortie de Perch (1,00 puis 0,99) ; les têtes n'ont pas été rejugées ainsi. ([source](../../../scripts/signal_tirs/RAPPORT.md))
- En savane, 200 extraits ne sont pas 200 tirs : les mêmes tirs ont souvent été enregistrés par deux appareils. Voir aussi les corrections, plus bas. ([source](../../../scripts/signal_tirs/RAPPORT.md))

### Erreurs trouvées depuis dans ces données

Le tableau et toutes les mesures de cette page décrivent la base avec laquelle les têtes ont appris, le 11/12/2026. Une relecture des jeux a montré depuis des étiquettes et des points d'écoute à corriger. Ces corrections ne sont pas encore passées dans la base :

- En savane, les 18 points d'écoute du tableau n'en font que 5 : deux séances de tir et trois dates d'orage. Le même tir y est souvent enregistré deux fois. ([source](../../../documentation/tirs-pluie-kwata/jeux-importes.md))
- Conséquence : avec deux séances de tir seulement, l'intervalle affiché pour la savane est trop étroit et ne doit pas être cru. ([source](../../../documentation/tirs-pluie-kwata/jeux-importes.md))
- Réunir ces points d'écoute ne répare pas l'intervalle : avec si peu de séances, le tirage se fait fichier par fichier. Les intervalles « après corrections » du tableau ci-dessous restent donc trop étroits.
- Au Belize, 1 fond passe en douteux. ([source](../../../documentation/tirs-pluie-kwata/jeux-importes.md))
- En validation croisée à l'intérieur des jeux, l'AP de la tête de Perch 2.0 passe de 0,75 à 0,69 : les chiffres « dans les jeux appris » et la précision du seuil, plus bas, sont donc trop beaux. Ceux des deux têtes BirdNET sont touchés aussi, mais n'ont pas été recalculés. ([source](../../../documentation/tirs-pluie-kwata/jeux-importes.md))

**Effet sur l'AP hors site, calculé pour chaque modèle** : 1 fichier passé en douteux, retiré de l'apprentissage et de la mesure (1 088 positifs mesurés avant, 1 088 après), et points d'écoute corrigés pour l'intervalle. À deux décimales, aucune moyenne ne change.

| Modèle | AP hors site, base d'origine | AP hors site, après corrections | albufera | belize | savane | vietnam |
| --- | --- | --- | --- | --- | --- | --- |
| Sortie « coup de feu » de Perch 2.0 | 0,77 [0,72 ; 0,82] | 0,77 [0,72 ; 0,82] | 0,55 puis 0,55 | 0,62 puis 0,62 | 0,91 puis 0,91 | 1,00 puis 1,00 |
| Plus haute des sorties « coup de feu » et « explosion » de Perch 2.0 | 0,76 [0,71 ; 0,81] | 0,76 [0,72 ; 0,80] | 0,58 puis 0,58 | 0,64 puis 0,64 | 0,84 puis 0,84 | 0,99 puis 0,99 |
| Tête sur Perch 2.0 (Gunshot, v1) | 0,56 [0,49 ; 0,62] | 0,56 [0,50 ; 0,61] | 0,37 puis 0,37 | 0,43 puis 0,43 | 0,57 puis 0,57 | 0,86 puis 0,86 |
| Tête sur BirdNET 2.4 (Gunshot, v1) | 0,62 [0,57 ; 0,68] | 0,62 [0,58 ; 0,67] | 0,40 puis 0,40 | 0,39 puis 0,39 | 0,80 puis 0,80 | 0,90 puis 0,90 |
| Tête sur BirdNET 3.0.1 (Gunshot, v1) | 0,53 [0,48 ; 0,58] | 0,53 [0,48 ; 0,58] | 0,22 puis 0,22 | 0,73 puis 0,73 | 0,61 puis 0,61 | 0,57 puis 0,57 |

Les têtes sont réapprises avec la même régularisation ; en choisir une autre sur les données corrigées n'est pas essayé. Les seuils et les fausses alarmes des fiches, plus bas, ne sont pas recalculés.

## Sortie « coup de feu » de Perch 2.0

**C'est la référence du projet : on s'en sert pour trier les sons avant de les écouter, pas pour conclure.**

**Sert à**

- Classer les passages d'un enregistrement, du plus au moins semblable à un tir, puis écouter les premiers.
- Tirer une file d'écoute par tranches de score, scores bas compris, pour estimer ensuite combien de tirs elle rate.

**Ne sert pas à**

- Compter des tirs ou comparer la pression de chasse entre deux sites.
- Conclure à l'absence de chasse quand rien ne dépasse.
- Identifier l'arme ou la distance.

### Mesure hors site

**Moyenne des 4 publications : AP de 0,77 [0,72 ; 0,82], hasard 0,15.**

| Jeu | Fichiers (positifs) | AP [95 %] | Hasard | Sons sans la cible signalés pour trouver 80 % des positifs |
| --- | --- | --- | --- | --- |
| albufera | 226 (55) | 0,55 [0,44 ; 0,68] | 0,26 | 44 % |
| belize | 8 216 (746) | 0,62 [0,44 ; 0,74] | 0,09 | 10 % |
| savane | 2 316 (200) | 0,91 [0,84 ; 0,97] | 0,09 | 0,6 % |
| vietnam | 694 (87) | 1,00 [0,99 ; 1,00] | 0,14 | 0 % |

### Seuil et fausses alarmes

Aucun seuil n'est réglé. La sortie classe les sons, elle ne dit pas « présent » ou « absent ». Un seuil se règle après l'écoute de sons de nos sites.

### Erreurs connues

- Tirs faibles : au Belize, elle retrouve 63 % des 244 tirs qui dépassent le fond de moins de 20 dB, quand on laisse passer un négatif sur dix. ([source](../../../scripts/signal_tirs/RAPPORT.md))
- Distance : en savane, avec la même règle, 97 % des 71 extraits à 10 m sont retrouvés, et 73 % des 22 extraits à 350 m. ([source](../../../scripts/signal_tirs/RAPPORT.md))
- Orage et pluie forte : en savane, les orages de deux nuits la trompent (21 et 24 % de leurs extraits signalés). ([source](../../../scripts/signal_tirs/RAPPORT.md))
- Une part de son score au Belize vient d'une propriété des fichiers et non des tirs : son AP y passe de 0,62 à 0,52 quand on neutralise ce raccourci. ([source](../../../scripts/signal_tirs/RAPPORT.md))

### Identité

|  |  |
| --- | --- |
| Identifiant | `perch_v2-bacpipe1.3.5`, logit Gunshot_and_gunfire |
| Type | sortie du modèle publié, aucun apprentissage de notre part |
| Son attendu | 32 000 Hz, fenêtres de 5 s |
| Encodeur Perch 2.0 | `perch_v2_no_dft.onnx`, SHA-256 `4dcf71c18a147198545944bb5149697e89e3ad2e16637fa8f0edf6d13035a017` ; licence : Apache 2.0 |

## Plus haute des sorties « coup de feu » et « explosion » de Perch 2.0

**Ne pas l'utiliser à la place de la précédente : rien ne montre qu'elle fasse mieux.**

**Sert à**

- Comparer : voir si des tirs sortent sous le nom « explosion ».

**Ne sert pas à**

- Tout ce que la sortie « coup de feu » ne sait pas faire non plus.

### Mesure hors site

**Moyenne des 4 publications : AP de 0,76 [0,71 ; 0,81], hasard 0,15.**

| Jeu | Fichiers (positifs) | AP [95 %] | Hasard | Sons sans la cible signalés pour trouver 80 % des positifs |
| --- | --- | --- | --- | --- |
| albufera | 226 (55) | 0,58 [0,47 ; 0,71] | 0,26 | 33 % |
| belize | 8 216 (746) | 0,64 [0,51 ; 0,73] | 0,09 | 12 % |
| savane | 2 316 (200) | 0,84 [0,74 ; 0,92] | 0,09 | 4 % |
| vietnam | 694 (87) | 0,99 [0,97 ; 1,00] | 0,14 | 0 % |

### Seuil et fausses alarmes

Aucun seuil n'est réglé. La sortie classe les sons, elle ne dit pas « présent » ou « absent ». Un seuil se règle après l'écoute de sons de nos sites.

### Erreurs connues

- Mêmes erreurs que la sortie « coup de feu ». La classe « explosion » ajoute des fausses alarmes en savane, où les négatifs sont des orages.

### Identité

|  |  |
| --- | --- |
| Identifiant | `perch_v2-bacpipe1.3.5`, max de Gunshot_and_gunfire, Explosion |
| Type | sortie du modèle publié, aucun apprentissage de notre part |
| Son attendu | 32 000 Hz, fenêtres de 5 s |
| Encodeur Perch 2.0 | `perch_v2_no_dft.onnx`, SHA-256 `4dcf71c18a147198545944bb5149697e89e3ad2e16637fa8f0edf6d13035a017` ; licence : Apache 2.0 |

## Tête sur Perch 2.0 (Gunshot, v1)

**Non : sur des jeux jamais appris, elle classe moins bien que la sortie directe de Perch.**

**Sert à**

- Point de comparaison, et point de départ quand des tirs et des fonds de nos sites auront été écoutés.

**Ne sert pas à**

- Chercher des tirs sur nos sites : la sortie directe de Perch fait mieux, sans apprentissage.
- Annoncer la performance mesurée à l'intérieur des jeux appris.

### Mesure hors site

**Moyenne des 4 publications : AP de 0,56 [0,49 ; 0,62], hasard 0,15.** À l'intérieur des jeux appris, l'AP monte à 0,86 : ce chiffre, tous jeux mélangés, est optimiste et ne s'annonce pas.

| Jeu jamais appris | Fichiers (positifs) | AP [95 %] | Hasard | Sons sans la cible signalés pour trouver 80 % des positifs | Au seuil rangé : positifs trouvés | Au seuil rangé : sons sans la cible signalés |
| --- | --- | --- | --- | --- | --- | --- |
| albufera | 226 (55) | 0,37 [0,28 ; 0,49] | 0,26 | 68 % | 64 % | 53 % |
| belize | 8 216 (746) | 0,43 [0,25 ; 0,57] | 0,09 | 20 % | 100 % | 98 % |
| savane | 2 316 (200) | 0,57 [0,42 ; 0,74] | 0,09 | 22 % | 100 % | 99 % |
| vietnam | 694 (87) | 0,86 [0,80 ; 0,91] | 0,14 | 3 % | 83 % | 9 % |

### Seuil et fausses alarmes

- Seuil rangé : −3,15 (score brut), par fenêtre, réglé pour une précision d'au moins 17 % dans des jeux où 10 % des fenêtres contiennent la cible.
- Dans ces jeux, il signale 97 % des fenêtres positives et 48 % des autres. Seuil choisi sans le point d'écoute jugé : 97 % des positives, précision 18 % [16 % ; 20 %].
- Une seule fenêtre suffit pour signaler un fichier entier : même dans les jeux appris (validation croisée), il signale jusqu'à 89 % des fichiers sans la cible (vietnam).
- Porté par une tête apprise sans le jeu jugé, il signale jusqu'à 99 % des sons sans la cible (savane). Dans ces mêmes jeux, il trouve au moins 64 % des sons avec la cible (albufera) ; cela ne promet rien chez nous, et un silence du modèle ne prouve pas une absence. **Il ne tient pas dans un lieu nouveau : ne pas s'en servir tel quel.**
- **Chez nous la cible peut être bien plus rare, et le seuil moins bon.** Le calcul (Bayes) donne la part de signalements justes selon la part de passages qui contiennent un coup de feu. Avec les taux des jeux jamais appris (tableau ci-dessus), à un passage sur 10, cette part va de 10 % (savane) à 51 % (vietnam) ; écouter au hasard donnerait 10 %. Au pire, le seuil n'apporte donc rien, ou presque. C'est un ordre de grandeur : ces taux comptent des fichiers, dont certains ont plusieurs fenêtres. Avec les taux mesurés dans les jeux appris (deuxième puce), ce serait 18 % à un passage sur 10, 2 % à un passage sur 100, 0,2 % à un passage sur 1 000 : ces chiffres-là sont optimistes et ne s'annoncent pas. Ces raretés sont des hypothèses : personne n'a encore mesuré la vraie.

### Erreurs connues

- Elle a surtout retenu ces quatre jeux. Dans l'étude sur les coups de feu, son écart avec la sortie directe est de −0,19, de −0,23 à −0,14. ([source](../../../scripts/signal_tirs/RAPPORT.md))
- Le Belize fait la plus grande part de ses exemples : ses sons s'arrêtent à 4 kHz, et leurs négatifs comprennent les fausses alarmes d'un autre détecteur. ([source](../../../documentation/tirs-pluie-kwata/jeux-importes.md))
- Son réglage explique une grande part de son retard. Avec une régularisation plus forte, choisie en écartant des jeux entiers, la même recette passe de 0,57 à 0,74 d'AP, sans dépasser la sortie directe de Perch (0,77). La tête rangée garde le réglage du kit. ([source](../../../scripts/tete_partant_de_perch/RAPPORT.md))

### Identité

|  |  |
| --- | --- |
| Identifiant | `perch_v2-bacpipe1.3.5:head:v1` |
| Type | régression logistique sur les embeddings de Perch 2.0 (1 536 nombres par fenêtre), centrés et réduits, classes équilibrées |
| Régularisation | C = 0,001, choisi par validation croisée groupée par point d'écoute ; graine 0 |
| Entraînée le | 2026-12-11 |
| A appris | 1 096 fenêtres positives (1 088 fichiers) et 10 364 négatives (10 364 fichiers), de tous les jeux ci-dessus |
| Son attendu | 32 000 Hz, fenêtres de 5 s tous les 2,5 s |
| Empreinte des poids | `weights.npz`, SHA-256 `e246b389beeb1af12a8e67015209bae0ddda1f89e68a2cd31803ab0654dc3083` |
| Empreinte du manifeste | `manifest.json`, SHA-256 `212bdb1ede9b9fb4318b3e2428e6bc53bec32b32b514fae4c01ce52db5009bea` |
| Encodeur Perch 2.0 | `perch_v2_no_dft.onnx`, SHA-256 `4dcf71c18a147198545944bb5149697e89e3ad2e16637fa8f0edf6d13035a017` ; licence : Apache 2.0 |

## Tête sur BirdNET 2.4 (Gunshot, v1)

**Non : elle ne fait pas mieux que la sortie directe de Perch, et son résultat change beaucoup d'un jeu à l'autre.**

**Sert à**

- Point de comparaison entre encodeurs.

**Ne sert pas à**

- Chercher ou compter des tirs sur nos sites.
- Un usage commercial : la licence de BirdNET 2.4 l'interdit.

### Mesure hors site

**Moyenne des 4 publications : AP de 0,62 [0,57 ; 0,68], hasard 0,16.** À l'intérieur des jeux appris, l'AP monte à 0,81 : ce chiffre, tous jeux mélangés, est optimiste et ne s'annonce pas.

| Jeu jamais appris | Fichiers (positifs) | AP [95 %] | Hasard | Sons sans la cible signalés pour trouver 80 % des positifs | Au seuil rangé : positifs trouvés | Au seuil rangé : sons sans la cible signalés |
| --- | --- | --- | --- | --- | --- | --- |
| albufera | 226 (55) | 0,40 [0,32 ; 0,52] | 0,26 | 53 % | 9 % | 2 % |
| belize | 8 216 (746) | 0,39 [0,23 ; 0,52] | 0,09 | 22 % | 100 % | 99 % |
| savane | 2 316 (200) | 0,80 [0,70 ; 0,90] | 0,09 | 6 % | 100 % | 98 % |
| vietnam | 694 (87) | 0,90 [0,84 ; 0,94] | 0,22 | 1 % | 97 % | 35 % |

### Seuil et fausses alarmes

- Seuil rangé : −2,75 (score brut), par fenêtre, réglé pour une précision d'au moins 18 % dans des jeux où 10 % des fenêtres contiennent la cible.
- Dans ces jeux, il signale 96 % des fenêtres positives et 48 % des autres. Seuil choisi sans le point d'écoute jugé : 96 % des positives, précision 18 % [17 % ; 20 %].
- Une seule fenêtre suffit pour signaler un fichier entier : même dans les jeux appris (validation croisée), il signale jusqu'à 86 % des fichiers sans la cible (vietnam).
- Porté par une tête apprise sans le jeu jugé, il signale jusqu'à 99 % des sons sans la cible (belize). Il peut aussi **rater la cible** : à albufera, il ne trouve que 9 % des sons qui la contiennent. Un silence du modèle ne veut donc pas dire que la cible est absente. **Il ne tient pas dans un lieu nouveau : ne pas s'en servir tel quel.**
- **Chez nous la cible peut être bien plus rare, et le seuil moins bon.** Le calcul (Bayes) donne la part de signalements justes selon la part de passages qui contiennent un coup de feu. Avec les taux des jeux jamais appris (tableau ci-dessus), à un passage sur 10, cette part va de 10 % (belize) à 30 % (albufera) ; écouter au hasard donnerait 10 %. Au pire, le seuil n'apporte donc rien, ou presque. C'est un ordre de grandeur : ces taux comptent des fichiers, dont certains ont plusieurs fenêtres. Avec les taux mesurés dans les jeux appris (deuxième puce), ce serait 18 % à un passage sur 10, 2 % à un passage sur 100, 0,2 % à un passage sur 1 000 : ces chiffres-là sont optimistes et ne s'annoncent pas. Ces raretés sont des hypothèses : personne n'a encore mesuré la vraie.

### Erreurs connues

- Au Belize, jeu le plus proche de notre cas (forêt tropicale), elle est nettement sous la sortie directe de Perch.
- Les erreurs n'ont pas été étudiées son par son pour cet encodeur.

### Identité

|  |  |
| --- | --- |
| Identifiant | `birdnet-bacpipe1.3.5:head:v1` |
| Type | régression logistique sur les embeddings de BirdNET 2.4 (1 024 nombres par fenêtre), centrés et réduits, classes équilibrées |
| Régularisation | C = 0,001, choisi par validation croisée groupée par point d'écoute ; graine 0 |
| Entraînée le | 2026-12-11 |
| A appris | 1 938 fenêtres positives (1 088 fichiers) et 17 834 négatives (10 364 fichiers), de tous les jeux ci-dessus |
| Son attendu | 48 000 Hz, fenêtres de 3 s tous les 1,5 s |
| Empreinte des poids | `weights.npz`, SHA-256 `53e0721c5088c210794963cb826b1a10be42152b4256eedd31c2a7bcd9f04497` |
| Empreinte du manifeste | `manifest.json`, SHA-256 `eb1f1acd11f4cd1ab18927deef32a539ae508cc5863661f3375624b1fc1bb51b` |
| Encodeur BirdNET 2.4 | `variables.data-00000-of-00001`, SHA-256 `6894e1a23e4f0c0e7a5e26e1ee32c0b5d2fab00638151fd4b2d553afc7a2c073` ; licence : CC BY-NC-SA 4.0 d'après sa documentation, CC BY-NC 4.0 d'après probeBench ; non commerciale dans les deux cas |

## Tête sur BirdNET 3.0.1 (Gunshot, v1)

**Non : son résultat change beaucoup d'un jeu à l'autre, et elle ne fait pas mieux que le hasard à Albufera.**

**Sert à**

- Point de comparaison entre encodeurs. Son résultat au Belize mérite un nouvel essai quand nos sons seront écoutés.

**Ne sert pas à**

- Chercher ou compter des tirs sur nos sites.
- Surveiller des personnes à leur insu : les règles d'usage de BirdNET 3.0.1 l'excluent, et demandent de respecter la vie privée. Un détecteur de tirs est directement concerné : l'emploi prévu est à faire valider avant toute mise en service ([texte des règles](https://zenodo.org/records/24362980/files/ACCEPTABLE_USE.txt)).

### Mesure hors site

**Moyenne des 4 publications : AP de 0,53 [0,48 ; 0,58], hasard 0,16.** À l'intérieur des jeux appris, l'AP monte à 0,87 : ce chiffre, tous jeux mélangés, est optimiste et ne s'annonce pas.

| Jeu jamais appris | Fichiers (positifs) | AP [95 %] | Hasard | Sons sans la cible signalés pour trouver 80 % des positifs | Au seuil rangé : positifs trouvés | Au seuil rangé : sons sans la cible signalés |
| --- | --- | --- | --- | --- | --- | --- |
| albufera | 226 (55) | 0,22 [0,19 ; 0,29] | 0,26 | 92 % | 65 % | 68 % |
| belize | 8 216 (746) | 0,73 [0,53 ; 0,84] | 0,09 | 6 % | 100 % | 99 % |
| savane | 2 316 (200) | 0,61 [0,52 ; 0,70] | 0,09 | 43 % | 94 % | 77 % |
| vietnam | 694 (87) | 0,57 [0,49 ; 0,66] | 0,22 | 33 % | 89 % | 45 % |

### Seuil et fausses alarmes

- Seuil rangé : −2,75 (score brut), par fenêtre, réglé pour une précision d'au moins 18 % dans des jeux où 10 % des fenêtres contiennent la cible.
- Dans ces jeux, il signale 96 % des fenêtres positives et 48 % des autres. Seuil choisi sans le point d'écoute jugé : 96 % des positives, précision 18 % [17 % ; 19 %].
- Une seule fenêtre suffit pour signaler un fichier entier : même dans les jeux appris (validation croisée), il signale jusqu'à 97 % des fichiers sans la cible (vietnam).
- Porté par une tête apprise sans le jeu jugé, il signale jusqu'à 99 % des sons sans la cible (belize). Dans ces mêmes jeux, il trouve au moins 65 % des sons avec la cible (albufera) ; cela ne promet rien chez nous, et un silence du modèle ne prouve pas une absence. **Il ne tient pas dans un lieu nouveau : ne pas s'en servir tel quel.**
- **Chez nous la cible peut être bien plus rare, et le seuil moins bon.** Le calcul (Bayes) donne la part de signalements justes selon la part de passages qui contiennent un coup de feu. Avec les taux des jeux jamais appris (tableau ci-dessus), à un passage sur 10, cette part va de 10 % (albufera) à 18 % (vietnam) ; écouter au hasard donnerait 10 %. Au pire, le seuil n'apporte donc rien, ou presque. C'est un ordre de grandeur : ces taux comptent des fichiers, dont certains ont plusieurs fenêtres. Avec les taux mesurés dans les jeux appris (deuxième puce), ce serait 18 % à un passage sur 10, 2 % à un passage sur 100, 0,2 % à un passage sur 1 000 : ces chiffres-là sont optimistes et ne s'annoncent pas. Ces raretés sont des hypothèses : personne n'a encore mesuré la vraie.

### Erreurs connues

- À Albufera, elle ne classe pas mieux que le hasard : elle ne se transporte pas partout.
- Les erreurs n'ont pas été étudiées son par son pour cet encodeur.

### Identité

|  |  |
| --- | --- |
| Identifiant | `birdnet_v3_0-3.0.1:head:v1` |
| Type | régression logistique sur les embeddings de BirdNET 3.0.1 (1 280 nombres par fenêtre), centrés et réduits, classes équilibrées |
| Régularisation | C = 0,001, choisi par validation croisée groupée par point d'écoute ; graine 0 |
| Entraînée le | 2026-12-11 |
| A appris | 1 938 fenêtres positives (1 088 fichiers) et 17 834 négatives (10 364 fichiers), de tous les jeux ci-dessus |
| Son attendu | 32 000 Hz, fenêtres de 3 s tous les 1,5 s |
| Empreinte des poids | `weights.npz`, SHA-256 `0f7f078a2e67992acd97b8f5f989a2ec0f54f563073697884089e97f03231cf5` |
| Empreinte du manifeste | `manifest.json`, SHA-256 `549f03c00dfab03d3e01f219dfd3c32cdf89cdd1bdfdb3b146c76748697fdb81` |
| Encodeur BirdNET 3.0.1 | `BirdNET+_V3.0_Global_12K_FP32.onnx`, SHA-256 `1486452fd754cbddca267f1ef6f15bd244178f117fd1461a4fbc0b14a8dca223` ; licence : Apache 2.0, avec des règles d'usage qui excluent le braconnage et la surveillance de personnes à leur insu, et demandent de respecter la vie privée ([texte des règles](https://zenodo.org/records/24362980/files/ACCEPTABLE_USE.txt)) |
