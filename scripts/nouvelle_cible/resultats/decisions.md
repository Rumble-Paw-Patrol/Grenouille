# Rejeu : chiffres et décisions

Écrit par `resumer.py`. Sons trouvés en 50 écoutes, sauf mention. Protocole : [PROTOCOLE.md](../PROTOCOLE.md).

## 1. Méthode (cas rare : 5 %, moyenne de 3, 5 et 10 exemples)

| Méthode | albufera | belize | savane | vietnam | beambient | edansa | esc50 | hardrain | moyenne |
|---|---|---|---|---|---|---|---|---|---|
| proche | 4,3 | 18,7 | 21,5 | 18,9 | 23,8 | 16,4 | 8,9 | 24,1 | 17,1 |
| tour | 4,6 | 14,8 | 16,7 | 20,0 | 25,0 | 18,3 | 9,2 | 24,2 | 16,6 |
| moyenne | 4,6 | 18,5 | 26,5 | 19,2 | 25,0 | 16,8 | 9,1 | 24,0 | 18,0 |
| proche_c | 4,3 | 19,1 | 26,1 | 17,6 | 27,7 | 20,4 | 8,6 | 25,5 | 18,7 |
| tour_c | 4,3 | 14,6 | 18,2 | 18,2 | 26,2 | 20,5 | 8,6 | 25,4 | 17,0 |
| moyenne_c | 4,1 | 18,7 | 26,0 | 16,6 | 30,2 | 20,0 | 8,9 | 25,5 | 18,8 |
| logistique | 4,2 | 18,7 | 27,2 | 20,6 | 27,1 | 18,6 | 9,0 | 25,2 | 18,8 |

Retenue : **moyenne**.

## 2. Dix exemples, ou la sortie de Perch

| Méthode | albufera | belize | savane | vietnam | beambient | edansa | esc50 | hardrain | moyenne |
|---|---|---|---|---|---|---|---|---|---|
| hasard | 2,4 | 2,5 | 2,4 | 2,8 | 2,4 | 2,2 | 2,7 | 2,5 | 2,5 |
| proche | 4,4 | 19,8 | 20,5 | 19,6 | 23,2 | 16,9 | 9,0 | 24,3 | 17,2 |
| tour | 4,8 | 14,6 | 15,2 | 20,4 | 23,9 | 18,7 | 9,3 | 24,2 | 16,4 |
| moyenne | 4,8 | 19,0 | 28,2 | 19,5 | 25,0 | 17,2 | 9,2 | 24,3 | 18,4 |
| proche_c | 4,4 | 20,2 | 27,8 | 18,1 | 27,2 | 21,1 | 8,6 | 25,6 | 19,1 |
| tour_c | 4,4 | 13,9 | 16,6 | 18,7 | 25,3 | 21,0 | 8,6 | 25,3 | 16,7 |
| moyenne_c | 4,2 | 19,4 | 27,4 | 16,8 | 31,7 | 20,4 | 9,0 | 25,6 | 19,3 |
| logistique | 4,2 | 19,4 | 28,3 | 20,8 | 27,6 | 18,8 | 8,9 | 25,2 | 19,2 |
| perch | 5,4 | 45,9 | 50,0 | 32,0 | 37,1 | 8,2 | 9,6 | 26,0 | 26,8 |

Perch moins moyenne : 8,4 sons sur 50 [-1,7 ; 18,5] (Student, 8 publications).

## Selon le nombre d'exemples

### rare, sur_50

| Jeu | hasard | 1 | 3 | 5 | 10 | 30 | perch | fichiers | positifs |
|---|---|---|---|---|---|---|---|---|---|
| albufera | 2,4 | 3,9 | 4,5 | 4,7 | 4,8 | 4,8 | 5,4 | 180,0 | 9,0 |
| belize | 2,5 | 14,1 | 18,0 | 18,6 | 19,0 | 19,2 | 45,9 | 7862,0 | 393,0 |
| savane | 2,4 | 19,8 | 24,0 | 27,2 | 28,2 | 28,8 | 50,0 | 2227,0 | 111,0 |
| vietnam | 2,8 | 17,5 | 18,6 | 19,3 | 19,5 | 19,8 | 32,0 | 639,0 | 32,0 |
| beambient | 2,4 | 23,4 | 25,0 | 25,1 | 25,0 | 25,2 | 37,1 | 829,0 | 41,0 |
| edansa | 2,2 | 15,4 | 16,4 | 16,7 | 17,2 | 17,3 | 8,2 | 698,0 | 35,0 |
| esc50 | 2,7 | 8,6 | 8,9 | 9,1 | 9,2 | 9,1 | 9,6 | 337,0 | 17,0 |
| hardrain-bresil | 2,6 | 24,3 | 25,1 | 25,5 | 25,6 | 25,8 | 26,0 | 526,0 | 26,0 |
| hardrain-java | 2,4 | 20,6 | 22,1 | 22,8 | 22,9 | 23,1 | 26,0 | 526,0 | 26,0 |

### rare, sur_10

| Jeu | hasard | 1 | 3 | 5 | 10 | 30 | perch | fichiers | positifs |
|---|---|---|---|---|---|---|---|---|---|
| albufera | 0,5 | 1,2 | 1,4 | 1,5 | 1,6 | 1,6 | 2,4 | 180,0 | 9,0 |
| belize | 0,5 | 3,3 | 4,3 | 4,6 | 4,8 | 4,8 | 10,0 | 7862,0 | 393,0 |
| savane | 0,5 | 4,3 | 5,3 | 5,9 | 6,3 | 6,7 | 10,0 | 2227,0 | 111,0 |
| vietnam | 0,6 | 7,3 | 7,8 | 7,9 | 8,1 | 8,1 | 10,0 | 639,0 | 32,0 |
| beambient | 0,4 | 6,8 | 7,1 | 7,0 | 6,9 | 7,0 | 10,0 | 829,0 | 41,0 |
| edansa | 0,5 | 7,3 | 8,2 | 8,3 | 8,6 | 8,7 | 2,5 | 698,0 | 35,0 |
| esc50 | 0,6 | 3,2 | 3,2 | 3,4 | 3,5 | 3,5 | 3,0 | 337,0 | 17,0 |
| hardrain-bresil | 0,5 | 9,5 | 9,9 | 10,0 | 10,0 | 10,0 | 10,0 | 526,0 | 26,0 |
| hardrain-java | 0,5 | 7,5 | 7,6 | 7,7 | 7,6 | 7,4 | 10,0 | 526,0 | 26,0 |

### tres_rare, sur_50

| Jeu | hasard | 1 | 3 | 5 | 10 | 30 | perch | fichiers | positifs |
|---|---|---|---|---|---|---|---|---|---|
| belize | 0,3 | 4,1 | 4,8 | 5,0 | 4,9 | 4,7 | 16,4 | 7544,0 | 75,0 |
| savane | 0,6 | 6,0 | 7,5 | 8,7 | 9,1 | 9,2 | 17,5 | 2137,0 | 21,0 |

### tres_rare, sur_10

| Jeu | hasard | 1 | 3 | 5 | 10 | 30 | perch | fichiers | positifs |
|---|---|---|---|---|---|---|---|---|---|
| belize | 0,1 | 1,5 | 1,8 | 1,9 | 2,0 | 2,1 | 7,2 | 7544,0 | 75,0 |
| savane | 0,1 | 2,9 | 3,7 | 4,4 | 4,6 | 4,6 | 10,0 | 2137,0 | 21,0 |

### tel_quel, sur_50

| Jeu | hasard | 1 | 3 | 5 | 10 | 30 | perch | fichiers | positifs |
|---|---|---|---|---|---|---|---|---|---|
| albufera | 12,3 | 18,0 | 20,5 | 21,3 | 21,9 | 22,6 | 28,0 | 226,0 | 55,0 |
| belize | 4,5 | 19,0 | 24,3 | 25,6 | 26,2 | 26,3 | 49,0 | 8215,0 | 746,0 |
| savane | 4,1 | 22,7 | 27,1 | 30,0 | 31,3 | 32,3 | 50,0 | 2316,0 | 200,0 |
| vietnam | 7,5 | 36,4 | 38,7 | 39,2 | 39,6 | 39,9 | 50,0 | 694,0 | 87,0 |
| inaturalist | 25,8 | 37,7 | 41,1 | 41,7 | 42,0 | — | 43,0 | 127,0 | 67,0 |
| tierstimmenarchiv | 14,1 | 14,9 | 15,1 | 15,3 | 15,5 | 15,8 | 16,0 | 62,0 | 18,0 |
| beambient | 16,8 | 40,0 | 39,6 | 38,6 | 38,8 | 39,7 | 50,0 | 1196,0 | 408,0 |
| edansa | 25,7 | 48,5 | 49,6 | 49,8 | 50,0 | 50,0 | 44,0 | 1368,0 | 705,0 |
| esc50 | 5,5 | 17,2 | 18,6 | 18,6 | 18,8 | 18,5 | 19,0 | 360,0 | 40,0 |
| hardrain-bresil | 36,5 | 50,0 | 50,0 | 50,0 | 50,0 | 50,0 | 50,0 | 1921,0 | 1421,0 |
| hardrain-java | 37,3 | 45,0 | 46,8 | 47,9 | 48,0 | 48,2 | 50,0 | 2000,0 | 1500,0 |

### tel_quel, sur_10

| Jeu | hasard | 1 | 3 | 5 | 10 | 30 | perch | fichiers | positifs |
|---|---|---|---|---|---|---|---|---|---|
| albufera | 2,7 | 4,7 | 5,3 | 5,5 | 5,5 | 5,6 | 8,0 | 226,0 | 55,0 |
| belize | 0,8 | 3,8 | 5,0 | 5,3 | 5,5 | 5,5 | 10,0 | 8215,0 | 746,0 |
| savane | 0,8 | 4,6 | 5,7 | 6,3 | 6,7 | 7,0 | 10,0 | 2316,0 | 200,0 |
| vietnam | 1,5 | 9,2 | 9,6 | 9,6 | 9,7 | 9,8 | 10,0 | 694,0 | 87,0 |
| inaturalist | 5,0 | 7,8 | 8,8 | 8,8 | 9,2 | — | 10,0 | 127,0 | 67,0 |
| tierstimmenarchiv | 2,8 | 3,2 | 3,1 | 2,9 | 2,8 | 2,6 | 8,0 | 62,0 | 18,0 |
| beambient | 3,1 | 8,2 | 8,4 | 8,4 | 8,8 | 9,3 | 10,0 | 1196,0 | 408,0 |
| edansa | 5,2 | 9,8 | 10,0 | 10,0 | 10,0 | 10,0 | 10,0 | 1368,0 | 705,0 |
| esc50 | 1,3 | 4,9 | 5,2 | 5,4 | 5,4 | 5,4 | 6,0 | 360,0 | 40,0 |
| hardrain-bresil | 7,2 | 10,0 | 10,0 | 10,0 | 10,0 | 10,0 | 10,0 | 1921,0 | 1421,0 |
| hardrain-java | 7,3 | 8,5 | 8,8 | 9,1 | 9,2 | 9,4 | 10,0 | 2000,0 | 1500,0 |

### interne, sur_50

| Jeu | hasard | 5 | perch | fichiers | positifs |
|---|---|---|---|---|---|
| belize | 2,9 | 37,0 | 41,7 | 7873,0 | 450,5 |
| savane | 2,7 | 49,2 | 49,7 | 2221,5 | 105,5 |
| vietnam | 9,7 | 43,6 | 50,0 | 636,0 | 77,0 |
| beambient | 6,8 | 46,4 | 43,2 | 822,5 | 108,0 |
| edansa | 16,9 | 39,3 | 33,3 | 890,0 | 292,0 |

### interne, sur_10

| Jeu | hasard | 5 | perch | fichiers | positifs |
|---|---|---|---|---|---|
| belize | 0,7 | 7,8 | 9,4 | 7873,0 | 450,5 |
| savane | 0,6 | 10,0 | 10,0 | 2221,5 | 105,5 |
| vietnam | 2,1 | 9,8 | 10,0 | 636,0 | 77,0 |
| beambient | 1,2 | 10,0 | 9,9 | 822,5 | 108,0 |
| edansa | 3,1 | 8,6 | 9,8 | 890,0 | 292,0 |

## Selon le jeu d'où viennent les exemples (rare, 5 exemples)

| Jeu où l'on cherche | albufera | beambient | belize | edansa | esc50 | hardrain-bresil | hardrain-java | savane | vietnam |
|---|---|---|---|---|---|---|---|---|---|
| albufera | — | — | 5,0 | — | — | — | — | 5,0 | 4,1 |
| beambient | — | — | — | 3,0 | 36,3 | 37,0 | 39,0 | — | — |
| belize | 0,0 | — | — | — | — | — | — | 32,8 | 17,0 |
| edansa | — | 16,2 | — | — | 14,9 | 17,2 | 19,7 | — | — |
| esc50 | — | 12,0 | — | 3,2 | — | 12,7 | 13,7 | — | — |
| hardrain-bresil | — | 26,0 | — | 24,5 | 26,0 | — | — | — | — |
| hardrain-java | — | 25,8 | — | 16,8 | 25,9 | — | — | — | — |
| savane | 2,0 | — | 47,8 | — | — | — | — | — | 32,2 |
| vietnam | 10,5 | — | 26,0 | — | — | — | — | 25,4 | — |

## Six exemples : une source, ou trois (essai ajouté)

| Méthode | sons sur 50 | tirages presque ratés, % |
|---|---|---|
| moyenne, trois sources | 23,4 | 1,1 |
| moyenne, une source | 18,1 | 12,4 |
| proche, trois sources | 19,5 | 6,8 |
| proche, une source | 17,3 | 15,0 |
| tour, trois sources | 17,4 | 1,4 |
| tour, une source | 16,5 | 9,2 |

Trois sources moins une : 5,3 sons sur 50 [1,5 ; 9,1] (Student, 8 publications).

## Six exemples d'un même jeu : un point, ou trois (essai ajouté)

Sans la savane comme jeu donneur : ses points ne sont pas des lieux.

| Jeu donneur | un point | trois points | écart |
|---|---|---|---|
| beambient | 18,7 | 19,1 | 0,3 |
| belize | 23,4 | 25,1 | 1,6 |
| edansa | 11,4 | 12,2 | 0,8 |
| esc50 | 25,6 | 25,5 | -0,1 |
| hardrain-bresil | 21,7 | 21,8 | 0,2 |
| hardrain-java | 22,4 | 23,2 | 0,8 |

Trois points moins un, tous les donneurs : 0,6 sons sur 50 [-0,2 ; 1,4] (Student, 5 publications donneuses).

Trois points moins un, donneurs où le point est un vrai lieu : 0,5 sons sur 50 [-0,01 ; 1,1] (Student, 3 publications donneuses).

21 couples (jeu donneur, jeu où l'on cherche), non indépendants.

## 3. Varier les points d'écoute (5 exemples)

| Jeu | sons, sans | sons, avec | points, sans | points, avec |
|---|---|---|---|---|
| belize | 18,6 | 9,7 | 5,1 | 6,7 |
| beambient | 25,1 | 13,6 | 3,9 | 4,3 |
| edansa | 16,7 | 9,4 | 5,5 | 7,1 |

Perte de sons : 45,7 %. Variété refusée.

### Limites plus larges (essai ajouté, moyenne des trois jeux)

| Extraits au plus par point | sons | points d'écoute avec le son | perte de sons, % |
|---|---|---|---|
| 2 | 11,1 | 6,3 | 44,8 |
| 5 | 12,6 | 5,5 | 37,2 |
| 10 | 17,1 | 5,1 | 15,0 |
| 15 | 19,6 | 4,9 | 2,6 |
| 25 | 20,1 | 4,8 | 0,0 |
| 50 | 20,1 | 4,8 | 0,0 |

## 4. Second tour (5 exemples, 50 écoutes de plus)

| Façon | beambient | belize | edansa | hardrain-bresil | hardrain-java | savane | vietnam | moyenne |
|---|---|---|---|---|---|---|---|---|
| logistique_ecoutes | 11,1 | 35,6 | 15,0 | 0,5 | 3,2 | 45,0 | 12,1 | 20,1 |
| memes_exemples_plus | 3,5 | 26,8 | 7,5 | 0,5 | 3,2 | 35,9 | 8,7 | 14,1 |
| moins_negatifs | 10,2 | 20,0 | 11,8 | 0,5 | 3,2 | 47,2 | 9,3 | 16,7 |
| suite | 2,1 | 12,5 | 3,8 | 0,2 | 2,3 | 17,9 | 2,6 | 6,7 |
| (premier tour) | 25,1 | 18,6 | 16,7 | 25,5 | 22,8 | 27,2 | 19,3 | — |

## Autres encodeurs (même méthode, 3, 5 et 10 exemples)

| Jeu | birdnet-bacpipe1.3.5 | birdnet_v3_0-3.0.1 | perch_v2-bacpipe1.3.5 |
|---|---|---|---|
| albufera | 4,0 | 5,7 | 4,6 |
| beambient | 19,0 | 25,1 | 25,0 |
| belize | 18,0 | 14,2 | 18,5 |
| edansa | 5,0 | 14,4 | 16,8 |
| esc50 | 8,6 | 12,2 | 9,1 |
| hardrain-bresil | 25,3 | 25,0 | 25,4 |
| hardrain-java | 17,2 | 22,8 | 22,6 |
| savane | 3,7 | 14,9 | 26,5 |
| vietnam | 16,8 | 18,0 | 19,2 |

## Kwata : sons d'atèles parmi les 10 premiers

| Méthode | inaturalist, 0 | inaturalist, 1 | inaturalist, 3 | inaturalist, 5 | inaturalist, 10 | tierstimmenarchiv, 0 | tierstimmenarchiv, 1 | tierstimmenarchiv, 3 | tierstimmenarchiv, 5 | tierstimmenarchiv, 10 | tierstimmenarchiv, 30 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| hasard | 5,0 | — | — | — | — | 2,8 | — | — | — | — | — |
| logistique | — | 7,2 | 7,2 | 7,3 | 7,4 | — | 3,9 | 4,2 | 4,5 | 4,6 | 5,0 |
| moyenne | — | 7,8 | 8,8 | 8,8 | 9,2 | — | 3,2 | 3,1 | 2,9 | 2,8 | 2,6 |
| moyenne_c | — | 7,5 | 7,3 | 7,5 | 7,5 | — | 3,7 | 4,1 | 4,1 | 4,3 | 4,2 |
| perch | 10,0 | — | — | — | — | 8,0 | — | — | — | — | — |
| proche | — | 8,1 | 9,0 | 9,2 | 9,5 | — | 3,1 | 3,7 | 3,9 | 3,7 | 3,0 |
| proche_c | — | 7,1 | 7,9 | 8,2 | 8,4 | — | 3,7 | 3,7 | 3,7 | 3,9 | 3,4 |
| tour | — | 7,2 | 8,2 | 8,4 | 8,6 | — | 3,1 | 3,3 | 3,4 | 3,6 | 3,0 |
| tour_c | — | 7,2 | 7,5 | 7,4 | 7,6 | — | 3,7 | 3,7 | 3,6 | 3,8 | 3,3 |

