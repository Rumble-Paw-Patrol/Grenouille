# Seuils de Gunshot, Rain et Kwata : protocole

Écrit le 1er janvier 2027, avant tout calcul de ce chantier. Un changement de règle après les premiers résultats se note à la fin, avec sa raison.

## La question

Un modèle donne un score à chaque passage de 5 s. Le seuil dit à partir de quel score un passage est signalé. Aujourd'hui, il est choisi pour qu'au moins 10 passages signalés sur 100 soient justes (80 pour la pluie), **dans des jeux publics où la cible est fréquente**. Quelle règle de seuil tient encore dans un lieu nouveau, où la cible peut être très rare ?

Une règle promet quelque chose : une précision, un nombre de fausses alarmes, un nombre d'extraits à écouter. On mesure l'écart entre la valeur promise et la valeur obtenue dans un jeu que ni le modèle ni le seuil n'ont vu.

## Les données

- **Jeux publics** extraits par `scripts/banc_projets/extraire_projets.py`, étiquetés par leurs auteurs. Personne du projet ne les a réécoutés. Le passage est la fenêtre de 5 s de Perch 2.0. Une publication est écartée à la fois ; hardRain (Brésil et Java) n'en fait qu'une, CoarseSoundNet aussi.
- Un jeu sert à juger les fausses alarmes dès qu'il a 10 fichiers négatifs (htsforest et sauim compris), et le rappel s'il a aussi 10 fichiers positifs.
- **Corpus de Guyane**, sans étiquette : scores de Perch déjà calculés, et embeddings. Le jeu test_v1 d'A. blanci et les points d'écoute de test de la partition sont écartés. On n'y compte que des passages au-dessus d'un seuil : ce n'est ni une présence, ni une fausse alarme. Aucun résultat par site nommé, par date ou par enregistreur ne sort de `rapports/`.

## Les scores

1. **Logistique sur Perch 2.0**, la tête de l'application. Elle apprend sur les autres publications, au plus 1 000 passages par jeu et par classe (`projets.plafonner`). Le seuil se choisit, comme dans le kit, sur des scores hors pli par point d'écoute (5 plis) de ces autres publications ; il s'applique ensuite à la tête apprise sur toutes.
2. **Sortie de Perch 2.0 sans entraînement** : « Gunshot_and_gunfire », « Rain », la plus haute des six *Ateles* (références de `projets.REFERENCES`).

## Le calcul quand la cible est rare

Bayes : précision = π·R / (π·R + (1 − π)·F), où π est la part de passages avec la cible, R la part des cibles signalées (le rappel) et F la part des passages sans cible signalés. R et F se lisent dans chaque classe séparément : ils ne dépendent pas de π. La précision, si.

Fausses alarmes par heure = 720 × F, car une heure contient 720 passages de 5 s qui ne se recouvrent pas.

π est inconnu en Guyane : aucune écoute n'est faite. Les valeurs essayées (1 sur 10, 100, 1 000, 10 000) sont des hypothèses de calcul, pas des estimations.

## Les règles comparées

| Règle | Seuil | Promesse |
|---|---|---|
| A. Actuelle | précision demandée, à la part de positifs du jeu annoté | précision de 0,10 (0,80 pour la pluie) |
| B. Précision corrigée | précision demandée, à une part π supposée | la même précision, à cette part π |
| C. Fausses alarmes fixées | au plus 1, 5 ou 20 par heure dans les autres jeux, mis ensemble | ce nombre par heure |
| C'. Idem, pire jeu | au plus 1, 5 ou 20 par heure dans chacun des autres jeux | au plus ce nombre |
| D. Budget d'écoute | les passages les mieux notés du lieu lui-même, sans étiquette, jusqu'au budget | le nombre d'extraits à écouter |

D demande d'avoir déjà les scores du lieu. Pour la juger aussi quand le seuil est réutilisé, on le fixe sur la moitié des points d'écoute d'un jeu, puis on compte ce qu'il signale sur l'autre moitié (200 partages) ; en Guyane, on le fixe sur tous les sites sauf un et on compte sur celui-là.

## Le jugement

- **Une règle tient** si, dans chaque jeu écarté, la valeur obtenue est entre la moitié et le double de la valeur promise. Le facteur 2 est un choix : au-delà, une heure d'écoute prévue en devient deux. Pour C', seul le dépassement compte.
- Intervalles à 95 % : 1 000 tirages avec remise des points d'écoute, ceux qui ont des positifs à part, dans les jeux qui choisissent le seuil et dans le jeu jugé ; par fichier quand une classe d'un jeu a moins de cinq points (intervalle alors trop étroit). Ils disent ce que donneraient d'autres points des mêmes jeux.
- Un lieu nouveau : l'écart type, entre publications, du logarithme du rapport obtenu sur promis donne un intervalle de prédiction (loi de Student, n − 1 degrés de liberté, terme 1 + 1/n). Il n'est écrit qu'à partir de trois publications.
- Aucun test, aucune correction : on décrit une taille d'écart. Aucun seuil n'est choisi pour son résultat sur le jeu jugé.

## Limites connues d'avance

- Dans les fichiers longs de Kwata, tout passage d'un fichier positif est compté positif, même silencieux : le rappel par passage y est trop bas. Le rappel par fichier est donné à côté.
- Les clips de Gunshot durent 2 à 7 s, complétés par du silence ; une heure de clips n'est pas une heure de forêt.
- Les négatifs publics ont souvent été choisis difficiles ou faciles par leurs auteurs. Leur taux de fausses alarmes n'est pas celui d'un enregistrement continu.
- Perch a appris sur les sources d'esc50 et des deux jeux notés de Kwata.

## Déjà connu

Les AP du 11 décembre (`documentation/tirs-pluie-kwata/comparaison/`), les seuils rangés dans les bases avec leur rappel et leur précision, et les taux de 47, 56 et 63 passages signalés à tort sur 100 que montre l'application. Aucun taux à un seuil venu d'un autre jeu.

## Changements après les premiers résultats

- **Une précision visée est un minimum.** Le texte ci-dessus la jugeait dans les deux sens. Pour A et B, seule compte une précision sous la moitié de la valeur promise. Cela avantage A et B ; le rapport donne ce compte.
- **Ajout : la tête en service en Guyane.** Pour savoir ce que signalerait là-bas la tête de l'application avec chaque règle, la logistique est réapprise sur tous les jeux, sans plafond, avec des scores hors pli (`scores.en_service`). Contrôle : la règle A redonne presque le seuil en service.
- **Unité des mesures de Guyane, corrigée à la relecture.** Les modèles de l'application y notent une fenêtre de 5 s toutes les 2,5 s : elles se recouvrent, et 720 × part des fenêtres signalées ne comptait pas des passages distincts. On compte maintenant des extraits de 5 s, 720 par heure, signalés si l'une de leurs fenêtres l'est, comme la règle par extrait du kit (`mesurer.guyane`, `mesurer.proposition`). Les fenêtres de Perch sans entraînement ne se recouvrent pas : rien n'y change. Dans les jeux publics, promesse et résultat restent comptés en fenêtres, pour 720 fenêtres.
- **Réglage de la pluie, ramené de 0,7 à 0,14 à la relecture.** La raison donnée pour 0,7 supposait que le nombre de fausses alarmes promis serait tenu en Guyane, ce que les mesures contredisent.
- **Budget compté en extraits de 15 s, corrigé à la relecture.** `seuil_budget.py` réunissait les passages signalés voisins en un extrait sans limite de longueur : sur un petit lot, tout pouvait être signalé sans dépasser 100 extraits. Un extrait est maintenant une tranche fixe de 15 s, et les raretés supposées se comptent en extraits. Les mesures de la règle D sur les jeux publics et en Guyane comptaient déjà des passages : elles ne changent pas.
- **Lignes incomplètes refusées, corrigé à la relecture.** `seuil_budget.py` retirait sans le dire les passages notés dont le nom d'enregistrement ou le début était vide. Il s'arrête maintenant et donne leur nombre. Aucun chiffre du rapport ne change : les fichiers mesurés n'ont pas de ligne incomplète.
- **L'intervalle de prédiction pour un lieu nouveau ne sert presque jamais** : une publication sans aucune fausse alarme rend le logarithme impossible. Le rapport donne l'étendue observée.
- **Savane à cinq points, corrigé le 2 janvier, tous les résultats étant connus.** Le tirage avec remise prenait chaque couple arme et distance, et chaque fichier d'orage, pour un point d'écoute. Il n'y a que deux séances de tir et trois dates d'orage (`points_savane.py`). Elles sont tirées entières, et la savane seule n'a plus d'intervalle. Les intervalles du Belize, d'Albufera et du Vietnam bougent un peu, parce que leur seuil se règle en partie sur la savane. Aucune valeur centrale ne change. Une limite reste : les plis qui règlent la tête suivent encore les noms de la base.
