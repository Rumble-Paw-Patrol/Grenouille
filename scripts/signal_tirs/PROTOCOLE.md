# Un détecteur de coups de feu sans réseau de neurones : que vaut-il, et aide-t-il ? Protocole

Écrit le 1er janvier 2027, avant le calcul du moindre descripteur et du moindre score de cette étude. Si une règle change ensuite, le changement se note à la fin de ce fichier, avec sa date et sa raison.

## Ce qui était déjà connu

Le rapport `documentation/tirs-pluie-kwata/comparaison/Gunshot.md` (11/12/2026) a été lu avant d'écrire ce protocole. Il donne, en moyenne des quatre jeux, une précision moyenne (AP) de 0,77 pour la sortie « coup de feu » de Perch 2.0 sans entraînement, et de 0,56 pour une régression logistique sur ses embeddings quand le jeu noté est tenu à l'écart. On savait aussi que, dans le jeu du Vietnam, la durée du fichier suffit à séparer les classes (tirs de 3,4 à 6,8 s, bruits de 3,0 s). Aucune mesure de traitement du signal n'avait été faite sur les tirs.

## Les données et le découpage

Les 11 452 fichiers de la comparaison du 11/12, dont 1 088 avec un tir, sur 552 points, en quatre jeux publics : Albufera, Belize, savane, Vietnam. Les 35 autres fichiers des 11 487 rangés sont des bruits muets du Vietnam, écartés au contrôle audio. Chaque fichier a une seule écoute et un seul intervalle, encore valable. Ces jeux ne viennent pas de nos sites.

Un jeu est tenu à l'écart à la fois : tout ce qui s'apprend (poids, modèles de référence, réglages) vient des trois autres. Une validation croisée à l'intérieur d'un jeu serait optimiste.

Les tirs du Vietnam sont recoupés à 3,00 s avant toute mesure, avec la règle déjà écrite dans `preparer_jeux.py` (le moment le plus fort reste dans la fenêtre, à une place tirée au hasard). Dans chaque jeu, tous les fichiers ont alors la même durée. Perch est recalculé sur les 87 tirs recoupés. Les deux versions de BirdNET ne le sont pas : elles servent de repère, sans test.

## La mesure

L'AP par fichier, dans chaque jeu, puis la moyenne des quatre jeux à poids égal. Le niveau du hasard est la part de tirs du jeu. L'intervalle à 95 % vient de 2 000 tirages avec remise des points, faits à l'intérieur de chaque jeu, séparément parmi les points qui ont au moins un tir et parmi les autres (sinon un tirage du Vietnam pourrait n'avoir aucun bruit). Albufera n'a qu'un point : ses fichiers sont tirés, et son intervalle est donc trop étroit. L'écart entre deux méthodes se calcule sur les mêmes tirages. Quatre jeux ne suffisent pas pour dire ce qui se passerait sur un cinquième : l'intervalle vaut pour ces quatre jeux.

## Les descripteurs, tous fixés d'avance

Le son est ramené à 8 kHz (la fréquence du Belize, la plus basse des quatre) et filtré entre 50 et 2 000 Hz, la bande des détecteurs forestiers publiés (Prince et al. 2019, Katsis et al. 2022, Dobbins et al. 2020). L'énergie se lit par blocs de 5 ms. Aucun niveau ne descend sous le bruit de quantification d'un fichier 16 bits (−101 dB), pour qu'un silence numérique ne crée pas de rapport géant. Une valeur haute veut dire « tir ». Aucun réglage n'est cherché.

| Nom | Ce qu'il mesure | D'où il vient |
|---|---|---|
| `energie` | niveau des 20 ms les plus fortes, en dB par rapport au maximum du fichier numérique | énergie 0-2 kHz ; dépend du gain de l'enregistreur |
| `rapport_fond` | le même niveau, moins le niveau médian du fichier | rapport au fond |
| `attaque` | plus forte montée en 10 ms | un tir monte en moins de 3 ms (Maher 2007) |
| `double_fenetre` | plus grand rapport entre 20 ms et les 500 ms qui précèdent | détecteur à deux fenêtres de la sismologie (Allen 1978) |
| `decroissance` | niveau perdu entre le pic et 200 à 300 ms plus tard | phases impulsion, décroissance, queue de Prince et al. 2019 |
| `queue` | niveau de 50 à 200 ms après le pic, au-dessus du fond | la queue réverbérée, qu'une goutte n'a pas |
| `grave` | énergie de 50 à 2 000 Hz contre 2 000 à 3 500 Hz, pendant les 100 ms du pic | Dobbins et al. 2020 |
| `filtre_adapte` | ressemblance du spectrogramme avec trois tirs de chaque jeu d'apprentissage, tirés au hasard | corrélation de spectres avec neuf tirs modèles (Branch et al. 2022) |

Pour `filtre_adapte`, la valeur est la moyenne, sur les jeux d'apprentissage, de la meilleure corrélation avec les trois templates du jeu. Un fichier d'apprentissage n'est jamais comparé aux templates de son propre jeu.

`signal_appris` est une régression logistique (C = 1, descripteurs centrés et réduits) sur les sept descripteurs autres que `energie`. `energie` en est exclue d'avance, parce qu'elle dépend du réglage de l'enregistreur. Chaque jeu et chaque classe y pèsent autant, pour que le Belize ne décide pas seul.

## Question 1 : le signal seul

AP des neuf variantes, à côté du hasard, de la sortie de Perch et de la logistique sur embeddings. Ce tableau décrit : la meilleure des neuf doit une part de son rang à la chance.

## Question 2 : aide-t-il un détecteur qui a un réseau ?

La tête est la régression logistique du kit sur les embeddings de Perch 2.0 (C choisi dans l'apprentissage par validation groupée par point). Ses scores qui servent à apprendre la fusion viennent, pour chaque jeu d'apprentissage, d'une tête apprise sur les deux autres. Trois comparaisons, corrigées ensemble par la méthode de Holm (α = 0,05) :

1. `fusion_tout` contre la tête : logistique sur le score de la tête et les sept descripteurs ;
2. `fusion_rangs` contre la tête : moyenne des rangs de la tête et de `signal_appris` dans le jeu noté ;
3. `logit_signal` contre la sortie de Perch : moyenne des rangs de cette sortie et de `signal_appris`.

Décision : le traitement du signal est proposé pour la chaîne de Gunshot seulement si une de ces fusions gagne en AP après correction et ne perd plus de 0,02 dans aucun jeu. Sinon il reste une option, et « pas de gain démontré » ne veut pas dire « gain nul ».

## Question 3 : les erreurs

Pour chaque détecteur : rappel au seuil qui laisse passer 10 % des négatifs du même jeu ; rappel selon la distance (savane : 10, 50, 150, 350 m, seul jeu qui la donne) et selon le rapport au fond (tous les jeux) ; négatifs les mieux notés. La nature d'un négatif n'est connue que par jeu (orage et pluie en savane, bruit au Vietnam, fond au Belize et à Albufera) : rien n'est réécouté, donc rien n'est nommé « branche » ou « goutte ».

## Question 4 : les raccourcis

Un raccourci est une propriété du fichier qui sépare les classes dans un jeu sans rien dire d'un tir. Sont mesurés sur le fichier d'origine : durée, niveau du fond (médiane), part d'échantillons nuls, part d'échantillons au maximum, composante continue, part d'énergie au-dessus de 4 kHz, place du moment fort dans le fichier. Pour chacun : AP dans chaque jeu, dans le meilleur des deux sens (donc un peu optimiste). Puis `raccourcis_appris`, une forêt d'arbres sur ces propriétés (durée exceptée, neutralisée), en validation croisée par point dans chaque jeu (par fichier à Albufera) : elle dit jusqu'où on va sans écouter de tir.

Chaque détecteur est ensuite rejugé « à raccourci égal » : les négatifs reçoivent un poids pour que le score de `raccourcis_appris` ait la même répartition que chez les tirs (cinq classes). Une AP qui tombe alors devait une part de sa valeur au raccourci.

## Limites connues d'avance

- Les négatifs du Belize sont les fausses alarmes d'un détecteur embarqué fondé sur l'énergie dans trois bandes : ils sont choisis pour tromper une méthode de signal.
- En savane, les tirs et les orages viennent d'enregistrements différents : toute différence entre enregistrements compte comme un signal.
- Rien ici ne mesure le nombre de fausses alarmes par jour en Guyane.

## Changements après les premiers résultats

Les descripteurs, les comparaisons et la règle de décision n'ont pas changé.

- 1er janvier 2027, après les résultats : `tirs_apres_coup.py` ajoute trois calculs descriptifs, hors de la décision. La double fenêtre, meilleure mesure simple, est comparée à Perch et ajoutée à lui ; comme elle a été choisie sur ces mêmes jeux, son résultat est optimiste. Les raccourcis sont refaits sans la part d'échantillons au maximum ni la place du moment fort, que le tir lui-même peut modifier. Les mesures des tirs de savane sont résumées par distance.
- 1er janvier 2027, après relecture : `tirs_apres_coup.py` ajoute deux autres calculs descriptifs, hors de la décision. `fusion_tout` est refaite avec le score de la tête mis à la même échelle dans chaque jeu (centré et réduit, ou en rangs), parce que les scores d'apprentissage viennent de trois têtes dont les échelles diffèrent, ce que le protocole n'avait pas prévu. Le premier tri est rejugé en laissant passer 50 % des négatifs au lieu de 10 %. Le verdict des trois comparaisons prévues reste celui du montage d'origine.
- 1er janvier 2027, après une seconde relecture : les noms de fichiers montrent que, en savane, les mêmes tirs ont été enregistrés par deux appareils à la fois (10 et 50 m, puis 150 et 350 m). Les douze points de tir ne sont donc pas indépendants, ce que le protocole ignorait. `tirs_apres_coup.py` refait les intervalles en tirant les six séances au lieu des douze points. Les tableaux gardent le tirage prévu, et les verdicts sont les mêmes dans les deux cas.
- 1er janvier 2027, après les résultats : `tirs_figures.py` dessine les spectrogrammes des négatifs les mieux notés, pour en décrire la forme. Personne ne les a écoutés.
- **2 janvier 2027, après les résultats, correction d'une erreur.** La savane n'a que deux séances de tir, et non six : le décalage entre appareils est le même pour les trois armes, elles ont donc été tirées dans le même enregistrement (preuve : `scripts/sorties_birdnet/RAPPORT.md` et `documentation/tirs-pluie-kwata/jeux-importes.md`). Les orages forment trois dates. Les points de savane sont maintenant ces deux séances et ces trois dates, partout : intervalles, choix de C, validation de `raccourcis_appris`. La distance se lit dans le nom du fichier. L'intervalle de la savane seule est retiré. Aucune AP par jeu ne change. Deux écarts ne sont plus démontrés : la perte de `fusion_tout` face à la tête (p corrigée de 0,004 à 0,12) et celle de la double fenêtre face à la sortie de Perch (calcul d'après coup). Le contrôle des raccourcis ne conclut plus en savane. La décision reste la même. La note du 1er janvier sur les six séances n'est plus valable.
