# annotations_recues/ : les réponses de Léonard sur le lot

`Léonard_reponses.json` : le fichier de réponses du poste d'annotation de Léonard (format `blanci-reponses-1`, celui qui passe d'une personne à l'autre), réduit par `scripts/essai/preparer_essai.py` aux 120 enregistrements du lot. Le clic `1_inventaire_qc` l'importe dans la base du détecteur après l'inventaire de `audio/` : extraits écoutés et fenêtres tracées, sans doublon si l'on relance.

On peut aussi y déposer, comme pour tout détecteur, les réponses d'un autre annotateur (`<nom>_reponses.json`) et des tables d'autres outils (Raven `.txt`, CSV : `detecteurs/README.md`).

Jamais committé (`.gitignore`) : seul ce LISEZMOI.md est suivi.
