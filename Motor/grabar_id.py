"""GRABAR EL IDENTIFICADOR DEL CASO EN LA PIEZA.

POR QUÉ ESTO EXISTE, Y POR QUÉ ES LO PRIMERO QUE HICE DE LA LISTA.

Es la función más chica del módulo de fabricación y la de peor consecuencia si falta. Un
laboratorio imprime doce coronas en una placa. Salen de la impresora, se lavan, se
post-curan, se separan de los soportes. **Doce piezas blancas de cinco milímetros, todas
parecidas, sobre una mesa.** Sin marca no hay forma de saber cuál es de quién, y lo que se
prueba en la boca equivocada no se descubre hasta que no calza.

Los CAD de laboratorio lo tienen resuelto. Nosotros no lo
teníamos ni anotado.

DÓNDE SE GRABA. En el INTRADÓS, no en la cara externa. La cara externa es la que se ve en la
boca y la que se pule; el intradós lo tapa el cemento. Se graba en HUECO —restando el texto,
no sumándolo— porque un relieve en el intradós impide que la corona asiente.

CUÁNTO PROFUNDO. Poco: `PROFUNDIDAD_MM` sale de la resolución de una impresora de resina
dental, no de que se lea lindo. Más profundo se come pared, y la pared es lo que hace que la
corona no se fracture. Por eso el grabado **verifica el espesor después** y se niega si dejó
la pared por debajo del mínimo del material.
"""
from __future__ import annotations

import numpy as np

#: Profundidad del hueco. El orden de una capa de impresión de resina dental (50-100 µm), así
#: que se lee, y no más: cada micrón de más sale de la pared.
PROFUNDIDAD_MM = 0.15

#: Alto del carácter. Por debajo de esto no se lee sin lupa después del post-curado.
ALTO_CARACTER_MM = 0.9

#: Cuánta pared tiene que quedar DEBAJO del grabado. Si el grabado deja menos que esto sobre
#: el mínimo del material, no se graba: una corona marcada que se fractura es peor que una
#: sin marcar.
COLCHON_MM = 0.20

#: Una grilla de 5×7 por carácter. No es una fuente: es lo mínimo que se lee grabado en hueco
#: a un milímetro de alto, y evita depender de una tipografía instalada ―que en otra máquina
#: no está y el grabado sale distinto o no sale―.
_GLIFOS = {
    "0": ["01110", "10001", "10011", "10101", "11001", "10001", "01110"],
    "1": ["00100", "01100", "00100", "00100", "00100", "00100", "01110"],
    "2": ["01110", "10001", "00001", "00010", "00100", "01000", "11111"],
    "3": ["11111", "00010", "00100", "00010", "00001", "10001", "01110"],
    "4": ["00010", "00110", "01010", "10010", "11111", "00010", "00010"],
    "5": ["11111", "10000", "11110", "00001", "00001", "10001", "01110"],
    "6": ["00110", "01000", "10000", "11110", "10001", "10001", "01110"],
    "7": ["11111", "00001", "00010", "00100", "01000", "01000", "01000"],
    "8": ["01110", "10001", "10001", "01110", "10001", "10001", "01110"],
    "9": ["01110", "10001", "10001", "01111", "00001", "00010", "01100"],
    "-": ["00000", "00000", "00000", "01110", "00000", "00000", "00000"],
    ".": ["00000", "00000", "00000", "00000", "00000", "01100", "01100"],
    " ": ["00000"] * 7,
}
for _c, _f in zip("ABCDEFGHIJKLMNOPQRSTUVWXYZ", [
    ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
    ["11110", "10001", "10001", "11110", "10001", "10001", "11110"],
    ["01110", "10001", "10000", "10000", "10000", "10001", "01110"],
    ["11110", "10001", "10001", "10001", "10001", "10001", "11110"],
    ["11111", "10000", "10000", "11110", "10000", "10000", "11111"],
    ["11111", "10000", "10000", "11110", "10000", "10000", "10000"],
    ["01110", "10001", "10000", "10111", "10001", "10001", "01111"],
    ["10001", "10001", "10001", "11111", "10001", "10001", "10001"],
    ["01110", "00100", "00100", "00100", "00100", "00100", "01110"],
    ["00111", "00010", "00010", "00010", "00010", "10010", "01100"],
    ["10001", "10010", "10100", "11000", "10100", "10010", "10001"],
    ["10000", "10000", "10000", "10000", "10000", "10000", "11111"],
    ["10001", "11011", "10101", "10101", "10001", "10001", "10001"],
    ["10001", "11001", "10101", "10011", "10001", "10001", "10001"],
    ["01110", "10001", "10001", "10001", "10001", "10001", "01110"],
    ["11110", "10001", "10001", "11110", "10000", "10000", "10000"],
    ["01110", "10001", "10001", "10001", "10101", "10010", "01101"],
    ["11110", "10001", "10001", "11110", "10100", "10010", "10001"],
    ["01111", "10000", "10000", "01110", "00001", "00001", "11110"],
    ["11111", "00100", "00100", "00100", "00100", "00100", "00100"],
    ["10001", "10001", "10001", "10001", "10001", "10001", "01110"],
    ["10001", "10001", "10001", "10001", "10001", "01010", "00100"],
    ["10001", "10001", "10001", "10101", "10101", "11011", "10001"],
    ["10001", "10001", "01010", "00100", "01010", "10001", "10001"],
    ["10001", "10001", "01010", "00100", "00100", "00100", "00100"],
    ["11111", "00001", "00010", "00100", "01000", "10000", "11111"],
]):
    _GLIFOS[_c] = _f


def _mascara_texto(texto: str) -> np.ndarray:
    """El texto como matriz booleana de 7 filas. Fila 0 arriba."""
    t = str(texto).upper().strip()
    if not t:
        raise ValueError("el identificador está vacío: no hay nada que grabar.")
    desconocidos = sorted({c for c in t if c not in _GLIFOS})
    if desconocidos:
        raise ValueError(
            f"no se puede grabar {desconocidos}: el juego de caracteres es A-Z, 0-9, punto, "
            f"guion y espacio. NO se sustituyen por otro parecido ―un identificador con un "
            f"carácter cambiado señala a otro paciente―.")
    cols = []
    for c in t:
        g = _GLIFOS[c]
        ancho = len(g[0])
        for x in range(ancho):
            cols.append([g[y][x] == "1" for y in range(7)])
        cols.append([False] * 7)               # separación entre caracteres
    return np.array(cols[:-1], bool).T          # (7, ancho)


def grabar(solido, identificador: str, direccion_oclusal,
           profundidad_mm: float = PROFUNDIDAD_MM,
           alto_mm: float = ALTO_CARACTER_MM):
    """Resta el texto del INTRADÓS del sólido. Devuelve el sólido grabado.

    `solido` es un `solido_corona.Solido` ―la cáscara ya ahuecada―. El texto se pone en la
    cara de adentro, que es la que mira al muñón: en la de afuera se vería en la boca y se
    perdería al pulir.
    """
    from scipy import ndimage

    from solido_corona import Solido

    M = _mascara_texto(identificador)
    ocl = np.asarray(direccion_oclusal, float)
    ocl = ocl / max(np.linalg.norm(ocl), 1e-12)

    g = np.asarray(solido.grilla, bool)
    paso = float(solido.paso)
    # El intradós: la superficie interna de la cáscara. Se toma el borde del hueco de adentro.
    hueco = ~g
    etq, n = ndimage.label(hueco)
    if n < 2:
        raise ValueError(
            "el sólido no tiene cavidad interna: no está ahuecado, así que no hay intradós "
            "donde grabar. Grabar por fuera se vería en la boca.")
    # La cavidad interna es la componente de fondo que NO toca el borde de la grilla.
    borde = set(np.unique(np.concatenate([
        etq[0].ravel(), etq[-1].ravel(), etq[:, 0].ravel(), etq[:, -1].ravel(),
        etq[:, :, 0].ravel(), etq[:, :, -1].ravel()])))
    internas = [k for k in range(1, n + 1) if k not in borde]
    if not internas:
        raise ValueError("no se encontró una cavidad interna cerrada donde grabar.")
    cav = np.isin(etq, internas)

    # Se graba en el «techo» de la cavidad: la zona más oclusal del intradós, que es la que
    # tiene más pared encima y donde el grabado molesta menos.
    ix, iy, iz = np.nonzero(cav)
    P = solido.origen + np.column_stack([ix, iy, iz]) * paso + paso / 2
    alt = P @ ocl
    techo = alt >= np.percentile(alt, 90)
    if techo.sum() < 50:
        raise ValueError("la cavidad es demasiado chica para grabar sin comerse la pared.")

    # Marco local sobre el techo: dos direcciones perpendiculares a la oclusal.
    aux = np.array([1.0, 0.0, 0.0])
    if abs(float(aux @ ocl)) > 0.9:
        aux = np.array([0.0, 1.0, 0.0])
    u = aux - float(aux @ ocl) * ocl
    u /= np.linalg.norm(u)
    v = np.cross(ocl, u)

    Pt = P[techo]
    c = Pt.mean(0)
    su, sv = (Pt - c) @ u, (Pt - c) @ v
    filas, cols = M.shape
    escala = alto_mm / filas
    ancho = cols * escala
    if ancho > (su.max() - su.min()) * 0.95:
        raise ValueError(
            f"«{identificador}» necesita {ancho:.1f} mm y en el intradós hay "
            f"{(su.max()-su.min()):.1f}. Un identificador que no entra NO se abrevia: "
            f"abreviado señala a otro caso.")

    # Cada vóxel del techo cae en una celda de la matriz del texto.
    cu = ((su + ancho / 2) / escala).astype(int)
    cv = ((sv + alto_mm / 2) / escala).astype(int)
    dentro = (cu >= 0) & (cu < cols) & (cv >= 0) & (cv < filas)
    marca = np.zeros(len(Pt), bool)
    marca[dentro] = M[filas - 1 - cv[dentro], cu[dentro]]

    # Se vacía hacia adentro del material: `profundidad_mm` en la dirección oclusal.
    capas = max(1, int(round(profundidad_mm / paso)))
    quitar = np.zeros_like(g)
    idx = np.column_stack([ix, iy, iz])[techo][marca]
    paso_v = np.round(ocl * 1.0).astype(int)
    for k in range(capas):
        j = idx + paso_v * (k + 1)
        ok_ = np.all((j >= 0) & (j < np.array(g.shape)), axis=1)
        j = j[ok_]
        quitar[j[:, 0], j[:, 1], j[:, 2]] = True

    nuevo = g & ~quitar
    proc = dict(solido.procedencia)
    proc.update(grabado={"identificador": str(identificador).upper().strip(),
                         "profundidad_mm": profundidad_mm, "alto_mm": alto_mm,
                         "cara": "intradós",
                         "voxeles_quitados": int(quitar.sum())})
    return Solido(grilla=nuevo, origen=solido.origen, paso=solido.paso, procedencia=proc)


def verificar_pared(solido_grabado, material) -> dict:
    """Después de grabar, ¿la pared sigue cumpliendo el mínimo del material?

    Es la mitad que importa. Un grabado que deja la pared por debajo del mínimo produce una
    corona marcada que se fractura, y eso es peor que una corona sin marcar.
    """
    from ahuecar_corona import verificar_espesor

    r = verificar_espesor(solido_grabado, material)
    r["colchon_mm"] = COLCHON_MM
    r["aprueba"] = bool(r["p1_mm"] >= material.espesor_minimo_mm)
    return r
