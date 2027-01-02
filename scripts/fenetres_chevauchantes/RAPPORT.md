# Faut-il des fenêtres qui se chevauchent pour les tirs et les atèles ?

Écrit le 2 janvier 2027, en autonomie. Règles fixées avant les mesures : [PROTOCOLE.md](PROTOCOLE.md), où l'écart est noté à la fin.

## En bref

- **Non : garder les fenêtres bout à bout pour les sorties directes de Perch.** À dix alarmes par heure, passer au pas de 2,5 s fait retrouver 2,9 tirs de plus sur 100 [0,5 ; 4,8], et rien de plus pour les atèles (−0,5 [−3,0 ; 2,0]). C'est sous les 5 points fixés d'avance comme gain utile.
- **Un tir coupé est bien moins souvent retrouvé, mais c'est rare.** À 20 dB au-dessus du fond, une fenêtre retrouve environ 87 % des tirs placés au milieu, 60 % de ceux de sa dernière demi-seconde. Un tir sur dix seulement tombe là, et la fenêtre suivante en rattrape une partie.
- **Le chevauchement ajoute des fausses alarmes, et cela mange une partie du gain** : pour les tirs il en reste les trois quarts, pour les atèles rien.
- **La question ne se pose pas pour les embeddings** : le kit les calcule déjà au pas de 2,5 s (`encoders.overlap: 0.5`), pour A. blanci, les tirs, la pluie et le kwata. Seules les sorties directes de Perch (« coup de feu », atèles) ont été calculées bout à bout.

Les tirs et les cris sont publics et ajoutés par calcul à notre fond sonore : ce n'est pas une mesure sur de vrais tirs de Guyane.

## Comment on a mesuré

- **Mélanges.** 30 fonds de nos enregistrements (trois points d'écoute, dix mois différents chacun, déjà écoutés pour A. blanci ; A. blanci sûr est présent dans 6 d'entre eux, dernière version de l'écoute, intervalle encore valable). Chaque fond reçoit un tir de chacun des trois jeux publics (Belize, savane, Vietnam : 90 couples) et un son d'atèle de chacun des deux jeux (iNaturalist, archives de Berlin : 60 couples, 3 secondes chacun).
- **Positions.** La cible reste en place et la fenêtre glisse de 0,5 s en 0,5 s : 6 660 fenêtres en tout. Les mêmes scores donnent la réponse de chaque découpage, en moyenne sur dix départs possibles de la grille.
- **Fausses alarmes.** 30 heures de fond, que personne n'a écoutées pour les tirs ni les atèles. Des fenêtres au-dessus du seuil à 5 secondes ou moins l'une de l'autre font une seule alarme, car une personne n'ouvre ce passage qu'une fois. On a encodé les 6 141 fenêtres voisines des mieux notées, ce qui suffit pour compter les alarmes à chaque pas (méthode des suites de dépassements, Ferro et Segers 2003).
- **Intervalles à 95 %** : 1 000 tirages avec remise des blocs point × mois et des points, séances ou auteurs des cibles. Les 30 tirs de savane viennent de deux séances d'enregistrement seulement : ils sont tirés par séance, et la savane seule n'a pas d'intervalle. Ces intervalles ne disent rien d'autres lieux.

Contrôle : 48 fenêtres du fond réencodées ici redonnent exactement les scores déjà rangés pour tout le corpus.

## Ce que rapporte chaque découpage

![En haut, part retrouvée selon la place dans la fenêtre ; en bas, gain de chaque découpage](figures/chevauchement.png)

En haut, une seule fenêtre ; la zone grise est celle où la cible est entière dans la fenêtre. En bas, le gain sur le bout à bout ; le pointillé marque les 5 points fixés d'avance.

Gain sur le bout à bout, en points de part retrouvée, moyenne des niveaux et des jeux :

| Découpage | Tirs, 10 alarmes par heure | Tirs, 1 par heure | Atèles, 10 par heure | Atèles, 1 par heure |
|---|---|---|---|---|
| Bout à bout (part retrouvée) | 68,7 % | 25,0 % | 54,2 % | 37,5 % |
| Pas de 2,5 s partout | +2,9 [0,5 ; 4,8] | +0,1 [−4,3 ; 4,1] | −0,5 [−3,0 ; 2,0] | +1,5 [−1,6 ; 4,4] |
| Seconde passe, 5 % relus | +2,4 [0,7 ; 4,8] | +0,1 [−4,3 ; 4,1] | +0,3 [−2,1 ; 2,2] | +1,4 [−1,5 ; 4,6] |
| Pas de 1 s (plafond) | +3,9 [−6,9 ; 6,9] | +0,9 [−7,1 ; 6,7] | −1,1 [−6,0 ; 2,8] | +1,7 [−5,4 ; 6,9] |

- **Au même seuil**, donc avec plus d'alarmes, le pas de 2,5 s gagnerait 3,9 points pour les tirs et 4,5 pour les atèles. C'est ce qu'on croirait gagner en oubliant les fausses alarmes.
- **En décibels**, le gain est minime : la moitié des tirs est retrouvée à 12,3 dB au lieu de 12,8.
- **Les trois points d'écoute disent la même chose** pour les tirs à dix alarmes par heure (+2,6 à +3,3 points).
- **Il faut compter les passages, pas les fenêtres.** Si deux fenêtres qui se touchent comptent pour deux alarmes, le chevauchement fait perdre 8,8 points aux tirs à dix alarmes par heure [3,9 ; 13,4], parce que les bruits qui trompent Perch durent.

## Le prix

Le corpus compte 107 295 enregistrements et 2 575 182 fenêtres bout à bout. La passe de décembre a pris 82 heures, arrêts compris, sur le processeur graphique du PC.

| Choix | Fenêtres en plus | Temps en plus | Place en plus |
|---|---|---|---|
| Bout à bout (fait) | 0 | 0 | 0 |
| Seconde passe, tirs seuls | 8 % | de 13 à 19 heures | 0,1 Go |
| Seconde passe, atèles seuls | 9 % | de 15 à 22 heures | 0,1 Go |
| Seconde passe, tirs et atèles | 16 % | de 23 à 32 heures | 0,15 Go |
| Pas de 2,5 s partout | 96 % | de 52 à 78 heures | 0,9 Go |
| Pas de 1 s partout | 383 % | de 210 à 310 heures | 3,5 Go |

Ces durées sont estimées, sur un ordinateur partagé avec d'autres calculs.

- **Passe complète** : 13 fenêtres par seconde mesurées ici sans lecture de fichiers, 9 dans la passe de décembre, lecture comprise.
- **Seconde passe** : ce qui coûte est surtout d'ouvrir les fichiers, pour cinq ou six fenêtres chacun. Il faut en rouvrir 37 % pour les tirs (environ 39 800), 44 % pour les atèles, 61 % pour les deux. Nos étapes de fond, qui font le même travail, ont pris de 0,8 à 1,3 seconde par fichier ouvert, en plus du calcul à 13 fenêtres par seconde. L'étape la plus ressemblante (cinq fenêtres par fichier) n'a avancé qu'à 3 fenêtres par seconde environ. Pour une seule cible, la seconde passe est donc trois fois et demie (atèles) à quatre fois (tirs) moins longue que le pas de 2,5 s partout, alors qu'elle calcule onze à douze fois moins de fenêtres. Pour les deux cibles ensemble, l'avantage se réduit : un peu plus de deux fois moins longue, pour six fois moins de fenêtres.

De plus, le script actuel refuse de compléter un dossier fait à un autre pas : passer à 2,5 s voudrait dire tout recalculer, soit environ deux fois la passe de décembre.

## La décision proposée

1. **Ne rien relancer** : garder le pas de 5 s des sorties de Perch, et le pas de 2,5 s des embeddings.
2. **Si un jour chaque tir compte** (recherche d'un tir précis, zone sensible), la seconde passe est le bon choix : elle garde environ 83 % du gain du chevauchement [56 % ; plus de 100 %] pour 8 % de fenêtres en plus et 13 à 19 heures de calcul. Pour comparer : sans chevauchement, accepter 12 alarmes par heure au lieu de 10 rapporte autant (de 68,7 à 71,5 %), sans aucun calcul, mais avec un cinquième d'écoute en plus.
3. **Compter les alarmes par passage** de 5 secondes, et non par fenêtre, dès que des fenêtres se chevauchent.

## Ce que l'étude ne dit pas

- **Une seule cible par passage.** Une salve ou une suite de cris donne plusieurs chances : le gain du chevauchement y serait sans doute encore plus petit.
- **Trois points d'écoute seulement**, et un fond qui peut contenir de vrais tirs ou de vrais cris.
- **Le gain des tirs n'est pas nul**, et la borne haute (4,8) touche presque les 5 points. Ce seuil de 5 points est un choix, pas une loi. À 15 dB au-dessus du fond, où le gain est le plus fort, il est de 4,3 points [0,5 ; 7,3] : plus de 5 points n'y est pas exclu.
- **À une alarme par heure**, le seuil tient à trente alarmes : un gain de 4 points n'est pas exclu.
- **Les sons d'atèles** n'ont été vérifiés par aucune oreille, et Perch en a peut-être appris une partie. Un cri plus long que 3 secondes n'a pas été essayé.
- **Les têtes apprises sur les embeddings** n'ont pas été mesurées ici.

## Refaire les calculs

Depuis la racine du dépôt, avec `uv run --no-sync python scripts/fenetres_chevauchantes/` suivi de : `fc_encoder.py preparer`, puis `fc_encoder.py tirs`, `kwata`, `fond` et `fond_1s` (chacun à relancer jusqu'à ce que tout soit fait), `fc_analyser.py`, `fc_figure.py`. Il faut le disque audio de 2023-2024 et les sorties de `scripts/injection_fond_guyane`. L'encodage a pris 5 minutes pour les tirs, 3 et demie pour les atèles et environ 25 pour le fond. Les tableaux vont dans `rapports/swarm-janvier/fenetres-chevauchantes/`, non versionné.
