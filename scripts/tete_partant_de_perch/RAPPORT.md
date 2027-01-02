# Une tête qui part de ce que Perch sait déjà : résultats

Écrit le 1er janvier 2027, en autonomie. Règles fixées avant les mesures : [PROTOCOLE.md](PROTOCOLE.md). Chiffres des tirs refaits le 2 janvier : la savane n'a que deux séances de tir et trois dates d'orage. Trois conclusions changent ; voir « Ce qui a changé le 2 janvier ».

## En bref

- **Sans aucun son du lieu nouveau, aucune tête ne fait mieux que Perch 2.0 de façon démontrée**, ni pour les tirs ni pour la pluie. La sortie toute faite de Perch reste la référence.
- **La logistique perdait surtout à cause de son réglage.** La précision moyenne (AP) sur les tirs passe de 0,57 à 0,74 quand la force de la régularisation est choisie en écartant des jeux entiers, avec une grille bien plus basse. Il faut les deux changements : un seul n'apporte presque rien. Perch est à 0,77.
- **Avec des sons du lieu, une tête dépasse Perch.** Elle part de la sortie de Perch et n'apprend que sur ces sons-là. Pour les tirs, le gain est démontré en moyenne à 50 tirs (et 200 sons sans tir), mais il vient surtout du Belize, le seul des trois jeux comptés où Perch laisse une vraie marge. À 20 tirs, il n'est pas démontré. Pour la pluie, il l'est dès 5 sons de pluie sur l'ensemble des jeux, et il faut 10 sons si l'on retire esc50.
- **Ces nombres de sons sont optimistes** : ils viennent de jeux publics, où les sons à écouter et les sons jugés ont la même origine. Rien n'est mesuré en Guyane.

L'AP résume un classement : 1 si tous les positifs sont devant, la part de positifs si l'ordre est au hasard.

## Sans son du lieu nouveau

Les données : 11 452 fichiers de tirs (1 088 positifs, 4 jeux) et 7 799 fichiers de pluie (4 076 positifs, 5 jeux notés en 4 publications). Une publication entière est tenue à l'écart à la fois, et les réglages se choisissent sans elle. Intervalle à 95 % : 10 000 tirages avec remise des points d'écoute dans chaque jeu (en savane, des deux séances de tir et des trois dates d'orage). Les huit écarts à Perch sont corrigés ensemble par la méthode de Holm.

| Tête | Tirs : AP | Écart à Perch [95 %] | p corrigée | Pluie : AP | Écart à Perch [95 %] | p corrigée |
|---|---|---|---|---|---|---|
| Perch nu | 0,77 | référence | | 0,77 | référence | |
| Logistique, grille élargie | 0,74 | −0,03 [−0,07 ; 0,01] | 0,97 | 0,79 | +0,02 [−0,02 ; 0,06] | 1,00 |
| Logistique tirée vers la direction de Perch | 0,68 | −0,09 [−0,13 ; −0,05] | 0,002 | 0,80 | +0,03 [−0,01 ; 0,07] | 0,97 |
| Logit de Perch en descripteur libre | 0,77 | −0,00 [−0,02 ; 0,01] | 1,00 | 0,76 | −0,01 [−0,05 ; 0,02] | 1,00 |
| Mélange de Perch et de la logistique | 0,78 | +0,01 [−0,00 ; 0,03] | 0,97 | 0,79 | +0,02 [−0,02 ; 0,05] | 1,00 |

Aucun candidat ne remplit la règle fixée : gagner après correction, et ne perdre plus de 0,02 dans aucun jeu. Le mélange est le plus haut pour les tirs, mais son gain n'est pas démontré et il perd 0,02 au Belize. « Pas de gain démontré » ne veut pas dire « gain nul ».

**Kwata, décrit seulement** (43 positifs, 2 jeux, sur des sources que Perch a déjà entendues) : Perch 0,81, mélange 0,84, logit libre 0,79, direction 0,75, logistique 0,71. Ces écarts ne départagent rien.

**Le recalage à deux paramètres** (pente et ordonnée) ne change pas l'ordre des sons, donc pas l'AP. Il rend le score plus lisible comme une probabilité : la perte logistique baisse dans 3 jeux de tirs sur 4 et dans les 5 jeux de pluie, mais monte à Albufera (de 0,62 à 1,10). Un seuil ne se transporte pas pour autant : réglé pour 10 % de fausses alertes ailleurs, il en donne de 0 à 36 % selon le jeu de tirs, et de 1 à 81 % selon le jeu de pluie.

## Pourquoi la logistique perdait

Ces contrôles décrivent, ils ne sont pas testés. Pour les tirs :

| Logistique | Albufera | Belize | Savane | Vietnam | Moyenne |
|---|---|---|---|---|---|
| Celle du kit (C d'au moins 0,001, choisi par points d'écoute) | 0,36 | 0,44 | 0,60 | 0,87 | 0,57 |
| Grille élargie vers le bas, seule | 0,36 | 0,49 | 0,60 | 0,87 | 0,58 |
| C choisi en écartant des jeux entiers, seul | 0,36 | 0,44 | 0,60 | 0,91 | 0,58 |
| Les deux ensemble | 0,54 | 0,49 | 0,92 | 0,99 | 0,74 |
| Les deux, et même poids pour chaque jeu | 0,52 | 0,51 | 0,92 | 0,99 | 0,73 |

- **Ni la grille ni la façon de choisir ne suffit seule.** Un C choisi par points d'écoute est jugé sur les mêmes jeux que l'apprentissage : il récompense ce qui est propre à ces jeux, et reste haut même quand on lui offre plus bas. Un C choisi en écartant des jeux entiers voudrait descendre, mais la grille du kit l'arrête à 0,001, son bord, aux quatre tours. Le Belize fait exception : tout son gain (0,44 à 0,49) vient de la grille.
- **Écart avec l'étude signal-tirs** (`scripts/signal_tirs/`), qui donne 0,58 et 0,91 au Vietnam pour la même logistique : il vient du seul tour du Vietnam, où le choix par points retient ici C = 0,01 (AP de 0,87) et non 0,001 (0,91). Les trois autres jeux sont identiques.
- **Le bon réglage est si prudent que la tête n'apprend presque plus rien de fin.** C tombe entre 0,0000001 et 0,00001. À cette limite, la logistique se réduit à la différence entre la moyenne des positifs et celle des négatifs. Descendre plus bas ne changerait donc rien : les scores ne bougent déjà plus entre les deux plus petites valeurs.
- **L'information est bien dans l'embedding, mais chaque jeu apprend autre chose.** Apprise et jugée dans le même jeu, la logistique atteint 0,83 en moyenne (chiffre optimiste ; 0,89 avant de réunir les vrais points de la savane, qui passe de 1,00 à 0,77). Mais les directions apprises dans deux jeux de tirs se ressemblent peu : leur cosinus va de 0,06 à 0,28, et de 0,09 à 0,31 avec celle de Perch.
- **La moyenne fait perdre une partie de ce que Perch entend.** Perch lit 64 morceaux du son et garde le plus fort ; notre stock n'en garde que la moyenne. La même classe de Perch, lue sur cette moyenne, tombe de 0,77 à 0,69 pour les tirs. Cela explique l'échec de la tête « direction », qui part de cette version affaiblie. La pluie, qui dure, n'en souffre pas (0,77 et 0,80).

L'extraction de la classe de Perch est vérifiée : sur 24 sons relus par projet, le logit reconstruit est celui du stock à 0,00003 près.

## Combien de sons locaux faut-il écouter ?

![Gain d'AP sur Perch selon le nombre de positifs locaux](figures/courbe.png)

Deux tiers des points d'écoute du jeu servent à écouter, un tiers à juger ; 20 partages au hasard. En savane, on juge une séance de tir et une date d'orage entières, et on écoute l'autre séance et les deux autres dates ; les six combinaisons passent à tour de rôle. Quatre négatifs sont écoutés par positif. L'intervalle compte le hasard des sons écoutés et celui des sons jugés : 250 tirages avec remise dans chacun des 20 partages, soit 5 000. Seize comparaisons par projet, corrigées par Holm. À 50 positifs, Albufera et esc50 n'ont pas assez de sons : la moyenne ne porte plus sur les mêmes jeux.

Écart d'AP à Perch nu ; en gras, significatif après correction ; † n'est plus démontré si l'on retire le Belize :

| Tête | Tirs : 5 | 10 | 20 | 50 | Pluie : 5 | 10 | 20 | 50 |
|---|---|---|---|---|---|---|---|---|
| Sons locaux seuls, part de Perch | +0,03 | +0,06 | +0,11 | **+0,11** † | **+0,18** | **+0,21** | **+0,23** | **+0,11** |
| Sons locaux seuls, part de zéro | −0,04 | +0,02 | +0,08 | +0,03 | **+0,16** | **+0,20** | **+0,22** | **+0,12** |
| Sons locaux et autres jeux, part de Perch | +0,03 | +0,05 | +0,06 | **+0,07** | +0,05 | +0,08 | +0,11 | **+0,03** |
| Sons locaux et autres jeux, part de zéro | −0,01 | +0,01 | +0,02 | +0,01 | +0,10 | +0,12 | **+0,15** | **+0,10** |

- **Tirs : à 50 positifs le gain est démontré, à 20 il ne l'est pas.** En partant de Perch, le gain à 50 tirs est de +0,11 (intervalle de +0,03 à +0,19, p corrigée 0,006). À 20 tirs, il est aussi de +0,11 (de +0,03 à +0,19), mais il ne passe plus la correction pour seize comparaisons (p corrigée 0,08, et 0,10 et 0,12 avec deux autres suites de tirages). Sans Albufera, qui n'a qu'un seul enregistreur, il reste +0,07, de −0,02 à +0,16. L'écart entre cette tête et celle qui part de zéro n'a pas été testé.
- **Le gain à 50 tirs vient surtout du Belize.** Il y est de +0,28, contre +0,04 en savane et +0,01 au Vietnam, où Perch est déjà à 0,93 et 0,99. Sans le Belize, il reste +0,03, de −0,01 à +0,09 (p = 0,30 avant correction) : ce n'est plus démontré. Une tête locale aide donc là où Perch classe mal ; là où il classe bien, il reste peu à gagner. La tête qui apprend aussi sur les autres jeux gagne moins (+0,07), mais son gain tient sans le Belize (+0,02, de +0,00 à +0,06).
- **Tirs, en partant de zéro : rien de démontré, même à 50 positifs** (+0,03, de −0,07 à +0,13).
- **Pluie : 5 positifs suffisent sur l'ensemble des jeux**, en partant de Perch ou de zéro. Le gain vient d'edansa et surtout d'esc50, où Perch est faible, et un peu de beambient ; les deux jeux de hardRain sont déjà à 1,00. Sans esc50, qui porte plus de la moitié du gain, le résultat n'est plus démontré à 5 positifs en partant de Perch (+0,10, de −0,01 à +0,23) ; il l'est à 10 (+0,11, de +0,02 à +0,24, avant correction). De même en partant de zéro : +0,09 à 5 (de −0,03 à +0,23), +0,10 à 10 (de +0,00 à +0,25, p = 0,046 avant correction). Le +0,03 de la tête « sons locaux et autres jeux, part de Perch » à 50 pluies ne vient que de beambient.
- **Ces calculs sans un jeu** ont été décidés après les résultats, avec les mêmes tirages et sans correction pour leur nombre. Ils servent à voir si un seul jeu porte la conclusion.
- **Dans ce montage, ajouter les autres jeux publics n'aide pas** : à 20 positifs, les deux têtes apprises sur les seuls sons locaux ont les gains les plus hauts. Pour les tirs à 50, ce n'est vrai que de celle qui part de Perch. Leur réglage a toutefois été choisi pour peu de sons, celui des deux autres non, ce qui désavantage ces dernières. À edansa, ce réglage est si prudent que les sons locaux n'y changent presque rien.

**Le gain vient-il vraiment de la cible ?** Contrôle décidé après coup. Dans ces jeux, les positifs viennent parfois d'autres jours ou d'autres enregistrements que les négatifs, et une tête locale peut apprendre cette différence. On a donc comparé chaque positif aux seuls négatifs du même point, avec 20 positifs locaux et en partant de Perch. La probabilité de bien les classer passe de 0,92 à 0,95 au Belize (30 jours en moyenne), de 0,74 à 0,86 à Albufera (un seul enregistreur), de 0,77 à 0,93 à edansa et de 0,80 à 0,99 à esc50. Le gain ne se réduit donc pas à cet indice, mais il est modeste au Belize. En savane, aucun point n'a les deux classes : la question y reste ouverte.

## Ce qui a changé le 2 janvier

L'étude comptait douze points en savane : six groupes de tirs (une arme, près ou loin) et six enregistrements d'orage. Or les trois armes ont été tirées dans le même enregistrement : il n'y a que deux séances et trois dates. Les scores sans son local ne changent pas, puisque la savane y est tenue à l'écart en entier. La courbe de la savane a été recalculée en jugeant des séances et des dates entières.

| Résultat, tirs | Avant | Mêmes partages, bons tirages | Séances entières jugées (retenu) |
|---|---|---|---|
| Logistique, écart à Perch sans son local | −0,03 [−0,07 ; 0,01], p corrigée 0,92 | −0,03 [−0,07 ; 0,01], p corrigée 0,97 | sans objet |
| Part de Perch, 20 tirs | +0,12 [0,04 ; 0,20], démontré | +0,12 [0,04 ; 0,20], démontré | +0,11 [0,03 ; 0,19], **non démontré** |
| Part de Perch, 50 tirs | +0,12 [0,04 ; 0,20], démontré | +0,12 [0,04 ; 0,20], démontré | +0,11 [0,03 ; 0,19], démontré |
| idem, sans le Belize | +0,04 [0,00 ; 0,11], p = 0,003 | +0,04 [0,01 ; 0,11], p = 0,01 | +0,03 [−0,01 ; 0,09], **p = 0,30** |
| Part de zéro, 50 tirs | +0,10 [0,03 ; 0,19], démontré | +0,10 [0,03 ; 0,19], démontré | +0,03 [−0,07 ; 0,13], **non démontré** |

- **Changer seulement les tirages ne change aucun verdict.** C'est le partage qui comptait : avant, des tirs de la séance jugée étaient parmi les sons écoutés, et le gain en savane était surestimé (+0,07 à 50 tirs en partant de Perch, +0,04 maintenant ; +0,06 en partant de zéro, 0,00 maintenant).
- **La chute de la tête qui part de zéro passe surtout par le Belize.** Le réglage C d'un jeu se choisit sur les autres. Avec la savane corrigée, le C retenu pour le Belize à 50 tirs passe de 0,01 à 0,0001, et son gain de +0,23 à +0,09. Ce résultat dépend donc beaucoup du réglage, qui n'est choisi que sur deux jeux.
- **Ce qui ne change pas** : sans son local, aucune tête ne dépasse Perch ; aucun chiffre du kwata ne bouge, et un seul de la pluie, la p corrigée de la tête tirée vers la direction de Perch (0,92 puis 0,97, non démontré dans les deux cas), parce que les huit comparaisons des tirs et de la pluie sont corrigées ensemble ; 50 tirs restent le premier palier démontré en moyenne.

## Limites

- **Aucun son de Guyane.** Sur nos sites, positifs et négatifs seront plus difficiles et viendront des mêmes micros : il faudra sans doute plus de sons que dans ces jeux.
- **Trouver ces tirs est le vrai coût.** L'étude suppose qu'on les a. Les chercher dans une file classée par Perch donnerait surtout des tirs que Perch entend déjà ; cet effet n'est pas mesuré.
- **Quatre publications par projet.** L'intervalle vaut pour ces jeux, pas pour un cinquième. Les jeux de tirs ont déjà servi à deux études.
- **Partage par fichier** quand moins de cinq points portent une classe : Albufera entier, négatifs du Vietnam et de hardRain. Les écarts y sont optimistes et les intervalles trop étroits.
- **La savane ne compte que cinq points** : deux séances de tir et trois dates d'orage, d'après les noms de fichiers ([preuve](../sorties_birdnet/RAPPORT.md)). Aucun intervalle n'est donné pour elle seule. Dans les moyennes, on tire ses séances et ses dates entières ; dans la courbe, une seule séance et une seule date sont jugées à la fois, et l'incertitude vient de la différence entre les 20 répétitions. Deux séances disent très peu de ce que donnerait une troisième. Le gain y change de signe selon les sons jugés : à 50 tirs, en partant de Perch, il va de −0,03 à +0,13 selon la combinaison (trois ou quatre répétitions chacune).
- **Dans la courbe, les intervalles sont trop étroits dans presque tous les jeux**, ceux de la pluie surtout. Seul un tiers des points y est jugé, et sous cinq points le tirage avec remise porte sur les fichiers, comme s'ils étaient indépendants. C'est le cas, en plus des jeux ci-dessus, d'esc50 (2 et 2), des positifs de beambient (2 points) et des positifs de hardRain (3 et 4 points). Seuls Belize, edansa et la savane, dont les points sont tirés entiers, y échappent.
- **Des fichiers presque identiques** sont restés entre sons écoutés et sons jugés là où l'on partage par fichier, contrairement à la règle annoncée. Effet mesuré sur la tête locale qui part de Perch : 0,007 d'AP au plus (détail à la fin du protocole).
- **Perch a pu apprendre sur esc50** (Freesound) et sur les deux jeux de Kwata.
- **Le meilleur C des têtes locales est souvent 1, le haut de la grille.** Une valeur plus haute n'a pas été essayée.
- Le contrôle du réglage, pas à pas, n'a pas été fait pour la pluie (raison dans le protocole).

## Ce qui est proposé

1. Garder la sortie de Perch pour classer les files d'écoute de tirs et de pluie tant qu'aucun son du lieu n'est écouté. Si l'on a des exemples, faire aussi une seconde liste tirée d'eux, surtout pour la pluie : en Alaska, les exemples en ont trouvé 17 et Perch 8 en 50 écoutes ([documentation/nouvelle-cible.md](../../documentation/nouvelle-cible.md)).
2. Les paliers communs à tous les sons restent ceux de cette même page : moins de 5 sons confirmés, chercher d'autres exemples ; de 5 à 30, un modèle aide seulement à trier ; 30 et plus, sur 5 points d'écoute au moins, on peut le juger. Le nombre qui suit est plus élevé parce que le but l'est aussi : **battre Perch, qui a déjà une classe pour ce son**. Viser 50 tirs confirmés sur nos sites, avec 200 sons sans tir, pour apprendre la tête locale qui part de Perch. Ce nombre n'est pas une garantie : le gain n'est démontré qu'en moyenne, et surtout grâce au Belize. Il y a plus à en attendre si Perch classe mal les sons de nos sites. Un premier essai peut se faire dès 20 tirs et 80 sons sans tir, sans rien en promettre : aucun gain n'y est démontré. Dans les deux cas, la juger sur des points d'écoute qui n'ont pas servi, et ne l'adopter que si elle y gagne.
3. Pour toute tête destinée à un lieu nouveau, choisir C en écartant des jeux ou des sites entiers, avec une grille qui descend à 0,0000001. Cela touche `kit/heads` et `config/default.yaml`, aujourd'hui gelés : rien n'y a été changé. L'effet sur A. blanci n'a pas été mesuré.

## Refaire les calculs

Depuis la racine du dépôt, avec `uv run --no-sync python`, après `scripts/banc_projets/extraire_projets.py` et `scripts/signal_tirs/tirs_perch.py`, dont les sorties sont relues. Dans l'ordre, dossier `scripts/tete_partant_de_perch/` : `tete_perch_donnees.py --projet …`, `tete_perch_etude.py --projet …`, puis `--choix-seul` et `--bilan`, `tete_perch_courbe.py --projet …` (avec reprise), puis `--bilan`, `--apres-coup` et `--doubles …`, et `tete_perch_figure.py`. Sur une machine très chargée, attentes comprises, la courbe a pris 50 minutes pour les tirs et 21 pour la pluie. Les tableaux vont dans `rapports/swarm-janvier/tete-partant-de-perch/`, non versionné, ou dans le dossier que donne la variable `TETE_PERCH_SORTIE`.
