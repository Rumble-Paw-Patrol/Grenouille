# Une tête qui part de ce que Perch sait déjà : protocole

Écrit le 1er janvier 2027, avant le moindre score de cette étude. Si une règle change ensuite, le changement se note à la fin de ce fichier, avec sa date et sa raison.

## La question

Perch 2.0 a une sortie toute faite pour le coup de feu, et une pour la pluie. Une tête est un petit modèle qu'on apprend, sur des sons étiquetés, à partir des 1 536 nombres que Perch donne pour chaque son (l'embedding). Hors du lieu d'apprentissage, la sortie toute faite fait mieux que notre tête pour les tirs. Pourquoi, et une tête qui part de cette sortie, au lieu de repartir de zéro, fait-elle mieux ? Et combien de sons d'un lieu nouveau faut-il écouter pour dépasser la sortie de Perch ?

## Ce qui était déjà connu

- Rapports du 11/12/2026 (`documentation/tirs-pluie-kwata/comparaison/`), précision moyenne (AP) par jeu, jeu tenu à l'écart. Tirs : 0,77 pour la sortie de Perch, 0,56 pour la logistique. Pluie : 0,85 contre 0,87 ; la sortie de Perch y vaut 0,98 (beambient), 0,75 (edansa), 0,34 (esc50), 1,00 et 1,00 (hardRain), et la logistique 1,00, 0,90, 0,31, 1,00 et 1,00. Kwata : 0,81 contre 0,68.
- Étude `scripts/signal_tirs/` du 1/1/2027 : 0,77 contre 0,58 une fois les tirs du Vietnam recoupés à 3 s ; la régularisation choisie tombe toujours au bord de la grille (C = 0,001).
- Contrôle fait avant ce protocole, sans regarder une étiquette (`tete_perch_donnees.py`) : sur 24 sons relus par projet, les prototypes extraits de Perch redonnent le logit rangé, à 0,00003 près. Le stock ne garde que la moyenne des 64 jetons, alors que Perch prend le maximum sur ces jetons. La classe appliquée à la moyenne ne suit donc le vrai logit qu'en partie : corrélation de rang de 0,51 à Albufera, 0,62 au Vietnam, 0,87 au Belize et en savane, 0,89 à 0,94 dans les jeux de pluie notés.

Les quatre jeux de tirs ont donc déjà servi à deux études : un gain y serait un peu optimiste.

## Les données

Mêmes fichiers, mêmes embeddings et même définition des jeux notés que `scripts/banc_projets/PROTOCOLE.md` : Gunshot, 11 452 fichiers dont 1 088 positifs, 4 jeux ; Rain, 7 799 fichiers dont 4 076 positifs, 5 jeux notés en 4 publications ; Kwata, 140 fichiers dont 43 positifs, 2 jeux notés. Ce sont des jeux publics étiquetés par leurs auteurs, chaque fichier d'un bout à l'autre ; rien ne vient de nos sites. Les 87 tirs du Vietnam sont remplacés par leur version recoupée à 3 s, sinon la durée trahit la classe. En savane, les points qui ont enregistré les mêmes tirs sont réunis en six séances (en réalité deux séances, trois armes dans chacune : voir les changements, à la fin).

L'apprentissage prend au plus 1 000 fenêtres par jeu et par classe (`plafonner` du banc). Chaque couple jeu × classe y pèse autant à l'intérieur de sa classe, et les deux classes pèsent autant. Le score d'un fichier est le plus haut de ses fenêtres.

## Les candidats : liste fermée

`z` est la sortie de Perch (Gunshot_and_gunfire ; Rain ; la plus haute des six *Ateles*), `x` l'embedding centré et réduit sur l'apprentissage, avec les mêmes poids.

| Nom | Ce que c'est | Réglage choisi dans l'apprentissage |
|---|---|---|
| `perch` | référence : `z` telle quelle | aucun |
| `logistique` | logistique sur `x`, pénalité vers zéro, grille élargie vers le bas | C de 10⁻⁷ à 1, par facteurs de 10 |
| `direction` | `a·g(x) + w·x + b`, pénalité sur `w` seul, où `g` est la classe de Perch appliquée à l'embedding moyen : c'est la logistique dont on pénalise l'écart à la direction de Perch | les mêmes C, et C = 0 (`w` nul) |
| `decalage` | `a·z + w·x + b`, pénalité sur `w` seul : le vrai logit sert de descripteur non pénalisé | les mêmes C, et C = 0 (Perch nu) |
| `melange` | `(1 − λ)·z + λ·logistique`, chacun divisé par son écart-type moyen à l'intérieur des jeux d'apprentissage | λ de 0 à 1 par pas de 0,1 |
| `recalage` | `a·z + b` | aucun |

`a` est contraint à être positif ou nul : un logit plus haut ne peut pas compter contre la cible. Il garde une pénalité très faible (écart-type a priori de 10 sur `z` réduit), sans quoi il part à l'infini quand `z` sépare parfaitement les classes.

`recalage` ne change pas l'ordre des fichiers, donc pas l'AP. Il est jugé à part, sans test, sur ce qu'il doit améliorer : la perte logistique (classes de même poids ; 0,69 = aucune information) et la part de fausses alertes obtenue dans le jeu tenu à l'écart au seuil qui en laissait 10 % dans l'apprentissage.

## La validation

Une publication entière est tenue à l'écart à la fois. Les réglages se choisissent à l'intérieur de l'apprentissage, en y écartant à nouveau une publication à la fois : on retient celui qui a la meilleure AP moyenne sur ces publications ; à égalité, le plus petit, donc le plus proche de Perch. λ se choisit après C, sur les mêmes scores internes. Kwata n'a que deux publications notées : les réglages y sont choisis en cinq paquets de points d'écoute, et ses résultats sont seulement décrits.

## La mesure, le test et la décision

Mesure : AP par fichier dans chaque jeu noté, moyennée entre les jeux d'une publication, puis entre publications. Intervalle à 95 % : 10 000 tirages avec remise des points d'écoute dans chaque jeu (fonction `tirer` du banc), les mêmes pour tous les candidats. Les fichiers sont tirés un à un là où il y a moins de cinq points : Albufera, négatifs du Vietnam et de hardRain ; l'intervalle y est trop étroit.

Huit comparaisons à `perch` (quatre candidats, deux projets), corrigées ensemble par la méthode de Holm à 5 %. Un candidat est **proposé pour un projet** s'il y gagne en AP après correction et n'y perd plus de 0,02 dans aucun jeu. Si plusieurs passent, on prend celui dont l'AP est la plus haute ; à moins de 0,01 près, `decalage`, le plus simple à expliquer. Si aucun ne passe, Perch nu reste la référence, et on écrit « pas de gain démontré », pas « pas de gain ».

Avec quatre publications, un gain dans les quatre arrive une fois sur huit par hasard : le résultat vaut pour ces jeux, pas pour un cinquième.

## Pourquoi la logistique perd : quatre contrôles, décrits et non testés

1. **Le réglage.** On part de la logistique du kit (grille de 0,001 à 10, réglage choisi par points d'écoute, toutes les fenêtres, classes équilibrées) et on change une chose à la fois : la grille, puis le choix par publication, puis les poids égaux par jeu.
2. **La moyenne des jetons.** AP de `g(x)` à côté de celle de `z` : même classe de Perch, mais lue sur l'embedding moyen. L'écart est ce que la moyenne fait perdre sans rien apprendre.
3. **L'information est-elle dans l'embedding ?** Logistique apprise et jugée dans le même jeu, par cinq paquets de points (de fichiers à Albufera), C = 0,001. Optimiste par construction.
4. **Les jeux sont-ils d'accord ?** Cosinus entre les directions apprises dans chaque jeu seul, et avec celle de Perch.

## La courbe d'apprentissage

Pour chaque jeu noté de Gunshot et de Rain, et 20 répétitions, les points d'écoute sont partagés au hasard : deux tiers à écouter, un tiers pour juger, le même quel que soit le nombre de sons écoutés. Un point n'est jamais des deux côtés (sauf en savane : voir les changements, à la fin) ; un fichier à écouter qui est un quasi-double d'un fichier jugé est retiré (règle appliquée en partie seulement : voir les changements, à la fin). Là où il y a moins de cinq points, on partage les fichiers, et on le dit. On écoute les points dans un ordre tiré au hasard jusqu'à avoir `n` positifs (5, 10, 20 ou 50), et quatre négatifs par positif, pris un par point à tour de rôle. C'est un effort d'écoute de 25 à 250 sons, en supposant qu'on sache trouver les positifs, par exemple avec les files classées par Perch ; l'étude ne mesure pas ce biais-là.

| Nom | Apprend sur | Part de |
|---|---|---|
| `local_zero` | les seuls sons locaux | zéro (logistique) |
| `local_perch` | les seuls sons locaux | Perch (`decalage`) |
| `tout_zero` | les autres publications et les sons locaux | zéro |
| `tout_perch` | les autres publications et les sons locaux | Perch |

Pour les deux têtes locales, l'embedding est centré et réduit sur tous les sons du lieu qui ne sont pas jugés, sans leurs étiquettes, et C est celui qui marche le mieux, au même `n`, dans les autres publications. Pour les deux autres, C est celui de la validation principale du même tour (pour `tout_perch`, le meilleur C non nul, sinon les sons locaux ne serviraient à rien), et le jeu local pèse autant qu'un autre jeu.

On dit qu'une tête **dépasse Perch à partir de `n` positifs** si son gain moyen est significatif à `n` et à toutes les tailles suivantes. Le gain est celui de l'AP sur les fichiers jugés, moyenné comme plus haut, entre les jeux où `n` positifs sont disponibles dans les 20 répétitions ; les jeux absents sont nommés. L'intervalle réunit, pour chaque répétition, 250 tirages avec remise des points jugés : il compte à la fois le hasard des sons écoutés et celui des sons jugés. Seize comparaisons par projet (quatre têtes, quatre tailles), corrigées par Holm.

## Ce que l'étude ne dira pas

Rien sur la Guyane : il faudra des sons écoutés de nos sites. Perch a appris sur Freesound, d'où vient esc50, et sur les sources des deux jeux de Kwata : ses scores y sont optimistes. Les jeux de hardRain sont déjà à 1,00 : ils ne départagent rien et diluent les écarts de la pluie.

## Changements après l'écriture

- 1er janvier 2027, après les premiers scores de Gunshot et de Kwata, avant ceux de Rain : le contrôle 1 (le réglage, pas à pas) n'est pas fait pour la pluie. Il apprend sur toutes les fenêtres, 20 000 environ, et aurait pris plus d'une demi-heure. Il ne sert qu'à expliquer la défaite de la logistique, qui ne concerne que les tirs. Ni les candidats, ni les tests, ni la décision ne changent.
- 1er janvier 2027, après tous les résultats : ajout d'un contrôle descriptif, sans test, qui compare chaque positif aux seuls négatifs du même point (`tete_perch_courbe.py --apres-coup`). Raison : une tête locale peut apprendre ce qui distingue les enregistrements à positifs des autres, et non la cible. Il ne change aucune décision.
- 1er janvier 2027, après relecture : **écart au protocole.** La liste des quasi-doubles ne contient que des paires de points différents. Dans les jeux partagés fichier par fichier (Albufera, négatifs du Vietnam et de hardRain), deux fichiers presque identiques du même point pouvaient donc tomber des deux côtés : 11 fichiers à écouter sur 151 en moyenne à Albufera, 34 sur 462 au Vietnam, 6 sur 1 271 au Brésil, aucun à Java. La courbe n'a pas été refaite, parce que l'effet mesuré est nul : sans ces fichiers, l'AP de la tête locale qui part de Perch change de 0,007 au plus à Albufera et de 0,002 au plus ailleurs (`tete_perch_courbe.py --doubles <Projet>`, 20 répétitions, au C publié). Les trois autres têtes n'ont pas été vérifiées.
- 1er janvier 2027, après relecture : deux contrôles descriptifs, sans correction pour leur nombre. Le gain de la courbe est recalculé en laissant de côté une publication à la fois, pour voir s'il tient à une seule. Le contrôle 1 reçoit la case qui lui manquait : C choisi par publication, mais dans la grille du kit. Les tests et la règle de décision ne changent pas ; la recommandation du rapport, elle, devient plus prudente.
- 1er janvier 2027, après une seconde relecture : **écart au protocole.** La savane n'a que cinq points, deux séances de tir (10 et 50 m ; 150 et 350 m) et trois dates d'orage. L'étude en compte douze : six groupes de tirs (une arme dans une séance) et six enregistrements d'orage. Dans la courbe, des tirs de la séance jugée restent donc toujours parmi les sons écoutés, et presque toujours des orages d'une date jugée. Sans sons locaux, le jeu entier est tenu à l'écart : les scores ne sont pas touchés, mais l'intervalle de la savane est trop étroit. La courbe n'a pas été refaite : avec deux séances de tir, un partage deux tiers, un tiers n'a plus de sens. Un contrôle descriptif, sans test, juge à la place une séance et une date entières, avec les deux têtes locales au C publié (`tete_perch_courbe.py --savane`). Le gain y baisse ; la recommandation à 50 tirs, qui porte sur la tête partant de Perch, ne change pas.
- **2 janvier 2027, après les résultats, correction d'une erreur.** La savane n'a que deux séances de tir et trois dates d'orage (`scripts/signal_tirs/PROTOCOLE.md`, même date) ; l'étude en faisait douze points. Ces cinq points servent maintenant partout : tirages avec remise, partage de la courbe, paquets du contrôle 1 et du contrôle « dans le jeu ». Trois règles en découlent, pour ce jeu seulement. (a) Ses points sont tirés entiers, même s'ils sont moins de cinq : la fonction du banc tirerait les fichiers un à un, ce qui serait pire. (b) Dans la courbe, une séance et une date entières sont jugées, les autres écoutées, et les six combinaisons passent à tour de rôle (répétition r : séance r modulo 2, date r modulo 3). (c) Aucun intervalle n'est donné pour la savane seule. Le choix des 1 000 fenêtres apprises par jeu et par classe garde les anciens points : il ne sert qu'à varier les sons, et la savane n'y est jamais des deux côtés. Les scores sans son local sont donc inchangés. La courbe de la savane est refaite, et avec elle le choix de C des autres jeux de tirs. Le contrôle `--savane` du 1er janvier est retiré : la courbe fait maintenant ce qu'il faisait. Deux verdicts tombent : le gain à 20 tirs en partant de Perch, et celui à 50 tirs en partant de zéro. Un gain à 50 tirs en partant de Perch reste démontré, mais plus sans le Belize. Les notes précédentes sur la savane, dans ce fichier, décrivent l'état d'avant.
