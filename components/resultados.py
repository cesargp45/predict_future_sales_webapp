"""Modales de resultado, botón de acción y mensajes de error del API."""

from datetime import datetime
from typing import Any

import pandas as pd
import streamlit as st

from services.api import ErrorAPI

FORMATO_API = "%Y-%m-%d %H:%M:%S"
FORMATO_PANTALLA = "%d/%m/%Y - %H:%M:%S"


def fecha_pantalla(timestamp: str) -> str:
    """Convierte la fecha del API al formato ``dd/mm/aaaa - HH:mm:ss``.

    Args:
        timestamp: fecha ``YYYY-MM-DD HH:MM:SS``.

    Returns:
        Fecha para mostrar.
    """
    return datetime.strptime(timestamp, FORMATO_API).strftime(FORMATO_PANTALLA)


def boton_predecir(etiqueta: str, llave: str) -> bool:
    """Botón principal en verde (color semántico de "ejecutar").

    Args:
        etiqueta: texto del botón.
        llave: llave única.

    Returns:
        ``True`` si se presionó.
    """
    st.markdown(
        f"""<style>
        .st-key-cont_{llave} button {{
            background-color: #2E7D32; color: #FFFFFF;
            border-color: #2E7D32; font-weight: 600;
        }}
        .st-key-cont_{llave} button:hover {{
            background-color: #256628; color: #FFFFFF;
        }}
        </style>""",
        unsafe_allow_html=True,
    )
    with st.container(key=f"cont_{llave}"):
        return st.button(
            etiqueta, key=llave, icon=":material/query_stats:", width="stretch"
        )


def mostrar_error(error: ErrorAPI) -> None:
    """Muestra un error del API con un mensaje claro según su tipo.

    Args:
        error: error levantado por ``services.api``.
    """
    if error.tipo == "conexion":
        st.error(
            f"**El API no está corriendo.** {error.mensaje}",
            icon=":material/cloud_off:",
        )
    elif error.tipo == "timeout":
        st.warning(
            f"**El API tardó demasiado.** {error.mensaje}",
            icon=":material/timer_off:",
        )
    elif error.tipo == "validacion":
        causas = "\n".join(f"- {d}" for d in error.detalle)
        st.error(
            f"**El API rechazó los datos (422).**\n\n{causas}",
            icon=":material/rule:",
        )
    else:
        causas = "\n".join(f"- {d}" for d in error.detalle)
        st.error(f"**{error.mensaje}**\n\n{causas}", icon=":material/error:")


@st.dialog("Resultado de la predicción")
def modal_una(resultado: dict[str, Any], resumen: dict[str, str]) -> None:
    """Modal con la predicción de una combinación.

    Args:
        resultado: respuesta de ``/predict_one_row``.
        resumen: tienda, producto y mes en texto.
    """
    st.metric(
        "Ventas estimadas del mes",
        f"{resultado['item_cnt_month']:.2f} unidades",
    )
    st.markdown(
        f"**Tienda:** {resumen['tienda']}  \n"
        f"**Producto:** {resumen['producto']}  \n"
        f"**Mes:** {resumen['mes']}"
    )
    st.divider()
    st.markdown(
        f"**Fecha y hora:** {fecha_pantalla(resultado['timestamp'])}  \n"
        f"**UUID:** `{resultado['uuid']}`"
    )


@st.dialog("Resultados de la predicción", width="large")
def modal_varias(
    resultados: list[dict[str, Any]], resumenes: list[dict[str, str]]
) -> None:
    """Modal con una tabla: par, predicción, fecha, UUID y error.

    Args:
        resultados: respuesta de ``/predict_multiple_rows``.
        resumenes: tienda, producto y mes de cada par.
    """
    filas = []
    for i, (res, resumen) in enumerate(
        zip(resultados, resumenes, strict=True), start=1
    ):
        filas.append(
            {
                "Par": f"Par {i}",
                "Tienda": resumen["tienda"],
                "Producto": resumen["producto"],
                "Mes": resumen["mes"],
                "Predicción (unidades)": res["item_cnt_month"],
                "Fecha": fecha_pantalla(res["timestamp"]),
                "UUID": res["uuid"],
                "Error": res["error"] or "",
            }
        )
    tabla = pd.DataFrame(filas)
    validas = tabla["Predicción (unidades)"].notna().sum()
    st.caption(
        f"{validas} de {len(tabla)} pares predichos. Total estimado: "
        f"{tabla['Predicción (unidades)'].sum():.2f} unidades."
    )
    st.dataframe(
        tabla,
        hide_index=True,
        width="stretch",
        column_config={
            "Predicción (unidades)": st.column_config.NumberColumn(
                format="%.2f"
            ),
        },
    )
