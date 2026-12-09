# Comparaison des concurrents de Kwata sur ses jeux annotés

Généré le 09/12/2026 par `uv run python scripts/tirs_pluie_kwata/comparer.py --detecteur Kwata` (ne pas éditer). Vérité : les annotations des jeux publics importées dans la base de Kwata (cible `kwata`), jamais celles de nos sites. AP = précision moyenne (aire sous la courbe précision-rappel) : aucune notion de seuil, elle résume le classement des scores ; une AP se compare à la part de positifs (ce qu'obtiendrait un tirage au hasard). Unité commune : le fichier (score = maximum de ses fenêtres), 140 fichiers notés par tous les concurrents, dont 43 positifs (31%), 83 points, 4 jeux.

**Réserve générale** : ces jeux ne sont pas nos sites. Aucune tête n'est encore évaluée en validation croisée par point (`uv run python scripts/lancer.py Kwata <encodeur> logistic`, puis relancer ce script). La colonne « jeu tenu à l'écart » est la mesure hors site. Le vrai juge reste les files d'écoute de nos sites (`annotations/projets/`), une fois écoutées.

## Résumé

| concurrent | évaluation | AP fichiers [IC 95 %] | AP fenêtres natives (fenêtres) | fausses alarmes à rappel 0,9 (fichiers) |
|---|---|---|---|---|
| Perch 2.0, max de Ateles paniscus, Ateles belzebuth, Ateles chamek, Ateles fusciceps, Ateles geoffroyi, Ateles marginatus (sans entraînement) | combinaison de sorties du modèle, sans entraînement | 0,64 [0,43 ; 0,78] | 0,54 (10 807) | 61 (62,9%) |
| Perch 2.0 + logistic (jeu tenu à l'écart) | logistique entraînée sur les autres jeux (4 plis, un par jeu) | 0,56 [0,36 ; 0,73] | 0,52 (10 807) | 81 (83,5%) |
| BirdNET 3.0.1 + logistic (jeu tenu à l'écart) | logistique entraînée sur les autres jeux (4 plis, un par jeu) | 0,46 [0,27 ; 0,66] | 0,39 (18 056) | 76 (78,4%) |
| Perch 2.0, logit Ateles paniscus (sans entraînement) | sortie du modèle telle quelle | 0,41 [0,25 ; 0,58] | 0,30 (10 807) | 76 (78,4%) |
| BirdNET 2.4 + logistic (jeu tenu à l'écart) | logistique entraînée sur les autres jeux (4 plis, un par jeu) | 0,41 [0,23 ; 0,63] | 0,26 (18 056) | 91 (93,8%) |

Intervalle : tirage avec remise des 83 points, 1000 tirages ; « — » quand l'AP n'est pas définie (une seule classe). Les fenêtres natives ne se comparent pas d'un encodeur à l'autre (durées différentes).

## AP par jeu (fichiers)

Chaque jeu seul : « — » s'il n'a que des positifs ou que des négatifs.

| concurrent | inaturalist | observation-org | sauim | tierstimmenarchiv |
|---|---|---|---|---|
| fichiers (positifs) | 55 (21) | 3 (0) | 10 (0) | 72 (22) |
| Perch 2.0, max de Ateles paniscus, Ateles belzebuth, Ateles chamek, Ateles fusciceps, Ateles geoffroyi, Ateles marginatus (sans entraînement) | 0,85 | — | — | 0,76 |
| Perch 2.0 + logistic (jeu tenu à l'écart) | 0,71 | — | — | 0,65 |
| BirdNET 3.0.1 + logistic (jeu tenu à l'écart) | 0,78 | — | — | 0,53 |
| Perch 2.0, logit Ateles paniscus (sans entraînement) | 0,67 | — | — | 0,35 |
| BirdNET 2.4 + logistic (jeu tenu à l'écart) | 0,52 | — | — | 0,48 |

## Fausses alarmes à rappel égal (fichiers)

Pour chaque concurrent, seuil qui trouve la part indiquée des 43 fichiers positifs, puis nombre de fichiers négatifs (97) au-dessus.

| concurrent | 0,50 | 0,80 | 0,90 | 0,95 | 1,00 |
|---|---|---|---|---|---|
| Perch 2.0, max de Ateles paniscus, Ateles belzebuth, Ateles chamek, Ateles fusciceps, Ateles geoffroyi, Ateles marginatus (sans entraînement) | 12 (12,4%) | 54 (55,7%) | 61 (62,9%) | 63 (64,9%) | 86 (88,7%) |
| Perch 2.0 + logistic (jeu tenu à l'écart) | 18 (18,6%) | 75 (77,3%) | 81 (83,5%) | 92 (94,8%) | 95 (97,9%) |
| BirdNET 3.0.1 + logistic (jeu tenu à l'écart) | 35 (36,1%) | 66 (68,0%) | 76 (78,4%) | 92 (94,8%) | 97 (100,0%) |
| Perch 2.0, logit Ateles paniscus (sans entraînement) | 31 (32,0%) | 66 (68,0%) | 76 (78,4%) | 86 (88,7%) | 96 (99,0%) |
| BirdNET 2.4 + logistic (jeu tenu à l'écart) | 35 (36,1%) | 84 (86,6%) | 91 (93,8%) | 94 (96,9%) | 95 (97,9%) |

## Limites

- Les jeux publics ne ressemblent pas à nos enregistrements (micros, distances, forêt) : un bon classement ici ne promet rien sur nos sites.
- Le seuil des fausses alarmes est lu sur les données évaluées : il compare les concurrents, il ne se déploie pas.
- Perch 2.0 a appris sur xeno-canto, iNaturalist, le Tierstimmenarchiv et FSD50K (`protocole.md`) : sur les jeux qui en viennent (iNaturalist, Tierstimmenarchiv), ses logits et ses embeddings ont pu entendre ces enregistrements mêmes, et sont optimistes.
- Les doublons entre jeux et les fuites connues sont traités à la préparation (`preparer_jeux.py`, voir `documentation/tirs-pluie-kwata/jeux-importes.md`).
