import { useSyncExternalStore } from 'react';
import { irA } from '../navegacion/pantallas';

/**
 * LO QUE PIDE EL ASISTENTE, VISTO EN LA VENTANA.
 *
 * El conector del chat (`Integraciones/mcp/`) le habla al mismo Motor que la pantalla, por el puente (`puente.json`).
 * Cada pedido suyo llega acá con su respuesta: en la app de escritorio como el evento `dentalcore-chat` que dispara
 * Tauri, y en desarrollo por el canal de Vite. Se escucha desde que arranca la app, no desde que se abre la pantalla
 * del chat: el primer diseño que manda el asistente es el que la abre.
 *
 * Sólo un resultado con algo para mirar (`vista`) cambia de pantalla. Una consulta (qué hay cargado, qué es cada
 * archivo) no le saca la pantalla a quien está trabajando.
 */
export interface PedidoChat {
    n: number;
    hora: number;
    op: string;
    args: Record<string, unknown>;
    ok: boolean;
    resultado: Record<string, unknown> | null;
    error: string | null;
}

interface Llegada {
    op?: unknown;
    args?: unknown;
    respuesta?: { ok?: boolean; resultado?: unknown; error?: string };
}

export interface Vista {
    url: string;
    pieza: string | null;
    antagonista: string | null;
    margen: number[][] | null;
    anclajes: number[][] | null;
}

const nombre = (x: unknown) => (typeof x === 'string' && x ? x : null);
const puntos = (x: unknown) => (Array.isArray(x) && x.length > 1 && x.every((q) => Array.isArray(q) && q.length === 3) ? (x as number[][]) : null);

/** Lo que se dibuja de un pedido, con los nombres que usa el Motor: el escaneo de la malla del pedido es `<malla>.drc`
 *  (lo escribe `abrir_malla`), el antagonista igual, el resultado es su `archivo` y un margen son sus `puntos`. */
export function vista(p: PedidoChat): Vista | null {
    const malla = nombre(p.args.malla);
    const margen = p.op === 'margen' ? puntos(p.resultado?.puntos) : null;
    if (margen && malla) return { url: `${malla}.drc`, pieza: null, antagonista: null, margen, anclajes: puntos(p.resultado?.anclajes) };
    const archivo = nombre(p.resultado?.archivo);
    if (!archivo) return null;
    // la malla misma (abrirla, sanearla, editarla): se mira sola, no encima de sí misma
    if (p.op === 'abrir_malla' || !malla || archivo.startsWith(`${malla}.`)) return { url: archivo, pieza: null, antagonista: null, margen: null, anclajes: null };
    const ant = nombre(p.args.antagonista);
    return { url: `${malla}.drc`, pieza: archivo, antagonista: ant ? `${ant}.drc` : null, margen: null, anclajes: null };
}

let lista: PedidoChat[] = [];
let n = 0;
const oyentes = new Set<() => void>();

function recibir(d: Llegada) {
    // «qué hay cargado» y «cómo se usa» los pregunta el conector para ubicarse: no es algo que el asistente haya hecho
    if (d.op === 'capacidades' || d.op === 'ayuda') return;
    const r = d.respuesta ?? {};
    const resultado = r.ok && r.resultado && typeof r.resultado === 'object' ? (r.resultado as Record<string, unknown>) : null;
    const pedido: PedidoChat = {
        n: ++n,
        hora: Date.now(),
        op: String(d.op ?? '?'),
        args: d.args && typeof d.args === 'object' ? (d.args as Record<string, unknown>) : {},
        ok: !!r.ok,
        resultado,
        error: r.ok ? null : String(r.error ?? 'sin respuesta del Motor'),
    };
    lista = [...lista, pedido].slice(-200);
    oyentes.forEach((f) => f());
    if (vista(pedido) && new URLSearchParams(location.search).get('pantalla') !== 'chat') irA('chat');
}

if (typeof window !== 'undefined') {
    window.addEventListener('dentalcore-chat', (e) => recibir((e as CustomEvent<Llegada>).detail ?? {}));
    import.meta.hot?.on('dentalcore:chat', recibir);
}

const suscribir = (f: () => void) => { oyentes.add(f); return () => { oyentes.delete(f); }; };

/** Los pedidos del asistente en esta sesión de la ventana, del primero al último. */
export const usePedidosChat = () => useSyncExternalStore(suscribir, () => lista);
