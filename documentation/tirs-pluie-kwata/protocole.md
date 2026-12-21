# Protocole des cibles tirs, pluie et kwata

Brouillon du 04/12/2026, à relire par Léonard. Première étape des trois détecteurs `detecteurs/Gunshot`, `detecteurs/Rain` et `detecteurs/Kwata` : quoi écouter, comment tirer les extraits à écouter sur les logits de Perch 2.0, et ce qu'on pourra en estimer. Sources : `documentation/biblio/etat-de-l-art-coups-de-feu-pluie-kwata.md` (et ses notes brutes), `documentation/biblio/jeux-de-donnees-coups-de-feu-pluie-kwata.md`, `documentation/tirs-pluie-kwata/logits-partiels/` (premier regard sur 15,5 % du corpus, `scripts/tirs_pluie_kwata/explorer_logits.py`).

État de rédaction : chaque section cible a été rédigée, critiquée par deux relecteurs adverses (un statisticien d'enquête, un bioacousticien de terrain), puis révisée. La méthode commune est restée au stade du brouillon : sa révision et l'assemblage final ont été coupés par la limite d'usage hebdomadaire. Ses 62 critiques, non encore traitées, sont dans `protocole-critiques-commun.md`. Les sections n'ont donc pas été harmonisées entre elles : redites, et parfois des choix différents d'une section à l'autre (ex. unité de tirage), à trancher. Les chiffres viennent des fichiers cités ; ceux de la méthode commune n'ont pas été recontrôlés.

Fait marquant pour les trois cibles : le corpus ONF n'a aucune donnée de nuit (enregistrements de 2 min qui commencent tous entre 5 h et 19 h, heure locale).

## Méthode commune

Cette méthode vaut pour les trois cibles du protocole : les coups de feu (code `coup_de_feu`, `detecteurs/Gunshot`), la pluie (`pluie`, `detecteurs/Rain`) et le kwata, *Ateles paniscus* (`kwata`, `detecteurs/Kwata`), soit deux événements non biologiques et une espèce. Elle s'appuie sur les logits de Perch 2.0 en cours de calcul (`scripts/encodage/logits_perch_v2.py`) et sur le tirage déjà écrit par une autre session (`scripts/tirs_pluie_kwata/tirer_files.py`, non committé) : elle en reprend le plan et signale ce qu'il ne fait pas encore. Ce qui change d'une cible à l'autre (score de tri, strates, contexte d'écoute, étiquettes) est un paramètre de la méthode, proposé ici et à trancher (§ 8). Les estimateurs du § 3 ne sont pas encore codés : ils sont à écrire en fonctions testées, sur le modèle de `inventaire.weighted_prevalence`, pour que chaque chiffre se rejoue. Toutes les heures sont données à l'heure locale de Guyane (UTC−3).

### 1. Unité d'échantillonnage et d'annotation

- **Unité tirée : la fenêtre de 5 s des logits.** Ce sont les fenêtres du stock Perch 2.0 dont le début est un multiple de 5 s, plus la dernière si la fin n'est pas couverte, avec le même `window_id` et la même piste que le stock (docstring de `logits_perch_v2.py`). Un enregistrement de 2 min en a 24 (398 472 fenêtres pour 16 600 enregistrements, `logits-partiels/echantillon.json`). Le corpus en a environ 2,58 millions (107 295 × 24, calcul), et une heure d'audio en a 720.
- **Pourquoi la fenêtre et pas l'enregistrement.** Le logit est calculé par fenêtre : c'est la seule unité où le tri par score est exact. Trier des enregistrements par leur meilleure fenêtre ferait écouter 2 min pour une seule fenêtre utile. Limite : la fenêtre ne donne pas directement la présence par enregistrement, qui demande d'écouter des enregistrements entiers (§ 2 et 3).
- **Extrait d'écoute : la fenêtre tirée et son contexte.** Le plan fixe un contexte avant et après (`contexte_avant_s`, `contexte_apres_s`), coupé aux bords de l'enregistrement. Pour les coups de feu et le kwata, je propose 5 s avant et 5 s après, soit 15 s. Un tir enregistré en forêt dure de 0,1 à 1,5 s (Dobbins et al. 2020). Un hennissement d'*A. geoffroyi* dure de 0,4 à 3,5 s, et la réponse vient 0,44 à 3,30 s plus tard (Ordóñez-Gómez et al. 2019, n = 566 cris) : le contexte montre un cri coupé au bord de la fenêtre et ses réponses. Pour la pluie, je propose 10 s avant et 10 s après, soit 25 s : distinguer une averse de l'égouttement qui la suit demande d'entendre la continuité, et hardRain juge des fichiers de 15 s (Metcalf et al. 2020). Limite : aucune source ne fixe la durée d'écoute elle-même ; à revoir sur les 20 premiers extraits.
- **Ce qu'on note.** Tous les intervalles de la cible dans l'extrait entier (début, fin, étiquette du § 7), pas seulement dans la fenêtre tirée. Une file de source « plan » enregistre l'extrait entier comme écouté (DECISIONS n° 196) : tout ce qui n'y est pas tracé devient du fond dans la base où l'on annote.
- **Label de la fenêtre tirée, seul lu par les estimateurs.** C'est celui que la règle de l'apprentissage (`interval_labels`, avec les zones tampons de la cible dans son `cibles.yaml`) donne à cette fenêtre : positive, négative, ou « bord » quand elle ne touche qu'un bord d'intervalle. Une fenêtre « bord » compte comme positive dans une estimation et comme négative dans l'autre, et les deux sont rapportées. L'écarter serait une non-réponse liée à l'étiquette, donc un biais. `<code>_uncertain` se traite de la même façon (négatif dans l'estimation principale, positif dans la variante) et passe toujours en double écoute (§ 7).
- **Le contexte sert à l'apprentissage, jamais aux estimateurs.** Les fenêtres voisines reçoivent leur label des mêmes intervalles (grilles de 5 s et de 3 s des encodeurs). Mais leur probabilité d'inclusion dépend des fenêtres tirées à côté, et elle n'est pas calculée.

### 2. Plan de sondage stratifié sur le score de Perch

Le plan a deux phases, sur le modèle du tirage en deux phases pour stratifier (Cochran 1977, ch. 12 ; Särndal et al. 1992, ch. 9).

- **Phase 1, les enregistrements.** Le calcul des logits passe les N = 107 295 enregistrements du stock Perch 2.0 dans un ordre aléatoire figé (graine 20261203, `ordre.csv`). Les n premiers traités forment donc un échantillon aléatoire simple sans remise, de probabilité n/N (docstring de `logits_perch_v2.py`). Un fichier introuvable arrête le calcul et un fichier illisible est noté : 0 échec sur 16 600. Le préfixe est figé au moment du tirage, et sa taille est écrite dans le `LISEZMOI.md` de la file. Depuis le 21/12/2026, des enregistrements entrés au stock après le tirage de l'ordre arrêtent le calcul : `--etendre` les ajoute à la fin, dans une permutation à eux (le préfixe d'avant reste un échantillon aléatoire simple de l'ancien corpus, l'extension est notée dans `manifeste.json`), `--sans-nouveaux` les laisse de côté.
- **Phase 2, les fenêtres.** Pour chaque cible, on calcule un score par fenêtre (une colonne de logits, ou le max, la somme ou la différence de plusieurs colonnes : `plan.score`). On découpe des strates en quantiles de ce score, calculés sur toutes les fenêtres du préfixe. Puis on tire n_h fenêtres au hasard, sans remise, parmi les N_h de chaque strate h. Probabilité d'inclusion d'une fenêtre : π = n/N × n_h/N_h (colonne `prob_tirage`). Son poids est d = 1/π.
- **Le score ne règle que l'efficacité.** π est connu quel que soit le score. Les estimateurs restent donc sans biais même si le logit trie mal ; ses défauts ne font qu'élargir les intervalles. C'est ce qui permet de partir de logits jamais évalués sur ces cibles (état de l'art, § 4). À l'inverse, ne vérifier que les fenêtres à score élevé biaiserait le rappel (biais de vérification, Begg et Greenes 1983) : d'où la strate basse.
- **Base de sondage : le stock Perch de Blanci, pas le corpus des trois détecteurs.** Le stock ne contient que les enregistrements gardés par le contrôle qualité de Blanci, qui écarte `muffled` (`qc.exclude` de `config/default.yaml`). Un enregistrement dont une seule piste est étouffée est lu sur l'autre. Les trois détecteurs, eux, gardent `muffled` (`qc.exclude` de leur `detecteur.yaml`). Les enregistrements étouffés sont donc hors du tirage. Première conséquence : le comptage des cris de kwata sur des micros `muffled` que propose `detecteurs/Kwata/README.md` ne pourra pas se faire sur ces files. Deuxième conséquence : pour la pluie, l'eau sur le micro qui produit un épisode « étouffé » (README de Rain) échappera au tirage, et la prévalence sera sous-estimée d'autant. Nombre d'enregistrements concernés : à mesurer.
- **Strates (proposition).** Pour les cibles rares (coups de feu, kwata), quatre strates : S1 au-dessus du quantile 99,9 %, S2 de 99 à 99,9 %, S3 de 90 à 99 %, et S4 sous 90 %. S4 est la strate basse, tirée au hasard pour chercher les manqués. Sur le préfixe actuel, cela donne N_1 = 398, N_2 = 3 587, N_3 = 35 862 et N_4 = 358 625 fenêtres (bornes arrondies comme dans `tirer_files.py`). La pluie est une cible fréquente : 30 % des fenêtres dépassent un logit `Rain` de 4 (`classes.csv`). Pour elle, je propose cinq strates plus régulières : au-dessus de 99 %, de 90 à 99 %, de 70 à 90 %, de 30 à 70 % et sous 30 %.
- **Allocation (proposition, 150 fenêtres par cible).** Coups de feu et kwata : 50, 40, 30 et 30 fenêtres de S1 à S4. Pluie : 30 par strate. L'allocation de Neyman (n_h proportionnel à N_h × l'écart-type de la strate ; Neyman 1934) est optimale pour estimer une prévalence. Mais pour une cible rare, elle mettrait presque tout dans S4, où l'on n'entendrait presque rien. Or la première file doit d'abord dire si le logit trie, et récolter des positifs. Poids qui en découlent sur le préfixe actuel (N/n = 6,46) : environ 51 dans S1, 580 dans S2, 7 730 dans S3 et 77 300 dans S4.
- **Enregistrements entiers.** En plus, on tire m enregistrements au hasard dans le préfixe et on les écoute en entier, avec π = m/N (option `enregistrements_entiers`). Je propose 20 enregistrements pour la pluie, 10 pour les coups de feu et 10 pour le kwata (voir § 3).
- **Une fenêtre par enregistrement ?** Les positifs se regroupent. Les 50 plus hautes fenêtres du kwata viennent de 33 enregistrements, et 32 d'entre elles sont à Mataroni (`kwata_meilleures.csv`). Celles des tirs viennent de 40 enregistrements, dont 22 fenêtres à CDR (`tirs_meilleures.csv`). L'option `une_fenetre_par_enregistrement` donne des positifs plus indépendants, mais rend π approché (le script le signale) ; on retrouverait π en rejouant le tirage par simulation (Fattorini 2006). Pour la première file, je propose le tirage simple, à π exact, et de compter les positifs par enregistrement et par événement pour l'apprentissage.
- **Paramètres proposés du plan (`--plans` de `tirer_files.py`) :**

| Paramètre | Coups de feu | Pluie | Kwata |
|---|---|---|---|
| score | colonne `Gunshot_and_gunfire` | colonne `Rain` | colonne `Ateles paniscus` |
| strates (quantiles) | 0,999–1 ; 0,99–0,999 ; 0,90–0,99 ; 0–0,90 | 0,99–1 ; 0,90–0,99 ; 0,70–0,90 ; 0,30–0,70 ; 0–0,30 | comme les coups de feu |
| n_h | 50 / 40 / 30 / 30 | 30 par strate | 50 / 40 / 30 / 30 |
| enregistrements entiers | 10 | 20 | 10 |
| contexte avant / après | 5 s / 5 s | 10 s / 10 s | 5 s / 5 s |
| une fenêtre par enregistrement | non | non | non |

- **Pourquoi ces scores.** Coups de feu : `Gunshot_and_gunfire` est la classe nommée. Les plus hautes fenêtres ont aussi `Explosion` vers 9 à 11, et les deux classes sont corrélées à 0,787 (`correlations.csv`) : le max des deux est l'alternative. Pluie : `Rain` est peu sélectif (corrélé à 0,947 avec `Water`), mais un score n'a pas besoin d'être sélectif quand la cible est fréquente. Kwata : `Ateles paniscus`, dont le quantile 99,9 % vaut 2,36.
- **Ce que `tirer_files.py` ne fait pas encore.** Il écrit par défaut dans `detecteurs/Blanci/annotations/files_ecoute/` (le dossier de Blanci), avec les identifiants de la base de Blanci : il faut le rediriger (`--dossier`) si l'on annote dans la base d'un détecteur (§ 7, option A). Il ne calcule pas non plus la probabilité d'une fenêtre tirée par plusieurs files (formules du § 4 et du § 7, option C).

### 3. Estimateurs et intervalles

Notations :

- S : les fenêtres tirées et écoutées ; y = 1 si la fenêtre tirée est positive, et s est son score.
- p̂_h : la part de positifs parmi les n_h fenêtres écoutées de la strate h.
- F : le nombre de fenêtres du préfixe, et F(t) le nombre de celles dont le score dépasse le seuil t. Les deux sont connus, puisque tous les scores du préfixe le sont.
- H : les heures d'audio du domaine (environ 3 577 h pour le corpus, soit 107 295 × 2 min).

Les estimateurs :

- **Positifs du corpus** (Horvitz et Thompson 1952 ; estimateur stratifié, Cochran 1977, ch. 5) : T̂ = Σ_S d·y = (N/n) × Σ_h N_h p̂_h.
- **Prévalence**, c'est-à-dire la part des fenêtres de 5 s qui contiennent la cible : p̂ = Σ_h (N_h/F) p̂_h.
- **Précision au seuil t** : P̂(t) = T̂(t) / [(N/n) F(t)], où T̂(t) = Σ d·y sur les fenêtres tirées de score ≥ t. Le dénominateur est connu, pas estimé. Les seuils sont d'abord pris aux bornes des strates (quantiles 99,9, 99 et 90 %) : P̂ y est alors la moyenne des p̂_h au-dessus du seuil, pondérée par N_h.
- **Rappel au seuil t** : R̂(t) = T̂(t) / T̂.
- **Fausses alarmes par heure d'audio** : [(N/n) F(t) − T̂(t)] / H. Repère : un seuil au quantile 99,9 % garde 0,72 fenêtre par heure d'audio (720 × 0,001), un seuil au quantile 99 % en garde 7,2, et au quantile 90 % il en garde 72. Les fausses alarmes en sont la part 1 − précision. Points de comparaison : 145 faux positifs par heure pour le détecteur de tirs embarqué de Prince et al. 2019, et 46 à 77 pour CLAP en chaîne complète (Saripalli et al. 2026). Limite : une heure d'audio n'est pas une heure de terrain (d'après les noms de fichiers, le programme enregistre 2 min par demi-heure ; à vérifier).
- **AP pondérée.** On range les fenêtres positives tirées par score décroissant, et AP = Σ_k (d_k / T̂) × P̂(s_k). Chaque positif pèse sa part du total estimé, multipliée par la précision au-dessus de son score. C'est un estimateur par quotient : léger biais, mais consistant. Le même calcul vaut pour le score d'une tête entraînée plus tard, car π ne dépend que du plan, pas du score évalué. Il est toutefois moins précis : une tête qui fait monter des fenêtres que le logit laissait en S3 ou S4 s'appuie sur peu de fenêtres tirées.
- **Domaines** (un site, une campagne, une tranche horaire) : mêmes formules, avec des sommes restreintes au domaine et F_d(t) et H_d connus (Särndal et al. 1992, ch. 10). Pas besoin d'un nouveau tirage, mais il y a peu de fenêtres par domaine.
- **Présence par enregistrement** : les fenêtres tirées seules ne la donnent pas, il faudrait les 24 fenêtres. Elle vient des enregistrements entiers (π = m/N).

Intervalles à 95 % :

- **Précision d'une strate, ou à un seuil qui ne prend qu'une strate** : intervalle de Wilson (Wilson 1927 ; déjà retenu pour A. blanci, DECISIONS § 6). À 0 ou n_h positifs : Clopper–Pearson (1934), ou la règle de trois, 3/n_h (Hanley et Lippman-Hand 1983).
- **Prévalence, précision et rappel à un seuil, AP** : bootstrap stratifié, de 2 000 à 4 000 tirages. Dans chaque strate, on retire avec remise n_h fenêtres parmi les n_h écoutées, et l'on prend l'intervalle des percentiles. Ce bootstrap sous-estime la variance d'un facteur (n_h − 1)/n_h, soit 3 % à n_h = 30, et cela se corrige (Rao et Wu 1988). Attention : `inventaire.weighted_prevalence` rééchantillonne les enregistrements d'un niveau, pas les fenêtres d'une strate de tirage ; à adapter.
- **Première phase.** La variance due au tirage des enregistrements est négligeable pour la pluie (16 600 enregistrements, cible répandue). Elle ne l'est pas pour les cibles rares, dont les positifs tiennent dans quelques dizaines d'enregistrements du préfixe. Le bootstrap rééchantillonne alors aussi les enregistrements du préfixe, avec leurs fenêtres tirées ; la validité de cette procédure est à vérifier par simulation.
- **Strate sans positif.** Le bootstrap y donne une variance nulle, ce qui est faux. On y remplace donc p̂_h par sa borne haute de Clopper–Pearson, ce qui donne une borne pessimiste du rappel.

**Ce qu'on ne peut pas estimer pour une cible très rare : le rappel à la prévalence réelle.** Voici les chiffres du préfixe actuel, avec l'allocation 50 / 40 / 30 / 30 :

- Si la précision de S1 vaut 0,5, le corpus compte environ 1 290 fenêtres positives au-dessus du quantile 99,9 % (6,46 × 398 × 0,5).
- Un seul positif parmi les 30 fenêtres de S4 pèse 77 300 fenêtres : le rappel estimé à ce seuil tombe alors sous 2 %.
- Si l'on ne trouve aucun positif dans S4 (0 sur 30), la règle de trois borne seulement la part de positifs de S4 à 0,10. Cela laisse jusqu'à environ 232 000 fenêtres manquées : le rappel n'est minoré qu'à 0,6 %.
- Pour minorer le rappel à 0,5, il faudrait écouter environ 5 400 fenêtres de S4 sans y trouver un seul positif (3 / 5,6·10⁻⁴), soit 7,5 h d'audio, et davantage si la précision de S1 est plus basse.

Pour les coups de feu et le kwata, on rapporte donc la précision et le nombre de positifs au-dessus de chaque seuil, le rappel restreint aux strates S1 à S3, et à côté la borne des manqués de S4 ; jamais un rappel ponctuel. Pour la pluie, le rappel s'estime normalement.

Comment compenser :

- **Jeux externes annotés** : ils donnent le rappel du score sur des positifs connus (tirs du Belize, Katsis et al. 2022 ; pluie forte de hardRain, Metcalf et al. 2020). C'est une sensibilité à des positifs venus d'ailleurs, pas le rappel sur le corpus de l'ONF (§ 5).
- **Enregistrements entiers tirés au hasard** (π = m/N) : ils sont sans biais, mais presque toujours vides pour une cible rare ; 0 sur 10 borne seulement la prévalence par enregistrement à 30 %. Ils sont utiles pour la pluie, et pour voir comment les positifs se répartissent sur 2 min (règle d'agrégation de Rain : 5 fenêtres positives sur 10 s, non sourcée).
- **Positifs trouvés par une autre voie, indépendante du score** : tirs de contrôle à distance connue, comme au Belize, à Korup et en forêt atlantique (état de l'art, § 5), qui donnent en plus une courbe de détection selon la distance ; groupes de kwatas observés par l'ONF pendant l'enregistrement. Ils donnent le rappel sur ces positifs-là.
- **Deux scores aussi indépendants que possible.** Perch 2.0 et BirdNET+ V3.0 ont tous deux `Ateles paniscus`, et l'on peut opposer `Gunshot_and_gunfire` à `Gun` ; les logits de BirdNET ne sont pas encore calculés. Une capture-recapture estime alors le total de positifs. Mais les deux scores manquent les mêmes cris faibles, ce qui surestime le rappel : le résultat est à rapporter comme une borne haute.

### 4. Tailles d'échantillon, arrêt et extension

Intervalle de Wilson à 95 % de la précision d'une strate, selon n_h et la part observée p̂ (calcul) :

| n_h | p̂ = 0 | p̂ = 0,1 | p̂ = 0,3 | p̂ = 0,5 |
|---|---|---|---|---|
| 30 | 0 – 0,11 | 0,03 – 0,26 | 0,17 – 0,48 | 0,33 – 0,67 |
| 40 | 0 – 0,09 | 0,04 – 0,23 | 0,18 – 0,45 | 0,35 – 0,65 |
| 50 | 0 – 0,07 | 0,04 – 0,21 | 0,19 – 0,44 | 0,37 – 0,63 |

**Ce que donnent 150 extraits par cible :**

- La précision de chaque strate, à ± 0,13 à 0,17 près au pire (p̂ = 0,5). C'est assez pour dire si le logit trie : à n_h = 50, une S1 à 0,5 et une S1 à 0,1 ont des intervalles disjoints (0,37–0,63 contre 0,04–0,21).
- Des positifs en nombre inconnu. Pour les cibles rares, le tableau ci-dessous en donne l'ordre de grandeur selon des précisions supposées par strate.
- Pas de rappel pour les cibles rares (§ 3).
- Pas d'estimation par site : 150 fenêtres réparties sur 10 sites ne suffisent pas.

| Scénario (hypothèse, non mesurée) | Précision S1 / S2 / S3 / S4 | Positifs attendus sur 50 / 40 / 30 / 30 |
|---|---|---|
| pessimiste | 0,10 / 0,02 / 0,005 / 0 | ≈ 6 |
| médian | 0,30 / 0,05 / 0,01 / 0 | ≈ 17 |
| optimiste | 0,60 / 0,15 / 0,02 / 0,001 | ≈ 37 |

Repère pour ces hypothèses : Perch 2.0 utilisé tel quel obtient une AP de 0,12 à 0,52 sur trois primates africains (Dubus et al. 2026). Une AP n'est pas une précision de strate : seul l'ordre de grandeur sert ici.

- **Temps d'écoute.** Il faut 150 × 15 s = 37,5 min d'audio pour les coups de feu et le kwata, et 150 × 25 s = 62,5 min pour la pluie, plus les enregistrements entiers (20 à 40 min). Tracer et décider multiplie ce temps par 2 à 2,5 (A. blanci : 1 min par extrait de 30 s, DECISIONS § 5.6 ; lot 1 de 424 extraits de 30 s budgété à 8 à 10 h). Cela fait environ 2 h par cible rare et 3 h 30 à 4 h pour la pluie, soit environ 8 h en tout, plus la double écoute. À mesurer sur les 20 premiers extraits.
- **Le budget de 150 par cible est justifié pour une première file, pas au-delà.** Il suffit à trois choses : savoir si le logit trie, fixer la définition des étiquettes sur des cas réels, et récolter les premiers positifs. Il ne suffit ni au rappel des cibles rares, ni aux estimations par site, ni sans doute à l'apprentissage du kwata. Pour les gibbons, 40 cris donnent un F1 de 0,70, et un SVM plafonne au-dessus de 160 extraits par classe (Clink et al. 2023) ; le scénario médian n'en donne que 17. Le même total pour les trois cibles se discute aussi : la pluie, fréquente, a besoin de fenêtres réparties sur toute l'échelle du score, le kwata de fenêtres en haut de l'échelle. D'où des allocations différentes pour un même budget.
- **Arrêt en cours de file.** On écoute dans l'ordre mélangé du `candidats.csv`, par paquets de 50. S'arrêter au milieu reste valide : l'ordre a été mélangé sans regarder les étiquettes, donc ce qui est écouté dans une strate est un tirage simple de ce qui y a été tiré. Il suffit alors de remplacer n_h par le nombre de fenêtres écoutées. En revanche, on n'arrête jamais une strate parce qu'on y a trouvé, ou pas, des positifs : l'arrêt dépend des comptes, pas des étiquettes.
- **Extension en fin de file (proposition, par cible) :**
  - E1, le score trie mais les positifs manquent : si la borne basse de Wilson de S1 est ≥ 0,3 et qu'on a moins de 40 positifs venus d'au moins 3 sites, on tire une nouvelle file en S1–S2 sur le préfixe d'alors. Le seuil de 40 vient de Clink et al. 2023 ; « plusieurs micros » est la condition du clic 2 dans les README des détecteurs ; « 3 sites » est un jugement.
  - E2, des manqués : s'il y a au moins un positif en S4 ou dans un enregistrement entier, le score en laisse passer. La file suivante renforce S3–S4 et essaie un autre score (max ou différence de classes), ou bien la première tête apprise, par tours successifs (Batist et al. 2024).
  - E3, le score ne trie pas : si la borne haute de Wilson de S1 est < 0,1, on cesse de trier sur ce logit.
  - E4, l'évaluation : on étend les sites de test jusqu'à connaître la précision au seuil retenu à ± 0,1 près, soit environ 96 fenêtres tirées au-dessus du seuil (1,96² × 0,25 / 0,1², au pire p = 0,5).
  - Fin de la récolte : quand l'AP pondérée gagne moins de 0,02 sur deux tours (règle d'A. blanci, DECISIONS § 5.9).
- **Files successives.** Deux files tirées indépendamment sur des préfixes emboîtés n₁ ≤ n₂ forment un seul échantillon de probabilité connue : π = n₁/N × [1 − (1 − a)(1 − b)] + (n₂ − n₁)/N × b, où a et b sont les parts tirées (n_h/N_h) dans la strate de la fenêtre pour chacune des deux files. Une fenêtre tirée deux fois ne s'écoute qu'une fois. Limite : les bornes des strates dépendent du préfixe ; on les tient pour fixes, comme dans tout tirage en deux phases.

### 5. Évaluation

- **Sites tenus à l'écart.** L'apprentissage et le test n'ont jamais de site en commun. Les dix sites sont très inégaux (148 à 3 624 enregistrements dans le préfixe, `*_sites.csv`) et viennent de deux campagnes. Deux options :
  - (a) Des sites fixés avant toute écoute, par exemple RNRT (le site tenu à l'écart pour A. blanci, DECISIONS n° 196) plus un site de 2023-2024 suivi pendant un an (Kaw, Molokoi ou Trésor), pour que le test couvre les saisons. Le logit `Rain` moyen va en effet de 1,80 en octobre 2024 à 5,17 en mai 2024 (`pluie_mois.csv`).
  - (b) Une validation croisée qui laisse un site de côté à chaque pli : chaque positif sert alors une fois au test.

  Les positifs du kwata se concentrent à Mataroni, ceux des tirs à CDR. Avec (a), un site de test qui en a peu ne mesure rien. Je propose donc (b) pour comparer encodeurs et têtes, et (a) pour le chiffre final, sur un jeu gelé jamais entraîné.
- **Limites des sites.** Un même enregistreur a servi sur plusieurs sites (2LA05206 à CDR, à Gabaret et à Pai : `tirs_meilleures.csv`, `kwata_meilleures.csv`) : tenir un site à l'écart ne tient pas l'appareil à l'écart. Et un même événement est entendu par plusieurs micros d'un site : parmi les 50 plus hautes fenêtres de tirs, cinq micros de CDR ont capté quelque chose le 27/12/2025 entre 15 h 30 et 15 h 32. Il faut donc aussi compter les événements.
- **Prévalence réelle.** Toutes les mesures sont repondérées au taux du corpus (§ 3), jamais lues sur des jeux équilibrés. C'est le passage à la prévalence réelle qui fait tomber la précision de 0,85 à 0,57 pour les tirs au Belize, et de 53 % à environ 5 % pour les cris d'*Ateles* (Katsis et al. 2022 ; Lawson et al. 2023).
- **Métriques** (les mêmes que pour A. blanci, DECISIONS § 6) : AP pondérée ; précision et rappel par fenêtre, et par enregistrement sur les enregistrements entiers ; rappel à précision ≥ 0,1 et ≥ 0,5 là où il s'estime ; fausses alarmes par heure d'audio. Toujours avec le nombre de positifs et de sites. Rejetées : exactitude, AUROC, F1 au seuil 0,5. Un seuil propre à chaque site.
- **Évaluer une tête entraînée.** La première file est stratifiée sur le logit. Elle évalue sans biais n'importe quel score, mais mal un score qui classe autrement. Pour une tête, il faut tirer une file sur les sites de test, stratifiée sur son propre score (π connu), et la combiner aux précédentes (§ 4).
- **Ce que mesurent les jeux externes, et ce qu'ils ne mesurent pas :**

| Jeu | Ce qu'il mesure | Ce qu'il ne mesure pas |
|---|---|---|
| Tirs du Belize (Katsis et al. 2022 ; 749 tirs, environ 35 000 fonds ; AudioMoth à 8 kHz ; CC BY 4.0) | le rappel sur des tirs de forêt tropicale ; les fausses alarmes sur ses fonds ; le transfert vers une autre région et un autre capteur | la précision au taux de l'ONF ; les faux amis guyanais ; les tirs faibles, car les extraits sont ceux qu'a retenus le détecteur embarqué de Prince et al. (environ 0,57 de vrais positifs jusqu'à 800 m) ; rien au-dessus de 4 kHz, et l'écart que cela crée pour Perch (32 kHz) n'est pas mesuré |
| Tirs du Vietnam (Vu et al. 2024, Zenodo 13893977) | le transfert ; un jeu de test riche en bruits | rien de chiffré sur le jeu lui-même : nombre d'extraits et fréquence d'échantillonnage non publiés |
| hardRain (Metcalf et al. 2020 ; fichiers de 15 s, Brésil, Java…) | le rappel sur la pluie forte, dont 29 sites d'Amazonie | la pluie faible et l'égouttement, non étiquetés ; un seul observateur, sans pluviomètre |
| ESC-50 (`rain`, `thunderstorm`) | rien d'utile à l'évaluation : ce sont des extraits propres | tout ce qui tient à la canopée |
| Kwata : sept enregistrements iNaturalist (dont trois en Guyane) et la Macaulay Library | que le logit réagit à des cris attestés | rien de chiffré : 7 sur 7 donne un intervalle de Wilson de 0,65 à 1 |

Aucun de ces jeux ne mesure la nuit, les fonds de Guyane, ni la précision à la prévalence de l'ONF.

### 6. Aucune donnée de nuit

Tous les enregistrements du corpus commencent entre 5 h et 19 h. Dans le préfixe, on en compte 755 à 5 h et 770 à 19 h, contre 1 128 à 1 211 aux autres heures (`tirs_heures.csv`). Toutes les estimations (prévalence, précision, fausses alarmes, rappel) ne valent donc que pour le jour, de 5 h à 19 h. Les heures de pic des trois détecteurs, laissées à toute la journée (`[[0, 24]]`), ne peuvent pas être testées sur ce corpus.

- **Coups de feu.** Le braconnage est presque exclusivement nocturne au Belize (Prince et al. 2019) et aux deux tiers nocturne à Korup (Astaras et al. 2017, d'après Astaras et al. 2020) ; rien n'est publié pour la Guyane. Le corpus de l'ONF ne voit que la chasse de jour : un indice qu'on en tirerait est un indice de jour, sans moyen d'estimer la part de nuit. Appliqué à des enregistrements de 24 h, un détecteur rencontrerait des fonds jamais vus (insectes et anoures nocturnes), avec des fausses alarmes de nuit inconnues. Il faut des enregistrements de nuit d'une autre source avant tout usage de nuit.
- **Pluie.** La pluie de nuit échappe au corpus. Or la covariable utile pour les anoures est la pluie des 24 à 72 h précédentes (Ulloa et al. 2019, montagne de Kaw), et elle ne peut pas se calculer sur ces seuls enregistrements. Il faudrait une source extérieure (pluviomètre, station de Météo-France), dont la disponibilité n'est pas vérifiée. De plus, une tête apprise de jour n'a jamais entendu la pluie sous les chœurs nocturnes.
- **Kwata.** C'est la cible la moins touchée, si le kwata crie surtout de jour. Ce n'est pas sourcé dans le dépôt : le suivi d'Osa enregistrait aussi de 21 h à 3 h, sans rythme d'émission publié (Lawson et al. 2023). L'aube et le soir sont moins couverts (les heures de 5 h et de 19 h comptent environ un tiers d'enregistrements de moins).
- **Pour les trois cibles**, les négatifs d'apprentissage ne contiennent aucun paysage sonore de nuit.

### 7. Annotation

**Où annoter.** Le poste d'un détecteur autre que Blanci demande une base propre (`detecteurs/README.md`), alors que les enregistrements de l'ONF sont dans la base de Blanci. Trois options :

| Option | Comment | Pour | Contre |
|---|---|---|---|
| A. Une base propre à chaque détecteur, sur le corpus de l'ONF | dans `detecteurs/<Nom>/local.yaml` (jamais committé) : `paths.raw` pointe vers la racine des enregistrements de l'ONF (c'est permis : `kit/core/config.py` ne protège pas `raw`, car « un détecteur (Rain, Gunshot) peut partager le corpus de l'ONF ») ; `audio.renamed` et `audio.channel_rules` sont repris de Blanci, pour retrouver les fichiers et lire la piste de Perch ; `recorder.recording_id` est choisi avant le premier inventaire (`name` : mêmes identifiants que Blanci et les logits ; `path`, le défaut : jointure par chemin). Puis clic 1, file écrite dans `detecteurs/<Nom>/annotations/files_ecoute/`, et clic 4 | le sens est juste : ce qui n'est pas tracé n'est du fond que pour cette cible ; la base de Blanci reste intacte ; la même base sert ensuite aux clics 2 et 3 | trois inventaires du corpus (durée à mesurer) ; l'arborescence que lit l'inventaire générique (`<jeu>/<site>/<micro>/`) n'est sans doute pas celle des disques (`Projet blanci 2025/RELEVE 3 Mataroni - 06-13 janv 2026/2LA04429_RB05/Data/…`) : il faut garder le site de la base de Blanci (colonne `site` de la file) pour les strates et les sites de test ; à vérifier sur un essai |
| B. La base de Blanci, dans un projet du poste | un projet du poste (`annotations/projets/<nom>/` : en-tête, étiquettes, files) ; tirs et kwata en étiquettes `custom_…` ; la pluie avec la classe `rain` déjà présente (correspondance `rain → pluie` de Rain) ; export ensuite vers chaque détecteur (`annotations_recues/`, import `--partiel`, correspondance `custom_kwata → kwata`) | immédiat : base, identifiants et `tirer_files.py` servent tels quels | un extrait enregistré déclare fond tout ce qui n'y est pas tracé, A. blanci compris (DECISIONS n° 196 ; `other_label` de `append_span`) : il faut donc aussi tracer chaque A. blanci entendu, sinon de faux négatifs entrent dans les données d'A. blanci ; les annotations ne gardent pas la trace du projet (`projets.py`) ; l'export est à écrire |
| C. Un dossier d'écoute commun aux trois cibles, jamais entraîné | un dossier de détecteur à trois cibles, servant seulement à écouter ; chaque extrait reçoit les trois réponses ; export ensuite vers les trois détecteurs | une seule écoute pour les trois cibles. Les trois files, tirées indépendamment (graines distinctes), forment pour chaque cible un échantillon de probabilité exacte : π = n/N × [1 − Π_k (1 − n_h,k / N_h,k)]. Chaque cible reçoit ainsi environ 450 fenêtres étiquetées au lieu de 150, pour 450 extraits écoutés. L'annotateur ignore aussi quelle cible la file cherche | une quatrième base ; un extrait plus long à juger, avec un seul contexte pour les trois cibles ; jamais d'apprentissage dessus, puisqu'une fenêtre y est positive dès qu'une des trois cibles y est |

Recommandation : A pour la première file. B ne vaut qu'en dépannage, et son coût caché, ce sont les faux négatifs d'A. blanci. C vaut si l'écoute simultanée des trois cibles se révèle tenable sur les 20 premiers extraits (non mesuré).

**Étiquettes.** Le poste propose `<code>`, `<code>_chorus` et `<code>_uncertain`, puis les classes hors cibles de `workbench.OTHER_ANSWERS` :

| Cible | `<code>` | `<code>_chorus` | `<code>_uncertain` | Qualité A / B / C (proposée) | Faux amis à nommer (`false_friend` avec commentaire, ou `custom_…`) |
|---|---|---|---|---|---|
| coups de feu | un tir : la détonation et sa queue | plusieurs tirs dans l'intervalle | un bruit impulsif qui peut être un tir | A net et proche, C lointain | tonnerre, branche ou arbre qui tombe, coup sourd, pic, goutte, insecte contre le micro, voix, feu d'artifice (état de l'art, § 1) |
| pluie | de la pluie qui tombe, audible | sans objet : ne pas l'employer | pluie faible douteuse | A forte (elle masque le reste : c'est la cible de hardRain), B modérée, C faible | égouttement après l'averse, ruisseau, vent, chœurs d'insectes (README de Rain) ; ne jamais répondre par la classe `rain` du poste, qui fait doublon |
| kwata | un cri attribué au kwata | plusieurs individus qui se répondent | un cri d'*Ateles* probable, ou d'un primate indéterminé | comme pour A. blanci | hurleurs, sapajous, saïmiris, oiseaux à cris modulés, sifflets humains (README de Kwata) |

**Double écoute.** Un second annotateur réécoute sans voir ni le premier label ni le score. Il reprend 100 % des positifs et des douteux, et 20 % des négatifs, tirés au hasard dans chaque strate (comme le paquet d'A. blanci, DECISIONS § 5.7), soit environ 30 à 60 extraits par cible. On mesure l'accord sur les positifs, 2a / (2a + b + c), qui ne se laisse pas gonfler par les négatifs faciles, et l'accord brut, avec le tableau croisé (`workbench.agreement`, qui projette sur la grille de 3 s : le calcul est à refaire sur la fenêtre de 5 s tirée). Le kappa n'est qu'un chiffre secondaire, car il est instable quand une classe est rare (Feinstein et Cicchetti 1990). Un désaccord sur un positif fait réécouter la strate, et la réponse retenue s'ajoute comme nouveau label (la base est en ajout seul). Limite : la double écoute ne porte que sur un échantillon, avec un seul second annotateur.

**Écoute aveugle au score.** `tirer_files.py` mélange la file et n'y met ni score ni strate. `tirage.csv` et le tableau des strates du `LISEZMOI.md` ne s'ouvrent qu'après l'écoute, et le poste n'affiche pas les logits. Les normes d'évaluation diagnostique demandent en effet que la référence soit jugée sans connaître le résultat du test évalué (STARD 2015, Bossuyt et al. 2015). Limite : l'annotateur sait quelle cible la file cherche ; seule l'option C le lui cache.

**Écoute de référence.** L'en-tête du poste (son et spectrogramme de la cible) doit montrer un cri attesté. Pour le kwata, aucune mesure de l'espèce n'est publiée : il faut prendre un des sept enregistrements publics d'*A. paniscus* (iNaturalist, dont trois de Guyane), en vérifiant la licence, et faire valider le premier cri trouvé.

### 8. Ce que Léonard doit trancher

1. Où annoter : option A (une base propre à chaque détecteur, proposée), option B (un projet du poste dans la base de Blanci, en dépannage) ou option C (un dossier d'écoute commun aux trois cibles).
2. Pour A ou C : l'identifiant des enregistrements, `name` (mêmes identifiants que Blanci et les logits) ou `path` (le défaut, sûr pour de futurs AudioMoth), à fixer avant le premier inventaire ; et la racine `paths.raw` des enregistrements de l'ONF.
3. La piste écoutée et lue : celle de Perch (colonne `channel` de la file). Faut-il recopier dans les trois détecteurs les règles de piste de Blanci (gains inversés à PatawaEst, RNRT, Gabaret, Pai et Mataroni en mai 2026 ; piste sourde de Kaw D) ?
4. La définition des positifs : pluie forte seulement (comme hardRain) ou toute pluie audible ? L'égouttement est-il un faux ami ou un douteux ? Feux d'artifice et explosions sont-ils des faux amis des tirs ? Qui valide un cri de kwata, sans référence publiée de l'espèce ?
5. L'emploi de `<code>_chorus` et de la qualité A/B/C pour chaque cible, et la liste des faux amis à étiqueter en `custom_…`.
6. Le score de tri : `Gunshot_and_gunfire` seul, ou son max avec `Explosion` ; `Rain` ; `Ateles paniscus` seul, ou sa différence avec les autres primates.
7. Les strates, l'allocation et les enregistrements entiers : 50/40/30/30 et 10 enregistrements pour les cibles rares, 5 × 30 et 20 enregistrements pour la pluie ?
8. Le tirage simple à π exact (proposé), ou une fenêtre par enregistrement avec π calculé par simulation ?
9. Le contexte d'écoute : 5 s + 5 s pour les tirs et le kwata, 10 s + 10 s pour la pluie ?
10. Tirer maintenant, sur le préfixe de 16 600 enregistrements, ou attendre un préfixe plus long (plus de fenêtres hautes, et plus d'enregistrements distincts dans S1) ?
11. Les sites de test, à choisir avant toute écoute : des sites fixés (RNRT et un site de 2023-2024), une validation croisée site par site, ou les deux (proposé) ?
12. Le budget : 150 extraits par cible pour la première file (environ 8 h d'écoute en tout), et les règles d'extension E1 à E4 ?
13. Le second annotateur de chaque cible (pour le kwata, quelqu'un qui connaît ses cris) et la part réécoutée (100 % des positifs et des douteux, 20 % des négatifs) ?
14. La base de sondage : faut-il encoder par Perch les enregistrements que le contrôle qualité de Blanci écarte (étouffés) pour les faire entrer dans le tirage, ou accepter qu'ils manquent, surtout pour la pluie et pour compter les cris de kwata sur micros étouffés ?
15. La nuit : assume-t-on un périmètre « jour, 5 h–19 h » ? Faut-il chercher des enregistrements de 24 h pour les tirs, et une pluie mesurée (pluviomètre, Météo-France) ?
16. Des tirs de contrôle à distance connue, à demander à l'ONF ?
17. Les jeux externes servent-ils à l'apprentissage ou au test seulement (un jeu appris ne sert plus au test) ?
18. Le rappel des cibles rares : accepte-t-on de ne rapporter que la précision, les positifs et la borne des manqués, ou finance-t-on l'écoute de S4 (environ 5 400 fenêtres, soit 7,5 h d'audio, pour minorer le rappel à 0,5) ?

Références à ajouter à `documentation/biblio/biblio.md` : Horvitz D.G., Thompson D.J. 1952, JASA 47 : 663–685 ; Wilson E.B. 1927, JASA 22 : 209–212 ; Neyman J. 1934, JRSS 97 : 558–625 ; Särndal C.-E., Swensson B., Wretman J. 1992, *Model Assisted Survey Sampling*, Springer (ch. 9, tirage en deux phases ; ch. 10, domaines) ; Rao J.N.K., Wu C.F.J. 1988, JASA 83 : 231–241 ; Fattorini L. 2006, Biometrika 93 : 269–278 ; Feinstein A.R., Cicchetti D.V. 1990, J. Clin. Epidemiol. 43 : 543–549 ; Bossuyt P.M. et al. 2015, BMJ 351 : h5527 (STARD 2015). Cochran 1977, Clopper et Pearson 1934, Hanley et Lippman-Hand 1983 et Begg et Greenes 1983 y sont déjà. Les références des trois cibles (Katsis, Prince, Dobbins, Saripalli, Metcalf, Ordóñez-Gómez, Lawson, Dubus, Clink, Batist, Astaras, Ulloa, Vu) sont dans `documentation/biblio/etat-de-l-art-coups-de-feu-pluie-kwata.md`.

## Coups de feu

Le détecteur Gunshot (`detecteurs/Gunshot/`) n'a qu'une cible, les coups de feu, code `coup_de_feu`. Cette section fixe sa première file d'écoute sur le corpus ONF, puis ce qu'on en tirera. Elle garde les réglages de `cibles.yaml`, de `detecteur.yaml` et du `README.md` du détecteur : bande de 250 à 2 000 Hz, événement de 0,1 à 1,5 s, une fenêtre positive suffit, `muffled` calculé sans rien écarter, heures de pic sur toute la journée, seulement des sons de fond écoutés comme négatifs (n° 231 ; avant : 50 négatifs présumés par positif). Deux réserves portent sur leurs sources. D'abord, la plage de 0,1 à 1,5 s est la durée d'événement réglée dans Kaleidoscope par Dobbins et al. 2020 (notes `tirs_conservation.md`), pas une mesure de la queue d'un tir. Ensuite, Hedley et al. 2022 ne figure ni dans l'état de l'art ni dans les notes, et `cibles.yaml` le cite « à 200 m », puis « 30 tirs par distance de 500 à 900 m ». Les écarts proposés sont signalés là où ils apparaissent.

La file poursuit quatre buts, dans cet ordre :

- savoir si le logit `Gunshot_and_gunfire` de Perch 2.0 met des tirs en tête du classement : précision des alarmes et fausses alarmes, strate par strate ;
- recueillir les faux amis qui scorent haut. Au Belize, le volume de négatifs a compté plus que l'architecture. À rappel 0,95, la précision vaut 0,05 avec 600 sons de fond, 0,10 avec 28 195 sons sans augmentation et 0,85 avec 28 195 sons et augmentation. Le seuil y est choisi sur la validation elle-même (Katsis et al. 2022) ;
- trouver les premiers tirs du corpus ;
- préparer la mesure du rappel sur des tirs connus (jeux externes).

La file ne mesurera ni le rappel ni la prévalence des tirs sur le corpus ONF, et elle ne suffira pas à entraîner une tête.

### Ce que le premier regard montre déjà

Les 50 fenêtres les plus hautes (`tirs_meilleures.csv`) viennent de 40 enregistrements. Les décomptes sont donc donnés dans les deux unités.

- **Le logit est rarement haut.** Médiane −0,08 ; 1,16 % des fenêtres au-dessus de 4 ; q99,9 = 6,32 ; maximum 9,47. Source : `classes.csv`, soit 398 472 fenêtres de 16 600 enregistrements (15,5 % du corpus).
- **La tête du classement tombe souvent un jour de pose ou de relève.** C'est le cas de 31 fenêtres sur 50, soit 21 enregistrements sur 40 (52 %), d'après les dates `start` et `end` de `qc.surveys` (`detecteurs/Blanci/detecteur.yaml`) :
  - CDR : le 21/12/2025, 5 fenêtres et 5 enregistrements ; le 27/12/2025, 17 fenêtres et 9 enregistrements de 9 micros ;
  - RNRT, le 09/02/2026 : 3 fenêtres, 2 enregistrements ;
  - Kaw, le 25/06/2024 : 3 fenêtres, 2 enregistrements, dont 2 fenêtres de SMA14079 sur sa piste sourde (voir plus bas) ;
  - Gabaret, le 15/04/2026 : 2 fenêtres, 2 enregistrements ; Mataroni, le 28/05/2026 : 1 et 1 ;
  - en ajoutant la veille d'une relève et le lendemain d'une pose (Kaw le 24/06/2024, Mataroni le 12/01/2026, Trésor le 10/04/2024), on arrive à 34 fenêtres. On arrive à 35 avec Gabaret le 26/03/2026, lendemain de la repose de trois micros, que `qc.surveys` ne mentionne qu'en commentaire.
- **Cette concentration n'est pas démontrée**, faute de taux de base. Il manque la part des enregistrements de ces jours dans le préfixe, calculable sans écoute.
  - CDR fournit 22 des 31 fenêtres. La pose et la relève y font 2 jours sur 7, soit 29 %.
  - Dans les autres relevés de 2025-26, cette part va de 12,5 % (Pai, 16 jours) à 33 % (Patawa, 6 jours). Elle est d'environ 3 % à Gabaret, sans compter les visites intermédiaires. En 2023-24, elle va de 2,3 à 4,4 % (2 jours sur 45 à 86).
  - Les mois de décembre 2025 à mai 2026 font 37 % du préfixe (6 204 enregistrements sur 16 600, `tirs_mois.csv`).
  - L'effet « jour d'équipe » est confondu avec l'effet CDR, qui a la plus forte part de fenêtres au-dessus de q99,9 (0,47 %, `tirs_sites.csv`), et avec Noël.
  - L'hypothèse est née de ces 50 fenêtres : les réécouter n'est pas un test. Le test se fait sans écoute, sur la tranche suivante de l'ordre aléatoire (« Avant de tirer »).
- **Plusieurs explications concurrentes**, chacune liée au type de faux ami qui la confirmerait à l'écoute :
  - l'équipe de terrain (`equipe`) : un coup de marteau à l'installation a déclenché YAMNet au Dja (blog Google Cloud 2020, notes). À CDR, le 21/12 et le 27/12 portent aussi des enregistrements étouffés sur les deux pistes (n° 218), dans un épisode d'étouffement du 25 au 27/12 (n° 217). On peut y voir des manipulations de boîtiers (interprétation) ;
  - un orage (`tonnerre`) : décembre tombe en saison des pluies (non sourcé) ;
  - un avion, un hélicoptère ou une pirogue (`aeronef`, `moteur`) ;
  - des pétards de fête (`detonation`) : le relevé de CDR couvre Noël, celui de Patawa le Nouvel An. À Korup, ce sont les tirs eux-mêmes qui culminent à Noël et au Nouvel An (Astaras et al. 2020, notes). La distance des micros aux villages est à vérifier ;
  - un artefact d'enregistreur (`artefact`) : SMA14079, ci-dessous ;
  - `Vehicle` ne départage pas ces explications. Elle figure parmi les trois autres classes les plus hautes de 24 des 50 fenêtres, dont 22 un jour de pose ou de relève. Mais elle est haute partout (médiane 2,26 ; 12,45 % des fenêtres au-dessus de 4, `classes.csv`) et suit les bruits larges et graves : corrélation de 0,64 avec `Thunder`, 0,66 avec `Wind`, 0,62 avec `Rain` et 0,73 avec `Boat_and_Water_vehicle` (`correlations.csv`).
- **La co-détection n'est pas encore un argument.**
  - CDR, 27/12, 15 h 30 : cinq micros ont au moins une fenêtre de tête, mais à des décalages de 30, 50, 55, 80, 95, 100, 110 et 115 s, étalés sur 85 s. Cela évoque une source qui dure (orage, avion, pluie) plutôt qu'une détonation.
  - CDR, 27/12, 12 h 00 : deux micros (2LA04185 et 2LA03021) ont chacun une fenêtre haute à 0 s et à 110 s. 0 s est le début du fichier, et tous les micros démarrent au même créneau : un artefact de démarrage serait lui aussi « co-détecté ».
  - 4 des 50 fenêtres sont à 0 s, contre ≈ 2,1 attendues si les 24 décalages étaient également probables. L'effectif est trop petit pour conclure : à revoir sur les ≈ 400 fenêtres au-dessus de q99,9.
  - La dérive des horloges entre micros n'est pas mesurée.
- **Un micro suspect, SMA14079 (Kaw, station D).** Il compte 8 fenêtres de tête sur 7 enregistrements.
  - 7 fenêtres (6 enregistrements : 08/06, 11/06, 19/06, 24/06, 25/06 deux fois et 12/07/2024) tombent dans la période où sa piste 0 est sourde, du 23/05 au 23/07/2024. Sur cette période, la piste 0 tombe de −31 à −62 dBFS, 30 dB sous la piste 1, et 1 871 enregistrements ont été encodés sur elle (n° 215). Leur score vient donc d'une piste morte.
  - Seule la fenêtre du 12/07 vient du dossier marqué « disfonction » (relevé de septembre 2024). Les six autres viennent du relevé de juin, dont le dossier ne porte aucune mention. Le micro a été remplacé par SMA15429 en septembre 2024 (n° 196).
  - Un autre micro revient souvent : 2LA05206, avec 5 fenêtres sur 5 enregistrements (CDR le 21/12/2025 ; Gabaret les 26/03, 31/03 et 15/04/2026).
- **Le logit dépend du site et de la campagne, mais la moyenne n'est pas la bonne grandeur.**
  - Par site, la moyenne va de −0,19 (Trésor) à 0,89 (Gabaret). Pourtant Mataroni (moyenne 0,76) n'a que 0,08 % de fenêtres au-dessus de q99,9, quand Kaw (0,02) en a 0,12 % (`tirs_sites.csv`).
  - Par mois, la moyenne va de −0,26 à 0,14 en 2023-24, et de 0,16 à 1,18 en 2025-26 (`tirs_mois.csv`).
  - Site, campagne, modèle d'enregistreur (surtout des SMA en 2023-24, surtout des 2LA et 2MA en 2025-26) et saison sont confondus : Kaw, Molokoi et Trésor ne sont enregistrés qu'en 2023-24.
  - La part des fenêtres au-dessus de q99,9 est la plus forte en avril 2026 (0,46 %, 173 enregistrements), en décembre 2025 (0,46 %, 775), en mars 2026 (0,36 %, 174) et en juin 2024 (0,29 %, 878). Mars et avril 2026 reposent sur ≈ 15 et ≈ 19 fenêtres, surtout de Gabaret, non indépendantes, dont 4 fenêtres de tête de 2LA05206.
  - Par heure, cette part culmine à 12 h (0,21 %, ≈ 60 fenêtres) et à 10 h (0,18 %, ≈ 51) (`tirs_heures.csv`). Ces fenêtres viennent surtout de deux ou trois journées : CDR le 27/12 vers 12 h, RNRT le 09/02 entre 12 h 30 et 13 h, CDR le 21/12 vers 10 h. Ce n'est pas un profil horaire, et aucune interprétation n'est retenue. La plage de 10 h à 14 h est aussi le pic des tirs publié au Vietnam (Vu et al. 2024).
  - Toutes ces parts sont comptées en fenêtres, sans intervalle de confiance. Elles sont à refaire en enregistrements et en journées-sites, avec intervalle.
  - Le logit brut n'est donc pas un indice de chasse.

### Combien de tirs attendre : des scénarios, pas une prévision

- **La pression de chasse sur les dix sites est inconnue.**
- **Scénario de site chassé : Bioko.** On y a vérifié 595 tirs en deux ans sur 10 enregistreurs continus (Branch et al. 2022), soit ≈ 0,08 tir par enregistreur et par 24 h (calcul).
  - Ce taux vient du détecteur de Cornell, dont le rappel n'a pas été mesuré à Bioko. En Grèce, ce rappel vaut 62,4 % sur des jours écoutés en entier et 41,4 % sur des tirs de contrôle (Astaras et al. 2023). Avec ces valeurs, le taux de tirs audibles serait 1,6 à 2,4 fois plus haut.
  - Au taux brut, les 3 577 h du corpus contiendraient ≈ 12 tirs si les tirs étaient répartis sur 24 h. Si deux tiers étaient nocturnes, comme à Korup, il en resterait ≈ 7, le tiers diurne tombant dans la plage de 5 h à 19 h. Corrigé du rappel, cela donne ≈ 11 à 29 tirs, soit ≈ 1 à 5 dans le préfixe.
- **Vietnam : pas de taux utilisable.** Le chiffre de « ≈ 0,93 tir par site et par jour » vient d'un résumé de moteur de recherche (notes, « unverified »). Il cadre mal avec les 115 tirs relevés sur 30 des 64 sites de juillet à novembre 2019 (notes), et l'effort d'enregistrement est inconnu. Ce chiffre n'entre dans aucun calcul.
- **Conséquence : zéro tir dans le préfixe est un résultat probable.** Une loi de Poisson de moyenne 1 donne 37 % de chances de n'en avoir aucun, et davantage si la pression est plus faible qu'à Bioko. Le plan en tient compte : J1 est recensé, aucun enregistrement entier n'est tiré au hasard, et la décision repose aussi sur le rappel mesuré sur des tirs externes.

### Définition opérationnelle d'un positif

Un coup de feu est la détonation d'une arme à feu (fusil, carabine), entendue ou vue au spectrogramme dans l'extrait, quelle que soit sa distance.

- **Signe nécessaire : une attaque impulsive.** C'est un début brusque, sur toute la bande si le tir est proche, adouci et plus grave à distance. La détonation dure de 0,3 à 2,5 ms selon l'arme (Maher, rapport NIJ 2017), moins que la fenêtre d'analyse du spectrogramme : elle apparaît comme un trait vertical.
- **Signes d'appui.** Ce sont des indications de départ tirées de réglages publiés, pas des critères :
  - une queue qui décroît. Le tir « s'éteint en ≈ 1 s » (Prince et al. 2019). La plage de 0,1 à 1,5 s est un réglage de détecteur (Dobbins et al. 2020) ;
  - à distance, une énergie surtout grave. Les hautes fréquences s'atténuent plus vite (Maher 2007). Les détecteurs forestiers publiés coupent à 2 kHz, alors que l'énergie des tirs monte à 8 kHz : la coupure sert à écarter des faux positifs (Dobbins et al. 2020, notes). Fréquences de pic de 370 à 1 642 Hz : Hedley et al. 2022, cité par `cibles.yaml`, à vérifier ;
  - des échos de niveau décroissant et de même contenu spectral (un « roulement ») sont permis : ce ne sont pas des reprises.
- **Règle de décision :**
  - attaque impulsive et appuis concordants : `coup_de_feu` ;
  - attaque impulsive, mais un appui manque ou contredit (pas de queue, énergie surtout aiguë, doute entre un écho et un second tir) : `coup_de_feu_uncertain`, jamais négatif ;
  - pas d'attaque impulsive : ce n'est pas un tir.
- **Avant de figer ces critères**, les mesurer sur les tirs du Vietnam (88 extraits de 59 enregistrements) et sur ceux de la savane à 150 et 350 m (un extrait par groupe). Grandeurs à mesurer : le temps de décroissance, par exemple jusqu'à −20 dB du pic dans la bande 250–2 000 Hz (jugement), et la fréquence de pic.

Tir isolé ou série :

- Une détonation est une attaque large bande de niveau comparable aux précédentes. Un retour plus faible et plus grave est un écho : il reste dans l'intervalle du tir (jugement).
- L'intervalle commence à l'attaque, placée avec soin. Il finit quand la queue ne se distingue plus du fond dans la bande 250–2 000 Hz, aux réglages imposés du spectrogramme, et au plus tard 1,5 s après l'attaque (plafond conventionnel). Une fin approximative suffit : l'apprentissage ne garde que des fenêtres de 5 s, et les zones tampons de `cibles.yaml` (0,02 s au début, 0,5 s à la fin) s'appliquent ensuite dans la chaîne, sans geste de l'annotateur.
- Quand une balle supersonique passe près du micro, une onde de choc précède la détonation (Maher 2007) : cela reste un seul tir, donc un seul intervalle.
- Une deuxième détonation quelques secondes plus tard ne fait jamais passer un incertain en positif. Beaucoup de faux amis viennent en série : pics, pas, rebonds d'une branche, coups de machette (non sourcé). On la note en commentaire.

Distance audible : pas de seuil de niveau. Tout tir reconnu compte, et la qualité A, B ou C dit à quel point il est net. La distance n'est pas estimée, pour deux raisons :

- une arme est environ 20 dB plus forte dans l'axe du tir que derrière le tireur (Maher 2017), ce qui vaut un grand changement de distance ;
- la portée publiée en forêt va de 0,5 à 1,5 km (Prince et al. 2019 ; Astaras et al. 2020 ; Dobbins et al. 2020 ; Martínez Pardo et al. 2022).

### Signes à l'écoute et au spectrogramme

- **Spectrogramme.**
  - Vérifier d'abord tout son impulsif sur toute la bande : un clic proche (goutte, insecte sur le micro) monte jusqu'en haut du spectre, alors qu'une attaque lointaine reste grave (non sourcé). Passer ensuite à une vue de 0 à 4 kHz pour la queue.
  - Les réglages (taille de fenêtre, plage dynamique, filtre dynamique) sont fixés à l'étalonnage et écrits dans le `LISEZMOI.md` de la file. Valeurs à fixer.
  - Le fond est stationnaire : `Water` dépasse 2 dans 85 % des fenêtres et `Stream` dans 65 % (`classes.csv`). Ces classes suivent le fond large et stationnaire (corrélation de 0,95 entre `Rain` et `Water`, de 0,69 entre `Wind` et `Water`). Elles ne prouvent pas une eau courante : de jour, ce fond peut venir des insectes, de la pluie ou d'une crique selon le micro (interprétation non sourcée). Le décrire à l'oreille sur les premiers extraits.
- **Oreille.** Casque, volume modéré au départ, car un tir proche sature. Un tir proche claque puis roule ; un tir lointain est un « boum » sourd et court, suivi d'un roulement bref. Cette description est non sourcée : on l'étalonne sur des tirs connus avant d'écouter.
- **Pistes.** Écouter l'autre piste avant de conclure. 21 points sur 164 ont la piste 0 à 18 dB et la piste 1 à 6 dB, l'inverse des autres (n° 215). Un tir proche peut saturer la piste à 18 dB et un tir lointain s'affaiblir sur celle à 6 dB (interprétation). Dire en commentaire de l'extrait quelle piste a tranché ; le poste garde la piste de l'envoi (`conditions.channel_listened`, `workbench.save_span`).
- **Contexte.** Une pluie forte réduit la détectabilité des tirs (Martínez Pardo et al. 2022) : noter la pluie (voir « Étiquettes »).

### Faux amis

Le type d'un faux ami se note par un code de la liste fermée, dans le commentaire de l'intervalle (voir « Étiquettes ») :

| Faux ami (code) | Ce qui le distingue d'un tir | Classes de Perch qui montent avec | Source |
|---|---|---|---|
| Tonnerre (`tonnerre`) | énergie surtout sous 200 Hz (Wang Y. et al. 2023) ; roulement de plusieurs secondes sans attaque unique, souvent avec de la pluie (non sourcé). Un coup de foudre proche claque puis roule : c'est le cas le plus dur | `Thunder`, `Thunderstorm` ; corrélation de 0,27 avec `Gunshot_and_gunfire`, de 0,45 avec `Explosion`, de 0,53 avec `Boom` | 55 % des extraits d'orage pris pour des tirs par LAION-CLAP (Saripalli et al. 2026) ; éclair demandé comme test par les évaluateurs du DHS (2023) |
| Chute de branche ou d'arbre (`branche`) | craquement, froissement de feuillage, choc, étalés sur une à plusieurs secondes (non sourcé) | `Crack`, `Wood`, `Thump_and_thud` | Prince et al. 2019 ; Katsis et al. 2022 ; Dhar 2025 |
| Claquement, coup sourd, marteau (`claquement`) | attaque nette sans queue décroissante | `Slam` (0,59), `Hammer` (0,54), `Knock` (0,46), `Thump_and_thud` (0,44) | Katsis et al. 2022 ; coup de marteau à l'installation, pris par YAMNet au Dja (blog Google Cloud 2020) |
| Pic (`pic`) | série rapide et régulière de coups brefs sans queue ; double coup des *Campephilus* (*C. rubricollis*, *C. melanoleucos*), non sourcé | `Knock`, `Wood` | tambourinage : Katsis et al. 2022 |
| Pétard, feu d'artifice, autre explosion (`detonation`) | à peine séparable d'un tir à l'oreille ; indices propres à un artifice : sifflement de fusée, crépitement, chapelet de détonations très rapprochées (non sourcé) | `Explosion` (0,79), `Fireworks` (0,65), `Boom` (0,59) | évaluateurs du DHS (2023) ; 42,5 % des feux d'artifice pris pour des tirs par LAION-CLAP (Saripalli et al. 2026) |
| Équipe de terrain (`equipe`) | chocs sourds en suite irrégulière, froissements, voix, coups de marteau | `Thump_and_thud`, `Hammer`, `Human_voice` ; `Vehicle`, peu sélective | voix forte : Prince et al. 2019 ; marteau : blog Google Cloud 2020 |
| Moteur, véhicule, pirogue (`moteur`) | son continu et harmonique, sans impulsion ; seul un raté d'allumage est impulsif | `Engine`, `Vehicle`, `Boat_and_Water_vehicle` | raté d'allumage demandé comme test par les évaluateurs du DHS (2023) |
| Avion, hélicoptère (`aeronef`) | son continu ; battement des pales d'un hélicoptère | `Aircraft`, `Fixed-wing_aircraft_and_airplane` | non sourcé |
| Gouttes, insecte contre le micro (`gouttes`, `insecte`) | clic très bref, large bande jusqu'en haut du spectre, sans queue | `Raindrop`, `Drip` | Prince et al. 2019 ; Dhar 2025 |
| Vent sur le micro (`vent`) | chocs graves et souffle | `Wind` | non sourcé |
| Artefact d'enregistreur (`artefact`) | chocs ou clics sur un seul micro, jamais sur ses voisins au même instant. Attention : un tir tiré dans le dos d'un micro peut n'être entendu que de lui (directivité de 20 dB, Maher 2017) | `Thump_and_thud` | SMA14079 : 7 fenêtres de tête sur sa piste sourde (n° 215) |
| Autres sons de forêt, absents du dépôt | chute de fruit ou de noix (`fruit`) ; claquement d'ailes de manakin, *Manacus manacus* (`oiseau_mecanique`) ; claquement de dents de pécari, branche secouée par un primate, kwata compris (`animal`) ; coup de machette (`machette`) ; cri percussif d'anoure à 5 h et à 19 h (`anoure`) | à lire à l'écoute | non sourcés : à vérifier sur des enregistrements de référence (xeno-canto, bases du projet) |

Les corrélations entre parenthèses sont celles de chaque classe avec `Gunshot_and_gunfire`, sur toutes les fenêtres du préfixe (`correlations.csv`).

### Ce que le poste enregistre, et les étiquettes

Ce que le poste fait réellement, vérifié dans le code :

- On n'annote qu'en traçant des intervalles. Chaque intervalle a une étiquette, une qualité (A, B ou C, `labels.QUALITIES`) et son propre commentaire (docstring de `kit/annotation/app.py`).
- Les étiquettes d'intervalle proposées sont `coup_de_feu`, `coup_de_feu_chorus`, `coup_de_feu_uncertain`, `false_friend` (« faux ami ») et les `custom_…` créées au crayon (`workbench.INTERVAL_ANSWERS`, `service.INTERVAL_LABELS`). Les classes pluie, insecte, oiseau et autre de `OTHER_ANSWERS` ne sont jamais proposées en intervalle.
- À l'envoi, aucune classe d'extrait n'est enregistrée (`save_span(..., [], ...)`, `app.py` l. 883-893). Tout ce qui n'a pas d'intervalle devient `background` (« rien »), c'est-à-dire ici « pas de tir dans l'extrait ».
- Le commentaire de l'extrait est relu par `labels.comment_fields` :
  - « pluie » pose l'étiquette de condition `rain`, puis le drapeau `rain` de l'enregistrement (`qc.CONDITION_FLAGS`). Ce drapeau n'écarte rien dans Gunshot, dont le `qc.exclude` ne contient pas `rain` ;
  - un « ? » pose `uncertain_mention` ;
  - « en cours de manipulation », « en train d'être posé », « dans la voiture » ou « dans le sac » posent `discard`, donc le drapeau `muffled`.
- Le commentaire d'un intervalle, lui, n'est pas relu.

Étiquettes :

- **`coup_de_feu`** : un intervalle par détonation. Qualité A si l'attaque et la queue sont nettes, B si le tir est sourd ou lointain mais sûr, C s'il est à peine audible et reconnu surtout au spectrogramme. La qualité dit la netteté, pas la certitude : un C peut être sûr.
- **`coup_de_feu_chorus`** n'est pas employé dans la première file. Son sens dans `cibles.yaml` (« plusieurs individus ») ne vaut pas pour un tir, et une vraie rafale sera sans doute rare en Guyane, où l'on chasse surtout au fusil de chasse (non sourcé). On trace un intervalle par attaque, et un doute sur le nombre de tirs va dans le commentaire de l'intervalle.
- **`coup_de_feu_uncertain`** : doute sur la nature du son. Le code de ce avec quoi l'annotateur hésite (liste ci-dessous) va dans le commentaire de l'intervalle. Cette étiquette est écartée de l'apprentissage (`cibles.yaml`). Dans les estimations, elle donne deux bornes : incertains comptés comme négatifs, puis comme positifs.
- **Détonation d'une autre origine.** Une détonation isolée sans indice propre à un artifice reçoit `coup_de_feu_uncertain`, avec `detonation` en commentaire (à trancher par Léonard avant l'écoute : ou bien `coup_de_feu`). Avec un indice d'artifice, elle reçoit `faux ami` et `detonation`. Les logits ne servent pas de règle d'écoute, puisque l'écoute se fait à l'aveugle : ils ne se lisent qu'à l'analyse.
- **`faux ami`** (`false_friend`), avec un code de la liste fermée dans le commentaire de l'intervalle, sans phrase : `tonnerre`, `branche`, `claquement`, `pic`, `detonation`, `equipe`, `moteur`, `aeronef`, `gouttes`, `insecte`, `vent`, `artefact`, `fruit`, `oiseau_mecanique`, `animal`, `machette`, `anoure`, `autre`. Pas de `custom_…`, que l'entraînement ignore (`README.md` du détecteur). Les codes sont contrôlés à l'export, pour attraper les fautes et les synonymes.
- **Pluie.** Écrire « pluie » dans le commentaire de l'extrait, ce qui pose le drapeau `rain`. La durée de la pluie n'est pas notée, sauf décision contraire : soit une étiquette `custom_pluie` assumée comme covariable hors apprentissage, soit l'ouverture en code des classes hors cibles en intervalles (question).
- **Commentaire de l'extrait :** texte libre, mais sans les tournures qui déclenchent `discard` et sans « ? ». Le doute passe par l'étiquette `_uncertain`.

### Score de stratification : `Gunshot_and_gunfire` seul, brut

Le score de la première file est le logit `Gunshot_and_gunfire`, sans combinaison, pour quatre raisons :

- **C'est la référence à battre** : la sortie de classe de Perch utilisée telle quelle, sans apprentissage local. L'état de l'art (§5) la dit « zéro-shot », mais Perch a appris cette classe sur FSD50K (348 extraits de tirs en développement, `fsd50k_tirs_et_confusions.tsv`). Stratifier sur elle donne directement la précision de ses alarmes par strate.
- **`Explosion` est la classe parente.** Les 482 extraits de FSD50K étiquetés `Gunshot_and_gunfire` (348 en développement, 134 en évaluation) portent tous `Explosion`, les étiquettes parentes étant propagées (vérifié dans le TSV). `Explosion` est décalée vers le haut (moyenne 1,72 contre 0,16, `classes.csv`). Sa sélectivité est une précision, inconnue avant l'écoute.
- **Une combinaison ne se justifie pas avant l'écoute.** Sur l'ensemble des fenêtres, `Explosion`, `Fireworks` et `Boom` sont plus corrélées que `Gunshot_and_gunfire` à `Thunder` (0,45, 0,48 et 0,53, contre 0,27) et à `Vehicle` (0,44, 0,45 et 0,47, contre 0,23) (`correlations.csv`). À l'inverse, une différence qui pénaliserait `Vehicle`, `Thump_and_thud` ou `Wood` (hautes dans 24, 15 et 13 des 50 fenêtres de tête) écarterait peut-être l'équipe, mais aussi les tirs si leur réverbération fait monter ces classes.
- **L'angle mort est couvert par une strate.** Un tir lointain réduit à un « boum » grave peut monter sur `Explosion` ou `Boom` plus que sur `Gunshot_and_gunfire` (hypothèse non sourcée). Qu'`Explosion` soit haute dans 49 des 50 fenêtres de tête ne dit rien des fenêtres où elle est haute et `Gunshot_and_gunfire` moyen, car ce constat est conditionné par le haut de `Gunshot_and_gunfire`. D'où la strate de désaccord JX du plan.

Pas de normalisation par site ni par micro : la référence est un seuil global. Avec ≈ 75 extraits dans J1 et J2 répartis sur 10 sites, la précision par site reposerait sur ≈ 7 extraits, soit un intervalle de Wilson d'au moins ± 0,30 : elle serait illisible. Au besoin, on regroupe par campagne ou par modèle d'enregistreur. Les décalages entre sites se jugent par la part des fenêtres au-dessus des seuils, pas par la moyenne. Un logit centré par micro reste une piste pour la file 2, avec sa propre strate.

**Comparer des scores concurrents** reste exploratoire sur la file 1. Seules les trois fenêtres de 5 s de chaque extrait ont une étiquette : celle du maximum de `Gunshot_and_gunfire` et ses deux voisines. Or le maximum d'un score concurrent (somme avec `Explosion`, différence avec `Vehicle` ou `Thump_and_thud`, logit centré par micro) tombe souvent dans des secondes jamais écoutées. La comparaison se fait donc fenêtre par fenêtre, sur les seules fenêtres écoutées, chacune avec le π de son enregistrement. Elle ne donne aucune précision par enregistrement pour un score concurrent. Si l'un d'eux est retenu, la file 2 se tire sur lui.

Pour les têtes, un point d'architecture compte. La tête de classes de Perch prend le maximum sur les 64 jetons spatiaux (grille 16 × 4, `logits_perch_v2.py`), alors que le stock garde leur moyenne. La détonation (≤ 2,5 ms) fait moins de 0,1 % d'une fenêtre de 5 s, mais la queue réverbérée (≈ 1 s, Prince et al. 2019) en fait ≈ 20 %. Si l'axe de 16 jetons est le temps (à vérifier), une queue de 0,1 à 1,5 s occupe 1 à 5 de ces 16 positions. La moyenne dilue donc le tir, mais moins que le chiffre de 0,1 % ne le laisse croire. Une tête sur jetons mérite d'être comparée (question).

### Avant de tirer : contrôles sans écoute

1. **Contrôle d'index.**
   - Calculer le logit `Gunshot_and_gunfire` sur une vingtaine d'extraits de tirs de FSD50K et une vingtaine d'autres classes. L'audio reste à obtenir (`fsd50k/SOURCE.md`, voie 1 ou 2) ; à défaut, prendre des tirs de C3GD à 2–10 m insérés dans des fonds ONF.
   - Perch a appris sur FSD50K : c'est un contrôle, pas une mesure. Il teste la correspondance entre indices et classes, supposée et jamais testée sur un son connu (état de l'art, §5). La tête refaite est égale à la sortie `label` à 2e-6 près (commit aa2ca0a).
   - Critère fixé d'avance : AUC des tirs contre les autres classes ≥ 0,9 (jugement). S'il échoue, on n'écoute rien.
2. **Lire les 60 logits** des ≈ 400 fenêtres au-dessus de q99,9, dont les 50 de tête : `Thunder`, `Thunderstorm`, `Rain`, `Aircraft`, `Boat_and_Water_vehicle`, `Human_voice`, `Speech`, `Fireworks`, ainsi que la répartition des décalages (part des fenêtres à 0 s). Cela ne coûte rien et oriente les hypothèses concurrentes.
3. **Tester la concentration sur les jours d'équipe, sans écoute.**
   - Calculer la part des enregistrements du domaine P (défini plus bas) dans le préfixe, par relevé et au total.
   - La comparer, avec intervalle, à sa part parmi les enregistrements au-dessus de q99 et de q99,7, et en tirer l'enrichissement.
   - Refaire la comparaison sur la tranche suivante de l'ordre aléatoire, que l'hypothèse n'a pas vue.
4. **Compter les domaines écartés** dans le préfixe : SMA14079 du 23/05 au 23/07/2024 (≈ 290 enregistrements attendus, soit 15,5 % de 1 871) ; les 6 enregistrements de décembre 2018, essais d'un ancien enregistreur que l'inventaire de Blanci ne compte pas ; les `clock_off`.
5. **Mesurer la dérive des horloges** entre micros d'un même site sur un événement commun (un coup de tonnerre), et relever les distances entre micros (coordonnées en base, à vérifier).
6. **Geler** les frontières des strates (seuils candidats), la règle des domaines et la règle de décision. Les écrire dans `tirage.csv` et dans le `LISEZMOI.md` de la file.

### Plan de tirage

**Unité tirée : l'enregistrement de 2 min. Unité observée : l'alarme.**

- Le score d'un enregistrement est le maximum du logit sur ses fenêtres de 5 s, ce qui suit la règle « une fenêtre suffit » de `detecteur.yaml`.
- L'alarme est la fenêtre du maximum. L'extrait écouté est cette fenêtre plus 5 s avant et 5 s après : 15 s, soit 12,5 % de l'enregistrement.
- **Variable observée, fixée avant l'écoute :** y_i = 1 si un intervalle `coup_de_feu` chevauche la fenêtre du maximum (alarme juste). Un tir présent seulement dans les 5 s de contexte est noté et estimé à part (« juste à ± 5 s »), jamais mêlé à y_i.
- **Ce que la file estime :** la précision des alarmes et les fausses alarmes. Elle n'estime ni la prévalence des tirs par enregistrement ni un rappel. Pour une file de source « plan », le poste n'enregistre que l'extrait (`app.py` l. 1956-1958, n° 196) : les 105 s non écoutées restent inconnues. « Sans tir » veut donc dire « sans tir dans l'extrait », et tout compte d'enregistrements avec tir est une borne basse.
- **Pourquoi l'enregistrement plutôt que la fenêtre :** tirer des fenêtres reprend plusieurs fois le même enregistrement (les 17 fenêtres de tête du 27/12 viennent de 9 enregistrements) et fait réécouter les mêmes secondes.
- **Probabilité d'inclusion exacte :** π = n/N × n_h/N_h. Ici n est le nombre d'enregistrements du préfixe et N = 107 295 le nombre de lignes de `ordre.csv`, c'est-à-dire le stock Perch de Blanci au moment de l'ordre (`tirer_files.py` l. 153), pas « le corpus ». n_h est le nombre d'enregistrements tirés dans la strate et N_h son effectif. C'est un plan à deux phases (le préfixe aléatoire, puis les strates), dans la logique de `prob_tirage` (n° 196).
- **À ajouter à `scripts/tirs_pluie_kwata/tirer_files.py` :** l'unité enregistrement, les domaines, le recensement d'une strate, la strate de désaccord et la sortie d'un domaine écarté.

**Base de sondage et domaines**, fixés sur le préfixe avant le tirage. Un domaine défini sur les données de la première phase garde un π exact s'il est fixé avant la seconde.

- **Écartés, effectifs donnés :**
  - SMA14079 du 23/05 au 23/07/2024, dont le score vient d'une piste sourde. Ses 6 enregistrements de tête s'écoutent hors plan, sur les deux pistes, comme contrôle d'artefact ;
  - décembre 2018 ;
  - les `clock_off`, dont le jour et l'heure sont douteux.
- **P, jours d'équipe, défini micro par micro sur la base :**
  - le premier et le dernier jour local (UTC−3) de la série de chaque `mic_id` dans chaque relevé ;
  - les jours qui bordent un trou de plus de 24 h dans la série (repose, remplacement). Le seuil de 24 h dépasse la nuit normale de 9,5 h sans programme (jugement) ;
  - les enregistrements qui portent le drapeau `survey_edge`.
- **Pourquoi pas `qc.surveys` seul :** ses dates sont celles d'un relevé, pas d'un micro. Elles sont provisoires (« proposées à Léonard le 20/11/2026, à remplacer par celles des tuteurs »), et pour R4 et R7, ce sont celles du premier et du dernier fichier. Elles ignorent les visites intermédiaires : la repose du 25/03/2026 à Gabaret, ou le remplacement de SMA14157 par SMA14636 à Molokoi E en janvier 2024 (n° 196), alors qu'une fenêtre de tête de SMA14636 date du 16/01/2024 (à vérifier).
- **La veille et le lendemain** restent dans J. L'écart en heures au premier ou au dernier fichier du micro y est gardé comme covariable (question).
- **J :** tous les autres enregistrements.
- La règle et les effectifs de P et de J sont écrits dans `tirage.csv` avant le tirage.
- **Raison de ces domaines :** 21 des 40 enregistrements de tête sont des jours d'équipe. Isoler P empêche ces jours de prendre la tête de J, sans les exclure, car un tir peut aussi y tomber. C'est un domaine de précaution, pas un résultat.

**Strates et tailles.** Les strates sont des quantiles du score d'enregistrement dans chaque domaine, calculés sur le préfixe figé. Leurs frontières sont gelées comme seuils candidats.

| Strate | Domaine | Définition | n_h | Rôle |
|---|---|---|---|---|
| P1 | P | quantiles 0,99–1 | 10 | décrire ce qui fait la tête de P (équipe, orage, artefact…) : une description, pas un test |
| P2 | P | quantiles 0–0,99 | 4 | ne laisser aucun enregistrement de P sans chance d'être tiré |
| J1, sommet | J | quantiles 0,997–1 | recensé (≈ 45, à mesurer) | précision des alarmes en tête ; tirs |
| J2, haut | J | quantiles 0,99–0,997 | 30 | précision juste en dessous ; faux amis forts |
| JX, désaccord | J | `Gunshot_and_gunfire` sous son q99 de J, et `Explosion` ou `Boom` au-dessus de son q99,7 de J | 15 (recensée si plus petite) | des tirs lointains que `Gunshot_and_gunfire` classe moyen ? Extrait centré sur la fenêtre du maximum de la classe qui passe son seuil |
| J3, moyen | J | quantiles 0,90–0,99, hors JX | 20 | faux amis à score moyen |
| J4, bas | J | quantiles 0–0,90, hors JX | 10 | composition du fond ; aucun enregistrement sans chance d'être tiré |

Règles du tableau :

- Les strates forment une partition stricte : JX passe avant J3 et J4.
- Une strate plus petite que son n_h est recensée.
- J1 est recensé s'il compte au plus 50 enregistrements. Sinon, on y tire 50 couples (micro, jour) distincts, puis un enregistrement dans chacun, avec π = n/N × n_h/M_h × 1/R, comme `prob_tirage` (n° 196).
- La précision de J1 et de J2 est rapportée avec et sans les micros qui ont au moins 3 enregistrements dans J1. Cette liste est figée après le tirage et avant l'écoute.

Total du plan : 134 extraits si J1 compte 45 enregistrements. S'y ajoutent, hors plan, 6 extraits de contrôle de SMA14079 et au plus 10 extraits de voisinage, soit ≈ 150.

Justification de l'allocation :

- **J1 recensé.** Le recensement supprime la variance de tirage dans la strate, trouve tous les tirs du sommet du préfixe, et porte la décision. Précision à ± 0,14 au pire (Wilson à 95 %, p = 0,5, n = 45). Avec zéro tir, la borne à 95 % de la précision vaut ≈ 7 % (3/45, règle de trois ; Hanley et Lippman-Hand 1983, hors dépôt).
- **J2.** Précision à ± 0,17 au pire (Wilson, n = 30). Avec zéro tir, la borne vaut ≈ 9,5 % (1 − 0,05^(1/30)). Ces bornes sont prudentes, car elles ignorent la population finie ; la loi hypergéométrique, comme au n° 217, les resserre.
- **JX.** C'est l'angle mort du score seul. Zéro tir sur 15 borne la précision de la strate à ≈ 18 %. L'effectif de 15 est un jugement.
- **J3.** Si les 1 à 5 tirs du scénario de Bioko tombaient tous dans J3 (≈ 1 350 enregistrements si J en compte ≈ 15 000, à mesurer), 20 extraits en trouveraient au moins un avec une probabilité de 1,5 à 7 % seulement. J3 sert donc au catalogue des faux amis à score moyen, pas à la découverte.
- **J4.** Chaque extrait y représente ≈ 8 700 enregistrements du corpus (1/π). Un seul tir trouvé ferait exploser l'estimation ; on le rapportera comme tel. La strate décrit le fond et garantit que tout enregistrement a une chance d'être tiré. Les négatifs du benchmark se prennent sans écoute (50 présumés par positif, `detecteur.yaml`).
- **Aucun enregistrement entier tiré au hasard** (`enregistrements_entiers: 0`). Avec 1 à 5 tirs pour 16 600 enregistrements, 10 enregistrements tirés au hasard en contiendraient un avec une probabilité inférieure à 0,3 %.

**Pas d'arrêt intermédiaire.** Le plan s'écoute en entier : 134 extraits, soit 33,5 min d'audio. Cela remplace la règle d'arrêt à 60 extraits, pour trois raisons. Un regard qui n'arrête la file que si rien n'est trouvé biaise les estimations faites quand on continue. L'économie serait faible. Et les voies de repli (jeux externes, détecteur d'impulsions) démarrent de toute façon en parallèle. Consignes : écouter dans l'ordre de la file, sans rien sauter. Un extrait inécoutable reçoit un commentaire et compte comme non-réponse. Si la file n'est pas finie, vérifier l'ordre réel d'écoute par les dates d'envoi avant de recalculer π avec les n_h effectivement écoutés.

**Règle de décision, fixée avant l'écoute (but n° 1).**

- Le logit sert de tri à un seuil t, pris parmi les frontières gelées (bas de J1, bas de J2), si deux conditions sont remplies :
  - son rappel sur les tirs du Vietnam (un tir par enregistrement, 59 enregistrements) a une borne basse de Wilson ≥ 0,5 au seuil t (jugement) ;
  - la borne haute des fausses alarmes par micro et par jour au seuil t, estimée sur la file, ne dépasse pas FA_max (voir « Métriques »).
- La précision de J1 et de J2 est rapportée, incertains comptés négatifs puis positifs, sans seuil de réussite. Avec 1 à 5 tirs attendus dans le préfixe, une précision de quelques pour cent peut déjà être un tri utile : à Bioko, le détecteur de Cornell a servi avec 2,3 % de précision (Branch et al. 2022).

**La file 1 choisit, une file 2 confirme.**

- Aucun seuil n'est choisi sur les scores évalués (DECISIONS §6 : seuils sur des scores hors-fold).
- Le seuil opérationnel et le meilleur score se choisissent sur la file 1. Leurs fausses alarmes et leur précision se mesurent sur une file 2, tirée dans la tranche suivante de l'ordre aléatoire (rangs n + 1 à n'). Cette tranche est un échantillon indépendant de la file 1 : π = (n' − n)/(N − n) × n_h/N_h.

**Repli avec le script tel quel**, par fenêtre et sans domaine : déconseillé. Ce repli ne sait ni les domaines, ni le recensement, ni la strate de désaccord, ni la sortie de la piste sourde. Ces points se traiteraient à l'analyse, par estimation par domaine, au prix d'environ la moitié du budget des strates hautes. Le plan, au format de `--plans` :

```json
{
  "cible": "coup_de_feu",
  "score": {"formule": "colonne", "colonnes": ["Gunshot_and_gunfire"]},
  "strates": [
    {"nom": "sommet", "quantile_bas": 0.9999, "quantile_haut": 1.0, "n": 20},
    {"nom": "haut", "quantile_bas": 0.999, "quantile_haut": 0.9999, "n": 40},
    {"nom": "moyen_haut", "quantile_bas": 0.99, "quantile_haut": 0.999, "n": 35},
    {"nom": "moyen", "quantile_bas": 0.9, "quantile_haut": 0.99, "n": 25},
    {"nom": "bas", "quantile_bas": 0.0, "quantile_haut": 0.9, "n": 14}
  ],
  "une_fenetre_par_enregistrement": false,
  "enregistrements_entiers": 0,
  "contexte_avant_s": 5,
  "contexte_apres_s": 5,
  "justification": "protocole.md, Coups de feu : repli par fenêtre, logit seul, strates hautes surreprésentées"
}
```

Points de lancement :

- Lancer le script avec `--dossier detecteurs/Gunshot/annotations/files_ecoute`, sinon la file va dans le dossier d'annotations de Blanci.
- La strate « sommet » compte 40 fenêtres issues de 32 enregistrements, d'où un n réduit à 20. Deux extraits d'un même enregistrement peuvent se chevaucher, par exemple 6724… aux fenêtres de 60 et 65 s. Les secondes communes sont alors annotées deux fois : on garde les deux envois, et un désaccord entre eux sert de contrôle de cohérence.
- `une_fenetre_par_enregistrement: true` rendrait π inexacte : à éviter.

### Le budget de ≈ 150 extraits suffit pour décider, pas pour entraîner

- **Il suffit pour trois choses :**
  - décider si le logit sert de tri : précision de J1 à ± 0,14 et de J2 à ± 0,17, plus le rappel externe ;
  - dresser un premier catalogue des faux amis, soit une centaine de négatifs écoutés, dont environ la moitié à score haut ;
  - décrire la tête de P.
- **Il ne suffit pas pour entraîner.** On aura au mieux quelques tirs, alors que la référence du Belize en a 597 (Katsis et al. 2022) et que les sondes sur CLAP progressent encore à 50 exemples par classe (Saripalli et al. 2026). Les positifs d'entraînement viendront des jeux externes et, si l'ONF l'accepte, de tirs de contrôle.
- **Coût.** 150 × 15 s = 37,5 min d'audio. Le temps par extrait (écoute, spectrogramme, étiquette) n'est pas sourcé pour les tirs : il se mesure sur les 20 premiers.

### Conduite de l'écoute

1. **Étalonner l'oreille**, hors base, avec les réglages du poste.
   - Références : 10 tirs du Belize ; 10 tirs de la savane à 150 et 350 m, un par groupe (24 et 15 groupes disponibles) ; 10 tirs vietnamiens, un par enregistrement ; 10 extraits d'orage choisis à l'oreille, car `storm/` n'a pas d'étiquette par extrait et peut ne contenir que de la pluie.
   - Les références n'ont rien au-dessus de 4 kHz (Belize) ou de 8 kHz (Vietnam, savane), et la savane est un milieu ouvert. Les écouter à côté d'extraits ONF filtrés aux mêmes fréquences, ou mieux, à côté de tirs externes insérés dans des fonds ONF.
   - Ajouter une dizaine de faux amis locaux dès qu'on en trouve.
2. **Extrait de 15 s.** Si la queue d'un tir dure moins de 5 s, l'extrait contient le tir entier dès qu'une partie du tir tombe dans la fenêtre du maximum : c'est le rôle des 5 s de contexte. Les logits sont calculés sur un pavage de 5 s sans recouvrement : un tir coupé par un bord se répartit sur deux fenêtres moins hautes et descend dans le classement. L'effet est à mesurer, en insérant des tirs externes à des décalages tirés au hasard.
3. **Écoute à l'aveugle.** Le script mélange l'ordre et retire score et strate. Mais `candidats.csv` porte le site et `start_utc`, que le poste affiche (à vérifier) : qui connaît le calendrier des relevés reconnaît un jour d'équipe. Masquer la date si le poste le permet. Sinon, faire réécouter les faux amis classés `equipe` par une personne qui ignore les dates des relevés. Piste : celle lue par Perch (`channel`), l'autre étant permise avant de conclure.
4. **Tout l'extrait est annoté.** Avec la source « plan », tout ce qui n'a pas d'intervalle devient négatif (`app.py`, n° 196).
5. **Le temps par extrait est noté.**
6. **Double écoute.**
   - Une seconde personne, à désigner, réécoute tous les `coup_de_feu` et `coup_de_feu_uncertain`, 20 faux amis de J1 et J2 tirés au hasard et 15 extraits « rien » tirés au hasard dans J1 à J3. Elle ne voit pas la première étiquette (« Masquer les annotations de »).
   - Les extraits « rien » mesurent les tirs manqués, principal risque pour les tirs lointains de qualité C.
   - Les accords sont rapportés en effectifs bruts : il y a trop peu d'unités pour un kappa. Les désaccords se tranchent ensemble.
   - Toutes les études de tirs vérifient les positifs à la main (état de l'art, §1), et les craquements de branches trompent aussi l'oreille (Katsis et al. 2022).
7. **Voisinage, hors plan, dans une file à part.**
   - La file s'appelle `coup_de_feu_voisinage`, avec la source « plan » pour limiter l'extrait (sinon les 105 s autour deviendraient négatives, n° 182 et 196) et une colonne `prob_tirage` vide.
   - Pour chaque tir confirmé, on écoute les autres micros du même site au même créneau, sur ± (dérive des horloges + distance entre micros / vitesse du son). Le son parcourt un kilomètre en ≈ 2,9 s, à ≈ 345 m/s vers 25 °C (valeur physique). La fenêtre à 0 s est exclue de la comparaison, ou jugée par rapport à la répartition des décalages.
   - Au plus 10 extraits. Leur π n'est pas défini : ils n'entrent jamais dans les estimations.
   - Avant l'analyse, vérifier par jointure avec `tirage.csv` que chaque unité du plan retrouve son π et qu'aucune unité de voisinage n'y entre.
   - Ces extraits confirment le tir, mais un seul micro ne prouve pas un artefact (directivité). Ils approchent la portée, une fois les distances entre micros connues. Ils fournissent aussi des positifs d'entraînement, regroupés avec leur événement.

### Où annoter : une base propre au détecteur Gunshot

Le poste d'un autre détecteur que Blanci exige sa propre base (`workbench.require_database`), où chaque étiquette référence un enregistrement de cette base (`kit/core/db.py`). Or les enregistrements ONF sont dans la base de Blanci, et la file tirée porte les identifiants de Blanci. Quatre voies sont possibles ; Léonard tranche.

- **Option 4, la moins chère, à vérifier d'abord : une copie du fichier de la base de Blanci comme base de Gunshot** (`detecteurs/Gunshot/data/db/detecteur.sqlite`).
  - La garde `_check_own_data` (`kit/core/config.py`, l. 95-122) refuse le chemin de la base de Blanci, pas une copie posée ailleurs.
  - Avantages : on garde les identifiants, les sites, les micros et les pistes de la file, sans traduction ni copie d'audio. Les voisins de tous les micros sont présents, et `paths.raw` pointe vers les disques, en lecture seule.
  - À vérifier dans le code :
    - Blanci identifie un enregistrement par son nom (`recorder.recording_id: name`), Gunshot par défaut par son chemin (`path`). Il faut mettre `name` dans `detecteurs/Gunshot/local.yaml` avant tout inventaire sur cette copie ;
    - les tables de labels, d'extraits et d'intervalles d'A. blanci sont à purger, sinon le poste les montre et l'entraînement les lit ;
    - les drapeaux de Blanci sont à recalculer avec ceux de Gunshot (`kit gunshot qc`) ;
    - le poste doit retrouver l'audio sur les disques branchés ;
    - la taille du fichier est à mesurer.
  - Limite : la copie est figée à sa date.
- **Option 1 : copier les enregistrements tirés.**
  - On les copie, en lisant le disque sans y écrire, dans `detecteurs/Gunshot/audio/ONF_file1/<site>/<micro>/`, avec les noms de site de Blanci, puis on lance le clic 1 du détecteur.
  - L'identifiant devient le chemin sous `audio/` (`recorder.recording_id: path`). Il faut versionner dès la copie la table de correspondance entre identifiants de Blanci et chemins copiés, et traduire ensemble `candidats.csv` et `tirage.csv`, faute de quoi les π sont perdus.
  - Taille : ≈ 23 Mo par fichier de 2 min en 48 kHz stéréo (commentaire de `kit/inputs/ingest.py`), soit ≈ 3,5 Go pour 150 fichiers. Il faut deux passages si les fichiers sont sur les deux disques. `audio/` n'est jamais committé.
  - Copier d'avance les voisins de J1 et P1 coûterait ≈ 30 Go en ordre de grandeur (45 enregistrements × ≈ 30 micros × 23 Mo) : mieux vaut copier après l'écoute, pour les seuls tirs confirmés, en un second passage sur le bon disque.
  - Limite : la base ne contient pas le reste du corpus, donc ni les scores du corpus entier (les négatifs présumés du benchmark ont été retirés au n° 231).
  - Pour passer ensuite à l'option 2 : face à un doublon, le premier fichier inventorié l'emporte (`ingest.py`, l. 442-458). En mode `path`, avec une racine qui change, le comportement reste à vérifier.
- **Option 2, pour l'entraînement : inventorier tout le corpus en lecture seule** par `paths.raw` dans `detecteurs/Gunshot/local.yaml`.
  - `kit/core/config.py` le permet : `raw` n'est pas un chemin écrit, et « un détecteur (Rain, Gunshot) peut partager le corpus de l'ONF ».
  - L'inventaire prend pour site le dossier sous le jeu (`ingest.py`), soit le nom du relevé et non l'un des 10 sites : il faut une correspondance entre micro et site.
  - Les deux disques ne sont branchés qu'un à la fois. La durée de l'inventaire est à mesurer. Il faut aussi une table de correspondance entre identifiants pour les logits.
- **Option 3, déconseillée : annoter dans le poste de Blanci.**
  - Chaque extrait écouté deviendrait négatif pour A. blanci partout où rien n'est tracé (`app.py`), alors que personne n'y aurait cherché A. blanci.
  - Tout enregistrement étiqueté sortirait des tirages futurs de Blanci (n° 196), ce qui changerait leurs probabilités d'inclusion.
  - Un commentaire du type « en cours de manipulation » écarterait l'enregistrement du corpus de Blanci (`discard`).
  - `coup_de_feu` n'y serait qu'un `custom_…`, ignoré par l'entraînement.

### Jeux externes : le rappel, jamais la précision

| Jeu | Tirs : extraits et groupes indépendants | Milieu, format | Usage |
|---|---|---|---|
| Belize (Katsis et al. 2022) | 747 extraits (597 + 150), venus de 69 jours de tir en entraînement et 27 en validation ; 357 des 749 tirs viennent d'une seule campagne de tirs contrôlés ; 35 235 fonds | forêt tropicale, AudioMoth à détection de tirs embarquée, 8 kHz, 4 s | rappel de Perch utilisé tel quel, optimiste : les positifs ont été retenus, au moins en partie, par le détecteur embarqué (rappel 0,64 sur le test de Prince et al. 2019, 0,84 jusqu'à 500 m) ; positifs d'entraînement ; ses fonds, qui comprennent des faux positifs du détecteur embarqué, comme confusions |
| Vietnam (Vu et al. 2024) | 88 extraits distincts de 59 enregistrements (27 jours), sans les 510 copies du Belize | forêt tropicale, smartphones, 16 kHz ; tirs isolés à la main dans Raven | référence principale du rappel en forêt ; rappel d'une tête sur des groupes jamais vus |
| Savane (Wirén et Nordenram 2025) | 331 extraits, ≈ 106 groupes : 33, 34, 24 et 15 groupes à 10, 50, 150 et 350 m ; orages : 21 204 extraits de 6 enregistrements, sans étiquette par extrait | savane, 16 kHz, 2 s | rappel selon la distance (milieu ouvert, donc majorant de la portée en forêt ; ± 0,23 au pire à 350 m) ; tonnerre comme faux ami, extraits choisis à l'oreille |
| Albufera (EUSIPCO 2023) | 55 tirs, 171 sons de fond | lagune, Song Meter Mini, 24 kHz, 3 s ; sans licence | test interne seulement |
| Nouabalé-Ndoki (Wrege et al. 2024) | 86 événements, 319 détonations, datés sans heure | forêt, 83 fichiers de 24 h à 8 kHz (≈ 1,3 Go chacun) | fausses alarmes sur 24 h, nuit comprise, mais sur des journées de chasse : un majorant ; tirs à retrouver |
| C3GD, Kabealo et al., Philippines | 12 112 extraits de 579 enregistrements, de 2 à 100 m ; 2 148 extraits (6 212 tirs) de 549 enregistrements ; 421 fichiers, plus 75 de pétards | stands et champs, de 44,1 à 51,2 kHz | sources proches à insérer dans des fonds ONF ; contrôle d'index (C3GD à 2–10 m) ; pétards des Philippines comme faux amis |
| FSD50K | 482 extraits étiquetés `Gunshot_and_gunfire` (348 + 134) ; audio non téléchargé | Freesound, prises proches | contrôle d'index seulement, jamais une mesure, puisque Perch a appris sur FSD50K |

Règles d'usage :

- **Ces jeux mesurent le rappel, jamais la précision ni les fausses alarmes.** Leurs fonds et leur prévalence ne sont pas les nôtres : la précision du Belize vaut 0,85 en validation, mais 0,57 sur un site à plus de 60 km (Katsis et al. 2022).
- **Fuite entre apprentissage et mesure.** Les 510 tirs d'entraînement du Belize sont copiés tels quels dans le jeu Vietnam, et le découpage du Belize partage 2 jours entre les tirs d'entraînement et ceux de validation (`belize/SOURCE.md`). Le rappel d'une tête apprise sur le Belize se mesure donc sur les 88 extraits vietnamiens distincts, groupés par enregistrement, ou sur la validation du Belize sans ses 2 jours communs. Seul Perch, utilisé tel quel, se mesure sur tout le Belize.
- **Calcul du rappel.** Pour chaque frontière gelée, on calcule la part des tirs externes dont la fenêtre dépasse le seuil, avec un intervalle de Wilson, jeu par jeu, sans jamais regrouper les jeux.
- **Pseudo-réplication.** Regrouper par enregistrement, par groupe ou par jour avant tout calcul, comme le décrivent les fiches `SOURCE.md` : copies entre Belize et Vietnam, fenêtres chevauchantes de la savane, plusieurs micros par tir dans C3GD et chez Kabealo.
- **Format.** Les extraits de 4 s (Belize) et de 2 s (savane) sont plus courts que la fenêtre de 5 s de Perch : on les insère dans une fenêtre de fond ONF tirée au hasard, à un décalage tiré au hasard. À 8 kHz, le Belize n'a rien au-dessus de 4 kHz : comparer avec des extraits ONF filtrés à 4 kHz, l'effet étant à mesurer. Les logits de ces jeux restent à calculer, avec la même tête refaite que `logits_perch_v2.py`.
- **Insertion.** Insérer « à son niveau » n'a pas de sens entre enregistreurs non étalonnés, et un extrait du Belize apporte son propre fond, qui s'ajoute à celui de l'ONF et sous-estime le rappel. On rapporte donc le rappel en fonction du rapport signal sur bruit inséré, sur une grille fixée d'avance, par exemple 0, 5, 10 et 20 dB, plages de Clavel et al. 2005 et de Gerosa et al. 2007. La distribution des rapports signal sur bruit des positifs fixe le compromis entre tirs manqués et fausses alarmes (mêmes sources). On mesurera ensuite le rapport signal sur bruit des tirs ONF trouvés.
- **Nouabalé-Ndoki.** Les journées ont été choisies parce qu'elles portent un événement de tirs, trouvé par le détecteur de Cornell, dont le rappel est inconnu, et daté sans heure. Un vrai tir absent de la liste compterait à tort comme fausse alarme : il faut écouter chaque alarme avant de la compter. Commencer par 2 ou 3 fichiers.
- **Rappel selon la distance en forêt guyanaise.** Seule une campagne de tirs de contrôle à distance connue le donnerait, comme au Belize, à Korup et en forêt atlantique.

### Heures : un corpus de jour pour une chasse souvent de nuit

- **Le corpus couvre seulement de 5 h à 19 h** (heure locale, UTC−3), 2 min toutes les 30 min (programme des Song Meter, `detecteurs/Blanci/detecteur.yaml`), soit 6,7 % du temps de ces heures.
- **La littérature diverge sur l'heure des tirs, et rien n'est publié pour la Guyane :**
  - presque tous de nuit au Belize (Prince et al. 2019, cité par `detecteur.yaml`) ;
  - deux tiers de nuit à Korup (Astaras et al. 2020, notes ; `detecteur.yaml` le cite d'après Astaras et al. 2017) ;
  - pic de 10 h à 14 h au Vietnam (Vu et al. 2024) ;
  - chasse de jour découverte au Dja, là où on la croyait nocturne (blog Google Cloud 2020, notes) ;
  - plus de tirs les nuits sans lune au Guatemala et au Honduras (Lynam et al. 2025).
- **Trois conséquences :**
  - tout chiffre tiré du corpus ONF est un chiffre de jour, qu'on ne peut pas ramener à 24 h, puisque la part nocturne publiée va de presque rien à presque tout ;
  - un détecteur appris sur des fonds de jour n'est pas validé la nuit (chœurs d'insectes et d'anoures) : le tester sur les fichiers de 24 h de Nouabalé-Ndoki avant tout usage nocturne ;
  - l'heure n'entre pas dans les strates de la première file, et les heures de pic gardent la valeur générique de `detecteur.yaml`. Le profil horaire du préfixe est dominé par deux ou trois journées et ne dit rien de la chasse.
- **Seule une programmation de nuit sur quelques enregistreurs** donnerait la part nocturne en Guyane (question à l'ONF).

### Métriques pour un gestionnaire

Chaque chiffre est estimé avec les poids 1/π (DECISIONS §6), affiché avec l'effort en face, et porte la mention « de jour, tirs entendus ».

- **Fausses alarmes par micro et par jour d'enregistrement**, à un seuil t fixé d'avance sur une frontière gelée.
  - Estimateur unité par unité : FA(t) = Σ (1 − y_i)/π_i sur les enregistrements tirés dont le score dépasse t, divisé par les jours-micros de la même base de sondage (le stock Perch, ≈ N/28 ≈ 3 800, à compter dans la base). P et J sont sommés : un gestionnaire aura lui aussi des jours de pose, qui sont des jours partiels.
  - Comme les quantiles diffèrent entre P et J, un seuil global ne tombe pas sur une frontière commune. L'estimateur unité par unité s'applique quand même.
  - L'intervalle tient compte du plan à deux phases (Särndal, Swensson et Wretman 1992, ch. 9, hors dépôt).
  - Un jour d'enregistrement fait ≈ 28 enregistrements, soit ≈ 57 min d'audio (`tirs_heures.csv` et programme des Song Meter).
- **Repère publié.** Les détecteurs publiés font de 46,4 à 228 fausses alarmes par heure d'audio (Saripalli et al. 2026 ; Prince et al. 2019), soit ≈ 44 à 217 par micro et par jour à notre programme. C'est 35 à 450 fois la charge acceptable calculée ci-dessous, mais ces taux ont été mesurés sur d'autres fonds.
- **Charge de vérification.** FA_max par micro et par jour = (A − V)/(7 × M), avec A le nombre d'alarmes vérifiables par semaine, V les vraies alarmes et M le nombre de micros actifs.
  - Pour 1 h par semaine : A = 360 à 10 s par alarme (règle d'A. blanci, DECISIONS §6), ou 240 à 15 s, la durée d'un extrait.
  - Exemples, avec V négligeable : M = 40 (RNRT) donne 1,29 ou 0,86 ; M = 71 (Mataroni, n° 196) donne 0,72 ou 0,48.
  - Le temps réel par alarme est à mesurer.
- **Tirs par site et par mois** : seulement sur le corpus entier, après vérification des alarmes. La détectabilité varie entre sites (fond stationnaire, pluie, portée), et comparer des comptes confondrait chasse et détectabilité : il faut un modèle d'occupation, qui sépare présence et détection (Martínez Pardo et al. 2022). Pour la file 1, on liste les tirs trouvés, sans taux.
- **Événements.** On regroupe les tirs à 30 min (Wrege et al. 2024) ou à 1 h (Dobbins et al. 2020, qui attribuent un tir entendu par plusieurs enregistreurs au plus proche). Un tir entendu par plusieurs micros compte une fois, à condition que les décalages soient compatibles. La part des jours-micros avec au moins un tir fournit l'historique de détection d'un modèle d'occupation.
- **Précision des alarmes après vérification**, avec les deux bornes des incertains.
- **Pluie comme covariable** : seulement après validation du détecteur Rain, dont les erreurs sont inconnues. D'ici là, on utilise la pluie notée à l'écoute sur les extraits du plan.
- **Restitution rétrospective, pas d'alerte en temps réel.** Katsis et al. 2022 le recommandent : les gardes ne peuvent pas exploiter les alertes, la charge des fausses alarmes est lourde, et la sécurité est en jeu. La diffusion des lieux et dates de tirs est à décider avec l'ONF.

### Référence à battre

1. **Perch 2.0, sortie `Gunshot_and_gunfire` utilisée telle quelle, avec un seuil global.** On mesure ses fausses alarmes par micro et par jour sur l'échantillon ONF pondéré, et son rappel sur les jeux externes. Critère commun à toutes les comparaisons : au seuil qui donne le rappel r sur le jeu externe E, fixés d'avance (r = 0,5 sur le Vietnam, jugement), on compare les fausses alarmes sur l'ONF. Une tête doit en faire moins, son rappel étant mesuré sur des groupes qu'elle n'a pas vus.
2. **Le détecteur de Katsis et al. 2022**, seul détecteur forestier publié : un ResNet18 affiné, avec code et poids publics. Il demande OpenSoundscape 0.5.0 ou 0.6.0 et travaille à 8 kHz sur des extraits de 4,09 s, avec un spectrogramme de 0 à 2 kHz. C'est un second étage, appris sur des extraits retenus par le détecteur embarqué : appliqué à toutes les fenêtres, il sortirait de ses données d'apprentissage. On reproduit donc la chaîne à deux étages, avec en premier étage le détecteur d'impulsions du point 3 (le code du modèle de Markov caché d'AudioMoth reste à chercher). Sinon, le résultat est présenté comme celui du « second étage seul », sans comparaison avec 0,85 ou 0,57. Le coût d'installation est à mesurer.
3. **Un détecteur d'impulsions sous 2 kHz, sans apprentissage** : les débuts de notes de `kit blanci onsets` sur la bande 250–2 000 Hz de `cibles.yaml`, dans l'esprit de Prince et al. 2019. Il donne une référence de fausses alarmes par jour, et une voie de repli pour trouver des tirs si Perch n'en met pas en tête.
4. **En option, le logit `Gun` de BirdNET 3.0.1**, non calculé à ce jour.

Les comparaisons se font par enregistrement :

- bootstrap à l'intérieur de chaque strate (des unités, ou des grappes site × jour de la strate), en gardant les poids 1/π. La variance de la première phase s'y ajoute ;
- compte des tirages valides (`n_valid`, comme dans `detecteur.yaml`) ;
- liste des comparaisons fixée d'avance (les références 2 à 4 contre Perch), avec correction de Holm ;
- sous ≈ 10 tirs (jugement), aucun test : on rapporte les écarts de précision par strate.

Écart au `README.md` à trancher : le benchmark du pipeline groupe ses folds par micro. Avec des tirs co-détectés, un même événement passerait d'un fold à l'autre : il faudrait grouper par site et jour.

### Limites

- **Rareté.** La file peut ne contenir aucun tir. Aucun rappel ne se mesure sur le corpus ONF : il viendra des jeux externes, avec leurs écarts de milieu et de capteur.
- **On observe l'alarme, pas l'enregistrement.** Seules 15 s sur 120 sont écoutées. Un tir placé ailleurs dans un enregistrement dont le maximum est un coup de tonnerre est manqué par construction.
- **Jour seulement**, et 6,7 % du temps de ces heures.
- **Portée et conditions d'écoute inconnues :**
  - portée de 0,5 à 1,5 km dans la littérature, sans aucune courbe pour un Song Meter Mini 2 ni pour la Guyane ;
  - directivité de 20 dB ;
  - masquage par le fond stationnaire et par la pluie, à mesurer par insertion à rapport signal sur bruit contrôlé : une corrélation entre logits ne mesure pas un masquage ;
  - pistes de gains inversés selon les points (n° 215).
- **Trou dans la base de sondage.** La base de sondage est le stock Perch de Blanci. Les enregistrements que Blanci écarte (`muffled`, `silent`, `duration_off`, `off_campaign`) n'y sont pas, alors que Gunshot garde `muffled`. L'ampleur du trou est à mesurer.
- **Variance du préfixe.** Le préfixe couvre 15,5 % du corpus : à la variance des strates s'ajoute celle de la première phase.
- **Portée des intervalles.** Le Wilson de J1 et de J2 vaut pour la précision dans ce corpus fini. Pour d'autres micros ou d'autres jours, l'unité indépendante est l'événement (site × jour), bien moins nombreux.
- **AP non interprétable avec très peu de tirs.** Avec moins de ≈ 10 tirs (jugement), l'AP pondérée ne veut rien dire : on rapporte la précision par strate et le nombre de tirs.
- **Annotateur.** Les craquements et les coups trompent aussi l'oreille. La double écoute ne mesure les tirs manqués que sur 15 extraits « rien ».
- **Logit non calibré**, décalé selon le site, la campagne et l'enregistreur.
- **Pression de chasse inconnue** sur les 10 sites (villages, pistes, orpaillage).
- **Ce qu'on mesure.** Un tir entendu n'est pas un acte de braconnage, et seule la chasse au fusil s'entend : pièges et chiens sont silencieux (Astaras et al. 2020 ; Dobbins et al. 2020).

## Pluie

Cette section fixe ce qu'on annote pour le détecteur `Rain` (ses cibles : une seule, `pluie`, taxon non biologique), comment on tire la première file d'écoute et comment on juge les têtes. Elle s'appuie sur `detecteurs/Rain/` (README, `cibles.yaml`, `detecteur.yaml`), sur l'état de l'art (`documentation/biblio/etat-de-l-art-coups-de-feu-pluie-kwata.md`, sections 2 et 5, et les notes `pluie_ecoacoustique.md` et `pluie_mesure_acoustique.md`), sur le premier regard aux logits de Perch 2.0 (`documentation/tirs-pluie-kwata/logits-partiels/` : 16 600 enregistrements, soit 15,5 % d'un cadre de 107 295, et 398 472 fenêtres de 5 s), sur le code du poste et de l'entraînement, et sur la méthode d'A. blanci (DECISIONS §5, §6, n° 196). Au 04/12/2026, il n'existait aucun catalogue de jeux externes de pluie (ni `documentation/biblio/jeux-de-donnees-coups-de-feu-pluie-kwata.md`, ni `data/external/pluie/*/SOURCE.md`).

### Écarts aux fichiers du détecteur et au code

La section s'écarte des fichiers du détecteur ou suppose du code qui n'existe pas en dix points, tous à trancher par Léonard :

| Point | Fichier ou code actuel | Proposé ici |
|---|---|---|
| Égouttement | README : faux ami | positif « eau qui tombe », avec l'attribut `egout` ; décision de le compter reportée |
| Micro mouillé sans pluie audible | README : un épisode étouffé dû à l'eau « est alors de la pluie » | `pluie_uncertain`, attribut `mouille`, écarté de l'apprentissage |
| Identifiant | README et `config/default.yaml` : `recording_id: path` | `name`, comme Blanci |
| Plis | clic 2 : plis groupés par micro, 5 plis (`head.n_splits`, `dataset.benchmark_folds`) | un site tenu à l'écart par pli : script à écrire |
| Repondération | clic 2 : aucune ; `prob_tirage` n'est lu que par `annotation/plan.py` et `exploration/inventaire.py` | poids 1/π : même script |
| Étiquettes ajoutées (`custom_…`) | README et docstring d'`annotation/etiquettes.py` : « ignorées par l'entraînement » | le code en fait des négatifs durs (voir « Étiquettes ») : la doc ou le code est à corriger |
| Qualité des bases reçues | `inputs/externes.py` ne lit aucune qualité | intensités perdues tant que l'import n'est pas étendu |
| Classe hors cibles `rain` | proposée par le poste (`workbench.ANSWERS`) | à masquer pour ce détecteur (code) |
| Script de tirage | `scripts/tirs_pluie_kwata/tirer_files.py` : strates de fenêtres, π par fenêtre, `prob_tirage` dans `candidats.csv`, base et dossier de sortie de Blanci par défaut | strates d'enregistrements, unités (micro, jour), π dans `tirage.csv` seulement, sortie dans `detecteurs/Rain/` |
| Ulloa et al. 2019 | README : dix épisodes « tous prédits par la pluie des 24 à 72 h » | formulation de l'état de l'art, ci-dessous |

### Ce que le détecteur doit mesurer

Le README du détecteur lui donne deux usages. Le premier est de servir de covariable à la phénologie des grenouilles. À la montagne de Kaw, une forêt aléatoire sur les variables météo prédit les dix épisodes de reproduction explosive suivis, avec 9,6 % de faux positifs hors sac ; la pluie des 24 h précédentes et le cumul sur 48–72 h en sont les meilleurs prédicteurs (Ulloa et al. 2019 ; état de l'art l. 73 ; n = 10 épisodes, cinq mares temporaires). Les espèces en cause (*Chiasmocleis*, *Trachycephalus*, *Ceratophrys*, note `pluie_ecoacoustique.md`, Q4) ne se reproduisent pas comme A. blanci : pour elle, le lien est à tester, pas à supposer. Le second usage est de contrôler le masquage : sous la pluie, un CNN de lagopède perd environ 3 dB de détectabilité (Rouch et al. 2025). Pour A. blanci, l'activité reprend en novembre–décembre « avec les premières pluies », et les mâles chantent aussi « les jours humides de saison sèche » (DECISIONS l. 55 et 59). Le détecteur doit donc entendre toute eau qui tombe au micro, quelle que soit son intensité, et pas seulement la pluie forte que vise hardRain (Metcalf et al. 2020). L'erreur qui compte est celle sur la part de temps pluvieux, mesurée par intensité. Par site, elle ne sera qu'indicative (voir « Phénologie »).

### Définition opérationnelle

On annote seulement ce qui s'entend dans l'enregistrement écouté, sur **la piste encodée** (colonne `channel` de la file, voir « Où annoter »).

Une fenêtre est positive `pluie` quand on entend **de l'eau tomber**, c'est-à-dire des impacts de gouttes nombreux (sur le feuillage, le sol, le boîtier), qu'ils viennent de la pluie en cours ou du feuillage qui s'égoutte. On mesure ainsi l'eau qui traverse le couvert et en tombe : un relecteur de Xavier et al. 2026 (prépublication) définit ce throughfall comme « drops through and from the canopy » (note `pluie_ecoacoustique.md`, Q2). On ne mesure pas la pluviométrie. Sans pluviomètre au pied des enregistreurs, aucune intensité en mm/h n'est accessible ; même avec un pluviomètre, Alkhatib et al. 2023 n'obtiennent qu'un R² de 0,52 hors site (21 épisodes).

**Pourquoi l'égouttement entre dans la classe positive (écart au README).** Rien ne permet aujourd'hui de séparer de façon reproductible une pluie faible d'un égouttement dans des enregistrements de 2 min isolés toutes les 30 min. L'annotateur ne sait pas s'il pleut encore au-dessus du couvert. « De plus en plus espacées » suppose de suivre les gouttes sur plusieurs minutes. Aucune étude ne décrit l'égouttement acoustiquement (lacune de `pluie_ecoacoustique.md`, Q4). Comme c'est probablement le faux ami le plus fréquent après une averse (non sourcé), en faire un négatif rendrait la part de temps pluvieux dépendante de l'annotateur. On applique donc « annoter fin, décider gros » (DECISIONS §5.11) : une classe positive reproductible, de l'eau qui tombe, et un attribut qui dit d'où elle vient. Compter ou non l'égouttement dans la covariable se décide après avoir mesuré l'accord sur cet attribut. Si Léonard maintient l'égouttement en faux ami, comme le README, il faut trois choses : un critère qu'on peut compter (impacts distincts par 5 s au spectrogramme et régularité de leur espacement, seuils fixés sur les 20 premiers enregistrements), l'étiquette `custom_egouttement` (un négatif dur d'après le code) et une double écoute de ce couple de classes.

| Cas | Étiquette | Attribut (qualité) | Pourquoi |
|---|---|---|---|
| Pluie forte, modérée ou faible ; bruine dont on entend les impacts | `pluie` | `forte`, `moderee`, `faible` | usage en covariable : toute pluie compte ; Brown et al. 2019 rangeaient la pluie faible en « pas de pluie » parce que leur usage était le filtrage |
| Égouttement : impacts isolés, sans pluie apparente | `pluie` | `egout` | voir plus haut ; l'eau goutte longtemps après la pluie (Bradfer-Lawrence et al. 2019) |
| Eau qui tombe, pluie faible ou égouttement sans pouvoir trancher | `pluie` | `indecis` | le doute porte sur l'attribut, pas sur la classe |
| Rumeur continue sans impact audible (averse lointaine qui approche ou s'éloigne) | `pluie_uncertain` | `rumeur` | elle ne remplit ni la définition (des impacts), ni le niveau `faible` ; à l'oreille, elle se confond avec une crique en crue, le vent dans le couvert, un moteur lointain ou le souffle de l'enregistreur (`Rain` suit `Wind` à 0,731, `Hiss` à 0,545 et `Engine` à 0,649, `correlations.csv`) ; écartée de l'apprentissage, comptée à part ; compter la pluie « sur le site » et pas seulement au micro demanderait un attribut de distance séparé de l'intensité |
| Micro mouillé (son étouffé, craquements, gargouillis) sans pluie audible | `pluie_uncertain` sur la plage concernée ; classe « son étouffé » pour l'extrait | `mouille` | **nuance le README** : on n'apprend ni « étouffé = pluie » ni « étouffé = sec » avant la mesure sur la strate E ; un micro peut rester mouillé après l'averse (non sourcé) ; l'enregistrement précédent du même micro est hors de la file : son contexte s'ajoute après coup, par jointure, jamais à l'écoute |
| Micro mouillé avec pluie audible | `pluie` | intensité | la pluie s'entend |
| Tonnerre sans pluie audible | `custom_tonnerre` | – | énergie surtout sous 200 Hz (Wang Y. et al. 2023), audible loin de l'averse (inférence de `pluie_mesure_acoustique.md`) ; c'est aussi un faux ami des coups de feu (état de l'art §5) |
| Doute : pluie ou crique ? pluie ou insecte ? | `pluie_uncertain` | – | écarté de l'apprentissage, compté à part à l'évaluation |

**L'intensité se juge sur la pluie seule, pas sur ce qu'elle masque.** Les seuils (impacts séparables par 5 s, niveau dans 0,6–1,2 kHz) sont à fixer sur les 20 premiers enregistrements. Les descriptions sont des descriptions de départ, non sourcées :

- **`forte`** : on ne sépare plus les impacts ; voile continu et large bande, net jusque dans 0,6–1,2 kHz au spectrogramme de la piste encodée.
- **`moderee`** : voile continu, mais des impacts proches restent séparables par moments.
- **`faible`** : impacts séparables, nombreux et soutenus, sans voile continu net.

Pourquoi ne pas juger par la biophonie : avec une définition par le masquage (« oiseaux et grenouilles restent nets par-dessus »), on ne distingue rien à midi quand rien ne chante, la même pluie passe d'un niveau à l'autre selon la force du chœur, et l'intensité deviendrait circulaire une fois prise comme covariable de détection des chœurs. Metcalf et al. 2020 définissent bien la pluie forte par le masquage, mais au spectrogramme (« visually masks or significantly degrades other sound events ») : notre `forte` en est proche sans être identique. Limite : le niveau entendu dépend du gain de la piste. 21 points sur 164 ont la piste 0 à 18 dB et la piste 1 à 6 dB, l'inverse des autres (DECISIONS n° 215). La séparabilité des impacts en dépend moins que le niveau. Le gain affiché par le poste (`workbench.mic_names`) est noté dans le fichier de tirage.

**Pourquoi trois niveaux.** C'est un choix de jugement, justifié par l'usage (rappel par intensité, covariable de masquage) et contrôlé par l'accord mesuré. La littérature ne dit pas si des annotateurs posent des niveaux de façon reproductible. Avanzato & Beritelli 2020 (sept niveaux, 75 % d'exactitude) et Guo et al. 2019 (Chaac : trois classes étiquetées « subjectively by trained participants » sur place, 93,9 % de vrais positifs en validation croisée sur des segments, évaluation optimiste) mesurent des classifieurs, pas des annotateurs.

### Unités

- **Fenêtre des logits** : 5 s sans recouvrement, soit 24 par enregistrement de 120 s (`logits_perch_v2.py`). C'est la grille des scores de stratification et de la part de temps pluvieux.
- **Fenêtre du stock, celle des têtes** : 5 s au pas de 2,5 s, soit 47 par enregistrement (`detecteur.yaml`, section `aggregate`). Ces fenêtres se recouvrent et aucune n'est indépendante. L'information se compte donc en enregistrements et en unités de tirage, pas en fenêtres.
- **Label d'une fenêtre** (`dataset.interval_labels`, n° 183 et 201) : la fenêtre est positive dès que sa durée commune avec un intervalle `pluie` atteint le plus petit de trois seuils, la moitié de la fenêtre, la moitié de l'intervalle et le tampon de 1 s de `cibles.yaml` (non sourcé). Une fenêtre de 5 s avec 1 s de pluie est donc positive. Elle est « bord » (`edge`, écartée) si elle touche moins, négative si elle ne touche aucun intervalle. Pour la part de temps pluvieux, on prend la part couverte de chaque fenêtre des logits (label fractionnaire), pas ce label binaire, qui ajoute jusqu'à 4 s de chaque côté d'un intervalle.
- **Intervalle** : bornes posées à la seconde près, parce que la pluie monte et retombe en quelques secondes (jugement). On ouvre un nouvel intervalle quand l'intensité change pendant plus de 10 s (non sourcé).
- **Segment de 15 s** : c'est l'unité de hardRain, soit 8 segments par enregistrement. Il ne sert qu'à la comparaison avec cette référence.
- **Enregistrement de 2 min** : unité d'écoute (écouté en entier) et de décision. Règle fixée avant l'écoute : un enregistrement est « pluvieux » s'il porte au moins 15 s d'intervalles `pluie` hors `egout`, et « eau qui tombe » si on y compte aussi `egout`. Les 15 s reprennent la règle d'agrégation de `detecteur.yaml`, elle-même non sourcée. Une prévalence se donne toujours avec son unité : enregistrement, fenêtre ou part du temps.
- **Unité de tirage** : le couple (micro, jour local), comme le couple (point, jour) du jeu de test v1 (n° 196).
- **Épisode** : sur un micro, une suite de créneaux pluvieux consécutifs ; pour un site, l'union de ses micros. Un enregistrement de 2 min a lieu toutes les 30 min (DECISIONS l. 48–49) : la durée d'un épisode n'est donc connue qu'à 30 min près à chaque bout, et la nuit coupe tout épisode. La première file n'évalue pas les épisodes, qui demandent d'écouter des enregistrements consécutifs. Repère publié, en Amazonie avec pluviomètres : 16 % d'épisodes manqués et 20 % de faux positifs par épisode (Xavier et al. 2026, prépublication).

### À l'écoute et au spectrogramme

Le poste ouvre la vue de 0 à 10 kHz (`workbench.VIEW_TOP_HZ`). Le « 2–8 kHz » du §5.10 est périmé. L'échelle des couleurs se cale au-dessus de 500 Hz (`COLOR_FLOOR_HZ`) : l'énergie de la bande 0,2–0,5 kHz de Xavier et al. 2026 et celle du tonnerre (sous 200 Hz) n'entrent pas dans le calage. Pour le tonnerre, zoomer sur les basses fréquences (Maj + molette). La bande d'écoute de départ est celle de `cibles.yaml`, 600–5 600 Hz. **Ne jamais activer « Bande seule »** pour la pluie : le filtre couperait le tonnerre et la composante de 6–8 kHz (Brown et al. 2019).

Écouter les 2 min en entier au casque, sur la piste encodée, en suivant le spectrogramme. Une plage non écoutée ne doit pas devenir négative (n° 196). Si l'écoute entière est trop longue, couper les candidats en extraits de 30 s (`plan.test.extract_s`) et les écouter tous. Les descriptions « à l'oreille » ci-dessous sont des descriptions de départ, non sourcées sauf mention, à corriger sur les 20 premiers enregistrements.

| Son | À l'oreille | Au spectrogramme | Réponse |
|---|---|---|---|
| Pluie | crépitement continu qui monte et retombe en secondes ou en minutes | voile large bande et grain de traits verticaux brefs ; plus marqué dans 0,6–1,2 et 4,4–5,6 kHz en Amazonie (Metcalf et al. 2020), vers 6–8 kHz en Australie (Brown et al. 2019), dans 0,2–0,5 kHz sur d'autres sites amazoniens (Xavier et al. 2026) | `pluie`, avec l'intensité |
| Égouttement | gouttes isolées, irrégulières | traits verticaux isolés, sans voile continu | `pluie`, `egout` |
| Crique, cascade | souffle stationnaire sans grain d'impacts, le même d'un enregistrement à l'autre du micro, plus fort après les pluies (crue, non sourcé) | bande large constante sur les 2 min | classe « autre » pour l'extrait, code « crique 0/1/2 » en commentaire |
| Vent sous le couvert | bruissement du feuillage qui enfle et retombe en quelques secondes, large bande, très proche de la pluie (non sourcé) | bouffées ; les basses fréquences que Xavier et al. 2026 disent polluées par le vent et les avions viennent d'une forêt tempérée | « autre » ; `false_friend` si on l'a d'abord pris pour de la pluie |
| Avion, hélicoptère | grondement qui enfle puis décroît sur des dizaines de secondes (non sourcé) | énergie basse, lentement modulée | `custom_moteur` |
| Moteur de pirogue, groupe électrogène | bourdonnement stable | raies horizontales harmoniques ; `Rain` suit `Engine` (0,649) et `Boat_and_Water_vehicle` (0,720) | `custom_moteur` |
| Souffle de l'enregistreur | souffle faible et constant, présent même quand rien d'autre ne s'entend | fond uniforme ; `Rain` suit `Hiss` (0,545) | rien : ce n'est pas de la bruine |
| Parasites, glitchs (CDR ; RNRT 2LA04525, n° 194) | clics secs ou crépitement électronique | traits verticaux très réguliers ou trous | « autre » ; `false_friend` si on l'a d'abord pris pour de la pluie |
| Chœur d'insectes | stridulation ; les cigales néotropicales peuvent être fortes et larges bande (non sourcé) | bandes horizontales le plus souvent ; la règle QUT (entropie spectrale faible) n'est pas un appui : sur les données de Brown, elle ne fait pas mieux que de tout déclarer « pas de cigale » (note, Q1) | « insecte » |
| Insecte sur le micro | grattements ou bourdonnement très proches (non sourcé) | énergie forte et irrégulière | « insecte » |
| Chœur de grenouilles | notes répétées ; A. blanci : note de 0,094 s toutes les 1,4 s, à 4,48–5,41 kHz (DECISIONS l. 59) ; *Chiasmocleis* vers 3,4 kHz, *Trachycephalus* vers 1,8 kHz (Ulloa et al. 2019) | trains de notes dans une bande définie ; un chœur dense peut remplir la bande haute de hardRain | « autre amphibien » (A. blanci comprise) |
| Micro mouillé | son étouffé, craquements, gargouillis | perte des aigus (`hf_ratio`, drapeau `muffled`) | voir la définition |
| Tonnerre | grondement de plusieurs secondes | énergie sous 200 Hz (Wang Y. et al. 2023) | `custom_tonnerre` si aucune pluie ne s'entend |
| Pas ou manipulation près du micro ; oiseau à cri large bande | chocs proches ; cri très modulé | pris pour de la pluie chez Brown et al. 2019 (pas, cris d'un passereau à 5–8 kHz) | « autre » ou « oiseau » ; `false_friend` si on l'a d'abord pris pour de la pluie |
| Chute de débris au passage de primates | chocs isolés (non sourcé) | traits isolés | « autre » |

### Étiquettes dans le poste

| Ce qu'on entend | Étiquette | Qualité | Effet sur la tête binaire, d'après le code |
|---|---|---|---|
| Eau qui tombe | `pluie` | `forte`, `moderee`, `faible`, `egout`, `indecis` | positif |
| Doute ; rumeur lointaine ; micro mouillé sans pluie | `pluie_uncertain` (« pluie ? ») | aucune, `rumeur`, `mouille` | écarté (`dataset.EXCLUDED_LABELS`) |
| Tonnerre sans pluie ; moteur, avion | `custom_tonnerre`, `custom_moteur` | – | **négatif dur** : `interval_labels` donne aux fenêtres d'une étiquette sans cible son propre label avec y = 0, et `EXCLUDED_LABELS` ne contient que les douteux, `uncertain` et `edge` ; README et `etiquettes.py` disent le contraire (« ignorées par l'entraînement ») |
| Son d'abord pris pour de la pluie | `false_friend` (« faux ami ») | – | négatif dur |
| Reste de l'enregistrement | première classe cochée pour l'extrait (insecte, oiseau, autre amphibien, son étouffé, autre), sinon « rien » (`workbench.save_span`) | – | négatif |

- **L'intensité et l'origine vont dans la qualité, pas dans des étiquettes.** `pluie_chorus` (« plusieurs individus ») n'a pas de sens pour la pluie et compte pourtant comme positif : ne jamais l'utiliser. La qualité garde une tête binaire et permet le rappel par intensité : c'est le « degré » de l'option B du §5.11, pas une classe.
- **Noms des qualités.** Des mots plutôt que A/B/C : `forte`, `moderee`, `faible`, `egout`, `indecis`, `rumeur`, `mouille`. Ils sont admis (1 à 8 caractères sans accent : `etiquettes.QUALITY_PATTERN`, `service._check_quality`) et s'ajoutent par le « + » du poste. Les médailles A, B et C (or, argent, bronze, n° 198) disent la clarté du chant d'A. blanci : les reprendre prêterait à confusion. À vérifier : qu'une qualité se pose aussi sur un intervalle `pluie_uncertain`.
- **Tête à plusieurs niveaux plus tard, sous condition.** Une tête ordinale ou multi-classes (forte, faible, égouttement, sec : option 4 de l'état de l'art §5) ne se tente que si chaque niveau compte au moins 30 enregistrements indépendants (règle des sous-classes, §5.11).
- **Toujours répondre avec `pluie`**, jamais avec la classe « pluie (classe rain, hors cibles : voir pluie) » (`workbench.ANSWERS`). Cochée pour l'extrait, cette classe donne aux fenêtres hors intervalles le label `rain` avec y = 0, donc des négatifs étiquetés pluie, et pose le drapeau d'écoute `rain` (`qc.ANNOTATION_FLAGS`). Une consigne ne suffit pas : il faut masquer cette classe dans le poste de `Rain` (code). D'ici là, vérifier à chaque export qu'aucun extrait ne la porte.
- **Commentaires.** Le poste y lit des mots-clés (`labels.CONDITION_TAGS`), relus à chaque calcul. « pluie » pose le drapeau d'écoute `rain`, même dans « pas de pluie ». « ? » pose une mention d'incertitude. « poubelle », « dans le sac » (ou « la voiture »), « étouffé sur les deux pistes » (ou « micros » ; aussi avec « muffled » ou « cassé »), « à supprimer », « à écarter », « à dégager », « en train d'être posé » et « en cours de manipulation » posent `discard`, que `qc.CONDITION_FLAGS` traduit en drapeau `muffled` posé à l'écoute. La classe « son étouffé » le pose aussi. Dans la base de `Rain`, `muffled` n'écarte rien, puisqu'il n'est pas dans son `qc.exclude`. Il écarterait en revanche l'enregistrement de la base de Blanci, ou de celle de `Rain` si `muffled` revenait dans son `qc.exclude`. Ne pas écrire ces mots, dont le sens est ambigu : tout passe par les étiquettes et les qualités. Seuls codes libres : « crique 0 », « crique 1 » et « crique 2 » (absente, audible, couvre tout), et pour la strate F « autre piste : eau 0 » ou « autre piste : eau 1 ».
- **Bases reçues.** `inputs/externes.py` ne lit aucune colonne de qualité : les intensités d'une base reçue sont perdues. La règle « B si pluie » (DECISIONS n° 5, l. 464) appartenait à l'ancien import de tables, retiré le 01/12 (n° 219). Pour importer des intensités, il faut ajouter une colonne de qualité à `externes.py` (code).

### Où annoter : une base propre au détecteur Rain

`Rain` a sa propre base (`detecteurs/Rain/data/db/detecteur.sqlite`). `kit` refuse qu'un autre détecteur écrive dans les données d'A. blanci, mais le laisse lire le même audio : `paths.raw` ne fait pas partie des chemins écrits, et le code précise qu'« un détecteur (Rain, Gunshot) peut partager le corpus de l'ONF » (`kit/core/config.py`, `WRITTEN_PATHS` et `_check_own_data`). Annoter la pluie dans le poste de Blanci est exclu. Avec `multiclass` faux (le défaut), chaque extrait envoyé sans intervalle d'A. blanci y vaut « pas d'A. blanci » (`workbench.save_span`) : on y ajouterait jusqu'à 150 négatifs d'A. blanci non vérifiés, dont des faux négatifs partout où elle chante.

Deux voies sont possibles (à trancher). Dans les deux cas, il faut choisir l'identifiant avant le premier inventaire :

- **Copie de la file (proposée pour la première file).** Copier depuis le disque, sans rien y écrire, les ≈ 150 enregistrements tirés, strate E comprise, dans `detecteurs/Rain/audio/onf_pluie_v1/<site>/<micro>/`, avec le site et le micro de la base de Blanci. Cela fait ≈ 3,5 Go, à ≈ 23 Mo par enregistrement (2 216 Go pour 96 292, DECISIONS l. 50). Puis lancer le clic 1. Limite : l'audio est en double, et le clic 3 (scores sur tout le corpus) demandera de toute façon la voie suivante.
- **Disque entier.** `detecteurs/Rain/local.yaml` (non committé) avec `paths.raw` sur la racine du disque Verbatim, puis le clic 1 sur tout le corpus. La durée de l'inventaire et des contrôles audio de ≈ 107 000 fichiers sur un disque USB est à mesurer. Surtout, les disques mêlent au moins trois arborescences, aucune au format `<jeu>/<site>/<micro>` du README (`pluie_meilleures.csv`, `kwata_meilleures.csv`) : `<projet>/<relevé>/<site date>/<SM lettre_série>/[Data/]` en 2023-24, `<projet>/<RELEVE n Site - dates>/[secteur/]<micro>/[Data/]` en 2025-26 (RNRT : `Secteur_Crique_Roche`), et `audio/R4_2026-02_RHOZACE/<SITE_n …>/<micro - GI_n>/` pour Gabaret et Pai. Sites et micros seraient mal lus. Il faudrait les reprendre de la base de Blanci, en lecture seule, par identifiant, ce qui suppose le mode `name`.
- **Identifiant (irréversible) : `name` recommandé.** Avec `recorder.recording_id: name`, l'identifiant est celui de Blanci (SHA-256 du nom de fichier, `core/db.recording_id_for`) : la jointure avec les logits, le stock Perch, `ordre.csv` et les labels d'A. blanci est directe, et les annotations posées sur les copies restent attachées au même identifiant quand on passera au disque entier. Le mode `path` (défaut du README) calcule l'identifiant à partir du chemin sous `audio/`. Le fichier de tirage devrait alors porter les deux identifiants, et les annotations resteraient liées aux copies, qu'il ne faudrait jamais déplacer. Le mode `name` ne repose pas toujours sur le numéro de série : certains préfixes sont des noms choisis (« SAIMIRI_… », « ALOUATTA_… » à CDR). Il reste sûr sur ce corpus, où les disques du stage n'ont aucun nom répété en 2025-26 et un seul en 2023-24, identique (n° 211). Il ne l'est pas pour des AudioMoth reçus plus tard.

La file d'écoute :

- **Emplacement** : `detecteurs/Rain/annotations/files_ecoute/pluie_v1/` : `candidats.csv`, `LISEZMOI.md` et `tirage.csv`.
- **Enregistrement entier** : source `plan`, `offset_s` = 0, `dur_s` = durée de l'enregistrement. Pour une source `plan`, le poste limite l'écoute à la fenêtre du candidat (n° 196) ; avec ces valeurs, cette fenêtre est l'enregistrement entier.
- **Piste** : la colonne `channel` (lue par `workbench.queue_track`) impose la piste encodée du stock Perch (`stock_channels`), comme le fait déjà `tirer_files.py`. Pour E, hors du stock, on prend la piste que choisira l'encodage de `Rain`, lue après son clic 1. Après ce clic, vérifier que `Rain` choisit la même piste que le stock de Blanci. L'autre piste ne s'écoute pas, sauf pour la strate F.
- **Écoute à l'aveugle** : `candidats.csv` ne contient que les références, dans un ordre mélangé ; `score` reste vide, `reason` vaut « pluie_v1 » pour tous, et ni strate ni `prob_tirage` n'y figurent. Le poste affiche en effet `reason` et le score (`app.py`), et `plan.py` range la strate dans `reason`. Strate, scores, gain et π vont dans `tirage.csv`, joint par `recording_id`. Limite : le poste montre le site, le micro, l'heure locale et le nom du fichier, donc la date.

### Score de stratification

**`Rain` seul est peu sélectif.** Sa médiane vaut 2,53 ; 60,8 % des fenêtres dépassent 2 et 29,7 % dépassent 4 (`classes.csv`). `Water` (médiane 3,90 ; 48,4 % des fenêtres au-dessus de 4) et `Stream` (3,19 ; 40,2 %) sont plus hauts encore, et leurs rangs suivent ceux de `Rain` (corrélations de Spearman de 0,947 et 0,864 sur 200 000 fenêtres tirées au hasard, `correlations.csv`). `Rain` suit aussi `Wind` (0,731), `Engine` (0,649), `Motor_vehicle_(road)` (0,656) et `Boat_and_Water_vehicle` (0,720). Il varie en sens inverse de 4 primates sur 14 (*A. paniscus* −0,52, *Saguinus midas* −0,58, *A. chamek* −0,65, *Alouatta macconnelli* −0,66) ; les dix autres vont de −0,48 à +0,08. Hypothèse : le logit mesure d'abord un niveau de bruit large bande, commun aux classes d'eau. Limite : ces corrélations mélangent toutes les fenêtres, et les écarts de plancher entre micros les gonflent. Elles sont à recalculer micro par micro avant de conclure.

**Les criques brouillent peut-être le signal (hypothèse, à mesurer).** Les 50 fenêtres de plus haut `Rain` viennent de 38 enregistrements (`pluie_meilleures.csv`). 30 de ces fenêtres (22 enregistrements) viennent de trois micros de 2023-24 : Molokoi SMA14636 (station E, dossier « SM4 amont », 10 fenêtres), Molokoi SMA14163 (station F, « SM4 crique », 11) et Trésor SMA13496 (station B, n° 196 et nom du dossier, 9). Cinq de ces fenêtres viennent de deux orages selon Perch. Les trois autres micros de 2023-24 n'en fournissent que 5 (Kaw SMA13599 et SMA14079, Trésor SMA13417), RNRT 2MA08067 (`Secteur_Crique_Roche`) en fournit 5, et CDR 8, du 23 au 26/12/2025. Mais les micros de 2023-24 font 63 % du préfixe (10 396 sur 16 600, `pluie_sites.csv`), et le logit moyen de Molokoi (2,70) est plus bas que ceux de Kaw (3,17) et de Trésor (3,22), ce qui cadre mal avec un plancher de crique élevé. La l. 59 dit que les mâles chantent au bord des cours d'eau, pas où sont posés les micros. L'effet des criques se mesurera par le plancher de chaque micro (q10 de `Rain`) et par le code « crique ».

**Orages selon Perch, à confirmer à l'écoute.** Les 7 fenêtres du haut où `Thunder` ou `Thunderstorm` figurent parmi les trois classes suivantes viennent de 4 enregistrements et de trois orages probables : Kaw le 24/06/2024, Molokoi le 10/11/2024 (4 fenêtres) et Trésor le 24/11/2024 à 8 h, sur ses deux micros. Personne ne les a écoutés. De plus, `Thunderstorm` suit aussi `Motor_vehicle_(road)` (0,643), `Vehicle` (0,641), `Boat_and_Water_vehicle` (0,630) et `Aircraft` (0,544).

**Saisons cohérentes, mais pas concluantes.** Sur les stations de 2023-24, le logit moyen vaut 5,17 en mai et 4,61 en juin, contre 1,95 en septembre et 1,80 en octobre (`pluie_mois.csv`), ce qui suit les saisons de Météo-France (`detecteur.yaml`). Une crique en crue donnerait le même dessin.

Les combinaisons évoquées ne conviennent pas comme premier choix :

- **`Rain − Water`** : les rangs sont presque identiques (0,947) ; la différence n'est qu'un petit résidu, sans raison d'être plus « pluie » que bruit.
- **`max(Rain, Thunderstorm)`** : les logits ne sont pas calibrés et n'ont pas la même échelle (médianes 2,53 et 0,74) ; le maximum brut vaut `Rain` presque partout, il faudrait le maximum des rangs. Le tonnerre seul n'est pas une pluie locale.
- **`Rain − Stream`** (0,864) : contraste plausible, mais sous une averse `Stream` monte aussi, dans une proportion inconnue. C'est un candidat à comparer.

Scores proposés, tous calculés sur le préfixe :

- **Plancher par micro** : b(m, p) = q10 de `Rain` sur les fenêtres du micro m dans la période p (le mois en 2023-24, le relevé en 2025-26) ; anomalie a = `Rain` − b. On prend le q10 et pas la médiane parce que, dans un mois pluvieux (logit moyen de 5,17 en mai 2024) ou une semaine de relevé pluvieuse (moyennes de 5,08 à RNRT et 4,77 à CDR, `pluie_sites.csv`), la médiane contient de la pluie et l'anomalie la retrancherait. Ce plancher n'est pas la ligne de base sèche de Xavier et al. 2026, qui prennent 100 échantillons secs par heure de la journée et un seuil au centile 0,97–0,98 de cette distribution (note, Q1). C'est un plancher grossier, sans tranche horaire, faute d'effectif : ≈ 33 enregistrements par micro et par relevé de 2026 dans le préfixe (7 jours × 30 créneaux × 0,155). Il suppose moins de 90 % de fenêtres pluvieuses dans la période (non vérifié).
- **`S_pluie`** : moyenne de a sur les 24 fenêtres de l'enregistrement. Une averse dure ; une rafale ou une goutte, non.
- **Orage** : maximum de `Thunderstorm` sur les fenêtres de l'enregistrement.
- **Gouttes** : maximum de `Drip`. Avec `Raindrop`, il forme un axe distinct (corrélation de 0,832 entre eux, mais de 0,57 et 0,50 seulement avec `Rain`).
- **Chœurs** : `S_blanci`, maximum par enregistrement du score d'A. blanci de Blanciperch V0 (tête sur Perch 2.0, registre des modèles), à calculer sur les embeddings du préfixe.
- **Contrôle avant le tirage** : part des enregistrements du 1 % de plus haut `Rain` brut (moyenne sur l'enregistrement) qui tomberaient en P0–P1 avec `S_pluie`. Au-delà de 10 % (seuil de jugement), revoir le plancher.

**Le choix du score ne touche pas au biais, mais à la variance.** Avec des probabilités d'inclusion exactes et toutes non nulles, l'estimateur de Horvitz–Thompson d'un total est sans biais quel que soit le score (Horvitz & Thompson 1952 ; Cochran 1977, ch. 5 et 12). La prévalence par enregistrement, le rappel, la précision et l'AP sont en revanche des ratios ou des fonctions non linéaires de totaux. Leurs estimateurs ne sont qu'approximativement sans biais, avec un biais d'ordre 1/n qui ne se néglige pas à une vingtaine de positifs effectifs. Comme le score décide de la variance, donc de l'utilité des chiffres, on le juge par une simulation sur le préfixe avant le tirage (voir le plan). Après la première file, on comparera l'AP repondérée par enregistrement de `Rain` brut, de `S_pluie`, de `Rain − Stream` et du maximum des rangs de `Rain` et `Thunderstorm`. La deuxième file prendra le meilleur.

La faible corrélation de rang de `Rain` avec `Insect` (0,285), `Cricket` (0,010) et `Frog` (0,020) ne dit rien de la confusion avec les chœurs. Elle décrit la masse des fenêtres, pas la queue où naissent les fausses alarmes, et `Frog` ne se déclenche presque jamais (q99 = 1,92, `classes.csv`). La confusion se mesure sur la strate C.

### Plan de tirage et taille de la première file

**Population.** Ce sont les enregistrements que garde `Rain` (son `qc.exclude` : `silent`, `duration_off`, `off_campaign`), lus dans la base de Blanci. Deux cadres disjoints la couvrent :

- **Cadre des logits** : les enregistrements à la fois dans `ordre.csv` et dans le stock Perch de Blanci (107 295 dans l'ordre, `echantillon.json`).
- **Cadre E** : son complément, c'est-à-dire les enregistrements gardés par `Rain` mais absents du cadre des logits. Ce sont surtout ceux que Blanci écarte pour un son étouffé (`muffled` sur les deux pistes depuis le n° 203 ; 502 `confirmed_muffled` posés le 05/11, n° 209 et 212 ; à recompter) et ceux entrés au stock après l'ordre (`logits_perch_v2.py`).

Définir E comme un complément, et non par le drapeau, évite les trous et les doublons entre cadres.

**Deux phases** (double échantillonnage pour la stratification : Cochran 1977, ch. 12 ; Särndal, Swensson & Wretman 1992, ch. 9) :

- **Phase 1** : le préfixe de l'ordre aléatoire figé à la date du tirage. Pour tout enregistrement du cadre, π₁ = L/N, où L est le rang atteint dans l'ordre et N le nombre de lignes d'`ordre.csv`. Aujourd'hui L vaut n₁ = 16 600, puisqu'aucun enregistrement n'a été sauté. Mais `tirer_files.py` prend le nombre d'enregistrements faits, qui s'écarte de L dès qu'un enregistrement de l'ordre sort du stock (le script de logits le saute alors).
- **Phase 2** : des strates définies sur les scores du préfixe. Dans chaque strate h, on tire au hasard sans remise n_h couples (micro, jour local) parmi les M_h couples de la strate, puis un enregistrement de la strate dans chaque couple tiré.
- **Probabilité d'inclusion exacte**, écrite dans `tirage.csv` : π = (L/N) × (n_h/M_h) × (1/R), où R est le nombre d'enregistrements de la strate dans le couple tiré. C'est la formule du jeu de test v1 (n° 196), multipliée par la probabilité de la phase 1. Pour E : π = (n_E/M_E) × (1/R).
- **Pourquoi des couples (micro, jour) et pas (site, jour) : les sites n'ont pas la même taille.** En 2023-24, trois sites de deux stations ont été suivis un an (DECISIONS l. 48, n° 196). En 2025-26, les sites ont des dizaines de points (RNRT 40, CDR 28, Mataroni 71, n° 196), mais le plus souvent un seul relevé d'environ une semaine (l. 49 ; Gabaret et Pai à vérifier). Dans le préfixe, CDR compte 724 enregistrements sur 7 jours et Kaw 3 512 sur un an (`pluie_sites.csv`). Avec des couples (site, jour), les sept sites de 2025-26, qui font 37,4 % du préfixe (6 204 sur 16 600), ne pèseraient que ≈ 5 à 8 % des couples, avec des poids 10 à 35 fois plus lourds (ordre de grandeur, à simuler). Avec des couples (micro, jour), le nombre d'enregistrements par couple est du même ordre partout : 30 créneaux par jour, ≈ 4,6 dans le préfixe. L'argument « un orage couvre tout un site » vaut pour les intervalles et les plis, pas pour le tirage.

| Strate | Définition (dans le préfixe, dans cet ordre) | Taille | n | Ce qu'elle apporte |
|---|---|---|---|---|
| F, piste défaillante | Kaw SMA14079 du 23/05 au 23/07/2024 : piste 0 sourde, 30 dB sous la piste 1, et encodée (n° 215) | ≈ 290 (1 871 × 0,155) | 4 | contrôle ; ces enregistrements tomberaient en P0 même sous la pluie ; écoutés sur la piste encodée, l'autre piste notée par le code « autre piste : eau 0/1 » |
| O, orage | au moins une fenêtre où `Thunderstorm` > 6,61 (son q99,9 sur les fenêtres) | à compter | 12 | pluie forte ; tonnerre sans pluie (faux ami des tirs aussi) ; moteurs et avions |
| G, gouttes | maximum de `Drip` > 3,88 (son q99) et `S_pluie` sous la médiane du préfixe hors F et O | à compter : jusqu'à 21 % des enregistrements si les fenêtres étaient indépendantes (1 − 0,99²⁴) | 8 | égouttement, gouttes sur le micro, faux amis impulsifs |
| C, chœurs | `S_blanci` ≥ son q95 dans le préfixe hors F, O et G | ≈ 5 % | 12 | fausses alarmes à chœur donné : le chant d'A. blanci (4,48–5,41 kHz) tombe dans la bande haute de hardRain |
| P3 | `S_pluie` ≥ son q99 dans le préfixe hors F, O, G et C | ≈ 1 % | 12 | averses |
| P2 | `S_pluie` entre q90 et q99 | ≈ 9 % | 22 | pluie modérée, crues, vent |
| P1 | `S_pluie` entre q50 et q90 | ≈ 40 % | 44 | pluie faible que le score voit mal ; poids lourd dans le rappel |
| P0 | `S_pluie` sous la médiane | ≈ 50 % | 30 | vrais négatifs ; pluie que le score ne voit pas |
| E, hors du cadre des logits | le complément décrit plus haut, tiré par couples (micro, jour) | à recompter : M_E en couples (micro, jour), avec n_E ≤ M_E | 6 | hypothèse principale du micro mouillé : le bloc de CDR du 23 au 28/12/2025 |

Pourquoi le bloc de CDR plutôt qu'un micro défaillant : le n° 194 jugeait ce bloc « inutilisable dans tous les cas », mais le n° 217 précise que sa cause matérielle « n'est pas établie ». Or il coïncide avec une pluie très forte selon Perch. Décembre 2025, presque tout à CDR, a le deuxième logit moyen mensuel du préfixe (4,72, après mai 2024 à 5,17, `pluie_mois.csv`), et 8 des 50 fenêtres de plus haut `Rain` sont à CDR entre le 23 et le 26/12/2025. Les files `etouffe_bordures` et `etouffe_milieu` (n° 218) complètent cette strate. Limite : E n'a ni logits ni embeddings Perch, et `Rain` brut comme `S_pluie` ne s'y calculent pas. Têtes, lignes de base et hardRain se comparent donc sur la population commune, et E se rapporte à part.

L'allocation est un jugement : les strates rares sont surreprésentées pour avoir des positifs forts et des faux amis, et P0–P1 (≈ 90 % du préfixe) gardent 74 enregistrements. **Avant le tirage, une simulation sur le préfixe est obligatoire.** Elle donne la composition attendue par site et par strate, la distribution des poids, la taille effective de Kish et les erreurs types de la prévalence et du rappel sous plusieurs scénarios de prévalence. Son résultat s'écrit dans le LISEZMOI. Si M_h < n_h, on prend tous les couples de la strate.

**Deux usages, deux tailles** (DECISIONS §5.1, point 2) : pour apprendre, ce sont les positifs bruts qui comptent ; pour juger, c'est la taille effective. Illustration, avec des prévalences supposées (non sourcées) de 0,05, 0,2, 0,6 et 0,9 pour P0 à P3, et des parts de 50, 40, 9 et 1 % :

- **Positifs bruts** : ≈ 34 dans les strates P, plus ceux de O, G et C, contre ≈ 25 pour un tirage simple de 150. Celui-ci manquerait surtout de pluie forte (102 fichiers de 15 s sur 6 960, soit 1,5 %, dans l'échantillon aléatoire brésilien de hardRain) et de faux amis.
- **Rappel repondéré** : P0 et P1 portent ≈ 63 % de la masse des positifs du cadre ((0,025 + 0,08) / 0,168). La taille effective de Kish des positifs, (Σw)² / Σw² (Kish 1965), vaut ≈ 21. Elle valait ≈ 19 avec l'allocation précédente (30/35/30/20) et vaut ≈ 25 en tirage simple. Pour un rappel de 0,9, l'intervalle de Wilson est de [0,70 ; 0,97] avec n = 21, contre [0,72 ; 0,97] avec 25. Ces intervalles sont encore optimistes, puisque les positifs d'un même site et d'un même jour ne sont pas indépendants.
- **Prévalence** : erreur type ≈ 0,033 avec les strates P, contre 0,031 pour un tirage simple de 150.
- **Conclusion** : la stratification ne rend pas le rappel plus précis, elle sert l'apprentissage. Le rappel repondéré de la file 1 est indicatif. On le rapporte avec sa taille effective, à côté du rappel strate par strate (DECISIONS §6), et le rappel par intensité est indicatif. Un rappel qui compte demande un tirage de confirmation (file 2) dont l'allocation est optimisée pour le rappel à partir des p_h mesurées sur la file 1 (Neyman 1934 ; Cochran 1977, ch. 5), ce qui renforce P0 et P1.

**Pourquoi 150 enregistrements entiers.** 150 × 2 min font 5 h d'audio : 3 600 fenêtres de logits, 7 050 fenêtres du stock et 1 200 segments de 15 s, mais l'information se compte en 150 enregistrements et en couples tirés. Côté coût, compter ≈ 7 h 30 si un enregistrement prend 3 min. Ces 3 min sont la prévision du §5.5 pour A. blanci, pas une mesure, et la pluie demande des bornes à la seconde : à chronométrer sur les 20 premiers. Des enregistrements entiers plutôt que des extraits de 30 s, pour trois raisons : la pluie dure, l'enregistrement est l'unité de décision, et la part de temps pluvieux demande toutes les fenêtres.

**Déroulé.**

- **Tirage** : par un script versionné, à graine fixée, avant toute écoute. Les valeurs de L, N, M_h, n_h et la date vont dans le LISEZMOI. **Cette section contredit `scripts/tirs_pluie_kwata/tirer_files.py`**, écrit par une autre session : ses strates sont des quantiles d'un score par fenêtre (π = n/N × n_h/N_h par fenêtre), il ajoute des enregistrements entiers tirés au hasard simple (π = m/N), il n'a ni couples, ni strates à règles (F, O, G, C), ni strate E, il écrit `prob_tirage` dans `candidats.csv` et, par défaut, il lit la base de Blanci et écrit dans `annotations/files_ecoute/` de Blanci. Il faut l'étendre (strates d'enregistrements, couples, π₁ = L/N, `prob_tirage` dans `tirage.csv` seulement, colonne `channel` gardée, sortie dans `detecteurs/Rain/`) ou écrire un nouveau script (à trancher).
- **Deux vagues** : tirer les 150 d'un coup, puis répartir au hasard chaque strate entre les deux vagues (vague 1 : les ⌈n_h/2⌉ premiers d'un ordre aléatoire figé de la strate). Chaque vague est ainsi elle-même un tirage stratifié à π connu. Bilan après la vague 1 : temps d'écoute, positifs par strate, couples et sites positifs.
- **Pas de complément dans la file 1.** Un complément décidé au vu des positifs rendrait le plan adaptatif, et π ne serait plus exactement connu. Les manques passent dans le plan de la file 2.
- **File 2** : tirée hors des enregistrements de la file 1, avec des probabilités calculées conditionnellement à celle-ci. Les deux files ne se combinent pas dans un même estimateur sans probabilités jointes : la file 1 reste un échantillon autonome.
- **Estimation gratuite, peu probable.** Le jeu de test v1 (250 enregistrements entiers, probabilités exactes) ne couvre que les points tenus à l'écart (RNRT, 20 % des points des autres sites de 2026, trois stations de 2023), et en exclut les enregistrements marqués ou déjà labellisés (n° 196). `save_span` y enregistre `multiclass` faux par défaut, c'est-à-dire que seule A. blanci a été cherchée. Le drapeau `rain` ne peut pas servir d'indicateur, puisque tout « pluie » du commentaire le pose, « pas de pluie » compris. Ce jeu ne s'utiliserait que si `multiclass` était vrai pour les 250, et seulement comme prévalence de cette sous-population.

### Référence à battre : hardRain

**Méthode.** Pour chaque fichier de 15 s, hardRain calcule la densité spectrale de puissance (DSP) et un rapport signal sur bruit (moyenne de cette densité divisée par son écart-type), dans 0,6–1,2 kHz et dans 4,4–5,6 kHz. Il déclare la pluie si l'une de ces quatre valeurs dépasse son seuil. Les seuils sont le minimum ou le deuxième quartile des valeurs observées sur les seuls fichiers de pluie forte (Metcalf et al. 2020).

**Résultats publiés.** 99,67 % d'exactitude équilibrée au Brésil sur 1 000 fichiers triés et équilibrés. 92,98 % (sensibilité 86,27 %, spécificité 99,68 %) sur 6 960 fichiers tirés au hasard, dont 102 de pluie forte ; au seuil du deuxième quartile, la sensibilité tombe à 32,35 %. 55,73 % et 60,14 % en zone tempérée, avec une spécificité de 12,6 % à Manchester au seuil minimal. L'exactitude plafonne vers 200 fichiers d'apprentissage.

- **Mise en œuvre** : soit le paquet R des auteurs (`github.com/Cdevenish/hardRain`), soit une réimplémentation en Python. Dans ce second cas, la valider d'abord sur leurs données publiques (Mendeley Data, `mpjrkg34jw/8`), en retrouvant leurs chiffres brésiliens à un point près (tolérance de jugement).
- **Calibration sur nos données** : sur les segments de 15 s entièrement compris dans un intervalle, sites d'entraînement de chaque pli. Variante (a) : `forte` seulement, ce que vise hardRain. Variante (b) : `forte`, `moderee` et `faible`, ce que nous visons. Seuil au deuxième quartile, ou à un quantile pondéré par 1/π, mais jamais au minimum : en (b), le minimum prendrait la valeur du segment `faible` le plus faible, et c'est ce seuil minimal qui fait chuter la spécificité à Manchester, où la pluie est moins intense (note, Q2). La moyenne de la DSP dépend du gain (6 ou 18 dB selon les points, n° 215), alors que le rapport moyenne sur écart-type n'en dépend pas : calibrer la DSP par gain, ou s'en tenir au rapport. Avant toute calibration, compter les segments `forte` de chaque pli et les enregistrements qui les portent. Les ≈ 200 fichiers de hardRain ne se comparent pas à nos 1 200 segments, presque tous secs.
- **Comparaison** (plis par site, repondérée, population commune hors E) : AP, en donnant à hardRain un score continu de notre construction, le maximum des quatre rapports valeur sur seuil ; sensibilité de la tête à la spécificité de hardRain ; fausses alarmes par heure d'enregistrement sec ; rappel par intensité, indicatif. On ajoute deux lignes de base zéro-shot, `Rain` brut et `S_pluie`.
- **Ce que « battre » veut dire** : la tête opposée à hardRain est fixée d'avance. C'est la logistique sur Perch 2.0 (`pipeline.score_heads` par défaut), pas la meilleure des 26. Elle bat hardRain si son AP est supérieure, avec un intervalle apparié (bootstrap stratifié) qui exclut zéro. La file 1 donne une comparaison de développement ; le verdict se rend sur le jeu de confirmation gelé. Un rappel en `forte` au moins égal à celui de hardRain, là où hardRain est sur son terrain, reste indicatif tant que les segments `forte` sont peu nombreux.
- **Chœurs dans la bande haute** : le rapport signal sur bruit est censé séparer la pluie continue de la biophonie intermittente, mais il n'a jamais été testé sur un chœur dense (note `pluie_ecoacoustique.md`). Les fausses alarmes de hardRain et de la tête se mesurent sur la strate C. Les labels de Blanci n'y suffiraient pas : ils ne disent rien de la pluie (`multiclass` faux), le lot 1 n'a pas de `prob_tirage` (`plan.py`), et on attend ≈ 1 enregistrement commun avec la file (150 × 674 / 107 295). Un détecteur de pluie qui se déclencherait sur les chœurs gonflerait le lien pluie–chœur qu'on cherche à mesurer : son erreur serait corrélée au signal étudié.

### Évaluation des têtes

- **Le clic 2 ne fait pas cette évaluation.** Son benchmark groupe les plis par micro (README, `dataset.benchmark_folds`), tire son bootstrap par micro, ne lit aucune probabilité de tirage, et son `benchmark.n_boot: 10000` sert la correction de Holm sur les 26 têtes. Sur un échantillon enrichi, ses AP ne sont pas repondérées. Ses plis par micro mettent aussi dans l'apprentissage l'autre micro du même orage (Trésor, 24/11/2024). Toute sortie du clic 2 est donc marquée « développement, non repondéré » et n'est jamais citée comme une performance.
- **Un script d'évaluation à part** (à écrire) : poids 1/π et plis par site, soit dix plis avec un site tenu à l'écart chacun. Avec une quarantaine de positifs concentrés sur quelques sites, beaucoup de sites tenus à l'écart n'auront aucun positif, et l'AP de ces plis sera indéfinie. On met donc bout à bout les scores hors pli pour calculer l'AP, et on nomme les sites sans positif. La partition v1 d'A. blanci (`config/plan/partition_v1.csv`, RNRT tenu à l'écart) est possible, mais RNRT n'a qu'une semaine d'enregistrement, donc peu d'épisodes.
- **Sélection et jugement séparés.** La file 1 sert à entraîner les 26 têtes (`pipeline.heads: [toutes]`) et à les comparer en développement. L'AP de la meilleure, choisie sur ces plis, serait optimiste (malédiction du gagnant) : Holm corrige les comparaisons multiples, pas le biais de sélection. Seule la tête fixée d'avance (la logistique) est évaluée sans sélection sur les plis par site. Toute autre tête retenue ne se juge que sur un jeu de confirmation gelé, jamais entraîné (une part de la file 2 tirée avant toute tête), ou par validation croisée imbriquée.
- **Écarts à DECISIONS §5.1.** Point 2 (évaluation sur des points tenus à l'écart, jamais entraînés) : ici, les plis par site jouent ce rôle pour la file 1, et le jeu gelé pour le verdict. Point 3 (aucun détecteur dans le tirage du premier lot) : on stratifie sur les logits de Perch et sur le score de Blanciperch. L'écart se défend parce que les π sont connus et tous non nuls (le point 3 visait un jeu conditionné par un détecteur, sans probabilités), mais c'est un écart, et il est écrit ici.
- **Intervalles** : bootstrap stratifié, qui rééchantillonne les couples (micro, jour) dans chaque strate. Analyse de sensibilité par blocs (site × relevé, ou site × semaine en 2023-24) ; on rapporte l'intervalle le plus large. On mesure d'abord la corrélation entre micros d'un même site le même jour et entre jours consécutifs d'un même site. La variance d'un plan à deux phases a aussi un terme de phase 1, petit à n₁ = 16 600 mais à nommer. Écart au projet, signalé : le bootstrap y tire des points (n° 139), et le clic 2 des micros.
- **Métriques**, dans la ligne de DECISIONS §6, qui rejette pour les modèles l'exactitude, l'AUROC, le F1 au seuil 0,5 et le kappa : AP repondérée par fenêtre (grille des logits) et par enregistrement ; rappel strate par strate ; rappel repondéré avec sa taille effective ; rappel par intensité, indicatif ; fausses alarmes par heure d'enregistrement sec ; erreur sur la part de temps pluvieux par enregistrement (part fractionnaire annotée contre part détectée), agrégée avec les poids. Les douteux (`pluie_uncertain`) et les bords, qui sont les cas difficiles, ne sont pas simplement retirés : AP et rappel sont donnés deux fois, douteux comptés positifs puis négatifs, comme bornes. Les attributs `rumeur` et `mouille` sont comptés à part.
- **Seuil** : un seuil global, choisi sur les scores hors pli des sites d'entraînement, ou une règle non supervisée fixée d'avance pour chaque micro (par exemple un quantile des scores non étiquetés du micro), validée hors pli. Pas de seuil appris par micro : il y a 164 points (n° 215) pour 150 enregistrements, et les micros du site tenu à l'écart n'ont aucun label. Le seuil par site d'A. blanci demande 5 à 10 positifs vérifiés sur place (§5.9). Un seuil par gain ou par code crique n'est envisageable que si l'effectif le permet.
- **Accord entre annotateurs, et go.** `kit blanci agreement` ne compare que « cible ou reste », fenêtre par fenêtre sur la grille w3 (n° 220) : il ne compare ni les qualités ni les bornes. L'accord sur l'intensité et sur l'origine (`egout`, `indecis`) demande du code : tableau croisé des qualités et kappa pondéré (Cohen 1968) sur les fenêtres positives communes ; le kappa n'est rejeté par le §6 que pour les modèles. Échantillon proposé : tous les enregistrements positifs ou douteux de la vague 1 (≈ 20 attendus sous les prévalences supposées), plus 10 négatifs tirés au hasard dans les strates. La comparaison avec le §5.7 est inexacte si on la résume à « 20 % » : le §5.7 vérifie 100 % des positifs et des incertains, 20 % des négatifs, avec un recouvrement de 30 éléments entre deux experts. Seconde personne : à désigner. Une réécoute par Léonard une semaine plus tard ne mesurerait qu'un accord intra-annotateur, avec le site et la date visibles qui aident à se souvenir des orages. L'accord sur l'intensité reste indicatif. Aucun chiffre de performance n'est donné avant que l'accord sur la présence ait été mesuré (règle du go, seuil à fixer).

### Métriques pour la phénologie des grenouilles

- **Part du temps pluvieux** par site et par jour local (UTC−3) : q(s, j) est la moyenne, sur les créneaux de 30 min du jour, de la part des fenêtres déclarées pluvieuses dans les enregistrements du créneau, tous micros du site confondus. La pondération par créneau est nécessaire parce que la couverture varie selon l'heure (dans le préfixe, 755 et 770 enregistrements à 5 h et à 19 h, contre 1 128 à 1 211 de 6 h à 18 h, `pluie_heures.csv`) et que le logit moyen varie lui aussi, de 1,98 à 3,64 selon l'heure. Les programmes vont de 5 h à 19 h 30 en 2023-24 comme en 2025-26 (DECISIONS l. 48–49 ; à vérifier pour Gabaret et Pai). q estime donc la part du temps de jour (5 h–19 h 32) où l'eau qui tombe s'entend. Variantes : pluie seule (sans `egout`), pluie forte seule, part des créneaux pluvieux.
- **Correction des erreurs du détecteur** : p = (q − f) / (r − f) (Rogan & Gladen 1978), où r est le rappel et f le taux de fausses alarmes par fenêtre. r et f se mesurent hors pli (sinon une tête finale entraînée sur ces 150 enregistrements les surestimerait), sur toutes les fenêtres, avec des labels fractionnaires aux bords et les douteux en analyse de sensibilité, globalement ou par intensité, avec un bootstrap commun. La formule suppose r et f constants et sans lien avec l'issue. Or f monte peut-être après la pluie si les criques gonflent (hypothèse), et r dépend de l'intensité : l'erreur serait différentielle et corrélée aux covariables décalées. f est donc à estimer selon le code crique et le temps écoulé depuis la dernière pluie si l'effectif le permet ; sinon, c'est une limite écrite. Quand r − f est petit, la correction devient instable : p est borné à [0, 1], et le nombre de valeurs tronquées est rapporté. r et f par site ne sont pas estimables (≈ 15 enregistrements par site en moyenne, bien moins pour certains sites de 2025-26).
- **Erreur journalière** : il faudrait des journées écoutées en entier (30 enregistrements par micro et par jour), alors que la file n'écoute que 2 min par couple. Elle ne fait pas partie de la file 1 ; une strate de journées entières, tirée avec π connu, est possible plus tard.
- **Covariables décalées** : part pluvieuse de la veille et cumul de J−3 à J−1, les meilleurs prédicteurs à Kaw pour les espèces à reproduction explosive (Ulloa et al. 2019) ; pour A. blanci, c'est à tester. S'y ajoute le nombre de jours depuis le dernier jour pluvieux, puisqu'A. blanci chante aussi les jours humides de saison sèche. En 2025-26, les 1 à 3 premiers jours de chaque relevé d'environ une semaine n'ont pas de décalage complet. Ces jours sont signalés et jamais imputés sans le dire. La nuit manque aussi.
- **Covariable de détection** : l'intensité de la pluie dans l'enregistrement, sur la piste encodée, pour modéliser la probabilité de détection d'A. blanci (masquage). C'est préférable à l'exclusion des fenêtres pluvieuses, qui effacerait le début des chœurs (état de l'art §5).
- **Validation externe** : les capteurs d'humidité associés aux enregistreurs de 2023 (DECISIONS l. 48) ; la pluie journalière de Météo-France aux stations les plus proches (à obtenir, distance à préciser) ; la cohérence avec les saisons.

### Limites

- **Pas de nuit.** Aucun enregistrement ne commence avant 5 h ni après 19 h 30 (DECISIONS l. 48–49, `pluie_heures.csv`) : ≈ 9 h 30 sans donnée chaque nuit. q mesure la pluie de jour, pas celle de la journée, et on ne peut pas reconstituer la pluie des 24 h d'Ulloa et al. 2019. Le biais dépend du cycle journalier de la pluie en Guyane, non sourcé. L'égouttement ou un micro mouillé à 5 h pourraient signaler une pluie de nuit (hypothèse, à mesurer).
- **Eau audible ≠ pluviométrie.** Le micro entend l'eau qui traverse le couvert et en tombe, et la pluie faible se perd dans le fond (Metcalf et al. 2020), surtout près d'une crique.
- **Criques.** Leur bruit permanent et leur crue après la pluie (non sourcée) se confondent dans le temps avec la pluie. Le plancher par micro n'en retire qu'une partie ; le code « crique » permettra d'en mesurer l'effet.
- **Cadres.** Le cadre des logits ne contient pas les enregistrements étouffés (d'où la strate E, sans logits) ni les enregistrements entrés au stock après le tirage de l'ordre.
- **Pistes.** Logits et embeddings ne portent que sur une piste (`stock_channels`), et les gains diffèrent selon les points (n° 215). Kaw SMA14079 est sourd du 23/05 au 23/07/2024 sur la piste encodée (strate F) : la pluie de cette période y est sous-estimée tant que la piste à encoder n'est pas décidée (n° 215).
- **2025-26.** Le plus souvent, une seule semaine par site : site et date sont confondus (DECISIONS l. 49), et les comparaisons entre sites de 2025-26 mélangent météo et lieu.
- **Horloges.** L'échantillon contient 6 enregistrements datés de décembre 2018 (`pluie_mois.csv`) : contrôler `clock_off` avant tout calcul par jour.
- **Un seul annotateur, pas de pluviomètre, écoute non aveugle au site et à la date.** L'intensité et l'origine sont jugées à l'oreille, d'où la mesure d'accord.
- **Transfert de hardRain.** Il a été calibré au Brésil sur des enregistreurs Frontier Labs BAR à 44,1 kHz et s'applique ici à des Song Meter. Aucun détecteur de pluie n'a été évalué sur des enregistrements contenant des chœurs d'anoures, ni sur un Song Meter Mini 2 (état de l'art §2).
- **Jeux externes** (AudioSet, ESC-50, hardRain) : ce sont des extraits hors domaine, au mieux des positifs d'appoint, jamais pour l'évaluation.

## Kwata

Cible : *Ateles paniscus*, le kwata (code `kwata`, dossier `detecteurs/Kwata/`). Cette section reprend les réglages de départ de `detecteurs/Kwata/README.md`, `cibles.yaml` et `detecteur.yaml` sans les modifier. Quand elle les complète ou s'en écarte, elle le dit. Les écarts sont au nombre de trois : la lecture des temps de réponse et la définition de `kwata_chorus`, une base de sondage sans les enregistrements étouffés, et des folds groupés par site × relevé plutôt que par micro. Ces trois fichiers posent la même base : **aucune mesure acoustique d'*A. paniscus* n'a été publiée**. Tout ce qui suit sur le cri vient donc d'*A. geoffroyi*, l'espèce proxy (`documentation/biblio/etat-de-l-art-coups-de-feu-pluie-kwata.md`, section 3 ; note `documentation/biblio/notes/coups-de-feu-pluie-kwata/kwata_ateles.md`), avec une confiance faible. Le logit `Ateles paniscus` de Perch 2.0 est calculé hors de la chaîne par `scripts/encodage/logits_perch_v2.py`. Cela ne contredit pas le README, qui note que la chaîne ne garde que les embeddings. D'après la docstring de ce script, chaque classe a 4 prototypes, comparés aux 64 jetons spatiaux de la fenêtre (grille 16 × 4). Pour chaque prototype, on garde le maximum sur les jetons, puis on fait une combinaison linéaire des 4 maxima, plus un biais. Un son bref peut donc faire monter le logit, même au bord de la fenêtre. Ce logit n'est pas une probabilité calibrée : son quantile dit seulement où se range une fenêtre dans le corpus. Les effectifs cités viennent de l'instantané de 16 600 enregistrements (`documentation/tirs-pluie-kwata/logits-partiels/`) et seront recalculés au moment du tirage.

### Conditions avant le tirage

Le plan K ne se tire qu'après ces étapes, dans l'ordre.

1. Références : Léonard donne son accord pour télécharger les 3 observations sonores iNaturalist d'*A. paniscus* faites en Guyane et les 2 enregistrements Macaulay de Voltzberg (ML79067, ML79069), en vérifiant la licence de chacun.
2. Contrôle du logit sur ces 5 enregistrements. Perch 2.0 a été entraîné sur xeno-canto (896 255 enregistrements), iNaturalist (571 698), le Tierstimmenarchiv (33 859) et FSD50K, mais pas sur la Macaulay Library (note `modeles_fondation.md`). Un logit haut sur un enregistrement iNaturalist est donc optimiste. Les 2 enregistrements Macaulay sont le seul contrôle non contaminé, mais avec n = 2 ce contrôle reste anecdotique. Seuil de jugement, non sourcé : si aucune fenêtre de ces enregistrements ne dépasse le q99 du corpus (1,70), on ne tire pas sur ce logit (voir « Budget », branche d'arrêt).
3. Contrôle local gratuit : `annotations/extraits_annotes.csv` contient deux enregistrements entiers de Kaw commentés « singes !! » (SMA15429, 10/11/2024 à 6 h 00, `b77641183e77c67a`) et « singe » (SMA14079, 16/11/2023 à 6 h 30, `eaa4532be5b15075`). Il faut les écouter pour identifier le primate (des hurleurs à l'aube ? non sourcé), puis lire leurs logits *Ateles* et *Alouatta*, à calculer s'ils ne sont pas encore dans le préfixe.
4. Former l'oreille : écouter d'abord *A. paniscus*, puis *A. geoffroyi* en complément, jusqu'à reconnaître le hennissement, et noter les références écoutées. Une oreille formée sur le seul proxy favoriserait G1 dans la comparaison.
5. Code à écrire dans `scripts/tirs_pluie_kwata/tirer_files.py` :
    - réunir en un seul extrait les fenêtres tirées d'un même enregistrement, toutes strates et tous plans confondus ;
    - écrire les deux plans dans une seule file mélangée, sans doublon, avec une colonne `plans` et la π de l'union dans `tirage.csv` ;
    - retirer `prob_tirage` de `candidats.csv` (l. 195). Le poste ne s'en sert pas : seul `kit/annotation/plan.py` l'écrit, et seul `kit/exploration/inventaire.py` le lit ;
    - ajouter la colonne `point` à `tirage.csv`.
6. Mesures préalables sur les logits (à mesurer, `explorer_logits.py`) :
    - le q99 et la part au-dessus du q99,9, micro par micro ;
    - la part des fenêtres au-dessus du q99,9 d'*A. paniscus* qui dépassent aussi celui d'*A. geoffroyi* ;
    - la part des fenêtres de K1 à K3 dont `Rain` dépasse son q90 (6,38), à comparer aux 10 % attendus ;
    - pour chaque faux ami supposé, le nombre de fenêtres de K1 et K2 au-dessus de son propre q99.
7. Vérifier que le calcul des logits tourne encore (`rapports/logits_perch_v2.log`).

### Répertoire d'*Ateles* : ce qui est décrit, et où

| Type de cri | Ce qu'en disent les sources | Mesures | Source | Rôle dans la première file |
|---|---|---|---|---|
| Hennissement (*whinny*) | Cri de contact, défini par au moins trois modulations de fréquence, montées ou descentes (Ramos-Fernández 2008, non lu, repris par Ordóñez-Gómez et al.). Les échanges se font surtout à moins de 40 m. Le cri est plus grave chez un individu isolé de son sous-groupe. Il sert aussi parfois à longue distance (Oliveira & Ades 2004). | 0,3 à 5,3 kHz ; 0,4 à 3,5 s ; écart moyen entre les cris d'un échange 1,87 s (écart-type 1,43). Le délai de réponse « 0,44 à 3,30 s », cité de seconde main (Ordóñez-Gómez et al. 2018, non lu), vaut exactement 1,87 ± 1,43 : c'est probablement la moyenne ± un écart-type, et non l'étendue observée (inférence). n = 566 cris de 35 adultes d'*A. geoffroyi* (Mexique), enregistrés à moins de 20 m, analysés à 16 kHz avec une transformée de 256 points (16 ms). | Ordóñez-Gómez et al. 2019 | Seul type compté `kwata`. C'est le type le plus fréquent attendu : plus de 80 % des cris captés par les enregistreurs d'Osa, « environ 1 s » (Rizos et al. 2021 ; Lawson et al. 2023). |
| Cri fort, cri long (*caws, whoops, roars*) | Au moins deux formes, l'une plus tonale, l'autre plus rauque. De longues syllabes groupées en phrases, en séquences de plusieurs minutes, probablement pour communiquer à longue distance. | aucune | Oliveira & Ades 2004, d'après Eisenberg 1976 (monographie non lue, PDF refusé) | `kwata_uncertain`, type en commentaire. C'est le meilleur candidat pour la portée, mais aucune référence ne permet de le reconnaître, et sa forme rauque peut se confondre avec le rugissement du hurleur. |
| Aboiement, cri d'alarme (*bark*) | Type nommé dans la note, sans aucun paramètre. ML109954 (Cristalino, 2002) est étiqueté *A. belzebuth* et « alarme ». Il vient pourtant d'une localité où la note suppose une autre espèce (*A. chamek* ou *A. marginatus*, Q4) : ce n'est pas une référence. Un article de Chapman, Chapman & Lefebvre sur les cris d'alarme d'*Ateles*, vu seulement par son titre, ne figure dans aucune note du dépôt : non sourcé. | aucune | note `kwata_ateles.md`, Q1 et Q4 | `kwata_uncertain`, type en commentaire. Risque de confusion avec les chiens. |
| Autres (trille, *squeak*, cri aigu) | Nommés seulement | aucune | note `kwata_ateles.md`, lacunes de Q1 | `kwata_uncertain` |

Le nombre de types varie d'un article à l'autre au sein du même groupe : neuf chez Rizos et al. 2021, treize chez Lawson et al. 2023, pour *A. geoffroyi*. Un chapitre de synthèse rappelle que seul le hennissement a été étudié en détail ([Campbell, *Spider Monkeys*](https://www.cambridge.org/core/books/spider-monkeys/communication-in-spider-monkeys-the-function-and-mechanisms-underlying-the-use-of-the-whinny/31B40AAAE5A5A5DCA119211C1A5E6796) ; [Oliveira & Ades 2004](https://www.redalyc.org/pdf/327/32776231.pdf)).

Conséquences pour l'écoute :

- La bande de 300 à 5 300 Hz et les durées de `cibles.yaml` ne valent que pour le hennissement.
- On écoute en pleine bande, sans le filtre « Bande seule » du poste, avec une vue jusqu'à 10 kHz. Deux raisons :
    - les cris longs n'ont aucune mesure, et leur énergie est probablement sous 1,5 kHz : c'est la règle générale des cris de primates à longue distance (Mitani & Stuht 1998, cités par Oliveira & Ades 2004), sans mesure propre à *Ateles* ;
    - il faut voir le grave pour reconnaître les hurleurs (100 à 800 Hz, Pérez-Granados & Schuchmann 2021), et le filtre couperait tout ce qui est sous 300 Hz.
- Divergence à reporter, sans la corriger ici : `cibles.yaml` (commentaire de `ioi_range_s`) et le README présentent « réponses en 0,44–3,30 s » comme une étendue.

### Ce qui compte comme positif

- Unités :
    - on écoute l'extrait de la file, c'est-à-dire la fenêtre de 5 s tirée, plus 2,5 s avant et 2,5 s après, ou la réunion de ces extraits pour un même enregistrement une fois la fusion codée ;
    - on estime sur la fenêtre de 5 s tirée ;
    - l'unité écologique est l'enregistrement (2 min), puis le point × jour et le site × mois.
- `kwata` : un hennissement qu'un auditeur attribue sans hésiter à *Ateles*, avec un contour lisible qui remplit le critère (voir « Signes à l'écoute »), dans un cri de 0,4 à 3,5 s. Dans la première file, tout autre cri attribué à *Ateles* (cri long, aboiement, cri aigu) passe en `kwata_uncertain`, avec son type en commentaire. Cette restriction suit le README, qui ne règle que le hennissement. La question se rouvrira quand un jeu de cris longs d'*A. paniscus* aura été validé par un naturaliste qui connaît les primates de Guyane.
- Règle de la fenêtre (`kit/inputs/dataset.py`, `interval_labels` ; n° 183, 201) :
    - une fenêtre est positive si sa durée commune avec un intervalle atteint le plus petit de trois seuils : la moitié de l'intervalle, la moitié de la fenêtre, et le tampon du bord coupé (0,2 s au début, 0,3 s à la fin, valeurs non sourcées de `cibles.yaml`) ;
    - sous ce seuil, la fenêtre reçoit le label `edge` ;
    - pour la précision du logit, une fenêtre tirée `edge` est comptée comme `kwata_uncertain` : positive dans la borne haute, négative dans la borne basse. Le nombre de fenêtres `edge` est donné strate par strate.
- `kwata_chorus` : deux contours de hennissement qui se chevauchent dans le temps. C'est le seul critère vérifiable sur le spectrogramme. Un échange sans chevauchement reste `kwata`, avec « échange » en commentaire. Juger « une autre voix » à la hauteur ou au contour n'est pas reproductible : le cri d'un même individu varie avec le contexte (Teixidor & Byrne 1999, note Q1) et avec l'isolement, et la distance change le timbre. Tracer une boîte par cri, sans couvrir le silence entre deux cris, sinon les fenêtres de ce silence deviennent positives. Ceci précise `<code>_chorus` (« plusieurs individus », `cibles.yaml`) sans le contredire.
- `kwata_uncertain` :
    - doute sur l'espèce, contour illisible, ou cri d'*Ateles* autre qu'un hennissement ;
    - un hennissement reconnaissable mais coupé par le bord de l'extrait reste `kwata`, avec une boîte qui s'arrête au bord ;
    - il est écarté de l'apprentissage (`cibles.yaml`). Dans les estimations, il est compté une fois en positif et une fois en négatif, ce qui donne deux bornes.
- Taxon et espèce : à l'écoute, on reconnaît le genre *Ateles* (un taxon). *A. paniscus* est le seul *Ateles* parmi les primates de Guyane retenus par l'état de l'art (section 3, d'après de Thoisy et al. 2009). Un cri d'*Ateles* entendu dans le corpus ONF est donc attribué au kwata.

### Signes à l'écoute

- Critère du hennissement, lecture retenue de la définition citée de seconde main :
    - au moins trois modulations, montées ou descentes comptées une à une. Le motif `/\/` (monte, descend, monte : 3 modulations, 2 changements de sens) compte ; `/\` (2 modulations) ne compte pas ;
    - c'est une lecture littérale de « three or more frequency modulations (rises and falls) », à valider sur les enregistrements de référence ;
    - « tonal » et « chevrotant » ne sont pas sourcés : ils ne servent pas de critère.
- Vue de décision : le poste choisit la fenêtre de la transformée selon la vue (`fftSize`, `kit/annotation/viewer.py`). Sur un fichier à 48 kHz (n° 44), cela donne :
    - vue de base d'un extrait de 10 s, de 0 à 10 kHz : 2 048 échantillons, soit 43 ms ;
    - vue de 2 s au plus et d'au moins 3 kHz de haut : 1 024 échantillons, soit 21 ms ;
    - zoom en fréquence sous 3 kHz de haut : 85 à 171 ms, une fenêtre qui lisse la modulation.
- On compte donc les modulations sur une vue de 2 s au plus et d'au moins 3 kHz de haut (21 ms, proche des 16 ms d'Ordóñez-Gómez et al.). Un contour qu'on ne peut pas lire donne `kwata_uncertain`, jamais un `kwata` de qualité C.
- Pistes : le poste impose la piste lue par Perch (colonne `channel`). Si elle ne permet pas de trancher, écouter l'autre piste et noter laquelle a décidé. Les gains sont de 6 et 18 dB (n° 44), inversés sur 21 points (n° 215) ; la piste à 18 dB fait entendre les cris faibles, sauf si elle sature.
- Cri long : un extrait de 10 s n'en montre qu'un morceau. Le noter en `kwata_uncertain` avec « cri long » en commentaire, puis écouter l'enregistrement entier s'il est suspecté : c'est une écoute hors plan, faite après le gel (voir « Première écoute gelée »).
- Aveugle partiel :
    - la file est mélangée et ne montre pas le score ; `prob_tirage`, qui trahit la strate (0,116 en K1, 6,5 × 10⁻⁶ en K5), est à retirer de `candidats.csv` (condition 5) ;
    - le poste affiche en revanche le site, le micro et l'heure locale, et l'auditeur a lu ce protocole, qui situe les plus hautes fenêtres à Mataroni en janvier 2026, vers 8 h et de 16 à 18 h. Ces informations ne sont pas aveugles ;
    - le critère « sans hésiter » sera appliqué par quelqu'un qui découvre ce taxon : c'est là que le biais d'attente pèse le plus. D'où la deuxième écoute à l'aveugle (voir « Première écoute gelée »).

### Faux amis

| Faux ami | Pourquoi on s'y attend | Ce qui le distingue | Dans les logits (Spearman avec *A. paniscus*, `correlations.csv` ; 50 meilleures fenêtres, `kwata_meilleures.csv`) |
|---|---|---|---|
| Hurleurs (*Alouatta macconnelli* ; *A. seniculus*, classe de Perch) | Primate sympatrique aux cris longs et forts. À Viruá, sur le plateau des Guyanes, *A. macconnelli* crie surtout de nuit (do Nascimento et al. 2021). *A. caraya* crie surtout à l'aube (Pérez-Granados & Schuchmann 2021, extrait de recherche seulement), et le corpus commence à 5 h. Les rugissements portent à plus d'1 km, à plus de 4 km chez *A. caraya* (Covert 2019, cité par Pérez-Granados & Schuchmann, note `primates_methodes.md`). | Rugissement grave et continu, sans contour sinueux. Un détecteur d'*A. caraya* cherchait entre 100 et 800 Hz, avec des paramètres volontairement élargis : c'est une déduction, pas une mesure. La forme rauque du cri long d'*Ateles* n'a pas non plus de contour sinueux, et seule une référence permettra de les séparer. | 0,465 (*A. macconnelli*), 0,401 (*A. seniculus*). Une fenêtre du top 50 à 6 h 00 (Molokoi, 23/01/2024) a `Alouatta seniculus` à 4,5 et `A. macconnelli` à 3,2 ; `A. seniculus` vaut 2,8 dans deux autres (Mataroni, 11/01 et 12/01/2026). |
| Capucins (*Sapajus apella*, nommé par `cibles.yaml` ; *Cebus olivaceus*, classe de Perch) | Sympatriques | non sourcé | 0,359 et 0,294 ; 0,419 et 0,345 avec *A. geoffroyi* |
| Saïmiri (*Saimiri sciureus*) | `cibles.yaml` | non sourcé | 0,121 |
| Tamarin et sakis : *Saguinus midas*, *Pithecia pithecia*, et `Chiropotes satanas`, classe de substitution. Le saki de Guyane, *C. sagulatus*, n'est pas dans Perch 2.0 (état de l'art, section 3). | Primates de Guyane | non sourcé | Logits presque toujours négatifs (maxima 0,07, −0,41 et −0,81) |
| Chiens (chasse au chien : non sourcé dans le dépôt) | L'aboiement est aussi un type de cri d'*Ateles* | non sourcé | `Dog` vaut 3,7 et 3,6, au-dessus de son q99 (2,96), dans deux fenêtres du top 50 (Mataroni, GI03 le 11/01 à 16 h ; RB06 le 06/01 à 18 h 31). Spearman −0,082 avec *A. paniscus*, 0,306 avec *A. geoffroyi*. |
| Oiseaux à cris modulés ou bruyants | `cibles.yaml`. La bande du hennissement recouvre celle des oiseaux, des anoures et des insectes (note, Q1). Candidats de terrain, non sourcés et à faire valider : caracara à gorge rouge, piauhau hurleur, toucans, aras et amazones. | non sourcé : noter l'espèce si on la reconnaît | `Chirp_and_tweet` −0,207. `Screech` vaut 4,2, au-dessus de son q99,9 (3,09), dans une fenêtre du top 50 (Molokoi, 04/10/2024). |
| Autres candidats de terrain : sifflet du paresseux, cigales du soir, tinamous au crépuscule | Non sourcés, à faire valider par un naturaliste de Guyane | — | — |
| Voix humaines, sifflets | `cibles.yaml` ; des équipes sont sur le terrain pendant les relevés. Voix et kwata peuvent se trouver dans la même fenêtre (un kwata dérangé qui crie : non sourcé). | Non sourcé, à valider : le sifflet humain est un son pur et stéréotypé, la parole a des formants | `Human_voice` dépasse son q99 (4,09) dans 3 des 50 meilleures fenêtres, toutes de SYL08 à Mataroni le 07/01/2026 à 8 h 00 (5,4, 4,2 et 5,5). Une 4ᵉ est douteuse (4,1 arrondi ; SYL22, 12/01/2026 à 8 h 30). |
| Événement entendu sur plusieurs points | Le 07/01/2026 à 8 h 00 min 20 s, la même seconde ressort sur SYL08 (logit 4,13), SYL09 (3,30) et SYL11 (3,06 ; micro 2LA04525, avec `Fireworks` à 4,0 et `Hammer` à 3,9). Le 11/01/2026, même chose à 16 h 00 min 25-30 s et à 50 s sur GI02 et GI03. Un parasite propre à un micro ne l'explique pas : l'hypothèse « parasites de 2LA04525 » est écartée pour cette fenêtre. | Les hennissements s'échangent surtout à moins de 40 m (Ordóñez-Gómez et al. 2019). Une détection simultanée sur plusieurs points évoque plutôt une source qui porte loin : hurleur, cri long d'*Ateles*, cri humain ou tir (`Explosion` 4,3 à SYL22 le 12/01). Ce ne serait pas le cas si les points n'étaient qu'à quelques dizaines de mètres les uns des autres, distance absente du dépôt. | Trois tests : mesurer les distances entre SYL08, SYL09 et SYL11, et entre GI02 et GI03 ; lire les logits `Alouatta`, `Human_voice` et `Gunshot_and_gunfire` de ces fenêtres ; écouter ensemble les fenêtres simultanées, hors plan, après le gel. |
| Micros à défaut connu | 11 des 50 meilleures fenêtres viennent de micros signalés ailleurs. SMA14636 en donne 6 (Molokoi, 2024 ; piste 0 étouffée à CDR, n° 203 ; micro 1 plus sourd de 12 dB à CDR et à Patawa Ouest, n° 215). 2LA04171 en donne 3 (Mataroni ; piste 0 étouffée à CDR, n° 203), 2LA03021 une (Pai ; même défaut), 2LA04525 une (parasites à RNRT, n° 194). Les micros changent de site : 2LA05017 est à Mataroni le 11/01/2026 et à Gabaret le 14/02/2026. | Ces défauts ont été vus à d'autres dates et sur d'autres sites, souvent après ces fenêtres : leur état au moment de l'enregistrement est inconnu. | q99 par micro à mesurer (condition 6). Noter le micro de chaque faux positif. |

Limites de cette colonne de logits :

- Les corrélations de Spearman sont calculées sur 200 000 fenêtres, en grande majorité sans primate (`scripts/tirs_pluie_kwata/explorer_logits.py`). Elles mesurent surtout une réponse commune au fond sonore et ne prouvent aucune confusion.
- La colonne `autres_classes_hautes` garde les 3 logits bruts les plus hauts (`nlargest(3)`), alors que les classes n'ont pas la même échelle : médiane 3,42 pour `Animal`, 0,00 pour `Alouatta macconnelli` (`classes.csv`). Les comptes ci-dessus sont donc des bornes basses. Pour les rendre comparables, ranger les classes par rang centile dans leur propre distribution (condition 6).
- Seule l'écoute dira quels faux amis comptent vraiment.

Façon de les noter (jugement) :

- `false_friend` est réservé à un son qui remplit le critère du hennissement (au moins trois modulations, 0,4 à 3,5 s) ou que l'auditeur a d'abord pris pour un kwata. Un commentaire nomme la source.
- Un primate reconnu se trace avec une étiquette ajoutée au crayon, au niveau du genre, seulement après écoute de références : `custom_hurleur` (*Alouatta*) ou `custom_capucin` (*Sapajus* et *Cebus*, que rien ne sépare dans nos sources). À défaut, `false_friend` avec « primate ? » en commentaire.
- La voix humaine se trace à part (`custom_voix`), même quand un kwata crie dans la même fenêtre.
- Tout autre son prend la classe du poste qui lui correspond (`bird`, `orthoptera`…).
- Pourquoi ces étiquettes ajoutées : les têtes multi-classes et les templates de hurleur utilisés comme classe de rejet réduisent les fausses alarmes (van Kuijk et al. 2023 ; Clink et al. 2024 ; état de l'art, section 5). Elles pourront devenir des classes de confusion.

### Étiquettes

- Étiquettes de la cible (`cibles.yaml`) : `kwata`, `kwata_chorus`, `kwata_uncertain`. Les qualités sont celles du poste (`kit/annotation/viewer.py`, l. 485-486) : A pour un chant net ; B pour un chant chevauché (pluie, bruit, autre espèce) ; C pour un chant lointain. Un `kwata` de qualité C doit encore montrer un contour lisible.
- Réponses hors cibles du poste (`kit/annotation/workbench.py`, `OTHER_ANSWERS`) : `false_friend`, `bird`, `orthoptera`, `rain`, `artefact_muffled`, `background` (rien), `other`.
- Pluie obligatoire : la classe `rain` se note dans chaque extrait où la pluie s'entend, kwata présent ou non, avec son intensité en commentaire dans un vocabulaire fermé (`pluie faible`, `pluie forte`, jugement). La pluie est l'axe qui fausse la stratification (voir « Score ») et une covariable de détection prévue : sans elle, on ne pourra pas mesurer ce que la première file sous-représente.
- Type de cri : pas d'étiquette séparée. Le type s'écrit en commentaire de chaque fenêtre tracée, dans un vocabulaire fermé : `hennissement`, `cri long`, `aboiement`, `autre`, et `échange` pour un échange sans chevauchement. On suit la règle adoptée pour *A. blanci* (DECISIONS §5.11, recommandation D, point 4) : des sous-classes ne deviennent des tâches auxiliaires que si chacune compte au moins 30 enregistrements indépendants, et elles se replient toujours sur la cible.
- Étiquettes ajoutées : `custom_hurleur`, `custom_capucin`, `custom_voix`, et `custom_blanci` si Léonard le décide (voir plus bas).

### Annoter des enregistrements qui sont dans la base de Blanci

Le poste d'un détecteur autre que Blanci demande une base propre (`detecteurs/README.md`). Or les enregistrements ONF, leurs `recording_id` et les `window_id` des logits sont dans la base de Blanci. La question est commune aux trois cibles et se tranche une fois. Trois voies sont possibles.

**A, poste de Blanci avec des étiquettes ajoutées (`custom_kwata`) : déconseillée.**

1. Dans la base de Blanci, tout extrait validé devient du fond pour *A. blanci* là où aucun intervalle `blanci` n'est tracé (`interval_labels`). Une écoute centrée sur les singes ajouterait donc des négatifs d'*A. blanci* jamais vérifiés, alors que la bande d'*A. blanci* (4,4 à 5,5 kHz) est comprise dans celle du kwata.
2. Les enregistrements qui portent déjà un label sont exclus des tirages par plan suivants (DECISIONS n° 196). Cela changerait les probabilités d'inclusion des prochaines files d'*A. blanci*.
3. `custom_kwata` ne rend jamais une fenêtre positive.

Le transfert vers Kwata par `annotations_recues/` en import partiel perdrait en plus les négatifs : l'import partiel ne crée aucune fenêtre de fond (`kit/inputs/externes.py`).

**B, copie réduite de la base de Blanci comme base de Kwata : recommandée pour la première file.**

- On copie les tables `recordings`, `windows` et `stock_channels`, sans `labels`, `spans`, `intervals`, `scores` ni `decisions`, dans `detecteurs/Kwata/data/db/detecteur.sqlite`. La base de Blanci n'est lue qu'en lecture seule.
- Le poste de Kwata ouvre alors les étiquettes natives et retrouve l'audio sur les disques par son chemin (DECISIONS n° 195), sans rien y écrire.
- `tirer_files.py` lit la base de Blanci (`--db`) et écrit la file dans `detecteurs/Kwata/annotations/files_ecoute/` (`--dossier`). Les identifiants sont ceux des logits : π et les jointures sont directes.
- À coder : le script de copie.
- À vérifier sur la copie :
    - que `require_database` l'accepte ;
    - que le clic 1, avec `audio/` vide, ne touche pas aux enregistrements copiés ;
    - que le refus d'un détecteur qui pointe vers la base de Blanci ne vise que ce fichier.
- Limites :
    - les identifiants sont les empreintes de Blanci, alors que Kwata identifie par chemin (`recorder.recording_id: path`). Un inventaire ultérieur des mêmes fichiers dans Kwata créerait des doublons, sauf correspondance par chemin ;
    - un cri d'*A. blanci* entendu par hasard (écoute en pleine bande) n'irait pas dans la base de Blanci.

**C, inventaire de l'audio ONF dans Kwata** (`audio/ONF/<site>/<micro>/`, par liens de dossiers vers les disques, en lecture seule).

- C'est la voie du template pour les clics 2 et 3. Mais l'arborescence ONF (relevé, point, `Data/`) ne suit pas le schéma `<jeu>/<site>/<micro>`.
- Il faudrait un lien par micro, soit des centaines (rien qu'à Mataroni, 71 points, DECISIONS n° 196), et les logits se joindraient par chemin.
- Elle deviendra nécessaire quand il faudra entraîner des têtes.

À trancher par Léonard :

1. La voie B pour la première file.
2. L'accord pour les téléchargements de référence (conditions 1 et 2).
3. Le choix du deuxième auditeur ou de l'expert (voir « Première écoute gelée »).
4. Noter ou non un *A. blanci* entendu par hasard : `custom_blanci` dans la base de Kwata, jamais reversé dans celle de Blanci.

### Score de stratification

Sources : `documentation/tirs-pluie-kwata/logits-partiels/classes.csv` et `correlations.csv`, soit 16 600 enregistrements (15,5 % du corpus, échantillon aléatoire simple), 398 472 fenêtres de 5 s, et des corrélations de Spearman calculées sur 200 000 de ces fenêtres.

**Max des six *Ateles* : rejeté.**

- Les quatre autres espèces ne comptent jamais dans le haut de la distribution : leurs maxima (*A. belzebuth* −1,34, *A. chamek* 0,51, *A. fusciceps* −2,09, *A. marginatus* −6,49) restent sous le q99 d'*A. paniscus* (1,70). Le max se réduit donc à max(*A. paniscus*, *A. geoffroyi*).
- Sur la masse des fenêtres, *A. geoffroyi* domine : médiane 0,05 contre −0,35, et 53,8 % des fenêtres au-dessus de 0 contre 27,5 %. Un max brut mélangerait deux échelles.

***A. paniscus* + *A. geoffroyi* (somme) : rejeté pour la première file.** Les deux classes ne suivent pas le même fond.

- *A. paniscus* appartient à un bloc « primates » : *A. fusciceps* 0,61, *A. marginatus* 0,607, *A. chamek* 0,571, `Chiropotes satanas` 0,492 (classe de substitution), *Saguinus* 0,469, *A. macconnelli* 0,465. Tous les membres de ce bloc sont anticorrélés aux sons d'eau (*A. paniscus* : `Water` −0,574, `Stream` −0,58, `Rain` −0,524 ; *A. chamek* : `Water` −0,666 ; *A. macconnelli* : −0,645). C'est un axe commun « calme contre eau ou pluie », pas une co-détection : `Saguinus midas` ne dépasse jamais 0,07.
- *A. geoffroyi* est hors de cet axe (`Water` 0,014, `Rain` 0,076, *A. macconnelli* 0,007).
    - Ce qui le sépare réellement d'*A. paniscus* : l'eau, `Fireworks` (0,305 contre 0,09), `Wood` (0,304 contre −0,054), `Explosion` (0,266 contre 0,10) et `Dog` (0,306 contre −0,082).
    - Ce qui ne les sépare pas : `Hammer` (0,289 contre 0,305), `Gunshot_and_gunfire` (0,253 contre 0,219) et les capucins (0,419 et 0,345 contre 0,359 et 0,294).
- Limite : ces corrélations de rang portent sur des fenêtres presque toutes basses et disent peu de la queue, là où sont les strates. Le bon critère est le recouvrement des queues (à mesurer, condition 6), qui donne aussi la taille attendue de l'intersection entre le plan K et G1.

**Retenu : *A. paniscus* seul comme score principal, plus un petit plan sur *A. geoffroyi* (G1) pour tester l'hypothèse du proxy.**

- *A. paniscus* est la classe de la cible et le logit principal d'`explorer_logits.py`. Il utilise la formule `colonne` déjà codée.
- Le plan G1 se justifie ainsi : les mesures du hennissement viennent de cette espèce, et sa classe a probablement vu plus d'exemples (61 observations sonores sur iNaturalist contre 7). C'est un indice de disponibilité, pas un compte d'entraînement vérifié.

**Autres scores** (*A. geoffroyi*, max des rangs, *A. paniscus* corrigé de l'axe de l'eau) : leur précision n'est estimable qu'au-dessus de seuils dont le domaine est couvert par K1 à K3 ou par G1, et il faut donner la part couverte. G1 couvre le haut d'*A. geoffroyi*, pas celui des deux autres. L'AP d'aucun score n'est estimable : elle demande le nombre total de positifs (voir « Budget »).

**Limite : le logit suit le fond sonore** (calculs faits ici, sur des moyennes ; corrélations écologiques à petit n).

- Sur les 10 sites, la corrélation de Spearman entre le logit moyen d'*A. paniscus* et le logit moyen de `Rain` vaut −0,87 (`kwata_sites.csv`, `pluie_sites.csv`).
- Les trois sites sans aucune fenêtre au-dessus du q99,9 ont des `Rain` moyens parmi les quatre plus hauts : RNRT 5,08, CDR 4,77, PatawaOuest 3,88. Pai (1,90), Mataroni (2,09) et Gabaret (2,15) ont les plus bas.
- Dans les seules stations de phénologie (Kaw, Molokoi, Trésor ; n° 153), de novembre 2023 à novembre 2024, la même corrélation vaut −0,97 sur 13 mois (`kwata_mois.csv`, `pluie_mois.csv`). Avril, mai et juin 2024 n'ont aucune fenêtre au-dessus du q99,9 et sont les trois mois où `Rain` est le plus haut après juillet. Octobre et novembre 2024, les plus secs, sont aussi les plus hauts pour le kwata.
- Décembre 2025, sans fenêtre haute, correspond surtout à CDR (724 enregistrements de CDR pour 775 ce mois-là dans l'échantillon, à vérifier) : c'est un effet de site, pas de mois.
- Un vrai rythme saisonnier du kwata n'est pas exclu, mais aucun n'est publié. Il est confondu avec la pluie et ne se sépare pas sans écoute.
- Conséquence probable (hypothèse) : un kwata qui crie sous la pluie ou sur un site bruyant tomberait en K4 ou K5, où 150 extraits ne le trouveront pas. La mesure directe est la part des fenêtres de K1 à K3 dont `Rain` dépasse son q90 (condition 6).

### Strates, tailles, site, micro et heures

Les quantiles sont calculés sur la base de sondage au moment du tirage. Les effectifs et les π du tableau valent pour l'instantané, avec n/N = 16 600 / 107 295 = 0,1547 et π = n/N × n_h/N_h (`tirer_files.py` ; DECISIONS §6, repondération de Horvitz–Thompson).

| Plan | Strate | Quantiles du score | Logit | N_h | n_h | π |
|---|---|---|---|---|---|---|
| `kwata` | K1 | ≥ 99,99 % | ≥ 2,94 | ≈ 40 | 30 | 0,116 |
| `kwata` | K2 | 99,9 à 99,99 % | 2,36 à 2,94 | ≈ 358 | 40 | 0,0173 |
| `kwata` | K3 | 99 à 99,9 % | 1,70 à 2,36 | ≈ 3 587 | 30 | 0,00129 |
| `kwata` | K4 | 90 à 99 % | 0,62 à 1,70 | ≈ 35 862 | 15 | 6,5 × 10⁻⁵ |
| `kwata` | K5 | < 90 % | < 0,62 | ≈ 358 625 | 15 | 6,5 × 10⁻⁶ |
| `kwata_geoffroyi` | G1 | ≥ 99,9 % d'*A. geoffroyi* | ≥ 2,66 | ≈ 398 | 20 | 0,0078 |

Répartition et extraits :

- Répartition : 120 extraits sur 150 (80 %) vont au 1 % du haut d'un des deux logits (K1 à K3 et G1), 30 aux strates K4 et K5. Le logit sert de tamis : c'est en haut qu'il faut mesurer la précision et trouver des positifs. C'est un choix de jugement, pas l'allocation de Neyman, qui servirait la prévalence. K4 et K5 servent de négatifs de fond et de contrôle à l'aveugle de l'oreille : beaucoup de `kwata` en K5 signalerait soit un kwata très fréquent, soit une confusion de l'auditeur.
- Pas d'enregistrement entier tiré au hasard (`enregistrements_entiers: 0`) : ce serait 2 min d'écoute pour un positif très improbable (voir « Budget »).
- Extrait de 10 s (`contexte_avant_s` et `contexte_apres_s` à 2,5) :
    - un hennissement de 3,5 s peut chevaucher le bord de la fenêtre, et le son qui fait monter le logit peut être au bord (prototypes comparés à chaque jeton). Le contexte permet aussi d'entendre une partie de la réponse ;
    - option utile, à coder : garder l'instant du jeton qui donne le maximum, et le montrer après la réponse à l'aveugle ;
    - pour une file de source « plan », le poste n'écoute que l'extrait (DECISIONS n° 196) : le reste de l'enregistrement n'est ni positif ni négatif.
- Extraits qui se recouvrent :
    - le problème : avec `une_fenetre_par_enregistrement: false`, deux fenêtres voisines tirées donnent deux extraits qui se recouvrent de 5 s. Dans `kwata_meilleures.csv`, ffa1be230eb4fae6 a 6 fenêtres dans K1 (0, 5, 10, 15, 20 et 35 s), f5606babb99e5fb3 en a 3 et a708519d20db118b en a 3 ;
    - pourquoi c'est grave : le template annule tout intervalle couvert en entier par un extrait écouté plus tard, quel que soit l'annotateur (`current_intervals`, n° 182, 204). Le même cri serait jugé deux fois, la seconde sans aveugle ;
    - la correction : avant d'écrire la file, réunir les fenêtres tirées d'un même enregistrement en un seul extrait, la réunion des [t − 2,5 ; t + 7,5], toutes strates et tous plans confondus. Chaque fenêtre tirée reste une unité, avec sa π (condition 5).
- Une seule file pour les deux plans :
    - `tirer_files.py` écrit un dossier par plan, mélange chaque file à part et ne repère aucun doublon entre plans. Avec deux files, l'auditeur saurait qu'il écoute G1, et une fenêtre tirée deux fois serait écoutée deux fois. On fusionne donc les deux plans en une file mélangée, sans doublon (à coder) ;
    - les tirages de deuxième phase sont indépendants à préfixe fixé (graines `--graine` + k), mais la première phase est commune. La probabilité d'inclusion d'une fenêtre tirable par les deux plans vaut donc π = n/N × (a + b − a × b), avec a = n_h/N_h et b = n_g/N_g ;
    - exemple : une fenêtre de K1 et de G1 a π = 0,1547 × (0,75 + 0,0503 − 0,0377) = 0,118, et une fenêtre de K2 et de G1 a π = 0,0242 (calcul fait ici) ;
    - π est à calculer après le tirage, par jointure sur `window_id`. On garde la π propre à chaque plan pour les estimateurs d'un seul plan.
- Concentration à Mataroni :
    - Mataroni porte 15,3 % des fenêtres (60 936 sur 398 472) mais environ 41 % de celles au-dessus du q99,9 (≈ 164 sur ≈ 399, `kwata_sites.csv`). Son taux au-dessus du q99,9 (0,269 %) est le même qu'à Gabaret (0,273 %) : Mataroni pèse surtout par sa taille ;
    - Mataroni compte 32 des 50 meilleures fenêtres (17 enregistrements), dont 31 du relevé 3 (du 06 au 13/01/2026). Molokoi en compte 10 (9 enregistrements, micros SMA14636 et SMA14163, 2024), Pai 4, et Gabaret, Kaw, PatawaEst et Trésor une chacun ;
    - les 40 premières lignes de `kwata_meilleures.csv` (≈ K1) viennent de 26 enregistrements, 22 moments (site, date, heure) et 19 couples site × jour ; 12 de ces fenêtres sont hors de Mataroni (calcul fait ici). Si l'on tire 30 fenêtres de K1, on en attend ≈ 21 à Mataroni ;
    - CDR, PatawaOuest et RNRT n'ont aucune fenêtre au-dessus du q99,9. Leur q99 va de 0,70 à 0,75, contre 1,29 à 2,05 ailleurs. Avec des quantiles globaux, on n'y trouvera de positifs que par K4 et K5 ;
    - hypothèses sur cette concentration, à départager à l'écoute : le fond sec (voir « Score »), une seule semaine (relevé 3), des événements entendus sur plusieurs points, la présence humaine, des micros à défaut, ou le kwata.
- Recommandation sur le site et le micro :
    - on abandonne la coupure Mataroni / autres sites, puisque le motif par site suit surtout le fond ;
    - avant le tirage, mesurer la part au-dessus du q99,9 micro par micro (condition 6). Si quelques micros dominent, faire des cellules par micro, avec une π exacte dans chaque cellule (n_hg/N_hg) ;
    - option à coder (une colonne de groupe dans `tirer_files.py`) : une petite strate S, « haut de chaque site », avec 2 extraits par site pris au-dessus du q99,9 propre au site, et une π exacte par cellule. Elle dirait si le kwata est absent des sites pluvieux ou si le logit y est seulement plus bas. Ses fenêtres pouvant aussi être en K3 ou K4, on calcule la π de l'union comme pour G1 ;
    - variante pour une deuxième file : stratifier sur le résidu d'*A. paniscus* après régression sur `Water`, `Stream` et `Rain` ;
    - un seuil propre à chaque site (DECISIONS §6) viendra avec le détecteur entraîné : avec 10 sites × 5 strates, 150 extraits ne laisseraient que 3 extraits par cellule.
- Heures : pas de strate horaire.
    - Aucun rythme d'émission n'est publié pour *Ateles* (`detecteur.yaml` garde `[[0, 24]]`). Le suivi d'Osa enregistrait de 5 h à 9 h 30, de 14 h à 18 h 30 et de 21 h à 3 h, mais c'est un programme d'enregistrement, pas un rythme.
    - Le corpus couvre de 5 h à 19 h, heure locale (UTC−3).
    - Aucune structure horaire n'est lisible, sauf aux bords : environ 2 fenêtres au-dessus du q99,9 à 5 h (sur 18 120), environ 6 à 18 h (sur 27 696) et 0 à 19 h (sur 18 480).
    - Entre 7 h et 17 h, la part va de 0,084 % à 0,180 %. Elle repose sur peu de moments : à 8 h, les ≈ 50 fenêtres au-dessus du q99,9 comptent au moins 11 fenêtres du top 50 venues de deux moments de Mataroni (07/01/2026 à 8 h, trois micros ; 12/01/2026 à 8 h 30, un enregistrement).
    - Trois explications aux bords : le rythme du kwata, le masquage par les chœurs de l'aube et du soir, ou un logit qui répond à d'autres sons biologiques qui culminent aux mêmes heures. Par exemple, les pics d'*A. blanci* tombent à 7-9 h et 15-17 h (Courtois et al., DECISIONS §6). On les testera par la part des faux positifs de K1 à K3 par tranche horaire.
    - K4 et K5 couvrent les heures en proportion. On note l'heure de chaque positif.
- Base de sondage :
    - c'est le stock Perch de la base de Blanci (`lire_base` dans `logits_perch_v2.py`, `ordre.csv`, N = 107 295) ; `tirer_files.py` n'applique lui-même aucun drapeau ;
    - ce stock suit les drapeaux de Blanci : `muffled` (deux pistes étouffées), `silent`, `duration_off`, `off_campaign` et leurs versions confirmées ne sont jamais encodés (`EXCLUDING_FLAGS`, `kit/inputs/qc.py` ; `config/default.yaml`). `in_bag` est l'ancien nom de `muffled` (`LEGACY_FLAGS`, n° 203) ;
    - les enregistrements étouffés, que `detecteur.yaml` de Kwata veut garder, manquent donc à la base de sondage. Ils sont surtout à CDR du 24 au 28/12/2025 (n° 194, 217), avec 502 `confirmed_muffled` (n° 209) ; le nombre exact est à compter dans `recordings.qc_flags` ;
    - les estimations ne valent que pour cette base, et cette file ne peut pas trancher la question `muffled` de `detecteur.yaml`. Pour la trancher, il faudrait calculer les logits des étouffés et les tirer dans une strate à part, avec leur propre π.
- Moment du tirage :
    - `rapports/logits_perch_v2.log` donne 25 000 enregistrements sur 107 295 (23,3 %) le 04/12/2026 à 5 h 33, à 16,4 fenêtres/s, avec « reste 1 j 9 h ». La fin est attendue vers le 05/12 dans l'après-midi, sauf arrêt : un fichier introuvable arrête le calcul (docstring) ;
    - si le calcul se termine, on tire sur le corpus entier : n/N = 1, et K1 contient environ 260 fenêtres (6,5 fois plus), donc plus de sites et de mois ;
    - sinon, on tire sur le préfixe disponible, et π reste exacte grâce au préfixe aléatoire.

Plans pour `tirer_files.py --plans`, tels que le script les accepte aujourd'hui (la fusion en une file et la π de l'union sont à coder, condition 5) :

```json
{"plans": [
 {"cible": "kwata", "score": {"formule": "colonne", "colonnes": ["Ateles paniscus"]},
  "strates": [
   {"nom": "K5", "quantile_bas": 0.0, "quantile_haut": 0.9, "n": 15},
   {"nom": "K4", "quantile_bas": 0.9, "quantile_haut": 0.99, "n": 15},
   {"nom": "K3", "quantile_bas": 0.99, "quantile_haut": 0.999, "n": 30},
   {"nom": "K2", "quantile_bas": 0.999, "quantile_haut": 0.9999, "n": 40},
   {"nom": "K1", "quantile_bas": 0.9999, "quantile_haut": 1.0, "n": 30}],
  "une_fenetre_par_enregistrement": false, "enregistrements_entiers": 0,
  "contexte_avant_s": 2.5, "contexte_apres_s": 2.5,
  "justification": "protocole.md, section Kwata"},
 {"cible": "kwata_geoffroyi", "score": {"formule": "colonne", "colonnes": ["Ateles geoffroyi"]},
  "strates": [
   {"nom": "G0", "quantile_bas": 0.0, "quantile_haut": 0.999, "n": 0},
   {"nom": "G1", "quantile_bas": 0.999, "quantile_haut": 1.0, "n": 20}],
  "une_fenetre_par_enregistrement": false, "enregistrements_entiers": 0,
  "contexte_avant_s": 2.5, "contexte_apres_s": 2.5,
  "justification": "protocole.md, section Kwata : test de l'espece proxy"}
]}
```

`une_fenetre_par_enregistrement` reste à `false`, car avec cette option π n'est plus exacte (docstring du script). Deux fenêtres d'un même enregistrement restent donc deux unités, mais elles ne sont pas indépendantes : les fenêtres d'un même moment partagent le même son.

Les intervalles se calculent par bootstrap stratifié en grappes : les couples site × jour sont rééchantillonnés dans chaque strate, avec n_h tenus fixes. Le bootstrap par point du n° 139 tire des grappes plus larges, mais ne couvre pas un événement entendu sur plusieurs points. Pour un total du corpus, il faut ajouter la variance de première phase. L'estimateur Σ y/π est sans biais pour un plan à deux phases, mais sa variance a deux termes (Särndal, Swensson & Wretman 1992, *Model Assisted Survey Sampling*, chap. 9).

### Budget : 150 extraits

Temps : 150 extraits de 10 s font 25 min d'audio, un peu moins une fois les extraits qui se recouvrent réunis. La cible de 10 s par candidat (DECISIONS §6) vise la file hebdomadaire d'un détecteur d'*A. blanci* entraîné. Elle ne s'applique pas à un taxon que l'auditeur découvre. Le temps réel est à mesurer sur les 20 premiers extraits.

**Ce que 150 extraits permettent de mesurer : la précision du logit dans les strates hautes, strate par strate.**

- Intervalles de Wilson à 95 %, sous l'hypothèse d'épreuves indépendantes :
    - 0 sur 30 en K1 : au plus 11,4 % ;
    - 0 sur 40 en K2 : au plus 8,8 % ;
    - K1 et K2 pondérés (K2 pèse ≈ 90 % des fenêtres au-dessus du q99,9 ; n effectif ≈ 1/(0,1²/30 + 0,9²/40) ≈ 49) : au plus 7,3 % ;
    - 3 sur 30 : 3,5 à 25,6 %.
- La dépendance élargit ces intervalles : les 30 extraits de K1 valent environ 20 unités indépendantes (19 couples site × jour parmi les 40 premières fenêtres). DECISIONS §6 demande d'ailleurs Wilson « en enregistrements ». On donne donc le bootstrap en grappes et, à défaut, Wilson avec n = nombre de couples site × jour distincts. Les positifs se comptent en fenêtres, en enregistrements et en couples site × jour.

**Règle de décision** (jugement, fixée avant l'écoute, appliquée aux étiquettes gelées de première écoute) :

- Arrêt : aucun `kwata` ni `kwata_chorus` dans K1 et K2. La précision pondérée au-dessus du q99,9 est alors au plus d'environ 7 à 9 % sous l'hypothèse d'indépendance, et plus large avec la dépendance. On arrête de tirer sur ce logit.
- Suite : au moins 5 fenêtres confirmées par la deuxième écoute, sur au moins 3 couples site × jour distincts. Une seule troupe, un seul matin ne suffit pas.
- Entre les deux (1 à 4 fenêtres, ou 5 et plus sur moins de 3 couples site × jour) : pas de décision. On tire une deuxième file de 70 extraits dans K1 et K2, sur le corpus entier, puis on applique la règle au total, avec la règle de combinaison des π écrite avant ce tirage.
- Risques de la règle, calcul fait ici pour 70 épreuves indépendantes avec la même précision dans K1 et K2 (la dépendance les élargit, et la condition des 3 couples abaisse P(suite)) :

| Précision vraie | P(0 kwata : arrêt) | P(1 à 4 : deuxième file) | P(au moins 5) |
|---|---|---|---|
| 1 % | 49,5 % | 50,4 % | 0,1 % |
| 3 % | 11,9 % | 82,2 % | 5,9 % |
| 5 % | 2,8 % | 70,0 % | 27,2 % |
| 10 % | 0,06 % | 15,8 % | 84,1 % |

**Positifs attendus : inconnus.**

- Une analogie, sans valeur de prévision : avec la précision de Lawson et al. 2023 en déploiement (5,4 %) ou sur leurs sites de test (53 %), les 70 extraits de K1 et K2 donneraient de 4 à 37 kwatas. Mais ces chiffres sont ceux d'un réseau entraîné sur 591 cris, au seuil de 0,5, sur 35 805 h. Rien ne les relie au 0,1 % du haut d'un logit zéro-shot.
- C'est une amorce, pas un jeu d'apprentissage. Chez les gibbons, 40 cris donnent un F1 de 0,70, et un SVM plafonne au-delà de 160 extraits par classe (Clink et al. 2023).
- La seule évaluation trouvée de Perch 2.0 sur des primates sauvages, apparemment utilisé tel quel, donne une AP de 0,12 à 0,52 (Dubus et al. 2026). Elle porte sur des fichiers d'une minute avec 98 à 116 positifs sur 1 200 (≈ 8 à 10 %), une prévalence bien plus haute que la nôtre.

**Ce que la file ne permet pas d'estimer : le rappel du logit, la prévalence, l'AP**, quel que soit le résultat de K4 et K5.

- Un extrait de K5 pèse ≈ 155 000 fenêtres (1/π), un de K4 ≈ 15 500 : un seul positif donnerait un total de l'ordre de 10⁵ fenêtres, avec un intervalle qui couvre plusieurs ordres de grandeur.
- Avec 0 sur 15, la borne unilatérale à 95 % de la prévalence dans K5 vaut 1 − 0,05^(1/15) ≈ 18 % de ≈ 358 600 fenêtres (calcul fait ici). Elle est inutile, et le rappel n'a pas de borne basse utile. Pour K4 et K5, on ne publie que cette borne haute.
- Ordre de grandeur de la prévalence, calcul fait ici :
    - à Osa, 591 hennissements ont demandé 600 h d'écoute, soit 432 000 fenêtres de 5 s : un cri pour ≈ 730 fenêtres, soit ≈ 0,14 % ;
    - la part vaut ≈ 0,07 % si les cris d'un échange tombent par deux dans une fenêtre, et ≈ 0,27 % si chaque cri est à cheval sur deux fenêtres ;
    - les 13 sites annotés d'Osa n'ont pas été tirés au hasard (la note ne dit pas comment ils ont été choisis) : la prévalence y est probablement plus haute que chez nous ;
    - à ces taux, il faudrait tirer ≈ 1 100 à 4 400 fenêtres au hasard pour avoir 95 % de chances d'entendre un seul cri.
- Ce budget se justifie donc pour décider si l'on continue avec ce logit et pour obtenir une amorce de positifs, pas pour autre chose.

**Suite proposée :**

- Si la règle dit « suite » :
    - écouter en entier chaque enregistrement confirmé, hors plan, après le gel. Le rappel ainsi mesuré est celui « dans les enregistrements où le logit a déjà trouvé un cri » : il est descriptif, conditionné au succès du logit, et optimiste ;
    - pour un rappel intra-enregistrement sans ce biais, écouter en entier des enregistrements choisis sans le logit, par exemple tirés au hasard parmi les points × jours où un kwata a été confirmé ;
    - pour l'apprentissage, tirer des négatifs aux mêmes points et aux mêmes heures que chaque enregistrement confirmé (DECISIONS §5.1, point 4). Sans eux, des positifs presque tous de Mataroni en janvier 2026, face à 30 négatifs dispersés, apprendraient le site et le fond sec plutôt que le cri ;
    - cette file s'écarte du §5.1, point 3 (aucun détecteur dans le tirage du premier lot) : l'écart est voulu, vu la rareté attendue du kwata.
- Deuxième file : avant de la tirer, écrire la règle de combinaison. Soit deux tirages indépendants, sans exclusion, avec la π de l'union ; soit des estimations séparées, combinées ensuite. `tirer_files.py` ne retire pas les fenêtres déjà écoutées, et les retirer rendrait la π de la deuxième file conditionnelle à la première.
- Si la règle dit « arrêt » : se tourner vers G1 s'il donne quelque chose, vers des prototypes tirés des enregistrements de référence, ou vers le logit `Ateles paniscus` de BirdNET+ V3.0 (index 1107). La chaîne ne calcule pas ce dernier aujourd'hui, et BirdNET+ V3.0 a été entraîné sur la Macaulay Library.

### Première écoute gelée, réécoutes à part

- Juste après la file, et avant toute autre écoute des mêmes enregistrements, exporter les étiquettes (`kit blanci export-labels` : `extraits_annotes.csv`, `intervalles_annotes.csv`), datées, et les joindre à `tirage.csv` par `recording_id` et `window_id`. C'est l'étiquette de première écoute à l'aveugle. Toutes les estimations de Horvitz–Thompson et la règle de décision se font sur elle.
- Pourquoi : `current_intervals` annule tout intervalle couvert par un extrait écouté plus tard, quel que soit l'annotateur, et `interval_labels` prend le label de l'intervalle le plus récent. Réécouter les seuls positifs, avec plus de contexte, réviserait les étiquettes d'un seul côté, et l'erreur de classement deviendrait différentielle.
- Deuxième écoute à l'aveugle, par une personne qui n'a pas lu ce protocole :
    - ce qu'elle écoute : tous les `kwata`, `kwata_chorus` et `kwata_uncertain`, plus 20 % des négatifs de K1 à K3 tirés au hasard (graine fixée, π connue ; même part que pour les négatifs du §5.7) ;
    - comment : dans le paquet web du n° 206 (à vérifier pour un détecteur autre que Blanci), importé après le gel ;
    - l'accord se mesure avec `kit blanci agreement` (n° 220 ; il projette sur une grille de 3 s, à vérifier pour 5 s) ;
    - les négatifs réécoutés donnent aussi le taux de kwatas manqués à la première écoute.
- Les écoutes hors plan (enregistrement entier, fenêtres simultanées) passent par une file à part, après le gel. Elles servent à l'apprentissage, se rapportent à part et ne remplacent jamais l'étiquette d'une fenêtre tirée.

### Jeux externes

- iNaturalist : 7 observations sonores d'*A. paniscus*, toutes de qualité recherche, dont 3 en Guyane (Roura, Maripasoula, Parc amazonien) ; 61 pour *A. geoffroyi* ; 117 pour le genre (API, 02/12/2026).
- Macaulay Library :
    - *A. paniscus* du Suriname (Voltzberg, ML79067 et ML79069, type « call »). La Macaulay Library n'est pas une source d'entraînement de Perch 2.0 : ce sont les seuls enregistrements d'*A. paniscus* repérés qui donnent un contrôle non contaminé de ce logit ;
    - d'autres enregistrements du Pérou (Manu), du Guyana et du Brésil (Balbina) n'ont été vus que dans des extraits de recherche, et les comptes sont bloqués par une protection anti-robots ;
    - les anciennes étiquettes « *A. paniscus* » du Pérou ou « *A. belzebuth* » de Cristalino désignent probablement d'autres espèces depuis la révision taxonomique (inférence de la note) : vérifier la localité de chaque enregistrement.
- xeno-canto : ouvert aux mammifères terrestres début 2025 (WildLabs) ; son fonds d'*Ateles* est inconnu (accès refusé le 02/12/2026).
- Tierstimmenarchiv, British Library, FonoZoo, Fonoteca Neotropical : non consultés.
- Osa (*A. geoffroyi*) : 591 hennissements annotés ; le code est sur GitHub et les détections traitées sur Zenodo (10.5281/zenodo.6511837), sans l'audio brut.
- Catalogue : au 04/12/2026, `documentation/biblio/jeux-de-donnees-coups-de-feu-pluie-kwata.md` n'existe pas, et aucun `data/external/` n'est téléchargé.
- Usages :
    - contrôler le logit avant le tirage (conditions 2 et 3) ;
    - former l'oreille, d'abord sur *A. paniscus* ;
    - servir plus tard d'amorce pour une tête à prototypes ;
    - jamais de jeu de test.
- Chaque téléchargement demande l'accord de Léonard et une vérification de licence, enregistrement par enregistrement.

### Apprentissage et évaluation : des jeux séparés

- Les étiquettes de cette file évaluent le logit zéro-shot et amorcent l'apprentissage. Elles n'évaluent jamais une tête apprise sur elles.
- Jeu tenu à l'écart : il est à définir avant toute tête (un site entier ou un relevé entier). Kwata n'a pas de partition, et `annotations/plan/partition_v1.csv` de Blanci ne convient pas : il est fait par micro et ne couvre ni Pai ni Gabaret.
- Folds : le README (clic 2) les groupe par micro, comme `config/default.yaml` (section `head` : micro, ou « lomo »). Pour Kwata, on propose de les grouper par site × relevé, ou par site × jour. Sinon, un même événement entendu par trois micros de Mataroni (07/01/2026 à 8 h) tomberait à la fois en apprentissage et en test, et l'AP serait optimiste. C'est un écart avec le README, à coder.
- Tout seuil choisi sur ces étiquettes se juge sur d'autres données : une autre file ou d'autres sites (DECISIONS n° 140).

### Métriques

Première file (logit `Ateles paniscus` tel quel), toujours sur les étiquettes gelées :

- Par strate et par cellule :
    - nombre d'extraits écoutés, de `kwata`, de `kwata_chorus`, de `kwata_uncertain` et de fenêtres `edge` ;
    - faux amis par type, avec le micro de chaque faux positif ;
    - précision avec un bootstrap stratifié en grappes ;
    - positifs comptés en fenêtres, en enregistrements et en couples site × jour.
- Totaux de Horvitz–Thompson :
    - Ŷ = Σ y_i / π_i, par strate et au total ;
    - la précision au-dessus d'un seuil vaut Ŷ(≥ t) / N̂(≥ t), avec t fixé avant l'écoute aux bornes des strates (q99, q99,9 et q99,99 du score, colonne `score_min_strate` de `tirage.csv`) ;
    - `kwata_uncertain` et `edge` donnent deux bornes.
- Rappel du logit, prévalence et AP : non estimables par cette file. On l'écrit ainsi, jamais « 100 % ». Pour K4 et K5, seule la borne haute de la prévalence est donnée.
- Comparaisons, descriptives :
    - G1 contre K1 ∪ K2 pondéré, puisque G1 inclut le q99,99 d'*A. geoffroyi* ;
    - à titre indicatif (Fisher exact unilatéral, épreuves indépendantes, sans pondération) : 2 sur 20 contre 0 sur 70 donne p ≈ 0,05, et 1 sur 20 contre 0 sur 70 donne p ≈ 0,22. Seul un G1 nettement meilleur serait visible ;
    - compter avant le tirage les fenêtres de G1 qui sont aussi en K1 ou K2 (condition 6) ;
    - comparer les sites et les heures des positifs, de façon descriptive seulement : on a des détections, aucune absence.

Détecteur entraîné : présence par site et par mois.

- Décision par enregistrement : au moins 2 fenêtres positives (`aggregate` de `detecteur.yaml`). Chaque positif est vérifié à l'oreille, norme de Lawson et al. 2023 et de toutes les études citées dans l'état de l'art.
- Pour chaque site × mois : heures enregistrées après le contrôle qualité, enregistrements avec un kwata vérifié, taux pour 100 h, et jours avec au moins une détection sur les jours enregistrés. Le taux pour 100 h est un indice brut : il dépend du rappel, qui change avec le fond et le seuil du site. Il ne se compare qu'à l'intérieur d'un site, à seuil constant.
- Présence et absence :
    - la présence naïve est l'existence d'au moins un enregistrement vérifié ;
    - l'absence ne se déduit jamais d'une non-détection sans probabilité de détection. Il faut un modèle d'occupation avec les jours comme répétitions, comme Lawson et al. 2023 : probabilité de détection 68 %, occupation naïve 18,7 % contre 19,2 % modélisée, valeurs interverties dans les méthodes de l'article ;
    - les comparaisons entre sites passent par ce modèle.
- Covariables de détection : la pluie (logit `Rain` ou détecteur Rain), l'heure et l'enregistreur. La pluie se justifie par la perte d'environ 3 dB de rapport signal sur bruit d'un détecteur de lagopède sous la pluie (Rouch et al. 2025, note `pluie_ecoacoustique.md`), et non par la corrélation entre logits.
- Seuil propre à chaque site (DECISIONS §6) : la distribution du logit change d'un site à l'autre. Le q99 va de 0,70 à PatawaOuest (0,74 à CDR) à 2,05 à Gabaret.
- Mois et sites sont confondus : en 2025-2026, chaque site a été enregistré lors de ses propres relevés, donc « par mois » veut dire « par relevé ». On ne compare les mois qu'à l'intérieur des stations 2023-2024 (Kaw, Molokoi, Trésor).
- Six enregistrements datés de décembre 2018 (`kwata_mois.csv`) ont une horloge douteuse : ils sont exclus des métriques mensuelles en attendant.
- Plus tard, croiser avec les coups de feu point par point : le kwata et les tirs répondent à la même pression de chasse (de Thoisy et al. 2009).

### Limites

- Espèce proxy : la bande, les durées et la définition du hennissement viennent d'*A. geoffroyi*, mesuré à moins de 20 m au Mexique. Le critère de modulation est cité de seconde main. Aucun rayon de détection par enregistreur autonome n'est publié pour un cri d'*Ateles*.
- Aucune référence ne permet de reconnaître les autres cris. Ils restent en `kwata_uncertain`, et la première file ne mesure que le hennissement.
- Le logit est peu fiable a priori : les mammifères ne représentent que 15 389 des 1,54 million d'enregistrements de Perch 2.0, avec 7 observations sonores publiques d'*A. paniscus*. Le seul détecteur d'*Ateles* publié est tombé de 53 % à environ 5 % de précision en déploiement.
- Le logit suit le fond (−0,87 entre sites, −0,97 entre mois dans les mêmes stations, corrélations écologiques à petit n) : la stratification sous-échantillonne les sites pluvieux, les mois de pluie et les fonds bruyants, et ce qui s'y passe n'est pas mesuré.
- La concentration à Mataroni peut venir d'une seule semaine (relevé 3), du fond sec, d'événements entendus sur plusieurs points, d'une présence humaine (voix au-dessus du q99 dans deux enregistrements) ou de micros à défaut, autant que du kwata.
- La base de sondage exclut les enregistrements étouffés, que `detecteur.yaml` de Kwata veut garder.
- L'aveugle est partiel : le site, le micro et l'heure sont visibles, et l'auditeur découvre le taxon.
- Un extrait négatif ne dit pas que l'enregistrement est négatif : la présence par enregistrement attendra le détecteur.
- Faux amis primates : aucune description acoustique dans nos sources, sauf pour les hurleurs (bande d'un détecteur, pas une mesure).
- La densité attendue est basse là où l'on chasse : sur 101 sites amazoniens, la densité d'*Ateles* dans les sites très chassés tombe à 8,7 % de celle des sites non chassés (de Thoisy et al. 2009). Peu de positifs par site sont à prévoir.
- Les corrélations de rang mesurent surtout le fond sonore : elles orientent le choix du score, sans prouver de confusion ni de co-détection.

## Questions pour Léonard

Regroupées par section, telles que les rédacteurs les ont laissées (non dédoublonnées).

### Méthode commune

- Où annoter : option A (base propre à chaque détecteur, sur le corpus de l'ONF, proposée), option B (projet du poste dans la base de Blanci, avec étiquettes custom_… : il faut alors aussi tracer chaque A. blanci entendu) ou option C (dossier d'écoute commun aux trois cibles, jamais entraîné) ?
- Pour les options A ou C : identifiant des enregistrements name (mêmes identifiants que Blanci et les logits) ou path (le défaut, sûr pour de futurs AudioMoth), à fixer avant le premier inventaire ; et quelle racine paths.raw pour les enregistrements de l'ONF ?
- Piste écoutée et lue : faut-il recopier dans Gunshot, Rain et Kwata les règles de piste de Blanci (gains inversés à PatawaEst, RNRT, Gabaret, Pai et Mataroni en mai 2026 ; piste sourde de Kaw D), pour écouter la piste que Perch a scorée ?
- Définition des positifs : pluie forte seulement (comme hardRain) ou toute pluie audible ? L'égouttement est-il un faux ami ou un douteux ? Feux d'artifice et explosions sont-ils des faux amis des tirs ? Qui valide un cri de kwata, faute de référence publiée de l'espèce ?
- Emploi de <code>_chorus (rafale pour les tirs, sans objet pour la pluie, plusieurs individus pour le kwata) et de la qualité A/B/C (distance du tir, intensité de la pluie) ; quels faux amis étiqueter en custom_… ?
- Score de tri : Gunshot_and_gunfire seul ou son max avec Explosion ; Rain ; Ateles paniscus seul ou sa différence avec les autres primates ?
- Strates et allocation : 50/40/30/30 (S1 ≥ q99,9 ; q99–q99,9 ; q90–q99 ; < q90) avec 10 enregistrements entiers pour les tirs et le kwata ; 5 strates × 30 avec 20 enregistrements entiers pour la pluie ?
- Tirage simple à π exact (proposé), ou une fenêtre par enregistrement avec π calculé par simulation ?
- Contexte d'écoute : 5 s + 5 s pour les tirs et le kwata (extraits de 15 s), 10 s + 10 s pour la pluie (25 s) ?
- Tirer maintenant sur le préfixe de 16 600 enregistrements, ou attendre un préfixe plus long des logits ?
- Sites de test, à choisir avant toute écoute : sites fixés (RNRT et un site de 2023-2024 suivi un an), validation croisée site par site, ou les deux (proposé : croisée pour comparer, fixés pour le chiffre final) ?
- Budget : 150 extraits par cible pour la première file (environ 8 h d'écoute en tout, double écoute non comprise) et règles d'extension E1 à E4 ?
- Second annotateur de chaque cible (pour le kwata, quelqu'un qui connaît ses cris) et part réécoutée (100 % des positifs et des douteux, 20 % des négatifs) ?
- Base de sondage : encoder par Perch les enregistrements que le contrôle qualité de Blanci écarte (étouffés) pour les faire entrer dans le tirage, ou accepter qu'ils manquent (sous-estimation de la pluie ; le comptage des cris de kwata sur micros étouffés devient impossible) ?
- Nuit : assume-t-on un périmètre « jour, 5 h–19 h » pour toutes les estimations ? Faut-il chercher des enregistrements de 24 h (tirs) et une pluie mesurée (pluviomètre, Météo-France) pour la covariable des 24–72 h ?
- Faut-il demander à l'ONF des tirs de contrôle à distance connue (courbe de détection et rappel sur des tirs connus) ?
- Jeux externes (Belize, Vietnam, hardRain) : à l'apprentissage ou au test de transfert seulement ?
- Rappel des cibles rares : ne rapporter que la précision, les positifs et une borne des manqués, ou financer l'écoute de S4 (environ 5 400 fenêtres, 7,5 h d'audio, pour minorer le rappel à 0,5) ?

### Coups de feu

- Où annoter ? Option 4, la moins chère : copier le fichier de la base de Blanci comme base de Gunshot. On garde les identifiants, les sites et les pistes, sans copie d'audio. À vérifier dans le code avant de la recommander : mode recording_id (name contre path), purge des étiquettes d'A. blanci, drapeaux à recalculer, taille du fichier. Option 1 : copier les enregistrements tirés, avec une table de correspondance versionnée. Option 2 : inventorier tout le corpus en lecture seule. L'option 3 (poste de Blanci) est déconseillée.
- Unité de tirage : l'enregistrement (recommandé) ? Il faut alors ajouter à tirer_files.py l'unité enregistrement, les domaines, le recensement de J1, la strate de désaccord JX et le domaine écarté. Ou bien le repli par fenêtre (JSON corrigé fourni, déconseillé) ?
- Définition de l'alarme juste, à fixer avant l'écoute : un tir qui chevauche la fenêtre du maximum (principal), un tir présent seulement dans les ± 5 s de contexte étant compté à part. D'accord ? Faut-il aussi écouter en entier les enregistrements de J1 (≈ 45 × 2 min = 90 min), pour savoir combien de tirs tombent hors de la fenêtre du maximum ?
- Domaine P défini micro par micro : premier et dernier jour local de la série de chaque micro dans chaque relevé, jours qui bordent un trou de plus de 24 h, drapeau survey_edge. La veille et le lendemain restent-ils dans J, avec l'écart en heures comme covariable (proposé), ou passent-ils dans P ? Les dates des tuteurs remplacent-elles celles de qc.surveys proposées le 20/11 ? Question à l'ONF : heures de passage des équipes, visites intermédiaires (reposes, remplacements).
- SMA14079 du 23/05 au 23/07/2024 (piste 0 sourde, n° 215) : l'écarter de la base de sondage de la file 1 et écouter ses 6 enregistrements de tête hors plan, sur les deux pistes (recommandé) ? Ou l'écouter sur la piste 1, en sachant que le score vient de la piste sourde ? Cela rejoint la décision encore ouverte du n° 215 : encoder ces périodes sur la piste saine, les écarter, ou ne rien faire ; et choisir la piste de référence de chaque enregistreur.
- Score : Gunshot_and_gunfire seul et brut (recommandé), complété par une strate de désaccord JX (Explosion ou Boom au-dessus de leur q99,7 de J, Gunshot_and_gunfire sous son q99) ? Le logit centré par micro est-il gardé pour la file 2, avec sa propre strate ?
- Allocation : P1 10, P2 4, J1 recensé (≈ 45), J2 30, JX 15, J3 20, J4 10, soit 134 extraits, plus 6 contrôles de SMA14079 et au plus 10 extraits de voisinage hors plan. La règle d'arrêt à 60 extraits est remplacée par l'écoute du plan entier : d'accord ?
- Règle de décision fixée avant l'écoute : le logit sert de tri au seuil t si la borne basse de Wilson du rappel sur les 59 enregistrements de tirs du Vietnam est d'au moins 0,5, et si la borne haute des fausses alarmes par micro et par jour ne dépasse pas FA_max. Les valeurs 0,5 et FA_max sont-elles à garder ? Le choix du seuil se confirme-t-il sur une file 2, tirée dans la tranche suivante de l'ordre aléatoire ?
- Définition d'un positif : une attaque impulsive nécessaire, des signes d'appui (queue, énergie grave, échos décroissants), et l'incertain si un appui manque. D'accord ? Une détonation isolée sans indice d'artifice reçoit-elle coup_de_feu_uncertain avec le code detonation (proposé), ou coup_de_feu ?
- coup_de_feu_chorus n'est pas employé dans la première file, au profit d'un intervalle par attaque, le doute sur le nombre de tirs allant en commentaire : d'accord ?
- Faux amis : faux ami plus un code de la liste fermée (18 codes) dans le commentaire de l'intervalle, que comment_fields ne relit pas ? Ou de vraies classes à ajouter au code ? Les nouveaux codes (fruit, oiseau_mecanique, animal, machette, vent, aeronef, moteur, anoure) sont non sourcés : faut-il les vérifier sur des enregistrements de référence ?
- Pluie : le mot « pluie » dans le commentaire de l'extrait, qui pose le drapeau rain sans rien écarter dans Gunshot, suffit-il ? Ou faut-il sa durée, par une étiquette custom_pluie assumée hors apprentissage, ou en ouvrant en code les classes hors cibles en intervalles ? À trancher avant la première écoute.
- Qui annote, et qui fait la double écoute (positifs, incertains, 20 faux amis, 15 extraits « rien ») : Benoît, un agent de l'ONF habitué aux tirs ? Le poste peut-il masquer la date (start_utc) pendant l'écoute ?
- Questions à l'ONF : programmer la nuit sur quelques enregistreurs ; pression de chasse et accès près des 10 sites (villages, pistes, orpaillage) ; fêtes et pétards près de CDR et de Patawa à Noël et au Nouvel An ; campagne de tirs de contrôle à distance connue ; coordonnées des micros, pour les distances entre micros.
- Benchmark de Gunshot : folds groupés par site et jour plutôt que par micro ? Ajouter une tête sur jetons (max contre moyenne des 64 jetons ; vérifier d'abord quel axe de la grille 16 × 4 est le temps) ?
- Références et téléchargements à décider. Audio FSD50K pour le contrôle d'index : partie d'évaluation (6,26 Go), ou clé d'API Freesound à créer par Léonard ; à défaut, tirs de C3GD à 2–10 m. Détecteur de Katsis et al. (OpenSoundscape 0.5.0 ou 0.6.0) en chaîne à deux étages. Logit Gun de BirdNET 3.0.1. Deux ou trois fichiers de 24 h de Nouabalé-Ndoki (≈ 1,3 Go chacun). Calcul des logits Perch sur les jeux externes, et insertion à rapports signal sur bruit fixés.
- Objectif de charge : FA_max = (A − V)/(7 × M). Faut-il compter 10 s par alarme (règle d'A. blanci) ou 15 s ? Combien de micros sont actifs par semaine ? La diffusion des lieux et dates de tirs est à décider avec l'ONF.
- Couverture de la base de sondage : faut-il ajouter les enregistrements que Blanci écarte comme étouffés, alors que Gunshot les garde ? Il faudrait d'abord calculer leurs logits.
- Fichiers du détecteur à corriger : dans le README, benchmark.n_boot vaut 1 000 au paragraphe « Coût du clic 2 », mais 10 000 dans la liste des réglages et dans detecteur.yaml. Dans cibles.yaml, Hedley et al. 2022 est cité « à 200 m », puis « 30 tirs par distance de 500 à 900 m ». Hedley est absent de l'état de l'art et des notes : l'y ajouter avec son milieu, ou le marquer « à vérifier ».
- Critiques non retenues ou corrigées, après vérification dans les fichiers. (a) La chasse de jour au Dja est sourcée : notes tirs_conservation.md, section Q5, blog Google Cloud 2020. (b) L'heure de SMA14636 a été corrigée en base le 05/11 par recorder.clock_corrections (n° 210, 1 521 enregistrements) : seuls les clock_off (78, essais de pose) et décembre 2018 restent douteux. (c) Avec la veille et le lendemain, le recompte donne 34 fenêtres et non 33 : Trésor le 10/04/2024 à 5 h 01 est le lendemain de la pose du 09/04. (d) La fenêtre à 110 s n'est pas une fenêtre de bord : la dernière est à 115 s, avec 1 fenêtre de tête ; seule la fenêtre à 0 s est un bord. (e) Le mot « pluie » pose l'étiquette de condition rain, puis le drapeau rain ; ce n'est pas un label rain. (f) Deux critiques se disputaient le budget (strate de désaccord, recensement de J1) : P1, J3 et J4 ont été réduits pour les financer.

### Pluie

- Égouttement : positif `pluie` avec l'attribut `egout` (proposé, car la séparation d'avec la pluie faible n'est pas reproductible ; écart au README, qui en fait un faux ami), ou faux ami comme dans le README ? Dans ce second cas, il faut un critère compté (impacts par 5 s, régularité de leur espacement), `custom_egouttement` (négatif dur) et une double écoute de ce couple.
- Micro mouillé sans pluie audible : `pluie_uncertain` avec l'attribut `mouille`, écarté de l'apprentissage jusqu'à la mesure sur la strate E (proposé), ou positif comme le demande le README (« est alors de la pluie ») ? La règle précédente, qui regardait l'enregistrement précédent du même micro, est abandonnée : il est hors de la file et hors de l'unité.
- Rumeur continue sans impact (averse lointaine) : `pluie_uncertain` avec l'attribut `rumeur` (proposé) ? Si tu veux compter la pluie « sur le site » et pas seulement au micro, il faut un attribut de distance séparé de l'intensité.
- Qualités en mots (`forte`, `moderee`, `faible`, `egout`, `indecis`, `rumeur`, `mouille`, admis par `QUALITY_PATTERN`), ou lettres ? Les médailles A/B/C du poste disent la clarté du chant d'A. blanci.
- Intensité définie par la pluie seule (séparabilité et densité des impacts, voile dans 0,6–1,2 kHz sur la piste encodée), et plus par ce qu'elle masque : d'accord ? Les seuils seraient fixés sur les 20 premiers enregistrements.
- Où annoter la première file : copie des ≈ 150 enregistrements tirés, strate E comprise (≈ 3,5 Go), dans `detecteurs/Rain/audio/onf_pluie_v1/<site>/<micro>/` (proposé), ou `paths.raw` sur tout le disque via `detecteurs/Rain/local.yaml` ? Le disque mêle au moins trois arborescences, aucune au format `<jeu>/<site>/<micro>`.
- `recorder.recording_id` de Rain, à fixer avant le premier inventaire (irréversible) : `name` (recommandé : mêmes identifiants que Blanci, les logits et `ordre.csv` ; les annotations suivent quand on passe des copies au disque ; sûr sur ce corpus d'après le n° 211) ou `path` (défaut du README, sûr pour de futurs AudioMoth) ?
- Allocation F 4, O 12, G 8, C 12, P3 12, P2 22, P1 44, P0 30, E 6, avec des couples (micro, jour) comme unité de tirage à la place de (site, jour) : d'accord ? Cette allocation sera revue après la simulation sur le préfixe.
- Strate C (chœurs) : la définir par le score de Blanciperch V0 calculé sur les embeddings Perch du préfixe (proposé : un seul cadre, pas de recouvrement), ou par les positifs d'A. blanci du jeu de test v1 réécoutés pour la pluie (π connu, mais deux cadres qui se recouvrent) ?
- Script de tirage : étendre `scripts/tirs_pluie_kwata/tirer_files.py` (strates d'enregistrements, couples, π₁ = L/N, `prob_tirage` dans `tirage.csv` seulement, sortie dans `detecteurs/Rain/`), ou écrire un nouveau script ? Tel quel, le script contredit le plan, met `prob_tirage` dans `candidats.csv` et écrit par défaut dans `annotations/files_ecoute/` de Blanci.
- Plancher du score : q10 de `Rain` par micro et par mois ou relevé (proposé), plutôt que la médiane ? Et `Rain` brut, `Rain − Stream` et le maximum des rangs restent-ils les candidats à comparer après la file 1 ?
- Tirer les 150 d'un coup et répartir chaque strate au hasard entre deux vagues, sans complément dans la file 1 (proposé, pour garder des π exacts), puis une file 2 tirée hors de la file 1, qui contiendrait le jeu de confirmation gelé ?
- Évaluation : écrire un script à part (poids 1/π, plis par site, bootstrap stratifié), et marquer toute sortie du clic 2 « développement, non repondéré » ? La tête opposée à hardRain est-elle bien fixée d'avance, la logistique sur Perch 2.0 ?
- Plis : un site tenu à l'écart par pli, avec les scores hors pli mis bout à bout (proposé ; code à écrire), la partition v1 d'A. blanci (RNRT seul, une semaine), ou les plis par micro du pipeline, en les signalant comme optimistes ?
- Accord : qui réannote les positifs et douteux de la vague 1 plus 10 négatifs (Élodie ? Benoît ?) ? Faut-il coder la comparaison des qualités (tableau croisé, kappa pondéré), que `kit blanci agreement` ne fait pas ? Quel seuil d'accord sur la présence pour le go ?
- Étiquettes ajoutées : le code (`dataset.interval_labels`) fait de `custom_…` des négatifs durs, alors que le README de Rain et la docstring d'`etiquettes.py` disent « ignorées par l'entraînement ». Faut-il corriger la documentation, ou le code (les ajouter à `EXCLUDED_LABELS`) ?
- Masquer dans le poste de Rain la classe hors cibles `rain` (« pluie (classe rain, hors cibles) ») ? Cochée pour un extrait, elle crée des négatifs étiquetés `rain` (changement de code).
- Étendre `inputs/externes.py` pour importer une colonne de qualité ? Aujourd'hui, les intensités d'une base reçue sont perdues, et la règle « B si pluie » (DECISIONS n° 5, l. 464) appartenait à l'ancien import, retiré le 01/12 (n° 219).
- Kaw SMA14079, piste 0 sourde du 23/05 au 23/07/2024 (n° 215, décision en attente) : pour Rain, encoder ces enregistrements sur la piste saine, ou les garder en strate F, écoutés sur la piste encodée avec l'autre piste notée en commentaire ?
- hardRain : paquet R d'origine (R à installer) ou réimplémentation en Python validée d'abord sur les données de Mendeley ?
- Faut-il demander la pluie journalière de Météo-France aux stations proches des sites, et récupérer les capteurs d'humidité de 2023, pour une validation externe ?
- Pendant l'écoute de ces 150 enregistrements, noter aussi les tirs et le kwata (une seule écoute pour trois détecteurs, mais trois bases), ou garder une écoute dédiée à la pluie ?
- Le README de Rain donne `benchmark.n_boot: 1000` dans le paragraphe « Coût du clic 2 », mais 10 000 ailleurs, comme `detecteur.yaml` : corriger le README ?
- Ajouter à `documentation/biblio/biblio.md` les références de méthode citées ici, qui n'y sont pas : Horvitz & Thompson 1952, Rogan & Gladen 1978, Kish 1965, Neyman 1934, Särndal, Swensson & Wretman 1992, Cohen 1968 ?
- Critiques non retenues telles quelles : (1) « Trésor B contredit DECISIONS l. 48 (Trésor C/D) ». Je garde « Trésor B » : le n° 196, plus récent, nomme les stations Trésor A et B (et Kaw C et D), et le dossier du micro SMA13496 s'appelle « SMA13496 B ». C'est la l. 48 qui semble périmée, puisqu'elle dit aussi Kaw A/B : faut-il la corriger ? (2) « CDR en décembre 2025 a le logit moyen le plus haut de l'échantillon » : c'est le deuxième (4,72), après mai 2024 (5,17) ; l'argument du micro mouillé tient quand même. (3) Le comptage des couples de E par (site, jour) ne se pose plus, puisque l'unité de tirage devient (micro, jour).

### Kwata

- Base d'annotation, commune aux trois cibles : voie B (copie réduite de la base de Blanci comme base de Kwata, script de copie à coder), voie C (inventaire de l'audio ONF dans Kwata par liens de dossiers, un par micro) ou voie A (poste de Blanci avec custom_kwata, déconseillée) ?
- Conditions avant le tirage : autorises-tu le téléchargement des 3 observations iNaturalist de Guyane et des 2 enregistrements Macaulay de Voltzberg, licence vérifiée pour chacun, pour l'oreille et le contrôle du logit, jamais pour le test ? Et le seuil de jugement : si aucune fenêtre de ces enregistrements ne dépasse 1,70 (q99 du corpus), on ne tire pas sur ce logit ?
- Peut-on écouter d'abord les deux enregistrements de Kaw commentés « singes !! » (SMA15429, 10/11/2024 à 6 h) et « singe » (SMA14079, 16/11/2023 à 6 h 30) pour identifier le primate, puis leur calculer les logits s'ils ne sont pas dans le préfixe ?
- Deuxième écoute à l'aveugle, par quelqu'un qui n'a pas lu le protocole, de tous les kwata, kwata_chorus et kwata_uncertain et de 20 % des négatifs de K1 à K3 : qui la fait ? Un agent de terrain de l'ONF qui connaît les primates de Guyane, l'association Kwata ?
- Pour la première file, kwata et kwata_chorus sont réservés au hennissement, et tout autre cri attribué à Ateles passe en kwata_uncertain, avec le type en commentaire : d'accord ?
- Lecture du critère : j'ai retenu « au moins trois modulations comptées une à une » (monte, descend, monte = 3 modulations, 2 changements de sens), lecture littérale de « three or more frequency modulations (rises and falls) ». La relecture proposait « au moins trois changements de sens », plus strict, qui n'est pas le texte cité. Laquelle préfères-tu, sachant qu'elle sera validée sur les références ?
- kwata_chorus défini par deux contours de hennissement qui se chevauchent dans le temps ; un échange sans chevauchement reste kwata, avec « échange » en commentaire : d'accord ?
- Le délai de réponse « 0,44 à 3,30 s » de cibles.yaml (commentaire de ioi_range_s) et du README vaut exactement 1,87 ± 1,43 s : c'est probablement la moyenne ± un écart-type, et non une étendue. Corriger ces deux fichiers (je ne les ai pas modifiés) ?
- Code à écrire dans tirer_files.py avant le tirage : réunir les extraits qui se recouvrent dans un même enregistrement, fusionner les plans K et G en une seule file sans doublon, avec une colonne plans et la π de l'union, retirer prob_tirage de candidats.csv (le poste ne le lit pas), ajouter point à tirage.csv. Je le code ?
- Variante d'unité : prendre l'enregistrement comme unité (strates sur le maximum de ses fenêtres, écoute de sa meilleure fenêtre ± 2,5 s), qui garde une π exacte et suit le « Wilson en enregistrements » du §6, au lieu de la fenêtre avec extraits réunis ? Elle demande de redéfinir les strates en enregistrements.
- Site : j'ai abandonné la coupure Mataroni / autres sites, puisque le motif par site suit surtout le fond (Spearman −0,87 avec Rain sur 10 sites). Coder une colonne de groupe pour une petite strate S « haut de chaque site » (2 extraits par site), ou garder ce point pour une deuxième file, avec un score corrigé de l'eau ?
- Tirer maintenant ou attendre la fin du calcul des logits ? Le journal donne 25 000 enregistrements (23,3 %) le 04/12 à 5 h 33, et « reste 1 j 9 h ». Sur le corpus entier, K1 compterait environ 260 fenêtres.
- Règle de décision : arrêt si 0 kwata en K1 et K2 ; suite si au moins 5 fenêtres confirmées sur au moins 3 couples site × jour ; entre les deux, deuxième file de 70 extraits en K1 et K2 sur le corpus entier. D'accord ? Quelle précision minimale jugerais-tu utile ? Les risques sont donnés pour 1, 3, 5 et 10 %.
- Budget de 150 extraits accepté, en renonçant à estimer le rappel, la prévalence et l'AP, quel que soit le résultat de K4 et K5 ?
- Faux amis : faut-il réserver false_friend aux sons qui ressemblent au hennissement ou qu'on a d'abord pris pour un kwata, et tracer custom_hurleur, custom_capucin (au niveau du genre, après écoute de références) et custom_voix ?
- Pluie obligatoire dans chaque extrait, avec son intensité en commentaire (pluie faible / pluie forte) : d'accord ?
- A. blanci entendu par hasard pendant l'écoute du kwata : le noter en custom_blanci dans la base de Kwata, jamais reversé dans celle de Blanci, ou ne pas le noter ?
- Relevé 3 de Mataroni (06 au 13/01/2026) : peut-on demander à l'ONF le carnet de terrain (présence de l'équipe, jours, heures, chiens) et les coordonnées des points SYL08, SYL09, SYL11, GI02 et GI03 ? Le 07/01 à 8 h 00, trois micros ont un score haut à la même seconde, avec Human_voice au-dessus du q99 sur SYL08.
- Base de sondage : elle exclut les enregistrements étouffés (drapeaux de Blanci), que detecteur.yaml de Kwata veut garder. Faut-il calculer leurs logits pour une strate à part, avec sa propre π, afin de trancher la question muffled ?
- Kwata : quel jeu tenu à l'écart avant toute tête (un site entier, un relevé entier) ? Et faut-il grouper les folds par site × relevé ou site × jour plutôt que par micro, comme le dit le README (écart à coder) ?
- Six enregistrements datés de décembre 2018 dans kwata_mois.csv : faut-il vérifier leur horloge et les exclure des métriques par mois en attendant ?
- README de Kwata : benchmark.n_boot vaut 10 000 à la ligne 20 (et dans detecteur.yaml) mais 1 000 dans le paragraphe « Coût du clic 2 » (ligne 53). Corriger la ligne 53 ?
- La référence Chapman, Chapman & Lefebvre (cris d'alarme d'Ateles), vue seulement par son titre, ne figure dans aucune note du dépôt. Faut-il l'ajouter à kwata_ateles.md avec son URL, ou la laisser marquée « non sourcé » ?
- Critiques que je n'ai pas suivies telles quelles, après vérification. (1) La relecture datait la dernière ligne du journal des logits du 04/12 à 3 h 09 (17 800 enregistrements) ; le journal va jusqu'à 5 h 33 (25 000). J'ai gardé la recommandation de vérifier que le calcul tourne. (2) Fisher : 3 sur 20 contre 0 sur 40 suffit déjà (p ≈ 0,03), pas besoin de 5 sur 20 ; j'ai donné les seuils pour G1 contre K1 ∪ K2. (3) Les 40 premières fenêtres viennent de 26 enregistrements et 22 moments (et non 25 et 21), et 11 fenêtres du top 50 viennent des deux moments de 8 h à Mataroni (et non 12). (4) L'heure de SMA14636 en avril 2024 a été corrigée au n° 210 : je n'en ai pas fait un argument. (5) Sur un fichier à 48 kHz, la fenêtre du spectrogramme va de 21 à 171 ms (viewer.fftSize), et non de 10,7 à 171 ms. (6) Restreindre kwata au hennissement n'est pas un écart avec le README, qui ne règle que le hennissement.
