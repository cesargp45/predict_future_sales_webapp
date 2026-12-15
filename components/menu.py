"""Menú lateral con una tarjeta (ícono, nombre y frase) por sección."""

import streamlit as st

from core.config import MENU, url_api

_CSS_MENU = """
<style>
section[data-testid="stSidebar"] div[role="radiogroup"] {
    gap: 0.6rem;
}
section[data-testid="stSidebar"] div[role="radiogroup"] > label {
    border: 1px solid rgba(128, 128, 128, 0.35);
    border-radius: 0.6rem;
    padding: 0.75rem 0.8rem;
    width: 100%;
    background: var(--secondary-background-color, transparent);
}
section[data-testid="stSidebar"] div[role="radiogroup"] > label:has(
    input:checked
) {
    border: 2px solid var(--primary-color, #2A6F97);
}
section[data-testid="stSidebar"] div[role="radiogroup"] p {
    font-weight: 600;
}
</style>
"""


def menu_lateral() -> str:
    """Dibuja el menú de navegación en la barra lateral.

    Returns:
        Nombre de la sección elegida (``"Dashboard"`` o ``"Predicción"``).
    """
    st.markdown(_CSS_MENU, unsafe_allow_html=True)
    with st.sidebar:
        st.title(":material/storefront: Ventas 1C")
        st.caption("Predict Future Sales · Product Development")
        nombres = list(MENU)
        eleccion = st.radio(
            "Navegación",
            nombres,
            format_func=lambda n: f"{MENU[n]['icono']} {n}",
            captions=[MENU[n]["frase"] for n in nombres],
            label_visibility="collapsed",
            key="menu",
        )
        st.divider()
        st.caption(f"API: `{url_api()}`")
        st.caption(
            "Tema claro u oscuro: menú ⋮ → *Settings* → *Choose app theme*."
        )
    return eleccion
