"""Pruebas de Motor/piezas_caso.py — python3 pruebas/piezas_caso.py

Este módulo decide QUÉ ES cada archivo de un caso, y su forma de fallar es silenciosa: una
arcada guardada como la de enfrente, o el escaneo del paciente anterior tomado como Pre-Op,
no producen ningún error. Producen una corona bien hecha para otra boca.

Así que lo que se prueba no es sólo que acierte, sino **que se niegue**: ante un nombre que no
dice nada, ante dos archivos que reclaman el mismo lugar, y ante un nombre que la geometría
desmiente. Y las separaciones se vuelven a medir acá sobre los archivos reales, no se dan por
buenas porque estén escritas en el módulo.
"""
import os
import shutil
import sys
import tempfile

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from piezas_caso import (MORDIDA_MIN_FRACCION, catalogar,  # noqa: E402
                         _leer, _normalizar)

fallos = 0
CASOS = os.path.expanduser("~/Desktop/datasets/figshare_cbct_ios/casos")


def ok(c, m, extra=""):
    global fallos
    print(("OK    " if c else "FALLA ") + m + (f"  → {extra}" if extra else ""))
    if not c:
        fallos += 1


# ══ 1. LA GRAMÁTICA DE NOMBRES ═════════════════════════════════════════════════════════════
#
# Dos ejes, no una lista plana: lo que se prueba es que reconozca COMBINACIONES que nadie
# enumeró, y que no se coma las trampas.
CASOS_NOMBRE = [
    # nombre                          arcada        rol
    ("001_UpperJawScan.stl",          "superior",   "arcada"),
    ("001_LowerJawScan.stl",          "inferior",   "arcada"),
    ("Maxilla.stl",                   "superior",   "arcada"),
    ("mandibular.ply",                "inferior",   "arcada"),
    ("arcada_sup.stl",                "superior",   "arcada"),
    ("maxillary-situ.stl",            "superior",   "preop"),
    ("upperjaw-preop.stl",            "superior",   "preop"),
    ("Mandible_waxup.stl",            "inferior",   "encerado"),
    ("maxillary-gingiva.stl",         "superior",   "encia"),
    ("maxillaryscanbody.stl",         "superior",   "scanbody"),
    ("occlusionfirst.stl",            None,         "mordida"),
    ("bite2.stl",                     None,         "mordida"),
    ("facescan.obj",                  None,         "cara"),
    # La combinación que una lista plana no tiene: arcada + encía + pre-operatorio.
    ("maxilar_encia_preop.stl",       "superior",   None),   # choca encia/preop: se niega
    ("mandibula_encerado.stl",        "inferior",   "encerado"),
]
for nombre, arc_esp, rol_esp in CASOS_NOMBRE:
    a, r, _ = _leer(_normalizar(nombre))
    r = r or ("arcada" if a and rol_esp == "arcada" else r)
    ok(a == arc_esp and r == rol_esp, f"«{nombre}»",
       f"arcada={a}, rol={r}" + ("" if (a, r) == (arc_esp, rol_esp)
                                 else f"  ESPERADO arcada={arc_esp}, rol={rol_esp}"))

# LAS DOS TRAMPAS, que no son hipotéticas: las dos estaban en la primera versión.
#
# `cara` está adentro de **carilla**, que es media razón de existir de este CAD. Y `pre` está
# adentro de `prep`, que significa lo CONTRARIO que `preop`: prep es el diente YA TALLADO.
a, r, _ = _leer(_normalizar("carilla_11.stl"))
ok(r != "cara", "«carilla_11.stl» NO es un escaneo facial",
   f"rol={r} — `cara` es subcadena de `carilla` y la primera versión se lo comía")

a, r, avisos = _leer(_normalizar("maxilla_prep.stl"))
ok(r == "tallado" and not avisos, "«maxilla_prep.stl» es el diente TALLADO, no el pre-op",
   f"arcada={a}, rol={r} — prep es después, pre-op es antes; confundirlos daría vuelta la "
   f"biocopia")

# Y se niega en vez de elegir cuando el nombre dice dos cosas del mismo eje.
a, r, avisos = _leer(_normalizar("upper_lower_todo.stl"))
ok(a is None and avisos, "un nombre que dice las dos arcadas no elige una",
   avisos[0][:78] if avisos else "")


# ══ 2. SOBRE ARCHIVOS REALES ═══════════════════════════════════════════════════════════════
if not os.path.isdir(CASOS):
    print(f"\nSIN DATOS: no está {CASOS} — las pruebas de geometría no corren")
    print(f"\n{'TODO EN VERDE' if not fallos else str(fallos) + ' FALLAS'}")
    sys.exit(1 if fallos else 0)

CASO = os.path.join(CASOS, "001", "001_ios")
res = catalogar(CASO)
por_rol = {}
for p in res["identificadas"]:
    por_rol.setdefault(p.rol, []).append(p)

ok(len(por_rol.get("arcada", [])) == 2
   and {p.arcada for p in por_rol.get("arcada", [])} == {"superior", "inferior"},
   "un caso real: las dos arcadas salen del nombre",
   ", ".join(f"{p.arcada}" for p in por_rol.get("arcada", [])))

# `os1`/`os2` no los reconoce NINGÚN diccionario de alias. Los propone la geometría.
mord = por_rol.get("mordida", [])
ok(len(mord) == 2 and all(p.origen == "propuesta" for p in mord),
   "y las dos mordidas las propone la GEOMETRÍA, porque se llaman «os1» y «os2»",
   ", ".join(f"{os.path.basename(p.ruta)} ({p.origen})" for p in mord))

ok(all("PROPUESTA, no certeza" in " ".join(p.avisos) for p in mord),
   "y quedan marcadas como propuesta a confirmar, no como dato",
   "el nombre no las respalda: lo único que hay es la geometría")


# ══ 3. LA SEPARACIÓN, MEDIDA DE NUEVO ACÁ ══════════════════════════════════════════════════
#
# `MORDIDA_MIN_FRACCION` está escrito en el módulo. Si esta prueba lo diera por bueno, sería
# el número comprobándose a sí mismo. Se vuelve a medir sobre los archivos.
import trimesh  # noqa: E402
from scipy.spatial import cKDTree  # noqa: E402


def fraccion(v, arboles):
    return min(float((t.query(v)[0] < 0.5).mean()) for t in arboles)


arcadas_f, mordidas_f = [], []
for c in sorted(os.listdir(CASOS))[:6]:
    d = os.path.join(CASOS, c, f"{c}_ios")
    if not os.path.isdir(d):
        continue
    V = {}
    for n in ("UpperJawScan", "LowerJawScan", "os1", "os2"):
        f = os.path.join(d, f"{c}_{n}.stl")
        v = np.asarray(trimesh.load(f, process=False).vertices, float)
        V[n] = v[:: max(1, len(v) // 12000)]
    arb = [cKDTree(V["UpperJawScan"]), cKDTree(V["LowerJawScan"])]
    arcadas_f += [fraccion(V["UpperJawScan"], arb), fraccion(V["LowerJawScan"], arb)]
    mordidas_f += [fraccion(V["os1"], arb), fraccion(V["os2"], arb)]

a_max, m_min = max(arcadas_f), min(mordidas_f)
ok(a_max < MORDIDA_MIN_FRACCION < m_min,
   "el umbral de la mordida cae DENTRO del hueco entre las dos poblaciones",
   f"arcadas hasta {a_max*100:.1f} % · umbral {MORDIDA_MIN_FRACCION*100:.0f} % · mordidas "
   f"desde {m_min*100:.1f} %   (n={len(arcadas_f)} y {len(mordidas_f)})")


# ══ 4. EL VETO: cuando el nombre miente ════════════════════════════════════════════════════
#
# Se arma una carpeta donde una MORDIDA REAL se llama `UpperJawScan.stl`. Es el error que de
# verdad pasa ―un archivo mal renombrado al exportarlo― y el que no deja rastro.
tmp = tempfile.mkdtemp()
try:
    shutil.copy(os.path.join(CASO, "001_LowerJawScan.stl"), f"{tmp}/LowerJawScan.stl")
    shutil.copy(os.path.join(CASO, "001_os1.stl"), f"{tmp}/UpperJawScan.stl")   # ← la mentira
    r = catalogar(tmp)
    mal = [p for p in r["sin_identificar"] if p.ruta.endswith("UpperJawScan.stl")]
    ok(len(mal) == 1 and any("CONTRADICE" in a for a in mal[0].avisos),
       "una mordida renombrada «UpperJawScan» NO pasa como arcada",
       (mal[0].avisos[0][:110] + "…") if mal else "pasó como arcada")

    # Y la contraprueba, sin la cual lo de arriba podría ser un módulo que rechaza todo:
    # el archivo bien nombrado de la misma carpeta sí pasa.
    bien = [p for p in r["identificadas"] if p.ruta.endswith("LowerJawScan.stl")]
    ok(len(bien) == 1 and bien[0].arcada == "inferior",
       "y la arcada bien nombrada de la misma carpeta sí pasa")

    # ══ 5. AMBIGÜEDAD: dos archivos para el mismo lugar ════════════════════════════════════
    shutil.copy(os.path.join(CASO, "001_LowerJawScan.stl"), f"{tmp}/mandibula.stl")
    r = catalogar(tmp)
    ok(r["ambiguedades"] and r["ambiguedades"][0]["lugar"] == "arcada inferior"
       and not any(p.rol == "arcada" and p.arcada == "inferior" for p in r["identificadas"]),
       "dos archivos que reclaman la arcada inferior: NO se elige uno",
       f"{r['ambiguedades']}")
finally:
    shutil.rmtree(tmp, ignore_errors=True)


# ══ 6. SIN GEOMETRÍA, LO DICE ══════════════════════════════════════════════════════════════
r = catalogar(CASO, con_geometria=False)
ok(not r["veto_corrido"] and r["aviso"],
   "sin leer las mallas avisa que el nombre no se contrastó contra nada",
   r["aviso"][:80])
ok(not any(p.rol == "mordida" for p in r["identificadas"]),
   "y sin geometría las mordidas de nombre desconocido quedan SIN IDENTIFICAR",
   f"{len(r['sin_identificar'])} sin identificar")

# ══ 7. LA TEXTURA DE UN ESCANEO NO ES UNA FOTO ═════════════════════════════════════════════
import tempfile  # noqa: E402
_t = tempfile.mkdtemp()
for n in ("arcada.ply", "arcada.ply.png", "sonrisa.png"):
    open(os.path.join(_t, n), "wb").close()
r = catalogar(_t, con_geometria=False)
_por = {os.path.basename(p.ruta): p for p in r["identificadas"] + r["sin_identificar"]}
ok(_por["arcada.ply.png"].rol == "textura" and _por["sonrisa.png"].rol == "foto",
   "la imagen con el nombre de un escaneo es su textura; otra imagen sigue siendo foto",
   f"{_por['arcada.ply.png'].rol} · {_por['sonrisa.png'].rol}")
os.remove(os.path.join(_t, "arcada.ply"))
r = catalogar(_t, con_geometria=False)
ok([p.rol for p in r["identificadas"] if p.ruta.endswith("arcada.ply.png")] == ["foto"],
   "contraprueba: sin el escaneo al lado, es una foto")
shutil.rmtree(_t, ignore_errors=True)

print()
print(f"{'TODO EN VERDE' if not fallos else str(fallos) + ' FALLAS'}")
sys.exit(1 if fallos else 0)
