"""Carga de datos (con caché), filtros y agregaciones del dashboard.

Esta capa no dibuja nada: solo devuelve DataFrames y diccionarios.
"""

import calendar
import json
from dataclasses import dataclass

import pandas as pd
import streamlit as st

from core.config import ARCHIVOS, ETIQUETAS, MESES, etiqueta_mes


def _recortar(texto: str, largo: int = 38) -> str:
    """Acorta un texto largo para etiquetas de gráficas.

    Args:
        texto: texto original.
        largo: número máximo de caracteres.

    Returns:
        Texto recortado con "…" si hacía falta.
    """
    texto = " ".join(str(texto).split())
    return texto if len(texto) <= largo else texto[: largo - 1] + "…"


# ---------------------------------------------------------------------------
# Catálogos
# ---------------------------------------------------------------------------
@st.cache_data(show_spinner=False)
def cargar_tiendas() -> pd.DataFrame:
    """Catálogo de tiendas con nombre en ruso, ciudad y etiqueta.

    Returns:
        DataFrame indexado por ``shop_id``.
    """
    df = pd.read_parquet(ARCHIVOS["tiendas"])
    df["tienda"] = [
        f"{i} · {_recortar(n, 30)} ({c})"
        for i, n, c in zip(df["shop_id"], df["nombre_ru"], df["ciudad"])
    ]
    return df.set_index("shop_id")


@st.cache_data(show_spinner=False)
def cargar_categorias() -> pd.DataFrame:
    """Catálogo de categorías con nombre en español y grupo.

    Returns:
        DataFrame indexado por ``item_category_id``.
    """
    df = pd.read_parquet(ARCHIVOS["categorias"])
    df["etiqueta"] = [
        f"{i} · {c}" for i, c in zip(df["item_category_id"], df["categoria"])
    ]
    return df.set_index("item_category_id")


@st.cache_data(show_spinner=False)
def cargar_productos() -> pd.DataFrame:
    """Catálogo de productos (nombre en ruso + ID).

    Returns:
        DataFrame indexado por ``item_id``, ordenado por unidades
        históricas (los más vendidos primero dentro de cada categoría).
    """
    df = pd.read_parquet(ARCHIVOS["productos"])
    df["producto"] = [
        f"{i} · {_recortar(n, 45)}"
        for i, n in zip(df["item_id"], df["nombre_ru"])
    ]
    df = df.sort_values(
        ["item_category_id", "unidades_historicas"], ascending=[True, False]
    )
    return df.set_index("item_id")


@st.cache_data(show_spinner=False)
def productos_por_categoria() -> dict[int, list[int]]:
    """IDs de producto de cada categoría (más vendidos primero).

    Returns:
        Diccionario ``item_category_id -> [item_id, ...]``.
    """
    productos = cargar_productos()
    return {
        int(cat): [int(i) for i in grupo.index]
        for cat, grupo in productos.groupby("item_category_id", sort=False)
    }


@st.cache_data(show_spinner=False)
def cargar_estadisticas() -> dict:
    """Estadísticas de entrada del modelo (copia del API).

    Returns:
        Diccionario con ``columnas`` (min, max, mediana...) y ``modas``.
    """
    return json.loads(ARCHIVOS["estadisticas"].read_text(encoding="utf-8"))


# ---------------------------------------------------------------------------
# Ventas agregadas
# ---------------------------------------------------------------------------
@st.cache_data(show_spinner="Cargando ventas agregadas…")
def cargar_ventas() -> pd.DataFrame:
    """Ventas por mes, tienda y categoría con nombres para negocio.

    Returns:
        DataFrame con unidades, ingresos y etiquetas en español.
    """
    df = pd.read_parquet(ARCHIVOS["categoria"])
    tiendas = cargar_tiendas()
    categorias = cargar_categorias()
    df["tienda"] = df["shop_id"].map(tiendas["tienda"])
    df["ciudad"] = df["shop_id"].map(tiendas["ciudad"])
    df["categoria"] = df["item_category_id"].map(categorias["categoria"])
    df["grupo"] = df["item_category_id"].map(categorias["grupo"])
    df["periodo"] = df["date_block_num"].map(etiqueta_mes)
    return df


@st.cache_data(show_spinner=False)
def cargar_ventas_productos() -> pd.DataFrame:
    """Ventas por mes, tienda y producto (productos más vendidos).

    Returns:
        DataFrame con unidades e ingresos por producto.
    """
    return pd.read_parquet(ARCHIVOS["producto"])


# ---------------------------------------------------------------------------
# Filtros
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class Filtros:
    """Selección del usuario en la barra de filtros.

    Attributes:
        tiendas: IDs de tienda (vacío = todas).
        categorias: IDs de categoría (vacío = todas).
        desde: primer mes (``date_block_num``) incluido.
        hasta: último mes incluido.
    """

    tiendas: tuple[int, ...]
    categorias: tuple[int, ...]
    desde: int
    hasta: int

    def activos(self, ultimo_mes: int) -> bool:
        """Indica si hay algún filtro aplicado.

        Args:
            ultimo_mes: último mes disponible en los datos.

        Returns:
            ``True`` si el usuario restringió algo.
        """
        return bool(
            self.tiendas
            or self.categorias
            or self.desde > 0
            or self.hasta < ultimo_mes
        )


def filtrar(df: pd.DataFrame, filtros: Filtros) -> pd.DataFrame:
    """Aplica los filtros de tienda, categoría y rango de meses.

    Args:
        df: ventas con ``shop_id``, ``item_category_id`` y
            ``date_block_num``.
        filtros: selección del usuario.

    Returns:
        Subconjunto filtrado.
    """
    mascara = df["date_block_num"].between(filtros.desde, filtros.hasta)
    if filtros.tiendas:
        mascara &= df["shop_id"].isin(filtros.tiendas)
    if filtros.categorias:
        mascara &= df["item_category_id"].isin(filtros.categorias)
    return df[mascara]


# ---------------------------------------------------------------------------
# Agregaciones
# ---------------------------------------------------------------------------
def kpis(df: pd.DataFrame) -> dict[str, float | str]:
    """Indicadores principales de un conjunto de ventas.

    Args:
        df: ventas (filtradas o totales).

    Returns:
        Unidades, ingresos, promedio mensual de unidades, tienda y
        producto con más unidades.
    """
    if df.empty:
        return {
            "unidades": 0.0,
            "ingresos": 0.0,
            "promedio_mensual": 0.0,
            "top_tienda": "—",
            "top_tienda_unidades": 0.0,
        }
    por_tienda = df.groupby("tienda")["unidades"].sum()
    meses = df["date_block_num"].nunique()
    return {
        "unidades": float(df["unidades"].sum()),
        "ingresos": float(df["ingresos"].sum()),
        "promedio_mensual": float(df["unidades"].sum() / meses),
        "top_tienda": str(por_tienda.idxmax()),
        "top_tienda_unidades": float(por_tienda.max()),
    }


def top_productos(filtros: Filtros, n: int = 15) -> pd.DataFrame:
    """Productos con más unidades vendidas según los filtros.

    Args:
        filtros: selección del usuario.
        n: número de productos.

    Returns:
        DataFrame ``producto, categoria, unidades, ingresos``.
    """
    df = filtrar(cargar_ventas_productos(), filtros)
    top = (
        df.groupby(["item_id", "item_category_id"], as_index=False)[
            ["unidades", "ingresos"]
        ]
        .sum()
        .nlargest(n, "unidades")
    )
    productos = cargar_productos()
    categorias = cargar_categorias()
    top["producto"] = top["item_id"].map(productos["producto"])
    top["categoria"] = top["item_category_id"].map(categorias["categoria"])
    return top.reset_index(drop=True)


def serie_mensual(df: pd.DataFrame) -> pd.DataFrame:
    """Unidades e ingresos por mes.

    Args:
        df: ventas filtradas.

    Returns:
        DataFrame ordenado por mes con su etiqueta.
    """
    serie = df.groupby(["date_block_num", "periodo"], as_index=False)[
        ["unidades", "ingresos"]
    ].sum()
    bloque = serie["date_block_num"].astype("int64")
    serie["fecha"] = pd.to_datetime(
        {
            "year": 2013 + bloque // 12,
            "month": bloque % 12 + 1,
            "day": 1,
        }
    )
    return serie.sort_values("date_block_num")


def por_dimension(df: pd.DataFrame, dimension: str) -> pd.DataFrame:
    """Suma unidades e ingresos por una dimensión, de mayor a menor.

    Args:
        df: ventas filtradas.
        dimension: columna de agrupación (``tienda``, ``categoria``...).

    Returns:
        DataFrame ordenado de forma descendente por unidades.
    """
    return (
        df.groupby(dimension, as_index=False)[["unidades", "ingresos"]]
        .sum()
        .sort_values("unidades", ascending=False)
    )


def matriz_calor(
    df: pd.DataFrame, dimension: str, metrica: str, max_filas: int = 30
) -> pd.DataFrame:
    """Tabla dimensión × mes para el heatmap.

    Args:
        df: ventas filtradas.
        dimension: ``tienda`` o ``grupo``.
        metrica: ``unidades`` o ``ingresos``.
        max_filas: máximo de filas (las de mayor venta).

    Returns:
        Tabla pivote con meses en columnas (en orden cronológico).
    """
    tabla = df.pivot_table(
        index=dimension,
        columns="date_block_num",
        values=metrica,
        aggfunc="sum",
        fill_value=0,
    )
    orden = tabla.sum(axis=1).sort_values(ascending=False).index
    tabla = tabla.loc[orden[:max_filas]]
    tabla.columns = [etiqueta_mes(int(c)) for c in tabla.columns]
    return tabla


def estacionalidad(df: pd.DataFrame) -> pd.DataFrame:
    """Promedio de unidades e ingresos por mes del año.

    Primero se suma cada mes calendario (p. ej. diciembre 2013) y luego
    se promedian los años disponibles de ese mes.

    Args:
        df: ventas filtradas.

    Returns:
        DataFrame con ``month`` (1-12), nombre y promedios.
    """
    mensual = df.groupby(["date_block_num", "month"], as_index=False)[
        ["unidades", "ingresos"]
    ].sum()
    prom = mensual.groupby("month", as_index=False)[
        ["unidades", "ingresos"]
    ].mean()
    prom["nombre_mes"] = prom["month"].map(lambda m: MESES[m - 1])
    return prom


def tabla_detalle(df: pd.DataFrame) -> pd.DataFrame:
    """Datos filtrados con columnas en español para la tabla desplegable.

    Args:
        df: ventas filtradas.

    Returns:
        DataFrame listo para mostrar.
    """
    columnas = [
        "periodo",
        "shop_id",
        "tienda",
        "ciudad",
        "item_category_id",
        "categoria",
        "grupo",
        "unidades",
        "ingresos",
    ]
    salida = df.sort_values(["date_block_num", "shop_id", "item_category_id"])
    return salida[columnas].rename(columns=ETIQUETAS)


def dias_del_mes(bloque: int) -> int:
    """Días del mes de un ``date_block_num``.

    Args:
        bloque: mes consecutivo (0 = enero 2013).

    Returns:
        Número de días (28-31).
    """
    return calendar.monthrange(2013 + bloque // 12, bloque % 12 + 1)[1]
