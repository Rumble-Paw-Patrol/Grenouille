# Jeux annotés publics importés dans Gunshot, Rain et Kwata

Ce que `scripts/tirs_pluie_kwata/preparer_jeux.py` range dans chaque détecteur, et pourquoi. Le script lit les jeux téléchargés dans `data/external/` (sources et licences : le `SOURCE.md` de chaque dossier), pose l'audio sous `F:/data/detecteurs/<Nom>/audio/<jeu>/<site>/<micro>/` et écrit une table par jeu dans `detecteurs/<Nom>/annotations_recues/`, que le clic 1 importe. Les tables et l'audio ne sont pas versionnés (données) ; la provenance de chaque fichier (chemin d'origine, empreinte) est dans `F:/data/detecteurs/<Nom>/provenance/`. Ces jeux servent à **comparer des concurrents** (logits de Perch, têtes sur embeddings), pas à juger un détecteur pour nos sites : aucun ne vient de Guyane, aucun d'un Song Meter de l'ONF.

**Corrections du 01/01/2027.** Les recettes ci-dessous sont celles de `preparer_jeux.py` corrigé : elles valent pour un nouvel import. Les bases déjà sur le disque, importées le 11/12/2026, ont encore les anciens points et les anciennes étiquettes tant que la table de corrections n'y est pas passée (« Corriger les bases déjà importées », plus bas). Les tableaux donnent l'import du 11/12 ; quand la correction change un nombre, il est écrit « ancien → corrigé ».

## Règles communes

- **Un jeu public = un dossier `<jeu>`.** La comparaison tient chaque jeu à l'écart à tour de rôle (`comparer.py`, colonne « jeu tenu à l'écart ») : c'est la mesure hors site.
- **Le point (`site/micro`) est l'unité de fuite du jeu** : la validation croisée du clic 2 groupe ses plis par point, et l'intervalle de confiance de la comparaison tire les points. Un point trop fin (un fichier) laisserait passer les extraits d'un même enregistrement des deux côtés d'un pli. Un point n'est donc ni une classe (« Clear »), ni un paquet de livraison (HTS-Forest), ni une distance au tireur quand le même tir y est enregistré deux fois (Savane), ni un numéro d'appareil quand le jeu se groupe par auteur (iNaturalist).
- **Étiquettes de clip entier.** Aucun de ces jeux ne date ses événements dans le fichier (sauf Kabealo, écarté plus bas) : la cible couvre tout le fichier. Une fenêtre de pluie forte de 15 s est de la pluie d'un bout à l'autre ; une fenêtre d'un clip de tir de 4 s contient le tir, mais pas forcément au milieu.
- **Négatifs en `custom_<nom>`** : `fond` pour l'ambiance sans la cible, le nom du sosie sinon (`vent`, `orage`, `alouatta`…). L'import les garde tels quels et `dataset.interval_labels` leur donne y = 0 : ce sont des négatifs de l'apprentissage et de l'évaluation. Un doute devient `<cible>_uncertain`, écarté des deux.
- **Positifs et négatifs du même jeu.** Durée des clips et bande passante changent d'un jeu à l'autre (Belize s'arrête à 4 kHz, Savane à 8 kHz) ; des positifs d'un jeu face aux négatifs d'un autre apprendraient le jeu, pas la cible. Chaque jeu retenu a donc les deux, sauf HTS-Forest (fond seul) et ses négatifs ne sont alors que des négatifs de plus.
- **Doublons retirés** par empreinte des octets (BLAKE2), le premier rencontré gardé (ordre : celui des jeux ci-dessous). Deux copies aux étiquettes différentes (même clip dans pos/ et neg/) sont écartées toutes deux, « doublon contradictoire » (lot 11b de l'audit de portabilité, S31) ; aucun des 82 doublons de Gunshot, Rain et Kwata ne l'est. Un même son sous d'autres octets (WAV et FLAC, métadonnées réécrites) est reconnu à ses échantillons décodés et gardé une seule fois (S32 ; relevé à blanc du 22/12/2026 : 2 tirs du Belize, du même jour donc du même point ; aucun entre deux jeux, aucun dans Rain ni Kwata). Limite : un son réencodé avec perte (MP3 republié à un autre débit), recoupé ou rééchantillonné n'est pas détecté ; les extraits de bandes du Tierstimmenarchiv le sont par leur fiche (voir Kwata).
- **Noms refaits** `<jeu>-<chemin d'origine>`, `_` remplacés par `-` (deux sources qui ne diffèrent que par _, -, espace, point ou accent : la seconde prend un suffixe `-2`, S27 ; une destination rangée par un passage précédent n'est reprise que si elle tient le même contenu, octets ou, pour un FLAC décodé, empreinte de la source à la provenance : un ordre de lecture changé ne met pas l'étiquette d'une source sur l'audio de l'autre) : uniques dans le détecteur (l'inventaire tient deux noms égaux sous deux sites pour la copie d'un relevé) et hors du motif Song Meter, qui prendrait un préfixe du nom pour le micro.
- **WAV en lien dur** (même disque que `data/external`, aucune copie), **MP3 décodé en FLAC** (l'inventaire ne lit que WAV et FLAC ; depuis le 11/12, `kit <détecteur> convertir` passe un MP3 ou un OGG en WAV, drapeau `lossy_source`, et l'inventaire compte par extension les fichiers audio qu'il n'a pas lus), **M4A sauté** quand le jeu a été préparé, faute de décodeur AAC ; sans ffmpeg, `--decodes <dossier>` prend les WAV du même nom décodés par Windows (`scripts/etude_kwata/decoder_m4a.ps1`, depuis le 01/01/2027) ; depuis le 22/12/2026, le script (et `convertir`) les décode en 16 bits, comme l'AAC et le WMA, si ffmpeg est sur la machine, installé ou apporté par `uv run --with imageio-ffmpeg python scripts/tirs_pluie_kwata/preparer_jeux.py …`.

## Gunshot (cible `coup_de_feu`)

| jeu | fichiers | durée | positifs | négatifs (étiquette) | points | rôle |
|---|---|---|---|---|---|---|
| belize | 8 216 | 9,1 h | 746 | 7 470 → 7 469 (`fond`), 1 douteux | jours | le plus proche de notre cas : forêt du Belize, détecteur embarqué |
| savane | 2 316 | 1,3 h | 200 | 2 116 (`orage`) | 18 → 5 : deux séances de tir, trois dates d'orage | rappel selon la distance (10 à 350 m) ; sosies |
| vietnam | 729 | 0,6 h | 87 | 642 (`bruit`) | 59 enregistrements | transfert : autre forêt, autre équipe |
| albufera | 226 | 0,2 h | 55 | 171 (`fond`) | 1 | petit test interne |
| **total** | **11 487** | **11,2 h** | **1 088** | **10 399** | | |

Doublons retirés : 1 tir du Belize. Contrôle audio du clic 1 : 46 clips muets (RMS sous −70 dBFS) ; les 35 bruits du Vietnam parmi eux sont écartés, mais les 11 tirs muets (7 de Savane, tous à 350 m, 4 du Vietnam) sont gardés, comme tout enregistrement où la cible est entendue. Petit biais dans le jeu vietnam : un clip très faible y est plus souvent un tir.

- **Belize** (Katsis et al. 2022) : clips de 4 s, 8 kHz, classe par dossier. Ni site ni enregistreur dans les données : le point est le **jour**, décodé de l'horodatage hexadécimal du nom (69 + 27 jours de tirs). Le découpage officiel partage des jours entre entraînement et validation : ignoré, les deux parties sont réunies. Fond tiré au hasard (graine 20261207) à **10 par tir** au lieu de 47 : il contient les faux positifs du détecteur embarqué, donc des négatifs durs ; 10 par tir suffisent à la comparaison et divisent par 4 l'encodage et le benchmark. 2 fichiers vides écartés. Un fond daté de la même seconde qu'un tir est noté `coup_de_feu_uncertain` (1 clip) : un autre enregistreur a pu entendre ce tir. Par ailleurs 271 des 746 tirs partagent leur seconde avec un autre (105 secondes, plusieurs enregistreurs) : même jour, donc même point, aucune fuite, mais les 746 clips ne sont pas 746 tirs différents.
- **Vietnam** (Vu et al. 2024) : sous-ensemble « unbalanced » seul ; l'autre sous-ensemble redistribue les mêmes clips et contient 510 tirs du Belize (empreintes identiques). Point = enregistrement d'origine (date et heure du nom) : les découpages officiels fuient d'un enregistrement à l'autre. Bruits en `custom_bruit` (3 enregistrements seulement). **Limite : la durée seule y sépare les classes** (bruits tous de 3,00 s, tirs de 3,36 à 6,85 s ; AP de la durée 1,000, S87 de l'audit de portabilité du 09/12) : Perch voit 2 s de zéros pour un bruit, BirdNET une fenêtre pour un bruit et 2,2 pour un tir ; une tête validée par point peut apprendre la durée. Le clic 1 le dit (`pipeline.duration_warnings`). **Depuis le 01/01/2027, la recette recoupe d'office les 729 clips à 3,00 s**, sous un nom en `-3s` (`--duree-fixe vietnam=0` rend les durées d'origine). Le jeu rangé le 11/12 n'est pas recoupé : il se lit donc à part, comme jeu tenu à l'écart. L'inventaire n'efface rien : dans la base actuelle, les anciens clips resteraient à côté des nouveaux ; repartir donc d'une base neuve pour Gunshot (clic 1, encodage). La fenêtre gardée tient le moment le plus fort du clip et 1 s après lui, à une place tirée au hasard. Essai dans un détecteur jetable : AP de la durée 0,119, soit la part de tirs ; AP de la place du moment fort 0,139 au plus. Limite : le moment le plus fort est supposé être le tir, sans écoute.
- **Albufera** (EUSIPCO 2023) : 55 tirs de chasse, 171 fonds, un seul enregistreur, donc un seul point. Pas de licence publiée : usage interne seulement.
- **Savane** (Wirén et Nordenram 2025) : tirs à 10, 50, 150 et 350 m de trois armes, en fenêtres de 2 s décalées de 1 s ; une fenêtre sur deux gardée (aucun recouvrement), Orages (6 enregistrements, 21 204 extraits) en sosies `custom_orage`, un extrait sur 10. **Point = séance** : les mêmes tirs ont été enregistrés à deux distances à la fois. Sur l'horloge des fichiers, le même coup est 239 à 241 s plus tard à 50 m qu'à 10 m, et 124 à 125 s plus tôt à 350 m qu'à 150 m, pour les trois armes : 89 des 90 extraits pris à la plus grande distance de chaque paire sont la seconde prise d'un tir déjà présent, et les 200 extraits ne montrent qu'environ 111 moments de tir. Les deux prises restent (la distance est dans le nom du fichier) mais sont au même point : `tirs-pres` (10 et 50 m) et `tirs-loin` (150 et 350 m). Les orages se groupent par date (6, 23 et 27 octobre). Limite : les décalages sont lus dans les noms, personne n'a réécouté ; et avec deux points de tir, l'intervalle de confiance de Savane seule ne vaut plus rien.
- **Écartés** :
  - Kabealo et al. 2023 : tirs datés à l'instant près, mais les étiquettes manquent des tirs (deux canaux du même réseau ne comptent pas les mêmes) : du fond posé entre les tirs serait faux. À importer à part en mode partiel (`kit gunshot import-annotations --partiel`), plus tard, et jamais en test (un seul stand de tir).
  - C3GD : tirs seuls, coupés à 0,5-1 s autour de l'impulsion, sans fond ; source d'augmentation, pas de comparaison.
  - Philippines : tirs non datés dans des fichiers de 7 à 25 s, plusieurs par fichier ; à repérer d'abord.
  - FSD50K et Nouabalé-Ndoki : audio non téléchargé.

## Rain (cible `pluie`)

| jeu | fichiers | durée | positifs | négatifs (étiquette) | points | rôle |
|---|---|---|---|---|---|---|
| hardrain-bresil | 1 921 | 8,0 h | 1 421 | 500 (`fond`) | 14 → 13 enregistreurs | pluie forte sous forêt amazonienne |
| hardrain-java | 2 000 | 8,3 h | 1 500 | 500 (`fond`) | 10 enregistreurs | pluie forte, autre continent |
| edansa | 1 397 | 3,9 h | 705 | 692 (`eau` 92, `vent` 300, `insectes` 300) | région-site / enregistreur | sosies étiquetés |
| beambient | 1 418 | 2,0 h | 408 | 1 010 (`fond` 418, `anthropophonie` 402, `vent` 190) | parcelles | forêt tempérée |
| htsforest | 951 | 1,3 h | 0 | 951 (`fond` 516, `anthropophonie` 435) | 5 paquets → 1 point | fond seul |
| esc50 | 360 | 0,5 h | 40 | 320 (huit sosies, 40 chacun) | plis officiels | sosies propres, prises proches |
| xavier2024 | 3 | 3 min | 2 | 1 (`fond`) | 1 | contrôle amazonien |
| **total** | **8 050** | **24,0 h** | **4 076** | **3 974** | | |

Doublons retirés : 79 dans hardrain-bresil, 1 dans htsforest. 201 fins de clips EDANSA en `pluie_uncertain`. Contrôle audio du clic 1 : 222 clips muets, tous du fond de BE-Ambient (dossier Silence), écartés ; il reste 7 828 enregistrements.

- **hardRain** (Metcalf et al. 2020) : fichiers de 15 s, pluie forte ou ciel clair, Brésil et Java en **deux jeux** (deux continents, deux équipes). Point = enregistreur, lu dans le nom. Au Brésil, les 500 fichiers sans pluie commencent par « Clear_ », que la première recette prenait pour un site : ils viennent de trois enregistreurs (B399T7 291, B69T8 190, B160T10 19) et y retournent. 79 fichiers en double retirés : B261T8 et B261T9 ont les mêmes octets à toutes leurs heures communes (79 sur 79), c'est donc un seul enregistreur sous deux noms, un seul point `B261T8-ou-T9`. À Java, les 500 fichiers sans pluie viennent tous de B01, à une autre date que sa pluie : ce n'est pas une erreur d'import, mais le lieu y sépare presque les classes. Limite : la cible de hardRain est la pluie **forte** ; la pluie faible n'y est ni positive ni négative.
- **EDANSA** (Alaska) : clips de 10 s tirés par groupe (pluie 705, eau 92, vent 300, insectes 300). Point = région-site / enregistreur. Quand l'étiquette couvre moins que le clip (201 clips, colonne `Length`), la fin est `pluie_uncertain`. 237 clips de pluie portent aussi l'étiquette « silence » dans la table d'origine : contradiction apparente, laissée telle quelle (sans doute une pluie très faible), à écouter avant de s'en servir comme pluie franche.
- **BE-Ambient** et **HTS-Forest** (CoarseSoundNet) : étiquettes Anth/Bio/Geo/Sil. Dossier `Rain` → pluie, `Wind` → `custom_vent` ; un clip Geo = 1 hors de ces dossiers (vent, eau et pluie mêlés) est sauté ; les autres sont du fond (`custom_anthropophonie` s'il y a de l'activité humaine). Point = parcelle (BE-Ambient). Pour HTS-Forest, un seul point `enregistreur-inconnu` : ses « paquets de validation » sont des lots d'étiquetage, pas des lieux (86 jours et 10 instants se retrouvent dans deux paquets), et le lieu n'est donné nulle part. HTS-Forest n'a aucun positif.
- **ESC-50** : `rain` (40) en positif, huit sosies en `custom_<classe>` (gouttes, eau versée, feu qui crépite, vagues, vent, insectes, grillons, chasse d'eau). Point = pli officiel (les extraits d'un même enregistrement Freesound y sont dans le même pli). `thunderstorm` sauté : de l'orage avec ou sans pluie audible.
- **Xavier et al. 2024** (Mamirauá) : trois minutes d'exemple (sans pluie, pluie légère, pluie forte). Le seul jeu d'Amazonie à pluie mesurée ; l'audio de ses milliers de fichiers n'est pas publié.

## Kwata (cible `kwata`)

| jeu | fichiers | durée | positifs (*Ateles*) | négatifs (étiquette) | points | rôle |
|---|---|---|---|---|---|---|
| inaturalist | 55 | 2,0 h | 21 (dont 3 *A. paniscus*) | 34 (`sapajus` 18, `alouatta` 7, `saimiri` 6, `saguinus` 3) | pays / auteur (32 → 30) | sons de terrain, Guyane comprise pour les sosies |
| tierstimmenarchiv | 78 | 2,7 h | 22 → 18, et 6 → 16 en `kwata_uncertain` (6 de Dresde, 10 extraits de bandes) | 50 → 44 (`cebus` 29, `saimiri` 10, `pithecia` 5) | zoo / bande (50) | zoos, prises proches |
| observation-org | 3 | 2 min | 0 | 3 (`alouatta`) | pays / auteur | sosie de Guyane |
| sauim | 11 | 3,1 h | 0 | 11 (`saguinus` 10, `fond` 1) | 1 → 3 lieux | fond de forêt urbaine (Manaus) |
| **total** | **147** | **7,9 h** | **43 → 39** | **98 → 92** | | |

Sautés : 74 M4A et 1 faux MP3 (de l'AAC) d'iNaturalist ; 1 doublon du Tierstimmenarchiv. Avec 43 positifs (39 après correction), dont 8 *A. paniscus* au mieux, la comparaison Kwata est un premier regard : l'intervalle de son AP sera large. Contrôle audio du clic 1 : 1 enregistrement de Sauim muet, écarté.

- **Positifs au niveau du genre** : tout *Ateles* est `kwata`. En Guyane, *A. paniscus* est le seul *Ateles* ; un détecteur qui sonne pour un autre *Ateles* ne se trompera donc pas chez nous, et il n'y a que 8 enregistrements publics d'*A. paniscus*. Limite : les cris diffèrent peut-être d'une espèce à l'autre (non mesuré).
- **Étiquettes faibles** : un enregistrement iNaturalist ou de zoo contient des silences entre les cris, notés `kwata` comme le reste. Les scores par fenêtre en sont tirés vers le bas ; le score par fichier (maximum des fenêtres) ne l'est pas.
- **iNaturalist** et **observation.org** : point = pays / auteur (un auteur enregistre souvent plusieurs fois la même troupe). Quatre sons de Guyane avaient pour micro le numéro de leur AudioMoth : ils reprennent leur auteur. Deux comptes dont les fichiers portent le numéro du même appareil font un seul point, avec leurs autres sons. Une fiche sans pays prend celui des autres sons de l'auteur.
- **Tierstimmenarchiv** (zoos allemands) : point = zoo / bande d'archive ; une fiche sans lieu (11, dont 10 de Tembrock ; rangées sous `nan/nan` le 11/12) est un extrait monté, et sa fiche nomme la bande d'où il vient. Pour 10 des 11, cette bande est déjà dans le jeu : l'extrait répète le même son. Un nouvel import l'écarte ; dans la base existante, il passe au point de sa bande et en `kwata_uncertain`, quelle que soit son espèce, ce qui le retire de l'apprentissage et de l'évaluation. Quatre étaient comptés positifs, dont trois tirés de bandes de Dresde elles-mêmes douteuses. Le onzième (TSA:1297), dont la bande manque, reste un positif sous `lieu-inconnu-<auteur>`. Les *Ateles* de Dresde sont `kwata_uncertain` (espèce douteuse sur la fiche). Limite : la comparaison des sons ne confirme nettement que 3 des 4 copies positives ; pour les autres, la preuve est la fiche.
- **Durées** : les *Sapajus* d'iNaturalist durent 355 s en moyenne, les kwatas 24 s. Un score pris au maximum des fenêtres a donc plus d'occasions de monter sur un *Sapajus* ; l'import n'y peut rien, le lire avec la comparaison.
- **Sosies** : *Alouatta*, *Sapajus*/*Cebus*, *Saimiri*, *Saguinus*, *Chiropotes*, *Pithecia* en `custom_<genre>` ; Sauim (*Saguinus bicolor*, Manaus, hors aire des *Ateles*) avec son fond. Ses fichiers viennent de trois lieux et non d'un : le parc du Mindu, le Bosque da Ciência (`Sauim.wav`) et un lieu que le dépôt ne donne pas (`Background.wav`).
- **74 fichiers M4A sautés** (dont 5 des 8 *A. paniscus* et 37 des 49 *A. geoffroyi*) : ils se décodent depuis le 22/12/2026 avec ffmpeg, ou sans rien installer avec Windows (`scripts/etude_kwata/decoder_m4a.ps1`, les 74 lus le 01/01/2027) puis `uv run python scripts/tirs_pluie_kwata/preparer_jeux.py --projet Kwata --decodes <dossier des WAV> --appliquer`, le clic 1 et l'encodage. Relevé à blanc du 01/01/2027 avec ces WAV : iNaturalist passe de 55 à 127 fichiers et de 21 à 67 *Ateles* (2 doublons, 1 faux MP3 illisible), soit 209 fichiers et 85 positifs pour Kwata.
- **Contamination** : Perch 2.0 a appris sur iNaturalist et le Tierstimmenarchiv (`protocole.md`) ; ses logits et ses embeddings sont optimistes sur ces jeux.

## Rejouer

```powershell
uv run python scripts/tirs_pluie_kwata/preparer_jeux.py --projet Tous
uv run python scripts/tirs_pluie_kwata/preparer_jeux.py --projet Tous --appliquer
```

Sans `--appliquer`, le script compte ce qu'il ferait et n'efface rien (S30). Avec, il ne réécrit pas un fichier déjà rangé ; les tables sont réécrites. Il lit tous les octets pour les empreintes : ≈ 12 min pour Rain. Il compte les fichiers qu'un passage précédent a rangés sous un jeu et qu'il ne range plus (point renommé) : à retirer à la main avant le clic 1, sinon l'inventaire les garde. **Un nouvel import part d'un dossier d'audio et d'une base vides** : plusieurs points ont changé de nom et le Vietnam a changé de fichiers le 01/01/2027, et l'inventaire garderait les anciens à côté des nouveaux.

Jeux d'une autre cible (F46) : écrire un manifeste CSV (`fichier, jeu, site, micro, label`, et facultatifs `debut, fin, base` ; modèle : `--projet Kwata --ecrire-manifeste <dossier>`), puis `uv run python scripts/tirs_pluie_kwata/preparer_jeux.py --manifeste jeux.csv --detecteur <nom ou chemin> --appliquer`. Mêmes règles (lien dur, empreinte, nom refait, tables, provenance) ; la provenance de chaque jeu se déclare dans `annotations.provenances` du `detecteur.yaml`, lue par `comparer.py`.

## Corriger les bases déjà importées

`scripts/tirs_pluie_kwata/corriger_bases.py` évite de tout réimporter. `produire` lit la base sans y écrire, la compare aux recettes corrigées et écrit une table : une ligne par valeur à changer, avec l'ancienne, la nouvelle, la raison et la source. `appliquer` copie la base et corrige la copie, après avoir vérifié chaque ancienne valeur ; une seule qui ne correspond pas, et rien n'est gardé. Une étiquette corrigée est une nouvelle version de l'extrait : l'ancienne reste lisible. L'audio et les embeddings ne bougent pas.

| base | valeurs | enregistrements | ce qui change |
|---|---|---|---|
| Kwata | 40 | 19 | 6 auteurs, 2 lieux de Sauim, 11 fiches sans lieu, 10 extraits de bandes passés en douteux |
| Rain | 3 334 | 1 667 | points de hardRain Brésil (716) et de HTS-Forest (951) |
| Gunshot | 4 633 | 2 317 | points de Savane (2 316), 1 fond du Belize passé en douteux |

Pour chaque base (`<base>` = `F:/data/detecteurs/<Nom>/data/db/detecteur.sqlite`, `<d>` = un dossier d'un autre disque), aucune fenêtre ni commande du kit ouverte sur ce détecteur, de l'étape 1 à la fin de l'étape 3 :

1. Vider le journal, puis sauvegarder : `uv run python -c "import sqlite3; print(sqlite3.connect('<base>').execute('PRAGMA wal_checkpoint(TRUNCATE)').fetchone())"`, qui doit afficher `(0, 0, 0)`, ou `(0, -1, -1)` pour une base déjà remplacée, qui n'a pas de journal ; puis `Copy-Item <base> <d>/<Nom>_avant.sqlite`.
2. Corriger une copie : `uv run python scripts/tirs_pluie_kwata/corriger_bases.py appliquer --projet <Nom> --corrections <d>/corrections_<Nom>.csv --copie <d>/<Nom>_corrigee.sqlite` (la table se refait par `produire --projet <Nom> --sortie <d>`).
3. Vérifier que `<base>-wal` est absent ou fait 0 octet (sinon, reprendre à l'étape 1), puis mettre la copie en place : `Copy-Item <d>/<Nom>_corrigee.sqlite <base>` ; puis refaire le benchmark des têtes (clic 2) et `comparer.py`, dont les scores par point datent des anciens points. Pour revenir en arrière, recopier la sauvegarde, après la même vérification.

Pourquoi vider le journal : SQLite range les dernières écritures dans un fichier voisin, `detecteur.sqlite-wal`, et un arrêt net du kit peut les y laisser. Copier la base seule les perdrait, et SQLite les rejouerait par-dessus la base corrigée, sans message. Si la commande affiche un premier chiffre différent de 0, ou l'erreur `database is locked`, un programme tient encore la base : le fermer et recommencer. Essayé le 01/01/2027 sur une base inventée de 500 lignes au journal plein : sans cette précaution, la correction est perdue ; avec elle, sauvegarde et correction sont complètes. Le 01/01/2027, les journaux des trois bases faisaient 0 octet.

Ce que la table ne fait pas : ajouter les 74 M4A de Kwata et recouper le Vietnam à 3 s. Il faut pour cela un nouvel import et un nouvel encodage.

## Ce que ces erreurs changent aux résultats publiés

Mesuré le 01/01/2027 par `scripts/tirs_pluie_kwata/mesurer_ecart.py`, avec Perch 2.0 seul, sur la base du 11/12 puis sur sa copie corrigée, par les mêmes fonctions que `comparer.py`. Contrôle : la base du 11/12 redonne à deux décimales les chiffres de `comparaison/Gunshot.md` et `comparaison/Kwata.md`. AP par fichier, moyenne des jeux aux deux classes ; entre crochets, intervalle à 95 % par 1 000 tirages avec remise des points à l'intérieur de chaque jeu (il ne dit rien d'un jeu nouveau).

| projet | mesure | base du 11/12 | base corrigée |
|---|---|---|---|
| Gunshot (4 jeux) | sortie de Perch, sans entraînement | 0,77 [0,72 ; 0,81] | 0,77 [0,71 ; 0,81] |
| Gunshot | logistique, CV par point | 0,75 [0,71 ; 0,81] | 0,69 [0,65 ; 0,79] |
| Gunshot, Savane seule | logistique, CV par point | 0,95 | 0,74 |
| Gunshot | logistique, jeu tenu à l'écart | 0,56 [0,49 ; 0,64] | 0,56 [0,48 ; 0,64] |
| Kwata (2 jeux) | maximum des six *Ateles* de Perch, sans entraînement | 0,81 [0,65 ; 0,91] | 0,80 [0,63 ; 0,90] |
| Kwata | logistique, CV par point | 0,79 [0,65 ; 0,91] | 0,82 [0,65 ; 0,92] |
| Kwata | logistique, jeu tenu à l'écart | 0,68 [0,53 ; 0,83] | 0,67 [0,51 ; 0,81] |

Effectifs : Gunshot 11 452 puis 11 451 fichiers, 1 088 tirs, 552 puis 539 points ; Kwata 140 puis 130 fichiers, 43 puis 39 positifs, 83 points (les points qui fusionnent et ceux qui se séparent se compensent).

- **La mesure qui compte, « jeu tenu à l'écart », ne bouge pas pour Perch** (0,01 au plus), ni sa sortie sans entraînement. Pour le kwata, les têtes sur BirdNET perdent 0,04 à 0,05 ([fiches](../modeles/projets/Kwata.md)). Le classement entre ces deux-là tient.
- **Un seul chiffre publié change vraiment : Savane en validation croisée par point, de 0,95 à 0,74.** Deux causes, que cette mesure ne sépare pas : le même tir n'est plus des deux côtés d'un pli, et la tête jugée sur une séance n'a plus appris les distances de cette séance. Toutes les têtes en « CV par point » de `comparaison/Gunshot.md` sont touchées, BirdNET compris ; elles ne sont pas recalculées ici.
- **Kwata** : les écarts sont très inférieurs à la largeur des intervalles. Avec 39 positifs, aucun ne veut dire qu'une méthode est meilleure.
- **Rain**, non recalculé : la CV par point et les intervalles de `comparaison/Rain.md` dépendent des anciens points. hardRain Brésil est déjà à 1,00 pour tous les concurrents entraînés, jeu tenu à l'écart compris, et HTS-Forest n'a pas de positif : un grand changement est peu probable, mais ce n'est pas mesuré.
- **Vietnam** n'est pas recoupé dans ces chiffres : ses clips gardent des durées propres à chaque classe. Pour la sortie de Perch, le recoupage à 3 s fait passer l'AP de 1,00 à 0,99 (`scripts/signal_tirs/RAPPORT.md`) ; pour les têtes entraînées, l'effet n'est pas mesuré.
