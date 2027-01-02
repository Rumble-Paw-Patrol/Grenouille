# Erreurs et étiquettes douteuses de Gunshot, Rain et Kwata : protocole

Écrit le 1er janvier 2027, avant le calcul des scores de cette étude. Tout changement ultérieur se note à la fin, avec sa raison.

## La question

Trois choses : sur quoi les détecteurs se trompent-ils ; quelles étiquettes des jeux publics méritent une réécoute ; combien d'étiquettes fausses suffiraient à changer le classement des modèles. Aucune étiquette n'est changée, et rien ici ne dit ce qu'on entend : seuls des humains écoutent.

## Les données

Les fichiers du banc des projets (`scripts/banc_projets/PROTOCOLE.md`) : jeux publics étiquetés par leurs auteurs, un fichier = une étiquette, fichiers douteux écartés. Un fichier est positif si l'étiquette en vigueur de la cible est sûre (`coup_de_feu`, `pluie`, `kwata`). Aucun son ne vient de nos sites. Seuls les jeux qui ont au moins 10 fichiers de chaque classe sont jugés ; les autres servent à apprendre, et leurs étiquettes ne sont donc pas contrôlées ici.

## Les dix modèles

Trois encodeurs (BirdNET 2.4, Perch 2.0, BirdNET 3.0.1) × trois têtes rapides de familles différentes (`logistic`, `lda_shrunk`, `prototype`), et la sortie de Perch 2.0 sans entraînement qui sert de référence au banc. Une tête n'apprend jamais la publication qu'elle juge, ni un fichier presque identique à un fichier jugé. Score d'un fichier : sa meilleure fenêtre. Perch a pu entendre esc50, iNaturalist et le Tierstimmenarchiv pendant son propre apprentissage, avec leurs étiquettes : sur ces jeux, il contredira moins souvent une étiquette fausse.

## Une étiquette douteuse

Un modèle contredit une étiquette si son score est plus proche de la médiane de la classe opposée que de la médiane de la classe affichée, médianes prises dans le jeu, car les scores n'ont pas la même échelle d'un jeu à l'autre. Un modèle qui, dans un jeu, ne met pas les positifs plus haut que les négatifs n'y a pas de voix. L'étiquette est **douteuse** si tous les modèles qui ont une voix, huit au moins, la contredisent. C'est une variante, avec un vote, de la règle de l'apprentissage confiant (Northcutt, Jiang et Chuang 2021, JAIR 70, 1373-1411), qui n'a qu'un modèle et demande que le score atteigne la moyenne opposée. Cette règle d'origine, employée pour A. blanci (`scripts/reecoutes/suspects.py`), est comptée à côté sous le nom de règle stricte, avec le même vote des dix.

Une étiquette douteuse n'est pas une étiquette fausse : des modèles qui partagent encodeurs et données se trompent ensemble. Chez Northcutt, Athalye et Mueller (2021, NeurIPS, Datasets and Benchmarks, arXiv 2103.14749), 51 % en moyenne des étiquettes signalées étaient jugées fausses par des humains.

Contrôle : 5 % des étiquettes de chaque jeu sont inversées au hasard (200 tirages) ; part retrouvée par la règle. Ces modèles n'ayant rien appris du jeu, leurs scores ne changent pas. Limite : une vraie erreur d'étiquette tombe plus souvent sur un son difficile, et se retrouve alors moins bien.

## Une erreur du détecteur

Détecteur : la tête logistique sur Perch 2.0, celle de l'application. Seuil posé dans chaque jeu, le plus bas qui laisse au plus 10 % de ses négatifs en fausse alerte. Il sert à décrire les erreurs à sévérité égale ; il n'est pas réalisable en vrai, puisqu'il connaît les étiquettes du jeu jugé. Par construction, environ 10 % des négatifs sont des fausses alertes : ce qui se lit est leur répartition entre les sortes de négatifs, pas leur nombre. Les mêmes comptes sont donnés pour Perch sans entraînement. Tout est descriptif, sans test.

## La page de réécoute

Quarante extraits au plus par projet, dans un ordre tiré au hasard :

- jusqu'à 14 étiquettes douteuses ;
- des erreurs du détecteur qui ne sont pas des étiquettes douteuses, jusqu'à 24 avec les précédentes ;
- 16 extraits sans problème, tirés au hasard parmi les fichiers que tous les modèles jugent comme l'étiquette et que le détecteur classe bien : huit positifs, huit négatifs.

Dans les deux premiers groupes, on prend tour à tour dans chaque jeu et chaque classe, du plus net au moins net, trois extraits au plus par point d'écoute. « Net » : le plus petit, sur les dix modèles, des rangs du fichier parmi la classe opposée du même jeu ; c'est donc le modèle le moins convaincu qui décide. Pour les extraits sans problème, on passe d'un jeu à l'autre de la même façon, pour que le jeu ne dise pas la réponse.

Le son est lu sur le disque des projets au moment où la page se fabrique, puis recopié à côté de la page sous un simple numéro, amplifié jusqu'au même niveau maximal. Trois raisons : le nom du fichier d'origine contient l'étiquette ; certains sons sont inaudibles sans amplification ; la page marche disque débranché. Un fichier de plus de 60 secondes est réduit aux 60 secondes qui entourent la fenêtre où la sortie de Perch est la plus haute : répondre « absent » ne dit alors rien du reste du fichier. Ces extraits coupés sont donc comptés à part, hors de la part d'étiquettes contredites, quelle que soit la réponse.

L'étiquette, le groupe et le nom du fichier sont brouillés dans le code source de la page et ne s'affichent qu'après la réponse. Ce brouillage évite de les lire par mégarde ; ce n'est pas un secret, et `liste.csv`, à côté de la page, les donne en clair : ne pas l'ouvrir avant d'avoir répondu. La première réponse est gardée à part. Les extraits sans problème mesurent l'accord de l'auditeur avec des étiquettes que rien ne contredit ; c'est à eux que se compare le taux de contradiction des étiquettes douteuses (`bilan_reecoute.py`).

## Combien d'étiquettes fausses changeraient le classement

Mesure du banc : précision moyenne (AP) par fichier dans chaque jeu, moyennée par publication. Classement des dix modèles ci-dessus ; le banc complet en compare bien plus, et les écarts en tête y seront plus serrés.

1. **Au hasard.** Chaque étiquette est inversée avec une probabilité de 0,5 à 20 %, 200 tirages : part des tirages où le premier change.
2. **Les douteuses.** On inverse toutes les étiquettes douteuses, ce qui donne raison aux modèles : c'est un cas extrême, pas une correction.
3. **Le pire cas.** Pour chaque poursuivant, on inverse une à une les étiquettes qui réduisent le plus son écart avec le premier, jusqu'à ce qu'il passe devant ; d'abord parmi les seules douteuses, puis parmi tous les fichiers. Ce procédé pas à pas ne garantit pas le plus petit nombre : c'est un majorant.

## Limites connues d'avance

- Jeu tenu à l'écart ne veut pas dire Guyane : aucun taux d'ici ne se transpose à nos enregistrements.
- Dans vietnam, la durée sépare les classes ; une réponse peut s'y deviner à la longueur de l'extrait.
- Une étiquette de Kwata porte sur le fichier entier, silences compris, et vient de la fiche de l'auteur, qui a vu l'animal : un son sans cri reconnaissable ne rend pas la fiche fausse.
- La pluie faible n'est étiquetée de façon sûre nulle part, et hardRain n'étiquette que la pluie forte.

## Changements

- 1er janvier 2027, avant d'avoir lu un score des trois projets : la règle « douteuse » demandait d'abord que les dix scores atteignent la moyenne de la classe opposée. Un essai sur des scores inventés a montré qu'elle ne peut presque rien trouver : un vrai positif mal étiqueté n'atteint la moyenne des positifs qu'une fois sur deux environ pour un modèle, donc très rarement pour dix. Le milieu des deux moyennes la remplace ; la règle stricte reste comptée à côté.
- 1er janvier 2027, après avoir vu Kwata, avant d'avoir vu Gunshot et Rain : les moyennes deviennent des médianes, et un modèle qui classe un jeu à l'envers ou au hasard y perd sa voix. La tête `lda_shrunk` sur Perch donne quelques scores énormes : sur iNaturalist, ses deux moyennes étaient égales à 0,001 près et le plus mauvais modèle mettait son veto à toute la liste. La règle stricte garde les moyennes et les dix voix.
- 1er janvier 2027, après relecture et avant toute écoute : l'étiquette était cachée à l'écran mais lisible dans le code source de la page ; elle y est maintenant brouillée. Les extraits et leur ordre n'ont pas changé.
- 1er janvier 2027, après relecture et avant toute écoute : sur un extrait coupé, seul « absent » était retiré du compte. Un fichier étiqueté absent ne pouvait alors compter que s'il contredisait son étiquette, ce qui gonflait la part contredite. Tous les extraits coupés sortent maintenant de la part et sont comptés à côté (13 dans Kwata, aucun ailleurs).
