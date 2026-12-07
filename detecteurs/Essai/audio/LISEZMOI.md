# audio/ : les enregistrements du lot d'essai

120 enregistrements de 2 min des Song Meter de l'ONF, copiés des disques du stage par `scripts/essai/preparer_essai.py` (liste, statut et raison de chacun : `../tirage_essai.csv`), rangés comme les jeux d'A. blanci : `audio/<jeu 2023 ou 2026>/<site>/<micro>/*.wav`. Pour refaire le lot : relancer le script, qui ne copie que ce qui manque et liste les fichiers d'un tirage précédent, à retirer à la main.

Ne pas renommer un fichier : l'identifiant d'un enregistrement est l'empreinte de son nom (`recorder.recording_id: name`, comme Blanci), et les réponses de Léonard dans `annotations_recues/` le retrouvent par lui. Rien n'est jamais écrit ici : le dossier est lu seulement.

Jamais committé (`.gitignore`) : seul ce LISEZMOI.md est suivi.
