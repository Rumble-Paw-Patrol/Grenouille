# Chercher un son nouveau avec cinq à trente exemples

Cette page s'adresse à un naturaliste qui veut chercher une autre espèce ou un autre bruit, et qui n'en a que quelques exemples. Elle donne une décision par étape. Le programme propose des extraits, et c'est votre oreille qui décide. Les commandes se tapent dans le dossier du dépôt. Elles ont toutes été essayées sur un projet inventé, nommé ici `sifflet` : remplacez ce nom par le vôtre.

**En bref.** Prenez vos exemples dans plusieurs collectes indépendantes, même s'ils sont peu nombreux : cela protège surtout contre une collecte qui ressemble mal à vos sons. Écoutez 50 extraits proposés et 30 extraits tirés au hasard. Recommencez une fois avec ce que vous avez trouvé. Les 50 servent à trouver, les 30 servent à estimer. Quand Perch a déjà une classe pour le son et que le but est d'entraîner un modèle, une [simulation](../scripts/ecoute_guidee/RAPPORT.md) conseille plutôt 50 et 50.

## 1. Réunir les exemples : variez les collectes plutôt que d'en ajouter

Visez deux exemples de chacune de trois collectes indépendantes, plutôt que six de la même. Une collecte indépendante, c'est une autre étude : d'autres auteurs, une autre région, un autre matériel (par exemple une sonothèque, un collègue et vos propres enregistrements). Si vous n'avez qu'une collecte, commencez quand même avec elle. Coupez chaque exemple autour du son : tout le fichier sera tenu pour un exemple. N'en gardez aucun dont vous doutez.

Dans nos essais (méthode plus bas), passer de 1 à 5 exemples fait monter le nombre de sons trouvés en 50 écoutes de 16 à 18. Passer de 5 à 30 n'ajoute presque rien (19). Prendre six exemples dans trois études publiées au lieu d'une le fait monter de 18 à 23, et les recherches presque ratées (deux sons ou moins) tombent de 12 % à 1 %. L'essentiel de ce gain est une assurance : il vient de deux jeux sur neuf, dont les exemples marchent mal ailleurs. Sans eux, une seule étude trouve déjà 23 sons, et en mélanger deux ou trois en ajoute encore environ 1,5. On ne sait pas d'avance quelle collecte est mauvaise.

**Changer seulement de point d'écoute dans une même collecte ne suffit pas.** Nous l'avons mesuré à part : six exemples pris à trois points d'écoute au lieu d'un seul, dans la même étude, n'ajoutent que 0,5 son en 50 écoutes (intervalle à 95 % : de −0,01 à 1,1, trois publications) : aucun gain n'est démontré. Cela ne remplace donc pas une autre collecte.

## 2. Créer le projet et y ranger les sons

```
uv run kit sifflet nouveau --espece "Sifflet" --code sifflet
```

La commande crée un dossier `Sifflet` dans `detecteurs/`. Mettez-y :

- vos enregistrements dans `audio/campagne/<site>/<enregistreur>/` ;
- vos exemples dans `audio/exemples/`, en WAV ou en FLAC (pour des MP3 ou des M4A : `uv run kit sifflet convertir <dossier reçu> <dossier audio/exemples du projet>`) ;
- un tableau `annotations_recues/exemples.csv` de deux colonnes, `fichier,label`, avec une ligne par exemple : `exemple_1.wav,sifflet`.

**Dites où sont les poids de Perch**, c'est-à-dire le fichier du modèle (environ 413 Mo). À faire une fois par ordinateur : copiez `config/machine.example.yaml` en `config/machine.yaml`, et écrivez à la ligne `weights` le chemin complet du dossier des poids, qui servira à tous les projets. Si `config/machine.yaml` existe déjà, ne le recopiez pas : vérifiez seulement cette ligne. Sans ce réglage, le kit range les poids dans le dossier du nouveau projet, et les télécharge donc une nouvelle fois. Vérifiez avec :

```
uv run kit sifflet poids --encoder perch_v2
```

La commande affiche le dossier des poids, puis « prêt ». Si le modèle n'y est pas encore, elle le télécharge : il faut alors un réseau.

Puis lancez l'inventaire, qui lit aussi le tableau, et le calcul des embeddings (la description chiffrée de chaque fenêtre de 5 secondes par le modèle Perch) :

```
uv run kit sifflet pipeline inventaire
uv run kit sifflet embed --encoder perch_v2
```

Le second calcul est le plus long : 5 fenêtres par seconde environ sur un ordinateur portable déjà occupé. Il reprend où il s'était arrêté.

## 3. Regarder si Perch connaît déjà ce son

Perch reconnaît environ quinze mille classes. Cherchez le nom latin, ou le nom anglais du bruit, dans la liste `bacpipe/perch_v2/labels.txt` du dossier des poids, celui que la commande `poids` de l'étape 2 affiche.

- **Le nom n'y est pas** : passez à l'étape 4.
- **Le nom y est** : faites les deux files, celle de Perch et celle de vos exemples. Écrivez la classe dans `cibles.yaml`, sous votre cible (modèle : `detecteurs/Kwata/cibles.yaml`, bloc `modeles_fondation`), puis lancez :

```
uv run python scripts/lancer.py sifflet perch_v2 logit
uv run python scripts/nouvelle_cible/chercher.py sifflet --nom perch1 --methode perch --hasard 0 --sans-jeu exemples
```

La file `perch1` n'a pas d'extraits au hasard (`--hasard 0`) : ceux de la file `tour1`, à l'étape 4, suffisent pour estimer, et un second tirage identique vous ferait écouter deux fois la même chose. Vous pouvez créer les deux files avant d'écouter : un enregistrement déjà proposé dans l'une n'est pas reproposé dans l'autre.

Perch trouve en moyenne 27 sons sur 50, contre 18 avec dix exemples. Mais l'écart change beaucoup d'un jeu à l'autre (intervalle à 95 % : de 2 de moins à 18 de plus, huit publications). Sur la pluie d'Alaska, Perch en trouve 8 et les exemples 17. Un score de Perch n'est jamais une présence : il faut écouter.

## 4. Écouter une première file

```
uv run python scripts/nouvelle_cible/chercher.py sifflet --nom tour1 --sans-jeu exemples
uv run kit sifflet annotate
```

La file `tour1` contient 50 extraits qui ressemblent à la moyenne de vos exemples, et 30 tirés au hasard dans tout le corpus. Ils sont mélangés, et le poste d'écoute ne dit pas lesquels sont lesquels, pour ne pas influencer votre réponse. Un même point d'écoute ne remplit pas plus de 15 des 50 places tant que d'autres points peuvent les prendre, et le programme varie aussi les jours et les heures.

Répondez « incertain » quand vous doutez. Écoutez la file jusqu'au bout : l'estimation de l'étape 6 en dépend. Si vous avez aussi la file `perch1`, écoutez les deux jusqu'au bout : un enregistrement tiré au hasard qui était déjà dans `perch1` n'est pas répété, et sa réponse compte dans les deux. **N'effacez une file qu'avant d'en créer une autre.** Une file abandonnée garde ses extraits : ils ne sont plus proposés ailleurs tant que son dossier existe. Mais si vous effacez `perch1` après avoir créé `tour1`, les extraits au hasard qu'elle contenait ne sont plus dans aucune file, et ce sont souvent ceux où le son est le plus probable. Dans ce cas, le programme ne donne pas de fréquence à l'étape 6 et indique comment écouter les extraits manquants.

## 5. Recommencer une fois, avec vos réponses

```
uv run python scripts/nouvelle_cible/chercher.py sifflet --nom tour2 --methode logistique --hasard 0 --graine 1
```

Au second tour, le programme apprend de vos réponses, y compris des extraits où le son n'était pas. Dans nos essais, cette façon trouve 20 sons de plus en 50 écoutes, contre 7 si l'on continue simplement la première file.

**Si le premier tour n'a presque rien trouvé**, changez d'abord d'exemples : prenez-les dans une autre collecte, si possible vos propres enregistrements. Dans le même corpus, cinq exemples ont donné de 0 à 33 sons selon l'étude d'où ils venaient.

## 6. Lire le résultat

```
uv run python scripts/nouvelle_cible/chercher.py sifflet bilan --nom tour1
```

- **La recherche** dit combien de sons vous avez trouvés. Ce n'est pas une fréquence, car ces extraits ont été choisis.
- **Le hasard** donne une fréquence, avec son intervalle exact à 95 % (Clopper et Pearson). Par exemple, 5 sur 20 veut dire 25 %, et la vraie valeur est sans doute entre 9 et 49 %. La fréquence compte les enregistrements où vous avez entendu le son en écoutant l'extrait proposé : si le son est ailleurs dans l'enregistrement, elle est trop basse.
- **Si des extraits du tirage au hasard sont dans une autre file et pas encore écoutés**, le programme ne donne pas de fréquence : elle serait trop basse. Il dit ce qui reste à écouter.
- **Zéro sur 30 au hasard ne prouve pas l'absence** : le son peut encore être dans un peu plus d'un enregistrement sur dix (11,6 %, Clopper et Pearson, à 95 %).

## 7. Décider de la suite

| Enregistrements où le son est certain | Ce que vous pouvez faire |
|---|---|
| Moins de 5 | Chercher d'autres exemples. Ne rien conclure. |
| De 5 à 30 | Refaire un tour, en visant de nouveaux points d'écoute. Un modèle entraîné à ce stade (`uv run kit sifflet train --encoder perch_v2-bacpipe1.3.5`) aide à trier, mais le kit déclare son seuil provisoire. |
| 30 et plus, sur 5 points d'écoute au moins | Entraîner un modèle et le juger sur des points d'écoute qu'il n'a pas vus. |

**Si Perch a déjà une classe pour le son** (étape 3), un modèle doit faire mieux qu'elle pour servir. Pour les tirs, il a fallu 50 sons confirmés et 200 sons sans tir, sur des jeux publics ([étude](../scripts/tete_partant_de_perch/RAPPORT.md)) ; ce gain moyen vient surtout du jeu du Belize, où Perch classe mal. Avant cela, gardez la liste de Perch.

Ces paliers sont des repères, pas des lois. Sur un oiseau du Vietnam, 31 bons exemples et 390 extraits sans l'oiseau ont donné un modèle utile, alors que 5 à 30 exemples avec autant d'extraits sans l'oiseau n'ont pas suffi ([Nguyen Chi et al. 2025](https://doi.org/10.1098/rstb.2024.0056)).

## D'où viennent ces chiffres

Nous avons rejoué l'histoire sur des sons publics dont la réponse est connue : quatre jeux de coups de feu et cinq de pluie, soit huit publications. Les exemples viennent toujours d'une autre publication que les sons cherchés. Le son cherché est dans 5 % des fichiers, donc 50 écoutes au hasard en trouvent 2 ou 3. Chaque essai est répété 100 fois avec d'autres exemples, et les chiffres de cette page sont des moyennes des huit publications (six pour le second tour).

| Sons trouvés en 50 écoutes | Hasard | 1 exemple | 5 exemples | 10 exemples | 30 exemples | Perch sans exemple | Sons à trouver |
|---|---|---|---|---|---|---|---|
| Tirs, Albufera (Espagne) | 2 | 4 | 5 (3 à 7) | 5 | 5 | 5 | 9 |
| Tirs, Belize | 2 | 14 | 19 (0 à 36) | 19 | 19 | 46 | 393 |
| Tirs, savane | 2 | 20 | 27 (1 à 49) | 28 | 29 | 50 | 111 |
| Tirs, Vietnam | 3 | 17 | 19 (8 à 28) | 20 | 20 | 32 | 32 |
| Pluie, BeAmbient | 2 | 23 | 25 (0 à 39) | 25 | 25 | 37 | 41 |
| Pluie, EDANSA (Alaska) | 2 | 15 | 17 (13 à 21) | 17 | 17 | 8 | 35 |
| Pluie, ESC-50 | 3 | 9 | 9 (2 à 14) | 9 | 9 | 10 | 17 |
| Pluie, hardRain Brésil | 3 | 24 | 26 (24 à 26) | 26 | 26 | 26 | 26 |
| Pluie, hardRain Java | 2 | 21 | 23 (14 à 26) | 23 | 23 | 26 | 26 |

Entre parenthèses : ce que donnent huit tirages d'exemples sur dix. Cette étendue dit combien le résultat dépend des exemples. Elle ne dit pas ce qui arrivera sur un son nouveau.

Pour les singes-araignées, il n'y a que deux petits jeux, où le son est fréquent. Parmi les 10 premiers extraits, cinq exemples trouvent 9 sons (hasard : 5) dans l'un, mais 3 (hasard : 3) dans l'autre, celui des zoos. Perch en trouve 10 et 8, mais il a appris sur ces sources.

## Ce que nous ne pouvons pas promettre

- **Aucun de ces sons ne vient de Guyane, et aucun n'est une grenouille.** Un cri court, faible ou noyé dans un chœur peut se comporter tout autrement.
- **Un son plus rare se trouve moins bien.** Quand il n'est que dans 1 % des fichiers, cinq exemples en trouvent 5 (Belize) et 9 (savane) sur 50, contre moins de 1 au hasard. Une espèce rare peut l'être encore bien davantage.
- **Ne rien trouver ne prouve rien**, ni avec les 50, ni avec les 30.
- La limite par point d'écoute dans la file et les deux essais sur la provenance des exemples (trois études, trois points d'écoute) ont été ajoutés après les premiers résultats. La limite a été choisie sur les sons qui la jugent : sa perte annoncée est un peu optimiste. La variété des jours et des heures n'a pas été mesurée.
- Le projet `sifflet` a servi à vérifier que les commandes marchent, pas à mesurer la méthode.

Protocole, écrit avant les calculs, et changements datés : [scripts/nouvelle_cible/PROTOCOLE.md](../scripts/nouvelle_cible/PROTOCOLE.md). Tous les chiffres : [scripts/nouvelle_cible/resultats/decisions.md](../scripts/nouvelle_cible/resultats/decisions.md).
