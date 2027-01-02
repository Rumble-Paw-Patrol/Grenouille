# Quels extraits écouter pour qu'un nouveau projet apprenne vite : protocole

Écrit le 1er janvier 2027, avant toute mesure de cette étude. Un changement fait après les premiers résultats se note à la fin, avec sa raison.

## La question

Le temps d'écoute est limité à chaque nouveau projet. Comment choisir les 25, 50, 100, 200 ou 400 premiers extraits pour trois buts différents : trouver des exemples de la cible, apprendre un modèle qui marche ailleurs, et savoir à quelle fréquence la cible s'entend ?

## La simulation

Des jeux publics déjà étiquetés par leurs auteurs jouent le rôle d'un terrain neuf. On cache les étiquettes, une règle choisit des extraits, et l'étiquette publique répond à la place de l'oreille. Personne n'a écouté de son pour cette étude. Les données sont celles que le banc des projets a extraites du disque (`scripts/banc_projets/extraire_projets.py`) : embeddings et sorties de Perch 2.0. Un extrait est un fichier du jeu (2 à 15 secondes, un peu plus dans EDANSA).

| Terrain simulé | Projet | Fichiers sans la cible | Fichiers avec | Rôle |
|---|---|---|---|---|
| belize | coups de feu | 7 470 | 746 | principal |
| coarsesoundnet (BE-Ambient et HTS-Forest) | pluie | 1 739 | 408 | principal |
| edansa | pluie | 663 | 705 | principal |
| savane | coups de feu | 2 116 | 200 | secondaire |
| hardrain (Brésil et Java) | pluie | 1 000 | 2 921 | secondaire |
| tierstimmenarchiv, puis inaturalist | kwata | fenêtres de 5 s | fenêtres de 5 s | exploratoire |

Albufera, vietnam et ESC-50 ont trop peu de fichiers sans la cible pour servir de terrain. Ils servent à juger.

**Pourquoi des terrains secondaires.** Dans savane et hardRain, les points d'écoute avec la cible n'ont presque que des extraits avec la cible : étaler l'écoute sur les points y donnerait la réponse. Les règles qui lisent le point d'écoute n'y sont donc pas essayées.

**Pourquoi le kwata n'est qu'exploratoire.** Il n'y a que 140 fichiers, dont 97 sans la cible : 1 % en ferait un seul. L'extrait y est une fenêtre de 5 s, avec l'étiquette de son fichier entier : une fenêtre de silence d'un fichier de kwata compte à tort comme « kwata ». Aucune règle n'est choisie sur ces chiffres.

**Cible rare.** À chaque répétition, des extraits avec la cible sont retirés au hasard jusqu'à ce qu'elle occupe 1 % ou 5 % du terrain. Ce sont deux hypothèses de travail, pas une fréquence en Guyane, que personne ne connaît sans écoute.

**Répétitions.** 20 par terrain et par fréquence. Toutes les règles reçoivent les mêmes terrains, ce qui permet de les comparer deux à deux. Dans les terrains principaux, 30 % des points d'écoute, tirés au hasard à chaque répétition, sont mis de côté pour juger. Un palier n'est mesuré que s'il ne dépasse pas la moitié du terrain.

## Les règles comparées

| Nom | Ce qu'on écoute |
|---|---|
| `hasard` | un tirage simple |
| `perch` | les extraits les mieux notés par la classe de Perch 2.0 |
| `perch_quota` | les mêmes, deux au plus par point d'écoute ; quand les points manquent, un tour de plus |
| `melange` | une moitié `perch`, une moitié au hasard dans le reste |
| `recette` | une moitié `perch_quota`, une moitié au hasard dans le reste |
| `etale` | un extrait par point d'écoute, puis un deuxième, etc., au hasard dans chaque point |
| `varie` | autant de groupes d'embeddings que d'écoutes (k-moyennes sur 30 composantes principales), un extrait au hasard par groupe |
| `strates` | moitié dans les 2 % de scores de Perch les plus hauts, un quart entre 2 et 10 %, un quart dans les 90 % restants, au hasard dans chaque tranche ; l'idée des files déjà prêtes pour la pluie, les tirs et le kwata |
| `incertains` | 25 extraits de `melange`, puis ceux où la tête hésite le plus (score le plus proche de 0) |
| `tete` | 25 extraits de `melange`, puis les mieux notés par la tête |
| `file_kit` | 25 extraits de `melange`, puis la file 60-20-20 du kit (`build_queue` : incertains, mieux notés, au hasard) |

Pour les trois dernières, la tête est réapprise à 50 écoutes, puis toutes les 50. Tant qu'aucune cible n'est trouvée, la note de Perch remplace celle de la tête. Pour Kwata, la note de Perch est la plus haute des six espèces d'*Ateles*, comme dans le banc des projets.

La tête est la régression logistique du kit (`kit.heads.head.fit_logistic`), C = 0,001 : la valeur gardée par `documentation/strategie-d-ecoute.md`. La chercher avec trois ou quatre positifs n'aurait pas de sens. C = 0,1 est essayé à part, pour voir si l'ordre des règles en dépend.

## Les mesures

1. **Exemples trouvés** : extraits avec la cible parmi les écoutes, et nombre de points d'écoute différents où ils sont. La part de répétitions sans aucun exemple est donnée.
2. **Valeur du modèle** : précision moyenne (AP) par fichier. « Ailleurs » : sur les jeux des autres publications, jamais montrés, moyenne à poids égal entre publications. C'est la mesure principale. « Même terrain » : sur les 30 % de points mis de côté, avec leur fréquence d'origine ; elle est plus favorable, car ce sont les mêmes micros et les mêmes auteurs. Sans exemple, pas de modèle : l'AP est alors celle du hasard, pas une valeur manquante. Dans chaque jeu jugé, 1 500 fichiers au plus, tirés une fois pour toutes. L'AP de Perch sans apprentissage est écrite à côté.
3. **Fréquence de la cible** : part naïve (positifs divisés par écoutes), puis part corrigée quand le tirage le permet (Horvitz et Thompson 1952 : chaque écoute compte pour l'inverse de sa chance d'être tirée). Pour `melange`, `recette` et `file_kit`, les extraits choisis par un score comptent pour eux-mêmes et la part au hasard représente tout le reste. Pour `perch`, `perch_quota`, `incertains` et `tete`, aucune correction n'existe : la plupart des extraits n'avaient aucune chance d'être écoutés. On donne le rapport moyen à la vérité et l'erreur quadratique relative. L'intervalle exact à 95 % (Clopper et Pearson 1934) est contrôlé pour `hasard`, `melange` et `recette`.

## Comment on conclura

Six cas principaux : trois terrains, deux fréquences. Chiffres lus à 100 écoutes, le palier de la question. Six cas et trois terrains sont trop peu pour un test statistique entre terrains : on compte les cas, sans valeur p.

- Une règle **trouve plus d'exemples** que le hasard si elle en trouve au moins deux fois plus dans cinq cas sur six.
- Une règle **donne un meilleur modèle** si son AP ailleurs dépasse celle du hasard d'au moins 0,02 dans cinq cas sur six.
- Une règle **donne la fréquence** si son estimation moyenne est à moins de 10 % de la vérité dans cinq cas sur six.
- La recette proposée d'avance est `recette`. Elle est gardée si elle trouve deux fois plus d'exemples que le hasard, sans perdre 0,02 d'AP dans plus d'un cas sur six, et si elle donne la fréquence. Si une règle plus simple fait aussi bien, c'est elle qui est conseillée.

## Ce qui était déjà connu

- Sur les lots 1 et 2 d'A. blanci (69 positifs sur 420 extraits ; dernière version de chaque écoute, intervalle encore valable, A. blanci sûr), les meilleurs scores trouvent deux fois plus de chants que le hasard, mais aucune règle ne donne à coup sûr un meilleur modèle (`documentation/strategie-d-ecoute.md`).
- L'AP de Perch sans apprentissage, lue juste avant d'écrire ce texte sur les jeux entiers : belize 0,62, savane 0,91, vietnam 1,00, albufera 0,55, beambient 0,98, edansa 0,75, esc50 0,34, hardRain 1,00. `perch` partira donc avec un avantage que la Guyane ne promet pas.
- McEwen et al. 2026 (arXiv 2609.15255), 500 écoutes sur Perch 2.0 gelé : hasard 0,401, incertitude seule 0,408, diversité seule 0,464, meilleur mélange 0,507, sans essai dans un lieu nouveau.
- McEwen, Zhang et Stowell 2026 (arXiv 2609.27409) : les écoutes choisies par un modèle ne conviennent ni pour valider ni pour régler un seuil.
- Dumoulin et al. 2025 (arXiv 2505.03071) : mélange de meilleurs scores et de tranches de score ; quand les positifs sont rares, les meilleurs scores font souvent mieux que les tranches seules.
- Navine et al. 2024 (doi 10.3389/fbirs.2024.1380636) : fréquence estimée en écoutant au hasard dans des classes de score.
- Attenberg et Provost 2010 (doi 10.1145/1835804.1835859), notice seulement : chercher des exemples d'une classe très rare plutôt que les faire étiqueter.

Ces références sont dans `documentation/biblio/biblio.md`, qui dit ce qui a été lu. Elles n'ont pas été relues pour cette étude.

## Limites connues d'avance

- Les jeux publics ont été rassemblés et triés par leurs auteurs. Le fond de nos forêts est plus varié, et Perch peut y être bien moins bon.
- L'étiquette publique ne se trompe pas et n'hésite pas : une vraie oreille, si.
- Trois terrains principaux seulement, dont deux pour la pluie. Les répétitions disent l'effet du tirage, pas celui d'un autre terrain.
- Retirer des positifs au hasard rend la cible rare partout pareil. En vrai, elle est rare parce qu'absente de la plupart des lieux.
- Perch a appris sur des sons d'où viennent ESC-50 et les deux jeux de kwata.

## Changements après les premiers résultats

**2 janvier 2027, après lecture des trois terrains principaux : la fréquence est rejouée 1 000 fois.** La règle « à moins de 10 % de la vérité en moyenne » était mal pensée pour 20 répétitions. À 100 écoutes, l'erreur d'une seule estimation est d'environ 60 %, donc la moyenne de 20 estimations bouge encore de 14 %. Le tirage au hasard, juste par construction, ne passait lui-même que dans un cas sur six. Le seuil de 10 % et le compte de cinq cas sur six ne changent pas : seul le nombre de répétitions change, pour les règles sans tête (100 pour `varie`, plus lente). Le résultat à 20 répétitions reste dans `conclusion.csv` ; celui à 1 000 est dans `frequence.csv`. `file_kit`, qui demande une tête, garde ses 20 répétitions. Les autres règles de conclusion sont appliquées telles qu'écrites.

**2 janvier 2027, après une relecture : trois contrôles ajoutés.** Ils ont été décidés en connaissant déjà les résultats et les chiffres du relecteur : ils vérifient des phrases du rapport, ils ne remplacent aucune règle de conclusion. Les résultats d'origine restent dans `cas.csv` et `conclusion.csv`.

1. *La fréquence tirée de `file_kit`.* La formule de la mesure 3 est fausse pour une file en plusieurs lots. Les extraits tirés au hasard dans un lot ancien représentaient aussi des extraits que la tête a choisis ensuite : leur donner le poids de tout le reste final compte ces extraits deux fois. De plus, la part au hasard du kit est tirée à parts égales entre points d'écoute, pas comme un tirage simple. Formule juste : tout ce qui est écouté compte pour soi, et seule la part au hasard du dernier lot représente ce qui reste, chaque extrait comptant pour l'inverse de la chance donnée par son point d'écoute. Les formules sont comparées sur 200 répétitions, à 100 écoutes.
2. *Les vrais plans des files prêtes.* `strates` n'est le plan d'aucune d'elles. `plan_tirs` (tirs et kwata) répartit les écoutes en 50, 40, 30 et 30 sur les tranches 0,1 %, 1 %, 10 % et reste ; `plan_pluie` en parts égales sur 1 %, 10 %, 30 %, 70 % et reste. À 100 écoutes, mêmes terrains et 20 répétitions. Une tranche plus petite que ses places donne le surplus à la suivante : 0,1 % d'un petit terrain ne fait que quelques extraits. Les enregistrements entiers de ces files ne sont pas simulés.
3. *L'AP ailleurs sans ESC-50.* Perch a appris sur des sons d'où vient ce jeu, qui compte autant que chaque autre publication. Toutes les règles sont rejugées sans lui.

**2 janvier 2027, après une seconde relecture : la suite des cent premières écoutes.** Décidé en connaissant déjà les résultats et les chiffres du relecteur, comme les contrôles précédents. Le rapport conseillait cent écoutes de `melange`, puis la file du kit, sans avoir simulé cet enchaînement. `suite_kit` le simule : les lots de la file du kit commencent après ces cent écoutes, et non après 25. `suite_hasard` sert de comparaison : après les mêmes cent, seulement des extraits au hasard. Paliers 100, 200 et 400, mêmes terrains et 20 répétitions. Les paliers sont comparés sur les seules répétitions qui vont jusqu'au dernier palier de leur terrain (`suite.csv`), car la moyenne de tous les essais mélangeait des terrains différents d'un palier à l'autre.

**2 janvier 2027, après une troisième relecture : la suite jugée jeu par jeu.** Décidé en connaissant déjà les chiffres du relecteur. Le rapport écartait la baisse de CoarseSoundNet parce qu'elle disparaît sans une publication, sans faire le même contrôle au Belize. Chaque publication qui juge est maintenant lue seule, puis retirée de la moyenne, pour les trois terrains principaux (`suite_par_jeu.csv`). Les 120 essais de la suite ont été relancés avec les mêmes graines : toutes les valeurs déjà écrites se retrouvent à l'identique. `suite.csv` donne aussi la part des exemples du terrain déjà trouvés : près de 1, le terrain est épuisé et ne peut plus départager deux règles.
