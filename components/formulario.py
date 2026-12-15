"""Formulario de predicción: un único renderizador por campo.

El mismo ``campo`` dibuja el control de una variable tanto en el
formulario de una combinación (vertical, con sliders) como en la matriz
de varias combinaciones (columnas angostas, con campos numéricos). Cada
combinación usa un prefijo propio en las llaves de ``st.session_state``
(``una``, ``par0``, ``par1``...).

Coherencia entre columnas (el API no la valida):

* La categoría se elige primero y el producto solo puede ser de esa
  categoría; el mes del año, los días del mes y las banderas de novedad
  se calculan, no se escriben.
* ``pair_age <= item_age <= date_block_num``.
* Un rezago ``k`` cuyo mes es anterior a enero 2013 queda "No disponible"
  (null); si el producto (o el par) aún no se vendía ``k`` meses antes,
  su rezago queda en 0; un producto sin ventas previas no tiene precio.
* ``validar_coherencia`` bloquea combinaciones imposibles entre niveles
  (p. ej. el par vendió, pero el producto en total no).
"""

import math
from typing import Any

import streamlit as st

from core.config import (
    MES_PREDICCION,
    MESES_LARGOS,
    NA,
    PRECIO_MAX_SLIDER,
    SECCIONES,
    etiqueta_mes,
)
from services import data
from services.api import ErrorAPI, calcular_variables

SECCION_MES = "Mes a predecir"
_TIPOS_NULABLES = ("lag_par", "lag", "precio")
_EDADES = ("item_age", "pair_age")


def _llave(prefijo: str, columna: str, sufijo: str = "") -> str:
    """Llave única de ``st.session_state`` para un campo.

    Args:
        prefijo: identificador de la combinación (``una``, ``par0``...).
        columna: nombre de la columna del modelo.
        sufijo: sufijo opcional (``_na``, ``_fijo``...).

    Returns:
        Llave del widget.
    """
    return f"{prefijo}_{columna}{sufijo}"


def _rezago(columna: str) -> int | None:
    """Número de meses de rezago de una columna (``cnt_lag_3`` -> 3).

    Args:
        columna: nombre de la columna.

    Returns:
        Rezago o ``None`` si la columna no es un lag.
    """
    if "_lag_" not in columna:
        return None
    return int(columna.rsplit("_", 1)[1])


# ---------------------------------------------------------------------------
# Valores iniciales y estado
# ---------------------------------------------------------------------------
def valores_tipicos() -> dict[str, Any]:
    """Combinación típica: mediana de numéricas y moda de categóricas.

    El mes inicial es noviembre 2015 (34), el mes que se pronostica.

    Returns:
        Diccionario columna -> valor inicial.
    """
    estad = data.cargar_estadisticas()
    columnas, modas = estad["columnas"], estad["modas"]
    tipicos: dict[str, Any] = {}
    for _, campos in SECCIONES:
        for col, _, tipo in campos:
            if col in modas:
                tipicos[col] = int(modas[col])
            elif tipo in ("lag", "precio"):
                tipicos[col] = round(float(columnas[col]["mediana"]), 2)
            elif tipo in ("lag_par", "conteo"):
                tipicos[col] = round(float(columnas[col]["mediana"]))
    tipicos["date_block_num"] = MES_PREDICCION
    return tipicos


def inicializar(prefijo: str, tipicos: dict[str, Any]) -> None:
    """Carga los valores típicos de una combinación si no existen.

    Args:
        prefijo: identificador de la combinación.
        tipicos: valores iniciales.
    """
    for col, valor in tipicos.items():
        st.session_state.setdefault(_llave(prefijo, col), valor)


def limpiar(prefijo: str) -> None:
    """Borra el estado de una combinación (al quitar un par).

    Args:
        prefijo: identificador de la combinación.
    """
    for llave in [k for k in st.session_state if k.startswith(prefijo)]:
        del st.session_state[llave]


def sincronizar_historial(
    prefijo: str, valores: dict[str, Any], activo: bool
) -> list[str]:
    """Completa antigüedad, lags y precio con el historial real (API).

    Solo consulta el API cuando cambia la tienda, el producto o el mes.
    Debe llamarse antes de dibujar esos campos.

    Args:
        prefijo: identificador de la combinación.
        valores: valores ya elegidos (tienda, producto y mes).
        activo: si el usuario activó el historial automático.

    Returns:
        Avisos para mostrar (p. ej. producto sin ventas previas).
    """
    llave_consulta = f"{prefijo}__consulta"
    if not activo:
        st.session_state.pop(llave_consulta, None)
        return []
    consulta = (
        valores["shop_id"],
        valores["item_id"],
        valores["date_block_num"],
    )
    if st.session_state.get(llave_consulta) == consulta:
        return []
    try:
        respuesta = calcular_variables(*consulta)
    except ErrorAPI as exc:
        return [f"No se pudo cargar el historial real: {exc.mensaje}"]
    for col, valor in respuesta["variables"].items():
        if col in _EDADES or _rezago(col) or col == "item_price_last":
            if valor is None:
                st.session_state[_llave(prefijo, col, "_na")] = True
                continue
            st.session_state[_llave(prefijo, col, "_na")] = False
            entero = col in _EDADES or col.startswith("cnt_lag")
            st.session_state[_llave(prefijo, col)] = (
                int(valor) if entero else float(valor)
            )
    st.session_state[llave_consulta] = consulta
    return list(respuesta.get("advertencias", []))


# ---------------------------------------------------------------------------
# Reglas de coherencia
# ---------------------------------------------------------------------------
def restriccion(columna: str, valores: dict[str, Any]) -> tuple[str, str]:
    """Indica si un campo queda fijo por coherencia con otros campos.

    Args:
        columna: columna a revisar.
        valores: valores ya elegidos de la misma combinación.

    Returns:
        ``("na", motivo)``, ``("cero", motivo)`` o ``("", "")`` si el
        campo es libre.
    """
    mes = valores["date_block_num"]
    if columna == "item_price_last":
        if valores["item_age"] == 0:
            return "na", "Producto sin ventas previas: aún no tiene precio."
        return "", ""
    k = _rezago(columna)
    if k is None:
        return "", ""
    if mes - k < 0:
        return "na", f"{k} mes(es) antes es anterior a enero 2013."
    if columna.startswith("cnt_lag") and k > valores["pair_age"]:
        return "cero", "El producto aún no se vendía en esta tienda."
    if columna.startswith("item_cnt_lag") and k > valores["item_age"]:
        return "cero", "El producto aún no se vendía en ese mes."
    return "", ""


def validar_coherencia(valores: dict[str, Any]) -> list[str]:
    """Detecta combinaciones imposibles entre niveles de agregación.

    Args:
        valores: valores de una combinación (``NA`` = no disponible).

    Returns:
        Lista de problemas (vacía si la combinación es coherente).
    """
    problemas = []

    def _num(col: str) -> float | None:
        valor = valores.get(col)
        return None if valor == NA or valor is None else float(valor)

    for k in (1, 2, 3, 6, 12):
        par, producto = _num(f"cnt_lag_{k}"), _num(f"item_cnt_lag_{k}")
        if par and par > 0 and producto == 0:
            problemas.append(
                f"Hace {k} mes(es) el par vendió {par:g} unidades, pero el "
                "promedio del producto en todas las tiendas es 0."
            )
    for k in (1, 2, 12):
        tienda_cat = _num(f"shop_cat_cnt_lag_{k}")
        if not tienda_cat or tienda_cat <= 0:
            continue
        if _num(f"cat_cnt_lag_{k}") == 0:
            problemas.append(
                f"Hace {k} mes(es) la categoría vendió en la tienda, pero "
                "su promedio general es 0."
            )
        if _num(f"shop_cnt_lag_{k}") == 0:
            problemas.append(
                f"Hace {k} mes(es) la categoría vendió en la tienda, pero "
                "el promedio de la tienda es 0."
            )
    return problemas


def a_payload(valores: dict[str, Any]) -> dict[str, Any]:
    """Convierte el código ``NA`` en ``None`` (null) para el API.

    Args:
        valores: valores del formulario.

    Returns:
        Fila lista para enviar.
    """
    return {k: (None if v == NA else v) for k, v in valores.items()}


# ---------------------------------------------------------------------------
# Controles
# ---------------------------------------------------------------------------
def _texto_derivado(columna: str, valor: int) -> str:
    """Texto de un campo calculado.

    Args:
        columna: columna derivada.
        valor: valor calculado.

    Returns:
        Texto para mostrar.
    """
    if columna == "month":
        return f"{valor} ({MESES_LARGOS[valor]})"
    if columna in ("item_is_new", "pair_is_new"):
        return "Sí (1)" if valor else "No (0)"
    return str(valor)


def _derivado(columna: str, valores: dict[str, Any]) -> int:
    """Calcula un campo que depende de otros.

    Args:
        columna: ``month``, ``days_in_month``, ``item_is_new`` o
            ``pair_is_new``.
        valores: valores ya elegidos.

    Returns:
        Valor calculado.
    """
    mes = valores["date_block_num"]
    if columna == "month":
        return mes % 12
    if columna == "days_in_month":
        return data.dias_del_mes(mes)
    if columna == "item_is_new":
        return int(valores["item_age"] == 0)
    return int(valores["pair_age"] == 0)


def _etiqueta_mes_prediccion(bloque: int) -> str:
    """Etiqueta del selector de mes a predecir.

    Args:
        bloque: ``date_block_num``.

    Returns:
        Texto como ``"Nov 2015 (34) · pronóstico"``.
    """
    sufijo = " · pronóstico" if bloque == MES_PREDICCION else ""
    return f"{etiqueta_mes(bloque)} ({bloque}){sufijo}"


def _rango_continuo(columna: str) -> tuple[float, float]:
    """Rango observado de una variable continua (para sliders).

    Args:
        columna: columna del modelo.

    Returns:
        ``(mínimo, máximo)``.
    """
    if columna == "item_price_last":
        return 0.0, PRECIO_MAX_SLIDER
    estad = data.cargar_estadisticas()["columnas"][columna]
    return float(estad["min"]), float(math.ceil(estad["max"]))


def campo(
    prefijo: str,
    columna: str,
    etiqueta: str,
    tipo: str,
    valores: dict[str, Any],
    compacto: bool,
) -> Any:
    """Dibuja el control de una variable y devuelve su valor.

    Args:
        prefijo: identificador de la combinación.
        columna: columna del modelo.
        etiqueta: texto del control.
        tipo: tipo de control (ver ``core.config.SECCIONES``).
        valores: valores ya elegidos de la misma combinación.
        compacto: ``True`` en la matriz (sin etiqueta y sin sliders).

    Returns:
        Valor elegido (``NA`` si no está disponible).
    """
    llave = _llave(prefijo, columna)
    visible = "collapsed" if compacto else "visible"

    if tipo == "tienda":
        tiendas = data.cargar_tiendas()
        return st.selectbox(
            etiqueta,
            [int(i) for i in tiendas.index],
            format_func=lambda i: tiendas.at[i, "tienda"],
            key=llave,
            label_visibility=visible,
        )
    if tipo == "categoria":
        categorias = data.cargar_categorias()
        return st.selectbox(
            etiqueta,
            [int(i) for i in categorias.index],
            format_func=lambda i: categorias.at[i, "etiqueta"],
            key=llave,
            label_visibility=visible,
        )
    if tipo == "producto":
        productos = data.cargar_productos()
        opciones = data.productos_por_categoria().get(
            valores["item_category_id"], []
        )
        if st.session_state.get(llave) not in opciones:
            st.session_state[llave] = opciones[0]
        return st.selectbox(
            etiqueta,
            opciones,
            format_func=lambda i: productos.at[i, "producto"],
            key=llave,
            label_visibility=visible,
            help="Solo productos de la categoría elegida (los más "
            "vendidos primero). Escriba para buscar.",
        )
    if tipo == "mes":
        return st.selectbox(
            etiqueta,
            list(range(MES_PREDICCION, 0, -1)),
            format_func=_etiqueta_mes_prediccion,
            key=llave,
            label_visibility=visible,
        )
    if tipo == "derivado":
        valor = _derivado(columna, valores)
        llave_txt = _llave(prefijo, columna, "_txt")
        st.session_state[llave_txt] = _texto_derivado(columna, valor)
        st.text_input(
            etiqueta,
            key=llave_txt,
            disabled=True,
            label_visibility=visible,
            help="Se calcula a partir de otros campos.",
        )
        return valor
    if tipo == "conteo":
        maximo = (
            valores["date_block_num"]
            if columna == "item_age"
            else valores["item_age"]
        )
        if st.session_state.get(llave, 0) > maximo:
            st.session_state[llave] = maximo
        return int(
            st.number_input(
                etiqueta,
                min_value=0,
                max_value=int(maximo),
                step=1,
                key=llave,
                label_visibility=visible,
                help=f"Entre 0 y {maximo}.",
            )
        )
    if tipo in _TIPOS_NULABLES:
        return _campo_nulable(
            llave, columna, etiqueta, tipo, valores, compacto
        )
    raise ValueError(f"Tipo de campo desconocido: {tipo}")


def _campo_nulable(
    llave: str,
    columna: str,
    etiqueta: str,
    tipo: str,
    valores: dict[str, Any],
    compacto: bool,
) -> Any:
    """Control numérico con opción "No disponible" (se envía null).

    Args:
        llave: llave del widget.
        columna: columna del modelo.
        etiqueta: texto del control.
        tipo: ``lag_par``, ``lag`` o ``precio``.
        valores: valores ya elegidos de la combinación.
        compacto: ``True`` en la matriz.

    Returns:
        Valor numérico o ``NA``.
    """
    visible = "collapsed" if compacto else "visible"
    fijo, motivo = restriccion(columna, valores)
    if fijo:
        llave_fija = f"{llave}_fijo"
        st.session_state[llave_fija] = (
            "No disponible" if fijo == "na" else "0 (sin ventas)"
        )
        st.text_input(
            etiqueta,
            key=llave_fija,
            disabled=True,
            help=motivo,
            label_visibility=visible,
        )
        return NA if fijo == "na" else 0

    llave_na = f"{llave}_na"
    no_disponible = bool(st.session_state.get(llave_na, False))
    if tipo == "lag_par":
        valor = st.number_input(
            etiqueta,
            min_value=0,
            max_value=20,
            step=1,
            key=llave,
            disabled=no_disponible,
            label_visibility=visible,
            help="Unidades del par en ese mes (recortadas a 0-20).",
        )
    else:
        minimo, maximo = _rango_continuo(columna)
        actual = float(st.session_state.get(llave, minimo))
        maximo = max(maximo, math.ceil(actual))
        paso = 1.0 if tipo == "precio" else 0.01
        if compacto:
            valor = st.number_input(
                etiqueta,
                min_value=minimo,
                max_value=maximo,
                step=paso,
                key=llave,
                disabled=no_disponible,
                label_visibility=visible,
            )
        else:
            valor = st.slider(
                etiqueta,
                min_value=minimo,
                max_value=float(maximo),
                step=paso,
                key=llave,
                disabled=no_disponible,
                help=f"Rango observado: {minimo:g} a {maximo:g}."
                + (
                    " El modelo acota el precio en 4,999." * (tipo == "precio")
                ),
            )
    st.checkbox(
        "No disponible" if not compacto else "N/D",
        key=llave_na,
        help="Se envía como null y el pipeline lo imputa.",
    )
    return NA if no_disponible else valor


# ---------------------------------------------------------------------------
# Formularios completos
# ---------------------------------------------------------------------------
def formulario_una(prefijo: str = "una") -> tuple[dict[str, Any], list[str]]:
    """Formulario vertical de una combinación, por secciones plegables.

    Args:
        prefijo: identificador de la combinación.

    Returns:
        Tupla ``(valores, avisos del historial)``.
    """
    inicializar(prefijo, valores_tipicos())
    auto = st.toggle(
        "Completar antigüedad, historial y precio con los datos reales (API)",
        key=f"{prefijo}__auto",
        help="Al elegir tienda, producto y mes, la app pide al API las "
        "ventas de los meses anteriores. Los valores se pueden editar.",
    )
    valores: dict[str, Any] = {}
    avisos: list[str] = []
    for nombre, campos in SECCIONES:
        with st.expander(nombre, expanded=True):
            columnas = st.columns(3 if len(campos) >= 5 else 2)
            for i, (col, etiqueta, tipo) in enumerate(campos):
                with columnas[i % len(columnas)]:
                    valores[col] = campo(
                        prefijo, col, etiqueta, tipo, valores, False
                    )
        if nombre == SECCION_MES:
            avisos = sincronizar_historial(prefijo, valores, auto)
    return valores, avisos


def formulario_matriz(n_pares: int) -> tuple[list[dict[str, Any]], list[str]]:
    """Matriz de varias combinaciones: filas = variables, columnas = pares.

    Args:
        n_pares: número de pares (1 a 8).

    Returns:
        Tupla ``(valores de cada par, avisos del historial)``.
    """
    tipicos = valores_tipicos()
    prefijos = [f"par{i}" for i in range(n_pares)]
    for prefijo in prefijos:
        inicializar(prefijo, tipicos)
    auto = st.toggle(
        "Completar antigüedad, historial y precio con los datos reales "
        "(API) en todos los pares",
        key="matriz__auto",
    )
    valores: list[dict[str, Any]] = [{} for _ in prefijos]
    avisos: list[str] = []
    pesos = [1.6] + [1] * n_pares
    for nombre, campos in SECCIONES:
        with st.expander(nombre, expanded=True):
            encabezado = st.columns(pesos)
            for i in range(n_pares):
                encabezado[i + 1].markdown(f"**Par {i + 1}**")
            for col, etiqueta, tipo in campos:
                fila = st.columns(pesos, vertical_alignment="top")
                fila[0].markdown(etiqueta)
                for i, prefijo in enumerate(prefijos):
                    with fila[i + 1]:
                        valores[i][col] = campo(
                            prefijo, col, etiqueta, tipo, valores[i], True
                        )
        if nombre == SECCION_MES:
            for i, prefijo in enumerate(prefijos):
                avisos += [
                    f"Par {i + 1}: {a}"
                    for a in sincronizar_historial(prefijo, valores[i], auto)
                ]
    return valores, avisos
