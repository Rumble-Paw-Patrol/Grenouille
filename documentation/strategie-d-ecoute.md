# Quels extraits écouter en premier pour trouver des chants d'A. blanci ?

Écrit le 25/12/2026 pour la reprise du 04/01/2027. C'est une proposition : aucune file n'a été ajoutée à `detecteurs/`, et rien n'a changé dans la base.

Cette étude porte sur A. blanci. Pour un projet qui commence, sans aucune écoute, voir [les cent premières écoutes d'un nouveau projet](../scripts/ecoute_guidee/RAPPORT.md) (simulation sur des jeux publics, janvier 2027).

## La réponse

**Pour la prochaine file d'entraînement, prendre les meilleurs scores, avec 2 enregistrements au plus par point d'écoute, et garder un quart de la file tiré par plan, sans score.**

- **Choisir par le score trouve deux fois plus de chants que le hasard.** Sur 120 extraits de 2026 écoutés, on trouve 22 à 23 positifs avec les meilleurs scores et le quota, contre 11 au hasard.
- **La règle proposée ne trouve pas plus de chants que la file 60-20-20 du kit sur 2026.** Les deux donnent 20 à 22 positifs, sur 14 à 15 points d'écoute. L'avantage de la règle proposée est la variété des lieux, et il ne se voit que lorsque les trois stations de 2023 sont dans le vivier : 16 à 17 points d'écoute positifs au lieu de 11 à 12.
- **Le quota sert à varier les lieux.** Sans lui, les deux tiers des positifs trouvés viennent des trois stations de 2023. Avec lui, on trouve moins de positifs en tout (33 à 36 au lieu de 50 à 53), mais sur 17 à 18 points d'écoute au lieu de 13 à 14.
- **Le quart par plan coûte 1 à 2 positifs sur 120 écoutes de 2026.** Il garde des sons ordinaires et peut montrer des chants que le score rate.
- **Aucune façon de choisir ne donne à coup sûr un meilleur détecteur.** Sur une campagne jamais entendue, l'écart avec le hasard va de - 8 à + 8 points d'AP selon la règle, la campagne et l'encodeur. En moyenne sur les quatre campagnes jugées, il va de - 1 à + 3 points : les gains et les pertes se compensent. Le gain sûr porte sur le nombre de chants trouvés par heure d'écoute, pas sur la qualité du détecteur.

**La commande `kit blanci select --method active` a maintenant un quota par point d'écoute, à demander** (`--quota-point 2`), et elle écarte les points d'écoute de test. Elle ne remplace pas encore le script qui a préparé la file (voir « Pourquoi pas une commande du kit »).

## Les mots employés

- **Positif** : dernière version de l'écoute, intervalle encore valable, A. blanci sûr (`blanci` ou `blanci_chorus`). Tous les effectifs de ce document suivent cette règle.
- **Douteux** : seulement un « A. blanci ? ». Il coûte une écoute, mais ne compte pas parmi les positifs trouvés.
- **Point d'écoute** : un enregistreur à un endroit. En 2023, c'est la station.
- **Tête** : le petit modèle qui apprend à reconnaître l'espèce à partir des nombres donnés par un encodeur (BirdNET 2.4 ou Perch 2.0).
- **Score** : la note que la tête donne à un extrait, celle de sa meilleure fenêtre. Plus elle est haute, plus la tête croit entendre A. blanci.
- **AP** (précision moyenne) : une note entre 0 et 1, haute quand les extraits avec l'espèce sont classés devant les autres.

## La méthode

**On rejoue l'écoute après coup.** Les 420 extraits de 30 secondes des lots 1 et 2 sont déjà écoutés : on connaît la réponse. On fait comme si on ne la connaissait pas. On part de 40 extraits au hasard, la tête apprend dessus, une règle choisit les 40 suivants, on découvre leurs réponses, et on recommence.

| Vivier | Extraits | Positifs | Douteux | Points d'écoute | Points d'écoute positifs |
|---|---|---|---|---|---|
| 2023 (Kaw, Trésor, Molokoï) | 150 | 43 | 11 | 3 | 3 |
| 2026 (Mataroni, CDR, Patawa Est, Patawa Ouest) | 270 | 26 | 6 | 92 | 18 |
| Ensemble | 420 | 69 | 17 | 95 | 21 |

Neuf façons de choisir sont comparées :

- **Au hasard**.
- **Par plan** : à parts égales entre site et tranche horaire.
- **Diversité des sons** : l'extrait dont une fenêtre est la plus éloignée de tout ce qui a été écouté (Sener et Savarese, 2018 ; `select --method coverage` du kit suit la même idée).
- **Scores incertains** : ceux où la tête hésite le plus (Lewis et Gale, 1994).
- **File 60-20-20 du kit** : incertains, meilleurs scores, hasard (`select --method active`).
- **Meilleurs scores**.
- **Score puis diversité** : les 120 meilleurs scores, puis les 40 plus variés parmi eux (idée proche de Zhdanov, 2019).
- **Meilleurs scores avec quota** : 2 extraits au plus par point d'écoute et par tour.
- **Le même, plus un quart par plan** : la règle proposée. Elle a été ajoutée après avoir vu les huit autres résultats.

**Répétitions** : 18 départs différents pour compter les chants, 11 pour juger la tête. À chaque départ, toutes les règles partent des mêmes 40 extraits. Les fourchettes des figures vont du 10e au 90e centile des départs.

**La tête** est la régression logistique du kit, avec C = 0,001. C'est la valeur que la règle du kit choisit dans 7 essais sur 8 (de 40 à 420 extraits, deux encodeurs). Elle est gardée fixe, car la rechercher à chaque tour aurait été trop long.

**Le jeu test_v1 n'est pas utilisé.** Le script cache toutes les écoutes hors des lots 1 et 2 avant de lire les étiquettes. Aucun résultat du banc n'a été lu.

## Combien de chants trouvés

![Positifs trouvés sur 120 écoutes](strategie-d-ecoute/positifs.png)

Moyennes après 120 écoutes, départ compris. Le premier nombre est pour BirdNET 2.4, le second pour Perch 2.0.

| Façon de choisir | Positifs, lots 1 et 2 | Points d'écoute positifs, lots 1 et 2 | Positifs, 2026 seul | Points d'écoute positifs, 2026 seul |
|---|---|---|---|---|
| Au hasard | 21 / 21 | 10 / 10 | 11 / 11 | 9 / 9 |
| Par plan | 20 / 20 | 8 / 8 | 8 / 8 | 8 / 8 |
| Diversité des sons | 25 / 23 | 8 / 8 | 11 / 11 | 9 / 9 |
| Scores incertains | 21 / 23 | 10 / 12 | 17 / 16 | 14 / 13 |
| File 60-20-20 du kit | 31 / 34 | 11 / 12 | 21 / 22 | 14 / 15 |
| Meilleurs scores | 50 / 53 | 13 / 14 | 22 / 24 | 15 / 16 |
| Score puis diversité | 34 / 36 | 11 / 12 | 14 / 14 | 10 / 11 |
| Meilleurs scores, quota de 2 | 33 / 36 | 17 / 18 | 22 / 23 | 15 / 16 |
| **Le même, plus un quart par plan** | **34 / 37** | **16 / 17** | **20 / 22** | **14 / 15** |

- **Les meilleurs scores vont là où l'espèce chante déjà beaucoup.** Dans l'ensemble des lots, 34 à 35 de leurs 50 à 53 positifs viennent des trois stations de 2023. Le quota ramène l'écoute vers 2026 : 20 à 22 positifs de 2026, contre 16 à 18 sans quota et 7 au hasard.
![Points d'écoute positifs sur 120 écoutes](strategie-d-ecoute/points.png)

- **Dans 2026 seul, le quota ne change rien** : le vivier n'a que 3 extraits au plus par point d'écoute. La règle n'y est donc presque pas mise à l'épreuve. Dans le corpus entier, où un point d'écoute a des centaines d'enregistrements, elle devrait compter davantage, mais ce n'est pas mesuré.
- **Face à la file 60-20-20 du kit, la règle proposée gagne des lieux, pas des chants de 2026.** Sur 2026 seul, à 120 écoutes et au même départ, la file du kit trouve en moyenne 0,8 positif de plus avec BirdNET 2.4 (de - 3 à + 4 selon le départ) et 0,2 de plus avec Perch 2.0 (de - 4 à + 2) : c'est une égalité. Sur les deux lots, la règle proposée trouve 3 positifs et 5 points d'écoute positifs de plus. Or la file proposée plus bas est à 83 % de 2026, là où le quota n'est presque pas mis à l'épreuve : son avantage y est attendu, pas démontré.
- **Chercher la diversité des sons n'aide pas à trouver les chants de 2026.** Sur 2026 seul, elle fait à peu près comme le hasard à 120 écoutes (0,1 à 0,6 positif de plus) et un peu mieux à 160 (1 à 2 de plus). Sur les deux lots, elle trouve plus de positifs que le hasard : 23 à 25 contre 21 à 120 écoutes, puis 34 contre 26 à 160. Ce gain vient des trois stations de 2023 : à 120 écoutes, elle y trouve 18 à 19 positifs contre 13 au hasard, et moins de positifs de 2026 (5 contre 7).
- **Le tirage par plan n'est pas fait pour trouver des chants.** Il donne autant de places aux sites où l'espèce est rare. Il reste nécessaire pour mesurer, donc pour le test.
- **Le constat tient quand les chants sont plus rares.** On a retiré des positifs de 2026 au hasard, pour descendre à la présence de 6,6 % estimée par les poids de tirage. Le quota trouve alors 14 à 15 positifs, contre 8 au hasard.
- **Il tient aussi quand on a déjà beaucoup écouté.** Avec 200 extraits de départ et 80 de plus, on passe de 32 à 54 positifs avec le quota, contre 45 ou 46 au hasard.

C'est cohérent avec un résultat connu : quand la classe cherchée est rare, aller chercher directement ses exemples peut mieux servir que les stratégies classiques d'apprentissage actif (Attenberg et Provost, 2010).

## La tête est-elle meilleure ailleurs ?

On retire une campagne entière, on rejoue l'écoute sur les autres, puis on juge la tête sur la campagne retirée. Seules les campagnes avec au moins 10 positifs sont jugées : Kaw, Trésor, Molokoï (2023) et Mataroni (janvier 2026).

![AP sur la campagne écartée](strategie-d-ecoute/ecart.png)

| Façon de choisir, 120 écoutes | BirdNET 2.4, moyenne des quatre | Perch 2.0, moyenne des quatre | BirdNET 2.4, Mataroni | Perch 2.0, Mataroni |
|---|---|---|---|---|
| Au hasard | 0,74 | 0,83 | 0,59 | 0,75 |
| File 60-20-20 du kit | 0,75 | 0,84 | 0,59 | 0,73 |
| Meilleurs scores | 0,76 | 0,85 | 0,54 | 0,75 |
| Meilleurs scores, quota de 2 | 0,77 | 0,83 | 0,62 | 0,76 |
| Le même, plus un quart par plan | 0,76 | 0,83 | 0,60 | 0,76 |
| Tout le vivier écouté | 0,76 | 0,86 | 0,57 | 0,76 |

- **Les écarts sont petits en moyenne, mais pas dans chaque campagne.** Le tableau suivant donne l'écart avec le hasard, au même départ. À Mataroni avec BirdNET 2.4, trois règles perdent 6 à 8 points : les meilleurs scores, le score puis diversité, et la diversité. À Trésor, plusieurs règles gagnent 7 à 8 points.
- **Le signe change d'un encodeur à l'autre.** À Trésor, le quota gagne 8 points avec BirdNET 2.4 et en perd 2 à 3 avec Perch 2.0. On ne peut donc pas classer les règles sur ce critère.
- **Les meilleurs scores sans quota ont la meilleure moyenne avec Perch 2.0, mais trois des quatre campagnes jugées sont des stations de 2023.** Cette règle apprend surtout sur 2023 : la moyenne l'avantage. À Mataroni, la campagne qui ressemble aux futures, elle ne fait pas mieux que le hasard.
- **Écouter plus ne suffit pas.** Avec 120 écoutes au hasard, on est déjà à 2 ou 3 points de ce que donne tout le vivier. Ces lots ne disent pas si des campagnes nouvelles aideraient davantage.
- **En moyenne, l'encodeur compte plus que la règle d'écoute** : Perch 2.0 est 6 à 11 points devant BirdNET 2.4 à écoutes égales. Ce n'est pas un choix d'encodeur : c'est le rôle du banc.

Écart d'AP avec le hasard, en points, après 120 écoutes (moyenne de 11 départs). Le premier nombre est pour BirdNET 2.4, le second pour Perch 2.0.

| Façon de choisir | Kaw | Trésor | Molokoï | Mataroni | Moyenne des quatre |
|---|---|---|---|---|---|
| Par plan | 0 / - 1 | 0 / + 4 | + 1 / + 1 | - 4 / 0 | - 1 / + 1 |
| Diversité des sons | + 2 / + 2 | - 2 / + 1 | + 2 / 0 | - 8 / 0 | - 1 / + 1 |
| Scores incertains | + 2 / - 1 | + 4 / + 2 | + 1 / + 2 | - 2 / + 2 | + 1 / + 1 |
| File 60-20-20 du kit | - 1 / + 1 | + 4 / + 5 | + 2 / + 2 | 0 / - 2 | + 1 / + 2 |
| Meilleurs scores | + 5 / - 1 | + 7 / + 8 | + 2 / + 2 | - 6 / 0 | + 2 / + 2 |
| Score puis diversité | + 4 / + 2 | + 5 / - 2 | + 2 / + 1 | - 7 / - 1 | + 1 / 0 |
| Meilleurs scores, quota de 2 | + 2 / + 1 | + 8 / - 3 | + 1 / + 1 | + 3 / + 1 | + 3 / 0 |
| Le même, plus un quart par plan | 0 / - 1 | + 8 / - 1 | + 1 / + 1 | 0 / + 1 | + 2 / 0 |

## Les limites

1. **Les 420 extraits ont eux-mêmes été choisis.** Ils viennent d'un tirage par plan, sans aucun score : c'est une bonne nouvelle, aucun détecteur n'a filtré ce vivier. Mais 65 % sont aux heures de pic, et 2023 y est surreprésenté. La simulation ne dit donc pas tout du corpus entier.
2. **Les poids de tirage n'avaient pas été écrits pour l'entraînement.** Ils ont été recalculés d'après la règle du plan. Ils sont approchés, car le contrôle qualité a changé depuis. Ils ne servent qu'à estimer la présence de l'espèce : 6,6 % des extraits en 2026 au lieu de 9,8 % dans le vivier. Les nombres de positifs trouvés ne sont pas corrigés.
3. **Le vivier est petit.** On choisit 40 extraits parmi quelques centaines ; en vrai, parmi 50 715 enregistrements possibles. Les meilleurs scores y seront plus hauts, mais les faux amis très bien notés y seront aussi plus nombreux. Le rendement réel n'est pas prévu ici.
4. **Peu de lieux portent les positifs.** En 2026, 24 des 26 positifs viennent de Mataroni en janvier. Chaque campagne de 2023 n'a qu'un point d'écoute dans le vivier. Les fourchettes disent l'effet du départ, pas ce qu'on verrait dans une autre forêt.
5. **Le score ne trouve que ce que la tête reconnaît déjà.** Un chant faible ou inhabituel garde un score bas. C'est la raison du quart par plan.
6. **Le quota de 2 et la part d'un quart sont des choix, pas des réglages optimisés.** Aucune autre valeur n'a été essayée.

## La prochaine file

**Le complément du test passe d'abord** (`documentation/jeux-entrainement-test-v2.md`). La file d'entraînement vient après.

Une file de 120 enregistrements est prête dans `rapports/autonomie-noel/strategie/file_proposee/` : 90 par les scores et 30 par plan. Le poste ouvre l'enregistrement entier : 4 h de son, environ 3 h d'écoute au rythme de test_v1 (23 secondes par extrait de 30 secondes).

| Campagne | Par scores | Par plan |
|---|---|---|
| Mataroni, janvier 2026 | 71 | 5 |
| Patawa Est | 8 | 4 |
| Patawa Ouest | 3 | 5 |
| CDR | 2 | 2 |
| Kaw, Trésor, Molokoï (2023) | 6 | 14 |

- **Score utilisé** : la moyenne des trois têtes déjà apprises sur les lots 1 et 2 (`scripts/jeux_v2/noter.py`).
- **Écartés** : les points d'écoute de test, Mataroni en mai 2026 (gardé pour le contrôle final), et tout enregistrement déjà écouté.
- **Gabaret et Pai sont aussi écartés**, parce qu'ils pourraient rejoindre le test (option 2d). Si vous décidez que non, ce sont les meilleurs candidats pour varier les lieux : ajouter `--hors-plan`.
- **Mataroni prend 71 places sur 90.** C'est là que les scores sont hauts et que se trouvent 57 des 92 points d'écoute d'entraînement de 2026. La file apportera donc surtout des positifs d'une campagne déjà connue.

Marche à suivre :

1. Copier le contenu de `file_proposee/`, sauf `tirage.csv`, dans `detecteurs/Blanci/annotations/files_ecoute/lot3/`, puis l'écouter dans le poste. `tirage.csv` contient les scores : ne pas l'ouvrir avant la fin.
2. Écouter les 120 enregistrements, puis lancer `bilan_file.py` (commande plus bas). Il compare la proportion d'enregistrements positifs dans la part « scores » et dans la part « plan ». Si la part « scores » n'en a pas plus, le score n'a pas aidé : ne pas refaire de file de cette façon, et revoir la règle.
3. Ces écoutes vont à l'entraînement, jamais au test : elles sont choisies par un score, et feraient paraître un détecteur meilleur qu'il n'est.

```
uv run --no-sync python scripts/strategie_ecoute/proposer_file.py --n 120   # 2 minutes, déjà fait
uv run --no-sync python scripts/strategie_ecoute/bilan_file.py              # après l'écoute, 15 secondes
```

### Pourquoi attendre la fin de la file pour juger le score

- **La présence des lots 1 et 2 ne peut pas servir de seuil.** Elle est comptée par extrait de 30 secondes, alors que la file fait écouter des enregistrements de 2 minutes, où l'on a plus de chances d'entendre un chant. De plus, 20 enregistrements sur 120 viennent des stations de 2023, où l'espèce est plus présente. Même tirée sans score, une file de cette composition aurait déjà 15 % d'extraits de 30 secondes positifs (10 % avec les poids de tirage), et sans doute davantage d'enregistrements positifs. Un seuil de « 4 positifs sur 40 » serait donc le plus souvent dépassé, même avec un score inutile. Sur 20 000 files tirées au sort, un score inutile ne resterait sous ce seuil que dans 0 à 42 % des cas : 42 % avec les poids de tirage si un enregistrement de 2 minutes n'a pas plus de chances de contenir un chant qu'un extrait de 30 secondes, 14 % sans les poids, et moins de 5 % dès qu'un enregistrement vaut deux extraits indépendants (`bilan_file.py --fiabilite`). Ce seuil laisserait donc passer un score inutile dans plus de la moitié des cas, quelle que soit l'hypothèse.
- **La part « plan » donne le bon repère** : mêmes 2 minutes, même annotateur, même période d'écoute, aucun score. Après 40 écoutes, elle ne compterait qu'une dizaine d'enregistrements : c'est trop peu pour comparer. `bilan_file.py` ne donne donc que l'avancement tant que la file n'est pas finie.
- **La règle peut se tromper.** On a tiré au sort 20 000 files de même composition, d'après la présence par campagne des lots 1 et 2 (69 positifs). On ne sait pas combien d'enregistrements de 2 minutes contiennent un chant : plusieurs hypothèses ont été essayées. Un score inutile est reconnu dans 61 à 86 % des cas. Un score qui double la présence est rejeté à tort dans 0 à 30 % des cas. Un score qui ne la multiplie que par 1,5 est rejeté à tort dans 2 à 54 % des cas. Le résultat est donc un indice, pas une preuve (`bilan_file.py --fiabilite`).
- **Les deux parts n'ont pas la même composition.** La part « plan » contient 14 enregistrements de 2023 sur 30, la part « scores » 6 sur 90. L'espèce est plus présente en 2023 : la comparaison est donc un peu sévère pour le score.

### Pourquoi pas une commande du kit

La plus proche serait `kit blanci select --method active --mix 0,0.75,0.25 --n 120`. Avec le quota ajouté le 26/12/2026, elle devient `kit blanci select --method active --mix 0,0.75,0.25 --n 120 --quota-point 2`. Elle ne convient toujours pas aujourd'hui, pour trois raisons :

- **Elle ne met de côté ni Mataroni en mai 2026, ni Gabaret et Pai.** Le script les écarte ; la commande n'écarte que les points d'écoute de test.
- **Elle peut prendre deux enregistrements du même jour au même point d'écoute.** Le script n'en prend qu'un par jour.
- **Elle s'arrête sur une erreur** : la tête BirdNET 2.4 enregistrée n'a aucun score en base (« lancer `kit <détecteur> score` »).

Deux défauts sont corrigés depuis le 26/12/2026. Le premier : la commande n'écartait pas les points d'écoute de test. Parmi les 40 enregistrements jamais écoutés aux scores les plus hauts du corpus, 21 viennent d'un tel point ; elle les retire maintenant avant le choix, et la file garde sa taille.

Le second : elle n'avait pas de quota par point d'écoute. L'option `--quota-point` l'ajoute :

- **Sans l'option, rien ne change.** La valeur 2 est une proposition, pas encore validée : aucun quota ne s'applique tant qu'on ne le demande pas.
- **Le quota limite les enregistrements choisis par un score**, incertains et meilleurs scores ensemble. La part au hasard n'est pas limitée, comme la part « plan » du script : un point d'écoute peut donc dépasser le quota par cette part.
- **Les enregistrements déjà écoutés ne comptent pas**, comme dans le script : le quota vaut pour une file, et une nouvelle file repart de zéro.
- **Un point d'écoute est un micro, sur un site, dans un jeu.** Une station de 2023 garde ses enregistreurs successifs. Sur les 191 triplets de la base, la commande et le script forment les mêmes 189 points d'écoute.
- **Si le quota empêche de remplir la file, elle est plus courte**, et la commande dit de combien et pourquoi.

**La commande et le script choisissent-ils pareil ?** Oui pour la part par scores, quand il n'y a qu'un enregistrement par jour : même choix dans 200 viviers fabriqués sur 200 (60 à 600 enregistrements, 5 à 60 points d'écoute, quota de 2). Quand un point d'écoute a plusieurs enregistrements le même jour, le choix diffère dans 157 viviers sur 200, à cause de la règle d'un seul par jour. Limite : ce sont des scores tirés au sort, qui vérifient la règle et ne disent rien du nombre de chants trouvés. La part au hasard n'est pas comparée : le script répartit entre sites et tranches horaires, la commande entre micros et heures.

## Rejouer

```
uv run --no-sync python scripts/strategie_ecoute/preparer.py                               # 3 minutes sur une machine chargée
uv run --no-sync python scripts/strategie_ecoute/simuler.py --partie recolte --graines 18  # 10 à 13 minutes en tout
uv run --no-sync python scripts/strategie_ecoute/simuler.py --partie ecart --graines 11    # 10 à 12 minutes en tout
uv run --no-sync python scripts/strategie_ecoute/resumer_strategie.py
```

`simuler.py` s'arrête proprement après 9 minutes : relancer la même commande reprend où elle en était. Les tableaux sont dans `scripts/strategie_ecoute/resultats/`, sans micro, date ni identifiant.

## Références

Seuls les résumés ou les notices de ces articles ont été vérifiés en ligne le 25/12/2026, pas leur texte entier.

- Attenberg et Provost, 2010, « Why label when you can search? », KDD 2010, 423-432, <https://doi.org/10.1145/1835804.1835859> : chercher des exemples plutôt que de les faire étiqueter, quand une classe est très rare. Seuls le titre et le sous-titre ont été vus : la phrase qui le cite plus haut vient d'une connaissance générale de l'article.
- Lewis et Gale, 1994, « A sequential algorithm for training text classifiers », SIGIR 1994, <https://arxiv.org/abs/cmp-lg/9407020> : choisir les exemples où le modèle hésite.
- Sener et Savarese, 2018, « Active learning for convolutional neural networks: a core-set approach », ICLR 2018, <https://arxiv.org/abs/1708.00489> : choisir des exemples qui couvrent bien l'ensemble.
- Zhdanov, 2019, « Diverse mini-batch active learning », <https://arxiv.org/abs/1901.05954> : mélanger intérêt et diversité dans un même lot.
