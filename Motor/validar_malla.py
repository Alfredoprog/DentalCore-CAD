"""
¿SE PUEDE IMPRIMIR ESTA FÉRULA?

POR QUÉ. Un modelo de entrada dañado hace fallar la fabricación de la guía. Una malla con
borde libre, con
aristas no-manifold o con paredes más finas de lo que resuelve la impresora sale del laminador
como cualquier otra —o no sale— y el problema aparece con la pieza impresa en la mano, cuando
ya se perdieron horas de máquina y resina. Un planificador de código abierto no comprueba NADA de esto: no hay
`vtkFeatureEdges` ni chequeo de estanqueidad en todo el repo, y sus tests son `pass`.

QUÉ SE COMPRUEBA Y POR QUÉ CADA COSA.

· **Borde libre** — aristas que pertenecen a una sola cara. Una superficie con borde no encierra
  un volumen, así que el laminador no puede decidir qué es adentro y qué es afuera. Es el
  defecto que más seguido rompe una impresión.
· **No-manifold** — aristas compartidas por más de dos caras. La geometría es contradictoria y
  cada laminador la resuelve distinto, o sea que la pieza que sale depende del programa.
· **Componentes** — tiene que ser UNA. Un fragmento suelto se imprime igual, cae en la placa y
  contamina la impresión; y si el fragmento es el que lleva el casquillo, la férula no sirve.
· **Volumen con signo** — negativo significa normales invertidas: el laminador imprime el
  complemento, un bloque macizo con una férula de aire adentro.
· **Caras degeneradas** — área cero. No aportan nada y algunos laminadores se cuelgan con ellas.
· **Espesor de pared** — el clínico. Una pared por debajo de lo que resuelve la impresora sale
  frágil o directamente incompleta, y una férula que se raja durante el fresado es un accidente.

DÓNDE SE INTRODUCE EL DEFECTO. Por eso la validación es por ETAPA y no sólo al final: marching
cubes sobre una máscara que toca el borde del volumen deja borde libre; el suavizado adelgaza
paredes; y la simplificación es la que puede generar no-manifold y autointersecciones. Saber
cuál de las tres lo hizo es la diferencia entre arreglarlo y probar cosas al azar.
"""

#: ⚠ ESTA COMPROBACIÓN TAMBIÉN VIVE EN `dentalcore-dx/ml/validar_malla.py`.
#:
#: Los dos productos pueden divergir en tolerancias y está bien —la guía quirúrgica
#: trabaja a 200 µm y una corona baja de 100— pero **«0 aristas de borde y 0
#: no-manifold» no es criterio de producto: es lo que un laminador puede leer.** Si
#: alguien toca eso, hay otra copia que tiene que enterarse.

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np


#: Pared mínima que se le exige a la férula, en mm.
#:
#: NO es el límite de la impresora —una SLA de escritorio resuelve bastante menos— sino el
#: mínimo estructural: es el material que tiene que aguantar el par de la fresa sin flexar. El
#: parámetro de diseño es `espesor_mm = 3.0` en `guia_quirurgica.py`, así que 1,5 mm es la
#: mitad: por debajo de eso algo se comió la pared y hay que mirar por qué, no seguir.
ESPESOR_MINIMO_MM = 1.5


@dataclass
class Informe:
    triangulos: int
    vertices: int
    aristas_borde: int
    aristas_no_manifold: int
    componentes: int
    caras_degeneradas: int
    volumen_mm3: float
    #: Espesor de pared: percentil bajo y mínimo crudo. `None` si no se midió.
    espesor_p1_mm: float | None = None
    espesor_min_mm: float | None = None
    #: De la auditoría CAM de Apex DentalCraft (`TriMeshData::inspect_cam`, GPL-3.0): aristas que las dos caras recorren
    #: en el MISMO sentido (orientación invertida de un lado: el volumen con signo puede salir bien igual) y aristas
    #: plegadas (las dos caras casi enfrentadas, normales a menos de 15°: una rendija de espesor cero).
    aristas_invertidas: int = 0
    aristas_plegadas: int = 0
    problemas: list[str] = field(default_factory=list)

    @property
    def imprimible(self) -> bool:
        return not self.problemas


def _aristas(caras: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    e = np.sort(np.vstack([caras[:, [0, 1]], caras[:, [1, 2]], caras[:, [2, 0]]]), axis=1)
    return np.unique(e, axis=0, return_counts=True)


def orientacion_y_pliegues(vertices: np.ndarray, caras: np.ndarray) -> tuple[int, int]:
    """(invertidas, plegadas) entre las aristas que comparten exactamente dos caras (Apex, `inspect_cam`)."""
    d = np.vstack([caras[:, [0, 1]], caras[:, [1, 2]], caras[:, [2, 0]]])
    cara = np.tile(np.arange(len(caras)), 3)
    sentido = d[:, 0] < d[:, 1]
    clave = np.sort(d, axis=1)
    _, inv, cuenta = np.unique(clave, axis=0, return_inverse=True, return_counts=True)
    inv = inv.ravel()
    dos = cuenta[inv] == 2
    orden = np.argsort(inv[dos], kind="stable")
    par_s, par_c = sentido[dos][orden].reshape(-1, 2), cara[dos][orden].reshape(-1, 2)
    invertidas = int((par_s[:, 0] == par_s[:, 1]).sum())
    n = np.cross(vertices[caras[:, 1]] - vertices[caras[:, 0]], vertices[caras[:, 2]] - vertices[caras[:, 0]])
    largo = np.linalg.norm(n, axis=1)
    sana = largo > 1e-12
    n = n / np.where(sana, largo, 1)[:, None]
    coseno = (n[par_c[:, 0]] * n[par_c[:, 1]]).sum(1)
    plegadas = int(((coseno < -0.965) & sana[par_c[:, 0]] & sana[par_c[:, 1]]).sum())
    return invertidas, plegadas


def _componentes(caras: np.ndarray, n_vert: int) -> int:
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    e = np.vstack([caras[:, [0, 1]], caras[:, [1, 2]], caras[:, [2, 0]]])
    g = coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), shape=(n_vert, n_vert))
    # Sólo cuentan los vértices que alguna cara usa: los sueltos no son "pedazos" de nada.
    usados = np.unique(caras)
    etq = connected_components(g, directed=False)[1]
    return int(len(np.unique(etq[usados])))


def volumen_con_signo(vertices: np.ndarray, caras: np.ndarray) -> float:
    """Volumen por el teorema de la divergencia. Negativo = normales hacia adentro."""
    a, b, c = vertices[caras[:, 0]], vertices[caras[:, 1]], vertices[caras[:, 2]]
    return float(np.einsum('ij,ij->i', a, np.cross(b, c)).sum() / 6.0)


def espesor_de_pared(vertices: np.ndarray, caras: np.ndarray,
                     muestras: int = 20000, semilla: int = 0):
    """
    Espesor local: desde cada muestra se tira un rayo HACIA ADENTRO y se mide hasta la pared
    opuesta.

    Se informa el percentil 1 además del mínimo crudo, y no por prolijidad estadística: en las
    aristas cóncavas el rayo cruza a la pared de al lado y devuelve un valor chico que no es un
    espesor. El mínimo crudo casi siempre es uno de esos. El percentil sí describe la pared.

    Devuelve `(p1, minimo, puntos_finos)` en mm, o `(None, None, None)` si no se pudo medir.
    """
    import trimesh
    m = trimesh.Trimesh(vertices=vertices, faces=caras, process=False)
    rng = np.random.default_rng(semilla)
    pts, idx = trimesh.sample.sample_surface(m, min(muestras, len(caras) * 3), seed=semilla) \
        if 'seed' in trimesh.sample.sample_surface.__code__.co_varnames \
        else trimesh.sample.sample_surface(m, min(muestras, len(caras) * 3))
    nor = m.face_normals[idx]
    # Se arranca un pelo adentro para no chocar contra la propia cara de origen.
    orig = pts - nor * 1e-4
    pos, ray, _ = m.ray.intersects_location(orig, -nor, multiple_hits=False)
    if len(pos) == 0:
        return None, None, None
    d = np.linalg.norm(pos - orig[ray], axis=1)
    d = d[d > 1e-3]
    if not len(d):
        return None, None, None
    return float(np.percentile(d, 1)), float(d.min()), orig[ray][d.argmin()]


def validar(vertices: np.ndarray, caras: np.ndarray, *, medir_espesor: bool = True,
            espesor_minimo_mm: float = ESPESOR_MINIMO_MM) -> Informe:
    vertices = np.asarray(vertices, float)
    caras = np.asarray(caras, np.int64)

    _, cuenta = _aristas(caras)
    borde = int((cuenta == 1).sum())
    nomani = int((cuenta > 2).sum())

    a, b, c = vertices[caras[:, 0]], vertices[caras[:, 1]], vertices[caras[:, 2]]
    area2 = np.linalg.norm(np.cross(b - a, c - a), axis=1)
    degeneradas = int((area2 < 1e-12).sum())

    vol = volumen_con_signo(vertices, caras)
    comp = _componentes(caras, len(vertices))
    invertidas, plegadas = orientacion_y_pliegues(vertices, caras)

    inf = Informe(triangulos=len(caras), vertices=len(vertices), aristas_borde=borde,
                  aristas_no_manifold=nomani, componentes=comp,
                  caras_degeneradas=degeneradas, volumen_mm3=vol, aristas_invertidas=invertidas,
                  aristas_plegadas=plegadas)

    if borde:
        inf.problemas.append(
            f"{borde} aristas de borde libre: la malla no cierra un volumen y el laminador no "
            f"puede decidir qué es el interior")
    if nomani:
        inf.problemas.append(
            f"{nomani} aristas no-manifold: cada laminador las resuelve distinto, así que la "
            f"pieza impresa depende del programa")
    if comp != 1:
        inf.problemas.append(
            f"{comp} piezas sueltas: sólo una lleva el casquillo, el resto ensucia la placa")
    if vol < 0:
        inf.problemas.append(
            "volumen negativo: las normales apuntan hacia adentro y se imprimiría el "
            "complemento de la férula")
    if degeneradas:
        inf.problemas.append(f"{degeneradas} caras de área cero")
    if invertidas:
        inf.problemas.append(
            f"{invertidas} aristas con las caras de los dos lados orientadas al revés: en esa zona el laminador no sabe "
            f"qué es adentro (el volumen total puede salir bien igual)")
    # las plegadas no bloquean: el laminador las imprime (como pared de espesor cero que no sale); se cuentan para que
    # se vean. La que decide si una rendija nueva es un problema es la medida de su módulo (p. ej. `medir_puente`)

    if medir_espesor and not borde and not nomani:
        p1, mn, _ = espesor_de_pared(vertices, caras)
        inf.espesor_p1_mm, inf.espesor_min_mm = p1, mn
        if p1 is not None and p1 < espesor_minimo_mm:
            inf.problemas.append(
                f"pared de {p1:.2f} mm (percentil 1), por debajo de los {espesor_minimo_mm} mm "
                f"que aguantan el par de la fresa")

    return inf


def texto(inf: Informe, etapa: str = "") -> str:
    cab = f"{etapa}: " if etapa else ""
    esp = (f"  pared p1 {inf.espesor_p1_mm:.2f} mm (mín crudo {inf.espesor_min_mm:.2f})"
           if inf.espesor_p1_mm is not None else "  pared sin medir")
    est = "IMPRIMIBLE" if inf.imprimible else "NO IMPRIMIBLE"
    lineas = [f"{cab}{est}  {inf.triangulos:,} tri  {inf.volumen_mm3:,.0f} mm3  "
              f"borde {inf.aristas_borde}  no-manifold {inf.aristas_no_manifold}  "
              f"piezas {inf.componentes}  invertidas {inf.aristas_invertidas}  plegadas {inf.aristas_plegadas}{esp}"]
    lineas += [f"    - {p}" for p in inf.problemas]
    return "\n".join(lineas)


def espesor_local(mascara: np.ndarray, espaciado, paso_mm: float = 0.25) -> np.ndarray:
    """
    Espesor de pared EXACTO sobre la máscara de vóxeles, sin rayos ni dependencias.

    Es el espesor local de Hildebrand-Rüegsegger, el que se usa en morfometría ósea: el espesor
    en un punto es el diámetro de la mayor esfera que cabe dentro del objeto y lo contiene.

        espesor(q) = 2 · máx { r(p) : |q − p| ≤ r(p) }

    con `r` la transformada de distancia al fondo. Se recorre de mayor a menor radio y se pinta
    lo que todavía no tiene valor, que es la implementación directa de ese máximo.

    ES MEJOR QUE MEDIR CON RAYOS SOBRE LA MALLA, y por una razón concreta: en una arista cóncava
    el rayo cruza a la pared de al lado y devuelve un número chico que no es un espesor. Sobre
    el caso 105 esa diferencia era de casi tres veces. La esfera inscrita no tiene ese problema
    porque es una propiedad del sólido, no de por dónde se disparó.

    La contra es que sólo sirve mientras la pieza siga siendo una máscara — para un STL que
    llega de afuera hay que usar `espesor_de_pared`.
    """
    from scipy import ndimage
    r = ndimage.distance_transform_edt(mascara, sampling=espaciado)
    espesor = np.zeros(mascara.shape, np.float32)
    niveles = np.arange(np.floor(r.max() / paso_mm) * paso_mm, 0, -paso_mm)
    for R in niveles:
        centros = r >= R
        if not centros.any():
            continue
        # Dilatar `centros` por una bola de radio R es quedarse con lo que está a ≤ R de él.
        cerca = ndimage.distance_transform_edt(~centros, sampling=espaciado) <= R
        pintar = cerca & mascara & (espesor == 0)
        espesor[pintar] = 2 * R
    espesor[mascara & (espesor == 0)] = 2 * r[mascara & (espesor == 0)]
    return espesor


def quedarse_con_la_mayor(vertices: np.ndarray, caras: np.ndarray):
    """
    Deja la componente conexa de mayor volumen y devuelve qué se descartó.

    HACE FALTA AUNQUE LA MÁSCARA SEA UNA SOLA PIEZA, y eso no es obvio. Marching cubes corre
    sobre el campo SUAVIZADO, no sobre la máscara: donde la máscara se conecta por un puente de
    un vóxel, la gaussiana baja ese puente por debajo del iso y la superficie se parte en dos.
    Medido en el caso 105: máscara de 1 pieza, malla exportada con 2 — la segunda de 72
    triángulos y 0,581 mm³, una mota de 0,8 mm que se imprime suelta y cae en la placa.

    Devuelve `(vertices, caras, descartado_mm3, piezas)`. El volumen descartado NO se calla:
    una mota de medio mm³ se limpia, pero si lo que se cae es un pedazo de férula, eso es un
    error del plan y hay que verlo, no barrerlo.
    """
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components

    e = np.vstack([caras[:, [0, 1]], caras[:, [1, 2]], caras[:, [2, 0]]])
    g = coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), shape=(len(vertices), len(vertices)))
    n, etq = connected_components(g, directed=False)
    if n <= 1:
        return vertices, caras, 0.0, 1

    de_cara = etq[caras[:, 0]]
    vols = {k: abs(volumen_con_signo(vertices, caras[de_cara == k]))
            for k in np.unique(de_cara)}
    mejor = max(vols, key=vols.get)
    descartado = sum(v for k, v in vols.items() if k != mejor)

    quedan = caras[de_cara == mejor]
    usados = np.unique(quedan)
    remapa = np.full(len(vertices), -1, np.int64)
    remapa[usados] = np.arange(len(usados))
    return vertices[usados], remapa[quedan], float(descartado), int(len(vols))
