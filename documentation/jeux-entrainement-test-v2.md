# Faut-il refaire les jeux d'entraînement et de test d'A. blanci ?

Écrit le 24/12/2026 pour la reprise du 04/01/2027, corrigé le 25/12/2026 (partie A recomptée, partie E). C'est une proposition : rien n'a changé dans `partition_v1.csv` ni dans les files d'écoute.

## La réponse

**Non, il ne faut pas refaire le découpage. Il faut compléter le jeu de test, avec environ 181 enregistrements de 2 minutes : 6 h de son, environ 4 h 40 d'écoute au rythme de test_v1.**

- **Le découpage est bon.** Aucun point d'écoute n'est des deux côtés. Dans l'ensemble, aucun écart n'est démontré entre l'éloignement du test et celui du reste du corpus, mais les intervalles (29 à 66 %, pour 50 % attendus à égalité) sont trop larges pour conclure à l'égalité.
- **Le test manque de chants, surtout en 2026.** Sur les campagnes de 2026, celles qui ressemblent aux futures, il n'a que 3 enregistrements positifs, sur 2 points d'écoute. Il ne peut presque rien mesurer.
- **La file proposée devrait apporter environ 26 positifs de plus, sur une quinzaine de points d'écoute.** C'est une prévision, sans doute un peu haute. Un tirage au hasard, avec autant d'écoutes dans chaque niveau, en ajouterait environ quatre fois moins.
- **Ce que cela ne réglera pas.** La part des chants trouvés (le rappel) restera connue avec une grande marge, environ 65 points de large. Ce que le complément améliore vraiment, c'est le classement des enregistrements et la comparaison de deux modèles.
- **La validation croisée reste l'outil pour choisir le modèle.** Le test complété sert une seule fois, à la fin, pour juger le modèle retenu.

Pour commencer le 4 janvier : écouter d'abord le pilote de 20 enregistrements (40 minutes de son, environ une demi-heure au même rythme). La marche à suivre est à la fin.

## Les mots employés

- **Positif** : un intervalle encore valable d'A. blanci sûr (`blanci` ou `blanci_chorus`) touche l'extrait ou l'enregistrement. Une réécoute ne retire que ce qu'elle couvre. Tous les effectifs de ce document suivent cette règle, sur les enregistrements gardés par le contrôle qualité.
- **Douteux** : aucun A. blanci sûr, mais un « A. blanci ? ». Dans le test, il n'est compté ni positif ni négatif : il n'est pas jugé, et son nombre est donné.
- **Point d'écoute** : un enregistreur à un endroit. Il est tout entier dans l'entraînement ou tout entier dans le test.
- **Rappel** : sur 100 enregistrements où l'espèce chante, combien le détecteur en trouve.
- **AP** (précision moyenne) : une note entre 0 et 1. Elle est haute quand les enregistrements avec l'espèce sont classés devant les autres.
- **Intervalle à 95 %** : la fourchette où se trouve probablement la vraie valeur. Plus elle est large, moins on sait.
- **Niveaux du test** : niveau 1, des points d'écoute nouveaux dans des campagnes de 2026 déjà vues à l'entraînement ; niveau 2, RNRT, un site entier tenu à l'écart ; niveau 3, une station sur deux de 2023.

## A. Ce que le test actuel peut mesurer

| Jeu | Extraits positifs | Extraits douteux | Enregistrements positifs | Enregistrements douteux | Points d'écoute positifs |
|---|---|---|---|---|---|
| Entraînement (lots 1 et 2) | 69 sur 420 | 17 | 69 sur 420 | 17 | 21 sur 95 |
| Test v1, entier | 64 sur 984 | 33 | 25 sur 246 | 10 | 5 sur 59 |
| Niveau 1, points nouveaux de 2026 | 10 sur 324 | 5 | 3 sur 81 | 2 | 2 sur 24 |
| Niveau 2, RNRT | 0 sur 328 | 4 | 0 sur 82 | 1 | 0 sur 32 |
| Niveau 3, stations de 2023 | 54 sur 332 | 24 | 22 sur 83 | 7 | 3 sur 3 |

Ces comptes ont été refaits le 25/12/2026. Le test est compté en extraits de 30 secondes : une écoute faite d'un bloc de 2 minutes en fait quatre, comme au jugement. Ce sont les mêmes comptes que ceux du banc (984 extraits, 64 positifs, 33 douteux ; 246 enregistrements, 25 positifs, 10 douteux). La première version de ce document en donnait 56 sur 954 et 24 sur 246 : elle gardait ces blocs entiers, ne lisait que la dernière version de chaque écoute et comptait les douteux comme négatifs. L'entraînement est compté sur les écoutes de Léonard. Trois extraits de 2026 sont positifs d'après Benoît, mais avec un doute écrit : ils sont ici parmi les 17 douteux. L'entraînement a donc 26 positifs de 2026 sur 18 points d'écoute avec cette règle, et 29 sur 19 si l'on suit l'un ou l'autre annotateur, comme le font les têtes et les simulations. Le compte utile est celui des enregistrements : quatre extraits d'un même enregistrement ne sont pas quatre preuves.

![Ce que test_v1 sait du rappel](jeux-v2/figures/largeurs.png)

- **Niveau 1** : l'intervalle du rappel va de 16 % à 100 %. Autant dire qu'on ne sait rien. Celui de l'AP va de 0,33 à 1.
- **RNRT** : le rappel ne se mesure pas, faute de chant. Ce niveau dit seulement que l'espèce y est rare ou absente (moins de 12 % des enregistrements).
- **2023** : 22 positifs, mais sur 3 points d'écoute seulement. L'intervalle va de 10 % à 100 %, parce que trois lieux ne disent presque rien d'un quatrième. **Limite** : à Molokoï, la station du test et celle de l'entraînement sont voisines. Elles ne sont pas le même point d'écoute, mais elles peuvent entendre les mêmes mâles. Le niveau 3 dit donc ce que vaut un modèle à une autre station d'une forêt connue, pas dans un lieu éloigné. Le banc n'est pas touché : il écarte Molokoï en entier.
- **Une réécoute partielle avait faussé le compte** : un enregistrement de Molokoï (2023) a été écouté en entier, avec des A. blanci sûrs, puis réécouté de 30 à 60 secondes seulement avec un « A. blanci ? ». La première version de ce document ne lisait que la réécoute et le comptait négatif. Il est maintenant positif, et le script du jugement suit la même règle que le banc (`commun_jeux.verite_extraits`).
- **Test entier** : le rappel va de 28 % à 96 %, et l'AP de 0,69 à 0,94. Mais ce mélange est surtout une mesure de 2023. L'AP elle-même passe de 0,74 à 0,84, avec les mêmes scores : 0,75 en rendant positif l'enregistrement de Molokoï, puis 0,84 en ne jugeant plus les 10 douteux, qui comptaient comme des erreurs du détecteur. Ce n'est donc pas un progrès du détecteur.

**Méthode.** Chaque enregistrement compte à l'inverse de sa probabilité de tirage (Horvitz et Thompson, 1952). L'intervalle traite chaque point d'écoute comme un bloc (Korn et Graubard, 1998), sauf celui de l'AP, obtenu par 1 000 tirages avec remise des points d'écoute. Le détecteur utilisé pour ce diagnostic est la moyenne de trois têtes logistiques, une par encodeur. Ce n'est pas la première lecture de test_v1 : du 3 au 7 décembre, une tête logistique sur chacun des trois encodeurs du banc y a déjà été jugée (`documentation/modeles/comparaison.md`), et le 11 décembre deux autres, sur Perch 2.0 et BirdNET 3.0.1 (`documentation/stockage-embeddings-int8.md`). Ces résultats ne doivent pas servir à choisir. Le complément proposé, jamais écouté, est la partie vraiment neuve du test. Le diagnostic a été refait le 25/12 avec le même détecteur, seulement pour corriger les étiquettes. **Limite** : avec moins d'une dizaine de points d'écoute positifs, l'intervalle de l'AP est trop étroit ; il se lit comme un ordre de grandeur.

## B. Le test ressemble-t-il au corpus ?

On mesure la distance entre chaque fenêtre et sa plus proche voisine de l'entraînement, pour le test puis pour le corpus non annoté (107 266 enregistrements, représentés par un échantillon repondéré de 39 184 fenêtres). Le détail est au point 7 de [structure-acoustique-corpus.md](structure-acoustique-corpus.md).

- **Sur tout le corpus, aucun écart n'est démontré entre le test et le terrain.** Une fenêtre du terrain est plus loin de l'entraînement qu'une fenêtre du test dans 40 % des cas pour Perch 2.0 [34 ; 52], 42 % pour BirdNET 2.4 [29 ; 61] et 49 % pour BirdNET 3.0.1 [39 ; 66]. Ces intervalles sont trop larges pour conclure à l'égalité, qui serait à 50 %.
- **En 2026, le test est un peu trop facile pour deux encodeurs sur trois.** Une fenêtre du terrain est plus loin de l'entraînement qu'une fenêtre du test dans 58 % des cas pour BirdNET 2.4 et 61 % pour BirdNET 3.0.1, au lieu de 50 %. Perch 2.0 ne voit pas d'écart.
- **Peu d'ambiances sont vraiment absentes du test** : 4 à 7 % du corpus n'a rien de ressemblant dans le test.

Ce que le test ne couvre pas :

- **Quatre campagnes sur douze, soit 11 % du corpus** : Gabaret (deux passages), Pai et Mataroni en mai.
- **La pluie** : 2 enregistrements de test sur 246, contre 3,7 % du corpus. Le marqueur de pluie n'a jamais été vérifié à l'oreille.
- **Le milieu de journée et la saison basse** sont peu écoutés (15 % et 9 % des écoutes, contre 42 % et 20 % du corpus). C'était voulu, et les probabilités de tirage le corrigent, mais avec peu d'écoutes.

## C. Ce que coûte un lieu nouveau

On retire de plus en plus de l'entraînement et on regarde baisser l'AP, en moyenne sur quatre campagnes (point 5 de l'étude) :

| On écarte… | Perch 2.0 | BirdNET 2.4 | BirdNET 3.0.1 |
|---|---|---|---|
| l'enregistrement jugé | 0,85 | 0,81 | 0,86 |
| son point d'écoute | 0,84 | 0,80 | 0,86 |
| sa campagne | 0,82 | 0,74 | 0,86 |
| sa forêt | 0,81 | 0,73 | 0,85 |

- **Écarter le point d'écoute ne change presque rien** : la baisse est d'un point au plus, et aucune n'est nette.
- **Écarter la campagne coûte cher à BirdNET 2.4, l'encodeur du modèle en service, à Mataroni.** La baisse moyenne de 6 points tient à cette campagne (−22) ; elle est de −3 à Trésor et nulle ou positive à Kaw (+2) et Molokoï (0). Une seule campagne montre l'effet : on ne sait pas s'il se reproduira. Mataroni est la seule campagne de 2026 jugée et la seule qui a plus de 2 points d'écoute positifs (18) : l'écart est mal mesuré dans les trois autres, et on ne peut pas dire qu'il y est absent. En moyenne, Perch 2.0 perd 2 points. BirdNET 3.0.1 n'en perd pas de façon visible.
- **Conséquence** : un test fait de points d'écoute nouveaux dans des campagnes connues (niveau 1) ne dit pas ce qui se passera dans une campagne nouvelle. Pour cela, il faut écarter des campagnes entières en validation croisée.

## D. Les options comparées

La vérité n'est connue que pour les enregistrements écoutés. On fabrique donc 300 mondes plausibles : dans chacun, chaque enregistrement contient ou non l'espèce, avec une chance qui dépend de son score. Chaque option est appliquée dans chaque monde, et on compare son résultat à la vérité de ce monde.

![Positifs et largeur d'intervalle de chaque option](jeux-v2/figures/options.png)

| Option | Écoute, au rythme de test_v1 | Positifs de 2026 | Points d'écoute positifs | Largeur de l'intervalle du rappel | Biais du rappel | Erreur type de l'AP | Corpus : campagnes couvertes |
|---|---|---|---|---|---|---|---|
| 1. Garder test_v1 | 0 h | 6 (3 en vrai) | 5 (2 en vrai) | 92 points | + 4 points | 0,26 | 8 sur 12 |
| 2a. Compléter au hasard, tous les points d'écoute de test mélangés (premier témoin) | 4,6 h | 10 | 8 | 86 | 0 | 0,20 | 8 |
| 2a bis. Compléter au hasard, avec la même répartition que 2b entre niveau 1 et RNRT (second témoin) | 4,7 h | 11 | 8 | 82 | 0 | 0,17 | 8 |
| **2b. Compléter par strates de score** | **4,6 h** | **28** | **18** | **64** | **+ 5** | **0,14** | **8** |
| 2c. La même, en double | 9 h | 49 | 24 | 59 | + 4 | 0,10 | 8 |
| 2d. 2b, plus Gabaret et Pai | 6,7 h | 43 | 28 | 62 | + 8 | 0,10 | 11 |
| 3a. Déplacer 8 points d'écoute positifs vers le test | 0 h | 17 | 13 | 60, mais faussé | autre unité | non calculée | 8 |
| 3b. 2b, plus 14 points d'écoute de Mataroni pris au hasard | 5,5 h | 41 | 26 | 54 | + 5 | 0,11 | 8 |
| 4. Validation croisée seule, sans toucher au test | 0 h | 23 (29 en vrai), dans l'entraînement | 17 (19 en vrai) | 47 (41 en vrai) | autre unité | non calculée | 7 |

**Pourquoi deux témoins au hasard.** La largeur, le rappel et l'AP du tableau se lisent sur le niveau 1 seul. Le premier témoin n'y place qu'environ 69 écoutes sur 181, parce que RNRT a plus d'enregistrements ; l'option 2b y en place 124. Une partie de son avance sur ce témoin vient donc seulement de là. Le second témoin fait autant d'écoutes que 2b dans chaque groupe : c'est à lui qu'il faut comparer 2b pour savoir ce qu'apportent les strates de score.

**Biais du rappel** : de combien le rappel annoncé dépasse le vrai, en moyenne, à 1 ou 2 points près (300 mondes). C'est le défaut connu d'un rapport de deux estimations quand les chants à score bas sont rarement tirés.

**Le monde simulé se trompe dans les deux sens.** Il donne 6 positifs à test_v1, qui en a 3, et 23 aux extraits d'entraînement de 2026, qui en ont 29 (écoutes de Léonard ou de Benoît). Quand la vérité est connue, le tableau la donne entre parenthèses, et c'est elle qu'il faut lire. Comparer les options entre elles est plus sûr que lire chaque nombre. Le classement est le même quand on suppose que les points d'écoute ne diffèrent pas entre eux. Les options 3a et 4 comptent des extraits de 30 secondes déjà écoutés, et non des enregistrements de 2 minutes : leur rappel ne se compare pas à celui des autres lignes (« autre unité »), et leur AP n'a pas été simulée.

**La validation croisée est donc mieux fournie que le test**, avec 29 positifs sur 19 points d'écoute sans une heure d'écoute de plus. C'est pour cela qu'elle sert à choisir le modèle. Elle ne remplace pas le test : ses points d'écoute ont servi à l'entraînement et aux réglages, 25 de ses 29 positifs viennent de la seule campagne de Mataroni, et aucun ne vient de RNRT.

### Le biais de choisir le test avec un détecteur

Si on choisit les écoutes avec un détecteur, on ne voit jamais les chants qu'il rate. Mesuré sur le niveau 1, à 124 écoutes, avec un vrai rappel de 69 % :

| Choix des écoutes | Rappel annoncé | Erreur |
|---|---|---|
| Les meilleurs scores du détecteur jugé | 100 % | + 31 points |
| Les meilleurs scores d'un autre score | 99 % | + 31 points |
| Tirage par strates, en oubliant les probabilités | 92 % | + 23 points |
| Tirage par strates, avec les probabilités | 77 % | + 8 points |
| Le même, réuni à test_v1 (ce qui est proposé) | 73 % | + 5 points |

**Les probabilités de tirage sont donc indispensables.** Sans elles, le complément ferait paraître n'importe quel modèle bien meilleur qu'il n'est. Même avec elles, le rappel annoncé reste un peu trop haut : de 5 points ici, de 3 points dans une autre série de 500 mondes. C'est peu devant la largeur de l'intervalle, mais il faut le dire avec le résultat.

### Le biais de déplacer des points d'écoute parce qu'ils sont positifs

Un point d'écoute où l'on a trouvé l'espèce en trois extraits est un lieu où elle chante beaucoup, donc un lieu facile. À Mataroni, dans les mondes simulés, les 8 points d'écoute déplacés ont une présence de l'espèce de 22 % au lieu de 7 %, un rappel de 89 % au lieu de 80 % et une AP de 0,81 au lieu de 0,62. L'entraînement perdrait aussi environ 12 positifs, sur 69. **Cette option est à écarter.** Si l'on veut plus de points d'écoute dans le test, il faut les prendre au hasard, positifs ou non (option 3b).

### Pourquoi l'option 2b

- À écoutes égales dans chaque niveau, elle ajoute environ quatre fois plus de positifs que le hasard (22 contre 6). Test_v1 compris, cela fait 28 positifs contre 11.
- L'intervalle du rappel passe de 82 à 64 points de large, et l'erreur sur l'AP baisse d'un peu plus d'un cinquième (de 0,17 à 0,14), toujours face au hasard de même répartition. Dans un essai séparé sur le niveau 1, l'erreur sur l'écart entre deux modèles baisse de 40 %.
- Elle ne prend rien à l'entraînement et garde toutes les écoutes déjà faites.
- Elle peut s'agrandir sans rien perdre : le tirage double contient le tirage simple.

**Ce qu'elle ne fait pas** : elle ne réduit pas nettement l'erreur sur le rappel. Cette erreur est d'environ 18 points, contre 20 pour le hasard de même répartition ; si l'on suppose que les points d'écoute ne diffèrent pas entre eux, les deux sont à 17, et l'essai séparé ne montre pas de gain net non plus (19 et 19). Le premier témoin est à 22 points, mais surtout parce qu'il écoute moins le niveau 1. Le rappel dépend des chants à score bas, qui sont rares et dispersés : les trouver demande beaucoup d'écoutes, quelle que soit la méthode. L'objectif du plan v2, 60 positifs, demande plutôt l'option 2c ou 3b.

**Si le pilote montre que les chants manquent**, l'étape suivante est l'option 3b ou 2d. La 2d fait entrer trois campagnes que personne n'a écoutées, mais son rappel est le moins fiable des tirages par strates : trop haut de 8 points en moyenne, avec une erreur de 23 points contre 18 pour la 2b. Son AP est aussi trop haute de 8 points, contre 5 pour la 2b. Sa petite erreur type d'AP ne suffit donc pas à la préférer : la choisir pour couvrir ces campagnes, pas pour mieux mesurer le rappel, et y écouter alors davantage la strate basse. La 3b n'a pas ce défaut (5 points, erreur de 14). Les deux changent la répartition des points d'écoute : c'est à toi et à ton tuteur de décider.

## E. Commencer le 4 janvier

La file est prête dans `rapports/autonomie-noel/jeux/file_proposee/`. Les 181 fichiers audio ont été retrouvés sur les disques branchés, et aucun n'a déjà été écouté.

| Groupe | Strate de score | Enregistrements | Tirés | Dont pilote |
|---|---|---|---|---|
| Niveau 1 | haute (5 % des scores) | 228 | 59 (3 au plus par point d'écoute) | 9 |
| Niveau 1 | moyenne (20 % suivants) | 916 | 45 | 4 |
| Niveau 1 | basse | 3 432 | 20 | 2 |
| RNRT | haute | 363 | 32 (1 par point d'écoute) | 3 |
| RNRT | moyenne | 1 456 | 15 | 1 |
| RNRT | basse | 5 460 | 10 | 1 |

1. Copier `test_v2_pilote/` dans `detecteurs/Blanci/annotations/files_ecoute/` et l'écouter dans le poste d'annotation. Avant d'avoir tout fini, n'ouvrir ni `tirage.csv`, ni `scripts/jeux_v2/resultats/file_proposee.csv`, ni `rapports/autonomie-noel/jeux/a_ouvrir_apres_ecoute.md` : savoir où les scores sont hauts influence l'oreille. Ce dernier fichier garde ce qui a été retiré d'ici pour cette raison. En reprenant après une pause, choisir son nom : le poste va au premier extrait pas encore écouté.
2. Compter les positifs du pilote, avec `uv run --no-sync python scripts/jeux_v2/avancement.py` : lecture seule, même règle que le jugement, et rien n'est dit des positifs avant la fin du pilote. On en attend 4 environ sur 20. Avec 2 ou plus, continuer. Avec 0 ou 1, la prévision est sans doute trop optimiste : en parler avant de continuer, et regarder les options 3b et 2d. Vingt écoutes donnent un indice, pas une preuve.
3. Copier `test_v2/` et répondre pour tous ses enregistrements (161, soit 5 h 22 de son, environ 4 h au rythme de test_v1). Un enregistrement sauté fausse la mesure. La file ouvre quatre extraits de 30 secondes par enregistrement, et `avancement.py` donne les numéros qui manquent. Pour la mesure, une écoute de 2 minutes d'un bloc vaudrait autant, car le script vérifie la durée couverte par les réponses, toutes versions réunies ; mais elle doit venir d'une file tirée par plan (`source` = `plan`) : une écoute faite dans une file tirée par un autre mode du poste n'est pas comptée.

   **Faut-il tout entendre ?** Le rythme de test_v1 est de 23 secondes en moyenne par extrait de 30 secondes, avec une médiane de 6 secondes (temps entre deux réponses, 940 intervalles de moins de 5 minutes) : au moins la moitié des extraits n'ont donc pas été entendus en entier, sans doute jugés sur le spectrogramme. Choix proposé, le même pour les deux parties du test : juger à l'œil un extrait dont la bande d'A. blanci (4,5 à 5,4 kHz) est vide, et écouter au casque dès que quelque chose s'y voit, ou s'il pleut. Limite : un chant très faible peut échapper à l'œil, et cette perte n'a pas été mesurée. Pour ne prendre aucun risque, compter les 6 h entières.
4. Mettre ces enregistrements hors de l'entraînement. Depuis le 25/12/2026, le kit écarte de lui-même tous les points d'écoute de test de l'entraînement et des choix (garde du jeu de test, `kit/inputs/frozen.py`) : `kit blanci train` n'apprend plus test_v1. **Ne pas geler test_v1 ni son complément avant le jugement de l'étape 5** : une fois gelés, `kit blanci evaluate --frozen` et chaque `kit blanci retrain` liraient leurs étiquettes, sans passer par le verrou. La garde suffit à les tenir hors de l'entraînement.
5. Quand le modèle est choisi, et une seule fois, le juger. C'est le seul jugement du test : ne pas lancer aussi `juger_test.py --complement-abandonne`. Les scores viennent des modèles réappris dans le second dossier du banc (marche à suivre : `scripts/banc_blanci/PROTOCOLE.md`). Un fichier par modèle, trois au plus, tous dans le même appel (`scores.csv` : `recording_id`, `start_s` et `score`, une ligne par extrait de 30 s), et un seuil par fichier, ou « aucun » pour une moyenne de rangs :

```
uv run --no-sync python scripts/jeux_v2/mesurer.py --scores scores.csv --seuil <seuil réglé sur l'entraînement>
```

   Le script donne, à chaque niveau, par extrait et par enregistrement : l'AP, le rappel, la précision, la présence de l'espèce, et les fausses alertes en nombre et en part pondérée, avec leurs intervalles. Il s'arrête sans rien juger si la file n'est pas écoutée en entier. Une fois le jugement rendu, un second est refusé.

Pour doubler la file sans perdre une écoute : `uv run --no-sync python scripts/jeux_v2/tirer_file.py --facteur 2 --sortie <autre dossier>`. La mesure se fait alors avec le `cadre.parquet` de ce dossier (`--cadre`).

### Comment la file est tirée

- **Score** : la moyenne de trois têtes logistiques, une par encodeur, apprises sur les lots 1 et 2 seulement. Trois encodeurs, pour n'en favoriser aucun.
- **Qui peut être tiré** : les points d'écoute de test de 2026, jamais écoutés. Mataroni en mai est laissé de côté : le plan validé le 17/12 le garde pour un contrôle après le choix du modèle. La garde ne protège pas toute cette campagne : 2 839 de ses 3 549 enregistrements sont sur des points d'écoute d'entraînement. Ce contrôle ne sera pas indépendant et sera sans doute trop facile : 57 des 71 points d'écoute de Mataroni sont à l'entraînement avec leurs écoutes de janvier, et les plus proches voisines des fenêtres de mai viennent de janvier environ deux fois plus souvent qu'au hasard ([structure acoustique du corpus](structure-acoustique-corpus.md), point 2). N'y rien écouter avant ce contrôle, sinon le prochain `kit blanci train` l'apprendrait.
- **Strate haute** : le même nombre par point d'écoute. Sinon, un seul micro pourrait prendre une grande part des places.
- **Répartition** : huit répartitions par strates et un tirage au hasard ont été essayés à nombre d'écoutes égal. Les huit se valent à peu près ; celle retenue a une des plus petites erreurs sur le rappel.
- **Probabilité de chaque enregistrement** : elle réunit la chance d'être dans test_v1 et celle d'être dans le complément. Elle n'est jamais nulle. Celle de test_v1 a été recalculée avec la règle du kit ; pour la grande majorité des enregistrements déjà tirés, elle est égale à celle écrite dans la file. Les autres diffèrent parce que le contrôle qualité a changé depuis.

### L'estimateur est vérifié

Sur 500 mondes simulés avec le vrai plan de tirage, on compare ce que l'estimateur annonce à la vérité :

| Mesure du niveau 1 | Erreur moyenne | L'intervalle contient la vérité |
|---|---|---|
| Rappel, pour d'autres points d'écoute | − 0,4 point | 99 % des mondes |
| Précision, pour d'autres points d'écoute | − 0,3 point | 95 % |
| Présence de l'espèce, pour d'autres points d'écoute | − 0,1 point | 99,6 % |
| Rappel, pour ces points d'écoute-là | + 2,9 points | **89 %** |

L'intervalle à annoncer est donc celui « pour d'autres points d'écoute ». L'autre est trop étroit pour le rappel : il devrait contenir la vérité dans 95 % des mondes.

## Ce qui reste incertain

- **Le nombre de positifs prévu repose sur 32 écoutes positives de 2026**, dont 3 dans le test. La courbe annonce 6 positifs de 2026 dans test_v1, qui en a 3 : les prévisions peuvent être deux fois trop hautes. Le pilote est là pour cela.
- **RNRT** : la courbe ne connaît pas le site. Ses prévisions y sont donc moins sûres qu'ailleurs.
- **La courbe des prévisions n'a pas été refaite le 25/12.** Elle a été ajustée avec 24 enregistrements positifs dans le test et les douteux comptés négatifs. Le changement porte surtout sur 2023 ; en 2026, 3 enregistrements douteux passaient pour négatifs. Cette courbe a aidé à choisir combien d'enregistrements prendre par strate, mais elle n'entre ni dans les probabilités de tirage, ni dans la mesure : celle-ci reste juste.
- **Les points d'écoute d'entraînement ont des scores un peu flatteurs**, puisque les têtes les ont appris. Le rappel des options 3a, 3b et 4 est donc un peu trop beau. Le nombre de positifs de l'option 4, lui, est sous-estimé par la simulation (23 au lieu de 29).
- **Une nouvelle forêt n'est pas testée.** Aucun test tiré dans ce corpus ne le peut.

## Rejouer

```
uv run --no-sync python scripts/jeux_v2/noter.py --encodeur <encodeur>     # 8 à 10 minutes, disque F: branché, pour chacun des trois
uv run --no-sync python scripts/jeux_v2/strates.py
uv run --no-sync python scripts/jeux_v2/diagnostic.py
uv run --no-sync python scripts/jeux_v2/allocations.py --repetitions 400
uv run --no-sync python scripts/jeux_v2/tirer_file.py
uv run --no-sync python scripts/jeux_v2/options.py     # 300 mondes, 5 minutes, deux processus
uv run --no-sync python scripts/jeux_v2/verifier_estimateur.py --repetitions 500
uv run --no-sync python scripts/jeux_v2/couverture.py
uv run --no-sync python scripts/jeux_v2/figures.py
```

Les tableaux sont dans `scripts/jeux_v2/resultats/`. La base et les stocks sont lus sans être modifiés. Relancer `tirer_file.py` après de nouvelles écoutes des points de test change le tirage : garder le `cadre.parquet` de la file réellement écoutée.

## Références

- Horvitz et Thompson, 1952, *Journal of the American Statistical Association* 47, 663-685 : estimer à partir d'un tirage à probabilités inégales.
- Korn et Graubard, 1998, *Survey Methodology* 24, 193-201 : intervalle d'une proportion dans un sondage par blocs.
- Roberts et al., 2017, *Ecography* 40, 913-929 : écarter des blocs entiers quand les données voisines se ressemblent.
