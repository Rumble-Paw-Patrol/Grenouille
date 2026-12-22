# Modèle de rapport de benchmark

Un dossier par benchmark, rangé avec le détecteur dont il juge les cibles : `anuraset/benchmarks/AAAA-MM-JJ_<jeu>_<objet>/` pour le banc AnuraSet et A. blanci (les rapports existants), `detecteurs/<Nom>/benchmarks/AAAA-MM-JJ_<jeu>_<objet>/` pour un autre détecteur (Gunshot, Rain, Kwata…), avec `RAPPORT.md`, `figures/`, `donnees/` (les CSV dont tout est tiré) et `generer.py` (figures et tableaux recalculés depuis `donnees/`, sans rien relancer d'autre). Exemple : `2026-09-28_anuraset_perch_v2/`. Modèle du `generer.py` : `anuraset/benchmarks/generer_modele.py` (remplacer `__DOSSIER__`, `__ENCODEUR__`, `__FENETRE__` et `__TIRAGE__`, les négatifs jugés, par exemple « 20 négatifs par positif et par site »). Il lit les cibles et les sites dans `donnees/` (`tetes.csv`, `sites.csv`, `comparaisons.csv`, mêmes colonnes que les rapports existants) ; `amorcage.csv` et sa figure sont facultatifs, mais s'il est là il doit avoir les colonnes qu'écrit `anuraset/calcul/rassembler.py` (`species`, `head`, `site`, `n_pos`, `ap_site`, `recall_seuil_ailleurs`, `precision_seuil_ailleurs`, `recall_seuil_sur_place`, et `precision_site`, facultative), pas celles du rapport 04, écrites par son propre `amorcage.py` (`ap`, `rappel_seuil_ailleurs`, `rappel_oracle`) : sinon le modèle s'arrête en nommant les colonnes absentes ; `CIBLES`, `SITES` et `CAS_AMORCAGE`, en tête du fichier, imposent un ordre ou d'autres cas. Les tableaux en PNG sont rendus par `anuraset/benchmarks/tableaux.py`, que le modèle cherche en remontant du dossier du rapport jusqu'à la racine du dépôt, puis depuis le dossier courant : il marche donc aussi sous `detecteurs/<Nom>/benchmarks/`, et un clone sans `documentation/tableaux/` régénère les figures.

## Règles

- Clair et court : une idée par phrase, pas de chiffre qui ne sert pas une conclusion. Le détail va dans `donnees/`, pas dans le texte.
- Tableaux lourds en PNG (Xcode rend mal les tableaux Markdown) ; un tableau Markdown seulement s'il tient en 3–5 lignes.
- Toujours deux lectures de l'AP : poolée (tous les groupes ensemble) et par groupe tenu à l'écart ; écarts appariés avec correction de Holm, et dire si le bootstrap est optimiste.
- Séparer ce qu'on mesure (Résultats) de ce qu'on suppose (Hypothèses), et chaque hypothèse s'appuie sur un chiffre ou propose un test.
- Statut en tête : indicateur ou décision.
- Un encodeur ne s'écarte qu'avec la tête qui correspond à sa sortie (jetons et sondage attentif ou par prototypes pour les transformers auto-supervisés) et après le témoin du détecteur, s'il en a un (une cible que la tête adaptée reconnaît déjà, nommée dans le rapport : BOAFAB sur AnuraSet ; facultatif ailleurs) ; sinon il est « en retrait en sondage linéaire », pas « écarté » (`encodeurs-bacpipe.md`, « Règle », n° 151).

## Plan

```
# Benchmark NN — <objet> (<jeu>, <encodeur>)
date · commit · statut

## En bref            3 à 5 puces : ce qu'on retient, avec le chiffre qui le porte
## 1. Question        une phrase
## 2. Données         jeu, sélection, volumes ; figure de la composition (où sont les positifs)
## 3. Pipeline et choix   tableau Étape | Choix | Pourquoi (la raison en une phrase)
## 4. Résultats       tableau principal (PNG), 2 à 3 figures, légendes d'une ligne
## 5. Hypothèses      numérotées, chacune étayée ou avec son test
## 6. Ce qu'on en retient pour <détecteur, cibles>
## 7. Limites
## 8. Suites          3 au plus, par ordre d'intérêt
## Annexes            corrections, variantes écartées, reproduire (commandes, durées)
```
