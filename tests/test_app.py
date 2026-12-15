"""Pruebas de la web app con ``streamlit.testing.v1.AppTest``.

Las pruebas de predicción llaman al API real: levántelo antes con
``uvicorn app.main:app`` en el repo ``predict_future_sales_api``. Si el
API no responde, esas pruebas se omiten.

Ejecutar con::

    pytest -q
"""

import os
from pathlib import Path

import pytest
import requests
from streamlit.testing.v1 import AppTest

API = os.getenv("SALES_API_URL", "http://127.0.0.1:8000")
APP = str(Path(__file__).resolve().parents[1] / "app.py")


def _api_activo() -> bool:
    """Indica si el API responde en ``/health``."""
    try:
        return requests.get(f"{API}/health", timeout=3).ok
    except requests.RequestException:
        return False


requiere_api = pytest.mark.skipif(
    not _api_activo(), reason="El API no está corriendo"
)


def _app() -> AppTest:
    """Crea y ejecuta la app."""
    at = AppTest.from_file(APP, default_timeout=120)
    at.run()
    assert not at.exception
    return at


def _prediccion(at: AppTest) -> AppTest:
    """Navega a la vista de predicción."""
    at.radio(key="menu").set_value("Predicción").run()
    assert not at.exception
    return at


def test_dashboard_completo() -> None:
    """KPIs, 6 gráficas y tabla sin errores y sin usar el API."""
    at = _app()
    assert [m.label for m in at.metric] == [
        "Unidades vendidas",
        "Ingresos (rublos)",
        "Ventas mensuales promedio",
        "Tienda con más ventas",
        "Producto más vendido",
    ]
    assert len(at.get("plotly_chart")) == 6
    assert len(at.dataframe) == 1


def test_dashboard_filtros_muestran_variacion() -> None:
    """Con filtros activos, los KPIs muestran la variación vs. total."""
    at = _app()
    at.multiselect(key="filtro_tiendas").set_value([31]).run()
    at.select_slider(key="filtro_meses").set_value((12, 23)).run()
    assert not at.exception
    assert "vs. total" in at.metric[0].delta
    assert at.metric[0].delta.startswith("-")


def test_dashboard_heatmap_por_grupo_e_ingresos() -> None:
    """Las opciones de métrica y del heatmap funcionan."""
    at = _app()
    at.segmented_control(key="metrica").set_value("ingresos").run()
    at.segmented_control(key="dimension_heatmap").set_value("grupo").run()
    assert not at.exception


def test_sin_api_muestra_error_de_conexion() -> None:
    """Con el API apagado, la predicción explica el problema."""
    os.environ["SALES_API_URL"] = "http://127.0.0.1:8999"
    try:
        at = AppTest.from_file(APP, default_timeout=120)
        at.run()
        at.radio(key="menu").set_value("Predicción").run()
        assert not at.exception
        assert any("no está corriendo" in e.value for e in at.error)
    finally:
        os.environ.pop("SALES_API_URL")


@requiere_api
def test_una_combinacion_tipica() -> None:
    """La combinación típica se predice y el modal trae fecha y UUID."""
    at = _prediccion(_app())
    assert at.selectbox(key="una_date_block_num").value == 34
    at.button(key="predecir_una").click().run()
    assert not at.exception
    assert at.metric[0].label == "Ventas estimadas del mes"
    assert any("UUID" in m.value for m in at.markdown)


@requiere_api
def test_historial_real_igual_al_api() -> None:
    """Con historial automático, la predicción coincide con el API."""
    at = _prediccion(_app())
    at.selectbox(key="una_item_category_id").set_value(30).run()
    at.selectbox(key="una_item_id").set_value(2252).run()
    at.selectbox(key="una_shop_id").set_value(25).run()
    at.toggle(key="una__auto").set_value(True).run()
    assert at.number_input(key="una_cnt_lag_1").value == 4
    at.button(key="predecir_una").click().run()
    variables = requests.post(
        f"{API}/calcular_variables",
        json={"shop_id": 25, "item_id": 2252, "date_block_num": 34},
        timeout=30,
    ).json()["variables"]
    esperado = requests.post(
        f"{API}/predict_one_row", json=variables, timeout=30
    ).json()["item_cnt_month"]
    assert at.metric[0].value == f"{esperado:.2f} unidades"


@requiere_api
def test_coherencia_bloquea_combinacion_imposible() -> None:
    """Par con ventas pero producto sin ventas: no se llama al API."""
    at = _prediccion(_app())
    at.number_input(key="una_item_age").set_value(20).run()
    at.number_input(key="una_pair_age").set_value(20).run()
    at.number_input(key="una_cnt_lag_1").set_value(5).run()
    at.slider(key="una_item_cnt_lag_1").set_value(0.0).run()
    assert any("promedio del producto" in w.value for w in at.warning)
    at.button(key="predecir_una").click().run()
    assert any("Corrija" in e.value for e in at.error)
    assert not at.metric


@requiere_api
def test_mes_temprano_deja_lags_no_disponibles() -> None:
    """En febrero 2013 (mes 1) los lags de 2+ meses quedan null."""
    at = _prediccion(_app())
    at.selectbox(key="una_date_block_num").set_value(1).run()
    assert at.text_input(key="una_cat_cnt_lag_2_fijo").value == (
        "No disponible"
    )
    assert at.number_input(key="una_item_age").value <= 1
    at.button(key="predecir_una").click().run()
    assert not at.exception
    assert at.metric


@requiere_api
def test_varias_combinaciones() -> None:
    """La matriz agrega pares, predice y muestra la tabla del modal."""
    at = _prediccion(_app())
    at.segmented_control(key="modo_prediccion").set_value(
        "Varias combinaciones"
    ).run()
    at.button[0].click().run()  # agregar par -> 3 pares
    at.toggle(key="matriz__auto").set_value(True).run()
    at.selectbox(key="par2_item_category_id").set_value(30).run()
    at.selectbox(key="par2_item_id").set_value(2252).run()
    at.selectbox(key="par2_shop_id").set_value(25).run()
    at.button(key="predecir_varias").click().run()
    assert not at.exception
    tabla = at.dataframe[0].value
    assert list(tabla["Par"]) == ["Par 1", "Par 2", "Par 3"]
    assert tabla["Predicción (unidades)"].notna().all()
    assert (tabla["Error"] == "").all()
