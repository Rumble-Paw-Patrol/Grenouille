# Le traitement du signal aide-t-il à détecter A. blanci ?

Étude du 25 décembre 2026. Les règles ont été écrites avant les résultats, dans `scripts/signal_blanci/PROTOCOLE.md`.

## La réponse

**Non, pas de façon démontrée sur nos enregistrements. Le module peut rester en option dans le kit, mais rien ne justifie de le mettre par défaut dans la chaîne.**

- **Seul**, il fait mieux que le hasard, mais nettement moins bien que la tête : 0,52 de précision moyenne pour les sept mesures réunies, contre 0,76 pour la tête sur BirdNET 2.4 et 0,24 au hasard.
- **En amont**, comme porte qui écarte le son inutile, aucun des réglages essayés ne convient : plus une porte écarte de son, plus elle perd de chants. La plus efficace, le contraste, écarte 35 % des heures en perdant 5 des 69 extraits positifs, ou 59 % des heures en en perdant 13, selon la sévérité choisie.
- **En parallèle** de la tête, aucun mélange n'apporte un gain démontré. Le meilleur ajoute 0,02 avec BirdNET 2.4, dans la marge d'erreur, et perd 0,07 avec Perch 2.0.

Un petit gain reste possible : avec 69 extraits positifs, l'étude ne voit de façon fiable que les gros écarts. Deux traitements n'ont pas été jugés, parce qu'ils demandent de réencoder le son : le filtre passe-bande et le débruitage avant l'encodeur.

## Ce que l'on appelle « traitement du signal »

Un encodeur est un réseau déjà entraîné qui transforme le son en une liste de nombres. Une tête est le petit modèle qui lit ces nombres et répond « A. blanci » ou non. Le traitement du signal, lui, n'apprend rien : il mesure directement le son avec des règles écrites à la main, tirées de ce que l'on sait du chant. Une note d'A. blanci dure environ 0,1 seconde, se place entre 4,4 et 5,5 kHz, et revient toutes les 1,2 à 1,9 seconde.

Il peut servir à trois endroits : seul, en amont de l'encodeur pour écarter le son inutile, ou en parallèle de la tête pour compléter son avis.

## Ce qui existait déjà, et ce qui manquait

La fiche du tableau de bord annonce un module « à créer ». Il existe en grande partie, dans `kit/heads/signal_processing.py`.

| Demandé par la fiche | Dans le kit ? |
|---|---|
| Filtre passe-bande | oui, avant l'encodeur, coupé par défaut (décision n° 90) |
| Débruitage spectral | oui, avant l'encodeur, coupé par défaut (n° 90) |
| Tri par l'énergie | oui, sous forme de portes sur des fenêtres de 3 secondes (n° 90 et 103) |
| Placement en amont, en parallèle ou en aval | oui, au choix (n° 95 et 103) |
| Log-mel, une image du son en décibels | non, mais les encodeurs fabriquent déjà leur propre image du son |
| PCEN, une image du son qui efface les bruits continus | non |
| Seuil à hystérésis, c'est-à-dire un seuil pour le début d'une note et un autre, plus bas, pour sa fin | non |
| Fenêtres candidates : ne garder que les moments les plus prometteurs | non |

Le kit compte aussi les notes et mesure leur rythme (n° 175 et 178), et repère les détections isolées et les trous dans une série (n° 102). Les trois briques absentes qui pouvaient aider (PCEN, hystérésis, fenêtres candidates) ont été écrites et testées pour cette étude, hors du kit. Une quatrième a été ajoutée : la périodicité, qui mesure si un son revient au rythme d'A. blanci.

## La méthode

- **Données** : les 403 extraits de 30 secondes de lot1 et lot2, dont 69 positifs sur 21 points d'écoute (dernière version de chaque écoute, intervalle encore valable, A. blanci sûr). Ce sont ceux du banc encodeurs × têtes. Le jeu test_v1 n'a pas été lu.
- **Épreuve** : on apprend et on règle sur deux forêts, on juge sur la troisième, et l'on tourne entre le continuum de Kaw, Molokoï et Mataroni. Écarter des lieux entiers évite un résultat trop flatteur (Roberts et al. 2017).
- **Mesure** : la précision moyenne, entre 0 et 1. Elle vaut 1 quand tous les extraits positifs sont classés avant les autres. Elle est calculée par forêt, puis moyennée.
- **Marge d'erreur** : intervalle à 95 % par 10 000 tirages avec remise des points d'écoute. Les quatre comparaisons à la tête sont corrigées par la méthode de Holm, parce que comparer plusieurs fois augmente le risque de voir un gain par hasard.
- **Mesures du son** : sept descripteurs, tous fixés d'avance, sans chercher le meilleur réglage.

## 1. Le signal seul

![Précision moyenne de chaque méthode](traitement-du-signal-blanci/ap.png)

Les sept mesures réunies atteignent 0,52 (intervalle de 0,38 à 0,68). L'écart avec la tête est de − 0,24 (intervalle de − 0,33 à − 0,11) ; il n'était pas dans les quatre comparaisons annoncées et a été calculé après coup, mais il est net. La meilleure mesure isolée, le contraste entre la bande du chant et ses voisines, atteint 0,48. PCEN obtient 0,41, sans avantage visible sur le contraste.

La forêt compte beaucoup. À Mataroni, le contraste ne donne que 0,24, pour 0,14 au hasard. Le contraste médian des extraits sans A. blanci y est de 8,1 dB, contre 3,3 dB dans le continuum de Kaw : d'autres sons occupent la même bande. Une règle sur l'énergie ne sait pas les distinguer d'A. blanci.

## 2. Une porte en amont

La règle fixée d'avance demandait deux choses à une porte réglée pour garder 95 % des positifs : en perdre au plus 5 % dans chacune des trois forêts, et écarter au moins la moitié des heures. **Aucune ne remplit les deux.**

![Portes réglées pour garder 95 % des positifs](traitement-du-signal-blanci/portes.png)

Quatre sévérités étaient prévues : le seuil est réglé pour garder 100, 95, 90 ou 80 % des positifs des deux autres forêts. Chaque case donne la part des heures écartées, puis le nombre d'extraits positifs perdus sur 69 (dernière version de chaque écoute, intervalle encore valable, A. blanci sûr).

| Porte | Garder 100 % | Garder 95 % | Garder 90 % | Garder 80 % |
|---|---|---|---|---|
| Contraste avec les bandes voisines | 16 % ; 1 | 35 % ; 5 | 41 % ; 8 | 59 % ; 13 |
| Pic après PCEN | 10 % ; 1 | 24 % ; 4 | 35 % ; 6 | 48 % ; 14 |
| Pic d'énergie, 3-7 kHz | 21 % ; 1 | 27 % ; 6 | 31 % ; 10 | 35 % ; 16 |
| Les sept mesures réunies | 0 % ; 0 | 3 % ; 0 | 12 % ; 4 | 40 % ; 10 |
| Périodicité | 4 % ; 1 | 7 % ; 4 | 13 % ; 7 | 33 % ; 15 |
| Notes à deux seuils | 0 % ; 0 | 7 % ; 5 | 7 % ; 5 | 33 % ; 9 |
| Nombre de notes | 0 % ; 0 | 0 % ; 0 | 0 % ; 0 | 0 % ; 0 |
| Rythme | 0 % ; 0 | 0 % ; 0 | 0 % ; 0 | 0 % ; 0 |

Une seule case dépasse la moitié des heures : le contraste réglé à 80 %, avec 59 % (intervalle de 49 à 67 %). Elle perd 13 extraits positifs sur 69, dont 8 sur 25 dans le continuum de Kaw. Les autres réglages ne sauvent donc aucune porte. Ce tableau montre l'échange à faire entre temps gagné et chants perdus ; y choisir après coup la meilleure case donnerait un résultat trop flatteur.

Le seuil réglé sur deux forêts voyage mal vers la troisième. À 95 %, la porte « contraste » écarte 55 % des heures dans le continuum de Kaw mais y perd 4 positifs sur 25, et n'écarte que 3 % des heures à Mataroni. Les heures sont estimées à partir des extraits, tirés au hasard par lieu, saison et tranche horaire. Elles représentent 1 505 heures sur les 1 800 des points d'écoute d'apprentissage, soit 84 %, de 5 h à 20 h ; les nuits n'y sont pas. Il manque la campagne de Mataroni de mai 2026 (95 heures), dont aucun extrait n'a été écouté dans ces deux lots, et 200 heures de saisons ou de tranches horaires sans extrait.

« 0 perdu sur 69 » ne veut pas dire « aucune perte ». Les extraits d'un même point se ressemblent, et ces 69 extraits valent à peu près 6,7 points d'écoute indépendants (formule de l'effectif efficace de Kish 1965, appliquée ici au nombre de positifs par point). Avec si peu de lieux, une perte réelle d'environ un tiers pourrait encore passer inaperçue. C'est un ordre de grandeur : la perte qui laisserait encore 5 chances sur 100 de ne rien voir est 1 − 0,05^(1/6,7) = 36 %. Le raccourci « 3 divisé par l'effectif » de Hanley et Lippman-Hand (1983) ne vaut qu'à partir d'une trentaine d'observations ; ici, il donnerait 45 %.

**Les portes déjà dans le kit, à leur seuil par défaut, sont dangereuses pour A. blanci.** Un extrait est perdu quand toutes ses fenêtres positives de 3 secondes sont arrêtées.

| Porte du kit | Fenêtres arrêtées | Extraits positifs perdus |
|---|---|---|
| Énergie, 6 dB | 77 % | 20 sur 69 |
| Contraste, 3 dB | 41 % | 3 sur 69 |
| Au moins une note | 95 % | 45 sur 69 |
| Au moins un intervalle au bon rythme | 99 % | 61 sur 69 |

Elles sont toutes coupées aujourd'hui, et doivent le rester. La porte « contraste » est la moins mauvaise, mais son seuil n'a pas été réglé hors de ces données pour cette espèce : ce résultat ne suffit pas à l'activer.

**Garder les 4 fenêtres les plus prometteuses de chaque extrait** ne marche pas non plus. Choisies par PCEN, elles retrouvent 56 extraits positifs sur 69 ; prises au hasard, elles en retrouvent 61 en moyenne. Les fenêtres se recouvrent, et PCEN en choisit souvent plusieurs autour du même son : elles couvrent 9 secondes différentes, contre 11 au hasard.

**Le gain de temps dépend de l'encodeur ; ce n'est pas lui qui fait rejeter les portes, ce sont les chants perdus.** Le contraste seul demande environ 10 secondes de calcul par heure de son, et les sept mesures réunies environ 40 (chronométrage sur un bruit de synthèse, un seul fil, 15 passages, sans la lecture du fichier). BirdNET 2.4 en demande environ 55 et Perch 2.0 environ 205, d'après la mesure de débit du projet (décision n° 72). En écartant 35 % des heures, le contraste ferait donc gagner environ 10 secondes sur 55 avec BirdNET 2.4, et environ 60 sur 205 avec Perch 2.0. Les sept mesures réunies n'écartent que 3 % des heures au même réglage : elles coûteraient plus qu'elles ne feraient gagner. Les chronométrages viennent de conditions différentes : seul l'ordre de grandeur compte.

## 3. En parallèle de la tête

| Mélange | Écart avec BirdNET 2.4 | Intervalle à 95 % | p corrigée | Écart avec Perch 2.0 |
|---|---|---|---|---|
| Tête + périodicité | + 0,02 | − 0,01 à + 0,04 | 0,22 | − 0,07 |
| Tête derrière une porte | 0,00 | 0,00 à 0,00 | 0,19 | 0,00 |
| Moyenne des rangs, tête et signal | − 0,06 | − 0,15 à 0,00 | 0,19 | − 0,11 |
| Tête + les sept descripteurs | − 0,08 | − 0,18 à + 0,01 | 0,19 | − 0,14 |

La tête seule obtient 0,76 avec BirdNET 2.4 et 0,84 avec Perch 2.0. Aucun écart n'est démontré avec BirdNET 2.4. Avec Perch 2.0, prévu comme simple contrôle et non testé, les trois vrais mélanges font baisser le score.

L'explication la plus probable est que la tête entend déjà ce que ces mesures décrivent. Lui ajouter sept nombres appris sur deux forêts la rend plus sensible aux particularités de ces deux forêts.

## Pourquoi compter les notes marche mal

Cette vérification a été décidée après les résultats ; elle décrit et ne prouve pas. Sur 137 notes tracées une à une (41 extraits, 15 points d'écoute), le compteur du kit n'en accepte que 12 %.

Une note n'est comptée que si elle dure de 0,07 à 0,13 seconde. Le tableau compare deux façons de mesurer cette durée : celle du kit, au-dessus du bruit de fond, et un essai, à 10 dB sous le sommet de la note.

| Hauteur au-dessus du fond | Notes | Extraits | Points d'écoute | Acceptées par le kit | Acceptées à 10 dB sous le sommet |
|---|---|---|---|---|---|
| Moins de 10 dB | 73 | 28 | 13 | 0 | 12 |
| De 10 à 20 dB | 48 | 20 | 7 | 15 (31 %) | 31 (65 %) |
| Plus de 20 dB | 16 | 3 | 1 | 2 (12 %) | 3 (19 %) |
| Toutes | 137 | 41 | 15 | 17 (12 %) | 46 (34 %) |

La faiblesse du chant explique une partie des échecs : plus de la moitié des notes dépassent le fond de moins de 10 dB, et le compteur n'en accepte aucune. Mais elle n'explique pas tout, car les notes les plus fortes sont presque toutes refusées aussi. Le kit les trouve trop longues (0,15 seconde en médiane) et l'essai les trouve trop courtes (0,06 seconde). Ces 16 notes viennent d'un seul point d'écoute, à Molokoï : on ne peut pas dire si c'est une règle générale ou une particularité de ce lieu.

Mesurer la durée à 10 dB sous le sommet aide donc surtout les notes moyennes, et laisse de côté les deux tiers du total. On ne sait pas non plus combien de fausses notes s'ajouteraient.

## Ce que 69 positifs sur 21 points d'écoute permettent de conclure

- **On peut conclure** que ces mesures simples ne remplacent pas la tête, et qu'aucune porte essayée n'est assez sûre et utile à la fois.
- **On ne peut pas conclure** que le traitement du signal n'apporte rien du tout. D'après la simulation du banc, il faut un écart d'environ 0,11 pour le voir quatre fois sur cinq, et un écart de 0,05 n'est vu qu'une fois sur quatre. Ces chiffres valent pour une seule comparaison ; avec la correction de Holm sur quatre, il faut davantage. Un gain de 0,02 est donc invérifiable ici.
- **On ne sait pas** ce qui se passerait dans une quatrième forêt : les intervalles ne parlent que de ces trois-là. Molokoï n'a qu'un point d'écoute, et 16 des 21 points positifs sont à Mataroni.
- Le tableau compare des méthodes entre elles. Il ne prédit pas la précision sur le terrain, car les extraits ont été tirés plus souvent aux heures et aux saisons où A. blanci chante le plus.

## Proposition

1. **Ne pas créer de nouveau module et ne rien activer en amont.** Le module existant reste une option.
2. **Revoir la fusion du rythme prévue pour Blanci.** Ce que nous avons mesuré ne la soutient pas, mais ses colonnes exactes n'ont pas été testées ici : `kit blanci fusion-bench` est fait pour cela, mais pas en l'état. Examiné le 26/12/2026 sur 30 projets fabriqués sans aucun signal, il affiche une fausse amélioration dans 10. Il faut d'abord le corriger, puis découper par forêt.
3. **Si une brique devait entrer dans le kit plus tard**, commencer par la périodicité, en parallèle et coupée par défaut. C'est la seule qui n'a pas fait baisser le score avec BirdNET 2.4, mais elle l'a fait baisser avec Perch 2.0. PCEN, l'hystérésis et les fenêtres candidates n'ont pas montré d'intérêt.
4. **Réétudier un jour la mesure de durée du compteur de notes**, qui sert aussi au rythme. La mesure à 10 dB sous le sommet est une piste, pas une correction prête : elle n'accepte que 34 % des notes tracées et ne règle pas le cas des notes fortes. Il faudra des notes fortes d'autres lieux, et compter les fausses notes ajoutées.
5. **Garder ces mesures pour expliquer** : un spectrogramme avec le contraste et les notes repérées aide à comprendre une détection, même si cela n'améliore pas le score.
6. **Refaire l'étude avec de nouveaux points d'écoute positifs**, surtout dans d'autres forêts. Le passe-bande et le débruitage pourront être jugés le jour où un réencodage des seuls extraits écoutés sera accepté.

## Rejouer

```
uv run --no-sync python scripts/signal_blanci/signal_descripteurs.py     # lit l'audio, disques branchés
uv run --no-sync python scripts/signal_blanci/signal_etude.py --tetes    # scores des têtes
uv run --no-sync python scripts/signal_blanci/signal_etude.py            # mesures et tableaux
uv run --no-sync python scripts/signal_blanci/signal_diagnostic.py       # notes tracées
uv run --no-sync python scripts/signal_blanci/signal_cout.py             # temps de calcul d'une porte
uv run --no-sync python scripts/signal_blanci/signal_figures.py
```

Machine très chargée le 25 décembre 2026, un seul fil : environ 20, 15, 3 et 2 minutes pour les quatre premières. Les deux premières reprennent là où elles se sont arrêtées. Les tableaux sont dans `rapports/autonomie-noel/signal/`, qui n'est pas versionné. La base et les disques sont lus sans être modifiés.

## Références

- Hanley et Lippman-Hand, 1983, *JAMA* 249, 1743-1745 : ce que veut dire « zéro cas observé ».
- Holm, 1979, *Scandinavian Journal of Statistics* 6, 65-70 : corriger plusieurs comparaisons.
- Kish, 1965, *Survey Sampling* : nombre efficace d'observations quand elles se ressemblent.
- Roberts et al., 2017, *Ecography* 40, 913-929 : écarter des blocs entiers quand les données voisines se ressemblent.
- Wang et al., 2017, *ICASSP*, 5670-5674 : PCEN.
