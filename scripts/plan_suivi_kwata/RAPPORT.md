# Kwata : combien de points d'écoute, de jours et d'écoutes humaines ?

Écrit le 1er janvier 2027, corrigé le même jour après relecture. Tout est **simulé** : aucun enregistrement du projet n'a servi et aucun lieu réel n'est nommé. Les hypothèses ont été écrites avant (`PROTOCOLE.md`, qui donne la source de chaque valeur et signale les changements faits ensuite). Un **domaine** est la surface où vit un groupe : 255 ha, 1,6 km de côté.

## En bref

- **Pour dire si le kwata est présent dans une parcelle de la taille d'un domaine : 4 points d'écoute étalés et 14 jours.** Avec les hypothèses centrales, la présence est confirmée dans plus de 99 % des cas. Avec les hypothèses défavorables, c'est 83 % en écoutant jusqu'à 560 extraits, et 64 % en s'arrêtant à 30. Ne rien trouver ne prouve donc pas l'absence.
- **Pour estimer une part à ± 10 points : environ 100 lieux, 4 points en carré de 500 m, 14 jours et jusqu'à 140 extraits écoutés par lieu**, soit 14 000 au plus (58 h de travail à 15 s l'extrait, environ 240 h à une minute). Avec 50 lieux, on a ± 13 à 15 points.
- **Cette part n'est pas celle du territoire occupé.** C'est la part des carrés de 700 m que traverse au moins un groupe. Elle est toujours plus grande : 35 % des carrés quand 20 % des domaines sont occupés, 71 % quand 50 % le sont.
- **Dans le cas défavorable, aucun plan essayé ne marche.** Avec le plan ci-dessus (carré de 500 m, 100 lieux), l'estimation est trop basse de 20 à 33 points ; avec les autres dispositions et le même budget d'écoute, de 15 à 54 points, selon la part des domaines occupés (20, 50 ou 80 %). Ajouter des lieux n'y change rien. Un essai sur le terrain doit donc passer avant.
- **Des points à 500 m l'un de l'autre ne comptent pas comme des lieux différents.** 36 points tous les 500 m en valent 5, et l'erreur vraie est trois fois l'erreur annoncée.
- **Personne n'écoute, pas de conclusion.** Au taux de fausses alarmes publié pour un atèle, tous les jours paraissent positifs et aucun des deux modèles ne peut retrouver la part vraie.
- **Aucune mesure de voix ne vient du kwata.** Rythme des cris, portée et détecteur viennent de l'atèle de Geoffroy, au Mexique et au Costa Rica. Ces chiffres servent à préparer un essai, pas à garantir un résultat.

![Quatre graphiques : présence, part des lieux occupés, fausses alarmes, écart entre points](plan_suivi_kwata.png)

## Méthode

Un groupe de 20 animaux, en 8 sous-groupes, se déplace dans son domaine de 2 km par jour. Chaque animal hennit une fois par heure en moyenne, par séries de 3 cris, de 6 h à 18 h. Un enregistreur capte les cris à moins de 100 m. Un détecteur donne un score à chaque extrait de 3 s, et une personne écoute les 10 meilleurs de chaque jour. On simule 2 000 domaines occupés par scénario pour la présence. Pour la part, on simule 4 000 lieux tirés au hasard dans une mosaïque de domaines, puis 4 000 études, tirées avec remise parmi ces lieux. La part est estimée par le modèle de MacKenzie et al. (2002), qui tient compte des lieux occupés où rien n'a été entendu.

Trois scénarios résument les autres :

- **central** : les valeurs ci-dessus, avec un détecteur réglé sur celui de Lawson et al. (2023), soit 75 % des cris retrouvés et 1,46 fausse alarme par heure ;
- **sosies** : le même, mais toutes les fausses alarmes reçoivent d'aussi bons scores que les vrais cris, comme si un autre animal trompait le détecteur ;
- **défavorable** : portée de 50 m, un cri toutes les deux heures, un tiers seulement du domaine fréquenté, et un détecteur qui ne retrouve que 31 % des cris au même taux de fausses alarmes.

**Contrôle : manqué.** Au Costa Rica, Lawson et al. ont confirmé 2 977 cris sur 64 lieux en 7 jours, soit 6,6 par jour, et 61 % de jours positifs. Ils enregistraient 15 h par jour, dont 6 h de nuit. Avec leur horaire, le scénario central donne 1,3 cri retrouvé par jour, soit 5 fois moins, et 30 % de jours confirmés. La limite fixée d'avance était un facteur 3 : ce scénario est donc **inadapté à cet endroit**, et l'horaire de 6 h à 18 h (3,2 fois moins) n'y change rien. Avec trois cris par heure au lieu d'un, l'écart tombe à 1,7 (46 % de jours). Deux explications possibles, non testées : un domaine bien plus petit là-bas (80 ha), donc plus d'animaux par hectare, et des cris de nuit, absents du modèle. Nous gardons le scénario central parce qu'il se trompe dans le sens de la prudence : il sous-estime les cris. Cela ne prouve rien pour la Guyane.

## 1. Dire si le kwata est présent

Ici, la parcelle étudiée coïncide avec le domaine d'un groupe, et les points sont **étalés** : un par case d'un quadrillage de trois sur trois, à 900 m l'un de l'autre en moyenne pour 4 points. Chance de confirmer au moins un cri (%), 10 extraits écoutés par point et par jour, soit jusqu'à 560 pour 4 points et 14 jours :

| Points | central, 3 j | 7 j | 14 j | sosies, 3 j | 7 j | 14 j | défavorable, 3 j | 7 j | 14 j | 28 j |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 79 | 97 | 100 | 75 | 95 | 100 | 14 | 24 | 33 | 37 |
| 2 | 97 | 100 | 100 | 94 | 100 | 100 | 25 | 43 | 56 | 62 |
| 4 | 100 | 100 | 100 | 99 | 100 | 100 | 44 | 69 | 83 | 88 |
| 6 | 100 | 100 | 100 | 100 | 100 | 100 | 61 | 85 | 94 | 97 |
| 9 | 100 | 100 | 100 | 100 | 100 | 100 | 77 | 96 | 99 | 100 |

- **Un seul point peut ne jamais rien entendre.** Si le groupe n'utilise qu'un tiers de son domaine, toutes choses égales par ailleurs, un point passe de 46 % en 7 jours à 48 % en 28 jours. Ajouter des jours ne sert à rien ; quatre points donnent 94 % en 7 jours.
- **Si le groupe va partout, points et jours se valent** : 1 point pendant 7 jours fait 97 %, comme 2 points pendant 3 jours. Nous attendions un net avantage des points : il n'existe que si le domaine est utilisé inégalement.
- **Ce qui pèse le plus, avec un point et 7 jours** : n'enregistrer que 3 h par jour (64 % au lieu de 97 %), une portée de 50 m (69 %), un groupe de 10 (83 %), un cri toutes les deux heures (87 %), le détecteur faible (90 %).
- **Ne rien trouver n'est pas une absence.** Si l'on donnait une chance sur deux au kwata avant l'étude, il reste 43 % de chances qu'il soit là après 7 jours muets sur un point, dans le cas défavorable ; 15 % après 14 jours sur quatre points avec 560 extraits écoutés, 26 % si l'on s'est arrêté à 30.

## 2. Estimer la part des lieux occupés

Des lieux tirés au hasard ne tombent pas sur les limites des domaines : chacun en chevauche un, deux ou quatre. On ne peut donc pas lire directement la part du territoire occupé. Ce que le plan mesure, c'est la part des lieux **traversés**, c'est-à-dire recoupés par le domaine d'au moins un groupe. Un lieu est le carré qui contient les points avec 100 m de marge. Le tableau donne la part estimée avec 14 jours et 10 extraits au plus par lieu et par jour :

| Disposition (côté du lieu) | Lieux traversés si 20 % des domaines sont occupés | Estimé : central | sosies | défavorable | Lieux traversés si 50 % | central | sosies | défavorable |
|---|---|---|---|---|---|---|---|---|
| 1 point (200 m) | 24 | 23 | 22 | 8 | 58 | 56 | 55 | 20 |
| 4 points à 250 m (450 m) | 30 | 29 | 28 | 11 | 64 | 63 | 62 | 28 |
| **4 points à 500 m (700 m)** | 35 | 35 | 33 | 16 | 71 | 69 | 68 | 38 |
| 4 points étalés (1 600 m) | 60 | 44 | 41 | 19 | 94 | 80 | 78 | 46 |

- **Plus le lieu est grand, plus sa part s'éloigne de celle du territoire.** Avec 4 points étalés, l'estimation ne correspond à aucune des deux. Cette disposition sert à la question 1, pas ici.
- **Le carré de 500 m est le meilleur compromis si l'on ne sait rien.** Il mesure bien sa propre part dans les scénarios central et sosies, et il rate moins de lieux qu'un point seul dans le cas défavorable.
- **Un seul point par lieu suffirait si le groupe va partout** : il donne presque la part du territoire (± 9 à 12 points avec 100 lieux) avec quatre fois moins d'enregistreurs. Mais il s'effondre dans le cas défavorable. L'essai de terrain dira lequel choisir.
- **Cas défavorable** : le groupe n'utilise qu'un tiers de son domaine, et le modèle prend pour vides les lieux traversés où il ne passe jamais. Royle (2006) décrit un défaut plus large : quand la chance de détecter change d'un lieu à l'autre, la part occupée est mal estimée ; le cas des lieux jamais visités est notre application. Plus de lieux ne corrige rien.

Erreur à 95 % (1,96 fois l'erreur quadratique moyenne, biais compris) sur la part des lieux traversés, avec 4 points à 500 m et 14 jours, selon le budget d'écoute :

| Extraits au plus | Pour 100 lieux | central, 50 lieux | central, 100 lieux | sosies, 50 lieux | sosies, 100 lieux | défavorable, 100 lieux |
|---|---|---|---|---|---|---|
| 10 par point et par jour | 56 000 | 13 | 9 à 10 | 13 | 10 | 39 à 64 |
| **10 par lieu et par jour** | 14 000 | 13 | 10 | 14 à 15 | 10 à 11 | 39 à 65 |
| 3 par lieu et par jour | 4 200 | 13 à 14 | 10 | 16 à 18 | 13 à 15 | 40 à 68 |
| 1 par lieu et par jour | 1 400 | 13 | 10 | 31 à 32 | 21 à 27 | 44 à 72 |
| 30 par lieu en tout, part brute | 3 000 | 13 à 14 | 10 | 21 à 28 | 19 à 26 | 46 à 82 |

Les deux valeurs d'une case vont avec 20 % et 50 % de domaines occupés. Le budget de 10 par lieu et par jour est le plus petit qui reste près de ± 10 points même avec des sosies. En s'arrêtant au premier kwata du jour, on écoute en moyenne 80 à 130 extraits par lieu au lieu de 140 (scénarios central et sosies, 20 et 50 %).

**Revenir à la part du territoire** se calcule, mais suppose la taille des domaines connue et les groupes répartis au hasard. 35 % de lieux traversés correspondent à 20 % du territoire avec des domaines de 255 ha, à 17 % avec 150 ha et à 13 % avec 80 ha. Mieux vaut donc publier la part des lieux traversés, et comparer seulement des études de même disposition.

## 3. Le détecteur qui rate ou se trompe

- **Rater des cris coûte peu, si l'on écoute assez longtemps.** Avec 31 % des cris retrouvés au lieu de 75 %, un point pendant 7 jours passe de 97 à 90 %.
- **Se tromper sans écoute ruine l'estimation.** Avec 1,46 fausse alarme par heure, tous les jours sont positifs. Pour une vraie part de 20 %, le modèle simple annonce 100 %. Celui de Royle et Link ne peut rien dire : toutes les parts, de 0 à 100 %, expliquent aussi bien ces données. Il faut descendre à une fausse alarme toutes les 1 000 h pour que le modèle simple donne encore 31 %.
- **Le modèle de Royle et Link (2006) aide, mais ne remplace pas l'écoute.** À une fausse alarme toutes les 100 h, il donne 24 % en moyenne pour une vraie part de 20 %, avec un écart-type de 18 points : une étude seule ne vaut rien. Dès une fausse alarme toutes les 30 h, son intervalle couvre plus de 80 points. Si certains lieux trompent plus le détecteur que d'autres, c'est pire : il donne 36 % à une fausse alarme toutes les 100 h et 91 % à 1,46 par heure, avec un intervalle étroit qui cache l'erreur.
- Ces chiffres portent sur un point par lieu, posé dans un domaine ou dans un vide. Ils sont eux-mêmes optimistes : ils supposent qu'un seuil plus haut écarte les fausses alarmes, ce qui est faux avec des sosies.

## 4. Les points trop proches

36 points en carré, 14 jours, vraie part de 50 %, scénario central :

| Écart entre voisins | Erreur annoncée (±) | Erreur vraie (±) | Les 36 points en valent |
|---|---|---|---|
| 250 m | 15 | 67 | 2 |
| 500 m | 15 | 45 | 5 |
| 1 000 m | 15 | 26 | 14 |
| 1 600 m | 15 | 24 | 34 |
| 2 500 m | 15 | 17 | 36 |

- **Ce n'est pas le même cri entendu deux fois qui gêne**, c'est le même groupe. À 100 m de portée, deux points à plus de 200 m ne partagent aucun cri, mais ils visitent le même domaine : ils posent la même question.
- **Un carré réglé sur la taille des domaines trompe aussi** (1 600 m) : tous les points tombent au même endroit de chaque domaine. L'erreur vraie remonte aussi un peu à 4 000 m (± 20), pour la même raison. Mieux vaut des lieux tirés au hasard, à 2,5 km au moins.
- L'estimation dépasse la vérité de 3 à 5 points même à grande distance : un point posé juste hors d'un domaine occupé entend le groupe voisin.
- Plusieurs points dans un même lieu restent utiles, à condition de les compter comme **un seul lieu** et de dire quelle part on estime (section 2).

## 5. Les écoutes humaines

On classe les extraits de tout le lieu (4 points, 7 jours) du meilleur score au moins bon, et on s'arrête au premier kwata confirmé. Chance de confirmer (%) :

| Extraits écoutés au plus | central | détecteur faible | sosies | défavorable |
|---|---|---|---|---|
| 3 | 100 | 88 | 27 | 27 |
| 10 | 100 | 97 | 65 | 40 |
| 30 | 100 | 100 | 96 | 51 |
| 100 | 100 | 100 | 100 | 63 |

- **Pour dire seulement « présent » : 30 extraits par parcelle**, arrêt au premier kwata. Dans le cas « sosies », une parcelle occupée en demande 10 en moyenne et une parcelle vide toujours 30. Dans le cas défavorable, ce budget ne confirme que 51 % des présences en 7 jours et 64 % en 14 jours, contre 69 % et 83 % avec 10 extraits par point et par jour. Si rien n'est trouvé et que la réponse compte, il faut continuer : 100 extraits donnent 75 % en 14 jours.
- **Pour estimer une part, ce budget ne suffit pas.** S'arrêter au premier cri ne donne pas le nombre de jours positifs, dont le modèle de MacKenzie a besoin, et la part brute est trop basse de 9 à 12 points avec des sosies. Il faut écouter jusqu'à 10 extraits par lieu et par jour (section 2) : 14 000 au plus pour 100 lieux, soit 58 h à 15 s l'extrait (durée posée, non mesurée) et 241 h à 62 s. Cette seconde durée est la seule mesurée, mais sur une autre espèce et des extraits plus longs : nos écoutes d'*A. blanci*, extraits de 30 s, 1 112 écarts entre deux réponses. Un extrait de 3 s ira sans doute plus vite ; chronométrer les premiers avant de fixer le nombre de lieux.
- **L'oreille doit être sûre.** Une erreur sur 1 000 extraits invente un kwata dans 3 % des lieux vides après 30 écoutes ; une erreur sur 100, dans 26 %. Toute première confirmation d'un lieu mérite une seconde écoute par quelqu'un d'autre.

## Plan proposé

1. **Un essai d'abord**, là où la présence est connue par observation directe : 4 points étalés, 14 jours, 6 h à 18 h au moins. Il mesure ce qui manque : cris par jour, portée, part de jours positifs, et si certains points n'entendent jamais rien. Refaire ensuite ce calcul.
2. **Si l'essai écarte le cas défavorable**, des lieux tirés au hasard, à 2,5 km au moins de centre à centre, 4 points chacun en carré de 500 m, 14 jours, 10 extraits au plus par lieu et par jour. Si l'essai ne montre aucun sosie, 3 extraits par lieu et par jour suffisent. Si tous les points entendent le groupe, un seul point par lieu suffit.
3. **Le résultat se présente comme** « la part des carrés de 700 m où passe au moins un groupe ».

Avec 20 enregistreurs, on fait 5 lieux par quinzaine : 50 lieux (± 13 à 15 points) en 20 semaines, 100 lieux (± 10 à 11 points) en 40 semaines. Sur une telle durée, des groupes peuvent changer de zone, ce que le modèle ne prévoit pas.

## Limites

- **Autre espèce** pour toute la voix, et une partie des valeurs lue de seconde main ou dans un résumé. La portée pour un enregistreur n'a été trouvée nulle part : Hutschenreiter et al. (2023) l'ont étudiée en diffusant des cris à sept distances, mais seul le résumé est lisible sans abonnement. C'est l'article à obtenir en premier.
- **Chasse non simulée.** Un groupe chassé peut se taire ; le scénario défavorable en donne une idée, pas une mesure.
- **Cris simplifiés** : même chance d'être reconnu à 10 m et à 95 m, même rythme à toute heure, pas de pluie ni de cigales. Les atèles crient aussi la nuit (Spaan et al.) ; les longs cris des mâles portent bien plus loin : les deux augmenteraient la détection.
- **Domaines carrés et sans recouvrement**, tous de même taille, occupés indépendamment les uns des autres, et lieux alignés sur eux. La part des lieux traversés en dépend. Au Pérou, ils se recouvrent de 10 à 15 % (Symington 1988).
- **Oreille parfaite** dans les sections 1, 2 et 4.
- **L'horaire de Lawson et al.** vient de nos notes de lecture et de la relecture : leur article n'a pas pu être rouvert pendant la correction.

## Sources

- MacKenzie et al. 2002, *Ecology* 83 : 2248–2255 (notice) ; MacKenzie et Royle 2005, *Journal of Applied Ecology* 42 : 1105–1114 (résumé ; la formule de variance du code est écrite de mémoire, puis vérifiée par simulation) ; Royle et Link 2006, *Ecology* 87 : 835–841 (résumé) ; Royle 2006, modèles à détection inégale (titre et notice).
- Lawson et al. 2023, <https://doi.org/10.1098/rspb.2022.2473> (texte) ; Passos et al. 2026, <https://doi.org/10.1002/ajp.70234> (texte) ; Briseño-Jaramillo et al. 2022, <https://doi.org/10.1098/rstb.2021.0309> (texte publié) et <https://doi.org/10.1101/2022.05.25.492876> (prépublication) ; Hutschenreiter et al. 2023, <https://doi.org/10.1080/09524622.2023.2246413> (résumé) ; Spaan et al., <https://doi.org/10.1007/s10329-025-01227-y> (titre ; résumé dans nos notes).
- Symington 1988, <https://doi.org/10.1002/ajp.1350150106> (résumé) ; notice *Ateles paniscus* du Handbook of the Mammals of the World, <https://zenodo.org/records/5727286> (texte) ; Animal Diversity Web, *Ateles paniscus* (extrait de recherche).

## Refaire

`uv run --no-sync python scripts/plan_suivi_kwata/simuler.py` (environ 20 minutes sur une machine très chargée ; `--etape` refait un seul tableau), puis `figure.py`. Les tableaux complets sont dans `resultats/`. Changer une valeur de `SCENARIOS` suffit pour refaire le calcul après l'essai de terrain.
