# File d'écoute « pluie_perch_v1 »

Écrite le 07/12/2026 à 15:20 par `scripts/tirs_pluie_kwata/tirer_files.py` selon `documentation/tirs-pluie-kwata/protocole.md`. 170 extraits, 170 enregistrements.

`candidats.csv` ne contient que des références : le poste d'annotation retrouve l'audio sur les disques branchés, sur la piste lue par Perch (`channel`). Ordre mélangé, sans score ni strate, pour écouter à l'aveugle. Le plan est hors du poste, dans `documentation/tirs-pluie-kwata/tirages/pluie_perch_v1/tirage.csv` (strate, score, N_h, n_h, probabilité d'inclusion) : ne pas l'ouvrir avant la fin de l'écoute.

## Plan

- score : colonne de Rain
- base de sondage : 107048 enregistrements sur 107048 (préfixe de l'ordre aléatoire, 100.0%), 2569254 fenêtres de 5 s ; 247 enregistrements écartés (`--exclure` : test gelé d'A. blanci)
- extrait : fenêtre tirée de 5 s, plus 10 s avant et 10 s après
- graine : 20261205
- justification : Cible fréquente (30 % des fenêtres au-dessus d'un logit Rain de 4 sur le premier regard) : cinq strates régulières. Distinguer une averse de l'égouttement qui la suit demande d'entendre la continuité : 10 s de contexte de chaque côté (extraits de 25 s ; hardRain juge des fichiers de 15 s).

## Strates

| strate | tirés | N_h | fenêtres sautées (même enregistrement) |
|---|---|---|---|
| P5 | 30 | 770776 | 0 |
| P2 | 30 | 231232 | 0 |
| P4 | 30 | 1027702 | 0 |
| P1 | 30 | 25693 | 0 |
| enregistrement_entier | 20 | 107048 |  |
| P3 | 30 | 513851 | 0 |

## Sites

- Molokoi : 38
- Kaw : 31
- Tresor : 29
- Mataroni : 20
- RNRT : 18
- CDR : 13
- Gabaret : 7
- PatawaEst : 6
- Pai : 5
- PatawaOuest : 3
