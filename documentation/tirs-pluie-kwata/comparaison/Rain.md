# Comparaison des concurrents de Rain sur ses jeux annotés

Généré le 11/12/2026 par `uv run python scripts/tirs_pluie_kwata/comparer.py --detecteur rain` (ne pas éditer). Vérité : les annotations des jeux publics importées dans la base de Rain (cible `pluie`), jamais celles de nos sites. AP = précision moyenne (aire sous la courbe précision-rappel) : aucune notion de seuil, elle résume le classement des scores ; une AP se compare au niveau du hasard (colonne « hasard » : l'AP du même concurrent quand ses scores de fenêtres sont permutés), qui s'écarte de la part de positifs quand positifs et négatifs n'ont pas le même nombre de fenêtres par fichier (plus haut si les positifs en ont plus, plus bas sinon). Unité commune : le fichier (score = maximum de ses fenêtres), 7799 fichiers notés par tous les concurrents, dont 4076 positifs (52 %), 117 points, 7 jeux, dont 6 évaluables seuls (les deux classes).

**Réserve générale** : ces jeux ne sont pas nos sites. La validation croisée par point garde des points du même jeu de part et d'autre (même lieu, même équipe, même protocole) : elle est optimiste. La colonne « jeu tenu à l'écart » est la mesure hors site. Le vrai juge reste les files d'écoute de nos sites (`annotations/projets/`), une fois écoutées.

## Résumé

Classé par AP moyenne par jeu : chaque jeu évaluable compte autant, et les scores d'un jeu ne sont jamais classés avec ceux d'un autre. C'est la seule colonne comparable entre tous les concurrents : l'AP fichiers met bout à bout des scores de modèles différents quand le concurrent en a un par pli.

| concurrent | évaluation | AP fichiers [IC 95 %] | hasard | AP moyenne par jeu [IC 95 %] (jeux) | AP fenêtres natives (fenêtres) | fausses alarmes à rappel 0,9 (fichiers) |
|---|---|---|---|---|---|---|
| BirdNET 3.0.1 + logistic (CV par point) | tête du benchmark du clic 2, scores hors pli (5 plis groupés par point) ; stock `birdnet_v3_0-3.0.1` | 0,99 [0,96 ; 1,00] | 0,60 | 0,97 [0,93 ; 1,00] (6) | 0,99 (50 708) | 104 (2,8 %) |
| Perch 2.0 + logistic (CV par point) | tête du benchmark du clic 2, scores hors pli (5 plis groupés par point) ; stock `perch_v2-bacpipe1.3.5` | 1,00 [0,99 ; 1,00] | 0,63 | 0,93 [0,81 ; 1,00] (6) | 1,00 (26 103) | 4 (0,1 %) |
| BirdNET 2.4 + logistic (CV par point) | tête du benchmark du clic 2, scores hors pli (5 plis groupés par point) ; stock `birdnet-bacpipe1.3.5` | 0,99 [0,98 ; 1,00] | 0,60 | 0,90 [0,73 ; 1,00] (6) | 1,00 (50 708) | 12 (0,3 %) |
| BirdNET 3.0.1 + logistic (jeu tenu à l'écart) | logistique entraînée sur les autres jeux (7 plis, un par jeu), chaque pli recalibré (Platt) avant la mise bout à bout ; stock `birdnet_v3_0-3.0.1` | 0,93 [0,84 ; 0,98] | 0,60 | 0,90 [0,75 ; 1,00] (6) | 0,95 (50 708) | 2 791 (75,0 %) |
| Perch 2.0 + logistic (jeu tenu à l'écart) | logistique entraînée sur les autres jeux (7 plis, un par jeu), chaque pli recalibré (Platt) avant la mise bout à bout ; stock `perch_v2-bacpipe1.3.5` | 0,94 [0,87 ; 0,97] | 0,63 | 0,87 [0,64 ; 1,00] (6) | 0,97 (26 103) | 1 330 (35,7 %) |
| Perch 2.0, logit Rain (sans entraînement) | sortie du modèle telle quelle ; stock `perch_v2-bacpipe1.3.5` | 0,96 [0,92 ; 0,99] | 0,63 | 0,85 [0,62 ; 1,00] (6) | 0,99 (26 103) | 364 (9,8 %) |
| BirdNET 2.4 + logistic (jeu tenu à l'écart) | logistique entraînée sur les autres jeux (7 plis, un par jeu), chaque pli recalibré (Platt) avant la mise bout à bout ; stock `birdnet-bacpipe1.3.5` | 0,92 [0,83 ; 0,98] | 0,60 | 0,81 [0,59 ; 0,97] (6) | 0,95 (50 708) | 3 101 (83,3 %) |
| Perch 2.0, différence de Rain, Stream (sans entraînement) | combinaison de sorties du modèle, sans entraînement ; stock `perch_v2-bacpipe1.3.5` | 0,53 [0,37 ; 0,70] | 0,63 | 0,55 [0,34 ; 0,77] (6) | 0,60 (26 103) | 3 049 (81,9 %) |

Intervalle de l'AP fichiers : tirage avec remise des 117 points, 1 000 tirages. Intervalle de l'AP moyenne par jeu : tirage avec remise des jeux évaluables, « — » sous 5 jeux. Hasard : moyenne de 200 permutations. « — » quand l'AP n'est pas définie (une seule classe). Les fenêtres natives ne se comparent pas d'un encodeur à l'autre (durées différentes).

## AP par jeu (fichiers)

Chaque jeu seul, et entre parenthèses le niveau du hasard du concurrent sur ce jeu : « — » s'il n'a que des positifs ou que des négatifs.

| concurrent | beambient | edansa | esc50 | hardrain-bresil | hardrain-java | htsforest | xavier2024 |
|---|---|---|---|---|---|---|---|
| fichiers (positifs) | 1196 (408) | 1368 (705) | 360 (40) | 1921 (1421) | 2000 (1500) | 951 (0) | 3 (2) |
| BirdNET 3.0.1 + logistic (CV par point) | 0,99 (0,35) | 0,97 (0,51) | 0,87 (0,12) | 1,00 (0,74) | 1,00 (0,75) | — | 1,00 (0,82) |
| Perch 2.0 + logistic (CV par point) | 1,00 (0,34) | 0,98 (0,52) | 0,63 (0,12) | 1,00 (0,74) | 1,00 (0,75) | — | 1,00 (0,81) |
| BirdNET 2.4 + logistic (CV par point) | 0,99 (0,34) | 0,97 (0,52) | 0,47 (0,13) | 1,00 (0,74) | 1,00 (0,75) | — | 1,00 (0,79) |
| BirdNET 3.0.1 + logistic (jeu tenu à l'écart) | 0,99 (0,35) | 0,88 (0,51) | 0,54 (0,13) | 1,00 (0,74) | 1,00 (0,75) | — | 1,00 (0,81) |
| Perch 2.0 + logistic (jeu tenu à l'écart) | 1,00 (0,34) | 0,90 (0,52) | 0,31 (0,12) | 1,00 (0,74) | 1,00 (0,75) | — | 1,00 (0,80) |
| Perch 2.0, logit Rain (sans entraînement) | 0,98 (0,34) | 0,75 (0,52) | 0,34 (0,13) | 1,00 (0,74) | 1,00 (0,75) | — | 1,00 (0,79) |
| BirdNET 2.4 + logistic (jeu tenu à l'écart) | 0,99 (0,35) | 0,82 (0,51) | 0,24 (0,12) | 1,00 (0,74) | 1,00 (0,75) | — | 0,83 (0,81) |
| Perch 2.0, différence de Rain, Stream (sans entraînement) | 0,31 (0,35) | 0,48 (0,52) | 0,12 (0,12) | 0,67 (0,74) | 0,70 (0,75) | — | 1,00 (0,81) |

## Fausses alarmes à rappel égal (fichiers)

Pour chaque concurrent, seuil qui trouve la part indiquée des 4076 fichiers positifs, puis nombre de fichiers négatifs (3723) au-dessus.

| concurrent | 0,50 | 0,80 | 0,90 | 0,95 | 1,00 |
|---|---|---|---|---|---|
| BirdNET 3.0.1 + logistic (CV par point) | 0 (0,0 %) | 9 (0,2 %) | 104 (2,8 %) | 447 (12,0 %) | 3 526 (94,7 %) |
| Perch 2.0 + logistic (CV par point) | 0 (0,0 %) | 0 (0,0 %) | 4 (0,1 %) | 56 (1,5 %) | 2 436 (65,4 %) |
| BirdNET 2.4 + logistic (CV par point) | 0 (0,0 %) | 2 (0,1 %) | 12 (0,3 %) | 85 (2,3 %) | 2 840 (76,3 %) |
| BirdNET 3.0.1 + logistic (jeu tenu à l'écart) | 5 (0,1 %) | 306 (8,2 %) | 2 791 (75,0 %) | 3 150 (84,6 %) | 3 667 (98,5 %) |
| Perch 2.0 + logistic (jeu tenu à l'écart) | 19 (0,5 %) | 63 (1,7 %) | 1 330 (35,7 %) | 2 686 (72,1 %) | 3 654 (98,1 %) |
| Perch 2.0, logit Rain (sans entraînement) | 28 (0,8 %) | 168 (4,5 %) | 364 (9,8 %) | 601 (16,1 %) | 2 826 (75,9 %) |
| BirdNET 2.4 + logistic (jeu tenu à l'écart) | 4 (0,1 %) | 29 (0,8 %) | 3 101 (83,3 %) | 3 233 (86,8 %) | 3 682 (98,9 %) |
| Perch 2.0, différence de Rain, Stream (sans entraînement) | 1 530 (41,1 %) | 2 539 (68,2 %) | 3 049 (81,9 %) | 3 384 (90,9 %) | 3 711 (99,7 %) |

## Limites

- Les jeux publics ne ressemblent pas à nos enregistrements (micros, distances, forêt) : un bon classement ici ne promet rien sur nos sites.
- Le seuil des fausses alarmes est lu sur les données évaluées : il compare les concurrents, il ne se déploie pas.
- Perch 2.0 a appris sur xeno-canto, iNaturalist, le Tierstimmenarchiv et FSD50K (`protocole.md`) : sur les jeux qui en viennent (esc50 (ESC-50, tiré de Freesound comme FSD50K)), ses logits et ses embeddings ont pu entendre ces enregistrements mêmes, et sont optimistes.
- Les doublons entre jeux et les fuites connues sont traités à la préparation (`preparer_jeux.py`, voir `documentation/tirs-pluie-kwata/jeux-importes.md`).
