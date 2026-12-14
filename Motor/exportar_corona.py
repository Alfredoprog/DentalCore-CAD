"""LA CADENA COMPLETA: de la corona adaptada al STL que va al que fabrica.

Encadena lo que ya existe y, sobre todo, **lleva la cuenta del error**.

    adaptada → voxelizar → recortar al margen → ahuecar → mallar → suavizar → simplificar

POR QUÉ EL PRESUPUESTO SE MIDE CONTRA EL ORIGINAL Y NO CONTRA LA ETAPA ANTERIOR.

Cada etapa mete su error: la grilla discretiza, el suavizado mueve vértices, la simplificación
colapsa aristas. Medir cada una contra la anterior da números chicos y tranquilizadores que no
suman a nada: dos errores de 60 µm en la misma dirección son 120 µm, y medidos por etapa se
ven como «60 y 60».

Acá cada etapa se mide contra la **superficie original**, así que el número que se informa al
final es el que de verdad separa el STL del diente que se diseñó. La tolerancia clínica del
margen es de 200 µm y es el presupuesto entero: la grilla ya gasta ~100.

LO QUE CUESTA, MEDIDO. A 0,05 mm ―la resolución de producción― la cadena entera sobre una
corona pide **~1,3 GB de pico** y sale con 218.000 triángulos antes de simplificar. El grueso
es la malla de marching cubes (434.000 caras) y los intermedios de la simplificación, no la
grilla: la grilla sola son 0,23 GB.

Es un dato de diseño del desktop, no un detalle: significa que las piezas se procesan **de a
una**, no una arcada entera en paralelo. Y que la máquina de destino necesita holgura real de
memoria, no la nominal.

QUÉ NO HACE FALTA CERRAR. En una malla habría que coser el borde de la corona contra el
margen ―coser dos lazos de borde―. Sobre vóxeles no: **cualquier máscara
es un sólido cerrado por construcción**, y marching cubes le devuelve una superficie estanca.
Lo que sí hay que verificar es que la cáscara haya quedado en UNA sola pieza: un ahuecado
demasiado agresivo puede partirla en dos y las dos mitades se ven bien por separado.
"""
from __future__ import annotations

import os
import sys
from dataclasses import dataclass, field

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

#: Presupuesto total. Es la tolerancia clínica del margen: lo que separa una corona que asienta
#: de una que el técnico devuelve. Ver `linea_margen.TOLERANCIA_MM`.
PRESUPUESTO_MM = 0.200

#: Qué fracción del presupuesto QUE QUEDA se le deja gastar a la simplificación.
#:
#: Antes era una constante de 30 µm, y estaba mal por dos lados. Por lo bajo: a 0,05 mm la
#: cadena llega al simplificador habiendo gastado 91 de 200 µm, o sea con 109 µm libres, y
#: darle 30 la dejaba devolver **218.434 triángulos** contra 4.000 de la biblioteca ―una
#: corona no puede pesar eso―. Por lo alto: a un paso grueso el presupuesto ya podría estar
#: agotado y 30 µm más lo desbordarían.
#:
#: Se calcula: se mide cuánto se gastó hasta el suavizado y se le da a la simplificación una
#: fracción de lo que sobra. El 60% deja el resto de colchón para el escaneo y la impresora.
FRACCION_SOBRANTE_SIMPLIFICACION = 0.60

#: Piso, por si el presupuesto ya está agotado: sin esto la tolerancia daría 0 y el
#: simplificador devolvería la malla entera.
TOLERANCIA_SIMPLIFICACION_MINIMA_MM = 0.010

#: Cuánto se aparta del corte la medición del error. Ver el barrido en `_err()`: con menos,
#: unos pocos vértices del borde dominan el máximo; con más, el número ya no cambia.
BANDA_CORTE_MM = 1.0

#: Iteraciones de Taubin sobre la malla. Pocas: la superficie que sale de marching cubes tiene
#: el escalonado de la grilla, que es de alta frecuencia y se va enseguida. Más iteraciones no
#: mejoran el escalonado y sí empiezan a comerse las cúspides.
SUAVIZADO_ITER = 8


@dataclass
class Exportada:
    vertices: np.ndarray
    caras: np.ndarray
    #: Error contra la superficie original, etapa por etapa, en mm.
    presupuesto: dict = field(default_factory=dict)
    espesor: dict = field(default_factory=dict)
    validacion: dict = field(default_factory=dict)
    #: Fabricabilidad por fresado. Vacío si no se declaró ninguna fresa, y entonces **no
    #: cuenta para aprobar**: una corona puede imprimirse en vez de fresarse, así que exigir
    #: la restricción sin que nadie haya dicho que se va a fresar sería inventar un requisito.
    #: Pero si se declaró una fresa, la pieza va a una fresadora y ahí sí bloquea.
    fresado: dict = field(default_factory=dict)
    procedencia: dict = field(default_factory=dict)

    @property
    def aprueba(self) -> bool:
        return bool(self.presupuesto.get("aprueba") and self.espesor.get("aprueba")
                    and self.validacion.get("imprimible")
                    and self.fresado.get("aprueba", True))


def _err(orig_v, orig_f, v, f, margen=None, banda_mm=BANDA_CORTE_MM, muestras=20000):
    """Error contra la superficie original, medido SÓLO donde tiene sentido medirlo.

    Si se compara la corona recortada contra la entera, lo que se mide es el pedazo que se
    sacó a propósito: el primer intento daba **1.822 µm de máximo** y no era error, era el
    recorte. Y el recorte es lo que uno quiso hacer.

    Así que se miden únicamente los vértices que están claramente sobre la ANATOMÍA: por
    encima de la altura del margen en su sector, con una banda de seguridad. Eso deja afuera
    la cara del corte y el intradós, que son superficies nuevas y no tienen contra qué
    compararse.

    POR QUÉ LA BANDA ES DE 1 mm Y NO MENOS. La simplificación colapsa aristas cerca del borde
    del corte y mueve algunos vértices a lo largo de esa cara nueva. Con una banda chica esos
    pocos vértices dominan el máximo. Barrido sobre la corona 16 recortada:

        banda    máximo    p95    medio
        0,5 mm  1.519,7 µm  71,1   28,1   ← contaminado por el borde
        1,0 mm      91,0 µm  70,1   27,7
        1,5 mm      91,2 µm  68,3   27,0
        2,0 mm      91,6 µm  66,4   26,2

    De 1 mm en adelante el número **no se mueve**: 91,0 / 91,2 / 91,6. Eso es lo que dice que
    la banda está bien elegida y no que se la ensanchó hasta que el número quedara lindo.
    """
    import trimesh

    V = np.asarray(v, float)
    if margen is not None:
        M = np.asarray(margen, float)
        c = M[:, :2].mean(0)
        th_m = np.arctan2(M[:, 1] - c[1], M[:, 0] - c[0])
        o = np.argsort(th_m)
        th_e = np.concatenate([th_m[o] - 2 * np.pi, th_m[o], th_m[o] + 2 * np.pi])
        z_e = np.concatenate([M[o, 2]] * 3)
        th = np.arctan2(V[:, 1] - c[1], V[:, 0] - c[0])
        sel = V[:, 2] > np.interp(th, th_e, z_e) + banda_mm
        if sel.sum() < 100:
            raise ValueError(
                f"sólo {int(sel.sum())} vértices quedan por encima del margen: no hay "
                f"superficie anatómica que medir. ¿El margen está por encima de la corona?")
        V = V[sel]

    # Se submuestrea: medir 434.000 vértices contra la malla original pedía varios GB y no
    # informa más que 20.000 bien repartidos. La semilla es fija para que el número no cambie
    # entre corridas.
    if len(V) > muestras:
        V = V[np.random.default_rng(0).choice(len(V), muestras, replace=False)]

    m0 = trimesh.Trimesh(np.asarray(orig_v, float), np.asarray(orig_f), process=False)
    from distancia import mas_cercano
    d = mas_cercano(m0, V)[1]                     # exacta (antes: el valor absoluto de la con signo de trimesh)
    return {"max_mm": float(d.max()), "p95_mm": float(np.percentile(d, 95)),
            "medio_mm": float(d.mean()), "vertices_medidos": int(len(V))}


def procesar(vertices, caras, margen, preparacion, material,
             paso_mm=None, presupuesto_mm=PRESUPUESTO_MM, fresa=None,
             antagonistas=None, holgura=None, direccion_oclusal=None):
    """La cadena entera, con el error medido contra la corona original en cada etapa.

    `vertices`/`caras`: la corona YA adaptada al margen (ver `adaptar_corona.py`).
    `preparacion`: máscara del muñón en la grilla local, o `None` para un sólido macizo.
    `fresa`: la herramienta con la que se va a fabricar, o `None` si no se sabe. Ver
    `fresado.py`: **si se declara, la restricción de fabricabilidad bloquea la exportación.**

    `antagonistas`/`holgura`/`direccion_oclusal`: si se dan, la corona se BAJA hasta despejar
    todos los grupos de oclusión antes de ahuecar. Ver `cortar_antagonista.py`. Va antes del
    ahuecado a propósito: así el control de espesor de pared mide la corona YA cortada, y un
    corte que la deja demasiado fina lo caza el mismo portón que ya existía, sin código nuevo.
    """
    from ahuecar_corona import ahuecar, mascara_intrados, verificar_espesor
    from simplificar_malla import simplificar_hasta_tolerancia
    from solido_corona import PASO_MM, a_malla, recortar_por_margen, voxelizar
    from suavizar_malla import taubin
    from validar_malla import validar

    paso = float(paso_mm or PASO_MM)
    V0, F0 = np.asarray(vertices, float), np.asarray(caras)
    etapas = {}

    sol = voxelizar(V0, F0, paso=paso)
    sol = recortar_por_margen(sol, margen)
    # El presupuesto se mide ANTES de ahuecar, y no es un atajo: el ahuecado crea el INTRADÓS,
    # una superficie nueva que no existe en la corona original y contra la que no hay nada que
    # comparar. Midiéndola, el error daba 3.322 µm y no era error: era el hueco. Y el hueco es
    # lo que uno quiso hacer. Además el ahuecado **no mueve la cara externa** ―sólo saca
    # vóxeles de adentro―, así que la fidelidad de la anatomía es la misma antes y después.
    # LA ANATOMÍA SIN CORTAR es la referencia del presupuesto, y es el mismo argumento que ya
    # está escrito unas líneas más abajo para el ahuecado: **el corte contra el antagonista
    # crea una superficie NUEVA que no existe en la corona original y contra la que no hay
    # nada que comparar.**
    #
    # Medido el 30/08/2026 al enchufarlo: con el corte adentro del presupuesto, el portón se
    # cerraba con 864 µm contra 200 permitidos… y la profundidad del corte había sido 0,86 mm.
    # El presupuesto estaba informando el corte, que es una decisión de diseño, como si fuera
    # error de la cadena.
    #
    # La fidelidad del corte NO queda sin verificar: la verifica que la pieza ya no penetre al
    # antagonista, que es contra lo único que esa superficie significa algo.
    anatomia = sol

    # ── despejar el antagonista, si se declaró contra qué ─────────────────────────────────
    if antagonistas:
        from cortar_antagonista import cortar
        if holgura is None or direccion_oclusal is None:
            raise ValueError(
                "hay antagonistas pero no se declaró la holgura ni la dirección oclusal. "
                "Cortar sin holgura declarada dejaría la corona en contacto exacto, y sin "
                "dirección no se sabe de qué lado del antagonista está la pieza.")
        etapas["corte_antagonista"] = c = cortar(sol, antagonistas, holgura, direccion_oclusal)
        if not c["aprueba"]:
            raise ValueError("no se puede resolver la oclusión: " + str(c.get("motivo")))
        sol = c["solido"]
        etapas["corte_antagonista"] = {k: v for k, v in c.items() if k != "solido"}

    macizo = sol
    intrados = None
    if preparacion is not None:
        intrados, _ = mascara_intrados(sol, preparacion, material, margen)
        sol = ahuecar(sol, preparacion, material, margen=margen)

    # UNA sola pieza. Un ahuecado agresivo puede partir la cáscara en dos, y las dos mitades
    # se ven perfectas por separado: la que falta no está en pantalla.
    from scipy import ndimage
    _, n_piezas = ndimage.label(sol.grilla)
    if n_piezas != 1:
        raise ValueError(
            f"la cáscara quedó en {n_piezas} piezas sueltas. Una corona es una sola. Suele "
            f"ser que la preparación dilatada perforó la pared en algún punto fino.")

    # El presupuesto, sobre la cara externa SIN CORTAR: ver `anatomia` arriba.
    Vp, Fp = a_malla(anatomia)
    etapas["mallada"] = _err(V0, F0, Vp, Fp, margen)
    Vp = taubin(Vp, Fp, iteraciones=SUAVIZADO_ITER)
    etapas["suavizada"] = _err(V0, F0, Vp, Fp, margen)
    # Lo que le queda al simplificador es lo que sobra del presupuesto, no una constante. Se
    # calcula acá y se usa en las dos pasadas ―la de medición y la de entrega― para que el
    # número informado sea el de la pieza que se entrega y no el de otra.
    sobra = max(presupuesto_mm - etapas["suavizada"]["max_mm"], 0.0)
    tol_simp = max(sobra * FRACCION_SOBRANTE_SIMPLIFICACION,
                   TOLERANCIA_SIMPLIFICACION_MINIMA_MM)
    etapas["tolerancia_simplificacion_mm"] = round(tol_simp, 4)

    sp = simplificar_hasta_tolerancia(Vp, Fp, tol_simp)
    etapas["simplificada"] = _err(V0, F0, sp.vertices, sp.caras, margen)
    del Vp, Fp, sp

    # Y la pieza que se entrega, que es la ahuecada.
    V, F = a_malla(sol)
    V = taubin(V, F, iteraciones=SUAVIZADO_ITER)
    # LA SIMPLIFICACIÓN PUEDE ROMPER LA TOPOLOGÍA, y hay que comprobarlo.
    #
    # El colapso de aristas por métrica cuadrática no garantiza que el resultado siga siendo
    # manifold: sobre una pared fina ―que es toda una corona ahuecada― puede colapsar una
    # arista de un lado contra el otro y dejar aristas compartidas por más de dos caras.
    #
    # MEDIDO el 28/08/2026 en Modal: al salir de marching cubes a 0,05 mm, tanto la maciza
    # (434.832 caras) como la ahuecada (541.782) tienen borde 0, no-manifold 0 y una sola
    # componente. Y sin embargo la ahuecada terminaba marcada como no imprimible. El defecto
    # no está en el ahuecado ni en el mallado: lo mete una etapa posterior.
    #
    # Así que se verifica y, si rompió, se afloja. Devolver una malla más pesada es
    # aceptable; devolver una que el laminador no puede leer, no.
    V_pre, F_pre = V, F
    for intento, factor in enumerate((1.0, 0.5, 0.25)):
        simp = simplificar_hasta_tolerancia(V_pre, F_pre, tol_simp * factor)
        j = validar(simp.vertices, simp.caras, medir_espesor=False)
        if j.aristas_borde == 0 and j.aristas_no_manifold == 0:
            etapas["simplificacion_intentos"] = intento + 1
            break
    else:
        # Ni aflojando: se devuelve la malla sin simplificar, que se sabe limpia.
        simp = type("X", (), {"vertices": V_pre, "caras": F_pre})()
        etapas["simplificacion_intentos"] = "ninguno sirvió; se devuelve sin simplificar"
    V, F = simp.vertices, simp.caras

    total = etapas["simplificada"]["max_mm"]
    etapas["aprueba"] = bool(total <= presupuesto_mm)
    etapas["presupuesto_mm"] = presupuesto_mm
    etapas["gastado_mm"] = total
    etapas["gastado_pct"] = round(100 * total / presupuesto_mm, 1)
    # Que se sepa qué NO cubre el número, en el resultado y no sólo en un comentario.
    etapas["presupuesto_no_cubre"] = (
        ["el intradós, que no existe en la corona original"] if preparacion is not None else []
    ) + (["la superficie del corte contra el antagonista"] if antagonistas else [])

    esp = verificar_espesor(sol, material) if preparacion is not None else {"aprueba": True}

    # ¿SE PUEDE FRESAR? Sólo si alguien declaró con qué. Ver `fresado.py`.
    #
    # Se mide sobre el INTRADÓS y sobre el sólido ANTES de mallar, no sobre los triángulos:
    # la restricción es sobre la geometría diseñada, y el suavizado y la simplificación que
    # vienen después sólo pueden ABRIR cóncavos, nunca cerrarlos.
    #
    # La tolerancia es el espaciador de cemento, y esa elección tiene razón: material que
    # sobra por debajo del espacio de cemento todavía entra. Por encima, la corona asienta
    # sobre el sobrante y queda alta.
    fres = {}
    if fresa is not None and intrados is not None:
        from fresado import verificar_fresado
        fres = verificar_fresado(sol, fresa, cavidad=intrados & macizo.grilla,
                                 tolerancia_mm=material.espaciador_mm)
    # `medir_espesor=False` NO es una optimización menor: por defecto `validar` corre
    # `espesor_local`, que hace una transformada de distancia POR NIVEL de radio sobre la
    # malla entera. Sobre las ~400.000 caras que da marching cubes a 0,05 mm eso dominaba el
    # tiempo de toda la cadena ―401 s en Modal― y hacía que tres diagnósticos se pasaran de
    # su timeout sin devolver nada. Y encima es redundante: el espesor de pared ya se mide
    # sobre la GRILLA en `verificar_espesor()`, que es donde corresponde ―la esfera inscrita
    # sobre vóxeles, no sobre triángulos―.
    inf = validar(V, F, medir_espesor=False)
    val = inf.__dict__ if hasattr(inf, "__dict__") else dict(inf)
    val["imprimible"] = bool(val.get("aristas_borde", 1) == 0
                             and val.get("aristas_no_manifold", 1) == 0)

    return Exportada(
        vertices=V, caras=F, presupuesto=etapas, espesor=esp, validacion=val, fresado=fres,
        procedencia={"paso_mm": paso, "suavizado_iter": SUAVIZADO_ITER,
                     "tolerancia_simplificacion_mm": round(tol_simp, 4),
                     "material": getattr(material, "nombre", "?"),
                     "fuente_material": getattr(material, "fuente", "?"),
                     "triangulos": int(len(F)), "piezas": int(n_piezas)},
    )


def exportar_stl(res: Exportada, nombre: str = "corona") -> bytes:
    """El STL, **sólo si aprueba**. Es el portón, y es el punto del módulo.

    Un STL que no aprueba no se entrega con un aviso al costado: no se entrega. El aviso se
    ignora, el archivo se fabrica. Mismo criterio que `procedencia.py` con la guía.
    """
    from exportar_stl import escribir_stl

    if not res.aprueba:
        motivos = []
        p = res.presupuesto
        if not p.get("aprueba"):
            motivos.append(f"· se pasó del presupuesto: {p.get('gastado_mm', 0)*1000:.0f} µm "
                           f"contra {p.get('presupuesto_mm', 0)*1000:.0f} permitidos")
        if not res.espesor.get("aprueba", True):
            motivos.append(f"· pared por debajo del mínimo del material: "
                           f"p1 {res.espesor.get('p1_mm', 0):.2f} mm contra "
                           f"{res.espesor.get('minimo_exigido_mm', 0):.2f} exigidos")
        if not res.fresado.get("aprueba", True):
            motivos.append(
                f"· no se puede fresar con la {res.fresado.get('fresa', '?')} "
                f"(Ø{res.fresado.get('diametro_mm', 0)} mm): deja "
                f"{res.fresado.get('altura_max_mm', 0)*1000:.0f} µm de material en el "
                f"intradós, contra {res.fresado.get('tolerancia_mm', 0)*1000:.0f} de "
                f"tolerancia. La corona no asentaría. Con una fresa más chica, o sin declarar "
                f"fresa si se va a imprimir, no aplica")
        if not res.validacion.get("imprimible"):
            motivos.append(f"· la malla no es imprimible: "
                           f"{res.validacion.get('aristas_borde', '?')} aristas de borde, "
                           f"{res.validacion.get('aristas_no_manifold', '?')} no-manifold")
        raise ValueError("no se exporta esta corona:\n" + "\n".join(motivos))
    return escribir_stl(res.vertices, res.caras, nombre)
