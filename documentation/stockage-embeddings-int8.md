# Stockage réduit des embeddings pour la copie de secours (11/12/2026)

Question : quel format, plus compact que le float16 actuel, peut servir de copie de secours des embeddings de Perch 2.0 et de BirdNET 3.0.1 sans dégrader les têtes de classification ? Un cosinus faible entre l'original et sa reconstruction ne suffit pas à conclure (question de Léonard) : la mesure porte donc à la fois sur la géométrie et sur une tête logistique apprise et jugée sur le format réduit.

## Réponse

**Format recommandé : INT8 avec une échelle min-max par dimension, calculée sur chaque fichier Parquet, puis zstd.** Sur les deux encodeurs, ni la validation croisée ni le test `test_v1` ne montrent de perte, pour une tête dédiée au format comme pour la tête float16 appliquée à la copie. Pour l'AP par fenêtre, l'AP par enregistrement et le rappel, la borne basse de l'intervalle de la différence ne descend pas sous −0,0042 (Perch) et −0,0064 (BirdNET), la différence elle-même ne dépasse pas 0,0015 en valeur absolue, et aucun intervalle n'est entièrement du côté d'une perte. Le cosinus minimal vaut 0,99986 sur 40 000 fenêtres tirées au hasard dans le stock. Taille : 9,5 Go pour les deux stocks en zstd 19 (Perch 6,6 Go, BirdNET 2,9 Go), au lieu de 26,7 Go de colonne `emb` aujourd'hui, soit 36 %. Le float16 sans perte, réécrit en zstd 19, en garde 20,2 Go.

Limite : c'est une copie avec perte, irréversible. Le float16 exact ne se retrouve qu'en réencodant l'audio. La mesure ne porte que sur la tête logistique ; les plus proches voisins, qui servent à d'autres têtes, ne sont gardés qu'à 98 à 100 %.

Plus compact, INT6 (même échelle) ne montre pas non plus de perte : 6,4 Go pour les deux stocks. Ses intervalles approchent toutefois la marge de 0,01 (borne basse −0,009 de l'AP par enregistrement de BirdNET au test), il ne garde que 94 % des plus proches voisins de BirdNET et son cosinus minimal descend à 0,9976. INT4 et l'ACP à 256 composantes ou moins perdent de façon mesurable.

## Méthode

Scripts dans `scripts/stockage_int8/`, qui rejouent tout en une commande :

```powershell
uv run python scripts/stockage_int8/rejouer.py --travail <dossier temporaire> --disque F
```

1. `extraire.py` lit chaque stock une seule fois, en lecture seule (base ouverte en `mode=ro`). Il en tire les fenêtres étiquetées, le minimum et le maximum de chaque dimension par partition, 40 000 fenêtres tirées au hasard dans tout le stock (graine 0), la base de l'ACP et les tailles comprimées.
2. `mesurer.py` mesure la fidélité géométrique et les têtes, format par format.
3. `resumer.py` écrit `scripts/stockage_int8/resultats/tableaux.md`. Tous les chiffres de ce rapport en viennent, et ce fichier vient à son tour des fichiers de résultats (`fidelite.csv`, `tetes.csv`, `tailles.csv`, `partitions.csv`, `C.json`, `extraction.json`, `execution.json` de chaque encodeur).
4. `formats.py` contient le codage et la reconstruction de chaque format (fonctions pures).

### Formats essayés, et pourquoi

- **INT8 par dimension** (`int8_dim`), le format demandé. Codes 0 à 255 entre le minimum et le maximum de chaque dimension **dans le fichier** : c'est ce que ferait le script de sauvegarde, un fichier à la fois, en stockant deux vecteurs float32 par fichier.
- **INT8 par vecteur** (`int8_vec`). Le minimum et le maximum propres à chaque fenêtre coûtent 8 octets par fenêtre, soit 0,5 % d'un vecteur INT8 de dimension 1536. Ce format ne dépend d'aucune statistique de fichier.
- **Plus léger**, puisque INT8 ne perdait rien. D'abord INT6, INT5 et INT4 par dimension, et INT4 par vecteur. Ensuite l'ACP à 512, 256, 128 et 64 composantes gardées en float16 : la base est ajustée sur la moitié paire de l'échantillon et la reconstruction est jugée sur l'autre moitié, que l'ajustement n'a pas vue.
- **Plus lourd**, pour comparer : le float16 arrondi à 7, 5 et 3 bits de mantisse (`f16_m7`, `f16_m5`, `f16_m3`). La mantisse à 7 bits a la précision du bfloat16 et celle à 3 bits celle du float8 E4M3. La plage du float16 suffit, puisque les embeddings y tiennent. Ces formats restent sur 16 bits : leur seul gain vient de la compression des bits mis à zéro.

### Fidélité géométrique

Mesurée sur les 40 000 fenêtres tirées au hasard dans le stock (20 000 pour l'ACP) : cosinus entre l'original et la reconstruction (minimum, centiles 1, 5 et 50) et écart relatif de norme. Le cosinus minimal est aussi calculé sur les fenêtres étiquetées. La conservation des plus proches voisins est la part des 10 plus proches voisins cosinus de l'original qu'on retrouve parmi les 10 de la reconstruction, pour 2 000 requêtes cherchées dans 18 000 fenêtres. Elle compte pour les têtes à voisins (kNN, exemplar) et pour le regroupement, qui ne sont pas testés ici.

### Têtes

- **Tête** : la logistique du kit (`head.fit_logistic` : standardisation, classes équilibrées). Dans chaque fold, C est choisi sur les seules fenêtres d'entraînement par la validation groupée interne du kit (`head.choose_C`, grille de `config/default.yaml`, règle `one_se`). La boucle des folds est celle d'`oof_scores(method="logistic")`, déroulée pour pouvoir appliquer la tête float16 aux fenêtres réduites. Sur le float16, elle redonne `oof_scores` à 0 près (vérifié à chaque passage, `--verifier`).
- **Deux cas** :
  - `reduit` : tête apprise et jugée sur le format réduit. C'est la question de Léonard : une tête dédiée au format sait-elle encore classer ?
  - `transfert` : tête apprise sur le float16, appliquée à la copie. C'est le cas d'une tête existante qui servirait sur la copie de secours. Il n'existe pas pour l'ACP, dont la dimension change.
- **Labels et folds** : ceux du kit (`dataset.training_set`, `dataset.benchmark_folds`, 5 folds groupés par micro, graine 0), empreinte des labels `93eb465e9b74`. Aucun jeu n'est gelé à ce jour : rien n'est donc exclu à ce titre. Les 250 enregistrements de la file `test_v1` sont retirés de l'entraînement et du calcul des folds. Ils forment un second jeu, `test`, jugé par une tête apprise sur toutes les autres fenêtres.

| Encodeur | Fenêtre | Validation croisée | Test `test_v1` |
|---|---|---|---|
| Perch 2.0 | 5 s | 9 791 fenêtres, 2 477 positives, 520 enregistrements, 103 micros | 11 311 fenêtres, 626 positives, 244 enregistrements, 60 micros |
| BirdNET 3.0.1 | 3 s | 16 593 fenêtres, 3 948 positives, 520 enregistrements, 103 micros | 18 971 fenêtres, 960 positives, 243 enregistrements, 60 micros |

- **Métriques** :
  - AP par fenêtre.
  - AP par enregistrement : maximum des fenêtres, et un négatif écouté à moins de 95 % n'est pas jugé (`evaluate.to_recordings`).
  - Rappel à la précision plancher de 0,5, la plus haute de `benchmark.precisions`. En validation croisée, le seuil de chaque fold est choisi sur les autres folds (`cross_fitted_recall`). Au test, il est choisi sur les scores hors-fold de l'entraînement, pour le même format et le même cas. Aucun seuil n'est donc choisi sur les scores qu'il juge.
- **Différence avec le float16** : `evaluate.paired_bootstrap`, avec 1 000 tirages avec remise des micros (103 en validation croisée, 60 au test), les mêmes tirages pour les deux scores, et un intervalle percentile à 95 %. Le micro est l'unité tirée parce que les fenêtres d'un même micro ne sont pas indépendantes (DECISIONS n° 139).
- **Critère « sans perte mesurable »** :
  - aucun intervalle n'exclut 0 du côté d'une perte, sur aucune métrique, aucun jeu ni aucun cas ;
  - aucune borne basse ne descend sous −0,01, soit un centième d'AP ou de rappel.
  
  Ce seuil de 0,01 est une marge pratique : il est plus petit que l'écart entre deux encodeurs ou deux têtes dans les benchmarks du projet. Il n'y a pas de correction de Holm : on cherche ici l'absence de perte, et des intervalles non corrigés sont plus prompts à signaler une perte, donc plus sévères.

### Tailles

Les tailles sont comptées en octets après zstd, aux niveaux 3 (défaut de Parquet) et 19.

- **Ce qui est comprimé** : des blocs de 8 192 fenêtres contiguës (dans l'ordre du stock, comme dans un fichier), un par partition tirée au hasard. Il y a 10 blocs pour Perch et 12 pour BirdNET, soit environ 256 Mo de float16 brut par encodeur.
- **Échelles** : celles de la partition entière, comprimées avec les codes.
- **Disposition** : le float16 est découpé octet par octet, comme BYTE_STREAM_SPLIT de Parquet. Les codes entiers sont essayés fenêtre par fenêtre et dimension par dimension, et la plus petite des deux est retenue. Les codes de moins de 8 bits sont comprimés à raison d'un code par octet : zstd code l'entropie des octets, et la taille mesurée est donc celle d'une colonne `uint8` ordinaire, sans empaquetage de bits.
- **Rapports** : la taille est rapportée au float16 brut des mêmes blocs, puis au Parquet actuel. Le Parquet actuel est la colonne `emb` du stock entier, lue dans les métadonnées de ses 54 partitions, et l'extrapolation au stock suppose que les blocs le représentent.

## Résultats

### Tailles (zstd 19), rapportées au Parquet actuel de la colonne `emb`

| Format | Perch 2.0 | Perch, Go | BirdNET 3.0.1 | BirdNET, Go | Total, Go |
|---|---|---|---|---|---|
| Parquet actuel (snappy) | 100 % | 15,5 | 100 % | 11,2 | 26,7 |
| float16 sans perte (zstd 19) | 84 % | 13,0 | 64 % | 7,2 | 20,2 |
| f16_m7 (≈ bfloat16) | 65 % | 10,1 | 55 % | 6,2 | 16,3 |
| f16_m3 (≈ float8 E4M3) | 40 % | 6,3 | 36 % | 4,0 | 10,3 |
| **int8_dim** | **43 %** | **6,6** | **26 %** | **2,9** | **9,5** |
| int8_vec | 42 % | 6,5 | 25 % | 2,8 | 9,3 |
| int6_dim | 28 % | 4,3 | 19 % | 2,1 | 6,4 |
| int5_dim | 21 % | 3,2 | 15 % | 1,7 | 4,9 |
| int4_dim | 14 % | 2,2 | 11 % | 1,2 | 3,4 |
| pca256 | 14 % | 2,2 | 34 % | 3,8 | 6,0 |

- Le Parquet de Perch est aussi gros que son float16 brut : snappy ne gagne rien sur ses embeddings. Celui de BirdNET fait 52 % du brut.
- En zstd 3, INT8 par dimension fait 42 % du Parquet pour Perch et 28 % pour BirdNET. Le niveau 19 ne gagne donc que 0 à 2 points (0 pour Perch, 2 pour BirdNET 3.0.1) ; sa durée n'est pas mesurée. Les autres niveaux et formats sont dans `tableaux.md`.
- Ces chiffres sont cohérents avec les repères du 08/12 : BYTE_STREAM_SPLIT + zstd 3 donnait 84 % (Perch) et 76 % (BirdNET), comme ici, et INT8 + zstd 19 sur Perch donnait 45 % du float16 brut, contre 43 % ici.

### Fidélité géométrique (40 000 fenêtres tirées au hasard dans le stock)

| Format | Perch : cos min | cos c1 | 10 voisins gardés | BirdNET : cos min | cos c1 | 10 voisins gardés |
|---|---|---|---|---|---|---|
| f16_m3 | 0,99951 | 0,99959 | 98 % | 0,99910 | 0,99948 | 94 % |
| int8_dim | 0,99992 | 0,99995 | 100 % | 0,99986 | 0,99990 | 98 % |
| int8_vec | 0,99989 | 0,99991 | 100 % | 0,99984 | 0,99994 | 99 % |
| int6_dim | 0,99875 | 0,99915 | 98 % | 0,99763 | 0,99841 | 94 % |
| int5_dim | 0,99495 | 0,99649 | 97 % | 0,99096 | 0,99352 | 88 % |
| int4_dim | 0,97961 | 0,98526 | 94 % | 0,95857 | 0,97424 | 76 % |
| pca512 | 0,86974 | 0,95129 | 96 % | 0,87828 | 0,94372 | 93 % |
| pca256 | 0,72376 | 0,87983 | 91 % | 0,77985 | 0,89129 | 86 % |

- En INT8, l'écart relatif de norme ne dépasse pas 0,11 % (Perch) et 0,45 % (BirdNET).
- L'ACP garde 96 % (Perch) et 95 % (BirdNET) de la variance à 512 composantes, mais son cosinus minimal tombe sous 0,88 : quelques fenêtres rares, mal représentées dans les axes principaux, sont mal reconstruites.

### Effet sur la tête logistique : différence avec le float16 (intervalle à 95 %, tirage avec remise des micros)

La référence float16 vaut :

| Encodeur | Jeu | AP par fenêtre | AP par enregistrement | Rappel à précision 0,5 |
|---|---|---|---|---|
| Perch | validation croisée | 0,857 | 0,930 | 0,872 |
| Perch | test | 0,740 | 0,651 | 0,899 |
| BirdNET | validation croisée | 0,832 | 0,923 | 0,845 |
| BirdNET | test | 0,743 | 0,733 | 0,896 |

Pour chaque format, le tableau donne la plus basse des bornes basses sur les deux jeux, les deux cas et les trois métriques. Le détail complet est dans `tableaux.md`.

| Format | Perch : plus basse borne | perte mesurable ? | BirdNET : plus basse borne | perte mesurable ? |
|---|---|---|---|---|
| f16_m3 | −0,008 | oui, −0,0003 [−0,0011 ; −0,0000] (AP fenêtre au test, transfert) | −0,017 | non |
| **int8_dim** | **−0,004** | **non** | **−0,006** | **non** |
| int8_vec | −0,005 | non | −0,009 | non |
| int6_dim | −0,005 | non | −0,009 | non |
| int5_dim | −0,027 | non, mais borne sous −0,01 (rappel au test) | −0,024 | non, mais borne sous −0,01 |
| int4_dim | −0,025 | non, bornes sous −0,01 | −0,018 | oui : AP fenêtre −0,001 [−0,003 ; −0,000] en validation croisée et −0,005 [−0,008 ; −0,000] au test (transfert) |
| pca512 | −0,027 | non, bornes sous −0,01 | −0,076 | non, bornes sous −0,01 |
| pca256 | −0,086 | oui : AP fenêtre −0,014 [−0,024 ; −0,006] en validation croisée, −0,029 [−0,041 ; −0,012] au test | −0,068 | non, intervalles larges |

En INT8 par dimension, les différences elles-mêmes valent au plus 0,0015 en valeur absolue. La tête change sa décision au seuil pour 10 fenêtres sur 9 791 (Perch) et 28 sur 16 593 (BirdNET) en validation croisée, dans un sens comme dans l'autre. Le C choisi est le même que sur le float16 dans tous les folds.

Lecture :

- INT8, avec une échelle par dimension ou par vecteur, reste dans le bruit de la mesure, que la tête soit dédiée au format ou reprise du float16.
- INT6 aussi, mais avec moins de marge.
- À partir d'INT5, les intervalles sortent de la marge de 0,01. À partir d'INT4 (BirdNET) et d'ACP 256 (Perch), on mesure une vraie perte.
- Le float16 arrondi n'apporte rien : à fidélité égale, il est plus gros qu'INT8.
- Sur Perch, un cosinus de 0,98 (INT4) laisse la tête presque intacte en validation croisée, ce qui va dans le sens de l'intuition de Léonard. Mais le test et BirdNET montrent que la marge s'arrête vite. Le cosinus minimal ne suffit pas à conclure ; il suffit en revanche à écarter l'ACP, dont le cosinus est bas et la perte réelle.

## Recommandation pour le script de sauvegarde

- **Format** :
  - pour chaque fichier Parquet du stock, calculer le minimum et le maximum de chaque dimension ;
  - écrire les codes `uint8` = round((x − min) / (max − min) × 255) dans une colonne de liste de taille fixe `uint8[dim]`, avec `window_id`, `recording_id` et `offset_s` inchangés ;
  - ranger les deux vecteurs float32 dans les métadonnées du fichier, ou dans une petite table à côté ;
  - compression : pour Perch, zstd 3 suffit, le niveau 19 ne gagne rien (42,5 % du Parquet dans les deux cas) ; pour BirdNET 3.0.1, zstd 19 gagne 2 points (26 % contre 28 %).
- **Lecture** : x ≈ min + code × (max − min) / 255. Garder dans la copie la fonction de décodage, `formats.dequantize_dim`, et une note sur le format.
- **Taille attendue** : environ 9,5 Go pour les deux stocks (36 % du Parquet actuel), contre 20,2 Go pour une copie float16 sans perte en zstd 19.
- **INT8 par vecteur** est une alternative équivalente, à une fenêtre près : chaque fenêtre se décode seule. C'est utile si l'on sauvegarde au fil de l'encodage, alors que l'échelle par dimension oblige à réécrire la copie d'un fichier dès que sa partition change (`consolidate`). Sa fidélité est un peu plus basse sur BirdNET (plus basse borne −0,009 au lieu de −0,006), et elle change environ deux fois plus de décisions de la tête.

## Limites

- **Une seule tête mesurée**, la logistique, au C choisi par le kit : il est au bord bas de la grille (0,001) dans tous les folds et pour tous les formats. Une tête moins régularisée, ou non linéaire, pourrait être plus sensible au bruit de quantification. La conservation des plus proches voisins (98 à 100 % en INT8) en donne une idée pour les têtes à voisins.
- **Effectifs** : 103 micros en validation croisée, 60 au test. Les intervalles de l'AP par enregistrement et du rappel au test sont larges, de l'ordre de ±0,02 pour les formats bas. Le jeu `test_v1` n'est pas encore gelé (`kit freeze`) : il est seulement exclu de l'entraînement ici.
- **Labels** : ceux de la base au 11/12 (empreinte `93eb465e9b74`). Les fenêtres annotées viennent pour la plupart des stations de 2023 ; les partitions de 2026 entrent dans la fidélité et dans les tailles, mais peu dans les têtes.
- **Tailles extrapolées** à partir de 10 à 12 blocs de 8 192 fenêtres, soit environ 1,6 % (Perch) et 1,2 % (BirdNET) des fenêtres du stock. Le ratio peut varier d'un site à l'autre ; le gain de BirdNET, en particulier, dépend de la part de valeurs nulles.
- **Copie avec perte** : elle sert de secours si le disque est perdu, pas d'archive bit à bit. Une étude qui exige les embeddings exacts (comparaison d'encodeurs au bit près, reprise d'un encodage) devra réencoder l'audio.
- **Code exécuté** : l'arbre de travail du dépôt, au commit 50269f8 pour l'extraction de Perch et d34c3ae pour celle de BirdNET (un commit d'une autre session est arrivé entre les deux), avec des modifications locales de `kit/` non committées par d'autres chantiers. Les comparaisons se font à l'intérieur d'un encodeur, sur les mêmes fenêtres et les mêmes labels : elles n'en dépendent pas. En revanche, les valeurs absolues de l'AP par enregistrement dépendent du calcul de la part écoutée. Les scripts sont ceux du commit qui ajoute ce rapport.
- **Versions** : Python 3.11.16, numpy 1.26.4, pandas 2.3.3, pyarrow 25.0.1, scikit-learn 1.9.1.
- **Durées** : 47 min (Perch) et 62 min (BirdNET) pour l'extraction, sur le disque USB et surtout pour zstd 19 sur 14 formats ; 36 et 25 min pour les mesures.
