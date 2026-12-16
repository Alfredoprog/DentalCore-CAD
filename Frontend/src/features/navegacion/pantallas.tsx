import { useEffect, useState } from 'react';

/**
 * NAVEGAR ENTRE PANTALLAS SIN BARRA DE DIRECCIONES.
 *
 * Las pantallas de férula, barra, encerado y disco se abrían sólo con `?pantalla=…` en la dirección: en el navegador
 * andaba, pero el instalador de escritorio no tiene barra de direcciones, así que quedaban inalcanzables (12/12). Esto
 * cambia el `?pantalla=` con `history.pushState` —sin recargar, el Motor sigue conectado— y avisa a la raíz para que
 * monte la pantalla nueva. El botón «atrás» del sistema (o del mouse) vuelve igual que en una página.
 */

/** Las pantallas de trabajo que ve el usuario. Las `prueba-*` son internas y no se ofrecen. */
export const TRABAJOS = [
    { id: 'ferula', titulo: 'Férula', detalle: 'De la arcada escaneada a la férula estanca', icono: 'shield' },
    { id: 'barra', titulo: 'Barra sobre implantes', detalle: 'Del escaneo con los implantes a la barra', icono: 'linear_scale' },
    { id: 'esqueletico', titulo: 'Esquelético', detalle: 'Parcial removible: apoyos, retenedores, conectores y malla', icono: 'hub' },
    { id: 'cubeta', titulo: 'Cubeta individual', detalle: 'La cubeta de impresión con espaciador, topes, mango y perforaciones', icono: 'inventory_2' },
    { id: 'llave', titulo: 'Llave de reducción', detalle: 'La guía impresa para tallar, con ranuras y la reducción medida', icono: 'vertical_split' },
    { id: 'protesis', titulo: 'Prótesis total', detalle: 'Dientes sobre el reborde desdentado y la base con su encía', icono: 'sentiment_satisfied' },
    { id: 'encerado', titulo: 'Encerado diagnóstico', detalle: 'Dientes de biblioteca sobre la arcada', icono: 'auto_fix_high' },
    { id: 'disco', titulo: 'Disco de fresado', detalle: 'Los casos enviados, acomodados en el disco', icono: 'album' },
] as const;

/**
 * LO EXPERIMENTAL: lo que todavía no se probó de punta a punta sobre un caso clínico real de ese trabajo (sólo sobre
 * formas analíticas, casos virtuales o escenas sintéticas; `docs/general-deuda.md`). Se dice en el menú, en la pantalla
 * y en el selector de qué se diseña, con el motivo. Se saca de acá cuando el caso real pasa.
 */
export const EXPERIMENTAL: Record<string, string> = {
    barra: 'probada sobre formas analíticas y el catálogo; falta un caso real de punta a punta',
    esqueletico: 'probado sobre pilares analíticos y una escena sintética; falta un caso real',
    protesis: 'la cresta está medida en 40 modelos reales; la oclusión y el festoneado todavía no',
    carilla: 'medida en formas analíticas y carillas virtuales; falta una preparación vestibular real con su Pre-Op',
    incrustacion: 'verificada contra una cavidad analítica; falta una cavidad real',
    onlay: 'verificado contra una cavidad analítica; falta una cavidad real',
    perno: 'probado sobre una cámara pulpar; falta un conducto real escaneado',
    telescopica: 'medida contra formas analíticas; falta el ajuste sobre un caso real',
};

/** La etiqueta «Experimental» con su motivo; nada si no lo es. `corta`: un punto en la esquina de un botón `relative`. */
export const Experimental: React.FC<{ id: string; corta?: boolean }> = ({ id, corta }) => EXPERIMENTAL[id] ? (
    <span title={`Experimental: ${EXPERIMENTAL[id]}. Revisá cada medida antes de fabricar.`}
          className={corta ? 'absolute top-[3px] right-[3px] w-[7px] h-[7px] rounded-full bg-amber-500 ring-2 ring-white'
              : 'shrink-0 inline-flex items-center rounded-full bg-amber-100 text-amber-800 font-bold px-1.5 h-[17px] text-[10px] uppercase tracking-wide'}>
        {corta ? null : 'Experimental'}
    </span>
) : null;

const EVENTO = 'dentalcore-pantalla';

const leer = () => new URLSearchParams(location.search).get('pantalla');

/** Abre otra pantalla (`null` = el diseño). */
export function irA(pantalla: string | null) {
    const q = new URLSearchParams(location.search);
    if (pantalla) q.set('pantalla', pantalla); else q.delete('pantalla');
    const s = q.toString();
    history.pushState(null, '', `${location.pathname}${s ? `?${s}` : ''}${location.hash}`);
    window.dispatchEvent(new Event(EVENTO));
}

/** La pantalla abierta; se actualiza con `irA` y con atrás/adelante. */
export function usePantalla() {
    const [p, setP] = useState(leer);
    useEffect(() => {
        const t = () => setP(leer());
        window.addEventListener('popstate', t);
        window.addEventListener(EVENTO, t);
        return () => { window.removeEventListener('popstate', t); window.removeEventListener(EVENTO, t); };
    }, []);
    return p;
}

/** Arriba de la columna de cada pantalla de trabajo: volver al diseño y saltar a las otras. */
export const VolverAlDiseno: React.FC<{ actual: string }> = ({ actual }) => (
    <div className="flex items-center gap-1.5 -mt-1 mb-1">
        <button id="volver-al-diseno" onClick={() => irA(null)} title="Volver a la pantalla de diseño (coronas, carillas, puentes)"
                className="flex items-center gap-1 pl-1.5 pr-2.5 h-7 rounded-full text-[12px] font-bold text-acento hover:bg-sky-50 ring-1 ring-line">
            <span className="material-symbols-outlined text-[17px]">arrow_back</span>
            Diseño
        </button>
        <Experimental id={actual} />
        <div className="flex-1" />
        <button onClick={() => window.dispatchEvent(new Event('dentalcore-buscar'))} title="Buscar en los menús (⌘K / Ctrl+K)"
                className="grid place-items-center w-7 h-7 rounded-full text-muted hover:text-acento hover:bg-sky-50">
            <span className="material-symbols-outlined text-[17px]">search</span>
        </button>
        {TRABAJOS.filter((t) => t.id !== actual).map((t) => (
            <button key={t.id} onClick={() => irA(t.id)} title={t.titulo}
                    className="grid place-items-center w-7 h-7 rounded-full text-muted hover:text-acento hover:bg-sky-50">
                <span className="material-symbols-outlined text-[17px]">{t.icono}</span>
            </button>
        ))}
    </div>
);
