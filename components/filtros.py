"""Barra horizontal de filtros del dashboard."""

import pandas as pd
import streamlit as st

from core.config import etiqueta_mes
from services.data import Filtros, cargar_categorias, cargar_tiendas


def barra_filtros(ventas: pd.DataFrame) -> Filtros:
    """Dibuja los filtros de tienda, categoría y rango de meses.

    Args:
        ventas: ventas agregadas (para conocer el rango de meses).

    Returns:
        Selección del usuario.
    """
    tiendas = cargar_tiendas()
    categorias = cargar_categorias()
    meses = sorted(int(m) for m in ventas["date_block_num"].unique())
    col_t, col_c, col_f = st.columns([1.3, 1.3, 1.4])
    sel_tiendas = col_t.multiselect(
        "Tienda",
        options=[int(i) for i in tiendas.index],
        format_func=lambda i: tiendas.at[i, "tienda"],
        placeholder="Todas las tiendas",
        key="filtro_tiendas",
    )
    sel_categorias = col_c.multiselect(
        "Categoría de producto",
        options=[
            int(i)
            for i in categorias.index
            if i in set(ventas["item_category_id"])
        ],
        format_func=lambda i: categorias.at[i, "etiqueta"],
        placeholder="Todas las categorías",
        key="filtro_categorias",
    )
    desde, hasta = col_f.select_slider(
        "Rango de fechas",
        options=meses,
        value=(meses[0], meses[-1]),
        format_func=etiqueta_mes,
        key="filtro_meses",
    )
    return Filtros(
        tiendas=tuple(sel_tiendas),
        categorias=tuple(sel_categorias),
        desde=int(desde),
        hasta=int(hasta),
    )
