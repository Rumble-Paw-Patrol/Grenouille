# annotations_recues/ : les bases annotées à déposer

Déposer ici les annotations faites ailleurs (Raven Pro, Audacity exporté, tableur d'un partenaire), sous-dossiers permis. Le clic `1_inventaire_qc` les importe dans la base du détecteur après l'inventaire de `audio/`. Formats lus :

- table de sélection Raven (`.txt` ou `.tsv`, tabulations) : `Begin Time (s)`, `End Time (s)`, une colonne d'étiquette (`Species`, `Annotation`, `Label`…), et `Begin Path` ou `Begin File` (sinon le nom de la table, `<audio>.Table.1.selections.txt`) ; `Low Freq (Hz)`, `High Freq (Hz)`, `File Offset (s)` et `Channel` s'ils y sont (`Channel` compté à partir de 1, comme Raven : 1 = première piste) ;
- CSV (séparateur `,` ou `;`, virgule décimale acceptée) : `fichier` (ou `file`), `debut` (ou `start`), `fin` (ou `end`), `label` (ou `espece`), et `fmin`, `fmax` facultatifs ; `piste` (ou `channel`, `canal`) facultative, comptée à partir de 0 comme le poste (0 = première piste, micro 1). Une piste que le fichier audio n'a pas est dite à l'import et l'intervalle rangé sans piste.
- fichier de réponses du poste d'annotation ou d'un paquet d'écoute (`<annotateur>_<détecteur>_<paquet>_reponses.json` ; `<nom>_reponses.json` pour ceux d'avant le template), format `kit-reponses-1` (`blanci-reponses-1` d'avant le template, encore lu), celui qui passe d'une personne à l'autre : importé tel quel, extraits écoutés et fenêtres tracées, sans doublon si l'on relance.

Par défaut, chaque fichier audio annoté est supposé annoté en entier : ce qui n'y est pas tracé devient du fond. Une table modifiée sous le même nom n'est pas relue : la renommer pour la réimporter. Étiquettes reconnues et correspondances : README.md du détecteur.

Jamais committé (`.gitignore`) : seul ce LISEZMOI.md est suivi.
