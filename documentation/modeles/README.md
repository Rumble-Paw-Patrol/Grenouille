# Registre des modèles

Fichier généré par `uv run python scripts/modeles/registre.py` depuis [registre.yaml](registre.yaml) : ne pas l'éditer à la main. Une fiche par version, jamais effacée ; une évaluation non valide (le modèle avait vu le jeu) reste notée avec sa raison.

Les modèles des tirs, de la pluie et du kwata ont leurs propres fiches : [projets/README.md](projets/README.md).

## Comparaison sur le jeu de test

Comparaison détaillée (fenêtres de 3 s, extraits de 30 s, enregistrements de 2 min, fenêtres natives, fausses alarmes à RNRT à rappel égal) : [comparaison.md](comparaison.md), générée par `uv run python scripts/modeles/comparer.py`. Résumé ci-dessous.

Évaluations valides seulement. test_v1 : tiré au hasard sur des points jamais vus (niveau 1 : nouveaux points de sites connus ; niveau 2 : RNRT, sans A. blanci, d'où les alarmes ; niveau 3 : stations 2023-2024). Périmètre BlanciNet : niveaux 1 et 2 dans les relevés qu'il a traités, 87 fenêtres chantées sur 2 micros seulement. AP par fenêtre de 3 s.

| Modèle | Statut | Entraînement | AP test_v1 | AP niveau 1 | AP niveau 3 | Alarmes RNRT au seuil | AP périmètre BlanciNet | AP BlanciNet, mêmes fenêtres |
|---|---|---|---|---|---|---|---|---|
| Blancibird V0 | prototype, remplacé | annotations_toutes, 40 300 fenêtres, 5 253 chants | — | — | — | — | — | — |
| Blancibird V0.1 | prototype, référence actuelle | lot1, 7 406 fenêtres, 888 chants | 0,66 | 0,72 | 0,75 | 109 | 0,71 | 0,75 |
| Blancibird V0.2 | prototype, essai non retenu | lot1 + vérifications de BV, 7 802 fenêtres, 1 199 chants | 0,65 | 0,70 | 0,77 | 217 | 0,69 | 0,75 |
| Blanciperch V0 | prototype, meilleur à ce jour | lot1, 4 081 fenêtres, 545 chants | 0,78 | 0,86 | 0,80 | 210 | 0,86 | 0,75 |
| Blancibird V3 | prototype, meilleur BirdNET à ce jour | lot1, 7 352 fenêtres, 888 chants | 0,78 | 0,77 | 0,82 | 90 | 0,76 | 0,75 |

## Jeux d'évaluation

- **test_v1** : Jeu de test du plan : enregistrements de 2 min entiers tirés au hasard par strate (niveau × site × tranche horaire × période), sur les points tenus à l'écart de l'entraînement, écoutés en extraits de 30 s par Léonard. 982 extraits, 60 points.
- **test_v1_perimetre_blancinet** : test_v1 restreint aux relevés que BlanciNet a traités (CDR, Mataroni, Patawa Ouest, RNRT ; niveaux 1 et 2 sans Patawa Est) : 616 extraits, 6 137 fenêtres, 87 chantées, toutes sur 2 micros de Mataroni et 10 extraits. Sert à comparer à BlanciNet ; trop peu de points chantés pour classer deux modèles proches.
- **lot1** : Lot d'entraînement 1 du plan : extraits de 30 s tirés au hasard sur les points d'entraînement (3 par point 2026, 50 par station 2023), écoutés par Léonard. 433 extraits.
- **annotations_toutes** : Toutes les annotations de la base au moment de l'entraînement (lot 1, test_v1, écoutes ciblées, vérifications de BV des Excel BlanciNet) et négatifs présumés.

## Blancibird V0 (`blancibird-v0`)

**prototype, remplacé** — 2026-12-02 — parent : aucun

Premier prototype : sonde linéaire (logistique) sur les embeddings BirdNET 2.4, entraînée sur toute la base, sans tenir compte du plan d'annotation.

### Encodeur

- **id** : birdnet-bacpipe1.3.5
- **modele** : BirdNET 2.4 (embeddings de l'avant-dernière couche), via bacpipe 1.3.5
- **dimension** : 1 024
- **echantillonnage_hz** : 48 000
- **fenetre_s** : 3,000
- **pas_s** : 1,500
- **canal** : 0 par défaut ; canal 1 pour les micros à piste 0 sourde (règles channel_rules de l'encodeur en base)
- **portes_amont** : aucune

### Tête

- **type** : régression logistique (sonde linéaire)
- **pretraitement** : standardisation (moyenne 0, écart type 1, apprise sur l'entraînement)
- **regularisation** : L2
- **classes** : équilibrées (class_weight balanced)
- **choix_C** : validation croisée interne groupée par point d'écoute, règle one_se, grille [0.001, 0.01, 0.1, 1, 10]
- **C_retenu** : 0,001
- **graine** : 0
- **code** : kit/heads/head.py (train_head, fit_logistic)

### Entraînement

- **jeu** : annotations_toutes
- **fenetres** : 40 300
- **positives** : 5 253
- **negatifs_annotes** : 31 867
- **negatifs_presumes** : 3 180
- **points** : 157
- **empreinte** : 5add174417bca590
- **details** :
  - toutes les fenêtres étiquetées de la base, test_v1 compris (982 extraits), aucun jeu gelé n'existait
  - 475 vérifications de BV (Excel BlanciNet) apprises comme labels (345 chants, 130 non-chants)
  - 3 180 négatifs présumés (fenêtres jamais écoutées, 20 par enregistrement positif, au plus près du chant)
  - écoutes ciblées comprises (doutes, sons étouffés, bascules, écartés de BlanciNet…)
- **commande** : kit blanci train (tête interne v1 en base)

### Seuil

- **methode** : précision 0,5 visée sur les scores hors-fold, au niveau de l'enregistrement
- **logit** : 0,377
- **probabilite** : 0,593
- **note** : la tête en base porte aussi un seuil à précision 0,1 (logit −8,32)

### Artefacts

- **tete** : models_pc/head/birdnet-bacpipe1.3.5-v1
- **sha256** : 5707a92bacb7e0c3
- **base** : modèle birdnet-bacpipe1.3.5:head:v1 de la table models
- **plis_validation_croisee** : data/reports/comparaison_biophonia/plis_blancibird_v0 (rejoués à l'identique par scripts/comparaison_biophonia/oof_blancibird.py, commit 7e6f9f3)

### Particularités

- C retenu au bord inférieur de la grille (0,001) ; une régularisation plus forte n'a pas été essayée
- apprend autant le micro que le chant (AP 0,90 sur ce qu'il a vu, 0,57 sur un point jamais entendu)

### Évaluations

- **annotations_toutes** — validation croisée 5 plis groupés par point d'écoute, AP par enregistrement (n_pos 185, n_neg 789) — valide — 2026-12-02
  - **metriques** :
    - **ap** : 0,722
    - **ap_ic95** : [0,656 ; 0,787]
    - **rappel_p0.5** : 0,822
- **test_v1_perimetre_blancinet** — tête hors point (pli de validation croisée qui n'a jamais vu le micro de la fenêtre) — **non valide** : les autres points de test_v1 étaient dans l'entraînement du pli ; seul le micro jugé est inédit — 2026-12-03, commit `cb35320`
  - **metriques** :
    - **fenetres** : 6 137
    - **positives** : 87
    - **ap** : 0,378
    - **auc** : 0,945
- **test_v1_perimetre_blancinet** — tête finale — **non valide** : a appris ces fenêtres (en échantillon) — 2026-12-03, commit `cb35320`
  - **metriques** :
    - **fenetres** : 6 137
    - **positives** : 87
    - **ap** : 0,951
    - **auc** : 0,999
- **comparatif BlanciNet, préréglage « Le plus propre » (lot 1 + test_v1 dans le périmètre de BlanciNet)** — tête hors point, fenêtres — **non valide** : mêmes réserves que ci-dessus — 2026-12-02, commit `7e6f9f3`
  - **metriques** :
    - **fenetres** : 2 752
    - **positives** : 233
    - **ap** : 0,570
    - **ap_blancinet** : 0,820

## Blancibird V0.1 (`blancibird-v0.1`)

**prototype, référence actuelle** — 2026-12-03 — parent : blancibird-v0

Même encodeur et même tête que V0, entraînée selon le plan : lot 1 seul, sans négatifs présumés, jugée sur test_v1 jamais vu.

### Encodeur

- **id** : birdnet-bacpipe1.3.5
- **modele** : BirdNET 2.4 (embeddings de l'avant-dernière couche), via bacpipe 1.3.5
- **dimension** : 1 024
- **echantillonnage_hz** : 48 000
- **fenetre_s** : 3,000
- **pas_s** : 1,500
- **canal** : 0 par défaut ; canal 1 pour les micros à piste 0 sourde (règles channel_rules de l'encodeur en base)
- **portes_amont** : aucune

### Tête

- **type** : régression logistique (sonde linéaire)
- **pretraitement** : standardisation (moyenne 0, écart type 1, apprise sur l'entraînement)
- **regularisation** : L2
- **classes** : équilibrées (class_weight balanced)
- **choix_C** : validation croisée interne groupée par point d'écoute, règle one_se, grille [0.001, 0.01, 0.1, 1, 10]
- **C_retenu** : 0,001
- **graine** : 0
- **code** : kit/heads/head.py (train_head, fit_logistic)

### Entraînement

- **jeu** : lot1
- **extraits** : 433
- **fenetres** : 7 406
- **positives** : 888
- **negatifs_annotes** : 6 518
- **negatifs_presumes** : 0
- **points** : 95
- **annotateurs** :
  - Léonard
- **empreinte** : 0db3974475c3f813
- **details** :
  - fenêtres du stock (pas 1,5 s) entièrement contenues dans un extrait du lot 1
  - étiquette par la règle des intervalles sur toutes les écoutes de l'enregistrement (une réécoute plus récente l'emporte)
  - fenêtres incertaines et bords écartés ; aucun label de fenêtre (ni BV, ni signalements), aucune écoute ciblée
  - contrôle : aucun point ni enregistrement commun avec test_v1
- **commande** : uv run python scripts/comparaison_biophonia/blancibird_v0_1.py
- **commit** : cb35320

### Seuil

- **methode** : précision 0,5 visée sur les scores hors-fold du lot 1, au niveau de la fenêtre
- **logit** : −0,635
- **probabilite** : 0,346
- **rappel_hors_fold** : 0,757

### Artefacts

- **tete** : models_pc/head/blancibird-v0.1
- **sha256** : bf9b3bb5445c6108
- **sorties** : data/reports/comparaison_biophonia/blancibird_v0_1 (resume.json, test.parquet, oof_lot1.parquet)
- **base** : non enregistrée dans la table models (kit blanci score ne la prend pas par défaut)

### Particularités

- C retenu au bord inférieur de la grille (0,001), comme V0
- 5 fois moins de fenêtres que V0, mais meilleure sur des points jamais vus (0,71 contre 0,38 dans le périmètre de BlanciNet)
- trop d'alarmes sur un site sans A. blanci (RNRT : 109 fenêtres au seuil sur 3 302)

### Évaluations

- **lot1** — validation croisée 5 plis groupés par point, fenêtres — valide — 2026-12-03
  - **metriques** :
    - **ap** : 0,723
- **test_v1** — tête finale, fenêtres, tous niveaux — valide — 2026-12-03, commit `c83efca`
  - **metriques** :
    - **fenetres** : 9 726
    - **positives** : 484
    - **points** : 60
    - **ap** : 0,660
    - **auc** : 0,935
  - **par_niveau** :
    - **niveau1** :
      - **fenetres** : 3 315
      - **positives** : 87
      - **ap** : 0,716
      - **auc** : 0,976
    - **niveau2** :
      - **fenetres** : 3 302
      - **positives** : 0
      - **fausses_alarmes_au_seuil** : 109
    - **niveau3** :
      - **fenetres** : 3 109
      - **positives** : 397
      - **ap** : 0,747
      - **auc** : 0,901
- **test_v1_perimetre_blancinet** — tête finale, fenêtres ; BlanciNet sur les mêmes fenêtres (0 sous 0,1) — valide — 2026-12-03, commit `c83efca`
  - **metriques** :
    - **fenetres** : 6 137
    - **positives** : 87
    - **ap** : 0,710
    - **auc** : 0,983
    - **ap_extraits** : 0,826
    - **faux_positifs_au_seuil** : 340
    - **positives_sous_seuil** : 8
    - **faux_positifs_a_rappel_0.80** : 103
  - **comparaison_blancinet** :
    - **ap** : 0,748
    - **auc** : 0,896
    - **ecart_ap** : −0,038
    - **ecart_ic95** : [−0,125 ; 0,118]
    - **p** : 0,840
    - **note** : 87 chants sur 2 micros : pas de puissance
- **test_v1 niveau 3, à l'échelle de l'enregistrement** — score maximum de l'enregistrement contre notre annotation ; BlanciNet = activité horaire de 20241227_summary_byrec.xlsx (version 2024) — valide — 2026-12-03
  - **metriques** :
    - **enregistrements** : 80
    - **avec_chant** : 22
    - **auc** : 0,851
    - **ap** : 0,817
    - **auc_blancinet_horaire** : 0,795

## Blancibird V0.2 (`blancibird-v0.2`)

**prototype, essai non retenu** — 2026-12-03 — parent : blancibird-v0.1

V0.1 plus les vérifications de BV des Excel BlanciNet prises hors des points de test. Question : ces fenêtres choisies par BlanciNet aident-elles ? Réponse : non.

### Encodeur

- **id** : birdnet-bacpipe1.3.5
- **modele** : BirdNET 2.4 (embeddings de l'avant-dernière couche), via bacpipe 1.3.5
- **dimension** : 1 024
- **echantillonnage_hz** : 48 000
- **fenetre_s** : 3,000
- **pas_s** : 1,500
- **canal** : 0 par défaut ; canal 1 pour les micros à piste 0 sourde (règles channel_rules de l'encodeur en base)
- **portes_amont** : aucune

### Tête

- **type** : régression logistique (sonde linéaire)
- **pretraitement** : standardisation (moyenne 0, écart type 1, apprise sur l'entraînement)
- **regularisation** : L2
- **classes** : équilibrées (class_weight balanced)
- **choix_C** : validation croisée interne groupée par point d'écoute, règle one_se, grille [0.001, 0.01, 0.1, 1, 10]
- **C_retenu** : 0,001
- **graine** : 0
- **code** : kit/heads/head.py (train_head, fit_logistic)

### Entraînement

- **jeu** : lot1 + vérifications de BV
- **fenetres** : 7 802
- **positives** : 1 199
- **negatifs_presumes** : 0
- **points** : 96
- **annotateurs** :
  - Léonard
  - BV (Benoît)
- **empreinte** : 5767143d7edacb65
- **details** :
  - lot 1 comme V0.1 (7 406 fenêtres)
  - 396 vérifications de BV (311 chants), fenêtre du stock de même début, hors points de test_v1 ; le lot 1 l'emporte sur une fenêtre commune
  - correction du 25/12/2026 : l'exclusion portait sur les 60 points d'écoute de test_v1, pas sur les 67 points de test de la partition ; une fenêtre sans A. blanci d'un point de test de RNRT est donc très probablement entrée dans l'entraînement
- **commande** : uv run python scripts/comparaison_biophonia/blancibird_v0_1.py --bv
- **commit** : c83efca

### Seuil

- **methode** : précision 0,5 visée sur les scores hors-fold de tout l'entraînement (vérifications comprises)
- **logit** : −1,045
- **probabilite** : 0,260
- **note** : seuil abaissé par les chants faciles des vérifications ; le choisir sur le lot 1 seul la prochaine fois

### Artefacts

- **tete** : models_pc/head/blancibird-v0.2
- **sha256** : cd281ce46841af47
- **sorties** : data/reports/comparaison_biophonia/blancibird_v0_2

### Particularités

- au même seuil que V0.1, autant d'alarmes à RNRT (111) ; à son propre seuil, deux fois plus (217)

### Évaluations

- **test_v1** — tête finale, fenêtres, tous niveaux — valide — 2026-12-03, commit `c83efca`
  - **metriques** :
    - **fenetres** : 9 726
    - **positives** : 484
    - **points** : 60
    - **ap** : 0,653
    - **auc** : 0,930
  - **par_niveau** :
    - **niveau1** :
      - **fenetres** : 3 315
      - **positives** : 87
      - **ap** : 0,696
      - **auc** : 0,965
    - **niveau2** :
      - **fenetres** : 3 302
      - **positives** : 0
      - **fausses_alarmes_au_seuil** : 217
    - **niveau3** :
      - **fenetres** : 3 109
      - **positives** : 397
      - **ap** : 0,766
      - **auc** : 0,906
- **test_v1_perimetre_blancinet** — tête finale, fenêtres — valide — 2026-12-03, commit `c83efca`
  - **metriques** :
    - **fenetres** : 6 137
    - **positives** : 87
    - **ap** : 0,691
    - **auc** : 0,976
    - **ap_extraits** : 0,795
    - **faux_positifs_au_seuil** : 610
    - **positives_sous_seuil** : 8
    - **faux_positifs_a_rappel_0.80** : 133
  - **comparaison_blancinet** :
    - **ap** : 0,748
    - **ecart_ap** : −0,057
    - **ecart_ic95** : [−0,123 ; 0,048]
    - **p** : 0,910

## Blanciperch V0 (`blanciperch-v0`)

**prototype, meilleur à ce jour** — 2026-12-03 — parent : blancibird-v0.1

Protocole de V0.1 (lot 1 seul, sans négatifs présumés, jugé sur test_v1) avec l'encodeur Perch v2 à la place de BirdNET 2.4. Seul l'encodeur change.

### Encodeur

- **id** : perch_v2-bacpipe1.3.5
- **modele** : Perch v2 (Google), embeddings via bacpipe 1.3.5
- **dimension** : 1 536
- **echantillonnage_hz** : 32 000
- **fenetre_s** : 5,000
- **pas_s** : 2,500
- **canal** : 0 par défaut ; règles de canal de l'encodeur en base
- **portes_amont** : aucune
- **stock** : F:/data/embeddings/perch_v2-bacpipe1.3.5 (ancien dossier de stock, pas paths.embeddings du PC) ; couvre 99 % du lot 1 et de test_v1

### Tête

- **type** : régression logistique (sonde linéaire)
- **pretraitement** : standardisation (moyenne 0, écart type 1, apprise sur l'entraînement)
- **regularisation** : L2
- **classes** : équilibrées (class_weight balanced)
- **choix_C** : validation croisée interne groupée par point d'écoute, règle one_se, grille [0.001, 0.01, 0.1, 1, 10]
- **C_retenu** : 0,001
- **graine** : 0
- **code** : kit/heads/head.py (train_head, fit_logistic)

### Entraînement

- **jeu** : lot1
- **extraits** : 433
- **fenetres** : 4 081
- **positives** : 545
- **negatifs_annotes** : 3 536
- **negatifs_presumes** : 0
- **points** : 95
- **annotateurs** :
  - Léonard
- **empreinte** : 5bb5237080b201d8
- **details** :
  - fenêtres de 5 s du stock entièrement contenues dans un extrait du lot 1, étiquetées par la règle des intervalles
  - moins de fenêtres que V0.1 (fenêtres plus longues), mêmes extraits
- **commande** : uv run python scripts/comparaison_biophonia/blancibird_v0_1.py --encodeur perch_v2-bacpipe1.3.5 --racine F:/data/embeddings --nom "Blanciperch V0"
- **commit** : bd64673

### Seuil

- **methode** : précision 0,5 visée sur les scores hors-fold du lot 1, fenêtres de 5 s
- **logit** : −1,255
- **probabilite** : 0,222
- **rappel_hors_fold** : 0,881

### Artefacts

- **tete** : models_pc/head/blanciperch-v0
- **sha256** : 4714fcc5a43de02b
- **sorties** : data/reports/comparaison_biophonia/blanciperch_v0

### Particularités

- C retenu au bord inférieur de la grille (0,001), comme les versions BirdNET ; AP de validation interne 0,83 à C = 0,001
- jugée sur les fenêtres de 3 s de V0.1 : score d'une fenêtre de 3 s = maximum des fenêtres Perch de 5 s qui la recouvrent d'au moins 1,5 s (contexte plus large que BirdNET et BlanciNet) ; 80 fenêtres de 3 s sans fenêtre Perch écartées
- rappel de 100 % dans le périmètre de BlanciNet pour 141 faux positifs sur 5 970 fenêtres (V0.1 : 1 511)
- trop d'alarmes à son seuil sur un site sans A. blanci (RNRT : 210 sur 3 262), comme les autres versions

### Évaluations

- **lot1** — validation croisée 5 plis groupés par point, fenêtres de 5 s — valide — 2026-12-03
  - **metriques** :
    - **ap** : 0,833
- **test_v1** — tête finale, fenêtres de 3 s de V0.1 (maximum des fenêtres Perch qui les recouvrent), tous niveaux — valide — 2026-12-03
  - **metriques** :
    - **fenetres** : 9 646
    - **positives** : 484
    - **points** : 60
    - **ap** : 0,779
    - **auc** : 0,969
    - **faux_positifs_a_rappel_1.0** : 5 988
  - **par_niveau** :
    - **niveau1** :
      - **fenetres** : 3 275
      - **positives** : 87
      - **ap** : 0,860
      - **auc** : 0,995
    - **niveau2** :
      - **fenetres** : 3 262
      - **positives** : 0
      - **fausses_alarmes_au_seuil** : 210
    - **niveau3** :
      - **fenetres** : 3 109
      - **positives** : 397
      - **ap** : 0,803
      - **auc** : 0,947
- **test_v1_perimetre_blancinet** — tête finale, mêmes fenêtres de 3 s que BlanciNet — valide — 2026-12-03
  - **metriques** :
    - **fenetres** : 6 057
    - **positives** : 87
    - **ap** : 0,863
    - **auc** : 0,998
    - **ap_extraits** : 0,933
    - **faux_positifs_au_seuil** : 614
    - **positives_sous_seuil** : 0
    - **faux_positifs_a_rappel_0.80** : 9
    - **faux_positifs_a_rappel_0.95** : 108
    - **faux_positifs_a_rappel_1.0** : 141
  - **comparaison_blancinet** :
    - **ap** : 0,748
    - **auc** : 0,896
    - **ecart_ap** : 0,115
    - **ecart_ic95** : [0,014 ; 0,470]
    - **p** : 0,002
    - **note** : 87 chants sur 2 micros : intervalle bootstrap par point peu fiable

## Blancibird V3 (`blancibird-v3`)

**prototype, meilleur BirdNET à ce jour** — 2026-12-07 — parent : blancibird-v0.1

Protocole de V0.1 (lot 1 seul, sans négatifs présumés, jugé sur test_v1) avec l'encodeur BirdNET+ V3.0.1 à la place de BirdNET 2.4. Seul l'encodeur change. Le 3 du nom désigne l'encodeur, pas une troisième génération : c'est un prototype, comme les V0.

### Encodeur

- **id** : birdnet_v3_0-3.0.1
- **modele** : BirdNET+ V3.0.1 finale (Zenodo 24362980), embeddings seulement, ONNX sur OpenVINO en float32
- **dimension** : 1 280
- **echantillonnage_hz** : 32 000
- **fenetre_s** : 3,000
- **pas_s** : 1,500
- **canal** : 0 par défaut ; règles de canal de l'encodeur en base (même piste que le stock BirdNET 2.4 sur les 654 enregistrements des deux jeux)
- **portes_amont** : aucune
- **stock** : F:/data/embeddings_pc/birdnet_v3_0-3.0.1

### Tête

- **type** : régression logistique (sonde linéaire)
- **pretraitement** : standardisation (moyenne 0, écart type 1, apprise sur l'entraînement)
- **regularisation** : L2
- **classes** : équilibrées (class_weight balanced)
- **choix_C** : validation croisée interne groupée par point d'écoute, règle one_se, grille [0.001, 0.01, 0.1, 1, 10]
- **C_retenu** : 0,001
- **graine** : 0
- **code** : kit/heads/head.py (train_head, fit_logistic)

### Entraînement

- **jeu** : lot1
- **extraits** : 433
- **fenetres** : 7 352
- **positives** : 888
- **negatifs_annotes** : 6 464
- **negatifs_presumes** : 0
- **points** : 95
- **annotateurs** :
  - Léonard
- **empreinte** : 37972224221e8a4a
- **details** :
  - mêmes extraits que V0.1, fenêtres de 3 s au pas de 1,5 s, étiquetées par la règle des intervalles
  - 54 fenêtres négatives de moins que V0.1 (3 enregistrements marqués étouffés à l'annotation, absents du stock BirdNET 3.0.1)
  - contrôle : aucun point ni enregistrement commun avec test_v1
- **commande** : uv run python scripts/comparaison_biophonia/blancibird_v0_1.py --encodeur birdnet_v3_0-3.0.1 --nom "Blancibird V3"
- **commit** : 6a38792

### Seuil

- **methode** : précision 0,5 visée sur les scores hors-fold du lot 1, au niveau de la fenêtre
- **logit** : −0,833
- **probabilite** : 0,303
- **rappel_hors_fold** : 0,800

### Artefacts

- **tete** : models_pc/head/blancibird-v3
- **sha256** : a213ce612f3ba3a9
- **sorties** : data/reports/comparaison_biophonia/blancibird_v3
- **base** : non enregistrée dans la table models

### Particularités

- C retenu au bord inférieur de la grille (0,001), comme les autres versions ; AP de validation interne 0,74 à C = 0,001
- 3 enregistrements étouffés de test_v1, sans chant, absents du stock (120 fenêtres de 3 s non jugées)
- les derniers chants sont notés très bas : dans le périmètre de BlanciNet, 162 faux positifs à 80 % de rappel, mais 1 042 à 95 % et 3 780 à 100 % sur 5 930 négatifs (Blanciperch V0 : 9, 108 et 141)
- moins d'alarmes à son seuil sur le site sans A. blanci que les versions précédentes (RNRT : 90 sur 3 262), à un seuil qui n'est pas le leur
- écarts d'AP sur les fenêtres de 3 s communes, bootstrap apparié par point (B = 1 000) : avec V0.1 +0,12 [+0,01 ; +0,32] ; avec Blanciperch V0 +0,00 [−0,09 ; +0,08] ; les chants de test_v1 ne viennent que de 6 points, aucun écart n'est solide

### Évaluations

- **lot1** — validation croisée 5 plis groupés par point, fenêtres — valide — 2026-12-07
  - **metriques** :
    - **ap** : 0,770
- **test_v1** — tête finale, fenêtres de 3 s, tous niveaux — valide — 2026-12-07, commit `6a38792`
  - **metriques** :
    - **fenetres** : 9 606
    - **positives** : 484
    - **points** : 60
    - **ap** : 0,783
    - **auc** : 0,957
    - **faux_positifs_a_rappel_1.0** : 8 679
  - **par_niveau** :
    - **niveau1** :
      - **fenetres** : 3 235
      - **positives** : 87
      - **ap** : 0,769
      - **auc** : 0,951
    - **niveau2** :
      - **fenetres** : 3 262
      - **positives** : 0
      - **fausses_alarmes_au_seuil** : 90
    - **niveau3** :
      - **fenetres** : 3 109
      - **positives** : 397
      - **ap** : 0,823
      - **auc** : 0,941
- **test_v1_perimetre_blancinet** — tête finale, mêmes fenêtres de 3 s que BlanciNet — valide — 2026-12-07, commit `6a38792`
  - **metriques** :
    - **fenetres** : 6 017
    - **positives** : 87
    - **ap** : 0,765
    - **auc** : 0,966
    - **ap_extraits** : 0,909
    - **faux_positifs_au_seuil** : 417
    - **positives_sous_seuil** : 11
    - **faux_positifs_a_rappel_0.80** : 162
    - **faux_positifs_a_rappel_0.95** : 1 042
    - **faux_positifs_a_rappel_1.0** : 3 780
  - **comparaison_blancinet** :
    - **ap** : 0,748
    - **auc** : 0,896
    - **ecart_ap** : 0,017
    - **ecart_ic95** : [−0,047 ; 0,195]
    - **p** : 0,610
    - **note** : 87 chants sur 2 micros : pas de puissance

## Références externes

### BlanciNet v0.1.0 (Biophonia)

Détecteur de Biophonia. Scores reçus en deux Excel (dataset1BV, dataset2_verifBV), fenêtres de 3 s, seulement ≥ 0,1, sur quatre relevés 2025-2026 (CDR relevé 1, Patawa Ouest relevé 2, Mataroni relevé 3, RNRT relevé 5). Données d'entraînement inconnues (la campagne 2023-2024 a été analysée par une version de décembre 2024 : 20241227_summary_byrec.xlsx). Vérifications des Excel faites par BV (Benoît).

- rien sous 0,1 ; une fenêtre absente compte 0 ; pour un enregistrement absent d'un relevé, on suppose que BlanciNet l'a traité
- données d'entraînement inconnues, demandées à Biophonia

- **test_v1_perimetre_blancinet** — valide : probable (enregistrements 2025-2026, postérieurs à son entraînement selon Léonard) — 2026-12-03
  - **metriques** :
    - **fenetres** : 6 137
    - **positives** : 87
    - **ap** : 0,748
    - **auc** : 0,896
    - **ap_extraits** : 0,803
    - **positives_sous_0.1** : 17
    - **faux_positifs_0.1** : 296
    - **faux_positifs_0.5** : 18
    - **positives_sous_0.5** : 27
    - **fausses_alarmes_rnrt_0.5** : 2
