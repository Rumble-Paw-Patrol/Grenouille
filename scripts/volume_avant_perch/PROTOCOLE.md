# Ramener chaque fenêtre au même volume avant Perch : protocole

Écrit le 2 janvier 2027, avant d'encoder la moindre fenêtre ramenée à un autre niveau. Un changement de règle après les premiers résultats se note à la fin, avec sa raison.

## La question

`scripts/robustesse_enregistreur/RAPPORT.md` montre que le volume d'un enregistreur déplace les notes de Perch 2.0. Si chaque fenêtre de 5 s est ramenée à un même niveau avant Perch, le seuil devient-il plus stable, sans abîmer le tri et sans changer un silence en tir ou en pluie ?

## Ce qui est déjà fait aujourd'hui, lu dans le code

- **Le kit ne touche pas au volume** : `kit/embedding/` coupe la fenêtre, la passe à 32 kHz et la donne au modèle. bacpipe 1.3.5 non plus : la fonction `preprocess` de son module `perch_v2.py` rend le son tel quel.
- **Le modèle n'est pas indifférent au volume** : à −20 dB, la note médiane des tirs baisse de 1 point (rapport cité).
- **Le code des auteurs, lui, ramène la crête.** Dans perch-hoplite (Google), `TaxonomyModelTF` retire la moyenne de chaque fenêtre de 5 s et met sa crête à 0,25, soit −12 dB sous la pleine échelle ; la méthode qui charge Perch 2.0 pose ce même réglage. Pages lues le 2 janvier 2027, à travers un outil qui résume la page : [taxonomy_model_tf.py](https://github.com/google-research/perch-hoplite/blob/main/perch_hoplite/zoo/taxonomy_model_tf.py), [zoo_interface.py](https://github.com/google-research/perch-hoplite/blob/main/perch_hoplite/zoo/zoo_interface.py). Ce n'est donc pas déjà fait chez nous, et l'étude a un sens.

## Les façons comparées

Toutes s'appliquent à la fenêtre de 5 s à 32 kHz, juste avant Perch ; sauf « rien », toutes retirent d'abord la moyenne du son (pas des zéros qui complètent un fichier court, ce que le code des auteurs ferait). Le son est en nombres à virgule : rien n'est coupé à la pleine échelle.

| Nom | Ce qu'on fait |
|---|---|
| rien | le kit d'aujourd'hui |
| crête | plus forte valeur absolue à 0,25 (recette des auteurs) |
| crête, 20 dB au plus | la même, mais le son n'est jamais monté de plus de 20 dB |
| valeur efficace | valeur efficace à −26 dB sous la pleine échelle |
| fond | niveau médian des blocs de 50 ms (le quantile à 50 %) à −40 dB |

Les niveaux visés sont fixés d'avance : −12 dB de crête chez les auteurs, et à peu près 14 dB de moins pour la valeur efficace, 28 dB de moins pour le fond. La valeur efficace et le fond se mesurent sur les blocs de 50 ms qui ne sont pas muets, parce que beaucoup de fichiers courts sont complétés par des zéros. Une fenêtre toute muette n'est pas changée.

## Les sons

- **Jeux publics** : les 523 sons de l'étude citée (240 pour les tirs, 180 pour la pluie, 103 pour les atèles), même fenêtre. Étiquettes de leurs auteurs, dernière version, intervalle encore valable, douteux exclus. Aucun ne vient de nos sites.
- **Altérations**, importées de la même étude : niveau −20 dB, niveau +12 dB coupé à la pleine échelle, saturation de 6 et de 20 dB. Le niveau −12 dB et les deux écrêtages ne sont pas encodés : une fois le volume ramené, ils redonnent l'original ou la saturation, à l'arrondi sur 16 bits près, et on le vérifie sur le son lui-même. Les notes de « rien » sont celles déjà calculées.
- **Fonds de nos sites** : les 158 fenêtres déjà choisies par `scripts/injection_fond_guyane/` et 150 autres tirées au hasard dans son fond de référence, 50 par point d'écoute. Le lot test_v1 et les points d'écoute de test en ont été écartés avant toute lecture. Personne n'y a cherché de tir ni de pluie : on compte des fenêtres **signalées**, pas des fausses alertes.
- **Silences fabriqués** : 20 fenêtres du bruit propre d'un Song Meter Mini 2, 20 d'un AudioMoth, 20 du seul arrondi sur 16 bits. Là, il n'y a ni tir ni pluie : tout signalement est faux.

## Les mesures

La note est la sortie de Perch sans entraînement. Le seuil de chaque façon est réglé pareil : il laisse passer 5 % des sons d'origine sans la cible des autres publications du même échantillon. Il est donc refait pour chaque façon, sur peu de sons (30 à 90) : il ne se compare pas à celui du rapport cité.

1. **Stabilité** : part des sons qui changent de côté du seuil, moyenne des deux classes, des jeux et des quatre altérations.
2. **Tri** : AP par jeu sur les sons d'origine, puis moyenne simple des jeux. Chaque jeu est tenu à l'écart au sens où Perch n'y est pas entraîné par nous, et le seuil vient des autres jeux.
3. **Risque** : part des fonds de nos sites et des silences fabriqués qui passent le seuil (celui des sons sans la cible de tous les jeux).
4. **Décrit, sans règle** : rappel et fausses alertes dans chaque jeu avec le seuil des autres ; lien (Spearman) entre la note de pluie et le niveau du son parmi les sons de pluie ; AP du gain appliqué seul.

Intervalles à 95 % : 10 000 tirages avec remise des points d'écoute, par jeu et par classe (des fichiers quand il y a moins de cinq points, intervalle alors trop étroit) ; pour les fonds, des blocs point × mois. Le seuil reste fixe pendant les tirages.

## Les règles de conclusion, par cible

- **R1, plus stable** : la part renversée baisse par rapport à « rien », p < 0,05 après correction de Holm sur les quatre façons.
- **R2, tri abîmé** : l'AP moyenne baisse de plus de 0,02, ou tout l'intervalle de l'écart est sous zéro.
- **R3, silence dangereux** : plus de silences fabriqués signalés que sans rien faire, ou une part de fonds de nos sites signalés en hausse avec un intervalle entièrement au-dessus de zéro.
- Une façon est **conseillée pour une cible** si R1 est vraie, R2 et R3 fausses. Elle n'est conseillée **pour le kit** que si elle l'est pour les tirs et pour la pluie, parce qu'un stock d'embeddings sert à tous les projets. Les atèles (43 positifs) sont décrits, sans peser sur la conclusion.
- Sinon : ne rien changer, et garder le réglage d'un seuil par appareil.

## Limites connues d'avance

- Ramener le volume rend une note indifférente à un simple changement de volume par construction : R1 est presque acquise pour « niveau −20 dB ». Ce qui s'apprend est ailleurs : la saturation, le tri, les silences.
- Les classes sont équilibrées exprès : ces AP ne se comparent pas à celles d'autres rapports.
- La régression logistique n'est pas étudiée : il faudrait réencoder ses sons d'apprentissage.
- Perch a appris sur les sources d'ESC-50 et des jeux d'atèles.

## Changements

- **2 janvier, après lecture des résultats des tirs et de la pluie (stabilité, tri), avant ceux des atèles, des fonds et des silences** : deux vérifications ajoutées, qui ne changent aucune règle. La part renversée dépend de l'endroit où tombe le seuil ; or le seuil de la pluie vient surtout des sons sans pluie d'ESC-50, et il monte ou descend d'une façon à l'autre. On la recalcule donc en moyenne sur 81 seuils, du 10e au 90e centile des notes d'origine. On la recalcule aussi sur les seules saturations, parce qu'un changement de volume est annulé par construction.
- **2 janvier, après lecture des fonds et des silences** : deux descriptions de plus, sans règle. L'écart entre le jeu le plus haut et le plus bas (note médiane des sons avec la cible, 95e centile des sons sans), parce que c'est lui qui empêche un seuil de passer d'un jeu à l'autre. Et les fonds et silences signalés au plus bas des seuils du rapport cité, parce que celui de la pluie est ici très haut (les sons sans pluie d'ESC-50 le tirent vers le haut) et pourrait cacher un risque.
- **2 janvier, après relecture du rapport terminé** : trois corrections, aucune règle changée. (1) Les fonds signalés au plus bas des seuils du rapport cité reçoivent le même intervalle qu'au seuil de l'étude, et l'on dit quelle façon échouerait alors à R3. (2) La hausse des silences se mesure silence par silence, et non entre les deux notes les plus hautes. (3) La raison donnée plus haut pour ne pas encoder le niveau −12 dB et les écrêtages ne vaut pas pour « crête, 20 dB au plus » : le plafond peut empêcher de remonter le son. Ces trois altérations ont donc été encodées pour la crête, avec et sans plafond ; elles sont décrites à part et n'entrent pas dans la moyenne de R1, qui reste celle des quatre altérations annoncées.
- **2 janvier, après une deuxième relecture** : une description ajoutée et une conclusion retirée, aucune règle changée. Le contrôle au seuil de 4,1 impose à toutes les façons un seuil réglé sur les notes au volume d'origine, alors que ce protocole refait le seuil pour chaque façon. On compte donc aussi les fonds et silences signalés avec le seuil refait, pour 5, 10, 15, 20 et 25 % de sons sans la cible laissés passer, avec tous les jeux puis en écartant chacun à son tour, et avec onze seuils communs de 2 à 7. Le rapport ne dit plus que seul le niveau du fond convient : cela n'est vrai qu'à un seuil commun, entre 2,5 et 5.
- **2 janvier, tous les résultats étant connus** : la savane, tirée jusque-là comme une douzaine de points, l'est maintenant comme deux séances de tir et trois dates d'orage (`scripts/seuils_projets/points_savane.py`). Les intervalles des tirs bougent de 0,6 point au plus pour la stabilité et de 0,001 au plus pour l'AP. Aucun verdict ne change ; la valeur efficace passe toujours la règle R2 de très peu (haut de l'intervalle à 0,0001).
