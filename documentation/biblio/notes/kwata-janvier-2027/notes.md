# Kwata : notes de recherche (01/01/2027)

Complète `documentation/biblio/notes/coups-de-feu-pluie-kwata/kwata_ateles.md` et `primates_methodes.md` (02/12/2026). Niveaux de lecture : voir `../coups-de-feu-janvier-2027/notes.md`.

## La référence nouvelle : Passos et al., décembre 2026

- *Breaking Through the Noise in Passive Acoustic Monitoring: Navigating Commercial and Open-Source Tools for Automated Detection of Data-Limited Primate Vocalizations*, American Journal of Primatology, décembre 2026, <https://doi.org/10.1002/ajp.70234>, CC BY. Lecture : texte (méthodes, résultats, presque toute la discussion, par Europe PMC).
- **Question** : quel outil retrouve le hennissement de l'atèle de Geoffroy (*Ateles geoffroyi*) quand on a peu d'exemples ? Même genre que le kwata, autre espèce.
- **Apprentissage** : 439 hennissements disponibles, dont 367 pris de près au micro directionnel et 72 par des enregistreurs fixes. 170 hennissements « réguliers » et 139 « aigus » pour les deux outils qui apprennent ; 8 templates par type pour monitoR ; 1 par type pour Arbimon.
- **Test** : 52 extraits d'une minute, 71 hennissements, deux sites du Mexique, sur AudioMoth. Les groupes d'animaux ne sont pas ceux de l'apprentissage.

| Outil | Méthode | Rappel | Précision |
|---|---|---|---|
| monitoR | corrélation avec 8 templates par type | 0,59 | 0,59 |
| Kaleidoscope Pro | modèles de Markov, groupes | 0,56 | 0,14 |
| Raven Pro | énergie dans une bande | 0,38 | 0,06 |
| Arbimon | corrélation avec 1 template par type | 0,33 | 0,08 |
| DAS | réseau de neurones appris de zéro | 0,31 | 0,28 |

- Le résumé dit que la plupart des autres outils trouvent 31 à 38 % des cris ; le tableau donne 0,56 à Kaleidoscope, et la discussion le confirme.
- Chance d'entendre au moins un cri dans une minute positive : 71 % avec monitoR d'après le résumé, 67 % [50 ; 80] sur fond de forêt d'après la discussion. Pour Kaleidoscope, l'écart est plus grand : 18 % dans le résumé, 55 % [39 ; 70] dans la discussion. Ne pas citer ce chiffre sans relire l'article.
- **Limites, dont deux que les auteurs ne soulignent pas.** (1) Toutes les minutes du test contiennent un cri : il n'y a aucune minute sans atèle. La précision de 0,59 est donc optimiste ; en déploiement elle sera plus basse. (2) 71 cris, c'est peu : l'intervalle exact à 95 % (Clopper-Pearson) du rappel de monitoR va de 0,47 à 0,71, et il est encore trop étroit parce que les cris viennent par groupes dans 52 minutes (calcul fait ici). (3) Aucun encodeur pré-entraîné n'a été essayé : ni Perch, ni BirdNET. L'article ne dit rien de notre méthode.
- **Exemples pris de près : une explication faible.** C'est le mot du résumé pour l'écart acoustique entre apprentissage et test. La discussion l'évoque pour DAS, mais Kaleidoscope, appris sur les mêmes sons, n'est pas significativement moins bon que monitoR, et les 16 templates de monitoR viennent tous de prises de près, choisis variés.
- **À garder** : plusieurs templates variés valent mieux qu'un seul. Un réseau appris de zéro avec 300 cris fait moins bien. Les auteurs déconseillent de compter les cris avec ces outils et les réservent à la présence.

## Autres travaux sur les atèles

- **Spaan et al. 2025**, Primates, <https://doi.org/10.1007/s10329-025-01227-y> (résumé) : 66 demi-nuits d'observation d'*A. geoffroyi* près d'un dortoir au Mexique. Les animaux crient à toutes les heures de la nuit, davantage avec la lune, la chaleur et le bruit. Limite : un seul site, habité ; mais cela déconseille de n'enregistrer que le jour.
- **Bevan et al. 2025**, bioRxiv, <https://doi.org/10.1101/2025.06.02.657416> (résumé) : simulation de drones qui se posent pour écouter, à partir de 26 411 h et 341 sites déjà connus (2 977 cris d'atèles). L'occupation des atèles ne dépend pas de la façon de circuler entre les sites, mais du nombre d'appareils. Aucune donnée nouvelle.

## Autres primates

- **Clink et al. 2026**, American Journal of Primatology, <https://doi.org/10.1002/ajp.70127> (résumé) : version publiée de la prépublication de 2024 sur les gibbons du Cambodge, déjà en bibliographie. Une tête sur BirdNET gagne avec peu d'exemples ; les réseaux affinés demandent plus de 200 cris. Déployée sur plus de 130 000 h, tout étant relu : plus de 12 000 détections confirmées.
- **Ferrario et al. 2026**, lémuriens de Madagascar, <https://doi.org/10.1111/1749-4877.70094> (résumé) : BirdNET réentraîné, précision et rappel d'environ 0,90 pour deux espèces aux cris très forts. Le résumé ne dit pas si les sites du test sont nouveaux.
- **Lacerda et al. 2026**, Primates, <https://doi.org/10.1007/s10329-026-01280-1> (résumé et passages) : quatre primates du Brésil, 48 h par mois pendant 7 mois sur 5 sites. Seule une partie du répertoire est entendue : 2 cris sur 4 pour un hurleur, 14 sur 31 pour un sapajou. Un enregistreur n'entend pas tous les cris.
- **Clink et Tasirin 2026**, tarsiers, EcoEvoRxiv, <https://doi.org/10.32942/x2dt0m> (résumé) : environ 520 h, toutes les détections relues, puis modèle d'occupation.
- **Colonna et al.**, tamarin bicolore, <https://www.biorxiv.org/content/10.1101/2025.10.11.681843v1.full> (page par l'outil), déjà cité : 82 cris, Perch 1, modèle à une seule classe. Sur l'autre parc : rappel de 0,31 et 3 % de fausses alarmes. Toujours une prépublication à ce jour.
- **Schneider et al. 2026**, EcoEvoRxiv, <https://doi.org/10.32942/x2s98w> (résumé) : 19 réseaux, quatre jeux dont lémuriens et callitrichidés ; aucun réseau ne gagne partout. Le résumé ne parle pas de test hors site.

## Modèles et classes

- BirdNET+ V3.0 : *Ateles paniscus* est une classe du modèle, apprise sur **2,0 h** de son (fiche officielle <https://birdnet.cornell.edu/taxonomy/species/Ateles%20paniscus>, interface de données lue le 01/01/2027). C'est peu, et sans doute les mêmes sons publics que nos exemples : ces sons ne peuvent pas juger le modèle.
- iNaturalist, le 01/01/2027 : 7 observations sonores d'*A. paniscus*, comme le 02/12 ; 120 pour le genre, contre 117.

## Pas trouvé

Une description acoustique d'*A. paniscus* ; un détecteur d'*Ateles* construit sur Perch, ou un classifieur BirdNET dont le rappel et la précision soient publiés (celui du Chocó, figshare 31437241, ne les donne pas sur sa fiche) ; un jeu nouveau de cris d'atèles sous licence libre. Les données de Passos et al. sont « sur demande raisonnable » auprès des auteurs, d'après l'article.
