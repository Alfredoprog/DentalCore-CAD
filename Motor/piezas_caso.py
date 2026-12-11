"""QUÉ ES CADA ARCHIVO DE UN CASO. El nombre propone, la geometría veta.

EL PROBLEMA. A un CAD le llega una carpeta con seis o diez archivos y ninguno dice qué es de
una forma estándar: `UpperJawScan.stl`, `maxillary-situ.stl`, `arcada_sup.stl`,
`001_os1.stl`, `Mandible_waxup.stl`. Cada escáner y cada laboratorio nombra distinto, y
pedirle al odontólogo que declare uno por uno qué es cada archivo es exactamente el trabajo
que un programa tiene que ahorrarle.

DE DÓNDE SALE LA IDEA. De cómo los CAD de laboratorio normalizan los nombres de archivo,
que es a la vez el inventario de qué compone un caso dental. **No se copia la tabla: se copia
el criterio.** La de ellos es una lista plana de concatenaciones ―`upperjaw-preop`,
`maxillary-situ`, `maxilla_preop`― y una lista plana sólo reconoce lo que alguien ya enumeró.
Acá se separa en dos ejes, ARCADA y ROL, y se combinan; así `maxilar_encia_preop` se reconoce
sin que nadie lo haya previsto, y se agrega castellano y portugués, que es el mercado.

LA REGLA QUE GOBIERNA EL MÓDULO. **El nombre propone, la geometría veta, y lo que no queda
determinado no se adivina.** Es la misma de `catalogar_stl.py` con los implantes y por la
misma razón: un archivo guardado como la arcada equivocada es peor que uno sin identificar,
porque después alguien diseña sobre él creyendo que sabe qué es. Un campo vacío se ve; una
etiqueta equivocada, no.

Tres formas de no saber, y las tres se informan distinto:

    · NO RECONOCIDO   el nombre no dice nada. Va aparte, con sus medidas al lado, y si la
                      geometría sugiere algo lo dice como PROPUESTA a confirmar.
    · AMBIGUO         dos archivos reclaman el mismo lugar. **No se elige**: se informan los
                      dos. Elegir a ciegas entre la arcada superior y otra arcada superior es
                      cómo se diseña sobre el escaneo del paciente anterior.
    · CONTRADICHO     el nombre dice una cosa y la geometría dice otra. Gana la geometría
                      para NEGAR, nunca para renombrar.

LOS UMBRALES SON MEDIDOS, Y EL TAMAÑO DE LA MUESTRA VA ESCRITO. Ver `MEDIDAS` abajo: salen de
los 84 archivos de los 21 casos de figshare (CC BY 4.0), todos del mismo protocolo de
escaneo. Eso es poco y de una sola fuente, así que la banda intermedia entre clases no
reprueba: **duda**. Un escaneo de un cuadrante es legítimo y cae justo ahí.

LO QUE FALTA Y POR QUÉ. La coherencia del Pre-Op ―que el escaneo «antes de tallar» sea de
ESTE paciente y de ESTA arcada― necesita registro, porque son dos escaneos de citas
distintas y no comparten sistema de coordenadas. `registro_ios.py` está bloqueado (open3d no
corre en py3.14, ver `DENTALCORE_CAD.md` §5.4). Hasta que haya registro, un Pre-Op se
reconoce por el nombre y **se marca como no verificado**, en vez de darlo por bueno. Importa
más de lo que parece: el Pre-Op es la plantilla de la biocopia, y usar el del paciente
equivocado produce una corona con forma de otro diente, que se ve perfecta.
"""
from __future__ import annotations

import os
import re
import unicodedata
from dataclasses import dataclass, field

import numpy as np

# ══ LOS DOS EJES ═══════════════════════════════════════════════════════════════════════════
#
# Cada nombre se parte en fichas y se busca ARCADA por un lado y ROL por otro. Un nombre puede
# no traer arcada (una mordida no la tiene) o no traer rol (una arcada pelada).

ARCADAS: dict[str, tuple[str, ...]] = {
    "superior": ("maxilla", "maxillary", "maxilar", "maxila", "upper", "upperjaw", "superior",
                 "sup", "arcadasuperior", "upperarch", "arcosuperior"),
    "inferior": ("mandible", "mandibular", "mandibula", "lower", "lowerjaw", "inferior",
                 "inf", "arcadainferior", "lowerarch", "arcoinferior"),
}

#: OJO CON `prep`. En inglés dental, *prep* es el diente **tallado**, o sea DESPUÉS; *pre-op*
#: es antes. Se parecen tanto que la tentación de mapear una a la otra es real, y confundirlas
#: invierte el sentido: la biocopia tomaría como plantilla el muñón en vez del diente sano.
#: Por eso `prep` es su propio rol y no un alias de `preop`.
ROLES: dict[str, tuple[str, ...]] = {
    "preop":    ("preop", "situ", "previo", "antes", "preoperatorio"),
    "tallado":  ("prep", "prepared", "preparation", "tallado", "preparacion", "munon",
                 "die", "troquel"),
    "encia":    ("gingiva", "gingival", "encia", "gengiva", "tejido", "softtissue"),
    "encerado": ("waxup", "wax", "encerado", "enceramento", "diagnosticwaxup"),
    "mordida":  ("bite", "occlusion", "oclusion", "mordida", "buccalbite", "mordidavestibular",
                 "registro", "interocclusal"),
    "scanbody": ("scanbody", "scanmarker", "marker", "cuerpodeescaneo"),
    "cara":     ("facescan", "facedata", "facial", "rostro", "cara"),
    "antagonista": ("antagonist", "antagonista", "opposing", "opuesta"),
    #: La pieza DISEÑADA, que es lo que este CAD produce. No viene del escáner: sale de acá y
    #: vuelve a entrar cuando alguien reabre el caso, así que el ida y vuelta tiene que cerrar.
    "restauracion": ("corona", "crown", "carilla", "veneer", "restauracion", "restoration",
                     "coping", "coficia", "inlay", "onlay"),
    #: Un puente es UNA malla de varias piezas: el nombre trae todas, en orden (`puente_14_15_16`).
    "puente":   ("puente", "bridge", "ponte"),
    #: El modelo para imprimir, que también sale de acá. No es un escaneo: tiene base y alojamiento.
    "modelo":   ("modelo", "printmodel", "alojamiento", "modeloimpreso"),
}


def numero_fdi(fichas: list[str]) -> int | None:
    """El número de pieza, si el nombre lo trae y es un FDI que existe.

    Se acepta permanente (11–18, 21–28, 31–38, 41–48) y temporal (51–55, 61–65, 71–75,
    81–85). **Un número que no es un FDI válido no se devuelve como si lo fuera**: `corona_99`
    no tiene pieza 99, y devolver 99 haría que un diseño se archive bajo un diente inexistente.
    """
    hallados = set()
    for f in fichas:
        if not f.isdigit() or len(f) != 2:
            continue
        c, d = int(f[0]), int(f[1])
        if (1 <= c <= 4 and 1 <= d <= 8) or (5 <= c <= 8 and 1 <= d <= 5):
            hallados.add(int(f))
    return hallados.pop() if len(hallados) == 1 else None


def tramo_fdi(fichas: list[str]) -> tuple[int, ...] | None:
    """Las piezas de un puente, en el orden del nombre. Todas FDI válidos, sin repetir y de la misma arcada; si no,
    `None`: un puente archivado con una pieza de más o de la otra arcada se fabrica mal sin dar ningún error."""
    fd = [int(f) for f in fichas if f.isdigit() and len(f) == 2]
    ok = [f for f in fd if (1 <= f // 10 <= 4 and 1 <= f % 10 <= 8) or (5 <= f // 10 <= 8 and 1 <= f % 10 <= 5)]
    if len(ok) < 2 or ok != fd or len(set(ok)) != len(ok) or len({f // 10 in (1, 2, 5, 6) for f in ok}) != 1:
        return None
    return tuple(ok)

#: Extensiones que NO son geometría y se catalogan igual, porque forman parte del caso.
#: Los archivos de proyecto de otro CAD (los lee `caso_externo`) son del caso aunque no sean mallas.
NO_GEOMETRIA = {".dentalproject": "proyecto", ".xml": "proyecto", ".json": "proyecto",
                ".constructioninfo": "proyecto", ".scaninfo": "proyecto", ".partialinfo": "proyecto",
                ".matrix4": "proyecto", ".implantposition": "proyecto", ".dentalcad": "proyecto", ".partialcad": "proyecto",
                ".pdf": "adjunto", ".txt": "adjunto", ".jpg": "foto", ".jpeg": "foto", ".png": "foto",
                ".dcm": "tomografia", ".nrrd": "tomografia"}

MALLAS = {".stl", ".ply", ".obj", ".off", ".drc"}


# ══ LO MEDIDO ══════════════════════════════════════════════════════════════════════════════
@dataclass(frozen=True)
class Banda:
    """El rango observado de una clase, con cuántos se midieron y de dónde salieron.

    `n` y `fuente` no son adorno: una banda de 40 archivos de un solo protocolo de escaneo no
    autoriza a reprobar nada que caiga afuera, sólo a dudar. Con el número a la vista, eso se
    puede discutir; sin él, el umbral parece una ley.
    """
    area_mm2: tuple[float, float]
    mayor_mm: tuple[float, float]
    n: int
    fuente: str


#: Medido el 30/08/2026 sobre los 21 casos de figshare 26965903 (CC BY 4.0), 84 archivos.
#: **Una sola fuente y un solo protocolo de escaneo.** Ver `DENTALCORE_CAD.md` §3.6.
MEDIDAS = {
    "arcada": Banda(area_mm2=(3085.0, 5270.0), mayor_mm=(62.7, 81.4), n=40,
                    fuente="21 casos figshare 26965903, arcadas superior e inferior"),
    "mordida": Banda(area_mm2=(347.0, 1424.0), mayor_mm=(19.3, 48.5), n=40,
                     fuente="21 casos figshare 26965903, os1 y os2 — verificado que tocan "
                            "las DOS arcadas, o sea que son mordidas vestibulares"),
}


@dataclass
class Pieza:
    ruta: str
    #: `arcada`, `mordida`, `encia`, `encerado`, `scanbody`, `cara`, `preop`, `tallado`,
    #: `proyecto`, `foto`, … o `None` si el nombre no dijo nada.
    rol: str | None = None
    arcada: str | None = None          #: `superior`, `inferior` o `None`
    fdi: int | None = None             #: la pieza, si el nombre la trae
    tramo: tuple[int, ...] | None = None  #: las piezas de un puente, en orden
    #: `nombre` si salió del nombre y la geometría no lo contradijo; `propuesta` si el nombre
    #: no dijo nada y la geometría sugirió algo; `None` si no se sabe.
    origen: str | None = None
    medidas: dict = field(default_factory=dict)
    avisos: list[str] = field(default_factory=list)

    @property
    def etiqueta(self) -> str:
        if self.rol is None:
            return "sin identificar"
        return " ".join(str(x) for x in (self.rol, self.arcada, self.fdi,
                                         "-".join(map(str, self.tramo)) if self.tramo else None) if x)


def _normalizar(nombre: str) -> list[str]:
    """El nombre en fichas comparables: sin acentos, sin mayúsculas, sin separadores."""
    n = unicodedata.normalize("NFKD", nombre).encode("ascii", "ignore").decode()
    n = os.path.splitext(n)[0].lower()
    # Un prefijo puramente numérico es el número de caso, no información: `001_UpperJawScan`.
    n = re.sub(r"^\d+[\s_\-.]*", "", n)
    partes = [p for p in re.split(r"[\s_\-.()\[\]]+", n) if p]
    # Los nombres reales traen el ORDINAL pegado: `bite1`, `bite2`, `os1`, `scan2`. Se agrega
    # la ficha sin el dígito, sin quitar la entera. (`os1` sigue sin reconocerse, y está bien:
    # `os` no es alias de nada y lo resuelve la geometría.)
    partes += [re.sub(r"\d+$", "", p) for p in partes if re.search(r"\d$", p)]
    partes = [p for p in partes if p]
    # Y también las fichas pegadas: `upperjaw` tiene que dar `upper` y `jaw`, y `maxillaryscanbody`
    # tiene que dar los dos. Se agregan las subcadenas conocidas sin quitar la ficha entera.
    #
    # SÓLO LAS FICHAS LARGAS SE BUSCAN COMO SUBCADENA, y no es una optimización: las cortas
    # producen falsos positivos que importan. `cara` está adentro de **carilla**, que es la
    # otra mitad del alcance de este CAD, y `pre` está adentro de `prep`, que significa lo
    # CONTRARIO que `preop`. Con las cortas incluidas, `carilla_11.stl` se catalogaba como
    # escaneo facial y `maxilla_prep` salía ambiguo entre tallado y pre-operatorio.
    #
    # Las cortas siguen valiendo como ficha exacta: `arcada_sup.stl` se parte sola.
    fichas = list(partes)
    conocidas = [a for v in ARCADAS.values() for a in v] + [a for v in ROLES.values() for a in v]
    for p in partes:
        for c in conocidas:
            if len(c) >= 5 and c in p and c != p:
                fichas.append(c)
    return fichas


def _leer(fichas: list[str]) -> tuple[str | None, str | None, list[str]]:
    """Arcada y rol, y qué se descartó por chocar."""
    avisos = []

    def unico(tabla, que):
        halla = {k for k, alias in tabla.items() if any(f in alias for f in fichas)}
        if len(halla) > 1:
            avisos.append(
                f"el nombre dice {que} de más de un tipo a la vez ({', '.join(sorted(halla))}): "
                f"no se elige por cuenta propia")
            return None
        return halla.pop() if halla else None

    arcada = unico(ARCADAS, "arcada")
    rol = unico(ROLES, "rol")
    return arcada, rol, avisos


def _geometria(ruta: str) -> dict:
    import trimesh
    m = trimesh.load(ruta, process=False)
    e = np.sort(np.asarray(m.extents, float))[::-1]
    return {"area_mm2": float(m.area), "mayor_mm": float(e[0]), "menor_mm": float(e[2]),
            "vertices": int(len(m.vertices)), "caras": int(len(m.faces))}


def _veto(p: Pieza) -> None:
    """La geometría contra el nombre. Sólo NIEGA; nunca renombra.

    Tres bandas y no dos: dentro del rango medido de su clase, en el hueco entre clases, o
    dentro del rango de OTRA clase. Sólo la tercera contradice. El hueco es duda porque un
    escaneo de un cuadrante ―legítimo― cae justo ahí y ninguno de los 84 archivos medidos era
    uno.
    """
    if not p.medidas or p.rol is None:
        return
    # SÓLO SE VETA LO QUE SE MIDIÓ, y eso es más estricto de lo que parece.
    #
    # La primera versión mandaba `preop`, `tallado`, `encia` y `encerado` a la banda de la
    # ARCADA, razonando que «también son arcadas». No lo son: un `tallado_16` es UN DIENTE, y
    # contra la banda de la arcada su área de 486 mm² caía dentro del rango de la MORDIDA, así
    # que el módulo declaraba contradicción sobre un archivo que él mismo acababa de escribir.
    # Es el mismo error que el umbral copiado en `fresado.py`, cometido de nuevo cuatro horas
    # después: **una banda medida para una clase no vale para su vecina.**
    #
    # Y nada que traiga número de pieza se veta: un diente suelto no tiene banda medida.
    clase = p.rol if p.rol in MEDIDAS else None
    banda = MEDIDAS.get(clase)
    if banda is None or p.fdi is not None:
        return
    a = p.medidas["area_mm2"]
    if banda.area_mm2[0] <= a <= banda.area_mm2[1]:
        return
    # ¿Cae dentro del rango medido de OTRA clase? Eso sí es una contradicción.
    for otra, b in MEDIDAS.items():
        if otra != clase and b.area_mm2[0] <= a <= b.area_mm2[1]:
            p.avisos.append(
                f"CONTRADICE: el nombre dice «{p.etiqueta}» pero mide {a:.0f} mm², que está "
                f"dentro del rango medido de «{otra}» ({b.area_mm2[0]:.0f}–"
                f"{b.area_mm2[1]:.0f} mm², n={b.n}) y fuera del de «{clase}» "
                f"({banda.area_mm2[0]:.0f}–{banda.area_mm2[1]:.0f}). No se renombra solo: "
                f"hay que mirarlo.")
            p.origen = None
            return
    p.avisos.append(
        f"DUDA: mide {a:.0f} mm² y las «{clase}» medidas van de {banda.area_mm2[0]:.0f} a "
        f"{banda.area_mm2[1]:.0f} (n={banda.n}, {banda.fuente}). Cae en el hueco entre "
        f"clases, donde también caería un escaneo de cuadrante. Se acepta el nombre.")


def catalogar(carpeta: str, con_geometria: bool = True) -> dict:
    """Qué hay en la carpeta. Devuelve identificadas, sin identificar y ambigüedades.

    `con_geometria=False` salta la lectura de las mallas: sirve para probar el reconocimiento
    de nombres solo, y **deja el veto sin correr**, cosa que se informa.
    """
    piezas = []
    for f in sorted(os.listdir(carpeta)):
        ruta = os.path.join(carpeta, f)
        if not os.path.isfile(ruta):
            continue
        ext = os.path.splitext(f)[1].lower()
        p = Pieza(ruta=ruta)
        if ext in NO_GEOMETRIA:
            p.rol, p.origen = NO_GEOMETRIA[ext], "extension"
            # `arcada.ply.png` junto a `arcada.ply`: no es una foto del paciente, es el color de ese escaneo
            base = f[: -len(ext)]
            if p.rol == "foto" and os.path.splitext(base)[1].lower() in MALLAS and os.path.isfile(os.path.join(carpeta, base)):
                p.rol = "textura"
                p.avisos.append(f"la textura de «{base}»: el color se lee al abrir ese escaneo.")
            piezas.append(p)
            continue
        if ext not in MALLAS:
            piezas.append(p)
            continue

        fichas = _normalizar(f)
        arcada, rol, avisos = _leer(fichas)
        p.avisos += avisos
        p.arcada = arcada
        # EL NÚMERO DE PIEZA SÓLO SE LEE DONDE SIGNIFICA ALGO. Un `tallado_16` o un
        # `restauracion_21` son de UNA pieza; una arcada, una encía o un encerado son de
        # todas. Si se leyera en cualquier nombre, un `caso_16_upperjaw.stl` ―donde 16 es el
        # número de caso― quedaría atado al diente 16, y dos arcadas de casos distintos
        # dejarían de chocar entre sí: la ambigüedad se taparía sola.
        POR_PIEZA = ("restauracion", "tallado")
        p.fdi = numero_fdi(fichas) if (rol in POR_PIEZA) else None
        # Y CUANDO HAY PIEZA, LA ARCADA NO SE PIDE: SE DEDUCE. Los cuadrantes 1, 2, 5 y 6 son
        # maxilares y el 3, 4, 7 y 8 mandibulares POR DEFINICIÓN del sistema FDI. Exigir
        # además la palabra «superior» en el nombre hacía que `tallado_16.stl` ―que es lo que
        # este mismo módulo escribe― se rechazara por no decir de qué arcada era.
        p.tramo = tramo_fdi(fichas) if rol == "puente" else None
        primera = p.fdi if p.fdi is not None else (p.tramo[0] if p.tramo else None)
        if primera is not None and arcada is None:
            p.arcada = "superior" if primera // 10 in (1, 2, 5, 6) else "inferior"
        # Una arcada sin rol es la arcada pelada. Un rol sin arcada puede ser legítimo
        # (una mordida no tiene arcada) o puede faltar el dato.
        p.rol = rol or ("arcada" if arcada else None)
        p.origen = "nombre" if p.rol else None
        if p.rol == "restauracion" and p.fdi is None:
            p.avisos.append(
                "el nombre dice que es una restauración pero no dice de qué pieza. Archivar "
                "un diseño sin número de diente es cómo se cementa la corona equivocada.")
            p.origen = None
        if p.rol == "puente" and p.tramo is None:
            p.avisos.append(
                "el nombre dice que es un puente pero no trae sus piezas en orden (dos o más FDI de la misma "
                "arcada, sin repetir). Un puente sin piezas no se sabe dónde va.")
            p.origen = None
        if p.rol in ("arcada", "preop", "tallado", "encia", "encerado", "modelo") and not p.arcada:
            p.avisos.append(
                f"el nombre dice «{p.rol}» pero no dice de qué arcada. Eso no se deduce del "
                f"archivo suelto.")
            p.origen = None
        if con_geometria:
            p.medidas = _geometria(ruta)
            _veto(p)
        piezas.append(p)

    if con_geometria:
        _proponer_mordidas(piezas)

    # AMBIGÜEDAD: dos archivos para el mismo lugar. No se elige.
    ocupado: dict[tuple, list[Pieza]] = {}
    for p in piezas:
        if p.origen and p.rol not in ("mordida", "foto", "textura", "adjunto", "proyecto"):
            ocupado.setdefault((p.rol, p.arcada, p.fdi or ("-".join(map(str, p.tramo)) if p.tramo else None)), []).append(p)
    ambiguos = []
    for k, v in ocupado.items():
        if len(v) > 1:
            for p in v:
                p.origen = None
                p.avisos.append(
                    f"AMBIGUO: {len(v)} archivos reclaman "
                    f"«{' '.join(str(x) for x in k if x)}»"
                    f" — {', '.join(os.path.basename(q.ruta) for q in v)}. No se elige entre "
                    f"ellos: diseñar sobre la arcada equivocada no da ningún error visible.")
            ambiguos.append({"lugar": " ".join(str(x) for x in k if x),
                             "archivos": [os.path.basename(q.ruta) for q in v]})

    return {
        "identificadas": [p for p in piezas if p.origen],
        "sin_identificar": [p for p in piezas if not p.origen],
        "ambiguedades": ambiguos,
        "veto_corrido": bool(con_geometria),
        "aviso": None if con_geometria else
        "sin geometría: el nombre no se contrastó contra nada. Un archivo llamado "
        "«upperjaw» que sea la arcada de abajo pasa igual.",
    }


#: Cuánto de un objeto tiene que estar pegado a CADA arcada para proponerlo como mordida.
#:
#: Medido el 30/08/2026 sobre los 21 casos de figshare: la fracción de vértices a menos de
#: 0,5 mm de la arcada MÁS LEJANA vale, para las mordidas, mucho más que para una arcada ―que
#: sólo toca a la otra donde ocluye―. El umbral va en el hueco entre las dos poblaciones; los
#: números concretos están en `pruebas/piezas_caso.py`, que los vuelve a medir.
#: Medido: arcadas **1,1–9,0 %**, mordidas **21,9–44,7 %** (20 casos, 80 archivos). El umbral
#: va en el hueco, que va de 9 a 22.
MORDIDA_MIN_FRACCION = 0.15


def _proponer_mordidas(piezas: list[Pieza]) -> None:
    """Cuando el nombre no dice nada, la geometría PROPONE — y lo dice como propuesta.

    Un registro de mordida vestibular toca las DOS arcadas: es un escaneo de las caras
    vestibulares con la boca cerrada. Una arcada toca a la otra sólo donde ocluye, que es
    mucho menos. Eso separa las dos poblaciones y no depende del nombre.

    Verificado el 30/08/2026 contra los 21 casos de figshare, donde las mordidas se llaman
    `os1` y `os2` y ningún diccionario de alias las iba a reconocer.
    """
    import trimesh
    from scipy.spatial import cKDTree

    arcos = {p.arcada: p for p in piezas
             if p.rol == "arcada" and p.origen and p.arcada in ("superior", "inferior")}
    if len(arcos) < 2:
        return
    arb = {}
    for k, p in arcos.items():
        v = np.asarray(trimesh.load(p.ruta, process=False).vertices, float)
        arb[k] = cKDTree(v if len(v) <= 20000 else v[::max(1, len(v) // 20000)])

    for p in piezas:
        if p.origen or not p.medidas:
            continue
        v = np.asarray(trimesh.load(p.ruta, process=False).vertices, float)
        if len(v) > 20000:
            v = v[::max(1, len(v) // 20000)]
        f = {k: float((t.query(v)[0] < 0.5).mean()) for k, t in arb.items()}
        peor = min(f.values())
        p.medidas["fraccion_pegada_a_cada_arcada"] = {k: round(x, 3) for k, x in f.items()}
        if peor >= MORDIDA_MIN_FRACCION:
            p.rol, p.origen = "mordida", "propuesta"
            p.avisos.append(
                f"PROPUESTA, no certeza: el nombre no dice nada, pero {peor*100:.0f} % de sus "
                f"puntos están a menos de 0,5 mm de la arcada más lejana. Eso es un registro "
                f"de mordida vestibular: toca las dos. Hay que confirmarlo.")


def informe(res: dict) -> str:
    """El catálogo en texto, con lo que NO se pudo identificar arriba y no al final."""
    L = []
    if res["ambiguedades"]:
        L.append("AMBIGUO — no se eligió:")
        for a in res["ambiguedades"]:
            L.append(f"  · {a['lugar']}: {', '.join(a['archivos'])}")
    if res["sin_identificar"]:
        L.append("SIN IDENTIFICAR:")
        for p in res["sin_identificar"]:
            m = p.medidas
            L.append(f"  · {os.path.basename(p.ruta)}"
                     + (f"   {m['area_mm2']:.0f} mm², {m['mayor_mm']:.0f} mm" if m else ""))
            L += [f"      {a}" for a in p.avisos]
    L.append("IDENTIFICADAS:")
    for p in res["identificadas"]:
        L.append(f"  · {p.etiqueta:22s} {os.path.basename(p.ruta):32s} ({p.origen})")
        L += [f"      {a}" for a in p.avisos]
    if res["aviso"]:
        L.append(f"AVISO: {res['aviso']}")
    return "\n".join(L)


if __name__ == "__main__":
    import sys
    print(informe(catalogar(sys.argv[1])))
