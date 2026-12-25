# Comparaison des modèles sur test_v1

Généré le 07/12/2026 par `uv run python scripts/modeles/comparer.py` (ne pas éditer). Vérité : les intervalles annotés par Léonard dans test_v1, jamais appris par les modèles du projet comparés ici ; les données d'entraînement de BlanciNet ne sont pas connues. AP = précision moyenne (aire sous la courbe précision-rappel) : aucune notion de seuil, elle résume le classement des scores. Seules les unités notées par tous les modèles sont gardées. Modèles : Blancibird V0.1, Blancibird V0.2, Blanciperch V0, Blancibird V3 ; BlanciNet seulement dans son périmètre (relevés qu'il a traités, niveaux 1 et 2), score 0 sous 0,1.

**Réserve générale** : dans le périmètre de BlanciNet, les chants ne viennent que de 2 micros de Mataroni ; sur tout test_v1, de quelques points (colonne « points chantés »). Les écarts entre modèles proches n'y sont pas démontrables.

## Fenêtres de 3 s

Débuts 0, 3, 6… s. **Biais** : Blanciperch (fenêtres de 5 s) y prend le maximum de ses fenêtres qui recouvrent au moins 1,5 s de la fenêtre de 3 s, donc voit plus de contexte que les autres.

| jeu | niveau | unités | chantées | points chantés | AP Blancibird V0.1 | AP Blancibird V0.2 | AP Blanciperch V0 | AP Blancibird V3 | AP BlanciNet |
|---|---|---|---|---|---|---|---|---|---|
| test_v1 complet | tous niveaux | 9 606 | 484 | 6 | 0,66 | 0,65 | 0,78 | 0,78 | — |
| test_v1 complet | niveau1 | 3 235 | 87 | 2 | 0,72 | 0,70 | 0,86 | 0,77 | — |
| test_v1 complet | niveau3 | 3 109 | 397 | 4 | 0,75 | 0,77 | 0,80 | 0,82 | — |
| périmètre BlanciNet | tous niveaux | 6 017 | 87 | 2 | 0,71 | 0,69 | 0,86 | 0,76 | 0,75 |
| périmètre BlanciNet | niveau1 | 2 755 | 87 | 2 | 0,73 | 0,71 | 0,87 | 0,78 | 0,75 |

### Fausses alarmes à RNRT à rappel égal (fenêtres de 3 s)

Pour chaque modèle, seuil qui trouve la part indiquée des unités chantées, puis nombre d'unités de RNRT (aucun chant) au-dessus. BlanciNet : chants du niveau 1 dans son périmètre ; au-delà de la part qu'il note à 0,1 ou plus, impossible. Les modèles seuls : tous les chants de test_v1.

Avec BlanciNet (87 unités chantées, 3262 unités à RNRT) :

| rappel | Blancibird V0.1 | Blancibird V0.2 | Blanciperch V0 | Blancibird V3 | BlanciNet |
|---|---|---|---|---|---|
| 0,50 | 0 (0,0 %) | 0 (0,0 %) | 0 (0,0 %) | 0 (0,0 %) | 0 (0,0 %) |
| 0,80 | 22 (0,7 %) | 30 (0,9 %) | 2 (0,1 %) | 33 (1,0 %) | 27 (0,8 %) |
| 0,90 | 95 (2,9 %) | 84 (2,6 %) | 7 (0,2 %) | 163 (5,0 %) | impossible |
| 0,95 | 246 (7,5 %) | 408 (12,5 %) | 16 (0,5 %) | 294 (9,0 %) | impossible |
| 1,00 | 692 (21,2 %) | 721 (22,1 %) | 25 (0,8 %) | 1745 (53,5 %) | impossible |

Modèles du projet, tous les chants de test_v1 (484 unités chantées) :

| rappel | Blancibird V0.1 | Blancibird V0.2 | Blanciperch V0 | Blancibird V3 |
|---|---|---|---|---|
| 0,50 | 7 (0,2 %) | 9 (0,3 %) | 0 (0,0 %) | 1 (0,0 %) |
| 0,80 | 173 (5,3 %) | 177 (5,4 %) | 16 (0,5 %) | 43 (1,3 %) |
| 0,90 | 478 (14,7 %) | 530 (16,2 %) | 103 (3,2 %) | 124 (3,8 %) |
| 0,95 | 878 (26,9 %) | 894 (27,4 %) | 333 (10,2 %) | 307 (9,4 %) |
| 1,00 | 2290 (70,2 %) | 2104 (64,5 %) | 1677 (51,4 %) | 3077 (94,3 %) |

## Extraits de 30 s

Un extrait est chanté s'il contient une fenêtre chantée ; score = maximum de ses fenêtres. Mêmes unités pour tous.

| jeu | niveau | unités | chantées | points chantés | AP Blancibird V0.1 | AP Blancibird V0.2 | AP Blanciperch V0 | AP Blancibird V3 | AP BlanciNet |
|---|---|---|---|---|---|---|---|---|---|
| test_v1 complet | tous niveaux | 938 | 57 | 6 | 0,71 | 0,70 | 0,77 | 0,85 | — |
| test_v1 complet | niveau1 | 324 | 10 | 2 | 0,83 | 0,80 | 0,93 | 0,91 | — |
| test_v1 complet | niveau3 | 286 | 47 | 4 | 0,79 | 0,79 | 0,80 | 0,88 | — |
| périmètre BlanciNet | tous niveaux | 604 | 10 | 2 | 0,83 | 0,80 | 0,93 | 0,91 | 0,80 |
| périmètre BlanciNet | niveau1 | 276 | 10 | 2 | 0,84 | 0,80 | 0,94 | 0,91 | 0,81 |

### Fausses alarmes à RNRT à rappel égal (extraits de 30 s)

Pour chaque modèle, seuil qui trouve la part indiquée des unités chantées, puis nombre d'unités de RNRT (aucun chant) au-dessus. BlanciNet : chants du niveau 1 dans son périmètre ; au-delà de la part qu'il note à 0,1 ou plus, impossible. Les modèles seuls : tous les chants de test_v1.

Avec BlanciNet (10 unités chantées, 328 unités à RNRT) :

| rappel | Blancibird V0.1 | Blancibird V0.2 | Blanciperch V0 | Blancibird V3 | BlanciNet |
|---|---|---|---|---|---|
| 0,50 | 0 (0,0 %) | 0 (0,0 %) | 0 (0,0 %) | 0 (0,0 %) | 0 (0,0 %) |
| 0,80 | 0 (0,0 %) | 0 (0,0 %) | 0 (0,0 %) | 0 (0,0 %) | 0 (0,0 %) |
| 0,90 | 1 (0,3 %) | 2 (0,6 %) | 0 (0,0 %) | 0 (0,0 %) | impossible |
| 0,95 | 14 (4,3 %) | 32 (9,8 %) | 4 (1,2 %) | 24 (7,3 %) | impossible |
| 1,00 | 14 (4,3 %) | 32 (9,8 %) | 4 (1,2 %) | 24 (7,3 %) | impossible |

Modèles du projet, tous les chants de test_v1 (57 unités chantées) :

| rappel | Blancibird V0.1 | Blancibird V0.2 | Blanciperch V0 | Blancibird V3 |
|---|---|---|---|---|
| 0,50 | 0 (0,0 %) | 0 (0,0 %) | 0 (0,0 %) | 0 (0,0 %) |
| 0,80 | 13 (4,0 %) | 19 (5,8 %) | 4 (1,2 %) | 3 (0,9 %) |
| 0,90 | 51 (15,5 %) | 70 (21,3 %) | 19 (5,8 %) | 7 (2,1 %) |
| 0,95 | 120 (36,6 %) | 111 (33,8 %) | 46 (14,0 %) | 13 (4,0 %) |
| 1,00 | 161 (49,1 %) | 154 (47,0 %) | 59 (18,0 %) | 24 (7,3 %) |

## Enregistrements de 2 min

Un enregistrement de test_v1 est écouté en entier (quatre extraits) ; chanté s'il contient une fenêtre chantée ; score = maximum.

| jeu | niveau | unités | chantées | points chantés | AP Blancibird V0.1 | AP Blancibird V0.2 | AP Blanciperch V0 | AP Blancibird V3 | AP BlanciNet |
|---|---|---|---|---|---|---|---|---|---|
| test_v1 complet | tous niveaux | 243 | 25 | 6 | 0,73 | 0,70 | 0,72 | 0,81 | — |
| test_v1 complet | niveau1 | 81 | 3 | 2 | 0,87 | 0,76 | 0,92 | 1,00 | — |
| test_v1 complet | niveau3 | 80 | 22 | 4 | 0,82 | 0,82 | 0,78 | 0,85 | — |
| périmètre BlanciNet | tous niveaux | 151 | 3 | 2 | 0,87 | 0,76 | 0,92 | 1,00 | 0,67 |
| périmètre BlanciNet | niveau1 | 69 | 3 | 2 | 0,92 | 0,78 | 0,92 | 1,00 | 0,68 |

### Fausses alarmes à RNRT à rappel égal (enregistrements de 2 min)

Pour chaque modèle, seuil qui trouve la part indiquée des unités chantées, puis nombre d'unités de RNRT (aucun chant) au-dessus. BlanciNet : chants du niveau 1 dans son périmètre ; au-delà de la part qu'il note à 0,1 ou plus, impossible. Les modèles seuls : tous les chants de test_v1.

Avec BlanciNet (3 unités chantées, 82 unités à RNRT) :

| rappel | Blancibird V0.1 | Blancibird V0.2 | Blanciperch V0 | Blancibird V3 | BlanciNet |
|---|---|---|---|---|---|
| 0,50 | 0 (0,0 %) | 0 (0,0 %) | 0 (0,0 %) | 0 (0,0 %) | 0 (0,0 %) |
| 0,80 | 1 (1,2 %) | 2 (2,4 %) | 0 (0,0 %) | 0 (0,0 %) | impossible |
| 0,90 | 1 (1,2 %) | 2 (2,4 %) | 0 (0,0 %) | 0 (0,0 %) | impossible |
| 0,95 | 1 (1,2 %) | 2 (2,4 %) | 0 (0,0 %) | 0 (0,0 %) | impossible |
| 1,00 | 1 (1,2 %) | 2 (2,4 %) | 0 (0,0 %) | 0 (0,0 %) | impossible |

Modèles du projet, tous les chants de test_v1 (25 unités chantées) :

| rappel | Blancibird V0.1 | Blancibird V0.2 | Blanciperch V0 | Blancibird V3 |
|---|---|---|---|---|
| 0,50 | 0 (0,0 %) | 0 (0,0 %) | 1 (1,2 %) | 0 (0,0 %) |
| 0,80 | 4 (4,9 %) | 6 (7,3 %) | 1 (1,2 %) | 2 (2,4 %) |
| 0,90 | 27 (32,9 %) | 25 (30,5 %) | 9 (11,0 %) | 4 (4,9 %) |
| 0,95 | 45 (54,9 %) | 42 (51,2 %) | 22 (26,8 %) | 4 (4,9 %) |
| 1,00 | 57 (69,5 %) | 45 (54,9 %) | 23 (28,0 %) | 6 (7,3 %) |

## Fenêtres natives

Chaque modèle sur sa propre grille, sans conversion : BirdNET fenêtres de 3 s au pas de 1,5 s, Perch fenêtres de 5 s au pas de 2,5 s. Même vérité (règle des intervalles). Les unités ne sont pas les mêmes d'un encodeur à l'autre : une fenêtre de 5 s contient plus souvent un bout de chant (part de fenêtres chantées plus haute, AP du hasard plus haute). Comparer avec cette réserve.

| modèle | niveau | fenêtres | chantées | part chantée (AP du hasard) | AP | AUC |
|---|---|---|---|---|---|---|
| Blancibird V0.1 | tous niveaux | 18 507 | 930 | 5,0 % | 0,65 | 0,93 |
| Blancibird V0.1 | niveau1 | 6 298 | 166 | 2,6 % | 0,74 | 0,98 |
| Blancibird V0.1 | niveau3 | 5 935 | 764 | 12,9 % | 0,73 | 0,89 |
| Blancibird V0.2 | tous niveaux | 18 507 | 930 | 5,0 % | 0,64 | 0,93 |
| Blancibird V0.2 | niveau1 | 6 298 | 166 | 2,6 % | 0,71 | 0,97 |
| Blancibird V0.2 | niveau3 | 5 935 | 764 | 12,9 % | 0,75 | 0,90 |
| Blanciperch V0 | tous niveaux | 10 617 | 591 | 5,6 % | 0,79 | 0,96 |
| Blanciperch V0 | niveau1 | 3 598 | 104 | 2,9 % | 0,90 | 0,99 |
| Blanciperch V0 | niveau3 | 3 438 | 487 | 14,2 % | 0,81 | 0,93 |
| Blancibird V3 | tous niveaux | 18 279 | 930 | 5,1 % | 0,78 | 0,96 |
| Blancibird V3 | niveau1 | 6 146 | 166 | 2,7 % | 0,79 | 0,96 |
| Blancibird V3 | niveau3 | 5 935 | 764 | 12,9 % | 0,82 | 0,94 |
