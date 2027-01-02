# Comparaison des concurrents de Gunshot sur ses jeux annotés

Généré le 02/01/2027 par `uv run python scripts/tirs_pluie_kwata/comparer.py --detecteur gunshot` (ne pas éditer). Vérité : les annotations des jeux publics importées dans la base de Gunshot (cible `coup_de_feu`), jamais celles de nos sites. AP = précision moyenne (aire sous la courbe précision-rappel) : aucune notion de seuil, elle résume le classement des scores ; une AP se compare au niveau du hasard (colonne « hasard » : l'AP du même concurrent quand ses scores de fenêtres sont permutés), qui s'écarte de la part de positifs quand positifs et négatifs n'ont pas le même nombre de fenêtres par fichier (plus haut si les positifs en ont plus, plus bas sinon). Unité commune : le fichier (score = maximum de ses fenêtres), 11452 fichiers notés par tous les concurrents, dont 1088 positifs (10 %), 539 points (les 18 noms de la savane ramenés à ses 5 vrais points : deux séances de tir et trois dates d'orage), 4 jeux, dont 4 évaluables seuls (les deux classes).

**Réserve générale** : ces jeux ne sont pas nos sites. La validation croisée par point garde des points du même jeu de part et d'autre (même lieu, même équipe, même protocole) : elle est optimiste. La colonne « jeu tenu à l'écart » est la mesure hors site. Le vrai juge reste les files d'écoute de nos sites (`annotations/projets/`), une fois écoutées.

## Résumé

Classé par AP moyenne par jeu : chaque jeu évaluable compte autant, et les scores d'un jeu ne sont jamais classés avec ceux d'un autre. C'est la seule colonne comparable entre tous les concurrents : l'AP fichiers met bout à bout des scores de modèles différents quand le concurrent en a un par pli.

| concurrent | évaluation | AP fichiers [IC 95 %] | hasard | AP moyenne par jeu [IC 95 %] (jeux) | AP fenêtres natives (fenêtres) | fausses alarmes à rappel 0,9 (fichiers) |
|---|---|---|---|---|---|---|
| Perch 2.0, logit Gunshot_and_gunfire (sans entraînement) | sortie du modèle telle quelle ; stock `perch_v2-bacpipe1.3.5` | 0,66 [0,44 ; 0,79] | 0,10 | 0,77 [— ; —] (4) | 0,66 (11 460) | 2 502 (24,1 %) |
| Perch 2.0, max de Gunshot_and_gunfire, Explosion (sans entraînement) | combinaison de sorties du modèle, sans entraînement ; stock `perch_v2-bacpipe1.3.5` | 0,63 [0,43 ; 0,76] | 0,10 | 0,76 [— ; —] (4) | 0,63 (11 460) | 2 669 (25,8 %) |
| BirdNET 2.4 + logistic (CV par point) | tête du benchmark du clic 2, scores hors pli (5 plis groupés par point) ; stock `birdnet-bacpipe1.3.5` | 0,81 [0,67 ; 0,92] | 0,10 | 0,76 [— ; —] (4) | 0,79 (19 772) | 1 300 (12,5 %) |
| Perch 2.0 + logistic (CV par point) | tête du benchmark du clic 2, scores hors pli (5 plis groupés par point) ; stock `perch_v2-bacpipe1.3.5` | 0,86 [0,73 ; 0,93] | 0,10 | 0,75 [— ; —] (4) | 0,86 (11 460) | 1 362 (13,1 %) |
| BirdNET 3.0.1 + logistic (CV par point) | tête du benchmark du clic 2, scores hors pli (5 plis groupés par point) ; stock `birdnet_v3_0-3.0.1` | 0,87 [0,73 ; 0,94] | 0,10 | 0,69 [— ; —] (4) | 0,83 (19 772) | 1 011 (9,8 %) |
| BirdNET 2.4 + logistic (jeu tenu à l'écart) | logistique entraînée sur les autres jeux (4 plis, un par jeu), chaque pli recalibré (Platt) avant la mise bout à bout ; stock `birdnet-bacpipe1.3.5` | 0,45 [0,33 ; 0,57] | 0,10 | 0,62 [— ; —] (4) | 0,42 (19 772) | 5 874 (56,7 %) |
| Perch 2.0 + logistic (jeu tenu à l'écart) | logistique entraînée sur les autres jeux (4 plis, un par jeu), chaque pli recalibré (Platt) avant la mise bout à bout ; stock `perch_v2-bacpipe1.3.5` | 0,36 [0,20 ; 0,52] | 0,10 | 0,56 [— ; —] (4) | 0,36 (11 460) | 6 779 (65,4 %) |
| BirdNET 3.0.1 + logistic (jeu tenu à l'écart) | logistique entraînée sur les autres jeux (4 plis, un par jeu), chaque pli recalibré (Platt) avant la mise bout à bout ; stock `birdnet_v3_0-3.0.1` | 0,53 [0,34 ; 0,72] | 0,10 | 0,53 [— ; —] (4) | 0,54 (19 772) | 8 592 (82,9 %) |

Intervalle de l'AP fichiers : tirage avec remise des 539 points, 1 000 tirages. Intervalle de l'AP moyenne par jeu : tirage avec remise des jeux évaluables, « — » sous 5 jeux. Hasard : moyenne de 200 permutations. « — » quand l'AP n'est pas définie (une seule classe). Les fenêtres natives ne se comparent pas d'un encodeur à l'autre (durées différentes).

## AP par jeu (fichiers)

Chaque jeu seul, et entre parenthèses le niveau du hasard du concurrent sur ce jeu : « — » s'il n'a que des positifs ou que des négatifs.

| concurrent | albufera | belize | savane | vietnam |
|---|---|---|---|---|
| fichiers (positifs) | 226 (55) | 8216 (746) | 2316 (200) | 694 (87) |
| Perch 2.0, logit Gunshot_and_gunfire (sans entraînement) | 0,55 (0,26) | 0,62 (0,09) | 0,91 (0,09) | 1,00 (0,14) |
| Perch 2.0, max de Gunshot_and_gunfire, Explosion (sans entraînement) | 0,58 (0,26) | 0,64 (0,09) | 0,84 (0,09) | 0,99 (0,14) |
| BirdNET 2.4 + logistic (CV par point) | 0,40 (0,26) | 0,86 (0,09) | 0,98 (0,09) | 0,79 (0,21) |
| Perch 2.0 + logistic (CV par point) | 0,37 (0,26) | 0,90 (0,09) | 0,95 (0,09) | 0,77 (0,14) |
| BirdNET 3.0.1 + logistic (CV par point) | 0,23 (0,26) | 0,92 (0,09) | 0,96 (0,09) | 0,66 (0,21) |
| BirdNET 2.4 + logistic (jeu tenu à l'écart) | 0,40 (0,26) | 0,39 (0,09) | 0,80 (0,09) | 0,90 (0,21) |
| Perch 2.0 + logistic (jeu tenu à l'écart) | 0,37 (0,26) | 0,43 (0,09) | 0,57 (0,09) | 0,86 (0,14) |
| BirdNET 3.0.1 + logistic (jeu tenu à l'écart) | 0,22 (0,26) | 0,73 (0,09) | 0,61 (0,09) | 0,57 (0,21) |

## Fausses alarmes à rappel égal (fichiers)

Pour chaque concurrent, seuil qui trouve la part indiquée des 1088 fichiers positifs, puis nombre de fichiers négatifs (10364) au-dessus.

| concurrent | 0,50 | 0,80 | 0,90 | 0,95 | 1,00 |
|---|---|---|---|---|---|
| Perch 2.0, logit Gunshot_and_gunfire (sans entraînement) | 288 (2,8 %) | 1 345 (13,0 %) | 2 502 (24,1 %) | 3 703 (35,7 %) | 9 761 (94,2 %) |
| Perch 2.0, max de Gunshot_and_gunfire, Explosion (sans entraînement) | 317 (3,1 %) | 1 656 (16,0 %) | 2 669 (25,8 %) | 4 056 (39,1 %) | 8 699 (83,9 %) |
| BirdNET 2.4 + logistic (CV par point) | 39 (0,4 %) | 500 (4,8 %) | 1 300 (12,5 %) | 6 741 (65,0 %) | 10 334 (99,7 %) |
| Perch 2.0 + logistic (CV par point) | 13 (0,1 %) | 314 (3,0 %) | 1 362 (13,1 %) | 3 050 (29,4 %) | 10 200 (98,4 %) |
| BirdNET 3.0.1 + logistic (CV par point) | 12 (0,1 %) | 219 (2,1 %) | 1 011 (9,8 %) | 3 506 (33,8 %) | 10 364 (100,0 %) |
| BirdNET 2.4 + logistic (jeu tenu à l'écart) | 744 (7,2 %) | 3 169 (30,6 %) | 5 874 (56,7 %) | 9 981 (96,3 %) | 10 349 (99,9 %) |
| Perch 2.0 + logistic (jeu tenu à l'écart) | 1 031 (9,9 %) | 3 596 (34,7 %) | 6 779 (65,4 %) | 9 622 (92,8 %) | 10 351 (99,9 %) |
| BirdNET 3.0.1 + logistic (jeu tenu à l'écart) | 236 (2,3 %) | 4 518 (43,6 %) | 8 592 (82,9 %) | 9 673 (93,3 %) | 10 364 (100,0 %) |

## Limites

- Les jeux publics ne ressemblent pas à nos enregistrements (micros, distances, forêt) : un bon classement ici ne promet rien sur nos sites.
- Le seuil des fausses alarmes est lu sur les données évaluées : il compare les concurrents, il ne se déploie pas.
- Perch 2.0 a appris sur xeno-canto, iNaturalist, le Tierstimmenarchiv et FSD50K (`protocole.md`) : aucun jeu de Gunshot dont la provenance est connue n'en vient, à notre connaissance.
- Doublons entre jeux : ceux aux mêmes octets, ou aux mêmes échantillons une fois décodés (WAV et FLAC), sont retirés à la préparation (`preparer_jeux.py`, voir `documentation/tirs-pluie-kwata/jeux-importes.md`), comme les fuites connues ; un même son réencodé avec perte (MP3 republié d'un site à l'autre) n'est pas détecté, et peut être appris dans un jeu et noté dans un autre.
- Savane : trois armes tirées dans le même enregistrement, pris à deux distances à la fois ; la base compte donc plusieurs fois les mêmes coups. L'intervalle tire ses vrais points entiers. Deux séances de tir disent pourtant très peu d'une troisième : aucun intervalle n'est donné pour la savane seule.
- Les lignes « CV par point » viennent de plis faits avec les anciens noms : le même tir de savane y est des deux côtés d'un pli, et leur AP y est trop belle. Pour la logistique sur Perch 2.0, elle passe de 0,95 à 0,74 en savane quand les points sont corrigés (`documentation/tirs-pluie-kwata/jeux-importes.md`) ; les deux têtes BirdNET n'ont pas été recalculées. Les lignes « jeu tenu à l'écart » et « sans entraînement » ne dépendent pas de ces plis.
