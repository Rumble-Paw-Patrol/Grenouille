# Robustesse à l'enregistreur : protocole

Écrit le 1er janvier 2027, avant d'encoder le moindre son altéré. Un changement de règle après les premiers résultats se note à la fin, avec sa raison.

## La question

Les modèles changent de note quand l'enregistreur change. On prend des sons publics, on leur fait subir une par une les déformations qu'un enregistreur peut causer, et on compare chaque son à sa version d'origine. Trois cibles : coups de feu, pluie, atèles (genre du kwata).

## Les sons

- Jeux publics déjà rangés, étiquetés par leurs auteurs (dernière version de l'étiquette, intervalle encore valable, douteux exclus). Aucun ne vient de nos sites, et personne du projet ne les a réécoutés.
- Seuls comptent les jeux qui ont au moins dix fichiers de chaque classe. Dans chacun, au plus 30 fichiers avec la cible et 30 sans (18 et 18 pour la pluie, qui a plus de jeux), tirés au hasard (graine fixe) en passant d'un point d'écoute à l'autre, sans regarder aucun score.
- Une seule fenêtre de 5 s par fichier. Tirs et fichiers courts : depuis le début. Pluie, fichiers longs : fenêtre tirée au hasard. Atèles, fichiers longs : la fenêtre la plus forte entre 300 et 5 300 Hz dans les dix premières minutes, parce que l'étiquette vaut pour le fichier entier et que beaucoup de fenêtres sont sans cri. Ce choix ne regarde pas le score : le regarder ferait baisser les scores altérés par simple retour vers la moyenne.
- Les tirs du Vietnam sont recoupés à 3 s comme dans `scripts/signal_tirs/`.

## Les altérations

Chacune est faite à la fréquence d'échantillonnage du fichier, puis arrondie sur 16 bits. Le son passe ensuite à 32 kHz pour Perch 2.0, comme d'habitude.

| Nom | Ce qu'on fait | Ce que cela imite |
|---|---|---|
| niveau −20, −12 dB | volume baissé | micro très dégradé (−20 dB : Turgeon et al. 2017) ; les deux micros de nos Song Meter, réglés à 6 et 18 dB |
| niveau +12 dB | volume monté, coupé à la pleine échelle | gain trop fort |
| écrêtage 6, 20 dB | tout ce qui dépasse le pic moins 6 ou 20 dB est coupé net | saturation |
| retour de 8, 16, 24 kHz | passage à cette fréquence, puis retour | enregistreur réglé plus bas ; sans objet si le fichier est déjà à cette fréquence ou dessous |
| aigus 2 kHz | passe-bas d'ordre 4 | micro étouffé |
| graves 220 Hz, 1 kHz | passe-haut d'ordre 4 | filtre coupe-bas de l'enregistreur |
| MP3, Vorbis | compression puis retour, aux réglages par défaut de la bibliothèque déjà installée, recalage dans le temps | stockage compressé |
| bruit Mini 2 | bruit au hasard, densité de −95 dBFS/√Hz à 200 Hz à −115 à 20 kHz | bruit propre d'un Song Meter Mini 2 |
| bruit AudioMoth | le même, 15 dB plus fort | bruit propre d'un AudioMoth à sensibilité égale |
| bruit égal au fond | même forme, à la puissance médiane du son | un rapport qui ne dépend pas du volume du fichier public |
| décalage 0,5 et 1,25 s | la fenêtre commence plus tard ; pour un fichier court, le son est précédé de silence | position du son dans la fenêtre |

**D'où viennent les bruits.** La densité du Mini 2 est celle de la [notice de Wildlife Acoustics](https://answers.wildlifeacoustics.com/r/en-US/Song-Meter-Mini-2-User-Guide/Acoustic-Microphone-Specifications), au gain de 18 dB et à 48 kHz ; à 6 dB de gain, le bruit et les sons baissent ensemble de 12 dB. Entre les deux points, la densité est prise droite sur une échelle logarithmique. Recoupement : de 200 Hz à 20 kHz, cette droite donne −65 dBFS en tout ; la sensibilité de la notice (+12 dBFS pour 94 dB) moins le rapport signal sur bruit annoncé pour le Song Meter Mini (78 dB A) donne −66. Les 15 dB de l'AudioMoth sont la différence entre ces 78 dB et le rapport annoncé du micro de l'AudioMoth Dev (63 dB A, repris par [CNX Software](https://www.cnx-software.com/2021/07/30/audiomoth-dev-is-a-full-spectrum-acoustic-development-board-based-on-silabs-efm32-mcu/), 2021). Nous n'avons trouvé aucune mesure publiée du bruit propre de l'AudioMoth complet. Le même spectre pour les deux appareils est une hypothèse.

## Les mesures

Deux notes par son : la sortie de Perch 2.0 sans entraînement (coup de feu ; pluie ; la plus haute des six *Ateles*) et la régression logistique sur ses embeddings, apprise sur les autres publications (jeu tenu à l'écart, réglages du banc `scripts/banc_projets/`). Les modèles n'apprennent jamais d'un son altéré.

1. **Écart de note** : note altérée moins note d'origine, fichier par fichier, médiane par jeu et par classe.
2. **Changement d'AP** par jeu, puis moyenne simple des jeux où l'altération a un objet. Les effectifs sont équilibrés exprès : ces AP se comparent entre elles, pas à celles d'autres rapports.
3. **Décisions renversées** : part des fichiers qui changent de côté du seuil. Le seuil laisse passer 5 % des fenêtres négatives des *autres* publications.

Intervalles à 95 % : 10 000 tirages avec remise des points d'écoute, par jeu et par classe ; des fichiers quand une classe a moins de cinq points (intervalle alors trop étroit). Une altération « change l'AP » si p < 0,05 après correction de Holm sur les altérations d'une même cible, pour la sortie de Perch seule ; la logistique est décrite sans test.

**Expliquer un écart entre jeux.** Pour les notes d'origine, on prend l'étendue entre jeux (le plus haut moins le plus bas) de la médiane des positifs, du 95e centile des négatifs, et de l'AP. Une altération « suffit » si l'écart qu'elle cause atteint cette étendue, et « y contribue » s'il en atteint la moitié. C'est un ordre de grandeur : cela ne prouve pas que l'enregistreur est la cause.

Contrôle : les notes d'origine recalculées doivent retrouver le stock (cosinus d'au moins 0,999 pour les fichiers de 5 s au plus, hors Vietnam).

## Limites connues d'avance

- Ces sons ont déjà subi un enregistreur. On ajoute une déformation à une autre ; on ne mesure pas un enregistreur parfait contre un mauvais.
- Une coupure, un bruit ou un décalage se simulent bien ; un vent sur le micro, une membrane mouillée ou un boîtier, non.
- Le volume des fichiers publics n'est pas calibré : le bruit « Mini 2 » n'a pas le même poids relatif dans chaque jeu.
- Perch a appris sur des sources d'ESC-50 et des deux jeux d'atèles.

## Déjà connu

Les AP par jeu des rapports du 11 décembre 2026 et du 1er janvier 2027, et le fait que les seuils de pluie ne se transportent pas. Aucune note sur un son altéré.

## Changements

- **Pluie : 18 fichiers par jeu et par classe au lieu de 30**, décidé le 1er janvier après l'encodage des tirs et avant celui du premier son de pluie. Les tirs ont demandé 11 minutes ; avec cinq jeux à 30, la pluie en aurait demandé 15, plus que les dix minutes permises à un calcul de ce chantier. Les 18 sont les premiers des 30 tirés.
- **Durée** : la machine étant plus chargée que prévu, l'encodage de la pluie a tout de même pris 17 minutes, et celui des atèles 14. Les règles de mesure n'ont pas changé.
- **Relecture, 1er janvier, après les premiers résultats.** Une relecture a trouvé trois manques. Les ajouts ci-dessous ont été écrits avant d'encoder les nouveaux sons, mais en connaissant les résultats des 18 premières altérations et un essai du relecteur sur le témoin et la saturation (sons avec la cible seulement).
  - **Témoin des retours** : un passage à 32 kHz puis retour, la fréquence que Perch reçoit. Fait pour tous les sons, même ceux qui sont déjà plus bas. Les retours de 24, 16 et 8 kHz se lisent contre l'origine et contre ce témoin.
  - **Saturation 6 et 20 dB** : le même écrêtage, puis le volume remonté au pic d'origine. L'écrêtage seul coupe le son et le laisse plus faible, ce qui mélange deux effets ; un enregistreur saturé donne un son déformé et fort. Les deux lignes d'écrêtage restent, avec ce sens-là.
  - **Sons perdus** : la part se compte désormais parmi les sons signalés à l'origine, jeux réunis, avec un intervalle par les mêmes tirages. L'ancienne part, sur tous les sons avec la cible, était abaissée par les jeux où presque rien n'est signalé.
  - **Expliquer un écart entre jeux** : l'effet se lit dans chaque jeu, et plus seulement en moyenne des jeux. Un écart entre deux jeux peut venir d'une altération subie par un seul. Une altération « peut créer un écart aussi grand » si son effet dans un jeu au moins atteint l'étendue ; elle le « comble » si, subie par le seul jeu le plus haut, elle le ramène au niveau du plus bas. Chercher le plus fort de plusieurs jeux choisit en partie le hasard : on dit aussi quand l'intervalle entier dépasse l'étendue.
  - La correction de Holm porte sur toutes les altérations, ajouts et témoin compris.
- **Seconde relecture, 2 janvier, tous les résultats étant connus.** Aucun son n'a été réencodé et aucun chiffre déjà donné n'a changé.
  - **Logistique contre sortie de Perch** : la différence des parts de sons perdus reçoit un intervalle à 95 %, sur les mêmes tirages pour les deux notes. Elle se calcule deux fois : chaque note sur les sons qu'elle signale à l'origine, puis les deux sur les sons que toutes deux signalent. C'est une description décidée après coup, sans correction pour le nombre d'altérations.
  - **Le témoin n'est pas sans perte.** Nous l'avions d'abord décrit comme ne retirant aucune bande utile. C'est inexact pour les fichiers à 44,1 et 48 kHz : le filtre de passage à 32 kHz y est appliqué trois fois au lieu d'une, ce qui affaiblit le haut de la bande (rien jusqu'à 13 kHz, environ −1 dB vers 14 kHz et −6 dB juste sous 16 kHz). Il mesure donc l'effet d'un aller-retour avec ces filtres, et non celui d'un enregistreur réglé à 32 kHz.
- **Troisième relecture, 2 janvier, tous les résultats étant connus.** Aucun son n'a été réencodé et aucun chiffre déjà donné n'a changé.
  - **Qualité du tri des deux notes** : le rapport disait que la logistique ne trie pas mieux, alors que nous n'avions regardé que la variation de son AP. On compare maintenant les deux AP elles-mêmes, puis leurs variations, avec un intervalle à 95 % sur les mêmes tirages. C'est aussi une description décidée après coup, sans correction pour le nombre d'altérations.
- **Contre-expertise, 2 janvier, tous les résultats étant connus.** Aucun son n'a été réencodé ; seuls des intervalles et des p changent, aucun verdict.
  - **Savane à cinq points.** Nous tirions chaque couple arme et distance comme un point d'écoute. Il n'y a que deux séances de tir et trois dates d'orage (`scripts/seuils_projets/points_savane.py`). Ces cinq points sont maintenant tirés entiers, même s'ils sont moins de cinq dans une classe, et la savane seule n'a plus d'intervalle.
  - **Seuil refait par appareil et sons gagnés** : deux contrôles décrits dans le rapport, décidés après coup, sans intervalle.
