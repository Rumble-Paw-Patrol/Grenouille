# Banc encodeurs × têtes d'A. blanci : protocole

Écrit le 24 décembre 2026, avant tout résultat du banc. Des têtes logistiques avaient déjà été notées sur ces données et sur test_v1 en décembre : voir « Changements après les premiers résultats ». Si une règle change après les premiers résultats, le changement se note à la fin de ce fichier, avec sa date et sa raison.

## La question

Quelle combinaison d'un encodeur (le réseau qui transforme le son en vecteur) et d'une tête de classification (le petit modèle qui dit « A. blanci » ou non à partir de ce vecteur) reconnaît le mieux A. blanci dans une forêt que le modèle n'a jamais entendue ? C'est le cas d'usage du projet : poser des enregistreurs ailleurs et chercher l'espèce.

## Les données

- Développement : les files d'écoute lot1 et lot2, écoutées par Léonard. Un extrait dure 30 secondes. Un extrait est positif si la dernière version de son écoute porte un intervalle encore valable d'A. blanci sûr (`blanci` ou `blanci_chorus`).
- Effectifs au 24 décembre 2026, selon cette règle : lot1 compte 274 extraits dont 26 positifs, sur 18 points d'écoute positifs ; lot2 compte 150 extraits dont 43 positifs, sur 3 points d'écoute. En retirant 17 extraits douteux, il reste 407 extraits, dont 69 positifs sur 21 points d'écoute. Quatre extraits négatifs manquent dans au moins un stock d'embeddings : l'entraînement et la comparaison portent, pour tous, sur les 403 extraits communs aux trois encodeurs, avec les 69 positifs. Au test, la même règle s'applique : seuls les extraits présents chez les trois encodeurs sont notés.
- Un extrait qui ne porte qu'un « A. blanci ? » est douteux : il n'est ni appris ni jugé. Trois extraits de lot1, relus par un second annotateur (Benoît, file « doutes », 12 novembre 2026), sont traités comme douteux, parce que sa relecture les marque positifs tout en exprimant un doute en commentaire. Dans deux d'entre eux, Léonard avait déjà posé un A. blanci sûr, et Benoît a repris les mêmes intervalles ; le troisième est positif par Benoît seul, car la dernière écoute de Léonard y disait « non, faux ami ». La règle appliquée à la base entière, sans cette exception, donnerait donc 29 positifs dans lot1. Les 26 comptés ici sont exactement ceux des exports CSV du projet, qui marquent les écoutes de Léonard remplacées et ne contiennent pas celles de Benoît.
- Une réécoute ne remplace que ce qu'elle couvre. Si une écoute de 120 secondes n'est réécoutée que de 30 à 60 secondes, le reste de la première écoute garde ses étiquettes, encore valables. Il y a un seul cas au 24 décembre 2026, dans test_v1.
- Seules les fenêtres écoutées servent. Aucun son non écouté n'est supposé négatif.
- Le jeu test_v1 n'est lu par aucun script du banc, sauf `juger_test.py`, quand le choix est figé. Il n'est jugé qu'une fois (voir « Le jugement sur test_v1 »). Il avait déjà été lu en décembre, avant ce banc (voir la fin de ce fichier). La file de référence (31 extraits hors campagne de pose) et les écoutes « flag » (154 extraits, dont 37 touchent un lieu du test) ne servent ni à apprendre ni à juger.

## Les encodeurs

Trois encodeurs ont un stock complet : BirdNET 2.4 (fenêtres de 3 s), Perch 2.0 (5 s) et BirdNET 3.0.1 (3 s). AudioProtoPNet est hors du banc : il n'a pas de stock complet, et Léonard a demandé de ne pas lancer son encodage. Le banc ne dit donc rien de lui.

Les enregistrements dont l'embedding vient d'une ancienne piste audio (le mauvais des deux micros) sont cherchés dans chaque stock, pour être écartés. Le 24 décembre 2026, il n'y en a aucun dans ces trois stocks : le calcul de `kit blanci pistes`, refait en lecture seule, donne la même piste encodée et attendue pour tous leurs enregistrements. `donnees/<encodeur>/meta.json` garde la liste, vide.

## L'unité de comparaison

Une fenêtre de 3 s et une fenêtre de 5 s ne posent pas la même question. Les encodeurs se comparent donc sur l'extrait de 30 s : son score est le plus haut de ses fenêtres. En développement il y a un seul extrait par enregistrement, donc juger l'extrait ou l'enregistrement revient au même ; les deux ne se séparent qu'au test. L'AP par fenêtre est donnée en complément, sans servir à comparer deux encodeurs.

Une fenêtre au bord d'un chant, ou sous un doute, n'est pas apprise, mais elle est notée comme les autres : en service, le modèle la noterait aussi.

## Les plans de validation croisée

| Plan | Ce qui est écarté à chaque tour | Tours | Rôle |
|---|---|---|---|
| `foret` | une forêt : le continuum de Kaw (Kaw, Trésor, CDR, Patawa Est et Ouest), Molokoï, Mataroni | 3 | principal |
| `campagne` | une campagne de pose | 7 | secondaire |
| `point` | un paquet de points d'écoute sur cinq | 5 | tertiaire |
| `imbrique` | deux forêts : on apprend sur une seule | 3 | sert seulement à juger le choix lui-même |

Kaw, Trésor, CDR et Patawa forment un même massif : en écarter un seul en gardant les autres donnerait un score trop optimiste. RNRT appartient au même massif, mais il est au test. Écarter des blocs entiers est ce que recommandent Roberts et al. (2017, Ecography 40, 913-929) quand les données voisines se ressemblent. Ils préviennent que cela peut surestimer l'erreur dans les lieux déjà connus : notre score vaut pour une forêt nouvelle.

Le plan par campagne garde Trésor à l'entraînement quand Kaw est écarté : il est plus facile. Son AP n'est donnée que pour les campagnes d'au moins 10 extraits positifs. Le plan par point d'écoute note le continuum de Kaw et Mataroni avec cinq modèles mis bout à bout ; leurs échelles peuvent différer un peu, ce qui peut abaisser son AP. Mais ces modèles ont appris sur d'autres points de la même forêt, ce qui l'élève. Molokoï, qui n'a qu'un point d'écoute, n'est notée que par un modèle.

Tous les réglages internes (C, profondeur, régularisation, nombre d'époques) sont choisis à l'intérieur de l'entraînement de chaque tour, par validation croisée groupée par point d'écoute. Une exception : appris sur Molokoï seul (plan `imbrique`), il n'y a qu'un point d'écoute, et les groupes internes deviennent les jours. Les étiquettes du groupe noté sont masquées avant l'appel de la tête.

## Les mesures

La mesure principale est unique : la précision moyenne (AP) par extrait, calculée dans chaque forêt écartée, puis moyennée sur les trois forêts à poids égal.

- L'AP résume tout le classement sans choisir de seuil, et elle regarde les positifs, ce qui convient à une classe rare (Saito et Rehmsmeier 2015, PLoS ONE 10, e0118432).
- Avec 20 à 25 positifs par forêt, une mesure à un seul seuil change de 4 à 5 points quand un seul extrait bascule. L'AP utilise tous les positifs et varie moins brutalement.
- La moyenne à poids égal pose la question « et dans une autre forêt ? ». Mélanger les extraits des trois forêts récompenserait un modèle qui reconnaît la forêt au lieu de la grenouille.
- L'AP dépend de la part de positifs. Le niveau d'un classement au hasard est donc toujours écrit à côté. Les lots sont enrichis en A. blanci : cette AP compare des modèles entre eux, elle ne prédit pas la précision sur le terrain.

Mesures secondaires, pour décrire et non pour choisir : le rappel quand 10 % (et 5 %) des extraits négatifs de la forêt sont en fausse alerte ; la précision quand 80 % des positifs sont retrouvés ; le coût du transfert du seuil, c'est-à-dire le rappel perdu quand le seuil (précision visée de 0,5) est réglé sur les deux autres forêts au lieu de la forêt elle-même.

## L'incertitude

L'intervalle à 95 % vient de 32 000 tirages avec remise. Dans chaque forêt, on retire au sort des points d'écoute entiers, parce que les extraits d'un même point se ressemblent. Les stations de 2023 ont au moins 20 extraits par point : leurs jours sont aussi tirés au sort, sinon Molokoï, qui n'a qu'un point d'écoute, paraîtrait sans incertitude.

Limite : les trois forêts sont fixes. L'intervalle dit ce que donneraient d'autres points et d'autres jours dans ces trois forêts ; il ne dit pas ce que donnerait une quatrième forêt.

## Les comparaisons

- Première vague : toutes les têtes du registre du kit qui n'exigent pas de jetons (26), sur les trois encodeurs, soit 78 combinaisons. Chacune est comparée à une référence fixée d'avance, la tête en service : régression logistique sur BirdNET 2.4. Les écarts sont appariés (mêmes tirages des deux côtés) et corrigés par la méthode de Holm sur toute la vague (α = 0,05). Le nombre de tirages est d'environ dix fois le minimum que cette correction demande.
- Seconde vague : 132 combinaisons, fixées ici. Chacune est comparée à la même tête sans l'ajout, ou, pour plusieurs encodeurs, au meilleur de ses encodeurs seuls. C'est une autre famille pour Holm.

La seconde vague contient :

- Des régularisations de la logistique sur chaque encodeur (R13, R15, R17, R18, R21, R36, R37, R76, R79 dans la notation du kit), R42 sur la tête `gated`, et les têtes à 5 voisins.
- L'arithmétique d'embedding : on retire à chaque vecteur la moyenne de son point d'écoute ou de sa campagne (« centre »), et on divise en plus par l'écart-type (« réduit »). Ces statistiques viennent de l'échantillon équilibré de l'étude de structure acoustique, sans aucune étiquette. Le lieu noté y a sa propre moyenne : la méthode est donc transductive, elle demande d'avoir déjà enregistré dans le lieu avant de noter. C'est réaliste pour une campagne traitée après coup, mais ce n'est pas la même question que pour une tête ordinaire.
- Les encodeurs combinés : vecteurs mis bout à bout (trois paires et le trio), et moyenne des rangs des extraits. Les rangs sont pris dans la forêt notée : cette moyenne est transductive elle aussi.

Aucune tête n'est bridée. Une tête longue passe en dernier, elle n'est pas raccourcie.

## Le meilleur parmi beaucoup

Le premier d'un classement de 210 combinaisons doit une partie de son rang à la chance : son AP affichée est trop haute. Cet optimisme est mesuré de trois façons, et l'AP honnête est écrite à côté de l'AP affichée.

1. Choix croisé : on choisit la meilleure combinaison sur deux forêts, on la juge sur la troisième, et on moyenne. Petite fuite : les modèles qui notent les deux premières forêts avaient vu la troisième à l'entraînement.
2. Validation imbriquée stricte du choix, qui n'a pas cette fuite : pour la forêt f, on choisit avec des modèles appris sur une des deux autres forêts et notés sur l'autre (plan `imbrique`), puis on juge sur f (Varma et Simon 2006, BMC Bioinformatics 7, 91 ; Cawley et Talbot 2010, JMLR 11, 2079-2107). Elle est un peu pessimiste : les modèles du choix apprennent sur moins de données.
3. Tirage avec remise des prédictions : on choisit sur les extraits tirés, on juge sur les extraits laissés dehors (d'après Tsamardinos, Greasidou et Borboudakis 2018, Machine Learning 107, 1895-1922 ; leur méthode tire des lignes, la nôtre des points d'écoute, et des jours pour les trois stations de 2023). Le tableau donne aussi la part des tirages où chaque combinaison sort première.

Le chiffre à citer est celui de la validation imbriquée stricte (2). Il repose sur trois choix et trois jugements seulement : il donne un ordre de grandeur.

## La règle du choix

On ne retient pas la première du classement. On retient la plus simple parmi celles dont l'AP principale est à moins d'une erreur type de la meilleure (règle d'une erreur type, que Breiman et al. 1984 emploient pour choisir la taille d'un arbre). L'ordre de simplicité est fixé dans `analyser.py` : un encodeur plutôt que plusieurs, pas d'adaptation au lieu, pas de régularisation ajoutée, puis la famille de la tête (similarité, discriminante, linéaire, bayésienne, arbres, noyau, réseau). Trois modèles au plus sont figés dans `choix.yaml`, puis jugés une seule fois, sur test_v1 et son complément.

## Ce que 21 points d'écoute positifs permettent de départager

Les 69 extraits positifs ne valent pas 69 observations indépendantes. Ils se concentrent sur peu d'endroits : 4 points d'écoute positifs dans le continuum de Kaw (25 extraits), 1 seul à Molokoï (20 extraits), 16 à Mataroni (24 extraits). Le nombre efficace de points d'écoute (formule de Kish 1965 pour des poids inégaux, appliquée ici aux positifs par point : le carré de la somme des positifs par point, divisé par la somme de leurs carrés) est de 6,7, pas de 21.

`puissance.py` a simulé des scores fictifs sur ces extraits et ces lieux réels, sans aucun résultat de tête (60 simulations par écart, 400 tirages chacune, deux têtes qui partagent 80 % de leur variance parce qu'elles entendent le même son, AP de départ de 0,80). Résultats :

- L'AP d'une seule combinaison est connue à environ ± 0,14.
- Pour une seule comparaison entre deux têtes, l'écart d'AP doit atteindre environ 0,11 pour être détecté quatre fois sur cinq. Un écart de 0,05 n'est vu qu'une fois sur quatre.
- Avec la correction de Holm sur 78 comparaisons, il faut environ une fois et demie plus, soit 0,16 à 0,17 (calcul par la loi normale : 3,4 + 0,84 erreurs types au lieu de 1,96 + 0,84).

Le banc peut donc écarter les combinaisons nettement mauvaises et repérer un gain important. Il ne peut pas classer entre elles les dix premières si elles se tiennent en 0,10 d'AP. Dans ce cas, le compte rendu doit dire « indiscernables » et la règle ci-dessus retient la plus simple. La simulation dépend de la part de variance partagée, qui est une hypothèse : des têtes plus différentes seraient encore plus difficiles à départager. Pour faire mieux, il faut de nouveaux points d'écoute positifs, surtout dans d'autres forêts ou à Molokoï, et non davantage d'extraits aux mêmes endroits.

## Le jugement sur test_v1

Le test n'est jugé qu'une fois, sur test_v1 et son complément de 181 enregistrements réunis, quand ce complément est écouté en entier. `juger_test.py --scores-seulement` refuse de tourner sans `choix.yaml` et refuse un choix fait sur d'autres données que celles du banc ; il apprend chaque modèle sur tout le développement et écrit ses scores, sans juger et sans lire les étiquettes du test. `scripts/jeux_v2/mesurer.py` rend le jugement et refuse une seconde lecture. Chaque unité pèse l'inverse de sa probabilité de tirage (celle de la réunion des deux tirages). Les niveaux du test sont lus séparément, par extrait de 30 s et par enregistrement. Un extrait qui ne porte qu'un « A. blanci ? » n'est pas jugé. Un enregistrement qui contient un extrait douteux et aucun A. blanci sûr ne l'est pas non plus ; leur nombre est écrit. Le score d'un enregistrement est le plus haut de toutes ses fenêtres écoutées, extraits douteux compris. À chaque niveau, le nombre de fausses alertes et leur part pondérée parmi les unités sans l'espèce sont donnés, avec un intervalle par point d'écoute. RNRT n'a aucun positif dans test_v1 : tant que le complément n'en trouve pas, ce niveau ne mesure que les fausses alertes. Une moyenne de rangs n'a pas de seuil : pour elle, seule l'AP est donnée, et rien à un niveau sans positif ; c'est à savoir avant de la retenir. test_v1 n'a que 5 points d'écoute positifs ; même complété, le test aura des intervalles larges et ne départagera pas des modèles proches. Si l'écoute du complément est abandonnée, `juger_test.py --complement-abandonne` rend ces mêmes lectures sur test_v1 seul, et `mesurer.py` n'est pas lancé.

Le seuil d'un modèle est réglé sur des extraits de 30 s. Sur 2 minutes, la meilleure fenêtre a un score plus haut, donc le même seuil y donne plus d'alertes. La lecture par extrait est celle où le seuil a son sens ; le dire à côté du rappel, de la précision et des fausses alertes par enregistrement. L'AP, elle, ne dépend d'aucun seuil.

Les deux scripts suivent la même règle de vérité. Une unité est positive si un intervalle encore valable d'A. blanci sûr la touche, quelle que soit la version de l'écoute qui le porte. Un A. blanci sûr que seul un second annotateur affirme, là où Léonard a écouté aussi, reste douteux tant que Léonard ne l'a pas réannoté : après une écoute à deux, enregistrer la réponse sous le nom de Léonard.

Les deux scripts cherchent et écrivent le même verrou, à un endroit fixe, suivi par git : `scripts/jeux_v2/resultats/jugement_test_v1.json`, quels que soient `--sortie`, `--cadre` ou `--sans-complement`. Il est écrit avant la première mesure. Une file incomplète ou un score manquant arrêtent `mesurer.py` avant le verrou, donc sans user la lecture. Il ne contient aucune mesure : elles sont dans `rapports/autonomie-noel/banc/resultats_test_v1.json`, qui reste sur le poste. Committer et pousser le verrou aussitôt après le jugement : un autre poste ne le connaît qu'après un pull.

### Marche à suivre

0. Finir le banc, l'analyser, figer le choix. L'écoute du complément et les réécoutes peuvent commencer avant : elles n'écrivent que dans la base, que le banc ne relit pas. Mais `extraire.py` n'est relancé qu'une fois le choix figé et toutes ces écoutes finies, et toujours dans un autre dossier que celui du banc.
1. `uv run --no-sync python scripts/banc_blanci/extraire.py --encodeur <encodeur> --sortie <second dossier>`, pour chacun des trois encodeurs, même si un seul est retenu : la liste des extraits communs se calcule sur les trois.
2. `uv run --no-sync python scripts/banc_blanci/banc.py --sortie <second dossier> --plans foret --encodeurs <encodeurs retenus> --tetes <têtes retenues>`, qui écrit `fige.json` et les résultats exigés. Pour une moyenne de rangs, nommer aussi chacun de ses encodeurs dans `--encodeurs`. Y ajouter les quelques premières combinaisons du classement permet de vérifier que le choix tient.
3. Écrire dans ce dossier un nouveau `choix.yaml`, avec les mêmes modèles et les nouvelles empreintes (`meta.json`, champ `dev.empreinte`).
4. Si le complément est écouté en entier (cas prévu) : `uv run --no-sync python scripts/banc_blanci/juger_test.py --choix <second dossier>/choix.yaml --sortie <second dossier> --scores-seulement`. Les scores vont dans `<second dossier>/scores_du_test/`, un fichier par modèle. La commande de `mesurer.py`, avec le seuil de chaque modèle, est affichée et écrite dans `commande.txt`. La lancer une seule fois : c'est le jugement. Tous les modèles sont dans ce même appel.
5. Si le complément est abandonné : `uv run --no-sync python scripts/banc_blanci/juger_test.py --choix <second dossier>/choix.yaml --sortie <second dossier> --complement-abandonne`, une seule fois, et jamais `mesurer.py`. Le script ne peut pas vérifier que l'écoute est abandonnée : cette option le déclare. Sans elle ni `--scores-seulement`, il s'arrête sans rien lire, pour qu'un oubli à l'étape 4 n'use pas la lecture.

## Ce qui est figé pendant le calcul

Le premier lancement écrit `fige.json` : les réglages que lisent les têtes, l'empreinte du code qui calcule un score et les versions des bibliothèques. Si l'un d'eux change ensuite, `banc.py` et `juger_test.py` refusent de continuer et disent ce qui a changé, pour que deux configurations ne se mélangent jamais dans un même résultat. Les moyennes et écarts-types par lieu entrent, eux, dans le nom du dossier des résultats qui les utilisent.

## Changements après les premiers résultats

**25 décembre 2026, les lectures de décembre.** test_v1 avait déjà été lu avant ce banc. Du 3 au 7 décembre 2026, une tête logistique sur chacun des trois encodeurs, apprise sur les extraits de lot1 et lot2, a été jugée dessus : AP par extrait de 30 s de 0,71 pour Blancibird V0.1 et 0,70 pour V0.2 (BirdNET 2.4), 0,77 pour Blanciperch V0 (Perch 2.0) et 0,85 pour Blancibird V3 (BirdNET 3.0.1), sur 938 extraits dont 57 chantés (`documentation/modeles/comparaison.md`). Le 11 décembre, l'étude du stockage INT8 y a jugé une tête logistique sur Perch 2.0 et une sur BirdNET 3.0.1, apprises sur toutes les fenêtres étiquetées hors des enregistrements de test_v1 : AP par fenêtre de 0,740 et 0,743, par enregistrement de 0,651 et 0,733 (`documentation/stockage-embeddings-int8.md`). Le 24 décembre, l'étude de structure acoustique (point 5) a calculé l'AP d'une tête logistique sur les trois encodeurs avec lot1, lot2 et test_v1 réunis, et l'étude des jeux a noté test_v1 avec la moyenne de trois têtes logistiques ; le 25 décembre, cette même AP a été recalculée après correction de la vérité (mêmes scores). Ces chiffres ne servent pas au choix, qui suit la seule règle écrite ici. Le compte rendu du test le dira.

**25 décembre 2026, le jugement du test.** Le banc tourne ; aucun de ses scores n'a été ouvert pour faire ce changement. Avant, ce protocole faisait juger test_v1 par `juger_test.py`, et `documentation/jeux-entrainement-test-v2.md` faisait juger test_v1 et son complément par `mesurer.py` : suivre les deux textes aurait lu test_v1 deux fois. Un seul jugement reste, rendu par `mesurer.py` après l'écoute du complément. Deux raisons : lui seul pondère bien les deux tirages réunis ; et le niveau 1 et RNRT n'ont ensemble que 3 enregistrements positifs sur 2 points d'écoute dans test_v1 (intervalle encore valable, A. blanci sûr), donc juger avant le complément userait le test sans presque rien mesurer. `mesurer.py` rend maintenant aussi la lecture par extrait et les fausses alertes, promises ici. Deux mesures que seul `juger_test.py` donnait, et que ce protocole ne promettait pas pour le test, sont abandonnées dans ce jugement : les mesures sans poids et le rappel à 10 % de fausses alertes. Le verrou, qui était dans le dossier `--sortie`, est à un endroit fixe : un second dossier de données aurait permis une seconde lecture.

**24 décembre 2026, avant le lancement du banc.** Une précision a été ajoutée le 24 décembre au soir, avant tout résultat lu : les trois encodeurs apprennent sur les mêmes 403 extraits, et pas seulement leur comparaison. Un essai de durée dans un dossier temporaire avait montré que les moyennes de rangs échouaient sans cela ; seules les durées et les messages d'erreur de cet essai ont été regardés, aucun score.

Trois autres précisions ont été ajoutées le même soir, après une relecture du code et toujours avant le lancement du banc :

- La seconde vague passe de 135 à 132 combinaisons, et le total de 213 à 210. Le kit refuse R13 sur la SVM linéaire (les poids par point d'écoute n'existent que pour les têtes logistiques) : cette variante est retirée. Il n'accepte pas non plus de valeur chiffrée pour R37 dans le nom d'une tête : « R37=1 » devient « R37=glmm », où la force du biais par point d'écoute est estimée dans l'entraînement de chaque tour, parmi 0,1, 0,3, 1, 3 et 10.
- Au test, la règle du doute s'applique aussi à l'enregistrement. Elle ne s'appliquait qu'à l'extrait, et quatre enregistrements qui portent un « A. blanci ? » auraient été comptés négatifs.
- La raison donnée pour les trois extraits de lot1 relus par Benoît était inexacte pour deux d'entre eux ; elle est corrigée. Les effectifs ne changent pas.

Une dernière correction du test, le même soir, avant le lancement du banc et sans qu'aucun score ait été lu : un enregistrement de Molokoï (niveau 3), écouté de 0 à 120 secondes puis réécouté seulement de 30 à 60 secondes avec un « A. blanci ? », était classé douteux, alors que des A. blanci sûrs restent valables dans le reste de la première écoute. Il redevient positif. Le test compte maintenant 984 extraits communs aux trois encodeurs, dont 64 positifs et 33 douteux, et 246 enregistrements, dont 25 positifs et 10 douteux (dernière version de chaque écoute, intervalle encore valable, A. blanci sûr). Le développement ne change pas.
