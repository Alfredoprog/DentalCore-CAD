import React, { useEffect, useRef, useState } from 'react';
import * as THREE from 'three';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';
import { DRACOLoader } from 'three/examples/jsm/loaders/DRACOLoader.js';
import { RoomEnvironment } from 'three/examples/jsm/environments/RoomEnvironment.js';
import { Line2 } from 'three/examples/jsm/lines/Line2.js';
import { LineGeometry } from 'three/examples/jsm/lines/LineGeometry.js';
import { LineMaterial } from 'three/examples/jsm/lines/LineMaterial.js';
import { LineSegments2 } from 'three/examples/jsm/lines/LineSegments2.js';
import { LineSegmentsGeometry } from 'three/examples/jsm/lines/LineSegmentsGeometry.js';
import { geometria } from '../../geometria/geometria';

/**
 * EL LIENZO DEL CAD: la pieza, y nada más.
 *
 * ═══ POR QUÉ NO SE REUSA `Escena3D` ═══
 *
 * Porque tiene 1.900 líneas y treinta props de planificación de implantes —cortes MPR, tubos
 * guía, mapas de calor de distancia al conducto, recorte cilíndrico—. Nada de eso aplica a
 * diseñar una corona, y arrastrarlo entero para mostrar una pieza sería empezar la pantalla
 * nueva con la deuda de la vieja.
 *
 * Lo que sí se reusa es una decisión ya tomada allá: el decodificador de Draco es WASM y **se
 * sirve local** (`public/draco/`), sin CDN. Un CAD de escritorio no puede depender de que haya
 * internet.
 *
 * ═══ LA ESCENA NO SE RECONSTRUYE AL CAMBIAR DE PASO ═══
 *
 * La primera versión metía todo en un solo efecto que dependía también de qué capas mostrar.
 * Consecuencia: al pasar de «Caso» a «Margen» se tiraba la escena, se volvía a descargar la
 * malla y **se perdía la cámara**. Alguien rota la pieza para mirarle la cara distal, cambia
 * de paso y se le va el encuadre — que es de esas cosas que no se reportan como error pero
 * hacen que una herramienta canse.
 *
 * Peor: como la descarga es asíncrona y el efecto se limpiaba antes de que llegara, a veces el
 * lienzo quedaba **negro** sin ningún error en consola.
 *
 * Ahora la malla depende SÓLO de la URL, y cada capa que se prende y se apaga es su propio
 * efecto sobre la escena que ya existe.
 *
 * ═══ LOS ANCLAJES DEL MARGEN ═══
 *
 * Un clic sobre la malla se convierte en un punto en coordenadas DE LA MALLA, no de la escena.
 * La malla se dibuja corrida `-centro` para que la órbita gire alrededor de ella; devolver las
 * coordenadas de escena movería el margen el centro entero de la pieza, en silencio y sin que
 * nada fallara.
 *
 * Lo que se dibuja es lo que devolvió `linea_margen`: la geodésica sólo la sabe el Motor. Y lo
 * que se marca son los anclajes YA ENGANCHADOS al vértice más cercano, no los clics, porque la
 * curva pasa por los primeros. Si un clic se movió, eso tiene que verse.
 *
 * ═══ LA ILUMINACIÓN NO ES DECORACIÓN ═══
 *
 * Sobre una corona hay que ver la anatomía oclusal: surcos, cúspides, la terminación. Con una
 * luz frontal única todo eso se aplana y la pieza se ve lisa aunque no lo esté. Van tres luces
 * y una envolvente, que es lo que hace que un relieve de décimas de milímetro se lea.
 *
 * ═══ EL CORTE (#14) ═══
 *
 * Lo que desaparece lo recorta la placa de video (planos de recorte de three.js, en el material del escaneo y de la
 * restauración); la LÍNEA de la sección la calcula el núcleo de Rust (`corte.rs`, sobre `clip_by_plane` de Apex),
 * medida contra una esfera en `inspeccion_analitica.rs`. Lo que se mira para juzgar un espesor o un perfil es esa
 * línea, no el borde que deja la placa. El plano se toma DE FRENTE A LA CÁMARA al prenderlo («Alinear a la vista» lo
 * vuelve a tomar) y conserva lo de atrás, que es lo que hay que ver; la caja va alineada a los ejes del escaneo,
 * centrada en el punto de la órbita. Las dos sólo cambian la vista: no tocan ninguna malla ni ninguna medida.
 */

interface Props {
    /** URL del `.drc` de la pieza. */
    url: string;
    /** La curva que devolvió `linea_margen`, en coordenadas de la malla (mm). */
    margen?: number[][] | null;
    /** Dónde quedaron los anclajes DESPUÉS de engancharlos al vértice más cercano. Se
     *  dibujan los enganchados y no los clics: la curva pasa por éstos. */
    anclajes?: number[][] | null;
    /** URL del `.drc` de la restauración, si ya hay. Se dibuja encima del escaneo, en otro
     *  color: hay que poder ver DÓNDE queda respecto del diente, no sólo la pieza. */
    pieza?: string | null;
    /** Las otras coronas de la arcada (varias a la vez): URLs de sus `.drc`. Se ven en su capa, «Otras piezas»; no se
     *  tocan ni se esculpen. */
    otras?: string[] | null;
    /** Índice del anclaje que el Motor no pudo enganchar. Va en rojo. */
    rechazado?: number;
    /** Un clic sobre la malla, en coordenadas de la malla. `null` desactiva el trazado. */
    onClic?: ((p: [number, number, number]) => void) | null;
    /** El clic toca sólo el escaneo, no la restauración (marcar un contacto en el vecino: la corona está pegada). */
    clicSoloEscaneo?: boolean;
    /** Un clic que no toca la malla cae en el plano de frente a la cámara que pasa por este punto (coordenadas de la
     *  malla): para dibujar la curva de un puente por el hueco, donde no hay superficie. `null`: el clic en el vacío no cuenta. */
    clicEnElVacio?: [number, number, number] | null;
    /** La restauración EN MEMORIA (la cáscara que se está esculpiendo). Reemplaza a `pieza` mientras está; cada
     *  cambio de `version` actualiza los vértices en el lugar, sin recargar ni mover la cámara. */
    piezaViva?: { posiciones: Float32Array; indices: Uint32Array; version: number; colores?: Float32Array | null } | null;
    /** Esculpir: apretar sobre la pieza y arrastrar ya no orbita, toca. `p` es el punto de la superficie (para el
     *  pincel) y `q` el punto sobre el plano de frente a la cámara que pasa por donde empezó (para el morph); los dos en
     *  coordenadas de la malla. `null` deja la órbita como siempre. */
    /** Los puntos de «Medir» (coordenadas de la malla): se dibujan unidos, encima de todo. */
    medicion?: number[][] | null;
    /** El esculpido. `teclas`: Shift y Ctrl (o Cmd) al tocar, para invertir la herramienta como en el pincel de cera.
     *  `rueda`: Shift + rueda sobre el lienzo cambia el tamaño del pincel en vez de acercar. */
    onEsculpir?: { tocar: (p: [number, number, number] | null, q: [number, number, number], inicio: boolean, teclas: { shift: boolean; ctrl: boolean }) => void; soltar: () => void; rueda?: (sube: boolean) => void } | null;
    /** Prende el corte de la vista (plano o caja) y sus controles. */
    corte?: boolean;
    /** Se llena con una función que devuelve hacia dónde quedan la derecha y el arriba de la pantalla, en las
     *  direcciones de la malla (la escena sólo está corrida, no girada): para inclinar algo «como se ve». */
    vista?: React.MutableRefObject<(() => { derecha: [number, number, number]; arriba: [number, number, number]; hacia: [number, number, number] }) | null>;
    /** Corre la restauración (o el troquel) este vector, en mm, SÓLO en la vista: para mirarla fuera de su lugar. Los
     *  clics sobre ella siguen devolviendo coordenadas de su malla. */
    despiece?: [number, number, number] | null;
    /** URL del `.drc` de la arcada de enfrente. Sólo se mira: los clics la atraviesan y ninguna medida sale de acá
     *  (el Motor mide contra su propia copia). Se dibuja en las mismas coordenadas que el escaneo. */
    antagonista?: string | null;
    /** La pose del antagonista (4×4 en filas, coordenadas del escaneo) para verlo en un paso del articulador; null =
     *  donde está (céntrica). Sólo la vista. */
    poseAntagonista?: number[] | null;
    /** Dibujar un polígono de selección: cada clic agrega un punto, doble clic lo cierra y devuelve el polígono en pantalla
     *  normalizada (−1..1) con la matriz proyección × vista × mundo de la malla (`Matrix4.elements`). Mover la cámara lo
     *  cancela: el polígono sólo vale para la vista en que se dibujó. */
    poligono?: { onCerrar: (s: { poligono: number[][]; matriz: number[] }) => void; onCancelar: () => void } | null;
    /** Puntos a pintar como «marcado» (coordenadas de la malla): la muestra que devuelve `editar_malla` con `contar`. */
    marcadas?: number[][] | null;
    /** Polígonos cerrados que ya quedaron (los contornos de los troqueles marcados antes que el actual): se dibujan como
     *  línea, en otro color que el que se está marcando. Sólo la vista. */
    contornos?: number[][][] | null;
    /** De qué es cada capa, para la vista «Realista»: la restauración es esmalte salvo que se diga otra cosa (la encía de
     *  un puente es rosa); el antagonista, sólo si se dice (en la prótesis son los dientes montados). Sólo la vista. */
    materiales?: Partial<Record<'antagonista' | 'pieza', Material>>;
    /** Hacia dónde mira la cara oclusal o incisal de la restauración (el `oclusal` de la corona): en la vista Realista el
     *  esmalte se vuelve translúcido hacia ese borde. Sin él, el esmalte es parejo. Sólo la vista. */
    ejeOclusal?: number[] | null;
    /** EL LIENZO DE FONDO (18/12). La vista 3D ocupa la ventana entera, detrás de los paneles, en vez de una tarjeta entre
     *  ellos: el padre pasa a ser la «zona libre» (donde van los controles sobre el modelo) y el dibujo se sale de ella.
     *  Va con la grilla en milímetros. Sólo la pantalla de diseño; el resto sigue con el lienzo en su tarjeta. */
    pantallaCompleta?: boolean;
    /** Dónde queda el centro de la zona libre respecto del centro de la ventana (px, x a la derecha, y hacia abajo): la
     *  cámara corre ahí el centro de la imagen, para que el modelo no quede debajo del panel del paso. */
    centroVista?: [number, number];
}

/** Los pasos de la grilla, en mm. El chico es el más fino que todavía deja 10 px entre líneas; el grande, cinco chicos. */
const PASOS_GRILLA = [0.1, 0.2, 0.5, 1, 2, 5, 10, 20, 50];
const mm = (v: number) => `${String(v).replace('.', ',')} mm`;

type Material = 'esmalte' | 'encia';
/** La vista realista: esmalte con su brillo y un poco de translucidez, encía rosa mate. Valores de apariencia, no
 *  clínicos: ninguna medida depende de esto. */
const REALISTA: Record<Material, THREE.MeshPhysicalMaterialParameters> = {
    esmalte: { color: 0xf3ecdf, roughness: 0.28, metalness: 0, clearcoat: 0.8, clearcoatRoughness: 0.15, sheen: 0.3,
        sheenColor: 0xfff6e8, transmission: 0.08, thickness: 1.5, attenuationColor: 0xf0d9b5, attenuationDistance: 3,
        envMapIntensity: 0.6 },
    encia: { color: 0xd4747e, roughness: 0.42, metalness: 0, clearcoat: 0.4, clearcoatRoughness: 0.3, sheen: 0.6,
        sheenColor: 0xffb3bc, transmission: 0.05, thickness: 2, attenuationColor: 0xb3404f, attenuationDistance: 4,
        envMapIntensity: 0.5 },
};

/** EL COLOR DEL ESMALTE POR GUÍA VITA (clásica), en CIELAB (D65), tal como lo publica Lei y col., «Accelerated artificial
 *  aging and color stability in resin-based cements», Acta Odontol Latinoam 2022;35(1):67, tabla 2, tomado de
 *  Thanathornwong, Suebnukarn y Ouivirach, Comput Methods Programs Biomed 2016;125:88-93. Sólo la vista: la pantalla no
 *  sabe la translucidez ni la capa de cada material, así que es una referencia del tono, no una prueba de color. */
const VITA: Record<string, [number, number, number]> = {
    B1: [59.85, 4.24, 7.34], A1: [63.46, 5.05, 9.11], B2: [61.90, 6.09, 12.55], D2: [59.42, 5.59, 8.59],
    A2: [60.55, 6.99, 12.46], C1: [55.87, 5.15, 8.81], C2: [54.83, 6.87, 13.40], D4: [55.57, 6.18, 14.40],
    D3: [55.65, 7.19, 11.69], A3: [56.16, 7.96, 14.58], B3: [49.28, 7.97, 16.83], 'A3.5': [48.94, 8.49, 15.70],
    B4: [50.02, 8.17, 18.33], C3: [46.29, 6.78, 12.88], A4: [43.05, 8.34, 14.95], C4: [34.92, 7.23, 12.87],
};

/** CIELAB (blanco D65) → sRGB, por CIE 15 e IEC 61966-2-1 (la misma cuenta de cualquier colorímetro). */
function labASrgb([L, a, b]: [number, number, number]): THREE.Color {
    const fy = (L + 16) / 116, fx = fy + a / 500, fz = fy - b / 200;
    const inv = (t: number) => (t ** 3 > 216 / 24389 ? t ** 3 : (116 * t - 16) / (24389 / 27));
    const [X, Y, Z] = [0.95047 * inv(fx), inv(fy), 1.08883 * inv(fz)];
    const r = 3.2404542 * X - 1.5371385 * Y - 0.4985314 * Z;
    const g = -0.9692660 * X + 1.8760108 * Y + 0.0415560 * Z;
    const bl = 0.0556434 * X - 0.2040259 * Y + 1.0572252 * Z;
    // three.js trabaja en lineal: se le da el RGB lineal y él lo pasa a la pantalla
    return new THREE.Color(...[r, g, bl].map((v) => Math.min(1, Math.max(0, v))) as [number, number, number]);
}

/** EL BORDE INCISAL TRANSLÚCIDO. El esmalte del último quinto hacia la cara oclusal o incisal (el borde de un anterior, las puntas de cúspide de un posterior) pierde dentina debajo y se
 *  ve gris azulado: el color de cada vértice va del tono del esmalte a ése según su altura a lo largo del eje, y el
 *  material multiplica (color blanco + colores por vértice). Valores de apariencia: ninguna medida depende de esto. */
const TONO_INCISAL = new THREE.Color(0xc4ccd6);
function bordeTranslucido(o: THREE.Mesh, fisico: THREE.MeshPhysicalMaterial, eje: number[]) {
    const pos = o.geometry.getAttribute('position');
    if (!pos) return;
    const e = new THREE.Vector3(eje[0], eje[1], eje[2]).normalize();
    const v = new THREE.Vector3();
    const h = new Float32Array(pos.count);
    let lo = Infinity, hi = -Infinity;
    for (let i = 0; i < pos.count; i++) {
        h[i] = v.fromBufferAttribute(pos, i).dot(e);
        lo = Math.min(lo, h[i]); hi = Math.max(hi, h[i]);
    }
    const base = fisico.color.clone();
    const c = new THREE.Color();
    const col = new Float32Array(pos.count * 3);
    for (let i = 0; i < pos.count; i++) {
        const t = hi > lo ? (h[i] - lo) / (hi - lo) : 0;
        c.copy(base).lerp(TONO_INCISAL, 0.4 * THREE.MathUtils.smoothstep(t, 0.78, 1));
        col.set([c.r, c.g, c.b], 3 * i);
    }
    o.geometry.setAttribute('color', new THREE.BufferAttribute(col, 3));
    fisico.color.set(0xffffff);
    fisico.vertexColors = true;
}

/** Lo que se ve de cada capa. Sólo la vista: ninguna medida depende de esto. */
type Capa = 'escaneo' | 'antagonista' | 'pieza' | 'otras';
const CAPAS: { k: Capa; etiqueta: string; color: string }[] = [
    { k: 'escaneo', etiqueta: 'Preparación', color: '#f4e7d2' },
    { k: 'antagonista', etiqueta: 'Antagonista', color: '#a5b4cb' },
    { k: 'pieza', etiqueta: 'Restauración', color: '#7dd3fc' },
    { k: 'otras', etiqueta: 'Otras piezas', color: '#c4b5fd' },
];

/** El color del escaneo llega en sRGB (como lo guardó el escáner) y three.js mezcla en lineal: sin pasarlo se ve lavado.
 *  Devuelve si la malla trae color. */
function colorALineal(geo: THREE.BufferGeometry): boolean {
    const a = geo.getAttribute('color');
    if (!a) return false;
    const c = new THREE.Color();
    for (let i = 0; i < a.count; i++) {
        c.setRGB(a.getX(i), a.getY(i), a.getZ(i), THREE.SRGBColorSpace);
        a.setXYZ(i, c.r, c.g, c.b);
    }
    a.needsUpdate = true;
    return true;
}

type ModoCorte = { tipo: 'plano'; desplazamiento: number; invertir: boolean; vista: number } | { tipo: 'caja'; lado: number };

interface Mundo {
    escena: THREE.Scene;
    camara: THREE.PerspectiveCamera;
    orbita: OrbitControls;
    malla: THREE.Mesh | null;
    pieza: THREE.Mesh | null;
    otras: THREE.Group;
    antagonista: THREE.Mesh | null;
    margen: Line2 | null;
    anclajes: THREE.Group | null;
    medicion: THREE.Group | null;
    marcadas: THREE.Points | null;
    contornos: LineSegments2 | null;
    /** Los planos de recorte vigentes (vacío = sin corte). Se reemplaza el arreglo entero al cambiar: el bucle compara
     *  identidad para saber cuándo recompilar los materiales. */
    planos: THREE.Plane[];
    /** La normal del plano de corte, tomada de la cámara al prenderlo (coordenadas de escena). */
    normalCorte: THREE.Vector3 | null;
    seccion: THREE.Group | null;
    /** El centro de la esfera envolvente. La malla se dibuja corrida `-centro`, así que todo
     *  lo que viaje al Motor y vuelva hay que correrlo de vuelta. */
    centro: THREE.Vector3;
    /** Radio envolvente: da la escala de las bolitas de anclaje. Con un tamaño fijo, sobre
     *  una arcada son puntos invisibles y sobre un incisivo tapan la pieza. */
    radio: number;
}

export const LienzoCAD: React.FC<Props> = ({
    url, pieza, otras, margen, anclajes, rechazado, onClic, clicSoloEscaneo, clicEnElVacio, piezaViva, onEsculpir, medicion, corte, vista, despiece, antagonista, poseAntagonista, poligono, marcadas, contornos, materiales, ejeOclusal, pantallaCompleta, centroVista,
}) => {
    const soloEscaneo = useRef(clicSoloEscaneo);
    soloEscaneo.current = clicSoloEscaneo;
    const vacio = useRef(clicEnElVacio);
    vacio.current = clicEnElVacio;
    const corrimiento = useRef(despiece);
    corrimiento.current = despiece;
    const [modoCorte, setModoCorte] = useState<ModoCorte>({ tipo: 'plano', desplazamiento: 0, invertir: false, vista: 0 });
    // Cuenta las mallas que terminaron de llegar: la sección se pide sobre lo que hay, y si el corte ya estaba prendido
    // cuando llegó el escaneo o la restauración, sin esto la línea no aparecía hasta mover el control.
    const [llegadas, setLlegadas] = useState(0);
    // el antagonista entra a media opacidad: tapado del todo no deja ver la cara oclusal que se está diseñando
    const [capas, setCapas] = useState<Record<Capa, { ver: boolean; opacidad: number }>>({
        escaneo: { ver: true, opacidad: 1 }, antagonista: { ver: true, opacidad: 0.45 }, pieza: { ver: true, opacidad: 0.92 },
        otras: { ver: true, opacidad: 0.75 },
    });
    const [verCapas, setVerCapas] = useState(false);
    // el color que trajo el escáner (si trajo): sólo la vista
    const [colorEscaneo, setColorEscaneo] = useState(true);
    // cómo se sombrea (#13 de Apex): suave; facetas (cada triángulo plano: se ve el triangulado y dónde el escaneo es ralo);
    // malla (las aristas encima, compartiendo la geometría: no se copia nada). Sólo la vista
    const [sombreado, setSombreado] = useState<'suave' | 'facetas' | 'malla' | 'realista'>('suave');
    const [vita, setVita] = useState<string>('');
    const [hayColor, setHayColor] = useState(false);
    const esculpir = useRef(onEsculpir);
    esculpir.current = onEsculpir;
    // El manejador se lee de una referencia y no se cierra sobre él: el efecto de la escena
    // corre UNA vez, y capturar la función de ese primer render dejaría los clics llamando
    // para siempre al estado viejo.
    const clic = useRef(onClic);
    clic.current = onClic;
    const poli = useRef(poligono);
    poli.current = poligono;
    // el polígono en dibujo: en píxeles del lienzo (para dibujarlo) y en pantalla normalizada (para el Motor)
    const [poliPx, setPoliPx] = useState<{ puntos: [number, number][]; cerrado: boolean }>({ puntos: [], cerrado: false });
    const poliNdc = useRef<[number, number][]>([]);
    useEffect(() => { if (!poligono) { poliNdc.current = []; setPoliPx({ puntos: [], cerrado: false }); } }, [!!poligono]); // eslint-disable-line react-hooks/exhaustive-deps
    // lo marcado desapareció (se actuó sobre la selección, o se limpió): el polígono cerrado ya no vale
    useEffect(() => { if (!marcadas) setPoliPx((v) => (v.cerrado ? { puntos: [], cerrado: false } : v)); }, [marcadas]);
    // El tamaño del lienzo en píxeles. `Line2` lo necesita para dibujar el grosor, y la
    // capa del margen puede montarse antes o después de la primera medición.
    const cajaDelLienzo = useRef<[number, number]>([1, 1]);

    const caja = useRef<HTMLDivElement>(null);
    const grilla = useRef<HTMLDivElement>(null);
    const leyenda = useRef<HTMLSpanElement>(null);
    const centro = useRef<[number, number]>(centroVista ?? [0, 0]);
    const reencuadrar = useRef<() => void>(() => {});
    const mundo = useRef<Mundo | null>(null);
    useEffect(() => {
        const [x, y] = centroVista ?? [0, 0];
        if (x === centro.current[0] && y === centro.current[1]) return;
        centro.current = [x, y];
        reencuadrar.current();
    }, [centroVista?.[0], centroVista?.[1]]); // eslint-disable-line react-hooks/exhaustive-deps
    useEffect(() => {
        if (!vista) return;
        vista.current = () => {
            const c = mundo.current?.camara;
            if (!c) return { derecha: [1, 0, 0], arriba: [0, 1, 0], hacia: [0, 0, 1] };
            c.updateMatrixWorld();
            const d = new THREE.Vector3().setFromMatrixColumn(c.matrixWorld, 0).normalize();
            const u = new THREE.Vector3().setFromMatrixColumn(c.matrixWorld, 1).normalize();
            const h = new THREE.Vector3().setFromMatrixColumn(c.matrixWorld, 2).normalize();
            return { derecha: [d.x, d.y, d.z], arriba: [u.x, u.y, u.z], hacia: [h.x, h.y, h.z] };
        };
        return () => { vista.current = null; };
    }, [vista]);

    // ── la escena, una sola vez ───────────────────────────────────────────────────────────
    useEffect(() => {
        const cont = caja.current;
        if (!cont) return;

        const escena = new THREE.Scene();
        const camara = new THREE.PerspectiveCamera(40, 1, 0.1, 500);
        // ARRIBA ES +Z, y no es un detalle: la biblioteca de coronas está orientada con la cara
        // OCLUSAL en +Z —quedó establecido midiéndolo, renderizando las 14 piezas— y three.js
        // asume +Y. Con el «arriba» equivocado la órbita se siente rolada.
        camara.up.set(0, 0, 1);

        const render = new THREE.WebGLRenderer({ antialias: true, alpha: true });
        render.localClippingEnabled = true;
        render.setPixelRatio(Math.min(window.devicePixelRatio, 2));
        // `block` y no `inline`: un canvas en línea deja el hueco de la línea base debajo y la
        // caja crece unos píxeles en cada medición.
        render.domElement.style.display = 'block';
        cont.appendChild(render.domElement);

        // 08/12: fondo claro de estudio. Con el cielo/suelo de antes (pensados para el fondo negro) el yeso se veía gris
        // sucio sobre el blanco: suelo más claro y frontal más fuerte.
        escena.add(new THREE.HemisphereLight(0xffffff, 0x8a9bbd, 1.35));
        for (const [x, y, z, i] of [[1, 1, 1, 0.7], [-1, 0.4, 0.6, 0.35], [0, -1, -0.5, 0.2]]) {
            const l = new THREE.DirectionalLight(0xffffff, i);
            l.position.set(x, y, z);
            escena.add(l);
        }
        // LA LUZ QUE VIAJA CON LA CÁMARA. Las tres de arriba están fijas en el mundo y hacen
        // legible el relieve, pero SÓLO desde el lado que iluminan: con una corona no se veía,
        // porque una corona se mira desde arriba y ahí queda. Con una arcada entera del
        // paciente, mirarle la cara lingual o la basal dejaba la malla **negra** — y una
        // pantalla negra sin error en consola se lee como que la carga falló.
        //
        // Se agrega una luz hija de la cámara: lo que uno esté mirando siempre está iluminado.
        // La cámara va a la escena porque una luz sólo actualiza su posición si su padre está
        // en el grafo, y sin eso la luz se queda en el origen y no hace nada.
        const frontal = new THREE.DirectionalLight(0xffffff, 0.85);
        frontal.position.set(0, 0, 1);
        camara.add(frontal);
        escena.add(camara);

        const orbita = new OrbitControls(camara, render.domElement);
        orbita.enableDamping = true;
        mundo.current = {
            escena, camara, orbita, malla: null, pieza: null, otras: new THREE.Group(), antagonista: null, margen: null, anclajes: null, medicion: null, marcadas: null, contornos: null,
            planos: [], normalCorte: null, seccion: null, centro: new THREE.Vector3(), radio: 10,
        };
        escena.add(mundo.current.otras);
        // Sólo en desarrollo: el guion que graba los videos del tour (`scripts/grabar_tour.mjs`) mueve la cámara y proyecta
        // puntos del banco a la pantalla. En el build de producción `import.meta.env.DEV` es false y esto desaparece.
        if (import.meta.env.DEV) Object.assign(window, { __lienzoCAD: mundo, __THREE: THREE });

        // ── PONER UN ANCLAJE ───────────────────────────────────────────────────────────
        //
        // En `pointerup` y NO en `click`, y comparando contra dónde empezó el gesto: orbitar
        // termina en un `click` sobre el canvas, así que rotar la pieza dejaba un anclaje
        // suelto en cada giro. Cuatro píxeles es el margen de un clic con pulso normal.
        let desde: [number, number] | null = null;
        // Con el corte prendido, un rayo no puede tocar lo que el corte esconde: el clic iría a parar a una cara que no se
        // ve (el margen anclado del otro lado del diente, una medida contra la pared recortada).
        const visible = (g: THREE.Intersection) => (mundo.current?.planos ?? []).every((p) => p.distanceToPoint(g.point) >= 0);
        // ── ESCULPIR: el gesto empieza SOBRE la pieza; si empieza afuera, orbita como siempre ─────────────────────
        let plano: THREE.Plane | null = null;
        const rayoDe = (e: PointerEvent) => {
            const c = render.domElement.getBoundingClientRect();
            const r = new THREE.Raycaster();
            r.setFromCamera(new THREE.Vector2(((e.clientX - c.left) / c.width) * 2 - 1, -((e.clientY - c.top) / c.height) * 2 + 1), camara);
            return r;
        };
        const tocar = (e: PointerEvent, inicio: boolean) => {
            const w = mundo.current;
            const es = esculpir.current;
            if (!w?.pieza || !w.pieza.visible || !es) return false;
            const r = rayoDe(e);
            const g = r.intersectObject(w.pieza, false).find(visible);
            if (inicio) {
                if (!g) return false;
                plano = new THREE.Plane().setFromNormalAndCoplanarPoint(camara.getWorldDirection(new THREE.Vector3()), g.point);
            }
            if (!plano) return false;
            const q = r.ray.intersectPlane(plano, new THREE.Vector3());
            if (!q) return true;
            const a = (v: THREE.Vector3) => { const x = v.clone().add(w.centro); return [x.x, x.y, x.z] as [number, number, number]; };
            es.tocar(g ? a(g.point) : null, a(q), inicio, { shift: e.shiftKey, ctrl: e.ctrlKey || e.metaKey });
            return true;
        };
        const moverEsculpir = (e: PointerEvent) => { if (plano) tocar(e, false); };
        const abajo = (e: PointerEvent) => {
            desde = [e.clientX, e.clientY];
            if (esculpir.current && e.button === 0 && tocar(e, true)) {
                orbita.enabled = false;
                render.domElement.setPointerCapture(e.pointerId);
            }
        };
        const arriba = (e: PointerEvent) => {
            if (plano) {
                plano = null;
                orbita.enabled = true;
                desde = null;
                esculpir.current?.soltar();
                return;
            }
            const w = mundo.current;
            const d0 = desde;
            desde = null;
            if (poli.current && w?.malla && d0 && Math.hypot(e.clientX - d0[0], e.clientY - d0[1]) <= 4) {
                const c = render.domElement.getBoundingClientRect();
                const px: [number, number] = [e.clientX - c.left, e.clientY - c.top];
                setPoliPx((v) => {
                    // un polígono cerrado se reemplaza al empezar otro
                    const base = v.cerrado ? [] : v.puntos;
                    if (v.cerrado) poliNdc.current = [];
                    poliNdc.current.push([(px[0] / c.width) * 2 - 1, -(px[1] / c.height) * 2 + 1]);
                    return { puntos: [...base, px], cerrado: false };
                });
                return;
            }
            if (!w || !w.malla || !clic.current || !d0) return;
            if (Math.hypot(e.clientX - d0[0], e.clientY - d0[1]) > 4) return;
            const c = render.domElement.getBoundingClientRect();
            const rayo = new THREE.Raycaster();
            rayo.setFromCamera(new THREE.Vector2(
                ((e.clientX - c.left) / c.width) * 2 - 1,
                -((e.clientY - c.top) / c.height) * 2 + 1,
            ), w.camara);
            // la restauración también se toca (para medir sobre ella); en «Margen» no hay restauración dibujada
            // lo apagado en «Capas» no se toca: un rayo de three.js no mira `visible`
            const blancos = (w.pieza && !soloEscaneo.current ? [w.pieza, w.malla] : [w.malla]).filter((o) => o.visible);
            const golpe = rayo.intersectObjects(blancos, false).find(visible);
            if (!golpe && vacio.current) {
                const apoyo = new THREE.Vector3(...vacio.current).add(w.malla.position);
                const plano = new THREE.Plane().setFromNormalAndCoplanarPoint(w.camara.getWorldDirection(new THREE.Vector3()), apoyo);
                const q = rayo.ray.intersectPlane(plano, new THREE.Vector3());
                if (q) clic.current(q.sub(w.malla.position).toArray() as [number, number, number]);
                return;
            }
            if (!golpe) return;
            // De coordenadas de escena a coordenadas de la malla: el Motor trabaja en las de
            // la malla, que son las del escaneo. Devolver las de escena movería el margen el
            // centro entero de la pieza, en silencio.
            // (restando la posición del objeto tocado y no sólo el centro: la pieza puede estar corrida por el despiece)
            const p = golpe.point.clone().sub(golpe.object.position);
            clic.current([p.x, p.y, p.z]);
        };
        // doble clic cierra el polígono (los dos clics del doble ya agregaron el mismo punto dos veces: sobra uno)
        const doble = () => {
            const w = mundo.current;
            if (!poli.current || !w?.malla) return;
            const ndc = poliNdc.current;
            if (ndc.length >= 2 && Math.hypot(ndc.at(-1)![0] - ndc.at(-2)![0], ndc.at(-1)![1] - ndc.at(-2)![1]) < 1e-3) ndc.pop();
            if (ndc.length < 3) return;
            setPoliPx((v) => ({ puntos: v.puntos.slice(0, ndc.length), cerrado: true }));
            camara.updateMatrixWorld();
            const M = new THREE.Matrix4().multiplyMatrices(camara.projectionMatrix, camara.matrixWorldInverse).multiply(w.malla.matrixWorld);
            poli.current.onCerrar({ poligono: ndc.map((p) => [...p]), matriz: [...M.elements] });
        };
        render.domElement.addEventListener('dblclick', doble);
        // la cámara se movió: el polígono era de la vista anterior
        orbita.addEventListener('change', () => {
            if (!poliNdc.current.length) return;
            poliNdc.current = [];
            setPoliPx({ puntos: [], cerrado: false });
            poli.current?.onCancelar();
        });
        render.domElement.addEventListener('pointerdown', abajo);
        render.domElement.addEventListener('pointerup', arriba);
        render.domElement.addEventListener('pointermove', moverEsculpir);
        // Shift + rueda, esculpiendo: el tamaño del pincel (como en los CAD de laboratorio), no el zoom. En el
        // contenedor y en captura, para llegar antes que la órbita, que escucha en el lienzo
        const rueda = (e: WheelEvent) => {
            const r = esculpir.current?.rueda;
            if (!r || !e.shiftKey) return;
            e.preventDefault();
            e.stopPropagation();
            // con Shift, algunos sistemas mandan la rueda como desplazamiento horizontal
            const d = e.deltaY || e.deltaX;
            if (d) r(d < 0);
        };
        cont.addEventListener('wheel', rueda, { capture: true, passive: false });

        const medir = () => {
            const { clientWidth: w, clientHeight: h } = cont;
            if (!w || !h) return;
            camara.aspect = w / h;
            // el centro de la imagen, corrido al de la zona libre: con x > 0 la ventana de render se va a la derecha y
            // lo dibujado se corre a la izquierda, por eso va con el signo cambiado. El rayo del clic y la proyección
            // de puntos usan la misma matriz, así que siguen cayendo donde se ve.
            const [dx, dy] = centro.current;
            if (dx || dy) camara.setViewOffset(w, h, -dx, -dy, w, h); else camara.clearViewOffset();
            camara.updateProjectionMatrix();
            // El tercer argumento por defecto (true) es el que ACTUALIZA EL ESTILO del canvas.
            // Con `false` se dibuja al tamaño correcto en píxeles pero se muestra al de sus
            // atributos: se ve una esquina de un render bien encuadrado, que parece un problema
            // de cámara y no lo es.
            render.setSize(w, h);
            cajaDelLienzo.current = [w, h];
            mundo.current?.margen?.material.resolution.set(w, h);
            mundo.current?.contornos?.material.resolution.set(w, h);
            mundo.current?.seccion?.children.forEach((l) => (l as LineSegments2).material.resolution.set(w, h));
        };
        medir();
        const ro = new ResizeObserver(() => { medir(); escalaPrevia = 0; });
        ro.observe(cont);

        // LA GRILLA EN MILÍMETROS. En pantalla, no en la escena: no gira con el modelo, pero cada cuadro mide lo que
        // dice — los milímetros a la distancia del centro de giro, que es donde está lo que se mira (en perspectiva,
        // lo de adelante se ve algo más grande). Se toca el estilo a mano y sólo cuando cambia: es por cuadro.
        let escalaPrevia = 0;
        reencuadrar.current = () => { medir(); escalaPrevia = 0; };
        const dibujarGrilla = () => {
            const g = grilla.current;
            if (!g) return;
            const h = cont.clientHeight;
            const d = camara.position.distanceTo(orbita.target);
            if (!h || !d) return;
            const pxMm = (h * camara.zoom) / (2 * d * Math.tan(THREE.MathUtils.degToRad(camara.fov / 2)));
            if (Math.abs(pxMm - escalaPrevia) < escalaPrevia * 0.002) return;
            escalaPrevia = pxMm;
            const chico = PASOS_GRILLA.find((p) => p * pxMm >= 10) ?? PASOS_GRILLA[PASOS_GRILLA.length - 1];
            const a = chico * pxMm, b = 5 * a;
            const [dx, dy] = centro.current;
            const x = cont.clientWidth / 2 + dx, y = h / 2 + dy;
            g.style.backgroundSize = `${b}px ${b}px, ${b}px ${b}px, ${a}px ${a}px, ${a}px ${a}px`;
            g.style.backgroundPosition = `${x}px ${y}px`;
            if (leyenda.current) leyenda.current.textContent = `cuadro ${mm(chico)} · línea fuerte ${mm(5 * chico)}`;
        };

        let cuadro = 0;
        const bucle = () => {
            cuadro = requestAnimationFrame(bucle);
            orbita.update();
            if (pantallaCompleta) dibujarGrilla();
            const w = mundo.current;
            if (w) for (const o of [w.malla, w.pieza, w.antagonista, ...(w.otras.children as THREE.Mesh[])]) {
                const mat = o?.material as THREE.Material | undefined;
                if (mat && mat.clippingPlanes !== w.planos) { mat.clippingPlanes = w.planos; mat.needsUpdate = true; }
            }
            render.render(escena, camara);
        };
        bucle();

        return () => {
            cancelAnimationFrame(cuadro);
            render.domElement.removeEventListener('pointerdown', abajo);
            render.domElement.removeEventListener('pointerup', arriba);
            render.domElement.removeEventListener('pointermove', moverEsculpir);
            cont.removeEventListener('wheel', rueda, { capture: true });
            render.domElement.removeEventListener('dblclick', doble);
            ro.disconnect();
            orbita.dispose();
            render.dispose();
            cont.removeChild(render.domElement);
            mundo.current = null;
        };
    }, []);

    // ── la malla: depende SÓLO de la url ──────────────────────────────────────────────────
    useEffect(() => {
        const m = mundo.current;
        if (!m) return;
        let vivo = true;
        const cargador = new DRACOLoader();
        cargador.setDecoderPath('/draco/');

        cargador.load(url, (geo) => {
            if (!vivo || !mundo.current) return;
            geo.computeVertexNormals();
            const conColor = colorALineal(geo);
            setHayColor((h) => h || conColor);
            geo.computeBoundingSphere();
            let r = geo.boundingSphere?.radius ?? 10;
            let c = geo.boundingSphere?.center ?? new THREE.Vector3();
            // LA MISMA MALLA EDITADA (borrar un pedazo, cerrar un agujero) no reencuadra: se queda la cámara y el centro de
            // antes, si no cada edición tira la vista que se estaba usando. Se reconoce por la esfera envolvente parecida.
            const previa = m.radio > 0 && m.malla === null && m.centro.lengthSq() > 0
                && c.distanceTo(m.centro) < 0.2 * m.radio && Math.abs(r / m.radio - 1) < 0.2;
            if (previa) { c = m.centro.clone(); r = m.radio; }

            const malla = new THREE.Mesh(geo, new THREE.MeshStandardMaterial({
                // 08/12: sobre el fondo claro el marfil de antes se leía gris; un tono yeso cálido con un poco de
                // emisión levanta las sombras sin aplanar el relieve.
                color: 0xf4e7d2, roughness: 0.5, metalness: 0.02, emissive: 0x3a2c18, emissiveIntensity: 0.22,
                // DE LOS DOS LADOS, y no es para tapar una malla mal orientada.
                //
                // Un escaneo intraoral es una superficie ABIERTA: `validar_malla` le cuenta 15
                // bordes a una arcada cruda. Una superficie abierta dibujada de un solo lado se
                // vuelve invisible en cuanto uno la mira desde el otro, y lo que se ve detrás
                // es el fondo — o sea, NEGRO. Pasó exactamente eso al abrir la primera arcada
                // del paciente: la corona de biblioteca es cerrada y nunca lo mostró.
                //
                // Una malla negra sin nada en consola se lee como que la carga falló, y manda
                // a buscar el problema al Motor, que es donde no está.
                side: THREE.DoubleSide,
            }));
            malla.position.sub(c);
            m.escena.add(malla);
            m.malla = malla;
            m.centro = c.clone();
            m.radio = r;
            if (previa) { setLlegadas((n) => n + 1); return; }

            // El encuadre sale del CAMPO DE VISIÓN, no de un factor a ojo: para que una esfera
            // de radio r entre entera, la cámara va a r / sen(fov/2). Con un factor inventado la
            // pieza se sale del cuadro en cuanto cambia de tamaño, y la biblioteca va de un
            // incisivo a un molar.
            const dist = (r / Math.sin((m.camara.fov * Math.PI) / 360)) * 1.25;
            m.camara.position.set(0, -dist * 0.75, dist * 0.66);
            m.camara.near = Math.max(dist / 100, 0.01);
            m.camara.far = dist * 10;
            m.camara.updateProjectionMatrix();
            m.orbita.target.set(0, 0, 0);
            m.orbita.update();
            // la cámara se reencuadró: el plano de corte se vuelve a tomar de frente a ella
            m.normalCorte = null;
            setLlegadas((n) => n + 1);
        });

        return () => {
            vivo = false;
            cargador.dispose();
            const w = mundo.current;
            if (w?.malla) {
                w.escena.remove(w.malla);
                w.malla.geometry.dispose();
                (w.malla.material as THREE.Material).dispose();
                w.malla = null;
            }
        };
    }, [url]);

    // ── la restauración: su propia capa, para que aparezca y desaparezca sin recargar el
    //    escaneo ni perder la cámara ────────────────────────────────────────────────────
    useEffect(() => {
        const m = mundo.current;
        if (!m) return;
        let vivo = true;
        const quitar = () => {
            const w = mundo.current;
            if (!w?.pieza) return;
            w.escena.remove(w.pieza);
            w.pieza.geometry.dispose();
            (w.pieza.material as THREE.Material).dispose();
            w.pieza = null;
        };
        quitar();
        if (!pieza || piezaViva) return () => { vivo = false; };
        const cargador = new DRACOLoader();
        cargador.setDecoderPath('/draco/');
        cargador.load(pieza, (geo) => {
            const w = mundo.current;
            if (!vivo || !w) return;
            geo.computeVertexNormals();
            const malla = new THREE.Mesh(geo, new THREE.MeshStandardMaterial({
                // Cálido y NO del color del diente: lo que hay que poder ver de un vistazo es
                // dónde termina la restauración y empieza el escaneo. Con los dos del mismo
                // marfil, una corona sobreextendida se ve igual que una que cierra.
                color: 0x7dd3fc, roughness: 0.3, metalness: 0.1,
                transparent: true, opacity: 0.92,
            }));
            malla.position.sub(w.centro);
            if (corrimiento.current) malla.position.add(new THREE.Vector3(...corrimiento.current));
            w.escena.add(malla);
            w.pieza = malla;
            setLlegadas((n) => n + 1);
        });
        return () => { vivo = false; cargador.dispose(); quitar(); };
    }, [pieza, url, !!piezaViva]); // eslint-disable-line react-hooks/exhaustive-deps

    // ── las otras coronas de la arcada: se cargan juntas, en un grupo corrido como el escaneo ───────────────────────
    const otrasClave = (otras ?? []).join('|');
    useEffect(() => {
        const w = mundo.current;
        if (!w) return;
        let vivo = true;
        const quitar = () => {
            for (const o of [...w.otras.children] as THREE.Mesh[]) {
                w.otras.remove(o);
                o.geometry.dispose();
                (o.material as THREE.Material).dispose();
            }
        };
        quitar();
        const cargador = new DRACOLoader();
        cargador.setDecoderPath('/draco/');
        for (const u of otras ?? []) {
            cargador.load(u, (geo) => {
                if (!vivo) return;
                geo.computeVertexNormals();
                // lila: ni el diente ni la restauración que se está diseñando
                w.otras.add(new THREE.Mesh(geo, new THREE.MeshStandardMaterial({ color: 0xc4b5fd, roughness: 0.35, metalness: 0.05 })));
                setLlegadas((n) => n + 1);
            });
        }
        return () => { vivo = false; cargador.dispose(); quitar(); };
    }, [otrasClave, url]); // eslint-disable-line react-hooks/exhaustive-deps

    useEffect(() => {
        const w = mundo.current;
        if (!w?.pieza) return;
        w.pieza.position.copy(w.centro).multiplyScalar(-1);
        if (despiece) w.pieza.position.add(new THREE.Vector3(...despiece));
    }, [despiece?.[0], despiece?.[1], despiece?.[2], llegadas]); // eslint-disable-line react-hooks/exhaustive-deps

    // ── la restauración en memoria: se actualiza EN EL LUGAR mientras se esculpe ─────────────────────────────────
    useEffect(() => {
        const w = mundo.current;
        if (!w || !piezaViva) return;
        const geo = w.pieza?.geometry;
        if (w.pieza && geo && geo.getIndex()?.count === piezaViva.indices.length
            && geo.getAttribute('position').count * 3 === piezaViva.posiciones.length) {
            (geo.getAttribute('position') as THREE.BufferAttribute).copyArray(piezaViva.posiciones).needsUpdate = true;
        } else {
            if (w.pieza) { w.escena.remove(w.pieza); w.pieza.geometry.dispose(); (w.pieza.material as THREE.Material).dispose(); }
            const g = new THREE.BufferGeometry();
            g.setAttribute('position', new THREE.BufferAttribute(new Float32Array(piezaViva.posiciones), 3));
            g.setIndex(new THREE.BufferAttribute(new Uint32Array(piezaViva.indices), 1));
            const malla = new THREE.Mesh(g, new THREE.MeshStandardMaterial({ color: 0x7dd3fc, roughness: 0.3, metalness: 0.1 }));
            malla.position.copy(w.centro).multiplyScalar(-1);
            w.escena.add(malla);
            w.pieza = malla;
        }
        // el mapa de inspección: un color por vértice (RGB 0–1), o el color de la pieza si no hay
        const g = w.pieza!.geometry, mat = w.pieza!.material as THREE.MeshStandardMaterial;
        if (piezaViva.colores && piezaViva.colores.length === piezaViva.posiciones.length) {
            g.setAttribute('color', new THREE.BufferAttribute(piezaViva.colores, 3));
            mat.vertexColors = true; mat.color.set(0xffffff);
        } else if (mat.vertexColors) {
            g.deleteAttribute('color');
            mat.vertexColors = false; mat.color.set(0x7dd3fc);
        }
        mat.needsUpdate = true;
        g.computeVertexNormals();
        g.computeBoundingSphere();
    }, [piezaViva]);

    // ── el antagonista: sólo para mirar, en las coordenadas del escaneo ─────────────────────────────────────────────
    useEffect(() => {
        const m = mundo.current;
        if (!m || !antagonista) return;
        let vivo = true;
        const cargador = new DRACOLoader();
        cargador.setDecoderPath('/draco/');
        cargador.load(antagonista, (geo) => {
            const w = mundo.current;
            if (!vivo || !w) return;
            geo.computeVertexNormals();
            if (colorALineal(geo)) setHayColor(true);
            const malla = new THREE.Mesh(geo, new THREE.MeshStandardMaterial({
                // frío y apagado: es contexto, no lo que se diseña
                color: 0xa5b4cb, roughness: 0.6, metalness: 0.02, side: THREE.DoubleSide,
            }));
            malla.position.copy(w.centro).multiplyScalar(-1);
            w.escena.add(malla);
            w.antagonista = malla;
            setLlegadas((n) => n + 1);
        });
        return () => {
            vivo = false;
            cargador.dispose();
            const w = mundo.current;
            if (w?.antagonista) {
                w.escena.remove(w.antagonista);
                w.antagonista.geometry.dispose();
                (w.antagonista.material as THREE.Material).dispose();
                w.antagonista = null;
            }
        };
    }, [antagonista]);

    // ── la pose del antagonista (articulador): vista = mundo − centro, así que la matriz es T(−centro)·pose ────────
    useEffect(() => {
        const w = mundo.current;
        const a = w?.antagonista;
        if (!w || !a) return;
        if (poseAntagonista && poseAntagonista.length === 16) {
            a.matrixAutoUpdate = false;
            a.matrix.makeTranslation(-w.centro.x, -w.centro.y, -w.centro.z)
                .multiply(new THREE.Matrix4().set(...(poseAntagonista as [number, number, number, number, number, number, number, number,
                    number, number, number, number, number, number, number, number])));
        } else {
            a.matrixAutoUpdate = true;
            a.position.copy(w.centro).multiplyScalar(-1);
            a.updateMatrix();
        }
        a.matrixWorldNeedsUpdate = true;
    }, [poseAntagonista, llegadas]);

    // ── las capas: qué se ve y cuánto ─────────────────────────────────────────────────────────────────────────────
    useEffect(() => {
        const w = mundo.current;
        if (!w) return;
        // el escaneo puede llegar después que el antagonista: los dos van corridos el mismo centro
        if (w.antagonista) w.antagonista.position.copy(w.centro).multiplyScalar(-1);
        w.otras.position.copy(w.centro).multiplyScalar(-1);
        w.otras.visible = capas.otras.ver;
        for (const o of w.otras.children as THREE.Mesh[]) {
            const mat = o.material as THREE.MeshStandardMaterial, transparente = capas.otras.opacidad < 0.999;
            if (mat.transparent !== transparente) mat.needsUpdate = true;
            mat.transparent = transparente;
            mat.opacity = capas.otras.opacidad;
            mat.depthWrite = !transparente;
        }
        for (const [k, o] of [['escaneo', w.malla], ['antagonista', w.antagonista], ['pieza', w.pieza]] as const) {
            if (!o) continue;
            const c = capas[k], mat = o.material as THREE.MeshStandardMaterial;
            o.visible = c.ver;
            if (k !== 'pieza' && o.geometry.getAttribute('color')) {
                // con el color del escáner, el material no tiñe: blanco y sin la emisión cálida del yeso
                if (mat.userData.color === undefined) mat.userData = { color: mat.color.getHex(), emision: mat.emissiveIntensity };
                if (mat.vertexColors !== colorEscaneo) mat.needsUpdate = true;
                mat.vertexColors = colorEscaneo;
                mat.color.set(colorEscaneo ? 0xffffff : mat.userData.color);
                mat.emissiveIntensity = colorEscaneo ? 0 : mat.userData.emision;
            }
            const transparente = c.opacidad < 0.999;
            if (mat.transparent !== transparente) mat.needsUpdate = true;
            mat.transparent = transparente;
            mat.opacity = c.opacidad;
            // lo translúcido no escribe profundidad: si no, tapa lo que tiene detrás aunque se lo vea a través
            mat.depthWrite = !transparente;
            const plano = sombreado === 'facetas';
            if (mat.flatShading !== plano) { mat.flatShading = plano; mat.needsUpdate = true; }
            let alambre = o.children.find((h) => h.userData.alambre) as THREE.Mesh | undefined;
            if (sombreado === 'malla' && c.ver) {
                if (!alambre || alambre.geometry !== o.geometry) {
                    if (alambre) { o.remove(alambre); (alambre.material as THREE.Material).dispose(); }
                    alambre = new THREE.Mesh(o.geometry, new THREE.MeshBasicMaterial({ color: 0x0c368e, wireframe: true, transparent: true, opacity: 0.35, depthWrite: false }));
                    alambre.userData.alambre = true;
                    alambre.renderOrder = 1;
                    o.add(alambre);
                }
            } else if (alambre) {
                o.remove(alambre);
                (alambre.material as THREE.Material).dispose();
            }
        }
    }, [capas, llegadas, piezaViva, colorEscaneo, sombreado]);

    // ── la vista realista: cambia el material de la restauración y del antagonista (si se dijo de qué son) por uno con
    //    brillo, translucidez y reflejos de un ambiente; al salir vuelve el de antes, con la opacidad y el corte de ahora
    useEffect(() => {
        const w = mundo.current;
        if (!w) return;
        const real = sombreado === 'realista';
        if (real && !w.escena.userData.ambiente) {
            const r = new THREE.WebGLRenderer();
            const pm = new THREE.PMREMGenerator(r);
            w.escena.userData.ambiente = pm.fromScene(new RoomEnvironment(), 0.04).texture;
            pm.dispose(); r.dispose();
        }
        w.escena.environment = real ? w.escena.userData.ambiente : null;
        const pasar = (de: THREE.MeshStandardMaterial, a: THREE.MeshStandardMaterial) => {
            a.side = de.side; a.clippingPlanes = de.clippingPlanes; a.transparent = de.transparent; a.opacity = de.opacity;
            a.depthWrite = de.depthWrite; a.needsUpdate = true;
        };
        for (const [k, o] of [['antagonista', w.antagonista], ['pieza', w.pieza]] as const) {
            if (!o) continue;
            const que = materiales?.[k] ?? (k === 'pieza' ? 'esmalte' : undefined);
            const actual = o.material as THREE.MeshStandardMaterial;
            const antes = o.userData.normal as THREE.MeshStandardMaterial | undefined;
            const clave = `${que}|${k === 'pieza' ? `${vita}|${ejeOclusal?.join(',') ?? ''}|${piezaViva?.version ?? ''}` : ''}`;
            if (real && que && o.userData.que !== clave) {
                const fisico = new THREE.MeshPhysicalMaterial(REALISTA[que]);
                if (que === 'esmalte' && k === 'pieza' && VITA[vita]) fisico.color = labASrgb(VITA[vita]);
                if (que === 'esmalte' && k === 'pieza' && ejeOclusal) bordeTranslucido(o, fisico, ejeOclusal);
                pasar(actual, fisico);
                if (antes) actual.dispose(); else o.userData.normal = actual;
                o.userData.que = clave;
                o.material = fisico;
            } else if ((!real || !que) && antes) {
                pasar(actual, antes);
                actual.dispose();
                o.material = antes;
                delete o.userData.normal; delete o.userData.que;
            }
        }
    }, [sombreado, llegadas, materiales?.pieza, materiales?.antagonista, vita, ejeOclusal?.join(','), piezaViva?.version]); // eslint-disable-line react-hooks/exhaustive-deps

    // ── el margen y sus anclajes: capas aparte, que se prenden y se apagan sin tocar
    //    la cámara. Lo que se dibuja es lo que devolvió `linea_margen`, no una curva
    //    parecida calculada acá: la geodésica sólo la sabe el Motor.
    useEffect(() => {
        const m = mundo.current;
        if (!m) return;
        let vivo = true;
        const poner = () => {
            const w = mundo.current;
            if (!vivo || !w) return;
            // La malla puede no haber llegado todavía: se espera al cuadro siguiente en vez
            // de acoplar los dos efectos, que es lo que rompía la cámara.
            if (!w.malla) { requestAnimationFrame(poner); return; }

            if (w.margen) {
                w.escena.remove(w.margen);
                w.margen.geometry.dispose();
                w.margen.material.dispose();
                w.margen = null;
            }
            if (margen && margen.length > 1) {
                // `Line2` Y NO `THREE.Line`. La línea básica de three.js mide **un píxel** en
                // casi todas las plataformas —`linewidth` se ignora—, y sobre un diente claro,
                // a escala real y con la pantalla al doble de densidad, el margen simplemente
                // no se ve. Se llegó midiendo: dibujando los mismos puntos como `Points`
                // aparecían, así que la geometría estaba bien y lo que faltaba era grosor.
                //
                // `Line2` dibuja cada tramo como un cuadrilátero en espacio de pantalla, así
                // que el grosor está en píxeles y no cambia con el zoom. Por eso necesita
                // saber el tamaño del lienzo: `resolution` se actualiza en `medir()`.
                const g = new LineGeometry();
                g.setPositions(margen.flatMap(([x, y, z]) => [
                    x - w.centro.x, y - w.centro.y, z - w.centro.z]));
                const linea = new Line2(g, new LineMaterial({
                    color: 0x38bdf8, linewidth: 3,
                    // `depthTest: false` para que la curva se vea también donde la malla la
                    // tapa: un margen da la vuelta al diente y la mitad queda siempre atrás.
                    depthTest: false,
                }));
                linea.material.resolution.set(
                    cajaDelLienzo.current[0], cajaDelLienzo.current[1]);
                linea.renderOrder = 2;
                w.escena.add(linea);
                w.margen = linea;
            }

            if (w.anclajes) {
                w.escena.remove(w.anclajes);
                for (const h of w.anclajes.children) (h as THREE.Mesh).geometry.dispose();
                w.anclajes = null;
            }
            if (anclajes && anclajes.length) {
                // El tamaño sale del radio envolvente: con uno fijo, sobre una arcada son
                // invisibles y sobre un incisivo tapan la pieza.
                // Y nunca más que un cuarto de la distancia entre dos anclajes vecinos: sobre un ti-base de ⌀ 4,8 con
                // ocho anclajes (1,8 mm entre sí) las bolitas de la arcada se tocaban y tapaban el hombro (11/12).
                let sep = Infinity;
                anclajes.forEach((p, i) => {
                    if (anclajes.length < 2) return;
                    const q = anclajes[(i + 1) % anclajes.length];
                    sep = Math.min(sep, Math.hypot(p[0] - q[0], p[1] - q[1], p[2] - q[2]));
                });
                const geo = new THREE.SphereGeometry(Math.min(w.radio * 0.018, Math.max(sep * 0.25, w.radio * 0.004)), 12, 8);
                const mat = new THREE.MeshBasicMaterial({ color: 0xfbbf24, depthTest: false });
                const malo = new THREE.MeshBasicMaterial({ color: 0xef4444, depthTest: false });
                const grupo = new THREE.Group();
                grupo.renderOrder = 3;
                anclajes.forEach(([x, y, z], i) => {
                    // El que el Motor no pudo enganchar, en rojo y más grande: decir «el clic
                    // 3» obliga a contar bolitas, y con ocho anclajes nadie las cuenta.
                    const es = i === rechazado;
                    const b = new THREE.Mesh(geo, es ? malo : mat);
                    if (es) b.scale.setScalar(1.6);
                    b.position.set(x, y, z).sub(w.centro);
                    grupo.add(b);
                });
                w.escena.add(grupo);
                w.anclajes = grupo;
            }
        };
        poner();
        return () => { vivo = false; };
    }, [margen, anclajes, rechazado, url]);

    // ── los contornos que ya quedaron (troqueles marcados antes): cada uno cerrado, como tramos sueltos ─────────────
    useEffect(() => {
        let vivo = true;
        const poner = () => {
            const w = mundo.current;
            if (!vivo || !w) return;
            if (!w.malla) { requestAnimationFrame(poner); return; }
            if (w.contornos) {
                w.escena.remove(w.contornos);
                w.contornos.geometry.dispose();
                w.contornos.material.dispose();
                w.contornos = null;
            }
            const tramos: number[] = [];
            for (const c of contornos ?? []) {
                if (c.length < 2) continue;
                c.forEach((a, i) => {
                    const b = c[(i + 1) % c.length];
                    tramos.push(a[0] - w.centro.x, a[1] - w.centro.y, a[2] - w.centro.z, b[0] - w.centro.x, b[1] - w.centro.y, b[2] - w.centro.z);
                });
            }
            if (!tramos.length) return;
            const g = new LineSegmentsGeometry();
            g.setPositions(tramos);
            const l = new LineSegments2(g, new LineMaterial({ color: 0xa78bfa, linewidth: 2.5, depthTest: false }));
            l.material.resolution.set(cajaDelLienzo.current[0], cajaDelLienzo.current[1]);
            l.renderOrder = 2;
            w.escena.add(l);
            w.contornos = l;
        };
        poner();
        return () => { vivo = false; };
    }, [contornos, url]);

    // ── «Medir»: los puntos y los tramos que los unen, encima de todo ─────────────────────────────────────────────
    // ── lo marcado por la selección del editor: puntos encima de todo ──────────────────────────────────────────────
    useEffect(() => {
        const w = mundo.current;
        if (!w) return;
        if (w.marcadas) { w.escena.remove(w.marcadas); w.marcadas.geometry.dispose(); (w.marcadas.material as THREE.Material).dispose(); w.marcadas = null; }
        if (!marcadas?.length) return;
        const g = new THREE.BufferGeometry();
        g.setAttribute('position', new THREE.BufferAttribute(new Float32Array(marcadas.flat()), 3));
        const pts = new THREE.Points(g, new THREE.PointsMaterial({ color: 0xf59e0b, size: Math.max(w.radio / 120, 0.08), depthTest: false, transparent: true, opacity: 0.85 }));
        pts.renderOrder = 10;
        pts.position.copy(w.centro).multiplyScalar(-1);
        w.escena.add(pts);
        w.marcadas = pts;
    }, [marcadas, llegadas]);

    useEffect(() => {
        const w = mundo.current;
        if (!w) return;
        if (w.medicion) {
            w.escena.remove(w.medicion);
            w.medicion.traverse((o) => { const m = o as THREE.Mesh; m.geometry?.dispose(); });
            w.medicion = null;
        }
        if (!medicion?.length) return;
        const grupo = new THREE.Group();
        grupo.renderOrder = 4;
        const geo = new THREE.SphereGeometry(w.radio * 0.012, 12, 8);
        const mat = new THREE.MeshBasicMaterial({ color: 0xfacc15, depthTest: false });
        for (const [x, y, z] of medicion) {
            const b = new THREE.Mesh(geo, mat);
            b.position.set(x, y, z).sub(w.centro);
            grupo.add(b);
        }
        if (medicion.length > 1) {
            const g = new LineGeometry();
            g.setPositions(medicion.flatMap(([x, y, z]) => [x - w.centro.x, y - w.centro.y, z - w.centro.z]));
            const linea = new Line2(g, new LineMaterial({ color: 0xfacc15, linewidth: 2, depthTest: false }));
            linea.material.resolution.set(cajaDelLienzo.current[0], cajaDelLienzo.current[1]);
            grupo.add(linea);
        }
        w.escena.add(grupo);
        w.medicion = grupo;
    }, [medicion]);

    // ── el corte: los planos de la vista y la línea de la sección ──────────────────────────────────────────────
    useEffect(() => {
        const w = mundo.current;
        if (!w) return;
        const quitarSeccion = () => {
            const x = mundo.current;
            if (!x?.seccion) return;
            x.escena.remove(x.seccion);
            x.seccion.traverse((o) => { const l = o as LineSegments2; l.geometry?.dispose(); (l.material as THREE.Material | undefined)?.dispose(); });
            x.seccion = null;
        };
        if (!corte) { w.planos = []; w.normalCorte = null; quitarSeccion(); return; }
        // Sin malla todavía la cámara no está encuadrada y su dirección no es la de nadie: se espera a que llegue.
        if (!w.malla) { w.planos = []; return; }
        const t = w.orbita.target.clone();
        let planos: THREE.Plane[];
        if (modoCorte.tipo === 'plano') {
            if (!w.normalCorte || modoCorte.vista) w.normalCorte = w.camara.getWorldDirection(new THREE.Vector3());
            const n = w.normalCorte.clone().multiplyScalar(modoCorte.invertir ? -1 : 1);
            const o = t.clone().addScaledVector(w.normalCorte, modoCorte.desplazamiento * w.radio);
            planos = [new THREE.Plane().setFromNormalAndCoplanarPoint(n, o)];
        } else {
            const h = (modoCorte.lado * w.radio) / 2;
            planos = ([[1, 0, 0], [-1, 0, 0], [0, 1, 0], [0, -1, 0], [0, 0, 1], [0, 0, -1]] as const).map(([x, y, z]) => {
                const n = new THREE.Vector3(x, y, z);
                return new THREE.Plane().setFromNormalAndCoplanarPoint(n, t.clone().addScaledVector(n, -h));
            });
        }
        w.planos = planos;
        // La línea, con un respiro corto: la sección pasa por Rust y tarda 7–10 ms en la arcada superior del 013 (311.352
        // triángulos, medido 05/12) porque sólo se recortan los triángulos que cruzan el corte.
        let vivo = true;
        const espera = setTimeout(async () => {
            const g = await geometria();
            const x = mundo.current;
            if (!vivo || !x) return;
            quitarSeccion();
            const grupo = new THREE.Group();
            grupo.renderOrder = 5;
            for (const [obj, color] of [[x.malla, 0xf59e0b], [x.pieza, 0x22d3ee]] as const) {
                if (!obj) continue;
                const geo = obj.geometry;
                const pos = geo.getAttribute('position').array as Float32Array;
                const ind = geo.getIndex()?.array as Uint32Array | undefined
                    ?? Uint32Array.from({ length: pos.length / 3 }, (_, i) => i);
                const c = x.centro;
                let tramos: Float32Array;
                if (modoCorte.tipo === 'plano') {
                    const p = planos[0];
                    const o = p.coplanarPoint(new THREE.Vector3()).add(c);
                    tramos = g.seccion_plano(pos, Uint32Array.from(ind), new Float32Array([o.x, o.y, o.z]), new Float32Array([p.normal.x, p.normal.y, p.normal.z]));
                } else {
                    const h = (modoCorte.lado * x.radio) / 2, m0 = t.clone().add(c);
                    tramos = g.seccion_caja(pos, Uint32Array.from(ind), new Float32Array([m0.x - h, m0.y - h, m0.z - h]), new Float32Array([m0.x + h, m0.y + h, m0.z + h]));
                }
                if (!tramos.length) continue;
                for (let i = 0; i < tramos.length; i += 3) { tramos[i] -= c.x; tramos[i + 1] -= c.y; tramos[i + 2] -= c.z; }
                const lg = new LineSegmentsGeometry();
                lg.setPositions(tramos);
                const lm = new LineMaterial({ color, linewidth: 2.5, depthTest: false });
                lm.resolution.set(cajaDelLienzo.current[0], cajaDelLienzo.current[1]);
                grupo.add(new LineSegments2(lg, lm));
            }
            x.escena.add(grupo);
            x.seccion = grupo;
        }, 40);
        return () => { vivo = false; clearTimeout(espera); };
    }, [corte, modoCorte, llegadas, url, pieza, piezaViva]);

    const control = 'px-2 py-1 rounded-md text-[11px]';
    return (
        <>
            {pantallaCompleta && (
                <>
                    <div className="fixed inset-0 lienzo-pleno pointer-events-none" />
                    <div ref={grilla} className="fixed inset-0 grilla-mm pointer-events-none" />
                </>
            )}
            <div ref={caja} className={pantallaCompleta ? 'fixed inset-0' : 'absolute inset-0'} />
            {pantallaCompleta && (
                <span title="La escala a la distancia del centro de giro, donde está lo que se mira"
                      className="absolute bottom-3 right-3 flex items-center gap-1.5 px-2 h-[24px] rounded-md vidrio text-[10.5px] font-semibold text-muted tabular-nums">
                    <span className="w-2.5 h-2.5 border border-current opacity-70" />
                    <span ref={leyenda} />
                </span>
            )}
            {poligono && poliPx.puntos.length > 0 && (
                <svg className={`${pantallaCompleta ? 'fixed' : 'absolute'} inset-0 w-full h-full pointer-events-none`}>
                    <polyline points={[...poliPx.puntos, ...(poliPx.cerrado ? [poliPx.puntos[0]] : [])].map((p) => p.join(',')).join(' ')}
                              fill={poliPx.cerrado ? 'rgb(245 158 11 / 0.12)' : 'none'} stroke="#f59e0b" strokeWidth={2} strokeDasharray={poliPx.cerrado ? undefined : '6 4'} />
                    {poliPx.puntos.map((p, k) => <circle key={k} cx={p[0]} cy={p[1]} r={3.5} fill="#f59e0b" />)}
                </svg>
            )}
            <div id="panel-capas" className="absolute top-3 right-3 flex flex-col items-end gap-2 text-[12px]">
                <button id="capas" onClick={() => setVerCapas((v) => !v)} title="Qué se ve y cuánto. Sólo la vista: no cambia ninguna medida"
                        className={`flex items-center gap-1.5 pl-2.5 pr-3 h-[30px] rounded-full font-bold vidrio ${verCapas ? 'text-acento' : 'text-body'}`}>
                    <span className="material-symbols-outlined text-[17px]">layers</span>
                    Capas
                </button>
                {verCapas && (
                    <div className="w-[230px] p-3 rounded-2xl vidrio flex flex-col gap-2.5">
                        {CAPAS.filter(({ k }) => k === 'escaneo' || (k === 'antagonista' ? !!antagonista : k === 'otras' ? !!otras?.length : !!(pieza || piezaViva))).map(({ k, etiqueta, color }) => (
                            <div key={k} className="flex items-center gap-2">
                                <button id={`capa-${k}-ver`} onClick={() => setCapas((c) => ({ ...c, [k]: { ...c[k], ver: !c[k].ver } }))}
                                        title={capas[k].ver ? 'Ocultar' : 'Mostrar'} aria-pressed={capas[k].ver}
                                        className={`grid place-items-center w-7 h-7 rounded-lg ${capas[k].ver ? 'text-body' : 'text-faint'} hover:bg-surface`}>
                                    <span className="material-symbols-outlined text-[18px]">{capas[k].ver ? 'visibility' : 'visibility_off'}</span>
                                </button>
                                <span className="w-2.5 h-2.5 rounded-full shrink-0" style={{ background: color }} />
                                <span className={`w-[78px] font-semibold ${capas[k].ver ? 'text-body' : 'text-faint'}`}>{etiqueta}</span>
                                <input id={`capa-${k}-opacidad`} type="range" min={0.1} max={1} step={0.05} value={capas[k].opacidad}
                                       disabled={!capas[k].ver} className="flex-1 min-w-0"
                                       onChange={(e) => setCapas((c) => ({ ...c, [k]: { ...c[k], opacidad: Number(e.target.value) } }))} />
                            </div>
                        ))}
                        {hayColor && (
                            <label className="flex items-center gap-2 font-semibold text-body">
                                <input id="capa-color" type="checkbox" checked={colorEscaneo} onChange={(e) => setColorEscaneo(e.target.checked)} />
                                Color del escaneo
                            </label>
                        )}
                        <div className="flex items-center gap-1" role="group" aria-label="Sombreado">
                            {([['suave', 'Suave'], ['facetas', 'Facetas'], ['malla', 'Malla'], ['realista', 'Realista']] as const).map(([k, t]) => (
                                <button key={k} id={`sombreado-${k}`} onClick={() => setSombreado(k)} aria-pressed={sombreado === k}
                                        title={k === 'facetas' ? 'Cada triángulo plano: se ve el triangulado' : k === 'malla' ? 'Las aristas de los triángulos encima' : k === 'realista' ? 'Esmalte con brillo y translucidez, encía rosa: para mostrarle al paciente o al laboratorio' : 'Sombreado suave'}
                                        className={`flex-1 h-7 rounded-lg text-[11px] font-semibold ${sombreado === k ? 'btn-primario' : 'bg-surface text-body'}`}>{t}</button>
                            ))}
                        </div>
                        {sombreado === 'realista' && (
                            <label className="flex items-center gap-2 font-semibold text-body">
                                Color (guía VITA)
                                <select id="realista-vita" value={vita} onChange={(e) => setVita(e.target.value)}
                                        title="El tono de la tablilla en CIELAB publicado (Lei y col. 2022, de Thanathornwong y col. 2016): referencia del tono, no prueba de color"
                                        className="ml-auto h-7 rounded-lg bg-surface text-body text-[11px] px-1">
                                    <option value="">Esmalte</option>
                                    {Object.keys(VITA).sort().map((t) => <option key={t} value={t}>{t}</option>)}
                                </select>
                            </label>
                        )}
                        <p className="text-faint text-[11px]">Sólo cambia la vista.</p>
                    </div>
                )}
            </div>
            {corte && (
                <div id="panel-corte" className="absolute bottom-3 left-3 w-[220px] p-3 rounded-2xl vidrio text-[12px] flex flex-col gap-2">
                    <div className="flex gap-1">
                        {(['plano', 'caja'] as const).map((k) => (
                            <button key={k} id={`corte-${k}`} onClick={() => setModoCorte(k === 'plano' ? { tipo: 'plano', desplazamiento: 0, invertir: false, vista: 0 } : { tipo: 'caja', lado: 1 })}
                                    className={`${control} flex-1 ${modoCorte.tipo === k ? 'btn-primario' : 'bg-surface text-muted'}`}>
                                {k === 'plano' ? 'Plano' : 'Caja'}
                            </button>
                        ))}
                    </div>
                    {modoCorte.tipo === 'plano' ? (
                        <>
                            <label className="flex flex-col gap-1 text-muted">Profundidad
                                <input id="corte-profundidad" type="range" min={-1} max={1} step={0.01} value={modoCorte.desplazamiento}
                                       onChange={(e) => setModoCorte({ ...modoCorte, desplazamiento: Number(e.target.value), vista: 0 })} />
                            </label>
                            <div className="flex gap-1">
                                <button id="corte-vista" className={`${control} flex-1 bg-surface text-body`}
                                        onClick={() => setModoCorte({ ...modoCorte, vista: modoCorte.vista + 1 })}>Alinear a la vista</button>
                                <button id="corte-invertir" className={`${control} bg-surface text-body`}
                                        onClick={() => setModoCorte({ ...modoCorte, invertir: !modoCorte.invertir, vista: 0 })}>Invertir</button>
                            </div>
                        </>
                    ) : (
                        <label className="flex flex-col gap-1 text-muted">Tamaño
                            <input id="corte-lado" type="range" min={0.1} max={2} step={0.01} value={modoCorte.lado}
                                   onChange={(e) => setModoCorte({ tipo: 'caja', lado: Number(e.target.value) })} />
                        </label>
                    )}
                    <p className="text-faint text-[11px]">Sólo cambia la vista. La línea es la sección.</p>
                </div>
            )}
        </>
    );
};
