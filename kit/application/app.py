"""Script Streamlit de l'application (prototype, DECISIONS n° 225), lancé par le superviseur :

    uv run python -m kit.application        (ou Application.cmd / Application.command)

Le projet est celui de `KIT_DETECTEUR`, posée par le superviseur (`projets.process_project`) ;
sans projet, la page Projets seule. Habillage : celui du poste d'annotation (`annotation/style.py`
pour la feuille de style ; le thème Streamlit est passé par le superviseur), dans le mode du
système. Pages : `etapes.py`.
"""

from __future__ import annotations

import streamlit as st

from kit.application import etapes, projets


def main() -> None:
    from kit.annotation.style import css

    project = projets.process_project()
    st.set_page_config(
        page_title=f"{project} · Application" if project else "Application",
        page_icon="🐸",
        layout="wide",
    )
    st.markdown(css(None, "braise"), unsafe_allow_html=True)
    navigation = st.navigation(etapes.navigation(project))
    etapes.land(project, navigation)
    etapes.sidebar(project)
    navigation.run()


main()
