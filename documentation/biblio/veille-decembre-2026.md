# Veille de fin 2026 : cinq idées à essayer

Écrit le 25/12/2026 pour la reprise du 04/01/2027. Recherche en ligne sur quatre sujets : les nouveaux encodeurs, l'apprentissage avec très peu de positifs, le choix des extraits à écouter, et le passage des scores à une présence ou une activité. Cette veille n'a lancé aucun essai sur nos données. Mais une étude du même jour (`documentation/strategie-d-ecoute.md`) a déjà rejoué sur elles l'essentiel de l'idée 4, avec un résultat défavorable : le classement en tient compte.

## L'essentiel

- **Rien ne justifie de changer d'encodeur.** Aucun modèle libre de 2026 n'a été trouvé qui batte Perch 2.0 sur des anoures. Les poids de MetaPerch restent introuvables au 25/12.
- **Garder l'encodeur gelé est confirmé.** Dans des conditions d'enregistrement jamais vues, régler tout le réseau fait moins bien qu'une simple tête linéaire (Gong et al. 2026, un seul corpus de moustiques).
- **Pour choisir quoi écouter, ne pas passer à la diversité des sons.** Un concours de 2026 la met devant l'hésitation du modèle, qui y vaut à peine mieux que le hasard. Rejoué sur nos écoutes, ce classement ne tient pas : après 120 écoutes, la diversité ne trouve pas plus de chants que le hasard en 2026, et deux fois moins que notre file `active`. La file à préparer est celle de `documentation/strategie-d-ecoute.md`.
- **Pour dire « l'espèce est présente », écouter un peu reste le plus sûr.** Dans l'étude la plus utile ici, dix écoutes bien choisies par point d'écoute suffisent, sur des sons qu'un détecteur embarqué avait déjà triés. Un modèle qui lit seulement les jours au-dessus d'un seuil, sans écoute, y tombe aussi juste, mais avec un bon détecteur et un seuil déjà vérifié à l'oreille. Les trois autres modèles essayés sans écoute se trompent.

**Limite générale.** Aucune étude trouvée ne réunit nos trois difficultés : un anoure tropical, moins de 100 positifs, un lieu jamais vu. Chaque idée est donc un essai, pas une recette.

## Les cinq idées, dans l'ordre proposé

| | Idée | Intérêt | Coût pour essayer |
|---|---|---|---|
| 1 | Dire la présence par point d'écoute, avec une incertitude | fort pour l'ONF, mais hors du périmètre actuel du stage | simulation, sans écoute |
| 2 | Vérifier que le détecteur est aussi juste à chaque saison | fort pour la phénologie | premier regard sans écoute, puis environ 200 extraits |
| 3 | Tirer les écoutes de contrôle en proportion du score | faible à moyen | simulation, sans écoute |
| 4 | Choisir les extraits par diversité, puis par hésitation | faible : les deux moitiés, essayées seules chez nous, font moins bien que notre file actuelle | une file à ajouter à un script existant, puis du calcul, sans écoute |
| 5 | Une pénalité qui rapproche les points d'écoute pendant l'apprentissage | faible : une méthode voisine a déjà échoué chez nous | une tête à écrire, puis du calcul |

Les idées 4 et 5 ont toutes deux un indice contre elles dans nos propres essais. La 4 passe devant parce qu'elle coûte beaucoup moins cher.

### 1. Dire la présence par point d'écoute, avec une incertitude

- **Un choix à rouvrir d'abord.** Le projet a déjà classé les modèles d'occupation hors du périmètre du stage : ils sont prévus pour l'article de phénologie, si le cœur du stage est fini en avance. Je place l'idée en tête pour son utilité, pas parce que ce choix a changé. C'est à Léonard de décider. Si le choix est gardé, commencer par l'idée 2.
- **L'idée.** Chaque jour, on écoute à chaque point d'écoute l'extrait au meilleur score. Un modèle d'occupation lit ensuite les réponses. Ce modèle sépare deux choses : l'espèce est-elle là, et l'entend-on quand elle est là ? Il rend une part de points d'écoute occupés, avec un intervalle.
- **La source.** Katsis et al. 2025, *Scientific Reports* 15 : 14700. Sur 58 points et dix clips de 4 secondes par point (un par jour écouté), la méthode donne 0,57 [0,39 ; 0,73], pour une référence de 0,55. Un extrait au hasard par jour donne 0,26.
- **Et sans aucune écoute ?** Le même article essaie quatre modèles sans y mettre d'écoute. Le plus simple, dit de Royle et Link, tombe juste : 0,56 [0,42 ; 0,69]. Il note seulement les jours où un score dépasse le seuil (0,77) et admet une part de fausses détections. Les trois autres se trompent : 0,30 avec le nombre de détections au-dessus du seuil, 0,72 et 0,91 avec les scores continus.
- **Les réserves sur ce modèle sans écoute.** Il surestime nettement quand le seuil descend sous 0,25. Il a besoin de valeurs de départ choisies, qui supposent que le détecteur entend l'espèce plus souvent qu'il ne se trompe. Le seuil de 0,77 avait été vérifié à l'oreille : rappel 0,85, précision 0,92. Sur un détecteur moins bon, rien ne dit qu'il marche.
- **Ce qu'elle ne démontre pas.** L'espèce est un singe hurleur, qui s'entend de loin, et le classifieur était bon. Une grenouille discrète demandera sans doute plus d'écoutes.
- **Des sons déjà triés.** Les enregistreurs ne suivaient pas un programme horaire : un détecteur de coups de feu, embarqué, déclenchait chaque clip de 4 secondes. Les cris du singe le déclenchaient souvent. Les clips étaient donc triés avant même le classifieur. Aucun des chiffres ci-dessus, avec ou sans écoute, ne se transpose tel quel à des enregistrements programmés comme les nôtres.
- **Le coût en vrai.** Pour 30 points d'écoute pendant 7 jours : 210 extraits de 30 secondes, soit 1 h 45 de son.
- **Comment la tester ici.** D'abord en simulation : fabriquer des campagnes d'une semaine où la vérité est connue, avec des chants groupés par point d'écoute et des enregistrements programmés, sans tri préalable. Critère à écrire avant : l'intervalle à 95 % contient la vérité dans au moins 95 % des campagnes, et il est plus étroit qu'avec le même nombre d'extraits au hasard. Ajouter le modèle de Royle et Link comme témoin sans écoute, avec plusieurs seuils et un détecteur plus ou moins bon : s'il fait aussi bien, les écoutes ne servent qu'à vérifier le seuil. Si cela tient, l'appliquer à la prochaine campagne, hors du jeu de test.
- **La suite possible.** ACORN (Haucke et al. 2026) choisit l'écoute qui apprend le plus sur les présences : 60 écoutes au plus en médiane, contre 175 avec les meilleurs scores (des enregistrements de 10 minutes, donc 10 heures de son contre 29). Mais les espèces les plus rares ont été écartées de l'essai. À regarder seulement si l'étape simple coûte trop cher.

### 2. Vérifier que le détecteur est aussi juste à chaque saison

- **L'idée.** Une courbe d'activité peut monter parce que l'espèce chante plus, ou parce que le détecteur se trompe plus à cette saison. On vérifie donc la justesse des détections saison par saison avant de lire la courbe.
- **Les sources.** Clapp et al. 2026, *Ecology and Evolution* 16 : e73020 : 200 extraits vérifiés par espèce ; pour 8 oiseaux sur 29, la justesse changeait avec le jour de l'année. Navine et al. 2024 : estimer directement la part de fenêtres avec le chant, en écoutant 50 fenêtres dans chacune de quatre classes de score.
- **Ce qu'elles ne démontrent pas.** Clapp et al. ne mesurent pas les chants manqués ; un pic peut donc rester caché. Navine et al. reportent la mesure d'un site à l'autre de deux façons, qui ont chacune un défaut : l'une annonce l'espèce dans des sites vides, l'autre donne souvent trop dans les sites occupés. La moyenne géométrique des deux marche étonnamment bien, disent-ils, y compris dans la plupart des sites vides. Elle échoue dans deux sites vides pour une espèce sur trois, la plus rare, qui est justement le cas le plus proche du nôtre.
- **Comment la tester ici.** Premier regard sans écoute : sur les enregistrements de 2023 déjà écoutés, hors jeu de test, comparer deux modèles de la justesse, l'un avec le score seul, l'autre avec le score et la saison. Peu de points d'écoute portent les positifs de 2023 : un effet absent ne prouvera rien. Ensuite, environ 200 extraits de 30 secondes tirés par saison et par classe de score, soit 1 h 40 de son, et la courbe de `kit blanci activity` donnée brute puis corrigée.
- **Limite.** Trois des six stations de 2023, une par site, sont gardées pour le test (« niveau3 » dans la partition) : aucune des trois ne doit servir. Il en reste trois, une par site, pour cette vérification.

### 3. Tirer les écoutes de contrôle en proportion du score

- **L'idée.** Au lieu de trois tranches de score, tirer chaque enregistrement avec une chance proportionnelle à son score, plus un minimum pour que rien ne soit exclu. On corrige ensuite par ces chances. Un seul tirage servirait pour tous les mois.
- **La source.** DISCount (Perez et al. 2024, AAAI) : 9 à 12 fois moins d'étiquettes à erreur égale, pour compter des oiseaux sur des images radar et des bâtiments abîmés.
- **Ce qu'elle ne démontre pas.** Leurs intervalles à 95 % ne contiennent la vérité que dans 80 % des cas environ. De notre côté, un essai de décembre a montré qu'écouter surtout les notes hautes élargit la borne des chants manqués (`documentation/seuil-de-decision.md`).
- **Comment la tester ici.** Ajouter ce tirage à `tests/evaluation/simulation_elusion.py`, pour estimer un nombre de positifs par mois et non les oublis. Le garder seulement si l'intervalle contient la vérité dans 95 % des cas et s'il est plus étroit qu'avec les tranches. Je m'attends à un gain petit ou nul.

### 4. Choisir les extraits par diversité, puis par hésitation

- **L'idée.** Prendre d'abord des extraits qui ne ressemblent à rien de déjà écouté, et éviter les doublons dans un même lot. Ajouter les extraits où le modèle hésite plus tard, quand il est meilleur.
- **La source.** Concours BioDCASE 2026 (McEwen et al. 2026), avec les embeddings de Perch 2.0 et 500 étiquettes au plus. Note moyenne sur quatre jeux : hasard 0,401 ; hésitation seule 0,408 ; diversité seule 0,464 ; meilleur mélange 0,507.
- **Ce qu'elle ne démontre pas.** Aucun lieu n'était nouveau, et il y avait de 7 à 41 classes, pas une seule espèce rare. La note juge le classifieur, pas le nombre de chants trouvés.
- **Ce que nos données disent déjà.** L'étude `documentation/strategie-d-ecoute.md` rejoue l'écoute des lots 1 et 2 (420 extraits, dont 69 positifs), avec 18 départs différents. Le tableau donne le nombre moyen de positifs trouvés après 120 écoutes, départ compris, avec BirdNET 2.4 puis avec Perch 2.0.

| Façon de choisir | 2026 seul (26 positifs) | 2026, positifs raréfiés | Lots 1 et 2 (69 positifs) |
|---|---|---|---|
| au hasard | 11 / 11 | 8 / 8 | 21 / 21 |
| diversité seule | 11 / 11 | 7 / 8 | 25 / 23 |
| hésitation seule | 17 / 16 | 12 / 13 | 21 / 23 |
| notre file `active` (60 % hésitation, 20 % meilleurs scores, 20 % hasard) | 21 / 22 | 13 / 15 | 31 / 34 |
| meilleurs scores | 22 / 24 | 14 / 15 | 50 / 53 |

- **Comment lire ces effectifs.** Positifs : dernière version de chaque écoute, intervalle encore valable, A. blanci sûr. Après 160 écoutes, la diversité reste loin derrière la file `active` dans les trois colonnes.
- **Le détecteur n'y gagne pas non plus.** Sur une campagne tenue à l'écart (quatre campagnes, 11 départs, 120 écoutes), l'AP moyenne de la diversité est de 0,73 / 0,83, contre 0,74 / 0,83 au hasard et 0,75 / 0,84 avec la file `active`. Ces écarts sont petits et changent d'une campagne à l'autre : ils ne classent pas les règles, mais rien n'y soutient la diversité.
- **L'ordre proposé ne semble pas meilleur.** L'idée garde l'hésitation pour plus tard. Or, avec 200 extraits déjà écoutés et 80 de plus, l'hésitation seule fait moins bien que le hasard (41 / 43 positifs contre 45 ou 46), et la diversité un peu mieux (50 / 47), mais toujours moins que la file `active` (53 / 55).
- **Ce qui reste à essayer.** Seule la file « diversité, puis hésitation » n'a pas été jouée. Les résultats ci-dessus portent sur ses deux moitiés prises seules : ils la rendent peu prometteuse, sans la réfuter.
- **Comment la tester ici.** Ajouter cette file à `scripts/strategie_ecoute/strategies.py` (diversité jusqu'à 120 extraits écoutés, hésitation ensuite) et relancer les deux parties de `simuler.py`, avec les mêmes départs. Critère à écrire avant : garder l'idée seulement si, après 160 écoutes et avec les deux encodeurs, elle trouve au moins autant de positifs que la file `active` et donne une meilleure AP moyenne sur la campagne tenue à l'écart. Sinon, l'abandonner. Un essai sur AnuraSet n'est pas utile avant ce résultat : cinq espèces seulement sur 42 y sont sur au moins deux sites, et aucune n'est rare.
- **Limite.** Le vivier est petit et peu de lieux portent les positifs. Rejouer les mêmes 420 extraits ne dit pas ce qui se passerait dans une autre forêt.
- **Une règle du projet confirmée, et une extension à discuter.** Les extraits choisis par le modèle n'entrent jamais dans l'évaluation : c'est déjà notre règle, et une revue de 164 études la confirme (McEwen, Zhang et Stowell 2026). Cette revue va plus loin : ces extraits ne devraient pas non plus servir à régler un seuil. C'est ce second point qui reste à décider. Il demande de garder deux budgets d'écoute séparés.

### 5. Une pénalité qui rapproche les points d'écoute pendant l'apprentissage

- **L'idée.** Ajouter à la tête une pénalité, dite MMD, quand elle voit les points d'écoute comme des mondes différents. Elle est poussée à lire ce que les lieux ont en commun.
- **La source.** Gong et al. 2026, sur Perch 2.0 gelé. Exactitude moyenne dans des conditions jamais vues : 0,241 avec une tête linéaire, 0,232 avec une petite tête, 0,296 avec cette petite tête et la pénalité.
- **Ce qu'elle ne démontre pas.** Un seul corpus, de moustiques, et un niveau qui reste faible. Les auteurs ont retiré de leur deuxième version une « loi » plus générale sur cette pénalité.
- **Un indice contre, déjà chez nous.** DANN vise le même but par une autre voie : empêcher la tête de reconnaître le lieu. Il a été essayé en septembre avec Perch 2.0 sur AnuraSet, un site tenu à l'écart à la fois (`anuraset/benchmarks/2026-09-28_anuraset_perch_v2/`). Il ne bat la tête logistique sur aucune des cinq espèces : l'écart d'AP par enregistrement va de −0,005 à −0,050, et la perte est nette pour une espèce (−0,041) après correction de Holm. Ce sont des anoures et le même encodeur, donc un cas plus proche du nôtre que les moustiques. La MMD n'a pas été essayée elle-même, mais je baisse l'intérêt de l'idée et je la mets en dernier, car elle est aussi la plus longue à coder. Limite : 2 ou 3 sites par espèce, et des espèces fréquentes.
- **Le risque chez nous.** 69 extraits positifs sur 21 points d'écoute, c'est peu pour comparer des lieux (dernière version de chaque écoute, intervalle encore valable, A. blanci sûr, extraits douteux retirés). La pénalité pourrait aussi effacer l'espèce, si elle ne chante que dans certains lieux. Il faut donc comparer les positifs entre eux et les négatifs entre eux.
- **Comment la tester ici.** Attendre les résultats du banc en cours, puis ajouter cette tête aux mêmes épreuves, une forêt écartée à la fois, en la déclarant essai ajouté après coup. Trois témoins : la même tête sans pénalité, la tête logistique, et DANN, qui est déjà dans le kit. AnuraSet peut servir de premier filtre : si la MMD n'y bat pas la logistique, s'arrêter là.
- **Le poids égal par lieu : déjà vu.** Le même article trouve qu'un poids égal pour chaque condition fait perdre 0,071 avec Perch 2.0. Notre essai sur AnuraSet (`logistic+R13`, même poids pour chaque site) va dans le même sens : l'AP par enregistrement perd 0,123 et 0,080 sur deux espèces, nettement après correction de Holm, et ne bouge presque pas sur les trois autres (de 0 à +0,006). Le banc en cours refait cet essai sur nos données ; il est donc attendu perdant ou neutre.

## Encodeurs de 2026 : ce qui est utilisable

| Encodeur | f_e | Taille | Poids | Licence | Pour nous |
|---|---|---|---|---|---|
| BirdNET+ V3.0.1 (19/11/2026) | 32 kHz | 345 Mo, ou 72 Mo en version élagué | oui | Apache-2.0, avec règles d'usage | déjà dans le banc ; règles d'usage lues, rien ne bloque |
| MetaPerch (juillet 2026) | non relue | ≈ 12 M de paramètres | introuvables | inconnue | à revérifier dans quelques mois |
| BioME (février 2026) | 16 kHz | 6, 26 ou 76 M de paramètres | oui | non commerciale (fiche du 26 M lue) | un BEATs plus petit, pas meilleur : non |
| MAST (septembre 2026) | 16 kHz | ViT-B, taille non donnée | non dit | non dite | dit « un animal », pas l'espèce : non |
| PULSE (juin 2026) | non donnée | non donnée | non dit | non dite | orthoptères d'Europe : non |

Miron et al. 2026 montrent aussi que lire toutes les couches d'un encodeur gelé améliore le résultat, surtout pour les transformers. Perch et BirdNET n'y sont pas, car leurs couches internes ne sont pas accessibles. Cela ne change donc rien pour nos trois encodeurs.

## Ce que je déconseille

- **Régler tout l'encodeur** avec nos effectifs : moins bon que la tête linéaire hors domaine chez Gong et al., et chez Kumar et al. 2022 sur des images.
- **Un modèle d'occupation sur les scores continus, sans écoute** : 0,72 et 0,91 pour une référence de 0,55 chez Katsis et al. Le modèle sur le nombre de détections se trompe aussi (0,30). Cela ne vaut pas pour le modèle à seuil de Royle et Link (idée 1), à garder comme témoin.
- **Lire un score comme une probabilité dans une forêt nouvelle** : la calibration change d'un lieu à l'autre (Schwinger et al. 2026). Quelques écoutes sur place valent mieux qu'une calibration venue d'ailleurs.

## Méthode et limites

- **Méthode.** Une trentaine de recherches le 25/12/2026, après lecture de `biblio.md` et de `encodeurs-bacpipe.md`, pour ne garder que ce qui manquait.
- **Ce qui a été lu.** Quatre textes directement (Gong ; les deux McEwen ; Haucke), en grande partie mais pas en entier. Des passages vérifiés pour Clapp, Navine et Perez. Pour Katsis, les méthodes et les résultats sur la présence ont été relus dans le texte intégral. Miron et Schwinger ont été lus par un outil de synthèse, qui peut mal recopier un chiffre ; pour Schwinger, les passages sur les espèces rares et sur la calibration ont ensuite été relus dans l'article. Pour Kumar, seul le résumé a été lu.
- **Relecture par des pairs.** Katsis, Clapp, Navine, Perez et Kumar sont publiés. Gong, les deux McEwen, Haucke, Miron et Schwinger sont des prépublications.
- **À lire encore.** « AnuraPAM » (*Salamandra* 62, 2026) compare BirdNET et Perch sur des anoures d'Europe ; le site de la revue a refusé l'accès.
- **Chiffres du projet.** Ceux de l'idée 4 ont été relus dans `scripts/strategie_ecoute/resultats/` (`recolte.csv` et `ecart.csv`). La simulation n'a pas été relancée pour cette veille.
- **Détails.** Notes et chiffres : `documentation/biblio/notes/veille-decembre-2026/notes.md`. Les références sont dans `documentation/biblio/biblio.md`.
