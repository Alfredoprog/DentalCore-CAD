/**
 * «INTRODUCCIÓN A LA ODONTOLOGÍA DIGITAL» (`?pantalla=manual`): el manual para quien empieza, armado sobre el programa.
 * Cada capítulo explica una etapa del trabajo digital, tiene piezas para tocar (`Interactivos.tsx`), un «Probalo en el
 * programa» que abre la pantalla que corresponde y preguntas para comprobar. Todo número clínico del texto lleva su
 * fuente `[n]` (`REFERENCIAS`, en `capitulos.ts`): el manual cita, no firma.
 */
import React, { useEffect, useMemo, useRef, useState } from 'react';
import { irA } from '../navegacion/pantallas';
import { CAPITULOS, REFERENCIAS, type Bloque, type Capitulo } from './capitulos';
import { INTERACTIVOS, Preguntas } from './Interactivos';

const CLAVE = 'cad.manual.leidos';

/** El texto con sus citas: «[3]» o «[3, 7]» se vuelven enlaces a la lista de fuentes del capítulo. */
const ConCitas: React.FC<{ texto: string }> = ({ texto }) => {
    const partes = texto.split(/(\[\d+(?:,\s*\d+)*\])/g);
    return (
        <>
            {partes.map((p, i) => {
                const m = p.match(/^\[(\d+(?:,\s*\d+)*)\]$/);
                if (!m) return <React.Fragment key={i}>{p.split(/(\*\*[^*]+\*\*)/g).map((q, j) =>
                    q.startsWith('**') ? <b key={j}>{q.slice(2, -2)}</b> : q)}</React.Fragment>;
                return (
                    <sup key={i} className="ml-0.5">
                        {m[1].split(/,\s*/).map((n, k) => (
                            <a key={n} href={`#ref-${n}`} className="text-acento font-bold hover:underline">{k ? ',' : ''}{n}</a>
                        ))}
                    </sup>
                );
            })}
        </>
    );
};

/** Los clips del recorrido: grabados con el programa sobre escaneos abiertos (créditos en public/tour/CREDITOS.md). */
const Videos: React.FC<{ videos: NonNullable<Capitulo['videos']> }> = ({ videos }) => {
    const [k, setK] = useState(0);
    const v = videos[k];
    return (
        <section className="mt-8">
            <h3 className="flex items-center gap-2 text-[17px] font-extrabold text-body">
                <span className="material-symbols-outlined text-[20px] text-acento">play_circle</span>Así se hace en el programa
            </h3>
            {videos.length > 1 && (
                <div className="mt-2.5 flex flex-wrap gap-1.5">
                    {videos.map((x, i) => (
                        <button key={x.src} id={`manual-video-${i}`} onClick={() => setK(i)}
                                className={`px-2.5 py-1 rounded-lg text-[12px] font-bold border ${i === k ? 'border-acento text-acento bg-acento/10' : 'border-line text-muted'}`}>
                            {i + 1}. {x.titulo}
                        </button>
                    ))}
                </div>
            )}
            <video key={v.src} src={import.meta.env.BASE_URL + v.src + "#t=1"} controls muted playsInline preload="metadata"
                   className="mt-3 block w-full rounded-2xl ring-1 ring-line bg-surface-muted" />
            <p className="mt-1.5 text-[11.5px] text-muted">{v.titulo} · escaneos de datos abiertos; los valores que se ven son de banco de prueba, no clínicos.</p>
        </section>
    );
};

const VerBloque: React.FC<{ b: Bloque }> = ({ b }) => {
    if (b.tipo === 'texto') {
        return (
            <section className="mt-6">
                {b.titulo && <h3 className="text-[17px] font-extrabold text-body">{b.titulo}</h3>}
                {b.parrafos.map((p, i) => <p key={i} className="mt-2.5 text-[14px] leading-[1.7] text-body"><ConCitas texto={p} /></p>)}
            </section>
        );
    }
    if (b.tipo === 'interactivo') {
        const C = INTERACTIVOS[b.id];
        return <C />;
    }
    if (b.tipo === 'conceptos') {
        return (
            <dl className="mt-5 grid grid-cols-2 gap-2">
                {b.items.map(([t, d]) => (
                    <div key={t} className="p-3 rounded-xl bg-surface-muted">
                        <dt className="text-[12.5px] font-extrabold text-acento">{t}</dt>
                        <dd className="mt-0.5 text-[12.5px] leading-relaxed text-body"><ConCitas texto={d} /></dd>
                    </div>
                ))}
            </dl>
        );
    }
    return (
        <aside className={`mt-5 flex gap-2.5 p-3.5 rounded-2xl text-[13px] leading-relaxed ring-1 ${
            b.tono === 'cuidado' ? 'bg-amber-50 ring-amber-200' : 'bg-sky-50 ring-sky-100'}`}>
            <span className={`material-symbols-outlined text-[20px] ${b.tono === 'cuidado' ? 'text-aviso' : 'text-acento'}`}>
                {b.tono === 'cuidado' ? 'warning' : 'lightbulb'}
            </span>
            <span><ConCitas texto={b.texto} /></span>
        </aside>
    );
};

export const PantallaManual: React.FC = () => {
    // `?capitulo=<id>` (lo pone el buscador) abre ese capítulo; si el manual ya está abierto, llega por el evento
    const [i, setI] = useState(() => Math.max(0, CAPITULOS.findIndex((c) => c.id === new URLSearchParams(location.search).get('capitulo'))));
    useEffect(() => {
        const ir = (e: Event) => { const k = CAPITULOS.findIndex((c) => c.id === (e as CustomEvent).detail); if (k >= 0) setI(k); };
        window.addEventListener('dentalcore-capitulo', ir);
        return () => window.removeEventListener('dentalcore-capitulo', ir);
    }, []);
    const [leidos, setLeidos] = useState<Set<string>>(() => new Set(JSON.parse(localStorage.getItem(CLAVE) ?? '[]')));
    const centro = useRef<HTMLDivElement>(null);
    const cap = CAPITULOS[i];
    useEffect(() => { centro.current?.scrollTo({ top: 0 }); }, [i]);
    const marcar = useMemo(() => () => setLeidos((s) => {
        if (s.has(cap.id)) return s;
        const n = new Set(s).add(cap.id);
        localStorage.setItem(CLAVE, JSON.stringify([...n]));
        return n;
    }), [cap.id]);
    // las fuentes del capítulo, en el orden de la lista general, sólo las que cita
    const citadas = useMemo(() => {
        const txt = JSON.stringify(cap);
        const ns = new Set([...txt.matchAll(/\[(\d+(?:,\s*\d+)*)\]/g)].flatMap((m) => m[1].split(/,\s*/).map(Number)));
        return REFERENCIAS.filter((r) => ns.has(r.n));
    }, [cap]);

    return (
        // el mismo tema que el diseño (`cad.tema`): fuera de `.estudio` las clases claras fijas no cambian con el oscuro
        <div className={`estudio${localStorage.getItem('cad.tema') === 'oscuro' ? ' oscuro' : ''} h-screen flex bg-app text-body`}>
            <nav className="w-[290px] shrink-0 flex flex-col border-r border-line bg-surface">
                <div className="p-4 pb-3">
                    <button id="manual-volver" onClick={() => irA(null)}
                            className="flex items-center gap-1 pl-1.5 pr-2.5 h-7 rounded-full text-[12px] font-bold text-acento hover:bg-sky-50 ring-1 ring-line">
                        <span className="material-symbols-outlined text-[17px]">arrow_back</span>Diseño
                    </button>
                    <div className="mt-4 text-[11px] font-extrabold uppercase tracking-[0.12em] text-acento">Manual</div>
                    <h1 className="text-[19px] font-extrabold leading-tight">Introducción a la odontología digital</h1>
                    <div className="mt-3 h-1.5 rounded-full bg-surface-muted overflow-hidden">
                        <div className="h-full bg-acento transition-all" style={{ width: `${(100 * leidos.size) / CAPITULOS.length}%` }} />
                    </div>
                    <div className="mt-1 text-[11.5px] text-muted">{leidos.size} de {CAPITULOS.length} capítulos completos</div>
                </div>
                <ol className="flex-1 overflow-y-auto px-2 pb-4 space-y-0.5">
                    {CAPITULOS.map((c, k) => (
                        <li key={c.id}>
                            <button id={`manual-cap-${c.id}`} onClick={() => setI(k)}
                                    className={`w-full flex items-center gap-2.5 px-2.5 py-2 rounded-xl text-left text-[13px] ${
                                        k === i ? 'bg-acento text-white font-bold shadow' : 'hover:bg-surface-muted'}`}>
                                <span className={`grid place-items-center w-7 h-7 shrink-0 rounded-lg ${k === i ? 'bg-white/20' : 'bg-surface-muted text-acento'}`}>
                                    <span className="material-symbols-outlined text-[17px]">{leidos.has(c.id) && k !== i ? 'check' : c.icono}</span>
                                </span>
                                <span className="leading-tight">{k + 1}. {c.titulo}</span>
                            </button>
                        </li>
                    ))}
                </ol>
            </nav>

            <main ref={centro} className="flex-1 overflow-y-auto">
                <article className="max-w-[780px] mx-auto px-8 py-8">
                    <div className="flex items-center gap-2 text-[12px] font-bold text-muted">
                        <span className="material-symbols-outlined text-[18px] text-acento">{cap.icono}</span>Capítulo {i + 1} de {CAPITULOS.length}
                        {cap.minutos && <span className="ml-auto">≈ {cap.minutos} min</span>}
                    </div>
                    <h2 className="mt-1 text-[28px] font-extrabold leading-tight">{cap.titulo}</h2>
                    <p className="mt-2 text-[15px] leading-relaxed text-muted">{cap.resumen}</p>

                    {cap.bloques.map((b, k) => <VerBloque key={k} b={b} />)}

                    {cap.videos && <Videos key={`videos-${cap.id}`} videos={cap.videos} />}

                    {cap.practicar && (
                        <button id={`manual-practicar-${cap.id}`} onClick={() => irA(cap.practicar!.pantalla)}
                                className="levita mt-7 w-full flex items-center gap-3 p-4 rounded-2xl btn-primario text-left">
                            <span className="material-symbols-outlined text-[26px]">play_circle</span>
                            <span className="flex-1">
                                <span className="block text-[11px] font-extrabold uppercase tracking-[0.1em] opacity-80">Probalo en el programa</span>
                                <span className="block text-[14px] font-bold">{cap.practicar.texto}</span>
                            </span>
                            <span className="material-symbols-outlined">arrow_forward</span>
                        </button>
                    )}

                    {cap.preguntas.length > 0 && <Preguntas key={cap.id} preguntas={cap.preguntas} onTodas={marcar} />}

                    {citadas.length > 0 && (
                        <section className="mt-10 pt-5 border-t border-line">
                            <h3 className="text-[12px] font-extrabold uppercase tracking-[0.1em] text-muted">Fuentes de este capítulo</h3>
                            <ol className="mt-2 space-y-1.5">
                                {citadas.map((r) => (
                                    <li key={r.n} id={`ref-${r.n}`} className="flex gap-2 text-[12px] leading-snug text-muted">
                                        <span className="w-6 shrink-0 text-right font-bold text-acento">{r.n}.</span>
                                        <span>
                                            {r.cita}{' '}
                                            {r.url && <a href={r.url} target="_blank" rel="noreferrer" className="text-acento hover:underline break-all">{r.url}</a>}
                                            {r.abierto && <span className="ml-1.5 px-1.5 py-0.5 rounded bg-emerald-50 text-ok text-[10.5px] font-bold">acceso abierto</span>}
                                        </span>
                                    </li>
                                ))}
                            </ol>
                        </section>
                    )}

                    <div className="mt-8 flex items-center gap-2">
                        <button disabled={i === 0} onClick={() => setI(i - 1)}
                                className="h-10 px-4 rounded-xl ring-1 ring-line font-bold text-[13px] disabled:opacity-40 flex items-center gap-1">
                            <span className="material-symbols-outlined text-[18px]">arrow_back</span>Anterior
                        </button>
                        <div className="flex-1" />
                        {cap.preguntas.length === 0 && !leidos.has(cap.id) && (
                            <button onClick={marcar} className="h-10 px-4 rounded-xl ring-1 ring-acento text-acento font-bold text-[13px]">Marcar como leído</button>
                        )}
                        <button id="manual-siguiente" disabled={i === CAPITULOS.length - 1} onClick={() => setI(i + 1)}
                                className="h-10 px-4 rounded-xl btn-primario font-bold text-[13px] disabled:opacity-40 flex items-center gap-1">
                            Siguiente<span className="material-symbols-outlined text-[18px]">arrow_forward</span>
                        </button>
                    </div>
                </article>
            </main>
        </div>
    );
};
