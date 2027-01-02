# Un nombre « pluie » à côté de chaque son

La décision n° 300 n'écarte aucun son à cause de la pluie : elle demande seulement de noter un nombre à côté de chacun. `covariable.py` le fait pour n'importe quel projet du dépôt. Il n'écrit jamais dans la base.

```
uv run --no-sync python scripts/covariable_pluie/covariable.py --detecteur <Nom> --sortie <dossier>
```

| Option | Effet |
|---|---|
| `--source auto` (défaut) | la réponse « Rain » de Perch 2.0 pour un enregistrement qui a ses logits, le niveau entre 0,6 et 1,2 kHz pour les autres |
| `--source rain`, `niveau`, `deux` | une seule des deux sources, ou les deux |
| `--liste fichier.csv` | seulement les enregistrements de la colonne `recording_id` ; à utiliser pour laisser de côté un jeu de test. Le `rang` ne compare alors que les enregistrements de la liste |
| `--stock <nom>` | le stock de logits à lire, s'il y en a plusieurs |
| `--immuable` | pour une base rangée sur un disque qu'on ne veut que lire : SQLite ne crée alors aucun fichier à côté d'elle |

Deux tables sont écrites dans le dossier de sortie. `fenetres.parquet` donne un nombre par fenêtre de 5 secondes, avec sa source. `enregistrements.csv` donne, par enregistrement et par source, le nombre de fenêtres, la moyenne, le maximum et le `rang` : la part des autres enregistrements du même point d'écoute qui ont un nombre plus bas, de 0 à 1. Le rang est vide sous 20 enregistrements.

**Le rang ne connaît que les enregistrements présents dans la table.** La colonne `rang_sur` dit combien d'enregistrements du point ont été comparés. Avec `--liste`, ce sont ceux de la liste seulement : un tel rang ne dit rien de l'ensemble du point d'écoute. Pour afficher un rang à quelqu'un, lancer l'outil sur le projet entier, sans `--liste`.

Le dossier de sortie est refusé s'il touche aux données : `data/` du dépôt (qui peut être un lien vers un disque), le dossier et la racine du projet, et chacun des dossiers de ses réglages (`paths`).

Un calcul interrompu se relance avec la même commande : les sons déjà mesurés ne sont pas relus. Un fichier illisible, trop court ou échantillonné trop bas pour atteindre 1,2 kHz est noté dans `echecs.csv` et compté parmi les sons sans nombre. Un fichier introuvable arrête tout, car c'est en général un disque débranché.

## Ce que le nombre ne dit pas

- **Il ne dit pas « il pleut ».** Perch 2.0 répond aussi « Rain » à des gouttes, à un ruisseau ou à un bruit continu. Aucun son de Guyane n'a été écouté pour la pluie. On dit donc « le nombre est élevé ».
- **Les deux sources ne se comparent pas entre elles.** L'une est une réponse de réseau sans unité, l'autre un niveau en décibels. C'est pourquoi chaque ligne porte sa source.
- **Un silence numérique vaut −160 dB.** Une fenêtre vide tire donc fortement vers le bas la moyenne de son enregistrement.
- **Le niveau ne se compare qu'entre enregistreurs du même modèle et du même gain.** Le rang, calculé point par point et source par source, évite en partie ce piège.

## L'étude

`covariable_etude.py` cherche si le score des détecteurs bouge avec ce nombre. Avec `--projets <Nom>`, il ne refait que ce projet. Protocole, écrit avant les calculs : [PROTOCOLE.md](PROTOCOLE.md). Résultats sur les jeux publics : [RAPPORT.md](RAPPORT.md). Les résultats d'A. blanci restent dans `rapports/`, qui n'est pas versionné.
