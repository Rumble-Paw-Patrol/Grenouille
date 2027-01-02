# D'où viennent les images du guide des tirs

Écrit le 1er janvier 2027, en autonomie. Programme : `scripts/guides_ecoute/tirs.py`. Ce tableau existe aussi en `sources.csv`, avec les dix extraits de la planche : ne l'ouvrez pas avant de vous être entraîné.

**Personne n'a réécouté ces sons ici.** Le contenu annoncé est celui que les auteurs de chaque jeu ont donné à leur fichier. Une étiquette fausse passerait donc dans le guide.

## Règle de choix, écrite avant de voir les images

1. **Candidats.** Tous les fichiers de la famille. Au-delà de 300, 300 tirés au hasard (graine 20270101). Les fichiers muets sont écartés (niveau moyen sous −70 dB). Un tir doit en plus avoir 0,2 s de son avant son moment le plus fort et 0,8 s après, pour qu'on voie l'attaque et la queue.
2. **Mesure.** De combien les 20 millisecondes les plus fortes dépassent le fond du fichier (sa médiane), entre 50 et 2 000 Hz, en décibels.
3. **Rang.** Le fichier du milieu (rang 50 %) pour chaque famille, et non le plus beau. Au Belize, aussi un tir fort (90 %) et un faible (10 %). Deux cas difficiles sont pris au rang 90 % de sons sans tir : S2 parmi les orages, S3 parmi les sons du Belize classés sans tir. Ce sont des sons qui sortent du fond autant qu'un tir. Au Belize, une partie des sons classés sans tir sont les fausses alertes d'un détecteur de tirs ; le jeu ne dit pas lesquelles.
4. **Un seul fichier par source** : même jour au Belize, même enregistrement au Vietnam, même son d'origine pour ESC-50, même séance en savane (sauf T1 à T4, pris exprès avec la même arme).
5. **Planche** : dix familles fixées d'avance, un fichier au hasard dans chacune, parmi les sources que le guide ne montre pas, dans un ordre tiré au sort. Les dix extraits sont montrés et joués sur 2 secondes, la durée du plus court fichier : à des durées différentes, les plus courts auraient tous été des tirs.
6. **Après avoir regardé les images**, un seul choix refusé : pour E5, `10meters_722_hunting_rifle_from_2096s_to_2098s.wav` commence après l'attaque. Le suivant du tirage l'a remplacé. La raison est dans le programme (`REFUS`).

## Comment lire les images

Spectrogramme calculé toutes les 4 millisecondes sur des tranches de 16 ms, de 0 à 8 kHz. Le noir est le maximum de chaque extrait, le blanc est à 50 dB en dessous ou plus bas : la noirceur ne se compare donc pas d'une image à l'autre. Dans une même figure, une seconde a partout la même largeur. La lecture par `tirs.py ecouter` ramène chaque extrait au même maximum.

## Extraits du guide

« Au-dessus du fond » est la mesure du point 2, faite sur le fichier entier. Pour P1 à P3, c'est celle du tir avant d'ajouter la pluie.

<!-- tableau écrit par tirs.py choisir -->

| Extrait | Contenu, selon les auteurs | Fichier, sous `data/external/` | Début montré | Au-dessus du fond | Choix | Source et licence |
|---|---|---|---|---|---|---|
| T1 | 10 m | `coups_de_feu/savane/shotgun10m/10meters_shotgun_from_645s_to_647s.wav` | 0,0 s | 24,8 dB | rang 50 % parmi 19 | Savane, Wirén et Nordenram 2025, CC BY 4.0 |
| T2 | 50 m | `coups_de_feu/savane/shotgun50m/50meters_shotgun_from_2907s_to_2909s.wav` | 0,0 s | 20,5 dB | rang 50 % parmi 21 | Savane, Wirén et Nordenram 2025, CC BY 4.0 |
| T3 | 150 m | `coups_de_feu/savane/shotgun150m/150meters_shotgun_from_639s_to_641s.wav` | 0,0 s | 21,7 dB | rang 50 % parmi 10 | Savane, Wirén et Nordenram 2025, CC BY 4.0 |
| T4 | 350 m | `coups_de_feu/savane/shotgun350m/350meters_shotgun_from_872s_to_874s.wav` | 0,0 s | 17,7 dB | rang 50 % parmi 4 | Savane, Wirén et Nordenram 2025, CC BY 4.0 |
| T5 | Vietnam, moyen | `coups_de_feu/vietnam/clipsforzenodo/imagesvietnamunbalanced_clips/valid/gunshot/gunshot_20191028_100135_2_.wav` | 0,0 s | 21,2 dB | rang 50 % parmi 82 | Vietnam, Vu et al. 2024, CC BY 4.0 |
| T6 | Belize, fort | `coups_de_feu/belize/x48cwz364j-3/Training data/Gunshot/58FFC2529377c478-09a7-42cd-80e7-244576e33782.WAV` | 0,0 s | 41,3 dB | rang 90 % parmi 257 | Belize, Katsis et al. 2022, CC BY 4.0 |
| T7 | Belize, moyen | `coups_de_feu/belize/x48cwz364j-3/Validation data/Gunshot/601B00D0.WAV` | 0,0 s | 24,0 dB | rang 50 % parmi 257 | Belize, Katsis et al. 2022, CC BY 4.0 |
| T8 | Belize, faible | `coups_de_feu/belize/x48cwz364j-3/Training data/Gunshot/58FFFA53d59d1a55-0b07-465b-a282-37ac757bb8d4.WAV` | 0,0 s | 12,1 dB | rang 10 % parmi 257 | Belize, Katsis et al. 2022, CC BY 4.0 |
| P1 | tir à 20 dB au-dessus de la pluie | `coups_de_feu/vietnam/clipsforzenodo/imagesvietnamunbalanced_clips/valid/gunshot/gunshot_20191028_100135_2_.wav` ; pluie : `pluie/hardrain/Brazil/Test Data/B261T9_2018-06-20_06-30-49.wav`, hardRain, CC BY 4.0 | 0,0 s | 21,2 dB | montage : T5 et une averse | Vietnam, Vu et al. 2024, CC BY 4.0 |
| P2 | tir à 10 dB au-dessus de la pluie | `coups_de_feu/vietnam/clipsforzenodo/imagesvietnamunbalanced_clips/valid/gunshot/gunshot_20191028_100135_2_.wav` ; pluie : `pluie/hardrain/Brazil/Test Data/B261T9_2018-06-20_06-30-49.wav`, hardRain, CC BY 4.0 | 0,0 s | 21,2 dB | montage : T5 et une averse | Vietnam, Vu et al. 2024, CC BY 4.0 |
| P3 | tir à 0 dB au-dessus de la pluie | `coups_de_feu/vietnam/clipsforzenodo/imagesvietnamunbalanced_clips/valid/gunshot/gunshot_20191028_100135_2_.wav` ; pluie : `pluie/hardrain/Brazil/Test Data/B261T9_2018-06-20_06-30-49.wav`, hardRain, CC BY 4.0 | 0,0 s | 21,2 dB | montage : T5 et une averse | Vietnam, Vu et al. 2024, CC BY 4.0 |
| S1 | tonnerre | `pluie/esc50/ESC-50-master/audio/2-39945-C-19.wav` | 0,0 s | 18,0 dB | rang 50 % parmi 40 | ESC-50, Piczak 2015, CC BY-NC 3.0 ; csengeri, Freesound n° 39945, CC-BY |
| S2 | orage et pluie | `coups_de_feu/savane/storm/morethunder6octmic2rain1_segment_2856.wav` | 0,0 s | 20,3 dB | rang 90 % parmi 300 | Savane, Wirén et Nordenram 2025, CC BY 4.0 |
| S3 | Belize, classé sans tir | `coups_de_feu/belize/x48cwz364j-3/Validation data/Background/601D3AA4.WAV` | 0,0 s | 28,4 dB | rang 90 % parmi 300 | Belize, Katsis et al. 2022, CC BY 4.0 |
| S4 | pétards | `coups_de_feu/philippines/firecracker/240-70.wav` | 14,855 s | 19,4 dB | rang 50 % parmi 75 | Philippines, Villame et Guirnaldo 2024, CC BY 4.0 |
| S5 | feu d'artifice | `pluie/esc50/ESC-50-master/audio/1-160563-A-48.wav` | 1,0 s | 33,5 dB | rang 50 % parmi 40 | ESC-50, Piczak 2015, CC BY-NC 3.0 ; daveincamas, Freesound n° 160563, CC0 |
| S6 | coups sur du bois | `pluie/esc50/ESC-50-master/audio/3-152594-A-30.wav` | 0,0 s | 75,8 dB | rang 50 % parmi 40 | ESC-50, Piczak 2015, CC BY-NC 3.0 ; OTBTechno, Freesound n° 152594, CC-BY |
| S7 | gouttes | `pluie/esc50/ESC-50-master/audio/4-188293-B-15.wav` | 1,0 s | 35,8 dB | rang 50 % parmi 40 | ESC-50, Piczak 2015, CC BY-NC 3.0 ; willstepp, Freesound n° 188293, CC0 |
| S8 | moteur | `pluie/esc50/ESC-50-master/audio/2-106486-A-44.wav` | 1,0 s | 5,4 dB | rang 50 % parmi 40 | ESC-50, Piczak 2015, CC BY-NC 3.0 ; KlankOntwerp, Freesound n° 106486, CC-BY-NC |
| S9 | hélicoptère | `pluie/esc50/ESC-50-master/audio/3-154926-B-40.wav` | 0,46 s | 6,2 dB | rang 50 % parmi 40 | ESC-50, Piczak 2015, CC BY-NC 3.0 ; kerouac21, Freesound n° 154926, CC0 |

<!-- tableau écrit par tirs.py choisir -->

## Ce que ces images ne montrent pas

- **S2 n'est pas un exemple sûr de tonnerre.** Son dossier (`storm`) découpe de longs enregistrements d'orage et de pluie en tranches de 2 secondes ; les auteurs ne disent pas lesquelles contiennent du tonnerre. S1 et E2 viennent de la classe « thunderstorm » (orage) d'ESC-50, traduite ici par « tonnerre » et « orage ».
- **Pas de branche qui casse, ni de pic, ni de goutte sur un boîtier d'enregistreur.** Aucun de nos jeux n'a de son étiqueté ainsi. S6 (coups sur du bois) et S7 (gouttes prises de près) ne sont que des approches, et le texte du guide vient du protocole.
- **Pas de tir enregistré sous la pluie** qui soit étiqueté comme tel : P1 à P3 sont des montages.
- **Distances en savane, pas en forêt**, où les arbres étouffent l'aigu plus vite. Les appareils et leurs réglages ne sont pas décrits, et les quatre images ne sont pas le même coup de fusil. À 350 m, 4 extraits sur 17 seulement remplissaient les conditions du point 1 : 7 sont presque muets, et 6 ont leur moment fort trop près d'un bord. T4 montre donc un tir lointain plutôt audible.
- **Albufera est laissé de côté** : ses tirs de chasse viennent d'un Song Meter Mini, proche de nos appareils, mais le jeu n'a pas de licence et ses images ne peuvent pas être publiées.
- **ESC-50 interdit l'usage commercial** (CC BY-NC 3.0) : les figures `sosies.png` et `planche.png`, qui en contiennent, suivent cette règle.

## Références

- Katsis et al. 2022, *Tropical forest gunshot classification training audio dataset*, Mendeley Data, version 3, doi 10.17632/x48cwz364j.3.
- Metcalf et al. 2020, *hardRain*, Ecological Indicators 109, 105793 ; jeu : Mendeley Data, doi 10.17632/mpjrkg34jw.8.
- Piczak 2015, *ESC: Dataset for Environmental Sound Classification*, ACM Multimedia, doi 10.1145/2733373.2806390.
- Villame et Guirnaldo 2024, *M16 Rifle Gunshots and Firecrackers Recordings*, Mendeley Data, doi 10.17632/kbgw323248.1.
- Vu, Phan, Le et Clink 2024, *Gunshot sound files and spectrogram images from passive acoustic monitoring data in Vietnam*, Zenodo, doi 10.5281/zenodo.13893977.
- Wirén et Nordenram 2025, *Audio data for gunshot detection and anti-poaching, recorded on the savannah*, Zenodo, doi 10.5281/zenodo.14824927.

Modifications faites aux sons pour les images : premier canal gardé, extrait de 4 secondes au plus (2 pour la planche), pluie ajoutée pour P1 à P3.
