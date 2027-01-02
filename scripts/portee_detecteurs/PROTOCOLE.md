# À quelle distance un tir ou un cri d'atèle serait-il encore retrouvé ? Protocole

Écrit le 1er janvier 2027, avant tout mélange, tout score et toute distance de cette étude. Un changement ultérieur se note à la fin.

## La question

L'étude [injection_fond_guyane](../injection_fond_guyane/RAPPORT.md) dit de combien un son doit dépasser le fond pour être retrouvé, sans dire à quelle distance cela correspond. On ajoute un modèle physique de la perte du son entre la source et le micro. Le résultat attendu est une fourchette et le poids de chaque hypothèse, pas un chiffre.

## Ce qui était déjà connu

Les résultats de l'étude précédente, la portée publiée ailleurs, et un calcul de tête fait avant d'écrire ces lignes : un tir de 155 dB arriverait vers 60 dB à 1,2 km sans perte due au sol. Les bornes de la confrontation, plus bas, ont donc été écrites en sachant que le modèle pouvait les atteindre. Aucune distance de détection n'avait été calculée.

## Le modèle

Niveau reçu, fréquence par fréquence = niveau à 1 m − 20 log10(distance) − absorption de l'air − perte de la forêt − perte fixe.

- **Absorption de l'air** : formule de la norme ISO 9613-1, selon la température et l'humidité.
- **Perte de la forêt** : a0 × fréquence × distance (Haupert, Sèbe et Sueur 2023). Leur valeur est 0,018 dB par kHz et par mètre, mesurée sur 100 m (écrit d'abord « Guyane et Jura » ; c'est une mesure au sonomètre en Guyane, voir les changements à la fin). L'appliquer à 1 km est une extrapolation. Variante : table du feuillage de la norme ISO 9613-2, qui ne compte plus rien après 200 m.
- **Perte fixe** : effet du sol (4,8 dB au plus dans la norme ISO 9613-2), et échos qui étalent le son au-delà de la durée mesurée (3 dB, posé).
- **Source, tir** : onde de Friedlander (un pic puis une détente), dont on calcule l'énergie dans 50-2 000 Hz et le niveau moyen sur 20 ms, comme dans l'étude précédente.
- **Source, atèle** : spectre moyen des sons publics, niveau moyen sur 500 ms, 300-5 300 Hz. **Aucun niveau mesuré sur un atèle n'a été trouvé** : on prend celui d'autres singes.
- **Fond** : niveau médian des fenêtres du fond de référence de l'étude précédente, converti en dB SPL par la sensibilité publiée du micro : +12 ± 4 dB FS pour 1 Pa, à 18 dB de gain (Song Meter Mini 2 ; nos appareils sont des Song Meter Mini de première version, la même valeur est supposée). Le gain de la piste lue (6 ou 18 dB) est pris dans l'en-tête des fichiers.

| Hypothèse | défavorable | centrale | favorable | d'où |
|---|---|---|---|---|
| Pic du tir à 1 m | 145 dB | 155 dB | 161 dB | calibre 12 : 151 à 161 dB selon les sources ; environ 15 dB de moins derrière le tireur (Maher) |
| Durée positive de l'onde | 0,3 ms | 0,5 ms | 1 ms | posé |
| Niveau d'un cri d'atèle à 1 m | 85 dB | 95 dB | 105 dB | posé ; 105 dB est le duo des titis, environ 104 dB le hurleur |
| a0 (dB/kHz/m) | 0,030 | 0,018 | 0,010 | Haupert et al. pour le centre, bornes posées |
| Perte fixe, tir | 16 dB | 8 dB | 0 dB | ISO 9613-2 et posé |
| Perte fixe, atèle (source en hauteur) | 8 dB | 3 dB | 0 dB | posé |
| Étalonnage du micro | fond 4 dB plus fort | 0 | 4 dB plus faible | tolérance du fabricant |
| Air | 32 °C, 60 % | 27 °C, 85 % | 24 °C, 95 % | posé |

## Les mesures avec Perch 2.0

Les aigus partent d'abord : les sons publics passent par un filtre qui retire k dB par kHz (k = perte de la forêt et de l'air à cette distance), puis sont mélangés aux fonds de l'étude précédente, au niveau voulu **après filtrage**. Mêmes couples fond et cible, même place dans la fenêtre, mêmes seuils (1 et 10 fausses alarmes par heure sur les 30 h de fond).

- Tirs : k = 8, 16 et 32 ; 10, 20, 30 et 40 dB au-dessus du fond ; 40 couples par jeu, soit 120. Pour k = 0, mêmes couples, niveaux 0 à 30 dB déjà encodés ; on n'ajoute que 40 dB.
- Atèles : k = 4 et 12 ; 0, 10, 20 et 30 dB ; tous les couples d'un même tirage, 35 par jeu, soit 70.

La part retrouvée est interpolée entre ces cases, puis moyennée sur les niveaux réels du fond. Les clips ont déjà perdu des aigus sur un trajet inconnu : le filtre complet est donc sévère. La variante sans filtre donne l'autre borne.

## Ce qu'on calcule

- **Distance de moitié** : celle où la moitié des sons est retrouvée ; et celle où un sur dix l'est encore.
- **Portée efficace** : rayon du cercle parfait qui contiendrait autant de sons retrouvés. C'est elle qui remplace la portée des plans de suivi.
- **Poids de chaque hypothèse** : une à la fois, les autres au centre.
- **Fourchette** : 2 000 tirages de toutes les hypothèses ensemble (loi triangulaire entre les bornes), avec tirage avec remise des couples par bloc point × mois ; on garde de 5 à 95 %. Ce n'est pas un intervalle de confiance : il dépend de bornes en partie posées.

## Confrontation, critères fixés d'avance

Publié pour les tirs : Belize, tirs d'essai retrouvés 33 fois sur 34 à 300 m, 23 sur 49 à 500 m, 1 sur 18 à 1 000 m, et un tir sous 60 dB au micro ne se distingue plus (Prince et al. 2019) ; Cameroun, 1,2 km (Astaras et al. 2020) ; Brésil, 900 m (Oliveira et al. 2026) et 1,5 km (Martínez Pardo et al. 2022). Aucune portée d'enregistreur n'a été trouvée pour le Gabon. Le modèle est dit compatible si, aux hypothèses centrales :

1. le niveau reçu passe sous 60 dB entre 400 et 1 200 m ;
2. la distance de moitié, à dix fausses alarmes par heure, tombe entre 400 et 1 500 m.

Si l'un des deux manque, on l'écrit et on ne conclut pas sur la portée. Pour les atèles, aucune portée d'enregistreur n'est publiée en accès libre : pas de confrontation possible, donc pas de conclusion, seulement un ordre de grandeur.

## Limites connues d'avance

Pas de relief, de vent ni d'inversion de température ; pas de vraie réverbération ; Perch a pu apprendre une partie des sons d'atèles ; aucun tir ni cri de Guyane ; trois points d'écoute.

## Changements après les premiers résultats

Le texte au-dessus est resté tel qu'il était avant les mesures ; ce qui s'est révélé faux ou incomplet est corrigé ici. Les hypothèses, les bornes et les critères n'ont pas changé.

- 2 janvier 2027, après les premiers résultats : un cas descriptif ajouté, le fond publié au Belize (33 à 55 dB, à parts égales) à la place du nôtre, parce que la confrontation mêlait deux fonds différents.
- 2 janvier 2027, après les premiers résultats : l'effectif de l'essai de terrain est donné pour trois écarts entre lignes de marche (3, 6 et 10 dB) au lieu d'un seul, parce que cet écart n'est mesuré nulle part.
- Précision : la part retrouvée est nette des fenêtres que le fond seul déclenche, et tombe à zéro 10 dB sous le plus bas niveau essayé.
- 2 janvier 2027, après relecture : **mélanges ajoutés pour les tirs**. La grille s'arrêtait à 32 dB par kHz, une perte atteinte entre 1 200 et 1 500 m aux hypothèses centrales ; plus loin, le calcul faisait comme si perdre encore des aigus ne coûtait rien, ce qui gonflait le haut de la fourchette. On a mesuré 48 et 64 dB par kHz (64 : au-delà de 2 400 m), et le niveau de 0 dB pour tous les filtres, qui reprenait jusque-là celui du son entier. Mêmes couples, mêmes seuils, mêmes tirages d'hypothèses.
- 2 janvier 2027, après relecture : **le critère 1 ne peut pas être vérifié.** L'article du Belize ne dit pas ce que mesurent ses 60 dB : ni appareil, ni pondération, ni crête ou moyenne. On calcule la distance selon trois lectures et on ne compte plus ce critère comme rempli. Seul le critère 2 reste.
- 2 janvier 2027, après relecture : **la perte en forêt de 0,018 dB par kHz et par mètre n'est pas celle de « Guyane et Jura »**, mais d'une mesure au sonomètre en Guyane. Les mêmes auteurs retiennent 0,011 en Guyane avec un enregistreur autonome. Le centre reste 0,018, fixé d'avance ; 0,011 et 0,020 sont ajoutés comme cas descriptifs. Les deux sont dans les bornes.
- 2 janvier 2027, après relecture : **une portée d'enregistreur existe pour un autre primate**, le titi roux (125 à 200 m). Elle est ajoutée comme comparaison indirecte. Elle ne valide rien pour l'atèle, et la règle « pas de conclusion » reste.
- 2 janvier 2027, après contre-expertise : l'explication de l'écart à 300 m par les 145 fausses alarmes par heure est retirée, car le modèle mis à ce débit annonce deux fois trop de tirs de loin. Une portée sans modèle, tirée des seuls tirs d'essai du Belize, est ajoutée. Aucun calcul du modèle n'a changé.
- 2 janvier 2027 : 0,018 est désormais la seule valeur centrale du dépôt pour la perte en forêt ; le plan des grenouilles, qui prenait 0,019, a été refait.
