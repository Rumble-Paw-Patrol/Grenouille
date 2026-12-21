# Son étouffé

Chaque enregistreur a deux micros, ce qui fait que chaque enregistrement a deux pistes quasi identiques,
seul le gain change (de 6 à 18 dB) ainsi qu'un décalage temporel de l'ordre du centième de seconde.
J'ai initialement encodé mes données sur la piste 0, le module de contrôle qualité qc.py écartant les
pistes audio étouffées : un flag "muffled" leur est attribué (micro dans le sac, micro HS, tombé par terre...).
Je me suis rendu compte récemment que certains enregistrements dont la piste 0 était étouffée avaient une
piste 1 valable. 497 enregistrements dont la piste 1 était valable ont donc été réintégrés au corpus,
104 douteux vont être réécoutés pour être sûr et 399 enregistrements sont considérés perdus car les deux pistes sont étouffées.

Scripts propres à Blanci (Song Meter stéréo, enregistrements de 120 s datés) : lancés sur un autre détecteur (`KIT_DETECTEUR`), ils refusent avant toute lecture (X19 de l'audit de portabilité). Les files sont lues et écrites dans celles du détecteur (`paths.queues`, à défaut `annotations/files_ecoute/`) ; les seuils (`qc.muffled_hf_ratio`, `qc.muffled_hf_hz`) et la f_e suivent ceux de `kit blanci qc` : une piste franchement valable a un `hf_ratio` d'au moins deux fois `qc.muffled_hf_ratio` dans les deux scripts de la chaîne.

Les scripts qui repèrent les enregistrements au son étouffé, piste par piste. Un enregistrement n'est écarté que si les deux pistes sont étouffées ; s'il en reste une valable, il est gardé avec son drapeau.

- `qc_deux_pistes.py` : mesure `hf_ratio` et `rms_dbfs` sur les deux canaux des micros signalés. Un enregistrement n'est écarté que si les deux pistes sont étouffées ; s'il en reste une valable, il est gardé avec son drapeau. Sorties dans `paths.reports/son_etouffe/`. La lecture de l'audio est reprenable : `mesures_brutes.csv` garde la coupure de chaque mesure (`hf_hz`), et une mesure prise à une autre coupure que `qc.muffled_hf_hz` est refaite.
  
- `files_son_etouffe.py` : écrit les files d'écoute (`muffled_perdus`, `muffled_douteux`, `autres_drapeaux`) d'après les mesures de `qc_deux_pistes.py`. Sans file historique `ecartes` (supprimée par `--remplacer`), `autres_drapeaux` reprend les enregistrements qui portent `duration_off` ou `off_campaign` en base ; le script se relance. Elles arrivent dans `detecteurs/Blanci/annotations/files_ecoute/`.

- `bascules_fines.py` : repère les micros qui s'étouffent ou se libèrent **en plein enregistrement**, sur tout le corpus. Tri sur les indices déjà en base (suites de fichiers bas, même plus courtes que les 4 du drapeau), puis `hf_ratio` par tranche de 2 s sur les deux pistes, marche d'un facteur 6 au moins, forme de la marche (brusque = geste, progressive = bonnette qui s'imbibe ou sèche), synchronie avec les autres micros du site, bord de campagne. Remplace `file_bascules.py`, dont les 11 candidats de CDR étaient des micros dans un sac. Sorties dans `paths.reports/son_etouffe/bascules_fines/` et la file `bascules_fines` ; `degradees` écrit la file `piste0_encodee_degradee`.

- `effet_cusum.py` : effet de la carte CUSUM (`qc.muffled_cusum`, qui remplace le 19/11/2026 la règle des « 4 de suite » que la nuit coupait) avant de l'écrire en base, et sa calibration sur les cas écoutés. Lecture seule : `apply_audio_flags` est appliquée à une copie en mémoire de `recordings`. Sortie : `paths.reports/son_etouffe/cusum.md`.

- `files_milieu_bordure.py` : trois files d'écoute sur les épisodes de la carte CUSUM, chaque candidat avec ses deux voisins au programme (trois extraits de 30 s). `etouffe_milieu` : enregistrements retenus alors que leur `hf_ratio` est au-dessus de 5 %, en plein milieu d'un épisode. `etouffe_bordures` : premier et dernier enregistrement retenus de chaque épisode. `etouffe_douteux` : une piste retenue, l'autre lue sous le seuil sans épisode. Colonnes `role` (candidat retenu, voisin sain, voisin retenu, voisin douteux) et `cause` : le poste d'annotation les affiche (signe ● / ○ / ◐ dans la liste des extraits, rôle en couleur et cause sous le titre). Lecture seule de la base ; les files arrivent dans `detecteurs/Blanci/annotations/files_ecoute/`.

- `muffled_perdus`   : deux pistes étouffées, un extrait de 5 s par enregistrement ;
- `muffled_douteux`  : une piste étouffée et l'autre pas franchement claire, un extrait de 5 s par enregistrement ;
- `autres_drapeaux`  : durée anormale / date hors relevé, enregistrements entiers ;
