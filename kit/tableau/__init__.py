"""Tableau de bord des encodeurs et des têtes d'un détecteur (étape 5, `5_visualiser`).

Une page Streamlit en six onglets : vue d'ensemble, encodeurs comparés (tirage avec remise apparié
par micro, Holm, sur les mêmes enregistrements), têtes par encodeur, coût et stocks, licences,
logits. Lancée seule par `kit <détecteur> tableau` ou incluse comme page de l'application
(`page.render`). Tout est lu en lecture seule ; chaque chiffre sort d'un fichier ou d'une
fonction du dépôt.

- `donnees.py` : ce qui est montré, sans Streamlit (testable seul) ;
- `graphiques.py` : les graphiques Altair, aux couleurs du poste d'annotation ;
- `page.py` : la page, `render(cfg)` ;
- `app.py` : le script Streamlit autonome ; `lancement.py` : la commande qui le lance ;
- `licences.yaml` : le registre des licences des encodeurs (source et date de chaque relevé).
"""
