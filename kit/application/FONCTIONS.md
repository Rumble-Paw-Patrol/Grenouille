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
| [`app.py`](app.py) | le script Streamlit : configuration de page, habillage du poste, navigation |
| [`__init__.py`](__init__.py) | une docstring, aucun code |

## La chaîne

Lecture : `a → b` veut dire « `a` appelle `b` ».

- **Lancement** : `Application.cmd` (Windows) ou `Application.command` (macOS, Linux), à la racine du dépôt, lancent `uv run --project <dépôt> python -m kit.application` → `__main__.main` → `projets.last_project` ; `free_port` ; `supervise` → `server_command`, `server_env` (→ `annotation/style.theme_env`), puis `python -m streamlit run app.py` avec `KIT_DETECTEUR` posée sur le dossier du projet (ou retirée : pas de projet).
- **Chaque affichage** : `app.main` → `projets.process_project` ; `annotation/style.css` ; `etapes.navigation` (les pages) ; `etapes.land` ; `etapes.sidebar` → `projets.read_targets_text` ; la page choisie.
- **Page Projets** : `etapes.page_projects` → `projets.projects` → `describe` → `read_targets_text`, `core/config.load_config`, `last_journal_entry` ; `_project_card` ; `_creation_form` → `projets.create_project` → `nouveau.targets_from`, `nouveau.create` (la fonction de `kit <nom> nouveau`), `nouveau.model_warnings`.
- **Ouvrir un autre projet** : `_open` → `projets.request_restart` → `remember` ; puis, après `RESTART_DELAY_S`, `os._exit(RESTART_CODE)` ; `supervise` voit ce code, relit `last_project` et relance le serveur sur le même port ; le script `RELOAD_WHEN_BACK` recharge l'onglet ; `etapes.land` → `pop_first_page` le mène à la première étape.
- **Page d'une étape** : `etapes._step_page` → `pages.show` → `core/config.load_config` (relue à chaque affichage), `_job_panel` (suivi ou bilan du calcul), la page de l'étape (`BODIES`), `_plan_button` → `pipeline.plan` (plan à blanc, rien d'écrit).
- **Valider et lancer** : `pages._launch` → `_save` → `donnees.save` → `check_values`, `core/reglages.write_settings` (le `detecteur.yaml`) ; puis `calculs.chain_command`, `calculs.start` → le gardien `python -m kit.application.calculs` → `guard` → `python -m kit <projet> pipeline <étape>`.
- **Suivre, arrêter** : `pages._live`, relu toutes les 2 s → `calculs.status`, `calculs.tail` ; « Arrêter » → `calculs.stop` → le gardien voit la demande → `_kill_tree`.

## `__main__.py` : le superviseur

Un serveur de l'application ne sert qu'un projet : ses cibles sont lues à l'import de `kit.inputs.labels`, comme pour une commande ou le poste. Changer de projet, c'est relancer le serveur ; le superviseur s'en charge, sur le même port, pour que l'onglet ouvert s'y reconnecte. Tests : [`tests/application/test_projets.py`](../../tests/application/test_projets.py).

#### `APP_FILE`, `FIRST_PORT` — [__main__.py:29](__main__.py#L29)

- `APP_FILE` : le script Streamlit, `app.py`, à côté.
- `FIRST_PORT = 8510` : premier port essayé, loin de 8501, celui des lanceurs `4_annoter` et `5_visualiser`.

#### `free_port(first=FIRST_PORT, tries=50)`, `poste_port(folder)`, `_is_free(port)` — [__main__.py:36](__main__.py#L36)

- `free_port` : une fois, au lancement, si `--port` n'est pas donné ; le premier port libre dès `first`, que le serveur garde d'une relance à l'autre. `SystemExit` si aucun des 50 ne l'est.
- `poste_port` : à chaque ouverture du poste d'annotation (`pages._open_poste`) ; un port par projet, toujours le même, tiré du chemin de son dossier (entre 20000 et 29999), ou le premier libre après lui. Pourquoi : le navigateur garde les réglages d'écoute (volume, gain) par adresse, et deux projets qui ouvrent leur poste coup sur coup ne doivent pas avoir le même port. Limite : ces réglages ne sont pas ceux du poste ouvert par `4_annoter` (8501), à refaire une fois.
- `_is_free` : le port est essayé en exclusivité sur toutes les adresses, IPv4 et IPv6. Pourquoi : sous Windows, plusieurs serveurs Streamlit écoutent le même port sans aucune erreur, et le navigateur arrive chez le premier ; les écoutes iraient alors dans la base d'un autre projet (vérifié le 24/12/2026 : trois serveurs ensemble sur 8501, Streamlit 1.59.1).
- Limite : un port donné par `--port` n'est pas vérifié. Tests : [`tests/application/test_ports.py`](../../tests/application/test_ports.py).

#### `server_command(port, open_browser)` — [__main__.py:78](__main__.py#L78)

- Renvoie : `python -m streamlit run app.py --server.port <port> --server.address localhost --server.headless <false|true>`. L'adresse : sans elle, Streamlit répond à tout le réseau, alors que l'application lance des calculs et écrit des réglages. `headless true` aux relances : pas de nouvel onglet, celui qui est ouvert se reconnecte.

#### `server_env(project)` — [__main__.py:90](__main__.py#L90)

- Renvoie : l'environnement du serveur. Le thème du poste (`style.theme_env`), sous l'environnement existant (une variable `STREAMLIT_THEME_…` déjà posée garde la main) ; pas de question sur l'adresse mail au premier lancement de Streamlit (elle bloquait la fenêtre du poste) ; `KIT_APPLICATION_SUPERVISEUR=1` ; `KIT_DETECTEUR` sur le dossier du projet, retirée sans projet.

#### `supervise(project, port, open_browser=True, run=None)` — [__main__.py:105](__main__.py#L105)

- Quand : appelée par `main`.
- Fait : lance le serveur ; tant qu'il sort avec `projets.RESTART_CODE`, relit le projet retenu (`last_project`) et le relance, sans rouvrir d'onglet. Renvoie le code de la dernière sortie.
- `run` (arguments, environnement → code de sortie) : `subprocess.call` par défaut, remplacé dans les tests.

#### `main(argv=None)` — [__main__.py:124](__main__.py#L124)

- Options : `--projet` (un nom, ouvert et retenu ; ou le chemin d'un dossier hors de `detecteurs/`, ouvert sans être retenu, comme pour la commande `kit`), `--port`, `--sans-navigateur`. Sans `--projet` : le dernier projet ouvert, ou aucun (menu). Ctrl+C ou fenêtre fermée : sortie propre, code 0.

## `projets.py` : les projets

N'importe rien qui lise des cibles : la page Projets tourne aussi dans un serveur sans projet, où `kit.inputs.labels` refuse de s'importer (plus de détecteur par défaut, n° 228). Tests : [`tests/application/test_projets.py`](../../tests/application/test_projets.py).

#### `PREFS_ENV`, `SUPERVISOR_ENV`, `RESTART_CODE`, `RESTART_DELAY_S`, `JOURNAL_NAME` — [projets.py:28](projets.py#L28)

- `PREFS_ENV` (`KIT_APPLICATION_PREFS`) : déplace le fichier des préférences (tests).
- `SUPERVISOR_ENV` (`KIT_APPLICATION_SUPERVISEUR`) : posée par le superviseur ; sans elle, personne ne relancerait le serveur.
- `RESTART_CODE = 75` : code de sortie qui demande une relance (EX_TEMPFAIL des codes BSD).
- `RESTART_DELAY_S = 0.8` : le temps que la page affiche « Ouverture de … » avant que le serveur s'arrête.
- `JOURNAL_NAME` : `pipeline.md`, comme `pipeline.JOURNAL_NAME`, que ce module ne peut pas importer (un test vérifie qu'ils sont égaux).

#### `prefs_path()`, `last_project()`, `remember(name, first_page=None)`, `pop_first_page(current)` — [projets.py:42](projets.py#L42)

- Le fichier `~/.kit/application.json` : `{"projet": <nom>, "premiere_page": <adresse>}`.
- `last_project` : le projet retenu s'il existe encore dans `detecteurs/` (casse ignorée), sinon None : l'application ouvre alors le menu (choix de Léonard, 07/12 : le dernier projet à l'ouverture, le menu au premier lancement).
- `remember` : retient le projet et la page où l'ouvrir ; un dossier en lecture seule est ignoré (`_write_prefs`).
- `pop_first_page` : la page où ouvrir le projet qu'on vient de choisir, lue une seule fois, et seulement pour ce projet. Pourquoi : après la relance, l'onglet revient à l'adresse où il était (la page Projets) ; elle passe alors à la première étape.

#### `process_project()`, `supervised()` — [projets.py:95](projets.py#L95)

- `process_project` : le projet du serveur, d'après `KIT_DETECTEUR` (un dossier avec des réglages ou des cibles, dans `detecteurs/` ou ailleurs) ; None sinon.
- `supervised` : le serveur a-t-il été lancé par le superviseur ?

#### `request_restart(name, first_page=None, exit_now=os._exit)` — [projets.py:116](projets.py#L116)

- Quand : « Ouvrir » sur un autre projet que celui du serveur, ou création d'un projet (`etapes._open`).
- Fait : `remember(name, first_page)`, puis, dans un fil à part après `RESTART_DELAY_S`, `os._exit(RESTART_CODE)`.
- Pourquoi `os._exit` : le script tourne dans un fil de Streamlit ; un `SystemExit` n'y arrêterait que l'exécution de la page.

#### `Project`, `read_targets_text(folder)`, `last_journal_entry(journal)`, `describe(name)`, `projects()` — [projets.py:128](projets.py#L128)

- `Project` : ce que la page Projets montre d'un projet : nom, dossier, cibles, problème éventuel, chemin et présence de la base, dernière étape du journal et sa date.
- `read_targets_text` : « A. blanci (blanci) » pour chaque cible, lu directement dans `cibles.yaml` (pas par `kit.inputs.labels`). `ValueError` sans cible.
- `last_journal_entry` : (date, étape) du dernier titre `## <date> — <détecteur> — <étape>` du journal de la chaîne.
- `describe` : un projet ; une configuration ou des cibles illisibles sont dites (`problem`), jamais levées, pour qu'un projet cassé n'empêche pas d'ouvrir les autres.
- `projects` : tous les projets, dans l'ordre de `detecteurs.list_detectors`.

#### `create_project(name, espece, code="", model=None)` — [projets.py:201](projets.py#L201)

- Fait : appelle `nouveau.create(name, targets_from([espece], [code]), model=…)`, la fonction de `kit <nom> nouveau` (n° 228), que l'application ne réécrit pas ; code vide : tiré du nom de l'espèce (`nouveau.code_from`).
- Rend : le dossier créé et, avec un modèle, les réglages repris à revoir (`nouveau.model_warnings` : jeux de l'inventaire, `pipeline.ingest: off`, `paths`).
- Erreurs : `ValueError` de `nouveau.create` (nom pris casse ignorée, nom d'une commande, configuration illisible : dossier retiré), affichées telles quelles.

## `etapes.py` : la navigation et la page Projets

L'ordre du travail (Léonard, 07/12) : Projets, Données et contrôles, Annoter, Encodage, Têtes, Scores, Visualiser ; les lanceurs gardent leurs numéros. Clés de widgets préfixées `app-`. Tests : [`tests/application/test_app.py`](../../tests/application/test_app.py) (lents : `AppTest`).

#### `KEY`, `Step`, `STEPS` — [etapes.py:22](etapes.py#L22)

- `Step` : adresse, titre, icône, ce que la page fait, étapes de la chaîne dont elle montre le plan à blanc.
- `STEPS` : les six étapes du projet ouvert.

#### `navigation(project)`, `land(project, selected)`, `sidebar(project)` — [etapes.py:77](etapes.py#L77)

- `navigation` : les pages pour `st.navigation` : Projets seule sans projet (page par défaut) ; sinon Projets, puis les étapes sous le nom du projet, la première par défaut. Les pages sont retenues dans `_PAGES` pour `st.switch_page`.
- `land` : au premier affichage après l'ouverture d'un projet, lit et oublie la page retenue (`pop_first_page`) quelle que soit la page affichée ; si c'est la page Projets (l'onglet revient à l'adresse où il était au clic sur « Ouvrir »), passe à la première étape. Lue seulement sur la page Projets, elle y restait et renvoyait plus tard « Changer de projet » vers la première étape (vu à l'essai du 07/12).
- `sidebar` : le projet ouvert et ses cibles, et le bouton « Changer de projet » (vers la page Projets).

#### `page_projects()`, `RELOAD_WHEN_BACK` — [etapes.py:248](etapes.py#L248)

- `RELOAD_WHEN_BACK` : script posé sous « Ouverture de … » ; il attend que le serveur tombe (`/_stcore/health` en échec) puis qu'il réponde, et recharge l'onglet. Vu à l'essai du 07/12 (Streamlit 1.59) : sans lui, l'onglet se reconnecte au serveur relancé mais garde l'ancienne page.
- Fait : une carte par projet (`_project_card` : cibles, base présente ou non, dernière étape ; « Ouvrir », ou « Continuer » pour le projet ouvert) et le formulaire « Créer un projet » (`_creation_form` : nom, espèce, code facultatif, réglages d'un projet proche à reprendre). Sans modèle, ou si le modèle ne laisse rien à revoir, le projet créé s'ouvre ; sinon la page liste les réglages à revoir et n'ouvre rien (le redémarrage effacerait le message).
- `_open(name, current)` : le projet ouvert → sa première étape ; un autre → `request_restart` ; sans superviseur, un message dit de relancer l'application.

#### `flash(kind, text)`, `show_flash()` — [etapes.py:98](etapes.py#L98)

- Un message à montrer au prochain affichage : il survit au `st.rerun` qui suit un clic.

#### `_step_page(step)` — [etapes.py:274](etapes.py#L274)

- La page d'une étape pour `st.navigation`. `pages.py` n'est importé que là : il lit les cibles à l'import, et la page Projets tourne aussi sans projet.

## `pages.py` : les pages des étapes

Aucun calcul ni aucune règle ici : tout vient de `donnees.py`, de la chaîne et du tableau de bord. Tests : [`tests/application/test_pages.py`](../../tests/application/test_pages.py) (lents) joue les six pages de bout en bout sur un projet fabriqué ([`synthetique.py`](../../tests/application/synthetique.py) : 20 enregistrements de 12 s, encodeur ONNX minuscule), avec la vraie chaîne.

#### `show(step)` — [pages.py:39](pages.py#L39)

- Fait : titre, messages, bandeau du calcul, page de l'étape, bouton du plan à blanc. Une erreur attendue (`EXPECTED_ERRORS` : disque débranché, configuration illisible, base occupée) est dite en une ligne, sans trace.

#### `_live(folder)`, `_job_panel(cfg)` — [pages.py:65](pages.py#L65)

- `_live` : fragment relu toutes les `REFRESH_S` = 2 s sans redessiner la page : titre, durée, fin de la sortie, bouton « Arrêter ». À la fin du calcul, la page entière est relue.
- `_job_panel` : rend True si un calcul tourne ; sinon le bilan du dernier (terminé, échec avec ses lignes « ÉCHEC », arrêté, interrompu) et sa sortie.

#### `_save(cfg, values, raison)`, `_launch(cfg, values, raison, steps, title)` — [pages.py:115](pages.py#L115)

- `_save` : écrit les choix, dit ce qui change, ce qu'une autre couche de configuration remplace, ou l'erreur.
- Pendant un calcul, `_save` refuse et n'écrit rien : une page affichée avant son départ, dans un autre onglet, a encore ses boutons actifs, et `detecteur.yaml` doit décrire le passage en cours.
- `_launch` : `_save` d'abord (le calcul relit `detecteur.yaml`), puis lance les étapes, d'un seul tenant (`_VALIDATE`, un verrou du serveur). Rien n'est lancé si l'écriture échoue.

#### `_plans(cfg, names, subset, running, key)` — [pages.py:215](pages.py#L215)

- Ce qu'il reste à encoder pour chaque encodeur coché (`donnees.encoder_plan`, gardé en mémoire tant que la base et les réglages ne changent pas). Au-delà de `SLOW_PLAN_RECORDINGS` = 5 000 enregistrements, seulement sur demande : le décompte lit tout le stock (23 et 41 s pour BirdNET sur A. blanci, mesuré une fois le 24/12/2026, PC chargé).

#### `_donnees(cfg, running)`, `_exclusions(cfg, flags)` — [pages.py:244](pages.py#L244)

- En deux temps (Léonard, 07/12) : les contrôles à calculer (`qc.checks`) et « Valider et lancer l'inventaire » ; puis, une fois calculés, une case par drapeau avec son nombre d'enregistrements et le total gardé (`qc.exclude`), qui ne relance aucun calcul. `discard` écarte toujours.

#### `_annoter(cfg, running)`, `_open_poste(cfg, folder)` — [pages.py:340](pages.py#L340)

- Le poste d'annotation tel quel, dans un autre onglet : `kit <projet> annotate --port <port du projet>` (`__main__.poste_port`), par le même gardien que les calculs (`calculs.POSTE`), à côté d'un calcul s'il y en a un. Puis les annotations de la base (dernière version de chaque écoute, intervalles encore valables).

#### `_encodage(cfg, running)`, `_tetes(cfg, running)`, `_scores(cfg, running)` — [pages.py:408](pages.py#L408)

- `_encodage` : encodeurs (`pipeline.encoders`) et ce qui est encodé (`pipeline.encode`).
- `_tetes` : têtes comparées (`pipeline.heads`, vide = la liste par défaut) avec leur coût, avertissement si `benchmark.n_boot` ne permet pas de conclure après la correction de Holm, précision demandée au seuil (`decision.min_precision`), ou la règle par enregistrement ou par extrait à la place si le projet règle `decision.unit` (`_threshold_choice`, `donnees.unit_rule_text`) : la précision ne sert alors pas et n'est pas écrite ; puis la comparaison, la sélection honnête et les seuils des têtes entraînées.
- `_scores` : têtes et encodeurs qui scorent, choisis à la main (`pipeline.score_heads`, `pipeline.score_encoders`) ; tant que rien n'a été validé ici, la meilleure tête qui peut scorer est cochée d'avance. Puis points d'écoute classés et courbes d'activité.

#### `_visualiser(cfg, running)` — [pages.py:606](pages.py#L606)

- `tableau/page.render(cfg, habiller=False)` : le tableau de bord des encodeurs et des têtes, sans son habillage, déjà posé.

## `donnees.py` : ce que les pages lisent et écrivent

Base ouverte en lecture seule ; seule écriture, `save`. Tests : [`tests/application/test_donnees.py`](../../tests/application/test_donnees.py).

#### `check_values(cfg, values)`, `save(cfg, values, raison, mark=())` — [donnees.py:92](donnees.py#L92)

- `check_values` : les réglages essayés sur une copie de la configuration, par les fonctions de la chaîne (`pipeline_settings`, `effective_checks`, `excluding_flags`) : un nom inconnu est refusé avant d'écrire.
- `save` : écrit, relit, et dit les clés que `config/machine.yaml` ou `local.yaml` remplace (choix écrit mais sans effet). `mark` : clés marquées comme choisies même à valeur égale.

#### `is_chosen(cfg, dotted)` — [donnees.py:87](donnees.py#L87)

- La clé porte-t-elle la marque d'un choix de l'application ? Sert à la page Scores : un choix validé passe avant la meilleure tête.

#### `Flags`, `read_flags(con)`, `excluding(cfg, chosen)`, `exclude_choices(cfg)` — [donnees.py:227](donnees.py#L227)

- `read_flags` compte les enregistrements par ensemble de drapeaux : le total gardé se recalcule aussitôt qu'une case change. Même règle que l'encodage (`qc.is_excluded`, enregistrements où une cible est entendue gardés).
- `exclude_choices` : les drapeaux proposés, et ceux de `qc.exclude` que la page ne montre pas, réécrits tels quels.

#### `known_encoders(cfg)`, `encoder_plan(cfg, name, subset)` — [donnees.py:307](donnees.py#L307)

- Les encodeurs du projet d'abord, puis les autres et les paquets ONNX du dossier des poids ; ce qu'il reste à encoder (`pipeline.encoding_plan`) et l'état des poids.

#### `benchmarks(con, cfg)`, `best_choice(found)`, `thresholds(con, stocks)` — [donnees.py:374](donnees.py#L374)

- `benchmarks` : les rapports `tetes_<stock>.csv`, lus par le tableau de bord (`head_report`).
- `best_choice` : par cible, l'encodeur et la tête déployable à la plus grande AP par enregistrement. Limite : la première d'un tableau doit une part de sa place à la chance ; ce n'est qu'une case cochée d'avance.
- `thresholds` : `service.threshold_lines` des dernières têtes entraînées de chaque stock.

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

#### `write_settings(path, values, raison=None, when=None, mark=())` — [reglages.py:250](../core/reglages.py#L250)

- Reçoit : le fichier, des clés pointées et leurs valeurs (`{"pipeline.encoders": ["birdnet", "perch_v2"]}`), la raison du choix. Renvoie : une ligne par clé changée (« pipeline.encoders : [birdnet] → [birdnet, perch_v2] ») ; une clé déjà à sa valeur n'est ni réécrite ni marquée (sauf celles de `mark`, marquées une fois), et un fichier sans changement n'est pas touché.
- Fait : `updated_text`, puis écriture par un fichier temporaire remplacé d'un coup, retiré si le remplacement est refusé.
- Pourquoi ligne par ligne : les `detecteur.yaml` sont écrits à la main et commentés (chaque valeur avec sa source et sa limite) ; les relire et les réécrire en entier perdrait les commentaires, et ruamel remet sur une ligne les listes écrites sur plusieurs (`audio.channel_rules`).

#### `updated_text(text, values, raison=None, when=None)` — [reglages.py:214](../core/reglages.py#L214)

- Fait : pour chaque clé, `_set` : la ligne de la clé est remplacée (`_replace` : valeur en YAML sur une ligne par `format_value`, commentaire de fin de ligne gardé, ligne « # Choisi dans l'application le JJ/MM/AAAA : raison. » posée au-dessus ou remplacée) ; une clé absente est ajoutée à la fin de sa section (`_insert`), une section absente à la fin du fichier. Fins de ligne (CRLF ou LF) et marque d'ordre d'octets gardées.
- Contrôle : le texte produit est relu ; il doit donner les réglages d'avant aux clés écrites près, sinon `ValueError` et rien n'est écrit. Une section écrite en ligne (`qc: {…}`) est refusée.
- Limite : une valeur écrite sur plusieurs lignes devient une seule ligne ; ses lignes de commentaire remontent au-dessus de la clé, les commentaires de fin de ses lignes à elle sont perdus.

#### `chosen_in_application(path, dotted)` — [reglages.py:291](../core/reglages.py#L291)

- La clé porte-t-elle, au-dessus d'elle, la marque d'un choix de l'application (`MARK`) ?

#### `format_value(value)`, `choice_comment(raison=None, when=None)`, `MARK` — [reglages.py:37](../core/reglages.py#L37)

- `format_value` : une valeur en YAML sur une ligne (`[birdnet, perch_v2]`, `annotated`, `'off'` entre guillemets, sans quoi YAML le lirait comme faux).
- `choice_comment` et `MARK` : la ligne de commentaire d'un choix, et son début, qui permet de la remplacer au choix suivant plutôt que de les empiler.

## Écarts relevés

1. Le passage d'un projet à l'autre (fin du serveur, relance, rechargement de l'onglet) est testé sans navigateur par les tests (faux serveur, fausse relance) ; il a été vérifié à la main le 07/12 dans un navigateur : menu → Essai, Essai → menu → Kwata, dernier projet rouvert au lancement.
2. `AppTest` ne garde pas d'une exécution à l'autre la page choisie par `st.switch_page` : les ouvertures se testent depuis le menu d'un serveur sans projet.
3. L'essai du 24/12/2026 dans un navigateur a porté sur un projet fabriqué de 20 enregistrements, sous Windows : les six pages, l'arrêt d'un encodage puis sa reprise, le poste ouvert et fermé, un calcul fini après l'arrêt du serveur. macOS et une base de la taille de celle d'A. blanci n'ont pas été essayés.
4. Un lanceur en un clic lancé pendant un calcul de l'application n'est pas refusé : la page le déconseille.
