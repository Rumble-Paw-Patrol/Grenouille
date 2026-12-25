# Sur quoi le détecteur se trompe-t-il ? Protocole

Écrit le 25 décembre 2026, avant le calcul du moindre score et de la moindre mesure de son de cette étude. Avant de l'écrire, ont été regardés : le nombre d'extraits par campagne, les étiquettes, la durée des tracés et les commentaires d'écoute. Tout changement ultérieur se note à la fin, avec sa raison.

## Données

Extraits de 30 secondes de lot1 et lot2 (points d'écoute d'entraînement de `partition_v1.csv`), dernière version de chaque écoute. Positif : un intervalle encore valable d'A. blanci sûr (`blanci` ou `blanci_chorus`). Un « A. blanci ? » seul n'est ni positif ni négatif : il est écarté. Le jeu test_v1 n'est pas lu : la base est ouverte à travers une vue qui ne contient que les écoutes des enregistrements de lot1 et lot2. Aucun fichier de `rapports/autonomie-noel/banc/` n'est lu ; les embeddings sont repris des stocks.

## Scores

Tête logistique du kit, sur BirdNET 2.4 et sur Perch 2.0. Une campagne de pose est écartée à la fois ; la tête et son réglage C n'apprennent que les autres. Score d'un extrait : sa meilleure fenêtre.

Seuil : le plus bas qui laisse au plus 10 fausses alertes pour 100 extraits négatifs, choisi sans la campagne jugée, sur des scores hors pli (cinq paquets de points d'écoute) des autres campagnes. Dix, et non cinq, pour avoir assez d'erreurs à décrire. Tout est refait à 5 et à 20 pour voir si les conclusions tiennent.

- Fausse alerte : extrait négatif au-dessus du seuil. « Négatif » veut dire que l'écoute n'a rien tracé de sûr : une fausse alerte peut être un chant que l'oreille a manqué.
- Chant manqué : extrait positif au seuil ou en dessous.

## Causes examinées, fixées d'avance

Fausses alertes, sur tous les extraits négatifs. « Fort » : tiers supérieur des négatifs.

| Cause | Définition |
|---|---|
| `faux_ami` | un tracé « faux ami » encore valable dans l'extrait |
| `contraste` | pic de la bande de l'espèce rapportée à ses voisines, fort (descripteur de `scripts/signal_blanci`) |
| `son_continu` | médiane, sur l'extrait, de la bande de l'espèce rapportée à ses voisines, forte : un son continu dans la bande, comme un insecte |
| `niveau` | niveau médian entre 3 et 7 kHz, fort |
| `eau` | logit « Rain » de Perch 2.0, moyenne de l'extrait, fort |
| `insectes` | plus haut des logits « Insect » et « Cricket », moyenne, fort |
| `grenouilles` | logit « Frog », maximum, fort |
| `oiseaux` | logit « Chirp_and_tweet », maximum, fort |
| `heure_de_pic` | 7 h à 9 h ou 15 h à 17 h, heure locale |
| `lieu_habite` | un extrait positif au même point d'écoute |

Chants manqués, sur tous les extraits positifs. « Faible » et « fort » : moitié inférieure et moitié supérieure des positifs.

| Cause | Définition |
|---|---|
| `chant_faible` | relief du chant faible : pic de la bande pendant les tracés, au-dessus du niveau médian de l'extrait |
| `chant_couvert` | contraste avec les bandes voisines pendant les tracés, faible |
| `fond_fort` | niveau médian entre 3 et 7 kHz, fort |
| `peu_de_chant` | au plus 2 secondes tracées en tout |
| `un_seul_appel` | un seul tracé, de 0,6 seconde au plus |
| `choeur` | un tracé « A. blanci, plusieurs » |
| `faux_ami` | un tracé « faux ami » dans le même extrait |
| `autre_piste` | relief du chant plus fort d'au moins 3 dB sur l'autre piste du fichier |
| `hors_pic` | hors de 7 h à 9 h et de 15 h à 17 h |
| `qualite_c` | un tracé de qualité C |

La position du chant dans la fenêtre se regarde à part, fenêtre par fenêtre, sur celles qui contiennent un seul tracé court : corrélation de rang entre le score, centré par extrait, et la distance au milieu de la fenêtre.

## Mesure

Pour chaque cause : part d'erreurs avec la cause, moins part d'erreurs sans elle, comparées dans une même campagne puis réunies (poids de Mantel et Haenszel 1959). Sans cela, une différence entre campagnes passerait pour un effet de la cause. Intervalle à 95 % et p par 10 000 tirages avec remise des points d'écoute (et des jours pour les stations de 2023), fonction du banc. Correction de Holm sur les dix causes, par encodeur et par type d'erreur. Une cause présente, ou absente, dans moins de cinq extraits n'est pas testée.

Une mesure sans seuil accompagne chaque cause : la même différence, sur le rang de l'extrait parmi les négatifs de sa campagne (0 à 1). Elle décrit, elle n'est pas testée.

**Cause commune aux deux encodeurs** : même sens et p corrigée sous 0,05 pour les deux. Sinon, la cause est « non démontrée » en commun, ce qui ne veut pas dire absente. Pour le partage des erreurs elles-mêmes : nombre d'extraits ratés par les deux, comparé au nombre attendu si les erreurs tombaient indépendamment dans chaque campagne.

## Limites connues d'avance

- Les causes se recouvrent entre elles : une association n'est pas une cause prouvée.
- Les logits de Perch 2.0 n'ont pas été vérifiés à l'oreille sur ces extraits. « Rain » suit aussi l'eau courante et le bruit continu. Ils viennent du même réseau que l'un des deux encodeurs.
- Trois stations de 2023 sont chacune un seul point d'écoute : leur variation d'un lieu à l'autre est inconnue.

## Changements

- 25 décembre 2026, avant tout score lu : le réglage C de la tête se choisit une seule fois par campagne écartée, sur les autres campagnes, et les cinq têtes internes qui servent au seuil le reprennent. Le choisir à nouveau dans chacune demandait plus de 10 minutes par encodeur sur une machine chargée. La campagne jugée n'intervient toujours ni dans C ni dans le seuil.
- 25 décembre 2026, après les résultats : `descriptif.csv` compte les erreurs par campagne, par tranche horaire et pour quatre couples de causes. Il sert à lire les résultats, sans test ni correction ; rien n'y est démontré.
- 25 décembre 2026, après les résultats, sur remarque d'une relecture : quand un des deux groupes comparés n'a aucune erreur (ou que des erreurs), le tirage avec remise n'y fait rien varier, et la p sort trop petite. Elle est remplacée par une p exacte (la cause est répartie au hasard dans chaque campagne, loi hypergéométrique) et l'intervalle est laissé vide. La règle vaut pour toutes les causes et tous les seuils. Deux résultats perdent leur « démontré » au seuil principal : « plusieurs chanteurs » pour les deux encodeurs, et « qualité C » pour BirdNET 2.4 (p corrigée de 0,048 à 0,054), car la correction de Holm dépend de l'ensemble des dix p. La p exacte est aussi donnée pour toutes les causes, comme contrôle ; elle prend les extraits d'un même point d'écoute comme indépendants, donc elle ne remplace pas le tirage avec remise.
- 25 décembre 2026, après les résultats, sur remarque d'une seconde relecture : 200 000 tirages avec remise au lieu de 10 000 (20 paquets de 10 000, une graine par paquet, le premier étant celui d'avant). Avec 10 000, une p corrigée proche de 0,05 changeait de côté selon la graine. Deux « démontré pour un seul encodeur » deviennent « non démontré » : « qualité C » pour Perch 2.0 à la cible de 10 (p corrigée de 0,047 à 0,056) et « contraste » pour BirdNET 2.4 à la cible de 5 (de 0,045 à 0,052). Aucun autre verdict ne change, à aucune cible. Un second jeu de 200 000 tirages, avec d'autres graines, donne les mêmes verdicts partout. Au choix principal, la qualité C n'est donc plus démontrée pour aucun des deux encodeurs, ce qui remplace la phrase du point précédent.
