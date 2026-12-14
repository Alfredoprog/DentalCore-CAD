"""El flujo de punta a punta — python3 pruebas/flujo_completo.py

Cada módulo tiene su prueba. Esta verifica que ENCAJEN, que es otra cosa: un pipeline puede
tener todas sus piezas correctas y no funcionar porque una devuelve lo que la siguiente no
espera.

    biblioteca → colocar → adaptar → voxelizar → recortar → ahuecar
              → mallar → suavizar → simplificar → contactos → portón → STL

Corre grueso por memoria (ver `pruebas/exportar_corona.py`). Lo que se verifica acá no es la
cota de error ―eso está medido a 0,05 mm en Modal― sino que la cadena CORRA ENTERA y que
cada eslabón reciba lo que el anterior le da.
"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from adaptar_corona import adaptar_al_margen  # noqa: E402
from ahuecar_corona import Material, mascara_intrados  # noqa: E402
from colocar_corona import cargar, colocar, oclusal_desde_antagonista  # noqa: E402
from contactos import UmbralesInterproximal, UmbralesOclusion, evaluar_interproximal, evaluar_oclusion  # noqa: E402
from exportar_corona import exportar_stl, procesar  # noqa: E402
from cortar_antagonista import Antagonista, Holgura  # noqa: E402
from fresado import Fresa, verificar_fresado  # noqa: E402
from solido_corona import Solido, recortar_por_margen  # noqa: E402

# 0,10 y no más grueso. NO es una preferencia: un espaciador de cemento CLÍNICO son 30-100 µm
# y la transformada de distancia sobre vóxeles no puede representar menos de ~1,5 vóxeles. A
# 0,20 mm el espaciador mínimo representable sería 300 µm, que es tres veces lo clínico.
#
#     → El CAD no puede correr a más de 0,05 mm si quiere un espacio de cemento real.
#       Acá se usa 0,10 por memoria, con el espaciador declarado en consecuencia.
PASO = float(os.environ.get("PASO_PRUEBA", "0.10"))
fallos = 0


def ok(c, m, extra=""):
    global fallos
    print(("OK    " if c else "FALLA ") + m + (f"  → {extra}" if extra else ""))
    if not c:
        fallos += 1


# Espaciador acorde al paso: por debajo de 1,5 vóxeles no cabe en la grilla. Ver
# `ahuecar_corona.ahuecar`.
MAT = Material("banco de prueba", max(0.08, PASO * 2), 0.60, "valores de banco, NO clínicos")
UMB = UmbralesOclusion(0.05, 0.15, "valores de banco, NO clínicos")

# La herramienta con la que se fabricaría. Declararla ENCIENDE la validación de fabricabilidad
# y la mete en el portón: ver `fresado.py`. A 0,10 mm de grilla, la fresa más chica que se
# puede validar es de Ø0,68 mm.
FRESA = Fresa("banco Ø1,0", 1.0, "diámetro de banco de prueba, NO es un dato de laboratorio")

FDI = 16
V0, F0 = cargar(FDI)

# Un sitio de paciente: margen del tamaño del cuello, con ondulación, y un antagonista arriba.
z = V0[:, 2]
cuello = z <= z.min() + 0.20 * (z.max() - z.min())
rad = float(np.hypot(V0[cuello, 0], V0[cuello, 1]).mean())
t = np.linspace(0, 2 * np.pi, 200, endpoint=False)
MARGEN = np.column_stack([(rad + 0.25 * np.cos(3 * t)) * np.cos(t),
                          (rad + 0.25 * np.cos(3 * t)) * np.sin(t),
                          0.4 * np.sin(2 * t)])

import trimesh  # noqa: E402
ant = trimesh.creation.icosphere(subdivisions=3, radius=6.0)
ant.apply_translation([0, 0, 16.0])
ANT_V, ANT_F = np.asarray(ant.vertices, float), np.asarray(ant.faces)

# ── 1. la oclusal sale del antagonista, no de una suposición ──────────────────────────────
ocl = oclusal_desde_antagonista(MARGEN, ANT_V)
ok(float(ocl @ [0, 0, 1]) > 0.9,
   "1· la dirección oclusal sale del antagonista", f"{np.round(ocl, 3)}")

# ── 2. colocar ────────────────────────────────────────────────────────────────────────────
col = colocar(FDI, MARGEN, direccion_oclusal=ocl, vestibular=[1, 0, 0])
ok(col.vertices.shape[0] == V0.shape[0] and 0.5 < col.escala < 2.0,
   "2· la corona de biblioteca se coloca sobre el margen",
   f"pieza {FDI} · ×{col.escala:.3f} · {len(col.caras):,} caras")

# ── 3. adaptar ────────────────────────────────────────────────────────────────────────────
ad = adaptar_al_margen(col.vertices, col.caras, MARGEN)
ok(ad.desplazamiento_oclusal_mm < 0.01,
   "3· se adapta al margen sin tocar la anatomía oclusal",
   f"cervical {ad.desplazamiento_max_mm*1000:.0f} µm · oclusal "
   f"{ad.desplazamiento_oclusal_mm*1000:.1f} µm")

# ── 4-8. sólido, recorte, ahuecado, mallado, simplificación ───────────────────────────────
from solido_corona import voxelizar  # noqa: E402

# EL MUÑÓN DE PRUEBA ES LA CORONA ENCOGIDA, no una esfera.
#
# La primera versión usaba una esfera al 60% del radio medio. A 0,20 mm pasaba, y a 0,05 la
# cadena se negaba con «la cáscara quedó en 5 piezas sueltas» — y tenía razón: una esfera
# metida en una corona anatómica ASOMA por los surcos entre cúspides, y ahí perfora la pared
# y parte la cáscara. Con la grilla gruesa el defecto se disimulaba.
#
# Una preparación real es el diente tallado, o sea una versión encogida de SU PROPIA forma.
# Se construye erosionando la máscara de la corona, que es exactamente eso.
from scipy import ndimage  # noqa: E402

s = voxelizar(ad.vertices, ad.caras, paso=PASO)
PARED_MM = 1.2 + MAT.espaciador_mm   # la pared que queda es esto menos el espaciador
crudo = ndimage.binary_erosion(
    s.grilla, ndimage.generate_binary_structure(3, 1),
    iterations=max(1, int(round(PARED_MM / PASO))))
if not crudo.any():
    raise SystemExit("el muñón quedó vacío: la pared pedida se come la corona entera")


# ── UN MUÑÓN EROSIONADO NO ES UNA PREPARACIÓN ─────────────────────────────────────────────
#
# Encogiendo la corona, el muñón CONSERVA LOS SURCOS OCLUSALES, y una preparación no los
# tiene: la reducción oclusal se hace con un fresón y lo que queda es una superficie lisa.
#
# No es un detalle cosmético del banco. Medido el 30/08/2026 con la validación de fresado
# recién puesta: el intradós contra ese muñón dejaba **0,86 mm³ de material en 299 zonas**,
# con un máximo de 224 µm — todas sobre la cara oclusal, o sea los surcos. El portón se
# cerraba, y con razón: esa corona no la fresa nadie. Lo que estaba mal era el muñón.
#
# Un fresón de Ø1,6 quita las cúspides y deja la mesa oclusal: eso es una APERTURA
# morfológica de radio 0,8 sobre la máscara. Se hace con transformadas de distancia y no con
# `binary_opening`, que con un elemento iterado da una bola cuadrada.
R_FRESON = 0.8                       # un fresón de reducción oclusal de Ø1,6 mm


def abrir(m, r):
    d = ndimage.distance_transform_edt(m, sampling=(PASO,) * 3)
    return ndimage.distance_transform_edt(~(d > r), sampling=(PASO,) * 3) <= r


munon = abrir(crudo, R_FRESON)
if not munon.any():
    raise SystemExit("el fresón se comió el muñón entero")
# EL ANTAGONISTA, BAJADO A PROPÓSITO PARA QUE INTERFIERA. Tal como está construido ―una
# esfera lejos― la penetración es 0 y el corte no tendría nada que hacer: la prueba pasaría
# sin ejercitar nada. Se lo baja con la MATRIZ, que además es cómo llega de verdad ―cada grupo
# de oclusión trae la suya― y de paso comprueba que la 4×4 se aplica en la cadena. Se baja hasta
# meterse 0,6 mm en la punta de la corona, medida: con un descenso fijo (eran 2 mm) la prueba
# dependía del alto de la pieza de biblioteca, y con la biblioteca modelada (12/12, el 16 más
# bajo) dejó de tocarla.
BAJA = np.eye(4)
BAJA[2, 3] = (float(ad.vertices[:, 2].max()) - 0.6) - float(ANT_V[:, 2].min())
GRUPOS = [Antagonista(ANT_V, ANT_F, tipo="arcadas_registradas", grupo="céntrica",
                      transformacion=BAJA)]
HOLG = Holgura(distancia_antagonista_mm=max(0.2, PASO * 2), espesor_minimo_mm=0.60,
               espesor_minimo_oclusal_mm=0.60, fuente="valores de banco, NO clínicos")

res = procesar(ad.vertices, ad.caras, MARGEN, munon, MAT, paso_mm=PASO, fresa=FRESA,
               antagonistas=GRUPOS, holgura=HOLG, direccion_oclusal=ocl)

ca = res.presupuesto["corte_antagonista"]
ok(ca["corto"] and ca["volumen_quitado_mm3"] > 0.5,
   "3d· la corona se BAJA hasta despejar el antagonista, no sólo se informa",
   f"quitó {ca['volumen_quitado_mm3']:.1f} mm³, bajando hasta "
   f"{ca['profundidad_corte_mm']:.2f} mm · grupos {ca['grupos']}")
# No se exige CERO sobrante: a 0,10 mm de grilla quedan unos pocos vóxeles sueltos que son
# discretización, no geometría —de ahí que el criterio sea una altura contra una tolerancia y
# no un recuento—. Lo que se exige es que apruebe, y la contraprueba de abajo es la que le da
# sentido: con el muñón crudo el mismo número es 200 veces más grande.
ok(res.fresado.get("aprueba"),
   "3b· y el intradós que sale de ella SÍ se puede fresar",
   f"fresa Ø{FRESA.diametro_mm} · sobrante {res.fresado.get('sobrante_mm3', -1):.3f} mm³ en "
   f"{res.fresado.get('zonas', -1)} zonas, hasta "
   f"{res.fresado.get('altura_max_mm', 0)*1000:.0f} µm contra "
   f"{res.fresado.get('tolerancia_mm', 0)*1000:.0f} de tolerancia")

# LA CONTRAPRUEBA, y no es opcional: sin ella «0 zonas» arriba no distingue una validación
# que funciona de una que aprueba siempre. Es el MISMO intradós con el muñón erosionado
# crudo, sin pasar por el fresón, y sin correr la cadena entera de nuevo.
macizo = recortar_por_margen(s, MARGEN)
i_crudo, _ = mascara_intrados(macizo, crudo, MAT, MARGEN)
casc_cruda = Solido(grilla=macizo.grilla & ~i_crudo, origen=macizo.origen, paso=macizo.paso)
sin_freson = verificar_fresado(casc_cruda, FRESA, cavidad=i_crudo & macizo.grilla,
                               tolerancia_mm=MAT.espaciador_mm)
ok(not sin_freson["aprueba"]
   and sin_freson["sobrante_mm3"] > 50 * max(res.fresado.get("sobrante_mm3", 0), 1e-9),
   "3c· y con el muñón crudo, con surcos, la MISMA validación reprueba",
   f"{sin_freson['sobrante_mm3']:.2f} mm³ en {sin_freson['zonas']} zonas, hasta "
   f"{sin_freson['altura_max_mm']*1000:.0f} µm — son los surcos oclusales. Contra "
   f"{res.fresado.get('sobrante_mm3', 0):.3f} mm³ con el fresón: "
   f"{sin_freson['sobrante_mm3']/max(res.fresado.get('sobrante_mm3', 1e-9), 1e-9):.0f}× menos")

ok(len(res.caras) > 0 and res.validacion["imprimible"],
   "4· la cadena entera corre y devuelve una malla imprimible",
   f"{len(res.caras):,} caras · borde {res.validacion['aristas_borde']} · no-manifold "
   f"{res.validacion['aristas_no_manifold']}")

# EL PRESUPUESTO DICE QUÉ NO CUBRE. Con el corte adentro daba 864 µm contra 200 permitidos y
# el portón se cerraba — y la profundidad del corte había sido 0,86 mm: estaba informando una
# decisión de diseño como error. Sacarlo es correcto, pero **callarlo no**: el número tiene
# que venir con su alcance, porque «91 µm de 200» leído sin eso dice más de lo que mide.
ok(set(res.presupuesto["presupuesto_no_cubre"]) and
   any("antagonista" in x for x in res.presupuesto["presupuesto_no_cubre"]) and
   any("intradós" in x for x in res.presupuesto["presupuesto_no_cubre"]),
   "4b· y el presupuesto declara las dos superficies que NO cubre",
   " · ".join(res.presupuesto["presupuesto_no_cubre"]))

ok(res.espesor["aprueba"],
   "5· con pared que cumple el mínimo del material",
   f"p1 {res.espesor['p1_mm']:.2f} mm ≥ {res.espesor['minimo_exigido_mm']:.2f}")

# ── 9. contactos ──────────────────────────────────────────────────────────────────────────
# Contra el antagonista EN LA POSICIÓN EN QUE SE CORTÓ, que es la única contra la que la
# afirmación significa algo.
ANT_BAJO = ANT_V + BAJA[:3, 3]
ocls = evaluar_oclusion(res.vertices, res.caras, ANT_BAJO, ANT_F, FDI, UMB)
ok(ocls["aprueba"] and ocls["penetracion_max_mm"] <= 1e-9,
   "6· y después del corte ya NO penetra el antagonista bajado",
   f"pieza {FDI} → {ocls['sector']} · umbral {ocls['umbral_mm']} mm · "
   f"penetra {ocls['penetracion_max_mm']*1000:.0f} µm · aprueba={ocls['aprueba']}")

inter = evaluar_interproximal(res.vertices, res.caras, {},
                              UmbralesInterproximal(0.5, 0.05, "valores de banco, NO clínicos"))
ok(inter["aprueba"] and "aviso" in inter,
   "7· sin vecinas declaradas avisa que no verificó, en vez de callarse")

# ── 10. el portón ─────────────────────────────────────────────────────────────────────────
if res.aprueba:
    stl = exportar_stl(res, f"corona_{FDI}")
    ok(len(stl) > 84, "8· y el portón deja pasar: sale el STL", f"{len(stl)/1024:.0f} KB")
else:
    try:
        exportar_stl(res)
        ok(False, "8· el portón tendría que haberse cerrado")
    except ValueError as e:
        ok(True, "8· y el portón se cierra, diciendo por qué",
           str(e).replace("\n", " ")[:74] + "…")

# ── 11. la procedencia viaja entera ───────────────────────────────────────────────────────
faltan = [k for k in ("material", "fuente_material", "paso_mm", "triangulos")
          if k not in res.procedencia]
ok(not faltan,
   "9· la procedencia llega hasta el final: material, su fuente, resolución y tamaño",
   f"{res.procedencia['material']} · «{res.procedencia['fuente_material'][:34]}…»"
   if not faltan else f"faltan {faltan}")

print()
print("Todo OK" if not fallos else f"{fallos} FALLAS")
sys.exit(1 if fallos else 0)
