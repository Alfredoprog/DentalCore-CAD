"""Pruebas de Motor/caso_externo.py — python3 pruebas/caso_externo.py

Una carpeta ARMADA con valores conocidos: una esfera de radio 10 como «arcada», un margen que es el círculo del
ecuador (sobre la superficie: 0 mm) y uno a 1 mm afuera (contraprueba). El escaneo se busca por nombre, por hash y
por sufijo, cada camino con su contraprueba. Después, si están, las demos del paquete de estudio: cada margen que se
ofrece está sobre su escaneo.
"""
import glob
import hashlib
import json
import os
import shutil
import sys
import tempfile

import numpy as np
import trimesh

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from caso_externo import MARGEN_SOBRE_ESCANEO_MM, leer  # noqa: E402

fallos = 0


def ok(c, m, extra=""):
    global fallos
    print(("OK    " if c else "FALLA ") + m + (f"  → {extra}" if extra else ""))
    if not c:
        fallos += 1


def vec3s(pts):
    return "".join(f"<Vec3><x>{x}</x><y>{y}</y><z>{z}</z></Vec3>" for x, y, z in pts)


def identidad():
    return "".join(f"<_{i}{j}>{1 if i == j else 0}</_{i}{j}>" for i in range(4) for j in range(4))


def circulo(r, n=64):
    t = np.linspace(0, 2 * np.pi, n, endpoint=False)
    return np.c_[r * np.cos(t), r * np.sin(t), np.zeros(n)]


def scaninfo(dientes, escaneos):
    """dientes: (número, tipo, archivo, puntos del PreparationMargin o None, puntos de un Margin o None)."""
    d = "".join(f"<ScanTooth><Number>{n}</Number><ReconstructionType>{t}</ReconstructionType>"
                f"<Axis><x>0</x><y>0</y><z>2</z></Axis><ToothScanFileName>{a}</ToothScanFileName>"
                + (f"<PreparationMargin>{vec3s(pm)}</PreparationMargin>" if pm is not None else "")
                + (f"<Margin>{vec3s(mg)}</Margin>" if mg is not None else "") + "</ScanTooth>"
                for n, t, a, pm, mg in dientes)
    e = "".join(f"<ScanFile><FileName>{f}</FileName><FileHash>{h}</FileHash><TransformationMatrix>{identidad()}"
                f"</TransformationMatrix><PartType>{pt}</PartType><ToothNumbers><int>16</int></ToothNumbers></ScanFile>"
                for f, h, pt in escaneos)
    return f'<?xml version="1.0"?><ScanInfo><Teeth>{d}</Teeth><ScanFiles>{e}</ScanFiles></ScanInfo>'


def carpeta(archivos: dict, mallas: dict):
    c = tempfile.mkdtemp(prefix="caso_externo_")
    for nombre, texto in archivos.items():
        open(os.path.join(c, nombre), "w").write(texto)
    for nombre, m in mallas.items():
        m.export(os.path.join(c, nombre))
    return c


esfera = trimesh.creation.icosphere(subdivisions=5, radius=10.0)
ARC = "2020-01-01_00001-001-upperjaw.stl"

# ══ 1. SIN ARCHIVOS DE PROYECTO NO HAY NADA QUE LEER ══
c = carpeta({}, {ARC: esfera})
ok(leer(c) is None, "una carpeta sin archivos de proyecto devuelve None (no un caso vacío)")
shutil.rmtree(c)

# ══ 2. EL ESCANEO: POR NOMBRE, POR HASH Y POR SUFIJO ══
c = carpeta({}, {ARC: esfera})
h = hashlib.sha1(open(os.path.join(c, ARC), "rb").read()).hexdigest()
casos = [("nombre exacto", ARC, "0" * 40, "nombre"),
         ("renombrado, con su hash", "2019-05-05_00009-007-maxilla.stl", h, "hash"),
         ("renombrado, hash equivocado, mismo sufijo", "2019-05-05_00009-007-upperjaw.stl", "0" * 40, "sufijo")]
for etiqueta, declarado, hh, por in casos:
    open(os.path.join(c, "x.scanInfo"), "w").write(scaninfo([], [(declarado, hh, "UnsegmentedJaw")]))
    e = leer(c, medir_margenes=False)["escaneos"][0]
    ok(e["archivo"] == ARC and e["encontrado_por"] == por, f"escaneo {etiqueta}: lo encuentra por «{por}»",
       f"{e['archivo']} por {e['encontrado_por']}")
open(os.path.join(c, "x.scanInfo"), "w").write(scaninfo([], [("2019-05-05_00009-007-lowerjaw.stl", "0" * 40, "Antagonist")]))
r = leer(c, medir_margenes=False)
ok(r["escaneos"][0]["archivo"] is None and any("no está" in a for a in r["avisos"]),
   "contraprueba: otro nombre, otro hash y otro sufijo → no lo encuentra y lo dice (no carga «cualquier» malla)",
   r["avisos"][0][:90] if r["avisos"] else "")
ok(r["escaneos"][0]["rol"] == "antagonista" and leer(c, False)["escaneos"][0]["arcada"] == "superior",
   "el tipo de escaneo se traduce al rol y la arcada sale de sus piezas (16 → superior)")
shutil.rmtree(c)

# ══ 3. EL MARGEN SE OFRECE SÓLO SI ESTÁ SOBRE SU ESCANEO ══
sobre, afuera = circulo(10.0), circulo(11.0)
c = carpeta({"x.scanInfo": scaninfo([(16, "AnatomicCrown", ARC, sobre, afuera)], [(ARC, h, "UnsegmentedJaw")])},
            {ARC: esfera})
p = leer(c)["piezas"][0]
ok(p["margen"] is not None and len(p["margen"]) == 64 and p["margen_sobre_escaneo_mm"] < 0.01,
   "margen sobre la esfera (el ecuador): se ofrece, medido sobre la superficie",
   f"p95 {p['margen_sobre_escaneo_mm']} mm (la malla es un icosaedro subdividido: no es exactamente 0)")
ok(p["tipo"] == "corona" and p["tipo_original"] == "AnatomicCrown" and p["eje"] == [0.0, 0.0, 1.0],
   "tipo traducido (con el original al lado) y eje normalizado", f"{p['tipo']} · {p['eje']}")
ok(np.allclose(p["margen"], sobre), "toma PreparationMargin, no el Margin que viene al lado (a 1 mm)")
shutil.rmtree(c)
c = carpeta({"x.scanInfo": scaninfo([(16, "AnatomicCrown", ARC, afuera, None)], [(ARC, h, "UnsegmentedJaw")])},
            {ARC: esfera})
r = leer(c)
ok(r["piezas"][0]["margen"] is None and any("no está sobre" in a and "No se ofrece" in a for a in r["avisos"]),
   f"contraprueba: margen a 1 mm de la superficie (umbral {MARGEN_SOBRE_ESCANEO_MM}) → no se ofrece, y se dice",
   r["avisos"][0][:110] if r["avisos"] else "")
shutil.rmtree(c)

# ══ 4. EL PROYECTO NOMBRA MAL EL ESCANEO: SE BUSCA SOBRE CUÁL ESTÁ ══
grande = trimesh.creation.icosphere(subdivisions=5, radius=11.0)
c = carpeta({"x.scanInfo": scaninfo([(16, "AnatomicCrown", ARC, afuera, None)], [(ARC, h, "UnsegmentedJaw")])},
            {ARC: esfera, "upperjaw_prepped.stl": grande})
r = leer(c)
p = r["piezas"][0]
ok(p["margen"] is not None and p["escaneo"] == "upperjaw_prepped.stl" and any("confirmalo" in a for a in r["avisos"]),
   "margen declarado sobre la esfera de 10 que está sobre la de 11: se ofrece sobre la de 11, avisando",
   f"{p['escaneo']} · p95 {p['margen_sobre_escaneo_mm']}")
shutil.rmtree(c)
c = carpeta({"x.scanInfo": scaninfo([(16, "AnatomicCrown", ARC, afuera, None)], [(ARC, h, "UnsegmentedJaw")])},
            {ARC: esfera, "a_prepped.stl": grande, "b_prepped.stl": grande.copy()})
r = leer(c)
ok(r["piezas"][0]["margen"] is None and any("2 mallas" in a for a in r["avisos"]),
   "contraprueba: si cae sobre DOS mallas de la carpeta, no se elige", r["avisos"][0][:110] if r["avisos"] else "")
shutil.rmtree(c)

# ══ 5. LO QUE NO SE TRADUCE SE DICE; LO DEL PACIENTE NO SE LEE ══
proyecto = ('<?xml version="1.0"?><Treatment><Patient><PatientName>Apellido</PatientName><PatientFirstName>Nombre'
            '</PatientFirstName></Patient><ToothColor>A2</ToothColor><AntagonistType>DigitalImpressionScan'
            '</AntagonistType><Teeth><Tooth><Number>16</Number><ReconstructionType>Algo nuevo</ReconstructionType>'
            '<MesialConnector>true</MesialConnector></Tooth><Tooth><Number>99</Number><ReconstructionType>'
            'AnatomicCrown</ReconstructionType></Tooth></Teeth></Treatment>')
c = carpeta({"x.dentalProject": proyecto}, {ARC: esfera})
r = leer(c)
ok(r["piezas"][0]["tipo"] is None and r["piezas"][0]["tipo_original"] == "Algo nuevo" and
   any("no tiene equivalente" in a for a in r["avisos"]), "un tipo desconocido queda con su nombre y se avisa")
ok([p["fdi"] for p in r["piezas"]] == [16], "un número que no es FDI (99) no entra")
ok(r["piezas"][0]["une_mesial"] and r["color_por_defecto"] == "A2", "conector mesial y color del proyecto")
ok("Apellido" not in json.dumps(r) and "Nombre" not in json.dumps(r), "los datos del paciente no salen del lector")
shutil.rmtree(c)

# ══ 5b. LA ESCENA BINARIA, ARMADA A MANO ══
# un flujo [MS-NRBF] con valores conocidos: una pieza 21 (corona, unida a mesial, eje (0, 0, 2) → (0, 0, 1)), una
# arcada con la matriz guardada como en .NET (traslación en _30.._32 = 1, 2, 3) y el apellido del paciente. Tiene que
# salir la matriz con la traslación a la derecha, el eje normalizado y el apellido en ningún lado.
import struct  # noqa: E402

from caso_externo import diferencias_escena, leer_escena  # noqa: E402


def _cad(s):
    b = s.encode()
    return bytes([len(b)]) + b


def _clase(oid, nombre, miembros, lib=2):
    """ClassWithMembersAndTypes con miembros (nombre, tipo binario, tipo primitivo o None)."""
    out = bytes([5]) + struct.pack("<i", oid) + _cad(nombre) + struct.pack("<i", len(miembros))
    out += b"".join(_cad(m) for m, _, _ in miembros) + bytes(bt for _, bt, _ in miembros)
    for _, bt, pt in miembros:
        if bt == 0:
            out += bytes([pt])
        elif bt == 4:
            out += _cad("X") + struct.pack("<i", lib)
    return out + struct.pack("<i", lib)


_vec = _clase(3, "DentalBaseDotNet.Vec3", [("x", 0, 6), ("y", 0, 6), ("z", 0, 6)]) + struct.pack("<3d", 0, 0, 2)
_mm = [(f"_{i}{j}", 0, 6) for i in range(4) for j in range(4)]
_M = np.eye(4)
_M[3, :3] = (1, 2, 3)
_mat = _clase(5, "DentalBaseDotNet.Matrix4", _mm) + struct.pack("<16d", *_M.ravel())
_flujo = (bytes([0]) + struct.pack("<4i", 1, -1, 1, 0) + bytes([12]) + struct.pack("<i", 2) + _cad("DentalData")
          + _clase(4, "DentalData.Jaw", [("PatientName", 1, None), ("_currentJawTransformationUpperJaw", 4, None)])
          + bytes([6]) + struct.pack("<i", 6) + _cad("Apellidoprueba") + _mat
          + _clase(1, "DentalData.Tooth", [("m_ToothNumber", 0, 8), ("m_connectToMesial", 0, 1),
                                           ("DentalProjectReconstructionTypeString", 1, None),
                                           ("m_AxisInsertion", 4, None)])
          + struct.pack("<i", 21) + bytes([1]) + bytes([6]) + struct.pack("<i", 7) + _cad("AnatomicCrown") + _vec
          + bytes([11]))
_te = tempfile.mkdtemp()
_rs = os.path.join(_te, "escena.dentalCAD")
open(_rs, "wb").write(_flujo)
_e = leer_escena(_rs)
_p = _e["piezas"][0] if _e["piezas"] else {}
_Ms = np.asarray(_e["matrices"].get("superior", {}).get("matriz", np.zeros((4, 4))))
ok(_e["completa"] and _p.get("fdi") == 21 and _p.get("tipo") == "corona" and _p.get("une_mesial")
   and _p.get("eje_insercion") == [0.0, 0.0, 1.0],
   "escena armada: la pieza 21, corona, unida a mesial, eje normalizado", _e["lectura"])
ok(np.allclose(_Ms[:3, 3], [1, 2, 3]) and np.allclose(_Ms[3], [0, 0, 0, 1]) and not _e["matrices"]["superior"]["identidad"],
   "la matriz guardada como en .NET sale con la traslación a la derecha", str(_Ms[:3, 3]))
ok("Apellidoprueba" not in json.dumps(_e), "el apellido del paciente no sale de la escena")
_d = diferencias_escena(_e, [{"fdi": 21, "tipo_original": "Coping", "une_mesial": False, "eje": [0.0, 0.0, -1.0]}])
ok(len(_d) == 4 and any("de fábrica" in x for x in _d) and not any("°" in x for x in _d) and any("movida" in x for x in _d),
   "las diferencias con el proyecto se dicen: tipo, unión, eje de fábrica del proyecto (no se mide contra él) y la arcada "
   "movida", " · ".join(_d))
# contraprueba: un eje del proyecto puesto por el técnico (10° de la escena) sí se compara
_t = [float(np.sin(np.radians(10))), 0.0, float(np.cos(np.radians(10)))]
_d10 = diferencias_escena(_e, [{"fdi": 21, "tipo_original": "AnatomicCrown", "une_mesial": True, "eje": _t}])
ok(any("10.0°" in x for x in _d10) and not any("de fábrica" in x for x in _d10),
   "un eje del proyecto puesto a mano se compara con el de la escena (10,0°)", " · ".join(_d10))
open(_rs, "wb").write(_flujo[:-30])
_e2 = leer_escena(_rs)
ok(not _e2["completa"] and "cortada" in _e2["lectura"], "contraprueba: la escena cortada se informa como cortada",
   _e2["lectura"])
open(_rs, "wb").write(b"PK\x03\x04" + bytes(40))
ok(not leer_escena(_rs)["completa"], "contraprueba: un archivo que no es una escena no se da por leído")
shutil.rmtree(_te, ignore_errors=True)

# ══ 6. LAS DEMOS DEL PAQUETE DE ESTUDIO (si están) ══
# la carpeta de demos del paquete de estudio, donde esté descargada (o la que diga CASOS_PROYECTO_DEMO)
# un implante en otro sistema de coordenadas no se usa como eje, y se dice
_ti = tempfile.mkdtemp()
_m = "".join(f"<_{i}{j}>{1.0 if i == j else 0.0}</_{i}{j}>" for i in range(4) for j in range(4))
for _sis, _n in (("OpticalModelScan", "a-16"), ("Global", "b-26")):
    open(os.path.join(_ti, f"{_n}.implantPosition"), "w").write(
        f'<?xml version="1.0"?><ImplantPosition><CoordinateSystem>{_sis}</CoordinateSystem><Library>L</Library>'
        f'<Type>T</Type><MatrixImplantGeometry>{_m}</MatrixImplantGeometry></ImplantPosition>')
open(os.path.join(_ti, "a.dentalProject"), "w").write('<?xml version="1.0"?><Treatment><Teeth></Teeth></Treatment>')
_r = leer(_ti)
_por = {i["fdi"]: i for i in _r["implantes"]}
ok(_por[16]["eje"] == [0.0, 0.0, 1.0] and _por[16]["plataforma"] == [0.0, 0.0, 0.0] and _por[26]["eje"] is None
   and any("Global" in a for a in _r["avisos"]),
   "el implante en coordenadas del escaneo da plataforma y eje; en otro sistema, no (y se avisa)")
shutil.rmtree(_ti, ignore_errors=True)

# EL ESQUELÉTICO (`.partialInfo`): el marco y la reconstrucción que usa; el margen sobre la reconstrucción (la esfera) se
# ofrece y el de 1 mm afuera no (contraprueba); un marco que no está se dice
_tp = tempfile.mkdtemp()
esfera.export(os.path.join(_tp, "r-16-coping_cad.stl"))
open(os.path.join(_tp, "a.dentalProject"), "w").write('<?xml version="1.0"?><Treatment><Teeth></Teeth></Treatment>')
def _mg(pts):
    return "".join(f"<Vec3><x>{x}</x><y>{y}</y><z>{z}</z></Vec3>" for x, y, z in pts)
open(os.path.join(_tp, "a-upperjaw.partialInfo"), "w").write(
    '<?xml version="1.0"?><PartialInfo><PartialFileList><PartialFile><FileName>no-esta.stl</FileName>'
    f'<TransformationMatrix>{_m}</TransformationMatrix><Material>NP_L</Material><Optimization>Mill</Optimization>'
    '<Axis><x>0</x><y>0</y><z>2</z></Axis><MillingDiameter>0.1</MillingDiameter></PartialFile></PartialFileList>'
    '<UsedReconstructionFileList><UsedReconstructionFile><FileName>r-16-coping_cad.stl</FileName><Usage>MeshToMerge</Usage>'
    '<ToothNumbers><int>16</int><int>17</int></ToothNumbers><Optimization>Mill</Optimization><MillingInfos>'
    f'<MillingInfo><Name>16</Name><Margin>{_mg(circulo(10.0))}</Margin><Axis><Vec3><x>0</x><y>0</y><z>1</z></Vec3></Axis></MillingInfo>'
    f'<MillingInfo><Name>17</Name><Margin>{_mg(circulo(11.0))}</Margin><Axis><Vec3><x>0</x><y>0</y><z>1</z></Vec3></Axis></MillingInfo>'
    '</MillingInfos></UsedReconstructionFile></UsedReconstructionFileList></PartialInfo>')
_r = leer(_tp)
_pa = _r["parciales"][0]
_pp = {q["pieza"]: q for q in _pa["reconstrucciones"][0]["por_pieza"]}
ok(_pa["marcos"][0]["eje_insercion"] == [0.0, 0.0, 1.0] and _pa["marcos"][0]["matriz_identidad"] and _pa["marcos"][0]["archivo"] is None
   and _pp["16"]["margen"] is not None and _pp["16"]["margen_sobre_reconstruccion_mm"] < 0.01 and _pp["17"]["margen"] is None
   and _pa["reconstrucciones"][0]["piezas"] == [16, 17] and any("no-esta.stl" in a for a in _r["avisos"])
   and any("pieza 17" in a and "No se ofrece" in a for a in _r["avisos"]),
   "esquelético: marco (eje normalizado, material), su reconstrucción y el margen sobre ella; el de 1 mm afuera no se "
   "ofrece y el marco que falta se dice")
shutil.rmtree(_tp, ignore_errors=True)

DEMOS = os.environ.get("CASOS_PROYECTO_DEMO") or next(iter(sorted(glob.glob(os.path.expanduser("~/Downloads/*/CAD-Data")))), "")
if DEMOS and os.path.isdir(DEMOS):
    import logging
    logging.getLogger("trimesh").setLevel(logging.CRITICAL)  # los PLY con textura avisan por la imagen
    esc = esc_ok = marg = 0
    lejos = []
    for d in sorted(glob.glob(os.path.join(DEMOS, "2025-*"))):
        r = leer(d)
        if r is None:
            continue
        esc += len(r["escaneos"])
        esc_ok += sum(1 for e in r["escaneos"] if e["archivo"])
        for p in r["piezas"]:
            if p["margen"]:
                marg += 1
                if p["margen_sobre_escaneo_mm"] > MARGEN_SOBRE_ESCANEO_MM:
                    lejos.append((os.path.basename(d), p["fdi"]))
    ok(esc and esc_ok == esc, "demos: cada escaneo que nombran los proyectos se encuentra", f"{esc_ok}/{esc}")
    ok(marg >= 70 and not lejos, "demos: todo margen que se ofrece está sobre su escaneo",
       f"{marg} márgenes; lejos: {lejos}")
    # LOS ESQUELÉTICOS de las demos: 4, cada marco está en la carpeta y tiene su eje; en el 004 los 6 márgenes de las
    # piezas pilares están sobre su reconstrucción (p95 0,000 medido el 10/12)
    pars = [(os.path.basename(d), x) for d in sorted(glob.glob(os.path.join(DEMOS, "2025-*"))) if glob.glob(os.path.join(d, "*.partialInfo"))
            for x in (leer(d) or {}).get("parciales", [])]
    mgs = [q for _, x in pars for u in x["reconstrucciones"] for q in u["por_pieza"] if q["margen"]]
    ok(len(pars) >= 4 and all(m["archivo"] and m["eje_insercion"] for _, x in pars for m in x["marcos"])
       and len(mgs) >= 6 and all(q["margen_sobre_reconstruccion_mm"] <= 0.01 for q in mgs),
       "demos: los esqueléticos se leen, cada marco está y tiene eje, y sus márgenes caen sobre la reconstrucción",
       f"{len(pars)} esqueléticos, {len(mgs)} márgenes")
    # LAS ESCENAS: se leen hasta el final del flujo, con las mismas piezas que el proyecto; las matrices de las arcadas
    # son la identidad en todas (la escena no mueve el escaneo) y lo que difiere es el diseño (099: el técnico separó
    # las 12 piezas que el proyecto pedía unidas)
    escenas = sorted(glob.glob(os.path.join(DEMOS, "*", "*.dentalCAD")))
    completas, mismas, identidad, n099 = 0, 0, 0, None
    for f in escenas:
        r = leer(os.path.dirname(f), medir_margenes=False)
        e = next((x for x in r.get("escenas", []) if x["archivo"] == os.path.basename(f)), None) if r else None
        if e is None:
            continue
        completas += e["completa"]
        mismas += {p["fdi"] for p in r["piezas"]} == set(e["piezas"])
        identidad += e["matrices_identidad"]
        if "99999-099" in f:
            n099 = sum("no se une a mesial" in x for x in e["diferencias"])
    ok(len(escenas) >= 15 and completas == mismas == len(escenas),
       "demos: cada escena se lee hasta el final y trae las mismas piezas que su proyecto",
       f"{completas}/{len(escenas)} completas, {mismas} con las mismas piezas")
    ok(identidad == len(escenas) and n099 == 12,
       "demos: las arcadas no están movidas en ninguna escena; en 099 se dicen las 12 uniones que el técnico sacó",
       f"identidad {identidad}/{len(escenas)} · 099: {n099}")
    # EL IMPLANTE: la plataforma bajo la encía y el diente de esa pieza por el eje, hacia coronal. Contraprueba: con el eje
    # dado vuelta el diente queda del lado de la raíz.
    bien, mal, vuelta, n_imp = 0, [], 0, 0
    for d in sorted(glob.glob(os.path.join(DEMOS, "2025-03-24_*"))):
        r = leer(d, medir_margenes=False)
        if not r:
            continue
        jaw = [p for p in glob.glob(os.path.join(d, "*")) if p.endswith(("upperjaw.obj", "lowerjaw.obj"))]
        for imp in r["implantes"]:
            if not imp["eje"] or not jaw:
                continue
            n_imp += 1
            o, z = np.asarray(imp["plataforma"]), np.asarray(imp["eje"])
            hondo = trimesh.proximity.closest_point(trimesh.load(jaw[0], force="mesh"), [o])[1][0]
            diente = glob.glob(os.path.join(d, f"*-{imp['fdi']}-toothmodel_cad.obj"))
            c = trimesh.load(diente[0], force="mesh").centroid - o
            a_lo_largo, lejos_eje = c @ z, np.linalg.norm(c - (c @ z) * z)
            if 1.0 < hondo < 4.0 and 5.0 < a_lo_largo < 20.0 and lejos_eje < 3.0:
                bien += 1
            else:
                mal.append((imp["archivo"], round(hondo, 2), round(a_lo_largo, 1), round(lejos_eje, 2)))
            vuelta += (c @ -z) < 0
    ok(n_imp >= 8 and bien == n_imp, "demos: cada implante con la plataforma bajo la encía y su diente por el eje, hacia coronal",
       f"{bien}/{n_imp} {mal}")
    ok(vuelta == n_imp, "contraprueba: con el eje dado vuelta, el diente cae del lado de la raíz en todos")
else:
    print("(sin las demos del paquete de estudio: sección 6 salteada)")

print(f"\n{fallos} fallos")
sys.exit(1 if fallos else 0)
