# README AnuraSet

Le module est `kit/evaluation/anuraset.py`, les commandes `kit blanci anuraset …`.

Les commandes se lancent depuis la racine du dépôt (`--config anuraset/anuraset.yaml`), sous tout détecteur, bacpipe installé ; les scripts trouvent `anuraset.yaml` d'où qu'ils soient lancés.

## Racine

- `README.md` : ce fichier.
- `anuraset.yaml` : réglages et base séparés des données ONF.

## `benchmarks/`

- `LISEZMOI.md` : l'index des rapports.
- `MODELE_RAPPORT.md` : le modèle de rapport.
- `generer_modele.py` : le modèle du `generer.py` d'un rapport (remplacer `__DOSSIER__`, `__ENCODEUR__`, `__FENETRE__`, `__TIRAGE__`) ; cibles et sites lus dans `donnees/`, pour tout détecteur.
- `fiches/` : une fiche par encodeur.
- `<date>_anuraset_<nom>/` : les 8 rapports, chacun avec `RAPPORT.md`, `donnees/`, `figures/` et `generer.py`.

## `encodage/`

- `encoder.py <encodeurs…>` : même sélection que `anuraset campaign` (n° 141), encodage seul.
- `telecharger_anuraset.sh` : `raw_data.zip` d'AnuraSet par 12 plages d'octets en parallèle (vague d'encodage 2).
- `jetons.py <encodeur>` : jetons de toutes les fenêtres d'un stock (moyennés sur la fréquence, float16, par paquets de 50 enregistrements), pour `calcul/global_bench.py --tokens` (vague d'encodage 2).
- `importer_stock.py <encodeur>` : stock d'un tag `donnees-anuraset-*` ajouté à la base locale, sans l'écraser (vague d'encodage 2) : fichiers du stock, modèle de l'encodeur (table `models`), fenêtres (`windows`) et logits de classes de l'encodeur (`scores` `<encodeur>:logit:<classe>`, ceux de BirdNET+ V3.0 que lit `global_bench.py --native`). Ni têtes, ni annotations, ni contrôle audio : l'inventaire de la base locale doit être celui du tag (`anuraset prepare`), sinon rien n'est importé.

## `calcul/`

- `bench.py <encoder_id> <ESPÈCE> <sorties>` : les 14 têtes de `anuraset.CAMPAIGN_HEADS` sur une espèce (un processus par espèce, 1 thread BLAS) ; garde aussi les scores hors-fold et les négatives de chaque site avant tirage (`<ESPÈCE>_negatives.csv`).
- `rassembler.py <sorties> <dossier du rapport>` : `donnees/` (Holm sur toutes les espèces, `amorcage.csv` : seuil de précision 0,5 choisi sur les autres sites, appliqué au site ; précision sur le tirage et `precision_site`, estimée sur toutes les fenêtres du site).
- `prevalence.py <dossier du rapport> <durée des fenêtres, s>` : précision d'un tirage ramenée au site entier ; lancé seul, ajoute `n_neg_site` et `precision_site` à un `amorcage.csv` déjà écrit (rapports 02 à 05), base du banc ouverte en lecture seule.
- `global_bench.py <encodeur> <ESPÈCE> <sorties> [--curve]` : benchmark global (07), sur les stocks des six encodeurs réunis dans une même base ; transfert vers un site neuf (un fold par site, toutes les fenêtres du site jugées, scores gardés). `--curve` : courbe d'amorçage (k enregistrements positifs du site cible ajoutés à l'entraînement). Vague d'encodage 2 : `--tokens` (attentive, logistic:max, proto_probe), `--native` (classifieur de l'encodeur, sans entraînement) ; stock trouvé sur le disque (bacpipe, avex). Reprise après une coupure : les folds finis sont gardés dans `<encodeur>_<ESPÈCE>_partiel.npz` avec une empreinte du calcul (stock, labels, réglages, graine, jetons) ; si elle diffère, tout est recalculé. Fichier supprimé en fin de script.
- `rassembler_global.py <sorties> <dossier du rapport> [--n-boot N]` : `donnees/` du benchmark global (niveaux fenêtre et minute, comparaisons appariées à perch_v2 + logistique, Holm ; seuil choisi ailleurs ; courbe). Tirages avec remise : `benchmark.n_boot` d'`anuraset.yaml` (20 000) par défaut ; le script dit, pour chaque famille corrigée ensemble, si une comparaison peut passer Holm. Sorties du rapport 07 : commit 27f2ab6, pas l'archive du 08 ; stocks des six encodeurs à importer d'abord (`encodage/importer_stock.py`).
- `rassembler_08.py <sorties> <dossier du rapport> [--n-boot N]` : `donnees/` du rapport 08, sur les sorties de `global_bench.py` de tous les encodeurs réunis. Tirages avec remise : `benchmark.n_boot` d'`anuraset.yaml` (20 000) par défaut ; le script dit, pour chaque famille corrigée ensemble, si une comparaison peut passer Holm.
- `apparie.py` : briques communes aux rassemblements du benchmark global (07, 08) : scores par minute, AP moyenne par site, comparaison appariée par tirage avec remise ; `paired` rend aussi `n_valid`, le nombre de tirages où l'AP est définie, que lit `evaluate.holm_reach`.

## `notes/`

- `VAGUE_ENCODAGE_2.md` : plan des sessions de la vague d'encodage 2 (n° 151, 152).
