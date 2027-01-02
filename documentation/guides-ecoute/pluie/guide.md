# Écouter la pluie : guide en deux pages

Pour les 50 premiers extraits de la file de la pluie. Les règles viennent du [protocole](../../tirs-pluie-kwata/protocole.md), version 2 ; en cas de désaccord, c'est lui qui compte. Au casque, sans le filtre « Bande seule », vue de 0 à 10 kHz, dans l'ordre de la file, sans rien sauter.

**La question : entend-on de l'eau tomber ?** Oui, si l'on entend des gouttes frapper les feuilles, le sol ou le boîtier, que la pluie tombe encore ou que les arbres s'égouttent. On trace tout ce qu'on entend dans l'extrait entier, à la seconde près, avec un nouvel intervalle si la force change pendant plus de 10 secondes.

## Ce qui se note « pluie »

| Ce qu'on entend | Étiquette | Qualité |
|---|---|---|
| Pluie forte : un voile continu, les gouttes ne se séparent plus | `pluie` | `forte` |
| Pluie moyenne : un voile continu, des gouttes se séparent par moments | `pluie` | `moderee` |
| Pluie fine : des gouttes séparées, nombreuses, sans voile | `pluie` | `faible` |
| Égouttement des arbres : des gouttes isolées, sans pluie apparente | `pluie` | `egout` |
| Pluie fine ou égouttement, impossible à dire | `pluie` | `indecis` |
| Rumeur lointaine, sans goutte audible | `pluie douteuse` | `rumeur` |
| Son étouffé ou gargouillis, sans pluie audible | `pluie douteuse` | `mouille` |

La force se juge sur la pluie, pas sur ce qu'elle couvre. Sous le vent ou un chœur, une pluie audible reste `pluie`.

**Même micro, même jour, même échelle de couleur, en Amazonie.** La pluie remplit d'abord le bas de l'image, sous 3 kHz ; les traits verticaux sont des chocs brefs. Les bandes horizontales du son sans pluie, entre 3 et 6 kHz, ne sont pas de la pluie.

![Sans pluie, pluie légère et pluie forte, au même micro](pluie-meme-micro.png)

**D'autres pluies.** Le cas difficile est une pluie que Perch reconnaît mal. Son image ressemble à celle de la pluie forte, mais le fichier est bien plus calme (−68 dB contre −16) : l'image montre surtout un souffle, avec deux chocs brefs en haut. L'oreille tranche, pas l'image.

![Pluie forte, pluie ordinaire, pluie difficile, pluie et vent](pluie-autres-cas.png)

**Aucun exemple d'égouttement.** Aucun jeu public dont nous avons le son n'a cette étiquette. Les gouttes de la page suivante viennent du web, sans rien qui parle de forêt ni d'averse : elles montrent seulement à quoi ressemblent des gouttes, d'après leur auteur. De même, aucun jeu ne distingue pluie fine et pluie moyenne, sauf un seul fichier « pluie légère », ci-dessus.

## D'où viennent ces images

Sons publics, aucun de Guyane ; **étiquettes des auteurs, non réécoutées ici**, donc parfois fausses. Exemple ordinaire : dans sa classe (de 22 à 1 421 fichiers), celui dont la réponse « Rain » de Perch 2.0 est la plus proche de la médiane. Exemple difficile : le plus proche du 10e centile pour la pluie, du 90e pour le reste. Un lieu déjà montré n'est pas repris : on passe alors au fichier suivant. Gouttes : seulement les sons dont le titre d'origine parle de gouttes. Les trois sons du même micro sont les seuls de leur jeu. Dix secondes prises au milieu du fichier ; blanc réglé sur le son le plus fort au-dessus de 500 Hz. Niveau : entre 0,5 et 10 kHz, sous la pleine échelle ; il se compare mal d'un enregistreur à l'autre, car leur gain diffère. Liste des fichiers : [choix.csv](choix.csv) ; programme : `scripts/guides_ecoute/pluie.py`. Articles : Xavier et al. 2024, doi 10.1029/2024GL108210 ; Metcalf et al. 2020, doi 10.1016/j.ecolind.2019.105793 ; Çoban et al. 2022, doi 10.5281/zenodo.6824272 ; Piczak 2015, doi 10.1145/2733373.2806390. Images dérivées des sons ; source et licence sous chaque image ([CC BY 4.0](https://creativecommons.org/licenses/by/4.0/deed.fr)). Le recueil ESC-50 est réservé à un usage non commercial ; seuls des sons dont l'auteur a choisi CC0 ou CC BY y ont été pris.

## Ce qui n'est pas de la pluie

Étiquette « faux ami », avec un seul code en commentaire de l'intervalle.

| Son | Comment le reconnaître | Code |
|---|---|---|
| Vent | un souffle grave qui enfle et retombe en quelques secondes ; les feuilles bruissent, rien ne frappe | `vent` |
| Ruisseau | un souffle constant, sans grain, le même d'un enregistrement à l'autre ; écrire en plus « crique 1 » (audible) ou « crique 2 » (couvre tout) en commentaire de l'extrait | `crique` |
| Insectes | une stridulation, des bandes horizontales ; un vol près du micro donne des raies empilées dans le grave | `insecte` |
| Enregistreur | un fond uniforme ; des clics réguliers ou des trous dans le son | `souffle` ; `artefact` |
| Autres | avion, moteur, grenouilles, tonnerre sans pluie, pas ou débris | `aeronef`, `moteur`, `anoure`, `tonnerre`, `autre` |

![Vent, eau, insectes, grillons et gouttes](faux-amis.png)

**À lire avec prudence.** L'étiquette « eau » d'EDANSA ne dit pas s'il s'agit d'un ruisseau : aucun exemple n'est étiqueté « ruisseau ». Les auteurs entendent aussi un oiseau dans les deux exemples d'eau ; l'eau mêlée d'insectes a été écartée. Le vent difficile a aussi des trous, mesurés par le programme : ce sont les traits noirs verticaux, un défaut du fichier et non un signe du vent. Un intervalle ne porte qu'un code : ici `vent` ; les trous peuvent se noter `artefact` dans un deuxième intervalle. Les insectes montrés sont d'Alaska ou du web, pas les cigales de Guyane. Chaque image a son propre réglage de couleur : un fichier très calme (niveau bas, en haut à gauche de l'image) se remplit de souffle et imite la pluie.

## Que faire dans le doute

1. Réécouter avec les 10 secondes d'avant et d'après, puis l'autre piste : elle peut trancher un doute, pas ajouter un son.
2. Chercher **une goutte**, un choc bref. Un clic sec, toujours le même, à intervalles réguliers, évoque l'enregistreur : « faux ami », `artefact`. La régularité ne suffit pas : des gouttes peuvent aussi tomber en cadence, comme sur la dernière image. Goutte ou clic, impossible à dire : `pluie douteuse`, sans qualité. Il y a des gouttes : `pluie`, et `indecis` si l'on hésite entre pluie fine et égouttement. Il n'y en a pas, mais le son pourrait être une pluie, une crique ou un insecte : `pluie douteuse`, sans qualité. On est sûr que c'est autre chose : « faux ami ».
3. Ne pas chercher plus longtemps. Un doute noté est utile : l'estimation compte les douteux dans les deux sens. Un doute caché fausse le résultat.

**Trois pièges du poste.** Ne jamais répondre par la classe « pluie » du poste pour l'extrait : elle compte comme hors cible. Écrire `pluie douteuse`, jamais « pluie ? ». Tracer aussi chaque A. blanci entendu, sinon l'extrait devient un faux « sans A. blanci ».

**S'entraîner d'abord** avec la [planche de dix extraits](planche.md), puis les [réponses](reponses.md).
