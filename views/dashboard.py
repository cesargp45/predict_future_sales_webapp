"""Vista Dashboard: analítica de las ventas históricas (no usa el API)."""

import streamlit as st

from components import graficas
from components.filtros import barra_filtros
from components.kpis import fila_kpis
from core.config import ETIQUETAS, ULTIMO_MES, etiqueta_mes
from services import data


def render() -> None:
    """Dibuja el dashboard completo."""
    st.header(":material/monitoring: Dashboard de ventas")
    st.caption(
        "Ventas mensuales de 1C Company (enero 2013 - octubre 2015) por "
        "tienda y categoría. Los nombres de tienda y producto se muestran "
        "en ruso, como en el dataset original, junto con su ID."
    )
    ventas = data.cargar_ventas()
    filtros = barra_filtros(ventas)
    filtrado = data.filtrar(ventas, filtros)
    activos = filtros.activos(ULTIMO_MES)

    if filtrado.empty:
        st.warning("No hay ventas con los filtros elegidos.")
        return

    sin_filtros = data.Filtros((), (), 0, ULTIMO_MES)
    top = data.top_productos(filtros)
    top_total = data.top_productos(sin_filtros, n=1)
    fila_kpis(
        data.kpis(filtrado),
        data.kpis(ventas),
        activos,
        (top["producto"].iloc[0], float(top["unidades"].iloc[0]))
        if len(top)
        else ("", 0.0),
        float(top_total["unidades"].iloc[0]),
    )
    if activos:
        st.caption(
            f"Filtros activos: {etiqueta_mes(filtros.desde)} a "
            f"{etiqueta_mes(filtros.hasta)}. Las variaciones comparan "
            "contra el total sin filtros."
        )

    metrica = st.segmented_control(
        "Métrica de las gráficas",
        options=["unidades", "ingresos"],
        format_func=lambda m: ETIQUETAS[m],
        default="unidades",
        key="metrica",
    )
    metrica = metrica or "unidades"

    st.plotly_chart(
        graficas.evolucion_mensual(data.serie_mensual(filtrado), metrica),
        width="stretch",
    )
    st.plotly_chart(
        graficas.barras_horizontales(
            data.por_dimension(filtrado, "tienda"),
            "tienda",
            metrica,
            "2. Ventas por tienda",
        ),
        width="stretch",
    )
    st.plotly_chart(
        graficas.barras_horizontales(
            data.por_dimension(filtrado, "categoria").head(15),
            "categoria",
            metrica,
            "3a. Ventas por categoría (15 principales)",
        ),
        width="stretch",
    )
    st.plotly_chart(
        graficas.barras_horizontales(
            top,
            "producto",
            metrica,
            "3b. Productos más vendidos (15 principales)",
            color="secundario",
        ),
        width="stretch",
    )
    st.caption(
        "Top de productos calculado sobre los 3,000 productos más vendidos "
        "del historial (75 % de las unidades)."
    )

    dimension = st.segmented_control(
        "Filas del heatmap",
        options=["tienda", "grupo"],
        format_func=lambda d: (
            "Tiendas" if d == "tienda" else "Grupos de categoría"
        ),
        default="tienda",
        key="dimension_heatmap",
    )
    dimension = dimension or "tienda"
    nombre = "tienda" if dimension == "tienda" else "grupo de categoría"
    st.plotly_chart(
        graficas.heatmap(
            data.matriz_calor(filtrado, dimension, metrica),
            metrica,
            f"4. Heatmap de ventas por {nombre} y mes",
        ),
        width="stretch",
    )
    st.plotly_chart(
        graficas.estacionalidad(data.estacionalidad(filtrado)),
        width="stretch",
    )

    with st.expander(
        f"Ver datos filtrados ({len(filtrado):,} filas: mes × tienda × "
        "categoría)"
    ):
        st.dataframe(
            data.tabla_detalle(filtrado),
            hide_index=True,
            width="stretch",
            column_config={
                ETIQUETAS["ingresos"]: st.column_config.NumberColumn(
                    format="%.0f"
                ),
            },
        )
