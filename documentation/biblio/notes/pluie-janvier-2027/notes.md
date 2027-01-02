# Pluie : notes de recherche (01/01/2027)

Complète `documentation/biblio/notes/coups-de-feu-pluie-kwata/pluie_ecoacoustique.md` et `pluie_mesure_acoustique.md` (02/12/2026). Niveaux de lecture : voir `../coups-de-feu-janvier-2027/notes.md`.

## Mesurer la pluie avec un enregistreur

### Xavier et al. 2026, réponses aux relecteurs (03/11/2026)

- Source : <https://egusphere.copernicus.org/preprints/2026/egusphere-2026-3457/> (page par l'outil, discussion comprise). Prépublication en relecture, déjà dans l'état de l'art ; la discussion est l'apport nouveau.
- Rappel : huit jeux, comparés à des pluviomètres. Sans apprentissage, l'écart du spectre à un fond « temps sec » est corrélé à l'intensité de la pluie (environ 0,7) en forêt tropicale dans la bande **0,2–0,5 kHz**, et dans la bande 3,2–3,5 kHz en forêt tempérée.
- Le premier relecteur rappelle que l'enregistreur est sous les arbres : il entend l'eau qui traverse le feuillage et goutte, pas la pluie elle-même. Le début et la fin d'une averse sont donc flous.
- Les auteurs l'acceptent : l'appareil est un « capteur à distance de la pluie dans son milieu », pas un pluviomètre. Ils ajoutent des erreurs sur le début et la fin des averses, et retirent la comparaison avec le satellite.
- Lisser sur 15 minutes améliore l'accord avec le pluviomètre : de 0,59 à 0,77 en moyenne. Ce sont bien des r² moyens (tableau 2 de la réponse aux relecteurs) : 0,59 sans lissage, 0,74 sur 10 minutes, 0,77 sur 15 minutes ; en Amazonie 0,64, 0,77 et 0,81. Ils s'accordent avec la corrélation moyenne de 0,76, calculée en écartant quelques cas particuliers.
- Exposé voisin des mêmes auteurs (23-24/06/2026), <https://indico.kit.edu/event/5317/contributions/22369/> (résumé par l'outil) : Brésil, Côte d'Ivoire, France ; même paire de bandes ; erreur de détection d'environ 0,02, sans définition ni effectif.

### Milan et al. 2026, classes de pluie par forêt aléatoire

- Source : exposé, <https://indico.kit.edu/event/5317/contributions/22719/> (résumé par l'outil).
- Chaque son est décrit par 149 mesures acoustiques, dont une partie est ensuite choisie : ce n'est pas un nombre d'enregistrements. Campus et forêt amazonienne. Trois classes de pluie : exactitude de 0,92 en forêt et 0,83 sur le campus. Cinq classes : 0,79 et 0,72.
- Limites : classes ramenées à effectif égal, donc loin de la réalité ; ni le nombre d'enregistrements, ni la façon de séparer apprentissage et test ne sont donnés. Un chiffre à ne pas comparer aux nôtres.

### Pluie en ville, caméras de surveillance

- Fiallos-Salguero et al. 2025, Journal of Hydrology (résumé, Europe PMC) : débruitage puis estimation, R² de 0,83 à 0,88. Wang et al. 2025, même revue (résumé partiel). Aucun n'est en forêt. Le R² de 0,52 hors site relevé en décembre reste le chiffre prudent.

## Ce que la pluie fait aux chants

Ces études utilisent la pluie comme cause du chant. Elles comptent pour Rain, dont le but est la phénologie des grenouilles.

- **Chirino et al. 2025**, grenouille arboricole *Agalychnis lemur*, 18 mois, <https://doi.org/10.1098/rstb.2024.0050> (résumé ; le texte n'a pas pu être ouvert) : le chant augmente avec la pluie des 24 h d'avant, l'humidité et la température. Détection par templates, puis tri des faux positifs par apprentissage.
- **Sung et al. 2026**, rainette de Romer (Hong Kong), <https://doi.org/10.1002/ece3.74491> (résumé) : la pluie aide la détection aux heures de chant, et la gêne ou ne change rien aux autres heures. Le vent la réduit. Accord moyen avec l'écoute sur place (kappa de 0,47).
- **Owens et al. 2026**, gibbon de Bornéo, 8 enregistreurs, 23 244 h, <https://doi.org/10.1002/ece3.73717> (résumé, passages des méthodes et du contrôle du détecteur) : moins de chants juste après la pluie, un maximum 51 à 52 jours plus tard, sans doute par les fruits. La justesse du détecteur va de 0,72 à 0,96 selon l'enregistreur, et tombe à 0,24 à 4 h du matin, quand l'espèce chante peu.
- **À garder** : l'effet de la pluie dépend du délai et de l'heure. Une seule case « il pleut » ne suffit pas ; il faut aussi le cumul des heures et des jours précédents.

## Pas trouvé

- Une comparaison publiée en 2025 ou 2026 de hardRain avec une méthode plus récente, en forêt tropicale.
- Une tête sur Perch ou BirdNET évaluée pour la pluie, ni une mesure des classes « Rain » et « Raindrop » de Perch 2.0 sur le terrain.
- Un nouveau jeu de sons de forêt tropicale avec pluviomètre et audio libre. Le jeu de Xavier et al. ne contient que des spectres.
