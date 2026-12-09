# Essai : A. blanci sur un petit lot

Premier essai réel de la chaîne, de bout en bout, sur un seul détecteur et un petit lot de vrais enregistrements (DECISIONS n° 226). La cible est celle de Blanci (Anomaloglossus blanci, code `blanci` : `cibles.yaml` est une copie de `Blanci/cibles.yaml`), mais Essai est un détecteur du template comme les autres : sa base, ses stocks, ses têtes et ses rapports sont sous `data/` de ce dossier, jamais ceux d'A. blanci. On peut tout effacer et recommencer sans risque pour Blanci.

## Le lot

- `audio/` : 120 enregistrements de 2 min des Song Meter de l'ONF (2,68 Go), jeux 2023 et 2026, rangés `audio/<jeu>/<site>/<micro>/`. 60 « positifs » ont au moins une fenêtre valable `blanci` ou `blanci_chorus` tracée par Léonard, 60 « négatifs » ont été écoutés sans aucun A. blanci (pas même douteux). Chaque groupe est réparti entre les huit sites à tour de rôle ; les positifs viennent surtout de Kaw, Mataroni, Molokoï et Trésor (14 à 15 chacun), où Léonard en a trouvé.
- `annotations_recues/Léonard_reponses.json` : le fichier de réponses du poste de Léonard, réduit à ces 120 enregistrements (254 extraits écoutés), importé par le clic 1.
- `tirage_essai.csv` : la liste du lot, avec le statut, les étiquettes vues et le chemin d'origine de chaque enregistrement.

Le tout vient de `scripts/essai/preparer_essai.py` (graine 20261207, rejouable), qui lit la base réelle en lecture seule et les disques du stage sans y écrire.

## Réglages (`detecteur.yaml`)

Ceux de Blanci, avec leurs sources (pistes par micro, heure de Guyane, horloge du Molokoï, signal d'A. blanci, heures de pic, patrons d'activité, agrégation), sauf :

- identifiant d'un enregistrement : son nom de fichier (`recorder.recording_id: name`, comme Blanci, pas le chemin comme les autres détecteurs), pour que les réponses de Léonard retrouvent leurs enregistrements ;
- pas de relevés déclarés ni de règle de repli des 7 jours : le lot est tiré sur deux ans, les trous entre deux fichiers d'un micro y sont la règle ;
- fusion avec le traitement du signal : celle du générique (aval, persistance), pas celle de Blanci (parallèle, rythme) ;
- un seul encodeur, BirdNET 2.4 (celui de Blancibird V0), dont les poids sont déjà sur le PC (`local.yaml`, ignoré par git) ;
- têtes comparées : la liste par défaut de `kit essai heads`, la même que le benchmark de Blanci, pour comparer l'essai à son rapport.

## Faire l'essai

Double-cliquer, dans l'ordre :

1. `1_inventaire_qc` : inventaire des 120 fichiers, import des réponses de Léonard, contrôle qualité. À lire : `data/reports/inventaire.md`, et dans la console le bilan de l'import (254 extraits attendus, aucun « sur des enregistrements absents »).
2. `2_encodage_tetes` : encodage BirdNET 2.4 des fenêtres annotées, benchmark des têtes, entraînement de la logistique. À lire : `data/reports/pipeline.md` et le rapport des têtes.
3. `3_scores` : encodage du reste du lot, scores, points classés, courbes d'activité.
4. `4_annoter` : le poste d'annotation sur Essai (projet à part de celui de Blanci).
5. `5_visualiser` : le tableau de bord des encodeurs et des têtes, dans le navigateur (lecture seule).

Chaque passage s'écrit dans `data/reports/pipeline.md`. En ligne de commande : `uv run kit essai pipeline` (forme `kit <détecteur> <commande>`, DECISIONS n° 224).
 Pour recommencer de zéro : supprimer `data/` et `annotations/` de ce dossier.

## Limites

- 120 enregistrements sont un essai de la chaîne, pas un jeu d'évaluation : les métriques du clic 2 ont des intervalles de confiance larges, et ne se comparent pas à celles de Blanci comme une mesure de performance.
- La plupart des extraits annotés couvrent 30 s d'un enregistrement de 2 min : le reste n'a pas été écouté, et le clic 2 ne s'en sert pas (n° 231 : seulement des fenêtres écoutées).
- Les positifs viennent de quatre sites sur huit : une tête entraînée ici apprend aussi le site.
- Le seuil de la tête : plancher 0,1 (`decision.min_precision`, celui de Blanci, fait pour une cible rare). Le lot est enrichi (55 % des enregistrements, 20 % des fenêtres du jeu annoté sont positifs) : 0,1 n'y trie rien, le seuil retenu était le plus bas et le clic 3 classait positifs les 112 enregistrements. Depuis le n° 229, le plancher est relevé à ≈ 0,33, précision d'un seuil de rapport de vraisemblance 2 (`config/README.md`, section `decision`). Vérifié sur une copie de ce dossier : seuil −1,36 au lieu de −4,66, rappel hors-fold 0,69 [0,54 ; 0,87], précision 0,33 [0,29 ; 0,38] ; au clic 3, des 52 enregistrements écoutés sans A. blanci, 33 restent positifs, 9 deviennent suspects et 10 négatifs (avant : 52 positifs) ; les 60 avec un chant restent positifs. Le seuil reste peu sélectif : un plancher plus haut se met dans `detecteur.yaml` (`decision: {min_precision: 0.5}`).

## Essai du 07/12/2026 (sur une copie de ce dossier)

- Clic 1 : 26 s. 120 inventoriés, 254 extraits et 283 fenêtres importés, 8 écartés (6 de durée anormale, 7 étouffés à l'écoute, en partie les mêmes).
- Clic 2 : 14,6 min. 112 encodés par BirdNET 2.4 (8 848 fenêtres, 5,7 min), benchmark des 13 têtes (prototype en tête, AP 0,897 [0,779 ; 0,949] ; logistique 0,837 [0,653 ; 0,914]), logistique entraînée sur 60 positifs et 50 négatifs.
- Clic 3 : 1 s. 8 848 fenêtres scorées ; 112 enregistrements positifs (voir le seuil ci-dessus).
