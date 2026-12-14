import { useEffect, useMemo, useRef, useState } from 'react';
import { CAPITULOS } from '../manual/capitulos';
import { irA, TRABAJOS } from './pantallas';

/**
 * BUSCAR EN LOS MENÚS (⌘K / Ctrl+K, o el botón «Buscar»): se escribe y aparece lo que coincide —el tipo de trabajo en el
 * diseño, las otras pantallas, los capítulos del manual—; Enter lo abre. Sin acentos ni mayúsculas: «protesis» encuentra
 * «Prótesis total».
 */

/** Los tipos del diseño: `PantallaCAD` lo lee de `?tipo=` al montarse y, si ya está montada, escucha este evento. */
export const EVENTO_TIPO = 'dentalcore-tipo';
/** El capítulo del manual: `PantallaManual` lo lee de `?capitulo=` al abrir y escucha este evento si ya está abierto. */
export const EVENTO_CAPITULO = 'dentalcore-capitulo';
/** Abre el buscador desde un botón. */
export const EVENTO_BUSCAR = 'dentalcore-buscar';

const TIPOS = [
    { id: 'corona', titulo: 'Corona', detalle: 'Corona anatómica, cofia o reducida, sobre un diente tallado' },
    { id: 'carilla', titulo: 'Carilla', detalle: 'Desde el Pre-Op, sobre la cara tallada' },
    { id: 'incrustacion', titulo: 'Incrustación', detalle: 'Inlay: la cavidad sin cúspides' },
    { id: 'onlay', titulo: 'Onlay', detalle: 'Con cúspides cubiertas' },
    { id: 'perno', titulo: 'Perno muñón', detalle: 'Desde el escaneo del conducto' },
    { id: 'telescopica', titulo: 'Corona telescópica', detalle: 'Primaria y secundaria' },
] as const;

interface Item { titulo: string; detalle: string; icono: string; grupo: string; ir: () => void }

const plano = (t: string) => t.normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase();

/** Deja en la dirección sólo el parámetro de lo que se abre (sin el capítulo o el tipo de una búsqueda anterior). */
const conParametro = (k: string | null, v?: string) => {
    const q = new URLSearchParams(location.search);
    q.delete('capitulo'); q.delete('tipo');
    if (k && v) q.set(k, v);
    const t = q.toString();
    history.replaceState(null, '', `${location.pathname}${t ? `?${t}` : ''}${location.hash}`);
};

const ITEMS: Item[] = [
    ...TIPOS.map((t) => ({ titulo: t.titulo, detalle: t.detalle, icono: 'design_services', grupo: 'Diseño',
        ir: () => { conParametro('tipo', t.id); irA(null); window.dispatchEvent(new CustomEvent(EVENTO_TIPO, { detail: t.id })); } })),
    ...TRABAJOS.map((t) => ({ titulo: t.titulo, detalle: t.detalle, icono: t.icono, grupo: 'Trabajos', ir: () => { conParametro(null); irA(t.id); } })),
    ...CAPITULOS.map((c) => ({ titulo: c.titulo, detalle: c.resumen, icono: 'menu_book', grupo: 'Manual',
        ir: () => {
            conParametro('capitulo', c.id);
            irA('manual');
            window.dispatchEvent(new CustomEvent(EVENTO_CAPITULO, { detail: c.id }));
        } })),
];

export function Buscador() {
    const [abierto, setAbierto] = useState(false);
    const [texto, setTexto] = useState('');
    const [i, setI] = useState(0);
    const entrada = useRef<HTMLInputElement>(null);

    useEffect(() => {
        const tecla = (e: KeyboardEvent) => {
            if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') { e.preventDefault(); setAbierto((a) => !a); }
        };
        const boton = () => setAbierto(true);
        window.addEventListener('keydown', tecla);
        window.addEventListener(EVENTO_BUSCAR, boton);
        return () => { window.removeEventListener('keydown', tecla); window.removeEventListener(EVENTO_BUSCAR, boton); };
    }, []);
    useEffect(() => { if (abierto) { setTexto(''); setI(0); requestAnimationFrame(() => entrada.current?.focus()); } }, [abierto]);

    const hallados = useMemo(() => {
        const palabras = plano(texto).split(/\s+/).filter(Boolean);
        return ITEMS.filter((it) => palabras.every((p) => plano(`${it.titulo} ${it.detalle} ${it.grupo}`).includes(p)))
            // primero lo que coincide en el título
            .sort((a, b) => Number(palabras.some((p) => !plano(a.titulo).includes(p))) - Number(palabras.some((p) => !plano(b.titulo).includes(p))));
    }, [texto]);
    if (!abierto) return null;
    const elegir = (it: Item | undefined) => { if (it) { setAbierto(false); it.ir(); } };

    return (
        <div className="fixed inset-0 z-[100] bg-black/30 grid place-items-start justify-center pt-[12vh]" onMouseDown={() => setAbierto(false)}>
            <div id="buscador" onMouseDown={(e) => e.stopPropagation()}
                 className="w-[560px] max-w-[92vw] rounded-2xl bg-surface text-ink shadow-2xl ring-1 ring-line overflow-hidden">
                <div className="flex items-center gap-2 px-4 h-12 border-b border-line">
                    <span className="material-symbols-outlined text-muted">search</span>
                    <input id="buscador-texto" ref={entrada} autoFocus value={texto} placeholder="Buscar: corona, férula, cubeta, margen…"
                           onChange={(e) => { setTexto(e.target.value); setI(0); }}
                           onKeyDown={(e) => {
                               if (e.key === 'ArrowDown') { e.preventDefault(); setI((x) => Math.min(x + 1, hallados.length - 1)); }
                               else if (e.key === 'ArrowUp') { e.preventDefault(); setI((x) => Math.max(x - 1, 0)); }
                               else if (e.key === 'Enter') elegir(hallados[i]);
                               else if (e.key === 'Escape') setAbierto(false);
                           }}
                           className="flex-1 bg-transparent outline-none text-[15px]" />
                    <kbd className="text-[11px] text-muted ring-1 ring-line rounded px-1.5">Esc</kbd>
                </div>
                <div className="max-h-[52vh] overflow-auto py-1">
                    {hallados.length === 0 && <div className="px-4 py-6 text-muted text-[13px]">Nada con «{texto}».</div>}
                    {hallados.map((it, k) => (
                        <button key={`${it.grupo}-${it.titulo}`} onMouseEnter={() => setI(k)} onClick={() => elegir(it)}
                                className={`w-full flex items-center gap-3 px-4 py-2 text-left ${k === i ? 'bg-sky-50 dark:bg-white/5' : ''}`}>
                            <span className="material-symbols-outlined text-[20px] text-acento">{it.icono}</span>
                            <span className="flex-1 min-w-0">
                                <span className="block font-bold text-[13px]">{it.titulo}</span>
                                <span className="block text-[12px] text-muted truncate">{it.detalle}</span>
                            </span>
                            <span className="text-[11px] text-muted">{it.grupo}</span>
                        </button>
                    ))}
                </div>
            </div>
        </div>
    );
}
