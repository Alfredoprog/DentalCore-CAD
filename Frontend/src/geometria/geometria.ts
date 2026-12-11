/**
 * EL NÚCLEO GEOMÉTRICO EN EL NAVEGADOR: `Geometria/` (Rust, el núcleo de Apex DentalCraft, GPL-3.0) compilado a
 * WebAssembly. Se carga una sola vez, la primera vez que alguien lo pide, y queda en memoria.
 *
 * `pkg/` lo genera `npm run geometria` (cargo + wasm-bindgen) y no se versiona: es una salida, como `dist/`.
 */
import iniciar, * as rs from './pkg/dentalcore_cad_geometria.js';

let listo: Promise<typeof rs> | null = null;

/** El módulo de Rust, inicializado. Si el .wasm no está compilado, falla diciendo cómo armarlo. */
export function geometria(): Promise<typeof rs> {
    listo ??= iniciar().then(() => rs).catch((e: unknown) => {
        listo = null;   // que el próximo pedido lo vuelva a intentar
        throw new Error(`No se pudo cargar el núcleo geométrico (${(e as Error).message}). Armarlo con \`npm run geometria\`.`);
    });
    return listo;
}

/** Una malla en arreglos planos, lista para un `BufferGeometry` de three.js (mm). */
export interface MallaPlana {
    posiciones: Float32Array;
    indices: Uint32Array;
    normales: Float32Array;
    vertices: number;
    triangulos: number;
}

export function aPlana(m: rs.Malla): MallaPlana {
    const r = { posiciones: m.posiciones, indices: m.indices, normales: m.normales, vertices: m.vertices, triangulos: m.triangulos };
    m.free();   // la memoria de Rust no la junta el recolector de JavaScript
    return r;
}
