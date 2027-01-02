# Régler la tête quand le nombre d'écoutes augmente : protocole

Écrit le 2 janvier 2027, avant toute mesure de cette étude. Un changement fait après les premiers résultats se note à la fin, avec sa raison.

## La question

`scripts/ecoute_guidee/RAPPORT.md` montre qu'au Belize, une tête apprise sur 400 écoutes classe moins bien les sons d'autres publications que la même tête apprise sur 100 écoutes. La perte est de 0,05 à 0,10 de précision moyenne (AP), surtout sur le jeu savane. La tête est une régression logistique sur les embeddings de Perch 2.0, avec un réglage fixe, C = 0,001. Pourquoi cette perte, et comment régler la tête d'un projet qui grandit ?

## Ce qui était déjà connu

- Les AP à 100, 200 et 400 écoutes avec C = 0,001, jeu par jeu (rapport cité). La perte à expliquer a donc été vue avant d'écrire ces règles.
- Pour un lieu sans aucune écoute, un C bien plus petit (de 0,0000001 à 0,00001) donne une meilleure logistique, quand on apprend sur plusieurs publications (`scripts/tete_partant_de_perch/RAPPORT.md`). On s'attend donc à ce que baisser C aide ailleurs. On ne sait pas si cela explique la baisse de 100 à 400, ni ce que cela coûte sur le terrain écouté.

## Les données et les écoutes

Ce sont celles de `scripts/ecoute_guidee/` : mêmes jeux publics, mêmes terrains rendus rares (1 % et 5 % de cible), mêmes graines, 20 répétitions, `regles.py` et `simuler.py` importés sans être modifiés. Personne n'écoute de son. Terrains : belize (tirs), coarsesoundnet et edansa (pluie). Paliers : 100, 200 et 400 écoutes ; edansa, trop petit, s'arrête à 200.

Quatre façons d'écouter : `hasard` ; `melange`, moitié mieux notés par Perch, moitié au hasard ; `suite_kit`, cent écoutes de `melange` puis la file du kit ; `suite_hasard`, les mêmes cent puis du hasard. La file du kit est choisie avec la tête d'origine (C = 0,001) : toutes les têtes reçoivent exactement les mêmes écoutes.

**Contrôle de départ** : avec C = 0,001, on doit retrouver les AP déjà publiées, à 0,005 près.

## Les hypothèses et leurs essais

La logistique minimise C × (somme des erreurs sur les exemples) + la moitié du carré de la taille des poids. À composition égale, quatre fois plus d'exemples reviennent exactement à multiplier C par quatre : le frein devient quatre fois plus faible sans que personne ne l'ait décidé. Chaque essai part des écoutes du dernier palier et n'en change qu'une chose.

| Hypothèse | Essai | Comparé à |
|---|---|---|
| H1, le frein s'affaiblit | `C divisé par l'effectif` : C = 0,001 × 100 / n, toutes les écoutes | C fixe, toutes les écoutes |
| H1, second essai | `sous100` : 100 écoutes tirées au hasard parmi les 400, même part de positifs, C fixe | C fixe, toutes les écoutes |
| H2, la part de positifs change | `sous100_part` : 100 écoutes tirées parmi les 400, avec la part de positifs des cent premières | `sous100` |
| H3, les exemples se concentrent sur quelques points d'écoute | `points_egaux` : dans chaque classe, chaque point d'écoute pèse autant | toutes les écoutes |
| H4, les sons négatifs se ressemblent trop | `neg_varies` : la moitié des négatifs, choisis pour être les plus éloignés les uns des autres (Gonzalez 1985) | `neg_moitie` : la moitié des négatifs, au hasard |
| H5, les négatifs choisis par un score sont trop proches de la cible | `neg_hasard` : tous les négatifs remplacés par autant de négatifs pris au hasard dans le terrain | toutes les écoutes |

H5 s'ajoute aux hypothèses demandées : « trop proches les uns des autres » et « trop proches de la cible » se confondent facilement. Un essai croisé sépare aussi l'effet des nouveaux positifs et celui des nouveaux négatifs : positifs des 100 ou des 400, avec négatifs des 100 ou des 400. H2 à H5 sont lus avec C fixe, et aussi avec le frein constant (C divisé par l'effectif de l'essai), car plusieurs essais changent l'effectif. Un C presque nul (0,000001) est ajouté : la tête se réduit alors à la différence entre la moyenne des positifs et celle des négatifs, sans effet possible de l'effectif. Ce qui baisse encore à cette limite vient de la composition des écoutes. Les essais avec tirage sont refaits trois fois et moyennés. `neg_hasard` et les tirages lisent les étiquettes cachées : ce sont des diagnostics, pas des façons d'écouter.

## Les réglages comparés, aux mêmes écoutes

| Nom | Ce que c'est |
|---|---|
| C fixe | C = 0,001, comme aujourd'hui |
| C divisé par l'effectif | C = 0,1 / n, soit 0,001 à 100 écoutes |
| C choisi | parmi 0,0000001 à 10, par facteurs de 10, la meilleure AP en écartant des points d'écoute du terrain écouté (cinq paquets) ; à égalité, le plus petit. Moins de deux points d'écoute avec la cible : C fixe |
| Tête partant de Perch | `a × logit de Perch + poids × embedding`, frein sur les poids seulement (`tete_perch_modele.py`), avec chacun des trois C |
| Moyenne des rangs | dans chaque jeu jugé, moyenne du rang donné par la tête et du rang donné par Perch, avec chacun des trois C |

Cela fait neuf réglages, plus Perch seul comme repère. Toute la grille de C est aussi jugée à chaque palier, pour voir si le meilleur C baisse quand l'effectif monte. Ce « meilleur C » lit les jeux jugés : il explique, il ne se conseille pas.

**Bridage.** C divisé par l'effectif empêche la tête de profiter de ses nouveaux exemples pour affiner ses poids : c'est un bridage, à justifier par un gain mesuré. « C choisi » ne bride pas : sa grille monte à 10, dix mille fois le réglage actuel.

## Les mesures

1. **Ailleurs, mesure principale** : AP par fichier sur chaque jeu d'une autre publication, puis moyenne à poids égal entre publications. Chaque jeu est donné seul.
2. **Même terrain** : AP sur les 30 % de points d'écoute mis de côté. Mesure optimiste : mêmes micros et mêmes auteurs.

Les 87 tirs du Vietnam sont jugés dans leur version recoupée à 3 secondes, sinon la durée du fichier trahit la classe (`scripts/signal_tirs/`). La version d'origine ne sert qu'au contrôle de départ.

**Pas d'intervalle ni de valeur p.** Trois terrains seulement, et trois publications pour juger chacun. Savane ne contient que deux séances de tir : un intervalle sur ce jeu n'aurait pas de sens. Les 20 répétitions disent le hasard des écoutes, pas celui d'un autre lieu ; on donne le nombre de répétitions qui vont dans le même sens.

## Les règles de conclusion

**La cause.** Quatre cas du Belize : 1 % et 5 %, `melange` et `suite_kit`. La perte est l'AP ailleurs à 100 écoutes moins celle à 400, avec C fixe. La part expliquée par un essai est ce qu'il regagne sur sa comparaison, divisé par la perte.

- Une hypothèse est **retenue** si elle explique au moins la moitié de la perte dans trois cas sur quatre, avec un gain dans 15 répétitions sur 20 au moins dans ces cas. H1 doit l'être dans ses deux essais.
- Elle **contribue** si elle explique au moins un quart de la perte dans trois cas sur quatre. Sinon, elle n'est **pas retenue**.
- Chaque part est redonnée sans savane. Si la conclusion ne tient que par ce jeu, on l'écrit dans la même phrase.
- Plusieurs hypothèses peuvent être retenues : les parts ne s'additionnent pas.

**Le conseil.** On compare chaque réglage à C fixe, au dernier palier de chaque terrain, en moyenne sur les deux fréquences et sur les trois façons d'écouter qui commencent par la recette (`melange`, `suite_kit`, `suite_hasard`). Un réglage **gagne** si :

1. son AP ailleurs monte d'au moins 0,02 dans deux terrains sur trois ;
2. elle ne baisse de plus de 0,02 dans aucun terrain ;
3. l'AP sur le même terrain ne baisse de plus de 0,02 dans aucun terrain ;
4. le gain au Belize reste positif sans savane.

Si plusieurs gagnent, on conseille celui dont le gain ailleurs est le plus haut en moyenne des trois terrains ; à moins de 0,01 près, le plus simple, dans l'ordre : C divisé par l'effectif, moyenne des rangs, tête partant de Perch, C choisi. Si aucun ne gagne, on garde C fixe et on dit quel compromis chaque réglage propose. Neuf réglages sont comparés sur trois terrains : un écart de 0,02 ou 0,03 entre deux d'entre eux ne les départage pas.

## Limites connues d'avance

- Jeux publics, aucun son de Guyane. Un seul terrain de tirs montre la perte : la cause trouvée vaut d'abord pour lui.
- Les jeux qui jugent ont déjà servi à plusieurs études de janvier : un gain y est un peu optimiste.
- La file du kit est choisie avec C = 0,001. Avec un autre réglage, le projet aurait écouté d'autres sons ; ce n'est pas mesuré.
- Perch a appris sur des sons d'où vient ESC-50, qui juge les deux terrains de pluie.
- `kit/heads` est gelé : un réglage gagnant se décrit, il ne s'installe pas.

## Changements après les premiers résultats

**2 janvier 2027, avant la lecture du moindre résultat : 12 répétitions au lieu de 20.** Sur la machine partagée, un essai prend environ 22 secondes : 40 essais par terrain dépassaient la limite de dix minutes fixée pour un calcul. Les 12 premières graines sont gardées, sans choix. Le critère « 15 répétitions sur 20 » devient « 9 sur 12 », la même proportion. `--repetitions 20` complète l'étude sans refaire ce qui est fait.

**2 janvier 2027, avant la lecture du moindre résultat : 8 répétitions pour edansa.** Ses extraits comptent près de trois fenêtres, et le calcul s'est arrêté à neuf minutes après la graine 7, plus une moitié de la graine 8, qui est écartée. Ce terrain ne sert pas à chercher la cause, seulement au conseil.

**2 janvier 2027, après lecture des résultats : un contrôle ajouté au Belize.** `neg_hasard` regagne plus que toute la perte. C'est un remède, mais pas encore une cause : des négatifs au hasard pourraient aider autant à 100 écoutes qu'à 400. On refait donc l'essai aux deux paliers, et on lit la perte qui reste entre 100 et 400. Si elle tombe sous la moitié de la perte d'origine dans trois cas sur quatre, H5 explique bien la baisse. On essaie aussi la version qu'un vrai projet peut faire : garder tous les positifs, et seulement les négatifs écoutés par la part au hasard (`neg_ecoutes_hasard`). Chaque essai est fait avec la logistique et avec la tête partant de Perch, C = 0,001 (`--apres-coup`, puis `apres_coup.csv`). Aucune règle de conclusion ne change.

**2 janvier 2027, après relecture du rapport : un second contrôle ajouté au Belize.** L'essai croisé prévu plus haut (nouveaux positifs seuls, nouveaux négatifs seuls) n'était donné qu'avec le frein constant, alors que la perte est mesurée avec C fixe. Avec C fixe, les nouveaux positifs seuls coûtent en moyenne plus que les nouveaux négatifs seuls : ces chiffres étaient connus avant d'écrire ce qui suit. De plus, `neg_hasard` change plusieurs choses à la fois : des négatifs au hasard sont moins proches de la cible, mais aussi plus variés et répartis sur plus de points d'écoute. On ajoute donc, avec la logistique et C = 0,001 (`--echanges`, puis `echanges.csv`) :

- *À nombre égal.* On garde cent écoutes et les nombres de positifs et de négatifs des cent premières ; on remplace les positifs, ou les négatifs, ou les deux, par des sons tirés parmi les 400, puis les négatifs par des négatifs au hasard. Lecture : dans chaque cas, la classe dont l'échange coûte le plus pèse le plus ; à moins de 0,02 d'écart, on ne les départage pas.
- *« Trop proches de la cible ».* On garde la moitié des négatifs des 400 les plus éloignés des positifs (cosinus moyen entre embeddings), comparée à une moitié prise au hasard. Le mécanisme est dit montré si cela regagne au moins la moitié de la perte dans trois cas sur quatre. Sinon, on écrit seulement « négatifs choisis par un score ».
- *Points d'écoute.* On prend des négatifs au hasard, mais autant dans chaque point d'écoute que les négatifs des 400. S'ils regagnent encore au moins la moitié de la perte dans trois cas sur quatre, la répartition entre points d'écoute n'explique pas l'effet de `neg_hasard`.

La conclusion de la règle d'avance sur H5 ne change pas ; ce contrôle dit comment la formuler.

**2 janvier 2027, après une seconde relecture : la cause est lue aussi dans CoarseSoundNet.** Le relecteur a montré que ce terrain de pluie perd aussi de l'AP ailleurs à 5 % de cible (0,046 et 0,043), et que l'essai croisé y donne un autre résultat qu'au Belize : les négatifs au hasard n'y regagnent rien, revenir aux positifs des cent premières écoutes regagne tout. Ces chiffres étaient donc connus avant ce qui suit. Un tableau les donne jeu par jeu (`essai_croise.csv`), et `--echanges` est aussi lancé sur ce terrain, avec les mêmes règles de lecture : à nombre égal, la classe dont l'échange coûte le plus pèse le plus, et à moins de 0,02 d'écart on ne les départage pas. Seuls les deux cas à 5 % sont lus : à 1 %, la perte est sous 0,02. La règle d'avance sur la cause porte sur les quatre cas du Belize et ne change pas.

**2 janvier 2027, après une troisième relecture : un contrôle sans aucun score.** Le rapport disait que les deux terrains ont la même cause, la composition des écoutes choisies par un score. Le relecteur a montré que c'est faux pour CoarseSoundNet à 5 % : les 400 écoutes y contiennent tous les positifs du terrain, et des écoutes au hasard donnent la même AP basse. Ses chiffres étaient donc connus avant ce qui suit. On les refait avec un programme versionné (`--reserve`, puis `reserve.csv`), sur CoarseSoundNet et sur le Belize, avec la logistique et C = 0,001 : nombre de positifs du terrain et des écoutes, logit de Perch médian des positifs des cent premières et des nouveaux, puis deux essais tirés trois fois. `cent_classes_hasard` prend cent écoutes, les deux classes au hasard, aux nombres des cent premières. `tous_positifs` prend autant d'écoutes qu'au dernier palier : tous les positifs du terrain (la moitié des écoutes au plus), complétés par des négatifs au hasard. Lecture : si l'AP à 400 écoutes rejoint ces deux essais, la baisse est la perte d'une avance de départ ; si elle tombe en dessous de plus de 0,02, les sons choisis par le score nuisent. La règle d'avance sur la cause ne change pas.
