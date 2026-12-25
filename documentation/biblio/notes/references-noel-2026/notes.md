# Vérifier les références de statistique et de validation citées en décembre 2026 : notes de recherche (25/12/2026)

Les études écrites depuis le 24/12/2026 citaient des références de mémoire. Recherche web faite par un agent le 25/12/2026, par titre et auteurs seulement. Pour chacune : la notice (auteurs, année, titre, revue, volume, pages), puis ce que la source dit vraiment. « Lu » veut dire que le passage utile a été lu dans le texte ; « résumé » que seul le résumé l'a été, directement ou par l'outil de recherche ; « secondaire » que le contenu vient d'autres auteurs qui citent la source.

## Validation croisée et choix d'un modèle

| Référence | Notice vérifiée par | Contenu | Ce que la source dit |
|---|---|---|---|
| Roberts et al. 2017, Ecography 40(8), 913-929 | Crossref, PDF d'un auteur | lu (résumé et passages) | La validation croisée au hasard sous-estime l'erreur quand les données sont structurées. Recommande des blocs dès qu'il y a dépendance. Réserve : les blocs peuvent forcer l'extrapolation et surestimer l'erreur d'interpolation. |
| Varma et Simon 2006, BMC Bioinformatics 7, 91 | Crossref | résumé | Données nulles simulées : l'erreur du réglage choisi est biaisée vers le bas ; la validation imbriquée est presque sans biais. |
| Cawley et Talbot 2010, JMLR 11, 2079-2107 | page de la revue | résumé | La variance du critère de choix fait surapprendre ; la perte peut égaler l'écart entre algorithmes. |
| Tsamardinos, Greasidou et Borboudakis 2018, Machine Learning 107(12), 1895-1922 | Crossref | lu (prépublication 1708.07180) | Choix sur les lignes tirées avec remise, jugement sur les lignes laissées dehors, sans réapprendre. Le plus souvent prudent. Rien sur des données groupées. |
| Breiman, Friedman, Olshen et Stone 1984, livre | catalogues | secondaire | Règle d'une erreur type, pour choisir la taille d'un arbre. Page non retrouvée. |
| Holm 1979, Scand. J. Statist. 6(2), 65-70 | JSTOR (par la recherche) | secondaire | Procédure par étapes, risque global garanti quelle que soit la combinaison de vraies hypothèses nulles ; au moins aussi puissante que Bonferroni. |
| Saito et Rehmsmeier 2015, PLoS ONE 10(3), e0118432 | page de l'éditeur | lu par l'outil | Courbe précision-rappel plus parlante que ROC si les classes sont déséquilibrées. Parle d'aire sous la courbe, pas d'« average precision ». |
| Northcutt, Jiang et Chuang 2021, JAIR 70, 1373-1411 | Crossref | lu (prépublication 1911.00068) | Seuil par classe : moyenne des probabilités prédites hors pli pour les exemples de cette classe. En cas de conflit entre classes, la plus probable gagne. |

## Sondage, petits effectifs, oublis

| Référence | Notice vérifiée par | Contenu | Ce que la source dit |
|---|---|---|---|
| Horvitz et Thompson 1952, JASA 47(260), 663-685 | en-tête JSTOR du PDF | lu (introduction, estimateur) | Estimateur linéaire sans biais d'un total, tirage sans remise à probabilités inégales. |
| Korn et Graubard 1998, Survey Methodology 24(2), 193-201 | Statistique Canada (titre, auteurs, numéro 1998002), pages par le paquet R `survey` | résumé, et secondaire | Intervalle binomial exact à l'effectif efficace. Le paquet R écrit « volume 23 », un article du bureau du recensement des États-Unis écrit « volume 24 » avec d'autres pages : le volume 24 est déduit du numéro 1998002, le PDF n'a pas pu être ouvert. |
| Hanley et Lippman-Hand 1983, JAMA 249(13), 1743-1745 | déjà dans la bibliographie, notice confirmée | secondaire | 0 cas sur n : borne haute à 95 %, d'un seul côté, d'environ 3/n. Le seuil n > 30 vient d'Eypasch, Lefering, Kum et Troidl 1995, BMJ 311, 619-620, https://doi.org/10.1136/bmj.311.7005.619 (vu dans des résultats de recherche, texte non ouvert ; à n = 20 l'écart au calcul exact y est dit encore faible) ; calcul exact : 1 − 0,05^(1/n). |
| Kish 1965, livre, Wiley, 643 p. | catalogues | secondaire (Wikipédia, « Design effect ») | Effet de plan (p. 88 et 258), effectif efficace (p. 162 et 259), blocs 1 + (n − 1)ρ (p. 162), poids inégaux (p. 427). |
| Webber 2013, ACM TOIS 31(1), 1-33 | Crossref | lu (prépublication 1202.2880) | Tirage au hasard dans les documents retenus et dans les écartés, strates possibles. Intervalle approché, bonne couverture en moyenne, pas de garantie. Le mot « elusion » n'est nulle part dans le texte. |
| Hoeffding 1956, Ann. Math. Statist. 27(3), 713-721 | Crossref | secondaire | P(X ≤ k) ≤ P(binomiale ≤ k) si k ≤ moyenne − 1, et l'inverse si k ≥ moyenne (Tang et Tang 2019, théorème 2.1). Un article de 2020 (arXiv 2007.09172) cite cette forme comme le théorème 4 ; un article de 2023 (arXiv 2308.05435) cite la forme à deux bornes comme le théorème 5. |
| Vatutin et Mikhailov 1982 (russe), 27(4), 684-692 ; anglais 1983, 734-743 | Math-Net.Ru, Crossref | secondaire | Le résumé parle de cases vides, pas de tirage sans remise. Greene et Wellner (arXiv 1507.08298) en tirent, comme cas particulier, que la loi hypergéométrique est celle d'une somme de tirages indépendants. |
| Searle, Casella et McCulloch 1992, livre, Wiley, 501 p. | catalogues, recension dans Heredity | secondaire | Sommaire : une classification, données équilibrées, analyse de variance pour données déséquilibrées, vraisemblance. Les numéros de chapitre diffèrent d'une source à l'autre. |

## Traitement du signal et cartes

| Référence | Notice vérifiée par | Contenu | Ce que la source dit |
|---|---|---|---|
| Wang et al. 2017, ICASSP, 5670-5674 | Crossref | lu par l'outil (prépublication 1607.05666) | s = 0,025 (constante de 40 trames), trames toutes les 10 ms, α = 0,98, δ = 2, r = 0,5, ε = 10⁻⁶ ; entrée : énergies de 40 filtres mel. |
| van der Maaten et Hinton 2008, JMLR 9, 2579-2605 | page de la revue, PDF | lu | Garde surtout la structure locale. Réduction préalable à 30 dimensions par ACP. |
| McInnes, Healy et Melville 2018, arXiv 1802.03426 | arXiv | lu par l'outil | Local d'abord ; déconseillé si la structure globale compte le plus ; peut trouver des formes dans du bruit ; change d'une exécution à l'autre. UMAP n'a pas besoin d'une ACP préalable, qui peut abîmer la structure. |

## Trouvées en chemin, pas ajoutées à la bibliographie

- Oard et Webber, 2013, « Information Retrieval for E-Discovery », Foundations and Trends in Information Retrieval 7(2-3), 99-237, https://doi.org/10.1561/1500000025 : définit l'« elusion », part de documents pertinents parmi les écartés, et dit sa limite (elle dépend du nombre de documents sans intérêt). Lu : passage de la définition. C'est la bonne source du mot.
- Wattenberg, Viégas et Johnson, 2016, « How to Use t-SNE Effectively », Distill, https://doi.org/10.23915/distill.00002 : la taille des groupes et la distance entre groupes ne se lisent pas sur une carte t-SNE. C'est la bonne source de cette mise en garde, que les articles de t-SNE et d'UMAP ne formulent pas ainsi.
- Franco, Little, Louis et Slud, « Comparative Study of Confidence Intervals for Proportions in Complex Sample Surveys », https://math.umd.edu/~slud/s770/SurveyConfidenceIntervals/JSSAM-2017-065-FINAL.pdf : avec des blocs, tous les intervalles étudiés couvrent trop peu si la variance est estimée simplement. Résumé lu.

## Non vérifié

- Hájek 1971, estimateur par rapport de deux totaux : le commentaire d'origine (dans *Foundations of Statistical Inference*, Godambe et Sprott) n'a pas été trouvé en ligne ; d'autres auteurs lui attribuent bien cet estimateur.
- Texte d'origine non lu, contenu connu par d'autres auteurs : quatre articles (Holm, Hoeffding, Vatutin et Mikhailov, Hanley et Lippman-Hand) et trois livres (Kish, Breiman et al., Searle et al.). Résumé lu seulement : trois articles (Korn et Graubard, Varma et Simon, Cawley et Talbot). Nouvel essai pour Varma et Simon le 25/12/2026 : le site de l'éditeur ne répondait pas (erreur 503) et PubMed Central demandait une vérification de navigateur.
