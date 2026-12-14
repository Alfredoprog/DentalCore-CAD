/**
 * LAS PIEZAS INTERACTIVAS DEL MANUAL. Ninguna trae un número clínico propio: o son geometría (la fresa redonda que no
 * entra en un rincón, el agrandado para el sinterizado), o muestran la biblioteca del programa, o explican una
 * definición (veracidad y precisión, ISO 5725). Los números clínicos van en el texto, cada uno con su fuente.
 */
import React, { useEffect, useRef, useState } from 'react';
import * as THREE from 'three';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';
import { DRACOLoader } from 'three/examples/jsm/loaders/DRACOLoader.js';
import type { Biblioteca } from '../../motor';

const Tarjeta: React.FC<{ titulo: string; icono: string; children: React.ReactNode; pie?: React.ReactNode }> = ({ titulo, icono, children, pie }) => (
    <figure className="my-5 rounded-2xl bg-white ring-1 ring-line shadow-[var(--sombra-isla)] overflow-hidden">
        <figcaption className="flex items-center gap-2 px-4 h-10 bg-surface-muted text-[12px] font-extrabold uppercase tracking-[0.08em] text-acento">
            <span className="material-symbols-outlined text-[18px]">{icono}</span>{titulo}
        </figcaption>
        <div className="p-4">{children}</div>
        {pie && <div className="px-4 pb-3 text-[12px] text-muted leading-relaxed">{pie}</div>}
    </figure>
);

const Deslizador: React.FC<{ etiqueta: string; valor: number; min: number; max: number; paso: number; unidad: string;
    onCambio: (v: number) => void; id?: string }> = ({ etiqueta, valor, min, max, paso, unidad, onCambio, id }) => (
    <label className="flex items-center gap-3 text-[12.5px]">
        <span className="w-[150px] text-muted">{etiqueta}</span>
        <input id={id} type="range" min={min} max={max} step={paso} value={valor} onChange={(e) => onCambio(Number(e.target.value))}
               className="flex-1 accent-[color:var(--acento)]" />
        <span className="w-[70px] text-right font-bold tabular-nums">{String(valor).replace('.', ',')} {unidad}</span>
    </label>
);

// ── 1. EL FLUJO DIGITAL ──────────────────────────────────────────────────────────────────────────────────────────────
const ETAPAS = [
    { id: 'escaneo', icono: 'photo_camera', titulo: 'Escaneo', texto: 'El escáner intraoral (o el de laboratorio, sobre un modelo de yeso) toma miles de imágenes y arma una superficie 3D de dientes y encía. Sale un archivo de malla: STL, PLY u OBJ.' },
    { id: 'archivo', icono: 'description', titulo: 'Archivo', texto: 'La malla viaja al laboratorio con el pedido: qué pieza, qué material, qué color. Con formatos abiertos cualquier programa la lee.' },
    { id: 'cad', icono: 'design_services', titulo: 'Diseño (CAD)', texto: 'En este programa: se marca el margen, se coloca un diente de biblioteca, se ajustan contactos y oclusión, y el programa arma la pieza sólida y mide si se puede fabricar.' },
    { id: 'cam', icono: 'precision_manufacturing', titulo: 'Fabricación (CAM)', texto: 'La pieza se fresa de un disco o bloque (sustractivo) o se imprime capa por capa (aditivo). El programa de fabricación acomoda las piezas, calcula las trayectorias de la fresa o los soportes.' },
    { id: 'boca', icono: 'sentiment_satisfied', titulo: 'Prueba y colocación', texto: 'Terminación (sinterizado, maquillaje, glaseado o pulido), prueba en boca y cementado. Lo que no calza vuelve atrás: muchas veces el problema empezó en el escaneo.' },
] as const;

export const FlujoDigital: React.FC = () => {
    const [i, setI] = useState(0);
    return (
        <Tarjeta titulo="El camino de un trabajo digital" icono="route" pie="Tocá cada etapa. El programa es la del medio: recibe la malla del escaneo y entrega el archivo de fabricación, con lo medido.">
            <div className="flex items-stretch gap-1.5">
                {ETAPAS.map((e, k) => (
                    <React.Fragment key={e.id}>
                        <button id={`manual-flujo-${e.id}`} onClick={() => setI(k)}
                                className={`flex-1 flex flex-col items-center gap-1 py-2.5 rounded-xl text-[11.5px] font-bold transition ${
                                    i === k ? 'bg-acento text-white shadow-md' : e.id === 'cad' ? 'bg-sky-50 text-acento ring-1 ring-sky-200' : 'bg-surface-muted text-body hover:bg-sky-50'}`}>
                            <span className="material-symbols-outlined text-[22px]">{e.icono}</span>{e.titulo}
                        </button>
                        {k < ETAPAS.length - 1 && <span className="self-center material-symbols-outlined text-[16px] text-faint">chevron_right</span>}
                    </React.Fragment>
                ))}
            </div>
            <p className="mt-3 text-[13px] leading-relaxed text-body">{ETAPAS[i].texto}</p>
        </Tarjeta>
    );
};

// ── 2. VERACIDAD Y PRECISIÓN (ISO 5725) ──────────────────────────────────────────────────────────────────────────────
// Cuatro casos sobre la misma diana: el centro es la medida real (el diente), cada punto un escaneo repetido.
const CASOS = [
    { id: 'buena', titulo: 'Veraz y preciso', centro: [0, 0], dispersion: 4, texto: 'Los escaneos caen juntos y alrededor del valor real: es lo que se busca.' },
    { id: 'precisa', titulo: 'Preciso, poco veraz', centro: [26, -18], dispersion: 4, texto: 'Repetir da siempre lo mismo… corrido. Un error sistemático: repetir el escaneo no lo arregla.' },
    { id: 'veraz', titulo: 'Veraz, poco preciso', centro: [0, 0], dispersion: 22, texto: 'En promedio está bien, pero cada escaneo sale distinto: un solo escaneo puede caer lejos.' },
    { id: 'mala', titulo: 'Ni veraz ni preciso', centro: [-24, 20], dispersion: 22, texto: 'Corrido y disperso: hay que revisar el equipo y la técnica.' },
] as const;

// puntos fijos (no aleatorios): la figura es la misma cada vez que se abre
const RUIDO = [[0.2, -0.5], [-0.7, 0.3], [0.6, 0.6], [-0.3, -0.9], [0.9, -0.1], [-0.8, -0.4], [0.1, 0.95], [0.45, -0.85]];

export const Diana: React.FC = () => {
    const [c, setC] = useState(0);
    const k = CASOS[c];
    return (
        <Tarjeta titulo="Veracidad y precisión" icono="target"
                 pie="Veracidad (trueness): qué tan cerca cae el promedio del valor real. Precisión: qué tan parecidos salen entre sí escaneos repetidos. Son las dos partes de la exactitud según la norma ISO 5725.">
            <div className="flex gap-4 items-center">
                <svg viewBox="-80 -80 160 160" className="w-[190px] h-[190px] shrink-0">
                    {[70, 52, 34, 16].map((r, n) => <circle key={r} r={r} fill={n % 2 ? '#fff' : 'rgb(var(--surface-muted))'} stroke="rgb(var(--line))" />)}
                    <circle r={3} fill="rgb(var(--acento))" />
                    {RUIDO.map(([x, y], n) => (
                        <circle key={n} cx={k.centro[0] + x * k.dispersion} cy={k.centro[1] + y * k.dispersion} r={4.2}
                                fill="rgb(var(--riesgo))" fillOpacity={0.85} stroke="#fff" strokeWidth={1.2} />
                    ))}
                </svg>
                <div className="flex-1 space-y-1.5">
                    {CASOS.map((x, n) => (
                        <button key={x.id} id={`manual-diana-${x.id}`} onClick={() => setC(n)}
                                className={`w-full text-left px-3 py-1.5 rounded-lg text-[12.5px] font-bold ${n === c ? 'bg-acento text-white' : 'bg-surface-muted hover:bg-sky-50'}`}>
                            {x.titulo}
                        </button>
                    ))}
                    <p className="text-[12.5px] leading-relaxed pt-1">{k.texto}</p>
                </div>
            </div>
        </Tarjeta>
    );
};

// ── 3. LA FRESA REDONDA EN UN RINCÓN ─────────────────────────────────────────────────────────────────────────────────
// Geometría pura: una fresa de radio r no llega al fondo de un rincón recto; queda material en un cuarto de círculo.
export const RadioFresa: React.FC = () => {
    const [d, setD] = useState(1);
    const r = d / 2;
    const esc = 40;                                      // px por mm
    const sobra = r * (Math.SQRT2 - 1);                  // lo que queda en la diagonal del rincón
    return (
        <Tarjeta titulo="Por qué importa el diámetro de la fresa" icono="trip_origin"
                 pie={<>Una fresa redonda no entra en un rincón recto: deja un redondeo de su mismo radio. Por eso el diseño del interior
                     de la corona compensa el radio de la fresa y por eso los rincones de la preparación tienen que ser redondeados. El
                     diámetro de cada fresa lo dice el fabricante de la fresadora.</>}>
            <Deslizador id="manual-fresa" etiqueta="Diámetro de la fresa" valor={d} min={0.3} max={2.5} paso={0.1} unidad="mm" onCambio={setD} />
            <svg viewBox="0 0 260 150" className="mt-3 w-full h-[150px]">
                <path d="M30 20 L30 130 L230 130" fill="none" stroke="rgb(var(--text))" strokeWidth={2} />
                <path d={`M30 ${130 - r * esc} A ${r * esc} ${r * esc} 0 0 0 ${30 + r * esc} 130 L30 130 Z`} fill="rgb(var(--riesgo))" fillOpacity={0.35} />
                <circle cx={30 + r * esc} cy={130 - r * esc} r={r * esc} fill="rgb(var(--acento))" fillOpacity={0.18} stroke="rgb(var(--acento))" strokeWidth={1.5} />
                <text x={40 + 2 * r * esc} y={124 - r * esc} fontSize={11} fill="rgb(var(--text-muted))">fresa</text>
                <text x={36} y={146} fontSize={10.5} fill="rgb(var(--riesgo))">material que no se puede sacar</text>
            </svg>
            <div className="text-[12.5px]">En la diagonal del rincón quedan <b className="tabular-nums">{sobra.toFixed(2).replace('.', ',')} mm</b> sin fresar
                (radio × (√2 − 1)).</div>
        </Tarjeta>
    );
};

// ── 4. EL AGRANDADO PARA EL SINTERIZADO ──────────────────────────────────────────────────────────────────────────────
// La zirconia se fresa «en verde» (presinterizada) y se contrae en el horno: el diseño se fresa agrandado. El factor
// exacto viene impreso en cada disco o bloque; acá se elige para ver la cuenta.
export const Sinterizado: React.FC = () => {
    const [s, setS] = useState(20);
    const f = 1 / (1 - s / 100);
    const ancho = 10;
    return (
        <Tarjeta titulo="Fresar grande para que quede justo" icono="local_fire_department"
                 pie="El factor de agrandado lo trae impreso cada disco o bloque (cambia de un lote a otro): el programa de fabricación lo lee de ahí. Acá se mueve sólo para ver la cuenta.">
            <Deslizador id="manual-sinterizado" etiqueta="Contracción lineal" valor={s} min={10} max={30} paso={1} unidad="%" onCambio={setS} />
            <div className="mt-4 flex items-end justify-center gap-10 h-[120px]">
                <div className="flex flex-col items-center gap-1.5">
                    <div className="rounded-[14px] bg-amber-100 ring-1 ring-amber-300" style={{ width: ancho * f * 7, height: 8 * f * 7 }} />
                    <span className="text-[11.5px] text-muted">fresada (en verde): <b className="text-body tabular-nums">{(ancho * f).toFixed(1).replace('.', ',')} mm</b></span>
                </div>
                <span className="material-symbols-outlined text-[26px] text-faint mb-8">arrow_forward</span>
                <div className="flex flex-col items-center gap-1.5">
                    <div className="rounded-[12px] bg-white ring-2 ring-acento" style={{ width: ancho * 7, height: 8 * 7 }} />
                    <span className="text-[11.5px] text-muted">después del horno: <b className="text-body">{ancho} mm</b></span>
                </div>
            </div>
            <div className="mt-2 text-[12.5px] text-center">Factor de agrandado = 1 / (1 − contracción) = <b className="tabular-nums">{f.toFixed(3).replace('.', ',')}</b></div>
        </Tarjeta>
    );
};

// ── 5. LA BIBLIOTECA DEL PROGRAMA, EN 3D ─────────────────────────────────────────────────────────────────────────────
const PIEZAS = [
    { fdi: 11, nombre: 'Incisivo central superior' }, { fdi: 13, nombre: 'Canino superior' },
    { fdi: 14, nombre: 'Primer premolar superior' }, { fdi: 16, nombre: 'Primer molar superior' },
    { fdi: 36, nombre: 'Primer molar inferior' }, { fdi: 41, nombre: 'Incisivo central inferior' },
] as const;
const VISTAS = { vestibular: [0, 1, 0.15], oclusal: [0, 0.05, 1], mesial: [1, 0, 0.15] } as const;

export const VisorDiente: React.FC = () => {
    const caja = useRef<HTMLDivElement>(null);
    const mundo = useRef<{ escena: THREE.Scene; camara: THREE.PerspectiveCamera; orbita: OrbitControls; pieza: THREE.Mesh | null } | null>(null);
    const [fdi, setFdi] = useState<number>(16);
    const [forma, setForma] = useState('');
    const [formas, setFormas] = useState<NonNullable<Biblioteca['formas']>>([]);
    const [vista, setVista] = useState<keyof typeof VISTAS>('vestibular');
    const [error, setError] = useState<string | null>(null);

    useEffect(() => {
        fetch('/coronas/coronas.json').then((r) => (r.ok ? r.json() : Promise.reject()))
            .then((b: Biblioteca) => setFormas(b.formas ?? []), () => setError('Esta instalación no trae biblioteca de coronas.'));
        const el = caja.current!;
        const render = new THREE.WebGLRenderer({ antialias: true, alpha: true });
        render.setPixelRatio(window.devicePixelRatio);
        el.appendChild(render.domElement);
        const escena = new THREE.Scene();
        escena.add(new THREE.HemisphereLight(0xffffff, 0x8899aa, 0.95));
        const camara = new THREE.PerspectiveCamera(30, 1, 0.1, 500);
        const luz = new THREE.DirectionalLight(0xffffff, 0.75);
        luz.position.set(0.3, 0.4, 1);
        camara.add(luz);
        escena.add(camara);
        camara.up.set(0, 0, 1);                          // la biblioteca tiene el oclusal en +Z
        const orbita = new OrbitControls(camara, render.domElement);
        orbita.enableDamping = true;
        mundo.current = { escena, camara, orbita, pieza: null };
        const medir = () => {
            const { width, height } = el.getBoundingClientRect();
            render.setSize(width, height);
            camara.aspect = width / Math.max(1, height);
            camara.updateProjectionMatrix();
        };
        medir();
        const ro = new ResizeObserver(medir);
        ro.observe(el);
        let id = 0;
        const cuadro = () => { orbita.update(); render.render(escena, camara); id = requestAnimationFrame(cuadro); };
        cuadro();
        return () => { cancelAnimationFrame(id); ro.disconnect(); orbita.dispose(); render.dispose(); el.removeChild(render.domElement); };
    }, []);

    useEffect(() => {
        const m = mundo.current;
        if (!m) return;
        const carpeta = formas.find((f) => f.id === forma)?.carpeta ?? '.';
        const ruta = `/coronas/${carpeta === '.' ? '' : `${carpeta}/`}corona_${fdi}.drc`;
        const cargador = new DRACOLoader();
        cargador.setDecoderPath('/draco/');
        let vivo = true;
        cargador.load(ruta, (g) => {
            if (!vivo) return;
            g.computeVertexNormals();
            if (m.pieza) { m.escena.remove(m.pieza); m.pieza.geometry.dispose(); }
            const pieza = new THREE.Mesh(g, new THREE.MeshStandardMaterial({ color: 0xf2eee6, roughness: 0.45, metalness: 0 }));
            m.escena.add(pieza);
            m.pieza = pieza;
            setError(null);
            cargador.dispose();
        }, undefined, () => { if (vivo) setError(`No se pudo leer ${ruta}.`); cargador.dispose(); });
        return () => { vivo = false; };
    }, [fdi, forma, formas]);

    useEffect(() => {
        const m = mundo.current;
        if (!m) return;
        // el vestibular es +Y en los cuadrantes 1 y 3 y −Y en 2 y 4 (`colocar_corona.mesial_en_y`)
        const q = Math.floor(fdi / 10);
        const [x, y, z] = VISTAS[vista];
        const v = new THREE.Vector3(x, (q === 2 || q === 4) ? -y : y, z).normalize();
        m.orbita.target.set(0, 0, 0);
        m.camara.position.copy(v.multiplyScalar(36));
        m.camara.lookAt(0, 0, 0);
    }, [vista, fdi]);

    return (
        <Tarjeta titulo="Los dientes de la biblioteca" icono="dentistry"
                 pie="Son los mismos dientes que el programa coloca en «Corona» y en el encerado. Girá con el botón izquierdo, acercá con la rueda. Las formas son el mismo diente con otro contorno: mirá cómo cambian las líneas de la cara vestibular o los surcos del molar.">
            <div className="flex gap-3">
                <div ref={caja} className="relative w-[58%] h-[290px] rounded-xl bg-gradient-to-b from-slate-50 to-slate-200 overflow-hidden">
                    {error && <div className="absolute inset-0 grid place-items-center text-[12px] text-aviso p-4 text-center">{error}</div>}
                </div>
                <div className="flex-1 space-y-2 text-[12.5px]">
                    <div className="grid grid-cols-2 gap-1">
                        {PIEZAS.map((p) => (
                            <button key={p.fdi} id={`manual-pieza-${p.fdi}`} onClick={() => setFdi(p.fdi)} title={p.nombre}
                                    className={`px-2 py-1.5 rounded-lg text-left font-bold ${fdi === p.fdi ? 'bg-acento text-white' : 'bg-surface-muted hover:bg-sky-50'}`}>
                                {p.fdi} <span className="font-normal opacity-80 text-[11px]">{p.nombre.split(' ')[0]}</span>
                            </button>
                        ))}
                    </div>
                    <div className="text-[11.5px] text-muted">{PIEZAS.find((p) => p.fdi === fdi)?.nombre}</div>
                    <div className="flex gap-1">
                        {(Object.keys(VISTAS) as (keyof typeof VISTAS)[]).map((k) => (
                            <button key={k} onClick={() => setVista(k)}
                                    className={`flex-1 py-1 rounded-lg capitalize ${vista === k ? 'ring-2 ring-acento font-bold text-acento' : 'ring-1 ring-line'}`}>{k}</button>
                        ))}
                    </div>
                    {formas.length > 1 && (
                        <select id="manual-forma" value={forma} onChange={(e) => setForma(e.target.value)}
                                className="w-full h-8 px-2 rounded-lg ring-1 ring-line bg-white">
                            {formas.map((f, i) => <option key={f.id} value={i === 0 ? '' : f.id}>{f.nombre}</option>)}
                        </select>
                    )}
                </div>
            </div>
        </Tarjeta>
    );
};

// ── 6. AUTOEVALUACIÓN ────────────────────────────────────────────────────────────────────────────────────────────────
export interface Pregunta { texto: string; opciones: string[]; correcta: number; porque: string }

export const Preguntas: React.FC<{ preguntas: Pregunta[]; onTodas?: () => void }> = ({ preguntas, onTodas }) => {
    const [elegidas, setElegidas] = useState<(number | null)[]>(() => preguntas.map(() => null));
    const bien = elegidas.filter((e, i) => e === preguntas[i].correcta).length;
    useEffect(() => { if (bien === preguntas.length && preguntas.length) onTodas?.(); }, [bien, preguntas.length, onTodas]);
    return (
        <section className="mt-8">
            <h3 className="flex items-center gap-2 text-[13px] font-extrabold uppercase tracking-[0.08em] text-acento">
                <span className="material-symbols-outlined text-[18px]">quiz</span>Para comprobar
                <span className="ml-auto normal-case tracking-normal text-[12px] font-bold text-muted">{bien} de {preguntas.length} bien</span>
            </h3>
            {preguntas.map((p, i) => {
                const e = elegidas[i];
                return (
                    <div key={i} className="mt-3 p-3.5 rounded-2xl bg-white ring-1 ring-line">
                        <div className="text-[13.5px] font-bold leading-snug">{i + 1}. {p.texto}</div>
                        <div className="mt-2 grid gap-1.5">
                            {p.opciones.map((o, k) => {
                                const marcada = e === k;
                                const color = e === null ? 'ring-line hover:bg-sky-50' : k === p.correcta && marcada ? 'ring-ok bg-emerald-50'
                                    : marcada ? 'ring-riesgo bg-rose-50' : 'ring-line opacity-70';
                                return (
                                    <button key={k} onClick={() => setElegidas((x) => x.map((y, j) => (j === i ? k : y)))}
                                            className={`text-left px-3 py-2 rounded-xl ring-1 text-[13px] leading-snug ${color}`}>{o}</button>
                                );
                            })}
                        </div>
                        {e !== null && (
                            <div className={`mt-2 text-[12.5px] leading-relaxed ${e === p.correcta ? 'text-ok' : 'text-riesgo'}`}>
                                <b>{e === p.correcta ? 'Bien.' : 'No.'}</b> <span className="text-body">{p.porque}</span>
                            </div>
                        )}
                    </div>
                );
            })}
        </section>
    );
};

export const INTERACTIVOS = { flujo: FlujoDigital, diana: Diana, fresa: RadioFresa, sinterizado: Sinterizado, visor: VisorDiente } as const;
export type Interactivo = keyof typeof INTERACTIVOS;
