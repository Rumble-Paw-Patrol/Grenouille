# Hypothèses du plan de pose, écrites avant tout calcul (01/01/2027)

Aucune des trois *Anomaloglossus* étudiées n'a de suivi acoustique publié. Chaque valeur ci-dessous est donc marquée **lue** (elle vient d'une source) ou **supposée** (choisie ici, avec sa raison). Les valeurs supposées ont trois niveaux : défavorable, central, favorable. Un résultat qui ne tient que dans le cas favorable n'est pas un résultat.

## Ce qu'on calcule

La chance qu'au moins un chant reconnaissable soit enregistré puis remarqué, **si l'espèce est présente dans le tronçon de crique**. Elle se compose de quatre étapes :

1. un mâle au moins se tient assez près d'un enregistreur pour dépasser le bruit ;
2. ce jour-là, les mâles chantent ;
3. ils chantent pendant une minute enregistrée ;
4. la personne qui relit cette minute reconnaît le chant.

## Propagation et bruit

- **Lue.** Le niveau baisse de 6 dB à chaque doublement de la distance, plus une perte due à la forêt de 0,011 dB par kHz et par mètre (enregistreur, [page des programmes des auteurs](https://github.com/ear-team/HAUPERT_MEE_2022)) ou 0,018 (sonomètre, extrait d'un tableau de la prépublication ; un autre extrait dit 0,019 ± 0,001), mesurée en forêt de Guyane par Haupert, Sèbe et Sueur (2023, [doi.org/10.1111/2041-210X.14020](https://doi.org/10.1111/2041-210X.14020), article entier non lu). On prend 0,018, plus prudente que la valeur de l'enregistreur ; 0,019 reste possible, l'article n'étant pas lu.
- **Supposée.** Niveau du chant à un mètre : 60, 70 et 80 dB pour les *Anomaloglossus*. Aucune mesure n'a été trouvée.
- **Supposée.** Le chant est reconnu s'il atteint le niveau du bruit de sa bande (écart de 0 dB) pour une personne devant le spectrogramme. Les essais du dépôt sur des chants inventés montrent que le compteur automatique de notes demande 5 à 15 dB de plus.
- **Mesurée ici.** Bruit de la forêt dans la bande de chaque chant, sur des enregistrements de Guyane de ce projet, heure par heure.
- **Supposée.** Bruit de l'eau dans la bande du chant, à un mètre : 35 dB (eau calme), 50 dB (eau vive), 65 dB (petite chute). Il baisse de 3 dB à chaque doublement de la distance, parce qu'un ruisseau est une ligne de bruit et non un point. La seule fourchette publiée trouvée concerne une grenouille de torrent d'Asie : 50 à 80 dB, toutes fréquences réunies.

## Mâles présents

- **Supposée.** Mâles chanteurs par 100 m de crique occupée : 1, 3 et 10 pour *A. surinamensis* ; 0,5, 1,5 et 5 pour *A. degranvillei* et *A. dewynteri*. Raison : huit jours de recherche par quatre spécialistes n'ont trouvé que quatre *A. dewynteri* en 2016.
- **Supposée.** Les mâles sont répartis au hasard le long de la berge (loi de Poisson), à 2 m de l'eau. *A. blanci* chante de 1 à 3 m du ruisseau (**lue**).

## Chant d'un jour à l'autre

- **Supposée.** Chance qu'un jour avec pluie dans les 24 heures soit un jour de chant, en saison forte : 0,3, 0,6 et 0,9. Un jour sans pluie : la moitié. Le sens est **lu** pour *A. dewynteri* (la pluie favorise le chant), pas l'ampleur.
- **Supposée**, d'après le calendrier d'*A. blanci* (**lu** : fort de janvier à avril, presque nul de juillet à octobre) : en novembre, décembre, mai et juin, ces chances sont divisées par deux ; de juillet à octobre, par dix.
- **Supposée.** Part des jours avec pluie : 0,75 de décembre à juin, 0,35 d'août à octobre, 0,5 en juillet et novembre (ordre de grandeur de pages de climatologie grand public pour Cayenne, sources non officielles ; l'intérieur peut différer).
- **Supposée.** Les jours d'une même semaine se ressemblent : corrélation de 0,3 (loi bêta-binomiale). Sans elle, la chance de succès serait exagérée.

## Chant dans la journée

- **Lue** pour *A. blanci* seulement : deux pics, tôt le matin et en fin d'après-midi. Rien pour les trois autres.
- **Supposée.** Un jour de chant, les mâles à portée chantent 10, 25 ou 50 % du temps aux heures fortes et trois fois moins aux autres heures de jour, par séances de 5 minutes en moyenne. Trois horaires sont essayés parce que le vrai est inconnu : deux pics (6 h–9 h et 15 h–17 h), milieu de journée (11 h–14 h), régulier. Rien la nuit.

## *P. espedeus* : un suivi publié

- **Lues** (Courtois et al. 2016, 35 points d'écoute) : chance de 0,882 par soir et de 0,711 par matin d'enregistrement, de janvier à avril ; presque zéro en juin ; mâles comptés par un observateur à pied dans un rayon estimé à 15 m (aucune portée n'est donnée pour les enregistreurs) ; 1,76 mâle chanteur par 100 m² à 230 m d'altitude.
- **Supposée.** Si les mâles sont dix fois moins nombreux, la chance de manquer l'espèce passe de m à m puissance 1/10 (mâles indépendants). Corrélation entre jours de 0,1 dans le cas central et 0,3 dans le cas défavorable.

## Lecture et matériel

- **Supposée.** Une personne attentive remarque 9 chants sur 10 parmi ceux qui dépassent le bruit. Un enregistreur sur vingt tombe en panne.
- **Lues.** Consommation du Song Meter Mini 2 (notice) et durée de vie mesurée de l'AudioMoth (Lapp et al. 2023).

## Contrôles prévus, avant de lire les résultats

1. Programme de Courtois et al. 2025 pour *A. blanci* (2 minutes toutes les 30 minutes, de 5 h à 20 h, en saison forte) : le modèle doit retrouver un ordre de grandeur de 1 à 5 jours.
2. *A. baeobatrachus* (Courtois et al. 2013) : environ 0,07 de chance par passage de 30 minutes, de mars à juillet. Le cas défavorable doit descendre jusque-là.
3. La règle d'absence doit refuser de conclure hors saison et après un seul jour.

## Ajout après un essai de lecture sur 20 enregistrements, avant les calculs de chance

Le bruit mesuré va de moins de 20 dB à plus de 60 dB selon l'endroit et l'heure. Une seule valeur médiane cacherait ce fait. Le bruit est donc lié au scénario : le quart le plus bruyant des points d'écoute pour le cas défavorable (75e centile), la médiane pour le cas central, le quart le plus calme pour le cas favorable (25e centile). On prend la moyenne sur les heures de 6 h à 17 h. Comme les enregistreurs de ce projet étaient déjà posés en forêt, souvent près de criques, ce bruit contient déjà une part de bruit d'eau : le bruit d'eau supposé s'y ajoute seulement dans l'étude de la distance au ruisseau.

## Changement fait après un premier calcul

La lecture prévue était d'une minute toutes les 30 minutes. Le calcul a montré qu'une minute par heure suffit presque autant et demande deux fois moins de travail : c'est ce rythme que les tableaux utilisent. Aucune hypothèse sur les animaux n'a été changée après avoir vu un résultat.

## Corrections après une relecture (01/01/2027)

- Les 15 m de Courtois et al. 2016 étaient notés ici comme une portée, sans dire qu'il s'agit d'un observateur à pied. La ligne est corrigée. Ce nombre n'entre dans aucun calcul.
- La règle d'absence prenait la portée d'un son pur à 70 dB pour celle du chant, alors que 70 dB est une valeur supposée. Elle demande maintenant un niveau de chant mesuré et, sans lui, compte avec 60 dB (portée divisée par 3,2, la baisse de 10 dB due à la seule distance ; la forêt ne peut que rendre ce nombre prudent).
- La règle d'absence était calculée pour un micro à 5 m de l'eau sans le dire, alors que les feuilles demandaient 10 à 15 m près de l'eau vive. Elle part maintenant de la berge entendue à la distance réelle, et un point trop loin des mâles ne compte pas.
- Le recul de 10 à 15 m près de l'eau vive avait été choisi avec un chant à 70 dB seulement. Le même calcul à 60 dB l'a fait abandonner : la consigne est 5 m, et 3 m aux endroits bruyants. Ces 3 m ont été ajoutés aux distances essayées après avoir vu ce résultat. Aucune hypothèse sur les animaux n'a changé.
- Deux tableaux sont ajoutés, avec les mêmes hypothèses : la chance quand seule la portée change, et le nombre de points nécessaire pour conclure.
- Pour *P. espedeus*, le calcul à plusieurs points tirait les jours à part à chaque point, sans le dire, alors que les *Anomaloglossus* ont des jours communs à tous les points. La valeur retenue suppose maintenant des jours communs, plus prudents, et l'ancienne est donnée à côté. À trente fois moins de mâles, 5 points et 7 jours passent de 87 à 53 %. Une ligne est ajoutée pour dix fois moins de mâles avec la corrélation défavorable de 0,3, qui était annoncée plus haut mais absente du tableau. Hors saison, la part des jours de chant est tirée à part du reste.
- **Perte de la forêt, 2 janvier 2027** : 0,018 au lieu de 0,019 dB par kHz et par mètre. L'étude de portée prenait déjà 0,018 : le dépôt n'a plus qu'une valeur. La valeur de 0,019 vient sans doute du même article : un extrait vu ensuite donne 0,019 ± 0,001 au sonomètre en Guyane, deux autres 0,018. L'écart ne change aucune consigne de pose. Tous les tableaux ont été refaits. Les portées augmentent de 3 % au plus au cas favorable et de 1 % environ au cas central ; aucune consigne de pose ne change.
