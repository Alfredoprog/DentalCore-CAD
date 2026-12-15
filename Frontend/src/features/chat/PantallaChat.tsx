/**
 * EL ASISTENTE (`?pantalla=chat`): lo que se le pidió al CAD desde Claude, ChatGPT u otro asistente, en la ventana.
 *
 * El asistente trabaja sobre el mismo Motor que esta ventana (`chat.ts`): lo que carga la pantalla él lo ve, y lo que
 * diseña él aparece acá. A la izquierda, cada pedido con lo que contestó el Motor —los avisos tal cual, sin
 * reescribirlos—; a la derecha, el último resultado con algo para mirar, o el que se elija de la lista.
 *
 * Lo que se dibuja sale de los nombres que usa el Motor: el escaneo de la malla del pedido es `<malla>.drc` (lo
 * escribe `abrir_malla`), el antagonista igual, y el resultado es su `archivo`.
 */
import { useEffect, useState } from 'react';
import { VolverAlDiseno } from '../navegacion/pantallas';
import { archivoDelMotor, pedir } from '../../motor';
import { LienzoCAD } from '../diseno/LienzoCAD';
import { usePedidosChat, type PedidoChat } from './chat';

const texto = (x: unknown) => (typeof x === 'string' ? x : JSON.stringify(x));
const nombre = (x: unknown) => (typeof x === 'string' && x ? x : null);

function vista(p: PedidoChat) {
    const archivo = nombre(p.resultado?.archivo);
    if (!archivo) return null;
    const malla = nombre(p.args.malla);
    // la malla misma (abrirla, sanearla, editarla): se mira sola, no encima de sí misma
    if (p.op === 'abrir_malla' || !malla || archivo.startsWith(`${malla}.`)) return { url: archivo, pieza: null, antagonista: null };
    const ant = nombre(p.args.antagonista);
    return { url: `${malla}.drc`, pieza: archivo, antagonista: ant ? `${ant}.drc` : null };
}

export function PantallaChat() {
    const pedidos = usePedidosChat();
    const [elegido, setElegido] = useState<number | null>(null);
    const [resumen, setResumen] = useState<Record<string, string>>({});

    // qué hace cada operación, en palabras del Motor (no se copia en el front)
    useEffect(() => {
        void pedir<{ operaciones: Record<string, string> }>('capacidades').then((r) => { if (r.ok) setResumen(r.resultado.operaciones); });
    }, []);

    const conVista = pedidos.filter((p) => vista(p));
    const actual = pedidos.find((p) => p.n === elegido && vista(p)) ?? conVista[conVista.length - 1] ?? null;
    const v = actual && vista(actual);

    return (
        <div className="h-screen flex bg-app text-ink text-[13px]">
            <div className="w-[380px] shrink-0 p-4 space-y-3 overflow-auto border-r border-line">
                <VolverAlDiseno actual="chat" />
                <div className="flex items-center gap-2">
                    <span className="material-symbols-outlined text-acento">smart_toy</span>
                    <div className="flex-1 font-extrabold text-[16px]">Lo que pidió el asistente</div>
                </div>

                {pedidos.length === 0 && (
                    <div id="chat-vacio" className="p-3 rounded-xl bg-surface border border-line space-y-1.5 text-muted">
                        <div className="font-bold text-ink">Todavía no pidió nada</div>
                        <div>Con DentalCore CAD conectado en el asistente (Claude, ChatGPT u otro), lo que le pidas aparece acá: lo que
                            abre, lo que diseña y lo que mide, con los avisos del CAD.</div>
                        <div>Trabaja sobre lo mismo que esta ventana: si abrís un caso acá, el asistente lo ve.</div>
                    </div>
                )}

                <ol id="chat-pedidos" className="space-y-1.5">
                    {[...pedidos].reverse().map((p) => {
                        const avisos = Array.isArray(p.resultado?.avisos) ? (p.resultado.avisos as unknown[]) : [];
                        const aprueba = p.resultado?.aprueba;
                        const mirable = !!vista(p);
                        const sel = actual?.n === p.n;
                        return (
                            <li key={p.n}>
                                <button disabled={!mirable} onClick={() => setElegido(p.n)}
                                        className={`w-full text-left p-2.5 rounded-xl border bg-surface ${sel ? 'border-acento ring-1 ring-acento' : 'border-line'} ${mirable ? 'hover:border-acento' : 'cursor-default'}`}>
                                    <div className="flex items-center gap-1.5">
                                        <span className={`material-symbols-outlined text-[17px] ${!p.ok ? 'text-rose-500' : aprueba === false ? 'text-amber-500' : 'text-emerald-600'}`}>
                                            {!p.ok ? 'error' : aprueba === false ? 'warning' : 'check_circle'}
                                        </span>
                                        <span className="font-bold">{p.op}</span>
                                        {mirable && <span className="material-symbols-outlined text-[15px] text-muted" title="Se puede ver">visibility</span>}
                                        <span className="flex-1" />
                                        <span className="text-[11px] text-muted tabular-nums">{new Date(p.hora).toLocaleTimeString()}</span>
                                    </div>
                                    {resumen[p.op] && <div className="text-[11.5px] text-muted mt-0.5">{resumen[p.op]}</div>}
                                    {p.error && <div className="text-[12px] mt-1 text-rose-600">{p.error}</div>}
                                    {avisos.map((a, k) => <div key={k} className="text-[12px] mt-1">· {texto(a)}</div>)}
                                </button>
                            </li>
                        );
                    })}
                </ol>
            </div>
            <div className="flex-1 relative">
                {v
                    ? <LienzoCAD url={archivoDelMotor(v.url)} pieza={v.pieza && archivoDelMotor(v.pieza)}
                                 antagonista={v.antagonista && archivoDelMotor(v.antagonista)} onClic={null} />
                    : <div className="h-full grid place-items-center text-muted">Lo que diseñe el asistente se va a ver acá.</div>}
            </div>
        </div>
    );
}
