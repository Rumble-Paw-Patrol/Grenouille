# Le traitement du signal aide-t-il à détecter A. blanci ? Protocole

Écrit le 25 décembre 2026, avant le calcul du moindre descripteur et du moindre score de cette étude. Si une règle change ensuite, le changement se note à la fin de ce fichier, avec sa date et sa raison.

## Ce qui était déjà connu

Un rapport de septembre 2026 (`baselines.md`) donnait déjà des descripteurs simples entre 0,35 et 0,53 de précision moyenne par fenêtre de 3 secondes, pour 0,23 au hasard. Il portait sur d'autres écoutes, presque toutes de Mataroni, et il ne jugeait ni une autre forêt, ni l'apport à une tête. Aucun résultat du banc encodeurs × têtes en cours n'a été lu.

## Les données et le découpage

Ce sont ceux de `scripts/banc_blanci/PROTOCOLE.md` : 403 extraits de 30 secondes de lot1 et lot2, dont 69 positifs sur 21 points d'écoute (dernière version de chaque écoute, intervalle encore valable, A. blanci sûr : `blanci` ou `blanci_chorus`). Une forêt est écartée à la fois : continuum de Kaw, Molokoï, Mataroni. Le jeu test_v1 n'est lu par aucun script de cette étude. Les plans secondaires du banc (campagne, point d'écoute) ne sont pas refaits.

L'audio lu est celui des 403 extraits, sur la piste que `detecteur.yaml` désigne, en lecture seule.

## La mesure

La mesure principale est la précision moyenne (AP) par extrait, calculée dans chaque forêt écartée, puis moyennée à poids égal. L'intervalle à 95 % vient de 10 000 tirages avec remise des points d'écoute (fonction du banc, qui tire aussi les jours des stations de 2023). Un écart entre deux méthodes se calcule sur les mêmes tirages.

## Les descripteurs, tous fixés d'avance

Le son est ramené à 24 kHz et découpé en trames de 21 ms, une toutes les 10,7 ms, comme dans `kit/heads/baselines.py`. Chaque descripteur est un seul nombre par extrait de 30 secondes. Aucun réglage n'est cherché.

| Nom | Ce qu'il mesure | Existe dans le kit ? |
|---|---|---|
| `energie` | le plus fort pic d'énergie entre 3 et 7 kHz, au-dessus du niveau médian de l'extrait (dB) | oui, sur la bande de la note |
| `contraste` | le même pic, dans la bande de la note (4,4-5,5 kHz) rapportée aux bandes voisines | oui |
| `pcen` | le plus fort pic dans la bande de la note après PCEN (réglages de Wang et al. 2017, donnés pour de la parole et des filtres mel, repris ici sur un spectrogramme ordinaire : constante de temps 0,4 s, gain 0,98, biais 2, puissance 0,5) | non |
| `notes` | nombre de sons de 0,07 à 0,13 s dans la bande (médiane + 4 écarts absolus médians) | oui |
| `notes_hysteresis` | nombre de sons de 0,05 à 0,20 s sur la courbe PCEN, avec deux seuils : début à médiane + 6 écarts absolus médians, fin à médiane + 2 | non |
| `rythme` | nombre d'intervalles de 1,2 à 1,906 s entre deux notes (départagés par le nombre de notes) | oui |
| `periodicite` | autocorrélation de la courbe PCEN : maximum entre 1,2 et 1,906 s de décalage, moins la médiane entre 0,3 et 3 s | non |

Une huitième variante, `signal_appris`, est une régression logistique (C = 1, classes équilibrées, descripteurs centrés-réduits sur l'apprentissage) sur les sept descripteurs, apprise sur les deux autres forêts.

## Question 1 : le signal seul

AP des huit variantes, à côté du hasard (part de positifs) et de la tête. Ce tableau décrit : le meilleur des huit doit une part de son rang à la chance.

## Question 2 : une porte en amont

- Porte par extrait. Pour chaque variante, le seuil est réglé sur les deux autres forêts pour y garder 100, 95, 90 ou 80 % des extraits positifs, puis appliqué à la forêt écartée. Pour `signal_appris`, ce réglage se fait sur des scores hors pli de l'apprentissage. On mesure la part des positifs perdus et la part des extraits écartés.
- Heures de corpus. Les extraits ont été tirés au hasard par strates, sans aucun score. Chaque extrait compte donc pour les heures d'enregistrement de sa strate (campagne × tranche horaire, et période en 2023), dans les points d'écoute d'apprentissage. Les nuits, hors du tirage, ne sont pas couvertes.
- Portes déjà dans le kit. Les quatre portes existantes, à leur seuil par défaut, jugent des fenêtres de 3 secondes ; un extrait positif est perdu si toutes ses fenêtres positives sont arrêtées.
- Fenêtres candidates. Dans chaque extrait, on ne garde que les 4 fenêtres au plus fort pic PCEN. On compare au hasard (4 fenêtres tirées au sort), parce qu'un chant qui remplit l'extrait est retrouvé par n'importe quelles fenêtres.

## Question 3 : en parallèle d'une tête

La tête est la régression logistique du kit sur BirdNET 2.4, la tête en service, calculée ici avec la fonction du banc. Perch 2.0 sert de contrôle, sans test. Les scores de la tête qui servent à apprendre la fusion sont hors pli (cinq paquets de points d'écoute dans l'apprentissage).

Quatre comparaisons à la tête seule, corrigées ensemble par la méthode de Holm (α = 0,05) :

1. `fusion_tout` : régression logistique (C = 1) sur le score de la tête et les sept descripteurs ;
2. `fusion_rythme` : la même, sur le score de la tête et `periodicite` seulement ;
3. `fusion_rangs` : moyenne des rangs de la tête et de `signal_appris`, dans la forêt notée ;
4. `porte_95` : la tête, avec les extraits arrêtés par `signal_appris` (seuil gardant 95 % des positifs des autres forêts) classés derniers.

## La règle de décision

- En parallèle : le module entre dans la chaîne par défaut seulement si une fusion gagne en AP après correction de Holm.
- En amont : une porte entre dans la chaîne par défaut seulement si, réglée à 95 %, elle perd au plus 5 % des positifs dans chacune des trois forêts et écarte au moins la moitié des heures.
- Sinon, le module reste en option. « Pas de gain démontré » ne veut pas dire « gain nul » : la simulation du banc (`puissance.py`) montre qu'il faut un écart d'AP d'environ 0,11 pour le voir quatre fois sur cinq, et qu'un écart de 0,05 n'est vu qu'une fois sur quatre (une seule comparaison, sans correction de Holm).

## Ce que l'étude ne mesure pas

Le passe-bande et le débruitage avant l'encodeur demandent de réencoder le son : ils ne sont pas jugés. Le log-mel est la représentation que les encodeurs calculent déjà eux-mêmes ; ici, l'échelle en décibels de `energie` et `contraste` en tient lieu, face à PCEN.

## Changements après les premiers résultats

Les descripteurs, les seuils, les comparaisons et la règle de décision n'ont pas changé.

- 25 décembre 2026, avant tout résultat lu : l'énergie et le contraste des fenêtres de 3 secondes se calculent sur le spectrogramme de l'extrait, et leurs notes se comptent sur les notes de l'extrait, au lieu de tout refaire fenêtre par fenêtre. La machine était trop chargée pour le premier calcul. Un test vérifie que l'énergie et le contraste restent à moins de 0,5 dB de ceux du kit. Dans le kit, les notes se cherchent sur l'enregistrement de 2 minutes ; ici, sur 30 secondes.
- 25 décembre 2026, après les résultats : `signal_diagnostic.py` cherche pourquoi le compteur de notes du kit en rate autant. C'est une description, décidée après coup ; elle n'entre pas dans la décision.
- 25 décembre 2026, après les résultats, à la relecture : la dernière phrase de la règle de décision disait qu'un écart d'AP « sous environ 0,11 échappe le plus souvent ». C'était une mauvaise lecture de la simulation du banc : 0,11 est l'écart vu quatre fois sur cinq. La phrase est corrigée ; la règle elle-même ne change pas.
- 25 décembre 2026, après les résultats : deux calculs descriptifs ajoutés, hors de la décision. `signal_etude.py` écrit l'écart entre le signal seul et la tête (`apres_coup.csv`), et `signal_cout.py` chronomètre le contraste seul et les sept descripteurs. Le total des heures d'apprentissage et la campagne sans extrait écouté (Mataroni, mai 2026) sont aussi écrits dans `resume.json`.
