# Sur quoi le détecteur se trompe-t-il ?

Étude du 25 décembre 2026. Les règles ont été écrites avant les résultats, dans `scripts/erreurs_detecteur/PROTOCOLE.md`.

## La réponse

- **Il signale à tort des sons qui ressemblent à A. blanci.** Quand un « faux ami » est tracé dans l'extrait, BirdNET 2.4 se trompe 30 fois sur 66, contre 27 fois sur 268 sans faux ami. Perch 2.0 se trompe 22 fois sur 66, contre 20 fois sur 268.
- **Il manque les chants faibles.** Pour chacun des deux encodeurs, 13 des 14 chants manqués sont dans la moitié la plus faible des extraits positifs. Aucun des 16 extraits à plusieurs chanteurs n'est manqué, mais ce nombre est trop petit pour démontrer un effet.
- **Les deux encodeurs se trompent en grande partie sur les mêmes extraits.** Ils partagent 28 fausses alertes, là où le hasard en donnerait 9, et 11 chants manqués, là où il en donnerait 3.
- **Rien ne montre que la pluie, les insectes, les oiseaux ou un fond fort provoquent des fausses alertes.** Cela ne prouve pas qu'ils n'en provoquent jamais : ces sons n'ont pas été étiquetés à l'oreille.

Une association n'est pas une cause prouvée : les causes examinées se recouvrent, et les extraits positifs ne sont que 69.

## La méthode

- **Données** : 403 extraits de 30 secondes de lot1 et lot2, sur les points d'écoute d'entraînement. 69 sont positifs, sur 21 points d'écoute ; 334 sont négatifs, sur 93 points. Positif veut dire : dernière version de l'écoute, intervalle encore valable, A. blanci sûr. Les « A. blanci ? » seuls sont écartés, et quatre extraits manquent dans les embeddings de Perch 2.0. Le jeu test_v1 et les résultats du banc encodeurs × têtes n'ont pas été lus.
- **Scores** : un encodeur transforme le son en nombres, et la tête, une régression logistique, en tire une note. Une campagne de pose est mise de côté à la fois, et la tête apprend sur les six autres. Aucun extrait n'est donc noté par un modèle qui connaît sa campagne (principe des blocs, Roberts et al. 2017).
- **Seuil** : choisi sans la campagne jugée, en visant 10 fausses alertes pour 100 extraits négatifs sur les autres campagnes. C'est une cible : sur la campagne jugée, le taux obtenu peut être plus haut (section 1). Tout est refait avec des cibles de 5 et de 20.
- **Comparaison** : pour chaque cause possible, la part d'erreurs avec elle, moins la part sans elle, dans une même campagne, puis en moyenne sur les campagnes (Mantel et Haenszel 1959). Une différence entre sites ne passe donc pas pour un effet de la cause.
- **Marge d'erreur** : intervalle à 95 % par 200 000 tirages avec remise des points d'écoute, et des jours pour les trois stations de 2023. Avec 10 000 tirages, deux p corrigées proches de 0,05 passaient d'un côté ou de l'autre selon le hasard du tirage ; avec 200 000, un second jeu de tirages donne les mêmes verdicts pour toutes les causes et toutes les cibles. Dix causes étaient prévues par type d'erreur ; leurs p sont corrigées ensemble (Holm 1979). Quand un groupe n'a aucune erreur, ces tirages ne le font jamais varier et donneraient une p trop petite : la p vient alors d'un calcul exact, qui répartit la cause au hasard dans chaque campagne, et aucun intervalle n'est donné.
- **Démontré en commun** : même sens et p corrigée sous 0,05 pour les deux encodeurs.

## 1. Les fausses alertes

BirdNET 2.4 en fait 57 sur 334 extraits négatifs, soit 17 % (intervalle de 12 à 23 %). Perch 2.0 en fait 42, soit 13 % (9 à 17 %).

**La cible de 10 % n'est donc pas tenue**, surtout à Mataroni : un seuil choisi sur d'autres campagnes se transporte mal vers une nouvelle.

| Cible | BirdNET 2.4, obtenu | Perch 2.0, obtenu |
|---|---|---|
| 5 % | 34 sur 334 (10 %) | 17 sur 334 (5 %) |
| 10 % (choix principal) | 57 sur 334 (17 %) | 42 sur 334 (13 %) |
| 20 % | 105 sur 334 (31 %) | 104 sur 334 (31 %) |
| 10 %, Mataroni seule | 37 sur 143 (26 %) | 26 sur 143 (18 %) |
| 10 %, les six autres campagnes | 20 sur 191 (10 %) | 16 sur 191 (8 %) |

![Causes possibles des fausses alertes](erreurs-du-detecteur/fausses-alertes.png)

Symbole plein : écart démontré après correction. Symbole vide : non démontré.

| Cause possible | Écart, BirdNET 2.4 | Écart, Perch 2.0 | Commune ? |
|---|---|---|---|
| Un faux ami est tracé | + 34 points (21 à 48) | + 26 points (14 à 39) | oui |
| Pic net dans la bande de l'espèce, comparée à ses voisines | + 23 points (11 à 37) | + 18 points (7 à 29) | oui |
| Pluie ou eau, selon Perch 2.0 | − 8 points (− 19 à 0) | − 10 points (− 17 à − 4) | non |
| Heure de pic de chant (7 h à 9 h, 15 h à 17 h) | − 9 points (− 19 à − 1) | − 6 points (− 15 à + 1) | non |
| Insectes, oiseaux ou grenouille selon Perch 2.0, son continu dans la bande, fond fort, point d'écoute habité | entre − 5 et + 4 points | entre − 5 et + 5 points | non |

**Les deux causes communes vont ensemble, mais chacune compte.** Sans faux ami ni pic net, les fausses alertes sont rares : 9 sur 196 extraits pour BirdNET 2.4 et 5 pour Perch 2.0. Avec les deux, elles montent à 20 et 14 sur 39. Ce croisement a été décidé après les résultats : il décrit, il ne démontre pas.

**« Faux ami » n'est pas une espèce.** C'est l'étiquette posée à l'écoute sur un son qui ressemble à A. blanci. Sur les 72 extraits étudiés qui en portent un (66 négatifs et 6 positifs), le champ « espèce » de la dernière écoute n'est rempli que pour 15 : 13 fois « congénère », une fois « oiseau » et une fois « coléoptère », jamais avec un nom d'espèce. On ne peut donc pas dire quelle espèce trompe le plus le modèle. Une écoute plus ancienne d'un de ces extraits nommait une grenouille de verre (*Hyalinobatrachium cappellei*), mais la dernière version ne garde que « faux ami ». Une fausse alerte peut aussi être un vrai chant que l'oreille a manqué ou pris pour un faux ami.

**La pluie ferait plutôt baisser le score.** L'effet n'est démontré que pour Perch 2.0, il ne l'est plus avec le calcul exact pris comme contrôle, et la mesure de la pluie vient de ce même réseau. Elle suit aussi l'eau courante et les bruits continus. La même tendance chez BirdNET 2.4 n'est pas démontrée.

**Le lieu et l'heure** ne sont que décrits, sans test. Mataroni porte 37 des 57 fausses alertes de BirdNET 2.4 et 26 des 42 de Perch 2.0, pour 143 extraits négatifs sur 334. Le soir (17 h à 20 h), BirdNET 2.4 se trompe 17 fois sur 40 et Perch 2.0 11 fois ; en journée (9 h à 15 h), 2 fois et 1 fois sur 48. Le lieu, l'heure et les espèces présentes changent ensemble : on ne peut pas les séparer ici.

## 2. Les chants manqués

Chaque encodeur manque 14 extraits positifs sur 69, soit 20 % (intervalle de 9 à 31 %).

![Causes possibles des chants manqués](erreurs-du-detecteur/chants-manques.png)

Symbole plein : écart démontré après correction. Symbole vide : non démontré. Symbole sans trait : un des groupes n'a aucun chant manqué, l'intervalle ne se calcule pas.

| Cause possible | Manqués avec, BirdNET 2.4 | Manqués sans | Manqués avec, Perch 2.0 | Manqués sans | Commune ? |
|---|---|---|---|---|---|
| Chant faible (moitié inférieure) | 13 sur 35 | 1 sur 34 | 13 sur 35 | 1 sur 34 | oui |
| Un tracé de qualité C | 7 sur 12 | 7 sur 57 | 7 sur 12 | 7 sur 57 | non démontré |
| Plusieurs chanteurs | 0 sur 16 | 14 sur 53 | 0 sur 16 | 14 sur 53 | non démontré |
| Deux secondes tracées au plus | 10 sur 23 | 4 sur 46 | 10 sur 23 | 4 sur 46 | non démontré |
| Un seul appel | 5 sur 8 | 9 sur 61 | 5 sur 8 | 9 sur 61 | non démontré |
| Chant peu détaché des bandes voisines (recouvrement) | 12 sur 35 | 2 sur 34 | 11 sur 35 | 3 sur 34 | non démontré |
| Un faux ami dans le même extrait | 2 sur 6 | 12 sur 63 | 1 sur 6 | 13 sur 63 | non démontré |
| Fond fort | 9 sur 34 | 5 sur 35 | 7 sur 34 | 7 sur 35 | non démontré |
| Chant plus fort sur l'autre piste | 1 sur 10 | 13 sur 59 | 0 sur 10 | 14 sur 59 | non démontré |
| Hors des heures de pic | 6 sur 24 | 8 sur 45 | 4 sur 24 | 10 sur 45 | non démontré |

**L'effet de la qualité C n'est démontré pour aucun des deux encodeurs, mais il est proche du seuil.** Sa p corrigée vaut 0,065 pour BirdNET 2.4 et 0,056 pour Perch 2.0. Les deux encodeurs manquent chacun 7 extraits sur 12 : rien ne les oppose ici. L'écart est grand, mais il repose sur 12 extraits.

**Faible, bref et mal noté sont souvent le même extrait.** Les deux tiers environ des chants manqués sont à la fois faibles et brefs : 9 sur 14 pour BirdNET 2.4 et 10 sur 14 pour Perch 2.0. Les 7 extraits de qualité C manqués sont tous faibles. L'étude ne peut pas dire laquelle de ces propriétés gêne le modèle. La mesure de la force favorise aussi les longs tracés, parce qu'elle prend le moment le plus fort de ce qui est tracé.

**« Aucun chœur manqué » ne démontre pas que les chœurs sont mieux détectés.** Avec 14 manqués sur 69 extraits, ne tomber sur aucun des 16 chœurs arrive assez souvent par hasard : p = 0,053 pour BirdNET 2.4 et 0,054 pour Perch 2.0 avant correction, 0,32 pour les deux après. Même si ces 16 extraits étaient indépendants, un taux réel de 17 % donnerait encore zéro manqué une fois sur vingt (1 − 0,05^(1/16)). Ils viennent souvent des mêmes points d'écoute, donc la vraie borne est plus haute. Un chœur remplit aussi presque tout l'extrait : si un effet existe, il peut venir de la quantité de chant et non du nombre de mâles.

**La position du chant dans la fenêtre ne change pas le score de façon visible.** On a comparé les fenêtres d'un même extrait qui contiennent un seul appel court. La corrélation de rang entre le score et la distance au centre vaut − 0,06 pour BirdNET 2.4 (− 0,22 à 0,08 ; 153 fenêtres, 35 extraits) et 0,04 pour Perch 2.0 (− 0,24 à 0,29 ; 86 fenêtres, 24 extraits). Un effet modéré reste possible. Ces deux intervalles viennent de 2 000 tirages avec remise des extraits.

## 3. Ce que les deux encodeurs partagent

| Erreur | BirdNET 2.4 | Perch 2.0 | Les deux | Attendu si chacun se trompait de son côté | Excès |
|---|---|---|---|---|---|
| Fausses alertes, sur 334 | 57 | 42 | 28 | 9,3 | + 18,7 (11,0 à 27,3) |
| Chants manqués, sur 69 | 14 | 14 | 11 | 3,3 | + 7,7 (2,7 à 13,0) |

Le nombre attendu est calculé campagne par campagne, pour qu'un site difficile ne crée pas à lui seul le partage. Réunir les deux encodeurs corrigerait donc au mieux une partie des erreurs. Ce partage peut venir de sons vraiment difficiles, d'étiquettes fausses, ou des mêmes exemples d'apprentissage : l'étude ne les départage pas.

## Ce qui tient quand on change de seuil

Les colonnes sont les cibles ; les taux obtenus sont dans la section 1. « Oui » veut dire : démontré pour les deux encodeurs.

| Résultat | Cible 5 % | Cible 10 % (choix principal) | Cible 20 % |
|---|---|---|---|
| Plus de fausses alertes avec un faux ami | oui | oui | oui |
| Plus de fausses alertes avec un pic net | non démontré | oui | oui |
| Plus de manqués quand le chant est faible | oui | oui | Perch 2.0 seulement |
| Moins de manqués à plusieurs chanteurs | BirdNET 2.4 seulement | non démontré | non démontré |
| Plus de manqués en qualité C | non démontré | non démontré | non démontré |
| Plus de manqués quand le chant est bref | oui | non démontré | non démontré |
| Erreurs partagées plus que par hasard | oui | oui | oui |

Le pic net à la cible de 5 % est lui aussi proche du seuil pour BirdNET 2.4 (p corrigée de 0,052) ; il ne l'est pas pour Perch 2.0. À la cible de 20 %, il ne reste que 7 et 9 chants manqués : c'est très peu pour démontrer un effet. Le résultat le plus solide est le faux ami. Pour les chants manqués, seul le chant faible est démontré pour les deux encodeurs au choix principal.

## Ce que l'on ne sait pas

- **La pluie, les insectes, les oiseaux et les autres grenouilles** n'ont pas été étiquetés dans ces lots. Les mesures viennent des classes générales de Perch 2.0, jamais vérifiées à l'oreille sur ces extraits. « Non démontré » peut venir d'une mesure trop grossière.
- **Les petits groupes** (un seul appel : 8 extraits ; faux ami avec A. blanci : 6) ne permettent de voir que de très gros écarts.
- **D'autres lieux** : Kaw, Molokoï et Trésor ont chacun une seule station en 2023, et 16 des 21 points d'écoute positifs sont à Mataroni.
- **Le taux d'erreur sur le terrain** : ces extraits ont été tirés plus souvent aux heures et aux saisons où l'espèce chante. Les nuits n'y sont pas.

## Proposition

1. **Tracer davantage de faux amis, avec le nom de l'espèce quand il est connu.** C'est la piste la mieux soutenue, et elle dirait quelle espèce trompe le détecteur. Le gain sur le score reste à mesurer.
2. **Chercher de nouveaux chants faibles et isolés**, qui manquent le plus au modèle. Rien ne montre un besoin particulier de chœurs.
3. **Ne pas construire de filtre contre la pluie ou les insectes pour réduire les fausses alertes** : rien ne le justifie ici.
4. **Réécouter les 40 erreurs choisies** avant de changer quoi que ce soit : une partie peut venir des étiquettes. L'ouvrir seulement après les deux files de réécoute de janvier : 13 de ces extraits y sont aussi, et savoir qu'un modèle contredit l'étiquette influencerait l'écoute. La page est locale et ne donne aucun verdict : `rapports/autonomie-noel/erreurs/page/index.html`. Le son y est aussi proposé filtré entre 3 et 7 kHz.

## Rejouer

```
uv run --no-sync python scripts/erreurs_detecteur/erreurs_donnees.py --extraits
uv run --no-sync python scripts/erreurs_detecteur/erreurs_donnees.py --noms
uv run --no-sync python scripts/erreurs_detecteur/erreurs_donnees.py --embeddings birdnet-bacpipe1.3.5
uv run --no-sync python scripts/erreurs_detecteur/erreurs_donnees.py --embeddings perch_v2-bacpipe1.3.5
uv run --no-sync python scripts/erreurs_detecteur/erreurs_donnees.py --scores birdnet-bacpipe1.3.5
uv run --no-sync python scripts/erreurs_detecteur/erreurs_donnees.py --scores perch_v2-bacpipe1.3.5
uv run --no-sync python scripts/erreurs_detecteur/erreurs_mesures.py --logits
uv run --no-sync python scripts/erreurs_detecteur/erreurs_mesures.py --son      # à relancer si elle s'arrête à 9 minutes
uv run --no-sync python scripts/erreurs_detecteur/erreurs_etude.py
uv run --no-sync python scripts/erreurs_detecteur/erreurs_figures.py
uv run --no-sync python scripts/erreurs_detecteur/erreurs_page.py
```

Les disques de sons et d'embeddings doivent être branchés ; ils sont lus sans être modifiés, comme la base. Sur une machine très chargée, chaque commande a pris de 1 à 10 minutes, et la mesure du son 13 minutes en deux fois. Les scores, les mesures du son et la page reprennent là où ils se sont arrêtés. Les tableaux sont dans `rapports/autonomie-noel/erreurs/`, qui n'est pas versionné.

## Références

- Holm, 1979, *Scandinavian Journal of Statistics* 6, 65-70 : corriger plusieurs comparaisons.
- Mantel et Haenszel, 1959, *Journal of the National Cancer Institute* 22, 719-748 : comparer à l'intérieur de groupes, puis réunir.
- Roberts et al., 2017, *Ecography* 40, 913-929 : écarter des blocs entiers quand les données voisines se ressemblent.
