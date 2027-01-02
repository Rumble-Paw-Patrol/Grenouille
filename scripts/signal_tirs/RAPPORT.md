# Coups de feu : aucun gain démontré en ajoutant le traitement du signal à Perch

Écrit le 1er janvier 2027, en autonomie. Règles fixées avant les mesures : [PROTOCOLE.md](PROTOCOLE.md). Intervalles refaits le 2 janvier : la savane n'a que deux séances de tir, et non douze points ni six séances. Aucune précision moyenne n'a changé, mais deux écarts ne sont plus démontrés ; c'est dit à leur place.

## En bref

- **Un détecteur sans réseau de neurones fait moins bien que Perch 2.0 utilisé tel quel.** Les sept mesures du son, combinées par apprentissage, obtiennent une précision moyenne (AP) de 0,47, contre 0,77 pour la sortie « coup de feu » de Perch ; la meilleure mesure seule, la double fenêtre, obtient 0,69. Le hasard donnerait 0,14.
- **Ajouter ces mesures à Perch n'apporte aucun gain démontré.** Mélangées à sa sortie directe, elles la font baisser de 0,10. Avec une tête apprise sur ses embeddings, la fusion prévue perd 0,09, sans que cette perte soit démontrée ; une partie, d'un cinquième à plus de la moitié selon la correction essayée, vient de notre façon de réunir les scores, pas des mesures. Une troisième fusion ne montre pas d'écart.
- **Le signal rate les tirs faibles au Belize et en savane.** Au Belize, il ne retrouve aucun des 244 tirs qui dépassent le fond de moins de 20 dB ; Perch en retrouve 63 %. Ce classement par niveau utilise une des sept mesures jugées : il défavorise le signal par construction.
- **Un raccourci explique une partie des scores du Belize**, pour Perch aussi : l'AP de sa sortie y passe de 0,62 à 0,52 quand on le neutralise.
- **Décision proposée** : ne pas mettre le traitement du signal dans la chaîne de Gunshot, et garder la sortie « coup de feu » de Perch comme référence.

Ces chiffres viennent de quatre jeux publics, aucun de Guyane. Ils ne disent pas combien de fausses alarmes on aurait sur nos sites.

## Ce qui a été comparé

Les données sont 11 452 fichiers de 2 à 4 secondes, dont 1 088 avec un tir, sur 539 unités de tirage (au Belize, 474 jours, car le jeu ne dit ni le site ni l'enregistreur ; au Vietnam, 59 enregistrements ; en savane, deux séances de tir et trois dates d'orage ; Albufera n'a qu'un point, donc on y tire les fichiers) : Albufera (226 fichiers, 55 tirs), Belize (8 216 et 746), savane sud-africaine (2 316 et 200 extraits de tirs) et Vietnam (694 et 87). Chaque fichier a une seule écoute, encore valable. Un jeu est tenu à l'écart à la fois : ce qui s'apprend vient des trois autres.

**En savane, 200 extraits ne sont pas 200 tirs, et il n'y a que deux séances de tir.** D'après les secondes inscrites dans les noms de fichiers, les mêmes tirs ont été enregistrés en même temps par deux appareils, à 10 et 50 m dans une séance, à 150 et 350 m dans une autre. Un décalage constant d'environ 240 secondes entre les deux premiers, et 125 entre les deux autres, fait correspondre à une seconde près 89 des 90 extraits de l'appareil le plus éloigné. En témoin, entre 10 et 150 m, le meilleur décalage n'en fait correspondre que 14 sur 39. Il reste donc environ 111 moments distincts. Le décalage est le même pour les trois armes : elles ont été tirées dans le même enregistrement ([preuve](../sorties_birdnet/RAPPORT.md)). Il n'y a donc que deux séances, 139 extraits à 10 et 50 m et 61 à 150 et 350 m. Rien ne fuit vers l'apprentissage, puisque la savane est tenue à l'écart en entier. Mais **aucun intervalle n'est donné pour la savane seule** : avec deux séances, il ne voudrait rien dire. La documentation du jeu parle de 106 groupes : elle compte les extraits d'origine qui se recouvrent, à chaque distance à part.

**Au Belize, 357 des 746 tirs viennent de trois jours d'avril 2017, sans aucun son sans tir ces jours-là**, et 746 fichiers ne font que 580 secondes distinctes. Sans ces trois jours, l'AP de la sortie de Perch y passe de 0,62 à 0,45 (hasard de 0,09 à 0,05) ; son AUC reste à 0,93. Calcul fait après coup, par une contre-expertise du même jour.

L'AP résume le classement des fichiers : 1 si tous les tirs sont classés devant, la part de tirs si l'ordre est au hasard. Elle est calculée dans chaque jeu, puis moyennée à poids égal. L'intervalle à 95 % vient de 2 000 tirages avec remise des points (en savane, des séances et des dates), à l'intérieur de chaque jeu. Avec deux séances en savane, il reste approximatif.

Les tirs du Vietnam duraient plus longtemps que les bruits, ce qui suffisait à les reconnaître. Ils ont été recoupés à 3 secondes, et Perch a été recalculé dessus : son AP au Vietnam passe de 1,00 à 0,99. La durée n'expliquait donc pas son bon score.

## Le signal seul

![AP de chaque méthode](figures/ap.png)

| Méthode | Albufera | Belize | Savane | Vietnam | Moyenne [95 %] |
|---|---|---|---|---|---|
| Hasard | 0,24 | 0,09 | 0,09 | 0,13 | 0,14 |
| Sortie « coup de feu » de Perch 2.0 | 0,55 | 0,62 | 0,91 | 0,99 | 0,77 [0,71 ; 0,82] |
| Logistique sur les embeddings de Perch | 0,36 | 0,44 | 0,60 | 0,91 | 0,58 [0,53 ; 0,63] |
| Double fenêtre (20 ms contre les 500 ms d'avant) | 0,91 | 0,31 | 0,62 | 0,92 | 0,69 [0,64 ; 0,76] |
| Sept mesures apprises | 0,27 | 0,33 | 0,53 | 0,77 | 0,47 [0,42 ; 0,57] |

La meilleure mesure simple, la double fenêtre, fait mieux que les sept mesures réunies. Elle a toutefois été repérée parmi huit sur ces mêmes jeux : une part de son rang est due à la chance. Elle est sous la sortie de Perch en moyenne (écart de −0,08), mais cet écart n'est plus démontré avec deux séances en savane (intervalle de −0,14 à 0,01) ; elle la dépasse nettement à Albufera.

Les poids appris sur trois jeux se transportent mal au quatrième, parce que les tirs et les négatifs changent tous les deux d'un jeu à l'autre. Médianes en décibels :

| Mesure | Fichiers | Albufera | Belize | Savane | Vietnam |
|---|---|---|---|---|---|
| Niveau perdu après le pic | tirs | 12,4 | 11,5 | 10,5 | 13,9 |
| | négatifs | 5,2 | 11,2 | 8,4 | 2,5 |
| Queue réverbérée | tirs | 1,0 | 14,9 | 15,7 | 11,9 |
| | négatifs | 1,1 | 5,5 | 1,6 | 0,4 |

Le niveau perdu après le pic est presque le même chez les tirs des quatre jeux ; ce sont les négatifs qui changent. Il classe bien les tirs d'Albufera (AP de 0,86), mais pas mieux que le hasard au Belize (0,09), où les négatifs décroissent autant que les tirs. Cela s'accorde avec leur origine : ce sont les fausses alarmes d'un détecteur d'énergie. Pour la queue réverbérée, ce sont surtout les tirs qui changent : elle manque à ceux d'Albufera (AP de 0,27, proche du hasard) et existe dans les trois autres jeux (0,71 en savane). Une réverbération plus faible dans la lagune d'Albufera pourrait l'expliquer, pour la queue seulement ; cela n'a pas été vérifié.

Le filtre adapté, qui compare le son à des tirs modèles, arrive avant-dernier (0,43). Il repose sur trois tirs modèles par jeu, tirés une seule fois au hasard : un autre tirage donnerait un autre chiffre.

## Le signal ajouté à Perch

| Fusion | Comparée à | Écart d'AP [95 %] | p corrigée (Holm) | Verdict |
|---|---|---|---|---|
| Logistique sur le score de la tête et les sept mesures | la tête | −0,09 [−0,16 ; 0,00] | 0,12 | plus basse dans les quatre jeux, perte non démontrée |
| Moyenne des rangs de la tête et du signal | la tête | −0,00 [−0,06 ; 0,07] | 0,92 | pas d'écart démontré |
| Moyenne des rangs de la sortie de Perch et du signal | la sortie de Perch | −0,10 [−0,14 ; −0,03] | 0,006 | perd, dans trois jeux |

Aucune fusion ne remplit la règle fixée d'avance.

**Ce qui a changé le 2 janvier.** Avec douze points en savane, la première ligne était une perte démontrée (de −0,16 à −0,03, p corrigée 0,004) ; avec les deux vraies séances, elle ne l'est plus. Les deux autres verdicts et la décision sont les mêmes : aucune fusion ne gagne.

**La baisse de 0,09 de la première ligne n'est pas l'effet propre des mesures.** Pour apprendre cette fusion, les scores de la tête viennent de trois têtes différentes, une par jeu d'apprentissage, et leurs échelles ne se valent pas : quand la savane est notée, leur moyenne va de −4,6 au Vietnam à +1,9 au Belize. La fusion apprend alors mal le poids de la tête, jusqu'à l'utiliser à l'envers dans ce tour (coefficient de −0,29). Un calcul fait après coup, hors de la décision, centre et réduit ce score dans chaque jeu, sans regarder les étiquettes. Le coefficient devient positif dans les quatre tours (de 0,97 à 1,89), et l'écart à la tête passe à −0,04 [−0,09 ; 0,03] : ni perte ni gain démontré. Avec cette correction, le montage explique environ 0,05 de la baisse [0,02 ; 0,08], soit 58 %. Avec des rangs à la place, il n'en explique que 0,02, soit 21 %, et l'écart reste de −0,07 [−0,14 ; 0,01]. La part due au montage dépend donc de la correction choisie. En savane, corriger l'échelle ne change rien (−0,07 dans les deux cas). Limite : cette mise à l'échelle demande tous les fichiers du jeu noté à la fois, comme les deux fusions par rangs.

Ajouter la seule double fenêtre à la sortie de Perch, essai décidé après coup, ne donne pas de gain démontré non plus (+0,01, de −0,02 à +0,07) : elle aide à Albufera (+0,26) et nuit au Belize (−0,10) et en savane (−0,11). Avec un poids de 0,1 au lieu de 1, choisi après coup, l'écart est de +0,02 [0,01 ; 0,04] (+0,03 [0,02 ; 0,05] sans les trois jours d'avril 2017 au Belize). Il disparaît quand le poids est choisi sur les autres jeux (−0,03 [−0,06 ; 0,01], et −0,01 [−0,03 ; 0,03] sans ces trois jours) : aucun gain qui se transporte n'est démontré. Ces derniers intervalles, avec un poids de 0,1 ou choisi, viennent de la contre-expertise du 1er janvier et n'ont pas été refaits avec deux séances en savane : ils sont sans doute trop étroits.

La tête apprise sur Perch est elle-même moins bonne que la sortie directe (−0,19, de −0,23 à −0,14), comme dans le rapport du 11 décembre. Son réglage tombe chaque fois sur la valeur la plus prudente de la grille (C = 0,001). **Une [étude du même jour](../tete_partant_de_perch/RAPPORT.md) a essayé mieux** : avec une grille plus basse et un réglage choisi en écartant des jeux entiers, la même tête passe de 0,57 à 0,74, contre 0,77 pour Perch (écart de −0,03 [−0,07 ; 0,01], refait le 2 janvier avec les deux séances). Elle rejoint donc presque Perch, sans le dépasser.

## Les erreurs

Le seuil de chaque détecteur laisse ici passer 10 % des négatifs du jeu.

![Extraits de tirs retrouvés selon le niveau et la distance](figures/niveau.png)

« n » est le nombre d'extraits contenant un tir ; en savane, un même tir peut y compter deux fois, dans la figure comme dans les pourcentages qui suivent.

- **Tirs ratés.** Au Belize et en savane, le signal (les sept mesures apprises) dépend fortement du niveau du tir au-dessus du fond. Au-delà de 30 dB, il dépasse un peu Perch (99 % contre 93 % au Belize, 97 % contre 92 % en savane). Entre 20 et 30 dB, il tombe à 19 % au Belize et 58 % en savane ; entre 10 et 20 dB, à 0 % et 18 %. Ce n'est pas vrai partout : au Vietnam, il retrouve 76 % des 38 tirs entre 10 et 20 dB et les 33 tirs entre 20 et 30 dB. À Albufera, les sept mesures en ratent beaucoup (11 % des 44 tirs entre 10 et 20 dB), mais la double fenêtre seule les retrouve tous.
- **Pas de premier tri avant Perch.** Même en laissant passer la moitié des négatifs, calcul fait après coup, les sept mesures ne retrouvent que 85 % des tirs du Belize et 70 % de ceux de la savane ; la sortie de Perch en retrouve 99 % et 100 %. La double fenêtre fait 83 % et 82 %. Un premier tri perdrait donc des tirs que Perch sait retrouver.
- **Distance.** Elle n'est connue qu'en savane. Perch retrouve 97 % des 71 extraits à 10 m et 73 % des 22 extraits à 350 m. Le signal fait moins bien à 10 et 50 m (46 et 49 %) qu'à 150 m (87 %). Une partie de ces extraits est coupée tout près du tir : le moment le plus fort est au tout début du fichier dans 30 % des cas à 10 m, contre 3 % à 150 m, et il manque alors le calme d'avant. Les appareils à 10 et 50 m ont enregistré les mêmes tirs, ceux à 150 et 350 m d'autres tirs : entre ces deux groupes, la distance n'est pas la seule différence.
- **Négatifs qui trompent le signal.** En savane, ce sont surtout trois des six enregistrements d'orage : deux du 6 octobre (18 et 11 % de leurs extraits signalés) et la seconde nuit du 23 octobre (11 %). Quatre des six mieux notés montrent des claquements très brefs, les deux autres un grondement grave. Au Belize, cinq des six mieux notés sont des chocs brefs sur un fond presque silencieux ; le sixième est un son plus long, de près d'une seconde, avec des bandes de fréquence marquées, qui commence net et dure presque jusqu'à la fin du fichier.
- **Négatifs qui trompent Perch.** En savane, ce sont les orages des deux nuits du 23 octobre (21 et 24 % de leurs extraits), presque jamais ceux du 6 octobre (1 % au plus). Cinq des six mieux notés montrent un bruit large bande continu, strié d'impulsions, comme une pluie forte.
- **Peu d'erreurs communes en savane** : 4 fausses alertes sur 211 et 5 extraits de tirs ratés sur les 17 de Perch. Au Belize, c'est l'inverse : 134 des 154 tirs ratés par Perch le sont aussi par le signal.

Aucun jeu ne dit si un négatif est une branche ou une goutte, et personne n'a réécouté ces sons : les formes sont décrites d'après les spectrogrammes de six fichiers par cas.

## Les raccourcis

Une forêt d'arbres qui ne voit que des propriétés du fichier (niveau du fond, silences numériques, composante continue, part d'aigus, échantillons au maximum, place du moment fort) retrouve déjà une partie des tirs. Son AP, validée par point dans chaque jeu (par fichier à Albufera), est de 0,73 à Albufera, 0,53 au Belize, 0,08 en savane et 0,17 au Vietnam. Un bon score **à l'intérieur** d'un de ces jeux ne prouve donc pas qu'on reconnaît un tir.

![AP telle quelle et à raccourci égal](figures/raccourcis.png)

« À raccourci égal », on donne aux négatifs la même répartition de raccourcis qu'aux tirs.

- **Belize** : tout le monde perd environ 0,1 (sortie de Perch de 0,62 à 0,52, tête de 0,44 à 0,35, signal de 0,33 à 0,25). Les fichiers de tirs y ont un fond plus calme que les autres.
- **Savane** : le contrôle ne conclut plus. Avec deux séances, la forêt d'arbres apprend sur l'une et juge l'autre : elle ne fait pas mieux que le hasard (0,08 contre 0,09), et rien ne bouge (sortie de Perch 0,91 à 0,92, signal 0,53 à 0,52). Avec douze points, elle atteignait 0,62 : elle reconnaissait surtout la séance. Le raccourci existe donc peut-être, mais ce jeu ne permet pas de le mesurer.
- **Albufera** : la double fenêtre garde 0,85 au lieu de 0,91, sur 44 tirs sur 55. Son avance sur Perch y résiste.
- **Vietnam** : le contrôle ne conclut pas. La composante continue y donne à elle seule une AP de 0,68, mais les bruits ne viennent que de trois enregistrements : la forêt d'arbres, validée par enregistrement, ne peut pas l'apprendre.

Deux de ces propriétés, les échantillons au maximum et la place du moment fort, peuvent venir du tir lui-même. Sans elles, calcul fait après coup, la sortie de Perch tombe toujours à 0,52 au Belize ; en savane, le contrôle ne conclut pas non plus.

## Ce que l'étude ne dit pas

- **Rien sur la Guyane.** Il faut écouter la file `coup_de_feu_perch_v1` pour connaître la précision de Perch sur nos sites.
- **Quatre jeux seulement** : l'intervalle vaut pour ces quatre-là, pas pour un cinquième. Albufera n'a qu'un enregistreur, son intervalle est trop étroit.
- **Le Belize défavorise le signal** : ses négatifs sont les fausses alarmes d'un détecteur embarqué fondé sur l'énergie, donc choisis pour tromper ce type de méthode.
- **En savane, beaucoup d'extraits montrent deux fois le même tir** : 89 sur 200 sont une seconde prise, et il n'y a que deux séances. Les intervalles des moyennes en tiennent compte, mais deux séances ne disent presque rien de ce que donnerait une troisième. L'appariement repose sur l'heure des extraits, pas sur une écoute.
- **En savane, tirs et orages viennent d'enregistrements différents.** Une différence entre enregistrements y compte comme un signal.
- **Aucun réglage n'a été cherché.** D'autres bandes ou d'autres durées pourraient faire mieux ; les chercher ici demanderait un jeu de plus pour les juger.

## Refaire les calculs

Dans l'ordre, depuis la racine du dépôt, avec `uv run --no-sync python` : `scripts/signal_tirs/tirs_descripteurs.py` (environ 23 minutes sur une machine chargée), `tirs_perch.py` (environ 10 minutes), `tirs_etude.py`, `tirs_apres_coup.py` et `tirs_figures.py` (quelques minutes en tout). Les tableaux vont dans `rapports/swarm-janvier/signal-tirs/`, non versionné. Un fichier déjà calculé par les deux premiers n'est pas refait.

Références : Maher 2007, Prince et al. 2019, Dobbins et al. 2020, Branch et al. 2022 et Katsis et al. 2022 sont résumés dans `documentation/biblio/etat-de-l-art-coups-de-feu-pluie-kwata.md`. Le principe de la double fenêtre vient d'Allen (1978, *Bulletin of the Seismological Society of America* 68(5), 1521–1532, <https://doi.org/10.1785/bssa0680051521>) ; le résumé a été lu, pas l'article.
