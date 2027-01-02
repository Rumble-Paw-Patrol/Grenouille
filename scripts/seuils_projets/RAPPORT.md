# Quel seuil pour les coups de feu, la pluie et le kwata ?

1er janvier 2027. Méthode fixée avant les calculs : [PROTOCOLE.md](PROTOCOLE.md), avec les changements faits ensuite.

## En bref

- **Le seuil actuel ne trie presque rien en Guyane.** Au réglage en service, les modèles signalent 96 extraits de 5 s sur 100 (coups de feu), 85 (pluie) et 99 (kwata). Personne n'a encore écouté ces extraits : on ne sait pas combien sont justes, mais un tri qui garde presque tout ne fait gagner aucun temps.
- **Un seuil réglé sur des jeux publics ne tient pas sa promesse ailleurs.** Réglé pour 20 fausses alarmes par heure, le modèle des coups de feu en donne 317 au Belize et aucune au Vietnam.
- **Règle proposée : partir du temps d'écoute.** On choisit combien d'extraits de 15 s on veut écouter, par exemple 100 par lot d'enregistrements, et on prend les mieux notés de ce lot. Le volume est alors connu d'avance : 25 minutes de son au plus, soit environ 1 h 45 de travail si chaque extrait prend une minute, réponse comprise. C'est la seule règle retenue pour régler le tri. La part d'extraits justes reste inconnue jusqu'à l'écoute.

![En haut, 85 à 99 extraits de Guyane sur 100 sont signalés aujourd'hui. En bas, un seuil réglé pour 20 fausses alarmes par heure en donne de 0 à 317 selon le jeu.](figures/seuils.png)

*En bas : chaque point est un jeu que le modèle et le seuil n'avaient jamais vu. Le trait est l'intervalle à 95 %, par tirage avec remise des points d'écoute. La savane n'a pas de trait : deux séances de tir et trois dates d'orage ne suffisent pas à en calculer un.*

## Pourquoi « 10 justes sur 100 » ne veut rien dire quand la cible est rare

La part de signalés justes (la précision) dépend de la rareté de la cible. Formule de Bayes, où π est la part de passages avec la cible, R la part des cibles trouvées et F la part des passages sans cible signalés à tort :

précision = π × R / (π × R + (1 − π) × F)

**Exemple.** Un million de passages, dont 1 000 avec un tir. Le modèle trouve 900 tirs (R = 0,9) et se trompe sur 1 passage sans tir sur 100 (F = 0,01), soit 9 990 fausses alarmes. Sur 10 890 passages signalés, 900 sont justes : 8 sur 100. Avec dix fois moins de tirs, il en reste moins de 1 sur 100, avec le même modèle et le même seuil.

Voici ce que donne la règle actuelle dans des jeux tenus à l'écart (logistique sur Perch 2.0) :

| Jeu écarté | R | F | Justes sur 100 signalés, dans le jeu | Si 1 passage sur 100 a la cible | Si 1 sur 1 000 |
|---|---|---|---|---|---|
| Coups de feu, Belize | 1,00 | 0,86 | 10 | 1,2 | 0,1 |
| Coups de feu, Vietnam | 0,83 | 0,09 | 60 | 8,8 | 0,9 |
| Pluie, BE-Ambient | 1,00 | 0,57 | 47 | 1,7 | 0,2 |
| Pluie, EDANSA | 0,75 | 0,16 | 84 | 4,7 | 0,5 |
| Kwata, iNaturalist | 0,65 | 0,08 | 36 | 7,6 | 0,8 |
| Kwata, zoos | 0,82 | 0,42 | 45 | 1,9 | 0,2 |

Les raretés sont des hypothèses de calcul. Celle de la Guyane est inconnue.

## Les règles comparées

Quatre règles, deux scores (la logistique de l'application, et la sortie de Perch 2.0 sans entraînement), treize jeux. « Tenir » veut dire : entre la moitié et le double de la valeur promise ; pour une précision (A et B), au moins la moitié.

| Règle | Ce qu'elle promet | Ce qu'on observe |
|---|---|---|
| A. Actuelle | une précision, à la part de positifs des jeux publics | promesse tenue dans 21 cas sur 22, mais vide : à cette part de positifs, signaler presque tout y suffit souvent |
| B. Précision corrigée d'une rareté supposée | la même précision, à cette rareté | sous la moitié de la promesse dans 13 cas sur 44 ; dans 13 autres, rien n'est signalé |
| C. Fausses alarmes par heure fixées (1, 5 ou 20) | ce nombre | tient dans 7 cas sur 78, dépasse le double dans 19, reste sous la moitié dans 52 |
| C'. Idem, réglée sur le pire jeu | au plus ce nombre | dépasse encore le double dans 15 cas sur 78 |
| D. Budget d'écoute, sur le lot lui-même | un nombre d'extraits | tient toujours, par construction |

Les cas sous la moitié ne sont pas tous des échecs : plusieurs jeux sont trop petits pour mesurer 1 fausse alarme par heure. Albufera n'a que 171 passages sans tir, soit 14 minutes. Les dépassements, eux, sont nets : pour 1 fausse alarme par heure promise, le modèle des coups de feu en donne 218 au Belize (intervalle de 43 à 232, dont la borne basse varie de plusieurs unités d'une série de tirages à l'autre).

Les jeux qui dépassent contiennent des sons choisis difficiles : au Belize, des fausses alarmes d'un autre détecteur ; dans ESC-50, des sons proches de la pluie. Une forêt ordinaire peut être plus facile, ou non. Trois ou quatre publications par projet ne permettent pas de prédire l'écart dans un lieu nouveau.

**En Guyane, l'écart change de sens selon le score.** Réglé sur les jeux publics pour 20 par heure, le modèle du kwata signalerait 351 extraits de 5 s par heure, celui des coups de feu 75 et celui de la pluie 339. Perch sans entraînement, réglé de même, en signalerait 0,1, 1,7 et 127.

**Un seuil de budget ne se réutilise pas d'un point d'écoute à l'autre.** Fixé sur 94 points de Guyane puis appliqué au 95e, il donne un volume entre la moitié et le double du volume prévu pour seulement 15 à 46 points sur 100, selon la cible et le volume (sortie de Perch). On recalcule donc le seuil pour chaque lot.

## Ce que le budget permet de trouver

À volume égal, 20 passages sans cible signalés par heure, seuil réglé sur le jeu lui-même, part des passages avec la cible qui sont trouvés :

| Jeu | Logistique | Perch sans entraînement |
|---|---|---|
| Coups de feu : Albufera / Belize / Savane / Vietnam | 0,07 / 0,30 / 0,67 / 0,78 | 0,22 / 0,46 / 0,87 / 1,00 |
| Pluie : BE-Ambient / EDANSA / ESC-50 / hardRain Brésil / Java | 0,99 / 0,55 / 0,03 / 1,00 / 1,00 | 0,91 / 0,13 / 0,20 / 1,00 / 1,00 |
| Kwata : iNaturalist / zoos | 0,56 / 0,20 | 0,78 / 0,23 |

Pour les coups de feu, Perch sans entraînement classe mieux dans les quatre jeux ; pour le kwata, dans les deux. Ces écarts n'ont pas été testés. Le banc encodeurs × têtes dira s'ils se confirment. Perch a appris sur les sources des deux jeux de kwata et d'ESC-50 : ses scores y sont flatteurs. Pour le kwata, un passage silencieux d'un fichier positif compte comme manqué, donc ces parts sont trop basses.

## Proposition

**1. Tout de suite, sans rien régler : écouter les mieux notés, plus 30 extraits tirés au hasard si l'on veut une fréquence.** Les mieux notés servent à trouver le son ; seuls, ils ne disent jamais dans quelle part des enregistrements il est. Les 30 au hasard le disent, avec un intervalle large ([documentation/nouvelle-cible.md](../../documentation/nouvelle-cible.md)). Les files d'écoute déjà tirées suivent une autre règle, des tranches de score, faite pour estimer ; on les écoute comme elles sont. Le programme `seuil_budget.py` donne le seuil pour un budget, la liste à écouter et ce qu'on peut en attendre. Il affiche la durée à écouter, et dit quand le budget est trop petit, ou trop grand, pour la part de cibles retrouvées que l'on suppose :

    uv run --no-sync python scripts/seuils_projets/seuil_budget.py scores.parquet --colonne score --enregistrement recording_id --debut offset_s --budget 100 --liste a_ecouter.csv

Un passage sans score est laissé de côté, et compté. Un passage noté sans nom d'enregistrement ou sans début arrête le programme, qui en donne le nombre : il ne pourrait pas être retrouvé pour l'écoute, et le retirer fausserait le tri.

Point de départ : 100 extraits par lot pour chaque cible. C'est un choix. Chaque enregistrement est découpé en extraits de 15 s, notés par leur meilleur passage : 100 extraits font donc 25 minutes de son au plus, quelle que soit la taille du lot. **Le travail est plus long** : 62 secondes par extrait en moyenne entre deux réponses dans nos écoutes d'*A. blanci* (1 112 écarts), soit environ 1 h 45 pour 100. Cette mesure vient d'une autre espèce et d'extraits de 30 s : chronométrer les 20 premiers. Vérifié avec les modèles en service sur des lots de 30, 60, 100, 300 et 6 753 enregistrements de 2 minutes : 100 extraits et 25 minutes de son à chaque fois, pour les trois cibles.

**Le lot doit être bien plus grand que le budget.** Une heure d'enregistrement ne compte que 240 extraits : en écouter 100, c'est déjà écouter 42 % du lot. Le tri devient utile à partir de quelques heures (5 % du lot pour 8 heures). Si le budget couvre tout le lot, le programme prévient que rien n'est trié. Un son coupé par le bord d'un extrait peut s'entendre mal : la liste donne aussi le début du meilleur passage. Si aucun n'est juste, la précision du haut du classement est au plus de 3,6 sur 100 (Clopper et Pearson, 1934).

**2. Dans les `detecteur.yaml`, un garde-fou, pas une règle.** On ne règle pas le tri avec ce nombre : c'est le budget qui le règle. Le kit ne connaît pas encore la règle du budget. En attendant, la règle C s'écrit avec des réglages qui existent déjà. Elle ne garantit pas le nombre de fausses alarmes, mais elle évite de tout signaler. La section `decision` deviendrait :

    decision:
      min_precision: 0.1      # Rain : garder 0.8
      prevalence: null
      unit: extract
      extract_s: 5
      max_false_positives: 0.14

Les trois dernières lignes sont les mêmes pour Gunshot, Kwata et Rain. `max_false_positives` se lit « pour 100 extraits sans la cible » : avec 720 extraits de 5 s par heure, 0,14 correspond, sur le papier, à 1 fausse alarme par heure ; cette promesse ne tient presque jamais d'un jeu à l'autre (7 cas sur 78, plus haut). Avec `unit`, `min_precision` ne sert plus ; il reste écrit pour revenir en arrière. Le commentaire au-dessus de la section est à réécrire aussi.

| Projet | Seuil actuel | Seuil proposé (estimé) | Extraits signalés par heure en Guyane, avant | Après | Part des extraits avec la cible trouvés, jeux publics mélangés |
|---|---|---|---|---|---|
| Gunshot | −3,15 | 3,39 | 692 | 2,0 | 0,51 |
| Kwata | −2,79 | 3,90 | 712 | 23 | 0,22 |
| Rain | −3,44 | 2,87 | 612 | 148 | 0,91 |

Une heure compte 720 extraits de 5 s ; un extrait est signalé si l'une de ses fenêtres l'est. La dernière colonne est optimiste : d'autres points des mêmes jeux ont servi à apprendre. Le kwata perdrait près de 8 extraits positifs sur 10, mais une partie de ceux-là sont des silences. Comptée par fenêtre, comme dans le tableau précédent, sa part trouvée est de 0,17.

**Pour la pluie, ce réglage ne permet pas de se passer d'écoute.** À 148 extraits signalés par heure, même un modèle qui ne manque aucune pluie aurait au plus 48 signalés justes sur 100 si 1 extrait sur 10 est pluvieux, et au plus 5 si c'est 1 sur 100 : il n'y a pas assez de pluie pour remplir les extraits signalés. Le nombre promis, 1 fausse alarme par heure, serait alors largement dépassé. Les 80 justes sur 100 demandés aujourd'hui ne pourraient être atteints que si au moins 1 extrait sur 6 est pluvieux. Ne pas prendre ces détections comme mesure de la météo avant l'écoute. Un réglage plus large (0,7, soit 5 par heure) signalerait 246 extraits par heure pour trouver 0,95 des pluies au lieu de 0,91 : il n'est pas retenu.

**Un effet à connaître : la règle par enregistrement change.** Dès que `unit` est écrit, le kit ignore la section `aggregate`. Aujourd'hui, il faut 5 fenêtres étalées sur 10 s pour la pluie et 2 fenêtres pour le kwata ; ensuite, une seule fenêtre suffira à déclarer un enregistrement positif. Aux seuils proposés, sur les mêmes enregistrements de Guyane, 35 sur 100 seraient positifs pour la pluie au lieu de 29 avec l'ancienne règle, et 17 au lieu de 12 pour le kwata. Rien ne change pour les coups de feu (2,5 sur 100), où une fenêtre suffit déjà.

Ces réglages ne prennent effet qu'après un nouvel entraînement (`kit <projet> train`), qui écrit sur le disque des données. Le kit accepte ces lignes et choisit ces seuils ; l'écran de l'application n'a pas été essayé avec.

**3. À ajouter au kit : la règle du budget**, par exemple `decision.budget: 100`, recalculée pour chaque lot analysé.

## Après les écoutes de Guyane

1. Estimer la rareté et la précision avec `scripts/tirs_pluie_kwata/estimer.py` (files de 160 et 170 extraits, aucune écoutée à ce jour).
2. Pour la pluie, écrire la rareté mesurée dans `prevalence` et revenir à une précision visée, si l'intervalle est assez étroit.
3. Pour les tirs et le kwata, garder le budget. La file ne donnera ni la rareté ni la part de cibles trouvées ([protocole](../../documentation/tirs-pluie-kwata/protocole.md)). Elle donnera la précision du haut du classement, donc le nombre d'extraits à écouter pour un tir confirmé.
4. Régler les fausses alarmes sur les extraits de Guyane écoutés sans la cible, à la place des jeux publics, puis refaire ce rapport.

## Limites

- Les mesures de Guyane portent sur les points d'écoute d'entraînement d'A. blanci seulement, sans le jeu de test : 54 090 enregistrements et 95 points d'écoute pour Perch sans entraînement (sur 54 728 permis, les autres n'ont pas de score) ; 6 753 enregistrements et 53 points d'écoute, tirés par blocs, pour les modèles en service, soit 317 391 fenêtres et 162 072 extraits de 5 s.
- Ces modèles notent une fenêtre toutes les 2,5 s, Perch sans entraînement une toutes les 5 s. Avec deux fenêtres par extrait, un extrait a plus de chances d'être signalé. Dans les jeux publics, tout est compté en fenêtres, pour 720 fenêtres, sauf la dernière colonne du tableau des réglages.
- Les jeux publics sont des clips courts et choisis. Une heure de clips n'est pas une heure de forêt.
- Dans les jeux à moins de cinq points d'écoute (Albufera, hardRain, Manaus), l'intervalle est trop étroit. Zéro fausse alarme observée n'en garantit pas zéro.
- Seul Perch 2.0 est mesuré ici. Les modèles sur BirdNET ont le même réglage, pas vérifié en Guyane.

## Refaire

Dans l'ordre, par projet : `scores.py` (2 à 12 minutes pour Gunshot et Kwata, 25 pour Rain), `guyane.py` (5 minutes, une seule fois), `mesurer.py` (4 à 15 minutes), puis `figure.py`. Les données viennent de `scripts/banc_projets/extraire_projets.py`. Les tableaux complets vont dans `rapports/swarm-janvier/seuils/`, jamais versionnés.
