# Modèles de Rain : la pluie

Page générée par `scripts/modeles/fiches_projets.py` depuis [fiches.yaml](fiches.yaml) et [mesures.json](mesures.json) : ne pas l'éditer. Plan et mots expliqués : [README](README.md).

**Un naturaliste peut-il s'en servir aujourd'hui ? Oui pour noter à côté de chaque son une réponse « pluie » à comparer entre sons d'un même enregistreur. Non pour jeter des sons, ni pour dire combien il a plu.**

| Modèle | Usage possible aujourd'hui | AP hors site [95 %] | Hasard | Du pire au meilleur jeu |
| --- | --- | --- | --- | --- |
| [Tête sur BirdNET 3.0.1 (Rain, v1)](#tête-sur-birdnet-301-rain-v1) | non, tant qu'aucun son de Guyane n'est écouté | 0,85 [0,78 ; 0,91] | 0,43 | 0,54 (esc50) à 1,00 (hardrain-java) |
| [Tête sur Perch 2.0 (Rain, v1)](#tête-sur-perch-20-rain-v1) | non, tant qu'aucun son de Guyane n'est écouté | 0,80 [0,75 ; 0,82] | 0,44 | 0,31 (esc50) à 1,00 (hardrain-java) |
| [Sortie « pluie » de Perch 2.0](#sortie--pluie--de-perch-20) | noter la pluie à côté du son | 0,77 [0,69 ; 0,82] | 0,44 | 0,34 (esc50) à 1,00 (hardrain-java) |
| [Tête sur BirdNET 2.4 (Rain, v1)](#tête-sur-birdnet-24-rain-v1) | non | 0,76 [0,67 ; 0,81] | 0,43 | 0,24 (esc50) à 1,00 (hardrain-bresil) |
| [Sortie « pluie » moins sortie « ruisseau » de Perch 2.0](#sortie--pluie--moins-sortie--ruisseau--de-perch-20) | non (à abandonner) | 0,40 [0,33 ; 0,47] | 0,44 | 0,12 (esc50) à 0,70 (hardrain-java) |

L'AP (précision moyenne) résume le classement : 1 si tous les sons avec la cible passent devant, le hasard si l'ordre ne vaut rien. « Hors site » : mesurée sur des jeux publics que nos têtes n'avaient pas appris ; Perch 2.0, lui, a sans doute déjà entendu ceux que marque la dernière colonne des données, et y est avantagé ; ce qu'on sait de BirdNET est écrit sous ce tableau. Aucun de ces sons ne vient de nos sites. L'intervalle dit ce que donneraient d'autres points d'écoute des mêmes jeux, pas ce qui se passerait dans un lieu nouveau ; pour cela, regarder la dernière colonne.

## Données communes

| Jeu | Provenance | Licence | Fichiers | Positifs | Douteux | Points d'écoute (avec positif) | Heures | Sert à mesurer | Déjà entendu par Perch |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| beambient | CoarseSoundNet, Gebhard et al. 2026 (forêt tempérée) | CC BY-NC-SA 4.0 | 1 418 | 408 | 0 | 23 (7) | 2,0 | oui | non, à notre connaissance |
| edansa | EDANSA, Çoban et al. 2022 (toundra, Alaska) | CC BY 4.0 | 1 397 | 705 | 87 | 61 (40) | 3,9 | oui | non, à notre connaissance |
| esc50 | ESC-50, Piczak 2015 (sons de Freesound) | CC BY-NC 3.0 | 360 | 40 | 0 | 5 (5) | 0,5 | oui | oui |
| hardrain-bresil | hardRain, Metcalf et al. 2020 (forêt amazonienne, Brésil) | CC BY 4.0 | 1 921 | 1 421 | 0 | 14 (13) | 8,0 | oui | non, à notre connaissance |
| hardrain-java | hardRain, Metcalf et al. 2020 (Java) | CC BY 4.0 | 2 000 | 1 500 | 0 | 10 (10) | 8,3 | oui | non, à notre connaissance |
| htsforest | CoarseSoundNet, Gebhard et al. 2026 | CC BY-NC-SA 4.0 | 951 | 0 | 0 | 5 (0) | 1,3 | non | non, à notre connaissance |
| xavier2024 | Xavier et al. 2024 (Amazonie, Brésil) | CC BY 4.0 | 3 | 2 | 0 | 1 (1) | moins de 0,1 | non | non, à notre connaissance |
| **total** |  |  | 8 050 | 4 076 | 87 |  | 24,1 |  |  |

Un fichier est positif si son étiquette dit de la pluie et n'est pas rangée « douteuse », dans la dernière version de l'écoute et sur un intervalle encore valable. Les étiquettes sont celles des auteurs des jeux : personne du projet ne les a réécoutées. Les douteux ne servent ni à apprendre ni à mesurer. Un jeu sert à mesurer s'il a au moins 10 fichiers avec la cible et autant sans. Quelques fichiers du tableau, muets ou trop douteux, n'ont pas été encodés : les effectifs des mesures peuvent être un peu plus bas.

- Peu sensible : la pluie ne met personne en cause. Le risque est scientifique : écarter des sons « de pluie » pourrait faire disparaître des soirs où les grenouilles chantent.
- ESC-50, BE-Ambient et HTS-Forest interdisent l'usage commercial ; les deux derniers demandent aussi le partage aux mêmes conditions. Une tête les a appris : son statut reste à éclaircir avant toute diffusion.
- Perch 2.0 a pu entendre les sons d'ESC-50, qui viennent de Freesound. Pour BirdNET 2.4 et BirdNET 3.0.1, nous ne savons pas s'ils ont entendu certains de ces jeux : une fuite par Freesound est possible pour BirdNET 3.0.1, et n'a pas été vérifiée.
- Dans hardRain, la cible est la pluie forte. La pluie faible n'y est ni positive ni négative : ces mesures ne disent rien d'elle. ([source](../../../documentation/tirs-pluie-kwata/jeux-importes.md))

### Erreurs trouvées depuis dans ces données

Le tableau et toutes les mesures de cette page décrivent la base avec laquelle les têtes ont appris, le 11/12/2026. Une relecture des jeux a montré depuis des étiquettes et des points d'écoute à corriger. Ces corrections ne sont pas encore passées dans la base :

- Dans hardrain-bresil, les 14 points d'écoute n'en font que 13 : deux noms désignent le même enregistreur, et les sons sans pluie étaient rangés sous un faux lieu. ([source](../../../documentation/tirs-pluie-kwata/jeux-importes.md))
- Dans htsforest, les 5 points d'écoute sont des lots d'étiquetage et non des lieux : ils n'en font que 1. ([source](../../../documentation/tirs-pluie-kwata/jeux-importes.md))
- Aucune étiquette ne change. La validation croisée à l'intérieur des jeux et la précision du seuil dépendent des anciens points d'écoute : elles n'ont pas été recalculées.

**Effet sur l'AP hors site, calculé pour chaque modèle** : aucune étiquette ne change, donc l'AP non plus ; seuls les points d'écoute, et avec eux l'intervalle, sont corrigés.

| Modèle | AP hors site, base d'origine | AP hors site, après corrections | beambient | edansa | esc50 | hardrain-bresil | hardrain-java |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Sortie « pluie » de Perch 2.0 | 0,77 [0,69 ; 0,82] | 0,77 [0,69 ; 0,82] | 0,98 puis 0,98 | 0,75 puis 0,75 | 0,34 puis 0,34 | 1,00 puis 1,00 | 1,00 puis 1,00 |
| Sortie « pluie » moins sortie « ruisseau » de Perch 2.0 | 0,40 [0,33 ; 0,47] | 0,40 [0,33 ; 0,47] | 0,31 puis 0,31 | 0,48 puis 0,48 | 0,12 puis 0,12 | 0,67 puis 0,67 | 0,70 puis 0,70 |
| Tête sur Perch 2.0 (Rain, v1) | 0,80 [0,75 ; 0,82] | 0,80 [0,75 ; 0,82] | 1,00 puis 1,00 | 0,90 puis 0,90 | 0,31 puis 0,31 | 1,00 puis 1,00 | 1,00 puis 1,00 |
| Tête sur BirdNET 2.4 (Rain, v1) | 0,76 [0,67 ; 0,81] | 0,76 [0,67 ; 0,81] | 0,99 puis 0,99 | 0,82 puis 0,82 | 0,24 puis 0,24 | 1,00 puis 1,00 | 1,00 puis 1,00 |
| Tête sur BirdNET 3.0.1 (Rain, v1) | 0,85 [0,78 ; 0,91] | 0,85 [0,78 ; 0,91] | 0,99 puis 0,99 | 0,88 puis 0,88 | 0,54 puis 0,54 | 1,00 puis 1,00 | 1,00 puis 1,00 |

Les têtes gardent leur régularisation ; en choisir une autre sur les données corrigées n'est pas essayé. Les seuils et les fausses alarmes des fiches, plus bas, ne sont pas recalculés.

## Sortie « pluie » de Perch 2.0

**Oui comme nombre noté à côté de chaque son, à comparer entre sons d'un même enregistreur ; non comme réponse « il pleut ».**

**Sert à**

- Ajouter la pluie aux analyses de l'activité des grenouilles, comme une mesure parmi d'autres.
- Choisir des sons à écouter pour régler un seuil sur place.

**Ne sert pas à**

- Écarter des enregistrements.
- Donner des millimètres de pluie.
- Comparer deux enregistreurs différents sans réglage.

### Mesure hors site

**Moyenne des 4 publications : AP de 0,77 [0,69 ; 0,82], hasard 0,44.**

| Jeu | Fichiers (positifs) | AP [95 %] | Hasard | Sons sans la cible signalés pour trouver 80 % des positifs |
| --- | --- | --- | --- | --- |
| beambient | 1 196 (408) | 0,98 [0,85 ; 1,00] | 0,35 | 0,5 % |
| edansa | 1 368 (705) | 0,75 [0,47 ; 0,88] | 0,52 | 37 % |
| esc50 | 360 (40) | 0,34 [0,25 ; 0,53] | 0,13 | 36 % |
| hardrain-bresil | 1 921 (1 421) | 1,00 [1,00 ; 1,00] | 0,74 | 0 % |
| hardrain-java | 2 000 (1 500) | 1,00 [1,00 ; 1,00] | 0,75 | 0 % |

### Seuil et fausses alarmes

Aucun seuil n'est réglé. La sortie classe les sons, elle ne dit pas « présent » ou « absent ». Un seuil se règle après l'écoute de sons de nos sites.

### Erreurs connues

- Un cours d'eau ressemble à de la pluie et fait monter cette sortie.
- Un seuil de pluie réglé ailleurs ne se transporte pas d'un enregistreur à l'autre. ([source](../../../scripts/signal_pluie/RAPPORT.md))
- ESC-50, le jeu où elle est la plus faible, oppose la pluie à des sosies (gouttes, eau versée, vagues, feu qui crépite) ; et Perch a pu entendre ces sons, ce qui l'avantage encore.
- À BE-Ambient, la pluie ne vient que de 7 points d'écoute : ce bon score est fragile. ([source](../../../scripts/signal_pluie/RAPPORT.md))

### Identité

|  |  |
| --- | --- |
| Identifiant | `perch_v2-bacpipe1.3.5`, logit Rain |
| Type | sortie du modèle publié, aucun apprentissage de notre part |
| Son attendu | 32 000 Hz, fenêtres de 5 s |
| Encodeur Perch 2.0 | `perch_v2_no_dft.onnx`, SHA-256 `4dcf71c18a147198545944bb5149697e89e3ad2e16637fa8f0edf6d13035a017` ; licence : Apache 2.0 |

## Sortie « pluie » moins sortie « ruisseau » de Perch 2.0

**Non : elle ne classe pas les sons mieux que le hasard.**

**Sert à**

- Rien. Elle est gardée pour qu'on ne la réessaie pas : l'idée était de retirer l'effet des cours d'eau.

**Ne sert pas à**

- Remplacer la sortie « pluie » seule.

### Mesure hors site

**Moyenne des 4 publications : AP de 0,40 [0,33 ; 0,47], hasard 0,44.**

| Jeu | Fichiers (positifs) | AP [95 %] | Hasard | Sons sans la cible signalés pour trouver 80 % des positifs |
| --- | --- | --- | --- | --- |
| beambient | 1 196 (408) | 0,31 [0,14 ; 0,53] | 0,35 | 85 % |
| edansa | 1 368 (705) | 0,48 [0,25 ; 0,68] | 0,52 | 72 % |
| esc50 | 360 (40) | 0,12 [0,10 ; 0,18] | 0,13 | 60 % |
| hardrain-bresil | 1 921 (1 421) | 0,67 [0,65 ; 0,68] | 0,74 | 98 % |
| hardrain-java | 2 000 (1 500) | 0,70 [0,68 ; 0,72] | 0,75 | 91 % |

### Seuil et fausses alarmes

Aucun seuil n'est réglé. La sortie classe les sons, elle ne dit pas « présent » ou « absent ». Un seuil se règle après l'écoute de sons de nos sites.

### Erreurs connues

- Explication probable, non vérifiée : la pluie fait aussi monter la sortie « ruisseau », et la différence efface ce qu'on cherche.

### Identité

|  |  |
| --- | --- |
| Identifiant | `perch_v2-bacpipe1.3.5`, différence de Rain, Stream |
| Type | sortie du modèle publié, aucun apprentissage de notre part |
| Son attendu | 32 000 Hz, fenêtres de 5 s |
| Encodeur Perch 2.0 | `perch_v2_no_dft.onnx`, SHA-256 `4dcf71c18a147198545944bb5149697e89e3ad2e16637fa8f0edf6d13035a017` ; licence : Apache 2.0 |

## Tête sur Perch 2.0 (Rain, v1)

**Pas encore : elle classe bien la pluie forte de plusieurs jeux, mais son seuil n'a jamais été essayé chez nous.**

**Sert à**

- Candidate à comparer à la sortie « pluie » de Perch quand la file de pluie aura été écoutée.

**Ne sert pas à**

- Écarter des enregistrements.
- Dire « il pleut » avec le seuil rangé : il a été réglé dans des jeux où la pluie fait plus de la moitié des sons.

### Mesure hors site

**Moyenne des 4 publications : AP de 0,80 [0,75 ; 0,82], hasard 0,44.** À l'intérieur des jeux appris, l'AP monte à 1,00 : ce chiffre, tous jeux mélangés, est optimiste et ne s'annonce pas.

| Jeu jamais appris | Fichiers (positifs) | AP [95 %] | Hasard | Sons sans la cible signalés pour trouver 80 % des positifs | Au seuil rangé : positifs trouvés | Au seuil rangé : sons sans la cible signalés |
| --- | --- | --- | --- | --- | --- | --- |
| beambient | 1 196 (408) | 1,00 [0,96 ; 1,00] | 0,35 | 0,1 % | 100 % | 69 % |
| edansa | 1 368 (705) | 0,90 [0,69 ; 0,96] | 0,52 | 25 % | 77 % | 20 % |
| esc50 | 360 (40) | 0,31 [0,28 ; 0,37] | 0,13 | 20 % | 100 % | 62 % |
| hardrain-bresil | 1 921 (1 421) | 1,00 [1,00 ; 1,00] | 0,74 | 0 % | plus de 99 % | 10 % |
| hardrain-java | 2 000 (1 500) | 1,00 [1,00 ; 1,00] | 0,75 | 0 % | 100 % | 75 % |

### Seuil et fausses alarmes

- Seuil rangé : −3,44 (score brut), par fenêtre, réglé pour une précision d'au moins 80 % dans des jeux où 66 % des fenêtres contiennent la cible.
- Dans ces jeux, il signale plus de 99 % des fenêtres positives et 48 % des autres. Seuil choisi sans le point d'écoute jugé : plus de 99 % des positives, précision 77 % [74 % ; 86 %]. C'est moins que les 80 % demandés : ce seuil est optimiste. Le kit le range pourtant sans réserve, car l'intervalle atteint encore ce plancher.
- Une seule fenêtre suffit pour signaler un fichier entier : même dans les jeux appris (validation croisée), il signale jusqu'à 87 % des fichiers sans la cible (hardrain-java).
- Porté par une tête apprise sans le jeu jugé, il signale jusqu'à 75 % des sons sans la cible (hardrain-java). Dans ces mêmes jeux, il trouve au moins 77 % des sons avec la cible (edansa) ; cela ne promet rien chez nous, et un silence du modèle ne prouve pas une absence. **Il ne tient pas dans un lieu nouveau : ne pas s'en servir tel quel.**
- **Chez nous la cible peut être bien plus rare, et le seuil moins bon.** Le calcul (Bayes) donne la part de signalements justes selon la part de passages qui contiennent de la pluie. Avec les taux des jeux jamais appris (tableau ci-dessus), à un passage sur 10, cette part va de 13 % (hardrain-java) à 52 % (hardrain-bresil) ; écouter au hasard donnerait 10 %. C'est un ordre de grandeur : ces taux comptent des fichiers, dont certains ont plusieurs fenêtres. Avec les taux mesurés dans les jeux appris (deuxième puce), ce serait 19 % à un passage sur 10, 2 % à un passage sur 100, 0,2 % à un passage sur 1 000 : ces chiffres-là sont optimistes et ne s'annoncent pas. Ces raretés sont des hypothèses : personne n'a encore mesuré la vraie.

### Erreurs connues

- Devant des sosies (ESC-50), elle tombe beaucoup plus bas que dans les autres jeux.
- Dans les deux jeux hardRain, toutes les têtes et la sortie « pluie » de Perch sont presque parfaites : les sons sans pluie y sont trop faciles. Ces jeux gonflent la moyenne.

### Identité

|  |  |
| --- | --- |
| Identifiant | `perch_v2-bacpipe1.3.5:head:v1` |
| Type | régression logistique sur les embeddings de Perch 2.0 (1 536 nombres par fenêtre), centrés et réduits, classes équilibrées |
| Régularisation | C = 0,001, choisi par validation croisée groupée par point d'écoute ; graine 0 |
| Entraînée le | 2026-12-11 |
| A appris | 17 135 fenêtres positives (4 076 fichiers) et 8 968 négatives (3 723 fichiers), de tous les jeux ci-dessus |
| Son attendu | 32 000 Hz, fenêtres de 5 s tous les 2,5 s |
| Empreinte des poids | `weights.npz`, SHA-256 `1f06edab98590a91a785a299342bda6e2b2b43abe5eba569f473a60385794a8c` |
| Empreinte du manifeste | `manifest.json`, SHA-256 `e96801baec7347f00448f72b37eb1708b5ac0a3bfb7d9fd39d251b4c39e40656` |
| Encodeur Perch 2.0 | `perch_v2_no_dft.onnx`, SHA-256 `4dcf71c18a147198545944bb5149697e89e3ad2e16637fa8f0edf6d13035a017` ; licence : Apache 2.0 |

## Tête sur BirdNET 2.4 (Rain, v1)

**Non : aucune raison de la préférer à la sortie « pluie » de Perch.**

**Sert à**

- Point de comparaison entre encodeurs.

**Ne sert pas à**

- Écarter des enregistrements ou dire « il pleut ».
- Un usage commercial : la licence de BirdNET 2.4 l'interdit.

### Mesure hors site

**Moyenne des 4 publications : AP de 0,76 [0,67 ; 0,81], hasard 0,43.** À l'intérieur des jeux appris, l'AP monte à 0,99 : ce chiffre, tous jeux mélangés, est optimiste et ne s'annonce pas.

| Jeu jamais appris | Fichiers (positifs) | AP [95 %] | Hasard | Sons sans la cible signalés pour trouver 80 % des positifs | Au seuil rangé : positifs trouvés | Au seuil rangé : sons sans la cible signalés |
| --- | --- | --- | --- | --- | --- | --- |
| beambient | 1 196 (408) | 0,99 [0,89 ; 1,00] | 0,35 | 0 % | 100 % | 61 % |
| edansa | 1 368 (705) | 0,82 [0,49 ; 0,93] | 0,51 | 46 % | 27 % | 2 % |
| esc50 | 360 (40) | 0,24 [0,18 ; 0,38] | 0,13 | 39 % | 100 % | 70 % |
| hardrain-bresil | 1 921 (1 421) | 1,00 [1,00 ; 1,00] | 0,74 | 0 % | 100 % | 79 % |
| hardrain-java | 2 000 (1 500) | 1,00 [1,00 ; 1,00] | 0,75 | 0 % | 100 % | 99 % |

### Seuil et fausses alarmes

- Seuil rangé : −3,60 (score brut), par fenêtre, réglé pour une précision d'au moins 80 % dans des jeux où 62 % des fenêtres contiennent la cible.
- Dans ces jeux, il signale 99 % des fenêtres positives et 41 % des autres. Seuil choisi sans le point d'écoute jugé : 99 % des positives, précision 78 % [72 % ; 85 %]. C'est moins que les 80 % demandés : ce seuil est optimiste. Le kit le range pourtant sans réserve, car l'intervalle atteint encore ce plancher.
- Une seule fenêtre suffit pour signaler un fichier entier : même dans les jeux appris (validation croisée), il signale jusqu'à 98 % des fichiers sans la cible (hardrain-java).
- Porté par une tête apprise sans le jeu jugé, il signale jusqu'à 99 % des sons sans la cible (hardrain-java). Il peut aussi **rater la cible** : à edansa, il ne trouve que 27 % des sons qui la contiennent. Un silence du modèle ne veut donc pas dire que la cible est absente. **Il ne tient pas dans un lieu nouveau : ne pas s'en servir tel quel.**
- **Chez nous la cible peut être bien plus rare, et le seuil moins bon.** Le calcul (Bayes) donne la part de signalements justes selon la part de passages qui contiennent de la pluie. Avec les taux des jeux jamais appris (tableau ci-dessus), à un passage sur 10, cette part va de 10 % (hardrain-java) à 59 % (edansa) ; écouter au hasard donnerait 10 %. Au pire, le seuil n'apporte donc rien, ou presque. C'est un ordre de grandeur : ces taux comptent des fichiers, dont certains ont plusieurs fenêtres. Avec les taux mesurés dans les jeux appris (deuxième puce), ce serait 21 % à un passage sur 10, 2 % à un passage sur 100, 0,2 % à un passage sur 1 000 : ces chiffres-là sont optimistes et ne s'annoncent pas. Ces raretés sont des hypothèses : personne n'a encore mesuré la vraie.

### Erreurs connues

- C'est la tête la plus faible devant les sosies d'ESC-50.
- Les erreurs n'ont pas été étudiées son par son pour cet encodeur.

### Identité

|  |  |
| --- | --- |
| Identifiant | `birdnet-bacpipe1.3.5:head:v1` |
| Type | régression logistique sur les embeddings de BirdNET 2.4 (1 024 nombres par fenêtre), centrés et réduits, classes équilibrées |
| Régularisation | C = 0,001, choisi par validation croisée groupée par point d'écoute ; graine 0 |
| Entraînée le | 2026-12-11 |
| A appris | 31 676 fenêtres positives (4 076 fichiers) et 19 032 négatives (3 739 fichiers), de tous les jeux ci-dessus |
| Son attendu | 48 000 Hz, fenêtres de 3 s tous les 1,5 s |
| Empreinte des poids | `weights.npz`, SHA-256 `551a8ddde2cb88f647133ccf99caafd98e977f51281358649a9d97f93a1733c1` |
| Empreinte du manifeste | `manifest.json`, SHA-256 `3fad444dc9c8950b17ece0fa55e4702f44ab73368b036d9c8a951dbfc367b356` |
| Encodeur BirdNET 2.4 | `variables.data-00000-of-00001`, SHA-256 `6894e1a23e4f0c0e7a5e26e1ee32c0b5d2fab00638151fd4b2d553afc7a2c073` ; licence : CC BY-NC-SA 4.0 d'après sa documentation, CC BY-NC 4.0 d'après probeBench ; non commerciale dans les deux cas |

## Tête sur BirdNET 3.0.1 (Rain, v1)

**Pas encore : c'est la plus prometteuse devant les sosies de la pluie, mais rien ne dit qu'elle tienne en Guyane.**

**Sert à**

- Candidate à comparer à la sortie « pluie » de Perch quand la file de pluie aura été écoutée.

**Ne sert pas à**

- Écarter des enregistrements.
- Dire « il pleut » avec le seuil rangé.

### Mesure hors site

**Moyenne des 4 publications : AP de 0,85 [0,78 ; 0,91], hasard 0,43.** À l'intérieur des jeux appris, l'AP monte à 0,99 : ce chiffre, tous jeux mélangés, est optimiste et ne s'annonce pas.

| Jeu jamais appris | Fichiers (positifs) | AP [95 %] | Hasard | Sons sans la cible signalés pour trouver 80 % des positifs | Au seuil rangé : positifs trouvés | Au seuil rangé : sons sans la cible signalés |
| --- | --- | --- | --- | --- | --- | --- |
| beambient | 1 196 (408) | 0,99 [0,92 ; 1,00] | 0,35 | 0,1 % | 100 % | 77 % |
| edansa | 1 368 (705) | 0,88 [0,70 ; 0,95] | 0,51 | 24 % | 45 % | 3 % |
| esc50 | 360 (40) | 0,54 [0,36 ; 0,77] | 0,13 | 21 % | 100 % | 64 % |
| hardrain-bresil | 1 921 (1 421) | 1,00 [1,00 ; 1,00] | 0,74 | 0 % | 100 % | 49 % |
| hardrain-java | 2 000 (1 500) | 1,00 [1,00 ; 1,00] | 0,75 | 0 % | 100 % | 97 % |

### Seuil et fausses alarmes

- Seuil rangé : −2,05 (score brut), par fenêtre, réglé pour une précision d'au moins 80 % dans des jeux où 62 % des fenêtres contiennent la cible.
- Dans ces jeux, il signale 99 % des fenêtres positives et 41 % des autres. Seuil choisi sans le point d'écoute jugé : 98 % des positives, précision 78 % [71 % ; 93 %]. C'est moins que les 80 % demandés : ce seuil est optimiste. Le kit le range pourtant sans réserve, car l'intervalle atteint encore ce plancher.
- Une seule fenêtre suffit pour signaler un fichier entier : même dans les jeux appris (validation croisée), il signale jusqu'à 100 % des fichiers sans la cible (hardrain-bresil).
- Porté par une tête apprise sans le jeu jugé, il signale jusqu'à 97 % des sons sans la cible (hardrain-java). Il peut aussi **rater la cible** : à edansa, il ne trouve que 45 % des sons qui la contiennent. Un silence du modèle ne veut donc pas dire que la cible est absente. **Il ne tient pas dans un lieu nouveau : ne pas s'en servir tel quel.**
- **Chez nous la cible peut être bien plus rare, et le seuil moins bon.** Le calcul (Bayes) donne la part de signalements justes selon la part de passages qui contiennent de la pluie. Avec les taux des jeux jamais appris (tableau ci-dessus), à un passage sur 10, cette part va de 10 % (hardrain-java) à 64 % (edansa) ; écouter au hasard donnerait 10 %. Au pire, le seuil n'apporte donc rien, ou presque. C'est un ordre de grandeur : ces taux comptent des fichiers, dont certains ont plusieurs fenêtres. Avec les taux mesurés dans les jeux appris (deuxième puce), ce serait 21 % à un passage sur 10, 2 % à un passage sur 100, 0,2 % à un passage sur 1 000 : ces chiffres-là sont optimistes et ne s'annoncent pas. Ces raretés sont des hypothèses : personne n'a encore mesuré la vraie.

### Erreurs connues

- Devant des sosies (ESC-50), une bonne part de ses réponses hautes sont fausses, même si elle y fait mieux que les autres têtes. Cette avance est à lire avec prudence : nous ne savons pas si BirdNET 3.0.1 a déjà entendu ces sons.
- Les erreurs n'ont pas été étudiées son par son pour cet encodeur.

### Identité

|  |  |
| --- | --- |
| Identifiant | `birdnet_v3_0-3.0.1:head:v1` |
| Type | régression logistique sur les embeddings de BirdNET 3.0.1 (1 280 nombres par fenêtre), centrés et réduits, classes équilibrées |
| Régularisation | C = 0,001, choisi par validation croisée groupée par point d'écoute ; graine 0 |
| Entraînée le | 2026-12-11 |
| A appris | 31 676 fenêtres positives (4 076 fichiers) et 19 032 négatives (3 739 fichiers), de tous les jeux ci-dessus |
| Son attendu | 32 000 Hz, fenêtres de 3 s tous les 1,5 s |
| Empreinte des poids | `weights.npz`, SHA-256 `f41356b584db86aa51721072da3ab4686a5608f763c7167f491029a7c58fb6f7` |
| Empreinte du manifeste | `manifest.json`, SHA-256 `09ac20ba12af335fed2270ec3b34979b6b843311d2a1ef4e8867689f1cbf8bd0` |
| Encodeur BirdNET 3.0.1 | `BirdNET+_V3.0_Global_12K_FP32.onnx`, SHA-256 `1486452fd754cbddca267f1ef6f15bd244178f117fd1461a4fbc0b14a8dca223` ; licence : Apache 2.0, avec des règles d'usage qui excluent le braconnage et la surveillance de personnes à leur insu, et demandent de respecter la vie privée ([texte des règles](https://zenodo.org/records/24362980/files/ACCEPTABLE_USE.txt)) |
