# audio/ : les enregistrements à déposer

Déposer ici les enregistrements du détecteur, un dossier par jeu (campagne, relevé, partenaire) : `audio/<jeu>/<site>/<micro>/*.wav` (ou `.flac`). Les sous-dossiers plus profonds sont lus et rattachés à ce site et ce micro. Plus court, avec repli : `audio/<jeu>/<site>/*.wav` (micro lu dans l'en-tête GUANO ou le préfixe du nom, sinon le site), `audio/<jeu>/*.wav` (site = jeu). Un fichier posé directement dans `audio/` n'appartient à aucun jeu : il n'est pas inventorié, et le rapport le signale.

Ne plus déplacer ni renommer un fichier après le premier inventaire : son identifiant est son chemin sous `audio/` (`recorder.recording_id: path`), et ses annotations, ses embeddings et ses scores y sont attachés. Rien n'est jamais écrit ici : le dossier est lu seulement.

Jamais committé (`.gitignore`) : seul ce LISEZMOI.md est suivi. Le mode d'emploi complet est dans le README.md du détecteur.
