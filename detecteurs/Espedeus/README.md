# Espedeus : Pristimantis espedeus

Détecteur de Pristimantis espedeus, grenouille des massifs moyennement élevés de Guyane (200 à 700 m), qui chante au crépuscule et à l'aube, surtout en début de saison des pluies (Fouquet et al. 2013). Tous les réglages sont des réglages de départ, chacun avec sa source dans `cibles.yaml` et `detecteur.yaml` : à revoir sur les premières annotations.

## Cible et sources

| Espèce ou taxon | Code | Nom court | Bande | Note | Rythme | Sources | Confiance |
|---|---|---|---|---|---|---|---|
| Pristimantis espedeus | `espedeus` | P. espedeus | 2 550–2 950 Hz (fondamentale ; harmoniques à 5,4 et 8,2 kHz) | notes de 0,019–0,025 s, en grappes de 3 à 5 notes (0,24–0,5 s) | 0,06–0,15 s dans la grappe ; 1,6–5,3 s entre grappes | Fouquet et al. 2013 (trois enregistrements) | moyenne |

Détail, références complètes et divergences tranchées : en commentaire de `cibles.yaml`. Le code se choisit au début : le changer rendrait les étiquettes déjà posées inconnues.

Réglages propres à ce détecteur (`detecteur.yaml`, par-dessus `config/default.yaml`) :

- heure de Guyane, UTC−3 (`recorder.filename_utc_offset_h: -3`) ;
- heures de pic : 5 h–7 h et 17 h–20 h, heure locale (chant vers 5 h 30–6 h 30 et 18 h–19 h, Fouquet et al. 2013, arrondi avec une marge ; le soir commence à 17 h parce qu'un son public commence à 17 h 58 et que le tirage écarte un fichier commencé avant la plage) ;
- courbes d'activité (`activity.reference`) : mois forts janvier–mars, mois creux juillet–octobre (« cesse apparemment en juin » ; novembre et décembre hors des deux listes, car des sons publics y sont datés) ;
- agrégation : au moins 3 fenêtres positives étalées sur 4,5 s (non sourcée : deux grappes au moins) ;
- toutes les têtes comparées (`pipeline.heads: [toutes]`, `benchmark.n_boot: 10000`, ≈ 10 × 2M/α pour Holm sur M = 25) ; seule la logistique est entraînée et score (`pipeline.score_heads`, défaut), à compléter par la meilleure du benchmark.

## Fiche de démarrage

État au 01/01/2027 : aucun enregistrement ni annotation dans ce projet. Tout ce qui suit vient de la littérature ou de sons fabriqués. Cette espèce est un *Pristimantis*, pas un *Anomaloglossus* comme les trois autres grenouilles sans données : elle chante au crépuscule et à l'aube, sur les troncs.

### Ce qu'on sait du chant

Une grappe de 0,33 s (0,24 à 0,5 s) de 4 notes le plus souvent (3 à 5), chaque note durant 0,02 s (0,019 à 0,025 s), avec 0,09 s entre les notes (0,066 à 0,124 s) et 3,21 s entre les grappes (1,58 à 5,29 s). La fréquence dominante est la fondamentale, 2,7 kHz (2,68 à 2,84 kHz), avec des harmoniques vers 5,4 et 8,2 kHz. Ces mesures viennent de trois enregistrements, sans température ([Fouquet et al. 2013](https://zenodo.org/record/5621966)).

**À ne pas confondre avec** : P. inguinalis, une seule note vers 3 kHz toutes les 3 à 5 s ; une espèce non nommée (« P. sp. 1 »), des grappes de 7 à 10 notes vers 4 kHz (même source).

### Où et quand la chercher

**Plan de pose** : une [feuille d'une page](../../scripts/plan_suivi_grenouilles/feuilles/P_espedeus.md) à emporter, et [l'étude](../../scripts/plan_suivi_grenouilles/RAPPORT.md) qui la justifie. Ses chances d'entendre l'espèce reposent sur un suivi publié : ce projet n'a encore aucun son de l'espèce.

**À lire aussi** : le [guide d'écoute des grenouilles voisines](../../documentation/guides-ecoute/grenouilles/guide.md) (dessins de synthèse, aucun son réel), [ouvrir un projet, le premier jour](../../documentation/demarrer-un-projet.md), [chercher un son avec quelques exemples](../../documentation/nouvelle-cible.md), [les espèces que les encodeurs connaissent déjà](../../documentation/faune-connue-des-encodeurs.md) et [l'essai des templates](../../scripts/temoin_templates/RAPPORT.md), dont une partie sur des chants de synthèse.

Forêt entre 200 et 700 m, sur les massifs qui dépassent 400 m ; neuf populations connues à la description, séparées par les basses terres. Les mâles chantent la tête en bas sur les troncs, entre 0,5 et 2 m de haut, seulement au crépuscule et à l'aube : vers 18 h–19 h et 5 h 30–6 h 30. Le chant est le plus intense de janvier à mars, puis décline et semble cesser en juin (même source).

**Deux écarts avec les sons publics** : sur cinq, un est daté de novembre et deux de décembre, hors de la saison forte ; et l'un des deux de décembre commence à 17 h 58. Le chant reprend donc avant janvier. Ne pas traiter novembre comme un mois sans chant, et enregistrer dès 17 h 30.

**Un plan de pose déjà essayé** : [Courtois et al. 2016](https://www.cambridge.org/core/journals/oryx/article/taking-the-lead-on-climate-change-modelling-and-monitoring-the-fate-of-an-amazonian-frog/8BB9E432BCC20CCB82AEB546025F233C) ont suivi l'espèce sur 35 points d'écoute, de 130 à 330 m d'altitude, en quatre sessions de trois jours entre janvier et juin 2013, de 5 h à 7 h et de 17 h 30 à 19 h 30. Là où elle était présente, de janvier à avril, un seul soir d'enregistrement la détectait avec une chance de 0,88, et un seul matin avec une chance de 0,71 ; en juin, cette chance tombait presque à zéro. Il faut donc poser les micros de janvier à avril. Deux soirs suffisent alors pour dépasser 0,95 (1 − 0,12 × 0,12 = 0,99 si les soirs sont indépendants) ; avec les seuls matins, il en faut trois (calcul de nous). L'article parle de deux « recording sessions », mais son calcul part de la chance d'un soir, et non d'une session de trois jours. Elle était presque absente à 130 m et presque partout au-dessus de 280 m. À l'oreille, les auteurs estiment qu'un mâle s'entend à 15 m au plus ; cette valeur vient de leurs comptages à pied, et la portée de l'enregistreur n'est pas donnée. Limites : une seule étude, une seule saison. Chiffres relus dans le texte de l'article le 01/01/2027 : chaque point y compte 24 passages (4 sessions, 3 jours, soir et matin), et la chance vaut pour un passage ; on ne sait pas si 0,88 porte sur les 2 h du soir ou sur le quart d'heure le plus favorable.

### Ce qu'il faut réunir

L'unité qui compte est le **point d'écoute**, pas l'enregistrement : cent extraits d'un même micro font entendre les mêmes individus et le même fond sonore.

- **Pour commencer** : cinq points d'écoute où l'espèce a été entendue, et autant de points voisins écoutés sans l'entendre. Cinq est le nombre de groupes de la validation croisée du kit : avec moins, chaque groupe n'a pas son point positif. Viser une dizaine d'enregistrements positifs par point, pris à des jours différents (ordre de grandeur choisi, pas une norme).
- **Pour mesurer** : tenir d'autres points à l'écart. La précision du résultat dépend de leur nombre : 8 points retrouvés sur 10 donnent un rappel compris entre 49 % et 94 % (intervalle de Wilson à 95 %), et 16 sur 20 entre 58 % et 92 %.
- **Une absence ne se prouve pas par le silence** : n'avoir rien trouvé sur 30 points laisse possible une présence sur un point sur dix (règle de trois, 3/30), et seulement si l'espèce chante et s'entend à chaque fois.

### Quels sons publics demander

Recherche du 01/01/2027 dans le catalogue [GBIF](https://api.gbif.org/v1/occurrence/search?scientificName=Pristimantis%20espedeus&mediaType=Sound) ; rien n'a été téléchargé ni écouté. Cinq enregistrements, tous de Guyane :

- **Xeno-canto** : [XC1008706](https://xeno-canto.org/1008706) (novembre 2020, animal vu, CC BY-NC-SA 4.0) ;
- **iNaturalist** : observations [112552084](https://www.inaturalist.org/observations/112552084) (avril 2022, CC BY 4.0) et [276090963](https://www.inaturalist.org/observations/276090963) (avril 2025, CC BY-NC 4.0) ;
- **Institut Humboldt**, collection sonore : IAvH-CSA-18706 et [IAvH-CSA-18707](https://www.gbif.org/occurrence/4979103979) (décembre 2014, même soir et même lieu, donc un seul point d'écoute, CC BY-NC 4.0) ;
- **Auteurs de la description** : les trois enregistrements mesurés ([doi.org/10.11646/zootaxa.3750.5.8](https://doi.org/10.11646/zootaxa.3750.5.8)). Demander l'accord écrit pour entraîner un détecteur.

Les licences « NC » interdisent l'usage commercial ; toutes demandent de citer l'auteur. **Limite** : Perch 2.0 a une classe pour cette espèce, sans doute apprise sur une partie de ces sons. Ils servent à régler la bande et le rythme, jamais à juger Perch.

### Ce que les encodeurs connaissent

Perch 2.0 a une classe « Pristimantis espedeus », et aussi P. inguinalis, P. chiastonotus, P. gutturalis et P. zeuctotylus, ses voisins de Guyane. BirdNET 3.0 a aussi l'espèce, mais apprise sur moins de 3 minutes de son (0,046 h, taxonomie officielle lue le 01/01/2027, qui ne précise pas la version 3.0.1). BirdNET 2.4 n'a aucun Pristimantis. Une classe présente permet de **classer** des enregistrements à écouter, pas de dire que l'espèce est là : une fois l'audio inventorié, `uv run python scripts/lancer.py espedeus perch_v2 logit` donne ce score (bloc `modeles_fondation` de `cibles.yaml` ; commande pas encore essayée sur de vrais sons de ce projet).

### Essai des réglages sur des chants inventés

Sur des chants de synthèse 20 dB au-dessus du bruit, les réglages trouvent 30 enregistrements sur 30 (intervalle de Wilson à 95 % : 89 à 100 %), et aucun de ceux des cinq autres chants essayés ni du bruit seul. Les notes de 0,02 s se séparent donc bien malgré le lissage de 0,01 s, dans ces conditions propres. À 5 dB, 7 sur 20 sont trouvés ; avec une forte réverbération, 9 sur 20. Si notes et silences s'allongent d'un facteur deux pour 10 °C de moins (hypothèse, aucune mesure sur cette espèce), 3 °C de moins font tomber à 11 sur 20. P. inguinalis et les autres Pristimantis n'ont pas été essayés. Ces sons sont fabriqués avec les mêmes chiffres publiés que les réglages : l'essai trouve des défauts de réglage, il ne mesure aucune détection et ne dit rien du terrain. Pour le refaire : `uv run --no-sync python scripts/grenouilles_sans_annotation/essai_reglages.py confusion` (puis `bruit`, `temperature`, `reverberation`, `pulsation`, `lecture`).

### Première semaine, pas à pas

Commandes à lancer depuis la racine du dépôt. Celles des étapes 2 et 3 ont été essayées le 01/01/2027 sur des sons de synthèse, dans une copie du détecteur Surinamensis rangée hors du dépôt, et celle de l'étape 4 dans une copie de celui-ci, sur une base inventée (cinq micros, sept jours, un enregistrement par heure) ; les suivantes demandent de vraies annotations et ne l'ont pas été.

1. **Jour 1, demander et ranger.** Écrire aux sources ci-dessus. Ranger ce qui arrive dans `audio/<jeu>/<site>/<micro>/`, avec un dossier par provenance. Régler l'heure des enregistreurs dans `detecteur.yaml` (`recorder.filename_tz_h`) avant la suite.
2. **Jour 1, inventaire.** `uv run kit espedeus pipeline inventaire`, puis lire `data/reports/inventaire.md` : nombre de points, heures couvertes, fichiers écartés et pourquoi.
3. **Jour 2, débuts de notes.** `uv run kit espedeus onsets`. Regarder si les notes viennent par grappes de 3 à 5, à 0,06–0,15 s l'une de l'autre : une note isolée n'est pas cette espèce.
4. **Jour 2, file d'écoute au hasard, aux heures de chant.** `uv run kit espedeus candidates --random 20 --name semaine1` : vingt enregistrements tirés sans regarder aucun score, parmi ceux qui commencent aux heures de `peak_hours_local` (5 h–7 h et 17 h–20 h). Le poste fait écouter chacun en entier, jusqu'à 5 minutes. Cette file permet d'estimer une fréquence de présence **à ces heures-là**, pas sur la journée. Ne pas prendre ici `--entiers`, qui tire à toutes les heures : avec des enregistreurs qui tournent jour et nuit, deux ou trois écoutes sur vingt seulement tomberaient aux heures de chant, et une semaine sans rien entendre ne dirait rien de l'espèce. Un fichier qui commence avant 17 h ou dont l'heure est inconnue n'est pas tiré : programmer des fichiers courts (quelques minutes), de 17 h 30 à 19 h 30 et de 5 h à 7 h. Avec des enregistreurs qui tournent sans arrêt, une partie des fichiers tirés entre 17 h et 17 h 30 tombera avant le chant.
5. **Jours 3 et 4, écouter.** `uv run kit espedeus annotate`. Tracer chaque note nette, choisir l'étiquette « douteux » au moindre doute, et faire confirmer les premiers positifs par une personne qui connaît l'espèce.
6. **Jour 5, corriger les réglages.** `uv run kit espedeus check-grid`, puis comparer les notes tracées aux bornes de `cibles.yaml` (bande, durée, intervalle). La température n'est pas publiée pour cette espèce : la noter à chaque enregistrement.
7. **Ensuite seulement** : `uv run kit espedeus pipeline encodage tetes`, quand les positifs viennent d'au moins cinq points d'écoute. Avant, les têtes n'ont rien à apprendre de fiable.

## Ce qu'il faut déposer, et où

**L'audio** dans `audio/`, un dossier par jeu (campagne, relevé, partenaire) : `audio/<jeu>/<site>/<micro>/*.wav` (ou `.flac`, `audio.suffixes`). Les sous-dossiers plus profonds sont lus et rattachés à ce site et à ce micro. Arborescences plus courtes, avec repli : `audio/<jeu>/<site>/*.wav` (micro lu dans l'en-tête GUANO d'un Song Meter ou le préfixe du nom de fichier, sinon le site) ; `audio/<jeu>/*.wav` (site = jeu). Un fichier posé directement dans `audio/` n'appartient à aucun jeu : il n'est pas inventorié et le rapport le signale. Dossiers et fichiers cachés ignorés ; rien n'est jamais écrit dans `audio/`.

- L'identifiant d'un enregistrement est son chemin sous `audio/` (`recorder.recording_id: path`, sûr pour les AudioMoth, dont les noms `AAAAMMJJ_HHMMSS` se répètent d'une carte à l'autre) : ne plus déplacer ni renommer un fichier après le premier inventaire, ses annotations et ses embeddings ne le suivraient pas. Une copie de la même carte SD dans un autre jeu est reconnue comme doublon.
- Heure : Guyane, UTC−3 (`recorder.filename_utc_offset_h: -3`). Un enregistreur réglé en UTC (AudioMoth, réglage recommandé) demande `recorder.filename_tz_h: 0` dans `detecteur.yaml`, **avant** le premier inventaire ; une erreur se voit au drapeau `clock_off` du rapport.

**Les bases annotées** dans `annotations_recues/` (sous-dossiers permis), importées par le clic 1 après l'inventaire de l'audio (`kit/inputs/externes.py`). Noms de colonnes lus sans tenir compte de la casse, des accents, des unités entre parenthèses ni des tirets bas :

- table de sélection Raven (`.txt` ou `.tsv`, tabulations) : `Begin Time (s)`, `End Time (s)`, l'étiquette (`Species`, `Annotation`, `Label`, `espece`, `code`…), le fichier (`Begin Path` ou `Begin File` ; à défaut, le nom de la table `<audio>.Table.1.selections.txt`), et s'ils y sont `Low Freq (Hz)`, `High Freq (Hz)`, `File Offset (s)` (sélection dans une suite de fichiers) et `Channel` ; les lignes répétées par vue (forme d'onde, spectrogramme) comptent une fois ;
- CSV (séparateur `,` ou `;`, virgule décimale acceptée) : `fichier` (ou `file`, `path`…), `debut` (ou `start`, `begin`), `fin` (ou `end`), `label` (ou `espece`, `species`), et `fmin`, `fmax` facultatifs.

Le fichier audio se retrouve par son nom sans extension ; si plusieurs enregistrements portent ce nom (AudioMoth), les dossiers donnés (chemin complet de Raven) les départagent, sinon les lignes sont comptées « ambiguës » et non importées. Étiquettes reconnues : le code de la cible, son espèce, son nom court, ses `synonymes` (casse, accents et ponctuation ignorés), les étiquettes d'intervalle du poste (`<code>_chorus`, `<code>_uncertain`, `false_friend`, `custom_…`), et les correspondances de `annotations.correspondances` dans `detecteur.yaml` (étiquette reçue → code de cible, étiquette du poste, `custom_<nom>` pour un négatif nommé, ou étiquette hors cibles du schéma comme `background`). Une cible notée douteuse (« ? », « douteux », « cf. ») devient `<code>_uncertain`, écartée. Une étiquette inconnue est rangée en `inconnu_<nom>`, écartée de l'apprentissage (ni positive ni négative) et comptée dans le bilan de l'import : l'ajouter aux correspondances puis renommer la table pour la réimporter.

- Par défaut, chaque fichier audio annoté est supposé annoté **en entier** : ce qui n'y est pas tracé devient du fond (`background`). Pour des tables qui ne relèvent pas tout, importer en extraits partiels (`kit <dossier> import-annotations --partiel`). Un enregistrement déjà écouté dans le poste n'est jamais recouvert d'un extrait entier.
- L'import est idempotent : relancer le clic 1 ne réimporte pas une table déjà lue. Une table modifiée sous le même nom n'est pas relue : la renommer.

## Les cinq clics

Chaque lanceur existe en `.cmd` (Windows, double-clic) et en `.command` (macOS, double-clic dans le Finder ; Linux, depuis un terminal). Il retrouve seul ce dossier et la racine du dépôt, lance `uv run --project <dépôt> kit <ce dossier> …`, affiche le code de sortie, « Terminé » ou « Échec », et attend une touche. Il faut [uv](https://docs.astral.sh/uv/getting-started/installation/) ; le premier lancement installe l'environnement du dépôt (plusieurs Go). Tout ce qu'ils produisent va sous `data/` de ce dossier.

| Clic | Commande | Ce qu'il fait | Ce qu'il produit |
|---|---|---|---|
| `1_inventaire_qc` | `pipeline inventaire` | inventaire de chaque jeu de `audio/` (`pipeline.ingest: auto`), import de `annotations_recues/`, contrôles de qualité (`qc.checks`), drapeaux, rapport d'inventaire | la base `data/db/detecteur.sqlite` ; sous `data/reports/`, le rapport d'inventaire (ce qui est gardé, écarté et pourquoi, annotations par cible) et les fichiers d'erreurs, doublons et conflits de chaque jeu |
| `2_encodage_tetes` | `pipeline encodage tetes` | encodage des enregistrements gardés par chaque encodeur de `pipeline.encoders` (Perch 2.0, BirdNET 2.4, BirdNET 3.0 final, AudioProtoPNet : embeddings seulement), sur les seuls enregistrements annotés (`pipeline.encode: annotated`, défaut : seules leurs fenêtres écoutées servent, n° 231 ; le clic 3 encode le reste) ou sur tout le corpus (`all`), relancé s'il plante (abandon quand les échecs rapides d'affilée, de moins de 10 min chacun, dépassent `pipeline.retries` ; un essai plus long remet le compte à zéro), machine tenue éveillée ; puis benchmark des têtes de `pipeline.heads` (folds groupés par micro) avec la meilleure et la façon de la déployer, et entraînement des têtes de `pipeline.score_heads`, avec leur seuil | `data/embeddings/` (un stock par encodeur), `data/models/` (têtes), sous `data/reports/` le benchmark des têtes et les seuils |
| `3_scores` | `pipeline scores` | encodage du reste du corpus (si `encode: annotated`), puis scores du corpus par les têtes de `pipeline.score_heads` (logistique par défaut), décisions par enregistrement (`aggregate`), activité | scores et décisions dans la base ; points et courbes d'activité sous `data/reports/` |
| `4_annoter` | `annotate` | poste d'annotation de ce détecteur dans le navigateur (port 8501, ou celui du projet s'il est pris : deux détecteurs s'ouvrent en même temps) ; il faut la base, donc le clic 1 d'abord | le projet d'annotation `annotations/` de ce dossier (voir plus bas) et les annotations dans la base |
| `5_visualiser` | `pipeline visualisation` | tableau de bord du détecteur dans le navigateur (aussi `kit <détecteur> tableau`) : encodeurs comparés, têtes, coût et stocks, licences, logits | rien : lecture seule |

Ordre d'une première fois : déposer l'audio (et les bases annotées s'il y en a), clic 1, lire le rapport d'inventaire, annoter (clic 4), relancer le clic 1 si de nouvelles bases annotées arrivent, puis clic 2 (il faut des annotations positives sur plusieurs micros), puis clic 3.

**Coût du clic 2.** L'encodage se compte en heures : sur le PC du stage, environ 21 fenêtres/s pour Perch 2.0 sur le processeur (`config/default.yaml`) et 30 à 35 pour BirdNET 3.0 sur le processeur graphique Intel, soit environ 2 h pour Perch 2.0 et 2 h pour BirdNET 3.0 par 100 h d'audio ; BirdNET 2.4 et AudioProtoPNet ne sont pas mesurés ici (AudioProtoPNet est beaucoup plus lent sans OpenVINO : environ 10 fois d'après `config/default.yaml`, option `openvino` de `encoders.models.audioprotopnet`) ; `pipeline.encode: annotated` (le défaut) va bien plus vite pour comparer les têtes ; le clic 3 encode ensuite le reste du corpus. Les têtes : ce détecteur les compare **toutes** (`pipeline.heads: [toutes]`, 26 têtes, `benchmark.n_boot: 10000` pour la correction de Holm) ; la plupart s'apprennent en secondes ou en minutes, mais `mlp` (environ 1 h 30 par apprentissage avec sa grille) et `gradient_boosting` (environ 21 min) sont chères : `detecteur.yaml` donne la ligne qui les retire. Les poids des encodeurs sont communs à tous les détecteurs : les ranger une fois pour toutes par `paths.weights` dans `config/machine.yaml` (modèle `config/machine.example.yaml`), sinon ils vont sous `data/models/` de chaque détecteur.

**Le projet d'annotation** (`annotations/`, créé par le poste) : au premier lancement, l'en-tête `annotations/entete/entete.json`, tiré des cibles ; `etiquettes.json` au premier changement d'étiquette ; `files_ecoute/` avec la première file ; `annotateurs.txt` ; `a_envoyer/`, la copie de qui annote, à envoyer par mail. Tout se committe avec le détecteur, sauf `a_envoyer/`. Limite : une fois `etiquettes.json` écrit, une cible ajoutée plus tard à `cibles.yaml` n'y entre plus d'office (l'ajouter au crayon ✎ du poste).

## Les contrôles de qualité, et comment les changer

Contrôles calculés (`qc.checks` dans `detecteur.yaml`) : `silent` (fichier muet), `muffled` (son étouffé : énergie au-dessus de 2 kHz trop faible, suivie micro par micro), `duration_off` (durée anormale, seulement si `qc.expected_duration_s` donne la durée du programme : vide ici, programme inconnu), `off_campaign` (hors des dates d'un relevé, seulement si `qc.surveys` déclare les relevés ou si `qc.campaign_gap_days` est donné : vide ici, il n'écarte rien), `clock_off` (heure du nom de fichier contre heure de l'en-tête : une remarque). Un contrôle retiré de la liste ne pose plus son drapeau. Les drapeaux de `qc.exclude` écartent un enregistrement de l'encodage, de l'entraînement et des scores ; les autres sont des remarques du rapport.

Retenus pour ce détecteur : `qc.checks: [silent, muffled, duration_off, off_campaign, clock_off]` ; `qc.exclude: [muffled, silent, duration_off, off_campaign]`. `muffled` (son étouffé) **écarte** les enregistrements : la note de la cible est au-dessus de la coupure de 2 kHz du rapport « étouffé » (`qc.muffled_hf_hz`), un micro étouffé la perd.

Pour changer : modifier `qc.checks` ou `qc.exclude` dans `detecteur.yaml` (un nom mal écrit est refusé, avec la liste des noms possibles), puis relancer le clic 1 (drapeaux recalculés), puis le clic 2 (un enregistrement qui n'est plus écarté s'encode alors). Pour un essai sans toucher au fichier : `kit <dossier> qc --controles …` (contrôles de ce passage, à la place de `qc.checks`). Les seuils du son étouffé sont calibrés sur les Song Meter de l'ONF (A. blanci) : à revoir sur un autre enregistreur.

## Limites

- Trois enregistrements ; les heures et la saison viennent d'une description, pas d'un suivi. Des notes de 0,02 s se séparent bien sur des chants de synthèse peu bruités, beaucoup moins à 5 dB ou avec une forte réverbération : à vérifier sur de vrais sons avec `kit espedeus onsets` avant d'utiliser le rythme. Faux amis (même source) : P. inguinalis (une note vers 3 kHz toutes les 3–5 s), Pristimantis sp. 1 (grappes de 7–10 notes vers 4 kHz) ; P. chiastonotus, P. zeuctotylus et P. gutturalis, syntopiques, n'ont pas été comparés.
- Réglages de départ : bande, durées et agrégation sont à vérifier sur les premières annotations (`kit <dossier> onsets`, `check-grid`, notebooks d'exploration) ; le seuil des débuts de notes (`onset_k_mad`) n'est sourcé pour aucune cible.

## Ce qui n'est jamais committé

`audio/` et `annotations_recues/` (données de terrain ; seuls leurs `LISEZMOI.md` sont suivis), `data/` (base, embeddings, têtes, rapports), `local.yaml` (réglages de la machine pour ce détecteur), `annotations/a_envoyer/`. Le reste du dossier (`cibles.yaml`, `detecteur.yaml`, les lanceurs, ce README, les réglages du projet d'annotation) se committe ; les annotations, la partition et les files d'écoute, qui situent l'espèce, sont ignorées par `.gitignore` et se gardent dans un dépôt privé.
