"""Application de bureau, prototype Streamlit (DECISIONS n° 225) : la chaîne d'un détecteur page
par page, chaque choix montré avant tout calcul, validé, écrit dans son `detecteur.yaml`.

Un serveur de l'application = un projet (un détecteur) : ses cibles sont lues à l'import
(`kit.inputs.labels`), comme pour une commande ou le poste. `python -m kit.application`
(lanceurs `Application.cmd` et `Application.command` à la racine du dépôt) lance un petit
superviseur (`__main__.py`) qui démarre Streamlit sur le dernier projet ouvert et le relance sur
un autre quand on en change (`projets.request_restart`).

- `projets.py` : les projets de `detecteurs/`, le dernier ouvert, la création, la relance ;
  n'importe rien qui lise des cibles (la page Projets tourne sans détecteur) ;
- `app.py` : le script Streamlit (navigation, habillage du poste) ;
- `etapes.py` : la navigation et la page Projets ;
- `pages.py` : les pages des étapes, dans l'ordre du travail ;
- `donnees.py` : ce qu'elles lisent et écrivent, sans Streamlit ;
- `calculs.py` : un calcul dans son propre processus, suivi et arrêté depuis la page.
"""
