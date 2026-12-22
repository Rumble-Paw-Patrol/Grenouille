# Jeux annotés publics importés dans Gunshot, Rain et Kwata

Ce que `scripts/tirs_pluie_kwata/preparer_jeux.py` range dans chaque détecteur, et pourquoi. Le script lit les jeux téléchargés dans `data/external/` (sources et licences : le `SOURCE.md` de chaque dossier), pose l'audio sous `F:/data/detecteurs/<Nom>/audio/<jeu>/<site>/<micro>/` et écrit une table par jeu dans `detecteurs/<Nom>/annotations_recues/`, que le clic 1 importe. Les tables et l'audio ne sont pas versionnés (données) ; la provenance de chaque fichier (chemin d'origine, empreinte) est dans `F:/data/detecteurs/<Nom>/provenance/`. Ces jeux servent à **comparer des concurrents** (logits de Perch, têtes sur embeddings), pas à juger un détecteur pour nos sites : aucun ne vient de Guyane, aucun d'un Song Meter de l'ONF.

## Règles communes

- **Un jeu public = un dossier `<jeu>`.** La comparaison tient chaque jeu à l'écart à tour de rôle (`comparer.py`, colonne « jeu tenu à l'écart ») : c'est la mesure hors site.
- **Le point (`site/micro`) est l'unité de fuite du jeu** : la validation croisée du clic 2 groupe ses plis par point, et l'intervalle de confiance de la comparaison tire les points. Un point trop fin (un fichier) laisserait passer les extraits d'un même enregistrement des deux côtés d'un pli.
- **Étiquettes de clip entier.** Aucun de ces jeux ne date ses événements dans le fichier (sauf Kabealo, écarté plus bas) : la cible couvre tout le fichier. Une fenêtre de pluie forte de 15 s est de la pluie d'un bout à l'autre ; une fenêtre d'un clip de tir de 4 s contient le tir, mais pas forcément au milieu.
- **Négatifs en `custom_<nom>`** : `fond` pour l'ambiance sans la cible, le nom du sosie sinon (`vent`, `orage`, `alouatta`…). L'import les garde tels quels et `dataset.interval_labels` leur donne y = 0 : ce sont des négatifs de l'apprentissage et de l'évaluation. Un doute devient `<cible>_uncertain`, écarté des deux.
- **Positifs et négatifs du même jeu.** Durée des clips et bande passante changent d'un jeu à l'autre (Belize s'arrête à 4 kHz, Savane à 8 kHz) ; des positifs d'un jeu face aux négatifs d'un autre apprendraient le jeu, pas la cible. Chaque jeu retenu a donc les deux, sauf HTS-Forest (fond seul) et ses négatifs ne sont alors que des négatifs de plus.
- **Doublons retirés** par empreinte des octets (BLAKE2), le premier rencontré gardé (ordre : celui des jeux ci-dessous). Deux copies aux étiquettes différentes (même clip dans pos/ et neg/) sont écartées toutes deux, « doublon contradictoire » (lot 11b de l'audit de portabilité, S31) ; aucun des 82 doublons de Gunshot, Rain et Kwata ne l'est. Un même son sous d'autres octets (WAV et FLAC, métadonnées réécrites) est reconnu à ses échantillons décodés et gardé une seule fois (S32 ; relevé à blanc du 22/12/2026 : 2 tirs du Belize, du même jour donc du même point ; aucun entre deux jeux, aucun dans Rain ni Kwata). Limite : un son réencodé avec perte (MP3 republié à un autre débit), recoupé ou rééchantillonné n'est pas détecté.
- **Noms refaits** `<jeu>-<chemin d'origine>`, `_` remplacés par `-` (deux sources qui ne diffèrent que par _, -, espace, point ou accent : la seconde prend un suffixe `-2`, S27 ; une destination rangée par un passage précédent n'est reprise que si elle tient le même contenu, octets ou, pour un FLAC décodé, empreinte de la source à la provenance : un ordre de lecture changé ne met pas l'étiquette d'une source sur l'audio de l'autre) : uniques dans le détecteur (l'inventaire tient deux noms égaux sous deux sites pour la copie d'un relevé) et hors du motif Song Meter, qui prendrait un préfixe du nom pour le micro.
- **WAV en lien dur** (même disque que `data/external`, aucune copie), **MP3 décodé en FLAC** (l'inventaire ne lit que WAV et FLAC ; depuis le 11/12, `kit <détecteur> convertir` passe un MP3 ou un OGG en WAV, drapeau `lossy_source`, et l'inventaire compte par extension les fichiers audio qu'il n'a pas lus), **M4A sauté** quand le jeu a été préparé, faute de décodeur AAC ; depuis le 22/12/2026, le script (et `convertir`) les décode en 16 bits, comme l'AAC et le WMA, si ffmpeg est sur la machine, installé ou apporté par `uv run --with imageio-ffmpeg python scripts/tirs_pluie_kwata/preparer_jeux.py …`.

## Gunshot (cible `coup_de_feu`)

| jeu | fichiers | durée | positifs | négatifs (étiquette) | points | rôle |
|---|---|---|---|---|---|---|
| belize | 8 216 | 9,1 h | 746 | 7 470 (`fond`) | jours | le plus proche de notre cas : forêt du Belize, détecteur embarqué |
| savane | 2 316 | 1,3 h | 200 | 2 116 (`orage`) | arme × distance, enregistrement d'orage | rappel selon la distance (10 à 350 m) ; sosies |
| vietnam | 729 | 0,6 h | 87 | 642 (`bruit`) | enregistrement | transfert : autre forêt, autre équipe |
| albufera | 226 | 0,2 h | 55 | 171 (`fond`) | 1 | petit test interne |
| **total** | **11 487** | **11,2 h** | **1 088** | **10 399** | | |

Doublons retirés : 1 tir du Belize. Contrôle audio du clic 1 : 46 clips muets (RMS sous −70 dBFS) ; les 35 bruits du Vietnam parmi eux sont écartés, mais les 11 tirs muets (7 de Savane, tous à 350 m, 4 du Vietnam) sont gardés, comme tout enregistrement où la cible est entendue. Petit biais dans le jeu vietnam : un clip très faible y est plus souvent un tir.

- **Belize** (Katsis et al. 2022) : clips de 4 s, 8 kHz, classe par dossier. Ni site ni enregistreur dans les données : le point est le **jour**, décodé de l'horodatage hexadécimal du nom (69 + 27 jours de tirs). Le découpage officiel partage des jours entre entraînement et validation : ignoré, les deux parties sont réunies. Fond tiré au hasard (graine 20261207) à **10 par tir** au lieu de 47 : il contient les faux positifs du détecteur embarqué, donc des négatifs durs ; 10 par tir suffisent à la comparaison et divisent par 4 l'encodage et le benchmark. 2 fichiers vides écartés.
- **Vietnam** (Vu et al. 2024) : sous-ensemble « unbalanced » seul ; l'autre sous-ensemble redistribue les mêmes clips et contient 510 tirs du Belize (empreintes identiques). Point = enregistrement d'origine (date et heure du nom) : les découpages officiels fuient d'un enregistrement à l'autre. Bruits en `custom_bruit` (3 enregistrements seulement). **Limite : la durée seule y sépare les classes** (bruits tous de 3,00 s, tirs de 3,36 à 6,85 s ; AP de la durée 1,000, S87 de l'audit de portabilité du 09/12) : Perch voit 2 s de zéros pour un bruit, BirdNET une fenêtre pour un bruit et 2,2 pour un tir ; une tête validée par point peut apprendre la durée. Le clic 1 le dit (`pipeline.duration_warnings`) ; le jeu rangé n'est pas recoupé, il se lit donc à part, comme jeu tenu à l'écart. Pour lever la limite : `--projet Gunshot --duree-fixe vietnam=3 --appliquer` (22/12/2026) range les 729 clips recoupés à 3,00 s sous un nom en `-3s` ; retirer les anciens de `audio/vietnam/`. L'inventaire n'efface rien : dans la base actuelle, les anciens clips resteraient à côté des nouveaux ; repartir donc d'une base neuve pour Gunshot (clic 1, encodage). La fenêtre gardée tient le moment le plus fort du clip et 1 s après lui, à une place tirée au hasard. Essai dans un détecteur jetable : AP de la durée 0,119, soit la part de tirs ; AP de la place du moment fort 0,139 au plus. Limite : le moment le plus fort est supposé être le tir, sans écoute.
- **Albufera** (EUSIPCO 2023) : 55 tirs de chasse, 171 fonds, un seul enregistreur, donc un seul point. Pas de licence publiée : usage interne seulement.
- **Savane** (Wirén et Nordenram 2025) : tirs à 10, 50, 150 et 350 m de trois armes, en fenêtres de 2 s décalées de 1 s ; une fenêtre sur deux gardée (aucun recouvrement), point = dossier arme × distance. Orages (6 enregistrements, 21 204 extraits) en sosies `custom_orage`, un extrait sur 10.
- **Écartés** :
  - Kabealo et al. 2023 : tirs datés à l'instant près, mais les étiquettes manquent des tirs (deux canaux du même réseau ne comptent pas les mêmes) : du fond posé entre les tirs serait faux. À importer à part en mode partiel (`kit gunshot import-annotations --partiel`), plus tard, et jamais en test (un seul stand de tir).
  - C3GD : tirs seuls, coupés à 0,5-1 s autour de l'impulsion, sans fond ; source d'augmentation, pas de comparaison.
  - Philippines : tirs non datés dans des fichiers de 7 à 25 s, plusieurs par fichier ; à repérer d'abord.
  - FSD50K et Nouabalé-Ndoki : audio non téléchargé.

## Rain (cible `pluie`)

| jeu | fichiers | durée | positifs | négatifs (étiquette) | points | rôle |
|---|---|---|---|---|---|---|
| hardrain-bresil | 1 921 | 8,0 h | 1 421 | 500 (`fond`) | sites | pluie forte sous forêt amazonienne |
| hardrain-java | 2 000 | 8,3 h | 1 500 | 500 (`fond`) | sites | pluie forte, autre continent |
| edansa | 1 397 | 3,9 h | 705 | 692 (`eau` 92, `vent` 300, `insectes` 300) | région-site / enregistreur | sosies étiquetés |
| beambient | 1 418 | 2,0 h | 408 | 1 010 (`fond` 418, `anthropophonie` 402, `vent` 190) | parcelles | forêt tempérée |
| htsforest | 951 | 1,3 h | 0 | 951 (`fond` 516, `anthropophonie` 435) | paquets | fond seul |
| esc50 | 360 | 0,5 h | 40 | 320 (huit sosies, 40 chacun) | plis officiels | sosies propres, prises proches |
| xavier2024 | 3 | 3 min | 2 | 1 (`fond`) | 1 | contrôle amazonien |
| **total** | **8 050** | **24,0 h** | **4 076** | **3 974** | | |

Doublons retirés : 79 dans hardrain-bresil, 1 dans htsforest. 201 fins de clips EDANSA en `pluie_uncertain`. Contrôle audio du clic 1 : 222 clips muets, tous du fond de BE-Ambient (dossier Silence), écartés ; il reste 7 828 enregistrements.

- **hardRain** (Metcalf et al. 2020) : fichiers de 15 s, pluie forte ou ciel clair, Brésil et Java en **deux jeux** (deux continents, deux équipes). Point = préfixe du nom (site d'enregistrement). 79 fichiers en double dans le jeu brésilien (paires B261T8/T9) retirés. Limite : la cible de hardRain est la pluie **forte** ; la pluie faible n'y est ni positive ni négative.
- **EDANSA** (Alaska) : clips de 10 s tirés par groupe (pluie 705, eau 92, vent 300, insectes 300). Point = région-site / enregistreur. Quand l'étiquette couvre moins que le clip (201 clips, colonne `Length`), la fin est `pluie_uncertain`.
- **BE-Ambient** et **HTS-Forest** (CoarseSoundNet) : étiquettes Anth/Bio/Geo/Sil. Dossier `Rain` → pluie, `Wind` → `custom_vent` ; un clip Geo = 1 hors de ces dossiers (vent, eau et pluie mêlés) est sauté ; les autres sont du fond (`custom_anthropophonie` s'il y a de l'activité humaine). Point = parcelle (BE-Ambient) ou paquet de validation (HTS-Forest). HTS-Forest n'a aucun positif.
- **ESC-50** : `rain` (40) en positif, huit sosies en `custom_<classe>` (gouttes, eau versée, feu qui crépite, vagues, vent, insectes, grillons, chasse d'eau). Point = pli officiel (les extraits d'un même enregistrement Freesound y sont dans le même pli). `thunderstorm` sauté : de l'orage avec ou sans pluie audible.
- **Xavier et al. 2024** (Mamirauá) : trois minutes d'exemple (sans pluie, pluie légère, pluie forte). Le seul jeu d'Amazonie à pluie mesurée ; l'audio de ses milliers de fichiers n'est pas publié.

## Kwata (cible `kwata`)

| jeu | fichiers | durée | positifs (*Ateles*) | négatifs (étiquette) | points | rôle |
|---|---|---|---|---|---|---|
| inaturalist | 55 | 2,0 h | 21 (dont 3 *A. paniscus*) | 34 (`sapajus` 18, `alouatta` 7, `saimiri` 6, `saguinus` 3) | pays / auteur | sons de terrain, Guyane comprise pour les sosies |
| tierstimmenarchiv | 78 | 2,7 h | 22, plus 6 de Dresde en `kwata_uncertain` | 50 (`cebus` 31, `saimiri` 13, `pithecia` 6) | zoo / bande | zoos, prises proches |
| observation-org | 3 | 2 min | 0 | 3 (`alouatta`) | pays / auteur | sosie de Guyane |
| sauim | 11 | 3,1 h | 0 | 11 (`saguinus` 10, `fond` 1) | 1 | fond de forêt urbaine (Manaus) |
| **total** | **147** | **7,9 h** | **43** | **98** | | |

Sautés : 74 M4A et 1 faux MP3 (de l'AAC) d'iNaturalist ; 1 doublon du Tierstimmenarchiv. Avec 43 positifs, dont 8 *A. paniscus* au mieux, la comparaison Kwata est un premier regard : l'intervalle de son AP sera large. Contrôle audio du clic 1 : 1 enregistrement de Sauim muet, écarté.

- **Positifs au niveau du genre** : tout *Ateles* est `kwata`. En Guyane, *A. paniscus* est le seul *Ateles* ; un détecteur qui sonne pour un autre *Ateles* ne se trompera donc pas chez nous, et il n'y a que 8 enregistrements publics d'*A. paniscus*. Limite : les cris diffèrent peut-être d'une espèce à l'autre (non mesuré).
- **Étiquettes faibles** : un enregistrement iNaturalist ou de zoo contient des silences entre les cris, notés `kwata` comme le reste. Les scores par fenêtre en sont tirés vers le bas ; le score par fichier (maximum des fenêtres) ne l'est pas.
- **iNaturalist** et **observation.org** : point = pays / auteur (un auteur enregistre souvent plusieurs fois la même troupe). **Tierstimmenarchiv** (zoos allemands) : point = zoo / bande d'archive ; une fiche sans lieu (11, dont 10 de Tembrock) va sous `lieu-inconnu-<auteur>` (S29 ; jusqu'au lot 11b : `nan/nan`). Les *Ateles* de Dresde sont `kwata_uncertain` (espèce douteuse sur la fiche).
- **Sosies** : *Alouatta*, *Sapajus*/*Cebus*, *Saimiri*, *Saguinus*, *Chiropotes*, *Pithecia* en `custom_<genre>` ; Sauim (*Saguinus bicolor*, parc de Manaus, hors aire des *Ateles*) avec son fond.
- **74 fichiers M4A sautés** (dont 5 des 8 *A. paniscus* et 37 des 49 *A. geoffroyi*) : ils se décodent depuis le 22/12/2026 avec ffmpeg (4 essayés, lus à 48 kHz). Relancer le script par `uv run --with imageio-ffmpeg python scripts/tirs_pluie_kwata/preparer_jeux.py --projet Kwata --appliquer`, puis le clic 1 et l'encodage.
- **Contamination** : Perch 2.0 a appris sur iNaturalist et le Tierstimmenarchiv (`protocole.md`) ; ses logits et ses embeddings sont optimistes sur ces jeux.

## Rejouer

```powershell
uv run python scripts/tirs_pluie_kwata/preparer_jeux.py --projet Tous
uv run python scripts/tirs_pluie_kwata/preparer_jeux.py --projet Tous --appliquer
```

Sans `--appliquer`, le script compte ce qu'il ferait et n'efface rien (S30). Avec, il ne réécrit pas un fichier déjà rangé ; les tables sont réécrites. Il lit tous les octets pour les empreintes : ≈ 12 min pour Rain. Il compte les fichiers qu'un passage précédent a rangés sous un jeu et qu'il ne range plus (point renommé) : à retirer à la main avant le clic 1, sinon l'inventaire les garde. Kwata, au prochain `--appliquer` : les 11 fiches sans lieu du Tierstimmenarchiv passent de `tierstimmenarchiv/nan/nan/` à `tierstimmenarchiv/lieu-inconnu-<auteur>/`, retirer l'ancien dossier.

Jeux d'une autre cible (F46) : écrire un manifeste CSV (`fichier, jeu, site, micro, label`, et facultatifs `debut, fin, base` ; modèle : `--projet Kwata --ecrire-manifeste <dossier>`), puis `uv run python scripts/tirs_pluie_kwata/preparer_jeux.py --manifeste jeux.csv --detecteur <nom ou chemin> --appliquer`. Mêmes règles (lien dur, empreinte, nom refait, tables, provenance) ; la provenance de chaque jeu se déclare dans `annotations.provenances` du `detecteur.yaml`, lue par `comparer.py`.
