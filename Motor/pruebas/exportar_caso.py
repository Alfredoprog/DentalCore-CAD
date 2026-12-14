"""Pruebas de Motor/exportar_caso.py — python3 pruebas/exportar_caso.py

Lo que se prueba acá no es que escriba archivos: es que **el ida y vuelta cierre**. Un caso
exportado y vuelto a abrir con `piezas_caso.py` tiene que dar exactamente las mismas piezas,
sin ambigüedades y sin nada sin identificar.

Un exportador que escribe nombres que su propio lector no reconoce es la forma más barata de
perder un caso, y no da ningún error: los archivos están, pesan, se abren de a uno.

Y lo otro: que **se niegue** con un material fuera de la lista, con un tipo que este CAD no sabe
diseñar, con dos restauraciones para la misma pieza y con un puente mal declarado.
"""
import json
import os
import shutil
import sys
import tempfile

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from exportar_caso import (MATERIALES, Puente, Restauracion,  # noqa: E402
                           datos_cam, escribir_caso, formulario)
from piezas_caso import catalogar  # noqa: E402

fallos = 0


def ok(c, m, extra=""):
    global fallos
    print(("OK    " if c else "FALLA ") + m + (f"  → {extra}" if extra else ""))
    if not c:
        fallos += 1


# Mallas de banco: cubos de tamaño distinto, para que las medidas no sean todas iguales.
import trimesh  # noqa: E402


def cubo(lado):
    m = trimesh.creation.box(extents=(lado, lado, lado))
    return trimesh.exchange.stl.export_stl(m)


# Los lados salen del ÁREA, que es lo que mira el veto de `piezas_caso`: un cubo de lado L
# tiene 6L². 25,8 mm da 3.995 mm² (banda de arcada, 3.085–5.270) y 12 mm da 864 (banda de
# mordida, 347–1.424). Con un cubo de 70 el área daba 29.400 y el veto marcaba duda en cada
# arcada: la prueba pasaba igual y el aviso no lo iba a leer nadie.
ARCADA = cubo(25.8)
MORDIDA = cubo(12.0)
PIEZA = cubo(9.0)

tmp = tempfile.mkdtemp()
try:
    # ══ 1. EL IDA Y VUELTA ═════════════════════════════════════════════════════════════════
    CON = [{"entre": [14, 15], "area_mm2": 9.1, "declarada_mm2": 9.0},
           {"entre": [15, 16], "area_mm2": 9.4, "declarada_mm2": 9.0}]
    man = escribir_caso(
        os.path.join(tmp, "caso"),
        restauraciones=[
            Restauracion(fdi=21, tipo="carilla", material="Disilicato de litio", stl=PIEZA, color="B1",
                         detalle_material="lote 2026-04", validaciones={"fresado": "aprueba Ø1,0"}),
            Puente(piezas=[(14, "pilar"), (15, "póntico"), (16, "pilar")], conectores=CON,
                   material="Zirconia multicapa", stl=PIEZA, color="A2"),
            Restauracion(fdi=36, tipo="corona", material="Zirconia", stl=PIEZA),
        ],
        arcadas={"superior": ARCADA, "inferior": ARCADA},
        mordidas=[MORDIDA, MORDIDA],
        preparaciones={36: PIEZA},
        modelos={"superior": ARCADA},
        troqueles={"superior": PIEZA},
        paciente={"nombre": "Banco de prueba", "id": "banco-001"},
    )
    ok(len(man["archivos"]) == 11,
       "el caso queda escrito: 2 arcadas, 2 mordidas, 1 tallado, modelo y troquel, carilla, puente, corona y el manifiesto",
       ", ".join(man["archivos"]))

    leido = catalogar(os.path.join(tmp, "caso"))
    ok(not leido["sin_identificar"] and not leido["ambiguedades"],
       "y `piezas_caso` lo vuelve a leer entero: nada sin identificar, nada ambiguo",
       f"{len(leido['identificadas'])} piezas identificadas · "
       f"{[(os.path.basename(p.ruta), p.avisos) for p in leido['sin_identificar']]}")

    vuelta = sorted(p.etiqueta for p in leido["identificadas"])
    # `tallado inferior 36` y no `tallado 36`: la arcada NO estaba en el nombre, se dedujo del cuadrante FDI, que es
    # exacto. Volver con más información que la que salió está bien mientras sea deducida y no adivinada.
    esperado = sorted(["arcada superior", "arcada inferior", "mordida", "mordida", "tallado inferior 36",
                       "modelo superior", "tallado superior", "restauracion superior 21",
                       "puente superior 14-15-16", "restauracion inferior 36", "proyecto"])
    ok(vuelta == esperado, "y cada pieza vuelve con la MISMA etiqueta con la que salió", f"{vuelta}")

    # La que de verdad importa: los números de pieza sobreviven el viaje, también los del puente y en orden.
    rest = {p.fdi for p in leido["identificadas"] if p.rol == "restauracion"}
    tramos = [p.tramo for p in leido["identificadas"] if p.rol == "puente"]
    ok(rest == {21, 36} and tramos == [(14, 15, 16)], "los números de pieza sobreviven el ida y vuelta, el puente en orden",
       f"{sorted(rest)} · {tramos}")

    # ══ 2. EL PEDIDO: LO QUE EL LABORATORIO NECESITA PARA FABRICAR ════════════════════════
    pu = next(i for i in man["restauraciones"] if i["tipo"] == "puente")
    ok([x["rol"] for x in pu["piezas"]] == ["pilar", "póntico", "pilar"] and pu["conectores"][1]["area_mm2"] == 9.4
       and pu["material"] == "Zirconia multicapa",
       "el manifiesto del puente lleva cada unidad con su rol, los conectores medidos y el material")
    # Ningún código de destino: lo que vale es el material elegido de la lista.
    ok(set(man) == {"formato", "id", "fecha", "paciente", "restauraciones", "modelos", "troqueles", "archivos", "sha256",
                    "procedencia"}
       and all(set(i) <= {"archivo", "fdi", "piezas", "conectores", "tipo", "material", "detalle_material", "color",
                          "validaciones", "sha256", "cam", "parametros", "parametros_sha256"} for i in man["restauraciones"]),
       "y no lleva códigos de otro programa: sólo el pedido, con el material de la lista")
    hay = [f for f in os.listdir(os.path.join(tmp, "caso")) if f.endswith((".dentalProject", ".constructionInfo"))]
    ok(not hay, "ni un proyecto de otro CAD inventado", f"{hay}")

    txt = formulario(man)
    ok("Pieza 21" in txt and "lote 2026-04" in txt and "B1" in txt and "Puente 14-15-16" in txt
       and "pónticos        : 15" in txt and "conector 15-16  : 9.4 mm² medidos (pedido 9.0)" in txt
       and "troquel_superior.stl" in txt,
       "el pedido en texto lleva piezas, material, color, pilares y pónticos, conectores medidos, modelo y troquel")
    print(txt)

    # ══ 5. SE NIEGA ════════════════════════════════════════════════════════════════════════
    def falla(fn, texto, msg):
        try:
            fn()
        except ValueError as e:
            ok(texto in str(e).lower(), msg, str(e)[:92])
            return
        ok(False, msg, "NO se negó")

    d = os.path.join(tmp, "x")
    P3 = [(14, "pilar"), (15, "póntico"), (16, "pilar")]
    falla(lambda: escribir_caso(d, [Restauracion(16, "corona", "TITANIO_RARO", PIEZA)]),
          "no está en la lista", "material fuera de la lista")
    falla(lambda: escribir_caso(d, [Restauracion(16, "corona", "ZIRCONIA", PIEZA)]),
          "no está en la lista", "el material de antes (código en mayúsculas) ya no vale")
    falla(lambda: escribir_caso(d, [Restauracion(16, "pontico", "Zirconia", PIEZA)]),
          "no es algo que este módulo sepa diseñar", "tipo que el CAD no produce")
    falla(lambda: escribir_caso(d, [Restauracion(99, "corona", "Zirconia", PIEZA)]),
          "no es un número de pieza fdi", "FDI inexistente")
    falla(lambda: escribir_caso(d, [Restauracion(16, "corona", "Zirconia", b"")]),
          "no trae malla", "restauración sin malla")
    falla(lambda: escribir_caso(d, []), "sin ninguna restauración", "caso vacío")
    falla(lambda: escribir_caso(d, [Restauracion(16, "corona", "Zirconia", PIEZA),
                                    Restauracion(16, "carilla", "Disilicato de litio", PIEZA)]),
          "más de una restauración para la misma pieza", "dos diseños para el mismo diente")
    falla(lambda: escribir_caso(d, [Restauracion(16, "corona", "Zirconia", PIEZA), Puente(P3, CON, "Zirconia", PIEZA)]),
          "más de una restauración para la misma pieza", "una corona sobre un pilar del puente")
    falla(lambda: escribir_caso(d, [Puente([(14, "pilar"), (15, "póntico")], CON[:1], "Zirconia", PIEZA)]),
          "cantiléver", "un puente que no termina en pilar")
    falla(lambda: escribir_caso(d, [Puente([(14, "pilar"), (15, "póntico"), (46, "pilar")], CON, "Zirconia", PIEZA)]),
          "mezcla piezas de arriba y de abajo", "un puente con piezas de las dos arcadas")
    falla(lambda: escribir_caso(d, [Puente(P3, CON[::-1], "Zirconia", PIEZA)]),
          "no son los de las unidades vecinas", "conectores que no corresponden a las unidades")
    falla(lambda: escribir_caso(d, [Puente(P3, [CON[0], {"entre": [15, 16]}], "Zirconia", PIEZA)]),
          "no traen el área medida", "un conector sin área medida")
    falla(lambda: escribir_caso(d, [Restauracion(16, "corona", "Zirconia", PIEZA)],
                                arcadas={"derecha": ARCADA}), "no es una arcada",
          "arcada que no existe")
    falla(lambda: escribir_caso(d, [Restauracion(16, "corona", "Zirconia", PIEZA)], troqueles={"superior": PIEZA}),
          "sin su modelo", "troquel sin modelo")
    falla(lambda: escribir_caso(d, [Restauracion(16, "corona", "Zirconia", PIEZA)], modelos={"superior": ARCADA},
                                troqueles={"superior": {14: PIEZA, 36: PIEZA}}),
          "no son todos piezas de la arcada", "un troquel del 36 en el modelo superior")

    # Y la contraprueba de que las negativas no son un módulo que rechaza todo: el caso
    # bueno de arriba salió, y ninguna de estas dejó la carpeta a medio escribir.
    ok(not os.path.isdir(d) or "caso.json" not in os.listdir(d),
       "y ninguna negativa deja media carpeta escrita con un manifiesto que la respalde")

    # VARIOS TROQUELES (los pilares de un puente): cada uno con el número de su pieza, y el caso se relee sin ambigüedad
    d2 = os.path.join(tmp, "caso_troqueles")
    man2 = escribir_caso(d2, [Restauracion(36, "corona", "Zirconia", PIEZA)], modelos={"superior": ARCADA},
                         troqueles={"superior": {14: PIEZA, 16: PIEZA}})
    l2 = catalogar(d2)
    ok({"troquel_superior_14.stl", "troquel_superior_16.stl"} <= set(man2["archivos"]) and not l2["ambiguedades"]
       and {"tallado superior 14", "tallado superior 16"} <= {p.etiqueta for p in l2["identificadas"]}
       and "troquel_superior_14.stl + troquel_superior_16.stl" in formulario(man2),
       "varios troqueles van con el número de su pieza y el caso se relee sin ambigüedad (y el pedido los nombra)")

    # ══ 6. UNA PIEZA SIN NÚMERO NO SE ARCHIVA ══════════════════════════════════════════════
    #
    # Del otro lado: si alguien pone a mano una restauración sin número de diente, el lector
    # NO la acepta. Archivar un diseño sin pieza es cómo se cementa la corona equivocada.
    suelto = os.path.join(tmp, "suelto")
    os.makedirs(suelto)
    open(os.path.join(suelto, "corona.stl"), "wb").write(PIEZA)
    r = catalogar(suelto, con_geometria=False)
    ok(len(r["sin_identificar"]) == 1
       and "no dice de qué pieza" in " ".join(r["sin_identificar"][0].avisos),
       "una restauración sin número de diente NO se da por identificada",
       r["sin_identificar"][0].avisos[0][:88])
    # Y lo mismo con un puente sin sus piezas, o con una de la otra arcada.
    malo = os.path.join(tmp, "puente_malo")
    os.makedirs(malo)
    open(os.path.join(malo, "puente.stl"), "wb").write(PIEZA)
    open(os.path.join(malo, "bridge_14_15_46.stl"), "wb").write(PIEZA)
    r = catalogar(malo, con_geometria=False)
    ok(len(r["sin_identificar"]) == 2 and all("no trae sus piezas" in " ".join(p.avisos) for p in r["sin_identificar"]),
       "un puente sin piezas, o con una de la otra arcada, NO se da por identificado")
finally:
    shutil.rmtree(tmp, ignore_errors=True)

print()

print("\n── EL MARCO PARA EL CAM: una caja de 10 × 6 × 4 girada, con su eje conocido ──")
from scipy.spatial.transform import Rotation  # noqa: E402
caja = trimesh.creation.box(extents=(10, 6, 4))
Rg = Rotation.from_euler("xyz", [37, -21, 64], degrees=True).as_matrix()
Vg = caja.vertices @ Rg.T + np.array([12.0, -30.0, 5.0])
eje = Rg @ np.array([0, 0, 1.0])
c = datos_cam(Vg, eje * 3.0)
ok(np.allclose(c["caja_mm"], [10, 6, 4], atol=1e-3), "la caja en el marco del eje: 10 × 6 × 4 (el largo en X)", str(c["caja_mm"]))
ok(abs(c["alto_mm"] - 4) < 1e-3, "el alto es el de a lo largo del eje, no el de la caja del escaneo", f"{c['alto_mm']}")
T = np.array(c["matriz_al_marco_cam"])
Xc = Vg @ T[:3, :3].T + T[:3, 3]
ok(np.allclose(Xc.min(0), 0, atol=1e-9) and np.allclose(Xc.max(0), [10, 6, 4], atol=1e-6),
   "la matriz lleva la malla a la caja apoyada en el origen", f"{Xc.min(0).round(6)} – {Xc.max(0).round(6)}")
ok(np.allclose(T[:3, :3] @ eje, [0, 0, 1], atol=1e-9) and abs(np.linalg.det(T[:3, :3]) - 1) < 1e-9,
   "el eje de inserción cae en +Z y es una rotación (det 1, no un espejo)")
c2 = datos_cam(Vg, Rg @ np.array([1.0, 0, 0]))
ok(abs(c2["alto_mm"] - 10) < 1e-3, "contraprueba: con el eje por el lado largo, el alto es 10", f"{c2['alto_mm']}")
try:
    datos_cam(Vg, [0, 0, 0]); ok(False, "sin eje se niega")
except ValueError:
    ok(True, "sin eje se niega")

print("\n── LAS HUELLAS Y LOS PARÁMETROS EN EL MANIFIESTO ──")
d = tempfile.mkdtemp()
try:
    stl = cubo(9)
    par = {"espaciador": "80 µm (prueba)", "fuente": "banco de prueba"}
    man = escribir_caso(d, [Restauracion(16, "corona", "Zirconia", stl, cam=datos_cam(trimesh.creation.box(extents=(9, 9, 9)).vertices, [0, 0, 1]), parametros=par)])
    it = man["restauraciones"][0]
    import hashlib  # noqa: E402
    ok(it["sha256"] == hashlib.sha256(open(os.path.join(d, it["archivo"]), "rb").read()).hexdigest()
       and man["sha256"][it["archivo"]] == it["sha256"], "la huella de la malla es la del archivo escrito")
    ok(abs(it["cam"]["alto_mm"] - 9) < 1e-6 and it["parametros"] == par and len(it["parametros_sha256"]) == 64,
       "la pieza lleva su alto, sus parámetros y la huella de los parámetros")
    leido = json.load(open(os.path.join(d, "caso.json")))
    ok(leido["formato"] == "dentalcore-caso/3" and leido["id"] and leido["fecha"], "el caso lleva formato, id y fecha")
    txt = formulario(man)
    ok("9,00 mm a lo largo del eje" in txt and "banco de prueba" in txt, "el pedido en texto dice el alto y los parámetros")
    sin = escribir_caso(tempfile.mkdtemp(), [Restauracion(16, "corona", "Zirconia", stl)])
    ok("cam" not in sin["restauraciones"][0] and "alto" not in formulario(sin), "contraprueba: sin eje no inventa un alto")
finally:
    shutil.rmtree(d, ignore_errors=True)

print(f"{'TODO EN VERDE' if not fallos else str(fallos) + ' FALLAS'}")
sys.exit(1 if fallos else 0)
