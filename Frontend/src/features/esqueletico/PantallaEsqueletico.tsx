/**
 * ESQUELÉTICO (prótesis parcial removible): la arcada con sus pilares → la vía de inserción → en cada pilar el centro,
 * el apoyo y las puntas de los brazos → el borde del conector mayor y de cada silla → las medidas con su fuente → el
 * armazón entero (`esqueletico_armazon`).
 *
 * El Motor mide y decide; la pantalla muestra lo que devuelve sin reescribirlo (AI_CONTEXT: «el motor emite, la interfaz no
 * decide»).
 */
import { useMemo, useState } from 'react';
import { VolverAlDiseno } from '../navegacion/pantallas';
import { archivoDelMotor, pedir, subirAlMotor, type Catalogo, type EsqueleticoArmazon, type EsqueleticoParalelizado,
    type MallaAbierta, type PiezaCaso } from '../../motor';
import { CasoCAD } from '../diseno/CasoCAD';
import { LienzoCAD } from '../diseno/LienzoCAD';
import { BotonGuia, GuiaTrabajo, useGuiaAbierta } from '../tour/GuiaTrabajo';
import { LECCIONES_ESQUELETICO, pasoEsqueletico, type ProgresoEsqueletico } from '../tour/leccionesEsqueletico';

const archivo = (p: PiezaCaso) => p.ruta.split('/').pop() ?? p.ruta;
const num = (t: string) => Number(t.replace(',', '.'));
const lleno = (t: string) => t.trim() !== '' && Number.isFinite(num(t));
const mm = (x: number | null | undefined, d = 2) => (x == null ? '—' : `${x.toFixed(d).replace('.', ',')} mm`);
type P3 = [number, number, number];

const BRAZO = [
    { k: 'profundidad_socavado_mm', etiqueta: 'Socavado de la punta', ayuda: 'dónde termina el retentivo, medido como con la galga' },
    { k: 'ancho_base_mm', etiqueta: 'Ancho donde nace', ayuda: 'la media caña junto al apoyo' },
    { k: 'ancho_punta_mm', etiqueta: 'Ancho en la punta', ayuda: 'no más que donde nace' },
    { k: 'espesor_base_mm', etiqueta: 'Espesor donde nace', ayuda: 'se afina en la misma proporción que el ancho' },
] as const;
const BARRA = [
    { k: 'profundidad_socavado_mm', etiqueta: 'Socavado de la punta (barra)', ayuda: 'dónde queda la punta de la barra en I' },
    { k: 'ancho_mm', etiqueta: 'Ancho de la barra', ayuda: 'la media caña' },
    { k: 'espesor_mm', etiqueta: 'Espesor de la barra', ayuda: '' },
    { k: 'contacto_mm', etiqueta: 'Contacto con el diente', ayuda: 'cuánto toca, desde la punta hacia cervical' },
    { k: 'alivio_mm', etiqueta: 'Alivio sobre la encía', ayuda: 'cuánto queda separada donde cruza la encía' },
] as const;
const PLACA = [
    { k: 'ancho_mm', etiqueta: 'Ancho de la placa proximal', ayuda: 'a lo largo de la cara, de vestibular a lingual' },
    { k: 'alto_mm', etiqueta: 'Alto de la placa', ayuda: 'desde arriba hacia cervical' },
    { k: 'espesor_mm', etiqueta: 'Espesor de la placa', ayuda: '' },
] as const;
const APOYO = [
    { k: 'largo_mm', etiqueta: 'Largo del apoyo', ayuda: 'desde el reborde marginal hacia el centro del diente' },
    { k: 'ancho_mm', etiqueta: 'Ancho del apoyo', ayuda: '' },
    { k: 'espesor_mm', etiqueta: 'Espesor del apoyo', ayuda: 'en el centro de la cuchara' },
] as const;
const CONECTOR = [
    { k: 'espesor_mm', etiqueta: 'Espesor del conector', ayuda: 'el mayor y las placas que bajan de los apoyos' },
    { k: 'espesor_minimo_mm', etiqueta: 'Mínimo de la aleación', ayuda: 'por debajo de esto no aprueba' },
    { k: 'ancho_menor_mm', etiqueta: 'Ancho de la placa proximal', ayuda: 'el conector menor que baja del apoyo a la brecha' },
] as const;
const SILLA = [
    { k: 'alivio_mm', etiqueta: 'Alivio debajo de la malla', ayuda: 'el espacio para la resina de la base' },
    { k: 'espesor_mm', etiqueta: 'Espesor de la malla', ayuda: '' },
    { k: 'agujero_mm', etiqueta: 'Lado del agujero', ayuda: 'agujeros cuadrados' },
    { k: 'barra_mm', etiqueta: 'Metal entre agujeros', ayuda: 'también el marco sin agujeros junto al borde' },
] as const;

type Tipo = 'circunferencial' | 'anular' | 'barra';
const TIPOS: [Tipo, string, string][] = [
    ['circunferencial', 'Circunferencial', 'el brazo por el lado corto, desde el apoyo hasta la punta'],
    ['anular', 'Anular', 'la vuelta larga alrededor del pilar (el molar inclinado, con el socavado del lado del apoyo)'],
    ['barra', 'Barra en I', 'entra desde la encía y toca el diente sólo en la punta; con un apoyo mesial es el RPI'],
];
interface Pilar { centro: P3; tipo: Tipo; apoyo?: P3; retentivo?: P3; origen?: P3; placa?: P3; reciproco?: P3; ecuador?: number[][]; socavado?: number[][] }
type Marcando = null | 'centro' | 'apoyo' | 'retentivo' | 'origen' | 'placa' | 'reciproco' | 'conector' | 'silla';
const PREGUNTA: Record<Exclude<Marcando, null>, string> = {
    centro: 'Clic en el centro de la cara de arriba del pilar.',
    apoyo: 'Clic en el reborde marginal del lado de la brecha (ahí va el apoyo).',
    retentivo: 'Clic donde termina el brazo retentivo (en la barra, dónde va la punta).',
    origen: 'Clic sobre la encía, donde la barra se une a la silla o al conector.',
    placa: 'Clic arriba de la cara proximal, del lado de la brecha (la placa del RPI), o «Sin placa».',
    reciproco: 'Clic donde termina el recíproco (o «Sin recíproco»).',
    conector: 'Clic alrededor del conector mayor, en orden. «Listo» para cerrar.',
    silla: 'Clic alrededor de la brecha, en orden. «Listo» para cerrar.',
};

export function PantallaEsqueletico() {
    const [carpeta, setCarpeta] = useState(() => localStorage.getItem('cad.carpeta') ?? '');
    const [catalogo, setCatalogo] = useState<Catalogo | null>(null);
    const [errorCaso, setErrorCaso] = useState<string | null>(null);
    const [leyendo, setLeyendo] = useState(false);
    const [subiendo, setSubiendo] = useState<string | null>(null);
    const [casoSubido, setCasoSubido] = useState<string | null>(null);
    const [arcada, setArcada] = useState<{ pieza: PiezaCaso; malla: MallaAbierta } | null>(null);
    const [eje, setEje] = useState<P3 | null>(null);
    const [pilares, setPilares] = useState<Pilar[]>([]);
    const [conector, setConector] = useState<number[][]>([]);
    const [sillas, setSillas] = useState<number[][][]>([]);
    const [trazo, setTrazo] = useState<number[][]>([]);
    const [marcando, setMarcando] = useState<Marcando>(null);
    const [cb, setCb] = useState<Record<string, string>>({});
    const [cbar, setCbar] = useState<Record<string, string>>({});
    const [cpl, setCpl] = useState<Record<string, string>>({});
    const [tipo, setTipo] = useState<Tipo>('circunferencial');
    const [ca, setCa] = useState<Record<string, string>>({});
    const [cc, setCc] = useState<Record<string, string>>({});
    const [cs, setCs] = useState<Record<string, string>>({});
    const [fuentes, setFuentes] = useState<Record<string, string>>({});
    const [ocupado, setOcupado] = useState<string | null>(null);
    const [aviso, setAviso] = useState<string[]>([]);
    const [armazon, setArmazon] = useState<EsqueleticoArmazon | null>(null);

    const piezas = useMemo(() => (catalogo ? [...catalogo.identificadas, ...catalogo.sin_identificar] : []), [catalogo]);
    const catalogar = async (dir = carpeta) => {
        setLeyendo(true); setErrorCaso(null);
        const r = await pedir<Catalogo>('catalogar', { carpeta: dir });
        setLeyendo(false);
        if (r.ok) setCatalogo(r.resultado); else { setCatalogo(null); setErrorCaso(r.error); }
    };
    const subir = async (archivos: File[]) => {
        const caso = casoSubido ?? `caso_${Date.now().toString(36)}`;
        setCasoSubido(caso);
        let dir = '';
        for (const [i, f] of archivos.entries()) {
            setSubiendo(`Subiendo ${i + 1} de ${archivos.length}…`);
            const r = await subirAlMotor(caso, f);
            if (!r.ok) { setSubiendo(null); setErrorCaso(`${f.name}: ${r.error}`); return; }
            dir = r.resultado.carpeta;
        }
        setSubiendo(null);
        await catalogar(dir);
    };
    const abrir = async (p: PiezaCaso) => {
        setOcupado('Abriendo la arcada…');
        const r = await pedir<MallaAbierta>('abrir_malla', { ruta: p.ruta });
        setOcupado(null);
        if (!r.ok) { setErrorCaso(r.error); return; }
        setArcada({ pieza: p, malla: r.resultado });
        setEje(null); setPilares([]); setConector([]); setSillas([]); setArmazon(null); setAviso([]);
    };
    const paralelizar = async (centro: P3 | null, ejeUsado: P3 | null) => {
        if (!arcada) return null;
        const prof = lleno(cb.profundidad_socavado_mm ?? '') ? num(cb.profundidad_socavado_mm) : 0;
        const r = await pedir<EsqueleticoParalelizado>('esqueletico_paralelizar',
            { malla: arcada.malla.malla, eje: ejeUsado, centro, profundidad_mm: prof });
        if (!r.ok) { setAviso([r.error]); return null; }
        return r.resultado;
    };
    const proponerEje = async () => {
        setOcupado('Buscando el plano de la arcada…');
        const r = await paralelizar(null, null);
        setOcupado(null);
        if (r) { setEje(r.eje); setPilares([]); setArmazon(null); }
    };
    const clic = async (p: number[]) => {
        const q = p as P3;
        if (marcando === 'conector' || marcando === 'silla') { setTrazo((t) => [...t, p]); return; }
        if (marcando === 'centro') {
            setOcupado('Marcando el ecuador del pilar…');
            const r = await paralelizar(q, eje);
            setOcupado(null);
            if (!r) return;
            setPilares((ps) => [...ps, { centro: q, tipo, ecuador: r.ecuador, socavado: r.socavado }]);
            setMarcando('apoyo');
            return;
        }
        if (!marcando) return;
        const campo = marcando;
        setPilares((ps) => ps.map((x, i) => (i === ps.length - 1 ? { ...x, [campo]: q } : x)));
        const ultimo = pilares[pilares.length - 1];
        setMarcando(campo === 'apoyo' ? 'retentivo' : campo === 'retentivo' ? (ultimo?.tipo === 'barra' ? 'origen' : 'reciproco')
            : campo === 'origen' ? 'placa' : campo === 'placa' ? 'reciproco' : null);
        setArmazon(null);
    };
    const cerrarTrazo = () => {
        if (trazo.length >= 3) {
            if (marcando === 'conector') setConector(trazo); else setSillas((s) => [...s, trazo]);
        }
        setTrazo([]); setMarcando(null); setArmazon(null);
    };
    const completos = pilares.filter((x) => x.apoyo && x.retentivo && (x.tipo !== 'barra' || x.origen));
    const hayBrazo = completos.some((x) => x.tipo !== 'barra' || x.reciproco);
    const hayBarra = completos.some((x) => x.tipo === 'barra');
    const hayPlaca = completos.some((x) => x.placa);
    const grupos = [
        { id: 'brazo', campos: BRAZO as readonly { k: string; etiqueta: string; ayuda: string }[], val: cb, set: setCb },
        { id: 'barra', campos: BARRA, val: cbar, set: setCbar },
        { id: 'placa', campos: PLACA, val: cpl, set: setCpl },
        { id: 'apoyo', campos: APOYO, val: ca, set: setCa },
        { id: 'conector', campos: CONECTOR, val: cc, set: setCc },
        { id: 'silla', campos: SILLA, val: cs, set: setCs },
    ];
    const listo = (g: (typeof grupos)[number]) => g.campos.every(({ k }) => lleno(g.val[k] ?? '')) && (fuentes[g.id] ?? '').trim() !== '';
    const hace = (g: (typeof grupos)[number]) => !((g.id === 'silla' && sillas.length === 0) || (g.id === 'brazo' && !hayBrazo) || (g.id === 'barra' && !hayBarra) || (g.id === 'placa' && !hayPlaca));
    const puedeArmar = !!eje && completos.length > 0 && conector.length >= 3 && grupos.every((g) => !hace(g) || listo(g));
    const numeros = (g: (typeof grupos)[number]) => Object.fromEntries(g.campos.map(({ k }) => [k, num(g.val[k])]));
    const armar = async () => {
        if (!arcada || !eje) return;
        setOcupado('Armando el esquelético (las cáscaras y la unión: alrededor de un minuto)…'); setAviso([]);
        const g = Object.fromEntries(grupos.map((x) => [x.id, { ...numeros(x), fuente: fuentes[x.id] ?? '' }]));
        const r = await pedir<EsqueleticoArmazon>('esqueletico_armazon', {
            malla: arcada.malla.malla, eje,
            pilares: completos.map(({ centro, tipo: t, apoyo, retentivo, origen, placa, reciproco }) => ({ centro, tipo: t, apoyo, retentivo, origen: origen ?? null, placa: placa ?? null, reciproco: reciproco ?? null })),
            brazo: hayBrazo ? g.brazo : null, barra: hayBarra ? g.barra : null, placa_cotas: hayPlaca ? g.placa : null, apoyo: g.apoyo, conector: g.conector, conector_borde: conector,
            sillas: sillas.map((borde) => ({ borde })), silla: sillas.length ? g.silla : null,
        });
        setOcupado(null);
        if (!r.ok) { setAviso([r.error]); return; }
        setArmazon(r.resultado.archivo ? r.resultado : null);       // sin archivo el Motor se negó: sólo sus avisos
        setAviso(r.resultado.avisos);
    };

    const [guia, setGuia] = useGuiaAbierta('esqueletico');
    const progreso: ProgresoEsqueletico = {
        archivos: piezas.length > 0, arcada: !!arcada, eje: !!eje, pilares: pilares.length, pilaresCompletos: completos.length,
        puntosConector: conector.length, sillas: sillas.length, armado: !!armazon, aprueba: !!armazon?.aprueba,
    };
    const contornos = [
        ...pilares.flatMap((x) => [x.ecuador, x.socavado].filter((l): l is number[][] => !!l && l.length > 1)),
        ...(conector.length > 2 ? [[...conector, conector[0]]] : []),
        ...sillas.map((s) => [...s, s[0]]),
    ];
    const puntos = pilares.flatMap((x) => [x.centro, x.apoyo, x.retentivo, x.reciproco].filter((q): q is P3 => !!q));
    const campo = (id: string, valor: string, set: (v: string) => void, etiqueta: string, ayuda: string) => (
        <div key={id} className="flex gap-1.5 items-center" title={ayuda}>
            <span className="text-muted flex-1">{etiqueta}</span>
            <input id={id} value={valor} placeholder="mm" onChange={(e) => set(e.target.value)}
                   className="w-16 h-7 rounded-md bg-app border border-line px-1.5 tabular-nums" />
        </div>
    );
    const boton = 'h-8 px-3 rounded-md bg-acento text-white font-bold disabled:opacity-50';

    return (
        <div className="h-screen flex bg-app text-ink text-[13px]">
            <div className="w-[360px] shrink-0 p-4 space-y-3 overflow-auto border-r border-line">
                <VolverAlDiseno actual="esqueletico" />
                <div className="flex items-center gap-2">
                    <div className="flex-1 font-extrabold text-[16px]">Esquelético</div>
                    <BotonGuia abierta={guia} onClick={() => setGuia(!guia)} />
                </div>
                {!arcada && <div className="text-muted">Elegí el escaneo de la arcada con los dientes que quedan (los pilares) y las brechas.</div>}

                {arcada && (
                    <div className="p-3 rounded-xl bg-surface border border-line space-y-2">
                        <div className="font-bold">1 · Arcada y vía de inserción</div>
                        <div className="flex gap-1.5 items-center">
                            <span className="text-muted truncate flex-1" title={arcada.pieza.ruta}>{archivo(arcada.pieza)}</span>
                            <button onClick={() => { setArcada(null); setArmazon(null); }} className="h-7 px-2 rounded-md border border-line">Cambiar</button>
                        </div>
                        <div className="flex gap-1.5 items-center">
                            <button id="esq-eje" onClick={() => void proponerEje()} className={boton}>Proponer</button>
                            <span className="text-muted flex-1 tabular-nums">{eje ? `Vía (${eje.map((v) => v.toFixed(2)).join(', ')})` : 'sin vía'}</span>
                            {eje && <button onClick={() => { setEje([-eje[0], -eje[1], -eje[2]]); setPilares([]); }} className="h-7 px-2 rounded-md border border-line">Invertir</button>}
                        </div>
                    </div>
                )}

                {eje && (
                    <div className="p-3 rounded-xl bg-surface border border-line space-y-2">
                        <div className="font-bold">2 · Pilares</div>
                        <div className="text-muted">Para ver el socavado de la punta sobre cada pilar, escribí antes su profundidad (bloque 4).</div>
                        {pilares.map((x, i) => (
                            <div key={i} className="flex gap-1.5 items-center">
                                <span className="flex-1">Pilar {i + 1} ({TIPOS.find(([t]) => t === x.tipo)?.[1]}): {x.apoyo ? 'apoyo' : '—'} · {x.retentivo ? (x.tipo === 'barra' ? 'punta' : 'retentivo') : '—'}{x.tipo === 'barra' ? ` · ${x.origen ? 'origen' : '—'} · ${x.placa ? 'placa' : 'sin placa'}` : ''} · {x.reciproco ? 'recíproco' : 'sin recíproco'}</span>
                                <button onClick={() => { setPilares((ps) => ps.filter((_, j) => j !== i)); setArmazon(null); }} className="h-6 px-2 rounded-md border border-line">Quitar</button>
                            </div>
                        ))}
                        <div className="flex gap-1 items-center">
                            <span className="text-muted flex-1">Retenedor</span>
                            {TIPOS.map(([t, etiqueta, ayuda]) => (
                                <button key={t} id={`esq-tipo-${t}`} title={ayuda} onClick={() => setTipo(t)}
                                        className={`h-7 px-2 rounded-md border ${tipo === t ? 'border-acento text-acento font-bold' : 'border-line'}`}>{etiqueta}</button>
                            ))}
                        </div>
                        <div className="flex gap-1.5">
                            <button id="esq-pilar" onClick={() => setMarcando('centro')} className={boton}>Agregar pilar</button>
                            {marcando === 'placa' && <button id="esq-sin-placa" onClick={() => setMarcando('reciproco')} className="h-8 px-2 rounded-md border border-line">Sin placa</button>}
                            {marcando === 'reciproco' && <button onClick={() => setMarcando(null)} className="h-8 px-2 rounded-md border border-line">Sin recíproco</button>}
                        </div>
                    </div>
                )}

                {completos.length > 0 && (
                    <div className="p-3 rounded-xl bg-surface border border-line space-y-2">
                        <div className="font-bold">3 · Conector y sillas</div>
                        <div className="text-muted">Conector: {conector.length ? `${conector.length} puntos` : 'sin marcar'} · Sillas: {sillas.length}</div>
                        <div className="flex gap-1.5 flex-wrap">
                            <button id="esq-conector" onClick={() => { setTrazo([]); setMarcando('conector'); }} className={boton}>Marcar el conector</button>
                            <button id="esq-silla" onClick={() => { setTrazo([]); setMarcando('silla'); }} className="h-8 px-3 rounded-md border border-line">Nueva silla</button>
                            {(marcando === 'conector' || marcando === 'silla') && <button id="esq-listo" onClick={cerrarTrazo} className="h-8 px-3 rounded-md border border-line">Listo</button>}
                            {sillas.length > 0 && <button onClick={() => setSillas([])} className="h-8 px-2 rounded-md border border-line">Borrar sillas</button>}
                        </div>
                    </div>
                )}

                {eje && (
                    <div className="p-3 rounded-xl bg-surface border border-line space-y-3">
                        <div className="font-bold">4 · Medidas</div>
                        <div className="text-muted">Dependen de la aleación y del diente: sin valores por defecto.</div>
                        {grupos.filter((g) => (g.id !== 'barra' && g.id !== 'placa') || pilares.some((x) => x.tipo === 'barra')).map((g) => (
                            <div key={g.id} className="space-y-1.5">
                                {g.campos.map(({ k, etiqueta, ayuda }) => campo(`esq-${g.id}-${k}`, g.val[k] ?? '', (v) => g.set((c) => ({ ...c, [k]: v })), etiqueta, ayuda))}
                                <input id={`esq-fuente-${g.id}`} value={fuentes[g.id] ?? ''} placeholder="Fuente (indicaciones de la aleación, literatura…)"
                                       onChange={(e) => setFuentes((f) => ({ ...f, [g.id]: e.target.value }))}
                                       className="w-full h-7 rounded-md bg-app border border-line px-1.5" />
                            </div>
                        ))}
                        <button id="esq-armar" disabled={!puedeArmar || !!ocupado} onClick={() => void armar()} className={`${boton} w-full`}>Armar el esquelético</button>
                    </div>
                )}

                {marcando && <div className="p-2 rounded-lg bg-surface border border-acento text-acento">{PREGUNTA[marcando]}</div>}
                {ocupado && <div className="text-muted">{ocupado}</div>}
                {aviso.length > 0 && (
                    <div id="esq-avisos" className={`p-3 rounded-xl border space-y-1 ${armazon?.aprueba ? 'border-green-600' : 'border-amber-500'}`}>
                        {armazon && <div className="font-bold">{armazon.aprueba ? 'El esquelético aprueba' : 'No aprueba'}</div>}
                        {aviso.map((a, i) => <div key={i}>· {a}</div>)}
                    </div>
                )}
                {armazon && (
                    <div id="esq-medidas" className="p-3 rounded-xl bg-surface border border-line space-y-1">
                        <div className="font-bold">Medido sobre la malla</div>
                        {armazon.medido.pilares.map((x, i) => (
                            <div key={i}>Pilar {i + 1}: punta en {mm(x.retentivo.socavado_punta_mm)} de socavado
                                {x.tipo === 'anular' && x.retentivo.abarca_grados != null ? ` · anular, abarca ${Math.round(x.retentivo.abarca_grados)}°` : ''}
                                {x.tipo === 'barra' ? ` · barra: toca ${mm(x.retentivo.contacto_mm)}, sobre la encía a ${mm(x.retentivo.alivio_min_mm)} lo menos` : ''}
                                {x.placa ? ` · placa: apoya ${mm(x.placa.apoya_alto_mm, 1)}, separada hasta ${mm(x.placa.separada_max_mm)}` : ''}
                                {x.reciproco ? ` · recíproco hasta ${mm(x.reciproco.socavado_max_mm)}` : ''} · apoyo {mm(x.apoyo.espesor_centro_mm)}</div>
                        ))}
                        <div>Conector, lo más fino: {mm(armazon.medido.conector.espesor_min_mm)}</div>
                        {armazon.medido.sillas.map((x, i) => (
                            <div key={`s${i}`}>Malla {i + 1}: {x.agujeros} agujeros{x.espesor_min_mm != null ? ` · lo más fino ${mm(x.espesor_min_mm)}` : ''}</div>
                        ))}
                        <div>{armazon.cuerpos === 1 ? 'Una sola pieza' : `${armazon.cuerpos} piezas`} · {armazon.estanca ? 'estanca' : 'NO estanca'} · {Math.round(armazon.volumen_mm3)} mm³</div>
                        {armazon.stl && <a id="esq-stl" href={archivoDelMotor(armazon.stl)} download className="inline-block mt-1 underline">Bajar el STL</a>}
                    </div>
                )}
            </div>

            {guia && <GuiaTrabajo titulo="Esquelético" lecciones={LECCIONES_ESQUELETICO} progreso={progreso} sugerido={pasoEsqueletico(progreso)}
                                  onCerrar={() => setGuia(false)} />}

            <div className="flex-1 relative">
                {arcada ? (
                    <LienzoCAD url={archivoDelMotor(arcada.malla.archivo)} pieza={armazon?.archivo ? archivoDelMotor(armazon.archivo) : null}
                               margen={trazo.length > 1 ? trazo : null} contornos={contornos.length ? contornos : null}
                               anclajes={puntos.length ? puntos : null} onClic={marcando ? (p) => void clic(p) : null} clicSoloEscaneo />
                ) : (
                    <CasoCAD angosta={false} carpeta={carpeta} onCarpeta={setCarpeta} catalogo={catalogo} error={errorCaso}
                             cargando={leyendo} subiendo={subiendo} abierta={null}
                             onCatalogar={() => void catalogar()} onSubir={(a) => void subir(a)}
                             onNuevo={() => { setCasoSubido(null); setCatalogo(null); setArcada(null); }}
                             onAbrir={(p) => void abrir(p)} />
                )}
            </div>
        </div>
    );
}
