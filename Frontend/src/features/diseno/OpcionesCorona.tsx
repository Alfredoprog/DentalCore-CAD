import React, { useEffect, useState } from 'react';
import type { Biblioteca, Corona } from '../../motor';
import { miniatura } from './miniaturas';

/**
 * LAS OPCIONES DEL PASO «CORONA», CON DIBUJOS (18/12). Antes era una fila de menús desplegables y letras arriba del
 * modelo; ahora es una tarjeta chica arriba a la izquierda:
 *
 * - **Pieza**: un odontograma, no una lista de 32 números. Las piezas que la biblioteca no trae no se pueden tocar.
 * - **Forma**: la corona de verdad de cada forma, dibujada (`miniaturas.ts`). «Forma 3» no dice nada; el dibujo sí.
 * - **Cúspides** (premolares y molares): de profundas a planas (`colocar_corona.relieve_cuspides`, en el Motor). Es
 *   preferencia de diseño, no un umbral: no lleva fuente. La pared la sigue juzgando «Sólido».
 * - **Giro** con un dial que muestra hacia dónde queda la cara vestibular, y **contactos** a cada lado de un diente.
 *
 * Lo que dice cada control y cuándo está «sin declarar» no cambia: la tarjeta sólo cambia cómo se elige.
 */

// El odontograma es un DIBUJO de las dos arcadas, no una tabla: cada pieza es un óvalo del tamaño de su grupo (ancho
// mesiodistal y vestíbulo-lingual medios, en mm, sólo para dibujar) y se reparte a lo largo de media elipse por
// longitud de arco. Arriba la superior (los incisivos arriba), abajo la inferior; el 18 a la izquierda, como se mira
// a la persona de frente.
const MD = { sup: [8.5, 6.5, 7.5, 7, 6.5, 10, 9, 8.5], inf: [5, 5.5, 7, 7, 7, 11, 10.5, 10] };
const VL = { sup: [7, 6, 8, 9, 9, 11, 10, 10], inf: [6, 6, 7, 7.5, 8, 10.5, 10, 9.5] };
const ARCO = { a: 100, b: 56, abre: (98 * Math.PI) / 180, ancho: 236, alto: 160, medio: 80 };

type PiezaDibujo = { fdi: number; x: number; y: number; giro: number; rx: number; ry: number };

/** Las 32 piezas puestas sobre las dos medias elipses. Se calcula una vez. */
const PIEZAS_ARCO: PiezaDibujo[] = (() => {
    const { a, b, abre, ancho, alto } = ARCO;
    // la longitud de arco de la media elipse, muestreada fina, para repartir por milímetro y no por ángulo
    const N = 400, th: number[] = [], L: number[] = [0];
    for (let k = 0; k <= N; k++) th.push((abre * k) / N);
    for (let k = 1; k <= N; k++) L.push(L[k - 1] + Math.hypot(a * (Math.sin(th[k]) - Math.sin(th[k - 1])), b * (Math.cos(th[k]) - Math.cos(th[k - 1]))));
    const angulo = (l: number) => { let k = 1; while (k < N && L[k] < l) k++; const f = (l - L[k - 1]) / (L[k] - L[k - 1] || 1); return th[k - 1] + f * (th[k] - th[k - 1]); };
    const out: PiezaDibujo[] = [];
    for (const arcada of ['sup', 'inf'] as const) {
        const total = MD[arcada].reduce((s, w) => s + w, 0), escala = L[N] / total;
        let acum = 0;
        MD[arcada].forEach((w, i) => {
            const t = angulo((acum + w / 2) * escala);
            acum += w;
            for (const lado of [-1, 1]) {          // −1: lado derecho de la persona (cuadrantes 1 y 4), a la izquierda
                const x = ancho / 2 + lado * a * Math.sin(t);
                const y = arcada === 'sup' ? 10 + b * (1 - Math.cos(t)) : alto - 10 - b * (1 - Math.cos(t));
                // la tangente a la elipse, para que cada óvalo siga al arco
                const dx = lado * a * Math.cos(t), dy = (arcada === 'sup' ? 1 : -1) * b * Math.sin(t);
                const cuadrante = arcada === 'sup' ? (lado < 0 ? 1 : 2) : (lado < 0 ? 4 : 3);
                out.push({ fdi: cuadrante * 10 + i + 1, x, y, giro: (Math.atan2(dy, dx) * 180) / Math.PI,
                           rx: w * escala * 0.5, ry: VL[arcada][i] * escala * 0.5 });
            }
        });
    }
    return out;
})();

/** El odontograma: las piezas que la biblioteca no trae, sólo el contorno y sin poder tocarlas. */
const Odontograma: React.FC<{ fdi: number; disponibles: Set<number>; onElegir: (fdi: number) => void }> = ({ fdi, disponibles, onElegir }) => (
    <svg id="corona-odontograma" viewBox={`0 0 ${ARCO.ancho} ${ARCO.alto}`} className="w-full h-auto select-none" role="group" aria-label="Pieza">
        <text x={ARCO.ancho / 2} y={ARCO.medio + 9} textAnchor="middle" className="fill-[rgb(var(--acento))] text-[26px] font-extrabold">{fdi}</text>
        <text x={ARCO.ancho / 2} y={ARCO.medio - 18} textAnchor="middle" className="fill-[rgb(var(--text-faint))] text-[8px] font-bold tracking-[0.12em]">SUPERIOR</text>
        <text x={ARCO.ancho / 2} y={ARCO.medio + 26} textAnchor="middle" className="fill-[rgb(var(--text-faint))] text-[8px] font-bold tracking-[0.12em]">INFERIOR</text>
        {PIEZAS_ARCO.map((p) => {
            const hay = disponibles.has(p.fdi), sel = p.fdi === fdi;
            return (
                <g key={p.fdi} data-fdi={p.fdi} onClick={() => hay && onElegir(p.fdi)}
                   className={`${hay ? 'cursor-pointer [&:hover>ellipse]:fill-[rgb(var(--acento)/0.25)]' : 'cursor-not-allowed'}`}>
                    <title>{hay ? `Pieza ${p.fdi}` : `Pieza ${p.fdi}: la biblioteca no la trae`}</title>
                    <ellipse cx={p.x} cy={p.y} rx={p.rx} ry={p.ry} transform={`rotate(${p.giro} ${p.x} ${p.y})`} strokeWidth={sel ? 1.6 : 1}
                             strokeDasharray={hay ? undefined : '2 2'}
                             className={sel ? 'fill-[rgb(var(--acento))] stroke-[rgb(var(--acento))]'
                                 : hay ? 'fill-[rgb(var(--text)/0.13)] stroke-[rgb(var(--text)/0.45)]' : 'fill-transparent stroke-[rgb(var(--text)/0.25)]'} />
                </g>
            );
        })}
    </svg>
);

/** Una forma: la miniatura de la corona `fdi` en esa forma. Sin esa pieza en la forma, apagada. */
const CeldaForma: React.FC<{ carpeta: string; fdi: number; nombre: string; detalle: string; elegida: boolean; onElegir: () => void }> = ({
    carpeta, fdi, nombre, detalle, elegida, onElegir,
}) => {
    const [img, setImg] = useState<string | null | undefined>(undefined);
    useEffect(() => {
        let vivo = true;
        setImg(undefined);
        void miniatura(carpeta, fdi).then((d) => vivo && setImg(d));
        return () => { vivo = false; };
    }, [carpeta, fdi]);
    const falta = img === null;
    return (
        <button onClick={onElegir} disabled={falta} title={falta ? `${nombre}: esta forma no trae la pieza ${fdi}` : `${nombre} · ${detalle}`}
                aria-pressed={elegida}
                className={`relative flex flex-col items-center rounded-lg pt-0.5 pb-0.5 ring-1 transition-colors disabled:opacity-35 ${
                    elegida ? 'ring-2 ring-[rgb(var(--acento))] bg-[rgb(var(--acento)/0.10)]' : 'ring-line hover:bg-surface-muted'}`}>
            <span className="grid place-items-center w-full aspect-square">
                {img ? <img src={img} alt="" className="w-full h-full object-contain" draggable={false} />
                    : <span className={`w-3 h-3 rounded-full ${img === undefined ? 'bg-line animate-pulse' : 'bg-transparent'}`} />}
            </span>
            <span className="text-[9.5px] font-bold leading-none pb-0.5 truncate max-w-full px-0.5">{nombre.replace(/^Forma\s*/, '')}</span>
        </button>
    );
};

/** El dibujo de la cúspide: profunda (picos altos) o plana. */
const IconoCuspides: React.FC<{ plana?: boolean }> = ({ plana }) => (
    <svg width="22" height="14" viewBox="0 0 22 14" aria-hidden="true" className="shrink-0 text-muted">
        <path d={plana ? 'M1 12 L5 8 L11 10 L17 8 L21 12' : 'M1 12 L5 2 L11 10 L17 2 L21 12'}
              fill="currentColor" fillOpacity={0.15} stroke="currentColor" strokeWidth={1.4} strokeLinejoin="round" />
    </svg>
);

/** El dial del giro: la flecha apunta a donde queda la cara vestibular. */
const Dial: React.FC<{ grados: number | null }> = ({ grados }) => (
    <svg width="24" height="24" viewBox="-12 -12 24 24" aria-hidden="true" className="shrink-0">
        <circle r="10" className="fill-[rgb(var(--surface-muted))] stroke-[rgb(var(--line))]" strokeWidth="1" />
        {grados !== null && (
            <g transform={`rotate(${-grados})`}>
                <path d="M0 0 L8 0" className="stroke-[rgb(var(--acento))]" strokeWidth="2" strokeLinecap="round" />
                <path d="M8 0 L5 -2.5 L5 2.5 Z" className="fill-[rgb(var(--acento))]" />
            </g>
        )}
        <circle r="1.6" className="fill-[rgb(var(--text-muted))]" />
    </svg>
);

/** De 0 (profundas, ×1,5) a 100 (planas, ×0,5); 50 es la biblioteca. */
const aDeslizador = (k: number) => Math.round((1.5 - k) * 100);
const deDeslizador = (v: number) => Math.round((1.5 - v / 100) * 100) / 100;

interface Props {
    biblioteca: Biblioteca | null;
    fdi: number;
    onFdi: (fdi: number) => void;
    forma: string;
    onForma: (id: string) => void;
    cuspides: number;
    onCuspides: (k: number) => void;
    giro: number | null;
    onGiro: (g: number) => void;
    corona: Corona | null;
    colocando: boolean;
    contactos: { mesial: 'clic' | 'vecino' | null; distal: 'clic' | 'vecino' | null };
    marcandoContacto: 'mesial' | 'distal' | null;
    onMarcarContacto: (k: 'mesial' | 'distal') => void;
    hayContactosMano: boolean;
    onBorrarContactos: () => void;
}

export const OpcionesCorona: React.FC<Props> = ({
    biblioteca, fdi, onFdi, forma, onForma, cuspides, onCuspides, giro, onGiro, corona, colocando,
    contactos, marcandoContacto, onMarcarContacto, hayContactosMano, onBorrarContactos,
}) => {
    const [plegada, setPlegada] = useState(false);
    const formas = biblioteca?.formas ?? [];
    const credito = formas.find((f, i) => (forma ? f.id === forma : i === 0))?.credito;
    const posterior = fdi % 10 >= 4;
    const giroVisto = giro ?? (corona?.giro_propuesto_grados != null ? Math.round(corona.giro_propuesto_grados / 5) * 5 : null);
    const titulo = 'text-[10px] font-bold uppercase tracking-[0.1em] text-faint';

    return (
        <div id="opciones-corona" className="absolute top-3 left-3 z-10 w-[272px] max-h-[calc(100%-1.5rem)] overflow-y-auto rounded-2xl vidrio text-[12px]">
            <div className="flex items-center gap-2 px-3 pt-2.5 pb-2">
                <span className="material-symbols-outlined text-[18px] text-acento">dentistry</span>
                <span className="font-extrabold text-[13px]">Pieza {fdi}</span>
                {colocando && <span className="text-[11px] text-muted">colocando…</span>}
                <span className="flex-1" />
                <button onClick={() => setPlegada((v) => !v)} title={plegada ? 'Mostrar las opciones' : 'Plegar las opciones'}
                        className="grid place-items-center w-7 h-7 rounded-lg text-muted hover:text-body hover:bg-surface-muted">
                    <span className="material-symbols-outlined text-[18px]">{plegada ? 'expand_more' : 'expand_less'}</span>
                </button>
            </div>
            {!plegada && (
                <div className="px-3 pb-3 flex flex-col gap-3">
                    {biblioteca && !biblioteca.coronas.length ? (
                        <p className="text-aviso" title="Desde el código: cp -R Frontend/biblioteca-libre Frontend/public/coronas (la biblioteca libre, ver su LEEME.md), o tu propia biblioteca">
                            Falta la biblioteca de coronas
                        </p>
                    ) : (
                        <Odontograma fdi={fdi} disponibles={new Set((biblioteca?.coronas ?? []).map((c) => c.fdi))} onElegir={onFdi} />
                    )}

                    {formas.length > 1 && (
                        <div>
                            <div className={`${titulo} pb-1.5`}>Forma</div>
                            <div id="corona-formas" className="grid grid-cols-5 gap-1">
                                {formas.map((f, i) => (
                                    <CeldaForma key={f.id} carpeta={f.carpeta} fdi={fdi} nombre={f.nombre}
                                                detalle={`el 11 de esta forma: ${f.incisivo_11_mm.mesiodistal.toFixed(1).replace('.', ',')} × ${f.incisivo_11_mm.alto.toFixed(1).replace('.', ',')} mm`}
                                                elegida={(i === 0 ? '' : f.id) === forma} onElegir={() => onForma(i === 0 ? '' : f.id)} />
                                ))}
                            </div>
                        </div>
                    )}
                    {/* la forma elegida, o la primera (su valor es '') — sin esto, una biblioteca de una sola forma no mostraba su crédito */}
                    {credito && <p id="corona-forma-credito" className="text-[10.5px] leading-snug text-muted">{credito}</p>}

                    {posterior && (
                        <div>
                            <div className="flex items-baseline justify-between pb-1">
                                <span className={titulo}>Cúspides</span>
                                <span className="text-[11px] font-bold tabular-nums">
                                    {cuspides === 1 ? 'las de la biblioteca' : `×${String(cuspides).replace('.', ',')} · ${cuspides > 1 ? 'más profundas' : 'más planas'}`}
                                </span>
                            </div>
                            <div className="flex items-center gap-2"
                                 title="Profundas o planas: mueve las fosas, no las puntas ni el tercio cervical. Doble clic: las de la biblioteca">
                                <IconoCuspides />
                                <input id="corona-cuspides" type="range" min={0} max={100} step={5} value={aDeslizador(cuspides)}
                                       onChange={(e) => onCuspides(deDeslizador(Number(e.target.value)))}
                                       onDoubleClick={() => onCuspides(1)}
                                       className="flex-1 accent-[color:rgb(var(--acento))]" aria-label="Profundidad de las cúspides" />
                                <IconoCuspides plana />
                            </div>
                        </div>
                    )}

                    <div>
                        <div className={`${titulo} pb-1`}>Giro</div>
                        <div className="flex items-center gap-2">
                            <Dial grados={giroVisto} />
                            <input type="range" min={0} max={355} step={5} value={giroVisto ?? 0}
                                   onChange={(e) => onGiro(Number(e.target.value))}
                                   className="flex-1 min-w-0 accent-[color:rgb(var(--acento))]" id="corona-giro" aria-label="Giro" />
                            <span className={`text-[11.5px] font-bold tabular-nums w-[52px] text-right ${giro === null ? 'text-aviso' : ''}`}>
                                {giro !== null ? `${String(Math.round(giro * 10) / 10).replace('.', ',')}°` : corona?.giro_propuesto_grados != null ? `${Math.round(corona.giro_propuesto_grados)}° prop.` : 'sin declarar'}
                            </span>
                        </div>
                        {/* el Motor coloca con el giro que propone el contorno de la arcada; queda declarado cuando
                            alguien lo confirma mirando la corona */}
                        {giro === null && corona?.giro_propuesto_grados != null && (
                            <button id="confirmar-giro" onClick={() => onGiro(corona.giro_propuesto_grados!)}
                                    className="mt-1.5 w-full h-[28px] rounded-lg btn-primario text-[11.5px] font-bold"
                                    title="La cara vestibular queda hacia afuera del arco: confirmar este giro">
                                Confirmar el giro propuesto
                            </button>
                        )}
                    </div>

                    <div>
                        <div className="flex items-center justify-between pb-1">
                            <span className={titulo}>Contactos</span>
                            {hayContactosMano && (
                                <button id="contactos-borrar" onClick={onBorrarContactos} className="flex items-center gap-0.5 text-[11px] text-muted hover:text-body"
                                        title="Volver a los contactos encontrados">
                                    <span className="material-symbols-outlined text-[14px]">undo</span>encontrados
                                </button>
                            )}
                        </div>
                        <div className="flex items-center justify-center gap-1.5">
                            {(['mesial', 'distal'] as const).map((k, i) => {
                                const origen = contactos[k];
                                const boton = (
                                    <button key={k} id={`contacto-${k}`} onClick={() => onMarcarContacto(k)}
                                            className={`h-[30px] px-2.5 rounded-lg text-[11.5px] font-bold ring-1 ${
                                                marcandoContacto === k ? 'btn-primario ring-transparent'
                                                    : origen === 'clic' ? 'ring-[rgb(var(--acento))] text-acento'
                                                        : origen === null ? 'ring-[rgb(var(--aviso))] text-aviso' : 'ring-line'}`}
                                            title={`${k === 'mesial' ? 'Mesial' : 'Distal'}: ${origen === 'clic' ? 'marcado a mano'
                                                : origen === 'vecino' ? 'encontrado en el vecino' : 'no se encontró'}. Clic y después clic sobre el vecino, donde toca.`}>
                                        {k === 'mesial' ? 'Mesial' : 'Distal'}
                                    </button>
                                );
                                return i === 0 ? [boton, (
                                    <svg key="diente" width="30" height="26" viewBox="0 0 30 26" aria-hidden="true">
                                        <rect x="5" y="3" width="20" height="20" rx="7" className="fill-[rgb(var(--surface))] stroke-[rgb(var(--line))]" />
                                        {(['mesial', 'distal'] as const).map((s, j) => (
                                            <circle key={s} cx={j === 0 ? 5 : 25} cy="13" r="3.2"
                                                    className={contactos[s] === null ? 'fill-[rgb(var(--aviso))]' : 'fill-[rgb(var(--acento))]'} />
                                        ))}
                                    </svg>
                                )] : boton;
                            })}
                        </div>
                        {marcandoContacto && <p className="pt-1 text-center text-[11px] text-acento">clic sobre el vecino {marcandoContacto}</p>}
                    </div>
                </div>
            )}
        </div>
    );
};

/**
 * UNA DISTANCIA DE LA OCLUSIÓN, con su escala de color: rojo = la corona se mete (negativo), verde = contacto justo
 * (0), azul = queda luz (positivo). La misma lectura que los mapas de distancia de los CAD. El número exacto se sigue
 * escribiendo al lado; el deslizador es para mover rápido y ver dónde cae.
 */
export const DistanciaConEscala: React.FC<{
    id: string; etiqueta: string; valor: number; min: number; max: number; onCambio: (v: number) => void; soloPositiva?: boolean;
}> = ({ id, etiqueta, valor, min, max, onCambio, soloPositiva }) => {
    const cero = ((0 - min) / (max - min)) * 100;
    const fondo = soloPositiva
        ? 'linear-gradient(90deg, rgb(16 185 129) 0%, rgb(245 158 11) 100%)'
        : `linear-gradient(90deg, rgb(225 29 72) 0%, rgb(251 146 60) ${cero * 0.7}%, rgb(16 185 129) ${cero}%, rgb(56 189 248) ${cero + (100 - cero) * 0.5}%, rgb(37 99 235) 100%)`;
    const color = soloPositiva ? 'text-body' : valor < 0 ? 'text-riesgo' : valor === 0 ? 'text-ok' : 'text-acento';
    return (
        <div>
            <label className="flex items-center justify-between gap-2">
                <span className="text-muted">{etiqueta}</span>
                <span className="flex items-center gap-1">
                    <input id={id} type="number" step={5} value={valor} onChange={(e) => onCambio(Number(e.target.value))}
                           className={`w-16 h-7 rounded-md bg-surface border border-line px-1.5 text-right tabular-nums font-bold ${color}`} />
                    <span className="text-[10.5px] text-faint">µm</span>
                </span>
            </label>
            <div className="relative mt-1.5 h-[18px]">
                <div className="absolute inset-x-0 top-[6px] h-[6px] rounded-full opacity-80" style={{ background: fondo }} />
                {!soloPositiva && <div className="absolute top-[3px] w-px h-[12px] bg-[rgb(var(--text))]/50" style={{ left: `${cero}%` }} />}
                <input type="range" min={min} max={max} step={5} value={Math.min(max, Math.max(min, valor))}
                       onChange={(e) => onCambio(Number(e.target.value))} aria-label={etiqueta}
                       className="deslizador-escala absolute inset-0 w-full" />
            </div>
            {!soloPositiva && (
                <div className="relative h-[13px] text-[9.5px] text-faint">
                    <span className="absolute left-0">se mete</span>
                    <span className="absolute -translate-x-1/2" style={{ left: `${cero}%` }}>contacto</span>
                    <span className="absolute right-0">luz</span>
                </div>
            )}
        </div>
    );
};
