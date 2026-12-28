# Vérification par les encadrants

Tirage au hasard d'extraits déjà annotés, à envoyer pour vérification.

- `tirage_verification.py` : tire `--n` extraits sans remise parmi ceux que j'ai écoutés dans le poste, à leur dernière version, et écrit une file d'écoute dans `paths.queues/<nom>/` (`candidats.csv`, `LISEZMOI.md` : graine, décompte des extraits écartés). La base est lue en lecture seule.

```
uv run python scripts/verification/tirage_verification.py verif_1 --n 50 --seed 1
uv run kit blanci paquet verif_1 --file verif_1 --message "..."
```

**Jamais tirés** :
- les annotations remplacées par une séance d'annotation plus récente (`remplace_par` renseigné, voir `detecteurs/Blanci/annotations/README.md`) : seule la dernière version d'un extrait réécouté peut être tirée ;
- ceux d'un tirage déjà envoyé : `--exclure verif_1` au tirage suivant (sans cela, deux tirages peuvent retomber sur les mêmes extraits) ;
- les extraits de contrôle rapide (`source` = `flag`), sauf `--source plan flag` ;
- ceux d'un autre annotateur (`--annotateur`, par défaut Léonard et L pour Blanci, tous pour un autre détecteur).

Autre détecteur : `--detecteur <nom ou chemin>` (sinon `KIT_DETECTEUR`, sinon Blanci) ; par défaut toutes les sources écoutées sauf `flag` (files random, audit, similarity…), et la commande du paquet est au nom du détecteur.

Un tirage est reproductible : mêmes graine, même base, mêmes exclusions, mêmes extraits. Ne pas réexporter ni réannoter entre le tirage et l'envoi.

Le tirage vit dans `kit/annotation/verification.py`.

- `entete_wav.py` : affiche les blocs bruts d'un fichier WAV de Song Meter (`fmt `, `data`, GUANO), en lecture seule ; sert à la diapo 5 de la présentation n° 4.
- `chiffres_presentation_4.py` : rejoue les chiffres de la présentation n° 4 sur la base du jour, chacun par une fonction de `kit/exploration/inventaire.py`, et écrit `documentation/prez/chiffres_presentation_4.md` (chiffre annoncé, chiffre recalculé, fonction, statut, empreinte de la base, commit). Lecture seule de la base ; lit aussi `paths.reports/pistes/echantillon_pistes.csv` et `paths.reports/ingest_duplicates_*.csv` s'ils sont lisibles, sinon dit lesquels manquent.
- `liens_fonctions.py` : vérifie que chaque lien `fichier.py#L<n>` des fiches `FONCTIONS.md` de `kit/` et de `tests/` pointe sur la définition qu'il cite (nom lu dans le texte du lien, dans le titre de la fiche, ou dans les termes entre accents graves accolés au lien : « (`nom`, [x.py:N](…)) », « `NOM` = … ([x.py:N](…)) ») et qu'aucun ne pointe sur une ligne vide ; `--corriger` recale ceux qui ont glissé après un ajout de code (D13 de l'audit de portabilité). Un lien vers une ligne de code (nom suivi d'une phrase avant le lien) n'est pas jugé. `tests/interfaces/test_documentation.py` échoue tant qu'un lien est décalé, mais il tourne dans la suite rapide, pas dans les tests ciblés d'un dossier de `kit/` : après tout changement de code sous `kit/` ou `tests/`, lancer `uv run python scripts/verification/liens_fonctions.py --corriger` avant le commit.
