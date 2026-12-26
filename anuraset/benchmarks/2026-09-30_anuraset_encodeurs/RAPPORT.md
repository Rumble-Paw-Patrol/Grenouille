# Benchmark 08 — 24 encodeurs sur AnuraSet, chacun avec la tête qui lui correspond

> **Comparaisons refaites le 26/12/2026, avec 100 000 tirages avec remise au lieu de 1 000.** L'audit du 10/10/2026 avait montré que les anciennes p-valeurs pouvaient valoir 0, ce qui faisait passer la correction de Holm à tort. Le calcul corrigé, p = 2·(k+1)/(n+1), ne donne jamais 0, et avec 100 000 tirages un écart net peut passer Holm. Les deux résultats positifs du rapport tiennent : audioprotopnet + sonde à prototypes bat, sur DENMIN, la référence et le meilleur libre. Contre la référence, 114 écarts sur 245 passent Holm (128 avant) ; contre le meilleur libre, 54 sur 115 (55 avant). Les 17 verdicts qui changent portent tous sur des combinaisons (encodeur et tête) moins bonnes que la référence ou que le meilleur libre ; ils sont listés au § 4. Les AP et les écarts n'ont pas bougé. « Après Holm » se lit de nouveau au sens propre, mais seulement pour ces sites-là (§ 7).

30/09/2026 · commit `93d8f03` · statut : **indicateur**, pré-benchmark avant les données ONF (anoures du Brésil, pas A. blanci ; 2 à 4 sites par espèce ; vague 2 incomplète).

> **Corrigé le 25/12/2026 :** la sonde attentive aide quatre encodeurs auto-supervisés (le texte disait « presque jamais ») ; protoclr, appris sur des oiseaux, finit lui aussi parmi les derniers, donc la proximité de taxon n'est qu'un indice ; convnext_birdset n'a l'AP poolée la plus haute sur LEPLAT qu'en logistique ; audioprotopnet + sonde à prototypes est à 0,85 et non 0,86, Bird-MAE-Base en logistique à 0,50 et non 0,51. Aucun choix d'encodeur ni de tête ne change.

> **Portée :** AnuraSet, 5 anoures du Brésil à note brève (fréquence dominante 1,6 à 6,3 kHz), 4 sites, un seul modèle d'enregistreur. Les règles tirées ici (seuil qui ne voyage pas d'un site à l'autre, positifs à annoter par site, classement des encodeurs et des têtes) valent pour ce banc ; elles restent à vérifier sur les cibles et les données de chaque détecteur, A. blanci compris.

## En bref

- **En tête, sans écart significatif avec la référence, sauf audioprotopnet sur DENMIN** (AP moyenne par site, minute, cinq espèces ; les autres paires ne sont pas testées entre elles) :
  - audioprotopnet + sonde à prototypes sur ses jetons : **0,85** (ajouté le 06/10 ; licence CC BY-NC, non libre) ;
  - naturebeats + sonde à prototypes : **0,84** ;
  - perch_v2 + sonde à prototypes : **0,81** ;
  - convnext_birdset + logistique : **0,81** (ajouté le 30/09 au soir) ;
  - audioprotopnet + logistique : 0,80 ;
  - perch_v2 + logistique (la référence) : 0,79 ;
  - aves2 sl_beats_bio : 0,79 ;
  - perch_bird : 0,78.

  Après Holm, un seul encodeur bat la référence sur une espèce : audioprotopnet + sonde à prototypes sur DENMIN (+0,23, intervalle à 95 % de +0,14 à +0,39, p de Holm 0,005) ; aucun autre. Cet écart vient surtout d'un seul site, INCT20955 (75 %), et pour 24 % des deux seules minutes positives d'INCT4 (§ 7). Sans les deux sites presque vides, audioprotopnet reste devant (0,91), suivi de naturebeats (0,88) et de convnext_birdset (0,87).
- **La règle du n° 151 a tout changé** pour les transformers auto-supervisés. La sonde à prototypes sur les jetons bat la logistique sur les cinq espèces pour 7 des 10 transformers (eat_all : 4 sur 5) : Bird-MAE-Base passe de 0,50 à 0,74, naturebeats de 0,69 à 0,84. Elle n'aide pas les EAT affinés sur étiquettes (sl_eat), ni guère perch_v2 (2 espèces sur 5, +0,03 en moyenne). Face à la logistique, la sonde attentive aide les Bird-MAE et eat_all (+0,04 à +0,10 en moyenne), à peine eat_bio (+0,01, avec une perte de 0,16 sur LEPLAT) ; elle nuit aux autres en moyenne. Elle reste partout sous la sonde à prototypes en moyenne (elle la dépasse sur PITAZU pour les Bird-MAE et les EAT auto-supervisés). Ces écarts ne sont pas testés.
- **Meilleur libre** (n° 156) : perch_v2 + sonde à prototypes (0,81). **Un non libre le bat sur une espèce après Holm** : audioprotopnet + sonde à prototypes sur DENMIN (+0,16, p de Holm 0,002, dont 34 % viennent des deux minutes positives d'INCT4, § 7 ; PHYCUV +0,03 et BOAFAB +0,01 non significatifs, PITAZU −0,01, LEPLAT +0,02 ; `comparaisons_meilleur_libre.csv`). Ni naturebeats (licence non commerciale), ni convnext_birdset (aucune licence déclarée) ne le battent. Naturebeats s'en approche sur DENMIN (+0,07, p de Holm 0,062) : l'écart n'est pas démontré, il n'est pas exclu non plus.
- **Site sans aucune annotation** (courbe d'amorçage, logistique, AP par fenêtre) : audioprotopnet (0,84) et convnext_birdset (0,83) partent presque ensemble, devant perch_v2 (0,81) ; naturebeats part de 0,71 et ne rejoint perch_v2 que vers 20 enregistrements annotés. Aux k = 5, 10 et tout, audioprotopnet (0,89 ; 0,91 ; 0,93) reste au-dessus de convnext_birdset (0,89 ; 0,90 ; 0,92). Les écarts entre ces deux-là sont faibles (0,001 à 0,01) : ni l'un ni l'autre n'est établi comme meilleur, et la courbe n'a pas de test apparié.
- **BirdNET 3 ne « pète pas tous les scores » ici.** Il obtient 0,74, mieux que BirdNET 2.4 (0,69) sur les chants longs, mais sous perch_v2. Son classifieur, sans aucun entraînement, égale la logistique sur BOAFAB (0,99) et bat même la logistique de BirdNET 3 sur DENMIN.
- **La proximité de taxon est un indice, pas un critère confirmé** : les deux modèles d'insectes (0,40 et 0,41), protoclr (appris sur des oiseaux, 0,43) et rcl_fs_bsed (0,47, témoin non passé) finissent derniers. L'audio général seul fait moins bien que la bioacoustique (EfficientNet AudioSet 0,50 contre 0,59).

## 1. Question

Parmi les encodeurs retenus le 29/09, chacun jugé avec la tête qui correspond à sa sortie (n° 151), lesquels passent au benchmark ONF ? Le meilleur libre y passe, plus au plus deux non libres, et seulement s'ils font mieux que lui (n° 156).

## 2. Données

Mêmes enregistrements, espèces, sites et positifs que les benchmarks 01 à 07 (n° 141).

- **24 encodeurs à cinq espèces complètes** : les six du benchmark 07, puis la vague 2 (sessions 5 à 8, 10 à 14 ; fiches dans `../fiches/`). convnext_birdset (session 8) a été ajouté le 30/09 au soir, audioprotopnet le 06/10 (avec ses jetons 19 × 8 : sonde à prototypes, attentive, logistique:max).
- **Manquent** : avesecho_passt et biolingual (session 9, relancée le 30/09) : à ajouter quand elles auront fini (Annexe) ; MetaPerch, seulement annoncé (article de juillet 2026 ; poids pas encore publiés au 30/09).
- **naturelm-audio-v1-beats** d'esp-aves2 a les mêmes poids que naturebeats (cosinus 1,0000) : il n'est compté qu'une fois.

## 3. Pipeline et choix

| Étape | Choix | Pourquoi |
|---|---|---|
| Folds, apprentissage, évaluation | protocole 07 : un site tenu à l'écart ; toutes ses fenêtres jugées | n° 150 ; un site neuf, prévalence réelle |
| Unité | minute (score = max des fenêtres de l'enregistrement), fenêtre en complément | grilles de 0,2 à 6 s : seule unité commune ; apparié |
| Têtes, embedding | logistique, logistique + R37=glmm, LDA rétrécie, prototype simple | protocole 07 ; le prototype simple est la tête d'origine de protoclr et de rcl_fs_bsed |
| Têtes sur jetons | attentive, logistique sur le maximum, sonde à prototypes (`proto_probe`) | n° 151, 152 : un transformer se juge sur ses jetons ; perch_v2 aussi, pour une comparaison équitable |
| Classifieur d'origine | birdnet_v3 sans entraînement, 4 espèces | n° 152 |
| Meilleure tête | la meilleure moyenne sur les cinq espèces, **choisie après coup** | biais du gagnant : voir « Limites » |
| Comparaisons | AP moyenne par site contre perch_v2 + logistique, fixée d'avance ; et contre le meilleur libre ; 100 000 tirages avec remise appariés (enregistrements tirés dans chaque site), p = 2·(k+1)/(n+1), k étant le nombre de tirages où l'écart change de signe ; correction de Holm (1979) par famille : 245 comparaisons contre la référence, 115 contre le meilleur libre | n° 139, 156 ; plus petite p de Holm atteignable : 0,005 et 0,002 ; intervalle optimiste (sites non tirés) |
| Témoin | BOAFAB ≥ 0,85 en logistique | n° 151 : rcl_fs_bsed ne le passe pas (0,72) |

## 4. Résultats

![Tableau des encodeurs](figures/1_tableau_encodeurs.png)

*Figure 1 — Meilleure tête de chaque encodeur : AP moyenne par site · AP poolée (minute). Rouge : moins bonne que la référence (Holm, écart ≥ 0,02). Vert : meilleure ; une seule case, audioprotopnet · proto_probe sur DENMIN. À 100 000 tirages, 48 cases sont rouges, contre 57 à 1 000. Une case sans couleur ne veut pas dire « aussi bonne » : l'écart n'y est pas démontré, même quand il est grand (jusqu'à −0,34 sur DENMIN).*

![Tête adaptée](figures/2_tete_adaptee.png)

*Figure 2 — De la logistique à la meilleure tête : +0,09 à +0,23 pour les transformers auto-supervisés, +0,03 à +0,05 pour les BEATs affinés d'esp-aves2, presque rien pour les CNN supervisés.*

![Coût, qualité et licence](figures/3_cout_qualite_licence.png)

*Figure 3 — Plein : libre (n° 156). Le meilleur libre, perch_v2, encode 43 fois plus vite que le temps réel ; convnext_birdset, 35 fois ; naturebeats, 30 fois.*

![Courbe d'amorçage](figures/4_courbe_amorcage.png)

*Figure 4 — Site neuf, k enregistrements positifs annotés (logistique seule : les têtes sur jetons ne sont pas dans la courbe). audioprotopnet, ajouté après la figure, n'y figure pas : sa courbe est dans `donnees/courbe.csv` et suit de près celle de convnext_birdset, la meilleure du graphique. perch_v2 devance naturebeats jusqu'à k = 10.*

Contre le meilleur libre (perch_v2 + sonde à prototypes), écart d'AP moyenne par site (minute) ; seul audioprotopnet sur DENMIN passe Holm avec un gain (+0,16), et aucune des pertes de ce tableau ne le passe :

| Non libre (meilleure tête) | DENMIN | PITAZU | PHYCUV | LEPLAT | BOAFAB |
|---|---|---|---|---|---|
| audioprotopnet · proto_probe | **+0,16** | −0,01 | +0,03 | +0,02 | +0,01 |
| naturebeats · proto_probe | +0,07 | −0,10 | +0,03 | +0,14 | +0,00 |
| aves2 sl_beats_bio · proto_probe | +0,01 | −0,15 | −0,03 | +0,06 | +0,01 |
| aves2 sl_beats_all · proto_probe | −0,11 | −0,14 | −0,01 | +0,10 | +0,01 |
| convnext_birdset · logistic | −0,00 | −0,06 | +0,01 | +0,04 | −0,00 |

**Ce que changent les 100 000 tirages.** 17 verdicts sur 360 changent. Dans les 16 cas « oui » puis « non », aucun des 1 000 tirages ne changeait de signe et p valait 0 ; avec 100 000 tirages, quelques-uns changent de signe et p n'est plus assez petite. L'encodeur n'en devient pas meilleur : son écart est le même, il n'est simplement plus démontré après Holm.

| Comparé à | Encodeur · tête | Espèce | Écart d'AP | Passe Holm à 1 000 tirages | Passe Holm à 100 000 tirages (p de Holm) |
|---|---|---|---|---|---|
| la référence | Bird-MAE-Base · proto_probe | PITAZU | −0,16 | oui | non (0,227) |
| la référence | Bird-MAE-Large · proto_probe | PITAZU | −0,17 | oui | non (0,166) |
| la référence | Bird-MAE-Large · proto_probe | PHYCUV | −0,05 | oui | non (0,058) |
| la référence | aves2 eat_bio · logistic | LEPLAT | −0,30 | oui | non (0,062) |
| la référence | aves2 eat_bio · proto_probe | LEPLAT | −0,22 | oui | non (0,073) |
| la référence | aves2 sl_eat_bio · logistic | LEPLAT | −0,11 | oui | non (0,077) |
| la référence | aves2 sl_eat_all · lda_shrunk | BOAFAB | −0,02 | oui | non (0,683) |
| la référence | aves2 effnetb0_all · logistic | DENMIN | −0,31 | oui | non (0,069) |
| la référence | aves2 effnetb0_all · logistic+R37 | DENMIN | −0,31 | oui | non (0,064) |
| la référence | aves2 effnetb0_audioset · logistic | DENMIN | −0,35 | oui | non (0,058) |
| la référence | aves2 effnetb0_audioset · logistic+R37 | DENMIN | −0,34 | oui | non (0,129) |
| la référence | rcl_fs_bsed · logistic | DENMIN | −0,31 | oui | non (0,352) |
| la référence | rcl_fs_bsed · logistic+R37 | DENMIN | −0,31 | oui | non (0,401) |
| la référence | perch_v2 · simple_prototype | BOAFAB | −0,03 | oui | non (0,089) |
| le meilleur libre | Bird-MAE-Large · proto_probe | PHYCUV | −0,05 | oui | non (0,247) |
| le meilleur libre | aves2 sl_eat_all · lda_shrunk | BOAFAB | −0,02 | oui | non (0,169) |
| le meilleur libre | Bird-MAE-Huge · lda_shrunk | LEPLAT | −0,37 | non (0,120) | oui (0,004) |

**Verdicts proches du seuil.** Une p-valeur tirée au sort varie un peu d'un jeu de tirages à l'autre. J'ai simulé cette variation : 40 000 répétitions, correction de Holm recalculée à chaque fois, comparaisons traitées comme indépendantes, nombre de tirages contraires tiré dans une loi de Poisson. La moyenne de cette loi est inconnue ; j'ai essayé k, le nombre de tirages contraires observé, puis k + 1, la valeur qui entre dans la formule de p. Dans les deux cas, 9 verdicts sur 360 basculent dans plus de 2,5 % des répétitions, une limite choisie par convention, et 8 sont les mêmes. Contre la référence, il s'agit de Bird-MAE-Base et Bird-MAE-Large (sonde à prototypes) sur PHYCUV, de beats (sonde à prototypes) et d'eat_bio (logistique) sur LEPLAT, et, sur DENMIN, d'effnetb0_all (deux têtes) et d'effnetb0_audioset (logistique) ; contre le meilleur libre, de naturebeats sur DENMIN (il passerait dans 5 à 7 % des cas). Le neuvième dépend de la moyenne choisie : eat_bio (sonde à prototypes) sur LEPLAT contre la référence avec k (2,9 %, puis 1,7 % avec k + 1), sl_eat_bio sur PITAZU contre le meilleur libre avec k + 1 (3,1 %, contre 1,9 % avec k). La liste est donc un ordre de grandeur, pas une frontière nette. Les gains d'audioprotopnet sur DENMIN ne basculent dans aucune des deux versions : aucun des 100 000 tirages ne change de signe.

Une autre tête de perch_v2, la logistique + R37, passe aussi Holm contre la référence sur PITAZU, mais son gain est très petit (+0,016) : il reste sous l'écart de 0,02 retenu pour la figure 1. Ce verdict était le même à 1 000 tirages.

Robustesse : sans les sites à moins de 10 minutes positives (DENMIN à INCT4, 2 ; PITAZU à INCT41, 9), l'ordre reste proche : audioprotopnet 0,91, naturebeats 0,88, convnext_birdset 0,87, perch_bird 0,87, aves2 sl_beats 0,85, perch_v2 + prototypes 0,85 (en logistique, 0,84), birdnet_v3 0,83.

## 5. Hypothèses

1. **Pourquoi la sonde à prototypes marche.** Une note occupe quelques jetons ; le maximum sur les jetons ne la dilue pas dans le fond, alors que la moyenne le fait. Les transformers auto-supervisés gardent le détail local dans leurs jetons, mais leur embedding moyen est dominé par le fond : le jeton de classe d'eat_all a un cosinus de 0,99 d'une fenêtre à l'autre. Test : sur A. blanci (notes de 0,1 s), l'écart devrait grandir.
2. **Pourquoi l'attentive reste sous la sonde à prototypes.** Elle fait mieux que la logistique pour les Bird-MAE et eat_all, dont les jetons gardent le détail que la moyenne dilue (hypothèse 1), mais moins bien que la sonde à prototypes en moyenne pour les 12 encodeurs à jetons (−0,05 à −0,19, écarts non testés). Une seule requête, apprise sur peu de positifs, peut se caler sur un indice de site plutôt que sur la note. Test : l'attentive avec R45 (jetons masqués au hasard) ou plusieurs requêtes.
3. **naturebeats contre beats** (0,84 contre 0,57, même réseau) : l'affinage bioacoustique de NatureLM-audio fait la différence. Ses données d'entraînement ne sont pas vérifiées, et AnuraSet pourrait en faire partie : ce serait une fuite.
4. **bio contre all** (esp-aves2) : aucun avantage à ajouter AudioSet pour ces anoures (sl_beats 0,79 contre 0,78 ; EfficientNet 0,59 contre 0,59), contrairement à l'article. Test sur les données ONF.
5. **Plus gros n'est pas meilleur** : Bird-MAE Base 0,74, Large 0,69, Huge 0,56 (sans jetons), comme dans la revue comparative.
6. **convnext_birdset, un CNN supervisé sur BirdSet, se transfère très bien d'un site à l'autre** : l'un des meilleurs départs sans annotation (avec audioprotopnet), et l'AP poolée la plus haute sur LEPLAT en logistique (0,60, contre 0,49 pour audioprotopnet et 0,25 pour perch_v2). Avec d'autres têtes, audioprotopnet fait mieux (0,64 avec la sonde à prototypes, 0,82 avec la LDA rétrécie). En logistique, ses scores se comparent donc mieux d'un site à l'autre ; hypothèse : l'entraînement sur des enregistrements continus (BirdSet), plus proches de nos paysages sonores que les extraits centrés de Xeno-canto. Test : la même lecture sur les sites ONF.

## 6. Ce qu'on en retient pour A. blanci

- **Encodeur libre : perch_v2**, avec la sonde à prototypes sur ses jetons spatiaux comme candidate face à la logistique. L'écart est faible ici (+0,03), mais A. blanci émet des notes plus brèves encore (hypothèse 1).
- **Non libres pour le benchmark ONF** (au plus deux, n° 156) : audioprotopnet + sonde à prototypes est le seul à battre le meilleur libre après Holm (une espèce sur cinq, DENMIN ; confirmé à 100 000 tirages), et il a la meilleure moyenne (0,85) : il est le premier candidat. Les autres au même niveau : naturebeats + sonde à prototypes (0,84), et convnext_birdset + logistique (départ sans annotation au niveau d'audioprotopnet, simple, sans jetons). Pour convnext_birdset, demander sa licence au laboratoire DBD : s'il en publie une libre, il change de camp. À décider avec Élodie.
- **Site neuf, pas encore annoté** : audioprotopnet (0,84) et convnext_birdset (0,83) partent le mieux, à peine devant perch_v2 + logistique (0,81), premier des libres. Les écarts sont faibles ; seul naturebeats (0,71) est nettement en retrait.
- **La sonde à prototypes entre dans les têtes de référence**, pour tout encodeur à jetons.

## 7. Limites

- **Meilleure tête choisie après coup** parmi 3 à 7 têtes selon l'encodeur. Garde-fou : la sonde à prototypes gagne sur les cinq espèces pour 7 transformers sur 10 ; ce n'est pas un gagnant de hasard.
- **Têtes sur jetons en transfert seulement**, pas dans la courbe d'amorçage.
- **Courbe d'amorçage à k = 20** : deux cibles plafonnent à leur réserve, et k = 20 y vaut « tout » pour tous les encodeurs : DENMIN à INCT20955 (18 enregistrements positifs et 215 négatifs réellement appris) et PHYCUV à INCT17 (15 et 159). Les colonnes `k_pos` et `k_neg` de `donnees/courbe.csv` y sont fausses (20 et 239, 20 et 212) ; les AP sont justes.
- **Vague 2 incomplète** (sessions 8 et 9). rcl_fs_bsed : apprentissage plafonné à 60 000 fenêtres et témoin non passé.
- **Intervalles et p-valeurs optimistes** : le tirage avec remise porte sur les enregistrements, pas sur les sites (2 à 4 par espèce). Ajouter des tirages rend la p-valeur plus précise, mais ne corrige pas cela : un écart qui passe Holm est établi pour ces sites-là, pas pour un site neuf.
- **Le gain d'audioprotopnet sur DENMIN repose surtout sur un site, et pour une part sur deux minutes** : à INCT20955 (36 minutes positives), son AP est de 0,70, contre 0,18 pour la référence et 0,38 pour le meilleur libre. À INCT17 (228 minutes positives), les trois sont entre 0,98 et 0,99. À INCT4, il n'y a que 2 minutes positives : audioprotopnet y a une AP de 1,00, contre 0,83 pour les deux autres, ce qui correspond à une seule minute sans chant classée entre les deux minutes positives. Comme chaque site compte autant dans la moyenne, ces deux minutes fournissent 34 % du gain contre le meilleur libre (INCT20955 : 65 %, INCT17 : 1 %) et 24 % du gain contre la référence (75 % et 1 %). Le sens du résultat n'en dépend pas : sans INCT4, l'écart moyen sur les deux sites restants est de +0,16 contre le meilleur libre et de +0,26 contre la référence (écarts calculés depuis `donnees/transfert_sites.csv`, sans nouveau test).
- **« Non significatif » ne veut pas dire « égal »** : la correction de Holm sur 245 comparaisons est sévère. Contre la référence, 42 écarts ont un intervalle à 95 % qui exclut 0 sans passer Holm ; contre le meilleur libre, 21.
- **Fuite possible** pour birdnet_v3 et naturebeats : leurs données d'entraînement ne sont pas publiées.

## 8. Suites

1. Ajouter avesecho_passt et biolingual quand la session 9 aura fini (la clôture de la vague 2, prévue le 09/10, est passée : à replanifier). Pour audioprotopnet : courbe d'amorçage des têtes sur jetons, et licence CC BY-NC à confirmer (usage non commercial : non livrable).
2. Ajouter les têtes sur jetons à la courbe d'amorçage, pour perch_v2 et naturebeats.
3. Benchmark ONF (après le go du n° 158) : perch_v2 (logistique et sonde à prototypes), birdnet_v3, et les deux non libres ci-dessus si Élodie les accepte.

---

## Annexe — Reproduire

Sorties brutes : retirées de `main` (règle : pas de sorties brutes sur main), dossier `resultats/global/` dans l'historique. Les branches `resultats-anuraset-*` n'existent plus. Les encodeurs de la vague 1 et la vague 2 sont dans `6f2ff13^` ; audioprotopnet et convnext_birdset sont dans `443f889` (perch_v2 avec jetons : refait ici, `global_bench.py perch_v2 <ESPECE> sorties --tokens`, jetons par `jetons.py perch_v2`, 45 min).

```
uv run python anuraset/calcul/rassembler_08.py <sorties> anuraset/benchmarks/2026-09-30_anuraset_encodeurs --n-boot 100000
uv run --group notebook python anuraset/benchmarks/2026-09-30_anuraset_encodeurs/generer.py
```

`donnees/encodeurs.csv` : fenêtre, dimension, débit et licence de chaque encodeur, relevés dans les fiches et les n° 141 à 156.

**Ajouter la session 9** (avesecho_passt, biolingual ; convnext_birdset et audioprotopnet avec jetons : faits) : reporter leur débit (fiche) dans `donnees/encodeurs.csv`, puis récupérer les sorties déjà archivées dans l'historique et ajouter les nouvelles :

```
mkdir -p /tmp/g08 && git archive 6f2ff13^ resultats/global | tar -x -C /tmp/g08
git archive 443f889 resultats/global | tar -x -C /tmp/g08
cp <nouvelles sorties> /tmp/g08/resultats/global/
uv run python anuraset/calcul/rassembler_08.py /tmp/g08/resultats/global anuraset/benchmarks/2026-09-30_anuraset_encodeurs --n-boot 100000
uv run --group notebook python anuraset/benchmarks/2026-09-30_anuraset_encodeurs/generer.py
```

(`git checkout 6f2ff13^ -- resultats/` marche aussi, mais remet les fichiers dans l'arbre de travail : à éviter sur `main`.) Le rassemblement trouve seul les nouveaux encodeurs ; les chiffres du texte et le n° 161 sont à revoir ensuite.

**Nombre de tirages avec remise** : le rassemblement le lit dans `anuraset/anuraset.yaml` (`benchmark.n_boot`, 20 000), `--n-boot` le remplace. Les tableaux de ce rapport sont à 100 000 tirages depuis le 26/12/2026, comme dans les deux commandes ci-dessus (`--n-boot 100000`). La plus petite p possible vaut 2/(n+1), et Holm la multiplie par le nombre de comparaisons (245). À 1 000 tirages, aucune comparaison ne peut passer Holm, quel que soit l'écart (plus petite p de Holm : 0,49). À 20 000, elle vaut 0,0245, mais un seul tirage contraire la porte à 0,049 et deux à 0,073. À 100 000, elle vaut 0,0049. La durée est proportionnelle au nombre de tirages et de comparaisons. Le calcul du 26/12/2026 (245 + 115 comparaisons, 100 000 tirages) a pris environ 4 h sur le poste du stage, d'après l'heure d'écriture des fichiers (12 h 53 à 16 h 55), avec d'autres calculs en même temps ; à 20 000 tirages, compter environ cinq fois moins. Les cinq autres tableaux de `donnees/` sont ressortis identiques à l'octet près.
