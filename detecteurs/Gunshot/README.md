# Gunshot : coups de feu

Détecteur des coups de feu (fusil, carabine), pour l'analyse de la chasse. Taxon non biologique : la cible est un événement, pas une espèce. Sources : `documentation/biblio/etat-de-l-art-coups-de-feu-pluie-kwata.md`, section 1 ; aucun détecteur de tirs n'a été publié ni évalué en Guyane. Tous les réglages sont des réglages de départ, chacun avec sa source dans `cibles.yaml` et `detecteur.yaml` : à revoir sur les premières annotations.

## Cible et sources

| Espèce ou taxon | Code | Nom court | Bande | Note | Rythme | Sources | Confiance |
|---|---|---|---|---|---|---|---|
| coup de feu (fusil, carabine) | `coup_de_feu` | coup de feu | 250–2 000 Hz | impulsion de 0,3–2,5 ms et sa queue : 0,1–1,5 s | aucun | Hedley et al. 2022 ; Katsis et al. 2022 ; Prince et al. 2019 ; Dobbins et al. 2020 | moyenne |

Détail, références complètes et divergences tranchées : en commentaire de `cibles.yaml`. Le code se choisit au début : le changer rendrait les étiquettes déjà posées inconnues.

Réglages propres à ce détecteur (`detecteur.yaml`, par-dessus `config/default.yaml`) :

- heure de Guyane, UTC−3 (`recorder.filename_utc_offset_h: -3`) ;
- **une fenêtre suffit** : agrégation à 1 fenêtre positive, sans durée minimale (une impulsion tient dans une ou deux fenêtres ; exiger plus ne garderait que les rafales) ;
- fusion avec le traitement du signal coupée (`signal_processing.position: []`) : pas de rythme, et la persistance jugerait « isolé » ce qui est justement la cible ; l'essai du 01/01/2027 confirme ce choix (section suivante) ;
- seulement des sons de fond écoutés comme négatifs (n° 231) ; leur volume compte : au Belize, 597 tirs pour 28 195 sons de fond donnent une précision de 0,85, 600 sons de fond 0,05 (Katsis et al. 2022) ;
- étiquettes reçues « gunshot », « gun » et « tir » lues comme `coup_de_feu` (`annotations.correspondances`) ;
- heures de pic : toute la journée (braconnage nocturne au Belize et à Korup, rien de publié pour la Guyane) ;
- toutes les têtes comparées (`pipeline.heads: [toutes]`, `benchmark.n_boot: 10000`, ≈ 10 × 2M/α pour Holm sur M = 25) ; seule la logistique est entraînée et score (`pipeline.score_heads`, défaut), à compléter par la meilleure du benchmark.

## Traitement du signal : essayé, non retenu

Étude du 01/01/2027 ([`scripts/signal_tirs/RAPPORT.md`](../../scripts/signal_tirs/RAPPORT.md), décision n° 299, à relire par Léonard). Méthode : 11 452 fichiers de quatre jeux publics, dont 1 088 avec un tir (une seule écoute par fichier, encore valable), 539 unités de tirage, dont 474 jours du Belize et seulement deux séances de tir en savane, un jeu tenu à l'écart à la fois ; précision moyenne (AP) calculée dans chaque jeu puis moyennée.

- **La référence reste la sortie « coup de feu » de Perch 2.0, sans entraînement** : AP de 0,77, contre 0,58 pour une logistique sur ses embeddings avec le réglage du kit (0,74 si la régularisation se choisit en écartant des jeux entiers, toujours sans dépasser Perch : [étude](../../scripts/tete_partant_de_perch/RAPPORT.md)), 0,47 pour sept mesures du son apprises ensemble, 0,69 pour la meilleure mesure seule (la double fenêtre) et 0,14 au hasard.
- **Ajouter ces mesures à Perch ne montre aucun gain**, dans aucune des trois fusions prévues d'avance.
- **Pas de premier tri par le signal non plus** : en laissant passer la moitié des sons sans tir, il ne retrouve que 85 % des tirs du Belize et 70 % des extraits de tirs de la savane, contre 99 % et 100 % pour Perch.
- **À rouvrir** si les écoutes de nos sites montrent que Perch rate des tirs forts et secs : à Albufera, une simple double fenêtre (20 ms comparées aux 500 ms d'avant) fait mieux que lui, 0,91 contre 0,55.
- **Limites** : quatre jeux, aucun de Guyane ; au Belize, les sons sans tir ont été choisis par un détecteur d'énergie, ce qui défavorise le signal. La précision de Perch sur nos sites n'est pas connue : elle viendra de l'écoute de la file `coup_de_feu_perch_v1`, estimée par `scripts/tirs_pluie_kwata/estimer.py` (décision n° 302).

## Autres études de janvier 2027

Jeux publics ou simulations, faites en autonomie, à relire par Léonard.

- [Quel seuil ?](../../scripts/seuils_projets/RAPPORT.md) Le réglage en service signale 96 extraits de 5 s sur 100 en Guyane ; règle retenue (n° 311) : un budget d'écoute, les 100 extraits de 15 s les mieux notés de chaque lot, soit 25 minutes de son et environ 1 h 45 de travail à une minute par extrait. Le nombre 0,14 proposé pour `detecteur.yaml` n'est qu'un garde-fou contre un modèle qui signale tout.
- [Tirs ajoutés au fond de nos sites](../../scripts/injection_fond_guyane/RAPPORT.md) : à une fausse alarme par heure, Perch retrouve la moitié des tirs à 25 dB au-dessus du fond, et à 16 dB si l'on accepte d'écouter dix fois plus.
- [Combien d'enregistreurs et de semaines](../../scripts/plan_suivi_tirs/RAPPORT.md) pour suivre la chasse (simulation), à 500 m comme à 1,2 km de portée, avec les piles, les cartes et le temps d'écoute.
- [Détecter par templates](../../scripts/temoin_templates/RAPPORT.md) : moins bien que Perch sans entraînement.
- [Banc encodeurs × têtes](../../scripts/banc_projets/PROTOCOLE.md) : le protocole, écrit avant tout résultat ; les résultats n'y sont pas encore.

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

Sur le PC du stage, ce détecteur ne lit pas `audio/` ni `data/` de ce dossier : son `local.yaml` (non versionné) pose une `paths.root` absolue, `F:/data/detecteurs/Gunshot/`, sous laquelle sont l'audio, la base, les stocks, les rapports et les têtes. L'audio y est celui de jeux annotés publics (11 487 enregistrements), rangés par `scripts/tirs_pluie_kwata/preparer_jeux.py --projet Gunshot` (lien dur, nom refait, table `annotations_recues/<jeu>.csv`, provenance) ; jeux retenus, licences et règles : `documentation/tirs-pluie-kwata/jeux-importes.md`. Au 01/01/2027, la base garde les anciens points de Savane, où le même tir peut être des deux côtés d'un pli : ne pas citer sa validation croisée par point (0,95 publié, 0,74 une fois les points corrigés). Sur une autre machine : télécharger les jeux sous `data/external/` (le `SOURCE.md` de chacun), relancer ce script avec `--appliquer`, puis le clic 1. Comparaison des encodeurs et des concurrents : `documentation/tirs-pluie-kwata/comparaison/Gunshot.md`.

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

Retenus pour ce détecteur : `qc.checks: [silent, muffled, duration_off, off_campaign, clock_off]` ; `qc.exclude: [silent, duration_off, off_campaign]`. `muffled` (son étouffé) est **calculé mais n'écarte rien** (retiré de `qc.exclude`) : à distance, l'énergie d'un tir est sous 1,5–2 kHz (pics de 370 à 1 642 Hz à 200 m, Hedley et al. 2022 ; les détecteurs forestiers publiés dont nous connaissons les réglages n'utilisent rien au-dessus de 2 kHz), et un micro « étouffé » l'entend encore (demande de Léonard). Le drapeau reste dans le rapport d'inventaire, et un enregistreur à deux micros lit l'autre piste quand une seule est étouffée.

Pour changer : modifier `qc.checks` ou `qc.exclude` dans `detecteur.yaml` (un nom mal écrit est refusé, avec la liste des noms possibles), puis relancer le clic 1 (drapeaux recalculés), puis le clic 2 (un enregistrement qui n'est plus écarté s'encode alors). Pour un essai sans toucher au fichier : `kit <dossier> qc --controles …` (contrôles de ce passage, à la place de `qc.checks`). Les seuils du son étouffé sont calibrés sur les Song Meter de l'ONF (A. blanci) : à revoir sur un autre enregistreur.

## Guides et études

- [Guide d'écoute des tirs](../../documentation/guides-ecoute/tirs/guide.md), puis [ce qui trompe Perch dans nos forêts](../../documentation/guides-ecoute/pieges/guide.md), à lire avant la file d'écoute.
- [Plan de suivi](../../scripts/plan_suivi_tirs/RAPPORT.md) (simulation) : combien de points d'écoute et de semaines, selon la portée.
- [Portée des détecteurs](../../scripts/portee_detecteurs/RAPPORT.md) : un ordre de grandeur calculé, à mesurer sur le terrain.
- [Fiche des modèles de tirs](../../documentation/modeles/projets/Gunshot.md) : à quoi chacun peut servir, et ses limites.
- [Budget d'écoute plutôt qu'un seuil](../../scripts/seuils_projets/RAPPORT.md).
- [Compter les tirs entre plusieurs micros](../../scripts/tirs_entre_micros/RAPPORT.md).
- [Notes et enregistreurs](../../scripts/robustesse_enregistreur/RAPPORT.md) et [fenêtres qui se chevauchent](../../scripts/fenetres_chevauchantes/RAPPORT.md).
- [Les cent premières écoutes](../../scripts/ecoute_guidee/RAPPORT.md) d'un projet neuf : lesquelles choisir.

## Limites

- Les scores s'effondrent hors du site d'apprentissage : précision 0,85 en validation au Belize, 0,57 sur un site à plus de 60 km (35 alertes ; Katsis et al. 2022). Portée fiable d'environ 500 m, 0,8 à 1,5 km au mieux dans les études publiées, jamais mesurée pour nos enregistreurs, et un tir est 20 dB plus fort dans l'axe du canon que derrière le tireur. Faux amis : branches qui cassent, chutes d'arbres, coups sourds, tambourinage de pics, gouttes, insectes contre le micro, voix, tonnerre, feux d'artifice. L'effet d'un tir proche sur le rapport « étouffé » n'est pas mesuré.
- Réglages de départ : bande, durées et agrégation sont à vérifier sur les premières annotations (`kit <dossier> onsets`, `check-grid`, notebooks d'exploration) ; le seuil des débuts de notes (`onset_k_mad`) n'est sourcé pour aucune cible.

## Ce qui n'est jamais committé

`audio/` et `annotations_recues/` (données de terrain ; seuls leurs `LISEZMOI.md` sont suivis), `data/` (base, embeddings, têtes, rapports), `local.yaml` (réglages de la machine pour ce détecteur), `annotations/a_envoyer/`. Le reste du dossier (`cibles.yaml`, `detecteur.yaml`, les lanceurs, ce README, les réglages du projet d'annotation) se committe ; les annotations, la partition et les files d'écoute, qui situent les enregistrements, sont ignorées par `.gitignore` et se gardent dans un dépôt privé.
