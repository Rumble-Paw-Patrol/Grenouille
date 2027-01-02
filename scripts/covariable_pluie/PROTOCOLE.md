# La pluie notée à côté de chaque son : le score d'un détecteur bouge-t-il avec elle ? Protocole

Écrit le 1er janvier 2027, avant le calcul du moindre lien entre la pluie et un score dans ce chantier. Tout changement ultérieur se note à la fin, avec sa raison.

## Ce qui était déjà connu

- La décision n° 300 : aucun son n'est écarté pour la pluie, un nombre est noté à côté de chaque son. C'est la réponse « Rain » de Perch 2.0 si le son est encodé, sinon le niveau sonore entre 0,6 et 1,2 kHz (`scripts/signal_pluie/RAPPORT.md`).
- L'étude des erreurs du détecteur d'A. blanci (`documentation/erreurs-du-detecteur.md`, 25 décembre 2026) a déjà regardé la réponse « Rain » élevée comme cause de fausse alerte, sur les mêmes extraits. Elle trouvait moins de fausses alertes, et non plus, quand ce nombre est élevé, sans que ce soit démontré pour les deux encodeurs. La partie « A. blanci, cible absente » n'est donc pas une question neuve : elle est refaite avec une autre mesure, et ne compte pas comme une confirmation indépendante.
- L'étude des tirs (`scripts/signal_tirs/RAPPORT.md`) : en savane, des orages trompent Perch.
- Les AP de chaque modèle par jeu (`documentation/tirs-pluie-kwata/comparaison/`), et l'effectif de chaque jeu.

## La question

Quand le nombre « pluie » monte, le score d'un détecteur monte-t-il ou baisse-t-il ? La question se pose deux fois : sur les sons **sans la cible** (un score qui monte fait des fausses alertes) et sur les sons **avec la cible** (un score qui baisse fait manquer des présences).

Aucun de ces sons n'a été écouté pour la pluie, ni dans Gunshot, ni dans Kwata, ni chez A. blanci. On écrit donc « le nombre est élevé », jamais « il pleut ».

## Les données

| Projet | Unité | Strate | Groupe tiré | Sons avec la cible |
|---|---|---|---|---|
| Gunshot | fichier des jeux publics | jeu | point d'écoute | étiquette des auteurs du jeu |
| Kwata | fichier des jeux publics | jeu | point d'écoute | étiquette des auteurs du jeu |
| A. blanci | extrait de 30 secondes de lot1 et lot2 | campagne de pose | point d'écoute, ou jour pour les stations de 2023, qui n'ont qu'un point | dernière version de l'écoute, intervalle encore valable, A. blanci sûr (`blanci`, `blanci_chorus`) |

Le jeu test_v1 et les points d'écoute de test d'A. blanci ne sont pas lus. Les résultats d'A. blanci sont agrégés, sans site ni date, et restent dans `rapports/`.

## Les deux nombres « pluie »

- **Rain** : la moyenne, sur les fenêtres de 5 secondes du son, de la réponse « Rain » de Perch 2.0.
- **Niveau** : la moyenne du niveau entre 0,6 et 1,2 kHz, en décibels, par morceau d'au plus 15 secondes. Ces mesures sont reprises de `scripts/signal_pluie/pluie_mesures.py`, sans les refaire.

## Les scores

Toujours un modèle qui n'a pas appris la strate notée : jeu tenu à l'écart (`comparer.py`) ou campagne tenue à l'écart (`scripts/erreurs_detecteur/`). Tête logistique sur BirdNET 2.4 et sur Perch 2.0 ; pour les jeux publics s'y ajoutent BirdNET 3.0.1 et la sortie de Perch sans entraînement. Le score d'un son est sa meilleure fenêtre.

## La mesure

Dans chaque strate et pour chaque classe (avec ou sans la cible), on remplace le score et le nombre « pluie » par leur rang, puis on calcule leur corrélation (Spearman 1904). Un son long a plus de chances d'avoir une fenêtre très bien notée : l'effet du nombre de fenêtres, mis en rang, est retiré des deux avant la corrélation (corrélation partielle). Là où toutes les durées sont égales, cela ne change rien. Les corrélations des strates sont ensuite moyennées, chaque strate pesant autant. Une strate compte si elle a au moins 10 sons et 3 groupes dans la classe.

La corrélation va de −1 à +1. Repère de lecture (Cohen 1988) : 0,1 est un lien faible, 0,3 un lien moyen, 0,5 un lien fort.

Intervalle à 95 % : 5 000 tirages avec remise des groupes, dans chaque strate. Les rangs sont ceux de l'échantillon entier, ils ne sont pas refaits à chaque tirage (approximation, pour la vitesse).

## Les six tests

Un seul couple porte un test : le score de **BirdNET 2.4** contre le nombre **Rain**, qui vient d'un autre réseau. Perch contre Perch mêlerait l'effet de la pluie à la parenté des deux sorties d'un même réseau. Trois projets et deux classes font six tests, corrigés ensemble par la méthode de Holm (α = 0,05). Tout le reste décrit.

Un lien est dit « démontré » si sa p corrigée est sous 0,05. Sinon il est « non démontré », ce qui ne veut pas dire absent : l'intervalle dit ce qui reste possible.

## Ce qu'on regarde à côté, sans test

1. Les autres couples (modèle, nombre « pluie »), pour voir si le signe tient.
2. Le même calcul à l'intérieur de chaque point d'écoute : on retire à chaque rang la moyenne de son point. Un lien qui disparaît alors venait de différences entre lieux ou entre enregistreurs.
3. L'effet en clair, dans chaque strate : on coupe les sons en trois tiers selon le nombre « pluie ». Au seuil qui laisse 10 sons sans la cible sur 100 au-dessus, quelle part des sons sans la cible, et des sons avec la cible, dépasse le seuil dans le tiers haut et dans les deux autres ? Ce seuil est lu sur les données jugées : il sert à comparer les tiers, pas à annoncer une performance.
4. L'accord de rang entre les deux nombres « pluie ».

## Limites connues d'avance

- Un lien n'est pas une cause. Le nombre « pluie » change aussi avec le lieu, l'heure, l'enregistreur et le gain.
- **Avec la cible, le son cherché entre lui-même dans le nombre.** Un tir et un cri d'atèle ont de l'énergie entre 0,6 et 1,2 kHz : le niveau y monte avec la force du tir ou du cri. Pour Gunshot et Kwata, seul « Rain » est lisible à cible présente, et encore avec prudence. A. blanci chante au-dessus de 3 kHz : le problème ne se pose pas pour le niveau.
- Les jeux publics ne viennent pas de nos sites. Kwata n'a que deux jeux avec la cible.
- Les stations de 2023 d'A. blanci sont chacune un seul point : on y tire des jours, ce qui ne dit rien d'un autre lieu.

## Changements

Le 1er janvier 2027, après lecture des premiers résultats (donc à titre d'exploration, sans test) :

- Pour A. blanci, le même calcul à l'intérieur de chaque tranche de trois heures (colonne `dans_heure`), pour savoir si le lien vient seulement de l'heure.
- La p de chaque test « sans la cible » est refaite avec 20 autres graines : avec 5 000 tirages, une p corrigée proche de 0,05 peut changer de côté.

Le 1er janvier 2027 au soir, après une relecture critique des résultats (donc après les avoir vus). Ces ajouts ne peuvent que rendre les conclusions plus prudentes, sauf le détail par jeu, qui décrit :

- **Une seconde p, par simulation.** L'intervalle par tirages avec remise est un peu étroit, donc sa p un peu trop petite. Pour chacun des six tests, on invente 10 000 scores sans aucun lien avec la pluie, sur les vrais nombres « pluie », les vraies durées et les vrais groupes. Les sons d'un même groupe s'y ressemblent autant que chez le vrai score (corrélation intraclasse mesurée par analyse de variance). La p est la part de ces scores inventés dont le lien est au moins aussi fort que le lien observé. Elle est corrigée par Holm comme la première. « Démontré » demande maintenant les deux p corrigées sous 0,05 ; une seule des deux donne « à la limite ». Limite : l'effet de groupe inventé suit une loi normale.
- **Les 20 graines ne mesurent que le hasard des tirages.** Elles ne disent rien de l'étroitesse de l'intervalle.
- **Le tableau des tiers est donné jeu par jeu** : la moyenne peut cacher deux jeux de sens contraire.
- **L'heure et la saison.** Le lien est refait à l'intérieur de chaque tranche de trois heures, de chaque mois, et des deux à la fois. Pour le Belize, le moment se lit dans le nom de tous les clips (la base n'en date qu'une partie, avec les mêmes heures). Pour A. blanci, on ajoute les saisons du plan de tirage. La Savane, le Vietnam et Albufera n'ont pas d'heure exploitable.
- **Ce que « point d'écoute » veut dire.** C'est un lieu seulement pour A. blanci. Dans les jeux publics, c'est le groupe de sons que l'import a pu reconnaître : un jour au Belize (le jeu ne donne ni site ni enregistreur), une séance de tir ou un orage en Savane, un enregistrement d'origine au Vietnam, un auteur ou une bande d'archive pour Kwata. Le calcul « à l'intérieur du point d'écoute » retire donc, au Belize, les différences entre jours et non entre lieux.
- **La Savane en cinq groupes.** La base y garde 18 groupes pour deux séances de tir et trois dates d'orage. Le calcul testé est refait avec ces cinq groupes, pour vérifier que la conclusion tient.

Le 1er janvier 2027, tard le soir, après une seconde relecture critique (donc après avoir vu les résultats, sans test nouveau) :

- **La forme du lien.** La corrélation de rang ne voit qu'un sens général. Le lien est refait parmi les sons au nombre « pluie » bas, puis haut (coupure au milieu de chaque strate et de chaque classe, rangs refaits dans chaque moitié, mêmes minimums de 10 sons et 3 groupes), avec l'intervalle de la différence. Le rang moyen du score est donné par dixième du nombre dans les strates d'au moins 100 sons. Raison : au Belize, le score monte puis redescend, ce que le résultat prévu cachait.
- **Le contrôle par l'heure et la saison est donné pour tous les modèles**, et non pour BirdNET 2.4 seul : il ne dit pas la même chose pour chacun.
- **Kwata : dix extraits montés du Tierstimmenarchiv écartés**, parce qu'ils répètent des bandes déjà présentes (décision n° 301). Les deux tests de Kwata et la correction de Holm sont refaits avec 78 et 39 sons au lieu de 84 et 43 ; aucun verdict ne change.

Le 1er janvier 2027, dans la nuit, après une troisième relecture critique (sans test nouveau) :

- **Le calcul à l'intérieur de chaque groupe, prévu au point 2, est donné pour les trois jeux de tirs**, sur tout le classement et par moitié. Il n'était écrit que pour le Belize. Il montre que la hausse de la Savane dans la moitié haute oppose des fichiers d'orage entre eux. Le lien est aussi donné dans chaque groupe pris seul, pour les jeux qui en ont dix au plus (`par_groupe.csv`).
- **La forme du lien avec tir est lue sans la Savane**, qui n'a que deux séances de tir : elle ne remplit pas la condition de 3 groupes une fois ses groupes corrigés. Le test prévu garde les groupes de la base, et sa version sans la Savane est donnée à côté.

Avant tout résultat, constaté en chargeant les données : le jeu Albufera de Gunshot n'a qu'un point d'écoute, et Sauim et Observation.org de Kwata en ont un et deux. Ils ne remplissent pas la condition de 3 groupes et ne comptent pas.
- **Savane en cinq groupes partout, 2 janvier 2027, tous les résultats étant connus.** La Savane entre désormais dans tous les calculs avec ses deux séances de tir et ses trois dates d'orage, et non plus avec les 18 noms de la base. Elle n'a plus d'intervalle à elle seule, et ne compte plus pour les sons avec tir, puisqu'elle y a moins de 3 groupes. Les deux tests de Gunshot ont été refaits, simulation comprise (10 000 scores inventés) : mêmes verdicts. Les lignes de Kwata et d'A. blanci n'ont pas été recalculées et n'ont pas changé.
