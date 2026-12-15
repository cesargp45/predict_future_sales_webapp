"""Cliente HTTP del API de predicción y manejo de errores.

Esta capa no dibuja nada: devuelve datos o levanta ``ErrorAPI`` con un
mensaje en español que la vista muestra al usuario.
"""

from typing import Any

import requests

from core.config import TIMEOUT, url_api


class ErrorAPI(Exception):
    """Error al llamar al API, con tipo y mensaje para el usuario.

    Attributes:
        tipo: ``conexion``, ``timeout``, ``validacion``, ``servidor`` u
            ``otro``.
        mensaje: texto en español para mostrar.
        detalle: lista de causas devueltas por el API (si las hay).
    """

    def __init__(
        self, tipo: str, mensaje: str, detalle: list[str] | None = None
    ) -> None:
        """Crea el error.

        Args:
            tipo: categoría del error.
            mensaje: texto para el usuario.
            detalle: causas reportadas por el API.
        """
        super().__init__(mensaje)
        self.tipo = tipo
        self.mensaje = mensaje
        self.detalle = detalle or []


def _detalle(respuesta: requests.Response) -> list[str]:
    """Extrae el campo ``detail`` de una respuesta de error.

    Args:
        respuesta: respuesta HTTP.

    Returns:
        Lista de mensajes.
    """
    try:
        detalle = respuesta.json().get("detail", [])
    except ValueError:
        return [respuesta.text[:300]]
    if isinstance(detalle, str):
        return [detalle]
    return [str(d) for d in detalle]


def _llamar(metodo: str, ruta: str, cuerpo: Any = None) -> Any:
    """Hace la solicitud HTTP y traduce los errores.

    Args:
        metodo: ``GET`` o ``POST``.
        ruta: ruta del endpoint (p. ej. ``/predict_one_row``).
        cuerpo: JSON a enviar.

    Returns:
        JSON de la respuesta.

    Raises:
        ErrorAPI: si el API no responde, tarda demasiado o rechaza los
            datos.
    """
    base = url_api()
    url = f"{base}{ruta}"
    try:
        respuesta = requests.request(metodo, url, json=cuerpo, timeout=TIMEOUT)
    except requests.exceptions.ConnectTimeout as exc:
        raise ErrorAPI(
            "timeout",
            f"El API en {base} no aceptó la conexión a tiempo. "
            "Verifique que esté encendido.",
        ) from exc
    except requests.exceptions.ConnectionError as exc:
        raise ErrorAPI(
            "conexion",
            f"No se pudo conectar con el API en {base}. Verifique que "
            "esté corriendo (uvicorn app.main:app) o la variable "
            "SALES_API_URL.",
        ) from exc
    except requests.exceptions.Timeout as exc:
        raise ErrorAPI(
            "timeout",
            f"El API tardó más de {TIMEOUT[1]:.0f} segundos en responder. "
            "Intente de nuevo en un momento.",
        ) from exc
    except requests.exceptions.RequestException as exc:
        raise ErrorAPI("otro", f"Error al llamar al API: {exc}") from exc

    if respuesta.status_code == 422:
        raise ErrorAPI(
            "validacion",
            "El API rechazó los datos enviados (error 422).",
            _detalle(respuesta),
        )
    if respuesta.status_code >= 500:
        raise ErrorAPI(
            "servidor",
            f"El API tuvo un error interno ({respuesta.status_code}).",
            _detalle(respuesta),
        )
    if respuesta.status_code >= 400:
        raise ErrorAPI(
            "otro",
            f"El API respondió con el código {respuesta.status_code}.",
            _detalle(respuesta),
        )
    return respuesta.json()


def a_json(valor: Any) -> Any:
    """Convierte tipos de numpy/pandas a tipos nativos de Python.

    Args:
        valor: valor a enviar.

    Returns:
        ``int``, ``float``, ``None`` u otro valor serializable.
    """
    if valor is None:
        return None
    if hasattr(valor, "item"):  # numpy.int64, numpy.float32...
        return valor.item()
    return valor


def salud() -> dict[str, Any]:
    """Consulta ``GET /health``.

    Returns:
        Estado del API.
    """
    return _llamar("GET", "/health")


def predecir_una(fila: dict[str, Any]) -> dict[str, Any]:
    """Llama a ``POST /predict_one_row``.

    Args:
        fila: las 30 columnas de entrada.

    Returns:
        ``uuid``, ``item_cnt_month`` y ``timestamp``.
    """
    cuerpo = {k: a_json(v) for k, v in fila.items()}
    return _llamar("POST", "/predict_one_row", cuerpo)


def predecir_varias(filas: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Llama a ``POST /predict_multiple_rows``.

    Args:
        filas: lista de filas (1 a 1,000).

    Returns:
        Un resultado por fila, en el mismo orden.
    """
    cuerpo = [{k: a_json(v) for k, v in f.items()} for f in filas]
    return _llamar("POST", "/predict_multiple_rows", cuerpo)


def calcular_variables(
    shop_id: int, item_id: int, date_block_num: int
) -> dict[str, Any]:
    """Llama a ``POST /calcular_variables`` (historial real del par).

    Args:
        shop_id: tienda.
        item_id: producto.
        date_block_num: mes a predecir.

    Returns:
        ``variables`` (30 columnas) y ``advertencias``.
    """
    cuerpo = {
        "shop_id": int(shop_id),
        "item_id": int(item_id),
        "date_block_num": int(date_block_num),
    }
    return _llamar("POST", "/calcular_variables", cuerpo)
