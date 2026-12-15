"""Gráficas del dashboard (Plotly) con la paleta del tema activo."""

import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from core.config import ETIQUETAS, colores_tema


def _estilo(fig: go.Figure, alto: int, titulo: str) -> go.Figure:
    """Aplica plantilla, fondo transparente y márgenes comunes.

    Args:
        fig: figura a estilizar.
        alto: alto en píxeles.
        titulo: título de la gráfica.

    Returns:
        La misma figura.
    """
    paleta = colores_tema()
    fig.update_layout(
        template=paleta["plantilla"],
        title={"text": titulo, "x": 0, "xanchor": "left"},
        height=alto,
        margin={"l": 10, "r": 10, "t": 60, "b": 10},
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font={"color": paleta["texto"]},
        hoverlabel={"namelength": -1},
        showlegend=False,
    )
    fig.update_xaxes(gridcolor=paleta["rejilla"], zeroline=False)
    fig.update_yaxes(gridcolor=paleta["rejilla"], zeroline=False)
    return fig


def evolucion_mensual(serie: pd.DataFrame, metrica: str) -> go.Figure:
    """Serie de tiempo mensual con el promedio como referencia.

    Args:
        serie: salida de ``services.data.serie_mensual``.
        metrica: ``unidades`` o ``ingresos``.

    Returns:
        Figura de líneas.
    """
    paleta = colores_tema()
    fig = go.Figure(
        go.Scatter(
            x=serie["fecha"],
            y=serie[metrica],
            mode="lines+markers",
            line={"color": paleta["primario"], "width": 2.5},
            marker={"size": 6},
            customdata=serie["periodo"],
            hovertemplate="%{customdata}: %{y:,.0f}<extra></extra>",
        )
    )
    if len(serie):
        fig.add_hline(
            y=serie[metrica].mean(),
            line={"color": paleta["neutro"], "dash": "dot", "width": 1},
            annotation_text="promedio",
            annotation_position="top left",
        )
    fig.update_xaxes(dtick="M3", tickformat="%b %Y")
    fig.update_yaxes(title=ETIQUETAS[metrica])
    return _estilo(fig, 380, f"1. Evolución mensual · {ETIQUETAS[metrica]}")


def barras_horizontales(
    df: pd.DataFrame,
    etiqueta: str,
    metrica: str,
    titulo: str,
    color: str = "primario",
    alto_por_barra: int = 22,
) -> go.Figure:
    """Barras horizontales ordenadas de mayor a menor.

    Args:
        df: datos con la columna ``etiqueta`` y la métrica.
        etiqueta: columna con el nombre de cada barra.
        metrica: ``unidades`` o ``ingresos``.
        titulo: título de la gráfica.
        color: clave de la paleta (``primario`` o ``secundario``).
        alto_por_barra: píxeles por barra.

    Returns:
        Figura de barras.
    """
    paleta = colores_tema()
    datos = df.sort_values(metrica, ascending=True)
    fig = go.Figure(
        go.Bar(
            x=datos[metrica],
            y=datos[etiqueta],
            orientation="h",
            marker={"color": paleta[color]},
            text=datos[metrica],
            texttemplate="%{text:,.3s}",
            textposition="outside",
            cliponaxis=False,
            hovertemplate="%{y}<br>%{x:,.0f}<extra></extra>",
        )
    )
    fig.update_xaxes(title=ETIQUETAS[metrica])
    fig.update_yaxes(title=None, automargin=True)
    alto = max(320, 90 + alto_por_barra * len(datos))
    return _estilo(fig, alto, titulo)


def heatmap(tabla: pd.DataFrame, metrica: str, titulo: str) -> go.Figure:
    """Mapa de calor dimensión × mes.

    Args:
        tabla: salida de ``services.data.matriz_calor``.
        metrica: ``unidades`` o ``ingresos``.
        titulo: título de la gráfica.

    Returns:
        Figura de heatmap.
    """
    paleta = colores_tema()
    fig = go.Figure(
        go.Heatmap(
            z=tabla.to_numpy(),
            x=list(tabla.columns),
            y=list(tabla.index),
            colorscale=paleta["secuencial"],
            colorbar={"title": ETIQUETAS[metrica]},
            hovertemplate="%{y}<br>%{x}: %{z:,.0f}<extra></extra>",
            xgap=1,
            ygap=1,
        )
    )
    fig.update_yaxes(autorange="reversed", automargin=True)
    fig.update_xaxes(tickangle=-45)
    alto = max(360, 110 + 20 * len(tabla))
    return _estilo(fig, alto, titulo)


def estacionalidad(prom: pd.DataFrame) -> go.Figure:
    """Promedio por mes del año en dos paneles (unidades e ingresos).

    Se usan dos paneles en lugar de doble eje Y, como pide la guía.

    Args:
        prom: salida de ``services.data.estacionalidad``.

    Returns:
        Figura con dos paneles.
    """
    paleta = colores_tema()
    fig = make_subplots(
        rows=2,
        cols=1,
        shared_xaxes=True,
        vertical_spacing=0.12,
        subplot_titles=(
            "Unidades promedio por mes",
            "Ingresos promedio por mes (rublos)",
        ),
    )
    for fila, (col, color) in enumerate(
        [("unidades", "primario"), ("ingresos", "secundario")], start=1
    ):
        fig.add_trace(
            go.Bar(
                x=prom["nombre_mes"],
                y=prom[col],
                marker={"color": paleta[color]},
                hovertemplate="%{x}: %{y:,.0f}<extra></extra>",
            ),
            row=fila,
            col=1,
        )
    return _estilo(fig, 520, "5. Estacionalidad · promedio por mes del año")
