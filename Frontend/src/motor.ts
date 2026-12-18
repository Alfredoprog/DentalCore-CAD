/**
 * EL CLIENTE DEL MOTOR. Un solo lugar donde se elige el transporte.
 *
 * Las mismas rutas (`/motor`, `/motor/subir`, `/motor/archivos/…`) las atienden dos: en desarrollo el plugin de Vite
 * (`vite/motor.ts`) y en la app de escritorio la ventana de Tauri (`Desktop/src-tauri/src/main.rs`), por su protocolo
 * propio `motor://`. Los dos le hablan a `Motor/servidor.py` por tuberías. Lo único que cambia es la base (`BASE`):
 * ningún componente sabe cómo viaja una petición.
 *
 * ═══ UN FALLO DEL MOTOR NO ES UNA EXCEPCIÓN ═══
 *
 * Es información: el módulo se negó y dijo por qué, en castellano y con la consecuencia
 * clínica. `pedir` no lanza — devuelve la negativa para que quien llama la MUESTRE. Un
 * `try/catch` que sólo loguea es exactamente cómo un aviso clínico termina en la consola en
 * vez de en la pantalla.
 */

import { aPlana, geometria } from './geometria/geometria';

/** La app de escritorio: Tauri expone el Motor por `motor://` (en Windows, WebView2 lo sirve como `http://motor.localhost`). */
export const EN_ESCRITORIO = typeof window !== 'undefined' && '__TAURI_INTERNALS__' in window;
const BASE = !EN_ESCRITORIO ? '' : navigator.userAgent.includes('Windows') ? 'http://motor.localhost' : 'motor://localhost';

export type Respuesta<T> =
    | { ok: true; resultado: T }
    | { ok: false; error: string; traza?: string; conocidas?: string[] };

/**
 * LAS OPERACIONES QUE ATIENDE RUST (`Geometria/`, el núcleo de Apex, compilado a WebAssembly) en vez del Motor en
 * Python. Corren en el navegador, sin ida y vuelta: lo interactivo (esculpir, mover el margen) tiene que responder
 * bajo el mouse. Devuelven la misma `Respuesta` que el Motor: las pantallas no saben quién contestó.
 */
const OPS_RUST: Record<string, (args: Record<string, unknown>) => Promise<unknown>> = {
    version_geometria: async () => (await geometria()).version(),
    piezas_biblioteca_apex: async () => Array.from((await geometria()).piezas_biblioteca()),
    diente_biblioteca_apex: async (a) => aPlana((await geometria()).diente_biblioteca(Number(a.fdi))),
};

export async function pedir<T>(
    op: string,
    args: Record<string, unknown> = {},
): Promise<Respuesta<T>> {
    const rust = OPS_RUST[op];
    if (rust) {
        try {
            return { ok: true, resultado: (await rust(args)) as T };
        } catch (e) {
            // Un `JsError` de Rust trae el motivo en castellano: es una negativa, como las del Motor.
            return { ok: false, error: e instanceof Error ? e.message : String(e) };
        }
    }
    try {
        const r = await fetch(`${BASE}/motor`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ op, args }),
        });
        return (await r.json()) as Respuesta<T>;
    } catch (e) {
        // El Motor no contestó porque no hay nadie del otro lado. Se convierte en la misma
        // forma que una negativa suya, para que la pantalla tenga un solo camino que mostrar.
        return { ok: false, error: `sin Motor: ${(e as Error).message}` };
    }
}

/** Dónde quedó un archivo que escribió el Motor. */
/** Copia un archivo elegido o arrastrado a la carpeta `caso` del Motor (el navegador da bytes, no rutas). */
export async function subirAlMotor(caso: string, archivo: File): Promise<Respuesta<{ carpeta: string }>> {
    try {
        const r = await fetch(`${BASE}/motor/subir?caso=${encodeURIComponent(caso)}&nombre=${encodeURIComponent(archivo.name)}`,
            { method: 'POST', body: archivo });
        return (await r.json()) as Respuesta<{ carpeta: string }>;
    } catch (e) {
        return { ok: false, error: `sin Motor: ${(e as Error).message}` };
    }
}

export const archivoDelMotor = (nombre: string) =>
    `${BASE}/motor/archivos/${encodeURIComponent(nombre)}`;

/** Sólo en la app de escritorio: abre en el Finder o el Explorador una carpeta que escribió el Motor. */
export async function mostrarCarpeta(ruta: string): Promise<void> {
    if (EN_ESCRITORIO) await fetch(`${BASE}/motor/mostrar`, { method: 'POST', body: JSON.stringify({ ruta }) });
}

/** Sólo en la app de escritorio: la versión instalada y, si la ventana encontró una publicada más nueva, cuál. */
export async function versionNueva(): Promise<{ actual: string; nueva: { version: string; notas: string | null } | null } | null> {
    if (!EN_ESCRITORIO) return null;
    try {
        const r = (await (await fetch(`${BASE}/motor/version`)).json()) as Respuesta<{ actual: string; nueva: { version: string; notas: string | null } | null }>;
        return r.ok ? r.resultado : null;
    } catch { return null; }
}

/** Baja la versión nueva, la ventana verifica su firma, la instala y reabre la app. Si vuelve, es que falló. */
export async function actualizar(): Promise<string> {
    try {
        const r = (await (await fetch(`${BASE}/motor/actualizar`, { method: 'POST' })).json()) as Respuesta<unknown>;
        return r.ok ? '' : r.error;
    } catch (e) { return (e as Error).message; }
}

// ══ LO QUE DEVUELVE CADA OPERACIÓN ═════════════════════════════════════════════════════════
//
// Estos tipos son un espejo de `Motor/servidor.py`, escritos a mano. Es duplicación y se
// asume: generarlos pediría un esquema y un paso de build para dos operaciones. Cuando sean
// diez y una se desincronice de verdad, ahí se genera.

export interface Capacidades {
    operaciones: Record<string, string>;
    python: string;
    salida: string;
    mallas_en_memoria: string[];
    /** Los materiales que puede llevar el pedido de «Enviar» (`exportar_caso.MATERIALES`). */
    materiales_laboratorio?: string[];
}

export interface PiezaCaso {
    archivo: string;
    etiqueta: string;
    ruta: string;
    rol: string | null;
    arcada: string | null;
    fdi: number | null;
    /** `nombre` si lo dijo el nombre del archivo, `propuesta` si lo dedujo la geometría. */
    origen: string | null;
    medidas: Record<string, unknown>;
    avisos: string[];
}

export interface Catalogo {
    identificadas: PiezaCaso[];
    sin_identificar: PiezaCaso[];
    ambiguedades: { lugar: string; archivos: string[] }[];
    veto_corrido: boolean;
    aviso: string | null;
    /** Lo que declaran los archivos de proyecto de otro CAD, si la carpeta los trae (`caso_externo.leer`). */
    proyecto?: ProyectoExterno | null;
}

export interface PiezaProyecto {
    fdi: number;
    tipo: string | null;
    tipo_original: string;
    implante: string;
    une_mesial: boolean;
    color: string;
    eje: number[] | null;
    /** En coordenadas del escaneo `escaneo`; sólo viene si quedó a menos del umbral de su superficie. */
    margen: number[][] | null;
    escaneo: string | null;
    margen_sobre_escaneo_mm: number | null;
}

export interface ProyectoExterno {
    piezas: PiezaProyecto[];
    escaneos: { declarado: string; archivo: string | null; encontrado_por: string | null; tipo_parte: string;
                rol: string | null; arcada: string | null; piezas: number[] }[];
    construidos: { declarado: string; archivo: string | null; tipo_parte: string; piezas: number[]; material: string;
                   alto_mm: number | null }[];
    /** `plataforma` y `eje` (hacia coronal) sólo si la posición está en coordenadas del escaneo. */
    implantes: { archivo: string; biblioteca: string; tipo: string; fdi: number | null; sistema: string;
                 plataforma: number[] | null; eje: number[] | null }[];
    color_por_defecto: string;
    /** Escenas binarias guardadas (un paso intermedio del diseño): en qué difieren del proyecto, sin pisarlo. */
    escenas?: { archivo: string; lectura: string; completa: boolean; piezas: number[]; matrices_identidad: boolean;
                diferencias: string[] }[];
    /** Esqueléticos (`.partialInfo`): el marco y las reconstrucciones que usa; el margen de cada pieza sólo si está sobre
     *  su reconstrucción. */
    parciales?: { archivo: string;
                  marcos: { declarado: string; archivo: string | null; material: string; material_nombre: string; fabricacion: string;
                            eje_insercion: number[] | null; fresa_mm: number | null; matriz_identidad: boolean }[];
                  reconstrucciones: { declarado: string; archivo: string | null; uso: string; piezas: number[]; fabricacion: string;
                                      por_pieza: { pieza: string; eje: number[] | null; margen: number[][] | null;
                                                   margen_sobre_reconstruccion_mm: number | null }[] }[] }[];
    fuentes: string[];
    avisos: string[];
}

export interface MallaAbierta {
    malla: string;
    archivo: string;
    /** La malla de TRABAJO entera como STL (para el margen de Apex en el navegador). */
    stl?: string;
    vertices: number;
    /** Cuántos traía el archivo antes de soldar. Un STL guarda tres por cara. */
    vertices_sin_soldar: number;
    triangulos: number;
    /** Pedazos sueltos. Entre dos pedazos NO hay geodésica. */
    pedazos: number;
    caras_del_pedazo_mayor: number;
    caja_mm: [number, number, number];
    centro_mm: [number, number, number];
    vista_error_max_mm: number;
    vista_bits: number;
    fuente_vista: string;
}

export interface Margen {
    aprueba: boolean;
    avisos: string[];
    puntos: number[][];
    /** Los anclajes ya enganchados al vértice más cercano: la curva pasa por éstos. */
    anclajes: number[][];
    separacion?: { max_mm: number; media_mm: number; p95_mm: number; dentro_tolerancia: boolean };
    quiebre?: { medio: number; p99: number; max: number; n: number };
    /** Cruces de la curva consigo misma vista desde su eje (`autocruces`): con uno solo, el Motor no la guarda. */
    autocruces?: number;
    enganche_max_mm?: number;
    /** Cuando un clic quedó demasiado lejos de todo vértice: cuál fue, para marcarlo. */
    clic_rechazado?: number;
    distancia_mm?: number;
    suavizado?: {
        iteraciones?: number; corrimiento_max_mm?: number; largo_antes_mm?: number;
        aviso_corrimiento?: boolean;
    };
    procedencia?: Record<string, unknown>;
    largo_mm?: number;
    cerrada?: boolean;
}

export interface Corona {
    aprueba: boolean;
    avisos: string[];
    archivo?: string;
    /** La corona entera como STL (para la cáscara de Apex del paso «Sólido»). */
    stl?: string;
    fdi?: number;
    escala?: number;
    /** La escala por eje de la pieza de biblioteca: MD por los contactos, VL por el margen, OG hasta el antagonista. */
    escalas?: { md: number; vl: number; og: number };
    triangulos?: number;
    giro_grados?: number;
    giro_declarado?: boolean;
    /** El giro que propone el contorno de la arcada (vestibular hacia afuera del arco); null con un cuadrante. */
    giro_propuesto_grados?: number | null;
    /** La profundidad de las cúspides con que se colocó (1 = la de la biblioteca; `relieve_cuspides`). */
    cuspides?: number;
    /** Dónde quedó cada contacto (coordenadas del escaneo): «vecino» = deducido, «clic» = marcado; null = no hay. */
    contactos?: Record<'mesial' | 'distal', { punto: number[] | null; origen: 'vecino' | 'clic' | null }> | null;
    /** La dirección oclusal, deducida del antagonista. */
    oclusal?: number[];
    ajuste_cervical_mm?: number;
    ajuste_cervical_p95_mm?: number;
    ajuste_cervical_medio_mm?: number;
    ajuste_cervical_antes_mm?: number;
    sectores_medidos?: number;
    desplazamiento_max_mm?: number;
    desplazamiento_oclusal_mm?: number;
    vista_error_max_mm?: number;
    procedencia?: Record<string, unknown>;
}

/** Un obstáculo del ajuste de contactos (`ajustar_contactos.ajustar`): el antagonista o un vecino. */
export interface ObstaculoAjuste {
    tipo: 'antagonista' | 'vecino';
    meta_mm: number;
    hueco_min_antes_mm: number;
    hueco_min_mm: number;
    queda_mm: number;
    penetracion_max_mm: number;
    contacto_mm2: number;
    faceta_mm2: number;
    movido_max_mm: number;
    tirado_mm?: number;
    sombra_mm2?: number;
}

/** La corona ajustada contra el antagonista y los vecinos (`oclusion`). */
export interface Oclusion {
    aprueba: boolean;
    avisos: string[];
    dinamico?: { poses: number; montaje: string; condilos: string; recorridos: Record<string, number>;
        interferencia_antes_mm: Record<string, number>; interferencia_despues_mm: Record<string, number> | null; registrado?: boolean } | null;
    hallazgos?: { codigo: string; nivel: string; que_es: string; mensaje: string; bloquea: boolean }[];
    medidas?: {
        desplazamiento_max_mm: number;
        area_movida_mm2: number;
        banda_protegida_movida_max_mm: number;
        volumen_cambio_mm3: number;
        obstaculos: Record<string, ObstaculoAjuste>;
    };
    contraprueba_antagonista?: { penetracion_max_mm?: number; contacto_mm2?: number; islas?: number; corre?: boolean; motivo?: string };
    vecinos?: string[];
    /** Coronas nuevas de la misma arcada tomadas como vecino fijo (en vez del muñón del escaneo). */
    vecinas_nuevas?: { fdi: number; lado: string }[];
    /** Las coronas nuevas de la arcada de enfrente, fijas, con la contraprueba de cuánto se mete la ajustada en cada una. */
    enfrentadas?: { fdi: number; penetracion_max_mm: number; cerca: boolean; modo?: string; antes_mm?: number; deja_mm?: number }[];
    objetivos?: { antagonista_mm: number; vecino_mm: number; entrada_vecino_mm: number; fuente: string };
    edicion?: string;
    pendiente?: Record<string, string>;
    archivo?: string;
    stl?: string;
}

/** El Pre-Op (o encerado) registrado contra la arcada tallada por lo no tallado (`registrar_preop`). */
export interface PreopRegistrado {
    aprueba: boolean;
    avisos: string[];
    medido: { mediana_mm: number; p95_mm: number; bajo_01: number; cobertura: number; adentro_ventana: number;
              ventana_mediana_mm: number | null; puntos_medidos: number; zona_excluida_radio_mm: number };
    aceptacion: Record<string, number | string>;
    T: number[][];
    /** La pieza para la carilla (el Pre-Op alrededor del margen, en el marco de la tallada). Sólo si aprueba. */
    stl: string | null;
    triangulos_pieza?: number;
}

/** Un paso de un movimiento del articulador (`articulador.recorrer`). */
export interface PasoArticulador {
    s_mm: number; giro_grados: number; apertura_incisal_mm: number; contactos_izquierda: number; contactos_derecha: number; dientes_metidos_mm?: number;
    mas_adelante_izquierda_mm?: number; mas_adelante_derecha_mm?: number; problema?: string;
}

/** La mandíbula en protrusión y lateralidad guiada por los dientes, y la restauración medida en cada pose. */
export interface Articulador {
    aprueba: boolean; avisos: string[]; holgura_de_contacto_mm: number; tolerancia_contacto_mm: number; movil: string;
    movimientos: Record<string, {
        pasos: PasoArticulador[]; matrices: number[][][]; recorrido_mm: number; lado_de_trabajo?: string;
        interferencia_mm?: number; interferencia_en_mm?: number | null; interferencia_punto?: number[] | null;
    }>;
    restauracion?: { holgura_dinamica_min: (number | null)[]; holgura_estatica: (number | null)[]; interferencia_max_mm: number };
}

/** La estructura para estratificar (`reducir_corona`): la corona achicada o la cofia, para armar la cáscara encima. */
/** `perno_munon`: el perno muñón medido (largo y diámetro del perno, muñón, cemento real, férula por sector). */
export interface PernoMunon {
    aprueba: boolean; avisos: string[]; stl: string; archivo: string;
    medidas: { largo_perno_mm: number; diametro_entrada_mm: number | null; diametro_fondo_mm: number | null; alto_munon_mm: number;
        convergencia_grados: number | null; cemento_minimo_mm: number; ferula_min_mm: number; ferula_mediana_mm: number;
        ferula_por_sector_mm: number[]; sellado_apical_mm: number | null; volumen_mm3: number; cerrada: boolean; piezas: number };
}

/** `telescopica`: la corona primaria (collar + pared fresada) y la secundaria encima, medidas por el Motor. */
export interface Telescopica {
    aprueba: boolean; avisos: string[];
    primaria: { stl: string; archivo: string }; secundaria: { stl: string; archivo: string };
    medidas: { conicidad_grados: number | null; alto_retentivo_mm: number; espesor_primaria_pared_mm: number | null;
        espesor_primaria_oclusal_mm: number | null; cemento_minimo_mm: number; espesor_secundaria_mm: number | null;
        espesor_secundaria_oclusal_mm: number | null; espacio_radial_mm: number | null; espacio_oclusal_mm: number | null;
        escalon_mm: number | null; secundaria_toca_escaneo: number; volumen_primaria_mm3: number; volumen_secundaria_mm3: number;
        cerradas: boolean; piezas: number[]; eje?: number[] };
}

/** `tallado_virtual`: el diente sano tallado en la computadora (el muñón del provisorio cáscara). */
export interface Tallada {
    aprueba: boolean; avisos: string[]; malla: string; stl: string; diente_stl: string; margen: [number, number, number][];
    medidas: { reduccion_mediana_mm: number; reduccion_p10_mm: number; reduccion_p90_mm: number; margen_a_malla_max_mm: number };
}

export interface EstructuraReducida {
    stl: string;
    medidas: { tipo: 'reducida' | 'cofia'; reduccion_pedida_mm: number | null; fuente: string; volumen_anatomica_mm3: number;
        volumen_estructura_mm3: number; separacion_de_la_anatomica_mm?: { mediana: number; p5: number; p95: number } };
}

/** El sólido de la corona (cáscara de Apex) medido por el Motor (`medir_solido`). */
/** `anclaje`: la corona con el anclaje extracoronal de bola, lo MEDIDO sobre la malla unida. */
export interface AnclajeDisenado {
    aprueba: boolean; avisos: string[]; archivo: string; stl: string; lado?: 'mesial' | 'distal'; altura_sobre_margen_mm?: number;
    medido: { centro_bola: number[]; diametro_bola_mm: number | null; diametro_cuello_mm: number | null; retencion_mm: number | null;
        estanca: boolean; volumen_mm3: number | null; separacion_reborde_mm?: number; al_antagonista_mm?: number };
    cotas: { diametro_bola_mm: number; diametro_cuello_mm: number; largo_cuello_mm: number; separacion_reborde_mm: number; fuente: string };
}

export interface SolidoMedido {
    /** Corona sobre implante: el canal del tornillo medido (`canal_tornillo`). */
    canal?: { aprueba: boolean; avisos: string[]; atraviesa: boolean; radio_min_mm?: number; pared_min_mm?: number;
              angulo_con_insercion_grados?: number; salida?: number[]; fuente: string };
    aprueba: boolean;
    avisos: string[];
    archivo?: string;
    stl?: string;
    estanca?: boolean;
    volumen_mm3?: number | null;
    triangulos?: number;
    cemento?: { declarado_mm: number; mediana_mm: number; p10_mm: number; p90_mm: number; puntos: number };
    penetracion_pct?: number;
    cierre_margen?: { max_mm: number; p95_mm: number; media_mm: number; puntos: number };
    /** Lejos del margen: distancia de lo externo al intradós, contra el mínimo del material. */
    espesor?: { declarado_mm: number; incremento_oclusal_mm?: number; min_mm: number; p1_mm: number; bajo_minimo: number; puntos: number;
        eje_largo?: { eje: number[]; origen: string };
        oclusal?: { minimo_mm: number; min_mm: number; bajo_minimo: number; puntos: number };
        axial?: { minimo_mm: number; min_mm: number; bajo_minimo: number; puntos: number };
        franja_margen?: { minimo_mm: number; transicion_mm: number; fuente: string; min_mm: number | null; bajo_minimo: number; puntos: number } };
    /** Con estructura (reducida o cofia): de la anatómica a la cara de afuera del sólido, el lugar de la cerámica de recubrimiento. */
    capa_ceramica?: { estructura: 'reducida' | 'cofia'; mediana_mm: number; p5_mm: number; p95_mm: number; max_mm: number; puntos: number;
        capa_maxima?: { mm: number; fuente: string; puntos_que_la_pasan: number } };
    /** Del muñón (donde rige el mínimo) al antagonista, contra cemento + espesor: la falta de reducción de la preparación. */
    lugar_corona?: { min_mm: number; pide_mm: number; falta_max_mm: number; puntos_cortos: number; puntos: number };
    /** Aristas plegadas de la cáscara (caras casi opuestas): no frenan, se muestran. */
    rendijas?: number;
    /** De esas, las que caen en la rampa del margen (`rampa_mm`): el borde que termina en filo. */
    rendijas_en_margen?: number;
    /** Las de lejos del margen, por cara: intradós, tercio oclusal de la externa, paredes axiales. */
    rendijas_donde?: { intrados: number; oclusal: number; axial: number };
    /** El antagonista medido DESPUÉS de la cáscara (su piso de espesor empuja la superficie hacia arriba). */
    antagonista?: { penetracion_max_mm?: number; contacto_mm2?: number; no_corre?: string };
    auditoria_apex?: { valida_para_produccion?: boolean; aviso?: string; eje_corregido?: boolean; puntos_munon_expuestos?: number };
    fuente_parametros?: string;
}

/** El póntico ajustado contra el antagonista y sus dos pilares (`oclusion_pontico`). */
export interface OclusionPontico extends Omit<Oclusion, 'archivo' | 'stl' | 'vecinos' | 'edicion' | 'pendiente'> {
    posiciones?: number[];
}

/** El segundo de dos pilares contiguos llevado a contacto con el primero (`contacto_pilares`), con el intradós fijo. */
export interface ContactoPilares {
    aprueba: boolean;
    avisos: string[];
    solape_antes_mm?: number;
    solape_despues_mm?: number;
    medidas?: { desplazamiento_max_mm: number; area_movida_mm2: number; intrados_movido_max_mm: number };
    posiciones?: number[];
}

/** Dos pilares contiguos que se solapan, unidos por el Motor (`unir_pilares`). */
export interface PilaresUnidos {
    aprueba: boolean;
    avisos: string[];
    posiciones?: number[];
    indices?: number[];
    externos?: number[];
    estanca?: boolean;
    solape_mm3: number;
    /** Lo de la pared de cada uno que entraba en el hueco del muñón del otro (recortado). */
    recortado_mm3?: number;
    /** Sólidos sueltos de la unión (1 = una sola pieza). */
    pedazos?: number;
    /** Sólidos sueltos más chicos que la punta de la fresa declarada: descartados, con su volumen. */
    migas?: { descartadas: number; mm3: number[]; fresa_mm: number | null };
    /** Vértices de la unión que estaban en el mismo lugar que otro (pellizco) y se corrieron para que la fusión no los suelde. */
    separados?: { vertices: number; max_mm: number };
    intrados?: { pilar: string; movido_max_mm?: number; conservado_pct?: number; no_corre?: string }[];
    conector?: { centro: number[]; eje: number[] };
}

/** El modelo imprimible de la arcada (`modelo`), medido: estanco, una pieza, y de dónde salió «arriba». */
export interface ModeloImprimible {
    aprueba: boolean;
    avisos: string[];
    archivo?: string;
    stl?: string;
    info?: { alto_escaneo_mm: number; altura_total_mm: number; altura_base_mm: number; paso_mm: number; volumen_macizo_mm3: number;
        hueco: boolean; volumen_hueco_mm3?: number; ahorro_pct?: number; bolsas_de_cavidad?: number; drenajes_perforados?: number; fuente: string;
        /** Con `encerado`: lo que sumó cada pieza unida y el alto final. */
        agregados_mm3?: Record<string, number>; altura_final_mm?: number };
    validacion?: { aristas_borde: number; aristas_no_manifold: number; componentes: number; volumen_mm3: number; triangulos: number };
    agujeros_tapados?: number;
    /** Sólo si se pidió `tapar_grandes`: superficie inventada, agujero por agujero. */
    agujeros_grandes?: { vertices: number; perimetro_mm: number; area_mm2: number; arista_max_mm: number; centro: number[] }[];
    alto_escaneo_mm?: number;
    arriba?: { vector: number[]; de_donde: string };
}

/** El troquel cortado del modelo: las comprobaciones de `troquel.cortar` y, si se dejó base, las de los pines. */
export interface TroquelCortado {
    aprueba: boolean;
    avisos: string[];
    info?: { holgura_mm: number; fuente: string; volumen_troquel_mm3: number; indexa: { coincidencia_al_girar: number; indexa: boolean };
        llega_al_fondo: boolean; base_bajo_troquel_mm: number; alojamiento_entero: boolean; fraccion_suelta: number; contorno_contra_modelo: number;
        cuello_mm?: number | null; conicidad_grados?: number; zanja?: { ancho_mm: number; profundidad_mm: number; volumen_mm3: number } | null;
        holgura_vertical_mm?: number; repisa?: { ancho_mm: number; bajo_cuello_mm: number; hombro_mm2: number; asiento_mm: number } | null;
        friccion?: { barras: number; ancho_mm: number; holgura_pedida_mm: number; desde_mm: number; hasta_mm: number;
                     distancia_min_al_troquel_mm: number; volumen_mm3: number; barras_con_material: number; perimetro_mm: number } | null };
    pines?: { cantidad: number; diametros_mm: number[]; altura_mm: number; indexa: { indexa: boolean }; troquel_en_una_pieza: boolean;
        ranuras?: { cantidad: number; profundidad_mm: number; alto_mm: number; volumen_mm3: number } | null } | null;
    /** `troquel` y `alojamiento`; con varios troqueles, `troquel_<fdi>` por cada uno en vez de `troquel`. */
    piezas?: Record<string, { aristas_borde: number; aristas_no_manifold: number; componentes: number; volumen_mm3: number }>;
    archivos?: Record<string, string>;
    /** Con varios: todos los troqueles juntos, sólo para la vista. */
    vista_troqueles?: string;
    troqueles?: { fdi: number; volumen_troquel_mm3: number; alojamiento_entero: boolean }[];
    separaciones?: { troqueles: number[]; separacion_mm: number; pared_mm: number }[];
}

/** El caso para el laboratorio: lo que escribió «Enviar» con la corona que el Motor midió y aprobó. */
export interface CasoEnviado {
    aprueba: boolean;
    avisos: string[];
    destino?: string;
    archivos?: string[];
    pedido?: string;
    triangulos?: number;
    volumen_mm3?: number | null;
    /** Lo escrito contra lo medido, leyendo de vuelta el STL (mm). */
    presupuesto_mm?: number | null;
}

export interface PuenteMedido {
    aprueba: boolean;
    avisos: string[];
    estanco?: boolean;
    volumen_mm3?: number | null;
    triangulos?: number;
    /** El área REAL de cada conector: la sección más angosta, contra la declarada. */
    conectores?: { par: [number, number]; declarada_mm2: number; minima_mm2?: number; en_mm?: number; tramo_mm?: [number, number]; cortado: boolean; antagonista_mm?: number; rendijas?: { nuevas: number; de_pilares: number } }[];
    /** La fusión no tiene que tocar el intradós de ningún pilar. */
    intrados?: { pilar: number; movido_max_mm?: number; conservado_pct?: number; no_corre?: string }[];
    antagonista?: { penetracion_max_mm?: number; contacto_mm2?: number; no_corre?: string } | null;
    /** El espesor medido sobre el puente fusionado (`puente.espesor_del_puente`). */
    espesor?: { declarado_mm: number; min_mm: number | null; bajo_minimo: number; puntos: number; no_corre?: string;
                por_pilar?: { pilar: number; min_mm: number; bajo_minimo: number }[] } | null;
    stl?: string;
    /** Con `agrandar_conectores`: cada conector agrandado (`puente.agrandar_conector`) y las posiciones nuevas. */
    agrandados?: { par: [number, number]; antes_mm2?: number; despues_mm2?: number | null; factor?: number; movido_max_mm?: number;
                   llega?: boolean; plegadas_nuevas?: number; perfil?: number[] | null; no_corre?: string;
                   encia?: { antes_mm?: number; despues_mm?: number; no_corre?: string } }[];
    posiciones?: number[];
}

/** El manifiesto de la biblioteca, servido desde `public/coronas/`. Es EL MISMO archivo que
 *  lee el Motor, así que la lista no puede divergir de lo que acepta `colocar`. */
/** Lo medido de una mordida (`mordida.asentar`): holgura por el eje de cierre, en los dos sentidos. */
export interface MedidaMordida {
    holgura_min_mm: number;
    penetracion_max_mm: number;
    puntos_en_contacto: number;
    por_lado: { izquierda?: number; derecha?: number };
}
/** `asentar_mordida`: el antagonista apoyado sobre la arcada (por el eje, o hasta tres contactos). */
export interface MordidaAsentada {
    aprueba: boolean;
    avisos: string[];
    modo?: 'bajar' | 'apoyar';
    matriz?: number[][];
    subio_mm?: number;
    giro_grados?: number;
    antes?: MedidaMordida;
    despues?: MedidaMordida;
    eje?: [number, number, number];
    eje_de_donde?: string;
    aplicada?: boolean;
    /** La vista nueva del antagonista movido. */
    archivo?: string;
}
/** `ferula_propuesta`: el eje y el borde que propone el Motor, para confirmar o corregir. */
export interface FerulaPropuesta {
    aprueba: boolean; avisos: string[]; eje?: [number, number, number]; eje_de_donde?: string; borde?: number[][];
    largo_mm?: number; profundidad_mm?: number;
}

/** `protesis_propuesta`: eje del reborde, borde de la base y cresta (cada 1 mm), para confirmar. */
export interface EsqueleticoParalelizado {
    eje: [number, number, number];
    ecuador: number[][];
    socavado: number[][];
}
export interface EsqueleticoArmazon {
    aprueba: boolean;
    avisos: string[];
    archivo: string | null;
    stl: string | null;
    estanca: boolean;
    volumen_mm3: number;
    cuerpos: number;
    sueltas: string[];
    medido: {
        conector: { espesor_min_mm: number | null; espesor_mediana_mm: number | null };
        pilares: {
            tipo: 'circunferencial' | 'anular' | 'barra';
            /** el anular dice cuánto abarca; la barra, cuánto toca el diente y su alivio sobre la encía */
            retentivo: { socavado_punta_mm: number; largo_mm: number; abarca_grados?: number; contacto_mm?: number;
                         alivio_min_mm?: number | null };
            reciproco: { socavado_max_mm: number; largo_mm: number } | null;
            /** la placa proximal (RPI): dónde apoya (el plano guía) y cuánto queda separada en lo bloqueado */
            placa?: { apoya_fraccion: number; apoya_alto_mm: number; separada_max_mm: number; cara_a_la_via_grados_mediana: number | null };
            apoyo: { espesor_centro_mm: number; largo_mm: number; ancho_mm: number };
        }[];
        sillas: { agujeros: number; espesor_min_mm: number | null }[];
    };
}
export interface ProtesisPropuesta {
    aprueba: boolean; avisos: string[]; eje?: [number, number, number]; borde?: number[][]; cresta?: number[][]; largo_mm?: number;
}
/** `protesis_montaje`: los dientes sobre la cresta (quedan como el encerado de la arcada). */
export interface ProtesisMontaje {
    aprueba: boolean; avisos: string[]; archivo: string;
    piezas: { fdi: number; sobre_la_curva_mm: number; punta_al_plano_mm: number; corrida_vestibular_mm: number; punta_a_la_esfera_mm: number | null;
        antagonista?: { corrido_mm: number; separacion_mm: number; en_contacto: boolean } | null }[];
    vecinas: { piezas: [number, number]; separacion_mm: number; solape_mm3: number }[];
    esfera: { centro: [number, number, number]; radio_mm: number } | null;
}
/** `protesis_juegos`: los juegos posteriores guardados (arriba y abajo engranados). */
export interface ProtesisJuegos {
    aprueba: boolean; avisos: string[];
    juegos: { nombre: string; autor: string; archivo: string; dientes: Record<'derecho' | 'izquierdo', number[]> }[];
}
/** `protesis_juego_montar`: el juego en bloque por lado, donde lo pone la estática del inferior. */
export interface ProtesisJuegoMontado {
    aprueba: boolean; avisos: string[]; archivos?: { inferior: string; superior: string };
    estatica?: Record<string, { profundo: number[]; profundidad_mm: number; molar: number[]; stop: number[]; stop_mm: number;
        stop_por_angulo: boolean; sin_7: boolean; profundo_a_la_estatica_mm: number }>;
    pasos_3_4?: { piezas: [number, number]; separacion_mm: number; solape_mm3: number }[];
    procedencia?: { juego: string; autor: string; fuente: string };
}
/** `protesis_base`: la base con la encía y los alvéolos, lo medido y los STL. */
export interface ProtesisBase {
    aprueba: boolean; avisos: string[]; archivo: string; stl: { base: string; dientes: string; entera: string };
    estanca: boolean; volumen_mm3: number | null; espesor: { min_mm: number | null; mediana_mm: number | null; minimo_mm: number };
    piezas: { fdi: number; encia_sobre_el_cuello_mm: number; sube_sobre_el_diente_mm: number; al_reborde_mm: number; eminencia_mm?: number | null }[];
    /** con el festoneado: cuánto sube cada papila sobre la línea de la encía y a qué altura se tocan los dientes */
    papilas: { entre: number[]; sube_mm: number; contacto_mm: number }[];
    /** con `depresion_mm`: por tronera («17-16»), cuánto se hunde sobre su línea y cuánta base queda debajo del fondo */
    depresiones: Record<string, { hunde_mm: number | null; base_debajo_mm: number }>;
    post_dam: { largo_mm: number; profundidad_max_mm: number; entra_mm: { min: number; mediana: number; max: number } } | null;
    alivios: { area_mm2: number; separacion_mm: { min: number; mediana: number; pedido: number } | null }[];
}

/** `cubeta_borde`: la vía de salida y el borde propuestos. */
export interface CubetaBorde { aprueba: boolean; avisos: string[]; eje?: [number, number, number]; borde?: number[][] }
/** `cubeta_borde_surco`: el borde desde el fondo del surco, lo declarado más arriba por la pendiente. */
export interface CubetaBordeSurco extends CubetaBorde {
    medido?: { llegaron: number; puntos: number; subio_mm: { min: number; mediana: number; max: number } | null; corrido_max_mm: number };
}
/** `cubeta`: la cubeta individual, lo medido por Motor/cubeta.py y los archivos. */
export interface Cubeta {
    aprueba: boolean; avisos: string[]; archivo?: string; stl?: string; estanca: boolean; volumen_mm3: number; cuerpos: number;
    medido: {
        espaciador: { min_mm: number | null; mediana_mm: number | null; declarado_mm: number; adentro_del_diente: number } | null;
        pared: { min_mm: number | null; mediana_mm: number | null; minimo_mm: number; medidos: number; borde_min_mm: number | null };
        retencion_entra_mm: number | null;
        descartado_mm2: number[];
        topes: { apoya_mm: number; toca_la_cubeta: boolean; alto_mm: number }[];
        mango: { largo_mm: number; ancho_mm: number; espesor_mm: number; al_tejido_min_mm: number; sube_mm: number; sale_mm: number; esquinas_mm: number } | null;
        apoyos: { diametro_mm: number; sobre_el_techo_mm: number; al_tejido_min_mm: number; toca_la_cubeta: boolean; entero: boolean }[];
        perforaciones: { candidatos: number; hechas: number; atraviesan: number };
        ventanas: { libre: boolean; rodeada: number }[];
    };
}

/** La reducción en una ranura de la llave: la distancia del objetivo a lo tallado, sólo donde se talló. */
export interface ReduccionCara { min_mm: number; p10_mm: number; mediana_mm: number; max_mm: number; puntos: number }
/** La encía artificial de un puente (`encia_puente`). */
export interface EnciaPuente {
    aprueba: boolean; avisos: string[]; archivo?: string; stl: { encia: string; dientes: string; entera: string };
    estanca: boolean; volumen_mm3: number | null;
    medido: {
        piezas: { fdi: number; encia_sobre_el_cuello_mm: number; sube_sobre_el_diente_mm: number; al_reborde_mm: number; eminencia_mm?: number | null }[];
        separacion: { min_mm: number; mediana_mm: number; caras: number } | null;
        apoya_mm2: number; pedazos: number; troneras: number[][];
        /** con el festoneado: cuánto sube cada papila sobre la línea de la encía y a qué altura se tocan los dientes */
        papilas: { entre: number[]; sube_mm: number; contacto_mm: number }[];
        /** con `depresion_mm`: por tronera («11-21»), cuánto se hunde sobre su línea */
        depresiones: Record<string, number | null>;
        /** con `base_convexa`: cuánto se hunde la cara de abajo en el peor corte vestíbulo-lingual, por unidad */
        base?: { convexa: boolean; concavidad_max_mm: number | null; por_unidad: Record<string, number | null>; falta_mm: Record<string, number> } | null;
        laminas_mm3?: number[];
    };
}

/** `llave_reduccion`: la llave de reducción, con lo MEDIDO por Motor/llave_reduccion.py. */
export interface Llave {
    aprueba: boolean; avisos: string[]; archivo?: string; stl?: string; estanca: boolean; volumen_mm3: number; cuerpos: number;
    medido: {
        holgura: { min_mm: number | null; mediana_mm: number | null; declarado_mm: number; adentro_del_diente: number } | null;
        descartado_mm2: number[]; descartado_mm3: number[]; al_objetivo_min_mm: number;
        /** el borde con lo que envuelve el borde del escaneo (donde el dibujado llega a él) */
        envuelve_el_borde_mm2: number; borde_usado: number[][];
        ranuras: {
            lado: string; tipo: 'vertical' | 'horizontal' | 'cruz'; volumen_quitado_mm3: number; corta: boolean;
            reduccion?: { oclusal: ReduccionCara | null; axial: ReduccionCara | null; puntos_en_la_ranura: number; puntos_tallados: number };
        }[];
        canales: { alto_del_tope_mm: number; pared_mm: number; llega: boolean; libre: boolean; tope_medido_mm?: number; profundidad_mm?: number }[];
    };
}

/** `llave_etapas`: las guías por etapa de una carilla, una llave por paso, medidas por Motor/llave_reduccion.py. */
export interface GuiaEtapa {
    etapa: 'incisal' | 'vestibular_incisal' | 'vestibular_cervical' | 'cervical'; orden: number; nombre: string; profundidad_mm: number;
    aprueba: boolean; estanca: boolean; cuerpos: number; volumen_mm3: number; reduccion_medida_mm?: number | null;
    canales: { llega: boolean; libre: boolean; profundidad_mm?: number }[]; archivo: string; stl: string;
    /** el número de orden grabado en hueco sobre el techo (null: no entró, con su aviso) */
    numero?: { texto: string; alto_mm: number; hondo_mm: number } | null;
}
export interface LlaveEtapas { aprueba: boolean; avisos: string[]; guias?: GuiaEtapa[]; procedencia?: { referencia: string; fuente: string } }

/** `ferula`: la férula diseñada, con lo MEDIDO sobre su malla (no las cotas) y de dónde salió cada número. */
/** El encerado diagnóstico (`encerado`): las piezas viven en el Motor; la vista es un solo Draco con todas. */
/** El puente adhesivo (op `maryland`): lo medido por Motor/maryland.py. */
export interface Maryland {
    aprueba: boolean; avisos: string[]; stl: string; archivo: string;
    medidas: {
        area_adhesion_mm2: number; espesor_ala_mm: number; cemento_minimo_mm: number;
        conector_seccion_min_mm2: number | null; conector_pedido_mm2: number; conector_largo_mm: number;
        conector_pedido_alto_ancho_mm: [number, number] | null;
        /** Una por ala (una o dos), en el orden de los clics. */
        alas: { area_adhesion_mm2: number; espesor_ala_mm: number; cemento_minimo_mm: number; conector_seccion_min_mm2: number | null;
                conector_alto_mm: number | null; conector_ancho_mm: number | null; conector_largo_mm: number;
                se_ve_de_frente_mm2: number }[];
        se_ve_de_frente_mm2?: number;
        /** Si se pidió adaptar la base del póntico al reborde (ovoide si comprime): medida con `puente.base_sobre_encia`. */
        base_encia?: { separacion_mediana_mm: number | null; separacion_p10_mm: number | null; penetracion_max_mm: number;
                       adentro_pct: number; separacion_declarada_mm: number; vertices_base: number };
        volumen_mm3: number; cerrada: boolean; piezas: number;
    };
}
export interface EnceradoPieza { fdi: number; origen: string; centro: number[]; /** filas: vestibular, mesial, oclusal */ marco: number[][] }
export interface Encerado {
    aprueba: boolean; avisos: string[]; archivo: string | null; piezas: EnceradoPieza[];
    /** La forma de la biblioteca del encerado (la fija la primera pieza; `null` = la de siempre). */
    forma?: string | null;
    medidas?: Record<string, { estanca: boolean; agrega_max_mm: number; origen: string; penetra_antagonista_mm?: number }>;
    /** Entre cada par de piezas vecinas: cuánto se pisan, o qué tronera queda (null si se pisan). */
    contactos?: { piezas: [number, number]; se_pisan_mm: number; tronera_mm: number | null }[];
    stl?: Record<string, string>;
}

export interface FerulaDisenada {
    aprueba: boolean; avisos: string[]; archivo?: string; stl?: string; estanca?: boolean; volumen_mm3?: number; paso_mm?: number;
    retencion?: { retentivo_antes_mm3: number; entra_mm: number; permitida_mm: number };
    espesor?: { oclusal_min_mm: number | null; oclusal_mediana_mm: number | null; min_mm: number | null; mediana_mm: number | null;
        bajo_minimo: number; minimo_mm: number; donde_bajo_minimo?: number[][] };
    separador?: { min_mm: number | null; mediana_mm: number | null; declarado_mm: number; adentro_del_diente: number; muestra: number } | null;
    antagonista?: { apertura_mm: number; impronta_mm: number; modo?: 'vertical' | 'arco';
        arco?: { giro_grados: number; apertura_incisal_mm: number; apertura_pedida_mm: number | null; hueco_min_mm: number; no_llega_mm: number | null } | null;
        /** la sonrisa removible contra el antagonista: lo que chocaba en la mordida escaneada y, con «cortar», lo cortado */
        en_mordida?: { hueco_min_mm: number; columnas_que_chocan: number; area_que_choca_mm2: number } | null;
        cortado?: { mm_max: number; area_mm2: number; minimo_choca_mm: number; modo?: 'cortar' | 'adaptar' } | null } | null;
    aplanado?: { plano_mm: number; subio_max_mm: number } | null;
    rampa?: { angulo_grados: number; ancho_mm: number; largo_mm: number; sube_max_mm: number; agrega_mm3: number; topa_con_el_antagonista: boolean } | null;
    desoclusion?: Record<'lateral_izquierda' | 'lateral_derecha', { resto_separado_desde_mm: number | null; separacion_al_final_mm: number | null;
        contactos_fuera_de_rampa_al_final: number }> & { fuentes: { montaje: string; condilos: string } };
    fresa?: { diametro_mm: number; puntos_que_no_alcanzaba: number; alivio_mm3: number; alivio_max_mm: number } | null;
    /** La sonrisa removible: cuánto copia el encerado la cara de afuera y cuánto lo pasa la cáscara mínima. */
    encerado?: { piezas: number; copia_p95_mm: number | null; copia_max_mm: number | null; sobresale_max_mm: number;
        sobresale_mediana_mm: number } | null;
    validacion?: { aristas_borde: number; aristas_no_manifold: number; componentes: number; volumen_mm3: number; triangulos: number };
    fuente?: string;
}

/** `barra`: la barra sobre implantes, con lo MEDIDO sobre su malla (no las cotas). */
export interface DiscoAnidado {
    aprueba: boolean;
    avisos: string[];
    puestas: { nombre: string; giro_grados: number; centro_mm: number[]; alto_mm: number; matriz_escaneo_al_disco: number[][] }[];
    no_entran: { nombre: string; motivo: string }[];
    disco: { diametro_mm: number; alto_mm: number; fuente: string };
    separacion_mm: number;
    medido: { separacion_min_mm: number | null; al_borde_min_mm: number | null; paso_mm: number; giros: number };
    conectores?: { aprueba: boolean; avisos: string[]; cotas: { cantidad: number; diametro_mm: number; largo_mm: number; fuente: string };
        piezas: { nombre: string; altura_mm: number; conectores: { desde: number[]; hasta: number[]; libre_a_otra_pieza_mm: number | null; al_borde_mm: number }[] }[];
        medido: { libre_min_mm: number | null; al_borde_min_mm: number | null } };
    archivo: string | null;
    stl: string | null;
    json: string;
}

export interface BarraDisenada {
    aprueba: boolean; avisos: string[]; archivo?: string; stl?: string; estanca?: boolean; volumen_mm3?: number | null; paso_mm?: number;
    eje_comun?: number[]; divergencia_grados?: number[]; largo_mm?: number;
    seccion?: { area_min_mm2: number | null; area_mediana_mm2: number | null; cortes: number; requerida_mm2: number };
    separacion?: { min_mm: number | null; pedida_mm: number };
    validacion?: { aristas_borde: number; aristas_no_manifold: number; componentes: number; volumen_mm3: number; triangulos: number };
    fuente?: string;
    perfil?: string;
    area_analitica_mm2?: number;
    /** Con encerado: el techo recortado a lo más alto del encerado menos el espacio, donde pasa por encima. */
    encerado?: { forma?: 'plano' | 'anatomica'; espacio_pedido_mm: number; espacio_min_mm: number | null; cubierto_mm: number; reducido_mm: number;
                 alto_min_mm: number; fuente: string } | null;
    secundaria?: {
        aprueba: boolean; avisos: string[]; estanca?: boolean; volumen_mm3?: number | null; archivo?: string; stl?: string;
        holgura?: { min_mm: number; arriba_mediana_mm: number | null; pedida_mm: number };
        espesor?: { arriba_mediana_mm: number | null; pedido_mm: number };
        puntos_con_barra_encima?: number; fuente?: string;
    } | null;
}

/** El mapa de distancias de la corona que se mira (`mapa_distancias`): con signo, negativo = se mete. */
/** Las coronas de una arcada (varias a la vez, op `piezas`): la que se diseña y las guardadas. */
export interface PiezasArcada {
    aprueba: boolean;
    avisos: string[];
    /** El FDI de la pieza que ocupa la arcada ahora (con corona colocada); null si está libre. */
    activa?: number | null;
    guardadas?: {
        fdi: number;
        /** Las vistas copiadas al guardarla: `<vista>_<malla>_p<fdi>.drc`. */
        vistas: Partial<Record<'corona' | 'oclusion' | 'solido', string>>;
        /** La más avanzada de las tres, la que se dibuja. */
        ver: string | null;
        /** Lo que dijo «Sólido»: null si no se midió. */
        aprobada: boolean | null;
        margen: number[][] | null;
    }[];
}

export interface MapaDistancias {
    aprueba: boolean;
    avisos: string[];
    pieza?: 'corona' | 'oclusion';
    posiciones?: number[];
    indices?: number[];
    antagonista_mm?: number[] | null;
    vecino_mm?: number[] | null;
    /** Vértices a distancia de contacto donde el signo no se pudo decidir (se informan del lado de afuera). */
    dudoso?: number[];
    minimo_mm?: { antagonista: number | null; vecino: number | null };
    exacta_hasta_mm?: number;
    metodo?: string;
}

export interface Biblioteca {
    origen: string;
    convencion: string;
    coronas: { fdi: number; archivo: string; triangulos: number; error_mm: number }[];
    /** Las formas de la biblioteca (`biblioteca_coronas.instalar_formas`): la misma pieza con otro contorno. */
    formas?: { id: string; nombre: string; carpeta: string; incisivo_11_mm: { mesiodistal: number; alto: number };
               /** A quién nombrar si la forma viene de una fuente con licencia que lo pide (CC BY). */
               credito?: string }[];
}

/** Una pieza del plan de varias piezas (`plan_unidades`, `Motor/unidades.py`). */
export interface UnidadPlan {
    fdi: number;
    tipo: 'corona' | 'pilar' | 'pontico' | 'carilla' | 'incrustacion' | 'cofia';
    material: { nombre: string; fuente: string; puente?: import('./features/solido/materialesFabricante').LimitesPuente | null } | null;
    color: string | null;
    conectado_a: number[];
}
export interface PlanUnidades { aprueba: boolean; avisos: string[]; unidades: UnidadPlan[]; puentes: number[][] }

/** La base del póntico medida contra la encía (`encia_pontico`, `puente.base_sobre_encia`). */
/** `retencion_pilar`: el muñón cortado por su margen y la conicidad de cada pared contra el eje del puente. */
export interface RetencionPilar {
    aprueba: boolean;
    medido?: boolean;
    avisos: string[];
    conicidad?: { sectores: number; min_grados: number; mediana_grados: number; retentivos: number; alto_medido_mm: number };
    referencia?: string;
}
export interface EnciaPontico {
    aprueba: boolean;
    avisos: string[];
    fuente?: string;
    medidas?: { adentro_pct?: number; penetracion_max_mm?: number; separacion_mediana_mm?: number; separacion_p10_mm?: number; puntos?: number };
}
