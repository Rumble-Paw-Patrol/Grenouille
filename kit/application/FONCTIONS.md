# `kit/application/` : le code fonction par fonction

Fiche ouverte le 07/12/2026 avec la page Projets, complétée le 24/12/2026 avec les pages des étapes et les calculs (DECISIONS n° 225). Pour savoir si elle est périmée : `git diff --stat <commit> -- kit/application`.

L'application est le prototype Streamlit de l'application de bureau : la chaîne d'un détecteur page par page, chaque choix montré avant tout calcul, validé, puis écrit dans le `detecteur.yaml` du projet (`core/reglages.py`). Les calculs sont ceux des lanceurs (`kit <projet> pipeline <étape>`), dans un processus à part qu'on suit et qu'on arrête depuis la page.

| Fichier | Rôle |
|---|---|
| [`__main__.py`](__main__.py) | le superviseur, `python -m kit.application` : lance Streamlit sur le dernier projet et le relance quand on en change |
| [`projets.py`](projets.py) | les projets de `detecteurs/`, le dernier ouvert, la création, la relance ; rien qui lise des cibles |
| [`etapes.py`](etapes.py) | la navigation, les messages d'une page à la suivante, la page Projets |
| [`pages.py`](pages.py) | les pages des six étapes du projet ouvert, le suivi du calcul |
| [`donnees.py`](donnees.py) | ce que ces pages lisent et écrivent, sans Streamlit |
| [`calculs.py`](calculs.py) | un calcul dans son propre processus : lancer, suivre, arrêter |
| [`refaire.py`](refaire.py) | `python -m kit.application.refaire <dossier>` : l'inventaire refait, fichiers déjà lus compris |
| [`app.py`](app.py) | le script Streamlit : configuration de page, habillage du poste, navigation |
| [`__init__.py`](__init__.py) | une docstring, aucun code |

## La chaîne

Lecture : `a → b` veut dire « `a` appelle `b` ».

- **Lancement** : `Application.cmd` (Windows) ou `Application.command` (macOS, Linux), à la racine du dépôt, lancent `uv run --project <dépôt> python -m kit.application` → `__main__.main` → `projets.last_project` ; `core/ports.reserved` ; `supervise` → `server_command`, `server_env` (→ `annotation/style.theme_env`), puis `python -m streamlit run app.py` avec `KIT_DETECTEUR` posée sur le dossier du projet (ou retirée : pas de projet).
- **Chaque affichage** : `app.main` → `projets.process_project` ; `annotation/style.css` ; `etapes.navigation` (les pages) ; `etapes.land` ; `etapes.sidebar` → `projets.read_targets_text` ; la page choisie. La barre latérale est dessinée avant toute page : une erreur qui en sortirait rendrait toute l'application inutilisable.
- **Page Projets** : `etapes.page_projects` → `projets.projects` → `describe` → `read_targets_text`, `core/config.load_config`, `last_journal_entry` ; `_project_card` ; `_creation_form` → `projets.create_project` → `nouveau.targets_from`, `nouveau.create` (la fonction de `kit <nom> nouveau`), `nouveau.model_warnings`.
- **Ouvrir un autre projet** : `_open` → `projets.request_restart` → `remember` ; puis, après `RESTART_DELAY_S`, `os._exit(RESTART_CODE)` ; `supervise` voit ce code, relit `last_project` et relance le serveur sur le même port ; le script `RELOAD_WHEN_BACK` recharge l'onglet ; `etapes.land` → `pop_first_page` le mène à la première étape.
- **Page d'une étape** : `etapes._step_page` (import de `pages`, qui lit les cibles : une erreur y est dite, sans trace) → `pages.show` → `_targets_notice` (cibles changées depuis l'ouverture), `core/config.load_config` (relue à chaque affichage), `_job_panel` (suivi ou bilan du calcul), la page de l'étape (`BODIES`), `_plan_button` → `pipeline.plan` (plan à blanc, rien d'écrit).
- **Valider et lancer** : `pages._launch` → `_save` → `donnees.save` → `check_values`, `core/reglages.write_settings` (le `detecteur.yaml`) ; puis `calculs.chain_command`, `calculs.start` → le gardien `python -m kit.application.calculs` → `guard` → `python -m kit <projet> pipeline <étape>`.
- **Refaire l'inventaire** : `pages._redo_inventory` → `_launch` (avec `refaire.command`) → le même gardien → `refaire.main` → `pipeline.run_pipeline(…, ["inventaire"], reingest=True)`.
- **Suivre, arrêter** : `pages._live`, relu toutes les 2 s → `calculs.status`, `calculs.tail` ; « Arrêter » → `calculs.stop` → le gardien voit la demande → `_kill_tree`.

## `__main__.py` : le superviseur

Un serveur de l'application ne sert qu'un projet : ses cibles sont lues à l'import de `kit.inputs.labels`, comme pour une commande ou le poste. Changer de projet, c'est relancer le serveur ; le superviseur s'en charge, sur le même port, pour que l'onglet ouvert s'y reconnecte. Tests : [`tests/application/test_projets.py`](../../tests/application/test_projets.py).

#### `APP_FILE`, `FIRST_PORT` — [__main__.py:27](__main__.py#L27)

- `APP_FILE` : le script Streamlit, `app.py`, à côté.
- `FIRST_PORT = 8510` : premier port essayé, loin de 8501, celui des lanceurs `4_annoter` et `5_visualiser`.

#### Ports — [`core/ports.py`](../core/ports.py)

- `free_port`, `poste_port` et l'essai du port sont dans `core/ports.py` depuis le 24/12/2026 ([fiche](../core/FONCTIONS.md)) ; `__main__` les ré-exporte pour `pages._open_poste`. `main` réserve son port (`ports.reserved`, le premier libre dès 8510) tant que l'application tourne, relances du serveur comprises ; un `--port` pris est refusé.
- `poste_port` donne au poste le port du projet, pas 8501 : ses réglages d'écoute (volume, gain) ne sont pas ceux du poste ouvert seul par `4_annoter`, à refaire une fois.
- Tests : [`tests/application/test_ports.py`](../../tests/application/test_ports.py), [`tests/core/test_ports.py`](../../tests/core/test_ports.py).

#### `server_command(port, open_browser)` — [__main__.py:31](__main__.py#L31)

- Renvoie : `python -m streamlit run app.py --server.port <port> --server.address localhost --server.headless <false|true>`. L'adresse : sans elle, Streamlit répond à tout le réseau, alors que l'application lance des calculs et écrit des réglages. `headless true` aux relances : pas de nouvel onglet, celui qui est ouvert se reconnecte.

#### `server_env(project)` — [__main__.py:43](__main__.py#L43)

- Renvoie : l'environnement du serveur. Le thème du poste (`style.theme_env`), sous l'environnement existant (une variable `STREAMLIT_THEME_…` déjà posée garde la main) ; rien que Streamlit ajoute de lui-même en anglais (`tableau/lancement.QUIET_ENV` : question sur l'adresse mail, bouton « Deploy », bulle « Help agents write better apps ») ; `KIT_APPLICATION_SUPERVISEUR=1` ; `KIT_DETECTEUR` sur le dossier du projet, retirée sans projet.

#### `supervise(project, port, open_browser=True, run=None)` — [__main__.py:59](__main__.py#L59)

- Quand : appelée par `main`.
- Fait : lance le serveur ; tant qu'il sort avec `projets.RESTART_CODE`, relit le projet retenu (`last_project`) et le relance, sans rouvrir d'onglet. Renvoie le code de la dernière sortie.
- `run` (arguments, environnement → code de sortie) : `subprocess.call` par défaut, remplacé dans les tests.

#### `main(argv=None)` — [__main__.py:78](__main__.py#L78)

- Options : `--projet` (un nom, ouvert et retenu ; ou le chemin d'un dossier hors de `detecteurs/`, ouvert sans être retenu, comme pour la commande `kit`), `--port` (de 1 à 65535 ; pris ou hors de ces bornes : message, code 1, rien n'est lancé), `--sans-navigateur`. Sans `--projet` : le dernier projet ouvert, ou aucun (menu). Ctrl+C ou fenêtre fermée : sortie propre, code 0.

## `projets.py` : les projets

N'importe rien qui lise des cibles : la page Projets tourne aussi dans un serveur sans projet, où `kit.inputs.labels` refuse de s'importer (plus de détecteur par défaut, n° 228). Tests : [`tests/application/test_projets.py`](../../tests/application/test_projets.py).

#### `PREFS_ENV`, `SUPERVISOR_ENV`, `RESTART_CODE`, `RESTART_DELAY_S`, `JOURNAL_NAME` — [projets.py:29](projets.py#L29)

- `PREFS_ENV` (`KIT_APPLICATION_PREFS`) : déplace le fichier des préférences (tests).
- `SUPERVISOR_ENV` (`KIT_APPLICATION_SUPERVISEUR`) : posée par le superviseur ; sans elle, personne ne relancerait le serveur.
- `RESTART_CODE = 75` : code de sortie qui demande une relance (EX_TEMPFAIL des codes BSD).
- `RESTART_DELAY_S = 0.8` : le temps que la page affiche « Ouverture de … » avant que le serveur s'arrête.
- `JOURNAL_NAME` : `pipeline.md`, comme `pipeline.JOURNAL_NAME`, que ce module ne peut pas importer (un test vérifie qu'ils sont égaux).

#### `prefs_path()`, `last_project()`, `remember(name, first_page=None)`, `pop_first_page(current)` — [projets.py:43](projets.py#L43)

- Le fichier `~/.kit/application.json` : `{"projet": <nom>, "premiere_page": <adresse>}`.
- `last_project` : le projet retenu s'il existe encore dans `detecteurs/` (casse ignorée), sinon None : l'application ouvre alors le menu (choix de Léonard, 07/12 : le dernier projet à l'ouverture, le menu au premier lancement).
- `remember` : retient le projet et la page où l'ouvrir ; un dossier en lecture seule est ignoré (`_write_prefs`).
- `pop_first_page` : la page où ouvrir le projet qu'on vient de choisir, lue une seule fois, et seulement pour ce projet. Pourquoi : après la relance, l'onglet revient à l'adresse où il était (la page Projets) ; elle passe alors à la première étape.

#### `process_project()`, `supervised()` — [projets.py:96](projets.py#L96)

- `process_project` : le projet du serveur, d'après `KIT_DETECTEUR` (un dossier avec des réglages ou des cibles, dans `detecteurs/` ou ailleurs) ; None sinon.
- `supervised` : le serveur a-t-il été lancé par le superviseur ?

#### `request_restart(name, first_page=None, exit_now=os._exit)` — [projets.py:124](projets.py#L124)

- Quand : « Ouvrir » sur un autre projet que celui du serveur, ou création d'un projet (`etapes._open`).
- Fait : `remember(name, first_page)`, puis, dans un fil à part après `RESTART_DELAY_S`, `os._exit(RESTART_CODE)`.
- Pourquoi `os._exit` : le script tourne dans un fil de Streamlit ; un `SystemExit` n'y arrêterait que l'exécution de la page.

#### `Project`, `read_targets_text(folder)`, `last_journal_entry(journal)`, `describe(name)`, `projects()` — [projets.py:136](projets.py#L136)

- `Project` : ce que la page Projets montre d'un projet : nom, dossier, cibles, problème éventuel, chemin et présence de la base, dernière étape du journal et sa date.
- `read_targets_text` : « A. blanci (blanci) » pour chaque cible, lu directement dans `cibles.yaml` par `config.read_yaml` (pas par `kit.inputs.labels`) : un titre écrit deux fois est refusé, au lieu de perdre la première section sans un mot (26/12/2026). `ValueError` sans cible, ou si le fichier n'est pas du YAML lisible ou pas en UTF-8 ; le message nomme le fichier (`targets_problem`, [projets.py:150](projets.py#L150), qui donne la ligne et la cause, date impossible comprise, et montre la forme attendue quand le fichier est mal formé, `- blanci` au lieu de `- {code: blanci}`). Pourquoi : l'erreur de YAML n'est pas une `ValueError`, et une tabulation dans `cibles.yaml` ne laissait qu'une trace en anglais, page Projets comprise (audit du 25/12/2026).
- `last_journal_entry` : (date, étape) du dernier titre `## <date> — <détecteur> — <étape>` du journal de la chaîne.
- `describe` : un projet ; une configuration ou des cibles illisibles sont dites (`problem`), jamais levées, pour qu'un projet cassé n'empêche pas d'ouvrir les autres.
- `projects` : tous les projets, dans l'ordre de `detecteurs.list_detectors`.

#### `can_reopen(folder)` — [projets.py:117](projets.py#L117)

- Le projet ouvert peut-il être relancé depuis une page ? Il faut le superviseur et un projet de `detecteurs/` (un dossier d'ailleurs n'est jamais retenu : la relance ouvrirait le menu).

#### `OFFSET_KEY`, `OFFSET_BOUNDS`, `model_offset(name)`, `offset_in_bounds(hours)`, `written_offset(hours)` — [projets.py:246](projets.py#L246)

- Le décalage horaire du site, `recorder.filename_utc_offset_h`, de −12 à 14 h. `model_offset` : celui qu'écrit le `detecteur.yaml` d'un projet, None s'il ne le dit pas. `offset_in_bounds` : hors bornes (15, une faute de frappe), le champ reste vide et la page le dit, au lieu d'une trace. `written_offset` : -3 plutôt que -3.0.

#### `create_project(name, espece, code="", model=None, utc_offset_h=None)` — [projets.py:274](projets.py#L274)

- Fait : appelle `nouveau.create(name, targets_from([espece], [code]), model=…)`, la fonction de `kit <nom> nouveau` (n° 228), que l'application ne réécrit pas ; code vide : tiré du nom de l'espèce (`nouveau.code_from`). Écrit ensuite le décalage horaire du site dans le `detecteur.yaml` (`write_settings`), sauf s'il y est déjà ; s'il ne peut pas l'être (section `recorder` du modèle écrite en ligne, `recorder: {…}`), le dossier créé est retiré et l'erreur nomme le `detecteur.yaml` du modèle.
- Le décalage est obligatoire : la valeur générique (0) décalait de 3 h, sans rien dire, les courbes d'activité d'un projet de Guyane (audit du 25/12/2026).
- Rend : le dossier créé et, avec un modèle, les réglages repris à revoir (`nouveau.model_warnings` : jeux de l'inventaire, `pipeline.ingest: off`, `paths`, réglages de terrain, et ceux de l'espèce du modèle si les cibles diffèrent), sans le décalage horaire, qu'on vient de donner.
- Erreurs : `ValueError` de `nouveau.create` (nom pris casse ignorée, nom d'une commande, configuration illisible : dossier retiré), affichées telles quelles.

## `etapes.py` : la navigation et la page Projets

L'ordre du travail (Léonard, 07/12) : Projets, Données et contrôles, Annoter, Encodage, Têtes, Scores, Visualiser ; les lanceurs gardent leurs numéros. Clés de widgets préfixées `app-`. Tests : [`tests/application/test_app.py`](../../tests/application/test_app.py) (lents : `AppTest`).

#### `KEY`, `Step`, `STEPS` — [etapes.py:23](etapes.py#L23)

- `Step` : adresse, titre, icône, ce que la page fait, étapes de la chaîne dont elle montre le plan à blanc.
- `STEPS` : les six étapes du projet ouvert.

#### `navigation(project)`, `land(project, selected)`, `sidebar(project)` — [etapes.py:78](etapes.py#L78)

- `navigation` : les pages pour `st.navigation` : Projets seule sans projet (page par défaut) ; sinon Projets, puis les étapes sous le nom du projet, la première par défaut. Les pages sont retenues dans `_PAGES` pour `st.switch_page`.
- `land` : au premier affichage après l'ouverture d'un projet, lit et oublie la page retenue (`pop_first_page`) quelle que soit la page affichée ; si c'est la page Projets (l'onglet revient à l'adresse où il était au clic sur « Ouvrir »), passe à la première étape. Lue seulement sur la page Projets, elle y restait et renvoyait plus tard « Changer de projet » vers la première étape (vu à l'essai du 07/12).
- `sidebar` : le projet ouvert et ses cibles (ou « cibles illisibles » et pourquoi), et le bouton « Changer de projet » (vers la page Projets).

#### `page_projects()`, `RELOAD_WHEN_BACK` — [etapes.py:287](etapes.py#L287)

- `RELOAD_WHEN_BACK` : script posé sous « Ouverture de … » ; il attend que le serveur tombe (`/_stcore/health` en échec) puis qu'il réponde, et recharge l'onglet. Vu à l'essai du 07/12 (Streamlit 1.59) : sans lui, l'onglet se reconnecte au serveur relancé mais garde l'ancienne page.
- Fait : une carte par projet (`_project_card` : cibles, base présente ou non, dernière étape ; « Ouvrir », ou « Continuer » pour le projet ouvert) et le formulaire « Créer un projet » (`_creation_form` : réglages d'un projet proche à reprendre, nom, espèce, code facultatif, décalage horaire du site, obligatoire, rempli d'avance avec celui du projet repris). Sans modèle, ou si le modèle ne laisse rien à revoir, le projet créé s'ouvre ; sinon la page liste les réglages à revoir et n'ouvre rien (le redémarrage effacerait le message).
- `_open(name, current)` : le projet ouvert → sa première étape ; un autre → `restart` ; sans superviseur, un message dit de relancer l'application.

#### `restart(name, page)`, `restarting()` — [etapes.py:170](etapes.py#L170)

- `restart` : relance le serveur sur un projet, ouvert à la page donnée. `restarting` : au prochain affichage, annonce « Ouverture de … », pose `RELOAD_WHEN_BACK` et rend True. Servent à la page Projets et au bouton « Rouvrir le projet » d'une étape.

#### `flash(kind, text)`, `show_flash()` — [etapes.py:99](etapes.py#L99)

- Un message à montrer au prochain affichage : il survit au `st.rerun` qui suit un clic.

#### `_step_page(step)` — [etapes.py:307](etapes.py#L307)

- La page d'une étape pour `st.navigation`. `pages.py` n'est importé que là : il lit les cibles à l'import, et la page Projets tourne aussi sans projet.
- Des cibles que le kit refuse (YAML illisible, clé inconnue, code en double, fichier mal formé) : le message, « Corriger le fichier, puis recharger la page ». Python ne garde pas un import échoué : le rechargement suffit (vérifié par un test). Les `try` s'arrêtent à l'import, pour laisser passer les exceptions de contrôle de Streamlit. `labels` est importé avant `pages` : `AttributeError` et `TypeError` n'y sont attrapées que pour lui, où elles disent un `cibles.yaml` mal formé ; ailleurs, elles restent une trace, celle d'un défaut du kit.

## `pages.py` : les pages des étapes

Aucun calcul ni aucune règle ici : tout vient de `donnees.py`, de la chaîne et du tableau de bord. Tests : [`tests/application/test_pages.py`](../../tests/application/test_pages.py) (lents) joue les six pages de bout en bout sur un projet fabriqué ([`synthetique.py`](../../tests/application/synthetique.py) : 20 enregistrements de 12 s, encodeur ONNX minuscule), avec la vraie chaîne.

#### `show(step)` — [pages.py:41](pages.py#L41)

- Fait : titre, messages, bandeau du calcul, page de l'étape, bouton du plan à blanc. Une erreur attendue (`EXPECTED_ERRORS` : disque débranché, configuration illisible, base occupée) est dite en une ligne, sans trace.

#### `_targets_notice(step)` — [pages.py:66](pages.py#L66)

- Avertit quand `cibles.yaml` a changé depuis l'ouverture (`donnees.targets_changed`) : les pages gardent les anciennes cibles et cherchent les rapports sous leurs noms. Bouton « Rouvrir le projet » si `projets.can_reopen`, sinon la page dit de relancer l'application.

#### `_live(folder, marker)`, `_job_panel(cfg)` — [pages.py:111](pages.py#L111)

- `_live` : fragment relu toutes les `REFRESH_S` = 2 s sans redessiner la page : titre, durée, fin de la sortie, bouton « Arrêter ». À la fin du calcul, la page entière est relue. L'aide d'« Arrêter » dit que l'étape reprendra, sauf pendant un inventaire refait, qui repart du début (`_redoing` : l'étape en cours est l'inventaire, et `marker`, le fichier de `pipeline.redo_marker`, est vide). Le repère seul ne suffit pas : laissé par un arrêt, il est là aussi pendant une comparaison de têtes.
- Un inventaire refait arrêté en route, ou qui n'a pas pu relire des fichiers absents ou illisibles, est dit sur chaque page (`show`, « Inventaire à finir », texte de `pipeline.redo_notice`) jusqu'à ce que tout soit relu.
- `_job_panel` : rend True si un calcul tourne ; sinon le bilan du dernier (terminé, échec, arrêté, interrompu) et sa sortie, avec, hors du volet, les lignes « ÉCHEC », les encodeurs sautés, les têtes à jetons retirées et le fuseau douteux des en-têtes (`donnees.job_notes`). Bandeau jaune aussi quand l'étape n'a rien comparé (`donnees.nothing_compared`, ligne « AUCUNE TÊTE COMPARÉE » de `pipeline.no_comparison_text`). Un calcul fini sans note par enregistrement (`donnees.unmeasured`, lignes « SANS NOTE PAR ENREGISTREMENT » de `pipeline.no_measure_text`) n'est pas montré en vert : bandeau jaune, avec la raison et quoi faire. Si d'autres comparaisons ont une note (autre cible, autre encodeur), le bandeau dit combien n'en ont pas (`donnees.partly_measured`), pas « aucune ». Bandeau jaune aussi quand des fichiers déjà inventoriés sont introuvables (`donnees.missing_files`), par exemple après un dossier renommé, quand des fichiers n'ont pas pu être lus (`donnees.unreadable_files`) et quand un inventaire refait n'a pas tout relu (`donnees.not_reread`).

#### `_save(cfg, values, raison)`, `_launch(cfg, values, raison, steps, title)` — [pages.py:203](pages.py#L203)

- `_save` : écrit les choix, dit ce qui change, ce qu'une autre couche de configuration remplace, ou l'erreur.
- Pendant un calcul, `_save` refuse et n'écrit rien : une page affichée avant son départ, dans un autre onglet, a encore ses boutons actifs, et `detecteur.yaml` doit décrire le passage en cours.
- `_launch` : `_save` d'abord (le calcul relit `detecteur.yaml`), puis lance les étapes (`argv` : une autre commande que celle des lanceurs, pour `refaire.py`), d'un seul tenant (`_VALIDATE`, un verrou du serveur). Rien n'est lancé si l'écriture échoue.

#### `_plans(cfg, names, subset, running, key)` — [pages.py:310](pages.py#L310)

- Ce qu'il reste à encoder pour chaque encodeur coché (`donnees.encoder_plan`, gardé en mémoire tant que la base et les réglages ne changent pas). Au-delà de `SLOW_PLAN_RECORDINGS` = 5 000 enregistrements, seulement sur demande : le décompte lit tout le stock (23 et 41 s pour BirdNET sur A. blanci, mesuré une fois le 24/12/2026, PC chargé).

#### `_site_time(cfg, running, count)` — [pages.py:339](pages.py#L339)

- En tête de la page Données : le décalage horaire du site, dit « valeur par défaut, à vérifier » si personne ne l'a écrit (champ alors vide), ou impossible s'il sort des bornes ou n'est pas un nombre (« -3h » ; la page cite alors la clé et la valeur, champ vide), modifiable par son bouton ou avec le lancement de l'inventaire. Le lancement n'écrit le décalage que si le champ a changé, et le champ suit un `detecteur.yaml` corrigé à la main pendant que la page est ouverte (la valeur écrite est dans sa clé). Un `recorder.dataset_utc_offset_h` illisible est dit aussi, à corriger dans le fichier. Des enregistrements déjà inventoriés : la page dit qu'un changement demande de refaire l'inventaire (bouton « Refaire l'inventaire » ; commande `kit <projet> ingest --dataset <jeu> --force` quand le projet s'inventorie à la main). Rend les réglages que les champs changent, vide sinon.

#### `CLOCKS`, `_recorder_clock(cfg, offset)` — [pages.py:396](pages.py#L396)

- L'horloge des enregistreurs (`recorder.filename_tz_h`) : à l'heure du site (rien d'écrit, ou `null`), à l'heure universelle (0), ou à une autre heure (un nombre). Un exemple suit les deux réglages : le même nom de fichier, et l'heure du site à laquelle il commence (`donnees.example_hour`). Rend le réglage à écrire s'il change. L'aide dit qu'un fuseau écrit dans le fichier (en-têtes des Song Meter et des AudioMoth) l'emporte : c'est ce que fait `inputs/ingest.py`.

#### `_donnees(cfg, running)`, `_exclusions(cfg, flags)` — [pages.py:451](pages.py#L451)

- En deux temps (Léonard, 07/12) : les contrôles à calculer (`qc.checks`) et « Valider et lancer l'inventaire » ; puis, une fois calculés, une case par drapeau avec son nombre d'enregistrements et le total gardé (`qc.exclude`), qui ne relance aucun calcul. `discard` écarte toujours.

#### `_redo_inventory(cfg, running, sounds, values)` — [pages.py:513](pages.py#L513)

- Volet « Refaire l'inventaire des fichiers déjà lus », dès qu'il y a des enregistrements en base et que le projet s'inventorie seul (`pipeline.ingest` différent de `off`). Il dit ce qui change (heure, durée), ce qui n'est pas corrigé (un site ou un micro mal rangé : leur nom vient du dossier ; après un renommage, passer par `_relink`), ce qui est gardé (écoutes, sons encodés, têtes, contrôles du son, enregistrements écartés à l'écoute), la durée et ce qu'il faut relancer ensuite (Scores). Les choix affichés au-dessus sont écrits avant, comme au lancement ordinaire.
- Le volet garde son état (`key`, `on_change="rerun"`), comme celui de `_relink` : avant, il se refermait dès le clic (vu dans un navigateur le 28/12/2026).

#### `_relink(cfg, running, sounds)` — [pages.py:550](pages.py#L550)

- Volet « Dossier renommé après l'inventaire », dès qu'il y a des enregistrements en base (26/12/2026). Deux boutons, lancés par le gardien des calculs : l'essai à blanc (`kit <projet> rattacher`), puis « Rattacher » (`--apply`), gris tant que le dernier calcul n'est pas un essai à blanc qui a trouvé quelque chose, ou si la base a changé depuis (`donnees.relink_seen`). Les lignes de la commande sont montrées sous le bilan (`donnees.relink_lines`), refus et vérifications en jaune.
- Le volet garde son état (`key`, `on_change="rerun"`) : avant, il se refermait au premier clic et cachait « Rattacher » (vu dans Edge le 26/12/2026).
- Limite : confirmer un renommage douteux (`--dossier`, `--vers`) ne se fait qu'en ligne de commande.

#### `_annoter(cfg, running)`, `_open_poste(cfg, folder)` — [pages.py:643](pages.py#L643)

- Le poste d'annotation tel quel, dans un autre onglet : `kit <projet> annotate --port <port du projet>` (`__main__.poste_port`), par le même gardien que les calculs (`calculs.POSTE`), à côté d'un calcul s'il y en a un. Puis les annotations de la base (dernière version de chaque écoute, intervalles encore valables), avec la part des tables reçues (`donnees.received_text`).

#### `_encodage(cfg, running)`, `_tetes(cfg, running)`, `_scores(cfg, running)` — [pages.py:713](pages.py#L713)

- `_encodage` : encodeurs (`pipeline.encoders`) et ce qui est encodé (`pipeline.encode`).
- `_tetes` : têtes comparées (`pipeline.heads`, vide = la liste par défaut) avec leur coût, avertissement si `benchmark.n_boot` ne permet pas de conclure après la correction de Holm, précision demandée au seuil (`decision.min_precision`), ou la règle par enregistrement ou par extrait à la place si le projet règle `decision.unit` (`_threshold_choice`, `donnees.unit_rule_text`) : la précision ne sert alors pas et n'est pas écrite ; puis la comparaison, la sélection honnête et les seuils des têtes entraînées. Rien d'encodé (`_ready_to_compare`) : bouton grisé ; un encodeur manque : la page le nomme, l'étape le sautera. Que des têtes à jetons avec des encodeurs qui n'en donnent pas (`_tokens_there`, `donnees.without_tokens`) : bouton grisé aussi, avec la raison ; une partie seulement : la page dit ce qui ne sera pas comparé.
- L'aide de la précision minimale dit qu'elle est mesurée sur les écoutes et qu'elle baisse quand l'espèce est plus rare sur le terrain, avec un exemple calculé par la règle de Bayes (refait par un test). Une comparaison sans aucune AP est dite sous son tableau.
- `_scores` : têtes et encodeurs qui scorent, choisis à la main (`pipeline.score_heads`, `pipeline.score_encoders`) ; tant que rien n'a été validé ici, la meilleure tête qui peut scorer est cochée d'avance. Puis points d'écoute classés (en-têtes français et conclusion juste après le micro, `donnees.point_columns` ; le CSV garde ses noms) et courbes d'activité.

#### `_visualiser(cfg, running)` — [pages.py:963](pages.py#L963)

- `tableau/page.render(cfg, habiller=False)` : le tableau de bord des encodeurs et des têtes, sans son habillage, déjà posé.

## `donnees.py` : ce que les pages lisent et écrivent

Base ouverte en lecture seule ; seule écriture, `save`. Tests : [`tests/application/test_donnees.py`](../../tests/application/test_donnees.py).

#### `check_values(cfg, values)`, `save(cfg, values, raison, mark=())` — [donnees.py:109](donnees.py#L109)

- `check_values` : les réglages essayés sur une copie de la configuration, par les fonctions de la chaîne (`pipeline_settings`, `effective_checks`, `excluding_flags`) : un nom inconnu est refusé avant d'écrire.
- `save` : écrit, relit, et dit les clés que `config/machine.yaml` ou `local.yaml` remplace (choix écrit mais sans effet). `mark` : clés marquées comme choisies même à valeur égale.

#### `is_chosen(cfg, dotted)` — [donnees.py:104](donnees.py#L104)

- La clé porte-t-elle la marque d'un choix de l'application ? Sert à la page Scores : un choix validé passe avant la meilleure tête.

#### `targets_changed()`, `hours_of(value)`, `site_offset(cfg)`, `utc_text(hours)`, `job_notes(output)` — [donnees.py:205](donnees.py#L205)

- `targets_changed` : `cibles.yaml` relu par `labels.read_targets` et comparé en entier aux cibles gardées par le serveur (codes, noms, signal, écologie ; pas les commentaires).
- `hours_of` : un décalage des réglages en nombre d'heures, None s'il ne se lit pas (« -3h »).
- `section_fault(cfg, section)` : ce que la commande dit d'une section mal formée (`config.deferred_faults`), avec le fichier (`detecteur.yaml` ou `local.yaml`), la ligne et quoi écrire ; None sinon. Les pages Données (`recorder.dataset_utc_offset_h`) et Têtes (`decision`, par `unit_rule_text`) l'affichent.
- `site_offset` : le décalage en vigueur (None s'il ne se lit pas), et s'il est écrit quelque part au-dessus de `config/default.yaml`.
- `job_notes` : les lignes d'une sortie de calcul à montrer hors du volet (échecs, encodeurs sautés et têtes à jetons retirées ; ligne d'`ingest.header_tz_note`).

#### `Flags`, `read_flags(con)`, `excluding(cfg, chosen)`, `exclude_choices(cfg)` — [donnees.py:415](donnees.py#L415)

- `read_flags` compte les enregistrements par ensemble de drapeaux : le total gardé se recalcule aussitôt qu'une case change. Même règle que l'encodage (`qc.is_excluded`, enregistrements où une cible est entendue gardés).
- `Flags.received` : enregistrements non protégés où seule une table reçue note une cible (`qc.positive_recordings` les laisse de côté avec `heard_only`) ; la page dit leur nombre sous celui des protégés.
- `exclude_choices` : les drapeaux proposés, et ceux de `qc.exclude` que la page ne montre pas, réécrits tels quels.

#### `received_text(con)`, `annotation_summary(con)` — [donnees.py:479](donnees.py#L479)

- `received_text` : ce qui, dans le compte des enregistrements écoutés de la chaîne, vient des tables reçues d'un autre outil : ceux que personne n'a écoutés dans ce projet, et ceux dont la cible n'est notée que dans une table (même règle que `Flags.received`, mais un enregistrement gardé à l'écoute y compte aussi). Vide sans table reçue.
- `annotation_summary` : la phrase de la chaîne, celle-ci, et les intervalles encore valables par étiquette.

#### `known_encoders(cfg)`, `encoder_plan(cfg, name, subset)` — [donnees.py:515](donnees.py#L515)

- Les encodeurs du projet d'abord, puis les autres et les paquets ONNX du dossier des poids ; ce qu'il reste à encoder (`pipeline.encoding_plan`) et l'état des poids.

#### `encoded_encoders(con, cfg)` — [donnees.py:542](donnees.py#L542)

- (encodés, pas encore) parmi `pipeline.encoders` et `pipeline.score_encoders`, avec la règle de la chaîne : un stock sans aucune partition est vide, même inscrit en base.

#### `benchmarks(con, cfg)`, `best_choice(found)`, `thresholds(con, stocks)` — [donnees.py:602](donnees.py#L602)

- `benchmarks` : les rapports `tetes_<stock>.csv`, lus par le tableau de bord (`head_report`).
- `best_choice` : par cible, l'encodeur et la tête déployable à la plus grande AP par enregistrement. Limite : la première d'un tableau doit une part de sa place à la chance ; ce n'est qu'une case cochée d'avance.
- `thresholds` : `service.threshold_lines` des dernières têtes entraînées de chaque stock. La page ôte le « · » qui ouvre une note : la ligne a déjà sa puce.

#### `RECORDER_KEY`, `recorder_clock(cfg)`, `example_hour(site, clock)` — [donnees.py:238](donnees.py#L238)

- `recorder_clock` : (horloge des enregistreurs − UTC, ce qui est écrit) ; un texte illisible donne (None, ce texte).
- `example_hour` : heure du site à laquelle commence `EXAMPLE_NAME` (06:00 dans le nom), même calcul que l'inventaire (`ingest.filename_tz`, vérifié par un test).

#### `unmeasured(output)`, `partly_measured(output)`, `missing_files(output)`, `unreadable_files(output)`, `not_reread(output)` — [donnees.py:261](donnees.py#L261)

- Les lignes « SANS NOTE PAR ENREGISTREMENT » d'un calcul, sans doublon.
- `partly_measured` : (sans note, faites) quand une partie seulement des comparaisons est sans note, lu dans la dernière ligne de l'étape ; None sinon.
- `missing_files` : les lignes d'`ingest.ingest_notes` sur les enregistrements dont le fichier n'est plus là, précédées de leur jeu.
- `unreadable_files` : les lignes `pipeline.UNREADABLE` (fichiers en erreur), précédées de leur jeu. `not_reread` : vrai si la sortie a la ligne `pipeline.UNREAD`.

#### `relink_command(cfg, apply)`, `relink_lines(output)`, `relink_seen(cfg, job)` — [donnees.py:313](donnees.py#L313)

- La commande du rattachement, ses lignes à montrer, et si l'essai à blanc vaut encore : dernier calcul réussi à ce titre (`RELINK_TRY`), au moins une ligne « À RATTACHER », base pas modifiée depuis la fin de sa sortie.

#### `POINT_COLUMNS`, `point_columns(points)` — [donnees.py:663](donnees.py#L663)

- L'ordre et les en-têtes des points classés à l'écran, avec une explication par colonne. Une colonne inconnue suit, sous son nom.

## `refaire.py` : l'inventaire refait

#### `command(detector)`, `main(argv=None)` — [refaire.py:18](refaire.py#L18)

- `command` : la commande lancée par la page. `main` : pose `KIT_DETECTEUR` avant d'importer la chaîne (les cibles sont lues à l'import), s'arrête en clair si une section est mal formée (`config.deferred_faults`, comme `cli.main`), puis lance l'étape `inventaire` avec `reingest=True`. Codes : 0 réussi, 1 échec, 2 sans dossier. Tests : [`tests/application/test_pages.py`](../../tests/application/test_pages.py) (le bouton, dans un vrai processus) et [`tests/interfaces/test_pipeline.py`](../../tests/interfaces/test_pipeline.py) (`reingest`).

## `calculs.py` : un calcul dans son propre processus

Deux genres par projet, `CALCUL` (un seul à la fois) et `POSTE`. Fichiers dans `<reports>/application/` : `<genre>.json` (état), `.lock` (verrou), `.arret` (demande d'arrêt), `<genre>_<date>.log` (sortie). Tests : [`tests/application/test_calculs.py`](../../tests/application/test_calculs.py), avec de vrais processus.

#### `Job`, `status(folder, kind)`, `tail(path, lines)`, `busy(folder, kind)` — [calculs.py:61](calculs.py#L61)

- « En cours » se lit au verrou de fichier que tient le gardien, pas à un numéro de processus, que Windows redonne à un autre : après une coupure de courant, le verrou est libre et l'état devient « interrompu ». Sous Windows, il veut bien dire que plus rien ne tourne (`_die_together`).

#### `start(folder, argv, title, steps, kind, extra)`, `chain_command(detector, steps)` — [calculs.py:204](calculs.py#L204)

- Lance le gardien et rend la main une fois l'état écrit. `RuntimeError` si un calcul du même genre tourne. Un calcul est détaché : fermer la page ou l'application ne l'arrête pas. Le poste, lui, se ferme avec la fenêtre de l'application.

#### `stop(folder, kind)`, `guard(folder, kind, request)`, `_die_together()` — [calculs.py:266](calculs.py#L266)

- `stop` pose la demande ; le gardien la lit deux fois par seconde et tue tout l'arbre (`_kill_tree` : `taskkill /T` sous Windows, le groupe de processus ailleurs). Limite : l'étape arrêtée n'écrit rien dans `pipeline.md` ; ce qui est déjà rangé reste, et relancer l'étape reprend.
- `_die_together` : sous Windows, le gardien et tout ce qu'il lance forment un groupe (job object) que le système arrête dès que le gardien disparaît. Sans lui, un gardien tué seul depuis le gestionnaire des tâches laissait sa commande tourner, dite « interrompue », et un second calcul pouvait partir sur la même base. Limite : rien de tel sous macOS et Linux, où la commande finirait sans suivi.

## `app.py` : le script Streamlit

#### `main()` — [app.py:18](app.py#L18)

- Fait : configuration de page (titre « <projet> · Application »), feuille de style du poste dans le mode du système (`style.css(None, "braise")`), `st.navigation(etapes.navigation(project))`, barre latérale, page choisie. Appelée à chaque affichage.

## Hors du dossier : `core/reglages.py`, écrire un choix dans `detecteur.yaml`

Rangé dans `core/` parce qu'il ne dépend ni de Streamlit ni d'un détecteur : d'autres que l'application peuvent écrire un réglage (le seuil de décision, n° 229). Décrit ici en attendant sa place dans la fiche de `core/`. Tests : [`tests/core/test_reglages.py`](../../tests/core/test_reglages.py), dont un passage sur les `detecteur.yaml` réels d'Essai, Blanci (en CRLF), Kwata et Rain.

#### `write_settings(path, values, raison=None, when=None, mark=())` — [reglages.py:264](../core/reglages.py#L264)

- Reçoit : le fichier, des clés pointées et leurs valeurs (`{"pipeline.encoders": ["birdnet", "perch_v2"]}`), la raison du choix. Renvoie : une ligne par clé changée (« pipeline.encoders : [birdnet] → [birdnet, perch_v2] ») ; une clé déjà à sa valeur n'est ni réécrite ni marquée (sauf celles de `mark`, marquées une fois), et un fichier sans changement n'est pas touché.
- Fait : `updated_text`, puis écriture par un fichier temporaire remplacé d'un coup, retiré si le remplacement est refusé.
- Pourquoi ligne par ligne : les `detecteur.yaml` sont écrits à la main et commentés (chaque valeur avec sa source et sa limite) ; les relire et les réécrire en entier perdrait les commentaires, et ruamel remet sur une ligne les listes écrites sur plusieurs (`audio.channel_rules`).

#### `updated_text(text, values, raison=None, when=None)` — [reglages.py:218](../core/reglages.py#L218)

- Fait : pour chaque clé, `_set` : la ligne de la clé est remplacée (`_replace` : valeur en YAML sur une ligne par `format_value`, commentaire de fin de ligne gardé, ligne « # Choisi dans l'application le JJ/MM/AAAA : raison. » posée au-dessus ou remplacée) ; une clé absente est ajoutée à la fin de sa section (`_insert`), une section absente à la fin du fichier. Fins de ligne (CRLF ou LF) et marque d'ordre d'octets gardées.
- Contrôle : le texte produit est relu ; il doit donner les réglages d'avant aux clés écrites près, sinon `ValueError` et rien n'est écrit. Une section écrite en ligne (`qc: {…}`) est refusée.
- Limite : une valeur écrite sur plusieurs lignes devient une seule ligne ; ses lignes de commentaire remontent au-dessus de la clé, les commentaires de fin de ses lignes à elle sont perdus.

#### `chosen_in_application(path, dotted)` — [reglages.py:308](../core/reglages.py#L308)

- La clé porte-t-elle, au-dessus d'elle, la marque d'un choix de l'application (`MARK`) ?

#### `format_value(value)`, `choice_comment(raison=None, when=None)`, `MARK` — [reglages.py:41](../core/reglages.py#L41)

- `format_value` : une valeur en YAML sur une ligne (`[birdnet, perch_v2]`, `annotated`, `'off'` entre guillemets, sans quoi YAML le lirait comme faux).
- `choice_comment` et `MARK` : la ligne de commentaire d'un choix, et son début, qui permet de la remplacer au choix suivant plutôt que de les empiler.

## Écarts relevés

1. Le passage d'un projet à l'autre (fin du serveur, relance, rechargement de l'onglet) est testé sans navigateur par les tests (faux serveur, fausse relance) ; il a été vérifié à la main le 07/12 dans un navigateur : menu → Essai, Essai → menu → Kwata, dernier projet rouvert au lancement.
2. `AppTest` ne garde pas d'une exécution à l'autre la page choisie par `st.switch_page` : les ouvertures se testent depuis le menu d'un serveur sans projet.
3. L'essai du 24/12/2026 dans un navigateur a porté sur un projet fabriqué de 20 enregistrements, sous Windows : les six pages, l'arrêt d'un encodage puis sa reprise, le poste ouvert et fermé, un calcul fini après l'arrêt du serveur. macOS et une base de la taille de celle d'A. blanci n'ont pas été essayés.
4. Un lanceur en un clic lancé pendant un calcul de l'application n'est pas refusé : la page le déconseille.
