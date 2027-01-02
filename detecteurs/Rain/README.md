# Rain : la pluie

Détecteur de la pluie, pour l'analyse phénologique des grenouilles : la pluie déclenche les chœurs (montagne de Kaw : dix épisodes de reproduction explosive tous prédits par la pluie des 24 à 72 h précédentes, Ulloa et al. 2019) et masque environ 3 dB de détectabilité (Rouch et al. 2025). Taxon non biologique. Sources : `documentation/biblio/etat-de-l-art-coups-de-feu-pluie-kwata.md`, section 2. Tous les réglages sont des réglages de départ, chacun avec sa source dans `cibles.yaml` et `detecteur.yaml` : à revoir sur les premières annotations.

## Cible et sources

| Espèce ou taxon | Code | Nom court | Bande | Note | Rythme | Sources | Confiance |
|---|---|---|---|---|---|---|---|
| pluie | `pluie` | pluie | 600–5 600 Hz (bandes 0,6–1,2 et 4,4–5,6 kHz de hardRain) | sans objet | sans objet | Metcalf et al. 2020 (hardRain) ; Bedoya et al. 2017 | moyenne |

Détail, références complètes et divergences tranchées : en commentaire de `cibles.yaml`. Le code se choisit au début : le changer rendrait les étiquettes déjà posées inconnues.

Réglages propres à ce détecteur (`detecteur.yaml`, par-dessus `config/default.yaml`) :

- heure de Guyane, UTC−3 (`recorder.filename_utc_offset_h: -3`) ;
- agrégation : au moins 5 fenêtres positives étalées sur 10 s, soit environ 15 s de pluie (l'unité des fichiers de hardRain ; règle non sourcée) ;
- fusion avec le traitement du signal coupée (`signal_processing.position: []`) : ni notes ni rythme ;
- étiquette reçue « rain » lue comme `pluie` (`annotations.correspondances`) ;
- heures de pic : toute la journée (aucun cycle journalier sourcé) ; pas de `activity.reference` (saisons de Météo-France en commentaire de `detecteur.yaml`) ;
- toutes les têtes comparées (`pipeline.heads: [toutes]`, `benchmark.n_boot: 10000`, ≈ 10 × 2M/α pour Holm sur M = 25) ; seule la logistique est entraînée et score (`pipeline.score_heads`, défaut), à compléter par la meilleure du benchmark.

## La pluie se note à côté du son, elle n'écarte rien

Étude du 01/01/2027 ([`scripts/signal_pluie/RAPPORT.md`](../../scripts/signal_pluie/RAPPORT.md), décision n° 300, à relire par Léonard). Aucun son de Guyane n'y a été écouté pour la pluie.

- **Aucun filtre.** La règle fixée d'avance demandait de trouver au moins 80 % de la pluie en perdant au plus 5 % des autres sons partout : aucune méthode ne la tient. Un seuil réglé sur un enregistreur ne se transporte pas à un autre.
- **Une covariable**, c'est-à-dire un nombre noté à côté de chaque son : la réponse « Rain » de Perch 2.0 si le son est déjà encodé, sinon le niveau sonore entre 0,6 et 1,2 kHz. Ce niveau ne se compare qu'entre enregistreurs du même modèle et du même gain.
- **Pourquoi 0,6–1,2 kHz et pas 4,4–5,6 kHz** : sur deux sites d'Amazonie équipés d'un pluviomètre (6 308 et 3 027 fichiers, environ 4 % de pluie), l'AP du niveau grave est de 0,71 et 0,73, celle du niveau aigu de 0,14 et 0,04 (hasard : 0,04). Le niveau grave trouve 89 et 88 % de la pluie en prenant à tort 5 % des fichiers secs, avec un seuil réglé sur le site lui-même. Porté sur un autre enregistreur de l'étude, le même seuil trouve de 77 à 95 % de la pluie et prend de 2 à 23 % des fichiers secs. Les jeux d'Europe et d'Alaska disent l'inverse : la bande aiguë y est la meilleure.
- **hardRain** (Metcalf et al. 2020), réécrit d'après sa description, retrouve les chiffres de ses auteurs sur leurs données quand **les quatre mesures** atteignent leur seuil (100,0 et 99,9 % d'exactitude équilibrée au seuil « min »), mais pas au second seuil publié, « Q2 » (55,6 et 56,5 % pour 69,36 et 71,31 % publiés) : la règle est déduite, le code des auteurs n'a pas été lu. Sur trois jeux publics tenus à l'écart (2 924 fichiers, 1 153 de pluie), son AP est de 0,66, contre 0,69 pour la réponse « Rain » de Perch et 0,74 pour une logistique sur Perch (hasard : 0,33) ; l'écart entre les deux premiers n'est pas établi, et hardRain monte à 0,71 si l'on ne passe pas ses rapports signal sur bruit en décibels.
- **Un seuil « il pleut » pour la Guyane se règle sur place**, après l'écoute de la file `pluie_perch_v1`.
- **L'égouttement après l'averse compte comme pluie**, avec la qualité « egout », parce qu'aucune étude ne dit comment le séparer à l'oreille d'une pluie faible (`documentation/tirs-pluie-kwata/protocole.md`, décision n° 302, **à confirmer par Léonard**). `scripts/tirs_pluie_kwata/estimer.py --cible pluie --sans-qualite egout` refait les chiffres sans lui.
- **On annonce « pluie entendue au point d'écoute », pas des millimètres** (décision n° 304) : un enregistreur sous les arbres n'est pas un pluviomètre.

## Guide d'écoute et autres études de janvier 2027

- [Guide d'écoute de la pluie](../../documentation/guides-ecoute/pluie/guide.md), deux pages à lire avant la file `pluie_perch_v1`.
- [Quel seuil ?](../../scripts/seuils_projets/RAPPORT.md) Le réglage en service signale 85 extraits de 5 s sur 100 en Guyane ; proposition : partir du temps d'écoute qu'on accepte, en attendant la file.
- [Banc encodeurs × têtes](../../scripts/banc_projets/PROTOCOLE.md) : le protocole, écrit avant tout résultat ; les résultats n'y sont pas encore.
- [Fiche des modèles de pluie](../../documentation/modeles/projets/Rain.md) : à quoi chacun peut servir, et ses limites.
- [Un nombre « pluie » à côté de chaque son](../../scripts/covariable_pluie/README.md), et [ce qu'il dit des scores](../../scripts/covariable_pluie/RAPPORT.md) des détecteurs.
- [Une tête qui part de Perch](../../scripts/tete_partant_de_perch/RAPPORT.md) : ce que gagnent quelques sons du lieu.
- [Perch ou BirdNET pour un premier tri](../../scripts/sorties_birdnet/RAPPORT.md).
- [Notes et enregistreurs](../../scripts/robustesse_enregistreur/RAPPORT.md) : ce que changent un autre appareil, un autre volume ou des aigus coupés.
- [Étiquettes douteuses](../../scripts/erreurs_projets/RAPPORT.md) des jeux publics, à réécouter.
- [Les cent premières écoutes](../../scripts/ecoute_guidee/RAPPORT.md) d'un projet neuf : lesquelles choisir.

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

## Jeux importés

Sur le PC du stage, ce détecteur ne lit pas `audio/` ni `data/` de ce dossier : son `local.yaml` (non versionné) pose une `paths.root` absolue, `F:/data/detecteurs/Rain/`, sous laquelle sont l'audio, la base, les stocks, les rapports et les têtes. L'audio y est celui de jeux annotés publics (8 050 enregistrements), rangés par `scripts/tirs_pluie_kwata/preparer_jeux.py --projet Rain` (lien dur, nom refait, table `annotations_recues/<jeu>.csv`, provenance) ; jeux retenus, licences et règles : `documentation/tirs-pluie-kwata/jeux-importes.md`. Sur une autre machine : télécharger les jeux sous `data/external/` (le `SOURCE.md` de chacun), relancer ce script avec `--appliquer`, puis le clic 1. Comparaison des encodeurs et des concurrents : `documentation/tirs-pluie-kwata/comparaison/Rain.md`.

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

Retenus pour ce détecteur : `qc.checks: [silent, muffled, duration_off, off_campaign, clock_off]` ; `qc.exclude: [silent, duration_off, off_campaign]`. `muffled` (son étouffé) est **calculé mais n'écarte rien** (retiré de `qc.exclude`) : une des deux bandes de la pluie (0,6–1,2 kHz) est sous la coupure de 2 kHz, et de l'eau sur le micro peut elle-même faire un épisode « étouffé », qui est alors de la pluie (demande de Léonard). Le drapeau reste dans le rapport d'inventaire, et un enregistreur à deux micros lit l'autre piste quand une seule est étouffée.

Pour changer : modifier `qc.checks` ou `qc.exclude` dans `detecteur.yaml` (un nom mal écrit est refusé, avec la liste des noms possibles), puis relancer le clic 1 (drapeaux recalculés), puis le clic 2 (un enregistrement qui n'est plus écarté s'encode alors). Pour un essai sans toucher au fichier : `kit <dossier> qc --controles …` (contrôles de ce passage, à la place de `qc.checks`). Les seuils du son étouffé sont calibrés sur les Song Meter de l'ONF (A. blanci) : à revoir sur un autre enregistreur.

## Limites

- **Doublon de sens `rain` / `pluie`.** Le code de la cible est `pluie`, car `rain` est déjà une étiquette hors cibles (la classe « pluie » du poste) et un drapeau d'écoute. Dans le poste, la cible `pluie` passe en premier et la classe `rain` reste connue sous un autre nom (`annotation/workbench.meaning_duplicates` renvoie `{"rain": "pluie"}`) : pour ce détecteur, toujours répondre avec la cible. Le drapeau d'écoute `rain` ne doit jamais entrer dans `qc.exclude` : il écarterait les positifs.
- La bande gardée (l'enveloppe des deux bandes de hardRain) recouvre celle d'A. blanci et d'A. surinamensis ; les bandes informatives de la pluie changent d'un site à l'autre (6–8 kHz en Australie, 0,2–0,5 kHz sur des sites amazoniens). hardRain vise la pluie forte : la pluie faible se confond avec le fond. Faux amis : chœurs de cigales et d'insectes, ruisseau, vent. L'égouttement après l'averse n'en est plus un : il compte comme pluie, avec sa qualité à part (à confirmer par Léonard).
- Réglages de départ : bande, durées et agrégation sont à vérifier sur les premières annotations (`kit <dossier> onsets`, `check-grid`, notebooks d'exploration) ; le seuil des débuts de notes (`onset_k_mad`) n'est sourcé pour aucune cible.

## Ce qui n'est jamais committé

`audio/` et `annotations_recues/` (données de terrain ; seuls leurs `LISEZMOI.md` sont suivis), `data/` (base, embeddings, têtes, rapports), `local.yaml` (réglages de la machine pour ce détecteur), `annotations/a_envoyer/`. Le reste du dossier (`cibles.yaml`, `detecteur.yaml`, les lanceurs, ce README, les réglages du projet d'annotation) se committe ; les annotations, la partition et les files d'écoute, qui situent les enregistrements, sont ignorées par `.gitignore` et se gardent dans un dépôt privé.
