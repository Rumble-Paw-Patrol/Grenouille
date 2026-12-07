# File d'écoute « kwata_perch_v1 »

Écrite le 07/12/2026 à 15:20 par `scripts/tirs_pluie_kwata/tirer_files.py` selon `documentation/tirs-pluie-kwata/protocole.md`. 160 extraits, 159 enregistrements.

`candidats.csv` ne contient que des références : le poste d'annotation retrouve l'audio sur les disques branchés, sur la piste lue par Perch (`channel`). Ordre mélangé, sans score ni strate, pour écouter à l'aveugle. Le plan est hors du poste, dans `documentation/tirs-pluie-kwata/tirages/kwata_perch_v1/tirage.csv` (strate, score, N_h, n_h, probabilité d'inclusion) : ne pas l'ouvrir avant la fin de l'écoute.

## Plan

- score : colonne de Ateles paniscus
- base de sondage : 107048 enregistrements sur 107048 (préfixe de l'ordre aléatoire, 100.0%), 2569254 fenêtres de 5 s ; 247 enregistrements écartés (`--exclure` : test gelé d'A. blanci)
- extrait : fenêtre tirée de 5 s, plus 5 s avant et 5 s après
- graine : 20261206
- justification : Cible rare, même plan que les tirs. Un hennissement d'Ateles dure 0,4 à 3,5 s et la réponse vient 0,4 à 3,3 s plus tard (A. geoffroyi, Ordóñez-Gómez et al. 2019, n = 566) : 5 s de contexte de chaque côté montrent un cri coupé au bord de la fenêtre et ses réponses.

## Strates

| strate | tirés | N_h | fenêtres sautées (même enregistrement) |
|---|---|---|---|
| K1 | 50 | 2569 | 0 |
| K2 | 40 | 23124 | 0 |
| enregistrement_entier | 10 | 107048 |  |
| K4 | 30 | 2312329 | 0 |
| K3 | 30 | 231232 | 0 |

## Sites

- Mataroni : 50
- Molokoi : 45
- Kaw : 25
- Tresor : 17
- Gabaret : 8
- Pai : 6
- RNRT : 5
- CDR : 2
- PatawaEst : 1
- PatawaOuest : 1
