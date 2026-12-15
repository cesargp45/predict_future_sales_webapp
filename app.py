"""Entrada de la web app: configuración de página, menú y vista activa.

Ejecutar con::

    streamlit run app.py      # http://localhost:8501
"""

import streamlit as st

from components.menu import menu_lateral
from views import dashboard, prediccion

st.set_page_config(
    page_title="Ventas 1C · Predict Future Sales",
    page_icon=":material/storefront:",
    layout="wide",
)

VISTAS = {"Dashboard": dashboard.render, "Predicción": prediccion.render}

VISTAS[menu_lateral()]()
