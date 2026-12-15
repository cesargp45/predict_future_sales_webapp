"""Genera los datos agregados y livianos de ``data/`` para la web app.

``sales_train.csv`` pesa ~95 MB (y la versión limpia del EDA ~370 MB), por
lo que no se sube a este repositorio. Este script lee los datos del repo
de entrenamiento (clonado al lado, carpeta ``Predict Future Sales``) y
escribe archivos Parquet pequeños:

* ``ventas_mes_tienda_categoria.parquet``: unidades e ingresos por mes,
  tienda y categoría (alimenta KPIs y casi todas las gráficas).
* ``ventas_mes_tienda_producto.parquet``: unidades e ingresos por mes,
  tienda y producto, solo de los productos más vendidos (top de
  productos con los filtros activos).
* ``tiendas.parquet``, ``categorias.parquet``, ``productos.parquet``:
  catálogos con el nombre original en ruso, el ID y nombres en español.
* ``estadisticas_modelo.json``: copia de las estadísticas de entrada del
  API (rangos, medianas y modas para el formulario de predicción).

Uso::

    python scripts/preparar_datos.py --repo "../Predict Future Sales"
"""

import argparse
import json
import shutil
from pathlib import Path

import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]
DATA = RAIZ / "data"
#: Productos (por unidades totales) que se guardan a nivel tienda-mes.
TOP_PRODUCTOS = 3000


def _leer_ventas(repo: Path) -> pd.DataFrame:
    """Lee las ventas diarias limpias del EDA (Proyecto 1).

    Args:
        repo: raíz del repo de entrenamiento.

    Returns:
        Ventas diarias con categoría en español, grupo, ciudad e ingreso.
    """
    columnas = [
        "date_block_num",
        "year",
        "month",
        "shop_id",
        "item_id",
        "item_category_id",
        "item_cnt_day",
        "revenue",
        "city",
        "shop_type",
        "category_es",
        "category_group",
    ]
    return pd.read_csv(
        repo / "data" / "interim" / "sales_clean_enriched.csv",
        usecols=columnas,
    )


def _catalogos(
    repo: Path, ventas: pd.DataFrame
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Arma los catálogos de tiendas, categorías y productos.

    Args:
        repo: raíz del repo de entrenamiento.
        ventas: ventas diarias limpias (para quedarse con tiendas reales).

    Returns:
        Tupla ``(tiendas, categorias, productos)``.
    """
    enriquecido = ventas
    crudo_tiendas = pd.read_csv(repo / "data" / "raw" / "shops.csv")
    tiendas = (
        enriquecido.drop_duplicates("shop_id")[
            ["shop_id", "city", "shop_type"]
        ]
        .merge(crudo_tiendas, on="shop_id", how="left")
        .rename(
            columns={
                "city": "ciudad",
                "shop_type": "tipo_tienda",
                "shop_name": "nombre_ru",
            }
        )
        .sort_values("shop_id")
        .reset_index(drop=True)
    )
    crudo_cat = pd.read_csv(repo / "data" / "raw" / "item_categories.csv")
    cat_es = enriquecido.drop_duplicates("item_category_id")[
        ["item_category_id", "category_es", "category_group"]
    ]
    categorias = (
        crudo_cat.merge(cat_es, on="item_category_id", how="left")
        .rename(
            columns={
                "item_category_name": "nombre_ru",
                "category_es": "categoria",
                "category_group": "grupo",
            }
        )
        .sort_values("item_category_id")
        .reset_index(drop=True)
    )
    # Categorías sin ventas en el historial: se usa el nombre original.
    categorias["categoria"] = categorias["categoria"].fillna(
        categorias["nombre_ru"]
    )
    categorias["grupo"] = categorias["grupo"].fillna("Otros")
    productos = pd.read_csv(repo / "data" / "raw" / "items.csv").rename(
        columns={"item_name": "nombre_ru"}
    )
    unidades = ventas.groupby("item_id")["item_cnt_day"].sum()
    productos["unidades_historicas"] = (
        productos["item_id"].map(unidades).fillna(0).astype("int32")
    )
    productos["item_id"] = productos["item_id"].astype("int16")
    productos["item_category_id"] = productos["item_category_id"].astype(
        "int16"
    )
    return tiendas, categorias, productos


def main() -> None:
    """Punto de entrada de la línea de comandos."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--repo",
        type=Path,
        default=RAIZ.parent / "Predict Future Sales",
        help="Raíz del repo de entrenamiento",
    )
    parser.add_argument(
        "--api",
        type=Path,
        default=RAIZ.parent / "predict_future_sales_api",
        help="Raíz del repo del API (estadísticas de entrada)",
    )
    args = parser.parse_args()
    DATA.mkdir(exist_ok=True)

    ventas = _leer_ventas(args.repo)
    claves = ["date_block_num", "year", "month", "shop_id"]

    por_categoria = (
        ventas.groupby(claves + ["item_category_id"], as_index=False)
        .agg(unidades=("item_cnt_day", "sum"), ingresos=("revenue", "sum"))
        .astype(
            {
                "date_block_num": "int8",
                "year": "int16",
                "month": "int8",
                "shop_id": "int8",
                "item_category_id": "int8",
                "unidades": "int32",
                "ingresos": "float64",
            }
        )
    )
    por_categoria.to_parquet(
        DATA / "ventas_mes_tienda_categoria.parquet", index=False
    )

    top = (
        ventas.groupby("item_id")["item_cnt_day"]
        .sum()
        .nlargest(TOP_PRODUCTOS)
        .index
    )
    por_producto = (
        ventas[ventas["item_id"].isin(top)]
        .groupby(claves + ["item_id", "item_category_id"], as_index=False)
        .agg(unidades=("item_cnt_day", "sum"), ingresos=("revenue", "sum"))
        .astype(
            {
                "date_block_num": "int8",
                "year": "int16",
                "month": "int8",
                "shop_id": "int8",
                "item_id": "int16",
                "item_category_id": "int8",
                "unidades": "int32",
                "ingresos": "float32",
            }
        )
    )
    por_producto.to_parquet(
        DATA / "ventas_mes_tienda_producto.parquet", index=False
    )

    tiendas, categorias, productos = _catalogos(args.repo, ventas)
    tiendas.to_parquet(DATA / "tiendas.parquet", index=False)
    categorias.to_parquet(DATA / "categorias.parquet", index=False)
    productos.to_parquet(DATA / "productos.parquet", index=False)

    origen = args.api / "app" / "resources" / "estadisticas_entrada.json"
    if origen.exists():
        shutil.copy2(origen, DATA / "estadisticas_modelo.json")
    resumen = {
        "ventas_diarias": len(ventas),
        "filas_categoria": len(por_categoria),
        "filas_producto": len(por_producto),
        "unidades_cubiertas_top": round(
            float(por_producto["unidades"].sum())
            / float(por_categoria["unidades"].sum()),
            4,
        ),
    }
    print(json.dumps(resumen, indent=2))
    for archivo in sorted(DATA.iterdir()):
        print(f"{archivo.name:40s} {archivo.stat().st_size / 1e6:6.2f} MB")


if __name__ == "__main__":
    main()
