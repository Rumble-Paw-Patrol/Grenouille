# File d'écoute « coup_de_feu_perch_v1 »

Écrite le 07/12/2026 à 15:20 par `scripts/tirs_pluie_kwata/tirer_files.py` selon `documentation/tirs-pluie-kwata/protocole.md`. 160 extraits, 159 enregistrements.

`candidats.csv` ne contient que des références : le poste d'annotation retrouve l'audio sur les disques branchés, sur la piste lue par Perch (`channel`). Ordre mélangé, sans score ni strate, pour écouter à l'aveugle. Le plan est hors du poste, dans `documentation/tirs-pluie-kwata/tirages/coup_de_feu_perch_v1/tirage.csv` (strate, score, N_h, n_h, probabilité d'inclusion) : ne pas l'ouvrir avant la fin de l'écoute.

## Plan

- score : colonne de Gunshot_and_gunfire
- base de sondage : 107048 enregistrements sur 107048 (préfixe de l'ordre aléatoire, 100.0%), 2569254 fenêtres de 5 s ; 247 enregistrements écartés (`--exclure` : test gelé d'A. blanci)
- extrait : fenêtre tirée de 5 s, plus 5 s avant et 5 s après
- graine : 20261204
- justification : Cible rare : la moitié du budget au-dessus du q99, pour trouver des tirs ; S4 (90 % des fenêtres) au hasard pour les tirs que Perch rate. Un tir dure 0,1 à 1,5 s : 5 s de contexte de chaque côté montrent une rafale et les échos (extraits de 15 s).

## Strates

| strate | tirés | N_h | fenêtres sautées (même enregistrement) |
|---|---|---|---|
| S2 | 40 | 23124 | 0 |
| S4 | 30 | 2312329 | 0 |
| enregistrement_entier | 10 | 107048 |  |
| S3 | 30 | 231232 | 0 |
| S1 | 50 | 2569 | 0 |

## Sites

- Mataroni : 38
- Kaw : 37
- Molokoi : 18
- Tresor : 18
- RNRT : 16
- Gabaret : 13
- CDR : 13
- Pai : 5
- PatawaOuest : 1
- PatawaEst : 1
