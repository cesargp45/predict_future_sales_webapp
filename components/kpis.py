"""Fila de indicadores (KPIs) del dashboard."""

import streamlit as st


def _variacion(actual: float, total: float) -> str | None:
    """Variación porcentual del valor filtrado contra el total.

    Args:
        actual: valor con filtros.
        total: valor sin filtros.

    Returns:
        Texto como ``"-61.8 % vs. total"`` o ``None`` si no aplica.
    """
    if not total:
        return None
    return f"{(actual - total) / total * 100:+.1f} % vs. total"


def _formato(valor: float) -> str:
    """Formatea cantidades grandes (1.2 M, 35.4 mil).

    Args:
        valor: número a mostrar.

    Returns:
        Texto abreviado.
    """
    if abs(valor) >= 1e9:
        return f"{valor / 1e9:,.2f} mil M"
    if abs(valor) >= 1e6:
        return f"{valor / 1e6:,.2f} M"
    if abs(valor) >= 1e4:
        return f"{valor / 1e3:,.1f} mil"
    return f"{valor:,.0f}"


def fila_kpis(
    actual: dict,
    total: dict,
    filtros_activos: bool,
    top_producto: tuple[str, float],
    top_producto_total: float,
) -> None:
    """Dibuja los KPIs; con filtros activos muestra la variación.

    Args:
        actual: KPIs con filtros (``services.data.kpis``).
        total: KPIs sin filtros.
        filtros_activos: si hay filtros aplicados.
        top_producto: (etiqueta, unidades) del producto más vendido con
            los filtros.
        top_producto_total: unidades del producto más vendido sin
            filtros.
    """
    columnas = st.columns(5)
    metricas = [
        ("Unidades vendidas", "unidades", _formato),
        ("Ingresos (rublos)", "ingresos", _formato),
        ("Ventas mensuales promedio", "promedio_mensual", _formato),
    ]
    for col, (titulo, clave, fmt) in zip(columnas, metricas):
        delta = (
            _variacion(actual[clave], total[clave])
            if filtros_activos
            else None
        )
        col.metric(
            titulo,
            fmt(actual[clave]),
            delta=delta,
            delta_color="off" if delta is None else "normal",
            border=True,
            help="Unidades por mes en el rango elegido."
            if clave == "promedio_mensual"
            else None,
        )
    tienda = actual["top_tienda"]
    participacion = (
        actual["top_tienda_unidades"] / actual["unidades"] * 100
        if actual["unidades"]
        else 0
    )
    delta_tienda = (
        _variacion(actual["top_tienda_unidades"], total["top_tienda_unidades"])
        if filtros_activos
        else f"{participacion:.1f} % de las unidades"
    )
    columnas[3].metric(
        "Tienda con más ventas",
        f"Tienda {tienda.split(' · ')[0]}" if tienda != "—" else tienda,
        delta=delta_tienda,
        delta_color="off",
        border=True,
        help=tienda,
    )
    producto, unidades_producto = top_producto
    delta_producto = (
        _variacion(unidades_producto, top_producto_total)
        if filtros_activos
        else f"{_formato(unidades_producto)} unidades"
    )
    columnas[4].metric(
        "Producto más vendido",
        f"Producto {producto.split(' · ')[0]}" if producto else "—",
        delta=delta_producto if producto else None,
        delta_color="off",
        border=True,
        help=producto or None,
    )
    columnas[3].caption(tienda)
    columnas[4].caption(producto or "—")
