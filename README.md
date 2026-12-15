# Web app — Predict Future Sales

Web app en **Streamlit** para el equipo de negocio de 1C Company. Tiene dos
secciones:

* **Dashboard**: analítica de las ventas históricas (enero 2013 - octubre
  2015) con filtros, KPIs y gráficas. **Funciona sin el API.**
* **Predicción**: estima las unidades que venderá un producto en una
  tienda durante un mes (`item_cnt_month`), para una combinación o para
  varias a la vez. **Necesita el API corriendo.**

La web app **no carga el modelo**: lo usa por HTTP a través del API.

| Pieza | Repositorio | Rol |
|---|---|---|
| Investigación | [predict-future-sales](https://github.com/cesargp45/predict-future-sales) | EDA, pipeline y modelo (`.pkl`) |
| API | [predict_future_sales_api](https://github.com/cesargp45/predict_future_sales_api) | FastAPI, puerto 8000 |
| **Web app (este repo)** | [predict_future_sales_webapp](https://github.com/cesargp45/predict_future_sales_webapp) | Streamlit, puerto 8501 |

**Equipo:** César García, Sergio Ruano y Dorotthy Estrada.

---

## 1. Ejecutar

```bash
cd predict_future_sales_webapp
# (opcional) entorno aislado
conda create -n predict-future-sales-webapp python=3.12 -y
conda activate predict-future-sales-webapp

pip install -r requirements.txt
streamlit run app.py          # http://localhost:8501
```

Para la sección de Predicción, levante antes el API en otra terminal
(ver su README):

```bash
cd predict_future_sales_api
uvicorn app.main:app --reload  # http://127.0.0.1:8000
```

La URL del API se configura con la variable de entorno `SALES_API_URL`
(por defecto `http://127.0.0.1:8000`, definida en `core/config.py`):

```bash
# Linux / macOS
SALES_API_URL=http://mi-servidor:8000 streamlit run app.py
# Windows PowerShell
$env:SALES_API_URL = "http://mi-servidor:8000"; streamlit run app.py
```

> Si `st.dataframe` falla con `Symbol not found ... protobuf`, reinstale
> pyarrow: `pip install --force-reinstall --no-deps pyarrow`.

### Pruebas y estilo

```bash
pip install -r requirements-dev.txt
pytest -q          # 9 pruebas con AppTest (las de predicción usan el API real)
ruff check . && ruff format --check .   # PEP 8, líneas de 79 caracteres
```

## 2. Estructura (capas)

```text
predict_future_sales_webapp/
├── app.py                  # Entrada: configuración de página, menú y vista activa
├── .streamlit/config.toml  # Tema claro y oscuro
├── core/config.py          # Rutas, URL del API, menú, nombres en español, paleta, secciones del formulario
├── services/
│   ├── data.py             # Carga de datos (con caché), filtros y agregaciones
│   └── api.py              # Cliente HTTP del API y manejo de errores
├── components/
│   ├── menu.py             # Menú lateral con tarjetas
│   ├── filtros.py          # Barra horizontal de filtros
│   ├── kpis.py             # Fila de KPIs
│   ├── graficas.py         # Gráficas Plotly (paleta según el tema)
│   ├── formulario.py       # Campos del formulario y reglas de coherencia
│   └── resultados.py       # Modales, botón "Predecir" y mensajes de error
├── views/
│   ├── dashboard.py        # Vista Dashboard
│   └── prediccion.py       # Vista Predicción
├── data/                   # Datos agregados para el dashboard (5.6 MB)
├── scripts/preparar_datos.py
└── tests/test_app.py
```

Regla de capas: `views/` arma la pantalla, `components/` dibuja piezas
reutilizables, `services/` obtiene datos (archivo o API) sin dibujar nada
y `core/` guarda la configuración.

## 3. Datos del dashboard

`sales_train.csv` (95 MB) no se sube al repositorio. `scripts/preparar_datos.py`
lee los datos limpios del EDA (Proyecto 1) del repo de entrenamiento,
clonado al lado, y genera archivos Parquet livianos en `data/`:

| Archivo | Contenido | Tamaño |
|---|---|---|
| `ventas_mes_tienda_categoria.parquet` | Unidades e ingresos por mes × tienda × categoría (65,189 filas) | 0.5 MB |
| `ventas_mes_tienda_producto.parquet` | Mes × tienda × producto de los 3,000 productos más vendidos (75 % de las unidades), para el top de productos | 4.4 MB |
| `tiendas.parquet`, `categorias.parquet`, `productos.parquet` | Catálogos: nombre original en ruso, ID, ciudad, tipo de tienda, categoría y grupo en español | 0.7 MB |
| `estadisticas_modelo.json` | Copia de las estadísticas de entrada del API (medianas, modas y rangos para el formulario) | 0.01 MB |

```bash
python scripts/preparar_datos.py --repo "../Predict Future Sales" \
    --api ../predict_future_sales_api
```

Los datos se cargan con `@st.cache_data`, así no se leen en cada
interacción.

## 4. Dashboard

* **Filtros** en una fila: tienda (múltiple), categoría (múltiple) y rango
  de meses.
* **KPIs**: unidades vendidas, ingresos, ventas mensuales promedio, tienda
  con más ventas y producto más vendido. Con filtros activos, cada KPI
  muestra su variación porcentual contra el total sin filtros.
* **Gráficas** (una por fila, a todo el ancho; métrica unidades o
  ingresos):
  1. Evolución mensual (serie de tiempo con el promedio).
  2. Ventas por tienda (barras ordenadas).
  3. Ventas por categoría y productos más vendidos (barras).
  4. Heatmap por tienda o grupo de categoría y mes.
  5. Estacionalidad: promedio por mes del año, unidades e ingresos en
     **dos paneles** (sin doble eje Y).
* **Tabla desplegable** con los datos filtrados.
* Nombres en español; tiendas y productos con su nombre en ruso y su ID.

## 5. Predicción

### Una combinación

Formulario con las **30 variables del modelo** en secciones plegables:
tienda y producto, mes a predecir, antigüedad, historial del par,
historial del producto, historial de categoría y tienda, y precio.

| Tipo de variable | Control |
|---|---|
| Continua (promedios de ventas previas, precio) | Slider con el rango observado en los datos |
| Discreta de conteo (antigüedad, unidades del par) | Campo numérico con flechas |
| Categórica o ID (tienda, categoría, producto, mes) | Lista con búsqueda: muestra el nombre y envía el ID |
| Calculada (mes del año, días, banderas de novedad) | Solo lectura |

* **Valores iniciales** de una combinación típica: mediana de las
  numéricas y moda de tienda (31), categoría (40) y producto; el mes
  inicial es noviembre 2015 (34), el mes que se pronostica.
* **"No disponible"**: los lags y el precio tienen una casilla que guarda
  el código explícito `"NA"`, que se convierte en `null` al armar el JSON
  (el pipeline lo imputa).
* **Predecir** llama a `/predict_one_row` y abre un modal con las
  unidades estimadas, la fecha y hora (`dd/mm/aaaa - HH:mm:ss`) y el UUID.

**Decisión sobre los lags.** El modelo usa 19 lags (ventas de meses
anteriores del par, del producto, de la categoría y de la tienda), que un
usuario de negocio no conoce de memoria. Por eso el interruptor
*"Completar antigüedad, historial y precio con los datos reales (API)"*
pide al endpoint `/calcular_variables` del API las 30 variables de la
tienda, el producto y el mes elegidos. El API las calcula con el **mismo
paso `history` del pipeline entrenado**, así que coinciden exactamente con
las del entrenamiento. Los valores quedan editables para simular
escenarios ("¿y si el mes pasado hubiera vendido 10?"). El interruptor
inicia apagado para mostrar la combinación típica que pide la guía.

### Varias combinaciones

Matriz donde cada **columna es un par** ("Par 1" ... "Par 8") y cada
**fila una variable**, con las mismas secciones. Las continuas usan campo
numérico. Botones para agregar un par típico al final o quitar el último
(de 1 a 8). "Predecir n pares" llama a `/predict_multiple_rows` y abre un
modal con una tabla: par, tienda, producto, mes, predicción, fecha, UUID y
error.

### Coherencia (el API no la valida)

* El producto solo se elige dentro de la categoría seleccionada.
* El mes del año, los días del mes y las banderas `item_is_new` /
  `pair_is_new` se calculan, no se escriben.
* `pair_age ≤ item_age ≤ date_block_num` (límites de los campos).
* Un lag cuyo mes es anterior a enero 2013 queda "No disponible"; si el
  producto (o el par) aún no se vendía `k` meses antes, su lag queda en 0;
  un producto sin ventas previas no tiene precio.
* Se bloquea la predicción si el par vendió en un mes pero el promedio
  del producto en ese mes es 0, o si la categoría vendió en la tienda
  pero su promedio general o el de la tienda es 0.

### Errores

| Caso | Mensaje |
|---|---|
| El API no está corriendo | "El API no está corriendo. No se pudo conectar con el API en …" |
| Tardó demasiado (> 30 s) | "El API tardó demasiado…" |
| Datos rechazados (422) | "El API rechazó los datos (422)" + causas devueltas por el API |
| Error interno (500) | "El API tuvo un error interno" + detalle |

## 6. Identidad visual

Paleta sobria (azul petróleo `#2A6F97` + terracota `#E07A5F`) con
variantes clara y oscura en `.streamlit/config.toml`. Se cambia desde el
menú ⋮ → *Settings*. Las gráficas leen el tema activo
(`st.context.theme.type`) y usan la paleta correspondiente
(`core/config.py`).
