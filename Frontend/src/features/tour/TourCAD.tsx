import { irA } from '../navegacion/pantallas';
import React, { useEffect, useLayoutEffect, useState } from 'react';
import { createPortal } from 'react-dom';
import { PASOS } from '../diseno/pasosCad';
import type { PasoCadId } from '../diseno/pasosCad';
import { LECCIONES, RECORRIDO } from './leccionesCad';
import type { Leccion, Progreso } from './leccionesCad';
import { DESDE_CERO } from './leccionesDesdeCero';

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

export const BienvenidaCAD: React.FC<{ onModo: (m: ModoTour) => void }> = ({ onModo }) => {
    const [cero, setCero] = useState(false);
    return (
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

                    <button onClick={() => setCero(true)}
                            className="levita flex items-center gap-3 p-3 rounded-2xl bg-white ring-1 ring-sky-200 hover:bg-sky-50 text-left text-[12.5px] text-body leading-snug">
                        <span className="grid place-items-center w-9 h-9 shrink-0 rounded-xl bg-sky-50 text-acento">
                            <span className="material-symbols-outlined text-[20px]">school</span>
                        </span>
                        <span className="flex-1">
                            <b>¿Nunca usaste un programa de diseño dental?</b> Empezá por «Desde cero»: qué es el escaneo, cómo moverte en
                            3D, qué es cada trabajo y un glosario.
                        </span>
                        <span className="material-symbols-outlined text-[20px] text-acento">arrow_forward</span>
                    </button>

                    <button id="bienvenida-manual" onClick={() => { onModo(null); irA('manual'); }}
                            className="levita flex items-center gap-3 p-3 rounded-2xl bg-white ring-1 ring-amber-200 hover:bg-amber-50 text-left text-[12.5px] text-body leading-snug">
                        <span className="grid place-items-center w-9 h-9 shrink-0 rounded-xl bg-amber-50 text-aviso">
                            <span className="material-symbols-outlined text-[20px]">menu_book</span>
                        </span>
                        <span className="flex-1">
                            <b>Introducción a la odontología digital.</b> El manual: escaneo, archivos, diseño, materiales, fresado e
                            impresión, con piezas para tocar, preguntas y las fuentes de cada dato.
                        </span>
                        <span className="material-symbols-outlined text-[20px] text-aviso">arrow_forward</span>
                    </button>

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
            {cero && <DesdeCero onCerrar={() => setCero(false)} />}
        </div>
    );
};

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

/** Adónde van los portales: a la raíz `.estudio` (ahí viven las variables del tema) o, en las otras pantallas, al `body`. */
const raiz = () => document.querySelector('.estudio') ?? document.body;

/**
 * El cuerpo de una lección: objetivo, video, avance, las cuatro pestañas y su contenido. Lo comparten la guía del diseño,
 * la de las otras pantallas y «Desde cero». Devuelve hermanos de un contenedor en columna; quien lo usa le pone `key`
 * con el paso, así al cambiar de paso vuelve a «Qué hacer» y al primer video.
 */
export function CuerpoLeccion<P>({ leccion: l, progreso }: { leccion: Leccion<P>; progreso: P }) {
    const [pestana, setPestana] = useState<Pestana>('hacer');
    const [grande, setGrande] = useState(false);
    const [nv, setNv] = useState(0);
    useEffect(() => {
        if (!grande) return;
        const t = (e: KeyboardEvent) => e.key === 'Escape' && setGrande(false);
        window.addEventListener('keydown', t);
        return () => window.removeEventListener('keydown', t);
    }, [grande]);

    const medibles = l.queHacer.filter((t) => t.hecho);
    const hechas = medibles.filter((t) => t.hecho!(progreso)).length;
    const video = l.videos?.length ? l.videos[Math.min(nv, l.videos.length - 1)] : undefined;

    return (
        <>
            <div className="px-4 pb-3 border-b border-line">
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
                                                k === nv ? 'bg-acento/10 text-acento ring-1 ring-acento/25' : 'text-muted hover:bg-surface-muted'}`}>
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
                                pestana === k ? 'bg-acento/10 text-acento' : 'text-muted hover:text-body hover:bg-surface-muted'}`}>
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
                                    <li key={k} className={`flex gap-2.5 p-2 rounded-xl transition-colors ${ok ? 'bg-ok/10' : ''}`}>
                                        <span className={`grid place-items-center w-6 h-6 shrink-0 rounded-full text-[11px] font-extrabold ${
                                            ok ? 'bg-emerald-500 text-white' : t.hecho ? 'chip-tono' : 'bg-surface-muted text-muted'}`}>
                                            {ok ? <span className="material-symbols-outlined text-[15px]">check</span> : k + 1}
                                        </span>
                                        <span className={ok ? 'text-muted' : ''}>{t.texto}</span>
                                    </li>
                                );
                            })}
                        </ol>
                        {medibles.length > 0 && (
                            <p className="mt-3 flex gap-1.5 text-[11px] text-faint">
                                <span className="material-symbols-outlined text-[15px]">auto_awesome</span>
                                Los números de color se tildan solos cuando el programa detecta que lo hiciste; los grises son indicaciones.
                            </p>
                        )}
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
                            <li key={k} className="flex gap-2 p-2.5 rounded-xl bg-aviso/10 ring-1 ring-aviso/20">
                                <span className="material-symbols-outlined text-[18px] text-aviso">warning</span>
                                <span>{t}</span>
                            </li>
                        ))}
                    </ul>
                )}
            </div>
            {/* Portal: la animación de entrada de la columna le pone `transform`, y un `fixed` adentro quedaría encerrado en
                la columna en vez de cubrir la pantalla. */}
            {grande && video && createPortal(
                <div className="fixed inset-0 z-[70] grid place-items-center bg-[rgb(8_20_52/0.7)] backdrop-blur-[3px] p-8" onClick={() => setGrande(false)}>
                    <div className="entra relative w-full max-w-[1100px]" onClick={(e) => e.stopPropagation()}>
                        <video src={import.meta.env.BASE_URL + video.src} autoPlay loop controls playsInline className="block w-full rounded-[22px] shadow-2xl" />
                        <button onClick={() => setGrande(false)} title="Cerrar"
                                className="absolute -top-3 -right-3 grid place-items-center w-9 h-9 rounded-full bg-white text-body shadow-lg">
                            <span className="material-symbols-outlined text-[20px]">close</span>
                        </button>
                    </div>
                </div>,
                raiz(),
            )}
        </>
    );
}

/** El enlace al capítulo «Desde cero», al pie de cada guía. */
export const EnlaceDesdeCero: React.FC = () => {
    const [abierto, setAbierto] = useState(false);
    return (
        <>
            <button onClick={() => setAbierto(true)} className="text-[11.5px] font-bold text-acento hover:underline self-center flex items-center gap-1">
                <span className="material-symbols-outlined text-[16px]">school</span>
                Nunca usé un CAD: empezar desde cero
            </button>
            {abierto && <DesdeCero onCerrar={() => setAbierto(false)} />}
        </>
    );
};

/** «Desde cero»: las lecciones para quien nunca usó un programa de diseño dental, en una ventana sobre la pantalla. */
export const DesdeCero: React.FC<{ onCerrar: () => void }> = ({ onCerrar }) => {
    const [i, setI] = useState(0);
    useEffect(() => {
        const t = (e: KeyboardEvent) => e.key === 'Escape' && onCerrar();
        window.addEventListener('keydown', t);
        return () => window.removeEventListener('keydown', t);
    }, [onCerrar]);
    const l = DESDE_CERO[i];
    return createPortal(
        <div className="fixed inset-0 z-[65] grid place-items-center bg-[rgb(8_20_52/0.45)] backdrop-blur-[3px] p-6" onClick={onCerrar}>
            <div className="entra w-full max-w-[920px] h-[min(640px,88vh)] grid grid-cols-[250px_1fr] overflow-hidden rounded-[28px] bg-surface text-body shadow-2xl"
                 onClick={(e) => e.stopPropagation()} style={{ ['--tono' as string]: '14 165 233' }}>
                <nav className="p-4 flex flex-col gap-1 text-white overflow-y-auto"
                     style={{ background: 'linear-gradient(150deg, #0a2b74 0%, #0d3d9e 55%, #1d5fd6 100%)' }}>
                    <span className="px-2 text-[10.5px] font-extrabold uppercase tracking-[0.1em] text-white/70">Desde cero</span>
                    <span className="px-2 mb-2 text-[18px] font-extrabold tracking-tight leading-tight">Lo básico antes de diseñar</span>
                    {DESDE_CERO.map((x, k) => (
                        <button key={x.titulo} onClick={() => setI(k)}
                                className={`flex items-center gap-2.5 p-2 rounded-xl text-left text-[12.5px] font-semibold ${k === i ? 'bg-white/20' : 'hover:bg-white/10'}`}>
                            <span className="grid place-items-center w-6 h-6 shrink-0 rounded-full bg-white/15 text-[11px] font-extrabold">{k + 1}</span>
                            {x.titulo}
                        </button>
                    ))}
                </nav>
                <div className="flex flex-col min-h-0">
                    <div className="px-4 pt-4 flex items-center gap-2.5">
                        <span className="chip-tono grid place-items-center w-10 h-10 rounded-2xl">
                            <span className="material-symbols-outlined text-[22px]">{l.icono}</span>
                        </span>
                        <span className="flex-1 min-w-0">
                            <span className="block text-[10.5px] font-extrabold uppercase tracking-[0.1em] text-faint">Lección {i + 1} de {DESDE_CERO.length}</span>
                            <span className="block text-[18px] font-extrabold tracking-tight text-body leading-tight">{l.titulo}</span>
                        </span>
                        <button onClick={onCerrar} title="Cerrar (Esc)" className="grid place-items-center w-8 h-8 rounded-lg text-muted hover:bg-surface-muted">
                            <span className="material-symbols-outlined text-[19px]">close</span>
                        </button>
                    </div>
                    <CuerpoLeccion key={i} leccion={l} progreso={null} />
                    <div className="p-3 border-t border-line flex items-center gap-2">
                        <button onClick={() => setI((n) => n - 1)} disabled={i === 0}
                                className="h-9 px-3 rounded-xl text-[13px] font-bold text-muted hover:bg-surface-muted disabled:opacity-0">Atrás</button>
                        <div className="flex-1" />
                        <button onClick={() => (i === DESDE_CERO.length - 1 ? onCerrar() : setI((n) => n + 1))}
                                className="h-9 px-4 rounded-xl bg-[#0d3d9e] text-white text-[13px] font-bold flex items-center gap-1.5">
                            {i === DESDE_CERO.length - 1 ? 'Listo' : 'Siguiente'}
                            <span className="material-symbols-outlined text-[18px]">{i === DESDE_CERO.length - 1 ? 'check' : 'arrow_forward'}</span>
                        </button>
                    </div>
                </div>
            </div>
        </div>,
        raiz(),
    );
};

/** La guía del paso actual: una columna entre el riel y el lienzo. */
export const GuiaPaso: React.FC<{
    activo: PasoCadId;
    tono: string;
    progreso: Progreso;
    onModo: (m: ModoTour) => void;
    onIrA: (p: PasoCadId) => void;
}> = ({ activo, tono, progreso, onModo, onIrA }) => {
    const idx = PASOS.findIndex((p) => p.id === activo);
    const paso = PASOS[idx];
    const sig = PASOS[idx + 1];
    const listo = progreso.confirmados.has(activo);

    return (
        <aside data-tour="guia-columna" className="entra isla w-[340px] shrink-0 flex flex-col min-h-0 !rounded-[22px] overflow-hidden"
               style={{ ['--tono' as string]: tono }}>
            <div className="px-4 pt-4">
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
            </div>
            <CuerpoLeccion key={activo} leccion={LECCIONES[activo]} progreso={progreso} />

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
                <EnlaceDesdeCero />
            </div>
        </aside>
    );
};
