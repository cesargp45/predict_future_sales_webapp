"""Configuración de la web app: rutas, URL del API, menú y nombres.

La URL del API se toma de la variable de entorno ``SALES_API_URL`` (por
defecto ``http://127.0.0.1:8000``).
"""

import os
from pathlib import Path

import streamlit as st

# ---------------------------------------------------------------------------
# Rutas y API
# ---------------------------------------------------------------------------
RAIZ = Path(__file__).resolve().parents[1]
DATA_DIR = RAIZ / "data"
ARCHIVOS = {
    "categoria": DATA_DIR / "ventas_mes_tienda_categoria.parquet",
    "producto": DATA_DIR / "ventas_mes_tienda_producto.parquet",
    "tiendas": DATA_DIR / "tiendas.parquet",
    "categorias": DATA_DIR / "categorias.parquet",
    "productos": DATA_DIR / "productos.parquet",
    "estadisticas": DATA_DIR / "estadisticas_modelo.json",
}

#: URL por defecto del API (se puede cambiar con SALES_API_URL).
API_URL_DEFECTO = "http://127.0.0.1:8000"


def url_api() -> str:
    """URL base del API (variable ``SALES_API_URL`` o valor por defecto).

    Se lee en cada llamada para respetar cambios de la variable.

    Returns:
        URL sin "/" final.
    """
    return os.getenv("SALES_API_URL", API_URL_DEFECTO).rstrip("/")


#: (conexión, lectura) en segundos.
TIMEOUT = (3.0, 30.0)

# ---------------------------------------------------------------------------
# Menú lateral
# ---------------------------------------------------------------------------
MENU = {
    "Dashboard": {
        "icono": ":material/monitoring:",
        "frase": "Analítica de las ventas históricas",
    },
    "Predicción": {
        "icono": ":material/online_prediction:",
        "frase": "Estimación con el API, una o varias combinaciones "
        "tienda-producto",
    },
}

# ---------------------------------------------------------------------------
# Nombres en español
# ---------------------------------------------------------------------------
MESES = [
    "Ene", "Feb", "Mar", "Abr", "May", "Jun",
    "Jul", "Ago", "Sep", "Oct", "Nov", "Dic",
]  # fmt: skip
MESES_LARGOS = [
    "enero", "febrero", "marzo", "abril", "mayo", "junio", "julio",
    "agosto", "septiembre", "octubre", "noviembre", "diciembre",
]  # fmt: skip

ETIQUETAS = {
    "date_block_num": "Mes",
    "periodo": "Periodo",
    "year": "Año",
    "month": "Mes del año",
    "shop_id": "ID tienda",
    "tienda": "Tienda",
    "ciudad": "Ciudad",
    "tipo_tienda": "Tipo de tienda",
    "item_category_id": "ID categoría",
    "categoria": "Categoría",
    "grupo": "Grupo de categoría",
    "item_id": "ID producto",
    "producto": "Producto",
    "unidades": "Unidades vendidas",
    "ingresos": "Ingresos (rublos)",
}

#: Último mes del historial (octubre 2015) y mes a predecir por defecto.
ULTIMO_MES = 33
MES_PREDICCION = 34


def etiqueta_mes(bloque: int, largo: bool = False) -> str:
    """Convierte ``date_block_num`` en texto (0 -> "Ene 2013").

    Args:
        bloque: número de mes consecutivo (0 = enero 2013).
        largo: si es ``True`` usa el nombre completo del mes.

    Returns:
        Mes y año en español.
    """
    nombres = MESES_LARGOS if largo else MESES
    return f"{nombres[bloque % 12]} {2013 + bloque // 12}"


# ---------------------------------------------------------------------------
# Paleta (sobria) para tema claro y oscuro
# ---------------------------------------------------------------------------
PALETAS = {
    "light": {
        "primario": "#2A6F97",
        "secundario": "#E07A5F",
        "neutro": "#8A949E",
        "texto": "#1F2933",
        "rejilla": "#E4E7EB",
        "plantilla": "plotly_white",
        "secuencial": ["#F0F4F8", "#9FC2DA", "#4C8DB5", "#2A6F97", "#123B54"],
        "serie": ["#2A6F97", "#E07A5F", "#3D8B6E", "#B08D3C", "#7A5C99"],
    },
    "dark": {
        "primario": "#6FB1D9",
        "secundario": "#F2A48C",
        "neutro": "#9AA5B1",
        "texto": "#E4E7EB",
        "rejilla": "#2D3640",
        "plantilla": "plotly_dark",
        "secuencial": ["#1B232C", "#1F4E6B", "#2F7BA8", "#6FB1D9", "#CDE6F5"],
        "serie": ["#6FB1D9", "#F2A48C", "#7CC4A4", "#E0C27A", "#B79CD9"],
    },
}


def tema_activo() -> str:
    """Tema activo de Streamlit (``"light"`` o ``"dark"``).

    Returns:
        Nombre del tema; ``"light"`` si no se puede determinar.
    """
    try:
        tipo = st.context.theme.type
    except AttributeError:
        tipo = None
    return tipo if tipo in PALETAS else "light"


def colores_tema() -> dict:
    """Paleta de gráficas que corresponde al tema activo.

    Returns:
        Diccionario de colores del tema.
    """
    return PALETAS[tema_activo()]


# ---------------------------------------------------------------------------
# Formulario de predicción
# ---------------------------------------------------------------------------
#: Código explícito de "No disponible" (se envía como null al API).
NA = "NA"

#: Secciones del formulario: (columna, etiqueta, tipo de control).
#: Tipos: tienda, categoria, producto (listas con búsqueda); mes; derivado
#: (calculado, solo lectura); conteo (entero con flechas); lag_par (conteo
#: 0-20 con "No disponible"); lag (continua con "No disponible"); precio.
SECCIONES: list[tuple[str, list[tuple[str, str, str]]]] = [
    (
        "Tienda y producto",
        [
            ("shop_id", "Tienda", "tienda"),
            ("item_category_id", "Categoría", "categoria"),
            ("item_id", "Producto", "producto"),
        ],
    ),
    (
        "Mes a predecir",
        [
            ("date_block_num", "Mes a predecir", "mes"),
            ("month", "Mes del año (0 = enero)", "derivado"),
            ("days_in_month", "Días del mes", "derivado"),
        ],
    ),
    (
        "Antigüedad del producto y del par",
        [
            ("item_age", "Meses desde la 1.ª venta del producto", "conteo"),
            ("pair_age", "Meses desde la 1.ª venta en la tienda", "conteo"),
            ("item_is_new", "Producto nuevo (sin ventas previas)", "derivado"),
            ("pair_is_new", "Par nuevo (sin ventas en la tienda)", "derivado"),
        ],
    ),
    (
        "Historial del par tienda-producto (unidades)",
        [
            (f"cnt_lag_{k}", f"Hace {k} mes(es)", "lag_par")
            for k in (1, 2, 3, 6, 12)
        ],
    ),
    (
        "Historial del producto (promedio por tienda)",
        [
            (f"item_cnt_lag_{k}", f"Hace {k} mes(es)", "lag")
            for k in (1, 2, 3, 6, 12)
        ],
    ),
    (
        "Historial de categoría y tienda (promedio por par)",
        [
            *[
                (f"cat_cnt_lag_{k}", f"Categoría, hace {k} mes(es)", "lag")
                for k in (1, 2, 12)
            ],
            *[
                (f"shop_cnt_lag_{k}", f"Tienda, hace {k} mes(es)", "lag")
                for k in (1, 2, 12)
            ],
            *[
                (
                    f"shop_cat_cnt_lag_{k}",
                    f"Categoría en la tienda, hace {k} mes(es)",
                    "lag",
                )
                for k in (1, 2, 12)
            ],
        ],
    ),
    (
        "Precio",
        [("item_price_last", "Último precio del producto (rublos)", "precio")],
    ),
]

#: Columnas que se envían al API, en orden.
COLUMNAS_MODELO = [col for _, campos in SECCIONES for col, _, _ in campos]
#: Rango de pares en la predicción múltiple.
MIN_PARES, MAX_PARES = 1, 8
#: Tope del slider de precio (el modelo acota el precio en 4,999).
PRECIO_MAX_SLIDER = 5000.0
