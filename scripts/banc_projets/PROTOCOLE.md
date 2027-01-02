# Banc encodeurs × têtes de Gunshot, Rain et Kwata : protocole

Écrit le 1er janvier 2027, avant tout résultat de ce banc. Ce qui était déjà connu ce jour-là est dit plus bas (« Ce qui était déjà connu »). Si une règle change après les premiers résultats, le changement se note à la fin de ce fichier, avec sa date et sa raison.

## La question

Pour chacun des trois projets, quelle combinaison d'un encodeur (le réseau qui transforme le son en vecteur) et d'une tête (le petit modèle qui dit « cible » ou non à partir de ce vecteur) reconnaît le mieux la cible dans un jeu et un lieu jamais entendus ? La cible est le coup de feu (Gunshot), la pluie (Rain) ou un singe-araignée du genre *Ateles* (Kwata). Une seconde question passe avant les autres : une tête apprise sur ces jeux fait-elle mieux que Perch 2.0 employé tel quel, sans rien apprendre ?

Le banc reprend la méthode de celui d'A. blanci (`scripts/banc_blanci/PROTOCOLE.md`). Ce qui change vient des données : ici, des jeux publics étiquetés par d'autres, et aucun enregistrement de nos sites.

## Les données

L'unité est le **fichier**. Son auteur l'a étiqueté en entier : il est positif ou négatif d'un bout à l'autre. Personne du projet n'a réécouté ces fichiers pour ce banc, et aucune étiquette n'est ajoutée. Les fichiers douteux (`…_uncertain`) sont écartés, ainsi que les négatifs écoutés à moins de 95 %. Seuls les fichiers présents dans les trois stocks d'embeddings et dans les logits de Perch servent ; au 1er janvier 2027, il n'en manque aucun.

Un jeu est **noté** s'il a au moins 10 fichiers positifs et 10 négatifs. Les autres servent seulement à apprendre. Deux jeux d'une même publication forment une seule **publication** : ils sortent ensemble de l'apprentissage.

| Projet | Jeu | Publication | Fichiers | Positifs | Points d'écoute (avec positifs) | Noté | Bande réelle médiane, négatifs / positifs |
|---|---|---|---|---|---|---|---|
| Gunshot | albufera | albufera | 226 | 55 | 1 (1) | oui | 9,3 / 9,7 kHz |
| Gunshot | belize | belize | 8 216 | 746 | 474 (94) | oui | 4,0 / 4,0 kHz |
| Gunshot | savane | savane | 2 316 | 200 | 18 (12) | oui | 7,5 / 7,7 kHz |
| Gunshot | vietnam | vietnam | 694 | 87 | 59 (59) | oui, marqué | 6,3 / 7,5 kHz |
| Rain | beambient | CoarseSoundNet | 1 196 | 408 | 21 (7) | oui | 21,8 / 13,8 kHz |
| Rain | htsforest | CoarseSoundNet | 951 | 0 | 5 (0) | non | 23,7 kHz |
| Rain | edansa | edansa | 1 368 | 705 | 61 (40) | oui | 22,5 / 22,1 kHz |
| Rain | esc50 | esc50 | 360 | 40 | 5 (5) | oui | 17,3 / 15,4 kHz |
| Rain | hardrain-bresil | hardRain | 1 921 | 1 421 | 14 (13) | oui | 8,0 / 13,0 kHz |
| Rain | hardrain-java | hardRain | 2 000 | 1 500 | 10 (10) | oui | 21,4 / 14,1 kHz |
| Rain | xavier2024 | xavier2024 | 3 | 2 | 1 (1) | non | 19,7 / 23,4 kHz |
| Kwata | inaturalist | iNaturalist | 55 | 21 | 32 (18) | oui | 15,6 / 15,0 kHz |
| Kwata | tierstimmenarchiv | Tierstimmenarchiv | 72 | 22 | 48 (12) | oui | 12,6 / 12,2 kHz |
| Kwata | observation-org | observation.org | 3 | 0 | 2 (0) | non | 18,0 kHz |
| Kwata | sauim | sauim | 10 | 0 | 1 (0) | non | 13,2 kHz |

Un « point d'écoute » est ici ce que le jeu permet de reconstituer : un jour au Belize, une arme à une distance ou un enregistrement d'orage en Savane, un auteur sur iNaturalist, une bande d'archive au Tierstimmenarchiv, un pli officiel pour ESC-50. La bande réelle est la fréquence sous laquelle tiennent 99 % de l'énergie, après préaccentuation, mesurée sur 60 fichiers au plus par jeu et par classe, 60 secondes au plus par fichier (`extraire_projets.py --bandes`).

## Les pièges de ces jeux, et ce que fait le banc

- **Copies d'un même son.** La préparation des jeux a déjà retiré les copies exactes, à l'octet et à l'échantillon près. Le banc cherche en plus les quasi-copies : deux fichiers de points d'écoute différents dont deux fenêtres ont un cosinus d'au moins 0,95 dans l'espace de Perch. Il y en a 318 paires dans Gunshot, 3 059 dans Rain et 1 dans Kwata, toutes à l'intérieur d'une même publication ; aucune ne relie deux publications. Si l'un des deux fichiers est noté, l'autre sort de l'apprentissage. Limite : le seuil de 0,95 est un choix prudent, pas un étalonnage ; un son recoupé ou très compressé peut passer.
- **Durée différente selon la classe.** Dans vietnam, tous les bruits durent 3,0 s et tous les tirs davantage : la durée seule sépare les classes (AUC de 1). Ce jeu est donc **marqué** : il compte dans la mesure principale, et une colonne donne la même mesure sans lui. Tout jeu où la durée ou la fréquence d'échantillonnage atteint une AUC de 0,9 est marqué de la même façon ; vietnam est le seul. Il reste une limite : vietnam sert aussi à apprendre, et Perch complète ses bruits de 3 s par 2 s de silence ; une tête peut y apprendre « silence à la fin = pas de tir ». Les clips de Savane (2 s) sont complétés aussi, mais dans les deux classes. Lever cette limite demande de recouper vietnam à 3 s et de le réencoder.
- **Fichiers longs.** Le score d'un fichier est le plus haut de ses fenêtres, et un fichier long a plus de chances d'en avoir une haute. Le niveau du hasard est donc calculé avec le vrai nombre de fenêtres de chaque fichier (200 tirages), pas supposé égal à la part de positifs. Une mesure secondaire remplace le maximum par la moyenne des fenêtres, qui n'avantage pas les fichiers longs.
- **Bande de fréquences propre à chaque jeu.** Belize s'arrête à 4 kHz. Les scores d'un jeu ne sont jamais classés avec ceux d'un autre : reconnaître le jeu ne rapporte rien. À l'intérieur d'un jeu, la bande diffère parfois entre les classes (AUC de 0,92 dans hardrain-java, 0,89 dans beambient, 0,88 dans vietnam). Pour la pluie, c'est en partie le son cherché lui-même ; les données ne disent pas quelle part vient du matériel. Ces jeux ne sont pas marqués pour cela, mais un très bon score y prouve peu de chose.
- **Poids des jeux.** Belize fait 72 % des fichiers de Gunshot. À l'apprentissage, chaque jeu donne au plus 1 000 fenêtres par classe : une fenêtre de chaque fichier d'abord, en passant d'un point d'écoute à l'autre, puis une deuxième, etc. Le tirage est fixe et le même pour toutes les têtes. Ce plafond a deux raisons : qu'aucun jeu ni aucun long fichier ne domine, et que les têtes les plus lentes restent calculables sans les brider. Il laisse de côté des négatifs du Belize ; la seconde vague mesure ce qu'il coûte en apprenant sur tout. À la mesure, chaque publication pèse autant.
- **Étiquettes faibles.** Un long fichier d'iNaturalist ou de zoo contient des silences étiquetés « kwata ». Une fenêtre tirée peut ne pas contenir le cri. Cela gêne toutes les têtes, et davantage celles qui suivent un seul exemple (plus proche voisin).
- **Perch a déjà entendu certains jeux.** Il a appris sur iNaturalist, le Tierstimmenarchiv et Freesound, d'où viennent esc50 et les deux jeux notés de Kwata. Ses scores y sont optimistes, avec ou sans tête. Nous n'avons pas vérifié ce que les deux BirdNET ont entendu : l'écart entre encodeurs sur ces jeux ne s'interprète pas.

## Les concurrents

- **Sans entraînement** : les sorties de Perch 2.0 pour la cible, telles qu'écrites dans `cibles.yaml`. Gunshot : la classe « Gunshot_and_gunfire », et le plus haut de cette classe et de « Explosion ». Rain : « Rain », et la différence entre « Rain » et « Stream ». Kwata : *Ateles paniscus*, et la plus haute des six espèces d'*Ateles*. Les sorties des deux BirdNET ne sont pas calculées sur ces jeux : elles ne sont pas comparées.
- **Première vague** : les 26 têtes du registre du kit qui n'exigent pas de jetons, sur BirdNET 2.4, Perch 2.0 et BirdNET 3.0.1, soit 78 combinaisons. Aucune tête n'est bridée : une tête longue passe en dernier.
- **Seconde vague** : 114 combinaisons pour Gunshot et Rain, 105 pour Kwata, fixées ici. Neuf variantes par encodeur (R13, R17, R18, R21, R36 et R79 sur la logistique, R42 sur la tête `gated`, et les têtes à 5 voisins) ; la moyenne du jeu retirée à chaque vecteur, ou la moyenne et l'écart-type, sur cinq têtes ; l'apprentissage sans plafond, sur quatre têtes rapides ; les réglages internes choisis en écartant des publications entières au lieu de points d'écoute, sur trois têtes ; les encodeurs mis bout à bout (20) ; la moyenne des rangs de plusieurs encodeurs (16). Kwata n'a pas les neuf combinaisons aux réglages choisis par publication : quand un jeu est écarté, une seule publication a encore des positifs, il n'y a donc plus rien à écarter à l'intérieur, et les scores seraient exactement ceux de la tête sans l'ajout.

Retirer la moyenne du jeu et moyenner des rangs demandent d'avoir déjà tous les enregistrements du lieu noté, sans leurs étiquettes : c'est réaliste pour une campagne traitée après coup, pas pour une alerte en direct.

## Les plans de validation

| Plan | Ce qui est écarté à chaque tour | Tours (Gunshot, Rain, Kwata) | Rôle |
|---|---|---|---|
| `jeu` | une publication entière | 4, 4, 2 | principal |
| `point` | un paquet de points d'écoute sur cinq | 5, 5, 5 | secondaire |
| `imbrique` | deux publications | 6, 6, aucun | sert seulement à juger le choix lui-même |

Le plan `point` garde à l'apprentissage d'autres points du même jeu : même équipe, mêmes micros, même façon d'étiqueter. Cela tend à monter son AP. L'écart entre les deux plans ne mesure pourtant pas cet optimisme, pour trois raisons. Albufera n'a qu'un point : quand il est noté, rien de ce jeu n'a été appris, comme dans le plan `jeu`. Dans chacun des deux jeux de hardRain, tous les négatifs sont rangés sous un seul point : le modèle qui les note n'a appris que des pluies de ce jeu. Enfin, l'AP d'un jeu classe ensemble les scores de cinq modèles qui n'ont pas la même échelle, ce qui peut la baisser. L'AP du plan `point` se lit donc seule, comme une description, et peut être plus basse que celle du plan `jeu`. Écarter des blocs entiers est ce que recommandent Roberts et al. (2017, Ecography 40, 913-929).

Les réglages internes (C, profondeur, nombre d'époques) sont choisis à l'intérieur de l'apprentissage de chaque tour, par validation croisée groupée par point d'écoute. Les étiquettes des fichiers notés sont masquées avant l'appel de la tête.

## La mesure

La mesure principale est unique : la précision moyenne (AP) par fichier, calculée dans chaque jeu noté avec le plan `jeu`, puis moyennée, d'abord entre les jeux d'une même publication, puis entre les publications, à poids égal. Pour Gunshot et Kwata, c'est exactement la moyenne par jeu. Pour Rain, les deux jeux de hardRain comptent ensemble pour un quart.

- L'AP résume tout le classement sans choisir de seuil, et convient à une classe rare (Saito et Rehmsmeier 2015, PLoS ONE 10, e0118432).
- Elle dépend de la part de positifs, qui va de 9 % (belize) à 75 % (hardRain) : le niveau du hasard est toujours écrit à côté. Une AP de 0,80 dans hardRain est proche du hasard (0,75), une AP de 0,60 au Belize en est loin (0,09).
- Elle compare des modèles entre eux. Elle ne prédit ni la précision ni le nombre de fausses alertes en Guyane, où la part d'enregistrements positifs est inconnue.

Mesures secondaires, pour décrire et non pour choisir : l'AP du pire jeu, l'AP hors jeux marqués, l'AP avec la moyenne des fenêtres, le rappel quand 10 % des négatifs sont en fausse alerte, et l'AP du plan `point`.

## L'incertitude

L'intervalle à 95 % vient de 32 000 tirages avec remise. Dans chaque jeu, des points d'écoute entiers sont retirés au sort, ceux qui ont des positifs à part de ceux qui n'en ont pas. Quand une de ces parts a moins de cinq points, ses fichiers sont tirés un à un.

Quand tous les négatifs d'un jeu tiennent sur moins de cinq points, ils forment une part à eux et sont tirés un à un, même si ces points ont aussi des positifs. Quatre jeux sont dans ce cas : albufera (un seul enregistreur), vietnam (607 bruits sur 3 points, dont 455 sur un seul) et les deux hardRain (500 négatifs sur un seul point chacun ; dans hardrain-java, ce point porte aussi 111 pluies). Sans cette règle, un tirage sur trois n'aurait aucun négatif de hardrain-java, et environ 4 % des tirages aucun de vietnam : l'AP n'y serait pas définie. Le prix à payer est que l'intervalle est trop étroit pour ces quatre jeux, car des fichiers d'un même point y comptent comme s'ils venaient de lieux différents. `RESUME.md` les nomme.

Les publications sont fixes : l'intervalle dit ce que donneraient d'autres points des mêmes jeux, pas ce que donnerait un nouveau jeu.

## Les comparaisons

- Première vague : chaque combinaison est comparée à une référence fixée ici, la sortie de Perch 2.0 sans entraînement. Pour Gunshot et Rain, c'est la classe seule. Pour Kwata, c'est la plus haute des six *Ateles*, parce que les positifs du jeu sont définis au niveau du genre. Ce choix est aussi le plus sévère pour les têtes : on savait le 11 décembre que cette sortie fait mieux que la classe *A. paniscus* seule. Cela fait 79 comparaisons, avec l'autre sortie de Perch.
- Seconde vague : chaque combinaison est comparée à la même tête sans l'ajout, ou, pour plusieurs encodeurs, au meilleur d'entre eux seul. C'est une autre famille de comparaisons.
- Les écarts sont appariés (mêmes tirages des deux côtés) et corrigés par la méthode de Holm dans chaque vague et chaque projet (α = 0,05). À côté de chaque écart, le nombre de publications où la combinaison l'emporte est écrit.

## Le meilleur parmi beaucoup

Le premier d'un classement de 194 combinaisons (185 pour Kwata), sorties de Perch comprises, doit une partie de son rang à la chance. L'AP honnête est écrite à côté de l'AP affichée, de trois façons.

1. Choix croisé : on choisit sur toutes les publications sauf une, on juge sur elle. Petite fuite : les modèles consultés pour choisir avaient appris sur la publication jugée.
2. Validation imbriquée stricte, sans cette fuite (Varma et Simon 2006, BMC Bioinformatics 7, 91) : on choisit avec des modèles qui n'ont vu ni la publication jugée, ni celle qui sert à choisir. C'est le chiffre à citer pour Gunshot et Rain. Elle est un peu pessimiste, car ces modèles apprennent sur moins de données. Elle est impossible pour Kwata, qui n'a que deux publications notées.
3. Tirage avec remise des prédictions : on choisit sur les fichiers tirés, on juge sur les autres (d'après Tsamardinos, Greasidou et Borboudakis 2018, Machine Learning 107, 1895-1922).

## La règle du choix

On retient la combinaison la plus simple parmi celles dont l'AP principale est à moins d'une erreur type de la meilleure (Breiman et al. 1984). L'ordre de simplicité est fixé dans `analyser_projets.py` : d'abord aucune tête, donc Perch tel quel ; puis un encodeur plutôt que plusieurs, pas d'adaptation au jeu, pas de régularisation ajoutée, et enfin la famille de la tête (similarité, discriminante, linéaire, bayésienne, arbres, noyau, réseau). Si Perch sans entraînement est à moins d'une erreur type de la meilleure, c'est lui qui est retenu.

Le choix est une recommandation provisoire. Il ne met rien en service : le jugement reviendra aux files d'écoute de nos sites, une fois écoutées par un humain.

## Ce que chaque projet permet de départager, et ce qu'il ne permet pas de conclure

`puissance_projets.py` a simulé des scores fictifs sur les vrais fichiers et leurs vrais points, sans aucun résultat de tête (20 simulations de 300 tirages, deux têtes qui partagent 80 % de leur variance). L'écart détectable est celui qui serait vu quatre fois sur cinq. Le nombre efficace de points positifs suit Kish (1965) : il tombe quand quelques points portent presque tous les positifs.

| Projet | Fichiers notés (positifs) | Points positifs (nombre efficace) | AP d'une tête connue à | Écart détectable, une comparaison | Écart détectable, 79 comparaisons (Holm) |
|---|---|---|---|---|---|
| Gunshot | 11 452 (1 088) | 166 (14,3) | ± 0,07 | 0,03 | 0,05 |
| Rain | 6 845 (4 074) | 75 (20,4) | ± 0,05 | 0,03 | 0,05 |
| Kwata | 127 (43) | 30 (22,3) | ± 0,08 | 0,08 | 0,12 |

Ces écarts sont optimistes : la simulation suppose qu'une tête vaut autant dans tous les jeux, et elle dépend de la part de variance partagée, qui est une hypothèse. De plus, les négatifs tirés un à un (« L'incertitude ») resserrent l'intervalle : pour Gunshot, celui d'une tête passait de ± 0,09 à ± 0,07 quand cette règle a été étendue à vietnam, sans que les données en disent davantage.

**Pour les trois projets**, un écart significatif vaut pour ces jeux-là. Il ne prouve pas que la combinaison gagnerait dans un nouveau jeu : avec quatre publications, gagner partout arrive une fois sur huit par hasard (test des signes bilatéral, p = 0,125), et avec deux, une fois sur deux. Aucun résultat du banc ne dit combien de tirs, de pluies ou de kwatas contiennent nos enregistrements.

- **Gunshot** : aucun jeu ne vient d'une forêt de Guyane ni d'un enregistreur de l'ONF. albufera n'a qu'un enregistreur, vietnam se devine à la durée, et Savane contient des tirs d'essai à distance connue : la mesure repose surtout sur belize. Le banc ne dit rien de la distance à laquelle un tir serait entendu chez nous.
- **Rain** : le 11 décembre, Perch sans entraînement et les trois logistiques avaient déjà une AP de 1,00 (arrondie) dans les deux jeux de hardRain, qui ne départageront sans doute rien. Le classement se jouera dans edansa (Alaska) et esc50 (40 pluies, sons que Perch a pu entendre). La pluie faible n'est étiquetée nulle part de façon sûre : le banc ne dit rien d'elle.
- **Kwata** : 43 fichiers positifs et deux jeux notés seulement, tous deux dans des sources sur lesquelles Perch a appris. Le banc ne peut pas dire quel encodeur est le meilleur pour le kwata, ni si une tête vaut mieux que Perch en forêt : l'un des deux jeux est fait de zoos. Il peut écarter une combinaison nettement mauvaise (0,12 d'AP en moins). Quand un jeu est écarté, l'apprentissage n'a plus qu'une vingtaine de fichiers positifs, d'une seule source. Trois des 43 positifs seulement sont des *A. paniscus*, l'espèce de Guyane.

## Ce qui était déjà connu

Le 11 décembre 2026, `scripts/tirs_pluie_kwata/comparer.py` avait déjà mesuré, sur ces mêmes fichiers, les sorties de Perch et une tête logistique par encodeur (`documentation/tirs-pluie-kwata/comparaison/`). En AP moyenne par jeu, jeu tenu à l'écart :

| Projet | Perch sans entraînement (classe ; variante) | Logistique BirdNET 2.4 | Logistique Perch 2.0 | Logistique BirdNET 3.0.1 |
|---|---|---|---|---|
| Gunshot | 0,77 ; 0,76 | 0,62 | 0,56 | 0,53 |
| Rain | 0,85 ; 0,55 | 0,81 | 0,87 | 0,90 |
| Kwata | 0,51 ; 0,81 | 0,50 | 0,68 | 0,65 |

Le banc n'est donc pas aveugle pour la logistique ni pour les sorties de Perch. Il ne l'est plus non plus, sur Kwata, pour trois autres têtes : le 1er janvier 2027, après l'écriture de ce protocole, un relecteur a lu dans un essai les AP de `prototype`, `knn` et `knn:k=5`, et le nombre de têtes significativement moins bonnes que Perch (voir « Changements après les premiers résultats »). Les chiffres du tableau ne se retrouveront pas exactement : la logistique apprend maintenant avec un plafond, choisit ses réglages par point d'écoute et non par jeu ; et pour Rain, les jeux d'une même publication sortent ensemble et xavier2024 (3 fichiers) n'est plus noté. Avant ce banc, les 25 autres têtes n'avaient jamais été essayées sur ces jeux.

## Marche à suivre

1. `uv run --no-sync python scripts/banc_projets/extraire_projets.py --projet <Projet>` : copie sur C: les fenêtres étiquetées et leurs embeddings. F: n'est que lu.
2. `uv run --no-sync python scripts/banc_projets/banc_projets.py --projet <Projet ou Tous> --etat`, puis la même commande avec `--processus 4` au lieu de `--etat`. Elle reprend où elle s'était arrêtée. Les têtes `logistic_l1` et `logistic_elasticnet` prennent à elles seules les six dixièmes du temps : on lance d'abord tout le reste avec `--sans-tetes logistic_l1 logistic_elasticnet`, puis la commande entière, qui ne calcule que ce qui manque. Tant qu'elles manquent, le classement est incomplet et RESUME.md le dit. L'option `--minutes N` arrête les nouveaux départs après N minutes ; avec `--projet Tous`, ce délai est commun aux trois projets, pris dans l'ordre Gunshot, Rain, Kwata, et ce qui tourne se finit. Un processus prend d'ordinaire 0,6 à 1,4 Go, et jusqu'à 2 Go sur Rain pour la tête `gated` et pour les trois encodeurs mis bout à bout : `--processus 4` demande environ 8 Go libres.

   **Les durées de `--etat` supposent un cœur libre par processus.** Par défaut (`--priorite basse`), les calculs ne prennent que le temps laissé par les autres programmes : si les 8 cœurs sont pris, ils n'avancent presque pas. Mesuré le 1er janvier 2027, machine à 100 % : un processus reçoit 0,3 % d'un cœur en priorité basse, autant avec la priorité intermédiaire de Windows (« inférieure à la normale »), qui n'est donc pas proposée, et 53 % en priorité normale (deux relevés de 20 secondes par niveau). Si d'autres calculs tournent, il faut donc attendre qu'ils finissent ou ajouter `--priorite normale`, qui les ralentit d'autant. Dans un essai en priorité normale sur cette machine pleine (Kwata, 15 têtes, un processus), le calcul a pris 1,8 fois la durée estimée. Ce rapport n'est pas un plafond : peu après, la machine étant encore plus chargée, un programme en priorité normale ne recevait plus que 12 % d'un cœur. Toutes les cinq minutes environ, le banc compare le temps de calcul reçu au temps passé et affiche une ALERTE sous un quart de cœur par processus (ligne « ralenti » de `journal.jsonl`). Après quelques minutes, vérifier que des lignes « fini » y arrivent. À la fin, le programme ne dit « terminé » que si rien ne manque ; sinon il écrit combien de combinaisons restent.
3. `uv run --no-sync python scripts/banc_projets/analyser_projets.py --projet <Projet>`, à tout moment.

Tout s'écrit sous `rapports/swarm-janvier/banc-projets/<Projet>/`, jamais versionné. Le premier lancement écrit `fige.json` : réglages lus par les têtes, code qui calcule un score et versions des bibliothèques. Si l'un d'eux change, le banc refuse de continuer, pour que deux configurations ne se mélangent pas.

## Changements après les premiers résultats

Au 1er janvier 2027, le calcul complet n'est pas lancé. Les seuls changements viennent des relectures ; ils sont décrits ici, avec les scores qui ont été lus en chemin. Pour mesurer les durées, la mémoire et la reprise, deux essais courts (quelques têtes sur Kwata et Gunshot) ont calculé de vrais scores ce jour-là, après l'écriture de ce protocole, dans un dossier temporaire. L'auteur du banc n'a pas lu leurs AP, et le dossier a été effacé.

Le même jour, avant le lancement du calcul complet, une relecture a fait corriger trois points : les têtes à voisins notent par paquets de fenêtres (mêmes scores, bien moins de mémoire), Kwata perd neuf combinaisons qui répétaient la tête nue, et le texte sur le plan `point` est rectifié. Pour vérifier ce dernier point, la relecture a calculé et lu quelques AP de la tête logistique, sur vietnam et sur Kwata. D'autres essais de mémoire et de durée, sur les trois projets, ont calculé des scores dont l'auteur n'a lu aucune AP. Aucune règle du choix, aucune mesure et aucune référence n'a changé.

Une seconde relecture, le même jour et toujours avant le calcul complet, a fait changer le tirage avec remise : les négatifs de hardrain-java et de vietnam, rangés sous un à trois points qui ont aussi des positifs, sont maintenant tirés un à un, comme ceux d'albufera et de hardrain-bresil. Avant, un tiers des tirages de Rain étaient perdus et la troisième AP honnête y était impossible à calculer. Cette correction change les intervalles et les p-valeurs, pas les AP. Elle a été vérifiée sur les deux seules sorties de Perch sans entraînement, dont les AP étaient connues depuis le 11 décembre : aucune tête n'a servi à choisir la correction. Le second relecteur, lui, avait lancé un essai réel sur Kwata et y avait lu les AP de `prototype`, `knn` et `knn:k=5`, ainsi que le nombre de têtes significativement moins bonnes que Perch. Ces trois têtes ne sont donc plus aveugles pour Kwata. Rien n'a été changé à cause de ces lectures : ni la règle du choix, ni la mesure, ni la référence, ni la liste des combinaisons. L'effet sur l'erreur type des deux sorties de Perch est petit : de 0,035 à 0,035 et de 0,042 à 0,040 pour Rain, de 0,027 à 0,026 et de 0,025 à 0,023 pour Gunshot (classe seule, puis variante ; 4 000 tirages).

Une troisième relecture, toujours le même jour et avant le calcul complet, n'a rien changé au calcul des scores ni à l'analyse : elle a fait ajouter le choix de la priorité, l'alerte de lenteur, le nombre de combinaisons restantes, et la mention des AP lues par le second relecteur. L'essai de durée qui l'accompagne (15 têtes sur Kwata) a calculé des scores dont aucune AP n'a été lue, dans un dossier temporaire effacé ensuite.

### Note du 2 janvier 2027 : points d'écoute de Savane, jeux corrigés, résultats partiels

Le calcul tourne ; seul Kwata a fini sa première étape. Le texte qui précède n'est pas réécrit : cette note dit ce qui y est faux ou changé. Les règles ci-dessous ont été écrites avant la lecture de tout résultat de tête de Gunshot et de Rain ; un essai de la commande, juste après, a affiché les premières lignes de leurs classements partiels, et rien n'a été changé ensuite à cause d'elles. Aucun score n'est recalculé, et ni la mesure, ni la référence, ni la règle du choix ne changent.

**Ce qui était faux.** Le tableau des données annonce 18 points d'écoute en Savane, dont 12 avec des tirs. Ce sont en réalité deux séances de tir (les mêmes coups enregistrés à 10 et 50 m à la fois, puis à 150 et 350 m) et trois dates d'orage. Les noms de fichiers le montrent : d'une distance à l'autre, le même coup tombe toujours avec le même décalage (`documentation/tirs-pluie-kwata/jeux-importes.md`). Trois autres jeux avaient des points faux : dans hardrain-bresil, « Clear » est une classe et non un lieu (13 points au lieu de 14) ; sur iNaturalist, des comptes qui partagent un enregistreur font un seul point (30 au lieu de 32) ; au Tierstimmenarchiv, dix extraits montés répètent une bande du même jeu, dont quatre positifs. Enfin, le paragraphe sur Kwata dit que trois des 43 positifs sont des *A. paniscus* : c'est le compte d'iNaturalist seul. Il y en a 8 sur 43 (3 sur iNaturalist, 5 au Tierstimmenarchiv), et 7 sur les 39 gardés.

**Ce que l'analyse fait maintenant.**

- Elle lit la table des corrections (`scripts/tirs_pluie_kwata/corriger_bases.py produire`) et l'applique aux points et aux étiquettes, en mémoire seulement : les données du calcul ne changent pas, sinon tout serait à refaire.
- Les fichiers passés en douteux ne sont plus notés : dix pour Kwata, qui garde 117 fichiers dont 39 positifs (et non 127 et 43), et un fond du Belize pour Gunshot.
- En Savane, les points sont tirés entiers, les séances de tir à part des dates d'orage, et non plus fichier par fichier comme le voudrait la règle des cinq points. Un tirage avec remise de deux points sous-estime encore l'incertitude : avec k groupes, la variance trouvée est trop petite d'un facteur proche de (k − 1)/k, soit la moitié pour k = 2 (sur le peu de groupes : Cameron, Gelbach et Miller 2008, Review of Economics and Statistics 90, 414-427). Aucun intervalle n'est donc donné pour Savane seule. Les autres jeux à moins de cinq points gardent la règle écrite : albufera et hardrain-java n'ont qu'un point sans la cible, qu'on ne peut pas tirer entier.
- La correction de Holm porte sur toutes les comparaisons annoncées, même celles qui ne sont pas calculées : elles comptent comme p = 1. Un écart démontré sur des résultats partiels le reste donc quand la suite arrive. La famille de la première vague compte 79 comparaisons, celle de la seconde 114, ou 105 pour Kwata.
- Une combinaison de plusieurs encodeurs n'est comparée que si chacun d'eux est fini seul avec la même tête : sinon le « meilleur d'entre eux seul » n'est pas connu, et un gain sur le meilleur déjà fini pourrait disparaître ensuite. En attendant, elle est nommée « sans comparaison ».
- Un verdict « au seuil » est signalé et ne se compte pas comme démontré. Avec 32 000 tirages, une p corrigée proche de 0,05 ne repose que sur une dizaine de tirages défavorables, et ce compte varie d'une graine à l'autre, avec un écart type égal à sa racine carrée (loi de Poisson). Le verdict est dit au seuil quand 0,05 est à moins de deux écarts types de la p corrigée. Cette règle a été ajoutée après la lecture des résultats de Kwata ; elle ne peut que retirer des conclusions.
- Un résultat qui n'a pas noté exactement les mêmes fichiers que les autres est laissé de côté et nommé. Une validation imbriquée ne compare que les combinaisons finies pour tous ses tours.

L'effet sur l'incertitude est petit, car Savane compte pour un quart. Pour la sortie de Perch sans entraînement sur Gunshot (4 000 tirages), l'erreur type vaut 0,026 avec les 18 faux points, 0,025 avec les vrais points tirés fichier par fichier, et 0,026 avec les points entiers. Pour Savane seule, elle vaut 0,035, 0,015 et 0,040 : c'est le tirage fichier par fichier qui était trompeur.

**Ce que le faux découpage a fait aux modèles déjà appris.**

| Plan | Gunshot | Rain | Kwata |
|---|---|---|---|
| `jeu` (principal) | valable | valable | valable, sur les 117 fichiers gardés |
| `imbrique` | valable | valable | n'existe pas |
| `point` | Savane non valable : 2 019 fichiers sur 2 316, dont les 200 tirs, ont été notés par un modèle qui avait appris d'autres fichiers de la même séance ou de la même date | hardrain-bresil non valable : 216 fichiers sur 1 921 | non valable : 6 fichiers sur 55 (iNaturalist) et 9 sur 62 (Tierstimmenarchiv) |

Les plans `jeu` et `imbrique` écartent des publications entières : un point mal découpé reste du même côté, et aucun fichier noté n'a de voisin à l'apprentissage. Il reste deux effets, qui n'avantagent pas les scores. Les réglages internes (C, profondeur, nombre d'époques) ont été choisis par une validation croisée où le même tir pouvait être des deux côtés ; ils sont peut-être moins bons qu'ils ne pourraient l'être. Et les têtes de Kwata ont appris les quatre extraits en double quand iNaturalist était noté : 29 fenêtres positives sur 1 081. Dans le plan `point`, l'analyse ne garde que les jeux où aucun vrai point n'est des deux côtés ; pour Kwata, il n'en reste aucun. Le recalculer n'est pas proposé : ce plan est secondaire et ne sert pas au choix.

**Lectures ajoutées, descriptives.** La moyenne de chaque encodeur sur les têtes finies pour les trois. Et, pour Kwata, la comparaison des sons qu'iNaturalist avait déjà quand Perch 2.0 l'a copié (mars 2025, fiches de qualité « recherche » seulement : van Merriënboer et al. 2025, arXiv 2508.04665) avec ceux qu'il n'a sans doute pas appris. Ni l'une ni l'autre ne sert au choix.

**Une erreur de calcul.** Gunshot, BirdNET 3.0.1, tête `qda`, plan imbriqué : quand belize et vietnam sont écartés ensemble, scikit-learn refuse la covariance des tirs, dont le rang n'est pas plein (les tirs qui restent viennent d'albufera et de Savane). Relancer redonnera la même erreur. La tête n'est pas modifiée : cette combinaison garde sa mesure principale et sort seulement de la validation imbriquée.

**Commande.** La troisième étape de la marche à suivre devient `uv run --no-sync python scripts/banc_projets/analyser_projets.py --projet <Projet> --publier`. Elle refait les tableaux (`resultats/<Projet>/`) et la partie calculée de `RAPPORT.md`, que le calcul soit fini ou non. Sans `--publier`, tout va dans `rapports/swarm-janvier/banc-projets-analyse/`, et rien n'est versionné. Les tirages de chaque combinaison y sont gardés : une analyse arrêtée, ou refaite quand de nouveaux résultats arrivent, ne recalcule que ce qui a changé.
