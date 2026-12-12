import React, { useEffect, useState } from 'react';
import { CuerpoLeccion, EnlaceDesdeCero } from './TourCAD';
import type { PasoGuia } from './leccionesCad';

/**
 * LA GUÍA DE LAS PANTALLAS DE TRABAJO (férula, barra, encerado, disco).
 *
 * La misma columna que la del diseño (`GuiaPaso`, mismo cuerpo de lección), con la lista de pasos de la pantalla arriba:
 * esas pantallas no tienen riel de pasos propio, sus bloques van numerados en la columna de la izquierda. La guía sigue
 * sola al primer paso que falta (`sugerido`) y se puede mirar cualquier otro tocándolo.
 */

/** Abierta la primera vez que se entra a la pantalla; después, como la dejó el usuario. */
export function useGuiaAbierta(pantalla: string) {
    const clave = `cad.guia.${pantalla}`;
    const [abierta, setAbierta] = useState(() => localStorage.getItem(clave) !== '0');
    const cambiar = (v: boolean) => {
        try { localStorage.setItem(clave, v ? '1' : '0'); } catch { /* sin almacenamiento: dura lo que la sesión */ }
        setAbierta(v);
    };
    return [abierta, cambiar] as const;
}

/** El botón que abre y cierra la guía, al lado del título de la pantalla. */
export const BotonGuia: React.FC<{ abierta: boolean; onClick: () => void }> = ({ abierta, onClick }) => (
    <button id="boton-guia" onClick={onClick} aria-pressed={abierta} title={abierta ? 'Cerrar la guía' : 'Abrir la guía: qué hacer en cada paso'}
            className={`flex items-center gap-1 pl-2 pr-2.5 h-7 rounded-full text-[12px] font-bold ring-1 ${
                abierta ? 'bg-acento/15 text-acento ring-acento/40' : 'text-acento ring-line hover:bg-acento/10'}`}>
        <span className="material-symbols-outlined text-[17px]">school</span>
        Guía
    </button>
);

export function GuiaTrabajo<P>({ titulo, lecciones, progreso, sugerido, onCerrar }: {
    titulo: string;
    lecciones: PasoGuia<P>[];
    progreso: P;
    sugerido: number;
    onCerrar: () => void;
}) {
    const [i, setI] = useState(sugerido);
    useEffect(() => setI(sugerido), [sugerido]);
    const l = lecciones[i];
    const completo = (x: PasoGuia<P>) => {
        const m = x.queHacer.filter((t) => t.hecho);
        return m.length > 0 && m.every((t) => t.hecho!(progreso));
    };

    return (
        <aside id="guia-trabajo" className="w-[330px] shrink-0 flex flex-col min-h-0 border-r border-line bg-surface"
               style={{ ['--tono' as string]: '14 165 233' }}>
            <div className="px-4 pt-4">
                <div className="flex items-center gap-2">
                    <span className="flex-1 text-[10.5px] font-extrabold uppercase tracking-[0.1em] text-faint">Guía · {titulo}</span>
                    <button onClick={onCerrar} title="Cerrar la guía (se vuelve a abrir con «Guía»)"
                            className="grid place-items-center w-8 h-8 rounded-lg text-muted hover:bg-surface-muted">
                        <span className="material-symbols-outlined text-[19px]">left_panel_close</span>
                    </button>
                </div>
                <ol className="mt-1 space-y-0.5">
                    {lecciones.map((x, k) => {
                        const ok = completo(x);
                        return (
                            <li key={x.titulo}>
                                <button onClick={() => setI(k)} aria-current={k === i ? 'step' : undefined}
                                        className={`w-full flex items-center gap-2 px-2 h-8 rounded-lg text-left text-[12.5px] font-bold ${
                                            k === i ? 'bg-acento/10 text-acento' : 'text-muted hover:bg-surface-muted hover:text-body'}`}>
                                    <span className={`grid place-items-center w-5 h-5 shrink-0 rounded-full text-[10.5px] font-extrabold ${
                                        ok ? 'bg-emerald-500 text-white' : k === i ? 'bg-acento/20 text-acento' : 'bg-surface-muted'}`}>
                                        {ok ? <span className="material-symbols-outlined text-[14px]">check</span> : k + 1}
                                    </span>
                                    <span className="material-symbols-outlined text-[17px]">{x.icono}</span>
                                    <span className="truncate">{x.titulo}</span>
                                </button>
                            </li>
                        );
                    })}
                </ol>
            </div>
            <CuerpoLeccion key={i} leccion={l} progreso={progreso} />
            <div className="p-3 border-t border-line flex flex-col gap-2">
                <div className="flex items-center gap-2">
                    <button onClick={() => setI((n) => n - 1)} disabled={i === 0}
                            className="h-8 px-3 rounded-lg text-[12.5px] font-bold text-muted hover:bg-surface-muted disabled:opacity-0">Anterior</button>
                    <div className="flex-1" />
                    {i < lecciones.length - 1 && (
                        <button onClick={() => setI((n) => n + 1)}
                                className="h-8 px-3 rounded-lg text-[12.5px] font-bold text-acento hover:bg-acento/10 flex items-center gap-1">
                            Paso {i + 2}: {lecciones[i + 1].titulo}
                            <span className="material-symbols-outlined text-[17px]">arrow_forward</span>
                        </button>
                    )}
                </div>
                <EnlaceDesdeCero />
            </div>
        </aside>
    );
}
