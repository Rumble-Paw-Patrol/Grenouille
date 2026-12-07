# Tirs, pluie, kwata : ce qui a été fait du 2 au 4 décembre, et pourquoi

Rapport de la session Claude qui a lancé les trois nouvelles cibles du template (coups de feu, pluie, kwata *Ateles paniscus*), écrit le 04/12/2026 à midi pour Léonard, qui n'a pas pu suivre la session en direct. Il suit l'ordre des demandes ; pour chaque étape : ce qui a été demandé, ce qui a été fait, pourquoi, et ce qui reste fragile. Heures locales de Guyane.

## En une minute

- **02/12 :** état de l'art des trois cibles. Aucune n'a de détecteur évalué en Guyane ; Perch 2.0 a une sortie pour chacune, que personne n'a mesurée sur des enregistrements de suivi en forêt. Il y a donc de la place pour un projet.
- **03/12 :** lancement du calcul des sorties (logits) de Perch 2.0 sur tout le corpus de l'ONF, pour savoir quoi écouter en premier ; recherche et téléchargement de jeux de données publics (22 jeux).
- **04/12 :** premier regard sur les logits déjà calculés, brouillon de protocole d'écoute pour les trois cibles, script qui tire les files d'écoute. Les files ne sont pas encore tirées.
- **En arrière-plan :** les logits tournent (41,6 % à 12 h, fin estimée le 05/12 vers 11 h) ; rien d'autre ne tourne.

## 1. L'état de l'art (02/12, 17 h)

**Demande.** Une recherche exhaustive sur la détection automatique des coups de feu, de la pluie et du kwata : détecteurs dédiés, détecteurs bâtis sur des modèles de fondation, modèles de fondation qui ont peut-être la cible dans leurs sorties, et méthodes sans réseau de neurones (traitement du signal).

**Ce qui a été fait.** Sept recherches en parallèle (tirs en conservation, tirs hors conservation, pluie en écoacoustique, pluie en mesure acoustique, kwata, méthodes de détection des primates, modèles de fondation), puis un rapport : `documentation/biblio/etat-de-l-art-coups-de-feu-pluie-kwata.md` (commit 41372e6). Pour chaque cible : le signal, les détecteurs non neuronaux, les détecteurs neuronaux dédiés, les modèles de fondation, les jeux de données, les lacunes ; chaque chiffre avec son effectif et ses conditions de test.

**Ce qu'on en retient.**

- Aucune des trois cibles n'a de détecteur évalué en Guyane.
- Perch 2.0 nomme les trois cibles dans ses 14 795 sorties (`Gunshot_and_gunfire`, `Rain`, `Raindrop`, `Thunder`, `Ateles paniscus`…), vérifié dans son `labels.txt` et dans le modèle ONNX de bacpipe.
- Partout, les scores chutent quand on évalue hors des sites d'entraînement et à la prévalence réelle. Exemple : le seul détecteur d'*Ateles* publié (Costa Rica, Lawson et al. 2023) a une précision de 53 % sur ses sites de test et d'environ 5 % une fois déployé.
- Pour la pluie, hardRain (Metcalf et al. 2020) est une référence solide, mais pour la pluie forte, fichier par fichier, après calibration par site.

## 2. Ton raisonnement et ma réponse (02/12, 18 h)

**Ce que tu as dit.** Il y a de la place pour un projet, faute de consensus ; difficile de battre hardRain ; tu demandais ce que voulait dire « Perch a les trois cibles dans ses sorties, jamais mesurées » ; on veut être méthodiques contre la chute des scores hors site ; il fallait mettre à jour BirdNET 3 et committer les notes brutes.

**Ma réponse, en résumé.**

- **De la place pour un projet : oui.** Ce n'est pas un débat entre équipes qui se contredisent, c'est un vide : peu d'études, aucune en Guyane, aucune avec un encodeur gelé et une tête légère, presque aucune à la prévalence réelle.
- **« Jamais mesurées » :** ton interprétation était juste. Perch 2.0 a été entraîné avec ces classes (extraits de Freesound pour les tirs et la pluie, d'iNaturalist et xeno-canto pour le kwata), mais aucune publication ne dit ce que valent ces sorties sur des enregistrements de suivi en forêt. Pour le kwata, le modèle a vu très peu d'exemples (7 enregistrements publics sur iNaturalist).
- **hardRain :** imbattable sur son terrain, mais il reste la pluie faible, l'égouttement après l'averse, la fenêtre de 3 à 5 s et l'absence de calibration par site. La pluie sert surtout de filtre et de covariable pour les autres cibles, *A. blanci* compris : hardRain sera la référence à battre.
- **Être méthodique :** tu as déjà les outils de la prez n° 9 (partition par point d'écoute tirée avant l'écoute, tirage stratifié à probabilités d'inclusion connues, repondération en 1/π, intervalles de Wilson). Pour des cibles rares, on se sert des sorties de Perch pour choisir quoi écouter, en notant la probabilité de tirage de chaque extrait : la repondération corrige le choix, et précision et rappel restent estimés à la prévalence réelle. C'est ce qui a manqué à l'étude du Costa Rica.
- **Plan proposé pour lancer les projets :** (1) garder les sorties de Perch pour les classes utiles, comme ligne de base et guide d'écoute ; (2) un plan d'échantillonnage par cible ; (3) des références sans réseau de neurones (hardRain ; énergie 0–2 kHz pour les tirs) ; (4) des têtes sur plusieurs encodeurs, avec des classes de confusion ; (5) une évaluation hors site et à la prévalence réelle. Ordre conseillé : la pluie, puis les tirs, puis le kwata.

**Fait.** Fiche BirdNET+ 3.0.1 mise à jour (licence Apache-2.0, 11 725 classes, `Gun` et `Ateles paniscus`, aucune classe de pluie ; commits 10e6078 interne et 5892fdc public). Les sept notes brutes sont versionnées dans `documentation/biblio/notes/coups-de-feu-pluie-kwata/` (elles étaient dans `rapports/`, jamais committé ; elles iront là d'emblée désormais).

## 3. Lancement : logits de Perch et jeux de données (03/12, 18 h)

**Demande.** Une autre session venait de faire du dépôt un template de détecteurs (`detecteurs/Gunshot`, `Rain`, `Kwata`). Première étape de notre plan : réunir des enregistrements. Lancer les logits de Perch sur nos trois cibles et, en parallèle, chercher et télécharger des jeux de données.

### 3.1 Pourquoi les logits de Perch d'abord

On a 3 577 h d'audio de l'ONF (107 295 enregistrements de 2 min, 10 sites). Personne ne peut tout écouter, et les tirs et le kwata sont rares : écouter au hasard ne trouverait presque rien. Perch a déjà une sortie pour chaque cible : elle ne dit pas si la cible est là (elle n'a jamais été évaluée ici), mais elle permet de **trier** le corpus et de choisir quoi écouter, à coût d'annotation nul. Le stock d'embeddings Perch existant ne suffit pas : il garde la moyenne des 64 jetons de chaque fenêtre, alors que la tête de classes de Perch lit les 64 jetons un par un. Il faut donc refaire passer l'audio dans le réseau.

### 3.2 Les choix du calcul, et leurs raisons

- **Seules nos 60 classes sont calculées.** Le modèle ONNX est coupé avant la tête de classes (47 Mo au lieu de 413). La tête est refaite à part pour 60 classes seulement (240 prototypes sur 59 180). La tête complète coûterait environ 5,8 milliards d'opérations par fenêtre ; la nôtre, environ 24 millions, négligeable. Ce qui prend le temps, c'est le réseau qui produit les jetons, et il passe sur chaque fenêtre quel que soit le nombre de classes gardées. La section 6 explique pourquoi 60 et pas 3.
- **Une fenêtre de 5 s tous les 5 s, et non tous les 2,5 s.** Voir la section 6 : moitié moins de fenêtres, donc un jour de calcul au lieu de deux.
- **Ordre aléatoire figé** (graine 20261203, `ordre.csv`). Les enregistrements passent dans un ordre tiré au hasard une fois pour toutes. À tout instant, ce qui est fait est donc un échantillon aléatoire simple du corpus. C'est ce qui a permis d'analyser les logits à 15 % sans attendre la fin, et de tirer des files à probabilités de tirage connues (π = n/N × n_h/N_h). Un fichier introuvable arrête le calcul, pour ne pas faire de trou dans l'échantillon ; un fichier illisible est noté (aucun à ce jour).
- **Sur la carte graphique intégrée (Iris Xe), plus sur le processeur.** Sur le processeur, partagé avec l'antivirus et une autre session, le calcul faisait 1,9 fenêtre/s, soit environ 15 jours. Sur l'Iris Xe, environ 15 à 18 fenêtres/s, soit environ 2 jours. Un piège a été trouvé et évité : sur l'Iris Xe, un lot de taille variable donnait des logits faux (écart de 1,9). Avec un lot fixe de 4, les logits sont égaux à ceux du processeur à 1,1e-5 près, mêmes 5 premières classes (vérifié sur 24 fenêtres).
- **Base lue en lecture seule, code figé.** Le calcul tourne sur une copie figée du code (`C:\Users\ll34272\logits_perch_v2`, commit ec210a1), pour qu'une modification du dépôt ne change rien en cours de route ; priorité basse ; machine tenue éveillée.
- **Sorties :** `data/logits/perch_v2-bacpipe1.3.5/` (lots Parquet de 200 enregistrements : `recording_id`, `window_id` identique au stock, `offset_s`, puis les 60 logits). Commits aa2ca0a et ec210a1.

### 3.3 Les jeux de données

Six agents ont inventorié les jeux connus et en ont cherché de nouveaux (deux par cible), puis trois agents ont téléchargé et contrôlé ce qui était libre. Résultat : 22 jeux dans `data/external/` (jamais committé), un `SOURCE.md` dans chacun, et le catalogue `documentation/biblio/jeux-de-donnees-coups-de-feu-pluie-kwata.md` avec la marche à suivre pour les autres.

- **Tirs (9 jeux) :** Belize (747 tirs), C3GD (12 112), Kabealo (6 212), Philippines, savane, Vietnam, Albufera, et deux jeux dont on n'a que les étiquettes (FSD50K, Nouabalé-Ndoki). Piège trouvé : le jeu « Vietnam » contient 510 copies de fichiers du Belize pour 88 extraits vraiment vietnamiens.
- **Pluie (7 jeux) :** hardRain, ESC-50, Amazonie (Xavier 2024), CoarseSoundNet, EDANSA, et deux sans audio exploitable (Silent Cities, FSD50K). Piège : le test de hardRain partage les enregistreurs de son entraînement (fuite).
- **Kwata (6 jeux) :** iNaturalist, observation.org, Tierstimmenarchiv, SAUIM. Seulement 16 fichiers d'*A. paniscus* en tout, dont 4 de Guyane et 8 enregistrés en zoo (dont 4 d'espèce douteuse).

**Pourquoi ces jeux.** Ils viennent d'autres lieux et d'autres micros : ils peuvent mesurer le rappel (« Perch trouve-t-il des tirs connus ? ») et aider l'apprentissage, jamais la précision ni la prévalence chez nous, qui dépendent de ce qui se passe sur nos sites.

## 4. Tes questions de la nuit (04/12, 1 h)

**Les demandes d'autorisation.** Elles venaient surtout des agents de téléchargement (chaque commande nouvelle en ouvre une). Je ne peux ni les approuver à ta place, ni changer le mode d'autorisation ; le mode se choisit sous la zone de message. Depuis, je regroupe mes commandes et je ne vérifie plus en boucle (noté en mémoire).

**« Ne calcule-t-on que ce qui nous intéresse ? »** Oui (section 3.2). Le seul levier restant était le nombre de fenêtres : déjà divisé par deux, et l'ordre aléatoire permet d'arrêter quand on veut.

**« Que reste-t-il à faire pour Claude ? »** Cinq propositions : (1) exploiter les logits déjà calculés et préparer des files d'écoute stratifiées ; (2) écrire le protocole de chaque cible avant d'écouter ; (3) mesurer Perch sans entraînement sur les jeux téléchargés ; (4) en option, ajouter au calcul les mesures de hardRain ; (5) mettre les jeux téléchargés au format du projet. Tu as choisi 1 et 2.

## 5. Premier regard et protocole (04/12, matin)

### 5.1 Premier regard sur les logits

Script `scripts/tirs_pluie_kwata/explorer_logits.py`, résultats dans `documentation/tirs-pluie-kwata/logits-partiels/` (commit 029bd58). Échantillon : 16 600 enregistrements tirés au hasard (15,5 % du corpus), 398 472 fenêtres de 5 s. Pour chaque cible, une classe principale : `Gunshot_and_gunfire`, `Rain`, `Ateles paniscus`.

- **Aucune donnée de nuit.** Tous les enregistrements commencent entre 5 h et 19 h. Les tirs de chasse, souvent nocturnes, sont en partie hors de portée ; toutes les estimations vaudront pour le jour seulement.
- **Tirs.** Le quantile 99,9 % de `Gunshot_and_gunfire` est à 6,3 et le maximum à 9,5. Les fenêtres les plus hautes le sont aussi en `Explosion` (vers 11) : tirs, tonnerre ou chute d'arbre, seule l'écoute le dira.
- **Pluie.** `Rain` est haut partout : médiane 2,5, 30 % des fenêtres au-dessus de 4, et il monte avec `Water` (vers 10). Il trie mal à lui seul : un cours d'eau ou un micro mouillé lui ressemblent.
- **Kwata.** Logits bas (q99,9 à 2,4, maximum 4,1). Les plus hautes fenêtres viennent presque toutes de Mataroni, en janvier 2026, vers 8 h et entre 16 h et 18 h. C'est soit un vrai groupe de kwatas, soit un son local qui trompe Perch : à écouter.
- **Limite :** un logit n'est pas une probabilité. Il dit où une fenêtre se range dans le corpus, pas si la cible y est.

### 5.2 Le brouillon de protocole

`documentation/tirs-pluie-kwata/protocole.md`. **Pourquoi avant d'écouter :** fixer ce qui compte comme positif, quoi tirer et comment l'estimer avant d'entendre quoi que ce soit, pour que les chiffres ne soient pas ajustés à ce qu'on a entendu (c'est la leçon du Costa Rica).

**Comment il a été écrit.** Un rédacteur par partie (méthode commune, tirs, pluie, kwata), puis deux relecteurs adverses par partie (un statisticien d'enquête, un bioacousticien de terrain), puis une révision. La révision de la méthode commune et l'assemblage final ont été coupés par la limite d'usage hebdomadaire des agents (retour le 07/12 à 14 h). J'ai assemblé à la main ce qui était fini : les trois sections cibles sont révisées ; la méthode commune est un brouillon, et ses 62 critiques non traitées sont dans `protocole-critiques-commun.md`. Le document est long (≈ 41 000 mots), avec des redites, et les sections ne sont pas harmonisées entre elles.

**Ce qu'il propose, pour l'essentiel :**

- **Plan de tirage :** strates sur le score de Perch (par exemple au-dessus du q99,9, de q99 à q99,9, de q90 à q99, sous q90), des extraits tirés au hasard dans chacune, et une probabilité de tirage connue pour chaque extrait. Beaucoup d'extraits à score haut pour trouver des positifs, et une part dans la strate basse pour mesurer ce que Perch rate.
- **Le score ne règle que l'efficacité :** même si Perch trie mal, les estimations restent sans biais ; elles sont seulement moins précises.
- **Écoute à l'aveugle :** l'annotateur ne voit ni le score ni la strate.
- **Extraits :** la fenêtre tirée plus son contexte (15 s pour les tirs et le kwata, 25 s pour la pluie).
- **Budget :** environ 150 extraits par cible pour la première file.
- **Jeux externes :** pour le rappel, jamais pour la précision.

### 5.3 Le script de tirage

`scripts/tirs_pluie_kwata/tirer_files.py` (commit 029bd58) lit un plan par cible (score, strates, nombre d'extraits, contexte) et écrit, pour chaque cible, une file d'écoute : `candidats.csv` (ordre mélangé, sans score, piste lue par Perch), `tirage.csv` (le plan ligne à ligne, avec π) et un `LISEZMOI.md`. Il n'a tourné que sur un plan factice ; aucune file n'est tirée.

## 6. Tes questions du 4/12 à midi

### Pourquoi 60 classes et pas 3 ?

Les 3 cibles sont ce qu'on cherche ; les 60 classes sont les sorties de Perch qu'on regarde pour les trouver. Perch n'a pas une sortie « coup de feu » propre et fiable : il a 14 795 sorties (espèces et sons), dont plusieurs disent « peut-être un tir » ou « quelque chose qui ressemble à un tir ». On garde donc, pour chaque cible, ses sorties et celles de ses sosies :

| Groupe | Classes | Pourquoi |
|---|---|---|
| Tirs (12) | `Gunshot_and_gunfire`, `Explosion`, `Fireworks`, `Boom`, `Crack`, `Thump_and_thud`, `Knock`, `Slam`, `Hammer`, `Wood`, `Sawing`, `Power_tool` | le tir et ce qui lui ressemble : branche qui casse, coup sur du bois, chute, outils |
| Pluie (14) | `Rain`, `Raindrop`, `Thunder`, `Thunderstorm`, `Wind`, `Drip`, `Trickle_and_dribble`, `Water`, `Stream`, `Splash_and_splatter`, `Liquid`, `Pour`, `Hiss`, `Whoosh_and_swoosh_and_swish` | la pluie, l'orage, l'égouttement, et ce qui lui ressemble : cours d'eau, vent, souffle |
| Kwata (14) | 6 *Ateles* (*paniscus*, *belzebuth*, *chamek*, *fusciceps*, *geoffroyi*, *marginatus*), *Alouatta macconnelli*, *A. seniculus*, *Sapajus apella*, *Cebus olivaceus*, *Saimiri sciureus*, *Saguinus midas*, *Pithecia pithecia*, *Chiropotes satanas* | Perch a peu entendu *A. paniscus* : un cri de kwata peut sortir sous un autre *Ateles* ; et les singes de la région qu'il peut confondre avec lui |
| Contexte (20) | insectes, grillons, grenouilles, animaux, voix, cris, chien, moteurs, véhicules, avions, bateaux | ce qui se passe autour : une voix ou un moteur près d'un tir dit une présence humaine |

**À quoi ça sert.** (1) Repérer les sosies : une fenêtre haute en `Gunshot_and_gunfire` et en `Crack` est peut-être une branche. (2) Construire un meilleur score de tri : par exemple le max de `Gunshot_and_gunfire` et d'`Explosion`, ou `Rain` moins `Stream`. (3) Comprendre le contexte. **Ce que ça coûte :** presque rien, puisque le temps est dans le réseau et pas dans la tête (section 3.2). Passer de 60 à 3 classes ne ferait gagner qu'une fraction négligeable du calcul ; en revanche, il faudrait tout refaire si on voulait une classe de plus après coup.

### Le pas de 5 s

Il faut distinguer deux choses : la **durée** d'une fenêtre et le **pas** entre deux fenêtres.

- **La durée est toujours de 5 s :** Perch écoute 5 s à la fois, c'est fixé par le modèle.
- **Le stock d'embeddings Perch avance de 2,5 s :** fenêtres à 0–5 s, 2,5–7,5 s, 5–10 s, etc. Chaque instant est entendu par deux fenêtres qui se chevauchent de moitié. Un enregistrement de 2 min en a 47. Ce chevauchement sert à l'apprentissage des têtes : un chant coupé au bord d'une fenêtre est entier dans la voisine.
- **Les logits avancent de 5 s :** on garde une fenêtre du stock sur deux (0–5 s, 5–10 s, 10–15 s…), mêmes identifiants. Chaque instant est entendu une seule fois. Un enregistrement de 2 min en a 24, d'où « moitié moins de fenêtres », et un jour de calcul au lieu de deux.

**Pourquoi c'est acceptable ici :** les logits servent à **trier** quoi écouter, pas à entraîner ni à décider. **Limite :** un son à cheval sur deux fenêtres est vu à moitié par chacune. Pour un tir (0,1 à 1,5 s), c'est rare et l'attaque reste entière d'un côté. Pour un cri de kwata (jusqu'à 3,5 s), c'est fréquent ; mais le stock à 2,5 s coupait déjà les cris de plus de 2,5 s, et l'extrait écouté inclut 5 s de contexte de chaque côté, donc tu entends le cri entier. Si les cris coupés s'avèrent mal triés, on recalculera les fenêtres intermédiaires sur les seuls enregistrements utiles.

### Où annoter

Ma question était mal posée : tu as déjà la réponse dans le poste. Un projet par détecteur (Kwata, Gunshot, Rain) dans ton poste d'annotation, et tu y annotes aussi *A. blanci* quand tu l'entends. Ce que cela implique, vérifié dans le code :

- **Les files vont dans le dossier du projet.** Le poste lit les files d'un projet dans `annotations/projets/<Projet>/files_ecoute/<file>/candidats.csv`. Je tirerai les files là, dès que les projets existent, sous les noms que tu leur donnes.
- **Rien ne se perd.** Les annotations vont dans la base commune, avec l'espèce de l'en-tête du projet et le nom de la file (`candidate_reason`) : on retrouvera toujours ce qui vient de la file kwata.
- **Pour *A. blanci*, c'est un bonus.** Un extrait écouté sans *A. blanci* tracé devient un négatif vrai pour Blanci : ces extraits tirés au hasard ailleurs que dans ses files enrichissent ses négatifs, à condition que tu l'écoutes vraiment (ce que tu fais).
- **Étiquettes.** Dans le poste de Blanci, une espèce de projet qui n'est pas une cible de Blanci reçoit un code `custom_…` (par exemple `custom_ateles_paniscus`). Les détecteurs Kwata, Gunshot et Rain, eux, attendent `kwata`, `coup_de_feu` et `pluie`. Il faudra un petit script de passage le jour où l'on entraînera ces détecteurs ; rien à faire avant.
- **Test gelé de Blanci.** J'écarterai du tirage les enregistrements du test v1 d'A. blanci, pour qu'aucune nouvelle annotation ne touche au jeu de test.

## 7. Ce qui n'a pas marché ou reste incertain

- **Limite d'usage des agents** jusqu'au 07/12 à 14 h : méthode commune du protocole non révisée, sections non harmonisées.
- **Files d'écoute non tirées.** Le script n'a tourné que sur un plan factice.
- **Encodage BirdNET 3.0.1** arrêté le 03/12 vers 18 h 45, cause inconnue, pas relancé (il partagerait l'Iris Xe avec les logits). Sa commande d'arrêt et de relance est dans la session « Script d'encodage BirdNet v3 ».
- **Fichier oublié par un agent :** `C:\Users\ll34272\AppData\Local\Programs\Git\tmp_out.json` (750 Ko), à effacer.
- **Kwata, détail du catalogue :** la colonne « canaux » d'`observations.csv` dit stéréo pour 60 fichiers m4a qui sont mono ; à corriger à l'occasion.

## 8. Processus en arrière-plan (04/12, 12 h)

| Processus | État |
|---|---|
| Logits Perch 2.0 (60 classes, Iris Xe) | en cours depuis le 03/12 à 19 h 23 ; 44 600 enregistrements sur 107 295 (41,6 %), 17,9 fenêtres/s ; fin estimée le 05/12 vers 11 h |
| Téléchargement des jeux de données | terminé (tirs 1,3 Go, pluie 1,3 Go, kwata 0,3 Go) |
| Encodage BirdNET 3.0.1 | arrêté depuis le 03/12 vers 18 h 45, non relancé |
| Agents | aucun ; bloqués jusqu'au 07/12 à 14 h |

Suivre les logits :

```powershell
Get-Content C:\Users\ll34272\Grenouille\rapports\logits_perch_v2.log -Tail 3
```
