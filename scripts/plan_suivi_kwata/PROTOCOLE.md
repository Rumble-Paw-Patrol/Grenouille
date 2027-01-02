# Plan de suivi du kwata : hypothèses écrites avant la simulation

Écrit le 1er janvier 2027, avant tout résultat. Un changement fait après se note à la fin, avec sa raison.

## La question

Le kwata (*Ateles paniscus*) vit en groupes sur de grands domaines. Combien de points d'écoute et de jours faut-il (1) pour dire qu'il est présent dans un lieu, (2) pour estimer la part des lieux occupés ? Aucune donnée du projet ne sert ici et aucun lieu réel n'est nommé : tout est simulé avec des valeurs publiées.

Un **lieu** est une parcelle carrée de la taille d'un domaine vital (255 ha, soit 1,6 km de côté). Il est **occupé** si un groupe y a son domaine. Un **point d'écoute** est un enregistreur posé à une place tirée au hasard dans le lieu. L'unité de temps est le **jour** d'enregistrement.

## Le modèle

1. **Les animaux.** Un groupe de 20 animaux, en 8 sous-groupes qui se déplacent chacun de leur côté dans le lieu, par une marche au hasard qui garde en partie son cap (environ 2 km par jour). La position du soir est celle du lendemain matin : les jours successifs ne sont donc pas indépendants.
2. **Les cris.** Chaque animal hennit une fois par heure en moyenne, par séries de 3 cris en moyenne, à un rythme constant de 6 h à 18 h.
3. **L'écoute.** Un enregistreur capte un cri si l'animal est à moins de la portée (100 m), jamais au-delà.
4. **Le détecteur.** Chaque extrait de 3 s reçoit un score : loi normale centrée en 0 sans cri, centrée en d avec un cri. L'écart d est réglé sur des résultats publiés.
5. **L'écoute humaine.** Chaque jour, une personne écoute les k extraits au plus haut score. Un jour compte si l'un d'eux contient un cri. L'oreille est supposée sans erreur ; l'effet d'une erreur est calculé à part.
6. **L'estimation.** Modèle d'occupation de MacKenzie et al. (2002), à probabilité de détection constante ; pour des détections non écoutées, aussi celui de Royle et Link (2006), qui admet des fausses alarmes.

## Les valeurs

La colonne « espèce » dit d'où vient la valeur. « Lecture » : *texte* (article lu par l'outil), *résumé*, *secondaire* (lue dans un autre article ou une page qui cite l'original), *choix* (aucune source, valeur posée ici).

| Grandeur | Centrale | Variantes | Source | Espèce | Lecture |
|---|---|---|---|---|---|
| Domaine vital | 255 ha | | seule estimation pour l'espèce, van Roosmalen (1980, 1985), citée par la Liste rouge de l'UICN et Wikipédia. Manu : 150 à 250 ha (Symington 1988) ; Osa : 80 ha (Lawson et al. 2023) | *A. paniscus* ; *A. chamek* ; *A. geoffroyi* | secondaire ; résumé ; texte |
| Taille du groupe | 20 | 10 | 20 à 30 animaux (Handbook of the Mammals of the World, notice Zenodo 5727286). 20 animaux sur 255 ha font 7,8 par km², le bas des 7 à 14 par km² donnés en Guyane par la même notice | *A. paniscus* | secondaire |
| Sous-groupe | 2,5 | | moyenne 2,4, maximum 9 (Animal Diversity Web) | *A. paniscus* | secondaire |
| Trajet par jour | 2 000 m | | 1 977 m en moyenne, de 465 à 4 070 m (Symington 1988) | *A. chamek* | résumé |
| Hennissements par animal et par heure | 1 | 0,5 et 3 | 4 240 hennissements en 548 h pour des sous-groupes de 8,1 animaux en moyenne ([Briseño-Jaramillo et al. 2022](https://doi.org/10.1098/rstb.2021.0309), version publiée relue le 2 janvier 2027 : 3 340 cris d'adultes, 743 de jeunes et 157 sans auteur reconnu), soit 0,96 : division faite ici, le texte ne donne pas ce rythme. Passos et al. 2026 citent le même article pour 1,5 à 18 par heure : le plus bas des deux est pris par prudence | ***A. geoffroyi*** | texte, calcul fait ici |
| Cris par série | 3 | | posé ; les cris viennent « par groupes » (Passos et al. 2026) | | choix |
| Portée pour l'enregistreur | 100 m | 50 et 200 m | aucune mesure trouvée pour un enregistreur. Bornes : 20 à 61 m (estimation avec plusieurs micros, lue de seconde main) et 300 m, distance maximale où le cri porte (Ramos-Fernández 2008, cité par Passos et al. 2026) | ***A. geoffroyi*** | secondaire |
| Part du domaine fréquentée | tout | un tiers | les femelles avec petit restent dans 20 à 33 % du domaine (Symington 1988) | *A. chamek* | résumé |
| Heures d'écoute | 6 h à 18 h | 3 h par jour | rythme par heure jamais publié pour le genre : supposé constant. Les atèles crient aussi la nuit (Spaan et al., Primates) : non simulé | ***A. geoffroyi*** | résumé |
| Détecteur « publié » | rappel 0,75 à 1,46 fausse alarme par heure | | Lawson et al. 2023 : rappel de 75 %, 52 248 fausses alarmes en 35 805 h. Ce rappel est une moyenne sur les deux classes : approximation | ***A. geoffroyi*** | texte |
| Détecteur « faible » | rappel 0,31 à 1,46 fausse alarme par heure | | 0,31 est le rappel d'un réseau appris de zéro (Passos et al. 2026) et celui d'un détecteur de tamarins porté sur un autre site (Colonna et al.) ; la paire est posée ici | autres espèces | texte ; choix |

**Aucune valeur sur la voix ne vient du kwata** : rythme, portée et détecteur sont ceux de l'atèle de Geoffroy (Mexique, Costa Rica). Les longs cris des mâles, qui portent bien plus loin, ne sont pas simulés faute de mesure.

## Ce qu'on regarde

- **Contrôle du modèle.** Sur la péninsule d'Osa, 2 977 cris confirmés en 35 805 h et 273 jours positifs pour 64 lieux occupés sur 7 jours, soit 61 % des jours. Le scénario central doit donner un nombre de cris du même ordre, à un facteur 3 près. Sinon il est dit inadapté.
- **Présence** : chance d'avoir au moins un cri confirmé dans un lieu occupé, pour 1 à 9 points et 1 à 28 jours. Cible : 95 %.
- **Part des lieux occupés** : nombre de lieux pour que 95 % des études simulées tombent à moins de 10 points de la vraie part, pour une part de 0,2, 0,5 et 0,8.
- **Fausses alarmes** : biais quand personne n'écoute, selon le nombre de fausses alarmes par heure, avec des fausses alarmes égales partout ou inégales entre lieux (loi gamma de forme 1).
- **Points trop proches** : 36 points en carré, de 250 m à 2 500 m d'écart, dans une mosaïque de domaines occupés une fois sur deux. On compare l'erreur annoncée par le modèle à l'erreur vraie.
- **Écoutes humaines** : nombre d'extraits à écouter pour confirmer une présence, et au total pour un plan.

## Ce qu'on attend

1. Un seul point pendant une semaine ne suffit pas pour conclure à l'absence.
2. Ajouter des points dans le lieu aide plus qu'ajouter des jours, parce que les jours se ressemblent.
3. Sans écoute humaine, le détecteur publié annonce du kwata partout.
4. Des points à moins d'un domaine l'un de l'autre donnent une précision annoncée trop belle.

## Changements après le premier passage (1er janvier 2027)

- **Scénario « sosies » ajouté.** Le premier passage donnait la présence presque sûre en écoutant un seul extrait par jour. C'est un effet de la loi normale, où les fausses alarmes ont presque toutes un score modeste. En forêt, un autre animal peut recevoir un score aussi haut qu'un vrai cri. Le scénario « sosies » prend le cas le plus dur : toutes les fausses alarmes publiées (1,46 par heure) reçoivent les mêmes scores que les vrais cris. La vérité est entre les deux.
- **Critère de précision lissé.** « 95 % des études à moins de 10 points » avance par sauts, puisque la part observée se compte en lieux entiers. On demande à la place que 1,96 fois l'erreur quadratique moyenne (biais compris) tienne dans 10 points, avec 4 000 études au lieu de 1 000 et plus de tailles essayées.

## Après relecture (1er janvier 2027), écrit avant de relancer les calculs

Une relecture a trouvé cinq défauts, tous vérifiés et fondés. Les hypothèses sur les animaux ne changent pas ; ce qui change est le plan simulé, ce qu'il mesure et la façon d'en parler.

- **Le plan simulé n'était pas le plan proposé.** La part des lieux occupés était calculée comme si chaque lieu tombait exactement sur un domaine. Or des lieux tirés au hasard chevauchent jusqu'à quatre domaines. Le nouveau calcul (étape `plan`) tire chaque lieu au hasard dans une mosaïque de domaines de 255 ha, occupés ou non indépendamment les uns des autres, et y pose les points pour de bon. Il remplace l'ancien tableau de la part occupée.
- **La quantité estimée est redéfinie.** Pour la part occupée, un **lieu** est le carré qui contient les points avec 100 m de marge : 700 m de côté (49 ha) pour quatre points en carré de 500 m. Il est **traversé** si le domaine d'au moins un groupe le recoupe. On compare l'estimation à la part des lieux traversés, et aussi à la part des domaines occupés (la part du territoire), qui est plus petite. Le carré est fixé sur la carte : il ne dépend pas de la vraie portée, inconnue.
- **Quatre dispositions comparées** : un point ; quatre points en carré de 250 m ; quatre en carré de 500 m ; quatre points étalés sur 255 ha, un par case d'un quadrillage de trois sur trois (l'ancienne disposition, où deux points sont à 900 m en moyenne).
- **Le budget d'écoute entre dans le calcul.** Cinq règles sont comparées : 10 extraits par point et par jour ; 10, 3 ou 1 extraits par lieu et par jour, tous points réunis ; 30 extraits par lieu en tout. Les quatre premières donnent des jours positifs, donc le modèle de MacKenzie. La dernière ne donne que la part brute des lieux confirmés. On s'arrête au premier kwata du jour, ou du lieu pour la dernière.
- **Contrôle refait à horaire égal.** Lawson et al. ont enregistré de 5 h à 9 h 30, de 14 h à 18 h 30 et de 21 h à 3 h. Le modèle est repassé avec ces plages ; ses animaux restent muets hors de 6 h à 18 h. Le critère (un facteur 3) ne change pas, et on dit s'il est manqué.
- **Royle et Link : intervalle au lieu d'une seule valeur.** Quand tous les jours sont positifs, toutes les parts donnent la même vraisemblance ; la grille de calcul, trop courte, choisissait 100 %. Elle est prolongée, et on note la largeur de l'intervalle à 95 %. Au-delà de 80 points de large en moyenne, le modèle « ne peut rien dire ».

Changement fait pendant le calcul : un premier passage trop lent a été arrêté avant la fin. Le nombre de lieux simulés est passé de 6 000 à 4 000, et seules les durées de 7 et 14 jours ont été gardées. Aucun chiffre de part estimée n'avait été lu.

Résultat du contrôle : manqué. Le scénario central retrouve 5 fois moins de cris que Lawson et al. à horaire égal. Il est dit inadapté à cet endroit, et gardé parce qu'il se trompe dans le sens de la prudence (`RAPPORT.md`, Méthode).
