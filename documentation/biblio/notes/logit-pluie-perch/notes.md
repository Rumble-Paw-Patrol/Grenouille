# Le logit « Rain » de Perch 2.0 est-il fiable ? Notes de recherche (14/12/2026)

Question de Léonard du 14/12 : la communauté a-t-elle donné son avis sur le logit « pluie » de Perch ? Recherche web faite par un agent le 14/12/2026 pour l'étude `documentation/structure-acoustique-corpus.md`. Ce qui est marqué « non vérifié » n'a pas pu être lu en ligne.

## Réponse courte

Aucune évaluation publiée de la classe « Rain » de Perch 2.0, ni d'aucune de ses classes non biologiques, n'a été trouvée : ni dans l'article, ni dans les tickets de perch-hoplite, ni chez des tiers. Ce logit est donc à valider sur nos propres enregistrements.

## D'où viennent les classes non biologiques

- L'article de Perch 2.0 (version 2, janvier 2026) annonce 14 795 classes : 14 597 espèces et 198 classes d'événements sonores venues de FSD50K. AudioSet n'est pas une source d'entraînement.
- Les noms à la façon d'AudioSet (« Rain », « Raindrop », « Thunderstorm »…) viennent de FSD50K, dont les 200 classes sont tirées de l'ontologie AudioSet.
- Le tableau 1 de l'article compte 40 966 enregistrements FSD50K, la taille de son jeu « dev ». Les étiquettes y sont posées au niveau du clip, « correctes mais parfois incomplètes », et propagées aux classes parentes.
- Entraînement : fenêtre de 5 s tirée au hasard ou sur un pic d'énergie, mélange de plusieurs sources avec cibles multi-étiquettes, tête linéaire en softmax (et non sigmoïde), auto-distillation depuis une tête à prototypes.
- Non vérifié : le nombre de clips de pluie de FSD50K (de mémoire de l'agent, quelques centaines, surtout des prises Freesound, pas de la pluie sous canopée tropicale).

## Ce qui est évalué, ce qui ne l'est pas

- L'article évalue Perch 2.0 sur BirdSet et BEANS seulement. Le mot « rain » n'y figure pas.
- BEANS contient ESC-50 (sons d'environnement, exactitude 0,908), mais mesuré par une sonde linéaire sur les embeddings, pas par les logits.
- perch-hoplite : six tickets parlent de « logits » (stockage, statut du modèle), aucun de calibration, de FSD50K ou de pluie.
- Carte du modèle sur Kaggle : page non lisible par l'outil, non vérifiée.

## Calibration et usage conseillé

- L'article ne dit rien de la calibration des logits ni de seuils.
- Il montre qu'une sonde linéaire sur les embeddings bat largement les logits directs hors domaine (AUC 0,954 contre 0,612, ancien modèle de Google sur des cétacés).
- Déduction de l'agent, pas un fait publié : la tête étant un softmax, le logit « Rain » est en concurrence avec les espèces présentes dans la fenêtre ; un seuil fixe sur le logit brut est fragile, une tête apprise sur les embeddings avec quelques centaines de fenêtres annotées « pluie / pas pluie » serait plus sûre.

## Ce que nos données ajoutent (14/12/2026)

- Le niveau habituel du logit change d'une campagne à l'autre : médiane par enregistrement de 1,1 à Gabaret en février 2026, 1,4 à Pai, 5,0 à Patawa Est, 5,5 à RNRT (`scripts/structure_acoustique/tirage.py`). RNRT, Pai et Gabaret se recouvrent pourtant en février : sur leurs cinq jours communs, les médianes sont de 5,2, 1,4 et 1,2 (1 260 enregistrements de l'échantillon équilibré de l'étude de structure acoustique). Le logit porte donc autre chose que la pluie (bruit de fond du lieu ou de l'enregistreur) : l'étude le prend relativement à la médiane de chaque point d'écoute.
- Corrélation de rang avec la platitude spectrale 1-10 kHz de `qc_flags` : 0,63 ; avec le niveau RMS : 0,43 (107 267 enregistrements).

## Autres méthodes de détection de la pluie

| Méthode | Principe | Performance annoncée |
|---|---|---|
| Bedoya et al., 2017 | seuil sur la densité spectrale et le rapport signal sur bruit d'une bande, forêt tropicale de Colombie | exactitude de 92,9 % à 99,98 % selon l'intensité (résumé seul) |
| hardRain, Metcalf et al., 2020 | paquet R, seuils sur deux bandes, calibré sur environ 200 fichiers de 15 s | jusqu'à 99 % en Amazonie brésilienne ; ne détecte que la pluie forte |
| Brown et al., 2019 | descripteurs acoustiques et classifieur, Australie | AUC 0,988 à 0,991 |

## Références

- van Merriënboer et al., 2025, « Perch 2.0: The Bittern Lesson for Bioacoustics », https://arxiv.org/abs/2508.04665
- Fonseca et al., 2022, « FSD50K: an Open Dataset of Human-Labeled Sound Events », https://arxiv.org/abs/2010.00475 ; jeu : https://zenodo.org/records/4060432
- Tickets perch-hoplite : https://github.com/google-research/perch-hoplite/issues?q=logits
- Bedoya, Isaza, Daza, López, 2017, « Automatic identification of rainfall in acoustic recordings », Ecological Indicators 75.
- Metcalf et al., 2020, « hardRain: An R package for quick, automated rainfall detection in ecoacoustic datasets using a threshold-based approach », Ecological Indicators 109, https://eprints.lancs.ac.uk/id/eprint/138438
- Brown, Garg, Montgomery, 2019, « Automatic rain and cicada chorus filtering of bird acoustic data », https://arxiv.org/abs/1804.05502
