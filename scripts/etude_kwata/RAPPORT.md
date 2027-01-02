# Kwata : ce que nos sons permettent de conclure, et ce qu'il faut réunir

Écrit le 01/01/2027. Sons de jeux publics seulement (iNaturalist, Tierstimmenarchiv de Berlin, observation.org, Sauim) : aucun ne vient de nos enregistreurs, et personne du projet ne les a écoutés. Un « positif » est un fichier que sa fiche dit être un atèle (genre *Ateles*), dernière version de l'étiquette, intervalle encore valable, douteux exclus (le script applique cette règle ; à ce jour, chaque son de la base n'a qu'une version). « Point » : un auteur dans un pays (iNaturalist, observation.org) ou une bande d'archive dans un zoo. Le point se lit sur la fiche, de la même façon pour tous les fichiers : deux comptes qui partagent un même enregistreur font un seul point, et une fiche sans pays prend celui de l'auteur s'il n'en a qu'un.

## En bref

- **On ne peut pas encore dire si un détecteur de kwata marchera chez nous.** Les 43 fichiers positifs n'en font que 39 différents et sûrs selon nos propres règles ; 7 seulement sont des *Ateles paniscus*, dont 3 enregistrés en forêt.
- **Des sons déjà sur le disque étaient inutilisés.** Les 74 fichiers M4A se décodent avec Windows, sans rien installer : on passe à 85 positifs et 117 négatifs, 51 points positifs, et 12 *A. paniscus*, dont 8 de terrain (6 auteurs). D'autres études donnent 6 ou 8 : l'[étude des erreurs](../erreurs_projets/RAPPORT.md) lit l'espèce dans le nom du fichier et n'a pas les M4A, celle des [mélanges](../injection_fond_guyane/RAPPORT.md) ne garde que 7 sons de terrain et 1 de zoo.
- **La régression logistique apprise sur les atèles de zoo, surtout des *A. geoffroyi* (11 sur 18), ne reconnaît pas le kwata de terrain** : chance de classer un *A. paniscus* au-dessus d'un autre primate, 0,53 (pile ou face : 0,50), contre 0,91 pour *A. geoffroyi*. Il n'y a que 8 sons, mais les deux intervalles ne se recouvrent pas. Une règle plus simple, essayée après coup, donne pour *A. paniscus* 0,68 [0,42 ; 0,89] au maximum des fenêtres et 0,77 [0,45 ; 0,94] en moyenne : 8 sons de 6 auteurs ne permettent pas de dire si une autre tête ferait mieux.
- **On ne sait pas combien de fenêtres « positives » sont sans cri, seulement que c'est au moins une sur cinq environ.** C'est la part des fenêtres sans aucun son plausible. La vraie part peut être bien plus haute, car un son plausible n'est pas forcément un cri d'atèle. Écarter les fenêtres sans son fort change l'AP de +0,05 sur un jeu et de −0,02 sur l'autre : pas de gain établi, mais ce tri par l'énergie ne remplace pas des cris datés à l'écoute.
- **Il faut 60 à 93 kwatas de points différents pour un rappel à ± 10 points, et environ 280 positifs de 160 points pour départager deux modèles à 0,05 d'AP.** Le nombre dépend du rappel lui-même : 60 s'il est de 0,8, 93 s'il est de 0,5. Comme il est inconnu pour le kwata, c'est 93 qu'il faut viser. Les jeux publics d'*A. paniscus* donneraient au plus 33 points, qui serviront d'abord à apprendre : la première étape est d'écouter la file déjà tirée.

## 1. Ce que contiennent les données

| | iNaturalist (terrain) | Tierstimmenarchiv (zoos) |
|---|---|---|
| positifs de la base | 21 | 22 |
| sans les extraits d'archive répétés | 21 | 18 |
| avec les M4A, sans doublon | 67 | 18 |
| points positifs, auteurs | 39 points, 38 auteurs | 12 points, 2 auteurs (un seul pour 17 sons sur 18) |
| *A. paniscus* | 8 | 4 |
| durée médiane, maximum | 17 s, 65 s | 99 s, 7 min |

- **Extraits comptés deux fois.** Onze fichiers du Tierstimmenarchiv sont des extraits montés, et leur fiche nomme la bande d'origine ; dix ont cette bande dans le jeu, dont quatre positifs. Un répète un positif d'un autre point : une validation croisée par point peut l'avoir des deux côtés. Trois viennent des bandes de Dresde, que le projet range en « douteux » : l'extrait était positif et son original écarté. Le contrôle par le son (ressemblance des spectrogrammes) confirme nettement trois de ces quatre copies (0,45 à 0,62, contre 0,23 au plus pour des sons sans lien) ; pour les autres, seule la fiche le dit. Par prudence, les dix sont retirés ici.
- **Espèce.** Sur 85 positifs, 60 sont des *A. geoffroyi* d'Amérique centrale. Parmi les 67 positifs d'iNaturalist, 41 ont une identification validée par la communauté (« research »), 24 attendent une confirmation et 2 sont hors contrôle. Les *A. paniscus* de zoo viennent d'archives anciennes, quand ce nom couvrait aussi *A. chamek* : leur espèce n'est pas sûre.
- **Type de cri.** iNaturalist n'en dit rien. Les fiches de zoo parlent de cris, couinements et aboiements. Aucune ne mentionne le hennissement (« whinny »), le cri porteur sur lequel sont réglés la bande et les durées du détecteur.
- **Le fichier de 44 min est un négatif** (tamarin de Manaus). Les négatifs de la base sont très inégaux : 6,8 h, dont 2,8 h de tamarins d'un seul lieu et 1,7 h de capucins en une seule série d'un même auteur, à l'espèce non confirmée. Côté positif, 8 fichiers sur 43 font 66 % de la durée. Compter chaque fenêtre également donne donc le dernier mot à quelques fichiers.

## 2. L'étiquette posée sur le fichier entier

**Méthode.** Aucune étiquette n'a été inventée : on encadre par des hypothèses de calcul. Une fenêtre de 5 s est « plausible » si l'énergie entre 300 et 5 300 Hz dépasse le fond du fichier pendant au moins 0,3 s, de 6 dB (large) ou de 12 dB (strict). Un son plausible n'est pas un cri d'atèle : 51 % des fenêtres négatives passent aussi le seuil large.

| fenêtres sans aucun son plausible | 6 dB | 12 dB |
|---|---|---|
| positives (1 618 fenêtres, 85 fichiers) | 23 % | 55 % |
| positives, seulement dans les fichiers où le seuil trouve quelque chose | 19 % | 47 % |
| négatives (9 749 fenêtres, 117 fichiers) | 49 % | 76 % |

**Un plancher, pas une fourchette.** Ce tableau compte les fenêtres sans son plausible. Si un cri dépasse toujours le fond de 6 dB, elles sont toutes sans cri : au moins 19 à 23 % des fenêtres positives, donc environ une sur cinq. Le seuil de 12 dB ne donne pas un plafond : il est trop dur pour dire « sans cri » (il ne trouve rien dans 38 fichiers positifs sur 85, alors que leur fiche y annonce un atèle, faible ou confondu avec le fond), et les fenêtres qui le passent peuvent contenir autre chose qu'un atèle.

**Le haut n'est pas connu.** On peut seulement le borner par une hypothèse : les fenêtres sans cri d'un fichier positif ressemblent à celles des fichiers négatifs du même jeu. La part sans cri vaut alors au plus (1 − F+) / (1 − F−), où F+ et F− sont les parts de fenêtres positives et négatives qui passent le seuil. Cette borne se démontre en une ligne : si une part q des fenêtres positives ressemble aux négatives, alors F+ vaut au plus (1 − q) + q × F−. Blanchard, Lee et Scott (2010) étudient ce problème général ; nous n'avons lu que leur résumé, qui ne donne pas la formule.

| part de fenêtres positives sans cri, au plus | iNaturalist | zoos |
|---|---|---|
| par l'énergie, 6 dB | 61 % [37 ; 85] | 79 % [56 ; 100] |
| par le score Ateles de Perch | 4 % [1 ; 27] | 49 % [21 ; 74] |

Entre crochets, l'intervalle à 95 % (500 tirages avec remise des points). Le 4 % n'est pas crédible : Perch a appris ces sons avec la même étiquette de fichier entier et peut reconnaître le décor. Le 49 % des zoos a le même défaut, en moins visible. Tous jeux réunis, l'énergie donnerait 48 %, mais ce calcul mélange des jeux dont le fond diffère, et l'hypothèse n'y tient plus. **À retenir : au moins une fenêtre positive sur cinq est sans doute sans cri, et rien ne permet d'exclure plus de la moitié.** Seule une écoute qui date les cris donnera le chiffre.

**Effet sur l'apprentissage** (Perch 2.0 et logistique, jeu tenu à l'écart, AP par fichier, score = maximum des fenêtres ; 40 fenêtres apprises au plus par fichier négatif) :

| fenêtres positives apprises | iNaturalist | zoos | moyenne |
|---|---|---|---|
| toutes, une fenêtre = un poids (le kit aujourd'hui) | 0,83 | 0,68 | 0,76 |
| toutes, un fichier = un poids (référence) | 0,83 | 0,73 | 0,78 |
| son de 12 dB, ou la plus forte | 0,88 | 0,71 | 0,80 |
| la plus forte du fichier | 0,74 | 0,71 | 0,72 |
| le plus haut score Ateles de Perch du fichier | 0,71 | 0,69 | 0,70 |
| une au hasard (10 tirages) | 0,67 à 0,87 | 0,64 à 0,74 | 0,72 |

- Trier par le son gagne 0,05 sur iNaturalist [0,02 ; 0,11] et perd 0,02 sur les zoos [−0,08 ; 0,02] : pas de gain établi. Cela ne dit pas que l'étiquette de fichier entier est sans effet : le tri garde les sons forts qui ne sont pas des cris, et écarte les cris faibles. Ne garder qu'une fenêtre par fichier perd sur iNaturalist (−0,10 [−0,17 ; −0,01] pour la plus forte).
- Donner le même poids à chaque fichier ne change rien sur iNaturalist, et l'écart sur les zoos (+0,05 [−0,01 ; 0,15]) reste compatible avec zéro.
- **L'AP par fenêtre, elle, ne veut pas dire grand-chose** : avec les mêmes scores, elle passe sur iNaturalist de 0,73 à 0,59 (6 dB) ou 0,21 (12 dB) si les fenêtres sans son plausible sont en fait négatives. Ne publier que l'AP par fichier tant que les cris ne sont pas datés.

## 3. Avec quels primates, 3 s ou 5 s, et les classes des modèles

Chaque son est noté sur six fenêtres au plus, pour que les sons longs n'aient pas plus d'essais. La mesure par genre est l'AUC : la chance qu'un atèle passe au-dessus de ce primate (0,5 = hasard). Elle se compare d'un genre à l'autre, ce que l'AP ne permet pas. Intervalles à 95 % : 1 000 tirages avec remise des points (2 000 pour les écarts d'AP).

| sons avec M4A, AUC, jeu tenu à l'écart | Perch 2.0 (5 s) | BirdNET 3.0.1 (3 s) | points du primate |
|---|---|---|---|
| hurleur (*Alouatta*), terrain | 0,84 | 0,92 | 14 |
| capucin (*Sapajus*), terrain | 0,80 | 0,70 | 8 |
| saïmiri, terrain | 0,92 | 0,92 | 9 |
| tamarin (*Saguinus*), terrain | 0,92 | 1,00 | 2 |
| capucin (*Cebus*), zoo | 0,86 | 0,74 | 25 |
| saki (*Pithecia*), zoo | 0,71 | 0,60 | 4 |
| saïmiri, zoo | 0,98 | 0,86 | 10 |
| **AP contre tous, terrain** (score constant : 0,53) | 0,88 [0,74 ; 0,95] | 0,87 [0,74 ; 0,95] | 30 |
| **AP contre tous, zoo** (score constant : 0,29) | 0,72 [0,47 ; 0,90] | 0,58 [0,31 ; 0,84] | 37 |

- **Les confusions à craindre : capucins, saki, et aussi le hurleur avec Perch.** Perch ne sépare pas le hurleur du capucin *Sapajus* : écart d'AUC de 0,04 [−0,08 ; 0,27] sur les mêmes atèles. Sur les sons de la base seule, toutes fenêtres comprises, le hurleur est même le primate de terrain le plus confondu par Perch (0,72 [0,47 ; 0,87], contre 0,75 pour *Sapajus*). Seul BirdNET 3.0.1 confond nettement moins le hurleur que *Sapajus* (écart 0,21 [0,09 ; 0,35]). Ces écarts sont appariés (2 000 tirages avec remise des points) et ne se calculent qu'à l'intérieur d'un jeu : terrain et zoo n'ont ni les mêmes atèles ni le même modèle.
- **Ce qui est le mieux établi** : au zoo, le capucin *Cebus* est plus confondu que le saïmiri par les deux encodeurs (écart 0,12, intervalles [0,03 ; 0,24] et [0,01 ; 0,25]). BirdNET 2.4 confond aussi les capucins et le saki (sons de la base seule : 0,51 sur *Sapajus*, 0,60 sur *Cebus*, 0,62 sur *Pithecia*), et le hurleur un peu moins (0,70). Le saki ne repose que sur 4 points et le tamarin sur 2 : indications, pas mesures.
- **Auteur tenu à l'écart : optimiste.** L'AP monte à 0,97 sur le terrain et 0,88 au zoo avec Perch, soit 0,12 de plus en moyenne [0,05 ; 0,22] que jeu tenu à l'écart. Au zoo, un seul auteur a presque tout enregistré : ce sont les bandes, et non les auteurs, qui y sont tenues à l'écart. À ne pas annoncer comme performance.
- **3 s contre 5 s : rien ne tranche.** Sur le papier, un cri de 3,5 s ne tient jamais dans 3 s et tient entier dans une fenêtre de 5 s (pas de 2,5 s) 60 fois sur 100 ; jusqu'à 1,5 s, les deux suffisent. Mesuré, BirdNET 3.0.1, qui accepte les deux durées, ne gagne rien à 5 s (−0,07 [−0,16 ; 0,01]). Perch perd 0,08 [0,01 ; 0,15] quand on ne lui laisse que 3 s, mais il est fait pour 5 s et le reste était mis à zéro. Garder la durée d'origine de chaque modèle.
- **Classes d'autres atèles de Perch.** Sur tout le genre, le maximum des six classes fait 0,19 d'AP de mieux que la seule classe *A. paniscus*, intervalle [−0,03 ; 0,31] : probable, pas établi. Mais **pour *A. paniscus*, c'est sa propre classe qui porte l'information** : AUC 0,97 [0,84 ; 1,00] seule, 0,90 [0,69 ; 1,00] avec le maximum des six, 0,60 [0,29 ; 0,88] avec les cinq autres sans elle. La file déjà tirée, triée sur cette seule classe, est donc bien conçue. Face à cette classe, le primate le moins bien séparé est le hurleur (0,92 [0,70 ; 1,00], contre 0,98 à 1,00 pour les autres), sur 8 sons d'*A. paniscus* seulement : il faut s'attendre à en entendre dans la file.
- **BirdNET 3.0.1 a aussi une classe *A. paniscus*** : AUC 0,97 [0,91 ; 1,00] sur les mêmes 8 sons, sans entraînement. C'est un second score, utile pour tirer une file complémentaire.
- **Ces deux résultats sont optimistes** : Perch 2.0 et BirdNET 3.0.1 ont appris sur iNaturalist et sur les archives de Berlin, donc sans doute sur ces sons mêmes. Ils disent que les classes existent et répondent, pas ce qu'elles valent en forêt.

| AUC par espèce (terrain) | *A. paniscus* (8 sons, 6 auteurs) | *A. geoffroyi* (49 sons, 26 auteurs) |
|---|---|---|
| Perch, tête apprise sans iNaturalist (zoos) | 0,53 [0,25 ; 0,78] | 0,91 [0,83 ; 0,96] |
| BirdNET 3.0.1, idem | 0,55 [0,35 ; 0,76] | 0,90 [0,84 ; 0,96] |
| Perch, tête apprise avec d'autres auteurs de terrain | 0,81 [0,59 ; 1,00] | 0,98 [0,96 ; 1,00] |

Regrouper tous les *Ateles* en une seule cible est donc une hypothèse fragile : les positifs sont surtout des *A. geoffroyi*, et le bon chiffre « genre » cache un chiffre faible sur l'espèce qui nous intéresse. L'écart peut aussi venir des enregistrements (distance, matériel) ; 8 sons ne permettent pas de séparer les deux.

## 4. Combien il en faut

**Rappel à ± 10 points** (intervalle de Wilson 1927 à 95 %) : 60 positifs indépendants si le rappel est de 0,8, et 93 s'il est de 0,5, le cas le plus exigeant. Des cris d'un même point se ressemblent (corrélation de 0,04 à 0,49 sur le terrain selon le score et le seuil, mal connue) ; l'effet de plan de Kish (1965) donne alors :

| points positifs nécessaires (rappel 0,8 / 0,5) | 1 cri par point | 2 cris | 3 cris | 5 cris | 10 cris |
|---|---|---|---|---|---|
| corrélation 0,2 | 60 / 93 | 36 / 56 | 28 / 44 | 22 / 34 | 17 / 27 |
| corrélation 0,5 | 60 / 93 | 45 / 70 | 40 / 62 | 36 / 56 | 33 / 52 |

Mieux vaut donc ajouter des points que des cris au même endroit. Avec 8 *A. paniscus* de terrain, aucun rappel ne s'annonce.

**Distinguer deux modèles de 0,05 d'AP** (puissance 80 %, test bilatéral à 5 %, erreur type de l'écart mesurée par tirage avec remise des points, puis loi en 1/√n). La loi a été contrôlée sur des moitiés d'échantillon : erreur 1,3 à 1,8 fois plus grande, pour 1,41 attendu.

| Perch 2.0 contre BirdNET 3.0.1 | terrain | zoo |
|---|---|---|
| ce qu'on a | 67 positifs, 39 points positifs, 67 points | 18 positifs, 12 points positifs, 48 points |
| plus petit écart visible aujourd'hui | 0,10 | 0,21 |
| ce qu'il faudrait pour 0,05 | ≈ 280 positifs, 160 points positifs, 280 points | ≈ 330 positifs, 220 points positifs, 870 points |

Selon les deux modèles comparés, le besoin va sur le terrain de 40 points (variantes presque identiques) à 280. Ces nombres valent pour une seule comparaison ; en comparer plusieurs (Holm) en demande davantage. Le classement des encodeurs dans `comparaison/Kwata.md` ne départage donc pas des modèles à moins de 0,1 environ.

**Apprendre.** Avec des positifs tirés par point, l'AP hors jeu passe de 0,56 (5 points) à 0,69 (10), 0,71 (20) et 0,82 (39 points) sur les zoos, sans palier visible ; sur le terrain, de 0,61 (1 point) à 0,80 (12, tous ceux du zoo). D'un tirage à l'autre elle varie encore de 0,54 à 0,90 à 20 points : on est loin de la saturation. Repère publié : 591 hennissements, tirés de 600 h d'écoute, pour le détecteur d'atèle le plus étudié, dont environ 5 % des alertes étaient justes en usage réel (Rizos et al. 2021 ; Lawson et al. 2023).

## 5. Plan de collecte

1. **Écouter la file déjà tirée** (`kwata_perch_v1`, 150 fenêtres de 5 s avec contexte et 10 enregistrements entiers, 56 min d'audio, aucune écoutée à ce jour) : environ 2 h, estimation. L'écouter dans l'ordre, sans rien sauter, comme le demande le protocole (`documentation/tirs-pluie-kwata/protocole.md`, version 2). Personne ne sait combien de kwatas elle contient : aucune précision n'a été mesurée. Elle dira si le haut du score en contient, à ± 13 points près au plus pour les 50 fenêtres de la strate la plus haute (Wilson). Le protocole fait déjà tracer chaque cri, du début à la fin, et écrire le type des cris autres que le hennissement : ce sont les deux informations qui manquent partout.
2. **Décider par la règle du protocole (§6), fixée avant l'écoute ; ce rapport n'en propose pas d'autre.** Elle porte sur les 90 extraits des deux strates hautes, une fois la file entière écoutée, et sur les positifs sûrs :
   - aucun positif : arrêt, on cesse de trier sur ce score. Le score *A. paniscus* de BirdNET 3.0.1 serait alors le candidat suivant ;
   - au moins 5 positifs, sur au moins 3 couples site × jour : suite. Le score sert de tri, après la double écoute. Proposition pour la suite : 200 fenêtres de plus dans la strate la plus haute, une par enregistrement et réparties entre points d'écoute. Elles donneraient environ 20 positifs si 10 % des fenêtres sont justes, 60 si 30 % le sont ;
   - tous les autres cas : indécis, une deuxième file de 70 extraits dans ces deux strates, estimée à part.

   Ces positifs sont choisis par Perch : ils servent à apprendre, et n'estiment que la précision, jamais le rappel du même Perch.
3. **Pour le rappel**, il faut des positifs trouvés sans le score : présence de groupes notée par les équipes pendant l'enregistrement, ou écoute d'enregistrements entiers là où l'espèce est connue.
4. **Faire entrer les 74 M4A dans la base** : gain immédiat, sans demande à personne.
5. **Demander, dans cet ordre** (inventaire, licences et contacts : `documentation/biblio/jeux-de-donnees-coups-de-feu-pluie-kwata.md`) :

| source | ce qu'elle apporte | limite |
|---|---|---|
| auteurs du jeu d'Osa (Rizos et al.) | 591 hennissements pris par des enregistreurs automatiques ; Passos et al. 2026 en ont aussi (72 d'apprentissage et 71 de test, sur demande) | *A. geoffroyi* ; 13 sites ; non publié |
| xeno-canto (compte et clé) | 12 *A. paniscus*, dont 10 de Guyane en 4 évènements seulement ; 9 sakis de Guyane | licences à lire une à une |
| Macaulay Library (demande) | 19 *A. paniscus* du plateau des Guyanes et du Brésil ; capucins et saki | usage de recherche sur demande ; bandes anciennes |
| sonothèque du MNHN (accord) | 2 *A. paniscus* de Guyane, 12 hurleurs | droits réservés |
| auteurs de l'étude du Chocó | clips d'*A. fusciceps* et de hurleurs, même enregistreur que le nôtre | partage non garanti |

Tout cela réuni donnerait au plus 33 points d'*A. paniscus* (6 actuels, 6 de xeno-canto, 19 de la Macaulay Library si chaque son vient d'un point différent, 2 du Muséum). C'est assez pour amorcer un modèle. Pour un rappel à ± 10 points, c'est trop peu avec un ou deux cris par point (36 à 60 points pour un rappel de 0,8). Avec trois cris ou plus par point et une corrélation de 0,2, le calcul du §4 descend à 28 points ou moins, et 33 points suffiraient sur le papier. Deux raisons empêchent d'y compter : les mêmes sons ne peuvent pas servir à la fois à apprendre et à mesurer, et un rappel sur des sons pris à la main, souvent de près, ne vaut pas pour nos enregistreurs. Le rappel chez nous ne viendra que de nos enregistrements. Côté négatifs, il manque surtout des sakis et des capucins de terrain.

## Limites

- Les fiches font foi : une erreur d'espèce chez iNaturalist ou dans l'archive passe telle quelle. Les M4A ont été décodés avec perte d'origine (AAC), et un format plus fréquent chez les positifs peut aider un modèle : sur le terrain, « être un M4A » donne à lui seul 0,60 d'AP et « être court » 0,63, pour 0,53 au hasard.
- Deux jeux seulement ont les deux classes : chaque moyenne « jeu tenu à l'écart » repose sur deux valeurs. Une dizaine d'écarts ont été regardés sans correction : un intervalle qui frôle zéro ne prouve rien.
- La régularisation retenue est souvent au bord de la grille du projet (0,001) : une valeur plus forte n'a pas été essayée. Son choix est aussi fragile : ramener le terrain de 72 à 67 points (mêmes auteurs mieux regroupés), sans changer un seul son ni une étiquette, a changé la valeur choisie pour certaines têtes et déplacé leur mesure sur les zoos (AP de 0,74 à 0,69 pour « le plus haut score Ateles de Perch du fichier »). Les intervalles donnés ici ne comptent pas cette source d'erreur.
- Un faux MP3 d'iNaturalist (*A. fusciceps*) n'a pas été décodé. AudioProtoPNet n'a pas de stock pour ce détecteur et n'a pas été comparé.
- Aucun protocole n'a été écrit avant les mesures : ces résultats sont exploratoires.

## Rejouer

Sorties dans `rapports/swarm-janvier/etude-kwata/` (non versionné). Les encodages reprennent fichier par fichier.

```powershell
powershell -File scripts/etude_kwata/decoder_m4a.ps1 -Source F:\data\external\kwata -Sortie <dépôt>\rapports\swarm-janvier\etude-kwata\m4a
uv run --no-sync python scripts/etude_kwata/audit.py
uv run --no-sync python scripts/etude_kwata/encoder.py perch
uv run --no-sync python scripts/etude_kwata/encoder.py birdnet
uv run --no-sync python scripts/etude_kwata/etiquettes.py
uv run --no-sync python scripts/etude_kwata/confusions.py instants
uv run --no-sync python scripts/etude_kwata/confusions.py especes
uv run --no-sync python scripts/etude_kwata/confusions.py stocks
uv run --no-sync python scripts/etude_kwata/effectifs.py
```

Références : Blanchard, Lee et Scott 2010 (JMLR 11) ; Kish 1965 (*Survey Sampling*) ; Wilson 1927 (JASA 22) ; Donner 1986 (corrélation intra-groupe) ; Rizos et al. 2021 (Interspeech) ; Lawson et al. 2023 (Proc. R. Soc. B 290) ; Ordóñez-Gómez et al. 2019 (PLoS ONE 14).
