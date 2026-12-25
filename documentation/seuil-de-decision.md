# Choisir le seuil, puis chercher ce que le modèle a manqué

Un détecteur donne une note à chaque fenêtre de quelques secondes. Le seuil est la note à partir de laquelle il signale. Ce document dit comment choisir ce seuil pour un projet, ce que ce choix promet, et comment vérifier sur une nouvelle campagne les chants que le modèle a écartés.

Dans tout le document, un enregistrement est positif si l'espèce y est entendue de façon sûre (`blanci` ou `blanci_chorus`), dans la dernière version de l'écoute et par un intervalle encore valable. Pour choisir le seuil, un enregistrement est négatif s'il a été écouté à 95 % au moins sans elle, et sans aucun doute : si l'écoute a noté une présence incertaine, une étiquette inconnue ou un son étouffé, il n'est ni positif ni négatif, et il ne sert pas à choisir le seuil. Le test d'élusion (partie 2) traite les doutes autrement : il les compte comme absents et donne aussi le résultat inverse.

## 1. Le seuil

### Pourquoi ne pas le choisir par fenêtre

Un enregistrement de 2 minutes compte environ 79 fenêtres pour BirdNET. Une petite part de fenêtres signalées à tort suffit donc à signaler l'enregistrement entier. Or la décision qui compte est celle de l'enregistrement, ou de l'extrait de 30 secondes. Le seuil se choisit à cette échelle : la note d'un enregistrement est celle de sa meilleure fenêtre, et une seule fenêtre au-dessus du seuil suffit à le signaler.

### Deux exigences possibles, selon le projet

| Projet | Ce qui coûte cher | Réglage |
|---|---|---|
| Phénologie sur des lieux de vie connus | une fausse présence, qui déforme la courbe | `max_false_positives: 5` : au plus 5 enregistrements signalés à tort pour 100 sans l'espèce |
| Prospection, où l'on réécoute tout ce qui est signalé | un site manqué | `min_recall: 0.9` : retrouver 90 % des enregistrements où l'espèce chante |

Aucune des deux exigences ne demande la prévalence, c'est-à-dire la part réelle d'enregistrements avec l'espèce, que l'on ne connaît pas sur le terrain.

Le réglage s'écrit dans le `detecteur.yaml` du projet, puis la tête se réentraîne :

```yaml
decision:
  unit: recording          # ou extract : extraits de extract_s secondes (30)
  max_false_positives: 5   # ou min_recall: 0.9, jamais les deux
```

`kit <détecteur> seuil --encoder <stock>` montre les compromis avant de choisir, sans rien écrire. Sans `unit`, rien ne change : le seuil se choisit par fenêtre, comme avant.

Par extrait, un enregistrement est découpé comme dans les files d'écoute : des extraits de 30 s, le dernier allant jusqu'à la fin. Un clip de 20 s est donc un seul extrait de 20 s, et un enregistrement de 45 s en donne deux, de 30 s et de 15 s. Un extrait sans l'espèce ne compte que s'il a été écouté à 95 % au moins de sa longueur, et si aucun doute ne le touche. Si l'une des deux unités ne peut pas se calculer, faute de négatifs écoutés en entier, la commande `seuil` le dit et montre l'autre.

### Exemple sur A. blanci

Vrais scores, tête logistique sur BirdNET 2.4 (`birdnet-bacpipe1.3.5`), par enregistrement : 109 enregistrements positifs sur 25 points d'écoute et 82 négatifs sur 16 points d'écoute. Le jeu `test_v1` est exclu. Chaque note vient d'un modèle qui n'a pas appris ce point d'écoute. Entre crochets, intervalle à 95 % par tirage avec remise des points d'écoute.

| Exigence | Seuil | Rappel | Signalés à tort pour 100 |
|---|---|---|---|
| 5 signalés à tort pour 100 | 1,22 | 0,59 [0,44 ; 0,67] | 7,3 [0 ; 15,7] |
| 10 signalés à tort pour 100 | 0,92 | 0,72 [0,57 ; 0,79] | 9,8 [0 ; 17,4] |
| 20 signalés à tort pour 100 | 0,55 | 0,78 [0,65 ; 0,85] | 22,0 [11,9 ; 28,3] |
| retrouver 90 % | −0,72 | 0,89 [0,78 ; 0,95] | 53,7 [32,4 ; 69,1] |

Lecture : tolérer 5 fausses alertes pour 100 laisse passer environ 4 enregistrements positifs sur 10 ; en retrouver 9 sur 10 fait signaler à tort la moitié des enregistrements sans l'espèce. Limite de l'exemple : ces scores datent du 25/11/2026, quand l'entraînement utilisait encore des négatifs jamais écoutés. Ils ont été retirés du calcul ci-dessus, mais les modèles les avaient appris. Ces chiffres illustrent la méthode et ne décrivent pas la tête actuelle.

### Ce que le seuil promet, et ce qu'il ne promet pas

- Il promet que l'exigence est tenue sur les enregistrements annotés qui ont servi à le choisir. Le rappel et les fausses alertes affichés sont mesurés autrement : seuil choisi sans le point d'écoute jugé.
- Il ne promet pas l'exigence exacte ailleurs. Plus haut, 5 demandés donnent 7,3 mesurés, et l'intervalle va jusqu'à 15,7.
- L'intervalle suppose des points d'écoute indépendants et semblables à ceux de l'entraînement. Il ne contient pas l'incertitude du seuil lui-même. Un micro, une saison ou un milieu nouveau peut en sortir.
- Les négatifs annotés n'ont pas été tirés au hasard : une partie a été choisie d'après les notes d'un modèle. Sur le terrain, les fausses alertes peuvent être plus rares ou plus fréquentes.
- Il ne dit pas quelle part des alertes est vraie. Avec 5 fausses alertes pour 100, 1 000 enregistrements sans l'espèce en donnent 50, même si elle n'y est jamais.
- Par extrait, 5 pour 100 ne veut pas dire 5 pour 100 enregistrements : un enregistrement de 2 minutes a quatre extraits, et jusqu'à 20 sur 100 peuvent être signalés à tort.
- « Provisoire » veut dire trop peu d'unités pour vérifier l'exigence : annoter davantage. « Aucun seuil » veut dire que rien ne sera signalé.
- Un projet peut régler des « portes » : des filtres qui écartent des fenêtres avant le modèle. Un enregistrement entièrement écarté par une porte n'est jamais signalé, mais il compte dans le rappel. Si la porte en écarte trop où l'espèce chante, le rappel demandé est hors d'atteinte : le kit le dit et ne signale rien, au lieu de tout signaler.
- Après un changement de règle, `retrain` compare deux rappels qui ne se mesurent pas à la même échelle. Lire les deux, puis décider soi-même avec `--force`.

## 2. Le test d'élusion : que cache ce que le modèle écarte ?

Écouter ce que le modèle signale mesure ses fausses alertes, jamais ses oublis. Pour les oublis, on tire au hasard des unités parmi celles qu'il écarte, et on les écoute. La démarche est courante dans le tri de documents : Webber (2013) y calcule des intervalles pour le rappel, et Oard et Webber (2013) appellent « elusion » la part de documents utiles parmi les écartés.

### Pas à pas

1. Noter la nouvelle campagne : `kit <détecteur> score --encoder <stock>`.
2. Tirer la file, avec la règle écrite avant d'écouter : `kit <détecteur> elusion-tirage --encoder <stock> --dataset <campagne> --n 150 --rappel-min 0.8`. L'autre règle possible est `--manques-max 0.1` : au plus 10 % de ce qui est écarté cache l'espèce. La commande dit tout de suite ce que cet effectif pourra garantir, en comptant les chants manqués que l'on connaît déjà si une partie de la campagne a été écoutée. Les points d'écoute réservés au test sont écartés du tirage : le bilan ne vaut donc que pour les autres points de la campagne, et RNRT, réservé en entier, ne peut pas être contrôlé ainsi.
3. Écouter toute la file dans le poste d'annotation, chaque enregistrement en entier, sans ouvrir `tirage.csv` ni `cadre.csv`. Écouter aussi tout ce que le modèle signale, ou en tirer une partie avec `--n-signales`.
4. Faire le bilan : `kit <détecteur> elusion-bilan elusion`.

Deux échelles : l'enregistrement, ou le point d'écoute-jour (`--unite jour`), c'est-à-dire un point d'écoute pendant un jour. Pour savoir où et quand l'espèce est présente, le point d'écoute-jour répond mieux à la question.

### Le calcul

Les unités écartées sont rangées en trois strates de note (les 10 % les plus hautes, les 30 % suivantes, les 60 % restantes), avec la même part tirée dans chacune, au hasard, sans remise et avec une graine fixe. Chaque unité écoutée compte pour l'inverse de sa probabilité d'être tirée (Horvitz et Thompson 1952). Les deux bornes se lisent sur le nombre total d'oublis trouvés. Une inégalité de probabilité (Hoeffding 1956) majore le risque quelle que soit la strate où les oublis se cachent : chaque borne a au plus 2,5 % de risque d'être fausse, même quand on n'a trouvé qu'un ou deux oublis. Le prix est un intervalle parfois un peu plus large que nécessaire. Si l'on tire aussi au sort les unités signalées au lieu de les écouter toutes, le rappel a deux inconnues, et chacune prend la moitié du risque : l'intervalle du rappel s'élargit nettement, donc mieux vaut écouter tout ce qui est signalé quand c'est possible. Si l'écoute ne trouve rien, il reste possible qu'on ait manqué des chants : la règle de trois (Hanley et Lippman-Hand 1983) dit 3 divisé par la part tirée. La borne de la commande est un peu plus prudente (3,7 au lieu de 3), car son intervalle à 95 % laisse 2,5 % de chaque côté.

Verdict : « accepté » si tout l'intervalle est du bon côté de la règle, « refusé » s'il est tout entier du mauvais côté, « indécis » sinon. Indécis veut dire qu'on ne sait pas, pas que le modèle est bon.

### Ce qu'un effectif peut garantir, au mieux

Borne haute de l'intervalle, quand l'écoute ne trouve aucun chant et qu'aucun chant manqué n'était connu avant le tirage (sinon, ils s'ajoutent) :

| Écartés | Écoutés | Manqués encore possibles | Positifs confirmés nécessaires pour garantir un rappel de 0,8 | pour 0,9 |
|---|---|---|---|---|
| 3 000 enregistrements | 60 | 178 | 712 | 1 602 |
| 3 000 enregistrements | 150 | 71 | 284 | 639 |
| 3 000 enregistrements | 600 | 16 | 64 | 144 |
| 300 points d'écoute-jours | 40 | 25 | 100 | 225 |
| 300 points d'écoute-jours | 60 | 16 | 64 | 144 |

C'est la limite forte de ce test : pour une espèce rare, un rappel garanti de 0,9 est souvent hors d'atteinte, même avec un modèle parfait. La règle « au plus 10 % de ce qui est écarté » reste, elle, accessible : 37 points d'écoute-jours sur 300 suffisent si l'on n'y trouve rien.

### Vérification sur des données fabriquées

Deux vérifications, sur des données de démonstration et non sur des enregistrements réels.

**Calcul exact.** Pour un nombre d'oublis donné dans chaque strate, on fait la somme des probabilités de tous les tirages possibles dont une borne manque la vérité ; rien n'est tiré au sort. On l'a fait pour 272 répartitions des oublis (de 0 à 5 par strate, puis jusqu'à 20) dans cinq cas : 300 points d'écoute-jours écartés dont 40, 60 ou 150 écoutés, 3 000 enregistrements dont 150 écoutés, 4 000 dont 400 écoutés. Dans le pire cas, chaque borne se trompe dans 2,4 % des tirages, et l'intervalle contient la vérité dans 95,5 % des tirages au moins.

**Simulation.** 5 000 enregistrements sur 100 points d'écoute, ou 340 points d'écoute-jours (34 points d'écoute, 10 jours), avec des chants groupés par point d'écoute. Chaque ligne résume 500 campagnes. Sur 500 essais, le hasard seul fait varier un pourcentage voisin de 95 d'environ 2 points.

| Situation | Écoutés | Vrais manqués (moyenne) | Écart moyen de l'estimation (± erreur type) | L'intervalle contient les vrais manqués | Vrai rappel | Rappel estimé (moyenne) | Borne basse (moyenne) |
|---|---|---|---|---|---|---|---|
| enregistrements, espèce courante, bon modèle | 150 | 96 | −4,3 ± 1,9 | 97,8 % | 0,84 | 0,85 | 0,69 |
| enregistrements, espèce courante, modèle moyen | 150 | 259 | −6,5 ± 3,5 | 97,4 % | 0,57 | 0,58 | 0,43 |
| enregistrements, espèce rare, en grappes | 150 | 43 | +0,4 ± 1,7 | 98,6 % | 0,58 | 0,65 | 0,25 |
| enregistrements, espèce très rare | 150 | 6 | +0,3 ± 0,6 | 98,6 % | 0,58 | 0,84 | 0,07 |
| enregistrements, un type de chant inconnu du modèle | 150 | 75 | −3,0 ± 2,1 | 98,6 % | 0,50 | 0,57 | 0,25 |
| points d'écoute-jours, espèce courante | 60 | 16 | +0,3 ± 0,3 | 98,0 % | 0,72 | 0,72 | 0,51 |
| points d'écoute-jours, espèce rare | 60 | 5 | −0,1 ± 0,2 | 99,4 % | 0,56 | 0,65 | 0,22 |
| points d'écoute-jours, un type de chant inconnu | 60 | 5 | +0,1 ± 0,2 | 98,8 % | 0,50 | 0,63 | 0,17 |

Avec 60 et 400 enregistrements écoutés, ou 40 points d'écoute-jours, l'intervalle contient la vérité dans 96,8 à 99,8 % des cas. Sur la première ligne, l'écart moyen dépasse deux erreurs types ; il redevient négligeable avec 400 écoutes (−0,9 ± 1,2), et la moyenne de 1 500 tirages dans une même campagne retombe sur la vérité.

La leçon est dans les deux dernières colonnes : quand l'espèce est très rare, le rappel estimé est flatteur (0,84 au lieu de 0,58), car l'écoute ne trouve souvent rien. C'est donc la borne basse qu'il faut citer, jamais l'estimation seule.

Écouter surtout les notes hautes, où se cachent la plupart des oublis, a été essayé (100 campagnes par situation) : la borne haute des manqués s'élargit, parce que les notes basses, moins écoutées, garantissent moins. Ces bornes-ci comptent en plus les oublis comme s'ils étaient tous dans la strate la plus défavorable, ce qui pénalise les parts inégales. D'où la même part partout.

### Limites

- Le résultat vaut pour cette campagne, ce modèle et ce seuil. Une nouvelle campagne demande un nouveau test.
- Regarder le bilan, écouter encore, regarder à nouveau augmente le risque d'accepter à tort. L'effectif se fixe avant.
- Faire le bilan avant de réentraîner avec ces écoutes.
- L'écoute humaine est prise pour la vérité. Un chant que l'oreille manque aussi n'est pas compté. Les présences douteuses comptent comme absentes, et le bilan donne le résultat si elles comptaient toutes comme présentes, en disant combien sont parmi les écartées et combien parmi les signalées.
- Au point d'écoute-jour, si les alertes d'un jour sont toutes démenties, ce jour compte comme sans l'espèce, bien que le reste n'ait pas été écouté. Le rappel peut en être un peu surestimé.
- Une fusion de modèles n'est pas encore prise en charge par ce test.

## Références

- Hanley et Lippman-Hand 1983, *JAMA* 249(13), 1743-1745 : la règle de trois.
- Hoeffding 1956, *Annals of Mathematical Statistics* 27(3), 713-721 : à moyenne égale, une somme de tirages oui ou non inégaux ne s'écarte pas plus que la loi binomiale, dès qu'on est à une unité au moins de la moyenne (énoncé lu chez Tang et Tang 2019, arXiv:1908.10024).
- Horvitz et Thompson 1952, *Journal of the American Statistical Association* 47(260), 663-685 : estimer un total après un tirage à probabilités inégales.
- Oard et Webber 2013, *Foundations and Trends in Information Retrieval* 7(2-3), 99-237 : définition de l'« elusion ».
- Vatutin et Mikhailov 1982, *Teoriya Veroyatnostei i ee Primeneniya* 27(4), 684-692 (en anglais : *Theory of Probability and its Applications* 27(4), 1983, 734-743) : le nombre trouvé par un tirage sans remise a la loi d'une telle somme ; c'est un cas particulier de leur résultat, d'après Greene et Wellner (arXiv:1507.08298).
- Webber 2013, *ACM Transactions on Information Systems* 31(1), 1-33 : intervalles approchés pour le rappel d'un tri de documents.

Notices vérifiées en ligne le 25/12/2026. Les textes de Hanley et Lippman-Hand, de Hoeffding et de Vatutin et Mikhailov n'ont pas été lus directement.

Rejouer : `uv run python -m tests.evaluation.simulation_elusion --ecoutes 150` (enregistrements, quelques minutes), avec `--jours --ecoutes 40,60` (points d'écoute-jours), ou `--exact` (calcul exact, sans tirage au sort).
