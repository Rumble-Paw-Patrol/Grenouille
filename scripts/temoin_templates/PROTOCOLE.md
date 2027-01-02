# Un témoin par templates, sans réseau de neurones : que vaut-il quand on a très peu d'exemples ? Protocole

Écrit le 1er janvier 2027, avant le premier score de cette étude. Seul le temps de lecture de 100 fichiers de tirs avait été mesuré. Tout changement ultérieur se note à la fin, avec sa raison.

## Pourquoi

Un template est un morceau de spectrogramme d'un cri connu. On le fait glisser sur un son et on garde la plus forte ressemblance. Chez des atèles du Mexique, huit templates par type de cri battent un réseau appris de zéro (Passos et al. 2026, 71 cris de test). Cette étude n'a essayé ni Perch ni BirdNET. La question est donc : avec 1, 3, 8 ou 20 exemples, vaut-il mieux s'en servir comme templates, ou les donner à Perch ?

## Ce qui était déjà connu

Les rapports `scripts/etude_kwata/RAPPORT.md` et `scripts/signal_tirs/RAPPORT.md` ont été lus avant. Jeu tenu à l'écart, Perch sans entraînement fait 0,77 d'AP sur les tirs, et la logistique apprise sur tous les tirs 0,58. Sur les atèles, la logistique apprise sur tous les exemples fait 0,88 sur iNaturalist et 0,72 sur les zoos. Un premier filtre à trois templates par jeu faisait 0,43 sur les tirs, avec un seul tirage. Le kit a aussi une corrélation à templates (`kit/heads/baselines.py`) ; elle n'a pas de tolérance en fréquence, garde le fond de l'enregistreur et se juge à l'intérieur d'un jeu. D'où ce programme séparé.

## Les données

| Cible | Fichiers | Positifs | Jeu tenu à l'écart |
|---|---|---|---|
| Atèles (genre *Ateles*) | 202 : base et M4A décodés, sans les doublons d'archive | 85, sur 51 points | iNaturalist (67 positifs, 60 négatifs), puis zoos (18 et 44) |
| Tirs | 11 452 | 1 088 | Albufera, Belize, savane, Vietnam, chacun son tour |

Dernière version de chaque écoute, intervalles encore valables, douteux exclus. Ce sont des jeux publics, aucun ne vient de nos sites. Les templates viennent toujours des autres jeux que celui qui est jugé.

**Sons d'archive répétés.** Onze extraits du Tierstimmenarchiv sont des copies de bandes présentes dans le jeu. Un template tiré d'une copie ressemblerait parfaitement à son original. Trois protections : les doublons sont retirés (étiquette corrigée de `scripts/etude_kwata`) ; le jeu jugé ne fournit aucun template ; toute corrélation d'au moins 0,95 entre un template et un son jugé est listée et comptée. Un essai à part montre ce que vaudrait la corrélation entre une copie et son original.

## Le template

| | Atèles | Tirs | Chants de synthèse |
|---|---|---|---|
| fréquence de travail | 16 kHz | 8 kHz | 24 kHz |
| trame, pas | 32 ms, 20 ms | 32 ms, 10 ms | 21 ms, 10 ms |
| bande | 300 à 5 300 Hz (hennissement publié) | 50 à 2 000 Hz | fréquences publiées de l'espèce ± 500 Hz |
| cases de fréquence | 94 Hz | 31 Hz | 94 Hz |
| durée | 1,0 s | 0,4 s, dont 0,05 s avant le pic | une note, plus 50 ms de chaque côté |
| tolérance en fréquence | ± 188 Hz | aucune (son à large bande) | ± 470 Hz, et 0 pour comparer |
| tolérance en temps | tous les décalages | tous les décalages | tous les décalages |

**Normalisation.** Le spectrogramme est en décibels. Dans chaque case de fréquence, on retire le fond (centile 20 de l'extrait) et on met à zéro ce qui est dessous : le bruit régulier d'un enregistreur ne compte plus. Le score d'une position est la corrélation de Pearson entre le template et le morceau de même taille. Elle ne dépend donc pas du volume.

**Découpage.** Pour un tir, le moment le plus fort du fichier. **Pour un atèle, aucun cri n'est daté** : on prend la seconde la plus forte du fichier entre 300 et 5 300 Hz. Personne ne l'a écoutée. Ce peut être un autre animal, une voix ou un choc. Une partie des templates est donc fausse, et le résultat est sans doute un plancher de ce que donneraient des cris choisis à l'oreille, comme chez Passos et al.

**Choix.** Au hasard, sans regarder de score : d'abord un fichier par point, puis un deuxième si les points manquent. Pour les tirs, à parts égales entre les trois jeux d'apprentissage (à un près), parmi 40 tirs par jeu tirés d'avance. 30 tirages pour les atèles et 20 pour les tirs, à 1, 3, 8 et 20 templates. Les zoos n'ont que 18 positifs : « 20 » y veut dire 18, et il n'y a qu'un tirage.

## Le score d'un fichier

Un template de bruit ressemble un peu à tout, un template de cri net à peu de choses. Chaque corrélation est donc ramenée à l'échelle de son template : moins la moyenne, divisée par l'écart-type, mesurés sur les négatifs des jeux d'apprentissage. Pour les tirs, chaque jeu pèse autant ; pour les atèles, chaque fichier, car deux des jeux n'ont que 3 et 10 sons. **Score du fichier : le maximum sur les templates et sur le temps.** Pour les atèles, chaque son n'est jugé que sur six fenêtres de 5 s au plus, celles de `scripts/etude_kwata`, pour qu'un son long n'ait pas plus de chances, et pour comparer à Perch sur les mêmes secondes.

**Règle de décision.** Le seuil est celui que dépassent 10 % des négatifs d'apprentissage, avec les mêmes poids. On donne, sur le jeu tenu à l'écart, le rappel et la part de négatifs qui passent vraiment.

## À quoi il est comparé

1. **Perch nu** : sortie de Perch 2.0 sans entraînement (le maximum des six atèles ; « coup de feu »). Aucun exemple. Sur les atèles il est optimiste : il a sans doute appris ces sons.
2. **Logistique** sur les embeddings de Perch, apprise avec **les mêmes exemples** que les templates (la fenêtre de 5 s qui contient le template) et les négatifs des jeux d'apprentissage ; C = 0,01 imposé, trop peu d'exemples pour le choisir.
3. **Voisin Perch** : la plus forte ressemblance (cosinus) entre les embeddings du fichier et ceux des mêmes exemples. C'est la recherche par l'exemple, sans apprentissage : même mise à l'échelle et même maximum que le template, avec Perch à la place du spectrogramme.
4. Repère : la logistique apprise sur tous les exemples, lue dans les deux études.

## Mesure et verdict

AP par fichier dans chaque jeu tenu à l'écart, puis moyenne des jeux à poids égal. Le hasard est la part de positifs. On donne la moyenne des tirages et l'étendue de 80 % des tirages : c'est la variabilité due au choix des templates. L'intervalle à 95 % des écarts réunit les deux incertitudes : à chacun des 1 000 tirages avec remise des points, on prend aussi un tirage de templates au hasard, le même pour les deux méthodes. Pour les tirs, les points avec et sans tir sont tirés séparément, comme dans `scripts/signal_tirs`.

**Quatre comparaisons décident, à 8 templates, corrigées ensemble par Holm (α = 0,05)** : témoin contre logistique avec les mêmes exemples, et témoin contre Perch nu, sur les atèles et sur les tirs. Le témoin est proposé comme détecteur pour une cible s'il gagne contre les deux. S'il ne gagne pas, il reste un témoin. « Pas d'écart démontré » ne veut pas dire « égal ». Tout le reste décrit.

Variantes décrites, hors verdict : fond non retiré ; maximum des corrélations brutes ; moyenne des templates au lieu du maximum ; et pour les atèles, template de 0,5 et 2 s, sources fortes seulement (au moins 12 dB au-dessus du fond), et découpage dans la fenêtre où Perch est le plus sûr d'un atèle (optimiste : Perch connaît ces sons).

## Chants de synthèse : un essai de réglage, pas une mesure de détection

Un template est tiré d'une note d'un seul chant fabriqué (`scripts/grenouilles_sans_annotation/chants.py`), à la température des mesures publiées et 20 dB au-dessus du bruit. Retrouve-t-il d'autres chanteurs de la même espèce à −6, −3, 0, +3 et +6 °C (20 dB), puis à −5, 0, 5, 10, 15, 20 et 30 dB (0 °C) ? Dix templates par espèce, 20 chants de 20 s par case. « Retrouvé » : au-dessus du niveau que dépassent 5 % de 200 sons de bruit seul. Les chants des autres espèces passent aussi sous chaque template : c'est la mesure des confusions. Variante : template étiré dans le temps (× 0,81, 1, 1,23, soit ± 3 °C). Les chants viennent des mêmes formules que les templates et le bruit est parfaitement régulier : un échec est un défaut, un succès ne dit rien du terrain.

## Limites connues d'avance

- Deux jeux d'atèles, quatre de tirs : les intervalles valent pour ces jeux, pas pour un nouveau lieu.
- L'AP dépend de la part de positifs, bien plus haute ici que dans la forêt. Rien ne donne les fausses alarmes par jour.
- Les templates sont tirés au hasard. Un humain qui choisit ses templates à l'oreille ferait sans doute mieux.

## Changements

- 1er janvier 2027, avant tout score sur les tirs : tous les tirs sont gardés, mais au plus 1 000 négatifs par jeu, tirés au hasard (3 866 fichiers au lieu de 11 452), parce que la machine est partagée. Chaque négatif gardé pèse pour ceux qu'il représente : l'AP garde ainsi la part de tirs du jeu entier, et se compare à celle de `scripts/signal_tirs`. Dans ce calcul seulement, l'incertitude due au tirage des négatifs n'est pas comptée.
- 1er janvier 2027, après les résultats, hors verdict : l'écart au hasard est ajouté, et la variante « fond non retiré » est aussi comparée à Perch nu et à la logistique, parce qu'elle s'est montrée meilleure que le témoin sur les tirs. Le choix principal n'a pas changé.
- 1er janvier 2027, après l'essai sur les extraits d'archive : le seuil de 0,95 ne repère que trois copies sur dix. Il reste une alerte ; la protection vient des étiquettes corrigées et du jeu tenu à l'écart.
- 1er janvier 2027, à la relecture, hors verdict : l'incertitude des tirs est aussi calculée en tirant les sons d'Albufera un par un, car ce jeu n'a qu'un point d'écoute, et le nombre de tirages valables est écrit. Le programme d'usage direct a été corrigé (fin des sons, même fichier écrit autrement, points en nombre ou en texte, option `--pas`). Les mesures n'utilisent pas ces parties, sauf l'essai sur les extraits d'archive, dont le résultat n'a pas changé. Les scores, les écarts et le verdict sont les mêmes.
- 1er janvier 2027, deuxième relecture, hors verdict : le programme d'usage direct refuse un exemple coupé au ras du cri (le retrait du fond y effacerait une note tenue), lit deux fois la durée du cri quand il est long, et prévient quand des sons à juger sont à peine plus longs qu'un template. Les mesures n'utilisent pas ces parties ; elles n'ont pas été relancées.
- 2 janvier 2027, tous les résultats étant connus : la savane ne compte plus que cinq points, deux séances de tir et trois dates d'orage (`scripts/seuils_projets/points_savane.py`), au lieu de dix-huit noms de la base. Seuls les intervalles et les p des tirs changent, avec la p corrigée des atèles, qui fait partie de la même correction de Holm (0,15 au lieu de 0,10). Aucun score n'a été recalculé et aucun verdict ne change.
- 2 janvier 2027, tous les résultats étant connus : les exemples de la savane sont choisis un par vraie séance de tir, puis un deuxième, au lieu d'un par nom de la base (douze noms pour deux séances). Les 40 tirs de réserve restent les mêmes, 21 d'une séance et 19 de l'autre : les corrélations déjà calculées suffisent, seuls les scores et les têtes ont été refaits. Aucun pli n'est à refaire : C est imposé, donc la logistique n'a pas de plis, et les jeux tenus à l'écart sont des jeux entiers. Contrôle : les scores de la savane jugée, et tous ceux à un et trois exemples, sont identiques. Aucun verdict ne change.
