# Surinamensis : Anomaloglossus surinamensis

Détecteur d'Anomaloglossus surinamensis, petite grenouille diurne des têtes de criques du Suriname et de Guyane (pas à l'est de l'Approuague ; Fouquet, Vidal & Dewynter 2019). Tous les réglages sont des réglages de départ, chacun avec sa source dans `cibles.yaml` et `detecteur.yaml` : à revoir sur les premières annotations.

## Cible et sources

| Espèce ou taxon | Code | Nom court | Bande | Note | Rythme | Sources | Confiance |
|---|---|---|---|---|---|---|---|
| Anomaloglossus surinamensis | `surinamensis` | A. surinamensis | 4 450–5 450 Hz | 0,028–0,037 s, une note tonale | 0,37–0,86 s entre notes (environ 100 notes/min en moyenne, 70–150 aux bornes ; les 50–100 attribuées à Fouquet et al. 2015 n'ont pas été retrouvées) | Fouquet et al. 2018 (n = 20) ; Fouquet et al. 2015 | moyenne |

Détail, références complètes et divergences tranchées : en commentaire de `cibles.yaml`. Le code se choisit au début : le changer rendrait les étiquettes déjà posées inconnues.

Réglages propres à ce détecteur (`detecteur.yaml`, par-dessus `config/default.yaml`) :

- heure de Guyane, UTC−3 (`recorder.filename_utc_offset_h: -3`) ;
- agrégation : au moins 3 fenêtres positives étalées sur 5 s (non sourcée : 4 à 8 notes en 5 s d'après Fouquet et al. 2015, 6 à 13 d'après les intervalles de Fouquet et al. 2018 ; la règle tient dans les deux cas), sinon l'enregistrement est « suspect » ;
- heures de pic : toute la journée (aucune heure de chant publiée) ;
- toutes les têtes comparées (`pipeline.heads: [toutes]`, `benchmark.n_boot: 10000`, ≈ 10 × 2M/α pour Holm sur M = 25) ; seule la logistique est entraînée et score (`pipeline.score_heads`, défaut), à compléter par la meilleure du benchmark.

## Fiche de démarrage

État au 01/01/2027 : aucun enregistrement ni annotation dans ce projet. Tout ce qui suit vient de la littérature ou de sons fabriqués.

### Ce qu'on sait du chant

Une note brève et pure (« tonale »), de 0,032 s en moyenne (0,028 à 0,037 s), répétée toutes les 0,573 s en moyenne (0,372 à 0,825 s), vers 4,89 kHz (4,55 à 5,35 kHz), n = 20 sans que l'unité (individus ou notes) soit dite (Fouquet et al. 2018, valeurs relues dans les [descriptions d'A. blanci](https://zenodo.org/records/5987733) et d'[A. dewynteri](https://zenodo.org/records/5987735), qui les citent ; l'article complet n'a pas été relu). À cette cadence, on compte environ 100 notes par minute. Les 50 à 100 notes par minute attribuées à Fouquet et al. 2015 n'ont pas pu être revérifiées. Aucune différence nette de chant n'est signalée d'une population à l'autre ([Fouquet, Vidal & Dewynter 2019](https://zenodo.org/records/3729324), d'après Vacher et al. 2017).

**À ne pas confondre avec** : A. blanci a la même hauteur, mais une note trois fois plus longue (0,094 s) et deux fois et demie plus espacée (1,414 s). Les auteurs ne connaissent pas de lieu où les deux vivent ensemble. A. baeobatrachus, plus répandue, chante en trilles rapides (16 notes par seconde, 5,39 kHz ; [Fouquet et al. 2019](https://zenodo.org/records/3717697), n = 9). A. dewynteri partage un massif avec A. surinamensis, mais pas les mêmes criques, et chante plus grave (3,5 kHz).

### Où et quand la chercher

**Plan de pose** : une [feuille d'une page](../../scripts/plan_suivi_grenouilles/feuilles/A_surinamensis.md) à emporter, et [l'étude](../../scripts/plan_suivi_grenouilles/RAPPORT.md) qui la justifie. Ses chances d'entendre l'espèce reposent sur des hypothèses : ce projet n'a encore aucun son de l'espèce.

**À lire aussi** : le [guide d'écoute des grenouilles voisines](../../documentation/guides-ecoute/grenouilles/guide.md) (dessins de synthèse, aucun son réel), [ouvrir un projet, le premier jour](../../documentation/demarrer-un-projet.md), [chercher un son avec quelques exemples](../../documentation/nouvelle-cible.md), [les espèces que les encodeurs connaissent déjà](../../documentation/faune-connue-des-encodeurs.md) et [l'essai des templates](../../scripts/temoin_templates/RAPPORT.md), dont une partie sur des chants de synthèse.

Têtes de criques en forêt, au Suriname et en Guyane à l'ouest de l'Approuague ; l'espèce n'est pas connue à l'est de ce fleuve (Fouquet, Vidal & Dewynter 2019). Aucune étude publiée trouvée ne donne ses heures ni sa saison de chant. Les quatre sons publics ont été pris entre 13 h et 16 h, en janvier, avril et mai : cela prouve qu'elle chante l'après-midi, pas qu'elle se tait le matin. Enregistrer donc toute la journée, de 5 h à 19 h.

### Ce qu'il faut réunir

L'unité qui compte est le **point d'écoute**, pas l'enregistrement : cent extraits d'un même micro font entendre les mêmes individus et le même fond sonore.

- **Pour commencer** : cinq points d'écoute où l'espèce a été entendue, et autant de points voisins écoutés sans l'entendre. Cinq est le nombre de groupes de la validation croisée du kit : avec moins, chaque groupe n'a pas son point positif. Viser une dizaine d'enregistrements positifs par point, pris à des jours différents (ordre de grandeur choisi, pas une norme).
- **Pour mesurer** : tenir d'autres points à l'écart. La précision du résultat dépend de leur nombre : 8 points retrouvés sur 10 donnent un rappel compris entre 49 % et 94 % (intervalle de Wilson à 95 %), et 16 sur 20 entre 58 % et 92 %.
- **Une absence ne se prouve pas par le silence** : n'avoir rien trouvé sur 30 points laisse possible une présence sur un point sur dix (règle de trois, 3/30), et seulement si l'espèce chante et s'entend à chaque fois.

### Quels sons publics demander

Recherche du 01/01/2027 dans le catalogue [GBIF](https://api.gbif.org/v1/occurrence/search?scientificName=Anomaloglossus%20surinamensis&mediaType=Sound) ; rien n'a été téléchargé ni écouté.

- **Xeno-canto, quatre enregistrements** : [XC928969](https://xeno-canto.org/928969), [XC928968](https://xeno-canto.org/928968) et [XC890540](https://xeno-canto.org/890540) (Guyane, 2023-2024, licence CC BY-NC-SA 4.0 : pas d'usage commercial, partage à l'identique, auteur cité) ; [XC882673](https://xeno-canto.org/882673) (Suriname, 1975, CC BY 4.0), déposé à l'origine sous le nom « Colostethus degranvillei ». L'animal n'a été vu dans aucun des trois sons de Guyane : les faire confirmer à l'oreille.
- **Auteurs des descriptions** : c'est la voie la plus sûre, car leurs sons ont servi aux mesures publiées. L'article ([doi.org/10.11646/zootaxa.4379.1.1](https://doi.org/10.11646/zootaxa.4379.1.1)) donne l'auteur à qui écrire. Demander le fichier d'origine, la date, l'heure, la température, l'animal vu ou non, et l'accord écrit pour entraîner un détecteur.
- **Limite** : Perch 2.0 a une classe pour cette espèce, sans doute apprise sur ces mêmes sons publics. Ils servent à régler la bande et le rythme, jamais à juger Perch.

### Ce que les encodeurs connaissent

Perch 2.0 a une classe « Anomaloglossus surinamensis » ; BirdNET 2.4 n'a aucun Anomaloglossus. BirdNET 3.0 n'a pas de classe pour elle : sa taxonomie officielle indique 0,078 h de son et ne dit pas pourquoi l'espèce n'a pas été gardée (lue le 01/01/2027 ; elle ne précise pas la version 3.0.1). La durée seule ne l'explique pas : P. espedeus a une classe avec 0,046 h. Une classe présente permet de **classer** des enregistrements à écouter, pas de dire que l'espèce est là : une fois l'audio inventorié, `uv run python scripts/lancer.py surinamensis perch_v2 logit` donne ce score (bloc `modeles_fondation` de `cibles.yaml` ; commande pas encore essayée sur de vrais sons de ce projet).

### Essai des réglages sur des chants inventés

Sur des chants de synthèse 20 dB au-dessus du bruit, les réglages de ce dossier trouvent 30 enregistrements sur 30 (intervalle de Wilson à 95 % : 89 à 100 %), et aucun de ceux des cinq autres chants essayés ni du bruit seul. Ils tiennent jusqu'à 5 dB (20 sur 20) et ne trouvent plus rien à 0 dB. Le point faible est le rythme : si la température allonge ou raccourcit notes et silences d'un facteur deux pour 10 °C (hypothèse, aucune mesure sur cette espèce), 3 °C de moins font tomber à 13 sur 20. Ces sons sont fabriqués avec les mêmes chiffres publiés que les réglages : l'essai trouve des défauts de réglage, il ne mesure aucune détection et ne dit rien du terrain. Pour le refaire : `uv run --no-sync python scripts/grenouilles_sans_annotation/essai_reglages.py confusion` (puis `bruit`, `temperature`, `reverberation`, `pulsation`, `lecture`).

### Première semaine, pas à pas

Commandes à lancer depuis la racine du dépôt. Celles des étapes 2 à 4 ont été essayées le 01/01/2027 sur des sons de synthèse, dans une copie du détecteur Surinamensis rangée hors du dépôt ; les suivantes demandent de vraies annotations et ne l'ont pas été.

1. **Jour 1, demander et ranger.** Écrire aux sources ci-dessus. Ranger ce qui arrive dans `audio/<jeu>/<site>/<micro>/`, avec un dossier par provenance. Régler l'heure des enregistreurs dans `detecteur.yaml` (`recorder.filename_tz_h`) avant la suite.
2. **Jour 1, inventaire.** `uv run kit surinamensis pipeline inventaire`, puis lire `data/reports/inventaire.md` : nombre de points, heures couvertes, fichiers écartés et pourquoi.
3. **Jour 2, débuts de notes.** `uv run kit surinamensis onsets`. Une note trouvée n'est pas une présence : regarder si les intervalles se groupent entre 0,37 et 0,86 s.
4. **Jour 2, file d'écoute au hasard.** `uv run kit surinamensis candidates --entiers 20 --random 0 --name semaine1` : vingt enregistrements à écouter en entier, tirés sans regarder aucun score. C'est la seule file qui permet ensuite d'estimer une fréquence de présence. Si les enregistreurs tournent jour et nuit, environ 8 écoutes sur 20 tombent entre 19 h et 5 h, car le tirage se répartit sur toutes les heures : les programmer de 5 h à 19 h.
5. **Jours 3 et 4, écouter.** `uv run kit surinamensis annotate`. Tracer chaque note nette, choisir l'étiquette « douteux » au moindre doute, et faire confirmer les premiers positifs par une personne qui connaît l'espèce.
6. **Jour 5, corriger les réglages.** `uv run kit surinamensis check-grid`, puis comparer les notes tracées aux bornes de `cibles.yaml` (bande, durée, intervalle). Un intervalle hors de 0,37–0,86 s est probable si la température diffère de celle des mesures publiées : élargir alors `ioi_range_s`.
7. **Ensuite seulement** : `uv run kit surinamensis pipeline encodage tetes`, quand les positifs viennent d'au moins cinq points d'écoute. Avant, les têtes n'ont rien à apprendre de fiable.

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

- Faux ami possible : A. blanci, dans la même bande (note de 0,094 s pulsée, intervalle de 1,41 s), mais aucun lieu commun aux deux espèces n'est connu (Fouquet et al. 2018) ; la pluie monte aussi dans 4,4–5,6 kHz (Metcalf et al. 2020). La description originale (Ouboter & Jairam 2012) n'a pas été lue.
- Réglages de départ : bande, durées et agrégation sont à vérifier sur les premières annotations (`kit <dossier> onsets`, `check-grid`, notebooks d'exploration) ; le seuil des débuts de notes (`onset_k_mad`) n'est sourcé pour aucune cible.

## Ce qui n'est jamais committé

`audio/` et `annotations_recues/` (données de terrain ; seuls leurs `LISEZMOI.md` sont suivis), `data/` (base, embeddings, têtes, rapports), `local.yaml` (réglages de la machine pour ce détecteur), `annotations/a_envoyer/`. Le reste du dossier (`cibles.yaml`, `detecteur.yaml`, les lanceurs, ce README, les réglages du projet d'annotation) se committe ; les annotations, la partition et les files d'écoute, qui situent l'espèce, sont ignorées par `.gitignore` et se gardent dans un dépôt privé.
