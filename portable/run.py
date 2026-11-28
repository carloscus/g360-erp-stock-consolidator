import sys
from pathlib import Path
import socket
import time as _time

# --- Monkeypatch socket._fallback_socketpair para evitar WinError 10013 en Windows ---
# En Windows, socket.socketpair() usa _fallback_socketpair que hace bind(('127.0.0.1', 0)),
# y si el SO elige un puerto excluido por winnat (rango dinámico 49152-65535 con exclusiones
# como 49166-49365, 50000-50059, 5357), falla con PermissionError/OSError WinError 10013.
# La estrategia: reintentos con bind a puertos seguros (60000-65535) que están fuera de las
# exclusiones administradas de winnat.
_ORIGINAL_FALLBACK = socket._fallback_socketpair


def _socketpair_safe_retry(family=None, type=socket.SOCK_STREAM, proto=0):
    """socket.socketpair con reintentos usando puertos seguros 60000-65535."""
    err_last: Exception | None = None
    # Rango de puertos seguros: 60000-65535 (por encima de las exclusiones administradas:
    # 5357, 49166-49265, 49266-49365, 50000-50059). El rango dinámico es 49152-65535,
    # pero los puertos 60000+ evitan las exclusiones administradas conocidas.
    SAFE_PORT_RANGE = range(60000, 65536)

    # Intento 1: usar el fallback original (puede funcionar si el OS elige un buen puerto)
    try:
        if family is None:
            family = socket.AF_INET
        return _ORIGINAL_FALLBACK(family=family, type=type, proto=proto)
    except (PermissionError, OSError) as e:
        winerror = getattr(e, 'winerror', getattr(e, 'errno', None))
        is_win10013 = isinstance(e, OSError) and hasattr(e, 'winerror') and winerror == 10013
        msg_forbidden = isinstance(e, OSError) and "An attempt was made to access a socket in a way forbidden by its access permissions" in str(e)
        if not (is_win10013 or msg_forbidden):
            raise

    # Fallback original falló con WinError 10013 -> crear socketpair manual con puertos seguros
    for attempt in range(1, 21):
        for port in SAFE_PORT_RANGE:
            lsock: socket.socket | None = None
            csock: socket.socket | None = None
            try:
                lsock = socket.socket(family, type)
                csock = socket.socket(family, type)
                lsock.bind(('127.0.0.1', port))
                lsock.listen()
                csock.connect(('127.0.0.1', lsock.getsockname()[1]))
                a, _ = lsock.accept()
                # Retornar (csock, a) para compatibilidad con socket.socketpair()
                lsock.close()
                return (csock, a)
            except OSError:
                try:
                    if lsock:
                        lsock.close()
                except Exception:
                    pass
                try:
                    if csock:
                        csock.close()
                except Exception:
                    pass
                continue
            except Exception:
                try:
                    if lsock:
                        lsock.close()
                except Exception:
                    pass
                try:
                    if csock:
                        csock.close()
                except Exception:
                    pass
                raise

        # Si se agotaron todos los puertos del rango en este intento, esperar y retry
        _time.sleep(0.05 * attempt)

    # Si agotamos todos los intentos, lanzar el último error capturado
    if err_last is not None:
        raise err_last
    # Si algo inesperado, lanzar un error genérico
    raise OSError(10013, "WinError 10013: No se pudo crear socketpair después de 20 intentos")


# Aplicar el monkeypatch ANTES de que asyncio importa flet/ProactorEventLoop
socket._fallback_socketpair = _socketpair_safe_retry
socket.socketpair = _socketpair_safe_retry


# --- Resto del setup ---
BASE_DIR = Path(__file__).resolve().parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

# Forzar uso de certificados del sistema Windows
try:
    import pip_system_certs  # noqa: F401
except ImportError:
    pass

import flet as ft
from src.main import main

if __name__ == "__main__":
    try:
        ft.run(main)
    except Exception as e:
        print(f"\n[FATAL] Error al iniciar la aplicacion: {e}", flush=True)
        import traceback
        traceback.print_exc()
        input("\nPresione Enter para salir...")