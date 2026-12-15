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
 * Sólo un resultado con algo para mirar (`archivo`, la malla que escribió el Motor) cambia de pantalla. Una consulta
 * (qué hay cargado, qué es cada archivo) no le saca la pantalla a quien está trabajando.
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

let lista: PedidoChat[] = [];
let n = 0;
const oyentes = new Set<() => void>();

function recibir(d: Llegada) {
    // «qué hay cargado» lo pregunta el conector para ubicarse: no es algo que el asistente haya hecho
    if (d.op === 'capacidades') return;
    const r = d.respuesta ?? {};
    const resultado = r.ok && r.resultado && typeof r.resultado === 'object' ? (r.resultado as Record<string, unknown>) : null;
    lista = [...lista, {
        n: ++n,
        hora: Date.now(),
        op: String(d.op ?? '?'),
        args: d.args && typeof d.args === 'object' ? (d.args as Record<string, unknown>) : {},
        ok: !!r.ok,
        resultado,
        error: r.ok ? null : String(r.error ?? 'sin respuesta del Motor'),
    }].slice(-200);
    oyentes.forEach((f) => f());
    if (typeof resultado?.archivo === 'string' && new URLSearchParams(location.search).get('pantalla') !== 'chat') irA('chat');
}

if (typeof window !== 'undefined') {
    window.addEventListener('dentalcore-chat', (e) => recibir((e as CustomEvent<Llegada>).detail ?? {}));
    import.meta.hot?.on('dentalcore:chat', recibir);
}

const suscribir = (f: () => void) => { oyentes.add(f); return () => { oyentes.delete(f); }; };

/** Los pedidos del asistente en esta sesión de la ventana, del primero al último. */
export const usePedidosChat = () => useSyncExternalStore(suscribir, () => lista);
