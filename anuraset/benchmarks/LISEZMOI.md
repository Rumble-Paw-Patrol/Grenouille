# Benchmarks

Chaque benchmark a son dossier et son rapport, sur le modèle de `MODELE_RAPPORT.md`.

> **Portée :** AnuraSet, 5 anoures du Brésil à note brève (fréquence dominante 1,6 à 6,3 kHz), 4 sites, un seul modèle d'enregistreur. Les règles tirées dans ces rapports (seuil qui ne voyage pas d'un site à l'autre, positifs à annoter par site, classement des encodeurs et des têtes) valent pour ce banc ; elles restent à vérifier sur les cibles et les données de chaque détecteur, A. blanci compris.

> **Tirage :** dans les rapports 01 à 06, AP, précisions et seuils sont mesurés sur 20 fenêtres négatives par positive et par site, pas sur toutes les fenêtres du site ; la précision d'un site entier y est plus basse (estimée dans les 02 à 05, colonne `precision_site` d'`amorcage.csv`). Les 07 et 08 jugent toutes les fenêtres.

| N° | Dossier | Objet | Statut |
|---|---|---|---|
| 01 | `2026-09-28_anuraset_perch_v2/` | têtes et régularisations, un site à la fois, AnuraSet | indicateur |
| 02 | `2026-09-29_anuraset_protoclr/` | têtes et régularisations, un site à la fois, AnuraSet, protoclr (+ amorçage) | indicateur |
| 03 | `2026-09-29_anuraset_perch_bird/` | têtes et régularisations, un site à la fois, AnuraSet, perch_bird (+ amorçage) | indicateur |
| 04 | `2026-09-29_anuraset_birdmae_base/` | têtes et régularisations, un site à la fois, AnuraSet, birdmae_base (+ amorçage perch_v2) | indicateur |
| 05 | `2026-09-29_anuraset_birdnet/` | têtes et régularisations, un site à la fois, AnuraSet, birdnet (+ amorçage) | indicateur |
| 06 | `2026-09-29_anuraset_birdmae_huge/` | têtes et régularisations, un site à la fois, AnuraSet, birdmae_huge (+ amorçage) | indicateur |
| 07 | `2026-09-29_anuraset_global/` | les six encodeurs côte à côte (minute, apparié) ; amorçage d'un site selon le nombre d'annotations | indicateur |
| 08 | `2026-09-30_anuraset_encodeurs/` | 24 encodeurs, chacun avec la tête adaptée à sa sortie (jetons) ; meilleur libre et non libres (n° 156) | indicateur |
