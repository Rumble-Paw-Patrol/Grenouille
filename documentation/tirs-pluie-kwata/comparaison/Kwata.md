# Comparaison des concurrents de Kwata sur ses jeux annotés

Généré le 11/12/2026 par `uv run python scripts/tirs_pluie_kwata/comparer.py --detecteur kwata` (ne pas éditer). Vérité : les annotations des jeux publics importées dans la base de Kwata (cible `kwata`), jamais celles de nos sites. AP = précision moyenne (aire sous la courbe précision-rappel) : aucune notion de seuil, elle résume le classement des scores ; une AP se compare au niveau du hasard (colonne « hasard » : l'AP du même concurrent quand ses scores de fenêtres sont permutés), qui s'écarte de la part de positifs quand positifs et négatifs n'ont pas le même nombre de fenêtres par fichier (plus haut si les positifs en ont plus, plus bas sinon). Unité commune : le fichier (score = maximum de ses fenêtres), 140 fichiers notés par tous les concurrents, dont 43 positifs (31 %), 83 points, 4 jeux, dont 2 évaluables seuls (les deux classes).

**Réserve générale** : ces jeux ne sont pas nos sites. La validation croisée par point garde des points du même jeu de part et d'autre (même lieu, même équipe, même protocole) : elle est optimiste. La colonne « jeu tenu à l'écart » est la mesure hors site. Le vrai juge reste les files d'écoute de nos sites (`annotations/projets/`), une fois écoutées.

## Résumé

Classé par AP moyenne par jeu : chaque jeu évaluable compte autant, et les scores d'un jeu ne sont jamais classés avec ceux d'un autre. C'est la seule colonne comparable entre tous les concurrents : l'AP fichiers met bout à bout des scores de modèles différents quand le concurrent en a un par pli.

| concurrent | évaluation | AP fichiers [IC 95 %] | hasard | AP moyenne par jeu [IC 95 %] (jeux) | AP fenêtres natives (fenêtres) | fausses alarmes à rappel 0,9 (fichiers) |
|---|---|---|---|---|---|---|
| Perch 2.0, max de Ateles paniscus, Ateles belzebuth, Ateles chamek, Ateles fusciceps, Ateles geoffroyi, Ateles marginatus (sans entraînement) | combinaison de sorties du modèle, sans entraînement ; stock `perch_v2-bacpipe1.3.5` | 0,64 [0,43 ; 0,78] | 0,24 | 0,81 [— ; —] (2) | 0,54 (10 807) | 61 (62,9 %) |
| Perch 2.0 + logistic (CV par point) | tête du benchmark du clic 2, scores hors pli (5 plis groupés par point) ; stock `perch_v2-bacpipe1.3.5` | 0,74 [0,56 ; 0,87] | 0,25 | 0,79 [— ; —] (2) | 0,68 (10 807) | 65 (67,0 %) |
| BirdNET 3.0.1 + logistic (CV par point) | tête du benchmark du clic 2, scores hors pli (5 plis groupés par point) ; stock `birdnet_v3_0-3.0.1` | 0,69 [0,51 ; 0,84] | 0,25 | 0,79 [— ; —] (2) | 0,51 (18 056) | 58 (59,8 %) |
| BirdNET 2.4 + logistic (CV par point) | tête du benchmark du clic 2, scores hors pli (5 plis groupés par point) ; stock `birdnet-bacpipe1.3.5` | 0,66 [0,45 ; 0,82] | 0,25 | 0,72 [— ; —] (2) | 0,43 (18 056) | 71 (73,2 %) |
| Perch 2.0 + logistic (jeu tenu à l'écart) | logistique entraînée sur les autres jeux (4 plis, un par jeu), chaque pli recalibré (Platt) avant la mise bout à bout ; stock `perch_v2-bacpipe1.3.5` | 0,57 [0,38 ; 0,73] | 0,24 | 0,68 [— ; —] (2) | 0,54 (10 807) | 82 (84,5 %) |
| BirdNET 3.0.1 + logistic (jeu tenu à l'écart) | logistique entraînée sur les autres jeux (4 plis, un par jeu), chaque pli recalibré (Platt) avant la mise bout à bout ; stock `birdnet_v3_0-3.0.1` | 0,48 [0,30 ; 0,67] | 0,25 | 0,65 [— ; —] (2) | 0,41 (18 056) | 77 (79,4 %) |
| Perch 2.0, logit Ateles paniscus (sans entraînement) | sortie du modèle telle quelle ; stock `perch_v2-bacpipe1.3.5` | 0,41 [0,26 ; 0,59] | 0,24 | 0,51 [— ; —] (2) | 0,30 (10 807) | 76 (78,4 %) |
| BirdNET 2.4 + logistic (jeu tenu à l'écart) | logistique entraînée sur les autres jeux (4 plis, un par jeu), chaque pli recalibré (Platt) avant la mise bout à bout ; stock `birdnet-bacpipe1.3.5` | 0,43 [0,25 ; 0,63] | 0,24 | 0,50 [— ; —] (2) | 0,32 (18 056) | 91 (93,8 %) |

Intervalle de l'AP fichiers : tirage avec remise des 83 points, 1 000 tirages. Intervalle de l'AP moyenne par jeu : tirage avec remise des jeux évaluables, « — » sous 5 jeux. Hasard : moyenne de 200 permutations. « — » quand l'AP n'est pas définie (une seule classe). Les fenêtres natives ne se comparent pas d'un encodeur à l'autre (durées différentes).

## AP par jeu (fichiers)

Chaque jeu seul, et entre parenthèses le niveau du hasard du concurrent sur ce jeu : « — » s'il n'a que des positifs ou que des négatifs.

| concurrent | inaturalist | observation-org | sauim | tierstimmenarchiv |
|---|---|---|---|---|
| fichiers (positifs) | 55 (21) | 3 (0) | 10 (0) | 72 (22) |
| Perch 2.0, max de Ateles paniscus, Ateles belzebuth, Ateles chamek, Ateles fusciceps, Ateles geoffroyi, Ateles marginatus (sans entraînement) | 0,85 (0,30) | — | — | 0,76 (0,32) |
| Perch 2.0 + logistic (CV par point) | 0,79 (0,30) | — | — | 0,80 (0,33) |
| BirdNET 3.0.1 + logistic (CV par point) | 0,81 (0,30) | — | — | 0,76 (0,33) |
| BirdNET 2.4 + logistic (CV par point) | 0,67 (0,30) | — | — | 0,78 (0,32) |
| Perch 2.0 + logistic (jeu tenu à l'écart) | 0,71 (0,30) | — | — | 0,65 (0,32) |
| BirdNET 3.0.1 + logistic (jeu tenu à l'écart) | 0,78 (0,30) | — | — | 0,53 (0,32) |
| Perch 2.0, logit Ateles paniscus (sans entraînement) | 0,67 (0,30) | — | — | 0,35 (0,31) |
| BirdNET 2.4 + logistic (jeu tenu à l'écart) | 0,52 (0,30) | — | — | 0,48 (0,32) |

## Fausses alarmes à rappel égal (fichiers)

Pour chaque concurrent, seuil qui trouve la part indiquée des 43 fichiers positifs, puis nombre de fichiers négatifs (97) au-dessus.

| concurrent | 0,50 | 0,80 | 0,90 | 0,95 | 1,00 |
|---|---|---|---|---|---|
| Perch 2.0, max de Ateles paniscus, Ateles belzebuth, Ateles chamek, Ateles fusciceps, Ateles geoffroyi, Ateles marginatus (sans entraînement) | 12 (12,4 %) | 54 (55,7 %) | 61 (62,9 %) | 63 (64,9 %) | 86 (88,7 %) |
| Perch 2.0 + logistic (CV par point) | 2 (2,1 %) | 40 (41,2 %) | 65 (67,0 %) | 71 (73,2 %) | 76 (78,4 %) |
| BirdNET 3.0.1 + logistic (CV par point) | 8 (8,2 %) | 43 (44,3 %) | 58 (59,8 %) | 72 (74,2 %) | 93 (95,9 %) |
| BirdNET 2.4 + logistic (CV par point) | 8 (8,2 %) | 58 (59,8 %) | 71 (73,2 %) | 86 (88,7 %) | 91 (93,8 %) |
| Perch 2.0 + logistic (jeu tenu à l'écart) | 16 (16,5 %) | 76 (78,4 %) | 82 (84,5 %) | 92 (94,8 %) | 95 (97,9 %) |
| BirdNET 3.0.1 + logistic (jeu tenu à l'écart) | 27 (27,8 %) | 66 (68,0 %) | 77 (79,4 %) | 92 (94,8 %) | 97 (100,0 %) |
| Perch 2.0, logit Ateles paniscus (sans entraînement) | 31 (32,0 %) | 66 (68,0 %) | 76 (78,4 %) | 86 (88,7 %) | 96 (99,0 %) |
| BirdNET 2.4 + logistic (jeu tenu à l'écart) | 28 (28,9 %) | 84 (86,6 %) | 91 (93,8 %) | 94 (96,9 %) | 95 (97,9 %) |

## Limites

- Les jeux publics ne ressemblent pas à nos enregistrements (micros, distances, forêt) : un bon classement ici ne promet rien sur nos sites.
- Le seuil des fausses alarmes est lu sur les données évaluées : il compare les concurrents, il ne se déploie pas.
- Perch 2.0 a appris sur xeno-canto, iNaturalist, le Tierstimmenarchiv et FSD50K (`protocole.md`) : sur les jeux qui en viennent (inaturalist, tierstimmenarchiv), ses logits et ses embeddings ont pu entendre ces enregistrements mêmes, et sont optimistes.
- Les doublons entre jeux et les fuites connues sont traités à la préparation (`preparer_jeux.py`, voir `documentation/tirs-pluie-kwata/jeux-importes.md`).
