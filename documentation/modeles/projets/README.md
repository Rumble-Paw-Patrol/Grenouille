# Fiches des modèles de Gunshot, Rain et Kwata

Pages générées par `scripts/modeles/fiches_projets.py` : ne pas les éditer. Les modèles d'A. blanci ont leur propre registre : [../README.md](../README.md).

**Aucun de ces modèles ne peut aujourd'hui affirmer qu'un tir, une averse ou un kwata est présent, ni qu'il est absent : aucun n'a été jugé sur des sons de nos sites écoutés par quelqu'un. Les sorties directes de Perch 2.0 servent déjà à choisir quoi écouter en premier. Les seuils rangés avec les têtes ne se transportent pas : dans un jeu jamais appris, ils signalent souvent presque tout, ou au contraire ratent la plus grande part de la cible. Un silence du modèle n'est donc jamais une absence.**

| Projet | Un naturaliste peut-il s'en servir ? | Plus haute AP hors site, à titre indicatif |
| --- | --- | --- |
| [Gunshot](Gunshot.md) | Non pour dire qu'on a chassé quelque part, ni qu'on n'y a pas chassé. Oui, avec la sortie directe de Perch 2.0, pour choisir quels passages écouter en premier. | Sortie « coup de feu » de Perch 2.0 : 0,77 [0,72 ; 0,82], hasard 0,15 |
| [Rain](Rain.md) | Oui pour noter à côté de chaque son une réponse « pluie » à comparer entre sons d'un même enregistreur. Non pour jeter des sons, ni pour dire combien il a plu. | Tête sur BirdNET 3.0.1 (Rain, v1) : 0,85 [0,78 ; 0,91], hasard 0,43 |
| [Kwata](Kwata.md) | Non : aucun modèle ne peut dire qu'il y a des kwatas, ni qu'il n'y en a plus. Perch 2.0 peut seulement aider à choisir quels passages écouter en premier. | Plus haute des sorties des six singes-araignées de Perch 2.0 : 0,81 [0,69 ; 0,90], hasard 0,31 |

La plus haute AP d'un tableau est un peu flattée, puisqu'on l'a choisie après coup ; les intervalles se recouvrent souvent. Elle ne désigne pas un modèle à déployer.

## Lire une fiche

- **AP (précision moyenne)** : elle résume le classement des sons. Elle vaut 1 quand tous les sons avec la cible passent devant les autres, et le niveau du hasard quand l'ordre ne vaut rien. Elle se lit donc toujours à côté du hasard.
- **Hors site** : mesurée sur un jeu de sons que nos têtes n'avaient pas appris, ni aucun autre jeu de la même publication. Les encodeurs (Perch, BirdNET) ont pu, eux, entendre certains de ces sons : chaque page dit ce qu'on en sait, et ce qu'on ignore. C'est la mesure qui compte. Une mesure à l'intérieur des jeux appris est optimiste.
- **Seuil** : le score à partir duquel un passage est signalé. **Fausse alarme** : un passage signalé sans la cible.
- **Publication** : un ou plusieurs jeux réunis par les mêmes auteurs, avec le même tri.
- **Point d'écoute** : ce que le jeu permet de reconstituer, par exemple un jour au Belize, une arme à une distance en savane, un auteur sur iNaturalist, une bande d'archive dans un zoo.

## Méthode

- Le plan suit les « model cards » de Mitchell et al. (2019, *Model Cards for Model Reporting*, FAT* '19, [doi 10.1145/3287560.3287596](https://doi.org/10.1145/3287560.3287596)), vérifié dans le texte : identité du modèle, usage prévu, facteurs, mesures, données d'évaluation, données d'apprentissage, résultats détaillés, considérations éthiques, réserves. Ici, les facteurs sont les jeux, et les résultats sont donnés jeu par jeu.
- Une tête rangée a appris tous les jeux : il n'en reste aucun pour la juger elle-même. La mesure hors site juge donc sa recette : mêmes embeddings, même calcul, même régularisation, apprise sans la publication jugée. Limite : cette régularisation a été choisie avec tous les jeux.
- Le rapport du 11 décembre (`documentation/tirs-pluie-kwata/comparaison/`) écarte un jeu à la fois. Pour la pluie, hardRain Brésil et Java viennent des mêmes auteurs, comme BE-Ambient et HTS-Forest : ces fiches écartent toute la publication, et chaque publication compte autant. Leurs moyennes diffèrent donc un peu de celles du rapport.
- L'intervalle à 95 % vient de 1 000 tirages avec remise des points d'écoute dans chaque jeu (des fichiers, quand une classe a moins de 5 points d'écoute : il est alors trop étroit ; exception : la savane, dont les cinq vrais points sont toujours tirés entiers). Le hasard est calculé avec le vrai nombre de fenêtres de chaque fichier, car un fichier long a plus de chances d'avoir un score haut.
- La colonne « pour trouver 80 % des positifs » lit le seuil sur le jeu jugé lui-même : elle compare les modèles, elle ne promet rien. Les colonnes « au seuil rangé » appliquent le seuil de la tête rangée à la tête apprise sans ce jeu : c'est un ordre de grandeur, car ce seuil a été choisi avec lui. Les règles de seuil pour un lieu nouveau sont étudiées à part, dans `scripts/seuils_projets/`.
- Ces fiches décrivent les bases avec lesquelles les têtes ont appris. Des étiquettes et des points d'écoute ont été corrigés depuis dans `documentation/tirs-pluie-kwata/jeux-importes.md`, mais pas encore dans les bases : chaque page dit lesquels. L'effet sur l'AP hors site est calculé pour chaque modèle, têtes BirdNET comprises, en réapprenant les têtes sans les fichiers devenus douteux.

## Refaire et contrôler

- Les mesures se refont depuis les bases, les têtes et les rapports rangés sur le disque des données, lus seulement. `--verifier` n'écrit rien et sort en code 1 au premier écart : mesure différente, page retouchée, base et tête en désaccord, citation disparue de sa source, licence changée.
- La mesure hors site, elle, est relue dans les tables de `hors_publication.py`, trop longues à refaire chaque fois. Chaque table porte l'empreinte de la tête et des données dont elle vient. Le contrôle signale une table d'une autre tête, d'autres fichiers, d'autres étiquettes ou d'un autre découpage en fenêtres, un fichier qui a changé de point d'écoute ou de jeu dans la base, et une base annotée après l'apprentissage. L'effet des corrections vient d'un second passage du même programme, avec `--corrections` ; ses tables portent aussi l'empreinte de la liste des corrections. Après un nouvel import ou un réentraînement : refaire l'extraction, puis `hors_publication.py`, puis les fiches. Limite : des embeddings refaits sans réapprendre la tête ne sont pas vus.
- Sans le disque des données, `--sans-donnees` refait les pages depuis [mesures.json](mesures.json) et contrôle les citations.
- Le premier programme a besoin des données extraites par `scripts/banc_projets/extraire_projets.py`.

```powershell
uv run python scripts/modeles/hors_publication.py --donnees <dossier des bases>
uv run python scripts/modeles/hors_publication.py --donnees <dossier des bases> --corrections <dossier des corrections>
uv run python scripts/modeles/fiches_projets.py --donnees <dossier des bases> --poids <dossier des poids>
uv run python scripts/modeles/fiches_projets.py --donnees <dossier des bases> --verifier
```
