# Comparaison des concurrents de Rain sur ses jeux annotés

Généré le 09/12/2026 par `uv run python scripts/tirs_pluie_kwata/comparer.py --detecteur Rain` (ne pas éditer). Vérité : les annotations des jeux publics importées dans la base de Rain (cible `pluie`), jamais celles de nos sites. AP = précision moyenne (aire sous la courbe précision-rappel) : aucune notion de seuil, elle résume le classement des scores ; une AP se compare à la part de positifs (ce qu'obtiendrait un tirage au hasard). Unité commune : le fichier (score = maximum de ses fenêtres), 7799 fichiers notés par tous les concurrents, dont 4076 positifs (52%), 117 points, 7 jeux.

**Réserve générale** : ces jeux ne sont pas nos sites. Aucune tête n'est encore évaluée en validation croisée par point (`uv run python scripts/lancer.py Rain <encodeur> logistic`, puis relancer ce script). La colonne « jeu tenu à l'écart » est la mesure hors site. Le vrai juge reste les files d'écoute de nos sites (`annotations/projets/`), une fois écoutées.

## Résumé

| concurrent | évaluation | AP fichiers [IC 95 %] | AP fenêtres natives (fenêtres) | fausses alarmes à rappel 0,9 (fichiers) |
|---|---|---|---|---|
| Perch 2.0 + logistic (jeu tenu à l'écart) | logistique entraînée sur les autres jeux (7 plis, un par jeu) | 0,97 [0,92 ; 0,99] | 0,99 (26 103) | 439 (11,8%) |
| Perch 2.0, logit Rain (sans entraînement) | sortie du modèle telle quelle | 0,96 [0,92 ; 0,99] | 0,99 (26 103) | 364 (9,8%) |
| BirdNET 3.0.1 + logistic (jeu tenu à l'écart) | logistique entraînée sur les autres jeux (7 plis, un par jeu) | 0,94 [0,87 ; 0,98] | 0,96 (50 708) | 1667 (44,8%) |
| BirdNET 2.4 + logistic (jeu tenu à l'écart) | logistique entraînée sur les autres jeux (7 plis, un par jeu) | 0,93 [0,84 ; 0,98] | 0,96 (50 708) | 2689 (72,2%) |
| Perch 2.0, différence de Rain, Stream (sans entraînement) | combinaison de sorties du modèle, sans entraînement | 0,53 [0,38 ; 0,69] | 0,60 (26 103) | 3049 (81,9%) |

Intervalle : tirage avec remise des 117 points, 1000 tirages ; « — » quand l'AP n'est pas définie (une seule classe). Les fenêtres natives ne se comparent pas d'un encodeur à l'autre (durées différentes).

## AP par jeu (fichiers)

Chaque jeu seul : « — » s'il n'a que des positifs ou que des négatifs.

| concurrent | beambient | edansa | esc50 | hardrain-bresil | hardrain-java | htsforest | xavier2024 |
|---|---|---|---|---|---|---|---|
| fichiers (positifs) | 1196 (408) | 1368 (705) | 360 (40) | 1921 (1421) | 2000 (1500) | 951 (0) | 3 (2) |
| Perch 2.0 + logistic (jeu tenu à l'écart) | 1,00 | 0,90 | 0,31 | 1,00 | 1,00 | — | 1,00 |
| Perch 2.0, logit Rain (sans entraînement) | 0,98 | 0,75 | 0,34 | 1,00 | 1,00 | — | 1,00 |
| BirdNET 3.0.1 + logistic (jeu tenu à l'écart) | 0,99 | 0,88 | 0,54 | 1,00 | 1,00 | — | 1,00 |
| BirdNET 2.4 + logistic (jeu tenu à l'écart) | 0,99 | 0,82 | 0,24 | 1,00 | 1,00 | — | 0,83 |
| Perch 2.0, différence de Rain, Stream (sans entraînement) | 0,31 | 0,48 | 0,12 | 0,67 | 0,70 | — | 1,00 |

## Fausses alarmes à rappel égal (fichiers)

Pour chaque concurrent, seuil qui trouve la part indiquée des 4076 fichiers positifs, puis nombre de fichiers négatifs (3723) au-dessus.

| concurrent | 0,50 | 0,80 | 0,90 | 0,95 | 1,00 |
|---|---|---|---|---|---|
| Perch 2.0 + logistic (jeu tenu à l'écart) | 8 (0,2%) | 51 (1,4%) | 439 (11,8%) | 1228 (33,0%) | 3491 (93,8%) |
| Perch 2.0, logit Rain (sans entraînement) | 28 (0,8%) | 168 (4,5%) | 364 (9,8%) | 601 (16,1%) | 2826 (75,9%) |
| BirdNET 3.0.1 + logistic (jeu tenu à l'écart) | 1 (0,0%) | 171 (4,6%) | 1667 (44,8%) | 2881 (77,4%) | 3662 (98,4%) |
| BirdNET 2.4 + logistic (jeu tenu à l'écart) | 2 (0,1%) | 29 (0,8%) | 2689 (72,2%) | 3135 (84,2%) | 3682 (98,9%) |
| Perch 2.0, différence de Rain, Stream (sans entraînement) | 1530 (41,1%) | 2539 (68,2%) | 3049 (81,9%) | 3384 (90,9%) | 3711 (99,7%) |

## Limites

- Les jeux publics ne ressemblent pas à nos enregistrements (micros, distances, forêt) : un bon classement ici ne promet rien sur nos sites.
- Le seuil des fausses alarmes est lu sur les données évaluées : il compare les concurrents, il ne se déploie pas.
- Perch 2.0 a appris sur xeno-canto, iNaturalist, le Tierstimmenarchiv et FSD50K (`protocole.md`) : sur les jeux qui en viennent (ESC-50, tiré de Freesound comme FSD50K), ses logits et ses embeddings ont pu entendre ces enregistrements mêmes, et sont optimistes.
- Les doublons entre jeux et les fuites connues sont traités à la préparation (`preparer_jeux.py`, voir `documentation/tirs-pluie-kwata/jeux-importes.md`).
