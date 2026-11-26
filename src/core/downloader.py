from __future__ import annotations

import time
from pathlib import Path

import requests
import tempfile

import os
from src.core.parsers import parse_source1_all
from src.core.constants import SOURCE1_DEFAULT_URL

MAX_RETRIES = 3
RETRY_BACKOFF = 2  # segundos base entre reintentos (crece linealmente)

# Tiempo de espera separado: (connect, read) en segundos.
# connect: cuánto esperar para establecer la conexión TCP.
# read: cuánto esperar una vez conectado para recibir datos.
REQUEST_TIMEOUT = (15, 60)

# Códigos HTTP de servidor que justifican reintento (transitorios).
RETRYABLE_STATUS = {500, 502, 503, 504}


def _is_transient(ex: requests.exceptions.RequestException) -> bool:
    """Decide si una excepción de requests merece reintento.

    Solo se reintenta fallos transitorios (timeout de conexión/lectura y
    errores de red temporales) y respuestas 5xx del servidor. No se reintenta
    en 4xx (credenciales, ruta inexistente, etc.) ni en errores de parsing,
    porque reintentar ciegamente cualquier string que contenga "connection"
    enmascara fallos de configuración que no se resuelven esperando.
    """
    if isinstance(ex, (
        requests.exceptions.ConnectTimeout,
        requests.exceptions.ReadTimeout,
        requests.exceptions.ConnectionError,
    )):
        return True
    if isinstance(ex, requests.exceptions.HTTPError):
        response = getattr(ex, "response", None)
        if response is not None and response.status_code in RETRYABLE_STATUS:
            return True
    return False



def _get_source1_url() -> str:
    return os.environ.get("G360_S1_URL", "").strip() or SOURCE1_DEFAULT_URL

def download_source1(url: str | None = None) -> dict[str, dict[str, dict]]:
    """Descarga y parsea el reporte de stock (Source 1) del ERP.

    Mantiene la misma firma y contrato de retorno que la versión original:
    recibe la URL (por defecto la constante SOURCE1_DEFAULT_URL) y devuelve
    el dict parseado por ``parse_source1_all``. Usa una sesión de requests
    con timeout separado (connect/read) y reintentos acotados a fallos
    transitorios para no fallar por picos momentáneos de red ni bloquear
    indefinidamente.
    """
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
    }

    last_exc: Exception | None = None
    target_url = (url or "").strip() or _get_source1_url()
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            with requests.Session() as session:
                session.headers.update(headers)
                resp = session.get(target_url, timeout=REQUEST_TIMEOUT)
                resp.raise_for_status()
                break
        except requests.exceptions.RequestException as ex:
            last_exc = ex
            if attempt < MAX_RETRIES and _is_transient(ex):
                time.sleep(RETRY_BACKOFF * attempt)
                continue
            raise
    else:
        if last_exc:
            raise last_exc

    suffix = _infer_ext(resp)
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        tmp.write(resp.content)
        tmp_path = tmp.name

    try:
        return parse_source1_all(tmp_path)
    finally:
        Path(tmp_path).unlink(missing_ok=True)


def _infer_ext(resp: requests.Response) -> str:
    ct = (resp.headers.get("content-type") or "").lower()
    if "spreadsheetml" in ct or "openxmlformats" in ct:
        return ".xlsx"
    if "excel" in ct:
        return ".xls"
    cd = resp.headers.get("content-disposition") or ""
    if ".xlsx" in cd:
        return ".xlsx"
    if ".xls" in cd:
        return ".xls"
    return ".xls"
