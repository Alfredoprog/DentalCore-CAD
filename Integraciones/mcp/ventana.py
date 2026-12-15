"""La ventana del CAD abierta: el conector le habla a SU Motor, y lo que pide el chat aparece en pantalla.

La app (o el servidor de desarrollo) deja en la carpeta de datos de la app un `puente.json` con la dirección y una
clave que cambia en cada arranque. Sin ese archivo, o si no contesta, no hay ventana: el conector usa su propio Motor
(lo de antes). Sólo biblioteca estándar: el conector se empaqueta solo.
"""
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

ID = "app.dentalcore.cad"


def carpeta_de_datos() -> Path:
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / ID
    if os.name == "nt":
        return Path(os.environ.get("APPDATA", Path.home() / "AppData" / "Roaming")) / ID
    return Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share")) / ID


def leer_puente():
    """`(base, clave)` de la ventana abierta, o None. `DENTALCORE_SIN_VENTANA=1` la ignora (las pruebas: no le cargan
    nada a una ventana que el odontólogo tenga abierta)."""
    if os.environ.get("DENTALCORE_SIN_VENTANA") == "1":
        return None
    try:
        p = json.loads((carpeta_de_datos() / "puente.json").read_text(encoding="utf-8"))
        base, clave = p["base"], p["clave"]
    except (OSError, ValueError, KeyError, TypeError):
        return None
    # sólo la máquina propia: el archivo no puede mandar los pedidos a otro lado
    if not (base.startswith("http://127.0.0.1:") or base.startswith("http://localhost:")):
        return None
    # una app que se cerró de golpe no llega a borrarlo. En Windows no se pregunta así: ahí os.kill(pid, 0) MATA el
    # proceso; queda la conexión rechazada, que también termina en el Motor propio
    if os.name == "posix" and isinstance(p.get("pid"), int):
        try:
            os.kill(p["pid"], 0)
        except ProcessLookupError:
            return None
        except PermissionError:
            pass  # existe, de otro usuario: la clave decide
    return base, clave


class SinVentana(Exception):
    """No hay ventana abierta (o dejó de contestar)."""


def pedir(op: str, args: dict, tiempo_s: float = 600) -> dict:
    """La línea que contesta el Motor de la ventana: `{ok, resultado}` o `{ok: false, error}`.

    Sin tiempo corto a propósito: voxelizar una corona son minutos (como en `Frontend/vite/motor.ts`)."""
    puente = leer_puente()
    if puente is None:
        raise SinVentana("no hay una ventana de DentalCore CAD abierta")
    base, clave = puente
    pedido = urllib.request.Request(
        f"{base}/motor/chat", data=json.dumps({"op": op, "args": args}, allow_nan=False).encode(),
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {clave}"}, method="POST")
    try:
        with urllib.request.urlopen(pedido, timeout=tiempo_s) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        raise SinVentana(f"la ventana no aceptó el pedido ({e.code}): {e.read().decode(errors='replace')}") from e
    except (urllib.error.URLError, ConnectionError) as e:
        raise SinVentana(f"la ventana no contesta: {e}") from e


def disponible() -> bool:
    try:
        return bool(pedir("capacidades", {}, tiempo_s=5).get("ok"))
    except SinVentana:
        return False
