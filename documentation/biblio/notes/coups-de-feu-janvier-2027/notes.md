# Coups de feu : notes de recherche (01/01/2027)

Complète `documentation/biblio/notes/coups-de-feu-pluie-kwata/tirs_conservation.md` et `tirs_signal_general.md` (02/12/2026). Recherche sur des mots généraux seulement.

**Niveaux de lecture.** « Texte » : passages lus directement dans le texte. « Page par l'outil » : la page a été lue par un outil de synthèse, qui peut mal recopier un chiffre. « Résumé » : résumé seul. « Extrait » : vu dans un résultat de recherche, page non ouverte.

## Ce qui est nouveau

### Dhar 2026, petit réseau pour enregistreur et confirmation par plusieurs capteurs

- Source : Biodiversity Information Science and Standards 10 : e183432, 16/03/2026, <https://doi.org/10.3897/biss.10.183432>. Lecture : résumé long (Crossref) et fiche <https://archive.org/details/fightingpoachin10dhar> par l'outil. Déjà cité dans l'état de l'art du 02/12 ; ce qui suit est ajouté.
- Données : les 35 980 extraits de 4 s du Belize pour apprendre et valider ; 19 tirs et 129 fonds du Vietnam pour tester. 935 000 paramètres, 964 Ko une fois réduit. Précision moyenne (AP) de 0,96 sur la seule partie validation. Son effectif n'est pas dans le résumé ; le découpage fourni avec le jeu, décrit dans notre recensement du 02/12, met 150 tirs et 7 040 fonds en validation, soit environ 7 190 extraits. Nous supposons que l'auteur l'a gardé.
- Une fonction combine les alertes d'au moins trois capteurs. Elle a été essayée par 1 000 simulations, pas sur le terrain. Les faux positifs baissent, le rappel perd environ 1 %.
- Version antérieure : Dhar et Tolkova, atelier de NeurIPS 2025, <https://neurips.cc/virtual/2025/131517> (résumé par l'outil) : F1 de 0,91 en validation.
- Communiqué de l'Acoustical Society of America du 02/12/2025, <https://www.eurekalert.org/news-releases/1107447> (page par l'outil) : système « en développement », essais de terrain à venir, aucun chiffre.
- Limite : 0,96 est une validation dans le même jeu, donc optimiste. Le test vietnamien compte 19 tirs et son résultat n'est pas dans les pages lues.

### Oliveira et al. 2026, parc national d'Iguaçu (Brésil)

- Source : résumé de congrès WBF2026-108, 10/03/2026, <https://doi.org/10.5194/wbf2026-108>. Lecture : résumé entier par Crossref ; la page du congrès renvoie vers l'accueil de l'éditeur.
- Grille de 1 500 ha, 24 parcelles avec un enregistreur et trois pièges photo chacune, prévue pour deux ans ; quatre mois faits.
- Premier essai de tirs : un calibre 12 est encore détectable « à une intensité de 20 dB » jusqu'à 900 m. Les auteurs en font l'espacement conseillé pour localiser les tirs.
- Les auteurs annoncent que la base d'enregistrements sera mise à disposition.
- Limite : résultat préliminaire. Ni le nombre de tirs, ni la référence des 20 dB, ni un taux de détection ne sont donnés. C'est une portée, pas un rappel.

### Suivi de Nouabalé-Ndoki (Congo), campagne d'août 2025 à avril 2026

- Source : WCS Congo, 10/07/2026, <https://congo.wcs.org/Newsroom/ID/26415/36156-hours-spent-listening-to-the-forest-without-a-single-gunshot> (page par l'outil).
- 46 enregistreurs, 1 250 km², plus de 36 156 h d'écoute, aucun tir trouvé.
- Limite : la page ne dit ni la méthode de détection ni son rappel.
- Calcul ajouté ici, pas dans la source : si le détecteur entendait tous les tirs proches et si les tirs tombaient au hasard (loi de Poisson), zéro tir en 36 156 h laisse encore possible, à 95 %, un tir toutes les 12 000 h d'enregistreur environ (règle de trois, 3/n). Avec un rappel de 0,5, la borne double : un tir toutes les 6 000 h.

### Verahrami et al. 2025, réaction des éléphants aux tirs

- Source : Philosophical Transactions B, 12/06/2025, <https://doi.org/10.1098/rstb.2024.0051> (résumé). Après un tir, l'occupation passe de 0,54 à 0,52 pendant 8 jours ; les cris de nuit augmentent avec le nombre de tirs.
- Usage écologique des tirs. Ne dit rien d'un détecteur.

### Yoh et al. : table de données publiée en 2026

- Dryad, 22 puis 25/05/2026, <https://datadryad.org/dataset/doi:10.5061/dryad.4tmpg4frs> (page par l'outil) : une table de 196 Mo avec le nombre de tirs par site. Le nombre de sites diffère sur la page même : 110 dans la description des fichiers, 109 dans le résumé de l'article ; le journal des changements signale une ligne incomplète supprimée, ce qui peut expliquer l'écart. **Pas de son.** Licence non nommée sur la page lue. Les sons sont dans l'autre dépôt, déjà recensé (Zenodo 11192704).

## Pas un jeu nouveau : la partie « tirs » de FASD13 vient de Yoh et al. 2024

- <https://zenodo.org/records/15843741>, 08/07/2025 (page par l'outil ; `LICENSE.txt` lu directement ; annexe 0.5.3 de <https://arxiv.org/html/2503.00296v2> par l'outil). `GS.zip`, 1,9 Go, md5 `99b36fba5349c778aeb783bd14c23be5`, CC BY-NC 4.0.
- 7 fichiers, 38,33 h, 85 tirs, enregistrements passifs du Gabon.
- **Origine certaine** : l'annexe dit que les sept fichiers viennent du test du jeu de Yoh et al. 2024, et le fichier de licences renvoie à Zenodo 11192704, déjà recensé. Aucun son nouveau, donc : prendre les deux jeux ferait compter deux fois les mêmes tirs.
- **Fabrication** : tous les enregistrements d'un même site sont mis bout à bout dans un fichier, puis les fichiers de moins de sept tirs sont écartés. Les 38,33 h ne sont donc pas continues : environ 77 enregistrements de 30 minutes (38,33 / 0,5 ; durée d'après le recensement du dépôt).
- Le test d'origine compte 131 enregistrements et 138 tirs ; la fiche Zenodo dit que ces enregistrements sont ceux associés aux tirs. Le modèle Koogu et les 426 tirs d'apprentissage viennent de la même campagne.
- Limites : des heures choisies parce qu'elles contiennent un tir, aux sites où l'on en a détecté le plus, soit 2,2 tirs par heure en moyenne. Le nombre de fausses alarmes par heure s'y mesure, mais ne vaut pas pour une forêt ordinaire, et la précision y est optimiste. Le test entier de Yoh et al. garde la première limite, pas le tri des sites à sept tirs.
- **À garder** : une seule prise, celle de Yoh et al. avec son test (environ 3,84 Go).

## Vu et écarté

- **Wang et al. 2026**, réseau de micros pour localiser des tirs, <https://arxiv.org/abs/2611.02591> (page par l'outil) : précision 0,869 et rappel 0,819 sur 138 tirs et 140 autres sons. Les tirs sont **joués par un haut-parleur** : ni onde de choc, ni directivité d'une arme. Erreur de position d'environ 6,5 m sur 2,5 ha. Ne dit rien d'une forêt.
- **Gurny et Quinn 2026**, réglages du spectrogramme, <https://arxiv.org/abs/2606.19568> (page par l'outil) : environ 22 300 tirs, exactitude de 0,967 pour reconnaître le calibre. Aucun son négatif, aucun découpage décrit, aucun test sur un autre jeu. Ce n'est pas de la détection.
- **C3GD**, version 2 du 21/10/2026, <https://arxiv.org/abs/2606.18135> (résumé) : maintenant rattaché à IEEE Data Descriptions. Jeu déjà chez nous ; pas de nouveau son annoncé sur la page lue.
- **VOICe**, <https://zenodo.org/records/3514950> (fiche par l'outil) : 1 449 mélanges fabriqués (pleurs, verre, tirs), 44,1 Go. Mélanges synthétiques de ville : pas utile.

## Pas trouvé

- Un encodeur bioacoustique gelé (Perch, BirdNET) suivi d'une tête, évalué sur des tirs en forêt.
- Une mesure de précision des classes « Gunshot » de Perch 2.0 ou « Gun » de BirdNET 3.0 sur le terrain.
- Une évaluation de détecteur de tirs en forêt, hors de ses sites, publiée en 2025 ou 2026.

Recherches : huit sur le moteur web, trois dans Europe PMC (titres et résumés, 2025-2026), deux dans arXiv. Une absence dans ces recherches n'est pas une preuve d'absence.
