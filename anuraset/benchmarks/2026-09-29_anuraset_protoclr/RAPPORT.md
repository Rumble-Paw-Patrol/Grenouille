# Benchmark 02 — Têtes et régularisations sur AnuraSet, un site à la fois (protoclr)

> **Note de l'audit du 10/10/2026 :** les p-valeurs de ce rapport sont calculées par amorçage avec 1 000 tirages, selon p = 2·k/n. Quand aucun tirage ne traverse 0, p vaut 0. Environ la moitié des comparaisons sont dans ce cas et sortent « significatives après Holm ». Avec le calcul corrigé, p = 2·(k+1)/(n+1) a un plancher, et plus aucune comparaison ne survivrait à Holm sur les 65 comparaisons de chaque niveau (fenêtre et enregistrement). Les intervalles de confiance restent valables. Lire « après Holm » comme « intervalle à 95 % qui exclut 0 », en attendant une relance avec plus de tirages.

29/09/2026 · commit `aef9603` · statut : **indicateur** (d'autres anoures qu'A. blanci ; 2 à 3 sites par espèce ; un seul tirage).

> **Corrigé le 25/12/2026 :** les rappels « au seuil choisi sur place » du texte venaient d'un seuil unique choisi sur tous les sites réunis. Avec un vrai seuil par site, la logistique reste à 0,00 sur PITAZU, mais atteint 0,12 sur LEPLAT à INCT4 et 0,87 sur DENMIN (0,51 avec le seuil unique). Le gain de la LDA sur PHYCUV est de +0,19, pas +0,18.

> **Portée :** AnuraSet, 5 anoures du Brésil à note brève (fréquence dominante 1,6 à 6,3 kHz), 4 sites, un seul modèle d'enregistreur. Les règles tirées ici (seuil qui ne voyage pas d'un site à l'autre, positifs à annoter par site, classement des encodeurs et des têtes) valent pour ce banc ; elles restent à vérifier sur les cibles et les données de chaque détecteur, A. blanci compris.

## En bref

- **protoclr sépare mal ces anoures** : logistique, AP poolée 0,14 à 0,57 sur 4 espèces sur 5 (perch_v2 : 0,74 à 0,91, benchmark 01) ; seule BOAFAB reste haute (0,85 contre 0,97).
- **Le classement des têtes n'est pas celui de perch_v2** : la LDA régularisée (`lda_shrunk`) arrive en tête du rang moyen (+0,18 sur PITAZU et +0,19 sur PHYCUV, Holm), mais perd 0,16 sur DENMIN et 0,10 sur LEPLAT. Aucune tête ne gagne partout.
- **Sur PITAZU et LEPLAT, le seuil ne voyage pas, et n'aide presque pas sur place** : rappel à précision 0,5 de la logistique nul avec un seuil choisi ailleurs, et presque nul même sur place : 0,00 sur PITAZU, 0,12 au mieux sur LEPLAT (INCT4). Sur DENMIN, au contraire, un seuil par site fait passer le rappel de 0,13 à 0,87 ; ce gain vient tout entier d'INCT17, où près de la moitié des fenêtres du tirage sont positives (0,00 sur place à INCT20955 et INCT4).
- **Amorcer un site presque vide ne marche pas** : PITAZU à INCT41, AP ≤ 0,05 pour toutes les têtes (part de positives du tirage ≈ 0,05 : le hasard).
- Encodage 25 min (fenêtres de 6 s), têtes 7 à 11 min par espèce.

## 1. Question

Sur le protocole du benchmark 01, qu'apporte protoclr — petit encodeur (384 dimensions) appris par apprentissage de prototypes sur des chants d'oiseaux — comme représentation, et le classement des têtes tient-il d'un encodeur à l'autre ?

## 2. Données

Mêmes enregistrements que le benchmark 01 (1 599 : chants datés + fichiers sans espèce, aucun drapeau QC écarté, n° 141), mêmes 5 espèces. **Fenêtres de 6 s** (fenêtre native de protoclr dans bacpipe), jointives : 15 970 fenêtres au lieu de 19 166 ; les positives changent donc un peu (figure 1 ; PITAZU à INCT41 : 29, LEPLAT à INCT4 : 76).

![Fenêtres positives par site](figures/1_positifs_par_site.png)

*Figure 1 — Fenêtres positives de chaque espèce, par site.*

## 3. Pipeline et choix

Identiques au benchmark 01 (tableau §3 de `2026-09-28_anuraset_perch_v2/RAPPORT.md`) sauf :

| Étape | Choix | Pourquoi |
|---|---|---|
| Encodeur | protoclr (bacpipe 1.3.5, torch CPU), 384 dimensions, 16 kHz | encodeur léger du §2 |
| Fenêtres | 6 s jointives | fenêtre imposée par le modèle |
| Amorçage | par site : AP du site, rappel **et précision obtenue** au seuil de précision 0,5 choisi sur les scores hors-fold des autres sites | le rappel que verrait un site neuf sans annotation ; pour la précision, voir la note ci-dessous (`donnees/amorcage.csv`) |

**Précision du tirage et précision du site** (ajout du 21/12/2026) : l'AP du site, le seuil et la précision obtenue sont mesurés sur le tirage du benchmark (20 fenêtres négatives par positive et par site), pas sur toutes les fenêtres du site. Sur le site entier, chaque faux positif du tirage en vaut 2,7 à INCT4 pour LEPLAT (4 090 négatives, 1 520 tirées) et 6,2 à INCT41 pour PITAZU (3 580, 580 tirées). `precision_site` (`donnees/amorcage.csv`, calculée par `anuraset/calcul/prevalence.py`) estime la précision sur toutes les fenêtres du site : c'est elle que verrait un site neuf. Elle suppose les faux positifs du tirage représentatifs du site ; sans aucun faux positif au tirage (précision 1,00), elle reste à 1,00 et ne dit rien. Le rappel ne change pas.

## 4. Résultats

![Tableau des têtes](figures/4_tableau_tetes.png)

*Figure 2 — AP poolée · AP moyenne par site. En couleur : écart à la logistique significatif (Holm) et d'au moins 0,02.*

![AP par site tenu à l'écart](figures/2_ap_par_site.png)

*Figure 3 — AP de chaque tête sur chaque site tenu à l'écart.*

![AP poolée contre AP par site](figures/3_poolee_contre_site.png)

*Figure 4 — AP poolée contre AP moyenne par site.*

![Amorçage](figures/5_amorcage.png)

*Figure 5 — Sites presque vides : AP du site · rappel / précision au seuil choisi ailleurs, sur le tirage → estimée sur tout le site (rappel au seuil choisi sur place).*

Logistique, AP poolée, comparée au benchmark 01 :

| | DENMIN | PITAZU | PHYCUV | LEPLAT | BOAFAB |
|---|---|---|---|---|---|
| perch_v2 | 0,91 | 0,74 | 0,89 | 0,79 | 0,97 |
| protoclr | 0,57 | 0,24 | 0,14 | 0,33 | 0,85 |
| protoclr, meilleure tête | 0,62 (R18, focal) | 0,42 (LDA) | 0,33 (LDA) | 0,42 (prototype) | 0,88 (LDA) |

Rappel à précision 0,5 au seuil choisi sur les autres sites, logistique (entre parenthèses : seuil unique choisi sur tous les sites réunis, optimiste) : DENMIN 0,13 (0,51), PITAZU 0,00 (0,00), PHYCUV 0,12 (0,04), LEPLAT 0,00 (0,00), BOAFAB 0,87 (0,87).

## 5. Hypothèses

1. **Représentation.** protoclr, appris sur des oiseaux en 16 kHz, porte peu de ce qui distingue ces chants d'anoures du fond : même la meilleure tête reste sous 0,45 sur 3 espèces. BOAFAB, saturée partout, ne départage pas. Test : sonde logistique sur plusieurs fenêtres par enregistrement (niveau enregistrement) pour voir si l'information est là mais diluée dans 6 s.
2. **LDA contre logistique.** Avec un signal faible, la LDA régularisée (covariance commune, rétrécie) estime moins de paramètres que la logistique sur 384 dimensions et se laisse moins tirer vers ce qui est propre aux sites d'apprentissage. Elle perd là où la logistique avait déjà un signal (DENMIN, LEPLAT). Test : même comparaison sur birdnet et perch_bird (benchmarks 03, 05) ; birdmae_base (benchmark 04) montre le même renversement.
3. **Seuil.** Quand l'AP d'un site est proche de sa prévalence, aucun seuil n'atteint 0,5 de précision, ni ailleurs ni sur place : l'amorçage échoue en amont du seuil.
4. **LEPLAT à INCT4, R18 (ACP à 64) : 0,52 d'AP du site** contre 0,25 pour la logistique ; un cas isolé sur 76 positives, le même sens que l'ACP sur PITAZU/INCT41 avec perch_v2 (benchmark 01, hypothèse 4).

## 6. Ce qu'on en retient pour A. blanci

- protoclr ne semble pas un candidat pour la détection d'A. blanci au regard de perch_v2 ; indicateur sur d'autres espèces, à confirmer sur les données ONF si on veut l'écarter.
- Le classement des têtes dépend de l'encodeur : le juger sur l'encodeur retenu, pas sur perch_v2 seul.

## 7. Limites

- Mêmes limites que le benchmark 01 (autres espèces, 2 à 3 sites, bootstrap par enregistrement optimiste, un tirage de négatifs).
- Fenêtres de 6 s : grille et positives différentes de perch_v2 ; la comparaison des AP entre encodeurs mêle représentation et découpage.

## 8. Suites

1. Comparer les quatre encodeurs sur la même logistique (après birdnet et perch_bird).
2. Niveau enregistrement (hypothèse 1).

---

## Annexe — Reproduire

Scripts dans `anuraset/` (encodage, une espèce par processus, rassemblement) :

```
uv pip install --no-deps bacpipe==1.3.5   # puis les modules manquants, torch CPU
python anuraset/encodage/encoder.py protoclr
for sp in DENMIN PITAZU PHYCUV LEPLAT BOAFAB; do OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 \
  python anuraset/calcul/bench.py protoclr-bacpipe1.3.5@o0 $sp sorties/ & done
python anuraset/calcul/rassembler.py sorties/ \
  anuraset/benchmarks/2026-09-29_anuraset_protoclr
uv run --group notebook python anuraset/benchmarks/2026-09-29_anuraset_protoclr/generer.py
```

Réglages non par défaut : `regularization.R37.glmm_grid: [0.3, 1.0, 3.0]` (comme le 01). Holm recalculé sur les 5 espèces ensemble au rassemblement. Stock sur le tag `donnees-anuraset-protoclr`. Durées (CPU, 4 cœurs) : encodage 25 min (dont 9 de calcul, le reste en lecture et rééchantillonnage), têtes 7 à 11 min par espèce (`donnees/durees_s.csv`).
