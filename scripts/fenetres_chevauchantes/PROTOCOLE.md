# Faut-il des fenêtres qui se chevauchent ? Protocole

Écrit le 1er janvier 2027, avant tout mélange et tout score de cette étude. Un changement ultérieur se note à la fin, avec sa raison.

## La question

Perch 2.0 lit le son par fenêtres de 5 secondes. Si les fenêtres sont bout à bout (pas de 5 s), un tir ou un cri peut être coupé entre deux fenêtres. Avec un pas de 2,5 s, toute cible de 2,5 s ou moins est entière dans au moins une fenêtre, mais il y a deux fois plus de fenêtres, donc plus de fausses alarmes et plus de calcul. Que gagne-t-on, une fois les fausses alarmes ramenées au même nombre ?

## Ce que fait déjà le kit

Vérifié avant d'écrire ce protocole, dans la configuration et dans les bases : les **embeddings** sont déjà calculés au pas de 2,5 s (`encoders.overlap: 0.5`), pour A. blanci comme pour les tirs et le kwata. Seules les **sorties directes de Perch** (« coup de feu », atèles) ont été calculées bout à bout, au pas de 5 s, par `scripts/encodage/logits_perch_v2.py` (option `--pas`, 5 par défaut). Or ce sont elles qui trient les tirs et les atèles. La question porte donc sur elles.

## Ce qui était déjà connu

L'étude `scripts/injection_fond_guyane` (mêmes cibles, mêmes fonds, fenêtres bout à bout, cibles jamais coupées), dont les seuils et les courbes. Avant d'écrire, on a aussi regardé comment les 400 meilleures fenêtres du fond se suivent, pour fixer le nombre de fenêtres à encoder. Aucun score à un autre pas que 5 s n'a été vu.

## Les mélanges

- **Fonds** : 30 des 110 enregistrements déjà écoutés pour A. blanci de l'étude précédente (ni lot de test, ni point de test), dix par point d'écoute, chacun dans un mois différent. On en lit 13 secondes. Personne n'y a cherché de tir ni d'atèle.
- **Cibles** : les tirs publics (Belize, savane, Vietnam ; 1,06 s, de 60 ms avant le moment fort à 1 s après) et les 3 secondes les plus fortes de sons publics d'atèles (iNaturalist, archives de Berlin), reprises telles quelles. Chaque fond reçoit une cible de chaque jeu : 90 couples pour les tirs, 60 pour les atèles.
- **Niveaux au-dessus du fond**, mesurés comme dans l'étude précédente : 10, 15, 20 et 25 dB pour les tirs ; 0, 10 et 20 dB pour les atèles.
- **Positions** : pour chaque mélange, la cible reste en place et c'est la fenêtre qui glisse, de 0,5 s en 0,5 s, avec un décalage de départ au hasard. Un tir est vu à 11 positions (moment fort de 0,5 s avant le début de la fenêtre à sa fin), un son d'atèle à 15 (début du son de 2,5 s avant le début de la fenêtre à sa fin). Le fond change avec la fenêtre, comme dans un vrai enregistrement.

## Les quatre découpages

Un découpage commence n'importe où par rapport à la cible. Les mêmes scores donnent donc la réponse de chaque découpage pour dix départs possibles, dont on fait la moyenne. Une cible est retrouvée si au moins une fenêtre qui la touche dépasse le seuil.

1. **Bout à bout** : pas de 5 s.
2. **Chevauchement partout** : pas de 2,5 s.
3. **Seconde passe** : pas de 5 s partout, puis les fenêtres décalées de 2,5 s seulement à côté des fenêtres les mieux notées. Part relue fixée d'avance : les 5 % les mieux notées ; 1, 2, 10 et 20 % sont donnés à titre de description.
4. **Pas de 1 s** : plafond, pour savoir ce qui resterait à gagner.

## Les fausses alarmes

- **Fond** : les 30 heures de l'étude précédente (900 enregistrements de 2 minutes, trois points, sans écoute : un vrai tir y compterait comme une fausse alarme).
- **Une alarme** est une suite de fenêtres au-dessus du seuil dont les débuts sont à 5 secondes ou moins l'un de l'autre. Une personne n'ouvre qu'une fois un tel passage ; compter deux fois le même bruit désavantagerait le chevauchement sans raison.
- **Sans encoder les 30 heures aux nouveaux pas.** Une alarme commence à une fenêtre au-dessus du seuil que rien ne précède au-dessus du seuil dans les 5 secondes d'avant. Comme la grille est posée au hasard sur le son, une fenêtre de la grille de 5 s représente ses voisines décalées. Il suffit donc d'encoder les voisines des fenêtres les mieux notées : chaque fenêtre qui ouvre une alarme compte pour 5 ÷ pas. C'est le calcul habituel de l'indice extrémal par les suites de dépassements (Leadbetter 1983 ; Ferro et Segers 2003). La première fenêtre d'un enregistrement ne compte que pour une.
- **Seuil** de chaque découpage : le plus bas qui ne dépasse jamais **dix alarmes par heure** (mesure principale, débit conseillé par l'étude précédente), puis une par heure.
- **Variante sévère** : chaque fenêtre compte pour une alarme, même si elle en touche une autre.

## La mesure et la règle de décision

- **Gain** : part retrouvée par le découpage moins part retrouvée bout à bout, chacun à son seuil, sur les mêmes mélanges ; moyenne des niveaux, puis des jeux à poids égal.
- **Intervalle à 95 %** : 1 000 tirages avec remise des blocs point × mois (fonds des mélanges et des fausses alarmes ensemble) et des unités d'où viennent les cibles (point, séance, auteur). Il ne dit rien d'autres lieux : trois points seulement.
- **Décision**, séparément pour les tirs et pour les atèles, à dix alarmes par heure :
  - gain du pas de 2,5 s dont la borne basse ne dépasse pas zéro, ou gain inférieur à 5 points : **pas de chevauchement** ;
  - sinon, si la seconde passe à 5 % garde au moins 80 % de ce gain : **seconde passe** ;
  - sinon : **chevauchement partout**.
- Deux comparaisons décident (tirs, atèles) ; tout le reste décrit, sans test.
- **Coût** : nombre de fenêtres à encoder, temps par fenêtre mesuré ici et place des fichiers existants, rapportés au corpus.

## Limites connues d'avance

- Cibles publiques ajoutées par calcul, sans l'écho de notre forêt ; Perch a pu apprendre une partie des sons d'atèles.
- Une seule cible par passage. Une salve de tirs ou une suite de cris, fréquentes en vrai, donnent plusieurs chances : le gain du chevauchement y serait plus petit.
- Les 3 secondes d'atèle n'ont été vérifiées par personne ; un cri peut être plus court que le morceau.
- Trente heures de fond : à une alarme par heure, le seuil tient à trente alarmes.

## Références

- Leadbetter, M. R. (1983). Extremes and local dependence in stationary sequences. *Zeitschrift für Wahrscheinlichkeitstheorie und verwandte Gebiete* 65, 291-306.
- Ferro, C. A. T. et Segers, J. (2003). Inference for clusters of extreme values. *Journal of the Royal Statistical Society B* 65, 545-556.

## Changements après les premiers résultats

Le texte ci-dessus est celui d'avant les mesures. Les mélanges, les découpages, les débits et la règle de décision n'ont pas changé.

- 2 janvier 2027, après un premier calcul : les fausses alarmes de tirs se suivent plus que prévu. Avec les voisines de 500 fenêtres du fond (250 au pas de 1 s), le seuil à dix alarmes par heure butait sur la dernière fenêtre connue, dans 13 % des tirages au pas de 2,5 s et presque toujours au pas de 1 s. On est passé à 1 000 et 700 fenêtres pour les tirs, 500 et 250 pour les atèles. Le seuil ne bute plus, sauf dans 0,4 % des tirages ou moins (4 % pour les secondes passes à 1 et 2 %, qui ne décident de rien). Le gain du pas de 2,5 s pour les tirs n'a pas bougé (2,9 points) ; son intervalle est passé de [0,0 ; 4,9] à [0,4 ; 4,9]. La décision est la même avant et après.
- 2 janvier 2027, après relecture : les 30 tirs de savane étaient tirés avec remise comme six unités (arme × distance), alors qu'ils viennent de deux séances d'enregistrement. Ils sont maintenant regroupés par séance, comme dans l'étude d'injection, et la savane seule n'a plus d'intervalle. Les gains ne changent pas ; l'intervalle du pas de 2,5 s pour les tirs passe de [0,4 ; 4,9] à [0,5 ; 4,8]. La durée d'une seconde passe, d'abord sous-estimée (environ 10 heures par cible), est recalculée d'après le temps d'ouverture des fichiers. La décision est la même.
