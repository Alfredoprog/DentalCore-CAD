"""EL CASO PARA EL LABORATORIO. Una carpeta que el técnico entiende sin abrir este CAD.

QUÉ NECESITA EL LABORATORIO DE UN DISEÑO TERMINADO. Fabricarlo, no rediseñarlo. El CAM (fresadora o impresora)
abre STL; lo que el técnico necesita además es saber **qué es cada archivo y qué hay que hacer con él**: pieza,
tipo, material, color, y en un puente cuáles son pilares, cuáles pónticos y cuánto miden los conectores. Eso va en
dos formas: `caso.json` para un programa y `pedido.txt` para una persona.

POR QUÉ NO HAY UN PROYECTO NATIVO DE OTRO CAD. Mirado en los casos de demostración de un CAD de laboratorio
(05/12/2026): su archivo de orden guarda los parámetros comprimidos y con un hash; es el formato interno de su base,
no uno de intercambio. Los escáneres no lo escriben: cada uno exporta **su propia orden** (un XML legible con pieza,
tipo, material, color y roles del puente) más las mallas, y es el CAD de destino el que trae un importador para ese
escáner. O sea que la integración nativa la hace el destino, no el que exporta. Hasta que algún destino importe este
formato, lo que sirve es esto: nombres que dicen qué son, y un pedido completo.

Antes este módulo escribía códigos de tipo y material de destino sacados del conversor interno de otro programa.
Se sacaron (05/12/2026): no estaban verificados contra ningún destino real, agrupaban materiales distintos bajo un
mismo código, y el que fabrica lee el pedido, no el código.

EL IDA Y VUELTA CIERRA. Los nombres que se escriben acá son los que `piezas_caso.py` sabe leer. Un caso exportado y
vuelto a abrir tiene que dar exactamente las mismas piezas, sin ambigüedades y sin nada sin identificar — y eso se
comprueba en `pruebas/exportar_caso.py`.
"""
from __future__ import annotations

import hashlib
import json
import os
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone

import numpy as np

#: Lo que el odontólogo elige en el pedido. Es una lista para elegir, no para tipear: un material escrito a mano
#: («zirc», «zr multi») es el que el laboratorio interpreta mal. La marca y el lote van en `detalle_material`.
MATERIALES = (
    "Zirconia", "Zirconia multicapa", "Disilicato de litio", "Cerámica feldespática", "Cerámica híbrida",
    "Composite", "PMMA", "PEEK", "Metal-cerámica", "Cromo-cobalto", "Titanio", "Resina calcinable", "Resina impresa",
)

#: Lo que este CAD sabe diseñar. Un tipo que no produce, ofrecido igual, es una promesa que alguien va a cobrar.
TIPOS = ("corona", "carilla", "incrustacion", "onlay", "puente")


def _fdi_valido(fdi: int) -> bool:
    c, d = divmod(fdi, 10)
    return (1 <= c <= 4 and 1 <= d <= 8) or (5 <= c <= 8 and 1 <= d <= 5)


def _superior(fdi: int) -> bool:
    return fdi // 10 in (1, 2, 5, 6)


@dataclass
class Restauracion:
    """Una pieza diseñada, lista para salir: corona o carilla de UNA pieza."""
    fdi: int
    tipo: str                  #: `corona`, `carilla`, `incrustacion` u `onlay`
    material: str              #: uno de `MATERIALES`
    stl: bytes
    detalle_material: str = ""  #: marca, lote
    color: str = ""
    #: Lo que dijeron las validaciones de esta pieza. Va tal cual al manifiesto.
    validaciones: dict | None = None
    #: Lo que le sirve al CAM (`datos_cam`): eje de inserción, alto y caja en el marco de fresado.
    cam: dict | None = None
    #: Los parámetros de diseño con que se armó y midió, con su fuente: los que el laboratorio puede pedir.
    parametros: dict | None = None

    @property
    def piezas(self) -> list[int]:
        return [self.fdi]

    def verificar(self) -> None:
        if self.tipo not in ("corona", "carilla", "incrustacion", "onlay"):
            raise ValueError(
                f"«{self.tipo}» no es algo que este módulo sepa diseñar como pieza suelta. Sabe: corona, carilla, "
                f"incrustación, onlay "
                f"(y el puente, con `Puente`). Ofrecer un tipo que el CAD no produce es una promesa que después hay "
                f"que cumplir.")
        _verificar_comun(self.material, self.stl, f"la pieza {self.fdi}")
        if not _fdi_valido(self.fdi):
            raise ValueError(f"{self.fdi} no es un número de pieza FDI que exista.")


@dataclass
class Puente:
    """Un puente fusionado, de una sola malla. `piezas` en orden a lo largo de la arcada: (fdi, «pilar»|«póntico»).

    `conectores` uno por cada par vecino, en el mismo orden: {"entre": [a, b], "area_mm2": medida,
    "declarada_mm2": la pedida}. El área va MEDIDA (la de `medir_puente`), no la declarada: es la que el laboratorio
    tiene que poder comprobar.
    """
    piezas: list[tuple[int, str]]
    conectores: list[dict]
    material: str
    stl: bytes
    detalle_material: str = ""
    color: str = ""
    validaciones: dict | None = None
    cam: dict | None = None
    parametros: dict | None = None
    tipo: str = field(default="puente", init=False)

    @property
    def fdis(self) -> list[int]:
        return [f for f, _ in self.piezas]

    def verificar(self) -> None:
        _verificar_comun(self.material, self.stl, f"el puente {'-'.join(map(str, self.fdis))}")
        if len(self.piezas) < 2:
            raise ValueError("un puente tiene al menos dos unidades.")
        malos = [f for f in self.fdis if not _fdi_valido(f)]
        if malos:
            raise ValueError(f"{malos} no son números de pieza FDI que existan.")
        if len(set(self.fdis)) != len(self.fdis):
            raise ValueError(f"el puente repite piezas: {self.fdis}.")
        if len({_superior(f) for f in self.fdis}) != 1:
            raise ValueError(f"el puente mezcla piezas de arriba y de abajo: {self.fdis}.")
        roles = [r for _, r in self.piezas]
        if set(roles) - {"pilar", "póntico"}:
            raise ValueError(f"cada unidad es «pilar» o «póntico», no {sorted(set(roles) - {'pilar', 'póntico'})}.")
        if roles[0] != "pilar" or roles[-1] != "pilar":
            raise ValueError(
                f"el puente {'-'.join(map(str, self.fdis))} no termina en pilares de los dos lados: este CAD no "
                f"diseña cantiléver, y declarar uno que no diseñó es un puente que se fabrica sin haberse medido.")
        pares = [list(map(int, c.get("entre", []))) for c in self.conectores]
        esperados = [[a, b] for a, b in zip(self.fdis, self.fdis[1:])]
        if pares != esperados:
            raise ValueError(
                f"los conectores {pares} no son los de las unidades vecinas {esperados}: el laboratorio no sabría "
                f"qué unión es cuál.")
        sin = [c["entre"] for c in self.conectores if not c.get("area_mm2")]
        if sin:
            raise ValueError(f"los conectores {sin} no traen el área medida: sin ella no hay cómo comprobarlos.")


def datos_cam(V, eje) -> dict:
    """LO QUE EL CAM NECESITA PARA UBICAR LA PIEZA EN EL DISCO O EL BLOQUE, en el marco del eje de inserción.

    La malla sale en las coordenadas del escaneo (así calza sobre las arcadas); el CAM la tiene que girar para fresarla
    desde el eje de inserción, y para elegir el disco necesita el alto en esa dirección. Esto le da:
    · `eje_insercion`: unitario, en coordenadas del escaneo, del intradós hacia afuera (hacia oclusal o incisal en una
      corona, hacia vestibular en una carilla);
    · `matriz_al_marco_cam` (4×4, en filas): lleva la malla a un marco con el eje en +Z, el lado más largo de la planta
      en X (el eje principal de la proyección) y la caja apoyada en el origen;
    · `caja_mm` [largo, ancho, alto] en ese marco, y `alto_mm` (el alto a lo largo del eje).
    Es geometría, no una estrategia de fresado: el que fabrica decide orientación final, conectores de sostén y anidado.
    """
    V = np.asarray(V, float).reshape(-1, 3)
    e = np.asarray(eje, float).reshape(3)
    n = float(np.linalg.norm(e))
    if not np.isfinite(n) or n < 1e-9 or len(V) == 0:
        raise ValueError("sin eje de inserción (o sin malla) no hay marco de fresado: el CAM no sabe desde dónde fresar.")
    e = e / n
    a = np.eye(3)[int(np.argmin(np.abs(e)))]
    u0 = np.cross(e, a); u0 /= np.linalg.norm(u0)
    w0 = np.cross(e, u0)
    P = V - V.mean(0)
    Q = np.stack([P @ u0, P @ w0], 1)
    val, vec = np.linalg.eigh(Q.T @ Q)
    c, s_ = vec[:, int(np.argmax(val))]
    u = c * u0 + s_ * w0; u /= np.linalg.norm(u)
    w = np.cross(e, u)
    R = np.stack([u, w, e])            # filas: X, Y, Z del marco; u × w = e, así que es una rotación (det +1)
    X = V @ R.T
    mn, mx = X.min(0), X.max(0)
    T = np.eye(4)
    T[:3, :3], T[:3, 3] = R, -mn
    caja = mx - mn
    return {"eje_insercion": [round(float(x), 6) for x in e], "alto_mm": round(float(caja[2]), 3),
            "caja_mm": [round(float(x), 3) for x in caja], "matriz_al_marco_cam": [[float(x) for x in f] for f in T],
            "sistema_de_la_malla": "el del escaneo (calza sobre las arcadas tal como vienen)"}


def _sha256(datos: bytes) -> str:
    return hashlib.sha256(datos).hexdigest()


def _verificar_comun(material: str, stl: bytes, que: str) -> None:
    if material not in MATERIALES:
        raise ValueError(
            f"el material «{material}» no está en la lista ({', '.join(MATERIALES)}). **No se manda un caso con el "
            f"material en blanco o adivinado**: el laboratorio fabrica lo que dice el pedido, y un disilicato fresado "
            f"como zirconia se fractura.")
    if not stl:
        raise ValueError(f"{que} no trae malla.")


def _nombre(rol: str, arcada: str | None = None, fdi: int | None = None, n: int | None = None,
            tramo: list[int] | None = None) -> str:
    """El nombre de archivo. Tiene que ser legible por `piezas_caso.py`: ver el ida y vuelta."""
    partes = [rol]
    if arcada:
        partes.append(arcada)
    if fdi is not None:
        partes.append(str(fdi))
    if tramo:
        partes += [str(f) for f in tramo]
    if n is not None:
        partes.append(str(n))
    return "_".join(partes) + ".stl"


def escribir_caso(destino: str, restauraciones: list[Restauracion | Puente],
                  arcadas: dict[str, bytes] | None = None,
                  mordidas: list[bytes] | None = None,
                  preparaciones: dict[int, bytes] | None = None,
                  modelos: dict[str, bytes] | None = None,
                  troqueles: dict[str, bytes | dict[int, bytes]] | None = None,
                  paciente: dict | None = None,
                  procedencia: dict | None = None) -> dict:
    """Escribe la carpeta del caso y devuelve el manifiesto.

    `arcadas`   {"superior": stl, "inferior": stl} — lo que se escaneó.
    `mordidas`  los registros de mordida, en orden.
    `preparaciones` {fdi: stl} — el muñón tallado, para verificar el ajuste.
    `modelos`   {arcada: stl} — el modelo para imprimir (con el alojamiento si se cortó troquel).
    `troqueles` {arcada: stl o {fdi: stl}} — el troquel removible de esa arcada; varios (los pilares de un puente) van
                con el número de su pieza: `troquel_superior_14.stl`, que `piezas_caso` lee como el tallado del 14.
    """
    if not restauraciones:
        raise ValueError("un caso sin ninguna restauración no se exporta.")
    for r in restauraciones:
        r.verificar()
    piezas = [f for r in restauraciones for f in (r.fdis if isinstance(r, Puente) else r.piezas)]
    if len(set(piezas)) != len(piezas):
        rep = sorted({p for p in piezas if piezas.count(p) > 1})
        raise ValueError(
            f"hay más de una restauración para la misma pieza: {rep}. No se elige entre ellas ni se numeran solas: "
            f"una de las dos es la buena y este módulo no sabe cuál.")
    for que, d in (("arcada", arcadas), ("modelo", modelos), ("troquel", troqueles)):
        for arc in (d or {}):
            if arc not in ("superior", "inferior"):
                raise ValueError(f"«{arc}» no es una arcada ({que}). Van «superior» e «inferior».")
    for arc, t in (troqueles or {}).items():
        sup = arc == "superior"
        if isinstance(t, dict) and any((int(f) // 10 in (1, 2, 5, 6)) != sup or not 1 <= int(f) % 10 <= 8 for f in t):
            raise ValueError(f"los troqueles {sorted(t)} no son todos piezas de la arcada {arc}.")
        if arc not in (modelos or {}):
            raise ValueError(f"hay troquel {arc} sin su modelo: el troquel solo no tiene dónde calzar.")

    os.makedirs(destino, exist_ok=True)
    escritos = []

    huellas = {}

    def poner(nombre, datos):
        with open(os.path.join(destino, nombre), "wb") as f:
            f.write(datos)
        escritos.append(nombre)
        huellas[nombre] = _sha256(datos)

    for arc, stl in (arcadas or {}).items():
        poner(_nombre("arcada", arc), stl)
    for i, stl in enumerate(mordidas or [], 1):
        poner(_nombre("mordida", n=i), stl)
    for fdi, stl in (preparaciones or {}).items():
        poner(_nombre("tallado", fdi=fdi), stl)
    for arc, stl in (modelos or {}).items():
        poner(_nombre("modelo", arc), stl)
    for arc, stl in (troqueles or {}).items():
        if isinstance(stl, dict):
            for fdi, x in sorted(stl.items()):
                poner(_nombre("troquel", arc, fdi=int(fdi)), x)
        else:
            poner(_nombre("troquel", arc), stl)

    items = []
    for r in restauraciones:
        comun = {"tipo": r.tipo, "material": r.material, "detalle_material": r.detalle_material,
                 "color": r.color, "validaciones": r.validaciones or {}, "sha256": _sha256(r.stl)}
        if r.cam:
            comun["cam"] = r.cam
        if r.parametros:
            # la huella de los parámetros: si alguien los cambia en el JSON, ya no es el diseño que se midió
            comun["parametros"] = r.parametros
            comun["parametros_sha256"] = _sha256(json.dumps(r.parametros, sort_keys=True, ensure_ascii=False).encode())
        if isinstance(r, Puente):
            nombre = _nombre("puente", tramo=r.fdis)
            items.append({"archivo": nombre, "piezas": [{"fdi": f, "rol": rol} for f, rol in r.piezas],
                          "conectores": r.conectores, **comun})
        else:
            nombre = _nombre("restauracion", fdi=r.fdi)
            items.append({"archivo": nombre, "fdi": r.fdi, **comun})
        poner(nombre, r.stl)

    manifiesto = {
        "formato": "dentalcore-caso/3",
        "id": str(uuid.uuid4()),
        "fecha": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "paciente": paciente or {},
        "restauraciones": items,
        "modelos": sorted(modelos or {}),
        "troqueles": sorted(troqueles or {}),
        "archivos": sorted(escritos),
        "sha256": dict(sorted(huellas.items())),
        "procedencia": procedencia or {},
    }
    with open(os.path.join(destino, "caso.json"), "w", encoding="utf-8") as f:
        json.dump(manifiesto, f, ensure_ascii=False, indent=2)
    manifiesto["archivos"] = sorted(escritos + ["caso.json"])
    return manifiesto


def formulario(manifiesto: dict) -> str:
    """El pedido en texto, para que lo lea una persona.

    Existe porque el manifiesto es para un programa y **el que fabrica es alguien**. Un caso que sólo se puede leer
    con un parser es un caso que se importa mal y nadie lo nota.
    """
    L = ["PEDIDO AL LABORATORIO", ""]
    p = manifiesto.get("paciente") or {}
    if p:
        L += [f"  Paciente: {p.get('nombre', '—')}   ({p.get('id', 's/id')})", ""]
    for it in manifiesto["restauraciones"]:
        if it["tipo"] == "puente":
            fd = [x["fdi"] for x in it["piezas"]]
            L.append(f"  Puente {'-'.join(map(str, fd))} · {len(fd)} unidades, una sola pieza")
            L.append(f"      pilares         : {', '.join(str(x['fdi']) for x in it['piezas'] if x['rol'] == 'pilar')}")
            L.append(f"      pónticos        : {', '.join(str(x['fdi']) for x in it['piezas'] if x['rol'] == 'póntico')}")
            for c in it["conectores"]:
                ped = f" (pedido {c['declarada_mm2']:.1f})" if c.get("declarada_mm2") else ""
                L.append(f"      conector {c['entre'][0]}-{c['entre'][1]}  : {c['area_mm2']:.1f} mm² medidos{ped}")
        else:
            L.append(f"  Pieza {it['fdi']} · {it['tipo']}")
        L.append(f"      material        : {it['material']}"
                 + (f" — {it['detalle_material']}" if it["detalle_material"] else ""))
        if it["color"]:
            L.append(f"      color           : {it['color']}")
        if it.get("cam"):
            c = it["cam"]["caja_mm"]
            L.append(f"      alto            : {it['cam']['alto_mm']:.2f} mm a lo largo del eje de inserción "
                     f"(caja {c[0]:.1f} × {c[1]:.1f} × {c[2]:.1f} mm)".replace(".", ","))
        for k, v in (it.get("parametros") or {}).items():
            L.append(f"      {k:16s}: {v}")
        for k, v in (it.get("validaciones") or {}).items():
            L.append(f"      {k:16s}: {v}")
        L.append(f"      archivo         : {it['archivo']}")
        L.append("")
    for arc in manifiesto.get("modelos", []):
        tq = [f for f in manifiesto.get("archivos", []) if f.startswith(f"troquel_{arc}")]
        L.append(f"  Modelo {arc} para imprimir: modelo_{arc}.stl"
                 + (f" (con el alojamiento) + {' + '.join(tq)}" if tq else ""))
    if manifiesto.get("modelos"):
        L.append("")
    L.append("  Los STL están en milímetros, en el sistema de coordenadas del escaneo: la restauración calza")
    L.append("  sobre las arcadas tal como vienen.")
    return "\n".join(L)
