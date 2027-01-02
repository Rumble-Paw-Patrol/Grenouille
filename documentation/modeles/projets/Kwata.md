# Modèles de Kwata : le kwata (singe-araignée, Ateles paniscus)

Page générée par `scripts/modeles/fiches_projets.py` depuis [fiches.yaml](fiches.yaml) et [mesures.json](mesures.json) : ne pas l'éditer. Plan et mots expliqués : [README](README.md).

**Un naturaliste peut-il s'en servir aujourd'hui ? Non : aucun modèle ne peut dire qu'il y a des kwatas, ni qu'il n'y en a plus. Perch 2.0 peut seulement aider à choisir quels passages écouter en premier.**

| Modèle | Usage possible aujourd'hui | AP hors site [95 %] | Hasard | Du pire au meilleur jeu |
| --- | --- | --- | --- | --- |
| [Plus haute des sorties des six singes-araignées de Perch 2.0](#plus-haute-des-sorties-des-six-singes-araignées-de-perch-20) | choisir quoi écouter, hors de Guyane | 0,81 [0,69 ; 0,90] | 0,31 | 0,76 (tierstimmenarchiv) à 0,85 (inaturalist) |
| [Tête sur Perch 2.0 (Kwata, v1)](#tête-sur-perch-20-kwata-v1) | non | 0,68 [0,54 ; 0,81] | 0,31 | 0,65 (tierstimmenarchiv) à 0,71 (inaturalist) |
| [Tête sur BirdNET 3.0.1 (Kwata, v1)](#tête-sur-birdnet-301-kwata-v1) | non | 0,65 [0,51 ; 0,81] | 0,31 | 0,53 (tierstimmenarchiv) à 0,78 (inaturalist) |
| [Sortie « Ateles paniscus » de Perch 2.0](#sortie--ateles-paniscus--de-perch-20) | choisir quoi écouter | 0,51 [0,40 ; 0,66] | 0,31 | 0,35 (tierstimmenarchiv) à 0,67 (inaturalist) |
| [Tête sur BirdNET 2.4 (Kwata, v1)](#tête-sur-birdnet-24-kwata-v1) | non | 0,50 [0,37 ; 0,70] | 0,31 | 0,48 (tierstimmenarchiv) à 0,52 (inaturalist) |

L'AP (précision moyenne) résume le classement : 1 si tous les sons avec la cible passent devant, le hasard si l'ordre ne vaut rien. « Hors site » : mesurée sur des jeux publics que nos têtes n'avaient pas appris ; Perch 2.0, lui, a sans doute déjà entendu ceux que marque la dernière colonne des données, et y est avantagé ; ce qu'on sait de BirdNET est écrit sous ce tableau. Aucun de ces sons ne vient de nos sites. L'intervalle dit ce que donneraient d'autres points d'écoute des mêmes jeux, pas ce qui se passerait dans un lieu nouveau ; pour cela, regarder la dernière colonne.

## Données communes

| Jeu | Provenance | Licence | Fichiers | Positifs | Douteux | Points d'écoute (avec positif) | Heures | Sert à mesurer | Déjà entendu par Perch |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| inaturalist | iNaturalist, sons de terrain de nombreux auteurs | propre à chaque son, en majorité non commerciale | 55 | 21 | 0 | 32 (18) | 2,0 | oui | oui |
| observation-org | observation.org (hurleurs) | CC BY-NC-ND 4.0 | 3 | 0 | 0 | 2 (0) | moins de 0,1 | non | non, à notre connaissance |
| sauim | Sauim, Colonna et al. 2025 (tamarins, Manaus) | MIT pour le dépôt, rien de propre aux sons | 11 | 0 | 0 | 1 (0) | 3,1 | non | non, à notre connaissance |
| tierstimmenarchiv | Tierstimmenarchiv de Berlin (surtout des zoos) | CC BY-SA 3.0, sauf deux fiches CC BY-NC-SA 3.0 | 78 | 22 | 6 | 50 (12) | 2,7 | oui | oui |
| **total** |  |  | 147 | 43 | 6 |  | 7,9 |  |  |

Un fichier est positif si son étiquette dit un singe-araignée (genre Ateles) et n'est pas rangée « douteuse », dans la dernière version de l'écoute et sur un intervalle encore valable. Les étiquettes sont celles des auteurs des jeux : personne du projet ne les a réécoutées. Les douteux ne servent ni à apprendre ni à mesurer. Un jeu sert à mesurer s'il a au moins 10 fichiers avec la cible et autant sans. Quelques fichiers du tableau, muets ou trop douteux, n'ont pas été encodés : les effectifs des mesures peuvent être un peu plus bas.

- **Sensible.** Le kwata est protégé et pourtant chassé. Un lieu et une date d'écoute peuvent guider un chasseur : ils ne figurent dans aucun document public.
- Une absence de signal ne doit jamais servir à dire que l'espèce a disparu d'un site : le rappel n'est pas connu.
- Les 43 fichiers positifs n'en font que 39 différents et sûrs ; 7 seulement sont des *Ateles paniscus*, dont 3 enregistrés en forêt. Les autres sont d'autres singes-araignées, ou des animaux de zoo. ([source](../../../scripts/etude_kwata/RAPPORT.md))
- Perch 2.0 a appris sur iNaturalist et sur les archives de Berlin, d'où viennent les deux jeux qui servent à mesurer : il a sans doute déjà entendu ces sons. Toutes les mesures de Perch ci-dessous sont donc optimistes, avec ou sans tête. C'est sans doute vrai aussi de BirdNET 3.0.1, appris en partie sur iNaturalist. Pour BirdNET 2.4, nous ne savons pas.
- La plupart des sons d'iNaturalist interdisent l'usage commercial ; ceux d'observation.org interdisent aussi de partager une version modifiée, et ceux de Berlin demandent le partage aux mêmes conditions. Les trois têtes ont appris ces sons : leur statut reste à éclaircir avant toute diffusion.
- L'étiquette couvre le fichier entier, silences compris : on ne mesure que le score par fichier.

### Erreurs trouvées depuis dans ces données

Le tableau et toutes les mesures de cette page décrivent la base avec laquelle les têtes ont appris, le 11/12/2026. Une relecture des jeux a montré depuis des étiquettes et des points d'écoute à corriger. Ces corrections ne sont pas encore passées dans la base :

- Les 43 positifs du tableau n'en font plus que 39 : les autres sont des extraits de bandes déjà présentes dans le jeu, ou d'espèce douteuse, et passent en « douteux ». ([source](../../../documentation/tirs-pluie-kwata/jeux-importes.md))
- Des points d'écoute changent aussi : 30 au lieu de 32 pour iNaturalist, et 3 lieux au lieu de 1 pour Sauim. ([source](../../../documentation/tirs-pluie-kwata/jeux-importes.md))
- En validation croisée à l'intérieur des jeux, l'AP de la tête de Perch 2.0 passe de 0,79 à 0,82, bien moins que la largeur des intervalles. Pour les deux têtes BirdNET, cette validation croisée n'a pas été recalculée. ([source](../../../documentation/tirs-pluie-kwata/jeux-importes.md))

**Effet sur l'AP hors site, calculé pour chaque modèle** : 10 fichiers passés en douteux, retirés de l'apprentissage et de la mesure (43 positifs mesurés avant, 39 après), et points d'écoute corrigés pour l'intervalle. Le plus grand changement est celui de « Tête sur BirdNET 2.4 (Kwata, v1) », de 0,50 à 0,45, moins que la largeur de son intervalle.

| Modèle | AP hors site, base d'origine | AP hors site, après corrections | inaturalist | tierstimmenarchiv |
| --- | --- | --- | --- | --- |
| Sortie « Ateles paniscus » de Perch 2.0 | 0,51 [0,40 ; 0,66] | 0,49 [0,37 ; 0,64] | 0,67 puis 0,67 | 0,35 puis 0,30 |
| Plus haute des sorties des six singes-araignées de Perch 2.0 | 0,81 [0,69 ; 0,90] | 0,80 [0,65 ; 0,90] | 0,85 puis 0,85 | 0,76 puis 0,74 |
| Tête sur Perch 2.0 (Kwata, v1) | 0,68 [0,54 ; 0,81] | 0,67 [0,53 ; 0,80] | 0,71 puis 0,72 | 0,65 puis 0,62 |
| Tête sur BirdNET 2.4 (Kwata, v1) | 0,50 [0,37 ; 0,70] | 0,45 [0,34 ; 0,65] | 0,52 puis 0,50 | 0,48 puis 0,40 |
| Tête sur BirdNET 3.0.1 (Kwata, v1) | 0,65 [0,51 ; 0,81] | 0,61 [0,48 ; 0,77] | 0,78 puis 0,77 | 0,53 puis 0,45 |

Les têtes sont réapprises avec la même régularisation ; en choisir une autre sur les données corrigées n'est pas essayé. Les seuils et les fausses alarmes des fiches, plus bas, ne sont pas recalculés.

## Sortie « Ateles paniscus » de Perch 2.0

**C'est elle qui a servi à tirer la file d'écoute du kwata. Elle trie, elle ne conclut pas.**

**Sert à**

- Classer les passages de nos sites avant de les écouter, quand la cible est bien le kwata.

**Ne sert pas à**

- Dire qu'un kwata est présent ou absent.
- Trouver d'autres singes-araignées : la sortie des six espèces y est plus adaptée.

### Mesure hors site

**Moyenne des 2 publications : AP de 0,51 [0,40 ; 0,66], hasard 0,31.**

| Jeu | Fichiers (positifs) | AP [95 %] | Hasard | Sons sans la cible signalés pour trouver 80 % des positifs |
| --- | --- | --- | --- | --- |
| inaturalist | 55 (21) | 0,67 [0,47 ; 0,87] | 0,30 | 56 % |
| tierstimmenarchiv | 72 (22) | 0,35 [0,24 ; 0,56] | 0,32 | 54 % |

### Seuil et fausses alarmes

Aucun seuil n'est réglé. La sortie classe les sons, elle ne dit pas « présent » ou « absent ». Un seuil se règle après l'écoute de sons de nos sites.

### Erreurs connues

- Sa moyenne est basse parce que la plupart des positifs sont d'autres espèces. Sur 8 sons de terrain d'*A. paniscus*, elle fait mieux que la plus haute des six : chance de classer un kwata devant un autre primate de 0,97 [0,84 ; 1,00], contre 0,90 [0,69 ; 1,00]. Ces sons ont sans doute été appris par Perch. ([source](../../../scripts/etude_kwata/RAPPORT.md))
- Sur ces 8 sons, 5 ne sont pas dans la base décrite plus haut : ils viennent des 74 fichiers M4A que l'import avait sautés et que l'étude du kwata a décodés. ([source](../../../documentation/tirs-pluie-kwata/jeux-importes.md))
- Le primate le moins bien séparé est le singe hurleur : il faut s'attendre à en entendre dans la file.

### Identité

|  |  |
| --- | --- |
| Identifiant | `perch_v2-bacpipe1.3.5`, logit Ateles paniscus |
| Type | sortie du modèle publié, aucun apprentissage de notre part |
| Son attendu | 32 000 Hz, fenêtres de 5 s |
| Encodeur Perch 2.0 | `perch_v2_no_dft.onnx`, SHA-256 `4dcf71c18a147198545944bb5149697e89e3ad2e16637fa8f0edf6d13035a017` ; licence : Apache 2.0 |

## Plus haute des sorties des six singes-araignées de Perch 2.0

**Utile pour trier des sons où n'importe quel singe-araignée compte ; en Guyane, la sortie « Ateles paniscus » seule est préférable.**

**Sert à**

- Trier des sons quand la cible est le genre entier.

**Ne sert pas à**

- Dire qu'un kwata est présent ou absent.

### Mesure hors site

**Moyenne des 2 publications : AP de 0,81 [0,69 ; 0,90], hasard 0,31.**

| Jeu | Fichiers (positifs) | AP [95 %] | Hasard | Sons sans la cible signalés pour trouver 80 % des positifs |
| --- | --- | --- | --- | --- |
| inaturalist | 55 (21) | 0,85 [0,72 ; 0,94] | 0,30 | 21 % |
| tierstimmenarchiv | 72 (22) | 0,76 [0,55 ; 0,90] | 0,32 | 54 % |

### Seuil et fausses alarmes

Aucun seuil n'est réglé. La sortie classe les sons, elle ne dit pas « présent » ou « absent ». Un seuil se règle après l'écoute de sons de nos sites.

### Erreurs connues

- Sa moyenne est la plus haute du tableau, mais sur des sons que Perch a sans doute appris et surtout pour d'autres espèces que le kwata.
- Ce qu'elle confond, primate par primate, n'a pas été mesuré.

### Identité

|  |  |
| --- | --- |
| Identifiant | `perch_v2-bacpipe1.3.5`, max de Ateles paniscus, Ateles belzebuth, Ateles chamek, Ateles fusciceps, Ateles geoffroyi, Ateles marginatus |
| Type | sortie du modèle publié, aucun apprentissage de notre part |
| Son attendu | 32 000 Hz, fenêtres de 5 s |
| Encodeur Perch 2.0 | `perch_v2_no_dft.onnx`, SHA-256 `4dcf71c18a147198545944bb5149697e89e3ad2e16637fa8f0edf6d13035a017` ; licence : Apache 2.0 |

## Tête sur Perch 2.0 (Kwata, v1)

**Non : elle a appris surtout d'autres singes-araignées et des animaux de zoo.**

**Sert à**

- Point de comparaison, à réapprendre quand des kwatas de nos sites auront été écoutés.

**Ne sert pas à**

- Chercher le kwata sur nos sites.
- Annoncer un rappel ou une précision pour le kwata.

### Mesure hors site

**Moyenne des 2 publications : AP de 0,68 [0,54 ; 0,81], hasard 0,31.** À l'intérieur des jeux appris, l'AP monte à 0,74 : ce chiffre, tous jeux mélangés, est optimiste et ne s'annonce pas.

| Jeu jamais appris | Fichiers (positifs) | AP [95 %] | Hasard | Sons sans la cible signalés pour trouver 80 % des positifs | Au seuil rangé : positifs trouvés | Au seuil rangé : sons sans la cible signalés |
| --- | --- | --- | --- | --- | --- | --- |
| inaturalist | 55 (21) | 0,71 [0,53 ; 0,87] | 0,30 | 56 % | 76 % | 53 % |
| tierstimmenarchiv | 72 (22) | 0,65 [0,44 ; 0,83] | 0,32 | 48 % | 100 % | 100 % |

### Seuil et fausses alarmes

- Seuil rangé : −2,79 (score brut), par fenêtre, réglé pour une précision d'au moins 21 % dans des jeux où 12 % des fenêtres contiennent la cible.
- Dans ces jeux, il signale 97 % des fenêtres positives et 49 % des autres. Seuil choisi sans le point d'écoute jugé : 95 % des positives, précision 17 % [13 % ; 35 %]. C'est moins que les 21 % demandés : ce seuil est optimiste. Le kit le range pourtant sans réserve, car l'intervalle atteint encore ce plancher.
- Une seule fenêtre suffit pour signaler un fichier entier : même dans les jeux appris (validation croisée), il signale jusqu'à 94 % des fichiers sans la cible (tierstimmenarchiv).
- Porté par une tête apprise sans le jeu jugé, il signale jusqu'à 100 % des sons sans la cible (tierstimmenarchiv). Dans ces mêmes jeux, il trouve au moins 76 % des sons avec la cible (inaturalist) ; cela ne promet rien chez nous, et un silence du modèle ne prouve pas une absence. **Il ne tient pas dans un lieu nouveau : ne pas s'en servir tel quel.**
- **Chez nous la cible peut être bien plus rare, et le seuil moins bon.** Le calcul (Bayes) donne la part de signalements justes selon la part de passages qui contiennent un singe-araignée (genre Ateles). Avec les taux des jeux jamais appris (tableau ci-dessus), à un passage sur 10, cette part va de 10 % (tierstimmenarchiv) à 14 % (inaturalist) ; écouter au hasard donnerait 10 %. Au pire, le seuil n'apporte donc rien, ou presque. C'est un ordre de grandeur : ces taux comptent des fichiers, dont certains ont plusieurs fenêtres. Avec les taux mesurés dans les jeux appris (deuxième puce), ce serait 18 % à un passage sur 10, 2 % à un passage sur 100, 0,2 % à un passage sur 1 000 : ces chiffres-là sont optimistes et ne s'annoncent pas. Ces raretés sont des hypothèses : personne n'a encore mesuré la vraie.

### Erreurs connues

- Ce que l'étude du kwata montre de la même recette, avec d'autres têtes que celle-ci : apprise sans les sons de terrain d'iNaturalist, donc surtout sur des zoos, sa chance de classer un *A. paniscus* devant un autre primate est de 0,53 [0,25 ; 0,78], et pile ou face vaudrait un demi ; apprise avec d'autres auteurs de terrain, 0,81 [0,59 ; 1,00]. La tête rangée, qui a appris les deux sortes de sons, est plus proche du second cas. ([source](../../../scripts/etude_kwata/RAPPORT.md))
- Ces deux mesures ne portent que sur 8 sons de terrain, 6 auteurs, en partie absents de la base décrite plus haut (l'étude en a ajouté). Le chiffre propre au kwata de la tête rangée n'est pas connu. ([source](../../../scripts/etude_kwata/RAPPORT.md))
- La même recette, apprise sans le jeu jugé, confond les singes-araignées avec les capucins, le saki et le hurleur.

### Identité

|  |  |
| --- | --- |
| Identifiant | `perch_v2-bacpipe1.3.5:head:v1` |
| Type | régression logistique sur les embeddings de Perch 2.0 (1 536 nombres par fenêtre), centrés et réduits, classes équilibrées |
| Régularisation | C = 0,001, choisi par validation croisée groupée par point d'écoute ; graine 0 |
| Entraînée le | 2026-12-11 |
| A appris | 1 274 fenêtres positives (43 fichiers) et 9 533 négatives (97 fichiers), de tous les jeux ci-dessus |
| Son attendu | 32 000 Hz, fenêtres de 5 s tous les 2,5 s |
| Empreinte des poids | `weights.npz`, SHA-256 `8f5e288773854178f347bcb5c831698b5c7cf0b3acefedf4e72a6256465eda5f` |
| Empreinte du manifeste | `manifest.json`, SHA-256 `d7c7238d28506027eec2748bc0f45f65c73e04c8ce6a9c8cbb2d04476ea5a658` |
| Encodeur Perch 2.0 | `perch_v2_no_dft.onnx`, SHA-256 `4dcf71c18a147198545944bb5149697e89e3ad2e16637fa8f0edf6d13035a017` ; licence : Apache 2.0 |

## Tête sur BirdNET 2.4 (Kwata, v1)

**Non : c'est la plus faible des têtes de ce projet.**

**Sert à**

- Point de comparaison entre encodeurs.

**Ne sert pas à**

- Chercher le kwata sur nos sites.
- Un usage commercial : la licence de BirdNET 2.4 l'interdit.

### Mesure hors site

**Moyenne des 2 publications : AP de 0,50 [0,37 ; 0,70], hasard 0,31.** À l'intérieur des jeux appris, l'AP monte à 0,66 : ce chiffre, tous jeux mélangés, est optimiste et ne s'annonce pas.

| Jeu jamais appris | Fichiers (positifs) | AP [95 %] | Hasard | Sons sans la cible signalés pour trouver 80 % des positifs | Au seuil rangé : positifs trouvés | Au seuil rangé : sons sans la cible signalés |
| --- | --- | --- | --- | --- | --- | --- |
| inaturalist | 55 (21) | 0,52 [0,32 ; 0,81] | 0,30 | 82 % | 57 % | 59 % |
| tierstimmenarchiv | 72 (22) | 0,48 [0,28 ; 0,73] | 0,32 | 62 % | 100 % | 98 % |

### Seuil et fausses alarmes

- Seuil rangé : −0,70 (score brut), par fenêtre, réglé pour une précision d'au moins 21 % dans des jeux où 12 % des fenêtres contiennent la cible.
- Dans ces jeux, il signale 76 % des fenêtres positives et 38 % des autres. Seuil choisi sans le point d'écoute jugé : 73 % des positives, précision 14 % [9 % ; 30 %]. C'est moins que les 21 % demandés : ce seuil est optimiste. Le kit le range pourtant sans réserve, car l'intervalle atteint encore ce plancher.
- Une seule fenêtre suffit pour signaler un fichier entier : même dans les jeux appris (validation croisée), il signale jusqu'à 96 % des fichiers sans la cible (tierstimmenarchiv).
- Porté par une tête apprise sans le jeu jugé, il signale jusqu'à 98 % des sons sans la cible (tierstimmenarchiv). Dans ces mêmes jeux, il trouve au moins 57 % des sons avec la cible (inaturalist) ; cela ne promet rien chez nous, et un silence du modèle ne prouve pas une absence. **Il ne tient pas dans un lieu nouveau : ne pas s'en servir tel quel.**
- **Chez nous la cible peut être bien plus rare, et le seuil moins bon.** Le calcul (Bayes) donne la part de signalements justes selon la part de passages qui contiennent un singe-araignée (genre Ateles). Avec les taux des jeux jamais appris (tableau ci-dessus), à un passage sur 10, cette part est de 10 % dans chacun d'eux ; écouter au hasard donnerait 10 %. Au pire, le seuil n'apporte donc rien, ou presque. C'est un ordre de grandeur : ces taux comptent des fichiers, dont certains ont plusieurs fenêtres. Avec les taux mesurés dans les jeux appris (deuxième puce), ce serait 18 % à un passage sur 10, 2 % à un passage sur 100, 0,2 % à un passage sur 1 000 : ces chiffres-là sont optimistes et ne s'annoncent pas. Ces raretés sont des hypothèses : personne n'a encore mesuré la vraie.

### Erreurs connues

- La même recette, apprise sans le jeu jugé, sépare mal les capucins et le saki des singes-araignées (0,51 sur *Sapajus*, 0,60 sur *Cebus*, 0,62 sur *Pithecia* ; pile ou face vaudrait un demi). ([source](../../../scripts/etude_kwata/RAPPORT.md))

### Identité

|  |  |
| --- | --- |
| Identifiant | `birdnet-bacpipe1.3.5:head:v1` |
| Type | régression logistique sur les embeddings de BirdNET 2.4 (1 024 nombres par fenêtre), centrés et réduits, classes équilibrées |
| Régularisation | C = 0,001, choisi par validation croisée groupée par point d'écoute ; graine 0 |
| Entraînée le | 2026-12-11 |
| A appris | 2 135 fenêtres positives (43 fichiers) et 15 921 négatives (97 fichiers), de tous les jeux ci-dessus |
| Son attendu | 48 000 Hz, fenêtres de 3 s tous les 1,5 s |
| Empreinte des poids | `weights.npz`, SHA-256 `503022a4f98b5f466adfe780204ac77f102ca8f14e91f6d3dfc57c0d3d5a4a29` |
| Empreinte du manifeste | `manifest.json`, SHA-256 `ef02ed8b8235fcee54b84c531b15ad75fd339f8ad799cc889bcf5c319ca3de63` |
| Encodeur BirdNET 2.4 | `variables.data-00000-of-00001`, SHA-256 `6894e1a23e4f0c0e7a5e26e1ee32c0b5d2fab00638151fd4b2d553afc7a2c073` ; licence : CC BY-NC-SA 4.0 d'après sa documentation, CC BY-NC 4.0 d'après probeBench ; non commerciale dans les deux cas |

## Tête sur BirdNET 3.0.1 (Kwata, v1)

**Non : même défaut d'apprentissage que les autres, et un seuil que le kit lui-même dit provisoire.**

**Sert à**

- Point de comparaison entre encodeurs.

**Ne sert pas à**

- Chercher le kwata sur nos sites.

### Mesure hors site

**Moyenne des 2 publications : AP de 0,65 [0,51 ; 0,81], hasard 0,31.** À l'intérieur des jeux appris, l'AP monte à 0,69 : ce chiffre, tous jeux mélangés, est optimiste et ne s'annonce pas.

| Jeu jamais appris | Fichiers (positifs) | AP [95 %] | Hasard | Sons sans la cible signalés pour trouver 80 % des positifs | Au seuil rangé : positifs trouvés | Au seuil rangé : sons sans la cible signalés |
| --- | --- | --- | --- | --- | --- | --- |
| inaturalist | 55 (21) | 0,78 [0,57 ; 0,93] | 0,30 | 44 % | 86 % | 47 % |
| tierstimmenarchiv | 72 (22) | 0,53 [0,30 ; 0,75] | 0,32 | 54 % | 100 % | 98 % |

### Seuil et fausses alarmes

- Seuil rangé : −1,54 (score brut), par fenêtre, réglé pour une précision d'au moins 21 % dans des jeux où 12 % des fenêtres contiennent la cible.
- Dans ces jeux, il signale 84 % des fenêtres positives et 42 % des autres. Seuil choisi sans le point d'écoute jugé : 81 % des positives, précision 14 % [11 % ; 18 %]. Le kit dit ce seuil **provisoire** : même le haut de cet intervalle reste sous les 21 % demandés.
- Une seule fenêtre suffit pour signaler un fichier entier : même dans les jeux appris (validation croisée), il signale jusqu'à 98 % des fichiers sans la cible (tierstimmenarchiv).
- Porté par une tête apprise sans le jeu jugé, il signale jusqu'à 98 % des sons sans la cible (tierstimmenarchiv). Dans ces mêmes jeux, il trouve au moins 86 % des sons avec la cible (inaturalist) ; cela ne promet rien chez nous, et un silence du modèle ne prouve pas une absence. **Il ne tient pas dans un lieu nouveau : ne pas s'en servir tel quel.**
- **Chez nous la cible peut être bien plus rare, et le seuil moins bon.** Le calcul (Bayes) donne la part de signalements justes selon la part de passages qui contiennent un singe-araignée (genre Ateles). Avec les taux des jeux jamais appris (tableau ci-dessus), à un passage sur 10, cette part va de 10 % (tierstimmenarchiv) à 17 % (inaturalist) ; écouter au hasard donnerait 10 %. Au pire, le seuil n'apporte donc rien, ou presque. C'est un ordre de grandeur : ces taux comptent des fichiers, dont certains ont plusieurs fenêtres. Avec les taux mesurés dans les jeux appris (deuxième puce), ce serait 18 % à un passage sur 10, 2 % à un passage sur 100, 0,2 % à un passage sur 1 000 : ces chiffres-là sont optimistes et ne s'annoncent pas. Ces raretés sont des hypothèses : personne n'a encore mesuré la vraie.

### Erreurs connues

- Dans l'étude du kwata, la même recette apprise sans les sons de terrain d'iNaturalist ne reconnaît pas mieux *A. paniscus* que celle de Perch 2.0 : 0,55 [0,35 ; 0,76], quand pile ou face vaudrait un demi. La tête rangée, elle, a aussi appris ces sons de terrain : ce chiffre n'est pas le sien. Avec d'autres auteurs de terrain, l'étude n'a essayé que Perch 2.0. ([source](../../../scripts/etude_kwata/RAPPORT.md))
- Apprise sans le jeu jugé, elle confond moins le hurleur que celle de Perch, mais pas les capucins ni le saki.

### Identité

|  |  |
| --- | --- |
| Identifiant | `birdnet_v3_0-3.0.1:head:v1` |
| Type | régression logistique sur les embeddings de BirdNET 3.0.1 (1 280 nombres par fenêtre), centrés et réduits, classes équilibrées |
| Régularisation | C = 0,001, choisi par validation croisée groupée par point d'écoute ; graine 0 |
| Entraînée le | 2026-12-11 |
| A appris | 2 135 fenêtres positives (43 fichiers) et 15 921 négatives (97 fichiers), de tous les jeux ci-dessus |
| Son attendu | 32 000 Hz, fenêtres de 3 s tous les 1,5 s |
| Empreinte des poids | `weights.npz`, SHA-256 `3d694f393ead429e6f15a36c72ef67cd075c1a7550d24480ff022c52ba254357` |
| Empreinte du manifeste | `manifest.json`, SHA-256 `4109e927c73c2b0435c4dce92896325007a2de51e47e3fb911488170e67a81f9` |
| Encodeur BirdNET 3.0.1 | `BirdNET+_V3.0_Global_12K_FP32.onnx`, SHA-256 `1486452fd754cbddca267f1ef6f15bd244178f117fd1461a4fbc0b14a8dca223` ; licence : Apache 2.0, avec des règles d'usage qui excluent le braconnage et la surveillance de personnes à leur insu, et demandent de respecter la vie privée ([texte des règles](https://zenodo.org/records/24362980/files/ACCEPTABLE_USE.txt)) |
