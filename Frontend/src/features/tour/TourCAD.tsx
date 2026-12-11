import React, { useEffect, useLayoutEffect, useState } from 'react';
import { createPortal } from 'react-dom';
import { PASOS } from '../diseno/pasosCad';
import type { PasoCadId } from '../diseno/pasosCad';
import { LECCIONES, RECORRIDO } from './leccionesCad';
import type { Progreso } from './leccionesCad';

/**
 * EL TOUR GUIADO: bienvenida → recorrido por la pantalla → guía del paso.
 *
 * La guía es una COLUMNA del layout y no una tarjeta flotante: flotando tapaba justo lo que explicaba (la lista de
 * archivos en «Caso», los paneles de «Oclusión» y «Puente»). Achica el lienzo mientras está abierta y se minimiza.
 */

export type ModoTour = 'bienvenida' | 'recorrido' | 'guia' | null;

export const TOUR_VISTO = 'cad.tour.visto';

const ATAJOS: [string, string, string][] = [
    ['mouse', 'Botón izquierdo + arrastrar', 'girar la pieza'],
    ['pan_tool', 'Botón derecho + arrastrar', 'desplazar la vista'],
    ['zoom_in', 'Rueda (o pellizco en el trackpad)', 'acercar y alejar'],
    ['ads_click', 'Un clic, sin arrastrar', 'marcar un punto'],
];

export const BienvenidaCAD: React.FC<{ onModo: (m: ModoTour) => void }> = ({ onModo }) => (
    <div className="fixed inset-0 z-[60] grid place-items-center bg-[rgb(8_20_52/0.45)] backdrop-blur-[3px] p-6">
        <div className="entra w-full max-w-[860px] grid grid-cols-[300px_1fr] overflow-hidden rounded-[28px] bg-surface shadow-[var(--sombra-flota)]">
            <div className="relative p-7 text-white overflow-hidden"
                 style={{ background: 'linear-gradient(150deg, #0a2b74 0%, #0d3d9e 55%, #1d5fd6 100%)' }}>
                <div className="pointer-events-none absolute -top-20 -right-16 w-64 h-64 rounded-full bg-sky-300/25 blur-3xl" />
                <span className="relative grid place-items-center w-12 h-12 rounded-2xl bg-white/15 ring-1 ring-white/25">
                    <span className="material-symbols-outlined text-[28px]">school</span>
                </span>
                <h2 className="relative mt-5 text-[26px] leading-[1.1] font-extrabold tracking-tight">Diseñá tu primera corona</h2>
                <p className="relative mt-3 text-[13px] text-white/80 leading-relaxed">
                    Esta guía te lleva paso a paso, desde los escaneos del paciente hasta el archivo para el laboratorio. No hace
                    falta experiencia previa en diseño digital.
                </p>
                <ol className="relative mt-6 space-y-1.5">
                    {PASOS.map((p, i) => (
                        <li key={p.id} className="flex items-center gap-2.5 text-[12.5px] font-semibold">
                            <span className="grid place-items-center w-6 h-6 rounded-full bg-white/15 text-[11px] font-extrabold">{i + 1}</span>
                            <span className="material-symbols-outlined text-[16px] text-white/70">{p.icono}</span>
                            {p.titulo}
                        </li>
                    ))}
                </ol>
            </div>

            <div className="p-7 flex flex-col gap-5">
                <section>
                    <h3 className="text-[11px] font-extrabold uppercase tracking-[0.1em] text-acento">Qué vas a necesitar</h3>
                    <ul className="mt-2 space-y-1.5 text-[13px] text-body">
                        <li className="flex gap-2"><span className="material-symbols-outlined text-[18px] text-acento">check_circle</span>
                            El escaneo intraoral de la arcada con el diente ya preparado (archivo STL, PLY u OBJ).</li>
                        <li className="flex gap-2"><span className="material-symbols-outlined text-[18px] text-acento">check_circle</span>
                            El escaneo de la arcada antagonista y, si lo hay, el registro de mordida.</li>
                        <li className="flex gap-2"><span className="material-symbols-outlined text-[18px] text-faint">add_circle</span>
                            <span><b>Sólo para carillas:</b> el escaneo del diente antes de tallar (Pre-Op) o un encerado.</span></li>
                    </ul>
                </section>

                <section>
                    <h3 className="text-[11px] font-extrabold uppercase tracking-[0.1em] text-acento">Cómo se mueve la vista 3D</h3>
                    <div className="mt-2 grid grid-cols-2 gap-2">
                        {ATAJOS.map(([ic, gesto, hace]) => (
                            <div key={gesto} className="flex items-center gap-2.5 p-2.5 rounded-2xl bg-surface-muted">
                                <span className="grid place-items-center w-9 h-9 shrink-0 rounded-xl bg-white text-acento shadow-[var(--sombra-isla)]">
                                    <span className="material-symbols-outlined text-[20px]">{ic}</span>
                                </span>
                                <span className="min-w-0">
                                    <span className="block text-[11.5px] font-bold text-body leading-tight">{gesto}</span>
                                    <span className="block text-[11.5px] text-muted leading-tight">{hace}</span>
                                </span>
                            </div>
                        ))}
                    </div>
                </section>

                <section className="flex gap-2.5 p-3 rounded-2xl bg-sky-50 ring-1 ring-sky-100 text-[12.5px] text-body leading-relaxed">
                    <span className="material-symbols-outlined text-[20px] text-acento">info</span>
                    <span>
                        El programa <b>nunca inventa un valor</b>. Lo que depende del material o del laboratorio (espacio de cemento,
                        espesores, holguras) lo cargás vos, con su fuente. Si algo no está bien, el programa avisa qué corregir y no
                        deja exportar.
                    </span>
                </section>

                <div className="mt-auto flex items-center gap-2">
                    <button onClick={() => onModo('recorrido')} className="levita h-11 px-5 rounded-2xl btn-primario font-bold text-[14px] flex items-center gap-2">
                        <span className="material-symbols-outlined text-[20px]">tour</span>
                        Empezar el recorrido
                    </button>
                    <button onClick={() => onModo('guia')} className="h-11 px-4 rounded-2xl text-[13px] font-bold text-acento hover:bg-surface-muted">
                        Ir directo a la guía
                    </button>
                    <div className="flex-1" />
                    <button onClick={() => onModo(null)} className="h-11 px-3 rounded-2xl text-[13px] font-semibold text-muted hover:text-body">
                        Ahora no
                    </button>
                </div>
            </div>
        </div>
    </div>
);

/** El recorrido: oscurece todo menos la zona marcada con `data-tour`, y una tarjeta al lado la explica. */
export const RecorridoCAD: React.FC<{ onModo: (m: ModoTour) => void }> = ({ onModo }) => {
    const [i, setI] = useState(0);
    const [r, setR] = useState<DOMRect | null>(null);
    const parada = RECORRIDO[i];

    useLayoutEffect(() => {
        const medir = () => setR(document.querySelector(`[data-tour="${parada.zona}"]`)?.getBoundingClientRect() ?? null);
        medir();
        window.addEventListener('resize', medir);
        return () => window.removeEventListener('resize', medir);
    }, [parada.zona]);

    useEffect(() => {
        const tecla = (e: KeyboardEvent) => {
            if (e.key === 'Escape') onModo(null);
            if (e.key === 'ArrowRight') setI((n) => Math.min(n + 1, RECORRIDO.length - 1));
            if (e.key === 'ArrowLeft') setI((n) => Math.max(n - 1, 0));
        };
        window.addEventListener('keydown', tecla);
        return () => window.removeEventListener('keydown', tecla);
    }, [onModo]);

    const W = 360, PAD = 8;
    const vw = window.innerWidth, vh = window.innerHeight;
    // Dónde va la tarjeta: debajo si entra, si no arriba, si no a la izquierda; adentro si la zona es casi toda la pantalla.
    let pos: React.CSSProperties = { left: (vw - W) / 2, top: vh / 3 };
    if (r) {
        const x = Math.min(Math.max(r.left + r.width / 2 - W / 2, 16), vw - W - 16);
        if (r.height > vh * 0.5 && r.width > vw * 0.4) pos = { left: r.left + (r.width - W) / 2, top: r.top + r.height / 2 - 110 };
        else if (r.height > vh * 0.5) pos = { left: Math.max(r.left - W - 24, 16), top: r.top + 40 };
        else if (r.bottom + 260 < vh) pos = { left: x, top: r.bottom + PAD + 14 };
        else pos = { left: x, bottom: vh - r.top + PAD + 14 };
    }
    const ultima = i === RECORRIDO.length - 1;

    return (
        <div className="fixed inset-0 z-[60]">
            {/* atrapa los clics: durante el recorrido no se toca la pantalla de abajo */}
            <div className="absolute inset-0" onClick={(e) => e.stopPropagation()} />
            {r && (
                <div className="absolute rounded-[22px] ring-2 ring-white/90 transition-all duration-300 ease-out pointer-events-none"
                     style={{ left: r.left - PAD, top: r.top - PAD, width: r.width + 2 * PAD, height: r.height + 2 * PAD,
                              boxShadow: '0 0 0 9999px rgb(8 20 52 / 0.58), 0 0 0 6px rgb(56 189 248 / 0.35)' }} />
            )}
            <div key={i} className="entra absolute rounded-[22px] bg-surface p-5 shadow-[var(--sombra-flota)]" style={{ width: W, ...pos }}>
                <div className="flex items-center gap-2">
                    <span className="px-2 h-[22px] grid place-items-center rounded-full bg-sky-50 text-acento text-[11px] font-extrabold tabular-nums">
                        {i + 1} / {RECORRIDO.length}
                    </span>
                    <span className="flex gap-1">
                        {RECORRIDO.map((_, k) => (
                            <span key={k} className={`h-1.5 rounded-full transition-all ${k === i ? 'w-5 bg-acento' : k < i ? 'w-1.5 bg-acento/50' : 'w-1.5 bg-line'}`} />
                        ))}
                    </span>
                    <div className="flex-1" />
                    <button onClick={() => onModo(null)} title="Salir del recorrido (Esc)" className="grid place-items-center w-7 h-7 rounded-lg text-muted hover:bg-surface-muted">
                        <span className="material-symbols-outlined text-[18px]">close</span>
                    </button>
                </div>
                <h3 className="mt-3 text-[17px] font-extrabold tracking-tight text-body">{parada.titulo}</h3>
                <p className="mt-1.5 text-[13px] leading-relaxed text-muted">{parada.texto}</p>
                <div className="mt-4 flex items-center gap-2">
                    <button onClick={() => setI((n) => n - 1)} disabled={i === 0}
                            className="h-9 px-3 rounded-xl text-[13px] font-bold text-muted hover:bg-surface-muted disabled:opacity-0">
                        Atrás
                    </button>
                    <div className="flex-1" />
                    <button onClick={() => (ultima ? onModo('guia') : setI((n) => n + 1))}
                            className="levita h-9 px-4 rounded-xl btn-primario text-[13px] font-bold flex items-center gap-1.5">
                        {ultima ? 'Abrir la guía del paso' : 'Siguiente'}
                        <span className="material-symbols-outlined text-[18px]">{ultima ? 'school' : 'arrow_forward'}</span>
                    </button>
                </div>
            </div>
        </div>
    );
};

type Pestana = 'hacer' | 'para' | 'conceptos' | 'errores';
const PESTANAS: [Pestana, string, string][] = [
    ['hacer', 'Qué hacer', 'checklist'],
    ['para', 'Para qué sirve', 'lightbulb'],
    ['conceptos', 'Conceptos', 'menu_book'],
    ['errores', 'Errores', 'report'],
];

/** La guía del paso actual: una columna entre el riel y el lienzo. */
export const GuiaPaso: React.FC<{
    activo: PasoCadId;
    tono: string;
    progreso: Progreso;
    onModo: (m: ModoTour) => void;
    onIrA: (p: PasoCadId) => void;
}> = ({ activo, tono, progreso, onModo, onIrA }) => {
    const [pestana, setPestana] = useState<Pestana>('hacer');
    const [grande, setGrande] = useState(false);
    const [nv, setNv] = useState(0);
    useEffect(() => { setPestana('hacer'); setNv(0); }, [activo]);
    useEffect(() => {
        if (!grande) return;
        const t = (e: KeyboardEvent) => e.key === 'Escape' && setGrande(false);
        window.addEventListener('keydown', t);
        return () => window.removeEventListener('keydown', t);
    }, [grande]);

    const idx = PASOS.findIndex((p) => p.id === activo);
    const paso = PASOS[idx];
    const sig = PASOS[idx + 1];
    const l = LECCIONES[activo];
    const medibles = l.queHacer.filter((t) => t.hecho);
    const hechas = medibles.filter((t) => t.hecho!(progreso)).length;
    const listo = progreso.confirmados.has(activo);
    const video = l.videos?.[Math.min(nv, l.videos.length - 1)];

    return (
        <aside data-tour="guia-columna" className="entra isla w-[340px] shrink-0 flex flex-col min-h-0 !rounded-[22px] overflow-hidden"
               style={{ ['--tono' as string]: tono }}>
            <div className="p-4 pb-3 border-b border-line">
                <div className="flex items-center gap-2.5">
                    <span className="chip-tono grid place-items-center w-10 h-10 rounded-2xl">
                        <span className="material-symbols-outlined text-[22px]">{paso.icono}</span>
                    </span>
                    <span className="flex-1 min-w-0">
                        <span className="block text-[10.5px] font-extrabold uppercase tracking-[0.1em] text-faint">
                            Guía · paso {idx + 1} de {PASOS.length}
                        </span>
                        <span className="block text-[18px] font-extrabold tracking-tight text-body leading-tight">{paso.titulo}</span>
                    </span>
                    <button onClick={() => onModo(null)} title="Cerrar la guía (se vuelve a abrir con «Guía» arriba)"
                            className="grid place-items-center w-8 h-8 rounded-lg text-muted hover:bg-surface-muted">
                        <span className="material-symbols-outlined text-[19px]">left_panel_close</span>
                    </button>
                </div>
                <p className="mt-2.5 text-[12.5px] leading-snug text-body">{l.objetivo}</p>
                {video && (
                    <>
                        <button onClick={() => setGrande(true)} title="Ver el video más grande, con controles"
                                className="group relative mt-3 block w-full overflow-hidden rounded-2xl ring-1 ring-line bg-surface-muted">
                            <video key={video.src} src={import.meta.env.BASE_URL + video.src} autoPlay muted loop playsInline className="block w-full" />
                            <span className="absolute top-2 right-2 grid place-items-center w-7 h-7 rounded-lg bg-black/45 text-white opacity-80 group-hover:opacity-100">
                                <span className="material-symbols-outlined text-[17px]">open_in_full</span>
                            </span>
                        </button>
                        {l.videos!.length > 1 && (
                            <div className="mt-2 flex gap-1.5">
                                {l.videos!.map((v, k) => (
                                    <button key={v.src} onClick={() => setNv(k)}
                                            className={`flex-1 h-7 rounded-lg text-[11px] font-bold flex items-center justify-center gap-1 ${
                                                k === nv ? 'bg-sky-50 text-acento ring-1 ring-sky-200' : 'text-muted hover:bg-surface-muted'}`}>
                                        <span className="material-symbols-outlined text-[15px]">play_circle</span>
                                        {k + 1}. {v.titulo}
                                    </button>
                                ))}
                            </div>
                        )}
                    </>
                )}
                {medibles.length > 0 && (
                    <div className="mt-3 flex items-center gap-2">
                        <span className="flex-1 h-1.5 rounded-full bg-surface-muted overflow-hidden">
                            <span className="block h-full rounded-full bg-gradient-to-r from-emerald-400 to-emerald-500 transition-all duration-500"
                                  style={{ width: `${(hechas / medibles.length) * 100}%` }} />
                        </span>
                        <span className="text-[11px] font-bold tabular-nums text-muted">{hechas}/{medibles.length}</span>
                    </div>
                )}
            </div>

            <div className="flex gap-1 px-3 pt-2.5" role="tablist">
                {PESTANAS.map(([k, t, ic]) => (
                    <button key={k} role="tab" aria-selected={pestana === k} onClick={() => setPestana(k)} title={t}
                            className={`flex-1 flex flex-col items-center gap-0.5 py-1.5 rounded-xl text-[10.5px] font-bold ${
                                pestana === k ? 'bg-sky-50 text-acento' : 'text-muted hover:text-body hover:bg-surface-muted'}`}>
                        <span className="material-symbols-outlined text-[18px]">{ic}</span>
                        {t}
                    </button>
                ))}
            </div>

            <div className="flex-1 min-h-0 overflow-y-auto px-4 py-3 text-[12.5px] leading-relaxed text-body">
                {pestana === 'hacer' && (
                    <>
                        <ol className="space-y-2">
                            {l.queHacer.map((t, k) => {
                                const ok = t.hecho?.(progreso) ?? false;
                                return (
                                    <li key={k} className={`flex gap-2.5 p-2 rounded-xl transition-colors ${ok ? 'bg-emerald-50/70' : ''}`}>
                                        <span className={`grid place-items-center w-6 h-6 shrink-0 rounded-full text-[11px] font-extrabold ${
                                            ok ? 'bg-emerald-500 text-white' : t.hecho ? 'chip-tono' : 'bg-surface-muted text-muted'}`}>
                                            {ok ? <span className="material-symbols-outlined text-[15px]">check</span> : k + 1}
                                        </span>
                                        <span className={ok ? 'text-muted' : ''}>{t.texto}</span>
                                    </li>
                                );
                            })}
                        </ol>
                        <p className="mt-3 flex gap-1.5 text-[11px] text-faint">
                            <span className="material-symbols-outlined text-[15px]">auto_awesome</span>
                            Los números de color se tildan solos cuando el programa detecta que lo hiciste; los grises son indicaciones.
                        </p>
                    </>
                )}
                {pestana === 'para' && (
                    <div className="space-y-2.5">{l.paraQue.map((t, k) => <p key={k}>{t}</p>)}</div>
                )}
                {pestana === 'conceptos' && (
                    <dl className="space-y-2">
                        {l.conceptos.map((c) => (
                            <div key={c.termino} className="p-2.5 rounded-xl bg-surface-muted">
                                <dt className="font-extrabold text-body">{c.termino}</dt>
                                <dd className="text-muted">{c.def}</dd>
                            </div>
                        ))}
                    </dl>
                )}
                {pestana === 'errores' && (
                    <ul className="space-y-2">
                        {l.errores.map((t, k) => (
                            <li key={k} className="flex gap-2 p-2.5 rounded-xl bg-amber-50 ring-1 ring-amber-100">
                                <span className="material-symbols-outlined text-[18px] text-aviso">warning</span>
                                <span>{t}</span>
                            </li>
                        ))}
                    </ul>
                )}
            </div>

            <div className="p-3 border-t border-line flex flex-col gap-2">
                {listo && sig && (
                    <button onClick={() => onIrA(sig.id)}
                            className="levita h-10 rounded-xl btn-primario text-[13px] font-bold flex items-center justify-center gap-1.5">
                        Paso hecho · seguir con «{sig.titulo}»
                        <span className="material-symbols-outlined text-[18px]">arrow_forward</span>
                    </button>
                )}
                {listo && !sig && (
                    <div className="h-10 rounded-xl bg-emerald-50 text-ok text-[13px] font-bold flex items-center justify-center gap-1.5">
                        <span className="material-symbols-outlined text-[18px]">celebration</span>
                        Caso terminado
                    </div>
                )}
                <button onClick={() => onModo('recorrido')} className="text-[11.5px] font-bold text-acento hover:underline self-center">
                    Ver de nuevo el recorrido por la pantalla
                </button>
            </div>
            {/* Portal a la raíz `.estudio`: la animación de entrada de la columna le pone `transform`, y un `fixed` adentro
                queda encerrado en la columna en vez de cubrir la pantalla. */}
            {grande && video && createPortal(
                <div className="fixed inset-0 z-[60] grid place-items-center bg-[rgb(8_20_52/0.7)] backdrop-blur-[3px] p-8" onClick={() => setGrande(false)}>
                    <div className="entra relative w-full max-w-[1100px]" onClick={(e) => e.stopPropagation()}>
                        <video src={import.meta.env.BASE_URL + video.src} autoPlay loop controls playsInline className="block w-full rounded-[22px] shadow-[var(--sombra-flota)]" />
                        <button onClick={() => setGrande(false)} title="Cerrar"
                                className="absolute -top-3 -right-3 grid place-items-center w-9 h-9 rounded-full bg-white text-body shadow-lg">
                            <span className="material-symbols-outlined text-[20px]">close</span>
                        </button>
                    </div>
                </div>,
                document.querySelector('.estudio') ?? document.body,
            )}
        </aside>
    );
};
