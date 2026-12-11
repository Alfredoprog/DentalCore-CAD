"""ABRIR UN CASO QUE VIENE DE OTRO CAD. Lo que el proyecto declara, comprobado contra los escaneos.

EL PROBLEMA. Un laboratorio tiene sus casos guardados con los archivos de proyecto XML que escribe otro CAD
(`.dentalProject`, `.constructionInfo`, `.scanInfo`, `.matrix4`, `.implantPosition`): qué se hace en cada pieza, el
eje, el margen ya marcado, qué escaneo es cuál y qué piezas ya están diseñadas. Sin leerlos, abrir ese caso acá es
volver a marcar todo.

DE DÓNDE SALE. Del lector de Apex DentalCraft (`src/core/cad_interop.rs`, GPL-3.0, v0.6.6), pasado a Python con la
librería estándar. Lo que cambia respecto de él, y por qué:

  · **El escaneo se encuentra por nombre, por hash y por sufijo.** Los casos se renombran (en las demos el proyecto
    nombra `2019-10-07_00001-025-lowerjaw.stl` y en la carpeta está `…_99999-044-lowerjaw.stl`). Apex sólo busca el
    nombre y, si no está, carga cualquier malla de la carpeta. Acá: el nombre exacto; si no, el SHA-1 que el propio
    proyecto guarda; si no, el único archivo con el mismo sufijo (`-lowerjaw.stl`). Lo que no se resuelve se dice.
  · **La geometría veta.** El margen declarado tiene que estar SOBRE el escaneo resuelto: se mide la distancia de
    sus puntos a la superficie (en las demos, p95 ≤ 0,003 mm). Si no coincide, el margen no se ofrece: un margen
    sobre el escaneo equivocado es una corona que no asienta y nadie lo ve en la pantalla.
  · **Sólo `PreparationMargin`.** El `.scanInfo` trae también un `Margin` que NO cae sobre el escaneo (a 0,3–26 mm
    en las demos): es otra cosa (del diseño), y tomarlo por el margen de la preparación sería el error de arriba.

LO QUE NO SE LEE: datos del paciente, de la práctica y del técnico, rutas de la máquina de origen, hashes de usuario y
firmas. No hacen falta para diseñar y son de terceros.

LOS ESQUELÉTICOS (`.partialInfo`, XML): el marco colado o fresado (material, eje de inserción, fresa, matriz) y las
reconstrucciones que se le unen o encera (uso, piezas y, por pieza, su margen y eje de fresado). El margen de cada pieza
se ofrece sólo si está sobre su reconstrucción (en las demos, p95 0,000 mm: sobre la reconstrucción y sobre la arcada).

LA ESCENA (`.dentalCAD`, al final del archivo): un paso intermedio del diseño guardado en binario. Se lee y se dice
en qué difiere del proyecto (uniones, ejes, tipo), sin pisarlo.
"""

from __future__ import annotations

import hashlib
import os
import re
import xml.etree.ElementTree as ET

import numpy as np

#: tipo de trabajo del proyecto → el nuestro. Lo que no está acá se informa con su nombre original, sin adivinar.
TIPOS = {
    "AnatomicCrown": "corona", "OverlayCrown": "corona", "OverpressCrown": "corona", "ProvisionalCrown": "corona",
    "Coping": "cofia", "OffsetCoping": "cofia", "OffsetSubstructure": "estructura",
    "AnatomicPontic": "pontico", "ReducedPontic": "pontico", "WaxupPontic": "pontico", "OverpressPontic": "pontico",
    "ProvisionalPontic": "pontico",
    "Veneer": "carilla", "AnatomicInlay": "incrustacion",
    "BiteSplint": "ferula", "BiteSplintTooth": "ferula",
    "BarSegment": "barra", "BarPillar": "barra",
    "PrimaryTelescope": "telescopica", "SecondaryTelescope": "telescopica",
    "AnatomicWaxup": "encerado", "ReducedWaxup": "encerado", "MockupTooth": "encerado",
    "PartialFramework": "esqueletico", "ProstheticTooth": "diente_protesis",
    "HealthyTooth": "sano", "Antagonist": "antagonista",
}
#: tipo de escaneo del proyecto → el rol de `piezas_caso`
ROLES_ESCANEO = {
    "UnsegmentedJaw": "arcada", "Antagonist": "antagonista", "UnsegmentedTooth": "tallado", "SituScan": "preop",
    "WaxupScan": "encerado", "ScanAbutmentScan": "scanbody",
}
#: un margen declarado está sobre su escaneo si el 95 % de sus puntos queda a menos de esto de la superficie. Medido
#: en las 33 piezas con margen de las demos que trae el paquete de estudio: p95 entre 0,000 y 0,003 mm (lo que cuesta
#: escribir un float en texto). 0,05 deja un orden de magnitud de holgura y sigue muy por debajo de un error clínico.
MARGEN_SOBRE_ESCANEO_MM = 0.05

EXT_PROYECTO = (".dentalproject", ".constructioninfo", ".scaninfo")
MALLAS = (".stl", ".ply", ".obj", ".off")


def _hijo(n, *tags):
    for t in tags:
        h = n.find(t)
        if h is not None:
            return h
    return None


def _texto(n, *tags) -> str:
    h = _hijo(n, *tags)
    return (h.text or "").strip() if h is not None else ""


def _vec3(n) -> list[float] | None:
    if n is None:
        return None
    try:
        v = [float(n.findtext(c)) for c in "xyz"]
    except (TypeError, ValueError):
        return None
    return v if all(np.isfinite(v)) else None


def _mat4(n) -> list[list[float]] | None:
    if n is None:
        return None
    try:
        m = [[float(n.findtext(f"_{i}{j}")) for j in range(4)] for i in range(4)]
    except (TypeError, ValueError):
        return None
    return m if np.all(np.isfinite(m)) else None


def _raiz(ruta: str):
    try:
        return ET.parse(ruta).getroot()
    except (ET.ParseError, OSError) as e:
        raise ValueError(f"{os.path.basename(ruta)} no se pudo leer como XML: {e}") from None


def _sufijo(nombre: str) -> str:
    """`2019-10-07_00001-025-lowerjaw.stl` → `lowerjaw.stl`: lo que queda después del nombre del proyecto
    (fecha_práctica-número-)."""
    return re.sub(r"^\d{4}-\d{2}-\d{2}_[^-]+-[^-]+-", "", nombre).lower()


def _sha1(ruta: str) -> str:
    h = hashlib.sha1()
    with open(ruta, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def _piezas_fdi(n) -> list[int]:
    out = []
    if n is not None:
        for c in n:
            try:
                out.append(int((c.text or "").strip()))
            except ValueError:
                pass
    return out


def leer(carpeta: str, medir_margenes: bool = True) -> dict | None:
    """Lo que declaran los archivos de proyecto de la carpeta, o `None` si no hay ninguno."""
    archivos = sorted(os.listdir(carpeta))
    def con(ext):
        return [os.path.join(carpeta, f) for f in archivos if f.lower().endswith(ext)]
    proyectos, cinfos, sinfos = con(".dentalproject"), con(".constructioninfo"), con(".scaninfo")
    if not (proyectos or cinfos or sinfos):
        return None
    avisos: list[str] = []
    mallas = [os.path.join(carpeta, f) for f in archivos if f.lower().endswith(MALLAS)]
    hashes: dict[str, str] = {}

    def resolver(nombre: str, sha1: str = "") -> tuple[str | None, str | None]:
        if not nombre:
            return None, None
        if os.path.isfile(os.path.join(carpeta, nombre)):
            return os.path.join(carpeta, nombre), "nombre"
        if sha1:
            for m in mallas:
                if m not in hashes:
                    hashes[m] = _sha1(m)
                if hashes[m].lower() == sha1.lower():
                    return m, "hash"
        cand = [m for m in mallas if _sufijo(os.path.basename(m)) == _sufijo(nombre)]
        if len(cand) == 1:
            return cand[0], "sufijo"
        return None, None

    piezas: dict[int, dict] = {}
    def pieza(fdi: int) -> dict:
        return piezas.setdefault(fdi, {"fdi": fdi, "tipo": None, "tipo_original": "", "implante": "",
                                       "une_mesial": False, "color": "", "eje": None, "margen": None,
                                       "escaneo": None, "margen_sobre_escaneo_mm": None})

    def tomar_diente(t) -> None:
        try:
            fdi = int(_texto(t, "Number"))
        except ValueError:
            return
        if not (11 <= fdi <= 48 and 1 <= fdi % 10 <= 8):
            return
        p = pieza(fdi)
        tipo = _texto(t, "ReconstructionType")
        if tipo and not p["tipo_original"]:
            p["tipo_original"], p["tipo"] = tipo, TIPOS.get(tipo)
        imp = _texto(t, "ImplantType")
        if imp and imp != "None" and not p["implante"]:
            p["implante"] = imp
        if _texto(t, "IsConnectToMesialNeighbor", "MesialConnector").lower() == "true":
            p["une_mesial"] = True
        color = _texto(t, "ToothColor")
        if color and color != "---" and not p["color"]:
            p["color"] = color
        eje = _vec3(t.find("Axis"))
        if eje and p["eje"] is None and np.linalg.norm(eje) > 0:
            p["eje"] = (np.asarray(eje) / np.linalg.norm(eje)).tolist()
        pm = t.find("PreparationMargin")
        if pm is not None and p["margen"] is None:
            pts = [v for v in (_vec3(x) for x in pm.findall("Vec3")) if v]
            if len(pts) >= 4:
                p["margen"], p["_escaneo_nombre"] = pts, _texto(t, "ToothScanFileName")

    escaneos: dict[str, dict] = {}
    construidos: list[dict] = []
    for ruta in proyectos:
        r = _raiz(ruta)
        for t in (r.find("Teeth") or []):
            tomar_diente(t)
    color_defecto = _texto(_raiz(proyectos[0]), "ToothColor") if proyectos else ""
    antagonista_tipo = _texto(_raiz(proyectos[0]), "AntagonistType") if proyectos else ""
    for ruta in sinfos + cinfos:
        r = _raiz(ruta)
        for t in (r.find("Teeth") or []):
            tomar_diente(t)
        for s in (r.find("ScanFiles") or []):
            nombre = _texto(s, "FileName", "Filename")
            if not nombre or nombre in escaneos:
                continue
            local, por = resolver(nombre, _texto(s, "FileHash"))
            piezas_s = _piezas_fdi(s.find("ToothNumbers"))
            arc = {q // 10 in (1, 2, 5, 6) for q in piezas_s}
            escaneos[nombre] = {"declarado": nombre, "archivo": os.path.basename(local) if local else None,
                                "encontrado_por": por, "tipo_parte": _texto(s, "PartType"),
                                "rol": ROLES_ESCANEO.get(_texto(s, "PartType")),
                                "arcada": None if len(arc) != 1 else ("superior" if arc.pop() else "inferior"),
                                "piezas": piezas_s, "matriz": _mat4(s.find("TransformationMatrix"))}
            if local is None:
                avisos.append(f"el proyecto nombra el escaneo «{nombre}» y en la carpeta no está (ni por nombre, ni "
                              f"por su hash, ni por el sufijo).")
        for c in (r.find("ConstructionFileList") or []):
            nombre = _texto(c, "Filename", "FileName")
            if not nombre:
                continue
            local = next((m for m in mallas if os.path.splitext(os.path.basename(m))[0] == nombre
                          or os.path.basename(m) == nombre), None)
            try:
                alto = float(_texto(c, "Height"))
            except ValueError:
                alto = None
            construidos.append({"declarado": nombre, "archivo": os.path.basename(local) if local else None,
                                "tipo_parte": _texto(c, "PartType"), "piezas": _piezas_fdi(c.find("ToothNumbers")),
                                "material": _texto(c, "MaterialName", "Material"), "alto_mm": alto,
                                "eje_insercion": _vec3(c.find("AxisInsertionForBridge")),
                                "direccion_cam": _vec3(c.find("EstimatedDirectionForCAM"))})

    # el margen, contra su escaneo
    cache: dict[str, object] = {}
    for p in piezas.values():
        nombre = p.pop("_escaneo_nombre", "")
        if p["margen"] is None:
            continue
        if nombre in escaneos:
            local = os.path.join(carpeta, escaneos[nombre]["archivo"]) if escaneos[nombre]["archivo"] else None
        else:
            local = resolver(nombre)[0]
        p["escaneo"] = os.path.basename(local) if local else None
        if local is None:
            avisos.append(f"{p['fdi']}: el margen está declarado sobre «{nombre}», que no está en la carpeta; no se "
                          f"ofrece.")
            p["margen"] = None
            continue
        if not medir_margenes:
            continue
        import trimesh
        if local not in cache:
            cache[local] = trimesh.load(local, process=False, force="mesh")
        d = trimesh.proximity.closest_point(cache[local], np.asarray(p["margen"]))[1]
        p["margen_sobre_escaneo_mm"] = round(float(np.percentile(d, 95)), 4)
        if p["margen_sobre_escaneo_mm"] > MARGEN_SOBRE_ESCANEO_MM:
            # el proyecto puede nombrar mal el escaneo (casos armados a mano: en una demo el margen está sobre
            # `upperjaw_prepped.ply` y el proyecto dice `upperjaw.ply`). Si UNA sola otra malla de la carpeta lo lleva
            # encima, se ofrece esa, diciéndolo; si ninguna o más de una, no se ofrece
            sobre = []
            for m in mallas:
                if m == local:
                    continue
                if m not in cache:
                    try:
                        cache[m] = trimesh.load(m, process=False, force="mesh")
                    except Exception:  # noqa: BLE001 — una malla ilegible no es candidata
                        cache[m] = None
                if cache[m] is None or not len(getattr(cache[m], "faces", [])):
                    continue
                d2 = float(np.percentile(trimesh.proximity.closest_point(cache[m], np.asarray(p["margen"]))[1], 95))
                if d2 <= MARGEN_SOBRE_ESCANEO_MM:
                    sobre.append((m, d2))
            if len(sobre) == 1:
                avisos.append(f"{p['fdi']}: el proyecto pone el margen sobre «{p['escaneo']}», pero está sobre "
                              f"«{os.path.basename(sobre[0][0])}» (p95 a {sobre[0][1]:.3f} mm; sobre el declarado, a "
                              f"{p['margen_sobre_escaneo_mm']:.2f}). Se ofrece sobre ese: confirmalo.")
                p["escaneo"], p["margen_sobre_escaneo_mm"] = os.path.basename(sobre[0][0]), round(sobre[0][1], 4)
            else:
                avisos.append(f"{p['fdi']}: el margen declarado no está sobre «{p['escaneo']}» (p95 a "
                              f"{p['margen_sobre_escaneo_mm']:.2f} mm de la superficie)"
                              + (" ni sobre otra malla de la carpeta" if not sobre else
                                 f" y cae sobre {len(sobre)} mallas de la carpeta a la vez") + ". No se ofrece.")
                p["margen"] = None
    for p in piezas.values():
        if p["tipo_original"] and p["tipo"] is None:
            avisos.append(f"{p['fdi']}: el tipo de trabajo «{p['tipo_original']}» no tiene equivalente acá; queda "
                          f"con su nombre original.")

    # EL IMPLANTE: la matriz va en convención de fila (la traslación en la fila 3), así que la plataforma es la fila 3 y
    # el eje la fila 2, apuntando hacia coronal. Medido en las 22 posiciones de las demos: la plataforma queda a 2,4–2,6 mm
    # de la superficie del escaneo (subgingival) y el diente de esa pieza 8 a 13 mm más allá por el eje, a menos de 2,5 mm
    # de él. La pieza sale del nombre (`…-16.implantPosition`). Sólo `OpticalModelScan` está en coordenadas del escaneo.
    implantes = []
    for ruta in con(".implantposition"):
        r = _raiz(ruta)
        M = _mat4(r.find("MatrixImplantGeometry")) or _mat4(r.find("Matrix"))
        sistema = _texto(r, "CoordinateSystem")
        m_fdi = re.search(r"-(\d{2})\.implantposition$", ruta.lower())
        imp = {"archivo": os.path.basename(ruta), "biblioteca": _texto(r, "Library"), "tipo": _texto(r, "Type"),
               "matriz": M, "sistema": sistema, "fdi": int(m_fdi.group(1)) if m_fdi else None,
               "plataforma": None, "eje": None}
        if M is not None and sistema == "OpticalModelScan":
            eje = np.asarray(M[2][:3], float)
            if np.linalg.norm(eje) > 1e-6:
                imp["plataforma"] = [float(x) for x in M[3][:3]]
                imp["eje"] = (eje / np.linalg.norm(eje)).tolist()
        elif M is not None:
            avisos.append(f"{imp['archivo']}: la posición del implante está en «{sistema or 'sin sistema'}», no en las "
                          f"coordenadas del escaneo: no se usa como eje.")
        implantes.append(imp)
    parciales = [_leer_parcial(ruta, carpeta, mallas, medir_margenes, avisos) for ruta in con(".partialinfo")]
    escenas = []
    for ruta in con(".dentalcad"):
        e = leer_escena(ruta)
        if not e["completa"]:
            avisos.append(f"la escena «{e['archivo']}»: {e['lectura']}.")
        escenas.append({"archivo": e["archivo"], "lectura": e["lectura"], "completa": e["completa"],
                        "piezas": [q["fdi"] for q in e["piezas"]],
                        "matrices_identidad": all(m["identidad"] for m in e["matrices"].values()),
                        "diferencias": diferencias_escena(e, list(piezas.values()))})

    return {"piezas": sorted(piezas.values(), key=lambda p: p["fdi"]),
            "escaneos": list(escaneos.values()), "construidos": construidos, "implantes": implantes,
            "color_por_defecto": color_defecto, "antagonista_tipo": antagonista_tipo,
            "escenas": escenas, "parciales": parciales, "fuentes": [os.path.basename(x) for x in proyectos + sinfos + cinfos], "avisos": avisos}


def _leer_parcial(ruta: str, carpeta: str, mallas: list, medir: bool, avisos: list) -> dict:
    """Un `.partialInfo`: los marcos (`PartialFile`) y las reconstrucciones que usa (`UsedReconstructionFile`), con el
    margen de cada pieza medido sobre su reconstrucción."""
    r = _raiz(ruta)
    nombre_p = os.path.basename(ruta)

    def local(nombre):
        return os.path.join(carpeta, nombre) if nombre and os.path.isfile(os.path.join(carpeta, nombre)) else None

    marcos = []
    for f in list(r.find("PartialFileList") if r.find("PartialFileList") is not None else []):
        nombre = _texto(f, "FileName")
        eje = _vec3(f.find("Axis"))
        try:
            fresa = float(_texto(f, "MillingDiameter"))
        except ValueError:
            fresa = None
        M = _mat4(f.find("TransformationMatrix"))
        marcos.append({"declarado": nombre, "archivo": nombre if local(nombre) else None, "material": _texto(f, "Material"),
                       "material_nombre": _texto(f, "MaterialName"), "fabricacion": _texto(f, "Optimization"),
                       "eje_insercion": (np.asarray(eje) / np.linalg.norm(eje)).tolist() if eje and np.linalg.norm(eje) > 0 else None,
                       "fresa_mm": fresa, "matriz": M, "matriz_identidad": bool(M is not None and np.allclose(M, np.eye(4)))})
        if not local(nombre):
            avisos.append(f"{nombre_p}: el marco «{nombre}» no está en la carpeta.")
    usa = []
    for u in list(r.find("UsedReconstructionFileList") if r.find("UsedReconstructionFileList") is not None else []):
        nombre = _texto(u, "FileName")
        ruta_r = local(nombre)
        malla_r = None
        piezas = []
        for mi in list(u.find("MillingInfos") if u.find("MillingInfos") is not None else []):
            mg = mi.find("Margin")
            pts = [v for v in (_vec3(x) for x in (mg.findall("Vec3") if mg is not None else [])) if v]
            ejes = [v for v in (_vec3(x) for x in (mi.find("Axis").findall("Vec3") if mi.find("Axis") is not None else [])) if v]
            q = {"pieza": _texto(mi, "Name"), "eje": ejes[0] if ejes else None, "margen": pts if len(pts) >= 4 else None,
                 "margen_sobre_reconstruccion_mm": None}
            if q["margen"] and medir and ruta_r:
                import trimesh
                if malla_r is None:
                    malla_r = trimesh.load(ruta_r, process=False, force="mesh")
                d = trimesh.proximity.closest_point(malla_r, np.asarray(pts))[1]
                q["margen_sobre_reconstruccion_mm"] = round(float(np.percentile(d, 95)), 4)
                if q["margen_sobre_reconstruccion_mm"] > MARGEN_SOBRE_ESCANEO_MM:
                    avisos.append(f"{nombre_p}, pieza {q['pieza']}: el margen no está sobre «{nombre}» (p95 a "
                                  f"{q['margen_sobre_reconstruccion_mm']:.2f} mm). No se ofrece.")
                    q["margen"] = None
            elif q["margen"] and not ruta_r:
                q["margen"] = None
            piezas.append(q)
        usa.append({"declarado": nombre, "archivo": nombre if ruta_r else None, "uso": _texto(u, "Usage"),
                    "piezas": _piezas_fdi(u.find("ToothNumbers")), "fabricacion": _texto(u, "Optimization"),
                    "por_pieza": piezas})
        if not ruta_r:
            avisos.append(f"{nombre_p}: la reconstrucción «{nombre}» no está en la carpeta; sus márgenes no se ofrecen.")
    return {"archivo": nombre_p, "marcos": marcos, "reconstrucciones": usa}


# ══ LA ESCENA BINARIA (`.dentalCAD`) ══
# Flujo [MS-NRBF] (el formato binario de serialización de .NET). Lector pasado del de Apex (`cad_interop.rs` §4) con
# tres cambios: (1) dice si la lectura llegó al final del flujo o se cortó, y dónde —Apex corta en silencio y se queda
# con lo que leyó—; (2) no guarda los datos del paciente ni de la práctica (la clase `Jaw` los trae: se descartan al
# leer); (3) devuelve el estado de cada pieza tal como quedó guardado, sin mezclarlo con el proyecto: la escena es un
# paso intermedio del diseño, el proyecto el pedido. En las 15 demos las matrices de las arcadas son la identidad y lo
# que cambia es el diseño (uniones, ejes): se informa la diferencia, no se elige por el técnico.

import struct as _struct

_NRBF_TAM = {1: 1, 2: 1, 10: 1, 7: 2, 14: 2, 8: 4, 11: 4, 15: 4, 6: 8, 9: 8, 12: 8, 13: 8, 16: 8}
_NRBF_FMT = {1: "<?", 2: "<B", 10: "<b", 7: "<h", 14: "<H", 8: "<i", 15: "<I", 11: "<f", 6: "<d", 9: "<q",
             12: "<q", 13: "<q", 16: "<Q"}
#: lo que no se guarda aunque esté en la escena
_CAMPOS_PRIVADOS = re.compile(r"Patient|Practice|Technician|Doctor|Customer|Notes", re.I)


class _Ref(int):
    pass


class _Obj:
    __slots__ = ("clase", "campos")

    def __init__(self, clase, campos):
        self.clase, self.campos = clase, campos


class _FinDelFlujo(Exception):
    pass


class _Nrbf:
    def __init__(self, datos: bytes, interesa):
        self.d, self.n, self.p = memoryview(datos), len(datos), 0
        self.clases: dict[int, tuple] = {}
        self.objetos: dict[int, object] = {}
        self.interesa = interesa

    def _u8(self):
        if self.p >= self.n:
            raise EOFError("el archivo se termina antes que el flujo")
        self.p += 1
        return self.d[self.p - 1]

    def _fijo(self, t):
        k = _NRBF_TAM[t]
        if self.p + k > self.n:
            raise EOFError("el archivo se termina antes que el flujo")
        self.p += k
        return _struct.unpack_from(_NRBF_FMT[t], self.d, self.p - k)[0]

    def _i32(self):
        return self._fijo(8)

    def _cadena(self):
        k = s = 0
        while True:
            b = self._u8()
            k |= (b & 0x7F) << s
            s += 7
            if not b & 0x80 or s >= 35:
                break
        if self.p + k > self.n:
            raise EOFError("el archivo se termina antes que el flujo")
        self.p += k
        return bytes(self.d[self.p - k:self.p]).decode("utf-8", "replace")

    def _prim(self, t):
        if t == 3:                                          # Char, UTF-8 de 1 a 4 bytes
            b = self._u8()
            self.p += 0 if b < 0x80 else 1 if (b & 0xE0) == 0xC0 else 2 if (b & 0xF0) == 0xE0 else 3
            return b
        if t in (5, 18):
            return self._cadena()
        if t not in _NRBF_TAM:
            raise ValueError(f"tipo primitivo {t} desconocido")
        return self._fijo(t)

    def _objeto(self, oid, meta, prof):
        nombre, miembros, bt, pt = meta
        guardar = self.interesa(nombre)
        campos = {}
        for i, m in enumerate(miembros):
            v = self._prim(pt[i]) if bt[i] == 0 else self.registro(prof + 1)
            if guardar and not _CAMPOS_PRIVADOS.search(m):
                campos[m] = v
        if not guardar:
            return None
        self.objetos[oid] = o = _Obj(nombre, campos)
        return o

    def _elementos(self, total, prof):
        items, i = [], 0
        while i < total:
            b = self.d[self.p] if self.p < self.n else self._u8()
            if b in (13, 14):                               # ObjectNullMultiple(256)
                self.p += 1
                i += self._u8() if b == 13 else self._i32()
                continue
            items.append(self.registro(prof + 1))
            i += 1
        return items

    def registro(self, prof=0):
        if prof > 256:
            raise ValueError("anidamiento de más de 256 niveles")
        t = self._u8()
        if t == 0:                                          # SerializedStreamHeader
            self.p += 16
            return None
        if t == 1:                                          # ClassWithId
            oid, mid = self._i32(), self._i32()
            if mid not in self.clases:
                raise ValueError(f"clase {mid} sin declarar")
            return self._objeto(oid, self.clases[mid], prof)
        if t in (4, 5):                                     # (System)ClassWithMembersAndTypes
            oid, nombre = self._i32(), self._cadena()
            mc = max(self._i32(), 0)
            miembros = [self._cadena() for _ in range(mc)]
            bt = [self._u8() for _ in range(mc)]
            pt = [0] * mc
            for i in range(mc):
                if bt[i] in (0, 7):
                    pt[i] = self._u8()
                elif bt[i] == 3:
                    self._cadena()
                elif bt[i] == 4:
                    self._cadena()
                    self._i32()
            if t == 5:
                self._i32()
            self.clases[oid] = meta = (nombre, miembros, bt, pt)
            return self._objeto(oid, meta, prof)
        if t == 6:                                          # BinaryObjectString
            oid = self._i32()
            self.objetos[oid] = s = self._cadena()
            return s
        if t == 7:                                          # BinaryArray
            oid, tipo, rango = self._i32(), self._u8(), max(self._i32(), 0)
            total = 1
            for _ in range(rango):
                total *= max(self._i32(), 0)
            if tipo in (3, 4, 5):
                self.p += 4 * rango
            et, ep = self._u8(), 0
            if et in (0, 7):
                ep = self._u8()
            elif et == 3:
                self._cadena()
            elif et == 4:
                self._cadena()
                self._i32()
            if et == 0:
                if ep in _NRBF_TAM:
                    if self.p + total * _NRBF_TAM[ep] > self.n:
                        raise EOFError("el archivo se termina antes que el flujo")
                    self.p += total * _NRBF_TAM[ep]
                else:
                    for _ in range(total):
                        self._prim(ep)
                return None
            self.objetos[oid] = items = self._elementos(total, prof)
            return items
        if t == 8:                                          # MemberPrimitiveTyped
            return self._prim(self._u8())
        if t == 9:                                          # MemberReference
            return _Ref(self._i32())
        if t == 10:                                         # ObjectNull
            return None
        if t == 11:                                         # MessageEnd
            raise _FinDelFlujo
        if t == 12:                                         # BinaryLibrary
            self._i32()
            self._cadena()
            return None
        if t in (13, 14):
            self._u8() if t == 13 else self._i32()
            return None
        if t == 15:                                         # ArraySinglePrimitive: las mallas; se saltean
            oid, n, pt = self._i32(), max(self._i32(), 0), self._u8()
            if pt not in _NRBF_TAM:
                return [self._prim(pt) for _ in range(n)]
            if self.p + n * _NRBF_TAM[pt] > self.n:
                raise EOFError("el archivo se termina antes que el flujo")
            self.p += n * _NRBF_TAM[pt]
            return None
        if t in (16, 17):                                   # ArraySingleObject / ArraySingleString
            oid, n = self._i32(), max(self._i32(), 0)
            self.objetos[oid] = items = self._elementos(n, prof)
            return items
        raise ValueError(f"registro de tipo {t} desconocido")

    def resolver(self, v):
        for _ in range(8):
            if not isinstance(v, _Ref):
                break
            v = self.objetos.get(int(v), v)
        return v


def _clase_escena(nombre: str) -> bool:
    return (nombre.endswith((".Jaw", ".Tooth", ".Vec3", ".Matrix4", ".ReconstructionType"))
            or nombre.startswith("System.Nullable`1"))


def leer_escena(ruta: str) -> dict:
    """El estado guardado en una escena `.dentalCAD`: hasta dónde se leyó, las matrices de las arcadas y cada pieza
    (tipo, unión a mesial, eje de inserción, color) tal como quedó. Sin datos del paciente ni de la práctica."""
    with open(ruta, "rb") as fh:
        datos = fh.read()
    if len(datos) < 17 or datos[:2] != b"\x00\x01":
        return {"archivo": os.path.basename(ruta), "lectura": "no es un flujo binario de escena", "completa": False,
                "matrices": {}, "piezas": []}
    L = _Nrbf(datos, _clase_escena)
    try:
        while True:
            L.registro()
    except _FinDelFlujo:
        lectura, completa = "completa", L.p == L.n
        if not completa:
            lectura = f"el flujo termina en el byte {L.p} de {L.n}; lo de después no se lee"
    except (EOFError, ValueError) as e:
        lectura, completa = f"cortada en el byte {L.p} de {L.n}: {e}", False

    def num(v):
        v = L.resolver(v)
        if isinstance(v, _Obj):
            v = L.resolver(v.campos.get("value__"))
        return v

    def vec(v):
        v = L.resolver(v)
        if isinstance(v, _Obj) and v.clase.startswith("System.Nullable"):
            v = L.resolver(v.campos.get("value")) if L.resolver(v.campos.get("hasValue")) else None
        if not isinstance(v, _Obj):
            return None
        x = [L.resolver(v.campos.get(k)) for k in "xyz"]
        if not all(isinstance(c, float) and np.isfinite(c) for c in x) or np.linalg.norm(x) < 1e-6:
            return None
        return (np.asarray(x) / np.linalg.norm(x)).tolist()

    def mat(v):
        v = L.resolver(v)
        if not isinstance(v, _Obj):
            return None
        m = [L.resolver(v.campos.get(f"_{i}{j}")) for i in range(4) for j in range(4)]
        if not all(isinstance(c, float) and np.isfinite(c) for c in m):
            return None
        M = np.asarray(m, float).reshape(4, 4)
        # .NET guarda por filas con la traslación abajo (_30.._32); si viene a la derecha y abajo hay ceros, ya está
        # por columnas (el mismo criterio de Apex). Se devuelve siempre con la traslación a la derecha
        if np.abs(M[:3, 3]).sum() > 1e-4 and np.abs(M[3, :3]).sum() < 1e-5:
            return M.tolist()
        return M.T.tolist()

    matrices, piezas = {}, {}
    for o in L.objetos.values():
        if not isinstance(o, _Obj):
            continue
        c = o.campos
        if o.clase.endswith(".Jaw") and not matrices:
            for arc, k in (("superior", "_currentJawTransformationUpperJaw"),
                           ("inferior", "_currentJawTransformationLowerJaw")):
                m = mat(c.get(k))
                if m is not None:
                    matrices[arc] = {"matriz": m, "identidad": bool(np.allclose(m, np.eye(4), atol=1e-9))}
        elif o.clase.endswith(".Tooth"):
            fdi = num(c.get("m_ToothNumber"))
            if not isinstance(fdi, int) or not (11 <= fdi <= 48 and 1 <= fdi % 10 <= 8):
                continue
            tipo = L.resolver(c.get("DentalProjectReconstructionTypeString")) or ""
            color = L.resolver(c.get("ToothColor"))
            piezas[fdi] = {"fdi": fdi, "tipo_original": tipo, "tipo": TIPOS.get(tipo),
                           "une_mesial": bool(L.resolver(c.get("m_connectToMesial"))),
                           "eje_insercion": vec(c.get("m_AxisInsertion")),
                           "color": color if isinstance(color, str) and color not in ("", "---") else ""}
    return {"archivo": os.path.basename(ruta), "lectura": lectura, "completa": completa, "matrices": matrices,
            "piezas": [piezas[k] for k in sorted(piezas)]}


def diferencias_escena(escena: dict, piezas_proyecto: list[dict]) -> list[str]:
    """Lo que la escena guardada dice distinto del proyecto, pieza por pieza.

    El eje del PROYECTO exactamente en (0, 0, ±1) es el de fábrica, no uno puesto por el técnico: medido el 11/12 en las
    demos contra la oclusal de cada arcada (`caso.oclusal_de_la_arcada`), en 042 vale +Z en las dos arcadas —a 177,6° de
    la oclusal de la superior y a 2,6° de la de la inferior— mientras que el de la ESCENA, pieza por pieza, cae a 2–15° de
    la oclusal de su arcada en las dos (y en los telescopios de 004 a 2–5° del del proyecto, que ahí sí está puesto). El
    «~180°» que se leía como un eje guardado al revés era eso. Con el de fábrica no se compara: se dice que el del diseño
    es el de la escena."""
    pp = {p["fdi"]: p for p in piezas_proyecto}
    out = []
    for q in escena["piezas"]:
        p = pp.get(q["fdi"])
        if p is None:
            if q["tipo_original"] not in ("", "HealthyTooth", "None"):
                out.append(f"{q['fdi']}: en la escena es {q['tipo_original']} y el proyecto no la nombra.")
            continue
        if q["tipo_original"] and q["tipo_original"] != p["tipo_original"]:
            out.append(f"{q['fdi']}: en la escena es {q['tipo_original']}, en el proyecto {p['tipo_original']}.")
        if q["une_mesial"] != p["une_mesial"]:
            out.append(f"{q['fdi']}: en la escena {'se une' if q['une_mesial'] else 'no se une'} a mesial, en el "
                       f"proyecto {'sí' if p['une_mesial'] else 'no'}.")
        if q["eje_insercion"] and p["eje"] and abs(p["eje"][2]) > 1.0 - 1e-6:
            out.append(f"{q['fdi']}: el proyecto trae el eje de fábrica (0, 0, ±1); el del diseño es el de la escena.")
        elif q["eje_insercion"] and p["eje"]:
            a = float(np.degrees(np.arccos(np.clip(np.dot(q["eje_insercion"], p["eje"]), -1.0, 1.0))))
            if a > 1.0:
                out.append(f"{q['fdi']}: el eje de la escena está a {a:.1f}° del del proyecto.")
    for arc, m in escena["matrices"].items():
        if not m["identidad"]:
            out.append(f"la arcada {arc} está movida en la escena (matriz distinta de la identidad).")
    return out
