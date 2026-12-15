"""Vista Predicción: una o varias combinaciones tienda-producto (API)."""

from typing import Any

import streamlit as st

from components import formulario
from components.resultados import (
    boton_predecir,
    modal_una,
    modal_varias,
    mostrar_error,
)
from core.config import MAX_PARES, MIN_PARES, etiqueta_mes
from services import api, data
from services.api import ErrorAPI

MODOS = ["Una combinación", "Varias combinaciones"]


def _resumen(valores: dict[str, Any]) -> dict[str, str]:
    """Tienda, producto y mes de una combinación en texto.

    Args:
        valores: valores del formulario.

    Returns:
        Diccionario con ``tienda``, ``producto`` y ``mes``.
    """
    return {
        "tienda": data.cargar_tiendas().at[valores["shop_id"], "tienda"],
        "producto": data.cargar_productos().at[valores["item_id"], "producto"],
        "mes": etiqueta_mes(valores["date_block_num"], largo=True),
    }


def _estado_api() -> None:
    """Muestra si el API responde (la predicción lo necesita)."""
    try:
        estado = api.salud()
    except ErrorAPI as exc:
        mostrar_error(exc)
        return
    st.success(
        f"API conectado · modelo {estado['modelo']} (versión "
        f"{estado['version_modelo']}) · historial hasta "
        f"{etiqueta_mes(estado['ultimo_mes_historial'])}",
        icon=":material/check_circle:",
    )


def _mostrar_avisos(avisos: list[str], problemas: list[str]) -> None:
    """Muestra avisos del historial y problemas de coherencia.

    Args:
        avisos: avisos del API al cargar el historial.
        problemas: combinaciones imposibles detectadas.
    """
    for aviso in avisos:
        st.info(aviso, icon=":material/info:")
    for problema in problemas:
        st.warning(problema, icon=":material/warning:")


def _una() -> None:
    """Formulario y predicción de una combinación."""
    valores, avisos = formulario.formulario_una()
    problemas = formulario.validar_coherencia(valores)
    _mostrar_avisos(avisos, problemas)
    if not boton_predecir("Predecir", "predecir_una"):
        return
    if problemas:
        st.error(
            "Corrija las inconsistencias señaladas antes de predecir.",
            icon=":material/block:",
        )
        return
    try:
        with st.spinner("Consultando el API…"):
            resultado = api.predecir_una(formulario.a_payload(valores))
    except ErrorAPI as exc:
        mostrar_error(exc)
        return
    modal_una(resultado, _resumen(valores))


def _varias() -> None:
    """Matriz y predicción de varias combinaciones (1 a 8 pares)."""
    st.session_state.setdefault("n_pares", 2)
    n_pares = st.session_state["n_pares"]
    col_mas, col_menos, col_info = st.columns([1, 1, 6])
    if col_mas.button(
        "Agregar par",
        icon=":material/add:",
        disabled=n_pares >= MAX_PARES,
        help="Agrega un par típico al final.",
        width="stretch",
    ):
        st.session_state["n_pares"] += 1
        st.rerun()
    if col_menos.button(
        "Quitar par",
        icon=":material/remove:",
        disabled=n_pares <= MIN_PARES,
        help="Quita el último par.",
        width="stretch",
    ):
        formulario.limpiar(f"par{n_pares - 1}_")
        st.session_state["n_pares"] -= 1
        st.rerun()
    col_info.caption(
        f"{n_pares} par(es) de {MAX_PARES} posibles. Cada columna es una "
        "combinación tienda-producto; cada fila, una variable del modelo. "
        "N/D = no disponible (se envía null)."
    )

    lista, avisos = formulario.formulario_matriz(n_pares)
    problemas = [
        f"Par {i}: {p}"
        for i, valores in enumerate(lista, start=1)
        for p in formulario.validar_coherencia(valores)
    ]
    _mostrar_avisos(avisos, problemas)
    texto = "Predecir 1 par" if n_pares == 1 else f"Predecir {n_pares} pares"
    if not boton_predecir(texto, "predecir_varias"):
        return
    if problemas:
        st.error(
            "Corrija las inconsistencias señaladas antes de predecir.",
            icon=":material/block:",
        )
        return
    try:
        with st.spinner("Consultando el API…"):
            resultados = api.predecir_varias(
                [formulario.a_payload(v) for v in lista]
            )
    except ErrorAPI as exc:
        mostrar_error(exc)
        return
    modal_varias(resultados, [_resumen(v) for v in lista])


def render() -> None:
    """Dibuja la vista de predicción."""
    st.header(":material/online_prediction: Predicción de ventas mensuales")
    st.caption(
        "Estima las unidades que venderá un producto en una tienda durante "
        "un mes (item_cnt_month), con el modelo del Proyecto 2 servido por "
        "el API. El formulario inicia con una combinación típica (mediana "
        "de las variables numéricas y moda de tienda, categoría y "
        "producto); active el interruptor para traer el historial real."
    )
    _estado_api()
    modo = st.segmented_control(
        "Modo", MODOS, default=MODOS[0], key="modo_prediccion"
    )
    if (modo or MODOS[0]) == MODOS[0]:
        _una()
    else:
        _varias()
