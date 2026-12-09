# Comparaison des concurrents de Gunshot sur ses jeux annotés

Généré le 09/12/2026 par `uv run python scripts/tirs_pluie_kwata/comparer.py --detecteur Gunshot` (ne pas éditer). Vérité : les annotations des jeux publics importées dans la base de Gunshot (cible `coup_de_feu`), jamais celles de nos sites. AP = précision moyenne (aire sous la courbe précision-rappel) : aucune notion de seuil, elle résume le classement des scores ; une AP se compare à la part de positifs (ce qu'obtiendrait un tirage au hasard). Unité commune : le fichier (score = maximum de ses fenêtres), 11452 fichiers notés par tous les concurrents, dont 1088 positifs (10%), 552 points, 4 jeux.

**Réserve générale** : ces jeux ne sont pas nos sites. Aucune tête n'est encore évaluée en validation croisée par point (`uv run python scripts/lancer.py Gunshot <encodeur> logistic`, puis relancer ce script). La colonne « jeu tenu à l'écart » est la mesure hors site. Le vrai juge reste les files d'écoute de nos sites (`annotations/projets/`), une fois écoutées.

## Résumé

| concurrent | évaluation | AP fichiers [IC 95 %] | AP fenêtres natives (fenêtres) | fausses alarmes à rappel 0,9 (fichiers) |
|---|---|---|---|---|
| Perch 2.0, logit Gunshot_and_gunfire (sans entraînement) | sortie du modèle telle quelle | 0,66 [0,52 ; 0,76] | 0,66 (11 460) | 2502 (24,1%) |
| Perch 2.0, max de Gunshot_and_gunfire, Explosion (sans entraînement) | combinaison de sorties du modèle, sans entraînement | 0,63 [0,50 ; 0,73] | 0,63 (11 460) | 2669 (25,8%) |
| BirdNET 3.0.1 + logistic (jeu tenu à l'écart) | logistique entraînée sur les autres jeux (4 plis, un par jeu) | 0,61 [0,39 ; 0,76] | 0,57 (19 772) | 7528 (72,6%) |
| BirdNET 2.4 + logistic (jeu tenu à l'écart) | logistique entraînée sur les autres jeux (4 plis, un par jeu) | 0,38 [0,24 ; 0,52] | 0,35 (19 772) | 5592 (54,0%) |
| Perch 2.0 + logistic (jeu tenu à l'écart) | logistique entraînée sur les autres jeux (4 plis, un par jeu) | 0,38 [0,22 ; 0,54] | 0,38 (11 460) | 6572 (63,4%) |

Intervalle : tirage avec remise des 552 points, 1000 tirages ; « — » quand l'AP n'est pas définie (une seule classe). Les fenêtres natives ne se comparent pas d'un encodeur à l'autre (durées différentes).

## AP par jeu (fichiers)

Chaque jeu seul : « — » s'il n'a que des positifs ou que des négatifs.

| concurrent | albufera | belize | savane | vietnam |
|---|---|---|---|---|
| fichiers (positifs) | 226 (55) | 8216 (746) | 2316 (200) | 694 (87) |
| Perch 2.0, logit Gunshot_and_gunfire (sans entraînement) | 0,55 | 0,62 | 0,91 | 1,00 |
| Perch 2.0, max de Gunshot_and_gunfire, Explosion (sans entraînement) | 0,58 | 0,64 | 0,84 | 0,99 |
| BirdNET 3.0.1 + logistic (jeu tenu à l'écart) | 0,22 | 0,73 | 0,61 | 0,57 |
| BirdNET 2.4 + logistic (jeu tenu à l'écart) | 0,40 | 0,39 | 0,80 | 0,90 |
| Perch 2.0 + logistic (jeu tenu à l'écart) | 0,37 | 0,43 | 0,57 | 0,86 |

## Fausses alarmes à rappel égal (fichiers)

Pour chaque concurrent, seuil qui trouve la part indiquée des 1088 fichiers positifs, puis nombre de fichiers négatifs (10364) au-dessus.

| concurrent | 0,50 | 0,80 | 0,90 | 0,95 | 1,00 |
|---|---|---|---|---|---|
| Perch 2.0, logit Gunshot_and_gunfire (sans entraînement) | 288 (2,8%) | 1345 (13,0%) | 2502 (24,1%) | 3703 (35,7%) | 9761 (94,2%) |
| Perch 2.0, max de Gunshot_and_gunfire, Explosion (sans entraînement) | 317 (3,1%) | 1656 (16,0%) | 2669 (25,8%) | 4056 (39,1%) | 8699 (83,9%) |
| BirdNET 3.0.1 + logistic (jeu tenu à l'écart) | 209 (2,0%) | 2050 (19,8%) | 7528 (72,6%) | 9044 (87,3%) | 10364 (100,0%) |
| BirdNET 2.4 + logistic (jeu tenu à l'écart) | 887 (8,6%) | 3002 (29,0%) | 5592 (54,0%) | 9557 (92,2%) | 10349 (99,9%) |
| Perch 2.0 + logistic (jeu tenu à l'écart) | 815 (7,9%) | 3331 (32,1%) | 6572 (63,4%) | 9066 (87,5%) | 10316 (99,5%) |

## Limites

- Les jeux publics ne ressemblent pas à nos enregistrements (micros, distances, forêt) : un bon classement ici ne promet rien sur nos sites.
- Le seuil des fausses alarmes est lu sur les données évaluées : il compare les concurrents, il ne se déploie pas.
- Perch 2.0 a appris sur xeno-canto, iNaturalist, le Tierstimmenarchiv et FSD50K (`protocole.md`) : aucun jeu de Gunshot n'en vient, à notre connaissance.
- Les doublons entre jeux et les fuites connues sont traités à la préparation (`preparer_jeux.py`, voir `documentation/tirs-pluie-kwata/jeux-importes.md`).
