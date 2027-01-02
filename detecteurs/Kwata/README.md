# Kwata : Ateles paniscus

Détecteur du kwata (Ateles paniscus, atèle noir de Guyane), primate protégé mais chassé : son abondance baisse avec la pression de chasse (de Thoisy et al. 2009), ce qui le rapproche du détecteur Gunshot. **Aucune mesure acoustique publiée d'A. paniscus** : les réglages viennent du hennissement (« whinny ») d'A. geoffroyi, l'espèce proxy (`documentation/biblio/etat-de-l-art-coups-de-feu-pluie-kwata.md`, section 3). Tous les réglages sont des réglages de départ, chacun avec sa source dans `cibles.yaml` et `detecteur.yaml` : à revoir sur les premières annotations.

## Cible et sources

| Espèce ou taxon | Code | Nom court | Bande | Note | Rythme | Sources | Confiance |
|---|---|---|---|---|---|---|---|
| Ateles paniscus | `kwata` | kwata | 300–5 300 Hz (A. geoffroyi) | 0,4–3,5 s (A. geoffroyi) | pas de rythme (1,87 ± 1,43 s entre deux cris d'un échange) | Ordóñez-Gómez et al. 2019 (566 cris, 35 adultes, A. geoffroyi) | faible |

Détail, références complètes et divergences tranchées : en commentaire de `cibles.yaml`. Le code se choisit au début : le changer rendrait les étiquettes déjà posées inconnues.

Réglages propres à ce détecteur (`detecteur.yaml`, par-dessus `config/default.yaml`) :

- heure de Guyane, UTC−3 (`recorder.filename_utc_offset_h: -3`) ;
- agrégation : au moins 2 fenêtres positives, sans durée minimale (un hennissement de 1 à 3,5 s couvre 2 à 3 fenêtres) ; à passer à 3 si les faux positifs pèsent ;
- grille `w5_kwata` (5 s au pas de 1,5 s) : une grille de contrôle, la seule qui garde entier un cri de 3,5 s, lue par `kit kwata check-grid` ; aucun encodeur ne découpe selon elle. Les encodeurs découpent selon `encoders.overlap` (0,5) : Perch 2.0 et AudioProtoPNet (fenêtres de 5 s au pas de 2,5 s) peuvent couper les cris de plus de 2,5 s, BirdNET 2.4 et 3.0 (fenêtres de 3 s) coupent toujours un cri de 3,5 s. Les garder entiers dans les encodeurs de 5 s demande `encoders: {overlap: 0.7}` dans `detecteur.yaml` (pas de 1,5 s, 1,7 fois plus de fenêtres, stock séparé `<encodeur>@o70`) : non mis, à décider si les cris longs sont mal reconnus ;
- fusion avec le traitement du signal coupée (`signal_processing.position: []`) : pas de rythme, et trop peu de positifs attendus pour des descripteurs ;
- heures de pic : toute la journée (aucun rythme d'émission publié pour A. paniscus ; A. geoffroyi crie à toute heure de la nuit sur un site, Spaan et al. 2025) ;
- toutes les têtes comparées (`pipeline.heads: [toutes]`, `benchmark.n_boot: 10000`, ≈ 10 × 2M/α pour Holm sur M = 25) ; seule la logistique est entraînée et score (`pipeline.score_heads`, défaut), à compléter par la meilleure du benchmark.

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

Sur le PC du stage, ce détecteur ne lit pas `audio/` ni `data/` de ce dossier : son `local.yaml` (non versionné) pose une `paths.root` absolue, `F:/data/detecteurs/Kwata/`, sous laquelle sont l'audio, la base, les stocks, les rapports et les têtes. L'audio y est celui de jeux annotés publics (147 enregistrements), rangés par `scripts/tirs_pluie_kwata/preparer_jeux.py --projet Kwata` (lien dur, nom refait, table `annotations_recues/<jeu>.csv`, provenance) ; jeux retenus, licences et règles : `documentation/tirs-pluie-kwata/jeux-importes.md`. Sur une autre machine : télécharger les jeux sous `data/external/` (le `SOURCE.md` de chacun), relancer ce script avec `--appliquer`, puis le clic 1. Comparaison des encodeurs et des concurrents : `documentation/tirs-pluie-kwata/comparaison/Kwata.md`.

## Ce que les sons publics permettent de dire

Étude du 01/01/2027 ([`scripts/etude_kwata/RAPPORT.md`](../../scripts/etude_kwata/RAPPORT.md), décision n° 301, à relire par Léonard). Un positif est un fichier que sa fiche dit être un atèle (*Ateles*), dernière version de l'étiquette, intervalle encore valable, douteux exclus. Personne du projet n'a réécouté ces sons et aucun ne vient de nos enregistreurs.

- **39 positifs sûrs, et non 43.** Quatre des 43 positifs de la base sont des extraits montés de bandes d'archive déjà présentes, dont trois classées douteuses. Sept seulement sont des *A. paniscus*, dont trois pris en forêt.
- **Les 74 fichiers M4A d'iNaturalist se décodent sans ffmpeg**, avec Windows seul (`scripts/etude_kwata/decoder_m4a.ps1`). On passe alors à 85 positifs et 117 négatifs, 51 points positifs et 12 *A. paniscus*. Ils ne sont pas encore dans la base.
- **La régression logistique apprise sur les atèles de zoo, surtout des *A. geoffroyi* (11 sur 18), ne reconnaît pas le kwata de terrain** : la chance de classer un *A. paniscus* au-dessus d'un autre primate est de 0,53 [0,25 ; 0,78] (pile ou face : 0,50), sur 8 sons, contre 0,91 pour *A. geoffroyi*. Une règle plus simple, essayée après coup, donne 0,68 [0,42 ; 0,89] ou 0,77 [0,45 ; 0,94] selon la façon de réunir les fenêtres : 8 sons de 6 auteurs ne permettent pas de dire si une autre tête ferait mieux. Un chiffre « genre *Ateles* » s'accompagne donc toujours de celui d'*A. paniscus* seul.
- **Les sorties déjà nommées des modèles répondent** : 0,97 [0,84 ; 1,00] pour la classe *A. paniscus* de Perch 2.0 et 0,97 [0,91 ; 1,00] pour celle de BirdNET 3.0.1, sur les mêmes 8 sons. C'est optimiste : les deux modèles ont sans doute appris ces sons. Pour *A. paniscus*, sa propre classe de Perch fait mieux que le maximum des six *Ateles* (0,90) ; celle de BirdNET 3.0.1 peut servir à tirer une seconde file.
- **Confusions à craindre** : capucins, saki (4 points seulement) et, avec Perch, le hurleur.
- **Un témoin par corrélation à comparer aux têtes.** [Passos et al. 2026](https://doi.org/10.1002/ajp.70234) comparent cinq outils sur les hennissements d'*A. geoffroyi* (71 cris de test, autre espèce que le kwata) : une corrélation avec huit templates par type de cri a un rappel et une précision de 0,59, un réseau appris de zéro 0,31 et 0,28. Chaque minute de leur test contient un cri : leur précision est optimiste. Détail : `documentation/biblio/veille-janvier-2027-autres-cibles.md`.
- **Combien il en faut** : 60 positifs de points différents pour un rappel à ± 10 points s'il est de 0,8, et 93 s'il est de 0,5 (intervalle de Wilson) ; viser 93 tant qu'il est inconnu. La prochaine étape est d'écouter la file `kwata_perch_v1` en entier, puis de décider par la règle du protocole (§6) avec `scripts/tirs_pluie_kwata/estimer.py`.

## Autres études de janvier 2027

Jeux publics ou simulations, faites en autonomie, à relire par Léonard.

- [Quel seuil ?](../../scripts/seuils_projets/RAPPORT.md) Le réglage en service signale 99 extraits de 5 s sur 100 en Guyane ; proposition : partir du temps d'écoute qu'on accepte.
- [Cris ajoutés au fond de nos sites](../../scripts/injection_fond_guyane/RAPPORT.md) : Perch retrouve la moitié des sons d'atèles vers 16 dB au-dessus du fond, avec une très grande incertitude.
- [Détecter par templates](../../scripts/temoin_templates/RAPPORT.md) : moins bien que Perch sans entraînement.
- [Banc encodeurs × têtes](../../scripts/banc_projets/PROTOCOLE.md) : le protocole, écrit avant tout résultat ; les résultats n'y sont pas encore.
- [Guide d'écoute du kwata](../../documentation/guides-ecoute/kwata/guide.md), à lire avant la file `kwata_perch_v1`, avec [ce qui trompe Perch dans nos forêts](../../documentation/guides-ecoute/pieges/guide.md).
- [Plan de suivi](../../scripts/plan_suivi_kwata/RAPPORT.md) (simulation) : combien de points d'écoute, de jours et d'écoutes humaines.
- [À quelle distance un cri serait retrouvé](../../scripts/portee_detecteurs/RAPPORT.md) : un ordre de grandeur, sans conclusion pour l'atèle.
- [Fiche des modèles du kwata](../../documentation/modeles/projets/Kwata.md) : à quoi chacun peut servir, et ses limites.
- [Perch ou BirdNET pour un premier tri](../../scripts/sorties_birdnet/RAPPORT.md).
- [Fenêtres qui se chevauchent](../../scripts/fenetres_chevauchantes/RAPPORT.md) : aucun gain montré pour les atèles.
- [Notes et enregistreurs](../../scripts/robustesse_enregistreur/RAPPORT.md) : ce que changent un autre appareil, un autre volume ou des aigus coupés.
- [Étiquettes douteuses](../../scripts/erreurs_projets/RAPPORT.md) des jeux publics, à réécouter.
- [Les cent premières écoutes](../../scripts/ecoute_guidee/RAPPORT.md) d'un projet neuf : lesquelles choisir.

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

Retenus pour ce détecteur : `qc.checks: [silent, muffled, duration_off, off_campaign, clock_off]` ; `qc.exclude: [silent, duration_off, off_campaign]`. `muffled` (son étouffé) est **calculé mais n'écarte rien** (retiré de `qc.exclude`) : le hennissement descend à 0,3 kHz, sous la coupure de 2 kHz, et un micro étouffé l'entend encore. **À revoir** : la recherche du 02/12/2026 recommandait de garder l'exclusion pour l'apprentissage, un micro étouffé perdant les montées aiguës du cri ; compter les cris entendus sur des micros `muffled` et remettre `muffled` dans `qc.exclude` s'ils sont mal reconnus. Le drapeau reste dans le rapport d'inventaire, et un enregistreur à deux micros lit l'autre piste quand une seule est étouffée.

Pour changer : modifier `qc.checks` ou `qc.exclude` dans `detecteur.yaml` (un nom mal écrit est refusé, avec la liste des noms possibles), puis relancer le clic 1 (drapeaux recalculés), puis le clic 2 (un enregistrement qui n'est plus écarté s'encode alors). Pour un essai sans toucher au fichier : `kit <dossier> qc --controles …` (contrôles de ce passage, à la place de `qc.checks`). Les seuils du son étouffé sont calibrés sur les Song Meter de l'ONF (A. blanci) : à revoir sur un autre enregistreur.

## Limites

- Transposer A. geoffroyi au kwata est une hypothèse. Très peu de sons publics d'A. paniscus : 12 avec les M4A, dont 8 de terrain par 6 auteurs (section « Ce que les sons publics permettent de dire »). En déploiement, environ 5 % des alertes du détecteur d'A. geoffroyi de Lawson et al. 2023 étaient justes, et le classifieur BirdNET essayé sur A. fusciceps au Chocó donnait aussi beaucoup de fausses alertes (figshare 31437241) : prévoir l'écoute de chaque positif. 591 hennissements ont demandé 600 h d'écoute à Osa (Rizos et al. 2021) ; ils seront plus rares là où l'on chasse. Faux amis supposés : Alouatta, Sapajus, Saimiri, oiseaux à cris modulés, sifflets humains. Perch 2.0 et BirdNET+ V3.0 ont une sortie `Ateles paniscus`. Perch 2.0 : logits de la cible par `uv run python scripts/lancer.py kwata perch_v2 logit` (bloc `modeles_fondation` de `cibles.yaml`), hors des cinq clics, qui n'en gardent que les embeddings ; BirdNET 3.0.1 : quatre sorties *Ateles* (A. belzebuth, A. chamek, A. geoffroyi, A. paniscus ; indices 1104 à 1107), pas encore d'extracteur pour `scripts/lancer.py` ; `scripts/etude_kwata/encoder.py birdnet` les a lues pour l'étude.
- Réglages de départ : bande, durées et agrégation sont à vérifier sur les premières annotations (`kit <dossier> onsets`, `check-grid`, notebooks d'exploration) ; le seuil des débuts de notes (`onset_k_mad`) n'est sourcé pour aucune cible.

## Ce qui n'est jamais committé

`audio/` et `annotations_recues/` (données de terrain ; seuls leurs `LISEZMOI.md` sont suivis), `data/` (base, embeddings, têtes, rapports), `local.yaml` (réglages de la machine pour ce détecteur), `annotations/a_envoyer/`. Le reste du dossier (`cibles.yaml`, `detecteur.yaml`, les lanceurs, ce README, les réglages du projet d'annotation) se committe ; les annotations, la partition et les files d'écoute, qui situent l'espèce, sont ignorées par `.gitignore` et se gardent dans un dépôt privé.
