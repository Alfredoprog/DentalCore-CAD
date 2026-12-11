import React from 'react';
import type { Catalogo, PiezaCaso, PiezaProyecto } from '../../motor';

/**
 * QUÉ HAY EN LA CARPETA DEL CASO, según `piezas_caso.catalogar`.
 *
 * ═══ POR QUÉ OCUPA EL LIENZO Y NO UN PANEL ═══
 *
 * Porque antes de elegir un archivo NO HAY NADA QUE RENDERIZAR. Poner acá una pieza de
 * ejemplo mientras se decide cuál es la arcada del paciente es enseñar una geometría que no
 * es la del caso, en la única pantalla donde se mira geometría.
 *
 * ═══ LO QUE NO SE ELIGE SOLO ═══
 *
 * Tres estados y los tres se ven distinto, porque las consecuencias son distintas:
 *
 *  · **Identificada por nombre** — el nombre lo dijo y la geometría no lo desmintió.
 *  · **Propuesta** — el nombre no dijo nada y la geometría sugirió algo. Va marcada y con el
 *    aviso del módulo. No avanza sola: una mordida tomada por arcada diseña contra la
 *    superficie equivocada y eso no da ningún error visible.
 *  · **Ambigua o sin identificar** — dos archivos reclamando el mismo lugar. El módulo NO
 *    elige entre ellos y la pantalla tampoco.
 */

const ICONO: Record<string, string> = {
    arcada: 'dentistry',
    mordida: 'compare_arrows',
    preop: 'history',
    tallado: 'content_cut',
    encia: 'healing',
    encerado: 'palette',
    scanbody: 'radio_button_checked',
};

const Ficha: React.FC<{
    p: PiezaCaso;
    activa: boolean;
    onAbrir: () => void;
}> = ({ p, activa, onAbrir }) => {
    const propuesta = p.origen === 'propuesta';
    const perdida = !p.origen;
    return (
        <button
            onClick={onAbrir}
            className={`levita text-left w-full rounded-2xl border px-3 py-2.5 ${
                activa ? 'border-acento/40 bg-white ring-2 ring-acento/30 shadow-[var(--sombra-flota)]'
                    : perdida ? 'border-rose-200 bg-rose-50/80 hover:bg-rose-50'
                        : propuesta ? 'border-amber-200 bg-amber-50/80 hover:bg-amber-50'
                            : 'border-white bg-white/85 shadow-[var(--sombra-isla)] hover:bg-white hover:shadow-[var(--sombra-flota)]'}`}
        >
            <div className="flex items-center gap-2.5">
                <span className={`grid place-items-center w-8 h-8 rounded-xl ${
                    perdida ? 'bg-rose-100 text-riesgo' : propuesta ? 'bg-amber-100 text-aviso' : 'bg-gradient-to-br from-sky-100 to-blue-100 text-acento'}`}
                >
                    <span className="material-symbols-outlined text-[18px]">{perdida ? 'help' : ICONO[p.rol ?? ''] ?? 'draft'}</span>
                </span>
                <span className="text-[13px] font-bold flex-1 min-w-0 truncate">
                    {p.etiqueta}
                </span>
                {propuesta && (
                    <span className="px-2 h-[19px] grid place-items-center rounded-full bg-aviso/20 text-aviso text-[10px] font-bold">
                        propuesta
                    </span>
                )}
            </div>
            <div className="mt-1.5 text-[11px] text-muted font-mono truncate">{p.archivo}</div>
            {typeof p.medidas?.area_mm2 === 'number' && (
                <div className="mt-0.5 text-[10.5px] text-faint tabular-nums">
                    {(p.medidas.area_mm2 as number).toFixed(0)} mm²
                    {typeof p.medidas.mayor_mm === 'number'
                        && ` · ${(p.medidas.mayor_mm as number).toFixed(0)} mm de lado mayor`}
                </div>
            )}
            {/* Textual del módulo, no reescrito acá. */}
            {p.avisos.map((a, k) => (
                <p key={k} className="mt-1.5 text-[11px] leading-[1.45] text-body">{a}</p>
            ))}
        </button>
    );
};

/** Los archivos de lo que se soltó: archivos sueltos o carpetas enteras (se recorren). Sin ocultos (`.DS_Store`). */
async function archivosSoltados(dt: DataTransfer): Promise<File[]> {
    const entradas = Array.from(dt.items).map((it) => it.webkitGetAsEntry?.()).filter(Boolean) as FileSystemEntry[];
    if (!entradas.length) return Array.from(dt.files);
    const out: File[] = [];
    const leer = async (e: FileSystemEntry): Promise<void> => {
        if (e.isFile) {
            out.push(await new Promise<File>((ok, mal) => (e as FileSystemFileEntry).file(ok, mal)));
        } else if (e.isDirectory) {
            const r = (e as FileSystemDirectoryEntry).createReader();
            // readEntries devuelve de a tandas: se llama hasta que vuelva vacío
            for (;;) {
                const tanda = await new Promise<FileSystemEntry[]>((ok, mal) => r.readEntries(ok, mal));
                if (!tanda.length) break;
                for (const h of tanda) await leer(h);
            }
        }
    };
    for (const e of entradas) await leer(e);
    return out;
}

const visibles = (fs: File[]) => fs.filter((f) => !f.name.startsWith('.'));

interface Props {
    /** Se corre a una columna cuando ya hay una malla abierta: hasta ahí no había nada que
     *  mirar, y a partir de ahí taparía justamente lo que se acaba de abrir. */
    angosta: boolean;
    carpeta: string;
    onCarpeta: (v: string) => void;
    catalogo: Catalogo | null;
    error: string | null;
    cargando: boolean;
    /** «Subiendo 2 de 3…» mientras se copian los archivos al Motor. */
    subiendo: string | null;
    abierta: string | null;
    onCatalogar: () => void;
    onSubir: (archivos: File[]) => void;
    onNuevo: () => void;
    onAbrir: (p: PiezaCaso) => void;
    /** Abrir el escaneo de una pieza del proyecto con el margen que ya trae marcado. */
    onAbrirConMargen?: (p: PiezaProyecto) => void;
}

export const CasoCAD: React.FC<Props> = ({
    angosta, carpeta, onCarpeta, catalogo, error, cargando, subiendo, abierta, onCatalogar, onSubir, onNuevo, onAbrir,
    onAbrirConMargen,
}) => {
    const [encima, setEncima] = React.useState(false);
    const [conRuta, setConRuta] = React.useState(false);
    const elegirArchivos = React.useRef<HTMLInputElement>(null);
    const elegirCarpeta = React.useRef<HTMLInputElement>(null);
    const ocupado = cargando || !!subiendo;
    const soltar = async (e: React.DragEvent) => {
        e.preventDefault();
        setEncima(false);
        if (ocupado) return;
        const fs = visibles(await archivosSoltados(e.dataTransfer));
        if (fs.length) onSubir(fs);
    };
    const elegidos = (e: React.ChangeEvent<HTMLInputElement>) => {
        const fs = visibles(Array.from(e.target.files ?? []));
        e.target.value = '';
        if (fs.length && !ocupado) onSubir(fs);
    };
    return (
    <div
        onDragOver={(e) => { e.preventDefault(); if (!encima) setEncima(true); }}
        onDragLeave={(e) => { if (e.currentTarget === e.target) setEncima(false); }}
        onDrop={(e) => void soltar(e)}
        className={`absolute flex flex-col ${
        angosta ? 'top-3 bottom-3 left-3 w-[340px] rounded-3xl vidrio overflow-hidden' : 'inset-0 bg-gradient-to-b from-white/60 to-white/20 backdrop-blur-sm'}`}>
        <input ref={elegirArchivos} type="file" multiple hidden onChange={elegidos} />
        {/* `webkitdirectory` no está en los tipos de React: se pasa como atributo suelto */}
        <input ref={elegirCarpeta} type="file" multiple hidden onChange={elegidos} {...{ webkitdirectory: '' }} />

        {/* lo que se ve mientras se arrastra encima */}
        {encima && (
            <div className="pointer-events-none absolute inset-2 z-20 rounded-[24px] border-2 border-dashed border-acento/60 bg-blue-50/80 backdrop-blur-sm grid place-items-center">
                <div className="text-center">
                    <span className="material-symbols-outlined text-[56px] text-acento animate-bounce">download</span>
                    <p className="mt-1 text-[16px] font-extrabold text-acento">Soltá los archivos del caso</p>
                </div>
            </div>
        )}

        <div className="flex items-center gap-2 p-3 shrink-0">
            <button type="button" onClick={() => elegirArchivos.current?.click()} disabled={ocupado}
                    className="btn-primario flex-1 h-[40px] rounded-xl text-[12.5px] font-bold flex items-center justify-center gap-1.5 disabled:opacity-50">
                <span className="material-symbols-outlined text-[19px]">upload_file</span>
                {subiendo ?? (cargando ? 'Leyendo…' : catalogo ? 'Agregar archivos' : 'Elegir archivos')}
            </button>
            <button type="button" onClick={() => elegirCarpeta.current?.click()} disabled={ocupado}
                    title="Elegir una carpeta entera del caso"
                    className="levita h-[40px] px-3.5 rounded-xl bg-white border border-line text-[12.5px] font-bold text-body flex items-center gap-1.5 shadow-[var(--sombra-isla)] disabled:opacity-50">
                <span className="material-symbols-outlined text-[19px] text-acento">folder_open</span>
                Carpeta
            </button>
            {catalogo && (
                <button type="button" onClick={onNuevo} disabled={ocupado} title="Empezar otro caso"
                        className="grid place-items-center w-[40px] h-[40px] rounded-xl text-muted hover:text-body hover:bg-surface-muted disabled:opacity-50">
                    <span className="material-symbols-outlined text-[19px]">restart_alt</span>
                </button>
            )}
            <button type="button" onClick={() => setConRuta((v) => !v)} title="Escribir la ruta de una carpeta (avanzado)"
                    className={`grid place-items-center w-[40px] h-[40px] rounded-xl ${conRuta ? 'bg-surface-muted text-body' : 'text-faint hover:text-body hover:bg-surface-muted'}`}>
                <span className="material-symbols-outlined text-[19px]">terminal</span>
            </button>
        </div>
        {conRuta && (
            <form onSubmit={(e) => { e.preventDefault(); onCatalogar(); }} className="flex items-center gap-2 px-3 pb-3 shrink-0">
                <input
                    value={carpeta}
                    onChange={(e) => onCarpeta(e.target.value)}
                    placeholder="~/ruta/a/la/carpeta del caso"
                    spellCheck={false}
                    className="flex-1 min-w-0 h-[34px] px-3 rounded-xl bg-white border border-line text-[12px] font-mono outline-none focus:border-acento focus:ring-4 focus:ring-acento/10 transition"
                />
                <button type="submit" disabled={ocupado || !carpeta.trim()}
                        className="h-[34px] px-3 rounded-xl bg-white border border-line text-[12px] font-bold disabled:opacity-50">Leer</button>
            </form>
        )}

        <div className="flex-1 min-h-0 overflow-auto p-3 flex flex-col gap-2">
            {error && (
                <div className="rounded-xl border border-riesgo/40 bg-riesgo/10 p-3 flex items-start gap-2">
                    <span className="material-symbols-outlined text-[18px] text-riesgo shrink-0">
                        error
                    </span>
                    <p className="text-[12px] leading-[1.5] text-body font-mono">{error}</p>
                </div>
            )}

            {catalogo?.ambiguedades.map((a) => (
                <div key={a.lugar}
                     className="rounded-xl border border-riesgo/40 bg-riesgo/10 p-3">
                    <div className="text-[12px] font-bold text-riesgo">
                        Ambiguo: {a.archivos.length} archivos reclaman «{a.lugar}»
                    </div>
                    <div className="mt-1 text-[11px] text-muted font-mono">
                        {a.archivos.join(' · ')}
                    </div>
                </div>
            ))}

            {catalogo?.proyecto && (
                <div className="rounded-2xl border border-line bg-white/80 p-3 shadow-[var(--sombra-isla)]">
                    <div className="flex items-center gap-1.5 text-[12.5px] font-extrabold text-body">
                        <span className="material-symbols-outlined text-[18px] text-acento">description</span>
                        Del proyecto
                        <span className="ml-auto text-[10.5px] font-normal text-faint font-mono truncate">{catalogo.proyecto.fuentes.join(' · ')}</span>
                    </div>
                    <div className="mt-2 flex flex-col gap-1">
                        {catalogo.proyecto.piezas.filter((q) => !['sano', 'antagonista'].includes(q.tipo ?? '')).map((q) => (
                            <div key={q.fdi} className="flex items-center gap-2 text-[11.5px]">
                                <span className="w-7 font-bold tabular-nums text-body">{q.fdi}</span>
                                <span className="flex-1 min-w-0 truncate text-muted" title={q.tipo_original}>
                                    {q.tipo ?? q.tipo_original}{q.une_mesial ? ' · unida a mesial' : ''}{q.implante ? ' · implante' : ''}{q.color ? ` · ${q.color}` : ''}
                                </span>
                                {q.margen && onAbrirConMargen ? (
                                    <button type="button" onClick={() => onAbrirConMargen(q)}
                                            title={`margen de ${q.margen.length} puntos sobre ${q.escaneo} (p95 a ${q.margen_sobre_escaneo_mm} mm de la superficie)`}
                                            className="h-6 px-2 rounded-lg border border-acento/40 text-acento font-bold hover:bg-blue-50">
                                        Abrir con su margen
                                    </button>
                                ) : <span className="text-faint">sin margen</span>}
                            </div>
                        ))}
                    </div>
                    {/* Textual del módulo, no reescrito acá. */}
                    {catalogo.proyecto.avisos.map((a, k) => (
                        <p key={k} className="mt-1.5 text-[11px] leading-[1.45] text-body">{a}</p>
                    ))}
                    {(catalogo.proyecto.parciales ?? []).map((pa) => (
                        <details key={pa.archivo} className="mt-1.5 text-[11px] leading-[1.45] text-body">
                            <summary className="cursor-pointer">Esquelético «{pa.archivo}»: {pa.marcos.length} marco(s), {pa.reconstrucciones.length} reconstrucción(es)</summary>
                            {pa.marcos.map((m) => (
                                <p key={m.declarado} className="pl-3">Marco {m.archivo ?? `${m.declarado} (no está)`} · {m.material_nombre || m.material} · {m.fabricacion}{m.fresa_mm != null ? ` · fresa ${m.fresa_mm} mm` : ''}{m.eje_insercion ? ` · eje (${m.eje_insercion.map((x) => x.toFixed(2)).join(', ')})` : ''}</p>
                            ))}
                            {pa.reconstrucciones.map((u) => (
                                <p key={u.declarado} className="pl-3">{u.uso}: {u.piezas.join(', ')} · {u.archivo ?? `${u.declarado} (no está)`}{u.por_pieza.some((q) => q.margen) ? ` · márgenes de ${u.por_pieza.filter((q) => q.margen).map((q) => q.pieza).join(', ')} sobre la reconstrucción` : ''}</p>
                            ))}
                        </details>
                    ))}
                    {(catalogo.proyecto.escenas ?? []).filter((e) => e.diferencias.length > 0).map((e) => (
                        <details key={e.archivo} className="mt-1.5 text-[11px] leading-[1.45] text-body">
                            <summary className="cursor-pointer">Escena guardada «{e.archivo}»: {e.diferencias.length} diferencias con el proyecto</summary>
                            {e.diferencias.map((d, k) => <p key={k} className="pl-3">{d}</p>)}
                        </details>
                    ))}
                </div>
            )}

            {catalogo && [...catalogo.identificadas, ...catalogo.sin_identificar].map((p) => (
                <Ficha key={p.ruta} p={p} activa={abierta === p.ruta} onAbrir={() => onAbrir(p)} />
            ))}

            {!catalogo && !error && !cargando && (
                <button type="button" onClick={() => elegirArchivos.current?.click()} disabled={ocupado}
                        className="group flex-1 m-2 grid place-items-center text-center px-8 rounded-[28px] border-2 border-dashed border-acento/25 hover:border-acento/50 hover:bg-white/40 transition-colors">
                    <div>
                        <span className="relative mx-auto grid place-items-center w-24 h-24 rounded-[32px] bg-gradient-to-br from-sky-400 via-blue-600 to-indigo-700 text-white shadow-[0_24px_48px_-16px_rgb(37_99_235/0.6)] rotate-[-6deg] transition-transform group-hover:rotate-0 group-hover:scale-105">
                            <span className="material-symbols-outlined text-[46px] rotate-[6deg] group-hover:rotate-0 transition-transform">upload_file</span>
                            <span className="absolute -right-3 -top-3 grid place-items-center w-9 h-9 rounded-2xl bg-white text-acento shadow-lg rotate-[12deg]">
                                <span className="material-symbols-outlined text-[20px]">dentistry</span>
                            </span>
                        </span>
                        <p className="mt-6 text-[18px] font-extrabold tracking-tight text-body">{subiendo ?? 'Arrastrá acá los archivos del caso'}</p>
                        <p className="mt-1.5 max-w-sm mx-auto text-[12.5px] text-muted leading-[1.5]">
                            o hacé clic para elegirlos: las arcadas, el antagonista, el Pre-Op… (STL, PLY u OBJ, o la carpeta
                            entera). El Motor dice qué es cada uno y mide la geometría para desmentir los nombres que no cierran.
                        </p>
                    </div>
                </button>
            )}
        </div>
    </div>
    );
};
