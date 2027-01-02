# À quelle distance un tir ou un cri d'atèle serait-il encore retrouvé ?

Écrit le 2 janvier 2027, en autonomie. Hypothèses et critères fixés avant les mesures : [PROTOCOLE.md](PROTOCOLE.md). C'est un calcul, pas une mesure de terrain : aucun tir ni cri de Guyane n'a servi.

## En bref

- **Tir de calibre 12 : une portée efficace d'environ 450 à 1 300 m, 735 m aux hypothèses centrales**, si l'on accepte dix fausses alarmes par heure. Avec une seule, 220 à 580 m, centre 360 m.
- **Le modèle n'est pas validé : c'est un ordre de grandeur.** Des deux critères fixés d'avance, l'un ne peut pas être vérifié, car l'article du Belize ne dit pas ce que mesurent ses décibels. L'autre est rempli à 9 m près, et ne le serait plus avec une perte en forêt à peine plus forte. Selon notre protocole, on ne conclut donc pas sur la portée. La fourchette sert à choisir les valeurs à essayer dans un plan, pas à calculer une densité de tirs. À dix fausses alarmes par heure, 37 % des tirs retrouvés par le calcul viennent de plus de 1 000 m, distance au-delà de laquelle le Belize n'a pas de tir d'essai (6 % à une par heure).
- **Les 1,2 km du plan de suivi des tirs sont tout en haut de la fourchette.** Avec 735 m, chaque point d'écoute couvre 1,7 km² au lieu de 4,5, soit 2,7 fois moins.
- **Cri d'atèle : un ordre de grandeur de 60 à 185 m, sans conclusion.** Nous n'avons trouvé ni la force de ce cri, ni une portée d'enregistreur pour l'atèle. Le seul point de comparaison est un autre singe, le titi roux (125 à 200 m) : même ordre de grandeur, sans rien prouver pour l'atèle. Les 100 m du plan de suivi du kwata restent une supposition raisonnable, pas un résultat.
- **Le fond sonore change tout** : pour un même tir, la portée efficace va de 155 m quand le fond est fort à 1 365 m quand il est calme.

La **portée efficace** est le rayon d'un cercle où tout serait retrouvé et qui donnerait autant de sons que la réalité, où la chance baisse peu à peu. C'est la valeur à mettre dans un plan de suivi.

![Part retrouvée selon la distance, et effet de chaque hypothèse](portee.png)

En haut, la bande va de 5 à 95 % des 2 000 tirages d'hypothèses. En bas, chaque barre fait varier une seule hypothèse ; le trait noir est le cas central.

## Comment on a calculé

1. **La perte entre la source et le micro**, fréquence par fréquence : 6 dB à chaque doublement de la distance, absorption de l'air (norme ISO 9613-1), perte de la forêt de 0,018 dB par kHz et par mètre ([Haupert, Sèbe et Sueur 2023](https://doi.org/10.1111/2041-210X.14020), Guyane, au sonomètre), effet du sol et des échos. Les mêmes auteurs trouvent moins avec un enregistreur autonome, l'appareil le plus proche du nôtre : 0,011 en Guyane ([page de leurs programmes](https://github.com/ear-team/HAUPERT_MEE_2022), relue le 2 janvier ; un extrait de la prépublication dit 0,012). Nous avons gardé 0,018, choisi avant les mesures, et donné l'effet de 0,011 plus bas.
2. **Le fond de nos sites en décibels réels** : 30 heures, trois points d'écoute, de 5 h à 20 h. Le fabricant publie la sensibilité du micro à 4 dB près. La médiane est de 48 dB dans la bande des tirs, et 90 % des fenêtres sont entre 31 et 64 dB. Au Belize, le fond publié va de 33 à 55 dB.
3. **Les aigus partent d'abord** : les sons publics sont filtrés comme le ferait la distance, mélangés à nos fonds et notés par Perch 2.0. Pour les tirs, 120 couples (40 fonds, 90 tirs différents du Belize, de savane et du Vietnam, à poids égal) ; pour les atèles, 70 couples (35 fonds, 34 sons). Chaque jeu est public et étranger à nos sites ; Perch n'a pas été réentraîné.
4. **La fourchette** : 2 000 tirages de toutes les hypothèses entre leurs bornes, avec tirage avec remise des fonds. Ce n'est pas un intervalle de confiance, car plusieurs bornes sont posées et non mesurées.

Perdre ses aigus coûte cher à un tir. À 30 dB au-dessus du fond et une fausse alarme par heure, Perch retrouve 65 % des tirs entiers, 36 % de ceux qui ont perdu 16 dB par kHz, 11 % à 32 dB par kHz et 2 % à 64. À dix fausses alarmes, l'effet est plus faible : 95, 91, 80 et 59 %. La grille va jusqu'à 64 dB par kHz, ce que la forêt retire au-delà de 2 400 m aux hypothèses centrales.

## Résultats

| | Un son sur deux retrouvé jusqu'à | Un sur dix jusqu'à | Portée efficace |
|---|---|---|---|
| Tir, 10 fausses alarmes par heure | 410 m [215 ; 765] | 1 235 m [735 ; 2 110] | 735 m [445 ; 1 305] |
| Tir, 1 par heure | 155 m [75 ; 295] | 615 m [380 ; 985] | 360 m [220 ; 580] |
| Atèle, 10 par heure (force supposée) | 30 m [10 ; 60] | 170 m [90 ; 300] | 105 m [60 ; 185] |
| Atèle, 1 par heure (force supposée) | 15 m [0 ; 30] | 130 m [70 ; 230] | 85 m [50 ; 145] |

Entre crochets, 5 à 95 % des tirages.

**Ce qui pèse le plus pour un tir** (portée efficace, dix fausses alarmes par heure) :

| Hypothèse | Bornes | Portée efficace |
|---|---|---|
| Sol et échos | 16 à 0 dB perdus (en partie posé) | 465 à 1 110 m |
| Force du tir à 1 m | 145 à 161 dB de pic | 410 à 1 005 m |
| Durée de l'onde du tir | 0,3 à 1 ms (posé) | 535 à 1 085 m |
| Perte de la forêt | 0,030 à 0,010 dB par kHz et par mètre (posé) | 585 à 920 m |
| Étalonnage du micro | ± 4 dB | 590 à 910 m |
| Air (chaleur, humidité) | 32 °C et 60 % à 24 °C et 95 % | 725 à 745 m |

**Avec les pertes en forêt publiées au lieu des bornes posées** : 890 m avec 0,011 (enregistreur, Guyane), 735 m avec 0,018, 705 m avec 0,020. À une fausse alarme par heure : 435, 360 et 345 m. Toutes restent dans la fourchette.

Deux autres façons de calculer restent aussi dans la fourchette : sans filtrer les aigus, 1 030 m ; avec la table de feuillage de la norme ISO 9613-2, 805 m, mais la distance de moitié tombe alors à 240 m.

Pour l'atèle, la force du cri domine : de 85 à 105 dB à 1 m, la portée efficace va de 50 à 205 m. La borne de 105 dB est celle du duo des titis ([étude de 2023](https://doi.org/10.3389/fevo.2023.1173722)) ; les deux autres valeurs sont posées.

## Confrontation aux portées publiées

| Source | Ce qui est publié | Le modèle |
|---|---|---|
| Belize, [Prince et al. 2019](https://doi.org/10.3390/s19030553) | un tir sous 60 dB ne se distingue plus | 60 dB atteints à 690, 370 ou 2 980 m selon ce que « 60 dB » veut dire (critère : 400 à 1 200 m, **non vérifiable**) |
| Belize, mêmes auteurs | 33 tirs sur 34 à 300 m, 23 sur 49 à 500 m, 1 sur 18 à 1 000 m | avec le fond du Belize : 78 %, 52 % et 16 % |
| Cameroun, [Astaras et al. 2020](https://doi.org/10.1017/S0376892920000193) | 1,2 km | 11 % retrouvés à cette distance |
| Brésil, [Oliveira et al. 2026](https://doi.org/10.5194/wbf2026-108) et [Martínez Pardo et al. 2022](https://doi.org/10.1016/j.biocon.2022.109600) | 900 m ; 1,5 km | entre la distance de moitié et un peu plus que celle d'un sur dix |
| Équateur, **titi roux**, un autre singe, [van Kuijk et al. 2023](https://doi.org/10.3389/fevo.2023.1173722) | duo d'environ 105 dB à 1 m ; portée d'au moins 125 à 200 m, Song Meter SM2 | pour un cri d'atèle supposé aussi fort : portée efficace de 160 m (une fausse alarme par heure) à 205 m (dix) |

**Premier critère, le niveau de 60 dB : on ne peut pas dire s'il est rempli.** L'article ne nomme ni l'appareil, ni la pondération, et ne dit pas s'il s'agit d'un niveau de crête ou d'une moyenne. Avec notre définition, une moyenne sur 20 ms, le modèle passe sous 60 dB à 690 m, dans l'intervalle. Lu comme un sonomètre réglé sur « rapide » (moyenne sur 125 ms, 8 dB de moins), c'est 370 m, en dehors. Lu comme une crête (23 dB de plus à la source), c'est près de 3 km, en dehors aussi.

**Second critère, la distance de moitié entre 400 et 1 500 m : rempli à 409 m, donc fragile.** Avec une perte en forêt de 0,020 au lieu de 0,018, elle tombe à 396 m et le critère est manqué ; avec 0,011, elle monte à 470 m.

- **Le modèle ne reproduit pas la forme de la courbe du Belize.** À dix fausses alarmes par heure, il est trop pessimiste de près (78 % contre 97 % à 300 m) et juste de loin (28,5 tirs attendus sur 101 entre 600 et 1 000 m, 29 observés). Au débit de leur détecteur, environ 145 par heure, c'est l'inverse : juste à 300 m, mais deux fois trop de tirs de loin (64 contre 29). Leur détecteur n'est pas Perch : on ne peut pas départager.
- **Sans modèle**, les 252 tirs d'essai du Belize donnent une portée efficace d'environ 680 m [630 ; 720], en ne comptant rien au-delà de 1 000 m et à environ 145 fausses alarmes par heure. L'intervalle ignore le relief, il est donc trop étroit. À débit et coupure égaux, notre modèle donne 839 m, mais leur détecteur n'est pas Perch. Ce chiffre ne confirme donc pas nos 735 m, calculés à dix fausses alarmes par heure et sans coupure.
- **À une fausse alarme par heure, la distance de moitié est de 155 m**, sous le critère, qui n'était posé que pour dix.
- **Les critères étaient larges**, et écrits après un calcul de tête de la perte. Les remplir ne prouve pas que chaque terme est juste : deux erreurs peuvent se compenser.
- **Le titi roux ne valide pas la partie atèle.** C'est une autre espèce, un autre cri et un autre appareil ; les 125 à 200 m viennent surtout d'une écoute humaine des enregistrements, et 200 m était la plus grande distance essayée. À cette force, le modèle ne retrouve déjà plus qu'un cri sur deux à 70 m.
- **Les portées publiées n'ont pas le même sens.** L'article du Cameroun ne dit ni le nombre de tirs d'essai ni ce qui compte comme détecté. Pour le Gabon, aucune portée n'a été trouvée.
- **Le relief compte sans doute beaucoup** : au Belize, 0 tir sur 21 retrouvé à 800 m, mais 9 sur 13 à 900 m. Le modèle l'ignore.

## Ce que cela change aux plans de suivi

- **[Tirs](../plan_suivi_tirs/RAPPORT.md).** Le plan présente 1,2 km et 500 m à égalité. Le centre du modèle est entre les deux. À chasse égale, un point entendrait 0,4 fois ce que suppose le plan à 1,2 km (de 0,14 à 1,2 fois sur la fourchette). Il faut donc lire aussi les lignes défavorables du plan. Au seuil d'une fausse alarme par heure, le centre (360 m) est même sous les 500 m.
- **[Kwata](../plan_suivi_kwata/RAPPORT.md).** Le plan suppose que tout cri est capté à moins de 100 m et aucun au-delà, avec des essais à 50 et 200 m. L'ordre de grandeur est le même, mais un cri sur deux serait déjà perdu à 30 m, et quelques-uns seraient retrouvés à 200 m.

## Mesurer la vraie portée sur place

**But** : remplacer les hypothèses par des mesures, sans arme à feu.

- **Matériel** : un haut-parleur étalonné (niveau vérifié au sonomètre à 1 m avant et après chaque ligne), des enregistreurs du modèle utilisé, au gain habituel, vérifiés avec un calibrateur.
- **Sons** : un balayage de fréquences de 10 secondes, de 50 à 6 000 Hz, puis des cris d'atèle publics diffusés à 95 dB à 1 m. Un haut-parleur portable est bien plus faible qu'un fusil (environ 132 dB sur 20 ms selon le modèle). Le balayage sert à mesurer la **perte** ; sa durée compense jusqu'à 27 dB une fois l'enregistrement traité. Sous 100 Hz environ, un petit haut-parleur ne donne presque rien : il faudra le dire.
- **Distances** : 50, 100, 200, 400, 800 et 1 200 m pour le balayage ; 25, 50, 100, 200 et 400 m pour les cris, avec le haut-parleur en hauteur si possible.
- **Répétitions** : trois diffusions par distance suffisent. Passer de trois à dix n'apporte presque rien ; ce sont les lignes de marche, chacune dans un endroit différent, qui comptent.
- **Combien de lignes** : 12, soit 216 balayages. Simulation de 1 000 essais, pour une vraie distance de moitié de 400 m :

| Écart supposé entre lignes | 4 lignes | 8 | 12 | 20 | 30 |
|---|---|---|---|---|---|
| 3 dB | 285 à 525 m | 310 à 480 | 330 à 470 | 340 à 450 | 345 à 435 |
| 6 dB | 225 à 645 m | 265 à 545 | 285 à 520 | 310 à 485 | 315 à 465 |
| 10 dB | 150 à 915 m | 205 à 665 | 225 à 610 | 260 à 560 | 275 à 520 |

L'écart entre lignes n'est mesuré nulle part. Il faut donc commencer par 4 lignes, le calculer, puis fixer le nombre final avec ce tableau.

- **Conditions** : noter l'heure, le vent, la pluie et la pente ; répartir les lignes entre matin, midi et soir, puisque le fond pèse autant que la distance.
- **Cadre** : accord écrit du gestionnaire du site, et vérification auprès de lui des autorisations nécessaires pour diffuser des cris d'une espèce protégée. Loin des habitations, hors des heures sensibles, peu de cris au même endroit, arrêt si des animaux répondent. De vrais tirs d'essai, s'ils sont un jour voulus, relèvent des seuls agents habilités.

## Limites

- **La perte de la forêt a été mesurée sur 100 m** et prolongée ici plus de dix fois plus loin. Nous n'avons lu que le résumé, des extraits et la page des programmes, pas l'article entier : 0,018 et 0,020 viennent d'extraits, un autre extrait dit 0,019 ± 0,001 au sonomètre en Guyane, et cette incertitude n'est pas reprise.
- **Force et durée du tir** : valeurs tirées de tableaux et d'extraits, mesurées sur le côté du canon et pas toujours dans les mêmes conditions. Derrière le tireur, le son est plus faible d'environ 15 dB. Près du canon, l'onde perd un peu plus que 6 dB par doublement, ce que le modèle ignore.
- **Étalonnage** : la sensibilité est celle du Song Meter Mini 2 ; nos appareils sont de la première version.
- **Ni relief, ni vent, ni température selon la hauteur, ni vraie réverbération.**
- **Clips déjà usés par la distance** : le filtre retire des aigus une seconde fois. D'où le calcul sans filtre, qui donne l'autre borne.
- **Écrêtage** : à 40 dB, environ la moitié des mélanges de tirs dépassent le maximum du fichier ; pour les atèles à 30 dB, aussi.
- **Perch a sans doute appris une partie des sons d'atèles** : leur portée est optimiste. Les longs cris des mâles, qui portent plus loin, ne sont pas traités.
- **Trois points d'écoute, aucun enregistrement entre 20 h et 5 h.**

## À obtenir

[Hutschenreiter et al. 2023](https://doi.org/10.1080/09524622.2023.2246413) ont diffusé des cris d'atèle à sept distances d'enregistreurs : c'est la mesure qui manque ici, mais seul le résumé est lisible sans abonnement.

## Refaire les calculs

Avec `uv run --no-sync python scripts/portee_detecteurs/` suivi de `portee_mesurer.py kwata` (3 minutes), `portee_mesurer.py tirs` (13 minutes), qui reprennent où ils se sont arrêtés, puis `portee_calculer.py` (moins de 5 minutes). Il faut les sorties de `injection_fond_guyane`. Les tableaux vont dans `rapports/swarm-janvier/portee-detecteurs/`, non versionné. Tests : `tests/portee_detecteurs/`.
